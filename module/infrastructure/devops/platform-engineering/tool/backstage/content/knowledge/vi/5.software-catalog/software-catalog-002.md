# Cấu trúc catalog-info.yaml với apiVersion, kind, metadata và spec

> **Chương: Software Catalog.** Trong module **DEVOPS_BACKSTAGE**, Software Catalog là danh mục trung tâm mô tả các thành phần phần mềm, API, tài nguyên, hệ thống và nhóm sở hữu. Tệp `catalog-info.yaml` là một cách phổ biến để khai báo entity dưới dạng YAML. Nắm rõ bốn trường gốc `apiVersion`, `kind`, `metadata` và `spec` giúp bạn mô tả dữ liệu nhất quán, liên kết đúng ownership và tích hợp Catalog với các công cụ DevOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc và giải thích vai trò của bốn trường gốc trong một entity descriptor.
2. Viết một `catalog-info.yaml` hợp lệ cho `Component`, bao gồm định danh, mô tả, tags, annotations và thông tin trong `spec`.
3. Phân biệt metadata dùng chung với các thuộc tính nghiệp vụ phụ thuộc vào từng `kind`.
4. Khai báo owner, system, API và dependency bằng entity reference.
5. Nhận biết lỗi YAML, lỗi schema, lỗi tham chiếu và lỗi Catalog ingestion.
6. Thiết kế metadata phục vụ Software Catalog, TechDocs, CI/CD, quan sát hệ thống và trải nghiệm tự phục vụ của developer portal.

## 2. catalog-info.yaml là gì?

`catalog-info.yaml` là tệp YAML chứa một hoặc nhiều thông tin mô tả entity mà Backstage Software Catalog có thể đọc từ một location đã được đăng ký. Trong trường hợp phổ biến, mỗi tệp mô tả một entity như Component, API, Resource hoặc Group.

Một entity descriptor theo định dạng Backstage có bốn trường gốc:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Cấu trúc tổng quát:

```yaml
apiVersion: <entity-descriptor-api-version>
kind: <entity-kind>
metadata:
  name: <entity-name>
  # Các metadata tùy chọn khác
spec:
  # Các thuộc tính nghiệp vụ theo kind
```

Bốn trường trả lời bốn câu hỏi khác nhau:

| Trường | Câu hỏi | Ý nghĩa |
|---|---|---|
| `apiVersion` | Mô tả này tuân theo phiên bản định dạng nào? | Phiên bản schema của entity descriptor |
| `kind` | Đây là loại entity nào? | Component, API, Resource, Group, System, Domain... |
| `metadata` | Entity được nhận diện và mô tả ra sao? | Tên, namespace, mô tả, tags, annotations, labels, links... |
| `spec` | Entity có thuộc tính nghiệp vụ và quan hệ nào? | Owner, type, lifecycle, system, dependency... tùy kind |

Catalog xử lý descriptor thành entity để lưu trữ, lập chỉ mục và tạo các quan hệ. Các trường như `relations`, `status`, `uid` hoặc thông tin nguồn quản lý có thể xuất hiện trong entity sau khi được xử lý; thông thường chúng do Catalog sinh ra hoặc quản lý, không phải các trường bạn tự thêm vào `catalog-info.yaml`.

## 3. apiVersion: phiên bản định dạng entity

`apiVersion` xác định schema/định dạng của entity descriptor. Với các entity catalog tiêu chuẩn, giá trị thường dùng là:

```yaml
apiVersion: backstage.io/v1alpha1
```

Đây là phiên bản API của **entity descriptor**, không phải phiên bản REST API của backend, không phải phiên bản package Backstage và cũng không phải phiên bản của Kubernetes.

Cần phân biệt với Software Template: một template Scaffolder có thể dùng `apiVersion: scaffolder.backstage.io/v1beta3`. Nó là định dạng riêng cho Template descriptor, dù Template cũng được Catalog quản lý như một entity. Không thay `apiVersion` của Component bằng phiên bản của Template.

Khi viết YAML, dùng đúng giá trị mà schema của kind tương ứng yêu cầu. Nếu thay đổi apiVersion, cần bảo đảm phiên bản Backstage/plugin đang chạy hỗ trợ định dạng đó.

## 4. kind: loại entity đang mô tả

`kind` cho Catalog biết entity thuộc nhóm nào và từ đó xác định cấu trúc `spec` tương ứng.

Các kind thường gặp:

| Kind | Mô tả | Ví dụ |
|---|---|---|
| `Component` | Thành phần phần mềm có thể được phát triển, vận hành hoặc triển khai | Website, backend service, thư viện |
| `API` | Giao diện mà một hệ thống cung cấp cho consumer | REST API, GraphQL API, gRPC API |
| `Resource` | Hạ tầng hoặc tài nguyên mà phần mềm sử dụng | Database, bucket, queue, cluster |
| `System` | Nhóm các Component/API/Resource cùng tạo nên một hệ thống | Payment Platform |
| `Domain` | Phạm vi nghiệp vụ lớn hơn, chứa các System liên quan | Commerce, Identity |
| `Group` | Nhóm người hoặc đơn vị chịu trách nhiệm | Payments Team, Platform Team |
| `User` | Danh tính người dùng trong Catalog | Một thành viên đội phát triển |
| `Location` | Tham chiếu đến một nguồn có thể chứa entity descriptor | Repository hoặc URL catalog file |

Ví dụ `kind: Component`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

`kind` là một phần của danh tính entity. `component:default/payments-service` và `resource:default/payments-service` là hai entity khác nhau dù trùng namespace và name, vì kind khác nhau.

Chọn kind theo bản chất đối tượng. Một API được cung cấp bởi service thường nên có entity `API` riêng để consumer có thể tham chiếu; database dùng chung nên mô tả là `Resource` thay vì nhét toàn bộ thông tin database vào mô tả của Component.

## 5. metadata: định danh và thông tin mô tả

`metadata` chứa các thuộc tính nhận diện entity và các metadata có thể dùng chung giữa nhiều kind. Trong đó, `metadata.name` là trường định danh quan trọng.

### 5.1 name và namespace

Ví dụ:

```yaml
metadata:
  name: payments-service
  namespace: default
```

- `name` là tên entity trong namespace và kind tương ứng.
- `namespace` phân chia entity theo phạm vi tên. Nếu không khai báo, namespace mặc định thường là `default`.
- Entity reference đầy đủ thường có dạng `kind:namespace/name`.

Ví dụ:

```text
component:default/payments-service
group:default/payments-team
api:default/payments-api
resource:default/payments-db
```

Dùng tên ổn định, dễ đọc và nhất quán. Quy ước chữ thường, số và dấu gạch ngang giúp tên entity dễ dùng trong URL, script và cấu hình tích hợp. Tránh dùng tên hiển thị có dấu cách làm `metadata.name`; tên thân thiện nên đặt trong `metadata.title`.

### 5.2 title và description

`title` là tên hiển thị cho người dùng; `description` tóm tắt chức năng hoặc mục đích entity.

```yaml
metadata:
  name: payments-service
  title: Payments Service
  description: Backend xử lý vòng đời thanh toán cho cửa hàng trực tuyến
```

Nên viết mô tả ngắn, cụ thể và giúp lập trình viên quyết định có nên mở entity hay không. Không nhồi thông tin thay đổi liên tục như phiên bản release mới nhất hoặc trạng thái pipeline vào description nếu dữ liệu đó đã có nguồn tích hợp riêng.

### 5.3 tags và labels

`tags` là danh sách nhãn dạng chuỗi, thuận tiện cho phân loại và tìm kiếm:

```yaml
metadata:
  tags:
    - payments
    - backend
    - java
```

`labels` là map key/value để gắn metadata có cấu trúc:

```yaml
metadata:
  labels:
    company.example.com/criticality: high
    company.example.com/runtime: kubernetes
```

Cả hai giúp tìm/lọc và áp dụng quy ước nội bộ. Hãy thống nhất tên tag/label toàn tổ chức; tránh tạo nhiều biến thể cùng ý nghĩa như `payment`, `payments` và `pay` nếu không có lý do.

### 5.4 annotations

`annotations` là map key/value dạng chuỗi, thường dùng để tích hợp Catalog entity với các plugin hoặc hệ thống bên ngoài:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: acme/payments-service
```

Ví dụ:

- `backstage.io/techdocs-ref` chỉ nguồn tài liệu TechDocs.
- `github.com/project-slug` có thể giúp plugin GitHub liên kết entity với repository.
- Các annotation khác phụ thuộc plugin, nhà cung cấp và quy ước tổ chức.

Annotation là dữ liệu metadata, không phải nơi lưu bí mật. Không đưa access token, mật khẩu, private key hoặc credential vào annotation hay label vì chúng có thể được hiển thị qua Catalog API và giao diện.

Tên annotation nên theo quy ước namespace để tránh va chạm. Chỉ sử dụng annotation mà plugin tương ứng hiểu; thêm một chuỗi tùy ý không tự động tạo ra tích hợp.

### 5.5 links

`metadata.links` có thể cung cấp liên kết tới dashboard, runbook, repository hoặc công cụ vận hành:

```yaml
metadata:
  links:
    - url: https://github.com/acme/payments-service
      title: Source Repository
      icon: github
      type: repository
    - url: https://monitoring.example.com/d/payments
      title: Service Dashboard
      icon: dashboard
      type: dashboard
```

URL phải trỏ tới tài nguyên mà người dùng được phép truy cập. Link trong Catalog chỉ giúp điều hướng; nó không cấp quyền truy cập cho người dùng và cũng không chứng minh tài nguyên bên ngoài đang hoạt động.

## 6. spec: thuộc tính nghiệp vụ theo kind

`spec` mô tả loại, vòng đời, ownership và các quan hệ của entity. Khác với `metadata` có nhiều trường dùng chung, cấu trúc `spec` phụ thuộc vào `kind` và schema tương ứng.

Với Component, các trường thường gặp:

| Field | Ý nghĩa | Ví dụ |
|---|---|---|
| `type` | Phân loại Component | `service`, `website`, `library` |
| `lifecycle` | Giai đoạn vòng đời | `experimental`, `production`, `deprecated` |
| `owner` | User/Group chịu trách nhiệm | `group:default/payments-team` |
| `system` | System chứa Component | `system:default/payments` |
| `subcomponentOf` | Component cha nếu có | `component:default/payments-platform` |
| `providesApis` | API mà Component cung cấp | `api:default/payments-api` |
| `consumesApis` | API mà Component sử dụng | `api:default/customer-api` |
| `dependsOn` | Entity mà Component phụ thuộc | `resource:default/payments-db` |

Các giá trị trong bảng là ví dụ. Một số field có thể được yêu cầu bởi schema, policy hoặc quy ước của tổ chức; hãy kiểm tra schema và rule mà Catalog đang áp dụng.

### 6.1 owner: trách nhiệm sở hữu

`owner` thường tham chiếu đến `Group` hoặc `User`:

```yaml
spec:
  owner: group:default/payments-team
```

Điều này cho biết nhóm chịu trách nhiệm về service. Để liên kết có ý nghĩa, entity Group tương ứng phải tồn tại và được Catalog nạp. Nếu owner tham chiếu tới entity không tồn tại, quan hệ có thể không được phân giải như mong muốn.

Ownership hỗ trợ tìm người phụ trách, quản trị danh mục và quy trình vận hành. Nó không thay thế authorization: backend vẫn phải kiểm tra quyền trước khi cho người dùng chạy action nhạy cảm.

### 6.2 system và lifecycle

`system` gom các thành phần thuộc cùng một hệ thống:

```yaml
spec:
  system: system:default/payments
  lifecycle: production
```

`lifecycle` thể hiện giai đoạn phát triển/vận hành theo quy ước của tổ chức. Các giá trị như `experimental`, `production` và `deprecated` thường gặp, nhưng tổ chức có thể định nghĩa quy ước riêng. Lifecycle là metadata quản trị, không tự động phản ánh health check hoặc trạng thái triển khai trực tiếp.

### 6.3 Quan hệ API và dependency

Ví dụ Component cung cấp một API và sử dụng một database:

```yaml
spec:
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/payments-db
```

Một Component khác có thể tiêu thụ API:

```yaml
spec:
  consumesApis:
    - api:default/payments-api
```

Các field quan hệ dùng entity reference, nhờ đó Catalog có thể tạo quan hệ giữa các entity và hiển thị dependency graph. Hãy kiểm tra spelling, kind, namespace và name của entity được tham chiếu. Việc khai báo một ref không tự tạo entity đích.

## 7. Một catalog-info.yaml hoàn chỉnh cho Component

Ví dụ sau kết hợp các trường đã học:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  namespace: default
  title: Payments Service
  description: Backend xử lý vòng đời thanh toán cho cửa hàng trực tuyến
  tags:
    - payments
    - backend
    - java
  labels:
    company.example.com/criticality: high
    company.example.com/runtime: kubernetes
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: acme/payments-service
  links:
    - url: https://github.com/acme/payments-service
      title: Source Repository
      icon: github
      type: repository
    - url: https://monitoring.example.com/d/payments
      title: Service Dashboard
      icon: dashboard
      type: dashboard
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/payments
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/payments-db
```

Đọc từ trên xuống:

1. `apiVersion` chọn định dạng descriptor.
2. `kind` nói đây là Component.
3. `metadata.name` và `metadata.namespace` xác định entity ref `component:default/payments-service`.
4. `title`, `description`, `tags`, `labels` giúp người dùng khám phá và hiểu entity.
5. `annotations` nối với TechDocs và GitHub integration nếu các plugin được cấu hình.
6. `links` cung cấp đường dẫn tới repository và dashboard.
7. `spec` mô tả loại service, vòng đời, nhóm sở hữu, System, API được cung cấp và Resource phụ thuộc.

Đây là ví dụ minh họa. Khi áp dụng, chỉ giữ annotation/field phù hợp với plugin và dữ liệu thật của tổ chức. Những entity được tham chiếu như `payments-team`, `payments`, `payments-api` và `payments-db` cần được đăng ký riêng trong Catalog.

## 8. spec thay đổi theo từng kind

Không sao chép nguyên `spec` của Component sang mọi entity. Mỗi kind có mô hình nghiệp vụ riêng.

### 8.1 API

API mô tả contract mà consumer sử dụng. Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  title: Payments API
  description: API tạo và truy vấn thanh toán
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition: |
    openapi: 3.0.0
    info:
      title: Payments API
      version: 1.0.0
    paths:
      /payments:
        get:
          summary: Liệt kê thanh toán
          responses:
            '200':
              description: Danh sách thanh toán
```

`spec.type` ở đây cho biết loại API, còn `definition` chứa định nghĩa contract. Không nhầm `spec.type: openapi` của API với `spec.type: service` của Component.

### 8.2 Resource

Resource mô tả tài nguyên hạ tầng mà Component có thể sử dụng:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
  description: Cơ sở dữ liệu phục vụ Payments Service
spec:
  type: database
  owner: group:default/payments-team
  system: system:default/payments
```

`Resource` không phải một service code repository. Nó có thể đại diện database, message broker, object storage hoặc tài nguyên hạ tầng khác theo quy ước.

### 8.3 Group

Group mô tả nhóm chịu trách nhiệm:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
  description: Nhóm phát triển và vận hành hệ thống thanh toán
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments-team@example.com
  children: []
  members:
    - user:default/alex
```

Group có cấu trúc riêng như `profile`, `children` và `members`. Trong triển khai tích hợp IdP, entity Group/User có thể được đồng bộ tự động; không nên tạo bản sao thủ công nếu đã có nguồn danh tính chính thức.

### 8.4 System và Domain

System gom các entity có liên quan về mặt kiến trúc:

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: payments
  description: Hệ thống xử lý thanh toán
spec:
  owner: group:default/payments-team
  domain: domain:default/commerce
```

Domain mô tả phạm vi nghiệp vụ lớn hơn:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  description: Năng lực nghiệp vụ thương mại
spec:
  owner: group:default/platform-team
```

System và Domain giúp người dùng khám phá cấu trúc phần mềm theo góc nhìn nghiệp vụ. Nếu tổ chức không sử dụng hai kind này, không cần tạo entity chỉ để làm YAML dài hơn.

## 9. Entity reference và quan hệ trong Catalog

Entity reference là cách một entity chỉ tới entity khác. Dạng đầy đủ thường là:

```text
<kind>:<namespace>/<name>
```

Ví dụ:

| Reference | Entity đích |
|---|---|
| `group:default/payments-team` | Group sở hữu |
| `system:default/payments` | System chứa Component |
| `api:default/payments-api` | API được cung cấp |
| `resource:default/payments-db` | Resource phụ thuộc |
| `component:default/payments-service` | Component |

Các quan hệ được khai báo ở `spec` hoặc được suy ra bởi Catalog processor. Sau khi các entity được nạp, Catalog có thể hiển thị quan hệ như ownership, API provider/consumer, dependency và membership.

Sơ đồ logic của ví dụ:

```mermaid
flowchart TD
    G["Group<br/>payments-team"] -->|"owns"| C["Component<br/>payments-service"]
    S["System<br/>payments"] -->|"groups"| C
    C -->|"provides"| A["API<br/>payments-api"]
    C -->|"depends on"| R["Resource<br/>payments-db"]
    D["Domain<br/>commerce"] -->|"contains"| S
```

Sơ đồ mô tả ý nghĩa các tham chiếu ở ví dụ, không phải cam kết mọi cạnh đều được tạo chỉ từ một field. Một số quan hệ là nghịch đảo được Catalog suy ra khi entity đích và entity nguồn đã được xử lý.

Các lỗi tham chiếu thường gặp:

- Sai kind: viết `component:...` trong khi đích là `resource`.
- Sai namespace: entity nằm ở `default` nhưng ref chỉ sang namespace khác.
- Sai name: dùng tên hiển thị thay vì `metadata.name`.
- Thiếu entity đích: khai báo owner/API/Resource nhưng chưa đăng ký descriptor tương ứng.
- Nhầm URL repository với entity reference: URL là metadata/link hoặc location; entity reference là định danh nội bộ của Catalog.

## 10. YAML hợp lệ chưa chắc đã là entity hợp lệ

Có nhiều lớp kiểm tra khác nhau:

1. **Cú pháp YAML:** indentation, dấu hai chấm, dấu nháy và kiểu dữ liệu đúng.
2. **Cấu trúc descriptor:** có đủ trường gốc và đúng kiểu dữ liệu.
3. **Schema theo kind:** `spec` chứa field phù hợp với kind và schema của phiên bản đang dùng.
4. **Quy tắc Catalog:** location có được phép cung cấp kind đó không, có policy/processor nào từ chối không.
5. **Tham chiếu:** owner, system, API và dependency có thể được phân giải tới entity tương ứng.
6. **Tích hợp:** annotation, URL, TechDocs source hoặc repository có thực sự hoạt động hay không.

Ví dụ lỗi cú pháp:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
name: payments-service  # Sai indentation: name phải nằm dưới metadata
spec:
  type: service
```

Sửa thành:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
spec:
  type: service
```

Ví dụ YAML hợp lệ về cú pháp nhưng sai kiểu:

```yaml
metadata:
  name: payments-service
  tags: payments
```

`tags` là danh sách chuỗi, nên phải khai báo:

```yaml
metadata:
  name: payments-service
  tags:
    - payments
```

Một file có thể parse thành YAML nhưng vẫn bị Catalog từ chối vì thiếu kind, sai apiVersion, thiếu metadata.name hoặc dùng spec không đúng schema. Ngược lại, entity có thể được nạp nhưng một quan hệ owner chưa được phân giải vì entity đích chưa tồn tại.

## 11. Từ file descriptor đến Software Catalog

`catalog-info.yaml` không tự xuất hiện trong giao diện chỉ vì đã commit lên Git. Backstage cần biết location hoặc provider nào sẽ cung cấp file đó.

Luồng xử lý khái quát:

```mermaid
flowchart TD
    A["catalog-info.yaml<br/>trong repository"] --> B["Location / Entity Provider"]
    B --> C["Catalog processing pipeline"]
    C --> D["Parse YAML + validate schema"]
    D --> E["Processors enrich entity<br/>và tạo relation"]
    E --> F["Catalog database"]
    F --> G["Catalog API"]
    G --> H["Backstage frontend"]
    D -->|"Lỗi parse/schema"| X["Processing error"]
    E -->|"Thiếu/sai tham chiếu"| Y["Relation không phân giải<br/>hoặc processing warning"]
```

Các khái niệm:

- **Location:** nguồn được đăng ký để Catalog đọc descriptor; ví dụ URL file hoặc đường dẫn file tùy cấu hình.
- **Entity provider:** thành phần tích hợp có thể đồng bộ entity từ hệ thống ngoài theo cơ chế riêng.
- **Processor:** các bước xử lý/kiểm tra/bổ sung dữ liệu trong Catalog pipeline.
- **Catalog database/API:** nơi lưu và cung cấp entity đã xử lý cho frontend và các plugin khác.

Khi entity không xuất hiện, kiểm tra location/provider và processing status trước. Việc YAML đúng trên laptop chưa chứng minh backend có quyền đọc URL, file hoặc repository đó.

## 12. Quy ước viết descriptor cho portal DEVOPS_BACKSTAGE

Để Software Catalog hữu ích cho việc tự phục vụ, metadata nên trả lời được các câu hỏi mà lập trình viên thường gặp:

| Câu hỏi của người dùng | Field hoặc tích hợp liên quan |
|---|---|
| Thành phần này là gì? | `metadata.title`, `metadata.description`, `spec.type` |
| Ai chịu trách nhiệm? | `spec.owner` và entity Group/User |
| Nó thuộc hệ thống nào? | `spec.system` và System entity |
| Đang ở giai đoạn nào? | `spec.lifecycle` |
| Dùng API nào và phụ thuộc tài nguyên gì? | `providesApis`, `consumesApis`, `dependsOn` |
| Đọc hướng dẫn ở đâu? | `backstage.io/techdocs-ref` |
| Source code và dashboard ở đâu? | `metadata.links` và annotation tích hợp |

Một số nguyên tắc nên thống nhất trong tổ chức:

- Duy trì một nguồn metadata có thẩm quyền cho mỗi entity; tránh khai báo cùng entity từ nhiều nguồn không có quy tắc ưu tiên.
- Dùng `metadata.name` ổn định, có quy ước namespace rõ ràng.
- Chuẩn hóa owner reference tới Group/User được đồng bộ từ hệ thống danh tính.
- Thống nhất tags, labels và lifecycle để việc tìm kiếm/phân loại có ý nghĩa.
- Chỉ thêm annotation mà plugin đang dùng hiểu; ghi rõ quy ước cho annotation nội bộ.
- Không đưa secret, token, thông tin cá nhân nhạy cảm hoặc dữ liệu vận hành bí mật vào Catalog metadata.
- Review thay đổi `catalog-info.yaml` qua pull request như một phần thay đổi của service; kiểm tra schema và policy trước khi merge.
- Xem Catalog là lớp mô tả và khám phá. Trạng thái pipeline, deployment hay health nên lấy từ tích hợp có nguồn dữ liệu cập nhật, không hardcode trong `spec`.

## 13. Bài thực hành: mô tả một Payments Service

### Yêu cầu

Tạo descriptor cho một service thanh toán có các thuộc tính:

- Tên kỹ thuật `payments-service`, tiêu đề `Payments Service`.
- Type `service`, lifecycle `production`.
- Owner là `group:default/payments-team`.
- Thuộc `system:default/payments`.
- Cung cấp `api:default/payments-api`.
- Phụ thuộc `resource:default/payments-db`.
- Có tags `payments`, `backend` và annotation TechDocs.

### Các bước thực hiện

1. Tạo `catalog-info.yaml` trong repository của service.
2. Điền đủ bốn trường gốc và các field cần thiết của `metadata`, `spec`.
3. Kiểm tra indentation và kiểu dữ liệu của tags, labels, annotations, links.
4. Đối chiếu các entity reference với Group, System, API và Resource đã có trong Catalog.
5. Đăng ký location theo quy trình của môi trường phát triển.
6. Mở Catalog, tìm Component và xác nhận metadata.
7. Mở tab Relations/Dependencies (nếu portal có) để xem các liên kết.
8. Nếu có annotation TechDocs, kiểm tra nguồn tài liệu đã tồn tại và được publish trước khi kết luận Docs hoạt động.

### Kết quả mong đợi

Entity `component:default/payments-service` xuất hiện trong Catalog, có title/description/tags, owner được phân giải và các quan hệ tới System, API, Resource được thể hiện phù hợp. Nếu entity hiển thị nhưng một quan hệ không xuất hiện, kiểm tra entity đích và reference thay vì chỉ sửa giao diện.

### Câu hỏi tự kiểm tra

1. `apiVersion` mô tả phiên bản nào? Nó khác backend REST API version ra sao?
2. Tại sao `kind` ảnh hưởng tới cấu trúc hợp lệ của `spec`?
3. Phân biệt `metadata.title` với `metadata.name`.
4. Khi nào nên dùng `annotations` và khi nào nên dùng `labels`?
5. Vì sao `spec.owner` không đồng nghĩa người thuộc Group tự động có quyền deploy?
6. Nếu `dependsOn` tham chiếu tới Resource chưa có trong Catalog, bạn sẽ kiểm tra những gì?
7. Vì sao YAML parse thành công vẫn có thể bị Catalog từ chối?

## 14. Tài liệu tham khảo

- [Software Catalog — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Software Catalog — Concepts](https://backstage.io/docs/features/software-catalog/system-model/)
- [Software Catalog — Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Software Catalog — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Catalog Model](https://backstage.io/docs/features/software-catalog/catalog-model/)

> **Lưu ý phiên bản:** descriptor schema, processor và policy có thể được mở rộng bởi plugin hoặc cấu hình nội bộ. Hãy kiểm tra tài liệu của phiên bản Backstage đang triển khai và quy ước Catalog của tổ chức. Bài này tập trung vào cấu trúc descriptor và cách hiểu metadata/spec; chưa thực hiện vòng Content QA chuyên môn.

