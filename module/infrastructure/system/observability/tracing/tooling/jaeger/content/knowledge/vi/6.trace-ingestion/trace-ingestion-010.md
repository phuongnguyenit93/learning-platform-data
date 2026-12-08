# Kiểm chứng một trace ID qua từng chặng tiếp nhận

Khi một trace không xuất hiện trong Jaeger, chỉ kiểm tra giao diện tìm kiếm thường chưa đủ để xác định dữ liệu đã mất ở đâu. Trace phải đi qua nhiều chặng: ứng dụng tạo span, OpenTelemetry SDK xử lý và export, OTLP receiver tiếp nhận, processor xử lý, exporter ghi vào storage, rồi Query Service đọc dữ liệu để Jaeger UI hiển thị. Kiểm chứng cùng một trace ID qua từng chặng giúp thu hẹp phạm vi lỗi và phân biệt dữ liệu chưa được gửi, bị loại trong pipeline, ghi thất bại hay chỉ chưa truy vấn được.

Trong Jaeger v2, pipeline ingest được cấu hình theo mô hình OpenTelemetry Collector. Mỗi chặng có tín hiệu quan sát riêng. Một số metric chỉ đếm tổng số span, không xác nhận một trace ID cụ thể đã đi qua. Vì vậy, cần kết hợp log có trace ID, công cụ debug span, log exporter, metric tổng hợp và kết quả truy vấn storage.

## 1. Trace ID là khóa đối chiếu xuyên suốt

Trace ID định danh toàn bộ trace. Theo W3C Trace Context, trace ID có 16 byte và thường được hiển thị thành 32 ký tự hexadecimal. Mỗi span trong cùng trace dùng chung trace ID, nhưng mỗi span có span ID riêng dài 8 byte, thường hiển thị thành 16 ký tự hexadecimal.

Ví dụ một trace ID dùng trong bài:

```text
4bf92f3577b34da6a3ce929d0e0e4736
```

Không nhầm trace ID với span ID. Khi một dịch vụ gọi dịch vụ khác, span con vẫn giữ trace ID của trace hiện tại nhưng có span ID mới. Parent span ID của span con trỏ đến span gọi nó. Do đó, để xác nhận hai dịch vụ thuộc cùng một trace, so sánh trace ID; để xác nhận quan hệ cha-con, so sánh parent span ID với span ID của span cha.

Một header W3C `traceparent` minh họa:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Các phần lần lượt là version, trace ID, parent span ID và trace flags. Cờ `01` cho biết sampled flag đang bật trong context được truyền. Cờ này không bảo đảm span chắc chắn được lưu: SDK có thể không export do cấu hình hoặc lỗi, collector có thể loại dữ liệu, và storage có thể từ chối ghi.

Khi kiểm thử, có thể gửi một traceparent xác định vào request để dễ tìm trong log và Jaeger. Chỉ dùng trace ID thử nghiệm riêng cho mỗi lần chạy; không cố gán một trace ID cố định cho mọi request production. Nếu ứng dụng không nhận context hoặc propagator không extract header, ứng dụng có thể tạo trace ID mới.

## 2. Sơ đồ các chặng cần kiểm chứng

```text
Request / message
      |
      v
Ứng dụng + OpenTelemetry instrumentation
  Tạo span, trace_id, span_id
      |
      v
OpenTelemetry SDK
  sampler -> span processor -> OTLP exporter
      |
      | OTLP gRPC hoặc HTTP
      v
Jaeger v2 OTLP receiver
      |
      v
Processors trong traces pipeline
      |
      v
Storage exporter
      |
      v
Trace storage / index
      |
      v
Jaeger Query Service -> UI / Query API
```

Mỗi mũi tên là một ranh giới có thể phát sinh lỗi. Hãy giữ một trace ID làm khóa điều tra, ghi lại thời điểm thử nghiệm và service liên quan, sau đó kiểm tra lần lượt từ nguồn đến đích. Không nhảy thẳng đến storage khi chưa xác nhận ứng dụng đã tạo và export span.

## 3. Chặng 1: xác nhận ứng dụng đã tạo span

Đầu tiên, xác nhận request thực sự đi vào đúng ứng dụng và instrumentation đã tạo span. Log ứng dụng nên có khả năng ghi `trace_id` và `span_id` theo dạng có cấu trúc. Tên trường log cụ thể tùy framework và logging integration; điều quan trọng là giá trị phải khớp với span được tạo.

Với request HTTP thử nghiệm, có thể truyền traceparent đã biết:

```bash
curl -i \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  http://localhost:8080/orders/42
```

Ví dụ giả định ứng dụng hỗ trợ W3C Trace Context và endpoint `localhost:8080/orders/42` có instrumentation. Trong trace được tạo, server span dự kiến có trace ID `4bf92f3577b34da6a3ce929d0e0e4736`; parent span ID có thể là `00f067aa0ba902b7`. Span ID của server span sẽ là giá trị mới do SDK tạo.

Kiểm tra log hoặc cơ chế debug instrumentation để xác nhận:

- Request đã đến đúng service và đúng phiên bản ứng dụng.
- Span server hoặc span gốc đã được tạo.
- Trace ID của span khớp với ID thử nghiệm.
- Span ID là giá trị hợp lệ, khác parent span ID nếu đây là span mới.
- Context không bị thay thế bởi một trace mới do middleware hoặc code tự tạo.

Nếu log không có trace ID, chưa thể kết luận instrumentation không tạo span. Hãy kiểm tra cấu hình log correlation và xác minh bằng công cụ debug của SDK hoặc exporter. Log không tự xuất hiện trace ID nếu ứng dụng chưa tích hợp context vào logging framework.

## 4. Chặng 2: xác nhận sampling và SDK span processor

Sau khi span được tạo, SDK quyết định span có được ghi và export hay không. Với head sampling, quyết định thường được đưa ra khi span gốc bắt đầu. Nếu trace không được chọn, span có thể không được ghi hoặc không được gửi đến OTLP exporter.

Kiểm tra các điểm sau:

1. Giá trị `OTEL_TRACES_SAMPLER` và `OTEL_TRACES_SAMPLER_ARG` trong đúng process ứng dụng.
2. Cấu hình sampler trong code có ghi đè biến môi trường không.
3. Parent-based sampler có nhận context từ upstream hay không.
4. Span processor có dùng batch queue và exporter có lỗi timeout, retry hoặc shutdown trước khi flush không.
5. Ứng dụng có kết thúc đột ngột hoặc bị kill trước khi batch được export không.

Với một request kiểm thử có traceparent sampled flag bật, vẫn cần xem quyết định sampler thực tế và cấu hình SDK. Một số sampler tôn trọng quyết định parent; sampler khác có thể áp dụng chính sách riêng. Đừng chỉ nhìn cờ `01` rồi kết luận SDK chắc chắn đã export.

### Quan sát span trước khi gửi

Nếu cần chứng minh SDK đã đưa span đến exporter, dùng cơ chế debug phù hợp của SDK hoặc một exporter chẩn đoán trong môi trường thử nghiệm. Không ghi toàn bộ span vào log production một cách tùy tiện vì attributes và events có thể chứa dữ liệu nhạy cảm, đồng thời lượng log lớn làm tăng chi phí.

Nếu SDK không có log theo từng trace, hãy đối chiếu số liệu exporter tổng hợp và thử một request có trace ID xác định trong môi trường kiểm thử. Metric export thành công chỉ cho biết có một lượng span đã được gửi, không xác nhận chính trace ID đang điều tra nằm trong lượng đó.

## 5. Chặng 3: xác nhận OTLP exporter gửi đúng endpoint

Khi SDK quyết định export, OTLP exporter gửi span đến receiver. Xác nhận giao thức, endpoint, port, TLS và DNS:

| Giao thức | Endpoint thường gặp | Đặc điểm |
|---|---|---|
| OTLP/gRPC | `http://jaeger:4317` | gRPC trên HTTP/2, protobuf, TraceService Export |
| OTLP/HTTP protobuf | `http://jaeger:4318` | HTTP POST `/v1/traces`, `application/x-protobuf` |
| OTLP/HTTP JSON | `http://jaeger:4318` | HTTP POST `/v1/traces`, `application/json` theo OTLP JSON mapping |

Các cổng trên là giá trị phổ biến, không phải bảo đảm receiver đang lắng nghe. Kiểm tra cấu hình Jaeger v2 và Kubernetes Service để xác nhận endpoint thực tế.

Ví dụ biến môi trường cho ứng dụng dùng OTLP/gRPC:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4317
```

Ví dụ OTLP/HTTP protobuf:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4318
```

Kiểm tra log exporter ở ứng dụng để tìm lỗi DNS, connection refused, TLS handshake, deadline exceeded, HTTP 404/415 hoặc gRPC status. Nếu exporter có retry, xem số lần retry và thời gian chờ. Retry hết hạn hoặc batch queue đầy có thể làm span không đến receiver.

Trong Kubernetes, kiểm tra Service selector và EndpointSlice để xác nhận Service trỏ đến Pod Jaeger khỏe. Trong Docker Compose, ứng dụng phải dùng hostname service và cổng container; `localhost` bên trong container ứng dụng không trỏ đến Jaeger container.

## 6. Chặng 4: xác nhận receiver Jaeger v2 đã chấp nhận dữ liệu

Jaeger v2 phải khai báo OTLP receiver trong cấu hình và đưa receiver vào traces pipeline. Receiver có thể lắng nghe gRPC, HTTP hoặc cả hai. Kiểm tra log khởi động để xác nhận component được tạo và bind đúng địa chỉ/cổng.

Một đoạn cấu hình minh họa:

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

Đây là đoạn trích pipeline; cần khai báo các component được tham chiếu và storage/query extension phù hợp với Jaeger v2 distribution. Nếu receiver không được đưa vào pipeline, việc khai báo component riêng lẻ không đủ để xử lý trace.

### Metric receiver có thể và không thể chứng minh điều gì?

Collector thường phát các metric tổng hợp như số span receiver chấp nhận hoặc từ chối. Tên metric và nhãn có thể khác theo phiên bản hoặc bản phân phối, ví dụ các metric thuộc nhóm `otelcol_receiver_accepted_spans` và `otelcol_receiver_refused_spans`.

Các bộ đếm này hữu ích để xác định receiver có đang nhận dữ liệu hay đang từ chối dữ liệu trong một khoảng thời gian. Chúng không chứa trace ID của từng span. Vì vậy:

- Counter tăng sau khi gửi request cho thấy receiver đã nhận thêm một lượng span trong thời gian đó.
- Counter không tăng có thể do request không đến receiver, metric không được scrape, pipeline không chạy hoặc tên metric khác.
- Counter tăng không chứng minh trace ID cụ thể đã được nhận; có thể span khác tạo ra mức tăng.

Để kiểm chứng một trace ID, cần log theo từng span hoặc một công cụ debug ghi ra trace ID ở điểm receiver/pipeline. Nếu không có log chi tiết, dùng một request thử cô lập, đối chiếu timestamp và số span, đồng thời xem log receiver trong cùng thời gian.

## 7. Chặng 5: kiểm tra processor và các bước biến đổi

Sau receiver, span đi qua các processor đã khai báo trong traces pipeline. Processor có thể batch, filter, transform, enrich, tail sample hoặc thực hiện các tác vụ khác tùy cấu hình. Một trace có thể bị loại toàn bộ hoặc một phần nếu điều kiện processor không khớp.

Đọc cấu hình theo đúng thứ tự pipeline:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, filter, batch]
      exporters: [jaeger_storage_exporter]
```

Tên và thứ tự trên chỉ minh họa. Pipeline thực tế cần khai báo processor có trong image và thứ tự phù hợp với mục tiêu. Ví dụ, filter có thể loại span theo service hoặc attribute; tail sampling có thể chỉ giữ trace đáp ứng policy. Đọc kỹ điều kiện filter và sampling thay vì mặc định mọi span được giữ lại.

### Cách quan sát trước và sau processor

Nếu cần biết processor nào làm mất trace, có thể dùng exporter debug tạm thời tại vị trí thích hợp trong pipeline nếu component đó có trong Jaeger v2 build. Ví dụ về ý tưởng cấu hình:

```yaml
exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, debug]
```

Exporter debug trong ví dụ ghi span sau processor được liệt kê; nó không quan sát được dữ liệu trước processor. Để so sánh trước và sau một processor, cần đặt điểm quan sát ở hai pipeline/collector phù hợp hoặc dùng cấu hình kiểm thử riêng. Tên exporter và tùy chọn `verbosity` phụ thuộc component có trong bản build. Chỉ bật trong môi trường thử nghiệm hoặc trong thời gian ngắn với giới hạn log, vì output chi tiết có thể lớn và chứa attributes nhạy cảm.

Metric processor dropped spans cũng thường là metric tổng hợp. Nó giúp phát hiện xu hướng dữ liệu bị loại nhưng không tự chỉ ra trace ID nào bị loại. Dùng log debug hoặc request thử có kiểm soát để xác định trace cụ thể.

## 8. Chặng 6: xác nhận storage exporter ghi dữ liệu

Khi span vượt qua processor, storage exporter chuyển dữ liệu vào backend đã cấu hình. Kiểm tra:

- Exporter có trỏ đúng storage backend và đúng môi trường không.
- Credentials, TLS, DNS và quyền ghi backend có hợp lệ không.
- Queue/retry có bị đầy hoặc hết thời gian không.
- Log exporter có lỗi serialize, timeout, connection reset hoặc backend rejection không.
- Storage có nhận ghi nhưng index/query cần thêm thời gian để nhìn thấy dữ liệu không.

Các metric như số span exporter gửi thành công hoặc gửi thất bại thường là bộ đếm tổng hợp. Chúng giúp đánh giá trạng thái chung của exporter, nhưng không phải bằng chứng riêng cho trace ID. Một exporter có `sent_spans` tăng vẫn có thể đã gửi thành công các trace khác trong khi trace đang điều tra bị filter trước đó.

Với backend có audit log hoặc request log, có thể đối chiếu thời điểm ghi, index hoặc trace ID nếu backend ghi nhận trường đó. Không phải storage nào cũng lưu trace ID trong log truy cập. Nếu backend không có bằng chứng theo từng ID, dùng query API làm xác nhận cuối cùng sau khi ingest/index hoàn tất.

## 9. Chặng 7: xác nhận trace có thể truy vấn bằng trace ID

Khi storage đã nhận dữ liệu, Query Service đọc trace theo trace ID. Đây là bước xác nhận trực tiếp nhất rằng trace đã đến nơi lưu trữ và có thể được người dùng tra cứu.

Trong Jaeger UI, mở chức năng tìm trace hoặc dán trace ID vào giao diện nếu phiên bản đang dùng hỗ trợ. Kiểm tra đúng môi trường, namespace, storage backend và time range. Nếu UI có chức năng mở trace trực tiếp theo ID, dùng ID đầy đủ gồm 32 ký tự hexadecimal.

Query API phổ biến của Jaeger cung cấp endpoint đọc trace theo ID:

```bash
curl -sS \
  http://localhost:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736
```

Đường dẫn và response schema cần đối chiếu với Query API của phiên bản Jaeger đang chạy và URL base path của triển khai. Nếu query service yêu cầu xác thực hoặc TLS, bổ sung header/chứng chỉ phù hợp. Không đưa token thật vào shell history hoặc log chia sẻ.

Khi nhận được trace, kiểm tra:

- Trace ID trong response khớp với ID đang điều tra.
- Các span dự kiến có mặt và có span ID riêng.
- Parent span ID thể hiện đúng quan hệ cha-con.
- Resource/service name xác định đúng các dịch vụ tham gia.
- Timestamp, status, attributes và events phù hợp với request thử.
- Có nhánh hoặc span nào thiếu so với luồng xử lý thực tế không.

Nếu Query API trả rỗng ngay sau khi gửi, chờ độ trễ ingest/index phù hợp rồi truy vấn lại với đúng storage và time range. Nếu trace ID vẫn không tìm thấy, quay lại các chặng trước để xác định điểm cuối cùng có bằng chứng.

## 10. Một bảng bằng chứng theo trace ID

Trong lúc điều tra, ghi lại trạng thái của từng chặng. Không đánh dấu một chặng là PASS chỉ dựa trên metric tổng hợp không gắn trace ID.

| Chặng | Bằng chứng tốt nhất | Điều cần kết luận |
|---|---|---|
| Ứng dụng | Log/instrumentation có trace ID và span ID | Span đã được tạo |
| SDK/sampler | Debug SDK hoặc exporter cho thấy span được chọn để export | Span không bị loại tại SDK |
| OTLP exporter | Log export thành công hoặc request thử được ghi nhận | Client đã gửi đến endpoint |
| OTLP receiver | Debug/log theo span hoặc trace ID tại receiver; metric accepted chỉ là hỗ trợ tổng hợp | Receiver đã nhận đúng span |
| Processor | Debug exporter tại vị trí sau processor hoặc log chẩn đoán tương ứng | Span còn tồn tại sau xử lý |
| Storage exporter | Log/backend evidence theo ID nếu có; metric sent/failed chỉ là tổng hợp | Exporter đã ghi hoặc backend đã nhận dữ liệu |
| Query/storage | Query API/UI trả trace theo đúng ID | Trace có thể đọc từ storage |

Có thể dùng bảng ghi chép sau cho một lần kiểm thử:

| Trường | Giá trị cần ghi |
|---|---|
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` |
| Request timestamp (UTC) | Thời điểm gửi request |
| Application/service | Service nhận request đầu tiên |
| SDK sampler | Tên sampler và quyết định |
| OTLP protocol/endpoint | gRPC hoặc HTTP, hostname, port, path nếu có |
| Receiver | Log hoặc bằng chứng nhận span |
| Processor | Danh sách processor và kết quả kiểm tra |
| Storage exporter | Log lỗi/thành công và metric trong cùng cửa sổ |
| Query result | Trace tìm thấy hay không, số span quan sát được |

## 11. Quy trình điều tra khi trace ID không tìm thấy

Thực hiện tuần tự và dừng tại chặng đầu tiên không có bằng chứng:

1. **Xác nhận request và trace ID.** Tạo một request có thể tái hiện, ghi lại thời gian UTC, service và trace ID từ context hoặc log.
2. **Xác nhận span đã tạo.** Kiểm tra instrumentation và span ID ở ứng dụng. Nếu không có span, điều tra code path, middleware và SDK initialization.
3. **Kiểm tra sampling.** Xác nhận quyết định sampler, parent context và batch processor của SDK.
4. **Kiểm tra export.** Đối chiếu endpoint, protocol, port, TLS, lỗi retry và queue của exporter.
5. **Kiểm tra receiver.** Xác nhận OTLP receiver hoạt động, Service trỏ đúng Pod và log/metric nhận dữ liệu.
6. **Kiểm tra processor.** Đọc filter, tail sampling, transform và các giới hạn có thể loại span.
7. **Kiểm tra storage exporter.** Xem log, retry, backend connectivity, quyền ghi và tình trạng storage.
8. **Truy vấn bằng trace ID.** Gọi Query API hoặc UI đúng môi trường, đúng backend và đợi độ trễ index hợp lý.
9. **Đối chiếu trace hoàn chỉnh.** Nếu tìm thấy nhưng thiếu span, so sánh trace ID, span ID, parent ID và timestamp để xác định nhánh bị đứt.

Nếu trace ID đã có ở ứng dụng nhưng không có ở exporter, tập trung vào sampler/SDK. Nếu exporter gửi nhưng receiver không có bằng chứng, kiểm tra network và endpoint. Nếu receiver nhận nhưng sau processor không còn span, xem filter/sampling. Nếu exporter ghi thành công nhưng query không thấy, kiểm tra backend đích, index, retention và Query Service đang đọc đúng storage hay không.

## 12. Phân biệt trace bị mất với trace bị chia thành nhiều ID

Một tình huống khác là trace vẫn có trong Jaeger nhưng bị tách thành nhiều trace ID. Điều này thường xảy ra khi context propagation bị đứt ở HTTP, message broker hoặc tác vụ bất đồng bộ. Dịch vụ phía sau tạo trace mới thay vì tiếp tục trace ID ban đầu.

Để xác minh:

- So sánh trace ID trong log của dịch vụ gọi và dịch vụ nhận.
- Kiểm tra header `traceparent` trước và sau proxy/gateway.
- Với message queue, xác nhận producer ghi trace context vào metadata và consumer extract lại.
- Kiểm tra code tạo span có dùng context hiện tại hay tạo root span độc lập.
- Xem span link nếu tác vụ bất đồng bộ được thiết kế là một công việc liên quan nhưng không phải quan hệ cha-con trực tiếp.

Nếu trace ID thay đổi, tìm trace mới theo thời gian, service và thuộc tính nghiệp vụ có thể dùng để đối chiếu. Không ghép hai trace bằng cách sửa trace ID thủ công; sửa như vậy làm sai quan hệ và nguồn gốc dữ liệu.

## 13. Những giới hạn khi kiểm chứng bằng metric

Metric của collector và exporter rất hữu ích để giám sát toàn pipeline, nhưng hầu hết là counter/gauge tổng hợp theo component, pipeline hoặc exporter. Chúng không phải hệ thống tra cứu theo trace ID.

Ví dụ:

- `receiver_accepted_spans` tăng cho biết receiver chấp nhận thêm span trong khoảng đo, nhưng không nói span nào.
- `receiver_refused_spans` tăng cho biết có span bị từ chối, nhưng cần log/label bổ sung để gắn với request cụ thể.
- `processor_dropped_spans` tăng cho biết processor loại một lượng span, nhưng không tự xác định trace ID.
- `exporter_sent_spans` tăng cho biết exporter gửi thành công một lượng span, nhưng không chứng minh trace cụ thể đã được gửi.
- `exporter_send_failed_spans` tăng cho biết có lỗi gửi; cần xem log và thời điểm để xác định ảnh hưởng đến request đang điều tra.

Tên metric và label thay đổi theo phiên bản Collector, Jaeger v2 distribution và cấu hình telemetry. Hãy kiểm tra metric thực tế đang được expose. Đừng suy ra chính xác số trace bị mất bằng cách trừ hai counter nếu chúng khác phạm vi, thời điểm, pipeline hoặc đơn vị.

## 14. Thực hành kiểm chứng end-to-end

Một bài kiểm thử có thể tái lập:

1. Chọn một service đã bật OpenTelemetry và có log correlation.
2. Xác nhận ứng dụng gửi OTLP đến Jaeger v2 receiver và sampling policy cho phép trace thử.
3. Gửi một request với traceparent riêng:

   ```bash
   curl -i \
     -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
     http://localhost:8080/orders/42
   ```

4. Tìm trace ID `4bf92f3577b34da6a3ce929d0e0e4736` trong log của ứng dụng và ghi lại span ID.
5. Kiểm tra log exporter và OTLP receiver tại đúng thời điểm gửi request.
6. Nếu cần, bật debug exporter tạm thời sau processor để xác nhận trace ID còn trong pipeline.
7. Kiểm tra log/metric của storage exporter và trạng thái backend.
8. Truy vấn `GET /api/traces/{traceID}` hoặc mở trace trong Jaeger UI.
9. Đối chiếu số span, service, quan hệ cha-con và timestamp với luồng request thực tế.
10. Tắt debug output sau khi hoàn tất và lưu lại các bằng chứng cần thiết mà không lưu dữ liệu nhạy cảm.

Khi lặp lại thử nghiệm, dùng trace ID mới để tránh nhầm kết quả cũ với request hiện tại. Nếu môi trường có tail sampling, chờ đủ decision wait time và độ trễ ingest trước khi kết luận trace bị mất.

## 15. Nguyên tắc cần nhớ

- Dùng trace ID làm khóa đối chiếu xuyên suốt; span ID là định danh riêng cho từng thao tác.
- Xác nhận span được tạo và được sampler chọn trước khi kiểm tra receiver.
- Kiểm tra endpoint/protocol của OTLP exporter và receiver phải khớp.
- Metric accepted, dropped hoặc sent chủ yếu là số liệu tổng hợp; không dùng riêng chúng làm bằng chứng cho một trace ID.
- Dùng log theo span, debug exporter hoặc truy vấn storage để có bằng chứng theo ID.
- Kiểm tra từng processor vì filter và sampling có thể loại toàn bộ hoặc một phần span.
- Exporter thành công và receiver chấp nhận chưa đủ; Query API trả trace theo ID mới xác nhận dữ liệu có thể đọc.
- Nếu các dịch vụ có trace ID khác nhau, kiểm tra context propagation trước khi kết luận span bị mất.
- Giới hạn debug logging và bảo vệ trace data vì span attributes có thể chứa thông tin nhạy cảm.

Kiểm chứng trace ID theo từng chặng giúp biến một kết quả tìm kiếm rỗng thành một quy trình điều tra có bằng chứng. Bắt đầu từ span ở ứng dụng, theo dõi quyết định sampling và OTLP export, kiểm tra receiver cùng processor, xác nhận storage exporter, rồi truy vấn bằng đúng trace ID. Khi mỗi chặng được xác minh độc lập, nhóm vận hành có thể xác định điểm cuối cùng dữ liệu còn tồn tại và xử lý đúng nguyên nhân trong pipeline Jaeger v2.
