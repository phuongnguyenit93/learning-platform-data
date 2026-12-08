# Chọn biến Query, Custom, Constant, Text box hoặc Data source

## 1. Mục tiêu và bối cảnh

Trong chương **Biến dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics từ Prometheus, logs từ Loki, traces từ Tempo hoặc những nguồn tương thích. Dashboard thường phải dùng lại cho nhiều service, môi trường và nguồn dữ liệu; nếu sửa thủ công từng panel khi muốn đổi phạm vi, người vận hành dễ bỏ sót truy vấn và so sánh sai dữ liệu.

**Dashboard variables** thay thế những giá trị cụ thể trong truy vấn, tiêu đề, liên kết hoặc cấu hình nguồn, giúp người xem chọn phạm vi điều tra. Grafana cung cấp nhiều loại biến; bài này tập trung vào **Query, Custom, Constant, Text box và Data source**. Mỗi loại phù hợp với một nhu cầu khác nhau, không đơn thuần là năm kiểu giao diện dropdown.

Ví dụ dashboard **Checkout Observability** muốn:

- Chọn `staging` hoặc `production` để so sánh môi trường.
- Hiển thị danh sách service/pod thực sự có telemetry.
- Dùng cố định `team="commerce"` khi một template dashboard được provision cho nhóm.
- Nhập nhanh một request ID để tìm log theo giao dịch.
- Chuyển từ Prometheus staging sang Prometheus production khi đây là hai backends độc lập.

Sau bài học, bạn có thể:

1. Quyết định loại biến dựa trên **nguồn sinh giá trị, mức độ thay đổi và nhu cầu tương tác**.
2. Phân biệt **Name, Label, Text, Value**, Single/Multi-value, Include All và refresh.
3. Dùng Query variables với Prometheus, Loki và SQL; thiết kế biến phụ thuộc hợp lý.
4. Dùng Custom và Constant khi danh sách/giá trị do dashboard quản lý.
5. Dùng Text box có kiểm soát và Data source variable để đổi đúng backend.
6. Kiểm tra query sau nội suy bằng Query Inspector, xử lý No data, quyền và hiệu năng.
7. Tạo một bộ variables cho dashboard quan sát metrics–logs–traces có thể tái hiện.

> **Nguyên tắc chính:** Nếu danh sách cần lấy **từ dữ liệu thật** → Query. Nếu là **tập lựa chọn hữu hạn được quản lý thủ công** → Custom. Nếu là **một giá trị cố định** → Constant. Nếu người dùng cần **nhập chuỗi bất kỳ trong phạm vi cho phép** → Text box. Nếu muốn đổi **chính backend/data source** → Data source.

## 2. Sơ đồ và bảng quyết định

~~~mermaid
flowchart TD
  A[Cần thay đổi gì?] --> B{Có cần đổi data source?}
  B -- Có --> DS[Data source]
  B -- Không --> C{Người dùng tự gõ giá trị?}
  C -- Có --> TB[Text box]
  C -- Không --> D{Luôn giữ một giá trị cấu hình?}
  D -- Có --> CO[Constant]
  D -- Không --> E{Danh sách phải truy vấn telemetry/DB?}
  E -- Có --> QU[Query]
  E -- Không --> CU[Custom: lựa chọn hữu hạn]
~~~

| Loại | Ai cung cấp value? | Dùng tốt khi | Rủi ro khi chọn nhầm |
| --- | --- | --- | --- |
| **Query** | Backend thông qua variable query | Service, namespace, instance, pod, route thay đổi theo dữ liệu | Dropdown rỗng/cũ khi backend thiếu telemetry hoặc refresh sai |
| **Custom** | Tác giả dashboard | Environment, severity, HTTP method cố định | Không tự có option mới khi hệ thống thay đổi |
| **Constant** | Tác giả hoặc quy trình provisioning | Team, nhóm nhãn cố định, một literal dùng chung | Người xem muốn đổi nhưng không có lựa chọn phù hợp |
| **Text box** | Người đang xem dashboard | Request ID, trace ID, route cần tra cứu ad hoc | Giá trị tự do chứa ký tự đặc biệt, query quá rộng hoặc thiếu kiểm soát |
| **Data source** | Các data sources đã cấu hình trong Grafana | Chọn Prometheus staging/production, Loki tenant-specific nếu được cấu hình đúng | Tưởng đổi source cũng đổi toàn bộ label/schema/query phụ thuộc |

**Câu hỏi kiểm tra đầu tiên:** bạn đang muốn đổi **giá trị lọc bên trong một backend** hay đổi **backend**? Một Query/Custom variable lọc `environment="production"` trong một Prometheus; Data source variable chọn một Prometheus khác. Hai thao tác không thay thế nhau.

## 3. Các khái niệm chung trước khi tạo biến

### 3.1. Name, Label, Text và Value

- **Name** là định danh tham chiếu trong câu truy vấn: `service`, `environment`, `metrics_source`. Hãy đặt ngắn, ổn định và không nhầm với tên metric.
- **Label** là tên thân thiện hiển thị trên dashboard, ví dụ “Dịch vụ”, “Môi trường”.
- **Text** là phần hiển thị của một lựa chọn, ví dụ “Thanh toán”.
- **Value** là giá trị nội suy vào query, ví dụ `payments`.
- **Current selection** là lựa chọn đang áp dụng, có thể từ mặc định, URL hoặc thay đổi tương tác.

~~~text
Name  = service
Label = Dịch vụ
Option Text  = Thanh toán
Option Value = payments

Người xem chọn "Thanh toán"
Query dùng value "payments" khi định dạng phù hợp.
~~~

Không suy từ chữ hiển thị trong dropdown rằng backend cũng nhận đúng chữ đó. Đặc biệt với các query trả hai cột `__text`/`__value`, Text và Value được thiết kế để khác nhau.

### 3.2. Tham chiếu và nội suy biến

~~~text
$service
${service}
${service:regex}
${service:sqlstring}
~~~

`${service}` giúp xác định ranh giới tên biến khi nối với các ký tự khác. `${service:regex}` và `${service:sqlstring}` sử dụng **định dạng đầu ra khác nhau**. Việc nội suy thay chuỗi theo bối cảnh data source; không tự bảo đảm mọi query được ghép thành cú pháp hợp lệ. Để kiểm chứng, phải xem **query/request sau nội suy** trong Query Inspector của panel hoặc tính năng query inspection tương ứng.

### 3.3. Single, Multi-value, Include All

Các tùy chọn này có thể có trên nhiều loại biến, tùy Grafana version và variable type:

| Chế độ | Ý nghĩa | Điều cần xác minh |
| --- | --- | --- |
| **Single** | Một lựa chọn | Matcher/query dùng đúng một value |
| **Multi-value** | Nhiều lựa chọn | Query hỗ trợ regex OR, danh sách SQL hoặc format phù hợp |
| **Include All** | Một lựa chọn đặc biệt biểu thị tập giá trị | All mặc định hay Custom all value, phạm vi có khớp yêu cầu? |
| **Custom all value** | Chuỗi tác giả tự khai báo | Plugin/backend có hiểu nó theo đúng ngữ nghĩa? |

All mặc định thường nội suy **tập options đang có**, không tự có nghĩa “mọi dữ liệu ở backend”. Custom All như `.*` thích hợp với một số regex matcher nhưng không có ý nghĩa “mọi giá trị” trong SQL `IN ('...')`. Không bật Multi/All chỉ vì dropdown trông tiện nếu query không hỗ trợ.

### 3.4. Refresh và phụ thuộc biến

Query variables có thể refresh **On dashboard load** hoặc **On time range change** cùng các tùy chọn được phiên bản cung cấp. Chọn refresh theo câu hỏi: “Các options có phụ thuộc khoảng thời gian đang xem không?”. Refresh quá nhiều có thể tốn query và gây chậm dashboard; refresh quá ít có thể giữ pod/service cũ sau rollout.

~~~mermaid
flowchart LR
  A[Dashboard tải hoặc biến cha thay đổi] --> B[Options biến con được cập nhật]
  B --> C[Current value được chọn/xác nhận]
  C --> D[Variable interpolation]
  D --> E[Query panel]
  E --> F[Metrics/Logs/Traces trả kết quả]
~~~

Sơ đồ thể hiện các tầng cần kiểm chứng, không quy định chính xác thứ tự tất cả plugin. Khi đổi biến cha, phải kiểm tra biến con có còn **value hợp lệ** hay không, không chỉ nhìn danh sách options đã được vẽ.

## 4. Query variable — danh sách động từ Prometheus, Loki hoặc SQL

### 4.1. Khi nào nên dùng?

Chọn Query khi options thuộc về **dữ liệu được quan sát**: service, namespace, instance, pod, endpoint/route. Khi telemetry đổi, query variable có thể lấy danh sách mới. Đây là cách thích hợp khi hàng chục pod thay đổi mỗi lần rollout.

Nhưng **không thấy option** không chứng minh một service không tồn tại: có thể chưa scrape, sai thời gian, tên label khác, retention, quyền data source hoặc query variable không refresh.

### 4.2. Prometheus Query variable

Giả sử metric `http_requests_total` có nhãn `service`:

~~~text
Type: Query
Name: service
Label: Dịch vụ
Data source: Prometheus
Query type: Label values
Metric: http_requests_total
Label: service
Refresh: On dashboard load
Multi-value: tùy nhu cầu
Include All: tùy nhu cầu
~~~

Một số chế độ editor/classic templating hỗ trợ biểu thức:

~~~text
label_values(http_requests_total, service)
~~~

**Lưu ý:** `label_values(...)` là cách truy vấn **templating của Grafana**, không phải hàm PromQL chung để chạy trong Prometheus query editor/API.

Một panel Prometheus sử dụng biến này:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

`:regex` phù hợp matcher `=~` khi Multi/All được bật. `$__rate_interval` là macro do Grafana Prometheus plugin cung cấp; không phải Query variable do người học đặt.

### 4.3. Loki Query variable

Nếu Loki stream có nhãn `service_name`, chọn Loki data source và loại **Label values**, label `service_name`. Query logs:

~~~logql
{service_name=~"${service:regex}"}
| json
| level="error"
~~~

Một biến chung `service` chỉ dùng tốt khi **value ở Prometheus và Loki thống nhất**, ví dụ cùng là `checkout`. Loki có thể dùng `service_name` và Prometheus dùng `service`; hai tên nhãn trong query không nhất thiết giống nhau.

Nếu chỉ có `service_name` trong **nội dung log JSON** mà không phải stream label, Loki label-values variable có thể không lấy được nó. Kiểm tra labels thực tế trong Explore trước khi kết luận query variable hỏng.

### 4.4. PostgreSQL Query variable có Text và Value

Giả sử bảng ứng dụng có `services(display_name, service_key, enabled)`. Query cung cấp option:

~~~sql
SELECT
  display_name AS __text,
  service_key AS __value
FROM services
WHERE enabled = TRUE
ORDER BY display_name;
~~~

Với plugin/phiên bản Grafana hỗ trợ conventions `__text` và `__value`, người xem có thể thấy:

~~~text
Text: Checkout API    Value: checkout
Text: Payment API     Value: payments
~~~

Một panel SQL cần lọc danh sách values theo ngữ nghĩa SQL (xem mục về nội suy). **Query variable không tự là một cơ chế phân quyền.** Nếu backend trả cả những service mà user không được phép xem, phải kiểm soát truy cập ở data source/database chứ không chỉ bỏ một option khỏi danh sách.

### 4.5. Khi Query variable không phù hợp

- Tập giá trị có hai môi trường cố định trong nhiều tháng: **Custom** đơn giản hơn.
- Dashboard cần hằng số team trong tất cả panel: **Constant** diễn đạt ý định rõ hơn.
- Người dùng có một UUID hiếm gặp, không muốn tải hàng triệu UUID thành options: **Text box**.
- Mục tiêu là đổi endpoint Prometheus/Loki backend: **Data source**, không phải Query label values.
- Danh sách options quá dài hoặc query chậm: cân nhắc filter theo namespace/service cha, sort, giới hạn scope và refresh phù hợp.

## 5. Custom variable — giá trị quản lý thủ công

### 5.1. Chọn Custom cho một tập nhỏ và có chủ đích

Ví dụ dashboard được triển khai cho hai môi trường:

~~~text
Type: Custom
Name: environment
Label: Môi trường
Values: staging, production
Default/current: staging
~~~

Panel Prometheus (chỉ Single):

~~~promql
up{environment="${environment}"}
~~~

Nếu bật Multi/All, đổi query sang regex matcher đúng:

~~~promql
up{environment=~"${environment:regex}"}
~~~

Custom variable **không tự thêm `canary`** khi có môi trường mới; phải cập nhật danh sách từ dashboard editor hoặc provisioning. Đây là lợi thế khi tập option cần được quản trị, nhưng không dùng nó để thay thế quyền truy cập backend.

### 5.2. Cặp Text : Value

Ở phiên bản hỗ trợ, Custom có thể dùng một cặp hiển thị–giá trị:

~~~text
Production : production, Staging : staging
~~~

Người xem chọn “Production”, query nhận `production`. Luôn đọc **Preview of values** trong editor để xác nhận cặp được parse đúng, vì giao diện và cú pháp có thể thay đổi theo phiên bản.

### 5.3. Tại sao không dùng Custom cho pods?

Một cluster Kubernetes có thể tạo/xóa pods mỗi lần deploy hoặc autoscaling. Danh sách Custom sẽ lỗi thời, gây No data và khó bảo trì. Query variable lấy options từ Prometheus/Loki thích hợp hơn nếu telemetry đủ và quyền truy vấn hợp lệ.

## 6. Constant variable — một literal cố định trong cấu hình

Dùng **Constant** khi một giá trị xuất hiện nhiều lần nhưng không cần cho người xem thay đổi:

~~~text
Type: Constant
Name: team
Value: commerce
~~~

Ví dụ panel:

~~~promql
sum(rate(http_requests_total{
  team="${team}",
  service="checkout"
}[5m]))
~~~

Khi dashboard được provision cho nhóm khác, tác giả chỉ cần đổi giá trị `team` một lần thay vì sửa nhiều panel. Nhưng Constant **không bảo vệ** giá trị khỏi người có quyền đọc cấu hình, dashboard JSON hoặc API. **Không lưu API keys, mật khẩu, token hoặc thông tin tenant bí mật** trong Constant.

| Nhu cầu | Chọn |
| --- | --- |
| Giữ một team luôn cố định trong dashboard | Constant |
| Chọn một trong ba teams | Custom hoặc Query tùy nguồn |
| Nhập team tự do trong lúc điều tra | Text box nếu có kiểm soát |
| Ẩn một Custom có một option để giống Constant | Có thể làm, nhưng Constant diễn đạt ý định rõ hơn |

Constant là một loại **cấu hình dashboard**, không phải một lớp authorization. Nếu một query có `team="commerce"`, user vẫn có thể sửa URL/biến nếu hệ thống cho phép; backend phải thực thi tenant isolation phù hợp.

## 7. Text box variable — nhập tự do và thoát ký tự đúng cách

### 7.1. Khi nào dùng?

Text box phù hợp khi giá trị khó liệt kê: request ID, trace ID hoặc một route cần tìm ad hoc. Ví dụ:

~~~text
Type: Text box
Name: request_id
Label: Request ID
Default value: để trống hoặc ID minh họa không nhạy cảm
~~~

Một log JSON có thể chứa `request_id`:

~~~json
{
  "service_name": "checkout",
  "level": "error",
  "request_id": "req-7f3a91",
  "message": "payment timeout"
}
~~~

Truy vấn LogQL cấu trúc đơn giản cho ID **đã tuân theo định dạng an toàn**:

~~~logql
{service_name="checkout"}
| json
| request_id="${request_id}"
~~~

Nếu Text box cho phép dấu nháy, backslash, regex hoặc chuỗi tùy ý, ví dụ trên cần thêm cơ chế escaping/kiểm soát phù hợp với bối cảnh LogQL. Không mặc định chuỗi người dùng nhập luôn là literal hợp lệ.

### 7.2. Text box phải được coi là đầu vào không tin cậy

Các giá trị `var-request_id=...` có thể đến từ URL và bị chỉnh sửa bởi người xem. Với regex, ký tự `.`, `*`, `|`, `[`, `(` có ý nghĩa đặc biệt. Khi muốn khớp **literal**, dùng cách escape tương ứng với query language, không bỏ `:raw` bừa bãi.

Với SQL, tuyệt đối tránh nội suy trực tiếp chuỗi thô thành cú pháp:

~~~sql
-- Ví dụ KHÔNG AN TOÀN: không áp dụng
SELECT *
FROM request_events
WHERE request_id = ${request_id:raw};
~~~

Thay bằng format SQL literal phù hợp với PostgreSQL data source khi sử dụng template variables:

~~~sql
SELECT
  occurred_at,
  request_id,
  status_code
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND request_id IN (${request_id:sqlstring})
ORDER BY occurred_at DESC
LIMIT 100;
~~~

`:sqlstring` tạo danh sách chuỗi được trích dẫn/escape; nó **không biến toàn bộ việc ghép SQL tùy ý thành một API parameterized query**. Vẫn cần role database chỉ đọc, giới hạn thời gian truy vấn, quyền theo tenant, quy tắc định dạng input và giám sát query cost.

### 7.3. Khi không nên dùng Text box

- Chọn một trong vài trạng thái chuẩn: **Custom**.
- Liệt kê service/pod thật đang tồn tại: **Query**.
- Muốn người dùng đổi chính backend: **Data source**.
- Giữ một constant dùng khắp dashboard: **Constant**.
- Yêu cầu nhập bí mật hoặc PII nhạy cảm vào URL, logs hay Query Inspector: **không đưa vào dashboard variable**.

## 8. Data source variable — chọn chính backend của panel

### 8.1. Khi nào dùng?

Chọn **Data source** khi người xem cần thay **data source Grafana đã cấu hình** chứ không chỉ đổi nhãn lọc trong một nguồn. Ví dụ tổ chức có:

~~~text
Prometheus Staging
Prometheus Production
Prometheus Recovery
~~~

Cấu hình một biến:

~~~text
Type: Data source
Name: metrics_source
Label: Nguồn metrics
Data source type: Prometheus
Regex filter: tùy danh sách nguồn muốn hiển thị
Current: Prometheus Staging
~~~

Trong **Data source selector** của panel/query, chọn **`$metrics_source`** hoặc thao tác tương ứng với biến ở phiên bản đang dùng. Khi người xem chuyển sang Prometheus Production, query của panel được thực hiện trên nguồn đã chọn **nếu panel/plugin hỗ trợ và người xem có quyền**.

**Không đặt** `job="$metrics_source"` trong PromQL với kỳ vọng đổi backend. Trường lựa chọn source trong Grafana và biểu thức PromQL gửi đến backend là **hai tầng khác nhau**.

### 8.2. Data source khác environment label

~~~mermaid
flowchart TD
  A[Muốn xem production] --> B{Production có nằm trong cùng Prometheus?}
  B -- Có --> L[Custom/Query variable environment]
  L --> M[PromQL lọc environment = production]
  B -- Không --> S[Data source variable metrics_source]
  S --> P[Panel thực thi trên UID Prometheus Production]
~~~

Nếu tất cả môi trường cùng nằm trong một Prometheus với nhãn `environment`, chọn **Custom/Query variable** thường dễ hiểu hơn. Nếu chúng thuộc các Prometheus khác nhau, Data source variable đúng với nhu cầu **switch backend**.

Cẩn thận khi cùng lúc chọn `metrics_source = staging` và `environment = production`: hai biến có thể tạo query rỗng hoặc lọc sai scope. Thiết kế giao diện để người dùng hiểu biến nào đổi backend, biến nào đổi labels; hạn chế lựa chọn mâu thuẫn.

### 8.3. Một dashboard có metrics, logs và traces

Một dashboard có thể cần các nguồn khác loại:

| Tín hiệu | Loại data source | Biến đề xuất | Nơi áp dụng |
| --- | --- | --- | --- |
| Metrics | Prometheus | `metrics_source` | Data source selector của panel PromQL |
| Logs | Loki | `logs_source` | Data source selector của panel LogQL |
| Traces | Tempo | `traces_source` | Nơi chọn Tempo data source hoặc liên kết hỗ trợ |

Một biến Data source loại **Prometheus** không tự làm LogQL trở thành PromQL, cũng không chuyển được data source của mọi panel Loki/Tempo. Mỗi plugin có schema, query language, retention và chính sách quyền riêng.

Đối với một dashboard có nhiều loại nguồn, nếu môi trường có cơ chế liên kết chính thức metrics→logs→traces, hãy kiểm tra data source UIDs và cách chuyển biến/time range trong data links. Chọn một nguồn mới không tự xác minh rằng Loki và Tempo cũng đã đổi sang cùng environment.

### 8.4. Phân biệt quyền truy cập và danh sách nguồn hiển thị

- Data source variable chỉ liệt kê một tập các nguồn **đã được cấu hình và đủ điều kiện hiển thị** theo loại/filter.
- Người xem có thể không có quyền truy vấn nguồn đã chọn; backend/Grafana có thể trả lỗi.
- Lọc tên nguồn bằng regex trong variable **không thay thế** data source permissions.
- Một query hợp lệ trên staging có thể lỗi hoặc trả khác ở production vì metric names, labels hoặc retention không tương đương.
- Khi provisioning, kiểm tra đối tượng data source được nhận dạng đúng theo UID/config trên mỗi môi trường, không dựa duy nhất vào tên hiển thị gần giống nhau.

### 8.5. Biến Query phải tham chiếu đúng source mới

Nếu panel truy vấn nguồn `$metrics_source` nhưng biến `service` vẫn query **Prometheus Staging** cố định, dropdown có thể chứa những services không có ở Production. Hãy kiểm tra trong **variable editor** rằng Query variable `service` được cấu hình sử dụng **data source variable `$metrics_source`** khi plugin/phiên bản hỗ trợ.

~~~text
metrics_source = Prometheus Production
service options vẫn lấy từ Staging
Panel lấy giá trị service từ Staging đem query trên Production
=> No data hoặc kết quả lệch scope
~~~

Để sửa, kết nối đúng quan hệ phụ thuộc, kiểm tra refresh, rồi xem **giá trị hiện hành của service sau khi đổi source**. Không chỉ kiểm tra rằng dropdown đã có những options khác.

## 9. Chained variables — khi một biến giới hạn biến khác

### 9.1. Mục tiêu của biến phụ thuộc

Một dashboard Kubernetes có thể có:

~~~text
environment  ->  namespace  ->  service  ->  pod
      |                              |
      +------------------------------+
             scopes cho queries
~~~

Ví dụ người xem chọn `environment=staging`, sau đó chỉ thấy namespaces/services trong staging. Cách tổ chức này giảm số lựa chọn vô nghĩa và tránh truy vấn phạm vi quá rộng.

### 9.2. Ví dụ query options có phụ thuộc biến cha

Giả sử Prometheus metric `http_requests_total` có `environment` và `service`. Trong chế độ Grafana classic templating hỗ trợ cú pháp label-values với selector:

~~~text
Tên biến: service
Loại: Query
Nguồn: Prometheus
Query kiểu classic:
label_values(
  http_requests_total{environment=~"${environment:regex}"},
  service
)
~~~

Trong editor mới, có thể cần chọn loại query khác như **Label values**, điền Metric/Label và bộ lọc theo cơ chế UI/plugin tương ứng. Cấu trúc trên là minh họa **Grafana variable query**, không phải PromQL backend.

Một panel tham chiếu cả hai biến:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Nếu `environment` cho Multi/All, sử dụng `=~` cùng `:regex`. Nếu một biến chỉ Single, cần bảo đảm lựa chọn format vẫn thích hợp. Không cho biến cha và con cùng tên gây khó phân biệt.

### 9.3. Vấn đề stale values sau khi đổi biến cha

~~~text
environment: production
service: checkout

Người xem đổi:
environment: staging
service: checkout (cũ, không tồn tại ở staging)
~~~

Một số cấu hình có thể dẫn đến kết quả No data, nhất là khi query options con chưa cập nhật hoặc lựa chọn hiện tại không còn hợp lệ.

**Quy trình kiểm tra:**

1. Đổi biến cha.
2. Kiểm tra options/preview của biến con sau khi update.
3. Xác nhận **value đang được chọn** có thuộc options mới không.
4. Chạy Query Inspector trên panel và đọc cả hai giá trị sau nội suy.
5. Kiểm tra Query variable con có thật sự tham chiếu biến cha; nếu không, thay đổi cha không thể lọc options.
6. Nếu query lỗi do vòng phụ thuộc A→B→A, thiết kế lại theo hướng một chiều.

### 9.4. Độ ổn định và hiệu năng của dependency

- Mỗi bước Query variable có thể sinh thêm request đến backend; quá nhiều levels có thể làm dashboard tải chậm.
- Query options từ Prometheus label APIs không nhất thiết tự giới hạn theo dashboard time range nếu query tương ứng không mang ngữ nghĩa thời gian; dù refresh khi time range đổi, phải kiểm tra phạm vi trả về thực.
- Khi một datasource variable thay đổi, các Query variables phụ thuộc cần tham chiếu đúng source tương ứng và kiểm tra lại value.
- Với pod hoặc instance biến động cao, nên giới hạn theo environment/namespace/service và sort/regex phù hợp.
- Tránh đặt tên biến gần giống nhau như `env` và `environment` khi các panel dùng lẫn.

## 10. Nội suy biến: chọn format theo ngữ pháp của query

Một dashboard có thể dùng **cùng một variable `service`** trong PromQL, LogQL và SQL, nhưng **không dùng chung một định dạng nội suy** ở mọi vị trí.

### 10.1. Prometheus — matcher regex cho Multi/All

~~~promql
sum(rate(http_requests_total{
  service=~"${service:regex}"
}[$__rate_interval]))
~~~

Giả sử `service` đang chọn `checkout` và `payments`, matcher kỳ vọng về ngữ nghĩa là **checkout HOẶC payments**. Một biểu thức minh họa đã mở rộng:

~~~promql
service=~"(checkout|payments)"
~~~

Nếu chọn giá trị có dấu chấm `api.prod`, regex cần escape dấu chấm, chẳng hạn:

~~~promql
service=~"api\\.prod"
~~~

Trong thực tế, kiểm tra số lượng dấu backslash trong query text và request đúng tầng; dấu `.` phải có ý nghĩa literal, không phải “một ký tự bất kỳ”.

**Không** dùng `service="${service}"` cho Multi-value khi output được ghép dạng regex; toán tử `=` tìm đúng chuỗi literal và có thể khiến query rỗng.

### 10.2. Loki — regex của label selector khác lọc JSON field

~~~logql
{service_name=~"${service:regex}"}
| json
| level="error"
~~~

`service_name` trong phần `{...}` phải là **stream label** của Loki; `level` sau `| json` là một field trong nội dung log khi parser trích được nó. Nếu có query đúng cú pháp nhưng không có logs, kiểm tra tên stream labels và JSON schema, không chỉ thao tác biến.

### 10.3. PostgreSQL — danh sách SQL string literals

Giả sử người dùng chọn `checkout` và `payments`. Query SQL:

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

Phần filter kỳ vọng:

~~~sql
service IN ('checkout','payments')
~~~

`:sqlstring` thêm dấu nháy đơn/escape cho từng giá trị. Nếu có service tên `o'hare`, SQL literal tương ứng là `'o''hare'`.

**Không bọc nháy lần hai** như `IN ('${service:sqlstring}')` vì gây sai cú pháp. `:csv` không tự quote chuỗi SQL; `:raw` bỏ qua escaping và rất dễ sai hoặc không an toàn với đầu vào tự do.

### 10.4. So sánh các format thường gặp

| Format | Mục đích | Lưu ý |
| --- | --- | --- |
| `:regex` | Giá trị literal được escape và có thể ghép thành regex cho matcher | Dùng `=~` hoặc ngữ pháp regex tương ứng |
| `:sqlstring` | Danh sách string literals cho SQL | Thường đặt trực tiếp trong `IN (...)`, không thêm nháy ngoài |
| `:csv` | Giá trị ghép bằng dấu phẩy, không quote | Không mặc định hợp lệ cho SQL string columns |
| `:text` | Text hiển thị của options | Không thay thế value của backend |
| `:raw` | Bỏ qua định dạng/escaping mặc định | Chỉ dùng khi hiểu rõ cú pháp và đầu vào; tránh với Text box |
| `:queryparam` | Xây dựng tham số URL cho dashboard variables | Kiểm tra mã hóa URL và URL đích |

Một biến có label thân thiện **Thanh toán** và value `payments` thì `:text` có thể hiển thị Thanh toán, còn các matcher/filter thường cần `payments`.

### 10.5. “All” cần có ngữ nghĩa theo từng backend

- **Prometheus/Loki:** Custom all value `.*` có thể dùng với `=~` để khớp rộng, nhưng tăng phạm vi truy vấn và có thể tạo cardinality lớn.
- **SQL:** `IN (' .* ')` hoặc `IN ('.*')` là literal string, **không phải** tất cả service. Nếu cần “tất cả”, hãy thiết kế query/biến đúng cho SQL và kiểm chứng quyền/chi phí.
- **All mặc định:** khi Custom all value rỗng, Grafana thường mở rộng ra các options trong danh sách. Nếu options bị giới hạn bởi query biến, All có thể **thiếu** một số service thực có.
- **Data source variable:** không mặc định Multi/All phù hợp với mọi panel/plugin; khi goal là đổi một nguồn backend, thiết kế Single rõ ràng và kiểm thử.

Mọi lựa chọn All đều phải chạy thử với Query Inspector. **Không dùng `.*` để chữa No data khi chưa biết query đã bị lọc bởi những labels nào.**

## 11. Một bộ biến chung cho metrics và logs

Giả sử Prometheus có label `service`, Loki có label `service_name`, và cả hai dùng cùng tập values `checkout`, `payments`.

| Biến | Type | Options/nguồn | Dùng trong panel |
| --- | --- | --- | --- |
| `environment` | Custom | `staging`, `production` | Cùng environment label ở metrics/logs nếu telemetry có nhãn đó |
| `service` | Query | Prometheus Label values với filter environment | Matcher trên PromQL và LogQL |
| `team` | Constant | `commerce` | Chỉ dùng khi source thật có label/column thích hợp |
| `request_id` | Text box | Người xem nhập | Loki `| json` rồi match ID |
| `metrics_source` | Data source | Các Prometheus được cấu hình | Selector data source cho PromQL |
| `logs_source` | Data source | Các Loki được cấu hình | Selector data source cho LogQL |

**Rủi ro chính:** lấy options `service` từ Prometheus không bảo đảm Loki có log cho mọi value. Cùng tên service có thể khác label hoặc thiếu dữ liệu do pipeline. Nếu cần danh sách dịch vụ riêng cho logs, tạo `log_service` kiểu Query từ Loki để tránh dùng sai nguồn.

### 11.1. Panel metrics

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      team="${team}"
    }[$__rate_interval]
  )
)
~~~

### 11.2. Panel logs

~~~logql
{environment=~"${environment:regex}",service_name=~"${service:regex}"}
| json
| level="error"
~~~

### 11.3. Panel tìm giao dịch

~~~logql
{service_name="checkout"} | json | request_id="${request_id}"
~~~

Câu cuối chỉ dùng cho request ID **đã giới hạn format**, tránh đầu vào tùy ý có ký tự phá cú pháp. Nếu người dùng để Text box rỗng, query có thể lọc `request_id=""` và trả No data; cần giải thích rõ quy tắc “chưa nhập ID thì panel không chạy/không có kết quả” hoặc thiết kế hành vi khác phù hợp.

### 11.4. Liên kết Tempo

Nếu log mang `trace_id` và Grafana có derived fields/data links/correlations đến Tempo, người xem có thể mở trace tương ứng. **Trace ID nên được truyền theo liên kết hoặc truy vấn tìm trace**, không phải được đưa thành một nhãn Prometheus có cardinality rất cao. Các data links cần kiểm tra time range, data source UID, encoding và quyền; variable dashboard chỉ mang **ngữ cảnh**, không tự cấu hình liên kết Tempo.

## 12. URL variables và chia sẻ dashboard

Grafana thường biểu diễn lựa chọn biến trong URL qua tham số dạng `var-<name>=<value>`:

~~~text
var-environment=staging
var-service=checkout
~~~

Với Multi-value, có thể có nhiều tham số `var-service` cùng tên, tùy cách Grafana xây URL. Khi chia sẻ liên kết giữa đồng nghiệp, kiểm tra **current selections sau khi URL mở**, không chỉ đọc đoạn text của URL.

Ví dụ người A gửi URL với `environment=staging` nhưng người B tưởng đang xem production. Họ có thể đưa ra kết luận sai khi so sánh dashboards. Vì vậy mỗi báo cáo sự cố nên ghi:

~~~text
Dashboard UID:
Absolute time range / timezone:
Data source UID(s):
environment (value):
service (value; Single/Multi/All):
request_id (nếu không nhạy cảm):
query/refId và screenshot có bối cảnh:
~~~

Không đặt token, mật khẩu, thông tin khách hàng hoặc ID nhạy cảm vào URL variables. URL và query parameters có thể lộ qua lịch sử trình duyệt, logs hoặc link được chia sẻ. Nếu ID giao dịch cũng là dữ liệu nhạy cảm, cần một quy trình truy vấn/định danh an toàn hơn là gửi qua URL công khai.

## 13. Quy trình tạo một bộ biến trong Grafana

Các bước dưới đây là workflow khái niệm. Tên menu có thể khác theo phiên bản Grafana; thường mở **Dashboard settings/Edit → Variables** hoặc giao diện quản lý variables tương ứng.

### 13.1. Khảo sát data source trước

1. Trong **Explore**, xác nhận Prometheus/Loki hoặc SQL datasource có trả telemetry.
2. Kiểm tra metric names, stream labels và giá trị thực, không tự giả định `service` bên Prometheus trùng `service_name` bên Loki.
3. Ghi UID data source, environment, time range và quyền user đang kiểm thử.
4. Xác định variables sẽ xuất hiện trong **panel query**, variables sẽ chọn **data source**, và biến chỉ xuất hiện ở tiêu đề/link.

| Khái niệm | Prometheus ví dụ | Loki ví dụ | Tempo ví dụ |
| --- | --- | --- | --- |
| Service | Label `service` | Stream label `service_name` | Resource attribute `service.name` |
| Environment | Label `environment` | Stream label `environment` | Resource attribute tùy instrumentation |
| Request ID | Thường không lưu trong metric labels do cardinality | JSON field `request_id` | Span attribute nếu instrument |
| Trace ID | Exemplars nếu hỗ trợ | JSON field `trace_id` | Định danh trace |

Các tên ở bảng là **minh họa**; cần kiểm tra trên môi trường thật.

### 13.2. Tạo Custom environment

~~~text
Type: Custom
Name: environment
Label: Môi trường
Values: staging, production
Current: staging
~~~

Đọc Preview of values. Nếu tất cả environment ở cùng một Prometheus, dùng biến này trong matcher. Nếu mỗi environment là một Prometheus độc lập, cân nhắc Data source variable riêng.

### 13.3. Tạo Query service

~~~text
Type: Query
Name: service
Data source: Prometheus hoặc $metrics_source
Query type: Label values của metric/service label thật
Filter: environment theo ${environment} nếu plugin hỗ trợ
Refresh: On dashboard load hoặc theo time range khi cần
Multi-value: chỉ bật khi query panels xử lý đúng
Include All: chỉ bật sau khi kiểm chứng phạm vi
~~~

Đổi environment rồi kiểm tra **cả options và current value** của service. Một query variable có thể query đúng nhưng vẫn giữ lựa chọn không hợp lệ do refresh/dependency.

### 13.4. Tạo Constant, Text box và Data source

~~~text
Constant:
  Name: team
  Value: commerce
Text box:
  Name: request_id
  Value: rỗng hoặc một ID mẫu không nhạy cảm
Data source:
  Name: metrics_source
  Data source type: Prometheus
  Current: một nguồn được phép truy vấn
~~~

Với Text box, thử input bình thường, rỗng và có ký tự đặc biệt trong điều kiện kiểm thử. Với Data source, chọn hai nguồn thực sự có trong Grafana; xác minh UID và thay đổi nguồn của **cả variable query lẫn panel query** nếu có phụ thuộc.

### 13.5. Gắn vào panel

**Panel metrics:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

**Panel logs:**

~~~logql
{environment=~"${environment:regex}",service_name=~"${service:regex}"}
| json
| level="error"
~~~

Hai panel phải dùng data source **đúng loại**; không tự động chuyển PromQL thành LogQL khi chọn một biến nguồn khác. Nếu `team` không phải label có trong telemetry, đừng chèn nó vào query chỉ để “dùng đủ biến”.

### 13.6. Lưu và kiểm tra lại

- Kiểm tra UI labels và default selections.
- Thử Single, Multi, All và Query Inspector sau mỗi lần chuyển.
- Đổi data source và time range để xác nhận options phụ thuộc không bị stale.
- Kiểm tra tooltip, titles và data links nếu có tham chiếu `:text` hoặc values.
- Lưu dashboard, mở lại và xác nhận current selections và behavior.
- Thử với quyền user mục tiêu, không chỉ role admin.

## 14. Kiểm chứng bằng Query Inspector và Explore

~~~mermaid
flowchart TD
  A[Variable definition & Preview] --> B[Current text/value]
  B --> C[Interpolation]
  C --> D[Data source/plugin request]
  D --> E[Backend Prometheus/Loki/SQL]
  E --> F[Data frames]
  F --> G[Expressions/Transformations]
  G --> H[Panel rendering]
~~~

Query Inspector cho thấy request, response và dữ liệu tùy phiên bản/plugin; một số macro có thể xử lý ở tầng khác. Với SQL, dùng **Generated SQL** trong editor khi có để kiểm tra phần mở rộng macro. Không khẳng định mọi Query Inspector đều có một “final query” duy nhất.

| Loại | Phép thử đặc trưng | Bằng chứng |
| --- | --- | --- |
| Query | Options mới, refresh, sort/filter, quyền | Variable Preview và kết quả query |
| Custom | Text/Value, giá trị mặc định, Multi/All | Danh sách được parse và query đã nội suy |
| Constant | Literal có được dùng đúng ở mọi panel? | Query/request thực tế |
| Text box | Empty, normal, special chars, query cost | Request/error và dữ liệu trả về |
| Data source | UID backend có đổi? Query variable con có refresh? | Data source selector và Query Inspector |

**No options**, **No data** và **lỗi quyền/query** là ba tình trạng khác nhau. Nếu Prometheus chưa có `http_requests_total` thì Query variable service có thể rỗng dù Loki vẫn có checkout logs. Không suy “service không tồn tại” chỉ từ một variable.

Mẫu ghi kết quả tái hiện:

~~~text
Dashboard UID / panel / query refId:
Grafana/plugin version / organization / user role:
Data source name và UID:
Absolute time range / timezone:
Variable type, name, text, value, Multi/All:
Query trước nội suy:
Query sau nội suy quan sát được:
Error/status và data frames:
Transformations liên quan:
Kết luận hoặc điểm chưa xác minh:
~~~

Không chép credentials hoặc thông tin khách hàng nhạy cảm từ Inspector.

## 15. Hiệu năng, quyền và an toàn dữ liệu

### 15.1. Giảm tải variables động

Một chuỗi `environment → namespace → service → pod` có thể sinh nhiều query backend trước cả khi chạy queries trong panel. Khi mỗi dropdown có hàng nghìn options, dashboard dễ chậm.

- Scope options theo môi trường/service trước khi lấy pods.
- Không bật All khi không cần query hàng nghìn series.
- Dùng Refresh phù hợp, tránh làm mới danh sách tĩnh trên mọi time range change.
- Dùng Custom/Constant cho tập thật sự tĩnh; Query cho tập động có lợi ích thực.
- Kiểm tra thời gian query, request volume và rate limits khi chuyển sang production.

### 15.2. Variables không tạo ranh giới bảo mật

Ngay cả khi Custom chỉ liệt kê staging, người dùng có thể sửa URL hoặc các query khác trong phạm vi tài khoản. Quyền truy cập phải được thực thi bởi **Grafana data source permissions, organization, database roles, tenant isolation, backend ACLs và authentication/authorization**. Ẩn một dropdown không phải một quy tắc security.

- Constant không chứa secrets.
- Text box không là nơi nhập mật khẩu/PII nhạy cảm.
- Data source variable không cấp quyền vào backend mới.
- Query variable chỉ giúp chọn value; danh sách trả về vẫn phụ thuộc quyền của nguồn.

### 15.3. SQL interpolation cần được giới hạn

`:sqlstring` giúp tạo string literals hợp lệ nhưng không thay thế một API parameterized query tổng quát. `:raw` không escape; không dùng cho đầu vào tự do, tên bảng/cột tùy ý hoặc đoạn SQL do người xem nhập. Giữ database role chỉ đọc, quyền tenant, query limits và statement timeout phù hợp.

### 15.4. Variables và GitOps/provisioning

Khi dashboard được quản lý bằng JSON/provisioning:

1. Giữ Name ổn định vì các panel/link có tham chiếu trực tiếp.
2. Review query options, defaults, current values, refresh, Multi/All và Custom all value.
3. Xác minh các data source UID trên môi trường đích sau import.
4. Kiểm tra field overrides, panel expressions và data links vẫn dùng đúng text/value.
5. Thử dashboard đã import với phiên bản Grafana mục tiêu.

Đoạn **minh họa một phần** JSON, không phải dashboard có thể import trực tiếp:

~~~json
{
  "templating": {
    "list": [
      {
        "name": "environment",
        "label": "Môi trường",
        "type": "custom",
        "query": "staging,production",
        "current": {
          "text": "staging",
          "value": "staging"
        }
      },
      {
        "name": "team",
        "type": "constant",
        "query": "commerce",
        "current": {
          "text": "commerce",
          "value": "commerce"
        }
      }
    ]
  }
}
~~~

JSON schema, các trường mặc định và cách migrate có thể đổi theo Grafana version. Lấy cấu hình mẫu từ **chính dashboard đã được lưu trên phiên bản mục tiêu**, không dùng snippet rút gọn cho production.

## 16. Chẩn đoán lỗi phổ biến

| Triệu chứng | Khả năng lỗi | Phép thử/sửa |
| --- | --- | --- |
| Query variable service không có options | Sai data source, metric/label, permissions hoặc refresh | Xem variable query/preview và backend |
| Đổi environment nhưng service không đổi | Variable con không phụ thuộc cha hoặc stale | Kiểm tra filter, current value và refresh |
| Single có dữ liệu, Multi trả rỗng | Dùng `=` thay `=~` hoặc format sai | Kiểm tra matcher sau nội suy, dùng `:regex` |
| All chọn nhiều service ngoài ý định | Custom All regex quá rộng | Xem scope và số series thực; giới hạn filters |
| Custom không có option `canary` | Custom không tự sinh giá trị | Cập nhật cấu hình hoặc dùng Query nếu nên tự động |
| Text box `api.prod` khớp nhiều đối tượng | Regex metacharacter chưa escape | Kiểm tra literal/regex format |
| SQL lỗi dấu nháy khi chọn nhiều values | `:csv` hoặc quote `:sqlstring` hai lần | Dùng `IN (${service:sqlstring})` |
| Metrics source đổi nhưng Query service vẫn lấy staging | Query variable data source cố định | Cấu hình dependency theo `$metrics_source` |
| Đổi source làm một panel không có dữ liệu | Schema, metric names hoặc quyền khác | Xác minh source UID và query của panel đó |
| Panel dùng “Thanh toán”, backend chỉ có `payments` | Nhầm Text với Value | Kiểm tra option value và query |
| Dropdown có options nhưng panel báo 403 | Quyền backend query không tương ứng | Kiểm tra auth, role và data source permissions |
| Có data frames nhưng panel trống | Transformations/field types/visualization | So sánh raw frames với sau transform |
| Dashboard chậm khi bật All | Cardinality/query backend tăng | Thu hẹp scope, hạn chế selection/interval |
| URL mở sai lựa chọn | `var-...`, defaults hoặc current value khác | Kiểm tra sau khi tải dashboard |

**Quy trình khoanh vùng:** definition → options → current value → interpolation → data source UID → response → frames → panel. Đổi từng điều kiện một thay vì sửa cả dashboard khi có No data.

## 17. Bài thực hành A — chọn loại biến

Đội SRE cần tám biến:

| Yêu cầu | Bối cảnh |
| --- | --- |
| A1 | Chọn `staging` hoặc `production`, cùng một Prometheus |
| A2 | Chọn pod từ Kubernetes, thay đổi sau rollout |
| A3 | Dashboard nhóm `commerce` dùng chung literal team |
| A4 | Nhập một request ID để tìm log |
| A5 | Chọn hai Prometheus backends độc lập |
| A6 | Chọn level `info/warn/error` |
| A7 | Chọn các routes đang có traffic, thay đổi theo deploy |
| A8 | Nhập trace ID hoặc mở Tempo trace cụ thể |

**Câu hỏi:** chọn Query, Custom, Constant, Text box hoặc Data source, nêu một rủi ro khi dùng sai.

### Đáp án gợi ý

| Yêu cầu | Loại nên dùng | Lý do |
| --- | --- | --- |
| A1 | Custom | Hai môi trường được quản trị thủ công |
| A2 | Query | Pod options thay đổi theo telemetry |
| A3 | Constant | Một literal cố định |
| A4 | Text box | Tập request ID lớn, không làm dropdown |
| A5 | Data source | Thay chính backend |
| A6 | Custom | Tập level hữu hạn |
| A7 | Query | Routes là dữ liệu động |
| A8 | Text box hoặc data link trực tiếp | Tìm một giao dịch cụ thể |

Với A8, ưu tiên derived fields/data links nếu có; không tạo một Query variable liệt kê mọi trace ID. Các IDs có thể nhạy cảm và sampling/retention có thể làm danh sách thiếu. Không dùng variable như cơ chế cấp quyền Tempo.

## 18. Bài thực hành B — xây dashboard thử nghiệm

Điều kiện: Grafana có một Prometheus hoạt động; phần logs tùy chọn nếu có Loki. Không mặc định `http_requests_total` tồn tại, người học có thể thay bằng metric và labels thực.

**Các bước:**

1. Khảo sát trong Explore: chạy `up`, xác định nguồn và nhãn có dữ liệu.
2. Tạo Custom `environment`; thử staging và production.
3. Tạo Query `service` lấy label values từ một metric thật, thêm filter theo environment khi metric có nhãn đó.
4. Cho phép Multi nếu cần, thử một và hai services; xem Query Inspector xác nhận regex matcher.
5. Tạo Constant `team` nhưng chỉ dùng trong query nếu metric thật có label đó.
6. Tạo Text box `request_id`; nếu Loki có trường JSON, thử một ID mẫu không nhạy cảm và kiểm tra tình huống rỗng.
7. Nếu có hai Prometheus, tạo Data source `metrics_source` và chọn nguồn cho panel; kiểm tra Query service cũng cập nhật theo source.
8. Thử All, một nguồn thiếu telemetry và user role không có quyền (nếu có tài khoản kiểm thử).
9. Lưu và mở lại dashboard, xem defaults, current selections và các link.

**Ma trận kiểm thử:**

| Trạng thái | Cần xác minh |
| --- | --- |
| Một service | Query dùng đúng một value |
| Hai services | Regex OR hoặc danh sách literal đúng theo data source |
| All | Scope không vượt phạm vi mong muốn |
| Đổi source | UID đổi, Query variable con không giữ options stale |
| Request ID rỗng | Hành vi được giải thích rõ, không mở rộng logs vô tình |
| Request ID đặc biệt | Không chèn cú pháp sai hoặc query không kiểm soát |
| Variable Query không có options | Không tự kết luận service không tồn tại |
| URL có `var-service=payments` | Query thực dùng đúng value sau tải |
| User thiếu quyền | Backend/Grafana từ chối, variable không vượt quyền |

**Tiêu chí đạt:** giải thích tại sao chọn từng loại, phân biệt Value với Text, nêu được query sau nội suy và nguồn dữ liệu thật của ít nhất hai panel. Nếu không có Loki hoặc quyền cần thiết, ghi **chưa kiểm chứng** thay vì tự xác nhận PASS.

## 19. Checklist trước khi công bố dashboard

- [ ] Từng variable có Name, Label, mục đích và nguồn values rõ ràng.
- [ ] Query được dùng cho options động; Custom cho tập hữu hạn; Constant cho literal cố định.
- [ ] Text box có chính sách input/escaping, không dùng cho secrets hoặc chuỗi SQL thô.
- [ ] Data source variable đổi đúng backend thay vì bị nhầm với environment filter.
- [ ] Text/Value được kiểm tra khi nhãn hiển thị khác backend ID.
- [ ] Multi-value/All phù hợp với query language của **mọi panel** dùng biến.
- [ ] Custom All không mở rộng quyền hoặc phạm vi một cách vô ý.
- [ ] Refresh Query variable hợp lý và không làm dashboard quá chậm.
- [ ] Chained variables không giữ value cũ và không có dependency vòng.
- [ ] Query và variable đều dùng đúng data source UID sau switching.
- [ ] URL links/truy vấn không chứa token hoặc dữ liệu nhạy cảm.
- [ ] Đã phân biệt No data, No options và Permission Error.
- [ ] Query Inspector/Generated SQL xác nhận đúng interpolation và backend response.
- [ ] Data source permissions và backend ACLs bảo vệ dữ liệu, không phụ thuộc dropdown.
- [ ] Dashboard được lưu, tải lại, kiểm thử các lựa chọn và vai trò người dùng.
- [ ] Provisioning/GitOps được review trên Grafana version triển khai.

**Kết luận:** Query lấy options từ dữ liệu thật, Custom cho lựa chọn do tác giả quản trị, Constant giữ một giá trị cố định, Text box nhận input tự do và Data source đổi backend. Lựa chọn đúng giúp dashboard dễ bảo trì và giảm nhầm lẫn khi liên kết metrics–logs–traces trong quá trình phân tích sự cố.

## 20. Tài liệu tham khảo chính thức

- Grafana — Dashboard variables: https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/
- Grafana — Add and manage variables: https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/
- Grafana — Variable syntax và format options: https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/variable-syntax/
- Grafana — Prometheus template variables: https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/
- Grafana — PostgreSQL template variables: https://grafana.com/docs/grafana/latest/datasources/postgres/template-variables/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Explore inspector: https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/
- Grafana — Panel inspector: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/
- Grafana — Data sources: https://grafana.com/docs/grafana/latest/datasources/

Các ví dụ là **schema và dữ liệu minh họa**, không phải bằng chứng telemetry đã tồn tại trong môi trường người học. Khi triển khai, hãy xác minh Grafana/plugin version, metric/labels, data source UID, query result và quyền truy cập thực tế.


