# Chọn biểu đồ theo ý nghĩa dữ liệu thay vì hiệu ứng thị giác

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại dữ liệu quan sát hệ thống theo ý nghĩa: biến thiên theo thời gian, giá trị hiện tại, so sánh nhóm, phân phối, trạng thái, bản ghi sự kiện và quan hệ giữa các thành phần.
- Chọn loại panel Grafana phù hợp với câu hỏi vận hành; giải thích vì sao một biểu đồ đẹp mắt vẫn có thể dẫn đến kết luận sai.
- Thiết kế cách hiển thị metrics, logs và traces có đơn vị, ngữ cảnh thời gian, độ phân giải và bộ lọc rõ ràng.
- Nhận ra những sai lệch do trục đo, màu sắc, phép tổng hợp, dữ liệu thiếu, cardinality cao hoặc ngữ cảnh truy vấn không đồng nhất.
- Phác thảo một dashboard có đường đi hợp lý từ phát hiện bất thường đến điều tra bằng Grafana Explore.

## 1. Vì sao phải chọn biểu đồ theo ý nghĩa dữ liệu?

Một dashboard có thể chứa nhiều màu sắc, đồng hồ đo và hiệu ứng nổi bật nhưng vẫn không giúp kỹ sư trả lời câu hỏi quan trọng: **Hệ thống đang gặp vấn đề gì, bắt đầu từ khi nào, ảnh hưởng tới ai và phải kiểm tra gì tiếp theo?**

Trong Grafana, **visualization** là cách mã hóa dữ liệu thành hình ảnh: vị trí, chiều dài, đường biểu diễn, màu, kích thước, mật độ hoặc trạng thái. Mỗi cách mã hóa giúp mắt người nhận ra một loại mẫu khác nhau. Ví dụ:

- Đường liên tục trên trục thời gian giúp nhận ra **xu hướng và điểm thay đổi**.
- Các thanh có cùng điểm gốc giúp **so sánh độ lớn giữa các nhóm**.
- Bản đồ nhiệt giúp thấy **mật độ và sự dịch chuyển của phân phối**.
- Bảng giúp **đọc giá trị, nhãn và bản ghi cụ thể**.
- Dòng thời gian trạng thái giúp xác định **thành phần nào chuyển từ UP sang DOWN và trong khoảng nào**.

Nếu đặt tỷ lệ lỗi HTTP trong một **gauge** hình vòng tròn, người xem có thể nhận ra giá trị đang cao, nhưng rất khó biết nó tăng từ lúc nào và có tương quan với lần triển khai gần nhất hay không. Nếu chuyển cùng dữ liệu sang **time series** và đặt một annotation ở thời điểm triển khai, câu hỏi điều tra trở nên dễ trả lời hơn. Ngược lại, nếu mục tiêu duy nhất là xem tỷ lệ lỗi 5 phút vừa qua có vượt ngưỡng hay không, một **stat panel** có ngữ cảnh và ngưỡng rõ ràng có thể hiệu quả hơn đồ thị dài.

Vì vậy, quyết định chọn biểu đồ bắt đầu từ **câu hỏi → bản chất dữ liệu → phép tính → kiểu hiển thị**, sau đó mới đến màu sắc và bố cục.

> **Nguyên tắc:** Mỗi panel nên trả lời được một câu hỏi cụ thể. Nếu người tạo dashboard không thể diễn đạt câu hỏi đó trong một câu, hãy xem lại mục đích của panel trước khi thêm hiệu ứng thị giác.

## 2. Đọc đúng bản chất dữ liệu trước khi tạo panel

### 2.1. Phân biệt dạng dữ liệu

| Dạng dữ liệu | Ví dụ trong hệ thống quan sát | Câu hỏi điển hình | Hình thức phù hợp |
| --- | --- | --- | --- |
| **Chuỗi thời gian** | Requests/second, CPU usage, p95 latency | Chỉ số biến đổi như thế nào, từ lúc nào? | Time series |
| **Một giá trị tóm tắt** | Error rate trong 5 phút, SLI hiện tại | Giá trị đại diện trong cửa sổ đang xem là bao nhiêu? | Stat; đôi khi Gauge |
| **So sánh nhóm** | Lỗi theo endpoint, hàng đợi theo consumer group | Nhóm nào lớn nhất, chênh lệch bao nhiêu? | Bar chart, Bar gauge, Table |
| **Phân phối** | Phân phối thời gian phản hồi, kích thước request | Phần lớn mẫu tập trung ở đâu, phần đuôi có kéo dài không? | Histogram; Heatmap nếu cần thêm chiều thời gian |
| **Trạng thái rời rạc** | Pod ready/unready, kiểm tra kết nối UP/DOWN | Trạng thái nào xuất hiện vào khoảng nào? | State timeline, Status history |
| **Bản ghi có nhiều thuộc tính** | Log có timestamp, service, level, trace ID | Sự kiện cụ thể nào đã xảy ra? | Logs view, Table, Explore |
| **Quan hệ và chuỗi thao tác** | Trace gồm các span gọi qua API, database, queue | Yêu cầu chậm ở bước nào, quan hệ cha–con ra sao? | Trace view trong Explore; công cụ trực quan hóa quan hệ khi phù hợp |

Không phải mọi metric đều dùng một loại biểu đồ. Cùng một counter về số yêu cầu có thể tạo ra đường throughput theo thời gian, bảng xếp hạng endpoint hoặc stat hiển thị giá trị tổng hợp. **Phép biến đổi dữ liệu và câu hỏi mới quyết định biểu đồ.**

### 2.2. Phân biệt loại metric và phép tính

Các nguồn như Prometheus thường lưu số đo theo thời gian, nhưng ý nghĩa số đo rất khác nhau:

**Counter** tăng dần trong điều kiện bình thường và có thể bắt đầu lại khi tiến trình khởi động lại. Ví dụ: tổng số HTTP requests từ khi ứng dụng khởi động. Vẽ giá trị counter thô thành đường đi lên thường ít có ý nghĩa khi hỏi về lưu lượng hiện tại. Hãy tính **rate** hoặc **increase** trên một cửa sổ thời gian phù hợp.

**Gauge** tăng hoặc giảm tự do. Ví dụ: số kết nối đang mở, độ dài hàng đợi, lượng bộ nhớ đang sử dụng. Giá trị gauge có thể biểu diễn trực tiếp thành time series; không tùy tiện áp dụng **rate** như với counter nếu câu hỏi cần chính giá trị tại mỗi thời điểm.

**Histogram** lưu thông tin phân phối theo các bucket hoặc dạng histogram được nguồn dữ liệu hỗ trợ. Chúng hữu ích để tính tỷ lệ yêu cầu dưới một ngưỡng, ước lượng percentile hoặc dựng heatmap về độ trễ. Giá trị trung bình không thay thế đầy đủ phân phối.

**Summary/quantile** và các percentile đã tính sẵn đòi hỏi cẩn trọng khi tổng hợp. Đặc biệt, không tính p95 toàn hệ thống bằng cách lấy trung bình p95 của từng instance. Với histogram, hãy gộp bucket đúng cách trước khi tính percentile.

### 2.3. Kiểm tra ngữ cảnh dữ liệu

Trước khi chọn panel, cần biết:

1. **Đơn vị:** giây hay mili giây, byte hay MiB, tỷ lệ từ 0–1 hay phần trăm 0–100?
2. **Độ hạt:** mỗi điểm là một mẫu scrape, kết quả rate 5 phút, hay giá trị tổng hợp trên toàn cửa sổ?
3. **Phạm vi:** production hay staging, một instance hay toàn service, tất cả request hay chỉ một endpoint?
4. **Tính liên tục:** dữ liệu có thể có khoảng trống, reset counter, bị trễ thu thập hoặc chịu sampling hay không?
5. **Độ lớn và cardinality:** đang có 5 nhóm hay hàng chục nghìn chuỗi nhãn?

Một biểu đồ được dựng chính xác về mặt kỹ thuật vẫn dễ gây hiểu sai nếu thiếu những thông tin này.

## 3. Quy trình chọn biểu đồ theo câu hỏi

~~~mermaid
flowchart TD
    Q["Câu hỏi vận hành cần trả lời?"] --> T{"Cần thấy thay đổi theo thời gian?"}
    T -->|Có| S{"Giá trị liên tục hay trạng thái rời rạc?"}
    S -->|Liên tục| TS["Time series"]
    S -->|Trạng thái rời rạc| ST["State timeline / Status history"]
    T -->|Không| C{"Đang muốn so sánh nhóm?"}
    C -->|Có| B["Bar chart / Table"]
    C -->|Không| D{"Muốn xem phân phối?"}
    D -->|Có| H["Histogram"]
    D -->|Không| R{"Cần xem bản ghi/trace hay số tóm tắt?"}
    R -->|Bản ghi/trace| E["Logs / Table / Trace view"]
    R -->|Số tóm tắt| V["Stat; Gauge khi có thang đo hữu ích"]
    TS --> X["Kiểm tra đơn vị, phép tính, nhãn, thời gian"]
    ST --> X
    B --> X
    H --> X
    E --> X
    V --> X
~~~

Sơ đồ là điểm xuất phát để tư duy, không phải quy tắc cứng. Nếu muốn xem **phân phối thay đổi theo thời gian**, hãy cân nhắc **heatmap** thay vì histogram một thời điểm. Nếu cần cả diễn biến lẫn giá trị hiện tại, có thể đặt stat cạnh time series hoặc bật đường xu hướng nhỏ nếu panel hỗ trợ.

### 3.1. Time series: dùng cho diễn biến, xu hướng và tương quan thời điểm

**Nên dùng khi:** quan tâm chỉ số tăng, giảm, dao động, đột biến, phục hồi hoặc thay đổi sau một sự kiện.

Ví dụ: requests/second, tỷ lệ lỗi HTTP 5xx, độ trễ p95, memory working set, queue depth.

**Cách thiết kế:** trục hoành là thời gian; trục tung có đơn vị rõ; chú giải chỉ ra service/endpoint; time picker của dashboard xác định khoảng quan sát. Chọn độ phân giải phù hợp với chu kỳ thu thập và cửa sổ tính tốc độ. Có thể thêm annotations đánh dấu thời điểm deploy hoặc thay đổi cấu hình.

**Tránh:** nhồi hàng trăm đường theo user ID; đặt hai đơn vị khác nhau lên một trục; vẽ giá trị counter tăng liên tục nhưng gọi đó là throughput; nối dài đường qua các khoảng mất dữ liệu khiến người xem tưởng telemetry liên tục.

### 3.2. Stat và Gauge: dùng cho giá trị tóm tắt có định nghĩa rõ

**Stat** phù hợp để cho biết *tỷ lệ lỗi trong 5 phút vừa qua là 2,4%* hoặc *số pod ready hiện tại là 11*. Tên panel cần ghi **cửa sổ thời gian hoặc phép tổng hợp**. Một stat lấy giá trị cuối và stat tính trung bình toàn khoảng có thể cho kết quả rất khác nhau; phải chọn calculation phù hợp.

**Gauge** chỉ hữu ích khi thang đo và giới hạn có ý nghĩa, ví dụ tỷ lệ sử dụng dung lượng với mốc 0–100%. Nếu chỉ số không có giới hạn rõ (requests/second, số đơn đặt hàng, queue depth không có ngưỡng đã xác định), một vòng tròn 0–100 tùy đặt có thể đánh lừa người xem.

Màu xanh/vàng/đỏ nên gắn với ngưỡng vận hành đã được xác định, không chọn vì bảng màu trông đẹp. **Màu đỏ của panel không thay thế một alert rule**, vì dashboard cần được mở để nhìn thấy, còn cảnh báo chủ động cần cơ chế đánh giá và thông báo riêng.

### 3.3. Bar chart và Bar gauge: dùng để so sánh độ lớn giữa nhóm

**Nên dùng khi:** hỏi endpoint nào có nhiều lỗi nhất, nhóm consumer nào backlog cao nhất, cluster nào chứa nhiều pod chưa sẵn sàng.

Thanh dài ngắn theo cùng một thước đo giúp so sánh nhanh. Sắp xếp theo giá trị, ưu tiên **top N** với nhãn ổn định, giải thích tiêu chí xếp hạng. Với bar chart thể hiện độ lớn tuyệt đối, trục giá trị thông thường nên bắt đầu từ **0**, vì cắt trục sẽ làm phóng đại chênh lệch chiều dài thanh.

Phân biệt câu hỏi **số lỗi nhiều nhất** và **tỷ lệ lỗi cao nhất**. Endpoint có 100 lỗi trên 100.000 yêu cầu khác về mức độ ảnh hưởng so với endpoint có 40 lỗi trên 50 yêu cầu. Với các nhóm có lưu lượng khác nhau, hãy cân nhắc hiển thị cả số lượng lẫn tỷ lệ, và không xếp hạng chỉ bằng tỷ lệ khi mẫu quá ít.

### 3.4. Histogram và Heatmap: dùng để hiểu phân phối

**Histogram** gom các quan sát vào những khoảng giá trị để trả lời *bao nhiêu request mất 0–100 ms, 100–500 ms, trên 1 giây?* Nhìn vào phân phối giúp phát hiện một nhóm nhỏ yêu cầu rất chậm dù trung bình có vẻ ổn định. Cần ghi rõ bucket và đơn vị.

**Heatmap** kết hợp chiều thời gian và các dải giá trị; cường độ màu cho biết số lượng hoặc mật độ quan sát trong từng vùng. Nó rất hữu ích khi hỏi *phần đuôi độ trễ có xuất hiện từ sau 14:00 không?* Heatmap thường hiệu quả khi đã có dữ liệu histogram. Với bucket tích lũy kiểu Prometheus classic histogram, phải dùng cách xử lý/định dạng heatmap thích hợp; không coi giá trị các bucket tích lũy là số lượng độc lập trong từng khoảng.

Đừng thay một phân phối bằng biểu đồ tròn vì muốn có thêm màu. Các hình quạt khó so sánh phần nhỏ, còn biến thiên theo thời gian gần như biến mất.

### 3.5. State timeline và Status history: dùng cho trạng thái rời rạc

Nếu dữ liệu thể hiện **UP/DOWN**, **ready/unready**, **active/standby** hoặc một trạng thái hữu hạn theo thời gian, cần ưu tiên một dải trạng thái theo hàng thay vì đường liên tục dễ tạo ấn tượng giá trị có thể biến thiên giữa 0 và 1.

**State timeline** thể hiện khoảng thời gian kéo dài của mỗi trạng thái; **Status history** phù hợp khi muốn xem các trạng thái ở những thời điểm hay ô quan sát. Chú giải cần giải thích màu và cách biểu diễn **unknown/no data**. Không đồng nhất trạng thái *không có dữ liệu* với *UP*.

### 3.6. Table, logs và trace view: dùng khi cần chi tiết hoặc cấu trúc

**Table** thích hợp với dữ liệu nhiều trường, ví dụ danh sách endpoint kèm request rate, error rate và p95, hoặc danh sách các instance có trạng thái và phiên bản. Bảng có thể sắp xếp, lọc và liên kết tới một dashboard hoặc Explore khác nếu cấu hình được.

Logs thường chứa các bản ghi timestamp, severity, message, service, request ID. Với Loki, hãy dùng logs visualization hoặc **Explore** để tìm thông điệp, lọc label và xem ngữ cảnh trước/sau sự kiện. Cố ép mọi log thành số lượng theo thời gian sẽ che mất chi tiết lỗi.

Traces thể hiện các **span**, thời lượng, quan hệ cha–con và đường đi của yêu cầu. Với Tempo, khả năng xem trace chi tiết trong Explore thường giải thích được điểm chậm tốt hơn việc vẽ một biểu đồ thanh chỉ liệt kê thời gian của vài span. Các panel quan hệ hoặc service graph chỉ hữu ích khi dữ liệu và cấu hình hỗ trợ; không thể tự suy ra toàn bộ topology từ một bảng metrics.

## 4. Ví dụ trong Grafana: cùng dữ liệu, nhiều cách hiểu

Giả sử một ứng dụng **checkout** xuất metrics sang Prometheus, logs sang Loki và traces sang Tempo. Tên metric và label dưới đây chỉ mang tính minh họa; triển khai thực tế phải kiểm tra instrumentation, tên trường và đơn vị đang được thu thập.

### 4.1. Số yêu cầu: từ counter đến throughput

Ứng dụng cung cấp counter \`http_requests_total\` có nhãn \`service\`, \`route\`, \`status\`. Để biết throughput toàn dịch vụ theo thời gian, dùng PromQL:

~~~promql
sum(
  rate(http_requests_total{service="checkout"}[$__rate_interval])
)
~~~

**Biểu đồ đề xuất:** Time series, đơn vị requests/second.

\`$__rate_interval\` là biến thời gian của Grafana dành cho các truy vấn \`rate\`/ \`increase\` với nguồn Prometheus, thường giúp chọn cửa sổ hợp lý theo độ phân giải và khoảng scrape đã cấu hình. Đọc chú giải và cấu hình truy vấn để biết cửa sổ thực tế. Với một counter, phép \`rate\` còn xử lý việc counter bắt đầu lại theo ngữ nghĩa Prometheus.

**Ví dụ lựa chọn không phù hợp:** Vẽ \`http_requests_total\` thô rồi xem độ dốc bằng mắt để so lưu lượng. Cách này dễ gây nhầm khi ứng dụng restart hoặc khi cần so sánh rõ ràng theo đơn vị requests/second.

### 4.2. Tỷ lệ lỗi: chỉ số tóm tắt hay biến động?

Một truy vấn tỷ lệ lỗi HTTP 5xx theo phần trăm:

~~~promql
100 *
sum(
  rate(http_requests_total{service="checkout",status=~"5.."}[$__rate_interval])
)
/
sum(
  rate(http_requests_total{service="checkout"}[$__rate_interval])
)
~~~

**Biểu đồ đề xuất:** Time series để nhận ra thời điểm tỷ lệ lỗi tăng; đặt thêm Stat để tóm tắt **một cửa sổ thời gian được định nghĩa rõ** nếu người trực cần nhìn nhanh.

Nếu dùng Stat, phải chọn phép giảm chuỗi (reduce calculation) phù hợp: *Last* là điểm dữ liệu cuối, *Mean* là trung bình các điểm trong cửa sổ đang xem, hai cách này **không tương đương** với tỷ lệ tính từ tổng số lỗi chia tổng số request trong cả cửa sổ. Khi muốn một con số đại diện chính xác cho 5 phút, có thể dùng truy vấn cố định cửa sổ \`[5m]\` và xác định rõ thời điểm đánh giá. Nếu mẫu số là 0, kết quả tỷ lệ không có ý nghĩa; cần biểu diễn *No data* hoặc tình huống tương ứng thay vì mặc định hiển thị 0%.

**Ví dụ lựa chọn không phù hợp:** Gauge ấn tượng có vùng đỏ lớn nhưng không ghi 5 phút hay 1 giờ, không cho biết lúc nào tăng lỗi, và đặt ngưỡng chỉ vì cảm quan.

### 4.3. Độ trễ: đường p95 hay phân phối?

Nếu ứng dụng xuất **classic histogram** \`http_request_duration_seconds_bucket\`, truy vấn p95 trên tất cả instance của dịch vụ có thể là:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[$__rate_interval])
  )
)
~~~

**Biểu đồ đề xuất:** Time series, đơn vị seconds hoặc milliseconds được đổi đúng trong panel. Percentile p95 cho biết ngưỡng mà khoảng 95% quan sát nằm dưới đó, với độ chính xác phụ thuộc các bucket và dữ liệu đo.

Nếu muốn nhìn thấy **phân phối độ trễ biến đổi theo thời gian**, dùng heatmap phù hợp với các bucket của histogram, thay vì chỉ xem đường p95. Nếu chỉ cần phân phối của một khoảng chọn, histogram thích hợp hơn.

Không nên cộng các percentile hoặc lấy trung bình p95 từ nhiều instance. Với native histogram hoặc các loại metric khác, cách viết truy vấn sẽ khác so với ví dụ classic histogram.

### 4.4. Endpoint nào gây lỗi?

Để xếp hạng endpoint theo **tốc độ lỗi tuyệt đối**:

~~~promql
topk(
  5,
  sum by (route) (
    rate(
      http_requests_total{
        service="checkout",
        status=~"5.."
      }[$__rate_interval]
    )
  )
)
~~~

**Biểu đồ đề xuất:** Bar chart hoặc Table. Dùng nhãn route đã chuẩn hóa, ví dụ \`/orders/{id}\`, thay cho từng URL chứa ID để tránh cardinality lớn. Ghi rõ đây là **lỗi/giây**, không phải tỷ lệ lỗi. Khi cần đánh giá mức độ nghiêm trọng theo endpoint, bổ sung tổng throughput và tỷ lệ lỗi tương ứng.

Nếu muốn xem 5 endpoint lỗi nhiều nhất **tại thời điểm hiện tại**, có thể dùng instant query hoặc bảng giá trị được tính trên cửa sổ vừa qua. Nếu muốn xem **thứ hạng thay đổi theo thời gian**, time series hoặc nhiều khung thời gian so sánh sẽ phù hợp hơn. Một bảng top 5 ở thời điểm hiện tại không kể lại lịch sử sự cố.

### 4.5. Từ biểu đồ lỗi sang log và trace

Khi tỷ lệ lỗi tăng, mở **Explore** với nguồn Loki và cùng phạm vi service/thời gian để tìm log:

~~~logql
{service_name="checkout"} |= "timeout"
~~~

Nếu log có một trường \`trace_id\`, có thể cấu hình data link/derived field hoặc cơ chế liên kết được hỗ trợ để mở trace tương ứng trong Tempo. Trong Explore với Tempo, một truy vấn TraceQL minh họa là:

~~~traceql
{ resource.service.name = "checkout" }
~~~

**Hình thức đề xuất:** Log lines hoặc table cho sự kiện; trace view cho các span và quan hệ giữa chúng. Không nhất thiết phải biến mọi dữ liệu chi tiết thành panel trong dashboard. Dashboard nên cho người trực một đường chuyển ngữ cảnh đủ nhanh từ **metric bất thường → log liên quan → trace liên quan**. Liên kết thực tế phụ thuộc vào nhãn, trace context, sampling, cấu hình nguồn dữ liệu và quyền truy cập; không có trace ID thì không thể bảo đảm liên kết trực tiếp.

## 5. Thiết kế panel để người xem không hiểu sai

### 5.1. Đặt tên panel theo ý nghĩa của con số

So sánh:

| Tên mơ hồ | Tên rõ nghĩa hơn | Vì sao? |
| --- | --- | --- |
| Request | Checkout – Requests/second | Nêu dịch vụ và đơn vị |
| Error | Checkout – HTTP 5xx rate (%) | Nêu loại lỗi và phép đo |
| Latency | Checkout – p95 latency (ms) | Phân biệt p95 với trung bình |
| CPU | Node CPU utilization (%) | Nêu đối tượng và thang đo |
| Bad endpoints | Top 5 routes by 5xx/s | Nêu quy tắc xếp hạng |

Tên, mô tả, chú giải và đơn vị nên cho biết **đang tính cái gì**, **cho đối tượng nào** và **trong khoảng nào**. Nếu công thức hoặc biến lọc có điều kiện đặc biệt, hãy ghi trong panel description.

### 5.2. Trục, đơn vị và phép tổng hợp

- **Bar chart:** bắt đầu trục độ lớn từ 0 khi so sánh chiều dài thanh; sắp xếp thứ tự nhất quán. Tránh làm nổi bật chênh lệch nhỏ bằng cách cắt trục.
- **Time series:** trục thời gian phải thể hiện đúng thời điểm. Có thể giới hạn trục tung khi phục vụ câu hỏi cụ thể, nhưng không dùng giới hạn để che biến động; thang log chỉ thích hợp khi có lý do và phải thể hiện rõ.
- **Phần trăm:** phân biệt số thập phân 0–1 và phần trăm 0–100 khi thiết lập unit; tránh nhân 100 hai lần. Không đặt thresholds trước khi thống nhất định nghĩa chỉ số.
- **Cộng/gộp:** chỉ stack các đại lượng có thể cộng với nhau, như request rate theo status; không stack p95 của các dịch vụ rồi gọi đó là p95 hệ thống.
- **So sánh:** đừng để cùng một biểu đồ dùng các series có đơn vị không tương thích chỉ vì muốn thấy chúng cùng lúc. Tách panel hoặc chú giải rõ trục khi có lý do chính đáng.

### 5.3. Màu sắc phải mang ý nghĩa nhất quán

Màu chỉ nên hỗ trợ một mối quan hệ thực sự:

- Màu theo **mức độ**: ví dụ lỗi cao hơn ngưỡng vận hành có màu cảnh báo.
- Màu theo **danh mục**: dùng bảng màu ổn định để phân biệt các service, status hoặc cluster.
- Màu theo **trạng thái**: UP, DOWN, UNKNOWN phải có chú giải và không dùng cùng một màu cho các ý nghĩa trái ngược.

Không chọn nhiều màu bão hòa để trang trí mọi panel. Người xem có thể bị cuốn vào chỗ sáng nhất dù đó không phải tín hiệu quan trọng nhất. Đừng dùng màu là kênh truyền đạt duy nhất; thêm nhãn, giá trị hoặc hình thức biểu diễn đủ dễ phân biệt khi người xem gặp khó khăn về nhận biết màu.

### 5.4. Khoảng thời gian và độ phân giải phải khớp câu hỏi

Trong Grafana, time picker và dashboard variables ảnh hưởng trực tiếp tới kết quả truy vấn. Có vài khác biệt cần nhớ:

- **1 phút gần nhất** phù hợp với tín hiệu cập nhật rất nhanh nhưng có thể nhiễu hoặc thiếu mẫu; **1 giờ hay 24 giờ** phù hợp hơn với xu hướng và hồi cứu.
- Cửa sổ \`rate\`, scrape interval và số điểm được trả về phải hợp lý. Chọn cửa sổ quá ngắn so với tần suất scrape dễ tạo chuỗi rỗng hoặc nhiễu.
- Phép reduce của Stat thay đổi theo khoảng thời gian và calculation. **Giá trị hiện tại**, **trung bình toàn khoảng** và **tỷ lệ tổng hợp của khoảng** là ba khái niệm khác nhau.
- Khi so với thời điểm deploy, cần thống nhất múi giờ hiển thị và ghi mốc thời gian chính xác; không ngầm coi thời gian trên mọi hệ thống đều cùng múi giờ.

### 5.5. Xử lý thiếu dữ liệu và ngoại lệ

**No data không đồng nghĩa với 0.** Một panel rỗng có thể do exporter dừng, Prometheus scrape lỗi, label thay đổi, Loki ingest chậm, Tempo sampling hoặc time range không còn dữ liệu. Cần phân biệt ít nhất ba trường hợp: giá trị thật sự bằng 0, không có mẫu và trạng thái hệ thống chưa biết.

Đối với điểm bất thường, đừng tự ý nối đường qua khoảng trống để làm mượt hình ảnh. Với các đột biến hiếm hoặc phân phối lệch, giá trị trung bình có thể che dấu phần đuôi. Nếu biểu đồ lọc bớt outlier hoặc dùng downsampling, ghi rõ giới hạn diễn giải.

### 5.6. Variables, transformations và liên kết tín hiệu

Một dashboard dùng chung có thể có biến \`environment\`, \`cluster\`, \`service\`, \`namespace\`. Các panel liên quan cần áp dụng bộ lọc nhất quán; chỉ một panel quên lọc \`environment\` cũng đủ tạo mâu thuẫn khi điều tra.

Grafana **transformations** có thể chuyển bảng thành dạng dễ đọc, nối kết quả hoặc tạo cột tính toán sau truy vấn. Phải xác nhận phép gộp có nghĩa: join hai bảng khác độ hạt hoặc tính tỷ lệ sau khi giảm dữ liệu không đúng cách có thể tạo số liệu đánh lừa. Nếu bài toán có thể giải thích rõ bằng truy vấn tại nguồn, hãy dùng truy vấn có định nghĩa minh bạch và chỉ dùng transformation cho phần trình bày hoặc biến đổi cần thiết.

**Data links** và các liên kết giữa panel, dashboard, Explore, logs, traces giúp người điều tra đi từ tổng quan xuống chi tiết. Khi chuyển, nên giữ ngữ cảnh thời gian và nhãn quan trọng (service, environment, route). Không để đường link dẫn sang toàn bộ môi trường khác mà không thông báo. Các quyền datasource, folder và dashboard phải cho phép người xem truy cập đích đến.

## 6. Bố cục dashboard mẫu: điều tra checkout chậm và lỗi

Giả sử lúc 14:15 người trực nhận cảnh báo: p95 checkout tăng từ 250 ms lên 1,8 s, tỷ lệ HTTP 5xx cũng tăng. Dashboard hữu ích nên khiến người trực nhìn thấy vấn đề, thu hẹp phạm vi rồi kiểm chứng, thay vì trưng bày thật nhiều dạng biểu đồ.

| Vị trí | Panel | Loại hiển thị | Câu hỏi mà panel trả lời |
| --- | --- | --- | --- |
| Hàng 1 | Checkout throughput (req/s) | Time series | Lưu lượng thay đổi cùng lúc không? |
| Hàng 1 | Checkout HTTP 5xx (%) | Time series + Stat tóm tắt | Lỗi bắt đầu tăng khi nào; mức lỗi hiện tại ra sao? |
| Hàng 1 | Checkout p95 latency (ms) | Time series | Độ trễ tăng trước, sau hay đồng thời với lỗi? |
| Hàng 2 | Top routes by 5xx/s | Bar chart hoặc Table | Endpoint nào tạo nhiều lỗi nhất? |
| Hàng 2 | Request duration distribution | Heatmap | Những request chậm tập trung vào khoảng thời gian nào? |
| Hàng 2 | Queue depth / connections | Time series | Hàng đợi hoặc kết nối có bị dồn ứ không? |
| Hàng 3 | Service readiness | State timeline | Có instance nào chuyển trạng thái bất thường không? |
| Hàng 3 | Lối vào logs và traces | Data links tới Explore | Những log và span nào chứng minh/loại trừ giả thuyết? |

Hàng đầu dành cho **tác động tới người dùng**; hàng sau hỗ trợ **khoanh vùng và kiểm chứng**. Một số dịch vụ có thể thay queue depth bằng database connection wait, consumer lag hoặc độ trễ dịch vụ phụ thuộc. Không có panel nào bắt buộc phải xuất hiện nếu hệ thống không phát ra dữ liệu có nghĩa cho nó.

**Đường điều tra mẫu:**

1. Người trực thấy lỗi và p95 cùng tăng từ 14:10, trong khi throughput tương đối ổn định.
2. Lọc \`environment=production\`, \`service=checkout\` và khoảng 14:00–14:30 để mọi panel nói về cùng phạm vi.
3. Bảng top routes cho thấy phần lớn lỗi đến từ \`POST /payments\`. Kiểm tra thêm tỷ lệ lỗi của route đó để tránh đánh giá chỉ dựa trên số lỗi tuyệt đối.
4. Heatmap cho thấy nhiều request rơi vào vùng 1–3 giây sau 14:10; queue depth tăng cùng lúc. Đây là **dấu hiệu gợi ý**, chưa phải kết luận.
5. Mở Explore Loki để xem log timeout của \`checkout\` trong cùng khoảng thời gian. Nếu có \`trace_id\`, theo liên kết tới Tempo và đọc các span liên quan đến payment API.
6. Đối chiếu nhiều request lỗi và thành công; chỉ kết luận do phụ thuộc chậm nếu các bằng chứng phù hợp. Sau biện pháp khắc phục, dùng các time series ở hàng đầu xác nhận lỗi và độ trễ hồi phục trong khi lưu lượng còn đại diện.

Một dashboard theo cách này có thể có ít panel hơn dashboard trang trí nhưng giúp đi từ tín hiệu ban đầu đến truy vấn kiểm chứng nhanh và nhất quán.

## 7. Những thiết kế dễ gây hiểu lầm

| Thiết kế kém phù hợp | Vì sao gây hiểu lầm | Cách sửa |
| --- | --- | --- |
| Dùng gauge cho mọi chỉ số | Che diễn biến thời gian; thang đo có thể tùy ý | Dùng Time series cho xu hướng, Stat/Gauge khi có giá trị và ngưỡng có nghĩa |
| Dùng pie chart cho hàng chục endpoints | Khó so sánh các lát nhỏ và đọc nhãn | Chọn Bar chart xếp hạng top N hoặc Table |
| Dùng bar chart cắt trục để phóng đại chênh lệch | Chiều dài thanh không phản ánh đúng tương quan | Bắt đầu từ 0 khi mã hóa độ lớn bằng thanh |
| Hiển thị raw counter và đặt tên “requests/second” | Giá trị không phải tốc độ và chịu ảnh hưởng reset | Tính \`rate\` hoặc \`increase\` phù hợp |
| Vẽ CPU %, latency ms và req/s chung một trục | Không có đơn vị chung để so sánh | Tách panel, đặt đúng đơn vị; đối chiếu thời gian khi phân tích |
| Stack các percentile hoặc series không cộng được | Tổng chiều cao không có nghĩa thống kê | Chỉ stack các thành phần cộng được; tách percentile |
| Chỉ nhìn trung bình độ trễ | Che nhóm yêu cầu rất chậm | Bổ sung p95/p99 và histogram/heatmap |
| Hiển thị 0 khi exporter mất dữ liệu | Tạo ấn tượng hệ thống khỏe mạnh | Giữ trạng thái No data/unknown và theo dõi nguồn telemetry |
| Dùng label URL chứa ID riêng từng request | Tạo rất nhiều chuỗi, khó đọc và tốn tài nguyên | Chuẩn hóa route và giữ ID cụ thể trong logs/traces |
| Màu đỏ/xanh tùy cảm quan | Ngưỡng và ý nghĩa trạng thái không ổn định | Gắn màu với tiêu chí vận hành được giải thích rõ |
| Dashboard rất đẹp nhưng không có drill-down | Không kiểm chứng được nguyên nhân | Tạo liên kết tới Explore, logs và traces có giữ ngữ cảnh |

## 8. Thực hành: chọn biểu đồ cho từng tình huống

Với mỗi tình huống dưới đây, hãy viết câu hỏi vận hành, chọn hình thức hiển thị, xác định phép tính/đơn vị và nêu một sai lầm cần tránh.

1. Dịch vụ nhận hàng triệu HTTP requests; người trực muốn biết lưu lượng có đột biến sau deploy.
2. Nhóm vận hành muốn tìm năm endpoint có tỷ lệ lỗi cao nhất nhưng không bỏ qua nhóm có rất ít request.
3. p95 latency tăng dù trung bình latency gần như không đổi; cần hiểu phần đuôi phân phối thay đổi khi nào.
4. Một số instance lần lượt chuyển từ ready sang unready trong 20 phút.
5. Một yêu cầu checkout mất 4 giây; cần tìm database query hoặc HTTP span nào chiếm phần lớn thời gian.
6. Dashboard hiển thị \`0\` cho tỷ lệ lỗi trong lúc Prometheus mất scrape của dịch vụ.

**Gợi ý đối chiếu:**

- Tình huống 1: Time series của \`rate\` hoặc \`increase\` từ counter; đối chiếu thời điểm deploy bằng annotation.
- Tình huống 2: Bar chart hoặc Table có cột **tổng request**, **số lỗi** và **tỷ lệ lỗi**; đặt tiêu chí tối thiểu về số mẫu khi xếp hạng theo tỷ lệ.
- Tình huống 3: p95 time series kết hợp heatmap/histogram; kiểm tra bucket, sample size và đơn vị.
- Tình huống 4: State timeline hoặc Status history, phân biệt trạng thái DOWN với thiếu dữ liệu.
- Tình huống 5: Trace view trong Explore/Tempo để xem span và quan hệ phụ thuộc; dùng log tương ứng để bổ sung ngữ cảnh.
- Tình huống 6: Không gán mất dữ liệu thành 0; kiểm tra scrape, độ tươi telemetry và hiển thị No data/unknown rõ ràng.

## 9. Checklist trước khi chia sẻ dashboard

- [ ] Mỗi panel trả lời được một câu hỏi vận hành cụ thể.
- [ ] Loại biểu đồ phù hợp với thời gian, nhóm, phân phối, trạng thái hoặc bản ghi cần xem.
- [ ] Metric, phép tính, đơn vị và phép tổng hợp được ghi rõ.
- [ ] Khoảng thời gian, độ phân giải, biến lọc và môi trường nhất quán.
- [ ] Nhãn, legend, trục và màu sắc dễ hiểu, không tạo tương quan giả.
- [ ] Trường hợp No data, reset counter, dữ liệu quá ít hoặc dữ liệu lấy mẫu được xử lý phù hợp.
- [ ] Người xem có đường đi từ số liệu tổng quan tới Explore, logs/traces khi cần.
- [ ] Có quyền truy cập phù hợp và cách quản lý thay đổi dashboard nhất quán, chẳng hạn versioning/provisioning khi đội ngũ yêu cầu.

## 10. Ghi nhớ

**Thiết kế dashboard Grafana là thiết kế cách ra quyết định từ dữ liệu.** Time series cho biết *khi nào*; bar chart giúp thấy *nhóm nào*; histogram và heatmap mô tả *phân phối*; state timeline thể hiện *trạng thái*; logs và traces cung cấp *bằng chứng chi tiết*. Chọn phép tính và cách biểu diễn theo ý nghĩa dữ liệu, giữ ngữ cảnh truy vấn rõ ràng và tạo đường điều tra tiếp theo. Màu sắc cùng hiệu ứng chỉ có ích khi làm những thông tin đó dễ nhìn, chính xác và dễ hành động hơn.
