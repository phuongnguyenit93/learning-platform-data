# Lấy mẫu xác suất và giới hạn số trace theo thời gian

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này trình bày cách kiểm soát lượng trace gửi tới Jaeger v2 bằng lấy mẫu xác suất và chính sách giới hạn tốc độ. Jaeger v2 tiếp nhận trace qua OpenTelemetry Protocol (OTLP), xử lý dữ liệu bằng pipeline dựa trên OpenTelemetry Collector, lưu trữ và cung cấp khả năng truy vấn. Khi lưu lượng tăng, việc thu thập mọi trace có thể làm tăng băng thông, CPU, bộ nhớ và dung lượng lưu trữ. Sampling giúp chọn phần dữ liệu đại diện để quan sát hệ thống trong giới hạn tài nguyên.

Hai cơ chế có mục tiêu khác nhau. Lấy mẫu xác suất chọn trace theo một tỷ lệ kỳ vọng, ví dụ 5% trace đầu vào. Giới hạn tốc độ đặt ngân sách cho lượng dữ liệu được giữ trong một khoảng thời gian. Tỷ lệ xác suất không phải hạn mức cứng: ở một giây cụ thể, số trace được chọn có thể cao hoặc thấp hơn kỳ vọng. Ngược lại, rate limiting có thể giới hạn tốc độ đầu ra theo đơn vị mà processor hỗ trợ. Khi triển khai Jaeger v2, cần phân biệt lấy mẫu ở ứng dụng, lấy mẫu xác suất tại Collector và tail sampling có chính sách rate limiting.

## 1. Vì sao cần lấy mẫu trace

Một trace mô tả hành trình của một request hoặc một công việc phân tán. Mỗi trace có thể chứa nhiều span, từ span server ở điểm vào đến các span client, database và consumer. Số span tăng theo số request và độ phức tạp của luồng xử lý.

Ví dụ một dịch vụ nhận 8.000 request mỗi giây. Nếu mỗi request tạo trung bình 12 span, hệ thống có thể phát sinh khoảng 96.000 span mỗi giây trước khi tính retry, tác vụ nền hoặc các service khác. Lưu tất cả trace trong thời gian dài có thể vượt ngân sách lưu trữ và làm tăng chi phí truyền, xử lý, truy vấn.

Sampling cho phép chọn một tập trace để phân tích. Mục tiêu là giữ đủ dữ liệu để nhận diện độ trễ, lỗi và quan hệ dịch vụ, đồng thời kiểm soát chi phí. Một chính sách sampling cần trả lời:

- Chọn theo tỷ lệ hay theo ngân sách tốc độ?
- Quyết định tại SDK của ứng dụng hay tại Collector?
- Có cần ưu tiên trace lỗi hoặc trace chậm không?
- Các span của cùng trace có được xử lý nhất quán không?
- Ngân sách áp dụng cho một Collector hay toàn bộ cụm?
- Khi tải tăng đột biến, hệ thống cần giữ lại loại trace nào?

Không có một tỷ lệ đúng cho mọi dịch vụ. Một API có lưu lượng lớn và hành vi ổn định có thể dùng tỷ lệ thấp hơn một luồng thanh toán ít request nhưng cần điều tra lỗi chi tiết. Hãy chọn sampling theo yêu cầu vận hành, độ quan trọng của dịch vụ và ngân sách telemetry.

## 2. Lấy mẫu xác suất hoạt động như thế nào

Lấy mẫu xác suất chọn một trace với xác suất đã cấu hình. Nếu tỷ lệ là \(p\), số trace được giữ trong dài hạn có kỳ vọng bằng tổng số trace đầu vào nhân với \(p\).

Ví dụ, với tỷ lệ 5%:

\[
N_{\text{sampled}} \approx N_{\text{incoming}} \times 0.05
\]

Nếu có 20.000 trace đầu vào mỗi giây, số trace được chọn trung bình khoảng 1.000 trace mỗi giây. Con số thực tế trong từng giây có thể dao động quanh mức này vì đây là lấy mẫu xác suất, không phải giới hạn cứng.

Một bộ lấy mẫu dựa trên Trace ID có thể tính một giá trị băm ổn định từ Trace ID rồi so sánh với ngưỡng xác suất. Khi cùng Trace ID đi qua nhiều service, các thành phần dùng cùng quy tắc có thể đưa ra quyết định nhất quán. Điều này giúp tránh tình trạng một service giữ trace còn service khác tự loại các span thuộc cùng trace.

Cần phân biệt quyết định theo trace với quyết định độc lập theo từng span. Nếu mỗi span được chọn ngẫu nhiên riêng lẻ, trace có thể chỉ còn một phần cây span. Với truy vết phân tán, quyết định sampling nên nhất quán trên toàn trace; các span con thường kế thừa quyết định của parent.

### Head sampling tại ứng dụng Java

Head sampling quyết định khi trace bắt đầu, thường tại SDK trong ứng dụng. Với OpenTelemetry Java SDK, có thể dùng sampler theo tỷ lệ Trace ID và bọc bằng parent-based sampler:

~~~java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(
        Sampler.parentBased(
            Sampler.traceIdRatioBased(0.05)
        )
    )
    .build();
~~~

Trong ví dụ, trace gốc được chọn với tỷ lệ 5%. Span con tuân theo quyết định của parent. Nếu request nhận context từ một service khác, parent-based sampler tôn trọng cờ sampling được truyền trong trace context theo quy tắc của sampler.

Khi dùng OpenTelemetry Java agent hoặc cơ chế autoconfigure tương ứng, có thể cấu hình qua biến môi trường:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.05
~~~

Tên sampler và giá trị đối số phải tương thích với phiên bản OpenTelemetry SDK hoặc Java agent đang triển khai. Đặt cấu hình đồng nhất giữa các dịch vụ để tránh quyết định sampling không nhất quán ở những trace bắt đầu độc lập. Với trace đã có parent, việc giữ quyết định của parent là điều quan trọng hơn việc mỗi service tự áp một tỷ lệ mới.

Head sampling giảm dữ liệu ngay tại nguồn, do đó tiết kiệm cả băng thông và tài nguyên Collector. Tuy nhiên, quyết định được đưa ra trước khi biết request có chậm hoặc thất bại hay không. Nếu trace bị loại ở SDK, Jaeger v2 và tail sampling phía sau không thể khôi phục các span đó.

## 3. Lấy mẫu xác suất tại OpenTelemetry Collector

Có thể đặt processor **probabilistic_sampler** trong pipeline Collector để chọn trace theo tỷ lệ khi dữ liệu đã tới Collector. Cách này cho phép quản lý chính sách ở tầng thu thập tập trung, đặc biệt khi ứng dụng không thể thay đổi cấu hình SDK nhanh chóng.

Ví dụ phần cấu hình processor:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512

  probabilistic_sampler:
    sampling_percentage: 5
    hash_seed: 22

  batch:
    send_batch_size: 8192
    timeout: 5s
~~~

Đây là phần cấu hình processor minh họa. Cần nối các processor vào traces pipeline đang nhận OTLP và xuất dữ liệu tới backend được cấu hình cho Jaeger v2. Giá trị bộ nhớ và batch phải được điều chỉnh theo giới hạn tài nguyên của Collector, kích thước span và lưu lượng thực tế.

**sampling_percentage** là tỷ lệ xác suất được chọn. **hash_seed** tham gia vào phép băm dùng để ra quyết định. Khi có nhiều Collector replica cùng thực hiện lấy mẫu xác suất, cần cấu hình seed và chính sách tương thích giữa các replica để cùng một Trace ID không nhận kết quả trái ngược. Đồng thời, các span thuộc một trace cần được định tuyến nhất quán nếu kiến trúc xử lý yêu cầu cùng một Collector quan sát toàn bộ trace.

Processor xác suất tại Collector có thể giảm lượng dữ liệu chuyển tiếp tới storage, nhưng dữ liệu đã đi qua mạng từ ứng dụng tới Collector. Nếu mục tiêu chính là giảm băng thông từ pod ứng dụng, head sampling tại SDK phù hợp hơn. Nếu mục tiêu là thay đổi chính sách tập trung, Collector sampling có thể thuận tiện hơn.

Không đặt một probabilistic sampler với tỷ lệ thấp trước tail sampling nếu yêu cầu là giữ trace lỗi hoặc trace chậm. Span bị loại ở bước trước sẽ không còn để tail sampler đánh giá. Nếu dùng cả hai cơ chế, phải xác định rõ tỷ lệ ở nguồn, tỷ lệ ở Collector và loại trace nào có thể bị loại tại từng bước.

## 4. Giới hạn tốc độ và khác biệt với tỷ lệ xác suất

Giới hạn tốc độ đặt ngân sách cho dữ liệu được chấp nhận trong một đơn vị thời gian. Một bộ lấy mẫu xác suất có thể giữ trung bình 1.000 trace mỗi giây nhưng không cam kết mỗi giây chỉ có tối đa 1.000 trace. Khi tải tăng hoặc biến động ngẫu nhiên, số được chọn trong một khoảng ngắn có thể vượt mức trung bình.

Rate limiting phù hợp khi hệ thống cần kiểm soát lượng telemetry được chuyển tiếp trong một khoảng thời gian. Trong OpenTelemetry Collector, tail sampling processor có chính sách **rate_limiting**. Cấu hình chính sách này dùng trường **spans_per_second**, tức ngân sách theo số span mỗi giây.

Điểm này cần được hiểu đúng: **spans_per_second** không phải là số trace mỗi giây. Một trace có thể chứa một span hoặc hàng trăm span. Vì vậy, giới hạn span mỗi giây sẽ tạo ra ngân sách theo khối lượng span, còn số trace được giữ phụ thuộc vào kích thước trung bình của mỗi trace.

Ví dụ cấu hình tail sampling với chính sách giữ trace lỗi và giới hạn tốc độ cho các trace còn lại:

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

      - name: regular-volume-budget
        type: rate_limiting
        rate_limiting:
          spans_per_second: 2000
~~~

Trong cấu hình minh họa, chính sách trạng thái lỗi cho phép giữ trace có span lỗi. Chính sách rate limiting giới hạn lượng span được lấy mẫu theo tốc độ cấu hình. Tail sampling đánh giá trace sau khi thu thập các span trong khoảng chờ quyết định. Khi kết hợp nhiều policy, cần hiểu cách chúng được đánh giá và kết hợp trong phiên bản Collector đang dùng; các policy phù hợp có thể khiến trace được giữ nếu thỏa một điều kiện được cấu hình.

Nếu yêu cầu nghiệp vụ là giới hạn chính xác số trace mỗi giây, không thể coi **spans_per_second** là một giới hạn trace. Hãy xác định rõ đơn vị ngân sách và chọn bộ lấy mẫu hoặc cơ chế quota đếm trace phù hợp. Khi dùng custom sampler hoặc một dịch vụ điều phối sampling, cần bảo đảm quyết định được truyền nhất quán qua trace context.

## 5. Tail sampling: chọn trace sau khi biết kết quả

Tail sampling trì hoãn quyết định cho đến khi Collector đã nhận được các span của trace trong một khoảng thời gian. Nhờ đó, chính sách có thể ưu tiên trace theo thuộc tính được quan sát ở cuối quá trình, chẳng hạn:

- Giữ trace có span mang trạng thái **ERROR**.
- Giữ trace có độ trễ vượt ngưỡng.
- Giữ trace có thuộc tính nghiệp vụ đáp ứng điều kiện.
- Áp dụng ngân sách tốc độ cho lượng trace thông thường.

Khác với head sampling, tail sampling có thể giữ một trace lỗi ngay cả khi trace đó không nằm trong một tỷ lệ ngẫu nhiên cố định, miễn là các span của nó tới được Collector và policy phù hợp. Điều này hữu ích khi trace lỗi hiếm nhưng có giá trị điều tra cao.

Tail sampling cần bộ nhớ để giữ span chờ quyết định. Ba tham số cần quan tâm trong cấu hình minh họa:

| Tham số | Ý nghĩa vận hành |
|---|---|
| **decision_wait** | Thời gian Collector chờ span đến trước khi quyết định sampling |
| **num_traces** | Số trace tối đa được giữ trong bộ nhớ chờ quyết định |
| **expected_new_traces_per_sec** | Ước lượng tốc độ trace mới để hỗ trợ sizing bộ nhớ và cấu trúc dữ liệu |

Nếu **decision_wait** quá ngắn, span đến muộn có thể không được tính vào quyết định hoặc đến sau khi trace đã bị xử lý. Nếu **num_traces** quá thấp so với lưu lượng và thời gian chờ, Collector có thể chịu áp lực bộ nhớ hoặc loại bỏ dữ liệu chờ. Nếu đặt quá cao mà không giới hạn bộ nhớ, Collector có thể tiêu thụ nhiều RAM.

Tail sampling trên nhiều Collector cần định tuyến các span cùng Trace ID tới cùng một instance xử lý quyết định. Nếu span của một trace bị phân tán sang các replica độc lập, mỗi replica chỉ thấy một phần trace. Dùng cơ chế load balancing theo Trace ID hoặc kiến trúc tập trung phù hợp, đồng thời giám sát hàng đợi, bộ nhớ và tỷ lệ trace bị loại.

## 6. Kết hợp xác suất và giới hạn tốc độ trong Jaeger v2

Jaeger v2 sử dụng mô hình OpenTelemetry Collector, vì vậy các processor lấy mẫu được cấu hình trong pipeline traces. Một pipeline khái quát có thể gồm receiver OTLP, processor quản lý bộ nhớ, processor sampling, batch và exporter lưu trữ:

~~~text
Ứng dụng Java
    |
    | OTLP
    v
OTLP receiver
    |
    v
memory_limiter
    |
    +--> probabilistic_sampler (nếu chọn lấy mẫu theo tỷ lệ)
    |
    +--> tail_sampling (nếu cần quyết định theo lỗi/độ trễ/rate limit)
    |
    v
batch
    |
    v
Exporter lưu trữ đã cấu hình cho Jaeger v2
    |
    v
Storage và Jaeger Query
~~~

Sơ đồ thể hiện các lựa chọn processor. Không nhất thiết bật cả **probabilistic_sampler** và **tail_sampling** trong cùng pipeline. Hãy chọn cơ chế theo mục tiêu:

- Chỉ cần giảm đều lượng trace và chi phí tại nguồn: cấu hình head sampling trong Java SDK hoặc agent.
- Muốn áp tỷ lệ tập trung ở Collector: dùng probabilistic sampler và bảo đảm các span của cùng Trace ID được xử lý nhất quán.
- Muốn giữ trace lỗi hoặc trace chậm: dùng tail sampling, cấp đủ bộ nhớ và thời gian chờ.
- Muốn giới hạn lượng dữ liệu theo thời gian: cân nhắc rate limiting policy của tail sampling và hiểu đúng đơn vị **spans_per_second**.
- Muốn giới hạn băng thông từ pod ứng dụng: ưu tiên sampling ở SDK; rate limit tại Collector không loại bỏ lượng dữ liệu đã gửi tới Collector.

Processor **memory_limiter** thường được đặt sớm để bảo vệ Collector. Sampling cần được đặt ở vị trí phù hợp với mục tiêu dữ liệu. Batch thường được dùng sau các processor quyết định để gom dữ liệu trước khi export. Kiểm tra thứ tự pipeline thực tế và cấu hình exporter/storage của Jaeger v2; một processor không có tác dụng nếu không được gắn vào traces pipeline.

Nếu có nhiều lớp sampling, hãy ghi rõ thứ tự và tỷ lệ. Ví dụ SDK giữ 50% trace, sau đó Collector giữ 10% trong số trace nhận được, tỷ lệ cuối cùng xấp xỉ 5% so với lưu lượng ban đầu nếu các quyết định độc lập theo cấu hình. Tuy nhiên, khi parent-based sampling hoặc chính sách ưu tiên lỗi tham gia, không thể đơn giản nhân các tỷ lệ để dự đoán mọi trường hợp.

## 7. Ước lượng lưu lượng và ngân sách telemetry

Có thể ước lượng lượng dữ liệu sau sampling bằng số trace đầu vào, tỷ lệ được chọn và số span trung bình mỗi trace.

Giả sử:

- Lưu lượng đầu vào: 12.000 trace/giây.
- Tỷ lệ xác suất: 3%.
- Số span trung bình mỗi trace: 14.

Số trace được giữ kỳ vọng:

\[
12.000 \times 0,03 = 360\ \text{trace/giây}
\]

Số span được giữ kỳ vọng:

\[
360 \times 14 = 5.040\ \text{span/giây}
\]

Đây là ước lượng trung bình. Trace thực tế có thể có số span khác nhau và xác suất không bảo đảm số lượng cố định ở từng giây.

Khi tính dung lượng lưu trữ, cần thêm kích thước trung bình của span, thời gian retention, metadata, index và overhead của backend. Có thể dùng công thức ước lượng thô:

\[
V \approx R_{\text{span}} \times B_{\text{span}} \times T
\]

Trong đó \(R_{\text{span}}\) là số span lưu mỗi giây, \(B_{\text{span}}\) là kích thước trung bình của một span và \(T\) là thời gian lưu tính theo giây. Công thức chỉ ước lượng payload; dung lượng thực tế của storage còn phụ thuộc định dạng, index, nén, replication và cấu trúc backend.

Khi áp dụng rate limit, cần đo phân phối số span mỗi trace. Nếu một trace rất lớn, nó có thể tiêu thụ phần lớn ngân sách spans/second. Do đó, ngoài tốc độ tổng, hãy theo dõi số trace được giữ, số span được giữ, kích thước trace, độ trễ export và mức sử dụng bộ nhớ.

## 8. Chọn chính sách theo mục tiêu quan sát

| Nhu cầu | Cơ chế phù hợp | Giới hạn cần hiểu |
|---|---|---|
| Giảm đều lưu lượng trace | Head sampling theo Trace ID ratio | Không biết trace có lỗi khi ra quyết định |
| Quản lý tỷ lệ tại tầng Collector | Probabilistic sampler | Dữ liệu đã truyền tới Collector |
| Giữ trace lỗi và trace chậm | Tail sampling với status/latency policy | Cần buffer và chờ đủ span |
| Giới hạn khối lượng span theo thời gian | Tail sampling rate limiting | Ngân sách là span/giây, không phải trace/giây |
| Giảm băng thông từ ứng dụng | SDK/agent sampling | Trace bị loại ở nguồn không thể phục hồi ở Collector |
| Duy trì quan sát khi có đột biến tải | Kết hợp ưu tiên lỗi và ngân sách cho trace thông thường | Cần sizing Collector và kiểm tra policy interaction |

Trong production, không nên chọn tỷ lệ chỉ dựa trên một thời điểm tải thấp. Hãy xem xét lưu lượng giờ cao điểm, số span trung bình, trace lớn nhất, thời hạn lưu trữ và yêu cầu điều tra sự cố. Với dịch vụ quan trọng, có thể dùng chính sách sampling riêng theo service hoặc theo môi trường, nhưng cần bảo đảm trace context và parent-based decision vẫn nhất quán.

## 9. Chẩn đoán khi số trace được giữ khác kỳ vọng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Số trace dao động quanh tỷ lệ cấu hình | Hành vi bình thường của lấy mẫu xác suất | Đo trên khoảng thời gian đủ dài, không kết luận từ một giây |
| Tỷ lệ thực tế thấp hơn nhiều | Sampling đã được áp dụng ở SDK và Collector, hoặc parent không được lấy mẫu | Kiểm tra biến sampler, SDK config và trace flags |
| Cùng một Trace ID có span bị giữ và span bị loại | Các thành phần dùng seed hoặc chính sách khác nhau, hoặc sampling theo span không nhất quán | Kiểm tra hash seed, đường định tuyến và sampler ở mọi service |
| Lưu lượng vượt ngân sách khi tăng replica | Rate limit được áp dụng riêng trên từng Collector instance | Đo ngân sách từng replica và tổng đầu ra của cụm |
| Trace lỗi không xuất hiện | Head sampling loại trace trước Collector hoặc tail policy không khớp | Kiểm tra sampler ở nguồn, status của span và policy tail sampling |
| Trace thiếu span cuối | **decision_wait** quá ngắn hoặc span đến trễ | Đối chiếu thời điểm span đến, tăng thời gian chờ có kiểm soát |
| Collector tăng RAM hoặc drop dữ liệu | **num_traces** và lưu lượng vượt khả năng bộ nhớ | Theo dõi memory limiter, queue, số trace chờ và processor metrics |
| Trace được export nhưng không tìm thấy trong UI | Exporter, storage, retention hoặc time range truy vấn sai | Kiểm tra log exporter, backend health và khoảng thời gian tìm kiếm |

Khi tỷ lệ quan sát khác kỳ vọng, lần theo từng tầng: SDK/agent, OTLP receiver, processor sampling, batch/exporter và storage. Ghi nhận số trace/span trước và sau mỗi tầng nếu metrics của Collector cho phép. Đừng dùng số trace hiển thị trong UI làm chỉ số duy nhất để suy ra tỷ lệ sampling, vì lỗi export, retention và truy vấn cũng ảnh hưởng đến kết quả.

## 10. Quy trình triển khai và xác minh

1. Đo lưu lượng trace và span đầu vào trong giờ bình thường lẫn giờ cao điểm.
2. Xác định mục tiêu là giảm băng thông tại nguồn, giảm lưu trữ ở Collector hay giữ trace theo lỗi và độ trễ.
3. Chọn head sampling, probabilistic sampler hoặc tail sampling; ghi rõ đơn vị và tỷ lệ/ngân sách.
4. Nếu dùng xác suất, kiểm tra Trace ID ratio, parent-based behavior và cấu hình nhất quán giữa các service.
5. Nếu dùng tail sampling, sizing **decision_wait**, **num_traces**, **expected_new_traces_per_sec** và định tuyến theo Trace ID.
6. Nếu dùng rate limiting, xác định ngân sách span/giây hay trace/giây; không đánh đồng hai đơn vị.
7. Cấu hình pipeline Jaeger v2, xác nhận processor thực sự nằm trong traces pipeline và exporter lưu trữ hoạt động.
8. Tạo một tập request thử nghiệm có trace bình thường, trace lỗi và trace chậm; xác minh loại nào được giữ theo policy.
9. Tăng tải dần để quan sát số trace/span được giữ, mức RAM, queue, export errors và storage throughput.
10. Điều chỉnh tỷ lệ hoặc ngân sách dựa trên số đo, sau đó ghi lại cấu hình và lý do vận hành.

## 11. Checklist lấy mẫu

- [ ] Đã xác định rõ sampling theo xác suất hay giới hạn tốc độ.
- [ ] Tỷ lệ xác suất được hiểu là kỳ vọng dài hạn, không phải hạn mức cứng từng giây.
- [ ] Các span cùng Trace ID nhận quyết định sampling nhất quán.
- [ ] Java SDK hoặc agent dùng sampler và đối số đúng với phiên bản đang triển khai.
- [ ] Không loại trace ở head sampling nếu muốn tail sampling đánh giá trace đó.
- [ ] Probabilistic sampler có cấu hình hash seed tương thích giữa các Collector liên quan.
- [ ] Tail sampling có đủ decision wait, num traces và bộ nhớ.
- [ ] Các span cùng trace được định tuyến tới cùng Collector xử lý tail sampling.
- [ ] Đơn vị spans per second được phân biệt rõ với trace mỗi giây.
- [ ] Ngân sách rate limiting được đánh giá trên toàn cụm khi có nhiều replica.
- [ ] Processor sampling được nối đúng vào traces pipeline của Jaeger v2.
- [ ] Metrics và log cho phép phân biệt sampling có chủ đích với lỗi export hoặc drop.
- [ ] Trace bình thường, trace lỗi và trace chậm đã được kiểm tra trong Jaeger UI.

Lấy mẫu xác suất giúp kiểm soát tỷ lệ trace được giữ trong dài hạn; rate limiting giúp kiểm soát tốc độ dữ liệu theo ngân sách được định nghĩa. Khi hiểu rõ đơn vị, vị trí ra quyết định và cách các policy tương tác, đội vận hành có thể giữ lại trace có giá trị trong giới hạn tài nguyên mà vẫn chẩn đoán được các vấn đề quan trọng của hệ thống phân tán.
