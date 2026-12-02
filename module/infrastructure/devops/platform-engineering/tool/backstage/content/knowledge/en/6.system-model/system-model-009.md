# Thiết kế độ chi tiết entity phù hợp với trách nhiệm và vòng đời thực

## Mục tiêu học tập

Sau bài học thuộc chương **Mô hình hệ thống**, bạn có thể:

1. Chọn đúng ranh giới giữa Domain, System, Component, API và Resource trong Software Catalog.
2. Xác định khi nào một phần mềm hoặc tài nguyên nên là entity riêng, khi nào chỉ cần là field, annotation hay tài liệu.
3. Thiết kế entity theo trách nhiệm sở hữu, khả năng thay đổi và vòng đời thực tế.
4. Tránh mô hình hóa quá chi tiết theo từng repository, container hoặc cloud resource, đồng thời nhận biết khi nào một entity đang gom nhiều đơn vị độc lập.
5. Dùng quan hệ Catalog để thể hiện cấu trúc hệ thống và kiểm tra mô hình qua một ví dụ end-to-end.

Trong mô-đun **DEVOPS_BACKSTAGE**, Backstage giúp lập trình viên khám phá service, API, tài liệu, chủ sở hữu và các công cụ DevOps từ một portal thống nhất. Chất lượng trải nghiệm phụ thuộc trực tiếp vào mô hình Software Catalog. Nếu entity quá lớn, người dùng không biết chính xác phần nào đang được nói tới; nếu entity quá nhỏ, Catalog đầy những đối tượng không có người chịu trách nhiệm hoặc vòng đời độc lập. Bài học này tập trung vào cách chọn độ chi tiết vừa đủ để Catalog phản ánh cách tổ chức thực sự xây dựng và vận hành phần mềm.

## 1. Entity là đơn vị có ý nghĩa đối với người dùng

Trong Backstage, **entity** là một đối tượng được định danh trong Catalog, có metadata, đặc tả và các quan hệ. Entity không chỉ là một file YAML hay một dòng trong repository. Nó đại diện cho một khái niệm mà người dùng cần tìm, hiểu, liên hệ, quản lý hoặc kết nối với quy trình kỹ thuật.

Một mô hình hữu ích phải giúp trả lời những câu hỏi cụ thể:

- Phần mềm nào đang cung cấp chức năng nghiệp vụ này?
- Nhóm nào chịu trách nhiệm khi có thay đổi hoặc sự cố?
- Thành phần nào được triển khai độc lập?
- API nào được cung cấp cho nhóm khác sử dụng?
- Tài nguyên hạ tầng nào phục vụ hệ thống?
- Tài liệu, pipeline, dashboard và dependency nào liên quan?

Độ chi tiết entity nên xuất phát từ **ranh giới trách nhiệm và vòng đời**, không chỉ từ cách mã nguồn hoặc hạ tầng được chia thư mục.

Ví dụ, một repository monorepo có thể chứa ba service được triển khai, sở hữu và phát hành độc lập. Trong trường hợp đó, một entity Component cho cả repository có thể không đủ chi tiết. Ngược lại, một service có nhiều container, replica và pod có thể chỉ cần một Component đại diện cho phần mềm; các pod là trạng thái runtime do Kubernetes quản lý, không nhất thiết là entity Catalog.

### Đơn vị mô hình hóa không đồng nhất với đơn vị lưu trữ

| Khái niệm | Có thể là entity riêng? | Điều cần cân nhắc |
| --- | --- | --- |
| Repository Git | Có thể chứa một hoặc nhiều Component; không mặc nhiên là Component | Repository có phải đơn vị sở hữu, phát hành và vận hành độc lập không? |
| Service có thể deploy | Thường phù hợp với Component | Có owner, lifecycle, tài liệu và hoạt động vận hành riêng không? |
| Thư viện dùng chung | Có thể là Component loại library | Có phiên bản, người bảo trì và nhóm sử dụng riêng không? |
| API contract | Phù hợp với API khi cần khám phá như một hợp đồng | Có consumer, phiên bản, owner và định nghĩa contract không? |
| Database dùng chung | Có thể là Resource | Có chủ quản, định danh và quan hệ phụ thuộc riêng không? |
| Pod hoặc replica | Thường là dữ liệu runtime | Thay đổi liên tục; plugin Kubernetes thường phù hợp hơn Catalog entity |
| File cấu hình | Thường là một phần của Component/Resource | Có cần khám phá, sở hữu và quản trị như một tài sản riêng không? |

Không có quy tắc “mỗi repository một Component” hoặc “mỗi deployment một entity” áp dụng cho mọi tổ chức. Cần xem ai chịu trách nhiệm, ai cần tìm đối tượng đó và thay đổi của nó có độc lập với phần còn lại hay không.

## 2. Các loại entity chính và ranh giới của chúng

Backstage Software Catalog cung cấp các kind chuẩn để mô hình hóa những góc nhìn khác nhau của hệ thống:

| Kind | Đại diện cho | Câu hỏi chính |
| --- | --- | --- |
| **Domain** | Một miền năng lực nghiệp vụ hoặc tổ chức lớn | Tổ chức có những vùng năng lực nào? |
| **System** | Một tập hợp các phần mềm và tài nguyên phối hợp để cung cấp năng lực | Những thành phần nào cùng tạo nên một hệ thống? |
| **Component** | Đơn vị phần mềm như service, website, library, application hoặc pipeline | Phần mềm cụ thể nào đang được xây dựng và duy trì? |
| **API** | Hợp đồng giao tiếp mà component cung cấp hoặc tiêu thụ | Interface nào được cung cấp cho consumer? |
| **Resource** | Tài nguyên hạ tầng hoặc dữ liệu được phần mềm sử dụng | Phần mềm phụ thuộc vào tài nguyên nào? |
| **Group** | Nhóm hoặc đơn vị tổ chức | Nhóm nào chịu trách nhiệm? |
| **User** | Một người dùng trong mô hình tổ chức | Ai là thành viên hoặc người liên hệ? |

Các kind này mô tả những khía cạnh khác nhau. Một Component không thay thế API contract; System không phải một repository lớn; Resource không phải mọi pod đang chạy; Group biểu diễn tổ chức chứ không tự cấp quyền trong hệ thống đích.

### Domain: ranh giới năng lực nghiệp vụ

Domain gom các System có liên quan đến một vùng năng lực hoặc ngữ cảnh nghiệp vụ. Ví dụ: Billing, Customer Management, Fulfillment. Domain hữu ích khi tổ chức muốn điều hướng Catalog theo các miền trách nhiệm lớn, trao đổi giữa nhóm sản phẩm và nhóm nền tảng, hoặc xem các hệ thống liên quan cùng một năng lực.

Không nên tạo Domain cho từng service hoặc từng team nhỏ nếu chúng không đại diện cho một vùng năng lực có ý nghĩa. Domain thường thay đổi chậm hơn các Component bên trong.

### System: ranh giới một hệ thống có mục đích chung

System là tập hợp các Component, API và Resource phối hợp để cung cấp một năng lực. Ví dụ, Billing System có thể bao gồm Invoice API, Payment Worker, Billing Web và Invoice Database.

Một System nên có tên, mô tả, owner và phạm vi đủ rõ để người dùng hiểu mục đích chung. Các Component bên trong vẫn có thể được deploy, phát hành hoặc chuyển giao độc lập.

Không gom toàn bộ ứng dụng của một phòng ban vào một System nếu chúng không cùng một mục đích vận hành hoặc không có quan hệ hệ thống rõ ràng. Cũng không nhất thiết tạo một System cho mỗi Component: một service độc lập có thể vẫn là Component hợp lệ mà chưa cần System riêng.

### Component: đơn vị phần mềm có trách nhiệm rõ

Component là phần mềm được xây dựng và duy trì, chẳng hạn:

- Service chạy độc lập như `invoice-api`.
- Worker xử lý nền như `invoice-reconciliation-worker`.
- Website hoặc frontend như `billing-portal`.
- Library được nhiều service dùng chung như `billing-client`.
- Ứng dụng di động hoặc pipeline có ý nghĩa trong Catalog.

Component phù hợp làm entity riêng khi có danh tính ổn định, owner có thể xác định, tài liệu hoặc quy trình riêng, và thay đổi của nó có ý nghĩa đối với người dùng Catalog. Hai service cùng repository vẫn có thể là hai Component nếu có ranh giới vận hành độc lập. Nhiều repository có thể cùng đóng góp vào một Component nếu chúng là các phần của cùng một đơn vị phần mềm theo cách tổ chức quản lý.

### API: hợp đồng giao tiếp

API là entity đại diện cho contract, ví dụ OpenAPI REST, AsyncAPI hoặc GraphQL schema. API có thể được cung cấp bởi một Component và được Component khác tiêu thụ.

Nên tạo API entity riêng khi contract có consumer cần khám phá, có phiên bản hoặc vòng đời cần quản lý, có owner hoặc tài liệu riêng, hoặc cần liên kết rõ với provider/consumer. Một endpoint nội bộ không có ý nghĩa như hợp đồng độc lập có thể chỉ cần được mô tả trong tài liệu Component.

### Resource: tài nguyên mà phần mềm sử dụng

Resource biểu diễn tài nguyên có ý nghĩa đối với phần mềm, ví dụ database, bucket, queue hoặc tài nguyên nền tảng. Resource thường giúp trả lời “service phụ thuộc vào cái gì?” và “ai chịu trách nhiệm cho tài nguyên này?”.

Không cần đưa từng pod, container, volume tạm thời hoặc từng metric series thành Resource entity. Với những đối tượng thay đổi liên tục, plugin và hệ thống runtime thường cung cấp thông tin phù hợp hơn. Một database dùng chung có thể là Resource riêng vì nó có owner, vòng đời, quyền truy cập và nhiều consumer.

### Group và User: ranh giới trách nhiệm tổ chức

Group và User biểu diễn cơ cấu tổ chức, thường được đồng bộ từ IdP hoặc nguồn nhân sự. Component, API, System, Domain và Resource có thể tham chiếu owner. Cần chọn nhóm có khả năng duy trì tài sản và tiếp nhận yêu cầu, thay vì gán owner là một cá nhân dễ thay đổi.

Owner trong Catalog là metadata về trách nhiệm. Nó không thay thế permission của Backstage, quyền repository, quyền cloud hoặc quyền triển khai.

## 3. Quyết định độ chi tiết theo trách nhiệm và vòng đời

Một entity riêng nên được cân nhắc khi có một hoặc nhiều tín hiệu sau:

1. **Owner riêng:** có nhóm chịu trách nhiệm và quy trình tiếp nhận thay đổi/sự cố khác với đối tượng cha.
2. **Vòng đời riêng:** có thể tạo mới, phát hành, deprecate, chuyển giao hoặc ngừng hoạt động độc lập.
3. **Thay đổi riêng:** có thể thay đổi hoặc triển khai mà không cần phát hành toàn bộ hệ thống.
4. **Consumer riêng:** nhóm khác cần khám phá và sử dụng nó như một tài sản.
5. **Tài liệu và vận hành riêng:** có runbook, SLO, dashboard, pipeline hoặc hướng dẫn riêng.
6. **Quan hệ cần hiển thị:** dependency, provider/consumer hoặc quan hệ sở hữu có ý nghĩa trong đồ thị Catalog.

Đây là tín hiệu để ra quyết định, không phải điều kiện bắt buộc phải thỏa tất cả. Một entity có thể vẫn có ích dù chưa deploy độc lập, ví dụ library có phiên bản và consumer riêng.

Ngược lại, giữ thông tin dưới dạng field, annotation hoặc tài liệu nếu:

- Giá trị chỉ mô tả một thuộc tính của entity cha, không có owner/lifecycle độc lập.
- Đối tượng quá ngắn hạn hoặc thay đổi quá nhanh để duy trì trong Catalog.
- Không có người dùng cần tìm kiếm hoặc điều hướng đến nó như một tài sản.
- Việc tách riêng sẽ tạo thêm metadata trùng lặp mà không cải thiện quyết định vận hành.

### Câu hỏi quyết định

```mermaid
flowchart TD
  START["Có một đối tượng muốn đưa vào Catalog"] --> ID{"Có danh tính ổn định và ý nghĩa riêng?"}
  ID -- "Không" --> FIELD["Giữ là field, annotation hoặc tài liệu"]
  ID -- "Có" --> OWNER{"Có owner và trách nhiệm có thể xác định?"}
  OWNER -- "Không" --> REVIEW["Làm rõ chủ quản và nguồn dữ liệu trước"]
  OWNER -- "Có" --> LIFE{"Có vòng đời, thay đổi hoặc consumer riêng?"}
  LIFE -- "Có" --> ENTITY["Cân nhắc entity riêng, chọn kind phù hợp"]
  LIFE -- "Không" --> RUNTIME{"Đối tượng thay đổi nhanh theo runtime?"}
  RUNTIME -- "Có" --> PLUGIN["Đưa vào plugin/runtime integration"]
  RUNTIME -- "Không" --> FIELD
```

Nếu chưa xác định được owner, cần làm rõ trách nhiệm trước khi mở rộng Catalog. Entity không có owner hợp lệ sẽ làm giảm giá trị của portal vì người dùng không biết liên hệ ai khi dữ liệu sai.

## 4. Ví dụ mô hình một Billing System

Giả sử doanh nghiệp cung cấp chức năng phát hành hóa đơn. Một mô hình hợp lý có thể gồm:

```mermaid
flowchart TB
  D["Domain: billing"]
  D --> S["System: billing-platform"]
  S --> C1["Component: invoice-api"]
  S --> C2["Component: invoice-worker"]
  S --> C3["Component: billing-portal"]
  S --> A1["API: invoice-api"]
  S --> A2["API: customer-api"]
  S --> R1["Resource: invoice-db"]
  S --> R2["Resource: invoice-events"]
  C1 -->|"providesApi"| A1
  C1 -->|"consumesApi"| A2
  C1 -->|"dependsOn"| R1
  C2 -->|"dependsOn"| R2
  C3 -->|"consumesApi"| A1
```

Mô hình trên minh họa cấu trúc, không có nghĩa tất cả quan hệ phải khai báo trực tiếp trên System. Component khai báo API nó cung cấp/tiêu thụ và Resource nó phụ thuộc; Catalog xử lý các quan hệ tương ứng. Domain và System giúp tổ chức tài sản ở mức cao hơn.

### Vì sao chọn những ranh giới này?

| Đối tượng | Kind | Lý do tách riêng |
| --- | --- | --- |
| Billing | Domain | Miền nghiệp vụ có nhiều System liên quan |
| Billing Platform | System | Gom các thành phần cùng phục vụ phát hành hóa đơn |
| Invoice API service | Component | Có deploy, owner, pipeline và runbook riêng |
| Invoice Worker | Component | Có lịch xử lý, scaling và vận hành riêng |
| Billing Portal | Component | Frontend có release và tài liệu riêng |
| Invoice API contract | API | Consumer cần tìm hiểu contract và phiên bản |
| Customer API contract | API | Có provider và consumer riêng |
| Invoice database | Resource | Tài nguyên có quyền, backup, owner và vòng đời riêng |
| Invoice event queue | Resource | Tài nguyên được nhiều worker hoặc service sử dụng |
| Kubernetes pod | Không tạo entity Catalog trong mô hình này | Pod là instance runtime ngắn hạn, xem qua plugin Kubernetes |

Nếu Invoice API và Worker thực tế được phát hành như một artifact duy nhất, không có owner hoặc vận hành độc lập, có thể cân nhắc một Component với tài liệu mô tả các process bên trong. Mô hình cần phản ánh cách nhóm chịu trách nhiệm thật, không phải áp dụng máy móc sơ đồ ví dụ.

## 5. Ví dụ descriptor và quan hệ

### Domain

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: billing
  title: Billing
  description: Năng lực phát hành và quản lý hóa đơn
spec:
  owner: group:default/business-platform
```

Domain thể hiện miền nghiệp vụ và owner chịu trách nhiệm ở cấp miền.

### System

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: billing-platform
  title: Billing Platform
  description: Các dịch vụ và tài nguyên phục vụ quy trình hóa đơn
spec:
  owner: group:default/team-billing
  domain: billing
```

System tham chiếu Domain bằng `spec.domain`. Catalog xử lý quan hệ `partOf` từ System tới Domain và quan hệ ngược tương ứng.

### Component

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  title: Invoice API
  description: API phát hành và tra cứu hóa đơn
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing-platform
  providesApis:
    - invoice-api
  consumesApis:
    - customer-api
  dependsOn:
    - resource:default/invoice-db
```

Component có owner, lifecycle, System, API provider/consumer và dependency. Các giá trị trong `spec` là khai báo; relation cuối cùng do Catalog xử lý.

### API

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: invoice-api
  description: Contract REST cho nghiệp vụ hóa đơn
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-billing
  definition:
    $text: ./openapi.yaml
```

API entity có contract và owner riêng. Component cung cấp API qua `providesApis`; component consumer tham chiếu qua `consumesApis`. Định nghĩa contract có thể lấy từ file trong repository bằng cơ chế hỗ trợ của descriptor.

### Resource

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: invoice-db
  description: PostgreSQL database lưu dữ liệu hóa đơn
spec:
  type: database
  owner: group:default/data-platform
```

Resource có định danh và owner riêng. Component khai báo `dependsOn` tới Resource; relation ngược `dependencyOf` giúp người dùng thấy các consumer. Những thông tin runtime như phiên bản engine, trạng thái kết nối hoặc dung lượng có thể được plugin lấy từ hệ thống quản lý database.

Các descriptor là ví dụ độc lập. Khi triển khai, cần bảo đảm các entity được đăng ký, các ref khớp chính xác và các file contract thực sự tồn tại.

## 6. Chọn lifecycle theo vòng đời thật

Lifecycle là cách tổ chức phân loại giai đoạn tồn tại của một entity. Backstage không áp đặt một bộ trạng thái nghiệp vụ duy nhất cho mọi tổ chức; giá trị thường được thống nhất trong quy ước nội bộ.

Một bộ giá trị phổ biến:

| Lifecycle | Ý nghĩa gợi ý | Hành động quản trị |
| --- | --- | --- |
| `experimental` | Đang thử nghiệm, chưa cam kết hỗ trợ đầy đủ | Owner thử nghiệm, giới hạn consumer và phạm vi sử dụng |
| `production` | Đang được sử dụng chính thức và có trách nhiệm vận hành | Có owner, runbook, hỗ trợ và quy trình thay đổi |
| `deprecated` | Đã thông báo ngừng khuyến nghị hoặc đang trong giai đoạn loại bỏ | Công bố phương án thay thế và mốc chuyển đổi |

Tổ chức có thể dùng bộ giá trị khác nếu được chuẩn hóa. Điều quan trọng là cùng một lifecycle phải có nghĩa nhất quán giữa các nhóm.

Lifecycle không phải:

- Trạng thái deployment hiện tại.
- Trạng thái CI pipeline.
- Trạng thái pod hoặc health check.
- Quyền truy cập của người dùng.
- Mức độ nghiêm trọng của incident.

Ví dụ, Component `invoice-api` có thể giữ `lifecycle: production` trong suốt thời gian tồn tại, trong khi deployment thay đổi từ healthy sang degraded rồi phục hồi. Nếu cần thể hiện health, dùng plugin và dữ liệu runtime có timestamp.

### Lifecycle ở các cấp khác nhau

Domain, System, Component, API và Resource có thể có vòng đời không hoàn toàn trùng nhau. Một API có thể deprecated trong khi Component vẫn production vì service tiếp tục cung cấp API phiên bản mới. Một database Resource có thể được thay thế trước khi Component ngừng hoạt động. Không nên tự động sao chép lifecycle của System xuống mọi entity con nếu điều đó làm mất khác biệt thực tế.

Khi deprecate, nên xác định:

1. Entity nào đang bị deprecate: Component, API, Resource hay toàn bộ System?
2. Ai là owner phê duyệt và thông báo?
3. Consumer nào đang phụ thuộc?
4. Có replacement hoặc migration path không?
5. Khi nào entity được xóa khỏi nguồn và Catalog?

## 7. Owner và trách nhiệm không chỉ là một trường

Owner nên là nhóm có khả năng chịu trách nhiệm lâu dài. Một nhóm có thể đổi tên hoặc sáp nhập, vì vậy cần quy trình chuyển giao metadata và quyền ở các hệ thống ngoài.

| Loại trách nhiệm | Ví dụ | Nên thể hiện ở đâu? |
| --- | --- | --- |
| Owner nghiệp vụ/kỹ thuật của Component | Team Billing | `spec.owner` |
| Owner của API contract | Team API Platform hoặc Team Billing | `spec.owner` của API |
| Owner của System | Nhóm vận hành nền tảng Billing | `spec.owner` của System |
| Owner của database Resource | Data Platform | `spec.owner` của Resource |
| Nhóm thành viên | Team Billing có các User thành viên | Entity Group/User đồng bộ từ nguồn tổ chức |
| Quyền thực thi | Ai được deploy production hoặc sửa database? | Permission policy và quyền hệ thống đích |

Một tài sản có thể có owner khác với owner của System chứa nó. Ví dụ Billing System thuộc Team Billing, nhưng database được Data Platform quản lý. Mô hình nên giữ đúng ranh giới này để yêu cầu vận hành đến đúng nhóm.

Không gán owner chung chung như `platform` cho mọi entity chỉ vì nhóm Platform Engineering quản lý Backstage. Nhóm xây portal không mặc nhiên là nhóm chịu trách nhiệm cho mọi service được đăng ký.

## 8. Khi nào mô hình quá chi tiết hoặc quá thô?

### Mô hình quá chi tiết

Các dấu hiệu:

- Catalog có entity cho từng pod, replica, build artifact tạm thời hoặc file cấu hình.
- Phần lớn entity không có owner riêng.
- Metadata lặp lại và cập nhật cùng lúc với entity cha.
- Người dùng phải đi qua nhiều entity trung gian trước khi tìm được service thực tế.
- Entity liên tục biến mất và xuất hiện do thay đổi runtime.

Hướng xử lý là gom các đối tượng không có vòng đời độc lập vào entity cha hoặc hiển thị chúng qua plugin runtime. Giữ riêng những tài sản thực sự có consumer, owner hoặc quy trình vận hành riêng.

### Mô hình quá thô

Các dấu hiệu:

- Một Component đại diện cho nhiều service có thể deploy và chuyển giao độc lập.
- Owner chung chung khiến không rõ ai xử lý incident.
- Không thể liên kết API provider/consumer chính xác.
- Resource dùng chung không có owner riêng nên dependency và trách nhiệm bị che khuất.
- Lifecycle của một phần bị kéo theo phần khác dù chúng đã thay đổi độc lập.

Hướng xử lý là tách entity theo ranh giới có ý nghĩa, sau đó mô hình hóa quan hệ giữa chúng. Không tách chỉ để tăng số lượng entity; mỗi entity mới cần có danh tính, chủ quản và lợi ích tìm kiếm/điều hướng rõ.

### Ma trận đánh giá nhanh

| Câu hỏi | Nếu “có” | Hướng cân nhắc |
| --- | --- | --- |
| Có owner khác entity cha? | Trách nhiệm độc lập | Entity riêng |
| Có thể release/deprecate riêng? | Lifecycle độc lập | Entity riêng |
| Có consumer bên ngoài cần tìm? | Có nhu cầu khám phá | API hoặc Component riêng |
| Chỉ là instance runtime ngắn hạn? | Không có danh tính ổn định | Plugin runtime |
| Chỉ là thuộc tính mô tả? | Không có vòng đời riêng | Field/annotation |
| Cùng owner, cùng release và cùng runbook? | Thường thay đổi cùng nhau | Có thể giữ chung trong Component |

Ma trận này hỗ trợ thảo luận kiến trúc; quyết định cuối cùng cần dựa trên quy trình sở hữu và cách nhóm thực sự vận hành phần mềm.

## 9. Quy trình thiết kế mô hình Catalog

Một quy trình thực tế có thể đi theo các bước:

1. **Thu thập danh sách tài sản:** service, website, library, API, database, queue, system và domain.
2. **Xác định người dùng Catalog:** lập trình viên, product owner, SRE, security, platform engineer và nhóm quản trị.
3. **Xác định owner và nguồn chân lý:** ai sửa metadata, ai đồng bộ Group/User, ai quản lý trạng thái runtime.
4. **Chọn kind và ranh giới:** áp dụng Domain/System/Component/API/Resource theo ý nghĩa thực tế.
5. **Xác định lifecycle:** thống nhất ý nghĩa và quy trình chuyển trạng thái.
6. **Mô hình hóa relation:** owner, part-of, provider/consumer, dependency và membership.
7. **Thử với một hệ thống đại diện:** kiểm tra Catalog UI, tìm kiếm, trang entity và trải nghiệm điều hướng.
8. **Rà soát độ chi tiết:** hỏi nhóm sử dụng xem entity có giúp tìm đúng người và đúng tài sản hay tạo thêm nhiễu.
9. **Thiết lập quy trình duy trì:** review metadata, kiểm tra orphan, entity không owner, link hỏng và tài sản deprecated.

### Các chỉ số chất lượng mô hình

| Chỉ số | Ý nghĩa |
| --- | --- |
| Tỷ lệ entity có owner hợp lệ | Người dùng biết liên hệ ai |
| Tỷ lệ Component có lifecycle rõ | Có thể hiểu mức cam kết và trạng thái vòng đời |
| Tỷ lệ API có provider và contract | Consumer có thể tìm và tích hợp |
| Tỷ lệ relation có target tồn tại | Đồ thị không chứa tham chiếu treo |
| Tỷ lệ entity không còn được sử dụng nhưng chưa deprecate | Phát hiện mô hình cũ hoặc thiếu quản trị |
| Số entity runtime ngắn hạn trong Catalog | Dấu hiệu mô hình hóa sai độ chi tiết |

Đừng tối ưu chỉ theo số lượng entity hoặc tỷ lệ điền đủ field. Mục tiêu là giúp người dùng đưa ra quyết định đúng và tìm được chủ quản nhanh hơn.

## 10. Bài thực hành thiết kế

**Bối cảnh:** một nền tảng thương mại điện tử có ba miền Customer, Billing và Fulfillment. Trong miền Billing có API phát hành hóa đơn, worker đối soát, giao diện quản trị, database hóa đơn và hàng đợi sự kiện. Các service nằm trong một monorepo, nhưng mỗi service có pipeline, owner và lịch phát hành riêng.

**Yêu cầu:**

1. Đề xuất Domain và System cho ba miền nghiệp vụ; giải thích ranh giới System trong Billing.
2. Quyết định số Component cần tạo trong Billing và giải thích vì sao repository chung không buộc phải là một Component.
3. Xác định API entity nào cần được tạo và Component nào cung cấp/tiêu thụ từng API.
4. Chọn Resource entity cho database và queue; chỉ ra dữ liệu runtime nào nên lấy qua plugin.
5. Gán owner và lifecycle cho Domain, System, Component, API và Resource.
6. Vẽ sơ đồ quan hệ và mô tả ít nhất một tình huống deprecate API nhưng Component vẫn production.
7. Đề xuất cách xử lý nếu một Component không còn owner hoặc một Resource bị orphan.

**Tiêu chí hoàn thành:** mô hình có ranh giới giải thích được; mỗi entity quan trọng có owner; các quan hệ phản ánh dependency/provider/consumer thật; lifecycle có nghĩa nhất quán; pod và metric không bị biến thành hàng loạt entity Catalog; người dùng có thể tìm từ Domain tới service, API, Resource và owner.

## 11. Câu hỏi tự kiểm tra

1. Vì sao repository không mặc nhiên tương đương một Component?
2. Khi nào nên tạo API entity riêng thay vì chỉ ghi endpoint trong tài liệu Component?
3. System khác Domain ở ranh giới nào?
4. Vì sao database dùng chung có thể là Resource riêng trong khi pod thường không cần entity?
5. Những tín hiệu nào cho thấy một Component đang gom quá nhiều đơn vị độc lập?
6. Lifecycle của API có thể khác lifecycle của Component cung cấp nó không?
7. Owner trong Catalog có tự cấp quyền deploy hoặc quyền truy cập tài nguyên không?

**Gợi ý:** mô hình theo trách nhiệm và vòng đời; API riêng khi contract cần được consumer khám phá và quản lý; Domain gom các System theo năng lực nghiệp vụ; Resource có owner/vòng đời riêng còn pod là runtime instance; tách Component khi release, owner hoặc vận hành độc lập; lifecycle phản ánh từng entity; authorization cần được kiểm tra riêng ở portal và hệ thống đích.

## Tài liệu tham khảo

- [Backstage – Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/) — cấu trúc entity và các trường theo từng kind.
- [Backstage – Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/) — quan hệ giữa Component, API, Resource, System, Domain và tổ chức.
- [Backstage – Software Catalog](https://backstage.io/docs/features/software-catalog/) — tổng quan mô hình và trải nghiệm Catalog.
- [Backstage – Catalog Concepts](https://backstage.io/docs/features/software-catalog/descriptor-format/#kind) — các kind và ngữ nghĩa entity.
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — xử lý entity, relation và vòng đời trong Catalog.

Ví dụ trong bài là mô hình tham khảo. Kind, field, relation và lifecycle cần được chuẩn hóa theo phiên bản Backstage, nguồn metadata và cách tổ chức thực tế của doanh nghiệp.
