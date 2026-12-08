# So sánh chính sách head sampling, remote sampling và tail sampling

Sampling giúp kiểm soát lượng trace được giữ lại khi hệ thống có nhiều request. Chọn đúng cách lấy mẫu ảnh hưởng trực tiếp tới chi phí ingest, network, CPU, bộ nhớ collector và storage, đồng thời quyết định khả năng tìm được trace lỗi hoặc request chậm khi có sự cố.

Ba thuật ngữ head sampling, remote sampling và tail sampling thường được đặt cạnh nhau, nhưng chúng mô tả hai khía cạnh khác nhau. Head và tail nói về **thời điểm ra quyết định**. Remote sampling nói về **cách phân phối policy head sampling tập trung từ Jaeger tới SDK**. Vì vậy, remote sampling là một hình thức head sampling được quản lý từ xa, không phải một kiểu quyết định thứ ba ngang hàng với head và tail.

## 1. Mục tiêu và phạm vi của sampling

Một trace mô tả request đi qua nhiều service. Mỗi service tạo một hoặc nhiều span; tổng số span phụ thuộc độ sâu call graph, instrumentation và các thao tác như truy vấn database hoặc gửi message.

Nếu giữ 100% trace, hệ thống có dữ liệu đầy đủ nhất nhưng phải trả chi phí tương ứng. Khi lưu lượng tăng, sampling giúp giảm lượng trace cần xử lý và lưu trữ. Mục tiêu là giữ được một tập dữ liệu đủ đại diện cho traffic bình thường và ưu tiên được những trace có giá trị điều tra cao.

Sampling không thay thế instrumentation tốt, metric hoặc log. Nó cũng không tự động che dữ liệu nhạy cảm. Trace được chọn để giữ vẫn có thể chứa attributes hoặc events không phù hợp; cần kiểm soát dữ liệu từ nguồn và processor redaction riêng.

Các thuật ngữ trong bài:

- **Sampled trace:** trace được chọn để ghi nhận và export theo quyết định sampler.
- **Unsampled trace:** trace không được chọn, do đó không được export như trace đầy đủ theo chính sách sampler.
- **Sampling probability:** xác suất một trace được chọn, ví dụ 0,1 tương đương kỳ vọng khoảng 10%.
- **Sampling rate:** số trace được chọn trong một đơn vị thời gian, ví dụ 5 trace/giây.
- **Decision window:** khoảng thời gian tail sampler giữ span để đợi thêm dữ liệu trước khi quyết định.

## 2. So sánh tổng quan

| Tiêu chí | Head sampling | Remote sampling | Tail sampling |
| --- | --- | --- | --- |
| Bản chất | Quyết định sớm khi bắt đầu trace | Head sampling với policy được lấy từ Jaeger backend | Quyết định sau khi collector nhận các span của trace |
| Nơi quyết định | Thường tại SDK ở service tạo root span | SDK quyết định, Jaeger cung cấp policy tập trung | Tail sampling processor trong Collector/Jaeger |
| Dữ liệu dùng để quyết định | Thông tin có tại thời điểm bắt đầu trace | Thông tin có tại thời điểm bắt đầu trace và policy từ xa | Attributes, status, latency và spans đã nhận |
| Giữ trace lỗi hiếm | Không thể biết lỗi phát sinh sau quyết định | Tương tự head sampling | Có thể ưu tiên trace có lỗi |
| Giữ trace chậm | Không thể biết tổng latency khi bắt đầu | Tương tự head sampling | Có thể chọn theo tổng latency |
| Giảm traffic tới collector | Có, nếu SDK loại trace trước khi export | Có, nếu remote sampler chạy trong SDK | Không; collector phải nhận trace trước khi quyết định |
| Tài nguyên collector | Thấp hơn nếu tỷ lệ head sampling nhỏ | Gần head sampling; còn thêm endpoint/policy service | Cao hơn do giữ trace state, đánh giá policy và chờ quyết định |
| Độ phức tạp vận hành | Thấp đến vừa | Vừa; thêm sampling API và policy service | Cao hơn; cần routing theo trace ID, memory sizing và theo dõi decision window |
| Phù hợp | Traffic lớn, cần lấy mẫu đại diện với chi phí thấp | Nhiều service cần policy thống nhất và điều chỉnh tập trung | Cần giữ trace theo kết quả thực tế như lỗi hoặc latency cao |

Điểm cần nhớ: remote sampling có thể dùng probabilistic hoặc rate limiting để quyết định ở đầu trace. Tail sampling có thể dùng điều kiện error, latency hoặc attributes sau khi thu thập span. Hai cơ chế giải quyết hai nhu cầu khác nhau.

## 3. Head sampling hoạt động như thế nào?

Head sampling đưa ra quyết định ở đầu trace, thường khi SDK tạo root span. Sampler chưa biết request sẽ gọi những service nào, mất bao lâu hoặc có phát sinh lỗi hay không. Nó dựa vào thông tin sẵn có như trace ID, parent context, service, sampler configuration hoặc attributes có thể biết tại thời điểm bắt đầu.

Luồng xử lý:

~~~text
Request mới
    |
    v
SDK tạo root span
    |
    v
Sampler ra quyết định
    |
    +---- Không lấy mẫu ----> Không export trace
    |
    +---- Lấy mẫu ----------> Ghi span và export
                                  |
                                  v
                           Service downstream
                           theo parent decision
~~~

Một cấu hình OpenTelemetry phổ biến là ParentBased kết hợp TraceIdRatioBased cho root trace:

~~~text
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Ví dụ này đặt tỷ lệ 10% cho trace mới không có parent. Span con theo sampling decision của parent để các service tham gia cùng trace không tự quyết định trái ngược nhau. Tên sampler và cách cấu hình qua environment variables phụ thuộc SDK/ngôn ngữ; hãy kiểm tra tài liệu của SDK đang dùng.

### Ưu điểm

- Quyết định sớm, giảm công việc ghi và export span ở ứng dụng.
- Giảm network và ingest load nếu SDK loại trace trước khi gửi.
- Dễ triển khai với sampler có sẵn trong OpenTelemetry SDK.
- Có thể dùng trace ID để chọn mẫu nhất quán giữa các service.

### Hạn chế

- Không biết kết quả cuối cùng của request tại thời điểm quyết định.
- Có thể bỏ lỡ trace hiếm nhưng quan trọng, ví dụ lỗi chỉ xảy ra ở một nhánh downstream.
- Không thể chọn theo tổng latency nếu latency chỉ được biết khi trace kết thúc.
- Nếu parent-based propagation không nhất quán, trace có thể thiếu span ở một số service.

Head sampling phù hợp khi mục tiêu chính là kiểm soát lượng telemetry và giữ một mẫu tương đối đại diện của traffic.

## 4. Các chính sách head sampling thường dùng

### Probabilistic sampling

Probabilistic sampler chọn trace theo xác suất cấu hình. Ví dụ probability 0.1 có nghĩa kỳ vọng khoảng một phần mười trace được chọn trong một tập đủ lớn.

Nếu có 100.000 trace trong một khoảng thời gian, tỷ lệ 10% cho kỳ vọng khoảng 10.000 trace được giữ. Số thực tế có thể dao động quanh giá trị kỳ vọng, đặc biệt ở tập nhỏ.

Ưu điểm là đơn giản và dễ dự báo trung bình. Hạn chế là không bảo đảm một trace cụ thể được giữ vì trace đó có lỗi hoặc latency cao.

### Rate limiting sampling

Rate limiting sampler giới hạn số trace được chọn trong một giây bằng cơ chế token bucket hoặc leaky bucket tùy implementation. Ví dụ rate 5 trace/giây giữ một lượng gần cố định khi traffic tăng.

Chính sách này hữu ích khi cần giới hạn ingest theo throughput. Tuy nhiên, nếu traffic tăng đột biến, nhiều trace vẫn bị loại mà không phân biệt trace lỗi hay thành công.

### Parent-based sampling

Parent-based sampler giữ quyết định của parent span. Root span dùng sampler gốc; child span theo sampled flag của parent remote hoặc local. Cách này giúp giữ tính nhất quán trong distributed trace.

Nếu service con dùng sampler always-on độc lập, nó có thể export span dù parent không được lấy mẫu, tạo dữ liệu rời rạc. Ngược lại, nếu child bỏ qua quyết định sampled của parent, trace đã chọn có thể thiếu span.

## 5. Remote sampling trong Jaeger v2

Remote sampling là head sampling được điều khiển bằng policy tập trung. SDK gọi Jaeger Remote Sampling API để lấy strategy cho service và operation; sau đó SDK tự đưa ra quyết định ở đầu trace. Jaeger v2 cung cấp remote_sampling extension để phục vụ API này.

Lợi ích chính:

- Quản lý policy của nhiều service tại một nơi.
- Điều chỉnh tỷ lệ lấy mẫu mà không cần phát hành lại từng ứng dụng, nếu SDK và remote sampler hỗ trợ cập nhật policy.
- Đặt tỷ lệ khác nhau cho service hoặc operation.
- Dùng file policy tĩnh hoặc adaptive sampling dựa trên traffic.

Remote sampling không làm SDK có khả năng nhìn trước lỗi hoặc latency. Nếu policy là probabilistic 10%, quyết định vẫn được đưa ra ở đầu trace giống head sampling thông thường.

### Cấu hình extension theo file

Ví dụ phần cấu hình Jaeger v2:

~~~yaml
extensions:
  remote_sampling:
    file:
      path: /etc/jaeger/sampling-strategies.json
    http: {}
    grpc: {}

service:
  extensions: [remote_sampling]
~~~

Đường dẫn file phải tồn tại trong container hoặc filesystem của tiến trình Jaeger. Khi chạy Kubernetes, có thể mount ConfigMap vào vị trí đó. Extension theo dõi thay đổi file và nạp lại strategy; vẫn cần kiểm tra log và API response để xác nhận policy mới đã được áp dụng.

Ví dụ file sampling-strategies.json:

~~~json
{
  "service_strategies": [
    {
      "service": "checkout",
      "type": "probabilistic",
      "param": 0.2,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 1.0
        }
      ]
    },
    {
      "service": "catalog",
      "type": "ratelimiting",
      "param": 5
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.05
  }
}
~~~

Ý nghĩa:

- checkout giữ 20% trace nói chung.
- Operation POST /checkout của checkout được lấy mẫu 100%.
- catalog giới hạn khoảng 5 trace/giây.
- Service không có policy riêng dùng tỷ lệ mặc định 5%.

Jaeger remote sampling hỗ trợ probabilistic và rate limiting ở cấp service. Rate limiting không được hỗ trợ trong operation_strategies; policy theo operation cần dùng probabilistic.

Nếu không cấu hình file hoặc adaptive strategy, Jaeger v2 trả policy probabilistic mặc định với xác suất 0,001 (0,1%). Không nên để fallback mặc định này trở thành policy production ngoài ý muốn.

### SDK có cần hỗ trợ remote sampler không?

Có. Jaeger backend phục vụ API nhưng SDK phải có sampler client hiểu giao thức Jaeger Remote Sampling. Không phải mọi OpenTelemetry SDK đều tích hợp remote sampler giống nhau. Với SDK không hỗ trợ, có thể cấu hình sampler cục bộ hoặc dùng OpenTelemetry Collector/agent phù hợp để phân phối policy.

Trước khi triển khai, kiểm tra:

- SDK và phiên bản có hỗ trợ Jaeger Remote Sampling protocol không.
- Sampling endpoint có truy cập được từ network namespace của ứng dụng không.
- Service name và operation name trong request có khớp policy không.
- Hành vi fallback khi endpoint không sẵn sàng là gì.
- Parent-based decision có được giữ khi trace đi qua nhiều service không.

## 6. Adaptive sampling là gì?

Adaptive sampling là một cách tạo policy remote sampling động. Jaeger quan sát span nhận được, tính xác suất theo service/endpoint để hướng tới mục tiêu số trace mỗi giây (target_samples_per_second), rồi cung cấp xác suất mới cho SDK qua Remote Sampling API.

Khi một service hoặc endpoint mới xuất hiện, hệ thống có thể dùng initial_sampling_probability cho tới khi có đủ dữ liệu để tính xác suất phù hợp.

Adaptive sampling cần:

- Adaptive Sampling Processor quan sát lưu lượng.
- Sampling store lưu thông tin traffic và xác suất đã tính.
- Remote Sampling extension cung cấp strategy cho SDK.

Sampling store được Jaeger v2 hỗ trợ tùy cấu hình có thể gồm memory cho all-in-one và các backend như Cassandra, Badger, Elasticsearch hoặc OpenSearch. Memory store phù hợp lab hoặc triển khai đơn tiến trình; khi restart có thể mất trạng thái và không chia sẻ giữa replica.

Adaptive sampling vẫn là remote head sampling. Nó thay cách tính policy, không thay đổi thời điểm SDK đưa ra quyết định.

## 7. Tail sampling hoạt động như thế nào?

Tail sampling trì hoãn quyết định cho tới khi collector đã nhận đủ hoặc gần đủ span của trace. Processor giữ các span trong bộ nhớ theo trace ID, chờ trong một cửa sổ thời gian rồi đánh giá policy trên dữ liệu đã nhận.

Luồng xử lý:

~~~text
Service A ----\
Service B -----+----> Jaeger / Collector
Service C ----/             |
                            v
                     Gom span theo trace ID
                            |
                            v
                      Chờ decision_wait
                            |
                            v
                     Đánh giá policy
                       /        \
                      /          \
                 Giữ trace     Loại trace
                    |
                    v
                 Export
~~~

Tail sampling có thể chọn trace dựa trên:

- Có span mang trạng thái ERROR.
- Tổng thời lượng trace vượt ngưỡng.
- Attribute của span hoặc resource, ví dụ service, environment hoặc tenant đã được phép.
- Một nhóm operation cụ thể.
- Kết hợp nhiều điều kiện theo policy.

Ưu điểm quan trọng là có thể giữ trace lỗi hoặc chậm mà head sampler không biết trước. Đổi lại, ứng dụng phải ghi và export các span cần thiết tới collector, còn collector phải giữ trace state và xử lý quyết định.

## 8. Cấu hình tail sampling trong Jaeger v2

Jaeger v2 hỗ trợ tail sampling qua tail_sampling processor của OpenTelemetry Collector. Ví dụ tối giản dưới đây giữ trace có service.name khớp một trong các service được liệt kê:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  tail_sampling:
    decision_wait: 5s
    policies:
      - name: keep-selected-services
        type: string_attribute
        string_attribute:
          key: service.name
          values: [checkout, payment]

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [tail_sampling]
      exporters: [jaeger_storage_exporter]
~~~

Đây là phần pipeline minh họa; cần ghép với jaeger_storage, jaeger_query, jaeger_storage_exporter và các extension thực tế của deployment. Kiểm tra component có trong Jaeger distribution đang dùng và đối chiếu schema của đúng phiên bản trước khi áp dụng.

Một số policy type của tail sampling processor có thể đánh giá status code, latency, attributes hoặc điều kiện OTTL. Ví dụ cấu hình và tên trường thay đổi theo phiên bản Collector Contrib; không sao chép policy từ một release khác mà chưa kiểm tra schema.

### Các tham số vận hành quan trọng

| Tham số | Vai trò | Đánh đổi |
| --- | --- | --- |
| decision_wait | Thời gian chờ nhận span trước khi ra quyết định | Dài hơn giúp nhận thêm span nhưng tăng memory và độ trễ |
| num_traces | Số trace processor dự kiến giữ đồng thời | Quá thấp có thể gây áp lực hoặc eviction khi traffic tăng |
| expected_new_traces_per_sec | Ước lượng số trace mới để cấp phát cấu trúc dữ liệu | Cần gần với tải thực tế để giảm resize và overhead |
| policies | Quy tắc chọn trace | Policy phức tạp làm tăng CPU và khó vận hành |

Không nên đặt decision_wait chỉ theo thời gian xử lý trung bình. Cần tính cả service chậm, retry, queue và span đến trễ. Nếu quyết định quá sớm, trace có thể bị đánh giá khi chưa nhận span lỗi ở downstream.

## 9. Yêu cầu routing và tính đầy đủ của trace khi dùng tail sampling

Tail sampler phải nhìn thấy các span thuộc cùng trace. Trong triển khai nhiều replica, cần định tuyến tất cả span cùng trace ID tới cùng một tail sampling instance hoặc cùng một shard có trạng thái chung phù hợp.

Nếu load balancer phân phối từng span ngẫu nhiên tới nhiều collector, một instance có thể chỉ nhìn thấy một phần trace. Khi đó:

- Span lỗi có thể đến instance khác với root span.
- Trace có thể bị đánh giá như một phần dữ liệu không đầy đủ.
- Điều kiện latency hoặc status có thể không khớp.
- Một số span bị loại dù trace đầy đủ đáng lẽ phải được giữ.

Thiết kế routing phải có affinity theo trace ID. Có thể dùng lớp gateway/collector hỗ trợ load balancing theo trace ID trước tầng tail sampling. Kiểm thử việc phân phối khi scale up/down và khi một instance bị restart.

## 10. So sánh chi phí và chất lượng dữ liệu

| Khía cạnh | Head sampling | Remote head sampling | Tail sampling |
| --- | --- | --- | --- |
| CPU ứng dụng | Giảm theo tỷ lệ loại trace trước export | Tương tự head sampling | Cao hơn vì ứng dụng phải record/export span trước quyết định |
| Network tới collector | Giảm nếu SDK drop trace | Giảm nếu remote sampler ở SDK | Gần với traffic chưa sampling |
| CPU collector | Thấp hơn ở downstream pipeline | Thêm xử lý API/policy nhưng vẫn head decision | Cao hơn do gom trace và đánh giá policy |
| RAM collector | Ít state theo trace | Ít state theo trace ở sampler | Cần giữ span/trace trong decision window |
| Storage | Giảm theo tỷ lệ trace được giữ | Giảm theo policy tập trung | Giảm theo policy sau khi đã ingest |
| Giữ lỗi hiếm | Không bảo đảm | Không bảo đảm chỉ vì policy ở xa | Có thể giữ nếu error span tới đúng sampler |
| Giữ request chậm | Không thể biết trước | Không thể biết trước | Có thể chọn theo latency |
| Độ phức tạp | Thấp | Vừa | Cao; routing, memory, timeout và state |

Remote sampling cải thiện khả năng quản trị policy, không tự giảm thêm chi phí so với cùng một head policy đặt tại SDK. Lợi ích chính là cập nhật và phân phối policy tập trung.

Tail sampling có thể giảm chi phí storage nhưng không giảm toàn bộ chi phí ingest. Nó thường làm tăng network, CPU và RAM ở tầng collector so với head sampling cùng tỷ lệ lưu cuối cùng.

## 11. Có thể kết hợp head sampling và tail sampling không?

Có thể kết hợp, nhưng phải hiểu rằng head sampling đứng trước sẽ giới hạn dữ liệu mà tail sampler nhìn thấy.

Ví dụ:

~~~text
Ứng dụng
   |
   v
Head sampling 20%
   |
   | Chỉ trace được chọn mới export
   v
Collector tail sampling
   |
   +--> Giữ trace lỗi trong tập 20% đã nhận
   |
   +--> Giữ trace chậm trong tập 20% đã nhận
   |
   +--> Lấy mẫu tiếp traffic bình thường
   |
   v
Jaeger storage
~~~

Nếu root SDK loại một trace, tail sampler không thể khôi phục trace đó. Vì vậy, hybrid sampling phù hợp khi cần bảo vệ collector khỏi traffic quá lớn nhưng vẫn muốn áp dụng policy nâng cao cho tập trace đã qua head sampling.

Một cấu hình head sampling quá thấp có thể loại mất phần lớn lỗi hiếm trước khi tail sampler thấy chúng. Hãy chọn head rate đủ cao hoặc dùng một luồng riêng có tỷ lệ cao hơn cho service quan trọng nếu cần bảo đảm coverage.

## 12. Ví dụ lựa chọn policy cho hệ thống thương mại điện tử

Giả sử một hệ thống có các service:

- frontend: nhận request từ người dùng.
- checkout: điều phối đơn hàng.
- payment: gọi cổng thanh toán.
- catalog: đọc thông tin sản phẩm.
- notification: gửi email hoặc message sau giao dịch.

Mục tiêu quan sát:

1. Giữ một mẫu đại diện của traffic bình thường.
2. Giữ mọi trace có lỗi nếu collector nhận đủ span.
3. Giữ trace checkout chậm hơn 1 giây.
4. Không dành quá nhiều dung lượng cho health check.
5. Quản lý policy service tập trung.

Có thể triển khai theo hướng:

| Nhóm traffic | Chính sách gợi ý | Lý do |
| --- | --- | --- |
| Traffic bình thường | Remote probabilistic 5–10% | Giữ mẫu đại diện, giảm ingest và storage |
| checkout và payment | Tỷ lệ cao hơn hoặc remote policy riêng | Đây là luồng nghiệp vụ quan trọng |
| Trace lỗi | Tail policy theo status ERROR | Lỗi có thể hiếm và chỉ biết sau khi xử lý |
| Checkout latency trên 1 giây | Tail policy theo latency | Tổng thời lượng chỉ biết sau khi trace hoàn tất |
| Health check | Operation strategy xác suất 0 nếu phù hợp | Giảm trace ít giá trị, nhưng cần giữ dữ liệu khi điều tra health issue |

Nếu dùng remote head sampling 10% trước tail sampling, chính sách giữ lỗi chỉ áp dụng trên 10% trace đến collector. Nếu yêu cầu giữ tất cả lỗi, phải thiết kế đường ingest sao cho lỗi không bị head sampler loại trước khi collector có cơ hội đánh giá.

## 13. Ma trận quyết định: nên chọn phương án nào?

| Nhu cầu | Lựa chọn phù hợp | Điều kiện cần |
| --- | --- | --- |
| Lưu lượng vừa phải, cần đơn giản | Head sampling | SDK sampler và parent-based propagation |
| Nhiều service, cần thay đổi policy tập trung | Remote sampling | SDK hỗ trợ Jaeger remote sampler hoặc agent/Collector phù hợp |
| Cần giữ trace lỗi và trace chậm | Tail sampling | Routing theo trace ID, đủ RAM/CPU và decision window |
| Ingest quá lớn, vẫn cần ưu tiên lỗi trong tập được nhận | Hybrid head + tail | Head rate đủ cao cho mục tiêu coverage |
| Cần giới hạn cứng trace/giây theo service | Remote rate limiting | Policy service-level và theo dõi sampling API |
| Cần tỷ lệ tự điều chỉnh theo traffic | Remote adaptive sampling | Adaptive processor và sampling store bền/chia sẻ phù hợp |

Không có một lựa chọn tốt nhất cho mọi service. Có thể áp dụng remote head sampling cho phần lớn traffic và tail sampling cho một nhóm service có yêu cầu điều tra cao, miễn là hạ tầng đủ năng lực và policy được kiểm thử.

## 14. Những lỗi thường gặp khi so sánh và triển khai

| Triệu chứng | Nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| Remote sampling không thay đổi tỷ lệ | SDK không dùng remote sampler hoặc không truy cập API | Kiểm tra sampler implementation, endpoint và policy response |
| Service dùng policy mặc định rất thấp | Không có strategy file/adaptive config hoặc service name không khớp | Kiểm tra default_strategy, service.name và log extension |
| Operation policy không áp dụng | Operation name trong policy khác span name SDK gửi | So sánh sampling request với operation strategy |
| Trace thiếu span ở downstream | Sampling decision hoặc context propagation không nhất quán | Kiểm tra ParentBased sampler và sampled flag |
| Tail sampler không giữ trace lỗi | Error span đến sau decision hoặc tới instance khác | Kiểm tra decision_wait và routing theo trace ID |
| Tail sampler dùng RAM quá cao | Decision window dài, trace rate cao hoặc trace lớn | Đo active traces, heap/RSS và giảm dữ liệu không cần thiết |
| Tail sampler bỏ trace hợp lệ khi tải tăng | Capacity không theo kịp, eviction hoặc memory pressure | Kiểm tra processor telemetry, queue và giới hạn tài nguyên |
| Storage vẫn nhận nhiều trace | Tail policy giữ quá nhiều hoặc upstream không giảm ingest | Đo số trace qua từng pipeline stage |
| Hybrid sampling bỏ lỡ lỗi hiếm | Head rate thấp trước tail sampler | Tăng head rate hoặc thay đổi vị trí sampling |

Sampling policy phải được quan sát bằng metric và log của SDK/Collector. Không suy ra tỷ lệ lấy mẫu chỉ từ số trace nhìn thấy trong UI vì traffic có thể thay đổi và dữ liệu có thể trễ.

## 15. Bài thực hành tổng hợp

Triển khai Jaeger v2 với OTLP receiver, remote_sampling extension, tail_sampling processor và một storage backend thử nghiệm. Dùng ứng dụng demo có các service frontend, checkout, payment và catalog.

### Phần A — Head sampling

1. Cấu hình SDK với ParentBased và TraceIdRatioBased 10%.
2. Gửi ít nhất vài nghìn request hỗn hợp thành công và thất bại.
3. Đếm số trace được export và so sánh với kỳ vọng thống kê 10%.
4. Xác nhận các service con giữ cùng trace ID và sampled decision.
5. Ghi CPU ứng dụng, bytes OTLP và số span collector nhận.

### Phần B — Remote sampling

1. Bật remote_sampling extension trong Jaeger v2.
2. Tạo file strategy có policy riêng cho checkout, payment và catalog.
3. Cấu hình SDK có Jaeger remote sampler trỏ tới endpoint của Jaeger.
4. Kiểm tra policy trả về cho từng service.
5. Thay đổi tỷ lệ từ 10% lên 25% và xác nhận SDK nhận policy mới.
6. Thử service name không có policy riêng để kiểm tra default strategy.
7. Ngắt sampling endpoint trong lab và ghi nhận fallback thực tế của SDK.

### Phần C — Tail sampling

1. Cấu hình tail_sampling processor với decision window phù hợp.
2. Tạo policy giữ trace có service hoặc attribute được chỉ định.
3. Mở rộng bài lab bằng policy status ERROR và latency nếu phiên bản processor hỗ trợ.
4. Định tuyến span cùng trace ID tới cùng tail sampler instance.
5. Gửi request bình thường, request lỗi và request chậm.
6. Xác nhận trace lỗi/chậm được giữ dù tỷ lệ xuất hiện thấp trong traffic.
7. Tăng traffic và quan sát RAM, active trace state, queue và decision latency.

### Phần D — Hybrid và đánh giá

1. Đặt head sampling 20% trước tail sampling.
2. Gửi một tập trace lỗi đã biết và đếm trace tới collector.
3. So sánh với tail sampling khi không có head sampling phía trước.
4. Giải thích vì sao tail sampler không thể giữ lỗi đã bị SDK loại.
5. So sánh CPU ứng dụng, network, collector RAM/CPU và storage growth.
6. Chọn policy cho từng service và ghi rõ trade-off.

### Kết quả cần nộp

- Bảng cấu hình của ba cơ chế.
- Số trace tạo, gửi tới collector và lưu storage.
- Tỷ lệ trace lỗi/chậm được giữ.
- CPU/RAM và network theo từng kịch bản.
- Kết quả kiểm tra trace ID và parent-child relationship.
- Lý do chọn policy cuối cùng cho từng nhóm service.

Người học hoàn thành khi giải thích được remote sampling là head sampling có policy tập trung, cấu hình được Jaeger v2 remote sampling và tail sampling, chứng minh được khác biệt về thời điểm quyết định, đo được trade-off tài nguyên và thiết kế được hybrid policy mà không nhầm tail sampler có thể phục hồi trace đã bị loại upstream.

## 16. Checklist triển khai production

- [ ] Xác định mục tiêu: giảm ingest, quản lý tập trung hay ưu tiên lỗi/latency.
- [ ] Chọn head, remote head, tail hoặc hybrid theo nhu cầu từng service.
- [ ] Dùng ParentBased sampler để giữ sampling decision qua distributed trace.
- [ ] Đặt default_strategy rõ ràng cho remote sampling.
- [ ] Xác minh SDK thực sự hỗ trợ Jaeger Remote Sampling protocol.
- [ ] Kiểm tra service name và operation name khớp policy.
- [ ] Giới hạn quyền truy cập và bảo vệ Remote Sampling API.
- [ ] Tail sampler có routing affinity theo trace ID.
- [ ] decision_wait đủ cho span đến trễ nhưng không gây memory pressure quá lớn.
- [ ] Capacity tail sampler được tính theo trace rate và kích thước trace.
- [ ] Có metric/log để quan sát dropped spans, queue, memory và policy decision.
- [ ] Kiểm thử fallback khi remote sampling API hoặc sampling store lỗi.
- [ ] Đánh giá coverage của trace lỗi và trace chậm sau mỗi lần thay policy.
- [ ] Không dùng head sampling thấp trước tail sampling nếu yêu cầu giữ mọi trace lỗi.
- [ ] Sampling không thay thế redaction và chính sách bảo vệ dữ liệu nhạy cảm.

## 17. Tài liệu tham khảo

- [Jaeger v2.23 — Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/): head sampling, tail sampling, remote sampling, file strategy và adaptive sampling.
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu hình remote_sampling extension và Collector pipeline.
- [Jaeger v2.23 — Tail Sampling Example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-tail-sampling-service-name-policy.yaml): cấu hình mẫu tail_sampling trong Jaeger v2.23.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): khái niệm, head/tail sampling, chi phí và giới hạn vận hành.
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): policy và tham số của tail sampling processor.
- [OpenTelemetry Go — Sampling](https://opentelemetry.io/docs/languages/go/sampling/): ParentBased và TraceIDRatioBased sampler.
