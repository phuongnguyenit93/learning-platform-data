# Định tuyến các span cùng trace về cùng nơi quyết định tail sampling

Tail sampling chỉ đưa ra quyết định đáng tin cậy khi một bộ xử lý nhìn thấy đủ các span của cùng trace. Một request phân tán có thể đi qua nhiều dịch vụ, mỗi dịch vụ gửi span tới một collector replica khác nhau. Nếu các replica tự quyết định sampling độc lập, một trace có thể bị chia thành nhiều phần: collector thứ nhất chỉ thấy span gốc, collector thứ hai chỉ thấy span gọi database, còn collector thứ ba chỉ thấy span ở dịch vụ thanh toán. Mỗi nơi đều thiếu thông tin để đánh giá toàn bộ trace.

Trong Jaeger v2, pipeline xử lý dựa trên OpenTelemetry Collector. Cách tổ chức phổ biến là dùng một tầng nhận OTLP làm điểm phân phối, định tuyến theo trace ID tới một collector thuộc tầng tail sampling, rồi mới áp dụng chính sách và ghi dữ liệu được giữ lại vào Jaeger storage. Cơ chế định tuyến cần duy trì tính nhất quán: mọi span mang cùng trace ID phải đến cùng một nơi quyết định trong suốt thời gian trace được thu thập.

Bài này tập trung vào lý do cần trace affinity, cách bố trí tầng phân phối và tầng tail sampling, cấu hình minh họa bằng load-balancing exporter, các yêu cầu đối với SDK, và cách vận hành khi mở rộng hoặc thay đổi replica trong Kubernetes.

## 1. Vì sao tail sampling cần đủ span của một trace?

Head sampling quyết định giữ hay loại trace ngay khi trace bắt đầu. Quyết định này nhanh và ít tốn bộ nhớ, nhưng thường được đưa ra trước khi biết request sẽ đi qua những dịch vụ nào, có lỗi hay có độ trễ cao hay không.

Tail sampling trì hoãn quyết định cho tới khi collector đã nhận được một phần hoặc phần lớn span của trace. Chính sách có thể dựa trên:

- Trạng thái lỗi của span hoặc trace.
- Tổng thời gian hoặc thời lượng của span quan trọng.
- Thuộc tính như service, tenant, environment hoặc loại request.
- Tỷ lệ xác suất để giữ một phần trace còn lại.
- Tổ hợp nhiều điều kiện, ví dụ luôn giữ trace lỗi và trace chậm, còn trace bình thường chỉ lấy một tỷ lệ nhỏ.

Để áp dụng chính sách này, tail-sampling processor cần gom các span có cùng trace ID vào cùng một vùng trạng thái. Nó giữ các span trong bộ nhớ trong khoảng chờ quyết định, đánh giá chính sách rồi chuyển trace được chọn sang exporter. Nếu các span bị chia cho nhiều processor instance, mỗi instance có thể ra quyết định từ một tập dữ liệu không đầy đủ.

Ví dụ, trace của một request thanh toán có ba span:

~~~text
Trace ID = T

api-gateway
└── SERVER  POST /checkout
    └── CLIENT  POST /payments
        payments
        └── SERVER  POST /payments
            └── CLIENT  SQL UPDATE
~~~

Nếu span gateway đến sampler A, span payments đến sampler B và span database đến sampler C, không sampler nào nhìn thấy toàn bộ đường đi. Sampler A có thể không biết payment đã lỗi; sampler B có thể không biết tổng request đã chậm; sampler C chỉ thấy thao tác SQL. Một trace cần được gom về một quyết định thống nhất trước khi áp dụng tail-sampling policy.

## 2. Phân biệt load balancing thông thường và trace-aware routing

Load balancer thông thường thường phân phối từng kết nối hoặc request theo round-robin, least-connections hay trạng thái tải. Cách này phù hợp cho nhiều API stateless, nhưng không bảo đảm các span của cùng trace đến cùng collector.

**Trace-aware routing** chọn đích dựa trên trace ID. Với cùng một tập endpoint và cùng thuật toán định tuyến, các span mang cùng trace ID được ánh xạ về cùng một sampler instance. OpenTelemetry Collector có load-balancing exporter hỗ trợ routing key theo trace ID; component này thường được dùng ở tầng phân phối phía trước tail-sampling tier.

| Cách phân phối | Khóa chọn đích | Ảnh hưởng với tail sampling |
|---|---|---|
| Round-robin | Lượt request hoặc kết nối | Span của cùng trace có thể tới nhiều sampler |
| Random | Chọn đích ngẫu nhiên | Không giữ trace affinity |
| Theo service name | Tên dịch vụ | Các dịch vụ trong cùng trace có thể đi tới các sampler khác nhau |
| Theo trace ID | Trace ID | Các span của cùng trace có thể được gom về cùng sampler khi membership ổn định |

Không dùng service.name làm khóa thay thế cho trace ID. Một trace thường đi qua nhiều service.name; mục tiêu là gom span theo một trace, không gom tất cả trace của một dịch vụ. Cũng không dựa vào việc các span có cùng parent ID: trace có thể có nhiều nhánh, span link hoặc luồng bất đồng bộ mà vẫn thuộc cùng trace.

## 3. Kiến trúc hai tầng: distributor và tail-sampling tier

Một kiến trúc có trace affinity thường chia thành hai vai trò:

~~~text
Ứng dụng / OpenTelemetry SDK
            |
            | OTLP
            v
Distributor Collector
  OTLP receiver
      |
      v
  Load-balancing exporter
  routing key = trace ID
      |
      +-----------------------------+
      |              |              |
      v              v              v
Sampler A        Sampler B        Sampler C
OTLP receiver    OTLP receiver    OTLP receiver
tail_sampling    tail_sampling    tail_sampling
      |              |              |
      v              v              v
batch/export     batch/export     batch/export
      |              |              |
      +--------------+--------------+
                     |
                     v
              Jaeger storage
                     |
                     v
                Jaeger Query
~~~

Distributor chịu trách nhiệm nhận trace và phân phối theo trace ID. Các sampler replica giữ trạng thái trace trong bộ nhớ, chờ span đến, áp dụng chính sách rồi chuyển trace được chọn tới storage. Jaeger Query đọc backend mà các sampler ghi dữ liệu vào.

Trong triển khai này, distributor không cần quyết định giữ hay loại trace. Nó cần chuyển dữ liệu tới đúng sampler. Tail-sampling processor không nên được đặt trước điểm định tuyến nếu các distributor replica chưa có cơ chế gom đủ trace; nếu mỗi distributor tự tail sample thì bài toán phân tán vẫn còn nguyên.

Hai vai trò có thể dùng OpenTelemetry Collector distribution phù hợp, hoặc image Jaeger v2 nếu image đó chứa đầy đủ component cần thiết. Không mặc định mọi image Jaeger v2 đều có load-balancing exporter hoặc tail-sampling processor. Cần kiểm tra component được build vào đúng image/release; nếu thiếu, dùng Collector distribution có component tương ứng làm tầng phân phối hoặc tầng sampling.

## 4. Định tuyến theo trace ID bằng load-balancing exporter

Load-balancing exporter của OpenTelemetry Collector có thể chọn đích dựa trên routing key. Với trace, đặt routing key là trace ID để mọi span cùng trace được gửi về cùng sampler khi tập endpoint không thay đổi.

Ví dụ cấu hình minh họa cho distributor:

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
  batch:
    send_batch_size: 1024
    timeout: 1s

exporters:
  loadbalancing:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 5s
        tls:
          insecure: true
    resolver:
      dns:
        hostname: jaeger-tail-sampler
        port: 4317
        interval: 5s
        timeout: 1s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing]
~~~

Đây là cấu trúc tham khảo. Tên trường, schema protocol, resolver và cách khai báo TLS phải được xác minh theo phiên bản load-balancing exporter được đóng gói. Trong production, không dùng insecure TLS nếu kết nối cần được mã hóa và xác thực. Endpoint DNS phải phân giải tới tập sampler replica theo cơ chế mà resolver hỗ trợ.

Batch ở distributor có thể gom span từ nhiều trace trong cùng một lần export. Load-balancing exporter cần định tuyến từng trace theo routing key, không phải gửi nguyên batch chứa nhiều trace tới một sampler bất kỳ. Hãy xác minh semantics của component đang dùng; mục tiêu là cùng trace ID luôn được ánh xạ tới cùng đích.

Không đặt một Kubernetes ClusterIP Service round-robin làm đích OTLP duy nhất rồi cho rằng đã có trace affinity. ClusterIP có thể chọn pod ở tầng kết nối mà không biết trace ID. Khi cần consistent routing, dùng resolver và endpoint discovery phù hợp với load-balancing exporter, thường là DNS/headless Service hoặc danh sách endpoint được quản lý.

## 5. Pipeline tail sampling ở các sampler replica

Mỗi sampler replica nhận trace đã được distributor định tuyến, sau đó gom span và đánh giá chính sách. Ví dụ minh họa:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 2000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 1500
      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch:
    send_batch_size: 1024
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
~~~

Ví dụ thể hiện ý tưởng giữ trace có lỗi, giữ trace chậm hơn ngưỡng và lấy mẫu xác suất cho phần còn lại. Cách kết hợp policy, thứ tự đánh giá, tên trường và ý nghĩa của từng option phải kiểm tra theo tài liệu tail-sampling processor của phiên bản cụ thể. Cần khai báo storage extension cho backend primary và query extension nếu muốn dùng Jaeger UI/API. Memory limiter đặt trước tail sampling để bảo vệ bộ nhớ khi processor giữ nhiều trace đang chờ.

Một số điều cần hiểu rõ:

- decision_wait là khoảng thời gian processor chờ span đến trước khi ra quyết định. Quá ngắn có thể bỏ lỡ span đến muộn; quá dài làm tăng bộ nhớ.
- num_traces giới hạn số trace processor giữ trong trạng thái chờ; cần dựa trên tốc độ trace và decision window.
- expected_new_traces_per_sec giúp ước lượng năng lực và cấp phát cấu trúc dữ liệu cho tốc độ trace mới.
- Batch ở sau tail_sampling gom các span của trace đã được chọn trước khi ghi storage.
- Nếu sampler nhận một trace không đầy đủ, policy latency hoặc status có thể đánh giá sai.

Không sao chép các giá trị ví dụ sang production mà chưa đo số trace/s, số span/trace, kích thước span và thời gian span đến muộn. Tail sampling là xử lý stateful; giới hạn bộ nhớ và decision window phải được thiết kế cùng năng lực máy.

## 6. Đảm bảo SDK không loại trace trước Collector

Tail sampling chỉ có thể đánh giá dữ liệu đã tới collector. Nếu SDK dùng head sampler loại trace trước khi export, distributor không nhận được các span đó và không thể khôi phục chúng.

Khi mục tiêu là tail sampling tập trung, cần cấu hình SDK để export những trace cần đánh giá. Một cách thường dùng là sampler AlwaysOn ở ứng dụng hoặc cấu hình parent-based phù hợp với chính sách truyền context của hệ thống. Nếu một upstream service gửi sampled flag là false và SDK downstream dùng parent-based sampler, các span con có thể tiếp tục không được ghi/export.

Hãy kiểm tra cả:

- Sampler trong từng dịch vụ và Java agent hoặc SDK.
- W3C Trace Context hoặc propagator đang sử dụng.
- Header traceparent có được inject/extract qua gateway, proxy và message broker không.
- Các service có vô tình ghi đè sampled flag hoặc tạo root trace mới không.
- SDK exporter có gửi span tới distributor đúng endpoint không.

Không bật AlwaysOn một cách máy móc cho mọi môi trường. Head sampling có thể cần thiết để giới hạn chi phí hoặc bảo vệ ứng dụng. Nếu kết hợp head và tail sampling, phải xác định rõ phần trace nào bị loại trước và phần nào sẽ được tail sampler quyết định; đừng kỳ vọng tail sampler nhìn thấy 100% trace khi upstream đã sampling.

## 7. Trace affinity phải ổn định trong suốt vòng đời trace

Định tuyến theo trace ID chỉ bảo đảm affinity khi distributor và sampler sử dụng cùng một tập endpoint cùng một trạng thái routing. Nếu endpoint membership thay đổi giữa lúc trace đang được gửi, các span đến sau có thể được ánh xạ sang sampler khác.

Ví dụ:

~~~text
10:00:00  Trace T được định tuyến tới Sampler A
10:00:02  Sampler A giữ span đầu và chờ decision_wait
10:00:04  Sampler B được thêm vào endpoint pool
10:00:05  Span tiếp theo của Trace T được định tuyến theo ring mới
          -> có thể tới Sampler B
~~~

Consistent hashing giúp hạn chế số trace bị chuyển đích khi membership thay đổi, nhưng không bảo đảm trace đang mở luôn ở cùng sampler trong mọi tình huống. Khi endpoint pool thay đổi, một phần key có thể được ánh xạ lại. Nếu trace bị chuyển giữa các replica, mỗi replica có thể giữ một phần span và quyết định riêng.

Các nguyên tắc vận hành:

- Giữ sampler membership ổn định ít nhất trong khoảng decision window và thời gian span có thể đến muộn.
- Scale theo kế hoạch, tránh thay đổi số replica liên tục khi lưu lượng biến động ngắn hạn.
- Dùng rolling update có kiểm soát và PodDisruptionBudget để hạn chế mất nhiều sampler cùng lúc.
- Đưa pod ra khỏi endpoint discovery trước khi dừng nhận dữ liệu mới, rồi chờ xử lý các trace đang giữ nếu component hỗ trợ drain.
- Không giả định trạng thái tail-sampling trong bộ nhớ được chuyển sang pod khác khi pod restart.
- Theo dõi endpoint resolver, ring update, rebalance và lỗi export trong thời gian rollout.

Tail-sampling processor thường giữ trạng thái trong bộ nhớ của tiến trình. Nếu sampler bị restart hoặc mất pod đột ngột, các trace đang chờ quyết định có thể mất hoặc thiếu span. Distributor không thể tự khôi phục trạng thái đó chỉ bằng cách định tuyến các span đến sau sang replica khác.

## 8. Quyết định scale-out và giới hạn của consistent hashing

Tăng sampler replica có thể tăng số trace được xử lý song song, nhưng số replica không phải chỉ số duy nhất quyết định năng lực. Cần xem CPU, memory, số trace đang chờ, span/s, số span trung bình mỗi trace, decision wait và tốc độ export storage.

Consistent hashing thường hạn chế phạm vi key bị chuyển khi thêm/bớt endpoint, nhưng vẫn có trace bị chuyển. Thay đổi DNS membership có thể không được tất cả distributor nhận cùng thời điểm do cache và resolver refresh. Trong khoảng hội tụ, hai distributor có thể dùng hai routing table khác nhau và gửi span cùng trace tới hai sampler khác nhau.

Để giảm rủi ro:

1. Thay đổi sampler membership theo từng bước và chờ resolver hội tụ.
2. Giảm hoặc tạm dừng thay đổi topology trong các thử nghiệm cần trace completeness cao.
3. Tính thời gian drain dựa trên decision_wait cộng biên độ span đến muộn và thời gian export.
4. Dùng readiness để chỉ đưa pod đã nạp cấu hình và sẵn sàng nhận trace vào endpoint discovery.
5. Kiểm tra các distributor replica cùng nhìn thấy tập sampler endpoint tương đương.
6. Đo tỷ lệ trace bị chia hoặc thiếu span trong giai đoạn thay đổi membership.

Không scale sampler chỉ dựa trên CPU. Nếu storage exporter là nút thắt, tăng sampler có thể làm write concurrency tăng và khiến backend quá tải. Nếu số trace mới vượt năng lực xử lý, cần điều chỉnh cả số replica, memory budget, sampling policy và storage throughput.

## 9. Triển khai trên Kubernetes

Một triển khai điển hình có các workload:

- Distributor Deployment nhận OTLP từ ứng dụng.
- Sampler Deployment chạy tail-sampling processor.
- Headless Service hoặc cơ chế endpoint discovery để distributor biết các sampler replica.
- Jaeger storage và query tier, có thể cùng hoặc tách khỏi sampler tùy kiến trúc.

Sơ đồ quan hệ:

~~~text
Applications
     |
     v
jaeger-distributor Service
     |
     v
Distributor Deployment
     |
     | load-balancing exporter / traceID
     v
jaeger-tail-sampler Headless Service
     |
     +---- sampler-0
     +---- sampler-1
     +---- sampler-2
               |
               v
          Jaeger storage
               |
               v
            Query/UI
~~~

Ví dụ headless Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-tail-sampler
spec:
  clusterIP: None
  selector:
    app: jaeger-tail-sampler
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
~~~

Selector phải khớp label của sampler pods. Headless Service cung cấp DNS records cho các endpoint; resolver của load-balancing exporter cần được cấu hình để khám phá đúng địa chỉ và port. Kiểm tra DNS từ distributor pods, không chỉ từ máy quản trị. Nếu dùng TLS, certificate phải khớp tên DNS mà exporter kết nối.

Readiness probe cần phản ánh sampler đã khởi tạo pipeline và có thể nhận trace. Liveness probe không nên restart pod chỉ vì backend storage tạm thời chậm nếu điều đó tạo vòng lặp restart. Dùng resource requests/limits phù hợp, PodDisruptionBudget và anti-affinity để tránh mọi sampler cùng nằm trên một node nếu yêu cầu sẵn sàng cao.

Service ClusterIP thông thường có thể dùng cho client không cần trace affinity. Với load-balancing exporter tự chọn endpoint theo trace ID, cần endpoint discovery trả về các sampler replica riêng biệt. Nếu exporter chỉ thấy một ClusterIP, tầng Kubernetes có thể phân phối kết nối theo cách không dựa trên trace ID và làm mất affinity.

## 10. Bảo vệ dữ liệu và tính đúng đắn của quyết định

Tail sampling thường được dùng để giữ trace lỗi hoặc trace chậm, nên sai lệch dữ liệu có thể làm quyết định sai:

- Thiếu span server có thể khiến trace trông như không có lỗi.
- Thiếu span chậm có thể làm trace không đạt latency threshold.
- Thiếu resource attribute có thể làm policy theo service hoặc tenant không khớp.
- Clock skew có thể làm duration và thứ tự span không đáng tin.
- Sampling ở SDK có thể loại bỏ trace trước khi tới sampler.
- Routing key không có hoặc trace ID không hợp lệ có thể khiến exporter không chọn được đích phù hợp.

Hãy kiểm tra trace ID, resource attributes, status, timestamps và propagation trước khi điều chỉnh policy. Nếu policy dùng thuộc tính do client gửi, cần xác thực hoặc chuẩn hóa ở ranh giới tin cậy để tránh client tự gắn nhãn làm thay đổi quyết định lưu trữ.

Tail sampling cũng không thay thế chính sách bảo vệ dữ liệu. Attributes, events và exception message có thể chứa thông tin nhạy cảm. Redaction cần được thực hiện trước khi gửi dữ liệu tới đích không được phép nhận, đồng thời phải bảo đảm việc xóa dữ liệu không làm mất các thuộc tính bắt buộc cho sampling policy.

## 11. Theo dõi hoạt động của tầng định tuyến và tail sampling

Để phát hiện trace bị chia hoặc bị mất, theo dõi riêng distributor và sampler:

| Tầng | Metric/log nên quan sát | Dấu hiệu cần chú ý |
|---|---|---|
| SDK | Exported/dropped spans, sampler decision, exporter errors | Trace không bao giờ tới distributor |
| Distributor receiver | Accepted/refused spans, OTLP request errors | Request không được nhận hoặc payload bị từ chối |
| Load-balancing exporter | Export success/failure, endpoint discovery, routing errors, queue | Không chọn được sampler hoặc gửi thất bại |
| Sampler receiver | Span nhận theo replica, request errors | Tải không đều hoặc span của trace tới sai replica |
| Tail sampling | Trace được giữ/loại, trace đang chờ, memory, late spans nếu có metric | Quyết định trước khi đủ span hoặc bộ nhớ tăng |
| Storage exporter | Sent/failed spans, retry, queue và write latency | Trace đã được chọn nhưng không ghi được |
| Jaeger Query | Trace lookup, index và query latency | Dữ liệu đã ghi nhưng chưa tìm thấy |

Tên metric cụ thể phụ thuộc phiên bản OpenTelemetry Collector và component. Dùng telemetry nội bộ mà image phát ra, không giả định một tên metric có mặt ở mọi release. Tránh gắn trace ID làm label metric vì cardinality tăng rất nhanh; trace ID nên được giữ trong log hoặc trace context.

Một quy trình điều tra trace thiếu span:

1. Lấy trace ID từ ứng dụng và xác nhận SDK có export span.
2. Kiểm tra distributor nhận được bao nhiêu span của trace.
3. Xác định load-balancing exporter đã route trace tới endpoint nào.
4. Kiểm tra sampler replica đó có nhận đủ span cùng trace ID hay không.
5. Đọc tail-sampling policy, decision_wait và trạng thái bộ nhớ.
6. Kiểm tra exporter/storage sau quyết định.
7. Truy vấn Jaeger theo trace ID và xác nhận số span được lưu.

Nếu cùng trace ID xuất hiện ở nhiều sampler replica, kiểm tra endpoint pool, resolver refresh, load balancer trung gian và routing key. Nếu một sampler nhận đủ span nhưng vẫn loại trace, xem policy và thuộc tính đầu vào. Nếu sampler quyết định giữ nhưng Jaeger không có dữ liệu, tập trung vào storage exporter và backend.

## 12. Kiểm thử trace affinity

Trước khi triển khai production, tạo một trace mẫu có nhiều span và nhiều service. Gửi các span qua nhiều request OTLP hoặc từ nhiều ứng dụng để mô phỏng luồng phân tán. Ghi lại trace ID và sampler replica nhận từng span.

Các trường hợp nên kiểm thử:

| Trường hợp | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| Một trace bình thường | Gửi nhiều span cùng trace ID qua distributor | Tất cả span được route tới cùng sampler |
| Nhiều trace đồng thời | Gửi trace ID khác nhau từ nhiều service | Các trace được phân phối trên nhiều sampler |
| Trace lỗi | Gửi span có status ERROR | Tail policy giữ trace theo cấu hình |
| Trace chậm | Tạo span vượt latency threshold | Trace được giữ sau decision window |
| Trace bình thường | Gửi trace không khớp policy ưu tiên | Áp dụng probabilistic hoặc default policy |
| Span đến muộn | Gửi một span sau các span còn lại | Hành vi phù hợp decision_wait và late-span policy |
| Sampler restart | Restart một replica khi trace đang mở | Ghi nhận ảnh hưởng và xác nhận giới hạn mất trạng thái |
| Scale-out | Thêm sampler replica khi hệ thống có traffic | Theo dõi ring update và trace có bị chia trong thời gian hội tụ không |
| Scale-in | Đưa replica ra khỏi pool có kiểm soát | Drain hoàn tất trong thời gian dự kiến |

Để xác nhận affinity, log hoặc metric thử nghiệm ở sampler có thể ghi trace ID và pod identity trong môi trường lab. Không dùng trace ID làm metric label trong production. Với dữ liệu thật, cần bảo vệ log và giới hạn thời gian lưu vì trace ID có thể liên kết tới hoạt động của người dùng.

## 13. Các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Các span cùng trace tới nhiều sampler | Dùng round-robin/ClusterIP hoặc routing key không phải trace ID | Dùng trace-aware load balancing và endpoint discovery |
| Chỉ một số trace có đủ span | Một số distributor dùng routing table khác nhau | Kiểm tra resolver refresh, DNS và membership |
| Trace lỗi không được giữ | SDK đã head-drop, thiếu span lỗi hoặc policy không khớp | Kiểm tra sampler SDK, status và policy input |
| Trace chậm không được giữ | Span chậm chưa tới sampler trước decision_wait | Tăng wait có đo lường, kiểm tra routing và late spans |
| Sampler memory tăng liên tục | Trace rate cao, decision_wait dài hoặc num_traces không phù hợp | Tính lại capacity và giới hạn bộ nhớ |
| Trace mất trong rollout | Pod bị dừng khi còn trace đang chờ hoặc ring thay đổi | Drain, rollout tuần tự và theo dõi membership |
| Thêm sampler nhưng throughput không tăng | Storage bão hòa hoặc partition/endpoint discovery sai | Đo storage write và xác nhận exporter thấy đủ sampler |
| Tail sampler nhận trace nhưng Jaeger không có | Storage exporter lỗi hoặc query/index chậm | Kiểm tra exporter, backend và Query |
| Nhiều sampler cùng ghi quyết định cho một trace | Routing không nhất quán hoặc trace bị replay qua nhiều đường | Kiểm tra trace affinity, duplicate và topology |

Không giải quyết trace bị chia bằng cách chỉ tăng decision_wait. Nếu các span nằm ở sampler khác nhau, mỗi sampler vẫn thiếu dữ liệu dù chờ lâu. Trước tiên phải sửa routing; sau đó mới điều chỉnh decision_wait theo độ trễ thực tế.

## 14. Checklist triển khai

Trước khi bật tail sampling phân tán, xác nhận:

- SDK không loại trace cần đánh giá trước khi gửi tới collector.
- Trace context được truyền nhất quán qua HTTP, RPC, message broker và gateway.
- Distributor nhận OTLP và dùng trace ID làm routing key.
- Load-balancing exporter nhìn thấy endpoint sampler riêng biệt và cập nhật membership nhất quán.
- Không có một load balancer ngẫu nhiên ở giữa phá vỡ trace affinity.
- Mỗi sampler có tail-sampling processor và đủ memory/CPU theo trace rate.
- decision_wait, num_traces và expected_new_traces_per_sec được tính từ workload thực tế.
- Tail-sampling policy được kiểm thử với trace lỗi, trace chậm và trace bình thường.
- Storage exporter ghi tới backend Jaeger v2 mà Query sử dụng.
- Scale/rollout có kế hoạch, readiness, drain và PodDisruptionBudget phù hợp.
- Có metric/log cho distributor routing, sampler receipt, sampling decisions, memory và storage export.
- Có bài kiểm thử xác nhận cùng trace ID luôn tới một sampler khi topology ổn định.

## 15. Kết luận

Tail sampling cần nhìn thấy đủ span của một trace trước khi quyết định giữ hay loại. Trong hệ thống nhiều collector replica, điều này đòi hỏi định tuyến theo trace ID trước tail-sampling processor. Load-balancing exporter với trace ID routing key là một cách triển khai phổ biến; các sampler replica sau đó áp dụng policy và ghi trace được giữ vào Jaeger storage.

Trace affinity phụ thuộc vào endpoint discovery và tính ổn định của membership. Scale-out, scale-in, DNS refresh hoặc pod restart có thể làm thay đổi ánh xạ; consistent hashing giảm phạm vi thay đổi nhưng không chuyển trạng thái tail-sampling trong bộ nhớ giữa các replica. Hãy thiết kế drain và rollout theo decision window, theo dõi từng tầng, kiểm thử trace nhiều dịch vụ và xác minh bằng trace ID để phát hiện sớm trace bị chia, bị loại hoặc không được ghi vào Jaeger.
