# Định dạng, escape và nội suy biến theo từng ngôn ngữ truy vấn trong Grafana

## 1. Vì sao biến dashboard không thể thay thế như một chuỗi thông thường?

**Dashboard variables** cho phép người xem đổi `service`, `environment`, `cluster` hoặc `namespace` mà không phải sửa query từng panel. Tuy nhiên, một lựa chọn như `checkout` có thể được dùng ở nhiều ngữ cảnh cú pháp khác nhau: giá trị nhãn trong PromQL, selector của LogQL, thuộc tính của TraceQL, danh sách chuỗi trong SQL, biểu thức Lucene hoặc một tham số URL. **Cùng một giá trị không thể được chèn an toàn và chính xác bằng cùng một định dạng ở mọi nơi.**

Bài học thuộc chương **Biến dashboard** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Trong môi trường Grafana truy vấn và trực quan hóa **metrics, logs, traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích, người học dùng biến trong Explore, panels, transformations, data links, phân quyền và provisioning để phân tích sự cố. Kỹ năng ở đây là hiểu rõ **định dạng, escape và nội suy biến theo từng ngôn ngữ truy vấn**, không chỉ làm dropdown hiển thị đúng.

Sau bài này, người học có thể:

1. Phân biệt **giá trị của biến**, **nhãn hiển thị** và **chuỗi cuối cùng được nội suy vào query**.
2. Sử dụng `$var`, `${var}` và `${var:format}` trong ngữ cảnh đúng.
3. Chọn formatter phù hợp cho **PromQL, LogQL, TraceQL, SQL, Lucene** và đường dẫn URL; nhận biết các giới hạn tùy datasource/plugin.
4. Giải thích vì sao **Multi-value**, **Include All**, dấu nháy, regex và ký tự đặc biệt có thể làm query sai.
5. Kiểm tra truy vấn sau nội suy bằng Grafana Explore/Panel editor/Query inspector; phân biệt `No data`, lỗi cú pháp và lỗi phạm vi.
6. Tránh dùng nội suy biến như một cơ chế chống SQL injection, phân quyền tenant hoặc bảo mật dữ liệu.

> **Quy tắc cốt lõi:** Hãy xác định **biến đang nằm trong loại biểu thức nào** (string literal, regex, danh sách SQL, tham số URL, tên định danh...). Sau đó chọn **formatter tương ứng**, kiểm tra query thực sự được gửi và xác nhận kết quả. Một query chạy thành công chưa chắc đã lọc đúng dữ liệu.

## 2. Nội suy biến diễn ra ở đâu?

Grafana quản lý giá trị người xem chọn trong dashboard variable; khi panel chạy query hoặc tạo liên kết, Grafana/plugin **nội suy** biểu thức biến thành chuỗi phù hợp với truy vấn được tạo. Khả năng hỗ trợ và quy tắc escape phụ thuộc **data source plugin**, loại biến, phiên bản và định dạng được chọn.

```mermaid
flowchart LR
    S[Dropdown<br/>service: checkout, catalog]
    V[Biến dashboard<br/>value / text / multi-value]
    F[Formatter theo ngữ cảnh<br/>regex / sqlstring / lucene ...]
    Q[Query sau nội suy<br/>PromQL / LogQL / SQL / TraceQL]
    D[Backend trả dữ liệu<br/>theo nhãn, thời gian, quyền]
    P[Panel / Explore<br/>hiển thị kết quả]
    S --> V --> F --> Q --> D --> P
```

Ví dụ dashboard có biến `service` nhận hai giá trị `checkout` và `catalog`:

| Ngữ cảnh cần dùng | Ý tưởng nội suy | Ý nghĩa |
|---|---|---|
| Prometheus label **regex** | `service=~"checkout\|catalog"` (hoặc biểu thức nhóm tương đương) | Chọn một trong hai service |
| SQL `IN (...)` | `service IN ('checkout','catalog')` | Chọn nhiều chuỗi SQL |
| URL dashboard | `var-service=checkout&var-service=catalog` | Truyền hai lựa chọn qua query parameters |
| Tên hiển thị | `checkout + catalog` hoặc nhãn giao diện tùy cách hiển thị | Chỉ để đọc, **không** nên chèn làm selector |

Các dòng trên là **biểu diễn ý tưởng**, không phải một formatter mặc định bảo đảm trả đúng cùng một chuỗi trên mọi plugin. Query builder và phiên bản Grafana có thể thêm dấu ngoặc, escape hoặc chuyển cách truyền. Quy trình đúng là **kiểm tra chuỗi sau nội suy thực tế**.

## 3. Cú pháp tham chiếu và khái niệm formatter

### 3.1. Ba cách thường gặp

```text
$service
${service}
${service:regex}
```

- `$service`: dạng ngắn, thuận tiện nếu ký tự bên cạnh không gây mơ hồ.
- `${service}`: dạng có dấu ngoặc nhọn, nên dùng khi ghép với ký tự khác hoặc để người đọc dễ thấy điểm kết thúc tên biến.
- `${service:format}`: yêu cầu Grafana áp dụng **kiểu định dạng cụ thể** trước khi thay thế.

Ví dụ, nếu cần viết tên có hậu tố `_requests_total`, `${metric}_requests_total` rõ ràng hơn `$metric_requests_total` (có thể bị hiểu là **tên một biến khác**).

Biểu thức kiểu `[[service]]` có thể gặp ở dashboard cũ, nhưng không nên chọn cho nội dung mới nếu không có lý do tương thích phiên bản. Hãy ưu tiên cách tham chiếu có ngoặc nhọn, đặc biệt khi cần formatter.

### 3.2. Text hiển thị khác value dùng trong query

Một biến có thể có **text** và **value** khác nhau, ví dụ:

| Text trong dropdown | Value thực dùng để lọc |
|---|---|
| Checkout API | `checkout` |
| Product Catalog | `catalog` |
| Payments (prod) | `payment` |

Trong title có thể dùng `${service:text}` để hiển thị nhãn dễ đọc; trong query thường cần **value** mà backend biết (như `checkout`), không phải “Checkout API”. Nếu Multi-value bật, biểu diễn text của nhiều lựa chọn có thể được nối theo quy tắc formatter; **không** xem nó là regex hay danh sách SQL hợp lệ.

### 3.3. Các formatter đáng biết

| Formatter | Mục đích | Ví dụ ngữ cảnh |
|---|---|---|
| `:regex` | Escape ký tự có nghĩa đặc biệt trong regex và biểu diễn nhiều giá trị theo regex | `label=~"${service:regex}"` |
| `:sqlstring` | Định dạng các chuỗi thành **SQL string literals**, escape dấu nháy đơn bằng quy tắc SQL | `IN (${service:sqlstring})` |
| `:singlequote` | Bao chuỗi trong nháy đơn, với quy tắc escape riêng | Chỉ dùng khi cú pháp nguồn phù hợp; không mặc nhiên thay `:sqlstring` |
| `:doublequote` | Bao chuỗi trong nháy kép theo định dạng Grafana | Nguồn cần nháy kép; kiểm tra chính xác cú pháp |
| `:csv` | Nối các values bằng dấu phẩy **không tự tạo SQL string literals** | Giá trị số đã được ràng buộc hoặc ngữ cảnh cần CSV |
| `:raw` | Bỏ quy tắc escape/format đặc thù của data source | Chỉ với nội dung được kiểm soát và cú pháp hiểu rõ |
| `:lucene` | Định dạng danh sách giá trị trong ngữ cảnh Lucene query | Elasticsearch/OpenSearch ở query mode phù hợp |
| `:glob` | Định dạng danh sách dạng glob nếu nguồn hỗ trợ | Các data source hỗ trợ glob |
| `:pipe` | Nối nhiều giá trị bằng ký tự `\|` | Chỉ nơi biểu thức thực sự cần cách nối này |
| `:text` | Lấy nhãn hiển thị của lựa chọn | Tiêu đề, description; không thay cho value lọc |
| `:percentencode` | Percent-encode để chèn value vào thành phần URL khi thích hợp | Data links/URL có ngữ cảnh tương ứng |
| `:queryparam` | Sinh các tham số truy vấn `var-...` cho dashboard variable | Liên kết giữa các dashboard |

**Không phải mọi plugin đều hỗ trợ cùng cú pháp hoặc mọi formatter trong mọi ngữ cảnh.** Chỉ dùng một modifier khi biết hậu quả, và xác nhận chuỗi nội suy trong phiên bản đang triển khai. Formatter không tự thay loại dữ liệu ở backend, không kiểm tra quyền và không bảo đảm query hợp lệ nếu đặt ở vị trí cú pháp sai.

## 4. Ba loại escape thường bị đánh đồng

### 4.1. Escape cho **regex**

Trong regex, ký tự như `.`, `*`, `+`, `?`, `(`, `[`, `\|` có nghĩa đặc biệt. Nếu một service thực sự tên `api.v2`, regex thô `api.v2` có thể khớp các tên khác vì dấu chấm mang nghĩa “ký tự bất kỳ”.

Với formatter `:regex`, dấu chấm của **giá trị** thường được escape thành dạng `api\.v2` để so theo ký tự thật. Khi Multi-value chọn `api.v2` và `checkout`, formatter cần tạo biểu thức thay thế hai giá trị (có thể thêm nhóm), thay vì nối `api.v2,checkout` rồi dùng trong toán tử regex.

### 4.2. Escape cho **string literal của ngôn ngữ truy vấn**

Một giá trị `O'Reilly` cần trở thành một **SQL string literal** có dấu nháy đơn được escape đúng:

```sql
WHERE customer_name IN ('O''Reilly', 'Acme')
```

Nhưng PromQL, LogQL và TraceQL có quy tắc **string literals** khác SQL. Escape regex **không tự đồng nghĩa** escape dấu nháy hoặc backslash của string chứa regex. Ví dụ đặt regex vào trong `"..."` có nghĩa có **hai lớp ngữ pháp**:

1. Tạo regex đúng ý nghĩa.
2. Đưa regex đó vào string literal hợp lệ của ngôn ngữ truy vấn.

Nếu biến có thể chứa `"`, `\` hoặc ký tự xuống dòng, **phải kiểm tra việc plugin đã escape cả hai lớp hay chưa**. Một formatter regex không phải lời hứa rằng mọi chuỗi bất kỳ đều an toàn khi nội suy vào mọi vị trí.

### 4.3. Encode cho **URL**

Dấu cách, `&`, `?`, `#`, dấu `=` hoặc Unicode có thể làm sai cấu trúc URL nếu giá trị được ghép trực tiếp. URL percent-encoding là công việc **khác** escape regex và SQL; `${service:percentencode}` hay `${service:queryparam}` cần được dùng đúng ngữ cảnh.

**Không dùng `:raw` để “sửa” tất cả lỗi escape.** Raw có thể khiến ví dụ đơn giản chạy nhưng làm biến chứa ký tự đặc biệt thay đổi ý nghĩa truy vấn hoặc gây rủi ro injection.

## 5. Cấu hình biến trước khi viết query

Trong Dashboard settings → Variables (tên menu tùy phiên bản), người học thường tạo **Query variable**, **Custom variable**, **Text box variable**, **Constant variable**, **Data source variable** hoặc kiểu khác. Bài này tập trung vào nội suy các **giá trị** vào query.

Ví dụ tạo `service` có danh sách giá trị từ Prometheus, nếu plugin hỗ trợ kiểu variable query tương ứng:

```text
Name:      service
Type:      Query
Data source: Prometheus-prod
Query:     label_values(http_requests_total, service)
Multi-value: enabled
Include All: enabled (kiểm tra cách All được mở rộng)
```

`label_values(...)` trong khối trên là **cú pháp truy vấn biến của Grafana/Prometheus plugin ở chế độ hỗ trợ**, không phải một biểu thức PromQL dùng trực tiếp trong panel. Chức năng Editor, loại truy vấn biến hoặc endpoint/API phụ thuộc phiên bản plugin.

### 5.1. Multi-value làm thay đổi yêu cầu cú pháp

Với biến chỉ có **một lựa chọn**, selector `service="checkout"` là câu hỏi đơn giản. Nhưng khi cho phép **nhiều lựa chọn**, một placeholder có thể mở rộng thành:

- **Regex alternatives** cho toán tử `=~` trong PromQL/LogQL.
- **Danh sách SQL literals** cho toán tử `IN (...)`.
- **Lucene OR expression** cho chế độ query Lucene.
- **Nhiều tham số URL** để truyền lựa chọn cho dashboard khác.

Do đó **bật Multi-value là thay đổi ngữ nghĩa**; cần kiểm tra lại mọi query/panel đang dùng biến, không chỉ dropdown.

### 5.2. Include All không phải một giá trị thật trong dữ liệu

Với `Include All`, Grafana có thể mở rộng lựa chọn All thành **tất cả các lựa chọn đang có** hoặc dùng **Custom all value** nếu đã cấu hình. Một custom all value như `.*` phù hợp với **regex label matcher** (có giới hạn), nhưng **không phù hợp** nếu chèn vào SQL `IN (' .* ')` hoặc toán tử equality `service=".*"`.

Không dùng một custom all value toàn cục rồi giả định chạy được cho cả Prometheus, Loki, SQL và TraceQL. Nếu dashboard có nhiều nguồn và cách lọc khác nhau, hãy thiết kế biến/câu query tương ứng, hoặc dùng cách giải quyết All của plugin đó được kiểm thử.

**Lưu ý:** Custom all value trong Grafana có thể **không được auto-escape**, tùy cơ chế nội suy. Điều này đặc biệt đáng lưu ý khi dùng `:regex` hoặc chèn vào một biểu thức có dấu nháy. Chỉ đặt một chuỗi do nhóm kiểm soát và kiểm tra query sau nội suy.

### 5.3. Chained variables và giá trị phụ thuộc

Ví dụ `environment` → `cluster` → `namespace` → `service`:

1. Lựa chọn `environment=prod` giới hạn danh sách cluster.
2. Chọn cluster giới hạn namespace.
3. Namespace giới hạn service.
4. Khi đổi biến cấp trên, lựa chọn cấp dưới phải được refresh hoặc kiểm tra còn hợp lệ.

Nếu dropdown service không còn giá trị nhưng panel đang giữ query cũ, người xem có thể gặp `No data` dù telemetry vẫn tồn tại. Hãy chọn **refresh policy** phù hợp với nguồn và nhu cầu, và kiểm tra query của từng biến. Chained variables không thay cho access control: một người dùng không được phép xem tenant khác vẫn phải bị backend chặn dù thay query parameter.

## 6. Prometheus / PromQL: equality cho một giá trị, regex cho nhiều giá trị

Giả sử Prometheus có counter `http_requests_total` và các labels `environment`, `service`, `status`. Đây là **ví dụ cần xác nhận trong Explore** trước khi áp production.

### 6.1. Trường hợp chỉ chọn một service

```promql
sum(
  rate(
    http_requests_total{
      environment="${environment}",
      service="${service}"
    }[$__rate_interval]
  )
)
```

`=` là **label equality matcher**; nó có nghĩa khi biến chỉ có **một value** và chuỗi sau nội suy là **PromQL string literal hợp lệ**. Nếu tên service có dấu nháy/backslash hoặc text variable được nhập tùy ý, cần kiểm tra escape theo PromQL; không cho rằng dấu nháy có sẵn tự bảo vệ mọi trường hợp.

### 6.2. Trường hợp service chọn nhiều giá trị

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="${environment}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Điểm cần hiểu:

- `=~` là **regex label matcher**, phù hợp dạng regex alternatives.
- `:regex` giúp xử lý ký tự đặc biệt trong **giá trị** và nhiều lựa chọn.
- `sum by (service)` **giữ nhãn service** để tách đường; `sum(...)` thu về một tổng.
- `$__rate_interval` là biến/hỗ trợ nội bộ của Grafana cho Prometheus để lựa chọn cửa sổ `rate()`, **khác** biến `service` do người dùng tạo.

Nếu Multi-value chọn `checkout` và `catalog`, cách nội suy phải giữ đúng ý nghĩa “một trong hai”. Đừng thay `=~` bằng `=` trong khi vẫn cho Multi-value, vì chuỗi regex alternatives khi đó trở thành **một giá trị literal không tồn tại**.

### 6.3. Kiểm thử tên có dấu chấm và ký tự đặc biệt

Giả sử có hai service là `api.v2` và `apixv2`. Với query:

```promql
up{service=~"${service:regex}"}
```

Nếu chọn `api.v2`, cần bảo đảm biểu thức nội suy **khớp đúng tên có dấu chấm**, không biến thành regex tìm cả `apixv2`. Dùng `:regex` và quan sát query được gửi. Nếu có ký tự thuộc cả quy tắc string literal và regex, kiểm thử thêm thay vì đoán chuỗi escape sẽ đúng.

### 6.4. Include All trong PromQL

Nếu custom All value là `.*`, query:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

có thể khớp nhiều giá trị nhãn khi biến All được nội suy thành regex phù hợp. **Không đổi matcher thành `=`**: `service=".*"` tìm label có giá trị literal `.*`. Ngoài ra, một matcher quá rộng có thể tăng cardinality/cost, kéo dữ liệu từ các service không định xem hoặc không có nhãn tùy biểu thức; nên giới hạn thêm `environment`, `cluster` hoặc nguồn dữ liệu.

## 7. Loki / LogQL: label regex khác lọc nội dung log

Loki có **stream selectors** và các **pipeline filters**. Cùng một biến có thể xuất hiện ở hai ngữ cảnh không giống nhau.

### 7.1. Chọn service/namespace bằng stream labels

```logql
{environment="${environment}", service=~"${service:regex}"}
```

Nếu biến Multi-value được chọn, `=~` cùng `:regex` thường là lựa chọn thích hợp cho **stream label matcher**. Cần xác minh `environment` và `service` thực sự là Loki stream labels; chúng có thể khác tên label tương ứng trong Prometheus.

Muốn có **tốc độ dòng log timeout** theo service:

```logql
sum by (service) (
  rate(
    {environment="${environment}", service=~"${service:regex}"}
      |= "timeout"
    [5m]
  )
)
```

Đầu ra là **log lines/second**, không phải HTTP requests/second hoặc 5xx ratio. Chỉ dùng tên/threshold đúng đơn vị; việc dùng cùng service variable trên nhiều panel không khiến các tín hiệu trở thành cùng đại lượng.

### 7.2. Tìm trong nội dung log không giống chọn label

`|= "timeout"` tìm chuỗi literal trong nội dung log; `|~ "pattern"` diễn giải pattern dưới dạng regex. Nếu thêm biến `term`:

```logql
{environment="prod", service="checkout"} |= "${term}"
```

thì `term` nằm trong **LogQL quoted string**. Nếu giá trị chứa dấu nháy `"` hoặc backslash, phép nội suy thông thường **có thể làm query sai**, tùy plugin và formatter. Ngược lại, đưa một term literal như `a.b` vào `|~` có thể khiến dấu `.` mang nghĩa regex.

**Cách thực hành an toàn hơn:** giới hạn input thành lựa chọn có giá trị được nhóm kiểm soát, tránh ghép arbitrary text vào query; nếu cần hỗ trợ free text, xác nhận chính xác cách escape **cho cả chuỗi LogQL lẫn regex** trong plugin/version đang dùng. Không giả định `:regex` đã escape mọi ký tự của LogQL string literal.

### 7.3. JSON parse và label filter

```logql
{environment="${environment}", service=~"${service:regex}"}
  | json
  | level="error"
```

Trong ví dụ, `service` và `environment` là **stream labels**, còn `level` là field **được trích từ JSON**. Nếu thực tế `level` đã là stream label hoặc JSON không có key đó, phải sửa query. Đặt biến vào stream selector và đặt vào pipeline filter có thể dẫn đến cú pháp/semantics khác nhau; kiểm tra dữ liệu gốc trước khi đặt template.

## 8. Tempo / TraceQL: chú ý hỗ trợ templating và kiểu thuộc tính

Một biểu thức TraceQL có thể lọc theo resource attribute:

```traceql
{ resource.service.name = "checkout" }
```

Nếu **Tempo data source/plugin và chế độ truy vấn** của phiên bản đang dùng hỗ trợ nội suy biến trong TraceQL, một ví dụ cho **single-value** là:

```traceql
{ resource.service.name = "${service}" }
```

Với **Multi-value**, khi TraceQL và plugin hỗ trợ phép so khớp regex trên thuộc tính string, có thể kiểm thử cách viết:

```traceql
{ resource.service.name =~ "${service:regex}" }
```

**Không áp dụng máy móc**: phải xác minh tính năng template của bản Grafana/Tempo, cú pháp TraceQL, kiểu thuộc tính và chuỗi query sau nội suy. Tên `resource.service.name` là ví dụ của resource attribute có tên được instrument đúng; nếu dữ liệu dùng field khác, phải lọc bằng field thật. Regex interpolation vào chuỗi có dấu nháy cần xét lớp string-escaping như ở mục 4.

Khi truy vấn trace ID cụ thể, ID là **định danh một trace**, không phải regex danh sách service. Hãy dùng thao tác truy xuất trace ID của plugin thay vì đưa nhiều ID vào `resource.service.name`.

**Giới hạn dữ liệu:** trace có thể thiếu do sampling, retention hoặc mất context. Chọn biến đúng không chứng minh mọi request đã được lưu; câu hỏi về p95 toàn hệ thống thường cần histogram metrics đã instrument hoặc metrics sinh từ spans với population được kiểm chứng.

## 9. SQL: dùng literal list đúng dialect, không chèn CSV thô

SQL có quy tắc **nháy chuỗi** riêng. Với PostgreSQL datasource trong Grafana, một truy vấn mẫu:

```sql
SELECT
  service,
  COUNT(*) AS error_events
FROM http_error_events
WHERE $__timeFilter(created_at)
  AND environment = ${environment:sqlstring}
  AND service IN (${service:sqlstring})
GROUP BY service
ORDER BY error_events DESC;
```

Trong ví dụ:

- `$__timeFilter(created_at)` là **Grafana SQL macro** đưa From/To vào query, không phải biến dropdown.
- `${environment:sqlstring}` sinh **SQL string literal** cho một lựa chọn; không bọc thêm dấu `'` bên ngoài nếu formatter đã sinh cả dấu nháy.
- `${service:sqlstring}` sinh chuỗi literal phù hợp cho danh sách trong `IN (...)`; thích hợp khi biến có nhiều lựa chọn.
- Tên bảng, field và schema là giả định; SQL ở đây thuộc họ **PostgreSQL**, các datasource SQL khác có khác biệt cú pháp.

### 9.1. Dấu nháy đơn trong dữ liệu

Nếu hai giá trị `O'Reilly` và `Acme` được chọn, biểu thức SQL an toàn về mặt **cú pháp literal** là:

```sql
WHERE customer_name IN ('O''Reilly', 'Acme')
```

`:sqlstring` là formatter được thiết kế cho kiểu escape dấu nháy đơn trong SQL string literal. Đừng thay bằng `:csv` rồi ghép thành `IN (O'Reilly,Acme)`; nó sai cú pháp và không an toàn. `:singlequote` có cơ chế escape khác và **không phải lựa chọn tương đương phổ quát** cho mọi SQL dialect.

### 9.2. Tên định danh SQL khác giá trị SQL

Biến `service` trong `WHERE service IN (...)` là **giá trị**. Biến đại diện **tên bảng, tên cột, ORDER BY expression hoặc cả một mảnh WHERE** nằm ở ngữ cảnh hoàn toàn khác: string escaping không biến chuỗi đó thành identifier hợp lệ.

**Không cho người xem nhập tự do tên bảng/cột hoặc SQL fragment qua `:raw`.** Khi cần lựa chọn cột, nên ràng buộc bằng danh sách cố định do nhóm quản lý, mapping giá trị được backend xác minh, và quyền tài khoản truy vấn **chỉ đọc/ít quyền nhất**. SQL macro/variable interpolation không thay được tham số hóa query tại tầng ứng dụng khi môi trường có hỗ trợ.

### 9.3. Multi-value và Include All với SQL

- Với nhiều giá trị như `checkout`, `catalog`, dùng `IN (${service:sqlstring})` khi datasource hỗ trợ.
- Nếu biến là **số** và muốn `IN (1,2,3)`, việc dùng `:csv` chỉ nên cân nhắc cho các giá trị đã được ràng buộc/kiểm tra kiểu; đây **không phải** biện pháp phòng injection.
- Custom All value `.*` dùng cho PromQL regex **không thể** chèn vào SQL `IN (' .* ')` để có nghĩa “mọi service”.
- Nếu All mặc định mở rộng thành mọi giá trị, danh sách SQL có thể rất dài, chậm hoặc bỏ sót service mới chưa nằm trong dropdown. Cần xác minh cơ chế All của biến và thiết kế điều kiện phù hợp với backend.
- Nếu người dùng chọn **không có giá trị**, cú pháp `IN ()` thường không hợp lệ; cần dự kiến trạng thái empty và kiểm tra behavior.

Đừng sửa tình huống All bằng `OR 1=1` nối từ một biến không kiểm soát. Muốn bỏ điều kiện khi All được chọn, hãy thiết kế logic query/biến rõ, ràng buộc theo phiên bản/plugin và kiểm tra quyền truy vấn.

## 10. Lucene, Flux và các ngôn ngữ khác: mỗi ngữ cảnh một quy tắc

### 10.1. Elasticsearch/OpenSearch khi sử dụng Lucene query syntax

Nếu plugin dùng chế độ **Lucene query**, giá trị nhiều lựa chọn có thể được định dạng qua `:lucene`, ví dụ ý tưởng:

```text
service.keyword:${service:lucene}
```

Các biểu thức Lucene thường dùng cú pháp AND/OR, dấu ngoặc và escape ký tự riêng; formatter `:lucene` phục vụ ngữ cảnh đó. **Không lấy `:regex` của PromQL hoặc `:sqlstring` của SQL gắn vào Lucene query** rồi mong cùng kết quả. Nếu plugin dùng **KQL, JSON DSL hoặc một query mode khác**, cú pháp và formatter thích hợp có thể khác; kiểm tra chế độ thực tế.

### 10.2. InfluxDB Flux hoặc nguồn có string literal riêng

Trong Flux, một điều kiện dựa trên tag string có thể có dạng minh họa:

```flux
from(bucket: "metrics")
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r._measurement == "http")
  |> filter(fn: (r) => r.service == "${service}")
```

Đây là **ví dụ single-value có dữ liệu do nhóm kiểm soát**, không phải lời hứa rằng mọi phiên bản plugin Flux đều nội suy giống nhau. Trong Flux, regex literal và chuỗi nháy kép có escape khác nhau; một biến đa giá trị không thể chỉ chèn `a,b` vào toán tử `==`. Nếu dùng regex match operator, hãy kiểm chứng cú pháp, escape của dấu `/`, dấu nháy và giá trị All phù hợp ngữ pháp Flux.

### 10.3. Data source JSON/API hoặc plugin cộng đồng

Một số plugin dùng JSON, HTTP path/query parameters, GraphQL hoặc ngôn ngữ riêng. **Không suy rằng một formatter Grafana luôn đảm bảo JSON escaping hoặc URL encoding mọi vị trí.** Ví dụ, nội suy một giá trị vào `"query": "${service}"` phải hợp lệ theo JSON string, còn nội suy vào URL path cần encode theo URL path segment.

Tài liệu và Query inspector của **chính plugin đang dùng** mới cho biết kiểu biến, formatter và quy tắc quote/escape cần áp dụng. Nếu chưa có cơ chế an toàn và được kiểm thử, tránh text input tự do ở các vị trí có thể thay đổi cấu trúc request.

## 11. URL và data links: nội suy query khác truyền lựa chọn

Khi từ panel metrics chuyển sang dashboard logs hoặc traces, cần giữ **service, environment và time range**. Giá trị đưa vào **URL** không được encode theo quy tắc SQL/PromQL.

### 11.1. Truyền một hoặc nhiều lựa chọn

Trong Grafana, một liên kết dashboard thường có dạng tham số:

```text
/d/target-dashboard/overview?var-service=checkout&var-environment=prod
```

Nếu Multi-value, có thể có các tham số cùng tên:

```text
/d/target-dashboard/overview?var-service=checkout&var-service=catalog
```

Formatter `${service:queryparam}` được thiết kế để sinh tham số kiểu `var-service=...`, kể cả trường hợp nhiều lựa chọn khi được hỗ trợ. **Không bọc nó thêm vào `var-service=${service:queryparam}`**, vì sẽ làm lặp key. Khi tạo link bằng UI, nên ưu tiên tùy chọn chuyển **current variables/time range** được Grafana hỗ trợ và thử link thật thay vì dựng chuỗi bằng tay.

### 11.2. Percent-encoding khác escape regex

Giá trị như `checkout & payment` chứa khoảng trắng và `&`. Trong URL, `&` phân cách hai tham số; nếu ghép nguyên giá trị, URL sẽ bị hiểu sai. Dùng `:percentencode` khi đặt **giá trị** vào đúng thành phần URL, hoặc `:queryparam` khi cần nguyên cặp key/value. Không dùng `:regex` hoặc `:sqlstring` để encode URL.

### 11.3. Truyền biến không đủ để giữ ngữ cảnh sự cố

Ngay cả link truyền đúng service cũng có thể mở **Last 1 hour** thay vì đoạn chứa sự cố hôm trước. Khi tạo data link, kiểm tra:

- From/To (khi báo cáo sự cố nên giữ khoảng **absolute**), timezone và khả năng truyền time range của Grafana.
- Tên variable ở dashboard đích: `var-service` phải khớp biến `service` đích.
- Nhãn `service` trên Loki có thể khác `service_name` của trace resource; cần ánh xạ đúng.
- Quyền data source/backend/tenant: link không cấp thêm quyền truy cập cho người nhận.
- Không đưa tokens, secrets, PII vào URL, legend hoặc query parameters.

## 12. Các biến thời gian của Grafana không giống biến dropdown

Grafana có nhiều **built-in global variables và macros**. Một số thường gặp:

| Biểu thức | Bối cảnh | Điều cần nhớ |
|---|---|---|
| `$__interval`, `$__interval_ms` | Bước nhóm/thời gian do Grafana suy ra | Phụ thuộc time range, độ phân giải và cấu hình panel |
| `$__range`, `$__range_s`, `$__range_ms` | Độ dài phạm vi hiển thị | Không phải đồng nghĩa cửa sổ phù hợp cho mọi `rate()` |
| `$__rate_interval` | Hỗ trợ Prometheus `rate()` | Phụ thuộc scrape/resolution; không dùng như một SQL macro chung |
| `$__from`, `$__to` | Mốc thời gian dashboard, có định dạng theo hỗ trợ | Không phải chuỗi ngày đã tự đổi timezone trong mọi ngữ cảnh |
| `$__timeFilter(column)` | Macro của plugin SQL hỗ trợ | Cú pháp phụ thuộc SQL data source |

Các biến/macro này khác `${service:regex}` vì chúng được Grafana tính từ **thời gian/trạng thái query**, không phải tùy chọn người xem chọn ở một dropdown dịch vụ. Không cần nhét chúng trong dấu nháy nếu query cần numeric duration, và phải kiểm tra cách plugin thay thế khi đã đặt trong chuỗi literal.

Ví dụ Prometheus:

```promql
sum(rate(http_requests_total{service=~"${service:regex}"}[$__rate_interval]))
```

Ví dụ SQL:

```sql
SELECT service, COUNT(*) AS n
FROM http_error_events
WHERE $__timeFilter(created_at)
  AND service IN (${service:sqlstring})
GROUP BY service;
```

**Không copy macro của plugin này sang ngôn ngữ kia** và mặc nhiên cho rằng backend có cùng cú pháp.

## 13. Chẩn đoán lỗi nội suy theo lớp

### 13.1. Khi query trả No data

Đi theo thứ tự:

1. Chạy query **hard-coded một giá trị đã biết tồn tại** trong Explore (ví dụ service=checkout).
2. Kiểm tra data source, tenant, time range và quyền.
3. Xác minh variable đang có **value** đúng; nếu dùng text/value khác nhau thì đừng nhầm với text.
4. Xem query **sau khi nội suy** bằng Query inspector, panel query editor hoặc cơ chế debug plugin hỗ trợ.
5. Nếu multi-value, kiểm tra toán tử: `=` thay vì `=~`, hay SQL `=` thay vì `IN`?
6. Nếu Include All, kiểm tra chuỗi được mở rộng: danh sách, `.*` hay một giá trị literal “All”?
7. Nếu giá trị có dấu chấm, dấu nháy hoặc backslash, kiểm tra từng lớp escape theo đúng ngôn ngữ.

`No data` có thể do selector lọc sai, nhưng cũng có thể do **metric chưa phát, log chưa ingest, trace bị sampling hoặc dữ liệu quá retention**. Đừng quy mọi hiện tượng thiếu dữ liệu thành lỗi formatter.

### 13.2. Khi query bị lỗi cú pháp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng sửa |
|---|---|---|
| PromQL matcher có `service="(a\|b)"` | Multi-value lại dùng **equality** | Dùng regex matcher `=~` và định dạng đúng |
| Regex khớp cả `apixv2` khi chỉ chọn `api.v2` | Dấu chấm không được escape | Dùng `:regex` và xem query đã nội suy |
| SQL báo lỗi gần `IN (checkout,catalog)` | Chuỗi không được quote | Dùng `IN (${service:sqlstring})` |
| SQL lỗi gần dấu nháy tên người dùng | Escape literal sai | Xem SQL string formatter, dùng ràng buộc/parameterization nếu khả dụng |
| Loki báo parse error ở dấu `"` | Giá trị chứa nháy không được escape đúng LogQL string | Dùng giá trị được kiểm soát, xem query thực gửi |
| TraceQL trả No data khi Multi-value | Dùng equality với danh sách hoặc plugin không hỗ trợ biến tại vị trí đó | Thử single-value trước, xác minh TraceQL và formatter |
| SQL All chỉ trả một service tên `.*` | Copy custom All regex sang SQL literal | Thiết kế All riêng cho SQL |
| URL nhận nửa giá trị `checkout & payment` | Chưa URL-encode ký tự `&` | Dùng formatter URL phù hợp |
| Panel chỉ có lỗi khi đổi namespace | Chained variable chưa refresh hoặc nhãn khác | Kiểm tra dependency/refresh và labels thật |
| Query quá nặng khi All | Mở rộng tất cả giá trị/cardinality cao | Giới hạn scope, top N, tối ưu query và refresh |

### 13.3. Kiểm tra từ giá trị đến chuỗi query cuối

```mermaid
flowchart TD
    A[Panel lỗi hoặc No data]
    B{Hard-coded query<br/>có dữ liệu đúng?}
    C[Kiểm tra nguồn, thời gian,<br/>permissions và telemetry]
    D[Kiểm tra value/text,<br/>single/multi/All]
    E{Nội suy phù hợp ngôn ngữ<br/>và toán tử?}
    F[Chọn regex/sqlstring/lucene,<br/>đổi matcher hoặc cú pháp]
    G{Có ký tự đặc biệt<br/>hoặc chèn vào URL?}
    H[Kiểm tra string escape,<br/>regex escape và URL encoding]
    I[Đối chiếu Query inspector,<br/>labels, số series và kết quả]
    A --> B
    B -->|Không| C
    B -->|Có| D --> E
    E -->|Không| F --> I
    E -->|Có| G
    G -->|Có| H --> I
    G -->|Không| I
```

## 14. Hiệu năng, phân quyền và an toàn

### 14.1. Biến lọc không phải cơ chế giới hạn quyền

Ẩn `prod` khỏi dropdown hoặc đặt `environment=dev` làm mặc định **không ngăn** người dùng sửa URL/query hoặc gọi data source ở phạm vi khác nếu backend cho phép. Cần áp **Grafana data source permissions, service credentials, tenant isolation và phân quyền backend**.

Không dùng dashboard variables để lưu secret, API token, mật khẩu hoặc dữ liệu người dùng nhạy cảm. Link có biến trong URL có thể xuất hiện trong history, logs hoặc chia sẻ.

### 14.2. Nội suy biến không mặc nhiên chống injection

`:sqlstring` giúp tạo SQL string literal đúng cú pháp hơn `:raw`, nhưng **không phải bảo đảm tổng quát rằng dashboard có thể chạy SQL tùy ý mà an toàn**. Rủi ro còn nằm ở kiểu nguồn, query plugin, các mảnh SQL được nội suy, quyền database, giới hạn dữ liệu và cách tạo biến.

Thực hành an toàn:

- Dùng **giá trị trong danh sách được kiểm soát**, hạn chế Text box tự do khi không có cách escape tin cậy.
- Dùng literal formatter phù hợp; tránh `:raw` cho input không tin cậy.
- Hạn chế khả năng chèn cấu trúc query/identifier; dùng parameterized query ở tầng phù hợp khi được hỗ trợ.
- Dùng tài khoản data source **read-only và ít quyền nhất**, không dùng tài khoản database có quyền sửa/xóa.
- Cấu hình RBAC/tenant ở backend; kiểm tra logs và giới hạn truy vấn.

### 14.3. Cardinality, refresh và mở rộng All

Query kiểu `service=~".*"`, variable query trả hàng nghìn values hoặc SQL `IN` mở rộng thành danh sách dài có thể tăng chi phí và làm dashboard chậm. Chỉ cho Multi-value và All khi người dùng thật sự cần. Giới hạn bằng environment/namespace/cluster, định nghĩa refresh có chủ đích, tối ưu phép tổng hợp và kiểm tra số series trước khi đưa dashboard vào ca trực.

Biến dashboard dùng trong **data links** phải giữ ngữ cảnh tối thiểu nhưng không đưa thông tin nhạy cảm vào tham số. Với Loki/Tempo, ingest delay/sampling có thể khiến truy vấn trả thiếu dữ liệu dù selector đúng; đây là giới hạn dữ liệu, không phải lỗi string formatter.

## 15. Bài thực hành: một biến service đi qua bốn ngôn ngữ

**Bối cảnh giả định:** hệ thống `checkout` và `catalog` ở `prod` có metrics Prometheus, logs Loki, traces Tempo, thêm cơ sở dữ liệu PostgreSQL chứa HTTP error events. Trong danh sách còn một service tên `api.v2` để kiểm thử ký tự regex đặc biệt. Nhóm muốn một dashboard chọn một hoặc nhiều service và drilldown theo cùng bối cảnh.

### Phần A — Thiết kế biến

1. Tạo Query/Custom variable `environment` với một giá trị `prod`.
2. Tạo variable `service` với values `checkout`, `catalog`, `api.v2`; bật Multi-value, kiểm tra Include All.
3. Nếu dùng text/value khác nhau, đặt text “Checkout API” ↔ value `checkout`; thử `${service:text}` trong title và value thực trong query.
4. Ghi lại custom All value (nếu có), đánh giá có phù hợp đồng thời cho PromQL, LogQL và SQL không.

### Phần B — Prometheus và Loki

5. Với PromQL, chạy selector `service=~"${service:regex}"` cùng `environment="${environment}"`. Chọn hai service, xác nhận số series và nhãn được trả về; so với query hard-coded.
6. Chọn riêng `api.v2`. Xác nhận không chọn nhầm `apixv2` nếu tồn tại; kiểm tra escape của dấu `.`.
7. Với Loki, dùng stream selector cùng biến và một filter literal `|= "timeout"`. Phân biệt filter nhãn dùng regex với filter text log dùng quoted string.
8. Nếu thêm biến Text box `term`, thử một giá trị có dấu nháy/khoảng trắng trong môi trường test; ghi lại vì sao cần kiểm tra LogQL string escaping và không dùng `:raw` bừa bãi.

### Phần C — TraceQL và PostgreSQL

9. Với Tempo, thử query single-value `resource.service.name = "${service}"`, sau đó mới thử multi-value regex nếu phiên bản/plugin hỗ trợ; kiểm tra kết quả TraceQL đã nội suy.
10. Với PostgreSQL, chạy điều kiện `service IN (${service:sqlstring})`; chọn hai giá trị và kiểm tra chúng trở thành hai SQL string literals.
11. Tạo một ví dụ **không đưa vào production** với giá trị chứa dấu nháy đơn `O'Reilly`. Quan sát SQL string đúng cú pháp `'O''Reilly'`. Không dùng `:csv` cho danh sách chuỗi.
12. Chọn All và kiểm tra SQL query thực tế: nếu custom All là `.*`, giải thích tại sao `IN ('.*')` không đồng nghĩa “mọi service”.

### Phần D — Link, quyền và debugging

13. Tạo data link từ một panel Prometheus đến dashboard logs; dùng cơ chế giữ current time range và variable được hỗ trợ. Kiểm tra hai service được truyền thành nhiều `var-service` values thay vì một chuỗi sai.
14. Ghi query **sau nội suy** ở cả ba loại panel và SQL; đối chiếu với ý định của người dùng.
15. Kiểm tra người dùng chỉ có quyền xem data source nhất định. Thử đổi dropdown/URL không được vượt qua RBAC/tenant của backend.
16. Khi hiện `No data`, lần lượt kiểm tra hard-coded query, variable value, matcher, time range, nguồn và độ tươi trước khi sửa formatter.

### Tiêu chí đánh giá

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Cú pháp biến | Dùng đúng `${var}` và `${var:format}` |
| Multi-value | PromQL/LogQL có regex matcher; SQL có danh sách literal |
| Ký tự đặc biệt | `api.v2` được escape regex; `O'Reilly` được escape SQL |
| Include All | Hiểu custom All là biểu thức theo **ngữ cảnh**, không là wildcard chung |
| TraceQL | Biết kiểm tra hỗ trợ templating và kiểu attribute |
| Data links | Truyền đúng URL variables và time range, không lẫn URL encode với regex |
| Độ tin cậy | Phân biệt No data do filter sai và do telemetry thiếu |
| Bảo mật | Biến không thay RBAC, raw interpolation không mặc nhiên an toàn |

## 16. Tự kiểm tra

1. Khác biệt giữa `${service}`, `${service:text}` và `${service:regex}` là gì?
2. Vì sao `service="checkout|catalog"` không thay cho `service=~"(checkout|catalog)"` trong PromQL?
3. Nếu tên service là `api.v2`, vì sao dấu chấm phải được escape khi dùng regex?
4. Vì sao `:sqlstring` phù hợp hơn `:csv` cho `IN (...)` chứa chuỗi `O'Reilly`?
5. Một custom All value `.*` dùng cho Prometheus regex có hợp lệ với SQL `IN` không?
6. Khi dùng LogQL `|= "${term}"`, ký tự `"` trong term tạo rủi ro gì?
7. Tại sao một query TraceQL có placeholder đúng cú pháp Grafana vẫn có thể bị lỗi hoặc trả No data?
8. Formatter `:queryparam` khác `:percentencode` và `:regex` ở điểm nào?
9. Thay giá trị `environment` thành `prod` có cấp thêm quyền truy vấn prod cho người dùng không?
10. Với Multi-value chọn cả trăm service, cần kiểm tra những nguy cơ nào về cardinality và hiệu năng?

**Gợi ý:** (1) value mặc định/text nhãn/regex escape; (2) equality so literal, regex matcher so mẫu; (3) dấu chấm là ký tự đại diện trong regex; (4) SQL literals cần escape nháy và bao chuỗi; (5) không; (6) làm hỏng quoted string hoặc đổi cấu trúc query; (7) hỗ trợ plugin, attribute type, escape, sampling/retention; (8) sinh key/value URL, encode value, hoặc regex; (9) không; (10) số series, query latency, refresh, backend limits.

## 17. Ghi nhớ

**Dashboard variable là một giá trị được Grafana nội suy theo ngữ cảnh**, không phải một đoạn cú pháp dùng chung cho mọi backend. `${var:regex}` phù hợp cho **regex matcher** khi có nhiều giá trị; `${var:sqlstring}` phục vụ **SQL string literals**; `${var:lucene}` cho ngữ cảnh Lucene khi nguồn hỗ trợ; `${var:queryparam}` và `${var:percentencode}` phục vụ URL. `:raw` loại bỏ escape, vì vậy chỉ dùng khi kiểm soát và hiểu rõ nội dung. Hãy phân biệt **regex escaping, string literal escaping và URL encoding**, đặc biệt với ký tự `.`, `"`, `'`, `\` và `&`. Mỗi khi bật Multi-value, Include All hoặc dùng variable trên nguồn mới, cần **kiểm tra query sau nội suy và kết quả thực**, giữ quyền/tenant ở backend, rồi mới đưa vào dashboard vận hành. Đây là nền tảng để truy vấn Prometheus, Loki, Tempo và nguồn SQL có thể dùng chung biến mà không làm sai ngữ nghĩa hoặc che giấu sự cố.
