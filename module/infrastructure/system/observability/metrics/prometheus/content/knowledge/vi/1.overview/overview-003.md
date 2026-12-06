# Phân biệt metric, log, trace và phạm vi sử dụng Prometheus

## 1. Vì sao cần nhiều loại tín hiệu quan sát?

Một dịch vụ có thể vẫn trả lời yêu cầu nhưng ngày càng chậm, đôi lúc phát sinh lỗi hoặc tiêu thụ quá nhiều bộ nhớ. Để biết **hệ thống đang có vấn đề gì**, **sự kiện nào đã xảy ra** và **một yêu cầu cụ thể bị chậm ở đâu**, kỹ sư thường kết hợp ba loại tín hiệu quan sát (observability signals): **metric**, **log** và **trace**.

Prometheus tập trung vào **metric dạng chuỗi thời gian (time series)**: thu thập số đo định kỳ, gắn nhãn để phân tích theo chiều, truy vấn bằng PromQL và tạo quy tắc cảnh báo. Hiểu ranh giới giữa metric, log và trace giúp chọn đúng công cụ, giảm chi phí lưu trữ và tránh kỳ vọng Prometheus phải giải quyết những vấn đề nằm ngoài phạm vi của nó.

Sau bài này, người học có thể:

- Nhận biết loại tín hiệu từ một ví dụ thực tế và xác định câu hỏi mà tín hiệu đó trả lời tốt nhất.
- Giải thích Prometheus thu thập, lưu và truy vấn metric như thế nào, cũng như vì sao Prometheus không thay thế hệ thống log hoặc distributed tracing.
- Sử dụng ví dụ metric và PromQL để định vị sự cố ở mức dịch vụ; biết khi nào cần chuyển sang log hoặc trace.
- Chỉ ra các giới hạn cơ bản về độ chi tiết, cardinality, thời gian lưu và khả năng quan sát toàn hệ thống.

## 2. Metric, log và trace khác nhau ở đâu?

| Tiêu chí | Metric | Log | Trace |
| --- | --- | --- | --- |
| Bản chất | Giá trị định lượng gắn với thời điểm và các nhãn | Bản ghi của một sự kiện tại một thời điểm | Chuỗi các *span* mô tả hành trình và thời lượng các bước của một tác vụ/yêu cầu |
| Câu hỏi mạnh nhất | **Bao nhiêu, nhanh/chậm đến mức nào, xu hướng ra sao?** | **Điều gì cụ thể đã xảy ra và có thông tin chi tiết gì?** | **Yêu cầu đã đi qua đâu, bước nào gây độ trễ hoặc lỗi?** |
| Ví dụ | Số request/giây, tỷ lệ 5xx, CPU, độ trễ p95 | `payment failed: database timeout`, kèm thời gian và ngữ cảnh | Request đi từ gateway → checkout → payment → database, với thời lượng từng span |
| Đơn vị quan sát | Một chuỗi thời gian được xác định bởi tên metric và bộ nhãn | Một sự kiện/bản ghi | Một trace gồm nhiều span có quan hệ cha–con hoặc liên kết |
| Điểm mạnh | Phân tích xu hướng, tổng hợp nhiều instance, dashboard, cảnh báo | Điều tra lỗi cụ thể, xem thông điệp/stack trace, phục vụ kiểm toán khi được thiết kế phù hợp | Phân tích luồng phân tán, tìm nút thắt giữa dịch vụ và các bước gọi phụ thuộc |
| Giới hạn điển hình | Không giữ đầy đủ ngữ cảnh của từng request; nhãn nhiều giá trị gây bùng nổ chuỗi | Tìm và tổng hợp quy mô lớn có thể tốn tài nguyên; cấu trúc và độ đầy đủ phụ thuộc việc ghi log | Chi phí phụ thuộc số span, kích thước và chính sách lấy mẫu; trace bị thiếu có thể làm sai lệch bức tranh |

Ba tín hiệu **bổ sung nhau**. Một đồ thị tỷ lệ lỗi tăng không chỉ ra chính xác request nào lỗi; một dòng log lỗi không đủ để biết lỗi đó có phổ biến hay không; một trace chậm không tự chứng minh toàn bộ dịch vụ đang chậm.

### 2.1. Metric: số đo theo thời gian

Ví dụ API `checkout` công bố một chuỗi metric:

```text
http_requests_total{service="checkout",method="POST",route="/orders",code="200"} 1542
http_requests_total{service="checkout",method="POST",route="/orders",code="500"} 18
process_resident_memory_bytes{service="checkout"} 73400320
```

Mỗi mẫu gồm **tên metric**, **bộ nhãn** (labels) và **giá trị**; khi Prometheus scrape, mẫu được gắn mốc thời gian và lưu thành chuỗi thời gian. Hai dòng `http_requests_total` là **hai series khác nhau** vì nhãn `code` khác nhau. Thời gian và giá trị liên tục thay đổi theo lần scrape nhưng bộ nhãn định danh series vẫn giữ nguyên cho đến khi tập nhãn thay đổi.

Một vài loại metric thường dùng khi instrument ứng dụng:

| Loại | Ý nghĩa | Ví dụ | Cách đọc phù hợp |
| --- | --- | --- | --- |
| **Counter** | Giá trị thường tăng, có thể về 0 khi tiến trình khởi động lại | `http_requests_total` | Dùng `rate()`/`increase()` để suy ra tốc độ hoặc lượng tăng trong khoảng thời gian; tránh hiểu số tích lũy là request/giây |
| **Gauge** | Giá trị có thể tăng hoặc giảm | `process_resident_memory_bytes`, số request đang xử lý | Xem giá trị hiện tại, xu hướng hoặc tính tổng/trung bình khi có ý nghĩa |
| **Histogram** | Ghi nhận phân bố quan sát, thường là thời lượng hoặc kích thước; với classic histogram có các bucket cộng dồn cùng `_sum`, `_count` | `http_request_duration_seconds_bucket` | Dùng `rate()` trên các bucket rồi `histogram_quantile()` để ước lượng phân vị; có cả native histogram với cách biểu diễn/truy vấn tương ứng |
| **Summary** | Theo dõi số quan sát, tổng giá trị và có thể tính quantile phía ứng dụng | `rpc_duration_seconds` | Dùng `_sum`/`_count` để tính trung bình; quantile phía ứng dụng thường không thể cộng gộp trực tiếp giữa nhiều instance |

Một metric là **dãy mẫu số**, không phải bản ghi mọi lần gọi API. Nếu muốn xem payload của request lỗi hay stack trace, cần chuyển sang log; nếu muốn thấy lời gọi tới database đã chiếm bao nhiêu trong thời gian end-to-end, cần trace.

### 2.2. Log: bản ghi sự kiện

Ví dụ log có cấu trúc, sử dụng dữ liệu minh họa:

```json
{
  "timestamp": "2026-11-10T10:15:02Z",
  "level": "ERROR",
  "service": "checkout",
  "route": "/orders",
  "trace_id": "a71c9e02",
  "message": "payment authorization failed",
  "error_type": "UPSTREAM_TIMEOUT"
}
```

Log có thể nêu **loại lỗi, thông điệp, ngữ cảnh xử lý và mã tương quan**. Đặt `trace_id` hoặc `request_id` trong log giúp nối sự kiện với trace. Tuy nhiên, một dòng `ERROR` không cho biết tỷ lệ request lỗi trên toàn hệ thống; tổng hợp tỷ lệ theo thời gian là việc metric làm tốt hơn.

Log thường được gửi tới hệ thống như Loki, Elasticsearch/OpenSearch hoặc nền tảng log tương đương, nơi người dùng tra cứu các bản ghi cụ thể. Không đưa payload nhạy cảm, token hoặc dữ liệu cá nhân vào log một cách tùy tiện.

### 2.3. Trace: hành trình của một tác vụ

Với một lần đặt hàng, trace phân tán có thể như sau:

```text
Trace: POST /orders (tổng 890 ms)
├── gateway: route request           12 ms
└── checkout: create order          872 ms
    ├── inventory: reserve stock     65 ms
    ├── payment: authorize          730 ms
    │   └── payment → bank API       690 ms
    └── database: save order         34 ms
```

Các span mô tả thời điểm bắt đầu, thời lượng, thuộc tính, trạng thái và quan hệ của công việc. Thời gian span con có thể chồng lấp nhau, vì vậy **không được cộng tất cả thời lượng span** rồi mặc định bằng thời gian request. Trace cho thấy lời gọi ngân hàng chiếm phần lớn đường đi của request này. Muốn khẳng định đây là xu hướng chung, cần đối chiếu metric độ trễ và tỷ lệ lỗi của nhiều request.

Trace thường được thu thập, lấy mẫu và tra cứu bằng hệ thống như Tempo hoặc Jaeger. Không thể giả định mọi request đều có trace: tỷ lệ lấy mẫu, lỗi instrumentation và mất dữ liệu đều ảnh hưởng độ phủ.

## 3. Prometheus nằm ở đâu trong hệ thống quan sát?

Prometheus là một hệ thống **giám sát và cảnh báo dựa trên chuỗi thời gian**, nổi bật ở việc scrape metric qua HTTP, tìm target bằng service discovery, dùng nhãn để tổ chức series và sử dụng **PromQL** để truy vấn. Nó phù hợp để trả lời các câu hỏi về hành vi tổng hợp theo thời gian.

```mermaid
flowchart LR
    A[Ứng dụng / exporter<br/>endpoint /metrics] -->|HTTP scrape định kỳ| P[Prometheus<br/>TSDB và PromQL]
    D[Service discovery<br/>và relabeling] -->|xác định target / nhãn| P
    P -->|truy vấn| G[Grafana / dashboard]
    P -->|alerting rules| AM[Alertmanager]
    AM --> N[Kênh thông báo]
    A -.->|log| L[Hệ thống log]
    A -.->|span / trace| T[Hệ thống tracing]
```

Luồng cơ bản:

1. **Instrument:** ứng dụng phát metric hoặc exporter chuyển số đo hệ thống bên ngoài (ví dụ hệ điều hành, database) thành metric mà Prometheus hiểu.
2. **Discover và scrape:** Prometheus tìm target qua cấu hình tĩnh hoặc service discovery; relabeling có thể lọc, chọn và biến đổi nhãn/target. Prometheus thường **chủ động kéo** dữ liệu từ endpoint `/metrics` theo một chu kỳ, ví dụ 15 giây; đây là ví dụ cấu hình, không phải chu kỳ cố định của mọi hệ thống.
3. **Lưu trữ:** các mẫu được lưu trong TSDB cục bộ và được truy vấn theo thời gian, nhãn; có thể cấu hình retention và cơ chế tích hợp lưu trữ từ xa tùy nhu cầu.
4. **Phân tích:** dùng PromQL để tính tốc độ tăng, tổng theo dịch vụ, mức sử dụng tài nguyên và độ trễ. Recording rules có thể lưu kết quả biểu thức được tính định kỳ để tái sử dụng.
5. **Cảnh báo và hiển thị:** alerting rules đánh giá điều kiện; Alertmanager xử lý việc nhóm, định tuyến và gửi thông báo. Grafana có thể truy vấn Prometheus để xây dashboard, nhưng bản thân Prometheus cũng có giao diện truy vấn.

Điểm phân biệt quan trọng: **Prometheus thu thập và lưu metric**, còn log và trace đi qua các pipeline và hệ thống lưu trữ chuyên biệt. Chúng có thể hiển thị cạnh nhau trong Grafana hoặc một giao diện observability khác, nhưng không vì thế mà trở thành dữ liệu log/trace nằm trong Prometheus.

### 3.1. Ví dụ đọc một endpoint metrics

Giả sử exporter công bố:

```text
# HELP http_requests_total Total number of HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",route="/orders",method="POST",code="200"} 1542
http_requests_total{service="checkout",route="/orders",method="POST",code="500"} 18

# HELP http_request_duration_seconds HTTP request duration.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",route="/orders",le="0.1"} 80
http_request_duration_seconds_bucket{service="checkout",route="/orders",le="0.5"} 112
http_request_duration_seconds_bucket{service="checkout",route="/orders",le="+Inf"} 120
http_request_duration_seconds_sum{service="checkout",route="/orders"} 12.3
http_request_duration_seconds_count{service="checkout",route="/orders"} 120
```

Đây là một **ảnh chụp minh họa** của các bộ đếm tại một thời điểm, không phải bản ghi lịch sử hoặc dữ liệu thật. Các bucket của classic histogram là **cộng dồn**: `le="0.5"` đếm cả các quan sát đã thuộc bucket `le="0.1"`; `le="+Inf"` bằng tổng số quan sát. Giá trị `sum` đo tổng số giây quan sát được. Bộ đếm khởi động lại sau restart có thể nhỏ hơn mẫu trước, vì vậy truy vấn mức tăng phải tính đến counter reset.

Chỉ cần endpoint trả các số này là Prometheus đã có thể lưu và xử lý chúng; nó không nhận được body từng request hay danh sách các bước thực thi của request.

## 4. Những câu hỏi Prometheus trả lời tốt

| Câu hỏi vận hành | Cách tiếp cận bằng metric/Prometheus | Khi nào cần thêm tín hiệu |
| --- | --- | --- |
| API có tăng lỗi 5xx trong 5 phút gần đây? | Tính tốc độ/tỷ lệ lỗi từ counter request, nhóm theo `job`, `service` hoặc `route` | Log cho biết lỗi cụ thể; trace hỗ trợ tìm lời gọi phụ thuộc gây lỗi |
| p95 latency của API có vượt ngưỡng? | Tính phân vị từ histogram đã instrument; so sánh với mục tiêu SLO | Trace xác định bước chậm ở một số request đại diện |
| Pod hoặc instance nào đang dùng nhiều bộ nhớ? | Query gauge bộ nhớ theo `instance`, `pod` hoặc workload | Log runtime, profiling hoặc công cụ khác để tìm đối tượng cấp phát |
| Target có đang được Prometheus scrape thành công? | Xem `up`, số target trong trang Targets và các metric scrape | Log ứng dụng/exporter hoặc kết nối mạng để tìm nguyên nhân thất bại |
| Sau khi deploy, lưu lượng, lỗi và độ trễ có đổi? | So sánh xu hướng trên dashboard và metric gắn nhãn triển khai ổn định | Log/trace giúp giải thích nguyên nhân khi có hồi quy |
| Request `abc123` đã đi qua service nào? | Metric không lưu đầy đủ đường đi từng request | Tra trace bằng trace ID; dùng log tương quan để xem sự kiện |

Các truy vấn PromQL dưới đây giả sử dịch vụ **thực sự có** metric `http_requests_total`, `http_request_duration_seconds_bucket` và các nhãn `job`, `code` như ví dụ. Tên metric/nhãn phải được đối chiếu với instrumentation thực tế; không có tên chung duy nhất cho mọi framework.

**Tốc độ request mỗi giây trong 5 phút, cộng trên các instance API:**

```promql
sum(rate(http_requests_total{job="api"}[5m]))
```

`rate()` ước lượng tốc độ tăng mỗi giây của counter, có xử lý counter reset trong cửa sổ truy vấn. `sum()` cộng tốc độ từ các series khớp bộ lọc. Truy vấn trực tiếp `http_requests_total` chỉ cho giá trị tích lũy kể từ lúc bộ đếm được tạo/reset, không phải tốc độ hiện tại.

**Tỷ lệ lỗi HTTP 5xx:**

```promql
sum(rate(http_requests_total{job="api",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{job="api"}[5m]))
```

Biểu thức trả giá trị dạng tỷ lệ (`0.02` nghĩa là khoảng 2%). Nếu cửa sổ không có traffic hoặc không có series 5xx, cần diễn giải kết quả cẩn thận: phép chia có thể không tạo kết quả hữu ích khi mẫu số bằng 0, còn series không tồn tại không đồng nghĩa với một mẫu có giá trị 0. Dashboard/rule nên định nghĩa rõ cách xử lý trường hợp thiếu dữ liệu.

**Độ trễ p95 từ classic histogram, tổng hợp các instance:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

Kết quả là **ước lượng** p95 theo đơn vị giây từ ranh giới bucket; không phải thời gian chính xác của một request và không có nghĩa 95% request mất đúng thời lượng đó. Chỉ tổng hợp histogram cùng ý nghĩa và đơn vị; với classic histogram phải giữ nhãn `le` trong phép nhóm. Native histogram có biểu diễn và cách truy vấn khác.

**Tình trạng scrape của target:**

```promql
up{job="api"}
```

`up=1` nghĩa là lần scrape gần nhất của target thành công; `up=0` nghĩa là scrape thất bại. Nếu target biến mất khỏi service discovery, series có thể không còn xuất hiện. Vì vậy **không thấy `up`** khác với **nhìn thấy `up=0`**.

## 5. Quy trình phối hợp ba tín hiệu khi có sự cố

Giả sử người dùng phản ánh chức năng đặt hàng chậm sau một lần triển khai:

1. **Metric xác nhận phạm vi:** dashboard cho thấy request/giây gần như giữ nguyên nhưng p95 latency tăng từ khoảng 200 ms lên 900 ms, và tỷ lệ 5xx tăng. Kỹ sư nhóm series theo `service`, `route`, `instance` để xem ảnh hưởng nằm ở đâu.
2. **Log chỉ ra sự kiện:** lọc log của `checkout` trong khoảng thời gian bất thường, thấy các bản ghi `UPSTREAM_TIMEOUT` của bước thanh toán. Log giúp phân biệt timeout với validation error hay lỗi xác thực.
3. **Trace chỉ ra nút thắt:** mở trace của một request chậm (qua `trace_id` trong log hoặc liên kết tương quan) và thấy span gọi hệ thống thanh toán kéo dài. So sánh nhiều trace đại diện để tránh kết luận chỉ từ một request.
4. **Metric xác minh khắc phục:** sau khi xử lý phụ thuộc, quan sát p95, tỷ lệ lỗi và lưu lượng trở về vùng chấp nhận được trong khoảng thời gian đủ dài; đồng thời kiểm tra cảnh báo.

Với công cụ hỗ trợ **exemplar**, một điểm quan sát trong metric/histogram có thể kèm tham chiếu như trace ID để mở một trace liên quan. Exemplar đòi hỏi ứng dụng, pipeline lưu trữ và giao diện có hỗ trợ tương ứng; **không có nghĩa mọi mẫu metric đều mang theo trace**.

Đây cũng là lý do không nên gắn `trace_id` hay `request_id` thành **label** của một metric thông thường để tìm từng request. Mỗi giá trị ID mới tạo thêm series, khiến chi phí thu thập và lưu trữ tăng rất nhanh. ID riêng cho từng request phù hợp hơn trong log, span/trace hoặc exemplar được thiết kế đúng cách.

## 6. Ranh giới sử dụng Prometheus

### 6.1. Những bài toán Prometheus phù hợp

- Giám sát sức khỏe dịch vụ và hạ tầng: throughput, tỷ lệ lỗi, latency, CPU, bộ nhớ, hàng đợi và các chỉ báo sức bền của hệ thống.
- Dashboard vận hành và theo dõi SLI/SLO thông qua những biểu thức PromQL có định nghĩa ổn định.
- Alert dựa trên điều kiện định lượng, chẳng hạn tỷ lệ lỗi tăng bền vững trong nhiều phút, dung lượng đĩa sắp hết hoặc target scrape thất bại.
- Theo dõi nhiều instance/workload bằng service discovery, nhãn và phép tổng hợp; ghi lại biểu thức thường dùng qua recording rules.
- Tích hợp với Grafana, exporter, hệ thống cảnh báo và một số hệ thống lưu trữ dài hạn thông qua thành phần tích hợp phù hợp.

### 6.2. Những bài toán cần công cụ khác hoặc giải pháp bổ sung

| Nhu cầu | Vì sao chỉ dùng Prometheus chưa đủ | Hướng bổ sung |
| --- | --- | --- |
| Đọc stack trace, payload hoặc bản ghi lỗi cụ thể | Metric không chứa nội dung các sự kiện chi tiết | Centralized logging và tìm kiếm log |
| Xem hành trình end-to-end của một request xuyên microservice | Series metric là số liệu tổng hợp, không biểu diễn cây span | Distributed tracing và cơ chế truyền trace context |
| Điều tra chi tiết từng giao dịch hoặc kiểm toán bất biến | Scrape định kỳ và retention metric không bảo đảm lưu mọi event | Event/audit store được thiết kế cho mục đích đó |
| Giữ dữ liệu chi tiết trong nhiều tháng/năm trên quy mô rất lớn | TSDB cục bộ có giới hạn dung lượng, retention và quản trị | Thiết kế retention, downsampling/lưu trữ từ xa hoặc nền tảng mở rộng phù hợp |
| Phân tích vấn đề hiệu năng bên trong một hàm hoặc truy cập bộ nhớ | Metric tổng hợp không cho biết cấu trúc call stack/heap | Profiling và công cụ chẩn đoán runtime |

Prometheus mặc định vận hành với TSDB cục bộ. Có thể triển khai nhiều Prometheus độc lập vì mục đích dự phòng hoặc phân chia phạm vi; **một Prometheus đơn lẻ không tự trở thành hệ thống lưu trữ phân tán có khả năng mở rộng ngang vô hạn**. Nhu cầu tổng hợp dữ liệu giữa nhiều cụm hoặc lưu trữ dài hạn thường cần kiến trúc bổ sung, ví dụ remote write và những thành phần thích hợp. Không nên xem thời gian lưu metrics là cam kết lưu giữ sự kiện lịch sử đầy đủ.

Một số luồng công việc ngắn hạn khó bị scrape trước khi tiến trình kết thúc. Pushgateway có thể phù hợp với **một số batch job ngắn hạn được thiết kế đúng**, nhưng không nên dùng như giải pháp đẩy metric mặc định cho mọi service; vòng đời series và nhãn instance/job phải được quản lý cẩn thận.

### 6.3. Cardinality: giới hạn quan trọng của metric

Mỗi tổ hợp giá trị label là một series. Ví dụ metric `http_requests_total` có 40 `route`, 4 `method`, 6 `code` và 20 `instance` có thể tạo **tối đa 40 × 4 × 6 × 20 = 19.200 series** nếu mọi tổ hợp xuất hiện. Với classic histogram, mỗi bucket (cùng `_sum`, `_count`) cũng tạo những series tương ứng, khiến số series tăng thêm đáng kể.

Nguyên tắc thực hành:

- Dùng nhãn có tập giá trị được kiểm soát như `service`, `method`, `code`, `route` theo **mẫu tuyến** (`/orders/{id}`), không sử dụng URL thực tế chứa ID như `/orders/93822`.
- Tránh nhãn theo từng người dùng, session, UUID, request ID, trace ID hoặc giá trị thay đổi liên tục.
- Thiết kế số bucket histogram và chiều nhãn phù hợp với câu hỏi cần trả lời; không thêm chiều chỉ vì có sẵn dữ liệu.
- Dùng relabeling và giới hạn thu thập một cách có chủ đích, kiểm tra tỷ lệ series tăng và tài nguyên TSDB khi mở rộng số target.

**Độ phân giải cũng là một đánh đổi:** nếu scrape mỗi 15 giây, Prometheus quan sát các điểm tại nhịp đó; nó không tự lưu từng biến động xảy ra giữa hai lần scrape. Counter có thể ghi nhận lượng sự kiện tăng trong khoảng, nhưng không giữ nguyên thời điểm và ngữ cảnh của từng sự kiện. Những lỗi hiếm hoặc tăng đột biến rất ngắn cần thiết kế metric/cửa sổ cảnh báo và kết hợp log/trace phù hợp.

## 7. Chọn tín hiệu trước khi chọn công cụ

Khi tiếp nhận một câu hỏi vận hành, có thể dùng quy tắc sau:

| Câu hỏi đang cần trả lời | Tín hiệu ưu tiên | Ví dụ |
| --- | --- | --- |
| **Có vấn đề không? Bao nhiêu người dùng hoặc bao nhiêu request bị ảnh hưởng?** | Metric | Tỷ lệ lỗi, traffic, p95 latency, mức sử dụng tài nguyên |
| **Lỗi cụ thể nào đã xảy ra và hệ thống ghi nhận gì?** | Log | Exception, mã lỗi, ngữ cảnh xử lý, sự kiện truy cập |
| **Yêu cầu chậm hoặc hỏng ở bước nào trong các lời gọi phụ thuộc?** | Trace | Thời lượng các span từ gateway tới database |
| **Thay đổi đã khắc phục được trên toàn hệ thống chưa?** | Metric, đối chiếu log/trace khi cần | So sánh SLI trước/sau triển khai và điều tra các trường hợp còn lỗi |

### Bài tập vận dụng

Hệ thống đặt vé có ba dấu hiệu: (a) dashboard hiển thị tỷ lệ 5xx tăng từ 0,2% lên 4%; (b) một khách hàng gửi mã yêu cầu để hỏi vì sao đặt vé thất bại; (c) một request mất 2 giây nhưng kỹ sư chưa rõ dịch vụ nào chậm. Hãy chọn tín hiệu ưu tiên và giải thích.

**Gợi ý đáp án:** (a) dùng metric và PromQL để kiểm tra xu hướng, phân nhóm theo dịch vụ và xây cảnh báo; (b) dùng log theo request ID và trace nếu có để xác định lỗi cụ thể; (c) dùng trace để xem thời lượng từng span, sau đó đối chiếu metric để xem sự chậm trễ có phổ biến hay không.

**Ghi nhớ:** metric cho bức tranh định lượng theo thời gian; log cho ngữ cảnh của sự kiện; trace cho hành trình xử lý. Prometheus đảm nhiệm nhánh metric, đặc biệt mạnh ở scrape, nhãn, PromQL, rules và TSDB; một hệ thống observability tốt liên kết cả ba tín hiệu theo câu hỏi vận hành cần giải quyết.
