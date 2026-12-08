# Lấy mẫu thích ứng (adaptive sampling) theo mục tiêu lưu lượng

Một hệ thống có thể phát sinh vài trăm trace mỗi giây vào giờ thấp điểm nhưng tăng lên hàng chục nghìn trace mỗi giây khi có chiến dịch hoặc đợt cao điểm. Nếu giữ một tỷ lệ sampling cố định, lưu lượng thấp có thể bị lấy mẫu quá ít để điều tra, còn lưu lượng cao có thể làm tăng mạnh băng thông, CPU và dung lượng lưu trữ. Adaptive sampling giải quyết bài toán này bằng cách điều chỉnh tỷ lệ lấy mẫu theo lưu lượng quan sát được và mục tiêu vận hành.

Trong kiến trúc Jaeger v2, ứng dụng thường tạo span bằng OpenTelemetry SDK, gửi qua OTLP đến pipeline Collector rồi xuất đến trace storage. Adaptive sampling có thể được thực hiện ở phía SDK (head sampling) bằng một cơ chế điều khiển tỷ lệ theo thời gian, hoặc ở Collector (tail sampling) bằng các policy dựa trên trace đã nhận. Jaeger v2 cung cấp đường tiếp nhận, xử lý và truy vấn; bộ điều khiển tự điều chỉnh sampling là một phần của thiết kế vận hành và cần được triển khai/cấu hình phù hợp, không nên giả định rằng chỉ bật Jaeger là có tỷ lệ tự thay đổi.

## 1. Adaptive sampling là gì?

Adaptive sampling là cách thay đổi quyết định sampling theo tín hiệu vận hành, thay vì giữ một tỷ lệ cố định trong mọi điều kiện. Bộ điều khiển quan sát lưu lượng và so sánh với mục tiêu, sau đó điều chỉnh xác suất giữ trace trong giới hạn đã định.

Ví dụ, mục tiêu của một service là lưu khoảng 200 trace mỗi giây:

- Khi service nhận 100 trace/giây, có thể giữ toàn bộ trace.
- Khi service nhận 1.000 trace/giây, có thể giữ khoảng 20%.
- Khi service nhận 10.000 trace/giây, có thể giảm xuống khoảng 2%.

Các con số chỉ minh họa. Tỷ lệ thực tế cần tính theo số trace, số span trung bình trên mỗi trace, kích thước dữ liệu, chi phí storage và yêu cầu giữ trace lỗi/chậm.

Adaptive sampling thường phải cân bằng ba mục tiêu:

1. **Ngân sách lưu lượng:** giới hạn số trace/span hoặc số byte được gửi và lưu mỗi giây.
2. **Giá trị điều tra:** vẫn giữ đủ trace để phân tích lỗi, độ trễ cao, thay đổi sau triển khai và các luồng nghiệp vụ quan trọng.
3. **Tính nhất quán:** các dịch vụ trong cùng trace phải tuân theo cùng sampling decision để tránh trace bị đứt thành những span rời rạc.

## 2. Xác định mục tiêu lưu lượng trước khi điều chỉnh tỷ lệ

Không nên bắt đầu bằng một tỷ lệ phần trăm tùy ý. Trước tiên, xác định mục tiêu cần kiểm soát:

| Mục tiêu | Đơn vị | Khi phù hợp |
|---|---|---|
| Số trace được giữ | trace/giây | Khi chi phí và truy vấn được tính theo trace |
| Số span được xuất | span/giây | Khi exporter/storage chịu tải chủ yếu theo số span |
| Dung lượng telemetry | MiB/giây hoặc GiB/ngày | Khi kích thước attributes/events thay đổi đáng kể |
| Tỷ lệ trace được giữ | % trace đầu vào | Khi cần một tỷ lệ tối thiểu hoặc giới hạn sampling đơn giản |
| Ngân sách theo service | trace/giây hoặc span/giây/service | Khi service có lưu lượng và giá trị điều tra khác nhau |

Mục tiêu trace/giây không tương đương span/giây. Một trace có thể chỉ có một span hoặc hàng trăm span. Nếu số span trung bình tăng, cùng một tỷ lệ trace sampling có thể tạo ra nhiều dữ liệu hơn đáng kể.

Với một ước lượng đơn giản, nếu tốc độ trace đầu vào là \(\lambda\) trace/giây và muốn giữ \(R\) trace/giây, xác suất sampling ban đầu có thể tính:

\[
p = \min\left(1, \frac{R}{\lambda}\right)
\]

Nếu kiểm soát số span và mỗi trace có trung bình \(m\) span, ước lượng gần đúng là:

\[
p = \min\left(1, \frac{S}{\lambda \times m}\right)
\]

Trong đó \(S\) là mục tiêu span/giây. Đây chỉ là ước lượng ban đầu; số span mỗi trace thường không cố định và có thể thay đổi theo loại request. Bộ điều khiển nên quan sát số liệu thực tế thay vì chỉ dựa vào một giá trị trung bình cũ.

## 3. Kiến trúc vòng điều khiển thích ứng

Một thiết kế adaptive sampling thường có bốn phần:

1. **Telemetry đầu vào:** đo số trace/span được tạo, nhận, sample, export, drop và lưu; có thể bổ sung kích thước dữ liệu và tình trạng storage.
2. **Bộ điều khiển:** so sánh lưu lượng quan sát với mục tiêu, tính sampling probability mới và áp dụng giới hạn an toàn.
3. **Cơ chế phân phối policy:** cập nhật cấu hình sampler ở SDK hoặc policy của Collector theo cách các thành phần hỗ trợ.
4. **Xác minh kết quả:** đo lại lưu lượng sau thay đổi, kiểm tra tính đầy đủ của trace và điều chỉnh nếu có dao động.

```mermaid
flowchart TD
    A[SDK và Collector phát metrics] --> B[Ước lượng lưu lượng theo service]
    B --> C[Bộ điều khiển adaptive sampling]
    C --> D[Tính tỷ lệ mới trong min/max]
    D --> E[Phân phối sampling policy]
    E --> F[SDK head sampler hoặc Collector tail policy]
    F --> G[Jaeger v2 pipeline và storage]
    G --> H[Đo sampled/exported/dropped]
    H --> B
```

Bộ điều khiển không nên phản ứng với từng dao động ngắn. Nó cần cửa sổ đo, làm mượt số liệu, giới hạn tốc độ thay đổi và thời gian chờ giữa các lần cập nhật. Nếu tỷ lệ tăng giảm quá nhanh, hệ thống có thể dao động quanh mục tiêu và gây tải không ổn định.

## 4. Head sampling thích ứng ở SDK

Head sampling đưa ra quyết định khi span gốc được tạo. Với trace bắt đầu ở một service, SDK có thể dùng sampler theo xác suất, chẳng hạn `traceidratio`, để chọn trace. Nếu muốn điều chỉnh tỷ lệ theo tải, một controller cần cập nhật sampling probability của service nguồn thông qua cơ chế cấu hình động mà SDK/agent triển khai hỗ trợ.

Một số SDK hỗ trợ cấu hình sampler lúc khởi tạo nhưng không cung cấp API cập nhật tỷ lệ an toàn khi ứng dụng đang chạy. Trong trường hợp đó, controller có thể phân phối cấu hình cho lần khởi động/rollout tiếp theo; không được giả định thay đổi file cấu hình sẽ tự động cập nhật sampler đang chạy. Cần kiểm tra rõ khả năng hot reload hoặc remote configuration của phiên bản OpenTelemetry SDK/Java agent.

Ví dụ cấu hình tỷ lệ cố định qua biến môi trường cho SDK hỗ trợ các biến chuẩn:

```bash
export OTEL_TRACES_SAMPLER="parentbased_traceidratio"
export OTEL_TRACES_SAMPLER_ARG="0.10"
```

Ví dụ này chọn tỷ lệ root khoảng 10% và để span con kế thừa parent decision. Đây là cấu hình tĩnh tại thời điểm khởi tạo; nó không tự trở thành adaptive sampling chỉ vì có biến `OTEL_TRACES_SAMPLER_ARG`.

Với head sampling thích ứng, controller cần cập nhật tỷ lệ root cho service khởi tạo trace. Các service downstream nên dùng parent-based sampler để tiếp tục cùng quyết định. Nếu mỗi service tự nhận một tỷ lệ độc lập, một trace có thể chỉ còn một phần span.

## 5. Giữ nhất quán sampling giữa các service

W3C Trace Context truyền trace ID, parent span ID và trace flags trong header `traceparent`. Bit thấp nhất của trace flags thể hiện sampled state. Khi root trace được chọn, các service tiếp theo cần nhận context và áp dụng parent-based sampling để duy trì quyết định.

Ví dụ:

```text
gateway chọn trace T: sampled=true
  |
  | traceparent: ...-T-span-A-01
  v
order-service: kế thừa sampled=true
  |
  | traceparent: ...-T-span-B-01
  v
payment-service: kế thừa sampled=true
```

Adaptive controller thường nên áp dụng tỷ lệ ở nơi root trace được tạo, hoặc tại ranh giới đã được chọn làm điểm quyết định. Các dịch vụ downstream tiếp tục theo parent context. Nếu một service bỏ qua parent decision và tự sampling độc lập, trace có thể bị phân mảnh.

Với message queue và tác vụ bất đồng bộ, cần inject/extract trace context qua message metadata. Nếu consumer bắt đầu trace mới, có thể dùng span link để biểu diễn quan hệ với trace tạo message. Chính sách sampling cho consumer cần được thiết kế rõ ràng; không nên giả định trace flags tự truyền qua broker nếu ứng dụng không đưa context vào message.

## 6. Tail sampling thích ứng ở Collector

Tail sampling đợi nhận span rồi mới quyết định giữ hay loại trace. Nó phù hợp khi muốn ưu tiên trace lỗi, trace chậm hoặc trace chứa thuộc tính đặc biệt. Trong Jaeger v2, Collector pipeline có thể sử dụng tail sampling processor nếu bản dựng có component tương ứng.

Khác với head sampling, tail sampling cần nhận dữ liệu trước khi quyết định. Vì vậy:

- SDK/agent phải gửi đủ span ứng viên đến Collector; head sampling upstream không được loại mất trace mà tail sampler cần đánh giá.
- Span của cùng trace phải được định tuyến đến cùng sampler khi có nhiều Collector replica.
- Tail sampler cần đủ bộ nhớ và thời gian chờ để thu thập các span đến muộn.
- Sau quyết định, batch và exporter chuyển các trace được giữ đến storage.

Tail sampling có thể kết hợp policy giữ lỗi/độ trễ với policy xác suất hoặc giới hạn lưu lượng. Tuy nhiên, một policy `rate_limiting` hay `probabilistic` tự nó không nhất thiết là bộ điều khiển thích ứng. Adaptive behavior đòi hỏi có vòng phản hồi quan sát lưu lượng và cập nhật policy/rate theo mục tiêu. Khả năng cập nhật policy động phụ thuộc processor, phiên bản và cơ chế cấu hình; nếu không hỗ trợ hot reload, cần triển khai thay đổi theo cách an toàn đã được kiểm thử.

## 7. Kết hợp mục tiêu lưu lượng với ưu tiên trace lỗi

Nếu chỉ giảm sampling đồng đều khi tải tăng, trace lỗi cũng có thể bị bỏ. Một thiết kế tốt tách ngân sách thông thường và chính sách ưu tiên:

- Giữ một tỷ lệ hoặc ngân sách cơ bản cho traffic bình thường.
- Ưu tiên trace có status `ERROR` hoặc latency vượt ngưỡng bằng tail sampling khi Collector nhận được span.
- Dành ngân sách riêng cho service quan trọng hoặc luồng nghiệp vụ có yêu cầu kiểm toán.
- Giới hạn tổng dung lượng để chính sách ưu tiên không làm storage vượt capacity.

Không nên hứa rằng mọi trace lỗi đều được giữ nếu head sampling đã loại trace trước Collector. Nếu cần tail sampling bảo đảm nhìn thấy lỗi, hãy để dữ liệu ứng viên đến Collector, rồi mới áp dụng policy. Ngay cả khi đó, Collector vẫn có thể drop dữ liệu do quá tải, queue đầy hoặc storage lỗi; cần giám sát các giới hạn này.

## 8. Ví dụ thiết kế policy thích ứng

Bảng sau minh họa một policy controller theo mục tiêu 200 trace/giây cho một service:

| Tình trạng đầu vào | Tốc độ quan sát | Tỷ lệ đề xuất | Tốc độ trace dự kiến |
|---|---:|---:|---:|
| Thấp hơn mục tiêu | 100 trace/s | 100% | 100 trace/s |
| Tăng tải | 500 trace/s | 40% | 200 trace/s |
| Cao | 2.000 trace/s | 10% | 200 trace/s |
| Rất cao | 10.000 trace/s | 2% | 200 trace/s |

Các tỷ lệ trên là phép tính lý tưởng theo tốc độ đầu vào tức thời. Trong thực tế, controller cần làm mượt số liệu, đặt tỷ lệ tối thiểu/tối đa và xét độ trễ cập nhật. Cũng cần tính riêng số span/trace và kích thước dữ liệu; cùng 200 trace/s nhưng trace dài hơn có thể tốn storage nhiều hơn.

Một policy khái niệm có thể gồm:

```yaml
adaptive_sampling_policy:
  service: checkout-api
  target_traces_per_second: 200
  min_probability: 0.01
  max_probability: 1.0
  observation_window: 60s
  smoothing: ewma
  max_change_per_update: 0.20
  update_interval: 30s
  parent_based: true
  priority_rules:
    keep_errors: true
    slow_trace_threshold_ms: 1000
```

Đây là cấu trúc minh họa cho một bộ điều khiển do nền tảng triển khai, không phải schema chuẩn của Jaeger v2 hay OpenTelemetry Collector. Các field cần được ánh xạ vào control plane/remote configuration thực tế. Không đặt khối này trực tiếp vào cấu hình Jaeger với kỳ vọng Collector tự hiểu.

## 9. Làm mượt và tránh dao động tỷ lệ

Nếu controller tính sampling probability từ một cửa sổ quá ngắn, traffic spike vài giây có thể khiến tỷ lệ giảm sâu; ngay sau đó tỷ lệ tăng lại và gây dao động. Một số kỹ thuật giúp ổn định:

- **Cửa sổ quan sát:** tính tốc độ trung bình trên khoảng thời gian đủ dài để tránh phản ứng với từng request.
- **EWMA:** làm mượt số liệu để trọng số gần đây cao hơn nhưng vẫn giữ xu hướng.
- **Hysteresis:** chỉ cập nhật khi sai lệch so với mục tiêu vượt một ngưỡng, tránh thay đổi liên tục quanh điểm cân bằng.
- **Rate limit cho thay đổi policy:** giới hạn mức tăng/giảm sampling probability trong mỗi lần cập nhật.
- **Cooldown:** chờ đủ lâu sau một lần đổi policy trước khi điều chỉnh tiếp.
- **Min/max probability:** không giảm xuống 0 nếu vẫn cần dữ liệu cơ bản; không tăng vượt 1.

Controller cũng cần xử lý dữ liệu thiếu hoặc metric trễ. Nếu không có số liệu mới, nên giữ policy an toàn gần nhất hoặc chuyển sang một giá trị dự phòng đã xác định; không nên tự suy ra traffic bằng 0.

## 10. Chia ngân sách theo service và môi trường

Một tỷ lệ chung cho toàn hệ thống có thể khiến service lưu lượng lớn chiếm gần hết ngân sách, trong khi service ít traffic nhưng quan trọng lại không có đủ trace. Có thể phân bổ mục tiêu theo:

- Service hoặc nhóm service.
- Môi trường như production, staging và development.
- Mức độ quan trọng của luồng nghiệp vụ.
- Kích thước trace hoặc chi phí lưu trữ ước lượng.
- Quy định retention và yêu cầu điều tra.

Không nên tạo một policy riêng cho từng user ID hoặc request ID. Các chiều có cardinality cao làm tăng độ phức tạp của controller và khiến ngân sách bị phân mảnh. Ưu tiên các nhóm ổn định như `service.name`, `deployment.environment.name`, namespace hoặc operation đã chuẩn hóa.

Khi một trace đi qua nhiều service, tránh áp quota độc lập ở từng hop mà không xét parent context. Có thể quản lý sampling theo service khởi tạo trace, sau đó để parent-based decision truyền tiếp. Nếu cần phân bổ ngân sách theo service downstream, hãy dùng policy có hiểu quan hệ trace và kiểm thử tính toàn vẹn của trace trước khi áp dụng.

## 11. Tích hợp với pipeline Jaeger v2

Một luồng triển khai phổ biến:

```mermaid
flowchart LR
    A[Java/Go/Node SDK] -->|OTLP| B[Jaeger v2 Collector pipeline]
    B --> C[Processor và tail sampling nếu dùng]
    C --> D[Jaeger storage exporter]
    D --> E[(Trace storage)]
    E --> F[Jaeger Query/UI]
    G[Metrics và telemetry] --> H[Adaptive controller]
    H --> I[SDK remote config hoặc Collector policy]
    I --> A
    I --> B
```

Jaeger v2 chịu trách nhiệm nhận, xử lý, lưu và truy vấn trace. Adaptive controller có thể nằm trong nền tảng quan sát riêng và cập nhật SDK/Collector qua cơ chế cấu hình được hỗ trợ. Cần xác định rõ thành phần nào sở hữu policy, ai được phép thay đổi, cách rollback và cách phát hiện cấu hình không được áp dụng.

Không phải mọi OpenTelemetry SDK hoặc Java agent đều hỗ trợ thay sampler đang chạy qua một API chuẩn chung. Nếu SDK chỉ đọc sampler lúc khởi tạo, việc thay tỷ lệ có thể cần rollout/restart hoặc một cơ chế cấu hình riêng của tổ chức. Hãy kiểm tra khả năng thật của phiên bản trước khi thiết kế vòng điều khiển.

## 12. Theo dõi hiệu quả của adaptive sampling

Để biết policy có đạt mục tiêu hay không, cần đo cả đầu vào lẫn đầu ra:

| Chỉ số | Ý nghĩa | Dùng để |
|---|---|---|
| Incoming traces/s | Tốc độ trace đầu vào | Ước lượng tải cần xử lý |
| Sampled traces/s | Số trace được chọn | So sánh với target trace rate |
| Exported spans/s | Số span gửi ra | Ước lượng tải exporter/storage |
| Dropped/refused spans | Span bị từ chối hoặc loại | Phát hiện mất dữ liệu ngoài sampling policy |
| Sampling probability | Tỷ lệ đang áp dụng | Kiểm tra controller đã cập nhật chưa |
| Export queue utilization | Mức sử dụng queue | Phát hiện exporter/storage không theo kịp |
| Storage write latency/errors | Độ trễ và lỗi ghi storage | Xác định backend có phải nút thắt |
| Error/slow trace retention | Tỷ lệ trace lỗi/chậm được giữ | Kiểm tra chất lượng điều tra |

Phân biệt trace bị loại có chủ đích do sampling với span bị mất do lỗi. Nếu chỉ theo dõi tổng số trace trong Jaeger, không thể biết giảm dữ liệu là do policy hay do exporter/Collector/storage gặp sự cố.

## 13. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Sampling rate không đổi dù traffic tăng | SDK không hỗ trợ hot reload hoặc controller chưa phân phối config | Kiểm tra khả năng cập nhật sampler, trạng thái config và rollout |
| Tốc độ trace dao động mạnh | Cửa sổ đo ngắn, thiếu smoothing hoặc update quá thường xuyên | Dùng EWMA, hysteresis, cooldown và giới hạn thay đổi |
| Trace chỉ có span của service đầu | Downstream không dùng parent-based sampling hoặc propagation bị đứt | Kiểm tra `traceparent`, sampler và proxy |
| Trace lỗi không được giữ | Head sampling đã loại trace trước Collector | Gửi dữ liệu ứng viên đến tail sampler và kiểm tra policy lỗi |
| Storage vẫn quá tải dù target trace/s đạt | Số span/trace hoặc kích thước trace tăng | Theo dõi spans/s, bytes/s và điều chỉnh mục tiêu theo chi phí thực |
| Collector thiếu span khi tail sampling | Trace bị phân tán giữa nhiều replica hoặc span đến muộn | Routing theo trace ID, tăng capacity/decision wait phù hợp |
| Controller giảm sampling quá thấp | Metric đầu vào sai, thiếu dữ liệu hoặc không có min probability | Xác thực metric, đặt giới hạn dưới và policy dự phòng |
| Một service chiếm toàn bộ ngân sách | Không có quota hoặc phân bổ theo service | Chia target theo nhóm service và mức độ quan trọng |
| Trace bị mất nhưng sampling rate không đổi | Exporter queue đầy, receiver refused hoặc storage lỗi | Kiểm tra dropped/refused spans và toàn pipeline |

## 14. Thực hành tốt

- Định nghĩa mục tiêu bằng trace/s, span/s hoặc bytes/s trước khi chọn sampling probability.
- Theo dõi lưu lượng thực tế theo service và môi trường; không dùng một tỷ lệ cố định cho mọi tải nếu yêu cầu thay đổi.
- Giữ một sampling probability tối thiểu và tối đa; giới hạn tốc độ thay đổi policy.
- Dùng smoothing, hysteresis và cooldown để tránh dao động.
- Với head sampling, cập nhật sampler ở root service và dùng parent-based sampling cho downstream.
- Với tail sampling, bảo đảm Collector nhận đủ span, định tuyến cùng trace đến cùng sampler và cấp đủ bộ nhớ.
- Giữ policy ưu tiên cho trace lỗi/chậm, nhưng tính cả ngân sách và capacity storage.
- Không coi `rate_limiting` hoặc `probabilistic` processor đơn lẻ là adaptive controller nếu không có vòng phản hồi cập nhật policy.
- Kiểm tra SDK/agent có hỗ trợ hot reload hoặc remote config trước khi thiết kế cập nhật runtime.
- Đo incoming, sampled, exported, dropped, queue và storage errors để phân biệt sampling có chủ đích với mất dữ liệu.
- Thử nghiệm policy theo từng service, có rollback và theo dõi chất lượng trace trước khi mở rộng.

## 15. Tóm tắt

Adaptive sampling điều chỉnh xác suất giữ trace theo lưu lượng quan sát và mục tiêu vận hành như trace/giây, span/giây hoặc dung lượng dữ liệu. Bộ điều khiển đo tải, làm mượt số liệu, tính tỷ lệ trong giới hạn và phân phối policy cho SDK hoặc Collector. Head sampling giảm dữ liệu sớm nhưng cần parent-based propagation để các service giữ cùng quyết định; tail sampling có thể ưu tiên trace lỗi/chậm nhưng cần nhận đủ span và định tuyến cùng trace đến một sampler.

Trong Jaeger v2, OTLP đưa trace vào pipeline để xử lý và lưu trữ. Cơ chế tự điều chỉnh tỷ lệ cần được thiết kế cùng SDK/Collector và control plane thực tế; không nên giả định Jaeger tự thay đổi sampling rate. Theo dõi cả số trace/span được chọn lẫn dữ liệu bị drop, queue và storage giúp bảo đảm mục tiêu lưu lượng không làm mất khả năng điều tra sự cố.
