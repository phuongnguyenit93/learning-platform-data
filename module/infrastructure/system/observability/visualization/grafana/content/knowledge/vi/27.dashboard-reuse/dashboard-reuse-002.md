# Dùng UID ổn định cho liên kết và quản lý vòng đời

> **Chương:** Tái sử dụng dashboard  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Bối cảnh:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Bài học này tập trung vào danh tính lâu dài của dashboard, đường liên kết và quy trình thay đổi có kiểm soát.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý nghĩa **dashboard UID** và phân biệt với numeric ID, title, URL slug, folder UID, datasource UID, panel ID và library element UID.
2. Hiểu vì sao UID giúp giữ liên kết ổn định sau khi đổi tiêu đề, chuyển folder hoặc cập nhật dashboard.
3. Xác định quy tắc **cùng dashboard logic thì giữ UID**, còn **dashboard độc lập thì cấp UID mới**.
4. Thiết kế quy ước cấp UID có chủ sở hữu, tránh trùng và không phụ thuộc tên tạm.
5. Tạo dashboard links và data links giữ đúng UID, variables, time range và organization context.
6. Nhận diện tác động của việc đổi tên variable, panel ID hoặc datasource UID ngay cả khi dashboard UID không đổi.
7. Quản lý UID trong JSON export/import, dashboard API và file provisioning, không dùng numeric ID làm khóa giữa các môi trường.
8. Tái sử dụng cùng dashboard definition cho lab, staging, production mà vẫn xử lý đúng datasource/folder mappings.
9. Phân biệt dashboard version, schemaVersion, Git revision và UID.
10. Lập quy trình tạo, review, phát hành, thay đổi, deprecate và retire dashboard.
11. Kiểm thử links của runbook, alert, dashboard, Grafana Explore và các công cụ quan sát liên quan.
12. Hoàn thành lab chứng minh dashboard UID ổn định và clone có UID riêng.

**Câu hỏi trung tâm:** “Đường liên kết nào vẫn dẫn tới đúng dashboard logic sau nhiều lần sửa nội dung, đổi tên hoặc triển khai, và điều kiện nào có thể làm liên kết ấy gãy dù UID không đổi?”

## 2. Vì sao UID là nền tảng của việc tái sử dụng dashboard?

Dashboard Grafana không chỉ được truy cập từ giao diện Browse. Một dashboard quan trọng còn được tham chiếu từ:

- Runbook xử lý sự cố;
- Alert notifications, incident tickets và postmortems;
- Trang wiki, tài liệu kỹ thuật, hệ thống đào tạo;
- Dashboard khác bằng dashboard links và data links;
- Portal vận hành, trang danh mục service;
- Các panel drill-down theo metrics Prometheus;
- Links sang Explore Loki hoặc Tempo;
- Bookmark của đội on-call;
- Scripts/API và pipelines provisioning;
- Bộ regression tests sau release.

Giả sử tiêu đề dashboard đổi từ “Checkout Overview” thành “Checkout — SLO & Dependencies”. Nếu identity bị tạo lại theo title, các links lưu trước đó có thể không còn hợp lệ. UID giúp định danh đối tượng không phụ thuộc title.

### 2.1. URL theo UID

Một đường dẫn dashboard thường gặp có dạng:

~~~text
https://grafana.example.com/d/checkout-overview/checkout-slo
                              |--------------| |----------|
                                   UID           URL slug
~~~

Trong cấu trúc này, UID là thành phần nhận diện dashboard. Slug chủ yếu làm URL dễ đọc và có thể thay đổi theo tiêu đề.

### 2.2. UID không phải tất cả

Giữ nguyên UID giúp bảo toàn identity nhưng **không tự bảo đảm**:

- Người dùng vẫn được phép truy cập sau khi chuyển folder;
- Panel còn dùng đúng Prometheus/Loki/Tempo datasource;
- Variable names chưa đổi;
- Panel deep links vẫn trỏ tới panel ID cũ;
- Alert hoặc runbook còn truyền đúng time range;
- Dashboard vẫn còn tồn tại trong đúng organization;
- Query không bị No data hoặc permission denied;
- Đường dẫn cũ được redirect nếu UID bị đổi thật.

UID là điều kiện quan trọng nhưng cần đi cùng quản trị nội dung và liên kết.

## 3. Phân biệt các định danh trong Grafana

| Loại định danh | Ví dụ | Mục đích | Tính ổn định cần kỳ vọng |
|---|---|---|---|
| Dashboard UID | checkout-overview | Định danh dashboard trong organization | Giữ ổn định với cùng dashboard logic |
| Numeric dashboard ID | 125 | Khóa nội bộ trong database Grafana | Không ổn định khi chuyển instance |
| Dashboard title | Checkout — SLO | Tên hiển thị | Có thể đổi |
| Dashboard URL slug | checkout-slo | Mô tả URL dễ đọc | Có thể đổi khi đổi title |
| Folder UID | team-checkout | Nhận diện folder | Quản lý riêng với dashboard |
| Datasource UID | prometheus-prod | Nhận diện Prometheus/Loki/Tempo datasource | Quản lý riêng theo môi trường |
| Panel ID | 7 | Nhận diện panel trong dashboard | Có thể đổi khi copy hoặc rebuild |
| Library element UID | shared-request-rate | Nhận diện library element nếu có | Có vòng đời độc lập |
| Organization context | orgId=1 | Chọn organization | Phụ thuộc nơi triển khai |

Ví dụ chỉ minh họa; tên UID phải tuân thủ tập ký tự và giới hạn độ dài của Grafana phiên bản đang dùng.

### 3.1. Dashboard UID và numeric ID

Một dashboard có UID giống nhau trên hai Grafana instances độc lập có thể nhận numeric ID khác nhau:

| Instance | UID | Numeric ID |
|---|---|---:|
| Grafana lab | checkout-overview | 24 |
| Grafana staging | checkout-overview | 86 |
| Grafana production | checkout-overview | 317 |

Không dùng numeric ID làm định danh đối chiếu giữa các server. UID thường là lựa chọn phù hợp cho API và URL của dashboard logic.

### 3.2. Dashboard UID và title

Title có thể đổi để phục vụ người xem. Nếu vẫn là dashboard theo dõi Checkout SLO, UID nên giữ. Nếu dashboard biến thành một sản phẩm khác hoàn toàn, chẳng hạn payment financial analytics, nên cấp UID khác vì semantic contract đã thay đổi.

### 3.3. Folder UID và datasource UID

Dashboard UID xác định dashboard; folder UID xác định nơi tổ chức; datasource UID xác định nguồn query. Chúng có thể cùng xuất hiện trong deployment nhưng không thay thế nhau.

Sau khi đổi folder, UID dashboard vẫn giữ được nhưng quyền Viewer có thể thay đổi. Sau khi đổi datasource UID, dashboard vẫn mở nhưng query có thể thất bại.

### 3.4. Panel ID

Khi mở panel-specific link, hệ thống có thể cần thêm panel ID. UID ổn định nhưng panel bị xóa hoặc dựng lại với ID khác thì deep link có thể gãy. Kiểm thử panel IDs sau những thay đổi layout lớn.

## 4. Quy tắc “cùng dashboard logic, giữ UID”

Dùng UID như một **hợp đồng danh tính**, không phải chuỗi trang trí.

### 4.1. Những thay đổi thường nên giữ UID

- Sửa title/description/tags;
- Di chuyển sang folder khác;
- Sắp xếp lại panels;
- Cập nhật PromQL/LogQL/TraceQL;
- Thay đổi units, legends, thresholds;
- Bổ sung variables hoặc transformations;
- Tạo links từ metrics sang logs/traces;
- Tối ưu hiệu năng truy vấn;
- Cập nhật dashboard qua Git/provisioning;
- Nâng phiên bản dashboard JSON theo schema được hỗ trợ.

Nếu câu hỏi vận hành, nhóm người xem và logical service scope cơ bản không đổi, giữ UID giúp runbooks và links tiếp tục hoạt động.

### 4.2. Những thay đổi nên cấp UID khác

- Save as một dashboard độc lập tồn tại song song;
- Dùng layout cũ để tạo dashboard cho service khác với vòng đời riêng;
- Tách một dashboard overview thành dashboard chuyên sâu độc lập;
- Tạo bản thử nghiệm trong cùng organization và không muốn ghi đè bản gốc;
- Thay đổi mục đích sử dụng đến mức links cũ dẫn người dùng tới nội dung khác;
- Tạo bản thay thế cần chuyển đổi có kế hoạch, không thể giữ semantic contract cũ.

### 4.3. Bài kiểm tra về identity

Trước khi quyết định giữ UID, hỏi:

1. Người mở URL cũ có vẫn mong đợi cùng loại câu trả lời?
2. Scope chính và datasource meaning có tương đương?
3. Dashboard mới có cần được vận hành song song với dashboard cũ?
4. Hai dashboard có owner/release cadence khác nhau?
5. Alert/runbook cũ còn phù hợp nếu trỏ tới nội dung mới?

Nếu trả lời không nhất quán, cần review sự thay đổi ở cấp hợp đồng, không đổi UID tùy tiện.

## 5. Thiết kế quy ước UID bền vững

Có thể để Grafana tự sinh UID hoặc dùng quy ước do nhóm chọn. Quan trọng nhất là **cấp một lần và lưu lại**.

### 5.1. Một số UID minh họa

~~~text
checkout-overview
checkout-dependencies
payment-slo
platform-db-connections
platform-kafka-health
oncall-service-health
~~~

Quy ước tốt thường:

- Ngắn, dễ tra cứu và ổn định;
- Gắn với domain hoặc logical purpose;
- Không chứa tên cá nhân;
- Không nhúng ngày tháng, ticket hoặc phiên bản deploy;
- Tránh giá trị thay đổi theo môi trường khi cùng một dashboard được promote;
- Có catalog để kiểm tra trùng UID;
- Phù hợp tập ký tự/độ dài mà Grafana hỗ trợ.

### 5.2. Không tự sinh UID từ title mỗi lần deploy

Ví dụ pipeline xây UID từ title “Checkout Overview” thì sau khi đổi title thành “Checkout Reliability” có thể sinh UID mới. Đây là một lỗi thiết kế thường gặp.

Có thể dùng title để đề xuất UID **lần đầu** nhưng sau đó phải pin UID trong source of truth. Khi title đổi, không tạo UID mới.

### 5.3. UID theo environment: khi nào cần?

Nếu lab và production là hai Grafana instances hoặc organizations tách biệt và cùng triển khai một dashboard logic, có thể giữ cùng UID checkout-overview.

Nếu lab và production là hai dashboard khác nhau **trong cùng một organization**, phải cấp UID khác để tránh collision, hoặc thiết kế một dashboard có variables environment phù hợp.

### 5.4. UID không nhất thiết phải dễ đoán

UID tự sinh ngẫu nhiên vẫn có thể bền vững nếu được lưu trong JSON/Git/catalog và không bị tạo lại. UID có ý nghĩa giúp người vận hành dễ đọc URL nhưng cần kiểm tra collision.

## 6. Dashboard URL: UID, slug, org và time range

Ví dụ:

~~~text
https://grafana.example.com/d/checkout-overview/checkout-slo?orgId=1&from=now-6h&to=now
                             ^ UID             ^ slug
~~~

Các thành phần cần hiểu:

- Host/base URL: đúng Grafana instance;
- Dashboard UID: đúng dashboard logic;
- Slug: dễ đọc, có thể thay đổi;
- Organization: đúng phạm vi truy cập;
- Time range: tương ứng thời điểm sự cố;
- Variables: tương ứng service, region, cluster hoặc environment;
- Panel-specific context: nếu link tới một panel.

### 6.1. Đổi title có thể đổi slug

Đừng coi slug là định danh. Trong nhiều trường hợp, Grafana có thể giải quyết URL theo UID và sinh slug chuẩn, nhưng không khẳng định reverse proxy, custom rewrite hoặc mọi phiên bản đều hành xử như nhau.

Sau rename, ưu tiên lấy URL mới bằng Share/Copy link, rồi xác minh link cũ và mới bằng role thực tế.

### 6.2. Dùng link builder thay vì tự lắp chuỗi

Grafana có thể thay đổi tham số URL, cấu trúc Explore hoặc cách encode variables theo phiên bản. Khi có lựa chọn UI:

1. Mở dashboard/panel;
2. Chọn Share/Copy link hoặc Data link editor;
3. Bật lựa chọn giữ time range và variables nếu cần;
4. Copy URL do UI tạo;
5. Mở bằng Viewer;
6. Kiểm tra UID đích, scope và dữ liệu.

### 6.3. Không nhầm URL hoạt động với dữ liệu hợp lệ

Một link có thể trả trang dashboard nhưng panels No data. Phải kiểm tra datasource UID, query labels, role, organization và freshness. Đánh giá link stability cần cả **navigation** lẫn **semantic correctness**.

## 7. Dashboard links giữa các bảng điều khiển

Ví dụ một bộ dashboards:

~~~mermaid
flowchart TD
    A["Checkout overview (checkout-overview)"] --> B["Dependency health (checkout-dependencies)"]
    A --> C["Error details (checkout-errors)"]
    A --> D["Database pools (platform-db-connections)"]
    B --> E["Explore Loki/Tempo"]
    C --> E
    D --> E
~~~

Mỗi dashboard được dùng làm đích cần UID độc lập. Links nên giữ những variables có ý nghĩa ở cả hai phía.

### 7.1. Bảo toàn context của điều tra

Một người trực đang chọn:

~~~text
service     = checkout
environment = prod
region      = ap-southeast-1
time range  = 09:00–10:00 UTC
~~~

Khi mở checkout-dependencies, link cần giữ ít nhất service, environment, region và time range nếu đích có các dimensions này. Nếu destination không có region, ghi rõ phạm vi sẽ rộng hơn.

### 7.2. Query parameters của variables

Trong những dạng URL dashboard phổ biến, variable có thể được truyền bằng tham số tên bắt đầu với var-.

~~~text
.../d/checkout-dependencies/dependencies?var-service=checkout&var-region=ap-southeast-1
~~~

Đây là minh họa một phần URL. Multi-value/All, encoding, time range và organization cần được thử bằng link builder của Grafana.

### 7.3. Variable name cũng là một phần hợp đồng

Nếu dashboard đích đổi variable từ service thành app, URL chứa var-service có thể không còn tác dụng. UID vẫn đúng nhưng dashboard hiển thị toàn bộ services thay vì checkout.

Khi rename variable:

- Tìm consumers sử dụng var-service;
- Chỉnh links/templating tương ứng;
- Test single, multi và All;
- Xác minh target query không bị nới scope ngoài ý muốn.

## 8. Panel deep links và links trong Table

Một data link từ Table row thường cần cả dashboard UID và field values, ví dụ service, route, region.

### 8.1. Deep link vào panel

Một số đường dẫn tới panel dùng query parameters chứa panel ID. Dashboard UID chỉ đảm bảo tìm đúng dashboard; panel ID cần còn đúng panel.

Khi:

- Xóa và tạo lại panel;
- Copy/paste panels;
- Rebuild dashboard JSON;
- Chuyển dashboard layout;

hãy kiểm tra ID của panel đích và mọi links tham chiếu.

### 8.2. Link trong Table phải lấy đúng group key

Ví dụ một bảng Prometheus có các cột:

~~~text
service | region | error_ratio
checkout | ap-southeast-1 | 0.034
payment  | eu-west-1     | 0.008
~~~

Data link của hàng checkout phải chuyển đúng service và region của **hàng được bấm**, không lấy biến global có giá trị khác.

Nếu Table đã dùng transformations Join by field hoặc Organize fields, cần xác nhận labels còn đủ để tạo link.

### 8.3. Link không thay thế kiểm tra quyền

Một Viewer có thể đọc dashboard nguồn nhưng không có quyền mở folder của dashboard đích hoặc Loki datasource. Đường link không cấp quyền tự động.

## 9. UID và liên kết Metrics → Logs → Traces

Định danh dashboard là phần bên ngoài của hành trình điều tra. Datasource và telemetry identity là phần bên trong.

### 9.1. Metrics Prometheus

Một panel có thể query:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Một data link từ series checkout sang dashboard chi tiết cần target dashboard UID, service scope và time range. Không để route tới dashboard cũ sau khi deploy.

### 9.2. Logs Loki

Ví dụ LogQL:

~~~logql
{service_name="checkout", env="prod"} | json | level="error"
~~~

Từ dashboard metrics sang Loki Explore, ngoài link destination cần ánh xạ service sang service_name nếu schema khác. Datasource UID phải hợp lệ trong organization/environment.

### 9.3. Traces Tempo

Ví dụ TraceQL:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Link tới Tempo phải giữ service/time range hoặc trace ID nếu có exemplar/derived field. Correlation theo service/time không tự chứng minh cùng một request.

### 9.4. Bảng định danh nhiều tầng

| Link | Định danh cần giữ | Phụ thuộc khác |
|---|---|---|
| Alert → Grafana dashboard | Dashboard UID | Host, org, permissions, time range |
| Dashboard → dashboard | Dashboard UID đích | Variables, folder permissions |
| Dashboard → panel | Dashboard UID + panel ID | Panel còn đúng mục đích |
| Dashboard → Explore | Datasource UID/context | Query, schema, tenant |
| Loki log → Tempo trace | Trace ID + Tempo datasource | Sampling, retention, trace context |
| Dashboard → runbook | Document URL/ID | Đường dẫn tài liệu và quyền đọc |

Không dùng một UID của dashboard để thay thế datasource UID hoặc trace ID.

## 10. Export/import JSON: giữ UID, không giữ numeric ID

Khi chuyển dashboard definition qua Git hoặc môi trường khác, phải quản lý field uid.

### 10.1. Ví dụ JSON rút gọn

~~~json
{
  "id": null,
  "uid": "checkout-overview",
  "title": "Checkout - Service Overview",
  "tags": ["checkout", "observability"],
  "timezone": "browser",
  "panels": [],
  "templating": {"list": []}
}
~~~

Đây là **trích đoạn minh họa**, chưa phải dashboard hoàn chỉnh. Export từ phiên bản Grafana thực tế có thể cần schemaVersion và nhiều fields khác. Không sao chép trích đoạn này làm payload production.

### 10.2. Quy tắc import cùng dashboard logic

- Giữ uid khi chỉ cập nhật cùng dashboard;
- Không dựa vào numeric id giữa instances;
- Kiểm tra dashboard schema/version;
- Kiểm tra folder và datasource UIDs;
- Kiểm tra variables và data links;
- Kiểm tra UID đã có dashboard khác sở hữu chưa;
- Readback sau import;
- Chạy regression tests.

### 10.3. Import clone độc lập

Nếu tạo một dashboard mới dựa trên JSON gốc, phải cấp UID mới. Nếu giữ UID cũ trong cùng organization, import có thể báo conflict hoặc yêu cầu overwrite.

Không bật overwrite chỉ vì muốn “cho import chạy”; trước tiên phải xác minh UID hiện có thực sự thuộc cùng dashboard logic và bạn có quyền thay đổi.

### 10.4. Export không tự là source of truth

Một file export bất kỳ có thể có giá trị phục hồi nhưng không thay thế Git/provisioning policy. Nếu team dùng dashboards-as-code, nguồn chuẩn phải được xác định để tránh UI và file cùng viết tranh chấp.

## 11. Dashboard API và UID

Các phiên bản Grafana có thể có nhiều API surfaces, gồm API dashboard truyền thống và resource-style APIs mới. Các mẫu dưới đây chỉ minh họa API truyền thống; kiểm tra tài liệu của bản Grafana cụ thể trước khi đưa vào automation.

### 11.1. Tra cứu bằng UID

~~~http
GET /api/dashboards/uid/checkout-overview
Authorization: Bearer <TOKEN>
~~~

Endpoint theo UID giúp xác định dashboard có tồn tại, title là gì và metadata có phù hợp không. Token trong ví dụ là placeholder; không lưu secrets trong Git hoặc báo cáo.

### 11.2. Tạo/cập nhật bằng API truyền thống

Ví dụ endpoint thường dùng:

~~~http
POST /api/dashboards/db
Authorization: Bearer <TOKEN>
Content-Type: application/json
~~~

Payload rút gọn:

~~~json
{
  "dashboard": {
    "id": null,
    "uid": "checkout-overview",
    "title": "Checkout - Service Overview",
    "panels": []
  },
  "folderUid": "team-checkout",
  "overwrite": false,
  "message": "Register checkout dashboard"
}
~~~

Payload không phải dashboard definition đầy đủ cho mọi phiên bản. Dùng schemaVersion, revision và các trường do API hiện tại yêu cầu.

### 11.3. Trước khi cập nhật dashboard

1. Tra cứu UID hiện có;
2. Đọc owner/source of truth;
3. Kiểm tra revision/version để tránh ghi đè đồng thời;
4. Xác minh payload update đúng logical dashboard;
5. Kiểm tra folderUid, datasource mapping và permission;
6. Chỉ cho overwrite khi policy cho phép và đã hiểu tác động;
7. Đọc lại dashboard sau update;
8. Chạy smoke tests điều hướng.

### 11.4. Idempotency cần kiểm chứng

Cùng UID giúp pipeline nhận diện đối tượng nhưng chưa tự đảm bảo kết quả chạy lặp lại giống nhau nếu:

- Hai workers cùng ghi dashboard;
- Payload thay đổi UID, folder hoặc datasource;
- Provisioning ghi đè UI edit;
- API version khác;
- Version conflicts;
- Variables/schema migration không tương thích.

Thử deploy cùng revision hai lần trong lab, xác minh không sinh dashboard trùng và nội dung không lệch.

## 12. File provisioning và UID

Dashboard provisioning qua file thường gồm:

- Provider configuration;
- Dashboard JSON definitions;
- Folder/org placement;
- Datasource provisioning riêng;
- Git/change management.

### 12.1. Ví dụ provider

~~~yaml
apiVersion: 1
providers:
  - name: checkout-dashboards
    orgId: 1
    folderUid: team-checkout
    type: file
    disableDeletion: false
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/checkout
~~~

Ví dụ là cấu hình khái niệm. Cần đối chiếu provider schema, folder existence, path mount và behavior của phiên bản triển khai; không copy trực tiếp vào production khi chưa kiểm chứng.

### 12.2. UID trong dashboard JSON được provision

Khi file đổi panel/query nhưng UID giữ nguyên, Grafana có thể đồng bộ cập nhật của cùng dashboard logic theo cơ chế provider. Nếu pipeline tạo UID mới mỗi lần, có nguy cơ sinh đối tượng khác và links cũ không còn dẫn tới nội dung mới.

### 12.3. UI edits có thể bị ghi đè

Nếu provisioning quản lý dashboard, một số cấu hình có thể chặn sửa trực tiếp hoặc ghi đè lại sau sync. Đội nên có một source of truth và quy trình PR/review.

Không thay UID trong UI để tránh xung đột với provisioning; đó chỉ là che giấu lỗi ownership.

### 12.4. Cẩn thận khi xóa file

Tùy provider settings, xóa dashboard JSON khỏi folder được theo dõi có thể dẫn tới xóa dashboard khi đồng bộ. Trước khi xóa:

1. Xem UID nào bị ảnh hưởng;
2. Audit consumers của UID;
3. Xác minh disableDeletion và behavior thực tế;
4. Có backup/source revision;
5. Có kế hoạch migrate/deprecate;
6. Test trong lab trước.

## 13. Promote qua lab, staging và production

### 13.1. Cùng logical dashboard, cùng UID

Nếu mỗi environment có Grafana instance riêng:

~~~text
lab.grafana.example.com/d/checkout-overview/...
staging.grafana.example.com/d/checkout-overview/...
grafana.example.com/d/checkout-overview/...
~~~

UID giống nhau đại diện cùng dashboard logic. Host và credentials/organization context khác.

### 13.2. Datasource UID có thể khác nhau

| Tham chiếu | Lab | Production |
|---|---|---|
| Dashboard UID | checkout-overview | checkout-overview |
| Prometheus datasource | prom-lab | prom-prod |
| Loki datasource | loki-lab | loki-prod |
| Tempo datasource | tempo-lab | tempo-prod |
| Folder UID | lab-apps | checkout-team |

Không giả định giữ dashboard UID là đủ để tự chọn đúng datasource. Có thể dùng datasource variables, provisioning mappings hoặc cấu hình theo environment, tùy policy triển khai.

### 13.3. Folder và role khác nhau

Lab có thể cho developers Edit, production chỉ cho Viewer. Sau promotion, kiểm tra folder placement và quyền truy cập theo role.

### 13.4. Cùng Grafana organization thì không dùng UID trùng cho hai đối tượng

Nếu staging và production dashboards tồn tại song song trong cùng organization, cần UIDs khác nhau, hoặc một dashboard dùng variable environment và đúng datasource mapping. Không dựa vào khác folder để cho phép hai dashboards trùng UID trong một organization.

### 13.5. Cấu hình khác không đồng nghĩa identity khác

Khác environment, datasource UID, folder, refresh hoặc default time range không bắt buộc làm dashboard logical UID khác khi chúng được triển khai ở instances tách biệt. Cần giải thích thiết kế identity trong tài liệu.

## 14. Clone và dashboard reuse

Có hai dạng tái sử dụng khác nhau:

- **Reuse definition:** một dashboard code/template được triển khai nhiều nơi với cùng logical purpose.
- **Clone independent:** một dashboard khác dùng lại bố cục/query ban đầu nhưng có owner và vòng đời riêng.

### 14.1. Clone thử nghiệm

Khi Save as một bản lab:

- Đặt UID mới để không ghi đè source;
- Đặt title cho biết experimental;
- Không chuyển alerts production sang clone;
- Giữ quyền giới hạn;
- Có thời hạn review/xóa;
- Không nhân bản secrets hoặc URLs nhạy cảm.

### 14.2. Clone cho service khác

Ví dụ dashboard checkout dùng làm mẫu cho payment:

| Trường | Checkout | Payment |
|---|---|---|
| UID | checkout-overview | payment-overview |
| Main service | checkout | payment |
| Owner | Checkout team | Payment team |
| Runbook | Checkout incident | Payment incident |
| Lifecycle | Độc lập | Độc lập |

Một layout giống nhau không làm hai dashboards trở thành cùng một đối tượng.

### 14.3. Dùng variable để giảm dashboard sprawl

Nếu mọi service có metric schema giống nhau và chung câu hỏi vận hành, dashboard service-health với variable service có thể phù hợp hơn một dashboard copy cho mỗi service.

Nhưng các services có domain-specific dependencies, permissions và runbooks khác nhau có thể cần dashboards riêng. Tái sử dụng nên tiết kiệm công bảo trì, không đánh đổi ngữ nghĩa.

## 15. Library panels có UID riêng

Một số phiên bản Grafana hỗ trợ library panels/elements tái sử dụng trong nhiều dashboards. Đây là đối tượng có identity riêng.

### 15.1. Hai vòng đời

- Dashboard UID: định danh trang dashboard và links vào trang;
- Library element UID: định danh panel/element được chia sẻ.

Thay đổi shared panel có thể ảnh hưởng nhiều dashboards, nhưng không nhất thiết thay dashboard UID.

### 15.2. Hợp đồng shared panel

Nếu cùng một library panel RPS được dùng cho nhiều services, cần:

- Metric names và labels tương thích;
- Datasource selection đúng;
- Variable names được hỗ trợ;
- Owner và danh sách consumers;
- Test khi sửa shared panel;
- Quyền chỉnh sửa được kiểm soát.

Không gộp dashboards vào cùng UID chỉ vì chúng cùng dùng library panel.

## 16. UID không phải version

| Khái niệm | Vai trò |
|---|---|
| Dashboard UID | Danh tính dashboard logic |
| Grafana dashboard version/revision | Phiên bản nội dung lưu trên server |
| JSON schemaVersion | Phiên bản cấu trúc dashboard JSON |
| Git commit/tag | Lịch sử và điểm rollback của source |
| Application release version | Phiên bản phần mềm được theo dõi |
| Datasource/backend version | Có thể ảnh hưởng queries hoặc plugins |

Không đổi UID mỗi lần dashboard version tăng. UID cần ổn định qua nhiều revisions.

### 16.1. Change request

Mỗi thay đổi quan trọng nên ghi:

- Dashboard UID và owner;
- Điều gì thay đổi;
- Panels/queries/variables nào bị ảnh hưởng;
- Data links/dashboard links bị ảnh hưởng;
- Quyền/folder/datasource mapping;
- Kết quả smoke tests;
- Kế hoạch rollback.

### 16.2. Bảo vệ khỏi concurrent writes

Nếu UI editors và Git provisioning cùng thay dashboard, thay đổi có thể bị ghi đè. Nếu API automation chạy song song, có thể gặp conflicts hoặc stale revision.

Ưu tiên một nguồn chuẩn, review và deploy có kiểm soát. Không coi overwrite=true là cơ chế cộng tác.

## 17. Quản lý vòng đời dashboard

~~~mermaid
flowchart TD
    A["Design scope and owner"] --> B["Register stable UID"]
    B --> C["Create from source of truth"]
    C --> D["Deploy and smoke test"]
    D --> E["Active: alerts, links, runbooks"]
    E --> F{"Need to change?"}
    F -->|Same logical dashboard| G["Update content and keep UID"]
    G --> D
    F -->|Independent dashboard| H["Register new UID"]
    H --> C
    E --> I["Deprecate and migrate consumers"]
    I --> J["Retire after audit and backup"]
~~~

### 17.1. Design

Xác định audience, service scope, owner, decisions, datasources. Không cấp nhiều UIDs cho cùng một bảng chỉ vì mỗi nhóm đặt title khác nhau.

### 17.2. Register

Cấp UID một lần, kiểm tra trùng, lưu catalog hoặc source of truth. Không sinh lại mỗi lần deploy.

### 17.3. Deploy

Import/provision/update có kiểm soát, kiểm tra UID, folder, datasource và queries.

### 17.4. Operate

Theo dõi links/usage, quyền Viewer, query failures và consumers trong runbooks/alerts. Có người chịu trách nhiệm khi link gãy.

### 17.5. Modify

Giữ UID cho cùng dashboard logic; cập nhật revision, đồng thời test variables, panels và links.

### 17.6. Deprecate

Công bố dashboard thay thế và migration plan. Nếu thay UID, sửa mọi consumers và cho thời gian chuyển đổi.

### 17.7. Retire

Sau khi audit references, backup và được owner phê duyệt, mới xóa. Không giả định Grafana tự tạo redirect từ UID cũ sang mới.

## 18. Migration và deprecation khi phải đổi UID

Có thể có lý do chính đáng để chuyển từ UID cũ sang UID mới:

~~~text
OLD: checkout-v1
NEW: checkout-service-health
~~~

### 18.1. Tìm mọi consumers

Không chỉ tìm links trong dashboard. Cần kiểm tra:

- Alert messages/annotations;
- Incident response runbooks;
- Wiki/portal;
- Dashboard links và panel data links;
- Deployment automation;
- Support tickets/templates;
- Postmortems và báo cáo tự động;
- Bookmarks nội bộ có thể biết được;
- Tài liệu đào tạo.

### 18.2. Không dựa vào redirect mặc định

Không bảo đảm mọi Grafana version hoặc proxy có redirect UID cũ → mới. Có thể triển khai redirect riêng hoặc giữ dashboard cũ với thông báo hướng dẫn nếu hệ thống hỗ trợ, nhưng phải tài liệu hóa và thử nghiệm.

### 18.3. Checklist migration

1. Đăng ký UID mới;
2. Ghi lý do không giữ UID cũ;
3. Giữ backup của hai dashboard;
4. Kiểm tra query/variables/permissions ở đích;
5. Cập nhật alerts, runbooks và dashboard links;
6. Test bằng Viewer;
7. Gắn trạng thái deprecated cho dashboard cũ;
8. Theo dõi lỗi links/404 và phản hồi người dùng;
9. Xác nhận không còn consumers quan trọng;
10. Retire theo change management.

### 18.4. Lỗi ngầm dù UID không đổi

Một dashboard có thể giữ UID nhưng phá hợp đồng do:

- Đổi tên variable service thành app;
- Xóa panel có deep link;
- Đổi datasource UID;
- Chuyển folder làm mất quyền;
- Đổi query label làm No data;
- Chuyển organization;
- Đổi mục đích mà không thông báo.

Do đó cần semantic regression tests, không chỉ so chuỗi UID.

## 19. Bảo mật, folder permissions và organization scope

### 19.1. UID không phải mật khẩu

UID thường có trong URLs. Không dùng tính khó đoán của UID làm cơ chế bảo mật. Truy cập phải được thực thi bởi authentication, RBAC, folder/dashboard permissions, datasource permissions và tenant authorization.

### 19.2. Thử bằng đúng vai trò

Admin mở được dashboard không có nghĩa Viewer mở được. Sau folder move hoặc datasource mapping, kiểm tra:

- Viewer/on-call mở dashboard;
- Panels hiển thị dữ liệu cho phép;
- Drill-down sang Loki/Tempo chỉ vào tenant đúng;
- Không có quyền vượt phạm vi;
- Access denied được phân biệt với 404/No data.

### 19.3. Không để secrets trong URL

Variables hiển thị trong query string hoặc logs truy cập. Không truyền API keys, bearer tokens, password, connection strings hoặc PII nhạy cảm qua dashboard links.

### 19.4. Org context

Dashboard UID được giải quyết trong phạm vi organization/context. Cùng UID ở organizations khác nhau không có nghĩa có chung dữ liệu, quyền hoặc nội dung. Links phải chọn đúng host/org và không được giả định orgId giữ nguyên giữa instances.

## 20. Kiểm thử liên kết trước và sau phát hành

Một bộ regression tests tối thiểu:

| Test | Thay đổi | Điều cần xác minh |
|---|---|---|
| U-01 | Rename title | UID giữ nguyên, link mở đúng dashboard |
| U-02 | Move folder | UID giữ nguyên, quyền Viewer đúng |
| U-03 | Add/edit panels | Links và query còn đúng |
| U-04 | Rebuild panel | Deep links theo panel ID không gãy |
| U-05 | Rename variable | Link params được cập nhật |
| U-06 | Import update | Cùng UID, đúng dashboard logic |
| U-07 | Clone independent | UID mới, dashboard gốc không bị ghi đè |
| U-08 | Redeploy same revision | Không sinh duplicate |
| U-09 | Promote lab → prod | Datasource mapping đúng, UID logic giữ |
| U-10 | Organization migration | Host/org/permissions được kiểm tra |
| U-11 | Datasource change | Query và Explore links đúng |
| U-12 | Decommission old dashboard | Consumers đã được migrate |
| U-13 | Viewer access | Không cần Admin |
| U-14 | Query No data | Không nhầm thành lỗi URL |
| U-15 | Rollback | UID và scope được khôi phục đúng |

### 20.1. Ba mức PASS khác nhau

- **Navigation PASS:** URL mở đúng dashboard UID.
- **Context PASS:** filters, time range, organization và panel target đúng.
- **Data PASS:** panels chạy đúng datasource/query và không che lỗi.

Một trang trả HTTP 200 chỉ xác minh được một phần; không chứng minh data quality.

### 20.2. Kiểm tra links từ alert

Alert gửi link dashboard/panel thường cần giữ time range quanh sự cố. Sau update dashboard, thử click alert test hoặc ghi lại link để kiểm tra UID, panel ID và scope. Cảnh báo có thể tiếp tục hoạt động trong khi link đã lỗi.

## 21. Bài lab: chứng minh UID bền vững

### 21.1. Điều kiện

- Grafana lab có quyền tạo/sửa dashboard;
- Prometheus hoặc datasource test đã được phép;
- Loki/Tempo nếu muốn test cross-signal links;
- Tài khoản Viewer để kiểm tra permission;
- Source of truth lab nếu có Git/provisioning.

Không thử xóa hoặc rename dashboard production. Nếu thiếu quyền API/provisioning, ghi BLOCKED và thực hiện các bước UI có quyền.

### 21.2. Bước A — Tạo dashboard lab

Tạo “Checkout Overview Lab” với một panel đơn giản và variables service/environment nếu có. Ghi:

- UID thực tế;
- Numeric ID nếu được UI/API hiển thị;
- Title;
- Folder;
- Org context;
- Datasource UID;
- URL Copy link.

Không dùng trùng UID với dashboard production trong cùng organization.

### 21.3. Bước B — Đổi title

1. Lưu URL ban đầu.
2. Đổi title thành “Checkout — SLO and Dependencies Lab”.
3. Save.
4. Xem UID sau save.
5. Mở URL cũ và URL mới bằng Viewer.
6. Ghi sự khác biệt slug và behavior thật.

**PASS:** UID không đổi và hai cách mở dẫn tới cùng dashboard logic.

### 21.4. Bước C — Chuyển folder

1. Chuyển dashboard sang folder lab khác.
2. Ghi folder UID trước/sau.
3. Kiểm tra dashboard UID giữ nguyên.
4. Mở lại bằng bookmark cũ.
5. Thử role Viewer.
6. Ghi thay đổi quyền nếu có.

**PASS:** dashboard vẫn đúng đối tượng và quyền được kiểm soát.

### 21.5. Bước D — Clone độc lập

1. Save as hoặc duplicate.
2. Tạo “Checkout Dependency Lab”.
3. Kiểm tra clone nhận UID khác.
4. Sửa panel clone.
5. Xác minh dashboard gốc không đổi.
6. Tạo dashboard link từ nguồn sang clone.

**PASS:** không ghi đè dashboard nguồn, hai links trỏ hai đối tượng.

### 21.6. Bước E — Chuyển variable và time range

Tạo dashboard link từ checkout overview sang dependency lab. Chọn service checkout và environment lab với khoảng thời gian cố định.

Kiểm tra:

- Target dashboard UID;
- Variable values;
- Time range;
- URL encoding;
- Trạng thái No data nếu datasource không có metric;
- Viewer access.

Không đánh dấu PASS chỉ vì target URL mở được.

### 21.7. Bước F — Export JSON

Export dashboard theo UI hiện có. Kiểm tra các trường id, uid, title, panels, templating và datasource references.

Ghi chú numeric ID không được coi là identity xuyên môi trường. UID phải được giữ khi đây là phiên bản cập nhật của cùng dashboard.

### 21.8. Bước G — Import/update an toàn

Trong lab hoặc organization được phép:

1. Kiểm tra target UID đã tồn tại hay chưa;
2. Nếu update cùng dashboard, xác minh owner;
3. Nếu clone mới, dùng UID khác;
4. Không bật overwrite tùy tiện;
5. Import;
6. Kiểm tra UID, folder, datasources;
7. Click lại links đã lưu.

### 21.9. Bước H — API readback nếu có quyền

Dùng API theo UID của version Grafana thực. So UID, title, folder metadata và revision. Không ghi API token thật vào ảnh hay báo cáo.

### 21.10. Bước I — Regression

Thực hiện U-01 đến U-15 ở mục 20 cho các trường hợp lab áp dụng. Ghi PASS, FAIL, BLOCKED hoặc NOT APPLICABLE và bằng chứng.

### 21.11. Mẫu biên bản

| Trường | Giá trị |
|---|---|
| Grafana version | Phiên bản thật |
| Organization | Lab context |
| UID nguồn | UID đã lưu |
| UID clone | UID khác |
| Folder trước/sau | Tên và UID |
| Datasource UID | Thực tế |
| URL trước rename | Link đã copy |
| URL sau rename | Link đã copy |
| Variable/time test | PASS/FAIL |
| Viewer test | PASS/FAIL |
| Import conflict | Có/Không và hướng xử lý |
| Source revision | Git/revision nếu có |
| Kết luận | UID contract còn đúng không? |

## 22. Case study: runbook mở dashboard cũ sau deployment

### 22.1. Hiện tượng

Đội SRE mở runbook Checkout incident. Link tới dashboard cũ không còn cập nhật, trong khi Grafana có dashboard mới với title tương tự và data chính xác.

Điều tra cho thấy pipeline provisioning đã sinh UID mới do tên dashboard thay đổi. Runbook vẫn tham chiếu UID cũ.

### 22.2. Hai trường hợp phải phân biệt

- **Cùng dashboard logic:** UID đã thay đổi ngoài ý muốn; đây là lỗi identity management.
- **Dashboard độc lập/thay thế:** UID mới có thể đúng, nhưng runbook chưa được migrate.

Không xóa dashboard cũ hoặc overwrite dashboard mới trước khi xác định trường hợp.

### 22.3. Quy trình điều tra

1. Ghi UID trong link runbook.
2. Ghi UID dashboard mới.
3. So title, owner, scope, panels và variables.
4. Xem UID trong source-of-truth/provisioning của thay đổi vừa deploy.
5. Kiểm tra có tự sinh UID từ title hay không.
6. Liệt kê alerts, links, runbooks đang tham chiếu UID cũ.
7. Kiểm tra folder permissions và datasource UIDs.
8. Xác nhận với owner dashboard logic cần giữ UID hay chuyển sang UID mới.

### 22.4. Khắc phục nếu cùng dashboard logic

- Bảo toàn nội dung và backup các phiên bản;
- Khôi phục UID chuẩn trong source of truth;
- Deploy cập nhật đúng đối tượng theo quy trình;
- Không dùng overwrite khi chưa đối chiếu ownership;
- Test link từ runbook bằng Viewer;
- Xử lý duplicate sau khi xác nhận;
- Bổ sung test không được sinh UID mới ngoài ý muốn.

### 22.5. Khắc phục nếu dashboard mới độc lập

- Giữ UID mới;
- Đánh dấu dashboard cũ deprecated;
- Sửa runbooks, alerts và dashboard links;
- Thử context/time range/permissions;
- Theo dõi consumers;
- Retire khi có phê duyệt và rollback.

### 22.6. Bài học

Một pipeline deploy thành công về mặt kỹ thuật vẫn có thể gây sự cố vận hành khi phá hợp đồng UID. Quản lý dashboard cần UID catalog và regression tests như quản lý API contracts.

## 23. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng numeric ID trong automation xuyên instance | Trỏ sai sau import | Dùng UID |
| Đổi UID mỗi lần đổi title | Gãy runbook links | Pin UID |
| Sinh UID từ slug mỗi deploy | Rename tạo dashboard mới | Cấp UID một lần |
| Clone nhưng giữ UID gốc trong cùng org | Conflict hoặc overwrite | Cấp UID mới |
| Overwrite vô điều kiện khi import conflict | Mất nội dung của đối tượng khác | Review ownership |
| Cho rằng UID unique toàn hệ thống | Nhầm org/instance | Ghi scope và host |
| Di chuyển folder chỉ test Admin | Viewer bị access denied | Test role thật |
| Đổi variable mà quên data links | Drill-down mất filter | Audit URL parameters |
| Thay panel ID mà quên deep links | Mở sai panel | Kiểm tra panel links |
| Giữ UID nhưng đổi mục đích dashboard | Link sống nhưng sai ngữ nghĩa | Tạo UID mới nếu khác logical object |
| UI và provisioning cùng ghi | Thay đổi bị ghi đè | Một source of truth |
| Copy datasource UID lab vào prod | No data hoặc sai tenant | Map theo environment |
| Hardcode Grafana URL | Sai proxy/base path sau migration | Dùng link builder và config |
| Coi UID là secret | Thiếu RBAC | Phân quyền thật |
| Xóa dashboard cũ ngay | 404 runbooks/alerts | Deprecation và audit |
| Chỉ test HTTP 200 | Panels sai hoặc No data | Data/context smoke tests |
| Không có owner | Link lỗi không ai nhận | Đăng ký ownership |
| Không có rollback | Khó khôi phục sau import sai | Git revision và backup |

## 24. Bài tập tự đánh giá

### Bài tập A — Nhận diện định danh

Một dashboard có UID checkout-overview, numeric ID 31, title “Checkout SLO”, folder UID team-payments và datasource UID prom-prod. Giá trị nào dùng để tạo link dashboard lâu dài? Giá trị nào quản lý độc lập?

### Bài tập B — Rename title

Đội đổi title nhưng giữ mục đích. Có cần đổi UID? Nêu ba loại link phải kiểm thử.

### Bài tập C — Clone

Checkout và Payment muốn dashboard độc lập dựa cùng template. Có được dùng chung UID trong một Grafana organization không? Đề xuất strategy.

### Bài tập D — Hai environments

Lab và production là hai Grafana instances độc lập. Có nên dùng cùng dashboard UID? Datasource UIDs xử lý thế nào?

### Bài tập E — Cùng organization

Hai dashboards lab/prod cần tồn tại song song trong cùng organization. Nêu hai cách giải quyết để không trùng UID.

### Bài tập F — Panel deep link

Dashboard UID không đổi nhưng panel ID 7 bị thay bằng ID 14. Vì sao link panel cũ có thể gãy? Cần sửa nơi nào?

### Bài tập G — Variable migration

Link cũ truyền var-service=checkout, dashboard mới đổi biến thành app. Người dùng thấy mọi services. Hãy thiết kế regression test và lộ trình sửa.

### Bài tập H — Import conflict

API import cho biết UID đã tồn tại. Vì sao không nên dùng overwrite=true ngay? Cần chứng minh gì trước?

### Bài tập I — Provisioning

Dashboard chỉnh ở UI nhưng ngày hôm sau bị trả về phiên bản trước. Giải thích source-of-truth và cách sửa đúng.

### Bài tập J — Permissions

Sau khi chuyển folder, UID giữ nguyên nhưng Viewer không mở được. Đây có phải lỗi UID không? Kiểm tra những quyền nào?

### Bài tập K — Cross-signal

UID ổn định nhưng link sang Loki/Tempo No data. Nêu năm khả năng: datasource UID, label mapping, time range, retention, tenant, instrumentation hoặc role.

### Bài tập L — Deprecation

UID cũ nằm trong ba runbooks và hai alert messages. Viết checklist trước khi xóa.

### Bài tập M — Incident

Dashboard mới cùng title nhưng khác UID. Hãy phân biệt trường hợp cùng logical dashboard và trường hợp dashboard thay thế độc lập, rồi viết phương án xử lý tương ứng.

## 25. Checklist nghiệm thu trước khi phát hành

- [ ] Dashboard có logical purpose, owner và scope rõ.
- [ ] UID được cấp một lần và lưu trong source of truth.
- [ ] UID giữ ổn định khi chỉ sửa title, folder hoặc nội dung.
- [ ] Clone độc lập có UID riêng.
- [ ] Numeric ID không được dùng làm khóa xuyên instance.
- [ ] URL chuẩn được kiểm tra qua Share/Copy link.
- [ ] Slug không được coi là identity.
- [ ] Dashboard links/data links trỏ đúng target UID.
- [ ] Panel IDs được kiểm tra khi thay layout.
- [ ] Variables và URL parameters giữ đúng scope.
- [ ] Time range và timezone phù hợp incident.
- [ ] Host/Grafana organization context đúng.
- [ ] Datasource UIDs được map theo môi trường.
- [ ] Folder UID và permissions được kiểm tra.
- [ ] Viewer/on-call mở được dashboard và dữ liệu cho phép.
- [ ] Prometheus/Loki/Tempo links hoạt động với schema thực.
- [ ] Import/export giữ UID và không pin numeric ID.
- [ ] API/provisioning có kiểm soát version/conflict/overwrite.
- [ ] JSON được quản lý bằng source of truth.
- [ ] Provider folder/path/settings được kiểm thử.
- [ ] UI edits không bị ghi đè ngoài dự kiến.
- [ ] Redeploy cùng revision không sinh duplicate.
- [ ] Không chứa secrets hay PII trong URL.
- [ ] Có regression test rename, move, import và clone.
- [ ] Có danh sách consumers: runbooks, alerts, dashboards, portals.
- [ ] Có deprecation/replacement plan nếu đổi UID.
- [ ] Có backup và rollback.
- [ ] No data, 404 và permission denied được phân biệt.
- [ ] Kiểm thử với đúng Viewer/tenant role.

## 26. Ghi nhớ

**Dashboard UID là hợp đồng định danh lâu dài của một dashboard logic.** Title và URL slug có thể đổi; numeric database ID có thể khác giữa instances; folder UID, datasource UID, panel ID và library element UID có vòng đời riêng. Khi dashboard vẫn trả lời cùng nhóm câu hỏi vận hành, hãy giữ UID qua sửa layout, queries, title, folder và deployments. Khi tạo dashboard độc lập, hãy cấp UID khác.

Tái sử dụng bền vững đòi hỏi nhiều hơn một URL đúng: source of truth, export/import/provisioning có kiểm soát, datasource mapping, variables, deep links, phân quyền, smoke tests và lộ trình deprecate trước khi xóa. **Một UID ổn định chỉ thực sự hữu ích khi nó tiếp tục dẫn tới đúng nội dung, đúng dữ liệu và đúng người được phép xem.**
