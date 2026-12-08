# Vì sao biến hoặc trường bị ẩn không bảo vệ dữ liệu phía backend

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **ẩn giao diện** (hidden variable, hidden field, hidden panel) với **xác thực, phân quyền và kiểm soát dữ liệu** tại Grafana, data source và backend.
- Giải thích đường đi của một truy vấn từ dashboard/browser qua Grafana data source plugin hoặc query proxy tới Prometheus, Loki, Tempo và cách kết quả được render.
- Chỉ ra vì sao một biến `service` bị ẩn, một cột Table bị ẩn hoặc một panel không hiển thị không tự giới hạn những dữ liệu backend có thể trả.
- Phân tích rủi ro của URL parameters, dashboard JSON, query inspection, Explore, data links, share links và những điểm truy cập khác **theo quyền được cấp**.
- Hiểu ranh giới giữa Viewer/Editor/Admin, quyền trên dashboard/folder, quyền dùng data source, backend authorization và tenant isolation; biết khả năng phụ thuộc Grafana version/edition.
- Phân biệt credential được Grafana lưu cho kết nối backend với danh tính và quyền của từng người xem, tránh giả định backend luôn biết người dùng Grafana là ai.
- Thiết kế cách ly dữ liệu bằng quyền tại backend, data source/tenant separation, server-side policy, least privilege và kiểm thử âm tính.
- Thiết kế dữ liệu nhạy cảm an toàn trước khi thu thập vào metrics, logs, traces; không dùng Field override/Transformation như cơ chế xóa PII.
- Đánh giá rủi ro chia sẻ dashboard, snapshots, public/anonymous access, export/import và URL chứa thông tin nhạy cảm.
- Thực hành một ma trận thử nghiệm với dữ liệu giả lập và tài khoản hợp lệ để chứng minh chính xác ranh giới truy cập thay vì chỉ kiểm tra màn hình “có vẻ sạch”.

## 1. Tình huống mở đầu: ẩn bộ lọc không làm dữ liệu biến mất

Một nhóm có dashboard Grafana xem metrics của nhiều dịch vụ. Vì chỉ muốn nhóm vận hành checkout xem `checkout`, tác giả đặt variable:

~~~text
Name: service
Current value: checkout
Show on dashboard: Nothing / Hide (tùy phiên bản)
~~~

Trên màn hình không còn dropdown `Service`. Người xem tưởng dashboard đã “khóa” vào checkout. Nhưng một panel vẫn có truy vấn dạng:

~~~promql
sum by (service) (
  rate(http_requests_total{service=~"${service:regex}"}[5m])
)
~~~

Biến được **nội suy vào biểu thức truy vấn**; việc không hiển thị dropdown chỉ thay đổi một điều khiển giao diện. Nó không chứng minh backend chỉ cho phép đọc checkout. Nếu người dùng có một đường truy vấn hợp lệ tới những service khác, hoặc một URL/dashboard state cho phép thay biến trong phiên bản/cấu hình đang chạy, phạm vi kết quả có thể khác giá trị ẩn.

Một trường hợp thứ hai: Table truy vấn trả cột `customer_email`, nhưng tác giả dùng **Organize fields** hoặc **Field override** để không hiển thị cột. Màn hình chỉ còn `service`, `error_count`, `status`. Điều đó không chứng minh email không được backend truy vấn, không còn trong payload ở một bước xử lý, hoặc không thể xuất hiện qua một tính năng đã được cấp quyền.

**Nguyên tắc:** bảo vệ thông tin phải được thực thi ở nơi dữ liệu được **truy cập, lọc và cấp quyền**, không phải chỉ ở nơi dữ liệu được **vẽ lên màn hình**.

## 2. Ba khái niệm cần tách bạch

| Khái niệm | Câu hỏi trả lời | Ví dụ | Có phải ranh giới bảo mật? |
| --- | --- | --- | --- |
| **Ẩn giao diện** | Người xem nhìn thấy control/field/panel nào? | Hide variable, ẩn cột Table | **Không** |
| **Phân quyền trong Grafana** | Tài khoản được xem/sửa/dashboard/query data source nào? | Role, folder permission, data source permission nếu hỗ trợ | Có, trong phạm vi khả năng được cấu hình |
| **Authorization tại backend** | Truy vấn nào và dữ liệu tenant/service nào được phép trả? | Tenant access, token scope, trusted proxy | Có, nếu được áp dụng đúng |

### 2.1. Ẩn là điều chỉnh trải nghiệm

Ẩn giúp giảm nhiễu, tránh người dùng phải chọn một giá trị kỹ thuật, giữ dashboard gọn hoặc hỗ trợ một luồng đọc cụ thể. Ẩn không thay `allow/deny` trong authorization policy.

### 2.2. Dashboard permission không đồng nhất data permission

Một người được xem dashboard A chưa chắc được query mọi data source. Ngược lại, một người có quyền query data source có thể sử dụng những giao diện/truy vấn khác theo quyền, kể cả khi dashboard A chỉ vẽ một phần dữ liệu. Hai phạm vi quyền phải được đánh giá riêng.

### 2.3. Backend authorization mới quyết định dữ liệu nào thực sự được cấp

Nếu backend dùng một credential có quyền đọc mọi tenant, còn Grafana chỉ lọc bằng biến `environment=production`, chính backend credential đó có thể có phạm vi rộng hơn mục đích của dashboard. Cần làm rõ ai được phép gửi query, query đi qua đường nào và backend kiểm tra tenant/scope ra sao.

## 3. Dòng dữ liệu thực tế trong Grafana

~~~mermaid
flowchart TD
    U["Viewer / Browser"] --> D["Dashboard UI: variables, panels, links"]
    D --> Q["Truy vấn panel / data source plugin"]
    Q --> G["Grafana server / data source proxy hoặc plugin execution"]
    G --> P["Prometheus / metrics backend"]
    G --> L["Loki / logs backend"]
    G --> T["Tempo / traces backend"]
    P --> R["Query results / data frames"]
    L --> R
    T --> R
    R --> X["Transformations, field options, visualization"]
    X --> V["Những trường/series được vẽ"]
    S["Authorization tại backend + Grafana permissions"] -.-> G
    S -.-> P
    S -.-> L
    S -.-> T
~~~

Sơ đồ khái niệm; tuyến thực thi chính xác thay đổi theo data source plugin, việc có sử dụng proxy/server-side processing hay không và phiên bản Grafana. Không phải mọi bước đều chạy trên browser, nhưng điểm cốt lõi giống nhau: **một quyết định “không hiển thị” sau hoặc bên ngoài bước truy vấn không tự giảm quyền truy vấn ban đầu**.

### 3.1. Bước chọn giá trị

Variable, URL state và UI controls xác định bộ lọc sẽ được đưa vào truy vấn. Đây là các **đầu vào có thể thay đổi theo bối cảnh**, không phải policy bảo mật tin cậy.

### 3.2. Bước thực thi query

Grafana kiểm tra những quyền liên quan theo phiên bản/cấu hình, sau đó data source/plugin/backend xử lý yêu cầu bằng credentials tương ứng. Câu hỏi bảo mật là **có được phép truy vấn data source này, trên tenant/scope này và theo query này hay không**.

### 3.3. Bước hiển thị

Data frames, transformations, display settings và Table/Time series quyết định phần nào được nhìn thấy trên màn hình. Đến bước này, việc ẩn cột không thể quay ngược thời gian để làm một câu truy vấn backend chưa từng lấy cột đó.

## 4. Hidden variable chỉ ẩn control, không phải chính sách

Grafana variables có thể được cấu hình để hiển thị dropdown, chỉ hiện nhãn/giá trị hoặc không hiển thị tùy version. Một biến ẩn vẫn có thể được sử dụng trong panel queries, titles, links hoặc expressions.

### 4.1. Ví dụ

~~~text
Variable: environment
Current: production
Visibility: hidden

Query:
http_requests_total{environment="$environment"}
~~~

Khi dashboard chạy, Grafana có thể nội suy `$environment` thành `production`. Điều đó cho biết query hiện tại đang lọc production; **nó không chứng minh user không có quyền query staging**.

### 4.2. Variable state và URL

Grafana dashboard URLs thường có các tham số dạng:

~~~text
/d/overview123/service-overview?var-environment=production&var-service=checkout
~~~

Tùy loại biến, phiên bản và chính sách dashboard, giá trị truyền qua URL có thể tác động tới biến được dùng trong query. **Không nên dựa vào việc một kiểu biến cụ thể có/không nhận URL overrides để kết luận được bảo vệ**: nếu dashboard, data source hoặc backend còn một lối truy cập hợp lệ có phạm vi rộng thì vẫn cần authorization.

### 4.3. Constant và Text box không phải khóa truy cập

Một `Constant` có giá trị cố định có thể giúp giảm lỗi cấu hình; một `Text box` cho nhập scope linh hoạt. Cả hai đều là cấu hình query. Kể cả khi không sửa được một constant trong một giao diện, backend vẫn cần áp đúng quyền đối với người gọi và nguồn dữ liệu.

### 4.4. Giá trị mặc định khác giới hạn bắt buộc

`service=checkout` làm **default** không đồng nghĩa “tài khoản chỉ có quyền checkout”. Một default hữu ích cho UX; một policy phải thực thi trong Grafana/backend theo cơ chế không thể bị người xem vượt bằng cách sửa đầu vào.

## 5. Hiding trong Table: lớp trình bày, không phải xóa dữ liệu

Table có thể nhận một data frame:

| service | http_status | request_count | customer_email |
| --- | ---: | ---: | --- |
| checkout | 500 | 3 | test-user@example.invalid |
| payment | 200 | 8 | another@example.invalid |

Sau khi ẩn cột `customer_email`, màn hình còn:

| service | http_status | request_count |
| --- | ---: | ---: |
| checkout | 500 | 3 |
| payment | 200 | 8 |

Không thể suy ra rằng email đã được loại tại nguồn. Query ban đầu vẫn có thể đã truy xuất trường đó.

### 5.1. Các cách ẩn thường gặp

- **Organize fields:** đổi tên/sắp xếp/ẩn field trong kết quả hiển thị.
- **Filter fields by name:** chọn các fields đi tiếp trong pipeline transformation.
- **Field overrides:** điều chỉnh kiểu hiển thị; một số visualizations có options để ẩn giá trị/series.
- **Hide series:** không vẽ một series trên Time series nhưng query có thể vẫn lấy nó.
- **Dashboard/panel visibility:** không hiện một panel cụ thể trên màn hình.

Các tính năng trên có thể tác động các bước xử lý khác nhau tùy plugin/version, **không có tính năng nào mặc nhiên là row-level hoặc column-level authorization**.

### 5.2. “Trường không còn thấy trong Table” không chứng minh an toàn

Tùy luồng thực thi, dữ liệu gốc có thể đã được backend truy vấn rồi gửi tới một bước phía Grafana hoặc browser trước khi transformation loại field. Không khẳng định mọi phiên bản luôn chuyển toàn bộ dữ liệu gốc tới browser; cần xác minh pipeline cụ thể. Dù có bước lọc server-side, chỉ nên tin đó là ranh giới bảo mật nếu chính kiến trúc và quyền đã bảo đảm điều ấy.

### 5.3. Cách đúng với cột nhạy cảm

Nếu panel không có nhiệm vụ xem email, **không query email**. Ví dụ một bảng lỗi vận hành chỉ nên lấy `service`, `status_class` và số liệu tổng hợp. Nếu trường nhạy cảm cần được bảo vệ khỏi người không có quyền, thực thi kiểm soát tại hệ thống chứa dữ liệu hoặc một backend/proxy có authorization, không phụ thuộc vào việc ẩn cột trong Grafana.

## 6. Query Inspector và các đường quan sát ngoài panel

Người dùng có thể chỉ nhìn thấy visualization. Nhưng tùy quyền và khả năng của phiên bản, dữ liệu hoặc biểu thức truy vấn còn có thể được quan sát qua:

- Panel inspect / query inspector / data view.
- Grafana Explore và các query editors.
- Dashboard JSON và cấu hình queries/variables khi tài khoản được xem/export.
- Data links và dashboard links có tham số.
- Các APIs được Grafana cho phép sử dụng.
- Truy cập trực tiếp backend, **nếu** người dùng có network access và credentials phù hợp.

### 6.1. Không phải mọi Viewer đều có mọi lối trên

Khả năng Inspect, Explore, chỉnh query, gọi API và export dashboard phụ thuộc roles, permissions, plugin và Grafana edition/version. **Không được mặc định rằng mỗi Viewer có thể đọc mọi raw response**, nhưng cũng **không được dùng việc một nút bị ẩn làm bằng chứng backend đã deny**.

### 6.2. Quyền đối với datasource mới là câu hỏi

Nếu một tài khoản hợp lệ có quyền query data source rộng, một dashboard chỉ hiển thị checkout không hạn chế mọi truy vấn mà tài khoản đó có thể thực hiện. Ngược lại, nếu datasource permission/backend scope chặn đúng tenant, sửa biểu thức hoặc URL không được làm dữ liệu ngoài scope xuất hiện.

### 6.3. Cách kiểm chứng

Trong một môi trường thử nghiệm được cấp quyền, dùng hai tài khoản A/B với phạm vi rõ, xem **truy vấn thực và dữ liệu trả về** theo từng role. Không dựa vào screenshots của panels hoặc việc nút Edit/Explore có mặt hay không.

## 7. Dashboard permissions, folder permissions và data source permissions

Grafana có nhiều lớp quyền; phạm vi và mức chi tiết phụ thuộc phiên bản, edition và cấu hình RBAC.

| Lớp | Điều kiểm soát điển hình | Không tự đảm bảo |
| --- | --- | --- |
| Dashboard/folder | Ai được xem/sửa nội dung dashboard/folder | Giới hạn mọi dữ liệu một data source có thể cung cấp |
| Organization và basic roles | Quyền cơ bản của Viewer/Editor/Admin trong org | Tách tenant dữ liệu nếu backend dùng chung credential |
| RBAC/fine-grained permissions khi có | Quyền trên resources/actions cụ thể | Backend tenant policy nếu không được cấu hình |
| Data source permission khi được hỗ trợ/cấu hình | Ai được query, edit, manage data source | Lọc từng row/service trong một data source rộng |
| Backend credentials/tenancy | Dữ liệu backend trả cho credential/tenant | Cấu hình dashboard đúng hoặc không rò PII qua logs |

### 7.1. Tên role không đủ để suy phạm vi

`Viewer` cho biết một vai trò trong Grafana, không cho biết token backend đang có quyền gì. Ngay cả hai Viewers cũng có thể được cấp quyền khác nhau qua org, team, folder, data source hoặc tenant.

### 7.2. Hạn chế theo edition

Một số khả năng fine-grained data source permissions/RBAC/LBAC có thể phụ thuộc Grafana OSS, Enterprise, Cloud, phiên bản và plugin. Khi triển khai cần đọc tài liệu **đúng phiên bản/edition và license**. Không hứa một tính năng có mặt chỉ vì thấy nó trong tài liệu phiên bản khác.

### 7.3. Thực thi nguyên tắc quyền tối thiểu

Cấp đủ quyền xem những dashboards và nguồn dữ liệu phục vụ công việc. Nếu nhóm chỉ cần theo dõi checkout production, hãy cấp quyền ở datasource/backend phù hợp; không trao token có quyền đọc mọi tenant rồi dựa vào hidden variable để thu hẹp.

## 8. Shared data source credential: điểm dễ bị hiểu nhầm

Trong nhiều thiết lập, data source được Grafana cấu hình bằng **một credential của service account**. Nhiều người dùng Grafana có thể gửi queries qua data source đó, nhưng backend nhận diện credential chung chứ không tự biết mỗi người là Viewer A hay Viewer B.

~~~mermaid
flowchart TD
    A["Viewer A — checkout"] --> G["Grafana data source"]
    B["Viewer B — payment"] --> G
    G --> C["Shared backend credential"]
    C --> D["Metrics/logs/traces backend"]
    D --> E["Data allowed for that credential"]
    F["Dashboard variable: service=checkout"] -.-> G
    P["Grafana authorization"] -.-> G
    Q["Backend tenant / resource authorization"] -.-> D
~~~

### 8.1. Nếu credential đọc quá rộng

Ngay cả khi A và B được đưa tới các dashboards khác nhau, backend có thể cho credential chung đọc mọi service. Độ rộng quyền thực tế phụ thuộc kết hợp **quyền query data source trong Grafana và quyền credential ở backend**.

### 8.2. Nếu cần quyền theo từng người dùng

Một số kiến trúc có thể dùng identity propagation, per-user credentials, trusted gateway hoặc data source permissions phù hợp. Không giả định Grafana tự chuyển danh tính người dùng đến mọi backend: phải xác minh plugin/authentication mode hỗ trợ gì và backend thực thi ra sao.

### 8.3. Không chọn credential toàn quyền chỉ để tiện phát triển dashboard

Tạo service accounts/backend tokens theo scope tối thiểu, có rotation/auditing; kiểm tra tài khoản được cấp phép truy vấn loại dữ liệu nào. Nếu cần nhiều tenant thật sự tách biệt, ưu tiên backend tenant boundaries và cấu hình datasource/proxy không để người dùng tự chọn tenant trái phép.

## 9. Bảo vệ dữ liệu metrics trong Prometheus hoặc backend tương thích

PromQL dùng labels để **chọn dữ liệu**:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service="checkout"
    }[5m]
  )
)
~~~

Selector `service="checkout"` không phải một policy bất biến. Nó chỉ nói query này đang yêu cầu checkout.

### 9.1. Biến đổi giá trị không tạo quyền

Nếu panel dùng:

~~~promql
sum by (service) (
  rate(http_requests_total{service=~"${service:regex}"}[5m])
)
~~~

thì `:regex` giúp nội suy biến hợp lệ, **không** làm những service không được phép trở nên bị từ chối ở backend.

### 9.2. Prometheus không có row-level RBAC mặc định theo arbitrary labels

Prometheus server gốc có cơ chế bảo vệ endpoints qua mạng/xác thực proxy tùy thiết lập, nhưng không nên giả định nó thực thi quy tắc “user A chỉ được query label `service=checkout`” ở mọi API. Với môi trường cần phân tách dữ liệu, sử dụng kiến trúc/tầng xác thực proxy hoặc metrics backend nhiều tenant có chính sách scope phù hợp.

### 9.3. Một backend nhiều tenant cần enforcement thực

Với các hệ thống metrics đa tenant tương thích PromQL, authorization có thể dựa trên tenant token, namespace, policy, federation hoặc gateway. Quyết định dựa trên loại backend đang triển khai, không chỉ query filter.

### 9.4. Data minimization cho metrics

Không đưa email, user ID, session ID hoặc trace ID vào metric labels có cardinality lớn. Labels có thể xuất hiện trong query results, series metadata hoặc thông qua các chức năng truy vấn đã được cấp quyền. Hạn chế thu thập dữ liệu định danh ngay từ instrumentation.

## 10. Loki: stream selector khác tenant authorization

LogQL selector:

~~~logql
{service_name="checkout",environment="production"} |= "ERROR"
~~~

giới hạn **những log streams được query**. Nó không tự đảm bảo backend sẽ từ chối một truy vấn hợp lệ khác của người dùng đã được cấp quyền.

### 10.1. Dữ liệu log nhạy cảm hơn metric

Log có thể chứa request headers, stack traces, payload, error messages, session identifiers hoặc PII. Dù Table/Logs panel ẩn một field, dữ liệu gốc có thể vẫn tồn tại trong Loki hoặc nơi lưu log trước đó.

### 10.2. Multi-tenancy của Loki

Loki hỗ trợ cơ chế tenant ID (thường liên quan đến header `X-Scope-OrgID` ở lớp request theo cấu hình). Việc **xác thực danh tính và quyết định tenant nào được phép** cần do thành phần đáng tin cậy (gateway/reverse proxy/auth layer) thực thi phù hợp hệ thống.

**Không** cho client tùy ý chỉ định tenant header rồi coi đó là quyền hợp lệ. Không xây isolation bằng variable `tenant` trong dashboard.

### 10.3. Cùng service name ở hai tenants

Hai tenant có thể đều có `service_name="checkout"`. Nếu credential/backend access rộng và chỉ lọc bằng `service_name`, selector không đủ định danh tenant. Tenant được kiểm soát tại backend/auth gateway, không chỉ bằng label.

### 10.4. Redaction phải làm trước thời điểm truy cập không được phép

Nếu không muốn Viewer nhận email hoặc token trong logs, hãy cân nhắc:

- Không ghi thông tin đó ở ứng dụng.
- Mask/redact ở collector/ingestion pipeline trước khi lưu trữ.
- Tách streams/tenants hoặc data source có policy thích hợp.
- Áp dụng quyền/query restrictions ở hệ thống được tin cậy.

Ẩn parsed field trong Grafana chỉ phục vụ hiển thị.

## 11. Tempo: ẩn span attributes không bảo vệ trace

Trace có thể chứa:

- `resource.service.name` và `deployment.environment`.
- HTTP URL/route, status code.
- Database statement hoặc các tags của dependency.
- Baggage/attributes do instrumentation thêm vào.
- IDs và metadata có thể cần quản trị quyền riêng tư.

Ví dụ TraceQL:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

Truy vấn lọc span theo service, không tự tạo policy chỉ cho phép checkout.

### 11.1. Trace ID link không đồng nghĩa authorization

Data link từ metrics/logs sang Tempo có thể truyền trace ID. Backend vẫn phải kiểm tra người gọi có quyền truy cập trace thuộc tenant/scope đó hay không. Không coi trace ID là một capability token có quyền truy cập mặc định, cũng không cho rằng nó đã được bí mật hóa chỉ vì không hiện trong Table.

### 11.2. Kiểm soát dữ liệu trước khi ghi trace

Các span attributes có thể chứa dữ liệu định danh hoặc nội dung nhạy cảm nếu instrument sai. Hãy sanitize/allowlist attributes ở instrumentation hoặc collector, định nghĩa retention và quyền theo tenant trước khi chúng được gửi tới backend.

### 11.3. Metrics, logs và traces có thể có quyền khác nhau

Một người được xem request rate không mặc nhiên được đọc payload logs hoặc span attributes. Cần xem xét dữ liệu và permission của từng nguồn độc lập.

## 12. URL và dashboard variables: vì sao không thể tin đầu vào

Dashboard state thường được truyền qua URL và giao diện; một link ví dụ:

~~~text
/d/example-uid/service-health?var-environment=production&var-service=checkout&from=now-1h&to=now
~~~

Trong bài lab, chúng ta có thể kiểm tra nếu thay biến trong URL thì dashboard/query phản ứng ra sao. Nhưng **khả năng sửa URL không đồng nghĩa người dùng chắc chắn đọc được dữ liệu ngoài quyền**: điều đó phụ thuộc Grafana authorization/backend policy.

### 12.1. Không coi URL values là danh tính đáng tin cậy

`var-team=payments` hay `var-tenant=alpha` là input, không phải một identity assertion được backend tin cậy. Chính sách tenant cần gắn với authenticated principal hoặc credential đã được xác minh.

### 12.2. Không để dữ liệu nhạy cảm trong URL

URL có thể bị lộ qua:

- Browser history.
- Reverse proxy/access logs.
- Tính năng chia sẻ link.
- Screenshot, ticket hoặc chat.
- Một số hệ thống telemetry ghi query string.

Chỉ truyền các selector không nhạy cảm, time range và context cần thiết; tránh token, mật khẩu và PII.

### 12.3. Dashboard link không phải lối vượt quyền

Link chỉ điều hướng. Trang đích/data source vẫn cần kiểm tra quyền. Nếu một người không có quyền dữ liệu đích, hệ thống nên deny hoặc không trả dữ liệu dù URL chứa mọi biến hợp lệ.

## 13. Kịch bản sự cố: dashboard chỉ hiện checkout nhưng backend trả toàn fleet

**Giả định trong lab được cấp quyền:** backend Prometheus có metrics của checkout và payment. Grafana data source dùng một credential cho phép query cả hai service.

Thiết kế ban đầu:

~~~text
Viewer A: người dùng chỉ được giao kiểm tra checkout
Dashboard: Service health — Checkout
Hidden variable: service = checkout
Panel query: http_requests_total{service="$service"}
Data source credential: đọc cả checkout và payment
~~~

### 13.1. Điều dashboard chứng minh được

Panel đang hiển thị checkout ở lựa chọn hiện tại. Nó **không** chứng minh Viewer A bị backend hạn chế vào checkout.

### 13.2. Kiểm tra đúng

Trong môi trường thử nghiệm, administrator tạo tài khoản test Viewer A và tập dữ liệu A/B giả lập. Kiểm tra người xem được phép query phạm vi nào qua các đường Grafana/data source có sẵn cho role đó. Không thử trên tenant hoặc dữ liệu người dùng không được cấp phép.

### 13.3. Sửa thiết kế

- Tách data source/credential theo phạm vi được phép, hoặc dùng backend policy hỗ trợ tenant/label isolation thật.
- Chặn truy cập không được phép tại data source/gateway/backend.
- Giữ hidden variable chỉ để trải nghiệm mặc định.
- Kiểm thử lại bằng tài khoản hạn quyền.

### 13.4. Kết luận

Ẩn `service` chỉ làm dashboard trông cố định. **Quyền truy cập phải được xác định bởi authenticated identity và policy**, không bởi trạng thái control.

## 14. Kịch bản sự cố: cột bị ẩn nhưng query vẫn yêu cầu PII

Giả định backend trả log JSON:

~~~json
{
  "service": "checkout",
  "status": 500,
  "error_code": "PAYMENT_TIMEOUT",
  "customer_email": "lab-user@example.invalid"
}
~~~

Tác giả tạo Table rồi ẩn field `customer_email`. Người xem chỉ thấy service/status/error_code.

### 14.1. Vấn đề

Trong thiết kế này, email vẫn được truy vấn và có thể hiện diện trong một giai đoạn xử lý hoặc log backend. Cấu hình ẩn cột không phải cơ chế bảo đảm loại trừ trường nhạy cảm.

### 14.2. Thiết kế đúng hơn

Một dashboard vận hành chỉ cần:

~~~text
service | error_code | count | first_seen | last_seen
~~~

Tạo truy vấn hoặc pipeline chỉ xuất dữ liệu tổng hợp cần thiết; kiểm tra backend không ghi/không trả email cho role không đủ quyền. Nếu log gốc chứa PII, cần redaction ở nguồn/ingest và access policy riêng cho dữ liệu gốc.

### 14.3. Điều cần kiểm thử

- Query thực được gửi tới data source.
- Cấu trúc kết quả mà tài khoản Viewer được phép nhận.
- Các tính năng export/Inspect theo quyền.
- Tình trạng email trong data source và retention.
- Kết quả của tài khoản không có quyền dữ liệu gốc.

Không tuyên bố bảo vệ PII chỉ vì ảnh chụp Table không có cột email.

## 15. Hiding không đồng nghĩa obfuscation hay encryption

Ba khái niệm hoàn toàn khác:

| Biện pháp | Tác dụng | Ví dụ |
| --- | --- | --- |
| Hide field | Không vẽ một cột/series trong visualization | Table không hiện `email` |
| Mask/redact | Thay hoặc loại một nội dung theo policy trước khi phát hành dữ liệu | `user@example.invalid` → `[REDACTED]` |
| Encrypt | Bảo vệ bí mật dữ liệu khi lưu/truyền với khóa và quản lý quyền phù hợp | TLS, storage encryption |

### 15.1. Mask ở UI vẫn có thể quá muộn

Nếu browser đã nhận full payload và chỉ vẽ `***`, người có quyền truy cập payload vẫn có thể nhìn thấy dữ liệu gốc. Mask/redact phải nằm ở **ranh giới đáng tin cậy trước khi dữ liệu đến nơi không được phép**.

### 15.2. Encryption at rest không thay authorization

Backend có thể mã hóa dữ liệu trên disk nhưng khi xử lý query hợp lệ vẫn trả nội dung giải mã theo quyền credential. Cần cả encryption, authentication, authorization và data minimization.

### 15.3. Data minimization là lớp bảo vệ đầu tiên

Một trường không được thu thập/ghi log thì không thể bị lộ qua Grafana từ nguồn đó. Với metrics, dùng labels ít cardinality; với logs/traces, allowlist fields và loại bí mật ở instrumentation/collector.

## 16. Những lớp phòng vệ thực sự cần thiết

Một dashboard có thể gọn gàng nhờ ẩn controls, nhưng hệ thống bảo vệ cần nhiều lớp phối hợp.

### 16.1. Xác thực người dùng

Mỗi người dùng hoặc service account cần danh tính được xác minh qua cơ chế phù hợp: SSO/OIDC/SAML (theo tính năng triển khai), login hoặc một identity provider đáng tin cậy. Xác thực trả lời **ai đang gửi yêu cầu**, chưa trả lời **được phép xem gì**.

### 16.2. Quyền trên Grafana resources

Cấp quyền tối thiểu cho:

- Dashboard/folder.
- Organization hoặc tenant workspace tương ứng.
- Data sources và thao tác Query/Edit/Manage nếu phiên bản/edition hỗ trợ.
- Explore/API/service accounts.
- Alerting và các tài nguyên khác khi cần.

Đừng chỉ nhìn role label Viewer/Editor; xem effective permissions theo cả grants từ team/org/folder.

### 16.3. Backend resource/tenant enforcement

Backend hoặc trusted gateway phải giới hạn credential tới dữ liệu được phép. Với hệ thống nhiều tenant, dùng tenancy model và token/identity đã được backend xác minh.

### 16.4. Lọc trước khi dữ liệu bị cấp cho người không có quyền

Nếu chính sách cấm đọc một field/stream/trace, hãy chặn ở điểm truy xuất đáng tin cậy hoặc tách dữ liệu ngay từ ingestion. Client-side filters, CSS, query literals hay panel overrides không đủ.

### 16.5. Kiểm toán và thử negative cases

Lưu những hoạt động quan trọng theo năng lực hệ thống, giám sát các lần bị từ chối và rà soát query scope bất thường. Quan trọng hơn: kiểm thử rằng tài khoản A **không thể** nhận dữ liệu B ngay cả khi input bị thay đổi trong những giao diện được phép.

## 17. Phân quyền theo nguồn dữ liệu hay theo hàng/nhãn?

Hai nhu cầu có bản chất khác nhau:

1. **Data source-level:** Viewer A không được query data source Production Logs.
2. **Row/label/tenant-level:** Viewer A được query một data source nhưng chỉ được thấy service/tenant A.

### 17.1. Data source-level control

Nếu mỗi tenant có datasource riêng và credential riêng, tổ chức có thể cấp quyền theo data source cùng backend policy. Đây thường là cách tách đơn giản khi không cần kết hợp dữ liệu giữa tenants.

Ví dụ:

~~~text
Grafana data source A → credential tenant A → backend data A
Grafana data source B → credential tenant B → backend data B
~~~

Nhưng nếu cùng một user có quyền query cả A và B, một hidden variable ở dashboard A vẫn không giới hạn quyền của user đó tại datasource B.

### 17.2. Row/label/tenant-level control

Khi một datasource phục vụ nhiều tenants, cần backend enforce tenant hoặc một chính sách lọc ràng buộc với principal. Tính năng như **label-based access control (LBAC)** có thể tồn tại trong một số Grafana Enterprise/Cloud và các plugin/backend nhất định; phạm vi hỗ trợ, execution path và license phải được kiểm chứng.

**Không coi mọi biểu thức label filter hay ad hoc variable trong dashboard là LBAC.** Chính sách phải được cấu hình ở lớp enforcement được tài liệu của sản phẩm xác nhận và không phụ thuộc vào giá trị do client tự gửi.

### 17.3. Quyền theo cột/field

Nếu một log field cần quyền đặc biệt, cân nhắc lưu ở nguồn riêng, tách stream hoặc xử lý field theo policy tại ingestion/backend. Grafana Table hide là presentation control, không thay column-level security thực tế.

### 17.4. “Deny” phải có thể kiểm chứng

Một test thành công không phải “không thấy trường B ở panel A”. Test đúng là: **tài khoản chỉ có quyền A không nhận được dữ liệu B thông qua những chức năng truy vấn mà hệ thống cho phép tài khoản đó sử dụng**.

## 18. Thiết kế trusted proxy hoặc gateway

Trong kiến trúc có reverse proxy/gateway, có thể thực thi:

~~~mermaid
flowchart LR
    U["Authenticated user"] --> G["Grafana"]
    G --> A["Trusted query/auth gateway"]
    A --> I["Identity + entitlement lookup"]
    I --> P{"Allowed tenant/resource?"}
    P -->|Yes| D["Metrics / Logs / Traces backend"]
    P -->|No| X["Deny request"]
    D --> R["Only authorized result"]
    R --> G
~~~

Sơ đồ là mô hình nguyên tắc, không phải hướng dẫn cấu hình cụ thể cho một vendor. Quan trọng nhất là:

- Gateway xác minh caller, credential và policy.
- Tenant ID hoặc filter bắt buộc do phía đáng tin cậy quyết định.
- Client không thể tự khai tenant mới bằng một header/parameter để được cấp quyền.
- Backend không mở đường truy cập ngoài gateway khi policy yêu cầu đi qua nó.
- Audit log ghi đủ thông tin cần thiết nhưng không chứa bí mật hoặc payload nhạy cảm.

### 18.1. Tránh “lọc bằng string replacement”

Một proxy tự nối thêm selector vào query text dễ bị lỗi khi query phức tạp, subqueries hoặc query language thay đổi. Sử dụng cơ chế enforcement chính thức của backend/plugin/gateway hoặc một lớp được thiết kế và kiểm thử như security boundary; không dựa vào regex thay thế chuỗi tùy tiện.

### 18.2. Không tin tenant header tự khai

Nếu backend dùng tenant header, thành phần nhận request phải kiểm tra chính xác ai được phép mang tenant ID đó. Một trình duyệt hoặc người dùng không nên được phép tự chọn một tenant khác qua query string/header và coi đó là quyền.

## 19. Public dashboards, anonymous access và snapshots

Chia sẻ dashboard có nhiều chế độ; mỗi chế độ có những rủi ro khác nhau tùy Grafana version/edition/configuration.

### 19.1. Chia sẻ link trong hệ thống

Một URL tới dashboard nội bộ thường **không tự cấp quyền**. Người nhận còn cần xác thực và quyền phù hợp. Nhưng URL có thể mang biến service/environment/time range, nên tránh thông tin nhạy cảm trong query parameters.

### 19.2. Anonymous access

Nếu Grafana instance được cấu hình anonymous access, phải định nghĩa rõ anonymous role và data source scope. Không mặc định rằng chỉ vì dashboard có hidden variables thì khách ẩn danh không thể query ngoài khung hiển thị.

### 19.3. Public sharing

Một số Grafana deployments hỗ trợ cơ chế public/external sharing giới hạn giao diện và khả năng truy cập theo chế độ. Cần xác minh **dữ liệu và query nào được công bố**; đừng suy từ việc các controls không hiện rằng dữ liệu nền vẫn bí mật.

### 19.4. Snapshots

Snapshot có thể chứa hoặc cố định dữ liệu đã được chia sẻ tại thời điểm tạo, tùy tính năng/chế độ. Sau khi đã công bố ảnh/snapshot hoặc gửi cho bên ngoài, việc xóa panel/ẩn field trên dashboard gốc **không đảm bảo thu hồi các bản sao đã tải hoặc cache**.

### 19.5. Embedded dashboards

Iframe hoặc nhúng vào portal vẫn phải tuân thủ mô hình auth, cookies/SSO, CORS/CSP và quyền data source liên quan. Chỉ ẩn menu của Grafana hoặc nhúng UI không biến dữ liệu thành “chỉ portal được xem”.

### 19.6. Checklist trước khi chia sẻ ngoài nhóm

- Người nhận là ai và đã xác thực chưa?
- Họ được query data sources nào?
- URL có secrets/PII không?
- Dashboard có panels hoặc data links đến dữ liệu nhạy cảm không?
- Đang dùng authenticated link, public view, anonymous hoặc snapshot?
- Có thể thu hồi link/quyền và xử lý bản sao đã xuất không?

## 20. Dashboard JSON, provisioning và các bản sao cấu hình

Dashboard JSON có thể chứa:

- Data source references và panel queries.
- Biến, giá trị mặc định, labels, links và transformations.
- Titles, descriptions và annotations.
- Tham số liên quan tới service/environment.

Một dashboard JSON được export không đồng nghĩa có credential bí mật ở dạng rõ; nhiều trường kết nối có cơ chế secure storage riêng. Tuy nhiên **không nên đặt secrets trong queries, variable defaults, URLs hoặc dashboard metadata** vì chúng có thể hiện diện trong bản export.

### 20.1. Ẩn variable không nhất thiết ẩn tên hoặc giá trị khỏi definition

Việc control không hiện không có nghĩa cấu hình variable đã biến mất khỏi dashboard definition. Người có quyền xem/export/edit JSON tương ứng có thể biết các giá trị/queries mà họ được phép tiếp cận.

### 20.2. Provisioning có thể ghi đè thay đổi UI

Khi dashboard được quản lý từ Git/file/provisioning, sửa một panel hoặc ẩn field trong UI có thể không tồn tại sau lần sync. Những quyết định bảo mật phải được quản lý ở nguồn cấu hình và backend policy, không phụ thuộc vào thay đổi giao diện tạm thời.

### 20.3. UID là định danh, không phải secret

Dashboard UID, data source UID, folder UID và trace ID không nên tự được coi là bí mật tạo quyền. Biết identifier không đủ để được cấp dữ liệu nếu authorization được thiết kế đúng; ngược lại, ẩn identifier cũng không giải quyết việc quyền backend quá rộng.

## 21. Alerting và reporting không nhất thiết giống panel hiển thị

Một panel có thể đã ẩn field hoặc series, nhưng rule/query dùng cho alert hoặc report có thể là một cấu hình khác:

- Alert rules có thể có data source và query riêng.
- Reporting có thể render dashboard/snapshot theo quyền dịch vụ khác.
- Data links có thể mở nguồn với selector rộng hơn.
- Scheduled export hoặc automation có thể dùng một service account có scope khác.

### 21.1. Không suy cảnh báo dùng cùng hidden fields

Ẩn một series trên Time series không có nghĩa rule alert đã bỏ series đó, cũng không chứng minh alert notifications sẽ không chứa label nhạy cảm. Cần kiểm tra alert rule, annotation templates và notification payload riêng.

### 21.2. Service accounts cần quyền tối thiểu

Tài khoản dùng cho provisioning, reporting hoặc automated queries có thể được trao quyền rộng để chạy nền. Giới hạn token, scope, rotation và nơi lưu output. Không dùng token admin cho công việc chỉ cần đọc một tenant.

### 21.3. Kiểm tra người nhận báo cáo

Nếu email/chat report được gửi ra ngoài nhóm, kiểm tra ai nhận và dữ liệu nào được đưa vào hình, bảng hoặc link. Việc loại một cột khỏi dashboard không tự loại PII khỏi một export/report khác.

## 22. Phân loại dữ liệu trước khi cho dashboard truy cập

Một kế hoạch an toàn cần phân biệt mức độ nhạy cảm và cách sử dụng.

| Loại dữ liệu | Ví dụ | Cách xử lý ưu tiên |
| --- | --- | --- |
| Public/operational aggregate | Requests/s của service public | Dashboard theo quyền phù hợp |
| Internal infrastructure metadata | Instance IP, namespace, cluster | Giới hạn người cần biết |
| Sensitive application detail | User email, account identifier, request body | Không thu thập tràn lan; redact/split access |
| Credentials/secrets | Authorization header, API token | Không ghi vào telemetry, rotation khi lộ |
| Security events | Authentication failures, access logs | Quyền hẹp, audit và retention |

### 22.1. Logs/traces có thể thay đổi mức nhạy cảm

Một dashboard metrics chỉ có request count. Khi thêm data link sang raw logs, bề mặt truy cập có thể chuyển thành payload hoặc stack traces chứa PII. Quyền logs cần được cân nhắc riêng dù link nằm trên panel không nhạy cảm.

### 22.2. Data minimization theo vòng đời

Áp dụng ở:

1. Instrumentation (không ghi giá trị không cần thiết).
2. Collector/pipeline (sanitize, drop/redact).
3. Storage/tenant (separation, retention).
4. Query/API (authorization, audit, limits).
5. Presentation/export (least exposure, controlled sharing).

**Presentation là lớp cuối cùng, không nên là lớp bảo vệ đầu tiên hoặc duy nhất.**

## 23. Phương pháp kiểm thử an toàn với dữ liệu giả lập

Tạo hai bộ dữ liệu thử nghiệm được cấp phép:

~~~text
Tenant A / Service checkout:
  http_requests_total{service="checkout",test_tenant="alpha"} = ...
  log: {"service":"checkout","case":"ALPHA_TEST"}

Tenant B / Service payment:
  http_requests_total{service="payment",test_tenant="beta"} = ...
  log: {"service":"payment","case":"BETA_TEST"}
~~~

`test_tenant` ở đây chỉ là nhãn dữ liệu mô phỏng để kiểm tra; **tenant thật phải được backend/gateway enforce**, không chỉ gắn label.

### 23.1. Dùng tài khoản thử có phạm vi xác định

- `viewer_alpha`: chỉ được phép đọc A.
- `viewer_beta`: chỉ được phép đọc B.
- `admin_test`: được cấp quyền kiểm tra cấu hình trong môi trường lab.

Không dùng tài khoản người thật hay tenant production của bên khác để thử vượt quyền.

### 23.2. Kiểm thử tích cực

`viewer_alpha` mở dashboard A và thấy metrics/logs A. Query được backend cho phép; links hoạt động đúng.

### 23.3. Kiểm thử âm tính

Với những đường truy vấn được chính sách lab cho phép sử dụng, thử yêu cầu tài nguyên thuộc B. **Kỳ vọng:** bị từ chối hoặc không nhận bất kỳ dữ liệu B nào. Không coi việc dropdown B không hiển thị là đủ.

### 23.4. Kiểm thử biến/field bị ẩn

Ẩn variable `service` và field `case` rồi so:

- Query được gửi tới backend.
- Quyền data source theo từng tài khoản.
- Dữ liệu có/không có ở response theo authorization.
- Hiển thị cuối cùng.

Nếu ẩn field mà upstream query vẫn lấy field đó, ghi nhận là một phát hiện về data minimization, không xem đây là bằng chứng đã bị khai thác từ ngoài phạm vi.

### 23.5. Tài liệu hóa kết quả

Ghi rõ Grafana edition/version, data source plugin/version, backend tenancy configuration, tài khoản kiểm thử, query scope và bằng chứng. Những kết luận về quyền chỉ áp dụng cho cấu hình đã thử.

## 24. Ma trận kiểm thử quyền

| Tài khoản/tình huống | Dữ liệu A | Dữ liệu B | Kết quả mong đợi |
| --- | --- | --- | --- |
| Viewer A query A đúng scope | Cho phép | Không yêu cầu | PASS |
| Viewer A thử query B qua đường được phép thử | Không liên quan | Từ chối/không trả dữ liệu | PASS |
| Viewer B query B đúng scope | Không yêu cầu | Cho phép | PASS |
| Viewer B thử query A | Từ chối/không trả dữ liệu | Không liên quan | PASS |
| Viewer A đổi variable/URL sang B | Không đổi quyền | Từ chối/không có dữ liệu B | PASS |
| Viewer A dùng data link sang logs B | Không liên quan | Từ chối nếu không được cấp | PASS |
| Viewer A mở snapshot/public view | Chỉ dữ liệu đã được phép công bố | Không có dữ liệu cấm | PASS |
| Report/export dưới service account | Chỉ phạm vi của account | Không vượt quyền mong muốn | PASS |
| Backend direct access (nếu lab cho phép) | Theo token A | Token A không truy cập B | PASS |

**PASS** ở bảng trên là tiêu chí nghiệm thu dự kiến, không phải kết quả đã kiểm thử của một Grafana instance thật.

### 24.1. Đọc kết quả “No data” cẩn thận

No data có thể vì metric chưa tồn tại, time range sai, label mismatch hoặc thiếu quyền. Để khẳng định authorization, cần quan sát trạng thái bị từ chối và policy/credential được áp dụng; không dùng No data một mình làm chứng cứ.

### 24.2. Phải thử cả nguồn dữ liệu và trình bày

Một bài kiểm thử chỉ xác nhận “không có cột email ở Table” thì chưa kiểm tra raw log storage, query response hoặc export. Ngược lại, backend deny đúng nhưng dashboard báo lỗi có thể cần cải thiện UX mà không ảnh hưởng đến security.

## 25. Khi nào dùng một dashboard cho nhiều nhóm?

Việc reuse dashboard và bảo mật dữ liệu phải được thiết kế đồng thời.

### 25.1. Dùng một dashboard chung nếu:

- Các nhóm cùng được phép query tập dữ liệu liên quan.
- Backend và Grafana permissions đã được cấu hình đúng.
- Variables giúp thay đổi service/environment mà không gây hiểu nhầm quyền.
- Data source scope nhất quán, có kiểm tra positive/negative cases.

### 25.2. Dùng cùng template nhưng triển khai tách nếu:

- Production/staging khác chính sách truy cập.
- Tenant A/B phải cách ly cứng.
- Metrics có thể chia sẻ nhưng raw logs/traces không thể.
- Một service có PII/security metadata đặc biệt.
- Backend không cung cấp enforcement đủ hẹp trong một datasource dùng chung.

### 25.3. Ví dụ kiến trúc tách triển khai

~~~text
Same dashboard template (Git)
       ├─ Grafana Org A → Data sources A → Backend Tenant A
       └─ Grafana Org B → Data sources B → Backend Tenant B

Visible variables may be the same.
Credentials, tenancy and effective permissions differ.
~~~

Điểm quan trọng là **tái sử dụng định nghĩa dashboard** không buộc phải **chia sẻ quyền hoặc backend credentials**.

## 26. Incident workflow: nghi ngờ dữ liệu bị lộ qua dashboard

Nếu phát hiện dashboard có truy vấn nhạy cảm dù field bị ẩn, không kết luận ngay đã có rò rỉ; cũng không coi việc ẩn field là đủ. Cần điều tra theo quy trình bảo mật.

### Bước 1 — Xác định phạm vi

Dashboard UID/folder, panels, data sources, users/teams có quyền, time range và dữ liệu nhạy cảm có liên quan.

### Bước 2 — Kiểm tra query và nguồn

Xem query definitions và dữ liệu backend trả theo tài khoản được cấp phép kiểm tra. Phân biệt dữ liệu có trong backend, đã được query, đã được gửi tới một thành phần, và đã được một người truy cập thực tế.

### Bước 3 — Kiểm tra cách chia sẻ

Anonymous/public sharing, snapshots, report emails, URLs trong runbooks/chat và exports. Xem permission changes và audit logs nếu có.

### Bước 4 — Giảm phạm vi truy cập có kiểm soát

Với quyền vận hành phù hợp, cập nhật policy backend/data source, tạm ngừng public link nếu gây nguy cơ, hạn chế service account hoặc thu hồi credentials theo incident process. Tránh xóa log bằng chứng cần thiết cho điều tra.

### Bước 5 — Xử lý dữ liệu ở nguồn

Chặn việc ghi thêm PII/secrets trong instrumentation; sửa collector redaction/retention theo quy trình. Không chỉ đổi Field override thành Hide.

### Bước 6 — Kiểm thử lại

Dùng test identities A/B và negative cases để xác nhận backend không trả dữ liệu ngoài scope. Ghi rõ những khả năng chưa xác minh được, không tuyên bố “đã an toàn” chỉ vì UI mới sạch.

### Bước 7 — Ghi nhận và phòng tái diễn

Cập nhật dashboard guidelines, code review checklist, provisioning templates, alert/report controls và runbook quyền truy cập.

## 27. Bài thực hành có hướng dẫn

**Mục tiêu:** chứng minh bằng dữ liệu giả lập rằng ẩn variable/field chỉ thay đổi UI, còn quyền thực tế do các lớp authorization quyết định.

**Điều kiện:** Grafana lab có Prometheus/Loki/Tempo hoặc nguồn tương thích; người học được phép cấu hình hai phạm vi dữ liệu giả lập. Có người quản trị hỗ trợ tạo tài khoản thử với quyền khác nhau. Không thực hiện thử nghiệm trên hệ thống/tenant không được cấp quyền.

### Phần A — Dựng dashboard mẫu

1. Tạo metrics/logs thử cho hai services `checkout` và `payment`.
2. Tạo dashboard với Query/Custom variable `service`.
3. Tạo một Time series PromQL dùng `service`.
4. Tạo Table với các cột vận hành và một trường giả lập `test_note`.
5. Xác minh query và dữ liệu gốc bằng tài khoản admin lab.

### Phần B — Thử ẩn giao diện

6. Chuyển `service` sang chế độ hidden nếu phiên bản hỗ trợ.
7. Ghi ảnh trước/sau để xác nhận dropdown biến mất.
8. Dùng transformation hoặc field option để ẩn cột `test_note`.
9. Kiểm tra biểu đồ có còn chạy cùng query hay không.
10. So cấu hình query trước/sau; ghi rõ đâu là thay đổi visualization.

### Phần C — Đánh giá quyền

11. Đăng nhập `viewer_alpha` chỉ được cấp quyền dữ liệu A.
12. Kiểm tra trang A hoạt động đúng.
13. Trong những chức năng được phép kiểm thử, thử chọn/đề nghị dữ liệu B theo kịch bản lab.
14. Ghi tình trạng deny/No data và policy thực tế; không kết luận chỉ dựa vào No data.
15. Kiểm tra `viewer_beta` tương tự, đảo A/B.
16. Kiểm tra data source credential và backend tenant scope cùng admin lab.
17. Xác minh ẩn biến/cột không làm policy backend thay đổi.

### Phần D — Chia sẻ và điều hướng

18. Tạo link nội bộ chứa `var-service=checkout`.
19. Kiểm tra link theo Viewer A và Viewer B; xác minh authorization không thay đổi bởi URL.
20. Nếu lab bật public/snapshot, dùng dữ liệu giả lập và đánh giá đúng nội dung được công bố.
21. Kiểm tra data link sang Loki logs hoặc Tempo traces theo quyền, nếu có.
22. Kiểm tra exports/reports giả lập không chứa trường không được phép.

### Phần E — Cải thiện thiết kế

23. Sửa query để **không lấy trường không cần thiết**.
24. Đảm bảo backend/gateway deny đối tượng ngoài scope.
25. Giữ hide variable chỉ để đơn giản hóa UI nếu còn hữu ích.
26. Viết báo cáo nêu bằng chứng query, permissions, response và remaining risks.

### Bảng nghiệm thu

| Tiêu chí | Bằng chứng | Kết quả |
| --- | --- | --- |
| Dashboard scope | Query/variables xác định được | PASS / FAIL / NOT TESTED |
| Hidden variable | Chỉ thay đổi UI, không được dùng làm policy | PASS / FAIL / NOT TESTED |
| Hidden field | Query/data scope được kiểm chứng riêng | PASS / FAIL / NOT TESTED |
| Grafana permissions | Effective roles/resources rõ | PASS / FAIL / NOT TESTED |
| Data source permission | Account scope được xác minh | PASS / FAIL / NOT TESTED |
| Backend tenancy | Tenant A/B được enforce thật | PASS / FAIL / NOT TESTED |
| Negative test | Viewer A không nhận dữ liệu B | PASS / FAIL / NOT TESTED |
| URL manipulations | URL values không mở thêm quyền | PASS / FAIL / NOT TESTED |
| Loki/Tempo | Quyền riêng cho logs/traces nếu có | PASS / FAIL / NOT TESTED |
| PII minimization | Trường nhạy cảm không được lấy nếu không cần | PASS / FAIL / NOT TESTED |
| Sharing | Public/snapshot/export được xem xét | PASS / FAIL / NOT TESTED |
| Evidence | Có query, version, role và kết quả thực tế | PASS / FAIL / NOT TESTED |

## 28. Câu hỏi tự đánh giá

### Câu 1

Một dashboard có biến `environment` bị ẩn và mặc định `production`. Người dùng có chắc chắn không thể query staging không?

**Gợi ý:** Không; ẩn biến là UX. Quyền phụ thuộc Grafana/data source/backend authorization.

### Câu 2

Ẩn cột `customer_email` bằng Organize fields có bảo đảm backend không trả email không?

**Gợi ý:** Không. Query có thể đã lấy field; phải giảm dữ liệu ở nguồn hoặc kiểm soát query/response bằng policy tin cậy.

### Câu 3

Dashboard Viewer permission khác data source permission thế nào?

**Gợi ý:** Một loại cho xem/sửa dashboard resource; loại còn lại kiểm soát khả năng query nguồn dữ liệu theo cấu hình hỗ trợ.

### Câu 4

Nếu Grafana dùng shared backend credential, backend có mặc nhiên biết mỗi người xem Grafana là ai?

**Gợi ý:** Không. Phải xác minh authentication/identity propagation architecture.

### Câu 5

Label selector `service="checkout"` có phải chính sách security ở Prometheus không?

**Gợi ý:** Không. Đó là điều kiện query. Policy cần ở trusted auth/backend layer.

### Câu 6

Loki dùng `X-Scope-OrgID`. Có thể cho browser tự gửi bất kỳ tenant ID nào không?

**Gợi ý:** Không. Tenant phải được authenticated/trusted gateway kiểm chứng theo quyền.

### Câu 7

Vì sao trace ID trong URL không được coi là một bí mật tạo quyền?

**Gợi ý:** Biết identifier không thay thế authentication/authorization; backend vẫn phải kiểm tra quyền với trace/tenant.

### Câu 8

No data sau khi Viewer A tìm B có chứng minh RBAC đúng không?

**Gợi ý:** Chưa; có thể do selector/time range hoặc metric thiếu. Cần kiểm tra deny policy và test case đã chuẩn bị.

### Câu 9

Snapshot được chia sẻ rồi, ẩn field trong dashboard gốc có thu hồi dữ liệu đã công bố không?

**Gợi ý:** Không bảo đảm; cần quản lý public/snapshot link, cache và người nhận.

### Câu 10

Khi nào cần deploy cùng dashboard JSON thành hai dashboard instances thay vì chung một URL?

**Gợi ý:** Khi tenant/quyền backend và môi trường yêu cầu cách ly rõ; tái sử dụng definition mà vẫn tách credentials/policies.

## 29. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Ẩn variable service rồi tuyên bố người dùng chỉ đọc được service đó | Sai giả định authorization | Backend/data source policy và test negative |
| Đặt Constant variable là tenant | Xem constant như khóa bảo mật | Tenant gắn authenticated identity |
| Ẩn email trong Table và vẫn query raw field | Dữ liệu vẫn có thể được truy xuất | Data minimization và trusted filtering |
| Coi panel visibility là permission | Quên đường query khác | Kiểm tra mọi query path được cấp |
| Viewer được xem dashboard nên chắc chắn được query mọi datasource | Nhầm quyền resource | Kiểm tra effective data source permissions |
| Một token Grafana backend đọc toàn fleet nhưng biến chia service | Scope backend quá rộng | Least privilege/tenant separation |
| Dùng `service=checkout` trong PromQL làm policy | Selector có thể bị thay ở query khác | Backend/gateway enforcement |
| Dùng label tenant trong Loki thay tenant authorization | Có thể trộn tenant | Trusted tenant auth layer |
| Tin header `X-Scope-OrgID` do client tự khai | Giả mạo tenant nếu proxy tin sai | Validate/set ở trusted gateway |
| Ẩn span attributes trong UI, instrumentation vẫn ghi secrets | Secrets nằm trong Tempo | Sanitize trước ingest |
| Truyền API token trong `var-token` | Lộ qua URL/history/logs | Không đưa secrets trong variables |
| Public link được coi như link nội bộ | Ngoài phạm vi người xem | Review sharing mode và data exposure |
| Snapshot cũ được cho là đã biến mất sau khi đổi dashboard | Bản sao đã chia sẻ còn tồn tại | Quản trị snapshot/export/retention |
| No data được xem là bằng chứng deny | Positive/negative tests không đáng tin | Xem auth policy và trạng thái query |
| Chỉ kiểm tra screenshot | Không kiểm tra data plane | Inspect query/response theo quyền |
| Mặc định mọi Viewer có Explore/API tự do | Đánh giá quyền sai | Kiểm chứng edition/version/effective roles |
| Mặc định không có nút Explore nên đã an toàn | Bỏ qua backend scope | Data source/backend enforcement |
| Sửa UI trên dashboard provisioned rồi bỏ qua source | Config revert | Cập nhật Git source of truth |
| Kiểm thử trên dữ liệu tenant ngoài phạm vi | Vi phạm chính sách | Chỉ dùng môi trường/dữ liệu được cấp |

## 30. Checklist trước khi bàn giao

- [ ] Phân biệt rõ hidden variables/fields với policy authorization.
- [ ] Đã xác định dữ liệu nhạy cảm ở metrics/logs/traces.
- [ ] Query không lấy các trường không cần cho vận hành.
- [ ] Logs/traces được sanitize ở instrumentation/ingestion nếu cần.
- [ ] Không dùng email, user ID, token, trace ID làm metric labels nguy hiểm.
- [ ] Dashboard/folder/org permissions được rà soát.
- [ ] Data source permissions/edition/version được xác minh thực tế.
- [ ] Shared backend credential và token scopes được ghi rõ.
- [ ] Tenant isolation ở backend/trusted gateway được kiểm chứng.
- [ ] Không cho client tự chọn tenant ID vượt quyền.
- [ ] Không dùng `environment`/`tenant`/`service` variables làm security boundary.
- [ ] Có negative tests tài khoản A không nhận dữ liệu B.
- [ ] Không coi No data đơn lẻ là bằng chứng deny.
- [ ] Đã kiểm tra các query paths được phép: panels, Explore, API, exports khi áp dụng.
- [ ] Hidden fields không bị nhầm là redaction.
- [ ] Data links tới Loki/Tempo vẫn tuân theo quyền nguồn đích.
- [ ] Public/anonymous/snapshot/embedding đã được review nếu dùng.
- [ ] URL không chứa secrets hoặc dữ liệu định danh nhạy cảm.
- [ ] Service accounts/reporting/alerting được cấp quyền tối thiểu.
- [ ] Dashboard JSON/provisioning không nhúng secrets trong plain metadata.
- [ ] Có audit evidence và trách nhiệm owner rõ ràng.
- [ ] Permission tests được thực hiện theo phiên bản/edition thực tế.
- [ ] Kết quả lab và kết quả production được phân biệt.
- [ ] Không tuyên bố bảo vệ backend chỉ vì UI đã ẩn một control.

## 31. Tài liệu tham khảo

- [Grafana: Dashboard and folder permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/) — phân quyền và chia sẻ dashboards/folders.
- [Grafana: Role-based access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/) — mô hình RBAC, phạm vi resource và các giới hạn phiên bản/edition.
- [Grafana: Configure variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/) — variable types, hidden controls và template selection.
- [Grafana: Configure transformations](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/) — các transformations thay đổi presentation/data frames.
- [Grafana: Sharing dashboards](https://grafana.com/docs/grafana/latest/dashboards/share-dashboards-panels/) — links, snapshots và các chế độ sharing được hỗ trợ.
- [Grafana: Data source management](https://grafana.com/docs/grafana/latest/datasources/) — kết nối và quản trị data sources.
- [Grafana Loki: Multi-tenancy](https://grafana.com/docs/loki/latest/operations/multi-tenancy/) — tenant identity và request model.
- [Prometheus: Security model](https://prometheus.io/docs/operating/security/) — giả định bảo mật, endpoints và trách nhiệm vận hành.
- [Grafana Tempo: Security](https://grafana.com/docs/tempo/latest/operations/security/) — quản trị an toàn cho hệ thống traces.

Các URLs, mục menu và khả năng RBAC/LBAC trong tài liệu có thể khác giữa Grafana OSS, Enterprise, Cloud và plugin versions. Bài học cung cấp mô hình đánh giá và quy trình kiểm thử; không khẳng định một Grafana instance cụ thể đã triển khai được những controls nêu trên.

## 32. Ghi nhớ

**Ẩn biến, cột, series hay panel chỉ thay đổi điều người xem nhìn thấy; nó không tự thay đổi quyền mà một tài khoản có đối với data source và backend.** Ngay cả khi `service=checkout` hoặc `environment=production` đã được ẩn khỏi UI, truy vấn và quyền thực tế vẫn phải được kiểm tra độc lập. Nếu Table ẩn một field nhạy cảm, điều đó không chứng minh field không được thu thập, truy vấn, truyền hoặc lưu ở nơi khác.

Trong hệ thống Grafana kết hợp Prometheus, Loki và Tempo, bảo vệ đúng bắt đầu từ **data minimization**, tiếp đến **authentication, authorization, backend tenant separation, least-privilege credentials, audit và negative testing**. Dashboard/folder permissions, data source permissions và backend policies giải quyết những phạm vi khác nhau; cần hiểu chính xác mô hình triển khai. Khi nhiều nhóm không được đọc cùng dữ liệu, có thể tái sử dụng một định nghĩa dashboard nhưng triển khai với nguồn/credential/tenant tách biệt.

Tiêu chí kiểm tra cuối cùng không phải “người xem có thấy dropdown hay cột nhạy cảm không?”, mà là **“một người chỉ được phép xem A có thể nhận dữ liệu B qua bất kỳ đường truy vấn hợp lệ nào mà hệ thống cho họ sử dụng hay không?”**. Chỉ một chính sách thực thi đúng tại ranh giới tin cậy và đã được kiểm thử mới trả lời được câu hỏi đó.
