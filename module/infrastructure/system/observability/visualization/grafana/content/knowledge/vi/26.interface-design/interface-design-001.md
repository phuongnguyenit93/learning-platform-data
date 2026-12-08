# Đặt tên dashboard và tiêu đề panel theo câu hỏi rõ ràng

## 1. Mục tiêu của một cái tên trên dashboard Grafana

Khi xảy ra sự cố, người trực không có nhiều thời gian để suy đoán ý nghĩa của các biểu đồ. Một dashboard có tên `Production` và các panel `CPU`, `Error`, `Latency` có thể chứa dữ liệu chính xác nhưng vẫn khó dùng: **CPU của thành phần nào? Error là log lỗi hay HTTP 5xx? Latency tính theo trung bình hay p95?** Người xem phải mở từng query để tìm câu trả lời.

Ngược lại, dashboard **“Checkout – sức khỏe giao dịch – Production”** với các panel như **“Tỷ lệ yêu cầu checkout bị lỗi 5xx là bao nhiêu?”**, **“p95 thời gian xử lý checkout đang tăng hay giảm?”** và **“Dịch vụ phụ thuộc nào chiếm thời gian trong trace chậm?”** giúp người dùng biết họ đang xem gì trước khi phân tích số liệu.

Tên và tiêu đề không chỉ là trang trí. Chúng là **hợp đồng diễn giải giữa người thiết kế dashboard và người sử dụng**: nói rõ phạm vi, câu hỏi, loại dữ liệu và hành động điều tra dự kiến.

Bài học nằm trong chương **Thiết kế giao diện** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Mô-đun hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt vai trò của **dashboard title**, **row title**, **panel title**, **legend**, **field name** và **panel description**.
2. Đặt tên dashboard thể hiện **đối tượng, mục đích và phạm vi sử dụng** mà không dài dòng.
3. Viết tiêu đề panel thành một **câu hỏi rõ ràng, có thể trả lời từ query và visualization**.
4. Nhận biết các yếu tố phải nói rõ khi cần: đối tượng, loại tín hiệu, phép tính, đơn vị, khoảng thời gian, ngưỡng và phạm vi.
5. Tránh những tiêu đề đánh lừa như “Tỷ lệ lỗi” cho số đếm log, “Latency” cho CPU time hoặc “Hiện tại” cho giá trị tổng hợp quá khứ.
6. Sử dụng Grafana variables trong tiêu đề và truy vấn phù hợp với Multi-value, All, repeated panels và khả năng nội suy của phiên bản.
7. Phối hợp title, legend, panel description, data links, dashboard tags và folders để phục vụ điều tra metrics–logs–traces.
8. Kiểm tra các trường hợp No data, time range, query transformations, quyền và dashboard provisioning trước khi xuất bản.

> **Quy tắc cốt lõi:** Dashboard trả lời **“Chúng ta đang theo dõi/điều tra điều gì?”**; mỗi panel trả lời **“Một câu hỏi cụ thể nào trong mục tiêu đó?”**. Nếu tiêu đề không thể được kiểm chứng từ query và dữ liệu, cần sửa tiêu đề hoặc sửa query.

## 2. Phân biệt các lớp đặt tên trong Grafana

| Thành phần | Trả lời | Nên chứa | Không dùng để |
|---|---|---|---|
| **Dashboard title** | Dashboard này phục vụ mục tiêu nào, cho hệ thống nào? | Domain/service, use case, môi trường nếu cố định | Giải thích chi tiết mọi panel |
| **Row title** | Nhóm câu hỏi này thuộc giai đoạn điều tra nào? | Tình trạng dịch vụ, lưu lượng, phụ thuộc, nhật ký, traces | Thay cho tiêu đề cụ thể của panel |
| **Panel title** | Panel này trả lời đúng câu hỏi gì? | Metric/log/trace concept, phạm vi, phép tính hay điều kiện quan trọng | Chứa mọi điều kiện kỹ thuật và toàn bộ PromQL |
| **Legend / series name** | Mỗi đường/cột là đối tượng nào? | Service, route, instance, status hoặc tên series ngắn | Nhắc lại toàn bộ câu hỏi |
| **Field display name** | Trường/vạch số đo này nghĩa là gì? | Nhãn ngắn, có đơn vị nếu cần | Đổi nghĩa giá trị nguồn |
| **Panel description** | Query đo gì, giới hạn ra sao, cần xử lý thế nào? | Định nghĩa, nguồn, công thức, sampling, ngưỡng, links | Giấu định nghĩa trọng yếu mà title gây hiểu nhầm |
| **Folder / tags** | Dashboard được tìm, phân quyền, phân loại ra sao? | Nhóm vận hành, ứng dụng, đội, chủ đề | Giả làm ranh giới bảo mật nếu quyền chưa cấu hình |

### 2.1. Dashboard title định nghĩa bối cảnh chung

Tên dashboard nên giúp người trực chọn **đúng dashboard trong danh sách tìm kiếm** mà không phải mở từng trang.

- Tốt: **Checkout – độ tin cậy giao dịch – Production**.
- Tốt: **Nền tảng Kubernetes – tài nguyên cụm – Production**.
- Tốt: **API Gateway – điều tra HTTP 5xx**.
- Chưa rõ: **Main**, **Overview**, **Metrics**, **Dashboard New**, **Prod**.

Không bắt buộc mọi dashboard phải có đủ service, team, environment và version trong title. Chỉ thêm thông tin **phân biệt được dashboard với các dashboard khác**. Với dashboard có variable chọn environment, title có thể không cần cố định “Production”; nên đặt rõ rằng phạm vi được chọn động.

### 2.2. Panel title nên trả lời một câu hỏi, không chỉ nêu tên metric

| Tiêu đề mơ hồ | Câu hỏi rõ ràng hơn | Tại sao tốt hơn |
|---|---|---|
| `Requests` | **Lưu lượng yêu cầu mỗi giây đang thay đổi thế nào?** | Nêu tốc độ, không nhầm với tổng số |
| `Errors` | **Bao nhiêu % yêu cầu trả HTTP 5xx?** | Nêu tỷ lệ, mẫu số và điều kiện |
| `Latency` | **p95 thời gian phản hồi có vượt 500 ms không?** | Nêu phân vị, đơn vị và ngưỡng |
| `CPU` | **CPU đang dùng bao nhiêu lõi trên mỗi pod?** | Nêu đối tượng và đơn vị |
| `Logs` | **Trong 15 phút qua có những log timeout nào?** | Nêu đối tượng tìm kiếm và thời gian |
| `Traces` | **Request checkout chậm đang mất thời gian ở span nào?** | Nêu mục tiêu drilldown |
| `Memory` | **Dung lượng memory working set của pod đang tăng không?** | Nêu đúng loại memory |

Không phải panel nào cũng cần dấu hỏi nếu sản phẩm có quy ước khác. Điều bắt buộc là **tiêu đề phải có một câu hỏi có thể trả lời**, không nhất thiết là một câu văn quá dài.

### 2.3. Row title tổ chức hành trình đọc

Row có thể dùng các tên ngắn: **Tổng quan SLI**, **Lưu lượng và lỗi**, **Latency và phụ thuộc**, **Logs**, **Traces**, **Tài nguyên và năng lực**. Row gom một nhóm câu hỏi; panel bên dưới vẫn cần tiêu đề đủ rõ, đặc biệt khi được chia sẻ bằng link hoặc dùng lại trong library panel.

## 3. Công thức thiết kế câu hỏi cho panel

Một tiêu đề panel có thể được xây theo khuôn:

**[Đối tượng nào] + [đại lượng/sự kiện nào] + [phép tính hoặc cách diễn giải nào] + [phạm vi/điều kiện cần thiết] + [cửa sổ thời gian nếu quan trọng]?**

Ví dụ:

> **Tỷ lệ HTTP 5xx của checkout trong cửa sổ 5 phút là bao nhiêu?**

Trong câu hỏi này:

- Đối tượng: dịch vụ checkout;
- Đại lượng: HTTP 5xx;
- Phép tính: **tỷ lệ** trên tổng request;
- Phạm vi: environment theo dashboard hoặc được ghi rõ;
- Cửa sổ: 5 phút;
- Đơn vị: **%**.

Không nhất thiết đưa mọi thông tin vào title. Với nhiều panel cùng phạm vi, có thể trình bày service/environment ở dashboard title và variables, chỉ đưa **đại lượng, phép tính và câu hỏi** vào panel title. Thông tin không bắt buộc cho quyết định tức thời chuyển vào description.

### 3.1. Sáu câu hỏi kiểm tra trước khi đặt title

1. **Ai cần đọc?** SRE trực, kỹ sư ứng dụng, nhóm nền tảng hay quản lý sản phẩm?
2. **Đọc để quyết định gì?** Phát hiện lỗi, định vị nguyên nhân, so sánh biến thể hay xác nhận hồi phục?
3. **Đối tượng là gì?** Cluster, namespace, service, route, instance, pod, user journey?
4. **Dữ liệu thực chất là gì?** Metrics, số dòng log, traces tìm thấy, exemplars hay profile samples?
5. **Phép tính là gì?** Tổng, tốc độ, trung bình, p95, tỷ lệ, giá trị mới nhất hay danh sách sự kiện?
6. **Bối cảnh nào không thể bỏ?** 5 phút rolling, time range dashboard, đơn vị, ngưỡng SLO, production/staging?

### 3.2. Câu hỏi phải khớp một loại kết quả

| Kiểu câu hỏi | Panel thường phù hợp | Ví dụ |
|---|---|---|
| “Hiện đang bao nhiêu?” | Stat, Gauge (khi ngưỡng có nghĩa) | Số pod Ready hiện tại là bao nhiêu? |
| “Thay đổi thế nào theo thời gian?” | Time series | Tốc độ request/s biến động ra sao? |
| “Nhóm nào nhiều nhất?” | Bar chart, Table | Route nào tạo nhiều HTTP 5xx nhất? |
| “Những sự kiện nào đã xảy ra?” | Logs, Table | Những dòng log timeout gần đây là gì? |
| “Request này chậm tại đâu?” | Trace waterfall / link Explore | Span nào kéo dài nhất trong trace? |
| “Thành phần nào liên quan?” | Node Graph / Service Graph khi có dữ liệu | Checkout đang phụ thuộc những service nào? |
| “Có vượt mục tiêu không?” | Stat, Time series với threshold | p95 có vượt 500 ms không? |

**Câu hỏi không thể trả lời từ dạng dữ liệu đó thì panel đang sai mục đích.** Ví dụ một Stat duy nhất biểu diễn p95 “mới nhất” không chứng minh p95 *liên tục tăng*. Muốn trả lời xu hướng, dùng Time series hoặc thay câu hỏi.

## 4. Từ tên dashboard đến bản đồ câu hỏi

Một dashboard có thể được xây từ các câu hỏi theo trình tự **phát hiện → khoanh vùng → giải thích → hành động**.

```mermaid
flowchart TD
    A[Dashboard: Checkout - độ tin cậy giao dịch]
    B[Phát hiện<br/>Lỗi và độ trễ có bất thường?]
    C[Khoanh vùng<br/>Service/route/pod nào ảnh hưởng?]
    D[Giải thích<br/>Logs và traces cho thấy gì?]
    E[Hành động<br/>Đã hồi phục sau thay đổi chưa?]
    A --> B --> C --> D --> E
```

Ví dụ một dashboard tên **“Checkout – điều tra lỗi và độ trễ”** có thể chứa:

| Hành trình | Panel title theo câu hỏi | Nguồn dữ liệu |
|---|---|---|
| Phát hiện | Bao nhiêu % request checkout trả 5xx? | Prometheus |
| Phát hiện | p95 checkout có vượt 500 ms không? | Prometheus |
| Khoanh vùng | Route nào có tỷ lệ lỗi cao nhất? | Prometheus |
| Khoanh vùng | Pod nào tiêu thụ CPU nhiều nhất? | Prometheus |
| Giải thích | Log lỗi checkout nào mới xuất hiện? | Loki |
| Giải thích | Traces lỗi tập trung ở dependency nào? | Tempo / Service Graph nếu hỗ trợ |
| Xác nhận | Tỷ lệ 5xx đã trở lại mức nền sau triển khai chưa? | Prometheus + annotation |

Mỗi câu hỏi nên dẫn tới **một hành động nhận thức**: kiểm tra sức khỏe, so sánh, mở Explore, mở trace hoặc đánh giá hồi phục. Không tạo nhiều panel có câu hỏi giống nhau chỉ vì có thể chọn nhiều biểu đồ.

## 5. Đặt tên dashboard: vừa dễ tìm vừa không gây hiểu nhầm

### 5.1. Mẫu tên gợi ý

Chọn một mẫu thống nhất phù hợp tổ chức:

- **[Hệ thống/service] – [mục tiêu quan sát] – [môi trường cố định]**.
- **[Hệ thống/service] – [kịch bản điều tra]**.
- **[Lĩnh vực] – [nhóm vận hành] – [góc nhìn]**.

Ví dụ:

| Tình huống | Tên phù hợp |
|---|---|
| Dashboard dành cho trực production của checkout | **Checkout – sức khỏe giao dịch – Production** |
| Dashboard phục vụ nhiều môi trường qua variable | **Checkout – sức khỏe giao dịch** |
| Dashboard mở khi HTTP 5xx tăng | **API Gateway – điều tra lỗi HTTP** |
| Dashboard vận hành Kubernetes | **Kubernetes – tài nguyên và tính sẵn sàng của cụm** |
| Dashboard dành cho review triển khai | **Checkout – so sánh trước và sau triển khai** |

### 5.2. Phân biệt title với folder, tags và UID

Trong Grafana:

- **Dashboard title** là tên hiển thị cho người dùng;
- **Folder** nhóm dashboard và có thể liên quan phân quyền;
- **Tags** giúp tìm kiếm/phân loại (ví dụ `observability`, `checkout`, `sre`);
- **Dashboard UID** là định danh bền vững dùng trong URL/provisioning/API;
- **Slug trong URL** thường thể hiện title dưới dạng dễ đọc nhưng không nên dùng làm khóa định danh.

Đổi title có thể khiến người đọc phải học lại tên, nhưng không nên đổi UID tùy tiện: liên kết/bookmark, API, provisioning và cross-dashboard links có thể dựa vào UID. Không giải quyết vấn đề đặt tên bằng cách tạo một dashboard mới có UID khác khi chỉ cần sửa title.

### 5.3. Tên trùng và thuật ngữ nội bộ

Tránh hai dashboard trong cùng phạm vi có cùng tên như `Service Overview`. Khi phải tách theo audience hoặc environment, đưa sự khác biệt vào title, folder hoặc tags theo quy ước. Tránh chỉ dùng mã dự án mà người trực mới không biết; nếu có codename, thêm tên hệ thống được công nhận.

### 5.4. Không nhồi metadata vào title

Tên như **“Prod – ap-southeast-1 – cluster-a – team-payments – checkout – v2.8 – requests – errors – latency – CPU – dashboard”** quá dài. Để môi trường/cụm/phiên bản ở variables, tags hoặc description nếu người dùng cần chuyển đổi; chỉ đưa một trường vào title khi nó giúp phân biệt dashboard hoặc thể hiện tính cố định.

## 6. Đặt tiêu đề cho metrics: đúng phép tính, đơn vị và thời gian

### 6.1. Counter, rate và increase

Metric counter tăng theo sự kiện như `http_requests_total`. Ba cách hỏi khác nhau:

| Dữ liệu từ query | Tiêu đề đúng nghĩa | Tiêu đề không phù hợp |
|---|---|---|
| Raw counter | Tổng counter HTTP requests tại thời điểm đo là bao nhiêu? | Requests/s |
| `rate(counter[5m])` | Tốc độ yêu cầu/giây trung bình theo cửa sổ 5 phút là bao nhiêu? | Tổng request trong 5 phút |
| `increase(counter[5m])` | Ước lượng có bao nhiêu yêu cầu trong 5 phút? | Requests/s |

`rate` là tốc độ trên một đơn vị thời gian; `increase` ước lượng mức tăng trong khoảng. Nếu title nói “tổng số request” nhưng query là `rate`, hãy sửa title hoặc query. Khi Prometheus counter reset, các hàm rate/increase xử lý theo ngữ nghĩa counter; không dùng phép trừ hai snapshot thô thay thế tùy tiện.

### 6.2. Tỷ lệ lỗi cần có mẫu số

“Lỗi bao nhiêu?” có thể là:

- **Số lỗi HTTP 5xx trong 5 phút**;
- **Tốc độ request 5xx mỗi giây**;
- **Tỷ lệ % request 5xx / tổng request**;
- **Số dòng log có level error**.

Đây là bốn đại lượng khác nhau. Một panel tên **“Tỷ lệ lỗi 5xx (%) là bao nhiêu?”** phải có query tính **tử số / mẫu số** theo cùng population, không chỉ đếm số HTTP 500 hay đếm log chứa chuỗi error.

Khi mẫu số bằng 0 vì không có traffic, cần hiển thị **No data/không có lưu lượng** theo semantics phù hợp, không biến thành 0% “khỏe mạnh” một cách mù quáng.

### 6.3. Thời gian phản hồi: mean, p95 hay p99?

Một panel `Latency` có thể lấy trung bình, p95, p99 hoặc max. Chúng khác nhau đáng kể:

- **Trung bình:** giá trị mean trên population;
- **p95:** ngưỡng mà khoảng 95% quan sát không vượt quá, theo phương pháp/nguồn histogram;
- **p99:** tail latency sâu hơn;
- **Max:** giá trị lớn nhất trong tập đo/cửa sổ;
- **Span duration:** thời gian một thao tác riêng lẻ, không phải latency SLI toàn dịch vụ.

Ví dụ câu hỏi **“p95 thời gian phản hồi checkout có vượt 500 ms không?”** chính xác hơn `Latency`, nếu query trả p95 và panel dùng threshold 500 ms hoặc biểu diễn tương đương theo đơn vị nguồn.

### 6.4. Đơn vị phải thống nhất giữa title và panel

| Đại lượng | Cách ghi khuyến nghị | Lưu ý |
|---|---|---|
| Error ratio | % yêu cầu 5xx | Phân biệt giá trị nguồn 0–1 với 0–100 |
| Request rate | yêu cầu/giây | Đừng ghi “yêu cầu” nếu là rate |
| Latency | ms hoặc s | Truy vấn histogram nhiều khi tính bằng seconds |
| CPU | cores hoặc % quota/limit | Cần rõ mẫu số nếu là CPU % |
| Memory | MiB/GiB hoặc bytes | Phân biệt working set, RSS, heap in-use |
| Log volume | dòng log/giây hoặc dòng log trong cửa sổ | Không coi là số request |
| Trace duration | ms hoặc s cho span/trace | Không coi là p95 request tự động |

Nếu panel đã có axis/field units rõ ràng, title không nhất thiết lặp lại đơn vị. Nhưng khi chia sẻ screenshot mà axis có thể bị cắt, một title có “ms”, “%” hoặc “yêu cầu/s” vẫn hữu ích.

### 6.5. Time range dashboard và rolling window khác nhau

Dashboard đang chọn “24 giờ gần nhất” không có nghĩa `rate(metric[5m])` là tốc độ trung bình 24 giờ: query trả các điểm được tính trên **cửa sổ 5 phút trượt** trong khoảng 24 giờ.

| Trường hợp | Tiêu đề/description cần giải thích |
|---|---|
| Time series với `rate(...[5m])` | Diễn biến tốc độ yêu cầu/giây; mỗi điểm dùng cửa sổ 5 phút |
| Stat Reduce Last từ Time series | Giá trị cửa sổ tính tại điểm dữ liệu gần nhất, không phải giá trị tức thời tuyệt đối |
| Stat Total từ cửa sổ 24 giờ | Cách tổng hợp toàn khoảng; nếu cộng samples rate có thể sai đơn vị |
| Instant query | Giá trị tại thời điểm query, có thể là aggregate/rolling theo biểu thức |
| Range query | Diễn biến trong khoảng được chọn |

Nếu title chỉ ghi “Hiện tại”, hỏi xem query có là instant, Reduce Last hay latest complete sample, và có độ trễ scrape/ingest không.

## 7. Ba ví dụ Prometheus: hỏi gì thì query phải đo đúng điều đó

Các metric/labels sau là **giả định**; khi áp dụng, phải kiểm tra instrumentation thực tế, tên metric, histogram type, labels và đơn vị. Ví dụ sử dụng label `service` và `environment`, không mặc định hệ thống nào cũng có chúng.

### 7.1. Tốc độ request của checkout

**Dashboard title:** Checkout – sức khỏe giao dịch.

**Panel title:** “Tốc độ yêu cầu/giây của checkout thay đổi thế nào?”

```promql
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
```

- Kết quả: yêu cầu/giây theo time series;
- Unit: requests/sec (nếu danh sách units hỗ trợ) hoặc rate phù hợp;
- Chú ý: `$__rate_interval` do Grafana chọn theo query resolution/scrape interval. Title không nên khẳng định “5 phút” cố định nếu cửa sổ thực do biến tự động quyết định;
- Description nên giải thích `rate` tính từ counter và cách chọn rate interval;
- Với nhiều service được chọn, `sum` gộp tất cả — title nói “checkout” chỉ còn đúng khi variable giới hạn checkout. Khi multi-service, đổi title thành “Tốc độ yêu cầu/giây của các service được chọn”.

### 7.2. Tỷ lệ HTTP 5xx

**Panel title:** “Bao nhiêu % yêu cầu của service đã chọn trả HTTP 5xx?”

```promql
100 *
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}",
    status_code=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
```

**Ý nghĩa:** tử số là rate của HTTP 5xx, mẫu số là rate của toàn bộ HTTP requests trong cùng service/environment và cửa sổ. Kết quả nhân 100 nên field unit dùng kiểu **Percent (0–100)**, không phải kiểu cần raw 0–1.

**Kiểm tra:** nếu metric có label `code` thay `status_code`, phải sửa query. Nếu mẫu số không có dữ liệu hoặc bằng 0, kết quả cần được diễn giải là không có traffic/không xác định thay vì mặc định 0%. Nếu chọn nhiều service, biểu thức cho tỷ lệ gộp có trọng số theo volume; không phải trung bình cộng các phần trăm của từng service.

### 7.3. p95 latency từ classic histogram

**Panel title:** “p95 thời gian phản hồi của service đã chọn có vượt 500 ms không?”

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval])
  )
)
```

Metric giả định là **classic histogram** với bucket boundaries `le`. Kết quả từ `_seconds_bucket` là **seconds**; cần chọn field unit seconds hoặc nhân 1000 để đổi sang milliseconds rồi đặt đúng unit. Nếu đặt threshold 500 trong panel mà raw đang là seconds, cảnh báo bị sai gấp 1000 lần. Query này là p95 gộp tất cả series sau `sum by (le)`, không chia theo route; title phải nhất quán với scope đó.

Nếu tổ chức dùng **native histograms** hoặc metric names khác, dùng biểu thức tương ứng và kiểm tra phiên bản Prometheus. Không sao chép công thức classic histogram vào dữ liệu không có bucket `le`.

### 7.4. Minh chứng query–title–unit

| Panel question | Query semantics | Visualization | Unit / ngưỡng |
|---|---|---|---|
| Yêu cầu/giây thay đổi thế nào? | `rate` counter | Time series | req/s |
| Tỷ lệ 5xx đang là bao nhiêu? | `100 * rate(5xx)/rate(all)` | Stat + Time series | % (0–100) |
| p95 có vượt 500 ms không? | `histogram_quantile` từ seconds | Time series + threshold | seconds/500ms tương đương |

Nếu một trong bốn cột không khớp, panel **chưa có tiêu đề đúng** dù biểu đồ vẫn vẽ được.

## 8. Đặt tiêu đề cho Logs trong Loki: dòng log khác request

### 8.1. Dòng log là sự kiện, không mặc định là giao dịch

Trong Loki, LogQL lọc stream labels, raw lines và parsed fields. Tiêu đề panel phải chỉ ra **đang hiển thị danh sách dòng log hay số lượng dòng log**.

- **Logs panel:** “Những log checkout nào chứa thông báo timeout?”
- **Metric từ logs:** “Có bao nhiêu dòng log checkout chứa timeout trong mỗi 5 phút?”
- **Metric rate từ logs:** “Tốc độ dòng log timeout/giây biến động thế nào?”

Tránh “Có bao nhiêu request timeout?” nếu chỉ đếm log lines, bởi một request có thể ghi nhiều dòng hoặc không ghi dòng nào.

### 8.2. Tìm các log timeout

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
  |= "timeout"
```

**Panel title:** “Những dòng log timeout của service đã chọn là gì?”

**Cần nêu trong description:** literal `timeout` phân biệt hoa/thường trong cấu hình mặc định; đây là tìm raw line, không tự lọc theo field `level`. Có thể cần regex/parser tùy format và mục tiêu.

### 8.3. Đếm các dòng log có field level error

```logql
sum(
  count_over_time(
    {service_name=~"${service:regex}", environment=~"${environment:regex}"}
      | json
      | level="error" [5m]
  )
)
```

**Panel title:** “Có bao nhiêu dòng log có level=error trong cửa sổ 5 phút?”

**Không đặt:** “Có bao nhiêu HTTP request lỗi?” vì metric này đếm log entries sau JSON parser, không đếm request. Nếu log producer ghi nhiều dòng cho một request hoặc sampling/drop logs, population thay đổi.

### 8.4. Dòng log và tỷ lệ lỗi không thể đổi tên cho nhau

Tỷ lệ HTTP 5xx cần có **tử số và mẫu số request** từ instrumentation. Không tạo một panel **“Tỷ lệ lỗi checkout”** với query chỉ có `count_over_time` log errors rồi dùng field unit Percent. Chọn đúng query hoặc đổi câu hỏi thành “Số dòng log lỗi”.

## 9. Đặt tiêu đề cho Traces trong Tempo: một trace hay tập traces?

### 9.1. Tracing trả lời đường đi của một lần thực thi

Trong Tempo/TraceQL, có thể tìm traces theo service/span attributes và duration. Một trace là một hành trình thực thi; một span là một thao tác. Vì vậy tiêu đề:

- **“Request checkout này bị chậm ở span nào?”** phù hợp Trace waterfall cho một trace ID cụ thể;
- **“Những trace checkout nào có span HTTP 5xx?”** phù hợp trang/tập kết quả tìm kiếm;
- **“Service nào là dependency của checkout?”** phù hợp Service Graph nếu đã sinh service graph data;
- **“p95 checkout đang là bao nhiêu?”** thường phù hợp metric histogram, không phải một trace đơn lẻ.

### 9.2. Truy vấn TraceQL minh họa

```traceql
{ resource.service.name = "checkout" }
```

Truy vấn trả về những traces phù hợp điều kiện search, không tự đảm bảo trace nào chậm. Nếu muốn mô tả traces chậm, thêm bộ lọc duration/status thích hợp **theo TraceQL version và semantics thực tế**, rồi kiểm tra kết quả.

**Panel/search title:** “Những trace nào có span thuộc checkout?”.

### 9.3. Trace waterfall và Service Graph

| Visualization | Title theo câu hỏi | Điều kiện để câu hỏi đúng |
|---|---|---|
| Trace view | Span nào chiếm thời gian của request này? | Truy vấn được một trace có parent–child/duration |
| Search results | Những trace checkout nào cần điều tra? | Query trả tập traces, có lọc service/time |
| Service Graph | Checkout đang gọi những service nào? | Graph processor/metrics-generator và data source cung cấp edges |
| Node Graph | Quan hệ node/edge của hệ thống ra sao? | Query trả đúng node/edge data frames |

Node Graph không tự suy ra dependency từ một bảng spans bất kỳ. Nếu chưa có Service Graph, title đừng hứa “Sơ đồ phụ thuộc trực tiếp” chỉ vì visualization được chọn là Node Graph.

### 9.4. Link sang Explore thay vì nhồi mọi câu hỏi vào panel

Nếu dashboard chưa hỗ trợ Trace visualization phù hợp, tạo panel metrics/logs với **Data link** dẫn tới Explore/Tempo Trace view để người trực xem một trace cụ thể. Title vẫn nói đúng câu hỏi panel trả lời; link phục vụ **bước tiếp theo**, không thay đổi nghĩa query nguồn.

## 10. Variables trong dashboard title và panel title

### 10.1. Khi nào nên hiển thị variable?

Một dashboard chọn động service/environment có thể giữ tên tổng quát **“Dịch vụ – sức khỏe yêu cầu”**, còn trên panel dùng:

**“Tỷ lệ HTTP 5xx của `$service` ở `$environment` là bao nhiêu?”**

Grafana hỗ trợ nội suy template variables trong **panel title** theo các phiên bản có tính năng tương ứng; **dashboard title nên giữ ổn định**, không dựa vào giả định tên dashboard luôn tự nội suy biến. Trong cấu hình panel, text title có thể dùng `$service` hoặc `${service}`; cần xem preview sau khi đổi selection để bảo đảm tên được hiển thị đúng.

Hãy dùng tên biến **đã khai báo đúng trong dashboard**; không mặc định biến `env` và `environment` là một.

### 10.2. Tránh ghi cứng một giá trị trái với variable

Nếu dashboard có variable `environment` chọn `staging` mà panel title vẫn là **“Checkout Production – lỗi 5xx”**, title gây nhầm. Có hai hướng:

1. Nếu panel phải cố định production, cố định query production và nêu rõ trong title/description;
2. Nếu panel theo variable, title/description nên nói “môi trường được chọn” hoặc nội suy variable.

### 10.3. Multi-value và All

Nếu variable `service` cho chọn nhiều service hoặc All, tiêu đề “checkout” có thể sai. Tránh đặt:

**“p95 checkout là bao nhiêu?”** trong khi query đang gộp checkout, payment và catalog.

Nên dùng:

- **“p95 của các service đang chọn là bao nhiêu?”** nếu query gộp;
- **“p95 theo từng service đang chọn là bao nhiêu?”** nếu query có `by(service)`;
- Hoặc đặt riêng title cho **repeated panels** theo từng service.

Regex interpolation trong query như `${service:regex}` xử lý nhiều giá trị; đó là **cú pháp của query**, không có nghĩa title nên hiển thị nguyên chuỗi regex cho người đọc. Kiểm tra All value để tránh hiển thị `.*` như tên service.

### 10.4. Repeated panels

Với repeated panel theo `service`, query thường áp dụng cho một giá trị variable được lặp; panel title có thể chứa giá trị service nếu Grafana nội suy đúng. Kiểm tra:

- Mỗi instance hiển thị service thực nào;
- Legend có nhầm label khác không;
- Các instance có cùng định nghĩa metric và unit không;
- Panel description còn chính xác khi service thay đổi không.

### 10.5. Title phải kiểm tra sau interpolation

Quy trình nhanh:

1. Chọn một service;
2. Chọn nhiều service;
3. Chọn All;
4. Chuyển environment;
5. Đổi time range;
6. Mở panel Inspect/Query inspector;
7. So title, legend và query thực.

Variable chỉ là cách lọc giao diện, **không phải ranh giới phân quyền**. Người xem có thể sửa URL/query nếu quyền cho phép; backend phải thực thi tenant/datasource permissions.

## 11. Legend, display name và title không nên làm một việc

### 11.1. Title đặt câu hỏi; legend cho biết từng series

Giả sử Time series chứa 5 đường request rate theo route.

- **Panel title:** “Route nào có tốc độ request/giây cao nhất?”
- **Legend:** `GET /checkout`, `POST /checkout`, `GET /cart`, …
- **Description:** Rate được tính từ HTTP request counter, cửa sổ do `$__rate_interval`.

Nếu title là `GET /checkout - POST /checkout - GET /cart - …`, nó trở nên dài và không rõ câu hỏi. Nếu legend là `Value`, người đọc không biết đường nào đại diện route nào.

### 11.2. Legend phải khớp labels còn lại sau query

Ví dụ PromQL:

```promql
sum by (route) (
  rate(http_requests_total{service="checkout"}[$__rate_interval])
)
```

Nếu metric có label `route`, legend có thể dùng `{{route}}` (Prometheus legend formatting) để phân biệt series. Nếu query đã `sum` bỏ `route`, không thể hiển thị route chính xác chỉ bằng cấu hình legend: nhãn đã bị aggregation loại bỏ.

### 11.3. Field override không thay đổi nghĩa query

Grafana `Display name`, `Unit`, `Decimals` và `Value mappings` có thể làm dữ liệu dễ đọc hơn nhưng không tự đổi giá trị thực.

Ví dụ query trả 0.0436 (ratio 0–1); nếu muốn hiển thị 4,36%, cần chọn unit percent cho miền 0–1 hoặc nhân 100 có chủ đích rồi chọn unit percent miền 0–100. Không được vừa nhân 100 vừa chọn đơn vị vốn nhân 100 lần nữa. Title “4,36% lỗi” chỉ đáng tin khi source, expression và display options nhất quán.

### 11.4. Chọn legend tối giản nhưng phân biệt được

| Query grouping | Legend phù hợp | Khi không phù hợp |
|---|---|---|
| `by(service)` | Tên service | Legend cố định “checkout” |
| `by(route)` | HTTP route | Legend “Request” cho mọi series |
| `by(pod)` | Pod rút gọn có nhận diện | Chỉ ghi “CPU” |
| `by(status_code)` | 200, 404, 503 | Legend “Status” không có value |
| Không có grouping | Có thể ẩn legend hoặc để tên đại lượng | Legend dài hơn cả title |

## 12. Panel description: nơi giải thích định nghĩa và giới hạn

Title ngắn không thể chứa tất cả chi tiết. **Panel description** là nơi bổ sung metadata cần thiết:

- Nguồn dữ liệu Prometheus/Loki/Tempo, tên metrics hoặc LogQL query concept;
- Công thức tính, tử số/mẫu số, quy tắc aggregation;
- Khoảng rolling window và timezone nếu cần;
- Đơn vị raw và đơn vị hiển thị;
- Giới hạn: sampling, scrape interval, log loss, histogram resolution;
- Ý nghĩa của thresholds và liên kết tới SLO/runbook;
- Hành động khuyến nghị khi panel bất thường.

Ví dụ:

**Panel title:** “Tỷ lệ yêu cầu HTTP 5xx có vượt 1% không?”

**Panel description:** “SLI 5xx (%) = 100 × rate(requests với status 5xx) / rate(tất cả HTTP requests), cùng service và môi trường. Cửa sổ rolling do `$__rate_interval`. Ngưỡng 1% là ngưỡng theo quy ước vận hành, không phải mục tiêu chung. Khi không có traffic, không diễn giải No data thành 0%.”

### 12.1. Đừng che giấu phần cốt lõi

Nếu title ghi **“CPU %”** còn description mới tiết lộ query trả **CPU cores**, description không sửa được title sai. Cần đổi title thành “CPU đang dùng bao nhiêu cores?” hoặc đổi query để thật sự tính % với mẫu số rõ ràng.

### 12.2. Mô tả dài không bù được tên khó hiểu

Title `Panel A3` buộc người đọc mở description mỗi lần. Hãy ưu tiên title giúp người đọc hiểu câu hỏi khi nhìn nhanh; description cho những lúc cần kiểm chứng sâu.

## 13. Giao diện giúp câu hỏi được trả lời nhanh

### 13.1. Thứ tự panel phản ánh thứ tự quyết định

Đặt panel **triệu chứng quan trọng** ở vùng đầu dashboard, sau đó đến phân rã theo service/route/pod, logs/traces và thông tin hành động. Người đọc thường quét từ trên xuống; một dashboard được sắp xếp ngẫu nhiên khiến câu hỏi và câu trả lời rời rạc.

### 13.2. Một panel – một câu hỏi chính

Panel chứa đồng thời CPU usage, 5xx rate, p95 latency và log errors với bốn đơn vị khác nhau rất khó đặt title rõ ràng. Nếu phải giải thích bằng tên dài như **“CPU, lỗi, latency và timeout log thay đổi thế nào?”**, cân nhắc chia thành nhiều panel.

### 13.3. Gần nhau để so sánh, không trộn khái niệm

Có thể đặt cặp panel:

- HTTP request rate / HTTP 5xx ratio;
- p95 latency / traffic;
- CPU cores / CPU quota ratio;
- Logs timeout / trace waterfall link.

Các panel liên quan giúp kiểm tra giả thuyết nhưng vẫn cần **tiêu đề riêng** vì metric và đơn vị khác nhau.

### 13.4. Độ dài title và khả năng đọc trên màn hình

Title quá dài có thể bị cắt trên ô panel nhỏ hoặc giao diện di động. Không có số ký tự tối ưu chung. Hãy dùng câu hỏi ngắn, ưu tiên đại lượng và đối tượng ở đầu, thử tại các kích thước panel, và đưa diễn giải chi tiết vào description.

Ví dụ rút gọn:

- Dài: **“Đối với mọi yêu cầu đến endpoint checkout từ các cụm sản xuất được chọn, p95 thời gian xử lý tính trên 5 phút có đang cao hơn giá trị mục tiêu 500 mili giây?”**
- Ngắn: **“p95 checkout có vượt 500 ms không?”** (khi service, environment và window đã rõ ở dashboard/description).

### 13.5. Đừng dựa duy nhất vào màu sắc

Nếu title chỉ nêu “Tình trạng” nhưng ô xanh/đỏ không có nhãn, người dùng khó phân biệt No data, bình thường và lỗi. Title rõ ràng, value mappings có text, thresholds được giải thích và legend giúp đáp ứng khả năng tiếp cận tốt hơn. Tránh dùng chỉ màu sắc để truyền thông tin.

## 14. Chất lượng ngôn ngữ và thuật ngữ

### 14.1. Một thuật ngữ cho một đại lượng

Trong một dashboard tiếng Việt, nên thống nhất:

| Khái niệm | Cách gọi khuyến nghị | Tránh dùng tùy hứng |
|---|---|---|
| Request rate | Tốc độ yêu cầu/giây | Tổng request (khi là rate) |
| HTTP error ratio | Tỷ lệ yêu cầu HTTP 5xx | Số lỗi, log lỗi (khi là %) |
| Latency p95 | p95 thời gian phản hồi | Latency (không phân vị) |
| CPU cores | Số lõi CPU sử dụng | CPU % |
| Memory working set | Dung lượng memory working set | Heap memory (nếu không phải heap) |
| Log entries | Dòng log | Request, giao dịch |
| Trace | Trace/lần thực thi được theo dõi | Log dòng, một request bắt buộc |
| Span | Span/thao tác trong trace | Tất cả traces |
| Profile CPU | Profile CPU/call stack CPU | Span duration |

Nếu đối tượng người đọc quen tiếng Anh, có thể giữ từ chuẩn như request, p95, span, trace, panel và đặt thuật ngữ tiếng Việt cạnh khi cần. Tránh dịch mỗi panel theo một kiểu gây khó so sánh.

### 14.2. Viết câu hỏi có khả năng kiểm chứng

Tốt:

- “Số pod không Ready trong namespace đã chọn là bao nhiêu?”
- “Tỷ lệ HTTP 5xx có vượt 1% không?”
- “Route nào có p95 lớn nhất?”
- “Log timeout nào xảy ra ngay trước alert?”

Chưa tốt:

- “Hệ thống có ổn không?” (khi panel chỉ có CPU usage);
- “Tại sao dịch vụ lỗi?” (khi panel chỉ đếm 5xx);
- “Có vấn đề gì?” (không định nghĩa vấn đề);
- “Thành phần nào bị hỏng?” (khi chỉ thấy một span dài).

Cần phân biệt **dấu hiệu** và **nguyên nhân**. Một panel có thể xác nhận “error ratio tăng”, nhưng thường không tự trả lời “vì sao”.

### 14.3. Câu hỏi đòi kết luận mà dữ liệu chưa hỗ trợ

Không đặt “Có phải bản deploy mới gây lỗi không?” cho một biểu đồ lỗi không có deployment annotation hoặc dữ liệu trước–sau. Thay bằng “Tỷ lệ 5xx thay đổi thế nào trước và sau deploy?” khi có mốc deploy, hoặc thêm dữ liệu để làm rõ giả thuyết.

## 15. Đặt tên có xét No data, loading và freshness

### 15.1. Không thấy dữ liệu không đồng nghĩa giá trị bằng 0

Một Stat title **“Tỷ lệ lỗi hiện tại”** với `No data` có thể nghĩa:

- Không có traffic;
- Datasource không truy cập được;
- Query filter quá chặt;
- Metrics chưa scrape hoặc log chưa ingest;
- Người xem không có quyền;
- Time range nằm ngoài retention.

Không tự đổi No data thành 0 nếu 0 làm người trực hiểu “không lỗi”. Title, description và trạng thái panel cần giúp phân biệt “không có lỗi” với “không có dữ liệu”.

### 15.2. Đừng gọi dữ liệu cũ là “hiện tại”

Scrape interval, query resolution, cache, ingest delay hoặc remote-write backlog có thể khiến điểm gần nhất đã cũ. Nếu panel được dùng để quyết định “hiện giờ có khỏe không?”, cần theo dõi **freshness**/last sample hoặc giới hạn tuổi dữ liệu. Có thể thêm một panel “Dữ liệu quan sát mới nhất cách hiện tại bao lâu?” nếu độ tươi là rủi ro lớn.

### 15.3. Đặt thời gian vào đúng chỗ

| Title | Bối cảnh cần xác minh |
|---|---|
| “Trong 5 phút qua có bao nhiêu log lỗi?” | Query thật sự đếm trong cửa sổ 5m |
| “p95 hôm nay có vượt mục tiêu không?” | “Hôm nay” theo timezone, time range và phép tính đã xác định |
| “Đã hồi phục sau deploy chưa?” | Có mốc deploy, before/after và thước đo hồi phục |
| “Yêu cầu/giây đang thay đổi thế nào?” | Query là time series với rolling rate |

Khi dashboard có time picker tùy ý, không ghi cứng “hôm nay” hoặc “24 giờ” trong title nếu panel không khóa override tương ứng.

## 16. Tên dashboard và panel trong JSON/provisioning

Dashboard được lưu dưới dạng JSON model/API. Các trường như `title`, `description`, `tags`, `uid` và `panels[].title` có vai trò khác nhau.

### 16.1. Ví dụ JSON tối giản mang tính minh họa

Đoạn sau chỉ minh họa **những trường liên quan tới cách đặt tên**, không phải một dashboard JSON hoàn chỉnh để import trực tiếp:

```json
{
  "uid": "checkout-sli-prod",
  "title": "Checkout – sức khỏe giao dịch – Production",
  "tags": ["checkout", "sre", "observability"],
  "description": "Theo dõi lưu lượng, tỷ lệ 5xx, độ trễ và liên kết logs/traces cho checkout production.",
  "panels": [
    {
      "id": 1,
      "title": "Bao nhiêu % yêu cầu checkout trả HTTP 5xx?",
      "description": "Tỷ lệ theo cùng service/môi trường; tử số HTTP 5xx, mẫu số toàn bộ HTTP requests."
    },
    {
      "id": 2,
      "title": "p95 checkout có vượt 500 ms không?",
      "description": "Classic histogram latency. Query raw seconds; threshold tương đương 0,5 s."
    }
  ]
}
```

Các trường cần có để Grafana render/import panel (gridPos, type, datasource, targets, fieldConfig...) được **lược bỏ có chủ đích**. Khi provisioning, hãy export mẫu từ Grafana version đang dùng, giữ nguyên UID và bổ sung cấu hình theo schema thực tế.

### 16.2. Đổi title không đồng nghĩa đổi định danh

Khi cải tiến tên từ `Checkout Dashboard` sang `Checkout – sức khỏe giao dịch`:

1. Xác nhận dashboard hiện tại và owner;
2. Sửa dashboard title/description/tags theo quy ước;
3. Giữ `uid` nếu đây vẫn là dashboard cũ;
4. Kiểm tra links từ nơi khác, alert dashboards và bookmark;
5. Chạy provisioning/test theo quy trình;
6. Thông báo thay đổi nếu nhóm trực đang dùng tên cũ.

### 16.3. Library panels và dashboard sao chép

Panel có thể được đưa vào library hoặc copy sang nhiều dashboard. Title không nên phụ thuộc vào row cha như `Mức sử dụng` nếu khi đứng riêng không còn rõ “mức sử dụng tài nguyên gì”. Với library panel, title càng cần tự mô tả đại lượng và điều kiện của query; tránh ghi cứng environment khi query nhận variable.

### 16.4. Phân quyền không nằm trong title

Tên chứa “Production” không bảo đảm viewer chỉ thấy production. Quyền được quyết định bởi Grafana roles/folder/data source và backend tenant authorization. Không dùng title/tag như cơ chế bảo vệ dữ liệu; cũng không đưa secrets, customer IDs, tokens hoặc PII vào title, description, tag hay share URL.

## 17. Những lỗi đặt tên thường gặp và cách sửa

| Lỗi | Tiêu đề chưa tốt | Vì sao sai | Cách viết lại |
|---|---|---|---|
| Quá chung | `CPU` | Không rõ pod hay node, cores hay % | “Pod nào đang dùng nhiều CPU cores nhất?” |
| Nhầm tốc độ với số lượng | `Số yêu cầu` | Query dùng `rate` | “Tốc độ yêu cầu/giây đang biến động thế nào?” |
| Nhầm log với request | `Số request lỗi` | Query là `count_over_time` của log lines | “Có bao nhiêu dòng log lỗi trong 5 phút?” |
| Bỏ phân vị | `Latency` | Query thật trả p95 | “p95 phản hồi checkout có vượt 500 ms không?” |
| Gọi số lõi là % | `CPU 85%` | Query trả 0.85 CPU cores | “CPU mỗi pod đang dùng bao nhiêu cores?” |
| Cứng thời gian | `Lỗi hôm nay` | Time picker có thể là Last 7d | “Lỗi 5xx biến động thế nào trong khoảng đã chọn?” |
| Ghi cứng môi trường | `Production Errors` | Variable có thể chọn staging | “Lỗi HTTP 5xx ở môi trường được chọn là bao nhiêu?” |
| Hứa nguyên nhân | `Tại sao checkout hỏng?` | Panel chỉ có error ratio | “Tỷ lệ lỗi checkout tăng đến mức nào?” |
| Sai kiểu kết quả | `Route nào chậm nhất?` | Query gộp mọi route | Giữ route trong aggregation rồi so p95 theo route |
| Legend không phân biệt | `Value` cho 10 services | Không biết đường nào của service nào | Legend theo `service` |
| Title trùng | `Overview` | Khó tìm trong Search | Thêm tên service và mục đích |
| Title quá dài | `Prod cluster-a checkout POST ...` | Bị cắt ở panel nhỏ | Giữ câu hỏi chính, để điều kiện vào description |
| Nói “hiện tại” với dữ liệu cũ | `Trạng thái hiện tại` | Điểm gần nhất cách 20 phút | “Giá trị gần nhất là bao nhiêu?” và kiểm tra freshness |
| Nhầm một trace với p95 | `p95 từ trace này` | Chỉ một request | “Span nào dài nhất trong trace này?” |
| Dựa vào màu | `Status`, ô đỏ/xanh | Không rõ điều kiện | “Có bao nhiêu pod không Ready?” + value mappings |
| Ngưỡng sai đơn vị | `p95 vượt 500 ms?` | Raw query đang seconds, threshold đặt 500 | Đổi ngưỡng thành 0.5 s hoặc chuyển query sang ms |

Nếu title mơ hồ, hãy **đọc query thật trước**. Sửa tên chỉ giúp người đọc khi nó mô tả chính xác dữ liệu; không sửa title để che một query sai.

## 18. Case study: cải tạo dashboard cho ca trực Checkout

Dashboard cũ tên `Prod` có các panel `Traffic`, `Errors`, `Latency`, `CPU`, `Logs`, `Traces`. Các panel có query khác nhau nhưng không có description. Người trực mở dashboard khi p95 tăng sau deploy và không biết nên xem panel nào trước.

Đề xuất đổi dashboard title thành **“Checkout – độ tin cậy và điều tra độ trễ”**. Nếu dashboard luôn khóa production trong query, có thể thêm “– Production”; nếu environment thay được bằng variable, giữ tên trung lập.

| Trình tự | Panel title theo câu hỏi | Dữ liệu cần có | Hành động |
|---|---|---|---|
| 1 | “Tốc độ request checkout/giây thay đổi thế nào?” | Prometheus request counter rate | Đối chiếu traffic |
| 2 | “Bao nhiêu % yêu cầu checkout trả HTTP 5xx?” | Rate 5xx chia rate toàn requests | So với alert/SLI |
| 3 | “p95 phản hồi checkout có vượt 500 ms?” | Histogram quantile, unit đúng | Xem thời điểm và route |
| 4 | “Route nào có p95 cao nhất?” | Quantile theo route | Khoanh vùng endpoint |
| 5 | “Pod checkout nào dùng CPU nhiều nhất?” | CPU cores theo pod | Kiểm tra throttling/quota |
| 6 | “Có những dòng log timeout nào?” | Loki raw/parsed log query | Lấy trace ID |
| 7 | “Span nào chiếm thời gian của request đang điều tra?” | Tempo trace waterfall | Mở span details |
| 8 | “Lỗi 5xx đã giảm sau triển khai chưa?” | Time series + deploy annotation | Kiểm chứng hồi phục |

Không phải mọi panel cần nằm cùng một hàng. Có thể đặt các hàng **“Tổng quan lỗi và lưu lượng”**, **“Latency và tài nguyên”**, **“Bằng chứng logs và traces”**, **“Thay đổi và hồi phục”**. Tên hàng giúp người dùng lần theo quy trình phát hiện → khoanh vùng → điều tra → xác minh.

### 18.1. So query với title

Nếu panel `Errors` hiện chỉ dùng `sum(rate(http_requests_total{status_code=~"5.."}[5m]))`, nó trả **lỗi 5xx/giây**, không phải phần trăm. Có hai cách hợp lệ:

1. Giữ query và đổi title thành “Tốc độ request HTTP 5xx/giây thay đổi thế nào?”;
2. Thêm mẫu số tổng HTTP requests, tính ratio cùng population và đổi title thành “Bao nhiêu % yêu cầu trả 5xx?”.

Nếu panel `CPU` dùng `rate(container_cpu_usage_seconds_total[5m])` theo pod, nó đo **cores sử dụng**. Không đặt title “CPU % quota” trừ khi đã tính tỷ lệ so với CPU quota/limit một cách có chủ đích và xử lý trường hợp không có quota.

Nếu panel `Logs` dùng `|= "timeout"`, đó là **danh sách raw log lines chứa literal**; không tự chứng minh timeout đã xảy ra trong HTTP request hoặc có đúng một log trên mỗi request.

### 18.2. Tên liên kết cho đúng hành động

Từ panel tỷ lệ 5xx, dùng link **“Mở log 5xx liên quan trong Explore”**; từ dòng log có trace ID dùng **“Mở trace của request này”**; từ trace có span profiling integration dùng **“Xem profile CPU của span”** nếu đã được cấu hình. Không gọi link là “Xem root cause chắc chắn” khi nguồn chỉ cung cấp thêm dữ kiện.

```mermaid
flowchart LR
    A[Prometheus<br/>Tỷ lệ 5xx / p95 tăng khi nào?]
    B[Loki<br/>Log lỗi nào liên quan?]
    C[Tempo<br/>Span nào chậm hoặc lỗi?]
    D[Pyroscope nếu có<br/>Call path nào dùng CPU?]
    E[Runbook<br/>Giả thuyết nào cần kiểm chứng?]
    A --> B --> C
    C --> D
    C --> E
    D --> E
```

## 19. Checklist nghiệm thu tên dashboard và panel

| Kiểm tra | Đạt khi |
|---|---|
| Dashboard title | Có service/domain và mục đích, dễ tìm kiếm |
| Panel title | Mỗi panel trả lời một câu hỏi rõ |
| Query semantics | Tên đúng với counter/rate/ratio/p95/count/trace |
| Đơn vị | Raw query và Unit/threshold không đổi sai miền |
| Thời gian | Rolling window khác dashboard range được giải thích |
| Grouping | Query còn labels cần để so sánh |
| Legend | Phân biệt service/route/pod/status theo series |
| Variables | Title đúng với Single, Multi-value, All và repeated panels |
| No data | Không ngụy trang thành “0 lỗi” hay “khỏe mạnh” |
| Freshness | Không gọi dữ liệu stale là “hiện tại” |
| Description | Có nguồn, công thức, giới hạn và cách đọc |
| Điều hướng | Data link nói rõ bước tiếp theo |
| Responsive | Không bị cắt mất thông tin cốt lõi |
| Quyền | Không lộ PII/secrets; link tuân thủ datasource permissions |
| Provisioning | Giữ UID khi chỉ đổi title, review JSON diff |

Thực hiện kiểm thử với ít nhất một người không tạo dashboard. Hỏi họ: “Panel này đo điều gì?”, “Số 2.5 là đơn vị gì?”, “Khi bất thường, mở đâu tiếp?”. Nếu không trả lời được mà phải xem query, cần cải thiện title/legend/description.

## 20. Bài thực hành: viết lại tên dashboard cũ

**Đầu vào giả định:** Dashboard `Prod` có variables `service`, `environment` và các panel:

```text
Traffic -> sum(rate(http_requests_total[5m]))
Errors  -> sum(rate(http_requests_total{status_code=~"5.."}[5m]))
Latency -> histogram_quantile(0.95, ...)
CPU     -> sum by(pod)(rate(container_cpu_usage_seconds_total[5m]))
Logs    -> Loki log lines containing "timeout"
Traces  -> Tempo Trace view for one trace ID
Status  -> Stat from pod readiness
```

**Nhiệm vụ:**

1. Chọn người đọc chính và mục tiêu sử dụng, đặt lại dashboard title.
2. Viết một đoạn dashboard description nêu các câu hỏi được trả lời.
3. Sắp xếp panel vào 3–4 rows theo hành trình điều tra.
4. Đổi cả bảy panel titles thành câu hỏi có thể kiểm chứng.
5. Chỉ ra vì sao `Errors` hiện là **request 5xx/s**, không phải tỷ lệ phần trăm.
6. Chỉ ra unit đúng của `CPU` và `Latency`, kiểm tra threshold 500 ms.
7. Viết một panel description cho 5xx và một cho p95, nêu công thức/nguồn.
8. Đặt tên legend cho panel CPU theo pod.
9. Chọn một data link từ metrics → Loki và một link Loki → Tempo.
10. Chạy kiểm tra với `service=checkout`, `service=payment` và Multi-value/All.
11. Đổi dashboard range từ Last 15m thành Last 7d; kiểm tra tiêu đề nào phải sửa.
12. Kiểm tra No data, quyền viewer, title khi panel nhỏ và UID khi provisioning.

### 20.1. Tiêu chí đánh giá

| Tiêu chí | Điểm |
|---|---:|
| Dashboard title đúng mục tiêu, dễ tìm | 15 |
| Cả bảy panel titles rõ câu hỏi | 25 |
| Đúng rate, ratio, quantile, cores, log/trace | 25 |
| Đúng variables, time range và legends | 15 |
| Description, links, khả năng điều tra | 10 |
| No data, quyền, provisioning và tính nhất quán | 10 |
| **Tổng** | **100** |

Mốc gợi ý đạt: **80/100** và không có lỗi nghiêm trọng khiến người xem hiểu nhầm đơn vị, loại tín hiệu hoặc mẫu số. Một dashboard đẹp nhưng gọi số dòng log là request errors không đạt yêu cầu này.

## 21. Câu hỏi tự kiểm tra

1. Dashboard title khác panel title ở phạm vi câu hỏi như thế nào?
2. Vì sao “CPU” không đủ rõ trong dashboard hạ tầng?
3. Có nên gọi `rate(http_requests_total[5m])` là “Số request 5 phút” không?
4. Muốn ghi “% HTTP 5xx”, query cần thêm gì ngoài số request lỗi?
5. p95 khác mean như thế nào khi đặt title?
6. Vì sao raw latency bằng seconds nhưng threshold 500 có thể sai?
7. `count_over_time` của Loki log entries có tự bằng số HTTP requests không?
8. Một trace ID có thể đại diện p95 toàn dịch vụ không?
9. Khi chọn Multi-value/All, title chứa “checkout” có thể sai thế nào?
10. Legend `Value` có phù hợp khi biểu đồ có 10 routes không?
11. Nếu query đã `sum` bỏ label `route`, sửa legend có khôi phục route không?
12. Time picker Last 24h có biến `rate(...[5m])` thành trung bình 24h không?
13. Vì sao No data không được xem như 0 lỗi?
14. Dashboard UID khác title và tags ở điểm nào?
15. Vì sao đổi query phải kiểm tra lại title, unit và description?
16. Tại sao không đặt “Root cause của lỗi” cho panel chỉ có error ratio?
17. Panel status chỉ tô đỏ có đủ để giải thích sự cố không?
18. Title quá dài nên giữ phần nào, chuyển phần nào sang description?
19. Link “Mở logs liên quan” chính xác hơn “Xem nguyên nhân chắc chắn” khi nào?
20. Vì sao tên “Production” không phải cơ chế phân quyền?

**Gợi ý:** (1) dashboard là mục đích chung, panel là một câu hỏi; (2) thiếu đối tượng/đơn vị; (3) không, rate là mỗi giây; (4) mẫu số tổng request; (5) phân vị khác trung bình; (6) cần 0,5 s hoặc đổi query sang ms; (7) không; (8) không; (9) đang truy vấn nhiều services; (10) không; (11) không; (12) không; (13) có thể mất dữ liệu/no traffic; (14) UID là định danh bền; (15) semantics có thể thay đổi; (16) chưa có bằng chứng nguyên nhân; (17) không; (18) giữ câu hỏi và đại lượng, chuyển chi tiết kỹ thuật; (19) khi log chưa đủ kết luận; (20) quyền thực thi ở Grafana/backend.

## 22. Ghi nhớ

**Đặt tên dashboard và tiêu đề panel theo câu hỏi rõ ràng** là một bước thiết kế observability, không chỉ là quy ước thẩm mỹ. Tên dashboard nêu **đối tượng, mục đích và phạm vi**; mỗi panel title hứa hẹn một **câu hỏi có thể trả lời từ query và visualization thực tế**. Trước khi đặt tên, xác định ai đọc, quyết định cần đưa ra, loại tín hiệu, phép tính, đơn vị, phạm vi và cửa sổ thời gian.

Với Prometheus, phân biệt counter/rate/increase, ratio có mẫu số, p95 với mean, CPU cores với %. Với Loki, phân biệt **dòng log** với **request**; với Tempo, phân biệt **một trace/span** với thống kê toàn bộ request. Dùng variables, legend và description để cung cấp ngữ cảnh mà không nhồi mọi chi tiết vào title. Cuối cùng, kiểm tra No data, freshness, transformations, quyền, data links và provisioning. Dashboard có tên tốt giúp người trực hiểu **đang hỏi gì, số liệu chứng minh điều gì và cần mở đâu để điều tra tiếp**.
