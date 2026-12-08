# Vai trò collector trong tiếp nhận và ghi dữ liệu truy vết

Collector là điểm tiếp nhận và chuyển trace vào hệ thống lưu trữ của Jaeger. Trong Jaeger v2, vai trò này được triển khai bằng pipeline dựa trên OpenTelemetry Collector: receiver nhận span từ ứng dụng hoặc một Collector khác, processor kiểm tra và biến đổi dữ liệu, exporter chuyển span đến storage hoặc một hàng đợi trung gian. Hiểu rõ từng chặng giúp thiết kế đường ingest có kiểm soát, mở rộng theo lưu lượng và xác định nơi dữ liệu bị từ chối, loại bỏ hoặc chưa được ghi bền vững.

Bài học tập trung vào trách nhiệm của Jaeger v2 Collector từ lúc nhận OTLP đến khi dữ liệu được ghi vào backend. Các ví dụ sử dụng thuật ngữ receiver, processor, exporter và extension theo cấu hình OpenTelemetry Collector. Tên component và một số tùy chọn cụ thể có thể thay đổi theo bản Jaeger v2 được triển khai; cần đối chiếu cấu hình với phiên bản binary thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vị trí và trách nhiệm của collector trong đường đi của trace.
- Phân biệt receiver, processor, exporter và storage extension trong Jaeger v2.
- Cấu hình điểm nhận OTLP qua gRPC hoặc HTTP.
- Chọn processor để kiểm soát bộ nhớ, gom batch và chuẩn hóa span.
- Phân biệt ghi trực tiếp vào storage với mô hình Kafka và ingester.
- Hiểu backpressure, retry, queue và ý nghĩa của xác nhận dữ liệu.
- Mở rộng collector trên Kubernetes và theo dõi sức khỏe ingest.
- Khoanh vùng nguyên nhân khi collector nhận ít span, ghi thất bại hoặc trace không xuất hiện trong Query/UI.

## 1. Collector chịu trách nhiệm ở đoạn nào?

Một ứng dụng tạo span bằng OpenTelemetry SDK. SDK gắn Trace ID, Span ID, thời gian, trạng thái, resource attributes và các thuộc tính của thao tác. Khi span kết thúc, SDK gửi dữ liệu đến một OTLP endpoint. Collector nhận dữ liệu đó và chuyển qua pipeline đã khai báo.

Đường đi cơ bản:

```mermaid
flowchart LR
    A["Ứng dụng<br/>OpenTelemetry SDK"] -->|OTLP gRPC / HTTP| B["Receiver"]
    B --> C["Processor chain"]
    C --> D["Exporter"]
    D --> E["Jaeger storage"]
    E --> F["Jaeger Query"]
    F --> G["Jaeger UI / API"]
```

Collector chịu trách nhiệm nhận, xử lý theo chính sách và giao dữ liệu cho đích xuất. Query và UI đọc dữ liệu đã có trong storage; chúng không nằm trên đường ingest thông thường. Vì vậy, collector có thể hoạt động tốt trong khi Query/UI vẫn không hiển thị trace nếu exporter ghi vào backend khác, storage gặp lỗi index hoặc query trỏ nhầm backend.

Có ba ranh giới cần phân biệt:

1. **Đã gửi từ SDK:** ứng dụng đã cố gắng xuất span. Điều này chưa chứng minh collector đã nhận.
2. **Đã được receiver/pipeline chấp nhận:** collector đã nhận và chuyển dữ liệu vào xử lý. Điều này chưa nhất thiết chứng minh dữ liệu đã được lưu bền vững.
3. **Đã ghi và có thể truy vấn:** exporter hoàn tất ghi vào backend, và Query đọc được trace theo cấu hình storage tương ứng.

Đặt các ranh giới này thành những bước quan sát riêng giúp tránh kết luận vội khi chỉ nhìn thấy một chỉ số hoặc một thông báo thành công.

### Collector trong Jaeger v2

Jaeger v2 sử dụng framework OpenTelemetry Collector. Một Jaeger process có thể được cấu hình để chạy pipeline ingest, Query extension hoặc nhiều chức năng cùng lúc. Khi triển khai production, collector và query thường được tách thành các workload để mở rộng và bảo trì độc lập.

Collector v2 không phải một hệ thống tạo trace. Việc tạo span và truyền trace context thuộc về ứng dụng và instrumentation. Collector cũng không phải giao diện tìm kiếm; trách nhiệm truy vấn thuộc Query extension. Vai trò của collector bắt đầu khi telemetry đến receiver và kết thúc tại exporter hoặc đích trung gian mà pipeline được cấu hình.

Trong một cấu hình all-in-one dùng cho thử nghiệm, collector và query có thể cùng chạy trong một tiến trình. Trong môi trường nhiều dịch vụ, thường tách collector để xử lý ingest và Query để phục vụ thao tác đọc. Việc tách này cho phép tăng replica collector khi lưu lượng span tăng mà không cần tăng số replica query theo cùng tỷ lệ.

## 2. Receiver: tiếp nhận dữ liệu từ ứng dụng

Receiver là điểm vào của pipeline. Nó mở endpoint, xác định giao thức, giải mã payload và chuyển dữ liệu vào pipeline traces. Một receiver chỉ nhận dữ liệu khi nó được khai báo trong pipeline thuộc mục `service.pipelines.traces`; chỉ định nghĩa receiver ở phần cấu hình chưa đủ để kích hoạt nó.

### OTLP/gRPC và OTLP/HTTP

Jaeger v2 thường dùng OpenTelemetry Protocol (OTLP) để nhận trace:

| Giao thức | Cổng mặc định | Mô tả |
|---|---:|---|
| OTLP/gRPC | 4317 | SDK gửi OTLP TraceService qua gRPC |
| OTLP/HTTP | 4318 | SDK gửi payload OTLP đến endpoint HTTP, thường là `/v1/traces` |

Hai giao thức có thể cùng được bật. Client phải dùng đúng protocol và endpoint mà receiver đang lắng nghe. Ví dụ, cấu hình SDK dùng OTLP/HTTP nhưng collector chỉ mở gRPC sẽ gây lỗi export dù Service Kubernetes vẫn tồn tại.

Ví dụ cấu hình OTLP receiver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Địa chỉ `0.0.0.0` cho phép receiver bind trên các network interface của container. Trong môi trường có nhiều interface hoặc yêu cầu giới hạn bề mặt truy cập, hãy bind vào interface phù hợp và dùng NetworkPolicy/firewall để giới hạn nguồn gửi.

Ví dụ biến môi trường ở ứng dụng dùng OTLP/HTTP:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger-collector.observability.svc:4318/v1/traces
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
```

Với OTLP/gRPC, endpoint có thể là `jaeger-collector.observability.svc:4317` tùy cách SDK nhận endpoint. Hãy dùng đúng định dạng endpoint theo ngôn ngữ và phiên bản OpenTelemetry SDK; một số SDK tự thêm đường dẫn HTTP, trong khi endpoint signal-specific có thể yêu cầu đường dẫn đầy đủ.

### Dữ liệu receiver cần giữ

Receiver chuyển một tập dữ liệu trace gồm resource, scope và span. Các trường quan trọng khi phân tích ingest gồm:

- **Resource:** mô tả nguồn tạo telemetry, đặc biệt là `service.name`, phiên bản dịch vụ, môi trường và thuộc tính Kubernetes.
- **Trace ID và Span ID:** định danh trace và span, dùng để nối các thao tác trong cùng hành trình.
- **Parent Span ID:** quan hệ cha-con của span.
- **Timestamp và duration:** xác định thời điểm bắt đầu và khoảng thời gian thao tác.
- **Attributes, events và status:** mô tả thao tác, sự kiện và kết quả.
- **Span links:** biểu diễn mối liên hệ với span khác khi quan hệ không phải cha-con trực tiếp.

Collector không thể tự khôi phục span mà ứng dụng chưa tạo hoặc đã loại bỏ ở bước sampling phía SDK. Nếu trace bị chia thành nhiều trace do mất W3C Trace Context, receiver vẫn có thể nhận đủ các span được gửi nhưng không thể tự suy ra chính xác quan hệ nhân quả ban đầu.

### Tương thích giao thức

Jaeger v2 có thể bật receiver tương thích với các định dạng khác để hỗ trợ hệ thống đang chuyển đổi. Với hệ thống mới, ưu tiên OTLP giúp thống nhất instrumentation và giảm số giao thức phải vận hành. Trước khi bật receiver cũ, cần kiểm tra trạng thái hỗ trợ/deprecation của component trong đúng phiên bản Jaeger đang dùng.

Một collector có thể nhận trace từ nhiều nguồn: ứng dụng instrument trực tiếp, OpenTelemetry Collector dạng agent, gateway collector hoặc một hệ thống telemetry trung gian. Khi có nhiều nguồn, nên chuẩn hóa endpoint, resource attributes và chính sách xác thực để tránh dữ liệu cùng một dịch vụ bị gắn nhiều danh tính.

## 3. Processor: xử lý span trước khi ghi

Sau receiver, dữ liệu đi qua danh sách processor theo thứ tự cấu hình. Processor có thể bảo vệ bộ nhớ, gom span thành batch, bổ sung metadata, loại bỏ trường nhạy cảm hoặc thực hiện sampling. Thứ tự và điều kiện xử lý ảnh hưởng trực tiếp đến dữ liệu cuối cùng trong storage.

Một pipeline đơn giản:

```text
OTLP receiver
    ↓
Memory limiter
    ↓
Attributes / Filter (nếu cần)
    ↓
Batch
    ↓
Jaeger storage exporter
```

### Memory limiter

Memory limiter giúp pipeline phản ứng khi tiến trình dùng gần hết bộ nhớ. Nó có thể từ chối tạm thời dữ liệu mới để tạo backpressure về phía upstream, đồng thời giảm nguy cơ collector bị hệ điều hành kết thúc do OOM.

Giới hạn bộ nhớ phải được đặt dựa trên memory limit của container, phần bộ nhớ dành cho runtime và các processor giữ trạng thái. Nếu giới hạn của memory limiter cao hơn giới hạn container, Kubernetes vẫn có thể OOM-kill tiến trình trước khi limiter can thiệp. Nếu đặt quá thấp, collector có thể liên tục từ chối dữ liệu và làm tăng retry ở upstream.

### Batch processor

Batch processor gom nhiều span thành một lô trước khi chuyển sang exporter. Ghi theo lô thường hiệu quả hơn gửi từng span riêng lẻ, đặc biệt khi storage có chi phí cố định cho mỗi request.

Các tham số thường cần điều chỉnh gồm:

- `timeout`: khoảng chờ tối đa trước khi phát batch dù chưa đủ số lượng mong muốn.
- `send_batch_size`: số phần tử mục tiêu để phát batch.
- `send_batch_max_size`: giới hạn trên của kích thước batch nếu được cấu hình.

Batch lớn có thể tăng hiệu quả throughput nhưng cũng làm tăng bộ nhớ tạm và độ trễ chờ. Batch nhỏ giảm thời gian chờ nhưng tăng số lần gọi exporter và tải backend. Nên đo throughput, latency và bộ nhớ với workload đại diện trước khi chọn giá trị.

### Attributes và resource processing

Attributes processor có thể thêm, cập nhật, hash hoặc xóa thuộc tính span. Resource processor xử lý thuộc tính cấp resource. Chúng hữu ích khi chuẩn hóa môi trường, bổ sung metadata hoặc loại bỏ trường nhạy cảm trước khi ghi.

Ví dụ, có thể bổ sung thuộc tính môi trường bằng cách xử lý resource, hoặc xóa một thuộc tính chứa dữ liệu không được phép lưu. Cần xác định rõ thuộc tính thuộc resource hay span; đặt nhầm cấp có thể làm truy vấn theo service hoặc lọc dữ liệu không như mong đợi.

Không nên dùng processor để đưa dữ liệu cá nhân, access token, mật khẩu hoặc payload request vào trace. Nếu span chứa dữ liệu nhạy cảm từ instrumentation, hãy loại bỏ ở nguồn hoặc áp dụng chính sách xóa trước exporter. Việc xóa ở collector cũng cần được kiểm tra để bảo đảm không có đường ingest khác bỏ qua processor đó.

### Filter processor

Filter processor loại bỏ span hoặc telemetry theo điều kiện. Đây là công cụ hữu ích để giảm dữ liệu không có giá trị, nhưng filter quá rộng có thể làm trace mất mắt xích hoặc bỏ toàn bộ trace cần điều tra.

Trước khi triển khai filter, hãy kiểm tra:

- Điều kiện áp dụng ở cấp span, event hay resource.
- Các service và operation bị ảnh hưởng.
- Hành vi khi thuộc tính không tồn tại.
- Tác động đến trace lỗi, trace chậm và trace kiểm toán.
- Số lượng span bị drop sau khi bật chính sách.

Nên triển khai chính sách lọc có kiểm soát, quan sát số span bị loại và có khả năng quay lại cấu hình trước nếu ảnh hưởng đến khả năng điều tra.

### Sampling processor

Tail sampling processor giữ trạng thái trace để quyết định sau khi đã nhận đủ dữ liệu cần thiết. Chính sách có thể ưu tiên trace lỗi, trace chậm hoặc một tỷ lệ trace bình thường. Do phải gom các span cùng trace, processor này tiêu thụ bộ nhớ và đòi hỏi định tuyến theo Trace ID khi chạy nhiều replica.

Head sampling thường diễn ra ở SDK trước khi span đến collector. Remote sampling của Jaeger cung cấp chính sách cho SDK. Tail sampling là xử lý tại collector và cần cấu hình cẩn thận về thời gian chờ, giới hạn trace đang giữ và chiến lược cân bằng tải. Không nên nhầm lẫn việc collector nhận ít span do head sampling với việc processor chủ động loại span sau khi nhận.

## 4. Exporter: chuyển span đến storage

Exporter là chặng cuối của pipeline. Trong Jaeger v2, `jaeger_storage_exporter` ghi span vào backend đã khai báo qua `jaeger_storage` extension. Exporter tham chiếu tên backend để xác định nơi ghi.

Mô hình trực tiếp:

```mermaid
flowchart LR
    A["OTLP receiver"] --> B["Processor chain"]
    B --> C["jaeger_storage_exporter"]
    C --> D["jaeger_storage extension"]
    D --> E["Trace backend"]
    E --> F["Jaeger Query"]
```

Cấu hình tối giản minh họa mối liên kết giữa pipeline, storage extension và exporter:

```yaml
service:
  extensions: [jaeger_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 50000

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
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
```

Đây là cấu hình minh họa cho luồng ingest với memory backend. Dữ liệu memory mất khi tiến trình dừng, vì vậy chỉ phù hợp cho phát triển hoặc kiểm thử. Với production, thay backend bằng loại storage được hỗ trợ trong phiên bản triển khai và cấu hình endpoint, xác thực, TLS, index cùng retention tương ứng.

Tên backend `primary` phải khớp giữa storage extension và exporter. Nếu Query extension cũng chạy trong cùng cấu hình, Query phải tham chiếu đúng backend đó. Một cấu hình hợp lệ về cú pháp nhưng trỏ exporter và query đến hai backend khác nhau có thể tạo ra tình huống collector ghi thành công mà người dùng không tìm thấy trace trong UI.

### Storage exporter không phải Query

Storage exporter chỉ chịu trách nhiệm ghi. Nó không cung cấp chức năng tìm kiếm cho ứng dụng và cũng không thay thế Query API. Query đọc backend đã cấu hình để tìm trace theo service, operation, thời gian, duration hoặc tag.

Việc tách trách nhiệm này giúp scale độc lập và đơn giản hóa điều tra:

- Nếu receiver không có span, điều tra SDK, mạng và endpoint.
- Nếu receiver có span nhưng exporter thất bại, điều tra pipeline và storage.
- Nếu exporter ghi thành công nhưng query không tìm thấy, kiểm tra backend, index, retention, phạm vi thời gian và cấu hình Query.

## 5. Ghi trực tiếp hay qua Kafka?

Jaeger có thể ghi span trực tiếp vào storage hoặc dùng Kafka làm lớp đệm giữa collector và ingester. Hai mô hình đáp ứng những nhu cầu vận hành khác nhau.

### Ghi trực tiếp vào storage

```mermaid
flowchart LR
    A["Ứng dụng / OTel Collector"] --> B["Jaeger Collector"]
    B --> C["Storage exporter"]
    C --> D["Trace storage"]
    D --> E["Query"]
```

Mô hình trực tiếp có ít thành phần, dễ triển khai và độ trễ thấp. Storage phải xử lý cả lưu lượng trung bình lẫn các đỉnh tải. Nếu storage chậm hoặc tạm ngừng, exporter có thể retry hoặc queue theo cấu hình; khi queue đầy, backpressure hoặc lỗi export có thể truyền ngược về upstream.

Mô hình này phù hợp khi storage có năng lực đủ lớn, thời gian gián đoạn ngắn và yêu cầu vận hành ưu tiên sự đơn giản. Cần kiểm tra giới hạn kết nối, throughput ghi, latency, số lần retry và dropped spans.

### Kafka và ingester

Khi cần tách tốc độ nhận trace khỏi tốc độ ghi storage, collector có thể xuất OTLP span vào Kafka. Một tiến trình Jaeger ingester đọc message từ Kafka rồi chuyển qua pipeline khác để ghi storage.

```mermaid
flowchart LR
    A["Ứng dụng"] -->|OTLP| B["Jaeger Collector"]
    B --> C["Kafka exporter"]
    C --> D["Kafka topic"]
    D --> E["Jaeger Ingester"]
    E --> F["Storage exporter"]
    F --> G["Trace storage"]
    G --> H["Jaeger Query"]
```

Kafka giúp hấp thụ dao động lưu lượng và tạo khoảng đệm khi storage chậm hoặc tạm thời không khả dụng. Collector có thể tiếp tục nhận dữ liệu trong giới hạn khả năng ghi Kafka; ingester tiêu thụ message theo tốc độ mà storage cho phép.

Kafka không tự động giải quyết mọi vấn đề durability. Cần cấu hình replication, acknowledgment, retention, dung lượng topic, quota, bảo mật và cảnh báo consumer lag. Khi topic đầy hoặc Kafka không khả dụng, collector vẫn có thể bị backpressure hoặc từ chối dữ liệu. Ingester cũng cần xử lý lỗi ghi và khả năng đọc lại message theo chính sách consumer.

Mô hình Kafka thường có hai pipeline:

- **Pipeline collector:** OTLP receiver → processor → Kafka exporter.
- **Pipeline ingester:** Kafka receiver → processor → Jaeger storage exporter.

Các component Kafka phải dùng cùng topic, encoding và schema tương thích. Với OpenTelemetry Collector, encoding OTLP Protobuf là lựa chọn phổ biến để trao đổi trace OTLP. Cần kiểm tra cấu hình Kafka receiver/exporter và phiên bản component được đóng gói trong Jaeger v2 đang dùng.

### Khi nào nên dùng từng mô hình?

| Tiêu chí | Ghi trực tiếp | Qua Kafka |
|---|---|---|
| Độ phức tạp | Ít thành phần, dễ vận hành | Cần quản lý Kafka và ingester |
| Độ trễ | Thường thấp hơn | Có thêm bước ghi và đọc queue |
| Hấp thụ đỉnh tải | Phụ thuộc queue và storage | Kafka có thể buffer theo dung lượng topic |
| Storage gián đoạn | Có thể làm exporter retry hoặc queue đầy | Kafka giữ message trong thời hạn retention nếu cấu hình đúng |
| Scale | Scale collector và storage theo tải | Scale collector, ingester và storage riêng |
| Quan sát | Tập trung vào exporter và storage | Thêm topic, partition, consumer lag và retry |

Chọn Kafka khi lợi ích của việc tách ingest khỏi storage đủ lớn để bù chi phí vận hành. Với workload vừa phải, đường ghi trực tiếp thường dễ hiểu và dễ xử lý sự cố hơn.

## 6. Queue, retry và ý nghĩa của xác nhận

Khi exporter không thể ghi ngay, queue và retry có thể giúp chịu được lỗi tạm thời. Tuy nhiên, queue trong bộ nhớ không tương đương với một log bền vững. Nếu collector bị OOM, pod bị xóa hoặc node mất, dữ liệu chỉ nằm trong bộ nhớ có thể biến mất.

Cần phân biệt:

- **Retry:** thử lại khi thao tác export thất bại tạm thời.
- **Queue:** giữ batch chờ exporter xử lý, giúp tách tốc độ nhận và ghi trong một khoảng thời gian.
- **Persistent queue:** lưu trạng thái queue trên đĩa để giảm nguy cơ mất dữ liệu khi tiến trình khởi động lại, nếu exporter và phiên bản hỗ trợ.
- **Kafka:** hàng đợi phân tán bên ngoài với replication và retention được quản lý độc lập.
- **Acknowledgment:** tín hiệu cho upstream biết một lần gửi đã được chấp nhận ở một ranh giới cụ thể.

Một request OTLP thành công không phải lúc nào cũng đồng nghĩa span đã được ghi bền vững vào storage. Nếu exporter dùng queue bất đồng bộ, pipeline có thể xác nhận sau khi batch được đưa vào queue, trong khi thao tác ghi thực tế diễn ra sau đó. Nếu cần chờ kết quả ghi, Jaeger storage exporter có tùy chọn `wait_for_result`; hãy kiểm tra hướng dẫn Data Durability của đúng phiên bản và các ràng buộc với batch/queue trước khi bật.

Không có một cài đặt retry duy nhất bảo đảm không mất dữ liệu. Thiết kế cần xác định rõ:

1. Khi nào receiver được phép trả thành công cho client.
2. Queue nằm trong bộ nhớ, trên đĩa hay trong Kafka.
3. Số lần retry, thời gian backoff và hành vi khi hết retry.
4. Điều gì xảy ra khi queue đầy hoặc backend ngừng hoạt động lâu.
5. Cách phát hiện và xử lý batch bị từ chối hoặc bị drop.
6. Mức mất dữ liệu chấp nhận được khi collector, node hoặc storage gặp sự cố.

### Backpressure

Backpressure xuất hiện khi downstream xử lý chậm hơn upstream gửi dữ liệu. Ví dụ, storage chỉ ghi được 20.000 span/giây trong khi collector nhận 35.000 span/giây. Hàng đợi sẽ tăng dần; nếu không giảm tải hoặc tăng năng lực downstream, queue cuối cùng sẽ đầy.

Khi gặp backpressure:

- Theo dõi exporter send latency, send failures, retry và queue utilization.
- Kiểm tra storage latency, CPU, disk I/O, giới hạn kết nối và throttling.
- Giảm tải bằng cách điều chỉnh sampling có chủ đích, xử lý batch hoặc scale backend.
- Không tăng queue vô hạn; queue lớn làm tăng RAM hoặc dung lượng đĩa và có thể chỉ trì hoãn sự cố.
- Kiểm tra upstream có retry đúng cách và không tạo vòng lặp retry gây quá tải.

## 7. Mở rộng collector và định tuyến dữ liệu

Collector thường có thể chạy nhiều replica để tăng throughput và khả năng sẵn sàng. Với pipeline chỉ gồm receiver, processor stateless và exporter, các replica thường xử lý độc lập. Kubernetes Service có thể phân phối kết nối đến các pod collector.

Tuy nhiên, không phải processor nào cũng stateless. Tail sampling cần gom span của cùng một trace trước khi ra quyết định. Nếu các span thuộc cùng Trace ID bị gửi đến nhiều replica khác nhau, mỗi replica có thể chỉ nhìn thấy một phần trace. Khi đó sampling decision có thể sai.

Với tail sampling, cần dùng chiến lược định tuyến theo Trace ID để các span của cùng trace đến cùng collector replica, thường thông qua load-balancing exporter/collector gateway được cấu hình phù hợp. Cũng cần giới hạn thời gian giữ trace, số trace đang chờ, memory và cách xử lý khi một replica mất.

Các yếu tố ảnh hưởng khả năng mở rộng:

- Số span mỗi giây và kích thước trung bình của span.
- Số resource/service khác nhau và cardinality của attributes.
- Processor có giữ trạng thái hay không.
- Batch size, queue capacity và số exporter consumer.
- Throughput và latency của storage.
- Tỷ lệ lỗi export và thời gian retry.
- Cách cân bằng tải giữa các replica.

Đo tải bằng dữ liệu đại diện. Một workload có ít span nhưng attributes rất lớn có thể tiêu thụ nhiều bộ nhớ và băng thông hơn workload có số span tương tự nhưng payload nhỏ.

## 8. Triển khai collector trên Kubernetes

Trong Kubernetes, collector thường chạy dưới dạng Deployment phía gateway hoặc một Collector agent gần workload. Jaeger v2 collector có thể được triển khai thành Deployment với Service nội bộ để các ứng dụng hoặc OTel gateway gửi OTLP.

Kiến trúc tham khảo:

```mermaid
flowchart TB
    subgraph AppNS["Namespace ứng dụng"]
      A["Application Pods<br/>OpenTelemetry SDK"]
      B["OTel Agent / DaemonSet"]
      A --> B
    end
    B -->|OTLP| C["Jaeger Collector Service"]
    C --> D1["Collector Pod 1"]
    C --> D2["Collector Pod 2"]
    C --> D3["Collector Pod 3"]
    D1 --> E["Storage exporter"]
    D2 --> E
    D3 --> E
    E --> F["Trace storage"]
    F --> G["Jaeger Query"]
```

Các cấu phần quan trọng:

- **Deployment:** chạy một hoặc nhiều replica collector. Dùng rolling update có kiểm soát để tránh gián đoạn ingest.
- **Service:** cung cấp DNS ổn định và cổng OTLP cho ứng dụng/gateway.
- **ConfigMap:** chứa cấu hình pipeline Jaeger v2. Mount file và khởi chạy binary với tham số `--config`.
- **Secret:** lưu credential, certificate và khóa cần thiết. Không ghi secret trực tiếp vào ConfigMap hoặc image.
- **Resource requests/limits:** cấp CPU/RAM theo throughput và processor. Tail sampling hoặc queue lớn cần nhiều RAM hơn.
- **Probes:** cấu hình health check theo extension và endpoint được bật trong phiên bản triển khai.
- **NetworkPolicy:** chỉ cho phép workload cần thiết truy cập cổng ingest.
- **PodDisruptionBudget và topology spread:** giảm nguy cơ mất toàn bộ replica trong một đợt bảo trì hoặc sự cố node.

Ví dụ Service nội bộ cho hai giao thức OTLP:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-collector
  namespace: observability
spec:
  selector:
    app: jaeger-collector
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
  type: ClusterIP
```

Selector phải khớp label của pod collector. Service chỉ định tuyến đến pod; nó không xác minh rằng receiver trong Jaeger đã mở cổng tương ứng. Vì vậy cần kiểm tra đồng thời Service, EndpointSlice, pod readiness và cấu hình receiver.

### Readiness và graceful shutdown

Khi pod bị terminate, collector cần có thời gian dừng nhận kết nối mới, hoàn tất hoặc flush batch đang chờ và đóng kết nối backend. Cấu hình termination grace period phải phù hợp với thời gian flush tối đa. Nếu pod bị kill ngay khi còn batch trong bộ nhớ, các span đó có thể mất.

Readiness nên phản ánh khả năng nhận traffic theo chính sách vận hành. Liveness chỉ nên khởi động lại tiến trình khi nó thực sự không thể phục hồi; probe quá nhạy có thể tạo vòng lặp restart và làm mất queue trong bộ nhớ. Nếu dùng persistent queue hoặc Kafka, vẫn cần xác minh trạng thái phục hồi và consumer trước khi coi hệ thống đã ổn định.

## 9. Quan sát sức khỏe collector

Collector cần được giám sát như một dịch vụ quan trọng. Chỉ theo dõi CPU và RAM không đủ để biết trace có được ghi thành công hay không. Cần quan sát số span nhận, số span xuất, số span bị drop, lỗi export, độ trễ, queue và tình trạng storage.

Các metric OpenTelemetry Collector thường gặp gồm:

| Metric | Ý nghĩa |
|---|---|
| `otelcol_receiver_accepted_spans` | Số span receiver đã chấp nhận |
| `otelcol_receiver_refused_spans` | Số span receiver từ chối |
| `otelcol_processor_dropped_spans` | Số span bị processor loại bỏ |
| `otelcol_exporter_sent_spans` | Số span exporter gửi thành công |
| `otelcol_exporter_send_failed_spans` | Số span gửi thất bại ở exporter |
| `otelcol_exporter_queue_size` | Số phần tử đang chờ trong queue, nếu queue metric được bật |
| `otelcol_exporter_queue_capacity` | Dung lượng queue, nếu được xuất metric |

Tên metric và nhãn có thể khác theo phiên bản Collector, cách cấu hình internal telemetry và exporter. Hãy kiểm tra metric thực tế trước khi tạo alert. Quan trọng hơn tên metric là mối quan hệ giữa các số liệu: nếu accepted tăng nhưng sent không tăng và send_failed tăng, vấn đề nhiều khả năng nằm sau receiver.

Nên theo dõi thêm:

- CPU, memory, GC, restart count, OOMKilled và throttling của pod.
- Throughput và latency của storage.
- Kafka producer errors, topic utilization, consumer lag và số message retry nếu có Kafka.
- Batch timeout, queue utilization và thời gian export.
- Số span theo service, operation và trạng thái lỗi.
- Tỷ lệ trace xuất hiện được trong Query sau một request kiểm thử.

Jaeger v2 có thể bật health check extension và endpoint metrics nội bộ theo cấu hình. Cần xác nhận cổng và đường dẫn được mở trong file cấu hình; không nên giả định mọi endpoint mặc định đều được bật hoặc có thể truy cập từ bên ngoài cluster.

## 10. Quy trình chẩn đoán lỗi ingest và ghi dữ liệu

Khi trace không xuất hiện, hãy kiểm tra lần lượt từ upstream đến storage. Ghi lại Trace ID, thời điểm, service và endpoint của request kiểm thử để đối chiếu log và metric.

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| SDK báo lỗi kết nối | DNS, Service, port, protocol hoặc TLS sai | Kiểm tra endpoint OTLP, NetworkPolicy, Service port và receiver protocol |
| Không có span ở receiver | SDK chưa instrument, sampling ở SDK hoặc request không đến collector | Kiểm tra exporter SDK, sampling decision và log receiver |
| Receiver chấp nhận nhưng processor drop nhiều | Filter, memory limiter hoặc tail sampling | Đọc cấu hình processor và metric dropped/refused |
| Exporter gửi thất bại | Storage không khả dụng, credential sai, index lỗi hoặc giới hạn kết nối | Kiểm tra log exporter, storage health, TLS, auth và backend metrics |
| Queue tăng liên tục | Storage chậm hơn tốc độ ingest hoặc retry kéo dài | Kiểm tra throughput, latency, queue capacity và downstream |
| Collector OOM/restart | Batch/queue quá lớn, tail sampling giữ nhiều trace hoặc tải vượt năng lực | Kiểm tra memory, resource limits, processor state và tải theo pod |
| Exporter thành công nhưng UI trống | Query đọc sai backend hoặc truy vấn sai điều kiện | So sánh cấu hình storage exporter và Query, kiểm tra service/time range/index |
| Mất trace khi rollout | Batch trong bộ nhớ chưa flush hoặc pod bị dừng đột ngột | Kiểm tra shutdown, termination grace period và persistent queue |

### Điều tra theo từng chặng

**Bước 1 — Xác nhận ứng dụng phát dữ liệu.** Kiểm tra OpenTelemetry SDK được khởi tạo, exporter được bật, endpoint đúng và sampling decision cho phép trace được gửi. Log trace ID ở ứng dụng để đối chiếu.

**Bước 2 — Kiểm tra kết nối đến receiver.** Từ môi trường có quyền truy cập, xác minh DNS Service, port 4317/4318, giao thức gRPC/HTTP, TLS và NetworkPolicy. Với OTLP/HTTP, kiểm tra endpoint signal-specific `/v1/traces`.

**Bước 3 — Đối chiếu receiver metrics.** Kiểm tra accepted và refused spans theo receiver, protocol và pod. Nếu không tăng, dữ liệu chưa tới hoặc receiver từ chối trước khi vào pipeline.

**Bước 4 — Kiểm tra processor.** So sánh số span trước và sau processor. Kiểm tra filter condition, memory limiter, tail sampling decision và cấu hình batch. Xác định span bị drop có phải hành vi mong muốn không.

**Bước 5 — Kiểm tra exporter.** Xem log và metric send success/failure, retry, queue depth và latency. Nếu lỗi tăng, xác minh backend, credential, TLS, giới hạn kết nối và dung lượng.

**Bước 6 — Kiểm tra storage.** Kiểm tra backend có ghi được index/record, có vượt quota hoặc retention không, và storage extension có dùng đúng cấu hình backend. Với Kafka, kiểm tra topic và consumer lag của ingester.

**Bước 7 — Kiểm tra Query.** Xác nhận Query đọc cùng backend mà exporter ghi. Tìm theo Trace ID nếu API hỗ trợ, mở rộng khoảng thời gian và xác minh service name. Một truy vấn sai phạm vi thời gian có thể làm trace trông như đã mất.

**Bước 8 — Kiểm tra sau thay đổi.** Gửi lại request kiểm thử, so sánh accepted, sent, storage và query. Ghi nhận thay đổi nào đã khôi phục dữ liệu trước khi áp dụng rộng.

## 11. Ví dụ: collector nhận trace nhưng storage chậm

Giả sử ba replica collector nhận tổng cộng 30.000 span/giây. Storage chỉ duy trì được 18.000 span/giây trong thời gian tải cao. Sau vài phút, exporter queue tăng đều, send latency tăng và số lần retry bắt đầu xuất hiện.

Một quy trình xử lý có kiểm soát:

1. Xác nhận accepted spans vẫn tăng, nghĩa là receiver còn nhận được dữ liệu.
2. Kiểm tra processor dropped spans để biết filter hoặc memory limiter có loại dữ liệu hay không.
3. Đối chiếu exporter sent/failed spans và queue utilization để xác nhận nút nghẽn ở exporter/downstream.
4. Kiểm tra storage CPU, I/O, write latency, index và giới hạn kết nối.
5. Nếu storage có thể mở rộng, tăng năng lực backend và theo dõi queue có giảm hay không.
6. Nếu cần hấp thụ đỉnh tải trong khi storage phục hồi, cân nhắc Kafka và ingester với retention/replication phù hợp.
7. Chỉ thay đổi sampling khi đã đánh giá tác động đến khả năng điều tra và có chính sách giữ trace lỗi quan trọng.

Nếu queue là bộ nhớ và collector restart trong lúc queue đang đầy, dữ liệu chưa export có thể mất. Tăng queue chỉ kéo dài thời gian trước khi đầy; nó không giải quyết sự chênh lệch throughput lâu dài. Cần xử lý nguyên nhân ở storage hoặc bổ sung một lớp đệm bền vững.

## 12. Checklist cấu hình và vận hành

Trước khi đưa Jaeger v2 Collector vào production, hãy xác nhận:

- [ ] SDK gửi đúng OTLP protocol, endpoint và signal path.
- [ ] Receiver được khai báo trong pipeline traces và bind đúng interface/port.
- [ ] Resource có `service.name` ổn định và metadata cần thiết.
- [ ] Processor được sắp xếp hợp lý; memory limiter phù hợp với container.
- [ ] Batch size và timeout được kiểm thử với lưu lượng đại diện.
- [ ] Filter và sampling policy không loại nhầm trace cần điều tra.
- [ ] Storage exporter trỏ đến backend đã khai báo trong storage extension.
- [ ] Query extension đọc cùng backend mà exporter ghi.
- [ ] Queue, retry, acknowledgment và durability được hiểu rõ.
- [ ] Kafka topic, encoding, replication, retention và ingester được giám sát nếu sử dụng.
- [ ] Collector replica có resource requests/limits, probes và shutdown grace period phù hợp.
- [ ] Tail sampling có định tuyến theo Trace ID khi chạy nhiều replica.
- [ ] Metrics, logs, alerts và request kiểm thử xác nhận được luồng từ ingest đến query.
- [ ] OTLP endpoint và Query/UI được bảo vệ bằng NetworkPolicy, TLS và xác thực phù hợp.

## Kết luận

Jaeger v2 Collector là điểm nhận và chuyển trace vào hệ thống lưu trữ. Receiver tiếp nhận OTLP, processor áp dụng chính sách xử lý, exporter ghi vào storage hoặc chuyển dữ liệu qua Kafka để ingester xử lý. Chất lượng đường ingest phụ thuộc vào cấu hình pipeline, năng lực downstream, backpressure, retry, queue và cách xác nhận dữ liệu. Khi tách rõ từng chặng và giám sát số span nhận, xử lý, xuất cùng tình trạng storage, người vận hành có thể mở rộng collector và tìm nguyên nhân trace bị thiếu một cách có hệ thống.

## Tài liệu tham khảo

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 — Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/data-durability/)
- [Jaeger v2 — Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Scaling](https://opentelemetry.io/docs/collector/scaling/)
