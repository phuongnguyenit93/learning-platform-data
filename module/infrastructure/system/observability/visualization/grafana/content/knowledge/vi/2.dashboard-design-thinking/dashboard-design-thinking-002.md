# Phân biệt dashboard tổng quan, chẩn đoán và phân tích chuyên sâu

Trong vận hành hệ thống, ba câu hỏi thường xuất hiện theo thứ tự: **Dịch vụ có đang khỏe không?**, **Nếu không, vấn đề tập trung ở đâu?**, và **Bằng chứng nào giải thích nguyên nhân để xử lý lâu dài?** Một dashboard Grafana cố trả lời cả ba câu hỏi trên cùng một màn hình dễ trở nên dày đặc, khó đọc và khiến người trực vận hành mất thời gian tìm tín hiệu quan trọng.

Bài học thuộc chương **Tư duy dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Chúng ta sử dụng Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn dữ liệu tương thích; đồng thời tìm hiểu cách dùng panels, variables, transformations, Explore, liên kết giữa các tín hiệu, phân quyền và provisioning để phục vụ từng quyết định vận hành. Trọng tâm là **phân biệt mục đích thiết kế** của ba loại dashboard và biết khi nào chuyển từ loại này sang loại khác.

> **Ý chính:** Dashboard tổng quan giúp **phát hiện và ưu tiên**; dashboard chẩn đoán giúp **khoanh vùng và kiểm chứng giả thuyết**; dashboard phân tích chuyên sâu giúp **điều tra mối quan hệ, giải thích cơ chế và đánh giá hướng cải thiện**. Ba loại có thể dùng chung nguồn dữ liệu nhưng phải khác câu hỏi, mức chi tiết và cách tương tác.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện ba loại dashboard dựa trên **người xem, quyết định cần đưa ra, độ hạt dữ liệu, thời gian và mức tương tác**.
2. Chọn panels và tín hiệu phù hợp cho từng loại, thay vì đưa mọi biểu đồ có sẵn vào một trang.
3. Thiết kế luồng điều hướng từ **dashboard tổng quan → dashboard chẩn đoán → dashboard phân tích chuyên sâu / Explore** mà vẫn giữ ngữ cảnh dịch vụ và thời gian.
4. Đọc một tình huống sự cố và nêu được dashboard nào nên mở trước, giả thuyết cần kiểm tra và bằng chứng metrics–logs–traces tương ứng.
5. Nhận ra các sai lầm phổ biến: trung bình che khuất đỉnh, chia nhóm quá sớm, nhầm tương quan với nguyên nhân, mất dữ liệu do sampling hoặc thiếu quyền truy cập.

## 2. So sánh nhanh ba loại dashboard

| Tiêu chí | Dashboard tổng quan (Overview) | Dashboard chẩn đoán (Diagnostic) | Dashboard phân tích chuyên sâu (Deep analysis) |
|---|---|---|---|
| **Câu hỏi chính** | Có sự cố hay nguy cơ vi phạm mục tiêu không? | Vấn đề xảy ra ở thành phần, khu vực, phiên bản hoặc thao tác nào? | Vì sao hiện tượng xảy ra, có thể tái hiện, dự báo hoặc ngăn lặp lại không? |
| **Người xem thường gặp** | On-call, SRE, trưởng ca, chủ dịch vụ | Kỹ sư on-call, DevOps, người sở hữu dịch vụ | SRE, kỹ sư nền tảng, developer, nhóm hiệu năng |
| **Quyết định** | Tiếp tục theo dõi, cảnh báo, mở điều tra, chuyển trách nhiệm | Khoanh vùng, so sánh trước/sau thay đổi, lựa chọn bước xử lý | Xác định giả thuyết mạnh nhất, đánh giá tác động và giải pháp lâu dài |
| **Độ hạt** | Toàn hệ thống hoặc dịch vụ; ít chiều phân nhóm | Theo service, route, region, instance, version, dependency | Theo nhóm request, phân phối độ trễ, mẫu trace, thời gian dài, cohort |
| **Khoảng thời gian mặc định** | Gần hiện tại, thường 15 phút đến vài giờ | Bao trùm thời điểm phát sinh và thời điểm ổn định trước đó | Linh hoạt: từ một request cụ thể đến vài tuần hoặc tháng |
| **Tín hiệu ưu tiên** | SLI/SLO, lưu lượng, lỗi, độ trễ, độ bão hòa | Metrics có phân nhóm, logs liên quan, traces theo thao tác | Phân phối, so sánh lịch sử, exemplars, traces và logs có chọn lọc |
| **Biểu đồ phù hợp** | Stat, Time series, trạng thái theo dịch vụ, vài bảng tóm tắt | Time series theo nhãn, Table, Heatmap, Logs, Trace view | Heatmap, histogram, Table, Time series so sánh, Trace view, Explore |
| **Mật độ thông tin** | Thấp, nhìn nhanh là nắm được | Vừa đến cao, chia thành vùng kiểm tra giả thuyết | Cao nhưng có cấu trúc, cho phép truy vấn và đào sâu |
| **Tiêu chí thành công** | Người trực biết **có cần hành động không** | Người trực biết **nên điều tra hoặc can thiệp ở đâu** | Nhóm có **bằng chứng giải thích được hiện tượng** và kế hoạch xác minh |

Các khoảng thời gian và số lượng panel chỉ là gợi ý. Một tổ chức có thể đặt nhiều lớp trên cùng dashboard nếu bố cục và điều hướng đủ rõ, nhưng vẫn phải tách bạch các **câu hỏi quyết định**.

### Luồng sử dụng trong một lần xử lý sự cố

~~~mermaid
flowchart TD
    A["Dashboard tổng quan<br/>Có tín hiệu bất thường?"] --> B{"Cần điều tra?"}
    B -- "Không" --> C["Tiếp tục theo dõi"]
    B -- "Có" --> D["Dashboard chẩn đoán<br/>Khoanh vùng nhãn và thời điểm"]
    D --> E{"Đã đủ căn cứ xử lý?"}
    E -- "Có" --> F["Thực hiện phương án phù hợp<br/>và quan sát phục hồi"]
    E -- "Chưa" --> G["Phân tích chuyên sâu / Explore<br/>Truy vấn logs, traces, lịch sử"]
    G --> H["Kiểm chứng giả thuyết<br/>và đánh giá nguyên nhân"]
    H --> F
    F --> A
~~~

Đây là **luồng suy luận**, không phải quy trình cứng. Khi nhận cảnh báo chứa trace ID, người trực có thể mở trực tiếp trace; khi đã giảm thiểu được tác động, nhóm vẫn tiếp tục phân tích chuyên sâu để phòng ngừa tái diễn.

## 3. Dashboard tổng quan: phát hiện đúng vấn đề với ít thao tác

### 3.1. Mục đích và đối tượng

Dashboard tổng quan là **bảng điều khiển tình trạng dịch vụ**. Người trực vận hành cần nhìn vào đó trong vài giây để biết dịch vụ nào xuống cấp, người dùng bị ảnh hưởng hay không và mức độ ưu tiên điều tra. Nó không cần hiển thị đầy đủ mọi nguyên nhân có thể xảy ra.

Một dashboard tổng quan tốt trả lời lần lượt:

- **Trải nghiệm người dùng thế nào?** Tỷ lệ lỗi, tỷ lệ thành công, độ trễ p95/p99, tính sẵn sàng hoặc SLI có liên quan.
- **Tình trạng có đang xấu đi?** Xu hướng theo thời gian, tốc độ tiêu thụ error budget nếu có SLO.
- **Quy mô ảnh hưởng là bao nhiêu?** Lưu lượng request, số dịch vụ/region có vấn đề, traffic giảm bất thường.
- **Tôi mở đâu tiếp theo?** Liên kết tới màn hình chẩn đoán đúng dịch vụ và đúng khung thời gian.

Ví dụ bố cục cho dịch vụ API:

| Vị trí | Panel | Mục đích |
|---|---|---|
| Hàng 1 | 4 ô Stat: availability/SLI, error ratio, p95 latency, request rate | Cho biết sức khỏe ở một cái nhìn |
| Hàng 2 | Time series: traffic, lỗi và độ trễ theo thời gian | Thấy điểm bắt đầu và mức tăng bất thường |
| Hàng 3 | Bảng dịch vụ/region bị ảnh hưởng, dấu mốc triển khai (annotation) | Ưu tiên và mở điều tra |

**Nguyên tắc:** Nếu lỗi tăng nhưng lưu lượng gần như bằng 0, con số tỷ lệ lỗi có thể gây hiểu nhầm. Luôn đặt tỷ lệ cạnh lượng request hoặc tín hiệu kiểm tra chủ động. Một giá trị bằng 0 vì **không có dữ liệu** không được mặc nhiên coi là hệ thống khỏe.

### 3.2. Truy vấn mẫu với Prometheus

Giả sử nguồn Prometheus có các metrics minh họa:

- **http_requests_total**: counter số HTTP request, có labels **service**, **env**, **status**, **route**.
- **http_request_duration_seconds_bucket**: bucket của **classic histogram**, có label **le** cùng labels dịch vụ.

Các tên metric và label này **chỉ là ví dụ**, cần thay bằng tên thực tế của hệ thống. Trong Grafana, tạo variables **env** (chọn một môi trường) và **service** (có thể chọn nhiều), rồi dùng truy vấn:

**Thông lượng (request/giây)**

~~~promql
sum(
  rate(http_requests_total{
    env="$env",
    service=~"$service"
  }[$__rate_interval])
)
~~~

**Tỷ lệ lỗi HTTP 5xx (kết quả từ 0 đến 1)**

~~~promql
sum(
  rate(http_requests_total{
    env="$env",
    service=~"$service",
    status=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    env="$env",
    service=~"$service"
  }[$__rate_interval])
)
~~~

Trong panel, dùng unit **Percent (0.0–1.0)**, hoặc nhân truy vấn với 100 và dùng **Percent (0–100)**. Nếu mẫu số bằng 0, kết quả có thể không hữu ích; cần hiển thị trạng thái thiếu lưu lượng riêng, đồng thời đối chiếu heartbeat hoặc synthetic check khi dịch vụ phải luôn tiếp nhận traffic. Nếu chọn nhiều service, phép tổng hợp có thể che giấu một dịch vụ nhỏ bị lỗi: dùng thêm bảng tóm tắt theo service.

**Độ trễ p95 (giây) với classic histogram**

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      env="$env",
      service=~"$service"
    }[$__rate_interval])
  )
)
~~~

Chỉ tính p95 theo cách này khi metric thực sự là **classic histogram** với bucket tích lũy. Không dùng công thức trên cho native histogram hoặc summary mà không điều chỉnh. Độ trễ p95 biểu thị phân vị của phân phối ước lượng; không phải trung bình của các độ trễ p95 từ từng instance.

### 3.3. Quy tắc thiết kế

- **Ưu tiên chỉ số có ý nghĩa người dùng**, ví dụ tỷ lệ request lỗi, thay vì chỉ CPU hay memory. CPU cao có thể là bình thường khi hệ thống xử lý tốt.
- **Có đường chuẩn**: mục tiêu SLO, đường ngưỡng, xu hướng trước đó hoặc mức bình thường theo tải; không lạm dụng màu đỏ/xanh thiếu ngữ cảnh.
- **Giữ số panel vừa đủ** để vừa một màn hình vận hành thông dụng; mỗi panel phải giúp quyết định hành động.
- **Đặt đơn vị, phạm vi và thời gian rõ ràng**: ms hay s, tỷ lệ 0–1 hay 0–100, môi trường prod hay staging.
- **Đặt liên kết chẩn đoán ngay cạnh tín hiệu**. Người dùng không nên phải tìm lại service và mốc thời gian từ đầu.

**Dấu hiệu thiết kế sai:** 30 biểu đồ CPU/memory của từng pod được đặt trên màn hình tổng quan, trong khi tình trạng lỗi request và SLO chỉ nằm ở cuối trang.

## 4. Dashboard chẩn đoán: thu hẹp phạm vi, kiểm tra giả thuyết

### 4.1. Chuyển câu hỏi từ “có lỗi” sang “lỗi ở đâu”

Khi dashboard tổng quan cho thấy p95 và tỷ lệ 5xx tăng, thông tin này mới nói rằng **có triệu chứng**. Dashboard chẩn đoán cần cung cấp các chiều phân tách hữu ích:

- **Không gian**: region, cluster, namespace, node, pod.
- **Thành phần**: service, endpoint/route, database, queue, upstream.
- **Thời gian**: điểm bắt đầu, thay đổi phiên bản, deploy, scale, config.
- **Đối tượng chịu tác động**: nhóm request hoặc tính năng; hạn chế lộ danh tính hoặc dữ liệu nhạy cảm.
- **Tương quan liên tín hiệu**: từ spike metric mở log tương ứng, từ log chứa trace ID mở trace trong Tempo.

Chọn chiều phân nhóm dựa trên **giả thuyết**, không dựa trên số lượng labels có sẵn. Ví dụ: nếu lỗi tăng ngay sau deploy, nên xem **version** và **route** trước khi mở tất cả pod.

### 4.2. Bố cục gợi ý theo luồng triage

| Nhóm panel | Dữ liệu | Câu hỏi kiểm chứng |
|---|---|---|
| Triệu chứng theo thời gian | Error rate, p95/p99, throughput | Sự cố bắt đầu khi nào? Có gắn với tải không? |
| Phân bố tác động | Lỗi/độ trễ theo service, route, region, version | Vùng nào khác phần còn lại? |
| Tài nguyên và phụ thuộc | CPU throttling, saturation, pool, queue, upstream latency | Có nghẽn tài nguyên hoặc dependency không? |
| Thay đổi gần đây | Deployment annotation, phiên bản, thay đổi config | Biến cố nào đi trước triệu chứng? |
| Bằng chứng sự kiện | Logs lọc theo thời điểm, labels; traces chậm/lỗi | Request cụ thể trải qua những bước nào? |

Trong Prometheus, tìm các route có **tốc độ 5xx lớn nhất** bằng:

~~~promql
topk(
  8,
  sum by (route) (
    rate(http_requests_total{
      env="$env",
      service=~"$service",
      status=~"5.."
    }[$__rate_interval])
  )
)
~~~

Truy vấn này xếp theo **số lỗi/giây**, không theo **tỷ lệ lỗi của mỗi route**. Route ít traffic có tỷ lệ lỗi cao có thể không xuất hiện; nếu quyết định cần đánh giá tác động tương đối, xây panel tỷ lệ 5xx theo route và đối chiếu với throughput. Label **route** nên là mẫu tuyến chuẩn hóa như **/orders/:id**, tránh dùng URL chứa ID mỗi request vì làm tăng cardinality.

### 4.3. Kết nối với Loki và Tempo

Giả sử logs được gửi đến Loki với labels **service** và **env**, nội dung log là JSON có field **level**. Trong Grafana Explore hoặc panel Logs, có thể lọc:

~~~logql
{service="checkout", env="prod"}
  | json
  | level=~"(?i)(error|fatal)"
~~~

Truy vấn trên chỉ chạy đúng với **nhãn stream** và **cấu trúc log** đã giả định. Nếu ứng dụng dùng thông điệp văn bản hoặc tên field khác, phải đổi parser và filter; các thông điệp lỗi không có level tương ứng sẽ bị bỏ qua.

Với Tempo, thử tìm span chậm của service **checkout** bằng TraceQL:

~~~traceql
{ resource.service.name = "checkout" && duration > 1s }
~~~

Mở một trace để kiểm tra **thứ tự span, tổng thời gian, dependency chậm và lỗi trên từng span**. Câu lệnh này trả về dấu vết phù hợp với điều kiện tìm kiếm trong phạm vi dữ liệu Tempo có thể truy vấn; không bảo đảm mọi request đều có trace vì còn phụ thuộc sampling và retention. Thuộc tính service cần khớp dữ liệu OpenTelemetry thực tế.

Để đi từ panel metric đến trace hoặc log nhanh hơn, có thể cấu hình:

- **Dashboard link**: mở dashboard chẩn đoán cùng service, environment và time range.
- **Data link**: gắn đường dẫn lên một hàng bảng hoặc một điểm dữ liệu; chẳng hạn từ error panel đến Explore có query đã lọc.
- **Correlations / derived field** (tùy cấu hình Grafana và nguồn dữ liệu): từ log có **trace_id** nhảy tới trace trong Tempo.
- **Exemplar** nếu metric pipeline có thu thập exemplars: từ một điểm metric mở request trace đại diện.

**Lưu ý:** Thấy CPU và latency tăng cùng thời điểm **không đủ chứng minh CPU là nguyên nhân**. Có thể dependency chậm khiến số request đang chờ tăng và kéo theo CPU, hoặc một đợt traffic mới làm cả hai tăng. Đặt giả thuyết có thể bác bỏ và dùng traces, logs, lịch sử deploy để phân biệt.

### 4.4. Khi nào kết thúc chẩn đoán?

Kết quả mong muốn là phát biểu **có phạm vi và có bằng chứng**, chẳng hạn: “Trong môi trường prod, lỗi tập trung ở route checkout, chỉ trên phiên bản mới, bắt đầu sau deploy; traces cho thấy thời gian chờ database tăng.” Phát biểu này đủ để quyết định điều tra thay đổi hoặc giảm thiểu tác động. Nếu vẫn còn nhiều giả thuyết hợp lý, chuyển sang phân tích chuyên sâu.

## 5. Dashboard phân tích chuyên sâu: hiểu phân phối và cơ chế

### 5.1. Mục tiêu không chỉ là thêm nhiều panel

Dashboard phân tích chuyên sâu phục vụ một **câu hỏi điều tra cụ thể** mà overview và diagnostic chưa trả lời được. Nó có thể được tạo tạm thời cho một incident, trở thành trang đánh giá hiệu năng định kỳ, hoặc thực hiện dưới dạng tập truy vấn **Explore**. Điểm phân biệt là **cách phân tích**, không phải số lượng biểu đồ.

Ví dụ các câu hỏi phù hợp:

- Độ trễ tăng do **mọi request chậm hơn** hay chỉ **một nhóm nhỏ bị kéo đuôi p99**?
- Deployment mới ảnh hưởng mọi region hay chỉ request đi qua một dependency nhất định?
- Khi traffic tăng gấp đôi, thời gian chờ queue và pool connection thay đổi theo quy luật nào?
- Việc giảm số retry có làm cải thiện tail latency và lỗi hay chỉ chuyển gánh nặng sang nơi khác?
- Dữ liệu trước/sau can thiệp có đủ tương đồng về tải, phân bố route, thời gian và tỷ lệ sampling để kết luận?

### 5.2. Công cụ phân tích và lựa chọn panel

| Kỹ thuật | Grafana / nguồn dữ liệu | Phù hợp khi |
|---|---|---|
| So sánh p50, p95, p99 theo thời gian | Time series, Prometheus histograms | Muốn phát hiện đuôi độ trễ hoặc bất thường chỉ ở một phân vị |
| Phân phối độ trễ theo thời gian | Heatmap từ histogram buckets | Cần xem một hay nhiều cụm latency cùng tồn tại |
| Phân nhóm theo phiên bản hoặc region | Variables, Time series, Table | Kiểm tra giả thuyết “chỉ nhóm X bị ảnh hưởng” |
| Xem chuỗi xử lý một request | Tempo trace view | Xác định span và dependency chiếm phần lớn thời gian |
| Đối chiếu log của request | Loki và trace_id / request_id | Kiểm tra timeout, retry, ngoại lệ và thông điệp liên quan |
| Xem xu hướng trước/sau thay đổi | Time range, annotation, truy vấn so sánh | Đánh giá tác động của deploy hoặc chỉnh cấu hình |
| Thử truy vấn ad hoc | Explore với PromQL, LogQL, TraceQL | Cần linh hoạt đổi bộ lọc mà chưa muốn thêm panel lâu dài |

**Transformations** trong Grafana hỗ trợ đổi tên field, lọc hàng, tính toán field và ghép dữ liệu từ truy vấn để trình bày bảng dễ đọc. Tuy nhiên, biến đổi ở tầng dashboard **không tự làm cho các series khác thời điểm, khác độ hạt hoặc khác khóa trở nên tương đương**. Với aggregation lớn hoặc join quan trọng, ưu tiên xây truy vấn đúng ngay tại nguồn dữ liệu và kiểm tra ý nghĩa phép ghép.

### 5.3. Tiến trình phân tích theo bằng chứng

1. **Đặt giả thuyết có thể kiểm tra**. Ví dụ: “Route checkout chậm vì connection pool database bị bão hòa sau khi tăng concurrency”.
2. **Xác định tín hiệu dự đoán**. Nếu đúng, thời gian chờ connection, số connection đang dùng và độ trễ span gọi database có thể cùng tăng ở nhóm request bị ảnh hưởng.
3. **Giữ biến kiểm soát**. So sánh cùng route, cùng env, tải tương đương và cùng cách đo; xem trước/sau deploy hoặc giữa hai phiên bản nếu có thể.
4. **Đi qua các tầng quan sát**. Metric xác định xu hướng, trace tìm đoạn chậm, log bổ sung chi tiết sự kiện. Kiểm tra xem dữ liệu bị sampling, thiếu nhãn hoặc hết retention hay không.
5. **Phân biệt tương quan với nhân quả**. Kết luận mạnh hơn cần bằng chứng bổ sung, ví dụ tái hiện trong môi trường kiểm thử hoặc quan sát chỉ số phục hồi sau thay đổi có kiểm soát.
6. **Lưu kết quả có thể kiểm chứng**. Ghi thời gian, truy vấn, filters, phiên bản, mẫu trace và những giới hạn của dữ liệu để người khác tái hiện phân tích.

**Ví dụ:** p95 tăng nhưng p50 gần như giữ nguyên là gợi ý rằng một phần request chậm hơn nhiều; đây **chưa phải bằng chứng** database bị nghẽn. Heatmap độ trễ, traces theo route và log timeout sẽ giúp kiểm tra các khả năng cạnh tranh.

## 6. Ví dụ xuyên suốt: sự cố ở dịch vụ checkout

Giả sử một hệ thống thương mại điện tử có **gateway → checkout → inventory → payment**. Đây là **tình huống giả định** dùng để thực hành tư duy, không phải số liệu từ môi trường thật.

Vào 14:05, một phiên bản checkout mới được triển khai. Đến 14:12, dashboard tổng quan cho thấy:

| SLI / tín hiệu | Trước 14:05 | Khoảng 14:12 | Diễn giải ban đầu |
|---|---:|---:|---|
| Tỷ lệ HTTP 5xx | 0,2% | 2,1% | Người dùng gặp lỗi rõ rệt |
| p95 latency | 240 ms | 1,9 s | Trải nghiệm chậm đi đáng kể |
| Lưu lượng | 950 req/s | 980 req/s | Không có đột biến tải lớn trong mẫu này |
| Deployment | version v1 | version v2 | Có thay đổi gần thời điểm lỗi bắt đầu |

### Bước A — Tổng quan: quyết định có cần hành động

Người trực nhận thấy **tỷ lệ lỗi và p95 cùng tăng**, trong khi throughput tương đối ổn định; vì thế mở dashboard chẩn đoán của checkout tại khung 13:45–14:30. Họ không kết luận ngay rằng v2 là nguyên nhân, vì deployment xảy ra cùng thời điểm chỉ là một dấu hiệu.

### Bước B — Chẩn đoán: khoanh vùng đúng phần bị ảnh hưởng

Dashboard chẩn đoán cho thấy:

- Lỗi tập trung ở route **POST /checkout**; các route đọc thông tin giỏ hàng ít thay đổi.
- Vùng prod-eu có tỷ lệ lỗi tăng mạnh hơn prod-apac.
- Ở nhóm request có lỗi, nhiều log chứa **timeout** khi gọi inventory.
- Một số trace tìm được trong Tempo cho thấy span checkout → inventory tăng thời gian chờ.

Các dấu hiệu này chuyển giả thuyết từ “toàn bộ checkout quá tải” sang “checkout gặp vấn đề khi gọi inventory, có thể chịu ảnh hưởng theo region hoặc phiên bản”. Người trực cần kiểm tra thêm dữ liệu trước/sau, tỷ lệ lỗi theo version và trạng thái inventory.

### Bước C — Phân tích chuyên sâu: kiểm chứng nguyên nhân

Nhóm mở Explore và dashboard điều tra:

1. So sánh độ trễ span checkout → inventory theo version v1/v2, route và region.
2. Đọc log timeout theo request/trace ID, chú ý số lần retry và error context.
3. Xem connection pool, số kết nối đang chờ, lỗi từ inventory và độ trễ upstream.
4. Kiểm tra cấu hình timeout/retry hoặc thay đổi cách gọi API ở v2.
5. Thực hiện biện pháp giảm thiểu đã được phê duyệt trong quy trình vận hành, rồi đối chiếu các SLI và dữ liệu trace để đánh giá phục hồi.

Ví dụ, **nếu** mã v2 làm tăng số lần gọi inventory trên mỗi checkout và traces cho thấy tăng số span truy vấn inventory, đó là một giả thuyết có bằng chứng mạnh hơn. Để khẳng định nguyên nhân gốc, vẫn cần xác minh bằng thay đổi có kiểm soát, kết quả tái hiện hoặc kiểm tra mã và cấu hình liên quan.

### Cùng một tín hiệu, ba cách trình bày

| Tín hiệu | Tổng quan | Chẩn đoán | Phân tích chuyên sâu |
|---|---|---|---|
| HTTP 5xx | Một tỷ lệ lỗi toàn dịch vụ, xu hướng 1 giờ | Tỷ lệ và số lỗi theo route/version/region | So sánh nhóm request và phân tích điều kiện dẫn đến lỗi |
| p95 latency | Một biểu đồ xu hướng toàn dịch vụ | Độ trễ theo endpoint/dependency | p50/p95/p99, heatmap và traces theo cohort |
| Logs | Liên kết “Xem lỗi gần đây” | Logs theo service, khoảng thời gian và nhãn | Đối chiếu chuỗi sự kiện theo request/trace ID |
| Traces | Liên kết đến trace bất thường nếu có | Một số trace chậm/lỗi điển hình | Phân tích path, span, dependency và sự khác biệt giữa các phiên bản |

## 7. Thiết kế điều hướng trong Grafana

Một hệ thống ba loại dashboard chỉ hữu ích khi người dùng **chuyển lớp phân tích mà không mất ngữ cảnh**.

### 7.1. Chuẩn hóa variables và time range

Giữ tên biến thống nhất trên các dashboard liên quan, chẳng hạn:

| Variable | Kiểu giá trị | Vai trò |
|---|---|---|
| **env** | prod, staging | Tránh nhầm môi trường |
| **service** | checkout, payment, inventory | Chọn đối tượng phân tích |
| **region** | region/cluster sẵn có | Tách phạm vi ảnh hưởng |
| **version** | phiên bản triển khai | Đối chiếu trước/sau thay đổi |
| **route** | route chuẩn hóa | Khoanh vùng endpoint |

Nếu bật **Multi-value** hoặc **Include All** cho một variable, kiểm tra cách nội suy trong truy vấn. Với các nguồn Prometheus/Loki hỗ trợ regex label matcher, lựa chọn nhiều giá trị thường cần toán tử **=~**; với so sánh bằng **=**, một chuỗi regex có thể không khớp bất kỳ label nào. Cũng nên tránh giá trị All mở rộng thành truy vấn quá rộng mà dashboard không được thiết kế để xử lý.

### 7.2. Dùng liên kết đúng mục đích

- **Dashboard links**: từ tổng quan sang chẩn đoán, rồi sang điều tra chuyên sâu; cấu hình để mang theo time range và variables tương ứng.
- **Panel links**: mở tài liệu runbook, trang triển khai hoặc bảng phụ thuộc liên quan đến panel.
- **Data links**: từ một giá trị cụ thể (service, route, trace_id) sang nơi kiểm tra đúng đối tượng.
- **Explore**: điểm đến cho truy vấn ad hoc. Lưu truy vấn hữu ích thành panel hoặc ghi vào tài liệu điều tra nếu thường xuyên sử dụng.

Nên thử liên kết bằng một thời điểm sự cố mẫu: mở từ trang overview, xem **env, service, region và khoảng thời gian** có giữ đúng trên trang đích không. Các đường liên kết sang Loki/Tempo chỉ phát huy tác dụng khi dữ liệu có trường chung như trace_id, nhãn dịch vụ và timestamp được thu thập nhất quán.

### 7.3. Phân quyền và provisioning

- Đặt dashboard vào **folder phù hợp với nhóm sở hữu**, phân quyền xem/sửa hợp lý để on-call có thể truy cập lúc xử lý sự cố.
- Xác minh quyền **đọc data source** Prometheus, Loki, Tempo tại hệ thống/phiên bản đang sử dụng; quyền xem dashboard không tự bảo đảm truy vấn dữ liệu thành công trong mọi cấu hình.
- Ưu tiên **provisioning hoặc quản lý dashboard dưới dạng mã** cho trang chuẩn dùng chung: lưu phiên bản, review và triển khai nhất quán.
- Quy định ai được sửa variables, SLO, ngưỡng màu và data links; một lần đổi cấu hình có thể làm hỏng luồng điều tra của cả nhóm.
- Tránh để token, thông tin bí mật hoặc dữ liệu định danh nhạy cảm xuất hiện trong panel, query URL hoặc ghi chú.

Mức chi tiết của RBAC, provisioning và đường dẫn trong giao diện tùy phiên bản, edition và cấu hình Grafana. Cần kiểm chứng trên instance thực tế trước khi áp dụng quyền cho môi trường sản xuất.

## 8. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách chỉnh |
|---|---|---|
| Dùng một dashboard chứa mọi metric cho mọi người | Người xem bỏ lỡ tín hiệu cần hành động | Tách câu hỏi tổng quan, chẩn đoán và phân tích thành các lớp |
| Chỉ xem average latency | Đuôi request rất chậm bị che khuất | Kết hợp p95/p99, histogram/heatmap nếu dữ liệu hỗ trợ |
| Dùng một tỷ lệ lỗi không kèm traffic | Tỷ lệ dao động mạnh khi ít request | Hiển thị cả số lỗi, lượng request và xử lý No data |
| Gộp toàn region/service trước khi đánh giá ảnh hưởng | Sự cố cục bộ bị pha loãng | Có thể drill down theo region, service hoặc version |
| Vẽ mọi pod/route dưới dạng series trên overview | Biểu đồ rối và query nặng | Đưa chi tiết vào diagnostic, giới hạn top N có chú giải |
| Dùng label theo user ID, request ID hoặc URL thô làm metric dimension | Cardinality lớn, tốn tài nguyên | Dùng route chuẩn hóa; giữ ID chi tiết ở logs/traces khi phù hợp |
| Đồng nhất lỗi logs với số lượng request lỗi | Một request có thể phát nhiều log lỗi | Lấy SLI từ counter request có định nghĩa rõ, dùng logs để giải thích |
| Cho rằng trace mẫu đại diện toàn bộ traffic | Kết luận lệch do sampling | Hiểu cấu hình sampling; đối chiếu với metrics và tập dữ liệu đủ đại diện |
| Join hai bảng khác độ hạt rồi kết luận nhân quả | Tương quan sai hoặc lặp dữ liệu | Kiểm tra khóa, timestamp, độ hạt, nguồn dữ liệu và giả thuyết |
| Không giữ variable/time range khi chuyển trang | Điều tra sai môi trường hoặc mất điểm bắt đầu sự cố | Kiểm thử dashboard/data links bằng kịch bản sự cố |
| Màu panel dựa trên ngưỡng tùy tiện | Ưu tiên xử lý sai | Đặt ngưỡng từ SLO, đường chuẩn và tác động người dùng |

## 9. Quy trình xây ba lớp dashboard cho một dịch vụ

**Bước 1 — Viết câu hỏi và hành động trước khi tạo panel.** Ví dụ: “On-call cần biết checkout có vượt SLO và cần chuyển cấp xử lý không”; “Developer cần biết route/region/version nào gây lỗi”; “Nhóm hiệu năng cần biết yếu tố nào làm tăng p99”. Nếu một panel không giúp trả lời câu hỏi nào, cần cân nhắc bỏ.

**Bước 2 — Kiểm kê nguồn quan sát.** Xác định metrics đo hành vi người dùng, nhãn đáng tin cậy, logs có trace_id hay không, traces được sampling thế nào và dữ liệu giữ trong bao lâu. Không thể vẽ phân phối chính xác nếu nguồn chỉ lưu một giá trị trung bình.

**Bước 3 — Xây overview.** Bắt đầu bằng SLI, throughput, error rate, latency và một nhóm liên kết điều tra. Kiểm tra tình huống traffic thấp, metric mất dữ liệu, dịch vụ lỗi một phần và phạm vi service chọn nhiều giá trị.

**Bước 4 — Xây diagnostic.** Thêm breakdown theo route, region, version, dependency và annotation. Mỗi panel phải gắn với ít nhất một giả thuyết phổ biến. Giới hạn số series và độ nặng của truy vấn, ưu tiên recording rules cho phép tính tốn kém lặp lại thường xuyên.

**Bước 5 — Chuẩn bị đường phân tích chuyên sâu.** Tạo một số panels điều tra tái sử dụng được, liên kết đến Explore, logs, trace và runbook. Không ép mọi câu hỏi hiếm gặp thành panel cố định.

**Bước 6 — Diễn tập.** Dùng một sự cố đã biết hoặc một kịch bản giả định: từ trang tổng quan xác định sự cố, chuyển đến chẩn đoán, chọn một log/trace và kiểm tra giả thuyết. Đo xem người trực có tìm được đúng ngữ cảnh mà không cần sao chép thủ công quá nhiều tham số không.

**Bước 7 — Đưa vào vận hành.** Phân quyền, quản lý phiên bản bằng provisioning khi phù hợp, gắn chủ sở hữu và định kỳ đánh giá panel/variable không còn giá trị. Dashboard là công cụ vận hành cần được bảo trì như mã và cấu hình dịch vụ.

## 10. Bài tập tự luyện

**Tình huống 1.** Người trực cần xác định trong 30 giây liệu dịch vụ payment có đang vượt ngưỡng lỗi. Hãy chọn một trong ba loại dashboard, nêu ba chỉ số nên đặt lên đầu trang và giải thích vì sao không nên bắt đầu từ bảng log từng pod.

**Tình huống 2.** Dashboard cho thấy p95 tăng mạnh ở prod nhưng p50 ổn định. Hãy nêu hai giả thuyết cạnh tranh, chọn các chiều phân tách cần xem trên dashboard chẩn đoán và chỉ ra trường hợp nào cần chuyển sang phân tích chuyên sâu.

**Tình huống 3.** Một panel cho thấy HTTP 5xx = 0%, nhưng thông lượng cũng bằng 0. Bạn có thể kết luận hệ thống hoạt động bình thường không? Cần xem thêm nguồn dữ liệu hoặc tín hiệu nào?

**Tình huống 4.** Trace trong Tempo cho thấy inventory chậm khi checkout bị lỗi. Điều này có đủ chứng minh inventory là nguyên nhân gốc không? Hãy đề xuất ít nhất hai phép kiểm chứng bổ sung.

### Gợi ý lời giải

1. Chọn **dashboard tổng quan**; ưu tiên tỷ lệ lỗi, request rate và latency/SLI hoặc trạng thái SLO. Logs từng pod có độ chi tiết cao, không phù hợp quyết định nhanh về mức ảnh hưởng toàn dịch vụ.
2. Ví dụ hai giả thuyết: một route hiếm có tail latency tăng, hoặc một dependency chỉ chậm ở một region. Tách theo **route, region, version**, xem histogram và nhóm trace chậm; chuyển sang phân tích chuyên sâu nếu cần giải thích phân phối hoặc quan hệ giữa span và tài nguyên.
3. **Không**. Có thể nguồn metric mất, không có request, lỗi ghi nhận sai hoặc upstream không gửi lưu lượng. Kiểm tra scrape/No data, synthetic check, traffic ở gateway, logs và các tín hiệu phụ thuộc.
4. **Chưa đủ**. Có thể checkout retry quá nhiều làm inventory quá tải, hoặc inventory vốn chậm từ trước do tải bên ngoài. Đối chiếu metric inventory, thời điểm thay đổi, traces trước/sau và thử thay đổi có kiểm soát để kiểm tra tính nhân quả.

## 11. Checklist đánh giá trước khi đưa vào sử dụng

- [ ] **Overview** trả lời được “Có sự cố không, mức ảnh hưởng ra sao, đi đâu tiếp?” trong một lượt quan sát.
- [ ] **Diagnostic** giúp phân tách theo các chiều có ý nghĩa và kiểm chứng các giả thuyết thường gặp.
- [ ] **Deep analysis / Explore** cho phép kiểm tra phân phối, request cụ thể, xu hướng lịch sử và giới hạn dữ liệu.
- [ ] Các chỉ số có **đơn vị, định nghĩa, nguồn và khoảng thời gian** nhất quán; No data được xử lý có chủ đích.
- [ ] Variables, data links, trace ID và timestamp giữ ngữ cảnh khi chuyển giữa metrics, logs, traces.
- [ ] Truy vấn không tạo cardinality hoặc chi phí quá lớn; các bảng nhiều series có cơ chế lọc phù hợp.
- [ ] Người trực có quyền truy cập dashboard và data sources; các dashboard chuẩn có chủ sở hữu và quy trình cập nhật.

## 12. Ghi nhớ

**Tổng quan** tối ưu cho **nhận biết và ưu tiên hành động**; **chẩn đoán** tối ưu cho **thu hẹp phạm vi và kiểm tra giả thuyết**; **phân tích chuyên sâu** tối ưu cho **hiểu cơ chế và củng cố kết luận bằng bằng chứng**. Trong Grafana, điểm mạnh không chỉ là các panel riêng lẻ mà là **đường dẫn từ một SLI bất thường đến log và trace đúng ngữ cảnh**, rồi trở lại SLI để xác nhận hệ thống phục hồi.
