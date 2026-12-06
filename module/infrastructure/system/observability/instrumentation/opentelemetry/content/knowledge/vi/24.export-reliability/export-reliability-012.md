# Xác định mức mất dữ liệu có thể chấp nhận cho từng tín hiệu

OpenTelemetry thu thập traces, metrics và logs để giải thích hành vi của ứng dụng Java/Spring Boot. Ba tín hiệu này phục vụ các mục tiêu khác nhau, vì vậy mức mất dữ liệu có thể chấp nhận cũng khác nhau. Một trace bị thiếu có thể làm giảm khả năng điều tra một request; một khoảng metrics bị mất có thể che khuất vi phạm SLO; một log lỗi bị mất có thể làm khó xác định nguyên nhân sự cố. Với log kiểm toán hoặc bằng chứng bảo mật, yêu cầu lưu giữ còn có thể nghiêm ngặt hơn telemetry vận hành thông thường.

Không nên đặt một chính sách retry, queue và lưu trữ giống nhau cho mọi tín hiệu mà không xem xét tác động. Trước hết cần xác định dữ liệu nào thực sự cần giữ, tổn thất tối đa có thể chấp nhận, thời gian phục hồi mong muốn và chi phí tài nguyên tương ứng. Sau đó mới chọn sampling, batch, sending queue, persistent storage, retry và backend retention cho từng pipeline.

## Mất dữ liệu có nghĩa là gì?

Trong pipeline telemetry, mất dữ liệu có thể xảy ra ở nhiều điểm:

- Ứng dụng không tạo telemetry do instrumentation chưa được bật, sampling loại bỏ hoặc code không đi qua API được instrument.
- SDK queue đầy hoặc tiến trình ứng dụng dừng trước khi export.
- Kết nối OTLP tới Collector bị gián đoạn và client hết thời gian retry.
- Collector từ chối dữ liệu do memory pressure, queue đầy hoặc payload không hợp lệ.
- Collector restart khi queue chỉ nằm trong RAM.
- Exporter không gửi được dữ liệu tới backend trước khi hết retry window.
- Backend nhận dữ liệu nhưng loại bỏ do quota, retention, schema hoặc giới hạn ingest.
- Dữ liệu đã được ghi nhưng không thể truy vấn do lỗi index, tenant hoặc quyền truy cập.

Do đó, câu hỏi “mất bao nhiêu telemetry là chấp nhận được?” cần xác định rõ điểm đo. Có thể đo từ lúc ứng dụng ghi nhận đến khi Collector nhận, từ Collector đến backend, hoặc từ lúc backend xác nhận đến khi dữ liệu có thể truy vấn. Mỗi đoạn có thể có chính sách và cơ chế bảo vệ riêng.

## Xác định RPO và RTO cho telemetry

RPO (Recovery Point Objective) mô tả lượng dữ liệu hoặc khoảng thời gian dữ liệu tối đa có thể mất sau một sự cố. Với telemetry, có thể diễn đạt RPO theo thời gian, tỷ lệ hoặc số lượng record:

- RPO theo thời gian: chấp nhận mất tối đa một khoảng telemetry dài bao nhiêu giây/phút.
- RPO theo tỷ lệ: chấp nhận mất tối đa bao nhiêu phần trăm record trong một cửa sổ.
- RPO theo loại dữ liệu: chấp nhận mất debug/info logs nhưng cần giữ error logs hoặc metric phục vụ SLO.

RTO (Recovery Time Objective) là thời gian mục tiêu để pipeline trở lại trạng thái xử lý bình thường. Một queue có thể giữ được dữ liệu trong suốt outage nhưng vẫn không đạt yêu cầu nếu cần nhiều giờ để drain backlog sau khi backend phục hồi.

Khi xác định mục tiêu, hãy trả lời:

1. Tín hiệu nào cần được giữ lại và vì mục đích vận hành nào?
2. Mất dữ liệu trong một khoảng ngắn có ảnh hưởng tới cảnh báo, điều tra hay tuân thủ không?
3. Có thể tái tạo dữ liệu từ nguồn khác hay không?
4. Outage tối đa cần chịu đựng là bao lâu?
5. Sau khi phục hồi, pipeline cần bao lâu để gửi hết backlog?
6. Chi phí RAM, disk, network và backend cho mức bảo vệ đó là bao nhiêu?

RPO/RTO của telemetry không tự động giống RPO/RTO của dữ liệu nghiệp vụ. Traces, metrics và logs vận hành thường là dữ liệu quan sát; chúng không nên được dùng thay cho database transaction, audit ledger hoặc hệ thống lưu trữ sự kiện có cam kết bền vững.

## Mức độ quan trọng khác nhau giữa traces, metrics và logs

| Tín hiệu | Giá trị chính | Hệ quả khi mất | Chính sách thường cân nhắc |
| --- | --- | --- | --- |
| Traces | Theo dõi một request xuyên dịch vụ và xác định dependency gây chậm/lỗi. | Thiếu ngữ cảnh điều tra một số request; sampling có thể làm trace không đầy đủ. | Sampling có chủ đích, ưu tiên trace lỗi/chậm, queue và retry theo ngân sách. |
| Metrics | Theo dõi xu hướng, SLI/SLO, rate, error và saturation. | Tạo khoảng trống trong biểu đồ; có thể bỏ lỡ vi phạm SLO hoặc cảnh báo. | Ưu tiên giữ metrics thiết yếu, collection/export ổn định và hạn chế cardinality. |
| Logs | Ghi sự kiện, lỗi và thông tin chẩn đoán chi tiết. | Mất bằng chứng về lỗi hoặc hành động; tác động phụ thuộc severity và loại log. | Ưu tiên error/security logs; lọc debug/info theo tải và chính sách lưu trữ. |

Không có tỷ lệ mất dữ liệu mặc định phù hợp với mọi hệ thống. Một dịch vụ nội bộ thử nghiệm có thể chấp nhận mất nhiều debug traces hơn một hệ thống thanh toán đang xử lý sự cố. Một metric dùng để tính SLO cần chính sách chặt hơn metric chỉ dùng tham khảo. Một log kiểm toán có thể cần hệ thống lưu bền vững riêng thay vì dựa vào queue trong bộ nhớ của Collector.

## Chính sách riêng cho traces

Traces thường có volume lớn và được tạo theo request. Sampling là công cụ kiểm soát volume, nhưng sampling đồng nghĩa chủ động không giữ một phần traces. Cần phân biệt việc loại bỏ có chủ đích với việc mất dữ liệu ngoài ý muốn do queue đầy hoặc export lỗi.

### Chọn sampling theo mục tiêu điều tra

- Head sampling quyết định giữ trace từ đầu, thường dựa trên xác suất hoặc thuộc tính sẵn có ở thời điểm bắt đầu. Nó giảm lượng spans phải gửi nhưng có thể loại bỏ một trace trước khi biết request có lỗi hay chậm không.
- Tail sampling quyết định sau khi Collector đã nhận đủ spans trong một khoảng chờ. Nó có thể ưu tiên trace lỗi hoặc chậm, nhưng cần state, bộ nhớ và định tuyến để các spans cùng trace đến đúng Collector instance.
- Không sampling giữ nhiều dữ liệu hơn nhưng làm tăng chi phí ingest, queue, lưu trữ và truy vấn.

Một chính sách có thể giữ tỷ lệ nhỏ trace bình thường, đồng thời giữ trace có lỗi hoặc latency vượt ngưỡng. Tỷ lệ cụ thể phải được chọn theo volume, SLO điều tra và ngân sách backend; không nên đặt con số tùy ý rồi coi đó là bảo đảm rằng mọi lỗi đều có trace.

### Độ đầy đủ của một trace

Một trace có thể bị thiếu spans dù một số spans khác đã được gửi. Ví dụ, root span được giữ nhưng một client span bị drop do queue overflow; hoặc một service dùng sampler khác với service còn lại. Khi điều tra, trace không đầy đủ có thể làm sai nhận định về latency và quan hệ parent-child.

Để giảm tình trạng này:

- Dùng sampling policy nhất quán giữa các service có cùng trace.
- Truyền trace context qua HTTP, messaging và các ranh giới async.
- Với tail sampling, định tuyến theo Trace ID để các spans của cùng trace đến cùng Collector instance.
- Theo dõi refused spans, exporter failures và sampling decisions.
- Không coi trace được export là bằng chứng rằng mọi span trong request đều đã được giữ.

### Khi nào traces cần bảo vệ cao hơn?

Tăng mức bảo vệ cho traces khi chúng phục vụ điều tra sự cố nghiêm trọng, request thanh toán hoặc các luồng hiếm khó tái tạo. Có thể dùng sampler ưu tiên lỗi/chậm, queue riêng cho trace backend hoặc tách pipeline có chính sách retention phù hợp. Cần cân nhắc chi phí và quyền riêng tư vì spans có thể mang attributes nhạy cảm.

## Chính sách riêng cho metrics

Metrics thường được dùng để theo dõi SLI/SLO và cảnh báo. Một khoảng trống ngắn có thể làm dashboard khó đọc; mất liên tục trong cửa sổ tính toán có thể khiến alert không phát hiện vi phạm. Cần xác định metric nào là thiết yếu và metric nào chỉ hỗ trợ phân tích.

### Phân loại metrics theo mục đích

| Nhóm metric | Ví dụ | Mức ưu tiên |
| --- | --- | --- |
| SLI/SLO | Request rate, error rate, latency, availability. | Cao; cần collection và export ổn định. |
| Saturation | CPU, memory, queue depth, connection pool. | Cao khi dùng để cảnh báo sự cố tài nguyên. |
| Business operations | Số đơn hàng thành công, thanh toán thất bại. | Theo mức độ quan trọng của quyết định vận hành. |
| Diagnostic metrics | Cache hit ratio, số retry, phân bố theo loại dependency. | Trung bình hoặc cao tùy khả năng tái tạo. |
| Debug/temporary | Metric thử nghiệm hoặc chỉ dùng trong phát triển. | Có thể giảm ưu tiên khi áp lực tài nguyên tăng. |

Metrics thường được tổng hợp theo thời gian. Việc mất một điểm đo không nhất thiết tương đương mất toàn bộ dữ liệu trong khoảng đó; tác động phụ thuộc temporality, aggregation, collection interval và cách backend lưu mẫu. Với cumulative counter, khoảng collection bị bỏ có thể khiến lần đọc tiếp theo vẫn phản ánh tổng tích lũy nếu process và SDK còn giữ được state. Với delta temporality hoặc process restart, dữ liệu bị mất có thể không thể tái tạo. Cần kiểm tra temporality và reader/exporter thực tế trước khi đánh giá RPO.

### Giữ metrics thiết yếu

- Tách metrics SLO khỏi metrics chẩn đoán ít quan trọng nếu cần chính sách export khác nhau.
- Tránh sampling metrics theo cách làm sai ý nghĩa counter hoặc histogram.
- Kiểm soát cardinality để tránh queue và backend bị quá tải do số chuỗi tăng đột biến.
- Theo dõi collection/export failures và khoảng trống dữ liệu.
- Xem xét scrape hoặc pipeline metrics độc lập cho các nguồn cần độ tin cậy cao.
- Nếu số liệu dùng cho quyết toán hoặc audit, lưu nguồn sự thật trong hệ thống nghiệp vụ; metrics chỉ là bản quan sát tổng hợp.

Metrics không thể phục hồi đầy đủ bằng cách retry nếu điểm đo đã bị drop trước khi reader thu thập hoặc process đã mất state. Retry chỉ giúp với dữ liệu còn tồn tại trong pipeline.

## Chính sách riêng cho logs

Logs có độ quan trọng khác nhau theo severity và mục đích. Debug logs thường có thể giảm hoặc loại bỏ khi quá tải; error logs và security events có thể cần ưu tiên cao hơn. Tuy nhiên, log vận hành không tự động là audit record có bảo đảm lưu trữ.

### Phân loại logs

| Loại log | Ví dụ | Chính sách tham khảo |
| --- | --- | --- |
| DEBUG | Chi tiết biến đổi, cache lookup, dữ liệu phát triển. | Tắt hoặc sampling khi tải cao; giữ ngắn hạn ở môi trường test. |
| INFO | Request lifecycle, tác vụ định kỳ, trạng thái xử lý. | Có thể lọc theo module hoặc volume; giữ theo nhu cầu vận hành. |
| WARN | Retry, fallback, dependency degradation. | Ưu tiên hơn INFO vì có thể báo dấu hiệu sớm của sự cố. |
| ERROR | Request thất bại, exception, dependency unavailable. | Ưu tiên giữ và theo dõi dropped records. |
| SECURITY/AUDIT | Đăng nhập, thay đổi quyền, hành động quản trị. | Xác định yêu cầu riêng về tính toàn vẹn, lưu trữ và truy cập; dùng audit pipeline chuyên dụng khi cần. |

Khi queue logs đầy, việc loại bỏ debug/info có thể hợp lý hơn việc làm nghẽn toàn bộ pipeline. Nếu cần phân loại theo severity, phải kiểm tra processor và cấu hình thực tế có giữ đúng trường severity. Không nên xóa error logs chỉ để giảm volume nếu chúng là tín hiệu thiết yếu cho phản ứng sự cố.

Nếu log kiểm toán phải được giữ đầy đủ, hãy gửi chúng tới hệ thống audit có durable write, access control và retention phù hợp. OpenTelemetry Collector có thể chuyển tiếp log nhưng queue và retry không tự biến nó thành kho audit bất biến hoặc bảo đảm exactly-once.

## Lập ma trận chấp nhận mất dữ liệu

Ma trận sau là mẫu để nhóm điền theo hệ thống cụ thể, không phải giá trị mặc định:

| Tín hiệu/nhóm | Mức ưu tiên | Mất dữ liệu có thể chấp nhận | Cơ chế bảo vệ | Kiểm tra sau sự cố |
| --- | --- | --- | --- | --- |
| Trace bình thường | Trung bình | Theo sampling policy đã phê duyệt. | Head sampling, batch, retry có giới hạn. | Sampling rate, refused spans, export failures. |
| Trace lỗi/chậm | Cao | Thấp hơn trace bình thường. | Tail sampling/ưu tiên lỗi, queue và trace affinity. | Tỷ lệ trace lỗi có đủ spans. |
| Metrics SLO | Rất cao | Khoảng trống cần được giới hạn theo cửa sổ SLO. | Collection ổn định, queue phù hợp, backend capacity. | Missing points, scrape/export gaps, alert coverage. |
| Metrics chẩn đoán | Trung bình | Có thể chấp nhận mất ngắn hạn. | Batch, retry và cardinality control. | Export errors và gaps. |
| Logs DEBUG/INFO | Thấp đến trung bình | Có thể lọc/drop khi quá tải theo chính sách. | Severity filtering, queue giới hạn. | Dropped records theo severity. |
| Logs WARN/ERROR | Cao | Thấp; cần quan sát riêng. | Queue phù hợp, retry, persistent storage khi cần. | Rejected/dropped logs và backend ingest. |
| Audit/security records | Theo yêu cầu kiểm soát | Không dùng mức mất telemetry thông thường làm chuẩn. | Hệ thống audit durable riêng, kiểm soát truy cập và xác minh integrity. | Đối soát với nguồn sự thật và audit trail. |

Hãy thay các mô tả định tính bằng RPO/RTO cụ thể sau khi đo lưu lượng và thống nhất với chủ sở hữu dịch vụ. Nếu một pipeline trộn dữ liệu ưu tiên cao và thấp, cần xem xét tách pipeline hoặc exporter để chính sách bảo vệ của nhóm này không bị nhóm kia chiếm hết queue.

## Chọn cơ chế bảo vệ theo mức RPO

### Sampling và filtering

Sampling giảm lượng telemetry ngay từ nguồn hoặc ở Collector. Đây là chính sách loại bỏ có chủ đích, không phải cơ chế khôi phục. Chỉ áp dụng sau khi xác định loại dữ liệu có thể bỏ. Với traces, sampling thường có ích; với metrics SLO, sampling có thể làm sai số đo; với logs, filtering theo severity/module có thể hợp lý nếu được phê duyệt.

### Batch và sending queue

Batch gom nhiều telemetry item thành request export. Sending queue giữ request chờ exporter worker gửi đi. Queue có thể hấp thụ outage ngắn nhưng capacity phải được sizing theo request rate, payload size và outage duration.

Queue trong RAM có thể mất dữ liệu khi Collector restart hoặc bị OOMKilled. Queue dùng persistent storage như file storage có thể phục hồi sau restart nếu volume và storage extension còn nguyên, nhưng vẫn có giới hạn disk và rủi ro filesystem.

Ở phía Java/Spring Boot, BatchSpanProcessor và BatchLogRecordProcessor cũng có queue/batch riêng trước khi SDK export OTLP. Ví dụ:

~~~java
BatchSpanProcessor spanProcessor = BatchSpanProcessor.builder(spanExporter)
        .setMaxQueueSize(4096)
        .setMaxExportBatchSize(512)
        .setScheduleDelay(Duration.ofSeconds(1))
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();
~~~

Queue SDK nằm trong tiến trình ứng dụng và thường là bộ nhớ; nó không phải persistent queue của Collector. Nếu queue SDK đầy hoặc JVM dừng trước khi export, dữ liệu có thể mất trước khi Collector nhìn thấy. Cần kiểm tra queue/drop ở cả hai đầu thay vì chỉ tăng sending queue của Collector.

### Retry và backpressure

Retry với exponential backoff giúp xử lý lỗi transient như network reset hoặc backend tạm thời unavailable. Retry cần có giới hạn thời gian; lỗi xác thực, endpoint sai hoặc payload không hợp lệ cần được sửa thay vì retry vô hạn. Khi queue đầy, exporter/receiver có thể từ chối hoặc block tùy component/version; phải kiểm tra hành vi thực tế.

Backpressure có thể truyền áp lực về upstream, nhưng nếu SDK không retry, queue upstream đã đầy hoặc ứng dụng bị dừng thì dữ liệu vẫn có thể mất. Không giả định rằng retry ở Collector có thể khôi phục spans/logs đã bị drop trước khi tới Collector.

### Persistent storage

Persistent queue hữu ích khi RPO yêu cầu dữ liệu chờ export tồn tại qua restart. Cần cấu hình storage extension, mount persistent volume, cấp dung lượng, quyền truy cập và kiểm tra phục hồi. Persistent queue không bảo đảm exactly-once; response có thể bị mất sau khi backend đã nhận dữ liệu, dẫn tới retry và khả năng xuất hiện bản ghi trùng.

Ví dụ cấu hình exporter OTLP dùng file storage:

~~~yaml
extensions:
  file_storage/exports:
    directory: /var/lib/otelcol/export-queue

exporters:
  otlp/traces:
    endpoint: traces-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage/exports
      queue_size: 10000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage/exports]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
~~~

Exporter tham chiếu storage extension bằng đúng ID `file_storage/exports`, đồng thời extension phải được bật trong `service.extensions`. Trong Kubernetes, mount `/var/lib/otelcol/export-queue` trên persistent volume và cấp storage riêng cho từng Collector replica nếu component không hỗ trợ chia sẻ đồng thời. Kiểm tra tài liệu Collector version đang dùng vì tùy chọn storage và exporter-helper có thể khác giữa các bản phân phối.

## Ví dụ tách pipeline theo mức ưu tiên

Ví dụ dưới đây minh họa việc tách logs có mức ưu tiên khác nhau thành hai pipeline Collector. Cấu hình thực tế cần điều chỉnh theo phiên bản Collector, receiver/exporter và cách severity được biểu diễn:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  batch:
    send_batch_size: 1024
    timeout: 5s
  filter/drop_debug:
    logs:
      log_record:
        - 'severity_number < SEVERITY_NUMBER_INFO'

exporters:
  otlp/logs_primary:
    endpoint: logs-primary:4317
    sending_queue:
      enabled: true
      queue_size: 5000
      num_consumers: 8
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

  otlp/logs_secondary:
    endpoint: logs-secondary:4317
    sending_queue:
      enabled: true
      queue_size: 1000
      num_consumers: 2
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 20s
      max_elapsed_time: 120s

service:
  pipelines:
    logs/primary:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs_primary]
    logs/secondary:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_debug, batch]
      exporters: [otlp/logs_secondary]
~~~

Đây là ví dụ cấu trúc để minh họa chính sách theo mức ưu tiên. Không sao chép nguyên cấu hình mà không kiểm tra semantics của filter và khả năng nhiều pipeline cùng tham chiếu receiver trong phiên bản đang dùng. Nếu cùng một receiver tạo hai pipeline độc lập, cần hiểu cách dữ liệu được fan-out; nếu không, hãy dùng connector hoặc routing processor theo cấu hình được hỗ trợ để phân luồng rõ ràng. Không gửi cùng một log record tới hai backend chỉ vì muốn áp dụng hai chính sách khác nhau.

## Sizing queue theo RPO

Nếu muốn queue chịu được outage trong một khoảng thời gian, có thể ước lượng số request slot:

\[
Q \approx R \times T \times S
\]

Trong đó:

- \(Q\): số request slot mục tiêu.
- \(R\): export requests mỗi giây.
- \(T\): outage duration cần hấp thụ.
- \(S\): safety factor cho burst và biến động tải.

Sau đó quy đổi sang dung lượng bytes bằng payload trung bình và overhead đo được. Cần tính riêng từng exporter và từng signal vì kích thước request traces, metrics và logs khác nhau.

Ngoài capacity, cần tính thời gian drain. Nếu backend phục hồi nhưng throughput export chỉ bằng hoặc thấp hơn tốc độ request mới, queue sẽ không giảm. Khi đó RTO không đạt dù queue chưa đầy.

## Theo dõi mức mất dữ liệu theo từng signal

Collector và SDK có internal telemetry cho receiver, processor, exporter queue và export failures. Tên metric có thể thay đổi theo phiên bản, vì vậy hãy kiểm tra internal telemetry của binary thực tế trước khi xây dashboard.

Nên theo dõi tối thiểu:

- Receiver accepted/refused theo traces, metrics và logs.
- Processor dropped/refused theo signal và nguyên nhân.
- Exporter queue size/capacity theo exporter.
- Enqueue failures và send failures theo signal.
- Retry count, export latency và thời gian drain.
- Persistent queue disk usage, lỗi ghi và tình trạng volume.
- SDK batch queue/drop ở phía ứng dụng nếu có metric tương ứng.
- Backend ingest, rejected records, quota và dữ liệu truy vấn được.

Không chỉ theo dõi tổng số record. Hãy chia dashboard theo signal, service, exporter và mức ưu tiên để biết nhóm dữ liệu nào đang mất. Nếu logs DEBUG bị lọc theo chính sách, phải phân biệt số bị lọc có chủ đích với số ERROR bị drop do queue đầy.

## Quy trình xác định chính sách

1. Liệt kê traces, metrics và logs đang phát; phân loại theo mục đích và mức ưu tiên.
2. Xác định RPO/RTO cho từng nhóm tín hiệu và người chịu trách nhiệm chấp thuận.
3. Đo export request rate, payload size, burst, outage history và backend throughput.
4. Chọn sampling/filtering phù hợp; tách pipeline khi cần ưu tiên khác nhau.
5. Sizing batch, queue, retry window, persistent storage và memory/disk budget.
6. Xác định hành vi khi queue đầy: từ chối, block hay drop; kiểm tra khả năng retry ở upstream.
7. Thiết lập dashboard/alert theo từng signal và exporter.
8. Kiểm thử backend outage, Collector restart, queue overflow, disk full và recovery.
9. Đối soát dữ liệu ở Collector/backend sau thử nghiệm để đo mức mất thực tế.
10. Rà soát chính sách khi volume, SLO, backend hoặc yêu cầu tuân thủ thay đổi.

## Kiểm thử các tình huống mất dữ liệu

Trong staging, tạo các tình huống có kiểm soát:

- Dừng backend trong khoảng thời gian đã chọn để kiểm tra queue và retry.
- Restart Collector với queue RAM và persistent queue để so sánh khả năng phục hồi.
- Làm queue đầy để kiểm tra enqueue failure, backpressure và dropped telemetry.
- Tạo burst logs DEBUG/INFO và xác nhận chính sách lọc không ảnh hưởng ERROR.
- Tăng tải traces và kiểm tra sampling có giữ trace lỗi/chậm theo chính sách.
- Ngắt Collector trong lúc metrics được export để xác định khoảng trống theo temporality.
- Làm volume gần đầy để kiểm tra alert và hành vi storage.
- Khôi phục backend và đo thời gian drain backlog.

Không thực hiện thử nghiệm gây mất dữ liệu trên production nếu chưa có kế hoạch được phê duyệt. Ghi lại tải đầu vào, số record accepted/refused/dropped, queue capacity, disk usage và dữ liệu thực sự truy vấn được ở backend.

## Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Một chính sách queue cho cả ba signal mà không phân loại | Logs burst có thể chiếm tài nguyên cần cho traces hoặc metrics. | Tách exporter/pipeline và đặt capacity theo ưu tiên. |
| Sampling metrics SLO như traces | Làm sai rate, error ratio hoặc histogram. | Giữ semantics metrics; giảm cardinality hoặc điều chỉnh collection có chủ đích. |
| Coi logs vận hành là audit storage | Có thể mất bằng chứng khi queue đầy hoặc restart. | Dùng audit pipeline durable riêng nếu yêu cầu không mất. |
| Queue RAM được xem như persistent | Restart/OOM có thể làm mất backlog. | Dùng persistent storage và kiểm thử recovery khi RPO yêu cầu. |
| Retry không giới hạn | Request cũ giữ queue, tăng backlog và kéo dài phục hồi. | Đặt retry window, backoff và capacity rõ ràng. |
| Chỉ theo dõi queue tổng | Không biết signal nào đang bị drop. | Dashboard theo signal, exporter và mức ưu tiên. |
| Chỉ đo dữ liệu Collector nhận | Bỏ qua lỗi export hoặc backend reject. | Đối chiếu accepted, sent, rejected và queryable data. |
| Dùng telemetry làm nguồn sự thật nghiệp vụ | Sampling/drop làm số liệu không đầy đủ. | Đối chiếu database/event ledger hoặc audit system. |

## Checklist ra quyết định

- Đã phân loại traces, metrics và logs theo mục đích và mức ưu tiên.
- Đã xác định RPO/RTO cho từng signal hoặc nhóm dữ liệu.
- Đã phân biệt sampling có chủ đích với mất dữ liệu ngoài ý muốn.
- Đã đo request rate, payload size, burst và backend throughput.
- Đã sizing queue theo outage duration và ngân sách RAM/disk.
- Đã chọn in-memory hay persistent queue theo yêu cầu restart recovery.
- Đã đặt retry window và backpressure phù hợp với upstream.
- Đã tách pipeline/exporter khi cần ưu tiên khác nhau.
- Đã thiết lập dashboard cho accepted/refused/dropped/exported theo signal.
- Đã kiểm thử outage, overflow, restart, disk pressure và recovery.
- Đã xác định dữ liệu nào phải đi qua audit/business storage riêng.

Mức mất dữ liệu có thể chấp nhận phải được xác định theo giá trị vận hành của từng tín hiệu. Traces cần giữ đủ ngữ cảnh cho các request quan trọng; metrics cần bảo vệ tính liên tục của SLI/SLO; logs cần ưu tiên theo severity và tách yêu cầu audit khỏi logging thông thường. Khi đã có RPO/RTO rõ ràng, nhóm mới có thể chọn sampling, queue, retry và persistent storage phù hợp. Hãy đo mức mất thực tế ở từng chặng từ Java/Spring Boot qua Collector tới backend, thay vì xem một queue lớn hoặc retry dài là bảo đảm dữ liệu sẽ không mất.
