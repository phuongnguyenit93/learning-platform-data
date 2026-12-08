# Phối hợp head sampling với tail sampling và các thiên lệch phân tích

Head sampling và tail sampling ra quyết định ở hai thời điểm khác nhau trong vòng đời trace. Head sampling quyết định giữ hay loại trace ngay khi span gốc được tạo, trước khi biết toàn bộ kết quả xử lý. Tail sampling chờ nhận các span của trace trong Collector rồi quyết định dựa trên thông tin đã quan sát, chẳng hạn trace có lỗi, thời gian xử lý dài hoặc thuộc nhóm cần theo dõi.

Kết hợp hai cách lấy mẫu có thể cân bằng chi phí ingest với nhu cầu giữ trace quan trọng. Tuy nhiên, một quyết định head sampling loại trace khỏi ứng dụng sẽ khiến tail sampler không bao giờ nhìn thấy trace đó. Chính sách tail sampling cũng tạo ra tập trace có phân bố khác với lưu lượng thật: trace lỗi hoặc chậm có thể được giữ với xác suất cao hơn trace bình thường. Nếu dùng trực tiếp tập trace đã lấy mẫu để tính tỷ lệ lỗi, latency percentile hoặc mức sử dụng dịch vụ, kết quả có thể thiên lệch.

Trong Jaeger v2, trace đến qua OTLP và được xử lý trong traces pipeline trước khi ghi vào storage. Head sampling thường nằm ở OpenTelemetry SDK hoặc Java agent trong ứng dụng; tail sampling thường được đặt tại OpenTelemetry Collector gateway trước Jaeger, hoặc trong pipeline Jaeger v2 nếu bản phân phối đang dùng có component tương ứng. Bài học này giải thích cách phối hợp hai giai đoạn, tính xác suất giữ trace, định tuyến theo TraceId và đánh giá các thiên lệch phân tích.

## 1. Hai thời điểm lấy mẫu

### 1.1. Head sampling

Head sampler ra quyết định khi span gốc của trace được tạo. Ở thời điểm đó, hệ thống chưa biết request sẽ thành công hay thất bại, có gọi database chậm hay không, hoặc tổng thời gian của toàn trace sẽ bao nhiêu.

Head sampling thường dùng một tỷ lệ dựa trên TraceId. Ví dụ, cấu hình tỷ lệ 10% có nghĩa là SDK giữ một phần trace theo quy tắc lấy mẫu xác định; khi dùng parent-based sampler, các span con tiếp tục quyết định của parent để trace không bị chia thành những phần có sampling flag khác nhau.

Ưu điểm:

- Giảm số span được tạo và export từ ứng dụng.
- Giảm băng thông tới Collector hoặc Jaeger.
- Giảm chi phí xử lý và lưu trữ ở phía sau.
- Đơn giản và ít cần bộ nhớ tập trung để giữ các trace đang diễn ra.

Giới hạn:

- Không thể ưu tiên trace vì lỗi hoặc latency cao nếu các dấu hiệu đó chỉ xuất hiện sau khi request hoàn thành.
- Trace bị loại ở SDK không tới được Collector, nên tail sampler không thể khôi phục.
- Tỷ lệ head sampling thấp làm giảm khả năng quan sát chi tiết và có thể bỏ qua sự cố hiếm; tỷ lệ cao giữ được nhiều trace hơn nhưng tăng chi phí ingest và lưu trữ.

### 1.2. Tail sampling

Tail sampler trì hoãn quyết định cho tới khi đã nhận một phần hoặc phần lớn span của trace. Nó có thể giữ trace theo tiêu chí xuất hiện ở cuối quá trình xử lý:

- Có span mang status ERROR.
- Tổng thời gian trace vượt ngưỡng.
- Có thuộc tính nghiệp vụ hoặc service cụ thể.
- Có một loại operation cần điều tra.
- Được chọn ngẫu nhiên làm mẫu nền để giữ một phần trace bình thường.

Ví dụ, có thể giữ 100% trace có lỗi, giữ trace chậm hơn một giây và giữ ngẫu nhiên 5% trace còn lại. Cách này giúp tập trung storage vào các trường hợp có giá trị chẩn đoán cao.

Tail sampling cần giữ trạng thái của các trace đang chờ quyết định. Nó sử dụng bộ nhớ, phải chờ một khoảng thời gian và cần nhận được span của cùng trace tại cùng một sampler instance. Nếu span đến trễ sau khi quyết định đã được đưa ra, dữ liệu có thể không được xử lý như mong muốn.

### 1.3. So sánh

| Tiêu chí | Head sampling | Tail sampling |
|---|---|---|
| Thời điểm quyết định | Khi tạo span gốc | Sau khi Collector nhận span |
| Thông tin có thể dùng | TraceId, parent decision, thuộc tính có sẵn lúc bắt đầu | Lỗi, latency, span attribute và các span đã nhận |
| Có thể ưu tiên trace lỗi | Không nếu lỗi chỉ xuất hiện sau đó | Có, nếu span lỗi tới trước khi ra quyết định |
| Giảm traffic từ ứng dụng | Có | Không; trace đã được gửi tới Collector |
| Yêu cầu bộ nhớ tập trung | Thấp | Cần lưu trạng thái trace chờ quyết định |
| Nhạy với span đến trễ | Không phải chờ toàn trace | Có |
| Yêu cầu định tuyến theo TraceId | Parent-based decision cần nhất quán qua service | Mọi span của trace cần tới cùng tail sampler |
| Mục tiêu thường gặp | Giảm chi phí sớm | Chọn trace theo kết quả thực tế |

~~~mermaid
flowchart LR
    A["Request bắt đầu"] --> B["SDK tạo root span"]
    B --> C{"Head sampler"}
    C -->|"Loại"| X["Không export trace"]
    C -->|"Giữ"| D["SDK export OTLP"]
    D --> E["Collector nhận span"]
    E --> F["Gom các span theo TraceId"]
    F --> G{"Tail sampler"}
    G -->|"Giữ"| H["Jaeger storage pipeline"]
    G -->|"Loại"| Y["Bỏ trace"]
    H --> I["Jaeger UI / Query"]
~~~

Điểm quan trọng nhất: tail sampling chỉ lựa chọn trong tập trace đã tới Collector. Nếu head sampler loại một trace, các chính sách tail sampling không thể nhìn thấy lỗi hoặc latency của trace đó.

## 2. Giữ quyết định sampling nhất quán qua các service

Trong hệ thống nhiều service, root span thường bắt đầu tại edge hoặc service nhận request đầu tiên. Các service phía sau nhận traceparent và tiếp tục trace context.

Nếu mỗi service tự lấy mẫu độc lập, một trace có thể bị cắt thành nhiều đoạn: service A giữ span, service B loại span hoặc ngược lại. Hãy dùng parent-based sampler để các span con tuân theo quyết định của parent. Ví dụ với tỷ lệ 20% cho root trace:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.20
~~~

Với cấu hình này, root span dùng tỷ lệ TraceId 20%; các span có parent sampled hoặc non-sampled tuân theo quyết định tương ứng. Cần cấu hình đồng nhất cho các SDK và agent trong cùng luồng. W3C Trace Context truyền sampling flag trong traceparent; các service cần tiếp tục xử lý quyết định đó đúng cách.

Head sampling theo parent-based giúp giữ tính nhất quán, nhưng cũng có nghĩa là một trace bị loại ở root sẽ không xuất hiện ở các service phía sau. Không thể cấu hình một downstream service tự giữ lại toàn bộ trace lỗi nếu upstream đã không gửi context sampled và SDK của downstream tuân thủ quyết định parent.

### 2.1. Hai chiến lược phối hợp

**Chiến lược A — Gửi tất cả tới tail sampler**

Cấu hình SDK để giữ trace ở head, rồi để Collector quyết định theo toàn trace. Trong môi trường có chính sách phù hợp, có thể dùng:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_always_on
~~~

Với cấu hình này, root trace được giữ ở SDK và các span con tiếp tục quyết định của parent. Collector nhận trace ứng viên và áp dụng chính sách tail sampling. Cách này có khả năng chọn trace lỗi hoặc chậm tốt hơn vì các span không bị loại trước khi đến Collector. Đổi lại, ứng dụng phải export lượng dữ liệu lớn hơn, Collector phải nhận và giữ nhiều trace đang chờ, và mạng ingest vẫn chịu tải gần với lưu lượng gốc.

**Chiến lược B — Head prefilter rồi tail sampling**

Dùng tỷ lệ head sampling để giảm traffic trước Collector, sau đó tail sampler chọn trong tập còn lại. Ví dụ root trace được giữ 20%, tail sampler giữ toàn bộ lỗi trong nhóm đó và giữ thêm 5% mẫu nền của nhóm không khớp điều kiện lỗi/latency.

Cách này tiết kiệm chi phí hơn nhưng không thể bảo đảm giữ tất cả lỗi của toàn hệ thống. Một trace lỗi đã bị head sampler loại sẽ không bao giờ được tail sampler xét tới.

| Mục tiêu | Chiến lược phù hợp |
|---|---|
| Ưu tiên phát hiện mọi lỗi trong giới hạn năng lực ingest | Gửi đủ trace tới tail sampler |
| Giảm chi phí mạng và Collector | Head prefilter rồi tail sampling |
| Giữ một mẫu nền để phân tích hành vi bình thường | Thêm probabilistic policy ở tail sampler |
| Sự cố hiếm cần quan sát đầy đủ | Tránh head sampling thấp trước khi có tail decision |
| Lưu lượng rất lớn, chi phí bị giới hạn | Định lượng head rate, tail rate và sai lệch chấp nhận được |

Không có cấu hình sampling nào đồng thời giữ toàn bộ trace lỗi, giảm mạnh traffic từ SDK và không cần tài nguyên bổ sung. Phải xác định ưu tiên giữa khả năng phát hiện, độ đầy đủ của trace và chi phí.

## 3. Cấu hình tail sampling trong OpenTelemetry Collector

Tail sampling processor thường được cung cấp bởi OpenTelemetry Collector Contrib hoặc một distribution có đóng gói processor này. Cần kiểm tra component có trong image đang dùng. Jaeger v2 dựa trên OpenTelemetry Collector và có thể cấu hình receiver, processor, exporter theo pipeline; nếu Jaeger binary không chứa tail sampling processor mong muốn, đặt một Collector Contrib riêng trước Jaeger.

Ví dụ pipeline Collector nhận OTLP, giữ trace lỗi, trace chậm và thêm mẫu nền 5%:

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
    limit_mib: 2048
    spike_limit_mib: 512

  tail_sampling:
    decision_wait: 15s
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

      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/jaeger]
~~~

Các policy trong ví dụ được đánh giá để giữ trace nếu thỏa ít nhất một policy. Vì vậy, trace có status ERROR được giữ; trace có latency vượt 1.000 ms cũng được giữ; các trace không khớp hai điều kiện trên vẫn có thể được giữ ngẫu nhiên theo mẫu nền 5%.

Cấu hình này là ví dụ khởi đầu, không phải giá trị tài nguyên mặc định cho production. Tên component và các trường cấu hình phải khớp phiên bản Collector Contrib đang chạy. Nếu pipeline nằm trong Jaeger v2, xác nhận Jaeger distribution có component tail_sampling và hỗ trợ các policy tương ứng.

### 3.1. Ý nghĩa các tham số chính

| Tham số | Ý nghĩa | Điều cần cân nhắc |
|---|---|---|
| **decision_wait** | Thời gian chờ trước khi quyết định cho trace | Đủ thời gian nhận span từ các service chậm hoặc bất đồng bộ |
| **num_traces** | Số trace processor có thể giữ trong trạng thái chờ | Phải đủ cho số trace đồng thời ở giờ cao điểm |
| **expected_new_traces_per_sec** | Ước lượng số trace mới mỗi giây để cấp phát cấu trúc dữ liệu | Dùng số liệu ingest thực tế và chừa headroom |
| **status_code policy** | Chọn trace có span status khớp | Chỉ hiệu quả nếu span lỗi đã được export |
| **latency policy** | Chọn trace vượt ngưỡng thời gian | Cần đủ span để tính thời gian trace |
| **probabilistic policy** | Chọn một tỷ lệ trace làm mẫu | Dùng làm baseline và ghi rõ tỷ lệ |

decision_wait quá ngắn có thể khiến tail sampler ra quyết định trước khi nhận span quan trọng. Quá dài làm tăng số trace đang chờ và mức sử dụng bộ nhớ. num_traces không phải số trace lưu trong Jaeger storage; nó là năng lực giữ trace đang chờ quyết định trong processor.

Ước lượng sơ bộ số trace đang chờ có thể bắt đầu bằng:

\[
N_{\text{pending}} \approx \lambda_{\text{traces}} \times T_{\text{decision}}
\]

Trong đó \(\lambda_{\text{traces}}\) là số trace mới mỗi giây và \(T_{\text{decision}}\) là thời gian chờ tính bằng giây. Ví dụ 800 trace/giây với decision_wait 15 giây có thể tạo khoảng 12.000 trace đang chờ ở tải ổn định. Cần cộng thêm burst, trace đến muộn, kích thước span và overhead của processor; không đặt num_traces đúng bằng kết quả tính sơ bộ.

### 3.2. Thứ tự processor

Đặt memory limiter trước tail sampling để kiểm soát bộ nhớ của Collector. Tail sampling cần giữ dữ liệu trace đang chờ; batch thường được đặt sau tail sampling để gom những trace đã được quyết định giữ trước khi export.

Pipeline minh họa:

1. OTLP receiver nhận span.
2. Memory limiter bảo vệ process trước áp lực bộ nhớ.
3. Tail sampler gom span theo TraceId và quyết định giữ/bỏ.
4. Batch processor gom dữ liệu được giữ.
5. OTLP exporter gửi dữ liệu tới Jaeger.
6. Jaeger tiếp tục xử lý và ghi storage.

Batch trước tail sampling có thể làm thay đổi thời điểm span tới processor và tăng độ trễ quyết định; hãy kiểm tra thứ tự và hành vi theo cấu hình Collector thực tế.

## 4. Định tuyến tất cả span của một trace tới cùng tail sampler

Tail sampling chỉ chính xác khi processor có đủ span của trace cần xét. Nếu một trace có span từ nhiều service nhưng các span được gửi tới nhiều Collector replica khác nhau, mỗi replica chỉ nhìn thấy một phần trace. Một replica có thể không thấy span lỗi; replica khác có thể không thấy span gốc hoặc thời gian đầy đủ.

Kubernetes Service thông thường cân bằng kết nối tới các pod, nhưng không đảm bảo mọi span cùng TraceId đều tới cùng tail sampling instance. Cần một tầng định tuyến nhất quán theo TraceId.

~~~mermaid
flowchart LR
    A["SDK service A"] --> AG["Agent / upstream Collector"]
    B["SDK service B"] --> AG
    C["SDK service C"] --> AG
    AG --> LB["TraceId-aware routing"]
    LB --> T1["Tail sampler 1"]
    LB --> T2["Tail sampler 2"]
    T1 --> J["Jaeger v2"]
    T2 --> J
~~~

Các phương án:

- Dùng load-balancing exporter hoặc gateway có routing key là TraceId để định tuyến span cùng trace tới cùng Collector.
- Dùng tầng agent hoặc Collector upstream làm điểm nhận gần ứng dụng, sau đó chuyển tiếp qua consistent hashing.
- Tránh để các ứng dụng gửi trực tiếp tới nhiều tail-sampling replica được cân bằng ngẫu nhiên nếu không có đảm bảo affinity theo TraceId.

Với hệ thống có nhiều replica, cần kiểm thử routing khi scale up/down, pod restart và thay đổi endpoint. Hash ring thay đổi có thể khiến span của trace đang diễn ra được gửi tới instance khác. Hãy chọn decision_wait và cơ chế routing phù hợp với thời gian sống trace, đồng thời giám sát số trace thiếu span hoặc bị quyết định không đầy đủ.

## 5. Xác suất giữ trace khi kết hợp hai tầng

Khi head sampling và tail sampling được áp dụng nối tiếp, xác suất cuối cùng một trace được giữ là xác suất qua head sampling nhân với xác suất tail sampling có điều kiện trên tập đã qua head.

\[
P(\text{giữ cuối}) = P(\text{qua head}) \times P(\text{qua tail}\mid\text{qua head})
\]

Ví dụ:

- Head sampling giữ 20% trace gốc.
- Trong số trace tới Collector, tail sampler giữ 100% trace lỗi.
- Trace không lỗi và không chậm được giữ theo baseline 5%.

Với trace bình thường, xác suất giữ cuối là:

\[
0.20 \times 0.05 = 0.01 = 1\%
\]

Với trace lỗi, nếu tail policy giữ 100% trace lỗi đã tới Collector:

\[
0.20 \times 1.00 = 0.20 = 20\%
\]

Như vậy, dù tail sampler giữ mọi trace lỗi mà nó nhìn thấy, toàn hệ thống vẫn chỉ giữ kỳ vọng 20% trace lỗi vì 80% đã bị head sampler loại trước đó.

Nếu cần giữ 100% trace lỗi, phải cho các trace có khả năng lỗi đi tới tail sampler. Head sampler không thể biết trước một request sẽ lỗi ở cuối luồng. Có thể gửi tất cả trace tới Collector, hoặc thiết kế head policy theo phân vùng workload có rủi ro đã biết, nhưng cách phân vùng đó vẫn không bảo đảm bắt được lỗi hiếm ngoài nhóm được chọn.

### 5.1. Tính tỷ lệ theo nhiều policy

Giả sử tail sampler có hai nhóm:

- Nhóm A: trace lỗi hoặc chậm, được giữ nếu khớp policy.
- Nhóm B: trace còn lại, được chọn ngẫu nhiên 5%.

Nếu head rate là 20%, tail rate của nhóm A là 100%, nhóm B là 5%, thì:

| Loại trace | Head rate | Tail rate có điều kiện | Xác suất giữ cuối |
|---|---:|---:|---:|
| Lỗi hoặc chậm | 20% | 100% | 20% |
| Bình thường | 20% | 5% | 1% |

Đây là xác suất kỳ vọng khi head sampling độc lập với outcome và các policy hoạt động như giả định. Nếu head sampling được phân tầng theo service, tenant, route hoặc thời gian, cần tính xác suất riêng cho từng nhóm. Nếu nhiều policy tail chồng lấp, xác suất giữ cuối không thể tính bằng cách cộng tỷ lệ từng policy; phải xét hợp của các điều kiện và xác suất giao nhau.

## 6. Thiên lệch phân tích do sampling

Sampling làm giảm số trace cần lưu, nhưng cũng thay đổi phân bố trace mà người vận hành nhìn thấy. Cần phân biệt hai mục tiêu:

1. **Tìm nguyên nhân sự cố:** có thể cố ý ưu tiên lỗi, trace chậm và nhóm service quan trọng.
2. **Ước lượng hành vi toàn hệ thống:** cần mẫu có xác suất lựa chọn đã biết và phù hợp với phép phân tích.

Một tập trace được chọn để chẩn đoán không nhất thiết đại diện cho toàn bộ lưu lượng.

### 6.1. Survivorship bias — thiên lệch sống sót

Nếu tail sampler giữ 100% trace lỗi và chỉ 5% trace bình thường, Jaeger UI sẽ hiển thị tỷ lệ lỗi cao hơn tỷ lệ thực tế. Người phân tích dễ kết luận hệ thống thường xuyên lỗi vì các trace thành công ít xuất hiện hơn.

Ví dụ hệ thống xử lý 100.000 request:

- 1.000 request lỗi.
- 99.000 request thành công.
- Tail sampler giữ toàn bộ 1.000 trace lỗi và 5% trace thành công.

Jaeger sẽ có khoảng 1.000 trace lỗi và 4.950 trace thành công. Trong tập đã lưu, tỷ lệ trace lỗi xấp xỉ:

\[
\frac{1000}{1000+4950} \approx 16.8\%
\]

Trong lưu lượng gốc, tỷ lệ lỗi chỉ là 1%. Trace được lấy mẫu phục vụ điều tra lỗi, nên tỷ lệ 16,8% không phải tỷ lệ lỗi production.

### 6.2. Latency bias — thiên lệch latency

Nếu tail policy ưu tiên trace chậm, phân bố duration trong Jaeger sẽ bị kéo về phía latency cao. P95 hoặc p99 tính từ trace được giữ sẽ không phản ánh percentile của toàn bộ request.

Ví dụ, nếu giữ tất cả trace trên một giây và chỉ 1% trace nhanh hơn ngưỡng, tập trace đã lưu sẽ chứa phần lớn request chậm. Điều này hữu ích để xem chi tiết những request bất thường nhưng không dùng trực tiếp để báo cáo p95 toàn hệ thống.

Hãy dùng metrics latency được thu thập với phương pháp phù hợp để tính percentile toàn lưu lượng. Trace giúp giải thích vì sao một request chậm, còn metrics phù hợp hơn để tổng hợp phân bố latency ở quy mô lớn.

### 6.3. Head sampling và sai số của mẫu ngẫu nhiên

Head sampling theo TraceId với tỷ lệ cố định có thể tạo mẫu gần ngẫu nhiên nếu hash và chính sách không phụ thuộc vào outcome. Khi phân tích số lượng, cần biết sampling probability. Nếu giữ 10% trace, một ước lượng thô số trace gốc có thể nhân số đếm quan sát với 10, với điều kiện sampling đồng đều và không có thêm policy lọc khác.

Không áp dụng hệ số này cho tập trace tail-sampled theo lỗi/latency nếu xác suất giữ khác nhau theo nhóm. Một trace lỗi có thể được giữ 100% trong tập đã qua head; trace bình thường chỉ 5%. Dùng một hệ số chung sẽ ước lượng sai.

### 6.4. Service và tenant skew

Nếu các service có sampling rate khác nhau, so sánh số trace giữa chúng có thể gây hiểu nhầm. Service A có thể giữ 100% trace trong khi Service B chỉ giữ 1%. Việc A có nhiều trace hơn trong Jaeger không có nghĩa A nhận nhiều request hơn.

Tương tự, policy giữ toàn bộ trace của tenant ưu tiên nhưng lấy mẫu thấp ở tenant khác sẽ tạo phân bố tenant không đại diện. Cần ghi lại policy, tỷ lệ và phạm vi áp dụng để người đọc hiểu tập dữ liệu.

### 6.5. Incomplete trace bias — thiên lệch do trace không đầy đủ

Tail sampling chỉ có thể xét span đã đến processor trước thời điểm quyết định. Nếu một service export chậm, message consumer xử lý kéo dài hoặc một span đến sau decision_wait, sampler có thể đánh giá trace thiếu dữ liệu.

Hậu quả có thể gồm:

- Không thấy span lỗi nên trace không khớp policy error.
- Không đủ span để xác định latency toàn trace.
- Trace có vẻ kết thúc sớm hoặc thiếu service.
- Một trace được quyết định giữ/bỏ dựa trên phần dữ liệu không hoàn chỉnh.

Cần chọn decision_wait dựa trên phân bố thời gian hoàn tất trace và độ trễ export, không chỉ dựa trên thời gian xử lý HTTP thông thường. Với workflow bất đồng bộ kéo dài, cần xem xét liệu tail sampling có phù hợp hay cần sampling policy khác.

### 6.6. Rare-event bias — bỏ sót sự kiện hiếm

Head sampling ngẫu nhiên tỷ lệ thấp có thể bỏ qua một lỗi hiếm. Nếu một lỗi chỉ xảy ra ở một request trong hàng triệu request, mẫu 1% có xác suất cao không chứa lỗi đó. Tail sampling chỉ giúp nếu trace lỗi đã được gửi tới Collector.

Đối với sự kiện hiếm có mức độ quan trọng cao, cần kết hợp metrics/alerting, log có kiểm soát và chính sách sampling phù hợp. Không nên coi trace sampling là cơ chế phát hiện sự cố duy nhất.

## 7. Đọc trace đã lấy mẫu một cách có trách nhiệm

Khi mở Jaeger UI, hãy xem trace như một quan sát được chọn theo policy. Trước khi suy luận, xác định:

- Trace đến từ service, môi trường và phiên bản nào?
- SDK head sampler đang dùng tỷ lệ nào?
- Tail sampler có policy lỗi, latency, attribute hay baseline không?
- Policy có áp dụng khác nhau theo service, tenant hoặc route không?
- Trace có đủ span từ các service liên quan không?
- Trace được giữ do policy nào, nếu hệ thống có ghi lại thông tin quyết định?
- Có sampling rate hoặc xác suất giữ nào cần dùng khi ước lượng số lượng không?

Nếu backend hoặc pipeline không lưu lý do lấy mẫu, hãy ghi rõ phiên bản cấu hình sampling trong metadata triển khai, log cấu hình hoặc tài liệu vận hành. Không tự gán một sampling probability cố định cho mọi span khi thực tế policy có xác suất khác nhau.

Một trace được giữ vì lỗi có giá trị cao để chẩn đoán, nhưng không đại diện cho một request bất kỳ. Một trace được chọn ngẫu nhiên từ baseline có thể phù hợp hơn cho phân tích luồng thông thường, miễn là xác suất lấy mẫu được biết và không bị thay đổi giữa các nhóm mà không được ghi nhận.

## 8. Metrics và trace có vai trò khác nhau

Trace sampling trả lời câu hỏi “nên lưu chi tiết request nào?”. Metrics trả lời câu hỏi “hệ thống hoạt động thế nào trên toàn bộ hoặc một mẫu tổng hợp?”. Hai tín hiệu bổ trợ nhau.

| Câu hỏi vận hành | Nguồn phù hợp |
|---|---|
| Tỷ lệ request lỗi toàn hệ thống | Metrics counter hoặc RED metrics |
| P50/P95/P99 latency của toàn bộ traffic | Histogram metrics |
| Vì sao một request cụ thể chậm | Trace được giữ |
| Service nào trong trace gây lỗi | Trace và span status |
| Số trace được tail sampler giữ/bỏ | Collector internal metrics |
| Trace nào bị thiếu span | Trace inspection kết hợp metrics/log ở các chặng |

Không tính error rate hoặc percentile từ trace có policy ưu tiên lỗi/chậm nếu không hiệu chỉnh xác suất. Nếu cần phân tích trace thống kê, duy trì một baseline sample với sampling probability rõ ràng và tách khỏi tập trace được ưu tiên theo lỗi.

## 9. Vận hành tail sampling trên Kubernetes

Tail sampling cần trạng thái trace trong bộ nhớ. Khi chạy Collector gateway nhiều replica, phải định tuyến span cùng TraceId tới cùng replica. Chỉ tăng replicas sau một Kubernetes Service thông thường không tự bảo đảm điều này.

Mô hình phổ biến:

1. SDK hoặc agent Collector gửi span tới tầng routing.
2. Load balancing exporter định tuyến theo TraceId.
3. Tail sampling gateway giữ các span của trace trong decision window.
4. Gateway gửi trace được giữ tới Jaeger v2 qua OTLP.
5. Jaeger lưu trace vào backend và phục vụ query.

Các chỉ số nên giám sát:

- Số trace mới mỗi giây và số trace đang chờ quyết định.
- Bộ nhớ thực tế của Collector và số lần memory limiter từ chối dữ liệu.
- Số trace được giữ và bị loại theo policy.
- Span đến muộn hoặc trace không đủ dữ liệu nếu processor cung cấp metric tương ứng.
- Exporter failures, sending queue size/capacity và retry.
- Số replica, phân bố tải và thay đổi routing khi rollout.

Khi rolling update Collector gateway, trace đang chờ trong RAM có thể mất nếu pod bị dừng trước khi quyết định và export hoàn tất. Readiness, termination grace period và quy trình drain cần tính đến decision window và queue. Nếu yêu cầu độ bền cao, đánh giá cơ chế buffering/persistent queue phù hợp, nhưng lưu ý tail sampling state và persistent exporter queue là hai loại trạng thái khác nhau: queue bền vững không tự khôi phục toàn bộ trace đang chờ quyết định trong tail sampler.

## 10. Quy trình thiết kế sampling policy

### Bước 1: Xác định mục tiêu

Phân loại mục tiêu thành giảm chi phí ingest, giữ trace lỗi, điều tra latency, quan sát baseline hay đáp ứng yêu cầu kiểm toán. Một policy duy nhất hiếm khi tối ưu cho mọi mục tiêu.

### Bước 2: Đo lưu lượng đầu vào

Đo số trace/giây, số span/trace, kích thước span trung bình, burst và thời gian hoàn tất trace. Dùng số liệu thực tế để tính năng lực memory limiter, num_traces và decision_wait.

### Bước 3: Chọn head sampling

Nếu cần giảm traffic trước Collector, chọn tỷ lệ head sampling có thể chấp nhận. Dùng parent-based sampler để duy trì quyết định giữa các service. Nếu cần tail sampler thấy mọi trace lỗi, không loại trace ngẫu nhiên ở head trước khi tail decision.

### Bước 4: Chọn tail policy

Bắt đầu với các điều kiện rõ ràng như status ERROR, latency vượt ngưỡng và baseline probabilistic. Kiểm tra các policy kết hợp theo OR/AND đúng như cấu hình và phiên bản processor. Tránh tạo quá nhiều policy chồng lấp khó giải thích.

### Bước 5: Bảo đảm routing theo TraceId

Thiết kế agent/gateway hoặc load-balancing exporter để các span cùng TraceId tới cùng tail sampler. Kiểm thử khi nhiều service cùng gửi span và khi replica thay đổi.

### Bước 6: Ước lượng bộ nhớ và thời gian chờ

Tính sơ bộ trace pending theo tốc độ trace mới nhân decision window. Cộng headroom cho burst và trace dài. Theo dõi memory usage trong tải thử nghiệm trước khi triển khai production.

### Bước 7: Kiểm tra thiên lệch

Ghi lại xác suất head và tail theo nhóm. So sánh error rate và latency với metrics toàn lưu lượng. Không sử dụng tập trace ưu tiên lỗi/chậm như mẫu ngẫu nhiên.

### Bước 8: Kiểm thử sự cố

Mô phỏng span đến trễ, service mất kết nối, Collector restart, queue đầy, pod scale và rollout. Xác nhận hệ thống xử lý dữ liệu thiếu theo đúng kỳ vọng và dashboard thể hiện được số liệu dropped/failed.

## 11. Checklist triển khai

- [ ] Đã phân biệt head sampling và tail sampling theo thời điểm quyết định.
- [ ] Đã xác định head sampling loại trace nào trước khi tới Collector.
- [ ] Parent-based sampler được cấu hình nhất quán giữa các service.
- [ ] Đã chọn gửi tất cả trace tới tail sampler hay dùng head prefilter.
- [ ] Đã tính xác suất giữ cuối theo từng nhóm trace.
- [ ] Tail sampling processor có trong Collector distribution đang triển khai.
- [ ] Policy lỗi, latency và baseline có mục tiêu rõ ràng.
- [ ] Memory limiter đứng trước tail sampler và tài nguyên được đo theo tải.
- [ ] decision_wait đủ cho thời gian đến span thực tế.
- [ ] num_traces và expected trace rate phù hợp với giờ cao điểm.
- [ ] Tất cả span cùng TraceId được định tuyến tới cùng tail sampler.
- [ ] Đã kiểm tra hành vi khi span đến trễ hoặc trace thiếu span.
- [ ] Đã ghi nhận sampling policy và tỷ lệ theo service/tenant/environment.
- [ ] Không dùng tập trace ưu tiên lỗi/chậm để tính trực tiếp error rate hoặc percentile toàn hệ thống.
- [ ] Metrics toàn lưu lượng được dùng để tính tỷ lệ lỗi và latency percentile.
- [ ] Đã kiểm thử restart, scale và rollout Collector gateway.

## Tài liệu tham khảo

- [OpenTelemetry Collector — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Trace SDK — Sampling specification](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Load Balancing Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
