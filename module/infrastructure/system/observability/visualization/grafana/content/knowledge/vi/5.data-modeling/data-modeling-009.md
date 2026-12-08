# Đọc dữ liệu trả về trước khi chọn loại panel

> **Chương:** Mô hình dữ liệu  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Khi một truy vấn trong Grafana trả về dữ liệu, bước tiếp theo không nên là chọn ngay loại biểu đồ đẹp mắt nhất. Cần xem **dữ liệu có những trường nào, trường nào là thời gian, kiểu số hay chuỗi, có bao nhiêu dòng/series, có giá trị thiếu và có đúng đơn vị hay không**. Sau khi đọc đúng cấu trúc và ý nghĩa của kết quả, người học mới chọn được Time series, Stat, Table, Logs, Trace view hoặc visualization khác.

Ví dụ: cùng một hệ thống checkout, kết quả "42 request/giây ở 10:00" thích hợp với biểu đồ chuỗi thời gian; log `{"level":"error","trace_id":"..."}` cần xem như sự kiện; còn trace gồm nhiều span cần giao diện theo quan hệ và thời lượng. Cố ép cả ba vào một kiểu panel có thể làm mất ngữ cảnh điều tra.

**Mục tiêu học tập:** Sau bài này, người học có thể đọc kết quả trong Explore và Panel inspector, nhận diện kiểu dữ liệu và cấu trúc **Grafana data frame**, phân biệt time series/table/log/trace, tìm các sai lệch thường gặp trước khi vẽ, sử dụng transformation khi thực sự cần và giải thích vì sao chọn từng loại panel.

## 1. Luồng dữ liệu từ truy vấn tới panel

Grafana thường gửi truy vấn tới **data source** (Prometheus, Loki, Tempo hoặc hệ tương thích), nhận kết quả, chuyển kết quả thành cấu trúc dữ liệu có thể hiển thị, áp dụng transformation (nếu có) rồi mới dùng visualization để vẽ. Tùy plugin và định dạng truy vấn, các bước chuyển đổi nội bộ có thể khác nhau; điều quan trọng là phải kiểm tra **dữ liệu tại ranh giới trước khi vẽ**.

~~~mermaid
flowchart TD
    Q["Câu hỏi cần trả lời"] --> D["Data source + truy vấn"]
    D --> R["Kết quả: fields / rows / series / metadata"]
    R --> I["Đọc dữ liệu: Inspect / Explore"]
    I --> C{"Kiểu dữ liệu và ý nghĩa đúng chưa?"}
    C -->|"Chưa"| F["Sửa query, filter, thời gian, nhãn, đơn vị"]
    F --> D
    C -->|"Rồi"| T["Transformation nếu cần"]
    T --> V["Chọn visualization và field options"]
    V --> X["Đối chiếu panel với câu hỏi và dữ liệu gốc"]
~~~

Mỗi lớp có một trách nhiệm riêng:

| Lớp | Chức năng | Ví dụ cần kiểm tra |
|---|---|---|
| **Data source / query** | Chọn và tổng hợp dữ liệu gốc | Đang tính rate, count hay percentile? |
| **Kết quả truy vấn** | Trả những giá trị có cấu trúc | Có trường `Time`, `Value`, `service` và đúng nhãn không? |
| **Transformation** | Lọc, ghép, rút gọn hoặc sắp xếp kết quả | Có làm mất timestamp, đổi số thành chuỗi hoặc nhân bản dòng không? |
| **Visualization** | Mã hóa dữ liệu thành đường, cột, ô số, bảng, waterfall... | Cách hiển thị có phù hợp bản chất dữ liệu không? |
| **Field options** | Đơn vị, số thập phân, legend, ngưỡng, màu, mapping | `0.02` là tỷ lệ 2% hay số lượng 0,02? |

Một hình vẽ trông hợp lý **không chứng minh truy vấn đúng**. Nếu query đếm nhầm request, gộp sai nhãn hoặc sai múi giờ, visualization vẫn có thể tạo ra biểu đồ đẹp nhưng dẫn người vận hành tới kết luận sai.

## 2. Grafana data frame: cách đọc các trường và dòng

Grafana dùng khái niệm **data frame** để biểu diễn dữ liệu cho visualization. Có thể hình dung một frame như một tập **field (cột)** cùng số lượng giá trị theo vị trí; mỗi field có **tên, kiểu dữ liệu, tập giá trị** và đôi khi thêm nhãn, cấu hình hiển thị hoặc metadata. Một truy vấn có thể trả về **nhiều frame**.

Ví dụ khung dữ liệu giả định sau khi truy vấn metric:

| Time | service | requests_per_second |
|---|---|---:|
| 10:00:00 | checkout | 42 |
| 10:00:00 | payment | 15 |
| 10:01:00 | checkout | 55 |
| 10:01:00 | payment | *null* |

Đọc bằng câu hỏi cụ thể:

- **Time:** timestamp đại diện cho điểm quan sát; cần biết múi giờ hiển thị và khoảng thời gian truy vấn.
- **service:** trường phân nhóm; không phải đơn vị đo.
- **requests_per_second:** trường số, đại lượng tính bằng request/giây.
- **null:** một giá trị thiếu tại điểm đó; **không đồng nghĩa 0 request/giây**.
- **Nhiều service cùng timestamp:** một dòng cho mỗi cặp thời gian–service; khi chuyển sang biểu đồ, cần xác định mỗi service là một chuỗi riêng hay sẽ được tổng hợp.

### Những kiểu field thường gặp

| Kiểu | Ví dụ | Cách nghĩ khi dựng panel |
|---|---|---|
| **Time** | `2026-12-08T10:00:00Z` | Trục thời gian hoặc trường sắp xếp sự kiện |
| **Number** | `42`, `0.017`, `850.5` | Có thể vẽ trục số, tính tổng/mean/last, đặt unit |
| **String** | `checkout`, `"timeout"` | Nhãn phân nhóm, nội dung log, tên trạng thái |
| **Boolean** | `true`, `false` | Trạng thái/cờ, có thể dùng value mapping |
| **Các kiểu/kết cấu khác tùy plugin** | Trường phức hợp, labels, metadata, trace attributes | Cần xem định dạng cụ thể và visualization hỗ trợ |

**Tên trường không bảo đảm kiểu trường:** một cột tên `latency_ms` có thể chứa chuỗi `"850 ms"` chứ không phải số `850`. Nếu là chuỗi, phép tính mean hoặc p95 có thể không dùng được như mong muốn. Cần sửa từ nguồn hoặc chuyển kiểu hợp lệ trước khi tính; không chỉ đổi tên trục.

### Fields, labels và display name

Trong metrics, nhiều series có chung tên chỉ số nhưng khác **nhãn**: `service="checkout"`, `env="staging"`, `instance="api-1"`. Grafana có thể thể hiện nhãn dưới metadata của field hoặc dưới cột, tùy định dạng query và plugin. **Tên hiển thị (display name)** trong legend có thể được Grafana tạo từ tên metric và labels; nó không nhất thiết là tên field thực tế.

Ví dụ hai series cùng tên:

~~~text
http_requests_total{service="checkout",instance="api-1"}
http_requests_total{service="checkout",instance="api-2"}
~~~

Chúng là hai chuỗi khác nhau. Nếu định vẽ **tổng** lưu lượng checkout thì nên tổng hợp đúng trong truy vấn; nếu định so sánh từng instance thì phải giữ `instance`. Ẩn tên instance trong legend không làm dữ liệu tự cộng lại.

## 3. Bốn dạng kết quả thường gặp

### 3.1. Time series dạng rộng (wide)

Mỗi dòng có một timestamp, nhiều cột số đại diện cho các chuỗi:

| Time | checkout | payment |
|---|---:|---:|
| 10:00 | 42 | 15 |
| 10:01 | 55 | 12 |
| 10:02 | 49 | 16 |

Với dữ liệu này, **Time series** có thể hiển thị hai đường `checkout` và `payment` trên cùng trục thời gian. Không cần lấy tổng hai cột nếu câu hỏi là "dịch vụ nào tăng tải?".

### 3.2. Time series dạng dài (long)

Mỗi dòng chứa timestamp, nhãn và giá trị; có thể lặp timestamp:

| Time | service | value |
|---|---|---:|
| 10:00 | checkout | 42 |
| 10:00 | payment | 15 |
| 10:01 | checkout | 55 |
| 10:01 | payment | 12 |

Đây là dạng thuận tiện để phân nhóm hoặc vẽ từ kết quả dạng bảng. Tùy plugin và panel, Grafana có thể chuyển đổi long thành các series hoặc cần transformation thích hợp. **Đọc trước cách từng trường được nhận diện**; đừng mặc định mọi cột chuỗi đều tạo thành các series riêng.

### 3.3. Bảng sự kiện (table)

| timestamp | service | level | message | trace_id |
|---|---|---|---|---|
| 10:01:12 | checkout | error | payment timeout | abc123 |
| 10:01:15 | checkout | info | retry scheduled | def456 |

Ở đây, mỗi dòng là một **sự kiện**. Dạng **Table** hoặc giao diện **Logs** giúp giữ nội dung và trace ID; biểu đồ đường không phù hợp nếu chưa xác định **phép tổng hợp theo thời gian** như số log lỗi/5 phút.

### 3.4. Trace và các span

| trace_id | span_id | parent_span_id | service | duration_ms |
|---|---|---|---|---:|
| tr-001 | s1 | *null* | checkout | 780 |
| tr-001 | s2 | s1 | inventory | 45 |
| tr-001 | s3 | s1 | payment | 620 |

Một trace có quan hệ **cha–con** giữa các span. Muốn biết request chậm ở bước nào, dùng **trace viewer** trong Explore/visualization tương thích để xem thứ tự, thời lượng và thuộc tính span. Chỉ vẽ cột `duration_ms` mà bỏ `parent_span_id` sẽ đánh mất quan hệ quan trọng. Bảng trên là **minh họa**, không phải dạng wire format bắt buộc của Tempo.

## 4. Đọc dữ liệu trong Explore và Panel inspector

### Bước 1 — Bắt đầu từ câu hỏi và truy vấn

Ví dụ câu hỏi: "Checkout có tăng tỷ lệ lỗi 5xx khi p95 tăng không?" Trước tiên xác định nguồn:

- **Prometheus:** tốc độ request, tỷ lệ lỗi, p95 nếu có histogram thích hợp.
- **Loki:** log lỗi, timeout, thông báo có trace ID.
- **Tempo:** trace của các yêu cầu để thấy span nào gây chậm.

Mở **Explore**, chọn đúng data source, đặt time range chứa sự kiện và chạy một query đơn giản đã biết có dữ liệu. Explore hữu ích để xác nhận metric/nhãn/trường log trước khi cố định trong dashboard.

### Bước 2 — Chuyển sang cách xem dữ liệu thô hoặc dạng bảng

Trước khi chọn kiểu panel, xem kết quả ở chế độ **Table** khi data source hỗ trợ, xem tên field, kiểu, số dòng, nhãn và giá trị cụ thể. Dùng các chức năng xem chi tiết của Explore thích hợp với nguồn: log line, field đã parse, trace ID hoặc waterfall.

Với panel đã tạo, mở menu panel rồi vào **Inspect** hoặc **Query inspector** (tên và vị trí tùy phiên bản Grafana). Các mục thường hữu ích:

| Khu vực cần xem | Dùng để kiểm chứng |
|---|---|
| **Query** | Truy vấn thực gửi đi, biến đã được nội suy, time range/interval khi được hiển thị |
| **Data** | Data frames/field và giá trị được panel nhận; CSV export nếu giao diện hỗ trợ |
| **Response / request chi tiết** | Lỗi API, thông tin truy vấn và payload khi plugin cung cấp |
| **Stats** | Độ trễ, số row/series và thông tin thực thi khi có sẵn |
| **Tùy chọn trước/sau transformations** | Xem kết quả nguyên bản và sau xử lý nếu bản Grafana hỗ trợ |

Không phải data source hay phiên bản nào cũng hiện cùng tên tab và mức chi tiết. Nếu inspector không hiển thị hết, hãy quay lại Explore hoặc thay đổi cách trình bày dữ liệu để kiểm tra **query gốc trước transformation**.

### Bước 3 — Trả lời tám câu hỏi tối thiểu

1. **Query trả về gì?** Chuỗi thời gian, bảng, logs, traces hay nhiều frames?
2. **Mỗi dòng/điểm đại diện cho gì?** Một lần đo, một sự kiện, một service, một span hay giá trị đã tổng hợp?
3. **Trường thời gian nào là chuẩn?** Timestamp có cùng độ phân giải và múi giờ không?
4. **Trường nào là số?** Đơn vị là giây, mili giây, byte, request/giây hay tỷ số?
5. **Những nhãn nào đang phân nhóm?** Cần tổng hợp hay giữ từng service/instance/status?
6. **Có dữ liệu thiếu/không hữu hạn không?** `null`, `NaN`, `+Inf`, `-Inf` và khoảng trống có xuất hiện không?
7. **Số lượng dữ liệu có phù hợp?** Có hàng triệu log, hàng nghìn series hoặc sample quá thưa không?
8. **Query có khớp câu hỏi không?** Ví dụ số lỗi/giây khác với phần trăm lỗi.

Chỉ khi trả lời được các câu hỏi trên, hãy chốt loại visualization và phép biến đổi cần dùng.

## 5. Phân biệt No data, 0, null và dữ liệu không hữu hạn

Đây là một trong những kỹ năng quan trọng nhất khi xem dashboard sự cố.

| Hiện tượng | Có thể có nghĩa là | Cần xử lý |
|---|---|---|
| **No data** | Query không trả series/hàng trong phạm vi; thiếu target, sai label hoặc chưa ingest dữ liệu | Kiểm tra nguồn, time range, nhãn, quyền, điều kiện filter |
| **0** | Có điểm đo hợp lệ bằng 0 | Hiển thị 0 nếu nó là giá trị thật, ví dụ 0 request/giây |
| **null** | Không có giá trị cho một field tại vị trí đó | Chỉ điền 0 khi định nghĩa dữ liệu cho phép; cân nhắc để gap |
| **NaN** | Phép tính không có giá trị số hữu hạn, ví dụ một số trường hợp chia 0 | Kiểm tra mẫu số, dữ liệu đầu vào và phép tính |
| **+Inf / -Inf** | Giá trị vô hạn từ phép tính hoặc semantics nguồn | Kiểm tra query trước khi vẽ threshold/trục |
| **Điểm cũ không cập nhật** | Collector/target dừng gửi, query giữ giá trị cũ hoặc time range sai | Đối chiếu timestamp cuối cùng, scrape/ingestion và hiện tại |

**Không thay mọi giá trị thiếu thành 0** để biểu đồ liền mạch. Trong observability, khoảng mất telemetry có thể là dấu hiệu lỗi cần được phát hiện. Tương tự, nối các điểm qua một khoảng dữ liệu vắng mặt có thể khiến người xem tưởng hệ thống hoạt động bình thường trong khoảng đó.

Nếu có một chỉ số 5xx/giây nhưng trong thời gian quan sát hoàn toàn không có chuỗi `status=~"5.."`, Prometheus có thể trả **không có series** chứ không nhất thiết là chuỗi 0. Việc bổ sung zero fallback cần được thiết kế và kiểm chứng theo ngữ nghĩa phép tính, tránh biến tình huống thiếu telemetry thành báo cáo "không lỗi".

## 6. Kiểu truy vấn ảnh hưởng hình dạng dữ liệu

Cùng một metric trong Prometheus có thể trả kết quả khác nhau tùy truy vấn **Range** hay **Instant**:

| Kiểu | Mục đích | Hình dạng dự kiến |
|---|---|---|
| **Range query** | Xem biến động theo thời gian, ví dụ 1 giờ gần nhất | Nhiều timestamp và giá trị cho mỗi series |
| **Instant query** | Xem giá trị tại một thời điểm đánh giá | Một giá trị mỗi series ở thời điểm được đánh giá; có thể biểu diễn thành bảng hoặc điểm |

Ví dụ:

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging"}[5m])
)
~~~

Nếu dùng **Range**, dữ liệu có nhiều điểm thời gian theo từng `service`, phù hợp với **Time series**. Nếu dùng **Instant**, dữ liệu chỉ biểu diễn kết quả tại một thời điểm, thuận tiện cho **Stat**, **Bar gauge** hoặc **Table** để so sánh dịch vụ.

Lưu ý: **Stat vẫn có thể dùng Range** và lấy `Last (not null)`; một Instant query không bắt buộc cho Stat. Chọn hình dạng query phù hợp mục tiêu và chi phí: nếu chỉ cần giá trị hiện tại, một Instant query có thể tránh tải cả chuỗi lịch sử.

### Đọc giá trị counter đúng cách

~~~promql
http_requests_total{service="checkout"}
~~~

Query này trả về **counter tích lũy**. Nếu hiển thị đường tăng từ 1.000 lên 100.000, không thể kết luận dịch vụ đang nhận "100.000 request/giây". Để tính request/giây, dùng:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

`rate()` xử lý counter reset theo semantics của PromQL và tính tốc độ trung bình trên cửa sổ. Khi xem kết quả, cần xác nhận **unit là request/second**. Nếu muốn **tổng số request trong một cửa sổ**, cân nhắc `increase()` với khoảng thời gian rõ ràng, thay vì đổi tên `rate` thành "total".

### Đọc metric latency và percentile

Giả sử nguồn có classic histogram `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Đây là **ước lượng p95 của thời gian xử lý** từ histogram, thường tính bằng **giây** nếu instrumentation dùng đơn vị giây. Đặt unit `seconds` trong Grafana; không coi `0.8` là `0.8 ms`. Nếu muốn hiển thị ở milliseconds, Grafana có thể tự định dạng số sang đơn vị tương ứng mà không cần nhân hệ số trong query khi field unit được đặt đúng.

Histogram dạng **native** sử dụng cách truy vấn khác so với classic `_bucket`. Trước khi dùng biểu đồ heatmap/percentile, kiểm tra loại metric và số bucket thực tế, vì độ chính xác percentile phụ thuộc phân phối/bucket.

### Phân biệt ratio với percent

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Giá trị trả về như `0.02` có nghĩa **tỷ số 0,02 = 2%**, nên chọn unit percent dành cho **0.0–1.0**. Nếu query đã nhân `100`, dùng unit percent dành cho **0–100**. Chọn sai scale có thể khiến dashboard hiện 0,02% khi giá trị đúng là 2%.

Nếu mẫu số không có traffic hoặc không có dữ liệu, kết quả có thể trống/không hữu hạn; phải kiểm tra query và định nghĩa "không có request" trước khi suy luận rằng tỷ lệ lỗi bằng 0%.

## 7. Đọc logs trước khi chọn Logs hay biểu đồ tổng hợp

Log thường mang ý nghĩa **sự kiện**: timestamp, level, nhãn stream, nội dung thông điệp và có thể có các trường parse từ JSON. Ví dụ LogQL với Loki:

~~~logql
{service="checkout",env="staging"} | json | level="error"
~~~

Truy vấn này giả định stream có nhãn `service` và `env`, nội dung log là JSON có trường `level`. Kết quả thường phù hợp **Logs** trong Explore, hoặc Table khi muốn so sánh các trường đã trích xuất. Không phải mọi log đều ở dạng JSON, và nhãn stream khác với trường được parse từ nội dung.

Nếu câu hỏi đổi thành **"Có bao nhiêu log lỗi mỗi phút?"**, có thể cần một **metric query** từ logs:

~~~logql
sum(
  count_over_time(
    {service="checkout",env="staging"} | json | level="error" [1m]
  )
)
~~~

Đây là **số dòng log lỗi trong cửa sổ 1 phút** được quan sát tại các thời điểm đánh giá; khi chạy ở chế độ Range, nó phù hợp với Time series. Nó **không tự động bằng số request lỗi**: một request có thể ghi nhiều dòng lỗi, hoặc ghi không có dòng nào. Vì vậy cần định nghĩa chỉ số trước khi đưa số đếm log vào dashboard chung với HTTP 5xx.

Trước khi chọn visualization, xem:

- Log timestamp có đúng khoảng xảy ra sự cố không? Timestamp ingest và timestamp sự kiện có thể khác nhau.
- `level` là nhãn stream hay trường JSON sau parsing? Query đang lọc đúng vị trí chưa?
- Dòng log có `trace_id`/`request_id` để mở trace tương ứng không?
- Dữ liệu chứa token, email, thông tin cá nhân hay bí mật cần hạn chế trong dashboard/link không?
- Kết quả có bị giới hạn số dòng hoặc query range không? Không được suy luận "chỉ có 100 lỗi" chỉ vì UI đang hiển thị 100 dòng đầu.

**Chọn Logs** khi mục tiêu là đọc diễn biến và bối cảnh từng sự kiện; **Time series** khi query đã tạo đại lượng có trục thời gian hợp lệ; **Table** khi mục tiêu là kiểm kê và so sánh nhiều trường.

## 8. Đọc traces trước khi chọn cách hiển thị

Với Tempo, có thể tìm trace theo thuộc tính dịch vụ khi TraceQL được hỗ trợ:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Kết quả tìm kiếm có thể gồm danh sách trace; mở một trace để xem span, duration, service, status và các thuộc tính. Trước khi kết luận một dịch vụ chậm, hãy đọc:

| Trường/quan hệ | Ý nghĩa khi điều tra |
|---|---|
| **trace ID** | Định danh toàn bộ đường đi của request |
| **span ID / parent span ID** | Quan hệ giữa các bước thực thi |
| **start time / duration** | Thứ tự và thời gian tiêu tốn của từng bước |
| **service name** | Dịch vụ tạo span; cần nhất quán với logs/metrics |
| **span attributes / status** | Endpoint, dependency, lỗi hoặc ngữ cảnh, nếu ứng dụng phát |

Trace thường được xem tốt nhất bằng **trace viewer/waterfall** vì quan hệ cha–con quan trọng hơn một dãy số. Nếu muốn vẽ "p95 của span payment theo giờ", cần một **metric đã được suy ra/tổng hợp có định nghĩa rõ** (chẳng hạn metrics do pipeline tạo), chứ không chỉ đổi kiểu hiển thị của một trace thô thành Time series.

Lưu ý về **sampling**: không phải tất cả request đều có trace nếu hệ thống lấy mẫu. Một trace chậm cho thấy hành vi của request đó; nó không tự chứng minh p95 toàn bộ request, trừ khi phép tổng hợp xử lý sampling và dữ liệu phù hợp.

## 9. Bảng chọn visualization từ cấu trúc dữ liệu

| Câu hỏi | Dạng dữ liệu cần có | Visualization nên cân nhắc | Sai lầm cần tránh |
|---|---|---|---|
| "Lưu lượng biến đổi lúc nào?" | Timestamp + giá trị số theo thời gian | **Time series** | Vẽ counter thô như requests/s |
| "Giá trị hiện tại bao nhiêu?" | Một số hoặc nhiều điểm có phép rút gọn rõ | **Stat** | Dùng Max nhưng đặt tên Current |
| "Dịch vụ nào lỗi nhiều nhất?" | Danh mục service + số lỗi/tỷ lệ lỗi | **Bar chart**, **Bar gauge**, **Table** | So sánh raw count giữa các dịch vụ có lưu lượng rất khác nhau mà không giải thích |
| "Trường log cụ thể nói gì?" | Timestamp + nội dung + metadata sự kiện | **Logs**, **Table** | Dùng đường thời gian cho chuỗi message |
| "Request này chậm ở đâu?" | Trace + các span có quan hệ và duration | **Trace view** | Chỉ vẽ duration rồi làm mất parent/child |
| "Phân phối thời gian đáp ứng ra sao?" | Histogram/buckets hoặc quan sát thô phù hợp | **Heatmap**, **Histogram** hoặc percentiles | Nhầm histogram đã aggregate với danh sách mẫu thô |
| "Trạng thái node thay đổi khi nào?" | Time + trạng thái theo node/series | **State timeline**, **Status history** | Đặt trục số cho tên trạng thái mà chưa mapping |
| "Các nhãn và số liệu chi tiết là gì?" | Bảng có cột phân loại và cột giá trị | **Table** | Vẽ hàng trăm series khiến người xem không đọc được |
| "Giá trị có vượt một ngưỡng đã xác định?" | Một giá trị hiện tại có unit/ngưỡng có ý nghĩa | **Gauge**, **Stat** | Đặt threshold tùy ý hoặc quên đơn vị |

Đây là **định hướng lựa chọn**, không phải quy tắc bắt buộc của từng plugin. Khả năng chấp nhận data frame, kiểu field và tùy chọn query có thể thay đổi theo phiên bản Grafana.

## 10. Dùng transformations sau khi hiểu dữ liệu

Transformation có ích khi dữ liệu truy vấn đúng về ngữ nghĩa nhưng **hình dạng** chưa thuận tiện cho panel. Ví dụ:

| Transformation | Nhu cầu | Điều phải kiểm tra |
|---|---|---|
| **Organize fields** | Đổi tên, sắp thứ tự, ẩn cột trong bảng | Không dùng việc ẩn để giả định đã xóa dữ liệu nhạy cảm khỏi nguồn |
| **Filter fields by name** | Chỉ giữ cột cần hiển thị | Có vô tình bỏ timestamp hoặc field số không? |
| **Filter data by values** | Chỉ giữ các hàng đạt điều kiện | Kiểu field, điều kiện và cách xử lý null |
| **Labels to fields** | Biến labels của series thành các field/cột | Tăng số cột, join và số lượng nhãn có thể làm dữ liệu quá rộng |
| **Reduce** | Rút time series thành last, mean, min, max... | Phép reduce có đúng câu hỏi và khoảng thời gian không? |
| **Group by** | Tổng hợp bản ghi theo category | Tránh cộng trùng hoặc mất ý nghĩa phân phối |
| **Join by field** | Ghép hai bảng theo khóa chung | Khóa có duy nhất không, có timestamp khớp không? |
| **Convert field type** | Chuyển chuỗi số/timestamp sang kiểu dùng được | Dữ liệu đầu vào có cùng format không, giá trị lỗi được xử lý ra sao? |

### Ví dụ: từ chuỗi thời gian thành Stat

Giả sử query Prometheus trả:

| Time | checkout_rps |
|---|---:|
| 10:00 | 42 |
| 10:01 | 55 |
| 10:02 | 49 |

Muốn hiển thị **giá trị cuối trong khoảng xem**, cấu hình Stat lấy **Last (not null)** sẽ cho `49` requests/second. Nếu chọn `Mean`, giá trị là khoảng `48.67` requests/second; nếu chọn `Max` là `55` requests/second. Ba giá trị trả lời **ba câu hỏi khác nhau**. Không thể chỉ đổi tiêu đề để chúng có cùng ý nghĩa.

### Ví dụ: join theo service

Hai kết quả:

| service | rps |
|---|---:|
| checkout | 100 |
| payment | 30 |

| service | error_ratio |
|---|---:|
| checkout | 0.02 |
| payment | 0.01 |

Có thể **join by field `service`** để tạo bảng:

| service | rps | error_ratio |
|---|---:|---:|
| checkout | 100 | 0.02 |
| payment | 30 | 0.01 |

Nếu bảng thứ hai có nhiều dòng cho cùng service theo endpoint hoặc instance, join trực tiếp có thể **nhân bản dòng**. Hãy tổng hợp về khóa chung hoặc dùng nhiều khóa thích hợp trước khi ghép. Nếu một bảng là dữ liệu tại 10:00 và bảng kia ở 10:30, việc ghép theo service **không đủ** để khẳng định hai giá trị có cùng thời điểm.

**Thứ tự xử lý quan trọng:** nếu loại field `Time` bằng Organize/Filter trước khi tạo Time series, panel có thể mất trục thời gian. Nếu Reduce quá sớm, không còn chuỗi thời gian cho bước sau. Khi bị "No data" sau transformation, tạm thời tắt transformation và đọc lại kết quả thô.

## 11. Kiểm tra nhãn, cardinality và khả năng hiển thị

Số lượng series thường tăng theo số tổ hợp labels. Metric có 4 services × 3 environments × 50 instances × 20 status/route groups có thể tạo rất nhiều chuỗi; việc vẽ tất cả chúng trên cùng một Time series dễ khiến dashboard chậm và legend không đọc được.

Trước khi chọn panel, cần quyết định **độ chi tiết có ích**:

1. **Theo toàn dịch vụ:** dùng `sum(...)` hoặc phép tổng hợp phù hợp trong query.
2. **So sánh giữa services:** giữ nhãn `service` bằng `sum by (service)(...)`.
3. **Khoanh vùng instance:** giữ `instance` khi cần đi sâu, nhưng cân nhắc panel chi tiết hoặc variable.
4. **Không dùng định danh yêu cầu/người dùng làm metric label** nếu chúng tạo cardinality quá lớn; chi tiết request nên được tìm trong logs/traces khi phù hợp.
5. **Tách dashboard tổng quan và dashboard điều tra chi tiết** khi số series/field vượt khả năng đọc.

Đặc biệt, một kết quả `sum by (service)(rate(...))` theo thời gian có thể cho mỗi service một series; nếu vô tình thêm `instance` vào aggregation, nhiều series xuất hiện. **Chỉ đổi legend** không làm giảm số query hoặc series mà backend tạo.

## 12. Tình huống thực tế: p95 tăng nhưng bảng có vẻ bình thường

**Bối cảnh:** Người trực ca thấy dashboard `Checkout health` có Time series p95 tăng đến 1,2 giây lúc 10:20, nhưng bảng "Latency current" lại hiển thị 0,3. Cần kiểm tra dữ liệu trả về trước khi kết luận dashboard mâu thuẫn.

### Quy trình điều tra

1. **Xác định query và thời gian:** xem cả hai panel lấy từ cùng data source, cùng service, cùng môi trường và time range hay không. Tìm cửa sổ `rate()` và phép tính percentile.
2. **Kiểm tra thời gian thực trong kết quả:** Time series thể hiện p95 theo từng điểm, còn Stat/Table có thể đang giảm toàn khoảng theo `Last (not null)`; nếu đỉnh 1,2 giây đã qua, giá trị cuối 0,3 giây có thể hoàn toàn đúng.
3. **Đọc unit:** panel p95 dùng seconds hay milliseconds? Có panel nào nhân 1.000 trong query mà vẫn đặt unit seconds không?
4. **Đọc aggregation:** panel p95 có dùng đúng `histogram_quantile` với `le`, cùng bộ lọc service/route không? Bảng có thể đang tính `avg` thay cho p95, đây là hai đại lượng khác nhau.
5. **Đọc data frame:** kiểm tra `Time`, trường số, labels và một số điểm trước/sau 10:20, kể cả null/gap.
6. **Tắt transformations để so sánh:** nếu bảng có Reduce hoặc join, hãy đối chiếu với dữ liệu nguồn trước khi xử lý.
7. **Đi sâu tín hiệu:** nếu đỉnh p95 là thật, mở logs đúng time range và một trace có liên quan từ Tempo (nếu có), kiểm tra span chậm; tránh xem lỗi trình bày như chứng cứ nguyên nhân backend.

**Kết luận có thể gặp:** Cả hai panel đúng nhưng đang trả lời khác câu hỏi (đỉnh lịch sử và giá trị hiện tại); hoặc một panel dùng sai unit/phép tổng hợp. Bằng chứng phân biệt nằm ở **kết quả và cách giảm dữ liệu**, không chỉ ở hình dạng biểu đồ.

## 13. Bài thực hành: chọn panel dựa trên dữ liệu trả về

Giả sử nhóm có Grafana và Prometheus chứa các metric HTTP của `checkout`, Loki có logs JSON và Tempo có traces tương ứng. Không cần tạo dữ liệu thật bằng tay trong production; dùng môi trường lab hoặc dữ liệu thử nghiệm được phép.

### Phần A — Metrics

1. Trong Explore/Prometheus, chạy:

   ~~~promql
   sum by (service) (
     rate(http_requests_total{env="staging"}[5m])
   )
   ~~~

2. Xem dữ liệu theo **Time series** và **Table** (nếu khả dụng). Ghi lại các trường, labels, số series, time range, unit, khoảng điểm và tình trạng null.
3. Chọn **Time series** để so sánh lưu lượng theo thời gian giữa các service. Tạo một **Stat** riêng cho service checkout, chọn rõ `Last (not null)` hoặc dùng Instant query phù hợp.
4. Thực hiện:

   ~~~promql
   sum(rate(http_requests_total{service="checkout",env="staging",status=~"5.."}[5m]))
   /
   sum(rate(http_requests_total{service="checkout",env="staging"}[5m]))
   ~~~

5. Đọc giá trị thô và cấu hình unit percent tương ứng. Ghi rõ hành vi nếu không có traffic ở mẫu số.

Nếu hệ thống không có metric/nhãn này, đổi query theo instrumentation **đã xác minh trong Explore** và ghi lại tên metric/nhãn thực tế. Không tự giả định query chạy được ở mọi lab.

### Phần B — Logs

1. Chạy truy vấn LogQL trên dòng log có thật, ví dụ:

   ~~~logql
   {service="checkout",env="staging"} | json
   ~~~

2. Chỉ ra sự khác nhau giữa timestamp, nhãn stream, trường parse từ JSON và nội dung log.
3. Chọn **Logs** khi muốn đọc từng sự kiện. Nếu muốn xem xu hướng lỗi theo thời gian, tạo truy vấn đếm log theo khoảng thời gian và kiểm tra đơn vị của số đếm; không dùng nội dung log dạng chuỗi trực tiếp làm trục Y.

### Phần C — Traces

1. Trong Explore/Tempo, tìm và mở một trace của checkout nếu có dữ liệu; quan sát trace ID, span ID, quan hệ cha–con và duration.
2. Giải thích vì sao **trace view** thích hợp để tìm bước chậm và vì sao một bảng trace search chưa đủ để suy ra p95 của toàn bộ request.
3. Nếu logs có trace ID, kiểm tra giá trị thực tế rồi điều hướng tới trace tương ứng thông qua liên kết đã được cấu hình; nếu chưa có dữ liệu, nêu rõ điều kiện instrumentation/pipeline cần bổ sung.

### Bảng kiểm hoàn thành

| Tiêu chí | Bằng chứng cần nêu |
|---|---|
| Đọc được shape của kết quả | Liệt kê time, field, label, số series/rows và kiểu số/chuỗi |
| Chọn panel đúng câu hỏi | Nêu lý do dùng Time series, Stat, Logs, Table hoặc Trace view |
| Hiểu phép tổng hợp | Phân biệt counter, rate, count, ratio, p95; chọn đúng Reduce |
| Xử lý giá trị thiếu | Phân biệt No data, 0, null và giá trị không hữu hạn |
| Đặt đơn vị đúng | seconds/milliseconds, requests/s, percent 0–1 hoặc 0–100 |
| Dùng transformation có kiểm chứng | Chứng minh dữ liệu trước và sau transform vẫn đúng nghĩa |
| Đi sâu sự cố | Có thể giữ bối cảnh time range/service khi xem logs/traces, nếu nguồn hỗ trợ |

### Câu hỏi tự đánh giá

1. Một frame có `Time` và hai field số là `checkout`, `payment`. Loại panel nào phù hợp để thấy xu hướng?
2. Một query trả về 20 dòng log JSON. Có thể kết luận dịch vụ có đúng 20 request lỗi không? Vì sao?
3. Stat hiển thị `54` nhưng Time series mới nhất là `41`. Hai điểm kiểm tra nào giúp xác định lỗi?
4. Vì sao không nên thay `null` thành `0` trong mọi dashboard vận hành?
5. Giá trị `0.025` nên hiển thị là bao nhiêu phần trăm nếu query trả tỷ số 0–1?
6. Cùng một metric counter, khi nào cần `rate()` thay vì vẽ trực tiếp counter?
7. Khi ghép hai bảng theo `service`, điều kiện nào giúp tránh nhân bản dòng và sai thời gian?
8. Một trace có span payment 600 ms; có thể coi đó là p95 latency của payment không? Vì sao?

## 14. Quy trình chọn panel có thể tái sử dụng

Khi bắt đầu một panel mới, làm theo thứ tự sau:

1. **Viết câu hỏi:** muốn theo dõi xu hướng, đọc giá trị hiện tại, so sánh danh mục hay điều tra một sự kiện?
2. **Chọn nguồn và kiểm tra query:** Prometheus cho metrics; Loki cho logs; Tempo cho traces, hoặc nguồn tương thích khác.
3. **Đọc kết quả thật:** số frame, field, type, time, labels, rows, series, null và lỗi query.
4. **Kiểm tra ý nghĩa:** counter/rate, số đếm/tỷ lệ, average/percentile, seconds/milliseconds, phạm vi nhãn và thời điểm.
5. **Chọn visualization:** Time series, Stat, Table, Logs, Trace view, Bar chart... theo hình dạng và câu hỏi.
6. **Chỉ thêm transformations cần thiết:** lọc, giảm, chuyển kiểu hoặc join có kiểm soát; so sánh đầu vào/đầu ra.
7. **Kiểm tra ở nhiều time ranges và services:** xem dashboard có còn đúng khi variable đổi, tải tăng hoặc không có dữ liệu.
8. **Gắn ngữ cảnh điều tra:** mô tả query/đơn vị, data link, bước sang Explore logs/traces khi phù hợp; kiểm soát quyền xem dữ liệu.

**Nguyên tắc cuối cùng:** **đọc dữ liệu trước, chọn panel sau**. Grafana có nhiều visualization, nhưng chất lượng dashboard chủ yếu được quyết định bởi cách người thiết kế hiểu dữ liệu, giữ đúng đơn vị và mức tổng hợp, phân biệt dữ liệu thiếu với giá trị thật và bảo toàn ngữ cảnh khi lần từ metrics sang logs rồi traces.
