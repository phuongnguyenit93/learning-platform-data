# Đọc phân vị độ trễ, chỉ số Impact và chọn thao tác cần điều tra

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này hướng dẫn cách đọc các phân vị độ trễ và chỉ số Impact để xác định service hoặc operation cần điều tra trước. Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý dữ liệu trong pipeline Collector, lưu trữ và cung cấp khả năng truy vấn. Khi có nhiều service và hàng nghìn operation, người vận hành cần kết hợp số request, tỷ lệ lỗi, phân phối độ trễ và trace chi tiết để xác định nơi đang ảnh hưởng tới người dùng.

Các phân vị p50, p95 và p99 mô tả những vị trí khác nhau trong phân phối thời lượng. Chúng giúp phát hiện độ trễ ở nhóm request điển hình và nhóm đuôi chậm. Impact là tín hiệu ưu tiên cần được diễn giải theo định nghĩa của giao diện hoặc nguồn metrics đang triển khai. Không nên chỉ chọn operation có p99 cao nhất: một operation hiếm có thể có p99 lớn nhưng ảnh hưởng ít request, trong khi operation có độ trễ tăng vừa phải và lưu lượng rất cao có thể ảnh hưởng nhiều người dùng hơn.

## 1. Bắt đầu từ bộ chỉ số RED

Khi giám sát một service, hãy xem ba nhóm chỉ số thường gọi là RED:

- **Rate:** tốc độ request hoặc số lần gọi trong một đơn vị thời gian.
- **Errors:** số lượng hoặc tỷ lệ request thất bại.
- **Duration:** thời lượng xử lý request, thường được biểu diễn bằng histogram và các phân vị.

Ba nhóm chỉ số bổ sung cho nhau. Rate cho biết quy mô lưu lượng; Errors cho biết mức độ thất bại; Duration cho biết thời gian xử lý. Một service có p95 tăng nhưng chỉ nhận vài request mỗi phút có thể có phạm vi ảnh hưởng khác với service có p95 tăng nhẹ nhưng nhận hàng nghìn request mỗi giây.

Trong môi trường Jaeger v2, các chỉ số service monitoring thường được tạo từ span telemetry bằng OpenTelemetry Collector, sau đó xuất sang metrics backend tương thích và được giao diện Jaeger hoặc công cụ quan sát truy vấn. Cấu hình thực tế quyết định tên metric, nhãn, bộ lọc span và cách tính. Hãy xác nhận service, operation, span kind và môi trường được dùng trong dashboard trước khi so sánh số liệu.

Một bảng theo dõi cơ bản có thể gồm:

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Request rate | Service hoặc operation nhận bao nhiêu request mỗi giây? |
| Error rate | Bao nhiêu phần trăm request thất bại? |
| p50 latency | Request điển hình mất bao lâu? |
| p95 latency | Nhóm 5% request chậm nhất bắt đầu từ mức thời lượng nào? |
| p99 latency | Đuôi chậm nhất có tăng bất thường không? |
| Impact | Service/operation này đang ảnh hưởng tới quy mô hoặc mức độ nghiêm trọng nào theo định nghĩa của dashboard? |

Không dùng một chỉ số riêng lẻ để kết luận service khỏe hay lỗi. Ví dụ, error rate thấp không đảm bảo latency tốt; p50 ổn định không loại trừ p99 tăng mạnh; request rate giảm có thể là do traffic giảm hoặc do lỗi làm request không tới được service.

## 2. Hiểu p50, p95 và p99

Phân vị là giá trị ngưỡng mà một tỷ lệ quan sát nằm bằng hoặc thấp hơn ngưỡng đó. Với latency:

- **p50** là trung vị: khoảng một nửa request có thời lượng không vượt quá giá trị này.
- **p95** là ngưỡng mà khoảng 95% request có thời lượng không vượt quá; khoảng 5% còn lại nằm ở phía chậm hơn.
- **p99** là ngưỡng mà khoảng 99% request có thời lượng không vượt quá; khoảng 1% còn lại nằm ở phía chậm hơn.

Ví dụ, một operation có:

| Phân vị | Latency |
|---|---:|
| p50 | 90 ms |
| p95 | 650 ms |
| p99 | 1.800 ms |

Diễn giải:

- Request ở vùng giữa phân phối thường hoàn tất trong khoảng 90 ms.
- 95% request có thời lượng không vượt quá khoảng 650 ms trong tập quan sát.
- Khoảng 1% request chậm nhất có thời lượng từ vùng p99 trở lên, với cách diễn giải chính xác phụ thuộc quy tắc tính quantile và xử lý giá trị bằng nhau.

p95 và p99 không phải thời lượng tối đa. Chúng cũng không có nghĩa mọi request đều mất ít nhất từng ấy thời gian. Nếu p50 thấp nhưng p95 cao, phần lớn request có thể hoạt động bình thường trong khi một nhóm nhỏ bị chậm. Nếu cả p50, p95 và p99 cùng tăng, vấn đề có thể ảnh hưởng rộng hơn toàn bộ phân phối.

Hãy xem các phân vị như mô tả phân phối, không phải ba phép đo độc lập của cùng một request. p99 cao không cho biết request nào chậm hoặc nguyên nhân ở service nào; cần truy vấn trace để xác định các request đại diện trong phần đuôi.

## 3. Đọc khoảng cách giữa các phân vị

Khoảng cách giữa p50, p95 và p99 giúp nhận diện hình dạng phân phối:

**p50 thấp, p95 và p99 cao**

Phần lớn request nhanh nhưng có đuôi dài. Có thể có một dependency thỉnh thoảng chậm, connection pool bị cạn ở một số thời điểm, retry, lock contention hoặc một nhóm request có payload lớn.

**p50, p95 và p99 cùng tăng**

Độ trễ tăng trên diện rộng. Hãy kiểm tra thay đổi tải, CPU, bộ nhớ, queue, database và các dependency dùng chung. Có thể service đang thiếu năng lực hoặc một thành phần nền đang chậm với hầu hết request.

**p50 ổn định, p95 tăng nhưng p99 không thay đổi nhiều**

Một nhóm request ở vùng giữa và đuôi phân phối có thể đã dịch chuyển. Kiểm tra thay đổi workload, operation mix và số lượng mẫu trước khi quy kết một dependency.

**p99 dao động mạnh khi lưu lượng thấp**

Khi số mẫu ít, một vài request bất thường có thể làm phân vị cao thay đổi đáng kể. Cần mở rộng cửa sổ thời gian hoặc xem số lượng request cùng phân vị để tránh kết luận từ mẫu quá nhỏ.

Ví dụ so sánh hai cửa sổ:

| Chỉ số | Trước sự cố | Trong sự cố |
|---|---:|---:|
| Request rate | 900 req/s | 1.050 req/s |
| Error rate | 0,2% | 0,3% |
| p50 | 80 ms | 85 ms |
| p95 | 300 ms | 1.100 ms |
| p99 | 700 ms | 2.400 ms |

p50 gần như ổn định trong khi p95 và p99 tăng mạnh. Dấu hiệu này gợi ý một nhóm request bị chậm, thay vì mọi request đều chậm lên cùng mức. Tiếp theo cần phân nhóm theo operation, status, vùng triển khai hoặc loại request để tìm nhóm chịu ảnh hưởng.

## 4. Phân vị được tạo từ histogram như thế nào

Các hệ thống metrics thường lưu phân phối thời lượng bằng histogram. Histogram ghi nhận số quan sát trong các bucket thời lượng; backend có thể dùng bucket counts để ước lượng quantile trong cửa sổ truy vấn.

Một histogram minh họa:

| Bucket thời lượng | Số request tích lũy |
|---|---:|
| ≤ 100 ms | 4.000 |
| ≤ 250 ms | 7.800 |
| ≤ 500 ms | 9.300 |
| ≤ 1 s | 9.850 |
| ≤ 2 s | 10.000 |

Từ phân phối này, p50, p95 và p99 có thể được ước lượng bằng nội suy trong bucket tương ứng. Vì vậy, độ chính xác phụ thuộc ranh giới bucket, số mẫu và cách backend tính quantile. Bucket quá thưa ở vùng đuôi có thể làm p99 kém chính xác; cần thiết kế bucket phù hợp với SLO và phân phối latency thực tế.

Nếu dùng Prometheus histogram, quantile thường được tính từ các bucket đã được tổng hợp bằng hàm histogram quantile. Không lấy trung bình p95 của từng pod để suy ra p95 toàn service. Quantile không có tính cộng tuyến tính: hãy cộng bucket counts theo các chiều cần tổng hợp trước, rồi tính quantile trên phân phối đã gộp.

Ví dụ truy vấn PromQL minh họa cho histogram duration có nhãn service và operation:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name, span_name) (
    rate(traces_spanmetrics_duration_milliseconds_bucket[5m])
  )
)
~~~

Tên metric và nhãn trong ví dụ chỉ mang tính minh họa. Connector, phiên bản OpenTelemetry Collector và cách exporter chuẩn hóa tên có thể tạo tên khác. Hãy xem metric thực tế trong backend trước khi dùng truy vấn. Nếu histogram là cumulative counter, dùng rate trên cửa sổ thời gian phù hợp trước khi tổng hợp bucket.

Cửa sổ 5 phút phản ánh xu hướng ngắn hạn nhưng có thể nhiễu khi traffic thấp. Cửa sổ dài hơn ổn định hơn nhưng làm chậm khả năng phát hiện sự cố vừa bắt đầu. Nên dùng cùng cửa sổ thời gian khi so sánh các operation hoặc service.

## 5. Hiểu chỉ số Impact và giới hạn diễn giải

**Impact** là nhãn có thể được dùng trong giao diện hoặc dashboard để ưu tiên service/operation cần xem xét. Tuy nhiên, không có một định nghĩa hay công thức Impact duy nhất được chuẩn hóa chung trong OpenTelemetry cho mọi hệ thống. Cách tính phụ thuộc phiên bản UI, metrics backend, truy vấn và quy ước của bản triển khai.

Vì vậy, khi thấy cột hoặc biểu đồ Impact:

1. Kiểm tra tooltip, mô tả, truy vấn metrics hoặc tài liệu của đúng phiên bản đang chạy.
2. Xác định Impact đang phản ánh số request bị ảnh hưởng, tỷ lệ lỗi, độ lệch latency, mức độ nghiêm trọng hay một điểm tổng hợp.
3. Kiểm tra đơn vị, khoảng thời gian và chiều dữ liệu dùng để tính.
4. Không so sánh Impact giữa hai dashboard nếu chúng dùng công thức hoặc cửa sổ thời gian khác nhau.

Để ưu tiên điều tra ngay cả khi chưa có công thức Impact rõ ràng, hãy tự đánh giá **quy mô ảnh hưởng** và **mức độ nghiêm trọng** từ các chỉ số nền:

- Request rate cao làm tăng số người dùng hoặc giao dịch có thể chịu ảnh hưởng.
- Error rate cao cho biết tỷ lệ request thất bại.
- p95/p99 tăng cho biết nhóm request chậm đang mở rộng hoặc đuôi latency xấu đi.
- Thời gian kéo dài cho biết ảnh hưởng tồn tại trong bao lâu.
- Vai trò nghiệp vụ của operation cho biết hậu quả đối với người dùng hoặc quy trình.

Ví dụ, nếu service nhận 2.000 request/giây và error rate là 1,5%, số request lỗi ước tính là:

\[
2.000 \times 0,015 = 30\ \text{request/giây}
\]

Trong 10 phút, nếu lưu lượng và tỷ lệ lỗi giữ ổn định, số request lỗi ước tính là:

\[
30 \times 600 = 18.000\ \text{request}
\]

Đây là ước lượng từ rate và error ratio, không phải công thức Impact chính thức. Với latency, p95 cho biết vị trí phân vị chứ không cho biết chính xác số request vượt một SLO tùy ý. Muốn ước lượng số request chậm hơn ngưỡng cụ thể, cần histogram hoặc truy vấn đếm trực tiếp theo ngưỡng đó.

Không nên gán một công thức tự đặt cho cột Impact của Jaeger. Hãy dùng định nghĩa thực tế của dashboard; nếu chưa xác minh được, ghi rõ Impact chưa rõ công thức và xếp ưu tiên bằng request rate, error rate, latency cùng thời gian ảnh hưởng.

## 6. Service monitoring trong Jaeger v2 lấy metrics từ đâu

Jaeger v2 dựa trên OpenTelemetry Collector để tiếp nhận và xử lý telemetry. Trong một kiến trúc service monitoring, span có thể được chuyển qua thành phần tạo metrics như span metrics connector, sau đó xuất các metrics request count và duration histogram tới Prometheus hoặc backend tương thích. Giao diện monitoring truy vấn backend metrics để hiển thị rate, errors và latency percentiles; Jaeger trace storage/query cung cấp trace chi tiết để điều tra request cụ thể.

Luồng khái quát:

~~~text
Ứng dụng và OpenTelemetry SDK/agent
                 |
                 | OTLP traces
                 v
          Jaeger v2 / Collector
                 |
                 +------> Trace pipeline
                 |          |
                 |          v
                 |       Storage
                 |          |
                 |          v
                 |       Jaeger Query
                 |
                 +------> Span metrics connector
                            |
                            v
                     Metrics exporter
                            |
                            v
                 Prometheus-compatible store
                            |
                            v
                  Service monitoring view
~~~

Tên connector, exporter, backend và cách nối pipeline phụ thuộc cấu hình triển khai. Hãy xác nhận span metrics thực sự được tạo, metrics backend đang scrape hoặc nhận dữ liệu, và Jaeger UI được cấu hình truy vấn đúng backend.

Một số điểm cần kiểm tra:

- **service.name:** phải ổn định để nhóm đúng các span theo service.
- **Operation/span name:** phải đủ nhất quán để so sánh cùng một thao tác qua các phiên bản.
- **Span kind:** cần xác định rõ đang đếm phía SERVER, CLIENT hay cả hai. Đếm cả hai phía mà không hiểu cách nhóm có thể làm request rate bị nhân đôi.
- **Status/error mapping:** xác định cách span lỗi được chuyển thành error metric.
- **Histogram buckets:** cần đủ độ phân giải quanh ngưỡng SLO và vùng đuôi latency.
- **Metrics backend:** kiểm tra scrape interval, retention, downsampling và truy vấn.
- **Trace pipeline:** bảo đảm dữ liệu cần thiết vẫn tới storage để mở trace chi tiết.

Nếu service metrics được tính từ trace đã sampling hoặc sau processor loại span, rate và phân vị có thể không đại diện đầy đủ cho lưu lượng thật. Lấy mẫu ngẫu nhiên có thể tạo ước lượng, nhưng sampling theo lỗi hoặc độ trễ có thể làm phân phối bị thiên lệch. Nếu cần metrics RED đại diện cho toàn bộ traffic, hãy tạo metrics từ luồng span đầy đủ trước bước loại bỏ dữ liệu, theo kiến trúc pipeline phù hợp.

## 7. Chọn service và operation cần điều tra

Bắt đầu từ service monitoring view và tìm service có một hoặc nhiều dấu hiệu:

- p95 hoặc p99 tăng so với baseline.
- Error rate vượt ngưỡng cảnh báo.
- Request rate cao và một tỷ lệ request đang bị ảnh hưởng.
- Impact cao theo định nghĩa đã xác minh của dashboard.
- Một service downstream có độ trễ hoặc lỗi tăng cùng thời điểm.

Sau đó chuyển từ service sang operation. Một service có thể có nhiều operation với đặc tính tải khác nhau. Operation đăng nhập có thể có lưu lượng cao và yêu cầu latency thấp; operation xuất báo cáo có thể ít request nhưng thời gian xử lý dài là bình thường. Không so sánh p95 của các operation có workload và SLO khác nhau mà không chuẩn hóa ngữ cảnh.

Một bảng ưu tiên minh họa:

| Service / Operation | Rate | Error rate | p95 | Impact/ảnh hưởng | Ưu tiên điều tra |
|---|---:|---:|---:|---|---|
| checkout.submit | 1.200 req/s | 1,2% | 900 ms | Nhiều giao dịch có thể bị ảnh hưởng | Cao |
| report.generate | 4 req/s | 0,1% | 8 s | Ít request, thời gian dài có thể là đặc tính nghiệp vụ | Trung bình hoặc theo SLO |
| catalog.read | 3.500 req/s | 0,2% | 240 ms | Lưu lượng lớn, latency tăng nhẹ | Theo dõi và so baseline |
| payment.authorize | 300 req/s | 3,5% | 700 ms | Tỷ lệ lỗi cao ở nghiệp vụ quan trọng | Rất cao |

Bảng là ví dụ cách cân nhắc, không phải điểm Impact được tính từ một công thức chung. Payment.authorize có error rate cao và vai trò nghiệp vụ quan trọng; checkout.submit có lưu lượng lớn và latency cao. Cả hai có thể cần điều tra song song tùy nguồn lực và quan hệ phụ thuộc.

Nếu chỉ có thể chọn một operation, hãy ưu tiên nơi có bằng chứng mạnh nhất về số request bị ảnh hưởng, mức độ lỗi/latency, thời gian kéo dài và vai trò nghiệp vụ. Đừng chọn chỉ vì một phân vị có giá trị lớn nhất.

## 8. Từ phân vị đến trace cụ thể

Metrics cho biết operation nào bất thường trong một cửa sổ thời gian; trace cho biết một lần thực thi đã diễn ra như thế nào. Sau khi chọn operation, dùng service, operation và time range tương ứng trong Jaeger Search để tìm trace đại diện.

Có thể chọn ba nhóm mẫu:

1. Trace có duration gần vùng p95 để hiểu nhóm request chậm phổ biến.
2. Trace ở vùng p99 hoặc có duration rất cao để tìm nguyên nhân ở đuôi.
3. Trace bình thường gần p50 làm baseline so sánh.

Nếu dashboard hỗ trợ liên kết từ metrics sang trace qua exemplars hoặc trace ID, dùng liên kết đó để mở đúng request. Nếu không, tìm bằng service, operation, thời gian, duration và tags có sẵn. Không giả định trace được tìm thấy là mẫu đại diện chính xác cho quantile nếu sampling đã loại nhiều request.

Khi mở trace:

- Xác định span gốc và duration end-to-end.
- Tìm span con chiếm phần lớn thời gian hoặc nằm trên đường găng.
- Kiểm tra span có status ERROR, exception event hoặc retry.
- Xem service downstream, database và messaging có tham gia hay không.
- So sánh với trace bình thường cùng operation.
- Đối chiếu Trace ID với log và metrics để xác nhận bối cảnh.

Một p99 cao có thể do một dependency chậm, nhưng cũng có thể do một nhóm request có dữ liệu lớn, một vùng triển khai riêng hoặc queue bị dồn. Chỉ trace cùng các tín hiệu bổ sung mới giúp phân biệt các trường hợp này.

## 9. Ví dụ chọn operation theo latency và Impact

Giả sử dashboard service monitoring ghi nhận hai operation trong 15 phút:

| Chỉ số | checkout.submit | report.generate |
|---|---:|---:|
| Request rate | 1.000 req/s | 2 req/s |
| Error rate | 0,8% | 0% |
| p50 | 100 ms | 2,5 s |
| p95 | 1,2 s | 12 s |
| p99 | 2,8 s | 18 s |

Nếu chỉ nhìn p99, report.generate có vẻ nghiêm trọng hơn. Nhưng đây có thể là operation báo cáo vốn xử lý dữ liệu lớn và chỉ chạy hai lần mỗi giây. Checkout.submit có p95 tăng, nhận 1.000 request/giây và có lỗi. Nó có thể ảnh hưởng tới số lượng giao dịch lớn hơn nhiều.

Ước lượng số request checkout lỗi mỗi giây:

\[
1.000 \times 0,008 = 8\ \text{request/giây}
\]

Trong 15 phút, nếu rate và error ratio ổn định, số request lỗi ước tính khoảng:

\[
8 \times 900 = 7.200\ \text{request}
\]

Đây là số ước tính từ metrics tổng hợp. Để hiểu latency, cần xác định tỷ lệ request vượt SLO của checkout bằng histogram hoặc phép đếm theo ngưỡng; p95 1,2 giây không tự cho biết chính xác bao nhiêu request vượt một ngưỡng khác.

Hãy mở một số trace checkout ở vùng p95/p99, tìm dependency chi phối và xác định liệu lỗi/latency có tập trung ở payment, inventory hay database. Với report.generate, kiểm tra SLO riêng và xem p95/p99 có tăng so với baseline trước khi xếp ưu tiên cao.

## 10. Những lỗi thường gặp khi diễn giải monitoring

| Sai lầm | Vì sao sai | Cách xử lý |
|---|---|---|
| Dùng p50 để kết luận mọi request đều nhanh | p50 chỉ mô tả trung vị | Đọc thêm p95, p99 và phân phối |
| Coi p99 là latency tối đa | Có thể vẫn có request chậm hơn p99 | Dùng max hoặc trace cụ thể khi cần tìm cực trị |
| Chọn operation có p99 lớn nhất | Có thể ít request hoặc workload vốn dài | Kết hợp rate, error rate, SLO và Impact |
| Lấy trung bình p95 của từng pod | Quantile không thể tổng hợp bằng trung bình đơn giản | Gộp histogram buckets rồi tính quantile |
| Coi Impact là metric chuẩn có cùng công thức ở mọi nơi | Impact có thể là chỉ số do UI/datasource định nghĩa | Kiểm tra công thức, đơn vị và cửa sổ thời gian |
| Tính số request chậm trực tiếp từ p95 | p95 không cho biết số request vượt mọi ngưỡng tùy ý | Dùng histogram hoặc truy vấn đếm theo ngưỡng |
| So sánh hai operation khác workload | Phân phối latency và SLO có thể khác nhau | So sánh trong cùng operation và điều kiện tương đương |
| Tin metrics sau sampling như số liệu đầy đủ | Sampling có thể làm lệch rate và phân phối | Kiểm tra vị trí tạo metrics và chính sách sampling |

Cũng cần kiểm tra số lượng mẫu. Một quantile từ vài request không đáng tin như quantile từ hàng nghìn request. Hãy hiển thị request count hoặc rate cùng phân vị. Khi traffic thấp, mở rộng time range hoặc kết hợp log và trace để xác nhận.

## 11. Quy trình giám sát và lựa chọn thao tác

1. Chọn đúng environment, cluster và time range có cảnh báo.
2. Xem request rate, error rate, p50, p95 và p99 ở cấp service.
3. So sánh các phân vị với baseline và SLO của cùng service.
4. Xem Impact và xác minh định nghĩa, đơn vị, cửa sổ thời gian của chỉ số đó.
5. Xếp hạng operation theo quy mô request bị ảnh hưởng, mức độ lỗi, độ lệch latency và vai trò nghiệp vụ.
6. Chọn operation có bằng chứng ảnh hưởng rõ nhất; tránh dùng p99 đơn lẻ làm tiêu chí.
7. Mở trace đại diện ở vùng p95/p99 và trace bình thường để so sánh.
8. Xác định span hoặc dependency nằm trên đường găng và kiểm tra lỗi/retry.
9. Đối chiếu với metrics hạ tầng, logs, service graph và thay đổi triển khai.
10. Ghi lại giả thuyết, bằng chứng và chỉ số cần theo dõi sau khi khắc phục.

## 12. Checklist đọc phân vị và Impact

- [ ] Đã chọn đúng service, operation, environment và time range.
- [ ] Request rate và số lượng mẫu được xem cùng các phân vị.
- [ ] p50, p95 và p99 được diễn giải đúng là vị trí trong phân phối.
- [ ] p95/p99 được so với baseline và SLO của cùng operation.
- [ ] Histogram có bucket đủ chi tiết cho ngưỡng latency cần quan sát.
- [ ] Quantile toàn service được tính từ histogram đã gộp, không lấy trung bình quantile của pod.
- [ ] Định nghĩa và đơn vị Impact được xác minh từ dashboard hoặc metrics backend.
- [ ] Quy mô request lỗi/ảnh hưởng được ước lượng từ rate và tỷ lệ tương ứng.
- [ ] Không suy ra số request vượt SLO tùy ý chỉ từ p95 hoặc p99.
- [ ] Metrics được tạo từ luồng telemetry phù hợp với chính sách sampling.
- [ ] Đã chọn trace đại diện ở vùng p95/p99 và một trace baseline.
- [ ] Kết luận được đối chiếu với span, dependency, logs và metrics liên quan.

Phân vị cho biết độ trễ phân bố ra sao; request rate và error rate cho biết quy mô cùng mức độ thất bại; Impact giúp ưu tiên khi đã hiểu rõ định nghĩa của nó trong hệ thống đang chạy. Kết hợp các tín hiệu này với trace cụ thể sẽ giúp chọn đúng operation cần điều tra và xác định phần của hành trình đang ảnh hưởng tới người dùng.
