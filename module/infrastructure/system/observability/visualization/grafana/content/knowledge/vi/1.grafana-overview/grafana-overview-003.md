# Phân biệt Grafana với nơi thu thập và lưu trữ metric, log, trace

## Mục tiêu bài học

Khi bắt đầu quan sát một hệ thống, câu hỏi thường gặp là: “Đã cài Grafana rồi, tại sao dashboard vẫn không có dữ liệu?”. Nguyên nhân nằm ở việc nhầm lẫn **công cụ truy vấn, hiển thị** với **hệ thống tạo, thu thập và lưu trữ** dữ liệu quan sát (telemetry).

Sau bài này, người học có thể:

- Phân biệt các lớp **instrumentation → collection → storage/query backend → visualization/analysis** trong hệ thống observability.
- Giải thích trách nhiệm của **Grafana**, **Prometheus**, **Loki**, **Tempo**, và các collector như **Grafana Alloy** hoặc **OpenTelemetry Collector**.
- Theo dõi đường đi của **metrics, logs, traces** từ ứng dụng đến dashboard hoặc Explore; chọn đúng nơi kiểm tra khi tín hiệu bị thiếu.
- Nhận diện phần cấu hình mà Grafana lưu trữ và dữ liệu telemetry mà backend chuyên dụng lưu trữ.

Phạm vi: Grafana làm lớp truy vấn và trực quan hóa nhiều nguồn dữ liệu để phân tích sự cố; các công cụ minh họa là Prometheus (metrics), Loki (logs), Tempo (traces) cùng collector tương thích. Các triển khai dùng backend khác vẫn tuân theo cách phân vai tương tự.

## 1. Bốn vai trò thường bị nhầm lẫn

Một hệ thống observability hoàn chỉnh thường có bốn vai trò. Trong thực tế, một sản phẩm có thể kiêm nhiều vai trò, nên cần phân biệt **chức năng** trước khi gán tên sản phẩm.

| Vai trò | Trả lời câu hỏi | Ví dụ | Điều gì xảy ra nếu thiếu? |
| --- | --- | --- | --- |
| **Tạo tín hiệu (instrumentation)** | Dữ liệu quan sát nào được sinh ra, có thuộc tính gì? | Ứng dụng expose endpoint `/metrics`; ghi log; OpenTelemetry SDK tạo spans | Collector không thể tự biết đầy đủ số request nghiệp vụ, stack trace hoặc luồng gọi mà ứng dụng chưa đo/ghi |
| **Thu thập và chuyển tiếp (collection/pipeline)** | Dữ liệu được lấy/nhận, lọc, gắn nhãn và gửi đi thế nào? | Prometheus scrape; Grafana Alloy; OpenTelemetry Collector; log shipper | Dữ liệu nằm lại trong ứng dụng/host hoặc không đến được backend |
| **Tiếp nhận, lưu trữ, truy vấn (backend)** | Dữ liệu nằm ở đâu, giữ bao lâu, truy vấn bằng ngôn ngữ nào? | Prometheus TSDB/Mimir cho metrics; Loki cho logs; Tempo cho traces | Grafana không có dữ liệu lịch sử để truy vấn, dù dashboard được tạo đúng |
| **Truy vấn, tương quan và trình bày (frontend)** | Người vận hành xem, đối chiếu, điều tra và chia sẻ kết quả bằng cách nào? | **Grafana** với data sources, Explore, dashboards, panels, links và alerting | Dữ liệu có thể vẫn đang được thu thập/lưu ở backend, nhưng thiếu giao diện hợp nhất để phân tích |

**Điểm cốt lõi:** Trong mô hình Grafana tự quản lý (self-managed), Grafana chủ yếu **kết nối đến backend và gửi truy vấn** để lấy dữ liệu rồi hiển thị. Việc tạo dashboard **không khiến Grafana tự thu thập request, đọc log ứng dụng hoặc lưu traces**.

Grafana có cơ sở dữ liệu riêng để quản lý **dashboard, tổ chức, người dùng, cấu hình data source, quy tắc cảnh báo và các metadata khác**. Điều đó khác với việc lưu kho telemetry của ứng dụng. Một số tính năng có thể duy trì dữ liệu trạng thái hoặc cache tùy phiên bản/cấu hình; chúng không thay thế backend metrics, logs, traces.

## 2. Ba loại tín hiệu: metric, log, trace

| Tín hiệu | Dạng dữ liệu điển hình | Trả lời tốt nhất câu hỏi | Backend thường dùng | Ngôn ngữ truy vấn |
| --- | --- | --- | --- | --- |
| **Metric** | Giá trị số theo thời gian, kèm labels; ví dụ số request, tỷ lệ lỗi, độ trễ | **Khi nào, bao nhiêu, xu hướng ra sao?** | Prometheus, Mimir hoặc nguồn metrics tương thích | PromQL (với Prometheus/Mimir) |
| **Log** | Bản ghi sự kiện có timestamp và nội dung/thuộc tính; ví dụ lỗi kết nối DB | **Sự kiện cụ thể nào đã xảy ra?** | Loki hoặc backend logs tương thích | LogQL (với Loki) |
| **Trace** | Một chuỗi spans có quan hệ cha–con của một yêu cầu đi qua các dịch vụ | **Yêu cầu đi qua đâu, bước nào chậm hoặc lỗi?** | Tempo hoặc backend distributed tracing tương thích | TraceQL (với Tempo) |

Ví dụ: hệ thống `checkout-api` bắt đầu trả HTTP 500. Metric cho thấy tỷ lệ lỗi tăng lúc 09:10; log ghi `database connection timeout`; trace chỉ ra span gọi `payments-db` mất nhiều thời gian. Ba tín hiệu hỗ trợ nhau, nhưng **không thể suy ra tất cả thông tin của tín hiệu này từ tín hiệu khác**.

### Sơ đồ luồng dữ liệu

```mermaid
flowchart LR
    M["Ứng dụng / exporter<br/>expose metrics"] -->|HTTP scrape| P["Prometheus<br/>thu thập + lưu metrics"]
    L["Ứng dụng / host<br/>ghi logs"] --> A["Alloy / OTel Collector<br/>nhận, xử lý, chuyển tiếp"]
    T["Ứng dụng có tracing SDK<br/>xuất spans qua OTLP"] --> A
    A -->|push logs| K["Loki<br/>lưu + truy vấn logs"]
    A -->|push traces| E["Tempo<br/>lưu + truy vấn traces"]
    G["Grafana<br/>Explore / Dashboard / Alerting"] -.->|PromQL| P
    G -.->|LogQL| K
    G -.->|TraceQL| E
```

Các mũi tên nét liền biểu thị **luồng gửi/thu thập dữ liệu**; các mũi tên nét đứt biểu thị **Grafana truy vấn backend khi người dùng mở panel hoặc Explore**. Hình vẽ là một phương án triển khai, không phải cấu hình bắt buộc: Alloy có thể scrape metrics và chuyển bằng remote write đến hệ lưu trữ metrics; Prometheus cũng có thể gửi dữ liệu tới backend metrics bên ngoài.

### Một phân biệt quan trọng: Prometheus kiêm hai vai trò

Prometheus server trong cấu hình phổ biến **tự scrape metrics từ targets và lưu mẫu trong TSDB của nó**. Do đó, Prometheus vừa là thành phần collection vừa là backend metrics. Ngược lại, Loki thường **nhận logs do agent/collector đẩy vào**; Tempo thường **nhận spans qua tracing pipeline**. Không nên áp dụng máy móc cách Prometheus scrape `/metrics` cho log hoặc trace.

## 3. Đi theo từng loại tín hiệu từ ứng dụng tới Grafana

### 3.1. Metrics: ứng dụng → Prometheus → Grafana

Giả sử ứng dụng `checkout-api` công bố counter `http_requests_total` với nhãn `status`. Prometheus được cấu hình khám phá target và định kỳ scrape endpoint metrics. Nó ghi các mẫu theo timestamp vào kho chuỗi thời gian, hỗ trợ truy vấn PromQL. Khi panel Grafana được tải, data source Prometheus nhận truy vấn, thực thi tại backend và trả về kết quả.

Ví dụ truy vấn tính **số request HTTP 5xx mỗi giây** trung bình trên cửa sổ 5 phút:

```promql
sum(
  rate(http_requests_total{job="checkout-api", status=~"5.."}[5m])
)
```

Giải thích:

1. `http_requests_total` là một counter tăng dần do ứng dụng hoặc exporter phát ra.
2. `status=~"5.."` chỉ chọn các series có mã HTTP 5xx.
3. `rate(...[5m])` ước lượng tốc độ tăng counter theo giây trong 5 phút.
4. `sum(...)` cộng kết quả của các series phù hợp.

**Lưu ý:** Tên metric và nhãn `job`, `status` ở đây là giả định của ví dụ; hệ thống thật có thể dùng `http_server_requests_seconds_count`, `http_response_status_code` hoặc tên theo bộ thư viện instrumentation. Kiểm tra tên/labels thực tế trong Prometheus trước khi sao chép truy vấn.

| Tác vụ | Nơi chịu trách nhiệm |
| --- | --- |
| Ghi nhận số HTTP request | Ứng dụng / exporter |
| Scrape endpoint metrics định kỳ | Prometheus (hoặc collector được cấu hình scrape) |
| Lưu samples và quyết định retention | Prometheus TSDB hoặc backend metrics được dùng |
| Tính `rate`, `sum` bằng PromQL | Query engine của backend metrics |
| Hiển thị đường biểu diễn, chọn khoảng thời gian và variable | Grafana |

Có thể dùng **Grafana Explore** thử PromQL trước, sau đó đưa truy vấn đã đúng vào một time-series panel. Nếu target scrape bị `DOWN` hoặc không phát metric, sửa dashboard không làm mẫu dữ liệu xuất hiện.

### 3.2. Logs: ứng dụng → collector → Loki → Grafana

Ứng dụng ghi log ra stdout, journal hoặc file. Collector (ví dụ Grafana Alloy) đọc nguồn đã cấu hình, có thể gắn thông tin dịch vụ/môi trường và chuyển logs tới Loki. Loki tiếp nhận và lưu nội dung log theo các chunks, đồng thời lập chỉ mục chủ yếu theo **labels của log streams**, không lập chỉ mục toàn bộ nội dung từng dòng.

Một log minh họa:

```json
{
  "time": "2026-01-15T09:10:05Z",
  "level": "error",
  "service": "checkout-api",
  "message": "database connection timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Ví dụ LogQL lọc các dòng có chữ `timeout` trong stream đã gắn label `service`:

```logql
{service="checkout-api"} |= "timeout"
```

Để đếm các dòng phù hợp trong cửa sổ 5 phút:

```logql
sum(
  count_over_time({service="checkout-api"} |= "timeout" [5m])
)
```

Trong câu lệnh thứ hai, có thể viết `{service="checkout-api"} |= "timeout" [5m]` thành bộ lọc LogQL kèm range selector; kết quả là **số dòng log**, không mặc nhiên bằng số yêu cầu thất bại (một request có thể sinh nhiều dòng, hoặc không có dòng nào).

**Cần phân biệt:** Label `service` chỉ có nếu pipeline thực sự tạo/ánh xạ label đó. Với OpenTelemetry, tên thuộc tính nguồn có thể là `service.name` và được chuyển sang dạng khác khi lưu vào Loki. Không lấy ví dụ này làm lời khẳng định rằng mọi hệ thống đều có cùng tên label.

Dữ liệu như `trace_id` thường có cardinality rất cao; không nên tự ý biến nó thành **indexed label** của Loki. Có thể giữ trong nội dung log hoặc structured metadata rồi cấu hình liên kết sang trace ở Grafana.

### 3.3. Traces: instrumentation → collector → Tempo → Grafana

Tracing đòi hỏi ứng dụng được instrument để phát sinh spans và **truyền trace context giữa các dịch vụ**. Thư viện OpenTelemetry hoặc cơ chế instrumentation phù hợp tạo trace, xuất spans qua giao thức như OTLP tới collector; collector chuyển spans đến Tempo. Tempo tổ chức, lưu và phục vụ truy vấn trace.

Ví dụ một request có cấu trúc:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
POST /checkout                       920 ms
  ├─ validate-cart                    35 ms
  ├─ reserve-inventory               110 ms
  └─ charge-payment                  760 ms
       └─ query payments-db          710 ms
```

Trong Explore, data source Tempo có thể tìm spans lỗi thuộc dịch vụ bằng TraceQL:

```traceql
{ resource.service.name = "checkout-api" && span:status = error }
```

Trace cho thấy quan hệ giữa các bước và độ trễ của từng span. Grafana hiển thị waterfall/trace detail được trả về từ backend; Grafana **không tự suy ra** các spans này từ biểu đồ CPU hay từ log nếu ứng dụng chưa được instrument và gửi trace.

Một hệ thống có thể dùng **sampling** để chỉ giữ một phần traces; vì vậy metrics có thể cho thấy 1.000 request lỗi nhưng Tempo chỉ lưu traces của một tập con. Việc thiếu một trace cụ thể cần kiểm tra propagation, sampling, collector và retention trước khi kết luận rằng Grafana hỏng.

## 4. Grafana thực sự chịu trách nhiệm về điều gì?

Trong module thiết kế dashboard Grafana, các chức năng sau thuộc lớp truy vấn/trực quan hóa hoặc cấu hình vận hành Grafana:

| Thành phần Grafana | Chức năng | Không nên hiểu nhầm thành |
| --- | --- | --- |
| **Data source** | Khai báo kết nối đến URL/backend, phương thức xác thực, lựa chọn plugin và tùy chọn truy vấn | Nơi chứa bản sao của toàn bộ metrics/logs/traces |
| **Explore** | Thử và điều chỉnh PromQL, LogQL, TraceQL; điều tra dữ liệu tức thời | Bộ thu thập telemetry từ máy chủ |
| **Dashboard / panel** | Chạy truy vấn theo time range/refresh rồi trình bày bảng, biểu đồ, logs, v.v. | Kho lưu lịch sử thay cho backend |
| **Variables** | Chọn `env`, `service`, `cluster` để tái sử dụng dashboard | Lệnh thay đổi nhãn trong dữ liệu đã lưu |
| **Transformations** | Biến đổi hoặc kết hợp kết quả truy vấn phục vụ hiển thị | Công cụ sửa dữ liệu gốc trong Prometheus/Loki/Tempo |
| **Data links / correlations** | Điều hướng từ metric sang log/trace, hoặc từ log có trace ID sang Tempo | Tự tạo logs/traces còn thiếu trong pipeline |
| **Grafana Alerting** | Đánh giá quy tắc trên dữ liệu nguồn được hỗ trợ, quản lý liên hệ/chính sách thông báo | Thay thế mọi cơ chế thu thập và lưu trữ; mọi quy tắc cảnh báo đều nằm trong Grafana |
| **Provisioning** | Quản lý data sources, dashboards và một số cấu hình bằng file/IaC | Cấu hình tự động kho lưu telemetry ngoài Grafana |
| **Quyền truy cập** | Phân quyền Grafana theo tổ chức, folder, dashboard và tính năng/edition | Bảo đảm mặc nhiên quyền ở Grafana kiểm soát trực tiếp mọi truy cập vào backend |

Khi dùng Grafana, mỗi data source thực chất là **một kết nối đến nơi dữ liệu đang nằm**. Một dashboard hoàn toàn có thể có ba panels khác nhau: một truy vấn Prometheus, một truy vấn Loki, một truy vấn Tempo. Các truy vấn được thực thi tại backend liên quan; tính khả dụng của dữ liệu phụ thuộc vào backend, mạng, credentials, time range và pipeline thu thập.

Grafana Alerting và backend cũng có thể có **các cơ chế rule khác nhau**: ví dụ Prometheus có recording/alerting rules riêng. Cần biết rule hiện được thực thi và lưu ở đâu trước khi xử lý cảnh báo mất tín hiệu.

### Ngoại lệ cần hiểu đúng: Grafana Cloud

**Grafana OSS/self-managed** là ứng dụng frontend có thể kết nối tới các backend do bạn vận hành. **Grafana Cloud** là dịch vụ rộng hơn, có thể cung cấp cả các backend metrics, logs và traces được quản lý. Khi nói “đưa dữ liệu vào Grafana Cloud”, dữ liệu thực tế đi vào **dịch vụ backend được Cloud cung cấp**, chứ không phải một dashboard tự biến thành cơ sở dữ liệu. Không áp dụng câu “Grafana không lưu telemetry” một cách tuyệt đối cho toàn bộ sản phẩm Grafana Cloud.

## 5. Phân tích sự cố bằng cả ba tín hiệu

Tình huống: sau khi triển khai phiên bản mới, p95 latency của `checkout-api` tăng đột ngột và người dùng gặp HTTP 500.

1. **Bắt đầu với metrics:** Mở panel độ trễ/tỷ lệ lỗi, chọn khoảng thời gian xảy ra sự cố và giá trị `service=checkout-api`. Xác định mốc bắt đầu và phạm vi ảnh hưởng. Nếu cần, kiểm tra lại truy vấn ở Explore với data source Prometheus.
2. **Sang logs:** Giữ cùng khoảng thời gian và nhãn dịch vụ tương ứng; truy vấn Loki để xem `timeout`, `error` hoặc exception. Lọc đúng log stream trước khi tìm chuỗi nội dung.
3. **Đi vào traces:** Lấy `trace_id` trong log hoặc exemplar gắn với metric (nếu có); dùng data link/derived field để mở Tempo. Kiểm tra span nào tiêu tốn thời gian hoặc có lỗi.
4. **Đối chiếu nguyên nhân:** Nếu trace cho thấy `payments-db` bị nghẽn, kiểm tra metrics kết nối DB, logs của DB và sự kiện triển khai trước khi kết luận.
5. **Giữ kết quả:** Tạo hoặc điều chỉnh dashboard/annotations/links phục vụ những lần điều tra tiếp theo; sửa lỗi tại ứng dụng, hệ thống phụ thuộc hoặc pipeline có vấn đề.

**Tương quan không tự xuất hiện.** Để điều hướng thuận lợi giữa ba tín hiệu, hệ thống cần thống nhất mốc thời gian, nhãn dịch vụ/môi trường, trace context và trường `trace_id`; đồng thời cấu hình data links, derived fields hoặc correlations tương ứng trong Grafana. Exemplar trên metric chỉ xuất hiện khi pipeline metrics hỗ trợ và thực sự gửi exemplar.

### Một bản đồ chẩn đoán nhanh

| Hiện tượng | Kiểm tra đầu tiên | Thành phần thường phải sửa |
| --- | --- | --- |
| Grafana không kết nối được data source | Endpoint, DNS, TLS, quyền truy cập, xác thực, health check | Kết nối Grafana ↔ backend |
| Data source báo kết nối tốt nhưng panel metrics không có dữ liệu | Time range, PromQL, tên metric/labels thực, Prometheus targets và scrape status | Truy vấn hoặc đường thu thập metrics |
| Không tìm thấy log mới | Collector còn đọc đúng file/stdout không, labels, tenant, đẩy log đến Loki, time range | Pipeline logging / Loki |
| Trace không xuất hiện | Instrumentation, context propagation, OTLP endpoint, collector, sampling, retention | Pipeline tracing / Tempo |
| Có log và trace nhưng không nhảy qua lại được | Có trace ID hợp lệ không; mapping và derived fields/data links đúng chưa | Cấu hình tương quan Grafana và telemetry metadata |
| Dashboard biến mất sau triển khai lại | Grafana database bền vững chưa; provisioning và nơi lưu JSON/dashboard | Cấu hình/metadata Grafana |
| Dashboard bị chậm khi mở | Chi phí truy vấn, range quá rộng, số series/log streams, backend load, refresh interval | Query design và năng lực backend; đôi khi cấu hình panel |

Không nên chỉ dựa vào một thông báo “No data” để kết luận nguyên nhân. Hãy phân biệt **không thu được dữ liệu**, **không lưu/không giữ dữ liệu**, **truy vấn sai**, và **Grafana hiển thị sai ngữ cảnh**.

## 6. Trách nhiệm khi triển khai và vận hành

Khi thiết kế observability, cần ra quyết định tại đúng lớp:

- **Instrumentation:** Chọn metric names, labels và độ hạt; định dạng logs; tạo spans; gắn `service.name`, environment và trace context. Tránh đưa thông tin nhạy cảm vào log hoặc attributes.
- **Collection:** Chọn scrape hay push; xác định endpoint, quyền truy cập, retry/buffering, lọc dữ liệu, xử lý nhãn, giới hạn lưu lượng. Alloy/OTel Collector có thể xử lý nhiều loại tín hiệu, nhưng chỉ những pipeline đã khai báo mới hoạt động.
- **Storage:** Đặt retention, khả năng mở rộng, giới hạn cardinality/ingestion, phân vùng tenant, chính sách truy cập và chi phí. Prometheus TSDB, Loki và Tempo có cơ chế lưu/truy vấn khác nhau.
- **Grafana:** Khai báo data sources; thiết kế dashboards, variables, transformations; chuẩn hóa liên kết giữa các tín hiệu; cấu hình quyền, provisioning và quy tắc cảnh báo phù hợp.

Cần đặc biệt lưu ý **retention**: việc chỉnh time picker trong Grafana từ “1 giờ” sang “30 ngày” **không thể làm xuất hiện** dữ liệu đã bị backend xóa do quá hạn lưu trữ.

### Những kết luận dễ sai

| Nhận định | Đánh giá | Vì sao? |
| --- | --- | --- |
| “Cài Grafana là tự có metrics, logs và traces.” | **Sai** | Cần instrumentation, collection, backend và kết nối tương ứng |
| “Prometheus chỉ vẽ biểu đồ.” | **Sai** | Prometheus server thường scrape và lưu metrics, đồng thời cung cấp PromQL |
| “Loki lưu logs và index toàn bộ văn bản log như một full-text index.” | **Sai** | Loki chủ yếu index labels; vẫn tìm được nội dung dòng log trong các streams đã chọn |
| “Tempo sinh trace chỉ nhờ biết URL của ứng dụng.” | **Sai** | Phải có nguồn traces và đường ingestion phù hợp |
| “Grafana lưu dashboard nên cũng lưu hết mẫu dữ liệu được vẽ.” | **Sai** | Metadata/dashboard và telemetry là hai loại dữ liệu khác nhau |
| “Ba tín hiệu luôn liên kết với nhau tự động.” | **Sai** | Cần metadata chung, propagation và cấu hình correlation; có thể chịu ảnh hưởng sampling |
| “Grafana có thể truy vấn nguồn không thuộc hệ sinh thái LGTM.” | **Đúng** | Data source plugin hỗ trợ nhiều backend tương thích khác |

## 7. Bài thực hành tư duy và tự kiểm tra

**Bài 1 — Phân vai.** Đội vận hành có 3 công cụ: `Grafana`, `Prometheus`, `Alloy`. Ứng dụng đã expose `/metrics`. Hãy chỉ ra công cụ nào có thể scrape và lưu metrics trong cấu hình Prometheus thông thường, công cụ nào có thể tạo pipeline chuyển telemetry, công cụ nào hiển thị panel.

**Bài 2 — Tìm chỗ đứt.** Panel HTTP 5xx có biểu đồ, nhưng Explore của Loki không tìm thấy log `timeout`. Hãy nêu ít nhất ba nguyên nhân có thể xảy ra ngoài việc “dashboard bị lỗi”.

**Bài 3 — Chọn loại tín hiệu.** Để trả lời “Số request lỗi trong 5 phút vừa qua là bao nhiêu?”, “Exception cụ thể là gì?” và “Bước nào trong call chain chậm nhất?”, hãy ghép lần lượt với loại tín hiệu phù hợp.

**Bài 4 — Đánh giá nhận định.** Nếu đổi time picker thành 90 ngày mà không thấy dữ liệu cũ hơn 15 ngày, việc tạo một dashboard mới có giải quyết được không? Cần kiểm tra gì?

**Đáp án tham khảo:**

1. Prometheus thường scrape và lưu time series; Alloy là collector/pipeline có thể được cấu hình scrape/forward; Grafana truy vấn, hiển thị kết quả.
2. Ví dụ: collector không đọc đúng nguồn log; logs không đến Loki; chọn sai time range hoặc label; pipeline làm rơi logs; backend đã hết retention; hoặc thực tế không có dòng log `timeout`.
3. Lần lượt: **metrics → logs → traces**.
4. Không. Kiểm tra retention và khả năng truy xuất lịch sử tại backend metrics/logs/traces, phạm vi thời gian và truy vấn; dashboard không phục hồi dữ liệu đã hết hạn.

## 8. Ghi nhớ và đọc thêm

Một cách kiểm tra vai trò là đặt ba câu hỏi cho từng thành phần: **Ai lấy dữ liệu từ ứng dụng? Ai chịu trách nhiệm giữ dữ liệu và thực thi truy vấn? Ai giúp con người xem và phân tích kết quả?** Với một triển khai phổ biến: Prometheus scrape/lưu metrics, collector gửi logs/traces vào Loki/Tempo, và Grafana truy vấn tất cả qua data sources để xây dựng hành trình điều tra sự cố.

Nguồn tham khảo chính thức:

- [Grafana — Data sources](https://grafana.com/docs/grafana/latest/datasources/)
- [Prometheus — Overview](https://prometheus.io/docs/introduction/overview/)
- [Grafana Loki — Overview](https://grafana.com/docs/loki/latest/get-started/overview/)
- [Grafana Tempo — Documentation](https://grafana.com/docs/tempo/latest/)
- [Grafana Alloy — Introduction](https://grafana.com/docs/alloy/latest/introduction/)
