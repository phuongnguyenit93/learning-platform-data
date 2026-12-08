# Chạy Jaeger all-in-one với kho dữ liệu trong bộ nhớ

Jaeger v2 có thể chạy cục bộ dưới dạng all-in-one để người học thử nghiệm luồng distributed tracing mà chưa cần triển khai database hoặc một cụm dịch vụ riêng. Ở chế độ này, một tiến trình Jaeger đảm nhiệm cả tiếp nhận trace và truy vấn; dữ liệu được lưu trong memory backend. Bạn chỉ cần khởi chạy binary hoặc container, mở giao diện Jaeger, rồi gửi span qua OpenTelemetry Protocol (OTLP).

Bài học hướng dẫn khởi chạy Jaeger v2 trên máy cá nhân, kiểm tra các cổng dịch vụ, gửi một trace thử nghiệm bằng OTLP/HTTP, tìm trace trong giao diện, tùy chỉnh giới hạn số trace trong bộ nhớ và xử lý các lỗi thường gặp. Ví dụ container sử dụng Jaeger 2.23.0; khi chọn phiên bản khác, hãy thay tag image và đối chiếu tài liệu tương ứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích chế độ all-in-one kết hợp collector và query trong một tiến trình.
- Khởi chạy Jaeger v2 bằng Docker hoặc binary trên máy cá nhân.
- Nhận biết các cổng UI, OTLP/gRPC, OTLP/HTTP và receiver tương thích.
- Cấu hình ứng dụng gửi trace đến Jaeger local.
- Gửi một span mẫu bằng OTLP/HTTP JSON và tìm kết quả trong UI.
- Giới hạn dung lượng trace lưu trong memory bằng cấu hình YAML.
- Kiểm tra log, trạng thái container và xử lý lỗi cổng, endpoint hoặc dữ liệu không xuất hiện.
- Hiểu vì sao memory backend phù hợp cho phát triển, demo và kiểm thử nhưng không phù hợp để giữ trace lâu dài.

## 1. All-in-one và memory storage là gì?

Jaeger v2 có thể được chạy theo nhiều vai trò. Collector nhận trace từ ứng dụng và ghi vào storage; Query cung cấp API và giao diện để tìm kiếm, trực quan hóa trace. Chế độ all-in-one gộp hai vai trò này trong cùng một tiến trình:

```mermaid
flowchart LR
    A["Ứng dụng<br/>OpenTelemetry SDK"] -->|OTLP| B["Jaeger all-in-one"]
    subgraph J["Một tiến trình Jaeger v2"]
      B --> C["Collector pipeline"]
      C --> D["Memory storage"]
      D --> E["Query API"]
      E --> F["Jaeger UI"]
    end
```

Ở cấu hình mặc định, Jaeger all-in-one dùng memory storage. Trace được giữ trong bộ nhớ của tiến trình; Query đọc cùng backend mà collector ghi. Không cần cài đặt OpenSearch, Elasticsearch hay Cassandra để bắt đầu thực hành.

Memory storage có một số đặc điểm quan trọng:

- Dữ liệu chỉ tồn tại trong RAM của tiến trình Jaeger.
- Khi tiến trình dừng hoặc khởi động lại, trace trong bộ nhớ bị mất.
- Bộ nhớ tiêu thụ tăng theo số lượng và kích thước trace đang lưu.
- Có thể đặt `max_traces` để giới hạn số trace giữ trong memory khi dùng cấu hình tùy chỉnh.
- Đây là lựa chọn đơn giản cho phát triển, demo và kiểm thử; không phải backend lưu trữ production cần độ bền dữ liệu.

All-in-one giúp giảm số thành phần phải vận hành khi học cách instrument ứng dụng, gửi OTLP và đọc trace. Khi cần mở rộng collector và query độc lập, chia sẻ storage bền vững hoặc xử lý lưu lượng lớn, hãy chuyển sang kiến trúc triển khai phù hợp hơn.

## 2. Chuẩn bị môi trường

Có hai cách chạy cục bộ phổ biến:

1. **Docker hoặc Docker Desktop:** phù hợp khi muốn khởi chạy nhanh, không cài Jaeger trực tiếp lên hệ điều hành.
2. **Binary Jaeger:** phù hợp khi muốn chạy executable trực tiếp trên Windows, Linux hoặc macOS.

Với Docker Desktop trên Windows, hãy kiểm tra Docker Engine đã chạy và terminal nhận diện được lệnh:

```powershell
docker version
docker info
```

Nếu các lệnh trả về thông tin client và server, môi trường Docker đã sẵn sàng. Nếu Docker CLI không kết nối được server, hãy mở Docker Desktop và chờ engine khởi động hoàn tất.

Nếu dùng binary, tải gói Jaeger v2 phù hợp hệ điều hành từ trang Download chính thức, giải nén và chạy file thực thi. Tài liệu Jaeger có cung cấp binary cho Windows, Linux và macOS. Trên Windows, nếu file được giải nén vào thư mục hiện tại, có thể khởi chạy bằng:

```powershell
.\jaeger.exe
```

Không cần file cấu hình riêng để chạy all-in-one mặc định. Binary dùng cấu hình all-in-one được đóng gói sẵn và mở các endpoint mặc định. Giữ terminal đang chạy để theo dõi log; nhấn Ctrl+C khi muốn dừng tiến trình.

## 3. Khởi chạy Jaeger v2 bằng Docker

Lệnh dưới đây sử dụng image Jaeger v2.23.0 và ánh xạ các cổng phục vụ UI, OTLP, remote sampling và receiver Zipkin:

```powershell
docker run -d --rm --name jaeger -p 16686:16686 -p 4317:4317 -p 4318:4318 -p 5778:5778 -p 9411:9411 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Giải thích các tham số:

| Tham số | Ý nghĩa |
|---|---|
| `-d` | Chạy container ở chế độ nền |
| `--rm` | Tự xóa container khi container dừng |
| `--name jaeger` | Đặt tên container để dễ xem log và dừng |
| `-p 16686:16686` | Mở Jaeger UI và HTTP Query API trên máy host |
| `-p 4317:4317` | Mở OTLP/gRPC để ứng dụng gửi trace |
| `-p 4318:4318` | Mở OTLP/HTTP để ứng dụng gửi trace |
| `-p 5778:5778` | Mở endpoint remote sampling nếu ứng dụng cần |
| `-p 9411:9411` | Mở receiver tương thích Zipkin nếu cần |

Nếu chỉ thử nghiệm với OTLP và giao diện, ba cổng 16686, 4317 và 4318 thường là đủ. Hai cổng 5778 và 9411 có thể bỏ khi không dùng remote sampling hoặc Zipkin.

Lệnh khởi chạy nhanh trong tài liệu Jaeger cũng sử dụng các cổng trên. Image được ghim vào tag cụ thể để lần chạy sau không âm thầm đổi phiên bản. Không cần mount volume cho memory backend vì trace không được ghi vào đĩa.

### Kiểm tra container

Xác nhận container đang chạy:

```powershell
docker ps --filter "name=jaeger"
```

Xem log gần nhất:

```powershell
docker logs --tail 50 jaeger
```

Theo dõi log liên tục:

```powershell
docker logs -f jaeger
```

Kiểm tra ánh xạ cổng:

```powershell
docker port jaeger
```

Khi container chạy bình thường, mở trình duyệt tại:

```text
http://localhost:16686
```

Bạn sẽ thấy giao diện Jaeger. Nếu trang không mở, kiểm tra container, log và cổng host trước khi gửi trace.

## 4. Hiểu các endpoint của Jaeger local

Các endpoint quan trọng trong bài thực hành:

| Endpoint | Vai trò |
|---|---|
| `http://localhost:16686` | Jaeger UI và HTTP Query API |
| `localhost:4317` | OTLP/gRPC receiver |
| `http://localhost:4318/v1/traces` | OTLP/HTTP receiver cho trace |
| `localhost:16685` | QueryService gRPC, nếu cần tích hợp client truy vấn |
| `localhost:5778` | Remote sampling API khi được bật và ánh xạ |
| `localhost:9411` | Zipkin-compatible receiver khi được bật và ánh xạ |

Cần phân biệt địa chỉ mà ứng dụng sử dụng theo vị trí chạy của ứng dụng:

- Ứng dụng chạy trực tiếp trên máy host: dùng `localhost:4317` hoặc `localhost:4318`.
- Ứng dụng chạy trong container khác: `localhost` trỏ về chính container ứng dụng. Hãy đặt hai container trên cùng Docker network và dùng tên service/container làm hostname, ví dụ `jaeger:4317`.
- Ứng dụng chạy trên máy khác: dùng địa chỉ IP hoặc hostname của máy chạy Jaeger, đồng thời kiểm tra firewall và phạm vi cổng được phép truy cập.

Việc publish một cổng bằng Docker không tự động bảo đảm receiver đang hoạt động. Cổng phải được mở trong cấu hình Jaeger, container phải lắng nghe và ứng dụng phải gửi đúng giao thức.

## 5. Cấu hình ứng dụng gửi trace đến Jaeger

Ứng dụng cần được instrument bằng OpenTelemetry API/SDK hoặc thư viện tương thích. Jaeger là backend nhận và hiển thị trace; nó không tự sinh span thay cho ứng dụng.

Nếu ứng dụng đã dùng OpenTelemetry SDK và hỗ trợ cấu hình qua biến môi trường, có thể đặt:

```powershell
$env:OTEL_SERVICE_NAME = "local-checkout"
$env:OTEL_EXPORTER_OTLP_TRACES_ENDPOINT = "http://localhost:4318/v1/traces"
$env:OTEL_EXPORTER_OTLP_TRACES_PROTOCOL = "http/protobuf"
```

Sau đó khởi chạy ứng dụng từ cùng cửa sổ PowerShell để tiến trình con nhận các biến môi trường. Với OTLP/gRPC, cấu hình endpoint theo cách SDK yêu cầu, thường là `localhost:4317`, và đặt protocol là `grpc`.

Lưu ý khi cấu hình endpoint:

- Biến `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` là endpoint riêng cho traces. Với OTLP/HTTP, giá trị được sử dụng nguyên trạng, vì vậy cần có đường dẫn `/v1/traces`.
- Biến `OTEL_EXPORTER_OTLP_ENDPOINT` là endpoint gốc dùng chung; SDK thường tự nối đường dẫn signal như `v1/traces`.
- `http/protobuf` là payload Protobuf nhị phân qua HTTP. `http/json` là payload JSON theo quy tắc ánh xạ Protobuf JSON của OTLP.
- Không trộn cấu hình OTLP/HTTP với cổng gRPC hoặc ngược lại.
- Tên dịch vụ nên ổn định, ví dụ `local-checkout`; không nên dùng pod ID hoặc process ID làm danh tính service.

Jaeger v2 được cấu hình backend bằng YAML hoặc các cờ override như `--set`; nó không đọc các biến môi trường cấu hình backend theo cách Jaeger v1 từng sử dụng. Các biến `OTEL_*` ở trên là cấu hình exporter SDK ứng dụng, không phải cách thay thế file cấu hình Jaeger.

## 6. Gửi một trace thử nghiệm bằng OTLP/HTTP JSON

Nếu chưa có ứng dụng đã instrument, có thể gửi trực tiếp một span mẫu để xác nhận đường nhận OTLP. Ví dụ sau dành cho PowerShell trên Windows. Payload dùng OTLP JSON: Trace ID và Span ID được biểu diễn bằng chuỗi hex; enum dùng số nguyên; timestamp nanosecond dùng chuỗi số thập phân.

Tạo payload với timestamp hiện tại:

```powershell
$nowNs = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() * 1000000L

$payload = @{
    resourceSpans = @(
        @{
            resource = @{
                attributes = @(
                    @{
                        key = "service.name"
                        value = @{ stringValue = "local-jaeger-demo" }
                    }
                )
            }
            scopeSpans = @(
                @{
                    scope = @{ name = "manual-otlp-test" }
                    spans = @(
                        @{
                            traceId = "5B8EFFF798038103D269B633813FC60C"
                            spanId = "EEE19B7EC3C1B174"
                            name = "GET /hello"
                            kind = 2
                            startTimeUnixNano = "$nowNs"
                            endTimeUnixNano = "$($nowNs + 100000000)"
                            attributes = @(
                                @{
                                    key = "http.request.method"
                                    value = @{ stringValue = "GET" }
                                },
                                @{
                                    key = "http.route"
                                    value = @{ stringValue = "/hello" }
                                }
                            )
                            status = @{ code = 1 }
                        }
                    )
                }
            )
        }
    )
}

$json = $payload | ConvertTo-Json -Depth 12
$file = Join-Path (Get-Location).Path "trace.json"
[System.IO.File]::WriteAllText($file, $json, [System.Text.UTF8Encoding]::new($false))
```

Gửi file đến OTLP/HTTP receiver:

```powershell
curl.exe -i -X POST "http://localhost:4318/v1/traces" -H "Content-Type: application/json" --data-binary "@trace.json"
```

Kết quả thành công thường trả HTTP 200. Nếu nhận mã 4xx hoặc 5xx, đọc response body và log Jaeger để tìm lỗi giải mã payload, endpoint hoặc pipeline. Nếu dùng binary Protobuf thay vì JSON, header và nội dung request phải khớp với định dạng Protobuf nhị phân.

Trong ví dụ:

- `service.name=local-jaeger-demo` là tên dịch vụ sẽ xuất hiện trong bộ lọc Service.
- `traceId` có 32 ký tự hex và `spanId` có 16 ký tự hex.
- `kind=2` biểu thị span loại SERVER theo enum OTLP.
- `startTimeUnixNano` và `endTimeUnixNano` mô tả khoảng thời gian 100 ms.
- `status.code=1` biểu thị trạng thái OK.
- Thuộc tính `http.request.method` và `http.route` minh họa cách mô tả thao tác.

Đây là một span độc lập, không có parent span. Để mô phỏng một trace có nhiều bước, gửi thêm span dùng cùng Trace ID, mỗi span có Span ID riêng và thiết lập `parentSpanId` của span con bằng Span ID của span cha. Trong ứng dụng thực, SDK sẽ tự quản lý vòng đời span và quan hệ cha-con.

## 7. Tìm trace trong Jaeger UI

Sau khi gửi payload thành công:

1. Mở `http://localhost:16686`.
2. Chọn service `local-jaeger-demo` trong bộ lọc Service.
3. Chọn operation `GET /hello` nếu danh sách operation đã được cập nhật.
4. Giữ khoảng thời gian tìm kiếm bao gồm thời điểm vừa gửi trace; ví dụ Last Hour.
5. Nhấn Find Traces.
6. Mở trace kết quả để xem timeline và span details.

Một trace có một span vẫn hợp lệ. Trong giao diện, bạn có thể kiểm tra Trace ID, Span ID, tên operation, thời lượng, resource attributes, span attributes và status.

Khi ứng dụng gửi nhiều span, timeline thể hiện quan hệ cha-con và thời lượng tương đối. Span có thời lượng lớn có thể gợi ý thao tác chậm; thuộc tính và event cung cấp thêm ngữ cảnh để xác định nguyên nhân. Hãy đối chiếu với log và metric của ứng dụng nếu cần phân tích sâu.

### Kiểm tra bằng Trace ID

Trace ID trong payload thử nghiệm là:

```text
5B8EFFF798038103D269B633813FC60C
```

Có thể dùng Trace ID để đối chiếu với kết quả truy vấn và log ở phía ứng dụng. Nếu UI không có kết quả, kiểm tra service name, operation, time range và response của lệnh curl trước khi kết luận dữ liệu bị mất.

## 8. Tùy chỉnh giới hạn memory storage

Cấu hình all-in-one mặc định giúp bắt đầu nhanh mà không cần YAML. Khi muốn giới hạn số trace giữ trong bộ nhớ hoặc thay đổi một phần cấu hình, tạo file cấu hình tùy chỉnh.

Ví dụ cấu hình tối giản:

```yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_query:
    storage:
      traces: local_memory
    http:
      endpoint: 0.0.0.0:16686

  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory
```

Lưu nội dung vào file `jaeger-local.yaml`. Trường `max_traces` đặt giới hạn số trace trong memory backend. Tên `local_memory` phải được tham chiếu thống nhất ở storage extension, storage exporter và Query extension.

Chạy container với file cấu hình được mount vào container. Trong PowerShell, từ thư mục chứa file YAML:

```powershell
$configPath = (Resolve-Path .\jaeger-local.yaml).Path
docker run --rm --name jaeger -p 16686:16686 -p 4317:4317 -p 4318:4318 --mount "type=bind,source=$configPath,target=/jaeger/config.yaml,readonly" cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 --config /jaeger/config.yaml
```

Khi truyền `--config`, Jaeger dùng cấu hình trong file được mount. Đường dẫn phía sau `--config` là đường dẫn bên trong container, không phải đường dẫn trên máy host. Nếu dùng binary trực tiếp, có thể chạy:

```powershell
.\jaeger.exe --config .\jaeger-local.yaml
```

Không cần tự khai báo YAML nếu mục tiêu chỉ là khởi động all-in-one mặc định. Chỉ thêm cấu hình khi cần thay đổi rõ ràng như giới hạn memory, endpoint, sampling hoặc thành phần pipeline.

## 9. Dừng và khởi động lại

Với lệnh Docker đã chạy ở chế độ nền và có `--rm`, dừng container bằng:

```powershell
docker stop jaeger
```

Docker sẽ xóa container sau khi dừng. Khi chạy lại lệnh `docker run`, Jaeger tạo một tiến trình mới với memory storage trống.

Nếu chạy container ở foreground, nhấn Ctrl+C trong terminal đó. Nếu chạy binary trực tiếp, nhấn Ctrl+C để dừng tiến trình.

Đây là hành vi dự kiến của memory backend. Không có volume nào giúp khôi phục trace đã nằm trong RAM của tiến trình. Mount một thư mục host vào container cũng không biến memory storage thành persistent storage. Nếu cần giữ trace qua lần khởi động lại, hãy cấu hình backend lưu trữ bền vững phù hợp.

## 10. Chẩn đoán sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Docker không chạy container | Docker Engine chưa sẵn sàng hoặc image chưa tải được | Kiểm tra `docker version`, `docker info` và lỗi trả về từ `docker run` |
| Không mở được UI | Container dừng, cổng 16686 bị chiếm hoặc chưa publish cổng | Kiểm tra `docker ps`, `docker logs jaeger`, `docker port jaeger` và ánh xạ cổng |
| Docker báo port already allocated | Một tiến trình khác đang dùng cổng host | Dừng tiến trình chiếm cổng hoặc đổi cổng host, ví dụ `-p 16687:16686`, rồi truy cập cổng mới |
| Ứng dụng không kết nối OTLP | Sai host, port, protocol hoặc container không cùng network | Kiểm tra endpoint SDK; dùng `localhost` chỉ khi ứng dụng chạy trên host |
| HTTP trả 404 | Sai đường dẫn OTLP/HTTP | Dùng `/v1/traces` cho trace |
| HTTP trả 400 | JSON không đúng schema OTLP hoặc trường bắt buộc không hợp lệ | Kiểm tra traceId/spanId, timestamp, kiểu enum, cấu trúc resourceSpans/scopeSpans/spans và Content-Type |
| Không thấy trace trong UI | Sai service, time range, request chưa được gửi hoặc receiver không nhận | Kiểm tra response curl, chọn đúng service, mở rộng time range và xem log container |
| Trace biến mất sau restart | Memory storage bị khởi tạo lại | Đây là hành vi dự kiến; dùng storage bền vững nếu cần giữ dữ liệu |
| Container khởi động rồi thoát | Cấu hình sai, cổng bind lỗi hoặc lỗi khởi tạo | Xem `docker logs jaeger`; nếu dùng YAML, kiểm tra tên component và cấu trúc pipeline |
| Máy tiêu thụ nhiều RAM | Tạo quá nhiều trace hoặc span có payload lớn | Giảm tải thử nghiệm, giới hạn `max_traces` trong cấu hình hoặc dừng tiến trình khi không dùng |

### Cổng host đã được sử dụng

Nếu cổng 16686 đang được một tiến trình khác sử dụng, có thể đổi cổng host thành 16687 nhưng giữ nguyên cổng bên trong container:

```powershell
docker run -d --rm --name jaeger -p 16687:16686 -p 4317:4317 -p 4318:4318 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Khi đó mở UI tại `http://localhost:16687`. Nếu đổi cổng host của OTLP, cập nhật endpoint trong SDK theo cổng mới. Ví dụ `-p 14318:4318` yêu cầu ứng dụng host gửi đến `localhost:14318`.

### Ứng dụng chạy trong container khác

Trong mạng Docker riêng, `localhost` của ứng dụng là chính container đó. Hãy tạo network dùng chung và đặt tên Jaeger có thể phân giải trong network:

```powershell
docker network create observability-local
docker run -d --rm --name jaeger --network observability-local -p 16686:16686 -p 4317:4317 -p 4318:4318 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Khởi chạy container ứng dụng với cùng network và cấu hình endpoint OTLP là `http://jaeger:4318/v1/traces` hoặc `jaeger:4317` tùy protocol. Khi dùng network riêng, publish cổng host chỉ cần thiết cho những endpoint muốn truy cập từ máy host, chẳng hạn UI.

## 11. Thực hành mở rộng với HotROD

Sau khi xác nhận gửi được span đơn lẻ, có thể chạy ứng dụng mẫu HotROD để quan sát trace đi qua nhiều microservice. HotROD là demo của Jaeger, minh họa instrumentation OpenTelemetry, quan hệ giữa dịch vụ và cách tìm điểm nghẽn trong request.

Tài liệu Getting Started của Jaeger hướng dẫn chạy demo bằng Docker Compose từ repository:

```powershell
git clone https://github.com/jaegertracing/jaeger.git
Set-Location .\jaeger\examples\hotrod
docker compose up
```

Mở ứng dụng demo tại `http://localhost:8080`, tạo một số request và sau đó xem trace trong Jaeger UI tại `http://localhost:16686`. Demo này thường khởi chạy các dịch vụ cần thiết theo compose file của nó; hãy kiểm tra cổng host trước khi chạy nếu Jaeger local khác đang sử dụng các cổng trùng nhau.

Trong trace nhiều dịch vụ, hãy thử:

1. Tìm một trace có nhiều span.
2. Quan sát span gốc và các span con trên timeline.
3. So sánh duration của các thao tác.
4. Xem resource attributes để xác định service tạo span.
5. Kiểm tra lỗi và event ở span có status không thành công.
6. Dùng service graph để hiểu các quan hệ gọi đã quan sát được.

Nếu chạy một Jaeger container riêng trước đó, dừng nó hoặc dùng cấu hình compose phù hợp để tránh xung đột cổng.

## 12. Khi nào cần rời khỏi all-in-one memory?

All-in-one với memory storage có chủ đích giới hạn để học và kiểm thử. Khi yêu cầu vận hành thay đổi, cần đánh giá lại cách triển khai:

| Nhu cầu | Hướng chuyển tiếp |
|---|---|
| Giữ trace qua restart | Chuyển sang backend lưu trữ bền vững được Jaeger hỗ trợ |
| Tăng tải ingest và query độc lập | Tách collector và query thành workload riêng |
| Buffer khi storage chậm | Dùng Kafka giữa collector và ingester khi có nhu cầu vận hành tương ứng |
| Giới hạn dung lượng và thời gian lưu | Cấu hình backend có retention/index lifecycle phù hợp |
| Tăng độ sẵn sàng | Dùng storage phân tán, replica và chiến lược backup/restore |
| Quản lý sampling tập trung | Cấu hình remote sampling và chính sách phù hợp với SDK |

Đổi từ memory sang storage bền vững là thay đổi cấu hình backend và cách vận hành. Trace đã tồn tại trong memory trước khi đổi cấu hình không tự động chuyển sang backend mới; hãy coi việc chuyển đổi là bắt đầu một luồng lưu trữ mới trừ khi đã có quy trình export/import riêng.

## 13. Checklist hoàn thành bài thực hành

- [ ] Docker Engine hoặc binary Jaeger v2 khởi chạy được.
- [ ] Container/process Jaeger all-in-one hoạt động.
- [ ] Jaeger UI mở được tại địa chỉ host đã ánh xạ.
- [ ] OTLP/gRPC hoặc OTLP/HTTP receiver có thể truy cập.
- [ ] Ứng dụng được instrument hoặc đã gửi payload OTLP thử nghiệm.
- [ ] Response gửi trace không báo lỗi.
- [ ] Service và trace xuất hiện trong Jaeger UI.
- [ ] Có thể mở trace và xem thông tin span.
- [ ] Đã kiểm tra log và biết cách dừng tiến trình.
- [ ] Đã xác nhận trace trong memory sẽ mất khi tiến trình dừng.
- [ ] Nếu dùng cấu hình tùy chỉnh, exporter và query tham chiếu cùng memory backend.
- [ ] Không dùng memory backend cho dữ liệu production cần lưu bền vững.

## Kết luận

Jaeger all-in-one là cách nhanh để chạy thử backend tracing trên máy cá nhân. Một tiến trình kết hợp collector và query, nhận span qua OTLP và lưu trace trong memory để giao diện có thể tìm kiếm ngay. Sau khi khởi chạy, gửi một span mẫu bằng OTLP/HTTP hoặc instrument ứng dụng thật, rồi kiểm tra service, trace và span trong UI. Cần ghi nhớ vòng đời của dữ liệu: memory storage chỉ tồn tại cùng tiến trình và bị xóa khi Jaeger dừng, vì vậy cấu hình này phù hợp cho học tập, demo và kiểm thử cục bộ.

## Tài liệu tham khảo

- [Jaeger v2.23 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger v2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2.23 — Memory Storage](https://www.jaegertracing.io/docs/2.23/storage/memory/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23 — Download](https://www.jaegertracing.io/download/)
- [OpenTelemetry — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
