# Span đến muộn, thời gian chờ và giới hạn bộ nhớ khi lấy mẫu

Tail sampling cho phép quyết định giữ hay loại một trace sau khi Collector đã nhận được các span của trace đó. Nhờ vậy, hệ thống có thể ưu tiên trace có lỗi, thời gian xử lý dài hoặc thuộc nhóm dịch vụ quan trọng thay vì chỉ chọn ngẫu nhiên một tỷ lệ request ngay tại SDK. Đổi lại, Collector phải giữ các span trong bộ nhớ để chờ thêm dữ liệu. Nếu thời gian chờ quá ngắn, một số span chưa kịp đến khi quyết định được đưa ra; nếu thời gian chờ hoặc số trace chờ quá lớn, bộ nhớ có thể tăng mạnh.

Trong kiến trúc Jaeger v2, tail sampling có thể được cấu hình trong Collector pipeline của Jaeger v2 nếu bản phân phối đang dùng có processor tương ứng, hoặc đặt ở một Collector gateway phía trước Jaeger v2. Cần hiểu ba giới hạn chính: `decision_wait` quyết định thời gian chờ để gom span, `num_traces` giới hạn số trace đang được giữ để xét quyết định, còn memory limiter bảo vệ tiến trình khỏi áp lực bộ nhớ. Các giá trị này phải được chọn cùng nhau dựa trên tốc độ trace, độ dài request, độ trễ mạng và kích thước span thực tế.

## 1. Vì sao tail sampling phải chờ span?

Một trace phân tán có thể đi qua nhiều dịch vụ và nhiều tiến trình. Span gốc được tạo ở dịch vụ đầu tiên; các dịch vụ tiếp theo tạo span con khi nhận context. Những span này không nhất thiết đến Collector cùng lúc hoặc theo đúng thứ tự thời gian. Một dịch vụ downstream có thể xử lý lâu, gửi batch trễ hoặc tạm thời mất kết nối. Vì vậy, khi Collector nhận span đầu tiên, trace có thể chưa hoàn chỉnh.

Ví dụ một request đi qua ba dịch vụ:

```mermaid
sequenceDiagram
    participant A as Checkout
    participant B as Payment
    participant C as Inventory
    participant T as Tail sampler
    A->>B: Gọi thanh toán
    B->>C: Kiểm tra tồn kho
    C-->>B: Span kết thúc sớm
    B-->>A: Thanh toán chậm
    A->>T: Span checkout đến
    C->>T: Span inventory đến
    B->>T: Span payment đến muộn
    Note over T: Chờ đủ dữ liệu rồi mới quyết định
```

Nếu sampler quyết định ngay sau khi nhận span checkout, nó có thể chưa biết payment đã lỗi hoặc mất nhiều thời gian. Tail sampling giữ trace tạm thời để đánh giá chính sách trên dữ liệu đã nhận trong khoảng chờ.

Head sampling hoạt động khác: SDK quyết định khi trace bắt đầu, trước khi biết kết quả cuối cùng. Head sampling giảm lưu lượng và bộ nhớ ở Collector, nhưng không thể chọn riêng những trace chỉ được xác định là lỗi hoặc chậm sau khi xử lý hoàn tất. Tail sampling phù hợp khi quyết định cần dựa trên trạng thái hoặc độ trễ cuối cùng, nhưng đòi hỏi Collector có đủ span và tài nguyên để chờ.

## 2. Span đến muộn và ảnh hưởng đến quyết định

Span có thể đến muộn vì nhiều nguyên nhân:

- Một dịch vụ downstream xử lý lâu hơn các dịch vụ khác.
- SDK export theo batch hoặc flush theo chu kỳ, nên span đã kết thúc nhưng chưa được gửi.
- Mạng, proxy, service mesh hoặc Collector tầng trước làm tăng độ trễ truyền.
- Một trace đi qua nhiều Collector hoặc nhiều node với tải không đồng đều.
- Retry khi export thất bại làm một phần span tới sampler sau các span khác.
- Công việc bất đồng bộ hoặc message consumer hoàn tất sau request ban đầu.

`decision_wait` là khoảng thời gian tail sampling chờ thêm span của một trace trước khi đánh giá chính sách. Nếu khoảng chờ ngắn hơn độ trễ thực tế của các span quan trọng, sampler có thể đưa ra quyết định trên trace chưa đủ dữ liệu. Ví dụ, chính sách giữ trace có span lỗi sẽ bỏ lỡ lỗi nếu span báo lỗi chỉ đến sau khi sampler đã quyết định loại trace.

Cần phân biệt hai trường hợp:

1. **Span đến trong thời gian chờ:** span được thêm vào trace đang được giữ trong bộ nhớ và có thể tham gia quyết định cuối cùng.
2. **Span đến sau khi đã có quyết định:** sampler cần biết trace đó đã được giữ hay loại để xử lý span muộn nhất quán. Một số phiên bản tail sampling processor hỗ trợ decision cache cho quyết định đã đưa ra; nếu cache không có, đã bị loại khỏi cache hoặc không được cấu hình, span muộn có thể bị xem như một trace mới chưa đầy đủ và tạo ra kết quả không mong muốn.

Decision cache thường có vùng lưu quyết định sampled và non-sampled. Khi span muộn mang trace ID đã có quyết định còn nằm trong cache, processor có thể áp dụng lại quyết định đó thay vì đánh giá nó như một trace mới. Kích thước cache phải đủ cho lượng trace và khoảng thời gian span có thể đến trễ. Cache không thay thế `decision_wait`: nó hỗ trợ xử lý nhất quán sau quyết định, còn thời gian chờ vẫn quyết định lượng dữ liệu được xem trước khi ra quyết định.

## 3. Chọn decision_wait theo độ trễ thực tế

Không nên chọn `decision_wait` chỉ dựa trên một giá trị mặc định. Hãy đo thời gian từ lúc span đầu tiên của trace tới sampler đến lúc các span quan trọng còn lại tới. Dữ liệu cần đo nên bao gồm giờ cao điểm, request dài, retry, message queue và các đường đi xuyên vùng mạng.

Một cách tiếp cận:

1. Thu thập phân phối độ trễ đến của span trong cùng trace.
2. Xác định percentile cần bao phủ, ví dụ p95 hoặc p99 tùy yêu cầu giữ trace.
3. Cộng biên dự phòng cho dao động mạng, batch export và tải tăng đột biến.
4. Đặt `decision_wait` lớn hơn khoảng thời gian mà phần lớn span quan trọng cần để tới sampler.
5. Theo dõi tỷ lệ span đến sau quyết định và điều chỉnh lại.

Ví dụ, nếu hầu hết span quan trọng đến trong 5 giây, nhưng một số request qua message queue có thể mất 12 giây, đặt thời gian chờ 15–20 giây có thể là điểm khởi đầu để thử nghiệm. Đây không phải con số cố định cho mọi hệ thống; phải đo lại với tải thực tế và yêu cầu điều tra.

Thời gian chờ càng dài thì trace càng có cơ hội đầy đủ, nhưng số trace đồng thời nằm trong bộ nhớ cũng tăng. Với tốc độ 2.000 trace mới mỗi giây và `decision_wait` 15 giây, sampler có thể cần giữ xấp xỉ 30.000 trace đang chờ trong điều kiện ổn định, chưa tính burst và các trace có nhiều span. Nếu tăng thời gian chờ gấp đôi trong khi lưu lượng không đổi, số trace chờ trung bình cũng tăng gần gấp đôi.

`decision_wait` không phải timeout của request ứng dụng và cũng không phải thời gian lưu trace trong Jaeger storage. Nó chỉ là cửa sổ chờ dữ liệu để sampler đưa ra quyết định. Sau khi trace được chọn, exporter và storage có độ trễ riêng.

## 4. Giới hạn số trace đang chờ bằng num_traces

`num_traces` giới hạn số trace mà tail sampling processor giữ đồng thời để chờ quyết định. Đây là giới hạn số trace, không phải số span và cũng không phải giới hạn byte bộ nhớ. Một trace nhỏ có thể chỉ gồm vài span; một trace lớn có thể có hàng trăm span cùng nhiều event và attributes. Vì vậy, cùng một `num_traces` có thể tiêu thụ bộ nhớ rất khác nhau tùy workload.

Nếu số trace mới đến nhanh hơn tốc độ đưa ra quyết định, số trace chờ sẽ tăng. Khi đạt `num_traces`, processor phải giải phóng chỗ để tiếp tục xử lý. Tail sampling processor có thể buộc đưa ra quyết định sớm cho trace đã chờ lâu nhất khi chạm giới hạn, tùy hành vi của phiên bản. Khi đó trace được đánh giá trước khi hết `decision_wait`, nên span đến sau có thể không được tính trong quyết định ban đầu.

Không nên đặt `num_traces` quá thấp để giảm RAM mà không đánh giá ảnh hưởng. Nếu trace thường có nhiều span hoặc downstream có độ trễ lớn, giới hạn thấp làm tăng khả năng quyết định sớm. Ngược lại, đặt quá cao có thể khiến bộ nhớ vượt giới hạn container khi tải tăng.

Cần theo dõi:

- Số trace đang chờ trong tail sampler.
- Số lần đạt giới hạn trace hoặc buộc quyết định sớm.
- Số span đến sau quyết định.
- Số trace được sampled và non-sampled.
- Số span bị drop hoặc từ chối do áp lực bộ nhớ.
- Mức sử dụng heap/RSS và giới hạn bộ nhớ container.

Tên metric cụ thể có thể thay đổi theo phiên bản Collector và processor. Hãy dùng telemetry nội bộ của component đang chạy để xác nhận các metric có sẵn, thay vì giả định tên metric từ phiên bản khác.

## 5. Ước lượng dung lượng trace chờ

Có thể ước lượng sơ bộ số trace đang chờ bằng công thức:

```text
Số trace chờ trung bình ≈ tốc độ trace mới mỗi giây × decision_wait (giây)
```

Ví dụ:

| Tốc độ trace mới | decision_wait | Trace chờ trung bình ước tính |
|---:|---:|---:|
| 500 trace/s | 10 giây | 5.000 |
| 1.000 trace/s | 15 giây | 15.000 |
| 2.000 trace/s | 15 giây | 30.000 |
| 3.000 trace/s | 20 giây | 60.000 |

Đây là ước lượng theo trạng thái ổn định. Lưu lượng thực tế thường có burst, trace có thời gian xử lý khác nhau và processor có thể giữ trace lâu hơn do quyết định hoặc retry. Vì vậy, `num_traces` cần có biên cho giờ cao điểm, không nên đặt đúng bằng tích trung bình.

Bộ nhớ tiêu thụ còn phụ thuộc số span trên mỗi trace, số lượng attributes, kích thước chuỗi, event, link và dữ liệu nội bộ của processor. Có thể đo bộ nhớ thực tế bằng cách chạy tải đại diện, lấy mức RAM tăng khi số trace chờ tăng và dùng kết quả để ước lượng dung lượng cần thiết. Không lấy một hệ số byte/trace cố định từ môi trường khác rồi áp dụng trực tiếp.

Một quy trình sizing có kiểm soát:

1. Đo trace mới mỗi giây ở tải bình thường và đỉnh.
2. Chọn `decision_wait` theo phân phối độ trễ span.
3. Tính số trace chờ trung bình ở tải đỉnh.
4. Cộng biên cho burst và biến động của số span trên mỗi trace.
5. Chạy thử để đo RAM thực tế khi tail sampler đạt mức trace dự kiến.
6. Chọn `num_traces` và memory limit sao cho có khoảng dự phòng cho batch, queue, exporter và các component khác trong cùng tiến trình.

Không dùng toàn bộ bộ nhớ container cho tail sampler. Collector còn cần bộ nhớ cho receiver, batch processor, exporter queue, connection, metadata và runtime. Nếu Jaeger v2 chạy nhiều extension trong cùng tiến trình, phải tính cả phần bộ nhớ của Query và storage client theo kiến trúc triển khai.

## 6. Dùng decision cache để xử lý span đến sau quyết định

Khi trace đã được sampled hoặc non-sampled, span có cùng trace ID vẫn có thể đến muộn. Decision cache giúp processor nhớ quyết định trước đó trong một khoảng hoạt động của cache, nhờ vậy span đến sau có thể được xử lý theo cùng quyết định.

Ví dụ cấu hình minh họa cho phiên bản tail sampling processor hỗ trợ decision cache:

```yaml
processors:
  tail_sampling:
    decision_wait: 15s
    num_traces: 60000
    expected_new_traces_per_sec: 2000
    decision_cache:
      sampled_cache_size: 100000
      non_sampled_cache_size: 100000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1500
```

`sampled_cache_size` và `non_sampled_cache_size` là kích thước cache theo số quyết định tương ứng, không phải dung lượng byte. Cấu hình trên chỉ minh họa mối quan hệ giữa thời gian chờ, số trace đang giữ, tốc độ trace mới và cache; hãy kiểm tra schema của phiên bản `tail_sampling` được đóng gói trong Collector hoặc Jaeger v2 đang triển khai. Nếu component chưa hỗ trợ `decision_cache`, không thêm trường này vào cấu hình vì Collector có thể từ chối khởi động.

Cache quá nhỏ có thể bị ghi đè trước khi span muộn xuất hiện. Cache quá lớn cũng tiêu thụ bộ nhớ. Kích thước nên dựa trên tốc độ quyết định trace và khoảng thời gian span có thể đến trễ. Nếu cần giữ quyết định lâu hơn, phải đánh giá giới hạn cache và tải; không giả định cache tồn tại vô thời hạn.

Decision cache cũng không thể khôi phục span đã bị loại ở SDK hoặc bị filter ở một tầng trước. Nó chỉ giúp xử lý nhất quán những span thực sự tới được sampler sau khi quyết định đã được ghi nhận.

## 7. Kết hợp memory_limiter với tail sampling

Tail sampling giữ dữ liệu trong bộ nhớ, nên cần một giới hạn tài nguyên ở đầu pipeline. Processor `memory_limiter` theo dõi mức sử dụng bộ nhớ và tạo backpressure hoặc từ chối dữ liệu khi vượt ngưỡng được cấu hình. Nó giúp bảo vệ tiến trình Collector khỏi cạn RAM, nhưng không tự động làm cho cấu hình tail sampling đủ dung lượng.

Ví dụ pipeline:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 4096
    spike_limit_mib: 512

  tail_sampling:
    decision_wait: 15s
    num_traces: 60000
    expected_new_traces_per_sec: 2000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1500

  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger-v2.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/jaeger]
```

Trong ví dụ, `memory_limiter` đứng trước `tail_sampling` để kiểm soát bộ nhớ sớm. `tail_sampling` giữ trace và quyết định theo trạng thái lỗi hoặc độ trễ; `batch` gom dữ liệu đã được chọn trước khi export tới Jaeger v2 qua OTLP. `tls.insecure: true` chỉ là ví dụ cho mạng thử nghiệm nội bộ; production cần cấu hình TLS và xác thực thích hợp.

`limit_mib` là ngưỡng bộ nhớ mà processor sử dụng để điều tiết, còn `spike_limit_mib` tạo khoảng đệm cho đột biến. Cần đặt chúng thấp hơn giới hạn container đủ để runtime và các component khác còn bộ nhớ hoạt động. Giá trị cụ thể phụ thuộc số CPU, RAM, heap, cấu hình Go runtime, queue và kích thước trace.

Khi memory limiter từ chối dữ liệu, khả năng retry phụ thuộc exporter và tầng gửi trước đó. SDK hoặc Collector upstream cần có retry/backoff phù hợp; nếu nguồn không retry hoặc queue bị đầy, span vẫn có thể mất. Do đó, memory limiter là cơ chế bảo vệ, không phải cơ chế lưu trữ bền vững.

## 8. Định tuyến mọi span của một trace tới cùng sampler

Tail sampling chỉ chính xác khi một processor nhìn thấy đủ span của cùng trace. Nếu có nhiều gateway replica sau một Kubernetes Service load balance ngẫu nhiên, các span cùng trace có thể bị gửi tới các replica khác nhau. Mỗi replica sẽ giữ một phần trace và đưa ra quyết định dựa trên dữ liệu thiếu.

Trong kiến trúc nhiều replica, cần định tuyến theo trace ID để mọi span của cùng trace tới cùng sampler. Một Collector gateway có thể nhận dữ liệu từ các Collector tầng trước thông qua load balancing exporter được cấu hình với routing key là trace ID hoặc cơ chế consistent hashing tương đương.

```mermaid
flowchart LR
    A["SDK / Node Collectors"] --> L["Load balancing theo trace ID"]
    L --> G1["Tail sampler A"]
    L --> G2["Tail sampler B"]
    G1 --> J["Jaeger v2"]
    G2 --> J
```

Cần kiểm tra cả quá trình scale và rollout. Khi số replica thay đổi, thuật toán phân phối có thể chuyển một số trace đang hoạt động sang replica khác. Kết hợp thời gian chờ, drain kết nối, readiness và chiến lược rollout để giảm khả năng một trace bị chia giữa hai sampler. Với hệ thống yêu cầu tính nhất quán cao, hãy kiểm thử tình huống gateway restart hoặc scale trong lúc trace vẫn đang chờ.

Nếu không thể bảo đảm định tuyến theo trace ID, cân nhắc chỉ dùng head sampling hoặc đặt tail sampler ở một điểm đơn có đủ dữ liệu. Một Service Kubernetes thông thường chỉ cân bằng kết nối hoặc request theo cơ chế mạng; nó không tự hiểu trace ID để giữ affinity giữa các span được gửi ở các request OTLP khác nhau.

## 9. Cấu hình và thứ tự pipeline trong Jaeger v2

Jaeger v2 sử dụng kiến trúc OpenTelemetry Collector, nhưng tập component có sẵn phụ thuộc image/distribution và phiên bản. Trước khi dùng `tail_sampling` hoặc `memory_limiter`, xác nhận component tương ứng có trong bản Jaeger v2 đang chạy. Nếu processor được đặt ở Collector gateway độc lập phía trước Jaeger, hãy xác nhận phiên bản Collector đó hỗ trợ cấu hình tương ứng.

Thứ tự pipeline thường cần bảo đảm:

1. Receiver nhận OTLP.
2. `memory_limiter` đứng sớm để bảo vệ bộ nhớ.
3. Các processor bổ sung hoặc chuẩn hóa thuộc tính cần cho sampling chạy trước `tail_sampling`.
4. `tail_sampling` giữ span và đưa ra quyết định.
5. `batch` gom các span đã được chọn.
6. Exporter gửi dữ liệu tới Jaeger v2 hoặc storage pipeline đích.

Nếu sampling policy dựa trên thuộc tính `deployment.environment.name` nhưng Resource processor chỉ bổ sung trường này sau tail sampler, chính sách sẽ không thấy giá trị mong muốn. Tương tự, nếu filter xóa thuộc tính trạng thái lỗi trước khi tail sampler đánh giá, policy giữ trace lỗi có thể không hoạt động. Thứ tự processor phải phản ánh phụ thuộc dữ liệu giữa các bước.

Không đặt `batch` trước tail sampler chỉ để giảm số request mà chưa hiểu hành vi pipeline. Tail sampling cần nhận được các span để gom theo trace ID và thời gian; batching ở tầng gửi trước đó vẫn có thể được dùng, nhưng không thay thế cửa sổ chờ và định tuyến đúng. Hãy theo dõi độ trễ và kích thước batch để tránh tạo thêm độ trễ không cần thiết.

## 10. Chẩn đoán mất span và áp lực bộ nhớ

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Trace thiếu span downstream | `decision_wait` quá ngắn hoặc downstream export trễ | Đo thời điểm span đến sampler và tăng cửa sổ chờ có kiểm soát |
| Trace lỗi không được giữ | Span lỗi đến sau quyết định hoặc status không được tạo đúng | Kiểm tra thời gian đến, span status và policy |
| Trace bị quyết định sớm khi tải tăng | `num_traces` quá thấp so với tốc độ trace và thời gian chờ | So sánh trace mới/s, số trace chờ và giới hạn |
| Collector tăng RAM hoặc OOM | Trace quá lớn, cửa sổ chờ dài, số trace chờ cao hoặc queue lớn | Kiểm tra RSS/heap, `num_traces`, `decision_wait` và memory limiter |
| Span muộn tạo trace rời rạc | Decision cache không bật, quá nhỏ hoặc đã eviction | Kiểm tra hỗ trợ cache, kích thước và lưu lượng span trễ |
| Một trace bị chia giữa nhiều gateway | Định tuyến không theo trace ID hoặc topology thay đổi | Kiểm tra load balancing exporter và replica nhận span |
| Span bị từ chối ở receiver | Memory limiter tạo backpressure hoặc nguồn retry không phù hợp | Đọc response OTLP, log và metric của receiver |
| Tỷ lệ trace được giữ thay đổi bất thường | Policy, head sampling, overflow hoặc cache thay đổi | Kiểm tra cấu hình sampler ở SDK và Collector |

Quy trình điều tra:

1. Chọn trace ID có span thiếu và xác định dịch vụ nào lẽ ra phải tạo span đó.
2. Kiểm tra SDK có tạo span và export nó không; trace bị head sampling loại ở nguồn sẽ không tới tail sampler.
3. Xác định span đã tới Collector nào và thời điểm nhận.
4. Kiểm tra sampler đã quyết định lúc nào, trace có chạm `num_traces` hay không và cache có còn quyết định cho trace ID đó không.
5. Kiểm tra metric memory limiter, RSS, queue, retry và số span drop.
6. Xác minh tất cả span của trace được định tuyến tới cùng sampler.
7. Sau khi trace được sampled, kiểm tra exporter OTLP và Jaeger storage để phân biệt lỗi sampling với lỗi ghi dữ liệu.

Đừng chỉ tăng `decision_wait` khi thấy thiếu span. Nếu nguyên nhân là routing sai hoặc SDK không export, tăng thời gian chờ chỉ làm tăng bộ nhớ và độ trễ. Tương tự, tăng `num_traces` mà không đo kích thước trace có thể đẩy tiến trình tới OOM. Hãy xác định điểm mất dữ liệu trước khi điều chỉnh tham số.

## 11. Thực hành chọn tham số theo tải

Giả sử hệ thống có tốc độ 1.500 trace mới mỗi giây ở giờ cao điểm. Đo đạc cho thấy 99% span quan trọng đến sampler trong vòng 12 giây, còn các trace có message consumer chậm có thể kéo dài hơn. Một cấu hình thử nghiệm có thể bắt đầu với `decision_wait` 15 giây và `num_traces` lớn hơn mức trung bình 22.500 trace đang chờ, chẳng hạn 40.000–50.000 để có khoảng dự phòng. Đây chỉ là điểm khởi đầu; cần chạy tải đại diện để đo RAM và tỷ lệ span đến sau quyết định.

Nếu tăng `decision_wait` lên 25 giây, số trace chờ trung bình ở cùng tốc độ sẽ tăng lên khoảng 37.500. Khi đó cần tăng `num_traces` hoặc giảm lưu lượng bằng head sampling có chủ đích, đồng thời xác minh memory limiter còn đủ khoảng trống. Nếu không đủ RAM, có thể tách tail sampler thành gateway pool có routing theo trace ID và mở rộng theo tải, thay vì tăng vô hạn giới hạn bộ nhớ của một pod.

Trong quá trình thử nghiệm, thay đổi từng tham số một và ghi lại:

- Tốc độ trace mới và số span trung bình mỗi trace.
- Phân phối độ trễ span đến sampler.
- Số trace đang chờ và số lần đạt giới hạn.
- Tỷ lệ trace được sampled theo từng policy.
- RAM cao nhất, số lần memory limiter từ chối dữ liệu và số lần restart.
- Số span đến sau quyết định và tình trạng cache.
- Độ trễ export sau khi sampler đưa ra quyết định.

Kết quả cần được đánh giá cả về khả năng giữ trace quan trọng lẫn chi phí tài nguyên. Một cấu hình giữ được nhiều trace lỗi nhưng gây OOM hoặc làm tăng queue tới mức mất dữ liệu cũng không đáp ứng mục tiêu vận hành.

## 12. Checklist vận hành tail sampling

- Đo độ trễ đến của span và chọn `decision_wait` theo percentile phù hợp.
- Tính số trace chờ dựa trên trace mới mỗi giây nhân với thời gian chờ.
- Đặt `num_traces` có biên cho burst và trace có kích thước lớn.
- Cấu hình `expected_new_traces_per_sec` theo tốc độ trace mới dự kiến để processor chuẩn bị cấu trúc nội bộ phù hợp.
- Bật decision cache nếu phiên bản hỗ trợ và có nhu cầu xử lý span đến sau quyết định.
- Định tuyến mọi span cùng trace ID tới cùng sampler.
- Đặt `memory_limiter` sớm trong pipeline và dành bộ nhớ cho receiver, queue, exporter và runtime.
- Đặt processor chuẩn hóa thuộc tính trước sampler nếu policy phụ thuộc các trường đó.
- Kiểm tra head sampling ở SDK để biết trace nào đã bị loại trước Collector.
- Theo dõi số trace chờ, overflow, late spans, cache, RAM, queue và span drop.
- Kiểm thử khi gateway restart, scale và rollout.
- Xác nhận trace được export, lưu vào Jaeger v2 và truy vấn đầy đủ sau sampling.

Tail sampling cân bằng giữa độ đầy đủ của trace, thời gian ra quyết định và bộ nhớ Collector. `decision_wait` cần đủ dài để các span quan trọng đến, `num_traces` cần đủ lớn cho lượng trace đồng thời, decision cache giúp áp dụng nhất quán quyết định với span đến muộn, còn `memory_limiter` bảo vệ tiến trình trước tải vượt dự kiến. Khi kết hợp các tham số này với định tuyến theo trace ID và giám sát pipeline, Jaeger v2 có thể giữ được trace có giá trị điều tra mà vẫn kiểm soát độ trễ và tài nguyên.
