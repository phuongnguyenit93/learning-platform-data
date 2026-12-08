# Tổ chức dashboard bằng thư mục, nhãn và quy ước đặt tên

> **Chương:** Tái sử dụng dashboard  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một tổ chức có thể bắt đầu với vài dashboard Grafana mang tên “Overview”, “Service metrics” hoặc “Copy of API Monitoring”. Sau một năm, số dashboard có thể lên tới hàng trăm: các bản sao xuất hiện trong nhiều thư mục, người trực ca không tìm được trang chính thức, dashboard cũ trỏ tới datasource không còn tồn tại, và quyền Editor được cấp rộng hơn nhu cầu. **Vấn đề không nằm ở thiếu biểu đồ, mà ở cách phân loại, tìm kiếm và sở hữu dashboard.**

Bài này xây dựng một quy ước có thể áp dụng ngay, kết hợp ba công cụ tổ chức cơ bản:

1. **Thư mục (folders):** xác định vị trí, phạm vi sở hữu và ranh giới quản lý/quyền truy cập.
2. **Nhãn dashboard (dashboard tags):** mô tả nhiều đặc tính của một dashboard để tìm kiếm, lọc và phân loại chéo.
3. **Quy ước đặt tên (naming conventions):** giúp người dùng nhận biết mục tiêu, dịch vụ và phạm vi ngay từ danh sách tìm kiếm.

Trong chương *Tái sử dụng dashboard*, “tái sử dụng” không có nghĩa sao chép một trang cho từng đội hoặc từng cluster. Một dashboard chuẩn, được đặt đúng thư mục, có tags nhất quán, biến truy vấn hợp lý và UID ổn định sẽ dễ được nhiều người dùng tìm và tái sử dụng hơn. Nội dung tập trung vào dashboard trong Grafana, có liên hệ Prometheus, Loki và Tempo; không thay tags bằng quyền truy cập và không nhầm dashboard tags với metric labels.

**Kết quả học tập:** thiết kế cây thư mục theo ownership; phân biệt thư mục và tags; đặt tên có quy tắc; quản lý tags bằng từ vựng chuẩn; giữ UID và links khi tái tổ chức; đánh giá quyền kế thừa; tổ chức dashboard được provisioning/GitOps; lập kế hoạch di chuyển dashboard cũ; và kiểm thử khả năng tìm kiếm, quyền truy cập, tái sử dụng.

## 1. Bốn khái niệm phải phân biệt

| Khái niệm | Câu hỏi chính | Ví dụ | Không dùng để |
|---|---|---|---|
| **Folder** | Dashboard thuộc phạm vi quản lý nào? | `Checkout Team / Operations` | Gắn đồng thời nhiều chủ đề không liên quan |
| **Dashboard tag** | Dashboard có những đặc tính gì? | `team:checkout`, `signal:logs`, `intent:triage` | Cấp quyền hay bảo vệ dữ liệu |
| **Dashboard title** | Người đọc cần nhận ra điều gì? | `Checkout | Service | RED overview` | Thay UID hoặc mô tả tất cả cấu hình |
| **Dashboard UID** | Dashboard nào được nhận diện ổn định? | `checkout-red-overview` | Hiển thị ngữ nghĩa cho người dùng |

Thư mục có cấu trúc phân cấp, mỗi dashboard nằm ở **một** folder trong một tổ chức Grafana. Tags là tập thuộc tính: một dashboard có thể có nhiều tags và xuất hiện trong nhiều kết quả lọc khác nhau. Title có thể đổi khi dashboard đổi mục tiêu hoặc ngôn ngữ; UID nên được giữ ổn định vì links/provisioning có thể dùng nó.

### Minh họa

~~~text
Folder: Checkout Team / Operations
Dashboard title: Checkout | Service | RED overview
Dashboard UID: checkout-red-overview
Tags:
  - team:checkout
  - intent:overview
  - signal:metrics
  - maturity:stable
  - scope:service
~~~

Nếu chuyển dashboard sang folder khác nhưng giữ UID, định danh dashboard thường vẫn ổn định trong cùng Grafana organization. Tuy nhiên, quyền truy cập có thể thay đổi do folder mới; đừng đánh đồng “link còn đúng” với “người dùng còn được phép xem”.

## 2. Vì sao không gom mọi thứ vào một danh sách?

Giả sử team Checkout dùng ba nguồn dữ liệu:

- Prometheus để xem request rate, error ratio, latency và resource utilization.
- Loki để phân tích lỗi ứng dụng, deployment log và request ID.
- Tempo để điều tra spans, trace waterfall và dependency latency.

Một dashboard có thể dùng nhiều nguồn. Nếu tạo thư mục `Metrics`, `Logs`, `Traces` ở cấp cao nhất, người dùng sẽ phải quyết định “dashboard tổng hợp đặt ở đâu?”, và cùng một service bị chia rời theo công nghệ.

**Quy tắc thực dụng:** dùng folders chủ yếu cho **ownership và phân quyền**, tags cho **các trục phân loại chéo** như tín hiệu, mục đích, mức trưởng thành; title thể hiện câu hỏi vận hành.

### Quyết định bằng các câu hỏi

| Câu hỏi | Cách tổ chức gợi ý |
|---|---|
| Ai chịu trách nhiệm cập nhật dashboard? | Folder theo team/owner |
| Ai được phép xem hoặc sửa? | Folder permissions; tránh folder cha có quyền quá rộng |
| Dashboard dùng cho incident hay capacity? | Tag `intent:triage` hoặc `intent:capacity` |
| Dashboard chủ yếu dùng logs hay metrics? | Tag `signal:logs` / `signal:metrics`, có thể gắn nhiều |
| Dashboard là bản chuẩn hay bản thử nghiệm? | Tag `maturity:stable` / `maturity:draft` |
| Dashboard phục vụ service nào? | Title, tag `service:checkout` và biến service nếu dùng chung |
| Dashboard dùng cho production riêng do quyền khác? | Folder riêng theo security boundary, không chỉ tag |

Không có cây thư mục duy nhất đúng cho mọi tổ chức. Nếu hai nhóm có quyền khác nhau hoặc vòng đời phát hành khác nhau, đặt chúng ở hai folder có ownership rõ ràng thường quan trọng hơn việc giữ cây thật ngắn.

## 3. Thiết kế cây thư mục theo ownership

Ví dụ cho hệ thống đa nhóm:

~~~text
Dashboards (giao diện Grafana)
├── Shared Operations
│   ├── On-call
│   └── Platform Overview
├── Platform Team
│   ├── Kubernetes
│   └── Observability Backends
├── Checkout Team
│   ├── Service Monitoring
│   └── Incident Diagnostics
└── Payments Team
    ├── Service Monitoring
    └── Incident Diagnostics
~~~

Trong sơ đồ, “Dashboards” là trang gốc của Grafana, không nhất thiết là tên folder thật. Các thư mục cấp cao là ranh giới ownership; các thư mục con phân loại theo nhiệm vụ. Một dashboard Checkout có thể chứa cả metrics, logs và trace links trong cùng trang.

### Ràng buộc về tên và độ sâu

Theo tài liệu Grafana hiện hành:

- Có thể lồng folder **tối đa bốn cấp**; kiểm tra khả năng của phiên bản triển khai.
- **Tên folder không được chứa dấu gạch dưới (`_`) hoặc dấu phần trăm (`%`)**.
- Nếu folder chứa Grafana Alerting resources, **tránh dấu slash (`/` hoặc `\`)** trong tên vì alert rules có hạn chế với dấu này.
- Folder names cần rõ ràng và đủ phân biệt trong vị trí tạo; không tạo nhiều folder gần giống nhau làm người dùng tưởng là hai bản chính thức.

Ví dụ tên nên dùng: `Checkout Team`, `Production Operations`, `API Diagnostics`. Không dùng `checkout_team` hoặc `99% Health` làm folder name.

### Khi nào cần thêm tầng?

Thêm subfolder khi xuất hiện ít nhất một nhu cầu rõ:

1. Có nhóm con chịu trách nhiệm riêng hoặc vòng đời riêng.
2. Có ranh giới quyền cần tách.
3. Có quá nhiều dashboard cùng cấp khiến duyệt thủ công khó khăn.
4. Có bộ dashboard cần provision/review riêng.

Không tạo một subfolder cho mỗi dashboard đơn lẻ chỉ để cây thư mục trông đầy đủ. Độ sâu lớn làm điều hướng dài, nhất là trên màn hình nhỏ.

## 4. Folder không phải chỉ là thư mục trình bày

Grafana dùng folder làm đơn vị quản lý truy cập cho dashboards và nhiều tài nguyên khác, trong đó có alert rules và library panels tùy tính năng/phiên bản. Quyền cấp trên folder được kế thừa xuống các subfolders và dashboards nằm trong đó.

### Mô hình View / Edit / Admin

| Quyền folder | Khả năng chính | Nhóm phù hợp |
|---|---|---|
| **View** | Xem folder, dashboards được phép và các tài nguyên liên quan | On-call/viewers |
| **Edit** | Tạo/chỉnh sửa dashboards và các tài nguyên được hỗ trợ trong folder | Maintainers |
| **Admin** | Quản lý folder permissions ngoài quyền Edit | Team owners/administrators |

Quyền thực tế còn phụ thuộc organization role và Enterprise/Cloud RBAC. Một người có quyền từ parent folder sẽ **không bị giảm quyền bằng một rule hẹp hơn ở child folder**; Grafana áp dụng quyền hiệu lực theo các quy tắc kế thừa/độ ưu tiên, không lấy mức thấp hơn ở folder con để chặn quyền cao hơn ở folder cha.

### Ví dụ sai

~~~text
Production
├── Public Dashboards
└── Sensitive Diagnostics
~~~

Nếu toàn bộ Editors đã có quyền Edit trên `Production`, thiết lập View riêng trên `Sensitive Diagnostics` không chắc loại bỏ được quyền Edit kế thừa. Muốn phân tách quyền thật, hãy thiết kế folder cha và các nhánh phù hợp ngay từ đầu.

### Ví dụ nên dùng

~~~text
Shared Dashboards       → all relevant viewers: View
Payments Team           → payments maintainers: Edit/Admin
Restricted Operations   → authorized incident group only
~~~

Đừng coi title, dashboard tag hay hidden variable là security boundary. Datasource/backend tenant permissions vẫn phải được cấu hình phù hợp, đặc biệt khi panels truy vấn Loki logs hoặc Tempo traces chứa thông tin nhạy cảm.

### Mặc định quyền khi tạo folder

Tài liệu Grafana hiện hành phân biệt **folder tạo qua UI** và **folder tạo bằng as-code**: quyền mặc định có thể khác nhau. Ví dụ, folder UI có thể có các grant cho organization roles Viewer/Editor/Admin, trong khi folder as-code chỉ có các grants được khai báo cùng quyền Admin role mặc định. Sau khi tạo folder, luôn **kiểm tra effective permissions thực tế**, không dựa vào giả định.

## 5. Dashboard tags là metadata tìm kiếm, không phải labels của metrics

Trong Grafana, **dashboard tags** phục vụ phân loại dashboard trong giao diện. Chúng không giống:

- **Prometheus labels:** chiều của metric series, ví dụ `service_name="checkout"`.
- **Loki stream labels:** nhãn để chọn log streams, ví dụ `environment="prod"`.
- **OpenTelemetry attributes:** metadata của resource/span/log.
- **Dashboard template variables:** các lựa chọn như `${environment}`, `${service}` dùng để thay tham số query.

Ví dụ dashboard có tag `signal:traces` không có nghĩa query Tempo sẽ chạy, không chứng minh một datasource Tempo đã được cấu hình và cũng không tự cấp quyền truy vấn trace.

| Thuộc tính | Dashboard tag | Prometheus label | Dashboard variable |
|---|---|---|---|
| Mục tiêu | Phân loại dashboard | Định danh chiều của time series | Điều khiển lựa chọn truy vấn |
| Gắn vào | Dashboard metadata | Metric samples/series | Dashboard state |
| Tìm kiếm Grafana | Có, qua filter tags | Không trực tiếp thay dashboard tags | Không thay tìm kiếm dashboard |
| Quyền truy cập | Không | Không phải Grafana RBAC | Không phải Grafana RBAC |
| Ví dụ | `intent:triage` | `service="checkout"` | `service = checkout` |

Một tag không thay đổi được query, time range, permissions hay datasource. Hãy dùng tags như **một hệ thống danh mục**, không biến chúng thành logic nghiệp vụ.

## 6. Thiết kế từ vựng tags chuẩn

Không nhất thiết cần hàng trăm tags. Một bộ từ vựng nhỏ, kiểm soát được, mang lại hiệu quả tìm kiếm cao hơn những từ khóa tự phát.

### Bộ tags đề xuất

| Trục | Tags ví dụ | Ý nghĩa |
|---|---|---|
| Team owner | `team:checkout`, `team:platform` | Đội duy trì nội dung |
| Intent | `intent:overview`, `intent:triage`, `intent:capacity` | Công việc dashboard hỗ trợ |
| Primary signal | `signal:metrics`, `signal:logs`, `signal:traces` | Dữ liệu/tín hiệu chính |
| Scope | `scope:service`, `scope:instance`, `scope:cluster` | Mức tổng hợp |
| Maturity | `maturity:draft`, `maturity:stable`, `maturity:deprecated` | Trạng thái quản trị |
| Domain | `domain:payments`, `domain:checkout` | Lĩnh vực sản phẩm |
| Environment | `env:prod`, `env:staging` | Chỉ khi dashboard dành riêng cho môi trường |
| Platform | `platform:k8s`, `platform:vm` | Loại runtime chủ đạo |

Cú pháp `nhóm:giá-trị` ở đây là **quy ước của nhóm**, không phải cú pháp filter có ý nghĩa đặc biệt được Grafana tự phân tích. Grafana coi mỗi chuỗi như một tag.

### Nguyên tắc chọn tag

1. Dùng một cách viết chuẩn, ví dụ chữ thường và dấu gạch nối ở phần value.
2. Không tạo cả `team:payments`, `team:payment` và `payments-team` cho cùng một đội.
3. Giữ số tag thiết thực, ví dụ 3–7 tag cho dashboard thông thường; số này là **khuyến nghị quản trị**, không phải giới hạn hệ thống.
4. Tag phải phản ánh thực tế; dashboard chưa có logs không tự gắn `signal:logs`.
5. Dùng `maturity:deprecated` khi đã có kế hoạch ngừng sử dụng, không để bản cũ không có dấu hiệu.
6. Không gắn `env:prod` cho dashboard dùng variable chọn được cả staging và production nếu tag khiến người dùng hiểu nó chỉ cho production.
7. Mỗi tag dài **tối đa 50 ký tự, kể cả khoảng trắng**, theo tài liệu Grafana hiện hành.

### Vì sao chuẩn hóa chính tả quan trọng?

Khi thêm tag đã có, Grafana yêu cầu nhập cùng cách viết; viết khác có thể tạo một tag mới. Vì vậy, nên có danh mục tags được đội quản trị duyệt, ví dụ bảng mapping và quy định thêm tag mới trong pull request.

## 7. Kết hợp nhiều tags để tìm dashboard

Trên trang Dashboards, người dùng có thể lọc theo tags. **Khi chọn nhiều tags, Grafana trả những dashboard chứa tất cả tags đã chọn** — quan hệ giao (*AND*), không phải hợp (*OR*).

### Ví dụ

| Dashboard | Tags |
|---|---|
| Checkout | Service | RED overview | `team:checkout`, `intent:overview`, `signal:metrics` |
| Checkout | Incident | Logs | `team:checkout`, `intent:triage`, `signal:logs` |
| Checkout | Incident | Traces | `team:checkout`, `intent:triage`, `signal:traces` |
| Payments | Incident | Logs | `team:payments`, `intent:triage`, `signal:logs` |

Lọc `team:checkout` + `intent:triage` trả hai dashboard Checkout Incident ở trên. Thêm `signal:logs` chỉ còn dashboard Logs, vì dashboard Traces không có tag Logs.

### Chiến lược tìm kiếm

- **Tìm theo ownership:** chọn `team:checkout`.
- **Tìm dashboard phục vụ sự cố:** chọn `intent:triage`.
- **Tìm dashboard logs của Checkout:** chọn đồng thời `team:checkout` và `signal:logs`.
- **Tìm theo tên cụ thể:** tìm chuỗi “Checkout” hoặc “RED overview” trên trang Dashboards.
- **Không tìm thấy:** kiểm tra tag spelling, folder, quyền và trường hợp đang tìm trong folder không bao gồm kết quả từ subfolder.

Tìm kiếm tên theo tài liệu Grafana không phân biệt chữ hoa/chữ thường. Riêng dashboard tag nên dùng chính tả/case đồng nhất để tránh phân loại trùng lặp.

## 8. Quy ước tên dashboard: người đọc phải nhận ra mục đích

Một quy tắc dễ áp dụng cho application dashboards:

~~~text
<Service hoặc hệ thống> | <Scope> | <Intent>
~~~

Ví dụ:

| Tên kém rõ | Tên đề xuất | Vì sao tốt hơn |
|---|---|---|
| `Overview` | `Checkout | Service | RED overview` | Có service và mục đích |
| `Dashboard 2` | `Checkout | Instance | Pod health` | Có scope điều tra |
| `Logs copy` | `Checkout | Logs | Error triage` | Phân biệt loại nội dung |
| `Kubernetes` | `Platform | Cluster | Capacity` | Nêu mức tổng hợp |
| `Metrics new final` | `Payments | Service | Latency & errors` | Không chứa trạng thái chỉnh sửa tạm |
| `Prod dashboard` | `Shared Services | Service | Availability` | Chỉ rõ phạm vi nghiệp vụ |

Các dấu `|` dùng để phân tách phần trong **title**; đây là lựa chọn phong cách, không phải cú pháp Grafana. Nếu tên dài, giữ phần phân biệt quan trọng ở đầu để kết quả tìm kiếm dễ đọc.

### Trật tự và tính nhất quán

- **Phần 1 — Hệ thống/service:** Checkout, Payments, Platform, Kafka.
- **Phần 2 — Scope:** Service, Instance, Cluster, Node, Operation, Dependency.
- **Phần 3 — Intent:** Overview, RED, Logs, Traces, SLO, Capacity, Triage.
- **Phần 4 — Môi trường:** chỉ bổ sung `(Prod)`, `(Staging)` nếu thực sự có dashboard tách biệt với variable scope.

Không viết `Prod` trong title nếu cùng dashboard có selector cho cả staging và production mà người dùng có thể thay đổi. Khi đó title trung tính và biến `environment` biểu diễn trạng thái hiện tại chính xác hơn.

### Ngôn ngữ và ký tự

Một tổ chức có thể dùng tiếng Việt hoặc tiếng Anh; quan trọng là dùng **một chuẩn được chấp thuận**. Ví dụ:

~~~text
Checkout | Dịch vụ | Tổng quan RED
Checkout | Instance | Sức khỏe pod
Checkout | Thao tác | Lỗi và độ trễ
~~~

Không thêm timestamps, initials người tạo hoặc “final-v3” vào tên dashboard chính thức. Lịch sử thay đổi thuộc version control hoặc dashboard history, không nên sống trong title.

## 9. Title, slug, UID và đường link ổn định

Grafana dashboards có UID dùng trong URL, thường có dạng:

~~~text
/d/checkout-red-overview/checkout-service-red-overview
~~~

Trong đó:

- `checkout-red-overview`: UID dashboard (định danh ổn định trong Grafana instance/org).
- `checkout-service-red-overview`: phần slug dễ đọc, có thể thay đổi khi đổi title.

**Nguyên tắc:** đặt UID ổn định ngay khi tạo dashboard quản lý bằng code hoặc khi chuẩn bị chia sẻ rộng rãi. Đổi title/move folder không phải lý do tự tạo UID mới; làm vậy có thể phá links, bookmarks và integrations.

### Mẫu UID

~~~text
checkout-service-overview
checkout-instance-health
checkout-logs-triage
platform-k8s-capacity
payments-service-latency
~~~

UID nên ngắn, đặc trưng, không trùng trong phạm vi Grafana tương ứng, không chứa thông tin nhạy cảm. Khi nhập dashboard JSON ở một instance khác, kiểm tra collision với dashboard đã có cùng UID để tránh cập nhật nhầm.

### Những thay đổi có thể gây tác động

| Thao tác | UID | Link/ quyền |
|---|---|---|
| Đổi title | Thường giữ nguyên nếu chỉ sửa title | Slug thay; link theo UID nên vẫn nhận diện dashboard |
| Đổi folder | Thường giữ UID | Folder permissions mới có thể đổi quyền |
| Duplicate/Save as | Cần UID mới cho bản mới | Link phải trỏ UID mới nếu muốn xem bản sao |
| Provision lại cùng UID | Grafana có thể cập nhật dashboard hiện có | Cần review cấu hình để tránh ghi đè ngoài ý muốn |
| Xóa dashboard | UID không còn trỏ tài nguyên đang hoạt động | Kiểm tra khả năng restore, links và phụ thuộc |

**Không tự xem URL UID là lớp bảo mật:** ai có quyền truy cập tài nguyên vẫn phải chịu RBAC/datasource authorization; việc biết UID không nên tạo thêm quyền.

## 10. Dashboard description và metadata bổ trợ

Folder/tags/title giúp **tìm được** dashboard; description giúp người tìm **biết có nên dùng** dashboard đó hay không.

Một mô tả tốt trả lời:

- Dashboard theo dõi service hoặc thành phần nào?
- Mục đích là overview, capacity, SLO hay incident triage?
- Data sources nào được dùng (Prometheus, Loki, Tempo)?
- Những variables nào quyết định phạm vi?
- Ai là owner và kênh hỗ trợ?
- Có giới hạn nào: sampling, retention, deprecated metrics, thiếu datasource?
- Dashboard chuẩn/đang thử nghiệm/đã deprecated?

### Mẫu mô tả

> Dashboard chuẩn cho đội Checkout, phục vụ điều tra traffic, error ratio và p95/p99 latency theo environment/cluster/service. Metrics từ Prometheus; data links mở Loki logs và Tempo traces khi có trace ID. Owner: Checkout Team. Scope: một environment và cluster tại mỗi thời điểm. Traces có thể không đầy đủ do sampling/retention. Dashboard được quản lý qua GitOps; thay đổi đề xuất qua code review.

Nếu tổ chức dùng danh mục dashboard riêng hoặc runbook, có thể thêm link trong description hoặc dashboard links, nhưng đừng chèn secrets, tokens hay URL chứa PII.

## 11. Quy trình tạo folder và gán dashboard bằng giao diện

### Tạo folder

1. Mở Grafana và vào **Dashboards**.
2. Chọn **New → New folder**, hoặc mở folder cha rồi tạo subfolder.
3. Nhập tên rõ ràng, không có `_` hoặc `%`; tránh dấu slash nếu lưu alert rules.
4. Kiểm tra vị trí trong cây và giới hạn bốn cấp.
5. Chọn Create.
6. Mở folder, kiểm tra quyền ở **Folder actions → Manage permissions** hoặc giao diện tương đương.

UI và tên menu có thể thay đổi theo Grafana version. Không đoán folder đã tạo nếu người dùng thiếu Folder Creator/Edit permission; kiểm tra thông báo và cây thực tế.

### Đưa dashboard vào folder

1. Mở dashboard cần di chuyển hoặc tạo dashboard mới.
2. Chọn folder thích hợp khi Save, hoặc dùng chức năng Move trong trang Dashboards.
3. Giữ nguyên UID khi chỉ chuyển folder cho cùng dashboard.
4. Xác nhận dashboard xuất hiện tại folder đích.
5. Thử URL trực tiếp và kiểm tra user roles sau khi chuyển.
6. Nếu dashboard do provisioning quản lý, chỉnh ở nguồn provisioning/GitOps trước để tránh thay đổi qua UI bị ghi đè.

### Không xóa folder để “dọn nhanh”

Xóa folder có thể ảnh hưởng các dashboards và tài nguyên liên quan, và tài liệu Grafana hiện hành cảnh báo thao tác xóa folder là tức thời, không đảo ngược như lịch sử xóa dashboard. Trước khi xóa, phải kiểm tra toàn bộ nội dung, owners, permissions và phụ thuộc.

## 12. Gán tags và kiểm chứng tìm kiếm

Theo giao diện Grafana gần đây:

1. Mở dashboard.
2. Chọn **Edit → Dashboard options → View all settings** (hoặc đường dẫn tương đương của phiên bản đang dùng).
3. Trong **General → Tags**, nhập tag có sẵn hoặc thêm tag mới.
4. Ghi đúng chính tả tag thuộc danh mục chuẩn.
5. Save dashboard.
6. Quay về Dashboards, xác nhận tag hiển thị trong cột Tags.
7. Lọc từng tag và tổ hợp nhiều tags để xác nhận kết quả.

### Kiểm thử cụ thể

Gán các tags:

~~~text
team:checkout
intent:overview
signal:metrics
scope:service
maturity:stable
~~~

Lọc `team:checkout` + `intent:overview` phải thấy dashboard. Lọc thêm `signal:logs` không nên thấy nó nếu dashboard chỉ có `signal:metrics`. Đây là hành vi dự kiến của phép lọc AND.

### Không đặt tag trùng nghĩa

Nếu danh mục chuẩn dùng `intent:triage`, không tự thêm `incident`, `debug`, `troubleshooting` như ba tags khác có cùng ý nghĩa nếu không có quy tắc phân biệt. Khi cần mở rộng từ vựng, hãy thay đổi định nghĩa một lần rồi áp dụng nhất quán.

## 13. Khả năng khám phá: browse, search, tags và links

Có bốn cách người dùng tìm lại một dashboard:

| Cách | Khi nào hữu ích | Rủi ro nếu thiếu quản trị |
|---|---|---|
| Browse folders | Biết team/owner | Cây quá sâu hoặc dashboard sai folder |
| Search title | Biết service, scope, intent | Nhiều title giống nhau |
| Filter by tags | Biết loại nhiệm vụ/signal/maturity | Tags viết sai, thiếu hoặc quá nhiều |
| Dashboard links/bookmarks | Đang đi từ overview sang detail | Link dùng UID cũ hoặc thiếu quyền |

Trong Grafana, tìm kiếm theo tên có thể dùng một phần chuỗi và không phân biệt hoa/thường. Khi tìm **trong một folder**, kết quả không tự bao gồm mọi subfolder; muốn tìm toàn cây, trở về trang Dashboards/gốc hoặc dùng chức năng tìm kiếm phù hợp.

### Ví dụ kịch bản on-call

Người trực ca cần dashboard logs của Checkout:

1. Tìm `Checkout` trong Dashboards.
2. Hoặc lọc `team:checkout` + `signal:logs`.
3. Chọn trang tên `Checkout | Logs | Error triage`.
4. Dùng dashboard variables để chọn đúng environment, cluster, service.
5. Từ đó mở Tempo nếu có trace ID và quyền.

Đây là **khả năng tái sử dụng thực tế**: người trực ca không cần yêu cầu ai đó gửi “link mới nhất” hoặc tạo bản sao chỉ để thay đổi vài selector.

## 14. Tái sử dụng dashboard trước khi quyết định sao chép

Một dashboard có ba biến `environment`, `cluster`, `service` có thể phục vụ nhiều service và cluster nếu:

- Các datasource và metric/log schemas tương thích.
- Quyền truy cập của những người dùng được đáp ứng.
- Query có biến phù hợp và không hard-code tên service.
- Các panels có ý nghĩa giống nhau ở những service được chọn.
- Owner chịu trách nhiệm dashboard dùng chung và kiểm tra thay đổi.

### Ví dụ template overview dùng chung

~~~promql
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

PromQL giả định `http_requests_total` có các labels này; xác minh trong Explore trước. Dashboard có thể chọn checkout hoặc payment mà không phải Save as bản mới. Giữ biến ở dashboard và dùng tags để cho người dùng biết đây là dashboard dùng chung.

### Khi nào nên tạo dashboard riêng?

| Hoàn cảnh | Giải pháp gợi ý |
|---|---|
| Hai service dùng cùng metrics/labels và cùng bộ panel | Một dashboard dùng variables |
| Hai service có owners khác nhau nhưng cùng quyền đọc | Shared folder hoặc dashboard chung có ownership rõ |
| Service đặc thù có metric nghiệp vụ/operation riêng | Một dashboard chuyên biệt với tên/UID riêng |
| Production và staging cần **quyền truy cập khác nhau** | Tách folder và/hoặc dashboard theo security boundary, kèm datasource/backend authorization |
| Cần thử thay đổi lớn mà không ảnh hưởng on-call | Bản draft tách biệt có UID/tag maturity rõ |
| Cần snapshot lịch sử bất biến cho báo cáo | Export/snapshot có vòng đời, không đặt nhầm là dashboard live chính thức |

**Không tạo các bản `Checkout Overview - copy`, `Checkout Overview - Copy 2` chỉ vì mỗi người thích một time range khác nhau.** Time picker và variables giải quyết phần lớn khác biệt hiển thị.

## 15. Dashboard reuse khác library panel reuse

Folder, tags và naming giúp người dùng **tìm và dùng lại dashboard**. **Library panels** là một cơ chế khác: một panel có thể được quản lý và dùng lại trong nhiều dashboards, với khả năng tái sử dụng định nghĩa panel theo tính năng/version được hỗ trợ.

### Phân biệt

| Nhu cầu | Công cụ phù hợp |
|---|---|
| Người dùng tìm dashboard chuẩn cho Checkout | Folder + title + tags |
| Một dashboard dùng cho nhiều service | Variables/datasource mapping |
| Nhiều dashboard cùng hiển thị panel SLO hoặc latency chuẩn | Library panel nếu khả năng phù hợp |
| Một dashboard link tới dashboard khác | Dashboard links/Data links với UID |
| Cần tạo dashboard từ một cấu hình quản lý bằng Git | Dashboard provisioning/IaC |

Library panel có lifecycle và quyền liên quan đến folders; nó không thay thế dashboard tags, title và variable conventions. Nếu panel query phụ thuộc variables, các dashboards sử dụng panel đó phải cung cấp những variables/labels có ý nghĩa tương thích.

### Ví dụ lỗi tái sử dụng panel

Một library panel định nghĩa `${service}` nhưng được thêm vào dashboard không có variable `service`. Kết quả có thể No data hoặc query sai. Đặt panel dùng chung trong folder thích hợp chưa tự tạo variable của dashboard; cần kiểm tra dependency trước khi reuse.

## 16. Dashboard links và UID giúp danh mục có đường điều hướng

Sau khi tổ chức folders và tags, hãy tạo luồng điều tra từ overview sang detail:

~~~mermaid
flowchart LR
    O["Shared Operations / Fleet overview"] --> S["Checkout | Service | RED overview"]
    S --> I["Checkout | Instance | Pod health"]
    S --> L["Checkout | Logs | Error triage"]
    S --> T["Checkout | Traces | Trace search"]
    I --> L
    L --> T
~~~

Các dashboard có thể nằm ở các folders khác nhau nếu quyền/owner cần tách. Links nên dùng **UID**, không ghép path folder/title bằng tay để tìm đích.

### Ví dụ đường dẫn dashboard

~~~text
/d/checkout-instance-health/checkout-instance-pod-health?var-environment=staging&var-cluster=stg-a&var-service=checkout&from=now-1h&to=now
~~~

Trong Data links, có thể truyền current time range và biến:

~~~text
/d/checkout-instance-health/checkout-instance-pod-health?${__all_variables}&${__url_time_range}
~~~

Chỉ dùng `${__all_variables}` khi hai dashboards có cùng variable names/ý nghĩa. Nếu destination dùng tên biến khác, map bằng `var-<tên-đích>` tường minh. Không để link mở đúng UID nhưng sai environment/time range.

### Kiểm tra trước khi tái tổ chức

1. Liệt kê dashboards đóng vai trò hub/landing page.
2. Xác định các UID đích đang được link tới.
3. Ghi trường hợp link trỏ URL theo title/slug không ổn định.
4. Đổi folder/title nhưng không đổi UID khi chỉ đổi cách tổ chức.
5. Thử link trong quyền Viewer.
6. Xác nhận variable state và time range được giữ.

## 17. Provisioning: folder, title, tags và UID như code

Trong triển khai dùng GitOps, các thuộc tính dashboard và vị trí folder nên được **quản lý tại nguồn cấu hình**, không chỉ chỉnh thủ công trên UI. Grafana hỗ trợ file provisioning cho dashboard; các nền tảng mới có thể dùng thêm Terraform, API, Git Sync hoặc resource-oriented workflows tùy phiên bản.

### File provider YAML (ví dụ)

~~~yaml
apiVersion: 1
providers:
  - name: checkout-dashboards
    orgId: 1
    folder: Checkout Team
    folderUid: checkout-team
    type: file
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards/checkout
~~~

Giải thích:

- `name`: định danh provider, không phải tên dashboard.
- `orgId`: organization có dashboard.
- `folder` và `folderUid`: xác định folder đích theo khả năng provider/version.
- `type: file`: đọc dashboards từ filesystem.
- `disableDeletion`: điều khiển hành vi xóa khi dữ liệu provisioning bị bỏ, cần kiểm thử theo version.
- `updateIntervalSeconds`: chu kỳ kiểm tra nội dung nguồn.
- `allowUiUpdates: false`: tránh sửa source-of-truth bằng UI.
- `options.path`: thư mục chứa các dashboard definition files.

Đây là **mẫu cấu hình minh họa để học**, không phải thao tác đã chạy trên hệ thống. Trong môi trường thật phải xác minh Grafana version, filesystem mount, quyền đọc, orgId và cấu hình của provider. Không tự tạo provider chồng lấn nơi đã có ownership.

### Dashboard metadata trong JSON

~~~json
{
  "uid": "checkout-red-overview",
  "title": "Checkout | Service | RED overview",
  "tags": [
    "team:checkout",
    "intent:overview",
    "signal:metrics",
    "scope:service",
    "maturity:stable"
  ],
  "timezone": "browser",
  "refresh": "30s"
}
~~~

Đây là **trích đoạn thuộc tính** của dashboard model, không phải file JSON dashboard hoàn chỉnh có đủ panels, schemaVersion và các fields mà version đang dùng cần. Khi export từ Grafana, giữ đúng cấu trúc export theo model/version (classic JSON hay v2 resources) rồi chỉnh metadata trong nguồn quản lý.

### Folder từ cấu trúc thư mục filesystem

Nếu muốn dựng Grafana folders theo cấu trúc files, provider hỗ trợ:

~~~yaml
apiVersion: 1
providers:
  - name: team-dashboards
    type: file
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards
      foldersFromFilesStructure: true
~~~

Khi dùng `foldersFromFilesStructure: true`, **không cấu hình đồng thời `folder` hoặc `folderUid` ở provider đó**. Tài liệu hiện hành mô tả khả năng tái dựng nested folders theo filesystem, với giới hạn độ sâu bốn cấp.

### Hai chiến lược, không pha trộn tùy tiện

| Chiến lược | Lợi ích | Lưu ý |
|---|---|---|
| Provider trỏ folder/UID cố định | Tách ownership theo provider dễ hiểu | Duy trì folder IDs khi di chuyển nhiều instance |
| foldersFromFilesStructure | Cây trên đĩa phản ánh cây Grafana | Không set folder/folderUid cho provider này; kiểm tra tên thư mục/độ sâu |

Tạo hai providers cùng quản lý một UID/dashboard có thể dẫn tới cạnh tranh cập nhật. Quy định một source-of-truth cho mỗi UID.

## 18. Kết hợp provisioning với phân quyền

**Dashboard provisioning không tự đồng nghĩa đã áp dụng đúng folder permissions.** Việc đặt dashboard trong folder không cấp chính xác các team grants mong muốn. Các grants có thể được quản lý qua Grafana UI, API, Terraform hoặc công cụ RBAC tương ứng, tùy chính sách và phiên bản.

### Quy trình có kiểm soát

1. Tạo/định danh folder bằng UID ổn định.
2. Xác định owner, team View/Edit/Admin và các quyền kế thừa.
3. Cấp quyền folder bằng cơ chế được tổ chức duyệt.
4. Triển khai dashboard JSON với UID/title/tags chuẩn vào folder.
5. Kiểm tra một người có quyền Viewer và một người có quyền Editor.
6. Kiểm tra dữ liệu nguồn: datasource access và backend tenant.
7. Lặp lại kiểm thử sau mỗi lần chuyển folder hoặc đổi ownership.

### Cẩn thận với as-code và UI

Tài liệu Grafana hiện hành cảnh báo folder tạo qua UI và folder tạo bằng as-code có thể khởi tạo quyền mặc định khác nhau. Không thể dự đoán quyền chỉ từ tên folder. Hãy xem effective permissions; nếu nhóm đã có quyền cao từ parent folder, việc gán quyền thấp ở child không thực sự hạn chế được họ.

### Không dùng tag để bảo mật

Ví dụ tag `confidential` hoặc `team:security` chỉ giúp phân loại; **không giới hạn ai có thể xem dashboard, query hay dữ liệu**. Nếu dashboard cần chứa logs có thông tin nhạy cảm, phải thiết kế folder/datasource/backend permissions phù hợp và thực thi data minimization.

## 19. Di chuyển dashboard cũ sang cấu trúc mới

Một cuộc tái tổ chức thành công không chỉ đổi tên hàng loạt. Cần kiểm kê, phê duyệt owner, ổn định UID, kiểm tra quyền và theo dõi redirects/links.

### Giai đoạn 1 — Kiểm kê

Ghi cho từng dashboard:

| Trường | Ý nghĩa |
|---|---|
| UID hiện tại | Để giữ link và nhận dạng |
| Title hiện tại | Nhận ra dashboard khi kiểm kê |
| Folder hiện tại | Vị trí và quyền kế thừa hiện nay |
| Owner/team | Ai chịu trách nhiệm |
| Data sources | Prometheus/Loki/Tempo hoặc nguồn khác |
| Tags hiện tại | Phân loại đang có |
| Mục đích | Overview, triage, capacity, SLO, v.v. |
| Tình trạng | Stable, draft, duplicate, deprecated |
| Links phụ thuộc | Dashboard hub, runbook, alert link, bookmark |
| Nguồn quản lý | UI, provisioning file, Terraform, Git Sync |

### Giai đoạn 2 — Thiết kế target

1. Đề xuất folder theo ownership và security boundaries.
2. Duyệt từ điển tags chung.
3. Đặt tên theo service/scope/intent.
4. Giữ UID cho dashboard vẫn là cùng một tài nguyên.
5. Chỉ tạo UID mới nếu thực sự tạo dashboard khác.
6. Đánh dấu bản sao cũ bằng tag maturity và mô tả link tới bản thay thế.

### Giai đoạn 3 — Di chuyển

- Sao lưu/export definitions theo workflow hiện có.
- Di chuyển một nhóm nhỏ trước, ví dụ dashboard của một service.
- Nếu dashboard được provisioning, cập nhật nguồn quản lý trước.
- Không thay đổi UID cùng lúc với folder, title, datasource và variables nếu không bắt buộc; giảm số nguyên nhân khi xảy ra lỗi.
- Không xóa folder cũ trước khi đã kiểm tra dashboards, alert rules, library panels và quyền.
- Kiểm tra links/runbooks/alert annotations và trạng thái Viewer.

### Giai đoạn 4 — Nghiệm thu

Chạy ma trận tìm kiếm, tags, quyền và link. Theo dõi feedback của người trực ca, cập nhật danh mục và chỉ xóa/deprecate bản cũ khi đã xác minh dashboard chính thức đáp ứng nhu cầu.

## 20. Dashboard ownership và vòng đời

Tái sử dụng bền vững cần biết **ai duy trì**, **trạng thái tin cậy** và **khi nào đánh giá lại**.

### Vòng đời đề xuất

~~~mermaid
flowchart LR
    D["maturity:draft"] --> R["Review owner + schema + RBAC"]
    R --> S["maturity:stable"]
    S --> U["Usage / incident feedback"]
    U --> S
    S --> P["maturity:deprecated"]
    P --> A["Archive / remove theo chính sách"]
~~~

Tags trên chỉ là metadata. Grafana **không tự chuyển trạng thái**, archive hoặc xóa dashboard chỉ vì tag `maturity:deprecated`. Cần quy trình owner review và thao tác triển khai phù hợp.

### Quy định quản trị mẫu

| Trạng thái | Ý nghĩa | Cần làm |
|---|---|---|
| `maturity:draft` | Đang phát triển hoặc thử nghiệm | Ghi owner, không coi là nguồn trực ca chính thức |
| `maturity:stable` | Được kiểm thử và vận hành | Kiểm tra schema, refresh, links, quyền định kỳ |
| `maturity:deprecated` | Sẽ không còn được duy trì | Gắn link thay thế, thời hạn chuyển, owner |

Nên kiểm tra thêm metric/label drift, datasource UID đổi, quá nhiều bản sao và dashboard không có owner. Một quy trình review định kỳ (ví dụ mỗi quý) có thể phù hợp, nhưng cadence do đội vận hành quyết định.

### Tránh dashboard rơi vào trạng thái “không ai sở hữu”

Khi một team đổi tên hoặc được sáp nhập:

1. Chuyển ownership đến team nhận trách nhiệm.
2. Xem lại folder permissions.
3. Cập nhật `team:...` tags và mô tả.
4. Xem lại links/triggers từ on-call dashboard.
5. Kiểm tra source-of-truth trong GitOps.

Không sửa mỗi title và bỏ nguyên quyền Editor của team cũ.

## 21. Tình huống thực tế: tái tổ chức 12 dashboard

Giả sử hệ thống lab có 12 dashboards:

| ID | Tên cũ | Tên mới | Folder | Tags chính |
|---|---|---|---|---|
| D01 | Overview 1 | Checkout | Service | RED overview | Checkout Team / Service Monitoring | team:checkout, intent:overview, signal:metrics |
| D02 | Error logs | Checkout | Logs | Error triage | Checkout Team / Incident Diagnostics | team:checkout, intent:triage, signal:logs |
| D03 | Traces new | Checkout | Traces | Request diagnostics | Checkout Team / Incident Diagnostics | team:checkout, intent:triage, signal:traces |
| D04 | Pods | Checkout | Instance | Pod health | Checkout Team / Service Monitoring | team:checkout, scope:instance, signal:metrics |
| D05 | Overview 2 | Payments | Service | RED overview | Payments Team / Service Monitoring | team:payments, intent:overview, signal:metrics |
| D06 | Logs payments | Payments | Logs | Error triage | Payments Team / Incident Diagnostics | team:payments, intent:triage, signal:logs |
| D07 | Slow requests | Payments | Operation | Latency | Payments Team / Service Monitoring | team:payments, scope:operation, signal:metrics |
| D08 | DB traces | Payments | Traces | Dependencies | Payments Team / Incident Diagnostics | team:payments, signal:traces, intent:triage |
| D09 | K8S health | Platform | Cluster | Health | Platform Team / Kubernetes | team:platform, scope:cluster, signal:metrics |
| D10 | Kubernetes capacity | Platform | Cluster | Capacity | Platform Team / Kubernetes | team:platform, intent:capacity, signal:metrics |
| D11 | Loki dashboards | Platform | Loki | Backend health | Platform Team / Observability Backends | team:platform, signal:metrics, domain:observability |
| D12 | SRE master | Shared | Fleet | On-call overview | Shared Operations / On-call | intent:overview, scope:service, maturity:stable |

Các tên, folders và tags là **ví dụ thiết kế**, không phải tài nguyên đã tạo trong Grafana. Những dashboard nào vẫn là cùng tài nguyên thì giữ UID trong lúc di chuyển; chỉ tạo UID mới khi dùng Save as cho một dashboard độc lập.

### Vì sao D01 và D05 không nhất thiết phải tồn tại riêng?

Nếu Checkout và Payments cùng schema và cùng quyền truy cập, một `Shared | Service | RED overview` với variable service có thể thay thế hai bản riêng. Nhưng nếu service có owner đặc thù, SLO khác hoặc quyền khác, hai dashboard có thể hợp lý. Quyết định dựa trên nhu cầu thay đổi/ownership, không phải mục tiêu giảm số dashboard bằng mọi giá.

## 22. Troubleshooting: tìm sai dashboard hoặc mất quyền

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Có nhiều dashboard tên `Overview` | Title không có service/scope | Áp dụng naming convention |
| Tìm `checkout` không thấy trang cần | Title/tag không thống nhất hoặc trang trong folder khác | Tìm tên/UID và filter đúng tags |
| Lọc hai tags không có kết quả | Grafana áp dụng phép AND | Kiểm tra tag combination |
| Tag gần giống xuất hiện hai lần | Chính tả/case khác nhau | Chuẩn hóa tag dictionary |
| Không thể tạo folder | Thiếu Folder Creator/Edit hoặc tên không hợp lệ | Kiểm tra quyền và ký tự |
| Tên folder chứa `_` hoặc `%` bị từ chối | Hạn chế tên folder | Dùng space hoặc dấu gạch nối |
| Folder alerting có dấu slash | Quy tắc đặt alert vào folder | Đổi tên folder phù hợp |
| Không tạo được tầng con mới | Chạm giới hạn độ sâu | Thiết kế lại cây tối đa bốn cấp |
| Viewer mất quyền sau khi move | Quyền kế thừa folder đích khác | Kiểm tra effective folder permissions |
| Không thể hạn chế Editor ở subfolder | Parent đã cấp Edit rộng | Đổi topology/permission cấp cha |
| Người xem đúng folder nhưng query lỗi | Datasource/backend permission không phù hợp | Kiểm tra quyền nguồn dữ liệu |
| Link cũ mở sai dashboard | UID bị đổi/trùng hoặc import ghi đè | Kiểm tra UID/source-of-truth |
| Đổi title làm slug khác | URL title-derived slug thay đổi | Dùng UID ổn định, kiểm tra redirects |
| Dashboard biến mất sau deploy | Provisioning source khác UI | Sửa files/IaC rồi triển khai |
| Tags bị trở về giá trị cũ | Provisioning overwrites UI changes | Cập nhật tags trong dashboard definition |
| Tạo bản mới nhưng vẫn trỏ bản cũ | Link giữ UID nguồn | Gán UID mới cho bản thực sự độc lập |
| Có hai nguồn provision cùng UID | Provider ownership trùng nhau | Giao một source-of-truth duy nhất |
| Dashboard trông giống nhưng query khác | Bản sao drift theo thời gian | Dùng một dashboard có variables hoặc reusable panels |
| Tìm trong folder không thấy subfolder | Search scope chỉ ở folder hiện tại | Tìm từ trang Dashboards/gốc |
| Nhãn `maturity:stable` nhưng panel hỏng | Tag không tự kiểm tra chất lượng | Quy trình owner review, query validation |
| Dataset nhạy cảm lộ qua title/URL | Metadata chứa identifiers/PII | Giảm tiết lộ và kiểm tra quyền thực tế |

**Thứ tự gỡ lỗi:** xác minh UID → title/tags → folder → quyền kế thừa → nguồn provisioning → datasource access → query thực tế. Không thay tất cả cùng lúc; mỗi thay đổi nên có test và khả năng rollback.

## 23. Ma trận kiểm thử trước và sau tái tổ chức

| ID | Tình huống | Kết quả PASS |
|---|---|---|
| G01 | Tạo folder hợp lệ | Folder đúng vị trí, tên rõ và không chứa ký tự bị cấm |
| G02 | Tạo subfolder | Cây không vượt bốn cấp |
| G03 | Gán dashboard vào folder | Dashboard xuất hiện đúng folder |
| G04 | Đổi title | UID không đổi, title mới dễ hiểu |
| G05 | Lọc tag owner | Trả đúng dashboards của team |
| G06 | Lọc hai tags | Trả giao của hai tập, không phải hợp |
| G07 | Tag dài/kém chuẩn | Được kiểm tra độ dài và chính tả trước Save |
| G08 | Move dashboard | Link theo UID được kiểm thử lại |
| G09 | Viewer của folder đích | Effective permissions đúng |
| G10 | Editor của folder cha | Không giả định child có thể giảm quyền |
| G11 | Dashboard quản lý bằng provisioning | Metadata sống qua deploy/reload |
| G12 | foldersFromFilesStructure | Cây filesystem tương ứng và không pha folder/folderUid |
| G13 | Duplicate dashboard | Bản mới có UID riêng, không ghi đè bản gốc |
| G14 | Dashboard có biến service | Dùng lại cho ít nhất hai services hợp lệ |
| G15 | Dashboard links | Điểm đến đúng UID, time range và variables |
| G16 | Maturity deprecated | Có owner, lý do và link thay thế |
| G17 | Datasource permission | Tags và folder không bypass quyền truy vấn |
| G18 | Handover | Có catalog UID/title/folder/tags/owner và kết quả kiểm thử |

## 24. Bài thực hành: xây dựng danh mục dashboard dùng lại

**Bối cảnh lab:** Có một Grafana instance với ít nhất Prometheus datasource, tùy chọn Loki và Tempo; đã có hoặc tạo dữ liệu lab cho checkout và payment. Người học được cấp quyền tạo folder/dashboard trong môi trường thực hành. Không thay quyền production nếu chưa được phê duyệt.

### Pha A — Thiết kế taxonomy

1. Ghi Grafana version, organization và nhóm user tham gia.
2. Đặt folder cấp cao theo team ownership: Checkout Team, Payments Team, Shared Operations.
3. Phân rã folder con theo nhu cầu: Service Monitoring, Incident Diagnostics.
4. Kiểm tra số cấp không vượt giới hạn và tên không chứa `_` hoặc `%`.
5. Tạo từ điển tags với ít nhất bốn trục: team, intent, signal, maturity.
6. Chọn naming convention `Service | Scope | Intent`.
7. Ghi owner và mục đích từng dashboard vào bảng inventory.

### Pha B — Tạo folders và permissions

8. Vào Dashboards → New folder, tạo ba folder cấp cao hoặc dùng folders có sẵn trong lab.
9. Tạo subfolder theo phân loại vừa đề xuất.
10. Mở Folder actions → Manage permissions.
11. Cấp View cho nhóm on-call phù hợp, Edit cho maintainers và Admin cho owners theo chính sách lab.
12. Thử user/role có quyền Viewer: xác minh đúng những folder được phép.
13. Thử quyền Editor kế thừa từ parent: ghi nhận khả năng truy cập thực tế ở child.
14. Không dùng tag để mô phỏng truy cập bị chặn.

### Pha C — Tạo dashboards có metadata chuẩn

15. Tạo dashboard `Checkout | Service | RED overview` và đặt đúng folder.
16. Thêm Prometheus panels cho request rate/error ratio/latency nếu dữ liệu có đủ labels.
17. Thêm variables environment, cluster và service để dashboard có thể dùng lại.
18. Đặt UID rõ nghĩa, không trùng; ghi trong inventory.
19. Thêm tags `team:checkout`, `intent:overview`, `signal:metrics`, `maturity:stable`.
20. Viết description có owner, datasource, scope và giới hạn.
21. Tạo một dashboard logs hoặc traces cho triage nếu lab có datasource tương ứng.
22. Đặt title/tags phản ánh đúng nội dung thật của dashboard đó.

### Pha D — Kiểm thử tìm kiếm và tái sử dụng

23. Tìm theo chuỗi Checkout, xác nhận dashboard có tên gợi nhớ.
24. Lọc `team:checkout`, ghi danh sách kết quả.
25. Lọc thêm `intent:overview`, giải thích phép AND.
26. Chọn service checkout rồi payment trên một dashboard có variable service; xác minh query đổi mà không cần Save as.
27. Tạo dashboard link từ overview sang logs/trace detail, dùng UID đích và giữ current time range/variables.
28. Click link, kiểm tra quyền và query ở đích.

### Pha E — Giả lập tái tổ chức

29. Chọn một dashboard draft và thực hiện Move sang folder khác trong lab.
30. Xác minh UID giữ nguyên, nhưng permissions có thể khác do folder đích.
31. Thêm tag `maturity:deprecated` cho dashboard bản sao không còn dùng, ghi link thay thế.
32. Không xóa dashboard/folder vĩnh viễn chỉ để làm bài; kiểm tra quy trình duyệt và backup.

### Pha F — Provisioning (nếu môi trường lab cho phép)

33. Export dashboard JSON bằng tính năng của Grafana.
34. Kiểm tra title, UID, tags trong source code, không sửa schema tùy tiện.
35. So sánh provider folder cố định với `foldersFromFilesStructure: true`; chọn một cách.
36. Dùng GitOps/provisioning của lab để cập nhật metadata trên một dashboard thử nghiệm.
37. Reload/deploy và xác minh tags, title, UID còn nguyên.
38. Thử lại quyền Viewer sau deploy và ghi kết quả.

### Pha G — Bàn giao

39. Chạy ma trận G01–G18; ghi PASS/FAIL/NOT APPLICABLE và bằng chứng.
40. Tạo catalog thể hiện UID, title, folder, owner, tags, datasource và source-of-truth.
41. Tập hợp link redacted, screenshots không chứa thông tin nhạy cảm và những hạn chế còn lại.
42. Đề xuất ba cải tiến cho danh mục cũ dựa trên khả năng tìm kiếm, giảm duplicates và quyền.

### Rubric nghiệm thu

| Tiêu chí | Trọng số tham khảo | Điều kiện đạt |
|---|---:|---|
| Folder taxonomy | 20% | Theo owner, phân lớp rõ, đúng giới hạn tên/độ sâu |
| Tags vocabulary | 20% | Nhất quán, lọc AND đúng, không dùng làm quyền |
| Naming/UID | 15% | Title có scope/intent, UID ổn định, không trùng |
| Permissions | 15% | Có test inheritance và Viewer/Editor |
| Reuse/Navigation | 15% | Một dashboard dùng được nhiều services, link đúng UID/state |
| Provisioning/Governance | 10% | Source-of-truth rõ hoặc có ghi NOT APPLICABLE |
| Evidence/Handover | 5% | Có catalog, ma trận test, ghi thiếu sót |

Các trọng số là đề xuất để tự đánh giá trong lab, không phải quy định tích hợp sẵn của Grafana.

## 25. Mẫu catalog dùng để quản lý dashboard

~~~text
Grafana organization: [org]
Grafana version: [version]
Reviewed at: [date/time]

Dashboard UID: [stable UID]
Title: [Service | Scope | Intent]
Folder path: [Team / Function]
Owner team: [team]
Contact/runbook: [non-secret link]
Tags: [team:..., intent:..., signal:..., maturity:...]
Datasource UIDs: [Prometheus / Loki / Tempo or other]
Variables: [environment, cluster, service, ...]
Audience: [on-call / SRE / dev / other]
Permissions: [Viewer / Editor / Admin scope]
Provisioning source: [UI / Git repository / provider / Terraform]
Related dashboard UIDs: [list]
Lifecycle state: [draft / stable / deprecated]
Replacement UID (if deprecated): [UID]
Last reviewed by: [owner]
Search test: [PASS/FAIL]
Link test: [PASS/FAIL]
Viewer access test: [PASS/FAIL]
Notes: [limitations and pending actions]
~~~

Đây là nội dung mẫu để tổ chức có thể đưa vào catalog nội bộ, không phải metadata bắt buộc của Grafana. Không nhập mật khẩu, token hay API keys vào catalog. Nếu có thông tin nhạy cảm về hệ thống, lưu tại nơi có quyền phù hợp.

## 26. Câu hỏi tự đánh giá

1. Phân biệt folder, dashboard tag, title và UID.
2. Vì sao một dashboard chỉ nằm ở một folder nhưng có thể có nhiều tags?
3. Khi nào nên chia folder theo team thay vì theo Metrics/Logs/Traces?
4. Vì sao dashboard tags không thể dùng làm security boundary?
5. Quyền ở parent folder ảnh hưởng child và dashboard thế nào?
6. Tại sao không thể kỳ vọng một quyền thấp ở child sẽ ghi đè quyền cao từ parent?
7. Những ký tự nào không được xuất hiện trong folder name theo tài liệu hiện hành?
8. Vì sao nên tránh slash trong folder chứa alert rules?
9. Độ sâu folder lồng nhau tối đa là bao nhiêu theo tài liệu hiện hành?
10. Dashboard tags và Prometheus labels khác nhau ở đâu?
11. Tags có thể dài tối đa bao nhiêu ký tự theo tài liệu Grafana hiện hành?
12. Chọn hai tags trong Dashboard search là phép AND hay OR?
13. Vì sao phải chuẩn hóa chính tả tags?
14. Phân biệt các tags team, intent, signal và maturity.
15. Một dashboard có variable chọn cả staging và production nên gắn tag env:prod không?
16. Cấu trúc tên `Service | Scope | Intent` giúp người trực ca ra quyết định thế nào?
17. Vì sao không nên thêm “Copy 2”, “final-v3” vào title dashboard chính thức?
18. Khi đổi title hoặc folder, tại sao nên giữ UID?
19. Khi Save as thành dashboard độc lập, vì sao phải tạo UID mới?
20. Vai trò khác nhau của dashboard links, library panels và template variables trong tái sử dụng là gì?
21. Vì sao sửa tags trong UI có thể bị provisioning ghi đè?
22. Khi nào dùng `foldersFromFilesStructure: true` và cần bỏ hai trường nào ở provider?
23. Vì sao không nên để hai provisioning providers cùng quản lý một dashboard UID?
24. Những quyền nào cần kiểm thử sau khi move dashboard sang folder mới?
25. Nếu tìm trong một folder mà không thấy dashboard ở subfolder, cần thử cách nào?
26. Vì sao tag `maturity:deprecated` không tự xóa dashboard?
27. Cần ghi những trường nào trong catalog để dashboard có owner rõ ràng?
28. Nếu dashboard không còn owner và datasource không tồn tại, bước an toàn nào phải làm trước khi xóa?

## 27. Checklist trước khi công bố danh mục dashboard

1. **Folder theo ownership:** dashboard đặt đúng team và security boundary.
2. **Tên folder hợp lệ:** không chứa `_`, `%`; tránh slash nếu chứa alerting resources.
3. **Độ sâu vừa đủ:** không vượt giới hạn phiên bản và không tạo folder đơn lẻ vô ích.
4. **Folder permissions:** kiểm tra View/Edit/Admin và kế thừa từ parent.
5. **Datasource security:** tags/title/hidden variables không thay RBAC/backend authorization.
6. **Dashboard title:** có service/hệ thống, scope và intent rõ.
7. **Dashboard UID:** ổn định, không trùng; không đổi khi chỉ sửa title/folder.
8. **Dashboard tags:** dùng vocabulary chuẩn, đúng chính tả, phản ánh nội dung thật.
9. **Tag search:** kiểm tra tổ hợp nhiều tags theo phép AND.
10. **Metadata đầy đủ:** owner, description, scope, datasource và giới hạn được ghi.
11. **Có bản chính thức:** người trực ca phân biệt stable, draft và deprecated.
12. **Không có bản sao vô ích:** ưu tiên variables và library panels khi phù hợp.
13. **Dashboard links:** kiểm tra UID, current variables và time range.
14. **Provisioning source-of-truth:** title/tags/UID/folder được quản lý đúng nơi.
15. **Folder provisioning:** không trộn provider folder cố định với `foldersFromFilesStructure`.
16. **Migration an toàn:** kiểm tra links, permissions, datasource và backup trước khi xóa.
17. **Tìm kiếm thực tế:** thử bằng cả Browse, title search và tag filters.
18. **Viewer test:** người có vai trò trực ca xem đúng dashboards, không có quyền sửa ngoài nhu cầu.
19. **Catalog cập nhật:** UID, folder path, owner, tags, lifecycle và source-of-truth.
20. **Bàn giao có bằng chứng:** có kết quả G01–G18, vấn đề còn tồn và người chịu trách nhiệm.

**Ghi nhớ:** Folder trả lời **ai quản lý và quyền áp dụng ở đâu**; dashboard tags trả lời **dashboard thuộc những nhóm nội dung nào**; title giúp **nhận ra đúng trang khi tìm kiếm**; UID giúp **giữ đúng định danh và links** khi nội dung được bảo trì. Đừng nhân bản dashboard chỉ vì khác service hoặc môi trường nếu variables có thể giải quyết và quyền cho phép. Tổ chức dashboard tốt là nền tảng để những dashboard Prometheus, Loki và Tempo được tìm thấy, dùng lại và tin cậy lâu dài.

### Tài liệu tham khảo chính thức

- [Grafana — Manage dashboards, folders and folder naming restrictions](https://grafana.com/docs/grafana/latest/visualizations/dashboards/manage-dashboards/).
- [Grafana — Folder access control and permission inheritance](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/).
- [Grafana — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/).
- [Grafana — Dashboard tags and general dashboard settings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/modify-dashboard-settings/).
- [Grafana — Search dashboards and filter by tags](https://grafana.com/docs/grafana/latest/visualizations/dashboards/search-dashboards/).
- [Grafana — Provision dashboards and folders from files](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana — Create dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/).
- [Grafana — Dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Library panels](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-library-panels/).
