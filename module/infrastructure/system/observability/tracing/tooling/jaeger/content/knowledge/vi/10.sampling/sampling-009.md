# Lấy mẫu sau khi thu thập (tail sampling) để ưu tiên trace lỗi hoặc chậm

Head sampling quyết định giữ hay loại trace ngay khi trace bắt đầu, thường tại OpenTelemetry SDK. Cách này tiết kiệm tài nguyên sớm nhưng chưa biết request sẽ thành công hay gặp lỗi, nhanh hay chậm. **Tail sampling** trì hoãn quyết định đến khi collector đã nhận được các span của trace trong một khoảng chờ. Nhờ quan sát kết quả và thuộc tính của trace, hệ thống có thể ưu tiên giữ trace có lỗi, trace chậm hoặc trace thỏa điều kiện nghiệp vụ.

Trong Jaeger v2, pipeline ingest dựa trên OpenTelemetry Collector. Tail sampling có thể được đặt sau OTLP receiver và trước storage exporter. Processor giữ tạm span theo trace ID, đánh giá policy sau thời gian chờ, rồi chuyển trace được chọn đến exporter lưu trữ. Jaeger UI chỉ có thể truy vấn những trace đã được ghi vào storage; trace bị tail sampler loại sẽ không xuất hiện trong kết quả tìm kiếm.

## 1. Tail sampling giải quyết vấn đề gì?

Giả sử một hệ thống nhận hàng chục nghìn request mỗi phút. Phần lớn request hoàn tất bình thường và nhanh, nhưng một tỷ lệ nhỏ gặp lỗi hoặc latency cao. Nếu lưu mọi trace, chi phí mạng, CPU, bộ nhớ và storage tăng theo toàn bộ lưu lượng. Nếu head sampling chỉ giữ một tỷ lệ ngẫu nhiên nhỏ, trace lỗi hiếm gặp có thể bị loại ngay từ đầu.

Tail sampling cho phép đưa ra quyết định dựa trên dữ liệu quan sát được sau khi request đã chạy:

- Giữ trace có span status `ERROR`.
- Giữ trace có thời lượng vượt ngưỡng, ví dụ hơn một giây.
- Giữ trace thuộc service hoặc nhóm môi trường quan trọng.
- Giữ trace có thuộc tính nghiệp vụ hoặc kỹ thuật thỏa điều kiện.
- Lấy mẫu một tỷ lệ trong số trace còn lại để kiểm soát dung lượng.

Tail sampling phù hợp khi mục tiêu là giữ nhiều bằng chứng cho các trường hợp bất thường mà vẫn giới hạn lượng trace thông thường. Nó không tự phát hiện mọi lỗi ứng dụng: nếu instrumentation không đặt span status, không ghi thuộc tính cần thiết hoặc không gửi span đến collector, policy không có dữ liệu để nhận biết.

## 2. So sánh head sampling và tail sampling

| Tiêu chí | Head sampling | Tail sampling |
|---|---|---|
| Thời điểm quyết định | Khi trace/span bắt đầu | Sau khi collector nhận span và chờ một khoảng thời gian |
| Nơi thường thực hiện | OpenTelemetry SDK trong ứng dụng | Collector processor trong pipeline ingest |
| Dữ liệu để quyết định | Context và thuộc tính có tại thời điểm bắt đầu | Status, duration, attributes và span đã nhận của trace |
| Tài nguyên chính | Ứng dụng, exporter và mạng upstream | Bộ nhớ, CPU và trạng thái tạm trong collector |
| Khả năng giữ trace lỗi hiếm | Có thể bỏ lỡ nếu trace bị loại trước khi biết kết quả | Có thể ưu tiên nếu các span liên quan đến lỗi đã đến processor |
| Độ trễ trước khi lưu | Thường thấp hơn | Tăng theo thời gian chờ quyết định và xử lý pipeline |
| Rủi ro chính | Loại trace trước khi biết kết quả cuối | Buffer đầy, span đến muộn, định tuyến sai hoặc collector restart |

Hai phương pháp có thể được kết hợp, nhưng cần hiểu rằng tail sampler chỉ đánh giá dữ liệu đã đến nó. Nếu SDK đã head-sample và không export một trace, collector không thể khôi phục trace đó. Khi cần tail sampling ở collector, thường cấu hình SDK gửi các trace đến collector theo chính sách phù hợp, chẳng hạn sampler `always_on`, rồi để collector thực hiện quyết định cuối. Cách này làm tăng lưu lượng đến collector nên phải sizing và bảo vệ pipeline tương ứng.

## 3. Vị trí của tail sampling trong Jaeger v2 pipeline

Luồng xử lý tổng quát:

```text
Ứng dụng / OpenTelemetry SDK
  tạo span và export OTLP
          |
          v
      OTLP receiver
          |
          v
     memory_limiter
          |
          v
      tail_sampling
  buffer theo trace ID
  chờ decision_wait
  đánh giá sampling policies
          |
          v
         batch
          |
          v
  storage exporter
          |
          v
     Trace storage
          |
          v
  Jaeger Query / UI
```

Tail sampling thường nằm sau các bước bảo vệ bộ nhớ và trước exporter lưu trữ. Có thể đặt processor khác trước hoặc sau tùy mục tiêu, nhưng phải bảo đảm các thuộc tính mà policy cần đã có trước khi quyết định. Nếu một processor loại span hoặc sửa status/attributes trước tail sampler, policy sẽ đánh giá dữ liệu sau biến đổi đó.

Trong Jaeger v2, cấu hình component phụ thuộc các processor được build vào image/distribution. `tail_sampling` thường thuộc nhóm OpenTelemetry Collector Contrib. Không mặc định mọi image Jaeger v2 đều có processor này; cần xác minh bản phân phối đang dùng có component và schema tương ứng.

## 4. Tail sampler hoạt động như thế nào?

Tail sampling không biết chính xác thời điểm một trace đã hoàn tất. Các span có thể đến lệch thứ tự, đến trễ hoặc được gửi từ nhiều service. Vì vậy, processor giữ span trong bộ nhớ theo trace ID và chờ `decision_wait` trước khi đánh giá policy.

Quy trình khái quát:

1. Receiver nhận span và chuyển đến tail sampling processor.
2. Processor tìm buffer theo trace ID; nếu chưa có, tạo trạng thái tạm cho trace.
3. Các span tiếp theo của cùng trace được bổ sung vào buffer.
4. Khi hết `decision_wait`, processor đánh giá các policy trên dữ liệu hiện có.
5. Nếu policy chọn trace, các span đã giữ được chuyển tiếp đến processor/exporter tiếp theo.
6. Nếu policy loại trace, các span trong buffer bị bỏ khỏi luồng lưu trữ.
7. Trạng thái tạm được giải phóng theo vòng đời và cơ chế của processor.

Khoảng chờ không bảo đảm mọi span của trace đều đã đến. Nếu một span đến sau quyết định, hành vi phụ thuộc phiên bản và trạng thái decision cache của processor; span đến muộn có thể không được xử lý giống như span đến trước quyết định. Do đó, phải chọn thời gian chờ dựa trên thời lượng request, độ trễ mạng, batch/export delay và độ trễ giữa các service.

### Các tham số sizing quan trọng

| Tham số | Ý nghĩa | Tác động khi tăng |
|---|---|---|
| `decision_wait` | Thời gian chờ trước khi đánh giá trace | Có thêm cơ hội nhận span đến trễ nhưng giữ dữ liệu trong bộ nhớ lâu hơn |
| `num_traces` | Số trace tối đa processor dự kiến giữ đồng thời | Tăng sức chứa buffer nhưng dùng thêm bộ nhớ |
| `expected_new_traces_per_sec` | Ước lượng tốc độ trace mới đến processor | Giúp processor chuẩn bị cấu trúc và tài nguyên cho lưu lượng dự kiến |

Đây không phải ba tham số có thể chọn độc lập. Số trace đồng thời chịu ảnh hưởng của tốc độ trace mới, thời gian chờ, kích thước trace và các trace kéo dài. Nếu tăng `decision_wait` mà không tăng dung lượng buffer phù hợp, processor có thể chịu áp lực bộ nhớ và vượt giới hạn.

## 5. Cấu hình tail sampling trong Jaeger v2

Ví dụ dưới đây minh họa một pipeline có policy giữ trace lỗi hoặc trace có độ trễ cao, đồng thời giới hạn trace thông thường bằng policy tỷ lệ. Đây là cấu hình mẫu cho distribution có hỗ trợ `tail_sampling`; cần kiểm tra component, tên field và policy type trong phiên bản Jaeger v2/Collector đang triển khai.

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024

  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 1000

      - name: sample-normal-traffic
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

  batch:
    timeout: 2s
    send_batch_size: 2048

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
```

Trong ví dụ, trace được giữ nếu thỏa policy lỗi, policy latency hoặc policy probabilistic. Nhiều policy độc lập trong danh sách thường được kết hợp theo logic giữ nếu một policy chọn trace; với policy phức hợp, hãy đọc rõ ngữ nghĩa `composite` và thứ tự đánh giá của phiên bản processor. Policy tỷ lệ cuối không có nghĩa “chỉ giữ 5% sau khi đã loại các trace lỗi” theo mọi cấu hình; nếu yêu cầu là phân chia quota rõ ràng giữa nhóm lỗi, nhóm chậm và nhóm bình thường, hãy dùng policy composite hoặc tách điều kiện sao cho không bị chồng lấn ngoài dự kiến.

`limit_mib`, `num_traces`, `decision_wait` và batch size ở đây chỉ là giá trị minh họa. Sizing thực tế cần dựa trên lưu lượng trace mới, số span mỗi trace, kích thước attributes/events, thời gian chờ và memory limit của Pod. Cấu hình receiver, exporter, storage và các extension khác cũng phải có đầy đủ trong file Jaeger v2.

## 6. Policy ưu tiên trace lỗi

Policy `status_code` có thể chọn trace dựa trên status của các span. Ví dụ:

```yaml
- name: errors
  type: status_code
  status_code:
    status_codes: [ERROR]
```

Trace được chọn khi có span phù hợp với trạng thái lỗi theo cách policy định nghĩa. Để policy hoạt động, instrumentation phải đặt span status thành `ERROR` khi thao tác thất bại. Một span chỉ có attribute `http.response.status_code=500` chưa chắc đã có status `ERROR` nếu instrumentation không ánh xạ hoặc cập nhật status tương ứng.

Với Java OpenTelemetry API, có thể ghi nhận lỗi và đặt status:

```java
try {
    processOrder();
} catch (RuntimeException e) {
    span.recordException(e);
    span.setStatus(StatusCode.ERROR);
    throw e;
}
```

Không nên đánh dấu mọi lỗi nghiệp vụ dự kiến là lỗi hệ thống nếu mục tiêu truy vấn khác nhau. Hãy thống nhất quy ước status giữa các service để tail sampler không ưu tiên sai loại trace.

## 7. Policy ưu tiên trace chậm

Policy `latency` chọn trace dựa trên thời lượng quan sát được. Ví dụ giữ trace có latency từ một giây trở lên:

```yaml
- name: slow
  type: latency
  latency:
    threshold_ms: 1000
```

Latency của trace được tính từ các mốc thời gian span mà processor đã nhận. Nếu thiếu span đầu hoặc cuối, trace có thể có khoảng bao phủ không phản ánh đầy đủ request thực tế. Clock skew giữa các node cũng có thể làm timeline và duration bị sai lệch.

Ngưỡng cần gắn với SLO hoặc phân phối latency thực tế. Một ngưỡng quá thấp có thể giữ phần lớn lưu lượng và làm mất tác dụng kiểm soát dung lượng; ngưỡng quá cao có thể bỏ qua các request chậm có ý nghĩa vận hành.

Có thể dùng nhiều ngưỡng theo service hoặc loại operation, nhưng cần tránh policy rộng khiến trace thông thường bị giữ gần như toàn bộ. Nếu cần phân biệt endpoint quan trọng, dùng attribute có quy ước ổn định và policy tương ứng.

## 8. Policy theo service, attribute và số lượng span

Ngoài status và latency, tail sampling processor thường hỗ trợ các loại policy như string attribute, numeric attribute, boolean attribute, span count, trace state, rate limiting, probabilistic và OTTL condition. Khả năng cụ thể phụ thuộc phiên bản.

Ví dụ giữ trace từ service thanh toán:

```yaml
- name: keep-payment-service
  type: string_attribute
  string_attribute:
    key: service.name
    values: [payment-service]
```

Ví dụ giữ trace có thuộc tính đánh dấu request quan trọng:

```yaml
- name: keep-priority-request
  type: boolean_attribute
  boolean_attribute:
    key: request.priority
    value: true
```

Các policy attribute chỉ có thể đánh giá những resource/span attributes đã đến processor trước thời điểm quyết định. Nếu key được thêm bởi processor đứng sau tail sampler, policy sẽ không nhìn thấy nó. Hãy đặt resource detection, Kubernetes attributes hoặc transform phù hợp trước tail sampling nếu policy phụ thuộc dữ liệu đó.

Policy `span_count` có thể hữu ích để giữ trace có nhiều span hoặc trace bất thường về độ rộng. Tuy nhiên, span count chịu ảnh hưởng của instrumentation và span đến muộn; không nên dùng nó thay cho kiểm tra chất lượng trace.

## 9. Kết hợp policy và tránh giữ quá nhiều trace

Nhiều policy có thể cùng khớp một trace. Ví dụ một trace vừa có status `ERROR`, vừa vượt latency threshold. Kết quả giữ vẫn là một trace, nhưng số liệu policy có thể ghi nhận nhiều điều kiện phù hợp tùy cách processor triển khai.

Khi thiết kế policy:

- Xác định nhóm trace cần bảo đảm giữ, như lỗi hoặc request vượt SLO.
- Xác định nhóm trace có thể lấy mẫu theo tỷ lệ để quan sát xu hướng bình thường.
- Dùng thuộc tính ổn định, có nguồn đáng tin cậy và được instrumentation cung cấp trước tail sampler.
- Tránh policy quá rộng như giữ mọi trace của service có lưu lượng rất cao nếu không có quota.
- Kiểm tra các policy có chồng lấn và tổng lượng trace dự kiến được giữ.
- Dùng composite policy nếu cần cấu trúc AND/OR, giới hạn rate hoặc quota theo nhóm; kiểm tra cú pháp và semantics của phiên bản processor.

Không giả định thứ tự khai báo policy đồng nghĩa với ưu tiên tuyệt đối. Nếu cần quota hoặc mức ưu tiên chính xác, hãy biểu diễn rõ bằng composite policy và kiểm thử với trace mẫu cho từng nhánh.

## 10. Tại sao phải định tuyến cùng trace ID đến cùng tail sampler?

Một trace phân tán có thể chứa span từ nhiều service và nhiều collector upstream. Tail sampler giữ buffer cục bộ trong bộ nhớ của từng instance. Nếu span của cùng trace bị chia cho hai replica tail sampler, mỗi replica chỉ nhìn thấy một phần trace và có thể đưa ra quyết định dựa trên dữ liệu thiếu.

Trong triển khai nhiều replica, cần định tuyến theo trace ID để tất cả span của cùng trace đến cùng tail-sampling instance. Một mô hình thường dùng là collector gateway phía trước nhận OTLP rồi dùng load balancing exporter với routing key `traceID` để gửi đến nhóm collector chạy tail sampling.

```text
Applications
    |
    v
OTLP gateway / receiver
    |
    | route by trace ID
    v
Load balancing exporter
    |
    +------> Tail sampler A ----+
    |                           |
    +------> Tail sampler B ----+----> storage exporter --> storage
    |                           |
    +------> Tail sampler C ----+
```

Sơ đồ chỉ thể hiện nguyên tắc định tuyến. Cấu hình load balancing exporter, resolver, protocol và TLS phụ thuộc Collector distribution. Nếu dùng một replica tail sampler, việc định tuyến đơn giản hơn nhưng giới hạn khả năng mở rộng và tính sẵn sàng. Nếu scale nhiều replica mà không bảo đảm trace affinity, chất lượng quyết định tail sampling có thể giảm.

Khi thay đổi số replica hoặc resolver membership, cần đánh giá việc thay đổi hash/routing có làm span của cùng trace bị chuyển sang instance khác trong lúc trace còn đang buffer hay không. Rolling update hoặc autoscaling có thể ảnh hưởng các trace đang chờ quyết định.

## 11. Bộ nhớ, độ trễ và trace đến muộn

Tail sampling đổi chi phí lưu trữ lâu dài lấy chi phí buffer tạm thời. Bộ nhớ cần thiết phụ thuộc số trace đang chờ, số span mỗi trace và kích thước dữ liệu span.

Ước lượng khái niệm:

```text
trace đang chờ ≈ trace mới mỗi giây × decision_wait tính bằng giây

buffer memory ≈ số trace đang chờ × kích thước trung bình mỗi trace
```

Đây chỉ là ước lượng ban đầu. Cần cộng overhead của map/index, span objects, attributes, events, decision cache và các processor khác. Trace có kích thước không đồng đều nên phải đo dưới tải thực tế.

Nếu `decision_wait` quá ngắn:

- Span từ service chậm hoặc network trễ có thể đến sau khi quyết định đã được đưa ra.
- Policy latency hoặc status có thể không thấy span chứa lỗi/thời lượng cuối.
- Trace có thể thiếu nhánh hoặc thiếu span ở storage.

Nếu `decision_wait` quá dài:

- Trace nằm trong bộ nhớ lâu hơn.
- Số trace đồng thời tăng.
- Dữ liệu đến Jaeger UI trễ hơn.
- Khi restart collector, nhiều trace đang chờ có thể mất.

Chọn thời gian chờ theo phân phối độ trễ thực tế giữa các service, batch timeout và export retry. Không đặt một giá trị lớn chỉ để “chờ chắc chắn đủ span”; hệ thống không có tín hiệu hoàn tất trace chung bảo đảm tất cả span đã đến.

## 12. Tail sampling và head sampling trong SDK

Để tail sampler đánh giá đầy đủ, các span cần được gửi đến collector. Nếu SDK dùng head sampler loại phần lớn trace trước export, tail sampler chỉ nhìn thấy số trace đã được chọn từ upstream.

Ví dụ cấu hình SDK gửi trace đến collector để tail sampling quyết định:

```bash
OTEL_TRACES_SAMPLER=always_on
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway:4317
```

`always_on` giúp SDK ghi và export các span theo cấu hình exporter, nhưng làm tăng lưu lượng ingest đáng kể. Cần đánh giá CPU, network, queue, collector capacity và chi phí trước khi bật cho production.

Trong hệ thống có nhiều tầng collector, phải kiểm tra tầng upstream có filter hoặc sampling processor nào trước tail sampler hay không. Nếu một processor upstream đã loại span, tầng tail sampling phía sau không thể khôi phục chúng. Với trace qua nhiều service, quyết định sampler ở SDK và parent-based behavior cũng cần được thống nhất để không vô tình loại child span.

## 13. Metric và log để vận hành tail sampler

Theo dõi tail sampling như một thành phần có trạng thái và sử dụng bộ nhớ. Các tín hiệu cần quan sát gồm:

- Số trace mới được buffer và số trace đang chờ quyết định.
- Số trace được sample và bị loại theo policy nếu processor phát metric tương ứng.
- Số trace bị evict hoặc không thể giữ do vượt giới hạn.
- Bộ nhớ và CPU của collector.
- Số span nhận, từ chối, gửi thành công và gửi thất bại ở các chặng receiver/exporter.
- Độ trễ từ lúc ứng dụng export đến khi trace xuất hiện trong storage/query.
- Số span đến muộn hoặc các cảnh báo liên quan đến decision cache nếu phiên bản có phát tín hiệu.

Tên metric cụ thể thay đổi theo phiên bản Collector và distribution. Hãy kiểm tra endpoint telemetry thực tế của Jaeger v2 thay vì giả định một tên metric luôn tồn tại. Counter tổng hợp giúp phát hiện xu hướng; nó không cho biết một trace ID cụ thể bị policy nào loại nếu không có log/debug chi tiết.

Tránh bật log chi tiết cho mọi trace trong production lâu dài. Khi cần điều tra, giới hạn thời gian và lưu lượng thử nghiệm, vì log theo trace có thể tạo lượng dữ liệu lớn và chứa thuộc tính nhạy cảm.

## 14. Chẩn đoán khi trace lỗi hoặc chậm không được giữ

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Trace lỗi không xuất hiện | SDK head-sampling loại trace hoặc span status không phải `ERROR` | Kiểm tra sampler ở SDK và cách instrumentation đặt status |
| Trace chậm không được giữ | Span đến sau decision wait, timestamp sai hoặc threshold quá cao | Kiểm tra thời gian chờ, clock sync và latency thực tế |
| Trace chỉ có một phần span | Span bị chia qua nhiều tail sampler hoặc đến muộn | Định tuyến theo trace ID và điều chỉnh decision wait |
| Collector tăng memory/OOM | `num_traces`/decision wait quá lớn hoặc trace rate cao | Sizing lại buffer, giảm lưu lượng hoặc tăng tài nguyên có kiểm soát |
| Trace xuất hiện rất muộn | Decision wait dài hoặc batch/export/storage chậm | Đo độ trễ từng chặng và điều chỉnh theo SLO |
| Trace bình thường được giữ quá nhiều | Policy chồng lấn hoặc probabilistic policy áp dụng rộng | Kiểm tra semantics policy và quota dự kiến |
| Trace lỗi không được đánh dấu | Instrumentation chỉ ghi HTTP status attribute | Đặt span status `ERROR` theo quy ước |
| Một số trace mất khi rollout collector | Buffer chỉ ở memory và Pod bị restart | Giảm gián đoạn rollout, phân bố replica và đánh giá giới hạn mất dữ liệu |
| Trace thiếu metadata cần cho policy | Processor bổ sung attributes nằm sau tail sampler | Chuyển bước enrich lên trước tail sampler |

### Quy trình điều tra

1. Lấy trace ID từ log ứng dụng hoặc request kiểm thử.
2. Xác nhận SDK đã export toàn bộ span cần thiết và không head-sample loại trace.
3. Kiểm tra gateway có định tuyến mọi span cùng trace ID đến cùng tail sampler.
4. Xem log và metric tail sampler trong thời điểm trace đi qua; xác nhận policy nào được đánh giá.
5. Kiểm tra status, duration và attributes của span đã đến processor có đáp ứng điều kiện policy không.
6. Xác nhận trace có vượt `decision_wait` trước khi các span quan trọng đến không.
7. Kiểm tra storage exporter và Query Service sau khi trace được chọn.
8. Nếu trace vẫn không xuất hiện, chạy một trace thử có điều kiện policy rõ ràng, ví dụ cố ý tạo span `ERROR` trong môi trường kiểm thử.

Không kết luận tail sampler làm mất trace chỉ từ kết quả tìm kiếm rỗng. Trace có thể chưa được export, bị filter ở upstream, gửi đến replica khác, chưa hết thời gian chờ hoặc đã được lưu vào backend khác.

## 15. Thực hành: giữ trace lỗi và trace chậm

Một bài kiểm thử giới hạn có thể xác nhận policy:

1. Cấu hình OTLP receiver và tail sampling processor trong Jaeger v2 hoặc Collector tương thích.
2. Cấu hình SDK gửi trace đến collector theo cách không loại trace trước tail sampling trong phạm vi thử nghiệm.
3. Tạo một request thành công có duration thấp hơn ngưỡng; xác nhận nó chỉ được giữ nếu policy probabilistic chọn.
4. Tạo một request thử có span status `ERROR`; xác nhận trace được giữ bởi policy `status_code`.
5. Tạo một request thử kéo dài vượt `threshold_ms`; xác nhận trace được giữ bởi policy latency.
6. Kiểm tra log/metric processor và Query API để xác nhận kết quả.
7. Gửi các span cùng trace qua nhiều service/collector và xác minh chúng đến cùng tail-sampling instance.
8. Thử giảm `decision_wait` trong môi trường kiểm thử để quan sát ảnh hưởng của span đến muộn.
9. Khôi phục cấu hình, tắt debug logging và đánh giá memory/CPU dưới lưu lượng đại diện.

Khi kiểm thử policy, dùng trace ID riêng và chờ đủ thời gian xử lý. Không dựa vào xác suất để khẳng định một trace bình thường nhất định phải bị loại; probabilistic sampling chỉ bảo đảm tỷ lệ thống kê trong tập đủ lớn, không phải lựa chọn cố định cho từng request.

## 16. Nguyên tắc triển khai production

- Đặt tail sampler trước storage exporter và sau các processor tạo metadata mà policy cần.
- Bảo đảm SDK không loại trace cần đánh giá trước khi gửi đến tail sampler.
- Định tuyến theo trace ID để mọi span của cùng trace đến một processor instance.
- Sizing `decision_wait`, `num_traces` và `expected_new_traces_per_sec` theo tải đo được và memory budget.
- Theo dõi trace buffer, decision, eviction, CPU, memory, export failure và ingest lag.
- Dùng policy lỗi/chậm dựa trên span status và timestamp đáng tin cậy.
- Dùng composite policy hoặc cấu trúc điều kiện rõ ràng khi cần quota giữa nhóm trace; không giả định thứ tự policy là ưu tiên.
- Kiểm tra component `tail_sampling` có trong Jaeger v2 distribution đang chạy và xác minh schema theo phiên bản.
- Có kế hoạch cho restart/rollout vì buffer tail sampling thường ở memory và có thể mất trace đang chờ.
- Giữ log/debug theo trace ở mức giới hạn và bảo vệ dữ liệu nhạy cảm.

Tail sampling giúp Jaeger v2 ưu tiên bằng chứng quan trọng bằng cách đợi dữ liệu trace đến collector rồi mới quyết định. Hiệu quả phụ thuộc vào việc span được gửi đầy đủ, định tuyến đúng theo trace ID, buffer đủ sức chứa và policy phản ánh chính xác lỗi hoặc độ trễ cần quan sát. Khi sizing và giám sát tốt, hệ thống có thể giữ trace bất thường với tỷ lệ cao hơn mà vẫn kiểm soát lượng dữ liệu bình thường đưa vào storage.
