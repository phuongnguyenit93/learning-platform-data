# Gửi trace thử nghiệm bằng ứng dụng mẫu hoặc công cụ sinh dữ liệu

Sau khi khởi chạy Jaeger v2 cục bộ, bước tiếp theo là gửi một lượng trace thử nghiệm để xác nhận toàn bộ đường dữ liệu hoạt động. Một trace thử nghiệm giúp kiểm tra ứng dụng có tạo span, OTLP receiver có tiếp nhận dữ liệu, pipeline có xử lý và exporter có ghi vào storage hay không. Khi trace xuất hiện trong Jaeger UI, có thể mở trace để kiểm tra service, operation, thời lượng và quan hệ giữa các span.

Có hai cách thuận tiện để tạo dữ liệu ban đầu:

- Dùng **OpenTelemetry `telemetrygen`** để sinh trace có cấu trúc mà không cần viết ứng dụng.
- Dùng **ứng dụng mẫu đã instrument bằng OpenTelemetry** để kiểm tra luồng trace gần với hành vi của ứng dụng thực tế hơn.

Hai cách đều gửi trace qua OTLP. Với Jaeger v2, receiver OTLP thường lắng nghe gRPC ở cổng `4317` và HTTP ở cổng `4318`; Jaeger UI thường được truy cập ở cổng `16686`. Các cổng này là giá trị mặc định phổ biến, cần đối chiếu với cấu hình Jaeger và ánh xạ cổng trong môi trường local đang chạy.

## 1. Kiểm tra Jaeger v2 trước khi gửi trace

Trước hết, xác nhận tiến trình Jaeger v2 đã khởi động với cấu hình có OTLP receiver và pipeline traces. Một pipeline cơ bản cần có receiver OTLP, processor phù hợp và exporter ghi vào storage. Thành phần Query phải đọc đúng backend mà exporter sử dụng.

Ví dụ cấu hình rút gọn minh họa phần tiếp nhận và xử lý:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Đây chỉ là phần pipeline minh họa; cấu hình đầy đủ còn cần khai báo exporter, storage và Query tương ứng với backend được chọn. Nếu Jaeger chạy trong Docker, Kubernetes hoặc máy ảo, endpoint mà ứng dụng nhìn thấy có thể khác `localhost`. Hãy dùng địa chỉ và cổng đã được publish hoặc expose từ môi trường đó.

Mở Jaeger UI trên máy local:

```text
http://localhost:16686
```

Nếu trang không mở được, kiểm tra tiến trình/container Jaeger, cổng Query được ánh xạ, log khởi động và trạng thái health check nếu đã cấu hình. Việc UI mở được chỉ xác nhận dịch vụ Query có thể truy cập; nó chưa chứng minh receiver OTLP hoặc storage đang hoạt động.

### Kiểm tra endpoint nhận OTLP

| Giao thức | Cổng mặc định | Endpoint thường dùng từ máy host |
|---|---:|---|
| OTLP/gRPC | `4317` | `localhost:4317` |
| OTLP/HTTP | `4318` | `http://localhost:4318` |

Ứng dụng và Jaeger phải thống nhất giao thức, địa chỉ, cổng và cấu hình TLS. Ví dụ, client gRPC thường cần chế độ insecure khi kết nối đến receiver local không bật TLS; client HTTP cần gửi đúng đường dẫn OTLP traces theo giao thức. Không gửi JSON tùy ý đến cổng OTLP rồi kỳ vọng receiver hiểu đó là trace: OTLP/HTTP sử dụng định dạng payload và content type được giao thức quy định.

## 2. Sinh trace bằng OpenTelemetry telemetrygen

`telemetrygen` là công cụ dòng lệnh thuộc hệ sinh thái OpenTelemetry Collector Contrib. Công cụ có thể tạo trace, metric hoặc log thử nghiệm và gửi qua OTLP. Với bài thực hành này, chỉ cần tạo trace để xác nhận luồng dữ liệu.

Nếu máy đã có Go, có thể cài công cụ bằng:

```bash
go install github.com/open-telemetry/opentelemetry-collector-contrib/cmd/telemetrygen@latest
```

Đảm bảo thư mục cài binary của Go nằm trong `PATH`, sau đó kiểm tra:

```bash
telemetrygen --help
telemetrygen traces --help
```

Tạo một nhóm trace thử nghiệm qua OTLP/gRPC:

```bash
telemetrygen traces \
  --otlp-endpoint localhost:4317 \
  --otlp-insecure \
  --traces 10 \
  --service jaeger-local-demo
```

Lệnh trên yêu cầu công cụ gửi 10 trace đến receiver gRPC tại `localhost:4317`, dùng kết nối không TLS cho môi trường local và gán tên service `jaeger-local-demo`. Cờ và tùy chọn cụ thể có thể thay đổi theo phiên bản telemetrygen; hãy xem `telemetrygen traces --help` của binary đang cài nếu tên cờ khác. Không dùng chế độ insecure cho endpoint production yêu cầu TLS.

Nếu phiên bản telemetrygen đang dùng không có tùy chọn `--service`, hãy bỏ tùy chọn đó và tìm tên service mặc định mà công cụ ghi vào resource attributes. Mục tiêu là xác nhận tên service thực tế trong dữ liệu, không giả định tên hiển thị chỉ dựa trên lệnh đã chạy.

### Gửi trace liên tục trong một khoảng ngắn

Để quan sát nhiều kết quả trong một khoảng thời gian, có thể dùng chế độ tốc độ và thời lượng nếu phiên bản công cụ hỗ trợ:

```bash
telemetrygen traces \
  --otlp-endpoint localhost:4317 \
  --otlp-insecure \
  --rate 2 \
  --duration 15s \
  --service jaeger-local-demo
```

Ví dụ này tạo tải thử nghiệm ở mức thấp trong thời gian ngắn. Hãy bắt đầu với tốc độ nhỏ, đặc biệt khi storage dùng bộ nhớ hoặc máy có tài nguyên hạn chế. Cờ `--rate` và `--duration` cần được xác nhận bằng `--help` của phiên bản đã cài. Không chạy tải sinh dữ liệu lớn trên môi trường dùng chung nếu chưa xác định giới hạn tài nguyên và chính sách lưu trữ.

Sau khi lệnh kết thúc, đọc thông báo kết quả và mã thoát. Lệnh hoàn tất mà không báo lỗi là dấu hiệu client đã gửi dữ liệu, nhưng vẫn cần xác minh span được Jaeger nhận và lưu thành công.

## 3. Dùng ứng dụng mẫu đã instrument bằng OpenTelemetry

Telemetrygen hữu ích để kiểm tra nhanh receiver và pipeline. Để kiểm tra hành vi gần với một dịch vụ thực tế, có thể dùng ứng dụng mẫu đã tích hợp OpenTelemetry SDK hoặc một ứng dụng demo gồm nhiều service.

Một ứng dụng được instrument cần thực hiện các bước chính:

1. Khởi tạo OpenTelemetry SDK và tracer provider.
2. Đặt resource attribute `service.name` để Jaeger nhận diện dịch vụ.
3. Cấu hình OTLP exporter trỏ đến receiver của Jaeger v2.
4. Tạo span cho thao tác cần quan sát; nếu có lời gọi sang service khác, truyền trace context qua giao thức tương ứng.
5. Kết thúc span và flush/shutdown SDK đúng cách để dữ liệu còn trong bộ đệm được gửi đi.

Ví dụ biến môi trường thường dùng với ứng dụng hỗ trợ cấu hình OpenTelemetry:

```bash
export OTEL_SERVICE_NAME=checkout-demo
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Các biến môi trường trên là quy ước phổ biến của OpenTelemetry SDK. Với OTLP/HTTP, endpoint có thể được SDK tự nối đường dẫn tín hiệu; với một số thư viện hoặc cấu hình exporter riêng, cần chỉ định endpoint traces đầy đủ theo tài liệu SDK. Nếu dùng OTLP/gRPC, cấu hình endpoint và protocol tương ứng với cổng `4317`; không dùng URL HTTP cho client gRPC.

Ứng dụng mẫu có thể là một API nhỏ tạo span cho request đến, sau đó tạo span con cho thao tác nghiệp vụ hoặc lời gọi database. Một demo nhiều dịch vụ sẽ hữu ích hơn khi muốn xem propagation và quan hệ service, vì trace có thể chứa span từ gateway, service nghiệp vụ và dependency. Khi chạy demo, đọc hướng dẫn của chính dự án để xác định cổng OTLP và biến môi trường mà nó hỗ trợ.

### Vì sao cần service name và trace context?

`service.name` là resource attribute quan trọng để Jaeger nhóm span theo dịch vụ. Nếu thiếu hoặc dùng tên mặc định chung, nhiều ứng dụng có thể xuất hiện dưới cùng một service. Hãy dùng tên ngắn, ổn định như `checkout-demo` hoặc `payment-demo`; không đưa pod ID, request ID hay thông tin cá nhân vào tên service.

Trace context mang `trace_id` và `span_id` giữa các thành phần. Khi một dịch vụ gọi dịch vụ khác, instrumentation cần inject context vào request và dịch vụ nhận cần extract context để tạo span con hoặc span liên kết đúng trace. Nếu không truyền context, Jaeger có thể hiển thị hai trace riêng dù chúng thuộc cùng một luồng nghiệp vụ.

## 4. Tìm và xác minh trace trong Jaeger UI

Sau khi sinh dữ liệu, quay lại Jaeger UI và thực hiện các bước:

1. Mở trang **Search**.
2. Chọn khoảng thời gian bao phủ lúc chạy telemetrygen hoặc ứng dụng mẫu. Bắt đầu bằng khoảng thời gian ngắn như 15 phút gần nhất.
3. Chọn service `jaeger-local-demo` nếu đã cấu hình tên này; nếu không, chọn tên service thực tế mà công cụ hoặc SDK đã gửi.
4. Để trống Operation và Tags trong lần tìm đầu tiên để tránh bộ lọc sai loại bỏ kết quả.
5. Nhấn tìm kiếm và mở một trace.

Khi mở trace, kiểm tra các thông tin sau:

- Trace ID có giá trị và các span trong trace có cùng trace ID.
- Service name đúng với resource của ứng dụng.
- Tên span/operation phản ánh thao tác được tạo bởi công cụ hoặc instrumentation.
- Thời điểm bắt đầu và duration hợp lý với thời điểm gửi dữ liệu.
- Span status, attributes và quan hệ cha–con có dữ liệu như dự kiến.

Nếu telemetrygen tạo một trace đơn giản chỉ có một span, waterfall vẫn phải hiển thị span đó. Nếu ứng dụng mẫu tạo nhiều span, kiểm tra cấu trúc cây và xác nhận các span liên quan được gom trong cùng trace. Một trace có thể xuất hiện chậm hơn một chút do batch processor, mạng hoặc độ trễ ghi storage.

Có thể dùng Trace ID để chia sẻ kết quả điều tra nội bộ theo chính sách của nhóm. Trace ID không thay thế quyền truy cập; người nhận vẫn cần quyền truy cập Jaeger và backend chứa trace đó.

## 5. Thử OTLP/HTTP hoặc chạy generator trong container

Nếu ứng dụng chỉ hỗ trợ OTLP/HTTP, cấu hình exporter gửi đến receiver HTTP của Jaeger, thường ở cổng `4318`. Đường dẫn chuẩn của OTLP/HTTP cho traces là `/v1/traces`; một số SDK tự nối đường dẫn này từ endpoint gốc. Hãy xác nhận cách ghép endpoint theo thư viện đang dùng để tránh tạo URL lặp hoặc thiếu path.

Nếu công cụ sinh dữ liệu chạy bên trong container còn Jaeger chạy trên máy host, `localhost` bên trong container trỏ về chính container đó. Trên Docker Desktop, container thường có thể truy cập dịch vụ host qua `host.docker.internal`; trên Linux, có thể cần cấu hình host gateway hoặc đặt hai container vào cùng Docker network. Nếu cả generator và Jaeger cùng ở một Docker network, dùng tên service/container và cổng nội bộ của Jaeger.

Ví dụ cách chọn địa chỉ theo vị trí client:

| Nơi chạy generator/app | Endpoint gRPC minh họa |
|---|---|
| Trực tiếp trên máy host, Jaeger publish cổng ra host | `localhost:4317` |
| Container trên Docker Desktop, Jaeger chạy trên host | `host.docker.internal:4317` |
| Container cùng network với Jaeger | `<jaeger-service-name>:4317` |
| Pod trong Kubernetes | `<service-name>.<namespace>.svc.cluster.local:4317` hoặc DNS Service phù hợp |

Các địa chỉ trong bảng chỉ là mẫu. Hãy thay bằng tên Service, namespace, cổng và chính sách mạng thực tế. Trong Kubernetes, ứng dụng thường gửi đến ClusterIP Service của Jaeger receiver; không cần đi qua Ingress nếu chỉ giao tiếp nội bộ trong cluster.

## 6. Tạo dữ liệu có nhiều span để kiểm tra quan hệ

Một trace chỉ có một span xác nhận đường nhận và lưu dữ liệu, nhưng chưa kiểm tra đầy đủ propagation. Để quan sát quan hệ giữa các dịch vụ, hãy dùng ứng dụng demo có ít nhất hai service hoặc một ứng dụng mẫu tạo span cha và span con.

Ví dụ về hành trình đơn giản:

```text
Trace: tạo đơn hàng
|
+-- checkout-demo : POST /orders
    |
    +-- checkout-demo : validate-order
    |
    +-- inventory-demo : reserve-stock
    |
    +-- payment-demo : authorize-payment
```

Đây là cấu trúc minh họa. Trong hệ thống thật, span con có thể chạy tuần tự hoặc song song; mỗi service cần cấu hình tên riêng và truyền trace context. Sau khi gửi request, tìm trace theo một service bất kỳ trong hành trình rồi mở trace để xác nhận các span của những service còn lại xuất hiện trong cùng trace.

Nếu chỉ thấy span của service đầu tiên, kiểm tra:

- Service được gọi có instrumentation và OTLP exporter hoạt động không.
- Request có mang trace context theo chuẩn propagation mà hai phía cùng hỗ trợ không.
- Dịch vụ đích có nhận và extract context trước khi tạo span không.
- Sampling ở SDK hoặc Collector có loại span của một service hay không.
- Các Collector/backend có cùng chính sách tiếp nhận và lưu trữ không.

## 7. Chẩn đoán khi trace không xuất hiện

Hãy kiểm tra theo đường đi của dữ liệu, từ client đến giao diện:

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra và xử lý |
|---|---|---|
| Generator báo không kết nối được | Sai host/port, Jaeger chưa mở receiver, cổng chưa publish | Kiểm tra log Jaeger, receiver OTLP, ánh xạ cổng và địa chỉ từ môi trường client |
| gRPC báo lỗi TLS hoặc handshake | Client dùng TLS trong khi receiver local không TLS, hoặc ngược lại | Đồng bộ cấu hình TLS; chỉ dùng `--otlp-insecure` trong môi trường local không TLS |
| HTTP trả lỗi | Sai protocol, URL, path hoặc content type | Kiểm tra OTLP/HTTP, đường dẫn `/v1/traces` và cấu hình exporter của SDK |
| UI mở được nhưng Search không có trace | Receiver/pipeline chưa hoạt động, processor loại span, exporter lỗi hoặc Query đọc backend khác | Kiểm tra accepted/refused spans, processor, exporter sent/failed và cấu hình storage/query |
| Trace có service lạ hoặc `unknown_service` | SDK chưa đặt `service.name` | Cấu hình resource attribute `service.name` và gửi lại trace |
| Chỉ thấy một phần trace | Context propagation bị mất, sampling hoặc pipeline xử lý không nhất quán | Kiểm tra inject/extract context, sampling và log của từng service |
| Trace xuất hiện rồi biến mất sau restart | Backend local dùng bộ nhớ hoặc retention ngắn | Dùng backend bền vững khi cần giữ dữ liệu qua vòng đời tiến trình |
| Trace tìm thấy nhưng thiếu tag | Attribute chưa được tạo, bị processor xóa hoặc backend không hỗ trợ index/query tag đó | Mở span xem attribute thực tế; kiểm tra pipeline và khả năng truy vấn storage |

Một quy trình kiểm tra hiệu quả là:

1. Xác nhận generator/app chạy và dùng đúng endpoint.
2. Kiểm tra receiver đã nhận span bằng log hoặc metric nội bộ.
3. Kiểm tra processor có filter hoặc sampling loại dữ liệu không.
4. Kiểm tra exporter có ghi thành công vào storage không.
5. Xác nhận Jaeger Query đọc đúng backend và khoảng thời gian tìm kiếm còn trong retention.
6. Bỏ bớt bộ lọc Search rồi tìm lại theo service thực tế.

Metric Collector thường có thể giúp phân biệt các bước: `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans`, `otelcol_exporter_sent_spans` và `otelcol_exporter_send_failed_spans`. Tên metric có thể thay đổi theo phiên bản Collector hoặc cấu hình telemetry nội bộ; hãy kiểm tra danh sách metric được expose trong môi trường đang chạy.

## 8. Lưu ý khi tạo dữ liệu thử nghiệm

- Chỉ sinh một lượng trace nhỏ lúc đầu; tăng dần tốc độ sau khi xác nhận Jaeger và storage đáp ứng được tải.
- Không gửi dữ liệu người dùng thật, token, mật khẩu hoặc thông tin cá nhân vào span attributes.
- Dùng service name và operation ổn định, tránh gắn ID duy nhất vào tên span vì làm tăng cardinality.
- Ghi lại endpoint, giao thức, thời điểm gửi và service name để có thể tái hiện bài thử.
- Nếu backend dùng memory, dữ liệu có thể mất khi tiến trình khởi động lại; không dùng cấu hình thử nghiệm này để đánh giá retention production.
- Khi hoàn tất, dừng generator hoặc ứng dụng mẫu để ngừng phát sinh trace. Chỉ dừng Jaeger nếu đó là tiến trình local do chính bạn khởi chạy và không được dùng chung.

## 9. Bài thực hành hoàn chỉnh

Thực hiện bài thực hành theo thứ tự sau:

1. Khởi chạy Jaeger v2 với OTLP receiver và backend lưu trace đã cấu hình.
2. Mở `http://localhost:16686` và xác nhận Jaeger UI truy cập được.
3. Chạy telemetrygen gửi 10 trace qua gRPC đến `localhost:4317`.
4. Tìm service `jaeger-local-demo` trong Search, mở một trace và ghi lại Trace ID, số span, operation và duration.
5. Nếu có ứng dụng demo nhiều service, gửi một request nghiệp vụ và xác nhận span của các service liên quan nằm trong cùng trace.
6. Tạo một tình huống kiểm tra có chủ đích, ví dụ gửi đến sai cổng local trong một lần thử riêng, quan sát lỗi client rồi khôi phục endpoint đúng.
7. Nếu trace không xuất hiện, lần theo receiver → processor → exporter → storage → Query và ghi lại chặng đầu tiên có lỗi.

Kết quả đạt yêu cầu khi có thể chứng minh ứng dụng hoặc generator đã gửi OTLP, Jaeger đã tiếp nhận và lưu trace, Search tìm được trace theo service, và trace view hiển thị span cùng thông tin thời gian. Với ứng dụng nhiều dịch vụ, cần xác nhận trace context được truyền để các span liên quan xuất hiện trong cùng một trace.

## Tài liệu tham khảo

- [OpenTelemetry Collector - Telemetrygen](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/cmd/telemetrygen)
- [OpenTelemetry - OTLP Specification](https://opentelemetry.io/docs/specs/otlp/)
- [Jaeger - Getting Started](https://www.jaegertracing.io/docs/latest/getting-started/)
- [OpenTelemetry - Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
