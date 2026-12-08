# Vị trí quyết định lấy mẫu và tác động đến dữ liệu quan sát được

Sampling (lấy mẫu) quyết định trace nào được giữ lại để xử lý và lưu trữ. Trong hệ thống có lưu lượng lớn, việc ghi mọi trace có thể làm tăng CPU, network, bộ nhớ và chi phí storage. Lấy mẫu giúp giới hạn lượng dữ liệu, nhưng vị trí đưa ra quyết định sẽ ảnh hưởng trực tiếp đến thông tin mà Jaeger có thể quan sát.

Với Jaeger v2 và OpenTelemetry, quyết định lấy mẫu thường nằm ở một trong hai thời điểm chính:

- **Head-based sampling**: quyết định ngay khi trace bắt đầu, thường tại OpenTelemetry SDK hoặc Java agent trong ứng dụng.
- **Tail-based sampling**: chờ các span của trace được thu thập rồi mới quyết định giữ hay loại, thường tại OpenTelemetry Collector hoặc pipeline Jaeger v2.

Jaeger còn hỗ trợ **remote sampling**, trong đó backend cung cấp chính sách tập trung cho SDK. Remote sampling là cách quản lý chính sách head-based; SDK vẫn là nơi quyết định có ghi và xuất span hay không. Jaeger v2 cũng hỗ trợ **adaptive sampling**, tự điều chỉnh tỷ lệ lấy mẫu theo lưu lượng quan sát được rồi phân phối chính sách về SDK.

Hiểu đúng vị trí quyết định rất quan trọng khi điều tra trace thiếu, đánh giá tỷ lệ lỗi, phân tích độ trễ hoặc so sánh dữ liệu giữa các service. Trace không xuất hiện trong Jaeger có thể đã bị loại ở SDK, bị loại tại Collector, bị mất trong pipeline hoặc chưa được ghi vào storage.

## Sampling nằm ở đâu trong đường đi của trace?

Một trace điển hình được tạo và xử lý theo luồng sau:

~~~mermaid
flowchart TD
    A["Request bắt đầu"] --> B["OpenTelemetry SDK / Java agent"]
    B --> C{"Head sampler"}
    C -->|"Drop"| X["Không ghi hoặc không export trace"]
    C -->|"Keep"| D["Tạo và export các span"]
    D --> E["OTLP receiver / Collector"]
    E --> F{"Tail sampling processor"}
    F -->|"Drop"| Y["Không chuyển trace đến storage"]
    F -->|"Keep"| G["Jaeger storage exporter"]
    G --> H[("Trace storage")]
    H --> I["Jaeger Query / UI"]
    J["Jaeger remote_sampling"] -. "Cung cấp chính sách" .-> C
~~~

Các vị trí có vai trò khác nhau:

| Vị trí | Thành phần đưa ra quyết định | Thời điểm | Dữ liệu đã bị loại có thể khôi phục ở phía sau? |
| --- | --- | --- | --- |
| Trong ứng dụng | OpenTelemetry SDK, Java agent hoặc instrumentation SDK | Khi trace bắt đầu | Không. Span không được ghi/export sẽ không đến Collector. |
| Dịch vụ chính sách Jaeger | Remote Sampling Extension cung cấp chiến lược cho SDK | Trước hoặc trong quá trình SDK lấy mẫu | Extension chỉ cung cấp chính sách; quyết định giữ trace vẫn diễn ra ở SDK. |
| Collector/Jaeger pipeline | Tail Sampling Processor | Sau khi nhận và tích lũy span | Có thể giữ trace lỗi/chậm nếu các span cần thiết đã đến trước thời điểm quyết định. |
| Storage và Query | Retention, index, điều kiện tìm kiếm | Sau khi trace được xử lý hoặc trong lúc truy vấn | Đây thường là xóa theo thời hạn hoặc lọc kết quả, không phải sampling ở đầu trace. |

Vì vậy, câu hỏi đầu tiên khi thiết kế sampling là: cần giảm tải ở ứng dụng và mạng ngay từ đầu, hay cần quan sát đủ span để chọn trace dựa trên kết quả thực tế?

## Head-based sampling: quyết định ở đầu trace

Head-based sampling đưa ra quyết định khi span gốc của trace được tạo. OpenTelemetry SDK gọi sampler để xác định span có được ghi nhận hay không. Nếu trace được giữ, các span tiếp theo có thể được ghi và xuất qua OTLP. Nếu trace bị loại ngay tại đầu, các service phía sau thường không có đủ dữ liệu để tạo trace đầy đủ trong Jaeger.

### Sampler xác suất

Sampler xác suất giữ một tỷ lệ trace dựa trên trace ID hoặc thuật toán xác định tương ứng. Ví dụ tỷ lệ **0.10** có nghĩa kỳ vọng giữ khoảng 10% trace mới trong một tập request đủ lớn.

Với OpenTelemetry Java SDK/agent, có thể cấu hình:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Trong đó:

- **OTEL_TRACES_SAMPLER** chọn loại sampler.
- **parentbased_traceidratio** áp dụng tỷ lệ cho trace mới và tôn trọng quyết định sampling của parent span khi có parent.
- **OTEL_TRACES_SAMPLER_ARG** đặt xác suất trong khoảng từ 0 đến 1.

Ví dụ, tỷ lệ 0.10 giữ xấp xỉ 10 trong 100 trace mới. Tỷ lệ này không bảo đảm đúng 10 trace trong mọi nhóm nhỏ hoặc từng giây; kết quả thực tế dao động theo số lượng trace và phân bố trace ID.

Các sampler thường dùng:

| Sampler | Hành vi | Trường hợp sử dụng |
| --- | --- | --- |
| **always_on** | Giữ tất cả trace | Local, phát triển hoặc kiểm thử với lưu lượng nhỏ |
| **always_off** | Loại tất cả trace | Tắt tracing có chủ đích hoặc kiểm tra đường đi dữ liệu |
| **traceidratio** | Giữ trace theo tỷ lệ xác suất | Cấu hình đơn giản khi các service dùng chính sách tương thích |
| **parentbased_always_on** | Trace gốc mới được giữ; span con tuân theo quyết định của parent | Môi trường cần giữ trace mới và duy trì quyết định nhất quán cho span con |
| **parentbased_traceidratio** | Dùng quyết định của parent; trace mới theo tỷ lệ | Sampling phân tán có tính nhất quán giữa các service |

### Parent-based sampling và tính nhất quán giữa các service

Trong hệ thống nhiều service, một request có thể tạo trace tại API gateway rồi đi qua order service, inventory service và payment service. Khi gateway quyết định giữ trace, các service downstream cần tiếp tục cùng quyết định đó. Khi gateway quyết định loại trace, các service phía sau thường cũng nên tuân theo để tránh chỉ có một vài span rời rạc.

Parent-based sampler sử dụng quyết định sampling trong parent context. W3C Trace Context truyền cờ sampled trong header **traceparent**. OpenTelemetry instrumentation có thể dùng cờ này để duy trì quyết định qua HTTP hoặc RPC.

~~~text
Gateway
  trace T: sampled = true
       |
       +-- order-service: tiếp tục trace T
              |
              +-- inventory-service: tiếp tục trace T
              |
              +-- payment-service: tiếp tục trace T
~~~

Nếu mỗi service tự áp dụng tỷ lệ độc lập và bỏ qua quyết định của parent, cùng một request có thể chỉ có span ở một vài service. Jaeger khi đó hiển thị trace không đầy đủ hoặc nhiều nhóm span khó liên kết.

Parent-based sampling không có nghĩa mọi service phải dùng cùng một xác suất cho trace mới. Điều quan trọng là service nhận phải tôn trọng quyết định đã có trong context. Hãy bảo đảm các service sử dụng propagator tương thích và gateway, ingress, service mesh hoặc message broker không làm mất trace context.

### Ưu điểm và giới hạn của head sampling

Head sampling giảm tải sớm. Khi SDK loại trace, ứng dụng không cần export các span của trace đó, nhờ vậy giảm network, Collector throughput và storage. Đây là lựa chọn phù hợp với hệ thống có lưu lượng lớn và cần giới hạn overhead ngay tại ứng dụng.

Nhược điểm là sampler chưa biết kết quả của request khi quyết định. Nó chưa biết service phía sau có lỗi hay request có vượt ngưỡng độ trễ hay không. Một lỗi hiếm có thể rơi vào trace bị loại; một request rất chậm cũng có thể không xuất hiện trong Jaeger nếu bị loại từ đầu.

Head sampling phù hợp để lấy mẫu đại diện cho lưu lượng tổng thể. Nó không tự bảo đảm giữ mọi trace lỗi hoặc mọi trace chậm.

## Remote sampling của Jaeger: chính sách tập trung, quyết định tại SDK

Remote sampling cho phép SDK lấy chính sách sampling từ Jaeger thay vì phải cấu hình tỷ lệ riêng trong từng ứng dụng. Jaeger v2 cung cấp **remote_sampling extension** để phục vụ Remote Sampling API qua HTTP và gRPC. OpenTelemetry SDK có sampler tương thích sẽ định kỳ truy vấn chính sách và áp dụng nó tại ứng dụng.

Điểm quan trọng: remote sampling không phải tail sampling. Jaeger cung cấp chính sách tập trung, nhưng SDK vẫn quyết định ngay ở đầu trace. Vì vậy, remote sampling giữ được lợi ích giảm tải sớm của head sampling và giúp vận hành chính sách thống nhất ở quy mô lớn.

### Chính sách theo service và operation

Jaeger remote sampling hỗ trợ các chiến lược xác suất và giới hạn tốc độ:

- **Probabilistic**: giữ trace theo xác suất định trước, ví dụ 10%.
- **Rate limiting**: giới hạn số trace được giữ trong một đơn vị thời gian, ví dụ tối đa 5 trace mỗi giây cho service.

Chính sách có thể áp dụng mặc định cho mọi service, riêng cho từng service hoặc chi tiết theo operation. Tên service và operation trong file chính sách phải khớp với tên mà SDK/instrumentation thực tế xuất ra.

Ví dụ file chiến lược:

~~~json
{
  "service_strategies": [
    {
      "service": "checkout-api",
      "type": "probabilistic",
      "param": 0.10,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 0.50
        }
      ]
    },
    {
      "service": "payment-api",
      "type": "ratelimiting",
      "param": 5
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.01
  }
}
~~~

Trong ví dụ:

- Trace mới của **checkout-api** được lấy mẫu với xác suất 10%.
- Operation **POST /checkout** có tỷ lệ riêng 50%.
- **payment-api** bị giới hạn ở mức 5 trace mỗi giây.
- Service chưa có chính sách riêng dùng xác suất mặc định 1%.

Rate limiting có thể áp dụng ở cấp service; Jaeger remote sampling không hỗ trợ rate limiting cho từng operation trong **operation_strategies**. Với chiến lược xác suất, hãy dùng số trong khoảng từ 0 đến 1. Rate limiting kiểm soát số trace mỗi giây, vì vậy tỷ lệ phần trăm thực tế có thể giảm khi lưu lượng tăng.

### Khai báo remote sampling extension trong Jaeger v2

Jaeger v2 cấu hình bằng YAML theo định dạng OpenTelemetry Collector. Ví dụ khai báo extension dùng file chiến lược:

~~~yaml
extensions:
  remote_sampling:
    file:
      path: /etc/jaeger/sampling-strategies.json

service:
  extensions: [remote_sampling]
~~~

Trong cấu hình đầy đủ, giữ các extension và pipeline khác mà Jaeger đang cần, chẳng hạn **jaeger_storage**, **jaeger_query** và traces pipeline. Đường dẫn file phải tồn tại trong môi trường chạy Jaeger; nếu chạy container hoặc Kubernetes, mount file vào đúng vị trí và cấp quyền đọc cho tiến trình.

File chiến lược được tự động nạp lại khi nội dung thay đổi theo cơ chế reload của extension. Điều này cho phép thay đổi chính sách tập trung mà không cần phát hành lại từng ứng dụng. Cần theo dõi log reload và kiểm tra giá trị xác suất/rate trước khi đưa thay đổi vào môi trường dùng chung.

Nếu bật remote sampling nhưng không khai báo chiến lược, Jaeger v2 trả chính sách mặc định xác suất **0.001**, tức khoảng 0,1%, cho các service. Không nên dựa vào mặc định này cho production; hãy khai báo rõ default strategy để tránh việc trace biến mất ngoài dự kiến.

### Cấu hình OpenTelemetry SDK sử dụng Jaeger remote sampler

OpenTelemetry SDK Java có sampler **jaeger_remote** và **parentbased_jaeger_remote**. Ví dụ:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_jaeger_remote
OTEL_TRACES_SAMPLER_ARG=endpoint=http://jaeger:5779,pollingIntervalMs=5000,initialSamplingRate=0.10
~~~

Thay endpoint bằng địa chỉ gRPC thực tế mà **remote_sampling** extension đang lắng nghe trong môi trường. Cổng 5779 ở đây chỉ là ví dụ cấu hình; cần đối chiếu listener được khai báo và Service/Ingress của hệ thống. **pollingIntervalMs** đặt chu kỳ SDK hỏi chính sách mới; **initialSamplingRate** là xác suất tạm thời dùng khi SDK chưa lấy được chính sách từ backend.

Khi SDK lấy được chính sách thành công, nó áp dụng chiến lược remote cho service/operation. Nếu Jaeger không truy cập được, SDK dùng initial sampling rate theo cấu hình để tránh mất toàn bộ trace chỉ vì dịch vụ chính sách tạm thời không sẵn sàng.

### Adaptive sampling

Adaptive sampling tự điều chỉnh xác suất theo lưu lượng quan sát được để hướng đến mục tiêu số trace mỗi giây cho từng service/operation. Jaeger quan sát các span đến, tính xác suất phù hợp rồi cung cấp chính sách đó cho SDK thông qua remote sampling.

Khi một service hoặc operation mới xuất hiện, hệ thống có thể dùng **initial_sampling_probability** trong thời gian đầu, sau đó điều chỉnh khi đã có đủ dữ liệu lưu lượng. Adaptive sampling cần **sampling_store** để lưu thống kê traffic và xác suất đã tính; backend hỗ trợ tùy cấu hình Jaeger, ví dụ memory cho all-in-one hoặc các backend lưu trữ được tài liệu phiên bản hỗ trợ.

Adaptive sampling vẫn là cách điều khiển head sampling từ xa. Nó không chờ toàn bộ span của một trace rồi mới chọn giữ trace đó. Vì vậy, nó giúp kiểm soát volume theo service/operation nhưng không có khả năng ưu tiên một trace lỗi cụ thể dựa trên status cuối cùng của trace.

## Tail-based sampling: quyết định sau khi nhận các span

Tail-based sampling chờ Collector nhận span rồi mới đánh giá trace. Khi có đủ dữ liệu hoặc hết thời gian chờ, processor áp dụng các policy để quyết định giữ hay loại trace.

Jaeger v2 hỗ trợ tail sampling bằng **tail_sampling processor** trong pipeline. Cách này phù hợp khi muốn giữ trace có lỗi, trace chậm hoặc trace có thuộc tính đặc biệt mà head sampler không thể biết ở đầu request.

### Ví dụ policy giữ trace lỗi, trace chậm và một phần trace bình thường

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15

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

      - name: keep-baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
~~~

Ví dụ trên minh họa ý tưởng policy: giữ trace có span trạng thái ERROR, giữ trace có thời lượng vượt 1.000 ms và giữ thêm khoảng 5% trace làm mẫu nền. Đây là đoạn cấu hình processor/pipeline; cần ghép vào file cấu hình Jaeger v2 đầy đủ với receiver, exporter và storage backend đã khai báo. Các policy được đánh giá theo quy tắc của tail sampling processor; nếu thêm policy drop hoặc composite, phải kiểm tra cách kết hợp quyết định để tránh vô tình loại trace cần giữ.

### Điều kiện để tail sampling đưa ra quyết định đúng

Tail sampler phải nhìn thấy các span cần thiết của cùng một trace. Khi các span của trace T đi đến nhiều Collector instance khác nhau, từng instance chỉ nhìn thấy một phần dữ liệu và có thể đưa ra quyết định sai.

Trong triển khai nhiều Collector, cần định tuyến theo trace ID để tất cả span của cùng trace đến cùng tail-sampling instance. Có thể dùng một tầng Collector phía trước với load balancing exporter định tuyến theo trace ID, sau đó chuyển đến nhóm Collector chạy tail sampling.

~~~mermaid
flowchart LR
    A["SDKs / Applications"] --> B["Collector tier 1"]
    B -->|"Hash theo trace ID"| C1["Tail sampler 1"]
    B -->|"Hash theo trace ID"| C2["Tail sampler 2"]
    C1 --> D["Jaeger storage"]
    C2 --> D
~~~

Không dùng load balancing ngẫu nhiên giữa các tail sampler nếu không có cơ chế định tuyến nhất quán. Khi scale up/down hoặc thay đổi thành viên backend, mapping trace ID có thể thay đổi; cần đánh giá ảnh hưởng đến các trace đang nằm trong bộ nhớ và chính sách sticky routing.

### decision_wait và bộ nhớ

Tail sampler phải giữ các span trong bộ nhớ trong khi chờ quyết định. Hai tham số quan trọng:

- **decision_wait**: khoảng thời gian chờ trước khi đánh giá trace theo cơ chế timer.
- **num_traces**: số trace tối đa được giữ trong bộ nhớ để chờ quyết định.

Nếu **decision_wait** quá ngắn, một số span đến muộn có thể không được tính vào quyết định. Nếu quá dài, bộ nhớ cần thiết tăng và trace chờ lâu hơn trước khi xuất đến storage. Nếu **num_traces** quá thấp so với tốc độ trace mới, processor có thể phải loại trace đang chờ trước khi đưa ra quyết định.

Tail sampling làm tăng chi phí Collector vì phải nhận và tạm giữ nhiều span, kể cả những trace cuối cùng bị loại. Nó cũng làm tăng độ trễ từ lúc request kết thúc đến khi trace xuất hiện trong Jaeger.

### Late spans và quyết định đã hoàn tất

Span đến sau khi tail sampler đã quyết định có thể không được đánh giá cùng dữ liệu ban đầu. Nếu decision cache còn lưu trace ID, span đến muộn có thể kế thừa quyết định cũ. Nếu không có cache hoặc quyết định đã bị loại khỏi bộ nhớ, processor có thể xem span muộn như một trace mới và đưa ra quyết định khác.

Điều này có thể tạo trace không đầy đủ hoặc quyết định không nhất quán. Hãy theo dõi số span đến muộn, trace bị loại quá sớm và độ trễ đánh giá; điều chỉnh decision_wait, num_traces và decision cache dựa trên lưu lượng đo được.

## So sánh head sampling, remote sampling và tail sampling

| Tiêu chí | Head sampling tại SDK | Remote sampling của Jaeger | Tail sampling tại Collector |
| --- | --- | --- | --- |
| Nơi quyết định giữ/loại | SDK/agent khi trace bắt đầu | SDK/agent theo chính sách lấy từ Jaeger | Collector sau khi nhận span |
| Nơi quản lý chính sách | Cấu hình từng SDK hoặc deployment | Tập trung tại Jaeger remote_sampling extension | Cấu hình policy tại Collector |
| Có biết trace lỗi/chậm ở cuối request không? | Không | Không; vẫn là head-based | Có, nếu span cần thiết đã đến trước thời điểm quyết định |
| Giảm tải ứng dụng và network sớm | Có | Có | Không; ứng dụng vẫn phải tạo và gửi span đến Collector |
| Chi phí bộ nhớ tại Collector | Thấp hơn | Thấp hơn | Cao hơn do giữ trace trong thời gian chờ |
| Có thể giữ có chọn lọc trace lỗi/chậm | Không trực tiếp | Không trực tiếp | Có |
| Yêu cầu định tuyến trace ID | Cần propagation và parent-based nhất quán | Cần SDK nhận chính sách và propagation đúng | Bắt buộc tất cả span của một trace đến cùng tail sampler |
| Độ trễ trước khi thấy trace trong Jaeger | Thường thấp | Thường thấp | Cao hơn do decision_wait và xử lý policy |

Remote sampling và adaptive sampling của Jaeger không thay thế tail sampling. Chúng tập trung điều khiển xác suất hoặc giới hạn tốc độ ở đầu trace. Tail sampling phù hợp khi muốn chọn dựa trên thông tin chỉ xuất hiện sau khi request hoàn tất.

## Sampling ảnh hưởng đến dữ liệu quan sát như thế nào?

Sampling thay đổi tập trace mà người vận hành nhìn thấy. Jaeger chỉ có thể hiển thị những span đã được gửi, được giữ qua pipeline và được ghi vào storage. Vì vậy, số trace trong Jaeger không đồng nghĩa với tổng số request mà ứng dụng đã xử lý.

### Số lượng request và tỷ lệ lỗi

Nếu SDK chỉ giữ 10% trace, Jaeger thường chỉ thấy một phần request. Đếm số trace trong Jaeger rồi coi đó là tổng request sẽ làm thấp số liệu. Với sampling xác suất đồng đều và đủ lớn, có thể ước lượng tổng thể bằng cách hiệu chỉnh theo xác suất lấy mẫu; nhưng không nên coi kết quả là số đếm chính xác cho từng khoảng thời gian nhỏ.

Nếu policy giữ trace lỗi với xác suất cao hơn trace thành công, tập trace đã lưu bị thiên lệch về lỗi. Tỷ lệ lỗi tính trực tiếp từ các trace được giữ sẽ cao hơn tỷ lệ lỗi thực tế. Với policy giữ trace chậm, phân bố độ trễ trong Jaeger cũng bị thiên lệch về các request chậm.

### Phân bố latency và SLO

Head-based sampling xác suất có thể tạo mẫu đại diện tương đối tốt cho phân bố latency nếu quyết định sampling độc lập với kết quả request và không có thiên lệch theo service/operation. Dù vậy, mẫu nhỏ có thể bỏ lỡ các đuôi phân bố hiếm như P99 hoặc các lỗi rất ít gặp.

Tail sampling theo latency cố ý giữ nhiều trace chậm hơn. Dữ liệu này rất hữu ích để điều tra bottleneck nhưng không còn là mẫu ngẫu nhiên của toàn bộ traffic. Không nên tính P95/P99 tổng thể từ tập trace đã được chọn có chủ đích rồi dùng nó thay thế metrics/SLO chính thức.

Hãy dùng metrics backend để tính request rate, error rate và latency histogram cho SLO; dùng trace được lấy mẫu để điều tra nguyên nhân cụ thể. Nếu tạo metrics từ span, cần hiểu sampling policy và cách hệ thống hiệu chỉnh số liệu trước khi dùng làm chỉ số chính xác.

### Quan hệ dịch vụ và dependency graph

Dependency graph trong Jaeger được suy ra từ các span client/server đã thu thập. Nếu một service hoặc operation có sampling rate thấp hơn các service khác, một số cạnh trong đồ thị có thể ít xuất hiện hoặc biến mất. Điều này không nhất thiết có nghĩa service không còn được gọi.

Nếu các service trong cùng một luồng dùng chính sách không tương thích, trace có thể thiếu span ở một số nhánh. Parent-based sampling và context propagation giúp duy trì quyết định nhất quán giữa các service. Với remote sampling theo operation, hãy kiểm tra tên operation thực tế và chính sách mặc định để không vô tình loại một nhánh quan trọng.

### Trace lỗi và sự cố hiếm

Head sampling có thể bỏ lỡ lỗi hiếm vì quyết định được đưa ra trước khi biết kết quả. Nếu lỗi chỉ xảy ra 1 trong 100.000 request và sampling rate là 1%, có khả năng trace lỗi không xuất hiện trong Jaeger.

Tail sampling có thể giữ trace lỗi dựa trên span status ERROR, nhưng chỉ khi:

1. SDK đã gửi trace đến Collector.
2. Các service liên quan có instrumentation và propagation đúng.
3. Các span cần thiết đến cùng tail sampler trước khi quyết định.
4. Policy kiểm tra đúng trạng thái hoặc thuộc tính lỗi.
5. Bộ nhớ và decision_wait đủ để processor không loại trace trước khi xử lý.

Tail sampling không thể giữ một trace mà head sampler đã loại ở ứng dụng. Nếu cần ưu tiên lỗi bằng tail sampling, phải bảo đảm các service trong đường đi gửi span đầy đủ đến Collector.

### Chi phí và dung lượng

Lượng span lưu trữ phụ thuộc số request, tỷ lệ lấy mẫu, số span trung bình mỗi trace và kích thước trung bình của span. Ước lượng đơn giản:

\[
\text{span/giây} \approx
\text{request/giây} \times
\text{sampling rate} \times
\text{span trung bình/trace}
\]

Ví dụ, hệ thống có 2.000 request/giây, sampling rate 5% và trung bình 12 span mỗi trace:

\[
2.000 \times 0{,}05 \times 12 = 1.200
\]

Hệ thống sẽ tạo khoảng 1.200 span/giây được gửi đi nếu các giả định trên đúng. Đây là ước lượng ban đầu; kích thước span, retry, burst traffic và các pipeline khác sẽ ảnh hưởng dung lượng thực tế.

Head sampling giảm lượng span ngay từ ứng dụng. Tail sampling vẫn phải tiếp nhận các span trước khi quyết định, nên tiết kiệm storage nhưng không giảm tương ứng network và tài nguyên tiếp nhận phía trước.

## Những thao tác không phải sampling

Một số cơ chế có thể khiến dữ liệu biến mất nhưng không phải quyết định sampling ở cấp trace:

| Cơ chế | Hành vi | Tác động |
| --- | --- | --- |
| **Filter processor** | Loại span hoặc event theo điều kiện | Có thể làm trace thiếu span và phá vỡ quan hệ cha-con |
| **Attributes processor** | Sửa, xóa hoặc bổ sung thuộc tính | Thay đổi nội dung span; không nhất thiết loại trace |
| **Memory limiter** | Tạo back-pressure hoặc từ chối dữ liệu khi Collector gần cạn bộ nhớ | Dữ liệu có thể bị từ chối; cần theo dõi lỗi và retry |
| **Exporter queue/retry** | Tạm giữ và gửi lại dữ liệu khi backend gặp lỗi | Có thể gây trễ; queue trong bộ nhớ có thể mất khi restart |
| **Storage retention/TTL** | Xóa dữ liệu cũ theo thời hạn | Trace đã lưu có thể không còn truy vấn được sau thời hạn |
| **Query filter/time range** | Chỉ trả về dữ liệu khớp điều kiện tìm kiếm | Trace có thể tồn tại nhưng không xuất hiện trong kết quả hiện tại |

Đặc biệt, Filter Processor của Collector có thể loại span riêng lẻ và tạo trace không đầy đủ. Nếu mục tiêu là chọn cả trace theo lỗi hoặc latency, dùng tail sampling policy thay vì filter từng span không có ngữ cảnh trace đầy đủ.

## Chọn vị trí sampling theo mục tiêu vận hành

| Mục tiêu | Cách tiếp cận phù hợp | Lý do |
| --- | --- | --- |
| Giảm CPU, network và storage ngay tại ứng dụng | Head sampling | Quyết định trước khi export span |
| Quản lý tỷ lệ thống nhất cho nhiều service | Jaeger remote sampling | Chính sách tập trung, SDK nhận và áp dụng tại đầu trace |
| Giữ trace lỗi hoặc chậm | Tail sampling | Có thể đánh giá status, latency và attributes sau khi nhận span |
| Giữ một volume trace mục tiêu theo service/operation | Adaptive sampling | Tự điều chỉnh xác suất dựa trên traffic quan sát được |
| Dễ điều tra trong local/dev | Always-on sampling | Giữ toàn bộ trace khi lưu lượng nhỏ |
| Tạo mẫu nền nhưng vẫn ưu tiên lỗi | Head sampling cho baseline kết hợp tail sampling | Cần cân nhắc để head sampler không loại trước trace mà tail sampler cần thấy |

Một chiến lược production thường bắt đầu bằng tỷ lệ head sampling phù hợp với lưu lượng và chi phí. Với các service cần chính sách tập trung, có thể dùng Jaeger remote sampling. Nếu yêu cầu giữ trace lỗi hoặc chậm, triển khai tail sampling tại Collector gateway và bảo đảm toàn bộ span của một trace được định tuyến đến cùng instance.

Không có một tỷ lệ sampling phù hợp cho mọi service. Endpoint sức khỏe có thể không cần trace; luồng thanh toán hoặc xử lý đơn hàng có thể cần tỷ lệ cao hơn; service có lưu lượng rất lớn có thể cần rate limiting hoặc adaptive sampling. Hãy quyết định dựa trên yêu cầu điều tra, SLO, chi phí và năng lực storage.

## Quy trình kiểm tra sampling trong Jaeger v2

Khi trace không xuất hiện hoặc số liệu quan sát thay đổi bất thường, hãy kiểm tra từng vị trí ra quyết định:

1. **Kiểm tra SDK/agent**: đọc giá trị sampler, xác suất, cấu hình remote sampling và log khi không truy cập được policy server.
2. **Kiểm tra propagation**: xác nhận traceparent và sampled flag được truyền qua gateway, HTTP/RPC và message broker; kiểm tra các service dùng parent-based sampler đúng cách.
3. **Kiểm tra remote sampling**: xác nhận Jaeger bật remote_sampling extension, file chiến lược được đọc, service/operation name khớp và SDK có thể truy cập gRPC endpoint.
4. **Kiểm tra tail sampler**: xem policy, decision_wait, num_traces, bộ nhớ, số trace bị loại quá sớm và span đến muộn.
5. **Kiểm tra định tuyến**: nếu chạy nhiều tail sampler, xác nhận tất cả span cùng trace ID đến cùng instance.
6. **Kiểm tra pipeline sau sampling**: xem filter, exporter queue, retry, lỗi storage và tình trạng backend.
7. **Đối chiếu metrics độc lập**: so sánh số request và tỷ lệ lỗi từ metrics backend với số trace trong Jaeger; không dùng số trace đã sampling như tổng request.

### Thực hành kiểm chứng bằng ba request

Trong môi trường thử nghiệm, đặt **OTEL_TRACES_SAMPLER=always_on** cho các ứng dụng trên đường đi của trace để mọi span cần thiết được gửi đến Collector. Sau đó tạo ba loại request:

- Request bình thường có thời gian dưới ngưỡng latency.
- Request cố ý tạo lỗi để span có trạng thái ERROR.
- Request cố ý chậm vượt ngưỡng tail sampling.

Với head sampling 100%, xác nhận cả ba trace được gửi đến Collector. Sau đó bật tail sampling giữ ERROR và latency vượt ngưỡng, đồng thời giữ một tỷ lệ nhỏ trace bình thường. Kiểm tra trace lỗi và trace chậm xuất hiện trong Jaeger; một số trace bình thường có thể bị loại theo baseline policy.

Tiếp theo, thử giảm head sampling ở SDK. Khi trace bị loại ở đầu, tail sampler sẽ không nhận được trace đó dù policy có giữ lỗi. Bài thử này chứng minh rằng tail sampling chỉ có thể lựa chọn trong tập trace đã được gửi đến Collector.

## Theo dõi chất lượng sampling

Sampling cũng cần được quan sát như một phần của pipeline. Hãy theo dõi:

- Tỷ lệ trace được giữ theo service và operation.
- Số span được SDK export và Collector nhận.
- Số trace bị tail sampler loại, bị loại quá sớm hoặc đến sau quyết định.
- Độ trễ đánh giá sampling và thời gian trace nằm trong buffer.
- Bộ nhớ và số trace đang chờ quyết định.
- Queue, retry và lỗi exporter sau khi sampling.
- Chênh lệch giữa request metrics và số trace được lưu.

Nếu tỷ lệ trace trong Jaeger giảm đột ngột, cần phân biệt chính sách sampling vừa thay đổi với lỗi exporter, collector, storage hoặc query. Nếu request rate không đổi nhưng trace rate giảm, kiểm tra sampler và remote policy trước khi kết luận ứng dụng không còn tạo trace.

## Thực hành tốt

- Xác định rõ vị trí quyết định sampling của từng pipeline: SDK, remote sampling hay tail sampler.
- Dùng parent-based sampling và propagation nhất quán để tránh trace bị chia nhỏ giữa các service.
- Dùng head sampling khi cần giảm tải sớm; dùng tail sampling khi cần chọn theo lỗi hoặc latency cuối cùng.
- Remote sampling tập trung hóa chính sách nhưng không thay đổi vị trí quyết định của head sampler.
- Khi dùng tail sampling, gửi mọi span cần thiết đến cùng instance theo trace ID; cấp đủ bộ nhớ và decision_wait.
- Không kết hợp head sampling thấp với kỳ vọng tail sampler sẽ khôi phục các trace đã bị loại ở SDK.
- Đặt default strategy rõ ràng trong Jaeger remote sampling; không phụ thuộc tỷ lệ mặc định ngoài dự kiến.
- Dùng metrics backend cho request rate, error rate và latency SLO; dùng trace được lấy mẫu để điều tra.
- Đánh giá ảnh hưởng của sampling đến dependency graph, phân bố latency và tỷ lệ lỗi trước khi so sánh dữ liệu giữa các service.
- Phân biệt sampling với filter processor, exporter failure, retention và query filter.
- Theo dõi số span đến muộn, trace bị loại quá sớm và lỗi storage để biết dữ liệu mất ở vị trí nào.

## Tài liệu tham khảo

- [Jaeger v2 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Java – Configure the SDK](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Collector – Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [OpenTelemetry Collector – Agent to Gateway Deployment](https://opentelemetry.io/docs/collector/deploy/other/agent-to-gateway/)
