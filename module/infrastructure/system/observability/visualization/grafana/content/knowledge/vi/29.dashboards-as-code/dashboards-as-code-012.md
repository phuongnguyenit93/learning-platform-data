# Xác minh dashboard sau nâng cấp Grafana hoặc plugin

## 1. Mục tiêu bài học

Trong chương **Dashboard bằng mã** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, nhóm vận hành quản lý các dashboard dùng để truy vấn và trực quan hóa metrics, logs và traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích. Dashboard có thể được tạo qua giao diện, import JSON, provision bằng tệp hoặc quản lý bằng Git Sync/IaC. Khi **Grafana core, panel plugin, data source plugin hoặc ứng dụng plugin** được nâng cấp, chính các dashboard và hành trình điều tra sự cố là những thứ cần được kiểm chứng trước khi đưa phiên bản mới vào sử dụng rộng rãi.

Một nâng cấp có thể hoàn tất về mặt triển khai mà vẫn làm sai trải nghiệm vận hành: panel mở nhưng mất series; p95 bị đổi đơn vị; biến `service` chọn All làm query rỗng; transformation join tạo số sai; data link từ metrics sang Tempo mất time range; Viewer không còn mở được logs; hoặc dashboard provisioned bị ghi đè sau khi tác giả sửa trong UI.

**Xác minh sau nâng cấp** không chỉ là kiểm tra “HTTP 200” hoặc “dashboard đã render”. Ta phải chứng minh dashboard vẫn **trả lời đúng câu hỏi vận hành**, với cùng định nghĩa metric, phạm vi dữ liệu, quyền truy cập và lộ trình metrics → logs → traces.

Sau bài học, người học có thể:

1. Lập inventory dashboard, data source, plugin và phiên bản trước khi thay đổi.
2. Sao lưu cấu hình và thiết kế phương án rollback dựa trên loại triển khai.
3. Đọc release notes, breaking changes, plugin compatibility và thay đổi API/dashboard schema.
4. Tạo **baseline** cho dữ liệu, hình ảnh, variables, links, quyền và hiệu năng.
5. Thiết kế test matrix theo mức rủi ro, chọn dashboard canary đại diện.
6. Kiểm tra PromQL, LogQL, TraceQL và tính nhất quán của các nguồn dữ liệu.
7. Kiểm tra panel types, units, thresholds, transformations, Stat reducers và dashboard layouts.
8. Kiểm tra variables, annotations, exemplars, data links và drilldown sang Explore.
9. Kiểm tra dashboards-as-code, UID, provisioning, Git Sync, plugin signing và REST APIs.
10. Đánh giá quyền Viewer, tenant isolation, external sharing và các trường hợp No data.
11. Xây smoke test tự động có kiểm soát, lưu bằng chứng và phân biệt lỗi dữ liệu với lỗi UI.
12. Quyết định **GO / GO có điều kiện / NO-GO / ROLLBACK** dựa trên tiêu chí đã chốt trước.

> **Phạm vi:** Grafana liên tục thay đổi qua các phiên bản lớn/nhỏ và các plugin có vòng đời riêng. Các ví dụ dùng metric, service, datasource UID, thời gian và endpoint giả lập. Tên menu, JSON schema, API version, tính năng dashboard động và quyền phải đối chiếu với **phiên bản nguồn và phiên bản đích**. Không nâng cấp hay rollback môi trường thật chỉ dựa trên bài học.

## 2. Nâng cấp tác động đến dashboard qua những lớp nào?

Một dashboard là chuỗi phụ thuộc. Bề mặt UI chỉ là phần cuối cùng.

~~~mermaid
flowchart LR
    A[Người xem và quyền] --> B[Dashboard definition và layout]
    B --> C[Variables / panels / transformations]
    C --> D[Panel và data source plugins]
    D --> E[Grafana query backend / API]
    E --> F[Prometheus / Loki / Tempo]
    C --> G[Data links / annotations / exemplars]
    G --> H[Explore / dashboard khác / traces]
    I[Provisioning / Git Sync / IaC] --> B
~~~

### 2.1. Những nhóm thay đổi thường gặp

| Nhóm | Ví dụ thay đổi | Dấu hiệu trên dashboard |
|---|---|---|
| **Grafana core** | Dashboard layout engine, React UI, query editor, field options | Panel biến dạng, menu đổi vị trí, lỗi render |
| **Panel plugin** | Visualization options, renderer, field config | Missing plugin, biểu đồ khác màu/scale, tooltip lỗi |
| **Data source plugin** | Query model, authentication, response frames | Query lỗi, `No data`, biến không lấy được options |
| **Backend dữ liệu** | Exporter, Loki/Tempo version, metric/label schema | Query hợp lệ nhưng trả series khác |
| **Dashboard JSON/schema** | Classic và Resource v1/v2, migration/serialization | JSON diff, UID/field/layout đổi |
| **Provisioning/Git Sync** | Folder/UID mapping, reconcile behavior | UI edit bị ghi đè, dashboard mất/đổi |
| **Security/permissions** | Role, datasource query rights, signed plugin policy | Viewer bị denied hoặc có quyền quá rộng |
| **Hạ tầng** | Reverse proxy, TLS, plugin backend networking | Plugin query timeout, link sai base URL |

### 2.2. Grafana core và plugin có lịch phát hành độc lập

Một data source plugin có thể hỗ trợ Grafana phiên bản X nhưng không tương thích phiên bản Y. Một panel plugin khác lại có phiên bản và dependencies riêng. Vì vậy không thể chỉ nhìn version của Grafana server rồi kết luận mọi dashboard sẽ hoạt động.

Tài liệu Grafana khuyến nghị xem **plugin compatibility** và changelog trước nâng cấp; với môi trường tự quản lý, nên cập nhật plugin lên bản tương thích theo hướng dẫn trước khi nâng Grafana core. Tuy nhiên phải kiểm thử **tổ hợp phiên bản** dự kiến, không tự nâng mọi plugin mà chưa có thay đổi được phê duyệt.

### 2.3. “Không lỗi” khác “đúng”

Ba tình huống:

- Panel trả HTTP 200 nhưng `sum by (service)` đã vô tình gộp cả staging và production.
- Stat hiển thị `950 ms` thay vì `0.95 s`; giá trị có thể tương đương, nhưng threshold/mô tả trở nên sai.
- Mọi series hiển thị nhưng exemplars trỏ tới Tempo tenant khác.

Những lỗi này thường **không lộ ra trong smoke test chỉ kiểm tra trạng thái trang**. Cần kiểm semantics và hành trình thật.

## 3. Inventory và phân loại dashboard trước nâng cấp

Đừng bắt đầu bằng việc mở dashboard ngẫu nhiên. Trước tiên xác định **dashboard nào quan trọng, dùng cái gì và ai chịu trách nhiệm**.

### 3.1. Bảng inventory

| Hạng mục | Trường cần ghi |
|---|---|
| Grafana deployment | OSS/Enterprise/Cloud, version, org/namespace, URL nội bộ |
| Dashboard | UID, title, folder, owner, JSON model, Git commit/revision |
| Panel | Panel ID/type/plugin ID, query refs, data links, thresholds |
| Data source | Type, UID, backend/tenant, auth/permission mode |
| Dependencies | Prometheus exporters, recording rules, Loki labels, Tempo attributes |
| Variables | Tên, type, data source, All/multi-value, chained dependencies |
| Provisioning | File, API, Terraform, Git Sync, owner/controller, reconcile policy |
| Đối tượng sử dụng | Viewer/on-call, team, mức quyền |
| Tầm quan trọng | Dashboard incident, SLO, capacity, reporting hoặc lab |
| Hệ thống liên quan | Library panels, annotations, alert rules, external URLs |

### 3.2. Phân loại mức độ quan trọng

| Mức | Ví dụ | Độ sâu test |
|---|---|---|
| **Critical** | Service RED/SLO của on-call, incident overview, customer impact | Smoke + query correctness + E2E + permissions + rollback |
| **High** | Multi-signal application dashboard, tracing và logging drilldown | Smoke + transforms + logs/traces + variable/role tests |
| **Medium** | Capacity dashboards, team operations | Smoke + sample queries + visual/regression |
| **Low** | Thử nghiệm, dashboard không dùng | Basic compatibility hoặc lên kế hoạch bỏ |

Điều kiện GO phải được định trước. Ví dụ **mọi dashboard Critical phải vượt các bài test bắt buộc**, không cho phép một dashboard Critical lỗi nhưng lấy trung bình điểm của hàng chục dashboard Low để báo thành công.

### 3.3. Lưu version của từng thành phần

Mẫu inventory minh họa:

~~~text
Target Grafana: 13.x (ví dụ; kiểm tra release mục tiêu thật)
Current Grafana: 12.x (ví dụ)
Dashboard UID: checkout-service
Definition source: Git repo / dashboards/checkout.json
JSON model: Classic
Panel plugins: timeseries(core), stat(core), vendor-panel(example)
Data sources: prom-observe-prod, loki-observe-prod, tempo-observe-prod
Variables: environment, service, route
Critical links: RED -> Loki Explore; exemplar -> Tempo
Owner: SRE Observability
~~~

Không ghi credentials, bearer tokens, cookies hay raw PII vào inventory. Khi cần mô tả endpoint, dùng tên nguồn hoặc URL đã được phân loại và lưu ở hệ thống nội bộ thích hợp.

## 4. Baseline: đo và lưu bằng chứng của phiên bản cũ

Nếu không có kết quả **trước nâng cấp**, mọi sự khác biệt sau đó sẽ khó phân biệt là regression hay một vấn đề dữ liệu đã có sẵn.

### 4.1. Những bằng chứng nên lưu

1. **Version:** Grafana core, plugin IDs/versions, data source plugins, exporter versions nếu liên quan.
2. **Dashboard definition:** JSON đã export từ mô hình được hỗ trợ, UID/folder và commit nguồn.
3. **Ảnh trước nâng cấp:** một vài viewport ở cùng time range/variables.
4. **Giá trị tham chiếu:** request rate, HTTP error ratio, p95, CPU, memory, disk/network; ghi unit và labels.
5. **Query request/response:** từ Explore/Panel inspector, với dữ liệu đã được giảm nhạy cảm.
6. **Variables:** option lists, default/All/multi-select, liên kết phụ thuộc.
7. **Drilldown:** URL/state và đích Loki/Tempo, trace ID thử nghiệm hợp lệ.
8. **Permissions:** truy cập bằng Viewer hợp lệ và tài khoản không đủ quyền.
9. **Performance:** thời gian load dashboard/query, số lượng query, error notices, cardinality/lượng dữ liệu trả về.
10. **Dashboard-as-code:** Git commit/manifest và trạng thái đồng bộ/provisioning.

### 4.2. Chọn time range có thể lặp lại

Với incident lịch sử, dùng **absolute time range** trong khoảng retention còn dữ liệu. Với dữ liệu live, test trước/sau dễ lệch vì bản thân hệ thống thay đổi. Trong lab có thể dùng synthetic metrics, logs và traces cố định.

Ví dụ bộ dữ liệu **giả lập**:

~~~text
Environment: lab
Service: checkout
Range: 2026-12-08 09:00-10:00 (Asia/Ho_Chi_Minh)
Expected: p95 tăng tại 09:20-09:35, HTTP 5xx cũng tăng
Logs: có payment_upstream_timeout trong cùng khoảng
Traces: có trace tham chiếu với payment client span chậm
~~~

Không coi các giá trị này là kết quả của một hệ thống thật. Nếu hệ thống lab không có cùng dữ liệu, tạo answer key từ dữ liệu kiểm chứng được của chính lab.

### 4.3. Đo nền theo semantics, không chỉ so pixel

Một biểu đồ thay font hoặc khoảng cách giữa panels sau khi đổi engine layout có thể **chấp nhận được** nếu thông tin và tương tác vẫn rõ. Ngược lại, một biểu đồ nhìn giống hệt trước nâng cấp nhưng sai datasource UID là regression nghiêm trọng.

So sánh theo thứ tự:

**Nguồn đúng → dữ liệu đúng → phép tính đúng → tương tác đúng → quyền đúng → bố cục đủ dùng.**

### 4.4. Mẫu bảng baseline

| Panel | Nguồn/UID | Selector và window | Baseline | Kiểm sau nâng cấp |
|---|---|---|---|---|
| HTTP 5xx (%) | Prometheus `prom-lab` | checkout/lab, 5m | Giá trị/range tham chiếu | Cùng population và xu hướng |
| p95 duration | Prometheus `prom-lab` | Histogram route, 5m | s hoặc ms | Quantile/unit đúng |
| Error logs | Loki `loki-lab` | checkout/lab, incident | Một log event tham chiếu | Có đúng stream và time |
| Trace search | Tempo `tempo-lab` | service, incident | Trace ID lab | Mở đúng trace và spans |
| Stat CPU | Prometheus `prom-lab` | node/instance | Reduction và threshold | Đơn vị/reducer không đổi nghĩa |

## 5. Sao lưu và kế hoạch rollback trước khi thay đổi

Tài liệu nâng cấp Grafana xem backward compatibility là mục tiêu, nhưng **không bảo đảm mọi plugin và customization tương thích**. Major versions có thể chứa breaking changes; quản trị viên phải đọc upgrade guide của đường nâng cấp thực tế.

### 5.1. Cần sao lưu những gì?

| Thành phần | Bằng chứng và cách chuẩn bị |
|---|---|
| Grafana database | Backup nhất quán theo SQLite/MySQL/PostgreSQL và quy trình của tổ chức |
| Grafana configuration | `grafana.ini`/environment variables đã được bảo vệ, secrets management references |
| Dashboard definitions | Classic/V2 JSON hoặc repo commit/manifest phù hợp |
| Data source/provisioning | YAML/IaC, UID, plugin config, secret references (không xuất secrets vào học liệu) |
| Plugins | Plugin IDs, versions, dependencies và nguồn cài đáng tin cậy |
| Image/container | Image tag/digest trước nâng cấp, deployment manifests |
| Access/security | RBAC, folder permissions, data source permissions, auth config |
| Alerting/reporting | Rules, contact points/policies và các cấu hình độc lập dashboard |

Với Grafana dùng SQLite, tài liệu backup lưu ý cần bảo đảm trạng thái nhất quán; việc copy database khi process đang ghi có thể không an toàn. Với PostgreSQL/MySQL phải dùng phương pháp backup/restore phù hợp và đã được kiểm thử.

### 5.2. Vì sao chỉ “downgrade image” chưa đủ?

Nâng cấp có thể thay đổi **database schema**, dashboard resource representation hoặc trạng thái plugin. Rollback binary sang version cũ mà giữ database đã được migrate **có thể không được hỗ trợ**. Vì vậy cần phương án phục hồi được duyệt, bao gồm database backup và đường đi tái triển khai, chứ không chỉ ghi “docker pull bản cũ”.

Không thực hiện restore trực tiếp trên production như một bước kiểm tra bình thường. Hãy diễn tập restore trên môi trường riêng được phê duyệt.

### 5.3. Thứ tự nâng cấp và quản trị plugin

Trước khi nâng cấp, đối chiếu từng plugin với **Grafana version dependencies** tại plugin catalog và changelog. Nhiều trường hợp nên chọn plugin version tương thích trước khi cập nhật Grafana core, theo hướng dẫn của Grafana. Nhưng việc thay đổi cả core và nhiều plugins cùng lúc làm khó tìm nguyên nhân regression.

Đặt **change set** rõ:

~~~text
Upgrade change:
  Grafana core: source -> target
  Plugin A: old -> compatible version
  Plugin B: unchanged
  Data source backend: unchanged
  Dashboard definitions: unchanged trong smoke test đầu
Rollback trigger: một critical task FAIL / security regression / data corruption
Owner và approver: được xác định trước
~~~

Khi có thể, dùng canary/staging để phân tách lỗi core, plugin và dashboard JSON trước khi triển khai diện rộng.

## 6. Đọc release notes, compatibility và dashboard schema

### 6.1. Ma trận compatibility

| Thành phần | Câu hỏi bắt buộc | Hành động |
|---|---|---|
| Core Grafana | Version đích có breaking changes/deprecations nào? | Đọc upgrade guide và release notes theo đường nâng cấp |
| Panel plugin | Có hỗ trợ core đích, đã signed và không bị deprecated? | Kiểm plugin catalog, changelog, signature |
| Data source plugin | Query model/frames/auth settings có thay đổi? | Thử kết nối và query cùng dữ liệu |
| App plugin | Có app pages/config hoặc backend dependencies mới? | Smoke test chức năng có dùng |
| Dashboard schema | Classic, Resource v1/v2 có chuyển đổi phù hợp? | Thử mở/đọc/export sau nâng cấp |
| API client | Legacy `/api` hay API `/apis` được dùng? | Pin API contract/version và test script |
| Provisioning | File watcher/polling, UID và reconciliation có đổi? | Test reload và drift |
| Security | Quyền, plugin signature, session, proxy thay đổi? | Test roles và negative access |

### 6.2. Plugin signing

Grafana kiểm tra chữ ký plugin; plugin có chữ ký **invalid, modified hoặc unsigned** có thể không được nạp theo cấu hình và chính sách phiên bản. Môi trường Cloud không hỗ trợ plugins unsigned. Nếu panel báo `Plugin not found` sau nâng cấp, kiểm tra plugin installation, version dependency và **server logs** trước khi thay panel bằng một loại khác.

Không tắt cơ chế kiểm tra chữ ký chỉ để làm dashboard hiện lại nếu chưa có phê duyệt bảo mật.

### 6.3. Classic và dashboard resource APIs

Trong các phiên bản Grafana hiện hành, dashboard có thể được biểu diễn dưới hai schema chính:

- **Resource API `v1`:** Classic dashboard model ở `spec`, có `panels`, `templating` và `time`.
- **Resource API `v2`:** schema mới với `elements`, `layout`, `variables` và `timeSettings` trong `spec`.

Grafana có cơ chế chuyển đổi representation khi đọc qua API phiên bản khác, nhưng **conversion có thể thất bại** hoặc dẫn đến JSON diff lớn. Khi kiểm thử, phải so sánh **cùng API version/schema**, hoặc chuẩn hóa representation trước khi diff. Không dùng JSON diff thuần để kết luận dashboard đã đổi ý nghĩa nếu khác biệt chỉ do schema conversion.

### 6.4. API `/api` và `/apis`

Tài liệu Grafana v13 hướng tới **resource APIs dưới `/apis`** và đánh dấu các legacy `/api` endpoint đang dần deprecated. Các endpoint cũ không nhất thiết bị vô hiệu ngay; không tự coi migration là hoàn tất nếu script cũ vẫn trả 200. Cần xem contract và version từng API:

~~~text
New Dashboard API (v1 Classic representation):
GET /apis/dashboard.grafana.app/v1/namespaces/{namespace}/dashboards/{uid}

New Dashboard API (v2 representation):
GET /apis/dashboard.grafana.app/v2/namespaces/{namespace}/dashboards/{uid}

Legacy dashboard API (đang được thay thế):
GET /api/dashboards/uid/{uid}
~~~

Trong Resource API, dashboard UID để truy xuất qua path là `metadata.name` trong response, **không phải** `metadata.uid` do resource server sinh. Không viết automation dùng sai field.

### 6.5. Một số thay đổi đáng kiểm khi lên Grafana v13

Grafana v13 giới thiệu nhiều thay đổi ở dashboard dynamic layouts và quản lý dashboards-as-code. Theo tài liệu phát hành, Dynamic dashboards được bật mặc định ở v13.0 và dashboard có thể được chuyển representation khi mở. Điều này là lý do phải kiểm tra:

- Tính tương thích và ổn định của rows, tabs, repeated panels và các layouts chuyên biệt.
- Hành vi Save/Export và diff sau khi mở dashboard cũ.
- Library panels và plugins custom khi engine thay đổi.
- Git Sync/provisioning, quyền sửa và reconcile từ repo.

Không tự kết luận mọi deployment đã bật tính năng giống nhau; kiểm tra feature flags, edition và bản phát hành **thực tế**.

## 7. Thiết kế test matrix dựa trên rủi ro

Một phiên nâng cấp không chỉ có một loại test. **Smoke** trả lời “có hoạt động cơ bản không?”, **regression** trả lời “hành vi/ý nghĩa có thay đổi không?”, **end-to-end** trả lời “người dùng hoàn thành nhiệm vụ được không?” và **negative/security** trả lời “người không được phép có bị chặn không?”.

### 7.1. Các cổng kiểm tra

| Cổng | Bài test | Điều kiện PASS |
|---|---|---|
| **G0 — Preflight** | Backup, compatibility, owner và rollback | Có bằng chứng và người phê duyệt |
| **G1 — Platform health** | Grafana health, logs, plugin loading | Phiên bản đích chạy, không lỗi migration/plugin trọng yếu |
| **G2 — Dashboard smoke** | Dashboard Critical mở, panel/query có phản hồi | Không có panel missing, query errors hoặc trang trắng |
| **G3 — Data correctness** | PromQL/LogQL/TraceQL, variables, transformations | Đúng datasource/tenant/population/đơn vị |
| **G4 — User journey** | RED → Explore Logs → Tempo trace → runbook | Giữ scope/time range, mở đúng nguồn |
| **G5 — Permissions** | Viewer/Editor, unauthorized và tenant boundary | Không mất quyền hợp lệ, không lộ dữ liệu |
| **G6 — Code governance** | Provisioning, Git Sync, API/IaC, diff | Không drift/overwrite bất ngờ |
| **G7 — Performance** | Query latency, load, error/timeout | Trong ngưỡng đã được nhóm thống nhất |
| **G8 — Release decision** | So với baseline và trigger rollback | Không còn lỗi chặn đối với dashboard Critical |

### 7.2. Bảng test cases mẫu

| ID | Loại | Đối tượng | Dấu hiệu thất bại |
|---|---|---|---|
| T01 | Smoke | Dashboard UID Critical | 404, missing dashboard, blank UI |
| T02 | Plugin | Panel plugin bên thứ ba | Không load, invalid signature, renderer lỗi |
| T03 | Prometheus | Request rate và 5xx ratio | Sai service/environment, No data, chia 0 |
| T04 | Prometheus | p95 histogram | Quantile/unit/label grouping sai |
| T05 | Loki | LogQL cùng incident | Selector/tenant/time không đúng |
| T06 | Tempo | TraceQL/trace ID | Tracing link sai nguồn, thiếu span |
| T07 | Variable | Single/multi/All/chained | Option rỗng, interpolation sai |
| T08 | Transform | Join/calculation/reducer | Giá trị sau transformation thay bất thường |
| T09 | Layout | Rows, repeats, tabs, responsive | Panel biến mất, lấn, legend không đọc được |
| T10 | Link | Data links, annotations, exemplars | Mất time range/UID/tenant |
| T11 | RBAC | Viewer và unauthorized role | Access denied sai hoặc truy cập vượt quyền |
| T12 | IaC | Provisioned dashboard/Git Sync | UI state bị ghi đè hoặc drift |
| T13 | Performance | Dashboard tải và query | Latency vượt baseline/timeout |
| T14 | Alert integration | SLO/alert/dashboard links | Rules, links hoặc tình trạng alert thay đổi |
| T15 | Export/Share | Internal links, JSON, reports | Dữ liệu nhạy cảm/đối tượng nhận sai |

### 7.3. Đặt ngưỡng trước khi chạy test

Không có một ngưỡng latency hay pixel difference đúng cho mọi hệ thống. Hãy đặt tiêu chí trên cơ sở **SLO vận hành và baseline**:

- Dashboard Critical: **100%** test bắt buộc về query correctness, role và drilldown phải PASS.
- Tỷ lệ lỗi HTTP, p95 và load: sai khác được phép phải có lời giải thích từ **dữ liệu thay đổi, sampling, query step hoặc formatter**, không chỉ “trong khoảng 10% là được”.
- Query latency: so cùng datasource, query/time range/step và điều kiện tải.
- Layout: không che hoặc cắt các controls/panels phục vụ tác vụ chính.
- Data source/plugin lỗi: không được bị ngụy trang bằng value mapping `No data → Healthy`.

Nếu thiếu nền tảng so sánh, ghi **BLOCKED/NEEDS INVESTIGATION**, không chấm PASS theo cảm nhận.

## 8. Smoke test hạ tầng và dashboard sau khi lên canary

### 8.1. Bước kiểm tra đầu tiên

1. Xác nhận Grafana core version đích, edition và trạng thái process.
2. Kiểm Grafana server/application logs liên quan migration, auth và plugins.
3. Kiểm plugin inventory: phiên bản, chữ ký, các panel/data sources cần thiết đã nạp.
4. Kiểm datasource connection và backend dependencies của Prometheus/Loki/Tempo.
5. Mở một dashboard Critical bằng **UID cũ**; xác nhận URL ổn định.
6. Chọn đúng environment, service, time range và refresh.
7. Mở Panel Inspector: query request, errors/notices và data.
8. Chụp bằng chứng đã giảm nhạy cảm, không dùng dữ liệu production tùy tiện trong ticket.

### 8.2. Endpoint health không xác nhận dashboard đúng

Có thể kiểm tra Grafana health endpoint trong môi trường test có quyền:

~~~http
GET /api/health HTTP/1.1
Host: grafana-lab.example.invalid
~~~

Endpoint health cho biết trạng thái Grafana service/database theo những thông tin nó cung cấp. Nó **không** xác nhận PromQL có kết quả, plugin đã render, variables đúng hay Viewer mở được dashboard. Sau health check vẫn phải chạy các test kế tiếp.

### 8.3. Kiểm dashboard bằng URL/UID

Ví dụ URL dashboard nội bộ:

~~~text
https://grafana-lab.example.invalid/d/checkout-service/checkout-health
~~~

Kiểm:

- UID không đổi nếu dashboard được quản lý với URL ổn định.
- Folder và quyền tương đương baseline.
- Panels/rows có đủ và thứ tự quan trọng hợp lý.
- Không xuất hiện dialog migration hoặc lỗi “Plugin not found” chặn người xem.
- Giá trị hiển thị là **nguồn lab đúng**, không vô tình trỏ production do mapping UID.

### 8.4. Phân biệt ba trường hợp lỗi

| Hiện tượng | Có thể do | Bước tiếp theo |
|---|---|---|
| **Panel error** | Query/plugin/network/auth | Inspect error/query và server logs |
| **No data** | Không có matching series, selector, retention, sampling, missing source | Explore với đúng datasource/range |
| **Zero** | Query trả số 0 | Kiểm metric semantics và scrape/ingest health |

Không sửa No data thành 0 để “vượt smoke test”. Nếu datasource còn không xác minh được tính đầy đủ của telemetry, kết luận hệ thống ổn định là không hợp lệ.

## 9. Kiểm chứng Prometheus: metrics, labels và công thức

Một dashboard có thể tiếp tục vẽ dữ liệu nhưng truy vấn đã dùng **nhãn khác, counter mới hoặc time range khác**. Việc kiểm chứng phải dựa trên câu hỏi metric đang đo.

### 9.1. Kiểm datasource và scrape

Trong **Explore**, chọn Prometheus datasource có UID đã được phê duyệt. Query:

~~~promql
up
~~~

Quan sát `job`, `instance` và thời gian scrape. `up=1` chỉ cho biết Prometheus scrape target thành công, không bảo đảm ứng dụng phục vụ request đúng hoặc tất cả metric families đều còn tồn tại.

Ví dụ inventory request counters:

~~~promql
count by (environment, service) (
  http_requests_total
)
~~~

Query chỉ dùng được nếu metric/labels thực tế tồn tại. Xem việc một label bị đổi tên sau cập nhật exporter có khiến variable hoặc panel selector mất dữ liệu không.

### 9.2. Kiểm request rate theo service

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  }[$__rate_interval])
)
~~~

**Các phép thử:**

- Chọn một service và hai services; quan sát series/aggregation.
- Chọn All; kiểm regular expression match đúng tập mong muốn.
- Kiểm `$__rate_interval` không tạo rate window quá ngắn so với scrape interval.
- So baseline cùng query/time range/step; nếu có data drift phải ghi nguyên nhân.
- Kiểm unit `requests/sec`, không nhầm với raw counter total hoặc số khách hàng.

### 9.3. Kiểm HTTP 5xx ratio

~~~promql
100 *
sum(
  rate(http_requests_total{
    environment="lab",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    environment="lab",
    service="checkout"
  }[5m])
)
~~~

Kiểm tử số/mẫu số cùng population và cùng window. Nếu 5xx counter **không có series** hoặc tổng traffic bằng 0, tỷ lệ có thể là No data/undefined. Không thay bằng 0 chỉ để dashboard xanh.

### 9.4. Kiểm p95 latency histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket{
      environment="lab",
      service="checkout"
    }[5m])
  )
)
~~~

Kiểm:

- Histogram là **classic buckets** hay native histograms; query phải phù hợp loại metric.
- Aggregation giữ label `le` cho classic histogram.
- Đơn vị là seconds (formatter có thể hiển thị milliseconds) và title phải ghi duration.
- `route` là route template, không phải raw path nhiều IDs.
- p95 là quantile estimate; không gọi đó là average.
- Với traffic ít, kết quả có thể biến động mạnh dù query đúng.

### 9.5. Không so bừa giá trị live trước/sau

Trên hệ thống live, traffic và latencies biến đổi theo thời gian. Cách kiểm hợp lệ:

1. Giữ **cùng nguồn dữ liệu** trong thời điểm hai version Grafana cùng tồn tại (canary vs baseline).
2. Dùng absolute range cố định.
3. So cùng expression, step, timezone và instant/range query mode.
4. Kiểm số lượng series/labels, đơn vị, thresholds và legend.
5. Chỉ phân loại regression nếu khác biệt không giải thích được bằng dữ liệu hoặc settings.

## 10. Kiểm chứng Loki: LogQL, stream labels và trình xem logs

Trong hệ thống quan sát, Loki và Grafana plugin có thể được nâng cấp độc lập. Cần kiểm tra **query editor**, cách parse/filter logs, hiển thị logs và sự liên quan đến incident, không chỉ thấy vài log lines.

### 10.1. LogQL có phạm vi rõ

~~~logql
{service_name="checkout", environment="lab"}
|= "payment_upstream_timeout"
~~~

Kiểm:

- Label names/values, tenant và thời gian có khớp baseline không.
- Log messages có bị truncation, escaping hoặc đổi highlight không.
- Timestamp được hiển thị theo timezone mong đợi.
- Log severity và detected fields có parse tương thích không.
- Người dùng có mở được context quanh log line bằng Explore theo quyền của họ không.

### 10.2. Log volume khác request failures

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout", environment="lab"} |= "ERROR" [5m]
  )
)
~~~

Đây là số **log entries chứa chuỗi ERROR trong mỗi cửa sổ 5 phút**, không phải số requests lỗi. Sau nâng cấp, nếu parser/filter behavior thay đổi, tổng số log entries có thể khác dù ứng dụng không đổi.

### 10.3. Negative tests

- Filter tìm chuỗi không có dữ liệu → `No data` có được diễn giải đúng?
- Query time range trước retention → không báo “0 logs” như kết luận tuyệt đối.
- Stream missing label → người xem có nhận biết query chỉ chọn một subset không?
- Viewer thiếu quyền Loki → access denied rõ ràng, không tự chuyển sang datasource khác.
- Link từ metric sang Logs Explore → tenant/service/time window không bị reset.

## 11. Kiểm chứng Tempo: traces, TraceQL và exemplars

Traces giúp điều tra request chậm theo dependency. Regression có thể xảy ra ở trace search, renderer waterfall, span attributes, exemplar link hoặc data source mappings.

### 11.1. TraceQL minh họa

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
}
~~~

Kiểm query trên dữ liệu lab đã biết:

1. TraceQL trả traces trong absolute time range dự kiến.
2. Trace ID tham chiếu mở được trực tiếp.
3. Waterfall hiển thị spans, parent-child và durations hợp lý.
4. Resource/span attributes cần điều tra còn truy cập được theo policy.
5. Links từ trace sang logs/metrics không mất service, tenant hoặc time range.

### 11.2. Sampling và retention

Không có trace **không chứng minh** request không xảy ra. Tempo có thể chỉ lưu một phần traffic do sampling và retention. Do đó cần so với **trace ID đã được xác minh còn lưu**, hoặc chuẩn bị synthetic trace trong lab. Nếu test dùng một trace bị expire, phân loại **test data invalid**, không đổ lỗi cho Grafana.

### 11.3. Exemplar correlation

Với Prometheus histogram/exemplars đã cấu hình, nhấp exemplar để mở trace:

- Có đúng Tempo data source UID không?
- Trace ID/tenant có hợp lệ không?
- Time range có đủ rộng để thấy trace không?
- Có yêu cầu login và permission phù hợp không?
- UI có truyền raw identifier/secret vào URL hoặc link ra ngoài không?

Thiếu exemplar có thể do exemplar storage, scraping hoặc instrumentation, không nhất thiết do nâng cấp Grafana. Bài test phải tách rõ backend coverage với UI drilldown.

### 11.4. Test E2E metrics → logs → traces

~~~mermaid
flowchart LR
    A[RED dashboard: 5xx/p95 tăng] --> B[Chọn checkout / lab / incident time]
    B --> C[Loki Explore: timeout logs]
    B --> D[Tempo: trace tham chiếu]
    C --> E[Đối chiếu service, tenant và thời gian]
    D --> E
    E --> F[Giả thuyết có bằng chứng, không phỏng đoán]
~~~

**Đạt:** Viewer xác định đúng service/time, mở được một log event và trace có liên quan trong quyền cho phép. Không yêu cầu kết luận root cause chỉ dựa vào một exemplar.

## 12. Kiểm chứng panel rendering và khả năng đọc

Sau khi kiểm dữ liệu, mới đánh giá **cách Grafana trình bày dữ liệu**.

### 12.1. Danh sách panel đại diện

| Panel | Dấu hiệu phải còn đúng |
|---|---|
| Time series | Line/area/bar, trục X/Y, unit, legend và tooltip |
| Stat | Last/Last non-null/Max/Mean và threshold, value mapping |
| Table | Sorting/filtering, field order, cell links, pagination |
| Heatmap | Buckets, scale, color scheme, timezone |
| Logs | Timestamp, labels, wrap/expand/copy và tìm context |
| Trace/waterfall | Span hierarchy/duration, tìm attributes và links |
| XY/Canvas/custom panel | Type plugin, axes/rendering, response frames |
| Library panel | Ref/reference vẫn hợp lệ, thay đổi đồng bộ theo thiết kế |

### 12.2. Các yếu tố định nghĩa ý nghĩa số

- Unit `seconds` khác `milliseconds`; `bytes/sec` khác `bits/sec`.
- Percent 0–100 khác percentunit 0–1; query nhân 100 phải khớp unit.
- Stat `Max` của một giờ khác giá trị `Last` hiện tại.
- Thresholds phải so với đúng đơn vị/metric.
- Null/no data/zero không được tự đồng nhất.
- Chọn `Stack series` có thể làm người đọc nhầm giá trị tổng với từng series.

Nếu số query đúng nhưng một trong các yếu tố trên sai, **bài test vẫn có thể FAIL** vì tác động tới quyết định vận hành.

### 12.3. Responsive và accessibility

Thử dashboard ở desktop, màn hình hẹp và browser zoom; kiểm panels Critical không bị đẩy xuống quá xa hoặc cắt mất controls. Kiểm màu/contrast, tên trục, legend, keyboard navigation khi UI hỗ trợ và nội dung không chỉ truyền bằng màu.

Với layouts mới, kiểm cả **repeated panels, collapsed rows, tabs/conditional panels và hidden panels** thay vì chỉ màn hình mặc định. Không chấm accessibility PASS chỉ vì không có lỗi Javascript.

### 12.4. Pixel diff là tín hiệu, không phải tiêu chuẩn duy nhất

Snapshot screenshot có thể khác vì font rendering, timezone labels, animation hoặc số liệu live. Khi visual regression xuất hiện:

1. Xem dữ liệu/series có khác không.
2. Xem bố cục có che thông tin hoặc cản tác vụ không.
3. Kiểm field overrides, thresholds, units.
4. Nếu chỉ khác spacing và không ảnh hưởng đọc/điều hướng, ghi mức độ thấp.
5. Nếu mất panel hoặc biểu diễn sai ý nghĩa, ghi regression nghiêm trọng.

## 13. Variables, time range, annotations và liên kết

Một trong những regression nguy hiểm nhất là **query vẫn trả số** nhưng đang lọc sai service, tenant hoặc khoảng thời gian. Variables là một phần của hợp đồng sử dụng dashboard, không phải chi tiết trang trí.

### 13.1. Test cases cho variables

| Tình huống | Cách thử | Kết quả cần đạt |
|---|---|---|
| Single value | Chọn `service=checkout` | Mọi panel phản ánh đúng checkout |
| Multi-value | Chọn checkout và payment | Series/grouping đúng hai nhóm |
| Include All | Chọn All | Đúng tập options, không vô tình trộn environments |
| Chained | Đổi environment rồi service | Service options được cập nhật theo environment |
| Data source variable | Chuyển giữa nguồn test được phép | Không tự trỏ production hoặc datasource không có quyền |
| Text box | Nhập giá trị đặc biệt/regex | Escaping và filter an toàn, không mở dữ liệu trái quyền |
| Default selection | Reload dashboard | Vẫn chọn phạm vi được phê duyệt |
| URL parameters | Mở link có `var-...` | Giá trị được áp dụng, không tự đổi scope |
| Không có option | Chọn service đã xóa | Thể hiện No data/empty rõ, không giữ giá trị cũ gây hiểu nhầm |

### 13.2. Regex matcher và multi-value

Một query điển hình khi variable hỗ trợ nhiều giá trị:

~~~promql
sum by (instance) (
  rate(node_network_receive_bytes_total{
    environment=~"${environment:regex}",
    instance=~"${instance:regex}"
  }[$__rate_interval])
)
~~~

Kiểm cả **single, multi-value và All**. Thử giá trị chứa dấu chấm, dấu gạch ngang, ký tự regex đặc biệt; regex formatter giúp escape theo cơ chế Grafana, nhưng behavior phụ thuộc datasource/query mode. Không đổi matcher `=~` thành `=` mà không thử tác động tới All.

### 13.3. Cửa sổ thời gian và timezone

Thử:

1. Last 15 minutes và một **absolute range** của incident đã biết.
2. Timezone của dashboard/browser; kiểm timestamp trong Logs/Trace có cùng ý nghĩa.
3. Zoom vào một spike p95 và quay lại range cũ.
4. Panel có `Relative time` hoặc `Time shift` riêng.
5. Auto-refresh và staleness khi Prometheus scrape chậm.
6. Link mở dashboard/Explore khác với `from`/`to`, bảo đảm giữ đúng thời điểm.

Trong Prometheus, **dashboard time range** (ví dụ 6 giờ) khác với cửa sổ của `rate(counter[5m])`, và khác bước `step`/`$__interval`. Nâng cấp có thể thay query resolution hoặc Min interval; khi so dữ liệu cần giữ chúng tương đồng.

### 13.4. Annotations và deploy markers

Kiểm annotations với:

- Data source của annotations và labels/tags.
- Mốc deploy theo đúng environment.
- Title/description/link của annotation.
- Timezone và trạng thái hide/show.
- Tags có vô tình kéo sự kiện từ dashboard khác không.

Nếu một deploy annotation biến mất sau nâng cấp, người trực có thể bỏ sót mối liên hệ giữa deploy và lỗi; đây là regression chức năng chứ không đơn thuần “thiếu màu nền”.

### 13.5. Data links và URL compatibility

Kiểm mọi liên kết quan trọng:

~~~text
RED panel -> Service detail dashboard
RED exemplar -> Tempo trace
Logs panel -> Loki Explore
Trace -> related logs/metrics
Annotation -> deployment/change ticket
Dashboard overview -> runbook
~~~

Với mỗi link, xác minh host, org/namespace, dashboard UID, datasource UID, variables, time range và quyền của người nhận. Không nhúng `api_key`, session tokens hoặc raw identifiers nhạy cảm vào query string.

## 14. Transformations, expressions và Stat reductions

Một panel có thể lấy đúng series nhưng **giá trị cuối** phụ thuộc transformations và field options. Nâng cấp plugin/query response có thể đổi tên field, thứ tự series hoặc kiểu dữ liệu, khiến join/reduce trả kết quả sai mà không báo lỗi.

### 14.1. Data flow cần xác nhận

~~~mermaid
flowchart LR
    A[Query A: errors/s] --> C[Join/align theo thời gian và labels]
    B[Query B: total/s] --> C
    C --> D[Expression: A/B * 100]
    D --> E[Reduce: Last non-null]
    E --> F[Stat: Percent 0-100 + threshold]
~~~

Kiểm **từng bước** thay vì nhìn con số cuối:

- Query A và B lấy cùng datasource/tenant/population không?
- Timestamps và labels có đủ để match không?
- Join có nhân bản dòng hoặc bỏ dữ liệu không?
- Phép chia có mẫu số 0/NaN/Inf không?
- Reduce dùng Last, Last non-null, Mean hay Max?
- Unit có đúng với việc đã nhân 100 không?

### 14.2. Ví dụ tỷ lệ lỗi với expression

~~~text
A = sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
B = sum(rate(http_requests_total{service="checkout"}[5m]))
C = 100 * A / B
Stat = Last non-null của C
~~~

Sau nâng cấp, panel có thể bị lỗi nếu query model hoặc response labels thay đổi làm A/B không tương thích. Kiểm trong Explore hoặc Inspector **A, B, C**; không chỉ kết luận C đúng vì vẫn có giá trị phần trăm.

### 14.3. Table transformations

Với Table panel dùng **Join by field**, **Organize fields**, **Add field from calculation**, **Sort by** hoặc **Filter by value**:

1. Kiểm số lượng rows trước/sau transformation.
2. Kiểm join key và thời gian; không tự dùng index làm khóa giữa hai datasets.
3. Kiểm dữ liệu hidden fields và thứ tự cột.
4. Kiểm sort/filter có ảnh hưởng pagination hoặc cell links.
5. Kiểm CSV export từ Inspector có đúng fields được phép.
6. Kiểm URLs/data links gắn với row không còn dùng field cũ.

### 14.4. Value mapping và thresholds

Một value mapping `0 → OK` có thể che sự thiếu dữ liệu nếu query bị ép thành zero. Kiểm bằng một trường hợp:

- Dữ liệu thật bằng 0.
- Data source trả No data.
- Query trả NaN do mẫu số 0.
- Data source trả error/permission denied.

Bốn trạng thái này không được bị hiển thị như cùng một trạng thái “Healthy”.

### 14.5. Recording rules

Nếu dashboard dùng `job:http_requests:rate5m` hoặc metric ghi sẵn từ backend, cần kiểm rule vẫn tồn tại và có cùng label population. Chỉ nâng Grafana không tạo/sửa recording rules, nhưng việc thay datasource/plugin có thể trỏ vào backend khác thiếu rule.

## 15. Kiểm chứng dashboards-as-code, provisioning và API

Đây là trọng tâm của chương **Dashboard bằng mã**: phiên bản mới phải tiếp tục nhận đúng định nghĩa từ **nguồn quản lý chính thức**, thay vì chỉ hoạt động trên một bản đã được sửa tay trong UI.

### 15.1. Tách ba sự thật cần đối chiếu

| Nguồn | Nó chứa gì? | Kiểm sau nâng cấp |
|---|---|---|
| **Git/IaC** | Dashboard definition được version control | Commit, schema, UID, review status |
| **Controller/provisioning** | Cách apply/reconcile tài nguyên | Logs, trạng thái sync, folder mapping |
| **Grafana runtime** | Dashboard hiện người xem nhận được | API readback, panels, variables, quyền |

Chỉ so file trong Git không đủ: controller có thể chưa reconcile. Chỉ nhìn UI không đủ: runtime có thể giữ bản sửa tay sẽ bị overwrite ở lần reconcile tiếp.

### 15.2. Dashboard UID, folder và data source UID

Sau nâng cấp, kiểm:

- Dashboard UID ổn định để deep links không gãy.
- Dashboard nằm đúng folder và role inheritance không thay.
- Data source UID trong panel/variable/annotation còn trỏ đúng Prometheus/Loki/Tempo.
- Nếu repo có nhiều environments, UID có được quản lý có chủ đích không.
- Không import/provision hai dashboard trùng UID ngoài ý muốn.
- Một tên datasource giống nhau ở hai environments không bị ngộ nhận là cùng backend.

Không khẳng định datasource **Default** sẽ tự sửa mọi UID hard-coded trong dashboard.

### 15.3. Provisioned dashboard và `allowUiUpdates`

Classic file provisioning có thể cấu hình `allowUiUpdates`. Khi bật, sửa UI có thể lưu vào database; nhưng **khi file provisioning thay đổi, Grafana ghi đè database dashboard** theo file, không dùng trường `version` JSON để ngăn ghi đè. Khi tắt, UI edits không được lưu với dashboard provisioned.

Quy trình test:

1. Ghi commit/UID của dashboard trong repo.
2. Để controller/provisioning áp dụng vào **staging**.
3. Đọc runtime dashboard và so semantic fields.
4. Thử thay đổi được phép trong môi trường kiểm thử.
5. Cập nhật nguồn quản lý chính thức và xác nhận thay đổi được reconcile.
6. Kiểm một UI edit không mong đợi không trở thành nguồn sự thật mới.

Không sửa/provision ngẫu nhiên UID của dashboard production chỉ để kiểm cơ chế overwrite. Dùng một dashboard canary riêng.

### 15.4. File watching và update interval

Với classic file provisioning, Grafana có chế độ **polling** khi `updateIntervalSeconds > 10` và **file-system watching** khi giá trị nhỏ hơn hoặc bằng 10. Trong một số Docker bind mounts hoặc network filesystem, sự kiện watch có thể không đến Grafana; thay đổi file không được nhận dù tệp trên disk đã đổi.

Test với dashboard canary có commit rõ. Nếu không sync, kiểm controller logs, filesystem permissions, sự kiện file watcher và interval; tài liệu khuyến nghị cấu hình polling `>10` khi watch events không hoạt động tin cậy.

### 15.5. Git Sync và managed resources

Với môi trường hỗ trợ Git Sync, xác minh:

- Repo, branch, commit/revision và permissions đúng.
- Dashboard được map đúng folder/UID.
- Thay đổi qua UI nếu được cho phép có đi vào đúng repo/commit theo workflow không.
- Khi một controller quản lý resource, nguồn quản lý có thể ghi đè edits không được đồng bộ đúng.
- Không phát sinh duplicate dashboards hoặc mất resources sau reconcile.

Tính năng và cách lưu của **classic file provisioning, on-prem file provisioning, Git Sync, Terraform/kubectl** có thể khác nhau. Kiểm contract của resource manager đang sử dụng, không áp dụng `allowUiUpdates` của classic provisioning cho mọi phương thức.

### 15.6. Đọc dashboard bằng API, không chỉnh sửa

Resource API v1/v2 cung cấp GET theo UID/namespace. Ví dụ **request đọc, không phải lệnh thực thi tự động**:

~~~http
GET /apis/dashboard.grafana.app/v1/namespaces/default/dashboards/checkout-service HTTP/1.1
Host: grafana-lab.example.invalid
Authorization: Bearer <SERVICE_ACCOUNT_TOKEN>
Accept: application/json
~~~

Với `v1`, kiểm những fields phù hợp Classic representation; với `v2`, kiểm `elements/layout/variables` tương ứng. Service account phải chỉ có quyền đọc cần thiết. Không ghi token thật vào code mẫu, log hoặc Git.

### 15.7. So sánh JSON theo nghĩa, không chỉ theo byte

Trong diff của dashboard JSON/API, có fields thay đổi do server quản lý hoặc serialization, ví dụ:

~~~text
Metadata resourceVersion / generation
Dashboard schemaVersion / version
Thứ tự một số fields mặc định
Representation khác nhau giữa API v1 và v2
Plugin model defaults được materialize khi save
~~~

Tạo **semantic diff** trên các phần quan trọng:

~~~text
Dashboard UID / title / folder
Panel identity, type và plugin ID
Data source type và UID
Query expressions, ref IDs, transformations
Variables, current/default/multi/All
Field units, thresholds, value mappings
Time settings, annotations, links
Permission expectations / owner
~~~

Từng trường hợp thay đổi phải được đánh giá xem **có làm đổi câu hỏi và kết quả dashboard không**, thay vì “JSON khác 500 dòng ⇒ rollback”.

## 16. Permissions, plugin security và chia sẻ sau nâng cấp

Upgrade còn có thể ảnh hưởng auth/session behavior, role policies và plugin loading. Đây là các bài test **bắt buộc** cho dashboard có dữ liệu vận hành nhạy cảm.

### 16.1. Ma trận role-based

| Vai trò | Bài test | PASS khi |
|---|---|---|
| Viewer được cấp | Mở dashboard Critical và drilldown trong quyền | Đọc đúng dữ liệu, không bị yêu cầu Admin |
| Editor được cấp | Sửa dashboard test trong folder cho phép | Lưu hoặc được báo manager-controlled rõ ràng |
| Người không được cấp | Mở URL dashboard folder hạn chế | Bị từ chối, không lộ dữ liệu |
| Viewer tenant A | Chọn variables/Explore tenant B | Không vượt được backend/data source boundary |
| Service account test | GET API tài nguyên cho phép | Không có quyền ghi/xóa ngoài nhu cầu |

Đặc biệt, **dashboard variable filter không phải cơ chế phân quyền**. Nếu data source backend mở rộng hơn quyền mục tiêu, người dùng có thể query ngoài bộ lọc của dashboard khi được cấp quyền Explore/query.

### 16.2. Data source permissions

Folder/dashboard `View` và data source query permissions là hai lớp khác nhau. Một người mở được dashboard chưa chắc được query Loki hoặc Tempo; ngược lại có quyền query datasource rộng có thể vượt ngoài những series dashboard đang hiển thị. Kiểm theo edition/tính năng, RBAC và tenant backend.

### 16.3. Signature và plugin catalog

Đối với plugin không nạp sau nâng cấp:

1. Kiểm phiên bản và compatibility với Grafana core đích.
2. Kiểm server logs và signature status.
3. Kiểm plugin đã được cài trong đúng instance/pod chưa.
4. Kiểm backend binary/platform dependency hoặc proxy networking.
5. Chỉ cài/sửa plugin từ nguồn được duyệt và theo quy trình thay đổi.

Không cho phép plugin unsigned/modified chỉ để vượt smoke test nếu không có ngoại lệ bảo mật chính thức.

### 16.4. Externally shared dashboard và export

Nếu dashboard từng được chia sẻ ra ngoài, cần thử lại bản chia sẻ sau nâng cấp theo đúng edition/feature:

- Scope của queries, annotations và thời gian.
- Variables/queries chứa variables có còn tương thích với giới hạn external sharing không.
- Link công khai hoặc snapshot có còn active, cần revoke hoặc tái duyệt không.
- Reports/exports có vẫn gửi tới đúng người nhận không.
- Không bị thay đổi tiêu chí public/internal chỉ vì UI chia sẻ được thiết kế lại.

Không dùng dashboard với raw logs/PII thật làm dữ liệu thử public sharing. Nếu chưa được phê duyệt, kiểm trên bản synthetic không nhạy cảm.

## 17. Performance, tải nguồn dữ liệu và độ ổn định

Một nâng cấp có thể khiến query editor/rendering khác, tăng số requests hoặc thay cách cache. Dù values còn đúng, dashboard Critical có thể trở nên quá chậm để phục vụ incident.

### 17.1. Những thứ cần ghi

| Thước đo | Cách so sánh hợp lý |
|---|---|
| Dashboard time-to-useful-data | Cùng trình duyệt/thiết bị/role, cùng datasource và range |
| Query latency | Panel Inspect `Stats` hoặc telemetry backend với query tương đương |
| Query count | Số query requests khi load/reload cùng dashboard |
| Response rows/series | Phát hiện cardinality tăng hoặc grouping thay |
| Frontend errors | Browser console/error notices khi được phép kiểm |
| Backend timeouts | HTTP errors, retries, source health |
| Plugin memory/CPU | Theo dõi Grafana process/pod và plugin backend |
| Refresh behavior | Dashboard ổn với chu kỳ refresh được phép |

### 17.2. Không so kết quả trong môi trường tải khác

Nếu baseline được đo ở giờ ít traffic và canary được đo trong incident, latency khác có thể do backend load. Hãy ghi mức tải/cấu hình tương đương và kiểm nhiều lần trước khi quy kết cho nâng cấp.

Không đặt số milliseconds tuyệt đối mà không biết SLO. Nếu dashboard đã có SLO về thời gian tải, dùng ngưỡng đó; nếu chưa, xác lập baseline và mục tiêu cùng owner trước rollout.

### 17.3. Cardinality và biến All

Sau nâng cấp, một variable lấy thêm nhiều options hoặc query matcher đổi có thể tăng hàng nghìn series. Kiểm:

- Số series theo `service`/`instance` ở lựa chọn All.
- Các `group by` tạo dimensions không cần thiết.
- `$__rate_interval`, Max data points và Min interval.
- Quy mô LogQL/TraceQL search trên time range rộng.
- Repeated panels phát sinh nhiều queries khi biến có nhiều values.

Nếu query trở nên quá tốn, ưu tiên **thu hẹp scope, tối ưu query/recording rules và kiểm data source backend**, không tắt bảo vệ hoặc nâng quyền chỉ để truy vấn chạy.

### 17.4. Kết quả PERF có điều kiện

Một dashboard có thể **PASS semantics nhưng FAIL performance**. Trong lúc incident, biểu đồ đúng nhưng mất quá lâu mới trả kết quả là rủi ro vận hành. Giữ hai trạng thái riêng trong báo cáo; không lấy giá trị trung bình để che timeout của một panel Critical.

## 18. Tự động hóa smoke tests trong pipeline dashboards-as-code

Không nên biến mọi bài test thành manual, nhưng cũng không nên ngộ nhận **schema validation và HTTP 200 = end-to-end success**. Tạo những kiểm thử tự động ít rủi ro, ổn định và bổ sung bằng các phiên kiểm tra thực tế.

### 18.1. Phân tầng automation

| Tầng | Có thể tự động hóa | Không chứng minh được |
|---|---|---|
| **Static checks** | JSON/YAML parse, schema/version, UIDs, plugin IDs, query refs | Backend có metric và đúng nghĩa |
| **API checks** | Grafana health, read dashboard, inventory data sources nếu được phép | Panel render và user journey |
| **Data checks** | Query Prometheus/Loki/Tempo trên known data | UI tooltip/legend/links hoạt động |
| **UI smoke** | Mở dashboard, đổi variable, đọc panel state | Kết luận nghiệp vụ đúng trong mọi incident |
| **E2E regression** | Click link RED→Loki/Tempo, test Viewer/unauthorized | Mọi giới hạn sampling hoặc dữ liệu live |
| **Human review** | Semantic correctness, accessibility, runbook quality | Bao phủ tất cả states tự động |

### 18.2. Ví dụ shell chỉ đọc cho Grafana lab

Script **minh họa**, giả định máy chạy có `curl` và `jq`, một **read-only service account token** đã được cấp qua secret store và Grafana đích có Resource API v1:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

: "${GRAFANA_URL:?Set GRAFANA_URL for an authorized Grafana lab}"
: "${GRAFANA_TOKEN:?Provide a read-only service account token}"

NAMESPACE="default"
DASHBOARD_UID="checkout-service"

# Kiểm tra Grafana process/API health. Không đủ để xác nhận dashboard đúng.
curl --fail --silent --show-error \
  "${GRAFANA_URL}/api/health" >/dev/null

# Read-only Dashboard Resource API v1. Không ghi đè dashboard.
curl --fail --silent --show-error \
  --header "Authorization: Bearer ${GRAFANA_TOKEN}" \
  --header "Accept: application/json" \
  "${GRAFANA_URL}/apis/dashboard.grafana.app/v1/namespaces/${NAMESPACE}/dashboards/${DASHBOARD_UID}" \
  | jq --exit-status \
      --arg uid "$DASHBOARD_UID" \
      '(.metadata.name == $uid) and (.spec.title | type == "string")'
~~~

Điều kiện:

- Chỉ dùng trên environment được phép và token **read-only**.
- Token không được ghi vào repository, shell history hay test logs.
- `NAMESPACE` phụ thuộc organization/namespace của hệ thống; `default` chỉ là ví dụ.
- Nếu Grafana cũ không có Resource API, dùng endpoint tương thích với phiên bản đó; không cố thay URL bằng phỏng đoán.
- Kiểm tra field assertions theo schema `v1`; với `v2` phải điều chỉnh JSON path.

Test này chỉ xác minh **endpoint có thể đọc dashboard và UID/title đúng kiểu**. Nó không kiểm data source query, plugin renderer hay permissions của Viewer, nên không thể là toàn bộ điều kiện GO.

### 18.3. Static test cho dashboard definition

Một pipeline có thể đặt các assertions:

~~~text
PASS nếu dashboard UID tồn tại và duy nhất trong tập manifest được quản lý
PASS nếu panel type/plugin ID thuộc danh sách đã duyệt
PASS nếu datasource UID thuộc inventory environment hiện tại
PASS nếu query refs A/B/C không bị trùng bất hợp lệ trong panel
PASS nếu không có literal token/password/API key
PASS nếu link host thuộc allowlist và không chứa query PII
PASS nếu JSON/schema validate theo version mục tiêu
WARN nếu dashboard version/schema đổi do serialization
FAIL nếu datasource UID trỏ production trong lab
~~~

Các kiểm tra static này phụ thuộc **schema version và cấu trúc plugin-specific**. Không tự tìm/replace một datasource UID trên toàn JSON rồi coi là an toàn; cần biết nơi reference được định nghĩa.

### 18.4. API-based data checks

Với môi trường có dữ liệu synthetic cố định, có thể dùng query API được cấp phép của Prometheus/Loki/Tempo để xác nhận:

- Có series `http_requests_total` trong time range.
- Error ratio/p95 query trả dữ liệu trong phạm vi dự kiến.
- LogQL selector tìm đúng stream/sự kiện.
- TraceQL hoặc trace lookup tìm trace tham chiếu còn retention.

Những APIs cụ thể phụ thuộc **phiên bản backend, proxy route và quyền**; không hard-code endpoint query cho mọi tổ chức. Nếu dữ liệu test live, kết quả không nhất thiết giống số tuyệt đối sau nâng cấp; hãy so response semantics với backend trực tiếp.

### 18.5. UI test tự động cần kiểm thực sự

Một browser E2E test trên staging có thể:

1. Đăng nhập qua cơ chế được duyệt, không dùng credentials hard-coded.
2. Mở dashboard UID Critical và chờ panel Critical load.
3. Chọn `environment=lab` và `service=checkout`.
4. Xác nhận legend/title và ít nhất một value/series đúng scope.
5. Mở data link tới Loki/Tempo và xác minh destination URL/state.
6. Quay về dashboard, kiểm filters/time range.
7. Dùng role không đủ quyền để xác nhận access denied.

Tránh assert bằng CSS class/DOM position dễ thay đổi giữa Grafana versions. Tốt hơn là dùng accessible labels/test IDs khi sản phẩm hỗ trợ và assertions trên **hành vi/ý nghĩa**, không cố chấp cấu trúc HTML của UI cũ.

### 18.6. Cách lưu test evidence

~~~text
Run ID:
Environment:
Grafana old -> new:
Plugin ID and old -> new:
Dashboard UID / folder:
Dashboard repo commit:
Datasources and tenant:
Absolute time range:
Test case ID:
Actual result:
Expected result:
PASS / FAIL / BLOCKED / N/A:
Evidence location (sanitized):
Change/issue ID:
Reviewer:
~~~

Không lưu raw user PII, sessions, Grafana bearer tokens, Loki logs nhạy cảm hoặc Tempo baggage trong CI artifacts. Nếu cần giữ bằng chứng, giảm dữ liệu và áp chính sách retention/access.

## 19. Lab: kiểm chứng Grafana canary sau nâng cấp

Đây là **bài thực hành một quy trình nâng cấp đã được chuẩn bị sẵn trong lab**, không phải hướng dẫn tự nâng cấp production. Mục tiêu là so sánh dashboard trước và sau thay đổi, tìm regression và đưa quyết định GO/NO-GO có căn cứ.

### 19.1. Điều kiện lab

Cần:

- **Grafana baseline** và **Grafana canary** có phiên bản/plugin khác nhau theo kịch bản được quản trị viên chuẩn bị.
- Một dashboard ứng dụng `checkout-service` ở cả hai, hoặc hai deployment đọc cùng definition trong Git.
- Datasources Prometheus, Loki, Tempo của lab với **dữ liệu cố định/đã xác nhận**.
- Ít nhất một panel plugin custom nếu muốn thử upgrade plugin; có thể thay bằng core panels khi thiếu.
- Tài khoản Viewer hợp lệ, tài khoản không đủ quyền và test service account đọc.
- Time range lịch sử tuyệt đối có known event; trace tham chiếu còn tồn tại.
- Phương án rollback do người phụ trách môi trường lab sở hữu.

Nếu không có hai môi trường live, dùng snapshot/JSON baseline và một môi trường canary để kiểm phần cấu trúc, query và UX; những kiểm thử không thực hiện được phải ghi **BLOCKED**, không chấm PASS giả.

### 19.2. Bước 1 — Ghi baseline

Trên phiên bản nguồn:

1. Ghi Grafana version và plugin list/version.
2. Export dashboard JSON bằng format phù hợp, lưu UID/folder và commit.
3. Chọn lab/checkout, đặt absolute range.
4. Ghi giá trị/request rate, 5xx ratio, p95, một log event, một trace ID.
5. Chụp màn hình một số panels Critical sau khi kiểm dữ liệu sạch.
6. Test link metrics→Loki và exemplar→Tempo.
7. Ghi performance: query count, latency, errors/notices.
8. Xác nhận role Viewer/unauthorized.

### 19.3. Bước 2 — Kiểm canary health và plugin matrix

Trên canary:

- Grafana version khớp target đã duyệt.
- Panel/data source/app plugins khớp versions/chữ ký đã duyệt.
- Không có migration/plugin load errors trọng yếu trong server logs.
- Data source health và query thử trả phản hồi hợp lệ.
- Dashboard UID tồn tại và folder/permissions đúng.
- IaC/source-of-truth commit khớp mong đợi.

**Không đổi query hoặc dashboard definition ngay khi phát hiện sai khác.** Trước hết ghi regression để phân biệt lỗi nâng cấp với việc tác giả sửa tay làm mất dấu.

### 19.4. Bước 3 — Kiểm Prometheus

Thử ở canary với **đúng dataset và absolute range** như baseline:

~~~promql
sum by (service) (
  rate(http_requests_total{
    service="checkout",
    environment="lab"
  }[5m])
)
~~~

Ghi số series, label population, giá trị và units. Tiếp tục với 5xx ratio/p95 trong các mục 9.3–9.4. Với mỗi query:

1. Cùng datasource UID/backend và tenant?
2. Cùng time range và step?
3. Query text có bị UI migrate không?
4. Dữ liệu thực có còn không?
5. Có thay đổi unit, legend hoặc reducer không?

### 19.5. Bước 4 — Kiểm Loki và Tempo

Dùng LogQL/TraceQL ở mục 10–11. Đối với event giả lập đã biết, Viewer phải tìm được log đúng thời gian và mở trace tham chiếu. Nếu trace ID hết retention, đánh dấu **test data invalid**, thay bằng trace lab hợp lệ; không kết luận Tempo panel lỗi theo một ID hết hạn.

### 19.6. Bước 5 — Kiểm variables/transformations

Thử:

- `environment=lab`, `service=checkout`.
- Multi-select và All.
- `route` chained theo service.
- Stat Last và Max; yêu cầu giải thích khác biệt.
- Table join, sorting và data links.
- Thử một nguồn rỗng để xem `No data`/error được phân biệt đúng.

Không cần làm exporter thật down để tạo negative test. Có thể dùng **sandbox mock datasource hoặc dataset không có series**, không ảnh hưởng nguồn sản xuất.

### 19.7. Bước 6 — Kiểm layout và plugin

Thử:

1. Load overview trên desktop và màn hình hẹp.
2. Mở các rows/tabs/conditional panels và repeated panels.
3. Kiểm plugin custom nếu có: render, options, hover và link.
4. Kiểm unit, thresholds, tooltip, color scale và accessibility cơ bản.
5. Đối chiếu screenshot baseline theo semantic differences.

### 19.8. Bước 7 — Kiểm dashboards-as-code

Trong canary:

- Kiểm runtime UID/title/folder/panel count qua UI hoặc read-only API.
- Kiểm Git commit/manifest version đã áp.
- Test reconcile trên **dashboard canary riêng**, không đụng dashboard production.
- Kiểm datasource UID trong các panels/variables/annotations.
- Kiểm save/revert behavior theo resource manager và quyền của Editor.
- Nếu schema API đổi v1↔v2, đọc qua cùng representation trước khi so diff.

### 19.9. Bước 8 — Kiểm quyền và chia sẻ

Dùng Viewer hợp lệ mở dashboard và thực hiện một chuỗi:

~~~text
Mở checkout lab
  -> tìm thời điểm HTTP 5xx tăng
  -> mở logs Loki cùng khoảng
  -> mở trace Tempo có liên quan
  -> quay lại overview mà không mất scope
~~~

Người không đủ quyền phải bị từ chối đối với dashboard hoặc datasource ngoài phạm vi. Không bật public sharing chỉ để xem link có chạy; dùng data giả và phê duyệt riêng nếu tính năng đó nằm trong bài kiểm thử.

### 19.10. Bước 9 — Ghi kết quả

| Case | Expected | Actual trong lab | Status |
|---|---|---|---|
| T01 Dashboard UID | Mở đúng UID/folder | Điền sau khi thử | PASS/FAIL |
| T02 Plugin | Render và ký đúng | Điền sau khi thử | PASS/FAIL |
| T03–T04 Prometheus | Cùng nghĩa số và time | Điền sau khi thử | PASS/FAIL |
| T05 Loki | Đúng stream/time | Điền sau khi thử | PASS/FAIL |
| T06 Tempo | Trace ID và spans đúng | Điền sau khi thử | PASS/FAIL |
| T07 Variables | Single/multi/All đúng | Điền sau khi thử | PASS/FAIL |
| T08 Transform | Công thức và reduce đúng | Điền sau khi thử | PASS/FAIL |
| T09 Layout | Không che panel Critical | Điền sau khi thử | PASS/FAIL |
| T10 Links | Giữ scope/time/role | Điền sau khi thử | PASS/FAIL |
| T11 Permissions | Đúng ranh giới | Điền sau khi thử | PASS/FAIL |
| T12 Provisioning | Repo/runtime nhất quán | Điền sau khi thử | PASS/FAIL |
| T13 Performance | Trong budget đã thỏa thuận | Điền sau khi thử | PASS/FAIL |

**Kết quả mong đợi:** có một **biên bản regression** xác định phần nào giữ nguyên, phần nào thay đổi và phần nào chưa kiểm, kèm quyết định cụ thể — không đơn thuần “Grafana đã lên phiên bản mới”.

## 20. Troubleshooting: nhận dạng regression và nguyên nhân

Một lỗi có thể trùng thời điểm nâng cấp nhưng **không do chính nâng cấp gây ra**. Cần tìm nguyên nhân theo tầng: server, plugin, data source, query, panel renderer, dashboard definition và permissions.

### 20.1. Bảng triệu chứng → hướng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Bước xác minh |
|---|---|---|
| Grafana UI không mở | Server start/migration/proxy/auth lỗi | Health, logs, database, rollback criteria |
| Dashboard UID trả 404 | Đổi UID/folder/org hoặc provisioning không áp | Repo commit, runtime API, folder/role |
| Panel hiển thị “Plugin not found” | Plugin chưa cài, không tương thích, chữ ký lỗi | Plugin catalog, version, server logs/signature |
| Panel mở nhưng biểu đồ trống | Backend dữ liệu không có, query model/labels thay | Explore, datasource UID, range, errors |
| Chỉ panel từ một nguồn lỗi | Datasource plugin/auth/tenant cụ thể | Data source health, proxy/backend logs |
| Prometheus request rate khác | Selector/step/rate window, labels, source khác | So biểu thức, range, step, series count |
| Error ratio thành NaN | Mẫu số 0, numerator thiếu series | Kiểm traffic, telemetry, biến và phép chia |
| p95 đổi đơn vị lớn 1000 lần | Formatter seconds↔milliseconds | Kiểm metric unit, query và Standard options |
| Logs hiển thị khác | Loki labels/parser/timezone/retention | Explore cùng query và range |
| Tempo không tìm thấy trace | Sampling, retention, trace ID/tenant, link sai | Dùng known trace còn retention |
| Exemplar link mở Tempo khác | Datasource UID/tenant mapping lỗi | Link config và trace destination |
| Multi-value/All trả No data | Matcher/regex interpolation không phù hợp | Xem query nội suy, thử một và nhiều values |
| Variables rỗng | Query variable trỏ datasource cũ | Variable query/data source permissions |
| Panel Table mất dòng | Join/transform field schema đổi | Inspect data trước và sau transformation |
| Stat hiển thị giá trị cũ | Last non-null giữ sample trước mất scrape | Kiểm timestamps, reduce, telemetry health |
| Threshold đổi màu dù giá trị giống | Unit/min/max/override/value mapping khác | Kiểm field configs và panel JSON |
| Repeat panels biến mất | Variable/layout migration/conditional visibility | Kiểm UI engine và biến được chọn |
| Dashboard UI edit biến mất | Provisioning/Git Sync reconcile | So Git/controller/runtime và update policy |
| API smoke lỗi khi lên v13 | Legacy route/schema/permissions thay | Đối chiếu API contract `/apis` v1/v2 |
| Viewer mất quyền Loki | Folder/datasource/backend RBAC thay | Negative/positive tests theo role |
| Viewer xem thêm tenant khác | Datasource permissions/tenant boundary sai | Dừng phát hành; sửa backend policy |
| Query time tăng đột biến | All/cardinality, caching, plugin query, backend load | Query count, Stats, backend telemetry |
| CPU/memory Grafana tăng | Plugin backend/load, repeated queries | So versions, resource use, canary traffic |
| Internal/share link mở sai thời gian | Relative range/variables không truyền | Lock absolute range và kiểm URL |
| Alert rules không ổn | Alerting pipeline/rules/provenance riêng dashboard | Kiểm rules/evaluation và notifications an toàn |

### 20.2. Cây quyết định

~~~mermaid
flowchart TD
    A[Regression sau nâng cấp] --> B{Grafana và dashboard UID đọc được?}
    B -->|Không| C[Server / DB migration / provisioning / auth]
    B -->|Có| D{Panel plugin nạp và render?}
    D -->|Không| E[Plugin version / signature / renderer]
    D -->|Có| F{Query đúng trong Explore?}
    F -->|Không| G[Datasource UID / tenant / query / backend]
    F -->|Có| H{Panel và transforms đúng?}
    H -->|Không| I[Field config / transform / reduce / layout]
    H -->|Có| J{Viewer và links đúng?}
    J -->|Không| K[RBAC / time range / URL / drilldown]
    J -->|Có| L[Đối chiếu performance và baseline]
    C --> M[Triage, quyết định NO-GO hoặc rollback]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> N[GO nếu mọi gate bắt buộc đạt]
~~~

### 20.3. Tách lỗi do upgrade với lỗi do dữ liệu live

Đặt ba câu:

1. **Trên phiên bản cũ, cùng datasource và absolute range có lỗi không?**
2. **Trên phiên bản mới, query trực tiếp Explore có trả cùng series/labels không?**
3. **Nếu dùng cùng dashboard definition và dataset, chỉ UI/plugin nào đổi không?**

Nếu query Explore cũng không có dữ liệu ở cả hai phiên bản, hãy kiểm nguồn/backend trước. Nếu Explore trả đúng nhưng panel render sai chỉ ở canary, tập trung plugin/transform/visualization.

### 20.4. Thu thập bằng chứng an toàn

Một issue tốt nên chứa:

~~~text
Issue: OBS-GRAFANA-UPGRADE-017
Dashboard UID: checkout-service
Panel ID / plugin: 12 / timeseries
Baseline core/plugin: version pair
Canary core/plugin: version pair
Source UID / tenant: sanitized identifier
Absolute time range: known lab interval
Expected: 5xx ratio theo checkout/lab, Percent(0-100)
Actual: No data chỉ trên canary khi chọn All
Reproduce: chọn service All, inspect query đã nội suy
Evidence: sanitized query expression và error notice
Hypothesis: regex interpolation/variable options
Severity: P1 (theo chính sách nội bộ)
Next action: kiểm query var và datasource mapping
~~~

**Không** đưa bearer token, raw PII, nội dung log khách hàng hoặc trace baggage nhạy cảm vào issue tracker thông thường.

## 21. Quyết định GO/NO-GO, rollback và theo dõi sau rollout

### 21.1. Mẫu mức độ lỗi

| Mức minh họa | Điều kiện | Hành động |
|---|---|---|
| **P0 — Bảo mật/dữ liệu** | Rò rỉ tenant, sai quyền, sai dữ liệu dẫn đến quyết định có nguy cơ nghiêm trọng | Dừng rollout; kích hoạt xử lý sự cố và rollback theo kế hoạch |
| **P1 — Critical task FAIL** | On-call không xem được RED/SLO hoặc mất logs/traces điều tra | NO-GO; fix hoặc rollback |
| **P2 — Major degradation** | Dashboard quan trọng chậm, layout cản tác vụ nhưng còn workaround đã duyệt | Đánh giá GO có điều kiện, owner/time-bound fix |
| **P3 — Minor** | Spacing, icon, tooltip không ảnh hưởng quyết định | Có thể GO và lên backlog |

Đây là rubric **gợi ý**, không phải chính sách chính thức của Grafana. Đặt priority theo tác động thực và thỏa thuận nội bộ trước khi thay đổi.

### 21.2. Điều kiện GO

- Tất cả **Critical dashboards** vượt gates về dữ liệu, semantic, quyền và lộ trình.
- Plugin versions/chữ ký tương thích, không có missing plugin ảnh hưởng tác vụ.
- UID/folder/provisioning/Git Sync/REST APIs phục vụ automation đều nhất quán.
- No data và telemetry health được phân biệt; không che bằng value mapping.
- Canary performance đáp ứng ngưỡng đã thống nhất.
- Có owner, rollback plan và giám sát hậu triển khai.
- Mọi khác biệt còn lại đã được phân loại, phê duyệt và có thời hạn khắc phục.

### 21.3. GO có điều kiện

Chỉ cân nhắc nếu lỗi **không ảnh hưởng bảo mật, tính đúng của dữ liệu hay nhiệm vụ on-call cốt lõi**, đã có workaround được duyệt và rõ owner/deadline. Ví dụ một panel trang trí hoặc biểu đồ phụ bị lệch spacing, nhưng RED/USE/Logs/Traces, quyền và alerting vẫn đúng.

Không dùng GO có điều kiện để hợp thức hóa “chưa biết kết quả” ở một test quan trọng.

### 21.4. NO-GO và rollback

Khi xảy ra P0/P1:

1. **Dừng rollout** để không lan tới nhiều instances.
2. Ghi versions, plugin matrix, dashboard UID và bằng chứng regression.
3. Xác định phạm vi ảnh hưởng và thông báo incident/change owner.
4. Đối chiếu runbook rollback **đã diễn tập** cho database, Grafana image, plugin và provisioning.
5. Nếu database migration không tương thích rollback trực tiếp, dùng **phương án restore an toàn** đã phê duyệt; không ép chạy binary cũ trên database mới.
6. Sau rollback, chạy lại smoke + security/data tests trên hệ thống phục hồi.
7. Ghi root-cause hypothesis, issue và kế hoạch thử lại.

Một dashboard plugin lỗi riêng có thể khắc phục bằng **plugin version có hỗ trợ**, không nhất thiết rollback toàn bộ Grafana; nhưng phải chọn phương án có rủi ro thấp hơn và được change owner chấp thuận.

### 21.5. Post-upgrade monitoring

Sau khi mở rộng rollout, theo dõi theo change window và giai đoạn vận hành đã định:

- Grafana HTTP errors, frontend exceptions, plugin errors và datasource query failures.
- Dashboard load/query latency và backend cardinality.
- Số lần người dùng gặp No data, access denied, lost drilldowns.
- SLO/alert rules còn đánh giá và gửi thông báo đúng.
- Git Sync/provisioning không phát sinh drift sau reconcile.
- Phản hồi từ on-call khi thực hiện tác vụ thực tế.

Không tuyên bố “hoàn thành nâng cấp” chỉ khi deployment đạt trạng thái Running. Chỉ đóng change khi **các gates đã kiểm đủ và monitoring không xuất hiện regression trọng yếu**.

### 21.6. Mẫu quyết định cuối cùng

~~~text
Change ID:
Grafana version: before -> after
Plugin matrix: before -> after
Canary environment / time:
Critical dashboard UIDs:
Datasources/tenant checked:
Git commit/provisioning source:
G0 preflight: PASS / FAIL / BLOCKED
G1 platform: PASS / FAIL / BLOCKED
G2 smoke: PASS / FAIL / BLOCKED
G3 correctness: PASS / FAIL / BLOCKED
G4 E2E: PASS / FAIL / BLOCKED
G5 permissions: PASS / FAIL / BLOCKED
G6 IaC: PASS / FAIL / BLOCKED
G7 performance: PASS / FAIL / BLOCKED
Open issues and risk acceptance:
Decision: GO / CONDITIONAL GO / NO-GO / ROLLBACK
Reviewer / approver:
Next review time:
Rollback owner and reference:
~~~

Lưu bảng theo quy trình nội bộ, không nhúng secrets hoặc dữ liệu telemetry nhạy cảm.

## 22. Bài tập tự kiểm tra và checklist

### Bài tập A — Health endpoint

**Tình huống:** sau upgrade, `GET /api/health` trả thành công và Grafana mở được trang đăng nhập. Có thể đánh dấu dashboard regression PASS không?

**Đáp án:** không. Health chỉ xác nhận một phần tình trạng nền tảng; phải kiểm dashboard UID, plugins, dữ liệu đúng, variables, transformations, links và quyền.

### Bài tập B — Plugin missing

**Tình huống:** plugin panel bên thứ ba không được nạp sau nâng cấp, log báo invalid signature. Nên làm gì?

**Đáp án:** kiểm plugin compatibility, phiên bản và chữ ký, cài bản được ký/duyệt phù hợp; không tắt kiểm chữ ký tùy tiện hoặc bỏ panel mà không review.

### Bài tập C — Query có số nhưng sai môi trường

**Tình huống:** p95 panel trả số hợp lý nhưng datasource UID trỏ production trong canary lab. Chấm thế nào?

**Đáp án:** FAIL nghiêm trọng về scope/correctness. Cần sửa datasource mapping/permission và test lại, không chấp nhận vì “có số”.

### Bài tập D — API v1 và v2 khác JSON

**Tình huống:** cùng dashboard được đọc từ Resource API v1 và v2, JSON diff rất lớn. Có đủ kết luận migration phá dashboard không?

**Đáp án:** không. Hai schema biểu diễn khác nhau; so cùng API schema hoặc semantic fields. Kiểm cả trường hợp conversion failed/status và kết quả UI.

### Bài tập E — Giá trị live khác

**Tình huống:** request rate trước nâng cấp là 50/s, sau nâng cấp là 80/s, nhưng hai lần đo cách nhau một giờ. Có chắc nâng cấp sai?

**Đáp án:** chưa. Traffic có thể thay đổi. So cùng absolute range/source, query, step, labels và backend state trước khi kết luận.

### Bài tập F — All variable

**Tình huống:** query với `service="$service"` vẫn hoạt động khi chọn một service nhưng No data khi chọn All. Hãy nêu hướng kiểm.

**Đáp án:** kiểm interpolation và matcher; multi-value/All thường cần regex matcher `=~` hoặc formatter phù hợp. Test lại single/multi/All, bảo đảm không vô tình mở tenant khác.

### Bài tập G — Transformation

**Tình huống:** Query A/B đều đúng nhưng ratio Stat sau upgrade lớn gấp đôi. Cần nhìn đâu?

**Đáp án:** kiểm join cardinality/keys, alignment timestamps, order transformations, expressions, Stat reducer và field overrides, không chỉ query expressions.

### Bài tập H — Tempo trace missing

**Tình huống:** trace ID baseline không còn tìm được sau nâng cấp, nhưng trace đã hết retention. Có được gọi là plugin regression không?

**Đáp án:** chưa. Test data đã invalid. Chọn trace test còn trong retention hoặc synthetic trace, rồi thử cùng source/tenant trước khi kết luận.

### Bài tập I — Provisioning

**Tình huống:** Editor sửa dashboard trong UI, save thành công nhưng vài phút sau nội dung trở lại bản cũ. Nguyên nhân?

**Đáp án:** dashboard có thể được quản lý bởi provisioning/Git Sync/controller và reconcile từ source of truth. Kiểm manager và cập nhật đúng file/repo thay vì chỉ sửa runtime.

### Bài tập J — Viewer thiếu quyền

**Tình huống:** Admin mở Loki Explore thành công; Viewer on-call nhận access denied. Dashboard đã PASS chưa?

**Đáp án:** chưa. Phải test với role thực. Kiểm datasource/backend permissions theo least privilege, không cấp Admin vô điều kiện.

### Bài tập K — Unit và reduction

**Tình huống:** Stat vẫn hiển thị 900 nhưng trước là milliseconds, sau lại chọn seconds; reducer cũng đổi từ Last sang Max. Có phải chỉ là vấn đề thẩm mỹ?

**Đáp án:** không. Unit và reducer thay đổi nghĩa kết quả/threshold, có thể dẫn đến quyết định sai. Phải sửa rồi regression test.

### Bài tập L — Rollback database

**Tình huống:** nâng cấp core gây lỗi rồi nhóm muốn đổi lại image cũ, giữ database mới đã migrate. Có an toàn chắc chắn không?

**Đáp án:** không. Rollback binary trên schema DB mới có thể không được hỗ trợ. Dùng phương án restore/rollback được duyệt và đã diễn tập.

### Bài tập M — Plugin và Git Sync

**Tình huống:** staging chạy đúng panel plugin phiên bản mới, nhưng production có plugin cũ và Git Sync tự reconcile dashboard definition mới. Điều gì cần làm?

**Đáp án:** ghi plugin version matrix cho từng environment, ngăn thay đổi definition vượt khả năng plugin production, kiểm rollout order và khả năng rollback/reconcile. Không tin staging pass là bảo đảm prod pass khi dependency khác.

### Bài tập N — Quyết định phát hành

**Tình huống:** mọi panel Critical đạt, nhưng một panel trang trí bị lệch spacing; Viewer, quyền, links và performance tốt. Có cần rollback toàn bộ không?

**Đáp án:** tùy severity/risk và quy trình change. Có thể GO có điều kiện với issue owner/deadline, nếu panel này thực sự không ảnh hưởng nhiệm vụ hoặc bảo mật. Không áp dụng nguyên tắc này cho dữ liệu sai hay quyền vượt phạm vi.

### Bài tập O — No data và healthy

**Tình huống:** sau nâng cấp, Prometheus target mất scrape; panel biến No data thành màu xanh “Healthy”. Chấm thế nào?

**Đáp án:** FAIL correctness và telemetry health. Không có dữ liệu không chứng minh service ổn; phải phân biệt No data với zero và kiểm target/source.

### Checklist trước phát hành

**Chuẩn bị**

- [ ] Có inventory Critical dashboards, UID/folder, plugins, datasource/backends và owners.
- [ ] Có backup database/config/dashboard và rollback plan đã được kiểm thử.
- [ ] Đã đọc release notes, upgrade guide, plugin changelogs và schema/API changes.
- [ ] Có baseline cùng dataset/absolute range, query expressions và performance.
- [ ] Có danh sách test cases/gates và go/no-go criteria được chốt.

**Staging/canary**

- [ ] Grafana health, plugin signatures và dependency matrix đạt.
- [ ] Mọi Critical dashboard mở bằng UID đúng và không thiếu panel.
- [ ] Prometheus: rate, error ratio, p95, labels và units đúng.
- [ ] Loki: streams, parser/filter, timestamps và retention được hiểu đúng.
- [ ] Tempo: trace ID, spans, exemplars và links đúng tenant.
- [ ] Variables single/multi/All/chained và time range/annotations đạt.
- [ ] Transformations, Stat reducers, thresholds, Table và layout đạt.
- [ ] IaC/Git Sync/provisioning/runtime API nhất quán và không drift.
- [ ] Viewer và unauthorized roles được kiểm, không lộ tenant dữ liệu.
- [ ] Performance trong budget đã duyệt.
- [ ] Negative tests phân biệt No data, zero và error.

**Bàn giao**

- [ ] Có báo cáo PASS/FAIL/BLOCKED theo từng test, bằng chứng được giảm nhạy cảm.
- [ ] Có issue owner và đánh giá rủi ro cho thay đổi còn tồn tại.
- [ ] Có quyết định GO/NO-GO/ROLLBACK được phê duyệt.
- [ ] Có monitoring hậu triển khai cho queries, plugin errors, links, RBAC và alerting.
- [ ] Không tự cho rằng “version đã cập nhật” đồng nghĩa “dashboard đã nghiệm thu”.

## 23. Tài liệu tham khảo chính thức

### Grafana upgrade và backup

- [Grafana — Upgrade Grafana](https://grafana.com/docs/grafana/latest/upgrade-guide/): các đường nâng cấp chính thức.
- [Grafana — Upgrade strategies](https://grafana.com/docs/grafana/latest/upgrade-guide/when-to-upgrade/): chiến lược nâng cấp, tương thích plugin và kế hoạch phát hành.
- [Grafana — Upgrade to v13](https://grafana.com/docs/grafana/latest/upgrade-guide/upgrade-v13/): lưu ý theo các phiên bản Grafana v13.
- [Grafana — What's new in Grafana v13](https://grafana.com/docs/grafana/latest/whatsnew/whats-new-in-v13/whats-new-in-v13-0/): dashboard layouts, Git Sync và breaking changes.
- [Grafana — Back up Grafana](https://grafana.com/docs/grafana/latest/administration/back-up-grafana/): sao lưu database, config và plugin artifacts.

### Plugins và dashboards-as-code

- [Grafana — Plugin management](https://grafana.com/docs/grafana/latest/administration/plugin-management/): loại plugin, cập nhật và quản trị.
- [Grafana — Plugin signatures](https://grafana.com/docs/grafana/latest/administration/plugin-management/plugin-sign/): kiểm chữ ký và trạng thái unsigned/invalid.
- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/): datasource/dashboard provisioning, `allowUiUpdates`, watcher/polling.
- [Grafana — Managed resources](https://grafana.com/docs/grafana/latest/as-code/resources/manage-resources/): owner/manager của resource và reconcile behavior.
- [Grafana — Dashboard HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/): Resource APIs v1/v2, dashboard UID và representation.
- [Grafana — Resource history HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/resource-history/): đọc lịch sử phiên bản tài nguyên.

### Kiểm tra panels và dữ liệu

- [Grafana — Panel Inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Data, Stats, Query, errors/notices và JSON.
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/): units, field options, thresholds.
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): truyền context và liên kết từ panel.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `histogram_quantile()`.
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): selector, filter, metric queries.
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): traces/spans và truy vấn tìm kiếm.

**Ghi nhớ:** **nâng cấp Grafana hoặc plugin chỉ hoàn tất khi dashboard vẫn hỗ trợ đúng công việc vận hành.** Hãy ghi baseline, backup và version matrix trước thay đổi; kiểm theo nhiều lớp từ platform/UID/plugin tới queries, variables, transformations, logs/traces, quyền và dashboards-as-code. So sánh **cùng nguồn và cùng time range**; phân biệt semantic regression với JSON/schema hoặc pixel differences; không coi No data là zero, health endpoint là nghiệm thu hay Admin test là quyền Viewer. Quyết định GO/NO-GO/ROLLBACK dựa trên bằng chứng, khả năng phục hồi và những dashboard Critical mà người trực thực sự cần.
