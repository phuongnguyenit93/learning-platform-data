# Sử dụng API tài nguyên tương thích với phiên bản Grafana

> **Chương:** Dashboard bằng mã  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một nhóm vận hành dùng GitOps để cập nhật dashboard Grafana. Pipeline cũ gọi `POST /api/dashboards/db`, gửi JSON có `dashboard` và `overwrite`; trên một hệ thống mới, nhóm đọc tài liệu về `/apis/dashboard.grafana.app/v1` và đổi URL nhưng không đổi body. Kết quả: HTTP 400/422, thiếu panels hoặc tạo dashboard sai vị trí. Một nhóm khác dùng `metadata.uid` để lập URL, trong khi API mới định danh tài nguyên bằng `metadata.name`. Những lỗi này không đến từ PromQL mà do **nhầm thế hệ API, phiên bản của API và schema dashboard**.

Để quản lý dashboard bằng mã một cách đáng tin cậy, cần chọn đúng **API resource + version + namespace + payload schema + phương thức cập nhật + điều kiện đồng thời**. Bài này tập trung vào **Dashboard HTTP API** và các tài nguyên liên quan như Folder, Resource history; không xem tên endpoint trong một bài blog cũ là bằng chứng endpoint ấy vẫn phù hợp với Grafana đang vận hành.

**Kết quả học tập:** sau bài, người học có thể nhận diện thế hệ `/api` cũ và `/apis` mới; chọn `dashboard.grafana.app/v1` cho classic JSON hoặc `v2` cho dashboard schema v2; tính namespace theo OSS/Cloud; phân biệt `metadata.name` và `metadata.uid`; đọc/list/create/update tài nguyên; kiểm soát `resourceVersion` để tránh ghi đè; nhận biết conversion errors, permissions và mã lỗi HTTP; quản lý UID/folder, nguồn dữ liệu, alerting/provisioning; và thiết kế kiểm thử nâng cấp có rollback.

## 1. Bài toán phiên bản: không phải chỉ một số version

Trong Grafana, từ “version” có thể chỉ nhiều thứ:

| Loại phiên bản | Ví dụ | Vai trò | Sai lầm thường gặp |
|---|---|---|---|
| **Phiên bản Grafana server** | 11.x, 12.x, 13.x | Quyết định API nào hiện diện, feature flags, UI/plugin compatibility | Dùng endpoint chỉ có từ Grafana 12 trên Grafana 11 |
| **API group/version** | `dashboard.grafana.app/v1` hoặc `v2` | Chọn contract HTTP và dạng `spec` | Gửi classic JSON vào endpoint v2 |
| **Dashboard schema** | Classic `panels` / v2 `elements` | Cấu trúc nội dung dashboard | Tưởng schema v2 là bản Grafana 2.x |
| **Classic dashboard `schemaVersion`** | Số như 41 trong ví dụ docs | Mức cấu trúc JSON nội bộ của dashboard classic | Đổi tùy tiện thành 1/2 theo API URL |
| **Resource `metadata.resourceVersion`** | Chuỗi server cấp | Optimistic concurrency/version tài nguyên | Hard-code số hoặc bỏ qua conflict |
| **Resource `metadata.generation`** | Số tăng khi `spec` đổi | Theo dõi thay đổi desired state | Dùng thay resourceVersion trong compare-and-swap |
| **Dashboard history version** | Version lịch sử dashboard | Theo dõi lần lưu và phục hồi nội dung | Coi bằng `metadata.resourceVersion` |
| **Datasource/plugin query version** | Query model của Prometheus/Loki/Tempo plugin | Khả năng render và truy vấn panel | API request thành công nhưng plugin không hiểu cấu hình |

**Quy tắc:** Đọc phiên bản Grafana và API contract trước; định dạng hóa dashboard theo schema mà endpoint đã chọn; để server quản lý các revision fields. `apiVersion` trong payload **không phải** phiên bản server và `schemaVersion` **không phải** phiên bản route API.

## 2. Hai thế hệ API đang tồn tại

Tài liệu Grafana hiện hành phân biệt:

- **Legacy HTTP API (`/api`):** được sử dụng lâu năm, ví dụ `GET /api/dashboards/uid/:uid` và `POST /api/dashboards/db`.
- **New generation Resource HTTP APIs (`/apis`):** API theo phong cách Kubernetes với group/version/namespace/resource; xuất hiện từ **Grafana 12.0**.
- Bắt đầu **Grafana 13**, legacy endpoints được thông báo **deprecated**. Chúng **chưa bị vô hiệu hóa ngay**, nhưng tài liệu khuyến nghị dùng API mới; một số legacy endpoints chưa có tương đương 1:1.

### Bảng định hướng

| Deployment | Mức hỗ trợ | Quyết định hợp lý |
|---|---|---|
| Grafana 11 hoặc cũ hơn | Không có Dashboard Resource API `/apis` mới theo tài liệu | Dùng legacy API được hỗ trợ bởi bản đang chạy; lên kế hoạch nâng cấp |
| Grafana 12.x | Có API `/apis`; các đường legacy vẫn có thể hiện diện | Ưu tiên resource API phù hợp schema; thử endpoint trên instance thật |
| Grafana 13.x | API `/apis` được ưu tiên, legacy `/api` deprecated | Chọn `v1` hoặc `v2` ổn định, tránh tạo phụ thuộc mới vào legacy |
| Grafana Cloud | Phụ thuộc stack version/plan và namespace của stack | Dùng cùng resource API nhưng namespace `stacks-...`, kiểm chứng Swagger của stack |

**Không suy đoán:** cùng tên Grafana không bảo đảm cùng API group/version khi có feature flags, proxy, bản tùy biến hoặc cài đặt chưa nâng cấp. Xem phiên bản server và Swagger trên **chính instance đích**.

## 3. Đường dẫn Resource API mới gồm những phần nào?

Khuôn mẫu:

~~~text
/apis/<GROUP>/<VERSION>/namespaces/<NAMESPACE>/<RESOURCE>[/<NAME>]
~~~

Với dashboard classic:

~~~text
/apis/dashboard.grafana.app/v1/namespaces/default/dashboards
/apis/dashboard.grafana.app/v1/namespaces/default/dashboards/checkout-red
~~~

Với schema v2:

~~~text
/apis/dashboard.grafana.app/v2/namespaces/default/dashboards
/apis/dashboard.grafana.app/v2/namespaces/default/dashboards/checkout-red
~~~

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| `dashboard.grafana.app` | API group | Dashboard resource |
| `v1` / `v2` | API version và schema `spec` | v1 classic, v2 dashboard schema v2 |
| `namespaces/default` | Phạm vi tài nguyên trong Grafana org/stack | default |
| `dashboards` | Collection resource | Danh sách dashboard |
| `checkout-red` | Resource `metadata.name` | Dashboard cần Get/Put/Delete |

Các API resource như `folder.grafana.app/v1` dùng cùng cấu trúc đường dẫn nhưng **khác group và resource**, không thể đổi mỗi chữ `dashboards` thành `folders` mà giữ nguyên group.

### Phân biệt collection và một object

- `POST` tạo mới dùng **collection**: `/dashboards`.
- `GET` danh sách dùng **collection**: `/dashboards?limit=...`.
- `GET/PUT/DELETE` một dashboard dùng **định danh object**: `/dashboards/{metadata.name}`.
- Một số endpoints phụ có thể thêm `/dto` hoặc tham số đặc biệt; xem Swagger.

## 4. Namespace đúng với Grafana OSS, on-premise và Cloud

Theo tài liệu API structure hiện hành:

| Loại triển khai | Namespace | Ví dụ |
|---|---|---|
| OSS/Enterprise self-managed, organization ID 1 | `default` | `/namespaces/default/` |
| Self-managed, organization khác | `org-<ORG_ID>` | `/namespaces/org-2/` |
| Grafana Cloud stack | `stacks-<STACK_ID>` | `/namespaces/stacks-123456/` |

Namespace là thành phần **định danh tổ chức/stack trong Grafana Resource API**, không phải Kubernetes namespace của ứng dụng và cũng không phải Loki/Tempo tenant.

### Lấy namespace

1. Ghi deployment type và Grafana organization/stack ID thực tế.
2. Với Cloud, mở Cloud portal → stack → Grafana instance Details, lấy instance ID.
3. Mở `/swagger` trên Grafana instance để xem namespace được điền/đề xuất.
4. Kiểm tra với một lệnh `GET` read-only được cho phép.
5. Nếu nhận 401/403, kiểm tra credentials/RBAC; không sửa namespace theo suy đoán.

### Không trộn phạm vi

~~~text
Grafana namespace: org-2        (phạm vi dashboard resource)
Kubernetes namespace: checkout (label/attribute hạ tầng)
Loki tenant: tenant-checkout    (phạm vi backend logs)
Tempo tenant: traces-checkout  (phạm vi backend traces)
~~~

Các tên trong ví dụ có mục đích khác nhau. Một dashboard nằm trong Grafana `org-2` không có nghĩa datasource queries tự giới hạn Kubernetes namespace `checkout`.

## 5. API version ổn định: v1 và v2, không chọn beta theo thói quen

Tài liệu Dashboard API mới liệt kê hai phiên bản ổn định:

| API URL version | Dashboard spec | Đặc trưng |
|---|---|---|
| `dashboard.grafana.app/v1` | **Classic JSON** | `spec.panels`, `spec.templating`, `spec.time`, `spec.schemaVersion` |
| `dashboard.grafana.app/v2` | **Dashboard schema v2** | `spec.elements`, `spec.layout`, `spec.variables`, `spec.timeSettings` |

Hai phiên bản **cùng** resource và tập endpoint chính, cùng cơ chế quyền và HTTP status. Khác biệt chính là **cấu trúc `spec`**.

### Vì sao không dùng v1beta1/v2beta1 cho dự án mới?

Những ví dụ blog hoặc tài liệu trước đây có thể dùng:

~~~text
/apis/dashboard.grafana.app/v1beta1/namespaces/default/dashboards
/apis/dashboard.grafana.app/v2beta1/namespaces/default/dashboards
~~~

Grafana hiện vẫn có thể phục vụ các phiên bản cũ `v0alpha1`, `v1beta1`, `v2alpha1`, `v2beta1`, nhưng **hướng dẫn chính thức khuyên dùng `v1` hoặc `v2`** cho dashboard. Không mặc định endpoint beta vẫn có đầy đủ hỗ trợ trên mọi phiên bản hoặc feature flags. Chỉ dùng beta/alpha khi có yêu cầu cụ thể, đã kiểm tra Swagger, tính ổn định và kế hoạch migration.

### Trường hợp đọc dữ liệu từ API khác version

Grafana có cơ chế chuyển đổi khi **đọc** dashboard bằng v1 hoặc v2, kể cả dashboard được lưu dưới dạng schema còn lại. Nhưng conversion có thể thất bại; do đó **không coi “GET thành công HTTP 200” là đủ để khẳng định `spec` hợp lệ**. Phải kiểm tra `status.conversion.failed`.

## 6. Classic dashboard schema: quen thuộc với các JSON export cũ

Một dashboard classic có thể chứa:

~~~json
{
  "uid": "checkout-red",
  "title": "Checkout | Service | RED overview",
  "schemaVersion": 41,
  "tags": ["team:checkout", "intent:overview"],
  "panels": [],
  "templating": {"list": []},
  "time": {"from": "now-1h", "to": "now"},
  "timezone": "browser"
}
~~~

Đây là **minh họa rút gọn cấu trúc classic dashboard**, không phải tệp JSON hoàn chỉnh do một phiên bản Grafana cụ thể đã xuất. Trong môi trường thật, lấy spec bằng GET/export tương thích rồi giữ nguyên các trường hợp lệ như datasource refs, layout, annotations, plugins và transformations.

### Resource API v1 bọc classic JSON trong `spec`

~~~json
{
  "apiVersion": "dashboard.grafana.app/v1",
  "kind": "Dashboard",
  "metadata": {
    "name": "checkout-red",
    "annotations": {
      "grafana.app/folder": "checkout-team"
    }
  },
  "spec": {
    "uid": "checkout-red",
    "title": "Checkout | Service | RED overview",
    "schemaVersion": 41,
    "panels": [],
    "templating": {"list": []},
    "time": {"from": "now-1h", "to": "now"}
  }
}
~~~

Đây cũng là **payload học thuật tối giản**, cần validation với OpenAPI của version đích trước khi POST. Trên thực tế, Server có thể yêu cầu/chuẩn hóa thêm fields; đừng sao chép nguyên payload ví dụ vào production và giả định chắc chắn qua schema.

### Không dùng dạng bọc cũ ở URL mới

`POST /api/dashboards/db` dùng body có key `dashboard`, `folderUid`, `overwrite`. `POST /apis/dashboard.grafana.app/v1/.../dashboards` dùng resource envelope `metadata`/`spec`. Nếu gửi:

~~~json
{
  "dashboard": {"title": "Checkout", "panels": []},
  "folderUid": "checkout-team",
  "overwrite": true
}
~~~

tới API `/apis` mới, đó là **sai contract**, dù các field bên trong trông quen thuộc.

## 7. Schema v2: element, layout và variables

Định nghĩa dashboard schema v2 chuyển cấu trúc:

| Classic v1 | Schema v2 |
|---|---|
| `spec.panels[]` | `spec.elements` (map các elements) |
| Grid positioning ngay trong panel | `spec.layout` tham chiếu element |
| `spec.templating.list[]` | `spec.variables[]` |
| `spec.time` + `timezone` | `spec.timeSettings` |
| `targets[]` trực tiếp trong panel | QueryGroup/PanelQuery/DataQuery có spec theo plugin |

### Ví dụ schema v2 rút gọn để đọc

~~~json
{
  "apiVersion": "dashboard.grafana.app/v2",
  "kind": "Dashboard",
  "metadata": {
    "name": "checkout-red",
    "annotations": {"grafana.app/folder": "checkout-team"}
  },
  "spec": {
    "title": "Checkout | Service | RED overview",
    "variables": [],
    "timeSettings": {
      "from": "now-1h",
      "to": "now",
      "timezone": "browser"
    },
    "elements": {},
    "layout": {
      "kind": "GridLayout",
      "spec": {"items": []}
    }
  }
}
~~~

**Lưu ý:** minh họa cấu trúc `spec`, không thay thế đầy đủ schema được sinh từ Grafana v2 editor. Khi tạo dashboard có panels, `elements` phải chứa element specs và `layout` phải tham chiếu tên elements hợp lệ. Các cấu hình QueryGroup, VizConfig và plugin-version có thể khác theo bản cài đặt.

### Khi nào chọn v2?

- Dự án mới quản lý dashboard schema v2 có toolchain/plugin phù hợp.
- Muốn tận dụng cách tổ chức layout/elements của schema mới.
- Đã có quy trình validate spec v2 và test dashboard render.

**Không bắt buộc nâng toàn bộ dashboard classic lên v2 chỉ để gọi `/apis`.** Dùng `/apis/dashboard.grafana.app/v1` với classic JSON là một lộ trình ít rủi ro hơn.

## 8. Metadata: `name`, `uid`, `resourceVersion` và `generation`

Một tài nguyên trả về có dạng:

~~~json
{
  "kind": "Dashboard",
  "apiVersion": "dashboard.grafana.app/v1",
  "metadata": {
    "name": "checkout-red",
    "namespace": "default",
    "uid": "INTERNAL-RESOURCE-IDENTIFIER",
    "resourceVersion": "14",
    "generation": 8,
    "annotations": {
      "grafana.app/folder": "checkout-team"
    }
  },
  "spec": {
    "uid": "checkout-red",
    "title": "Checkout | Service | RED overview",
    "schemaVersion": 41,
    "panels": []
  }
}
~~~

Trong ví dụ, ID `INTERNAL-RESOURCE-IDENTIFIER` là ký hiệu để đọc cấu trúc, không phải UID thật.

### Điều quan trọng nhất

- **`metadata.name`:** định danh dùng ở đoạn cuối URL API. Đây là **Grafana dashboard UID** theo tài liệu resource.
- **`metadata.uid`:** định danh tài nguyên nội bộ do server cấp, **không** phải Grafana dashboard UID; không dùng làm `/dashboards/{name}`.
- **`metadata.resourceVersion`:** thay đổi khi resource thay đổi, dùng optimistic concurrency.
- **`metadata.generation`:** tăng khi `spec` thay đổi; không thay thế `resourceVersion` để tránh đè phiên bản mới.
- **`metadata.namespace`:** thuộc organization/stack; không tự đổi khi chỉnh dashboard.
- **`spec.uid` trong classic:** UID dashboard có thể có mặt trong JSON classic; giữ đồng nhất với resource name khi tạo/chỉnh.

### Bẫy khi tự viết client

Nếu client lấy `metadata.uid` rồi gọi:

~~~text
GET /apis/dashboard.grafana.app/v1/namespaces/default/dashboards/INTERNAL-RESOURCE-IDENTIFIER
~~~

thì có thể nhận 404 dù dashboard vẫn tồn tại. Phải dùng `metadata.name`, ở đây là `checkout-red`.

## 9. Folder thuộc metadata annotation, không phải trường `folderUid` cũ

Với resource API mới, folder được gắn qua:

~~~json
{
  "metadata": {
    "name": "checkout-red",
    "annotations": {
      "grafana.app/folder": "checkout-team"
    }
  }
}
~~~

Giá trị `checkout-team` phải là **folder UID thực tế**, không phải folder title và không nhất thiết là filesystem path. Nếu folder chưa tồn tại, Create/Update Dashboard có thể trả **404 folder not found**.

### Folder Resource API

Khi cần tạo/đọc folder theo resource API:

~~~text
GET  /apis/folder.grafana.app/v1/namespaces/default/folders
GET  /apis/folder.grafana.app/v1/namespaces/default/folders/checkout-team
POST /apis/folder.grafana.app/v1/namespaces/default/folders
PUT  /apis/folder.grafana.app/v1/namespaces/default/folders/checkout-team
~~~

Folder resource dùng `metadata.name` cho UID và `spec.title` cho tên hiển thị. Các parent folders dùng annotation `grafana.app/folder` tương ứng, nếu nested folders được hỗ trợ/bật.

### Thứ tự triển khai

1. Tạo hoặc xác minh folder UID tồn tại.
2. Xác minh service account có quyền tạo dashboard trong folder đó.
3. Tạo/update dashboard với `grafana.app/folder` phù hợp.
4. Đọc lại dashboard để xác minh folder annotation.
5. Kiểm tra quyền Viewer/Editor do folder inheritance sau di chuyển.

**Quyền dashboard và datasource vẫn độc lập**: chuyển dashboard sang folder khác có thể đổi ai xem/sửa được trang, không tự thay Query permissions hoặc tenant scope của Prometheus/Loki/Tempo.

## 10. Thiết lập API client: xác định URL và xác thực

Trước khi gọi API, nhóm nên có:

| Input | Ví dụ | Ghi chú |
|---|---|---|
| `GRAFANA_URL` | `https://grafana.example.org` | URL instance, không có dấu slash cuối |
| `GRAFANA_TOKEN` | Nạp từ secret manager | Không chép token vào tài liệu/Git |
| `GRAFANA_NAMESPACE` | `default` | Phù hợp org/stack |
| `GRAFANA_API_VERSION` | `v1` | Chọn theo dashboard schema |
| `DASHBOARD_UID` | `checkout-red` | Khớp `metadata.name` |
| `FOLDER_UID` | `checkout-team` | Folder tồn tại và có quyền |

### Bash minh họa setup

~~~bash
export GRAFANA_URL="https://grafana.example.org"
export GRAFANA_NAMESPACE="default"
export GRAFANA_API_VERSION="v1"
export DASHBOARD_UID="checkout-red"
# GRAFANA_TOKEN phải có sẵn từ hệ thống quản lý secret trong phiên làm việc.
# Không viết giá trị token thật vào command history, repo hoặc tài liệu.
~~~

### Xác nhận server version

Có thể xem version trong giao diện Grafana (About/Help) hoặc dùng health endpoint nếu deployment cho phép:

~~~bash
curl -sS -i "$GRAFANA_URL/api/health"
~~~

`/api/health` là endpoint legacy thường dùng để xem health/version; với một số deployment, proxy hoặc auth policy có thể thay đổi khả năng truy cập. Dùng chính phiên bản được trả về và trang `https://.../swagger` của instance, không suy từ version trên laptop.

### Thử GET read-only

~~~bash
curl -sS -i \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Accept: application/json" \
  "$GRAFANA_URL/apis/dashboard.grafana.app/$GRAFANA_API_VERSION/namespaces/$GRAFANA_NAMESPACE/dashboards?limit=1"
~~~

Đây là ví dụ shell Linux/macOS; trong PowerShell cần cú pháp biến/escaping khác. Phản hồi `200` xác nhận endpoint đã phục vụ và token có quyền đọc. `401/403` **không** chứng minh endpoint không tồn tại. Với Grafana 11, API `/apis/dashboard.grafana.app/v1` không khả dụng theo phạm vi version hiện hành.

## 11. CRUD API mới: các phương thức và response chính

| Hành động | Phương thức | Đường dẫn phần cuối | Kết quả điển hình |
|---|---|---|---|
| List | GET | `/dashboards` | `DashboardList.items[]` và pagination |
| Read | GET | `/dashboards/{name}` | `Dashboard` resource |
| Read access DTO | GET | `/dashboards/{name}/dto` | Resource + `access` |
| Create | POST | `/dashboards` | 201 Created |
| Update | PUT | `/dashboards/{name}` | 200 OK; có thể 201 nếu chưa tồn tại và không kèm resourceVersion |
| Delete | DELETE | `/dashboards/{name}` | 200 OK nếu được phép |

Các đường dẫn trên có prefix:

~~~text
/apis/dashboard.grafana.app/<v1-or-v2>/namespaces/<namespace>
~~~

**Không dùng DELETE trong một pipeline reconcile nếu chưa có chính sách xóa và review.** API Delete có thể ảnh hưởng các dashboards được links/runbooks/alerts sử dụng; với dashboard được file provisioning quản lý, Delete có thể bị từ chối.

## 12. Read dashboard: dữ liệu nào cần lấy lại?

~~~bash
curl -sS \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Accept: application/json" \
  "$GRAFANA_URL/apis/dashboard.grafana.app/v1/namespaces/$GRAFANA_NAMESPACE/dashboards/$DASHBOARD_UID"
~~~

Một response có thể chứa:

~~~json
{
  "kind": "Dashboard",
  "apiVersion": "dashboard.grafana.app/v1",
  "metadata": {
    "name": "checkout-red",
    "namespace": "default",
    "resourceVersion": "17",
    "generation": 12
  },
  "spec": {
    "uid": "checkout-red",
    "title": "Checkout | Service | RED overview",
    "panels": []
  },
  "status": {}
}
~~~

**Response trên rút gọn** chỉ để minh họa hình dạng. Khi lập kế hoạch Update, nên lưu/so sánh `spec` đầy đủ và resourceVersion thật từ GET; không tự thay thế payload đầy đủ bằng một vài fields rồi gửi PUT lên dashboard đang có.

### Kiểm tra sau GET

- HTTP 200?
- `apiVersion` đúng group/version đã gọi?
- `metadata.name` đúng dashboard UID?
- `metadata.namespace` đúng tổ chức?
- `metadata.annotations["grafana.app/folder"]` đúng folder?
- `metadata.resourceVersion` có mặt?
- `status.conversion.failed` có phải `true`?
- `spec` phù hợp schema v1 hay v2?
- Datasource UIDs, variables, panel links và plugin types có sẵn?

**Không dùng GET `/dto` làm nguồn duy nhất để PUT**: DTO cung cấp thêm access information, khác desired state. Chỉ update trường `spec`/metadata được phép theo schema; tránh round-trip những trường server-owned.

## 13. List dashboards có pagination: không bỏ sót dashboard

~~~bash
curl -sS \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Accept: application/json" \
  "$GRAFANA_URL/apis/dashboard.grafana.app/v1/namespaces/$GRAFANA_NAMESPACE/dashboards?limit=50"
~~~

Response có thể chứa:

~~~json
{
  "kind": "DashboardList",
  "metadata": {
    "continue": "OPAQUE_NEXT_PAGE_TOKEN"
  },
  "items": [
    {"metadata": {"name": "checkout-red"}},
    {"metadata": {"name": "payments-red"}}
  ]
}
~~~

Khi `metadata.continue` tồn tại, gọi trang tiếp theo bằng query parameter `continue` và tiếp tục cho tới khi **không còn token**. Token là opaque: không sửa, không giả định nó là offset, phải URL encode chính xác.

### Vì sao pagination quan trọng?

Khi doanh nghiệp có hàng trăm dashboard, một lần List với `limit` không phải toàn bộ danh sách. Pipeline audit/migration chỉ kiểm 50 dashboard đầu có thể bỏ sót dashboards lâu đời và vô tình tạo bản trùng UID hoặc không phát hiện dashboard khác namespace.

### Quy tắc với list

1. Dùng namespace đúng.
2. Có đủ quyền để nhìn các resources mục tiêu.
3. Thu thập tất cả các trang.
4. Deduplicate theo `metadata.name` trong một namespace/resource type.
5. Dùng GET từng dashboard để lấy `spec` đầy đủ khi cần review/migrate.
6. Không trộn dữ liệu các Grafana organizations/Cloud stacks vào một danh sách khi chưa định danh rõ.

## 14. Create: POST vào collection, kiểm tra UID conflict

Tạo dashboard mới dùng:

~~~http
POST /apis/dashboard.grafana.app/v1/namespaces/default/dashboards
Authorization: Bearer <SERVICE_ACCOUNT_TOKEN>
Content-Type: application/json
Accept: application/json
~~~

Body theo cấu trúc resource:

~~~json
{
  "metadata": {
    "name": "checkout-red",
    "annotations": {
      "grafana.app/folder": "checkout-team"
    }
  },
  "spec": {
    "uid": "checkout-red",
    "title": "Checkout | Service | RED overview",
    "schemaVersion": 41,
    "panels": [],
    "templating": {"list": []},
    "time": {"from": "now-1h", "to": "now"}
  }
}
~~~

Payload **rút gọn để minh họa mapping**, cần validate với Swagger/version đích và nên tạo từ một dashboard export hợp lệ trong lab. Không hard-code `schemaVersion=41` cho mọi Grafana: đó là giá trị minh họa trong tài liệu API, không phải version cố định cho môi trường đang vận hành.

### Ví dụ curl với payload đã chuẩn bị

~~~bash
curl -sS -i \
  -X POST \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  --data-binary @dashboard-resource-v1.json \
  "$GRAFANA_URL/apis/dashboard.grafana.app/v1/namespaces/$GRAFANA_NAMESPACE/dashboards"
~~~

Tệp `dashboard-resource-v1.json` trong ví dụ là **tệp mà người học tự chuẩn bị ở lab**, không phải tệp được bài này tạo. Dùng tên khác nếu quản lý bằng Git. Cần xác nhận body không chứa secrets, credentials, thông tin cá nhân.

### Đọc kết quả

- **201 Created:** đã tạo resource.
- **409 Conflict:** dashboard có cùng UID đã tồn tại; **không** tự đổi UID rồi tạo bản sao nếu mục tiêu là update.
- **403 Forbidden:** có thể thiếu quyền tạo trong folder, quota hoặc RBAC.
- **404:** folder UID được chỉ định không tồn tại.
- **400/422:** cần xem request shape/schema; đừng suy từ tình trạng datasource.

**Điểm kiểm soát:** Client tạo mới phải chạy **read-before-create** (đọc hoặc kiểm tra UID trước) hoặc xử lý conflict theo chính sách. Một pipeline reconcile không nên cứ gặp 409 thì tự thêm suffix số vào UID.

## 15. Update: PUT không giống POST và có bẫy upsert

Sửa resource:

~~~http
PUT /apis/dashboard.grafana.app/v1/namespaces/default/dashboards/checkout-red
Authorization: Bearer <SERVICE_ACCOUNT_TOKEN>
Content-Type: application/json
Accept: application/json
~~~

Body cần `metadata.name`, `spec` theo schema và các metadata/annotations được phép. Khi có `metadata.resourceVersion` từ lần GET, dùng để kiểm soát ghi đè phiên bản cũ.

### Điều quan trọng về PUT

Theo Dashboard HTTP API hiện hành, **PUT Update có thể tạo dashboard mới và trả 201 nếu UID chưa tồn tại và request không có `metadata.resourceVersion`**. Vì vậy, một pipeline dự định update nhưng quên đọc resource có thể tạo mới do sai UID hoặc namespace.

### Quy trình update an toàn

1. GET dashboard theo `metadata.name` đã cố định.
2. Xác minh HTTP 200 và `metadata.namespace`, UID, folder.
3. Kiểm tra `status.conversion.failed` trước khi sử dụng `spec`.
4. Giữ `metadata.resourceVersion` của response.
5. Sửa **chỉ những phần `spec` có chủ đích** (và annotations được phép).
6. PUT cùng `metadata.name`, `resourceVersion` lấy từ GET và desired `spec` đã validate.
7. Kỳ vọng **200 OK** khi sửa resource đã tồn tại.
8. Nếu nhận 201, coi đây là **unexpected create** khi nghiệp vụ yêu cầu update-only; ngừng rollout, điều tra UID/namespace và policy.
9. GET lại và so sánh `spec`, `resourceVersion`, `generation`.
10. Mở dashboard bằng Viewer trong Grafana và kiểm tra query/panels/links.

### Ví dụ body update có version

~~~json
{
  "metadata": {
    "name": "checkout-red",
    "resourceVersion": "17",
    "annotations": {
      "grafana.app/folder": "checkout-team",
      "grafana.app/message": "Adjust checkout error ratio"
    }
  },
  "spec": {
    "uid": "checkout-red",
    "title": "Checkout | Service | RED overview",
    "schemaVersion": 41,
    "panels": [],
    "templating": {"list": []},
    "time": {"from": "now-1h", "to": "now"}
  }
}
~~~

**Cảnh báo:** phần `spec` ở ví dụ trên là rút gọn. PUT có thể là thao tác **thay toàn bộ desired spec**; nếu gửi chỉ một số field, bạn có thể làm mất panels hoặc options đang có. Trong production, lấy full spec từ GET/nguồn Git, chỉnh các field mong muốn và validate trước. Không copy ví dụ này để update dashboard thật.

## 16. Tránh overwrite bằng `resourceVersion`

Giả sử hai pipeline cùng sửa dashboard Checkout:

~~~text
Thời điểm T1:
  Pipeline A GET → resourceVersion = 17
  Pipeline B GET → resourceVersion = 17

Thời điểm T2:
  Pipeline B PUT với resourceVersion = 17 → 200, server tăng version

Thời điểm T3:
  Pipeline A PUT với resourceVersion = 17 → 409 Conflict (stale)
~~~

### Không xử lý 409 bằng retry mù

Nếu nhận `409` khi PUT:

1. Dừng update cho dashboard đó.
2. GET lại resource mới nhất.
3. Xem diff giữa **desired state**, **server state hiện tại**, và **snapshot ban đầu**.
4. Xác minh có thay đổi đồng thời từ Grafana UI, Git Sync, Terraform hay pipeline khác không.
5. Nếu thay đổi không xung đột và owner phê duyệt, rebase desired spec và dùng resourceVersion mới.
6. Nếu không thể merge an toàn, đánh dấu conflict cho người duyệt.
7. Không bỏ `metadata.resourceVersion` để “lách” conflict hoặc tự động ghi đè.

### `resourceVersion` và `generation` khác nhau

| Trường | Khi nào đổi | Có dùng làm điều kiện chống stale PUT? |
|---|---|---|
| `metadata.resourceVersion` | Bất cứ thay đổi nào của resource, kể cả metadata/status | **Có** |
| `metadata.generation` | Thay đổi `spec` | Không thay resourceVersion |
| Classic `spec.version` | Dashboard history/version model | Không dùng thay resourceVersion của Resource API |

**Quy tắc:** coi `resourceVersion` là opaque string do server cấp; không cộng 1, không tái sử dụng giữa environments, không dùng làm dashboard UID.

## 17. Legacy Dashboard API: vẫn cần khi vận hành bản cũ

Với Grafana trước phiên bản hỗ trợ Resource API, một API workflow quen thuộc:

~~~text
GET  /api/dashboards/uid/checkout-red
POST /api/dashboards/db
~~~

Legacy save body có dạng:

~~~json
{
  "dashboard": {
    "id": null,
    "uid": "checkout-red",
    "title": "Checkout | Service | RED overview",
    "schemaVersion": 41,
    "panels": [],
    "templating": {"list": []},
    "time": {"from": "now-1h", "to": "now"}
  },
  "folderUid": "checkout-team",
  "overwrite": false,
  "message": "Initial dashboard import"
}
~~~

`id: null` thường được dùng khi tạo dashboard; `overwrite: false` yêu cầu không ghi đè dashboard đã tồn tại. Legacy API có những quy tắc kiểm tra `id`, `uid`, `version` và conflict riêng; **đừng áp dụng nguyên mã lỗi hoặc concurrency contract của Resource API mới** cho legacy API.

### Mapping legacy → resource

| Legacy `/api` | Resource `/apis` | Ghi chú |
|---|---|---|
| `GET /api/dashboards/uid/{uid}` | `GET .../v1/.../dashboards/{metadata.name}` | Response shape khác |
| `POST /api/dashboards/db` | `POST .../v1/.../dashboards` để Create | Body khác |
| Cùng endpoint `POST .../db` để update | `PUT .../v1/.../dashboards/{name}` | Thay đổi phương thức |
| `dashboard` object | `spec` classic object | Phải bỏ lớp bọc legacy |
| `folderUid` | `metadata.annotations["grafana.app/folder"]` | Giá trị là UID folder |
| `overwrite` boolean | `resourceVersion` và create/update semantics | Không có mapping 1:1 |
| Legacy history endpoints | Resource History HTTP API | Khác định danh version |

### Không đồng nhất mã lỗi

Một legacy save có thể trả `412 Precondition Failed` khi dashboard version/name/plugin bị mismatch. Với resource API mới, tài liệu Dashboard API liệt kê `409 Conflict` cho stale update hoặc UID trùng lúc create. Client cần **phân nhánh theo API generation**, không dùng cùng một handler “412 hoặc 409 đều retry ngay”.

### Khi nào tiếp tục dùng legacy?

- Server chưa lên Grafana 12.
- Tính năng chưa có resource API tương đương hoặc tổ chức đang chạy migration.
- Tooling được thử nghiệm và khóa cho một phiên bản cũ.

Tuy nhiên, từ Grafana 13, dự án mới nên ưu tiên `/apis` có contract ổn định thay vì mở rộng phụ thuộc `/api` deprecated.

## 18. API compatibility là bảng quyết định, không phải đoán URL

~~~mermaid
flowchart TD
    START["Pipeline chọn API"] --> V{"Grafana server >= 12?"}
    V -->|"Không"| OLD["Sử dụng legacy API của bản server hiện tại"]
    V -->|"Có"| SC{"Định dạng dashboard nguồn?"}
    SC -->|"Classic JSON"| NEW1["Resource Dashboard API v1"]
    SC -->|"Schema v2"| NEW2["Resource Dashboard API v2"]
    NEW1 --> S["Kiểm tra /swagger + namespace + permissions"]
    NEW2 --> S
    S --> GET["GET/List read-only"]
    GET --> VALID{"Có conversion error/shape mismatch?"}
    VALID -->|"Có"| STOP["Dừng để sửa schema hoặc chọn storedVersion"]
    VALID -->|"Không"| READY["Lập kế hoạch create/update có resourceVersion"]
    OLD --> LEGACY["Dùng body legacy; lên kế hoạch migrate"]
~~~

### Ví dụ chọn phương án

| Case | Server | Source JSON | API phù hợp |
|---|---|---|---|
| A | Grafana 11.x | Classic `dashboard` | Legacy |
| B | Grafana 12.x | Classic export | `/apis/dashboard.grafana.app/v1` |
| C | Grafana 13.x | Classic export | `/apis/dashboard.grafana.app/v1` |
| D | Grafana 13.x | Schema v2 | `/apis/dashboard.grafana.app/v2` |
| E | Grafana Cloud stack | Schema v2 | `v2` với namespace `stacks-<ID>` của stack |
| F | Blog dùng v1beta1 | Classic JSON | Ưu tiên v1 stable sau khi kiểm tra server |
| G | Classic JSON nhưng muốn dùng v2 | Chưa convert/validate | Không gửi thẳng classic vào v2 `spec` |

**Điểm khó:** có API v1 trên Grafana 13 không nghĩa dashboard chỉ hỗ trợ Grafana v1. API v1 là schema classic **trên một server mới**.

## 19. Đọc chéo v1/v2 và kiểm tra lỗi conversion

Grafana có thể trả cùng dashboard qua hai endpoints:

~~~text
GET /apis/dashboard.grafana.app/v1/namespaces/default/dashboards/checkout-red
GET /apis/dashboard.grafana.app/v2/namespaces/default/dashboards/checkout-red
~~~

Nếu dashboard đang lưu theo classic và yêu cầu v2, Grafana thực hiện conversion khi đọc. Không phải mọi plugin/options đều luôn chuyển đổi thành công.

### Response conversion failure minh họa

~~~json
{
  "kind": "Dashboard",
  "apiVersion": "dashboard.grafana.app/v2",
  "metadata": {"name": "checkout-red"},
  "spec": {},
  "status": {
    "conversion": {
      "failed": true,
      "storedVersion": "v1",
      "error": "CONVERSION_ERROR_DETAILS"
    }
  }
}
~~~

Đây là ví dụ mô tả kết quả; nội dung error/metadata thực tế khác nhau. Khi `status.conversion.failed = true`, **`spec` của response không hợp lệ để update**. Hãy đọc lại với version chỉ ra trong `storedVersion` (ví dụ v1), lưu evidence và xem plugin/options gây conversion failure.

### Quy trình migration schema an toàn

1. Backup resource ở **stored version** bằng GET.
2. Kiểm tra plugin panel types, datasource query models, variables, transformations, annotations.
3. Thử GET bằng target version và kiểm tra `status.conversion`.
4. Nếu conversion thành công, compare render/query output ở dashboard lab.
5. Nếu conversion thất bại, không PUT ngược `spec` trống hoặc tự xóa panels.
6. Ghi diff/chỉ tiêu chưa hỗ trợ, chọn giữ classic v1 nếu cần.
7. Chỉ chuyển production sau khi có người duyệt và rollback plan.

**Không nhầm:** schema conversion thành công về mặt JSON không chứng minh Prometheus query, Loki log panel hoặc Tempo trace links được render/truy vấn giống nhau. Phải test chức năng.

## 20. Đọc HTTP status theo đúng nguyên nhân

### Bảng cho Dashboard Resource API mới

| HTTP | Ý nghĩa từ tài liệu | Hành động khuyến nghị |
|---|---|---|
| `200 OK` | GET/List/Update/Delete thành công | Đọc response, verify nội dung |
| `201 Created` | Create thành công; PUT update có thể tạo mới | Với update-only, xem lại UID/namespace |
| `400 Bad Request` | JSON thiếu/sai field, hoặc Delete dashboard file-provisioned | Kiểm tra body/ownership |
| `401 Unauthorized` | Không xác thực hợp lệ | Kiểm tra token, host, auth type |
| `403 Forbidden` | Thiếu quyền, folder access hoặc quota tùy endpoint | Kiểm tra service account role, RBAC, folder |
| `404 Not Found` | Dashboard/folder không tồn tại tùy action | Phân biệt resource name, namespace, folder UID |
| `409 Conflict` | POST UID trùng; PUT có concurrent modification | GET lại, review diff; không overwrite mù |
| `422 Unprocessable Entity` | Không khớp dashboard schema | Kiểm tra v1/v2 và spec structure |

Các mã này là những trạng thái chính được tài liệu liệt kê; deployment/proxy có thể thêm 429/5xx hay các lỗi khác. Đừng suy rằng 403 có nghĩa resource chắc chắn tồn tại, hoặc 404 luôn nghĩa API không hỗ trợ — phải xem path và response body.

### Với 429 và 5xx

- `429` nếu có: tôn trọng rate limit/Retry-After theo backend, backoff có giới hạn.
- `500/502/503`: phân biệt Grafana/proxy/backend outage; retry chỉ khi tác vụ có **idempotency** và có xác minh trạng thái sau request.
- Timeout: với POST/PUT, request có thể đã thành công phía server dù client mất kết nối. **GET lại theo UID trước khi retry** để tránh thay đổi ngoài ý muốn.
- Nếu một API call thành công nhưng dashboard query No data: đó có thể là datasource UID/permissions/schema issue, không phải HTTP API create thất bại.

## 21. Sử dụng Swagger của instance thay vì chép ví dụ cũ

Trên Grafana 12+:

1. Mở Grafana instance thật và xác nhận server version.
2. Truy cập `<GRAFANA_URL>/swagger` theo quyền được cấp.
3. Chọn nhóm `dashboard.grafana.app/v1` hoặc `v2` phù hợp.
4. Kiểm tra endpoints `GET/POST/PUT/DELETE`, path params, namespace và schema.
5. Nếu cần folder, chọn `folder.grafana.app/v1`.
6. So sánh mô tả request body với artifact JSON đang có.
7. Chỉ thực hiện request read-only trước; POST/PUT trên lab sau khi owner phê duyệt.
8. Lưu version/URL docs đã tham chiếu trong change record.

### Alpha/beta và feature flags

Grafana API structure phân loại:

- **Alpha:** có thể biến đổi hoặc bị loại; không mặc định bật, chỉ phù hợp thử nghiệm.
- **Beta:** ổn định hơn alpha nhưng behavior có thể thay đổi.
- **GA:** endpoint ổn định; được bật mặc định.

Việc `GET` thấy một endpoint beta trên instance hiện tại không phải cam kết endpoint đó tồn tại và không thay đổi sau nâng cấp. Nếu buộc dùng beta, ghi rõ version pin và test plan.

### Khi Swagger không khả dụng

Nếu `/swagger` bị chặn bởi policy/proxy, dùng tài liệu đúng minor version, API docs được nội bộ phê duyệt và request read-only tới endpoint dự kiến. Không tự dò endpoint nhạy cảm hoặc thử POST/DELETE để “xem có hỗ trợ không”.

## 22. Grafana API permissions khác với quyền truy vấn dữ liệu

API dùng service account Bearer token (hoặc cơ chế auth được hỗ trợ). Tài liệu Dashboard Resource API nêu các actions như `dashboards:read`, `dashboards:create`, `dashboards:write`, `dashboards:delete` và scopes liên quan folder/dashboard.

| Tác vụ CI/CD | Quyền cần xét | Không mặc định cần |
|---|---|---|
| GET/List dashboard | `dashboards:read` | Datasource Edit/Admin |
| POST dashboard vào folder | `dashboards:create` và quyền cần với folder | Quyền Query mọi datasource |
| PUT dashboard | `dashboards:write`, quyền tài nguyên/folder | Org Admin toàn hệ |
| DELETE dashboard | `dashboards:delete` với scope phù hợp | Quyền sửa tất cả folders |
| Test panel queries | Datasource Query và backend authorization | Datasource Edit |
| Tạo folder | `folders:create` theo API/RBAC được hỗ trợ | Datasource Admin |

**Quan trọng:** một pipeline có quyền ghi dashboard JSON không tự được quyền Query Prometheus/Loki/Tempo trong mọi tenant. Ngược lại, người dùng được Query datasource không tự có quyền PUT dashboard resource. Kiểm tra cả hai khi smoke test.

### Service account tokens

- Dùng service account riêng cho workflow dashboards-as-code.
- Giới hạn quyền theo folder/dashboard resource khi có thể.
- Token được lưu bằng secret manager/CI variables bảo vệ, không commit vào repo.
- Không gắn token vào query parameter hoặc logs.
- Không dùng Grafana Admin token cho job chỉ tạo một dashboard lab.
- Khi tự quản lý nhiều organizations, xác minh token thực sự thuộc org/namespace mong muốn.

## 23. Trạng thái được quản lý (managed resources) và source of truth

Grafana có thể được quản lý bằng:

- **File provisioning:** nguồn JSON/files theo provider; server đồng bộ dashboard từ files.
- **Terraform hoặc IaC tool:** resource definitions được quản lý từ state/config.
- **Git Sync/as-code:** nguồn Git và metadata quản lý tương ứng.
- **Direct Resource API:** client HTTP tạo/đọc/chỉnh resource trực tiếp.

Một dashboard có thể được đánh dấu managed qua annotations như `grafana.app/managedBy`, `grafana.app/managerId` và các trường `grafana.app/sourcePath`, `sourceChecksum`, `sourceTimestamp`. Grafana tự tạo hoặc suy ra nhiều annotations quản lý; **không đặt bừa các annotation server-managed vào payload** để giả danh một manager.

### Ví dụ luồng ownership

~~~mermaid
flowchart LR
    G["Git repository"] --> CI["CI / Terraform / Git Sync"]
    CI --> API["Grafana Resource API"]
    API --> DB["Dashboard UID checkout-red"]
    DB --> R["Grafana render panels"]
    DB --> MET["Prometheus"]
    DB --> LOG["Loki"]
    DB --> TRA["Tempo"]
~~~

### Cần chọn ai là chủ sở hữu thay đổi

| Tình huống | Cách xử lý |
|---|---|
| Dashboard được file provision | Sửa file/provider source, không sửa trực tiếp trên server rồi để lần sync sau ghi đè |
| Dashboard do Terraform quản lý | Sửa Terraform config, xem plan và apply với state phù hợp |
| Dashboard do Git Sync quản lý | Sửa nguồn Git trong workflow được duyệt |
| Dashboard do API job quản lý | Ghi quy trình idempotent, GET/compare/PUT có resourceVersion |
| Dashboard sửa thủ công trên UI | Quy định có/không cho phép UI edits, thực hiện reconciliation rõ |

### Không dùng nhiều controllers cùng ghi một resource

Nếu Git Sync, Terraform và một API job đều PUT cùng `metadata.name`, chúng có thể liên tục ghi đè lẫn nhau hoặc tạo `409`. Thiết kế **một nguồn quản lý chủ đạo cho mỗi dashboard UID**; thao tác ngoại lệ phải được ghi nhận và reconcile vào nguồn đó.

## 24. File provisioning không cùng contract với Resource API

File provisioning của Grafana vẫn có ví dụ provider YAML:

~~~yaml
apiVersion: 1
providers:
  - name: app-dashboards
    orgId: 1
    folder: Application Dashboards
    type: file
    disableDeletion: false
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards
~~~

**Đừng nhầm `apiVersion: 1` trong provider YAML với `dashboard.grafana.app/v1`**. Hai thứ là **schema của hai cơ chế khác nhau**. Tệp provider YAML không được POST trực tiếp tới Dashboard Resource API.

### Ba lớp cấu hình

| Artifact | Chứa gì? | Cơ chế sử dụng |
|---|---|---|
| File provider YAML | `apiVersion: 1`, providers, folder, path | Grafana file provisioning |
| Classic dashboard JSON | `uid`, `title`, `panels`, `templating` | File provisioning hoặc `spec` Resource API v1 |
| Resource Dashboard JSON | `kind`, `apiVersion`, `metadata`, `spec` | HTTP `/apis/dashboard.grafana.app/v1/v2` |

Nếu dashboard được file provision, thay đổi bằng API có thể bị chặn hoặc bị provider ghi đè về trạng thái trên đĩa. Với Delete, tài liệu Dashboard Resource API nêu có thể trả 400 cho dashboard provisioned from a file.

### Không dùng body file provider làm API request

~~~json
{
  "apiVersion": 1,
  "providers": [{"name": "app-dashboards"}]
}
~~~

Đó không phải Resource Dashboard JSON, cũng không phải classic dashboard spec. Tách rõ tooling và định dạng từ lúc thiết kế repository.

## 25. Mẫu update script có kiểm soát (Bash + jq, dùng trong lab)

Đoạn sau minh họa **đọc tài nguyên hiện có, giữ full spec và resourceVersion, rồi sửa title**, thay vì gửi payload rút gọn. Cần `curl` và `jq` trên máy chạy lab. **Không chạy trên production nếu chưa phê duyệt; không tạo dashboard mới bằng script này.**

~~~bash
# Input do lab cung cấp; token lấy từ secret manager, không hard-code.
set -euo pipefail
export GRAFANA_URL="https://grafana.example.org"
export GRAFANA_NAMESPACE="default"
export DASHBOARD_UID="checkout-red"
# GRAFANA_TOKEN đã được cấp trong môi trường shell an toàn.
: "${GRAFANA_TOKEN:?Missing GRAFANA_TOKEN from secret manager}"

BASE="$GRAFANA_URL/apis/dashboard.grafana.app/v1/namespaces/$GRAFANA_NAMESPACE/dashboards"

# Chỉ đọc; fail nếu dashboard không tồn tại hoặc token không có quyền.
curl -fsS \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Accept: application/json" \
  "$BASE/$DASHBOARD_UID" > current.json

# Kiểm tra đúng UID và conversion status.
jq -e --arg uid "$DASHBOARD_UID" \
  '.metadata.name == $uid and (.metadata.namespace == env.GRAFANA_NAMESPACE) and (.metadata.resourceVersion != null) and (.status.conversion.failed != true)' \
  current.json

# Xây PUT body mới từ toàn bộ spec của GET và giữ resourceVersion.
# Không chuyển lại status, internal metadata.uid, generation, managedFields.
jq --arg title "Checkout | Service | RED overview (reviewed)" '
  {
    metadata: {
      name: .metadata.name,
      resourceVersion: .metadata.resourceVersion,
      annotations: {
        "grafana.app/folder": .metadata.annotations["grafana.app/folder"],
        "grafana.app/message": "Review dashboard title"
      }
    },
    spec: (.spec | .title = $title)
  }
' current.json > update.json

# Đây là thao tác ghi: chỉ chạy khi diff được duyệt.
# Với update-only, chỉ chấp nhận 200; 201 là create ngoài dự kiến.
HTTP_CODE=$(curl -sS -o response.json -w '%{http_code}' \
  -X PUT \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  --data-binary @update.json \
  "$BASE/$DASHBOARD_UID")
if [ "$HTTP_CODE" != "200" ]; then
  echo "PUT returned HTTP $HTTP_CODE; stop and investigate."
  exit 1
fi
echo "Update succeeded (HTTP 200); perform GET readback."
~~~

### Lưu ý về ví dụ

- `current.json` và `update.json` là **tệp lab do script mẫu tạo**, không phải các file mà worker đang chỉnh.
- Script dừng nếu status PUT không phải 200, gồm cả 201 unexpected upsert và 409 conflict; tuy nhiên nó **chưa tự động revert** thay đổi đã ghi hoặc đánh giá diff để phê duyệt. Một pipeline production cần check diff, logging redacted, error handling, concurrency control và rollback chặt hơn.
- Nếu dashboard không có folder annotation, phải xử lý trường hợp giá trị null theo schema/version; không đặt chuỗi `"null"` làm folder UID.
- Không coi `jq` là trình chuyển schema classic→v2; nó chỉ sửa JSON.
- `curl -fsS` có thể không in đầy đủ error body ở một số phiên bản; khi debug phải lưu HTTP status/body theo cách không lộ token.
- Script mẫu giả định GET trả classic `spec` hợp lệ và `resourceVersion`; nếu có `status.conversion.failed`, dừng.

### Bước kiểm tra sau PUT

~~~bash
curl -fsS \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Accept: application/json" \
  "$BASE/$DASHBOARD_UID" \
  | jq '{name: .metadata.name, resourceVersion: .metadata.resourceVersion, generation: .metadata.generation, title: .spec.title, conversion: .status.conversion}'
~~~

Khi kiểm thử, **resourceVersion** thường thay đổi sau PUT thành công, còn generation chỉ tăng khi `spec` đổi. Kỳ vọng nội dung title đã lưu đúng và dashboard render được.

## 26. Idempotency, retries và sự khác nhau giữa 200/201/409

**Idempotent reconcile** nghĩa chạy lại pipeline với cùng desired state không tạo thêm dashboard, không thay UID/folder vô lý và không đè thay đổi chưa duyệt.

### Pseudocode

~~~text
target = (Grafana_URL, namespace, dashboard_name, api_version)
desired_spec = verified dashboard JSON in chosen schema

GET target
  nếu 200:
    nếu status.conversion.failed: STOP
    diff current.spec với desired_spec, bỏ server-owned fields
    nếu không thay đổi: REPORT NOOP
    nếu có diff:
      review/approve
      PUT với current.metadata.resourceVersion
      nếu 200: GET lại và VERIFY
      nếu 409: GET lại, review conflict, không retry mù
      nếu 201: REPORT UNEXPECTED CREATE và STOP
  nếu 404:
    chỉ khi policy cho phép CREATE:
      POST vào collection với metadata.name đúng
      nếu 201: GET lại VERIFY
      nếu 409: kiểm tra race/conflict
    nếu update-only: STOP
  nếu 401/403: STOP + kiểm tra auth/RBAC
  nếu 5xx/timeout: xác minh trạng thái bằng GET trước retry
~~~

### Kỳ vọng khi chạy lại

| Lần chạy | Trạng thái | Hành động đúng |
|---|---|---|
| Lần đầu, chưa tồn tại | Create được phê duyệt | POST → 201, GET verify |
| Chạy lại không có thay đổi | Same desired spec | NOOP, không PUT vô ích |
| Có thay đổi đã duyệt | Resource tồn tại | GET, diff, PUT với version, GET verify |
| Hai job chạy đồng thời | Stale resourceVersion | 409 và yêu cầu reconcile |
| Pipeline mất mạng sau POST | Có thể server đã tạo | GET trước khi POST lại |
| Đổi namespace sai | Không thấy resource cũ | STOP, không tự tạo bản sao ở namespace khác |

Đừng dùng timestamp mới hoặc ID ngẫu nhiên mỗi lần chạy để chống xung đột. Điều đó biến reconcile thành quá trình liên tục tạo mới, làm hỏng links và dashboard history.

## 27. Resource History API và rollback

Với resource API ổn định, Grafana có **Resource history HTTP API** cho lịch sử resource, thay cho legacy Dashboard Versions API.

### Khác định danh version

| Legacy Dashboard Versions | Resource History |
|---|---|
| `/api/dashboards/uid/{uid}/versions` | List history qua collection endpoint và selectors |
| `version` của dashboard | `metadata.generation` thường được dùng để liên hệ với số version legacy |
| Read version by number | Read historical resource bằng `resourceVersion` |

### Các dạng truy vấn tài liệu chính thức nêu

~~~text
GET /apis/dashboard.grafana.app/v1/namespaces/default/dashboards?labelSelector=grafana.app/get-history=true&fieldSelector=metadata.name=checkout-red

GET /apis/dashboard.grafana.app/v1/namespaces/default/dashboards/checkout-red?resourceVersion=RESOURCE_VERSION
~~~

Các query strings là **mẫu diễn giải**, cần URL encode đúng khi gọi từ client. Mỗi lịch sử có resourceVersion riêng; không dùng dashboard generation làm query parameter `resourceVersion`.

### Rollback sau một PUT sai

1. Dừng mọi writer khác đối với dashboard UID.
2. Đọc **phiên bản hiện tại** và lấy resourceVersion mới nhất.
3. Tìm `spec` version cũ bằng Resource History hoặc Git commit đã duyệt.
4. So sánh version cũ với trạng thái hiện tại, đặc biệt folder, permissions, datasource UIDs.
5. Tạo **desired spec rollback**, dùng resourceVersion hiện tại trong PUT để tránh ghi đè mù.
6. GET verify, kiểm tra `status.conversion` và render dashboard.
7. Smoke test các panels Prometheus/Loki/Tempo, links, variables, annotations.
8. Ghi rollback reason và cập nhật source of truth.

**Không** gửi lại một response lịch sử nguyên vẹn gồm `metadata.uid`, `managedFields`, `status`, `generation` và resourceVersion cũ: đó là metadata server-owned/stale. Chỉ trích xuất `spec` mong muốn, tạo PUT body hợp lệ với resourceVersion hiện tại.

### Lịch sử không tự khôi phục dữ liệu metrics/logs/traces

Rollback dashboard chỉ phục hồi cấu hình panels/queries. Nếu Prometheus/Loki/Tempo đã hết retention, trace bị sampling loại, hoặc datasource token không còn quyền, rollback không làm dữ liệu quay lại.

## 28. Nâng cấp từ Grafana 11 sang 12/13: quy trình migration

### Pha A — Kiểm kê

1. Xác nhận Grafana server versions ở dev/staging/prod.
2. Kiểm kê jobs đang gọi `/api/dashboards/db`, `/api/dashboards/uid/...`.
3. Ghi owner, datasource UIDs, folder UIDs và dashboard UIDs.
4. Kiểm kê schema của dashboard JSON (classic hay v2).
5. Ghi plugins/transformations và query data source versions.
6. Sao lưu definitions và xem lịch sử/permissions.

### Pha B — Đọc API mới (Grafana 12+)

7. Mở `/swagger` trên từng Grafana instance.
8. Chọn `dashboard.grafana.app/v1` với classic JSON hiện có.
9. Xác định namespace cho từng organization/Cloud stack.
10. Thử GET/List read-only, so sánh UID/folder/tags.
11. Kiểm tra `status.conversion.failed` khi thử v2.
12. Không update production ở giai đoạn này.

### Pha C — Chuyển request contract

13. Bỏ wrapper legacy `dashboard`/`folderUid`/`overwrite`.
14. Đưa classic object vào `spec`, folder vào `metadata.annotations["grafana.app/folder"]`.
15. Đặt `metadata.name` trùng UID dashboard mong muốn.
16. Chuyển Create sang POST collection; Update sang PUT resource URL.
17. Bổ sung GET/`resourceVersion` để tránh stale updates.
18. Cập nhật HTTP error handling: 409/422 của API mới.
19. Không ép classic JSON sang schema v2 khi chưa có migration tool/validation.

### Pha D — Thử nghiệm

20. Dựng dashboard candidate trong namespace/folder lab.
21. Kiểm thử POST/GET/PUT, list pagination, 409, 422 (bằng payload lab).
22. Test dashboards dùng variables Multi/All, data links, library panels, annotations.
23. Kiểm tra queries tới Prometheus/Loki/Tempo từ UI.
24. Kiểm tra RBAC/folder inheritance, datasource Query và tenant access.
25. So sánh dashboard screenshot/query data trước–sau.

### Pha E — Triển khai

26. Review diff, lưu payload gốc và rollback plan.
27. Chỉ một writer thay đổi một UID tại một thời điểm.
28. Triển khai theo từng dashboard hoặc nhóm nhỏ.
29. Xác minh mã 200/201 đúng kỳ vọng, GET readback.
30. Theo dõi query errors và feedback từ on-call.
31. Giữ legacy client như rollback option trong thời gian chuyển tiếp nếu policy cho phép.
32. Chỉ ngừng legacy client sau khi xác minh API mới trên những workloads thực tế.

## 29. Ảnh hưởng đến metrics/logs/traces sau khi API ghi thành công

Một PUT 200 chỉ cho thấy dashboard resource đã được Grafana chấp nhận. Nó **không bảo đảm dashboard đang chạy query đúng**.

| Phần dashboard | Kiểm thử sau import/migration | Dấu hiệu lỗi |
|---|---|---|
| Prometheus panels | Metric name, datasource UID, PromQL, $__rate_interval | No data, wrong service, parse error |
| Loki logs | LogQL selectors, JSON parser, datasource UID | Không có logs hoặc lộ logs ngoài scope |
| Tempo traces | TraceQL/links, datasource UID, trace IDs | Không tìm được trace, sai tenant, broken links |
| Variables | Names, queries, All/Multi, dependencies | Biến trống, query filter sai |
| Transformations | Field names, joins, calculations, Reduce | Mất cột, sai error ratio |
| Data links | Target dashboard UID, values, time range | Điều hướng sang sai dashboard |
| Library panels | References và permissions | Panel mất/không thể đọc |
| Annotations | Datasource và time range | Không thấy deploy/incident markers |
| Grafana Alerting | Rules/evaluation riêng | Không suy từ dashboard mà alert đã update |
| Permissions | Folder Dashboard access, datasource Query | 403 ở UI hoặc panels |

### Ví dụ PromQL có variables

~~~promql
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Nếu JSON import đổi `templating.list` thành `variables` không đúng schema, panel có thể hiển thị chuỗi biến chưa nội suy hoặc query sai. Đó là lỗi **schema/variable migration**, không phải lỗi Prometheus server.

### Kiểm tra trace correlation

- Prometheus exemplar vẫn lấy đúng trace ID?
- Loki derived fields còn regex/target Tempo đúng?
- Data links giữ time range và biến service?
- Tempo sampling/retention có làm trace không còn truy vấn được?

Không viết kết luận “API migration làm mất trace” chỉ vì trace không tìm thấy; cần kiểm tra nguồn dữ liệu và retention độc lập.

## 30. Troubleshooting API resource: tìm đúng lỗi trước khi sửa

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra / hướng xử lý |
|---|---|---|
| `/apis` trả 404 trên Grafana 11 | Server chưa hỗ trợ API mới | Kiểm tra version, dùng legacy API phù hợp |
| GET collection `/apis` 401 | Token thiếu/sai, proxy yêu cầu auth | Xác minh service account và header |
| GET collection `/apis` 403 | Thiếu `dashboards:read` hoặc scope | Kiểm tra RBAC/org/folder |
| POST trả 422 | Gửi classic JSON vào v2 hoặc schema không phù hợp | Chọn API v1/classic hoặc chuyển v2 đúng cách |
| POST trả 400 | Payload thiếu `metadata`/`spec` hoặc JSON không hợp lệ | Validate body với Swagger |
| POST trả 409 | UID trùng | GET resource đã có, chọn update nếu phù hợp |
| PUT trả 409 | Resource thay đổi sau lần GET | Lấy resourceVersion mới và review diff |
| PUT trả 201 ngoài dự kiến | UID không tồn tại, không gửi resourceVersion | Dừng pipeline update-only; kiểm tra namespace/UID |
| PUT trả 404 | Folder annotation trỏ UID không tồn tại | GET Folder API, sửa folder UID |
| GET resource 404 | Sai namespace hoặc dùng `metadata.uid` | Dùng `metadata.name` và namespace đúng |
| GET v2 200 nhưng `spec` bất thường | `status.conversion.failed` | Đọc theo `storedVersion` |
| Dashboard sau PUT mất panels | Gửi spec rút gọn thay full spec | Restore từ backup/Git/history, test lại |
| Dashboard sau PUT nằm sai folder | `grafana.app/folder` sai | Kiểm tra folder UID annotation và quyền |
| PUT bị 403 | Service account thiếu write/folder permission | Kiểm tra scopes và ownership |
| DELETE báo 400 file-provisioned | Dashboard do file provider quản lý | Sửa source-of-truth, không cưỡng ép delete |
| Một số dashboard không được List | Chưa paginate hoặc thiếu quyền | Dùng `metadata.continue` và RBAC |
| Pipeline cứ cập nhật mỗi lần chạy | Diff gồm server-owned metadata/timestamps | Chỉ so desired `spec` và annotations thực sự quản lý |
| Pipeline tạo bản sao sau đổi tên | Đổi UID theo title mỗi lần | Giữ `metadata.name` ổn định |
| Dashboard khác org bị thay | Namespace/org token sai | Kiểm tra org ID, namespace và token scope |
| Swagger và ví dụ blog khác nhau | Khác Grafana version/API stability | Ưu tiên Swagger của instance + docs version tương ứng |
| Dashboards mất thay đổi sau Git Sync | Hai nguồn ghi cùng resource hoặc reconcile | Chỉ một source-of-truth, xem managed annotations |
| JSON hợp lệ nhưng Time series No data | Query/datasource UID/variable mismatch | Inspect/Explore, test telemetry |
| Tempo link mở sai | Data link target UID/variable hoặc tenant mismatch | So query parameters, datasource và scope |
| Resource PUT 200 nhưng Viewer 403 | Folder/dashboard permissions | Test Viewer và folder inheritance |
| Resource PUT 200 nhưng panel Query 403 | Datasource Query/backend permission | Test nguồn Prometheus/Loki/Tempo riêng |
| Update bị timeout, retry tạo rác | Không kiểm tra trạng thái sau timeout | GET theo UID trước retry |
| Lịch sử dashboard không khôi phục đúng | Dùng resourceVersion/generation nhầm | Dùng Resource history, đưa spec lịch sử vào PUT có version hiện tại |
| API v2 chưa hiểu plugin panel | Query schema/plugin transformation không tương thích | Giữ v1 hoặc sửa ở lab sau conversion review |
| API không có một hành động legacy cũ | Chưa có 1:1 replacement | Xem migration guide, dùng legacy phần chưa được thay thế |

### Quy trình gỡ lỗi theo năm lớp

1. **Transport/auth:** URL/host, TLS, token, HTTP 401/403.
2. **API compatibility:** server version, group/version, namespace, Swagger.
3. **Resource identity/shape:** metadata.name, folder UID, spec v1/v2, resourceVersion.
4. **Ownership/concurrency:** file provisioning, Git Sync, Terraform, 409 conflicts.
5. **Runtime/telemetry:** panel queries, datasource permissions, variables, retention và render.

Không xử lý lỗi lớp 2 bằng cách thay đổi PromQL, và không xử lý lỗi lớp 5 bằng cách sửa token/API route nếu GET/PUT đã đúng.

## 31. Ma trận kiểm thử tương thích theo phiên bản và thao tác

| ID | Scenario | Dự kiến / tiêu chí PASS |
|---|---|---|
| V01 | Grafana 11 + `/apis/dashboard.grafana.app/v1` | Không dựa vào API chưa hỗ trợ; chọn legacy |
| V02 | Grafana 12 + classic JSON | Chọn v1 resource schema |
| V03 | Grafana 13 + classic JSON | Chọn `/apis` v1 thay vì tạo phụ thuộc `/api` mới |
| V04 | Grafana 13 + schema v2 | Chọn `/apis` v2 và validate `elements/layout` |
| V05 | API beta thấy trên blog | Không mặc định beta là production contract |
| V06 | Self-managed org ID 1 | Namespace `default` |
| V07 | Self-managed org ID 3 | Namespace `org-3` |
| V08 | Grafana Cloud stack | Namespace `stacks-<ID>` đúng stack |
| V09 | GET bằng `metadata.name` | Tìm thấy đúng resource |
| V10 | GET bằng `metadata.uid` nội bộ | Không dùng định danh này làm URL |
| V11 | POST dashboard mới | 201; GET verify đúng UID/folder |
| V12 | POST cùng UID | 409; không tự tạo bản sao |
| V13 | PUT cùng resourceVersion hiện tại | 200, `spec` cập nhật đúng |
| V14 | PUT với resourceVersion stale | 409, dừng và review diff |
| V15 | PUT không RV vào UID không có | Có thể 201; pipeline update-only phải chặn |
| V16 | Classic spec gửi qua v2 | Kiểm tra lỗi 422/schema mismatch và không ghi |
| V17 | Read cross-version conversion | Xem `status.conversion.failed`; fallback `storedVersion` |
| V18 | List nhiều hơn limit | Dùng continue token đủ tất cả trang |
| V19 | Folder UID không tồn tại | Không tự chọn folder khác; xử lý 404 |
| V20 | Resource được file-provision | Không xóa/bỏ source-of-truth bằng API tùy tiện |
| V21 | Hai writers cùng sửa | Chỉ một bản cập nhật hợp lệ, xử lý 409 an toàn |
| V22 | Rollback spec từ history | PUT dùng resourceVersion hiện tại, GET verify |
| V23 | Viewer mở dashboard sau migrate | Có quyền View và datasource Query đúng |
| V24 | Prometheus variable/metric | Truy vấn đúng environment/service, không thiếu series |
| V25 | Loki LogQL/derived fields | Logs và trace links đúng datasource/tenant |
| V26 | Tempo TraceQL/link | Có kết quả đúng nếu trace tồn tại trong retention |
| V27 | Link Dashboard/Panel | UID đích, biến và time range giữ nguyên |
| V28 | Rerun pipeline không đổi | NOOP, không tăng version không cần thiết |
| V29 | Token expired | 401 được phân loại auth, không retry PUT vô hạn |
| V30 | API request timeout | GET trạng thái trước khi retry Create/Update |

### Định nghĩa PASS

Test chỉ PASS nếu **kết quả HTTP đúng**, **resource metadata/spec đúng**, **dashboard render được** và **quyền/datasource có hành vi như dự kiến**. Với test lỗi cố ý, PASS nghĩa client nhận diện và **không gây ghi đè ngoài ý muốn**.

## 32. Bài thực hành: API resource cho dashboard Grafana qua hai schema

**Môi trường lab:** một Grafana 12+ (ưu tiên version mới đã kiểm thử), service account có quyền trong folder lab, một Prometheus datasource; Loki/Tempo tùy chọn. Có CLI `curl` và `jq` trên máy lab. Sử dụng dữ liệu không nhạy cảm. Không thử DELETE/PUT phá hoại lên dashboard production.

### Pha A — Kiểm tra server, namespace và quyền

1. Ghi Grafana version, edition và base URL của lab.
2. Mở `/swagger` trên cùng instance; xác minh Dashboard API v1/v2 có mặt.
3. Xác định namespace: `default`, `org-<ID>` hoặc `stacks-<ID>`.
4. Cấp service account token từ secret manager, không chép vào tài liệu.
5. Chạy GET read-only cho Dashboard collection với `limit=1`.
6. Ghi HTTP status và xem có `DashboardList.items` không.
7. Nếu 401/403, kiểm tra token/RBAC trước khi đổi URL.

### Pha B — Tạo folder có UID rõ ràng

8. Dùng Folder API v1 hoặc giao diện lab để tạo folder `API Practice`.
9. Ghi **folder UID** và phân biệt với title.
10. Kiểm tra quyền create/write dashboards trong folder.
11. Xác nhận folder trong đúng namespace.
12. Tránh tạo folder trùng ở org/stack khác.

### Pha C — Chuẩn bị classic dashboard

13. Trong Grafana UI lab, tạo dashboard tối giản gồm một panel Prometheus `up` hoặc một metric demo.
14. Tạo variable `service` nếu metric lab có label đó.
15. Export hoặc GET classic JSON đầy đủ của dashboard mẫu.
16. Kiểm tra `panels`, `templating.list`, `time` và `schemaVersion`.
17. Chọn UID mới `api-lab-classic` cho bản thực hành.
18. Tạo Resource API v1 body: `metadata.name`, `grafana.app/folder` và full `spec` classic.
19. Xác minh JSON parse được; không ghi secrets/datasource credentials.

### Pha D — Create và readback

20. Chạy POST `/apis/dashboard.grafana.app/v1/namespaces/{namespace}/dashboards`.
21. Xác nhận 201 Created; nếu 409 thì dừng và điều tra UID trùng.
22. GET `/dashboards/api-lab-classic`.
23. So `metadata.name` với UID đã chọn, không dùng `metadata.uid`.
24. So folder annotation, tags, title và panels.
25. Ghi `metadata.resourceVersion` và `metadata.generation`.
26. Mở dashboard từ UI và kiểm tra panel thật.

### Pha E — Update chống ghi đè

27. GET resource đầy đủ và giữ `resourceVersion` hiện tại.
28. Sửa một title hoặc tag có chủ đích, giữ nguyên full `spec` còn lại.
29. PUT với `metadata.resourceVersion` đúng.
30. Kỳ vọng 200 OK cho dashboard đã tồn tại.
31. GET lại để xác nhận nội dung và resourceVersion thay đổi.
32. Thực hiện một update đồng thời giả lập với version cũ trong lab.
33. Kỳ vọng 409 Conflict, không tự bỏ resourceVersion để ghi đè.
34. Thực hiện bước GET lại, so diff và ghi quyết định merge/dừng.

### Pha F — So sánh v1 và v2

35. GET `api-lab-classic` qua v1 và v2.
36. Kiểm tra `status.conversion.failed` nếu có.
37. Đối chiếu các trường tương ứng: panels/elements, templating/variables, time/timeSettings.
38. Nếu conversion failed, đọc lại qua `storedVersion` và ghi chi tiết.
39. Không PUT spec v2 chưa được xác thực lên resource production.
40. Nếu lab có khả năng tạo schema v2, tạo **dashboard candidate khác UID** bằng v2 spec hợp lệ từ Grafana/tool tương thích.
41. Xem render của cả hai và so query output, variables, links.

### Pha G — Pagination, errors, rollback

42. Tạo thêm dashboards lab nếu được duyệt để kiểm tra List với `limit` nhỏ.
43. Lặp `continue` cho tới hết danh sách; ghi số UID duy nhất.
44. Kiểm tra resource history hoặc Git commit trước khi rollback.
45. Rollback một thay đổi title bằng spec cũ **với resourceVersion hiện tại**.
46. GET lại, kiểm tra dashboard render.
47. Nếu thử 422 hoặc 404, dùng payload/UID sai trong **lab cô lập**, không ghi vào production.
48. Không chạy DELETE nếu chưa có phê duyệt và phương án restore.

### Pha H — Bàn giao và ghi chép

49. Chạy ma trận V01–V30, đánh dấu PASS/FAIL/NOT APPLICABLE.
50. Ghi Grafana server version, API group/version, namespace, dashboard UID, folder UID.
51. Lưu request/response đã redacted (không chứa token) và result của GET readback.
52. Ghi Swagger/docs URL và version dùng trong triển khai.
53. Viết runbook xử lý 409 stale update, 422 schema mismatch, 403 quyền.
54. Xác định một source-of-truth duy nhất cho dashboard UID.
55. Bàn giao rollback plan, người phê duyệt và các hạn chế còn lại.

### Bằng chứng cần nộp

| Hạng mục | Tiêu chí |
|---|---|
| Server/API compatibility | Ghi đúng Grafana version và chọn v1/v2 theo schema |
| Namespace | Đúng org/stack, không lẫn tenant dữ liệu |
| UID mapping | Dùng `metadata.name`, không nhầm `metadata.uid` |
| Folder | Dùng annotation với folder UID hợp lệ |
| Auth | Service account scope tối thiểu, không lộ token |
| Classic/v2 schema | Mỗi body validate với version tương ứng |
| Create/Update | 201 và 200 đúng mục đích |
| ResourceVersion | Có test 409 và xử lý an toàn |
| Conversion | Có kiểm tra `status.conversion.failed` |
| Pagination | Không bỏ sót `continue` |
| Query behavior | Prometheus/Loki/Tempo đúng sau import |
| Rollback | Dùng desired spec từ bản cũ và version hiện tại |
| GitOps ownership | Có nguồn quản lý chính, không multi-writer |
| Handover | Có evidence redacted, test matrix và runbook |

## 33. Case study: pipeline từ legacy chuyển thẳng sang API mới và tạo nhầm dashboard

**Bối cảnh giả định:** một công ty có Grafana 11 ở staging và Grafana 13 ở production. CI dùng legacy `/api/dashboards/db` với payload classic. Khi nâng hệ thống, engineer đổi đường dẫn thành `/apis/dashboard.grafana.app/v1/namespaces/default/dashboards` nhưng giữ nguyên body và logic retry.

### Bước 1 — Nhận diện lỗi

Legacy request:

~~~http
POST /api/dashboards/db
Content-Type: application/json

{"dashboard":{"uid":"checkout-red","title":"Checkout RED"},"folderUid":"checkout-team","overwrite":true}
~~~

Resource API request bị nhầm:

~~~http
POST /apis/dashboard.grafana.app/v1/namespaces/default/dashboards
Content-Type: application/json

{"dashboard":{"uid":"checkout-red","title":"Checkout RED"},"folderUid":"checkout-team","overwrite":true}
~~~

**Nguyên nhân:** Resource API chờ `metadata` và `spec`, không chấp nhận contract wrapper legacy.

### Bước 2 — Một sửa lỗi chưa đủ

Engineer chuyển JSON vào `spec`, nhưng script PUT dùng URL kết thúc bằng internal `metadata.uid`. Resource cần sửa không được tìm thấy. Vì script không giữ `resourceVersion`, một PUT tại URL UID khác có khả năng tạo resource mới (201) thay vì update resource cũ.

### Bước 3 — Cách khắc phục đúng

1. Lấy server version và namespace của đúng tổ chức.
2. Chọn `dashboard.grafana.app/v1` vì dữ liệu nguồn là classic.
3. GET dashboard đã tồn tại bằng **metadata.name/Grafana UID**.
4. Tạo request `metadata.name`, `resourceVersion`, `annotations.grafana.app/folder` và full `spec`.
5. PUT URL bằng đúng `metadata.name`, yêu cầu status 200 với update-only.
6. Nếu 409, review concurrent edits; nếu 201, coi là unexpected create.
7. GET sau PUT, xác minh folder UID/panels/tags/variables và quyền.
8. Chạy smoke test các Prometheus/Loki/Tempo panels.

### Bài học rút ra

Không thể “migrate API” bằng **chỉ thay hostname/URL**. Cần migrate cả HTTP method, body schema, resource identifiers, concurrency semantics, error handling và quy trình kiểm thử.

## 34. Câu hỏi tự đánh giá

1. Vì sao Grafana version, API version và dashboard `schemaVersion` là ba thứ khác nhau?
2. Grafana 11 có thể dùng Dashboard Resource API v1 theo tài liệu hiện hành không?
3. Từ Grafana 13, legacy `/api` ở trạng thái gì? Có bị vô hiệu hóa ngay không?
4. Khi nào nên chọn `dashboard.grafana.app/v1`?
5. `dashboard.grafana.app/v2` khác v1 ở những trường `spec` nào?
6. Vì sao không dùng `v1beta1` chỉ vì một blog đã hướng dẫn như vậy?
7. Namespace `default`, `org-<ID>` và `stacks-<ID>` áp dụng với loại triển khai nào?
8. Grafana namespace có giống Kubernetes namespace hoặc Loki tenant không?
9. Trường nào dùng ở đoạn cuối API resource URL: `metadata.name` hay `metadata.uid`?
10. `metadata.uid` dùng để làm gì? Vì sao không phải dashboard UID?
11. `metadata.resourceVersion` khác `metadata.generation` ra sao?
12. `spec.version` của classic dashboard có thay thế resourceVersion được không?
13. API v1 yêu cầu body khác legacy `/api/dashboards/db` như thế nào?
14. Giá trị `folderUid` cũ được biểu diễn ra sao trong Resource API?
15. Vì sao phải tạo/kiểm tra folder trước khi POST Dashboard?
16. Khi nào dùng POST collection, khi nào dùng PUT object?
17. Vì sao PUT không có resourceVersion cần được kiểm tra trạng thái 201?
18. Nếu POST trả 409, pipeline nên làm gì thay vì tạo UID có hậu tố?
19. Nếu PUT trả 409, vì sao không được retry mù?
20. Vì sao GET v2 trả HTTP 200 chưa chắc spec dùng được?
21. `status.conversion.storedVersion` dùng trong trường hợp nào?
22. List Dashboard trả `metadata.continue` có ý nghĩa gì?
23. Vì sao audit script không được chỉ đọc trang đầu?
24. Dashboard được file-provisioned có nên đổi qua direct API không?
25. Vì sao hai controllers cùng viết một UID gây rủi ro?
26. Resource History và legacy Dashboard Versions khác kiểu version identifier như thế nào?
27. Làm thế nào rollback spec lịch sử mà không gửi resourceVersion cũ?
28. Vì sao token `dashboards:write` không tự cho phép truy vấn Loki?
29. Vì sao PUT 200 không chứng minh panels Prometheus/Loki/Tempo đều hoạt động?
30. Khi API request timeout, vì sao phải GET theo UID trước khi retry?
31. Khi nào có thể giữ schema classic trên Grafana 13 mà không chuyển v2?
32. Những thông tin nào phải ghi trong change record để truy vết API compatibility?

## 35. Checklist trước khi phát hành dashboard qua API

1. **Biết version Grafana server:** không dựa vào docs mới khi target là Grafana 11.
2. **Chọn đúng API generation:** `/api` legacy hay `/apis` resource.
3. **Ưu tiên API stable:** v1 classic, v2 schema mới ở Grafana hỗ trợ.
4. **Khớp payload schema:** không gửi `dashboard` wrapper legacy vào `/apis`.
5. **Đúng namespace:** default, org-ID hoặc stacks-ID.
6. **Dùng metadata.name:** không lấy metadata.uid nội bộ làm API URL.
7. **Giữ dashboard UID ổn định:** tránh đứt links/runbooks và tạo bản sao.
8. **Xác minh folder UID:** annotation `grafana.app/folder` và quyền folder đúng.
9. **Có service account hạn quyền:** token được lưu trong secret store.
10. **GET trước PUT:** kiểm tra resource tồn tại và lấy resourceVersion.
11. **Có diff:** chỉ update khi spec/annotations dự kiến khác.
12. **Không round-trip server-owned fields:** tránh status/managedFields/metadata.uid/generation.
13. **Không làm mất panels:** dùng full spec hợp lệ, không dùng ví dụ JSON rút gọn để PUT production.
14. **Kiểm tra conversion:** `status.conversion.failed` trước khi dùng spec đọc chéo version.
15. **Xử lý 409 rõ ràng:** GET mới, review conflict, không overwrite mù.
16. **Phân biệt 200 và 201:** update-only không được âm thầm upsert.
17. **Phân biệt 400/422:** kiểm tra JSON shape và dashboard schema.
18. **Phân biệt 401/403/404:** auth, RBAC, folder, namespace và UID.
19. **List đủ trang:** xử lý `metadata.continue`.
20. **Không nhiều writers:** xác định một source-of-truth cho mỗi UID.
21. **Kiểm tra managed resource:** file provisioning, Terraform, Git Sync trước direct PUT.
22. **Có versioned backup:** Resource History/Git commit để rollback.
23. **Không xóa tùy tiện:** DELETE cần owner approval và restore plan.
24. **Smoke test UI:** dashboard render, variables và layout đúng.
25. **Smoke test telemetry:** Prometheus/Loki/Tempo đúng datasource/tenant.
26. **Smoke test liên kết:** Data links/exemplars/logs-to-traces giữ UID/time/variables.
27. **Kiểm tra phân quyền:** Viewer Dashboard View và Datasource Query độc lập.
28. **Kiểm tra hiệu năng:** refresh/query load và range khi đổi schema/plugins.
29. **Cập nhật tài liệu:** ghi version/namespace/API path/schema/UID/source-of-truth.
30. **Test trước production:** lab/staging, xử lý negative cases và có rollback đã duyệt.

**Ghi nhớ:** API tài nguyên Grafana gắn với **phiên bản server và định dạng dashboard**. Trên Grafana 12+, dùng `dashboard.grafana.app/v1` để làm việc với classic JSON và `v2` với schema mới; Grafana 13 đã deprecate `/api` cũ nhưng chưa tắt ngay. Tài nguyên được định danh bằng **`metadata.name`**, không phải `metadata.uid`; folder nằm trong annotation; `resourceVersion` bảo vệ khỏi ghi đè đồng thời. Đọc phiên bản thực tế qua Swagger, không cập nhật khi conversion thất bại, phân biệt Create và Update, xác minh lại dashboard cùng dữ liệu Prometheus/Loki/Tempo sau mỗi lần triển khai.

### Tài liệu tham khảo chính thức

- [Grafana — HTTP API reference](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/).
- [Grafana — New HTTP API structure, namespaces and metadata](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/apis/).
- [Grafana — Dashboard HTTP API: v1, v2, create, update, list and errors](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/).
- [Grafana — Folder HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/folder/).
- [Grafana — Migrate to the new Grafana APIs](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/apis-migration/).
- [Grafana — Resource History HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/resource-history/).
- [Grafana — API example: service accounts and dashboards](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/examples/create-api-tokens-for-org/).
- [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/).
- [Grafana — Datasources and dashboard queries](https://grafana.com/docs/grafana/latest/datasources/).
- [Grafana — Role-based access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/).
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).



