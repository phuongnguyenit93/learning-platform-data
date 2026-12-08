# Xác định người xem, câu hỏi và quyết định cần hỗ trợ

> **Chương:** Tư duy dashboard  
> **Phạm vi:** OBSERVABILITY_VISUALIZATION_GRAFANA — thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Trọng tâm của bài là tư duy xác định **ai sẽ xem**, **họ cần trả lời câu hỏi nào** và **họ sẽ quyết định điều gì** trước khi chọn panel hay viết truy vấn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dashboard dùng để **theo dõi**, **phát hiện bất thường**, **điều tra sự cố** và **đánh giá xu hướng**, đồng thời chỉ ra người chịu trách nhiệm hành động trong từng tình huống.
2. Chuyển yêu cầu mơ hồ như “làm dashboard hiệu năng dịch vụ” thành danh sách câu hỏi có thể kiểm chứng bằng tín hiệu quan sát được.
3. Xây dựng chuỗi **người xem → ngữ cảnh → câu hỏi → bằng chứng → ngưỡng hoặc điều kiện → quyết định → hành động**.
4. Chọn metrics, logs, traces và kiểu panel Grafana theo câu hỏi; biết khi nào cần chuyển từ dashboard sang Explore hoặc liên kết tới trace.
5. Định nghĩa tiêu chí chấp nhận dashboard theo tốc độ tìm thông tin, độ tin cậy của dữ liệu và khả năng đưa ra quyết định.

**Ý chính:** Dashboard tốt không được đo bằng số lượng biểu đồ. Nó được đo bằng việc đúng người có thể xác định tình trạng, hiểu mức độ ảnh hưởng và chọn hành động phù hợp dựa trên bằng chứng.

## 2. Vì sao phải bắt đầu từ người xem?

Grafana cung cấp nhiều công cụ: panel Time series, Stat, Table, Heatmap, biến dashboard, transformations, data links, Explore và các kết nối tới nguồn dữ liệu. Những công cụ đó chỉ trả lời được câu hỏi “hiển thị như thế nào”. Trước đó phải biết “hiển thị để làm gì”.

Một dashboard có 30 panel về CPU, bộ nhớ, lưu lượng, log và trace vẫn có thể thất bại nếu người trực sự cố không thể xác định nhanh: **Khách hàng có bị ảnh hưởng không? Ảnh hưởng bắt đầu khi nào? Dịch vụ nào cần kiểm tra đầu tiên?**

Cùng dữ liệu quan sát hệ thống, các nhóm sẽ cần góc nhìn khác nhau:

| Người xem | Thời điểm sử dụng | Câu hỏi ưu tiên | Quyết định được hỗ trợ |
|---|---|---|---|
| SRE / on-call | Trong vài phút đầu sau cảnh báo | Có sự cố thực sự không? Mức ảnh hưởng và vùng lỗi? | Xác nhận sự cố, phân loại mức độ, gọi hỗ trợ, rollback theo quy trình |
| Backend developer | Khi khoanh vùng và sửa lỗi | Endpoint, phiên bản, dependency hay đường đi request nào bất thường? | Chọn giả thuyết, mở log/trace, xác định thành phần cần sửa |
| Platform / infrastructure engineer | Khi kiểm tra tài nguyên | Tắc nghẽn nằm ở CPU, bộ nhớ, hàng đợi, kết nối hay giới hạn hạ tầng? | Điều chỉnh tài nguyên, kiểm tra autoscaling, xử lý bottleneck |
| Trưởng nhóm kỹ thuật / service owner | Trong họp chất lượng dịch vụ | SLO có bị đe dọa? Xu hướng sau các lần phát hành? | Ưu tiên cải thiện độ tin cậy, phân bổ thời gian khắc phục |
| Nhóm sản phẩm / vận hành kinh doanh | Trong thời gian có gián đoạn | Chức năng người dùng nào bị ảnh hưởng và bao nhiêu? | Truyền thông tác động, phối hợp xử lý khách hàng |

Không phải ai cũng cần quyền truy cập log chi tiết hoặc toàn bộ thông số hạ tầng. **Một dashboard cho mọi đối tượng** thường khiến thông tin quan trọng bị chìm giữa các chỉ số chỉ một nhóm nhỏ hiểu và sử dụng.

### 2.1. Phỏng vấn người xem bằng một tình huống cụ thể

Thay vì hỏi “Bạn muốn nhìn thấy metric nào?”, hãy hỏi:

- **Vai trò và trách nhiệm:** Khi thấy màu đỏ, bạn có quyền quyết định việc gì? Ai thực hiện hành động tiếp theo?
- **Tình huống kích hoạt:** Bạn mở dashboard vì có alert, vì đang triển khai hay vì muốn xem báo cáo định kỳ?
- **Thời gian ra quyết định:** Bạn cần phân biệt tình trạng trong 30 giây, 5 phút hay theo xu hướng một tuần?
- **Đơn vị ảnh hưởng:** Bạn chịu trách nhiệm cho một service, một sản phẩm, nhiều cluster hay từng tenant?
- **Câu hỏi trước hành động:** Cần kiểm tra điều gì để tránh rollback nhầm hoặc tăng tài nguyên sai chỗ?
- **Bước tiếp theo:** Sau khi thấy tín hiệu bất thường, bạn cần mở runbook, Explore, log, trace, ticket hay dashboard liên quan?

Ví dụ, khi một on-call nói “Cần nhìn ngay lỗi API”, phải làm rõ đó là **tỷ lệ request lỗi**, **số request lỗi**, **tỷ lệ lỗi theo endpoint**, hay **một mẫu log lỗi**. Mỗi loại trả lời câu hỏi khác nhau và dẫn tới hành động khác nhau.

### 2.2. Phân biệt bốn mục đích

| Mục đích | Câu hỏi điển hình | Khoảng thời gian thường xét | Hình thức phù hợp |
|---|---|---|---|
| Theo dõi sức khỏe | Hiện dịch vụ có phục vụ request bình thường? | Gần thời gian thực | Stat trạng thái có ngữ cảnh, các Time series chính |
| Phát hiện thay đổi | Lỗi hoặc độ trễ tăng từ lúc nào? | Phút đến giờ | Time series có xu hướng, deployment annotations |
| Điều tra nguyên nhân | Dịch vụ, route, phiên bản và trace nào liên quan? | Xung quanh thời điểm sự cố | Breakdown, Table, links tới Explore/Loki/Tempo |
| Đánh giá dài hạn | Độ tin cậy, hiệu suất và dung lượng đang tốt lên hay xấu đi? | Ngày đến tháng | Xu hướng, phân phối, bảng so sánh với mục tiêu |

Không nên dùng một panel duy nhất để gánh cả bốn mục đích. Ví dụ, một con số độ trễ p95 hiện tại giúp nhận diện trạng thái nhưng không đủ để xác định thời điểm lỗi bắt đầu hoặc nhóm request chịu ảnh hưởng.

## 3. Biến câu hỏi thành một quyết định có thể thực thi

Đề xuất một **hợp đồng quyết định** cho từng câu hỏi quan trọng:

> **Khi** [tình huống xảy ra], **[vai trò]** cần biết **[câu hỏi]** trong **[khoảng thời gian/phạm vi]**, bằng **[bằng chứng]** so với **[mốc hoặc điều kiện]**, để **[quyết định/hành động]**; nếu dữ liệu thiếu thì **[bước xác minh]**.

Ví dụ:

> Khi alert tỷ lệ lỗi HTTP tăng, on-call cần biết tỷ lệ lỗi 5xx của dịch vụ checkout trong production, theo cửa sổ 5 phút và theo region, đối chiếu lưu lượng và mức bình thường, để quyết định có kích hoạt xử lý sự cố và điều tra phiên bản vừa triển khai hay không. Nếu không có metric mới, họ cần kiểm tra trạng thái thu thập dữ liệu trước.

### 3.1. Ma trận câu hỏi → bằng chứng → hành động

Ví dụ cho một dịch vụ checkout; số và ngưỡng dưới đây là **giả định minh họa**, không phải ngưỡng dùng chung cho mọi hệ thống.

| Câu hỏi | Bằng chứng và cách phân tích | Quyết định hoặc hành động |
|---|---|---|
| Khách hàng có bị ảnh hưởng? | Tỷ lệ 5xx, request/s, tỷ lệ thành công nghiệp vụ; xem cùng khung thời gian | Xác nhận ảnh hưởng, ước lượng mức nghiêm trọng |
| Ảnh hưởng bắt đầu khi nào? | Biểu đồ tỷ lệ lỗi và p95 latency theo thời gian; mốc deploy | Chọn cửa sổ điều tra, kiểm tra thay đổi trùng thời điểm |
| Có tập trung ở một vùng hoặc phiên bản? | Breakdown theo region và version; kiểm tra lượng request mỗi nhóm | Khoanh vùng phạm vi, cân nhắc chuyển hướng lưu lượng/rollback |
| Lỗi xuất phát từ đâu? | Log có cấu trúc, mã lỗi, dependency, trace của request bị lỗi/chậm | Chọn giả thuyết cần xác minh và người phụ trách |
| Đây là thiếu tài nguyên? | Hàng đợi, CPU, throttling, kết nối, saturation, giới hạn worker | Điều tra hoặc điều chỉnh năng lực theo runbook |
| Biện pháp vừa làm có hiệu quả? | So sánh trước/sau trên cùng bộ SLI; theo dõi độ trễ và lỗi | Duy trì, hoàn tác hoặc nâng cấp xử lý |

**Điểm quan trọng:** “CPU 80%” chỉ là quan sát. “CPU 80% kéo dài, queue depth tăng, p95 latency tăng và dịch vụ chạm giới hạn worker” là bằng chứng có thể hỗ trợ điều tra nghẽn tài nguyên. Ngưỡng phải gắn với đặc tính ứng dụng, mục tiêu dịch vụ và số liệu lịch sử.

### 3.2. Ba lớp của một câu hỏi vận hành

1. **Tình trạng:** Có bất thường, có ảnh hưởng đến người dùng hoặc SLO không?
2. **Phạm vi:** Ảnh hưởng ở đâu, từ lúc nào, nhóm nào, nặng đến mức nào?
3. **Hành động:** Bằng chứng nào giúp chọn bước xử lý đầu tiên, và kiểm tra thành công bằng cách nào?

Một dashboard phục vụ on-call nên ưu tiên lớp 1 ở phần đầu, lớp 2 ngay sau đó, lớp 3 bằng thông tin chi tiết và liên kết điều tra. Một dashboard cho service owner có thể đưa xu hướng SLO, error budget và thay đổi theo từng tuần lên đầu thay vì log từng request.

## 4. Chọn tín hiệu đúng với câu hỏi

Trong observability, **metrics** mô tả mức độ và xu hướng, **logs** cung cấp ngữ cảnh sự kiện, còn **traces** mô tả hành trình request qua các thành phần. Grafana có thể đưa các tín hiệu này vào chung một quá trình điều tra khi chúng được thu thập và có định danh liên kết phù hợp.

| Câu hỏi cần trả lời | Nguồn dữ liệu gợi ý | Cách thể hiện hoặc điều hướng | Giới hạn cần nhớ |
|---|---|---|---|
| Tỷ lệ request lỗi có tăng? | Metrics từ Prometheus hoặc nguồn tương thích | Time series cho tỷ lệ và số request | Một tỷ lệ lớn trên 2 request khác với 2% trên hàng triệu request |
| p95 latency có xấu đi? | Histogram metrics | Time series p95 có đơn vị và khoảng thời gian | p95 không cho biết request cụ thể chậm vì đâu |
| Endpoint nào lỗi nhiều? | Metric có nhãn route hoặc log đã cấu trúc | Table / breakdown theo route | Route có nhãn quá chi tiết có thể làm tăng cardinality |
| Lỗi chứa thông điệp gì? | Logs từ Loki hoặc nguồn tương thích | Explore, log panel hoặc liên kết dữ liệu | Text log có thể thiếu context, nhạy cảm, không phản ánh mọi request |
| Request chậm qua service nào? | Distributed traces từ Tempo hoặc nguồn tương thích | Mở trace và các span từ dashboard/Explore | Nếu thiếu instrumentation hoặc sampling, trace có thể không đại diện toàn bộ lưu lượng |
| Một thay đổi có trùng thời điểm bất thường? | Metrics + deployment annotations | Xếp chồng thời điểm triển khai lên xu hướng | Trùng thời điểm chưa chứng minh quan hệ nhân quả |

### 4.1. Bắt đầu bằng tín hiệu dịch vụ, không chỉ tín hiệu máy chủ

Một tập câu hỏi mở đầu thực tế là **traffic, errors, latency, saturation**:

- **Traffic:** Bao nhiêu request/s hoặc transaction/s đang đến? Có giảm đột ngột không?
- **Errors:** Bao nhiêu và bao nhiêu phần trăm request thất bại? Định nghĩa “thất bại” có tính cả lỗi nghiệp vụ không?
- **Latency:** Mất bao lâu để trả lời? p50, p95 hoặc p99 có phù hợp với trải nghiệm người dùng?
- **Saturation:** Tài nguyên hoặc hàng đợi nào gần giới hạn, và nó có liên quan đến sự suy giảm dịch vụ?

Dùng SLI/SLO đã được thống nhất nếu có. **SLI** là phép đo chất lượng, ví dụ tỷ lệ request thành công; **SLO** là mục tiêu chất lượng trong một thời gian định nghĩa trước. Nếu chưa có SLO, không tự biến một ngưỡng hiển thị thành “cam kết dịch vụ”.

Tín hiệu hạ tầng như CPU hoặc memory vẫn rất cần trong điều tra nhưng thường không nên thay thế góc nhìn tác động người dùng ở hàng đầu dashboard dịch vụ.

### 4.2. Ví dụ PromQL để làm rõ câu hỏi

Giả sử Prometheus có các metric **minh họa** với nhãn **service**, **env**, **status_code**; histogram độ trễ có metric **http_request_duration_seconds_bucket**. Tên thực tế phải kiểm tra theo instrumentation của hệ thống.

**Số request mỗi giây của checkout tại production:**

~~~promql
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

**Tỷ lệ HTTP 5xx trên tổng request, trong cùng cửa sổ 5 phút:**

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", env="prod", status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

Đây là giá trị tỷ lệ trong khoảng **0–1** khi có lưu lượng. Cấu hình đơn vị hiển thị của panel nhất quán với tỷ lệ đó, chẳng hạn percent (0.0–1.0), hoặc nhân 100 và chọn đơn vị percent (0–100). **Khi mẫu số bằng 0, phải hiển thị và giải thích trạng thái không có lưu lượng/dữ liệu phù hợp**, không âm thầm đổi kết quả thành 0% lỗi.

**Độ trễ p95 tính bằng giây từ classic histogram:**

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout", env="prod"
    }[5m])
  )
)
~~~

Truy vấn này giả định metric dùng **classic histogram** với bucket có nhãn **le**; native histogram hoặc loại metric khác có cách truy vấn khác. Panel phải đặt đơn vị **seconds** hoặc đổi dữ liệu và đơn vị đồng bộ. Nếu muốn so sánh theo region, cần giữ nhãn **region** khi tổng hợp bucket và đảm bảo tất cả nhóm có đủ mẫu.

Trước khi đưa query vào dashboard, xác thực trong **Explore**: số liệu có xuất hiện, nhãn có tồn tại, time range có phù hợp và kết quả có đúng nghĩa nghiệp vụ không. Một truy vấn hợp cú pháp vẫn có thể trả lời **sai câu hỏi** nếu chọn sai metric hoặc phép tổng hợp.

### 4.3. Dùng logs và traces để chuyển từ phát hiện sang điều tra

Ví dụ một truy vấn LogQL cho Loki, với giả định log stream có nhãn **service_name** và **env**, nội dung log JSON có trường **level**:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

Truy vấn để tìm các log error; nhãn và trường thực tế có thể khác. Dùng log để xem thông điệp lỗi, correlation ID và dependency liên quan, sau đó đối chiếu cùng khoảng thời gian trên metrics.

Nếu hệ thống đã ghi trace vào Tempo, một truy vấn TraceQL minh họa để tìm trace checkout dài hơn 500 ms:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Traces cho phép xem đường đi request và các span chậm/lỗi. Từ dashboard metrics, có thể dùng **data links**, **exemplars** hoặc các liên kết tương quan phù hợp để mở Explore, log hoặc trace. Điều đó phụ thuộc vào việc cấu hình datasource và việc hệ thống phát tán các trường liên kết như **trace_id** một cách nhất quán. **Không thể chỉ tạo panel là tự động có tương quan metrics–logs–traces.**

### 4.4. Bản đồ chất lượng dữ liệu trước khi hứa một câu trả lời

Với mỗi câu hỏi, kiểm tra:

- **Định nghĩa:** Một request “success” nghĩa là HTTP 2xx hay giao dịch đã hoàn thành? Retry có làm đếm trùng?
- **Phạm vi:** Metric có bao phủ toàn bộ service, region, cluster, gateway và dependency được nhắc tới?
- **Độ mới:** Dữ liệu có trễ so với giờ hiện tại? Mất telemetry có thể bị hiểu nhầm là dịch vụ bình thường?
- **Nhãn định danh:** service, env, region, version có nhất quán giữa Prometheus, Loki và Tempo?
- **Lưu giữ và lấy mẫu:** Log bị loại bỏ, trace sampling hoặc retention có hạn chế mức chắc chắn của kết luận?
- **Chi phí truy vấn:** Chia theo user ID, request ID hoặc URL chứa tham số động có thể gây cardinality cao và làm dashboard chậm?

Cần ghi rõ những điểm chưa có dữ liệu trong bản thiết kế. Một panel trống vì không có request, vì query sai và vì hệ thống thu thập hỏng là ba tình huống cần xử lý khác nhau.

## 5. Thiết kế thứ tự đọc theo dòng quyết định

Người đọc thường lướt từ trên xuống. Đặt bằng chứng để giải quyết câu hỏi cấp bách nhất ở đầu trang, rồi đi dần tới bằng chứng chi tiết.

Ví dụ bố cục cho **Checkout — Operational Overview**:

~~~text
┌───────────────────────────────────────────────────────────────────┐
│ TÊN: Checkout | Env: prod | Region: All | 1h | Last refresh       │
├───────────────────────────────────────────────────────────────────┤
│ [RPS]   [5xx %]   [p95 latency]   [SLI/SLO nếu có]   [Data health] │
├───────────────────────────────────────────────────────────────────┤
│ Errors & Traffic theo thời gian     │ p95 latency theo thời gian │
├───────────────────────────────────────────────────────────────────┤
│ 5xx theo region / version           │ Deployment annotations     │
├───────────────────────────────────────────────────────────────────┤
│ Route bị ảnh hưởng / lỗi chính       │ Saturation & dependencies  │
├───────────────────────────────────────────────────────────────────┤
│ Mở Explore logs | Mở traces | Runbook | Dashboard dependency      │
└───────────────────────────────────────────────────────────────────┘
~~~

**Giải thích các lựa chọn:**

1. **Tên và phạm vi:** người xem phải thấy rõ service, môi trường, region, time range và độ mới. Dashboard “checkout” mà không phân biệt staging/production dễ dẫn tới quyết định nhầm.
2. **Hàng số liệu ưu tiên:** trả lời “có ảnh hưởng không?” trước khi xem nguyên nhân. Kết hợp RPS với lỗi để có mẫu số/ngữ cảnh; hiển thị trạng thái telemetry riêng.
3. **Biểu đồ thời gian:** cho biết khi nào bắt đầu và sự thay đổi có kéo dài không. Nếu so sánh trước/sau, giữ đồng nhất cửa sổ tính.
4. **Phân rã theo nhãn:** khoanh vùng region, version, route sau khi đã xác định có vấn đề. Chỉ dùng các nhãn đã được chuẩn hóa và có đủ lưu lượng.
5. **Điều hướng:** chuyển sang Explore logs/traces hoặc runbook mà giữ được ngữ cảnh thời gian và phạm vi nếu cấu hình cho phép.

Không nên xếp hàng chục biểu đồ ngay đầu trang chỉ vì “có metric”. Mỗi panel phải có tên mô tả câu hỏi hoặc ý nghĩa, ví dụ **“5xx rate theo region (5m)”** rõ hơn **“Errors”**.

### 5.1. Chọn kiểu panel theo câu hỏi

| Câu hỏi | Lựa chọn Grafana phù hợp | Cách tránh hiểu sai |
|---|---|---|
| Giá trị hiện tại hoặc tổng trong cửa sổ | Stat / Gauge khi có ngưỡng thực sự hữu ích | Ghi rõ đơn vị, khoảng tính, cách tính và ngưỡng |
| Khi nào tín hiệu đổi? | Time series | Cố định quy ước màu, hiển thị đủ dữ liệu trước và sau |
| Nhóm nào đang gây ảnh hưởng? | Table, Bar chart hoặc Time series chia nhóm | Thể hiện cả số lượng và tỷ lệ, tránh quá nhiều series |
| Phân bố độ trễ thế nào? | Heatmap hoặc histogram phù hợp | Đừng coi p95 đơn lẻ là phân bố đầy đủ |
| Log nào liên quan? | Logs/Explore hoặc data link | Giữ timestamp, labels, trace_id nếu có |
| Request đi qua những span nào? | Trace view qua Tempo/Explore | Kiểm tra rằng trace có đúng môi trường và thời điểm |

**Transformations** trong Grafana có thể nối, đổi tên, tính toán hoặc sắp xếp trường để người đọc hiểu dễ hơn. Tuy nhiên, transformation không sửa được sự sai lệch trong định nghĩa metric hoặc aggregation. Nếu cộng sai giữa các series, cần sửa query trước.

### 5.2. Variables phải phục vụ quyền quyết định

Thường hữu ích: **environment → service → region → version**, tùy phạm vi thực tế. Mỗi biến cần:

- Có default an toàn và có ý nghĩa, ví dụ **prod** nếu dashboard dành cho production.
- Có tên và phạm vi rõ; “All” chỉ dùng khi tổng hợp toàn hệ thống thực sự hợp lý.
- Không làm các panel diễn giải sai số liệu do trộn đơn vị, service hoặc nhãn không tương thích.
- Không tạo query quá nặng khi lựa chọn sinh hàng nghìn chuỗi dữ liệu.
- Khi cần, giữ bộ lọc và time range ở đường dẫn sang dashboard điều tra.

Đối với bảng cho lãnh đạo, có thể chỉ cần lựa chọn service và thời gian. Đối với dashboard on-call, bộ lọc region/version có thể rất quan trọng. Số lượng biến không phải thước đo chất lượng.

### 5.3. Ngưỡng, màu sắc và “No data”

Ngưỡng nên dẫn đến **hành động** và được ghi nguồn gốc: SLO, giới hạn hạ tầng, cảnh báo đã phê duyệt hoặc baseline đã kiểm chứng. Một Stat màu đỏ mà không có ngưỡng rõ và runbook liên quan sẽ tạo báo động mơ hồ.

Cần phân biệt ít nhất bốn trạng thái: **bình thường**, **bất thường**, **không có lưu lượng** và **thiếu/chậm dữ liệu**. Không cho phép query lỗi hoặc dòng dữ liệu mất đi trở thành giá trị 0 giả. Đừng chỉ dựa vào màu: thêm nhãn, đơn vị, chú giải và nội dung hỗ trợ người bị hạn chế nhận biết màu.

## 6. Tình huống thực hành: thiết kế trước, đặt panel sau

### 6.1. Bối cảnh

Dịch vụ **checkout** nhận request từ ứng dụng bán hàng. Các nguồn đã có giả định:

- **Prometheus:** request count, HTTP status và request duration histogram theo service/env/region/version.
- **Loki:** log ứng dụng JSON, có level, service, env và trace_id.
- **Tempo:** distributed traces, có resource service name; việc gắn trace_id vào log đã được thiết lập.
- **Grafana:** các datasource trên đã được cấu hình và người trực có quyền đọc phù hợp.

**Tình huống giả định:** lúc 14:30, alert báo tỷ lệ 5xx checkout tại production vượt ngưỡng vận hành 2% trên cửa sổ 5 phút. Đội vừa triển khai phiên bản mới lúc 14:20. Đây là thông tin đủ để bắt đầu điều tra, **chưa đủ để kết luận deploy gây lỗi**.

### 6.2. Từ alert đến ba quyết định đầu tiên

| Người chịu trách nhiệm | Câu hỏi và khoảng phân tích | Tín hiệu ưu tiên | Quyết định tiếp theo |
|---|---|---|---|
| On-call | Có lỗi thật và có lưu lượng đủ lớn không? Xem 14:10–14:40, cửa sổ rate 5 phút | RPS, tỷ lệ/số lượng 5xx, freshness | Xác nhận sự cố và đánh giá mức ảnh hưởng |
| On-call + developer | Lỗi tập trung vào region, version, endpoint nào? | Lỗi theo nhãn, p95 latency, deployment annotation | Khoanh vùng giả thuyết; cân nhắc rollback theo quy trình nếu bằng chứng và điều kiện đáp ứng |
| Developer / platform | Lỗi phát sinh từ thành phần nào? | Log errors có cấu trúc, trace chậm/lỗi, saturation và dependency | Chọn biện pháp xử lý, kiểm tra phục hồi sau thay đổi |

Quy trình tư duy:

~~~mermaid
flowchart TD
    A["Alert 5xx tăng"] --> B{"Metric còn mới và lưu lượng đủ để diễn giải?"}
    B -->|Không| C["Kiểm tra telemetry, query và phạm vi"]
    B -->|Có| D["Đo mức tác động, thời điểm, phạm vi"]
    D --> E{"Tập trung theo version/region sau deploy?"}
    E -->|Có| F["So sánh nhóm affected/unaffected; xem log/trace"]
    E -->|Không| G["Kiểm tra route, dependency, saturation và log/trace"]
    F --> H["Đánh giá giả thuyết cùng runbook"]
    G --> H
    H --> I["Thực hiện biện pháp theo quyền và quy trình"]
    I --> J{"SLI phục hồi trên cùng phạm vi?"}
    J -->|Chưa| H
    J -->|Có| K["Tiếp tục theo dõi và ghi nhận bằng chứng"]
~~~

Những phép kiểm tra này có thể chạy song song khi có nhiều người trực. Dashboard phải làm rõ đường đi, không ép mọi điều tra theo một giả thuyết duy nhất.

### 6.3. Mô tả panel theo hợp đồng quyết định

**Panel 1 — “Checkout 5xx rate (5m)”**

- **Ai xem:** on-call.
- **Để trả lời:** request lỗi có chiếm tỷ lệ đáng kể không, bắt đầu lúc nào?
- **Bằng chứng:** ratio 5xx/total, biểu diễn Time series; đặt kèm RPS và số lỗi tuyệt đối.
- **Quyết định:** xác nhận tác động và chọn cửa sổ/nhóm để khoanh vùng.
- **Giới hạn:** traffic thấp khiến tỷ lệ biến động mạnh; metric mất mới không được vẽ thành trạng thái tốt.

**Panel 2 — “5xx theo region và version”**

- **Ai xem:** on-call cùng developer.
- **Để trả lời:** lỗi có tăng ở phiên bản mới hay một vùng cụ thể?
- **Bằng chứng:** tỷ lệ cùng số lượng request theo nhóm, time range đồng bộ.
- **Quyết định:** ưu tiên kiểm tra deployment, định tuyến hoặc dependency của nhóm bị ảnh hưởng.
- **Giới hạn:** version thiếu nhãn hoặc request phân bố lệch khiến so sánh không công bằng.

**Panel 3 — “Mở bằng chứng lỗi”**

- **Ai xem:** developer.
- **Để trả lời:** request lỗi/chậm đi qua những thành phần nào?
- **Bằng chứng:** data link tới Explore Loki với filter service/env/time và trace trong Tempo bằng trace_id khi có.
- **Quyết định:** chọn nguyên nhân có thể kiểm tra và biện pháp sửa chữa.
- **Giới hạn:** trace sampling, log thiếu trường hoặc quyền datasource có thể làm bằng chứng không đầy đủ.

**Panel 4 — “Sau khi xử lý”**

- **Ai xem:** on-call/service owner.
- **Để trả lời:** biện pháp vừa thực hiện có cải thiện chất lượng không?
- **Bằng chứng:** cùng các metric RPS, lỗi và p95 trước/sau; chú giải mốc thay đổi.
- **Quyết định:** duy trì biện pháp, hoàn tác hoặc tiếp tục xử lý.
- **Giới hạn:** một vài điểm dữ liệu giảm ngắn hạn chưa đủ để khẳng định hệ thống đã ổn định.

### 6.4. Kiểm tra trường hợp phản ví dụ

- **5xx từ 0% lên 50%, RPS gần 0:** không kết luận “một nửa khách hàng lỗi” nếu chỉ có 2 request. Cần số mẫu và tác động thực.
- **RPS bằng 0 và lỗi bằng 0:** có thể dịch vụ ngừng nhận lưu lượng; không kết luận khỏe mạnh.
- **p95 tăng nhưng 5xx ổn định:** vẫn có thể có suy giảm trải nghiệm người dùng; kiểm tra saturation và request chậm.
- **Một deployment trùng thời điểm lỗi:** có tương quan thời gian, chưa chứng minh nguyên nhân; đối chiếu phiên bản, log, trace và các thay đổi khác.
- **Prometheus bình thường, Loki trống:** log có thể mất hoặc bộ lọc sai; không coi “không thấy error log” là bằng chứng không có lỗi.

## 7. Mẫu đặc tả ngắn trước khi mở Grafana

Sử dụng mẫu này cho từng dashboard. Đây là **bản thiết kế phục vụ thảo luận**, không phải cấu hình provisioning.

| Trường | Ví dụ điền cho Checkout Operational Overview |
|---|---|
| Tên dashboard | Checkout — Operational Overview |
| Người xem chính / phụ | SRE on-call / backend developer |
| Tình huống mở | Alert 5xx, độ trễ cao, triển khai production |
| Phạm vi | checkout, production; filter region và version |
| Thời gian mặc định | 1 giờ gần nhất; có thể thu hẹp theo incident |
| Câu hỏi ưu tiên số 1 | Có tác động tới request thực, lớn đến mức nào? |
| Câu hỏi số 2 | Bắt đầu khi nào, tập trung vào nhóm nào? |
| Câu hỏi số 3 | Cần kiểm tra log, trace hoặc dependency nào? |
| Quyết định | Xác nhận sự cố; khoanh vùng; chọn bước ứng cứu; xác thực phục hồi |
| SLI/ngưỡng đã thống nhất | HTTP 5xx và p95 theo định nghĩa của service; SLO nếu đã có |
| Dữ liệu và giới hạn | Prometheus request histogram; Loki log JSON; Tempo trace có sampling |
| Điều hướng | Explore logs, traces, runbook, dashboard dependency |
| Quyền truy cập | Viewer cho nhóm xem; Editor giới hạn cho người bảo trì; kiểm tra quyền datasource |
| Tiêu chí chấp nhận | Trả lời câu hỏi ưu tiên với dữ liệu thử; panel không đánh đồng No data với 0; link mở đúng phạm vi |

Nếu một dòng trong bản đặc tả không thể điền, đó là tín hiệu cần làm rõ yêu cầu hoặc chất lượng instrumentation **trước** khi đầu tư xây dựng panel.

### 7.1. Câu hỏi bổ sung khi cùng dashboard phục vụ nhiều nhóm

Nếu cả SRE và quản lý đều muốn một dashboard, hãy hỏi liệu họ có cùng **tần suất xem**, **ngữ cảnh thời gian** và **quyết định** không. Khi chênh lệch lớn, cân nhắc hai dashboard liên kết:

- **Operational overview:** độ mới, lỗi, traffic, latency, breakdown, điều hướng điều tra.
- **Service reliability review:** tỷ lệ đáp ứng SLO, xu hướng dài hạn, các lần suy giảm, mức ưu tiên cải tiến.

Các dashboard có thể tái sử dụng truy vấn, định nghĩa SLI và datasource nhưng thay bố cục/chiều sâu. Điều quan trọng là tránh đưa ngữ cảnh dài hạn lên trên câu hỏi xử lý sự cố tức thời.

## 8. Làm rõ quyền truy cập và vòng đời thiết kế

Người xem được xác định không chỉ bởi vai trò chuyên môn mà còn bởi **quyền xem dữ liệu**. Trong Grafana, quyền tại tổ chức, folder, dashboard và datasource có thể ảnh hưởng đến nội dung người dùng truy cập. Các tính năng phân quyền cụ thể còn phụ thuộc phiên bản và cách triển khai.

Trước khi hoàn tất thiết kế:

1. Xác định ai **xem**, ai **chỉnh sửa**, ai **chịu trách nhiệm** định nghĩa chỉ số và xử lý khi dashboard sai.
2. Đảm bảo dashboard và links chỉ trỏ đến nguồn người xem được phép truy cập. Không đưa nội dung nhạy cảm, secrets hoặc dữ liệu cá nhân vào panel/log.
3. Đặt quy ước tên, tags, folder, mô tả panel và người bảo trì để người mới biết nên sử dụng dashboard nào.
4. Nếu dùng **provisioning** hoặc dashboard as code, lưu định nghĩa nguồn dữ liệu/dashboard theo cơ chế quản lý thay đổi của đội; kiểm thử biến, links và quyền sau triển khai.
5. Ghi lại các thay đổi ảnh hưởng đến nghĩa SLI, filter, histogram, naming và ngưỡng; dashboard cũ có thể “vẫn chạy” nhưng trả lời sai câu hỏi sau khi schema telemetry đổi.

Dashboard có vòng đời. Câu hỏi và quyền quyết định thay đổi khi kiến trúc, SLO hoặc quy trình ứng cứu thay đổi. Người sở hữu dashboard cần định kỳ kiểm tra xem panel còn giúp ra quyết định thực tế hay không.

## 9. Kiểm chứng với người dùng và dữ liệu thử

Đừng chỉ kiểm tra “panel có vẽ đồ thị”. Hãy yêu cầu đúng vai trò thực hiện một tình huống đại diện, có thể dùng dữ liệu lịch sử hoặc môi trường mô phỏng.

**Kịch bản kiểm chứng đề xuất:** “Lúc 14:30, alert 5xx tăng sau deploy. Hãy xác định có ảnh hưởng thực không, vùng nào tăng, cần điều tra gì đầu tiên, và cách kiểm chứng sau khi xử lý.”

Quan sát và ghi nhận:

| Tiêu chí | Bằng chứng đạt yêu cầu |
|---|---|
| Tìm đúng trang và ngữ cảnh | Người xem nhìn thấy ngay service, env, time range, refresh và nguồn dữ liệu |
| Trả lời được câu hỏi tác động | Phân biệt ratio, số lỗi, traffic và trạng thái thiếu dữ liệu |
| Khoanh vùng được nhóm bất thường | Có thể chọn region/version/route mà không làm mất ngữ cảnh thời gian |
| Đi tiếp được vào điều tra | Data links, Explore, logs/traces và runbook mở được cho đúng đối tượng |
| Diễn giải đúng giá trị | Đơn vị, cửa sổ rate, thang percent, SLI/ngưỡng và legend rõ ràng |
| Hành động có cơ sở | Người xem mô tả được bằng chứng, mức chắc chắn và bước tiếp theo |
| Duy trì được dashboard | Có owner, định nghĩa chỉ số, quyền xem và cách cập nhật cấu hình |

Ghi thời gian hoàn thành nhiệm vụ và các lần phải hỏi thêm để đánh giá mức dễ dùng, nhưng **không lấy một mốc tốc độ tùy tiện làm tiêu chuẩn tuyệt đối**. Một dashboard điều tra sâu cần nhiều thời gian hơn một màn hình xác nhận sức khỏe. Điều cần cải thiện là các bước tìm kiếm không có ích và các quyết định dựa trên số liệu bị hiểu sai.

### 9.1. Checklist trước khi coi dashboard là sẵn sàng

- [ ] Có người xem chính và trách nhiệm quyết định được ghi rõ.
- [ ] Mỗi hàng hoặc panel quan trọng gắn với câu hỏi, bằng chứng và hành động.
- [ ] Chỉ số, đơn vị, thời gian tính, ngưỡng và phạm vi có định nghĩa kiểm chứng được.
- [ ] Traffic/số mẫu giúp giải thích đúng các tỷ lệ và percentile.
- [ ] **No data**, thiếu telemetry, traffic bằng 0 và lỗi thực được phân biệt.
- [ ] Variables, transformations, links và drill-down trả đúng ngữ cảnh.
- [ ] Log/trace được liên kết khi có định danh và quyền phù hợp.
- [ ] Các panel không làm lộ dữ liệu nhạy cảm hoặc sinh query quá nặng.
- [ ] Đúng vai trò đã thử kịch bản và biết bước tiếp theo khi phát hiện bất thường.
- [ ] Có owner và phương án cập nhật khi metric, label, SLO hoặc kiến trúc thay đổi.

## 10. Bài tập áp dụng

**Bài tập A — Biến yêu cầu mơ hồ thành câu hỏi**

Yêu cầu ban đầu: “Hãy làm dashboard Kafka cho đội vận hành.”

Hãy xác định: người xem chính, thời điểm mở dashboard, ba câu hỏi quan trọng, bằng chứng cần thu thập, quyết định sau khi quan sát và dữ liệu nào cần làm rõ.

Một hướng tiếp cận: đội platform trực sự cố quan tâm **consumer lag có tăng và kéo dài không**, **topic/consumer group nào chịu ảnh hưởng**, **backlog có đang được xử lý nhanh hơn tốc độ phát sinh không**. Từ đó mới chọn các metric lag, throughput, consumer health và liên kết log. Cần biết ai được phép scale consumer hoặc can thiệp vào consumer group. Không gán sẵn ngưỡng chung cho mọi topic.

**Bài tập B — Phản biện một dashboard**

Dashboard có 24 panel CPU/memory/network của toàn bộ node, không có service, error rate, traffic hay link tới log. Mục tiêu được nêu là “giúp on-call xử lý lỗi checkout nhanh hơn”.

Hãy trả lời:

1. Ba câu hỏi tác nghiệp nào dashboard chưa thể trả lời?
2. Hai panel nào cần đặt lên đầu và vì sao?
3. Tối thiểu cần biến lọc hoặc định danh nào để tránh nhầm môi trường/dịch vụ?
4. Trường hợp “CPU thấp nhưng checkout lỗi” sẽ khiến người xem gặp rủi ro suy luận gì?
5. Cần bổ sung dữ liệu hoặc liên kết gì để lần theo request lỗi?

**Gợi ý đánh giá:** câu trả lời tốt chỉ ra tác động người dùng và traffic trước; giải thích vì sao tín hiệu hạ tầng một mình không đủ; làm rõ service/env/region/version và chuyển sang logs/traces nếu có tương quan; nêu quyết định cụ thể sau khi xem bằng chứng.

## 11. Những lỗi thiết kế cần tránh

| Lỗi thường gặp | Hậu quả | Cách sửa |
|---|---|---|
| Sao chép dashboard mẫu mà không có mục tiêu | Nhiều panel nhưng không hỗ trợ quyết định | Viết ba câu hỏi quan trọng và sắp xếp panel theo thứ tự đó |
| Trộn đối tượng điều hành và kỹ thuật trong một màn hình quá dày | Cả hai nhóm khó tìm dữ liệu cần | Chia góc nhìn và liên kết giữa dashboard |
| Chỉ hiển thị phần trăm, không có số mẫu | Đánh giá sai mức độ ảnh hưởng | Đặt tỷ lệ cạnh số lượng và traffic |
| Chọn ngưỡng mặc định không có căn cứ | Báo đỏ giả hoặc bỏ sót tác động | Dùng SLO/runbook/baseline được xác thực |
| Coi dashboard là công cụ tìm nguyên nhân duy nhất | Dừng ở biểu đồ mà không có bằng chứng chi tiết | Thiết kế đường dẫn tới Explore, logs và traces |
| Gộp mọi region/route/version mà không cho phân rã | Không xác định được phạm vi vấn đề | Dùng breakdown và variables có kiểm soát |
| Coi thiếu dữ liệu là trạng thái khỏe mạnh | Bỏ qua lỗi pipeline telemetry | Tách dữ liệu mất/chậm, zero traffic và lỗi thật |
| Panel có tên, đơn vị hoặc khoảng tính mơ hồ | Người dùng hiểu sai hoặc so sánh sai | Ghi rõ câu hỏi, thời gian, units và phép tổng hợp |
| Không có người sở hữu dashboard | Số liệu dần lỗi thời sau thay đổi hệ thống | Xác định owner và cơ chế cập nhật/provisioning |

## 12. Ghi nhớ

Tư duy dashboard bắt đầu bằng **người chịu trách nhiệm quyết định trong một tình huống cụ thể**. Từ đó mới xác định câu hỏi, định nghĩa dữ liệu, chọn tín hiệu và thiết kế panel. Grafana mạnh ở việc kết nối Prometheus, Loki, Tempo và nhiều nguồn khác để người xem chuyển từ **nhìn thấy bất thường** sang **khoanh vùng, điều tra và kiểm tra hiệu quả hành động**.

Trước khi thêm bất cứ panel nào, hãy hoàn thành câu: **“Panel này giúp ai trả lời câu hỏi nào và họ sẽ làm gì khác đi sau khi xem nó?”** Nếu chưa trả lời được, hãy làm rõ yêu cầu thay vì tiếp tục thêm biểu đồ.
