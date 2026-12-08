# Dùng debug exporter để xác định dữ liệu thực tế đi qua pipeline

Khi trace không xuất hiện trong Jaeger hoặc thiếu span, chỉ xem cấu hình YAML thường chưa đủ để biết dữ liệu đã đến đâu. `debug` exporter của OpenTelemetry Collector giúp quan sát telemetry mà một pipeline chuyển đến exporter bằng cách ghi thông tin span vào log của tiến trình. Trong Jaeger v2, có thể thêm debug exporter cạnh Jaeger storage exporter để vừa ghi trace vào backend vừa kiểm tra dữ liệu đang được chuyển tiếp.

Debug exporter đặc biệt hữu ích khi xác minh `service.name`, tên span, trace ID, span ID, parent span ID, attributes, events và resource attributes. Nó giúp phân biệt lỗi instrumentation, lỗi receiver, dữ liệu bị processor lọc và lỗi lưu trữ. Tuy nhiên, debug exporter chỉ hiển thị dữ liệu tại vị trí nó được nối vào pipeline; nó không tự truy vấn backend, không thay thế Jaeger Query và không chứng minh dữ liệu đã được lưu bền vững.

## 1. Debug exporter quan sát điều gì?

Trong mô hình OpenTelemetry Collector, exporter nhận telemetry sau các processor của pipeline. Vì vậy, khi thêm `debug` vào danh sách exporter của pipeline traces, nó quan sát những span đã đi qua chuỗi processor trước đó.

```text
Ứng dụng / OpenTelemetry SDK
             |
             | OTLP
             v
        Jaeger receiver
             |
             v
         Processors
   memory_limiter -> filter -> batch
             |
             +--------------------+
             |                    |
             v                    v
       debug exporter       Jaeger storage exporter
             |                    |
             v                    v
        Process log          Trace storage
                                  |
                                  v
                            Jaeger Query / UI
```

Debug exporter cho biết dữ liệu được chuyển đến exporter tại thời điểm quan sát. Nếu filter đã loại một span trước đó, debug exporter ở cuối pipeline chính sẽ không nhìn thấy span đó. Nếu SDK đã head-sample và không gửi trace, receiver cũng không thể hiển thị trace bị loại. Do đó, cần hiểu vị trí quan sát trước khi kết luận một span chưa từng được tạo.

## 2. Thêm debug exporter vào pipeline traces

Khai báo exporter `debug` ở cấp cao nhất và tham chiếu nó trong pipeline traces. Ví dụ:

```yaml
exporters:
  debug:
    verbosity: detailed
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug, jaeger_storage_exporter]
```

Ví dụ giả định receiver `otlp`, processor `memory_limiter` và `batch`, storage backend `primary` cùng các extension Jaeger cần thiết đã được khai báo ở phần cấu hình tương ứng. `jaeger_storage_exporter` phải trỏ đến backend mà Jaeger Query đang đọc. Component `debug` cũng phải có trong distribution Jaeger v2 đang chạy; tập component có thể khác nhau giữa các image hoặc bản build tùy biến.

`verbosity: detailed` yêu cầu exporter ghi nhiều thông tin span hơn, hữu ích khi kiểm tra trace ID, parent ID, resource và attributes. Khi chỉ cần xác nhận dữ liệu có đến exporter, có thể chọn mức chi tiết thấp hơn mà phiên bản debug exporter hỗ trợ. Các mức verbosity và tùy chọn cụ thể cần đối chiếu tài liệu của Collector được đóng gói trong Jaeger v2.

Khi được nối cùng Jaeger storage exporter, debug exporter tạo thêm một nhánh quan sát ở cuối pipeline. Dữ liệu vẫn được gửi đến storage exporter theo cấu hình. Debug exporter không phải storage thứ hai và không tạo khả năng tìm kiếm qua Jaeger UI.

## 3. Đọc output trong log của tiến trình

Debug exporter ghi biểu diễn telemetry qua hệ thống logging nội bộ của Collector. Vì vậy, hãy đọc log của đúng tiến trình hoặc container Jaeger:

```bash
# Jaeger chạy trong Docker
docker logs <jaeger-container>

# Jaeger chạy trong Kubernetes
kubectl logs -n <namespace> <jaeger-pod>
```

Thay `<jaeger-container>`, `<namespace>` và `<jaeger-pod>` bằng tên tài nguyên trong môi trường. Nếu Pod có nhiều container, chỉ rõ container Jaeger bằng tùy chọn `-c` của `kubectl logs`.

Định dạng log thực tế phụ thuộc logger và cấu hình Jaeger. Tìm các bản ghi do debug exporter phát ra và kiểm tra các trường quan trọng:

| Trường cần quan sát | Câu hỏi cần trả lời |
|---|---|
| Resource attributes | `service.name`, namespace và môi trường có đúng không? |
| Trace ID | Span có thuộc trace mà ứng dụng dự kiến gửi không? |
| Span ID và parent span ID | Quan hệ cha–con có được giữ đúng không? |
| Span name | Tên operation có ổn định và mô tả đúng thao tác không? |
| Span kind | Span là server, client, internal, producer hay consumer? |
| Start time và duration | Thời gian có phù hợp với request được tái hiện không? |
| Status | Span có được đánh dấu lỗi không? |
| Attributes và events | Các thuộc tính cần thiết có hiện diện, đúng tên và đúng giá trị không? |

Nếu debug output có span nhưng Jaeger UI không tìm thấy trace, dữ liệu đã đến nhánh debug exporter. Khi đó, tập trung kiểm tra nhánh storage exporter, backend và cấu hình Query. Nếu không có output, cần kiểm tra receiver, pipeline, processor, mức log và việc debug exporter có được kích hoạt hay không.

## 4. Phân biệt dữ liệu trước và sau processor

Một debug exporter đặt ở cuối pipeline chính chỉ thấy dữ liệu còn lại sau toàn bộ processor. Đây là điểm quan trọng khi pipeline có filter, sampling hoặc processor biến đổi attributes.

Ví dụ pipeline chính loại span theo điều kiện:

```yaml
processors:
  filter/drop_health_checks:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  debug:
    verbosity: detailed
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [filter/drop_health_checks, batch]
      exporters: [debug, jaeger_storage_exporter]
```

Trong cấu hình này, span có `http.route` bằng `/health` bị filter loại bỏ trước khi đến cả hai exporter. Việc không thấy span health check trong debug output là kết quả phù hợp với thứ tự pipeline, không chứng minh receiver chưa nhận span.

### Tạo nhánh debug để quan sát dữ liệu đầu vào

Khi cần biết receiver có nhận span trước filter hay không, có thể tạo một pipeline chẩn đoán tạm thời dùng cùng receiver nhưng chỉ chạy các processor tối thiểu rồi gửi đến debug exporter. Collector hỗ trợ một receiver được tham chiếu trong nhiều pipeline; dữ liệu nhận được sẽ được chuyển vào các nhánh tương ứng.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  filter/drop_health_checks:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  debug:
    verbosity: detailed
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [filter/drop_health_checks, batch]
      exporters: [jaeger_storage_exporter]
    traces/inspect:
      receivers: [otlp]
      exporters: [debug]
```

Pipeline `traces/inspect` quan sát dữ liệu từ cùng receiver trước filter của pipeline chính. Vì nhánh này chỉ có debug exporter nên nó không ghi bản sao trace vào Jaeger storage. Đây là cấu hình chẩn đoán có thể làm tăng CPU, bộ nhớ và log; chỉ bật trong thời gian ngắn, giới hạn lưu lượng thử nghiệm và xóa nhánh sau khi hoàn tất.

Nhánh debug này vẫn chỉ nhìn thấy span mà ứng dụng đã gửi đến receiver. Span bị head sampling ở SDK hoặc bị mất trước khi đến Jaeger sẽ không xuất hiện. Nếu dùng tail sampling trong pipeline chính, nhánh debug trước tail sampling có thể hiển thị span mà pipeline chính cuối cùng loại bỏ.

## 5. Dùng debug exporter để kiểm tra từng loại lỗi

### Sai service name hoặc resource attributes

Nếu Jaeger UI hiển thị `unknown_service` hoặc service name không như dự kiến, debug output giúp xác nhận `service.name` thực tế mà receiver nhận được. Kiểm tra resource attributes từ SDK/agent và các processor `resource` có thể thay đổi chúng. Tên service nên ổn định, không chứa pod UID, request ID hoặc dữ liệu thay đổi theo từng request.

### Sai tên operation hoặc attributes

Nếu Search không lọc được theo tag dự kiến, xem span name và attributes trong debug output. Instrumentation có thể gửi tên attribute khác semantic convention mà nhóm đang dùng, hoặc processor đã đổi/xóa trường. So sánh tên, kiểu dữ liệu và giá trị thực tế trước khi sửa truy vấn Jaeger.

### Quan hệ trace bị đứt

Kiểm tra `trace_id`, `span_id` và `parent_span_id` ở các span liên quan. Nếu service downstream tạo trace ID mới, vấn đề có thể nằm ở trace context propagation hoặc instrumentation của HTTP client/server. Debug exporter ở Jaeger chỉ cho thấy span đã đến receiver; muốn xác định header bị mất ở đâu, cần kiểm tra thêm phía ứng dụng hoặc gateway.

### Processor loại hoặc biến đổi span

So sánh nhánh debug trước processor với nhánh debug sau processor. Nếu span có ở đầu vào nhưng mất ở đầu ra, kiểm tra filter, sampling, transform, redaction và thứ tự processor. Nếu span còn nhưng attributes thay đổi, xác định processor nào có quyền sửa các trường đó.

### Storage exporter hoặc Query gặp lỗi

Nếu debug exporter ghi thấy span nhưng UI không có trace, dữ liệu đã đi đến vị trí debug exporter. Kiểm tra log và metric exporter, cấu hình storage backend, tenant/index, quyền truy cập, retention và backend mà Query sử dụng. Debug exporter không chứng minh storage exporter đã ghi thành công.

## 6. Debug output và Jaeger UI có vai trò khác nhau

| Công cụ | Cung cấp bằng chứng gì? | Không chứng minh điều gì? |
|---|---|---|
| Debug exporter | Dữ liệu telemetry được chuyển đến vị trí exporter trong pipeline | Không chứng minh trace đã được lưu bền vững hoặc Query có thể tìm thấy |
| Jaeger UI Search | Trace đã được backend cung cấp cho Query trong điều kiện tìm kiếm hiện tại | Không chứng minh mọi span đã được tạo hoặc không bị sampling trước khi gửi |
| Collector receiver/exporter metrics | Số span được chấp nhận, từ chối, gửi hoặc thất bại theo metric được expose | Không thay thế việc xem payload cụ thể hoặc xác nhận ngữ nghĩa lưu bền của backend |
| Log của ứng dụng | Lỗi instrumentation, exporter và trace context ở phía ứng dụng | Không chứng minh Jaeger đã tiếp nhận hoặc lưu dữ liệu |

Kết hợp các nguồn trên giúp khoanh vùng lỗi. Ví dụ, ứng dụng log export thành công, debug exporter hiển thị span, nhưng Jaeger UI không tìm thấy trace: hãy chuyển trọng tâm sang storage exporter, backend và Query. Nếu debug exporter không hiển thị span nhưng receiver accepted tăng, kiểm tra vị trí debug exporter và processor nằm trước nó.

## 7. Giới hạn log, hiệu năng và bảo vệ dữ liệu

`verbosity: detailed` có thể ghi nhiều thông tin, bao gồm attributes, events và resource metadata. Khi lưu lượng lớn, output có thể tăng rất nhanh, làm log backend tốn dung lượng, gây nhiễu khi điều tra và tăng chi phí CPU/IO. Debug exporter phù hợp với kiểm tra có mục tiêu trong môi trường phát triển hoặc staging, và nên được bật ngắn hạn trong production khi có quy trình kiểm soát rõ ràng.

Trước khi bật debug exporter:

- Giới hạn thời gian bật và lưu lượng thử nghiệm.
- Ưu tiên mức verbosity thấp nhất đủ trả lời câu hỏi; chỉ dùng `detailed` khi cần xem toàn bộ attributes và events.
- Kiểm tra chính sách log retention, quyền truy cập và khả năng tìm kiếm của hệ thống thu log.
- Tránh gửi token, password, session ID, email, dữ liệu thanh toán hoặc nội dung request nhạy cảm vào span.
- Dùng processor redaction trước debug exporter nếu cần loại dữ liệu nhạy cảm khỏi log.
- Không xem việc bật debug exporter là lý do để ghi toàn bộ headers hoặc SQL bind parameters.

Debug output có thể chứa dữ liệu nhạy cảm mà Jaeger UI không hiển thị ở chế độ danh sách. Cần áp dụng chính sách bảo vệ tương đương với trace storage, thậm chí chặt hơn nếu log được chuyển đến hệ thống có phạm vi truy cập rộng.

## 8. Bật và tắt debug exporter có kiểm soát

Một quy trình thực tế:

1. Xác định câu hỏi cần trả lời, ví dụ service name sai, attribute mất hay span bị filter.
2. Thêm `debug` exporter vào pipeline phù hợp; dùng `detailed` chỉ khi cần quan sát chi tiết.
3. Nếu cần so sánh trước/sau processor, tạo nhánh `traces/inspect` tạm thời và chỉ gửi đến debug exporter.
4. Áp dụng cấu hình trong môi trường local/staging trước; với production, dùng thay đổi có kiểm soát và thời gian bật ngắn.
5. Tạo một request thử nghiệm dễ nhận diện bằng service name và thời điểm gửi.
6. Đọc log Jaeger, đối chiếu trace ID, span ID, service, operation, attributes và status.
7. So sánh với kết quả Search trong Jaeger UI và metric receiver/exporter.
8. Tắt debug exporter hoặc xóa pipeline chẩn đoán, sau đó xác nhận log trở lại mức bình thường.

Khi thay cấu hình trong Kubernetes, cần xác nhận cách triển khai nạp ConfigMap mới: một số cách triển khai yêu cầu rollout Pod để tiến trình đọc cấu hình mới. Theo dõi log trong lúc rollout và không để nhánh debug hoạt động lâu hơn thời gian điều tra cần thiết.

## 9. Chẩn đoán khi không thấy output của debug exporter

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Jaeger không khởi động với exporter `debug` | Debug exporter không có trong binary hoặc cấu hình verbosity không hợp lệ | Kiểm tra distribution, phiên bản Collector và schema exporter |
| Không thấy debug output | Exporter chưa được nối vào pipeline, pipeline chưa hoạt động hoặc logger không đưa output đến nơi đang xem | Kiểm tra `service.pipelines.traces.exporters`, log tiến trình và cấu hình logging |
| Chỉ thấy một phần span | Sampling, filter hoặc processor đã loại span trước vị trí debug | Đặt nhánh debug ở vị trí phù hợp và kiểm tra SDK sampling |
| Debug có span nhưng UI không có trace | Storage exporter lỗi, Query đọc backend khác hoặc truy vấn sai thời gian | Kiểm tra log exporter, storage/query config, retention và Lookback |
| Debug output quá lớn | Verbosity chi tiết và lưu lượng cao | Giảm verbosity, giới hạn thời gian, giảm tải thử nghiệm hoặc tắt nhánh debug |
| Debug output có dữ liệu nhạy cảm | Attributes/headers/SQL chưa được redaction | Thêm bước lọc dữ liệu trước debug exporter, giới hạn quyền đọc log và xóa log theo chính sách |

Nếu không thấy output, đừng mặc định receiver không nhận dữ liệu. Xác nhận receiver accepted metrics, pipeline đã tham chiếu exporter và logger đang ghi vào nơi bạn kiểm tra. Một số môi trường đóng gói log theo JSON hoặc chuyển log sang stdout/stderr; dùng cơ chế log của container runtime hoặc nền tảng triển khai để đọc đúng nguồn.

## 10. Bài thực hành: tìm span bị filter trước khi lưu

Thực hiện trong môi trường local hoặc staging với Jaeger v2:

1. Cấu hình pipeline traces có OTLP receiver, filter loại route `/health`, batch và Jaeger storage exporter.
2. Thêm debug exporter ở cuối pipeline chính với `verbosity: detailed`.
3. Gửi một request health check và một request nghiệp vụ, ví dụ `GET /orders/42`.
4. Đọc log Jaeger; xác nhận debug exporter chỉ hiển thị span còn lại sau filter.
5. Thêm pipeline `traces/inspect` dùng cùng receiver và chỉ xuất sang debug exporter.
6. Gửi lại hai request; xác nhận nhánh inspect thấy cả hai loại span, trong khi pipeline chính vẫn chỉ lưu span nghiệp vụ.
7. Tìm trace nghiệp vụ trong Jaeger UI và so sánh service name, operation, trace ID với debug output.
8. Tắt nhánh inspect và debug exporter sau khi hoàn thành.

Kết quả đạt yêu cầu khi giải thích được vì sao một span có trong nhánh đầu vào nhưng không có ở đầu ra sau filter, đồng thời phân biệt được debug output với bằng chứng trace đã lưu trong backend. Ghi lại vị trí debug exporter, thứ tự processor và log/metric liên quan để lần sau có thể tái hiện nhanh.

## 11. Checklist sử dụng debug exporter

- [ ] Debug exporter có trong distribution Jaeger v2 đang chạy.
- [ ] `debug` được khai báo và tham chiếu trong đúng pipeline traces.
- [ ] Verbosity phù hợp với câu hỏi cần điều tra.
- [ ] Đã xác định debug exporter nằm trước hay sau processor cần kiểm tra.
- [ ] Nếu cần quan sát trước filter/sampling, đã tạo nhánh chẩn đoán riêng có kiểm soát.
- [ ] Đã kiểm tra log của đúng container hoặc Pod Jaeger.
- [ ] Đã so sánh trace ID, span ID, service name, operation và attributes.
- [ ] Đã kiểm tra storage exporter và Jaeger Query riêng biệt.
- [ ] Log không chứa dữ liệu nhạy cảm ngoài chính sách cho phép.
- [ ] Đã tắt exporter hoặc nhánh debug sau khi điều tra xong.

Debug exporter là công cụ quan sát dữ liệu ngay trong pipeline, giúp biết span thực tế có mặt ở đâu và mang những thuộc tính nào. Khi đặt đúng vị trí, so sánh nhánh trước/sau processor và đối chiếu với storage/query, nhóm vận hành có thể xác định nhanh lỗi nằm ở instrumentation, tiếp nhận, xử lý hay lưu trữ. Cần giới hạn thời gian và mức chi tiết vì debug output có thể làm tăng mạnh log và tiết lộ dữ liệu được mang trong span.
