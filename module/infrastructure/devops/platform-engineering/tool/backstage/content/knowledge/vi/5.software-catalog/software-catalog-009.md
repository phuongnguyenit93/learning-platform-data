# Thiết lập quy ước metadata dùng chung trong tổ chức với Backstage Software Catalog

## 1. Vì sao tổ chức cần một quy ước metadata?

Trong module **DEVOPS_BACKSTAGE**, Backstage cung cấp developer portal kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ. Khi số lượng dịch vụ, API, thư viện, nhóm và hệ thống tăng lên, mỗi nhóm có thể tự khai báo entity theo cách riêng. Một nhóm dùng `team`, nhóm khác dùng `owner-team`; một nơi ghi `tier-1`, nơi khác ghi `critical`; có dịch vụ dùng namespace `commerce`, nơi khác lại đưa tên team vào namespace. Catalog vẫn có thể ingest các descriptor này, nhưng dữ liệu trở nên khó tìm kiếm, khó so sánh và khó dùng làm đầu vào cho tự động hóa.

**Quy ước metadata dùng chung** là tập nguyên tắc và từ điển dữ liệu giúp mọi nhóm mô tả entity theo cùng một ngôn ngữ. Quy ước cần trả lời rõ:

- Một entity được định danh bằng tên và namespace nào?
- Tổ chức phân loại Component, API, Resource, System và Domain ra sao?
- Owner phải trỏ tới loại entity nào?
- Các giá trị type, lifecycle, tier, runtime và data classification được chuẩn hóa thế nào?
- Khi nào dùng labels, tags, annotations và các trường trong `spec`?
- Ai sở hữu từ điển metadata, ai duyệt thay đổi và làm sao phát hiện dữ liệu không tuân thủ?

Mục tiêu không phải ép mọi nhóm dùng một bộ metadata khổng lồ. Mục tiêu là tạo **phần lõi nhất quán**, cho phép mở rộng có kiểm soát theo từng domain và tích hợp.

## 2. Nguyên tắc thiết kế

Một quy ước tốt nên dựa trên các nguyên tắc sau:

1. **Có ý nghĩa rõ ràng:** mỗi trường trả lời một câu hỏi cụ thể; không dùng cùng một key cho nhiều khái niệm.
2. **Có từ điển giá trị:** các trường phân loại có tập giá trị được định nghĩa, giải thích và có ví dụ.
3. **Ổn định theo thời gian:** định danh entity không thay đổi chỉ vì tên hiển thị hoặc cơ cấu tổ chức thay đổi.
4. **Có nguồn dữ liệu đáng tin cậy:** xác định ai tạo, ai cập nhật và hệ thống nào là nguồn sự thật của từng trường.
5. **Có thể kiểm tra tự động:** quy ước đủ cụ thể để viết policy, kiểm tra schema hoặc CI validation.
6. **Dùng đúng chỗ:** trường chuẩn của Catalog đặt trong `metadata` hoặc `spec`; metadata tích hợp đặt trong annotations; từ khóa khám phá đặt trong tags.
7. **Không làm lộ dữ liệu nhạy cảm:** Catalog metadata thường được nhiều người dùng đọc; không lưu token, mật khẩu, private key hay dữ liệu cá nhân không cần thiết.
8. **Tiến hóa có quản trị:** có phiên bản, thời hạn chuyển đổi và quy trình ngừng sử dụng giá trị cũ.

Quy ước nên được thiết kế cùng các nhóm Platform, SRE, Security, chủ sở hữu domain và đại diện nhóm phát triển. Nếu chỉ một nhóm tự đặt taxonomy mà không kiểm tra nhu cầu thực tế, các nhóm khác thường sẽ tạo trường riêng để né quy ước.

## 3. Phân chia metadata theo lớp

Trước khi chọn tên field, hãy phân biệt bốn lớp dữ liệu trong entity descriptor:

| Lớp | Nơi khai báo | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- | --- |
| Định danh và thông tin mô tả | `metadata` | Entity là ai, hiển thị thế nào? | `name`, `namespace`, `title`, `description` |
| Phân loại và mở rộng | `metadata.labels`, `metadata.tags`, `metadata.annotations` | Entity thuộc nhóm nào, được tìm thấy bằng từ khóa nào, liên kết với công cụ nào? | `platform.example.com/tier`, `java`, `github.com/project-slug` |
| Nghiệp vụ và quan hệ | `spec` theo từng `kind` | Entity có loại, vòng đời, owner, system và quan hệ nào? | `type`, `lifecycle`, `owner`, `system`, `dependsOn` |
| Nguồn quản lý và trạng thái Catalog | Do Catalog/provider quản lý hoặc do hệ thống ingest tạo | Entity đến từ đâu, được quản lý thế nào? | Annotation quản lý location/origin do Catalog duy trì |

Không tạo một annotation riêng để thay thế trường chuẩn đã có. Ví dụ, owner của Component nên được khai báo trong `spec.owner`; không tạo `metadata.annotations.owner-team` làm bản sao không đồng bộ.

## 4. Xây dựng từ điển metadata (metadata dictionary)

Từ điển metadata là tài liệu chuẩn của tổ chức. Mỗi trường cần có ít nhất:

- **Tên chuẩn** và vị trí trong entity descriptor.
- **Định nghĩa nghiệp vụ:** trường mô tả điều gì và không mô tả điều gì.
- **Loại dữ liệu:** chuỗi, danh sách, entity reference hoặc map.
- **Bắt buộc/tùy chọn:** áp dụng cho kind hoặc nhóm entity nào.
- **Tập giá trị hợp lệ:** giá trị được phép, ý nghĩa và ví dụ.
- **Nguồn sự thật:** repository, CMDB, IdP, hệ thống CI/CD hoặc người sở hữu.
- **Người chịu trách nhiệm:** nhóm có quyền đề xuất và phê duyệt thay đổi.
- **Quy tắc kiểm tra:** kiểm tra định dạng, quan hệ và mức độ đầy đủ.
- **Chính sách vòng đời:** cách thay thế, deprecated và xóa giá trị.

Ví dụ một phần từ điển dùng chung:

| Trường chuẩn | Vị trí | Định nghĩa | Giá trị/định dạng | Áp dụng |
| --- | --- | --- | --- | --- |
| Tên entity | `metadata.name` | Định danh ổn định, duy nhất trong phạm vi kind/namespace | Slug chữ thường theo quy ước | Mọi entity |
| Namespace | `metadata.namespace` | Phạm vi tên trong Catalog | Namespace do tổ chức quản lý; mặc định `default` nếu không khai báo | Mọi entity |
| Tên hiển thị | `metadata.title` | Tên dễ đọc cho con người | Chuỗi ngắn, có thể có khoảng trắng | Entity cần hiển thị |
| Mô tả | `metadata.description` | Năng lực và phạm vi chính | Một hoặc vài câu ngắn, không chứa secret | Entity cần khám phá |
| Loại Component | `spec.type` | Hình thức kỹ thuật/chức năng của Component | `service`, `website`, `library`, `worker`, `job` theo taxonomy nội bộ | Component |
| Vòng đời | `spec.lifecycle` | Giai đoạn vận hành của Component | `experimental`, `production`, `deprecated` theo chính sách tổ chức | Component |
| Owner | `spec.owner` | Nhóm/cá nhân chịu trách nhiệm | Entity reference tới Group hoặc User phù hợp | Component, API, Resource và kind có hỗ trợ |
| Tier | Label `platform.example.com/tier` | Mức độ quan trọng vận hành | `tier-1`, `tier-2`, `tier-3` | Entity được đánh giá criticality |
| Runtime | Label `platform.example.com/runtime` | Nền tảng thực thi chính | `java`, `nodejs`, `python`, `go`, `dotnet`, `other` | Component có runtime |
| Data classification | Label `platform.example.com/data-classification` | Mức phân loại dữ liệu do dịch vụ xử lý | Giá trị theo chính sách Security | Entity xử lý dữ liệu |
| Repository | Annotation theo SCM | Liên kết repository nguồn | Convention do integration hỗ trợ | Entity có source repository |

Các giá trị trong bảng là **ví dụ taxonomy**, không phải danh sách enum mặc định bắt buộc của Backstage. Tổ chức cần xác nhận chúng với chính sách vận hành, bảo mật và công nghệ thực tế. Một trường chỉ nên bắt buộc khi nhóm có cách lấy dữ liệu đáng tin cậy.

## 5. Chuẩn hóa định danh: kind, name và namespace

### 5.1. Chọn kind đúng với bản chất entity

Không dùng một loại entity chung cho mọi đối tượng. Hãy thống nhất cách sử dụng các kind chính:

| Kind | Dùng để mô tả | Ví dụ |
| --- | --- | --- |
| `Component` | Thành phần phần mềm có thể được sở hữu và phát triển | API, website, worker, thư viện |
| `API` | Hợp đồng giao tiếp được cung cấp | REST API, GraphQL API, event API |
| `Resource` | Hạ tầng/tài nguyên mà phần mềm sử dụng hoặc phụ thuộc | Database, bucket, queue |
| `System` | Nhóm các Component và API cùng phục vụ một năng lực sản phẩm/nghiệp vụ | Commerce Platform |
| `Domain` | Phạm vi nghiệp vụ cấp cao | Commerce, Identity |
| `Group` | Nhóm tổ chức sở hữu hoặc cộng tác | Payments Team, Platform Team |
| `User` | Danh tính người dùng trong mô hình Catalog | Người dùng được đồng bộ từ identity source |

Ví dụ, `payments-api` thường là Component; hợp đồng HTTP mà nó cung cấp là API; database mà nó truy cập có thể là Resource. Không đặt tất cả ba đối tượng thành Component chỉ để tiện khai báo.

### 5.2. Quy ước name

Chọn một mẫu tên dễ dự đoán, ví dụ:

~~~text
<capability>-<role>
~~~

| Loại | Ví dụ |
| --- | --- |
| Component API | `payments-api`, `orders-api` |
| Website | `customer-portal`, `developer-portal` |
| Worker | `invoice-worker`, `notification-worker` |
| Resource | `orders-db`, `events-queue` |
| System | `commerce-platform`, `identity-platform` |
| Domain | `commerce`, `identity` |

Không đưa môi trường như `dev`, `staging`, `prod` vào tên entity nếu môi trường không phải là một entity độc lập theo mô hình Catalog. Thông tin triển khai theo môi trường có thể được thể hiện bằng resource, relation hoặc metadata tích hợp phù hợp.

### 5.3. Quy ước namespace

Chọn rõ namespace biểu thị điều gì. Một tổ chức có thể dùng namespace theo business unit, subsidiary hoặc tenant. Tránh dùng namespace khi chỉ muốn ghi owner team, vì owner đã có trường quan hệ riêng.

Ví dụ:

~~~text
component:commerce/payments-api
component:platform/developer-portal
group:commerce/payments-team
system:commerce/commerce-platform
~~~

Entity reference đầy đủ có dạng `<kind>:<namespace>/<name>`. Nếu bỏ namespace trong descriptor, Catalog dùng namespace mặc định `default`. Hãy chọn một quy ước chung và dùng nhất quán; thay đổi namespace sau khi có nhiều quan hệ tham chiếu sẽ làm tăng chi phí migration.

Namespace là phạm vi định danh trong Catalog, **không phải ranh giới phân quyền hay cơ chế cô lập tenant**. Nếu tổ chức cần giới hạn ai được xem hoặc sửa entity, hãy thiết kế Catalog permissions và quyền truy cập ở lớp phù hợp; không dựa vào việc chia namespace để bảo vệ dữ liệu.

## 6. Chuẩn hóa type, lifecycle và ownership

### 6.1. spec.type: loại chức năng

Với Component, `spec.type` mô tả Component thuộc loại nào. Ví dụ tổ chức có thể định nghĩa:

| Giá trị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `service` | Backend service hoặc API runtime | `payments-api` |
| `website` | Ứng dụng web/frontend | `developer-portal` |
| `library` | Thư viện được nhiều package dùng | `auth-client` |
| `worker` | Tiến trình nền xử lý tác vụ | `invoice-worker` |
| `job` | Tác vụ chạy theo lịch hoặc theo đợt | `billing-reconciliation` |

Đây là taxonomy do tổ chức quản lý. Tránh tạo các giá trị gần nghĩa như `backend`, `api-service`, `server` nếu chúng cùng biểu thị một nhóm Component mà không có định nghĩa khác biệt.

### 6.2. spec.lifecycle: giai đoạn vòng đời

Một quy ước phổ biến là:

- `experimental`: đang thử nghiệm, chưa được cam kết vận hành như dịch vụ chính thức.
- `production`: đang được sử dụng trong môi trường vận hành chính thức.
- `deprecated`: đã có kế hoạch ngừng sử dụng hoặc thay thế; cần chỉ rõ hướng chuyển đổi.

Lifecycle không đồng nghĩa với môi trường deployment. Một Component có thể đang chạy ở production nhưng lifecycle là deprecated vì tổ chức đang thay thế nó. Không dùng lifecycle để ghi `dev`, `test`, `staging` hoặc `prod`.

Nếu cần phân biệt thêm giai đoạn như `sunset` hoặc `maintenance`, hãy thống nhất ý nghĩa và cách automation xử lý trước khi thêm giá trị mới.

### 6.3. spec.owner: trách nhiệm phải trỏ tới entity

Quy ước ownership nên yêu cầu Component có owner rõ ràng và owner trỏ tới Group/User đã được Catalog nhận diện. Với dịch vụ do team vận hành, ưu tiên Group:

~~~yaml
spec:
  owner: group:commerce/payments-team
~~~

Không ghi tên tự do như `Payments Team`, email tùy ý hoặc Slack channel vào `spec.owner`. Dữ liệu owner cần là entity reference. Nếu nhóm chưa tồn tại, đồng bộ hoặc khai báo Group trước, sau đó liên kết Component.

Một chính sách ownership nên xác định:

- Ai có quyền tạo và thay đổi Group?
- Group nào là owner chính thức của dịch vụ?
- Cách xử lý dịch vụ không còn owner hoặc team đã giải thể?
- Có cho phép User làm owner trực tiếp hay chỉ dùng Group?
- Ai chịu trách nhiệm cập nhật owner khi chuyển giao dịch vụ?

## 7. Mô hình Domain và System

Để Catalog thể hiện bức tranh nghiệp vụ, tổ chức có thể dùng:

- **Domain**: phạm vi nghiệp vụ lớn, ví dụ Commerce hoặc Identity.
- **System**: tập hợp Component/API cùng phục vụ một sản phẩm hoặc năng lực, ví dụ Commerce Platform.
- **Component**: đơn vị phần mềm cụ thể, ví dụ Payments API hoặc Orders Worker.

Quan hệ điển hình:

~~~mermaid
flowchart TD
  Domain["Domain: commerce"]
  System["System: commerce-platform"]
  API["Component: orders-api"]
  Worker["Component: invoice-worker"]
  DB["Resource: orders-db"]
  Contract["API: orders-http-api"]
  Domain --> System
  System --> API
  System --> Worker
  API -->|"dependsOn"| DB
  API -->|"providesApi"| Contract
~~~

Ví dụ descriptor rút gọn:

~~~yaml
# system.yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce-platform
  namespace: commerce
  title: Commerce Platform
spec:
  owner: group:commerce/commerce-team
  domain: commerce
~~~

~~~yaml
# component.yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  namespace: commerce
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
  system: commerce-platform
  dependsOn:
    - resource:commerce/orders-db
  providesApis:
    - orders-http-api
~~~

Trong ví dụ, System liên kết với Domain qua `spec.domain`; Component liên kết với System qua `spec.system`. Các entity được tham chiếu như Domain, Group, Resource và API phải được đăng ký và resolve đúng. Không tự thêm trường `spec.domain` vào Component nếu schema kind đó không định nghĩa trường này.

## 8. Chuẩn hóa labels, tags và annotations

### 8.1. Labels cho thuộc tính phân loại có kiểm soát

Tổ chức nên chọn một prefix domain do mình kiểm soát, ví dụ `platform.example.com/`, sau đó công bố danh mục key:

| Label key | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| `platform.example.com/tier` | `tier-1`, `tier-2`, `tier-3` | Mức độ quan trọng vận hành |
| `platform.example.com/runtime` | `java`, `nodejs`, `python`, `go` | Runtime chính |
| `platform.example.com/criticality` | `critical`, `high`, `medium`, `low` | Mức ảnh hưởng nếu dịch vụ gián đoạn |
| `platform.example.com/data-classification` | `public`, `internal`, `confidential`, `restricted` | Phân loại dữ liệu theo chính sách Security |
| `platform.example.com/compliance-scope` | `pci`, `none`, hoặc mã scope đã định nghĩa | Phạm vi kiểm soát tuân thủ |

Không bắt buộc mọi entity có mọi label. Từ điển phải ghi rõ loại entity áp dụng, nguồn dữ liệu và quy tắc giá trị. Ví dụ, label data classification chỉ áp dụng cho entity xử lý hoặc lưu trữ dữ liệu; không gắn nhãn tùy tiện lên một Group.

Không tạo hai key biểu thị cùng một điều như `tier` và `criticality` nếu tổ chức chưa định nghĩa rõ sự khác nhau. Nếu tier đo mức ưu tiên vận hành còn criticality đo ảnh hưởng nghiệp vụ, phải ghi riêng định nghĩa, tiêu chí và người chịu trách nhiệm.

### 8.2. Tags cho khám phá

`metadata.tags` là danh sách từ khóa giúp người dùng khám phá entity. Có thể dùng tags như `customer-facing`, `event-driven`, `payments` hoặc `data-platform`. Tags không nên thay thế trường có cấu trúc nếu giá trị cần được kiểm soát hoặc dùng trong policy.

Quy ước tags nên có:

- Dạng chữ thường, dùng dấu gạch nối để dễ đọc.
- Tránh biến thể số ít/số nhiều không cần thiết.
- Không đưa thông tin cá nhân hoặc bí mật vào tag.
- Có thể cho phép từ khóa tự do, nhưng những tag phổ biến cần có danh sách gợi ý để giảm trùng nghĩa.

### 8.3. Annotations cho tích hợp

Annotations chứa metadata cho plugin hoặc hệ thống khác. Ưu tiên convention do Backstage hoặc integration công bố:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/orders-api
    backstage.io/techdocs-ref: dir:.
~~~

Nếu tổ chức cần annotation riêng, dùng prefix domain do tổ chức sở hữu, ví dụ `platform.example.com/service-id`. Tài liệu phải nêu consumer nào đọc key đó và điều gì xảy ra khi thiếu hoặc sai giá trị.

Không ghi đè các annotation do Catalog quản lý, ví dụ annotation liên quan tới managed location/origin hoặc trạng thái orphan. Không đặt token, password, kubeconfig hoặc private key trong annotation.

## 9. Ví dụ quy ước hoàn chỉnh cho một Component

Ví dụ dưới đây kết hợp định danh, mô tả, taxonomy, tích hợp và quan hệ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  namespace: commerce
  title: Orders API
  description: API tiếp nhận và quản lý vòng đời đơn hàng thương mại
  tags:
    - customer-facing
    - order-management
  labels:
    platform.example.com/tier: tier-1
    platform.example.com/runtime: java
    platform.example.com/criticality: high
    platform.example.com/data-classification: confidential
  annotations:
    github.com/project-slug: acme/orders-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
  system: commerce-platform
  dependsOn:
    - resource:commerce/orders-db
  providesApis:
    - orders-http-api
~~~

Trước khi dùng mẫu này, nhóm cần xác nhận các entity `group:commerce/orders-team`, `system:commerce/commerce-platform`, `resource:commerce/orders-db` và API tương ứng đã tồn tại hoặc có quy trình đăng ký. Nếu một giá trị như tier hoặc data classification chưa được xác định, không tự điền một giá trị có vẻ hợp lý; hãy lấy từ nguồn sự thật do tổ chức quy định.

## 10. Nguồn sự thật và trách nhiệm cập nhật

Một quy ước metadata chỉ có hiệu quả khi biết ai là người chịu trách nhiệm cho dữ liệu. Nên lập ma trận ownership:

| Dữ liệu | Nguồn sự thật gợi ý | Người chịu trách nhiệm | Cách đồng bộ |
| --- | --- | --- | --- |
| Entity name và descriptor | Repository của Component hoặc nguồn catalog chính thức | Nhóm phát triển/owner | Pull request, Catalog ingestion |
| Group và User | Identity provider hoặc nguồn tổ chức | IAM/People Operations | Catalog provider/sync job |
| Owner | Quan hệ trong descriptor hoặc nguồn ownership đã thống nhất | Nhóm Platform và service owner | Review metadata, validation |
| Domain/System | Taxonomy kiến trúc nghiệp vụ | Domain owner/Architecture | Quy trình đăng ký và phê duyệt |
| Tier/criticality | Chính sách SRE và đánh giá nghiệp vụ | SRE/Product/Service owner | Review định kỳ hoặc pipeline |
| Runtime | Manifest/build metadata hoặc khai báo của service owner | Nhóm phát triển | CI hoặc descriptor |
| Data classification | Data governance/Security | Data owner/Security | Quy trình phân loại được phê duyệt |
| Repository/TechDocs reference | SCM và cấu trúc tài liệu | Nhóm phát triển/Platform | Annotation trong descriptor |

Tránh để cùng một trường được chỉnh sửa độc lập ở nhiều hệ thống mà không có quy tắc ưu tiên. Ví dụ, nếu owner được đồng bộ từ một CMDB, cần xác định descriptor có được phép ghi đè hay không. Nếu repository là nguồn sự thật, quy trình review pull request phải bảo đảm người thay đổi có quyền và biết trách nhiệm của owner mới.

## 11. Quản trị thay đổi quy ước

Taxonomy sẽ phát triển khi tổ chức thêm công nghệ, chia/tách domain hoặc thay đổi chính sách. Hãy công bố quy trình thay đổi:

1. **Đề xuất:** người dùng mô tả nhu cầu, trường/giá trị mới, entity áp dụng và lý do không thể dùng giá trị hiện có.
2. **Đánh giá:** owner của taxonomy kiểm tra trùng lặp, phạm vi, nguồn dữ liệu và tác động tới policy/integration.
3. **Phê duyệt:** nhóm Platform cùng domain/Security/SRE liên quan xác nhận thay đổi.
4. **Cập nhật từ điển:** bổ sung định nghĩa, ví dụ, validation và ngày hiệu lực.
5. **Chuyển đổi:** lập kế hoạch thay thế key/value cũ, cập nhật entity và automation.
6. **Ngừng sử dụng:** đánh dấu deprecated, thông báo thời hạn và chỉ xóa khi consumer không còn phụ thuộc.

Không đổi nghĩa của một label mà vẫn giữ nguyên key. Ví dụ, nếu `tier-1` trước đây biểu thị criticality nhưng sau này lại dùng cho SLA, cần tạo trường hoặc taxonomy mới thay vì đổi ý nghĩa ngầm. Nếu buộc phải đổi tên key, hãy hỗ trợ giai đoạn song song, migration và kiểm tra consumer.

### Ví dụ bảng migration

| Giá trị cũ | Giá trị chuẩn | Hành động |
| --- | --- | --- |
| `backend`, `api-service` | `service` | Chuyển `spec.type` theo định nghĩa mới |
| `prod`, `live` | `production` | Chuẩn hóa `spec.lifecycle` |
| `critical` trong key cũ | `tier-1` hoặc criticality chuẩn | Xác định ý nghĩa trước khi chuyển |
| `owner-team` trong annotation | `spec.owner` | Resolve Group và cập nhật entity reference |
| `node` | `nodejs` | Chuẩn hóa runtime label nếu dictionary quy định |

Không chạy thay thế chuỗi hàng loạt khi chưa biết ngữ nghĩa của từng giá trị. Cùng từ `critical` có thể đang được dùng để chỉ tier vận hành hoặc mức phân loại dữ liệu; migration cần dựa vào context và nguồn dữ liệu.

## 12. Kiểm tra và thực thi quy ước

Có thể áp dụng nhiều lớp kiểm tra, từ nhẹ đến nghiêm:

| Lớp | Kiểm tra | Thời điểm |
| --- | --- | --- |
| YAML/descriptor | Cú pháp, schema và entity kind | Khi commit/CI hoặc Catalog ingest |
| Quy ước định danh | Name, namespace và entity reference theo policy | Pull request/CI |
| Completeness | Owner, type, lifecycle và các trường bắt buộc theo loại entity | CI/Catalog policy |
| Taxonomy | Giá trị labels/tags/type/lifecycle nằm trong từ điển | CI hoặc policy backend |
| Relationship | Owner, System, API, Resource reference resolve được | Catalog processing và kiểm tra định kỳ |
| Security | Không có secret/PII không được phép, classification phù hợp | Secret scanning và governance |
| Freshness | Metadata quan trọng được cập nhật đúng hạn | Báo cáo định kỳ |

Backstage Catalog có cơ chế xác thực entity và xử lý dữ liệu qua processor/provider; tổ chức cũng có thể mở rộng validation/policy theo phiên bản và kiến trúc backend đang dùng. Cú pháp YAML hợp lệ không đồng nghĩa mọi quy ước nội bộ đã được đáp ứng. Hãy đặt policy ở đúng nơi và tạo phản hồi đủ rõ để owner biết cần sửa trường nào.

### Mẫu quy tắc kiểm tra ở mức khái niệm

~~~text
IF entity.kind == Component:
  REQUIRE metadata.name
  REQUIRE spec.type IN component_type_dictionary
  REQUIRE spec.lifecycle IN lifecycle_dictionary
  REQUIRE spec.owner resolves to an approved Group
  IF entity handles customer or regulated data:
    REQUIRE platform.example.com/data-classification
  IF entity is production-critical:
    REQUIRE platform.example.com/tier
~~~

Đây là pseudo-rule để diễn tả chính sách, không phải cú pháp cấu hình Backstage có thể sao chép chạy trực tiếp. Khi triển khai, chọn cơ chế policy phù hợp với phiên bản Backstage và yêu cầu enforcement của tổ chức.

### Tránh biến quy ước thành rào cản

- Bắt buộc các trường thiết yếu mà tổ chức có thể duy trì.
- Cho phép giá trị `unknown` hoặc trạng thái chưa phân loại chỉ khi có định nghĩa, owner và thời hạn xử lý rõ ràng; tránh biến nó thành cách điền mặc định vô thời hạn.
- Phân biệt lỗi chặn merge với cảnh báo cần khắc phục.
- Cung cấp template và ví dụ để nhóm khai báo đúng ngay từ đầu.
- Theo dõi tỷ lệ entity có owner hợp lệ, metadata đầy đủ và taxonomy chuẩn thay vì chỉ đếm số trường.

## 13. Đưa quy ước vào Software Templates và TechDocs

Quy ước sẽ được áp dụng hiệu quả hơn nếu tích hợp vào quy trình tạo dịch vụ:

**Software Templates**

- Đưa các trường metadata chuẩn vào form tạo Component.
- Sinh sẵn `catalog-info.yaml` với `kind`, `name`, `namespace`, `owner`, `type`, `lifecycle` và labels phù hợp.
- Lấy danh sách Group/Domain/System từ nguồn dữ liệu đáng tin cậy thay vì để người dùng nhập văn bản tự do.
- Không tự gán tier hoặc data classification khi chưa có dữ liệu được phê duyệt.

**TechDocs**

- Công bố metadata dictionary, ví dụ entity descriptor và quy tắc naming.
- Mô tả ai được phép thay đổi taxonomy và cách đề xuất giá trị mới.
- Duy trì hướng dẫn migration và các trường deprecated cùng tài liệu của quy ước.

**Software Catalog**

- Dùng owner và quan hệ Domain/System để điều hướng trách nhiệm.
- Hiển thị labels/annotations hữu ích cho người dùng và plugin tương ứng.
- Theo dõi entity thiếu owner, sai taxonomy hoặc không có nguồn quản lý rõ ràng.

Như vậy, Catalog trở thành nơi tiêu thụ dữ liệu chuẩn, Templates là điểm tạo dữ liệu chuẩn, còn TechDocs là nơi công bố cách hiểu và quy trình quản trị.

## 14. Lộ trình triển khai trong tổ chức

Một cách triển khai thực tế là chia thành các giai đoạn:

1. **Khảo sát:** thu thập descriptor hiện tại, phân nhóm các giá trị trùng nghĩa và xác định các trường đang được dùng trong plugin/automation.
2. **Thiết kế lõi:** thống nhất kind, name, namespace, owner, type, lifecycle, Domain/System và một số labels thiết yếu.
3. **Thí điểm:** chọn một domain, áp dụng dictionary và template cho một nhóm Component đại diện.
4. **Tự động hóa:** thêm validation, báo cáo entity không tuân thủ và kiểm tra reference.
5. **Mở rộng:** công bố quy ước, onboarding các domain khác và đưa vào pull request workflow.
6. **Cải tiến:** theo dõi chất lượng, thu nhận phản hồi và quản trị thay đổi taxonomy.

Không cần chuẩn hóa toàn bộ entity trước khi bắt đầu sử dụng Catalog. Hãy bắt đầu với các trường tạo ra giá trị rõ ràng như name, namespace, owner, type và lifecycle; sau đó thêm taxonomy khi có consumer và người chịu trách nhiệm.

## 15. Bài tập thực hành

**Tình huống:** Tổ chức có ba domain: Commerce, Identity và Developer Platform. Mỗi domain có nhiều Component và nhóm owner riêng. Hiện tại Catalog có các giá trị không thống nhất: `prod`, `production`, `live`; `backend`, `api-service`; owner có lúc là tên team, có lúc là email cá nhân.

**Yêu cầu:**

1. Đề xuất quy ước kind, name và namespace cho ba domain.
2. Xây từ điển `spec.type`, `spec.lifecycle` và các label tier/runtime/data-classification.
3. Chỉ rõ owner phải là entity reference tới Group hay User; xác định nguồn đồng bộ Group.
4. Xác định Domain/System và quan hệ của Component với System.
5. Phân loại các metadata hiện có vào `metadata`, `spec`, labels, tags hoặc annotations.
6. Lập bảng migration cho các giá trị cũ và quy định thời gian chuyển đổi.
7. Thiết kế ít nhất ba validation rule có thể chạy trong CI hoặc Catalog processing.
8. Đưa các trường bắt buộc vào Software Template và công bố từ điển trong TechDocs.

**Tiêu chí hoàn thành:** Hai nhóm khác nhau có thể tạo descriptor cho cùng loại Component và vẫn dùng cùng định nghĩa, key, tập giá trị, entity reference và cách kiểm tra. Dữ liệu quan trọng có nguồn sự thật và owner rõ ràng; giá trị mới có quy trình phê duyệt.

## 16. Checklist cho người quản trị Catalog

- [ ] Có từ điển metadata công bố và có người chịu trách nhiệm.
- [ ] Kind, name và namespace có quy ước thống nhất.
- [ ] Owner dùng entity reference và có nguồn Group/User đáng tin cậy.
- [ ] Type và lifecycle có định nghĩa cùng tập giá trị được phê duyệt.
- [ ] Domain/System được dùng nhất quán để thể hiện cấu trúc nghiệp vụ.
- [ ] Labels có prefix, định nghĩa, giá trị và entity scope rõ ràng.
- [ ] Tags được dùng cho khám phá, không thay thế taxonomy có cấu trúc.
- [ ] Annotations tuân theo convention của consumer và không chứa secret.
- [ ] Các annotation do Catalog quản lý không bị ghi đè.
- [ ] Có validation, báo cáo completeness và kiểm tra quan hệ.
- [ ] Software Templates sinh metadata theo quy ước.
- [ ] TechDocs công bố dictionary, quy trình thay đổi và migration.
- [ ] Giá trị deprecated có kế hoạch chuyển đổi và ngày kết thúc.

## 17. Ghi nhớ

Quy ước metadata dùng chung cần kết hợp **từ điển dữ liệu, taxonomy, nguồn sự thật, ownership và validation**. Hãy dùng trường chuẩn của Catalog cho định danh và quan hệ; dùng `spec` cho ngữ nghĩa theo kind; dùng labels cho phân loại có kiểm soát, tags cho khám phá và annotations cho tích hợp. Khi quy ước được đưa vào Software Templates, kiểm tra tự động và TechDocs, các nhóm có thể tạo dữ liệu Catalog nhất quán mà không phải ghi nhớ những quy tắc rời rạc.

## Tài liệu tham khảo

- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage — TechDocs](https://backstage.io/docs/features/techdocs/)
