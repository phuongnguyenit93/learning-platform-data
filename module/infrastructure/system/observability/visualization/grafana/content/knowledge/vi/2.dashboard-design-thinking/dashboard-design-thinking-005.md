# Chuyển câu hỏi vận hành thành truy vấn và cách trình bày

## 1. Dashboard bắt đầu từ một quyết định, không bắt đầu từ biểu đồ

Trong vận hành hệ thống, một câu hỏi thường xuất hiện trước khi người kỹ sư mở Grafana: **“Người dùng có đang gặp sự cố không?”**, **“Vì sao thanh toán chậm?”**, **“Sự cố ảnh hưởng tới dịch vụ nào?”** hoặc **“Bản triển khai mới có làm tỷ lệ lỗi tăng không?”**.

Nếu bắt đầu bằng thao tác “thêm biểu đồ CPU, RAM, request count”, dashboard dễ trở thành một tập hợp hình ảnh đẹp nhưng khó đưa ra hành động. Cách tiếp cận hữu ích hơn là xác định **người xem cần quyết định điều gì**, rồi lần lượt chọn tín hiệu, định nghĩa phép đo, viết truy vấn và chọn cách hiển thị phù hợp.

Trong module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**, chúng ta thiết kế dashboard để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích. Grafana cung cấp panels, Explore, variables, transformations và liên kết tín hiệu để người vận hành đi từ một dấu hiệu bất thường tới dữ liệu chi tiết. Phân quyền và provisioning giúp duy trì các góc nhìn đó trong sử dụng thực tế.

Một dashboard tốt phải cho phép người xem trả lời được ba điều:

1. **Điều gì đang diễn ra?** Mức độ lỗi, chậm, quá tải hoặc thiếu dữ liệu có vượt mức chấp nhận được không?
2. **Ảnh hưởng ở đâu, từ lúc nào?** Dịch vụ, tuyến API, cụm, môi trường và khoảng thời gian nào liên quan?
3. **Nên làm gì tiếp?** Theo dõi, phân tích sâu trong Explore, xem log/trace, kiểm tra thay đổi gần đây hay chuyển xử lý cho nhóm phụ trách?

Ví dụ, câu “Hệ thống có ổn không?” quá rộng để biến trực tiếp thành truy vấn. Câu cụ thể hơn là: **“Trong 30 phút gần nhất, dịch vụ checkout ở production có tỷ lệ HTTP 5xx vượt 1% hoặc p95 latency vượt 800 ms trong khi lưu lượng vẫn bình thường không?”**. Phiên bản thứ hai đã xác định đối tượng, thời gian, chỉ số, ngưỡng minh họa và một cách diễn giải.

> **Nguyên tắc cốt lõi:** Mỗi panel cần gắn với một câu hỏi vận hành. Người xem nên hiểu panel đang đo điều gì, đơn vị nào, phạm vi nào và kết quả sẽ dẫn tới hành động gì.

## 2. Quy trình chuyển từ câu hỏi thành một panel có ích

Có thể dùng chuỗi thiết kế sau để tránh tình trạng có nhiều biểu đồ nhưng thiếu khả năng kết luận:

```mermaid
flowchart LR
    Q["Câu hỏi vận hành"] --> D["Quyết định hoặc hành động cần hỗ trợ"]
    D --> S["Tín hiệu và định nghĩa phép đo"]
    S --> G["Phạm vi, thời gian, nhãn nhóm"]
    G --> R["Truy vấn dữ liệu"]
    R --> V["Kiểu panel, đơn vị, ngưỡng"]
    V --> C["Đối chiếu và đường dẫn điều tra"]
    C --> Q
```

| Bước | Cần xác định | Ví dụ cho checkout |
| --- | --- | --- |
| **Câu hỏi** | Người trực ca muốn biết điều gì? | “Khách có đang gặp lỗi thanh toán?” |
| **Quyết định** | Kết quả có thể dẫn tới hành động gì? | Kiểm tra ngay khi tỷ lệ lỗi tăng đáng kể |
| **Tín hiệu** | Metrics, logs hay traces phù hợp nhất? | HTTP 5xx / tổng request từ metrics |
| **Phạm vi** | Dịch vụ, môi trường, route, thời gian nào? | `service=checkout`, `environment=prod`, 30 phút |
| **Truy vấn** | Dữ liệu nguồn cung cấp phép tính nào? | Tổng tốc độ 5xx chia tổng tốc độ yêu cầu |
| **Trình bày** | So sánh xu hướng hay đọc một giá trị tức thời? | Time series + stat hiện trạng, đơn vị % |
| **Điều tra tiếp** | Nếu bất thường thì mở gì? | Logs trong Loki, traces trong Tempo, dashboard phụ thuộc |

Các bước này tạo ra một **hợp đồng ngữ nghĩa**: panel phải có định nghĩa đo lường rõ ràng. Nếu panel tên “Tỷ lệ lỗi” nhưng thực tế hiển thị *số log chứa từ error mỗi phút*, đó là một phép đo khác với *tỷ lệ HTTP 5xx trên tổng request*. Tên gọi và phép tính phải thống nhất.

### 2.1. Phân loại câu hỏi để chọn tín hiệu

| Loại câu hỏi | Ví dụ | Tín hiệu khởi đầu | Trình bày ưu tiên |
| --- | --- | --- | --- |
| **Phát hiện** | “Lỗi có tăng bất thường không?” | Metrics: request rate, error rate, latency | Time series theo cùng khoảng thời gian |
| **Đo mức ảnh hưởng** | “Những route nào chịu ảnh hưởng?” | Metrics phân nhóm theo route, service | Bảng xếp hạng hoặc time series theo nhóm |
| **Định vị** | “Độ trễ tập trung ở bước nào?” | Trace và metrics của các phụ thuộc | Waterfall trace, biểu đồ phân nhóm |
| **Giải thích sự kiện** | “Có timeout gì trùng với thời điểm lỗi tăng?” | Logs và trace ID | Logs trong Explore hoặc bảng sự kiện |
| **Kiểm chứng thay đổi** | “Sau deploy có khác trước không?” | Metrics trước/sau, marker triển khai, logs | Time series với annotation và cùng điều kiện so sánh |
| **Năng lực xử lý** | “Hệ thống có gần quá tải không?” | In-flight requests, queue depth, CPU, connection pool | Gauge có ngữ cảnh, time series |

Không phải câu hỏi nào cũng được trả lời dứt khoát bằng một tín hiệu. Metrics thường phù hợp để **định lượng xu hướng và quy mô**; logs giúp thấy **sự kiện và thông điệp cụ thể**; traces cho biết **đường đi và thời lượng các bước của một yêu cầu**. Việc hai biểu đồ cùng tăng tại một thời điểm chưa đủ để kết luận quan hệ nhân quả.

### 2.2. Chốt phạm vi trước khi viết truy vấn

Một truy vấn có thể đúng cú pháp nhưng sai mục đích nếu thiếu phạm vi:

- **Đối tượng:** API, dịch vụ, luồng nghiệp vụ hay hạ tầng?
- **Môi trường:** production, staging hay development?
- **Khoảng thời gian:** 5 phút gần nhất để xử lý ngay hay 7 ngày để tìm xu hướng?
- **Nhóm so sánh:** tổng toàn dịch vụ hay tách theo route, instance, cluster?
- **Ngữ nghĩa lỗi:** HTTP 5xx, yêu cầu thất bại về nghiệp vụ hay lỗi phụ thuộc? Đây có thể là ba định nghĩa khác nhau.
- **Ngưỡng và tiêu chí hành động:** 1% error rate có nghĩa là gì với mức lưu lượng hiện tại, và ngưỡng đó đã được nhóm thống nhất chưa?

Nên ghi các thông tin này trong tiêu đề, mô tả panel hoặc phần thông tin dashboard thay vì để người xem suy đoán.

## 3. Ví dụ dữ liệu: một dịch vụ checkout có ba loại tín hiệu

Giả sử hệ thống bán hàng đã thu thập các tín hiệu sau:

| Nguồn | Dữ liệu minh họa | Những trường/nhãn quan trọng |
| --- | --- | --- |
| **Prometheus** | `http_server_requests_total` (counter) | `service`, `environment`, `route`, `status_code` |
| **Prometheus** | `http_server_request_duration_seconds_bucket` (classic histogram) | `service`, `environment`, `route`, `le` |
| **Prometheus** | `http_server_requests_in_flight` (gauge) | `service`, `environment`, `instance` |
| **Loki** | Log của ứng dụng checkout, có các lỗi `timeout` | Labels `service`, `environment`; các trường nội dung như `trace_id` |
| **Tempo** | Traces của một giao dịch đi qua checkout, payment, database | Thuộc tính span/resource, thời lượng, trace ID |

Đây là **mô hình dữ liệu giả định cho bài học**, không phải bộ metric tự động tồn tại trong mọi hệ thống. Tên metric và nhãn thay đổi theo framework, exporter và instrumentation; trước khi sao chép truy vấn, cần đối chiếu với dữ liệu thực tế bằng trình soạn truy vấn và Explore.

Các ví dụ sử dụng:

- Biến Grafana `$environment` là một giá trị (chẳng hạn `prod`).
- Biến `$service` có thể chọn nhiều dịch vụ; trong biểu thức PromQL/LogQL sử dụng bộ lọc regex `service=~"${service:regex}"` để hỗ trợ lựa chọn đó.
- Macro Grafana `$__rate_interval` chọn khoảng tính `rate()` thích hợp cho biểu đồ metrics Prometheus dựa trên cấu hình và độ phân giải hiện tại. Đổi khoảng thời gian dashboard có thể làm thay đổi cửa sổ tính tốc độ.

Các labels của metrics và logs cần được chuẩn hóa hoặc có quy tắc ánh xạ rõ ràng. Không nên giả định Loki luôn có nhãn `service` chỉ vì Prometheus có nhãn đó.

## 4. Câu hỏi → truy vấn PromQL → lựa chọn cách trình bày

### 4.1. “Checkout đang nhận bao nhiêu yêu cầu mỗi giây?”

`http_server_requests_total` là **counter**: giá trị thường tăng theo yêu cầu và có thể reset khi tiến trình khởi động lại. Muốn xem thông lượng (RPS), dùng tốc độ tăng theo thời gian:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

**Panel nên chọn:** time series, trục Y ghi **requests/s**. Khi xem nhiều dịch vụ, mỗi series đại diện một `service`. Một stat hiển thị giá trị hiện tại có thể bổ sung góc nhìn nhanh, nhưng không nên thay thế đường biểu diễn xu hướng.

**Cách đọc:** RPS giảm đột ngột có thể do traffic thật sự giảm, do upstream không gửi được yêu cầu hoặc do instrumentation bị mất dữ liệu. RPS tăng không tự chứng minh hệ thống quá tải; cần đối chiếu latency, lỗi và tài nguyên.

### 4.2. “Bao nhiêu phần trăm yêu cầu trả HTTP 5xx?”

Tỷ lệ lỗi cần **mẫu số** phù hợp. Nếu cả tử và mẫu đều là tốc độ yêu cầu theo cùng phạm vi và thời gian thì có thể tính:

```promql
100 *
sum by (service) (
  rate(
    http_server_requests_total{
      environment="$environment",
      service=~"${service:regex}",
      status_code=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_server_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

**Panel nên chọn:** time series với đơn vị **Percent (0–100)** vì phép tính đã nhân 100. Có thể thêm stat cho giá trị hiện tại và đường ngưỡng minh họa 1%, nhưng **ngưỡng thật phải xuất phát từ SLO hoặc tiêu chuẩn vận hành của dịch vụ**.

**Cần kiểm tra:** nếu không có traffic, mẫu số bằng 0; nếu không tồn tại series lỗi, kết quả có thể bị thiếu thay vì xuất hiện `0%`. Hãy xử lý trường hợp `No data` phù hợp với cách Prometheus ghi series; không tự ép thành “0% lỗi” khi dữ liệu nguồn đang mất. Nếu metric chỉ đếm một phần các request hoặc nhãn `status_code` không đầy đủ, tỷ lệ tính ra sẽ không đáng tin.

Lọc chỉ HTTP 5xx là **định nghĩa lỗi server trong ví dụ**. Một tổ chức có thể tính cả lỗi nghiệp vụ hoặc một tập mã phản hồi khác; định nghĩa cần được thống nhất trước khi tạo dashboard.

### 4.3. “Độ trễ của nhóm yêu cầu chậm nhất có tăng không?”

Độ trễ trung bình có thể che khuất trải nghiệm người dùng chậm. Phân vị **p95** được dùng để ước lượng giá trị mà khoảng 95% quan sát không vượt quá. Với **classic histogram** có metric `_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_server_request_duration_seconds_bucket{
        environment="$environment",
        service=~"${service:regex}"
      }[$__rate_interval]
    )
  )
)
```

**Panel nên chọn:** time series với đơn vị **seconds** nếu kết quả metric tính bằng giây, hoặc đặt đơn vị milliseconds sau khi chuyển đổi có chủ đích. Nếu đang đặt mục tiêu p95 không vượt 800 ms, hãy hiển thị ngưỡng nhất quán với đơn vị truy vấn: **0,8 giây**.

Điểm quan trọng: không lấy **trung bình của các giá trị p95 theo instance** để suy ra p95 toàn dịch vụ. Trong ví dụ histogram, cộng tốc độ các bucket theo `le` rồi mới tính phân vị bằng `histogram_quantile()`. Nếu hệ thống sử dụng **native histograms** hoặc loại metric khác, cú pháp và phép tổng hợp sẽ thay đổi.

Để xem tuyến nào chậm, dùng thêm nhãn `route` trong phép nhóm:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(
      http_server_request_duration_seconds_bucket{
        environment="$environment",
        service="checkout"
      }[$__rate_interval]
    )
  )
)
```

**Panel phụ phù hợp:** bảng các route theo độ trễ p95, hoặc time series chỉ cho vài route quan trọng. Cần lọc bớt các route có lưu lượng quá thấp vì phân vị trên ít quan sát có thể dao động mạnh.

### 4.4. “Dịch vụ có đang nghẽn không?”

Nếu ứng dụng phát ra gauge đếm số request đang xử lý:

```promql
sum by (service) (
  http_server_requests_in_flight{
    environment="$environment",
    service=~"${service:regex}"
  }
)
```

**Panel nên chọn:** time series hoặc stat kèm xu hướng. Đơn vị là **requests** (số yêu cầu đồng thời đang xử lý), không phải requests/s. Giá trị tăng cùng với p95 có thể gợi ý tắc nghẽn, nhưng vẫn phải kiểm tra các yếu tố như timeout, pool kết nối hoặc độ sâu hàng đợi.

Việc cộng gauge trên nhiều instance có ý nghĩa khi mỗi instance đếm các request của chính nó và không đếm trùng. Đừng mặc định có thể cộng mọi loại gauge hoặc gọi mọi giá trị cao là “quá tải”.

## 5. Câu hỏi điều tra → LogQL và TraceQL → cách xem phù hợp

Metrics thường cho thấy **quy mô và thời điểm**, nhưng để kiểm tra sự kiện cụ thể có thể phải chuyển sang logs hoặc traces.

### 5.1. “Ở khoảng lỗi tăng, checkout đang báo những timeout nào?”

Với Loki, nếu log đã được gắn đúng labels, có thể lọc dòng chứa `timeout`:

```logql
{environment="$environment", service=~"${service:regex}"}
  |= "timeout"
```

**Cách trình bày:** mở trong **Explore** để đọc từng dòng log theo thời gian, lọc trường chi tiết và giữ nguyên ngữ cảnh điều tra. Một logs panel trên dashboard có thể hữu ích cho trạng thái trực ca, nhưng không nên chiếm chỗ của các chỉ số tổng quan nếu người xem chỉ cần biết hệ thống đang khỏe hay suy giảm.

Nếu muốn quan sát **số lần xuất hiện thông điệp timeout trong mỗi cửa sổ 5 phút**:

```logql
sum by (service) (
  count_over_time(
    {environment="$environment", service=~"${service:regex}"}
      |= "timeout" [5m]
  )
)
```

Đây là **số log khớp bộ lọc**, không tự động là số request lỗi. Một request có thể sinh nhiều log hoặc không có log nào; lượng log cũng chịu ảnh hưởng bởi chính sách ghi và ingest.

### 5.2. “Một yêu cầu checkout chậm ở bước nào?”

Với Tempo và khả năng TraceQL tương ứng, ví dụ tìm traces có span của `checkout` kéo dài quá 500 ms:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

**Cách trình bày:** xem kết quả trong Explore, rồi mở **trace waterfall** để quan sát thứ tự spans, thời lượng, quan hệ cha/con và dịch vụ liên quan. Cần hiểu truy vấn này lọc trên các spans thỏa điều kiện; nó không phải phép tính p95 của toàn dịch vụ. Việc phân tích trace phụ thuộc instrumentation, sampling và mức độ đầy đủ của spans.

Nếu có `trace_id` trong logs và data link được cấu hình đúng, một dòng log timeout có thể dẫn thẳng tới trace tương ứng. Để đi từ metrics sang logs, liên kết có thể truyền nhãn dịch vụ, môi trường và khoảng thời gian. **Không có bảo đảm liên kết tự hoạt động** nếu nhãn, trace ID hoặc cấu hình nguồn dữ liệu chưa phù hợp.

### 5.3. Chọn panel theo dạng dữ liệu

| Muốn biết | Kiểu panel/góc nhìn nên chọn | Vì sao |
| --- | --- | --- |
| Xu hướng lỗi, latency, traffic | **Time series** | Nhìn thấy thời điểm bắt đầu và biến động |
| Giá trị hiện tại của một SLI | **Stat** | Quét nhanh trạng thái, nhưng cần kèm ngữ cảnh thời gian |
| Route hoặc instance nào nổi bật | **Table** | So sánh, sắp xếp và mở tới chi tiết |
| Phân bố và đuôi độ trễ khi có dữ liệu phù hợp | **Histogram/heatmap** | Cho thấy hình dạng phân bố thay vì chỉ trung bình |
| Các sự kiện lỗi cụ thể | **Logs/Explore** | Giữ timestamp và nội dung sự kiện |
| Đường đi một yêu cầu | **Trace waterfall/Explore** | Phân tích spans và phụ thuộc |

Chọn biểu đồ trước khi hiểu loại dữ liệu dễ dẫn đến sai nghĩa: ví dụ hiển thị một counter tích lũy bằng stat “số yêu cầu hiện tại” sẽ không diễn đạt traffic/giây; hiển thị tổng số timeout logs thành phần trăm mà thiếu tổng request cũng không diễn đạt error rate.

## 6. Thiết kế bố cục dashboard theo trình tự người dùng điều tra

Giả sử dashboard có tên **Checkout — Operational Overview**. Một bố cục phù hợp cho người trực ca có thể như sau:

```mermaid
flowchart TD
    A["Bộ lọc chung<br/>Environment · Service · Time range"]
    B["Tầng 1: Phát hiện<br/>RPS · Error rate · p95 latency · Saturation"]
    C["Tầng 2: Xác định phạm vi<br/>Top routes · Instance/cluster breakdown"]
    D["Tầng 3: Điều tra<br/>Timeout logs · Trace links · Dashboard phụ thuộc"]
    E["Hành động<br/>Mở Explore · Kiểm tra deploy · Phối hợp xử lý"]
    A --> B --> C --> D --> E
```

### 6.1. Tầng đầu: các chỉ số giúp nhận ra vấn đề

Đặt **request rate, error rate, p95 latency và saturation** ở khu vực dễ quan sát nhất. Những panel này nên:

- Dùng **cùng time range** và bộ lọc môi trường để tránh so sánh lệch phạm vi.
- Ghi rõ đơn vị: `requests/s`, `%`, `ms` hoặc `seconds`, `requests in flight`.
- Có tiêu đề nêu phạm vi, chẳng hạn “Checkout p95 latency — production”.
- Hiển thị xu hướng trước và trong thời điểm nghi ngờ sự cố; một số hiện tại không cho biết bất thường bắt đầu từ lúc nào.
- Dùng ngưỡng đã được thống nhất, không tự chọn màu đỏ hoặc xanh chỉ vì giá trị có vẻ lớn/nhỏ.

### 6.2. Tầng giữa: phân rã theo một chiều có ý nghĩa

Khi tổng error rate tăng, người điều tra thường hỏi “Tăng ở đâu?”. Phân rã theo **route**, **cluster**, **instance** hoặc **service** tùy câu hỏi. Mỗi lần nên ưu tiên một số nhãn có ý nghĩa thay vì chồng quá nhiều đường biểu diễn.

Ví dụ, hai route có thể có p95 gần nhau nhưng một route nhận 10.000 yêu cầu/phút, route còn lại chỉ nhận vài yêu cầu/phút. Bảng “Top slow routes” nên đi kèm lưu lượng và số mẫu quan sát, tránh kết luận ưu tiên xử lý chỉ dựa vào một phân vị thiếu ngữ cảnh.

Không nên dùng nhãn động như user ID, request ID hoặc URL thô chứa ID để tạo một series metrics riêng cho mỗi request; cardinality lớn có thể làm tăng tải lưu trữ và truy vấn. Với API, thường dùng **route đã chuẩn hóa** như `/orders/{id}` thay cho đường dẫn thô.

### 6.3. Tầng cuối: đường đi từ dấu hiệu đến bằng chứng

Một panel có ích cần có **điểm đến điều tra**:

- Từ “Error rate” mở Explore của Loki với service, environment và time range tương ứng.
- Từ bảng route chậm mở dashboard chi tiết của route hoặc truy vấn latency theo route.
- Từ log chứa trace ID mở trace trong Tempo, nếu dữ liệu và liên kết được cấu hình.
- Từ dấu hiệu tăng lỗi sau deploy xem annotation thay đổi phiên bản và so sánh các khoảng thời gian tương đương.

Data links và dashboard links có thể giữ lại biến và khoảng thời gian khi di chuyển giữa các góc nhìn. Kiểm tra liên kết bằng một trường hợp thật; **một liên kết mở đúng trang nhưng mất ngữ cảnh service hoặc time range vẫn chưa đáp ứng nhu cầu điều tra**.

## 7. Variables, transformations và lựa chọn phạm vi so sánh

### 7.1. Variables để tái sử dụng dashboard

Một dashboard cho nhiều dịch vụ có thể khai báo các biến như:

| Biến | Kiểu sử dụng | Tác động mong muốn |
| --- | --- | --- |
| `$environment` | Chọn một môi trường | Không lẫn dữ liệu production và staging |
| `$service` | Chọn một hoặc nhiều dịch vụ | So sánh dịch vụ hoặc tập trung vào checkout |
| `$cluster` | Chọn một cụm nếu có nhãn | Xác định lỗi theo khu vực triển khai |
| `$route` | Chọn route đã chuẩn hóa | Điều tra một tuyến có vấn đề |

Khi biến nhiều lựa chọn, cần dùng đúng phép so khớp trong truy vấn (chẳng hạn regex matcher trong PromQL/LogQL). Với lựa chọn “All”, phải kiểm tra giá trị nội suy và số lượng series trả về. Dashboard hiển thị được tất cả dịch vụ không có nghĩa nên vẽ hàng trăm đường trong cùng một panel.

**Variables không phải cơ chế phân quyền.** Ẩn lựa chọn production khỏi một dropdown không bảo đảm người dùng không thể truy vấn dữ liệu production. Quyền phải được thiết lập ở Grafana và, khi cần, tại data source.

### 7.2. Transformations để cải thiện cách đọc

Giả sử một bảng trả về các cột kỹ thuật khó hiểu. Có thể dùng transformations phù hợp để đổi tên trường, lọc cột, tổ chức thứ tự, tính trường dẫn xuất hoặc kết hợp kết quả trong khả năng hỗ trợ của phiên bản Grafana.

Ví dụ: bảng “Top routes” có các cột `route`, `rps`, `error_rate_pct` và `p95_seconds`. Có thể đổi nhãn hiển thị thành “Tuyến API”, “Yêu cầu/giây”, “Lỗi (%)” và “p95 (giây)”, rồi sắp xếp các tuyến theo tiêu chí điều tra.

Transformation là **bước xử lý kết quả để hiển thị**, không sửa dữ liệu ở Prometheus/Loki/Tempo. Nếu phép tính “tỷ lệ lỗi” được định nghĩa sai ở truy vấn, việc đổi màu hay đổi tên cột sẽ không sửa được lỗi ngữ nghĩa. Với phép tổng hợp có ảnh hưởng lớn, thường nên thực hiện rõ ràng ở truy vấn nguồn và kiểm chứng các đơn vị đầu ra.

## 8. Tình huống mẫu: từ câu hỏi “Checkout chậm” tới quyết định xử lý

Tình huống dưới đây là **giả định để thực hành**, không mô tả một sự cố đã xảy ra.

**Bối cảnh:** 14:10, bộ phận hỗ trợ báo nhiều người dùng thanh toán chậm. Nhóm vận hành mở dashboard, chọn `environment=prod`, `service=checkout` và time range 13:40–14:15.

| Quan sát | Dữ liệu cần kiểm tra | Diễn giải thận trọng | Bước tiếp theo |
| --- | --- | --- | --- |
| p95 tăng từ khoảng 300 ms lên 1,2 s | Panel latency p95 | Một phần đuôi độ trễ xấu đi | So với RPS, error rate và route |
| RPS gần như ổn định | Panel requests/s | Khó giải thích chỉ bằng tăng đột ngột của traffic | Kiểm tra phụ thuộc và saturation |
| Tỷ lệ 5xx tăng lên 2,5% | Panel error rate | Có lỗi server cùng thời điểm | Tách theo route hoặc service |
| Route `POST /checkout` có lỗi tập trung | Bảng breakdown | Phạm vi ảnh hưởng đã hẹp hơn | Mở logs checkout/payment |
| Log xuất hiện `payment upstream timeout` | Loki trong Explore | Có sự kiện timeout liên quan | Theo trace ID tới Tempo |
| Một số traces có span gọi payment kéo dài | Tempo trace waterfall | Một số yêu cầu chậm khi tương tác payment | Đối chiếu thêm metrics, logs và tình trạng payment |

Kết luận hợp lý ở bước này: **checkout bị suy giảm rõ ràng trong khoảng xem xét, và phụ thuộc payment là một hướng điều tra có bằng chứng**. Chưa đủ bằng chứng để khẳng định nguyên nhân gốc là database, mạng hoặc bản deploy mới. Cần kiểm chứng bằng telemetry của payment, thời điểm thay đổi hệ thống và nhiều quan sát đại diện.

Để mỗi lần trực ca không phải tái tạo truy vấn, có thể cải thiện dashboard bằng cách thêm breakdown theo route, liên kết tới Loki và một mục hướng dẫn ngắn “Khi p95 và error rate cùng tăng, bắt đầu kiểm tra những đâu?”. Đây là cách biến câu hỏi vận hành lặp lại thành giao diện hữu dụng.

## 9. Các lỗi thiết kế thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Panel tên “Hệ thống khỏe” nhưng chỉ vẽ CPU | CPU thấp không bảo đảm người dùng không lỗi | Ưu tiên các chỉ số phía người dùng: traffic, errors, latency |
| Hiển thị tổng counter như tốc độ | Dễ hiểu sai biến động theo thời gian | Dùng `rate()` hoặc phép tính thích hợp với kiểu metric |
| “Error rate” thực chất là số log chứa chữ `error` | Nhầm số thông điệp với tỷ lệ request thất bại | Xác định tử số, mẫu số và nguồn đếm |
| Cộng hoặc trung bình trực tiếp các p95 | Phân vị tổng hợp sai ý nghĩa | Tính từ histogram/observations phù hợp ở phạm vi mong muốn |
| Trục Y không có đơn vị hoặc đơn vị không khớp | 0,8 s có thể bị đọc nhầm là 0,8 ms | Gắn đơn vị và thống nhất chuyển đổi |
| Thấy `No data` và tự động diễn giải là “0 lỗi” | Che giấu exporter hoặc data source ngừng gửi | Kiểm tra trạng thái nguồn, traffic và sự tồn tại series |
| Mọi route/instance chung một biểu đồ dày đặc | Khó phân biệt xu hướng cần xử lý | Chọn top-N có ngữ cảnh, tách nhóm hoặc dùng bảng |
| Chỉ so sánh các panel có time range khác nhau | Quan hệ theo thời gian bị hiểu sai | Đồng bộ bộ lọc và mốc thời gian |
| Links sang Explore làm mất môi trường/dịch vụ | Mất ngữ cảnh, tăng thời gian điều tra | Truyền hoặc ánh xạ biến và mốc thời gian phù hợp |
| Ngưỡng đỏ được chọn tùy cảm tính | Cảnh báo nhiễu và mất niềm tin | Thống nhất SLI/SLO, độ dài cửa sổ và điều kiện đánh giá |

Một lưu ý thêm: biểu đồ dùng `rate()` phải có đủ mẫu trong cửa sổ quan sát. Nếu cửa sổ quá ngắn so với chu kỳ scrape, dữ liệu dễ gián đoạn hoặc nhiễu; nếu quá dài, một đợt sự cố ngắn có thể bị làm mờ. Macro `$__rate_interval` hỗ trợ chọn khoảng tính phù hợp với biểu đồ, nhưng vẫn cần hiểu thời gian phản ứng mong muốn của người trực ca.

## 10. Kiểm tra tính đúng đắn trước khi chia sẻ dashboard

Không cần có nhiều panel mới gọi là hoàn thiện. Một dashboard đầu tiên có thể được tự rà soát bằng các câu hỏi cụ thể:

1. **Mục đích:** Một người chưa viết dashboard có thể đọc tiêu đề và biết nó hỗ trợ quyết định nào không?
2. **Định nghĩa:** Với mọi tỷ lệ, đã rõ tử số, mẫu số, đơn vị và phạm vi lọc chưa?
3. **Nguồn dữ liệu:** Metrics/logs/traces có tồn tại thật với tên và nhãn đang dùng không?
4. **Truy vấn:** Giá trị trên panel có khớp khi thử lại trong Explore tại cùng thời điểm và cùng bộ lọc không?
5. **Trường hợp biên:** Khi traffic bằng 0, service ngừng xuất dữ liệu hoặc chỉ có vài request, giao diện có dễ bị hiểu sai không?
6. **Hiển thị:** Time series có thể hiện xu hướng, bảng có được sắp xếp theo câu hỏi cần trả lời, màu và đơn vị có nhất quán không?
7. **Điều tra:** Từ một panel bất thường, người xem có mở được logs/traces theo đúng dịch vụ và khoảng thời gian không?
8. **Chia sẻ và vận hành:** Người cần xem có quyền phù hợp; dashboard/data source có thể được quản lý và tái tạo theo quy trình provisioning không?

Đừng dùng quyền sửa dashboard để thay thế quyền truy cập dữ liệu nguồn. Nếu dashboard được chia sẻ cho nhiều nhóm, cần xem xét cơ chế phân quyền, khả năng truy cập data source và thông tin nhạy cảm có thể lộ qua labels hoặc logs. Việc đưa cấu hình dashboard vào provisioning hoặc quản lý phiên bản cũng giúp tránh mỗi môi trường có một định nghĩa chỉ số khác nhau.

## 11. Bài thực hành tư duy: thiết kế bốn panel đầu tiên

Giả sử bạn được giao một dashboard tối thiểu cho **API checkout**. Yêu cầu vận hành là: “Trong vòng 5 phút, người trực ca cần biết checkout có suy giảm không, ảnh hưởng ở đâu và nên mở dữ liệu nào để điều tra”.

Một thiết kế khởi đầu có thể là:

| Thứ tự | Panel | Câu hỏi cụ thể | Truy vấn / nguồn | Hành động khi bất thường |
| --- | --- | --- | --- | --- |
| 1 | **Checkout requests/s** | “Lưu lượng có thay đổi mạnh không?” | PromQL `rate(requests_total)` | Kiểm tra thay đổi traffic, upstream, exporter |
| 2 | **Checkout HTTP 5xx (%)** | “Có bao nhiêu request thất bại ở server?” | PromQL tốc độ 5xx / tổng tốc độ | Mở breakdown theo route, xem Loki |
| 3 | **Checkout latency p95** | “Nhóm request chậm có nghiêm trọng hơn không?” | PromQL `histogram_quantile()` | Mở route chậm và trace tương ứng |
| 4 | **Checkout requests in flight** | “Có dấu hiệu ùn yêu cầu đang xử lý không?” | Gauge từ Prometheus | So với queue, pool, latency và phụ thuộc |

Sau khi có bốn panel, thêm biến môi trường, dịch vụ và đường dẫn sang Explore. Khi vận hành thực tế cho thấy cần phân tích route nào lỗi hoặc phụ thuộc nào chậm, bổ sung một bảng breakdown có chọn lọc. Với mỗi bổ sung, hãy trả lời câu hỏi “Panel này khiến người trực ca **ra quyết định nhanh và đúng hơn ở đâu?**”.

## 12. Ghi nhớ phương pháp

Tư duy thiết kế dashboard Grafana là **chuyển câu hỏi vận hành thành định nghĩa đo lường, truy vấn có phạm vi rõ ràng và cách trình bày dẫn tới hành động**. Metrics trong Prometheus giúp phát hiện, so sánh và lượng hóa; logs trong Loki giúp kiểm tra sự kiện; traces trong Tempo giúp phân tích đường đi của yêu cầu. Grafana nối các góc nhìn qua panels, Explore, variables, transformations và data links.

Trước khi thêm một panel, hãy tự hỏi: **“Khi nhìn vào kết quả, người trực ca có biết điều gì đang xảy ra, bằng chứng có đáng tin và bước điều tra tiếp theo là gì không?”**. Nếu câu trả lời chưa rõ, hãy chỉnh lại câu hỏi và phép đo trước khi chỉnh màu sắc hoặc bố cục.
