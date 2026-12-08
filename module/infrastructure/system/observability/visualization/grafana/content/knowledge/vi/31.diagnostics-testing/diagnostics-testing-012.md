# Rà soát tác động sau thay đổi schema, plugin hoặc phiên bản

> **Chương:** Chẩn đoán và kiểm thử  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Bài học hướng dẫn đánh giá có hệ thống những gì có thể thay đổi sau khi cập nhật Grafana, dashboard schema, plugin, datasource hoặc backend.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại thay đổi thuộc Grafana core, dashboard schema, API, plugin, datasource, backend hay cấu hình triển khai.
2. Xác định dependency graph và phạm vi ảnh hưởng từ thay đổi tới dashboard, panels, queries, variables, links và người dùng.
3. Lập baseline trước thay đổi gồm versions, dashboard exports, plugin inventory, datasource settings, query results và performance.
4. Đọc release notes, migration notes, plugin compatibility metadata và API contracts theo đúng phiên bản nguồn/đích.
5. Phân biệt thay đổi schema biểu diễn với thay đổi semantics của query hoặc dữ liệu telemetry.
6. Phát hiện breaking changes ở panel options, datasource query models, transformations, field types, variables và provisioning.
7. Xây dựng compatibility matrix cho Grafana, plugins, Prometheus/Loki/Tempo, IaC providers và API versions.
8. Chọn test scope theo blast radius và mức độ quan trọng của dashboard.
9. Kiểm thử import/provisioning, query execution, data correctness, rendering, permissions, performance và security.
10. So sánh kết quả trước/sau bằng các invariants, golden datasets, snapshots và ngưỡng sai lệch.
11. Triển khai canary, theo dõi sau phát hành và rollback có kiểm soát.
12. Hoàn thành lab rà soát một thay đổi schema/plugin/version và lập biên bản PASS/FAIL/BLOCKED.

**Câu hỏi trọng tâm:** “Sau thay đổi, dashboard có còn tải được, truy vấn đúng dữ liệu, hiển thị đúng ý nghĩa, bảo vệ đúng phạm vi và đáp ứng thời gian phản hồi cần thiết không?”

## 2. Vì sao một thay đổi nhỏ có thể gây tác động rộng?

Dashboard Grafana phụ thuộc nhiều lớp:

- Grafana server và frontend;
- Dashboard JSON/data model;
- HTTP API và resource APIs;
- Datasource plugins;
- Visualization/panel plugins;
- Transformations và expressions;
- Prometheus, Loki, Tempo hoặc backend khác;
- Variables, links, annotations và alert rules;
- Provisioning/IaC pipeline;
- Folder permissions, RBAC và tenant isolation.

Một thay đổi ở một lớp có thể lan sang các lớp khác. Ví dụ nâng datasource plugin có thể đổi query editor model; query vẫn lưu được nhưng option cũ bị diễn giải khác. Nâng Grafana có thể migration dashboard schema; panel vẫn xuất hiện nhưng field override hoặc transformation thay đổi. Nâng backend có thể giữ API nhưng đổi labels, query semantics hoặc kết quả.

### 2.1. Các kiểu lỗi thường không nhìn thấy ngay

- Dashboard import thành công nhưng một panel báo No data.
- Panel hiển thị số nhưng unit hoặc aggregation đã đổi nghĩa.
- Query variable trả ít options hơn và repeated panels biến mất.
- Data link mở sai service/time range.
- Plugin không được load hoặc bị vô hiệu do compatibility/signature.
- Provisioning cập nhật dashboard nhưng làm mất UI edits.
- Viewer thấy dashboard nhưng datasource permission bị từ chối.
- Query latency tăng, timeout chỉ xuất hiện khi nhiều người cùng xem.
- Export CSV khác trước do thay đổi frame/transform/export path.

### 2.2. “Không có lỗi import” không phải nghiệm thu

Import success chỉ chứng minh một bước của pipeline chấp nhận payload. Nó không chứng minh query chạy, dữ liệu đúng, visualization giữ semantics hoặc người dùng có quyền.

## 3. Phân loại thay đổi trước khi kiểm thử

| Nhóm thay đổi | Ví dụ | Các lớp có nguy cơ |
|---|---|---|
| Grafana core version | Nâng major/minor/patch | UI, dashboard migration, API, auth, query engine |
| Dashboard schema | Classic schema migration, Schema V2/resource representation | Import/export, panel identity, layout, fields |
| Datasource plugin | Prometheus/Loki/Tempo plugin upgrade | Query model, editor, interpolation, response frames |
| Visualization plugin | Time series/table/custom panel upgrade | Options, rendering, field config, panel migration |
| Backend version | Prometheus, Loki, Tempo upgrade | Query language, API, labels, result types, performance |
| API/SDK | Endpoint/resource apiVersion/provider upgrade | Create/update/delete, payload, concurrency |
| Provisioning/IaC | Terraform/provider, file provider, Jsonnet library | Source of truth, UID/folder mapping, idempotency |
| Configuration | Feature flags, auth, proxy, TLS, caching | Availability, permissions, request routing |
| Data contract | Labels, attributes, metric names, log schema | Query correctness, variables, links, alerts |
| Browser/runtime | Browser version, CSP, fonts | Frontend rendering, downloads, authentication |

### 3.1. Xác định thay đổi thực tế

Ghi rõ:

- Thành phần nào được thay;
- Phiên bản trước;
- Phiên bản sau;
- Lý do thay;
- Owner;
- Thời điểm;
- Môi trường;
- Cách triển khai;
- Khả năng rollback;
- Tài liệu/release notes tương ứng.

Không ghi chung chung “update Grafana”. Cần version/build cụ thể và danh sách plugin/datasource liên quan.

### 3.2. Một lần release có thể chứa nhiều thay đổi

Nếu đồng thời nâng Grafana, Prometheus plugin, Loki và provisioning provider, khi regression xuất hiện sẽ khó quy nguyên nhân. Tách thay đổi theo nhóm khi có thể; nếu phải release cùng lúc, lập ma trận test từng cặp tương tác.

## 4. Change record và baseline

Một change record tối thiểu:

| Trường | Nội dung |
|---|---|
| Change ID | Mã change |
| Component | Grafana/plugin/schema/backend/API |
| From → To | Phiên bản cụ thể |
| Environment | Lab/staging/production |
| Owner | Người chịu trách nhiệm |
| Scope | Dashboard/folder/datasource bị ảnh hưởng |
| Motivation | Lý do thay đổi |
| Dependencies | Thành phần phải tương thích |
| Risk | Tác động dự kiến |
| Test plan | Kiểm thử và ngưỡng |
| Rollback | Cách quay lại |
| Evidence | Artifacts và kết quả |

### 4.1. Baseline cần chụp trước

- Grafana server version/build/edition;
- Plugin IDs và versions;
- Datasource UIDs, types và plugin versions;
- Backend versions;
- Dashboard UIDs/revisions;
- Folder/organization;
- Dashboard model/export;
- Variables và selected values;
- Panels, targets, transformations;
- Data links, annotations;
- Alert rules liên quan;
- Permissions/roles;
- Provisioning/IaC source revision;
- Query Inspector request/response;
- Screenshots hoặc expected visual;
- Query latency, errors, series/points/bytes;
- CSV sample nếu export là workflow quan trọng.

### 4.2. Không chỉ lưu screenshot

Screenshot không đủ để khôi phục query, UID, plugin options, variables hoặc permissions. Lưu source dashboard và config được phép, cùng metadata versions.

### 4.3. Baseline phải có thời điểm

Dữ liệu metrics/logs thay đổi theo thời gian. Khi so trước/sau, dùng cùng absolute time range hoặc fixture ổn định; nếu không, chênh lệch kết quả có thể chỉ do dữ liệu khác.

## 5. Lập dependency graph và blast radius

~~~mermaid
flowchart TD
    A["Grafana server version"] --> B["Dashboard model / API"]
    A --> C["Plugin runtime"]
    C --> D["Datasource query model"]
    C --> E["Visualization options"]
    D --> F["Prometheus / Loki / Tempo backend"]
    B --> G["Provisioning / IaC"]
    B --> H["Panels / variables / links"]
    E --> H
    F --> I["Returned data frames"]
    I --> J["Transformations / field config"]
    J --> K["Rendered panel / CSV export"]
    H --> L["Viewer / Editor / On-call workflows"]
    K --> L
~~~

### 5.1. Từ component tới dashboard

Một plugin được dùng ở 30 dashboards có blast radius lớn hơn plugin chỉ được dùng trong một dashboard lab. Một datasource shared có thể ảnh hưởng nhiều teams và tenants.

### 5.2. Phân nhóm theo mức quan trọng

| Tier | Ví dụ | Test expectation |
|---|---|---|
| Tier 0 | On-call overview, SLO/incident dashboard | Full regression, canary, rollback |
| Tier 1 | Service dashboards, team operational panels | Functional + data + permissions + performance |
| Tier 2 | Capacity/reporting, engineering analytics | Representative regression |
| Tier 3 | Sandbox/experimental | Smoke tests và owner review |

Tier do tổ chức định nghĩa. Không dùng tên “overview” làm lý do bỏ test nếu dashboard thực tế quyết định hành động production.

### 5.3. Xác định dependencies trực tiếp và gián tiếp

Ví dụ dashboard không dùng Loki panel trực tiếp nhưng có data link sang Loki Explore. Nâng Loki plugin vẫn có thể ảnh hưởng workflow. Một panel library được dùng trong nhiều dashboards cũng làm blast radius lớn hơn số file dashboard trực tiếp thay đổi.

## 6. Compatibility matrix

Một phiên bản riêng lẻ không đủ mô tả tính tương thích.

| Thành phần | Current | Target | Evidence cần có |
|---|---|---|---|
| Grafana server | Build thực | Build dự kiến | Release notes, upgrade guide |
| Dashboard schema | Model/export thực | Model được hỗ trợ | Schema/API docs, round-trip |
| Prometheus datasource plugin | Version hiện tại | Version target | Plugin compatibility/release notes |
| Loki datasource plugin | Version hiện tại | Version target | Query model và response tests |
| Tempo datasource plugin | Version hiện tại | Version target | Trace search/link tests |
| Custom panel plugins | IDs/versions | Versions target | Manifest, migration notes |
| Prometheus backend | Version | Version | PromQL/API/query behavior |
| Loki backend | Version | Version | LogQL/API/limits |
| Tempo backend | Version | Version | TraceQL/API/index |
| Provisioning provider | Version | Version | Supported dashboard format |
| Terraform/SDK | Version | Version | Resource/API support |
| Browser | Supported versions | Target policy | UI/download smoke tests |
| Auth/proxy | Config revision | Target config | RBAC/TLS/SSO tests |

### 6.1. Ghi rõ PASS, FAIL, BLOCKED

- PASS: đã kiểm chứng trên phiên bản đích với evidence.
- FAIL: đã thử và có regression.
- BLOCKED: thiếu môi trường/quyền/tài liệu để kết luận.
- NOT APPLICABLE: thành phần không được dùng trong scope đã xác định.

Không điền PASS chỉ vì vendor nói “compatible” nếu workflow cụ thể chưa được test.

### 6.2. Không suy minimum version từ một ví dụ

Dashboard Schema V2, resource APIs, plugin features và provisioning support có thể xuất hiện theo release/rollout khác nhau. Tra đúng documentation và schema của server đích; không áp dụng một số version duy nhất cho mọi deployment.

## 7. Schema change: rà soát cấu trúc và semantics

### 7.1. Nhận diện model hiện tại

Classic dashboard thường có cấu trúc như:

~~~json
{
  "uid": "checkout-overview",
  "title": "Checkout Overview",
  "schemaVersion": 39,
  "version": 12,
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "gridPos": {"x": 0, "y": 0, "w": 12, "h": 8},
      "targets": [{"refId": "A", "expr": "up"}]
    }
  ]
}
~~~

Đây là JSON rút gọn minh họa. Các field/version thực tế phụ thuộc Grafana release và plugin.

### 7.2. Không nhầm các version

- Grafana server version: phiên bản sản phẩm.
- Classic schemaVersion: version cấu trúc Classic.
- Dashboard version: revision nội dung.
- Resource apiVersion: version của API representation.
- Plugin version: version plugin độc lập.

Đổi schemaVersion không tự chuyển Classic sang Dashboard Schema V2.

### 7.3. Resource-style object

Một API resource có thể dùng wrapper apiVersion/kind/metadata/spec khi server hỗ trợ. Không gửi resource object vào legacy dashboard endpoint chỉ vì cả hai là JSON. Xác minh endpoint, schema và payload đúng version.

### 7.4. Những gì cần diff

- Dashboard UID/title/tags/folder mapping;
- Panel IDs/element identities;
- Panel types;
- gridPos/layout/rows/tabs;
- Query targets/data groups/refIds;
- Datasource UIDs;
- Variables;
- Annotations;
- Dashboard links/data links;
- Field config/overrides;
- Transformations;
- Library panel references;
- Time settings;
- Plugin-specific options.

### 7.5. Structural diff chưa đủ

Hai JSON có diff lớn nhưng semantics có thể giống nhau sau migration. Ngược lại, JSON diff nhỏ ở một field unit hoặc query model có thể làm thay đổi ý nghĩa dữ liệu. Review cả structure và behavior.

## 8. Dashboard migration và import/export

### 8.1. Kiểm tra source of truth

Dashboard có thể được quản lý bằng:

- UI;
- File provisioning;
- Classic Dashboard HTTP API;
- Resource APIs;
- Terraform/IaC;
- Jsonnet/SDK.

Xác định con đường thực sự đang deploy. Không thử migration bằng một endpoint khác rồi coi kết quả đại diện cho production.

### 8.2. Kiểm tra UID và folder

- Cùng logical dashboard cần giữ UID;
- Clone độc lập cần UID khác;
- Folder UID phải tồn tại ở target;
- Organization/namespace mapping rõ;
- Không bật overwrite vô điều kiện khi chưa xác nhận ownership.

### 8.3. Kiểm tra round-trip

1. Export từ source version.
2. Import vào lab target.
3. Export lại từ target.
4. Diff structural fields.
5. So queries, options và layout.
6. Mở dashboard và chạy smoke tests.
7. Ghi những field bị migration hoặc normalize.

### 8.4. Provisioning behavior

Kiểm tra provider có đọc format mới không, file path, update interval, deletion policy, UI edits policy và sync behavior. Không mặc định file provider cũ nhận resource Schema V2.

### 8.5. Idempotency

Triển khai cùng source revision hai lần phải cho kết quả dự kiến, không tạo duplicate dashboards hoặc tăng revisions ngoài ý muốn. Kiểm tra delete/rename semantics trong lab.

## 9. Plugin change: kiểm tra manifest và compatibility

### 9.1. Xác định plugin ID

Plugin ID là contract dùng trong dashboard/datasource configuration. Không chỉ nhìn display name. Ghi:

- Plugin ID;
- Version;
- Type: datasource, panel, app;
- Signature/trust status;
- Dependencies;
- Grafana compatibility metadata;
- Provisioning/install source;
- Plugin configuration.

### 9.2. Breaking changes có thể ở đâu?

- Query editor fields;
- Query model JSON;
- Default values;
- RefId handling;
- Datasource UID/type;
- Response data frame schema;
- Field types;
- Visualization options;
- Panel migrations;
- Authentication/proxy behavior;
- Plugin API usage;
- Plugin signature/runtime restrictions.

### 9.3. Plugin manifest

Plugin có thể công bố dependencies hoặc yêu cầu Grafana version trong metadata/manifest. Dùng manifest/release notes chính thức của plugin version target. Không tự tạo tương thích chỉ từ việc plugin cài được.

### 9.4. Signature và deployment

Nếu plugin bị unsigned hoặc signature không được tin cậy, Grafana có thể chặn load theo policy. Không tắt security controls để làm test pass; xác minh nguồn phát hành và signing.

### 9.5. Custom plugin

Với plugin nội bộ, cần build artifact, source commit, build pipeline, API usage, tests và owner. Nâng Grafana core có thể làm custom plugin hỏng dù plugin bên thứ ba khác vẫn chạy.

## 10. Datasource plugin và query model

### 10.1. Query model là hợp đồng

Dashboard panel có thể lưu query model plugin-specific. Khi plugin nâng version, fields có thể đổi, default được bổ sung hoặc cách serialize thay đổi.

### 10.2. Prometheus

Kiểm tra:

- PromQL expression;
- Instant/range mode;
- Query type;
- Legend format;
- Min step/interval;
- Exemplars;
- Exemplars/trace links;
- Histogram behavior;
- Datasource UID;
- Query Inspector payload.

### 10.3. Loki

Kiểm tra:

- LogQL expression;
- Query type;
- Direction/limit;
- Derived fields;
- Labels/parsed fields;
- Live tail nếu dùng;
- Data links tới trace ID;
- Response frame schema.

### 10.4. Tempo

Kiểm tra:

- TraceQL/search query;
- Service/operation selectors;
- Span filters;
- Trace ID links;
- Search result fields;
- Derived fields/correlations;
- Backend API support;
- Tenant/time range.

### 10.5. Query editor UI không phải query contract duy nhất

Một query cũ có thể vẫn chạy dù editor hiển thị khác. Một query mới có thể serialize đúng nhưng backend version chưa hiểu syntax. Test cả editor, saved model, request payload và backend result.

## 11. Backend version và data contract

Nâng backend có thể đổi query semantics, API, defaults, limits hoặc schema dữ liệu.

### 11.1. Prometheus

Rà soát:

- Metric names;
- Label names/values;
- Counter resets;
- Histogram classic/native;
- Recording rules;
- Query limits/timeouts;
- Remote read/write;
- Exemplars;
- PromQL functions và feature support.

### 11.2. Loki

Rà soát:

- Stream labels;
- Log parsing schema;
- Structured metadata;
- LogQL behavior;
- Query limits;
- Retention;
- Tenant labels;
- Index/chunk behavior;
- Derived fields.

### 11.3. Tempo

Rà soát:

- Resource attributes;
- Service naming;
- TraceQL attributes;
- Search/index support;
- Sampling;
- Retention;
- Trace ID formats;
- Tenant scope;
- Exemplars/correlation.

### 11.4. Labels và attributes là hợp đồng

Nếu label service đổi từ service thành service_name, dashboard variable, filters, legend, links và alert expressions có thể cùng hỏng. Kiểm tra producer/collector/backend trước khi sửa dashboard.

### 11.5. Schema evolution cần compatibility window

Khi đổi telemetry schema, có thể cần dual-write/dual-label hoặc query tương thích trong một khoảng chuyển tiếp. Kế hoạch phụ thuộc pipeline thực tế; không xóa label cũ trước khi dashboards và consumers đã được cập nhật.

## 12. Variables, interpolation và repeated content

### 12.1. Query variables

Kiểm tra query options, refresh mode, sorting, regex, multi-value, Include All và current value. Plugin upgrade có thể thay behavior metadata discovery.

### 12.2. Variable interpolation

Các format như regex, csv, raw hoặc custom có thể tạo query khác nhau. Sau thay đổi plugin, xác minh query cuối cùng trong Query Inspector, không chỉ text trong editor.

### 12.3. Chained variables

environment → cluster → namespace → service. Kiểm tra refresh cascade, empty options, stale selections và query count.

### 12.4. Repeated panels/rows

Nếu variable options giảm hoặc đổi tên, số panel instances thay đổi. Điều này ảnh hưởng layout, query load và khả năng drill-down.

### 12.5. All và regex

Test All với data volume đại diện. Không để regex mở rộng ra ngoài tenant/environment intended. Variable không phải security boundary.

## 13. Transformations và data frame compatibility

### 13.1. Data frame schema có thể đổi

Plugin/backend upgrade có thể thay:

- Field name;
- Field type;
- Labels metadata;
- Time field;
- RefId;
- Frame count;
- Null handling;
- Wide/long representation.

### 13.2. Transformations phụ thuộc field names

Join by field, Group by, Filter, Organize fields và Add field from calculation có thể không còn match sau schema change.

### 13.3. Kiểm tra transformation chain

Lưu thứ tự và input/output của từng bước. Một bước filter trước join khác filter sau join. So row count, unique keys, nulls và aggregation.

### 13.4. Field config/overrides

Kiểm tra units, decimals, thresholds, mappings, display names và override matcher. Panel có thể trông khác dù query result giống nhau.

### 13.5. Multi-frame panels

Kiểm tra số frames, refIds và mapping query. Một plugin version có thể trả frames khác cấu trúc khiến Table/Join/Reduce thay đổi.

## 14. Visualization và panel migration

### 14.1. Panel type

Một panel plugin có thể bị deprecated, đổi ID hoặc thay thế bằng built-in visualization. Không chỉ đổi type string; phải migrate options và data model.

### 14.2. Field options

- Unit;
- Decimals;
- Min/max;
- Thresholds;
- Value mappings;
- Color schemes;
- Display name;
- Legend;
- Tooltip;
- Axis settings.

### 14.3. Layout

Kiểm tra gridPos, rows, collapsed state, tabs, auto layout và repeated content theo capability target. Dashboard có thể load nhưng layout thay đổi khiến người trực không tìm được panel.

### 14.4. Responsive behavior

Kiểm tra desktop, laptop và viewport hẹp. Một panel table có thể bị cắt cột hoặc legend che dữ liệu sau nâng cấp frontend.

### 14.5. Accessibility

Kiểm tra màu sắc không phải tín hiệu duy nhất, contrast, text labels và keyboard navigation nếu đây là yêu cầu của tổ chức.

## 15. Links, annotations và alerting

### 15.1. Dashboard links

Kiểm tra UID đích, folder, variables, time range và URL parameters.

### 15.2. Data links

Kiểm tra field/label placeholders, escaping và target. Một plugin upgrade có thể đổi field names làm link tới Loki/Tempo không còn đúng.

### 15.3. Derived fields

Loki derived field có thể lấy trace ID từ log body và link sang Tempo. Kiểm tra regex/extraction, trace ID format, datasource UID và permission.

### 15.4. Annotations

Kiểm tra deployment markers, alert annotations, query scope và timezone. Mất annotations có thể khiến người trực bỏ lỡ tương quan release/incident.

### 15.5. Alert rules

Dashboard panel queries và alert rule queries có thể dùng chung datasource nhưng lifecycle khác. Nếu schema/backend/plugin change ảnh hưởng expression, test alert evaluation riêng: rule state, labels, annotations, notification routing và silence behavior.

Không coi panel xanh là bằng chứng alert rules vẫn đúng.

## 16. API, provisioning và IaC

### 16.1. API contract

Kiểm tra endpoint, apiVersion, request body, response, status codes, pagination, concurrency/version fields và RBAC.

### 16.2. Classic API và resource APIs

Legacy dashboard endpoint có payload/envelope riêng. Resource-style API có thể dùng apiVersion/kind/metadata/spec. Không gửi nhầm representation.

### 16.3. File provisioning

Kiểm tra provider schema, path, org/folder, update interval, deletion behavior, allowUiUpdates và dashboard format được hỗ trợ.

### 16.4. Terraform/IaC

Kiểm tra provider version, resource schema, import behavior, diff semantics, UID handling và API compatibility. Provider upgrade có thể tạo diff hàng loạt do serialization/normalization.

### 16.5. Jsonnet/SDK

Pin library/compiler versions và kiểm tra output. Không assume generated JSON ổn định giữa versions nếu dependencies thay đổi.

### 16.6. Idempotency và drift

Sau deploy, export lại dashboard và so với source. Phân biệt intentional server normalization với drift ngoài ý.

## 17. RBAC, authentication và security regression

Thay đổi phiên bản/plugin có thể ảnh hưởng authentication, datasource proxy, service accounts, permissions và CORS/CSP.

Kiểm tra:

- Viewer, Editor, Admin;
- Folder permissions;
- Datasource permissions;
- Service account scopes;
- Organization/tenant boundaries;
- SSO/session behavior;
- Proxy/TLS certificates;
- Secrets management;
- Plugin signature;
- External links;
- CSV/export permissions;
- Audit logging.

### 17.1. Không test chỉ bằng Admin

Admin có thể truy cập dữ liệu mà Viewer/on-call không có. Chạy test với đúng role.

### 17.2. Variable không thay thế authorization

Ẩn service option hoặc đặt dashboard filter không ngăn người dùng gọi datasource khác nếu backend permissions không giới hạn.

### 17.3. Export và logs

Kiểm tra raw exports không làm lộ labels/fields ẩn, PII hoặc secrets. Redact request headers trong evidence.

### 17.4. Security regression có thể là fail nghiêm trọng

Nếu user tenant A có thể xem tenant B sau upgrade, dừng rollout và rollback/mitigate theo incident process; không chờ dashboard visual QA.

## 18. Performance regression

### 18.1. Các chỉ số cần so

- Dashboard ready time;
- Query duration p50/p95/p99;
- Query error/timeout rate;
- Series/points/rows returned;
- Bytes scanned/returned;
- Backend CPU/memory;
- Active/concurrent queries;
- Grafana queue/worker pressure;
- Browser memory/render time;
- Refresh workload.

### 18.2. Giữ điều kiện so sánh

Cùng:

- Absolute time range;
- Variables;
- User role;
- Browser/viewport;
- Cache cold/warm;
- Datasource/backend load;
- Number of sessions.

Nếu khác điều kiện, ghi rõ và tránh kết luận trực tiếp.

### 18.3. Tail latency

Một lần query nhanh không chứng minh upgrade tốt. So nhiều lần chạy, p50 và p95; với dashboard on-call có thể cần theo dõi p99 hoặc timeout.

### 18.4. Cost không chỉ là query count

Một plugin upgrade có thể batch requests tốt hơn nhưng trả data frames lớn hơn. Đếm requests thôi không đủ; đo backend work và frontend rendering.

## 19. Test strategy theo tầng

~~~mermaid
flowchart TD
    A["Static checks"] --> B["Compatibility and API tests"]
    B --> C["Functional dashboard tests"]
    C --> D["Data correctness tests"]
    D --> E["Visual / interaction tests"]
    E --> F["Performance / load tests"]
    F --> G["Security / RBAC tests"]
    G --> H["Canary and post-deploy monitoring"]
~~~

### 19.1. Static checks

- JSON/YAML parse;
- Schema validation;
- Plugin IDs;
- Datasource UIDs;
- Duplicate panel IDs/element keys;
- Broken references;
- Secret scanning;
- Invalid URLs.

### 19.2. Contract tests

- API endpoint accepts format;
- Plugin loads;
- Query model serializes;
- Datasource responds;
- Resource permissions đúng.

### 19.3. Functional tests

- Dashboard opens;
- Panels render;
- Variables populate;
- Links work;
- Annotations appear;
- Export works.

### 19.4. Data tests

- Query values;
- Labels;
- Units;
- Aggregations;
- Null handling;
- Time range;
- Freshness.

### 19.5. Visual tests

- Panel layout;
- Legend/thresholds;
- Tables;
- Empty/error states;
- Responsive viewport.

### 19.6. Performance and security tests

- Load/concurrency;
- Latency budgets;
- RBAC;
- Tenant isolation;
- Export privacy;
- Authentication and TLS.

### 19.7. Canary

Triển khai một tập dashboards/users có owner, theo dõi trước khi mở rộng.

## 20. Static validation và diff review

### 20.1. Parse trước khi deploy

JSON parse chỉ kiểm tra cú pháp. Dùng schema validation tương ứng Grafana/dashboard/plugin version khi có.

### 20.2. Validate UID và references

Kiểm tra:

- Dashboard UID;
- Folder UID;
- Datasource UID;
- Panel IDs/element references;
- Library panel references;
- Dashboard/data link UIDs;
- Variable names;
- Plugin IDs.

### 20.3. Secret scan

Không để API tokens, passwords, authorization headers hoặc private credentials trong dashboard JSON, URLs hay query examples.

### 20.4. Structural diff và semantic diff

Structural diff cho biết field thay đổi. Semantic diff cần giải thích:

- Query có đổi scope không?
- Unit có đổi không?
- Threshold có đổi không?
- Aggregation có đổi không?
- Field names có đổi không?
- Permissions có rộng hơn không?

### 20.5. Allowlist migration noise

Grafana có thể normalize/default fields khi save/export. Cho phép các thay đổi đã hiểu và được review; không bỏ qua toàn bộ diff vì nghĩ đó chỉ là noise.

## 21. Functional regression checklist

| ID | Test | PASS khi |
|---|---|---|
| F-01 | Dashboard load | Không lỗi model/import |
| F-02 | Folder/UID | Mở đúng dashboard |
| F-03 | Panel inventory | Không mất panel quan trọng |
| F-04 | Datasource | Đúng UID/type |
| F-05 | PromQL | Query chạy và có expected result |
| F-06 | LogQL | Logs trả đúng scope |
| F-07 | TraceQL | Search/detail đúng |
| F-08 | Variables | Options/defaults đúng |
| F-09 | Chained variables | Cascade đúng |
| F-10 | Multi-value/All | Query interpolation đúng |
| F-11 | Repeat | Instances đúng |
| F-12 | Transformations | Rows/fields/joins đúng |
| F-13 | Units/decimals | Không đổi scale |
| F-14 | Threshold/mappings | State đúng |
| F-15 | Layout | Rows/tabs/grid đúng |
| F-16 | Library panels | Reference hoạt động |
| F-17 | Dashboard links | UID/variables/time đúng |
| F-18 | Data links | Loki/Tempo context đúng |
| F-19 | Annotations | Deployment/alert markers đúng |
| F-20 | CSV export | Schema/values đúng |
| F-21 | Refresh | Cập nhật đúng |
| F-22 | No data/error | Trạng thái phân biệt rõ |
| F-23 | Viewer | Truy cập đúng quyền |
| F-24 | Editor | Có thể sửa theo policy |
| F-25 | Provisioning | Redeploy idempotent |

## 22. Data correctness regression

### 22.1. Golden time window

Chọn một absolute time range có sự kiện biết trước. Lưu expected values/tolerance trước upgrade.

### 22.2. Invariants

- Request count không âm;
- Error ratio nằm trong miền dự kiến;
- Numerator/denominator cùng scope;
- Histogram percentile dùng đúng buckets;
- Unique services/regions không giảm bất thường;
- Timestamps cùng timezone/range;
- No data không biến thành zero;
- Freshness nằm trong SLO.

### 22.3. PromQL ví dụ

~~~promql
sum by (service) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="staging",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

Metric names và labels phải được thay bằng schema thật của môi trường.

### 22.4. Tolerance

Không so floating point bằng string equality. Đặt absolute/relative tolerance theo metric và business requirement. Với counter/rate đang biến động, dùng fixture hoặc time window ổn định.

### 22.5. Data contract change

Nếu schema backend chủ động đổi labels, expected result phải được cập nhật có review. Không sửa golden test để làm pass một regression chưa được giải thích.

## 23. Visual và interaction regression

Kiểm tra trên cùng viewport và user role:

- Panel count/order;
- Title/description;
- Unit/decimal;
- Legend labels;
- Threshold colors/mappings;
- Table column order/width;
- Time picker;
- Variable controls;
- Repeated rows/panels;
- Empty/loading/error states;
- Links;
- Tooltip;
- Mobile/responsive behavior nếu hỗ trợ.

### 23.1. Screenshot comparison

Screenshot hữu ích để phát hiện layout changes nhưng không chứng minh dữ liệu đúng. Có thể thay màu/theme/font mà semantics không đổi; cần xem cả data tests.

### 23.2. Interaction path

Thực hiện một hành trình thật:

1. Mở overview;
2. Chọn environment/service;
3. Nhận diện panel bất thường;
4. Click link sang Loki;
5. Tìm trace tương ứng trong Tempo;
6. Quay lại dashboard cùng time range.

Một dashboard có các panels riêng lẻ chạy được nhưng link chain hỏng vẫn là regression workflow.

## 24. Performance regression checklist

| ID | Chỉ số | So sánh |
|---|---|---|
| P-01 | Dashboard ready p50/p95 | Before/after |
| P-02 | Query duration p50/p95 | Per datasource |
| P-03 | Query errors/timeouts | Rate |
| P-04 | Series count | Per panel |
| P-05 | Data points/rows | Per panel |
| P-06 | Response bytes | Per query |
| P-07 | Backend CPU/memory | Same workload |
| P-08 | Active queries | Peak concurrency |
| P-09 | Grafana queue | If available |
| P-10 | Browser memory | Same viewport |
| P-11 | Transformation time | Large tables |
| P-12 | Refresh workload | Same interval |
| P-13 | Cache hit/miss | Same scenario |
| P-14 | Report/export duration | If used |
| P-15 | Incident peak | Multi-viewer test |

Ngưỡng cần do team đặt. Không lấy con số ví dụ trong bài làm mặc định của sản phẩm.

## 25. Security và permission regression checklist

- [ ] Viewer chỉ thấy folder/dashboard được phép.
- [ ] Datasource permissions giữ đúng.
- [ ] Tenant/org boundaries không bị nới.
- [ ] Service account scopes tối thiểu.
- [ ] SSO/session flow hoạt động.
- [ ] TLS/proxy trust đúng.
- [ ] Plugin signature/trust hợp lệ.
- [ ] External links không mang secret.
- [ ] Raw CSV không lộ hidden sensitive fields.
- [ ] Variables không được dùng thay authorization.
- [ ] Query Inspector evidence đã redact.
- [ ] Audit logs vẫn ghi sự kiện quan trọng.
- [ ] Export/download permissions đúng policy.

Một permission regression nghiêm trọng phải chặn rollout.

## 26. Canary, rollout và rollback

~~~mermaid
flowchart TD
    A["Backup + baseline"] --> B["Upgrade lab"]
    B --> C["Run full regression"]
    C --> D{"All critical checks pass?"}
    D -->|No| E["Fix or rollback lab"]
    D -->|Yes| F["Staging canary"]
    F --> G["Monitor errors / latency / access"]
    G --> H{"Stable window passed?"}
    H -->|No| I["Stop rollout and rollback"]
    H -->|Yes| J["Gradual production rollout"]
    J --> K["Post-deploy verification"]
~~~

### 26.1. Trước canary

- Backup/config snapshot;
- Source revision;
- Database backup theo upgrade procedure;
- Plugin package versions;
- Dashboard export;
- Rollback artifacts;
- Owners/on-call;
- Maintenance window;
- Success/failure thresholds.

### 26.2. Canary scope

Chọn dashboards đại diện cho các plugin/datasources và workflow quan trọng. Không chỉ chọn dashboard đơn giản nhất.

### 26.3. Theo dõi

- Plugin load errors;
- Dashboard import/provisioning failures;
- Query errors/timeouts;
- Latency;
- Data freshness;
- RBAC/tenant access;
- Alert evaluation;
- User reports;
- CSV/export workflow nếu quan trọng.

### 26.4. Rollback không phải chỉ hạ binary

Database migrations, plugin data, dashboard schema upgrades hoặc API state có thể không tương thích ngược. Làm theo upgrade/rollback procedure của Grafana và backend version thực. Nếu không thể downgrade an toàn, cần backup/restore hoặc forward-fix plan đã kiểm chứng.

### 26.5. Không rollback mù quáng

Nếu backend schema đã chuyển và không còn hỗ trợ bản cũ, rollback Grafana có thể làm tình hình tệ hơn. Xác định thứ tự rollback từng thành phần và compatibility window trước khi release.

## 27. Post-deploy verification

Sau rollout, thực hiện:

1. Kiểm tra Grafana health và plugin load state;
2. Kiểm tra dashboard UID/folder;
3. Mở Tier 0 dashboards với Viewer;
4. Chạy representative PromQL/LogQL/TraceQL;
5. Đổi variables và time range;
6. Kiểm tra transformations và field formatting;
7. Mở data links/annotations;
8. Kiểm tra alert rules riêng;
9. Đo query latency/error rate;
10. Kiểm tra export CSV nếu workflow sử dụng;
11. Xác minh provisioning không revert/duplicate;
12. Ghi evidence và quyết định đóng change.

### 27.1. Quan sát trong một cửa sổ đủ dài

Không đóng change ngay sau một lần dashboard load. Quan sát qua ít nhất một số chu kỳ refresh và một lần thay đổi variable/time range. Đối với reporting/alert schedules, quan sát theo lịch liên quan.

### 27.2. User feedback

Thu thập phản hồi từ người trực về hành trình thực tế, đặc biệt nếu dashboard có layout/labels thay đổi.

## 28. Case study: plugin nâng cấp làm panel có dữ liệu nhưng unit sai

### 28.1. Hiện tượng

Sau khi nâng visualization plugin, panel latency vẫn hiển thị đường time series nhưng giá trị tăng khoảng 1.000 lần. Không có query error.

### 28.2. Giả thuyết

- Plugin đổi field unit/default;
- Datasource đổi field metadata;
- Override không còn match field name;
- Raw query chuyển seconds nhưng panel vẫn diễn giải milliseconds;
- Transformation tạo field mới không có unit.

### 28.3. Điều tra

1. So Query Inspector response trước/sau.
2. So raw numeric values.
3. So field name/type/unit.
4. Kiểm tra panel options và overrides.
5. Kiểm tra plugin migration notes.
6. Đối chiếu một known time window.
7. Kiểm tra CSV export và downstream consumers.

### 28.4. Khắc phục

Sửa unit/override có review, xác minh raw query semantics và bổ sung regression test. Không nhân/chia query chỉ để làm panel trông giống cũ nếu backend data contract đã thay đổi.

## 29. Case study: Grafana upgrade làm provisioning tạo dashboard duplicate

### 29.1. Hiện tượng

Sau upgrade provider/IaC, mỗi lần deploy tạo thêm dashboard có title giống nhau nhưng UID khác.

### 29.2. Nguyên nhân có thể

- UID không được giữ trong generated model;
- Import path không dùng UID ổn định;
- API envelope/resource identity khác;
- Provider đổi behavior import/state;
- Folder/organization mapping đổi;
- Một pipeline dùng resource API, pipeline khác dùng legacy API.

### 29.3. Điều tra

- Diff source artifacts;
- Ghi UID trước/sau;
- So provider/API versions;
- Kiểm tra state/import mapping;
- Kiểm tra dashboard ownership;
- Xác định có nhiều source of truth không.

### 29.4. Khắc phục

Pin UID, chuẩn hóa một deployment path cho cùng dashboard, import state nếu cần theo provider contract và test idempotency hai lần trong lab. Không xóa dashboards production trùng tên trước khi xác minh ownership.

## 30. Case study: datasource upgrade làm variable rỗng

### 30.1. Hiện tượng

Dashboard vẫn mở, nhưng service variable không còn options sau khi nâng datasource plugin. Các repeated panels biến mất và query không trả dữ liệu.

### 30.2. Nguyên nhân có thể

- Variable query syntax hoặc editor model đổi;
- Plugin đổi label discovery API;
- Backend label name đổi;
- Datasource UID/permissions sai;
- Regex/multi-value interpolation khác;
- Time range hoặc refresh mode không phù hợp.

### 30.3. Điều tra

- Kiểm tra Query Inspector cho variable;
- Thử query trong Explore;
- Kiểm tra labels trực tiếp ở datasource;
- So plugin version/release notes;
- Kiểm tra Viewer datasource permission;
- So query interpolation sau chọn value.

### 30.4. Khắc phục

Sửa variable query theo plugin/backend contract, kiểm tra All/multi-value và thêm regression test cho options count và repeated panel count.

## 31. Lab: rà soát một thay đổi plugin hoặc phiên bản

### 31.1. Điều kiện

- Grafana lab/staging;
- Một dashboard đại diện có Prometheus panel, variable, transformation và link;
- Plugin/datasource target version được cung cấp hoặc mô phỏng;
- Có quyền export dashboard và Query Inspector;
- Không upgrade production trong lab;
- Có backup và source revision.

Nếu không có plugin target thật, thực hiện phần inventory/test design và ghi BLOCKED cho compatibility execution; không giả lập PASS.

### 31.2. Bước A — Chọn change

Ví dụ nâng Prometheus datasource plugin từ version hiện tại lên version target đã xác định. Ghi change ID, owner, reason, versions và release notes.

### 31.3. Bước B — Chụp baseline

Lưu:

- Grafana build;
- Plugin ID/version;
- Datasource UID;
- Dashboard UID/revision;
- Query model;
- Query Inspector request/response;
- Variable options;
- Panel screenshots;
- CSV sample;
- Query latency/error;
- Viewer access result.

### 31.4. Bước C — Lập dependency graph

Ghi dashboard nào dùng plugin, panels nào dùng datasource, variable nào dùng label APIs, data links nào dựa vào field names. Đánh dấu Tier 0/1/2.

### 31.5. Bước D — Đọc compatibility evidence

Đọc plugin manifest, release notes và Grafana version compatibility cho đúng build. Ghi feature/API changes và migration notes. Nếu không có evidence, đánh dấu BLOCKED.

### 31.6. Bước E — Upgrade trong lab

Cài version target theo quy trình quản trị lab. Kiểm tra plugin load/signature và datasource health trước khi mở dashboard.

### 31.7. Bước F — Structural checks

- Dashboard import;
- UID/folder;
- Panel inventory;
- Query model;
- Variables;
- Transformations;
- Field configs;
- Links;
- Provisioning/idempotency.

### 31.8. Bước G — Functional/data checks

Mở dashboard bằng Viewer. Chạy queries; chọn variable; thay time range; kiểm tra expected values/units/labels; mở Loki/Tempo links; xem annotations.

### 31.9. Bước H — Performance/security checks

Đo p50/p95 query duration, response points/bytes, browser render, query errors. Test Viewer/Editor, datasource permission và tenant boundary.

### 31.10. Bước I — Canary decision

Điền ma trận:

| Hạng mục | Kết quả | Evidence |
|---|---|---|
| Plugin load | PASS/FAIL/BLOCKED | |
| Grafana compatibility | PASS/FAIL/BLOCKED | |
| Dashboard import | PASS/FAIL/BLOCKED | |
| UID/folder | PASS/FAIL/BLOCKED | |
| Query correctness | PASS/FAIL/BLOCKED | |
| Variables/repeat | PASS/FAIL/BLOCKED | |
| Transformations | PASS/FAIL/BLOCKED | |
| Visual/layout | PASS/FAIL/BLOCKED | |
| Links/annotations | PASS/FAIL/BLOCKED | |
| Viewer/RBAC | PASS/FAIL/BLOCKED | |
| Performance | PASS/FAIL/BLOCKED | |
| CSV/export | PASS/FAIL/BLOCKED | |
| Rollback | PASS/FAIL/BLOCKED | |

### 31.11. Bước J — Rollback rehearsal

Quay về artifact/plugin version trước theo quy trình lab. Xác minh dashboard, UID, datasource và permissions. Ghi giới hạn nếu database/backend migration không hỗ trợ downgrade trực tiếp.

### 31.12. Bước K — Change report

Ghi:

- What changed;
- What stayed compatible;
- What migrated;
- Tests passed/failed/blocked;
- Performance delta;
- Security findings;
- Known limitations;
- Canary decision;
- Rollback owner/path.

## 32. Ma trận nghiệm thu tổng hợp

| ID | Nhóm | PASS khi |
|---|---|---|
| R-01 | Change record | Component/from/to/owner rõ |
| R-02 | Baseline | Versions/artifacts được lưu |
| R-03 | Dependency graph | Blast radius được lập |
| R-04 | Compatibility | Có evidence version matrix |
| R-05 | Schema | Model/API đúng |
| R-06 | Migration | UID/fields/layout không mất ngoài ý |
| R-07 | Plugin | Plugin load và signature hợp lệ |
| R-08 | Query model | Requests serialize đúng |
| R-09 | Datasource | UID/type/permissions đúng |
| R-10 | Backend | Query/API/data contract tương thích |
| R-11 | Variables | Options/interpolation đúng |
| R-12 | Repeats | Instance count đúng |
| R-13 | Transformations | Frame schema/joins đúng |
| R-14 | Visualization | Units/options/render đúng |
| R-15 | Links | Dashboard/data links đúng |
| R-16 | Annotations | Markers đúng |
| R-17 | Alerting | Evaluation/state/routing đúng |
| R-18 | Provisioning | Idempotency/source of truth đúng |
| R-19 | API | Endpoint/payload/concurrency đúng |
| R-20 | Data correctness | Invariants/tolerance đạt |
| R-21 | Visual | Layout và interactions đạt |
| R-22 | Performance | Latency/error/resource trong budget |
| R-23 | Security | RBAC/tenant/export an toàn |
| R-24 | Canary | Theo dõi đủ và đạt thresholds |
| R-25 | Rollback | Có thể khôi phục theo procedure |

## 33. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ kiểm tra dashboard import | Query/render có thể hỏng | Full functional regression |
| Nâng mọi thứ cùng lúc | Khó tìm nguyên nhân | Tách change hoặc matrix tương tác |
| Tin plugin cài được là tương thích | Runtime/API có thể lỗi | Manifest + tests |
| Chỉ diff JSON | Không phát hiện semantic changes | Data/visual tests |
| Nhầm schemaVersion với Grafana version | Migration sai | Tách version axes |
| Dùng một endpoint cho mọi dashboard model | Payload bị reject | Đúng API contract |
| Không lưu baseline | Không có điểm so | Export/config/evidence |
| Chỉ test Admin | Viewer bị từ chối | Role-based tests |
| Không test variable All | Repeat/cardinality bùng nổ | Peak selection |
| Bỏ qua CSV export | Downstream workflow hỏng | Export regression |
| Bỏ alert rules | Monitoring mất tín hiệu | Alert regression riêng |
| Không kiểm tra tenant | Lộ dữ liệu | Isolation tests |
| Bỏ qua data frame changes | Transformations sai | Frame/field tests |
| Chấp nhận rounding/unit đổi | Metric sai nghĩa | Numeric invariants |
| Xóa dashboard duplicate vội | Mất owner data | UID/ownership review |
| Rollback chỉ hạ binary | DB/schema không tương thích | Tested rollback procedure |
| Không theo dõi sau deploy | Lỗi muộn không phát hiện | Post-deploy window |
| Sửa golden tests để pass | Che regression | Review expected changes |
| Dùng screenshot làm bằng chứng duy nhất | Không chứng minh query/permission | Multi-layer evidence |

## 34. Bài tập tự đánh giá

### Bài A — Phân loại thay đổi

Nâng Grafana core, Prometheus plugin và Prometheus backend cùng release. Liệt kê ba change records và các dependency cần test.

### Bài B — Schema

Một Classic dashboard có schemaVersion 39. Có thể kết luận server đang chạy Grafana 39 hoặc Dashboard Schema V2 không? Giải thích.

### Bài C — Plugin

Plugin load thành công nhưng query model có field mới. Nêu cách kiểm tra dashboard cũ có được migrate đúng.

### Bài D — Datasource

Service variable rỗng sau upgrade. Liệt kê ít nhất năm nguyên nhân có thể và bằng chứng phân biệt.

### Bài E — Data frames

Một transformation Join không còn match sau plugin upgrade. Cần so field names/types/keys nào?

### Bài F — API

Pipeline gửi resource-style dashboard vào legacy endpoint. Vì sao có thể thất bại? Nêu artifacts cần kiểm tra.

### Bài G — UID

Sau upgrade IaC, dashboards duplicate. Nêu cách xác định source of truth và khôi phục idempotency.

### Bài H — Semantics

Panel latency tăng 1.000 lần nhưng query raw giống trước. Điều tra unit/field override/plugin options ra sao?

### Bài I — RBAC

Admin test pass, Viewer không xem được datasource. Vì sao không thể coi release đã đạt?

### Bài J — Performance

Query count giảm nhưng p95 latency tăng. Nêu ít nhất bốn nguyên nhân có thể.

### Bài K — Alerting

Panels hiển thị bình thường nhưng alert state không đổi. Vì sao phải test alert evaluation riêng?

### Bài L — Canary

Đề xuất canary scope cho plugin được dùng ở 40 dashboards, trong đó 3 dashboards Tier 0.

### Bài M — Rollback

Grafana upgrade đã migration database. Nêu các câu hỏi cần trả lời trước khi downgrade binary.

### Bài N — Golden data

Thiết kế expected values/tolerance cho RPS, error ratio và p95 trong một absolute time window.

### Bài O — Change closure

Liệt kê bằng chứng cần có trước khi đóng change: versions, diff, tests, performance, RBAC, canary và rollback.

## 35. Checklist trước khi đóng change

- [ ] Change ID, owner, reason và from/to versions rõ.
- [ ] Đã inventory Grafana, plugins, datasources, backends, APIs và tooling.
- [ ] Đã lưu dashboard/source revision và config baseline.
- [ ] Đã lập dependency graph/blast radius.
- [ ] Đã phân Tier dashboard.
- [ ] Đã đọc release notes/upgrade notes đúng version.
- [ ] Compatibility matrix có evidence.
- [ ] Schema model/API representation được xác định đúng.
- [ ] UID/folder/organization mapping được kiểm tra.
- [ ] Plugin ID/version/signature/dependencies được xác minh.
- [ ] Datasource query models được kiểm tra.
- [ ] Backend metric/log/trace contracts được đối chiếu.
- [ ] Variables/cascade/All được kiểm tra.
- [ ] Repeated panels/rows được kiểm tra.
- [ ] Transformations/data frames được so.
- [ ] Units/decimals/thresholds/value mappings đúng.
- [ ] Layout/rows/tabs/responsive đúng.
- [ ] Dashboard/data links và annotations đúng.
- [ ] Alert rules được kiểm tra riêng.
- [ ] API/provisioning/IaC idempotency đạt.
- [ ] Query correctness và golden window đạt.
- [ ] Visual/interaction regression đạt.
- [ ] Performance p50/p95 và backend resource trong budget.
- [ ] Viewer/Editor/RBAC/tenant isolation đạt.
- [ ] CSV/export/privacy được kiểm tra nếu workflow dùng.
- [ ] Canary hoàn tất theo success thresholds.
- [ ] Post-deploy window không có regression trọng yếu.
- [ ] Rollback procedure đã được xác minh.
- [ ] Known limitations và BLOCKED tests được ghi.
- [ ] Owner chấp nhận evidence và quyết định đóng change.

## 36. Ghi nhớ

**Thay đổi schema, plugin hoặc phiên bản phải được đánh giá như thay đổi hợp đồng giữa nhiều lớp.** Grafana có thể import dashboard nhưng plugin không hiểu query model; query có thể chạy nhưng backend labels đổi; panel có thể hiển thị nhưng unit/aggregation sai; Viewer có thể mất datasource access; provisioning có thể tạo duplicate hoặc ghi đè source of truth.

Bắt đầu bằng change record, version inventory và baseline có thể tái hiện. Lập dependency graph để hiểu blast radius, kiểm tra release notes/schema/API/plugin contracts đúng version, rồi chạy static, functional, data, visual, performance và security regression. Với dashboards quan trọng, dùng canary và theo dõi sau deploy. Rollback phải tính cả database/schema/plugin/backend compatibility, không chỉ đổi lại binary.

Một change chỉ được đóng khi có bằng chứng rằng dashboard vẫn trả lời đúng câu hỏi vận hành, hiển thị đúng dữ liệu, giữ quyền truy cập và đáp ứng performance budget. **Import success là điểm bắt đầu của kiểm thử, không phải kết luận nghiệm thu.**
