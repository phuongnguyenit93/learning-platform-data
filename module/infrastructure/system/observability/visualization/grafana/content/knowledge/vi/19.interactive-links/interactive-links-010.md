# Giới hạn action theo quyền, phạm vi ảnh hưởng và khả năng của panel

## 1. Vì sao một nút trên dashboard có thể nguy hiểm hơn một đường dẫn?

Một dashboard quan sát hệ thống có thể chỉ dùng để xem **requests/s**, **HTTP 5xx (%)**, **p95 latency** và logs. Nhưng khi thêm **action**, người xem có thể từ panel gửi một HTTP request đến một API có khả năng tạo ticket, ghi nhận xử lý, thay đổi cấu hình hoặc kích hoạt một quy trình vận hành. Bản chất tương tác đã thay đổi: từ **đọc dữ liệu** sang **yêu cầu hệ thống làm việc gì đó**.

Xét tình huống nhóm SRE theo dõi dịch vụ `checkout` tại production:

- Prometheus cho thấy HTTP 5xx tăng.
- Loki có logs `upstream timeout`.
- Tempo giúp xem các spans của request có `trace_id`.
- Một Table hiển thị `service`, `environment`, `instance`, `health_state` và `last_seen`.
- Một action được đặt tên **“Khởi động lại”** nằm cạnh mỗi hàng.

Nếu action lấy `service=checkout` nhưng không kiểm soát rõ `environment`, nó có thể ảnh hưởng toàn production chứ không chỉ một instance. Nếu backend không kiểm tra quyền, bất kỳ người nào có khả năng gửi request đều có thể vượt phạm vi tác giả dashboard dự định. Nếu dữ liệu của hàng đã cũ, action có thể áp lên đối tượng không còn tồn tại hoặc đã được thay bằng phiên bản khác.

Vì thế, chủ đề **“Giới hạn action theo quyền, phạm vi ảnh hưởng và khả năng của panel”** đòi hỏi ba câu hỏi độc lập:

1. **Ai có quyền thực hiện?** Quyền xem dashboard, quyền thấy nút, quyền gửi HTTP request và quyền được API chấp nhận có thể khác nhau.
2. **Một lần thực hiện ảnh hưởng đến đâu?** Một log event, một alert annotation, một instance, một service, một cluster hay cả môi trường production?
3. **Panel có thực sự hỗ trợ action phù hợp không?** Không phải visualization nào có data link cũng có action, và không phải phiên bản nào hỗ trợ cùng method/connection.

Bài thuộc chương **Liên kết tương tác** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module hướng dẫn thiết kế dashboards Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích, sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố.

### Kết quả mong đợi

Sau bài, người học có thể:

- Phân biệt **data link**, **panel action** và **Grafana Alerting**.
- Đánh giá **visualization support** trước khi tạo action.
- Chọn loại hành động và HTTP method phù hợp, biết giới hạn của Direct from browser và kết nối qua data source.
- Xây ma trận quyền theo **user × action × target × environment**.
- Thiết kế backend giới hạn blast radius, kiểm tra inputs, xác thực, phê duyệt và ghi audit.
- Ngăn tình trạng một field/variable/mapping sai khiến request tác động nhầm đối tượng.
- Chạy lab **read-only/dry-run** không thực hiện thay đổi trên production.
- Kiểm thử cả thành công, từ chối, dữ liệu cũ, No data, lỗi kết nối và hành vi trên từng phiên bản panel.

> **Nguyên tắc tối cao:** **Không được coi việc ẩn nút, thay tên biến, đặt default filter, thêm hộp thoại xác nhận hoặc giới hạn panel là cơ chế phân quyền ở backend.** Máy chủ nhận action phải tự xác thực và ủy quyền cho đúng đối tượng, đúng phạm vi và đúng thao tác.

## 2. Data link, action và alert rule là ba cơ chế khác nhau

| Cơ chế | Thao tác chính | Có thể gây thay đổi trạng thái? | Kiểm soát chủ yếu |
| --- | --- | --- | --- |
| **Dashboard/panel/data link** | Mở URL, dashboard hoặc Explore | Về thiết kế nên là **điều hướng**; một URL bên ngoài vẫn có thể có tác dụng phụ nếu hệ thống đích thiết kế sai | Quyền đích, URL, variables và ngữ cảnh |
| **Visualization action** | Phát HTTP request với method/URL/headers/body và variables theo khả năng panel | **Có thể**, tùy endpoint | Quyền thực thi, backend authz, scope, validation, confirmation, audit |
| **Grafana Alerting** | Đánh giá điều kiện theo lịch, phát alert/notification theo policy | Không phải thao tác người dùng nhấp panel; receiver hoặc workflow có thể xử lý tiếp | Evaluation, notification policies, contact points và rule permissions |
| **Automation/runbook riêng** | Thực thi quy trình nhiều bước | Có thể | Approval, RBAC, workflow engine, audit và rollback |

Một panel có thể vừa chứa data link để mở log, vừa có action tạo yêu cầu điều tra. Nhưng **đặt một link đến endpoint có tác dụng thay đổi** để né hạn chế của action là thiết kế không an toàn: link thông thường có thể được mở lại, preload, chia sẻ hoặc bị truy cập ngoài bối cảnh xác nhận.

Ví dụ nên dùng:

- **“Xem trace”** → data link, mở Tempo bằng trace ID.
- **“Mở runbook”** → panel link.
- **“Yêu cầu kiểm tra sức khỏe read-only”** → action GET chỉ nếu API thực sự không gây thay đổi.
- **“Tạo yêu cầu can thiệp”** → action POST tới một workflow server có authz, scope, audit và cơ chế phê duyệt.
- **“Khởi động lại production”** → không nên gửi trực tiếp từ dashboard theo thiết kế demo; dùng hệ thống quản lý thay đổi được cấp quyền, có xác nhận độc lập và kiểm soát phạm vi.

## 3. Đường đi của một action từ panel đến backend

```mermaid
flowchart LR
    A["Người xem<br/>vai trò và phiên đăng nhập"] --> B["Grafana panel<br/>visualization/action config"]
    B --> C["Nội suy field, labels,<br/>variables, inputs"]
    C --> D{"Connection"}
    D -->|"Direct from browser"| E["HTTP request<br/>từ trình duyệt"]
    D -->|"Qua configured data source"| F["Request qua<br/>data source/plugin được cấp quyền"]
    E --> G["API gateway / workflow<br/>xác thực + phân quyền"]
    F --> G
    G --> H{"Action, target, scope,<br/>preconditions hợp lệ?"}
    H -->|Không| I["Reject: 400/401/403/409...<br/>audit"]
    H -->|Có| J["Read-only / dry-run<br/>hoặc workflow có kiểm soát"]
    J --> K["Audit, kết quả, trạng thái"]
```

**Lưu ý về kiến trúc:** Không phải bản Grafana nào cũng cho chọn kết nối qua data source. Tài liệu hiện hành có lựa chọn **Direct from browser** hoặc **routed through a configured data source**; cơ chế qua Infinity data source từng được đưa vào dưới feature flag `vizActionsAuth` và có thể phụ thuộc phiên bản, cài đặt hoặc plugin. Cần xác minh cách triển khai thực tế, không tự suy mọi request đã được ký bằng token Grafana.

Điểm kiểm soát quan trọng nhất là **API gateway/workflow ở máy chủ**, vì dữ liệu do client gửi có thể bị thay đổi, replay hoặc tạo ngoài dashboard.

## 4. Kiểm soát quyền theo ba lớp khác nhau

### 4.1. Lớp 1 — Ai được nhìn thấy và chỉnh sửa dashboard?

Grafana phân biệt các quyền đối với organization, folders, dashboards và data sources theo phiên bản/gói/role.

- Người có quyền **Edit** dashboard có thể sửa query, title và cấu hình action nếu policy cho phép.
- Người có quyền **View** dashboard không mặc nhiên được phép thao tác nhạy cảm chỉ vì họ đọc được metrics.
- Action có thể bị ẩn hoặc không cho thực thi đối với một role ở một phiên bản nhất định.

Ví dụ, thông báo phát hành **Grafana 12.2** cho tính năng actions authentication qua Infinity cho biết **Viewer không thấy hoặc thực thi actions trong bối cảnh tính năng đó**. Đây là thông tin theo một release/tính năng, **không phải cam kết bất biến cho mọi phiên bản, edition và plugin**.

### 4.2. Lớp 2 — Ai được phát request từ giao diện?

Nếu UI có nút **Add action** và có thể click, điều này chỉ cho thấy **panel hỗ trợ tương tác** trong phiên hiện tại. Nó không xác nhận người dùng được phép tác động mục tiêu.

Cùng một người có thể:

- Được mở dashboard.
- Được nhìn thấy action.
- Nhưng bị endpoint từ chối với `403 Forbidden`.

Đây là hành vi **đúng** khi quyền ở backend không cho phép. Không được coi 403 là lỗi cần bỏ qua bằng cách thêm credential cố định vào URL.

### 4.3. Lớp 3 — API có chấp nhận thao tác hay không?

Một request tới workflow API phải được backend đánh giá tối thiểu:

1. **Principal:** danh tính đã xác thực là ai?
2. **Action:** họ được gọi loại thao tác nào?
3. **Target:** đối tượng là service, instance hay ticket nào?
4. **Environment/tenant:** nằm trong miền quyền nào?
5. **State:** đối tượng đang ở trạng thái cho phép thay đổi không?
6. **Policy:** cần approval, giờ bảo trì hoặc quota không?
7. **Audit:** ai đã yêu cầu, có mã correlation và kết quả gì?

**Không thể dùng `var-environment=prod` hoặc field `owner_team` từ Table như một chứng chỉ phân quyền.** Những giá trị đó chỉ là thông tin input, phải được backend xác minh với nguồn đáng tin.

## 5. Ma trận quyền cần thiết trước khi cho phép action

Ví dụ một hệ thống workflow có các capability giả định:

| Vai trò nghiệp vụ | Đọc metrics/logs | Xem dry-run | Tạo yêu cầu xử lý | Phê duyệt | Thực hiện thay đổi production |
| --- | --- | --- | --- | --- | --- |
| Dashboard viewer | Theo quyền nguồn | Có thể, nếu được phép | Không mặc định | Không | Không |
| On-call operator | Có | Có | Có, trong service/namespace được giao | Theo policy | Thường không trực tiếp |
| Service owner | Có theo service | Có | Có trong phạm vi ownership | Theo policy | Có thể qua workflow đã phê duyệt |
| Incident commander | Có theo incident | Có | Có | Theo policy | Không tự mặc định bỏ qua kiểm soát |
| Workflow automation identity | Theo nhu cầu hệ thống | Theo policy | Không phải human click | Theo policy | Chỉ quyền tối thiểu cho thao tác đã phê duyệt |

Ma trận này là **thiết kế học tập**, không phải các role Grafana mặc định. Nó giúp tách **quyền nhìn thấy biểu đồ** với **quyền làm thay đổi hệ thống**.

### 5.1. Mô hình phân quyền cần kiểm tra cả phạm vi

Một quy tắc RBAC/ABAC minh họa:

```text
ALLOW create_investigation_request
  IF principal has capability "incident.request.create"
  AND target.environment in principal.allowed_environments
  AND target.service in principal.allowed_services
  AND incident_id belongs to target tenant
  AND action.scope <= policy.max_scope
DENY otherwise
```

Không dùng đây làm cú pháp của Grafana RBAC. Đây là **pseudo-policy cho API backend**.

### 5.2. Vì sao không thể chỉ kiểm tra role?

Một operator được phép tạo yêu cầu cho `checkout` ở staging **không mặc nhiên** được phép với `payment` production. Quyền cần kết hợp:

\[
\text{Allow} = f(\text{principal},\text{action},\text{resource},\text{environment},\text{policy})
\]

Ngay cả hai người cùng role cũng có thể được ủy quyền cho **hai tập service khác nhau**.

## 6. Khả năng của từng visualization: có data link chưa chắc có action

Theo tài liệu Grafana về **Data links and actions**, các visualization có thể có **data links** nhưng chưa chắc hỗ trợ **actions**. Không kiểm tra đúng loại panel sẽ dẫn đến hướng dẫn “Add action” mà trong editor không có nút đó.

| Visualization | Data link | Action theo danh sách chính thức đang tham khảo | Hướng sử dụng |
| --- | --- | --- | --- |
| **Time series** | Có | Có | Chọn series/điểm gắn với request |
| **Table** | Có | Có | Chọn đúng field/row làm target |
| **Bar chart** | Có | Có | Hành động gắn với category/bar |
| **Candlestick** | Có | Có | Phải kiểm tra ngữ nghĩa giá trị tài chính/chuỗi |
| **State timeline** | Có | Có | Chọn đoạn trạng thái, kiểm tra thời gian |
| **Status history** | Có | Có | Chọn ô giá trị lịch sử |
| **Trend** | Có | Có | Thử ngữ cảnh value theo field |
| **XY chart** | Có | Có | Thử tương ứng điểm–series |
| **Stat** | Có | **Không trong danh sách chung** | Dùng data link hoặc visualization khác; không mặc định có action |
| **Gauge** | Có | **Không trong danh sách chung** | Không coi nút điều hướng là action |
| **Bar gauge** | Có | **Không trong danh sách chung** | Tương tự Gauge |
| **Heatmap / Pie / Geomap** | Có ở các bản hỗ trợ | **Không trong danh sách chung** | Kiểm tra plugin/version trước khi dùng |
| **Canvas** | Có | Có cơ chế action riêng ở mức phần tử Canvas | Kiểm tra cấu hình phần tử và behavior riêng |
| **Plugin visualization khác** | Tùy plugin | Tùy plugin | Đọc tài liệu đúng plugin |

Danh sách áp dụng theo **tài liệu hiện hành**, không phải quy luật cho mọi version. Đặc biệt, Canvas có cơ chế cấu hình action riêng, nên phải kiểm tra cả cách click/One click.

### 6.1. Kiểm tra capability thực tế trước khi thiết kế

1. Mở panel ở chế độ Edit.
2. Kiểm tra **Data links and actions** có xuất hiện không.
3. Xem có **Add action** hay chỉ **Add link**.
4. Mở Add action và xem có những methods/connections nào.
5. Kiểm tra loại variable gợi ý khi nhập `$`.
6. Thử trên một panel test với endpoint **read-only**.
7. Ghi Grafana version, visualization/plugin version và cấu hình tính năng.
8. Nếu không hỗ trợ, đổi thiết kế sang Table/Time series được hỗ trợ hoặc chuyển sang workflow riêng; không tạo workaround làm giảm an toàn.

## 7. Direct from browser và routed through data source: khác nhau ở đâu?

Đường gửi action có ảnh hưởng trực tiếp tới CORS, danh tính, secrets và khả năng kiểm tra quyền.

| Tiêu chí | Direct from browser | Qua configured data source khi hỗ trợ |
| --- | --- | --- |
| Đường HTTP | Trình duyệt người xem gửi request tới URL | Plugin/data source có thể định tuyến request theo cấu hình |
| CORS | Có thể bị browser chặn theo policy CORS | Có thể tránh một số giới hạn CORS của browser |
| Authentication | Tài liệu gọi đây là nhánh **unauthenticated**; không giả định Grafana tự chèn bearer token | Có thể dùng cơ chế credentials của data source được cấu hình |
| Secrets | **Không** đưa token vào action URL/header ở client | Credential được quản lý bên data source/secret store phù hợp |
| Identity người nhấp | Không tự trở thành identity được backend tin cậy | Không tự có per-user authorization chỉ vì đường request qua proxy |
| Backend policy | **Vẫn bắt buộc** | **Vẫn bắt buộc** |
| Audit | API phải ghi nhận principal đáng tin và context | API phải ghi nhận principal/workflow principal, có liên hệ người yêu cầu |

Một data source proxy có quyền máy chủ mạnh **không chứng minh tất cả Grafana viewers đều được phép sử dụng quyền ấy cho mọi target**. Nếu workflow chạy bằng một service credential, backend phải giới hạn hành động được phép và liên kết đáng tin tới người yêu cầu hoặc một approval độc lập.

### 7.1. Tính năng xác thực qua Infinity

Grafana Labs từng giới thiệu **visualization actions authentication with Infinity data source** trong **Grafana 12.2**, public preview, đi kèm feature toggle `vizActionsAuth`. Mô hình này cho phép request dùng một kết nối đã cấu hình.

Đối với môi trường thật cần xác nhận:

- Feature có bật/được hỗ trợ ở bản/edition/plugin đang chạy không?
- Ai được cấu hình và sử dụng Infinity data source đó?
- Credential gắn quyền nào và được xoay vòng thế nào?
- Backend có thể phân biệt người yêu cầu với service identity không?
- API có giới hạn tenant/action/target độc lập không?

Không cấu hình token admin hoặc cloud credential rộng vào action để “cho dễ demo”.

## 8. HTTP method không phải hàng rào bảo mật

Trong dialog Add action, tài liệu cấu hình chung nêu **GET** và **POST**; các trang hướng dẫn theo visualization có thể còn liệt kê **PUT**. Tập lựa chọn thực tế **phụ thuộc phiên bản, panel và đường kết nối**, nên hãy chọn method thực sự được editor hỗ trợ và API công bố.

### 8.1. GET: dành cho truy vấn không đổi trạng thái

Một request GET lý tưởng chỉ **đọc dữ liệu**, ví dụ:

```http
GET /api/lab/v1/targets/checkout?environment=staging
```

Endpoint có thể trả tình trạng giả lập hoặc chính sách được phép. Không sử dụng GET để restart, scale, xóa hoặc mutate một đối tượng; links và các công cụ bên ngoài có thể tải lại GET mà không có ý định thực thi thay đổi.

### 8.2. POST: yêu cầu tạo tài nguyên hoặc bắt đầu một quy trình

Ví dụ an toàn trong bài này là **tạo bản xem trước một yêu cầu**, không triển khai thay đổi:

```http
POST /api/lab/v1/action-previews
Content-Type: application/json

{
  "action": "preview_investigation",
  "target": {
    "environment": "staging",
    "service": "checkout"
  },
  "dry_run": true
}
```

Đây là **API hợp đồng giả định cho lab**. Nó không tồn tại sẵn trong Grafana/Prometheus/Loki/Tempo. Nếu không có dịch vụ mô phỏng, chỉ đọc ví dụ chứ không gửi request production.

### 8.3. PUT và các method khác

Một số panel/version có thể hỗ trợ PUT trong Action editor. **Không** suy rằng có PUT là đủ để thay resource an toàn; server vẫn phải xác thực, bảo vệ concurrency và audit. Không phải bản Grafana nào cũng hỗ trợ PATCH/DELETE trực tiếp qua visualization action.

### 8.4. Không dùng method để suy authorization

Dù endpoint dùng GET, POST hay PUT, caller vẫn có thể không có quyền. **GET read-only** cũng có thể trả dữ liệu nhạy cảm; cần kiểm tra quyền xem.

## 9. Scope và blast radius: một lần click ảnh hưởng đến đâu?

**Blast radius** là phạm vi hệ thống hoặc dữ liệu có thể bị ảnh hưởng nếu action sai, chạy trùng, được gọi nhầm target hoặc bị lạm dụng.

| Mức phạm vi | Ví dụ | Rủi ro tương đối |
| --- | --- | --- |
| **Read-only preview** | Xem danh sách targets theo service | Thấp về thay đổi trạng thái; vẫn có rủi ro lộ thông tin |
| **Một bản ghi workflow** | Tạo draft ticket lab | Thấp nếu idempotent và audit |
| **Một instance cụ thể** | Yêu cầu kiểm tra/đánh dấu một instance | Hẹp nhưng vẫn cần xác định instance ID |
| **Một service/namespace** | Thay cấu hình nhiều pods của service | Có thể ảnh hưởng người dùng thực |
| **Một cluster/region** | Áp policy chung cho cả cluster | Phạm vi rộng |
| **Toàn production / nhiều tenant** | Lệnh áp trên tất cả environments | Rất cao, không phù hợp nút hành động trực tiếp đơn giản |

Màu sắc và mức độ khẩn cấp của một panel **không phải đơn vị phạm vi**. Một Stat đỏ 5xx có thể hiển thị kết quả tổng của hàng trăm instances, nhưng action “Restart” không thể tự biết instance nào cần tác động.

### 9.1. Công thức tư duy về rủi ro

Một cách đánh giá định tính:

\[
\text{Risk} \propto \text{Impact} \times \text{Scope} \times \text{Misuse likelihood}
\]

Công thức chỉ dùng để thảo luận rủi ro, không phải mô hình định lượng đã hiệu chuẩn. Khi scope lớn hơn, nên tăng kiểm soát: preview, phê duyệt, rate limit, kiểm tra trạng thái, rollback và audit.

### 9.2. Giới hạn scope ngay ở API

Một endpoint cho lab chỉ chấp nhận:

```json
{
  "action": "preview_investigation",
  "environment": "staging",
  "service": "checkout",
  "dry_run": true
}
```

Backend phải từ chối:

- `environment="prod"` nếu lab chỉ cho staging.
- `service="*"` hoặc `service="All"` nếu action chỉ được phép một service.
- `namespace` trống nếu nó là phần bắt buộc của resource ID.
- Mã `target_id` không nằm trong quyền của caller.
- `dry_run=false` nếu API demo chỉ được phép preview.

**Đừng dựa vào việc UI không có tùy chọn “prod”**; người gọi vẫn có thể tự sửa HTTP request.

## 10. Nhận diện đúng target trước khi gửi action

Một Table thường có các cột:

| environment | namespace | service | instance_id | health_state | last_seen |
| --- | --- | --- | --- | --- | --- |
| staging | team-a | checkout | checkout-001 | degraded | 14:05 |
| staging | team-a | checkout | checkout-002 | healthy | 14:05 |
| prod | team-b | checkout | checkout-101 | healthy | 14:04 |

Click row `checkout-001` không được phép biến thành “tất cả checkout” chỉ vì request URL chứa `service=checkout`.

### 10.1. Thiết kế identity của target

Tùy thao tác, có thể cần:

- `tenant_id` / organization.
- `environment`.
- `cluster` và `namespace`.
- `service`.
- `instance_id` hoặc resource UID.
- `revision` hoặc resource version để chống stale update.
- `incident_id` / change request ID nếu action gắn quy trình xử lý.

Với thao tác read-only, service+environment có thể đủ. Với thao tác ảnh hưởng một instance, chỉ tên service là **không đủ**.

### 10.2. Không tin display name và legend

Một Grafana panel có legend `Checkout prod` nhưng source label `service=checkout, environment=staging` do query bị cấu hình sai. Tên hiển thị không được dùng làm bằng chứng xác thực target.

Cần kiểm tra **raw labels/fields**, scope sau transformations và nguồn inventory đáng tin ở backend.

### 10.3. Nhóm hàng và phép Reduce có thể làm mất định danh

Nếu một Table dùng Group by `service` để gộp nhiều instances, row sau transform không còn ứng với một instance. Một action yêu cầu `instance_id` không nên xuất hiện trên row summary nếu không có ID duy nhất.

Nếu muốn hành động theo hàng cụ thể, giữ **một row = một target duy nhất** hoặc mở trang chi tiết để người dùng chọn target sau khi xem inventory cập nhật.

## 11. Nội suy biến từ panel: dữ liệu là input, không phải quyền

Grafana cho phép dùng variables trong URL/body/headers của action tùy version và visualization.

Một số context thường gặp:

| Biến hoặc field | Có thể cung cấp | Rủi ro nếu dùng sai |
| --- | --- | --- |
| `${__field.labels.service}` | Label service của series metrics | Label mất sau `sum(...)` hoặc bị đặt sai |
| `${__data.fields["instance_id"]}` | ID ở cùng hàng Table | Join sai row, field không tồn tại |
| `${__value.raw}` | Raw numeric/string value | Có thể là tỷ lệ lỗi, không phải target ID |
| `${__value.time}` | Timestamp của point | Có thể cũ, không chứng minh target hiện hành |
| `$environment` | Lựa chọn dashboard variable | Người dùng thay được, không phải ACL |
| `${__from}` và `${__to}` | Time range được xem | Khoảng điều tra, không phải thời gian hiệu lực lệnh |
| Form/action variables | Input người dùng điền tại lúc thực hiện | Phải validate và kiểm tra quyền ở server |

Các placeholder là **input context**. Nếu biến rỗng hoặc có giá trị `All`, tốt hơn là **từ chối action** thay vì áp cho phạm vi mặc định rộng.

### 11.1. Ký tự đặc biệt và injection

Một tên service có thể chứa `&`, `?`, dấu cách hoặc các ký tự đặc biệt. Tạo URL bằng phép nối thủ công mà không encode có thể làm sai tham số. Với JSON body, việc chèn chuỗi thô không escape có thể khiến JSON không hợp lệ hoặc thay đổi cấu trúc.

Cần dùng cơ chế format/escaping của Grafana và **validate ở backend**. Không dùng biến từ log message để xây địa chỉ HTTP tùy ý; tránh pattern có thể dẫn đến SSRF, URL injection hoặc gọi sai tenant.

### 11.2. Tránh cho phép arbitrary URL

Không thiết kế action với endpoint do người xem nhập nguyên một URL. Nên có **allowlist domain/path/method** tại gateway và action identifiers được định nghĩa trước.

Ví dụ thay vì cho client gửi URL bất kỳ:

```text
POST https://api-anywhere.example/<user-provided-path>
```

chỉ cho phép một tuyến đã đăng ký:

```text
POST https://lab-actions.example.test/api/v1/action-previews
```

Đây là domain **giả định dùng trong tài liệu**, không phải API công cộng để thực thi.

## 12. Hộp thoại xác nhận: hỗ trợ UX nhưng không thay policy

Action editor có trường **Confirmation message**. Một prompt tốt phải trả lời rõ:

- Đang làm **hành động gì**?
- Trên **đối tượng nào**?
- Ở **môi trường/namespace/tenant nào**?
- Tác động là **read-only/dry-run** hay thay đổi?
- Có thể hoàn tác hay cần approval?

Ví dụ confirmation cho lab:

> Xem trước yêu cầu điều tra dịch vụ checkout tại staging/team-a. Hành động này chỉ gửi bản xem trước, không thay đổi workload. Tiếp tục?

Một prompt kém:

> Bạn có chắc không?

Prompt kém không giúp phát hiện chọn nhầm production hay nhầm target.

### 12.1. Các giới hạn của confirmation

- Người dùng có thể click nhầm hoặc không đọc kỹ.
- Một API request giả mạo có thể được gửi **không qua UI**.
- Prompt không kiểm tra credential, tenant, quota hay approval.
- Một nút confirm có thể chưa đủ cho thao tác không thể hoàn tác.

Với hành động rủi ro cao, nên dùng workflow độc lập có **approval, kiểm tra điều kiện hiện hành, idempotency, giới hạn phạm vi và audit**.

### 12.2. “One click” không phù hợp cho thay đổi nguy hiểm

Một số visualization cho phép mở data link hoặc action rất nhanh. Đối với action có tác dụng thay đổi, **tránh single-click khi có nguy cơ thao tác nhầm**; dùng confirmation và quy trình có kiểm soát. Trong lab, chỉ test với endpoint read-only hoặc preview.

## 13. Stale data, Time shift và race condition

Một panel có thể được mở với time range “Yesterday” hoặc time shift “1w”. Người trực click vào `instance_id` của một row cũ, nhưng instance đó đã được thay sau deploy. Nếu backend chỉ nhận ID cũ hoặc tên service, action có thể nhầm target.

### 13.1. Phân biệt observation time và execution time

- **Observation time:** thời điểm metric/log/trace được thu thập.
- **Action time:** thời điểm request được gửi.
- **Resource revision:** version của đối tượng hiện hành.
- **Decision time:** thời điểm backend đánh giá policy.

Mốc quan sát trong Grafana không tự chứng minh resource còn đúng trạng thái hiện tại.

### 13.2. Kiểm tra trước thực hiện

Cho workflow có tác dụng thay đổi, API nên:

1. Xác minh resource vẫn tồn tại và nằm trong đúng environment.
2. Kiểm tra owner, trạng thái, revision hiện tại.
3. Từ chối nếu request dùng version đã cũ, ví dụ trả `409 Conflict` hoặc `412 Precondition Failed` theo hợp đồng API.
4. Yêu cầu preview/approval lại khi scope thay đổi.
5. Không mặc định “không tìm thấy ID” nghĩa là áp thao tác lên tất cả instances.

### 13.3. No data khác “an toàn để hành động”

Nếu data source trả No data hoặc query lỗi 403/timeout, **không coi đó là bằng chứng service đã dừng hoặc không còn người dùng**. Action làm thay đổi hệ thống phải dùng inventory/state đáng tin trực tiếp từ backend.

## 14. Backend phải kiểm tra chính sách, không chỉ tin vào Grafana

Một workflow API thiết kế tốt thường có cấu trúc:

```mermaid
flowchart TD
    A["Request nhận từ action"] --> B["Authentication<br/>principal hoặc service identity"]
    B --> C["Authorization<br/>action/resource/tenant"]
    C --> D["Validate payload<br/>types, scope, allowed values"]
    D --> E["Freshness + preconditions<br/>revision, state, maintenance window"]
    E --> F{"Risk policy"}
    F -->|"Low / read-only"| G["Trả preview hoặc thông tin"]
    F -->|"Requires approval"| H["Tạo yêu cầu có ID<br/>đợi phê duyệt độc lập"]
    F -->|"Denied"| I["403/409 + audit"]
    H --> J["Workflow engine thực thi<br/>đúng scope và quyền tối thiểu"]
    G --> K["Audit + correlation_id"]
    J --> K
    I --> K
```

**Thứ tự nghiệp vụ minh họa**, không phải một cấu hình plugin Grafana có sẵn.

### 14.1. Phân biệt principal của người dùng và service account

Nếu action đi qua một data source có credential tĩnh, server đích có thể chỉ thấy **service identity**. Khi đó không nên giả vờ server đã xác thực cá nhân đang nhấp. Hệ thống cần một cơ chế tin cậy để nối **người yêu cầu, quyền được cấp và yêu cầu phê duyệt**; nếu không làm được thì chỉ nên cung cấp read-only/dry-run cho nhánh đó.

### 14.2. Idempotency và nhấp lặp

Một người dùng có thể nhấp hai lần, retry trình duyệt hoặc gửi lại request sau mạng lỗi. API cần ngăn tạo hai yêu cầu giống nhau hoặc thực thi thay đổi hai lần ngoài ý định.

Một cơ chế backend thường dùng là **idempotency key** ràng buộc với principal/action/target/correlation ID và TTL hợp lý. Không giả định Grafana action tự cung cấp exactly-once execution.

### 14.3. Audit tối thiểu

Với một yêu cầu hợp lệ hoặc bị từ chối, audit record nên ghi:

| Field | Ý nghĩa |
| --- | --- |
| `request_id` / correlation ID | Theo dõi một lần gọi |
| `principal` | Danh tính được xác thực, nếu có |
| `action_id` | Loại thao tác được phép |
| `target_uid` | Resource mục tiêu theo inventory đáng tin |
| `environment` / `tenant` | Phạm vi quyền |
| `requested_at` | Thời điểm yêu cầu |
| `approved_by` / `approval_id` | Nếu quy trình yêu cầu |
| `result` / `reason` | Accepted, denied, conflict, error |
| `source_dashboard_uid` | Ngữ cảnh hỗ trợ điều tra, không phải bằng chứng quyền |

Không log token, cookie, secret hay nguyên văn payload nhạy cảm.

## 15. CORS, CSRF và cơ chế gửi từ trình duyệt

### 15.1. CORS không phải authorization

Khi action gửi **Direct from browser** tới domain khác, trình duyệt áp dụng chính sách CORS. Endpoint có thể từ chối preflight request, làm action lỗi.

**Không sửa bằng cách mở CORS cho mọi origin một cách bừa bãi.** CORS là cơ chế trình duyệt; nó không thay authz backend. Kể cả khi origin được phép, API vẫn phải xác thực và kiểm soát scope.

### 15.2. CSRF và cookies

Nếu một API sử dụng cookie/session của trình duyệt để xác thực, action có thể chịu rủi ro CSRF nếu không có biện pháp bảo vệ đúng. Vì thế nên:

- Dùng cơ chế xác thực/CSRF protection được thiết kế cho API.
- Tránh GET làm thay đổi trạng thái.
- Kiểm tra Origin/CSRF token hoặc cơ chế phù hợp ở server khi dùng cookie-auth.
- Áp SameSite và policy khác theo kiến trúc cụ thể.
- Không coi confirmation prompt trong Grafana là CSRF defense.

### 15.3. Không lộ credential trong headers của action client-side

Nếu người thiết kế nhập `Authorization: Bearer ...` trực tiếp trong panel JSON hoặc action URL/header mà trình duyệt có thể xem, secret có nguy cơ bị lộ cho người đọc dashboard, network logs hoặc export. Cần quản lý secrets ở backend/data source secret store hoặc hệ thống workflow riêng.

## 16. Thiết kế phép thử từ chối phải nghiêm túc như phép thử thành công

Một số HTTP status thường cần phân biệt:

| Status | Nghĩa thường gặp trong workflow | Hướng xử lý |
| --- | --- | --- |
| `200 OK` | Đọc/preview thành công | Hiển thị kết quả, không suy đã thay đổi state |
| `202 Accepted` | Yêu cầu được tiếp nhận để xử lý | Có ID để kiểm tra tiến độ, không tự coi đã thực thi xong |
| `400 Bad Request` | Payload không hợp lệ | Sửa field, type hoặc phạm vi |
| `401 Unauthorized` | Thiếu/chưa hợp lệ authentication | Kiểm tra đường kết nối/phiên đăng nhập |
| `403 Forbidden` | Principal không được phép | Giữ từ chối; không nhúng token để vượt quyền |
| `404 Not Found` | Target không tồn tại hoặc API không tiết lộ resource | Kiểm tra ID, scope, quyền |
| `409 Conflict` | Resource state/revision không phù hợp | Refresh inventory, đánh giá lại |
| `412 Precondition Failed` | Không đạt điều kiện revision/version | Không retry mù, lấy phiên bản mới |
| `429 Too Many Requests` | Vượt rate limit | Không tăng tốc độ retry; theo policy |
| `5xx` | Lỗi phía backend | Kiểm tra request ID và trạng thái, tránh nhấp lại bừa |

**Không coi HTTP 200 đồng nghĩa thao tác vận hành thành công** nếu API chỉ tạo preview, nhận queue hoặc trả thông báo không phản ánh trạng thái cuối. Cần có nguồn trạng thái/ID để theo dõi, nhất là với workflows bất đồng bộ.

## 17. Giới hạn tần suất và phạm vi không thể chỉ đặt ở dashboard

Một action xuất hiện trên Table 200 rows có thể bị nhấp hàng loạt. Với nhiều người dùng và nhiều dashboards, tổng số requests tăng hơn rất nhiều so với một người trên một panel.

Backend cần ít nhất:

- **Rate limit** theo principal/action/tenant.
- **Concurrency limit** cho một target/namespace.
- **Quota** và kiểm soát tần suất thay đổi.
- **Deduplication/idempotency** cho requests lặp.
- **Maximum scope** và allowlist target identifiers.
- **Approval** khi vượt ngưỡng rủi ro.
- **Audit và khả năng vô hiệu hóa khẩn cấp**.

Nếu action tạo ticket, nên tránh spam ticket; nếu action khởi động workflow, không để mỗi cú nhấp tạo một job độc lập không kiểm soát.

## 18. Prometheus, Loki và Tempo là nguồn quan sát, không phải nơi mặc định thực thi action

### 18.1. Prometheus cung cấp tín hiệu, không quyết định thao tác

Một Time series metric:

```promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[5m]
  )
)
```

có thể cho biết service nào có traffic. Nhưng không có dữ liệu nào trong query tự xác nhận người xem được phép đổi cấu hình service.

`__field.labels.service` chỉ là tên trong telemetry, không phải resource UID được API tin cậy. Trước thao tác thật cần tra inventory/service catalog.

### 18.2. Loki logs có thể chứa dữ liệu do ứng dụng hoặc người dùng kiểm soát

LogQL minh họa:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Nếu log message chứa URL hoặc `target_id`, không được đưa trực tiếp vào action URL mà thiếu validate. Log fields có thể bị sai, không nhất quán hoặc chứa dữ liệu do input bên ngoài tác động.

Một log `upstream timeout` không tự chứng minh service nào cần restart; nên dùng data link đến trace/runbook trước khi đề xuất hành động.

### 18.3. Tempo traces giúp điều tra trước khi quyết định

Trace ID định danh một trace, không phải luôn là ID của workload có thể restart. Nhiều spans có thể mang cùng trace ID và nhiều dependencies. Nên mở Tempo để xem waterfall/spans, time range, services liên quan; chỉ khi có quy trình và bằng chứng phù hợp mới tạo một yêu cầu điều tra/can thiệp ở hệ thống workflow được quản lý.

### 18.4. Phân biệt “tạo yêu cầu” với “thực hiện thay đổi”

Một action an toàn có thể tạo **draft investigation request** từ một row, kèm `trace_id`/`service` để người có quyền xem xét. API không thực hiện remediation ngay; nó lưu yêu cầu với scope rõ, kiểm tra quyền và đưa vào approval.

Đó là thiết kế thường dễ audit, rollback và phòng tránh blast radius hơn một nút trực tiếp “restart tất cả checkout”.

## 19. Khi nào hoàn toàn không nên đặt action lên panel?

| Điều kiện | Khuyến nghị |
| --- | --- |
| Viewer/Editor không phân biệt được ai được quyền gọi API | Không bật action có tác dụng thay đổi |
| Endpoint không xác thực và không có kiểm soát scope | Chỉ dùng read-only trên dữ liệu không nhạy cảm, hoặc bỏ |
| Target lấy từ một row tổng hợp nhiều instances | Không cho action instance-specific trên row đó |
| Panel dùng time shift/giá trị lịch sử, đối tượng hiện tại có thể khác | Không action trực tiếp; mở inventory chi tiết |
| Không có idempotency/audit/approval cần thiết | Chưa đưa action gây thay đổi vào production |
| Visualization không hỗ trợ action | Dùng data link hoặc workflow riêng; không tìm cách né quyền |
| Thao tác ảnh hưởng nhiều tenants/cluster/region | Bắt buộc quy trình vận hành được quản lý ngoài panel đơn giản |
| Log/metric chứa dữ liệu không đáng tin từ bên ngoài | Xác minh input ở backend, không chuyển raw URL |
| Không có kế hoạch xử lý lỗi/rollback | Giữ dashboard read-only |
| Mục tiêu chỉ cần xem logs/traces/runbook | **Data link/panel link** thay action |

**Không thêm action chỉ vì giao diện có nút Add action.** Cần lý do nghiệp vụ và hợp đồng API được review.

## 20. Thiết kế action lab read-only qua một endpoint được phép

**Mục tiêu:** minh họa một action mà **không làm thay đổi môi trường**.

Giả sử tổ chức có API lab riêng:

```text
https://lab-actions.example.test/api/v1/targets/status
```

Đây là **địa chỉ tài liệu giả định** thuộc miền `example.test`, không phải endpoint thực được Grafana cung cấp. Lab chỉ được thực hiện khi giáo viên/nhóm đã cung cấp một server đọc dữ liệu mô phỏng; nếu không có, thực hiện bước thiết kế/kiểm tra lý thuyết và ghi N/A cho phần gửi request.

### 20.1. Hợp đồng read-only

Request:

```http
GET /api/v1/targets/status?environment=staging&service=checkout
```

Response minh họa:

```json
{
  "environment": "staging",
  "service": "checkout",
  "state": "degraded",
  "observed_at": "2026-12-08T07:05:00Z",
  "source": "lab-simulator"
}
```

API không thay đổi target, không cập nhật production, không phát sinh workflow. Nếu response có time cũ, người học phải nhận diện sự khác biệt giữa **observed_at** và thời điểm request.

### 20.2. Những ràng buộc lab cần có

- Host nằm trong mạng được cho phép.
- Không có production credentials.
- Chỉ có `environment=staging`.
- Service options là các giá trị lab đã đăng ký.
- Không dùng wildcard `service=*` hay `All`.
- Không ghi dữ liệu nhạy cảm vào query parameters.
- Có log requests và rate limit.

## 21. Bài thực hành A — Ma trận khả năng của panel

**Mục tiêu:** biết panel nào có action thay vì dự đoán từ data link.

### Bước 1 — Chuẩn bị

Mở Grafana lab; ghi version/edition và plugin. Tạo hoặc dùng các panels test:

- Time series.
- Table.
- Stat.
- Gauge.
- Status history.
- Bar chart.

### Bước 2 — Kiểm tra editor

Với từng panel:

1. Vào Edit.
2. Mở **Data links and actions**.
3. Ghi có hay không **Add action**.
4. Nếu có, ghi các methods và loại Connection mà UI hiển thị.
5. Kiểm tra có Confirmation message và variables không.
6. **Không gửi request** trong bài thực hành capability này.

### Bước 3 — Ghi ma trận

| Panel | Add data link? | Add action? | Methods thấy trong UI | Ghi chú/version |
| --- | --- | --- | --- | --- |
| Time series | … | … | … | … |
| Table | … | … | … | … |
| Stat | … | … | … | … |
| Gauge | … | … | … | … |
| Status history | … | … | … | … |
| Bar chart | … | … | … | … |

Nếu Stat/Gauge không có Add action, đó là giới hạn cần ghi nhận, **không tự viết ra một endpoint có tác dụng thay đổi trong data link** để thay thế.

### Tiêu chí đạt

Phân biệt được **data link support** và **action support**, ghi rõ version thay vì khẳng định tất cả panels giống nhau.

## 22. Bài thực hành B — Action GET read-only trên Table

**Mục tiêu:** gửi một yêu cầu GET an toàn tới simulator, lấy đúng service của hàng được click.

**Điều kiện:** API lab read-only ở mục 20 được cấp quyền, có CORS phù hợp hoặc data source route được hỗ trợ. Không dùng endpoint thật nếu chưa có người quản trị phê duyệt.

### Bước 1 — Chuẩn bị Table có khóa rõ

| environment | service | last_seen | health |
| --- | --- | --- | --- |
| staging | checkout | 2026-12-08T07:05:00Z | degraded |
| staging | payment | 2026-12-08T07:05:03Z | healthy |

Mỗi row đại diện cho một service trong staging. Giữ fields `environment`, `service` và timestamp rõ, không dùng Table đã Join gây nhân rows.

### Bước 2 — Cấu hình action

Nếu editor của Table hỗ trợ:

- Title: **Xem trạng thái mô phỏng**.
- Connection: **Direct from browser** nếu simulator hỗ trợ CORS và được cho phép.
- Method: **GET**.
- URL: `https://lab-actions.example.test/api/v1/targets/status` (thay bằng host lab thật).
- Query parameters: `environment` và `service` từ **các fields của hàng đang chọn** theo đúng biến có trong editor.
- Confirmation message: “Xem trạng thái của đúng service ở staging; không thay đổi hệ thống. Tiếp tục?”

Dùng variable suggestions của panel editor; các biến có thể dùng như `${__data.fields["service"]}` và `${__data.fields["environment"]}` khi output frame có fields đó.

### Bước 3 — Thử hai rows

1. Chạy action từ checkout, ghi request URL/query parameters đã gửi.
2. Chạy từ payment, xác minh service khác checkout.
3. Kiểm tra response không báo đã mutate một workload.
4. Kiểm tra request có timestamp/correlation ID theo API lab.
5. Thử row thiếu service, xác minh API từ chối hoặc giao diện không gửi request rộng.

### Bước 4 — Thử lỗi quyền/kết nối

Nếu lab có vai trò chỉ xem, thử bằng account không được phép và quan sát hành vi từ chối. Nếu browser báo CORS error, không mở `Access-Control-Allow-Origin: *` tùy tiện; kiểm tra phương án kết nối và chính sách của simulator.

**Tiêu chí đạt:** cùng một action mẫu cho hai rows tạo hai requests **read-only với scope khác nhau**, không tác động production.

## 23. Bài thực hành C — POST dry-run tới API preview

**Mục tiêu:** làm rõ confirmation, payload và backend validation với **chế độ giả lập**.

API lab giả định:

```text
POST /api/v1/action-previews
```

Payload hợp đồng đã được backend kiểm soát:

```json
{
  "action": "preview_investigation",
  "environment": "staging",
  "service": "checkout",
  "dry_run": true,
  "reason": "Review of observed 5xx increase"
}
```

### Bước 1 — Kiểm soát phạm vi

Máy chủ lab chỉ cho:

- `action=preview_investigation`.
- `environment=staging`.
- `service` thuộc danh sách lab.
- `dry_run=true`.
- Không triển khai workload hoặc tạo tác vụ remediation thật.

### Bước 2 — Cấu hình trên panel có action

Nếu panel Table/Time series đang dùng hỗ trợ POST:

1. Chọn Add action, Title **Xem trước yêu cầu điều tra**.
2. Method **POST**, Content-Type `application/json`.
3. Chọn Connection được giáo viên cấp.
4. Đặt URL đúng simulator.
5. Định nghĩa body gồm service/environment đã được giới hạn và `dry_run=true`.
6. Đặt Confirmation message hiển thị service/environment và nhấn mạnh **chỉ preview**.
7. Save.

Không nhúng token/secret, không dùng một endpoint thay đổi production. Chú ý cách nội suy JSON của Grafana khác với một template engine tổng quát; thử xem request body thực trước.

### Bước 3 — Các ca thử bắt buộc

| Test case | Kết quả đúng |
| --- | --- |
| `staging, checkout, dry_run=true` | API trả preview với request ID |
| `prod, checkout, dry_run=true` | API từ chối nếu scope lab chỉ staging |
| `staging, service=All` | API từ chối target không cụ thể |
| `staging, service=""` | API từ chối input thiếu |
| `staging, payment, dry_run=false` | API từ chối vì vượt chế độ preview |
| Gửi cùng request hai lần | Server xử lý theo policy dedup/idempotency, không có tác động ngoài ý định |

### Bước 4 — Đọc kết quả đúng

`202 Accepted` có thể chỉ nghĩa yêu cầu đã được tiếp nhận; `200 OK` cho preview không chứng minh remediation đã xảy ra. Ghi `request_id` và kiểm tra audit/simulator status được phép.

**Tiêu chí đạt:** có bằng chứng backend từ chối `prod`/`All`, không dựa vào việc dropdown đang ẩn những giá trị đó.

## 24. Bài thực hành D — Negative testing với role và stale data

**Mục tiêu:** chứng minh an toàn không phụ thuộc giao diện.

### Bước 1 — Dùng ba account/phân vai trong lab

Ví dụ:

- `observer`: được xem dashboard.
- `operator-staging`: được phép yêu cầu preview staging.
- `admin-lab`: quản trị API simulator.

Đây là **vai trò của hệ thống lab**, không phải role Grafana có sẵn với các quyền đúng như trên.

### Bước 2 — Phân biệt UI và backend

- Với `observer`, ghi có thấy action không trong Grafana version hiện tại.
- Dù có thấy hoặc không, thử request theo quy trình test được phép và xác minh backend không chấp nhận quyền vượt phạm vi.
- Với `operator-staging`, thử staging (cho phép) và production (từ chối).
- Với `admin-lab`, xác minh audit và policy, không dùng quyền admin để giả làm test dành cho observer.

### Bước 3 — Stale time series

Chọn một điểm dữ liệu quá khứ hoặc một Table snapshot cũ. Nếu request cần target hiện hành, backend phải xác minh revision/instance vẫn đúng; nếu không, trả conflict/denied theo hợp đồng lab.

### Bước 4 — Đoạn kiểm chứng

Ghi thành bảng:

| Người dùng | UI có action? | API cho staging? | API cho prod? | Audit có request ID? |
| --- | --- | --- | --- | --- |
| observer | … | … | … | … |
| operator-staging | … | … | … | … |
| admin-lab | … | … | … | … |

**Tiêu chí đạt:** mô tả được vì sao “không thấy action” và “API từ chối request” là **hai kiểm soát khác nhau**.

## 25. Bài thực hành E — Review blast radius và quy trình phê duyệt

**Mục tiêu:** quyết định khi nào nên bỏ action trực tiếp, chỉ giữ data link hoặc dùng workflow có phê duyệt.

Cho bốn đề xuất:

1. Xem health snapshot của một service.
2. Tạo draft investigation ticket cho một instance.
3. Thay cấu hình tất cả instances của checkout production.
4. Restart cả cluster khi một Stat hiển thị error rate đỏ.

### Bước 1 — Chấm scope

| Đề xuất | Scope | Có nên chạy trực tiếp từ panel? |
| --- | --- | --- |
| Read-only snapshot | Một service | Có thể nếu endpoint/permissions đúng |
| Draft ticket | Một instance | Có thể qua workflow có authz/audit |
| Thay toàn service production | Rộng | Nên qua approval và cơ chế quản lý thay đổi |
| Restart cluster | Rất rộng | Không phù hợp một nút action trực tiếp |

### Bước 2 — Liệt kê kiểm soát

Với đề xuất 3/4, yêu cầu:

- Target inventory đã xác minh.
- Explicit environment/cluster/namespace.
- Principal authorization và approval policy.
- Preview số đối tượng sẽ bị ảnh hưởng.
- Rate/concurrency limit.
- Idempotency.
- Audit và rollback.
- Thời gian bảo trì và điều kiện trạng thái hiện hành.

### Bước 3 — Đề xuất thay thế

Thay vì action làm thay đổi trực tiếp, thêm **data link** từ Table/Time series tới runbook hoặc workflow dashboard với target UID đã kiểm tra. Người có quyền sẽ xem preview và phê duyệt trong hệ thống phù hợp.

**Tiêu chí đạt:** giải thích được tại sao **scope và khả năng hoàn tác** quan trọng hơn sự tiện lợi của một nút bấm.

## 26. Quy trình đưa action vào production theo từng giai đoạn

Một lộ trình hợp lý:

1. **Tài liệu hóa mục tiêu:** action đọc, preview, tạo request hay thay đổi thật?
2. **Inventory:** định nghĩa target UID, môi trường, tenant, resource version.
3. **Threat modeling:** người dùng sai quyền, dữ liệu sai, browser replay, CSRF/CORS, SSRF, duplicate.
4. **Backend:** xác thực, authz, allowlist, validation, approval, audit.
5. **Lab read-only:** test trên Table/Time series hỗ trợ.
6. **Dry-run:** chỉ cho phép preview, kiểm tra denied cases.
7. **Staging:** thử context từ Prometheus/Loki/Tempo và stale data.
8. **Role test:** observer/operator/admin và kiểm tra rights độc lập UI.
9. **Review security/SRE:** chấp thuận scope và rollback.
10. **Triển khai có giới hạn:** theo policy, không tự bật trên tất cả services.
11. **Monitoring:** theo dõi rate, failure, 403, 409, latency và request IDs.
12. **Regression:** sau dashboard/data source/Grafana upgrades, kiểm tra capability và auth.
13. **Emergency disable:** có cách tắt endpoint/action trong sự cố an toàn.
14. **Post-incident review:** nếu thao tác gây tác động, có bằng chứng ai làm gì khi nào.

**Không nên bắt đầu bằng “Add action” trong UI rồi mới thiết kế quyền.** Quyền và phạm vi phải được xác định trước.

## 27. Troubleshooting: lỗi cấu hình và lỗi an toàn thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Panel không có Add action | Visualization/version/plugin không hỗ trợ | Kiểm tra danh sách hỗ trợ; dùng link/workflow phù hợp |
| Có Add link nhưng không Add action trên Stat | Data link support rộng hơn action support | Không né bằng URL GET mutate |
| Action chạy bằng admin nhưng Viewer không thấy | Role/toggle/version restriction | Kiểm tra permission thực, không mặc định bug |
| Direct request bị CORS chặn | API không cho origin/method/header | Xem CORS policy; không mở wildcard thiếu kiểm soát |
| API trả 401 | Không có authentication hợp lệ | Dùng kết nối được phép; không chèn token vào URL |
| API trả 403 | Principal không được phép | Giữ chặn; sửa policy/ủy quyền theo quy trình |
| API trả 409 hoặc 412 | Target stale/revision thay đổi | Refresh inventory; không retry mù |
| URL action tạo sai service | Dùng variable chung thay field của row | Inspect raw data frame và nội suy |
| Action nhắm tất cả instances | Truyền `service=All` hoặc thiếu instance_id | Backend từ chối wildcard, yêu cầu target rõ |
| Hai rows khác nhau gọi cùng target | Field mapping/hardcode sai | Test hai rows, so request payloads |
| JSON body lỗi | Chèn chuỗi không escape/type sai | Validate payload, content type, escaping |
| GET vô tình đổi trạng thái | API design sai semantics | Đổi API; không dùng GET mutate |
| Double click tạo hai tickets | Thiếu dedup/idempotency | Thêm idempotency server-side |
| Hộp confirm quá chung | Không ghi scope/effect | Hiển thị resource/environment/action |
| Backend dùng service account quá rộng | Proxy credentials có nhiều quyền | Least privilege, authz resource/action riêng |
| Audit không có identity | Backend chỉ thấy service credential | Thiết kế identity propagation/approval đáng tin |
| Click trên dữ liệu lịch sử làm sai instance | Không kiểm tra freshness/revision | Backend kiểm tra trạng thái hiện hành |
| Action trên Table sau Join sai target | Join theo khóa không duy nhất | Sửa row grain/Join, không dùng summary row |
| Một log chứa URL tùy ý được dùng làm endpoint | URL injection/SSRF | Fixed endpoint allowlist, validate fields |
| API trả 200 nhưng state chưa đổi | Đó có thể là preview/queue | Xem workflow status, correlation ID |
| Link/runbook bị nhầm action | Nhãn UI mơ hồ | Dùng title “Xem”, “Tạo yêu cầu”, “Thực hiện” rõ |
| Sau redeploy action biến mất | Provisioning ghi đè UI | Cập nhật JSON/source và regression |
| Dashboard import sang môi trường khác gọi production cũ | URL/UID absolute chưa đổi | Quản lý URL theo environment; review trước deploy |
| Metrics No data nhưng nút vẫn có thể click | Panel không tự suy state an toàn | Backend validation và trạng thái current |

## 28. Checklist bảo mật, quyền và phạm vi trước khi phê duyệt

1. **Mục đích:** action có thực sự cần hay data link/runbook là đủ?
2. **Panel:** loại visualization có hỗ trợ Add action ở version này?
3. **Method:** GET/POST/PUT thực tế được editor/API hỗ trợ?
4. **Connection:** direct browser hay qua configured data source; auth hoạt động thế nào?
5. **Principal:** backend xác thực ai? Nếu service identity, ai chịu trách nhiệm yêu cầu?
6. **Authorization:** principal có quyền action cụ thể trên resource/tenant/environment không?
7. **Target:** field/labels có đủ UID, namespace, environment và revision?
8. **Ambiguity:** có cho `All`, wildcard, null hoặc thiếu target không? Nên từ chối.
9. **Scope:** tối đa bao nhiêu instances/services/regions bị ảnh hưởng?
10. **State:** kiểm tra resource hiện hành, không chỉ snapshot cũ?
11. **Confirmation:** prompt hiển thị đúng hành động, target và tác động?
12. **Approval:** cần phê duyệt độc lập nếu ảnh hưởng production?
13. **Idempotency:** tránh double click/retries tạo thay đổi lặp?
14. **Rate/concurrency:** có quota, giới hạn request theo principal/tenant?
15. **Audit:** ghi request ID, identity, scope, result, không ghi secrets?
16. **Rollback:** có kế hoạch nếu workflow thất bại hoặc sai target?
17. **CORS/CSRF:** browser và backend cấu hình đúng policy?
18. **Secrets:** không lộ credentials trong dashboard JSON/URL/headers phía client?
19. **Encoding:** inputs được escape/validate, không cho URL tùy ý?
20. **Permission test:** thử Viewer/Operator và trường hợp bị từ chối?
21. **Cross-source:** raw telemetry Prometheus/Loki/Tempo không bị coi là chứng chỉ quyền?
22. **Missing data:** No data/stale không tự kích hoạt thao tác rộng?
23. **Save/reload:** action còn đúng sau tải lại?
24. **Provisioning:** dashboard config/API policy có owner và phiên bản quản lý?
25. **Emergency stop:** có cơ chế vô hiệu hóa endpoint ngay nếu phát hiện sự cố?
26. **Runbook:** người trực hiểu kết quả accepted/queued/completed và bước tiếp theo?

## 29. Câu hỏi tự kiểm tra

**Câu 1.** Có phải người dùng mở được Grafana dashboard đồng nghĩa họ có quyền thực hiện mọi action trên dashboard?

*Đáp án:* Không. Quyền xem và quyền hành động khác nhau; backend phải kiểm tra principal, action, target, environment và policy.

**Câu 2.** Một Gauge có Data link. Có thể mặc định chọn Add action như Table không?

*Đáp án:* Không. Tài liệu chung không liệt kê Gauge trong nhóm visualization hỗ trợ action; phải kiểm tra editor/version/plugin thực tế.

**Câu 3.** Action được đặt Title “Restart checkout”, URL chỉ truyền `service=checkout`. Có đủ để giới hạn một instance không?

*Đáp án:* Không. Cần resource identity/instance và scope cụ thể, backend phải reject giá trị mơ hồ.

**Câu 4.** Bật confirmation message có bảo vệ khỏi request API được gửi ngoài giao diện không?

*Đáp án:* Không. Confirmation chỉ hỗ trợ UX. Authorization và validation phải do server thực hiện.

**Câu 5.** Vì sao không dùng GET để thay đổi trạng thái service?

*Đáp án:* GET nên có ngữ nghĩa read-only; các client, cache, link/prefetch có thể gọi GET ngoài ý định thực hiện thay đổi.

**Câu 6.** Action đi qua Infinity data source có credential, liệu có thể bỏ backend authorization?

*Đáp án:* Không. Credential của proxy có thể mang quyền rộng và chưa chắc thể hiện danh tính từng user. Backend vẫn phải giới hạn action/resource/scope và audit.

**Câu 7.** Click row `service=All` trong Table, API nên làm gì nếu workflow chỉ cho phép một service?

*Đáp án:* Từ chối vì target không cụ thể, không mặc định All nghĩa toàn production.

**Câu 8.** HTTP 202 Accepted có chứng minh operation đã hoàn thành không?

*Đáp án:* Không. Nó thường chỉ xác nhận request được tiếp nhận; cần workflow status và request ID để kiểm chứng.

**Câu 9.** Trên Table đã Join sai, `__data.fields["instance_id"]` có chắc là instance đúng không?

*Đáp án:* Không. Nếu row grain sai do join, field cùng hàng cũng có thể bị gán nhầm. Cần sửa và xác minh dữ liệu trước.

**Câu 10.** Với request từ log JSON chứa một URL, có nên cho client gửi tới URL ấy không?

*Đáp án:* Không tự động. Log có thể chứa input không tin cậy; dùng endpoint cố định được allowlist, backend validate parameters và scope.

**Câu 11.** Một action tạo yêu cầu staging nhưng thử với environment production trả 403. Đó là kết quả tốt hay lỗi?

*Đáp án:* Nếu policy chỉ cho staging, 403 là **test thành công về authorization**.

**Câu 12.** Khi panel được time shift một tuần nhưng người dùng click một instance cũ, kiểm soát nào cần nhất?

*Đáp án:* Backend phải kiểm tra resource identity, revision và trạng thái hiện hành trước khi chấp nhận hành động, không tin snapshot lịch sử.

## 30. Tài liệu tham khảo và điểm cần xác minh theo version

Các thông tin về visualization support, HTTP methods và connection được rút ra từ tài liệu chính thức Grafana. Khi dùng trong production, chọn **đúng phiên bản** của Grafana/Plugin đang triển khai:

- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): Add action, confirmation, connections, methods, headers/body, variables và danh sách visualization hỗ trợ.
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/): data links/action options, điểm khác nhau giữa các panel.
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/): data links/actions trong Time series.
- [Grafana — Canvas visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/canvas/): Canvas actions và One click ở phần tử.
- [Grafana — Visualization actions GA](https://grafana.com/whats-new/2025-02-26-visualization-actions-are-now-ga/): các visualization hỗ trợ trong bản phát hành Grafana 11.6.
- [Grafana — Actions authentication with Infinity data source](https://grafana.com/whats-new/2025-09-03-actions-authentication-with-the-infinity-data-source/): mô hình kết nối xác thực qua Infinity, preview/feature toggle và ghi chú về Viewer theo release.
- [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): quản lý quyền truy cập dashboards; không thay cho API backend authz.

**Các API `/api/lab/...` trong bài là hợp đồng mô phỏng**, không phải endpoint mặc định của Grafana, Prometheus, Loki, Tempo hay Kubernetes. Không đem ví dụ trực tiếp gọi production.

## 31. Tổng kết

**Giới hạn action theo quyền, phạm vi ảnh hưởng và khả năng của panel** là một quyết định về an toàn vận hành, không đơn thuần là cấu hình giao diện.

- **Quyền:** người xem dashboard, người thấy action và người được backend cho phép thực thi là ba cấp khác nhau. Mọi request phải được server xác thực/ủy quyền với action, resource, tenant và environment cụ thể.
- **Phạm vi:** mỗi action cần target định danh rõ, giới hạn blast radius, kiểm tra trạng thái hiện hành và xử lý `All`/null/wildcard bằng cách từ chối khi không được định nghĩa.
- **Khả năng panel:** chỉ dùng action trên visualization/version có hỗ trợ; data link ở Stat/Gauge không đồng nghĩa Add action. Methods và connection phải được kiểm tra trong editor đang chạy.
- **Độ tin cậy:** confirmation giúp người dùng suy nghĩ, nhưng không thay authorization, idempotency, audit, approval, rate limit và rollback.
- **Mục tiêu observability:** Prometheus/Loki/Tempo cung cấp bằng chứng để điều tra; telemetry không phải lệnh vận hành hoặc chứng cứ quyền thực thi.

Với thao tác có ảnh hưởng production, ưu tiên **data link sang runbook hoặc workflow có phê duyệt**, thay vì nút action gửi thay đổi trực tiếp từ dashboard. Khi giới hạn được quyền, target và tác động ở backend, Grafana mới trở thành điểm bắt đầu điều tra **có khả năng tương tác nhưng vẫn kiểm soát được rủi ro**.
