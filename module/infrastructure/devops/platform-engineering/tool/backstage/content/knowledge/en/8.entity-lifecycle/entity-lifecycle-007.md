# Đổi tên, chuyển namespace hoặc thay chủ sở hữu có đánh giá tác động

> **Chương: Vòng đời entity.** Trong **DEVOPS_BACKSTAGE**, entity của Software Catalog là định danh được các Component, API, Resource, Group, System và plugin cùng tham chiếu. Đổi tên, chuyển namespace hoặc thay owner có thể ảnh hưởng tới nhiều entity và công cụ tích hợp. Thực hiện thay đổi an toàn cần hiểu entity reference, tìm toàn bộ nơi đang dùng reference đó, lập kế hoạch migration và xác minh kết quả sau khi Catalog xử lý.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao đổi `metadata.name` hoặc `metadata.namespace` làm thay đổi định danh entity.
2. Phân biệt thay đổi định danh với thay đổi ownership.
3. Tìm các entity và tích hợp đang tham chiếu tới entity sắp thay đổi.
4. Lập kế hoạch chuyển đổi cho owner, dependency, Group membership, links và công cụ bên ngoài.
5. Thực hiện migration qua nguồn dữ liệu có thẩm quyền, kiểm tra Catalog processing và xử lý entity cũ.
6. Thiết kế rollback, kiểm soát duplicate và tiêu chí hoàn thành migration.
7. Nhận biết rằng metadata ownership không tự đồng bộ quyền trên Git, Kubernetes, CI/CD hoặc hệ thống khác.

## 2. Entity reference là định danh được nhiều thành phần sử dụng

Một entity trong Catalog có định danh chuẩn được hình thành từ ba phần:

```text
<kind>:<namespace>/<name>
```

Ví dụ:

| Entity | Entity reference |
|---|---|
| Component | `component:default/notification-service` |
| Group | `group:default/platform-team` |
| API | `api:default/notification-api` |
| Resource | `resource:default/notification-db` |

Trong descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notification-service
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

`metadata.name` và `metadata.namespace` xác định phần tên và namespace của entity. Nếu không khai báo namespace, Backstage thường dùng namespace mặc định `default`. `kind` cũng là một phần của reference: Component và Resource cùng tên vẫn là hai entity khác nhau.

Entity reference được dùng trong nhiều nơi:

- `spec.owner` tham chiếu Group hoặc User chịu trách nhiệm.
- `spec.system` tham chiếu System chứa Component.
- `spec.subcomponentOf` tham chiếu Component cha.
- `spec.dependsOn` tham chiếu entity mà Component phụ thuộc.
- `spec.providesApis` và `spec.consumesApis` tham chiếu API.
- `spec.members`, `spec.children` trong Group mô tả quan hệ thành viên và nhóm con.
- Plugin, route, link, automation hoặc file cấu hình bên ngoài có thể lưu entity reference.

Vì vậy một entity reference không chỉ là chuỗi xuất hiện trong một YAML. Nó là hợp đồng định danh được các phần khác của portal và tổ chức sử dụng.

## 3. Ba loại thay đổi và mức ảnh hưởng

| Thay đổi | Field thường sửa | Entity reference có đổi? | Phạm vi tác động chính |
|---|---|---|---|
| Đổi tên | `metadata.name` | **Có** | Tất cả tham chiếu tới tên cũ, URL, automation và liên kết |
| Chuyển namespace | `metadata.namespace` | **Có** | Tất cả tham chiếu đang dùng namespace cũ |
| Thay owner | `spec.owner` | **Không** đổi định danh Component | Ownership relation, quy trình vận hành và quyền ở hệ thống ngoài nếu có tích hợp |

Ví dụ:

```text
component:default/notification-service
        |
        | đổi metadata.name
        v
component:default/messaging-service

component:default/notification-service
        |
        | đổi metadata.namespace
        v
component:platform/notification-service

component:default/notification-service
        |
        | đổi spec.owner
        v
component:default/notification-service
  owner: group:default/messaging-team
```

Đổi `metadata.title` hoặc `metadata.description` chỉ thay nội dung hiển thị, không thay entity reference. Đây thường là lựa chọn phù hợp khi chỉ muốn đổi tên thân thiện trên portal.

### 3.1 Phân biệt identity và ownership

- **Identity** trả lời: entity nào đang được tham chiếu?
- **Ownership** trả lời: ai chịu trách nhiệm với entity đó?
- **Authorization** trả lời: principal nào được phép thực hiện hành động nào?

Ba câu hỏi này có liên quan nhưng không thể thay thế nhau. Đổi owner không tự chuyển quyền truy cập repository, cloud account hoặc Kubernetes namespace. Đổi entity reference cũng không tự cập nhật mọi plugin hoặc hệ thống ngoài.

## 4. Đánh giá tác động trước khi sửa

Không bắt đầu migration bằng cách sửa ngay một file. Trước tiên hãy lập danh sách các nơi sử dụng entity reference cũ.

### 4.1 Những nơi cần tìm

| Vị trí | Ví dụ tham chiếu | Rủi ro nếu bỏ sót |
|---|---|---|
| Component descriptor khác | `dependsOn`, `subcomponentOf`, `system` | Dependency graph thiếu hoặc sai |
| API descriptor | `spec.owner`, quan hệ provider/consumer | API không còn gắn đúng service/team |
| Group descriptor | `members`, `children` | Thành viên/nhóm con không phân giải |
| System/Domain descriptor | `owner`, `domain` | Cấu trúc hệ thống và trách nhiệm bị lệch |
| Software Template | Giá trị owner mặc định, tham số hoặc output | Entity mới được tạo vẫn trỏ tới owner cũ |
| TechDocs và links | URL entity hoặc link nội bộ | Liên kết tới trang cũ |
| Permission policy | Điều kiện theo entity ref hoặc owner | Quyền được tính sai hoặc bị từ chối |
| CI/CD và automation | Entity ref trong config, webhook, job | Pipeline cập nhật sai service |
| Dashboard/monitoring | Label, annotation hoặc URL chứa ref | Trang tích hợp không tìm đúng entity |
| Tài liệu và runbook | Tên, URL và ví dụ tham chiếu | Người vận hành dùng định danh lỗi thời |

Không phải mọi hệ thống đều dùng entity reference trực tiếp. Một số nơi chỉ dùng repository slug, service ID hoặc URL. Hãy xác định khóa mà từng tích hợp thực sự lưu.

### 4.2 Tìm tham chiếu trong repository

Trong repository chứa catalog descriptors và cấu hình có liên quan, có thể tìm chuỗi reference cũ:

```bash
rg -n -i "notification-service" .
rg -n -i "group:default/platform-team" .
rg -n -i "component:default/notification-service" .
```

Lệnh tìm kiếm chỉ giúp phát hiện tham chiếu trong các file nằm trong phạm vi repository. Nó không tìm được mọi nơi trong database, Git provider, permission service, dashboard, ticket system hoặc các repository mà bạn không có quyền truy cập.

Ghi lại kết quả theo loại tài nguyên, owner của file, nơi cập nhật và cách xác minh. Đặc biệt kiểm tra các template sinh entity mới vì chúng có thể tiếp tục tạo ra reference cũ sau khi migration hoàn tất.

### 4.3 Lập impact map

```mermaid
flowchart TD
  OLD["component:default/notification-service"]
  OLD --> C["Component / API / Resource<br/>đang tham chiếu"]
  OLD --> G["System / Group / Domain<br/>và quan hệ"]
  OLD --> T["Software Templates<br/>và scaffolder outputs"]
  OLD --> P["Permission policy<br/>và automation"]
  OLD --> D["Docs / dashboard / links"]
  C --> PLAN["Danh sách migration"]
  G --> PLAN
  T --> PLAN
  P --> PLAN
  D --> PLAN
  PLAN --> VERIFY["Xác minh refs mới<br/>và xử lý refs cũ"]
```

Impact map cần ghi rõ từng reference cũ có được thay bằng reference mới hay được giữ lại có chủ đích. Không xóa entity đích trước khi biết các consumer còn phụ thuộc.

## 5. Đổi tên entity: thay metadata.name

Giả sử Component hiện tại:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notification-service
  namespace: default
  title: Notification Service
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

Đội sản phẩm muốn đổi định danh thành `messaging-service`.

### 5.1 Reference cũ và mới

```text
Cũ: component:default/notification-service
Mới: component:default/messaging-service
```

Descriptor sau thay đổi:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: messaging-service
  namespace: default
  title: Messaging Service
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

Thay đổi `metadata.name` tạo ra một entity reference khác. Những entity đang tham chiếu `component:default/notification-service` không tự động chuyển sang `component:default/messaging-service`.

### 5.2 Cập nhật consumer references

Ví dụ một Component khác phụ thuộc vào service:

Trước:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: customer-portal
spec:
  type: website
  lifecycle: production
  owner: group:default/customer-team
  dependsOn:
    - component:default/notification-service
```

Sau:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: customer-portal
spec:
  type: website
  lifecycle: production
  owner: group:default/customer-team
  dependsOn:
    - component:default/messaging-service
```

Tương tự, tìm và cập nhật `subcomponentOf`, `system`, `providesApis`, `consumesApis`, `owner` nếu owner đích cũng đổi, cùng các field reference khác có trong schema.

### 5.3 Migration theo các bước

1. Xác nhận tên mới chưa được dùng bởi một entity cùng kind/namespace.
2. Kiểm tra entity reference cũ trong tất cả descriptor, template và cấu hình liên quan.
3. Chọn thời điểm migration và thông báo cho team sở hữu consumer.
4. Cập nhật descriptor nguồn có thẩm quyền và toàn bộ consumer references trong các pull request có liên quan.
5. Cập nhật các plugin, permission policy, automation và URL ngoài Catalog.
6. Để Catalog xử lý các thay đổi; kiểm tra entity mới và quan hệ.
7. Xác minh không còn consumer hợp lệ nào phụ thuộc reference cũ.
8. Xử lý entity cũ theo cách quản lý nguồn tương ứng và xác nhận Catalog không còn bản ghi stale.

Không giả định Catalog sẽ luôn tự xóa entity cũ theo cùng một cách. Kết quả phụ thuộc cách entity được cung cấp: location tĩnh, GitHub Discovery, entity provider hay provider tùy chỉnh. Kiểm tra nguồn sở hữu entity và semantics của provider trước khi cleanup.

### 5.4 URL và liên kết người dùng

Route trang entity thường chứa kind, namespace và name. Đổi name có thể làm thay đổi URL. Hãy tìm những nơi chia sẻ URL entity: tài liệu, chat nội bộ, ticket, bookmark, dashboard và output link của Software Template.

Nếu portal có redirect hoặc alias do tổ chức tự triển khai, hãy xác minh hành vi đó. Không mặc định Backstage cung cấp alias tự động cho entity ref cũ.

## 6. Chuyển namespace: thay metadata.namespace

Namespace giúp phân vùng entity name. Chuyển namespace thường được dùng khi tổ chức thay đổi cấu trúc quản lý, tách tenant hoặc chuyển entity vào phạm vi tên khác.

Ví dụ:

Trước:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notification-service
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

Sau:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notification-service
  namespace: platform
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

Entity reference thay đổi:

```text
component:default/notification-service
component:platform/notification-service
```

### 6.1 Kiểm tra các reference liên quan namespace

Khi chuyển namespace, không chỉ cập nhật URL của Component. Kiểm tra:

- Mọi reference có prefix `component:default/notification-service`.
- Các owner/system/API/resource references nếu chính những entity đó cũng được chuyển namespace.
- Các reference không ghi namespace rõ ràng; giá trị mặc định có thể được hiểu là `default`.
- Template, automation, permission policy và config có giả định entity nằm trong `default`.
- Các tích hợp bên ngoài lưu entity ref dạng chuỗi.

Nếu Group owner vẫn ở namespace `default`, giữ nguyên `group:default/platform-team`. Chỉ thay namespace của owner khi Group cũng được chuyển và đã có kế hoạch migration riêng.

### 6.2 Namespace không phải môi trường triển khai

Không dùng namespace Catalog để thay thế `dev`, `staging`, `production` nếu tổ chức chưa có mô hình namespace như vậy. Namespace là thành phần của entity identity; lifecycle là giai đoạn phần mềm; môi trường triển khai là một khái niệm khác.

Một Component có thể có namespace `platform`, lifecycle `production`, nhưng đang được triển khai ở nhiều Kubernetes namespace hoặc nhiều region.

## 7. Thay owner: cập nhật spec.owner

Owner transfer thường không đổi entity identity. Đây là thay đổi trách nhiệm quản lý, có thể xảy ra khi service chuyển từ đội Platform sang đội Messaging hoặc khi tổ chức tái cơ cấu.

Trước:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

Sau:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/messaging-team
```

Entity ref vẫn là:

```text
component:default/notification-service
```

### 7.1 Kiểm tra Group mới trước khi chuyển

Đảm bảo `group:default/messaging-team` đã tồn tại trong Catalog, có tên và namespace chính xác, được đồng bộ từ nguồn danh tính có thẩm quyền và có thành viên phù hợp.

Không tạo Group mới chỉ để làm cho reference resolve nếu tổ chức đã có Group chính thức. Nếu Group chưa được đồng bộ, xử lý nguồn directory/provider trước.

### 7.2 Bàn giao trách nhiệm

Owner transfer nên bao gồm nhiều hơn một thay đổi YAML:

| Hạng mục bàn giao | Cần xác nhận |
|---|---|
| Repository | Team mới có quyền đọc/ghi và review |
| CI/CD | Pipeline, deploy permission và secrets đã được bàn giao |
| Runtime | Quyền truy cập cluster, cloud account và resource |
| Monitoring | Dashboard, alert routing và on-call |
| Tài liệu | Runbook, TechDocs, incident procedure |
| Dependency | Team mới hiểu các consumer/provider liên quan |
| Hỗ trợ | Kênh liên lạc và escalation path |
| Catalog | `spec.owner` trỏ tới Group mới và quan hệ được cập nhật |

Catalog phản ánh owner sau khi descriptor được xử lý. Quyền trên Git, Kubernetes, cloud, CI/CD hoặc hệ thống monitoring cần được chuyển riêng theo quy trình của từng nền tảng.

### 7.3 Quyền và permission policy

Nếu permission policy hoặc plugin tùy chỉnh quyết định quyền dựa trên ownership, owner transfer có thể làm thay đổi kết quả authorization khi policy đánh giá lại entity. Tuy nhiên, điều này phụ thuộc implementation và cache của permission system.

Sau khi đổi owner:

1. Kiểm tra policy có dùng owner relation/entity ref hay không.
2. Xác minh quyền của nhóm cũ và nhóm mới trên từng hệ thống ngoài.
3. Thu hồi quyền cũ khi bàn giao đã hoàn tất và được phê duyệt.
4. Kiểm tra lại các thao tác nhạy cảm ở backend, không chỉ trạng thái nút trên frontend.
5. Kiểm tra audit log để bảo đảm thay đổi quyền có thể truy vết.

Không tự động cấp quyền mới chỉ vì một Group xuất hiện trong `spec.owner`.

## 8. Kết hợp nhiều thay đổi: chọn thứ tự migration

Có trường hợp một service vừa đổi tên, chuyển namespace và chuyển owner. Không nên gộp mọi thay đổi mà không có kế hoạch, vì khi xảy ra lỗi sẽ khó xác định thay đổi nào làm đứt liên kết.

Một thứ tự có thể áp dụng:

1. **Chuẩn bị Group owner mới:** bảo đảm entity đích tồn tại và danh tính đã đồng bộ.
2. **Lập inventory:** tìm tất cả entity refs, URL, automation và policy phụ thuộc.
3. **Chuyển ownership:** nếu owner mới đã sẵn sàng, thay `spec.owner` và xác minh quan hệ.
4. **Đổi name/namespace:** thực hiện thay đổi identity theo một kế hoạch rõ ràng, cập nhật mọi consumer.
5. **Xác minh hệ thống ngoài:** Git, CI/CD, runtime, dashboard, TechDocs và permission.
6. **Cleanup:** xử lý entity/location cũ sau khi consumer đã chuyển và nguồn sở hữu cũ không còn phát entity.

Thứ tự có thể thay đổi tùy nguồn dữ liệu và quy trình tổ chức. Điều quan trọng là owner mới phải tồn tại trước khi Component tham chiếu tới nó, và entity cũ chỉ được cleanup sau khi đã xác nhận không còn consumer cần nó.

## 9. Migration checklist và bảng theo dõi tác động

Dùng bảng này làm hồ sơ thay đổi:

| Hạng mục | Reference/giá trị cũ | Giá trị mới | Owner cập nhật | Bằng chứng |
|---|---|---|---|---|
| Component descriptor | `component:default/notification-service` | `component:default/messaging-service` | Service team | Catalog entity page |
| Owner | `group:default/platform-team` | `group:default/messaging-team` | Team leads | Owner relation |
| Consumer dependency | Reference cũ | Reference mới | Consumer team | Relations tab |
| Template defaults | Owner/name cũ | Owner/name mới | Portal team | Test task |
| Permission policy | Ref/group cũ | Ref/group mới | Platform security | Authorization test |
| External links | URL cũ | URL mới | Integration owner | Link verification |
| Monitoring/CI | Entity ref cũ | Entity ref mới | DevOps team | Dashboard/job run |

### 9.1 Checklist trước migration

- [ ] Xác nhận lý do và phạm vi thay đổi.
- [ ] Xác định entity ref cũ và ref mới.
- [ ] Kiểm tra ref mới chưa bị entity khác sử dụng.
- [ ] Tìm toàn bộ references trong repository và hệ thống ngoài.
- [ ] Xác định nguồn có thẩm quyền cho entity.
- [ ] Xác nhận Group owner mới tồn tại nếu có owner transfer.
- [ ] Kiểm tra permission policy và automation phụ thuộc ref/owner.
- [ ] Có kế hoạch rollback và người chịu trách nhiệm.
- [ ] Thông báo cho các team sở hữu consumer.

### 9.2 Checklist sau migration

- [ ] Entity mới xuất hiện đúng kind, namespace và name.
- [ ] Entity page hiển thị owner mới và owner relation được phân giải.
- [ ] Các `dependsOn`, `system`, `subcomponentOf`, `providesApis`, `consumesApis` cần thiết trỏ tới entity đúng.
- [ ] Template không còn sinh ra reference cũ.
- [ ] Permission policy và thao tác backend được kiểm thử.
- [ ] Repository, pipeline, dashboard, TechDocs và link hoạt động.
- [ ] Không còn entity trùng hoặc stale ngoài kế hoạch.
- [ ] Entity cũ được xử lý theo semantics của location/provider.
- [ ] Tài liệu và runbook được cập nhật.

## 10. Rollback và xử lý sự cố

Rollback cần được chuẩn bị trước khi merge. Lưu lại descriptor cũ, danh sách consumer, policy và trạng thái location/provider trước thay đổi.

### 10.1 Rollback khi đổi name/namespace

Nếu entity mới không được xử lý hoặc nhiều consumer vẫn dùng ref cũ:

1. Dừng các thay đổi tiếp theo và xác định nguồn lỗi.
2. Khôi phục descriptor về name/namespace cũ trong nguồn có thẩm quyền nếu quyết định rollback.
3. Khôi phục consumer references đã đổi nếu chúng không thể tiếp tục dùng entity mới.
4. Chờ Catalog xử lý và xác nhận entity ref cũ hoạt động.
5. Kiểm tra entity mới có còn tồn tại do provider/location hay không; cleanup theo nguồn sở hữu.
6. Kiểm tra URL và các tích hợp ngoài.

Đổi ngược `metadata.name` hoặc `metadata.namespace` cũng là một thay đổi identity. Không coi rollback là thao tác xóa một field đơn giản.

### 10.2 Rollback khi chuyển owner

Nếu Group mới chưa sẵn sàng hoặc quyền chưa được bàn giao:

1. Khôi phục `spec.owner` về Group cũ trong descriptor có thẩm quyền.
2. Chờ Catalog xử lý và xác nhận owner relation.
3. Kiểm tra permission policy và quyền hệ thống ngoài đã thay đổi chưa.
4. Nếu quyền Git/cloud/CI đã được chuyển, thực hiện rollback riêng theo quy trình từng nền tảng.
5. Ghi lại nguyên nhân và điều kiện cần hoàn tất trước lần chuyển tiếp tiếp theo.

### 10.3 Triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Entity mới không xuất hiện | Location/provider không đọc được descriptor mới | Kiểm tra source URL, provider logs và processing status |
| Entity cũ vẫn còn | Source cũ vẫn phát entity hoặc cleanup chưa hoàn tất | Kiểm tra location/provider ownership và mutation semantics |
| Dependency bị mất | Consumer vẫn tham chiếu ref cũ | Tìm reference và kiểm tra Relations |
| Owner không resolve | Group/User mới chưa tồn tại hoặc sai namespace | Kiểm tra entity đích và directory sync |
| Permission bị từ chối sau owner transfer | Policy dựa trên owner relation hoặc quyền ngoài chưa bàn giao | Kiểm tra backend policy, ACL và audit |
| Dashboard/Docs link lỗi | URL hoặc cấu hình vẫn chứa identity cũ | Tìm link trong descriptor, template và hệ thống ngoài |
| Xuất hiện hai entity đại diện cùng service | Entity cũ và mới cùng tồn tại trong giai đoạn migration | Kiểm tra nguồn sở hữu và kế hoạch cleanup |
| Thay đổi YAML nhưng Catalog chưa đổi | Refresh/processing chưa hoàn tất hoặc provider cache | Kiểm tra lịch refresh, scheduler và logs |

## 11. Bài thực hành: đổi tên và chuyển owner cho một service

### Bối cảnh

Một Component `notification-service` đang thuộc Group `platform-team`. Service được chuyển sang nhóm `messaging-team` và đổi tên kỹ thuật thành `messaging-service`. Có một Component `customer-portal` đang khai báo dependency tới service cũ.

### Phần A — Inventory

1. Tìm `component:default/notification-service` trong các descriptor.
2. Tìm `group:default/platform-team` trong owner, Group membership và template defaults.
3. Liệt kê các dependency, API, System, TechDocs, dashboard và automation liên quan.
4. Xác nhận `group:default/messaging-team` đã có trong Catalog.

### Phần B — Thay đổi descriptor

Component sau migration:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: messaging-service
  namespace: default
  title: Messaging Service
  description: Service gửi thông báo cho các ứng dụng nội bộ
spec:
  type: service
  lifecycle: production
  owner: group:default/messaging-team
```

Cập nhật dependency của `customer-portal`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: customer-portal
spec:
  type: website
  lifecycle: production
  owner: group:default/customer-team
  dependsOn:
    - component:default/messaging-service
```

### Phần C — Xác minh

- Mở entity mới `component:default/messaging-service`.
- Xác nhận owner là `group:default/messaging-team`.
- Mở `customer-portal` và kiểm tra dependency.
- Kiểm tra Group cũ không còn là owner của service sau khi Catalog xử lý.
- Tìm reference cũ trong repository, template và cấu hình liên quan.
- Kiểm tra link TechDocs, dashboard và pipeline.
- Xác định cách cleanup entity cũ theo nguồn sở hữu thực tế.

### Tiêu chí hoàn thành

- Entity reference mới chính xác và không xung đột.
- Consumer references đã được cập nhật.
- Owner mới tồn tại và quan hệ ownership được phân giải.
- Permission và quyền trên hệ thống ngoài đã được kiểm tra riêng.
- Không còn reference cũ ngoài những trường hợp được giữ lại có chủ đích.
- Có bằng chứng rollback và cleanup.

### Câu hỏi tự kiểm tra

1. Vì sao đổi `metadata.name` làm thay đổi entity reference?
2. Chuyển namespace có ảnh hưởng đến owner reference không nếu Group owner vẫn ở namespace `default`?
3. Vì sao đổi `metadata.title` thường không cần migration entity reference?
4. Khi rename Component, field quan hệ nào trong consumer cần rà soát?
5. Vì sao đổi `spec.owner` không tự chuyển quyền trên Git hoặc Kubernetes?
6. Khi nào được cleanup entity cũ do provider quản lý?
7. Nếu entity cũ và entity mới cùng xuất hiện sau migration, cần kiểm tra nguồn nào trước?

## 12. Tài liệu tham khảo

- [Software Catalog — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Software Catalog — Entity References](https://backstage.io/docs/features/software-catalog/references/)
- [Software Catalog — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Software Catalog — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Software Catalog — Configuration](https://backstage.io/docs/features/software-catalog/configuration/)

> **Lưu ý phiên bản:** cách entity được cập nhật và cleanup phụ thuộc nguồn cung cấp (static location, SCM discovery hay custom Entity Provider), provider ownership và cấu hình Catalog. Không giả định mọi nguồn có cùng semantics xóa entity. Hãy kiểm tra tài liệu của Backstage instance đang chạy và quy trình quản trị nội bộ. Bài này tập trung vào đánh giá tác động và lập kế hoạch migration; chưa thực hiện vòng Content QA chuyên môn.

