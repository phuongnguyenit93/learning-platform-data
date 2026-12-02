# Tổ chức các Component vào System và Domain trong Backstage Software Catalog

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage được dùng để xây dựng cổng thông tin lập trình viên, kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ. Khi Catalog đã có nhiều Component, API, Resource và Group, người dùng cần hiểu các thành phần đó thuộc năng lực nghiệp vụ nào và phối hợp với nhau ra sao. Hai loại entity **Domain** và **System** giúp tổ chức bức tranh này.

Bài học thuộc chương **Mô hình hệ thống**, tập trung vào cách tổ chức Component vào System và Domain. Sau bài này, người học có thể:

- Phân biệt Domain, System, Component, API, Resource và Group.
- Thiết kế ranh giới Domain theo năng lực nghiệp vụ.
- Gom các Component liên quan vào System và biểu diễn quan hệ giữa chúng.
- Khai báo entity descriptor và entity reference phù hợp.
- Kiểm tra quan hệ, ownership và cách Catalog hiển thị mô hình hệ thống.

## 2. Vì sao cần mô hình Domain và System?

Khi một tổ chức chỉ có vài dịch vụ, danh sách Component có thể đủ để tìm kiếm. Khi có hàng trăm dịch vụ, người dùng thường cần trả lời các câu hỏi ở cấp cao hơn:

- Những dịch vụ nào cùng phục vụ năng lực thương mại điện tử?
- Hệ thống nào cung cấp trải nghiệm đăng nhập và quản lý danh tính?
- Component nào thuộc một sản phẩm hoặc nền tảng?
- Một System phụ thuộc vào API hay Resource nào?
- Nhóm nào chịu trách nhiệm cho từng Domain và System?
- Khi thay đổi một API hoặc database, những hệ thống nào có thể bị ảnh hưởng?

Nếu chỉ gắn tags hoặc labels như `commerce`, `identity`, `payments`, các giá trị đó giúp lọc và tìm kiếm nhưng không biểu diễn đầy đủ quan hệ giữa các entity. **Domain và System là entity có định danh và quan hệ trong Catalog**, giúp mô hình hóa cấu trúc nghiệp vụ và cấu trúc hệ thống một cách rõ ràng.

## 3. Phân biệt Domain, System và các entity liên quan

### Domain: phạm vi năng lực nghiệp vụ

**Domain** đại diện cho một lĩnh vực nghiệp vụ hoặc năng lực lớn mà tổ chức quan tâm, ví dụ Commerce, Identity, Customer Experience hoặc Developer Platform. Domain giúp các nhóm hiểu dịch vụ thuộc phạm vi nghiệp vụ nào và ai chịu trách nhiệm cho phạm vi đó.

Domain thường có owner là một Group. Một Domain có thể bao gồm nhiều System. Domain không nhất thiết tương ứng một team, một repository hay một ứng dụng triển khai.

### System: nhóm các thành phần phối hợp

**System** là một tập hợp các entity phần mềm liên quan cùng phục vụ một sản phẩm hoặc năng lực. Ví dụ, Commerce Platform có thể gồm Orders API, Payments API, Invoice Worker, Orders Database và các API contract liên quan.

System thường thuộc một Domain và có owner riêng. Owner của System chịu trách nhiệm ở cấp hệ thống; owner của từng Component có thể là các team chuyên môn khác nhau.

### Component: đơn vị phần mềm

**Component** mô tả một đơn vị phần mềm có thể phát triển, sở hữu và vận hành, ví dụ backend service, website, worker hoặc thư viện. Component có thể được gắn vào System bằng `spec.system`.

### API và Resource

- **API** mô tả hợp đồng giao tiếp mà một thành phần cung cấp hoặc tiêu thụ, ví dụ REST API, GraphQL API hoặc event contract.
- **Resource** mô tả tài nguyên hạ tầng mà phần mềm sử dụng, ví dụ database, message queue, object storage hoặc cluster.

API và Resource có thể được mô hình hóa như entity riêng để người dùng thấy mối quan hệ và phụ thuộc. Cách liên kết cụ thể cần tuân theo schema của từng kind và phiên bản Catalog.

### Group: nhóm sở hữu

**Group** đại diện cho nhóm người trong tổ chức, chẳng hạn Payments Team hoặc Platform Team. Group thường là đích của `spec.owner`. Group thể hiện trách nhiệm tổ chức, còn Domain và System thể hiện phạm vi nghiệp vụ/hệ thống.

| Entity | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Domain | Tổ chức đang phục vụ lĩnh vực nghiệp vụ nào? | `commerce` |
| System | Những thành phần nào cùng tạo nên một năng lực/sản phẩm? | `commerce-platform` |
| Component | Đơn vị phần mềm cụ thể nào đang được phát triển/vận hành? | `orders-api` |
| API | Hợp đồng giao tiếp nào được cung cấp? | `orders-http-api` |
| Resource | Tài nguyên nào được sử dụng hoặc phụ thuộc? | `orders-db` |
| Group | Nhóm nào chịu trách nhiệm? | `orders-team` |

## 4. Bức tranh quan hệ tổng thể

Một mô hình đơn giản có thể biểu diễn như sau:

~~~mermaid
flowchart TD
  D["Domain: commerce"]
  S["System: commerce-platform"]
  C1["Component: orders-api"]
  C2["Component: payments-api"]
  C3["Component: invoice-worker"]
  A["API: orders-http-api"]
  R["Resource: orders-db"]
  G1["Group: commerce-team"]
  G2["Group: orders-team"]
  G3["Group: payments-team"]
  D -->|"System thuộc Domain"| S
  S -->|"bao gồm"| C1
  S -->|"bao gồm"| C2
  S -->|"bao gồm"| C3
  C1 -->|"provides API"| A
  C1 -->|"depends on"| R
  D -.->|"owner"| G1
  C1 -.->|"owner"| G2
  C2 -.->|"owner"| G3
~~~

Sơ đồ cho thấy hai loại thông tin khác nhau:

- **Cấu trúc nghiệp vụ/hệ thống:** Domain nhóm các System; System nhóm các thành phần liên quan.
- **Trách nhiệm:** Domain, System và Component có thể có owner riêng, thường là Group.

Không nên suy luận rằng mọi Component trong một System phải do cùng một Group sở hữu. System có thể có owner ở cấp điều phối, trong khi từng Component được giao cho team chuyên trách.

## 5. Thiết kế ranh giới Domain

Ranh giới Domain nên phản ánh năng lực nghiệp vụ ổn định, không nên được đặt chỉ theo cấu trúc repository hoặc tên phòng ban tạm thời.

Ví dụ một tổ chức thương mại có thể xác định:

| Domain | Phạm vi | System ví dụ |
| --- | --- | --- |
| `commerce` | Đặt hàng, thanh toán, giỏ hàng, hóa đơn | Commerce Platform, Checkout |
| `identity` | Đăng nhập, xác thực, phân quyền, hồ sơ danh tính | Identity Platform, Access Management |
| `customer-experience` | Website, mobile app, thông báo và trải nghiệm khách hàng | Customer Portal, Notification Experience |
| `developer-platform` | Công cụ và dịch vụ hỗ trợ đội ngũ phát triển | Backstage Portal, CI Platform |

### Tiêu chí xác định Domain

1. **Có năng lực nghiệp vụ rõ:** người dùng hiểu Domain chịu trách nhiệm về điều gì.
2. **Có ranh giới tương đối ổn định:** Domain không thay đổi chỉ vì một team được đổi tên.
3. **Có người chịu trách nhiệm:** chỉ định Domain owner có thẩm quyền điều phối và quản trị.
4. **Có thể chứa nhiều System:** Domain không quá nhỏ tới mức mỗi Component trở thành một Domain.
5. **Không chồng lấn tùy tiện:** nếu một năng lực nằm giữa hai Domain, cần xác định Domain sở hữu chính và mô hình quan hệ phù hợp.

Domain không phải là nhãn phân loại tùy ý. Khi đã tạo Domain entity, hãy dùng các quan hệ theo mô hình Catalog để liên kết System; không tạo thêm label `domain` chứa tên Domain làm bản sao không đồng bộ.

## 6. Thiết kế ranh giới System

System nhóm các Component, API và Resource có liên quan để cung cấp một năng lực hoặc sản phẩm. Ranh giới System nên đủ rõ để người dùng hiểu hệ thống làm gì, nhưng không nên quá rộng đến mức toàn bộ tổ chức chỉ có một System.

Ví dụ:

- **Commerce Platform** có thể bao gồm Orders API, Payments API, Invoice Worker và tài nguyên dữ liệu liên quan.
- **Identity Platform** có thể bao gồm Authentication Service, User Profile Service và các API xác thực.
- **Backstage Portal** có thể bao gồm frontend portal, backend portal và các plugin nội bộ của developer portal.

### Tiêu chí xác định System

- Các thành phần phối hợp để cung cấp một sản phẩm/năng lực có thể mô tả được.
- Có một phạm vi vận hành hoặc trách nhiệm cấp hệ thống đủ rõ.
- Có owner cấp System, ngay cả khi các Component thuộc các team khác nhau.
- Có thể chỉ ra các API, Resource và dependency quan trọng.
- Có ranh giới hữu ích cho việc khám phá, lập kế hoạch thay đổi và phân tích tác động.

Không đồng nhất System trong Catalog với một tiến trình, một Kubernetes cluster, một namespace triển khai hoặc một repository. Một System có thể được triển khai trên nhiều cluster, dùng nhiều repository và chứa nhiều dịch vụ độc lập.

## 7. Khai báo Domain entity

Một Domain descriptor dùng `kind: Domain`. Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  namespace: default
  title: Commerce
  description: Năng lực nghiệp vụ về đơn hàng, thanh toán và giao dịch thương mại
spec:
  owner: group:default/commerce-leadership
~~~

Giải thích:

- `kind: Domain` xác định loại entity.
- `metadata.name` là định danh của Domain trong namespace.
- `title` và `description` giúp người dùng hiểu phạm vi.
- `spec.owner` trỏ tới Group chịu trách nhiệm cho Domain.

Nếu bỏ `metadata.namespace`, Catalog sử dụng namespace mặc định `default`. Ví dụ trên khai báo tường minh để người đọc thấy entity reference đầy đủ:

~~~text
domain:default/commerce
~~~

Không đặt tên Domain theo email, tên cá nhân hoặc tên team tạm thời. Nếu người phụ trách thay đổi, chỉ cần chuyển owner theo quy trình mà không phải đổi định danh Domain.

## 8. Khai báo System và liên kết với Domain

System descriptor dùng `kind: System`. Trường `spec.domain` liên kết System với Domain:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce-platform
  namespace: default
  title: Commerce Platform
  description: Nền tảng cung cấp năng lực đặt hàng và thanh toán
spec:
  owner: group:default/commerce-platform-team
  domain: domain:default/commerce
~~~

Entity reference của System:

~~~text
system:default/commerce-platform
~~~

Trong ví dụ, Domain owner là `commerce-leadership`, còn System owner là `commerce-platform-team`. Hai Group có thể khác nhau vì trách nhiệm quản trị Domain và vận hành System khác nhau.

Một Domain có thể liên kết tới nhiều System. Mỗi System được gắn vào Domain phù hợp thông qua `spec.domain`. Nếu một System phục vụ nhiều Domain, hãy xác định Domain sở hữu chính và thể hiện các quan hệ cộng tác bằng mô hình entity phù hợp; tránh tạo nhiều bản sao System chỉ để xuất hiện trong nhiều Domain.

## 9. Gắn Component vào System

Với Component, trường `spec.system` tham chiếu System mà Component thuộc về:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  namespace: default
  title: Orders API
  description: API tiếp nhận và quản lý vòng đời đơn hàng
spec:
  type: service
  lifecycle: production
  owner: group:default/orders-team
  system: system:default/commerce-platform
~~~

Entity reference của Component là:

~~~text
component:default/orders-api
~~~

Một Component có thể có owner khác với owner của System. Đây là điều bình thường trong mô hình tổ chức có nhiều team cùng đóng góp vào một sản phẩm.

Ví dụ một Component khác trong cùng System:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-worker
  namespace: default
spec:
  type: worker
  lifecycle: production
  owner: group:default/billing-team
  system: system:default/commerce-platform
~~~

Hai Component cùng thuộc Commerce Platform nhưng có owner riêng. Catalog có thể trình bày chúng trong cùng phạm vi System và vẫn giữ được thông tin trách nhiệm của từng thành phần.

## 10. Liên kết API, Resource và dependency

System model trở nên hữu ích hơn khi không chỉ gom Component mà còn biểu diễn hợp đồng và phụ thuộc.

### API được Component cung cấp hoặc tiêu thụ

Component có thể mô tả API mà nó cung cấp bằng `spec.providesApis`, hoặc API mà nó tiêu thụ bằng `spec.consumesApis`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
spec:
  type: service
  lifecycle: production
  owner: group:default/orders-team
  system: system:default/commerce-platform
  providesApis:
    - orders-http-api
~~~

API entity có thể được khai báo riêng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: orders-http-api
  namespace: default
  title: Orders HTTP API
  description: Hợp đồng HTTP cho nghiệp vụ quản lý đơn hàng
spec:
  type: openapi
  lifecycle: production
  owner: group:default/orders-team
  definition: |
    openapi: 3.0.0
    info:
      title: Orders API
      version: 1.0.0
    paths: {}
~~~

Phần `definition` ở ví dụ chỉ là khung minh họa. Trong dự án thật, thay bằng OpenAPI document đầy đủ và hợp lệ; không dùng `paths: {}` làm hợp đồng production.

### Resource và dependency

Một Resource có thể mô tả database mà Component phụ thuộc:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: orders-db
  namespace: default
  title: Orders Database
  description: Cơ sở dữ liệu lưu trữ đơn hàng
spec:
  type: database
  owner: group:default/data-platform-team
  system: system:default/commerce-platform
~~~

Component tham chiếu Resource qua `spec.dependsOn`:

~~~yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/orders-team
  system: system:default/commerce-platform
  dependsOn:
    - resource:default/orders-db
~~~

Catalog có thể tạo quan hệ ngược tương ứng để thể hiện entity nào phụ thuộc vào Resource. Hãy kiểm tra entity reference và schema của từng kind trong phiên bản Backstage đang sử dụng.

## 11. Mô hình ví dụ cho DEVOPS_BACKSTAGE

Developer Platform có thể là một Domain hoặc một System tùy quy mô tổ chức. Giả sử tổ chức có Domain `developer-platform`, bên trong có System `backstage-portal` và System `ci-platform`.

~~~mermaid
flowchart TD
  D["Domain: developer-platform"]
  S1["System: backstage-portal"]
  S2["System: ci-platform"]
  FE["Component: backstage-frontend"]
  BE["Component: backstage-backend"]
  CAT["Component: catalog-plugin"]
  CI["Component: build-orchestrator"]
  D --> S1
  D --> S2
  S1 --> FE
  S1 --> BE
  BE --> CAT
  S2 --> CI
~~~

Một System `backstage-portal` có thể chứa frontend app, backend app và các plugin nội bộ như Catalog extension, Software Templates action hoặc TechDocs integration. Tùy cách nhóm quản lý, plugin có thể được mô hình hóa thành Component riêng hoặc chỉ là package nằm trong Component lớn hơn. Hãy chọn mức chi tiết phục vụ ownership và khám phá; không nhất thiết mỗi package npm là một entity.

Ví dụ descriptor cho Backstage backend:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: backstage-backend
  namespace: default
  title: Backstage Backend
  description: Backend phục vụ API và tích hợp cho developer portal
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-engineering
  system: system:default/backstage-portal
~~~

Để mô hình nhất quán, Domain, System, Group và các Component tham chiếu cần được đăng ký vào Catalog. Các entity reference phải dùng đúng kind, namespace và name.

## 12. Entity reference và các lỗi thường gặp

Entity reference đầy đủ có dạng:

~~~text
<kind>:<namespace>/<name>
~~~

Ví dụ:

| Reference | Ý nghĩa |
| --- | --- |
| `domain:default/commerce` | Domain Commerce trong namespace default |
| `system:default/commerce-platform` | System Commerce Platform |
| `component:default/orders-api` | Component Orders API |
| `group:default/orders-team` | Group Orders Team |
| `resource:default/orders-db` | Resource Orders Database |
| `api:default/orders-http-api` | API Orders HTTP |

Một số lỗi thường gặp:

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng Domain để đại diện cho team | Ranh giới nghiệp vụ bị trộn với cơ cấu tổ chức | Tạo Group cho team và dùng `spec.owner` |
| Tạo một Domain cho mỗi Component | Taxonomy quá vụn, khó điều hướng | Nhóm theo năng lực nghiệp vụ ổn định |
| Đưa mọi Component vào một System duy nhất | System không còn ý nghĩa khám phá | Chia theo sản phẩm/năng lực có ranh giới rõ |
| Ghi `spec.domain` trên Component thay vì liên kết System | Quan hệ không theo mô hình chuẩn của System | Liên kết Domain với System; Component tham chiếu System |
| Đưa tên System vào label | Quan hệ không được Catalog quản lý như entity reference | Dùng `spec.system` theo schema kind |
| Ghi owner bằng tên tự do | Không resolve được Group/User | Dùng entity reference như `group:default/orders-team` |
| Namespace không thống nhất | Reference trỏ sai entity hoặc không tìm thấy | Chuẩn hóa namespace và kiểm tra reference |
| Tạo nhiều bản sao System cho nhiều nhóm | Catalog trùng lặp và ownership khó hiểu | Giữ một System, xác định owner và quan hệ cộng tác |
| Cho rằng System là Kubernetes namespace | Nhầm mô hình nghiệp vụ với triển khai hạ tầng | Mô hình hóa cluster/namespace thành Resource hoặc metadata phù hợp |

### Domain, System, Group và namespace không thay thế nhau

| Khái niệm | Vai trò |
| --- | --- |
| Domain | Phân nhóm theo năng lực nghiệp vụ |
| System | Gom entity phần mềm phối hợp trong một năng lực/sản phẩm |
| Group | Tổ chức và trách nhiệm của con người |
| Namespace | Phạm vi tên để định danh entity trong Catalog |
| Kubernetes namespace | Phân vùng workload trong cluster |

Đặc biệt, Catalog namespace **không phải cơ chế phân quyền**. Nếu cần giới hạn ai xem hoặc sửa entity, hãy thiết kế quyền ở lớp permission phù hợp; không dựa vào Domain, System hay namespace để bảo vệ dữ liệu.

## 13. Đăng ký entity và xác minh mô hình trong Catalog

Tạo các file YAML mới chỉ là bước đầu. Catalog backend phải biết các location chứa descriptor và ingest được các entity.

Quy trình triển khai:

1. Tạo descriptor cho Domain, System, Group và các Component/API/Resource liên quan.
2. Đặt descriptor trong repository theo convention của tổ chức.
3. Đăng ký location qua quy trình import, cấu hình location hoặc provider phù hợp.
4. Kiểm tra Catalog backend xử lý thành công từng entity.
5. Mở trang Domain và System để xem các entity liên quan.
6. Kiểm tra owner, quan hệ và các reference có được resolve không.
7. Sửa descriptor hoặc nguồn dữ liệu nếu có entity orphan, relation thiếu hoặc duplicate.

Không đăng ký nhiều location độc lập cùng sở hữu một entity nếu không có chủ đích rõ ràng. Hãy xác định nguồn nào là nguồn sự thật cho từng descriptor và ai có quyền thay đổi.

### Checklist xác minh

- Domain xuất hiện với title, description và owner đúng.
- System hiển thị trong Domain phù hợp.
- Component xuất hiện trong System đã khai báo.
- Component owner resolve thành Group hoặc User hợp lệ.
- API được liên kết với Component cung cấp/tiêu thụ.
- Resource và dependency hiển thị đúng chiều.
- Không có entity reference sai namespace hoặc sai kind.
- Không có bản sao entity hoặc entity orphan ngoài dự kiến.

## 14. Quản trị mô hình khi tổ chức thay đổi

Domain và System phản ánh kiến trúc nghiệp vụ nên cần được duy trì như tài sản sống.

### Khi một Component chuyển System

Ví dụ Orders API được tách khỏi Commerce Platform và chuyển sang Order Management System:

1. Tạo và đăng ký System mới.
2. Kiểm tra Domain và owner của System mới.
3. Cập nhật `spec.system` của Component.
4. Kiểm tra các dependency, API và Resource liên quan.
5. Cập nhật tài liệu và thông báo cho owner của các System phụ thuộc.
6. Chỉ ngừng System cũ khi không còn entity nào tham chiếu và owner xác nhận.

### Khi hai System được hợp nhất

- Chọn System đích và owner chịu trách nhiệm.
- Chuyển Component/Resource/API theo kế hoạch.
- Cập nhật reference và dependency.
- Đánh dấu System cũ deprecated hoặc loại bỏ theo quy trình Catalog sau khi không còn tham chiếu.
- Lưu lại quyết định kiến trúc trong TechDocs hoặc hồ sơ thay đổi.

### Khi Domain thay đổi

Thay đổi Domain ảnh hưởng tới nhiều System và cách tổ chức Catalog. Cần có người phê duyệt ở cấp Domain/Architecture, đánh giá tác động và cập nhật các System reference. Không đổi Domain chỉ để phản ánh thay đổi tên phòng ban nếu năng lực nghiệp vụ không thay đổi.

## 15. Bài tập thực hành

**Tình huống:** Công ty có ba năng lực nghiệp vụ:

- Commerce: đặt hàng, thanh toán, hóa đơn.
- Identity: đăng nhập, quản lý tài khoản, phân quyền.
- Developer Platform: Backstage, CI/CD và tài liệu kỹ thuật.

**Yêu cầu:**

1. Tạo ba Domain tương ứng và chỉ định Group owner.
2. Trong Commerce, tạo System `commerce-platform` với Orders API, Payments API và Invoice Worker.
3. Trong Identity, tạo System `identity-platform` với Authentication Service và User Profile Service.
4. Trong Developer Platform, tạo System `backstage-portal` và System `ci-platform`.
5. Gắn từng Component vào System phù hợp bằng `spec.system`.
6. Mô hình hóa ít nhất một API được cung cấp và một Resource mà Component phụ thuộc.
7. Kiểm tra các entity reference, owner và relation sau khi Catalog ingest.
8. Viết một tình huống chuyển Component từ System này sang System khác và mô tả các bước cập nhật.

**Tiêu chí hoàn thành:** Người dùng có thể mở Domain để khám phá các System liên quan, mở System để thấy các Component, và từ Component truy ra owner, API, Resource cùng dependency. Mô hình không dùng labels thay cho quan hệ chuẩn và không nhầm Group với Domain.

## 16. Checklist thiết kế Domain và System

- [ ] Domain biểu diễn năng lực nghiệp vụ có ranh giới rõ.
- [ ] Mỗi Domain có owner chịu trách nhiệm.
- [ ] System gom các thành phần phối hợp cho một sản phẩm/năng lực cụ thể.
- [ ] System được liên kết với Domain bằng `spec.domain`.
- [ ] Component được liên kết với System bằng `spec.system`.
- [ ] Group được dùng để biểu diễn nhóm sở hữu, không dùng Domain thay thế.
- [ ] API và Resource được mô hình hóa khi chúng có giá trị cho khám phá/phụ thuộc.
- [ ] Entity reference đúng kind, namespace và name.
- [ ] Các descriptor đã được đăng ký và ingest vào Catalog.
- [ ] Quan hệ và owner được resolve, không có duplicate/orphan ngoài dự kiến.
- [ ] Có quy trình cập nhật khi Component chuyển System hoặc Domain thay đổi.
- [ ] Quyền truy cập được cấu hình riêng, không dựa vào namespace.

## 17. Ghi nhớ

**Domain** cho biết năng lực nghiệp vụ thuộc phạm vi nào; **System** cho biết những thành phần phần mềm nào cùng tạo nên một sản phẩm hoặc năng lực; **Component** là đơn vị phần mềm cụ thể; **API** và **Resource** mô tả hợp đồng và tài nguyên; **Group** cho biết ai chịu trách nhiệm. Trong descriptor Backstage, System liên kết với Domain bằng `spec.domain`, còn Component tham chiếu System bằng `spec.system`. Khi các entity reference và owner được duy trì nhất quán, Software Catalog trở thành bản đồ kiến trúc hữu ích cho developer portal và các quy trình DevOps.

## Tài liệu tham khảo

- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Well-known Entities](https://backstage.io/docs/features/software-catalog/well-known-entities/)
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
