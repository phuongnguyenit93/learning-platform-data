# Tái sử dụng kết quả khi nhiều panel cần cùng một truy vấn

## Mục tiêu và tình huống mở đầu

Trong dashboard vận hành `checkout-api`, nhóm SRE đặt bốn panel cạnh nhau:

1. **HTTP requests/s theo status class** — Time series phân tách 2xx, 4xx, 5xx.
2. **Tổng request rate** — Stat biểu diễn tất cả requests/giây.
3. **Tỷ lệ 5xx** — Stat/Time series biểu diễn lỗi 5xx so với tổng requests.
4. **Bảng theo nhóm status** — Table hiển thị 2xx/4xx/5xx và giá trị cuối.

Nếu cả bốn panel cùng gửi các truy vấn gần giống tới Prometheus sau mỗi lần refresh, hệ thống có thể tốn bốn lần việc đọc và tính toán cho dữ liệu trùng lặp. Tình huống còn rõ hơn khi 12 panel của một dashboard đều dùng truy vấn LogQL đắt hoặc cùng tập time series có cardinality cao.

Trong chương **Hiệu năng dashboard**, bài này giải thích cách **tái sử dụng kết quả khi nhiều panel cần cùng một truy vấn**: chọn đúng nơi chia sẻ, dùng các tính năng Grafana phù hợp, phân biệt chia sẻ kết quả với cache và quy tắc tính toán trước, sau đó đo hiệu quả thay vì suy đoán.

Phạm vi module `OBSERVABILITY_VISUALIZATION_GRAFANA` là thiết kế Grafana dashboard để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Sau bài học, bạn có thể

- Mô tả vì sao các panel giống truy vấn có thể tạo nhiều requests, tăng áp lực lên datasource và làm dashboard tải chậm.
- Phân biệt **kết quả query**, **biến dashboard**, **transformation**, **library panel**, **query caching** và **recording rule**.
- Sử dụng **Dashboard data source** của Grafana để tham chiếu kết quả từ một panel khác **trong cùng dashboard**, khi phiên bản triển khai hỗ trợ.
- Chọn một nguồn dữ liệu chung có đủ time resolution, dimensions và fields để nhiều panel tiêu thụ mà không làm sai số liệu.
- Xây các panel độc lập về trình bày từ kết quả truy vấn chung bằng Filter/Reduce/Join/Add field from calculation và kiểm tra tính đúng đắn.
- Phát hiện trường hợp **không** nên chia sẻ: khác time range, khác filter/tenant, khác step, khác nguồn hay khác ngữ nghĩa.
- Biết khi nào nên chuyển tính toán sang **Prometheus recording rules** hoặc backend pre-aggregation thay vì làm transformations trên browser.
- Hiểu cách **query caching** giảm chi phí backend nhưng không tự làm tất cả panel trở thành một truy vấn.
- Đo số lượng queries, latency, response size, điểm dữ liệu, CPU/băng thông và tính đúng của SLI trước/sau.
- Thiết kế phương án fallback, kiểm thử No data/Error, quyền truy cập, sự phụ thuộc panel và Dashboard-as-Code.

> **Kết luận quan trọng:** “Tái sử dụng kết quả” không có nghĩa đơn giản là sao chép câu PromQL sang nhiều panel. Cần **một truy vấn gốc cung cấp cùng kết quả dữ liệu**, các panel tiêu thụ phần cần thiết từ kết quả đó, hoặc giảm chi phí chung ở backend bằng cache/recording rules. Việc tối ưu chỉ thành công khi cả **hiệu năng và ngữ nghĩa của dữ liệu** được giữ đúng.

---

## 1. Vấn đề: nhiều panel, cùng dữ liệu, nhiều lần chạy query

### 1.1. Hành vi mặc định phải đo trên hệ thống thật

Thông thường, mỗi panel Grafana có cấu hình query riêng và được làm mới theo chu kỳ dashboard/panel. Nếu ba panel chứa cùng biểu thức PromQL:

~~~promql
sum by (status_class) (
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production"
  }[$__rate_interval])
)
~~~

thì ba panel **có thể** tạo ra ba lần gọi query riêng. Số lần datasource thực sự làm việc còn tùy vào cơ chế của Grafana version, plugin, cache/proxy, backend và thời điểm làm mới.

**Không nên khẳng định máy chủ luôn chạy N lần phép tính** chỉ từ số panel; hãy kiểm tra Query inspector, network traffic và datasource metrics. Dù kết quả backend được cache, browser vẫn có thể xử lý nhiều data frames hoặc panel vẫn có transformation/render cost riêng.

### 1.2. Chi phí thường nằm ở đâu?

| Lớp | Việc phải làm | Dấu hiệu chi phí |
| --- | --- | --- |
| Browser/Grafana frontend | Gửi requests, nhận frame, transforms, render | UI lag, memory/CPU tăng, scroll chậm |
| Grafana server/proxy | Phục vụ query, quản lý data source access, cache nếu có | Query throughput, latency, lỗi timeout |
| Prometheus/Mimir/backend metrics | Đọc series, tính rate/sum/histogram | CPU, memory, query queue, thời gian thực thi |
| Loki/backend logs | Tìm streams, quét chunks, parse/filter | Bytes/chunks scanned, query latency |
| Tempo/backend traces | Tìm kiếm traces/TraceQL, trả span data | Search latency, số trace/span phản hồi |
| Network | Chuyển requests/responses | Payload size, retries, bandwidth |
| Rendering | Vẽ nhiều series, points, tables | Frames, số điểm cần vẽ, FPS/interaction |

Tối ưu ở một lớp có thể không giúp lớp khác. Ví dụ caching giảm quét Prometheus nhưng 10 bảng nhiều dòng vẫn cần render 10 lần.

### 1.3. Ba câu hỏi phải trả lời

1. **Truy vấn có thực sự giống nhau không?** Cùng datasource, tenant, selector, time range, resolution, variables, transformation assumptions?
2. **Kết quả có thể làm nguồn chung không?** Các panel cần cùng data frames và khác nhau chủ yếu ở cách hiển thị?
3. **Chi phí nào đang chiếm ưu thế?** Backend execution, network transfer, browser transformations hay render?

Nếu câu trả lời chưa rõ, tối ưu “bằng cảm giác” có thể làm dashboard phức tạp hơn mà không nhanh hơn.

### 1.4. Mô hình trước và sau

**Không chia sẻ kết quả:**

~~~mermaid
flowchart TD
    D[Dashboard refresh] --> P1[Panel A: Time series]
    D --> P2[Panel B: Stat tổng]
    D --> P3[Panel C: Stat 5xx]
    P1 --> Q1[PromQL query]
    P2 --> Q2[PromQL query]
    P3 --> Q3[PromQL query]
    Q1 --> DS[(Prometheus)]
    Q2 --> DS
    Q3 --> DS
~~~

**Chia sẻ kết quả trong dashboard, nếu dữ liệu tương thích:**

~~~mermaid
flowchart TD
    D[Dashboard refresh] --> SRC[Panel nguồn: query gốc]
    SRC --> DS[(Prometheus)]
    SRC --> A[Panel A: biểu đồ]
    SRC --> B[Panel B: Reduce / Stat]
    SRC --> C[Panel C: Filter / Calculate]
    SRC --> T[Panel D: Table]
~~~

Các nhánh phía sau panel nguồn là **phụ thuộc dữ liệu**. Panel nhận có thể có transformations và visualization riêng; không vì thế mà bảo đảm nó không tạo bất kỳ request/CPU cost nào. Cần xác minh actual behavior.

---

## 2. Phân biệt các cơ chế dễ bị gọi chung là “tái sử dụng”

### 2.1. Bảng so sánh tổng quan

| Cơ chế | Thứ được tái sử dụng | Giảm số truy vấn backend? | Phạm vi | Giới hạn lớn |
| --- | --- | --- | --- | --- |
| **Dashboard data source** | Kết quả query của panel nguồn | Có thể giảm các truy vấn trùng khi cấu hình đúng | Các panel **cùng một dashboard** | Phụ thuộc panel nguồn, shape/range/refresh |
| **Library panel** | Cấu hình panel dùng chung | **Không mặc định** | Nhiều dashboard | Đồng nhất UI/config, không có nghĩa một query execution |
| **Dashboard variables** | Giá trị filter/query parameter | Không mặc định | Dashboard và các panel | Có thể gây thêm variable queries |
| **Panel transformations** | Tính toán/đổi dạng kết quả trong panel | Không tự chia sẻ giữa panel khác | Mỗi panel nhận data frame | Browser/render cost, thiếu dữ liệu gốc |
| **Query caching** | Response của truy vấn được cache | Có thể giảm backend work | Tùy edition/plugin/cache scope | Expiry, key, stale behavior, quyền |
| **Prometheus recording rules** | Kết quả phép tính được tính định kỳ và lưu thành series | Giảm chi phí truy vấn lặp phép tính nặng | Nhiều dashboards/consumers | Storage/cardinality/độ trễ/evaluation |
| **Materialized views/pre-aggregation** | Dữ liệu tổng hợp phía nguồn | Tùy backend | Nhiều clients | Freshness, bảo trì, scope và schema |
| **Chia sẻ query text/snippets** | Chuỗi biểu thức query | **Không** | Code repository/template | Chỉ tránh copy logic, vẫn chạy độc lập |

### 2.2. Library panel không phải cache

Library panel giúp dùng cùng một cấu hình panel ở nhiều dashboard. Khi source library panel đổi, những dashboard dùng nó có thể nhận phiên bản cấu hình cập nhật. Tuy nhiên:

- Mỗi lần dashboard được mở, mỗi panel instance vẫn có lifecycle truy vấn và hiển thị.
- Không có lời hứa rằng 10 library panels giống nhau tạo đúng **một** query request.
- Nếu cần hiệu năng, phải đo hoặc dùng Dashboard data source/caching/recording rule tùy mục tiêu.
- Library panel phù hợp kiểm soát **tính nhất quán của định nghĩa**, không thay cơ chế chia sẻ result set.

### 2.3. Variables không phải “kết quả query gốc”

Một biến `$service` giúp nhiều panel lọc cùng service. Biến không tự chứa kết quả PromQL/LogQL mà các panel cần. Hơn nữa, query variables có thể tự làm việc với datasource mỗi lần refresh theo cấu hình.

Đừng nhầm **dùng chung đầu vào** với **dùng chung dữ liệu đầu ra**.

### 2.4. Transformation không mặc định được chia sẻ

Grafana transformations như `Reduce`, `Filter fields by name`, `Join by field`, `Add field from calculation` áp dụng trên dữ liệu của panel đang cấu hình.

Nếu copy transformation sang panel khác nhưng cả hai panel có query riêng, backend vẫn có thể nhận hai requests. Nếu panel nhận dùng Dashboard data source lấy từ một panel nguồn, transformation của panel nhận sẽ xử lý trên kết quả được tham chiếu.

Không giả định panel nhận có thể lấy kết quả **đã qua transformations của panel nguồn**: trong cấu hình thông dụng, Dashboard data source tái sử dụng **query result của nguồn**, còn pipeline transformations/visualization của panel nhận là độc lập. Kiểm tra bằng data frame inspect và phiên bản Grafana thực tế.

### 2.5. Cache và recording rule khác mục tiêu

**Cache:** một truy vấn có thể trả response nhanh hơn nếu request khớp cache key và cache chưa hết hạn. Nó không biến tự động N panel thành một panel hoặc cho phép mọi sự khác biệt time range/step dùng lại cùng response.

**Recording rule:** tính sẵn một biểu thức định kỳ rồi lưu ra metric mới; mọi dashboard vẫn truy vấn metric đó theo yêu cầu của mình, nhưng câu query nhẹ hơn. Đây là một dạng **tái sử dụng phép tính**, không phải tự động chia sẻ một response giữa panels.

### 2.6. Chọn cơ chế bằng câu hỏi

- Cần **cùng kết quả trong các panel của một dashboard** → ưu tiên xem xét **Dashboard data source**.
- Cần **cùng cấu hình panel trên nhiều dashboard** → library panel hoặc dashboard template, không tự hứa giảm queries.
- Cần **cùng phép tính nặng qua nhiều dashboard/alerts** → recording rule hoặc backend pre-aggregation.
- Có **nhiều yêu cầu giống nhau lặp theo thời gian** → xem query caching nếu môi trường hỗ trợ.
- Vấn đề chủ yếu là **quá nhiều points/series được vẽ** → giảm cardinality, resolution, series, transformations và layout; chia sẻ backend query chưa chắc đủ.

---

## 3. Dashboard data source: tính năng dùng kết quả của panel khác

### 3.1. Ý tưởng

Grafana có built-in **Dashboard data source** (có thể thấy trong trình chọn data source dưới tên “Dashboard” hoặc tùy vị trí UI phiên bản). Thay vì truy vấn Prometheus/Loki trực tiếp, một panel tiêu thụ chọn **kết quả từ một panel khác trong chính dashboard hiện tại**.

Ví dụ:
- Panel A chứa truy vấn gốc và hiển thị Time series.
- Panel B chọn **Dashboard** → **Use results from panel: Panel A**, rồi Reduce thành Stat.
- Panel C cũng chọn Panel A, lọc nhóm status thành Table.
- Panel D chọn Panel A và tính toán từ frame phù hợp.

Mục tiêu: **một lần truy vấn gốc** cung cấp data frames cho những cách hiển thị khác nhau, thay vì lặp lại query giống hệt nhau trong nhiều panel.

### 3.2. Các điều kiện quan trọng

1. **Cùng dashboard:** không dùng tính năng này như một dịch vụ chung chia sẻ arbitrary query results giữa các dashboard khác nhau.
2. **Có panel nguồn:** panel phải chứa query gốc cho datasource được hỗ trợ và trả frame có ích.
3. **Đúng frame shape:** panel nhận chỉ có thể trình bày/tính toán từ dữ liệu thực sự có trong kết quả nguồn.
4. **Thời gian/refresh hợp lý:** cần kiểm thử dashboard refresh, time picker, variables và trạng thái loading.
5. **Nguồn không bị hỏng:** khi nguồn query lỗi/no data, các panel phụ thuộc có thể cùng mất kết quả.
6. **Không tạo vòng phụ thuộc:** panel nguồn nên truy vấn datasource thật; tránh cấu hình panel A tham chiếu B còn B lại tham chiếu A.
7. **Đo trước/sau:** kiểm chứng số requests backend và thời gian render trong phiên bản triển khai, không dựa vào giả định lý thuyết.

### 3.3. Những gì không thể “bịa” từ dữ liệu nguồn

Một panel nhận chỉ có thể tính từ tập fields/labels và độ phân giải đã có. Nếu nguồn:

~~~text
Time    total_requests_per_second
10:00   120
10:01   130
~~~

thì không thể suy ra chính xác `5xx requests/s` cho từng phút chỉ từ cột total. Ngay cả khi có số requests thành công, dữ liệu nguồn có thể đã bị aggregate mất label `status_class`.

Muốn các panel tái sử dụng để hiển thị total, 5xx rate và breakdown, nguồn phải giữ **đủ chi tiết**, hoặc phải có thêm query/recording rule.

### 3.4. Kết quả nguồn và transformation riêng

Giả sử query gốc trả nhiều series theo `status_class`. Panel nguồn hiển thị Time series, còn panel nhận:
- Dùng `Filter fields by name` hay `Filter data by values` phù hợp.
- `Reduce` thành Last để hiển thị giá trị cuối.
- `Labels to fields` để đưa series sang cột nếu shape phù hợp.
- `Add field from calculation` để tính tỷ lệ hoặc tổng, sau khi align/join đúng.
- `Organize fields` để sắp thứ tự/bỏ cột không cần hiển thị.

**Quan trọng:** Tên transformation và các bước cần thiết phụ thuộc frame shape và Grafana version; người học phải kiểm tra frame trong Inspect và không gán sẵn một pipeline mà không xác minh.

### 3.5. Giới hạn của panel nguồn “ẩn”

Một ý tưởng thường gặp là đặt panel nguồn trong row collapse hoặc ẩn hoàn toàn để người xem không thấy query panel. Nhưng nếu cách ẩn/collapse ảnh hưởng lifecycle, lazy loading hoặc refresh của panel nguồn trong Grafana version/plugin đang dùng, các panel phụ thuộc có thể không nhận dữ liệu như dự tính.

Phương án an toàn:
- Để panel nguồn là một panel có ích, ví dụ “Requests by status”.
- Nếu đặt nó trong row collapsible, **kiểm thử trạng thái row đóng/mở**, refresh và time picker.
- Không giả định panel không được render vẫn luôn thực thi query.
- Nếu cần nguồn dữ liệu hoàn toàn độc lập khỏi UI layout, cân nhắc recording rule/backend shared query thay vì dựa vào panel ẩn.

---

## 4. Thiết kế nguồn chung trước khi tạo panel phụ thuộc

### 4.1. Dựng “hợp đồng dữ liệu” cho panel nguồn

Hãy ghi:

| Thuộc tính | Cần xác định |
| --- | --- |
| Datasource | Loại, UID, organization/tenant |
| Query | PromQL/LogQL/SQL/TraceQL cụ thể |
| Time range | Cửa sổ dashboard hay override |
| Query type | Range query hay instant |
| Step/resolution | Khoảng cách mẫu, max data points, min interval |
| Label dimensions | Service, environment, status, instance ... |
| Fields | Time, numeric values, string labels |
| Unit | Requests/s, %, ms, bytes... |
| Expected cardinality | Bao nhiêu series/frames, tối đa bao nhiêu points |
| Freshness | Chu kỳ scrape/ingest, refresh/TTL |
| No data/error | Trạng thái và hành vi phụ thuộc |
| Consumers | Panel nào dùng dữ liệu này và cần gì |

Đây là tài liệu **thiết kế query**, không phải tính năng khai báo schema bắt buộc của Grafana.

### 4.2. Đừng tối ưu quá sớm bằng một “query khổng lồ”

Nếu nguồn gom tất cả service, instance, path, status, method rồi đẩy xuống browser để lọc, một backend query duy nhất có thể còn tốn hơn bốn query gọn. Dữ liệu trả về có thể chứa hàng nghìn series, hàng triệu points và thông tin mà một số panel/viewer không cần.

**Nguyên tắc:** chia sẻ **phần giao nhau có ích** giữa các panel. Không ép mọi panel của dashboard dùng một nguồn duy nhất.

### 4.3. Chọn đủ dimensions cho các panel

Ví dụ query gốc:

~~~promql
sum by (status_class) (
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production"
  }[$__rate_interval])
)
~~~

Đầu ra có thể gồm time series theo `status_class`:
- 2xx rate.
- 4xx rate.
- 5xx rate.

Đây là tập phù hợp để:
- Vẽ breakdown theo status class.
- Tổng hợp requests/s.
- Lấy 5xx rate.
- Tạo bảng status bằng transformation.

Nhưng nếu một panel cần latency từ histogram thì query nguồn này **không chứa buckets** nên phải truy vấn khác.

### 4.4. Time resolution quan trọng

Nếu source panel có `Max data points` thấp hoặc `Min interval` lớn, kết quả được tái sử dụng có thể chỉ có các mốc thưa. Panel Stat lấy Last có thể vẫn dễ đọc, nhưng một Time series cần độ phân giải chi tiết hơn có thể mất spikes.

Mặt khác, nguồn có rất nhiều points để phục vụ một panel chi tiết có thể làm các panel Stat/Table tiêu thụ payload lớn không cần thiết.

Tối ưu hợp lý có thể là:
- Nhóm panel **cùng resolution** dùng một nguồn.
- Panel high-resolution riêng chỉ khi người xem drill-down.
- Panel tổng quan dùng recording rule/aggregation phù hợp.
- Tránh đặt `Max data points` chỉ theo kích thước một panel nếu có nhiều consumers cần mức chi tiết khác nhau.

### 4.5. Instant và range không phải dữ liệu tương đương

Một Prometheus instant query trả giá trị tại thời điểm đánh giá. Range query trả chuỗi điểm theo thời gian. Một panel Time series cần lịch sử; không thể tạo lại lịch sử từ một instant value.

Ngược lại, một panel Stat lấy điểm cuối từ range result có thể phù hợp nhưng phải hiểu khoảng thời gian, last non-null semantics và freshness, thay vì coi việc giảm frame là đồng nghĩa một instant query tại “now”.

### 4.6. Unit và semantic types

Nếu nguồn trả `requests/s`, panel nhận phải giữ đơn vị đó. Không tự đổi sang `requests` khi Reduce; một phép Reduce trên rate series không biến tốc độ thành số lượng requests trong kỳ.

Tương tự:
- `0.025` là fraction, thường hiển thị 2.5% với unit phù hợp.
- `250` milliseconds không tự trở thành seconds chỉ vì setting Unit.
- `Last` khác `Mean`, `Max` và `Total`.
- `sum over time` của rate sample không tự luôn bằng request count; còn phụ thuộc khoảng mẫu/integration.

### 4.7. Chọn source panel có trách nhiệm rõ

Đặt tên panel gốc có thể là “HTTP request rate by status (shared source)”, có description nêu:
- Query đang dùng.
- Các panel consumers.
- Datasource UID.
- Hướng dẫn không đổi labels/time resolution tùy ý.
- Owner.
- Cách test sau thay đổi.

Không cần thêm “shared source” vào tiêu đề hiển thị nếu làm rối UX; có thể ghi trong description và dashboard-as-code documentation.


---

## 5. Cấu hình từng bước: một panel nguồn, nhiều panel nhận

### 5.1. Chuẩn bị môi trường và dữ liệu

Trong Grafana staging hoặc dashboard thử nghiệm được cấp phép:

- Có datasource Prometheus hoạt động.
- Có counter HTTP requests với label `status_class` hoặc có thể thay bằng metric/label thật.
- Có dashboard chứa time picker và các variables cần thiết.
- Có quyền Edit trên dashboard thử nghiệm.
- Có thể mở Query inspector để quan sát requests/responses.
- Không dùng tài khoản Admin làm đại diện cho mọi viewer khi dashboard chứa nhiều tenant.

Đặt một time range dễ kiểm tra, chẳng hạn Last 1 hour, cùng một lựa chọn `service=checkout-api` và `environment=production` nếu dữ liệu test hợp lệ.

### 5.2. Bước A — Tạo panel nguồn

1. Mở dashboard → **Add visualization** hoặc panel editor tùy Grafana version.
2. Chọn Prometheus datasource thật.
3. Tạo query trả nhiều series theo status class, ví dụ:

~~~promql
sum by (status_class) (
  rate(http_requests_total{
    service_name=~"$service",
    environment=~"$environment"
  }[$__rate_interval])
)
~~~

4. Chọn **Time series** và đặt title có ý nghĩa, ví dụ `HTTP request rate by status`.
5. Đặt Unit đúng: `requests/sec` hoặc unit rate tương đương của Grafana.
6. Kiểm tra legend hiển thị `status_class`, không phải chỉ tên query `A`.
7. Lưu dashboard, giữ panel ID ổn định.
8. Kiểm tra time range, labels và response để chắc rằng nguồn có frame cần thiết.

**Lưu ý thực tế:** `status_class` là label minh họa; nếu instrumentation chỉ cung cấp `status_code` như 200/404/500 thì cần xem xét cách tổng hợp nhóm mã đúng, không đổi label tùy tiện trong query mà chưa có quy tắc chuyển đổi.

### 5.3. Bước B — Tạo panel nhận từ Dashboard data source

1. Thêm panel mới hoặc duplicate một panel hiển thị rồi chỉnh data source.
2. Trong phần chọn data source, chọn **Dashboard** (Dashboard data source tích hợp).
3. Tìm trường **Use results from panel** hoặc tên tương tự trong phiên bản đang chạy.
4. Chọn panel nguồn `HTTP request rate by status`.
5. Quan sát data frames và labels mà panel nhận thực tế nhận được.
6. Chọn visualization khác, ví dụ **Stat**.
7. Dùng transformation phù hợp để Reduce/Calculate từ dữ liệu nguồn.
8. Đặt Display name, Unit và No value rõ ràng.
9. Lưu, mở lại dashboard và xác minh panel nhận có dữ liệu.

Nếu UI không có Dashboard datasource hoặc tùy chọn khác với mô tả, hãy đối chiếu tính năng/phiên bản Grafana; không chọn Prometheus rồi tự sao chép query với kỳ vọng là đã chia sẻ results.

### 5.4. Bước C — Tạo panel Table

1. Tạo panel thứ ba, chọn **Dashboard** data source.
2. Chọn cùng panel nguồn.
3. Chọn visualization **Table**.
4. Kiểm tra raw query frames: mỗi status class là một series hay là một field?
5. Dùng transformation `Labels to fields` hoặc `Series to rows` khi phù hợp với shape/version.
6. Dùng `Reduce` hoặc chế độ calculation phù hợp nếu muốn bảng chỉ hiển thị điểm gần nhất.
7. Giữ cột `status_class` và giá trị, đơn vị `requests/s`.
8. Không thay null thành zero tùy tiện; một status class biến mất có thể là thiếu series, không nhất thiết có rate zero.
9. Lưu và kiểm tra số liệu Table so với Time series tại cùng thời điểm.

### 5.5. Bước D — Tạo panel cần phép tính

Panel thứ tư muốn hiển thị tổng request rate hoặc tỷ lệ 5xx. Có hai cách:

- **Cách 1:** biến đổi từ kết quả nguồn nếu đủ dữ liệu, có thể alignment và kiểm tra denominator chính xác.
- **Cách 2:** giữ một query chuyên biệt ở Prometheus hoặc dùng recording rule cho SLI nếu việc tính trong browser quá phức tạp hoặc tiềm ẩn sai.

Cách 1 **không mặc định tối ưu hơn**. Chẳng hạn nếu nguồn trả dữ liệu đã làm tròn hoặc mất label/điểm thời gian, một phép sum/ratio trên frames có thể không tương đương với PromQL nguyên thủy.

### 5.6. Bước E — Đo và so sánh

Trước khi chuyển panel nhận sang Dashboard data source:
- Ghi số Prometheus query requests và latency.
- Ghi số panels, refresh interval và time range.
- Ghi thời gian cho tới khi dashboard đọc được.
- Kiểm tra frame/series count và payload size.

Sau khi chuyển:
- Mở Query inspector ở nguồn và panel nhận.
- Quan sát requests lên datasource thật.
- Đối chiếu values, labels và time points.
- Tắt/bật variable hoặc đổi time range để test refresh.
- Kiểm tra cả lúc source No data, Error, Loading.
- Kiểm tra một viewer có quyền tương ứng.

Chỉ công bố “giảm query traffic” khi có số đo thực.

---

## 6. Xử lý data frame đúng nghĩa khi nhiều panel tiêu thụ

### 6.1. Một result set có thể có nhiều frames/series

Grafana biểu diễn kết quả từ data sources dưới dạng **data frames**. Một query Prometheus range theo `status_class` có thể trả nhiều series, mỗi series có:
- Field thời gian.
- Field số.
- Labels như `status_class=2xx`.
- Thông tin field/unit/metadata tùy plugin.

Một Table có thể muốn các labels thành cột; một Stat lại cần một numeric field. Việc “dùng chung kết quả” đòi hỏi hiểu frame shape, không chỉ nhìn hình đồ thị.

### 6.2. Thao tác Inspect trước khi transform

Với panel nhận:
1. Chọn Inspect/Query inspector hoặc Data tab tương ứng.
2. Kiểm tra số data frames.
3. Kiểm tra field names và field types.
4. Kiểm tra series labels.
5. Kiểm tra timestamps và số points.
6. Xác định null/missing points.
7. Chỉ sau đó cấu hình transformation.

Tránh mô hình “cứ thêm Join rồi Reduce” mà không biết Join sẽ tạo những dòng nào.

### 6.3. Reduce: phép toán phải có mục tiêu

| Reduction | Ý nghĩa | Rủi ro diễn giải |
| --- | --- | --- |
| Last/Last non-null | Giá trị cuối/giá trị cuối có mặt | Có thể là sample cũ |
| Mean | Giá trị trung bình các điểm được trả | Khác thời gian-weighted average khi bước không đều |
| Max | Giá trị lớn nhất trong series | Không đại diện trạng thái hiện tại |
| Min | Giá trị nhỏ nhất | Không đại diện toàn kỳ |
| Sum/Total | Tổng các values trong frame | Không tự tương đương tổng requests nếu nguồn là rate |
| Count | Đếm số values/rows | Không phải business request count trừ khi data semantics tương ứng |

Ví dụ `Sum` của các giá trị requests/s ở 60 điểm một phút **không phải** tổng số requests trong một giờ nếu chưa áp dụng phép tích phân theo thời gian. Đây là lỗi phổ biến khi tái dùng source range query cho một Stat “Tổng requests”.

### 6.4. Join và alignment

Muốn tính `5xx / total` tại mỗi thời điểm bằng transformations, các series cần đồng bộ thời gian và dimensions.

Ví dụ minh họa:

~~~text
time     rate_2xx   rate_4xx   rate_5xx
10:00       95         4          1
10:01      110         8          2
10:02       80         5          0

total = rate_2xx + rate_4xx + rate_5xx
ratio = rate_5xx / total
~~~

Nếu series có timestamps lệch hoặc 5xx không có series, một outer join có thể tạo null; phép tính sẽ sai hoặc rỗng nếu không xử lý có chủ đích.

Kiểm tra:
- Join theo `Time` hoặc key đúng.
- Các timestamps có cùng step/evaluation không.
- Missing series là “không có lỗi” hay “không được instrument”?
- Có series nhân bản vì labels không được nhóm đúng không?
- Denominator có lớn hơn zero không?
- Phép tính tỷ lệ có giữ fractional value đúng không?

### 6.5. Đừng tính ratio từ các tỷ lệ đã làm tròn

Nếu mỗi status rate đã được làm tròn trên UI (ví dụ 1 chữ số thập phân), lấy dữ liệu hiển thị để tính ratio sẽ không chính xác. Grafana transformation cần dùng raw numeric fields nếu tính toán và formatting nên ở bước hiển thị sau cùng.

Đối với SLI chính thức, thường nên tính numerator/denominator tại Prometheus hoặc recording rule để giữ ngữ nghĩa và tránh phụ thuộc frame layouts phức tạp.

### 6.6. Phân biệt “tổng theo service” và “tổng theo status”

Nếu source query dùng:

~~~promql
sum by (service_name, status_class) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

thì có nhiều series cho từng service/status class. Nếu panel nhận muốn error ratio **toàn hệ thống**, phải định nghĩa:
- Có được gộp các services không?
- Trọng số mỗi service dựa trên số requests hay bình quân service ratios?
- Mỗi service có cùng label/coverage không?
- Instance nào mất telemetry?
- Có cần giữ phân biệt môi trường/tenant?

Lấy trung bình các `error ratio` của từng service **không giống** tỷ lệ trên tổng requests nếu traffic mỗi service khác nhau.

### 6.7. Transformations có chi phí trình duyệt

Một query nguồn trả 1000 series × 5000 points có thể làm browser phải xử lý 5 triệu points. Thêm 6 panel nhận dùng Filter/Join/Reduce riêng có thể tốn CPU/RAM rất lớn.

Trong trường hợp này:
- Giảm cardinality ở PromQL hoặc datasource.
- Giảm time resolution hợp lý.
- Dùng recording rule.
- Chỉ giữ những series hữu ích.
- Chuyển một số panel sang dashboard chi tiết.

Tối ưu request count không tự giải quyết mọi nút thắt frontend.

---

## 7. Ví dụ tổng hợp: requests, errors và breakdown

### 7.1. Yêu cầu nghiệp vụ

Dashboard `checkout-api` cần:
- Time series request rates theo status.
- Stat tổng requests/s ở điểm mới nhất.
- Stat 5xx requests/s.
- Table breakdown theo status class.
- Error ratio theo thời gian để đánh giá SLI.

### 7.2. Dữ liệu nguồn

Đầu ra kỳ vọng của query đã xác minh:
- Series `2xx`, `4xx`, `5xx` trong cùng environment/service.
- Timestamps aligned, sample density phù hợp.
- Unit requests/s.
- Các status classes có series hoặc có cơ chế khởi tạo nhất quán.
- Freshness được kiểm tra.

### 7.3. Sơ đồ tiêu thụ

~~~mermaid
flowchart TD
    PROM[(Prometheus)] --> Q[Panel 1: Rate by status]
    Q --> TS[Hiển thị Time series của Panel 1]
    Q --> ST[Panel 2: Total rate Stat]
    Q --> ERR[Panel 3: 5xx rate Stat]
    Q --> TB[Panel 4: Status Table]
    Q -. cân nhắc độ chính xác .-> RATIO[Panel 5: Error ratio]
    PROM -. PromQL riêng / recording rule .-> RATIO
~~~

### 7.4. Khi nào Panel 5 nên dùng query riêng?

Nếu panel error ratio là SLI quan trọng, một PromQL minh họa có thể là:

~~~promql
sum(
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production",
    status_class="5xx"
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production"
  }[5m])
)
~~~

Cần bảo vệ trường hợp denominator bằng 0, mất 5xx series và thiếu target. Query có thể trả empty/NaN/Inf tùy dữ liệu/biểu thức; **không ép thành zero/Healthy** khi không có bằng chứng traffic hoặc coverage.

Một query riêng có thể tốt hơn khi:
- Cần evaluation window cố định.
- Cần kết quả độc lập với source panel hoặc UI layout.
- Cần alerting/recording rule đồng nhất với panel.
- Cần tránh lỗi alignment/Join trong browser.
- Cần hiển thị ratio tại step khác.
- Source không chứa đủ dimensions.

### 7.5. Kết luận thiết kế

Mục tiêu không nhất thiết “5 panel chỉ có 1 query”. Mục tiêu tốt hơn là:
- Dùng chung **những query thực sự tương đương**.
- Giữ query riêng cho SLI khác semantics.
- Đẩy phép tính được tái dùng rộng vào recording rule khi thích hợp.
- Hiển thị dữ liệu đủ mới, đủ scope, không giả Healthy.
- Đo query load và thời gian render trước/sau.

---

## 8. Điều gì xảy ra khi source panel thay đổi?

### 8.1. Thay query expression

Nếu người sửa panel nguồn đổi:

~~~promql
sum by (status_class) (...)
~~~

thành:

~~~promql
sum(...)
~~~

thì panel nguồn vẫn có thể hiển thị một đường tổng. Nhưng các panel nhận cần `status_class` sẽ mất dimension: Table, 5xx filter và error ratio có thể hỏng.

Đây là **breaking change của hợp đồng dữ liệu** giữa các panels.

### 8.2. Thay panel ID hoặc xóa nguồn

Nếu panel nhận tham chiếu panel nguồn theo ID/selection và panel nguồn bị xóa, duplicate với ID mới hoặc refactor từ JSON:
- Các panel nhận có thể không tìm thấy nguồn.
- Data source config của panel nhận có thể vẫn chứa tham chiếu cũ.
- Sau restore/import/provision, phụ thuộc có thể bị đứt.

Giữ IDs ổn định khi có consumers, và kiểm thử lại mọi panel phụ thuộc sau thay đổi nguồn.

### 8.3. Thay variable

Nếu source query dùng `$service` nhưng một panel nhận hiển thị title hardcode `checkout-api`, khi người dùng chọn `payment-api` giá trị đổi mà nhãn không đổi. Đây là lỗi **ngữ cảnh hiển thị**.

Khi chia sẻ kết quả, kiểm tra:
- Variables nguồn tự làm mới đúng.
- Panel titles/legends dùng ngữ cảnh động phù hợp.
- Không có consumer hard-code môi trường/service sai.
- Data links giữ variable/time range.

### 8.4. Refresh và lifecycle

Một panel nguồn đang Loading hoặc Query error có thể khiến nhiều panel nhận tạm thời hiển thị No data/Loading/Error khác nhau. Nên kiểm thử:
- Thay time range.
- Bấm Refresh.
- Chọn variable khác.
- Mở dashboard từ link có absolute range.
- Mở khi datasource timeout.
- Mở trong session viewer khác editor.

Tái sử dụng tạo **điểm phụ thuộc chung**: giảm trùng lặp nhưng tăng phạm vi ảnh hưởng khi nguồn lỗi.

### 8.5. Data frame compatibility phải có test

Nếu source đổi từ series theo `status_class` sang table theo `status_code`, các transformations của consumer có thể:
- Không còn tìm thấy field.
- Trả No data.
- Tạo null/sum sai.
- Hiển thị value mapping sai.
- Gây mất legend.

Tài liệu dashboard-as-code nên có sơ đồ dependencies và test cho field names/types/labels tối thiểu.

---

## 9. Chọn chia sẻ trong dashboard hay recording rule?

### 9.1. Tình huống chỉ một dashboard

Nếu bốn panel trong một dashboard đều dùng cùng query cho request rates nhưng khác visualization, Dashboard data source là ứng viên hợp lý:
- Dữ liệu nguồn chỉ lấy một lần theo mục đích.
- Mỗi panel xử lý trình bày độc lập.
- Không cần thay backend metrics configuration.
- Nhưng phụ thuộc source panel và browser transformations.

### 9.2. Tình huống nhiều dashboard và alerts

Nếu cùng phép tính histogram p95 tốn CPU xuất hiện trên 30 dashboards và 12 alert rules, chỉ dùng Dashboard data source **không** giải quyết trùng lặp **giữa** dashboards.

Khi đó nên cân nhắc:
- Prometheus recording rules.
- Pre-aggregation/recording rules tại backend metrics tương thích.
- Backend query caching phù hợp.
- Tối ưu label cardinality và recording metric naming.

### 9.3. Khi nào recording rule có lợi?

Recording rule phù hợp khi:
- Biểu thức ổn định, dùng lặp nhiều nơi.
- Tính toán nặng từ nhiều series.
- Cần kết quả chung cho dashboard và alerts.
- Có quyền thay cấu hình Prometheus/Mimir/compatible backend.
- Chấp nhận lưu thêm series và evaluation cadence.

Không phù hợp khi:
- Query phụ thuộc vào arbitrary dashboard variable trên mỗi người dùng.
- Kết quả có cardinality quá lớn.
- Cần tính một truy vấn ad hoc chỉ dùng một lần.
- Quy trình ownership của backend rules chưa rõ.

### 9.4. Ví dụ Prometheus recording rule

~~~yaml
groups:
  - name: checkout-dashboard-rates
    interval: 30s
    rules:
      - record: checkout:http_requests:rate5m_by_status_class
        expr: |
          sum by (environment, status_class) (
            rate(http_requests_total{
              service_name="checkout-api"
            }[5m])
          )
~~~

Đây là ví dụ mô hình rules file được backend Prometheus tương thích nạp qua cấu hình phù hợp; không phải YAML dashboard provisioning. Phải kiểm tra metric và label thực tế, naming convention, permissions, rule evaluation interval, high availability và độ trễ của deployment.

Sau khi rule hoạt động, Grafana query:

~~~promql
checkout:http_requests:rate5m_by_status_class{environment="production"}
~~~

Truy vấn này đọc series đã được tính trước; không chạy lại toàn bộ `rate()+sum` gốc ở mỗi panel. Các panels vẫn có thể query metric này độc lập; recording rule **giảm chi phí phép tính**, không bảo đảm một network request duy nhất.

### 9.5. Chi phí recording rule

Recording rule làm tăng:
- Số series được lưu.
- Chu kỳ evaluation và tài nguyên tính định kỳ.
- Nhu cầu kiểm soát cardinality.
- Độ trễ: rule có thể chạy mỗi 30s trong khi dashboard refresh 5s.
- Vòng đời rule và nguy cơ lệch semantic nếu công thức thay đổi.

Không ghi `status_code`, `user_id`, `request_id` hoặc labels high-cardinality vào recording metric chỉ để mọi panel “lọc tự do”; có thể làm storage và query load tăng mạnh.

### 9.6. SLI consistency và recording rules

Nếu error ratio được dùng cho both dashboard và alert:
- Xác định numerator/denominator và windows.
- Chọn label aggregation đúng.
- Cập nhật alert/dashboard cùng quy trình review.
- Test no traffic, no data, missing series.
- Ghi rõ định nghĩa SLI và recording metric name/version.
- Đừng dùng average of percent per service thay vì traffic-weighted ratio nếu nghiệp vụ yêu cầu tổng request ratio.

### 9.7. Đừng thay recording rule bằng “query variable”

Dashboard variable đôi khi có thể lưu một query/biểu thức dưới dạng chuỗi hoặc tạo danh sách values. Nó không tương đương recording rule phía datasource; mỗi panel vẫn có thể gửi query đắt khi interpolate. Ưu tiên lựa chọn đúng tầng.


---

## 10. Query caching: giảm công việc nhưng phải hiểu TTL và cache key

### 10.1. Query caching không phải Dashboard data source

Hai cơ chế giải quyết vấn đề ở hai tầng khác nhau:

- **Dashboard data source**: một panel nhận dùng lại kết quả từ panel nguồn **trong dashboard**, tránh gửi cùng query vào datasource thật khi phù hợp.
- **Query caching**: khi một request thỏa điều kiện cache, hệ thống có thể trả lại response đã lưu thay vì tính lại ở backend; điều này không nhất thiết ngăn panel gửi request.

Tính năng caching cụ thể phụ thuộc Grafana edition/plan, datasource plugin, cách triển khai và cấu hình. Không mặc định mọi bản Grafana OSS có đủ UI query caching.

### 10.2. Cache key là cốt lõi

Hai query có vẻ giống nhau bằng mắt chưa chắc cùng cache key. Những yếu tố có thể ảnh hưởng tùy implementation:
- Datasource UID, credentials, organization/tenant context.
- Query text và request model.
- Time range absolutized hay tương đối.
- Step/interval/max data points.
- Variable interpolation.
- Format và query type.
- Quyền và scoping để tránh dữ liệu từ người/tenant này bị trả cho người khác.

Không nên chỉ nhìn câu PromQL giống nhau mà đoán chắc một cache hit. Kiểm tra behavior trên plugin/edition đang vận hành.

### 10.3. TTL và tính mới

Giả sử cache TTL 60 giây:
- Một dashboard refresh 10 giây có thể thấy response cũ trong vòng TTL nếu cache được áp dụng.
- Dashboard triage thời gian thực có thể cần freshness tốt hơn.
- Dashboard capacity planning theo ngày thường chịu được độ trễ hơn.

**Tối ưu cache phải tương thích với SLO về freshness.** Không đặt TTL dài cho panel vận hành realtime mà không đo độ trễ chấp nhận được.

### 10.4. Cách thử cache

1. Chọn query ổn định và cùng parameters.
2. Mở Query inspector hoặc backend query metrics.
3. Chạy lần đầu, đo latency/backend work.
4. Chạy lại với requests thật sự tương đương.
5. Quan sát dấu hiệu hit/miss nếu hệ thống có.
6. Thay time range/step/service để xem cache behavior.
7. Chờ TTL và kiểm tra invalidation/expiry.
8. Xác nhận quyền/tenant không bị rò khi caching.
9. Ghi rõ version/plan/plugin và kết luận có bằng chứng.

### 10.5. Không dùng caching để che query quá nặng

Nếu query đắt quá mức khi cache miss:
- Dashboard đầu tiên sau TTL có thể vẫn chậm.
- Một service mới hoặc variable khác vẫn chịu full cost.
- Thay time range liên tục có thể ít hit.
- Backend lúc peak có thể vẫn timeout.

Giải pháp bền vững hơn có thể là giảm cardinality, tăng query selectivity, tối ưu range/step hoặc tạo recording rule.

---

## 11. Loki: tái sử dụng metric log query hay raw logs?

### 11.1. Hai loại use case khác nhau

**Logs panel** thường cần log entries có timestamp, stream labels và message. **Metrics from logs panel** dùng LogQL metric query như `count_over_time` hoặc `rate` để sinh số theo thời gian.

Ví dụ:

~~~logql
sum by (level) (
  count_over_time({
    service_name="checkout-api",
    environment="production"
  }[5m])
)
~~~

Một panel có thể vẽ số entries theo level; panel khác muốn tổng entries trong cùng cửa sổ. Nếu cả hai cần **chính xác cùng kết quả số**, có thể cân nhắc dùng chung frame như với Prometheus, rồi transform.

### 11.2. Raw log lines khác metric results

Một panel Logs cần:
- Log body.
- Timestamp từng entry.
- Stream labels.
- Context và trace ID.

Một LogQL metric query trả số lượng entries theo thời gian **không thể tạo lại log body** cho panel Logs. Ngược lại, một Logs panel giới hạn số dòng ở UI không đảm bảo đủ tập logs để tính chính xác tổng số lỗi trong một giờ.

Vì vậy, không ép một nguồn chung giữa:
- Panel số lượng lỗi theo phút.
- Panel hiển thị raw 100 log lines mới nhất.

Chúng là hai truy vấn có ngữ nghĩa khác nhau.

### 11.3. Cẩn thận với quét log đắt

Một LogQL query quá rộng có thể:
- Quét nhiều chunks/bytes.
- Dùng các filter parse JSON/regex đắt.
- Trả rất nhiều streams.
- Kéo dài thời gian trước khi panel hiển thị.

Tái dùng kết quả có thể giảm các lần chạy giống nhau, nhưng nếu một source query cố lấy cả triệu lines để đáp ứng ba panels, chi phí còn có thể tăng.

**Nguyên tắc:** source giữ phạm vi vừa đủ, metrics from logs dùng aggregation đúng backend khi cần, và raw logs chỉ tải khi drill-down.

### 11.4. Caching/recording rules của Loki

Một số deployment Loki hỗ trợ query frontend caching và ruler/recording rules cho metric queries theo cấu hình backend. Khả năng cụ thể phụ thuộc phiên bản và hạ tầng; không suy rằng một LogQL metric query trong dashboard tự được materialize.

Nếu sử dụng:
- Review log selector/tenant.
- Review retention và ingestion delay.
- Đo cache hit/query latency.
- Kiểm tra cardinality theo labels.
- Bảo đảm vẫn có cách drill-down xem log lines gốc.

### 11.5. Tránh lộ log data khi mở rộng source

Nếu một panel nguồn lấy raw logs nhiều service/tenant rồi các panel nhận mới filter trong browser, dữ liệu nhạy cảm có thể đã vượt qua backend tới client. UI transformation **không phải cơ chế data isolation**.

Chỉ truy vấn và chia sẻ dữ liệu mà viewer được phép nhận, dùng tenant/backend access control và data minimization.

---

## 12. Tempo: không nên tái dùng tùy tiện mọi trace query

### 12.1. Search khác Trace ID lookup

Một panel có thể cần:
- Thống kê duration từ metrics.
- Exemplars chứa Trace ID.
- Search một tập trace theo service/attributes.
- Lookup một trace cụ thể và hiển thị spans.

Các nhu cầu này không nhất thiết cùng data shape. Kết quả search metadata không tự đủ dữ liệu để dựng toàn bộ span tree; metric histogram không chứa raw trace.

### 12.2. Tái sử dụng khi tập kết quả thật sự phù hợp

Nếu nhiều panels cần **cùng tập kết quả Tempo search** và Grafana/plugin version cho phép frame reuse từ panel nguồn, có thể thử Dashboard data source. Tuy nhiên:
- Query format có thể khác Time series/Stat.
- Search results có giới hạn số traces.
- Sampling/retention ảnh hưởng tập dữ liệu.
- Một trace có thể xuất hiện sau ingestion delay.
- Viewer/tenant phải có quyền.
- Tối ưu cần đo chi phí Tempo và browser.

**Không mặc định mọi loại Tempo query trả frame tương thích với mọi visualization.** Inspect/validation là bắt buộc.

### 12.3. Khi nào tốt hơn là dùng metrics?

Để hiển thị:
- Requests/s.
- Error ratio.
- p95 latency.
- Traffic trend.

thường nên dùng application/RED metrics từ Prometheus hoặc backend metrics tương thích thay vì search toàn bộ traces rồi tính ở client. Tracing hỗ trợ điều tra request cụ thể, không thay thế hệ thống metrics có cardinality và coverage phù hợp.

### 12.4. Sampling làm “count from traces” sai

Nếu chỉ giữ 5% traces, đếm trace search results không phải request count thực tế. Tái sử dụng kết quả search nhiều lần **không sửa** sai lệch đó.

Khi dashboard cần tính SLI, nguồn dữ liệu và sampling assumptions phải được ghi rõ.

### 12.5. Cross-signal links là navigation, không phải reuse query result

Một data link từ Time series sang Loki, rồi sang Tempo giúp giữ **ngữ cảnh** chứ không có nghĩa cùng một result set được chia sẻ giữa Prometheus/Loki/Tempo.

Đừng đánh đồng:
- Dùng cùng Trace ID để điều tra.
- Dùng cùng dashboard variable.
- Dùng cùng cache.
- Dùng lại chính kết quả query.

Đây là bốn ý nghĩa khác nhau.

---

## 13. SQL và các nguồn dữ liệu tương thích: giới hạn giữa backend và panel

### 13.1. Một query SQL có thể phục vụ nhiều cách hiển thị

Ví dụ một query aggregate theo giờ:

~~~sql
SELECT
  date_trunc('hour', event_time) AS time,
  service_name,
  COUNT(*) AS events
FROM application_events
WHERE event_time >= :from_time
  AND event_time < :to_time
GROUP BY 1, 2
ORDER BY 1, 2;
~~~

Cú pháp `:from_time`/`:to_time` chỉ minh họa tham số hóa; Grafana datasource SQL cụ thể có macro/parameter syntax riêng. Không copy nguyên query sang production nếu plugin không hỗ trợ cú pháp này.

Nếu một panel vẽ events theo thời gian và panel khác dùng Reduce để lấy totals từ cùng frame, Dashboard data source có thể hữu ích, **nếu** query result giữ đủ dữ liệu và panel transformations đúng nghĩa.

### 13.2. CTE không chia sẻ kết quả giữa nhiều panel requests

Một Common Table Expression trong **một SQL statement** giúp tổ chức phép tính trong statement đó. Nó không tự tạo một cache dùng chung giữa 5 queries độc lập của các panel.

Cũng không thể giả định DB engine luôn materialize CTE hoặc chỉ chạy nó một lần; optimizer có thể inline/materalize tùy engine/version/query.

### 13.3. Materialized views và rollups

Nếu nhiều dashboards query cùng một phép tổng hợp đắt từ bảng lớn, có thể cân nhắc:
- Materialized view.
- Summary table.
- Incremental aggregation.
- Backend cache hoặc read replica phù hợp.

Những lựa chọn này giúp giảm chi phí backend nhưng cần:
- Chính sách refresh/freshness.
- Indexes và query plan.
- Quyền dữ liệu/row filtering.
- Tránh double counting.
- Xử lý dữ liệu đến muộn.
- Owner của job tổng hợp.

### 13.4. Đồng nhất thời gian và đơn vị

Trong dữ liệu SQL:
- Timezone conversion có thể làm bucket lệch.
- Date truncation theo giờ/ngày có thể làm khác boundary.
- Null và missing rows có thể bị hiểu là zero.
- Các panels có thể dùng hàm Reduce khác nhau.

Một result set dùng chung chỉ hữu ích khi tất cả consumers hiểu cùng time semantics.

---

## 14. Cách nhận biết query chung có thật sự giảm tải

### 14.1. Tách ba chỉ số chính

1. **Số requests đi tới datasource:** những lần Grafana hỏi backend có giảm không?
2. **Chi phí xử lý backend:** tổng query duration/CPU/bytes scanned có giảm không?
3. **Trải nghiệm người dùng:** thời gian dashboard trở nên đọc được, khả năng tương tác, browser CPU/RAM có cải thiện không?

Giảm request count nhưng tăng payload 10 lần có thể không cải thiện trải nghiệm.

### 14.2. Đo Query inspector

Trong panel editor/Inspect, Query inspector có thể cho xem:
- Query request parameters.
- Datasource response.
- Query timing nếu plugin báo.
- Data frame/series/rows.
- Lỗi query hoặc cảnh báo.

Tên tab/các trường phụ thuộc Grafana version và plugin; không mặc định mọi datasource hiển thị cùng metrics.

### 14.3. Đo Network và backend

Nếu được phép dùng browser devtools:
- Quan sát POST/GET requests tới Grafana datasource query endpoints.
- So số lượng và kích thước response.
- Cẩn thận: Grafana có thể batch nhiều panel requests hoặc proxy làm tên endpoint giống nhau; **một HTTP request không luôn bằng một backend query**.

Tốt hơn nên kết hợp datasource metrics:
- Prometheus query count/duration/engine metrics.
- Loki query frontend metrics, bytes scanned nếu có.
- Tempo search/query metrics theo backend.
- Grafana server metrics/logs thích hợp.

Metric names thay đổi theo phiên bản/triển khai; sử dụng metrics có sẵn thay vì tự đoán.

### 14.4. Đo thời gian cần thiết

Các thời điểm nên tách:
- DOM/dashboard shell xuất hiện.
- Query đầu tiên hoàn thành.
- Panel nguồn vẽ dữ liệu.
- Các panel nhận vẽ xong.
- Dashboard có thể tương tác bình thường.
- Thời gian sau khi đổi service/environment variable.

Một cải tiến backend có thể làm query nhanh hơn nhưng row layout và JS transforms vẫn chậm.

### 14.5. Đo cùng điều kiện

Một benchmark hợp lệ cần:
- Cùng dashboard version và người xem.
- Cùng service/environment/tenant.
- Cùng absolute time range để so dữ liệu ổn định.
- Cùng refresh interval/step/max data points.
- Cùng Grafana/backend version hoặc ghi khác biệt.
- Tách **cold cache** và **warm cache**.
- Chạy lặp đủ lần để tránh kết luận từ một request.
- Ghi chi phí query và kết quả SLI có khớp không.

### 14.6. Bảng benchmark mẫu

| Chỉ số | Trước | Sau | Diễn giải cần xác minh |
| --- | ---: | ---: | --- |
| Panel cần cùng tập dữ liệu | 4 | 4 | UX vẫn giữ đủ panels |
| Query gốc cùng biểu thức | 4 | 1 | Chỉ là mục tiêu thiết kế; đo thực tế |
| Số lần tính backend/refresh | Theo kết quả đo | Theo kết quả đo | Cache/batching làm khác dự tính |
| Response bytes | Theo kết quả đo | Theo kết quả đo | Source có thể lớn hơn |
| Thời gian query p95 | Theo kết quả đo | Theo kết quả đo | Backend có thật sự nhanh hơn? |
| Dashboard usable time | Theo kết quả đo | Theo kết quả đo | Đo browser end-to-end |
| Browser memory | Theo kết quả đo | Theo kết quả đo | Các transformations có nặng không? |
| SLI consistency | PASS/FAIL | PASS/FAIL | Không chấp nhận sai để lấy nhanh |

Không lấy các số giả định trong bảng làm kết quả test thực tế.

### 14.7. Công thức giảm query load là ước lượng

Nếu N panels đều gọi cùng query trong mỗi chu kỳ `R` giây, tổng số lần yêu cầu mỗi phút **lý thuyết** là:

\[
Q_{\text{trước}} \approx N \times \frac{60}{R}
\]

Nếu tất cả dùng một nguồn và source chỉ chạy một query mỗi chu kỳ:

\[
Q_{\text{sau}} \approx 1 \times \frac{60}{R}
\]

Ví dụ bốn panels, refresh 30 giây → khoảng 8 yêu cầu/phút trước và 2 sau, **chỉ trong mô hình đơn giản**. Thực tế còn có batching, cache, refresh do variable change, lỗi retry, disabled/hidden panels, data source plugin behavior và yêu cầu range query khác nhau. Đo thực tế mới là kết quả.

---

## 15. Time range, refresh, variables: điều kiện phá vỡ tái sử dụng

### 15.1. Time range overrides

Một panel cần 1 giờ để vẽ xu hướng, panel khác cần 24 giờ để tính trung bình ngày. Dù cùng PromQL text, **kết quả không tương đương** vì time range khác.

Chọn:
- Query riêng.
- Recording rule phù hợp.
- Hoặc source rộng hơn **chỉ nếu** chi phí, độ phân giải và phép tính được kiểm chứng.

Không ép panel 24 giờ lấy từ source chỉ có 1 giờ.

### 15.2. Min interval và step

Nếu hai panels cần:
- Time series chi tiết mỗi 15 giây.
- Tổng quan mỗi 5 phút.

Một range query duy nhất với step 15 giây có thể trả nhiều dữ liệu hơn panel tổng quan cần. Một source step 5 phút có thể bỏ qua spikes quan trọng của panel chi tiết.

Chọn resolution đáp ứng consumer quan trọng nhất và cân bằng payload; đôi khi **hai sources theo resolution** là tốt hơn một source duy nhất.

### 15.3. Refresh cadence khác nhau

Panel gần realtime có thể cần refresh 10 giây; panel báo cáo tổng hợp có thể chỉ cần mỗi vài phút. Nếu share source có refresh dày nhất, backend và browser vẫn bị tải nhiều. Nếu nguồn quá chậm, panel realtime bị stale.

Cần xác định freshness requirement theo chức năng, không ép tất cả cùng nhịp chỉ để thống nhất query.

### 15.4. Variables và query interpolation

Khi `$service` thay đổi:
- Source phải chạy lại phù hợp.
- Consumers phải dùng result mới, không hiển thị tạm giá trị cũ với title mới.
- Query variables có thể gây requests riêng.
- Multi-value/All có thể làm cardinality tăng đột biến.
- Label selectors cần đúng môi trường và quyền.

Nên test ít nhất:
- Single service.
- Multi-service.
- All.
- Service không có data.
- Environment khác/tenant khác trong phạm vi được phép.

### 15.5. Ad hoc filters

Một panel có thêm ad hoc filter hoặc scoped query đặc biệt có thể không có cùng kết quả với source. Nếu một consumer yêu cầu dữ liệu chỉ thuộc instance lỗi, còn source aggregate toàn service đã mất instance label, consumer không thể lọc ngược về instance.

### 15.6. Cơ chế cache phải tôn trọng time/tenant

Cùng URL/PromQL không đủ để một cache entry hợp lệ nếu người dùng có khác permissions hoặc data source tenant context. Chỉ dùng cache được backend/plugin thiết kế cho boundary này; **không tự chia sẻ response của người dùng A sang người dùng B** bằng local storage/hack mà không có cơ chế bảo mật.

---

## 16. Cardinality, response size và giới hạn trình duyệt

### 16.1. “Một query” không luôn rẻ

Query:

~~~promql
rate(http_requests_total[5m])
~~~

không giới hạn service/environment và có thể trả rất nhiều series. So với các query cụ thể:

~~~promql
sum by (status_class) (
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production"
  }[5m])
)
~~~

nguồn thứ nhất có thể nặng hơn nhiều dù chỉ gọi một lần.

### 16.2. Đánh đổi aggregate và filter

Aggregate quá sớm:
- Giảm dữ liệu.
- Nhưng mất dimensions để consumers lọc.

Aggregate quá muộn:
- Giữ nhiều dimensions.
- Nhưng chuyển chi phí lớn xuống browser.
- Có thể khiến raw labels lộ quá rộng.
- Dễ sai khi joins, duplicates và missing series.

Chọn **điểm aggregate** nơi dữ liệu đủ cho consumers và không quá dư thừa.

### 16.3. Chọn loại dữ liệu cho UI

Nếu dashboard chỉ cần:
- Tổng rate.
- Error ratio.
- p95 latency.

thì không nhất thiết gửi từng request ID/trace span hoặc từng raw log line về browser rồi tự aggregate. Backend data model nên cung cấp những tín hiệu đó dưới dạng metric/recording rule phù hợp.

### 16.4. Giới hạn biểu đồ

Grafana có các tùy chọn `Max data points`, `Min interval`, query range/resolution và visualization-specific options. Chúng có thể giúp giảm payload hoặc render work, nhưng:
- Giảm max points quá thấp có thể che spikes.
- Downsampling có thể thay diễn giải min/max.
- Chuyển từ raw series sang aggregated series thay đổi semantics.
- Table nhiều dòng và labels dài vẫn có thể chậm.

Đo cả độ chính xác nhận biết incident lẫn tốc độ.

### 16.5. Đừng trộn dữ liệu sai đơn vị để dùng chung source

Metrics:
- CPU percentage.
- Requests/s.
- Error ratio.
- Latency milliseconds.

không nên được ép vào một query/frame “tất cả KPI” chỉ vì nhiều panel. Cần giữ semantics/units/scope rõ; một source cho những nhóm tương đồng mới giúp dễ bảo trì.

---

## 17. Security, permissions và quyền xem nguồn chung

### 17.1. Panel nhận không tạo vùng bảo mật mới

Một consumer dùng Dashboard data source nhận dữ liệu từ source panel. Nếu source query chứa cả nhiều tenants hoặc log fields nhạy cảm rồi consumer chỉ lọc bằng transformation:
- Dữ liệu có thể đã tới browser.
- Query datasource đã vượt phạm vi cần thiết.
- UI filter/hidden column không thay data-level permission.

Giới hạn data scope ở source và backend/tenant phù hợp, không chỉ ở panel nhận.

### 17.2. Test bằng Viewer

Một dashboard do Editor phát triển có thể nhìn đúng nhưng Viewer thiếu quyền datasource/tenant hoặc link sang Explore. Cần xác minh:
- Dashboard folder permissions.
- Datasource permissions/RBAC theo Grafana edition.
- Source panel query có chạy với identity đúng không.
- Consumers hiển thị đúng khi source có Error/Access denied.
- Không tạo public snapshot để né quyền.

### 17.3. Sửa nguồn thay đổi mọi consumers

Nếu owner sửa source query làm mở rộng dữ liệu:
- Một bảng và một Stat dùng chung có thể vô tình truy vấn tenant khác.
- Consumers không nhất thiết có thông báo rằng scope thay đổi.
- Cần review query source như một shared dependency.

Dashboard-as-code PR nên chỉ rõ “Panel nguồn A được các panels B/C/D dùng”; reviewer phải xem diff nguồn và downstream transformations.

### 17.4. Không lưu credentials trong dashboard JSON

Dashboard-as-code có thể lưu datasource UID, PromQL/LogQL và panel references, nhưng không nên chứa:
- API token.
- Grafana session cookie.
- Datasource password.
- Loki auth header.
- Cloud access key.

Các thông tin này phải ở cơ chế bí mật/authorization riêng và được quản lý theo policy.

### 17.5. Recording rule cần owner của backend

Thêm recording rule có thể tạo series mới và tăng compute/storage chi phí cho toàn cluster. Không coi việc thêm rule là thay đổi layout dashboard; cần phê duyệt của owner metrics backend và kiểm thử cardinality, evaluation latency, retention.

---

## 18. Dashboard-as-Code: biến quan hệ phụ thuộc thành cấu hình có thể quản lý

### 18.1. Vì sao cần review panel IDs?

Một consumer tham chiếu một panel nguồn trong cùng dashboard. Khi dashboard được export sang JSON/provisioned:
- Panel ID có thể được dùng trong tham chiếu nguồn.
- Refactor/duplicate có thể làm ID đổi.
- Xóa nguồn có thể làm consumers lỗi.
- Chuyển panel giữa dashboards có thể phá mô hình same-dashboard.

Do đó, migration và code generation cần giữ identity hợp lý, không tự re-number tất cả panels mỗi lần tạo JSON.

### 18.2. Ví dụ dependency manifest mô tả

~~~yaml
dashboard: checkout-overview
shared_queries:
  - source_panel: http-requests-by-status
    source_datasource: prometheus-main
    consumers:
      - total-requests-stat
      - errors-5xx-stat
      - requests-status-table
    contract:
      metric_unit: requests_per_second
      dimensions: [status_class]
      time_range: dashboard
      resolution: shared
~~~

Đây là **manifest tài liệu hóa**, **không phải schema provisioning chính thức** của Grafana. Panel IDs thực tế và dependencies phải được đọc từ dashboard JSON/panel editor theo phiên bản.

### 18.3. Hạng mục cần có trong PR

Một PR thay source query nên nói:
- Panel nguồn có ID và title nào.
- Có bao nhiêu consumers.
- Input datasource và tenant scope.
- Labels/fields trước-sau.
- Time/step/refresh assumptions.
- Performance benchmark trước-sau.
- SLI/No data behavior test.
- Light/dark và viewer smoke tests.
- Cách rollback nếu consumers hiển thị sai.

### 18.4. Không dùng dashboard UID như cơ chế chia sẻ kết quả liên dashboard

Dù dashboard A và B có cùng Library panel hoặc datasource UID, Dashboard data source không vì thế tự cung cấp kết quả dùng chung giữa A và B. Để chia sẻ computation qua dashboards, dùng recording rules/backend aggregations/caching theo yêu cầu.

### 18.5. Cập nhật và rollback

Nếu phát hiện shared source gây lỗi:
1. Ghi dashboard UID, source panel ID và commit.
2. Xem Query inspector ở source và consumers.
3. Phân biệt lỗi backend, transformation hay link.
4. Revert source/consumer config theo cơ chế đang sở hữu.
5. Deploy artifact đã biết tốt.
6. Readback Grafana actual state.
7. Kiểm tra lại cả consumer panels và viewer permissions.
8. Không kết luận rollback thành công chỉ vì Git revert đã merge.


---

## 19. Failure modes: những trường hợp tái sử dụng gây sai hoặc chậm hơn

### 19.1. Nguồn có kết quả rỗng

Nếu panel nguồn trả No data, các panels nhận không thể “suy ra” giá trị zero hợp lệ. Kiểm tra:
- Query thành công và chỉ không có series, hay query bị lỗi?
- Selector có đúng service/environment/tenant?
- Có traffic trong time range không?
- Telemetry có mới và đầy đủ không?
- Consumer có value mapping `No value = 0` không?

Không để một dashboard đẹp với nhiều Stat màu xanh che một nguồn Prometheus bị mất scrape.

### 19.2. Source panel bị query error

Khi Prometheus timeout hoặc Loki trả lỗi, một source có thể khiến nhiều consumers cùng thất bại. Đó là **single point of dependency** ở cấp dashboard, không nhất thiết là sự cố backend rộng hơn.

Runbook:
1. Kiểm tra lỗi ở source Query inspector.
2. So với Explore/query trực tiếp nếu được phép.
3. Phân biệt datasource outage, query cost và lỗi interpolation.
4. Kiểm tra các panel nhận có tự tạo thông báo sai không.
5. Nếu nguồn quá đắt, giảm cardinality hoặc tách query theo nhiệm vụ.
6. Nếu thiếu quyền, xử lý authorization thay vì mở rộng source ra public.

### 19.3. Source dữ liệu mới nhưng consumer “kẹt” giá trị cũ

Có thể do:
- Panel/query refresh lifecycle.
- Dashboard variable đổi nhưng consumer title/transform không cập nhật đúng.
- Cache TTL không phù hợp.
- Source panel không được truy vấn khi bị collapse/ẩn trong phiên bản triển khai.
- Transformation sử dụng Last non-null và kéo sample cũ.

Kiểm tra timestamp sample, thời gian refresh và frame actual thay vì chỉ nhìn màu Stat.

### 19.4. Dữ liệu bị nhân bản sau Join

Nếu hai frames không có unique join keys, một Join có thể tạo nhiều dòng cho cùng timestamp/service. Một Stat sum sau đó sẽ đếm trùng.

Cách xử lý:
- Xác định khóa duy nhất.
- Giữ dimensions đủ trước Join.
- Kiểm tra số hàng trước/sau.
- Đối chiếu một thời điểm cụ thể với query gốc.
- Không dùng full outer join như cách “tự động giải quyết mọi null”.

### 19.5. Nguồn bị aggregate quá sớm

Nếu source chỉ còn `sum(rate(...))` mà consumers cần tách status/instance, dữ liệu đã mất. Không thể phục hồi bằng transformation, màu hoặc variable.

Cách xử lý: tái thiết kế query source giữ dimensions cần thiết, hoặc chấp nhận query thứ hai để giữ chi phí hợp lý.

### 19.6. Nguồn trả quá nhiều dữ liệu

Nếu một source trả mọi instance/status/path:
- Browser nhận nhiều series mà không panel nào cần hết.
- Mỗi consumer có transformation tốn CPU.
- Thời gian dashboard usable có thể tăng.
- Viewer có thể nhận dữ liệu ngoài nhiệm vụ.

Cách xử lý: nhóm queries theo cùng scope/resolution, pre-aggregate tại backend, dùng recording rules và giảm nguồn raw.

### 19.7. Query caching làm stale incident view

Nếu TTL không phù hợp:
- Người trực ca bấm Refresh nhưng nhìn sample cũ.
- “Last updated” hiển thị thời điểm trình duyệt cập nhật chứ không phải sample timestamp.
- Người xem kết luận service đã hồi phục muộn hoặc quá sớm.

Cách xử lý: xác định freshness SLO của panel, kiểm tra cache behavior, hiển thị sample age, cân nhắc bỏ cache ở cảnh báo realtime.

### 19.8. Tái sử dụng khác time range

Panel A dùng 15 phút, panel B muốn 24 giờ. Nếu B lấy frame A rồi tính trung bình ngày:
- Không đủ dữ liệu.
- Có thể tạo số hợp lệ về mặt phép toán nhưng sai thời gian.
- Người dùng khó nhận biết khi title không nêu window.

Cách xử lý: query riêng/recording rule có window thích hợp. Không coi “cùng metric name” là “cùng result”.

### 19.9. Đổi UID/datasource hoặc panel ID sau provisioning

Nếu source panel ID bị đổi trong dashboard JSON, consumers có thể mất tham chiếu. Nếu datasource UID bị đổi, source có thể trỏ nhầm tenant hoặc datasource khác.

Cách xử lý: test UID, panel IDs, query frames, tenant/permissions và data links sau deploy; có rollback artifact đã được chứng minh.

### 19.10. Caching và phân quyền dữ liệu

Không cache hoặc chia sẻ dữ liệu qua users/tenants bằng cơ chế tự chế không hiểu authorization. Cache phải tôn trọng ranh giới dataset và quyền; panel transformations chỉ thay UI, không thể làm nhiệm vụ bảo mật.

---

## 20. Case study 1 — Bốn panels chạy cùng PromQL

### Bối cảnh

Dashboard `checkout-api` có:
- Time series requests by status.
- Stat tổng requests/s.
- Stat 5xx requests/s.
- Table breakdown.

Cả bốn chứa cùng query `sum by (status_class) (rate(...))`, mỗi panel có Reduce/Filter riêng.

### Quan sát

Sau khi cố định time range, Query inspector và backend metrics cho thấy số query executions tăng theo số panel và refresh interval. UI cũng bị chậm khi đổi service variable.

### Giải pháp

1. Giữ một Time series source có query gốc.
2. Chuyển ba panels còn lại sang Dashboard data source.
3. Chọn **Use results from panel** trỏ về source.
4. Giữ transformations của từng consumer.
5. Kiểm tra tổng và 5xx đúng ở 3 mốc thời gian.
6. Đo query count/latency, payload và browser CPU.
7. Test No data và change variable.

### Bài học

Nơi phù hợp nhất để chia sẻ query result là **các panels trong cùng dashboard cần cùng frame và thời gian**. Chỉ gọi là tối ưu khi số liệu và benchmark xác nhận.

---

## 21. Case study 2 — Query ít hơn nhưng trình duyệt chậm hơn

### Bối cảnh

Một SRE gộp mọi requests từ 200 services × 100 instances × 5 status codes vào source query, sau đó cho 10 panels dùng Dashboard data source và filter ở client.

### Kết quả

Backend có ít query requests hơn nhưng response rất lớn, browser phải chạy nhiều transformations và dashboard mất nhiều thời gian để phản hồi.

### Phân tích

- Nguồn quá rộng.
- Cardinality cao.
- Aggregation bị đẩy xuống browser.
- Dữ liệu ngoài nhu cầu được chuyển qua network.

### Giải pháp

1. Hạn chế service/environment phù hợp ngay ở datasource.
2. Aggregate theo dimensions mà consumers thực sự cần.
3. Tách nguồn theo nhóm panel.
4. Dùng recording rule cho phép tính lặp nặng.
5. Giảm max data points hợp lý.
6. Đo browser CPU/memory và time-to-usable.

### Bài học

Ít requests hơn không đồng nghĩa tải ít hơn; **response size và xử lý frontend** là một phần của hiệu năng.

---

## 22. Case study 3 — Library panel không giảm query load

### Bối cảnh

Một team dùng Library panel `CPU usage` trên 20 dashboards. Nhóm tin rằng 20 dashboards sẽ dùng một lần PromQL execution.

### Vấn đề

Library panel chia sẻ cấu hình, nhưng không có cơ chế mặc định bảo đảm kết quả query được dùng chung giữa các dashboard instances.

### Giải pháp

- Giữ library panel cho consistency.
- Đo query load thực tế.
- Xem recording rule cho phép tính CPU phức tạp lặp lại.
- Xem caching được hỗ trợ nếu requests tương đương.
- Giảm refresh quá nhanh không cần thiết.
- Tách dashboards quan trọng khỏi dashboard reports ít được mở.

### Bài học

**Config reuse ≠ result reuse ≠ computation reuse.** Mỗi kỹ thuật có mục tiêu và giới hạn khác nhau.

---

## 23. Case study 4 — 5xx ratio sai do thiếu series

### Bối cảnh

Nguồn trả series 2xx và 4xx. Không có 5xx series do instrumentation chỉ tạo series sau lần đầu có lỗi. Panel consumer dùng Join rồi Replace null bằng zero và tính ratio 0%.

### Rủi ro

Panel trông khỏe dù không chứng minh metrics coverage và denominator đều hợp lệ.

### Giải pháp

1. Kiểm tra source query và target `up`.
2. Xác định metric initialization behavior.
3. Phân biệt “không có lỗi” với “không có telemetry”.
4. Nếu SLI quan trọng, tính bằng PromQL/recording rule có semantics rõ.
5. Hiển thị No data/Unknown khi thiếu bằng chứng.
6. Test khi có 5xx thật và khi request count bằng zero.

### Bài học

Transformations không được phép biến **thiếu dữ liệu** thành kết luận **dịch vụ khỏe**.

---

## 24. Case study 5 — LogQL metric query và raw logs bị nhầm

### Bối cảnh

Một dashboard có LogQL `count_over_time` đếm lỗi theo phút và một Logs panel cần 50 log lines lỗi gần nhất. Người thiết kế ép Logs panel lấy kết quả từ metric panel để tránh query thứ hai.

### Vấn đề

Metric result có count nhưng không chứa message, trace ID và structured metadata của log entries. Không thể khôi phục raw log body chỉ bằng visualization.

### Giải pháp

- Giữ metric query để đếm/hiển thị xu hướng.
- Cho các panels cùng đếm theo cách khác dùng source chung nếu shape phù hợp.
- Dùng query raw logs riêng khi cần điều tra.
- Thiết kế data link từ error rate sang Loki Explore theo time/service.
- Không lấy “log lines đang nhìn thấy” làm mẫu số đếm toàn bộ lỗi.

### Bài học

Tái sử dụng chỉ đúng khi **ngữ nghĩa và loại dữ liệu** tương đương.

---

## 25. Case study 6 — Thay panel ID làm downstream panels lỗi

### Bối cảnh

Dashboard-as-Code generator xuất JSON mới và đánh số panels theo vị trí. Sau khi thêm một panel mới ở đầu, source panel ID thay đổi nhưng consumers vẫn tham chiếu ID cũ.

### Triệu chứng

Panel nguồn hiển thị đúng. Các panels nhận dùng Dashboard data source trả No data hoặc không thấy nguồn.

### Giải pháp

1. So dashboard JSON trước/sau.
2. Khôi phục ID ổn định hoặc sửa tham chiếu có chủ đích.
3. Lập danh sách source → consumers.
4. Thêm CI lint cho thay đổi IDs ngoài ý muốn.
5. Deploy staging, test dashboard refresh/variables và hidden rows.
6. Chỉ sau khi PASS mới triển khai production.

### Bài học

Quan hệ chia sẻ dữ liệu là **dependency cần version control**, không phải chi tiết không quan trọng của UI.

---

## 26. Case study 7 — Nguồn bị collapse làm consumers không cập nhật

### Bối cảnh

Để giảm chiếm chỗ, source panel được chuyển vào row collapsible. Trong một cấu hình Grafana/plugin cụ thể, khi row đóng, source query không được thực thi hoặc update theo cách consumers cần.

### Triệu chứng

Consumers có thể Loading, No data hoặc giữ sample cũ khi người dùng refresh dashboard.

### Giải pháp

1. Xác nhận behavior bằng Query inspector/network trong bản Grafana thực.
2. Nếu nguồn cần chạy liên tục, chuyển thành panel hữu ích ở vùng luôn hiển thị.
3. Tách nguồn theo nhóm sử dụng và xem cơ chế source query khác nếu cần.
4. Nếu dữ liệu phục vụ nhiều dashboard, cân nhắc recording rule.
5. Test row open/closed, time picker, refresh và variable change.
6. Ghi ràng buộc rõ trong dashboard description.

### Bài học

Không phụ thuộc vào panel “ẩn” mà chưa kiểm chứng lifecycle; một thay đổi bố cục có thể thành thay đổi tính đúng của dữ liệu.

---

## 27. Case study 8 — Cache che mất tín hiệu mới của hệ thống

### Bối cảnh

Dashboard hiện trạng thái phục hồi mỗi 10 giây nhưng query caching có TTL dài hơn thời gian đội trực ca chấp nhận. Sau khi 5xx tăng lại, panel vẫn tạm hiển thị giá trị cũ.

### Phân tích

- Cache được tối ưu cho báo cáo chứ không cho incident triage.
- Refresh UI không đồng nghĩa backend đã trả sample mới.
- Last sample timestamp không được hiển thị.

### Giải pháp

1. Xác định yêu cầu freshness của dashboard.
2. Kiểm tra cache TTL/hit behavior thực tế.
3. Giảm hoặc tắt cache cho panel nhạy thời gian nếu có thể.
4. Hiển thị timestamp/freshness của telemetry.
5. Tách báo cáo historical khỏi panel realtime.
6. Test với dữ liệu thay đổi và hiệu lực cache.

### Bài học

Caching tốt khi **tiết kiệm được chi phí mà không đánh đổi quyết định vận hành**; freshness luôn là một phần của SLO dashboard.


---

## 28. Thực hành A — Tạo Dashboard data source từ một panel nguồn

**Mục tiêu:** Giữ đúng kết quả của ba panels và chứng minh có thể giảm những truy vấn trùng nhau tới Prometheus.

### Điều kiện

- Grafana staging hoặc dashboard test.
- Một Prometheus data source có quyền query.
- Metric có nhiều series/labels cùng timestamp phù hợp.
- Quyền Edit và Query inspector.
- Không dùng dữ liệu khách hàng bí mật.

### Bước thực hiện

1. Tạo dashboard `Shared Query Lab`.
2. Chọn time range cố định hoặc một khoảng Last 1 hour có dữ liệu.
3. Thêm panel Time series nguồn query theo `status_class`.
4. Ghi biểu thức và số series trong Inspect.
5. Tạo một Stat có cùng query gốc và transformation Reduce.
6. Tạo một Table có cùng query gốc và chuyển labels thành cột.
7. Đo baseline: số query executions/refresh và thời gian phản hồi.
8. Chuyển datasource của Stat sang **Dashboard**.
9. Chọn **Use results from panel** trỏ tới Time series nguồn.
10. Chuyển Table sang cùng Dashboard datasource và source panel.
11. Kiểm tra frame/field/labels của cả hai consumers.
12. Đối chiếu giá trị với baseline tại cùng time range, cùng variables.
13. Ghi request count/backend cost và browser render time sau.
14. Thay time range, service variable, bấm Refresh.
15. Test nguồn No data và một query error an toàn.
16. Ghi kết quả so sánh và giới hạn phát hiện.

### Phiếu kết quả

| Kiểm tra | Baseline | Chia sẻ | PASS/FAIL |
| --- | --- | --- | --- |
| Source query đúng | Ghi query | Giữ nguyên | |
| Số series và labels | Ghi số | Không mất dimensions cần thiết | |
| Stat đúng unit | Ghi giá trị | Giữ ngữ nghĩa | |
| Table đúng records | Ghi giá trị | Không đếm trùng/thiếu | |
| Số queries backend | Số đo | Số đo | |
| Query latency | Số đo | Số đo | |
| Dashboard usable time | Số đo | Số đo | |
| Thay variable | Hoạt động | Hoạt động | |
| No data/error | Trạng thái riêng | Trạng thái riêng | |

**Tiêu chí đạt:** Panel nhận dùng nguồn chung, kết quả khớp baseline và có **bằng chứng đo** cho thay đổi query cost; không chấp nhận một kết quả nhìn gần giống nhưng sai số liệu.

---

## 29. Thực hành B — Chọn điểm aggregate để tránh browser quá tải

**Mục tiêu:** So sánh một source quá rộng với một query đã aggregate theo dimensions cần thiết.

### Bài toán

Một dashboard có 5 panels theo dõi request rate, error count và status breakdown cho 12 services. Source ban đầu giữ label `instance`, `pod`, `route`, `method`, `status_class`.

### Bước thực hiện

1. Ghi business questions của từng panel.
2. Liệt kê labels mà mỗi consumer thực sự cần.
3. Tính ước lượng số combinations/series khi giữ toàn bộ labels.
4. Chạy một query test thỏa mãn quyền cho phép; ghi số series/points.
5. Xác định các dimensions có thể aggregate tại Prometheus.
6. Tạo query test dùng `sum by (service_name, status_class)` nếu đủ cho consumers.
7. Đo query duration, response bytes và browser CPU.
8. Thử Time series và Table consumers với nguồn mới.
9. Kiểm tra không mất khả năng phân biệt service/status.
10. Thử một panel cần instance-level; xác định nó phải có query riêng hoặc drill-down.
11. So sánh hiệu năng khi chọn một service và nhiều services.
12. Đặt giới hạn chấp nhận cho số series/points.
13. Ghi schema nguồn và owner để phục vụ Dashboard-as-Code review.

### Tiêu chí đạt

Người học giải thích được **vì sao giữ ít labels có thể giảm chi phí** và **vì sao không thể aggregate mất dimensions cần dùng**. Đề xuất phương án nguồn chung có kích thước hợp lý, không dùng “một query khổng lồ”.

---

## 30. Thực hành C — Recording rule so với Dashboard data source

**Mục tiêu:** Phân biệt chia sẻ một response **trong dashboard** với tính sẵn phép tính **ở backend**.

### Chuẩn bị

Dùng Prometheus staging hoặc backend test cho phép cấu hình recording rule. Không thay rules production nếu không có quyền.

### Bước thực hiện

1. Chọn một PromQL aggregation thường dùng trong nhiều dashboard test.
2. Ghi baseline query duration và số series.
3. Review semantics và cardinality.
4. Soạn recording rule có tên rõ, aggregation theo dimensions cần thiết.
5. Đảm bảo rule file được kiểm tra và deploy theo quy trình backend.
6. Chờ rule evaluation và xác nhận metric mới tồn tại.
7. Tạo dashboard panel query metric recording thay query gốc.
8. So time range/step, giá trị và độ trễ với query gốc.
9. Kiểm tra sample freshness do evaluation interval.
10. Tạo thêm dashboard test thứ hai dùng cùng recording metric.
11. Xác nhận hai dashboards vẫn có query lifecycle độc lập.
12. Trong một dashboard, thử thêm Dashboard data source cho hai consumers dùng kết quả recording metric.
13. Đo backend/query count và browser response time ở từng phương án.
14. Kiểm tra No data/metric rule missing scenarios.
15. Đánh giá compute/storage tăng thêm của rule.
16. Ghi lựa chọn tối ưu theo workload: ít panel hay nhiều dashboard/alerts.

### Tiêu chí đạt

Có bảng chỉ ra **recording rule giảm chi phí tính toán lặp**, còn **Dashboard data source giảm các truy vấn trùng kết quả trong một dashboard**; biết hai cơ chế có thể bổ sung cho nhau chứ không đối lập.


---

## 31. Thực hành D — Benchmark, failure injection và rollback

**Mục tiêu:** Xác minh cải tiến có thể vận hành bền vững, kể cả khi nguồn chung bị lỗi.

### Các bước

1. Chọn dashboard staging với ba đến bốn panels dùng chung query.
2. Cố định absolute time range, service, environment và browser zoom.
3. Ghi Grafana/backend versions, browser, datasource UID, refresh interval.
4. Đo baseline với các queries độc lập (nhiều lần).
5. Deploy bản dùng Dashboard data source qua quy trình được phép.
6. Đo warm/cold behavior nếu có caching.
7. Đo backend query count/duration, response bytes và browser time.
8. So tất cả giá trị SLI/units trong các panels.
9. Đổi time range và variable; ghi số requests mới.
10. Tạm tạo selector không khớp trong source test để tạo No data.
11. Xác nhận mọi consumers thể hiện thiếu dữ liệu, không tô Healthy giả.
12. Tạo lỗi query có kiểm soát ở staging và quan sát lỗi downstream.
13. Đổi tên/xóa một field **trong bản test** để kiểm tra transformation dependency.
14. Khôi phục query nguồn.
15. Test row collapsed/visible nếu source được đặt trong row.
16. Revert dashboard definition về bản đã biết tốt khi test cho thấy lỗi.
17. Xác minh source/consumers sau rollback bằng readback/UI.
18. Viết kết luận dựa trên số đo và lỗi phát hiện.

### Mẫu bảng quyết định sau thực hành

| Tiêu chí | Đạt? | Bằng chứng |
| --- | --- | --- |
| Số backend queries giảm | PASS/FAIL | Query inspector + datasource metrics |
| Tổng latency/bytes không tăng đáng kể | PASS/FAIL | Benchmark |
| UI usable time phù hợp | PASS/FAIL | Browser measurements |
| SLI và labels chính xác | PASS/FAIL | So cùng timestamps với Prometheus |
| No data/error hiển thị đúng | PASS/FAIL | Failure injection |
| Variables/time refresh hoạt động | PASS/FAIL | Test scenarios |
| Viewer quyền phù hợp | PASS/FAIL | Viewer identity |
| Có rollback thật | PASS/FAIL | Version readback |

**Tiêu chí đạt:** Báo cáo không chỉ ghi “ít query hơn” mà chứng minh dữ liệu đúng và dashboard vẫn dùng được khi nguồn chung hoặc datasource gặp sự cố.

---

## 32. Bài tập tổng hợp — Chọn chiến lược cho dashboard có 12 panels

### Đề bài

Một dashboard vận hành `payments` có:
- 4 panels cùng query Prometheus `http_requests_total` theo status.
- 2 panels tính p95 latency từ histogram buckets.
- 2 panels dùng LogQL metric queries để đếm errors.
- 1 Logs panel hiển thị 100 log lines gần nhất.
- 1 panel tìm traces trong Tempo.
- 1 panel Table tổng hợp instance resource metrics.
- 1 panel mô tả trạng thái telemetry pipeline.

Dashboard có 6 variables, refresh 10 giây và nhiều lúc mất 15 giây để mọi panel hiện đủ dữ liệu. Người trực ca phàn nàn browser chậm. Tổ chức có Grafana OSS ở một số môi trường, Grafana Cloud/Enterprise ở môi trường khác; khả năng caching không giống nhau. Dashboard được provisioning bằng JSON và có alert links tới một số panel IDs.

**Yêu cầu:**

1. Nhóm các panels theo **cùng result set**, không chỉ cùng datasource.
2. Chọn ít nhất một nhóm phù hợp dùng Dashboard data source.
3. Chỉ ra panels cần query khác vì dữ liệu/semantic khác nhau.
4. Đề xuất có nên dùng recording rule cho p95 latency hoặc error aggregation không.
5. Giải thích vì sao LogQL metric result không thể thay thế raw Logs panel.
6. Đề xuất cách đo query/backend cost và browser render cost.
7. Xác định refresh/step/TTL theo độ mới cần thiết.
8. Rà soát cardinality và dữ liệu có thể aggregate tại backend.
9. Lập kế hoạch test khi đổi service/environment variable.
10. Bảo đảm không làm sai SLI/no data semantics.
11. Kiểm tra nguồn chung không nằm trong row gây lifecycle không mong muốn.
12. Đánh giá quyền RBAC/tenant và dữ liệu nhạy cảm trong results.
13. Ghi ảnh hưởng tới panel IDs, data links và dashboard JSON.
14. Viết rollback plan nếu query source sai.
15. Đề xuất mức độ ưu tiên thực hiện từ rẻ nhất tới phức tạp nhất.

### Hướng làm tham khảo

Một lời giải hợp lý có thể:
- Dùng một source Prometheus theo status cho bốn consumers cần cùng dimensions/step.
- Giữ một nguồn riêng cho latency histogram, có thể đưa phép tính p95 dùng lặp nhiều nơi sang recording rule nếu phù hợp.
- Không trộn raw Logs panel với LogQL count metric.
- Chỉ chia sẻ LogQL metric results khi hai consumers cần đúng cùng frames.
- Giữ Tempo trace query riêng nếu không trùng result shape/scope.
- Kiểm tra source Table resource metrics có đủ dimensions riêng.
- Giảm refresh ở panels/queries không cần realtime hoặc phân chia dashboard theo nhiệm vụ.
- Đánh giá query caching **chỉ ở edition/plugin hỗ trợ**.
- Chạy benchmark và so SLI values, freshness, No data/Error.
- Giữ panel IDs ổn định khi deploy và test alert links.

### Bảng đề xuất

| Nhóm panel | Chiến lược khả dĩ | Vì sao |
| --- | --- | --- |
| HTTP requests by status | Dashboard data source | Cùng frame và time range |
| Latency histogram p95 | Query/recording rule riêng | Khác metric semantics, có thể đắt |
| LogQL error counts | Có thể chia sẻ frames riêng | Cùng metric query mới đủ điều kiện |
| Raw Logs | Query/drill-down riêng | Cần raw log lines, không chỉ count |
| Tempo search | Query riêng | Search result và sampling khác metrics |
| Resource Table | Aggregate theo đúng scope | Khác dimensions |
| Telemetry health | Query riêng | Cần độc lập để biết source mất dữ liệu |

**Mục tiêu chấm:** Người học giải thích được các trade-offs, có bằng chứng benchmark và phương án kiểm soát lỗi. Không thưởng cho mục tiêu “1 query cho mọi panel” nếu mất dữ liệu hoặc tăng tài nguyên.


---

## 33. Câu hỏi tự kiểm tra

### Câu 1 — Bản chất
“Tái sử dụng kết quả query” khác “sao chép query text” thế nào?

### Câu 2 — Query requests
Có thể kết luận bốn panel cùng PromQL chắc chắn làm backend thực thi đúng bốn lần không?

### Câu 3 — Dashboard data source
Dashboard data source trong Grafana giúp panel nhận kết quả từ đâu?

### Câu 4 — Phạm vi
Dashboard data source có phải cơ chế chia sẻ kết quả tùy ý giữa hai dashboard khác nhau không?

### Câu 5 — Library panel
Library panel có mặc định biến nhiều panel instance thành một query execution không?

### Câu 6 — Variables
Dashboard variable dùng chung cho nhiều panel có tự chứa kết quả PromQL của các panel không?

### Câu 7 — Transformations
Vì sao copy transformation sang panel khác không tự làm giảm query requests?

### Câu 8 — Recording rule
Prometheus recording rule giúp tái sử dụng điều gì?

### Câu 9 — Cache
Query caching khác Dashboard data source ở tầng nào?

### Câu 10 — TTL
Vì sao TTL quá dài có thể không phù hợp dashboard incident realtime?

### Câu 11 — Data frame
Cần kiểm tra những điều gì trước khi chọn một panel làm source?

### Câu 12 — Cardinality
Tại sao một source query “gom tất cả service” có thể chậm hơn nhiều query gọn?

### Câu 13 — Labels
Nếu query nguồn đã aggregate bỏ `status_class`, consumer có thể khôi phục breakdown 5xx không?

### Câu 14 — Time range
Panel 24 giờ có thể lấy dữ liệu từ source chỉ query 1 giờ rồi kết luận thống kê ngày không?

### Câu 15 — Resolution
Tại sao Max data points/Min interval của source ảnh hưởng consumers?

### Câu 16 — Instant vs range
Một instant query có thể cung cấp đầy đủ time series lịch sử cho consumer không?

### Câu 17 — Reduce
Vì sao sum của nhiều sample `requests/s` không mặc định là tổng requests trong kỳ?

### Câu 18 — Last non-null
Dùng Last non-null trên source frame có nguy cơ gì khi dữ liệu stale?

### Câu 19 — Error ratio
Cần kiểm tra gì nếu tính `5xx / all requests` từ source frames?

### Câu 20 — Missing series
Khi không có series 5xx, có thể mặc định error ratio = 0% Healthy không?

### Câu 21 — Loki
LogQL `count_over_time` có chứa raw log message để dựng Logs panel không?

### Câu 22 — Tempo
Vì sao không nên dùng số traces tìm thấy làm request count khi có sampling?

### Câu 23 — Inspect
Nên dùng công cụ và chỉ số nào để biết thực tế đã giảm backend queries?

### Câu 24 — Browser
Nếu backend query count giảm nhưng browser chậm hơn, cần xem các yếu tố nào?

### Câu 25 — Panel source
Khi panel nguồn bị xóa hoặc đổi panel ID, consumer có thể bị ảnh hưởng thế nào?

### Câu 26 — Collapsed row
Có nên mặc định giấu panel nguồn trong collapsed row và tin rằng nó vẫn luôn refresh không?

### Câu 27 — Permissions
Một consumer dùng transformation filter `service=checkout` có thực thi data authorization cho service đó không?

### Câu 28 — Caching support
Có thể assume mọi Grafana OSS/Cloud/Enterprise và datasource plugin có cùng query caching không?

### Câu 29 — Rollback
Khi triển khai Dashboard-as-Code, Git revert có tự xác minh rằng consumer panels đã hồi phục không?

### Câu 30 — Hoàn thành
Một tối ưu tái sử dụng query chỉ được coi là thành công khi nào?

---

## 34. Đáp án tham khảo

1. Reuse result nghĩa là consumers nhận data frame đã được query ở nguồn; copy text chỉ sao chép biểu thức và mỗi panel có thể gửi request độc lập.
2. Không. Batching, caching, phiên bản và datasource behavior có thể thay đổi số lần backend làm việc; phải đo Query inspector và datasource metrics.
3. Từ **query results của panel nguồn trong cùng dashboard** qua Dashboard data source và tùy chọn chọn panel.
4. Không. Phạm vi thông dụng là panels trong **cùng một dashboard**; liên dashboard cần cơ chế khác như recording rule/backend cache.
5. Không. Library panel tái sử dụng cấu hình panel, không mặc định chia sẻ result set giữa mọi instance.
6. Không. Variable thường giúp chọn parameters/filter; bản thân variable queries có thể phát sinh requests.
7. Transformation hoạt động trong lifecycle data frame của panel, không tự cho các panel dùng chung truy vấn tới backend.
8. Một phép tính được backend evaluate định kỳ và lưu thành metric/series mới để nhiều consumers query nhẹ hơn.
9. Dashboard data source chia sẻ kết quả giữa panels; query caching lưu response phù hợp để giảm backend execution khi cache hit.
10. Dữ liệu được trả có thể cũ hơn freshness SLO dù dashboard vừa refresh UI.
11. Datasource/tenant, query, fields/labels, time range, step, series count, payload, units, freshness, permissions, No data/Error và consumers.
12. Vì high-cardinality dimensions, payload và transformations có thể làm backend/network/browser tốn tài nguyên hơn.
13. Không. Dimension đã bị aggregate mất không thể suy ra lại chính xác từ kết quả tổng.
14. Không. Source chỉ chứa 1 giờ và không đủ mẫu cho một thống kê 24 giờ.
15. Chúng xác định sampling/time resolution và payload; consumer cần spikes hoặc timeline chi tiết có thể thiếu points.
16. Không. Instant query cung cấp giá trị ở thời điểm evaluate, không có các sample lịch sử cần thiết.
17. Đơn vị rates là requests/giây; sum các samples chỉ là tổng các giá trị tốc độ, không tự bằng tích phân số requests qua thời gian.
18. Một sample cuối cũ có thể bị trình bày như giá trị hiện tại; cần freshness/No data check.
19. Timestamps aligned, numerator/denominator, labels, null/missing 5xx, denominator >0, unit fraction/percent và coverage.
20. Không. Cần xác minh metric initialization, telemetry health và traffic; No data không đồng nghĩa 0 lỗi.
21. Không. Metric result là số theo time/labels; không chứa raw log body của từng entry để phục hồi Logs panel.
22. Sampling có thể chỉ giữ một phần requests, nên trace search count không phản ánh tổng population.
23. Query inspector, browser network khi phù hợp và metrics/logs backend về query requests/executions, durations, bytes scanned; đo trước/sau.
24. Response bytes, số series/points, transformations, joins, render complexity, browser CPU/RAM và layout.
25. Consumer có thể không tìm thấy source hoặc nhận sai frames; cần giữ panel IDs/dependency references và test sau deploy.
26. Không. Cần kiểm tra lifecycle/refresh của Grafana version/plugin; có thể chọn source luôn hiển thị hoặc backend shared computation.
27. Không. Filter trong panel là UI/transformation; tenant/datasource/backend permissions phải thực thi ranh giới dữ liệu.
28. Không. Caching phụ thuộc edition/plan, plugin, phiên bản và cách cấu hình; cần xác nhận khả năng thực tế.
29. Không. Cần deploy artifact rollback, readback actual state và test source/consumers/links/permissions.
30. Khi dữ liệu/SLI vẫn đúng, No data/Error/freshness đúng, query/backend hoặc UX cost cải thiện theo số đo, không mở rộng quyền và có đường rollback.


---

## 35. Checklist trước khi chia sẻ kết quả query trong dashboard

### A. Xác định đúng nhu cầu

- [ ] Đã biết panel nào gửi cùng hoặc tương đương query.
- [ ] Đã xác định mục đích và đối tượng người xem của từng panel.
- [ ] Mọi consumer cần đủ cùng tập result/fields, không chỉ cùng datasource.
- [ ] Panel nguồn có business semantics rõ ràng.
- [ ] Nếu khác time range/step/tenant, đã đánh giá query riêng.
- [ ] Không vì mục tiêu “một query” mà bỏ mất SLI/độ chi tiết.
- [ ] Không dùng Library panel hoặc variable như thể chúng tự chia sẻ query execution.

### B. Dashboard data source

- [ ] Grafana version được dùng có built-in Dashboard data source và cấu hình phù hợp.
- [ ] Panel nguồn query datasource thật và có dữ liệu được kiểm chứng.
- [ ] Panel nhận chọn đúng **Use results from panel**.
- [ ] Nguồn và consumers nằm **trong cùng dashboard**.
- [ ] Không có vòng tham chiếu nguồn.
- [ ] Panel IDs/links không bị thay ngoài ý muốn.
- [ ] Không phụ thuộc panel ẩn/collapsed chưa được test.
- [ ] Source query/fields/dimensions được mô tả cho consumers.
- [ ] Consumers giữ transformations, units và field names đúng.
- [ ] Nguồn No data/Error được thể hiện trung thực ở mọi consumers.

### C. Data semantics

- [ ] Field names, data types và labels đúng.
- [ ] Timestamps và step phù hợp.
- [ ] Instant và range query không bị đánh đồng.
- [ ] Rate khác count; sum rate samples không mặc định thành tổng requests.
- [ ] Error ratio có numerator/denominator đúng.
- [ ] Thiếu status class hoặc instance không bị thay zero sai.
- [ ] Join keys duy nhất và không nhân bản số liệu.
- [ ] Missing series/partial coverage có cách phát hiện.
- [ ] Unit/decimals/value mappings giữ đúng nghĩa.
- [ ] Time range overrides đã được xét.
- [ ] Giới hạn cardinality/points/response size được xác nhận.

### D. Backend và cache

- [ ] Đã đo chi phí datasource/query thật.
- [ ] Nếu dùng caching, version/edition/plugin được xác minh.
- [ ] Cache hit/TTL phù hợp freshness SLO.
- [ ] Cache không trộn tenant/permissions.
- [ ] Đã cân nhắc recording rule nếu phép tính nặng dùng qua nhiều dashboard.
- [ ] Đã tính evaluation delay/cardinality/storage của recording rule.
- [ ] Query nguồn không gom dữ liệu rộng hơn mức cần thiết.
- [ ] Loki metric query không bị dùng nhầm thay raw Logs.
- [ ] Tempo search không bị dùng nhầm làm request count khi sampling.
- [ ] SQL/materialized view có refresh và time semantics rõ.

### E. Benchmark

- [ ] Có baseline cùng service/time range/variables.
- [ ] Đã thử warm/cold cache khi cần.
- [ ] Đã đo query count hoặc execution rate ở backend.
- [ ] Đã đo latency và response bytes.
- [ ] Đã đo browser CPU/RAM hoặc dashboard usable time nếu vấn đề ở UI.
- [ ] Đã chạy lại nhiều lần để tránh kết luận từ một lần.
- [ ] Đã đối chiếu giá trị nguồn và consumers ở các timestamps cụ thể.
- [ ] Đã test single/multi/All variables.
- [ ] Đã test refresh, time picker và nguồn query error.
- [ ] Có ghi phiên bản Grafana, datasource và plugin.

### F. Bảo mật và vòng đời

- [ ] Source query tôn trọng permission/tenant scope.
- [ ] Không dựa vào consumer filter để bảo vệ dữ liệu nhạy cảm.
- [ ] Đã kiểm tra với Viewer identity phù hợp.
- [ ] Không nhúng token/credential vào dashboard JSON.
- [ ] Có owner của shared source và người review thay đổi.
- [ ] Dashboard-as-Code diff có test panel IDs và datasource UID.
- [ ] Có rollback artifact và readback actual sau deploy.
- [ ] Query errors không bị đổi thành Healthy/zero.
- [ ] Có tài liệu nêu khi nào phải tách query riêng.

---

## 36. Bảng quyết định trong một phút

| Điều người thiết kế nhận thấy | Ưu tiên cân nhắc | Vì sao |
| --- | --- | --- |
| Ba Stat/Table/Time series cần **cùng frames** trong một dashboard | Dashboard data source | Tránh lặp query và cho mỗi panel transform riêng |
| Mười dashboard cùng hiển thị **cùng cấu hình panel** | Library panel | Nhất quán config, không mặc định giảm query execution |
| Hai mươi dashboard và alerts dùng **một phép tính PromQL nặng** | Recording rule/backend aggregation | Tính sẵn ở nguồn cho nhiều consumers |
| Nhiều requests tương đương theo thời gian | Query caching nếu được hỗ trợ | Giảm backend work khi cache hit |
| Một query trả quá nhiều series/points | Aggregate sớm, giảm labels, chia sources | Giảm payload và frontend CPU |
| Một panel cần 24h, panel khác cần 15m | Query/source riêng theo window | Không thể suy ra 24h từ 15m |
| Panel cần raw logs, panel khác cần log count | Giữ hai data shapes/queries | Metric count không chứa log messages |
| Panel cần trace search, panel khác cần RED metrics | Truy vấn chuyên biệt | Sampling/trace format khác metrics |
| Source bị đổi field/labels | Contract review và test consumers | Tránh silent break downstream |
| Source nằm trong collapsed row | Test lifecycle hoặc chuyển source | Không giả định query vẫn luôn chạy |
| Cache TTL làm dữ liệu stale | Giảm/tắt cache theo freshness SLO | Tối ưu không đánh đổi quyết định |
| Backend nhanh nhưng UI chậm | Tối ưu transformations/visualization | Bottleneck nằm sau query |

**Quy tắc chọn nhanh:** Nếu cùng dashboard, cùng source dataset và khác phần **cách nhìn**, hãy thử Dashboard data source. Nếu khác **ngữ nghĩa**, **scope**, **thời gian** hoặc **nguồn truy vấn**, hãy giữ query độc lập hoặc tái dùng phép tính ở backend theo đúng mục đích.

---

## 37. Tổng kết và tài liệu tham khảo

### 37.1. Ba tầng tái sử dụng

**Tầng 1 — Trong một dashboard:** Dùng Dashboard data source khi nhiều panels cần cùng query results. Panel nguồn truy vấn backend; các panel nhận tham chiếu result frames và áp dụng transformations/render riêng.

**Tầng 2 — Ở lớp query/backend:** Dùng recording rules, materialized views hoặc backend aggregation để tính sẵn các phép toán nặng dùng lại ở nhiều dashboards/alerts. Điều này giảm chi phí computation nhưng không tự gộp toàn bộ HTTP requests.

**Tầng 3 — Cache và cấu hình:** Query caching có thể giảm backend work cho các yêu cầu lặp lại, tùy edition/plugin/TTL. Library panels và variables giúp quản lý cấu hình/ngữ cảnh, **không tự là result reuse**.

### 37.2. Điều cần giữ đúng khi tối ưu

- **Same result:** cùng datasource/tenant, fields, labels, time range và resolution.
- **Same meaning:** rate, count, ratio, aggregation và unit không bị thay đổi.
- **Fresh enough:** refresh/TTL/evaluation interval phù hợp độ mới yêu cầu.
- **Secure scope:** consumer filter không thay backend authorization.
- **Operational resilience:** source No data/Error được thể hiện rõ, downstream có test và rollback.
- **Measured improvement:** query cost, payload và UI response thực sự cải thiện.

### 37.3. Sơ đồ quyết định cuối bài

~~~mermaid
flowchart TD
    A[Nhiều panel cùng cần dữ liệu?] --> B{Cùng result frames, time và tenant?}
    B -- Không --> C[Giữ query riêng hoặc nhóm theo scope/resolution]
    B -- Có --> D{Cùng một dashboard?}
    D -- Có --> E[Thử Dashboard data source]
    D -- Không --> F{Có phép tính nặng dùng lặp lại?}
    F -- Có --> G[Recording rule / backend pre-aggregation]
    F -- Không --> H[Query caching nếu hỗ trợ và TTL phù hợp]
    E --> I[Kiểm tra frames, transforms, No data/Error]
    C --> J[Benchmark]
    G --> J
    H --> J
    I --> J
    J --> K{Hiệu năng tốt hơn và số liệu vẫn đúng?}
    K -- Không --> L[Sửa chiến lược hoặc rollback]
    K -- Có --> M[Review, deploy và theo dõi]
~~~

### 37.4. Tài liệu tham khảo chính thức

- [Grafana — Dashboard data source](https://grafana.com/docs/grafana/latest/datasources/dashboard/)
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Library panels](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-library-panels/)
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/)
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/)
- [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Grafana Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/)
- [Grafana Loki — Query optimization](https://grafana.com/docs/loki/latest/query/optimize/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)

Tên các tùy chọn, khả năng caching, kiểu data frame được hỗ trợ và behavior của dashboard panels có thể thay đổi theo **Grafana version, edition, data source plugin và triển khai thực tế**. Các ví dụ chỉ phục vụ học tập, cần đối chiếu documentation của phiên bản dùng để vận hành.

### 37.5. Thông điệp kết thúc

Một dashboard nhanh nhưng báo SLI sai hoặc giấu mất No data là một dashboard nguy hiểm. Ngược lại, một dashboard giữ đúng dữ liệu nhưng gửi hàng chục truy vấn giống nhau và không phản hồi kịp khi sự cố xảy ra cũng chưa tốt.

**Quy trình đáng tin:** Xác định cùng tập dữ liệu → chọn nơi tái sử dụng → giữ đủ fields/time resolution → đo backend và browser → kiểm tra semantics và quyền → kiểm thử lỗi/phục hồi → triển khai có kiểm soát.

Khi thực hiện đủ các bước đó, tái sử dụng kết quả mới thật sự giúp Grafana **giảm chi phí truy vấn, tăng tính nhất quán và giữ khả năng điều tra sự cố**.

