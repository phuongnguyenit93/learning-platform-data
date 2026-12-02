# Liên kết dashboard giám sát, cảnh báo và hướng dẫn xử lý sự cố

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích cách Software Catalog trở thành điểm truy cập tới công cụ vận hành của từng service.
- Dùng metadata.links để liên kết dashboard, alert console, incident và runbook.
- Dùng metadata.annotations để gắn entity với Grafana, PagerDuty và các plugin DevOps.
- Phân biệt liên kết tĩnh tới công cụ với card hiển thị dữ liệu động trong trang entity.
- Cấu hình Grafana plugin để hiển thị dashboard và alert phù hợp với Component.
- Ánh xạ Component với PagerDuty service để xem on-call và incident.
- Kết nối TechDocs runbook với entity và thiết kế đường dẫn xử lý sự cố rõ ràng.
- Kiểm tra URL, quyền truy cập, credential và metadata trong portal DEVOPS_BACKSTAGE.

## 1. Từ Software Catalog đến trung tâm vận hành service

Khi một service gặp sự cố, lập trình viên thường phải mở nhiều hệ thống: dashboard để xem metric, alert console để xác định cảnh báo, PagerDuty để biết ai đang trực và runbook để thực hiện các bước xử lý. Nếu mỗi công cụ dùng một cách đặt tên hoặc tìm kiếm khác nhau, người xử lý mất thời gian xác định đúng tài nguyên.

Software Catalog có thể trở thành điểm bắt đầu chung. Mỗi Component trong Catalog lưu metadata nhận diện service và các liên kết tới công cụ vận hành. Các plugin có thể đọc annotation của entity để hiển thị dữ liệu động ngay trên trang chi tiết.

Ví dụ trong DEVOPS_BACKSTAGE, trang entity orders-service có thể cung cấp:

- Dashboard latency, throughput, error rate và saturation trong Grafana.
- Alert đang firing hoặc trạng thái rule liên quan tới service.
- PagerDuty service, người đang on-call và incident đang mở.
- Runbook xử lý lỗi 5xx, database connection pool và rollback deployment trong TechDocs.
- Liên kết tới deployment history, CI/CD pipeline hoặc log explorer.

Catalog lưu metadata tương đối ổn định như owner, tên service, liên kết và định danh tích hợp. Dashboard, alert state, incident và deployment là dữ liệu thay đổi liên tục; plugin hoặc API của hệ thống chuyên trách mới là nguồn cung cấp trạng thái hiện thời. Không dùng Catalog như nơi lưu telemetry hoặc bản sao trạng thái vận hành theo thời gian thực.

## 2. Hai cơ chế liên kết trong entity metadata

Backstage cung cấp hai trường metadata quan trọng để kết nối entity với công cụ bên ngoài: metadata.links và metadata.annotations.

### 2.1. metadata.links: đường dẫn để người dùng mở công cụ

metadata.links là danh sách hyperlink liên quan đến entity. Mỗi link cần có url; title, icon và type là tùy chọn.

Ví dụ:

```yaml
metadata:
  links:
    - url: https://grafana.acme.example.com/d/orders-overview/orders-service
      title: Dashboard giám sát
      icon: dashboard
      type: monitoring
    - url: https://alerts.acme.example.com/#/alerts?filter=service%3Dorders-service
      title: Alert của Orders Service
      icon: alert
      type: alerting
    - url: https://backstage.acme.example.com/docs/default/component/orders-service/
      title: Runbook vận hành
      icon: docs
      type: documentation
    - url: https://pagerduty.com/service-directory/P123456
      title: PagerDuty Service
      icon: alert
      type: incident-management
```

Các link này hiển thị trong khu vực Links của entity. Người dùng cần có quyền trên hệ thống đích để xem nội dung. Backstage chỉ điều hướng tới URL, không tự cấp quyền truy cập.

Trường type là nhãn phân loại do tổ chức quy ước; Backstage không áp đặt một danh sách type cố định. Có thể thống nhất các type như monitoring, alerting, incident-management, documentation và deployment.

Giá trị icon là khóa ngữ nghĩa. Ứng dụng có thể cần ánh xạ khóa như dashboard, alert, docs hoặc search sang icon component; nếu không có mapping, Backstage có thể dùng icon dự phòng. Nếu không chắc ứng dụng đã đăng ký icon nào, bỏ trường icon và để giao diện dùng biểu tượng mặc định.

### 2.2. metadata.annotations: định danh để plugin tích hợp

metadata.annotations là các cặp key/value dạng chuỗi, thường dùng để tham chiếu hệ thống ngoài hoặc cung cấp dữ liệu cho plugin.

Ví dụ:

```yaml
metadata:
  annotations:
    grafana/dashboard-selector: orders-service
    grafana/alert-label-selector: service=orders-service
    pagerduty.com/service-id: P123456
    backstage.io/techdocs-ref: dir:.
```

Annotation không tự tạo giao diện hoặc tự gọi API. Plugin phải được cài và cấu hình để đọc annotation tương ứng. Cùng một key có thể được một plugin cụ thể quy định ý nghĩa riêng; hãy theo đúng tài liệu của phiên bản plugin đang cài.

Không dùng prefix backstage.io/ cho annotation tự định nghĩa. Prefix này dành cho các annotation do Backstage core quy định. Với key nội bộ, dùng domain do tổ chức sở hữu hoặc namespace của plugin như acme.io/.

### 2.3. Khi nào dùng links, khi nào dùng annotations?

| Nhu cầu | Cơ chế nên dùng | Ví dụ |
| --- | --- | --- |
| Mở dashboard trong Grafana | metadata.links | URL dashboard đầy đủ. |
| Mở Alertmanager hoặc log explorer | metadata.links | URL có filter service đã chọn. |
| Mở runbook TechDocs | metadata.links và TechDocs annotation | Link trang tài liệu cùng backstage.io/techdocs-ref. |
| Plugin tự tìm dashboard theo service | metadata.annotations | grafana/dashboard-selector. |
| Plugin tìm alert theo label | metadata.annotations | grafana/alert-label-selector. |
| Ánh xạ Component với PagerDuty service | metadata.annotations | pagerduty.com/service-id. |

Backstage khuyến nghị dùng annotation đã biết khi một annotation đáp ứng đúng mục đích tích hợp; links phù hợp cho điều hướng bổ sung. Link không tự kích hoạt hành vi của plugin.

## 3. Liên kết dashboard giám sát và alert bằng Grafana

Grafana là ví dụ điển hình cho tích hợp quan sát service. Community plugin của Backstage có thể hiển thị danh sách dashboard, alert gần đây và dashboard tổng quan trên trang entity.

### 3.1. Các thành phần của Grafana plugin

Community plugin @backstage-community/plugin-grafana cung cấp các thành phần chính:

| Thành phần | Chức năng |
| --- | --- |
| EntityGrafanaDashboardsCard | Hiển thị các dashboard được chọn cho entity. |
| EntityGrafanaAlertsCard | Hiển thị alert liên quan tới entity. |
| EntityOverviewDashboardViewer | Nhúng dashboard tổng quan đã khai báo trên entity. |
| DashboardViewer | Nhúng một dashboard cụ thể. |

Card dashboard và alert giúp người dùng nhìn thấy thông tin liên quan tới Component ngay trên entity page. URL dashboard tĩnh trong metadata.links vẫn hữu ích khi cần mở thẳng Grafana hoặc khi portal chưa cài plugin.

### 3.2. Cài frontend plugin

Từ thư mục gốc Backstage:

```bash
yarn --cwd packages/app add @backstage-community/plugin-grafana
```

Với New Frontend System và feature discovery, plugin có thể được tự động phát hiện. Nếu cần bật thủ công, thêm feature theo hướng dẫn của phiên bản đang dùng:

```tsx
import grafanaPlugin from '@backstage-community/plugin-grafana/alpha';

export const app = createApp({
  features: [
    // Các feature khác
    grafanaPlugin,
  ],
});
```

Nếu ứng dụng dùng Legacy Frontend System, cách import và gắn card vào EntityPage.tsx khác với New Frontend System. Không trộn hai kiểu cấu hình trong cùng ứng dụng.

### 3.3. Cấu hình proxy và credential

Community plugin sử dụng Backstage proxy để gọi Grafana API. Ví dụ một Grafana instance:

```yaml
proxy:
  '/grafana/api':
    target: https://grafana.acme.example.com/
    headers:
      Authorization: Bearer ${GRAFANA_TOKEN}

grafana:
  domain: https://grafana.acme.example.com
  unifiedAlerting: true
```

Đặt token trong secret store hoặc environment variable của backend. Cấu hình proxy giữ API token ở phía server; không đặt token trong entity annotation, catalog-info.yaml hoặc mã frontend.

Tài khoản Grafana dùng cho plugin chỉ nên có quyền đọc cần thiết. Hướng dẫn community plugin nêu quyền Viewer là đủ cho các chức năng đọc dashboard và alert. Nếu cần nhiều Grafana instance, cấu hình từng host với proxy path và credential riêng, sau đó chọn instance cho entity.

### 3.4. Gắn Component với dashboard và alert

Ví dụ catalog-info.yaml của Orders Service:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-service
  description: Backend service xử lý đơn hàng.
  annotations:
    grafana/dashboard-selector: orders-service
    grafana/alert-label-selector: service=orders-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
```

Ý nghĩa:

- grafana/host-id chọn Grafana instance đã khai báo trong cấu hình plugin.
- grafana/dashboard-selector chọn dashboard phù hợp với service.
- grafana/alert-label-selector chọn alert theo label trong Grafana Unified Alerting.

Với Grafana Legacy Alerting, cách liên kết alert có thể dùng tag của dashboard thay vì label selector. Kiểm tra cấu hình unifiedAlerting và tài liệu đúng phiên bản plugin trước khi chọn annotation. Không dùng nhầm cú pháp selector giữa các thế hệ plugin.

Nếu plugin có nhiều host, giá trị annotation phải khớp ID instance đã cấu hình. Nếu không có annotation host, plugin có thể dùng default host theo cấu hình của nó.

### 3.5. Nhúng dashboard tổng quan

Nếu muốn dashboard xuất hiện trực tiếp trong trang entity, community plugin cung cấp EntityOverviewDashboardViewer. Dashboard URL được khai báo qua annotation:

```yaml
metadata:
  annotations:
    grafana/overview-dashboard: https://grafana.acme.example.com/d/abc123/orders-overview?orgId=1&kiosk
```

Thành phần này nhúng dashboard bằng iframe. Grafana phải cho phép embed và cấu hình cookie phù hợp; hướng dẫn plugin nêu allow_embedding=true và cookie_samesite=none trong grafana.ini. Đây là thay đổi liên quan đến bảo mật trình duyệt và cookie, chỉ bật khi đã đánh giá chính sách bảo mật của Grafana.

Nếu không cần nhúng dashboard, dùng card danh sách dashboard hoặc link mở Grafana sẽ đơn giản hơn và tránh phụ thuộc vào iframe.

## 4. Liên kết cảnh báo và incident bằng PagerDuty

Grafana giúp quan sát metric và alert rule. PagerDuty bổ sung góc nhìn điều phối sự cố: service nào bị ảnh hưởng, ai đang on-call, incident nào đang mở và thay đổi gần đây.

### 4.1. PagerDuty plugin hiển thị gì?

PagerDuty plugin cho Backstage có thể hiển thị dữ liệu PagerDuty liên quan đến entity:

- Người hoặc lịch trực hiện tại.
- Incident đang active.
- Thay đổi gần đây của service.
- Quan hệ phụ thuộc giữa các service.
- Khả năng tạo incident từ Backstage khi cấu hình tích hợp và quyền cho phép.

Plugin ánh xạ PagerDuty service với Backstage entity. Khi mapping đúng, người dùng không phải tự tìm service trong PagerDuty rồi đối chiếu với tên Component.

### 4.2. Cài frontend và backend

Theo hướng dẫn PagerDuty, cài các package:

```bash
yarn --cwd packages/app add @pagerduty/backstage-plugin
yarn --cwd packages/backend add @pagerduty/backstage-plugin-backend
```

Với New Backend System, thêm backend plugin vào entry point:

```ts
backend.add(import('@pagerduty/backstage-plugin-backend'));
```

Frontend cần gắn card PagerDuty vào trang entity hoặc bật extension tương ứng theo phiên bản plugin. Nếu dùng Legacy Frontend System, thực hiện theo hướng dẫn gắn EntityPagerDutyCard vào EntityPage.tsx.

### 4.3. Ánh xạ Component bằng service ID

Trong descriptor của Component, thêm annotation:

```yaml
metadata:
  annotations:
    pagerduty.com/service-id: P123456
```

P123456 chỉ là ID minh họa; cần thay bằng PagerDuty service ID thật của tổ chức. Có thể dùng pagerduty.com/account khi một Backstage instance kết nối nhiều PagerDuty account.

Khi chỉ khai báo pagerduty.com/service-id, PagerDuty card có thể hiển thị dữ liệu service nhưng nút Create Incident bị tắt. Khả năng tạo incident cần cấu hình integration phù hợp và annotation integration key theo hướng dẫn plugin. Không đặt integration key thật trực tiếp trong YAML catalog nếu nó là secret.

### 4.4. Entity Processor và đồng bộ mapping

PagerDuty cung cấp Entity Processor bổ sung. Processor này được khuyến nghị khi cần mapping service qua giao diện /pagerduty và đồng bộ service dependency giữa PagerDuty với Backstage. Các tính năng đồng bộ này không có đầy đủ nếu chỉ cài frontend/backend plugin.

Nếu tổ chức chỉ cần hiển thị dữ liệu theo annotation đã quản lý trong Git, có thể bắt đầu với mapping tĩnh. Nếu cần discovery và đồng bộ tự động, đánh giá Entity Processor cùng quyền API và luồng thay đổi metadata.

## 5. Liên kết Alertmanager, log explorer và các hệ thống khác

Không phải công cụ DevOps nào cũng có plugin Backstage phù hợp với phiên bản hoặc nhu cầu của tổ chức. Trong trường hợp đó, metadata.links là phương án tích hợp nhẹ và rõ ràng.

Ví dụ:

```yaml
metadata:
  links:
    - url: https://alertmanager.acme.example.com/#/alerts?filter=%7Bservice%3D%22orders-service%22%7D
      title: Alertmanager - Orders
      icon: alert
      type: alerting
    - url: https://logs.acme.example.com/explore?var-service=orders-service
      title: Log Explorer - Orders
      icon: search
      type: logging
    - url: https://traces.acme.example.com/services/orders-service
      title: Distributed Tracing
      icon: dashboard
      type: tracing
    - url: https://deploy.acme.example.com/apps/orders-service
      title: Deployment History
      icon: build
      type: deployment
```

Đường dẫn ví dụ cần được thay bằng URL và cú pháp filter thực tế của Alertmanager, log platform, tracing backend hoặc deployment tool mà tổ chức đang sử dụng.

Link tĩnh phù hợp khi người dùng chỉ cần mở giao diện ngoài. Nếu muốn hiển thị trạng thái alert, log hoặc deployment ngay trên trang entity, cần plugin tương ứng hoặc custom frontend/backend plugin. Annotation có thể cung cấp service ID, cluster, namespace hoặc selector cho plugin, nhưng phải có code tích hợp đọc các giá trị đó.

## 6. Kết nối runbook và hướng dẫn xử lý sự cố bằng TechDocs

Dashboard cho biết điều gì đang xảy ra; alert giúp nhận biết điều kiện bất thường; runbook hướng dẫn người xử lý nên làm gì tiếp theo. Vì vậy, mỗi service production cần có runbook gắn với owner và quy trình cập nhật rõ ràng.

### 6.1. Đưa runbook vào TechDocs

Lưu tài liệu trong repository của service, ví dụ:

```text
orders-service/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    └── runbooks/
        ├── high-error-rate.md
        ├── database-pool-exhausted.md
        └── rollback-deployment.md
```

Trong catalog-info.yaml, bật TechDocs source:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

Descriptor, mkdocs.yml và thư mục docs nằm cùng thư mục thì dir:. là đường dẫn nguồn phù hợp. Nếu docs nằm ở thư mục con hoặc repository riêng, chọn source reference theo cấu trúc repository thực tế.

### 6.2. Liên kết trực tiếp tới runbook

Thêm link tới trang hướng dẫn tổng hợp hoặc runbook thường dùng:

```yaml
metadata:
  links:
    - url: https://backstage.acme.example.com/docs/default/component/orders-service/
      title: TechDocs - Orders Service
      icon: docs
      type: documentation
    - url: https://backstage.acme.example.com/docs/default/component/orders-service/runbooks/high-error-rate
      title: Runbook - High Error Rate
      icon: docs
      type: runbook
    - url: https://backstage.acme.example.com/docs/default/component/orders-service/runbooks/rollback-deployment
      title: Runbook - Rollback Deployment
      icon: docs
      type: runbook
```

Đường dẫn trang TechDocs có thể khác theo namespace, entity name và cấu hình frontend. Sau khi publish TechDocs, mở trang thực tế trong portal và copy URL chuẩn vào metadata thay vì đoán slug.

Annotation backstage.io/techdocs-ref cho TechDocs biết nguồn tài liệu; nó không tự tạo link riêng cho từng runbook. metadata.links cung cấp đường dẫn điều hướng rõ ràng tới những runbook quan trọng.

### 6.3. Nội dung runbook nên có cấu trúc nhất quán

Một runbook hữu ích cần giúp người trực xử lý an toàn và nhanh chóng. Nên có:

1. **Triệu chứng:** alert, dashboard signal hoặc log pattern nào dẫn tới runbook.
2. **Phạm vi ảnh hưởng:** service, endpoint, dependency và nhóm người dùng bị tác động.
3. **Điều kiện trước khi thao tác:** quyền truy cập, công cụ, cửa sổ thay đổi và người cần thông báo.
4. **Chẩn đoán:** câu truy vấn metric/log/trace và cách xác định nguyên nhân.
5. **Khôi phục:** từng bước giảm tác động, rollback hoặc chuyển traffic.
6. **Xác minh:** metric và alert nào phải trở về trạng thái bình thường.
7. **Escalation:** owner, on-call và điều kiện chuyển cấp.
8. **Follow-up:** ghi nhận timeline, tạo post-incident review và cập nhật runbook.

Không viết runbook chỉ gồm các lệnh phá hủy hoặc thay đổi production mà thiếu điều kiện xác nhận, bước rollback và quyền cần thiết. Những thao tác có rủi ro cao cần quy trình phê duyệt riêng.

## 7. Ví dụ hoàn chỉnh catalog-info.yaml cho Orders Service

Ví dụ dưới đây kết hợp dashboard, alert, PagerDuty và TechDocs. Các URL và ID là dữ liệu minh họa; thay bằng endpoint, định danh và đường dẫn thực tế trước khi dùng.

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-service
  title: Orders Service
  description: Backend service quản lý vòng đời đơn hàng.
  tags:
    - java
    - spring-boot
    - production
  annotations:
    backstage.io/techdocs-ref: dir:.
    grafana/dashboard-selector: orders-service
    grafana/alert-label-selector: service=orders-service
    pagerduty.com/service-id: P123456
  links:
    - url: https://grafana.acme.example.com/d/abc123/orders-overview
      title: Dashboard giám sát
      icon: dashboard
      type: monitoring
    - url: https://alertmanager.acme.example.com/#/alerts?filter=%7Bservice%3D%22orders-service%22%7D
      title: Alertmanager
      icon: alert
      type: alerting
    - url: https://backstage.acme.example.com/docs/default/component/orders-service/
      title: TechDocs - Orders Service
      icon: docs
      type: documentation
    - url: https://backstage.acme.example.com/docs/default/component/orders-service/runbooks/high-error-rate
      title: Runbook - High Error Rate
      icon: docs
      type: runbook
    - url: https://pagerduty.com/service-directory/P123456
      title: PagerDuty Service
      icon: alert
      type: incident-management
    - url: https://logs.acme.example.com/explore?var-service=orders-service
      title: Log Explorer
      icon: search
      type: logging
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
  system: commerce-platform
```

Khi Catalog ingest descriptor, Backstage hiển thị metadata và links. Grafana/PagerDuty plugin cần được cài và cấu hình riêng để đọc các annotation. Nếu plugin không được cài, các link vẫn có thể hoạt động như hyperlink thông thường.

## 8. Quy trình xử lý sự cố từ trang entity

Một luồng xử lý có thể tổ chức như sau:

1. Mở Component bị ảnh hưởng trong Software Catalog.
2. Kiểm tra dashboard để xác định thời điểm bắt đầu, error rate, latency, saturation và dependency.
3. Mở alert card hoặc Alertmanager để xem rule, labels, severity và trạng thái.
4. Kiểm tra PagerDuty để xác định incident, người on-call và timeline.
5. Mở runbook tương ứng với alert hoặc triệu chứng.
6. Thực hiện bước chẩn đoán và khôi phục theo runbook.
7. Quay lại dashboard để xác minh metric đã hồi phục và alert đã resolve.
8. Cập nhật incident, ghi nhận nguyên nhân và bổ sung follow-up vào runbook.

```mermaid
flowchart TD
    A[Alert phát sinh] --> B[Mở Component trong Catalog]
    B --> C[Kiểm tra dashboard và logs]
    C --> D[Kiểm tra incident và on-call]
    D --> E[Mở runbook theo triệu chứng]
    E --> F[Chẩn đoán và khôi phục]
    F --> G{Metric ổn định?}
    G -->|Chưa| C
    G -->|Rồi| H[Resolve incident]
    H --> I[Post-incident review]
    I --> J[Cập nhật runbook và dashboard]
```

Catalog là điểm điều hướng và cung cấp ngữ cảnh ownership. Các thao tác thay đổi production vẫn được thực hiện trong công cụ vận hành theo quyền và quy trình của tổ chức.

## 9. Bảo mật và quyền truy cập

Các liên kết và plugin vận hành thường dẫn tới dữ liệu production. Cần thiết kế quyền ở cả Backstage và hệ thống đích.

- Không ghi API token, integration key, password hoặc private key trong entity YAML.
- Dùng secret store hoặc environment variable để cấu hình credential cho backend/proxy.
- Cấp quyền đọc tối thiểu cho Grafana service account nếu chỉ cần dashboard và alert.
- Giới hạn PagerDuty OAuth scopes theo chức năng thực tế; không cấp quyền tạo incident nếu portal chỉ cần xem on-call và incident.
- Không nhúng dashboard qua iframe nếu chưa đánh giá rủi ro cookie, CSP và khả năng truy cập từ trình duyệt.
- Không coi việc ẩn link trong Backstage là cơ chế authorization. Người dùng có thể biết URL nhưng vẫn phải được hệ thống đích xác thực.
- Với runbook nội bộ, bảo đảm quyền đọc TechDocs phù hợp với chính sách bảo mật tài liệu.
- Không đưa query string chứa thông tin nhạy cảm hoặc dữ liệu cá nhân vào link metadata.

Nếu dữ liệu dashboard, incident hoặc runbook có phân quyền theo người dùng, kiểm tra xem plugin có hỗ trợ chuyển tiếp identity hoặc chỉ dùng service account dùng chung. Service account dùng chung có thể làm dữ liệu xuất hiện trong Backstage rộng hơn quyền gốc nếu không có cơ chế authorization phù hợp.

## 10. Kiểm tra liên kết và tích hợp

Sau khi cập nhật descriptor và cấu hình plugin, thực hiện các bước kiểm tra:

### 10.1. Kiểm tra Catalog metadata

- Mở entity và xác nhận owner, System, tags và links.
- Kiểm tra từng URL có đúng host, path, query filter và môi trường.
- Kiểm tra annotation đúng tên key và giá trị.
- Xác nhận descriptor đã được Catalog ingest sau khi merge thay đổi.

### 10.2. Kiểm tra Grafana

- Backend proxy truy cập được Grafana API.
- Token được đọc từ secret/environment và không xuất hiện ở frontend.
- Entity được ánh xạ tới đúng Grafana host.
- Dashboard selector trả về dashboard mong muốn.
- Alert selector khớp label của rule hoặc tag theo chế độ alerting.
- Nếu nhúng dashboard, kiểm tra iframe, cookie và CSP.

### 10.3. Kiểm tra PagerDuty

- Service ID trong annotation khớp PagerDuty service.
- Card hiển thị on-call và incident đúng service.
- Nếu dùng nhiều account, account mapping chính xác.
- Nếu bật Create Incident, xác minh integration key và quyền API.
- Nếu dùng Entity Processor, kiểm tra module đã được đăng ký và đồng bộ mapping thành công.

### 10.4. Kiểm tra TechDocs

- Entity có TechDocs source annotation.
- Tài liệu đã được build và publish.
- Trang runbook mở đúng nội dung và không trả 404.
- Hướng dẫn có owner, bước khôi phục, bước xác minh và escalation.

## 11. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy khu vực Links | Entity thiếu metadata.links hoặc Catalog chưa refresh. | Kiểm tra descriptor, YAML syntax và trạng thái ingest. |
| Link dashboard mở sai service | URL hoặc dashboard UID/selector không đúng. | Xác nhận dashboard trên Grafana và sửa metadata. |
| Grafana card không xuất hiện | Plugin chưa cài, extension chưa bật hoặc entity thiếu annotation. | Kiểm tra frontend plugin và annotation theo version. |
| Grafana API trả 401/403 | Token sai, hết hạn hoặc service account thiếu quyền. | Kiểm tra secret và cấp quyền Viewer tối thiểu. |
| Không có dashboard trong card | Selector không khớp tên/tag dashboard hoặc sai Grafana host. | Kiểm tra selector, host ID và dashboard metadata. |
| Alert card không có dữ liệu | Unified Alerting/Legacy Alerting không khớp annotation. | Dùng alert label selector cho Unified Alerting hoặc tag selector theo tài liệu legacy. |
| Dashboard embed bị từ chối | Grafana không cho iframe hoặc cookie/CSP chặn. | Kiểm tra allow_embedding, cookie_samesite và chính sách CSP trước khi bật embed. |
| PagerDuty card không xuất hiện | Thiếu service-id hoặc frontend/backend plugin chưa được cấu hình. | Kiểm tra annotation và backend plugin. |
| PagerDuty không hiển thị đúng service | Service ID hoặc account mapping sai. | Đối chiếu ID với PagerDuty service directory. |
| Nút Create Incident bị tắt | Chỉ có service-id nhưng chưa cấu hình integration key/quyền ghi. | Cấu hình integration theo tài liệu và chỉ bật khi được phép. |
| Không thấy runbook | TechDocs source chưa được cấu hình hoặc site chưa publish. | Kiểm tra techdocs-ref, build/publish và URL. |
| Runbook link trả 404 | Đường dẫn TechDocs sai namespace/entity/slug. | Mở trang từ portal và copy URL chính xác. |
| Alert link mở quá nhiều alert | Filter không giới hạn service hoặc label không duy nhất. | Dùng label selector cụ thể và kiểm tra quy ước labels. |
| Link chỉ hoạt động với một số người | Người dùng không có quyền ở hệ thống đích. | Kiểm tra SSO, role và quyền của repository/tool. |
| Metadata đã merge nhưng portal chưa đổi | Catalog chưa ingest phiên bản mới hoặc processor lỗi. | Refresh entity và xem processing errors. |

## 12. Bài thực hành: hoàn thiện trang vận hành Orders Service

### Đề bài

DEVOPS_BACKSTAGE cần giúp nhóm Team Orders xử lý alert production từ một trang entity duy nhất. Component orders-service cần có dashboard, alert, PagerDuty service và TechDocs runbook.

### Bước 1. Chuẩn bị nguồn dữ liệu

- Chọn một Grafana dashboard dành riêng cho Orders Service.
- Xác định label của alert rule, ví dụ service=orders-service.
- Xác định PagerDuty service ID.
- Tạo ít nhất hai runbook: High Error Rate và Rollback Deployment.

### Bước 2. Cấu hình Grafana

- Cài community Grafana plugin.
- Cấu hình proxy và token trong secret/environment.
- Khai báo Grafana host và Unified Alerting.
- Thêm dashboard selector và alert label selector vào Component.

### Bước 3. Cấu hình PagerDuty

- Cài frontend và backend plugin.
- Ánh xạ Component bằng pagerduty.com/service-id.
- Kiểm tra on-call và active incident.
- Chỉ cấu hình Create Incident nếu tổ chức cho phép thao tác từ portal.

### Bước 4. Cấu hình TechDocs

- Viết runbook trong thư mục docs.
- Cấu hình backstage.io/techdocs-ref.
- Build và publish TechDocs.
- Thêm link trực tiếp tới trang tổng hợp và hai runbook.

### Bước 5. Kiểm tra luồng sự cố

- Mở entity orders-service.
- Kiểm tra dashboard và alert card.
- Kiểm tra PagerDuty on-call và incident.
- Mở runbook từ Links.
- Xác minh các URL hoạt động với tài khoản có quyền.

### Tiêu chí hoàn thành

- [ ] Entity có links cho dashboard, alert console, PagerDuty và TechDocs.
- [ ] Annotation Grafana khớp instance và selector.
- [ ] Grafana card hiển thị dashboard/alert đúng service.
- [ ] PagerDuty card ánh xạ đúng service và on-call.
- [ ] Runbook được publish trong TechDocs và mở đúng URL.
- [ ] Credential không xuất hiện trong entity metadata hoặc frontend bundle.
- [ ] Quyền truy cập ở công cụ đích được kiểm tra.
- [ ] Có thể đi từ alert đến dashboard, incident và runbook theo một luồng rõ ràng.

### Câu hỏi tự kiểm tra

**1. metadata.links khác metadata.annotations như thế nào?**

Links cung cấp URL để người dùng điều hướng. Annotations cung cấp định danh hoặc metadata để plugin và hệ thống tích hợp đọc, từ đó quyết định cách hiển thị hoặc truy vấn dữ liệu.

**2. Vì sao Catalog không nên lưu trạng thái alert trực tiếp?**

Alert state thay đổi liên tục. Catalog phù hợp với metadata và quan hệ tương đối ổn định; plugin nên lấy trạng thái hiện thời từ hệ thống monitoring/incident.

**3. Grafana plugin cần annotation nào để lọc dashboard và alert?**

Theo community plugin, có thể dùng grafana/host-id để chọn instance, grafana/dashboard-selector để chọn dashboard và grafana/alert-label-selector cho Unified Alerting. Kiểm tra tài liệu của phiên bản plugin cụ thể.

**4. Vì sao Grafana token phải nằm ở backend/proxy?**

Để không công khai credential cho trình duyệt và người dùng portal. Service account chỉ nên có quyền đọc cần thiết.

**5. pagerduty.com/service-id có tự bật Create Incident không?**

Không. Service ID ánh xạ entity với PagerDuty service; khả năng tạo incident còn cần integration và quyền ghi phù hợp.

**6. backstage.io/techdocs-ref có tự tạo link cho từng runbook không?**

Không. Annotation xác định nguồn tài liệu TechDocs. Dùng metadata.links để cung cấp đường dẫn trực tiếp tới các runbook quan trọng.

**7. Nếu một công cụ chưa có plugin Backstage thì tích hợp thế nào?**

Có thể thêm metadata.links trỏ tới URL có filter theo service. Muốn hiển thị dữ liệu động trong entity page, cần cài plugin phù hợp hoặc phát triển plugin riêng.

## Tài liệu tham khảo

- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): ý nghĩa metadata.links và metadata.annotations.
- [Backstage — Creating the Catalog Graph](https://backstage.io/docs/features/software-catalog/creating-the-catalog-graph/): Catalog làm trung tâm liên kết các entity với công cụ ngoài và plugin.
- [Backstage Community Plugins — Grafana](https://github.com/backstage/community-plugins/tree/main/workspaces/grafana/plugins/grafana): Grafana cards, dashboard viewer và cấu hình plugin.
- [Backstage Community Plugins — Embed dashboards](https://github.com/backstage/community-plugins/blob/main/workspaces/grafana/plugins/grafana/docs/embed-dashboards-on-page.md): annotation grafana/overview-dashboard và yêu cầu iframe.
- [PagerDuty — Backstage Plugin Guide](https://docs.pagerduty.com/integrations/backstage-integration-guide): cài plugin, service mapping, Entity Processor và annotation.
- [Backstage — TechDocs](https://backstage.io/docs/features/techdocs/): quản lý tài liệu docs-like-code và hiển thị runbook trong portal.

## Kết luận

Để liên kết dashboard giám sát, cảnh báo và hướng dẫn xử lý sự cố, DEVOPS_BACKSTAGE dùng Software Catalog làm điểm truy cập chung cho từng service. metadata.links cung cấp đường dẫn trực tiếp tới Grafana, Alertmanager, PagerDuty và TechDocs; metadata.annotations giúp plugin ánh xạ entity với dashboard, alert và incident tương ứng. Khi kết hợp Grafana/PagerDuty cards với runbook TechDocs có cấu trúc, lập trình viên có thể đi từ triệu chứng đến người trực, thực hiện khôi phục và xác minh kết quả ngay từ trang service. Credential vẫn phải được quản lý ở backend và quyền truy cập phải được kiểm tra tại từng hệ thống đích.
