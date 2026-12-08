# Cổng tiếp nhận OTLP, cổng giao diện và cổng quản trị

## Mục tiêu và bối cảnh

Khi chạy Jaeger v2 trên máy local, ứng dụng cần biết gửi trace đến endpoint nào, người vận hành cần biết mở giao diện ở đâu, còn công cụ giám sát cần truy cập các endpoint health và metrics nào. Những cổng này phục vụ các mục đích khác nhau. Nếu cấu hình sai giao thức, nhầm cổng UI với cổng ingest hoặc chỉ publish cổng ra host mà tiến trình trong container không lắng nghe, Jaeger có thể chạy nhưng không nhận được trace hoặc không mở được giao diện.

Jaeger v2 sử dụng OpenTelemetry Collector framework. Các endpoint thường được chia thành nhóm tiếp nhận dữ liệu, truy vấn trace, remote sampling và quản trị/quan sát tiến trình. Cổng mặc định có thể thay đổi bằng cấu hình; vì vậy cần đối chiếu image, file YAML và port mapping thực tế trước khi kết luận một cổng đang hoạt động.

Bài học này tập trung vào cấu hình local với Docker, cách chọn đúng endpoint cho OpenTelemetry SDK, kiểm tra cổng trên Windows, và cách chẩn đoán khi receiver, UI hoặc endpoint quản trị không truy cập được.

## Phân biệt bốn nhóm cổng

| Nhóm | Mục đích | Thành phần sử dụng |
|---|---|---|
| Ingest/write | Nhận trace từ ứng dụng | OTLP receiver hoặc receiver tương thích như Zipkin/Jaeger legacy |
| Query/UI/read | Tìm kiếm và xem trace đã lưu | Jaeger query service, Jaeger UI và client gọi Query API |
| Sampling | Cung cấp chính sách sampling tập trung cho SDK | Remote sampling extension khi được cấu hình |
| Management/observability | Health check, metrics nội bộ và thông tin tiến trình | Health check extension, Collector telemetry và expvar |

Một cổng mở ở tầng TCP chỉ cho biết có tiến trình đang lắng nghe. Nó không chứng minh endpoint dùng đúng giao thức, receiver đã được bật trong pipeline, span đã được lưu hay UI đang đọc đúng storage. Cần kiểm tra đúng lớp của luồng dữ liệu.

## Cổng tiếp nhận trace qua OTLP

Với ứng dụng dùng OpenTelemetry SDK, OTLP là lựa chọn mặc định nên ưu tiên. Jaeger v2 nhận trace qua hai giao thức phổ biến:

| Cổng mặc định | Giao thức | Endpoint | Dữ liệu |
|---:|---|---|---|
| `4317` | gRPC | `ExportTraceServiceRequest` | OTLP Protobuf |
| `4318` | HTTP | `/v1/traces` | OTLP Protobuf hoặc OTLP JSON |

Hai cổng có cùng mục đích nhận trace nhưng cách kết nối khác nhau. SDK dùng OTLP/gRPC kết nối đến host và cổng `4317`. SDK dùng OTLP/HTTP gửi HTTP POST đến đường dẫn `/v1/traces` trên cổng `4318`. Không gửi request HTTP thông thường đến cổng gRPC và không bỏ đường dẫn `/v1/traces` khi tự gọi OTLP/HTTP.

Ví dụ endpoint trên máy host:

```text
OTLP/gRPC: http://127.0.0.1:4317
OTLP/HTTP: http://127.0.0.1:4318/v1/traces
```

Trong cấu hình SDK, có thể đặt endpoint OTLP traces riêng để tránh nhầm lẫn với endpoint chung cho nhiều tín hiệu:

```powershell
$env:OTEL_SERVICE_NAME = "checkout-local"
$env:OTEL_EXPORTER_OTLP_TRACES_ENDPOINT = "http://127.0.0.1:4318/v1/traces"
$env:OTEL_EXPORTER_OTLP_TRACES_PROTOCOL = "http/protobuf"
```

Tên biến môi trường và cách SDK diễn giải endpoint tuân theo OpenTelemetry SDK của ngôn ngữ đang dùng. Nếu dùng endpoint chung `OTEL_EXPORTER_OTLP_ENDPOINT`, SDK thường tự xây dựng đường dẫn theo signal; nếu dùng biến endpoint riêng cho traces, cần cung cấp URL traces đầy đủ theo quy tắc của SDK.

Jaeger v2 chỉ lưu tracing data. Việc binary chạy trên Collector framework không có nghĩa OTLP receiver của Jaeger sẽ lưu metrics hoặc logs như một backend metrics/logs tổng quát. Hãy gửi đúng signal đến đúng hệ thống đích.

### Các cổng ingest khác có thể gặp

Một cấu hình Jaeger có thể bật receiver tương thích để nhận dữ liệu từ hệ thống cũ hoặc Zipkin. Ví dụ, Zipkin HTTP thường dùng `9411`; các giao thức Jaeger legacy có thể dùng `14250` cho gRPC hoặc `14268` cho HTTP, cùng các cổng Thrift UDP trong cấu hình tương ứng. Đây là lựa chọn tương thích; ứng dụng mới dùng OpenTelemetry nên ưu tiên OTLP `4317`/`4318`.

Không mở tất cả các cổng legacy chỉ để thử kết nối. Chỉ publish endpoint của receiver thực sự được bật trong cấu hình và có ứng dụng cần gửi dữ liệu vào đó.

## Cổng Jaeger UI và Query API

| Cổng mặc định | Giao thức | Mục đích |
|---:|---|---|
| `16686` | HTTP | Jaeger UI và Query API qua HTTP |
| `16685` | gRPC | Query API cho client truy vấn trace bằng gRPC |

Sau khi khởi động Jaeger all-in-one, mở `http://localhost:16686` hoặc `http://127.0.0.1:16686` để xem Jaeger UI. UI gọi query service để tìm kiếm và tải trace. Cổng `16686` không phải cổng gửi span từ ứng dụng.

Đối với tích hợp tự động, API truy vấn gRPC ổn định được phục vụ trên `16685` với `jaeger.api_v3.QueryService`; HTTP Query API phiên bản v3 nằm trên cổng `16686` tại các đường dẫn `/api/v3/*`. UI cũng dùng các endpoint HTTP nội bộ `/api/*`; những endpoint nội bộ này có thể thay đổi và không nên được xem là hợp đồng tích hợp ổn định.

Ví dụ truy cập UI và kiểm tra HTTP listener bằng PowerShell:

```powershell
$ui = Invoke-WebRequest -Uri "http://127.0.0.1:16686/" -UseBasicParsing
$ui.StatusCode
```

Kết quả HTTP thành công cho biết listener UI phản hồi. Để xác nhận dữ liệu truy vấn, cần gửi ít nhất một trace kiểm thử và tìm dịch vụ tương ứng trong UI.

## Cổng quản trị và quan sát tiến trình trong Jaeger v2

Trong Jaeger v2, không nên mặc định coi một cổng duy nhất là “admin port” cho mọi chức năng. Các endpoint quản trị/quan sát được tách theo mục đích. Các cổng mặc định thường gặp trong tài liệu triển khai Jaeger v2 gồm:

| Cổng mặc định | Giao thức và đường dẫn | Mục đích | Ghi chú |
|---:|---|---|---|
| `8888` | HTTP `/metrics` | Metrics nội bộ của Collector/Jaeger để Prometheus scrape | Theo dõi số span nhận, từ chối, export thành công và export lỗi. |
| `8889` | HTTP `/metrics` | Metrics của ingester | Chỉ cần khi chạy vai trò ingester có endpoint này. |
| `13133` | HTTP `/status` | Health check qua `healthcheckv2` extension | Cần extension health check được cấu hình và bật. |
| `27777` | HTTP `/` | Expvar, thông tin process theo chuẩn Go | Dùng cho chẩn đoán; không phải giao diện Jaeger UI. |

Port `8888` hữu ích khi cần phân biệt receiver có nhận span hay không và exporter có ghi span thành công hay không. Các metric Collector thường được quan tâm gồm:

- `otelcol_receiver_accepted_spans`: số span receiver chấp nhận.
- `otelcol_receiver_refused_spans`: số span receiver từ chối.
- `otelcol_exporter_sent_spans`: số span exporter gửi thành công.
- `otelcol_exporter_send_failed_spans`: số span export thất bại.

Nếu receiver nhận nhiều span nhưng exporter gửi thành công ít hơn đáng kể, hãy kiểm tra processor, queue, exporter và storage. Các bộ đếm là số tích lũy; nên xem mức tăng theo thời gian và các nhãn component thay vì so sánh một giá trị đơn lẻ.

`13133/status` giúp probe kiểm tra trạng thái tiến trình theo health check extension. Một health response không bảo đảm mọi thao tác ghi storage đều thành công; cần giám sát thêm exporter và backend storage. Tương tự, metrics endpoint trả dữ liệu chỉ xác nhận endpoint metrics hoạt động, không chứng minh ứng dụng đã gửi trace.

Các cổng quản trị/quan sát này thường chỉ cần truy cập từ mạng nội bộ hoặc hệ thống giám sát. Khi chạy local, chỉ publish ra loopback nếu cần truy cập từ host. Không đưa metrics, expvar hoặc health endpoint ra Internet.

## Các cổng sampling và endpoint bổ sung

Remote sampling cho phép SDK lấy chính sách sampling tập trung từ Jaeger. Các endpoint mặc định thường gặp là:

| Cổng | Giao thức | Mục đích |
|---:|---|---|
| `5778` | HTTP `/sampling` | Remote sampling qua HTTP |
| `5779` | gRPC | Remote sampling qua `SamplingManager` |

Chỉ publish các cổng này khi cấu hình Jaeger có remote sampling extension và SDK cần sử dụng chính sách từ xa. Nếu ứng dụng dùng sampler tĩnh trong SDK, không cần mở cổng remote sampling.

Một số bản triển khai có thể bật thêm receiver Zipkin hoặc giao thức Jaeger legacy. Bảng cổng đầy đủ và API tương ứng được mô tả trong tài liệu APIs của phiên bản Jaeger. Cổng mặc định có thể được ghi đè qua cấu hình, nên cần kiểm tra đúng version thay vì sao chép port list từ hướng dẫn Jaeger v1.

## Chạy Jaeger v2 local bằng Docker

Ví dụ dưới đây chạy Jaeger all-in-one phiên bản `2.23.0`, publish các cổng OTLP, UI, remote sampling, Zipkin và một số endpoint quản trị/quan sát ra loopback của máy host. All-in-one kết hợp vai trò collector và query trong một tiến trình, đồng thời dùng in-memory storage tạm thời. Dữ liệu trace sẽ mất khi container dừng hoặc khởi động lại.

```powershell
docker run --rm --name jaeger `
  -p 127.0.0.1:16686:16686 `
  -p 127.0.0.1:16685:16685 `
  -p 127.0.0.1:4317:4317 `
  -p 127.0.0.1:4318:4318 `
  -p 127.0.0.1:5778:5778 `
  -p 127.0.0.1:5779:5779 `
  -p 127.0.0.1:9411:9411 `
  -p 127.0.0.1:8888:8888 `
  -p 127.0.0.1:13133:13133 `
  -p 127.0.0.1:27777:27777 `
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Không phải ứng dụng nào cũng cần tất cả các cổng trên. Có thể rút gọn lệnh khi chỉ cần OTLP và UI:

```powershell
docker run --rm --name jaeger `
  -p 127.0.0.1:16686:16686 `
  -p 127.0.0.1:4317:4317 `
  -p 127.0.0.1:4318:4318 `
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Sau khi container chạy:

- Mở `http://127.0.0.1:16686` để truy cập UI.
- Cấu hình ứng dụng gửi OTLP/gRPC đến `127.0.0.1:4317` hoặc OTLP/HTTP đến `http://127.0.0.1:4318/v1/traces`.
- Nếu đã publish metrics, kiểm tra `http://127.0.0.1:8888/metrics`.
- Nếu đã bật và publish health check, kiểm tra `http://127.0.0.1:13133/status`.

### Host port và container port

Trong cú pháp Docker `-p host_port:container_port`, số bên trái là cổng trên máy host; số bên phải là cổng bên trong container. Ví dụ:

```powershell
-p 127.0.0.1:14317:4317
```

Container vẫn lắng nghe gRPC ở `4317`, nhưng ứng dụng chạy trực tiếp trên host phải kết nối `127.0.0.1:14317`. Port mapping không tự thay đổi endpoint bên trong Jaeger.

Nếu receiver trong container chỉ bind `127.0.0.1` bên trong container, Docker port forwarding từ host có thể không tới được listener đó. Khi cấu hình receiver thủ công cho container, thường cần bind `0.0.0.0` trong network namespace của container, sau đó dùng Docker publish để giới hạn địa chỉ host. Ví dụ cấu hình receiver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

Không nên nhầm `0.0.0.0` bên trong container với việc public cổng ra Internet. Địa chỉ bind bên trong và địa chỉ host publish là hai lớp cấu hình khác nhau.

## Kiểm tra cổng trên Windows

Mở một cửa sổ PowerShell khác với cửa sổ đang chạy Docker. Có thể kiểm tra TCP listener bằng `Test-NetConnection`:

```powershell
$ports = 4317, 4318, 16685, 16686, 8888, 13133
foreach ($port in $ports) {
  $result = Test-NetConnection -ComputerName 127.0.0.1 -Port $port -WarningAction SilentlyContinue
  [pscustomobject]@{
    Port = $port
    TcpSucceeded = $result.TcpTestSucceeded
  }
}
```

Kết quả `TcpSucceeded = True` xác nhận kết nối TCP đến host port thành công. Nếu `False`, kiểm tra container, port mapping, listener và xung đột cổng. Kiểm tra TCP không xác nhận payload OTLP hợp lệ hoặc API hoạt động đúng.

Kiểm tra các endpoint HTTP:

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:16686/" -UseBasicParsing
Invoke-WebRequest -Uri "http://127.0.0.1:8888/metrics" -UseBasicParsing
Invoke-WebRequest -Uri "http://127.0.0.1:13133/status" -UseBasicParsing
```

Endpoint metrics và health check chỉ trả lời nếu component tương ứng đã được bật và cổng được publish ra host. Nếu dùng cấu hình riêng, kiểm tra `service.extensions`, endpoint của extension và port mapping.

Kiểm tra port mapping và log container:

```powershell
docker port jaeger
docker logs --tail 100 jaeger
docker ps --filter "name=jaeger"
```

`docker port` cho biết host/container port mapping. Log giúp phát hiện lỗi bind port, lỗi cấu hình component, receiver hoặc storage. Nếu container thoát ngay sau khi khởi động, xem log trước khi kiểm tra endpoint.

## Gửi một trace kiểm thử qua OTLP/HTTP

Sau khi cổng `4318` đã mở, có thể gửi một span tối giản bằng OTLP JSON để kiểm tra cả receiver lẫn đường lưu trace. Ví dụ PowerShell:

```powershell
$start = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() * 1000000
$end = $start + 15000000

$payload = @{
  resourceSpans = @(
    @{
      resource = @{
        attributes = @(
          @{ key = "service.name"; value = @{ stringValue = "local-port-smoke-test" } }
        )
      }
      scopeSpans = @(
        @{
          scope = @{ name = "local-smoke-test" }
          spans = @(
            @{
              traceId = "4bf92f3577b34da6a3ce929d0e0e4736"
              spanId = "00f067aa0ba902b7"
              name = "verify-otlp-http-port"
              kind = 1
              startTimeUnixNano = "$start"
              endTimeUnixNano = "$end"
            }
          )
        }
      )
    }
  )
}

$body = $payload | ConvertTo-Json -Depth 20
Invoke-RestMethod `
  -Uri "http://127.0.0.1:4318/v1/traces" `
  -Method Post `
  -ContentType "application/json" `
  -Body $body
```

Sau khi request được chấp nhận, mở Jaeger UI, chọn service `local-port-smoke-test` và tìm trace trong khoảng thời gian hiện tại. Nếu receiver trả thành công nhưng trace chưa xuất hiện, kiểm tra pipeline/exporter, storage và khoảng thời gian tìm kiếm. Một HTTP response thành công ở receiver không phải bằng chứng duy nhất rằng span đã được lưu bền vững.

## Ứng dụng chạy trong container cần dùng hostname nào?

`localhost` luôn chỉ máy hoặc network namespace hiện tại. Nếu ứng dụng chạy trực tiếp trên Windows host, `127.0.0.1` là địa chỉ thích hợp khi Docker publish cổng ra loopback. Nếu ứng dụng chạy trong một container khác cùng Docker network, `localhost` trỏ về chính container ứng dụng, không phải Jaeger.

Trong Docker Compose, hai service cùng network thường gọi nhau bằng service name. Ví dụ, nếu service Jaeger tên `jaeger`, ứng dụng có thể dùng:

```text
OTLP/HTTP: http://jaeger:4318/v1/traces
OTLP/gRPC: jaeger:4317
```

Khi đó, giao tiếp container-to-container dùng cổng container; host port mapping chỉ cần nếu muốn truy cập từ bên ngoài Docker network. Nếu ứng dụng chạy trong Kubernetes, dùng DNS của Service trong cluster và xác nhận Service targetPort trỏ đúng cổng receiver.

## Bảo vệ cổng UI và quản trị

Các cổng ingest nhận dữ liệu từ ứng dụng; cổng query cho phép đọc trace; cổng metrics, expvar và health cung cấp thông tin vận hành. Mỗi nhóm có mức độ truy cập khác nhau. Trace có thể chứa URL, operation, metadata nghiệp vụ và thuộc tính nhạy cảm, vì vậy Query API/UI cần được bảo vệ như dữ liệu vận hành nội bộ.

Khi chạy local:

- Publish cổng cần thiết trên `127.0.0.1` thay vì `0.0.0.0` nếu chỉ truy cập từ máy phát triển.
- Không publish cổng metrics, expvar hoặc health ra mạng công cộng.
- Không chia sẻ Jaeger UI công khai khi chưa có authentication và network control.
- Không đưa credential hoặc payload nhạy cảm vào attributes của span.
- Chỉ mở remote sampling khi SDK cần truy cập chính sách sampling tập trung.

Khi triển khai môi trường dùng chung hoặc production, cần cấu hình TLS/mTLS, authentication/authorization và network policy phù hợp cho ingest, query và management. Việc đổi cổng không thay thế xác thực hoặc kiểm soát truy cập.

## Chẩn đoán các lỗi cổng thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| `Connection refused` tới `4317`/`4318` | Container dừng, receiver chưa bật, bind sai địa chỉ hoặc chưa publish cổng | Kiểm tra `docker ps`, log, receiver config và `docker port`. |
| TCP kết nối được nhưng export thất bại | Sai giao thức, endpoint, TLS hoặc payload | Xác nhận gRPC dùng `4317`, HTTP dùng `4318/v1/traces`, kiểm tra SDK exporter log. |
| HTTP `404` ở cổng `4318` | Gửi sai path hoặc receiver không phục vụ path mong đợi | Dùng `/v1/traces` cho OTLP/HTTP traces. |
| HTTP `415` hoặc lỗi decode | Content-Type hoặc định dạng payload không phù hợp | Dùng `application/x-protobuf` cho Protobuf hoặc `application/json` cho OTLP JSON; kiểm tra SDK protocol. |
| UI không mở được ở `16686` | Query extension/service không chạy hoặc host port chưa publish | Kiểm tra port mapping, query config và log. |
| UI mở được nhưng không thấy trace | SDK không gửi, sampling loại, processor filter, exporter lỗi hoặc storage/query khác nhau | Gửi trace kiểm thử, xem metrics `accepted_spans`, `sent_spans` và log component. |
| `8888/metrics` không truy cập được | Port metrics chưa publish hoặc telemetry endpoint đổi cổng | Kiểm tra cấu hình internal telemetry và Docker mapping. |
| `13133/status` không truy cập được | Health check extension chưa bật hoặc port/path khác | Kiểm tra extension, `service.extensions` và endpoint `/status`. |
| Port đã được sử dụng | Một tiến trình khác đang lắng nghe host port | Dùng `Get-NetTCPConnection -LocalPort <port>` hoặc chọn host port khác trong `-p host:container`. |
| Ứng dụng trong container không gửi được đến `localhost` | `localhost` trỏ vào container ứng dụng | Dùng hostname/service name của Jaeger trên Docker network. |

Khi port bị chiếm, có thể đổi host port mà không thay đổi cổng bên trong container. Ví dụ publish `14318:4318` thì ứng dụng chạy trên host gửi đến `http://127.0.0.1:14318/v1/traces`, còn các container cùng network vẫn dùng `jaeger:4318`.

## Checklist xác nhận môi trường local

- [ ] Jaeger container đang chạy và log không báo lỗi khởi động.
- [ ] OTLP receiver đã bật và lắng nghe đúng giao thức.
- [ ] Host port mapping khớp với cổng container.
- [ ] Ứng dụng dùng đúng endpoint, protocol và đường dẫn `/v1/traces` nếu dùng HTTP.
- [ ] Jaeger UI mở được tại cổng query HTTP đã cấu hình, mặc định `16686`.
- [ ] Query API gRPC `16685` chỉ được publish nếu client cần dùng.
- [ ] Health và metrics endpoint đã được bật, publish và kiểm tra nếu cần.
- [ ] Trace kiểm thử xuất hiện trong UI dưới đúng `service.name`.
- [ ] Các cổng quản trị chỉ được truy cập từ mạng tin cậy.
- [ ] Đã hiểu in-memory storage của all-in-one là tạm thời và không dùng làm lưu trữ production.

## Ghi nhớ

Với Jaeger v2, `4317` là cổng OTLP/gRPC và `4318` là cổng OTLP/HTTP; `16686` phục vụ UI và HTTP query, còn `16685` phục vụ Query API gRPC. Các endpoint quản trị/quan sát được tách riêng, thường gồm `8888` cho metrics, `13133/status` cho health check và `27777` cho expvar; `8889` dành cho metrics của ingester. Remote sampling dùng `5778` hoặc `5779` khi được cấu hình.

Luôn kiểm tra giao thức, đường dẫn, port mapping và component đang bật. Một cổng TCP mở chỉ xác nhận listener; hãy gửi trace kiểm thử và tìm lại trong UI để xác nhận toàn bộ đường ingest, storage và query.

## Tài liệu tham khảo

- [Jaeger v2 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): danh sách write API, read API, remote sampling và các cổng mặc định.
- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): chạy all-in-one bằng Docker và truy cập UI.
- [Jaeger v2 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): management ports, metrics, health check và cấu hình triển khai.
- [Jaeger v2 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): metrics receiver/exporter và giám sát dữ liệu ingest.
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu hình receiver, endpoint và environment variables.
- [OpenTelemetry – OTLP Exporter Configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): giao thức và cấu hình endpoint exporter.
