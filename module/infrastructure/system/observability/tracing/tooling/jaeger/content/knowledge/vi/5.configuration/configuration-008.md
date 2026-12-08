# Tham chiếu biến môi trường trong YAML và giá trị mặc định

## Mục tiêu và bối cảnh

Jaeger v2 được cấu hình bằng file YAML theo mô hình OpenTelemetry Collector. Khi chuyển cùng một cấu hình giữa máy local, Docker Compose, Kubernetes và production, một số giá trị cần thay đổi theo môi trường: địa chỉ bind receiver, endpoint storage, đường dẫn certificate, số lượng trace giữ trong bộ nhớ hoặc thông tin xác thực.

Tham chiếu biến môi trường ngay trong YAML giúp giữ cấu trúc cấu hình nhất quán và đưa giá trị triển khai vào môi trường chạy. Cú pháp cần dùng là `${env:TEN_BIEN}`; có thể chỉ định giá trị dự phòng bằng `${env:TEN_BIEN:-gia-tri-mac-dinh}`. Jaeger v2 dùng cơ chế phân giải cấu hình của OpenTelemetry Collector, vì vậy cần phân biệt biến môi trường được tham chiếu trong YAML với cách Jaeger v1 từng dùng environment variable để tự động ghi đè nhiều tùy chọn.

Bài học này hướng dẫn cách khai báo biến, thiết kế giá trị mặc định, truyền biến vào tiến trình Jaeger và kiểm tra cấu hình đã được phân giải. Các ví dụ tập trung vào Jaeger v2 nhận OTLP, cấu hình storage và triển khai local/container.

## Jaeger v2 đọc biến môi trường như thế nào?

Jaeger v2 được cấu hình chủ yếu qua file YAML. Việc đặt một biến bất kỳ như `JAEGER_LISTEN_HOST` hoặc `ES_ENDPOINT` trong môi trường không tự động làm thay đổi cấu hình. File YAML phải tham chiếu rõ biến đó.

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

Nếu `JAEGER_LISTEN_HOST` không được đặt hoặc có giá trị rỗng, phần hostname dùng `localhost`. Nếu biến được đặt thành `0.0.0.0`, receiver bind trên mọi interface trong network namespace của tiến trình. Đây là ví dụ được tài liệu Jaeger v2 dùng để minh họa trường hợp chạy trong container.

Khởi động Jaeger với file cấu hình:

```powershell
jaeger --config .\jaeger.yaml
```

Khi Jaeger khởi động, config provider của Collector phân giải tham chiếu biến môi trường trong YAML rồi tạo các component từ cấu hình kết quả. Vì thế, biến phải có trong môi trường của chính tiến trình Jaeger tại thời điểm khởi động.

## Cú pháp tham chiếu và giá trị mặc định

| Cú pháp | Ý nghĩa | Cách dùng |
|---|---|---|
| `${env:VAR}` | Lấy giá trị từ biến `VAR` | Dùng cho giá trị cần được cung cấp từ môi trường. |
| `${env:VAR:-default}` | Lấy `VAR`; dùng `default` khi biến unset hoặc rỗng | Dùng cho endpoint hoặc giá trị có fallback an toàn. |
| `${env:VAR:-}` | Fallback là chuỗi rỗng | Chỉ dùng khi component chấp nhận giá trị rỗng và đã kiểm tra behavior của phiên bản. |
| `$$` | Escape ký tự `$` để giữ dấu dollar theo nghĩa literal | Dùng khi giá trị cấu hình thật sự cần chứa `$`. |

Ví dụ dùng một biến trong chuỗi endpoint:

```yaml
endpoint: "${env:OTLP_HOST:-localhost}:${env:OTLP_PORT:-4317}"
```

Kết quả được ghép thành một chuỗi, chẳng hạn `localhost:4317` nếu cả hai biến đều không có giá trị. Có thể tham chiếu nhiều biến trong cùng một chuỗi, nhưng cần bảo đảm kết quả cuối cùng đúng định dạng mà component yêu cầu.

Toán tử `:-` theo cách viết shell/Bash: fallback được dùng khi biến chưa được đặt hoặc giá trị rỗng. Điều này khác với việc chỉ kiểm tra biến có tồn tại hay không. Nếu một biến được đặt thành chuỗi rỗng, `${env:VAR:-default}` vẫn dùng `default`.

Với biến bắt buộc, nên tham chiếu trực tiếp và kiểm tra cấu hình khởi động để phát hiện thiếu biến. Không nên tạo một giá trị mặc định giả cho credential, password hoặc token: Jaeger có thể khởi động với thông tin sai rồi chỉ thất bại khi kết nối storage hoặc backend.

## Giá trị mặc định của YAML khác với fallback của biến môi trường

Có ba lớp giá trị cần phân biệt:

1. **Mặc định của component:** do component quy định khi một thuộc tính không xuất hiện trong YAML. Ví dụ receiver hoặc processor có thể có endpoint, timeout hay giới hạn mặc định.
2. **Fallback trong tham chiếu môi trường:** do người viết YAML khai báo bằng `:-`, chỉ được dùng khi biến môi trường không có giá trị.
3. **Giá trị cấu hình tường minh:** giá trị cuối cùng sau khi biến được phân giải; nó ghi đè mặc định của component cho thuộc tính tương ứng.

Ví dụ:

```yaml
processors:
  batch:
    timeout: "${env:TRACE_BATCH_TIMEOUT:-5s}"
```

Ở đây, `5s` là fallback do cấu hình đặt ra. Nếu `TRACE_BATCH_TIMEOUT=2s`, giá trị cuối cùng là `2s`. Nếu bỏ thuộc tính `timeout` hoàn toàn, component sẽ dùng mặc định của chính nó. Không nên gọi hai loại mặc định này là một, vì khi điều tra hành vi cấu hình cần biết giá trị đến từ component, file YAML hay môi trường triển khai.

## Ví dụ cấu hình Jaeger v2 dùng biến môi trường

Ví dụ sau dùng OTLP receiver, batch processor, Jaeger storage exporter và in-memory backend. Các biến môi trường cho phép thay đổi hostname receiver và số trace giữ trong bộ nhớ giữa các môi trường.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4318"

processors:
  batch:
    timeout: "${env:TRACE_BATCH_TIMEOUT:-5s}"

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory

extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: ${env:JAEGER_MAX_TRACES:-100000}
  jaeger_query:
    storage:
      traces: local_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Các điểm cần chú ý:

- `JAEGER_LISTEN_HOST` được nội suy vào cả hai endpoint; fallback là `localhost`.
- `TRACE_BATCH_TIMEOUT` điều khiển timeout gom batch; fallback là `5s`.
- `JAEGER_MAX_TRACES` điều khiển giới hạn trace của memory backend; fallback là `100000`.
- `jaeger_query` và exporter cùng tham chiếu backend `local_memory` để đường ghi và đường đọc dùng chung storage.
- `service.extensions` và `service.pipelines` bật các component đã khai báo. Chỉ khai báo component không có nghĩa nó tự chạy.

In-memory storage phù hợp cho học tập và kiểm thử local. Trace sẽ mất khi tiến trình dừng và giới hạn `max_traces` không phải chính sách retention production. Khi chuyển sang storage bền vững, hãy tham chiếu biến môi trường trong các trường endpoint, TLS hoặc credential theo schema của backend đang sử dụng.

## Thiết lập biến trên Windows PowerShell

Biến môi trường cần tồn tại trong process khởi chạy Jaeger. Trong PowerShell, `$env:NAME` đặt biến cho phiên shell hiện tại và các tiến trình con được khởi chạy từ phiên đó.

```powershell
$env:JAEGER_LISTEN_HOST = "127.0.0.1"
$env:TRACE_BATCH_TIMEOUT = "3s"
$env:JAEGER_MAX_TRACES = "50000"

jaeger --config .\jaeger.yaml
```

Với cấu hình local, bind `127.0.0.1` giới hạn receiver ở loopback của máy. Nếu Jaeger chạy trong container và cần nhận kết nối từ container khác hoặc từ Docker port forwarding, có thể đặt `JAEGER_LISTEN_HOST` thành `0.0.0.0` bên trong container, đồng thời giới hạn host port publish theo nhu cầu.

Đặt biến trong một cửa sổ PowerShell không tự cập nhật tiến trình Jaeger đang chạy ở cửa sổ khác. Sau khi đổi biến, cần khởi động lại tiến trình để cấu hình được phân giải lại.

## Thiết lập biến trên Linux/macOS và Docker Compose

Trong shell POSIX, dùng `export` trước khi khởi chạy:

```bash
export JAEGER_LISTEN_HOST=0.0.0.0
export TRACE_BATCH_TIMEOUT=5s
export JAEGER_MAX_TRACES=100000

jaeger --config ./jaeger.yaml
```

Với Docker Compose, khai báo biến trong `environment` để container nhận được giá trị. Ví dụ:

```yaml
services:
  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    command: ["--config", "/etc/jaeger/config.yaml"]
    environment:
      JAEGER_LISTEN_HOST: "0.0.0.0"
      TRACE_BATCH_TIMEOUT: "5s"
      JAEGER_MAX_TRACES: "100000"
    volumes:
      - ./jaeger.yaml:/etc/jaeger/config.yaml:ro
    ports:
      - "127.0.0.1:16686:16686"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
```

`environment` truyền biến vào container. Biến chỉ được phân giải nếu file `jaeger.yaml` tham chiếu đúng tên. `command` yêu cầu Jaeger đọc file đã mount; nếu bỏ file config và dùng built-in all-in-one config, có thể dùng `--set` cho các override được hỗ trợ thay vì giả định một biến tùy ý sẽ thay đổi cấu hình built-in.

## Kubernetes: ConfigMap và Secret

Trên Kubernetes, nên tách cấu hình không nhạy cảm và dữ liệu bí mật. ConfigMap phù hợp với giá trị như hostname bind, timeout hoặc giới hạn; Secret phù hợp với password, token, private key và thông tin xác thực.

Ví dụ khai báo ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: jaeger-runtime
data:
  JAEGER_LISTEN_HOST: "0.0.0.0"
  TRACE_BATCH_TIMEOUT: "5s"
  JAEGER_MAX_TRACES: "100000"
```

Ví dụ tham chiếu biến từ ConfigMap trong Pod:

```yaml
envFrom:
  - configMapRef:
      name: jaeger-runtime
```

Nếu một giá trị là credential, tạo Secret và tham chiếu riêng:

```yaml
env:
  - name: STORAGE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: jaeger-storage-credentials
        key: password
```

Sau đó YAML Jaeger có thể tham chiếu `${env:STORAGE_PASSWORD}` trong trường credential đúng theo schema của storage exporter/backend. Không đưa giá trị Secret vào ConfigMap, file cấu hình đã commit hoặc command line dễ bị lưu trong lịch sử shell.

Khi dùng `envFrom` hoặc `valueFrom`, hãy xác nhận biến có mặt trong container đang chạy. Biến được đặt trên máy điều khiển `kubectl` không tự xuất hiện trong Pod. Cập nhật ConfigMap/Secret dạng environment variable thường cần rollout Pod để process nhận giá trị mới; thay đổi object trong API server không thay đổi environment của process đã khởi động.

## Biến môi trường của Jaeger v2 và biến của OpenTelemetry SDK

Có hai mục đích dễ bị nhầm:

| Nhóm | Ví dụ | Tác dụng |
|---|---|---|
| Biến được YAML tham chiếu | `JAEGER_LISTEN_HOST`, `JAEGER_MAX_TRACES`, `STORAGE_PASSWORD` | Chỉ ảnh hưởng trường cấu hình có `${env:...}` tương ứng. |
| Biến chuẩn của OpenTelemetry Go SDK | `OTEL_EXPORTER_OTLP_ENDPOINT` | Điều khiển hành vi SDK telemetry nội bộ mà Jaeger v2 sử dụng, theo các quy tắc của OpenTelemetry SDK. |

Ví dụ `OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318` được Jaeger v2 nhận tự động cho hành vi OpenTelemetry Go SDK. Nó không phải cách ghi đè tùy ý trường `receivers.otlp.protocols.http.endpoint` trong YAML. Nếu muốn thay đổi endpoint receiver của Jaeger, hãy dùng `${env:...}` trong đúng trường YAML hoặc cơ chế override `--set` được hỗ trợ.

Tương tự, không nên mang nguyên cách cấu hình Jaeger v1 sang Jaeger v2. Các biến v1 như `SPAN_STORAGE_TYPE` hoặc `COLLECTOR_OTLP_ENABLED` không tự động biến thành override cho YAML Jaeger v2. Hãy chuyển cấu hình sang component và pipeline tương ứng, rồi tham chiếu biến rõ ràng nếu cần giá trị theo môi trường.

## Override bằng `--set` khi dùng cấu hình tích hợp

Jaeger v2 còn hỗ trợ `--set` để ghi đè một số giá trị cấu hình bằng đường dẫn khóa. Ví dụ:

```bash
jaeger --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317
```

Cách này hữu ích khi chạy role all-in-one dùng cấu hình tích hợp sẵn và chỉ cần thay một vài thuộc tính. `--set` là cơ chế override cấu hình lúc khởi chạy, còn `${env:VAR}` là tham chiếu biến bên trong YAML. Hai cách có thể phục vụ các tình huống khác nhau; cần xem đúng cú pháp và giới hạn của phiên bản Jaeger đang dùng.

Nếu dùng file YAML riêng, nên đặt giá trị theo môi trường bằng tham chiếu biến ngay trong file để cấu hình có thể đọc và kiểm tra được. Nếu dùng built-in config, `--set` có thể đơn giản hơn cho một override đơn lẻ.

## Escape ký tự dollar

Collector dùng dấu `$` để nhận diện tham chiếu. Nếu giá trị thực cần chứa ký tự dollar, dùng `$$` để escape theo quy tắc cấu hình Collector.

Ví dụ:

```yaml
exporters:
  prometheus:
    endpoint: "prometheus:8889"
    namespace: "$$billing"
```

Giá trị namespace sau khi xử lý chứa `$billing` theo nghĩa literal, không phải tham chiếu biến môi trường. Quy tắc này quan trọng khi cấu hình có biểu thức hoặc chuỗi của component khác cũng dùng ký tự dollar.

## Kiểu dữ liệu và cách viết YAML an toàn

Biến môi trường thường được cung cấp dưới dạng chuỗi, nhưng trường cấu hình đích có thể yêu cầu string, integer, boolean hoặc duration. Cần bảo đảm giá trị được phân giải có định dạng phù hợp với kiểu trường và phiên bản Collector framework được Jaeger đóng gói.

Một số thực hành tốt:

- Với endpoint, hostname, path và credential, đặt tham chiếu trong YAML string có dấu nháy.
- Với trường số như `max_traces`, dùng giá trị fallback dạng số hợp lệ, ví dụ `100000`; không thêm đơn vị hoặc ký tự không thuộc kiểu.
- Với duration, dùng định dạng mà component yêu cầu, ví dụ `5s`, `250ms`.
- Tránh giá trị số có số 0 ở đầu như `0123`, vì YAML parser có thể diễn giải khác dự kiến ở một số phiên bản.
- Tránh dùng chuỗi giống boolean hoặc null như `true`, `false`, `null` cho trường string nếu không có dấu nháy.
- Không nối biến tùy ý vào YAML phức tạp; chỉ tham chiếu ở vị trí mà schema component cho phép.

Ví dụ rõ kiểu:

```yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: ${env:JAEGER_MAX_TRACES:-100000}

receivers:
  otlp:
    protocols:
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4318"
```

Nếu cấu hình không hợp lệ sau khi phân giải, lỗi có thể xuất hiện ở bước đọc YAML, chuyển đổi kiểu hoặc validate component. Hãy kiểm tra cả giá trị môi trường thực tế và kiểu trường, không chỉ cú pháp tham chiếu.

## Quản lý secret và tránh lộ cấu hình

Biến môi trường giúp tách credential khỏi YAML, nhưng không tự động làm credential an toàn. Người có quyền đọc process environment, container inspection hoặc Pod spec có thể vẫn truy cập giá trị đó. Cần giới hạn quyền và chọn cơ chế secret phù hợp.

- Không đặt token/password giả làm fallback trong `${env:SECRET:-...}`.
- Không in toàn bộ environment hoặc cấu hình đã phân giải ra log khi có credential.
- Dùng Kubernetes Secret, Docker secret hoặc secret manager được nền tảng hỗ trợ.
- Giới hạn quyền đọc Secret và quyền truy cập vào container/process.
- Luân chuyển credential có kế hoạch; sau khi cập nhật biến, khởi động lại workload để process nhận giá trị mới nếu không có cơ chế reload được hỗ trợ.
- Giữ file YAML trong source control ở dạng không chứa secret thật; cung cấp giá trị qua môi trường triển khai.

Một fallback an toàn có thể là `localhost` cho endpoint local hoặc `5s` cho timeout. Một fallback cho password thường là lựa chọn không an toàn vì nó che giấu việc thiếu secret và có thể khiến ứng dụng kết nối bằng thông tin không mong muốn.

## Chẩn đoán khi biến môi trường không được áp dụng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Giá trị luôn là fallback | Biến chưa được truyền vào process, tên sai hoặc biến có giá trị rỗng | Kiểm tra environment của đúng process/container và so sánh tên biến trong YAML. |
| Jaeger báo lỗi khi đọc config | Sai cú pháp `${env:...}`, giá trị không đúng kiểu hoặc cấu hình component sai | Kiểm tra dấu ngoặc, dấu `:-`, kiểu field và log khởi động. |
| Chạy local được nhưng Docker không nhận biến | Biến chỉ tồn tại trên host, chưa khai báo `environment`/`env_file` trong container | Kiểm tra `docker inspect`/Compose config và environment trong container. |
| Kubernetes dùng giá trị cũ | Pod đã chạy trước khi ConfigMap/Secret được cập nhật | Tạo rollout mới để process nhận environment mới. |
| Endpoint ghép sai | Biến chứa scheme/port nhưng YAML lại nối thêm scheme/port | Quy định rõ biến chỉ chứa hostname, host:port hay URL đầy đủ. |
| Giá trị số bị parse sai | Biến có số 0 đầu, chữ hoặc đơn vị không hợp lệ | Kiểm tra giá trị cuối cùng theo kiểu của field; dùng biểu diễn số chuẩn. |
| Credential không kết nối được | Secret thiếu, sai key, hết hạn hoặc fallback không phù hợp | Kiểm tra secret reference, quyền truy cập và lỗi authentication của backend. |
| `OTEL_EXPORTER_OTLP_ENDPOINT` không đổi receiver | Nhầm biến SDK với tham chiếu YAML | Dùng `${env:VAR}` trong trường receiver hoặc `--set` cho override tương ứng. |

Quy trình kiểm tra:

1. Xác nhận Jaeger đang chạy bằng file YAML nào và đúng phiên bản image nào.
2. Tìm tham chiếu `${env:...}` trong file và ghi rõ biến nào bắt buộc, biến nào có fallback.
3. Kiểm tra biến được truyền vào đúng tiến trình: PowerShell child process, Docker container hoặc Kubernetes Pod.
4. Kiểm tra giá trị có rỗng hay không và so sánh với fallback sau toán tử `:-`.
5. Đọc log khởi động để tìm lỗi parse, kiểu dữ liệu, component validation hoặc lỗi kết nối storage.
6. Thử một biến ít rủi ro như hostname hoặc timeout để xác nhận quá trình phân giải trước khi kiểm tra credential.
7. Khởi động lại Jaeger sau khi đổi environment và gửi một trace kiểm thử để xác nhận endpoint thực sự hoạt động.

## Checklist trước khi triển khai

- [ ] Mọi biến dùng trong YAML đã được liệt kê và có tên nhất quán.
- [ ] Biến bắt buộc không có fallback giả cho credential hoặc endpoint production.
- [ ] Biến tùy chọn có fallback hợp lý bằng cú pháp `:-`.
- [ ] Giá trị mặc định của biến được phân biệt với mặc định nội tại của component.
- [ ] Giá trị sau phân giải phù hợp kiểu dữ liệu của trường YAML.
- [ ] Biến được truyền vào đúng process/container/Pod.
- [ ] Các biến thay đổi theo môi trường không chứa secret trong source control.
- [ ] Đã kiểm tra log khởi động và xác nhận cấu hình hợp lệ.
- [ ] Đã gửi trace kiểm thử và xác nhận Jaeger lưu, truy vấn được trace.

## Ghi nhớ

Trong Jaeger v2, file YAML là nguồn cấu hình chính. Dùng `${env:VAR}` để lấy giá trị từ môi trường và `${env:VAR:-default}` để đặt fallback khi biến chưa được đặt hoặc rỗng. Biến chỉ ảnh hưởng đến trường YAML có tham chiếu tương ứng; Jaeger v2 không tự động áp dụng cơ chế override environment variable giống Jaeger v1. Các biến `OTEL_*` điều khiển OpenTelemetry Go SDK là một nhóm riêng, còn `--set` là cơ chế override cấu hình lúc khởi chạy.

Hãy truyền biến vào đúng tiến trình, phân biệt fallback với mặc định component, kiểm tra kiểu dữ liệu và giữ secret ngoài source control. Sau khi thay đổi môi trường, khởi động lại Jaeger và xác minh bằng log cùng một trace kiểm thử.

## Tài liệu tham khảo

- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cách Jaeger v2 tham chiếu biến môi trường trong YAML, hỗ trợ `--set` và các component cấu hình.
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): cú pháp `${env:VAR}`, giá trị mặc định `:-` và escape `$$`.
- [OpenTelemetry Collector – Configuration providers](https://opentelemetry.io/docs/collector/configuration/): cơ chế nạp và hợp nhất cấu hình qua các provider.
