# Phân loại lỗi kết nối, xác thực, truy vấn và trực quan hóa

Một panel Grafana hiển thị **No data** không cho biết ngay Prometheus đã ngừng hoạt động, tài khoản bị từ chối, PromQL sai hay biểu đồ không hiểu data frame. Bốn tình huống có thể tạo ra bề ngoài giống nhau nhưng cần cách xử lý khác nhau. Nếu thay datasource credentials khi lỗi thực ra là label filter, hoặc sửa query khi backend không kết nối được, thời gian điều tra sẽ kéo dài và có thể làm thay đổi một cấu hình vốn đang đúng.

Bài học thuộc chương **Chẩn đoán và kiểm thử** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm bài là **phân loại lỗi kết nối, xác thực, truy vấn và trực quan hóa** bằng dấu hiệu quan sát được, công cụ kiểm tra phù hợp và thứ tự chẩn đoán có thể lặp lại.

> **Nguyên tắc chẩn đoán:** Xác định lỗi xuất hiện ở lớp nào trước khi thay đổi cấu hình. Kiểm tra từ **Grafana → datasource → backend → quyền truy cập → query → data frame → visualization**. Một bước kiểm tra thành công chỉ chứng minh phần nó thực sự kiểm tra; ví dụ **Save & test** thành công không chứng minh mọi query, tenant, label, variable hay panel đều đúng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện bốn nhóm lỗi: **kết nối**, **xác thực/phân quyền**, **truy vấn** và **trực quan hóa**.
2. Phân biệt lỗi người dùng truy cập Grafana với lỗi Grafana truy cập datasource và lỗi backend từ chối query.
3. Phân biệt network/DNS/TLS/timeout với authentication/authorization/tenant.
4. Đọc các mã HTTP phổ biến và dùng chúng như tín hiệu định hướng, không phải kết luận duy nhất.
5. Dùng **Data source Save & test**, Explore, Query inspector, Panel inspector và browser Network để thu thập bằng chứng.
6. Chẩn đoán Prometheus bằng PromQL, Loki bằng LogQL và Tempo bằng TraceQL.
7. Phân biệt **zero**, **No data**, **null**, **stale**, **partial response** và **query error**.
8. Tìm lỗi datasource UID/type, variable interpolation, label mismatch, time range, query mode và range window.
9. Nhận biết data frame, field type, transformations, unit, thresholds, value mappings và panel plugin là nguyên nhân gây hiển thị sai.
10. Kiểm tra vấn đề quyền ở Grafana RBAC, datasource permissions và backend tenant authorization.
11. Xác định giới hạn của quyền admin khi kiểm thử trải nghiệm của Viewer.
12. Thực hiện quy trình chẩn đoán riêng và xuyên tín hiệu cho metrics, logs và traces.
13. Ghi lại giả thuyết, bằng chứng, thay đổi, kết quả và phương án rollback.
14. Áp dụng năm bài thực hành, case study và checklist để xử lý lỗi theo lớp.

## 2. Bốn lớp lỗi và ranh giới của chúng

| Lớp | Câu hỏi chẩn đoán | Ví dụ dấu hiệu |
|---|---|---|
| **Kết nối (Connection)** | Grafana có liên lạc được datasource/backend không? | DNS failure, connection refused, TLS handshake, timeout, 502/504 |
| **Xác thực/phân quyền (Authentication/Authorization)** | Danh tính và quyền có được chấp nhận không? | 401, 403, tenant denied, datasource permission |
| **Truy vấn (Query)** | Backend nhận được query hợp lệ và trả dữ liệu đúng không? | Syntax error, unsupported function, bad labels, No data, timeout |
| **Trực quan hóa (Visualization)** | Grafana có diễn giải đúng kết quả và hiển thị đúng không? | Panel trống dù query có data, sai unit, field không nhận diện, transform lỗi |

### 2.1. Mô hình luồng dữ liệu

~~~mermaid
flowchart TD
    U["Người dùng / Browser"] --> G["Grafana UI / API"]
    G --> A{"Phiên và quyền Grafana?"}
    A -->|Từ chối| AU["Authentication / Authorization"]
    A -->|Cho phép| D["Datasource plugin / config"]
    D --> C{"Kết nối backend?"}
    C -->|Lỗi| CN["Connection / TLS / DNS / timeout"]
    C -->|Được| B["Backend auth / tenant"]
    B -->|Từ chối| BA["Authentication / Authorization"]
    B -->|Cho phép| Q["Query parser / execution"]
    Q -->|Lỗi| QE["Query error / No data"]
    Q -->|Có kết quả| F["Data frame / fields"]
    F --> V["Visualization / transforms"]
    V --> R["Panel hiển thị"]
~~~

### 2.2. Vì sao thứ tự này hữu ích?

Nếu backend chưa kết nối được, chỉnh thresholds không giúp. Nếu query trả đúng số nhưng panel hiển thị 0.03 thay vì 3%, sửa datasource credential không có ích. Phân lớp giúp thu hẹp nguyên nhân và tránh thay đổi nhiều biến cùng lúc.

### 2.3. Một triệu chứng có thể có nhiều nguyên nhân

- **No data** có thể do query không khớp label, sai time range, tenant không có dữ liệu, scrape/ingestion trễ hoặc data frame bị lọc hết.
- **Panel đỏ** có thể do threshold thật sự vượt ngưỡng hoặc do field unit sai.
- **Save & test failed** có thể do network, TLS, credential hoặc endpoint không hỗ trợ health check của plugin.
- **401/403** cần xem request nào trả mã đó: Grafana login, datasource proxy, backend API hay reverse proxy.

Không kết luận chỉ từ màu sắc hoặc dòng error rút gọn.

## 3. Cây quyết định bắt đầu từ triệu chứng

~~~mermaid
flowchart TD
    S["Panel không hiển thị đúng"] --> E{"Có query / datasource error?"}
    E -->|Có| H{"Lỗi kết nối hoặc TLS?"}
    H -->|Có| C["Kiểm tra URL, DNS, network, proxy, cert"]
    H -->|Không| A{"401 / 403 / tenant denied?"}
    A -->|Có| P["Kiểm tra danh tính, datasource auth, RBAC, tenant"]
    A -->|Không| Q["Kiểm tra query, plugin, variables, time range"]
    E -->|Không| R{"Query inspector có data frame?"}
    R -->|Không| Q
    R -->|Có| V["Kiểm tra field, transformations, unit, thresholds, panel type"]
    C --> T["Retest từng lớp"]
    P --> T
    Q --> T
    V --> T
~~~

### 3.1. Ghi nhận trước khi sửa

Trước thay đổi, ghi dashboard URL/UID, panel title/ID, datasource type/UID, thời gian xảy ra lỗi, dashboard time range, role đang thử, thông báo lỗi đã làm sạch, query/variable context và phạm vi ảnh hưởng. Không ghi password, token, cookie hoặc Authorization header.

### 3.2. Không thay nhiều thứ một lúc

Nếu đồng thời đổi URL, credentials, query và field overrides, khi panel chạy lại sẽ không biết yếu tố nào giải quyết lỗi. Thực hiện **một thay đổi có giả thuyết**, kiểm tra kết quả, rồi mới tiếp tục.

## 4. Nhận diện thông báo lỗi và mã HTTP

| Mã / dấu hiệu | Khả năng thường gặp | Không nên kết luận vội |
|---|---|---|
| **400 Bad Request** | Query/body/parameter không hợp lệ, plugin request sai | Không mặc định do credential |
| **401 Unauthorized** | Thiếu/sai credential hoặc session | Xác định request của Grafana hay backend |
| **403 Forbidden** | Danh tính đã nhận diện nhưng thiếu quyền hoặc policy từ chối | Không nhất thiết chỉ là Grafana folder permission |
| **404 Not Found** | Sai endpoint/path, datasource UID/resource không tồn tại, route không có | Phân biệt URL backend với Grafana resource |
| **408 / timeout** | Request không hoàn tất trong thời hạn | Có thể do mạng hoặc query nặng |
| **429 Too Many Requests** | Rate limit, query concurrency hoặc quota | Không sửa bằng refresh nhanh hơn |
| **500** | Lỗi xử lý phía server/plugin/backend | Cần logs tương ứng và correlation ID |
| **502 Bad Gateway** | Proxy không nhận được response hợp lệ từ upstream | Kiểm tra reverse proxy và backend |
| **503 Service Unavailable** | Backend tạm không phục vụ, overload hoặc maintenance | Kiểm tra health/capacity |
| **504 Gateway Timeout** | Proxy chờ upstream quá lâu | Xác định tầng nào timeout |
| **No data** | Query hợp lệ nhưng không có series/rows phù hợp hoặc kết quả bị loại | Không đồng nghĩa backend down |
| **Panel plugin error** | Visualization/plugin không xử lý được frame hoặc cấu hình | Không nhất thiết query lỗi |

Mã HTTP chỉ là manh mối. Reverse proxy, Grafana và backend có thể tạo hoặc chuyển tiếp mã khác nhau. Cần xem request URL, response body, request ID và server log trong phạm vi được phép.

## 5. Công cụ chẩn đoán trong Grafana

### 5.1. Data source Save & test

Vào **Connections → Data sources** (tên menu có thể khác), mở datasource và chọn **Save & test**. Health check có thể xác nhận endpoint phản hồi và cấu hình cơ bản được chấp nhận.

Nó **không chứng minh** mọi query hợp lệ, Viewer có quyền, tenant đúng, metric/log/trace có dữ liệu hay tất cả variables/panels tương thích.

### 5.2. Explore

Explore giúp chạy query trực tiếp với datasource đã chọn, thu hẹp time range, thử query tối thiểu, kiểm tra labels/fields và so sánh với panel. Explore không nhất thiết có cùng variables, transformations và quyền context như dashboard; khi so sánh phải giữ datasource, query, time range và identity tương ứng.

### 5.3. Query inspector

Mở panel → **Inspect → Query** hoặc **Query inspector** theo phiên bản để xem request đã nội suy, query text, datasource context, request/response, duration, errors/warnings, RefId và data frames tùy plugin. Công cụ này trả lời: “Grafana đã gửi gì và nhận lại gì?”

### 5.4. Panel inspector / Inspect Data

Dùng tab **Data** hoặc **Inspect Data** để xem field names, field types, timestamps, labels, raw values và data frame sau query/transformation nếu phiên bản hỗ trợ. Nếu raw data đúng mà biểu đồ sai, chuyển trọng tâm sang field config và visualization.

### 5.5. Browser Developer Tools

Network tab có thể cho biết request thất bại, HTTP status, thời gian, response body (nếu được phép), request bị hủy hoặc lỗi trình duyệt. Không sao chép cookie, token, Authorization header hoặc raw production payload vào báo cáo.

### 5.6. Grafana và backend logs

Quản trị viên có thể đối chiếu Grafana server logs, reverse proxy logs và backend logs theo timestamp/request ID. Người dùng không có quyền quản trị nên cung cấp dấu mốc và thông báo đã làm sạch để owner tra cứu; không cố truy cập log hoặc máy chủ ngoài quyền.

## 6. Lớp 1 — Lỗi kết nối: URL, DNS và network

Lỗi kết nối xảy ra trước khi query được thực thi thành công ở backend.

### 6.1. Kiểm tra URL và scheme

Xác nhận hostname, port, HTTP/HTTPS, base path sau reverse proxy, dấu slash/path và môi trường dev/staging/prod. Ví dụ địa chỉ lab: Prometheus tại http://prometheus:9090, Loki tại http://loki:3100, Tempo tại http://tempo:3200. Production có thể dùng service discovery, gateway hoặc endpoint bảo vệ riêng.

### 6.2. DNS resolution

Nếu Grafana chạy trong container/Kubernetes, hostname datasource được resolve từ môi trường thực thi request. Laptop có thể resolve được hostname nội bộ nhưng Grafana server không resolve được, hoặc ngược lại khi datasource truy cập trực tiếp từ browser.

Kiểm tra DNS ở đúng vị trí: Grafana server/container/pod, reverse proxy, hoặc browser nếu plugin truy vấn trực tiếp. Không lấy kết quả ping từ laptop làm bằng chứng Grafana container kết nối được.

### 6.3. Connection refused

Thường có nghĩa host đã tới được nhưng port không có service nhận hoặc kết nối bị từ chối. Kiểm tra backend, port/listener, network policy/firewall, service/endpoint mapping và container service name.

### 6.4. DNS timeout / host not found

Kiểm tra DNS zone, service discovery, namespace, search domain, resolver và spelling. Không đổi datasource UID khi lỗi nằm ở DNS hostname trong datasource URL.

### 6.5. Browser-direct và server-side proxy

Một số datasource/configuration cho phép browser gửi request trực tiếp; cấu hình khác đi qua Grafana server/proxy. Nếu direct access, trình duyệt cần route và CORS phù hợp. Nếu proxy, Grafana server cần route tới backend. Kiểm tra access mode và plugin/version thực tế.

## 7. Lớp 1 — TLS, proxy và timeout

### 7.1. TLS certificate

Dấu hiệu gồm certificate expired, hostname mismatch, unknown CA, incomplete chain hoặc handshake mismatch. Kiểm tra certificate chain, SAN hostname, CA trust trong môi trường Grafana và thời gian hệ thống. **Không tắt TLS verification như giải pháp lâu dài**; chỉ dùng cấu hình test được phê duyệt để khoanh vùng rồi khôi phục xác minh certificate.

### 7.2. Reverse proxy

Proxy có thể rewrite path sai, không chuyển tiếp header theo policy, đặt body/response size limit, cắt kết nối trước timeout backend hoặc chặn HTTP method/route. So sánh request Grafana với upstream log và correlation ID. Không tự sửa proxy production nếu chưa có quyền owner.

### 7.3. Timeout ở nhiều tầng

Có thể có timeout tại browser, Grafana datasource/plugin, reverse proxy/load balancer, backend query engine hoặc storage/index service. Tăng timeout ở một tầng không bảo đảm tầng khác chờ lâu hơn. Tìm tầng đầu tiên kết thúc request bằng timestamps và logs.

### 7.4. Response body lớn

Query có thể kết nối thành công nhưng trả payload lớn làm proxy, browser hoặc plugin chậm/lỗi. Kiểm tra rows/series/bytes, range, cardinality và limit. Giảm dữ liệu trả về bằng query phù hợp thường tốt hơn tăng giới hạn một cách mù quáng.

## 8. Lớp 2 — Authentication: ai đang kết nối?

Authentication trả lời **danh tính nào được dùng**.

### 8.1. Ba danh tính khác nhau

1. **Người dùng → Grafana:** đăng nhập local, OAuth/OIDC, SAML hoặc SSO.
2. **Grafana → datasource:** credential/configuration của datasource hoặc identity passthrough nếu được hỗ trợ.
3. **Datasource → tenant/backend:** API token, tenant header hoặc identity được backend chấp nhận.

Dashboard có thể mở được ở lớp 1 nhưng query thất bại ở lớp 2 hoặc 3.

### 8.2. Datasource credentials

Tùy plugin/backend, datasource có thể dùng Basic authentication, API key/Bearer token, OAuth client credentials, TLS client certificate, custom headers, managed identity hoặc cơ chế tích hợp khác. Không đưa secrets vào dashboard JSON, query, panel description hay screenshot.

### 8.3. Credential hết hạn hoặc xoay vòng

Dấu hiệu thường gặp: trước đây query được, sau rotation thì 401; chỉ một datasource bị lỗi; Save & test thất bại sau khi secret manager thay giá trị; backend log ghi token invalid/expired. Owner datasource cần xác nhận secret version và lịch rotation. Không tự sao chép token production sang datasource khác để thử.

### 8.4. Identity passthrough

Một số datasource/plugin chuyển tiếp danh tính người dùng thay vì dùng service credential chung. Hai người cùng mở dashboard có thể nhận kết quả khác nhau. Kiểm tra auth mode trước khi so sánh với tài khoản admin.

## 9. Lớp 2 — Authorization: có danh tính nhưng có quyền không?

Authorization trả lời **danh tính đó được phép làm gì**.

### 9.1. Quyền trong Grafana

Các lớp quyền có thể gồm organization/instance role, folder permissions, dashboard permissions, datasource permissions theo edition/config, granular RBAC, quyền quản lý datasource và Library panels. Người có quyền xem dashboard không mặc nhiên có quyền chỉnh dashboard hoặc quản lý datasource.

### 9.2. Quyền tại backend

Prometheus-compatible gateway, Loki và Tempo deployment có thể áp dụng tenant isolation, label/namespace policy, query scope, role/service-account permissions, gateway/API authorization và retention/access restrictions. Datasource tồn tại không có nghĩa mọi user được đọc mọi tenant.

### 9.3. Phân biệt 401 và 403

- **401:** danh tính/credential không được chấp nhận hoặc thiếu.
- **403:** request được nhận diện nhưng bị từ chối bởi policy/quyền.

Đây là cách diễn giải thường gặp; proxy và backend có thể dùng status khác. Đọc response và log để xác định nơi từ chối.

### 9.4. Test với role thật

Admin thường có quyền rộng hơn Viewer. Query thành công bằng admin không chứng minh người trực có thể chạy query. Kiểm tra bằng tài khoản/role được phép; không mượn quyền admin để vượt policy.

### 9.5. Tenant header

Một số backend cần header tenant/org identifier. Sai hoặc thiếu tenant có thể trả 403, trả tập dữ liệu rỗng hoặc truy vấn vào tenant mặc định tùy cấu hình. Kiểm tra giá trị tenant với owner; không tự đoán từ dashboard variable.

## 10. Quy trình chẩn đoán kết nối và quyền

| Bước | Thao tác | Kết quả cần ghi |
|---|---|---|
| 1 | Xác nhận user mở được Grafana | Login/session status |
| 2 | Xác nhận dashboard/folder permission | Có mở được dashboard không |
| 3 | Mở datasource đúng UID/type | Có chọn được datasource không |
| 4 | Chạy Save & test | Kết quả health check và error |
| 5 | Chạy query tối thiểu trong Explore | Backend có trả kết quả không |
| 6 | Thử đúng role người dùng bị lỗi | Kết quả có khác admin không |
| 7 | Kiểm tra tenant/auth mode | Backend scope và identity |
| 8 | Đối chiếu proxy/backend logs | Request nào bị từ chối |

### 10.1. Query tối thiểu không chứa dữ liệu nhạy cảm

Prometheus:
~~~promql
up
~~~

Loki:
~~~logql
{service="checkout"}
~~~

Tempo: dùng TraceQL search tối giản phù hợp schema và dữ liệu lab; nếu chưa biết schema, chọn datasource Explore và dùng query builder được plugin hỗ trợ.

## 11. Lớp 3 — Lỗi datasource reference và plugin

Một query đúng vẫn không chạy nếu panel trỏ sai datasource.

### 11.1. Kiểm tra datasource identity

Trong panel/query inspector hoặc JSON model, kiểm tra datasource type, UID trong đúng Grafana organization/instance, panel-level datasource, target-level datasource, Mixed panel, variable query và annotation.

### 11.2. Sai type và UID

| Trường hợp | Hệ quả |
|---|---|
| Type prometheus, UID không tồn tại | Data source not found |
| UID tồn tại nhưng type/plugin không khớp | Plugin/query handling lỗi |
| UID cùng type nhưng trỏ sai môi trường | Query chạy nhưng dữ liệu sai |
| Panel-level Mixed, target A/B thiếu UID | Chỉ một số queries thất bại |
| Datasource variable không trả giá trị | Panel query có thể không được gửi đúng |
| Plugin không cài/khác version | Visualization/query options không tương thích |

### 11.3. Plugin compatibility

Dashboard import từ môi trường có plugin riêng có thể chứa panel type hoặc query model mà instance đích không hỗ trợ. Kiểm tra plugin ID/version, panel type, datasource plugin version, migration warnings và deprecation. Không sửa query language để chữa lỗi plugin chưa cài.

## 12. Lớp 3 — Lỗi cú pháp và ngữ nghĩa query

### 12.1. Cú pháp hợp lệ chưa chắc đúng nghĩa

PromQL có thể parse thành công nhưng dùng sai metric/label; LogQL có thể chạy nhưng lọc sai log level; TraceQL có thể trả trace khác phạm vi mong muốn. Cần kiểm tra **kết quả có đúng câu hỏi vận hành không**, không chỉ hết error.

### 12.2. Prometheus: query cơ bản

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod"}[5m])
)
~~~

Kiểm tra metric http_requests_total có tồn tại không, label env/service có đúng tên/case không, range 5m có đủ samples theo scrape interval không, có counter reset/stale series không và dashboard variable có nội suy đúng không.

### 12.3. Loki: query cơ bản

~~~logql
{env="prod", service="checkout"} |= "error"
~~~

Kiểm tra stream selector có labels tồn tại không, filter string có đúng nội dung/case không, parser/label filters có đúng thứ tự không, time range có event time không và ingestion lag có khiến log chưa queryable không.

### 12.4. Tempo: query cơ bản

~~~traceql
{
  resource.service.name = "checkout"
  && duration > 500ms
}
~~~

Kiểm tra resource attribute service.name có được instrumentation gửi không, query syntax/plugin version có hỗ trợ không, trace đã export/index và chưa bị sampling bỏ chưa, search scope/time range/tenant có đúng không.

### 12.5. Lỗi label không tồn tại

Một môi trường có label app, môi trường khác có service. Query có thể hợp lệ nhưng không match. Dùng Explore để liệt kê labels/series trong phạm vi được phép, rồi đối chiếu instrumentation contract.

## 13. Lớp 3 — Variables và interpolation

Dashboard variables có thể khiến query trong Explore chạy được nhưng panel dashboard No data.

### 13.1. Single-value và multi-value

Prometheus:
~~~promql
http_requests_total{service="$service"}
~~~

Phù hợp khi service là single value và interpolation đúng. Với multi-value, regex matcher thường thích hợp hơn:

~~~promql
http_requests_total{service=~"$service"}
~~~

Tùy datasource và formatter, cần dùng format interpolation phù hợp thay vì mặc định mọi biến đều được quote đúng.

### 13.2. All value

Nếu variable chọn All, giá trị được nội suy có thể không phải literal All. Xem **query đã nội suy** trong Query inspector. Selector service="All" có thể trả No data dù dữ liệu tồn tại.

### 13.3. Variable query datasource

Một panel có thể dùng Loki, nhưng dropdown service lại query Prometheus. Nếu Prometheus UID sai, dropdown rỗng và panel Loki không nhận filter hợp lệ.

### 13.4. Refresh behavior

Variable có thể refresh on dashboard load hoặc time range change. Nếu query variable tốn kém hoặc không tương thích quyền, panel bị chậm/lỗi dù query chính nhẹ.

### 13.5. Tránh dùng variable như ranh giới bảo mật

Variable lọc service/tenant là tiện ích giao diện, không phải authorization. Backend phải thực thi quyền ở phía server.

## 14. Lớp 3 — Time range, timezone và độ trễ dữ liệu

### 14.1. Time range không có dữ liệu

Query có thể đúng nhưng time range được chọn trước khi service tồn tại hoặc sau khi logs hết retention. Thử một cửa sổ đã biết có dữ liệu trong môi trường được phép.

### 14.2. Relative và absolute time

- Last 15m: range trượt tới now.
- Absolute range: giữ mốc thời gian cố định.
- Panel time override: có thể không dùng cùng range dashboard.
- Time shift: so sánh một cửa sổ ở quá khứ.

Khi panel khác Explore, xác nhận hai nơi dùng cùng from/to, timezone và override.

### 14.3. Clock skew và event timestamp

Loki/Tempo có thể dùng timestamp sự kiện; Prometheus sample có semantics khác. Clock lệch giữa application, collector và backend có thể làm event nằm ngoài range. Kiểm tra NTP/time synchronization và nguồn timestamp.

### 14.4. Delayed ingestion

Log/trace chưa tới backend không đồng nghĩa query sai. Kiểm tra pipeline lag và thử lại theo cadence đo được; không spam query liên tục.

### 14.5. Rate window quá ngắn

Với Prometheus, rate(counter[30s]) có thể thiếu samples nếu scrape interval lớn hoặc có missed scrapes. Dùng $__rate_interval khi phù hợp và xác minh scrape interval/Min step.

## 15. Lớp 3 — Query trả No data, zero, null hay error?

| Kết quả | Ý nghĩa | Hướng kiểm tra |
|---|---|---|
| **Zero** | Query trả giá trị số 0 | Có series/field thật không? |
| **No data** | Không có series/rows phù hợp | Labels, range, tenant, ingest, variable |
| **Null/gap** | Một điểm/field thiếu giá trị | Missing sample, transform, null handling |
| **Stale** | Dữ liệu không còn cập nhật | Timestamp/sample age, scrape/ingest health |
| **Query error** | Backend/plugin không thực hiện query thành công | Syntax, auth, timeout, plugin |
| **Partial data** | Một phần targets/series có kết quả | Mixed targets, backend shard, warnings |
| **Empty frame** | Có response nhưng không có rows/fields hữu ích | Query shape, transformation, parser |

### 15.1. Không map No data thành zero một cách máy móc

Nếu up không có series, hiển thị 0 có thể khiến người xem nghĩ target đã scrape thất bại. Nếu không có dữ liệu error ratio do không có traffic, hiển thị 0% xanh có thể tạo kết luận sai. Phân biệt tình trạng “đã đo và bằng 0” với “không đo được”.

### 15.2. Kiểm tra series tồn tại trước phép tính

Với Prometheus, thử query gốc/instant vector trước aggregation hoặc division. Một biểu thức sum có thể trả kết quả trống nếu đầu vào không có series. Với Loki, thử stream selector trước parser/filter. Với Tempo, nới query điều kiện trong phạm vi cho phép.

### 15.3. Kiểm tra partial response

Mixed panel có thể có A thành công, B lỗi. Panel visualization có thể hiển thị một phần mà người dùng không nhận ra query khác thất bại. Mở Query inspector và xem từng RefId.

## 16. Lớp 3 — Timeout, cardinality và query performance

Một query hợp lệ vẫn có thể quá nặng.

### 16.1. Nguyên nhân thường gặp

- Time range quá dài.
- Label cardinality cao.
- Regex selector rộng.
- Nhiều series/panels.
- Raw logs trả quá nhiều dòng.
- Trace search scope quá rộng.
- Transformation xử lý frame lớn.
- Concurrent viewers/auto-refresh nhiều.
- Backend query concurrency hoặc storage bị quá tải.

### 16.2. Tối ưu theo dữ liệu cần trả

Prometheus: aggregate sớm theo dimension cần thiết, tránh trả per-instance khi dashboard chỉ cần service total, dùng rate window phù hợp và recording rules khi có lý do.

Loki: giới hạn stream selector trước filter/parser, thu hẹp time range, dùng labels có cardinality phù hợp, hạn chế raw line count/large JSON parsing.

Tempo: giới hạn service, duration, attributes và time range; tìm theo trace ID cụ thể khi điều tra một request; không refresh trace search nặng liên tục nếu không cần.

### 16.3. Phân biệt backend query time với browser render time

Nếu backend trả nhanh nhưng panel chậm, có thể do quá nhiều series/rows, transformations/joins nặng, Table nhiều cột, custom panel/plugin render tốn CPU hoặc browser memory/DOM. Dùng Query inspector và browser profiling/network trong phạm vi phù hợp.

### 16.4. Không tăng timeout trước khi biết query có cần tối ưu

Tăng timeout có thể giúp một workload hợp lệ, nhưng cũng có thể giữ connection/resource lâu hơn và che query design kém. Đo query duration, rows/series và backend load trước.

## 17. Lớp 4 — Data frame: query có dữ liệu nhưng panel không hiểu

Grafana chuyển kết quả datasource thành **data frames** gồm fields và values. Visualization dựa trên cấu trúc này để vẽ.

### 17.1. Kiểm tra frame

Ví dụ Time series frame có Time (timestamp), Value (số đo) và labels service/region. Table frame có thể có service (string), error_ratio (number), last_seen (time), status (string). Nếu field type bị suy luận sai, visualization có thể bỏ field hoặc hiển thị không như mong muốn.

### 17.2. Wide và long format

Một query có thể trả nhiều frames hoặc một frame với labels. Panel và transformations cần hiểu đúng shape. Nếu đổi plugin/version, query result format có thể khác; so sánh Inspect Data trước/sau thay vì giả định mọi datasource trả cùng cấu trúc.

### 17.3. Time field

Time series cần trường thời gian hợp lệ hoặc dữ liệu đã được datasource đánh dấu là time series. Nếu timestamp được trả thành string hoặc epoch sai đơn vị, biểu đồ có thể không có điểm hoặc đặt điểm ở thời gian ngoài range.

### 17.4. Numeric field vs string field

Giá trị "42" dạng string không luôn tương đương số 42. Table có thể hiển thị được nhưng Gauge/Stat không aggregate như mong đợi. Kiểm tra field type và parser/transformation.

## 18. Lớp 4 — Transformations

Transformations chạy sau query để đổi data frames trước khi visualization.

### 18.1. Các lỗi thường gặp

- Join by field dùng key khác tên hoặc type.
- Merge không ghép được timestamp/labels.
- Organize fields ẩn nhầm field cần vẽ.
- Rename by regex làm override matcher không còn khớp.
- Reduce chọn calculation không phù hợp.
- Filter fields loại hết dữ liệu.
- Convert field type chuyển number thành string.
- Labels-to-fields tạo quá nhiều columns.

### 18.2. Cách cô lập lỗi

1. Mở Inspect Data trước transformations nếu phiên bản hỗ trợ.
2. Tạm tắt transformations từng bước trong môi trường lab.
3. Kiểm tra frame sau mỗi transformation.
4. Xác định bước đầu tiên làm mất rows/fields hoặc đổi type.
5. Sửa join key/filter/ordering.
6. Bật lại từng bước và xác minh panel.

Không xóa toàn bộ transformations trong production chỉ để thử; clone dashboard hoặc dùng panel lab nếu cần.

### 18.3. Transformation không thay đổi backend data

Nếu transform loại field khỏi panel, dữ liệu nguồn vẫn có thể tồn tại ở backend. Đây là khác biệt giữa trình bày và bảo vệ dữ liệu; không dùng hide field làm security boundary.

## 19. Lớp 4 — Unit, decimals và trục

### 19.1. Sai unit

- Raw fraction 0.03 hiển thị Percent (0–100) thành 0.03% thay vì 3%.
- Duration seconds bị gắn milliseconds.
- Bytes/s bị gắn bits/s mà không nhân 8.
- Unix timestamp bị format như count.

### 19.2. Sai decimals

Một metric count có thể cần số nguyên; rate có thể cần 1–2 chữ số; percentile không cần hàng loạt decimals không có ý nghĩa.

### 19.3. Sai trục

Y-axis min/max cắt dữ liệu làm biến động trông lớn; dual-axis làm hai đại lượng khác unit trông như có quan hệ trực tiếp; log scale không xử lý zero/negative như linear; bar chart trục không bắt đầu từ 0 có thể gây hiểu lầm.

### 19.4. Cách xác minh

So sánh giá trị raw trong Inspect Data, Unit và scale trong Standard options, threshold raw values, tooltip/axis labels và kết quả sau transformation. Nếu raw data đúng nhưng hiển thị sai, sửa presentation field; không sửa query để bù một cách không có chủ đích.

## 20. Lớp 4 — Thresholds, Value mappings và màu

### 20.1. Thresholds áp dụng lên raw values

Nếu query trả fraction 0–1, threshold 5% là 0.05. Nếu query nhân 100 và trả 5, threshold tương ứng là 5. Dùng sai thang có thể khiến panel luôn xanh/đỏ.

### 20.2. Value mappings

Mappings như 0 → OK, 1 → Warning, 2 → Critical phải khớp contract backend. Không map null/No data thành OK.

### 20.3. Màu không chứng minh query đúng

Một panel đỏ có thể là query sai unit/threshold. Kiểm tra raw value, field config và SLO trước khi kết luận có incident.

### 20.4. Màu đi kèm chữ và số

Hiển thị status label, value và unit để người xem không phụ thuộc màu duy nhất. Kiểm tra cả trường hợp Unknown, No data và query error.

## 21. Lớp 4 — Visualization và plugin

### 21.1. Panel type không phù hợp

- Stat nhận nhiều series nhưng không Reduce đúng.
- Gauge thiếu Min/Max hoặc unit.
- Time series nhận field không phải numeric/time.
- Table có frame nhưng cột bị ẩn.
- State timeline thiếu mapping state.
- Logs panel nhận query metric hoặc ngược lại.

### 21.2. Panel plugin thiếu hoặc khác phiên bản

Import dashboard từ môi trường khác có thể thiếu plugin hoặc dùng version khác. Dấu hiệu: Panel “Visualization not found”, options biến mất, JSON field không được nhận diện hoặc panel hiển thị khác sau upgrade. Kiểm tra plugin ID/version và compatibility matrix; không xóa cấu hình tùy tiện để làm panel mở được.

### 21.3. Query result có nhưng panel trắng

1. Inspect Query: xác nhận response có data.
2. Inspect Data: xác nhận fields/rows.
3. Tạm chuyển sang Table trong panel lab để xem raw fields.
4. Kiểm tra time field/numeric field.
5. Kiểm tra transformation.
6. Kiểm tra visualization type và field options.
7. Đọc panel/plugin error.

Nếu Table hiển thị dữ liệu còn Time series trắng, trọng tâm thường là time/numeric fields, frame shape hoặc cấu hình visualization.

## 22. Chẩn đoán Prometheus từ đầu tới cuối

### 22.1. Triệu chứng: Save & test thành công nhưng panel No data

1. Xác nhận datasource UID/type.
2. Mở Prometheus Explore.
3. Chạy query tối thiểu:
   ~~~promql
   up
   ~~~
4. Nếu có series, kiểm tra label set.
5. Chạy metric cụ thể không có variable.
6. Thử range time rộng hơn trong môi trường được phép.
7. Kiểm tra scrape target và sample timestamp.
8. Thử query dashboard sau khi thêm variable.
9. Mở Query inspector để xem query nội suy.

### 22.2. Ví dụ query

~~~promql
up{job="checkout"}
~~~

Nếu có up=1 nhưng query sau trả No data:

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod", service="checkout"}[5m])
)
~~~

vấn đề có thể là metric chưa instrument, label khác, không có traffic, rate window thiếu samples hoặc time range không khớp.

### 22.3. Tách metric absent và zero traffic

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Biểu thức có thể trả empty khi không có series. Nếu instrumentation có series và traffic bằng 0, kết quả có thể là 0. Phải xác định contract metric và tình trạng scrape trước khi map.

### 22.4. Kiểm tra stale và scrape failure

Dùng up, sample timestamps và target status trong Prometheus theo quyền. Nếu up=0, scrape thất bại; nếu series vắng, cần kiểm tra service discovery/target disappearance. Đừng chỉ dựa trên một panel aggregate.

## 23. Chẩn đoán Loki từ đầu tới cuối

### 23.1. Triệu chứng: dashboard log panel trống

1. Kiểm tra Loki datasource Save & test.
2. Mở Loki Explore.
3. Chọn time range biết chắc có logs.
4. Thử selector tối thiểu:
   ~~~logql
   {service="checkout"}
   ~~~
5. Nếu có streams, thêm filter:
   ~~~logql
   {service="checkout"} |= "error"
   ~~~
6. Kiểm tra labels thật, tenant và event timestamps.
7. Kiểm tra pipeline/collector ingest lag.
8. Mở dashboard query inspector để so query đã nội suy.

### 23.2. Parser và pipeline filters

Nếu query selector trả log nhưng parser json hoặc logfmt làm mất kết quả, kiểm tra format thực của log line và parser error. Không thêm parser chỉ vì log trông giống JSON; xác minh payload.

### 23.3. Raw logs vs metric query

LogQL metric query trả số liệu như entries/s; Logs panel hiển thị log lines. Nếu dùng Time series panel, xác nhận query trả metric vector/range đúng dạng và unit tương ứng.

### 23.4. Giới hạn và volume

Query logs quá rộng có thể trả nhiều lines, bị limit hoặc timeout. Thu hẹp time range/selector, dùng label có chọn lọc và chỉ parse trường cần thiết.

## 24. Chẩn đoán Tempo từ đầu tới cuối

### 24.1. Triệu chứng: metrics có exemplar/link nhưng trace không mở

Kiểm tra Tempo datasource và UID, trace ID, export/storage, sampling policy, tenant, quyền truy cập, retention và link URL/datasource.

### 24.2. TraceQL search không có kết quả

Thử query đơn giản theo service attribute đã xác minh. Nếu chưa biết attribute schema, dùng TraceQL builder hoặc Explore theo plugin. Không giả định mọi instrumentation đều gửi resource.service.name giống nhau.

### 24.3. Trace tồn tại nhưng span detail thiếu

Có thể do instrumentation không ghi attribute, collector processor lọc bỏ, sampling/retention hoặc quyền/response scope. Phân biệt trace tree có mặt với attribute chi tiết được ghi.

### 24.4. Liên kết logs và traces

Một link có thể dựa vào derived fields của Loki hoặc trace-to-logs config của Tempo datasource. Panel metrics query đúng không chứng minh cross-signal links đã được cấu hình. Kiểm tra datasource-level config và test bằng một trace/log ID lab.

## 25. Lỗi do quyền: kiểm tra với user thực tế

Một dashboard có thể hoạt động cho admin nhưng thất bại với Viewer.

| Kiểm tra | Admin | Viewer/role thực |
|---|---|---|
| Đăng nhập Grafana | PASS/FAIL | PASS/FAIL |
| Mở folder/dashboard | PASS/FAIL | PASS/FAIL |
| Query datasource Prometheus | PASS/FAIL | PASS/FAIL |
| Query datasource Loki | PASS/FAIL | PASS/FAIL |
| Query datasource Tempo | PASS/FAIL | PASS/FAIL |
| Xem đúng tenant | PASS/FAIL | PASS/FAIL |
| Mở Explore/data links | PASS/FAIL | PASS/FAIL |

Tùy Grafana edition/config, quyền datasource có thể giới hạn ai được query hoặc quản lý. Nếu backend nhận user identity, kết quả có thể khác giữa người dùng. Ghi rõ auth mode; không thay bằng shared admin credential để làm panel chạy cho tất cả.

Không sửa tenant header, datasource proxy hoặc dashboard variables nhằm đọc dữ liệu user không được cấp quyền. Khi thiếu quyền, yêu cầu owner cấp role đúng hoặc xác nhận policy.

## 26. Kiểm thử thay đổi có kiểm soát

1. Lưu trạng thái ban đầu hoặc tạo bản lab.
2. Viết giả thuyết cụ thể.
3. Chọn một thay đổi nhỏ.
4. Kiểm tra bằng Save & test/Explore/Query inspector.
5. So sánh kết quả raw và visualization.
6. Kiểm tra bằng role dự kiến.
7. Ghi kết quả và evidence.
8. Rollback nếu giả thuyết sai hoặc phạm vi vượt mục tiêu.
9. Chỉ đưa vào production theo quy trình review.

**Ví dụ giả thuyết tốt:** “Panel No data vì variable service dùng exact matcher trong khi cho phép multi-select. Khi chuyển sang regex matcher phù hợp, query đã nội suy sẽ match checkout và payment; datasource không thay đổi.”

Không đổi password, URL, query và panel type cùng lúc; đó là nhiều thay đổi không cô lập, có thể gây downtime hoặc che nguyên nhân thật. Khi lưu ảnh/chia sẻ inspector, che token, cookie, headers và endpoint nhạy cảm; không lưu raw logs/traces có PII nếu không được phép.

## 27. Case study — Checkout dashboard báo No data sau khi triển khai

### 27.1. Bối cảnh

Một dashboard checkout có Prometheus panel HTTP 5xx ratio, Loki panel recent error logs và Tempo link mở trace từ exemplars. Sau khi deploy vào staging:
- Prometheus panel có dữ liệu.
- Loki panel trống.
- Tempo link báo không tìm thấy trace.

### 27.2. Giả thuyết ban đầu

Không kết luận cả ba datasource down vì Prometheus panel đã chạy. Loki có thể sai UID, tenant, label hoặc time range; Tempo có thể sai UID, sampling, trace ID hoặc link configuration; cross-signal settings có thể được cấu hình ngoài dashboard JSON.

### 27.3. Thu thập bằng chứng

1. Xác nhận datasource UIDs và Save & test riêng.
2. Mở Loki Explore với cùng tenant và time range.
3. Thử selector service=checkout.
4. So sánh labels staging với production.
5. Kiểm tra Loki ingest lag.
6. Kiểm tra Tempo datasource UID.
7. Tìm trace ID trong Tempo Explore bằng tài khoản có quyền.
8. Kiểm tra sampling và retention.
9. Xem Query inspector/Network cho từng panel/link.
10. Kiểm tra datasource-level derived fields/trace-to-logs config.

### 27.4. Kết quả giả định của lab

- Prometheus: UID metrics-staging đúng.
- Loki: dashboard vẫn tham chiếu logs-prod; Save & test của logs-staging thành công nhưng panel không dùng nó.
- Tempo: trace ID thuộc production nên không tồn tại trong staging tenant.
- Datasource links: staging Tempo không được chọn trong derived-field config.

### 27.5. Sửa có kiểm soát

Sửa Loki UID ở đúng panel/target theo source of truth; chọn trace ID thuộc staging; kiểm tra retention/sampling; cập nhật derived-field mapping theo cấu hình được quản trị; test từng luồng bằng role Viewer staging; ghi diff, owner và rollback.

**Bài học:** Một dashboard nhiều tín hiệu không có một “trạng thái kết nối” duy nhất. Cần xác minh từng datasource, từng target, từng tenant và từng link.

## 28. Bài thực hành A — Phân biệt lỗi kết nối với lỗi query

**Mục tiêu:** Xác định request chưa tới backend hay query bị backend từ chối.

1. Mở datasource Prometheus lab.
2. Ghi UID, type và URL đã được phép xem.
3. Chạy Save & test.
4. Chạy query up trong Explore.
5. Thử một query có metric không tồn tại hoặc label sai trong lab.
6. So sánh lỗi Save & test với kết quả query.
7. Mở Query inspector và ghi HTTP status/body đã làm sạch.
8. Ghi rõ trường hợp nào là connection, trường hợp nào là query/No data.
9. Khôi phục query hợp lệ.

**Tiêu chí đạt:** Không dùng “datasource error” như nhãn chung cho cả network và PromQL.

## 29. Bài thực hành B — Phân biệt authentication với authorization

**Mục tiêu:** Nhận biết credential sai và quyền thiếu mà không dùng admin vượt policy.

1. Dùng hai tài khoản lab được cấp: một role quản trị test và một Viewer.
2. Mở cùng dashboard và datasource.
3. Ghi trạng thái đăng nhập Grafana.
4. Thử query theo quyền được cấp.
5. Nếu có 401/403, xác định request layer từ inspector/log đã làm sạch.
6. Kiểm tra datasource permission và backend tenant theo quyền quản trị lab.
7. Không thay credential của Viewer thành credential admin.
8. Ghi kết quả khác nhau giữa auth và authorization.

**Tiêu chí đạt:** Giải thích được một người có thể xem dashboard nhưng không được query datasource hoặc tenant.

## 30. Bài thực hành C — Query đúng nhưng visualization sai

**Mục tiêu:** Tách data frame lỗi khỏi panel configuration lỗi.

1. Tạo panel Prometheus query trả error_ratio = 0.03.
2. Mở Query inspector và xác nhận raw value.
3. Chọn Table visualization và Inspect Data.
4. Chuyển sang Stat.
5. Kiểm tra unit Percent (0.0–1.0) và threshold raw value.
6. Cố ý đổi sang unit sai trong lab để quan sát.
7. Kiểm tra decimals và color.
8. Thử một transformation rename field, quan sát override có còn khớp.
9. Khôi phục cấu hình đúng.

**Tiêu chí đạt:** Xác định được query trả dữ liệu đúng nhưng lỗi nằm ở unit/field/visualization.

## 31. Bài thực hành D — Chẩn đoán No data trong Loki và Tempo

**Mục tiêu:** Phân biệt label/time range/ingestion/sampling.

1. Chạy Loki selector tối thiểu trong Explore.
2. Thêm filter error từng bước.
3. Kiểm tra event timestamps và time range.
4. Tìm một trace ID demo trong Tempo.
5. Chạy TraceQL theo service attribute đã xác minh.
6. So sánh kết quả bằng account lab có quyền.
7. Kiểm tra tenant và sampling/retention.
8. Ghi nguyên nhân cụ thể cho mỗi No data.

**Tiêu chí đạt:** Không kết luận Loki/Tempo down chỉ từ một panel trống.

## 32. Bài thực hành E — Chẩn đoán panel Mixed và cross-signal links

**Mục tiêu:** Kiểm tra từng target và link độc lập.

1. Tạo panel lab Mixed gồm Prometheus query A và Loki query B.
2. Mở Query inspector, ghi status/refId của từng target.
3. Cố ý dùng datasource UID không tồn tại cho B trong bản lab.
4. Quan sát A còn kết quả nhưng B lỗi.
5. Khôi phục UID đúng.
6. Tạo data link mở Tempo trace bằng trace ID demo.
7. Kiểm tra Tempo datasource/tenant và link.
8. Ghi rằng panel A thành công không chứng minh B và Tempo link thành công.

**Tiêu chí đạt:** Kiểm kê đủ panel-level, target-level datasource và datasource/link configuration ngoài panel.

## 33. Troubleshooting theo dấu hiệu

| Triệu chứng | Lớp ưu tiên | Bằng chứng cần tìm |
|---|---|---|
| Save & test timeout | Connection | URL, DNS, proxy, TLS, backend health |
| Certificate verify failed | Connection | CA chain, SAN, expiry, system clock |
| Connection refused | Connection | Host/port/listener/network policy |
| 401 từ datasource | Authentication | Auth mode, credential validity, request origin |
| 403 ở một user | Authorization | Grafana RBAC, datasource permission, tenant |
| Admin query được, Viewer không | Authorization | Test identity, backend policy, passthrough |
| Data source not found | Reference/connection config | Datasource UID/type/org |
| PromQL parse error | Query | Syntax, function, selector |
| LogQL selector rỗng | Query/data availability | Labels, tenant, event time, ingest |
| TraceQL rỗng | Query/data availability | Attributes, sampling, retention, tenant |
| Query chạy nhưng No data | Query | Labels, variables, range, stale/ingest |
| Query A chạy, B lỗi | Query/dependency | Mixed target RefId và datasource UID |
| Variable dropdown trống | Query/authorization | Variable datasource, query, permission |
| Query Inspector có data, panel trắng | Visualization | Data frame, time/numeric fields, plugin |
| Table đúng, Time series sai | Visualization | Frame format, timestamp, numeric type |
| Giá trị đúng nhưng % sai | Visualization | Unit scale, query multiplier |
| Panel luôn đỏ | Visualization | Raw values, thresholds, field override |
| Stat xanh khi No data | Visualization/semantics | Null mapping, No data state |
| Transformation làm mất rows | Visualization/data processing | Join key, filter, order |
| Plugin visualization not found | Visualization/plugin | Plugin ID/version |
| Dashboard import lỗi một panel | Dependency | Plugin, library UID, datasource refs |
| Logs/traces link không mở | Cross-signal | Derived fields, Tempo UID, tenant, trace ID |
| Một panel chậm hơn các panel khác | Query/performance | Query duration, cardinality, response size |
| Query trả partial result | Query/backend | Per-target errors, shard/tenant warnings |
| Sai dữ liệu environment | Reference/config | Datasource UID mapping và endpoint |
| Lỗi chỉ xảy ra sau đổi variable | Query | Interpolation, multi-value, All |
| Panel đúng ở admin nhưng sai ở Viewer | Authorization | Identity passthrough, permissions, tenant |
| No data ở mép phải | Time/ingestion | Now delay, scrape/ingest lag, time zone |
| Alert có nhưng panel chưa đổi | Time/architecture | Alert eval vs dashboard query/refresh |

## 34. Câu hỏi tự kiểm tra

**Câu 1.** Bốn lớp lỗi chính trong bài là gì?

**Câu 2.** Vì sao Save & test thành công chưa chứng minh dashboard chạy đúng?

**Câu 3.** Một lỗi DNS xảy ra ở Grafana container có thể không tái hiện từ laptop vì sao?

**Câu 4.** Browser-direct và server-side proxy khác nhau ở vị trí nào cần kiểm tra network?

**Câu 5.** Certificate hostname mismatch nên xử lý ở đâu?

**Câu 6.** Authentication khác authorization thế nào?

**Câu 7.** Vì sao admin query được không chứng minh Viewer có quyền?

**Câu 8.** 401 và 403 thường biểu thị điều gì, và vì sao cần xác định request layer?

**Câu 9.** Tenant header sai có thể dẫn đến các triệu chứng nào?

**Câu 10.** Dashboard có panels Loki nhưng variable query dùng Prometheus, lỗi variable có thể gây gì?

**Câu 11.** Mixed panel cần kiểm tra những datasource references nào?

**Câu 12.** Vì sao PromQL hợp lệ vẫn trả No data?

**Câu 13.** Vì sao rate(counter[10s]) có thể không đủ samples?

**Câu 14.** LogQL stream selector có kết quả nhưng parser làm rỗng, nên kiểm tra gì?

**Câu 15.** Tempo không tìm thấy trace có thể do sampling/retention không?

**Câu 16.** Zero, No data, null và stale khác nhau thế nào?

**Câu 17.** Data frame đúng nhưng panel trắng thì kiểm tra gì?

**Câu 18.** Vì sao transformation Hide field không phải security boundary?

**Câu 19.** Threshold 5% phải đặt bao nhiêu nếu raw query trả fraction?

**Câu 20.** Vì sao Query inspector hữu ích hơn chỉ nhìn thông báo lỗi panel?

**Câu 21.** Backend query nhanh nhưng panel chậm có thể do đâu?

**Câu 22.** Khi lỗi chỉ xảy ra ở một RefId của Mixed panel, nên làm gì?

**Câu 23.** Vì sao link metrics → traces có thể hỏng dù Prometheus query chạy?

**Câu 24.** Khi sửa lỗi, vì sao chỉ thay một yếu tố mỗi lần?

**Câu 25.** Khi nào cần nhờ owner/admin thay vì tự sửa?

### Gợi ý đáp án

1. Connection, authentication/authorization, query và visualization.
2. Nó chỉ kiểm tra health/connectivity cơ bản, không xác minh mọi query, variables, tenant, user hoặc panel.
3. Vì request server-side được thực thi trong network namespace/container khác.
4. Direct cần browser route/CORS; proxy cần Grafana server route tới backend.
5. Certificate/SAN/CA trust và hostname backend; không tắt TLS verification lâu dài.
6. Authentication xác định danh tính; authorization xác định quyền.
7. Admin có quyền rộng hơn, backend passthrough/tenant có thể khác.
8. 401 thường là credential/identity; 403 thường là policy/permission; proxy/backend có thể biến đổi mã.
9. 403, empty result hoặc truy vấn sai tenant tùy backend.
10. Dropdown rỗng hoặc panel nhận variable không hợp lệ.
11. Panel-level và từng target-level datasource; thêm variable/annotation/link liên quan.
12. Sai label, time range, tenant, metric absent, scrape delay, variable interpolation.
13. Cửa sổ ngắn hơn scrape cadence có thể không có đủ samples.
14. Log format thực, parser và thứ tự pipeline stages.
15. Có; sampling có thể bỏ span, retention có thể xóa trace.
16. Zero là giá trị đo bằng 0; No data không có kết quả; null là field/point thiếu; stale là dữ liệu không còn cập nhật.
17. Field types, time/numeric fields, transformations, unit và panel plugin.
18. Nó chỉ thay presentation, payload/backend data có thể vẫn còn.
19. 0.05.
20. Nó cho biết request/query đã gửi, response, thời gian và target gây lỗi.
21. Rendering, quá nhiều rows/series, transformations, browser/plugin.
22. Kiểm tra RefId, UID, response/error riêng; không kết luận cả panel/source hỏng.
23. Tempo UID, trace ID, derived fields, tenant hoặc datasource-level configuration.
24. Để cô lập nguyên nhân và có thể rollback chính xác.
25. Khi cần quyền admin/backend, đổi credential, network/proxy, tenant hoặc cấu hình production ngoài phạm vi.

## 35. Checklist trước khi đóng một lỗi Grafana

- [ ] Ghi dashboard UID, panel ID/title, datasource type/UID và thời gian lỗi.
- [ ] Xác định lỗi ở connection, auth/authorization, query hay visualization.
- [ ] Kiểm tra đúng nơi request được thực thi: browser, Grafana server hay proxy.
- [ ] Xác nhận URL, DNS, port, TLS và route theo quyền.
- [ ] Không tắt TLS verification như giải pháp lâu dài.
- [ ] Phân biệt Grafana login với datasource/backend authentication.
- [ ] Kiểm tra authorization ở Grafana, datasource và backend tenant.
- [ ] Không dùng admin làm bằng chứng cho Viewer.
- [ ] Xác nhận datasource UID/type và plugin version.
- [ ] Kiểm tra panel-level và từng target-level datasource.
- [ ] Kiểm tra variable/annotation/Library panel references.
- [ ] Thử query tối thiểu trong Explore.
- [ ] Xem query đã nội suy trong Query inspector.
- [ ] Xác minh labels, metric names và field schema.
- [ ] Kiểm tra time range, timezone, Now delay và ingestion lag.
- [ ] Phân biệt zero, No data, null, stale và error.
- [ ] Kiểm tra scrape interval/rate window với Prometheus.
- [ ] Kiểm tra event time/ingestion với Loki.
- [ ] Kiểm tra sampling/export/retention với Tempo.
- [ ] Xem từng RefId của Mixed panel.
- [ ] Kiểm tra response/data frames trong Inspect Data.
- [ ] Xác minh transformation không loại nhầm field/rows.
- [ ] Kiểm tra field type, unit, decimals, thresholds và mappings.
- [ ] Kiểm tra visualization plugin/type và version.
- [ ] Đo query duration, response size và browser rendering.
- [ ] Thử với user/role dự kiến.
- [ ] Không lộ secrets/PII trong inspector, screenshots hoặc tickets.
- [ ] Chỉ thay một yếu tố theo giả thuyết và ghi bằng chứng.
- [ ] Có rollback nếu sửa query/config/panel.
- [ ] Sau sửa, kiểm tra lại Prometheus, Loki, Tempo và cross-signal links liên quan.
- [ ] Ghi rõ nguyên nhân gốc, phạm vi ảnh hưởng và kết quả xác minh.

## 36. Tài liệu tham khảo chính thức

Các trang dưới đây là điểm bắt đầu để đối chiếu theo Grafana version, plugin và cách triển khai của tổ chức:

1. **Grafana — Troubleshoot dashboards:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/troubleshoot-dashboards/ — các vấn đề thường gặp về dashboard, query và hiển thị.
2. **Grafana — Data sources:** https://grafana.com/docs/grafana/latest/datasources/ — quản lý datasource, cấu hình và kiểm tra kết nối.
3. **Grafana — Explore:** https://grafana.com/docs/grafana/latest/visualizations/explore/ — chạy query độc lập và điều tra metrics/logs/traces.
4. **Grafana — Panel inspector:** https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/ — Inspect data, query, stats và response.
5. **Grafana — Query inspector:** https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-inspector/ — kiểm tra request/response của query.
6. **Grafana — Data source permissions:** https://grafana.com/docs/grafana/latest/administration/data-source-management/data-source-permissions/ — quản lý quyền truy cập datasource, tùy edition.
7. **Grafana — Configure authentication:** https://grafana.com/docs/grafana/latest/setup-grafana/configure-security/configure-authentication/ — xác thực người dùng Grafana.
8. **Grafana — Configure authorization:** https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/ — role và permission model.
9. **Prometheus — Querying basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/ — selector, range vectors và PromQL.
10. **Prometheus — Query functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/ — rate(), increase() và các hàm.
11. **Grafana Loki — LogQL:** https://grafana.com/docs/loki/latest/query/ — stream selectors, filters và metric queries.
12. **Grafana Tempo — TraceQL:** https://grafana.com/docs/tempo/latest/traceql/ — truy vấn spans/traces.

URL, menu và khả năng cụ thể có thể thay đổi theo phiên bản Grafana, edition, plugin và backend. Dùng tài liệu tương ứng với phiên bản đang chạy; không coi ví dụ trong bài là thay thế cho contract/API của môi trường thực tế.

## 37. Ghi nhớ

**Bốn nhóm lỗi cần bốn cách chứng minh khác nhau.** Kết nối hỏi Grafana có liên lạc được backend không; xác thực/phân quyền hỏi ai đang kết nối và được phép làm gì; truy vấn hỏi backend có hiểu và trả đúng dữ liệu không; trực quan hóa hỏi Grafana có diễn giải đúng data frame không. Một lỗi hiển thị có thể đi qua nhiều lớp, vì vậy cần tìm **request đầu tiên thất bại** và bằng chứng ở đúng tầng.

**Save & test, Explore, Query inspector và Inspect Data trả lời những câu hỏi khác nhau.** Save & test kiểm tra health cơ bản; Explore cô lập query; Query inspector cho thấy request/response; Inspect Data cho biết fields và values; browser/server/backend logs giúp xác định tầng mạng hoặc quyền khi cần. Dùng đúng công cụ và thử bằng role thực tế.

**Chẩn đoán tốt là thay đổi ít, kiểm chứng rõ.** Không đổi credential để chữa label mismatch, không sửa PromQL để chữa DNS, không đổi threshold để che No data, và không dùng admin để vượt quyền. Khi đã xác định nguyên nhân, ghi lại scope, fix, kiểm thử từng tín hiệu Prometheus/Loki/Tempo liên quan và rollback nếu cần. Một dashboard đáng tin không chỉ hiển thị đẹp: nó phải giúp người vận hành biết **dữ liệu đến từ đâu, quyền nào đang được dùng, query nào đã chạy và vì sao kết quả được trình bày như vậy**.
