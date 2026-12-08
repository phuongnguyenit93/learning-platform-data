# Nạp cấu hình bằng --config và ghi đè có kiểm soát bằng --set

Jaeger v2 sử dụng cấu hình YAML theo định dạng OpenTelemetry Collector. File YAML mô tả receiver, processor, exporter, connector, extension và phần service liên kết các thành phần thành pipeline. Khi khởi chạy, Jaeger nạp cấu hình bằng cờ `--config`. Với một thay đổi nhỏ theo môi trường hoặc một lần thử nghiệm, có thể ghi đè thuộc tính component bằng cờ `--set`.

Hai cách này phục vụ hai nhu cầu khác nhau. YAML phù hợp để mô tả cấu trúc đầy đủ, lưu trong Git và review. `--set` phù hợp với một vài giá trị scalar cần thay đổi tại thời điểm chạy. Kết hợp đúng cách giúp tái sử dụng cấu hình nền, điều chỉnh endpoint theo môi trường và giảm số file YAML gần giống nhau.

Bài học hướng dẫn cấu trúc file cấu hình Jaeger v2, cách nạp một hoặc nhiều nguồn bằng `--config`, ghi đè thuộc tính bằng `--set`, nội suy biến môi trường, xác minh cấu hình và xử lý lỗi thường gặp. Các ví dụ bám theo Jaeger v2.23; hãy kiểm tra trợ giúp của đúng phiên bản binary trước khi dùng trong môi trường khác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của YAML trong cấu hình Jaeger v2.
- Phân biệt khai báo component với kích hoạt component trong pipeline.
- Nạp một file cấu hình bằng `--config`.
- Ghép nhiều file cấu hình dùng chung và cấu hình riêng theo môi trường.
- Ghi đè thuộc tính component bằng một hoặc nhiều cờ `--set`.
- Dùng biến môi trường bên trong YAML theo cú pháp config provider.
- Biết khi nào nên dùng YAML, `--config` hoặc `--set`.
- Kiểm tra cấu hình và chẩn đoán lỗi nạp file, sai component, endpoint hoặc thứ tự ưu tiên.

## 1. Cấu hình Jaeger v2 gồm những phần nào?

Jaeger v2 được xây dựng trên OpenTelemetry Collector. File YAML mô tả cách telemetry đi qua pipeline và các extension cung cấp chức năng riêng của Jaeger.

| Phần YAML | Vai trò |
|---|---|
| `receivers` | Khai báo điểm nhận trace, ví dụ OTLP/gRPC và OTLP/HTTP |
| `processors` | Khai báo xử lý span như batch, memory limiter, filter hoặc tail sampling |
| `exporters` | Khai báo nơi gửi span, ví dụ Jaeger storage exporter |
| `connectors` | Kết nối pipeline hoặc tạo luồng telemetry từ dữ liệu đầu vào |
| `extensions` | Khai báo storage, query/UI, remote sampling và health check |
| `service` | Kích hoạt extension và liên kết receiver, processor, exporter thành pipeline |

Cấu hình có hai bước logic:

1. **Định nghĩa component:** mô tả component và thuộc tính của nó trong phần tương ứng.
2. **Kích hoạt component:** tham chiếu component trong `service.extensions` hoặc `service.pipelines`.

Chỉ khai báo receiver không có nghĩa receiver tự động được bật. Receiver phải xuất hiện trong pipeline traces. Tương tự, khai báo extension không đủ để extension khởi động nếu chưa được đưa vào `service.extensions`.

`mermaid
flowchart LR
    A["Ứng dụng OpenTelemetry"] -->|OTLP| B["Receiver"]
    B --> C["Processor chain"]
    C --> D["Exporter"]
    D --> E["Jaeger storage"]
    E --> F["Jaeger Query / UI"]
    G["YAML + --config"] -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
    H["--set"] -.-> G
`

Cấu hình storage được chia sẻ giữa thành phần ghi và thành phần đọc. `jaeger_storage` extension đăng ký backend; `jaeger_storage_exporter` ghi span vào backend đã đăng ký; `jaeger_query` extension đọc cùng backend để phục vụ API và UI. Tên backend được tham chiếu phải nhất quán.

## 2. Tạo file YAML cấu hình

Tạo file `jaeger.yaml` với nội dung sau. Đây là ví dụ all-in-one sử dụng memory storage, OTLP receiver và Query UI:

```yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: local_memory
    http:
      endpoint: 0.0.0.0:16686
    grpc:
      endpoint: 0.0.0.0:16685

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory
```

Các điểm quan trọng:

- `service.extensions` bật storage extension và query extension.
- `service.pipelines.traces` xác định luồng: nhận từ `otlp`, xử lý bằng `batch`, rồi ghi bằng `jaeger_storage_exporter`.
- `jaeger_storage.backends.local_memory` khai báo memory backend với giới hạn 100.000 trace.
- `jaeger_query.storage.traces` và `jaeger_storage_exporter.trace_storage` cùng tham chiếu backend `local_memory`.
- OTLP receiver mở cổng 4317 cho gRPC và 4318 cho HTTP.
- Query mở HTTP trên 16686 và gRPC trên 16685.

Đây là cấu hình phục vụ phát triển hoặc kiểm thử. Memory storage mất dữ liệu khi tiến trình dừng. Với production, cần dùng storage bền vững phù hợp và bổ sung xác thực, TLS, retention, giám sát cùng giới hạn tài nguyên.

### Nạp file bằng --config

Từ thư mục chứa file, chạy trên PowerShell:

```powershell
jaeger --config .\jaeger.yaml
```

Trên Linux hoặc macOS:

```bash
jaeger --config ./jaeger.yaml
```

Jaeger nạp YAML và khởi chạy các component được kích hoạt trong `service`. Nếu file hợp lệ, tiến trình bắt đầu lắng nghe các endpoint đã cấu hình. Mở `http://localhost:16686` để truy cập UI; gửi trace đến `localhost:4317` hoặc `localhost:4318` theo protocol.

Khi chạy trong container, đường dẫn sau `--config` phải là đường dẫn bên trong container. Ví dụ PowerShell:

```powershell
$configPath = (Resolve-Path .\jaeger.yaml).Path
docker run --rm --name jaeger -p 16686:16686 -p 16685:16685 -p 4317:4317 -p 4318:4318 --mount "type=bind,source=$configPath,target=/jaeger/jaeger.yaml,readonly" cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 --config /jaeger/jaeger.yaml
```

File trên máy host được mount vào `/jaeger/jaeger.yaml`. Nếu container báo không tìm thấy file, kiểm tra đường dẫn nguồn, quyền đọc và đường dẫn đích trong container.

## 3. Nạp nhiều nguồn cấu hình

Jaeger v2 hỗ trợ lặp cờ `--config` để nạp nhiều nguồn. Cách này hữu ích khi muốn tách phần dùng chung khỏi phần riêng theo môi trường.

Ví dụ tổ chức:

- `base.yaml`: receiver, processor, exporter và pipeline dùng chung.
- `storage.yaml`: backend và storage extension.
- `production.yaml`: endpoint, TLS hoặc thiết lập riêng của production.

Lệnh minh họa:

```bash
jaeger --config=file:base.yaml --config=file:storage.yaml --config=file:production.yaml
```

Mỗi nguồn có thể chứa cấu hình đầy đủ hoặc một phần. Collector giải quyết các nguồn rồi hợp nhất thành cấu hình cuối cùng. Nếu kết quả hợp nhất thiếu component bắt buộc hoặc pipeline tham chiếu component chưa được khai báo, Jaeger sẽ báo lỗi khi xác thực hoặc khởi chạy.

Một nguồn cấu hình cũng có thể tham chiếu file khác bằng config provider. Ví dụ, một YAML có thể lấy phần exporter từ file riêng:

```yaml
exporters: ${file:exporters.yaml}
```

Nội dung file được tham chiếu phải có cấu trúc phù hợp với vị trí được chèn. Cách ghép này hữu ích khi một nhóm cấu hình có vòng đời hoặc quyền quản lý riêng, nhưng làm tăng số file cần theo dõi và kiểm tra.

Nên chia file theo trách nhiệm thực tế:

| File | Nội dung |
|---|---|
| `base.yaml` | Receiver, processor cơ bản và pipeline traces |
| `storage.yaml` | Storage extension và exporter ghi trace |
| `query.yaml` | Query extension, endpoint HTTP/gRPC và UI |
| `environment.yaml` | Endpoint, TLS và giá trị phụ thuộc môi trường |

Không tách file chỉ để tạo nhiều lớp cấu hình không cần thiết. Một file duy nhất dễ đọc thường tốt hơn khi cấu hình nhỏ. Khi chia file, hãy giữ quy ước đặt tên rõ ràng và ghi lại nguồn nào chịu trách nhiệm cho từng component.

## 4. Ghi đè thuộc tính bằng --set

`--set` cho phép truyền một thuộc tính component từ dòng lệnh. Đây là cách nhanh để thay đổi một giá trị scalar mà không phải sửa file YAML.

Ví dụ Jaeger v2 dùng `--set` để thay endpoint gRPC của OTLP receiver:

```bash
jaeger --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317
```

Ví dụ trên có thể dùng với cấu hình all-in-one được đóng gói sẵn trong binary. Jaeger nạp cấu hình mặc định rồi áp dụng override endpoint theo giá trị truyền vào.

Nếu đã có file YAML, kết hợp hai cách:

```bash
jaeger --config=jaeger.yaml --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317
```

Có thể dùng nhiều cờ `--set` để thay đổi nhiều thuộc tính:

```bash
jaeger --config=jaeger.yaml --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317 --set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318
```

Mỗi cờ biểu diễn một cặp thuộc tính và giá trị. Khi có cả file cấu hình lẫn `--set`, giá trị override được áp dụng với độ ưu tiên cao hơn cấu hình đã nạp.

### --set thay đổi thuộc tính, không thay cấu trúc pipeline

Cần phân biệt thay đổi giá trị và thêm component:

- Đổi endpoint của receiver đã khai báo: phù hợp với `--set`.
- Đổi timeout của batch processor đã khai báo: phù hợp với `--set`.
- Thêm receiver mới: phải khai báo receiver trong YAML và thêm nó vào pipeline.
- Thêm processor mới: phải khai báo processor và đặt nó trong danh sách `service.pipelines.traces.processors`.
- Thêm extension: phải khai báo extension và đưa vào `service.extensions`.

Nếu component chưa có trong cấu hình hiệu lực, `--set` không thể tự tạo toàn bộ cấu trúc và tự kích hoạt nó. Trợ giúp CLI của Jaeger mô tả `--set` là cách đặt thuộc tính cấu hình component; component phải tồn tại trong cấu hình.

### Những giới hạn thực tế

`--set` phù hợp với một vài giá trị đơn giản như endpoint, timeout hoặc giới hạn số lượng. Khi cần cấu trúc lồng nhau phức tạp, danh sách dài, TLS nhiều trường, processor có nhiều rule hoặc một pipeline mới, hãy dùng YAML.

Tránh dùng `--set` để truyền password, token hoặc private key. Giá trị dòng lệnh có thể xuất hiện trong shell history, process list hoặc log quản trị. Hãy dùng Secret, file được bảo vệ quyền truy cập hoặc cơ chế secret provider phù hợp.

## 5. Thứ tự ưu tiên và cấu hình hiệu lực

Khi Jaeger khởi chạy, cấu hình cuối cùng có thể được hình thành từ:

1. Cấu hình mặc định tích hợp trong binary nếu chạy chế độ mặc định all-in-one.
2. Một hoặc nhiều nguồn được chỉ định bằng `--config`.
3. Các override truyền bằng `--set`.

`--set` được hợp nhất sau khi các nguồn `--config` đã được giải quyết và hợp nhất, vì vậy nó dùng để ghi đè thuộc tính cụ thể. Với nhiều file cấu hình, hãy kiểm tra quy tắc merge của phiên bản Collector mà Jaeger đang đóng gói; không nên giả định mọi danh sách và map đều được thay thế theo cùng một cách.

Ví dụ: file nền đặt endpoint gRPC là `localhost:4317`, file môi trường đặt endpoint thành `jaeger-collector:4317`, rồi `--set` đặt thành `0.0.0.0:4317`. Giá trị override cuối cùng là giá trị dòng lệnh nếu đường dẫn thuộc tính hợp lệ và component có trong cấu hình hiệu lực.

| Nguồn | Mục đích | Khi nên dùng |
|---|---|---|
| Built-in default | Chạy all-in-one nhanh | Demo, local development |
| `--config` | Khai báo cấu trúc đầy đủ | Triển khai cần quản lý cấu hình rõ ràng |
| Nhiều `--config` | Chia cấu hình dùng chung và môi trường | Khi có ranh giới sở hữu hoặc vòng đời riêng |
| `--set` | Override thuộc tính cụ thể tại runtime | Thử nghiệm, thay endpoint hoặc tham số scalar |

Không nên dùng nhiều lớp override cho cùng một thuộc tính nếu không có lý do rõ ràng. Khi một giá trị có thể đến từ YAML, biến môi trường và `--set`, người vận hành cần biết nguồn nào có quyền quyết định cuối cùng.

## 6. Nội suy biến môi trường trong YAML

Jaeger v2 không đọc biến môi trường để cấu hình backend theo cách Jaeger v1 từng làm. Tuy nhiên, YAML của Jaeger v2 hỗ trợ tham chiếu biến môi trường qua config provider.

Ví dụ:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4318"
```

Cú pháp `${env:JAEGER_LISTEN_HOST:-localhost}` có nghĩa: nếu biến `JAEGER_LISTEN_HOST` được đặt thì dùng giá trị đó; nếu chưa được đặt thì dùng `localhost`.

Trên PowerShell:

```powershell
$env:JAEGER_LISTEN_HOST = "127.0.0.1"
jaeger --config .\jaeger.yaml
```

Trong container cần nhận kết nối từ bên ngoài container, endpoint thường phải bind vào interface phù hợp, ví dụ đặt `JAEGER_LISTEN_HOST=0.0.0.0`. Chỉ bind `0.0.0.0` khi mạng và firewall được cấu hình để giới hạn nguồn truy cập; không nên vô tình phơi bày endpoint ingest ra mạng công cộng.

Cũng cần phân biệt hai nhóm biến:

- **Biến được tham chiếu trong YAML:** được khai báo rõ qua cú pháp `${env:...}`; Jaeger đọc chúng khi giải quyết cấu hình.
- **Biến môi trường của OpenTelemetry Go SDK:** một số biến như `OTEL_EXPORTER_OTLP_ENDPOINT` điều khiển hành vi SDK được dùng bên trong tiến trình Jaeger.

Không nên suy luận rằng mọi biến môi trường cấu hình Jaeger v1 đều tiếp tục hoạt động trong Jaeger v2. Khi chuyển từ v1 sang v2, hãy chuyển cấu hình sang YAML và chỉ giữ biến môi trường có cơ chế hỗ trợ được tài liệu xác nhận.

## 7. Ví dụ: một file nền, hai môi trường

Giả sử nhóm vận hành cần cùng một pipeline traces cho local và staging. Phần cấu trúc receiver, processor, exporter và storage không thay đổi; chỉ endpoint bind và một số tham số thay đổi.

File `base.yaml`:

```yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 50000
  jaeger_query:
    storage:
      traces: local_memory
    http:
      endpoint: localhost:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: localhost:4317
      http:
        endpoint: localhost:4318

processors:
  batch:
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory
```

Ở local, chạy file trực tiếp:

```powershell
jaeger --config .\base.yaml
```

Ở staging, có thể ghép file nền với file môi trường:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

extensions:
  jaeger_query:
    http:
      endpoint: 0.0.0.0:16686
```

Lưu phần cấu hình này thành `staging.yaml`, rồi chạy:

```bash
jaeger --config=file:base.yaml --config=file:staging.yaml
```

Nếu chỉ cần đổi endpoint cho một lần chạy và không muốn tạo file riêng, sử dụng `--set`:

```bash
jaeger --config=base.yaml --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317 --set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318
```

Đây là ví dụ minh họa cách tổ chức cấu hình, không phải khuyến nghị dùng memory storage cho staging production. Nếu staging cần giữ trace qua lần restart hoặc phục vụ nhiều nhóm kiểm thử, hãy dùng backend bền vững và kiểm soát quyền truy cập phù hợp.

## 8. Xác thực và xem cấu hình đã nạp

Trước khi chạy trong môi trường dùng chung, hãy xác minh file và cấu hình hiệu lực.

### Kiểm tra cú pháp và component

Jaeger v2 có lệnh `validate` để kiểm tra cấu hình mà không khởi chạy collector:

```powershell
jaeger validate --config .\jaeger.yaml
```

Nếu cấu hình không hợp lệ, đọc lỗi để xác định component hoặc thuộc tính bị sai. Những lỗi thường gặp gồm:

- Component type không có trong bản build Jaeger.
- Pipeline tham chiếu receiver, processor hoặc exporter chưa khai báo.
- Extension được khai báo nhưng chưa được kích hoạt trong `service.extensions`.
- Receiver hoặc exporter có cấu hình không đúng schema.
- Query và exporter tham chiếu tên storage backend khác nhau.
- File cấu hình được mount sai đường dẫn hoặc không có quyền đọc.

Để kiểm tra component có trong binary, dùng lệnh:

```powershell
jaeger components
```

Lệnh này hữu ích khi sao chép cấu hình từ ví dụ dùng distribution khác. Một Collector component có trong bản OpenTelemetry Collector đầy đủ chưa chắc đã được đóng gói trong Jaeger binary.

### Xem cấu hình hiệu lực

Jaeger có lệnh `print-config` để in cấu hình đã giải quyết. Tùy phiên bản và feature gate, có thể cần bật `otelcol.printInitialConfig`. Đây là chức năng phục vụ kiểm tra; tài liệu OpenTelemetry đánh dấu việc in cấu hình cuối cùng là tính năng thử nghiệm, nên cần xác nhận cú pháp của binary hiện tại.

Ví dụ tham khảo:

```bash
jaeger print-config --feature-gates=otelcol.printInitialConfig --config=file:jaeger.yaml
```

Ở chế độ mặc định, các trường nhạy cảm được che. Không chia sẻ bản cấu hình đã bỏ che secrets trong ticket, log hoặc tài liệu công khai. Nếu binary báo feature gate không tồn tại, hãy xem `jaeger print-config --help` và tài liệu đúng phiên bản.

### Quy trình kiểm tra trước khi khởi chạy

1. Kiểm tra đường dẫn và quyền đọc của tất cả file `--config`.
2. Xác nhận component có trong Jaeger binary bằng `jaeger components`.
3. Xác nhận mỗi receiver, processor, exporter đã được khai báo và kích hoạt đúng pipeline.
4. Xác nhận extension được kích hoạt trong `service.extensions`.
5. Chạy `jaeger validate` với cùng nguồn cấu hình sẽ dùng khi chạy thật.
6. Đối chiếu endpoint, TLS, backend storage và biến môi trường.
7. Khởi chạy Jaeger, đọc log và gửi một trace thử nghiệm.
8. Tìm trace trong Query/UI để xác nhận đường đi từ receiver đến storage hoạt động.

Khi dùng `--set`, hãy xác thực bằng đúng bộ cờ đó. Một file YAML có thể hợp lệ trong khi override làm giá trị thành sai định dạng hoặc endpoint không thể bind.

## 9. Chẩn đoán lỗi cấu hình

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Jaeger báo không tìm thấy file | Đường dẫn host hoặc đường dẫn mount trong container sai | Kiểm tra đường dẫn sau `--config` trong filesystem của tiến trình |
| YAML parse error | Thụt lề, dấu nháy hoặc kiểu dữ liệu không hợp lệ | Kiểm tra dòng báo lỗi và chạy lại `jaeger validate` |
| Unknown component | Component không được đóng gói trong Jaeger binary hoặc sai tên | Chạy `jaeger components`, kiểm tra tên và phiên bản |
| Receiver không mở cổng | Receiver chưa được kích hoạt trong pipeline hoặc endpoint sai | Kiểm tra `service.pipelines.traces.receivers` và receiver endpoint |
| Query UI không hoạt động | Query extension chưa được kích hoạt hoặc HTTP endpoint không đúng | Kiểm tra `service.extensions`, `jaeger_query.http.endpoint` và port mapping |
| Không tìm thấy trace sau khi ingest | Exporter và Query dùng backend khác nhau | So sánh `trace_storage` với `jaeger_query.storage.traces` |
| Override không có tác dụng | Sai đường dẫn thuộc tính, component chưa có hoặc giá trị bị ghi đè ở nguồn khác | Kiểm tra `--help`, cấu hình nền và thứ tự `--config`/`--set` |
| Override tạo cấu hình không hợp lệ | Giá trị sai kiểu hoặc cấu trúc phức tạp không phù hợp với `--set` | Chuyển thay đổi sang YAML và chạy validate |
| Giá trị biến môi trường vẫn là mặc định | Biến chưa được đặt trong môi trường của tiến trình hoặc cú pháp provider sai | Kiểm tra `$env:NAME`, cú pháp `${env:NAME:-default}` và cách khởi chạy |
| Thay file nhưng hành vi không đổi | Tiến trình vẫn dùng cấu hình đã nạp trước đó | Kiểm tra command line của process và khởi động lại theo quy trình triển khai |

### Ví dụ lỗi do component chưa được kích hoạt

Một file có receiver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
```

nhưng không có `service.pipelines.traces` tham chiếu `otlp`. Receiver được định nghĩa nhưng chưa tham gia pipeline, nên ứng dụng không thể gửi trace qua pipeline đó.

Cấu hình tối thiểu phải có:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Tương tự, nếu khai báo `jaeger_query` nhưng bỏ nó khỏi `service.extensions`, Query/UI có thể không được khởi chạy. Luôn kiểm tra cả phần khai báo và phần kích hoạt.

## 10. Quản lý cấu hình trong Git và môi trường triển khai

Cấu hình Jaeger ảnh hưởng trực tiếp đến việc nhận, lọc, lưu và truy vấn trace. Nên xem YAML như mã nguồn vận hành:

- Lưu file cấu hình trong hệ thống quản lý phiên bản.
- Dùng review để kiểm tra thay đổi endpoint, sampling, filter, storage và TLS.
- Không commit password, token hoặc private key.
- Tách cấu hình chung khỏi phần khác nhau theo môi trường khi việc chia file thực sự giúp quản lý.
- Chạy validate trong CI trước khi phát hành cấu hình.
- Ghi nhận image tag và phiên bản Jaeger tương ứng với file YAML.
- Kiểm tra cấu hình hiệu lực sau khi ghép các nguồn và override.
- Triển khai theo từng môi trường, theo dõi lỗi ingest và khả năng truy vấn sau thay đổi.
- Có phương án rollback file cấu hình và image nếu thay đổi gây gián đoạn.

Trong Kubernetes, có thể lưu YAML không chứa bí mật trong ConfigMap và mount vào container. Credential và certificate nên đặt trong Secret hoặc secret provider. Container phải được khởi chạy với `--config` trỏ đúng đường dẫn mount. Nếu cần thay đổi endpoint theo môi trường, có thể dùng biến môi trường được tham chiếu trong YAML hoặc override scalar bằng `--set`; chọn một quy ước thống nhất để người vận hành dễ truy vết nguồn giá trị.

Thay đổi cấu hình pipeline có thể làm mất dữ liệu theo cách khó nhận biết. Ví dụ, thêm filter có thể loại span; thay sampling có thể giảm số trace; đổi tên backend có thể khiến Query đọc kho trống. Trước và sau rollout, gửi request kiểm thử có thể nhận diện để xác nhận receiver, exporter, storage và query cùng hoạt động.

## 11. Bài thực hành

Thực hiện các bước sau để kiểm tra sự khác nhau giữa YAML và `--set`:

**Bước 1 — Tạo cấu hình nền.** Lưu cấu hình ở mục 2 vào `jaeger.yaml`. Giữ endpoint gRPC là `0.0.0.0:4317`.

**Bước 2 — Validate.**

```powershell
jaeger validate --config .\jaeger.yaml
```

Sửa lỗi nếu có cho đến khi cấu hình hợp lệ.

**Bước 3 — Chạy bằng file.**

```powershell
jaeger --config .\jaeger.yaml
```

Mở UI tại `http://localhost:16686`.

**Bước 4 — Thử override endpoint.** Dừng tiến trình và chạy lại với endpoint khác, ví dụ cổng 14317:

```powershell
jaeger --config .\jaeger.yaml --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:14317
```

Để client kết nối được, ánh xạ hoặc mở cổng 14317 tương ứng nếu chạy trong container. Khi chạy binary trên host, kiểm tra cổng đó không bị tiến trình khác chiếm.

**Bước 5 — Xác minh hành vi.** Dùng một ứng dụng OTLP/gRPC gửi đến endpoint mới. Nếu ứng dụng vẫn gửi đến 4317, nó sẽ không đến receiver vừa đổi sang 14317. Điều này xác nhận override đã thay giá trị trong cấu hình đang chạy.

**Bước 6 — So sánh với YAML.** Bỏ cờ `--set`, đổi endpoint trong YAML và chạy lại. Hai cách cho cùng kết quả nếu cùng một thuộc tính và giá trị được sử dụng.

**Bước 7 — Khôi phục.** Dừng tiến trình, bỏ override thử nghiệm và chạy lại cấu hình nền. Gửi một trace kiểm thử rồi xác nhận trace xuất hiện trong UI.

Kết quả mong đợi: bạn biết file nào định nghĩa cấu trúc, cờ nào thay đổi giá trị runtime và cách xác minh giá trị được dùng thực tế.

## 12. Checklist vận hành

- [ ] Cấu hình YAML đúng định dạng Jaeger v2/OpenTelemetry Collector.
- [ ] Các component được khai báo và kích hoạt trong đúng phần `service`.
- [ ] `--config` trỏ đến file tồn tại và có quyền đọc.
- [ ] Nhiều config sources được ghép có chủ đích, không tạo cấu hình thiếu thành phần.
- [ ] `--set` chỉ được dùng cho các thuộc tính cụ thể, đơn giản và đã kiểm tra.
- [ ] Override không được kỳ vọng tự thêm receiver, processor, exporter hoặc pipeline.
- [ ] Biến môi trường được tham chiếu bằng cú pháp provider trong YAML.
- [ ] Không dùng nhầm biến môi trường cấu hình Jaeger v1 cho Jaeger v2.
- [ ] Secrets không bị ghi vào Git, command line hoặc log.
- [ ] `jaeger validate` chạy thành công với cấu hình hiệu lực.
- [ ] Storage exporter và Query extension tham chiếu cùng backend.
- [ ] Endpoint OTLP và Query được kiểm tra từ đúng network namespace.
- [ ] Có request thử nghiệm sau khi thay đổi cấu hình.
- [ ] Có phiên bản binary/image và phương án rollback tương ứng.

## Kết luận

Jaeger v2 dùng YAML để mô tả cấu trúc pipeline và các extension; `--config` nạp một hoặc nhiều nguồn cấu hình, còn `--set` ghi đè một thuộc tính component sau khi cấu hình được giải quyết. Giữ cấu trúc trong YAML và dùng override cho các giá trị nhỏ giúp cấu hình dễ review, tái sử dụng và kiểm tra. Để tránh lỗi khó tìm, luôn xác nhận component được kích hoạt trong `service`, kiểm tra cấu hình hiệu lực bằng đúng phiên bản binary và gửi trace thử nghiệm sau mỗi thay đổi.

## Tài liệu tham khảo

- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23 — Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2.23 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
