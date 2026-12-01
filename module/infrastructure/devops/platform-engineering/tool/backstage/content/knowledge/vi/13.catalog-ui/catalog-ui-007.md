# Thiết kế đường dẫn từ catalog tới tài liệu, API và công cụ vận hành

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage được dùng để xây dựng cổng thông tin lập trình viên, kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ. Software Catalog giúp người dùng tìm thấy Component, API, Resource, System và Domain. Tuy nhiên, một trang Component chỉ thực sự hữu ích khi developer có thể đi tiếp tới tài liệu, hợp đồng API, mã nguồn, pipeline, dashboard và runbook liên quan.

Bài học thuộc chương **Giao diện catalog**, tập trung thiết kế hành trình từ một entity trong Catalog tới các tài nguyên mà developer cần trong công việc hằng ngày. Mục tiêu là tạo đường dẫn rõ ràng, nhất quán, có ngữ cảnh và an toàn.

Sau bài này, người học có thể:

- Phân biệt liên kết nội bộ giữa entity với liên kết tới hệ thống bên ngoài.
- Khai báo liên kết trong `metadata.links` và sử dụng annotation cho plugin tích hợp.
- Kết nối Component tới TechDocs và API documentation.
- Thiết kế các khu vực Overview, Docs, APIs, CI/CD và Operations trên entity page.
- Tổ chức link tới repository, dashboard, log, alert và runbook.
- Kiểm tra quyền truy cập, độ tin cậy và chất lượng đường dẫn.

## 2. Bắt đầu từ hành trình của developer

Một developer thường mở Catalog để trả lời một câu hỏi, rồi cần đi tới một hành động tiếp theo:

| Câu hỏi | Đường dẫn cần có |
| --- | --- |
| Dịch vụ này làm gì và ai sở hữu? | Overview, owner, System và Domain |
| Làm sao chạy hoặc phát triển dịch vụ? | TechDocs, README và source repository |
| Dịch vụ cung cấp API nào? | API entity, OpenAPI/AsyncAPI definition và API Docs |
| Build và deploy ở đâu? | CI/CD pipeline, deployment dashboard |
| Dịch vụ đang hoạt động thế nào? | Monitoring dashboard, logs, alerts |
| Khi có sự cố phải làm gì? | Runbook, incident tool và on-call page |

Một đường dẫn tốt cần giúp người dùng biết **đang đi tới đâu, vì sao tài nguyên đó liên quan tới entity và ai chịu trách nhiệm**. Nếu trang Catalog chỉ có một danh sách URL dài, người dùng phải tự đoán link nào là tài liệu chính, link nào là môi trường production và link nào là dashboard cũ.

### Mô hình điều hướng tổng quát

~~~mermaid
flowchart TD
  Catalog["Software Catalog"]
  Entity["Component / API / Resource"]
  Overview["Overview<br/>owner, description, relations"]
  Docs["Documentation<br/>TechDocs, runbook"]
  Api["API<br/>contract, API Docs"]
  Delivery["CI/CD<br/>build, deploy"]
  Ops["Operations<br/>dashboard, logs, alerts"]
  Catalog --> Entity
  Entity --> Overview
  Entity --> Docs
  Entity --> Api
  Entity --> Delivery
  Entity --> Ops
~~~

Không phải mọi loại entity đều cần mọi tab. Một thư viện dùng chung có thể cần Source, Docs và APIs; một database Resource có thể cần dashboard, ownership và runbook; một API entity tập trung vào definition và consumer.

## 3. Ba cách điều hướng từ Catalog

### 3.1. Entity links: liên kết do owner khai báo

`metadata.links` là danh sách link gắn trực tiếp với entity. Đây là cách phù hợp để cung cấp các URL mà người dùng có thể mở, ví dụ source repository, runbook, dashboard, CI pipeline hoặc trang vận hành.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: API xử lý giao dịch thanh toán cho nền tảng thương mại
  links:
    - url: https://github.com/acme/payments-api
      title: Source repository
    - url: https://grafana.example.com/d/payments/overview
      title: Payments dashboard
    - url: https://runbooks.example.com/commerce/payments
      title: Operations runbook
    - url: https://ci.example.com/projects/payments-api
      title: CI pipeline
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
~~~

Các trường cơ bản của một link:

- `url`: địa chỉ đích.
- `title`: tên dễ hiểu hiển thị cho người dùng.
- `icon`: định danh icon nếu frontend hỗ trợ icon tương ứng.
- `type`: phân loại link theo quy ước/plugin của ứng dụng.

`title` nên mô tả hành động hoặc tài nguyên cụ thể như “Production dashboard”, “Deployment pipeline”, “On-call runbook”. Tránh tên chung chung như “Link 1”, “More info” hoặc “Other”.

Entity links là metadata hiển thị. Chúng không tự tạo quyền truy cập vào hệ thống đích và không bảo đảm người dùng có quyền mở URL.

### 3.2. Entity relations: điều hướng giữa các entity Catalog

Khi muốn đi từ Component tới System, Domain, API, Resource hoặc Group, ưu tiên dùng quan hệ chuẩn của Catalog:

- `spec.system` liên kết Component tới System.
- `spec.owner` liên kết Component tới Group hoặc User.
- `spec.providesApis` và `spec.consumesApis` mô tả API được cung cấp/tiêu thụ.
- `spec.dependsOn` mô tả dependency tới Component hoặc Resource.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
  system: system:commerce/commerce-platform
  providesApis:
    - api:commerce/payments-http
  dependsOn:
    - resource:commerce/payments-db
~~~

Các quan hệ giúp Catalog tạo điều hướng hai chiều và thể hiện ngữ nghĩa. Người dùng có thể mở System để khám phá các Component, hoặc từ API tìm thành phần cung cấp nó. Không nên sao chép quan hệ bằng một URL hard-code nếu Catalog đã có entity reference tương ứng.

### 3.3. Plugin integrations: dữ liệu động từ công cụ

Một số plugin có thể đọc annotation để biết entity liên quan tới hệ thống bên ngoài nào, sau đó hiển thị dữ liệu động như workflow, deployment, Kubernetes workload hoặc incident. Ví dụ:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
~~~

Annotation cung cấp khóa để plugin nhận diện nguồn. Plugin vẫn cần được cài, cấu hình backend, cấp credential và có quyền truy cập dịch vụ tương ứng. Thêm annotation tùy ý không tự động tạo dashboard hoặc tích hợp.

| Cách điều hướng | Dữ liệu chính | Khi nên dùng |
| --- | --- | --- |
| `metadata.links` | URL do owner khai báo | Runbook, dashboard, source, CI và công cụ bên ngoài |
| Entity relations | Entity reference và relation Catalog | Owner, System, Domain, API, Resource, dependency |
| Plugin integration | Annotation/config và dữ liệu API động | Build status, deployment, Kubernetes, incident, SCM metadata |

## 4. Thiết kế liên kết tới TechDocs

TechDocs đưa tài liệu kỹ thuật vào developer portal. Tài liệu thường được viết bằng Markdown và MkDocs, đặt cùng repository của Component hoặc trong một nguồn tài liệu được cấu hình.

### 4.1. Khai báo TechDocs reference

Ví dụ cấu trúc repository:

~~~text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   ├── development.md
│   └── operations/
│       └── runbook.md
└── src/
~~~

Trong entity descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
~~~

`backstage.io/techdocs-ref` chỉ định nguồn tài liệu theo convention TechDocs. Với `dir:.`, TechDocs tìm cấu hình/tài liệu trong thư mục repository được xử lý theo cấu hình builder. Nếu tài liệu ở vị trí khác hoặc được quản lý tập trung, dùng reference phù hợp với cấu trúc và cách publish của tổ chức.

### 4.2. Tạo cấu trúc MkDocs

Ví dụ `mkdocs.yml`:

~~~yaml
site_name: Payments API
nav:
  - Overview: index.md
  - Architecture: architecture.md
  - Development: development.md
  - Operations:
      - Runbook: operations/runbook.md
plugins:
  - techdocs-core
~~~

Tài liệu nên có cấu trúc theo nhiệm vụ:

- **Overview:** mục đích, phạm vi, owner, dependency.
- **Architecture:** sơ đồ, luồng dữ liệu và quyết định thiết kế.
- **Development:** setup local, test và debug.
- **API:** contract, authentication và ví dụ sử dụng.
- **Operations:** deploy, rollback, monitoring, alert và incident response.

### 4.3. Đường dẫn từ entity page tới TechDocs

Khi TechDocs plugin được cài và cấu hình, entity page có thể hiển thị tab Docs hoặc khu vực TechDocs. Người dùng mở tài liệu trong portal, không phải tự tìm đường dẫn Markdown trong Git.

Có thể đồng thời khai báo link runbook riêng trong `metadata.links` nếu runbook được quản lý ở hệ thống khác. Tránh tạo hai nguồn tài liệu chính thức có nội dung khác nhau; xác định TechDocs hay hệ thống runbook là nguồn sự thật cho từng loại tài liệu.

### 4.4. Phân biệt TechDocs và link tài liệu ngoài

| TechDocs | External documentation link |
| --- | --- |
| Nội dung được publish và hiển thị trong Backstage | Mở website/tài liệu ở hệ thống khác |
| Gắn với entity qua TechDocs reference | Gắn qua `metadata.links` hoặc plugin |
| Phù hợp hướng dẫn phát triển, kiến trúc và vận hành có version | Phù hợp runbook, policy hoặc tài liệu do nền tảng khác quản lý |
| Cần TechDocs builder/publisher và storage phù hợp | Cần URL ổn định và quyền truy cập ở hệ thống đích |

## 5. Thiết kế đường dẫn tới API và API Docs

API nên được mô hình hóa thành entity riêng khi hợp đồng có giá trị tái sử dụng, cần ownership, versioning hoặc khám phá độc lập.

### 5.1. Component cung cấp API

Trong Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
  providesApis:
    - api:commerce/payments-http
~~~

### 5.2. API entity chứa definition

Ví dụ API entity với OpenAPI definition:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-http
  namespace: commerce
  title: Payments HTTP API
  description: API tạo và tra cứu giao dịch thanh toán
spec:
  type: openapi
  lifecycle: production
  owner: group:commerce/payments-team
  definition: |
    openapi: 3.0.3
    info:
      title: Payments API
      version: 1.0.0
    paths:
      /payments:
        get:
          summary: List payments
          responses:
            '200':
              description: Successful response
~~~

Trong ví dụ, definition được nhúng trực tiếp để minh họa. Với API lớn, có thể quản lý OpenAPI file riêng trong repository và tham chiếu theo cách Catalog descriptor hỗ trợ. Đảm bảo definition đầy đủ và được kiểm tra trong CI.

### 5.3. Điều hướng từ Component tới API

Khi Catalog ingest Component và API, relation `providesApi`/`apiProvidedBy` giúp người dùng mở API entity từ Component và tìm ngược Component cung cấp API. API Docs plugin có thể render definition theo định dạng được hỗ trợ.

Nếu API là OpenAPI, AsyncAPI hoặc GraphQL, hãy xác định plugin/API definition renderer hỗ trợ loại đó. Không phải mọi chuỗi trong `spec.definition` đều tự động được hiển thị như tài liệu tương tác.

### 5.4. Khi nào dùng link thay vì API entity?

- Dùng **API entity** khi cần ownership, lifecycle, relation, discovery và definition có cấu trúc.
- Dùng **metadata.links** khi chỉ cần dẫn tới trang API docs đã tồn tại bên ngoài.
- Có thể dùng cả hai: API entity là nguồn Catalog, link ngoài dẫn tới portal/API gateway hoặc sandbox dành cho consumer.

## 6. Đường dẫn tới công cụ CI/CD và vận hành

Các công cụ vận hành thường nằm ngoài Backstage. Entity page đóng vai trò điểm vào có ngữ cảnh:

| Khu vực | Tài nguyên | Link gợi ý |
| --- | --- | --- |
| Source | GitHub/GitLab repository, pull requests | Source repository |
| CI | Build history, pipeline | CI pipeline |
| CD | Deployment history, release | Deployment dashboard |
| Monitoring | Service metrics, SLO, latency, error rate | Production dashboard |
| Logging | Log explorer đã lọc theo service | Service logs |
| Alerting | Alert group, on-call schedule | Alerts and on-call |
| Incident | Incident history, incident channel | Incident management |
| Operations | Runbook, rollback, troubleshooting | Operations runbook |

Ví dụ metadata links:

~~~yaml
metadata:
  links:
    - url: https://github.com/acme/payments-api
      title: Source repository
    - url: https://ci.example.com/projects/payments-api
      title: CI pipeline
    - url: https://deploy.example.com/apps/payments-api
      title: Deployment history
    - url: https://grafana.example.com/d/payments/production
      title: Production dashboard
    - url: https://logs.example.com/explore?service=payments-api
      title: Service logs
    - url: https://runbooks.example.com/payments/overview
      title: Operations runbook
    - url: https://oncall.example.com/services/payments-api
      title: On-call schedule
~~~

Các URL trên là ví dụ. Trong hệ thống thật, nên dùng URL canonical do nền tảng tương ứng cung cấp và kiểm tra các query parameter có thể được tạo an toàn. Không nhúng access token, API key hoặc session credential vào URL.

### Link tĩnh và integration động

**Link tĩnh** chỉ mở trang ngoài. Nó phù hợp khi không cần hiển thị dữ liệu trực tiếp trong Catalog.

**Integration động** dùng plugin để hiển thị dữ liệu như build status, deployment, Kubernetes resources hoặc incidents ngay trên entity page. Cách này cần:

- Plugin frontend/backend tương ứng.
- Annotation hoặc entity metadata để xác định project/service.
- Backend credential và quyền truy cập tới công cụ.
- Cấu hình host, API endpoint và mapping entity.
- Permission phù hợp cho người dùng xem dữ liệu.

Nếu chỉ cần mở dashboard, dùng link đơn giản. Nếu cần tổng hợp trạng thái, lọc theo entity và hiển thị trực tiếp, cân nhắc plugin integration.

## 7. Tổ chức Entity Page: Overview, Docs, APIs, CI/CD và Operations

Entity page nên được thiết kế theo câu hỏi mà developer muốn trả lời, không theo danh sách plugin đã cài.

Một cấu trúc tham khảo cho Component:

| Tab/khu vực | Nội dung | Thành phần hiển thị |
| --- | --- | --- |
| Overview | Mô tả, owner, lifecycle, System, links quan trọng | About card, links card, relations |
| Docs | Hướng dẫn phát triển, kiến trúc, vận hành | TechDocs content |
| APIs | API được cung cấp/tiêu thụ, definition | API relations, API Docs |
| CI/CD | Build, test, deploy, release | SCM/CI/CD plugin hoặc links |
| Operations | Dashboard, logs, alerts, runbook, incidents | Monitoring/operations plugin hoặc links |

Không tạo tab rỗng khi plugin chưa cấu hình hoặc entity không có dữ liệu. Có thể ẩn tab theo kind, annotation hoặc khả năng tích hợp của entity.

### Ví dụ bố cục bằng pseudo-configuration

~~~text
EntityPage(Component)
  Overview
    About
    OwnerAndRelations
    EntityLinks
  Docs
    TechDocsContent
  APIs
    ProvidedApis
    ConsumedApis
    ApiDefinitions
  CI/CD
    BuildStatus
    DeploymentHistory
  Operations
    ProductionDashboard
    ServiceLogs
    AlertsAndOnCall
    RunbookLinks
~~~

Đây là mô tả bố cục, không phải file cấu hình có thể copy chạy. Backstage frontend có thể dùng Entity Page layout và các plugin extension/component tương ứng; API import và cách đăng ký route phụ thuộc phiên bản frontend system và plugin đã cài.

### Tùy biến theo kind

- **Component:** Overview, Docs, APIs, CI/CD, Operations.
- **API:** Definition, API owner, provider/consumer Components, external API portal.
- **Resource:** Overview, owner, dependent Components, database/queue dashboard và runbook.
- **System:** danh sách Component/API/Resource, Domain, owner và health ở cấp hệ thống.
- **Domain:** các System, owner và tài liệu phạm vi nghiệp vụ.

Việc tùy biến theo kind giúp người dùng chỉ thấy thông tin có ý nghĩa với entity đang mở.

## 8. Ví dụ hoàn chỉnh cho Payments API

Descriptor sau kết hợp liên kết tới source, TechDocs, dashboard, pipeline và các entity quan hệ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: API xử lý giao dịch thanh toán cho nền tảng thương mại
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
  links:
    - url: https://github.com/acme/payments-api
      title: Source repository
    - url: https://ci.example.com/projects/payments-api
      title: CI pipeline
    - url: https://grafana.example.com/d/payments/production
      title: Production dashboard
    - url: https://runbooks.example.com/payments
      title: Operations runbook
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
  system: system:commerce/commerce-platform
  providesApis:
    - api:commerce/payments-http
  dependsOn:
    - resource:commerce/payments-db
~~~

Khi các entity được đăng ký và relation resolve thành công, người dùng có thể:

1. Mở Payments API từ Catalog.
2. Xem owner, mô tả và Commerce Platform ở Overview.
3. Mở Docs để đọc hướng dẫn TechDocs.
4. Mở API relation để xem OpenAPI definition.
5. Mở CI pipeline và Production dashboard.
6. Mở Operations runbook khi cần điều tra sự cố.
7. Đi tới Payments Database qua dependency relation nếu có quyền xem entity đó.

## 9. Thiết kế URL bền vững và an toàn

Một link có thể hoạt động hôm nay nhưng hỏng sau khi đổi project, dashboard hoặc hệ thống xác thực. Hãy áp dụng quy ước:

- Dùng URL canonical và HTTPS.
- Ưu tiên permalink ổn định thay vì URL chứa filter/session tạm thời.
- Dùng service identifier hoặc slug ổn định trong URL.
- Không hard-code môi trường cá nhân hoặc localhost.
- Không nhúng token, password, API key hoặc thông tin đăng nhập vào query string.
- Kiểm tra link khi project đổi tên, repository chuyển tổ chức hoặc dashboard được migrate.
- Định nghĩa owner cho từng loại link để biết ai chịu trách nhiệm cập nhật.

### Môi trường development, staging và production

Nếu cần liên kết nhiều môi trường, đặt tên rõ:

~~~yaml
metadata:
  links:
    - url: https://grafana.example.com/d/payments/dev
      title: Development dashboard
    - url: https://grafana.example.com/d/payments/staging
      title: Staging dashboard
    - url: https://grafana.example.com/d/payments/production
      title: Production dashboard
~~~

Không đặt một link có tên chung “Dashboard” nếu người dùng không biết nó mở môi trường nào. Với dữ liệu production, cân nhắc quyền truy cập và cảnh báo khi liên kết dẫn tới công cụ có khả năng thay đổi hệ thống.

### Link không phải cơ chế cấp quyền

Backstage hiển thị URL không có nghĩa người dùng được cấp quyền ở hệ thống đích. Grafana, CI/CD, log platform, incident manager và SCM vẫn phải xác thực/ủy quyền độc lập. Nếu plugin proxy dữ liệu qua Backstage backend, plugin cần kiểm tra permission trước khi trả dữ liệu.

Không dựa vào việc ẩn link ở frontend để bảo vệ API hoặc dashboard. Quyền phải được enforce ở hệ thống sở hữu tài nguyên.

## 10. Quy tắc quản trị metadata.links và annotations

Để Catalog không trở thành nơi chứa các URL lỗi thời, tổ chức nên định nghĩa:

| Quy tắc | Hướng dẫn |
| --- | --- |
| Tên link | Ngắn gọn, mô tả đích đến và môi trường |
| URL | HTTPS, canonical, không chứa credential |
| Số lượng | Chỉ giữ link thường dùng; nhóm link hiếm dùng vào tài liệu |
| Owner | Service owner chịu trách nhiệm cập nhật link của entity |
| Phân loại | Dùng title/type/icon theo quy ước nếu frontend hỗ trợ |
| Annotation | Chỉ dùng key mà plugin/integration thực sự hiểu |
| Kiểm tra | CI hoặc công cụ định kỳ kiểm tra URL và trạng thái link |
| Thay đổi | Cập nhật trong cùng pull request khi đổi hệ thống/tool |

Không nên đưa mọi endpoint, từng môi trường và từng công cụ vào một danh sách dài. Chọn các đường dẫn giúp developer hoàn thành tác vụ phổ biến; các tài nguyên chuyên sâu có thể nằm trong TechDocs.

### Metadata links và annotations khác nhau

- **Links** hướng người dùng tới một trang hoặc tài nguyên.
- **Annotations** cung cấp metadata máy đọc được cho plugin/integration.
- **Relations** thể hiện quan hệ ngữ nghĩa giữa các entity trong Catalog.

Ví dụ:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
  links:
    - url: https://github.com/acme/payments-api
      title: Source repository
~~~

Annotation GitHub có thể được plugin GitHub sử dụng để xác định project; link Source repository phục vụ người dùng mở URL. Hai trường có thể cùng trỏ tới một repository nhưng phục vụ consumer khác nhau.

## 11. Kiểm tra chất lượng đường dẫn

Trước khi merge descriptor hoặc thay đổi Entity Page, kiểm tra theo các lớp:

| Lớp | Câu hỏi |
| --- | --- |
| Metadata | Title có rõ? URL có canonical? Có secret trong link không? |
| TechDocs | Annotation có đúng? Tài liệu build/publish được? Link nội bộ trong docs hoạt động? |
| API | API entity có definition hợp lệ? Component relation có resolve? Renderer hỗ trợ format? |
| SCM/CI | Repository/pipeline đúng project và branch? |
| Operations | Dashboard/log/alert đúng service và môi trường? |
| Permission | User có quyền mở hệ thống đích? Plugin backend có enforce permission? |
| Freshness | Link có còn tồn tại sau khi project/tool thay đổi? |
| UX | Tên link dễ hiểu? Có tab rỗng hoặc link trùng lặp? |

Có thể bổ sung kiểm tra tự động trong CI:

- Parse YAML và validate Catalog descriptor.
- Kiểm tra URL dùng HTTPS và domain thuộc allowlist của tổ chức.
- Kiểm tra không có credential trong URL.
- Kiểm tra các trường link bắt buộc theo loại Component.
- Kiểm tra API definition và TechDocs build.
- Báo cáo URL không truy cập được (với kiểm tra có kiểm soát, tránh gọi endpoint nội bộ không an toàn).

Một HTTP 200 chưa chắc chứng minh link đúng tài nguyên; một endpoint có thể yêu cầu đăng nhập hoặc trả trang chuyển hướng. Kết hợp kiểm tra tự động với review của service owner.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Entity không hiển thị link | Descriptor chưa refresh, links sai cấu trúc hoặc entity page không render link card | Kiểm tra metadata và layout |
| TechDocs tab không xuất hiện | Plugin chưa cài/cấu hình hoặc annotation sai | Kiểm tra TechDocs plugin, builder/publisher và reference |
| TechDocs mở nhưng không có nội dung | Build/publish lỗi hoặc docs path sai | Kiểm tra mkdocs.yml, docs directory và log publisher |
| API entity không xuất hiện | API descriptor chưa đăng ký hoặc reference sai | Kiểm tra location, kind, namespace, name |
| API Docs không render | Definition không hợp lệ hoặc format không được hỗ trợ | Validate OpenAPI/AsyncAPI và renderer |
| Dashboard mở sai service | URL hard-code sai slug hoặc mapping entity sai | Cập nhật metadata và plugin mapping |
| Link trả 401/403 | Người dùng thiếu quyền ở hệ thống đích | Cấp quyền theo hệ thống sở hữu, không nhúng credential vào URL |
| Link trả 404 | Project/dashboard đã di chuyển hoặc bị xóa | Cập nhật URL canonical và owner |
| Plugin không hiển thị dữ liệu | Thiếu annotation, backend config hoặc credential | Kiểm tra integration, permission và log |
| Tab hiển thị trống | Entity không có capability hoặc integration không sẵn sàng | Ẩn tab theo điều kiện hoặc cung cấp trạng thái giải thích |

## 13. Bài tập thực hành

**Tình huống:** Nhóm Commerce muốn trang Catalog của Payments API trở thành điểm vào cho developer và on-call engineer. Trang cần liên kết tới:

- Repository GitHub.
- TechDocs gồm hướng dẫn phát triển và runbook.
- API contract OpenAPI.
- CI pipeline và deployment history.
- Production dashboard, logs và on-call schedule.
- Commerce Platform System và Payments Team owner.

**Yêu cầu:**

1. Viết Component descriptor có links, annotations, owner, System và dependency.
2. Tạo API entity với OpenAPI definition và liên kết bằng `providesApis`.
3. Khai báo TechDocs reference và cấu trúc `mkdocs.yml`.
4. Thiết kế Entity Page gồm Overview, Docs, APIs, CI/CD và Operations.
5. Phân biệt link tĩnh, Catalog relation và plugin integration.
6. Đặt tên URL rõ môi trường dev/staging/production.
7. Xác định nguồn sự thật và owner chịu trách nhiệm cập nhật từng link.
8. Thiết kế kiểm tra link, API definition và TechDocs trong CI.
9. Kiểm tra permission ở hệ thống đích và không đưa secret vào URL.

**Tiêu chí hoàn thành:** Developer mở Payments API từ Catalog có thể tìm thấy source, docs, API contract, pipeline, dashboard và runbook; relation tới System/owner được hiển thị; các link có tên rõ, đúng môi trường, không chứa credential và có người chịu trách nhiệm.

## 14. Checklist trước khi đưa Entity Page vào sử dụng

- [ ] Overview hiển thị mô tả, owner, lifecycle và quan hệ quan trọng.
- [ ] `metadata.links` chỉ chứa URL có giá trị với người dùng.
- [ ] Links có title mô tả đích đến và môi trường.
- [ ] TechDocs reference đúng và tài liệu build/publish thành công.
- [ ] API entity có definition hợp lệ và relation tới Component.
- [ ] CI/CD links trỏ đúng repository/project/branch.
- [ ] Dashboard, logs, alerts và runbook trỏ đúng service.
- [ ] Tab chỉ xuất hiện khi entity có dữ liệu hoặc integration phù hợp.
- [ ] Annotation chỉ dùng convention plugin hỗ trợ.
- [ ] Không có secret hoặc session credential trong URL.
- [ ] Permission được kiểm tra ở backend và hệ thống đích.
- [ ] Owner chịu trách nhiệm cập nhật link khi hệ thống thay đổi.
- [ ] Có kiểm tra URL, API definition và TechDocs trong CI.

## 15. Ghi nhớ

Thiết kế đường dẫn tốt bắt đầu từ hành trình của developer. Dùng **entity relations** để đi giữa Component, System, API, Resource và Group; dùng **metadata.links** để mở tài liệu hoặc công cụ bên ngoài; dùng **annotations và plugin integrations** khi cần dữ liệu động. TechDocs là nơi phù hợp cho tài liệu phát triển/kiến trúc/vận hành; API entity giữ hợp đồng có cấu trúc; các link CI/CD, dashboard, logs và runbook đưa người dùng tới công cụ vận hành. Tên link rõ ràng, URL bền vững, quyền ở hệ thống đích và owner cập nhật là điều kiện để Catalog trở thành điểm vào đáng tin cậy.

## Tài liệu tham khảo

- [Backstage — Software Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage — TechDocs](https://backstage.io/docs/features/techdocs/)
- [Backstage — API Docs](https://backstage.io/docs/features/api-docs/)
- [Backstage — Catalog Frontend](https://backstage.io/docs/features/software-catalog/catalog-customization/)
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
