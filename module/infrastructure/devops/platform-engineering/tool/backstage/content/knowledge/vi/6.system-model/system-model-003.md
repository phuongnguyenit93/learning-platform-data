# Mô hình hóa tài nguyên hạ tầng bằng Resource trong Backstage

## 1. Mục tiêu và bối cảnh

Một dịch vụ phần mềm thường phụ thuộc vào nhiều tài nguyên hạ tầng: cơ sở dữ liệu, object storage, hàng đợi sự kiện, cache, mạng riêng, cụm Kubernetes hoặc CDN. Khi các tài nguyên này chỉ được ghi trong Terraform, manifest triển khai hoặc tài liệu vận hành rời rạc, người phát triển khó trả lời nhanh các câu hỏi: dịch vụ đang dùng hạ tầng nào, ai chịu trách nhiệm, tài nguyên thuộc hệ thống nào và nếu một tài nguyên gặp sự cố thì những thành phần nào có thể bị ảnh hưởng?

Trong **Backstage Software Catalog**, entity kind **Resource** biểu diễn hạ tầng vật lý hoặc ảo mà một Component cần để vận hành. Đưa Resource vào cùng Catalog với Component, API và System giúp hình thành mô hình quan hệ để khám phá dấu chân hạ tầng và xây dựng công cụ vận hành. Đây là một phần của module `DEVOPS_BACKSTAGE`, hướng đến trải nghiệm tự phục vụ với metadata sở hữu, Software Templates, TechDocs, plugin DevOps và tích hợp hệ thống.

Sau bài học, bạn có thể:

1. Phân biệt Resource với Component, API và System.
2. Tạo Resource descriptor bằng `catalog-info.yaml` và khai báo đúng các trường bắt buộc.
3. Gắn owner, system, type và metadata phục vụ tra cứu hoặc liên kết công cụ hạ tầng.
4. Mô tả quan hệ `dependsOn` / `dependencyOf` giữa Component và Resource.
5. Xây dựng danh mục tài nguyên có quy ước tên, loại, owner và vòng đời cập nhật rõ ràng.
6. Xác định dữ liệu nào nên nằm trong Catalog, dữ liệu nào tiếp tục thuộc Terraform, cloud provider hoặc plugin vận hành.

## 2. Resource nằm ở đâu trong mô hình hệ thống?

Backstage mô hình hóa hệ sinh thái phần mềm bằng các entity có quan hệ với nhau:

| Entity | Đại diện cho | Ví dụ |
| --- | --- | --- |
| **Component** | Một đơn vị phần mềm được phát triển hoặc vận hành | `payment-api`, website, thư viện, data pipeline |
| **API** | Hợp đồng hoặc giao diện mà Component cung cấp/tiêu thụ | REST API, GraphQL schema, event contract |
| **Resource** | Hạ tầng vật lý hoặc ảo cần để Component hoạt động | PostgreSQL database, S3 bucket, Pub/Sub topic, CDN, Kubernetes cluster |
| **System** | Nhóm Component và Resource phối hợp để cung cấp một chức năng | `commerce`, `identity`, `observability` |
| **Domain** | Nhóm System theo ngữ cảnh nghiệp vụ | `payments`, `customer-experience` |

Resource giúp trả lời câu hỏi **“Phần mềm này cần hạ tầng nào để hoạt động?”**. Ví dụ, `payment-api` sử dụng một database để lưu giao dịch, một topic để phát sự kiện và một secret store để lấy thông tin xác thực. Những tài nguyên này có thể được mô hình hóa thành các Resource riêng và liên kết với Component.

Sơ đồ minh họa:

```mermaid
flowchart TD
    D["Domain: commerce-domain"] --> S["System: commerce"]
    S --> C["Component: payment-api"]
    S --> R1["Resource: payments-db"]
    S --> R2["Resource: payment-events"]
    S --> R3["Resource: private-network"]
    C -->|"dependsOn"| R1
    C -->|"dependsOn"| R2
    R1 -->|"dependsOn"| R3
```

Sơ đồ thể hiện các quan hệ logic trong Catalog. Nó không phải sơ đồ triển khai theo thời gian thực và không khẳng định mọi resource đều nằm trên cùng một hạ tầng vật lý.

### 2.1. Resource khác Component như thế nào?

`Component` là phần mềm mà nhóm xây dựng hoặc duy trì, ví dụ `payment-api`. `Resource` là hạ tầng mà phần mềm cần dùng, ví dụ database `payments-db`. Một database có thể phục vụ nhiều Component; vì vậy mô hình hóa nó thành entity riêng giúp các nhóm thấy được những thành phần cùng phụ thuộc vào một tài nguyên.

Không nên dùng Resource để mô tả mọi thứ xuất hiện trong cloud account. Hãy ưu tiên các tài nguyên có ý nghĩa vận hành hoặc kiến trúc đối với nhóm phát triển: tài nguyên có owner, có thể ảnh hưởng đến dịch vụ, cần theo dõi hoặc cần liên kết với runbook và công cụ quản trị. Các đối tượng tạm thời, chi tiết nội bộ quá nhỏ hoặc thay đổi liên tục có thể tiếp tục được quản lý trong hệ thống chuyên trách.

### 2.2. Resource khác System như thế nào?

`System` là ranh giới nhóm các Component và Resource cùng phối hợp để cung cấp một chức năng. `Resource` là một thành phần hạ tầng cụ thể trong ranh giới đó. Trường `spec.system` của Resource liên kết nó với entity System; quan hệ Catalog được biểu diễn bằng `partOf` và chiều ngược `hasPart`.

### 2.3. Resource không phải API

API mô tả hợp đồng giao tiếp giữa các thành phần, chẳng hạn REST endpoint hoặc schema sự kiện. Resource mô tả hạ tầng hỗ trợ hoạt động, chẳng hạn message broker hoặc database. Một dịch vụ có thể vừa `consumesApi` từ Component khác, vừa `dependsOn` Resource như database và queue.

## 3. Cấu trúc Resource entity

### 3.1. Envelope và các trường bắt buộc

Descriptor của Resource có cùng envelope cơ bản với các entity Catalog khác:

- `apiVersion`: phiên bản định dạng descriptor, thường dùng `backstage.io/v1alpha1`.
- `kind`: phải là `Resource`.
- `metadata`: định danh và thông tin mô tả entity.
- `spec`: các thuộc tính mô hình hóa Resource.

Trong Resource spec mặc định, các trường sau có ý nghĩa:

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `spec.type` | Có | Phân loại tài nguyên, ví dụ `database`, `s3-bucket`, `kubernetes-cluster` |
| `spec.owner` | Có | Entity reference của User hoặc Group chịu trách nhiệm cuối cùng |
| `spec.system` | Không | Entity reference đến System mà Resource thuộc về |
| `spec.dependsOn` | Không | Danh sách Component hoặc Resource mà Resource này cần |
| `spec.dependencyOf` | Không | Danh sách Component hoặc Resource cần Resource này |

Backstage không áp đặt một enum cố định cho `spec.type`. Tổ chức cần thống nhất bộ từ vựng để các nhóm khai báo nhất quán và plugin có thể lọc hoặc hiển thị theo loại. `spec.owner` là trường bắt buộc; owner nên trỏ đến entity Group hoặc User đã được đăng ký trong Catalog.

Resource mặc định **không có** các trường `spec.lifecycle`, `spec.environment` hay `spec.region` trong schema cốt lõi. Nếu cần biểu diễn môi trường, vùng cloud hoặc phân loại bổ sung, có thể thống nhất quy ước metadata labels/annotations hoặc mở rộng schema theo nhu cầu. Không tự thêm các trường `spec` tùy ý vào descriptor mà không có schema/plugin xử lý chúng.

### 3.2. Ví dụ Resource cho database

Giả sử hệ thống thương mại có database PostgreSQL dùng bởi dịch vụ thanh toán. File `catalog-info.yaml` của tài nguyên có thể như sau:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
  description: PostgreSQL database lưu dữ liệu giao dịch thanh toán
  tags:
    - postgresql
    - database
  labels:
    example.com/environment: production
    example.com/region: ap-southeast-1
  annotations:
    example.com/iac-repository: https://github.com/example-org/platform-infra
    example.com/terraform-workspace: production/payments
  links:
    - url: https://runbooks.example.com/payments/database
      title: Database runbook
      type: runbook
spec:
  type: database
  owner: group:default/payments-platform
  system: commerce
```

Giải thích:

- `metadata.name` là tên ổn định dùng để tham chiếu entity, ở đây là `payments-db`.
- `metadata.description` giải thích mục đích của tài nguyên.
- `metadata.tags` giúp người dùng tìm và nhận diện công nghệ.
- `metadata.labels` lưu nhãn theo quy ước của tổ chức; ví dụ này dùng môi trường và vùng cloud.
- `metadata.annotations` gắn thông tin để công cụ hoặc plugin có thể tra cứu repository hạ tầng và workspace Terraform.
- `metadata.links` cung cấp đường dẫn đến runbook.
- `spec.type` phân loại Resource là `database`.
- `spec.owner` trỏ đến nhóm `payments-platform`, là đầu mối chịu trách nhiệm tài nguyên.
- `spec.system` gắn Resource vào System `commerce`.

`payments-platform` và `commerce` phải là entity hợp lệ trong Catalog để các quan hệ owner/system được phân giải. Ví dụ chỉ minh họa metadata; URL, repository, tên nhóm và vùng cloud cần thay bằng giá trị thực của tổ chức.

Quan hệ `ownedBy` giúp người xem biết ai chịu trách nhiệm và liên hệ với nhóm nào khi cần hỗ trợ. Theo mô hình Catalog, owner là metadata phục vụ nhận diện trách nhiệm; nó **không tự cấp quyền** truy cập database, cloud console hoặc hệ thống runtime. Quyền thực tế vẫn do IAM, cloud policy và permission policy của từng hệ thống quyết định.

### 3.3. Ví dụ Resource cho object storage và message broker

Có thể dùng cùng cấu trúc để mô hình hóa các loại tài nguyên khác:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payment-receipts
  description: Object storage lưu biên nhận thanh toán
  tags: [object-storage, s3]
  labels:
    example.com/environment: production
spec:
  type: s3-bucket
  owner: group:default/payments-platform
  system: commerce
```

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payment-events
  description: Topic phát sự kiện trạng thái thanh toán
  tags: [messaging, events]
  labels:
    example.com/environment: production
spec:
  type: message-broker-topic
  owner: group:default/payments-platform
  system: commerce
```

`s3-bucket` và `message-broker-topic` là giá trị type do tổ chức lựa chọn. Backstage không tự tạo bucket hoặc topic khi đọc descriptor; những thao tác provision vẫn do Terraform, Pulumi, cloud API hoặc quy trình hạ tầng thực hiện.

## 4. Kết nối Resource với Component và System

### 4.1. Khai báo phụ thuộc từ Component

Một Component có thể khai báo các Resource nó cần thông qua `spec.dependsOn`. Ví dụ `payment-api` phụ thuộc database và topic sự kiện:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: API xử lý giao dịch thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: commerce
  dependsOn:
    - resource:default/payments-db
    - resource:default/payment-events
    - resource:default/payment-receipts
```

Entity reference có dạng `kind:namespace/name`. Khi bỏ qua namespace trong ví dụ đơn giản, Catalog thường sử dụng namespace `default`; viết đầy đủ như trên giúp descriptor dễ đọc và giảm nhầm lẫn khi tổ chức có nhiều namespace.

### 4.2. Quan hệ hai chiều

Từ `spec.dependsOn` của Component, Catalog tạo quan hệ `dependsOn` hướng từ Component đến Resource và quan hệ ngược `dependencyOf` khi truy vấn Resource. Nhờ vậy, từ trang `payments-db`, người dùng có thể lần ra các Component đang phụ thuộc vào database.

| Entity nguồn | Khai báo | Quan hệ được tạo |
| --- | --- | --- |
| `Component:payment-api` | `dependsOn: [resource:default/payments-db]` | Component `dependsOn` Resource |
| `Resource:payments-db` | Quan hệ ngược được Catalog suy ra | Resource `dependencyOf` Component |
| `Resource:payments-db` | `dependsOn: [resource:default/private-network]` | Resource phụ thuộc Resource khác |

Resource cũng có thể dùng `spec.dependsOn` để biểu diễn một tài nguyên cần tài nguyên hạ tầng khác, ví dụ database cần private network. Trường `spec.dependencyOf` có thể dùng khi nguồn khai báo muốn mô tả những Component/Resource đang cần chính Resource đó. Với mô hình thông thường, hãy khai báo quan hệ từ phía entity phụ thuộc và để Catalog tạo chiều ngược; tránh duy trì hai bản khai báo mâu thuẫn.

Ví dụ, bổ sung quan hệ phụ thuộc vào Resource `payments-db`:

```yaml
spec:
  type: database
  owner: group:default/payments-platform
  system: commerce
  dependsOn:
    - resource:default/private-network
```

Đây là phần `spec` của descriptor Resource; `private-network` phải được đăng ký trong Catalog và có owner/type hợp lệ.

### 4.3. Liên kết với System

Trường `spec.system` của Component và Resource giúp nhóm chúng vào cùng một System:

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce
  description: Hệ thống xử lý hoạt động thương mại
spec:
  owner: group:default/commerce-platform
```

Group `commerce-platform` phải tồn tại trong Catalog. Trong mô hình này, `payment-api`, `payments-db`, `payment-events` và `payment-receipts` đều thuộc System `commerce`. Trang System cho phép nhìn tổng quan phần mềm và hạ tầng cùng phục vụ một chức năng. Các Component vẫn có thể có owner riêng, còn System có owner chịu trách nhiệm ở cấp hệ thống.

## 5. Thiết kế taxonomy, tên và metadata cho Resource

### 5.1. Chuẩn hóa spec.type

Vì `spec.type` không bị giới hạn bởi enum cốt lõi, tổ chức cần định nghĩa từ vựng chung. Ví dụ:

| Nhóm | Type gợi ý | Ví dụ |
| --- | --- | --- |
| Cơ sở dữ liệu | `database`, `relational-database`, `document-database` | PostgreSQL, MongoDB |
| Lưu trữ | `s3-bucket`, `object-storage`, `file-storage` | S3 bucket, Blob container |
| Messaging | `message-broker-topic`, `message-broker-queue` | Kafka topic, Pub/Sub topic |
| Cache | `cache`, `distributed-cache` | Redis cluster |
| Mạng | `network`, `private-network`, `load-balancer` | VPC, subnet, load balancer |
| Compute | `kubernetes-cluster`, `compute-instance` | Cluster, VM |
| Edge | `cdn`, `dns-zone` | CDN distribution, DNS zone |
| Security | `secrets-store`, `key-management` | Secret manager, KMS key |

Không nên để mỗi nhóm tự nghĩ một tên cho cùng loại tài nguyên, ví dụ `postgres`, `postgres-db`, `database-postgres` và `rdbms` cùng xuất hiện mà không có quy ước. Type ổn định giúp lọc Catalog, thống kê tài nguyên và phát triển plugin nhất quán.

### 5.2. Chọn tên entity ổn định

Tên Resource nên phản ánh mục đích nghiệp vụ hoặc chức năng, chẳng hạn `payments-db`, `payment-events` hoặc `customer-profile-storage`. Tránh đưa thông tin thường xuyên thay đổi như IP, hostname tạm thời hoặc instance ID vào tên nếu điều đó làm entity phải đổi tên liên tục.

Nếu tổ chức cần phân biệt tài nguyên theo môi trường, có thể:

- Dùng `metadata.labels` với quy ước như `example.com/environment: production`.
- Dùng namespace riêng nếu tổ chức thật sự cần phân vùng entity theo namespace của Catalog.
- Dùng tên entity có hậu tố môi trường khi đó là một phần của danh tính tài nguyên và cách tham chiếu cần rõ ràng.

Không dùng `metadata.namespace` như một trường thay thế tùy tiện cho cloud region hoặc environment; namespace của Catalog là một phần của entity reference.

### 5.3. Metadata, labels và annotations

Các trường metadata phục vụ mục đích khác nhau:

- `description`: mô tả bằng ngôn ngữ con người.
- `tags`: từ khóa tìm kiếm, ví dụ `postgresql`, `production`, `critical`.
- `labels`: nhãn có cấu trúc để phân loại, lọc hoặc dùng trong công cụ nội bộ.
- `annotations`: cặp key/value để tích hợp plugin hoặc trỏ tới hệ thống ngoài, ví dụ mã định danh Terraform workspace.
- `links`: URL để người dùng mở dashboard, runbook hoặc trang quản trị.

Nên đặt key label/annotation theo namespace của tổ chức, chẳng hạn `platform.example.com/iac-repository`, để tránh xung đột với key do Backstage hoặc plugin định nghĩa. Chỉ lưu metadata cần cho khám phá hoặc tích hợp; không ghi mật khẩu, access token, private key hay thông tin xác thực vào descriptor.

## 6. Resource trong vòng đời hạ tầng

### 6.1. Catalog mô tả; công cụ hạ tầng thực thi

Resource entity là mô hình metadata về hạ tầng có ý nghĩa đối với phần mềm. Nó không thay thế công cụ provisioning hoặc hệ thống cloud:

| Công việc | Hệ thống phù hợp |
| --- | --- |
| Khai báo, tạo và thay đổi hạ tầng | Terraform, Pulumi, CloudFormation hoặc API của nhà cung cấp |
| Lưu trạng thái provisioning và drift | Terraform state, hệ thống quản lý hạ tầng |
| Mô tả tài nguyên, owner và quan hệ với phần mềm | Backstage Resource trong Software Catalog |
| Hiển thị metric, trạng thái runtime và sự kiện triển khai | Monitoring, cloud API và plugin Backstage tương ứng |
| Hướng dẫn xử lý sự cố | TechDocs, runbook và hệ thống quản lý sự cố |

Backstage Catalog xây dựng graph từ descriptor và quan hệ. Nó phù hợp để hiểu hệ sinh thái, khám phá owner và phụ thuộc; không nên coi Catalog là nguồn chân lý duy nhất cho trạng thái runtime thay đổi liên tục. Có thể dùng annotation để plugin kết nối Resource với công cụ bên ngoài và hiển thị trạng thái mới nhất.

### 6.2. Luồng quản lý điển hình

1. Platform team hoặc nhóm sở hữu xác định tài nguyên có ý nghĩa vận hành cần đưa vào Catalog.
2. Nhóm khai báo Resource trong `catalog-info.yaml`, chỉ định type, owner, system và metadata cần thiết.
3. Đăng ký descriptor vào Catalog qua Location, provider hoặc quy trình nhập entity đã cấu hình.
4. Component khai báo `spec.dependsOn` đến Resource mà nó sử dụng.
5. Catalog xử lý descriptor và tạo quan hệ để người dùng điều hướng giữa Component, Resource, System và owner.
6. Plugin hoặc liên kết mở rộng đưa người dùng đến IaC repository, cloud console, monitoring hoặc runbook.
7. Khi tài nguyên đổi owner, hệ thống hoặc trạng thái quản lý, nhóm cập nhật metadata nguồn và để Catalog đồng bộ lại.
8. Khi tài nguyên bị ngừng sử dụng, nhóm gỡ quan hệ khỏi Component, xác nhận không còn phụ thuộc, rồi loại Resource khỏi nguồn đăng ký theo quy trình quản lý tài sản.

Descriptor nên được quản lý như mã nguồn: thay đổi qua pull request, có review của owner, và lưu trong repository phù hợp. Nếu một provider tự động phát hiện tài nguyên, cần quyết định rõ metadata nào do provider quản lý và metadata nào do nhóm phần mềm duy trì để tránh ghi đè lẫn nhau.

### 6.3. Kết nối công cụ DevOps

Annotations và links giúp gắn Resource với hệ thống chuyên trách. Ví dụ:

```yaml
metadata:
  annotations:
    platform.example.com/iac-repository: https://github.com/example-org/platform-infra
    platform.example.com/terraform-workspace: production/payments
    platform.example.com/monitoring-dashboard: https://monitoring.example.com/d/payments-db
  links:
    - url: https://console.example.com/database/payments-db
      title: Cloud database console
      type: admin-dashboard
```

Đây là key tùy biến do tổ chức đặt ra; Backstage không tự hiểu các key này nếu chưa có plugin hoặc code đọc chúng. Plugin có thể lấy annotation để gọi API ngoài, xác thực bằng backend credentials và hiển thị metric hoặc trạng thái. Không nhúng token hay credential vào annotation URL.

## 7. Quy trình thực hành: mô hình hóa hạ tầng của payment-api

Giả sử dịch vụ thanh toán sử dụng PostgreSQL, topic sự kiện và S3 bucket. Mục tiêu là tạo graph để người vận hành nhìn được cả phần mềm lẫn tài nguyên liên quan.

**Bước 1 — Xác định các entity.** Cần có Group `payments-platform`, Group `payments-team`, System `commerce`, Component `payment-api` và ba Resource `payments-db`, `payment-events`, `payment-receipts`. Các entity Group/System phải được Catalog nhận diện trước hoặc trong cùng quá trình nhập.

**Bước 2 — Khai báo từng Resource.** Mỗi Resource có descriptor riêng hoặc được đặt trong nguồn descriptor mà Catalog hỗ trợ. Bảo đảm `spec.type` và `spec.owner` có giá trị hợp lệ; dùng `spec.system` để liên kết System.

**Bước 3 — Khai báo Component.** Trong descriptor `payment-api`, thêm danh sách `spec.dependsOn` chứa đầy đủ entity reference của ba Resource.

**Bước 4 — Đưa descriptor vào Catalog.** Đăng ký location/repository hoặc dùng provider đã cấu hình. Theo dõi trạng thái xử lý entity để phát hiện YAML lỗi, owner/system không tồn tại hoặc tham chiếu sai.

**Bước 5 — Kiểm tra quan hệ.** Mở trang Catalog của `payment-api` và xác nhận các Resource xuất hiện trong quan hệ phụ thuộc. Mở `payments-db` và kiểm tra quan hệ ngược `dependencyOf` đến Component.

**Bước 6 — Bổ sung liên kết vận hành.** Thêm link runbook, annotation tới repository IaC và dashboard monitoring. Nếu cần dữ liệu live, cấu hình plugin phù hợp để truy vấn nguồn ngoài.

Kết quả mong đợi: thành viên nhóm có thể từ `payment-api` tìm ra database, queue, bucket, đội sở hữu và runbook liên quan; từ Resource có thể truy ngược các Component bị ảnh hưởng khi tài nguyên gặp vấn đề.

## 8. Kiểm tra chất lượng mô hình và lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Resource không xuất hiện trong Catalog | Descriptor chưa được đăng ký, provider không thu thập hoặc file YAML lỗi | Kiểm tra Location/provider và processing status |
| Catalog báo thiếu `spec.owner` | Resource không khai báo owner | Thêm entity reference đến Group/User hợp lệ |
| Resource có owner nhưng không hiện quan hệ owner | Group/User tham chiếu chưa tồn tại hoặc sai namespace/name | Kiểm tra entity reference và nguồn đăng ký Group/User |
| Resource không thuộc System mong muốn | `spec.system` thiếu hoặc tham chiếu sai | Khai báo đúng System entity reference |
| Component không hiện Resource trong dependencies | `spec.dependsOn` sai kind, namespace hoặc name | Dùng `resource:default/<name>` và xác nhận Resource đã được đăng ký |
| Mọi nhóm dùng type khác nhau cho cùng tài nguyên | Chưa có taxonomy chung | Ban hành từ điển `spec.type`, chuẩn hóa qua review |
| Plugin không tìm được dashboard hoặc IaC workspace | Annotation key không khớp quy ước plugin | Kiểm tra key, URL, quyền backend và API ngoài |
| Dashboard có dữ liệu cũ | Descriptor tĩnh bị hiểu nhầm là nguồn trạng thái runtime | Lấy trạng thái mới qua plugin/API của hệ thống vận hành |
| Metadata chứa credential | Dùng Catalog như kho bí mật | Xóa secret khỏi descriptor, xử lý rotation và dùng secret manager |
| Resource cũ vẫn được tham chiếu sau khi ngừng | Chưa cập nhật dependency và nguồn descriptor | Gỡ quan hệ, kiểm tra tác động rồi loại entity theo quy trình |

### Checklist review Resource

- [ ] `apiVersion` và `kind: Resource` đúng định dạng.
- [ ] `metadata.name` ổn định, dễ hiểu và không trùng trong namespace.
- [ ] `spec.type` thuộc taxonomy đã thống nhất.
- [ ] `spec.owner` trỏ đến Group/User tồn tại.
- [ ] `spec.system` (nếu có) trỏ đến System tồn tại.
- [ ] `spec.dependsOn` / `spec.dependencyOf` dùng đúng entity reference.
- [ ] Labels và annotations dùng namespace riêng, có ý nghĩa rõ ràng.
- [ ] Link runbook/dashboard/IaC không chứa credential.
- [ ] Component phụ thuộc đã khai báo Resource tương ứng.
- [ ] Có quy trình cập nhật và ngừng quản lý Resource.

## 9. Bài tập củng cố

Một nhóm platform vận hành `customer-api`, phụ thuộc vào Redis cache, PostgreSQL database và Kubernetes cluster. Hãy:

1. Chọn `spec.type` nhất quán cho ba Resource.
2. Tạo ba descriptor Resource với owner `group:default/customer-platform` và System `customer-experience`.
3. Viết phần `spec.dependsOn` trong Component `customer-api`.
4. Thêm metadata label để phân biệt môi trường staging/production.
5. Thêm annotation trỏ đến repository IaC và link đến runbook.
6. Vẽ graph cho thấy Component, Resource, System và owner liên hệ với nhau.
7. Giải thích vì sao trạng thái CPU/memory của Kubernetes cluster cần lấy từ plugin hoặc API runtime thay vì hard-code trong `catalog-info.yaml`.

**Tiêu chí đạt:** descriptor có đúng các trường bắt buộc, tham chiếu entity hợp lệ, quan hệ phụ thuộc có hướng rõ ràng, type nhất quán và phân biệt được metadata Catalog với trạng thái hạ tầng trực tiếp.

## Tài liệu tham khảo chính thức

- [Backstage – System Model](https://backstage.io/docs/features/software-catalog/system-model/)
- [Backstage – Descriptor Format: Kind Resource](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Well-known Relations between Catalog Entities](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage – Creating the Catalog Graph](https://backstage.io/docs/features/software-catalog/creating-the-catalog-graph/)
- [Backstage – Catalog Model Layers and Relations](https://backstage.io/docs/features/software-catalog/catalog-model-layers/)
