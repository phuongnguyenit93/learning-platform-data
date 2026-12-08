# Dùng Query inspector để kiểm tra yêu cầu và phản hồi thực tế

## Mục tiêu bài học

Bạn tạo một panel Grafana với truy vấn Prometheus trông có vẻ đúng, nhưng dashboard hiện **No data**. Trong Explore, một truy vấn gần giống lại trả về dữ liệu. Thay đổi màu, legend hay loại biểu đồ lúc này khó giúp ích; điều cần biết là **Grafana thực sự đã gửi truy vấn nào, tới data source nào, với khoảng thời gian và tham số nào, và backend đã trả về những gì**.

**Query inspector** là công cụ cho phép quan sát thông tin này ngay trong Grafana. Với module thiết kế dashboard để phân tích metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích, Query inspector giúp nối các bước **query editor → request → response → data frames → transformations → panel**. Đây là kỹ năng nền tảng khi xây dựng panels, dùng variables, links, Explore hoặc kiểm tra kết nối tới backend.

Sau bài thuộc chương **Truy vấn panel**, bạn sẽ:

1. Mở Query inspector trong **panel** và **Explore**, biết khi nào cần chạy lại truy vấn bằng **Refresh**.
2. Đọc đúng ý nghĩa các phần **Query, Stats, Data, JSON, Error** tùy ngữ cảnh và phiên bản.
3. Kiểm tra **data source UID, refId, biểu thức đã nội suy, time range, interval/step, max data points, query type** và phản hồi backend.
4. Phân biệt truy vấn **thất bại**, truy vấn **thành công nhưng rỗng**, trả về dữ liệu **sai phạm vi**, và panel **không hiển thị** dù đã nhận dữ liệu.
5. Chẩn đoán ví dụ PromQL, LogQL, TraceQL và SQL, đồng thời bảo vệ thông tin nhạy cảm khi chia sẻ log debug/JSON.

> **Tư duy chính:** Đừng chỉ đọc biểu thức nằm trong ô editor. Hãy đối chiếu **request thực tế** với **response thực tế**, sau đó kiểm tra dữ liệu đã qua các bước xử lý của panel.

---

## 1. Query inspector nằm ở đâu trong đường đi dữ liệu?

```mermaid
flowchart LR
  A["Dashboard variables<br/>Time range / Query options"] --> B["Query editor<br/>A, B, C"]
  B --> C["Grafana chuẩn bị request<br/>nội suy biến và macro"]
  C --> D["Data source / plugin<br/>Prometheus, Loki, Tempo, SQL..."]
  D --> E["Backend trả response<br/>data / metadata / error"]
  E --> F["Grafana data frames<br/>tập trường và dòng"]
  F --> G["Transformations / expressions<br/>nếu được cấu hình"]
  G --> H["Visualization<br/>time series, table, logs..."]
  C -.-> I["Query inspector<br/>Request"]
  E -.-> J["Query inspector<br/>Response"]
  F -.-> K["Inspector<br/>Data / JSON / Stats"]
  G -.-> L["Panel inspect<br/>đối chiếu dữ liệu hiển thị"]
```

Sơ đồ mô tả **các bước khái niệm**; cách biểu diễn dữ liệu trong inspector có thể khác nhau giữa Grafana phiên bản mới/cũ và từng plugin.

Query inspector giúp kiểm tra những gì Grafana **nhận từ data source** và những gì panel **sử dụng**. Có hai giới hạn quan trọng:

- Inspector **không nhất thiết hiển thị đúng toàn bộ gói HTTP cuối cùng mà Grafana server gửi đến upstream**. Nhiều plugin đi qua proxy/backend, tạo request con hoặc dùng API riêng; nội dung Inspector thường là request/response ở tầng Grafana và metadata plugin công bố.
- Inspector **không thay thế** log của Prometheus/Loki/Tempo, SQL execution plan, cloud API diagnostics hay browser network trace khi cần điều tra sâu lỗi mạng, cache hoặc quyền truy cập.

### Phân biệt các công cụ quan sát

| Công cụ | Có thể trả lời | Không tự chứng minh |
| --- | --- | --- |
| **Query editor** | Người biên soạn viết gì, chọn query type và data source nào? | Biến/macro đã được thay bằng giá trị nào lúc chạy |
| **Query inspector → Query** | Grafana thực tế gửi/nhận payload truy vấn thế nào ở tầng plugin | Toàn bộ network hop tới database/cloud provider |
| **Query inspector → Stats** | Thống kê thời gian xử lý, query count, rows/frames hoặc thông số plugin cung cấp | Thời gian CPU thuần của backend nếu không có số đo riêng |
| **Query inspector → Data/JSON** | Dữ liệu query trả về, fields, labels, timestamps; định dạng frame | Một panel trống luôn đồng nghĩa backend không có mẫu |
| **Panel transformations** | Các bước xử lý số liệu sau query | Dữ liệu gốc trong Prometheus/Loki/Tempo đã bị sửa |
| **Explore** | Chạy thử một query độc lập để khoanh vùng lỗi | Query chắc chắn có cùng time range/step/variables như panel |
| **Logs/backend diagnostics** | Lỗi ingestion, permission, sampling, timeout, query engine | Các settings/overrides trong panel Grafana |

## 2. Mở Query inspector và đọc các tab

### 2.1. Trong một dashboard panel

Tùy phiên bản và quyền truy cập, có hai đường thường gặp:

1. Mở dashboard chứa panel cần kiểm tra.
2. Mở **menu panel** (thường qua tên panel hoặc menu ba chấm) rồi chọn **Inspect → Query**. Ở một số giao diện, mục được đặt dưới **Inspect** với tab Query.
3. Hoặc vào **Edit panel**, tìm nút **Query inspector** trong vùng chỉnh sửa truy vấn.
4. Chọn **Refresh** trong inspector nếu cần chạy lại request và lấy response mới.
5. Ghi lại data source, câu query cuối cùng, time range, lỗi, số mẫu và dữ liệu thực tế, rồi so sánh với panel.

Ở một số hệ thống, khả năng xem inspector hoặc chỉnh sửa panel có thể bị giới hạn bởi quyền. Đường điều hướng/tên tab thay đổi theo phiên bản Grafana và loại panel; ưu tiên chức năng **Inspect** hoặc **Query inspector** tương đương.

### 2.2. Trong Explore

1. Vào **Explore**.
2. Chọn đúng data source và chạy query cần thử.
3. Bấm **Query inspector**; giao diện thường mở pane inspector ở phía dưới.
4. Xem các tab và chạy lại bằng **Refresh** nếu muốn kiểm tra thời điểm hiện tại.

Explore đặc biệt hữu ích khi muốn bỏ qua transformations/field overrides của một panel để xem dữ liệu do truy vấn tạo ra. Nhưng cần cố ý tái lập **cùng data source, tenant, time range, labels, variables và query options**; khác một điều kiện cũng có thể khiến kết quả khác nhau.

### 2.3. Ý nghĩa các tab thường gặp

| Tab / mục | Thông tin nên tìm | Dùng khi |
| --- | --- | --- |
| **Query** | Request và response, query text sau xử lý, thời điểm, thông số theo plugin; có **Refresh** và sao chép | Muốn biết request thực và backend phản hồi gì |
| **Stats** | Thời gian truy vấn, thời gian xử lý, số queries/rows và thông số thống kê khác nếu có | Panel chậm hoặc số lượng dữ liệu khác kỳ vọng |
| **Data** | Những bảng/series kết quả, columns/fields, timestamps, dữ liệu chưa/đã định dạng tùy tùy chọn | Panel trống hoặc giá trị/đơn vị không đúng |
| **JSON** | JSON dữ liệu/frame; trong Explore có thể chọn nguồn như **Panel data** hoặc **DataFrame JSON (from query)** | Muốn kiểm tra schema, metadata, labels và giá trị gốc |
| **Error** | Thông báo lỗi từ truy vấn; thường chỉ hiện khi có lỗi | Backend/plugin báo lỗi cụ thể |
| **Panel error/notice** | Thông báo cảnh báo/error gắn với panel | Panel có biểu tượng lỗi nhưng chưa rõ nguyên nhân |

Không phải mọi tab hoặc nút có mặt ở mọi phiên bản, data source và ngữ cảnh. Một số plugin trả về dữ liệu không có cấu trúc time series, và không phải mọi thống kê đều được công bố.

**Data tab** thường cho phép chọn result frame, xem dữ liệu dạng bảng và tải CSV. Với logs/traces, Explore có thể cung cấp tải kết quả dạng TXT hoặc JSON theo format hỗ trợ. **Formatted data** có thể đã áp dụng đơn vị/hiển thị khác với **raw query result**; khi debug giá trị, ưu tiên xem giá trị gốc rồi mới đối chiếu cách định dạng.

---

## 3. Quy trình kiểm tra request/response có thể lặp lại

Để điều tra hiệu quả, luôn lấy cùng một bộ thông tin trước khi chỉnh sửa:

### Bước 1 — Chốt ngữ cảnh panel

Ghi lại tên dashboard/panel, **data source UID**, thời gian tuyệt đối từ–đến, timezone, variables đã chọn, query refIds (A/B/C), chế độ **Instant/Range**, Query options như **Min interval, Max data points**, và liệu panel có **Relative time/Time shift** hay không.

Nếu panel tự động refresh, hãy giữ time range tuyệt đối hoặc tạm ổn định khoảng thời gian để so sánh được hai lượt. Nếu query phụ thuộc dữ liệu streaming hay volatile, hai lần Refresh có thể khác nhau dù cấu hình không đổi.

### Bước 2 — Kiểm tra yêu cầu đã được Grafana chuẩn bị

Mở **Query** và tìm các thông tin phù hợp với plugin:

- **Đích:** datasource type/UID, endpoint/account/tenant hoặc nhãn nguồn nếu inspector hiển thị.
- **Query:** PromQL, LogQL, TraceQL, SQL hay câu lệnh do builder tạo; **biến đã nội suy** và macro theo context.
- **Phạm vi thời gian:** from/to ở UTC hay timestamp/epoch (đọc đúng đơn vị).
- **Độ phân giải:** interval, step, intervalMs, maxDataPoints, min step hoặc các tùy chọn tương ứng.
- **Query mode:** instant/range, log lines/metric query, limit/direction hoặc format nếu nguồn hỗ trợ.
- **RefId:** A, B, C để xác định request/response tương ứng, đặc biệt khi panel có nhiều queries và expressions.

Một request có thể chứa nhiều queries. Hãy đối chiếu **đúng refId**; lỗi ở query B không nhất thiết nằm ở query A.

### Bước 3 — Đọc response trước khi suy luận về panel

Hỏi lần lượt:

1. **Request có thất bại không?** Có error code/message/notice, authentication/permission/network timeout hoặc parse error không?
2. **Response thành công nhưng rỗng?** Có frames, series hoặc rows không? Rỗng không đồng nghĩa giá trị bằng `0`.
3. **Có dữ liệu nhưng sai?** Timestamp nằm đúng range không, labels đúng service/namespace không, kiểu field số/thời gian đúng không, đơn vị và mẫu số đúng không?
4. **Có dữ liệu nhưng panel không vẽ?** Kiểm tra visualization format, transformations, overrides, mappings, hidden series, trục và time field.

### Bước 4 — Đối chiếu dữ liệu trước và sau xử lý

Dùng **Data** hoặc **JSON** để xem từng result frame. Nếu raw series có mẫu nhưng panel rỗng, kiểm tra:

- **Transformations:** Filter fields by name, Join by field, Reduce, Organize fields, Convert field type, Group by và thứ tự các bước.
- **Expressions:** Một phép toán A/B có thể không khớp labels/timestamps nên thành null/No data.
- **Visualization:** Chọn panel Time series khi dữ liệu có time field, hoặc Table/Logs/Traces thích hợp; kiểm tra Instant query trả một thời điểm.
- **Standard options:** Unit, Decimals, No value, thresholds, color và field overrides có thể làm người xem hiểu sai dù raw data đúng.

### Bước 5 — Thay đúng một biến rồi Refresh lại

Thay lần lượt data source, labels, time range, interval/step hoặc query expression; mỗi lần ghi lại **request mới + response mới**. Nếu thay tất cả cùng lúc, không thể biết thay đổi nào đã giải quyết vấn đề.

### Bước 6 — Xác nhận ở dashboard thật

Một truy vấn hoạt động trong **Explore** hay **Edit panel** vẫn có thể khác khi panel thu hẹp trên dashboard: kích thước panel ảnh hưởng interval/mức lấy mẫu; dashboard variables hoặc time overrides có thể khác. Sau sửa, quay về dashboard, Refresh và xem lại inspector của chính panel với khoảng thời gian thực tế.

---

## 4. Đọc một request JSON: giá trị minh họa

Một panel Prometheus query A ở môi trường production có thể nhận các trường **tương tự** ví dụ dưới đây. Đây là **JSON giả lập để học cấu trúc**, không phải schema API cố định hoặc cam kết rằng plugin nào cũng trả đủ các field.

Giả định dashboard hiển thị 10:00–10:30 (UTC+7), tương đương 03:00–03:30 UTC.

```json
{
  "from": "2026-12-08T03:00:00Z",
  "to": "2026-12-08T03:30:00Z",
  "queries": [
    {
      "refId": "A",
      "datasource": {
        "type": "prometheus",
        "uid": "prom-prod"
      },
      "expr": "sum(rate(http_requests_total{job=\"checkout-api\",env=\"prod\",status=~\"5..\"}[4m]))",
      "intervalMs": 30000,
      "maxDataPoints": 600
    }
  ]
}
```

Điều cần đọc là **ý nghĩa field**, không phải ghi nhớ đúng tên property trong một phiên bản:

| Trường | Ý nghĩa | Câu hỏi kiểm tra |
| --- | --- | --- |
| `datasource.uid` | Nguồn được query | Có đang vào `prom-prod` thay vì `prom-staging` không? |
| `refId` | Mã query trong panel | Đang debug A hay B? |
| `expr` | Biểu thức thực tế tại thời điểm chạy | `$job` và `$env` đã trở thành giá trị mong muốn chưa? |
| `from`/`to` | Khoảng thời gian query | Có nằm trong lúc sự cố diễn ra không? |
| `intervalMs` | Khoảng lấy mẫu/yêu cầu độ phân giải liên quan đến panel | Có nhỏ/quá lớn so với scrape interval không? |
| `maxDataPoints` | Giới hạn/đề nghị mức dữ liệu để hiển thị (tùy plugin) | Panel có đang giảm độ phân giải quá nhiều không? |

**Cảnh báo:** `intervalMs` ở ví dụ không mặc nhiên chính là Prometheus `step` trong mọi schema/query; cần nhìn trường thực sự do plugin xuất và tài liệu của plugin. `maxDataPoints` cũng không bảo đảm response có đúng bấy nhiêu mẫu.

### Đọc response dạng data frame

Ví dụ response giản lược:

```json
{
  "results": {
    "A": {
      "frames": [
        {
          "schema": {
            "fields": [
              {"name": "Time", "type": "time"},
              {"name": "Value", "type": "number"}
            ]
          },
          "data": {
            "values": [
              [1796698800000, 1796698830000],
              [0.15, 0.24]
            ]
          }
        }
      ]
    }
  }
}
```

Trong ví dụ **giả lập**, cột `Time` chứa Unix epoch **milliseconds** và cột `Value` chứa tốc độ lỗi **request/giây** từ `rate(...)`. Hai dòng mẫu có giá trị `0.15` và `0.24` không phải 15% hay 24% lỗi. Để tính **error ratio**, cần thêm tổng request rate làm mẫu số; đó là một query khác.

Response thực có thể dùng các trường `schema`, `meta`, labels, frame names, error messages hoặc định dạng JSON khác; hãy đọc theo data source thực và tab Inspector, không suy diễn response của Loki/Tempo/SQL giống Prometheus.

---

## 5. Prometheus: macro, step và No data

### 5.1. Query editor chưa chắc là query thực tế

Giả sử query editor có PromQL:

```promql
sum(
  rate(http_requests_total{
    job="$job",
    env="$environment",
    status=~"5.."
  }[$__rate_interval])
)
```

Dashboard variables ở thời điểm chạy là:

- `job = checkout-api`.
- `environment = production`.
- Prometheus thực tế có label `env="prod"`, **không có** `env="production"`.

Request sau nội suy có thể chứa biểu thức tương tự:

```promql
sum(
  rate(http_requests_total{
    job="checkout-api",
    env="production",
    status=~"5.."
  }[4m])
)
```

Nếu request thành công nhưng response **không có series**, hãy thử ở Explore một selector đơn giản với time range tương đương:

```promql
http_requests_total{job="checkout-api"}
```

Sau đó so sánh các label thực và kiểm tra `env` có giá trị `prod` hay không. Nếu đúng, sửa **cấu hình variable/mapping** hoặc nhãn trong query; không thay Grafana Unit hay colors để khắc phục dữ liệu rỗng.

### 5.2. `$__interval` và `$__rate_interval`

Grafana tính `$__interval` từ time range, độ rộng panel và các query options; đây là khoảng liên quan đến **độ phân giải hiển thị**, không nhất thiết là khoảng scrape thực của Prometheus.

`$__rate_interval` được thiết kế cho `rate()` và `increase()` với Prometheus. Theo cấu hình chuẩn của plugin, giá trị khoảng này được tính từ interval và scrape interval; khi scrape interval khai báo đúng, nó giúp tránh range window quá ngắn.

Ví dụ:

- Scrape thực tế mỗi **60 giây**.
- Data source lại khai báo scrape interval **15 giây**.
- Query inspector cho thấy `$__rate_interval` được thay bằng `1m`.
- Với nhiều khoảng đánh giá, `rate(...[1m])` có quá ít mẫu, dẫn đến **No data** hoặc kết quả không ổn định.

Cần sửa **Scrape interval** ở Prometheus data source cho đúng thực tế, hoặc cấu hình **Min step** phù hợp trong query theo khuyến nghị của plugin. Sau đó mở lại Query inspector để xác nhận range trong request đã tăng hợp lý. Tránh chỉ tăng `maxDataPoints` rồi kỳ vọng query `rate` tự có đủ mẫu.

**Lưu ý:** Thay đổi kích thước panel hoặc chuyển từ editor về dashboard có thể làm `$__interval` và `$__rate_interval` thay đổi. Vì vậy cần kiểm tra **request của đúng panel ở đúng trạng thái cuối**.

### 5.3. Instant so với Range

| Dạng truy vấn | Mục tiêu | Dạng dữ liệu phổ biến | Lỗi hiểu nhầm |
| --- | --- | --- | --- |
| **Instant** | Lấy giá trị tại một thời điểm đánh giá | Vector tại một timestamp / dữ liệu dạng bảng, stat | Nghĩ rằng instant query trả toàn bộ đường thời gian |
| **Range** | Lấy mẫu qua khoảng from–to và step | Time series nhiều điểm | Quá ít bước hoặc time range sai làm biểu đồ thiếu mẫu |
| **Both** nếu plugin hỗ trợ | Kết hợp loại kết quả tương ứng | Có thể có nhiều result frames | Không phân biệt frame tương ứng |

Khi panel Time series không ra đường biểu diễn, kiểm tra query type trước khi kết luận Prometheus thiếu dữ liệu. Với query instant, một giá trị hiện thời có thể hợp hơn cho Stat panel.

### 5.4. Mẫu số, label và missing series

```promql
100 *
sum(rate(http_requests_total{
  job="checkout-api", status=~"5.."
}[$__rate_interval]))
/
clamp_min(
  sum(rate(http_requests_total{
    job="checkout-api"
  }[$__rate_interval])),
  1e-9
)
```

Đây là **tỷ lệ %** chỉ khi tử số và mẫu số được tính từ cùng bộ request và cả hai có dữ liệu phù hợp. Không suy ra `No data = 0%`: selector sai hoặc scrape lỗi có thể làm cả hai vế rỗng. Thử riêng từng vế bằng refId A/B hoặc Explore, rồi xem từng response để biết đang thiếu ở đâu.

---

## 6. Loki: yêu cầu logs, filter, limit và thời gian

Giả sử dashboard có panel Logs với truy vấn:

```logql
{service="checkout-api", environment="prod"} |= "timeout"
```

Panel trống. Mở Query inspector và kiểm tra:

1. Data source đúng là **Loki** của môi trường cần điều tra, đúng tenant nếu hệ thống multi-tenant.
2. Query đã nội suy `$service`/`$environment` thành nhãn gì. Loki thường chọn streams qua **indexed labels** trong selector; field trong JSON log không tự trở thành label.
3. Khoảng from/to có chứa log khi lỗi xuất hiện không; timezone/event timestamp có đúng không.
4. Query type đang yêu cầu **logs** hay **metrics**; các tùy chọn `limit`, `direction` và time range có làm cắt bớt kết quả không.
5. Response chứa streams/entries hay lỗi parser/permission/timeout; **raw logs** có nhưng transformations/filters sau query lại bỏ hết không.

Một chuỗi kiểm tra tăng dần:

```logql
{service="checkout-api"}
```

```logql
{service="checkout-api"} |= "timeout"
```

Nếu selector đầu có dữ liệu nhưng truy vấn sau rỗng, kiểm tra **nội dung log**, kiểu chữ, khoảng thời gian và bộ lọc. Nếu selector đầu cũng rỗng, kiểm tra **label thực, ingestion pipeline, tenant, retention**. Với Loki, đừng tự giả định log JSON field `environment` là indexed label `environment`.

### Truy vấn logs so với metric sinh từ logs

```logql
sum(
  count_over_time(
    {service="checkout-api"} |= "timeout" [5m]
  )
)
```

Truy vấn trên trả **số dòng log có `timeout` trong mỗi cửa sổ 5 phút**, không phải raw log entries. Query inspector có thể thể hiện response theo **series**, khác với query logs trả danh sách dòng. Nếu panel chọn visualization Logs cho một metric query, định dạng kết quả có thể không phù hợp.

**Không đồng nhất số dòng log với số request lỗi.** Một request có thể ghi nhiều dòng; logging có sampling/rate limits; logs cũng có thể tới muộn hơn metrics.

---

## 7. Tempo: query traces và giới hạn quan sát

Tempo phục vụ dữ liệu tracing. Trong Grafana Explore, bạn có thể tìm trace theo **trace ID** hoặc bằng biểu thức **TraceQL** tương thích, tùy giao diện/plugin và phiên bản.

Ví dụ tìm spans có trạng thái lỗi của một service:

```traceql
{ resource.service.name = "checkout-api" && span:status = error }
```

Trong inspector, các câu hỏi thực tế:

- Query được gửi tới **Tempo data source nào**, có đang dùng đúng môi trường/tenant không?
- Người dùng đang **truy xuất trace theo ID** hay **tìm kiếm** bằng TraceQL? Hai hoạt động có định dạng yêu cầu và giới hạn khác nhau.
- Query time range đã bao phủ lúc trace xảy ra không; giới hạn tìm kiếm, sampling hoặc retention có ảnh hưởng không?
- Response có trace/span data, error hay rỗng? Khi có trace, liệu đủ parent/child spans để giải thích đường đi?
- Trace view không hiển thị nhưng inspector có data: kiểm tra format, plugin tương thích, phiên bản tracing và quyền.

Trong Explore, inspector có thể cho phép **Download traces** ở dạng JSON định dạng hỗ trợ như Jaeger/Zipkin/OTLP tùy kết quả và phiên bản. Không coi định dạng xuất là raw payload gốc của collector.

**Lưu ý về tính đại diện:** Trace được sampling có thể làm một request không còn trong Tempo. Inspector chỉ chứng minh query hiện tại **không tìm thấy** trace trong phạm vi được phép, không chứng minh request chưa từng xảy ra.

---

## 8. SQL và cloud data sources: khi request được tạo từ macro hoặc builder

### 8.1. SQL: truy vấn xem trên editor có macro

Giả sử PostgreSQL panel hiển thị:

```sql
SELECT
  $__timeGroupAlias(created_at, '5m'),
  COUNT(*) AS failed_orders
FROM orders
WHERE $__timeFilter(created_at)
  AND status = 'failed'
GROUP BY 1
ORDER BY 1;
```

Khi chạy, plugin có thể mở rộng `$__timeFilter` và `$__timeGroupAlias` thành điều kiện/cú pháp SQL theo driver, cũng như gửi phạm vi thời gian xuống database. Query inspector/Query editor hoặc generated SQL preview (nếu plugin hỗ trợ) giúp bạn kiểm tra **SQL được thực thi thực tế**.

Nếu response rỗng hoặc báo lỗi:

- Kiểm tra database/schema/table, quyền `SELECT`, host và timezone.
- Kiểm tra time column dùng `created_at` có đúng nghĩa thời điểm cần đo không; nếu muốn “thất bại xảy ra lúc nào” có thể cần `failed_at`.
- Kiểm tra field kiểu time, numeric và **Format: Time series**; Table phù hợp nếu muốn xem raw rows.
- Kiểm tra SQL variable interpolation đã thành chuỗi hợp lệ chưa; trường hợp Multi-value/All dễ sinh điều kiện không mong muốn.
- Quan sát **rows returned**, execution time nếu có; Query inspector không thay thế `EXPLAIN` ở backend để xác nhận database dùng index.

### 8.2. CloudWatch / Azure Monitor / Google Cloud Monitoring

Cloud data source có thể dùng **builder** để tạo yêu cầu đến monitoring API. Trong inspector hãy kiểm tra đúng các chiều cấu hình mà plugin công bố:

| Data source | Điều cần đối chiếu | Sai lệch thường gặp |
| --- | --- | --- |
| **CloudWatch** | AWS account, region, namespace, metric, dimensions, statistic, period | Đúng tên metric nhưng sai region/resource hoặc chọn Sum/Average sai nghĩa |
| **Azure Monitor** | Tenant/subscription, resource/workspace, metric/KQL, time range, aggregation | Có quyền metric nhưng thiếu quyền Log Analytics workspace |
| **Google Cloud Monitoring** | Project, monitored resource, metric type, labels, alignment/aggregation | Chọn sai project, resource type hoặc aligner khiến series rỗng |

Không phải data source nào cũng hiển thị **raw upstream HTTP request** trong inspector. Nếu plugin chỉ trình bày request do Grafana tạo và response đã chuẩn hóa, dùng cloud console/backend logs để đối chiếu khi cần. Lưu ý API quota, chi phí query logs, độ trễ publish và policies.

---

## 9. Phân biệt năm loại vấn đề bằng chứng cứ

| Hiện tượng trên panel | Cần tìm trong Inspector | Hướng kiểm tra kế tiếp |
| --- | --- | --- |
| **Lỗi kết nối, 401/403, timeout, syntax error** | Query/Error có error message, status, refId nào lỗi | Datasource config, credentials, IAM/RBAC, query syntax, network, backend logs |
| **No data, response thành công nhưng rỗng** | Query đúng data source, labels, range? Data/JSON có series/rows không? | Mở rộng query, kiểm tra metric tồn tại/ingestion, retention, sampling |
| **Có dữ liệu nhưng giá trị sai** | Raw values, label sets, unit, interval, numerator/denominator | Kiểm tra query logic, field types, thời gian và phép tổng hợp |
| **Có raw data nhưng visualization trống** | Data/JSON có frame, transformations/expressions có giữ rows không? | Xem format, Time field, overrides, hidden fields, panel type |
| **Panel chậm, nhiều timeout** | Stats/time, query count, frames/rows, request range và resolution | Giới hạn time range, step, filters, cardinality, backend query profile |

### “Không có dữ liệu” khác “không có lỗi”

`No data` có thể xuất hiện khi:

- Không có time series nào phù hợp với selector.
- Data source đúng nhưng query rỗng vì sai time range, labels hoặc variables.
- `rate` có quá ít mẫu do range ngắn hơn scrape interval.
- Loki/Tempo chưa nhận tín hiệu hoặc retention/sampling làm mất kết quả cần tìm.
- Data frames có mặt nhưng transformations/visualization loại bỏ hoặc không nhận dạng được.

**Giá trị số 0** là một kết quả có dữ liệu, khác hoàn toàn với **không có time series/row nào**. Thiết kế dashboard nên phân biệt hai trường hợp để tránh báo “0 lỗi” khi hệ thống giám sát đã ngừng thu thập.

### Khi query B lỗi nhưng panel A vẫn bình thường

Một panel có thể chạy nhiều queries A/B/C; một query lỗi có thể hiển thị cảnh báo, còn query khác trả kết quả. Trong Query inspector, xem **refId** tương ứng. Trước khi sửa toàn bộ data source, hãy xác định **request nào** tạo lỗi, biểu thức đó dùng datasource nào và expression/transformations tham chiếu kết quả ra sao.

---

## 10. Hiệu năng: đọc Stats mà không suy luận quá mức

Stats giúp thấy các số như elapsed time, query count, số rows/frames hoặc dữ liệu xử lý mà Grafana có thể ghi nhận. Nhưng thời gian người dùng cảm nhận gồm nhiều thành phần:

```mermaid
flowchart LR
  A["Frontend gửi query"] --> B["Grafana / plugin"]
  B --> C["Kết nối / network / auth"]
  C --> D["Backend xử lý query"]
  D --> E["Trả và giải mã dữ liệu"]
  E --> F["Transformations / rendering"]
```

Vì vậy **total time** quan sát trong Grafana không tự đồng nghĩa **thời gian CPU thực thi thuần của Prometheus, Loki, Tempo hay SQL database**. Một request có thể chậm do network, queue, cold cache, dữ liệu quá nhiều, transformation nặng hoặc browser yếu. Query inspector là điểm bắt đầu khoanh vùng, không phải profiler toàn tuyến.

### Cách giảm chi phí có cơ sở

- **Prometheus:** Giảm khoảng thời gian hoặc số series, thêm labels giới hạn scope, dùng `sum by` hợp lý, cân nhắc recording rules cho query lặp lại.
- **Loki:** Dùng selector labels đủ chọn lọc, giới hạn time range, tránh quét mọi log streams; chỉnh limit/direction khi tìm logs.
- **Tempo:** Thu hẹp điều kiện service/time range, chọn phương pháp tìm trace/trace ID thích hợp.
- **SQL:** Dùng index, time filter, read replica/reporting table; kiểm tra execution plan tại DB khi cần.
- **Cloud:** Giảm dimensions, chọn period hợp lý, theo dõi quota và chi phí của Logs Insights/KQL.
- **Grafana:** Điều chỉnh Max data points, Min interval, refresh interval và transformations để phù hợp màn hình/ngữ cảnh; xác nhận thay đổi bằng **một cặp request/response mới**.

Một query ít mẫu hơn chưa chắc chính xác hơn hay rẻ hơn trong mọi tình huống; kiểm tra cả ý nghĩa dữ liệu sau khi thay đổi step/aggregation.

---

## 11. Tình huống xuyên suốt: panel 5xx “No data”, Explore có kết quả

### Bối cảnh

Dashboard production có panel **Checkout 5xx rate (requests/s)**. Người trực ca thấy **No data**, trong khi trực tiếp chạy selector trong Prometheus thì thấy counter tăng.

Query editor của panel:

```promql
sum(rate(http_requests_total{
  job="$job",
  env="$environment",
  status=~"5.."
}[$__rate_interval]))
```

Variables:

| Variable | Giá trị trên dashboard | Thực tế exporter |
| --- | --- | --- |
| `$job` | `checkout-api` | `job="checkout-api"` |
| `$environment` | `production` | `env="prod"` |

Ngoài ra, scrape interval thực của Prometheus là **60 giây**, nhưng cấu hình data source đang đặt **15 giây**.

### Lượt điều tra 1 — Request đã được nội suy sai nhãn

Mở **panel → Inspect → Query → Refresh**. Query inspector hiển thị query đã nội suy:

```promql
sum(rate(http_requests_total{
  job="checkout-api",
  env="production",
  status=~"5.."
}[1m]))
```

Response không có series, dù không có syntax error. Hai dấu hiệu:

- `env="production"` không khớp label thực `env="prod"`.
- Window `[1m]` không phù hợp để tính `rate` ổn định trên dữ liệu scrape mỗi 60 giây.

**Thứ tự sửa:** Đầu tiên sửa mapping variable `environment` để giá trị query là `prod`, sau đó Refresh và xem response. Nếu vẫn thiếu/không ổn định, tiếp tục kiểm tra cửa sổ rate.

### Lượt điều tra 2 — Range window quá ngắn

Sau khi sửa label, request có thể thành:

```promql
sum(rate(http_requests_total{
  job="checkout-api",
  env="prod",
  status=~"5.."
}[1m]))
```

Với scrape 60 giây, một cửa sổ đúng 1 phút thường có quá ít mẫu cho `rate()`, đặc biệt do lệch timestamp và gaps. **Thử truy vấn có range đủ dài** trong Explore để xác nhận:

```promql
sum(rate(http_requests_total{
  job="checkout-api",
  env="prod",
  status=~"5.."
}[5m]))
```

Nếu query cố định `[5m]` cho kết quả, quay lại chỉnh **Prometheus Scrape interval** hoặc Min step phù hợp để `$__rate_interval` được tính đúng. Duy trì `$__rate_interval` cho panel thích ứng nhiều độ rộng/time range thay vì mặc định cố định `[5m]` cho mọi mục đích.

### Lượt điều tra 3 — Kiểm chứng sau sửa

1. Mở lại dashboard ở độ rộng panel thật, đúng production, chốt time range 10:00–10:30.
2. Query inspector cho thấy `env="prod"` và range window đủ cho scrape interval đã cấu hình.
3. **Data/JSON** chứa time series có timestamps và giá trị (ví dụ `0.12 requests/s`) hoặc trả 0 nếu backend có series thể hiện 0.
4. Panel hiển thị đường dữ liệu đúng; Unit là **requests/s**.
5. Đối chiếu log lỗi ở Loki và trace trong Tempo để hiểu sự cố, không suy diễn từ việc panel sửa xong rằng backend application cũng đã hồi phục.

**Kết luận sự cố dashboard:** Query gửi đi đã lọc **sai environment label** và có **rate interval không phù hợp** với scrape configuration. Cần ghi nhận hai lỗi cấu hình riêng, thay vì ghi “Prometheus không có dữ liệu”.

---

## 12. Mẫu ghi chú debug có thể tái sử dụng

Có thể dùng bảng sau trong ticket nội bộ hoặc incident report. Không đưa vào đây token hay nội dung phản hồi nhạy cảm.

| Mục | Dữ liệu cần ghi |
| --- | --- |
| Panel / dashboard | Tên và UID hoặc URL nội bộ được phép chia sẻ |
| Thời điểm kiểm tra | UTC timestamp và khoảng from/to |
| Data source | Type/UID, môi trường, tenant/resource khi cần |
| Query refId | A / B / C |
| Query sau nội suy | Biểu thức đã loại bỏ credentials/PII |
| Query options | Instant/range, interval/step, maxDataPoints, limits |
| Inspector response | Thành công/rỗng/lỗi; số frames/rows/series, error tóm tắt |
| Raw data vs panel | Có dữ liệu trước transformation không; có sai unit/format không |
| Giả thuyết | Vì sao request/response không như kỳ vọng |
| Thay đổi đã thử | Mỗi lần thay một yếu tố |
| Kết quả xác minh | Request/response mới và trạng thái panel |
| Việc còn lại | Instrumentation, retention, quyền, backend logs, tối ưu query |

### An toàn khi sao chép inspector

Query inspector có thể chứa **query text, labels, IDs, hostnames, database/table names, log bodies, traces và dữ liệu khách hàng**. Tùy cấu hình/plugin, metadata có thể chứa URL/token hoặc dữ liệu nhạy cảm khác. **Không giả định nội dung Copy to clipboard đã được che bí mật hoàn toàn.**

Trước khi đưa request/response vào ticket hoặc chat:

- Loại bỏ **Authorization headers, API keys, passwords, cookies, tokens** và endpoint nội bộ không cần thiết.
- Ẩn/hash thông tin định danh khách hàng, order IDs, trace IDs nhạy cảm và nội dung log chứa PII khi không có quyền chia sẻ.
- Chỉ giữ **query tối thiểu**, loại lỗi, thông số range/step cần tái hiện và các trường dữ liệu đã làm sạch.
- Chọn nơi lưu có phân quyền phù hợp; tránh gửi nguyên JSON trace hay SQL results công khai.
- Khi cần debug sâu, dùng audit/backend logs theo quyền được cấp thay vì nâng quyền data source tùy tiện.

---

## 13. Checklist thao tác trước khi kết luận panel lỗi

- [ ] Đã xác định đúng **dashboard/panel, data source UID và query refId**.
- [ ] Đã ghi lại **time range tuyệt đối, timezone, variables và panel overrides**.
- [ ] Đã mở **Query inspector** và **Refresh** để lấy request/response mới.
- [ ] Đã kiểm tra **query sau nội suy**, labels, tenant, query mode và các macro.
- [ ] Đã kiểm tra `$__rate_interval` hoặc `$__interval`, step/min step, maxDataPoints nếu là Prometheus.
- [ ] Đã phân biệt **error**, **response thành công nhưng rỗng**, **có dữ liệu nhưng giá trị sai**.
- [ ] Đã xem Data/JSON, timestamps, fields, rows, labels và unit trước khi sửa visualization.
- [ ] Đã kiểm tra **transformations, expressions, panel type và field overrides** nếu raw data có sẵn.
- [ ] Đã tái hiện trong Explore **cùng** phạm vi và data source nếu cần.
- [ ] Đã thay một biến mỗi lần, Refresh lại và giữ bằng chứng trước/sau.
- [ ] Đã che thông tin nhạy cảm trước khi sao chép request/response.
- [ ] Đã kiểm tra lại dashboard ở độ rộng, time range và môi trường thực tế.

---

## 14. Bài tập và đáp án

### Bài 1 — Phân loại nguyên nhân

Một panel báo **No data**, Query inspector không có error, response có 0 frames. Query sau nội suy là:

```promql
up{job="checkout-api", env="production"}
```

Trong Explore, query `up{job="checkout-api"}` trả về series với `env="prod"`.

**Câu hỏi:** Lỗi nằm ở đâu? Có thể kết luận ứng dụng bị down hay không?

### Bài 2 — Query chạy nhưng panel trống

Inspector Data có hai fields `Time` và `Value`, 600 rows, nhưng panel hiển thị “No data” sau khi thêm transformation **Filter fields by name**.

**Câu hỏi:** Nên kiểm tra gì trước? Có cần sửa datasource hay không?

### Bài 3 — Rate interval

Prometheus scrape mỗi **60 giây**, nhưng request mà Query inspector cho thấy dùng `rate(metric[30s])`.

**Câu hỏi:** Vì sao dễ không có dữ liệu? Nên sửa ở tầng nào?

### Bài 4 — Loki logs và metrics

Hai query được chạy:

```logql
{service="checkout-api"} |= "timeout"
```

```logql
sum(count_over_time({service="checkout-api"} |= "timeout" [5m]))
```

**Câu hỏi:** Query nào trả dòng log, query nào trả time series? Có thể chọn cùng một kiểu panel và hiểu cùng đơn vị không?

### Bài 5 — Chậm ở đâu?

Stats cho thấy request Grafana mất 8 giây. Người vận hành khẳng định “Prometheus phải mất đúng 8 giây tính toán”.

**Câu hỏi:** Kết luận đã đủ căn cứ chưa? Nêu các phần có thể đóng góp vào thời gian.

### Bài 6 — Bảo vệ dữ liệu debug

Một đồng nghiệp muốn dán toàn bộ Query inspector JSON của log thanh toán lên issue tracker công khai.

**Câu hỏi:** Cần xử lý gì trước khi chia sẻ?

### Đáp án tham khảo

1. **Sai giá trị label trong variable/query**: `production` khác `prod`. Response rỗng không chứng minh ứng dụng down; sửa mapping hoặc selector rồi kiểm tra `up` có mẫu và giá trị nào.
2. Xem dữ liệu **trước/sau transformation** và rule lọc có giữ `Time`/`Value` không; tạm vô hiệu hóa transformation để đối chiếu. Nguồn đã trả 600 rows nên chưa có bằng chứng phải sửa datasource.
3. `rate` cần đủ mẫu trong window; cửa sổ 30 giây nhỏ hơn scrape interval 60 giây nên thường rỗng. Kiểm tra query và cấu hình scrape interval/Min step của Prometheus data source, dùng `$__rate_interval` đúng cách; xác nhận qua request sau sửa.
4. Query thứ nhất trả **log entries**; query thứ hai trả **số dòng log mỗi cửa sổ 5 phút** dạng time series. Chọn visualization và Unit theo bản chất dữ liệu; không coi kết quả time series là một dòng log.
5. **Chưa.** Con số có thể gồm network, Grafana/plugin, backend queue/query, serialization, transfer và các bước xử lý khác. Cần số liệu phía Prometheus hoặc distributed tracing để xác định thời gian engine thực sự.
6. Che tokens/headers, hostnames nhạy cảm, order/customer identifiers, log bodies chứa PII; chỉ chia sẻ phần request/response tối thiểu đã làm sạch và nơi được cấp quyền.

---

## 15. Ghi nhớ và tài liệu chính thức

**Query inspector trả lời câu hỏi “Grafana đã yêu cầu gì và nhận về gì?”** Khi panel không như kỳ vọng, đi theo thứ tự **ngữ cảnh → request đã nội suy → response → data frames → transformations → visualization**. Cách làm này tránh sửa mò những tùy chọn chỉ ảnh hưởng giao diện trong khi nguyên nhân nằm ở label, macro, time range, quyền, ingestion hoặc backend.

Tài liệu chính thức để tra cứu giao diện và chi tiết phiên bản:

- [Grafana — The panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/)
- [Grafana — Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana — Prometheus template variables và rate interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/)
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
