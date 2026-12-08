# Phân biệt triệu chứng, tương quan và bằng chứng về nguyên nhân

## Mục tiêu học tập

Một dashboard Grafana có thể cho thấy **độ trễ tăng**, **CPU tăng** và **lỗi database xuất hiện** vào cùng một khoảng thời gian. Điều đó chưa đủ để kết luận “CPU cao làm hệ thống lỗi” hay “database là nguyên nhân gốc”. Dashboard giúp con người **quan sát, phân nhóm và kiểm tra giả thuyết**; kết luận về nguyên nhân cần một chuỗi bằng chứng vững hơn sự trùng khớp trên biểu đồ.

Bài học thuộc chương **Tư duy dashboard**, trong phạm vi xây dựng dashboard Grafana để điều tra metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Sau bài này, bạn có thể:

- Gọi đúng tên **triệu chứng (symptom)**, **tương quan (correlation)**, **cơ chế tác động (mechanism)** và **bằng chứng về nguyên nhân (causal evidence)**.
- Thiết kế nhóm panels để từ dấu hiệu bất thường đi đến các giả thuyết có thể kiểm chứng và phản bác.
- Dùng **Explore, PromQL, LogQL, TraceQL**, dashboard variables, annotations, transformations và liên kết giữa tín hiệu để điều tra có ngữ cảnh.
- Trình bày kết luận theo **mức độ chắc chắn**, ghi rõ giới hạn quan sát, dữ liệu thiếu và các giả thuyết chưa được loại trừ.

> **Nguyên tắc:** Biểu đồ cho ta thấy **điều gì đã xảy ra**. Phép so sánh và tương quan gợi ý **điều gì liên quan**. Bằng chứng nguyên nhân phải giải thích được **vì sao sự việc xảy ra** và vượt qua các phép kiểm tra phù hợp.

## 1. Ba tầng suy luận cần tách bạch

| Tầng | Ý nghĩa | Phát biểu đúng mức | Điều chưa thể suy ra |
| --- | --- | --- | --- |
| **Triệu chứng** | Quan sát trực tiếp về trạng thái hoặc ảnh hưởng tới người dùng/hệ thống | “Tỷ lệ HTTP 5xx của `checkout-api` vượt 5% trong 10 phút.” | Thành phần nào thực sự gây ra lỗi |
| **Tương quan** | Hai hoặc nhiều tín hiệu có quan hệ thống kê/theo thời gian, theo nhóm hoặc xuất hiện cùng nhau | “Khi 5xx tăng, CPU trên nhóm pod bị ảnh hưởng cũng tăng.” | CPU tăng là nguyên nhân, là hậu quả hay cùng bị tác động bởi yếu tố thứ ba |
| **Bằng chứng về nguyên nhân** | Dữ liệu, dấu vết cơ chế và kiểm tra giúp xác nhận một thay đổi/yếu tố đã góp phần tạo ra triệu chứng | “Sau khi cấu hình pool giảm từ 30 xuống 5, thời gian chờ lấy kết nối tăng; khôi phục pool trong nhóm bị ảnh hưởng làm timeout giảm trong điều kiện tải tương đương.” | Khẳng định chắc chắn tuyệt đối nếu kiểm tra thiếu đối chứng hoặc tồn tại nhiều thay đổi đồng thời |

Ở tầng thứ ba, nên nói rõ **bằng chứng ủng hộ giả thuyết** mạnh đến đâu. Trong hệ phân tán, một chuỗi nguyên nhân thường có nhiều mắt xích: cấu hình, tải, hàng đợi, giới hạn tài nguyên, retry và timeout có thể cùng góp phần.

### Triệu chứng khác với nguyên nhân

Ví dụ người dùng thấy nút Thanh toán quay mãi. Đó là **triệu chứng từ góc nhìn người dùng**. Trên Grafana, p95 latency tăng lên 2 giây và tỷ lệ 5xx tăng là **triệu chứng định lượng**. Sự kiện “connection pool của ứng dụng giảm kích thước sau deploy” có thể là **ứng viên nguyên nhân**, nhưng vẫn cần chứng minh kết nối giữa thay đổi cấu hình, thời gian chờ và request lỗi.

Phân biệt thêm hai khái niệm:

- **Nguyên nhân trực tiếp/gần (proximate cause):** request lỗi vì không lấy được kết nối trong thời hạn.
- **Yếu tố tạo điều kiện hoặc nguyên nhân sâu hơn:** pool bị thu nhỏ bởi cấu hình triển khai, thiếu cảnh báo về thời gian chờ pool, hoặc retry làm khuếch đại tải.

Một incident review tốt mô tả **chuỗi nhân quả**, không chỉ chọn một tên dịch vụ hoặc một biểu đồ làm “root cause”.

## 2. Vì sao tương quan trên dashboard dễ đánh lừa?

### 2.1. Hai biểu đồ đi cùng nhau không chứng minh quan hệ nhân quả

Giả sử Grafana cho thấy đường `CPU usage` và đường `HTTP 5xx` cùng tăng lúc 09:05. Có ít nhất bốn cách giải thích:

1. CPU tăng làm request xử lý chậm, rồi timeout.
2. Một lỗi khác làm request bị retry liên tục, khiến **CPU tăng là hậu quả**.
3. Traffic tăng làm cả CPU và lỗi tăng; **traffic là biến chung**.
4. Hai chỉ số chỉ cùng đổi sau deploy nhưng thuộc các nhóm pod khác nhau; cách tổng hợp che giấu khác biệt.

Không thể chọn cách giải thích thứ nhất chỉ vì hai đường có hình dạng giống nhau.

### 2.2. Thứ tự thời gian là cần thiết nhưng chưa đủ

Một nguyên nhân phải xảy ra trước tác động mà nó gây ra. Tuy vậy, “A xảy ra trước B” **không đủ** để chứng minh A gây B. Có thể có yếu tố C xuất hiện trước cả hai. Ngoài ra, các hệ có buffering, batching, sampling và độ trễ ingestion: timestamp khi sự kiện xảy ra có thể khác thời điểm sự kiện xuất hiện trên dashboard.

Vì vậy, cần đối chiếu **event time**, múi giờ, độ trễ thu thập và độ phân giải của từng nguồn trước khi dựng timeline.

### 2.3. Các biến nhiễu thường gặp

| Bẫy suy luận | Ví dụ trong vận hành | Cách kiểm tra |
| --- | --- | --- |
| **Biến chung (confounder)** | Traffic tăng làm CPU và độ trễ cùng tăng | So sánh request rate, concurrency, queue depth cùng giai đoạn |
| **Đảo chiều nguyên nhân–hậu quả** | Timeout làm client retry, retry lại đẩy CPU lên | Kiểm tra retry rate, thứ tự spans/logs và mốc bắt đầu |
| **Sai nhóm tổng hợp** | Toàn cluster lỗi tăng nhưng chỉ một AZ hoặc version bị lỗi | Phân rã theo `region`, `zone`, `version`, `instance`; tránh kết luận từ trung bình |
| **Trùng thời điểm ngẫu nhiên** | Deploy frontend đồng thời DB bảo trì | Xem cả deploy annotations, audit events, DB telemetry |
| **Lệch cửa sổ đo** | CPU lấy trung bình 1 phút, error rate dùng `rate[15m]` | Chọn cửa sổ phù hợp; kiểm tra cả biến động ngắn và dài |
| **Thiếu dữ liệu/sampling** | Tempo chỉ lưu 10% traces; thiếu trace lỗi cụ thể | Kiểm tra sampling, thời gian lưu, coverage, collector |
| **Survivorship/selection bias** | Chỉ xem traces có HTTP 200, bỏ qua request timeout trước khi hoàn tất | Kiểm tra cách sample, filter và ghi nhận request bị huỷ |

### 2.4. Minh họa bằng sơ đồ giả thuyết

Sơ đồ sau biểu diễn **các đường tác động có thể xảy ra**, chưa phải sự thật đã được xác nhận:

```mermaid
flowchart LR
    R["Traffic tăng"] --> C["CPU tăng"]
    R --> Q["Số request đồng thời tăng"]
    Q --> W["Chờ connection pool"]
    D["Cấu hình pool thay đổi sau deploy"] --> W
    W --> T["Timeout / độ trễ"]
    T --> E["HTTP 5xx"]
    E --> Y["Client retry"]
    Y --> C
```

Nếu chỉ nhìn `CPU` và `HTTP 5xx`, ta có thể bỏ qua thay đổi cấu hình pool, concurrency và vòng lặp retry. Mục đích của dashboard điều tra là **đặt các đại lượng cần phân biệt cạnh nhau**, sau đó dùng logs, traces và thay đổi có kiểm soát để làm rõ mắt xích.

## 3. Thiết kế dashboard từ câu hỏi, không bắt đầu từ danh sách biểu đồ

Dashboard tốt cho điều tra một sự cố phải hỗ trợ ba bước suy nghĩ: **phát hiện vấn đề → tạo giả thuyết → tìm bằng chứng và phản chứng**. Một bảng điều khiển đầy panels nhưng không hỗ trợ bước chuyển này dễ khiến người vận hành đưa ra kết luận vội.

| Lớp dashboard | Câu hỏi phải trả lời | Panels/thành phần gợi ý | Loại suy luận có thể hỗ trợ |
| --- | --- | --- | --- |
| **Tác động** | Người dùng có bị ảnh hưởng không, ở mức nào, từ khi nào? | Error rate, request rate, p50/p95/p99 latency, SLO / burn rate | Xác lập **triệu chứng** và mức độ ưu tiên |
| **Phạm vi** | Vấn đề nằm ở service, cluster, region, version, route nào? | Breakdown theo labels, bảng top offenders, variables | Kiểm tra nhóm bị tác động và nhóm đối chứng |
| **Giả thuyết** | Tài nguyên, dependency, queue, retry hay deploy liên quan? | CPU, memory, saturation, connection pool, queue, dependency latency | Tìm **tương quan** có ý nghĩa |
| **Cơ chế** | Request cụ thể đi qua đâu và lỗi phát sinh ở bước nào? | Logs có correlation ID, trace waterfall, span status/duration | Thu thập **bằng chứng cơ chế** |
| **Thay đổi và xác minh** | Điều gì đổi trước incident? Can thiệp có giúp hồi phục không? | Deploy/config annotations, timeline sự kiện, so sánh nhóm/cửa sổ | Tăng/giảm mức tin cậy vào **giả thuyết nguyên nhân** |

Nên ưu tiên số ít panels có **tên, đơn vị, mẫu số và phạm vi rõ ràng**. Ví dụ “HTTP 5xx rate (%) — checkout-api — production” có giá trị điều tra hơn “Errors” nếu tên sau không nói rõ đó là số lỗi, tốc độ hay tỷ lệ.

### 3.1. Nhóm panels “triệu chứng”

Bốn tín hiệu mở đầu hữu ích cho request/response service:

- **Request rate:** Lưu lượng có tăng/giảm bất thường không?
- **Error rate:** Tỷ lệ lỗi trên tổng request, không chỉ số lượng lỗi tuyệt đối.
- **Latency:** p50/p95/p99 để thấy phần đuôi phân phối, đồng thời quan sát timeout.
- **SLO/impact:** Bao nhiêu yêu cầu hoặc người dùng bị ảnh hưởng; xu hướng có phá ngân sách lỗi không?

Ví dụ với Prometheus. Giả định ứng dụng export counter `http_requests_total` có labels `service`, `status`:

```promql
100 *
sum(rate(http_requests_total{service="checkout-api",status=~"5.."}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{service="checkout-api"}[5m])),
  1e-9
)
```

Kết quả biểu diễn **phần trăm request mang mã HTTP 5xx** trong cửa sổ 5 phút. `clamp_min` giúp tránh chia cho 0, nhưng khi mẫu số cực thấp, tỷ lệ có thể dao động mạnh và cần xem song song tổng request rate. Metric và labels phải thay bằng tên thực tế của hệ thống; kết quả cũng phụ thuộc cách instrument request bị hủy hoặc timeout.

Nếu service phát classic histogram `http_request_duration_seconds_bucket`, p95 có thể tính:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout-api"}[5m])
  )
)
```

Đơn vị là **giây** nếu buckets dùng seconds. Đây là ví dụ cho **classic histogram**; native histogram và các hệ export metric khác cần biểu thức tương ứng. Không cộng/trung bình trực tiếp các p95 của từng instance để suy ra p95 toàn service.

### 3.2. Nhóm panels “phạm vi và đối chứng”

Khi error rate tăng, mở breakdown theo `version` hoặc `zone` để biết:

- Tăng trên mọi phiên bản hay chỉ phiên bản mới?
- Chỉ một availability zone hay toàn bộ khu vực?
- Chỉ một endpoint nặng hay tất cả request?
- 5xx tăng do **tỷ lệ** lỗi tăng hay đơn thuần do lưu lượng tăng?

Ví dụ dùng labels `version` và `status` có sẵn:

```promql
100 *
sum by (version) (
  rate(http_requests_total{service="checkout-api",status=~"5.."}[5m])
)
/
clamp_min(
  sum by (version) (
    rate(http_requests_total{service="checkout-api"}[5m])
  ),
  1e-9
)
```

Trong một số hệ, tên version của pod thay đổi nhanh gây nhiều time series; cần chuẩn hóa nhãn version và kiểm tra số request cho từng nhóm. Nếu chỉ một version có vài request, tỷ lệ 100% chưa chứng tỏ lỗi lan rộng.

### 3.3. Nhóm panels “giả thuyết”

Sau khi biết **ở đâu** và **khi nào**, mở resource/dependency panels có liên quan: CPU throttling, saturation, DB connection pool active/idle/waiting, connection timeout, retry count, queue length hoặc latency của downstream.

Các metric về pool trong ví dụ dưới đây là **tên minh họa**; không có chuẩn tên chung cho mọi thư viện. Cần kiểm tra metric hiện có hoặc bổ sung instrumentation. Tránh vẽ 30 panels “đề phòng”; chọn các đại lượng tương ứng với **cơ chế đang kiểm tra**.

### 3.4. Liên kết để truy vết bằng chứng

Trong Grafana, dùng một variable như `$service` và `$environment` để giữ phạm vi truy vấn nhất quán qua panels. Từ panel biểu đồ lỗi, tạo **data link** dẫn đến Explore của Loki với service và time range tương ứng; từ log có `trace_id`, cấu hình **derived field/data link** sang Tempo; từ trace có thể lần theo downstream hoặc quay lại logs liên quan nếu đã cấu hình correlation.

Không có liên kết nào tạo ra log/trace còn thiếu. Để nối ba tín hiệu, pipeline cần **timestamp đáng tin**, service labels/attributes phù hợp, và trace context được truyền qua các hop. Trace ID có cardinality rất cao; với Loki, thường giữ trong log content hoặc structured metadata thay vì tùy tiện dùng làm indexed label.

## 4. Tình huống xuyên suốt: “CPU cao gây HTTP 500?”

Giả sử nền tảng thương mại điện tử có `checkout-api` dùng pool kết nối đến `payments-db`. Tình huống và số liệu dưới đây **hoàn toàn giả định để thực hành suy luận**.

### 4.1. Dữ liệu ban đầu

| Thời điểm (UTC+7) | Quan sát | Tầng suy luận |
| --- | --- | --- |
| **09:00** | Triển khai `checkout-api` phiên bản `v2.8` tới nhóm canary | Sự kiện thay đổi có thể liên quan |
| **09:05** | Error rate của canary tăng từ khoảng 0,2% lên 8%; p95 tăng từ 200 ms lên 2 s | **Triệu chứng** |
| **09:06** | CPU của canary tăng từ 45% lên khoảng 85% | **Tương quan thời gian**, chưa biết chiều tác động |
| **09:07** | Chỉ canary lỗi tăng; nhóm `v2.7` có traffic gần tương đương vẫn ổn | Bằng chứng giúp **thu hẹp phạm vi** |
| **09:08** | Log xuất hiện `connection acquire timed out`; trace lỗi thường có span chờ pool khoảng 1,7 s | Bằng chứng về **vị trí/cơ chế chờ** |
| **09:11** | Diff cấu hình cho thấy `db_pool_max_connections` đổi từ 30 xuống 5 trong `v2.8` | Một **giả thuyết nguyên nhân cụ thể** |
| **09:15** | Khôi phục riêng tham số pool trên canary, giữ traffic tương đương; thời gian chờ và 5xx giảm | **Bằng chứng can thiệp** củng cố giả thuyết |

Lưu ý: có thể có nhiều thứ cùng thay đổi trong một deploy. Nếu thao tác “khôi phục” là rollback **toàn bộ** phiên bản, kết quả chỉ cho thấy phiên bản mới có liên quan, **chưa** cô lập được tham số pool. Phép thử ở dòng cuối minh họa một can thiệp riêng vào tham số đang nghi ngờ.

### 4.2. Những kết luận chưa đủ cơ sở

Từ hai panel error rate và CPU, không thể khẳng định:

> “CPU 85% là nguyên nhân làm checkout lỗi.”

CPU có thể tăng vì retry, contention hoặc thay đổi lưu lượng; CPU cũng có thể **góp phần làm tình trạng nặng thêm**. Muốn đánh giá CPU là nút nghẽn, cần số liệu CPU throttling/run queue, thời gian thực thi, mức sử dụng core, đồng thời kiểm tra liệu lỗi có giảm khi thay đổi CPU capacity trong các điều kiện khác không đổi.

Tương tự, chỉ nhìn thấy log `database connection timeout` chưa thể nói **database server bị chậm**. Log có thể chỉ phản ánh **client không lấy được connection trong pool**; vấn đề nằm ở cấu hình pool của service, không phải truy vấn SQL chạy chậm.

### 4.3. Truy vết từ metric sang log

Sau khi chọn đúng canary và khoảng 09:00–09:20 trong Explore, ví dụ LogQL:

```logql
{service="checkout-api", version="v2.8"} |= "connection acquire timed out"
```

Truy vấn chọn log streams có hai labels đó rồi lọc các dòng chứa chuỗi lỗi. **Labels chỉ tồn tại nếu pipeline thực sự tạo ra**; có hệ sẽ dùng `service_name`, `k8s_container_name` hoặc structured metadata khác. Nếu `version` không phải indexed label, hãy chọn stream bằng labels hiện có rồi dùng parser/filter phù hợp.

Đếm số dòng matching trong 5 phút:

```logql
sum(
  count_over_time(
    {service="checkout-api", version="v2.8"}
      |= "connection acquire timed out" [5m]
  )
)
```

Đây là **số dòng log**, không nhất thiết bằng số HTTP requests lỗi: mỗi request có thể ghi nhiều dòng hoặc không ghi dòng nào; log có thể bị sampling/rate limit.

### 4.4. Truy vết từ log sang trace

Nếu ứng dụng ghi `trace_id` vào log và data link/derived field được cấu hình, mở trace tương ứng trên Tempo. Trace giả định:

```text
POST /checkout                          2,030 ms
├─ validate-cart                          30 ms
├─ call payments-service               1,960 ms
│  ├─ wait for DB connection            1,720 ms
│  └─ execute SQL                         20 ms
└─ serialize response                     10 ms
```

Waterfall cho thấy request mất thời gian ở bước **chờ lấy connection**, không phải chạy SQL. Cách hiển thị tùy việc ứng dụng có instrument span `wait for DB connection` hay không; nếu không có span, cần instrumentation hoặc metric pool bổ sung. Span `execute SQL` nhanh trong một trace **không chứng minh** toàn bộ truy vấn DB đều nhanh.

Ví dụ TraceQL để tìm spans báo trạng thái lỗi của một service:

```traceql
{ resource.service.name = "checkout-api" && span:status = error }
```

Thuộc tính và filter thực tế phụ thuộc instrumentation cùng dữ liệu đã lưu. Trace có thể bị sampling, nên phải tránh suy luận tỷ lệ lỗi của **toàn bộ request** từ số traces tìm thấy trong Tempo.

### 4.5. Bằng chứng củng cố giả thuyết pool

Câu chuyện nhân quả được đề xuất:

```mermaid
flowchart LR
    A["Deploy v2.8"] --> B["Pool max: 30 → 5"]
    B --> C["Request đồng thời phải chờ connection"]
    C --> D["Timeout khi lấy connection"]
    D --> E["HTTP 5xx / p95 tăng"]
    C --> F["Retry / công việc bổ sung"]
    F --> G["CPU tăng"]
```

Để kết luận có trách nhiệm, nên kiểm tra **năm điều**:

1. **Tính thời gian:** Thay đổi cấu hình xảy ra trước thời điểm lỗi tăng; timestamp được căn chỉnh đúng.
2. **Tính phạm vi:** Các instance `v2.8` bị ảnh hưởng; `v2.7` cùng tải tương đương không bị, hoặc chịu ít ảnh hưởng hơn.
3. **Cơ chế phù hợp:** Metric pool waiting, log timeout và trace span chờ connection cùng chỉ vào một bước; lượng kết nối hoạt động gần giới hạn 5.
4. **Can thiệp/đối chứng:** Khôi phục riêng pool trong điều kiện tương đương làm chờ kết nối và lỗi giảm; các thay đổi đồng thời được ghi nhận.
5. **Giả thuyết thay thế:** Xem traffic, DB server latency, mạng, autoscaling, CPU throttling, retry và trạng thái phụ thuộc để tránh quy sai nguyên nhân.

Nếu các yếu tố trên được xác nhận, có thể phát biểu:

> “Bằng chứng hiện tại ủng hộ mạnh việc giới hạn connection pool quá thấp trong v2.8 gây chờ kết nối và timeout trên canary; CPU tăng nhiều khả năng là tín hiệu liên quan hoặc yếu tố khuếch đại. Cần tiếp tục theo dõi sau thay đổi để xác nhận khả năng tái diễn.”

Cách nói này mô tả **cơ chế, phạm vi, can thiệp và mức tin cậy**, thay vì biến tương quan thành kết luận tuyệt đối.

## 5. Thang bằng chứng: cần thêm gì trước khi nói “nguyên nhân”?

Không có một phép đo duy nhất chứng minh nhân quả cho mọi incident. Có thể dùng thang gợi ý sau để giao tiếp nhất quán:

| Mức kết luận | Dữ liệu đang có | Cách viết trong incident report | Hành động tiếp |
| --- | --- | --- | --- |
| **Mức 1 — Quan sát** | Một hay nhiều metric vượt ngưỡng | “p95 tăng từ 200 ms lên 2 s.” | Xác nhận độ tin cậy, tác động và phạm vi |
| **Mức 2 — Liên quan** | Hai tín hiệu trùng thời gian/nhóm | “CPU và 5xx cùng tăng trên canary.” | Tìm biến chung và chiều tác động |
| **Mức 3 — Cơ chế khả dĩ** | Logs, traces và metrics bổ trợ giải thích đường đi lỗi | “Request mất nhiều thời gian chờ connection; timeout phát ra tại bước lấy connection.” | Kiểm tra dự đoán của giả thuyết, loại trừ cơ chế khác |
| **Mức 4 — Được củng cố bằng kiểm tra** | So sánh nhóm tương đương, xác minh thay đổi, can thiệp cô lập và quan sát phục hồi | “Giảm pool từ 30 xuống 5 tạo ra chờ connection; khôi phục riêng pool làm triệu chứng giảm.” | Ghi bằng chứng, giới hạn, follow-up và điều kiện tái hiện |

Các mức trên là **khung giao tiếp thực hành**, không phải thang đo xác suất hay quy chuẩn khoa học chính thức. Một can thiệp có thể khó hoặc không an toàn trong production; khi đó hãy dùng staging, replay, load test, đối chứng tự nhiên hoặc các phép đo gián tiếp đáng tin cậy, và ghi rõ bất định còn lại.

### Một giả thuyết tốt phải có điều kiện phản bác

Thay vì: “Có vẻ do database.”

Hãy viết:

- **Giả thuyết:** Pool kết nối ứng dụng quá nhỏ khiến request chờ đến timeout.
- **Dự đoán nếu đúng:** `pool_wait_duration` và `pool_pending_requests` tăng ở nhóm lỗi; thời gian truy vấn SQL sau khi nhận kết nối không nhất thiết tăng.
- **Dữ liệu đối chiếu:** Metrics về pool, logs timeout, traces và diff cấu hình.
- **Phản chứng:** Pool không bao giờ đạt giới hạn, không có pending requests, hoặc service với pool giữ nguyên vẫn lỗi tương tự ở cùng mức tải.
- **Phép kiểm tra:** Tăng riêng giới hạn pool trên canary có điều kiện kiểm soát và quan sát thời gian chờ/lỗi.

Giả thuyết có thể **bị bác bỏ** giúp đội vận hành tránh “săn tìm biểu đồ xác nhận điều mình đã tin”.

## 6. Quy trình điều tra với Grafana

### Bước 1 — Định nghĩa triệu chứng qua một SLI cụ thể

Viết câu mô tả có ngữ cảnh: “HTTP 5xx rate của `checkout-api` production trên canary vượt 5% từ 09:05 đến 09:15 (UTC+7), ảnh hưởng khoảng N requests”. Đảm bảo biết **tử số, mẫu số, khoảng thời gian, labels và đơn vị** của SLI. Không suy ra tác động người dùng nếu chỉ nhìn lỗi nội bộ không đi đến client.

### Bước 2 — Khóa phạm vi và timeline

Chọn một time range đủ bao phủ **trước, trong, sau** sự cố; kiểm tra timezone và timestamp. Dùng dashboard variables cho `environment`, `service`, `version`, `zone`. Đánh dấu deploys, thay đổi config, autoscaling và sự kiện hạ tầng bằng **annotations** hoặc event panels.

Đừng chỉ xem một ảnh chụp sau khi sửa: nó có thể che mốc bắt đầu hoặc kết thúc.

### Bước 3 — Phân rã theo nhóm để tìm đối chứng

Sử dụng PromQL `sum by (...)` hoặc panels breakdown để tìm nhóm lỗi. Chọn một nhóm đối chứng **thực sự tương đương** về traffic, vùng, dependency và loại request. Nếu nhóm canary xử lý khách hàng khác nhóm stable, phải xem đây là yếu tố gây nhiễu.

### Bước 4 — Đề xuất nhiều giả thuyết cạnh tranh

Lập ít nhất hai cách giải thích hợp lý: CPU bottleneck, pool bottleneck, DB slowdown, retry storm, network timeout. Với mỗi giả thuyết, xác định **dự đoán kiểm chứng được** và dữ liệu cần thu thập. Đừng vội nhìn “top CPU” rồi chọn nguyên nhân.

### Bước 5 — Thu thập bằng chứng chéo giữa tín hiệu

Tại cùng time range và phạm vi:

1. **Prometheus/metrics:** Xem error rate, latency, traffic, saturation; kiểm tra tên metric, label và mẫu số.
2. **Loki/logs:** Tìm lỗi có nội dung cụ thể; nhóm theo loại lỗi nếu parser cho phép; đối chiếu event timestamps.
3. **Tempo/traces:** Mở trace từ exemplars hoặc `trace_id` trong log; kiểm tra span, parent–child relationship và dependency bottleneck.
4. **Thay đổi vận hành:** So sánh thời điểm deploy, config diff, scaling, rollback, incident của dependency.

Grafana **Explore** phù hợp cho truy vấn lặp, thử các bộ lọc và drill-down; **dashboard** phù hợp để giữ một góc nhìn nhất quán cho cả nhóm. Data links và correlations giúp chuyển ngữ cảnh giữa các nguồn nhưng không thay thế việc xác thực dữ liệu.

### Bước 6 — Tìm phản chứng và biến nhiễu

Chủ động hỏi: “Nếu giả thuyết này sai, ta sẽ thấy điều gì?”. Kiểm tra nhóm không bị lỗi, mốc trước deploy, mốc sau can thiệp, traffic và dependencies. Đừng chọn riêng khoảng thời gian phù hợp với kết luận mong muốn.

### Bước 7 — Can thiệp an toàn và kiểm tra phục hồi

Khi phù hợp, khôi phục riêng cấu hình đang nghi vấn trên nhóm nhỏ; so sánh **cùng điều kiện hoặc điều kiện đã được hiệu chỉnh**. Nếu đồng thời rollback code, scale replicas, giảm traffic và restart DB, không thể gán toàn bộ cải thiện cho một thay đổi.

Theo dõi cả **triệu chứng của người dùng** lẫn metric về **mắt xích cơ chế**. CPU giảm sau can thiệp là dấu hiệu hỗ trợ nhưng không cần là chỉ số duy nhất.

### Bước 8 — Ghi lại kết luận và khoảng trống dữ liệu

Incident report nên có: triệu chứng, thời điểm, phạm vi, giả thuyết đã xét, bằng chứng ủng hộ/phản bác, can thiệp và hậu quả, mức độ chắc chắn, điều chưa chứng minh, follow-up instrumentation/dashboard/alerting. Đây là nơi biến một dashboard thành tri thức vận hành có thể kiểm chứng.

## 7. Những chi tiết kỹ thuật có thể làm sai kết luận

### 7.1. PromQL và các phép tổng hợp

- **Count khác rate khác ratio:** 100 lỗi/phút có thể là tình trạng tồi với 200 requests/phút, nhưng nhẹ hơn khi có 100.000 requests/phút. Khi đánh giá ảnh hưởng, thường cần **tỷ lệ lỗi kèm mẫu số**.
- **`rate(counter[5m])` làm mượt:** Có thể làm trễ điểm bùng phát so với log event; dùng nhiều cửa sổ để kiểm tra.
- **Histogram quantiles:** `histogram_quantile` là ước lượng từ buckets; p95 tổng service phải tính trên buckets được cộng đúng, không lấy trung bình p95 của pods.
- **Missing series:** “No data” không đồng nghĩa “0 lỗi”. Scrape failure, label sai hoặc retention có thể tạo khoảng trống.
- **Aggregation bias:** `sum` toàn cluster che các instance lỗi, `avg` có thể làm nhóm lưu lượng nhỏ bị đại diện quá mức.

### 7.2. Loki và sai lệch từ logging

- Log có thể thiếu do pipeline, sampling, rate limit, retention hoặc ứng dụng không ghi sự kiện.
- Số dòng `error` không đồng nghĩa số request 500; một request tạo nhiều dòng, nhiều lỗi nội bộ không trở thành 500.
- Labels quyết định cách Loki tìm streams; không dùng `trace_id` hoặc `request_id` cardinality cao làm indexed label một cách thiếu cân nhắc.
- Nội dung log mô tả **điều ứng dụng đã ghi**, không tự nó bảo đảm quan hệ nhân quả đầy đủ.

### 7.3. Tempo và giới hạn của traces

- Trace waterfall cho thấy **đường đi của request được ghi nhận**; spans thiếu có thể tạo khoảng trống trong cơ chế.
- Một trace lỗi là bằng chứng về **một request**. Không suy ra tỷ lệ toàn hệ thống nếu sampling không bảo đảm tính đại diện.
- Span status và HTTP status không luôn đồng nhất; cần kiểm tra conventions và instrumentation.
- Retry, async queues và propagation thiếu có thể khiến quan hệ parent–child không đầy đủ.

### 7.4. Grafana là công cụ trình bày và dẫn đường

- **Transformations** giúp join, rename, reduce hoặc tính toán trên kết quả truy vấn, **không chứng minh nhân quả**. Join series theo timestamp có thể tạo tương quan sai nếu khác sampling interval hoặc thiếu dữ liệu.
- **Time range và refresh** chỉ điều khiển truy vấn/xem lại; không phục hồi dữ liệu backend đã hết retention.
- **Variables** thuận lợi nhưng nếu hai nguồn dùng khác cách đặt tên `service`/`env`, một dashboard có thể vô tình so sánh hai nhóm khác nhau.
- **Quyền truy cập và data source credentials:** Người xem không đủ quyền có thể không thấy log/trace, dù metrics hiển thị. Thiếu quyền truy cập không phải bằng chứng không có lỗi.
- **Provisioning:** Quản lý version của dashboard/data sources qua file hoặc hạ tầng dưới dạng mã giúp cả nhóm dùng cùng định nghĩa panel, link và variable; nội dung provisioning không tự kiểm chứng giả thuyết.

## 8. Mẫu ghi chú điều tra dùng ngay trong incident

Có thể ghi một bảng “giả thuyết – bằng chứng – phản chứng” bên cạnh dashboard hoặc trong incident document:

| Giả thuyết | Dấu hiệu ủng hộ | Dấu hiệu phản bác / thiếu | Mức tin cậy hiện tại | Phép kiểm tra tiếp |
| --- | --- | --- | --- | --- |
| CPU quá tải gây 5xx | CPU và 5xx cùng tăng | Chưa thấy throttling; CPU tăng **sau** timeout trong một số mốc | Thấp | So sánh thời gian CPU saturation và 5xx theo từng instance |
| Database server truy vấn chậm | Lỗi có chữ “database” | Traces thấy thời gian query thấp, chủ yếu chờ pool | Thấp | Xem DB server latency, connection limits |
| Pool bị thu nhỏ gây chờ, rồi timeout | Diff config, pool pending, logs và traces phù hợp; can thiệp riêng cải thiện | Cần loại trừ khác biệt traffic còn lại | Cao, nhưng có điều kiện | Theo dõi thêm ở tải cao và tái hiện trong staging |

Các nhãn **thấp / trung bình / cao** ở đây là nhận định vận hành có giải thích, không phải xác suất đo được. Nếu một giả thuyết chưa được kiểm tra, ghi “chưa đủ dữ liệu” chính xác hơn việc gán độ tin cậy cao.

## 9. Bài tập thực hành và đáp án

### Bài 1 — Gắn nhãn mức suy luận

Cho các phát biểu:

A. “Tỷ lệ HTTP 5xx tại region `ap-southeast-1` tăng từ 0,3% lên 4%.”

B. “Tỷ lệ 5xx và CPU cùng tăng sau khi bắt đầu chương trình khuyến mãi.”

C. “Trace cho thấy 80% thời gian của request lỗi nằm ở bước chờ lấy kết nối.”

D. “Trong thử nghiệm cô lập cấu hình pool, thay đổi giới hạn từ 5 lên 30 trên nhóm canary khiến chờ kết nối và 5xx giảm, còn tải cùng mức.”

Hãy xếp A–D thành **triệu chứng**, **tương quan**, **bằng chứng cơ chế** hay **bằng chứng can thiệp**.

### Bài 2 — Bẻ lại một kết luận vội

Dashboard có các tín hiệu: p95 latency tăng, CPU tăng, autoscaler tạo thêm pods. Một người nhận định: “Autoscaler chính là nguyên nhân gây chậm”.

Hãy nêu **hai** giải thích khác và **ba** panels hoặc nguồn dữ liệu cần xem để kiểm tra.

### Bài 3 — Đọc biểu đồ đúng mẫu số

Service A có 5 HTTP 500 trong 100 requests/phút. Service B có 50 HTTP 500 trong 50.000 requests/phút. Nếu chỉ nhìn số lượng 500, service nào có vẻ nặng hơn? Nếu xét **error ratio**, service nào nặng hơn và tỷ lệ là bao nhiêu?

### Bài 4 — Đủ bằng chứng nguyên nhân chưa?

Rollback toàn bộ release làm error rate trở lại bình thường. Nhóm vận hành kết luận “một thay đổi cấu hình timeout là nguyên nhân duy nhất”. Kết luận đó có vững không? Hãy đề xuất cách kiểm tra thêm.

### Đáp án gợi ý

1. A = **triệu chứng**; B = **tương quan**; C = **bằng chứng cơ chế** của request được trace (chưa tự chứng minh nguyên nhân toàn hệ); D = **bằng chứng can thiệp** mạnh nếu điều kiện so sánh thực sự tương đương.
2. Autoscaling có thể **phản ứng** khi CPU/traffic tăng; hoặc request chậm do dependency làm tăng concurrency, kéo theo CPU và số pods. Cần xem request rate/latency theo timeline, autoscaler events và CPU throttling hoặc dependency latency/traces.
3. Chỉ nhìn số lỗi, B có 50 so với A có 5. Nhưng A = **5%**, B = **0,1%**; xét tỷ lệ thì A nặng hơn. Tác động tuyệt đối và tỷ lệ đều hữu ích, phục vụ hai câu hỏi khác nhau.
4. Chưa đủ. Rollback thay đổi nhiều thứ cùng lúc nên chỉ xác nhận **release liên quan**. Cần diff từng thay đổi, tìm dấu vết cơ chế, kiểm tra cấu hình trong staging hoặc canary với một biến được thay đổi có kiểm soát.

## 10. Checklist trước khi kết luận nguyên nhân từ Grafana

- [ ] Đã mô tả triệu chứng bằng metric và **mẫu số/đơn vị/khoảng thời gian** cụ thể.
- [ ] Đã xác minh time range, timezone, freshness, missing data và phạm vi labels.
- [ ] Đã phân nhóm theo version/zone/endpoint và tìm nhóm so sánh hợp lý.
- [ ] Đã gọi rõ **quan sát nào là tương quan**; chưa biến sự trùng khớp thành kết luận.
- [ ] Đã đề xuất các giả thuyết cạnh tranh và **dự đoán có thể phản bác**.
- [ ] Đã tìm bằng chứng ở metrics, logs, traces và sự kiện thay đổi phù hợp.
- [ ] Đã xét sampling, retention, quyền truy cập, các phép tổng hợp và giới hạn telemetry.
- [ ] Nếu đã can thiệp, đã phân biệt tác động của một thay đổi với rollback nhiều thay đổi.
- [ ] Kết luận đã có **cơ chế, phạm vi, mức tin cậy và điều còn chưa biết**.
- [ ] Dashboard/links và incident report đã được cập nhật để lần điều tra sau tái sử dụng.

## Kết luận

Tư duy dashboard là tiến trình **quan sát chính xác → so sánh có ngữ cảnh → đặt giả thuyết → tìm cơ chế → thử phản bác → xác nhận bằng kiểm tra phù hợp**. Grafana kết nối Prometheus, Loki, Tempo và các nguồn tương thích để giúp đi qua tiến trình ấy bằng panels, Explore, variables, transformations và links. Công cụ có thể rút ngắn hành trình từ triệu chứng đến bằng chứng; trách nhiệm phân biệt tương quan với nguyên nhân vẫn thuộc về người điều tra và chất lượng dữ liệu được thu thập.
