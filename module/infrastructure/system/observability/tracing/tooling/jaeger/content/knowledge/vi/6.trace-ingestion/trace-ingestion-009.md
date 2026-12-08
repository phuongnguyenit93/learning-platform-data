# Định dạng Jaeger gRPC, Thrift và UDP cũ: phạm vi tương thích

Nhiều ứng dụng được instrument từ thời Jaeger client libraries vẫn gửi trace bằng các giao thức Jaeger cũ: gRPC dùng protobuf của Jaeger, Thrift qua HTTP hoặc Thrift compact/binary qua UDP. Khi chuyển backend sang Jaeger v2, câu hỏi quan trọng là những client này có tiếp tục gửi được dữ liệu hay không, cần bật receiver nào và phần nào của hệ thống vẫn phải được thay đổi.

Jaeger v2 dựa trên kiến trúc OpenTelemetry Collector. Đường tích hợp hiện đại được khuyến nghị là OpenTelemetry SDK gửi OTLP/gRPC hoặc OTLP/HTTP. Tuy vậy, một số bản dựng và cấu hình Jaeger v2 có thể tiếp nhận giao thức Jaeger cũ thông qua Jaeger receiver tương thích. Cần phân biệt khả năng nhận một định dạng dữ liệu với việc duy trì toàn bộ mô hình Agent/Collector và client SDK của Jaeger thế hệ trước. Giao thức cũ có thể được hỗ trợ ở receiver nhưng không có nghĩa mọi thành phần cũ đều được đóng gói hoặc vận hành giống hệt.

## 1. Các giao thức Jaeger cũ

Jaeger trước đây cung cấp nhiều cách gửi span để phù hợp với môi trường và client khác nhau. Những giao thức thường gặp gồm:

| Giao thức | Transport | Cổng thường gặp | Điểm nhận | Đặc điểm |
|---|---|---:|---|---|
| Jaeger gRPC | gRPC trên HTTP/2, payload protobuf theo API Jaeger | `14250` | Jaeger Collector hoặc Jaeger receiver | Có phản hồi RPC, hỗ trợ truyền qua kết nối gRPC |
| Jaeger Thrift HTTP | HTTP POST với payload Thrift | `14268` | Jaeger Collector hoặc Jaeger receiver | Thường dùng endpoint `/api/traces` |
| Jaeger Thrift compact qua UDP | UDP datagram, mã hóa Thrift compact | `6831` | Jaeger Agent hoặc receiver UDP tương thích | Nhẹ, không có xác nhận nhận ở tầng UDP |
| Jaeger Thrift binary qua UDP | UDP datagram, mã hóa Thrift binary | `6832` | Jaeger Agent hoặc receiver UDP tương thích | Tương thích client cũ dùng định dạng binary |

Các cổng trên là giá trị mặc định phổ biến của hệ sinh thái Jaeger cũ. Chúng không chứng minh receiver đã được bật trong Jaeger v2 đang chạy. Endpoint, transport và component cần được xác nhận trong cấu hình và bản dựng thực tế.

## 2. Phân biệt Jaeger gRPC với OTLP/gRPC

Hai giao thức đều dùng gRPC và thường chạy trên HTTP/2, nhưng chúng không tương thích ở tầng API hay payload:

| Đặc điểm | Jaeger gRPC | OTLP/gRPC |
|---|---|---|
| API | Jaeger Collector service | OpenTelemetry TraceService |
| Mô hình dữ liệu truyền | Jaeger protobuf | OTLP protobuf |
| Cổng mặc định thường gặp | `14250` | `4317` |
| Client điển hình | Jaeger client/instrumentation cũ | OpenTelemetry SDK hoặc Collector |
| Receiver | Jaeger receiver/protocol | OTLP receiver |

Việc hai endpoint đều dùng gRPC không có nghĩa client có thể đổi port rồi tiếp tục hoạt động. Jaeger gRPC client gọi API Jaeger; OTLP exporter gọi API OTLP. Nếu gửi Jaeger protobuf đến OTLP receiver, hoặc gửi OTLP protobuf đến Jaeger gRPC receiver, server không thể giải mã request như mong đợi.

Khi kiểm tra lỗi, hãy xác nhận cả protocol và cổng. `14250` không phải một tên khác của `4317`; chúng đại diện cho hai API khác nhau. Nếu ứng dụng dùng Jaeger gRPC exporter cũ, cần một Jaeger receiver tương thích hoặc phải chuyển instrumentation sang OpenTelemetry SDK/OTLP.

## 3. Jaeger Thrift HTTP và OTLP/HTTP cũng khác nhau

Jaeger Thrift HTTP thường nhận request `POST` tại đường dẫn:

```http
POST /api/traces HTTP/1.1
Host: jaeger-collector:14268
Content-Type: application/x-thrift
```

Payload là dữ liệu Thrift theo định dạng mà Jaeger receiver chấp nhận. Đường dẫn `/api/traces` thuộc API Jaeger cũ.

OTLP/HTTP gửi trace đến endpoint OTLP, thường là:

```http
POST /v1/traces HTTP/1.1
Host: jaeger:4318
Content-Type: application/x-protobuf
```

OTLP/HTTP sử dụng cấu trúc protobuf hoặc JSON mapping theo cấu hình; nó không dùng Thrift. Vì vậy, proxy rewrite `/api/traces` sang `/v1/traces` không tự chuyển đổi payload. Muốn chuyển giao thức, cần một receiver hiểu định dạng nguồn và pipeline chuyển dữ liệu thành mô hình OpenTelemetry.

## 4. Thrift compact và binary qua UDP

Trong mô hình cũ, ứng dụng thường gửi span đến Jaeger Agent gần workload bằng UDP. Agent nhận datagram, xử lý theo cấu hình và chuyển tiếp đến Collector. Hai cổng UDP thường gặp là:

- `6831/UDP`: Thrift compact.
- `6832/UDP`: Thrift binary.

Compact encoding thường tạo payload nhỏ hơn binary, phù hợp với cách gửi datagram nhẹ. Cả hai đều chịu giới hạn thực tế về kích thước UDP packet, MTU, phân mảnh IP và khả năng nhận của socket. Một datagram bị mất có thể làm mất span; UDP không cung cấp xác nhận giao nhận, kiểm soát tắc nghẽn hay retry ở tầng transport.

```mermaid
flowchart LR
    A[Ứng dụng dùng Jaeger client cũ] -->|Thrift compact/binary UDP| B[Jaeger Agent cũ]
    B -->|Jaeger gRPC hoặc Thrift HTTP| C[Collector]
    C --> D[(Trace storage)]
    D --> E[Jaeger Query/UI]
```

Trong triển khai v2 có Jaeger receiver hỗ trợ UDP, datagram có thể được nhận trực tiếp tại receiver thay vì phải giữ nguyên Agent cũ. Đây là một lựa chọn tương thích cần xác minh theo distribution, component và cấu hình. Không nên mặc định rằng Jaeger v2 luôn cung cấp một tiến trình Agent riêng hoặc tự động mở hai cổng UDP này.

UDP phù hợp với một số hệ thống cũ cần gửi nhanh và chấp nhận mất một phần dữ liệu. Với ứng dụng mới hoặc yêu cầu giao nhận có thể quan sát và retry, nên ưu tiên OTLP qua gRPC/HTTP đến Collector hoặc Jaeger v2.

## 5. Receiver Jaeger trong Jaeger v2

Trong OpenTelemetry Collector, Jaeger receiver có thể cung cấp các protocol như `grpc`, `thrift_http`, `thrift_compact` và `thrift_binary` tùy phiên bản và bản dựng. Ví dụ cấu hình minh họa:

```yaml
receivers:
  jaeger:
    protocols:
      grpc:
        endpoint: 0.0.0.0:14250
      thrift_http:
        endpoint: 0.0.0.0:14268
      thrift_compact:
        endpoint: 0.0.0.0:6831
      thrift_binary:
        endpoint: 0.0.0.0:6832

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

service:
  pipelines:
    traces:
      receivers: [jaeger, otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Đoạn trên minh họa việc tiếp nhận đồng thời giao thức Jaeger cũ và OTLP rồi đưa vào cùng traces pipeline. `jaeger_storage_exporter` phải được khai báo với storage extension/backend phù hợp. Tên component, protocol được hỗ trợ, field cấu hình và cách đóng gói thay đổi theo phiên bản; một bản dựng Jaeger v2 cụ thể có thể không chứa mọi receiver hoặc transport trong ví dụ.

Nếu component Jaeger receiver không có trong binary đang triển khai, cấu hình sẽ không khởi động chỉ vì YAML có khai báo `jaeger`. Cần kiểm tra distribution và component registry của đúng bản dựng. Khi không có receiver tương thích, có thể đặt một OpenTelemetry Collector distribution có Jaeger receiver ở trước Jaeger v2 để tiếp nhận giao thức cũ rồi xuất OTLP đến Jaeger v2, hoặc cập nhật client để gửi OTLP trực tiếp.

## 6. Dữ liệu cũ được chuyển thành mô hình OpenTelemetry như thế nào?

Receiver tương thích không nhất thiết giữ nguyên một định dạng Thrift hoặc Jaeger protobuf bên trong pipeline. Nó giải mã payload và chuyển span thành mô hình trace của OpenTelemetry để các processor và exporter phía sau xử lý thống nhất.

Một số ánh xạ khái niệm thường gặp:

| Dữ liệu Jaeger cũ | Mô hình OpenTelemetry | Lưu ý |
|---|---|---|
| Trace ID | `trace_id` | Giữ vai trò định danh trace |
| Span ID | `span_id` | Định danh span trong trace |
| Parent/Child reference | Parent span context | Quan hệ cha con được chuyển theo loại reference tương ứng |
| Follows-from reference | Span link hoặc quan hệ tương đương | Cần kiểm tra cách receiver ánh xạ reference |
| Operation name | Span name | Tên thao tác được dùng trong truy vấn và hiển thị |
| Jaeger tags | Span attributes | Kiểu dữ liệu và quy tắc đặt tên có thể cần chuẩn hóa |
| Jaeger logs | Span events | Nội dung và timestamp được ánh xạ sang event |
| Process/service metadata | Resource attributes | `service.name` và các thuộc tính resource cần nhất quán |
| Span flags và sampling metadata | Trace flags/context liên quan | Không phải mọi metadata cũ đều có ánh xạ một-một |

Việc chuyển đổi có thể không bảo toàn mọi chi tiết riêng của một phiên bản client hoặc schema cũ. Hãy kiểm thử các span có tags kiểu số/boolean, logs, baggage, references và process metadata quan trọng với nghiệp vụ. Sau khi chuyển đổi, kiểm tra trace trong Jaeger UI và đối chiếu với log ứng dụng để phát hiện field bị mất hoặc đổi kiểu.

## 7. Giới hạn tương thích cần hiểu rõ

Khả năng nhận giao thức cũ chỉ giải quyết một phần của quá trình tương thích. Cần phân biệt ít nhất bốn lớp:

1. **Transport và protocol:** receiver có lắng nghe đúng gRPC Jaeger, Thrift HTTP hoặc UDP không?
2. **Client và instrumentation:** thư viện Jaeger cũ còn được hỗ trợ, build được và tương thích runtime hiện tại không?
3. **Dữ liệu và semantics:** tags, logs, references, sampling flags và process metadata có được chuyển đổi đúng không?
4. **Topology vận hành:** Agent cũ, Collector, storage, authentication, TLS và retry có còn phù hợp với kiến trúc v2 không?

Jaeger v2 không đồng nghĩa với việc toàn bộ topology của Jaeger thế hệ trước được giữ nguyên. Một receiver có thể nhận được Thrift nhưng deployment không có Jaeger Agent riêng. Một ứng dụng có thể gửi gRPC thành công nhưng pipeline sau receiver chưa có exporter hoặc storage phù hợp. Tương tự, một receiver UDP hoạt động không biến UDP thành giao thức giao nhận tin cậy.

Các client SDK Jaeger cũ cũng không nên được xem là lựa chọn mặc định cho dự án mới. Hướng phát triển hiện đại là instrument bằng OpenTelemetry SDK, dùng API và semantic conventions của OpenTelemetry, rồi xuất OTLP. Điều này giảm phụ thuộc vào giao thức riêng của Jaeger và giúp thay backend quan sát dễ hơn.

## 8. Bảo mật và độ tin cậy theo từng giao thức

| Giao thức | Bảo mật truyền tải | Độ tin cậy và giới hạn |
|---|---|---|
| Jaeger gRPC | Có thể dùng TLS/mTLS nếu receiver và client hỗ trợ | Có phản hồi RPC; vẫn cần timeout, retry và xử lý lỗi |
| Jaeger Thrift HTTP | Có thể dùng HTTPS và cơ chế xác thực ở receiver/proxy | Có HTTP response; cần xem status và semantics của receiver |
| Thrift UDP | UDP thuần không cung cấp TLS hay xác thực tích hợp | Không có ACK ở tầng UDP; có thể mất datagram và bị giới hạn kích thước |
| OTLP/gRPC | TLS/mTLS tùy cấu hình | Hỗ trợ các cơ chế RPC, nhưng vẫn cần retry và quan sát lỗi export |
| OTLP/HTTP | HTTPS và header authentication tùy cấu hình | Có HTTP response; status thành công không tự chứng minh storage đã ghi bền vững |

Với UDP cũ, nên giới hạn phạm vi mạng, dùng network policy/firewall và chỉ cho phép nguồn gửi tin cậy. Nếu cần truyền qua mạng không tin cậy, cân nhắc chuyển sang giao thức có TLS hoặc đặt gateway tiếp nhận trong mạng riêng. Không nên mở UDP receiver công khai chỉ để duy trì tương thích.

## 9. Chẩn đoán khi client cũ không gửi được trace

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Jaeger gRPC client báo `UNAVAILABLE` | Không có Jaeger gRPC receiver, sai port hoặc proxy không hỗ trợ HTTP/2 | Kiểm tra receiver `grpc`, endpoint `14250`, DNS và TLS |
| Jaeger gRPC client gọi được TCP nhưng RPC lỗi | Đang gửi sai API hoặc client/server không cùng protocol | Phân biệt Jaeger gRPC `14250` với OTLP gRPC `4317` |
| Thrift HTTP trả `404` | Sai đường dẫn hoặc proxy rewrite | Kiểm tra `/api/traces` và route đến receiver `thrift_http` |
| Thrift HTTP trả lỗi decode | Payload hoặc encoding không khớp receiver | Kiểm tra phiên bản client, content type và Thrift protocol |
| UDP gửi nhưng không thấy span | Port/protocol sai, packet drop, receiver chưa bật hoặc firewall chặn | Kiểm tra UDP `6831`/`6832`, packet counters và receiver logs |
| Chỉ một phần span đến storage | UDP loss, sampling, queue drop hoặc exporter lỗi | Đối chiếu số span gửi/nhận, dropped spans và storage exporter metrics |
| Receiver nhận được nhưng Jaeger UI không có trace | Processor, sampling, storage hoặc query có vấn đề | Theo dõi pipeline sau receiver đến storage và truy vấn |
| Span có nhưng thiếu tags/logs/reference | Ánh xạ dữ liệu cũ hoặc kiểu field không tương thích | So sánh payload nguồn với span sau chuyển đổi |

Trình tự điều tra nên đi từ client đến storage:

1. Xác định chính xác client dùng Jaeger gRPC, Thrift HTTP, Thrift compact UDP hay Thrift binary UDP.
2. Kiểm tra receiver tương ứng đã có trong bản dựng Jaeger v2 và được bật trong cấu hình.
3. Kiểm tra đúng địa chỉ, port, transport và HTTP path; không suy ra protocol chỉ từ số port.
4. Với gRPC/HTTP, xem status code, TLS, proxy và log receiver. Với UDP, kiểm tra packet delivery, firewall và socket receive/drop counters.
5. Xem processor, sampling và memory limiter để xác định dữ liệu có bị lọc hoặc loại bỏ sau khi nhận không.
6. Kiểm tra exporter, storage backend và Jaeger Query để xác nhận trace đã được ghi và có thể tìm thấy.
7. So sánh một trace thử nghiệm đã biết trace ID và span count ở từng chặng.

## 10. Lộ trình chuyển đổi từ giao thức Jaeger cũ sang OTLP

Một lộ trình chuyển đổi thực tế có thể triển khai theo từng nhóm ứng dụng:

1. **Kiểm kê client:** ghi nhận thư viện, phiên bản, runtime, protocol, endpoint, port và cách lấy sampling decision.
2. **Xác định khả năng receiver:** kiểm tra Jaeger v2 distribution có hỗ trợ protocol cũ cần thiết không; nếu không, xác định gateway Collector tương thích.
3. **Dựng đường nhận song song:** bật receiver Jaeger cũ và OTLP trong thời gian chuyển đổi, đưa dữ liệu vào pipeline có cùng processor và storage nếu phù hợp.
4. **Nâng cấp instrumentation:** thay Jaeger client cũ bằng OpenTelemetry SDK hoặc instrumentation agent tương thích; chuẩn hóa `service.name`, resource attributes và propagation.
5. **Chuyển exporter:** cấu hình OTLP/gRPC hoặc OTLP/HTTP đến endpoint đã kiểm thử; cập nhật TLS, authentication và network policy.
6. **Đối chiếu dữ liệu:** so sánh trace count, span count, operation name, tags/attributes, events, links và service graph giữa đường cũ và mới.
7. **Theo dõi lỗi và sampling:** kiểm tra dropped spans, exporter retries, UDP loss nếu còn dùng UDP, và quyết định sampling giữa các service.
8. **Ngừng giao thức cũ:** chỉ tắt receiver hoặc Agent cũ sau khi không còn client gửi vào endpoint đó và số liệu vận hành xác nhận luồng OTLP ổn định.

Không nên chuyển tất cả client cùng lúc nếu hệ thống có nhiều ngôn ngữ hoặc runtime. Thử nghiệm theo một service ít rủi ro, xác nhận trace đầy đủ trong Jaeger rồi mở rộng theo nhóm.

## 11. Thực hành tốt

- Ưu tiên OTLP cho tích hợp mới; xem Jaeger gRPC, Thrift và UDP là phạm vi tương thích cho client cũ.
- Không nhầm Jaeger gRPC `14250` với OTLP gRPC `4317`; không nhầm Thrift HTTP `/api/traces` với OTLP HTTP `/v1/traces`.
- Chỉ bật các protocol cũ thực sự cần thiết và xác nhận component tồn tại trong Jaeger v2 distribution.
- Dùng receiver/pipeline riêng nếu cần tách chính sách bảo mật, sampling hoặc xử lý cho traffic cũ và mới.
- Giới hạn UDP trong mạng tin cậy; theo dõi packet drops, kích thước datagram và giới hạn socket buffer.
- Kiểm tra ánh xạ tags, logs, references và resource metadata khi chuyển Thrift/Jaeger protobuf sang mô hình OpenTelemetry.
- Cấu hình TLS, authentication, firewall và NetworkPolicy cho gRPC/HTTP; không để UDP mở rộng ngoài phạm vi cần thiết.
- Theo dõi dữ liệu sau receiver đến storage; nhận request không đồng nghĩa đã lưu trace thành công.
- Lập kế hoạch loại bỏ client/Agent cũ và xác minh không còn traffic trước khi tắt receiver tương thích.

## 12. Tóm tắt

Jaeger gRPC, Thrift HTTP và Thrift UDP là các giao thức riêng của Jaeger thế hệ trước. Những cổng thường gặp là `14250` cho Jaeger gRPC, `14268` với `/api/traces` cho Thrift HTTP, `6831/UDP` cho Thrift compact và `6832/UDP` cho Thrift binary. Jaeger gRPC không phải OTLP/gRPC; Thrift HTTP cũng không phải OTLP/HTTP. Cùng sử dụng gRPC hoặc HTTP không làm cho API và payload trở nên tương thích.

Jaeger v2 có thể tiếp nhận một số giao thức cũ thông qua Jaeger receiver nếu component đó có trong bản dựng và được cấu hình. Dữ liệu sau khi nhận được chuyển vào pipeline OpenTelemetry để xử lý và xuất đến storage. UDP vẫn có nguy cơ mất datagram; receiver tương thích cũng không bảo đảm Agent hoặc toàn bộ client SDK cũ tiếp tục được hỗ trợ. Với tích hợp mới, nên dùng OpenTelemetry SDK và OTLP; giữ receiver cũ trong giai đoạn chuyển đổi có kiểm soát rồi loại bỏ khi không còn client phụ thuộc.
