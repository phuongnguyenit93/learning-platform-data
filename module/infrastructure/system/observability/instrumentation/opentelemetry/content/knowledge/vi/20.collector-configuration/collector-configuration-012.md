# Biến môi trường, nguồn cấu hình và giá trị cuối cùng được nạp

OpenTelemetry Collector lấy cấu hình từ một hoặc nhiều nguồn, kết hợp các phần cấu hình và thay thế những giá trị được tham chiếu từ môi trường chạy. Vì vậy, file YAML nhìn thấy trong repository chưa chắc là cấu hình mà tiến trình đang sử dụng. Giá trị cuối cùng còn phụ thuộc vào lệnh khởi chạy, thứ tự các nguồn cấu hình, biến môi trường của container hoặc pod và thời điểm Collector được khởi động.

Trong hệ thống Java/Spring Boot, cần phân biệt hai nhóm cấu hình: biến môi trường dành cho OpenTelemetry SDK/Java Agent trong JVM và biến được Collector đọc khi phân giải cấu hình của chính Collector. Hai nhóm có thể dùng tên giống nhau, chẳng hạn OTEL_EXPORTER_OTLP_ENDPOINT, nhưng không tự động điều khiển lẫn nhau. Collector chỉ dùng một biến môi trường khi cấu hình của nó tham chiếu biến đó hoặc một thành phần cụ thể hỗ trợ đọc biến tương ứng.

Bài này giải thích nguồn cấu hình Collector, config provider, cách ghép nhiều file, cú pháp thay thế biến môi trường, cách inject giá trị từ shell/Docker/Kubernetes/systemd, quản lý secret, phân biệt cấu hình ứng dụng với cấu hình Collector và quy trình xác minh giá trị hiệu lực đã được nạp.

## Các lớp cấu hình trong một lần chạy

Một tiến trình Collector thường nhận cấu hình theo các lớp:

1. **Lệnh khởi chạy:** chỉ định binary, các tùy chọn CLI và một hoặc nhiều địa chỉ cấu hình.
2. **Nguồn cấu hình:** file cục bộ, environment provider hoặc provider khác được binary hỗ trợ.
3. **Ghép cấu hình:** nhiều phần cấu hình được kết hợp thành một cấu hình logic.
4. **Thay thế biến môi trường:** các biểu thức như ${env:OTEL_EXPORTER_OTLP_ENDPOINT} được phân giải từ môi trường của tiến trình.
5. **Giải mã và kiểm tra component:** Collector đọc cấu hình thành receiver, processor, exporter, extension và pipeline.
6. **Khởi tạo runtime:** các component được tạo và bắt đầu hoạt động theo cấu hình đã phân giải.

~~~mermaid
flowchart TD
    A["Command line / entrypoint"] --> B["Config locations"]
    C["File YAML"] --> D["Resolve and merge"]
    E["Environment variables"] --> D
    F["Other config providers"] --> D
    B --> D
    D --> G["Expand env references"]
    G --> H["Decode and validate component config"]
    H --> I["Collector runtime"]
    I --> J["Receivers / processors / exporters"]
~~~

Điểm cần nhớ là biến môi trường không tự ghi đè mọi trường trong YAML. Collector chỉ thay thế các tham chiếu được khai báo, hoặc dùng biến theo cơ chế riêng của component. Một biến tồn tại trong container nhưng không được cấu hình tham chiếu có thể hoàn toàn không ảnh hưởng đến Collector.

## Nguồn cấu hình và config provider

Collector hỗ trợ nạp cấu hình từ các địa chỉ cấu hình. Cách phổ biến nhất là file YAML:

~~~bash
otelcol-contrib --config=file:/etc/otelcol/config.yaml
~~~

Tùy binary và bản phân phối, các config provider khác có thể được đóng gói, chẳng hạn provider đọc từ environment hoặc HTTP/HTTPS. Provider là thành phần phân giải một nguồn cấu hình; không phải mọi binary đều có cùng tập provider. Hãy xác minh provider có trong Collector distribution và version đang chạy trước khi sử dụng.

Các nguồn thường gặp:

| Nguồn | Ví dụ | Mục đích |
|---|---|---|
| File | file:/etc/otelcol/config.yaml | Cấu hình chính, được quản lý như artifact triển khai |
| Environment provider | env:OTEL_COLLECTOR_CONFIG | Nạp nội dung cấu hình từ biến môi trường nếu provider được hỗ trợ |
| HTTP/HTTPS provider | https://config.example.net/otel.yaml | Nạp cấu hình từ dịch vụ cấu hình nếu provider được đóng gói |
| File được mount | /etc/otelcol/conf.d/extra.yaml | Tách phần cấu hình theo môi trường hoặc nhóm component |

Không nên chọn provider từ một ví dụ trên mạng mà chưa kiểm tra bản Collector đang chạy. Một số provider chỉ có trong distribution cụ thể hoặc cần extension bổ sung.

## Ghép nhiều file cấu hình

Collector có thể nhận nhiều tham số --config. Cách này hữu ích khi tách cấu hình nền, cấu hình môi trường và cấu hình riêng cho một nhóm pipeline:

~~~bash
otelcol-contrib \
  --config=file:/etc/otelcol/base.yaml \
  --config=file:/etc/otelcol/environment.yaml \
  --config=file:/etc/otelcol/exporters.yaml
~~~

Các nguồn được nạp và ghép theo thứ tự được khai báo. Khi cùng một scalar/key được khai báo ở nhiều nguồn, giá trị từ nguồn được ghép sau có thể thay thế giá trị trước. Các map lồng nhau được ghép theo cấu trúc; cách xử lý list và các trường đặc thù cần được xác minh bằng cấu hình thực tế và lệnh validate của đúng binary.

Ví dụ file nền:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  otlphttp/primary:
    endpoint: http://otel-collector:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlphttp/primary]
~~~

File môi trường có thể thay một giá trị scalar trong exporter đã được khai báo:

~~~yaml
exporters:
  otlphttp/primary:
    endpoint: https://telemetry.example.net
~~~

Không nên chia cấu hình thành quá nhiều file nếu nhóm vận hành không thể xác định file nào sở hữu một trường. Đặt tên file theo trách nhiệm, ghi rõ thứ tự nạp trong manifest hoặc service unit và kiểm thử cấu hình ghép cuối cùng.

## Thay thế biến môi trường trong Collector YAML

Để đọc biến môi trường từ tiến trình Collector, dùng cú pháp env provider:

~~~yaml
exporters:
  otlphttp/primary:
    endpoint: ${env:OTEL_COLLECTOR_EXPORT_ENDPOINT}
    headers:
      Authorization: ${env:OTEL_COLLECTOR_AUTH_HEADER}
~~~

Trong ví dụ, Collector lấy giá trị của hai biến khi phân giải cấu hình. Nếu biến bắt buộc chưa được đặt, Collector không thể tạo giá trị cấu hình hợp lệ và thường dừng ở bước phân giải hoặc khởi tạo component. Nếu biến tồn tại nhưng rỗng hoặc sai định dạng, bước validate hoặc lúc component kết nối có thể thất bại.

Chỉ những trường được viết với biểu thức tham chiếu mới được thay thế. Ví dụ:

~~~yaml
service:
  telemetry:
    logs:
      level: info
~~~

Trường level ở ví dụ trên là giá trị cố định. Một biến tên OTEL_COLLECTOR_LOG_LEVEL không tự thay thế giá trị này nếu không viết tham chiếu rõ ràng:

~~~yaml
service:
  telemetry:
    logs:
      level: ${env:OTEL_COLLECTOR_LOG_LEVEL}
~~~

### Biến có giá trị mặc định

Một số phiên bản/config provider hỗ trợ biểu thức mặc định khi biến không tồn tại. Cú pháp thường gặp trong môi trường hỗ trợ là:

~~~yaml
endpoint: ${env:OTEL_COLLECTOR_ENDPOINT:-http://otel-collector:4317}
~~~

Hãy xác minh cú pháp mặc định với config provider và Collector version đang dùng. Nếu không chắc chắn, đặt biến rõ ràng trong môi trường triển khai và để Collector báo lỗi khi biến bắt buộc bị thiếu. Không dựa vào một giá trị mặc định ẩn cho endpoint production.

## Biến môi trường là chuỗi và kiểu dữ liệu cấu hình

Environment variables được cung cấp dưới dạng chuỗi. Khi thay thế vào YAML, kết quả vẫn phải phù hợp với kiểu dữ liệu mà component mong đợi:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: ${env:OTEL_GRPC_ENDPOINT}

processors:
  batch:
    timeout: ${env:OTEL_BATCH_TIMEOUT}
    send_batch_size: ${env:OTEL_BATCH_SIZE}
~~~

Ví dụ giả định biến môi trường có các giá trị hợp lệ như 0.0.0.0:4317, 5s và 1024. Giá trị duration cần theo cú pháp thời lượng mà component chấp nhận; giá trị số cần parse thành kiểu số phù hợp. Việc đặt dấu nháy có thể khiến YAML giữ giá trị thành chuỗi, vì vậy phải kiểm tra schema của trường và validate sau khi thay thế.

Đừng dùng cùng một biến cho nhiều trường có kiểu hoặc ý nghĩa khác nhau chỉ để giảm số lượng biến. Tên biến nên cho biết component và mục đích, ví dụ OTEL_BATCH_TIMEOUT hoặc OTEL_OTLP_GRPC_ENDPOINT.

## Phân biệt biến của Collector với biến OTEL_* trong JVM

Trong một hệ thống Java/Spring Boot và Collector, có thể có hai tiến trình độc lập:

- JVM chạy ứng dụng, có thể nạp OpenTelemetry Java Agent hoặc SDK autoconfigure.
- Collector chạy như sidecar, daemon hoặc deployment riêng.

Các biến OTEL_* có thể được Java Agent/SDK đọc trực tiếp để cấu hình Resource, sampler, propagator và exporter. Collector không tự động kế thừa toàn bộ ngữ nghĩa cấu hình của Java Agent.

| Biến | Khi được JVM Java Agent/SDK đọc | Khi Collector đọc |
|---|---|---|
| OTEL_SERVICE_NAME | Đặt service.name cho telemetry do ứng dụng phát | Chỉ có tác dụng nếu Collector config tham chiếu biến hoặc component có hỗ trợ riêng |
| OTEL_EXPORTER_OTLP_ENDPOINT | Cấu hình endpoint exporter của SDK | Không tự đổi endpoint exporter Collector |
| OTEL_TRACES_EXPORTER | Chọn exporter traces của SDK/autoconfigure | Không tự bật/tắt Collector traces pipeline |
| OTEL_METRICS_EXPORTER | Chọn exporter metrics của SDK/autoconfigure | Không tự bật/tắt Collector metrics pipeline |
| OTEL_LOGS_EXPORTER | Chọn exporter logs của SDK nếu có nguồn LogRecord | Không tự tạo log receiver hoặc appender trong Collector |

Nếu JVM và Collector cùng chạy trong một container, hai tiến trình có thể nhìn thấy một số biến môi trường giống nhau, nhưng mỗi tiến trình chỉ diễn giải chúng theo cấu hình của mình. Tách prefix cho biến dành riêng của Collector, ví dụ OTEL_COLLECTOR_*, giúp tránh nhầm lẫn với biến chuẩn của OpenTelemetry SDK.

## Cấu hình từ shell và service manager

Khi chạy thủ công trên Linux, có thể export biến trước khi khởi động:

~~~bash
export OTEL_COLLECTOR_EXPORT_ENDPOINT=https://telemetry.example.net
export OTEL_COLLECTOR_AUTH_HEADER='Bearer token-from-secret-store'

otelcol-contrib --config=file:/etc/otelcol/config.yaml
~~~

Các biến chỉ có trong môi trường của tiến trình được khởi chạy từ shell đó và các tiến trình con. Mở một terminal khác hoặc sửa file profile không tự thay đổi môi trường của Collector đang chạy.

Với systemd, biến có thể được khai báo trong Environment hoặc EnvironmentFile của service unit:

~~~ini
[Service]
EnvironmentFile=/etc/otelcol/collector.env
ExecStart=/usr/bin/otelcol-contrib --config=file:/etc/otelcol/config.yaml
Restart=on-failure
~~~

File EnvironmentFile cần quyền đọc hạn chế nếu chứa credential. Sau khi thay đổi unit hoặc environment file, systemd cần reload cấu hình service và khởi động lại tiến trình để nhận môi trường mới.

## Docker và Docker Compose

Docker có thể truyền biến vào container qua environment hoặc env_file:

~~~yaml
services:
  otel-collector:
    image: otel/opentelemetry-collector-contrib:<pinned-version>
    command:
      - --config=file:/etc/otelcol/config.yaml
    environment:
      OTEL_COLLECTOR_EXPORT_ENDPOINT: https://telemetry.example.net
    env_file:
      - collector.env
    volumes:
      - ./collector.yaml:/etc/otelcol/config.yaml:ro
~~~

Trong Compose, biểu thức ${VAR} ở file compose thường được thay thế bởi Compose từ môi trường của máy chạy lệnh hoặc file .env. Còn biểu thức ${env:VAR} bên trong Collector YAML được Collector phân giải từ môi trường của container khi tiến trình khởi động. Đây là hai thời điểm và hai cơ chế khác nhau.

Giá trị dùng để render Compose không tự động trở thành environment của container. Muốn Collector nhìn thấy biến, phải truyền nó qua environment hoặc env_file. Nếu cùng một tên xuất hiện ở cả hai nơi, mục environment của service có độ ưu tiên cao hơn env_file; tùy chọn -e của lệnh docker compose run có thể ghi đè cho container chạy một lần. Có thể dùng docker compose config để xem cấu hình đã render, nhưng cần che các giá trị nhạy cảm trước khi lưu hoặc chia sẻ output.

Ví dụ file collector.yaml:

~~~yaml
exporters:
  otlphttp/primary:
    endpoint: ${env:OTEL_COLLECTOR_EXPORT_ENDPOINT}
~~~

Nếu chỉ đặt biến trong file .env của Compose nhưng không truyền nó vào container qua environment hoặc env_file, Collector không nhìn thấy biến đó. Kiểm tra cấu hình đã render của Compose và environment bên trong container mà không in giá trị secret ra màn hình.

## Kubernetes: ConfigMap, Secret và Pod environment

Trong Kubernetes, ConfigMap phù hợp cho cấu hình không bí mật như endpoint nội bộ, port hoặc batch timeout. Secret phù hợp cho token, certificate và private key. Có thể inject chúng thành environment variables hoặc mount thành file:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: otel-collector-config
data:
  collector.yaml: |
    exporters:
      otlphttp/primary:
        endpoint: ${env:OTEL_COLLECTOR_EXPORT_ENDPOINT}
        headers:
          Authorization: ${env:OTEL_COLLECTOR_AUTH_HEADER}
    service:
      pipelines:
        traces:
          receivers: [otlp]
          processors: [batch]
          exporters: [otlphttp/primary]
~~~

Deployment có thể inject biến:

~~~yaml
env:
  - name: OTEL_COLLECTOR_EXPORT_ENDPOINT
    value: https://telemetry.example.net
  - name: OTEL_COLLECTOR_AUTH_HEADER
    valueFrom:
      secretKeyRef:
        name: otel-exporter-auth
        key: authorization
~~~

Khi dùng Helm, kiểm tra cả values, template đã render, ConfigMap/Secret được tạo và Pod spec cuối cùng. Giá trị trong values.yaml chưa chắc là giá trị cuối cùng nếu chart có default, helper template hoặc override từ lệnh helm upgrade.

Nếu cùng tên biến được khai báo qua envFrom và mục env tường minh của container, giá trị trong env tường minh sẽ được ưu tiên. Kiểm tra Pod spec sau khi admission/controller đã áp dụng cấu hình; manifest đầu vào có thể khác Pod đang chạy nếu deployment đã rollout một revision mới.

Environment variables của container được chốt khi container được tạo. Thay ConfigMap/Secret được inject dưới dạng environment không tự cập nhật môi trường của tiến trình hiện tại; cần rollout/recreate Pod. Nếu mount file, nội dung volume có thể được cập nhật theo cơ chế Kubernetes, nhưng Collector không nhất thiết tự reload cấu hình. Chỉ dựa vào reload nếu Collector version và cách triển khai hỗ trợ rõ ràng.

Không dùng kubectl get secret -o yaml hoặc lệnh printenv để đưa toàn bộ secret vào log/ticket. Khi xác minh, chỉ kiểm tra biến có tồn tại và không rỗng; không in token hoặc private key.

## Quản lý secret và giá trị nhạy cảm

Environment variables thuận tiện nhưng không phải kho bí mật. Giá trị có thể lộ qua process inspection, crash dump, diagnostic bundle, shell history hoặc log khởi động nếu bị in ra. Với credentials:

- Dùng secret manager hoặc Kubernetes Secret được bảo vệ phù hợp.
- Giới hạn quyền đọc file và quyền truy cập Secret.
- Ưu tiên mount file nếu component có hỗ trợ đường dẫn credential/certificate.
- Nếu buộc dùng environment variable, inject ở runtime và không ghi giá trị vào repository hoặc image.
- Không echo biến, bật shell tracing hoặc đưa cấu hình đã resolve có secret vào log.
- Thiết kế rotation và rollout để Collector nhận credential mới.

Collector config có thể tham chiếu biến môi trường cho headers, nhưng không nên coi việc thay thế thành công là bằng chứng secret được bảo vệ. Bảo mật còn phụ thuộc cách secret được lưu, truyền, mount và quyền của tiến trình.

## Giá trị nào thực sự được nạp?

Để tìm giá trị cuối cùng, phải truy vết từ lệnh chạy thực tế:

1. Xác định đúng Collector binary, version và process/container/pod đang chạy.
2. Đọc command/args để biết mọi tham số --config và thứ tự của chúng.
3. Xác định config provider tương ứng với từng URI.
4. Đọc đúng các file được mount hoặc cung cấp cho tiến trình.
5. Liệt kê tên biến môi trường mà cấu hình tham chiếu; kiểm tra biến có tồn tại mà không in secret.
6. Phân giải các biểu thức env provider và kiểm tra kiểu dữ liệu sau thay thế.
7. Xem các key bị khai báo lặp ở nhiều nguồn và xác định giá trị thắng theo thứ tự merge.
8. Chạy validate bằng đúng binary và các config arguments đang dùng.
9. Khởi động Collector trong môi trường tương đương và kiểm tra startup log, component status, receiver/exporter và telemetry thử nghiệm.

Không suy ra cấu hình hiệu lực chỉ từ một file YAML trong repository. Một Pod cũ có thể vẫn chạy image hoặc ConfigMap revision trước đó; một service unit có thể dùng file EnvironmentFile khác; một biến được khai báo trong host chưa chắc đã được truyền vào container.

## Validate cấu hình trước khi triển khai

Với Collector distribution có lệnh validate, có thể kiểm tra cấu hình bằng chính binary:

~~~bash
otelcol-contrib validate \
  --config=file:/etc/otelcol/base.yaml \
  --config=file:/etc/otelcol/production.yaml
~~~

Lệnh validate giúp phát hiện lỗi cấu trúc, component không tồn tại và một số giá trị không hợp lệ. Chạy nó trong cùng môi trường có biến và file cần thiết; nếu biến tham chiếu bị thiếu, validation có thể thất bại. Validate không chứng minh endpoint backend truy cập được hoặc credentials có quyền ghi.

Sau khi validate:

- Khởi động canary Collector bằng đúng command/args.
- Kiểm tra startup logs và cảnh báo component.
- Gửi một trace/metric/log thử nghiệm.
- Kiểm tra receiver nhận và exporter gửi thành công.
- Theo dõi export errors, queue size, refused spans/metrics/log records và memory.
- Xác minh backend nhận dữ liệu với Resource và signal mong đợi.

Không bật debug logging ở mức quá chi tiết trong production chỉ để xem toàn bộ cấu hình đã resolve; có thể làm lộ secret và tạo lượng log lớn. Nếu cần kiểm tra một biến, chỉ in trạng thái set/unset hoặc một giá trị không nhạy cảm đã được xác nhận.

## Ví dụ truy vết một cấu hình hoàn chỉnh

Collector YAML:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: ${env:OTEL_COLLECTOR_GRPC_LISTEN}

processors:
  batch:
    timeout: ${env:OTEL_COLLECTOR_BATCH_TIMEOUT}

exporters:
  otlphttp/primary:
    endpoint: ${env:OTEL_COLLECTOR_EXPORT_ENDPOINT}
    headers:
      Authorization: ${env:OTEL_COLLECTOR_AUTH_HEADER}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlphttp/primary]
~~~

Environment của Collector:

~~~bash
OTEL_COLLECTOR_GRPC_LISTEN=0.0.0.0:4317
OTEL_COLLECTOR_BATCH_TIMEOUT=5s
OTEL_COLLECTOR_EXPORT_ENDPOINT=https://telemetry.example.net
OTEL_COLLECTOR_AUTH_HEADER=Bearer-token-from-secret
~~~

Khi khởi động, Collector thay các tham chiếu bằng giá trị môi trường rồi giải mã cấu hình receiver, processor và exporter. Nếu biến endpoint không tồn tại, config không thể được phân giải. Nếu timeout không theo định dạng mà batch processor chấp nhận, validate hoặc khởi tạo component sẽ báo lỗi. Nếu token sai, config có thể hợp lệ nhưng exporter nhận lỗi xác thực khi gửi dữ liệu.

Ví dụ này cho thấy ba loại lỗi khác nhau: thiếu biến là lỗi phân giải cấu hình; giá trị sai kiểu/format là lỗi validate hoặc khởi tạo; credential không hợp lệ là lỗi runtime khi kết nối backend. Chẩn đoán đúng lớp giúp tránh thay đổi nhầm file hoặc biến.

## Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Collector báo không tìm thấy biến | Biến chưa được truyền vào process/container hoặc sai tên | Kiểm tra tên biến và trạng thái tồn tại trong đúng process |
| Endpoint rỗng dù host đã export biến | Biến chỉ có trong shell khác hoặc không được truyền vào container | Kiểm tra Compose environment, Pod env hoặc systemd EnvironmentFile |
| Sửa YAML nhưng runtime không đổi | Collector đang đọc file khác hoặc process chưa restart | Kiểm tra --config arguments và thời điểm khởi động |
| Giá trị từ file khác ghi đè | Nhiều --config được ghép theo thứ tự | Kiểm tra toàn bộ config locations và key trùng |
| Giá trị duration/number bị từ chối | Biến chuỗi không đúng format hoặc bị quote sai | Kiểm tra kiểu trường và giá trị sau substitution |
| Biến OTEL_EXPORTER_OTLP_ENDPOINT không đổi Collector exporter | Collector YAML không tham chiếu biến đó | Thêm env provider reference phù hợp hoặc sửa exporter config |
| JVM gửi được nhưng Collector không export tiếp | Hai tiến trình có config và endpoint riêng | Kiểm tra JVM SDK exporter và Collector exporter tách biệt |
| Secret cũ vẫn được dùng sau rotation | Pod/process chưa được recreate hoặc file mount chưa được reload | Kiểm tra rollout và cơ chế reload được hỗ trợ |
| Validate thành công nhưng backend từ chối | Auth/TLS/network hoặc quyền backend sai | Kiểm tra runtime exporter errors và credentials |
| Config provider không được nhận diện | Provider không có trong Collector distribution | Kiểm tra component/provider của binary đang chạy |

## Checklist kiểm soát cấu hình hiệu lực

- Ghi lại binary, version và command line của Collector.
- Liệt kê mọi --config theo đúng thứ tự.
- Xác định provider có trong Collector distribution.
- Tách cấu hình nền và cấu hình môi trường theo trách nhiệm rõ ràng.
- Dùng ${env:VAR} cho trường thực sự cần lấy từ environment.
- Kiểm tra biến bắt buộc có tồn tại và không rỗng.
- Xác minh kiểu dữ liệu và format của duration, number, boolean, endpoint.
- Không nhầm OTEL_* của Java Agent/SDK với cấu hình pipeline của Collector.
- Kiểm tra biến được inject vào đúng process/container/pod.
- Dùng ConfigMap cho cấu hình không bí mật và Secret/secret manager cho credential.
- Không in token, private key hoặc cấu hình đã resolve chứa secret.
- Validate bằng đúng binary và toàn bộ config arguments.
- Restart/rollout khi thay đổi environment hoặc cấu hình mà runtime không hỗ trợ reload.
- Kiểm tra startup, exporter errors và telemetry thực tế ở backend.

Giá trị Collector thực sự sử dụng được quyết định bởi nguồn cấu hình mà tiến trình nạp, thứ tự ghép các nguồn và những biến môi trường được tham chiếu trong cấu hình. Phân biệt rõ OTEL_* của JVM với biến của Collector, xác minh đúng container/pod và validate cấu hình sau khi thay thế giúp tránh tình trạng file YAML đúng nhưng runtime dùng giá trị khác. Quản lý secret và rollout theo vòng đời tiến trình hoàn tất quy trình từ cấu hình trong repository đến cấu hình đang chạy.
