# Phân biệt mô hình Classic với schema v2 theo phiên bản

> **Chương:** Dashboard bằng mã  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Bối cảnh:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Bài học hướng dẫn phân biệt cấu trúc dashboard Classic với mô hình Dashboard Schema V2, lựa chọn định dạng phù hợp phiên bản và triển khai dashboards-as-code an toàn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao một dashboard JSON có thể hợp lệ trong một phiên bản Grafana nhưng không được một API, công cụ provisioning hoặc bản Grafana khác chấp nhận.
2. Nhận diện cấu trúc **Classic dashboard model** từ các trường như uid, title, schemaVersion, panels, gridPos, targets, templating và time.
3. Mô tả tư tưởng của **Dashboard Schema V2**: tách cấu trúc nội dung, phần tử, dữ liệu/truy vấn và bố cục thành các đối tượng có loại rõ ràng.
4. Phân biệt dashboard data model, API resource wrapper, endpoint, file provisioning provider, schemaVersion và dashboard revision.
5. Giải thích vì sao tăng số schemaVersion trong Classic không chuyển dashboard thành Schema V2.
6. So sánh cách lưu panel, visualization, query, data source, layout, variables, annotations và links giữa hai mô hình.
7. Xác định điều kiện phiên bản Grafana, feature availability, API, plugin và tooling trước khi tạo hoặc chuyển đổi dashboard.
8. Phân biệt yêu cầu của Classic Dashboard HTTP API với các API tài nguyên mới khi môi trường thực hỗ trợ.
9. Đánh giá rủi ro chuyển đổi từ Classic sang V2 hoặc ngược lại, nhất là rows, tabs, layout, library panels, transformations và plugin options.
10. Giữ dashboard UID và định danh datasource/links nhất quán khi thay định dạng nhưng vẫn là cùng dashboard logic.
11. Tổ chức repository, code review, validation, test và rollback cho dashboards-as-code.
12. Làm bài lab phân loại, đối chiếu, triển khai thử và đánh giá khả năng tương thích giữa hai mô hình.

**Câu hỏi trọng tâm:** “File dashboard này thuộc mô hình nào, con đường nạp vào Grafana nào có hỗ trợ nó, và những gì có thể bị thay đổi về nội dung hoặc hành vi khi chuyển mô hình?”

## 2. Vì sao người quản lý dashboard bằng mã phải hiểu hai mô hình?

Dashboard không chỉ được chỉnh trong UI. Nhiều nhóm đưa dashboard vào Git, sinh JSON từ code, nhập qua HTTP API hoặc provision qua file. Cấu trúc dữ liệu được công cụ tạo ra và giao diện Grafana chấp nhận vì thế trở thành một hợp đồng kỹ thuật.

Trong hệ sinh thái Grafana tồn tại mô hình **Classic** đã được sử dụng rộng rãi từ lâu và một hướng mô hình **Dashboard Schema V2** có cấu trúc khác. Sự hiện diện, mức ổn định và con đường nhập/xuất V2 thay đổi theo phiên bản, cấu hình, edition, API và các công cụ quản trị.

Một tình huống dễ gặp:

- Nhóm A xuất dashboard Classic từ một Grafana đã vận hành lâu.
- Nhóm B sử dụng công cụ sinh dashboard theo V2 vì muốn khai thác layout hoặc resource APIs mới.
- Pipeline triển khai vẫn gửi mọi file vào một endpoint hoặc file provider được cấu hình theo cách cũ.
- File JSON đều parse được, nhưng server từ chối một định dạng, hoặc conversion làm mất chức năng.
- Người trực mở dashboard mới thấy thiếu panel, No data hoặc link sai.

**JSON hợp lệ về cú pháp chưa đủ.** Cần xác nhận định dạng, version, endpoint và semantics.

### 2.1. Bốn lớp không được gộp lại

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Dashboard data model | Những trường nào mô tả dashboard? | Classic panels/targets hoặc V2 elements/layout |
| API representation | API bọc data model như thế nào? | Dashboard payload hoặc resource có metadata/spec |
| Transport/deployment | File đến Grafana bằng cách nào? | UI import, HTTP API, resource API, provisioning |
| Runtime capability | Grafana/plugin thực thi tính năng gì? | Visualization, variable, transformation, layout |

Một V2 spec có cấu trúc đúng không có nghĩa mọi API legacy nhận trực tiếp V2 spec. Một Classic dashboard mở được trong UI không có nghĩa exporter hiện tại tự tạo V2 file.

### 2.2. Hai mô hình giải quyết cùng nhiệm vụ

Cả Classic và V2 đều hướng tới mô tả:

- Dashboard title, tags, description;
- Time range và refresh;
- Variables, annotations, links;
- Panels và các kiểu visualization;
- Data queries tới Prometheus, Loki, Tempo;
- Options, field configurations và transformations;
- Layout và các nhóm nội dung.

Điểm khác nằm ở **tổ chức dữ liệu** và **cách các thành phần được định danh/kết nối**, không phải hai loại metrics khác nhau.

## 3. Từ điển thuật ngữ để tránh nhầm version

| Thuật ngữ | Ý nghĩa | Không đồng nghĩa với |
|---|---|---|
| **Classic dashboard model** | Cấu trúc JSON dashboard truyền thống, thường có panels và gridPos | Phiên bản Grafana cụ thể |
| **Dashboard Schema V2** | Mô hình mô tả dashboard dạng các đối tượng cấu trúc mới | Giá trị schemaVersion=2 |
| **schemaVersion** | Trường số mô tả phiên bản cấu trúc Classic được Grafana dùng để migration | Dashboard Schema V2 |
| **version** trong Classic | Revision của nội dung dashboard tại server | Version Grafana hoặc Schema V2 |
| **Grafana server version** | Build sản phẩm đang chạy | schemaVersion của một dashboard |
| **Datasource plugin version** | Phiên bản plugin/query editor tương ứng | Version Prometheus/Loki/Tempo backend |
| **API version** | Phiên bản endpoint hoặc loại tài nguyên mà API hỗ trợ | Dashboard content revision |
| **resource apiVersion** | Giá trị chỉ loại/phiên bản resource khi dùng API dạng tài nguyên | schemaVersion Classic |
| **Dashboard UID** | Định danh lâu dài của cùng dashboard logic | Numeric database ID hoặc panel ID |
| **JSON schema/contract** | Các field/kiểu cấu trúc có thể xác thực | Chất lượng dữ liệu đang hiển thị |

### 3.1. Minh họa hai giá trị thường bị đồng nhất sai

~~~text
Classic dashboard:
  "schemaVersion": 39

Resource-style representation có thể gặp khi server hỗ trợ:
  "apiVersion": "dashboard.grafana.app/<supported-version>"
~~~

Hai giá trị mô tả **hai trục khác nhau**. Số 39 không cho biết dashboard “ở phiên bản V39 của sản phẩm”; chuỗi resource apiVersion không phải cách thay đổi trường schemaVersion trong Classic.

### 3.2. Không chốt minimum version khi chưa xác minh

Tính năng Schema V2 có thể được giới thiệu, hoàn thiện, thử nghiệm hoặc thay đổi đường API theo từng Grafana release. Môi trường có thể còn bị ảnh hưởng bởi feature flags, Cloud rollout, plugin support, permissions và việc công cụ IaC có hỗ trợ hay không.

Bài học không gán một minimum version cố định áp dụng mọi triển khai. Hãy ghi số build, mở tài liệu/release notes **đúng phiên bản đang chạy**, kiểm tra feature thực và thực hiện smoke test trên endpoint đã chọn.

## 4. Hình dung cấu trúc Classic dashboard

Classic là định dạng quen thuộc ở nhiều dashboard JSON được xuất từ Grafana truyền thống. Nó thường giữ panels như một danh sách và nhúng nhiều cấu hình visualization, query và vị trí trực tiếp trong mỗi panel.

~~~mermaid
flowchart TD
    A["Classic Dashboard JSON"] --> B["uid / title / schemaVersion / version"]
    A --> C["time / refresh / timezone"]
    A --> D["templating.list / annotations.list / links"]
    A --> E["panels array"]
    E --> F["panel id / type / title"]
    E --> G["targets / datasource"]
    E --> H["gridPos / options / fieldConfig"]
    E --> I["transformations / links"]
~~~

### 4.1. JSON Classic rút gọn

~~~json
{
  "id": null,
  "uid": "checkout-overview",
  "title": "Checkout - Overview",
  "schemaVersion": 39,
  "version": 1,
  "tags": ["checkout", "observability"],
  "timezone": "browser",
  "refresh": "30s",
  "time": {
    "from": "now-6h",
    "to": "now"
  },
  "templating": {
    "list": []
  },
  "annotations": {
    "list": []
  },
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "Checkout RPS",
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 0
      },
      "datasource": {
        "type": "prometheus",
        "uid": "prom-prod"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_requests_total{service=\"checkout\"}[5m]))"
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "reqps"
        },
        "overrides": []
      },
      "options": {}
    }
  ]
}
~~~

Đây là **một ví dụ cấu trúc Classic**, không cam kết là payload đầy đủ để import vào mọi phiên bản. Một bản export thực có thể chứa nhiều trường hơn, phiên bản schemaVersion khác, metadata của plugin và cấu hình datasource/visualization thay đổi theo build.

### 4.2. Các trường nhận diện

- uid: định danh dashboard logic.
- id: numeric ID nội bộ, thường null khi tạo mới qua luồng phù hợp.
- title: tên hiển thị.
- schemaVersion: version của cấu trúc Classic để Grafana quản lý migration.
- version: revision dashboard, không phải version Grafana.
- panels: danh sách panels.
- panels[].id: numeric panel ID bên trong dashboard.
- panels[].type: loại visualization.
- panels[].targets: queries hoặc query targets.
- panels[].gridPos: vị trí và kích thước panel.
- templating.list: dashboard variables.

### 4.3. Không suy một dashboard chỉ có các trường này

Grafana có thêm hoặc thay đổi các fields theo schema/plugin/feature. Vì vậy cần lấy JSON từ đúng Grafana build hoặc công cụ sinh có phiên bản được pin, thay vì dựng file giả định chỉ từ ví dụ tối giản.

## 5. Panels và bố cục trong Classic

### 5.1. Vị trí gắn trực tiếp vào panel

Trong Classic, panel thường có gridPos:

~~~json
{
  "id": 7,
  "type": "timeseries",
  "title": "Checkout error ratio",
  "gridPos": {
    "x": 12,
    "y": 0,
    "w": 12,
    "h": 8
  }
}
~~~

Các trường x/y/w/h diễn tả vị trí trong grid. Kích thước hợp lệ và cách tính responsive phụ thuộc layout system và version.

### 5.2. Panel ID thường là số

Panel ID khác dashboard UID. Một link tới panel 7 có thể bị hỏng nếu quá trình tái tạo dashboard làm panel nhận ID mới, dù dashboard UID vẫn giữ.

### 5.3. Rows và group

Một số dashboard Classic có panel type row, collapsed state hoặc các panels nested tùy schema/version. Không chuyển toàn bộ panel list thành các phần tử cùng cấp khi chưa xem cấu trúc row; có thể mất nhóm nội dung, trạng thái đóng/mở và thứ tự hiển thị.

### 5.4. Library panels

Classic có thể chứa references tới library panels hoặc metadata liên quan. Không biến library element thành panel thường một cách vô ý khi chuyển đổi. Shared library panel có vòng đời, quyền và consumer list riêng.

### 5.5. Repeated panels

Một panel lặp theo variable có thể được Grafana nhân bản ở runtime. Khi export hoặc migrate, cần phân biệt định nghĩa panel nguồn với các instances được render. Không ghi bản sao runtime như panels độc lập nếu ý nghĩa ban đầu là repeat template.

## 6. Queries và datasource trong Classic

Một panel Classic thường chứa:

- datasource với type và UID;
- targets với refId A, B, C;
- query expression theo plugin;
- options như instant/range, legend, format, interval;
- transformations ở panel level.

### 6.1. Prometheus example

~~~json
{
  "datasource": {
    "type": "prometheus",
    "uid": "prom-prod"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "sum by (service) (rate(http_requests_total[5m]))",
      "legendFormat": "{{service}}"
    }
  ]
}
~~~

Ví dụ chỉ mô tả query/datasource liên quan; không là panel đầy đủ.

### 6.2. Loki và Tempo vẫn là plugin-specific

Prometheus target có thể có expr PromQL; Loki target có LogQL; Tempo có query model của trace plugin. **Cùng là Classic không có nghĩa targets của mọi datasource có schema y hệt nhau.**

Khi xuất từ Grafana hoặc sinh từ code, cần kiểm tra:

- Datasource UID hiện hữu;
- Plugin ID và backend;
- Query language và field names;
- Query mode instant/range;
- Time range;
- Tenant/authorization;
- Variables nội suy;
- Data links và trace fields.

### 6.3. Query thành công chưa chứng minh dashboard đúng

Một query metric có thể trả dữ liệu nhưng grouping hoặc unit không đúng câu hỏi. Dashboard-as-code cần có kiểm thử semantics, không chỉ import được JSON.

## 7. Variables, annotations và time range trong Classic

### 7.1. Variables

Classic thường dùng templating.list để khai báo biến:

~~~json
{
  "templating": {
    "list": [
      {
        "name": "service",
        "label": "Service",
        "type": "query",
        "datasource": {
          "type": "prometheus",
          "uid": "prom-prod"
        },
        "query": "label_values(http_requests_total, service)",
        "multi": false,
        "includeAll": false
      }
    ]
  }
}
~~~

Cấu trúc query variable có thể khác giữa plugin và phiên bản; ví dụ này minh họa ý tưởng, không đảm bảo được chấp nhận nguyên văn trong mọi UI/import.

### 7.2. Time settings

Trường time thường có from/to, còn refresh/timezone có thể ở dashboard-level. Khi migrate cần bảo toàn:

- Relative hay absolute range;
- Refresh interval;
- Timezone;
- Week/fiscal settings nếu dùng;
- Time picker options;
- Default range và policy về freshness.

### 7.3. Annotations và dashboard links

Annotations và links có thể có cấu hình riêng ở dashboard-level. Khi đổi model, không chỉ kiểm tra panels mà còn:

- Deployment markers;
- Alert annotations;
- Dashboard links;
- External runbook links;
- Data links trong panels;
- URL parameters cho variables.

Một dashboard mở đúng nhưng mất link tới Loki/Tempo có thể làm giảm đáng kể giá trị điều tra sự cố.

## 8. Ý tưởng chính của Dashboard Schema V2

Dashboard Schema V2 hướng tới cấu trúc dashboard theo **những đối tượng có kiểu rõ ràng**, tách phần mô tả visual/content khỏi layout và biểu diễn data/query theo mô hình cấu trúc hơn.

Một cách nhìn khái niệm:

~~~mermaid
flowchart TD
    A["Dashboard V2 spec"] --> B["Identity, title, description"]
    A --> C["elements"]
    A --> D["layout"]
    A --> E["variables"]
    A --> F["timeSettings / annotations / links"]
    C --> G["Panel / LibraryPanel / element kinds"]
    G --> H["Visualization specification"]
    G --> I["Data / query group"]
    D --> J["Grid / rows / tabs / auto layout khi hỗ trợ"]
~~~

Các tên object và các kiểu layout thực tế cần tra đúng schema và phiên bản. Sơ đồ này diễn tả **cách phân chia trách nhiệm**, không phải bản hợp đồng JSON cuối cùng.

### 8.1. Tách phần tử và vị trí

Điểm khác dễ thấy so với Classic là V2 có thể đặt các phần tử trong elements và mô tả vị trí/cấu trúc trong layout thay vì đặt gridPos trực tiếp ở mỗi panel như mô hình cũ.

Điều này tạo nền tảng cho nhiều kiểu layout và tổ chức dashboard theo cấu trúc khác nhau khi tính năng được server hỗ trợ.

### 8.2. Các đối tượng có kind/spec

V2 thường dùng mô hình kind và spec để diễn tả loại phần tử, cấu hình visualization, nhóm dữ liệu, query và layout. Cần hiểu đây là các khối cấu trúc có schema cụ thể.

Không được biến mọi object Classic thành một object kind/spec tùy ý rồi kỳ vọng Grafana chấp nhận. Cần converter/schema chính thức của **đúng version**.

### 8.3. Dashboard V2 là data model, không phải query language mới

Chuyển Classic sang V2 không tự:

- Đổi PromQL thành TraceQL;
- Sinh logs hoặc traces;
- Tạo exemplars;
- Thay Prometheus datasource;
- Chuẩn hóa labels service và service_name;
- Sửa lỗi p95 hay error ratio;
- Cấp quyền datasource cho Viewer.

V2 thay cách mô tả dashboard; correctness của telemetry vẫn phải được kiểm thử riêng.

## 9. Nhận diện một resource-style Dashboard V2

Ở một số API có mô hình tài nguyên, dashboard có thể được biểu diễn bằng wrapper với apiVersion, kind, metadata và spec. **Đừng đồng nhất wrapper này với một raw dashboard spec hoặc với format import Classic.**

### 9.1. Ví dụ hình dạng khái niệm

~~~json
{
  "apiVersion": "dashboard.grafana.app/<supported-version>",
  "kind": "Dashboard",
  "metadata": {
    "name": "checkout-overview"
  },
  "spec": {
    "title": "Checkout - Overview",
    "elements": {},
    "layout": {},
    "variables": [],
    "timeSettings": {}
  }
}
~~~

**Cảnh báo:** Đây là **sơ đồ JSON minh họa**, không phải payload có thể triển khai. Chuỗi <supported-version>, cấu trúc rỗng và nhiều field chưa đủ/không hợp lệ theo schema thực. Resource API group/version, metadata, dashboard UID mapping và nội dung spec phải lấy từ tài liệu/schema hoặc mẫu do server thực xuất ra.

### 9.2. API wrapper khác spec

Một công cụ có thể làm việc với:

- Toàn bộ resource object gồm apiVersion/kind/metadata/spec;
- Chỉ phần spec;
- Một payload update/create riêng của API;
- Một định dạng export đặc thù.

Không dùng một cấu trúc thay cho cấu trúc khác. Ví dụ một legacy API có thể chờ envelope dashboard/overwrite, còn resource endpoint có thể chờ resource metadata/spec.

### 9.3. Resource apiVersion không phải schemaVersion

Một resource có apiVersion diễn tả loại phiên bản API/representation. Không thêm trường Classic schemaVersion=2 vào V2 object để “kích hoạt V2”.

### 9.4. Cách kiểm tra shape nhanh

| Dấu hiệu | Cách diễn giải có khả năng |
|---|---|
| Root có panels array, templating.list, schemaVersion | Classic dashboard |
| Root có dashboard object và overwrite/folderUid | API envelope chứa dashboard, thường cần đọc tiếp dashboard |
| Root có apiVersion/kind/metadata/spec | Resource wrapper; cần xác định API group và spec |
| Spec có elements, layout, variables, timeSettings | Có dấu hiệu V2 data model |
| Có field schemaVersion bằng số lớn | Không đủ để kết luận Classic sẽ chạy ở mọi version |
| Có field apiVersion: 1 trong provisioning YAML | Cấu hình provider, **không phải** Dashboard Schema V2 |

Không phân loại chỉ dựa vào tên file .json, .yaml hoặc chữ v2 trong filename.

## 10. Elements và panel model trong V2

### 10.1. Elements là các đối tượng định danh

Mô hình V2 dùng các phần tử được mô tả riêng, thường có keys/IDs để layout tham chiếu tới. Mỗi element có loại và spec theo schema.

Điều này khác với Classic, nơi một panel thường vừa chứa visual/query vừa chứa gridPos.

### 10.2. Visualization configuration

Cấu hình visual của một panel vẫn có các khái niệm:

- Visualization plugin/type;
- Field units, min/max;
- Overrides theo field;
- Options như legend, tooltip, display mode;
- Thresholds và mappings;
- Transformations nếu schema/type có vị trí tương ứng.

Nhưng vị trí field cụ thể trong V2 không nhất thiết giống Classic fieldConfig/options ở panel root. Hãy dùng mẫu xuất đúng version hoặc schema definitions, không “nhét” Classic panel JSON vào V2 spec.

### 10.3. Query/data group

V2 có cách diễn đạt dữ liệu và query có cấu trúc, khác danh sách targets gắn trực tiếp vào panel Classic. Không giả định phép biến đổi này chỉ là đổi tên targets thành queries.

Cần giữ:

- refId A/B/C;
- Datasource type/UID;
- Query expression;
- Instant/range mode;
- Query interval/format;
- Hide hoặc visibility;
- Transformations;
- Error handling và data frame semantics.

### 10.4. Library element

Nếu V2 và bộ tính năng triển khai hỗ trợ library element references, cần kiểm tra key/UID và quyền. Không sao chép library panel thành panel độc lập khi chuyển model mà chưa có quyết định tách vòng đời.

## 11. Layout trong V2: lợi ích và rủi ro tương thích

Một khác biệt lớn là layout có thể được mô hình hóa riêng khỏi nội dung element.

### 11.1. Classic gridPos

~~~text
panels[0].gridPos = {x:0, y:0, w:12, h:8}
panels[1].gridPos = {x:12, y:0, w:12, h:8}
~~~

### 11.2. V2 layout mô tả cách tổ chức elements

~~~text
elements:
  rps-panel: ...
  errors-panel: ...

layout:
  type: grid-or-another-supported-layout
  items:
    - references: rps-panel
    - references: errors-panel
~~~

Đây là **pseudo-structure**, không phải YAML V2 hợp lệ để import. Tên trường và layout kinds thực tế phụ thuộc schema/version.

### 11.3. Rows, tabs và auto-layout

Một số tính năng bố cục linh hoạt có thể xuất hiện trong những phiên bản/mode hỗ trợ V2 hoặc dashboard mới. Hãy kiểm tra riêng khả năng:

- Grid layout;
- Rows/collapsible sections;
- Tabs;
- Auto grids;
- Repeated elements;
- Responsive layout;
- Library element references.

Không kết luận mọi triển khai Schema V2 đều hỗ trợ đầy đủ các tính năng trên, hoặc Classic không thể có rows.

### 11.4. Một phép chuyển đổi có thể mất dữ liệu bố cục

Nếu converter không hiểu một layout kind, dữ liệu có thể bị:

- Flatten thành grid;
- Mất trạng thái collapse;
- Mất tabs;
- Thay thứ tự visual;
- Làm panel IDs/links đổi;
- Mất cấu hình repeat;
- Rơi một số plugin-specific options.

Trước khi migrate, lập danh sách layout features được dùng và chụp/ghi expected layout trong lab.

## 12. Variables, annotations, links và timeSettings trong V2

### 12.1. Variables

V2 có cách biểu diễn variables theo schema của nó; không nên copy nguyên đối tượng templating.list Classic rồi thay tên container.

Cần giữ semantic contract:

- Variable name;
- Type;
- Query hoặc custom values;
- Datasource;
- Default/current values;
- Refresh behavior;
- Multi-value và Include All;
- URL parameters/data links;
- Dependency giữa variables.

### 12.2. Annotations

Các annotations phục vụ deploy, alert hoặc incident markers cần được giữ hoặc tái tạo theo V2 schema. Sau conversion, thử interval với một deployment event đã biết.

### 12.3. Dashboard links và data links

Một link dùng dashboard UID đích không được tự đổi UID khi chuyển mô hình của dashboard nguồn. Data links cần giữ field/label placeholders hoặc cách tương đương.

### 12.4. Time settings

V2 có khái niệm timeSettings thay vì sao chép toàn bộ Classic time/refresh/timezone theo vị trí cũ. Cần kiểm tra:

- Default relative range;
- Timezone;
- Refresh interval;
- Time picker constraints;
- Absolute URL range;
- Behavior khi report/export.

### 12.5. Không coi cùng tên field là tương đương

Trường có cùng tên nhưng nằm ở cấu trúc khác hoặc dùng schema khác có thể khác meaning. Cần kiểm chứng behavior sau import, không chỉ tìm tên bằng text search.

## 13. Bảng so sánh Classic và Schema V2

| Khía cạnh | Classic | Schema V2 |
|---|---|---|
| Cách tổ chức cơ bản | Dashboard với panels array | Dashboard spec với elements và layout theo schema |
| Khóa nhận diện panel | Numeric panel id thường gặp | Element identity/key theo model, kèm các ID nội bộ khi có |
| Vị trí panel | gridPos nằm ở panel | Layout tách khỏi element |
| Queries | targets trong panel | Dữ liệu/query group theo cấu trúc V2 |
| Visualization | type, fieldConfig, options trong panel | Visualization config theo spec/type |
| Variables | templating.list | Variables theo V2 schema |
| Thời gian | time, refresh, timezone | timeSettings và các trường tương ứng |
| Annotations/links | Dashboard fields và panel links | Các cấu trúc tương ứng theo V2 |
| Rows/tabs | Rows theo khả năng Classic | Layout kinds khác nhau nếu server hỗ trợ |
| API phổ biến | Classic dashboard HTTP API và UI import cũ | API/format có hỗ trợ V2 trong version cụ thể |
| File provisioning | Nhiều triển khai dùng Classic JSON | Phải kiểm tra provider/version trước khi dùng trực tiếp V2 |
| Tooling IaC | Nhiều công cụ hỗ trợ rộng | Phụ thuộc tool/provider/library version |
| Plugin options | Classic panel JSON schema | Cần plugin V2/adaptation tương ứng |
| Migration | Có thể được nâng schemaVersion Classic | Conversion là bước riêng với rủi ro |
| UID dashboard | Cần giữ ổn định | Cũng cần giữ logical UID/identity |
| Test | Query/layout/links/RBAC | Cũng test toàn bộ, thêm conversion/representation |

Bảng là so sánh khái niệm, không cam kết một tập endpoints hay feature availability cố định.

## 14. Ba loại “version” cần kiểm soát đồng thời

### 14.1. Grafana server version

Quyết định code và capabilities của dashboard engine, UI, API và plugin integration.

### 14.2. Classic schemaVersion

Chỉ mức schema của Classic dashboard. Khi Grafana nâng cấp, số schemaVersion trong một file xuất có thể thay đổi. Không lấy số này làm chứng minh server có hỗ trợ Dashboard Schema V2.

### 14.3. Resource apiVersion

Khi dùng API dạng tài nguyên, giá trị apiVersion thể hiện loại representation và mức API được server chấp nhận. Có thể có các nhãn alpha/beta/stable khác nhau theo quá trình phát triển; không đoán một endpoint cho mọi version.

### 14.4. Dashboard content version/revision

Một dashboard được save nhiều lần có thể tăng version mà không đổi UID hoặc model. Đây là cơ chế quản lý revision/concurrency, không phải bằng chứng V2 migration.

### 14.5. Plugin và backend versions

Prometheus, Loki, Tempo và visualization plugins có vòng đời riêng. Dashboard JSON schema có thể đúng nhưng:

- Query option chưa được plugin hỗ trợ;
- TraceQL feature không có ở Tempo version đang chạy;
- PromQL function hoặc native histogram semantics khác backend;
- Panel plugin không được cài;
- Transformations cần Grafana capability mới.

**Một ma trận tương thích tốt phải ghi nhiều phiên bản chứ không chỉ một con số.**

## 15. Quy trình xác minh capability theo phiên bản

Vì khả năng Schema V2 thay đổi theo release và deployment, tránh công thức “Grafana từ phiên bản X thì luôn hỗ trợ mọi V2 workflow” nếu không có evidence.

### 15.1. Thu thập inventory

| Lớp | Cần ghi |
|---|---|
| Grafana server | Full version, build, edition/deployment |
| Dashboard editor | Editor/mode đang dùng có xuất V2 hay Classic |
| Dashboard APIs | Endpoints và apiVersions được server công bố |
| File provisioning | Provider version và format được chấp nhận |
| UI import/export | Loại JSON đầu vào/đầu ra thực tế |
| Terraform/provider | Provider version và supported dashboard format |
| Jsonnet/Grafonnet/SDK | Library version và output model |
| Datasource plugins | Prometheus/Loki/Tempo plugin versions |
| Backend | Prometheus/Loki/Tempo versions |
| Visualization plugins | ID/version và support |
| Feature flags | Trạng thái được cấp/bật nếu liên quan |
| Role/RBAC | Quyền create/update/read/provision |

### 15.2. Một ma trận kiểm tra mẫu

| Năng lực | Môi trường A | Môi trường B | Hành động |
|---|---|---|---|
| Classic dashboard import | PASS/FAIL | PASS/FAIL | Xác minh UI/API |
| Classic file provisioning | PASS/FAIL | PASS/FAIL | Deploy một fixture lab |
| V2 editor/export | PASS/FAIL/BLOCKED | PASS/FAIL/BLOCKED | Kiểm tra feature |
| V2 resource endpoint | PASS/FAIL/BLOCKED | PASS/FAIL/BLOCKED | Kiểm tra API discovery/documentation |
| V2 file provisioning | PASS/FAIL/BLOCKED | PASS/FAIL/BLOCKED | Không suy đoán |
| Classic → V2 conversion | PASS/FAIL/BLOCKED | PASS/FAIL/BLOCKED | Test fidelity |
| V2 → Classic conversion | PASS/FAIL/BLOCKED | PASS/FAIL/BLOCKED | Đặc biệt layout mới |
| Panel plugin compatibility | PASS/FAIL | PASS/FAIL | Query + render |
| IaC tool V2 support | PASS/FAIL | PASS/FAIL | Đọc provider version contract |

Ghi bằng chứng từ server/feature/schema thực. Không dùng kết quả từ môi trường A để mặc định môi trường B giống hệt.

### 15.3. Kiểm tra trên lab, không đoán từ tên menu

Nếu Grafana có chức năng mới hoặc chế độ preview, UI có thể thay đổi theo rollout. Hãy dùng một dashboard fixture tối giản và thử export/import/round-trip đúng workflow được hỗ trợ, ghi lỗi nếu không có tính năng.

### 15.4. Quản lý mixed-version fleet

Khi tổ chức chạy nhiều Grafana instances khác phiên bản:

- Ghi lowest supported target;
- Không phát hành V2-only artifacts tới nơi chưa có V2 path;
- Tách build artifacts nếu thật sự cần hai formats;
- Có tests trên mỗi target;
- Pin generator/schema/provider versions;
- Không cho pipeline tự chuyển đổi vào production mà chưa review.

## 16. APIs: Classic endpoint và API tài nguyên

### 16.1. Classic Dashboard HTTP API

Các Grafana versions có thể cung cấp API truyền thống dạng:

~~~http
GET /api/dashboards/uid/checkout-overview
Authorization: Bearer <TOKEN>
~~~

Hoặc tạo/cập nhật bằng một endpoint thường dùng:

~~~http
POST /api/dashboards/db
Authorization: Bearer <TOKEN>
Content-Type: application/json
~~~

Payload của thao tác create/update truyền thống thường bao gồm envelope với dashboard và metadata như folderUid/overwrite:

~~~json
{
  "dashboard": {
    "id": null,
    "uid": "checkout-overview",
    "title": "Checkout - Overview",
    "schemaVersion": 39,
    "panels": []
  },
  "folderUid": "team-checkout",
  "overwrite": false,
  "message": "Update checkout overview"
}
~~~

Đây là payload **rút gọn minh họa** và có thể cần fields/version phù hợp với API thực tế. Token chỉ là placeholder, không đưa secret vào source.

### 16.2. API dạng tài nguyên

Ở các Grafana builds hỗ trợ resource-style APIs, một resource có thể được định danh bởi API group/version, namespace, kind, metadata và spec. Cách gửi/nhận V2 spec không nhất thiết giống endpoint truyền thống.

Cần kiểm tra:

1. API group/version được server công bố.
2. Endpoint create/read/update/delete được tài liệu hóa cho version đó.
3. Resource name và dashboard UID mapping.
4. Metadata như resourceVersion khi cần concurrency control.
5. Namespace/organization semantics.
6. RBAC/authorization.
7. Response và error codes.
8. Chính sách migration và version upgrade.

Không đưa một V2 resource object nguyên vẹn vào /api/dashboards/db chỉ vì cả hai đều là JSON.

### 16.3. Không suy API đường dẫn từ tên schema

Tên Dashboard Schema V2 không đảm bảo một đường URL cố định có chữ v2. Phải lấy endpoint thật từ API documentation/discovery của Grafana build đang chạy.

### 16.4. Chú ý concurrency

Legacy API thường có version/revision logic riêng. Resource APIs có thể dùng metadata/version tracking khác. Dùng điều kiện update/revision theo contract từng endpoint; không bật overwrite vô điều kiện khi gặp conflict.

## 17. File provisioning không tự biết mọi model

Provisioning file của Grafana là cơ chế đọc dashboard definitions từ một đường dẫn đã cấu hình. Định dạng dashboard mà provider chấp nhận và khả năng nhận V2 cần kiểm tra theo Grafana version.

### 17.1. Provider YAML là một lớp riêng

Ví dụ provider config:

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

Đây là mẫu minh họa provider cần xác minh với deployment thực tế. **apiVersion: 1 ở file provisioning không nói gì về Dashboard Schema V2.** Nó thuộc schema configuration của provider.

### 17.2. Hai nhóm files cần phân biệt

- Provider configuration mô tả nơi đọc và cách tổ chức.
- Dashboard definition mô tả chính dashboard.
  
Không đưa toàn bộ resource wrapper của một API mới vào folder dashboard rồi mặc định file provider cũ hiểu được.

### 17.3. Checklist trước khi provision V2

- Grafana target có hỗ trợ V2 không?
- File provider đó có hỗ trợ nhận V2 trực tiếp không?
- Có cần converter/export sang Classic không?
- Có hỗ trợ layout kind/element types không?
- UID mapping có giữ không?
- Datasource UID references có tồn tại không?
- Sau sync, UI có render đúng không?
- Khi đổi file hoặc xóa file, lifecycle behavior thế nào?

Nếu bất kỳ điểm bắt buộc nào chưa xác minh, ghi BLOCKED thay vì thử production.

### 17.4. UI edits và source of truth

Một dashboard được quản lý bằng file có thể bị đồng bộ ghi đè nội dung sửa từ UI. Điều này không riêng Classic hay V2. Chọn một source of truth và nêu rõ cách gửi thay đổi.

### 17.5. Xóa hoặc đổi format file có thể bị hiểu sai

Nếu thay một file Classic bằng file V2 không được provider hiểu, dashboard có thể lỗi hoặc biến mất theo behavior của provisioning/deletion. Trước migration cần backup và thử việc remove/rollback trong lab.

## 18. Tooling dashboards-as-code và định dạng đầu ra

Không phải mọi công cụ dashboards-as-code sinh cùng một model.

### 18.1. Những hướng phổ biến

- JSON Classic được export và lưu Git;
- Generators dùng Jsonnet/Grafonnet hoặc thư viện tương đương;
- Terraform/Pulumi hoặc IaC providers;
- Script tạo/sửa dashboards qua HTTP API;
- Resource APIs/CRDs khi phiên bản/hạ tầng hỗ trợ;
- UI editor kết hợp export/review;
- File provisioning từ một repository.

### 18.2. So sánh năng lực cần có ở công cụ

| Câu hỏi | Vì sao cần |
|---|---|
| Sinh Classic hay V2? | Quyết định target API/provisioning |
| Pin provider/library version? | Tránh output schema đổi bất ngờ |
| Có định danh ổn định cho elements? | Tránh links/panel identity đổi |
| Hỗ trợ target layout kind? | Tránh mất tabs/rows |
| Có round-trip converter? | Kiểm tra khả năng giữ nội dung |
| Có validation/schema generation? | Phát hiện invalid objects sớm |
| Quản lý datasource UID thế nào? | Tránh query nhầm môi trường |
| Quản lý secrets thế nào? | Không đưa credentials vào JSON |
| Hỗ trợ review diff dễ đọc? | Giảm thay đổi ngoài chủ đích |
| Có rollback không? | Khôi phục nhanh khi migration lỗi |

### 18.3. Không ép nâng format vì công cụ mới có V2

Một project vận hành ổn định bằng Classic có thể tiếp tục Classic nếu đáp ứng yêu cầu và target version hỗ trợ. Chỉ migrate khi có lợi ích rõ và hệ thống/test/owners sẵn sàng.

### 18.4. Không trộn output schema của các generators

Nếu một thư viện Jsonnet tạo Classic còn provider của một pipeline khác kỳ vọng resource V2, phải có bước chuyển đổi được định nghĩa và kiểm thử. Không nối hai artifacts theo cách text substitution.

## 19. Quy trình migration Classic → Schema V2

Chuyển đổi model là một dự án nhỏ, không phải đổi vài tên field.

~~~mermaid
flowchart TD
    A["Inventory Classic + target versions"] --> B["Export backup and pin revision"]
    B --> C["Check V2 capability + API path"]
    C --> D{"Supported?"}
    D -->|No| E["Keep Classic / BLOCKED"]
    D -->|Yes| F["Convert using supported path in lab"]
    F --> G["Validate schema and identities"]
    G --> H["Visual + query + link parity tests"]
    H --> I{"Parity accepted?"}
    I -->|No| J["Fix mapping or roll back"]
    I -->|Yes| K["Promote with versioned rollback"]
~~~

### 19.1. Bước 1 — Đánh dấu mục đích và owner

Ghi dashboard UID, audience, câu hỏi vận hành, datasource requirements và owners. Một dashboard có title giống nhưng mục đích khác không nên ghi đè chỉ vì UID trùng.

### 19.2. Bước 2 — Chụp baseline

Lưu nguồn Classic, commit SHA, Grafana/server versions, panel inventory, datasource UIDs, variables, links và screenshots đã redact.

### 19.3. Bước 3 — Kiểm tra capability V2

Xác nhận target supports:

- V2 spec;
- API/transport dự kiến;
- Plugin/panel types;
- Layout kinds đang dùng;
- File provisioning hoặc IaC provider nếu cần;
- Version pin và rollback.

### 19.4. Bước 4 — Dùng converter được hỗ trợ

Ưu tiên công cụ/export/migration path được công bố cho đúng version, thay vì script tự đổi tên panels thành elements. Nếu phải tự viết converter, cần schema-based tests và quy định các tính năng không chuyển được.

### 19.5. Bước 5 — Bảo toàn identity

Với cùng dashboard logic:

- Dashboard UID phải giữ;
- Panel links cần rà soát;
- Datasource UIDs phải được map đúng;
- Variable names phải giữ hoặc migrate;
- Library references cần kiểm tra;
- Query refIds/data flow phải giữ semantics.

### 19.6. Bước 6 — Test feature parity

Không chỉ so số panel. Một dashboard có cùng 8 panels vẫn có thể mất:

- Repeat logic;
- Transformations;
- Hidden query;
- Interval override;
- Legend/threshold;
- Annotation;
- Trace link;
- Row collapse;
- Layout/tab behavior.

### 19.7. Bước 7 — Promote có rollback

Deploy canary/staging, chạy regression. Nếu conversion làm mất hành vi quan trọng, rollback về Classic đã backup, không ép người trực sử dụng dashboard thiếu chức năng.

## 20. Mapping checklist giữa hai mô hình

| Hợp đồng | Classic thường ở | V2 cần xác minh tương ứng | Test |
|---|---|---|---|
| Dashboard identity | uid | Resource identity/UID mapping | Link dashboard cũ vẫn mở |
| Title/tags | title, tags | Spec metadata tương ứng | Search/menu |
| Time range | time, refresh, timezone | timeSettings | Range mặc định |
| Variables | templating.list | variables | Multi-value/All |
| Annotations | annotations.list | annotations | Marker hiển thị |
| Dashboard links | links | links | Navigation |
| Panel identity | panels[].id | Element identity/panel reference | Deep links |
| Panel visualization | type, options, fieldConfig | VizConfig hoặc equivalent | Rendering parity |
| Query | targets, datasource | Query/data model tương ứng | Query Inspector |
| Transformations | panel transformations | Data/element transformations | Result parity |
| Position | gridPos | layout | Visual order |
| Rows | row panels/collapsed | supported layout elements | Expand/collapse |
| Repeat | panel variable repeat | supported repeat semantics | Multiple values |
| Library panel | library references | library element reference | Shared changes |
| Panel data links | fieldConfig links/options | visualization/link equivalent | Loki/Tempo |
| Alert context | rule/panel annotations | dashboard/panel mapping | Alert link |
| Permissions | Folder/org/datasource bên ngoài file | Tương tự ngoài data model | Viewer access |

“V2 cần xác minh tương ứng” nghĩa là không khẳng định một đường JSON field cố định cho mọi V2 release.

## 21. Chuyển V2 → Classic có thể khó hơn chiều ngược

Một dashboard V2 có layout/tính năng mà mô hình Classic hoặc importer đích không biểu diễn tương đương. Khi cần downgrade hoặc chia sẻ cho Grafana cũ:

- Xác định các features chỉ có ở target version mới;
- Xem converter có hỗ trợ export Classic hay không;
- Liệt kê những phần sẽ bị flatten hoặc mất;
- Có thể phải thiết kế lại dashboard về grid/rows cũ;
- Bảo toàn metric query semantics;
- Không tự tin vào một export chưa được round-trip test;
- Test trên đúng phiên bản Grafana cũ.

### 21.1. Cẩn thận với tabs hoặc layout mới

Nếu dashboard V2 có tabs/auto layout mà bản Classic không hiểu, chuyển đổi có thể thay toàn bộ điều hướng. Đây không phải lỗi cosmetic: người vận hành có thể mất đường đi từ RED overview sang dependency drill-down.

### 21.2. Library panels và transformation order

Nếu một converter thay reference thành bản sao hoặc đổi thứ tự transforms, dữ liệu có thể bị group/join sai. Test giá trị và labels, không chỉ nhìn panel count.

### 21.3. Plugin mới trên server cũ

Kể cả chuyển được JSON shape, plugin visualization hoặc datasource query settings vẫn có thể không chạy ở target Grafana version.

## 22. UID, panel IDs và liên kết khi đổi schema

### 22.1. Dashboard UID là hợp đồng lâu dài

Giữ UID nếu vẫn là dashboard checkout-overview, bất kể Classic hay V2. Không sinh UID mới chỉ vì format thay đổi.

### 22.2. Panel deep links

Classic thường dùng numeric panel ID. V2 có element identity riêng trong spec. Cần kiểm tra cách API/UI mapping element identity tới panel URL hoặc panel IDs ở Grafana target.

Không đảm bảo deep link tới panel cũ tự động trỏ vào phần tử V2 tương ứng. Thực hiện một test từ runbook/alert vào từng panel quan trọng.

### 22.3. Dashboard links/data links

Một link từ panel error ratio sang Explore Loki/Tempo cần giữ:

- Source dashboard UID;
- Service/environment/region variables;
- Time range;
- Datasource UID đích;
- Label/attribute mapping;
- Trace ID nếu là request-level;
- Authorization/tenant.

### 22.4. Không đổi variable names âm thầm

Mặc dù model variable được chuyển, nếu tên service đổi thành app mà links dùng var-service, người trực có thể mở target với scope rộng hơn dự kiến.

### 22.5. Folder UID là lớp riêng

Folder/organization có thể được quản lý ngoài dashboard data model. Chuyển từ Classic sang V2 không miễn kiểm tra RBAC, folder permissions và datasource access.

## 23. Multi-environment: Classic ở đâu, V2 ở đâu?

Một tổ chức có thể có lab, staging và production với Grafana versions khác nhau.

### 23.1. Quy tắc theo target thực

| Môi trường | Capability thực | Định dạng triển khai phù hợp |
|---|---|---|
| Lab mới | V2 endpoint đã thử PASS | Có thể thử V2 |
| Staging | Classic và V2 đều được kiểm chứng | Có thể dùng một trong hai theo release plan |
| Production cũ | Chỉ có Classic path đã xác minh | Tiếp tục Classic hoặc trì hoãn migration |
| Shared Grafana organization | Nhiều dashboards cùng namespace UID | Tránh conflict khi thử clone |
| Cloud managed | Feature do service cung cấp theo plan/rollout | Dùng supported API/path, không tự cài plugin |

Đây là ma trận ví dụ dựa vào kết quả test giả định, không phải tuyên bố các môi trường thật hỗ trợ như vậy.

### 23.2. Một source of truth, nhiều build artifacts khi cần

Nếu có nhiều target versions, có thể:

1. Giữ một nguồn định nghĩa được review;
2. Pin generator/converter;
3. Sinh Classic và V2 artifacts riêng khi cần;
4. Validate mỗi artifact;
5. Test từng định dạng trên một server tương ứng;
6. Ghi rõ output mapping/feature parity;
7. Không để hai pipelines cùng quản lý một UID trong cùng organization.

### 23.3. Tránh version drift

Pin:

- Grafana server version range;
- Dashboard generator/provider version;
- API/resource version;
- Plugin versions;
- Datasource backend assumptions;
- JSON schema/tool dependencies;
- Release artifact checksum/revision.

Không dùng image/tag latest làm bằng chứng tái hiện lỗi.

## 24. Kiểm tra JSON tĩnh và semantic contracts

### 24.1. Các kiểm tra tĩnh cơ bản

Với Classic:

- Root shape đúng;
- UID không rỗng;
- Panels là array;
- Panel IDs không bị trùng ngoài ý muốn;
- Queries có datasource và refIds;
- Variables được khai báo;
- Links không chứa token;
- Không có UID đích sai môi trường.

Với V2:

- Resource wrapper/spec đúng theo API version;
- Elements và layout có cấu trúc hợp lệ;
- Mọi layout reference trỏ tới element tồn tại;
- Query/data group đúng schema;
- Visualization plugin types hỗ trợ;
- Variables/annotations/time settings hợp lệ;
- Identity mapping rõ ràng.

### 24.2. Ví dụ kiểm tra Classic shape với jq

Lệnh minh họa dành cho môi trường có jq; không thay thế JSON schema validation:

~~~bash
jq -e '
  (.dashboard? // .) as $d
  | ($d.uid | type == "string")
    and ($d.panels | type == "array")
' dashboard-classic.json
~~~

Lệnh cho phép dữ liệu có envelope dashboard hoặc raw Classic. Nó không chứng minh Grafana chấp nhận mọi panel/query.

### 24.3. Kiểm tra shape resource V2 chỉ là sơ bộ

~~~bash
jq -e '
  (.kind == "Dashboard")
  and (.apiVersion | type == "string")
  and (.spec.elements | type == "object")
  and (.spec.layout | type == "object")
' dashboard-resource.json
~~~

Nếu một bản V2 spec được lưu **không có wrapper**, lệnh trên sẽ báo fail dù spec có thể hợp lệ trong context khác. Kiểm tra bằng schema chính thức và endpoint thực.

### 24.4. Syntax PASS không đồng nghĩa semantic PASS

JSON có thể parse tốt nhưng:

- p95 được tính bằng avg p95 từng pod;
- Error ratio không cùng group;
- Variable All gây query toàn tenant;
- Unit percent sai;
- Query trả series không mong muốn;
- Panel tham chiếu datasource UID chưa tồn tại;
- Table join sai khóa.

Đây là lỗi cần được kiểm bằng dữ liệu, không chỉ schema linter.

## 25. Kiểm thử thực tế trong Grafana

### 25.1. Chọn một fixture có dữ liệu biết trước

Ví dụ dashboard checkout có:

- RPS;
- Error ratio 5xx;
- Duration p95;
- Dependency breakdown;
- Một Table;
- Một variable service;
- Data link sang Loki;
- Trace link sang Tempo nếu có exemplar/trace ID.

### 25.2. PromQL cho RPS

~~~promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
~~~

### 25.3. Error ratio

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
~~~

Tử/mẫu cần cùng grouping/scope, cùng định nghĩa request. Đây là metric names minh họa; nếu không có telemetry tương ứng, lab ghi BLOCKED.

### 25.4. p95 classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="lab"
    }[5m])
  )
)
~~~

Không tự tính trung bình p95 của các pods. Native histograms hoặc plugin query model khác cần kiểm tra tương thích riêng.

### 25.5. LogQL/TraceQL drill-down

~~~logql
{service_name="checkout", env="lab"}
| json
| level="error"
~~~

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Đây là ví dụ tùy schema nguồn, không phải điều kiện universal.

### 25.6. So sánh Classic và V2

Cùng environment, cùng time range, cùng service:

- RPS/5xx ratio/p95 phải có giá trị tương đương trong sai số cho phép;
- Panel count/layout phải theo expected design;
- Variables và annotations hoạt động;
- Data links có đúng target;
- Query Inspector không lỗi;
- Viewer có quyền;
- Refresh/freshness chính xác.

Nếu data samples đang thay đổi, dùng một absolute time range và dataset tương đối ổn định để giảm nhiễu khi đối chiếu.

## 26. Ma trận regression sau chuyển đổi

| Test | Mục tiêu | Tiêu chí PASS |
|---|---|---|
| M-01 | Nhận diện model | Classic/V2 shape đúng |
| M-02 | API/transport | Đích chấp nhận format đã chọn |
| M-03 | Grafana compatibility | Build thực hỗ trợ required features |
| M-04 | Dashboard UID | Giữ cùng logical identity |
| M-05 | Panel references | Không mất panel hoặc link |
| M-06 | Layout | Grid/rows/tabs đúng như thiết kế |
| M-07 | Repeated content | Repeat logic còn đúng |
| M-08 | Library elements | Tham chiếu tới shared object còn đúng |
| M-09 | Query refIds | A/B/C và data flow không sai |
| M-10 | Datasource UID | Query đúng backend/environment |
| M-11 | PromQL semantics | Rate, error ratio, quantile đúng |
| M-12 | Loki links | LogQL/labels/permissions đúng |
| M-13 | Tempo links | Trace ID/TraceQL/tenant đúng |
| M-14 | Variables | Single/multi/All đúng |
| M-15 | Transformations | Join/reduce/filter không đổi ý nghĩa |
| M-16 | Field options | Units/threshold/legend đúng |
| M-17 | Annotations | Deployment/alert markers hiện |
| M-18 | Time settings | Refresh/range/timezone đúng |
| M-19 | User roles | Viewer/on-call mở được |
| M-20 | Performance | Query duration/series count chấp nhận |
| M-21 | Idempotency | Redeploy không sinh duplicate |
| M-22 | Rollback | Quay lại bản Classic/V2 trước được |
| M-23 | Version upgrade | Re-run sau nâng Grafana/plugin |
| M-24 | No data/errors | Không bị biến thành zero giả |
| M-25 | Security | Không có secrets, không sai tenant |

Ghi PASS/FAIL/BLOCKED/NOT APPLICABLE kèm bằng chứng. Không đánh dấu PASS chỉ vì import API trả HTTP success.

## 27. Case study: đổi schemaVersion rồi kỳ vọng dashboard thành V2

### 27.1. Tình huống

Một nhóm có dashboard Classic với panels, targets, gridPos. Để “chuyển V2”, họ sửa schemaVersion từ số hiện có thành 2 rồi gửi lại API.

### 27.2. Lỗi tư duy

schemaVersion trong Classic là trường quản lý schema migration của model cũ; nó **không phải switch giữa Classic và Dashboard Schema V2**.

Thay số này có thể làm JSON bị hiểu sai hoặc được migration không như mong đợi. Nó không tự tạo elements, layout, query structures cần thiết cho V2.

### 27.3. Cách làm đúng

1. Khôi phục bản Classic từ Git/export.
2. Ghi version Grafana.
3. Kiểm tra V2 availability và supported API.
4. Dùng converter/schema phù hợp để tạo V2 spec.
5. Kiểm tra elements/layout/variables.
6. Deploy trong lab.
7. So queries, panels và data links.
8. Rollback nếu không đạt.

### 27.4. Bài học

Không dùng version field như nút bật tính năng mới. Data model migration phải được làm bằng schema-aware conversion và kiểm thử end-to-end.

## 28. Case study: dashboard V2 chạy lab nhưng lỗi ở production

### 28.1. Hiện tượng

Dashboard V2 có layout mới được triển khai trong Grafana lab và hiển thị đúng. Khi pipeline đưa artifact sang production, import thất bại hoặc layout bị thiếu.

### 28.2. Giả thuyết

- Production Grafana version chưa hỗ trợ model/feature.
- Pipeline production dùng Classic API hoặc file provider không nhận V2.
- Resource API version khác.
- IaC provider ở production cũ hơn.
- Visualization plugin chưa được cài.
- Layout kind chưa được hỗ trợ.
- Datasource UID khác.
- RBAC/service account thiếu quyền.
- Conversion path làm mất elements.

### 28.3. Điều tra có thứ tự

1. So Grafana versions/build/edition.
2. So API endpoint và request shape ở lab/prod.
3. Kiểm tra resource apiVersion và feature availability.
4. So generator/provider versions.
5. Đọc lỗi response và server logs được phép.
6. Kiểm tra schema validation.
7. Nếu import thành công nhưng UI sai, so element/layout graph.
8. Kiểm tra plugin và datasource UIDs.
9. Chạy test M-01 đến M-25.
10. Không thay production UID hoặc tắt RBAC để né lỗi.

### 28.4. Kết luận

Có hai lựa chọn hợp lý:

- Giữ Classic artifact cho production cho tới khi V2 được hỗ trợ và nghiệm thu;
- Hoặc nâng/hợp nhất version và chuyển sang V2 theo kế hoạch migration được phê duyệt.

Không vì lab hỗ trợ V2 mà coi production tương thích.

## 29. Case study: conversion làm mất Table transformation

### 29.1. Hiện tượng

Sau khi chuyển dashboard, panel Table vẫn xuất hiện nhưng cột error ratio của service checkout bị ghép với dữ liệu payment.

### 29.2. Giả thuyết

- Query refId mapping thay đổi;
- Join transformation không còn dùng service/region keys;
- Data frames được reorder;
- Field names bị thay;
- Variables không lọc cùng scope;
- Converter bỏ một transformation step.

### 29.3. Đối chiếu

Trước/sau conversion, chạy queries độc lập trong Explore, rồi kiểm tra dữ liệu sau mỗi transformation. Đặc biệt:

- Query A và B trả labels nào?
- Join by field đang dùng keys nào?
- Rows có trùng service/region không?
- Time field có được reduce đúng không?
- Missing data có bị zero-fill?
- Threshold/format đang phản ánh ratio 0–1 hay phần trăm?

### 29.4. Hướng xử lý

Sửa conversion hoặc dashboard spec, bảo đảm Join by fields dùng đúng identity. Không dựa vào một screenshot có Table đẹp để đánh dấu semantic parity.

## 30. Lab: phân loại và triển khai thử Classic/V2

### 30.1. Điều kiện

- Grafana lab có quyền đọc và tạo dashboard trong folder lab.
- Có một Prometheus datasource hoặc TestData datasource phù hợp.
- Có một dashboard Classic fixture hợp lệ do chính Grafana lab export hoặc từ nguồn được phép.
- Nếu môi trường có V2 capability/API, có tài liệu/schema đúng version.
- Có Git hoặc kho source-of-truth lab.
- Không sửa production hay dashboard của người khác.
- Không gửi secret/API token vào source.

### 30.2. Bước A — Ghi version inventory

Điền:

| Hạng mục | Giá trị |
|---|---|
| Grafana server version | Full build |
| Edition/deployment | Self-managed/Cloud/khác |
| Dashboard editor mode | Classic/V2 được hỗ trợ? |
| Classic API | Endpoint được tài liệu hóa |
| V2 API/resource | Có/không/không quyền |
| Provisioning mode | File/API/provider |
| Provider/SDK version | Số phiên bản thực |
| Datasource UID | UID của Prometheus/TestData |
| Plugin versions | Theo panels |
| Tester role | Viewer/Editor/maintainer |

### 30.3. Bước B — Phân loại Classic

Export một dashboard lab có Time series, variable service, Table và link. Ghi:

- uid/title;
- schemaVersion;
- version;
- panels[];
- gridPos;
- targets;
- templating.list;
- time/refresh;
- datasource UIDs.

**PASS:** nhận diện đúng model và không gọi schemaVersion là V2.

### 30.4. Bước C — Tạo baseline

Chọn time range cố định, service checkout, environment lab. Chụp/ghi kết quả từng panel. Kiểm tra RPS, error ratio, labels, units và No data.

### 30.5. Bước D — Xác minh V2 thật sự có

Kiểm tra UI/API/resource discovery của Grafana version. Nếu thiếu V2 hoặc không có quyền, ghi BLOCKED/NOT APPLICABLE và tiếp tục so sánh lý thuyết; không tự bịa endpoint hoặc sửa server flags.

### 30.6. Bước E — Conversion trong lab nếu có khả năng

Dùng đường convert/export được version hỗ trợ hoặc công cụ đã được phê duyệt. Không tự copy toàn bộ Classic panels[] sang spec.elements. Ghi source commit, converter version và output model.

### 30.7. Bước F — Kiểm tra schema V2

Đối chiếu với schema/API thật:

- Root resource wrapper có đúng context?
- spec có title/elements/layout?
- Mọi layout reference đến đúng element?
- Panel viz/query data có đủ?
- Variables/time settings?
- Dashboard UID mapping?
- Plugin-specific options?

Không coi ví dụ JSON ở mục 9 là bản để import.

### 30.8. Bước G — Triển khai trên API/transport được hỗ trợ

Chọn đúng API hoặc provider. Nếu server chỉ chấp nhận Classic, không ép V2. Khi import đã có UID trùng, xác minh đó là update cùng dashboard logic; không bật overwrite vô điều kiện.

### 30.9. Bước H — Smoke test parity

Chạy M-01 đến M-25 tương ứng. Đặc biệt so:

- RPS/5xx ratio;
- Table join;
- Layout/row collapse;
- Variable service;
- Data link metrics → Loki;
- Trace link nếu có;
- Viewer permissions;
- UID và panel links;
- No data/refresh.

### 30.10. Bước I — Rollback

Trong lab, thử rollback tới bản Classic/source revision đã lưu theo quy trình. Xác minh không tạo duplicate UID và links quay lại đúng dashboard.

### 30.11. Bước J — Báo cáo lab

| Trường | Kết quả |
|---|---|
| Dashboard UID | UID thực |
| Classic source revision | Git hash/revision |
| Grafana target | Version |
| V2 capability | PASS/BLOCKED |
| Conversion tool/version | Ghi rõ |
| API/provider | Đúng đường đã dùng |
| Panel/layout count | Trước/sau |
| Variables/links | PASS/FAIL |
| Query parity | PASS/FAIL |
| Viewer permissions | PASS/FAIL |
| Rollback | PASS/FAIL |
| Blockers | Nêu thiếu version/feature/quyền |
| Quyết định | Keep Classic / Migrate V2 / Postpone |

## 31. Troubleshooting khi JSON đúng mà dashboard không chạy

| Triệu chứng | Điểm cần kiểm tra | Hướng xử lý |
|---|---|---|
| API báo unknown field | Model không đúng endpoint | Phân loại Classic/V2, dùng API đúng |
| schemaVersion=2 nhưng vẫn panels[] | Nhầm Classic version với V2 | Dùng conversion thật |
| Grafana cũ không nhận V2 | Version/capability | Giữ Classic hoặc kế hoạch nâng |
| Resource apiVersion bị reject | API group/version không hỗ trợ | API discovery theo target |
| V2 layout trống | elements/layout references sai | Schema validation |
| Panel plugin không tìm thấy | Plugin ID/version | Dùng plugin được duyệt |
| Classic import được nhưng No data | Datasource UID/query labels | Explore và mapping |
| Variable dropdown rỗng | Variable query schema | Sửa labels/refresh |
| Table kết quả sai | Transform order/join keys | Compare data frames |
| Dashboard có thêm bản duplicate | UID khác ngoài ý muốn | Pin UID, review import policy |
| Runbook link hỏng | UID/panel ID/variable name | Link regression |
| File provisioning bỏ qua V2 | Provider/version không nhận model | Dùng supported path |
| UI edit bị revert | Provisioning source of truth | Sửa file/Git |
| Export V2 không import được endpoint cũ | Representation mismatch | Kiểm tra wrapper/API |
| Alert link mở sai panel | Panel identity mapping | Retest deep links |
| Tab biến mất sau downgrade | Unsupported layout feature | Redesign/rollback |
| Resource update conflict | Concurrency/version | Read latest, review diff |
| Permission denied | Folder/datasource/RBAC | Least privilege |
| Chỉ prod lỗi | Mixed versions/UID mapping | So target matrix |
| Query chậm sau conversion | Query step/interval/series thay đổi | Query Inspector/performance test |

## 32. Các sai lầm phổ biến

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| Nghĩ schemaVersion=2 là V2 | Đây là version cấu trúc Classic | Phân loại data model |
| Nghĩ Grafana 12 tự chấp nhận mọi V2 endpoint | Capability có thể tùy release/config/tool | Kiểm tra target thật |
| Copy Classic panels vào V2 spec | Khác tổ chức dữ liệu | Converter/schema-aware mapping |
| Dùng một API cho hai representations | Mỗi endpoint có contract riêng | Kiểm tra payload shape |
| Coi provider apiVersion: 1 là dashboard model | Đó là provisioning config | Tách hai file |
| Không pin generator/provider | Output thay đổi sau update | Pin versions và test |
| Chỉ kiểm tra JSON parse | Semantics có thể sai | Query/visual parity |
| Đổi dashboard UID khi migration | Gãy links lâu dài | Giữ UID cùng logic |
| Cấp UID trùng cho clone độc lập | Collision/overwrite | UID mới |
| Bỏ qua panel ID | Deep links hỏng | Test panel links |
| Quên datasource UIDs | Query nhầm env hoặc No data | Per-environment mapping |
| Quên tabs/rows/repeat | Layout mất chức năng | Layout parity test |
| Quên library references | Shared panels bị tách | Kiểm tra dependency |
| Coi plugin type tương thích mặc định | Plugin version riêng | Test visualization |
| Tự động overwrite khi API conflict | Mất dashboard khác | Review ownership |
| Sửa UI trên dashboard provisioned | Change bị revert | Source of truth |
| Không thử Viewer | RBAC lỗi | Role-based smoke test |
| Không có rollback | Migration lỗi khó phục hồi | Backup, Git revision, canary |
| Coi schema migration đồng nghĩa data migration | Metrics vẫn phụ thuộc backend | Kiểm tra datasource/query |
| Nâng V2 chỉ vì mới | Tăng rủi ro không cần thiết | Đánh giá lợi ích và compatibility |

## 33. Bài tập tự đánh giá

### Bài tập A — Nhận diện model

Một JSON có schemaVersion, panels, gridPos và templating.list. Đây có khả năng là Classic hay V2? Vì sao chỉ nhìn schemaVersion=39 chưa đủ để kết luận Grafana có V2?

### Bài tập B — API wrapper

Một payload có dashboard và overwrite ở root. Vì sao đây có thể là API envelope, không phải raw Classic dashboard? Điều gì xảy ra nếu gửi trực tiếp sang resource endpoint khác?

### Bài tập C — Các phiên bản

Phân biệt Grafana server version, Classic schemaVersion, dashboard version, resource apiVersion và Prometheus plugin version.

### Bài tập D — Panel layout

Một panel Classic có gridPos. Trong V2, ý tưởng cấu trúc nào giúp tách layout khỏi element? Nêu các test phải làm sau conversion.

### Bài tập E — Migration field

Hãy lập mapping cho 8 trường: uid, title, panels, targets, datasource, gridPos, templating.list và time.

### Bài tập F — Plugin support

Grafana lab có panel plugin được cài, production không có. JSON shape hợp lệ có bảo đảm render thành công không? Nêu cách quyết định thay plugin hoặc dời deployment.

### Bài tập G — UID

Nếu cùng checkout-overview được chuyển từ Classic sang V2, có nên tạo UID mới? Khi nào tạo UID mới là hợp lý?

### Bài tập H — Panel deep links

Runbook dẫn đến panel 7; converter thay panel identity. Làm sao phát hiện link hỏng và bảo toàn hoặc migrate nó?

### Bài tập I — API capability

Server không có documented V2 resource endpoint, nhưng có /api/dashboards/db. Có nên gửi V2 JSON vào endpoint đó không? Vì sao?

### Bài tập J — Multi-environment

Lab chấp nhận V2 nhưng prod chỉ đã xác minh Classic. Đề xuất release plan có thử nghiệm và rollback.

### Bài tập K — Schema valid, semantic wrong

Dashboard V2 có đủ elements/layout nhưng Table nối error rate của checkout vào row payment. Đây là lỗi ở cấp nào? Chạy test nào?

### Bài tập L — Classic provisioning

Provider YAML có apiVersion: 1. Nó có phải “dashboard v1” và buộc panel JSON phải ở V1 không? Giải thích.

### Bài tập M — Tính p95

Một migration giữ query tính avg(p95 từng pod). Mặc dù hai models hiển thị cùng số, có thể đánh dấu metric correctness PASS không? Nêu công thức histogram phù hợp.

### Bài tập N — Downgrade

Dashboard V2 có tabs và auto layout mà target cũ không hỗ trợ. Nêu hai lựa chọn kỹ thuật không gây mất dữ liệu âm thầm.

### Bài tập O — Quản lý changes

Một developer sửa dashboard từ UI trong khi Git/file provisioning là nguồn chuẩn. Tại sao thay đổi có thể mất? Quy trình đúng là gì?

### Bài tập P — Readback và rollback

Liệt kê các bằng chứng cần lưu để rollback một cuộc migration: UID, source commit, Grafana version, JSON trước/sau, converter version, screenshots và links.

## 34. Checklist nghiệm thu trước khi chuyển model

- [ ] Đã xác định mục đích và owner dashboard.
- [ ] Đã phân loại đúng Classic, V2 spec hoặc API resource wrapper.
- [ ] Không nhầm schemaVersion Classic với Dashboard Schema V2.
- [ ] Không nhầm dashboard version với Grafana server version.
- [ ] Đã ghi Grafana build/edition và API supported versions.
- [ ] Đã kiểm tra feature flags/capability nếu có.
- [ ] Đã ghi plugin/datasource/backend versions.
- [ ] Đã xác minh tool/generator/provider hỗ trợ output model.
- [ ] Đã kiểm tra file provisioning có nhận format dự kiến.
- [ ] Đã kiểm tra đúng API endpoint/payload contract.
- [ ] Đã sao lưu Classic dashboard/source revision.
- [ ] Đã giữ UID cho cùng logical dashboard.
- [ ] Đã xác minh panel identities/deep links.
- [ ] Đã map datasource UIDs theo environment.
- [ ] Đã giữ PromQL/LogQL/TraceQL query semantics.
- [ ] Đã đối chiếu variables, options, All và URL parameters.
- [ ] Đã kiểm tra data links/correlations metrics→logs→traces.
- [ ] Đã kiểm tra time range, refresh, timezone.
- [ ] Đã kiểm tra annotations.
- [ ] Đã kiểm tra field configs, legends, units, thresholds.
- [ ] Đã kiểm tra transformations và join keys.
- [ ] Đã kiểm tra grid/rows/tabs/repeats đúng ý nghĩa.
- [ ] Đã kiểm tra library panel references.
- [ ] Đã kiểm tra query performance/cardinality.
- [ ] Đã phân biệt No data, zero, stale, query error.
- [ ] Đã kiểm thử Viewer/datasource RBAC và tenant.
- [ ] Không chứa tokens, secrets hoặc PII trong JSON/links.
- [ ] Đã kiểm thử đúng target Grafana version.
- [ ] Đã chạy smoke test và regression M-01 đến M-25.
- [ ] Đã thử redeploy cùng revision không sinh duplicate.
- [ ] Đã chạy rollback thử hoặc có phương án khả thi.
- [ ] Đã ghi rõ các features chưa thể convert.
- [ ] Đã review thay đổi ở Git/pipeline.
- [ ] Chỉ promote production khi có bằng chứng parity phù hợp.

## 35. Ghi nhớ

**Classic và Dashboard Schema V2 là hai mô hình biểu diễn dashboard, không phải hai mức dữ liệu observability.** Classic thường mô tả panels, targets và gridPos trong một dashboard JSON; V2 hướng tới elements, data/query structures và layout tách riêng theo schema có kiểu. Một resource API có thể bọc spec bằng apiVersion/kind/metadata, nhưng wrapper không đồng nghĩa data model; provider YAML apiVersion: 1 lại là một lớp cấu hình khác.

Khi làm dashboards-as-code, hãy bắt đầu bằng **Grafana target version và API/provider capability** thay vì đoán rằng file JSON nào cũng import được. Giữ UID ổn định cho cùng dashboard logic, kiểm tra plugins/datasource mappings, dùng converter được hỗ trợ khi cần chuyển model, và đối chiếu queries, variables, layout, links, permissions, No data cùng hiệu năng trên lab. **Migration chỉ hoàn thành khi dashboard mới vẫn trả lời đúng các câu hỏi vận hành bằng dữ liệu đúng và có đường rollback an toàn.**
