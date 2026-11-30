# Tạo trace metrics trước sampling và kiểm chứng dữ liệu

## 1. Mục tiêu học tập

Đội vận hành muốn giữ một phần traces để điều tra nhưng vẫn cần biết tổng request, tỷ lệ lỗi và phân bố latency. Nếu tính các chỉ số đó sau một chính sách chỉ giữ lỗi hoặc request chậm, kết quả có thể phản ánh tập được chọn thay vì toàn bộ traffic.

Giải pháp về kiến trúc là xác định rõ điểm tạo metrics và điểm giảm traces. Trong Collector, nhánh tính metrics cần nhìn thấy tập spans phù hợp trước bước sampling mà bạn muốn loại khỏi ảnh hưởng lên metrics. Sau đó traces dùng cho điều tra có thể được chọn theo chính sách riêng.

Sau bài này, bạn có thể:

- Phân biệt APM trace metrics, metrics tùy chỉnh từ spans và số trace truy vấn được.
- Giải thích vì sao vị trí tính metrics so với sampling quyết định tập dữ liệu đại diện.
- Thiết kế nhánh stats/metrics trước nhánh sampling trong Collector.
- Nhận ra giới hạn khi SDK đã sampling hoặc dữ liệu đã mất trước khi tới điểm tính.
- Chọn nguồn tính metrics để tránh tính trùng.
- Kiểm chứng request count, errors và latency bằng workload có số liệu biết trước.

Khả năng component và cách mapping phụ thuộc SDK, Collector distribution, connector, exporter hoặc Agent đang dùng. Cần ghi phiên bản và dùng cấu hình tương thích; một pipeline nhận được traces chưa chứng minh APM trace metrics đã đúng.

## 2. Những đại lượng có chữ “trace” nhưng khác nhau

| Đại lượng | Đơn vị hoặc tập dữ liệu | Câu hỏi trả lời |
|---|---|---|
| APM trace metrics | Thống kê của các hoạt động được định nghĩa theo cơ chế APM | Request rate, errors, duration của service/resource ra sao? |
| Metrics tùy chỉnh từ spans | Phép tổng hợp theo bộ lọc và dimensions đã chọn | Một nhóm hoạt động riêng có count/duration như thế nào? |
| Số spans | Các hoạt động được tạo, nhận hoặc lưu trong một phạm vi | Pipeline đã thấy bao nhiêu span? |
| Số traces tìm thấy | Các trace còn truy cập được theo query và chính sách | Có bằng chứng thực thi nào để điều tra? |
| Metrics nghiệp vụ | Đơn hàng, thanh toán hoặc công việc theo định nghĩa ứng dụng | Kết quả nghiệp vụ thực sự là gì? |

Một request có thể tạo nhiều spans. Một trace có thể đi qua nhiều service. Số trace được giữ lại cũng có thể thấp hơn số request do sampling hoặc chính sách lưu.

Datadog dùng APM trace metrics để biểu diễn nhóm rate, errors, duration và phục vụ các trang APM cùng namespace `trace.*`. Nguồn tính cần được cấu hình phù hợp với đường OTLP. [Trace Metrics với OpenTelemetry](https://docs.datadoghq.com/opentelemetry/integrations/trace_metrics/).

Không cộng tất cả span count rồi gọi đó là request count của endpoint. Trước hết xác định thao tác entry/server hoặc tập hoạt động nào tương ứng với đơn vị request đang đo.

## 3. Tập dữ liệu ở điểm tính là điều cốt lõi

Đặt tên các tập khái niệm:

```text
R: các request/hoạt động thật sự cần đo.
S: các spans liên quan đã được tạo và gửi khỏi ứng dụng.
C: dữ liệu tới điểm tính metrics trong Collector.
K: traces được giữ sau chính sách sampling.
```

Không mặc định các tập này bằng nhau. Instrumentation có thể thiếu, SDK có thể sampling, network có thể lỗi, processors có thể lọc hoặc pipeline quá tải.

Tạo metrics trước Collector sampling giúp tránh việc bước sampling đó làm giảm tập C trước khi tổng hợp. Nó không tự bảo đảm C đã bao gồm toàn bộ R.

Do đó, câu “metrics được tính trên 100% traffic” cần điều kiện đi kèm: coverage nguồn, sampling trước đó, vận chuyển, phạm vi hoạt động và định nghĩa metrics đã được xác nhận.

Một cách diễn đạt chính xác hơn khi chưa đủ bằng chứng là “metrics được tính trước Collector sampling từ tập spans Collector nhận được”. Sau khi đối chiếu với nguồn đếm độc lập, bạn mới đánh giá được mức đại diện cho traffic thật.

## 4. Kiến trúc trước và sau sampling

```mermaid
flowchart LR
    A[Ứng dụng gửi spans] --> B[Điểm nhận và chuẩn hóa cần thiết]
    B --> C[Tạo APM stats hoặc metrics phù hợp]
    C --> M[Đường xuất metrics]
    C --> D[Đường traces tiếp tục]
    D --> S[Sampling traces]
    S --> T[Đường xuất traces được giữ]
    M --> DD[Datadog]
    T --> DD
```

Sơ đồ thể hiện thứ tự logic: metrics nhìn thấy tập trước sampling; traces dùng cho điều tra đi qua sampler sau đó. Component có thể chuyển tiếp traces sang pipeline khác hoặc có cách chia nhánh được hỗ trợ.

Một thiết kế khác có hai pipeline cùng nhận từ một nguồn trước sampler: một nhánh metrics, một nhánh traces có sampling. Dù dùng cách nào, cần kiểm tra không có sampler ẩn ở trước điểm chia và không tạo hai đường export stats trùng nhau.

Đặt connector phía dưới tail sampler rồi tăng sampling rate không sửa được lỗi kiến trúc. Metrics vẫn bị phụ thuộc tập đã chọn, chỉ là mức sai lệch có thể thay đổi.

## 5. Sai lệch khi giữ lỗi và request chậm

Giả sử workload thật có:

```text
1.000 request
900 thành công
100 lỗi
Tỷ lệ lỗi thật: 100 / 1.000 = 10%
```

Một chính sách giữ mọi request lỗi và một phần request thành công. Nếu kết quả cụ thể giữ 100 lỗi cùng 90 thành công:

```text
Tập được giữ: 190 request
Tỷ lệ lỗi trong tập đó: 100 / 190 ≈ 52,6%
```

52,6% có thể hoàn toàn đúng với tập được giữ nhưng sai nếu trình bày như tỷ lệ lỗi toàn bộ traffic. Đây là sai mẫu số, không phải lỗi phép chia.

Nếu sampler ưu tiên request chậm, phân bố latency của traces được giữ cũng bị thiên về chậm. P95 tính từ tập đó không tự là P95 của tất cả request.

Tập sampling có ích cho tìm lỗi và đường xử lý bất thường. Metrics trên tập trước sampling có mục tiêu khác: mô tả sức khỏe và lượng công việc theo định nghĩa đã chọn. Hai mục tiêu có thể cùng tồn tại khi tách đúng đường dữ liệu.

## 6. Sampling xác suất cũng cần đọc đúng

Với sampling xác suất đồng đều, số trace được giữ biến thiên quanh một kỳ vọng. Giữ 20% không có nghĩa mỗi nhóm 100 request đều có đúng 20 trace được nhận hoặc lưu.

Nhân count mẫu với nghịch đảo xác suất có thể tạo ước lượng trong các điều kiện thống kê phù hợp. Nó không tái tạo từng request đã thiếu, và không tự sửa được sampling thiên lệch, xác suất không rõ hoặc dữ liệu mất do quá tải.

Đặc biệt, không nhân mọi bucket latency hay error count bằng một hệ số tự chọn rồi coi đó là cơ chế APM được hỗ trợ. Hệ thống cần biết metadata sampling, mô hình và khả năng tương thích cụ thể.

Trong lab đầu tiên, nên giữ nguồn tới điểm tính đầy đủ và đặt sampling sau đó. Cách này giúp phân biệt lỗi ordering với các câu hỏi ngoại suy phức tạp hơn.

## 7. Head sampling ở SDK là ranh giới sớm hơn

Nếu SDK đã loại spans trước export, Collector không thể trực tiếp quan sát các spans đó. Đặt connector trước tail sampler trong Collector không đưa phần bị loại quay lại.

Ví dụ:

```text
Ứng dụng xử lý 1.000 request.
SDK chỉ gửi một tập nhỏ.
Collector tính metrics trước mọi sampler của nó.
```

Metrics vẫn bắt đầu từ dữ liệu SDK gửi, trừ khi bạn có nguồn đo độc lập hoặc cơ chế ngoại suy được hỗ trợ. “Trước sampling” phải nói rõ trước bước nào.

Một số tổ hợp DDOT SDK và thành phần nhận tương thích có thể dùng metadata xác suất trong `tracestate` để ngoại suy trace metrics. Cơ chế đó có yêu cầu phiên bản và tính nhất quán của xác suất; không được suy rộng sang mọi OpenTelemetry sampler. [Ingestion Sampling with OpenTelemetry](https://docs.datadoghq.com/opentelemetry/ingestion_sampling/).

Ngoại suy là ước lượng theo thông tin hợp lệ, khác với đo trực tiếp mọi hoạt động. Khi báo cáo, ghi nguồn dữ liệu và cơ chế thay vì gọi cả hai là cùng một kiểu “100%”.

## 8. Chọn cơ chế tạo metrics

Có nhiều đường tùy kiến trúc:

| Cơ chế | Điểm cần xác nhận |
|---|---|
| Collector tạo metrics trước sampling | Connector và cấu hình có đúng semantics APM cùng dimensions không? |
| Agent tính theo đường OTLP hỗ trợ | Dữ liệu nào tới Agent, sampler trước/sau điểm tính ra sao? |
| Metrics HTTP do SDK tạo | SDK có tạo phép đo phù hợp, có đủ coverage use case không? |
| Backend tính từ spans nhận được | Tập nhận đã bị sampling/lọc chưa và có bật đúng cơ chế không? |

Không trộn nhiều nguồn cùng đại diện một đơn vị request nếu backend sẽ tính trùng. Chỉ thêm nguồn thứ hai khi có thiết kế rõ nó dùng cho mục đích nào và có giữ tách biệt không.

Một counter ứng dụng có thể là nguồn đối chiếu độc lập rất tốt mà không cần đồng thời đưa nó vào đường tạo APM stats. Phép đối chiếu và nguồn sản xuất metric cuối là hai vai trò khác nhau.

## 9. Connector metrics chung không tự bằng APM trace metrics

Một span-to-metrics connector tổng quát có thể tạo count và histogram theo dimensions. Điều đó chưa bảo đảm kết quả tự đáp ứng mọi semantics của Datadog APM: operation/resource, service entry, peer service và định danh cần được xử lý đúng theo đường được hướng dẫn.

Tài liệu Datadog cho cấu hình Collector mới hướng tới OTLP HTTP exporter cùng cấu hình `span_metrics` được cung cấp trong bộ mẫu. Đường Datadog Exporter và Datadog Connector vẫn có tài liệu hỗ trợ riêng. [Configure the Datadog Exporter and Connector](https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/datadog_exporter/).

Với bộ mẫu được chọn, giữ các dimensions và phép biến đổi cần cho tính năng, không rút gọn chỉ còn service rồi mặc định mọi trang APM vẫn có đủ thông tin.

Với một hệ thống đang dùng Datadog Connector, có thể kiểm chứng ordering theo cơ chế đó thay vì thay toàn bộ kiến trúc trong cùng một lần sửa. Ghi rõ distribution, component version và đường gửi.

## 10. Ví dụ lab dùng Datadog Connector

Ví dụ sau minh họa một đường có các component tương ứng: connector nhận traces trước, tạo stats cho metrics pipeline và chuyển tiếp traces tới pipeline có sampler. Đây là cấu hình lab cần kiểm tra trên binary/version cụ thể.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

processors:
  probabilistic_sampler:
    sampling_percentage: 20

connectors:
  datadog/connector: {}

exporters:
  datadog:
    api:
      site: ${env:DD_SITE}
      key: ${env:DD_API_KEY}

service:
  pipelines:
    traces/input:
      receivers: [otlp]
      exporters: [datadog/connector]

    traces/sampled:
      receivers: [datadog/connector]
      processors: [probabilistic_sampler]
      exporters: [datadog]

    metrics/apm:
      receivers: [datadog/connector]
      exporters: [datadog]
```

Mẫu cấu trúc traces→connector→traces/metrics được mô tả trong [Datadog Connector của upstream Collector](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/datadogconnector/README.md). Tên instance `datadog/connector` khác exporter `datadog`, dù cùng có tiền tố Datadog.

Ví dụ dùng loopback cho ứng dụng cùng máy/network phù hợp. Nó chưa có thiết kế bảo mật receiver, sizing, memory limiter hoặc buffer cho production. Không đặt API key thật vào file; cấp qua cơ chế secret của môi trường Collector.

## 11. Đọc ví dụ theo luồng dữ liệu

Có ba pipeline với vai trò riêng:

1. `traces/input` nhận dữ liệu nguồn và đưa tới connector trước sampler.
2. `traces/sampled` nhận phần traces do connector chuyển tiếp, chọn tập export.
3. `metrics/apm` nhận stats/metrics do connector tạo và gửi theo đường tương ứng.

Chỉ khai báo connector không làm nó tự hoạt động. Nó phải được tham chiếu đúng vai trò ở các pipelines. Tương tự, metrics được tạo nhưng không có đường export thì chưa xuất hiện ở backend.

Đừng thêm cùng một connector vào một nhánh thứ hai cũng tạo stats từ cùng dữ liệu mà chưa hiểu kết quả. Đừng đưa output traces quay lại receiver/pipeline đầu theo cách tạo vòng lặp.

Nếu thêm chuẩn hóa resource hoặc processors khác, xác định chúng chạy trước hay sau điểm tính. Metadata cần cho grouping phải tới điểm tính với giá trị đúng. Một sampler hay filter đặt trước đó sẽ đổi tập mà metrics nhìn thấy.

## 12. Khi chuyển sang tail sampling

Tail sampling chọn sau khi có thêm thông tin về trace theo cửa sổ và policy. Nó vẫn cần nằm sau điểm tính metrics nếu mục tiêu là không làm các policy đó thiên lệch metrics.

Ngoài ordering, cần kiểm tra:

- Spans của cùng trace được đưa tới thành phần có thể quyết định sampling phù hợp.
- Thời gian chờ quyết định đủ cho workload cần quan sát.
- Bộ nhớ và giới hạn số trace đang chờ.
- Spans đến muộn, trace dài hoặc trace không đầy đủ được xử lý thế nào.
- Rollout, scaling và routing có làm một trace bị chia giữa nhiều nơi không.

Đặt metrics connector trước sampler không sửa các vấn đề routing của tail sampling. Nó cũng không làm việc chờ trace trở nên miễn phí về tài nguyên.

Đối với gateway, hãy vẽ toàn đường và đánh dấu sampler ở mọi tầng. Một gateway tính metrics từ dữ liệu đã bị upstream node sampling vẫn chỉ nhận tập sau sampling đó, dù thứ tự nội bộ gateway trông đúng.

## 13. Những bộ lọc còn có thể đổi mẫu số

Sampling không phải bước duy nhất làm giảm dữ liệu. Ví dụ:

```text
SDK bỏ instrumentation của một thư viện.
Filter loại một route hoặc service.
Processor bỏ spans theo thuộc tính.
Memory pressure làm dữ liệu bị từ chối/drop.
Export lỗi quá thời gian giữ.
```

Nếu chúng ở trước điểm tính, metrics không tự biết hoạt động bị thiếu. Nếu chúng ở sau điểm tính trên traces branch, metrics và traces được lưu có thể khác nhau theo thiết kế.

Một số bộ lọc là chủ đích, chẳng hạn loại health check khỏi một chỉ số nghiệp vụ. Khi đó phải ghi mẫu số mới: “request của nhóm route được chọn”, không gọi là mọi request.

Kiểm chứng count bằng một nguồn độc lập có cùng phạm vi và semantics. Không dùng số traces được giữ làm nguồn sự thật để kiểm tra chính metrics đang cố độc lập với sampling.

## 14. Request, spans, errors và retry

Giả sử 1.000 request entry tạo ba dependency spans mỗi request. Tổng có thể khoảng 4.000 spans trong mô hình đó, nhưng request count entry vẫn là 1.000.

Nếu 100 request retry một dependency thêm hai lần, span count tăng mà số request entry không tăng tương ứng. Metrics theo dependency operation có ý nghĩa riêng, khác metrics của endpoint.

Với errors, cần xác định:

```text
Đang đếm request cuối thất bại hay từng dependency call lỗi?
Fallback có được coi là kết quả thành công về nghiệp vụ không?
Span status/error attributes do instrumentation đặt thế nào?
HTTP status nào thuộc định nghĩa lỗi đang dùng?
Một lần xử lý có nhiều exception/log events không?
```

Không thay error rate bằng số exception events chia cho request một cách máy móc. Một request có thể có nhiều exception, hoặc có response lỗi mà không có stack exception.

Bộ lab cần tạo các trường hợp mà bạn biết kết quả cuối và dữ liệu span thực tế, rồi so sánh với semantics của metrics được chọn.

## 15. Bộ workload kiểm chứng có số liệu biết trước

Chuẩn bị một service lab với route chuẩn hóa và dữ liệu giả. Giữ SDK gửi đầy đủ tới điểm tính trong phép thử đầu, đồng thời giới hạn tải.

Một bộ dữ liệu minh họa:

| Nhóm | Số request | Kết quả | Duration danh nghĩa của handler |
|---|---:|---|---|
| Nhanh | 800 | Thành công | Khoảng 100 ms |
| Chậm | 100 | Thành công | Khoảng 500 ms |
| Lỗi | 100 | Lỗi theo định nghĩa lab | Khoảng 200 ms |

Kỳ vọng số học từ duration danh nghĩa:

```text
Tổng request: 1.000
Tổng lỗi: 100
Error rate: 10%
Tổng duration danh nghĩa: 150.000 ms
Duration trung bình danh nghĩa: 150 ms
```

Đây không phải bảo đảm phép đo span đúng các con số tuyệt đối. Chi phí framework, scheduling và I/O có thể làm duration thực tế khác. Dùng mốc được đo thật để đánh giá latency, và dùng số request/lỗi biết trước để kiểm tra count.

Đừng kiểm tra percentile bằng một số kỳ vọng quá chính xác nếu hệ thống dùng histogram/distribution cùng quy tắc ước lượng. Hãy xác nhận phân bố, đơn vị, bucket/aggregation và dung sai có lý do.

## 16. Chạy các pha có mục tiêu riêng

### Pha A: baseline không sampling trong Collector

Xác nhận nguồn đã tạo đúng entry spans và metrics phù hợp với workload. Nếu baseline đã lệch, sửa coverage, grouping, thời gian hoặc pipeline trước khi thêm sampler.

### Pha B: sampling sau điểm tính

Bật sampler chỉ trên traces branch. Kỳ vọng metrics của workload tương đương vẫn gần baseline theo đơn vị và dung sai đã chọn, còn lượng traces export giảm theo chính sách.

### Pha C: sampling thiên về lỗi hoặc chậm

Trong lab, dùng policy phù hợp nếu được hỗ trợ. Xác nhận metrics trước sampling tiếp tục phản ánh workload, còn tập traces giữ thể hiện thiên lệch mong muốn cho điều tra.

### Pha D: phép đối chứng ordering sai trong môi trường cô lập

Nếu cần chứng minh nguyên lý, đặt điểm tính sau sampler trong một bản cấu hình lab riêng. Quan sát count hoặc phân bố đổi theo tập được chọn. Trả cấu hình về thiết kế đúng sau phép thử, không để bản đối chứng trở thành cấu hình đang vận hành.

Đừng thay SDK sampling, Collector policy và query cùng lúc. Mỗi pha cần một khác biệt chính để kết quả có thể giải thích.

## 17. Đối chiếu cửa sổ thời gian

Metrics thường được tổng hợp và flush theo cửa sổ. Trace cũng có mốc kết thúc và độ trễ gửi. Một test kết thúc sát mép query có thể làm count nhìn thiếu dù dữ liệu chưa tới hoặc nằm ở bucket kế tiếp.

Ghi các mốc:

```text
Bắt đầu tạo workload.
Kết thúc gửi request.
Kết thúc xử lý các request còn lại.
Khoảng đủ để pipeline flush/gửi theo cấu hình.
Cửa sổ truy vấn bao phủ dữ liệu thực tế.
```

Đọc loại metric và hàm query. Rate theo giây khác count tích lũy trong cửa sổ; một biểu đồ average rate không tự bằng tổng request. Không cộng các điểm rate mà quên độ dài bucket hoặc dùng rollup không phù hợp.

Chọn cùng service/env/version, operation/resource và endpoint. Nếu baseline là một route nhưng query sau sampling gom cả health check, phép so sánh không còn cùng mẫu số.

## 18. Kiểm tra đường metrics độc lập

Metrics branch có thể lỗi ngay cả khi traces export thành công. Cần kiểm tra:

- Connector có thực sự tạo output không?
- Metrics pipeline có nhận output đó không?
- Exporter có xử lý đúng kiểu dữ liệu/thông tin stats không?
- Có lỗi gửi hoặc giới hạn tài nguyên riêng không?
- Metadata grouping có bị đổi giữa nhánh traces và metrics không?
- Query đang chọn APM stats hay một metric tùy chỉnh có tên tương tự?

Không dùng một điểm debug log làm bảo đảm tổng thể. Theo dõi telemetry nội bộ được component/version hỗ trợ và dữ liệu backend nhận được.

Nếu cùng một dữ liệu được nhân qua hai nguồn stats, count có thể tăng. Ví dụ đã tính từ connector lại đồng thời bật một cơ chế khác cho cùng request mà không có thiết kế tránh trùng. Kiểm tra nguồn tính trước khi cho rằng workload tự nhân đôi.

## 19. Cardinality và dimensions

Metrics trước sampling có thể nhìn thấy nhiều hoạt động hơn traces được lưu, nên dimensions phải được quản lý rõ. Chọn service, env, version, route/resource chuẩn hóa và các chiều thực sự cần cho chức năng.

Không dùng request ID, user ID, URL chứa ID hoặc thông báo lỗi đầy giá trị biến thiên làm dimension rộng cho mọi phép đo. Chúng có thể tạo nhiều chuỗi mà không giúp theo dõi sức khỏe tổng thể.

Tuy vậy, đừng tự xóa các dimensions bắt buộc của một cấu hình APM được hướng dẫn chỉ để giảm cardinality. Cần biết dimension nào dùng cho host, peer service, operation hoặc resource semantics và cách giảm dữ liệu phù hợp với component.

Báo cáo riêng:

```text
Lượng traces được giữ.
Lượng dữ liệu metrics/stats.
Số nhóm dimensions.
CPU/bộ nhớ/network của Collector.
Giá trị điều tra và độ chính xác đã kiểm chứng.
```

Giảm traces không tự làm mọi chi phí giảm cùng tỷ lệ. Metrics branch và xử lý trước sampling vẫn có công việc; cách tính sử dụng sản phẩm cũng cần được đối chiếu riêng.

## 20. Bảng chẩn đoán lệch số liệu

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Hits giảm khi giảm Collector sample rate | Điểm tính có ở sau sampler hoặc nguồn stats khác đang được xem không |
| Error rate rất cao sau giữ lỗi | Query có đang dùng tập traces được giữ thay vì metrics trước sampling không |
| Count thấp dù connector trước sampler | SDK sampling, filter/loss upstream, coverage và cửa sổ flush |
| Count gần gấp đôi | Nhiều nguồn stats hoặc pipeline trùng, instrumentation lặp |
| Dependency count cao hơn entry count | Retry, fan-out và khác đơn vị hoạt động |
| Latency khác nhiều | Sampling thiên lệch, route mix, units, query và aggregation |
| Traces có nhưng metrics không | Output connector, metrics pipeline, exporter và query nguồn |
| Metrics có nhưng trace ví dụ ít | Có thể là thiết kế sampling; kiểm tra định danh và chính sách lưu |
| Một version thiếu stats | Metadata, traffic, cấu hình nguồn và rollout không đồng nhất |
| Tail sampling thiếu phần trace | Routing, decision window, dữ liệu đến muộn và giới hạn tài nguyên |

Bảng giúp chọn bước kiểm tra, không khẳng định một nguyên nhân chắc chắn. Tìm bước đầu tiên mà dữ liệu thực tế lệch với mô hình rồi điều tra tại đó.

## 21. Tiêu chí hoàn tất phép kiểm chứng

Một đường tạo trace metrics trước sampling có thể được coi là đã kiểm chứng trong phạm vi lab khi:

- Nguồn request/lỗi độc lập có định nghĩa rõ và số liệu đã ghi.
- Coverage cùng metadata của entry spans phù hợp với đơn vị đo.
- Tập trước điểm tính không bị sampling/lọc ngoài kế hoạch, hoặc ngoại suy được xác định rõ.
- Metrics branch xuất đúng dữ liệu và query đúng semantics.
- Giảm traces ở bước sau không làm metrics thay đổi ngoài dung sai đã giải thích.
- Chính sách giữ lỗi/chậm làm tập traces thay đổi như mong muốn mà không được dùng nhầm làm mẫu số toàn traffic.
- Tài nguyên Collector và hành vi khi thiếu dữ liệu được hiểu trong giới hạn phép thử.

Nếu một phần chưa đạt, ghi trạng thái cụ thể. “Traces đã vào Datadog” là bằng chứng vận chuyển, không phải tiêu chí đủ cho toàn bộ mục tiêu này.

## 22. Mẫu ghi nhận kiến trúc và kết quả

```text
Service / env / version:
Runtime/SDK và instrumentation:
SDK sampling hoặc metadata ngoại suy:
Collector distribution / version:
Connector và exporter/version:

Đường dữ liệu:
Điểm nhận tập spans:
Chuẩn hóa/filter trước metrics:
Điểm tạo stats/metrics:
Điểm sampling Collector:
Đường metrics:
Đường traces:
Nguồn stats khác có hoạt động không:

Định nghĩa kiểm chứng:
Đơn vị request/operation:
Định nghĩa lỗi:
Duration/units và aggregation:
Dimensions/grouping:
Nguồn đếm độc lập:

Kết quả từng pha:
Workload và cửa sổ:
Expected count/error:
Observed metrics và query:
Trace volume được giữ:
Sai lệch, dung sai và giải thích:
CPU / memory / queue / lỗi export:
Giới hạn và việc còn cần kiểm tra:
```

Mẫu giúp người khác thấy rõ “trước sampling” là trước sampler nào và tại sao số liệu được coi là đáng tin trong phạm vi đã kiểm tra.

## 23. Câu hỏi tự kiểm tra

1. APM trace metrics khác số traces tìm được và metrics tùy chỉnh từ spans ở đâu?
2. Vì sao tính error rate sau policy giữ mọi lỗi có thể làm mẫu số sai?
3. Connector đặt trước Collector tail sampling có phục hồi spans SDK đã loại không?
4. Ngoại suy từ metadata xác suất khác đo trực tiếp toàn bộ traffic như thế nào?
5. Một span-metrics connector tổng quát có tự đáp ứng mọi semantics APM không?
6. Connector và exporter cùng có tên Datadog giữ những vai trò khác nhau nào?
7. Vì sao metrics branch cần được kiểm tra độc lập với traces branch?
8. Một request retry hai lần làm span count và entry request count khác nhau ra sao?
9. Count gần gấp đôi gợi ý cần kiểm tra những nguồn tính trùng nào?
10. Tại sao rate query và tổng count trong cửa sổ không thể dùng thay nhau tùy ý?
11. Nếu giảm sampling sau điểm tính mà hits cũng giảm, bạn sẽ kiểm tra lớp nào trước?
12. Những bằng chứng nào còn thiếu trước khi gọi metrics là đại diện cho toàn bộ traffic thật?

Hãy đặt điểm tính trên tập dữ liệu phù hợp, tách đường metrics khỏi bước chọn traces và kiểm chứng bằng workload có đơn vị rõ. Khi biết dữ liệu nào được quan sát, dữ liệu nào được ước lượng và dữ liệu nào đã bị loại trước đó, bạn có thể kiểm soát lượng traces mà vẫn đánh giá sức khỏe dịch vụ có cơ sở.
