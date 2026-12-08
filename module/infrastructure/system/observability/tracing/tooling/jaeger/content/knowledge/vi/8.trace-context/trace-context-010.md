# Đối chiếu cờ lấy mẫu giữa các dịch vụ trong cùng luồng yêu cầu

Một request trong hệ thống phân tán có thể đi qua API gateway, nhiều dịch vụ và các dependency bên ngoài. Mỗi dịch vụ tạo span riêng, nhưng các span chỉ tạo thành một trace đầy đủ khi trace context được truyền tiếp và các dịch vụ thống nhất cách xử lý sampling. Nếu dịch vụ đầu tiên chọn lấy mẫu còn dịch vụ kế tiếp tự ý bỏ mẫu, Jaeger có thể chỉ hiển thị một phần hành trình. Ngược lại, nếu mỗi dịch vụ tự quyết định độc lập, một trace có thể chứa span rời rạc hoặc tạo ra lượng telemetry không nhất quán.

OpenTelemetry sử dụng W3C Trace Context để truyền trace ID, parent span ID và trace flags giữa các dịch vụ. Cờ `sampled` trong `traceparent` cho biết ngữ cảnh truy vết đang được đánh dấu lấy mẫu. Jaeger v2 nhận trace qua OTLP và hiển thị những span được pipeline chuyển đến storage. Vì vậy, việc hiểu cờ lấy mẫu, parent-based sampler và điểm quyết định sampling là nền tảng để giữ trace nhất quán xuyên dịch vụ và chẩn đoán span bị thiếu.

## 1. Sampling quyết định điều gì?

Sampling là quá trình chọn những trace hoặc span được ghi nhận và xuất đi. Một hệ thống có thể tạo ra hàng nghìn hoặc hàng triệu request; giữ mọi span có thể làm tăng đáng kể băng thông, CPU, bộ nhớ và dung lượng storage. Sampling giúp kiểm soát chi phí, nhưng nếu cấu hình thiếu nhất quán có thể làm mất ngữ cảnh cần thiết khi điều tra.

Trong OpenTelemetry, sampler được gọi khi span được tạo và đưa ra một sampling result. Các kết quả quan trọng gồm:

- **DROP:** không ghi span để xuất; span không được gửi qua exporter.
- **RECORD_ONLY:** ghi nhận span trong tiến trình nhưng không đánh dấu sampled để xuất như một span được chọn.
- **RECORD_AND_SAMPLE:** ghi nhận span và đánh dấu sampled; span đủ điều kiện đi qua các span processor/exporter theo cấu hình SDK.

Đối với hệ thống phân tán, sampling không chỉ là quyết định cục bộ của một service. Quyết định tại điểm bắt đầu trace cần được truyền sang các service tiếp theo để chúng biết nên tiếp tục ghi và xuất span hay không.

## 2. Cờ sampled trong W3C Trace Context

W3C Trace Context thường truyền ngữ cảnh qua header `traceparent`. Cấu trúc phổ biến:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Header gồm bốn phần:

| Phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Version | `00` | Phiên bản định dạng Trace Context |
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` | Định danh trace xuyên các dịch vụ |
| Parent ID | `00f067aa0ba902b7` | Span ID của ngữ cảnh cha được truyền từ hop trước |
| Trace flags | `01` | Byte cờ; bit thấp nhất biểu thị trạng thái sampled |

Bit thấp nhất của trace flags là cờ sampled:

- `01`: bit sampled được bật.
- `00`: bit sampled không được bật.

Ví dụ trên có flags `01`, nghĩa là ngữ cảnh được đánh dấu sampled. Nếu flags là `00`, ngữ cảnh không được đánh dấu sampled. Các bit còn lại được dành cho định nghĩa của chuẩn; không nên tự gán ý nghĩa riêng hoặc thay đổi chúng tùy tiện.

Cờ sampled là thông tin propagation để các thành phần thống nhất cách xử lý trace. Nó không phải bằng chứng rằng span đã được ghi bền vững vào Jaeger storage. Span vẫn có thể bị lỗi export, bị processor loại bỏ, bị storage từ chối hoặc hết retention. Tương tự, một trace không xuất hiện trong Jaeger không tự động chứng minh sampled bit đã bằng `00`; cần kiểm tra toàn bộ pipeline.

## 3. Cờ được truyền tiếp như thế nào?

Giả sử request bắt đầu ở `frontend` rồi gọi `order-service`, sau đó gọi `payment-service`. Khi frontend tạo root span, sampler quyết định có lấy mẫu trace hay không. Instrumentation inject context vào request đi ra, thường qua `traceparent`.

Ở mỗi hop:

1. Dịch vụ nhận request extract `traceparent` và các trường context liên quan.
2. SDK tạo server span mới trong cùng trace, dùng span ID từ xa làm parent.
3. Sampler của dịch vụ áp dụng chính sách dựa trên parent context hoặc cấu hình riêng.
4. Khi gọi dịch vụ tiếp theo, client instrumentation inject `traceparent` mới: trace ID giữ nguyên, parent ID được thay bằng span ID hiện tại và trace flags phản ánh sampling context.

Ví dụ khi trace được chọn lấy mẫu:

```text
frontend tạo root span
  trace_id = T
  span_id  = A
  sampled  = true
       |
       | traceparent: ...-T-A-01
       v
order-service tạo server span B (parent=A)
  trace_id = T
  span_id  = B
  sampled  = true
       |
       | traceparent: ...-T-B-01
       v
payment-service tạo server span C (parent=B)
  trace_id = T
  span_id  = C
  sampled  = true
```

Trace ID được giữ nguyên qua các dịch vụ; parent span ID thay đổi theo span đang gọi. Nếu tất cả dịch vụ tuân theo cùng sampling context, các span được chọn sẽ có cơ hội tạo thành một trace liên tục trong Jaeger.

## 4. Parent-based sampler giữ quyết định của trace

Parent-based sampler sử dụng sampling decision từ parent span context khi context đó tồn tại. Với root span không có parent, sampler gốc được cấu hình để đưa ra quyết định ban đầu. Cách này giúp các service downstream kế thừa quyết định của trace thay vì tự chọn một tỷ lệ độc lập.

Một cấu hình phổ biến là parent-based với root sampler `traceidratio`. Ví dụ, root sampler chọn khoảng 10% trace dựa trên trace ID; các span con tiếp tục theo quyết định được truyền trong context.

```bash
export OTEL_TRACES_SAMPLER="parentbased_traceidratio"
export OTEL_TRACES_SAMPLER_ARG="0.10"
```

Tên sampler và biến môi trường trên được hỗ trợ bởi nhiều OpenTelemetry SDK, nhưng cần kiểm tra phiên bản SDK hoặc Java agent cụ thể. Một số SDK cấu hình sampler bằng code hoặc property khác. Giá trị `0.10` là tỷ lệ minh họa, không phải khuyến nghị cố định cho mọi tải.

Parent-based sampling giúp tránh tình trạng mỗi dịch vụ đưa ra quyết định ngẫu nhiên khác nhau cho cùng trace. Nếu parent context được đánh dấu sampled, span con tiếp tục theo nhánh sampled; nếu parent không sampled, span con kế thừa nhánh không sampled theo cấu hình parent-based tương ứng.

## 5. Điều gì xảy ra khi các dịch vụ dùng sampler khác nhau?

Nếu một service bỏ qua parent context và tự áp dụng sampler riêng, trace có thể bị chia cắt. Ví dụ:

```text
gateway: sampled=true
  |
  | traceparent ...-01
  v
order-service: sampled=false (sampler độc lập)
  |
  | traceparent ...-00
  v
payment-service: sampled=false (parent-based)
```

Trong tình huống này, gateway có thể export span, còn order-service và payment-service không export span. Jaeger chỉ thấy phần đầu trace. Nếu một service downstream lại dùng `always_on` trong khi parent không sampled, nó có thể export span đơn lẻ không đồng bộ với phần còn lại.

Các dấu hiệu cấu hình không nhất quán gồm:

- Mỗi service đặt tỷ lệ sampling khác nhau mà không dùng parent-based policy.
- Một số service dùng `always_on`, service khác dùng `always_off` hoặc `traceidratio` độc lập.
- Gateway hoặc proxy xóa hay ghi đè `traceparent`.
- Một framework tạo context mới thay vì tiếp tục context nhận được.
- Ứng dụng tạo root span mới cho từng hop do thiếu propagation.

Khi cần sampling nhất quán, hãy thống nhất sampler gốc và dùng parent-based sampler cho các service tham gia trace. Đừng chỉ so sánh tỷ lệ phần trăm; cần xác minh trace flags thực sự được truyền và giữ qua từng ranh giới giao tiếp.

## 6. Head sampling và ảnh hưởng đến các dịch vụ downstream

Head sampling quyết định ngay khi root span bắt đầu, trước khi biết toàn bộ kết quả của request. Các sampler như `traceidratio` có thể giảm lượng span phải xử lý ngay từ SDK. Khi dùng parent-based, các span con kế thừa quyết định của root.

Ưu điểm của head sampling:

- Giảm băng thông và tài nguyên ngay từ ứng dụng.
- Không cần chờ đủ trace mới ra quyết định.
- Có thể truyền quyết định sampled qua `traceparent` để các service giữ tính nhất quán.

Giới hạn của head sampling là không thể biết request có lỗi hoặc chậm ở cuối hành trình khi quyết định được đưa ra ở đầu. Một request được đánh giá là bình thường lúc bắt đầu có thể trở thành lỗi ở service downstream, nhưng trace đã bị bỏ từ đầu.

Nếu các dịch vụ tự dùng tỷ lệ độc lập, khả năng giữ toàn bộ trace sẽ giảm. Ví dụ, gateway lấy mẫu 10%, service A lấy mẫu 20% độc lập và service B lấy mẫu 5% độc lập. Mỗi nơi có thể export những span không cùng quyết định; trace cuối cùng không còn phản ánh đầy đủ một request.

## 7. Tail sampling và yêu cầu thu thập span xuyên dịch vụ

Tail sampling trì hoãn quyết định cho đến khi Collector nhận đủ một phần dữ liệu trace. Chính sách có thể chọn trace dựa trên status lỗi, thời lượng, thuộc tính hoặc service. Cách này hữu ích khi muốn giữ lại trace lỗi/chậm dù tỷ lệ tổng thể thấp.

Để tail sampler quyết định đúng, các span cần đến được Collector. Nếu SDK head sampling đã DROP trace ở service đầu tiên, Collector không thể khôi phục span đã bị loại bỏ. Vì vậy, kiến trúc tail sampling thường cấu hình SDK/agent gửi đủ trace đến Collector, sau đó Collector mới chọn trace được xuất đến storage.

Ví dụ pipeline minh họa:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
  batch:
    timeout: 1s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
```

Đây là cấu hình minh họa cho OpenTelemetry Collector; exporter và storage extension phải được khai báo theo Jaeger v2 distribution đang triển khai. Các giới hạn `num_traces`, thời gian chờ và tốc độ trace mới cần được tính theo bộ nhớ, tải và thời gian hoàn tất request thực tế.

Khi chạy nhiều Collector replica với tail sampling, cần bảo đảm span của cùng trace đến cùng sampler. Nếu các span của một trace bị phân tán giữa nhiều replica, mỗi sampler chỉ thấy một phần trace và có thể đưa ra quyết định thiếu thông tin. Thường cần định tuyến theo trace ID hoặc cơ chế load balancing có tính nhất quán trước tail sampler.

Lưu ý: tail sampling ở Collector và sampled flag trong `traceparent` là hai khái niệm liên quan nhưng không đồng nhất. SDK có thể đánh dấu span sampled để gửi chúng đến Collector; Collector sau đó mới quyết định giữ trace trong storage hay loại bỏ. Nếu muốn tail sampler nhận đủ dữ liệu, đừng để một head sampler upstream loại bỏ span trước khi chúng đến Collector.

## 8. Sampling decision không đồng nghĩa với lưu trữ thành công

Trace flags chỉ truyền trạng thái sampling trong context. Sau khi SDK chọn một span, dữ liệu vẫn đi qua nhiều bước:

```mermaid
flowchart LR
    A[SDK sampler] --> B[Span processor và exporter]
    B --> C[OTLP receiver]
    C --> D[Collector processors]
    D --> E[Jaeger storage exporter]
    E --> F[(Storage)]
    F --> G[Jaeger Query/UI]
```

Một span được sampled vẫn có thể không xuất hiện nếu:

- SDK exporter gặp timeout hoặc lỗi kết nối.
- Queue đầy hoặc tiến trình bị dừng trước khi flush.
- Collector receiver không nhận được request.
- Processor filter, tail sampler hoặc memory limiter loại bỏ dữ liệu.
- Exporter ghi storage thất bại.
- Storage hết dung lượng, từ chối ghi hoặc áp dụng retention.
- Jaeger Query tìm sai backend hoặc sai khoảng thời gian.

Vì vậy, khi thấy `traceparent` có sampled flag `01`, chỉ có thể kết luận context đang được đánh dấu sampled. Muốn xác nhận trace có trong Jaeger, cần kiểm tra exporter, receiver, processor, storage và query.

## 9. Kiểm tra cờ lấy mẫu qua từng dịch vụ

Khi điều tra trace thiếu span, hãy thu thập context tại mỗi ranh giới:

1. Ghi nhận `trace_id`, span ID hiện tại và trace flags tại service nguồn.
2. Xác nhận outbound request có `traceparent` chứa cùng trace ID, parent ID mới và flags mong đợi.
3. Kiểm tra proxy/gateway có giữ nguyên header hoặc thực hiện propagation đúng chuẩn không.
4. Ở service nhận, xác nhận instrumentation extract context trước khi tạo server span.
5. Kiểm tra sampler của service nhận có kế thừa parent decision hay tự quyết định độc lập.
6. Xác nhận exporter có gửi span và Collector có nhận được.
7. Đối chiếu span đã nhận với kết quả sampling/filter ở Collector và dữ liệu trong Jaeger.

Không nên ghi toàn bộ header hoặc baggage vào log production nếu chúng có thể chứa dữ liệu nhạy cảm. Khi chẩn đoán, chỉ ghi các trường cần thiết như trace ID, parent ID, sampled bit và service name theo chính sách bảo mật.

Ví dụ header trước và sau một hop:

```text
Inbound:
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

Outbound:
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-7a1c9d2e3f4b5a60-01
```

Trace ID và sampled flag được giữ; parent ID đổi thành span ID của span hiện tại. Nếu outbound flags đổi từ `01` sang `00`, hãy tìm sampler hoặc middleware đã tạo quyết định đó. Nếu trace ID thay đổi, kiểm tra context extraction/injection và việc tạo root span ngoài ý muốn.

## 10. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Gateway có trace nhưng service downstream không có span | Downstream dùng sampler độc lập hoặc parent không được extract | Kiểm tra `traceparent`, parent-based sampler và instrumentation |
| Trace chỉ có span của một vài service | Sampling không nhất quán, proxy xóa context hoặc exporter lỗi | Đối chiếu flags qua từng hop và exporter logs |
| Một service có span rời rạc không có root | Service dùng `always_on` dù parent không sampled hoặc context bị mất | Kiểm tra parent ID, trace ID và sampler policy |
| Tất cả service đánh dấu sampled nhưng Jaeger không có trace | Lỗi export, Collector, storage hoặc query | Kiểm tra pipeline sau SDK sampler |
| Trace lỗi không được giữ lại | Head sampling đã bỏ trace trước khi biết lỗi | Xem xét tail sampling và đảm bảo Collector nhận đủ span |
| Tail sampler không giữ trace lỗi dù có span ERROR | Span lỗi chưa đến sampler, trace bị chia replica hoặc decision wait quá ngắn | Kiểm tra routing theo trace ID, latency và processor metrics |
| Trace ID đổi giữa các service | Context propagation bị đứt hoặc ứng dụng tạo trace mới | Kiểm tra extract/inject, proxy headers và SDK provider |
| Downstream luôn bỏ trace có sampled=false | Parent-based sampler đang kế thừa quyết định upstream | Xác định chính sách gốc và lý do upstream không chọn trace |

## 11. Thực hành tốt

- Dùng W3C Trace Context nhất quán giữa các dịch vụ và không để proxy xóa `traceparent`.
- Chọn sampler gốc tại điểm bắt đầu trace; dùng parent-based sampler cho các service downstream nếu muốn kế thừa quyết định.
- Không cấu hình mỗi service một tỷ lệ sampling độc lập mà không hiểu tác động đến tính toàn vẹn của trace.
- Xác minh trace ID được giữ nguyên và parent span ID thay đổi đúng qua từng hop.
- Hiểu sampled bit là trạng thái propagation, không phải xác nhận dữ liệu đã được ghi vào Jaeger.
- Nếu dùng head sampling, cân bằng chi phí với khả năng giữ trace lỗi hoặc chậm.
- Nếu dùng tail sampling, bảo đảm các span đến Collector trước khi bị head sampling loại bỏ và định tuyến cùng trace đến cùng sampler.
- Theo dõi số span được tạo, sampled, export, nhận, drop và lưu; đặt cảnh báo cho queue, exporter error và dropped spans.
- Giữ `tracestate` theo quy tắc của W3C và vendor; không dùng `tracestate` thay cho sampled bit.
- Không đưa thông tin bí mật vào trace context hoặc baggage; giới hạn dữ liệu chẩn đoán trong log.
- Kiểm thử sampling xuyên nhiều service bằng một request đã biết trace ID trước khi triển khai policy mới.

## 12. Tóm tắt

W3C `traceparent` truyền trace ID, parent span ID và trace flags. Bit thấp nhất của flags là sampled bit: `01` biểu thị context được đánh dấu sampled, `00` là không được đánh dấu sampled. Parent-based sampler giúp các dịch vụ downstream kế thừa quyết định của parent, giữ các span trong cùng request nhất quán hơn.

Head sampling quyết định sớm ở SDK; tail sampling chờ Collector nhận span rồi mới chọn trace theo lỗi, độ trễ hoặc thuộc tính. Muốn tail sampling hiệu quả, các span phải đến được Collector và được định tuyến về cùng sampler. Sampled flag không chứng minh dữ liệu đã được lưu; trace vẫn có thể bị lỗi export, processor, storage hoặc query. Khi điều tra, hãy theo dõi trace ID và sampled bit qua từng hop, rồi kiểm tra toàn bộ đường đi từ SDK đến Jaeger storage.
