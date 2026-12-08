# Kiểm tra truy vấn sau khi biến dashboard được nội suy

## 1. Mục tiêu và bối cảnh

Trong chương **Truy vấn panel** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để trực quan hóa metrics từ Prometheus, logs từ Loki, traces từ Tempo hoặc nguồn tương thích. Những dashboard đó thường dùng biến (dashboard variables) để người vận hành chọn môi trường, service, namespace, instance hay mức độ lỗi mà không sửa từng câu truy vấn.

Tuy nhiên, việc nhìn thấy `$service` trong trình soạn query không nói lên **Grafana thực sự gửi gì** đến data source. Khi người dùng chọn một giá trị, nhiều giá trị hoặc **All**, Grafana **nội suy (interpolate)** biến thành chuỗi phù hợp với data source. Một truy vấn trông đúng trong editor có thể trả sai tập dữ liệu sau nội suy: regex bị hiểu như một chuỗi literal, dấu nháy bị nhân đôi, biến chọn rỗng, URL đưa vào giá trị cũ, hoặc cửa sổ `$__rate_interval` thay đổi khi thu nhỏ panel.

Bài này hướng dẫn **kiểm tra truy vấn sau khi biến dashboard được nội suy** theo từng tầng: lựa chọn biến → định dạng/escaping → biểu thức gửi qua Grafana → truy vấn thực thi ở backend → dữ liệu trước/sau transformations → panel hiển thị. Mục tiêu là đọc được bằng chứng thay vì đoán theo hình dạng của đồ thị.

Sau bài học, bạn sẽ có thể:

1. Xác định biến nào, giá trị nào và định dạng nội suy nào tác động đến query của từng panel.
2. Kiểm tra Query Inspector và nhận ra chỗ chưa thể kết luận về truy vấn cuối cùng tại backend.
3. Đối chiếu truy vấn PromQL, LogQL và SQL ở chế độ **Single**, **Multi-value**, **All** và những giá trị đặc biệt.
4. Phân biệt lỗi nội suy, lỗi query language, sai time range, thiếu dữ liệu, thiếu quyền và lỗi transformation.
5. Ghi lại một hồ sơ tái hiện đủ thông tin để người khác kiểm chứng cùng dashboard, data source và thời gian.

## 2. Hiểu đúng quá trình từ biến đến kết quả panel

Một câu query đi qua nhiều bước:

~~~mermaid
flowchart TD
    A[Dashboard: lựa chọn biến và time range] --> B[Grafana template interpolation]
    B --> C[Query model và data source plugin]
    C --> D[Macros, query options, serialize request]
    D --> E[Backend: Prometheus / Loki / Tempo / SQL]
    E --> F[Data frames trong Grafana]
    F --> G[Expressions và transformations nếu có]
    G --> H[Panel rendering và liên kết tín hiệu]
    B --> I[Query Inspector: quan sát query/request tùy plugin]
    F --> J[Query Inspector: data/JSON trước hoặc sau xử lý phù hợp]
~~~

**Nội suy** là quá trình thay thế tham chiếu biến bằng giá trị hiện tại. Ví dụ:

~~~text
Query trong panel:
up{job=~"${job:regex}"}

Biến job đang chọn: ["api", "worker"]

Biểu thức kỳ vọng sau nội suy:
up{job=~"(api|worker)"}
~~~

Đây là **ví dụ về đầu ra kỳ vọng**, không phải bản ghi một truy vấn đã chạy thật. Muốn xác nhận trên môi trường của bạn, hãy mở Query Inspector và kiểm tra biểu thức gửi đi, trạng thái HTTP, response và dữ liệu trả về.

**Phân biệt rõ các tầng:**

| Tầng | Cái có thể kiểm tra | Điều chưa thể kết luận |
| --- | --- | --- |
| Variable editor/preview | Biến `job` hiện có các lựa chọn gì, loại gì và chọn gì | Không cho biết mọi query panel đã nội suy đúng. |
| Panel query editor | Cú pháp query mẫu, các macro, query refId A/B | Không cho biết kết quả mở rộng của từng biến. |
| Query Inspector: Query | Request/response mà Grafana và plugin hiển thị | Một số macro hoặc xử lý của plugin/backend có thể diễn ra ở tầng khác. |
| Query Inspector: Data/JSON | Data frame đã nhận và cấu trúc field | Không chứng minh panel giữ nguyên dữ liệu sau transformations. |
| Panel và transformations | Giá trị/series sau xử lý, cách vẽ | Không thay thế việc xác minh query thực tế đã chạy. |
| Backend logs/EXPLAIN, khi có quyền | Truy vấn ở tầng backend, hiệu năng và lỗi truy vấn | Không phản ánh mọi thay đổi do panel transformation phía trước thực hiện. |

**Nguyên tắc:** “Query Inspector cho thấy Grafana gửi một request” và “backend đã thực thi đúng một câu SQL/PromQL cụ thể” là hai phát biểu khác nhau. Với SQL, cần xem **generated SQL** trong editor/plugin hoặc log truy vấn phù hợp nếu muốn biết macro được mở rộng sau bước nội suy. Không mặc định request JSON là văn bản cuối cùng đã được database thực thi.

## 3. Những thông tin đầu vào quyết định kết quả nội suy

### 3.1. Loại biến và giá trị được chọn

Grafana có các biến do người dùng tạo và những biến tích hợp. Khi kiểm tra một panel, ghi rõ:

- **Tên biến**: ví dụ `env`, `service`, `instance`, `datasource`.
- **Loại biến**: Query, Custom, Text box, Constant, Data source, Interval hoặc loại được plugin hỗ trợ.
- **Giá trị đang chọn**: tên hiển thị (text) và giá trị thực (value), đặc biệt khi query biến trả cả nhãn và ID.
- **Tùy chọn lựa chọn**: Single, Multi-value, Include All, Custom all value.
- **Tùy chọn refresh**: On dashboard load, On time range change hoặc chính sách tương ứng.
- **Quan hệ phụ thuộc**: ví dụ `instance` lấy danh sách từ query đã lọc theo `service`.
- **Bối cảnh mở dashboard**: URL, organization, quyền người dùng, data source, time range và panel đang inspect.

Biến có nhãn hiển thị **Thanh toán** nhưng value là `payments`: query thường cần giá trị `payments`. Đừng so sánh nội dung SQL/PromQL với nhãn trên dropdown mà bỏ qua value.

### 3.2. Ba cú pháp biến cơ bản

~~~text
$service
${service}
${service:regex}
~~~

- `$service` dễ đọc; có thể không phù hợp khi tên biến nằm sát ký tự của chuỗi khác.
- `${service}` giúp phân định chính xác tên biến.
- `${service:regex}` yêu cầu định dạng chuyên biệt trước khi ghép vào truy vấn, hữu ích cho matcher regex.
- `[[service]]` là cú pháp cũ, đã bị đánh dấu deprecated trong tài liệu; không chọn cho ví dụ mới.

Cú pháp `${variable:format}` **không tự đảm bảo query hợp lệ**. Phải chọn format theo ngữ pháp của vị trí sử dụng: matcher PromQL, chuỗi SQL, tên bảng SQL, biểu thức JSON, query parameter URL… là những bối cảnh khác nhau.

### 3.3. Biến tích hợp và macro từ data source

| Biến / macro | Ý nghĩa trong ngữ cảnh | Điều cần kiểm chứng |
| --- | --- | --- |
| `$__interval` | Interval ước lượng theo khoảng thời gian và độ rộng panel | Có bị quá lớn/quá nhỏ khi thay time range hoặc kích thước panel? |
| `$__interval_ms` | Interval trên ở đơn vị milliseconds | Có đưa vào vị trí yêu cầu thời lượng hoặc số thuần đúng cách? |
| `$__range`, `$__range_s` | Độ dài khoảng thời gian đang xem; biến thể theo đơn vị | Cửa sổ tính toán được dùng như mong muốn chưa? |
| `$__rate_interval` | Cửa sổ dùng trong `rate()`/`increase()` của Prometheus plugin | Có phù hợp với scrape interval thực tế và query Min step không? |
| `$__from`, `$__to` | Hai đầu time range của dashboard theo các định dạng được hỗ trợ | Đơn vị mặc định/cú pháp format có phù hợp API đích không? |
| `$__timeFilter(column)` | Macro thời gian của plugin SQL tương ứng | Backend đã nhận điều kiện khoảng thời gian đúng chưa? |

Các tên bắt đầu bằng `$__` không phải tất cả đều là biến người học tự đặt. Cách triển khai, tên macro và giá trị sau mở rộng phụ thuộc data source/plugin và phiên bản Grafana. Một công thức hữu ích với Prometheus là:

~~~text
$__rate_interval = max($__interval + scrape_interval, 4 * scrape_interval)
~~~

Trong đó `scrape_interval` được xác định theo Min step của query khi được cấu hình hoặc scrape interval của data source. Công thức chỉ đúng khi các cấu hình thực tế được cung cấp chính xác; nó không tự đọc được mọi lịch scrape của từng target.

### 3.4. Variable values từ URL và liên kết dashboard

Grafana có thể đồng bộ lựa chọn biến với tham số URL dạng `var-service=checkout`. Liên kết dashboard thường mang cả `from`, `to` và những giá trị biến. Nếu một người gửi URL với `var-service=payments` nhưng người nhận tưởng dashboard đang ở `checkout`, kết quả truy vấn sẽ khác.

Khi kiểm tra, **xác nhận lựa chọn thực tế trong dropdown sau khi trang tải xong**, không chỉ đọc URL hoặc mặc định của biến. URL có thể chứa các lựa chọn mà người dùng không có quyền xem toàn bộ dữ liệu tương ứng; query vẫn cần tuân theo quyền data source và backend.

## 4. Chọn định dạng nội suy phù hợp với vị trí query

Ví dụ một biến `servers` có hai giá trị `test1.` và `test2`. Từng format cho kết quả khác nhau:

| Cú pháp | Kết quả minh họa | Dùng khi nào |
| --- | --- | --- |
| `${servers:regex}` | Ghép hai nhánh regex, escape dấu chấm trong `test1.` | Matcher regex Prometheus/Loki. |
| `${servers:csv}` | `test1.,test2` | Nơi chấp nhận chuỗi CSV không bọc nháy; **không** mặc định phù hợp SQL strings. |
| `${servers:raw}` | `test1.,test2` | Vô hiệu định dạng theo data source; chỉ dùng khi hiểu rõ query language và dữ liệu đầu vào. |
| `${servers:text}` | `test1. + test2` | Nội dung hiển thị, không nhất thiết phù hợp cú pháp lọc dữ liệu. |
| `${servers:sqlstring}` | `'test1.','test2'` | Danh sách giá trị chuỗi trong mệnh đề SQL `IN (...)`. |
| `${servers:queryparam}` | `var-servers=test1.&var-servers=test2` | Tham số dashboard URL; cần URL-encode khi sử dụng trong liên kết thực tế. |

Ví dụ regex bên dưới sử dụng dấu `|` làm phép OR giữa các giá trị. Hãy kiểm tra biểu thức thực tế sau nội suy trong Query Inspector:

~~~regex
(test1\.|test2)
~~~

Những điểm dễ nhầm:

- `:regex` escape các ký tự có ý nghĩa đặc biệt trong **giá trị**, rồi ghép các giá trị. Biến `api.prod` phải khớp literal dấu chấm, không khớp bừa `apiXprod`.
- `:csv` không tự trích dẫn hay escape cho SQL, vì vậy có thể làm `IN (checkout,payments)` bị coi là tên cột.
- `:sqlstring` thêm dấu nháy đơn quanh từng value và thoát dấu nháy đơn bên trong theo quy tắc SQL (ví dụ `o'hare` → `'o''hare'`).
- `:raw` bỏ qua cách escape/format mặc định; đặc biệt nguy hiểm khi đặt trực tiếp vào SQL hoặc query expression có dữ liệu không tin cậy.
- `:text` dùng tên hiển thị, trong khi `:sqlstring` và `:regex` thường quan tâm giá trị được chọn.
- Không trộn format của plugin khác. Cùng một biến có thể cần `:regex` trong Prometheus và `:sqlstring` trong PostgreSQL.

> **Lưu ý SQL:** nội suy biến là phép thay thế văn bản có escaping tương ứng. `:sqlstring` giúp tránh lỗi trích dẫn chuỗi thông thường nhưng **không biến mọi SQL tùy ý thành truy vấn an toàn**. Cần quyền database tối thiểu, allowlist cho tên cột/bảng, hạn chế loại biến và cân nhắc parameterized queries nếu plugin/backend cho phép. Không dùng `:raw` cho đầu vào người dùng tự do.

## 5. Quy trình kiểm tra query sau nội suy trong Grafana

### Bước 1 — Cố định bối cảnh để có thể tái hiện

Trước khi đọc query, ghi:

~~~text
Dashboard UID / panel title / refId: [...]
Grafana version / data source plugin version: [...]
Organization và tài khoản kiểm thử (role): [...]
Data source name / UID: [...]
Thời gian: from [...] -> to [...] ; timezone [...]
Các lựa chọn biến (value, không chỉ text): [...]
Biến Single/Multi/All và custom all value: [...]
Panel width / Max data points / Min interval / Min step: [...]
Query A/B/C được bật hoặc ẩn: [...]
Thời điểm thực hiện phép thử: [...]
~~~

Nếu người khác thử lại trong khoảng tương đối `Last 1 hour`, số liệu sẽ khác theo thời điểm hiện tại. Để so sánh chính xác hai truy vấn, nên dùng **absolute time range** và chụp lại khoảng này. Với panel chứa `$__interval`, độ rộng panel cũng có thể làm giá trị khác.

### Bước 2 — Kiểm tra định nghĩa và preview của từng biến

Mở dashboard editor và phần **Variables** (đường dẫn giao diện thay đổi theo phiên bản). Với từng biến được truy vấn dùng:

1. Kiểm tra **Name** trùng với tên trong query và giá trị `value` khác gì so với `text`.
2. Kiểm tra query tạo danh sách options, bộ lọc regex, thứ tự sắp xếp và refresh policy.
3. Thử Single, Multi-value và All nếu được bật. Ghi lại lựa chọn hiển thị cùng giá trị thực.
4. Với biến phụ thuộc (chained), đổi biến cha rồi kiểm tra biến con có được làm mới và chọn giá trị hợp lệ không.
5. Nếu biến chọn data source, xác nhận chính xác data source/UID sau khi đổi; không suy ra từ tên giống nhau.

**Variable preview chứng minh danh sách chọn có thể được tải**, nhưng chưa chứng minh query panel dùng định dạng đúng. Nếu query chọn “All” nhưng không có dữ liệu, tiếp tục kiểm tra expression thực tế sau nội suy.

### Bước 3 — Chạy panel và mở Query Inspector

Trong panel cần kiểm tra, mở **Edit** và xem query refId (thường A, B, …). Mở **Query inspector/Inspect queries** từ query editor hoặc từ tùy chọn **Inspect** của panel tùy phiên bản; nhấn **Refresh** hoặc chạy lại query để lấy request/response mới.

Các tab thường gặp:

| Tab | Bằng chứng hữu ích |
| --- | --- |
| **Query** | Request và response, một số trường chứa `expr`/query string đã nội suy hoặc payload gửi tới data source plugin. |
| **Data** | Dữ liệu thô trả về, series, số hàng và timestamp. |
| **JSON** | Cấu trúc data frames và fields; giúp thấy field type, labels và các kết quả chưa bị panel vẽ che khuất. |
| **Stats** | Thời gian query, kích thước/số lượng kết quả; cảnh báo query quá tốn tài nguyên. |
| **Error** (khi có) | Thông tin lỗi thực thi; có thể xuất hiện tùy kết quả và phiên bản. |

**Chú ý:** tên tab và nội dung Query Inspector có thể khác giữa Grafana versions hoặc data source plugins. Không khẳng định mọi Query Inspector đều hiển thị một “final query” duy nhất. Nếu dùng SQL, xem tính năng **Generated SQL** trong query editor/plugin (nếu có), hoặc kiểm tra truy vấn thực thi ở DB với quyền phù hợp.

### Bước 4 — So sánh “trước” và “sau” nội suy

Đối chiếu bốn cột:

| Thành phần | Query mẫu | Dự kiến sau nội suy | Quan sát thực tế |
| --- | --- | --- | --- |
| `job` | `job=~"${job:regex}"` | `job=~"(checkout|payments)"` | Đọc trường expression/query trong inspector |
| `$__rate_interval` | `[$__rate_interval]` | Ví dụ `[1m]` khi đủ điều kiện | Đọc cửa sổ được plugin gửi; kiểm tra scrape/Min step |
| Time range | `Last 15m` | From/To cụ thể | Đọc request timestamps, step, timezone |
| Data source | Variable chọn Prometheus A | UID/endpoint đúng môi trường | Đọc UID từ query model và cấu hình datasource |
| Kết quả | Counter/rate dự kiến | Series mang nhãn tương ứng | Tab Data và raw response |

Nếu query mẫu chứa `${service}` sau khi đã gửi request vẫn **xuất hiện nguyên xi** trong trường query mà backend nhận, kiểm tra tên biến, escaping, vị trí field, plugin hỗ trợ template variables và hình thức serialize. Nhưng nếu chuỗi này nằm trong **trường mô tả** thay vì truy vấn thực thi, nó không tự chứng minh lỗi: cần xác định trường nào backend thực sự dùng.

### Bước 5 — Chạy lại truy vấn tương đương trong Explore và backend

Đặt cùng data source, cùng khoảng thời gian, cùng query options rồi chạy expression đã được kiểm chứng ở **Explore**. So sánh tập label, số series, thời gian và số điểm. Nếu Explorer cho dữ liệu nhưng panel không hiển thị:

- Kiểm tra query A/B có đang ẩn hoặc bị điều kiện hóa không.
- Kiểm tra **transformations**, expressions, overrides, filters và field type.
- Kiểm tra lựa chọn visualization; dữ liệu logs không nhất thiết hiển thị đúng bằng Time series.
- Kiểm tra quyền và data source UID của dashboard đang xem có giống Explore không.

Nếu backend không có data cho expression đã mở rộng, quay lại điều kiện lọc, time range, selector, retention, ingestion hoặc tên metric/label. Sự khác biệt lúc này có thể **không liên quan đến nội suy**.

### Bước 6 — Lưu bằng chứng tối thiểu

Ghi query mẫu, **biểu thức sau nội suy đã quan sát** (hoặc đánh dấu chưa quan sát được), lựa chọn biến, thời gian, data source, response/error và kết luận. Khi chia sẻ, phải **ẩn token, cookie, mật khẩu, thông tin tenant hoặc dữ liệu nhạy cảm** có thể nằm trong URL, header, SQL hoặc response JSON. Query Inspector có thể chứa những thông tin này.

## 6. Ví dụ A — Prometheus: Multi-value, regex và macro thời gian

Giả sử Prometheus đang thu thập `http_requests_total` với các nhãn `job` nhận giá trị `checkout`, `payments`, `api.prod`, và `status` nhận mã HTTP. Tạo biến dashboard `job` kiểu Query từ data source Prometheus, loại **Label values**, label `job` và metric `http_requests_total`. Bật **Multi-value** và **Include All option**.

Panel muốn thể hiện tốc độ request lỗi theo dịch vụ:

~~~promql
sum by (job) (
  rate(
    http_requests_total{
      job=~"${job:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

`status` trong ví dụ chỉ là tên nhãn giả định; một exporter khác có thể dùng `code` hoặc `status_code`. Hãy kiểm tra nhãn thật bằng Explore.

| Lựa chọn biến `job` | Matcher sau nội suy cần kiểm tra | Ý nghĩa |
| --- | --- | --- |
| `checkout` | `job=~"checkout"` | Lọc một job. |
| `checkout` + `payments` | Hai nhánh regex `checkout` và `payments` | Dùng phép OR trong regex để chọn hai job. |
| `api.prod` + `payments` | Hai nhánh regex `api.prod` (dấu chấm được escape) và `payments` | Dấu chấm trong tên job phải được xử lý như ký tự literal. |
| All, custom All rỗng | Ghép tất cả giá trị hiện có theo regex | Tập giá trị phụ thuộc query biến và refresh. |
| All, custom All = `.*` | `job=~".*"` | Có thể truy vấn rất rộng; phải kiểm soát chi phí. |

Ví dụ regex thực tế cần thấy trong Query Inspector:

~~~promql
http_requests_total{job=~"(checkout|payments)"}
~~~

**Lỗi 1 — dùng `=` thay cho `=~`** khi chọn hai service:

~~~promql
http_requests_total{job="${job}"}
~~~

Nếu Grafana nội suy thành chuỗi `(checkout|payments)` thì toán tử `=` tìm một nhãn có đúng chuỗi đó, thường không có. Sửa thành `job=~"${job:regex}"`, rồi xác nhận expression thực tế.

**Lỗi 2 — dùng `:raw` trong matcher regex:**

~~~promql
http_requests_total{job=~"${job:raw}"}
~~~

Multi-value có thể thành `checkout,payments` (dấu phẩy) thay vì hai nhánh regex. Giá trị chứa `.`, `+` hoặc `(` có thể làm matcher khớp sai. `:regex` là format thích hợp.

**Lỗi 3 — kết quả `rate()` khác khi đổi khoảng thời gian:** kiểm tra giá trị `$__rate_interval` đã được mở rộng, Min step, scrape interval thật, Max data points và độ rộng panel. Biểu thức có thể đúng về mặt nội suy nhưng cửa sổ tính tốc độ quá ngắn để có đủ mẫu. Thử xem counter thô và query `rate()` trong Explore với cùng khoảng thời gian.

Quy trình thực hành: chọn một job, Query Inspector → Query → kiểm tra `expr` tương ứng refId A; đổi sang hai job và refresh; thử `api.prod`; sau đó kiểm tra Data/Stats để biết số series và nhãn trả về, không chỉ nhìn đường đồ thị.

## 7. Ví dụ B — Loki: biến của stream label khác bộ lọc JSON

Giả sử logs có stream label `service_name="checkout"`, còn `level` nằm trong **nội dung** log JSON:

~~~json
{
  "service_name": "checkout",
  "level": "error",
  "message": "payment request timed out",
  "trace_id": "54c937245b294a43b054b808b90a2f21"
}
~~~

Tạo `service` (Multi-value) và `level` (Custom: `info,error`). Query hiển thị log:

~~~logql
{service_name=~"${service:regex}"} | json | level=~"${level:regex}"
~~~

Với `service = checkout, payments` và `level = error`, biểu thức kỳ vọng:

~~~logql
{service_name=~"(checkout|payments)"} | json | level=~"error"
~~~

`{service_name=~...}` chọn stream; `| json` trích các trường từ dòng log; `level=~...` lọc trên trường đã trích. Nếu `service_name` chỉ nằm trong JSON nhưng **không phải stream label**, selector ban đầu sẽ không khớp, bất kể phần nội suy có đúng. Kiểm tra nhãn stream thực tế trước khi sửa query.

Muốn đếm số log lỗi theo cửa sổ thời gian:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name=~"${service:regex}"}
    | json
    | level="error"
    [$__interval]
  )
)
~~~

Khi `$__interval` thay đổi theo time range/độ rộng panel, số log gộp tại mỗi mốc có thể thay đổi. Kiểm chứng cửa sổ thực tế trong request.

| Hiện tượng | Kiểm tra |
| --- | --- |
| LogQL báo syntax error khi chọn Multi | Query sau nội suy có regex/quote hợp lệ không? |
| Query thô có log, thêm `| json | level="error"` thì rỗng | Có parse được JSON và trường `level` đúng giá trị/case không? |
| Chọn All có kết quả quá rộng | Regex All thực tế là gì? Tập stream nhiều đến đâu? |
| Chọn `checkout` vẫn không có log | Label `service_name` có tồn tại trên stream không, time range có đúng không? |
| Log có `trace_id` nhưng không mở Tempo | Kiểm tra derived fields, trace ID, Tempo UID, time range và dữ liệu ingest. |

**Nội suy thành công không đồng nghĩa lọc đúng ngữ nghĩa.** Một chuỗi `error` nằm trong `message` không nhất thiết tương ứng `level="error"` ở trường JSON.

## 8. Ví dụ C — PostgreSQL: chuỗi SQL và nội suy nhiều giá trị

Giả sử database có bảng `request_events(occurred_at TIMESTAMPTZ, service TEXT, status_code INTEGER)`. Tạo biến `service` có thể chọn nhiều giá trị. Query đếm sự kiện mỗi phút:

~~~sql
SELECT
  $__timeGroupAlias(occurred_at, '1m'),
  COUNT(*) AS requests
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service IN (${service:sqlstring})
GROUP BY 1
ORDER BY 1 ASC;
~~~

Chọn `checkout` và `payments` sẽ tạo điều kiện:

~~~sql
AND service IN ('checkout','payments')
~~~

Với một value có dấu nháy đơn như `o'hare`, `:sqlstring` sẽ escape thành:

~~~sql
AND service IN ('o''hare')
~~~

**Không** dùng `service IN ('${service:sqlstring}')`; format này đã tự thêm nháy cho từng giá trị. **Không** dùng `:csv` nếu cột là chuỗi, bởi `IN (checkout,payments)` có thể bị hiểu thành tên cột. Và `:raw` không phải phương pháp an toàn cho SQL có biến do người dùng kiểm soát.

Để kiểm tra SQL ở mức đáng tin cậy:

1. Đọc lựa chọn biến và query sau nội suy trong Query Inspector.
2. Mở **Generated SQL** trong editor/plugin khi hỗ trợ, hoặc kiểm tra query thực thi ở database với quyền phù hợp, để biết các macro `$__timeGroupAlias` và `$__timeFilter` đã được mở rộng thế nào.
3. Kiểm tra `WHERE`, timestamp/timezone, khoảng thời gian và số hàng; chạy lại trên môi trường kiểm thử với role chỉ đọc nếu có quyền.
4. So sánh bảng dữ liệu thô với panel. Nếu SQL trả 100 rows mà panel báo No data, kiểm tra time field, query format và transformations.

**All trong SQL phải được thiết kế có chủ ý.** All mặc định có thể nội suy thành danh sách `IN ('a','b',...)`. Nhưng Custom all value = `.*` như trong Prometheus sẽ thành literal `'.*'`, không tự có nghĩa “mọi service” trong SQL. Nếu muốn All bỏ lọc, cần một cơ chế query/biến riêng đúng với data source, kèm kiểm tra quyền và hiệu năng. Không dùng chuỗi SQL động thiếu kiểm soát để mô phỏng All.

## 9. Ví dụ D — Tempo và liên kết logs/traces

Với một biến **service chỉ chọn một giá trị** và phiên bản Grafana/Tempo hỗ trợ template variables trong truy vấn đang dùng, một ví dụ TraceQL là:

~~~traceql
{ resource.service.name = "${service}" }
~~~

Khi chọn `checkout`, kỳ vọng:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Cần xác nhận trực tiếp truy vấn đã gửi, vì hỗ trợ TraceQL variable và cách escape có thể khác theo plugin/phiên bản. Nếu variable có ký tự nháy kép hoặc dùng Multi-value, phải thiết kế biểu thức tương ứng; không tùy tiện chèn `:raw`.

Query đã nội suy đúng vẫn có thể không có trace do **sampling, ingest delay, retention, service name hoặc time range**. Nếu dashboard có liên kết log → trace, hãy xác minh thêm `trace_id` từ log, UID Tempo, khoảng thời gian đích và quyền truy vấn. Đây là một chuỗi điều kiện khác với việc nội suy `service` vào TraceQL.

Thực hành: tìm một log Loki có `trace_id`, mở trực tiếp ID trong Tempo Explore, rồi so sánh với kết quả query theo `service`. Nếu ID mở được nhưng query theo service rỗng, điều tra cú pháp, nhãn tài nguyên, phạm vi thời gian và khả năng search trước khi kết luận trace không tồn tại.

## 10. Ma trận kiểm thử biến trên dashboard

Mỗi query panel cần được thử với các trạng thái biến mà người dùng thật có thể chọn:

| Trạng thái | Giá trị mẫu | Điều cần quan sát |
| --- | --- | --- |
| Single | `checkout` | Query có một value và lọc đúng. |
| Multi | `checkout`, `payments` | Regex alternation trong PromQL/LogQL; danh sách quoted literals trong SQL. |
| All mặc định | Chọn All, custom All để trống | Có đúng các option hiện có; không mặc định tương đương bỏ WHERE. |
| All tùy chỉnh | Custom All = `.*` | Ngữ pháp backend có hiểu sentinel này không? Query có quá rộng? |
| Ký tự regex | `api.prod`, `api+prod` | `:regex` escape đúng dấu `.`, `+`. |
| Dấu nháy SQL | `o'hare` | `:sqlstring` tạo `'o''hare'`. |
| Rỗng hoặc giá trị stale | Variable con mất giá trị sau đổi variable cha | Có truy vấn rỗng, sai hoặc lọc quá rộng không? |
| Giá trị từ URL | `var-service=payments` | Dropdown sau tải trang có thực sự chọn payments không? |
| Đổi time range | 15 phút → 24 giờ | `from`, `to`, `$__interval`, `$__rate_interval` và step thay đổi đúng. |
| Đổi data source | staging → prod | Request và UID thực sự tới nguồn mà người dùng được phép truy vấn. |

Với **chained variables**, đổi biến cha `namespace` có thể làm biến con `pod` giữ giá trị cũ không tồn tại. Kiểm tra dependency, refresh và cặp lựa chọn sau khi cập nhật; đừng chỉ xem query của biến cha.

Với **repeated panels**, các bản sao panel có thể được nội suy theo ngữ cảnh biến khác nhau. Hãy mở Query Inspector của bản sao đang kiểm tra; không chỉ xem panel mẫu trong editor.

## 11. Query đúng nhưng panel sai: kiểm tra transformations và expressions

Ví dụ query SQL đã nội suy đúng `service='checkout'` và trả:

~~~text
Time                     service     errors
2026-12-08T03:00:00Z     checkout    2
2026-12-08T03:01:00Z     checkout    4
~~~

Nếu panel áp dụng transformation **Filter data by values** với điều kiện `errors > 10`, bảng cuối sẽ **không có hàng**. Đây là vấn đề của transformation/điều kiện hiển thị, không phải lỗi nội suy.

Khi gặp hiện tượng này:

1. So sánh dữ liệu trong Query Inspector → **Data/JSON** với kết quả của panel.
2. Kiểm tra các refId **A, B, C**, query nào bị hide/disable, expression nào phụ thuộc refId nào.
3. Kiểm tra transformations như **Filter**, **Reduce**, **Join**, **Organize fields** và cách chúng tác động lên field Time, labels, dữ liệu NULL.
4. Xem panel type, unit, overrides, legend, threshold và data links.
5. So sánh với Explore có cùng data source và **absolute time range**; Explore có thể không mang các transformation của panel.

Một biểu đồ “No data” có thể do không có kết quả backend, mất dữ liệu khi join, type sai hoặc panel không hỗ trợ shape kết quả. Cần xác định đúng tầng trước khi chỉnh câu query.

## 12. Hiệu năng và phạm vi dữ liệu sau nội suy

Một query hợp lệ nhưng chọn All có thể truy vấn quá nhiều series:

~~~promql
sum by (instance) (
  rate(http_requests_total{job=~"${job:regex}"}[$__rate_interval])
)
~~~

Nếu `job = All` có hàng trăm dịch vụ, kết quả có thể rất lớn. Loki `{service_name=~".*"}` có thể quét nhiều stream; SQL `IN (...)` với nhiều giá trị tạo câu query dài và tốn tài nguyên. Trong Query Inspector, đối chiếu **Stats**, số series/rows, thời gian phản hồi, step, giới hạn dữ liệu và lỗi timeout/rate limit.

Không mở rộng time range hoặc chuyển sang `.*` như biện pháp mặc định để “chữa” No data. Trước tiên phải chứng minh phạm vi truy vấn có thật sự khớp với yêu cầu quan sát hay không. Biến dashboard không phải một lớp phân quyền; data source/backend cần kiểm soát truy cập.

## 13. Chẩn đoán theo dấu hiệu

~~~mermaid
flowchart TD
  A[Panel sai dữ liệu hoặc No data] --> B{Variable preview và selection hợp lệ?}
  B -- Không --> B1[Sửa options, dependency và refresh]
  B -- Có --> C{Query đã nội suy đúng?}
  C -- Không --> C1[Sửa tên biến, format và escaping]
  C -- Có --> D{Query hợp lệ với backend?}
  D -- Không --> D1[Sửa toán tử, quoting và macros]
  D -- Có --> E{Backend trả dữ liệu trong time range?}
  E -- Không --> E1[Kiểm tra labels, ingestion, retention và quyền]
  E -- Có --> F{Frames qua transformations còn dữ liệu?}
  F -- Không --> F1[Kiểm tra filters, joins và field types]
  F -- Có --> G[Kiểm tra visualization và lưu bằng chứng]
~~~

| Dấu hiệu | Nguyên nhân khả dĩ | Kiểm tra đầu tiên |
| --- | --- | --- |
| Single chạy, Multi rỗng | Dùng `=` thay cho `=~` hoặc quote sai | So sánh Query tab ở hai trạng thái. |
| `api.prod` lọc sai | Dấu chấm chưa escape trong regex | Thử `:regex`, xem expression. |
| SQL syntax error khi chọn nhiều values | Dùng `:csv` hoặc tự bọc nháy `:sqlstring` | Xem Generated SQL và mệnh đề `IN`. |
| Chọn All trả rất nhiều dữ liệu | Custom All hoặc regex quá rộng | Kiểm tra matcher thực, số series trong Stats. |
| Chained variable trả No data | Giá trị con stale | Refresh options của biến con, ghi cặp giá trị. |
| Query ở Explore có dữ liệu, panel rỗng | Transform/filter/refId/UID khác | So sánh raw frames và panel data. |
| `rate()` mất dữ liệu sau đổi range | Min step/scrape interval không phù hợp | Kiểm tra `$__rate_interval`, raw counter. |
| Link logs → traces không có kết quả | Sai ID, UID, range hoặc sampling | Mở trace ID trực tiếp bằng Tempo Explore. |
| Query Inspector chưa thấy SQL cuối | Backend/plugin mở rộng macro phía sau | Xem Generated SQL hoặc truy vấn thực thi có quyền. |
| Query đúng nhưng 403 | Quyền datasource/backend | Kiểm tra error, role, organization/tenant. |

## 14. Bài thực hành: sửa ba panel dùng cùng một biến

Bạn quản lý dashboard **Checkout Observability** với biến `service` có các lựa chọn `checkout`, `payments`, `api.prod`. Chọn `checkout` thì thấy dữ liệu; chọn hai giá trị thì Prometheus và Loki rỗng, còn PostgreSQL báo lỗi.

Ba query ban đầu:

~~~promql
sum(rate(http_requests_total{job="${service}"}[$__rate_interval]))
~~~

~~~logql
{service_name="${service}"}
~~~

~~~sql
SELECT $__timeGroupAlias(occurred_at, '1m'), COUNT(*) AS requests
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service IN ('${service:csv}')
GROUP BY 1 ORDER BY 1;
~~~

**Nhiệm vụ:** cố định absolute time range, thử Single/Multi/All, mở Query Inspector theo từng panel, ghi query thực tế, giải thích lỗi và sửa query.

Gợi ý sửa Prometheus:

~~~promql
sum by (job) (
  rate(http_requests_total{job=~"${service:regex}"}[$__rate_interval])
)
~~~

Gợi ý sửa Loki:

~~~logql
{service_name=~"${service:regex}"}
~~~

Gợi ý sửa PostgreSQL:

~~~sql
SELECT
  $__timeGroupAlias(occurred_at, '1m'),
  COUNT(*) AS requests
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service IN (${service:sqlstring})
GROUP BY 1
ORDER BY 1 ASC;
~~~

**Kiểm chứng bắt buộc:** sau sửa, thử `checkout` và `payments` đồng thời; thử `api.prod` và xác nhận regex escape dấu chấm; thử All với đúng cơ chế của từng nguồn. Trên tab Data/JSON hoặc Explore, xác nhận **tập kết quả thật**, không chỉ thấy query parse thành công. Nếu một nguồn không có dịch vụ `api.prod`, No data là kết quả hợp lý chứ không tự động chứng minh lỗi nội suy.

Mẫu báo cáo:

~~~text
Dashboard / panel / query refId:
Grafana và data source/plugin version:
Tài khoản / role / organization:
Data source UID:
Time range (absolute) / timezone:
Tên, loại và text/value của biến:
Single/Multi/All; custom All value:
Query trước nội suy:
Query sau nội suy quan sát được (hoặc chưa xác minh):
Macros sau mở rộng, nếu có thể xác minh:
Query result: số series/rows, labels, timestamps:
Error, status, response:
Transformations hoặc expressions ảnh hưởng:
Kết luận: INTERPOLATION / QUERY / DATA / PERMISSION / TRANSFORM / UNKNOWN
Cách sửa và phép thử xác nhận:
~~~

Không đưa token, cookie, header xác thực, định danh tenant nhạy cảm hoặc log khách hàng vào báo cáo chung.

## 15. Checklist trước khi lưu dashboard

- [ ] Xác định đúng dashboard UID, panel, query refId và data source UID.
- [ ] Kiểm tra text/value, refresh và dependency của các biến.
- [ ] Đã thử Single, Multi, All, giá trị đặc biệt, giá trị trống và lựa chọn từ URL.
- [ ] Dùng đúng `:regex` cho matcher regex và `:sqlstring` cho SQL literal; tránh `:raw` thiếu kiểm soát.
- [ ] Mở Query Inspector sau refresh, xác định **trường query được thực thi**, ghi rõ nếu chưa kiểm chứng được.
- [ ] Kiểm tra time range, `$__interval`, `$__rate_interval` và generated SQL khi liên quan.
- [ ] So sánh data frames thô với kết quả sau expressions/transformations.
- [ ] Phân biệt lỗi query với lỗi datasource, ingest, quyền, retention hoặc visualization.
- [ ] Đánh giá cardinality, hiệu năng và quyền khi chọn All hoặc khoảng thời gian dài.
- [ ] Ghi bằng chứng có thể tái hiện, đã ẩn thông tin nhạy cảm.

Một panel chỉ được xem là đã kiểm tra đầy đủ khi người học giải thích được **từ lựa chọn biến đến query sau nội suy, kết quả thực thi và dữ liệu hiển thị**. Đó là cơ sở để sử dụng panels, variables, transformations và liên kết metrics–logs–traces trong Grafana khi phân tích sự cố.

## 16. Nguồn tham khảo chính thức

- Grafana — Variable syntax và format options: https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/variable-syntax/
- Grafana — Variables, Multi-value và Include All: https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/
- Grafana — Panel inspector: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/
- Grafana — Explore Query Inspector: https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/
- Grafana — Prometheus template variables và `$__rate_interval`: https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/
- Grafana — PostgreSQL template variables: https://grafana.com/docs/grafana/latest/datasources/postgres/template-variables/
- Grafana — Query and transform data: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/
- Grafana — TraceQL: https://grafana.com/docs/tempo/latest/traceql/

Các trang `latest` dùng để đối chiếu. Trên mỗi hệ thống thực tế, cần kiểm tra **phiên bản Grafana và data source plugin** đang chạy trước khi áp dụng kết luận về giao diện hoặc hành vi nội suy.

