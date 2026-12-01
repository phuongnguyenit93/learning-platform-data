# Khai báo chủ sở hữu, loại và giai đoạn vòng đời phần mềm

> **Chương: Mô hình hệ thống.** Trong **DEVOPS_BACKSTAGE**, Software Catalog cung cấp một bản đồ có cấu trúc về service, API, tài nguyên và các nhóm chịu trách nhiệm. Ba thuộc tính `spec.owner`, `spec.type` và `spec.lifecycle` giúp trả lời ba câu hỏi nền tảng: ai chịu trách nhiệm, thành phần này thuộc loại nào và nó đang ở giai đoạn nào trong vòng đời. Khai báo nhất quán ba thuộc tính này làm cho Catalog hữu ích hơn trong khám phá, quản trị và tự phục vụ DevOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ý nghĩa và cách khai báo `owner`, `type`, `lifecycle` trong entity descriptor.
2. Tham chiếu đúng Group hoặc User làm chủ sở hữu bằng entity reference.
3. Phân biệt owner của entity với người tạo file, người commit code và quyền truy cập hệ thống.
4. Thiết kế quy ước type/lifecycle nhất quán cho Catalog.
5. Phân biệt lifecycle metadata với health, trạng thái deployment và tiến độ release.
6. Kiểm tra quan hệ ownership, phát hiện owner không tồn tại và sửa dữ liệu có kiểm soát.
7. Áp dụng metadata cho Component và hiểu khi nào API, Resource, System cũng cần owner.

## 2. Ba thuộc tính trả lời ba câu hỏi khác nhau

Trong một Component descriptor:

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

| Thuộc tính | Câu hỏi | Ví dụ | Ý nghĩa |
|---|---|---|---|
| `spec.owner` | Ai chịu trách nhiệm? | `group:default/payments-team` | Tham chiếu tới User/Group sở hữu entity |
| `spec.type` | Đây là loại thành phần nào? | `service` | Phân loại theo bản chất/kỹ thuật |
| `spec.lifecycle` | Thành phần đang ở giai đoạn nào? | `production` | Giai đoạn trong vòng đời phát triển/vận hành |

Không nên dùng một trường để thay thế ý nghĩa của trường khác. Ví dụ, `production` không phải owner, `backend` không phải lifecycle, và tên nhóm `payments-team` không cho biết entity là service hay library.

```mermaid
flowchart TD
    E["Component: payments-service"] --> O["owner<br/>group:default/payments-team"]
    E --> T["type<br/>service"]
    E --> L["lifecycle<br/>production"]
    O --> G["Group trong Catalog"]
    T --> C["Quy ước phân loại"]
    L --> V["Quy ước vòng đời"]
```

Ba giá trị này là metadata quản trị và mô tả. Chúng không tự xác minh service có đang chạy, không tự phát hiện team có trực on-call, và không tự cấp quyền deploy. Những hành vi đó cần nguồn dữ liệu và cơ chế authorization riêng.

## 3. owner: xác định chủ sở hữu và trách nhiệm

### 3.1 Ý nghĩa của owner

`spec.owner` xác định User hoặc Group chịu trách nhiệm cho entity. Với service thuộc một đội, nên tham chiếu tới Group:

```yaml
spec:
  owner: group:default/payments-team
```

Khi mở trang Component, Catalog có thể hiển thị owner và liên kết tới trang Group. Người dùng từ đó biết nơi tìm tài liệu, trao đổi về service hoặc gửi yêu cầu hỗ trợ.

Owner giúp tổ chức trả lời:

- Nhóm nào chịu trách nhiệm bảo trì service?
- Ai cần review thay đổi liên quan tới service?
- Nhóm nào cần nhận thông báo khi có sự cố hoặc thay đổi ownership?
- Service nào đang thiếu thông tin người phụ trách?

Catalog chỉ lưu và cung cấp quan hệ ownership. Việc định tuyến cảnh báo, phân công ticket hoặc yêu cầu phê duyệt cần tích hợp thêm với hệ thống tương ứng.

### 3.2 Dùng Group hay User?

Backstage hỗ trợ tham chiếu owner tới Group hoặc User. Ví dụ:

```yaml
# Nhóm chịu trách nhiệm (thường phù hợp với service của một team)
spec:
  owner: group:default/payments-team
```

```yaml
# Một cá nhân chịu trách nhiệm cho một entity cụ thể
spec:
  owner: user:default/alex
```

Nên dùng Group khi trách nhiệm được chia sẻ trong một đội và có thể thay đổi thành viên theo thời gian. Dùng User khi một cá nhân thực sự là owner theo quy ước của tổ chức, ví dụ một thư viện nhỏ do maintainer cụ thể quản lý. Tránh gán mọi service cho một cá nhân chỉ vì người đó tạo repository.

Một nguyên tắc vận hành hữu ích: owner phản ánh **đơn vị chịu trách nhiệm lâu dài**, còn tác giả commit, người tạo entity hoặc người submit template là thông tin về hoạt động tại một thời điểm. Chúng có thể khác nhau.

### 3.3 Entity reference của owner

Một entity reference đầy đủ thường có dạng:

```text
<kind>:<namespace>/<name>
```

Ví dụ:

| Reference | Đối tượng |
|---|---|
| `group:default/payments-team` | Group `payments-team` trong namespace `default` |
| `user:default/alex` | User `alex` trong namespace `default` |
| `group:platform/platform-team` | Group `platform-team` trong namespace `platform` |

Khi namespace không được ghi trong descriptor, Backstage thường sử dụng namespace mặc định `default`. Dùng dạng đầy đủ trong `spec.owner` giúp người đọc nhận biết rõ kind và namespace, đặc biệt khi tổ chức có nhiều namespace.

Tên reference phải khớp với `metadata.name` và namespace của entity đích. `metadata.title` không phải giá trị dùng trong reference.

### 3.4 Group cần tồn tại trong Catalog

Ví dụ Group descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
  title: Payments Team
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

Với descriptor trên, owner reference là:

```text
group:default/payments-team
```

Group và User có thể được tạo từ YAML hoặc đồng bộ từ hệ thống danh tính thông qua provider phù hợp. Trong môi trường doanh nghiệp, nguồn đồng bộ danh tính thường là nguồn có thẩm quyền. Không nên tạo entity Group thủ công trùng với nhóm đã được IdP provider quản lý.

`spec.members` mô tả quan hệ thành viên trong mô hình Group. Danh sách thực tế có thể do provider đồng bộ và được cập nhật tự động. Nếu Group tồn tại nhưng User chưa được nạp hoặc ref không khớp, quan hệ thành viên có thể chưa được phân giải như mong muốn.

### 3.5 Ownership không phải authorization

Đây là khác biệt quan trọng trong thiết kế portal:

| Ownership trong Catalog | Authorization trong ứng dụng |
|---|---|
| Mô tả ai chịu trách nhiệm về entity | Quyết định ai được phép thực hiện hành động |
| Khai báo qua `spec.owner` | Thực thi qua permission policy/kiểm tra quyền ở backend |
| Hỗ trợ khám phá, điều phối và quản trị | Bảo vệ API, tài nguyên và thao tác nhạy cảm |
| Có thể là Group hoặc User | Phụ thuộc principal, policy, tài nguyên và hành động |

Nếu Component ghi `owner: group:default/payments-team`, điều đó không tự động cho mọi thành viên nhóm quyền deploy production hoặc đọc secret. Backend của plugin triển khai vẫn phải kiểm tra quyền cụ thể. Ẩn nút Deploy trên frontend không thay thế kiểm tra phía server.

## 4. type: phân loại bản chất thành phần

### 4.1 Ý nghĩa của type

`spec.type` cho biết loại của entity. Với Component, type thường mô tả bản chất phần mềm như service, website, library, worker hoặc job.

Ví dụ:

```yaml
kind: Component
metadata:
  name: payments-service
spec:
  type: service
```

Các giá trị type thường là chuỗi theo quy ước của tổ chức. Backstage không áp đặt một danh sách type duy nhất phù hợp với mọi doanh nghiệp. Một nhóm có thể dùng `service`, `website`, `library`; nhóm khác có thể bổ sung `worker`, `batch-job` hoặc `mobile-app`.

### 4.2 Thiết kế taxonomy type

Ví dụ taxonomy đơn giản cho DEVOPS_BACKSTAGE:

| Type | Dùng cho | Ví dụ |
|---|---|---|
| `service` | Backend hoặc service xử lý nghiệp vụ | `payments-service` |
| `website` | Ứng dụng web có giao diện | `developer-portal` |
| `library` | Thư viện dùng lại trong nhiều ứng dụng | `auth-client` |
| `worker` | Tiến trình nền xử lý tác vụ | `invoice-worker` |
| `batch-job` | Tác vụ chạy theo lô hoặc lịch | `daily-reconciliation` |
| `mobile-app` | Ứng dụng di động | `customer-mobile` |

Đây chỉ là một bộ quy ước mẫu. Tổ chức nên chọn số lượng type vừa đủ để phân loại có ích, có mô tả và ví dụ, đồng thời thống nhất cách dùng giữa các team.

### 4.3 Không nhầm type với tags hoặc kind

Ba khái niệm có vai trò khác nhau:

- `kind` phân loại entity theo mô hình Catalog: Component, API, Resource, Group...
- `spec.type` phân loại chi tiết hơn trong phạm vi kind: service, library, database...
- `metadata.tags` là nhãn tìm kiếm linh hoạt: java, payments, critical, kubernetes...

Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  tags:
    - java
    - payments
    - kubernetes
spec:
  type: service
```

Ở đây `Component` là kind; `service` là type; `java`, `payments` và `kubernetes` là tags. Không dùng tag để thay type nếu muốn giao diện, báo cáo và quy tắc phân loại có dữ liệu nhất quán.

### 4.4 Type theo kind

`spec.type` cũng xuất hiện ở các kind khác nhưng ý nghĩa cụ thể phụ thuộc kind:

```yaml
# Component
kind: Component
spec:
  type: service
```

```yaml
# API
kind: API
spec:
  type: openapi
```

```yaml
# Resource
kind: Resource
spec:
  type: database
```

Do đó không nên áp taxonomy Component sang API hoặc Resource một cách máy móc. Một Component có thể là `service`, API mà nó cung cấp có type `openapi` và database mà nó phụ thuộc là Resource type `database`.

## 5. lifecycle: giai đoạn vòng đời phần mềm

### 5.1 Ý nghĩa của lifecycle

`spec.lifecycle` mô tả giai đoạn của entity trong vòng đời phát triển hoặc vận hành. Các giá trị phổ biến với Component gồm:

| Lifecycle | Ý nghĩa thường dùng | Ví dụ |
|---|---|---|
| `experimental` | Đang thử nghiệm, chưa cam kết hỗ trợ ổn định | Prototype hoặc proof of concept |
| `production` | Được sử dụng chính thức và có trách nhiệm vận hành | Payments Service đang phục vụ khách hàng |
| `deprecated` | Được khuyến nghị ngừng sử dụng, có lộ trình thay thế | API/service chuẩn bị retire |

Các giá trị trên là quy ước phổ biến, không phải một workflow tự động. Tổ chức có thể định nghĩa thêm giai đoạn như `development`, `staging` hoặc `sunset` nếu có quy trình và cách hiểu thống nhất. Tuy nhiên, không nên biến lifecycle thành một danh sách trạng thái tùy tiện.

### 5.2 Lifecycle không phải trạng thái runtime

Phân biệt:

| Lifecycle metadata | Runtime/deployment status |
|---|---|
| Giai đoạn quản trị của phần mềm | Tình trạng đang chạy tại một thời điểm |
| Ví dụ `production` | Ví dụ healthy, degraded, unavailable |
| Thay đổi qua quyết định phát triển/vận hành | Thay đổi theo health check, metric, deployment |
| Lưu trong descriptor/entity | Thường lấy từ monitoring, Kubernetes, CI/CD hoặc plugin |

Một service có `lifecycle: production` vẫn có thể đang down. Một service `lifecycle: experimental` vẫn có thể chạy tốt trong môi trường thử nghiệm. Không dùng lifecycle làm dashboard health.

### 5.3 Quy trình chuyển lifecycle

Ví dụ vòng đời đơn giản:

```mermaid
stateDiagram-v2
    [*] --> experimental
    experimental --> production: Review và chấp nhận vận hành
    production --> deprecated: Quyết định thay thế/ngừng dùng
    deprecated --> [*]: Hoàn tất retire
    deprecated --> production: Hủy kế hoạch retire (có phê duyệt)
```

Một thay đổi lifecycle nên có tiêu chí rõ:

- **experimental → production:** có owner, runbook, dashboard, kiểm thử, quy trình deploy/rollback, hỗ trợ và yêu cầu vận hành đã được chấp nhận.
- **production → deprecated:** có phương án thay thế, thông báo consumer, thời hạn migration và kế hoạch retire.
- **deprecated → retired/removed:** xử lý dependency, traffic, dữ liệu và tham chiếu Catalog theo quy trình tổ chức.

Các tiêu chí này là ví dụ quản trị, không phải hành vi được Backstage tự động thực thi khi YAML đổi giá trị.

## 6. Kết hợp owner, type và lifecycle trong Component descriptor

Ví dụ đầy đủ:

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
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: acme/payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Đọc descriptor:

1. Entity là Component tên `payments-service` trong namespace `default`.
2. Type `service` nói đây là một service.
3. Lifecycle `production` nói service đang ở giai đoạn vận hành chính thức theo quy ước của tổ chức.
4. Owner `group:default/payments-team` cho biết nhóm chịu trách nhiệm.
5. Tags và annotations bổ sung khả năng tìm kiếm và liên kết với công cụ.

Entity reference:

```text
component:default/payments-service
```

Group owner cần có entity tương ứng:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
spec:
  type: team
  children: []
```

Trong hệ thống có đồng bộ danh tính, Group này có thể được provider tạo và cập nhật thay vì viết YAML thủ công.

## 7. Áp dụng owner/type/lifecycle cho các entity khác

Ba thuộc tính có thể xuất hiện ở nhiều entity, nhưng yêu cầu và ý nghĩa phụ thuộc schema:

### 7.1 API

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  title: Payments API
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition: |
    openapi: 3.0.0
    info:
      title: Payments API
      version: 1.0.0
    paths: {}
```

API có owner để xác định nhóm chịu trách nhiệm về contract. Type `openapi` mô tả định dạng API; lifecycle `production` thể hiện giai đoạn được hỗ trợ chính thức. Định nghĩa contract ở `spec.definition` cần được thay bằng nội dung OpenAPI thực tế.

### 7.2 Resource

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
  description: Cơ sở dữ liệu của Payments Service
spec:
  type: database
  owner: group:default/payments-team
```

Resource có thể đại diện database, queue, bucket hoặc hạ tầng khác. Owner cho biết đội chịu trách nhiệm về tài nguyên theo quy ước tổ chức. Nếu database do một đội platform sở hữu còn ứng dụng do Payments Team sở hữu, hãy chọn owner theo trách nhiệm thực tế, không nhất thiết giống nhau.

### 7.3 System và Group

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

Group là entity đại diện tổ chức/đội; System là nhóm các thành phần phần mềm cùng tạo nên một hệ thống. Không nhầm `spec.type: team` của Group với `spec.type: service` của Component.

## 8. Quan hệ ownership trong Catalog

Khi Component khai báo `spec.owner` và Group tương ứng đã được nạp, Catalog có thể tạo quan hệ ownership để hiển thị hai chiều:

```mermaid
flowchart TD
    G["Group<br/>payments-team"] -->|"owns"| C["Component<br/>payments-service"]
    G -->|"owns"| A["API<br/>payments-api"]
    G -->|"owns"| R["Resource<br/>payments-db"]
    C -->|"provides"| A
    C -->|"depends on"| R
```

Quan hệ hiển thị phụ thuộc entity descriptor, processor và các entity đích đã được Catalog xử lý. Một Group có thể sở hữu nhiều entity. Một entity có một owner chính trong mô hình ownership tiêu chuẩn; nếu cần nhiều bên cùng chịu trách nhiệm, nên biểu diễn vai trò bổ sung bằng metadata/quy trình phù hợp thay vì nhồi nhiều owner vào một field đơn.

Các quan hệ owner thường được suy ra từ field owner và có thể xuất hiện trong `relations` của entity đã xử lý. Không cần tự ghi `relations` vào catalog-info.yaml để mô tả quan hệ thông thường.

## 9. Quy ước quản trị dữ liệu cho DEVOPS_BACKSTAGE

Để Catalog có ích ở quy mô nhiều team, cần quy ước thống nhất thay vì để mỗi repository tự nghĩ ra owner/type/lifecycle.

### 9.1 Quy tắc ownership

- Ưu tiên Group đại diện đội chịu trách nhiệm lâu dài cho service.
- Dùng User cho trường hợp trách nhiệm cá nhân được tổ chức chấp nhận.
- Dùng entity reference đầy đủ và xác nhận namespace.
- Đồng bộ Group/User từ hệ thống danh tính chính thức khi có thể.
- Không để owner trống với entity cần có trách nhiệm vận hành.
- Có quy trình chuyển owner khi team giải thể, đổi tên hoặc chuyển giao service.
- Review thay đổi owner như thay đổi ownership thực sự, không chỉ là chỉnh sửa văn bản.

### 9.2 Quy tắc type

- Duy trì danh sách type được khuyến nghị và định nghĩa ngắn cho từng type.
- Phân biệt kind với type; không dùng type để biểu diễn tags.
- Chọn type phản ánh bản chất entity, không phản ánh ngôn ngữ lập trình hoặc môi trường chạy.
- Tránh tạo quá nhiều type gần nghĩa; thống nhất tên số ít/số nhiều.
- Nếu cần type tùy chỉnh, cập nhật tài liệu và cách lọc/báo cáo để mọi team hiểu giống nhau.

### 9.3 Quy tắc lifecycle

- Chốt tiêu chí cho mỗi lifecycle, nhất là điều kiện chuyển sang production và deprecated.
- Không dùng lifecycle làm health check, deployment status hoặc tiến độ sprint.
- Có owner chịu trách nhiệm cập nhật lifecycle khi quyết định vận hành thay đổi.
- Xác định quy trình review và migration trước khi đánh dấu deprecated.
- Nếu tổ chức bổ sung giá trị lifecycle, phải cập nhật tài liệu và các dashboard/policy phụ thuộc.

### 9.4 Kiểm tra chất lượng metadata

Một báo cáo chất lượng Catalog có thể theo dõi:

| Chỉ số | Cách hiểu |
|---|---|
| Owner coverage | Tỷ lệ entity cần ownership có owner hợp lệ |
| Unresolved owner refs | Số owner reference không phân giải |
| Type coverage | Tỷ lệ Component có type theo taxonomy |
| Lifecycle coverage | Tỷ lệ entity cần quản lý vòng đời có lifecycle |
| Deprecated without successor | Entity deprecated chưa có thông tin thay thế theo quy ước |
| Stale ownership | Owner không còn tồn tại hoặc không còn chịu trách nhiệm |

Các chỉ số cần tính trên tập entity phù hợp và có chính sách loại trừ rõ ràng. Không đánh giá mọi kind bằng cùng một tiêu chí nếu schema và nhu cầu quản trị khác nhau.

## 10. Cập nhật ownership, type và lifecycle an toàn

Ví dụ service chuyển từ nhóm Platform sang Payments Team và được đưa vào production:

Trước:

```yaml
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform-team
```

Sau:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Quy trình đề xuất:

1. Xác nhận Group mới tồn tại và có trách nhiệm tiếp nhận service.
2. Thống nhất phạm vi bàn giao: repository, dashboard, runbook, on-call, CI/CD, secret và dependency.
3. Cập nhật owner trong descriptor qua pull request có review.
4. Đánh giá điều kiện production theo tiêu chuẩn của tổ chức rồi mới đổi lifecycle.
5. Merge thay đổi và chờ Catalog processing.
6. Mở entity để xác nhận owner mới được phân giải và lifecycle hiển thị đúng.
7. Kiểm tra các automation/tích hợp dùng owner cũ; Catalog metadata đổi không tự chuyển quyền ở hệ thống khác.

Nếu đổi owner và lifecycle trong cùng một PR, phần review nên ghi rõ lý do cho từng thay đổi. Không đổi lifecycle chỉ vì service được chuyển team.

## 11. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Owner không có liên kết | Group/User chưa được nạp hoặc ref sai | Kiểm tra entity đích, kind, namespace và name |
| Owner hiển thị sai nhóm | Dùng nhầm entity ref hoặc dữ liệu Group cũ | Đối chiếu nguồn danh tính và descriptor |
| Thành viên không xuất hiện trong Group | User chưa được đồng bộ hoặc membership chưa cập nhật | Kiểm tra provider/Group membership |
| Component thiếu type | Descriptor không khai báo hoặc schema/policy không yêu cầu | Bổ sung type theo taxonomy tổ chức |
| Type không nhất quán | Các team dùng tên tự do gần nghĩa | Chuẩn hóa taxonomy và cập nhật descriptor |
| Lifecycle phản ánh sai thực tế | Nhầm lifecycle với health/deployment | Xác định lại tiêu chí vòng đời và nguồn runtime riêng |
| Giá trị lifecycle không được chấp nhận | Policy/schema nội bộ giới hạn tập giá trị | Kiểm tra schema và quy ước đang áp dụng |
| Thay đổi owner chưa hiện | Catalog chưa refresh hoặc processing lỗi | Kiểm tra source location và processing status |
| Entity chuyển owner nhưng quyền không đổi | Ownership không đồng bộ authorization tự động | Cập nhật permission/ACL ở hệ thống tương ứng |
| Entity deprecated nhưng vẫn được dùng | Consumer/dependency chưa migration | Lập kế hoạch retire và theo dõi consumer |

### 11.1 Quy trình kiểm tra

1. Mở entity page và đọc metadata/spec đã được Catalog xử lý.
2. Xác nhận `spec.owner` là entity reference hợp lệ.
3. Mở Group/User đích để kiểm tra entity và membership.
4. Xác minh `spec.type` và `spec.lifecycle` theo taxonomy/quy trình.
5. Nếu YAML đã đổi nhưng giao diện chưa đổi, kiểm tra location refresh và Catalog processing logs.
6. Nếu kỳ vọng quyền truy cập thay đổi, kiểm tra hệ thống permission/ACL riêng, không dừng ở Catalog.

## 12. Bài thực hành

### Nhiệm vụ

Khai báo một Component có owner, type và lifecycle phù hợp, sau đó chuyển giao ownership trong môi trường sandbox.

### Phần A — Tạo dữ liệu ban đầu

Tạo Group:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-team
spec:
  type: team
  children: []
```

Tạo Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notification-service
  title: Notification Service
  description: Service gửi thông báo cho người dùng
  tags:
    - backend
    - messaging
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform-team
```

Đăng ký hai descriptor theo quy trình Catalog của môi trường.

### Phần B — Xác minh

- Tìm `component:default/notification-service`.
- Kiểm tra type `service` và lifecycle `experimental`.
- Mở owner `group:default/platform-team`.
- Kiểm tra quan hệ ownership trên trang entity nếu portal có hiển thị.

### Phần C — Chuyển giao

Tạo hoặc chọn Group `payments-team` đã được đăng ký, sau đó cập nhật Component:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Chỉ thực hiện chuyển lifecycle sang production khi các tiêu chí production trong sandbox đã được đáp ứng. Đăng ký cập nhật và kiểm tra lại entity.

### Tiêu chí hoàn thành

- Owner reference trỏ tới Group có thật.
- Type được chọn theo taxonomy đã thống nhất.
- Lifecycle phản ánh đúng giai đoạn, không dùng để biểu diễn trạng thái runtime.
- Thay đổi ownership có review và có bằng chứng bàn giao.
- Có thể giải thích vì sao Catalog ownership không tự cấp quyền deploy.

### Câu hỏi tự kiểm tra

1. Khi nào nên chọn Group làm owner thay vì User?
2. Vì sao người tạo repository không nhất thiết là owner của Component?
3. Khác nhau giữa `kind`, `spec.type` và `metadata.tags`?
4. `production` có bảo đảm service đang healthy không?
5. Khi Group owner bị xóa hoặc đổi namespace, cần xử lý các Component tham chiếu thế nào?
6. Vì sao đổi owner trong Catalog chưa chắc làm thay đổi quyền trên Git hoặc Kubernetes?
7. Những tiêu chí nào nên được kiểm tra trước khi đổi lifecycle từ experimental sang production?

## 13. Tài liệu tham khảo

- [Software Catalog — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Software Catalog — System Model](https://backstage.io/docs/features/software-catalog/system-model/)
- [Software Catalog — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Software Catalog — Concepts and Entity References](https://backstage.io/docs/features/software-catalog/)

> **Lưu ý phiên bản:** schema, processor, identity provider và permission policy có thể được mở rộng bởi plugin hoặc cấu hình nội bộ. Kiểm tra tài liệu và quy ước của Backstage instance đang sử dụng. Bài này tập trung vào ý nghĩa và quản trị owner/type/lifecycle; chưa thực hiện vòng Content QA chuyên môn.

