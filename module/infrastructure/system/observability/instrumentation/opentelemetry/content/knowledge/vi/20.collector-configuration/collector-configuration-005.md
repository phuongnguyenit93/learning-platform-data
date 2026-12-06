# Processor và thứ tự xử lý trong mỗi pipeline

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả đường đi của telemetry qua receiver, processor và exporter trong OpenTelemetry Collector.
- Đọc cấu hình service.pipelines và xác định thứ tự processor thực thi.
- Chọn processor theo mục tiêu bảo vệ tài nguyên, chuẩn hóa resource, sửa attributes, lọc dữ liệu, sampling và batching.
- Giải thích vì sao memory_limiter thường đứng đầu và batch thường đứng cuối pipeline.
- Đặt tail_sampling ở vị trí phù hợp để quyết định trên dữ liệu trace đã được gom theo trace ID.
- Tách pipeline traces, metrics và logs theo khả năng của từng processor.
- Dự đoán ảnh hưởng khi đổi thứ tự processor đến dữ liệu, chi phí và kết quả export.
- Kiểm tra cấu hình và chẩn đoán trường hợp telemetry bị sửa đổi hoặc loại bỏ ngoài dự kiến.

## 1. Pipeline của OpenTelemetry Collector

OpenTelemetry Collector nhận telemetry, xử lý theo chuỗi processor rồi chuyển dữ liệu đến exporter. Một pipeline được tạo từ ba nhóm thành phần:

- **Receiver:** tiếp nhận telemetry từ ứng dụng hoặc hệ thống khác, ví dụ OTLP receiver nhận traces, metrics và logs.
- **Processor:** xử lý telemetry trong Collector, ví dụ giới hạn bộ nhớ, bổ sung resource attributes, xóa dữ liệu nhạy cảm, lọc hoặc sampling.
- **Exporter:** gửi telemetry đến backend hoặc một đích tiếp theo, ví dụ OTLP exporter.

Đường đi cơ bản:

~~~text
Ứng dụng Java / Spring Boot
          |
          | OTLP
          v
      Receiver
          |
          v
      Processor 1
          |
          v
      Processor 2
          |
          v
      Processor 3
          |
          v
       Exporter
          |
          v
    Telemetry backend
~~~

Collector không tự chạy mọi component chỉ vì component được khai báo ở cấp cao nhất của file YAML. Receiver, processor và exporter phải được bật trong service.pipelines. Danh sách processor trong pipeline xác định thứ tự xử lý dữ liệu.

## 2. Cấu trúc cấu hình pipeline

Ví dụ tối giản:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Đây là cấu hình minh họa cho môi trường thử nghiệm. tls.insecure: true bỏ kiểm tra TLS và không phù hợp để gửi telemetry qua mạng không tin cậy; production cần cấu hình TLS và xác thực theo backend.

Trong cấu hình trên:

- otlp là receiver ID.
- memory_limiter và batch là processor ID.
- otlp/backend là exporter ID, trong đó otlp là loại component và backend là tên instance.
- Mỗi pipeline liệt kê receiver, processor và exporter được dùng cho tín hiệu đó.

Một component khai báo ở đầu file nhưng không được tham chiếu trong pipeline sẽ không tham gia đường xử lý của pipeline đó. Tương tự, thêm processor vào một pipeline không tự động thêm nó vào các pipeline còn lại.

## 3. Thứ tự trong danh sách processor là thứ tự thực thi

Collector chuyển dữ liệu qua các processor theo đúng thứ tự được liệt kê trong service.pipelines.<signal>.processors. Đầu ra của processor trước trở thành đầu vào của processor tiếp theo.

Ví dụ:

~~~yaml
processors: [memory_limiter, resource/environment, attributes/redact, batch]
~~~

Nghĩa là:

1. memory_limiter kiểm soát áp lực bộ nhớ và có thể từ chối dữ liệu khi vượt ngưỡng.
2. resource/environment bổ sung hoặc cập nhật resource attributes.
3. attributes/redact xóa những span, datapoint hoặc log attributes được chỉ định.
4. batch gom dữ liệu trước khi chuyển đến exporter.

Đổi thứ tự có thể làm thay đổi kết quả. Nếu lọc trước khi bổ sung một attribute dùng làm điều kiện lọc, processor lọc sẽ không nhìn thấy attribute đó. Nếu batching trước một processor cần đánh giá từng trace hoặc từng record, processor sau có thể nhận dữ liệu theo nhịp và nhóm khác với dự kiến.

Thứ tự phải phản ánh quan hệ phụ thuộc giữa các bước, không chỉ là cách sắp xếp cho dễ đọc.

## 4. Processor chỉ hoạt động với các tín hiệu được hỗ trợ

OpenTelemetry Collector có pipeline riêng cho traces, metrics và logs. Một processor có thể hỗ trợ một hoặc nhiều tín hiệu; không phải processor nào cũng dùng được trong cả ba loại pipeline.

| Tín hiệu | Dữ liệu được xử lý | Ví dụ mục tiêu |
|---|---|---|
| Traces | ResourceSpans, ScopeSpans và spans | Bổ sung resource, lọc span, tail sampling |
| Metrics | ResourceMetrics, ScopeMetrics và datapoints | Chuẩn hóa resource, lọc metric, điều chỉnh attributes |
| Logs | ResourceLogs, ScopeLogs và log records | Bổ sung resource, xóa trường nhạy cảm, lọc log |

Trước khi thêm processor vào pipeline, kiểm tra tài liệu của component và phiên bản Collector đang triển khai để xác nhận tín hiệu được hỗ trợ. Nếu một processor không hỗ trợ loại pipeline đó, Collector có thể từ chối cấu hình khi khởi động.

Không suy luận rằng processor có tên chung như attributes hoặc resource sẽ có cùng hành vi trên mọi tín hiệu. Cấu hình actions và đường dữ liệu có thể khác nhau theo loại telemetry.

## 5. Đặt memory_limiter ở đầu pipeline

memory_limiter bảo vệ Collector khi mức sử dụng bộ nhớ tiến gần giới hạn đã cấu hình. Processor kiểm tra bộ nhớ theo chu kỳ và có thể từ chối dữ liệu mới khi vượt ngưỡng để giảm nguy cơ tiến trình bị hệ điều hành kết thúc do hết bộ nhớ.

Ví dụ:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128
~~~

Thông thường, memory_limiter nên đứng đầu pipeline:

~~~yaml
processors: [memory_limiter, resource/environment, batch]
~~~

Đặt processor này sớm giúp Collector kiểm soát dữ liệu trước khi các bước tiếp theo thực hiện thêm biến đổi, tạo cấu trúc trung gian hoặc giữ dữ liệu trong bộ đệm. Nếu đặt quá muộn, các processor trước nó đã có thể tiêu thụ thêm bộ nhớ trong lúc Collector đang chịu áp lực.

Các tham số cần được chọn theo giới hạn bộ nhớ container hoặc host:

- limit_mib: ngưỡng bộ nhớ mà Collector cần giữ dưới mức cấu hình.
- spike_limit_mib: khoảng dự phòng cho đột biến bộ nhớ.
- check_interval: chu kỳ kiểm tra bộ nhớ.

Không đặt limit_mib cao hơn giới hạn container rồi kỳ vọng processor ngăn được OOM. Cần chừa bộ nhớ cho runtime, exporter, queue và các thành phần khác. Giá trị phù hợp phải được kiểm tra bằng tải thực tế.

Khi memory limiter từ chối dữ liệu, upstream có thể nhận lỗi tạm thời và áp dụng retry/backpressure theo khả năng của receiver. Nếu áp lực kéo dài, dữ liệu vẫn có thể bị mất khi queue đầy hoặc hết thời gian retry. Memory limiter là cơ chế bảo vệ tài nguyên, không phải kho đệm bảo đảm giao nhận.

## 6. Resource processor: chuẩn hóa nguồn telemetry

Resource attributes mô tả dịch vụ hoặc thực thể tạo telemetry. resource processor có thể thêm, cập nhật, xóa hoặc hash resource attributes theo cấu hình.

Ví dụ:

~~~yaml
processors:
  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: service.namespace
        value: commerce
        action: upsert
~~~

Pipeline:

~~~yaml
processors: [memory_limiter, resource/environment, batch]
~~~

upsert thêm attribute nếu chưa có hoặc thay giá trị hiện có. Nếu muốn giữ giá trị do ứng dụng gửi, cân nhắc insert, chỉ thêm khi khóa chưa tồn tại. Nếu muốn xóa khóa, dùng action tương ứng được processor hỗ trợ.

Resource attributes có thể giúp thống nhất cách nhóm telemetry từ nhiều ứng dụng Java/Spring Boot, ví dụ theo namespace, môi trường triển khai hoặc cluster. Không dùng resource processor để ghi request ID, user ID hoặc order ID vì những giá trị đó thay đổi theo từng thao tác và không mô tả resource ở cấp dịch vụ.

Nếu cùng một resource attribute đã được SDK đặt, hãy quyết định Collector có quyền chuẩn hóa hoặc ghi đè nó hay không. Việc ghi đè service.name thiếu chủ đích có thể làm nhiều service bị gộp thành một tên trong backend.

## 7. Attributes processor: sửa thuộc tính của telemetry

attributes processor làm việc với attributes của span, metric datapoint hoặc log record tùy tín hiệu. Nó có thể thêm, cập nhật, xóa, hash, trích xuất hoặc chuyển đổi một số giá trị theo các action được hỗ trợ.

Ví dụ xóa trường không được phép gửi ra ngoài:

~~~yaml
processors:
  attributes/redact:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
~~~

Đưa bước xóa dữ liệu nhạy cảm trước batch và trước exporter:

~~~yaml
processors: [memory_limiter, attributes/redact, batch]
~~~

Nếu dữ liệu nhạy cảm đã được gửi qua exporter trước khi bị xóa ở pipeline khác, việc xóa ở một nhánh sau không thu hồi dữ liệu đã gửi. Vì vậy, hãy kiểm tra mọi đường pipeline và mọi exporter nhận cùng telemetry.

Attributes processor chỉ xử lý các khóa và phạm vi được cấu hình. Nó không tự phát hiện mọi secret hoặc dữ liệu cá nhân. Hãy kết hợp chính sách thu thập ở ứng dụng, allowlist/denylist rõ ràng và kiểm tra payload ở môi trường thử nghiệm.

## 8. Filter processor: loại dữ liệu không cần thiết

Filter processor có thể loại spans, metric datapoints, metrics hoặc log records theo điều kiện. Nó giúp giảm dữ liệu không có giá trị vận hành, chẳng hạn health check thành công có lưu lượng rất lớn.

Ví dụ minh họa lọc span health check theo route:

~~~yaml
processors:
  filter/drop_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
~~~

Đưa filter sau processor bổ sung hoặc chuẩn hóa attribute nếu điều kiện lọc phụ thuộc vào giá trị do bước trước tạo ra:

~~~yaml
processors: [memory_limiter, resource/environment, filter/drop_health, batch]
~~~

Điều kiện lọc phải được kiểm thử với telemetry thực tế. Nếu route được biểu diễn bằng thuộc tính khác hoặc không có trong span, điều kiện có thể không khớp như dự kiến. error_mode quyết định cách filter xử lý lỗi khi đánh giá biểu thức; chọn chế độ theo yêu cầu an toàn dữ liệu và hành vi của phiên bản Collector.

Filter làm mất dữ liệu bị loại khỏi pipeline đó. Không dùng filter để che lỗi vận hành quan trọng hoặc loại toàn bộ span con khiến trace mất quan hệ. Với trace cần tail sampling, hãy cân nhắc tác động của filter trước khi sampler nhìn thấy đầy đủ các span.

## 9. Transform processor: chuẩn hóa dữ liệu theo điều kiện

Transform processor dùng OpenTelemetry Transformation Language (OTTL) để thay đổi telemetry theo biểu thức. Nó có thể hỗ trợ các thao tác phức tạp hơn so với một danh sách actions cố định.

Ví dụ minh họa cập nhật thuộc tính span:

~~~yaml
processors:
  transform/normalize:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - 'set(attributes["deployment.tier"], "backend")'
~~~

Trong cấu hình pipeline, transform cần đứng trước processor phụ thuộc vào attribute mới:

~~~yaml
processors: [memory_limiter, transform/normalize, filter/drop_health, batch]
~~~

OTTL có cú pháp và context riêng cho traces, metrics và logs. Không sao chép một statement của span vào metric datapoint hoặc log record mà chưa đổi context và kiểm tra hàm được hỗ trợ.

Transform mạnh nhưng có thể làm thay đổi semantics của telemetry. Trước khi áp dụng, xác định rõ:

- Khóa nào được thêm, đổi tên hoặc xóa.
- Giá trị nào có thể bị ghi đè.
- Statement áp dụng ở cấp resource, span, datapoint hay log record.
- Điều gì xảy ra khi biểu thức lỗi.
- Processor sau có dựa vào trường bị biến đổi không.

## 10. Batch processor thường đứng cuối

batch processor gom telemetry thành batch theo kích thước hoặc thời gian để giảm số lần gọi exporter và cải thiện hiệu quả truyền dữ liệu.

Ví dụ:

~~~yaml
processors:
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048
~~~

Ý nghĩa:

- timeout: thời gian tối đa chờ trước khi gửi batch theo cơ chế timeout.
- send_batch_size: ngưỡng kích hoạt gửi batch; đây không nhất thiết là giới hạn cứng.
- send_batch_max_size: giới hạn kích thước batch tối đa khi được cấu hình.

batch thường được đặt cuối danh sách processor để dữ liệu được chuẩn hóa, lọc và sampling trước khi gom để export:

~~~yaml
processors: [memory_limiter, resource/environment, attributes/redact, batch]
~~~

Nếu đặt batch trước transform hoặc filter, processor sau vẫn có thể xử lý dữ liệu nhưng nhận dữ liệu đã được gom và trì hoãn theo nhịp batch. Điều này có thể làm chậm phản hồi của các processor cần quyết định theo từng trace hoặc làm tăng độ trễ trước khi dữ liệu được xử lý tiếp.

Batching không tự giảm số lượng datapoint hoặc span theo ý nghĩa nghiệp vụ. Nó chủ yếu gom dữ liệu để truyền hiệu quả hơn. Đừng nhầm send_batch_size với giới hạn tổng số telemetry mà Collector có thể giữ trong queue.

## 11. Tail sampling và vị trí trong pipeline traces

Tail sampling quyết định giữ hay loại trace sau khi Collector đã nhận các span cần thiết để đánh giá. Khác head sampling ở SDK, tail sampler cần gom span theo trace ID và chờ một khoảng thời gian để có thể đánh giá trace dựa trên trạng thái hoặc latency.

Ví dụ cấu hình:

~~~yaml
processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
~~~

Trong pipeline traces, tail sampling thường được đặt sau memory_limiter và trước batch:

~~~yaml
processors: [memory_limiter, resource/environment, tail_sampling, batch]
~~~

Các điểm cần lưu ý:

- decision_wait là khoảng chờ để nhận thêm span trước khi đưa ra quyết định.
- num_traces và expected_new_traces_per_sec cần được chọn theo lưu lượng và bộ nhớ.
- Các policy cần phản ánh mục tiêu giữ trace, ví dụ trace có lỗi hoặc vượt ngưỡng latency.
- Các thuộc tính dùng trong policy phải tồn tại trước khi tail sampler đánh giá.
- Filter trước tail sampling có thể loại span mà policy cần xem; hãy đánh giá liệu trace còn đủ thông tin để ra quyết định.

Trong Collector phân tán, các span của cùng một trace phải đến cùng tail-sampling instance để quyết định dựa trên đủ dữ liệu. Chỉ đặt tail_sampling trong pipeline là chưa đủ nếu load balancer phân tán span của một trace sang nhiều Collector khác nhau. Cần thiết kế routing theo trace ID hoặc kiến trúc phù hợp.

Không đặt batch trước tail sampler theo cấu hình thông thường. Tail sampler cần nhận span liên tục để gom theo trace và quản lý thời điểm quyết định; batching nên thực hiện sau khi trace đã được giữ hoặc loại.

## 12. Thứ tự processor theo từng mục tiêu

Một số thứ tự thường dùng:

| Mục tiêu | Thứ tự gợi ý | Lý do |
|---|---|---|
| Bảo vệ bộ nhớ và export cơ bản | memory_limiter, batch | Kiểm soát bộ nhớ sớm, gom dữ liệu trước export |
| Chuẩn hóa resource | memory_limiter, resource, batch | Bổ sung resource trước khi export |
| Xóa dữ liệu nhạy cảm | memory_limiter, attributes, batch | Loại thuộc tính trước khi gửi đi |
| Lọc theo attribute đã chuẩn hóa | memory_limiter, resource/transform, filter, batch | Điều kiện lọc nhìn thấy giá trị cần thiết |
| Tail sampling traces | memory_limiter, biến đổi cần thiết, tail_sampling, batch | Sampler nhận các span cần thiết trước khi batch |
| Pipeline metrics đơn giản | memory_limiter, resource, attributes/filter, batch | Chuẩn hóa và lọc datapoint trước export |
| Pipeline logs | memory_limiter, resource, attributes/redact, filter, batch | Chuẩn hóa và bảo vệ log record trước export |

Đây là thứ tự khởi điểm, không phải danh sách bắt buộc cho mọi Collector. Processor thực tế cần được chọn theo tín hiệu, yêu cầu bảo mật, policy và phiên bản component.

## 13. Tách pipeline traces, metrics và logs

Một Collector có thể dùng chung OTLP receiver và exporter cho nhiều tín hiệu, nhưng mỗi pipeline có danh sách processor riêng.

Ví dụ:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/environment
        - attributes/redact
        - tail_sampling
        - batch
      exporters: [otlp/backend]

    metrics:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/environment
        - attributes/redact
        - batch
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/environment
        - attributes/redact
        - batch
      exporters: [otlp/backend]
~~~

Ví dụ này thể hiện cùng một số processor được tham chiếu trong ba pipeline, nhưng tail_sampling chỉ nằm trong traces. Không đưa tail sampler vào metrics hoặc logs.

Một pipeline có thể có nhiều receiver hoặc exporter. Khi đó, dữ liệu được đưa vào pipeline từ các receiver đã khai báo và được chuyển đến exporter theo cấu hình. Cần kiểm tra topology khi cùng một receiver/exporter được dùng ở nhiều pipeline để tránh hiểu nhầm rằng mỗi component chỉ có một đường đi duy nhất.

## 14. Processor có thể làm mất hoặc thay đổi dữ liệu

Processor không chỉ định dạng dữ liệu. Một số processor có thể loại bỏ spans, datapoints hoặc log records; một số processor thay đổi resource hoặc attributes; tail sampler có thể loại toàn bộ trace theo policy.

Trước khi triển khai processor mới, cần xác định:

- Dữ liệu nào có thể bị loại?
- Điều kiện loại có thể khớp nhầm không?
- Có trường nào bị ghi đè hoặc xóa?
- Processor có làm thay đổi thuộc tính được backend dùng để phân nhóm không?
- Dữ liệu còn đủ để tail sampling và chẩn đoán không?
- Có thể rollback cấu hình nhanh nếu tỷ lệ dropped telemetry tăng không?

Với processor filter, transform hoặc sampling, hãy chạy thử trên staging và so sánh số lượng đầu vào/đầu ra. Không chỉ kiểm tra Collector khởi động thành công; cấu hình hợp lệ về cú pháp vẫn có thể làm mất dữ liệu theo logic.

## 15. Xử lý lỗi của processor và telemetry nội bộ

Một số processor có thể cấu hình error_mode để quyết định hành vi khi biểu thức hoặc thao tác xử lý gặp lỗi. Ví dụ, OTTL transform/filter có thể bỏ qua lỗi, ghi log hoặc dừng xử lý theo lựa chọn được hỗ trợ ở phiên bản tương ứng.

Không đặt chế độ bỏ qua lỗi một cách máy móc cho mọi processor. Nếu transform xóa dữ liệu nhạy cảm bị lỗi nhưng pipeline vẫn tiếp tục export nguyên record, đây có thể là rủi ro bảo mật. Ngược lại, dừng toàn bộ pipeline vì một attribute tùy chọn không tồn tại có thể làm mất telemetry không cần thiết.

Hãy chọn error handling theo tác động của bước xử lý:

- Với bước bảo vệ dữ liệu nhạy cảm, ưu tiên hành vi fail-safe và kiểm thử rõ.
- Với attribute tùy chọn, có thể cho phép tiếp tục nếu thiếu giá trị không làm sai semantics.
- Với điều kiện filter, xác định rõ lỗi biểu thức có dẫn đến giữ hay loại dữ liệu.
- Theo dõi log và metric nội bộ của Collector để phát hiện processor errors, refused data và dropped data.

Telemetry nội bộ của Collector nên được gửi đến một đường quan sát có khả năng hoạt động độc lập. Nếu Collector tự gửi metrics đến chính endpoint đang gặp sự cố, thông tin chẩn đoán có thể cũng bị mất.

## 16. Ví dụ pipeline đầy đủ cho Java/Spring Boot

Ví dụ dưới đây nhận OTLP từ ứng dụng, chuẩn hóa resource, xóa một số thuộc tính nhạy cảm, tail sample traces có lỗi và batch dữ liệu trước khi export:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: service.namespace
        value: commerce
        action: upsert

  attributes/redact:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete

  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/environment
        - attributes/redact
        - tail_sampling
        - batch
      exporters: [otlp/backend]

    metrics:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/environment
        - attributes/redact
        - batch
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/environment
        - attributes/redact
        - batch
      exporters: [otlp/backend]
~~~

Đây là cấu hình khung. Cần bổ sung TLS certificate, xác thực và endpoint đúng với backend; kiểm tra processor và exporter có trong distribution Collector đang chạy. limit_mib, spike_limit_mib, num_traces và expected_new_traces_per_sec phải được điều chỉnh theo tài nguyên và lưu lượng thật.

Pipeline traces đặt tail sampling sau bước chuẩn hóa và redaction để policy có thể sử dụng thuộc tính cần thiết mà không đưa dữ liệu nhạy cảm vào vùng xử lý phía sau. Nếu policy dựa trên một attribute đã bị xóa, cần thay đổi thứ tự hoặc policy để tránh quyết định sai.

## 17. Kiểm tra cấu hình và thứ tự xử lý

Một quy trình kiểm tra:

1. Xác nhận Collector distribution có các receiver, processor và exporter được khai báo.
2. Kiểm tra từng processor có hỗ trợ tín hiệu của pipeline.
3. Xác nhận mọi component ID trong service.pipelines đã được định nghĩa.
4. Đọc danh sách processor từ trái sang phải và xác định dữ liệu được biến đổi ở từng bước.
5. Xác nhận memory_limiter đứng sớm để bảo vệ tài nguyên.
6. Xác nhận batch đứng cuối hoặc sau mọi processor cần xử lý dữ liệu chưa gom.
7. Xác nhận tail sampling chỉ nằm trong traces và nhận đủ span của từng trace.
8. Kiểm tra các điều kiện filter/sampling bằng telemetry đại diện.
9. Kiểm tra dữ liệu nhạy cảm đã được xóa trước exporter.
10. Khởi động Collector bằng chế độ kiểm tra cấu hình mà phiên bản hỗ trợ.
11. Gửi request mẫu từ ứng dụng Spring Boot và xác minh dữ liệu tại backend.
12. So sánh số lượng nhận, xử lý, loại bỏ và export qua telemetry nội bộ của Collector.

Tên lệnh kiểm tra cấu hình có thể khác giữa các distribution hoặc phiên bản Collector. Dùng binary và tài liệu tương ứng với bản đang triển khai; không lấy kết quả từ một phiên bản khác làm bằng chứng cho cấu hình production.

## 18. Chẩn đoán lỗi thứ tự processor

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Collector không khởi động | Processor ID sai hoặc component không có trong distribution | Kiểm tra component type, instance name và bản build |
| Pipeline không nhận processor | Processor khai báo nhưng không được tham chiếu trong pipeline | Kiểm tra service.pipelines |
| Không thấy resource attribute | Resource processor không được bật hoặc bị processor sau ghi đè | Kiểm tra thứ tự và action |
| Dữ liệu nhạy cảm vẫn đến backend | Redaction thiếu khóa hoặc đặt ở pipeline khác | Kiểm tra mọi nhánh và payload export |
| Health check vẫn xuất hiện | Điều kiện filter không khớp tên/attribute thực tế | Xem span attributes và thử biểu thức trên dữ liệu mẫu |
| Tail sampling bỏ trace lỗi | Span lỗi không đến cùng Collector hoặc bị filter trước sampler | Kiểm tra routing theo trace ID và thứ tự filter |
| Trace được giữ nhưng thiếu span | Filter hoặc sampling loại một số span trước/sau quyết định | Kiểm tra từng processor và policy |
| Bộ nhớ Collector tăng mạnh | Tail sampler/queue/batch giữ nhiều dữ liệu hoặc limiter đặt quá muộn | Kiểm tra memory, trace volume và thứ tự |
| Export có độ trễ cao | Batch timeout lớn hoặc processor trước xử lý chậm | Đo thời gian từng chặng và điều chỉnh batch |
| Metrics/logs không export | Dùng processor không hỗ trợ tín hiệu hoặc thiếu pipeline | Kiểm tra hỗ trợ component và cấu hình pipeline riêng |

Khi trace thiếu span, hãy phân biệt span chưa được SDK gửi, span bị receiver từ chối, span bị processor loại và span không đến cùng tail-sampling instance. Chỉ nhìn kết quả cuối ở backend thường không đủ để xác định bước gây mất dữ liệu.

## 19. Nguyên tắc thiết kế pipeline

Một pipeline dễ vận hành có thứ tự phản ánh mục tiêu rõ ràng:

- Đặt memory_limiter sớm để bảo vệ Collector.
- Chuẩn hóa resource và attributes trước các bước phụ thuộc vào chúng.
- Xóa dữ liệu nhạy cảm trước khi export.
- Đặt filter tại vị trí mà điều kiện có đủ dữ liệu và việc loại bỏ là chủ đích.
- Đặt tail sampling trong traces sau các bước cần thiết cho policy và trước batch.
- Đặt batch gần cuối để gom dữ liệu trước exporter.
- Tách pipeline theo tín hiệu và xác nhận từng processor hỗ trợ đúng loại dữ liệu.

Mỗi lần đổi thứ tự, hãy xem đó là thay đổi semantics của pipeline. Kiểm thử dữ liệu đầu vào/đầu ra, số lượng bị loại và trace thực tế trước khi rollout rộng. Đặc biệt, tail sampling cần đủ span của cùng trace trên một Collector instance; một thứ tự processor đúng không thể bù cho routing sai.

## Tài liệu tham khảo

- [OpenTelemetry Collector — Architecture](https://opentelemetry.io/docs/collector/architecture/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [Collector Contrib — Memory Limiter Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/memorylimiterprocessor)
- [Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [Collector Contrib — Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor)

## Kết luận

Trong OpenTelemetry Collector, processor chạy tuần tự theo thứ tự được khai báo trong từng pipeline. Thứ tự quyết định dữ liệu nào được chuẩn hóa, lọc, sampling hoặc gom trước khi export. Đặt memory limiter sớm để bảo vệ bộ nhớ, chuẩn hóa và redaction trước các bước phụ thuộc dữ liệu, tail sampling trong traces trước batch, và batch gần cuối pipeline. Tách traces, metrics và logs theo khả năng component, kiểm tra tác động của từng processor và xác minh dữ liệu đầu ra trước khi triển khai rộng. Một pipeline đúng cú pháp vẫn có thể loại hoặc biến đổi telemetry ngoài dự kiến nếu thứ tự không phù hợp.
