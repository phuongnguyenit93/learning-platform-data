# Kiểm tra cấu hình, thành phần không hỗ trợ và lỗi khởi động

OpenTelemetry Collector được cấu hình bằng các component như receiver, processor, exporter, connector và extension. Một file YAML có thể đúng cú pháp nhưng vẫn không khởi động được nếu distribution đang chạy không chứa component được khai báo, component ID bị tham chiếu sai, cấu hình không phù hợp với phiên bản hoặc một endpoint không thể bind. Vì vậy, kiểm tra cấu hình cần đi qua nhiều lớp: cú pháp, schema/component, liên kết pipeline, cấu hình theo môi trường và khả năng khởi động thực tế.

Trong ứng dụng Java/Spring Boot, lỗi Collector thường làm telemetry không được nhận hoặc không được export dù ứng dụng vẫn chạy. Cần phân biệt lỗi cấu hình tĩnh với lỗi runtime như port đã được sử dụng, DNS không phân giải, chứng chỉ không đọc được, backend từ chối kết nối hoặc queue bị đầy. Lệnh validate giúp phát hiện nhiều lỗi cấu hình trước khi deploy, nhưng không thay thế kiểm tra kết nối và quan sát log khi Collector thực sự chạy.

Bài học thuộc module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, chương Cấu hình Collector. Nội dung hướng dẫn kiểm tra file cấu hình, xác định component có trong distribution, xử lý component không hỗ trợ, hiểu component IDs và pipeline references, quản lý khác biệt phiên bản, chẩn đoán lỗi khởi động và xác minh telemetry end-to-end.

## 1. Các lớp kiểm tra cấu hình Collector

Một cấu hình Collector có thể thất bại ở nhiều giai đoạn. Xác định đúng lớp lỗi giúp chọn bước kiểm tra phù hợp.

| Lớp | Cần xác minh | Ví dụ lỗi |
|---|---|---|
| YAML syntax | Thụt lề, dấu hai chấm, kiểu dữ liệu, quoting | YAML parse error |
| Configuration structure | Các section top-level và trường được phép | Unknown field hoặc section |
| Component availability | Distribution có build component đó không | Unknown type / component not found |
| Component schema | Field và giá trị đúng với phiên bản component | Invalid enum, missing required field |
| Component identity | ID khai báo và ID tham chiếu khớp | Pipeline references undefined component |
| Signal pipeline | Receiver/processor/exporter hỗ trợ signal được khai báo | Component không hỗ trợ signal |
| Environment/config provider | Biến môi trường và file được resolve đúng | Empty endpoint, missing file |
| Runtime startup | Port, file, certificate, permission, DNS | Address already in use, permission denied |
| Runtime delivery | Kết nối downstream và backend | Timeout, TLS handshake, export failure |

Quy trình hiệu quả là kiểm tra từ trên xuống. Nếu YAML không parse được, chưa cần điều tra TLS. Nếu component không tồn tại trong binary, thay endpoint sẽ không giải quyết được lỗi.

## 2. Cấu trúc file cấu hình và component IDs

Collector configuration thường có các section top-level như:

- `receivers`
- `processors`
- `exporters`
- `connectors`
- `extensions`
- `service`

Các section component định nghĩa instance. Phần `service` kích hoạt extension và khai báo pipeline sử dụng component nào.

Ví dụ:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:

exporters:
  debug:
    verbosity: basic

extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Trong ví dụ, `otlp`, `batch`, `debug` và `health_check` là component IDs. ID thường gồm loại component và có thể có tên instance theo dạng `type/name`.

Ví dụ có hai instance cùng loại receiver:

~~~yaml
receivers:
  otlp/edge:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
  otlp/internal:
    protocols:
      grpc:
        endpoint: 127.0.0.1:14317

service:
  pipelines:
    traces:
      receivers: [otlp/edge, otlp/internal]
      processors: [batch]
      exporters: [debug]
~~~

Pipeline phải tham chiếu đúng ID đã khai báo. Nếu khai báo `otlp/edge` nhưng pipeline dùng `otlp`, Collector không tự suy ra hai ID đó tương đương.

### 2.1 Khai báo component chưa có nghĩa component đã hoạt động

Receiver, processor, exporter và connector chỉ được sử dụng khi được tham chiếu trong pipeline. Extension cần được khai báo trong `extensions` và kích hoạt trong `service.extensions`.

Một extension có trong file nhưng không được bật trong `service.extensions` có thể không được khởi chạy. Ngược lại, pipeline tham chiếu một component chưa khai báo sẽ khiến cấu hình không hợp lệ.

### 2.2 Mỗi pipeline gắn với một signal

Collector có pipeline cho traces, metrics và logs. Mỗi pipeline cần receiver, processor và exporter tương thích với signal đó.

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp, prometheus]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs]
~~~

Các ID exporter trong ví dụ phải được khai báo trong section `exporters`. Không thể tham chiếu exporter chưa tồn tại hoặc component không hỗ trợ signal của pipeline. Một số component hỗ trợ nhiều signal; hãy kiểm tra capabilities của component trong đúng distribution và phiên bản.

## 3. Distribution quyết định component có được hỗ trợ hay không

Không phải mọi bản OpenTelemetry Collector đều chứa cùng tập component. Các distribution phổ biến có thể khác nhau về receivers, processors, exporters, connectors và extensions được build vào binary.

Ví dụ:

- Core distribution có tập component nền tảng.
- Contrib distribution bổ sung nhiều component do cộng đồng duy trì.
- Vendor hoặc custom distribution có thể chỉ đóng gói tập component được lựa chọn.
- Bản Collector do tổ chức tự build chỉ chứa component đã khai báo trong manifest/build configuration của nó.

Một file config có thể chạy trên máy phát triển dùng contrib nhưng thất bại khi deploy image production dùng core. Đây là nguyên nhân phổ biến của lỗi component không hỗ trợ.

### 3.1 Kiểm tra binary và danh sách component

Trước khi sửa config, xác định chính xác binary đang chạy:

~~~bash
otelcol --version
otelcol --help
otelcol components
~~~

Với Contrib binary:

~~~bash
otelcol-contrib --version
otelcol-contrib --help
otelcol-contrib components
~~~

Tên binary phụ thuộc distribution. Một số image dùng executable khác hoặc đường dẫn khác. Dùng chính binary trong image/container production để kiểm tra, không chỉ dùng binary trên laptop.

Lệnh `components` giúp xem component đã được build vào distribution. Nếu command hoặc subcommand khác ở phiên bản cụ thể, xem `--help` của binary đó.

### 3.2 Xử lý component không tồn tại

Giả sử cấu hình khai báo:

~~~yaml
receivers:
  jaeger:
    protocols:
      grpc:
        endpoint: 0.0.0.0:14250
~~~

Nếu binary không chứa Jaeger receiver, Collector có thể báo component type không được nhận diện hoặc factory không tồn tại. Có ba hướng xử lý:

1. Chọn distribution có component cần thiết.
2. Build custom distribution chứa component đó.
3. Thay bằng giao thức/component khác mà nguồn dữ liệu hỗ trợ, ví dụ OTLP nếu ứng dụng có thể gửi OTLP.

Không đổi tên component thành một ID khác để “thử”. Component ID không cài đặt thêm component vào binary.

### 3.3 Phân biệt type và instance name

Trong `otlp/edge`, type là `otlp`, còn `edge` là tên instance. Tên instance giúp cấu hình nhiều instance cùng loại; nó không phải tên package hoặc plugin tùy ý.

Nếu type không có trong distribution, thêm suffix sau dấu slash không làm component xuất hiện. Ví dụ `jaeger/custom` vẫn cần Jaeger receiver được build vào binary.

## 4. Phiên bản Collector và schema component

Cấu hình hợp lệ ở một phiên bản có thể không còn hợp lệ ở phiên bản khác. Component có thể:

- Thêm field mới.
- Thay đổi default.
- Đánh dấu deprecated.
- Đổi tên hoặc thay thế.
- Bị chuyển khỏi distribution.
- Thay đổi stability level hoặc yêu cầu feature gate.

Vì vậy, cần pin version image/binary và kiểm tra cấu hình với đúng phiên bản sẽ deploy.

### 4.1 Không dùng tag latest làm chuẩn kiểm tra

Nếu production dùng image có version cụ thể nhưng môi trường kiểm tra dùng `latest`, kết quả validate không bảo đảm cấu hình production hợp lệ. Nên cố định version, ví dụ:

~~~yaml
image: otel/opentelemetry-collector-contrib:0.x.y
~~~

Thay `0.x.y` bằng version đã chọn và quản lý trong deployment manifest. Khi nâng version, validate lại cấu hình và xem release notes/component stability của distribution tương ứng.

### 4.2 Deprecated và removed components

Một component deprecated có thể vẫn hoạt động trong một số phiên bản nhưng có cảnh báo và kế hoạch loại bỏ. Component đã bị removed hoặc không còn trong distribution sẽ khiến config thất bại.

Khi thấy cảnh báo deprecation:

1. Xác định component thay thế.
2. So sánh semantics và field cấu hình.
3. Chuyển config ở môi trường test.
4. Kiểm tra output telemetry có còn tương đương.
5. Chỉ nâng version sau khi pipeline đã được xác minh.

Không thay thế component chỉ dựa vào tên gần giống; hai processor có thể có hành vi khác nhau.

### 4.3 Feature gates

Một số tính năng hoặc component có thể phụ thuộc feature gate ở phiên bản cụ thể. Nếu log yêu cầu bật/tắt feature gate, hãy xác định đúng tên gate, trạng thái mặc định và phạm vi ảnh hưởng từ tài liệu phiên bản đang chạy.

Không bật hàng loạt feature gates trong production chỉ để làm lỗi biến mất. Feature gate có thể thay đổi semantics, stability hoặc hành vi runtime. Ghi nhận gate trong cấu hình triển khai và kiểm thử sau khi thay đổi.

## 5. Validate cấu hình trước khi khởi động

Collector cung cấp lệnh validate để kiểm tra file cấu hình bằng binary tương ứng.

~~~bash
otelcol validate --config=/etc/otelcol/config.yaml
~~~

Với Contrib:

~~~bash
otelcol-contrib validate --config=/etc/otelcol-contrib/config.yaml
~~~

Trong container, nên validate bằng đúng image và đường dẫn mount giống môi trường chạy:

~~~bash
docker run --rm   -v "$PWD/config.yaml:/etc/otelcol-contrib/config.yaml:ro"   otel/opentelemetry-collector-contrib:<version>   validate --config=/etc/otelcol-contrib/config.yaml
~~~

Thay `<version>` bằng tag cố định. Tên binary và entrypoint của image có thể khác theo distribution; kiểm tra hướng dẫn image đang dùng.

### 5.1 Validate xác nhận điều gì?

Validate giúp phát hiện các lỗi như:

- File không parse được.
- Component type không có trong binary.
- Cấu hình component không hợp lệ theo schema/factory của phiên bản.
- Component ID được tham chiếu nhưng chưa khai báo.
- Pipeline hoặc extension cấu hình không đúng.

Tuy nhiên, validate không chứng minh rằng:

- Port có thể bind trên host khi service chạy.
- Certificate/key tồn tại trong container runtime và có quyền đọc.
- DNS hoặc endpoint backend truy cập được.
- Authentication token hợp lệ.
- Backend chấp nhận dữ liệu.
- Queue và memory đủ dưới tải thực tế.

Sau validate vẫn cần chạy Collector trong môi trường gần production và kiểm tra readiness, logs, metrics và export.

### 5.2 Validate trong PowerShell

Trên Windows, có thể chạy binary tương ứng như sau:

~~~powershell
& .\otelcol-contrib.exe validate --config .\config.yaml
if ($LASTEXITCODE -ne 0) {
    throw "Collector configuration validation failed"
}
~~~

Đường dẫn executable và config phải đúng thư mục làm việc. Nếu validate qua container, sử dụng đúng volume mount và path bên trong container.

## 6. Kiểm tra cấu hình và biến môi trường

Collector hỗ trợ thay thế biến môi trường trong cấu hình thông qua cú pháp environment provider. Ví dụ:

~~~yaml
exporters:
  otlp:
    endpoint: ${env:OTEL_BACKEND_ENDPOINT}
    headers:
      Authorization: ${env:OTEL_BACKEND_AUTH}
~~~

Biến phải có mặt trong môi trường process của Collector. Một biến thiếu hoặc rỗng có thể khiến endpoint/header không hợp lệ hoặc làm exporter không thể khởi tạo.

### 6.1 Kiểm tra biến trước khi chạy

Ví dụ PowerShell:

~~~powershell
if ([string]::IsNullOrWhiteSpace($env:OTEL_BACKEND_ENDPOINT)) {
    throw "OTEL_BACKEND_ENDPOINT is required"
}
if ([string]::IsNullOrWhiteSpace($env:OTEL_BACKEND_AUTH)) {
    throw "OTEL_BACKEND_AUTH is required"
}
~~~

Ví dụ Linux shell:

~~~bash
: "${OTEL_BACKEND_ENDPOINT:?OTEL_BACKEND_ENDPOINT is required}"
: "${OTEL_BACKEND_AUTH:?OTEL_BACKEND_AUTH is required}"
~~~

Không in giá trị secret ra console hoặc log để kiểm tra. Chỉ xác minh biến có tồn tại và có định dạng cần thiết.

### 6.2 Cẩn thận với quoting và YAML types

Các giá trị như port, boolean, duration và endpoint cần đúng kiểu dữ liệu mà component yêu cầu. YAML có thể diễn giải một số chuỗi không được quote thành boolean hoặc số. Khi giá trị là chuỗi, hãy quote rõ ràng nếu có nguy cơ parser diễn giải khác mong muốn.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "0.0.0.0:4317"

processors:
  batch:
    timeout: 5s
    send_batch_size: 512
~~~

Không dùng chuỗi duration tùy ý; kiểm tra kiểu và định dạng được component hỗ trợ.

## 7. Lỗi YAML và cấu trúc thường gặp

### 7.1 Sai indentation

YAML dùng khoảng trắng để thể hiện cấu trúc. Các key cùng cấp phải thẳng hàng:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
~~~

Nếu `grpc` bị đặt cùng cấp với `protocols`, cấu trúc có thể không khớp schema receiver. Dùng spaces thay tabs và giữ indentation nhất quán.

### 7.2 Sai kiểu dữ liệu

Ví dụ sai:

~~~yaml
processors:
  batch:
    send_batch_size: "five hundred"
~~~

Nếu field yêu cầu integer, chuỗi văn bản sẽ không hợp lệ. Dùng kiểu được schema yêu cầu:

~~~yaml
processors:
  batch:
    send_batch_size: 500
~~~

### 7.3 Component được khai báo nhưng pipeline không tham chiếu

Một receiver có thể tồn tại trong section `receivers` nhưng không được dùng trong pipeline. Khi đó Collector không thu nhận signal qua receiver đó.

Ngược lại, pipeline tham chiếu một ID không tồn tại sẽ làm cấu hình lỗi. Đối chiếu hai phía:

~~~yaml
receivers:
  otlp/edge:
    protocols:
      grpc:

service:
  pipelines:
    traces:
      receivers: [otlp/edge]
      processors: [batch]
      exporters: [debug]
~~~

### 7.4 Extension chưa được kích hoạt

Extension cần được khai báo và đưa vào danh sách service:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
~~~

Nếu quên `service.extensions`, extension không được khởi chạy dù section cấu hình tồn tại.

## 8. Lỗi component không hỗ trợ và cách đọc thông báo

Thông báo lỗi thường cho biết type hoặc field không được nhận diện. Cần đọc cả component ID và vị trí cấu hình.

| Dạng thông báo | Ý nghĩa có thể | Bước kiểm tra |
|---|---|---|
| unknown type | Type không có trong binary hoặc sai tên | Kiểm tra `components` và distribution |
| failed to create component | Factory có nhưng cấu hình không tạo được instance | Đọc lỗi chi tiết và schema/version |
| unknown field | Field không được hỗ trợ ở phiên bản/component | Đối chiếu config reference đúng version |
| component not found | Pipeline/extension tham chiếu ID chưa khai báo | So khớp IDs trong sections và service |
| unsupported signal | Component không hỗ trợ traces/metrics/logs đang dùng | Kiểm tra capabilities |
| deprecated component | Component còn dùng được nhưng đã bị khuyến cáo thay thế | Lập kế hoạch migration |
| feature gate disabled | Tính năng yêu cầu gate chưa bật | Xác minh gate và version |

Không bỏ qua phần đầu log. Collector có thể ghi lỗi component cụ thể trước khi ghi thông báo tổng quát rằng service không thể khởi động.

## 9. Lỗi khởi động runtime

Sau khi config được parse và component được tạo, Collector cần khởi động receiver, extension, exporter và pipeline. Một số lỗi chỉ xuất hiện ở giai đoạn này.

### 9.1 Port đã được sử dụng

Ví dụ receiver cố bind cổng 4317 nhưng một process khác đang lắng nghe:

~~~text
listen tcp 0.0.0.0:4317: bind: address already in use
~~~

Kiểm tra process đang giữ port, tránh chạy hai Collector cùng bind một endpoint, hoặc chọn port khác và cập nhật exporter endpoint của ứng dụng.

PowerShell:

~~~powershell
Get-NetTCPConnection -LocalPort 4317 -State Listen
~~~

Linux:

~~~bash
ss -ltnp | grep 4317
~~~

### 9.2 Bind address không phù hợp

Nếu Collector bind `127.0.0.1` trong container, ứng dụng ở container khác có thể không truy cập được. Nếu bind `0.0.0.0`, endpoint có thể mở trên mọi interface trong network namespace; cần kiểm soát bằng network policy và firewall.

Không khắc phục lỗi kết nối bằng cách mở mọi cổng ra Internet. Chỉ bind và publish endpoint trong phạm vi nguồn cần thiết.

### 9.3 File và permission

Exporter hoặc extension có thể cần đọc CA, certificate, private key, config file, token hoặc file log. File tồn tại trên host không có nghĩa file được mount vào container.

Kiểm tra:

- Đường dẫn bên trong container.
- Volume mount.
- User/group mà Collector process sử dụng.
- Quyền đọc file.
- File có đúng định dạng không.
- Certificate có khớp private key không.

Lỗi permission cần sửa owner/mode hoặc mount policy phù hợp; không chạy Collector bằng quyền root vô điều kiện chỉ để bỏ qua lỗi.

### 9.4 DNS và kết nối downstream

Exporter có thể khởi tạo được nhưng không kết nối được backend khi gửi dữ liệu. Kiểm tra DNS, routing, port, TLS, authentication và proxy. Một số exporter kết nối theo kiểu lazy nên lỗi chỉ xuất hiện khi có batch đầu tiên.

Phân biệt:
- Startup failure: Collector không thể khởi động component/service.
- Export failure: Collector đã chạy nhưng gửi dữ liệu downstream thất bại.
- Receiver failure: Collector chạy nhưng không nhận được dữ liệu từ source.
- Pipeline drop: dữ liệu được nhận nhưng processor hoặc policy loại bỏ.

## 10. Kiểm tra readiness và health

Health check extension có thể cung cấp endpoint để orchestrator hoặc load balancer kiểm tra Collector. Ví dụ:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
~~~

Readiness/health endpoint chỉ xác nhận trạng thái mà extension triển khai cung cấp. Nó không nhất thiết chứng minh mọi exporter đều kết nối thành công hoặc backend đang nhận telemetry.

Nên kết hợp:
- Health check của process/extension.
- Collector internal metrics.
- Log của receiver/exporter.
- Một luồng telemetry thử qua pipeline.
- Kiểm tra dữ liệu tại backend.

Không dùng một HTTP 200 từ health endpoint làm bằng chứng duy nhất rằng telemetry đã được export đầy đủ.

## 11. Chẩn đoán theo trình tự khi Collector không khởi động

Dùng quy trình sau để khoanh vùng:

1. Ghi nhận image tag, binary name và version.
2. Đọc log từ đầu đến dòng lỗi đầu tiên.
3. Chạy `--version`, `--help` và `components` trên đúng binary.
4. Chạy `validate` với đúng config và đúng environment.
5. Kiểm tra component type, instance ID và pipeline references.
6. Kiểm tra field có tương thích phiên bản component không.
7. Kiểm tra biến môi trường, config providers và file mount.
8. Khởi động trong môi trường test và quan sát lỗi bind/listener.
9. Kiểm tra TLS, certificate, permissions và DNS.
10. Gửi telemetry thử, kiểm tra receiver, processor và exporter.
11. Kiểm tra backend có nhận đúng signal không.
12. Ghi lại nguyên nhân và cấu hình sửa để có thể tái hiện.

~~~mermaid
flowchart TD
    A["Collector không khởi động"] --> B["Kiểm tra version và binary"]
    B --> C["Validate config"]
    C --> D{"Validate PASS?"}
    D -->|Không| E["Sửa YAML / component / pipeline"]
    E --> C
    D -->|Có| F["Khởi động trong môi trường test"]
    F --> G{"Runtime startup PASS?"}
    G -->|Không| H["Kiểm tra port / file / TLS / permission"]
    H --> F
    G -->|Có| I["Gửi telemetry thử"]
    I --> J{"Backend nhận dữ liệu?"}
    J -->|Không| K["Kiểm tra receiver / processor / exporter"]
    K --> I
    J -->|Có| L["Ghi nhận cấu hình đã xác minh"]
~~~

## 12. Ví dụ cấu hình tối thiểu để kiểm tra

Cấu hình dưới đây dùng OTLP receiver, batch processor, debug exporter và health check extension. Đây là cấu hình kiểm thử local; trước khi dùng production, cần xem lại bind address, TLS, authentication và exporter backend.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch:

exporters:
  debug:
    verbosity: basic

extensions:
  health_check:
    endpoint: 127.0.0.1:13133

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Chạy validate bằng đúng binary:

~~~bash
otelcol validate --config=./collector.yaml
~~~

Sau khi validate thành công, chạy Collector bằng cùng file cấu hình. Kiểm tra health endpoint, gửi một trace/metric/log thử và xem output debug. Nếu dùng container, bảo đảm ứng dụng có thể truy cập receiver endpoint; bind loopback chỉ phù hợp khi client chạy trong cùng network namespace.

## 13. Phân biệt lỗi cấu hình và lỗi dữ liệu

Không phải mọi trường hợp backend thiếu telemetry đều có nghĩa file config sai.

| Quan sát | Khả năng | Cách kiểm tra |
|---|---|---|
| Collector thoát ngay | Parse, component hoặc startup error | Log khởi động và validate |
| Collector chạy, receiver không nhận | Source sai endpoint/protocol hoặc network | Receiver logs/metrics và client exporter |
| Receiver nhận, processor drop | Filter, sampling hoặc memory limiter | Cấu hình processor và internal metrics |
| Processor xử lý, exporter fail | DNS/TLS/auth/backend/timeout | Exporter logs và queue metrics |
| Chỉ thiếu một signal | Pipeline signal chưa khai báo hoặc receiver không hỗ trợ signal | Kiểm tra traces/metrics/logs pipelines |
| Chỉ lỗi sau khi nâng version | Schema, component hoặc default thay đổi | Pin version, diff config và release notes |
| Chỉ lỗi trong container | Mount, bind, DNS hoặc permission khác local | Kiểm tra bên trong container |
| Validate PASS nhưng startup fail | Runtime resource hoặc listener conflict | Log khởi động, port và file permissions |

Một pipeline có thể nhận traces bình thường nhưng không có logs vì chưa khai báo pipeline logs. Không nên suy ra exporter OTLP bị lỗi nếu chỉ một signal thiếu dữ liệu.

## 14. Quản lý cấu hình theo môi trường

Development, staging và production thường có endpoint, credentials, TLS và sampling policy khác nhau. Giữ cấu trúc pipeline nhất quán nhưng cung cấp giá trị môi trường qua biến môi trường hoặc config provider.

Ví dụ:

~~~yaml
exporters:
  otlp:
    endpoint: ${env:OTEL_BACKEND_ENDPOINT}
    headers:
      Authorization: ${env:OTEL_BACKEND_AUTH}
    tls:
      ca_file: /etc/otel/certs/ca.crt
~~~

Không commit credentials. Dùng secret manager, Kubernetes Secret hoặc cơ chế quản lý secret của nền tảng. Hãy kiểm tra quyền đọc file và biến môi trường trong đúng container runtime.

### 14.1 Pin version và rollout có kiểm soát

Khi nâng Collector:
- Giữ lại image tag hiện tại để rollback.
- Validate config bằng binary của version mới.
- Kiểm tra component deprecated/removed.
- Chạy smoke test trên staging.
- So sánh internal metrics và output telemetry.
- Rollout theo từng nhóm instance nếu kiến trúc cho phép.
- Theo dõi lỗi startup, export failures và dropped data.

Không nâng đồng thời Collector version, exporter protocol và schema của mọi pipeline nếu chưa có kế hoạch kiểm tra riêng; khi nhiều biến thay đổi cùng lúc, khó xác định nguyên nhân sự cố.

## 15. Checklist trước khi deploy

### Binary và component
- [ ] Đúng distribution và version.
- [ ] Component type có trong binary.
- [ ] Component IDs không bị sai hoặc trùng.
- [ ] Không dùng component đã removed.
- [ ] Deprecated components có kế hoạch thay thế.
- [ ] Feature gates được xác minh theo version.

### Configuration
- [ ] YAML parse và validate thành công.
- [ ] Receiver, processor, exporter được khai báo.
- [ ] Pipeline tham chiếu đúng IDs.
- [ ] Mỗi signal có pipeline phù hợp.
- [ ] Extensions được bật trong service.extensions.
- [ ] Environment variables và file config được resolve.
- [ ] Secret không nằm trong source control.

### Runtime
- [ ] Port không bị chiếm.
- [ ] Bind address phù hợp network topology.
- [ ] Certificate/key và file mount đọc được.
- [ ] DNS và downstream endpoints truy cập được.
- [ ] Health/readiness hoạt động.
- [ ] Internal metrics và logs có thể quan sát.

### End-to-end
- [ ] Java/Spring Boot exporter gửi đúng OTLP protocol.
- [ ] Collector nhận đủ traces, metrics và logs cần thiết.
- [ ] Processor không drop ngoài ý muốn.
- [ ] Exporter gửi được đến backend.
- [ ] Backend hiển thị Resource và signal đúng.
- [ ] Rollback version/config đã được chuẩn bị.

Kiểm tra cấu hình Collector cần xác minh đồng thời file YAML, component có trong distribution, schema theo phiên bản, component IDs, pipeline references và điều kiện runtime. Lệnh validate giúp phát hiện lỗi cấu hình trước khi chạy, còn kiểm tra startup và smoke test mới xác nhận port, file, TLS, network và backend hoạt động thực tế. Khi lưu version và cấu hình môi trường rõ ràng, nhóm vận hành có thể phân biệt nhanh lỗi component không hỗ trợ với lỗi kết nối hoặc lỗi dữ liệu trong pipeline.