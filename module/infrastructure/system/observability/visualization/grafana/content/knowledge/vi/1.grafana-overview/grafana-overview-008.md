# Kiến thức đầu vào và lộ trình từ panel đầu tiên đến dashboard hoàn chỉnh

> **Chương:** Tổng quan Grafana  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Mục tiêu:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một dashboard hữu ích không chỉ có nhiều biểu đồ: nó phải giúp người trực ca trả lời nhanh **hệ thống có vấn đề gì, bắt đầu từ khi nào, ảnh hưởng dịch vụ nào và cần điều tra tiếp ở đâu**. Bài này xây dựng lộ trình từ việc hiểu dữ liệu đầu vào, tạo panel đầu tiên, ghép các panel thành dashboard, đến kiểm tra khả năng vận hành và chia sẻ an toàn.

**Kết quả mong đợi:** Sau bài học, người học có thể giải thích luồng dữ liệu vào Grafana, tạo và kiểm tra một panel Prometheus, thiết kế dashboard có bộ lọc và các đường đi từ metrics sang logs/traces, rồi mô tả cách quản lý quyền và cấu hình dashboard dưới dạng mã.

## 1. Hiểu đúng vai trò của Grafana

Grafana là lớp **truy vấn, hiển thị và điều hướng điều tra**. Nó quản lý cấu hình data source, dashboard, panel và các thành phần liên quan; dữ liệu quan sát chi tiết thường nằm trong các hệ thống chuyên trách:

| Tín hiệu | Câu hỏi chính | Nguồn ví dụ | Dạng dữ liệu thường gặp |
|---|---|---|---|
| **Metrics** | Hệ thống biến động như thế nào theo thời gian? | Prometheus | Chuỗi thời gian có tên metric, timestamp, giá trị, nhãn |
| **Logs** | Ứng dụng đã ghi lại sự kiện cụ thể nào? | Loki | Dòng log có thời gian, nhãn và nội dung |
| **Traces** | Một yêu cầu đã đi qua các dịch vụ và các bước nào? | Tempo | Trace gồm nhiều span có quan hệ cha–con, thời lượng, thuộc tính |

Một luồng quan sát điển hình:

~~~mermaid
flowchart LR
    A["Ứng dụng và hạ tầng"] --> B["Metrics / exporter"]
    A --> C["Logs / collector"]
    A --> D["Traces / OpenTelemetry"]
    B --> E["Prometheus"]
    C --> F["Loki"]
    D --> G["Tempo"]
    E --> H["Grafana: Explore và dashboards"]
    F --> H
    G --> H
    H --> I["Phát hiện → khoanh vùng → điều tra"]
~~~

**Phân biệt quan trọng:** Grafana không tự tạo ra metrics, logs hay traces cho ứng dụng. Một dashboard đẹp vẫn có thể trống hoặc sai nếu ứng dụng chưa phát tín hiệu, collector gặp lỗi, nhãn không nhất quán hoặc người dùng chọn sai khoảng thời gian.

### Các khái niệm cần biết trước khi chạm vào panel

- **Data source:** cấu hình kết nối Grafana tới nơi có dữ liệu, ví dụ Prometheus, Loki hoặc Tempo. Một dashboard có thể dùng nhiều data source.
- **Explore:** nơi thử truy vấn, kiểm tra mẫu dữ liệu và chuyển qua các tín hiệu trước khi cố định cách hiển thị trong dashboard.
- **Query:** câu hỏi gửi tới data source. Prometheus thường dùng PromQL; Loki dùng LogQL; Tempo hỗ trợ tìm kiếm trace và TraceQL khi tương thích phiên bản.
- **Panel:** một đơn vị hiển thị, gồm truy vấn, loại biểu đồ và các tùy chọn trình bày. Nhiều panel tạo nên dashboard.
- **Dashboard:** tập hợp các panel cùng bối cảnh điều tra, khoảng thời gian, biến lọc, liên kết và cách bố trí.
- **Variable:** giá trị đầu vào người xem chọn để dùng lại trong truy vấn hoặc liên kết, ví dụ `$service`, `$env`. Variable phục vụ tương tác; **không phải cơ chế phân quyền**.
- **Transformation:** bước xử lý kết quả sau khi truy vấn, ví dụ đổi tên cột, giảm nhiều điểm thành một giá trị, ghép bảng hoặc tổ chức lại trường dữ liệu.
- **Data link / dashboard link:** đường dẫn từ một điểm dữ liệu hoặc dashboard tới một màn hình khác, dùng để tiếp tục điều tra đúng ngữ cảnh.

## 2. Kiến thức và môi trường đầu vào

Không cần thành thạo toàn bộ hệ observability trước khi bắt đầu. Tuy nhiên, người học nên đạt được các yêu cầu tối thiểu dưới đây:

| Mảng | Cần hiểu hoặc thực hiện được | Vì sao cần |
|---|---|---|
| Hệ thống | Phân biệt ứng dụng, service, instance, môi trường `dev/staging/prod` | Biết phạm vi tín hiệu và không nhầm nhiều instance thành một dịch vụ |
| Thời gian | Hiểu khoảng xem (time range), múi giờ, độ phân giải | Tránh kết luận “không có sự cố” chỉ vì xem sai thời điểm |
| Metrics | Biết **counter**, **gauge**, **histogram** và ý nghĩa các nhãn | Chọn phép tính đúng cho lưu lượng, tỷ lệ lỗi, độ trễ |
| PromQL | Biết bộ lọc nhãn, `rate()`, `sum()`, `sum by (...)` | Đọc và sửa được truy vấn của panel |
| Logs | Đọc timestamp, cấp độ log, thông điệp và correlation/trace ID | Lần từ spike trên metric sang sự kiện cụ thể |
| Traces | Hiểu trace ID, span, thời lượng, service name | Khoanh vùng bước chậm hoặc lỗi trong một request |
| Grafana | Có quyền xem data source, dùng Explore và quyền tạo/sửa dashboard ở nơi thực hành | Thao tác được từ truy vấn tới lưu dashboard |

### Chuẩn bị bài thực hành

Ví dụ xuyên suốt là một dịch vụ giả định tên **`checkout`**. Trong thực tế, hãy thay tên metric, nhãn và dịch vụ bằng dữ liệu có thật ở hệ thống của bạn.

1. Có một Grafana instance truy cập được và ít nhất **một data source Prometheus tương thích** trả về dữ liệu. Nếu học thêm logs/traces, chuẩn bị Loki và Tempo cùng dữ liệu tương ứng.
2. Kiểm tra một truy vấn tối thiểu như `up` trong **Explore → Prometheus**. Với Prometheus, metric `up` cho biết target scrape thành công (`1`) hay không (`0`); bản thân `up` không phải thước đo toàn bộ sức khỏe ứng dụng.
3. Nếu có thể, chuẩn bị các metric ví dụ `http_requests_total` (counter, nhãn `service` và `status`) và `http_request_duration_seconds_bucket` (các bucket của classic histogram). Những tên này **không có sẵn trong mọi ứng dụng**; chúng là hợp đồng dữ liệu của bài tập.
4. Thống nhất nhãn `service="checkout"` và, khi có nhiều môi trường, `env="staging"` trên metrics/logs nếu pipeline cho phép. Với traces, thống nhất thuộc tính service name của tài nguyên và truyền trace ID vào logs để liên kết.
5. Dùng dữ liệu thử nghiệm hoặc môi trường có quyền thích hợp. Không đặt token, mật khẩu, cookie hoặc thông tin cá nhân trong truy vấn, URL chia sẻ hay JSON dashboard.

Nếu chưa có metrics HTTP như trên, vẫn có thể làm panel đầu tiên với `up` rồi thay thế bằng metric nghiệp vụ khi nguồn dữ liệu đã sẵn sàng. Không nên dựng biểu đồ giả với ý nghĩa “lưu lượng” từ một metric không thể hiện lưu lượng.

## 3. Lộ trình tổng thể: từ câu hỏi điều tra tới dashboard

~~~mermaid
flowchart TD
    A["1. Xác định câu hỏi và nguồn dữ liệu"] --> B["2. Thử query trong Explore"]
    B --> C["3. Tạo một panel đáng tin cậy"]
    C --> D["4. Ghép thành dashboard theo luồng điều tra"]
    D --> E["5. Thêm variables, links và transformations"]
    E --> F["6. Kiểm tra dữ liệu, quyền và hiệu năng"]
    F --> G["7. Chia sẻ, version hóa và provisioning"]
~~~

Lộ trình này là thứ tự phụ thuộc: chỉ trang trí panel sau khi truy vấn có ý nghĩa, chỉ đặt ngưỡng sau khi hiểu đơn vị đo và phân phối dữ liệu, chỉ chia sẻ dashboard sau khi đã kiểm tra nguồn dữ liệu và phạm vi truy cập.

## 4. Tạo panel đầu tiên: request rate của dịch vụ

Giả sử `http_requests_total` là **counter** tăng mỗi khi dịch vụ nhận một HTTP request và có nhãn `service`. Ta muốn biết mỗi giây có bao nhiêu request.

### Bước A — Kiểm chứng bằng Explore

Mở **Explore**, chọn data source Prometheus, đặt khoảng thời gian có hoạt động của ứng dụng và chạy:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Ý nghĩa truy vấn:

- `http_requests_total{service="checkout"}` chọn chuỗi thời gian thuộc dịch vụ checkout.
- `rate(...[5m])` ước tính tốc độ tăng trung bình mỗi giây từ counter trong cửa sổ 5 phút, xử lý các lần reset counter theo cơ chế PromQL.
- `sum(...)` cộng tốc độ của các instance và các nhãn còn lại để có tổng request/giây.

Nếu màn hình báo **No data**, hãy kiểm tra data source, time range, tên metric, nhãn và dữ liệu scrape trước khi điều chỉnh hình thức panel. **No data** khác giá trị **0**: không có mẫu để tính khác với đã quan sát được lưu lượng bằng 0.

### Bước B — Tạo panel

Trong giao diện Grafana, tạo dashboard mới rồi thêm visualization/panel (tên mục menu có thể thay đổi theo phiên bản). Chọn data source Prometheus, nhập truy vấn đã kiểm chứng, chọn visualization **Time series** và đặt:

| Thuộc tính | Cấu hình gợi ý | Lý do |
|---|---|---|
| Tiêu đề | `Checkout · Request rate` | Nêu rõ dịch vụ và chỉ số |
| Đơn vị (Unit) | Requests/sec hoặc ops/sec phù hợp | Đọc đúng đại lượng thay vì số trần |
| Trục Y | Tối thiểu 0 cho request rate | Không tạo cảm giác mức độ biến động lớn hơn thực tế |
| Legend | Tên chuỗi rõ nghĩa; một chuỗi tổng có thể không cần legend | Tránh rối |
| Time range | Theo dashboard, ví dụ 1 giờ gần nhất | Đồng bộ điều tra giữa các panel |
| Mô tả | “Tổng tốc độ HTTP requests của checkout, tính từ counter trong 5 phút” | Người sau hiểu phép tính và phạm vi |

Lưu dashboard trong folder phù hợp, đặt tên có chủ đích như **`Checkout · Service health`**. Khi đã có một panel đúng, hãy tự trả lời: “Đại lượng này là tổng hay từng instance? Đơn vị là gì? Vì sao dùng rate thay vì counter thô?”

### Bước C — Chọn kiểu panel theo câu hỏi

| Câu hỏi | Visualization gợi ý | Lưu ý |
|---|---|---|
| “Xu hướng biến động khi nào?” | Time series | Giữ trục thời gian và so được với sự kiện |
| “Giá trị hiện tại là bao nhiêu?” | Stat | Chọn rõ cách reduce: last non-null, mean, max... |
| “Dịch vụ nào có lỗi nhiều nhất?” | Bar chart hoặc table | Chỉ nhóm theo các nhãn cần cho quyết định |
| “Những dòng log nào liên quan?” | Logs trong Explore/panel phù hợp | Hiển thị timestamp, nhãn và nội dung |
| “Request này chậm ở bước nào?” | Trace view trong Explore | Cần trace và span có tương quan |

**Sai lầm phổ biến:** Dùng Stat với lựa chọn `max` mà lại gắn nhãn “hiện tại”; thực chất đó là đỉnh trong cửa sổ được xem. Mỗi panel phải có cách tổng hợp phù hợp câu hỏi.

## 5. Xây dựng bộ panel có ích để phân tích sự cố

Một dashboard sức khỏe dịch vụ nên gắn với các tín hiệu gần mô hình **RED**: Rate (lưu lượng), Errors (lỗi), Duration (độ trễ). Có thể mở rộng bằng resource saturation nếu có CPU, memory, queue, connection pool...

### 5.1. Lưu lượng (Rate)

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Hiển thị dạng Time series, đơn vị requests/second. Nếu muốn so sánh theo mã phản hồi:

~~~promql
sum by (status) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Các biểu đồ theo `status` hữu ích khi dịch vụ có ít nhãn status ổn định. Đừng thêm nhãn có độ phân mảnh rất lớn như user ID, request ID hoặc URL chứa ID vào một biểu đồ tổng quan.

### 5.2. Tỷ lệ lỗi HTTP 5xx (Errors)

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Tỷ số ở thang **0–1**; khi chọn đơn vị hiển thị Percent (0.0–1.0) sẽ thấy phần trăm. Ví dụ `0.02` tương ứng `2%`. Truy vấn giả định nhãn `status` chứa mã HTTP dạng chuỗi ba chữ số; một hệ khác có thể dùng `code` hoặc `status_code`.

**Cẩn trọng:** Khi không có lưu lượng, mẫu số bằng 0 và biểu thức có thể không có giá trị hữu dụng. Hãy hiển thị trạng thái chưa có đủ dữ liệu, thay vì mặc định diễn giải nó thành “0% lỗi”. Không xem mọi lỗi 4xx là lỗi máy chủ nếu mục tiêu là đo 5xx.

### 5.3. Độ trễ p95 (Duration)

Với **classic histogram** có metric bucket `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Kết quả thường tính bằng **giây** nếu tên metric kết thúc bằng `_seconds`; trong panel có thể đặt đơn vị seconds hoặc chuyển cách hiển thị sang milliseconds. P95 là ước lượng percentile từ các bucket, không phải “95% request chạy trong đúng thời gian này” với độ chính xác tuyệt đối. Nếu hệ thống dùng **native histogram** hoặc metric kiểu khác, truy vấn phải được điều chỉnh theo loại histogram thực tế.

Với nhiều service, muốn p95 **riêng từng service**, giữ nhãn đó khi tổng hợp, chẳng hạn `sum by (service, le)`. Không lấy trung bình các p95 của nhiều nhóm rồi coi đó là p95 toàn cục.

### 5.4. Logs và traces để giải thích biến động

Trong Explore, chọn Loki và thử tìm log của checkout:

~~~logql
{service="checkout"} |= "error"
~~~

Đây là lọc chuỗi log có chứa văn bản `error` (phân biệt chữ hoa/chữ thường). Nếu log là JSON có trường `level`, có thể truy vấn:

~~~logql
{service="checkout"} | json | level="error"
~~~

Kiểm tra định dạng log, tên nhãn và pipeline parsing trước khi dùng. Giảm khoảng thời gian và chọn nhãn stream đủ hẹp để tránh truy vấn log tốn tài nguyên.

Trong Explore với Tempo, có thể tìm trace theo thuộc tính tài nguyên của dịch vụ, khi data source hỗ trợ TraceQL:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Tìm một trace phát sinh quanh thời điểm p95 tăng, xem waterfall của các span và xác định bước gọi downstream hoặc truy vấn dữ liệu nào chậm. Traces có thể được **sampling**, nên không phải request nào cũng có trace; thiếu trace không chứng minh request không tồn tại.

## 6. Ghép dashboard theo trình tự điều tra

Đặt panel theo **câu hỏi của người xem**, không theo thứ tự tạo panel. Một bố cục gợi ý:

| Khu vực | Panel | Người xem rút ra điều gì? |
|---|---|---|
| Hàng 1 — Nhận diện | Request rate hiện tại, error rate hiện tại, p95 hiện tại, trạng thái dữ liệu | Có dấu hiệu bất thường ngay lúc này không? |
| Hàng 2 — Xu hướng | Time series lưu lượng, 5xx rate, p95 | Vấn đề bắt đầu khi nào và có tương quan với thay đổi tải không? |
| Hàng 3 — Phân đoạn | Theo service, instance, endpoint đã chuẩn hóa hoặc status | Phần nào đang gây ảnh hưởng? |
| Hàng 4 — Đi sâu | Logs gần khoảng sự cố, liên kết sang trace, liên kết tới runbook | Bằng chứng cụ thể và bước xử lý tiếp theo là gì? |

Ví dụ tình huống: lúc 10:15, p95 của checkout tăng, trong khi request rate gần như ổn định. Người trực ca kiểm tra tỷ lệ 5xx; sau đó lọc logs cùng mốc thời gian và mở trace bị chậm. Nếu phần lớn thời gian nằm ở span gọi payment API, bước điều tra tiếp theo là hệ phụ thuộc payment chứ không phải chỉ tăng tài nguyên cho checkout.

Để dashboard có thể được đọc độc lập, bổ sung mô tả ngắn về ý nghĩa các chỉ số, hệ thống lấy dữ liệu, định nghĩa “lỗi”, ý nghĩa ngưỡng cảnh báo nếu có và link runbook/đầu mối phụ trách.

## 7. Variables: một dashboard cho nhiều dịch vụ và môi trường

Dashboard sẽ khó dùng nếu phải nhân bản mỗi khi đổi service. Hãy tạo variable `service` (và `env` nếu có nhãn tương ứng):

1. Vào phần **Dashboard settings → Variables** hoặc vị trí tương đương trong phiên bản đang dùng.
2. Thêm variable kiểu **Query**, đặt tên `service` và chọn data source Prometheus.
3. Với giao diện Prometheus hỗ trợ kiểu truy vấn lấy label values, chọn nhãn `service` từ metric `http_requests_total`. Ở chế độ truy vấn classic của một số phiên bản, biểu thức tương ứng là:

   ~~~text
   label_values(http_requests_total, service)
   ~~~

4. Đặt giá trị mặc định có dữ liệu và kiểm tra có cần chọn nhiều giá trị (Multi-value) hoặc All hay không.
5. Sửa truy vấn của panel thành bộ lọc regex khi muốn hỗ trợ nhiều service:

   ~~~promql
   sum(rate(http_requests_total{service=~"$service"}[5m]))
   ~~~

6. Nếu Loki cũng có nhãn `service` tương đương, có thể lọc:

   ~~~logql
   {service=~"$service"} |= "error"
   ~~~

Việc lọc trên hai nguồn chỉ hoạt động như mong đợi khi nhãn/giá trị được chuẩn hóa. Nếu chọn **All** hay nhiều service, kết quả `sum(...)` là tổng của các service được chọn; dùng `sum by (service)(...)` nếu mục tiêu là **so sánh từng service**. Với Prometheus, có thể cân nhắc `$__rate_interval` thay cửa sổ `[5m]` sau khi kiểm tra scrape interval để truy vấn hoạt động ổn hơn khi người xem phóng to/thu nhỏ.

**Không đặt tên variable theo cách khiến người xem hiểu nhầm nó là ranh giới bảo mật.** Người có quyền truy vấn data source vẫn phải được quản lý bằng cơ chế quyền của Grafana và hệ nguồn.

## 8. Transformations và liên kết giữa các tín hiệu

### Khi nào cần transformation?

Ưu tiên tính toán ngay ở data source khi có thể: PromQL cho rate, sum, percentile; LogQL cho lọc log. Sau đó dùng transformation để **trình bày kết quả**:

- **Reduce:** chuyển time series thành giá trị hiện tại hoặc giá trị tổng hợp cho Stat/Table; phải nêu rõ hàm reduce.
- **Organize fields:** đổi tên, ẩn hoặc sắp xếp cột để bảng dễ đọc.
- **Join by field:** ghép hai bộ kết quả cùng khóa như `service` khi thực sự cần một bảng chung; kiểm tra trường hợp khóa trùng hoặc thiếu.
- **Filter fields / rows:** bỏ trường không liên quan khỏi kết quả hiển thị.

Transformation chạy trên dữ liệu trả về cho panel và có thể làm tăng tải xử lý khi truy vấn trả quá nhiều series. Nó không sửa dữ liệu gốc hoặc thay thế thiết kế metric và label tốt.

### Metrics → logs → traces: lộ trình điều tra

1. Từ spike trong panel p95, dùng chức năng mở truy vấn trong **Explore** (khi khả dụng) để giữ ngữ cảnh khoảng thời gian và kiểm tra chuỗi dữ liệu chi tiết.
2. Đến Loki với variable service và time range tương ứng; tìm error, timeout hoặc log có correlation ID.
3. Nếu logs chứa `trace_id`, cấu hình **derived field / liên kết trace** của data source Loki phù hợp với định dạng log để mở trace tương ứng trong Tempo. Tên trường, biểu thức trích xuất và cấu hình liên kết cần khớp dữ liệu thực tế.
4. Trong trace, xem span chậm/lỗi và các thuộc tính của request để xác định dịch vụ phụ thuộc. Nếu metrics có **exemplars** chứa trace ID, có thể cấu hình liên kết từ điểm exemplar đến Tempo để rút ngắn bước tìm kiếm.

**Điều kiện cần:** các nguồn phải có dữ liệu cùng khoảng thời gian; timestamp cần nhất quán; service name, environment và trace ID phải được truyền đúng. Chỉ đặt link giữa các màn hình không bảo đảm tự động có tương quan dữ liệu.

Các kiểu liên kết nên phân biệt rõ:

| Liên kết | Công dụng |
|---|---|
| **Data link** ở panel/field | Đi từ series, điểm dữ liệu hay giá trị đã chọn tới URL hoặc màn hình điều tra có ngữ cảnh |
| **Dashboard link** | Chuyển sang dashboard cấp hệ thống, dịch vụ phụ thuộc hoặc runbook |
| **Exemplar / trace link** | Mở trace cụ thể từ một mẫu đo có trace ID |
| **Derived field từ Loki** | Rút trace ID trong log để chuyển sang Tempo |

Thử liên kết bằng một request hoặc log có trace ID **thực sự tồn tại**; kiểm tra cả time range, variable và quyền truy cập đích.

## 9. Quyền, quản trị và provisioning

Dashboard chỉ có giá trị vận hành nếu đúng người xem được, đúng người sửa được và cấu hình có thể tái tạo.

**Phân quyền:** Tách nhu cầu xem, chỉnh sửa, quản trị folder, quản trị data source theo vai trò tổ chức/team và các khả năng mà phiên bản Grafana đang dùng hỗ trợ. Kiểm tra quyền ở **folder/dashboard** và **data source**; không dùng bộ lọc variable để che giấu dữ liệu nhạy cảm. Chỉ chia sẻ snapshot hoặc public link khi đã được phép công bố nội dung hiển thị.

**Vòng đời cấu hình:** Trong giai đoạn thử nghiệm, có thể tạo dashboard bằng giao diện; khi đưa vào vận hành, cân nhắc xuất dashboard JSON vào Git, thực hiện review và triển khai lặp lại bằng provisioning hoặc công cụ IaC phù hợp. Tách endpoint, secret và lựa chọn môi trường khỏi nội dung dashboard khi có thể.

Ví dụ một file YAML **provider** của Grafana cho dashboard được provision từ file JSON đã chuẩn bị:

~~~yaml
apiVersion: 1
providers:
  - name: observability-dashboards
    orgId: 1
    folder: Observability
    type: file
    disableDeletion: false
    editable: false
    options:
      path: /etc/grafana/provisioning/dashboards/json
~~~

Ví dụ này minh họa cấu trúc và đường dẫn triển khai; phải có **file dashboard JSON thật** tại nơi Grafana có thể đọc và cấu hình thư mục/volume tương ứng. `editable: false` dùng khi muốn dashboard do file quản lý. Quy trình thực tế cần chọn rõ **nguồn chuẩn** (Git/file hoặc UI) để tránh người chỉnh giao diện hiểu lầm rằng thay đổi thủ công sẽ được giữ mãi sau một lần đồng bộ provisioning.

Trước khi cấp quyền hoặc phát hành phiên bản dashboard, xác nhận data source UID/khả năng truy cập, variable, các link và tên folder giữa các môi trường. Cần bảo vệ thông tin xác thực ở cơ chế cấu hình bảo mật tương ứng, không commit vào Git.

## 10. Kiểm thử dashboard bằng tình huống thực tế

Đừng chỉ kiểm tra “panel hiện biểu đồ”. Hãy diễn tập một sự cố và xác nhận rằng dashboard dẫn được tới bằng chứng:

| Kiểm tra | Cách thực hiện | Tiêu chí đạt |
|---|---|---|
| Data source | Chạy `up` hoặc query đã biết có dữ liệu trong Explore | Data source truy cập được, query trả kết quả hợp lý |
| Ý nghĩa metric | Đối chiếu request rate, error rate, p95 với định nghĩa instrumentation | Đơn vị và phép tính đúng; hiểu rõ dấu hiệu No data |
| Thời gian | Xem khoảng bình thường và khoảng đã biết có biến động | Không bị hiểu sai vì timezone/time range |
| Variables | Chọn một service, nhiều service, All (nếu bật), đổi environment | Tất cả panel cập nhật đúng và không trộn nhãn ngoài ý muốn |
| Đi sâu | Từ spike mở logs/trace cùng ngữ cảnh | Tìm được dữ liệu liên quan hoặc nêu rõ điều kiện thiếu |
| Quyền | Thử với tài khoản chỉ xem và tài khoản có quyền sửa phù hợp | Xem/sửa đúng phạm vi đã định |
| Hiệu năng | Đổi time range từ ngắn sang dài, xem query cost/độ trễ | Dashboard không trở nên khó dùng vì quá nhiều series hoặc truy vấn nặng |
| Tái tạo | Mở dashboard sau reload hoặc từ bản provision | Panel, data source, biến và liên kết còn hoạt động |

### Nếu gặp lỗi, tìm nguyên nhân theo thứ tự

| Triệu chứng | Điều nên kiểm tra đầu tiên |
|---|---|
| **No data** | Time range, data source, tên metric/nhãn, trạng thái scrape hoặc log ingest, quyền |
| **Số liệu khác mong đợi** | Counter đã dùng `rate()` chưa, bộ lọc có đúng service không, có cộng trùng instance/replica không |
| **P95 vô lý** | Bucket classic histogram, đơn vị seconds/milliseconds, nhãn `le`, cửa sổ quan sát và phân phối mẫu |
| **Tỷ lệ lỗi luôn trống** | Mẫu số có lưu lượng không, nhãn mã trạng thái có đúng tên và giá trị không |
| **Dashboard chậm** | Query range quá dài, bộ lọc label quá rộng, cardinality cao, số panel/query nhiều, phép join nặng |
| **Click logs → trace thất bại** | Trace ID có tồn tại và đúng định dạng không, sampling, derived field, Tempo data source, quyền, khoảng thời gian |
| **Không lưu được chỉnh sửa** | Quyền folder/dashboard, cấu hình provisioning và quyền cho phép chỉnh sửa |

Khi số liệu gây nghi ngờ, quay lại query gốc trong Explore và kiểm tra nhãn, điểm dữ liệu thô trước khi chỉnh threshold, kiểu vẽ hoặc transformations.

## 11. Lộ trình học và đầu ra theo từng chặng

| Chặng | Việc người học làm | Sản phẩm kiểm chứng |
|---|---|---|
| **1. Đọc tín hiệu** | Phân biệt metrics, logs, traces; chọn đúng data source; thử `up` và một truy vấn ứng dụng | Ghi lại câu hỏi điều tra, nguồn dữ liệu và các nhãn cốt lõi |
| **2. Panel đầu tiên** | Tạo biểu đồ request rate; đặt unit, mô tả và time range đúng | Một Time series có truy vấn giải thích được |
| **3. Dashboard dịch vụ** | Thêm error rate và p95; sắp xếp theo hướng tổng quan → chi tiết | Dashboard có ít nhất ba chỉ số RED và logic bố cục rõ |
| **4. Điều tra xuyên tín hiệu** | Thêm variable, thử logs, trace, link và transformation khi cần | Có thể từ dấu hiệu bất thường tìm tới log/trace liên quan |
| **5. Sẵn sàng vận hành** | Kiểm tra quyền, hiệu năng, khả năng tái tạo, ghi chú về giới hạn dữ liệu | Dashboard có thể chia sẻ trong phạm vi cho phép và có checklist kiểm chứng |

### Bài thực hành tổng hợp: điều tra “checkout chậm”

**Bối cảnh:** Một nhóm phản ánh checkout phản hồi chậm trong khoảng 10:00–10:30, nhưng chưa biết lưu lượng tăng, lỗi tăng hay hệ phụ thuộc gặp vấn đề.

**Yêu cầu sản phẩm:**

1. Tạo dashboard `Checkout · Service health` với tối thiểu ba panel cho **request rate**, **5xx error rate** và **p95 latency**. Ghi rõ đơn vị và cửa sổ tính toán trên từng panel.
2. Thêm variable `service` và, nếu có dữ liệu, `env`. Chứng minh việc thay biến làm đổi truy vấn và không trộn môi trường ngoài chủ ý.
3. Mở Explore để đối chiếu xu hướng metrics với logs trong khoảng sự cố. Nếu có trace ID và Tempo, mở ít nhất một trace có span chậm; nếu chưa có, mô tả chính xác phần instrumentation hoặc pipeline còn thiếu.
4. Đưa vào dashboard một đường liên kết thực dụng tới Explore, dashboard chi tiết hoặc runbook. Kiểm tra liên kết bằng dữ liệu thật.
5. Viết một đoạn nhận định gồm **dấu hiệu quan sát**, **bằng chứng**, **giả thuyết**, **điều cần kiểm tra tiếp**. Phân biệt dữ liệu chứng minh được với suy đoán.
6. Kiểm tra quyền của một người chỉ xem và mô tả cách tái tạo dashboard qua JSON/provisioning trong môi trường vận hành.

**Tiêu chí hoàn thành:** Một người khác có thể mở dashboard, biết các panel đo gì, thay service/time range, nhận ra bất thường và đi theo ít nhất một đường từ metric sang dữ liệu điều tra sâu hơn. Nếu dữ liệu log/trace chưa được triển khai, người học cần chỉ ra **điều kiện tích hợp thiếu** thay vì kết luận không có sự cố.

## 12. Nguyên tắc mang sang các bài sau

- **Bắt đầu từ câu hỏi vận hành** rồi mới chọn panel; một biểu đồ không có quyết định đi kèm thường chỉ tạo nhiễu.
- **Đảm bảo chất lượng dữ liệu trước khi làm đẹp.** Query đúng, nhãn thống nhất, đơn vị rõ ràng và thời gian phù hợp quyết định độ tin cậy.
- **Giữ khả năng đi sâu.** Metrics báo “có gì khác thường”; logs và traces cung cấp ngữ cảnh để giải thích tại sao.
- **Thiết kế cho người tiếp nhận.** Tiêu đề, mô tả, liên kết và bố cục phải đủ rõ để người khác dùng khi có sự cố.
- **Duy trì khả năng quản trị.** Quyền truy cập, nguồn cấu hình chuẩn và kiểm thử sau thay đổi là phần của dashboard hoàn chỉnh.

Ở các bài nâng cao, những kỹ năng này sẽ phát triển thành thiết kế dashboard đa dịch vụ, quản lý truy vấn theo hiệu năng, liên kết telemetry đầy đủ và triển khai cấu hình Grafana có thể tái tạo.
