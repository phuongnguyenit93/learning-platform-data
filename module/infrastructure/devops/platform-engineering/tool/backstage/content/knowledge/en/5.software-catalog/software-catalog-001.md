# Vai trò của catalog trong tìm kiếm và mô tả phần mềm

## 1. Vì sao developer portal cần Software Catalog?

Trong một tổ chức phát triển phần mềm, thông tin về hệ thống thường nằm rải rác ở nhiều nơi: mã nguồn trong Git, API trong kho đặc tả, tài nguyên trên cloud, nhóm phụ trách trong hệ thống danh tính, tài liệu trong repository, trạng thái triển khai trong công cụ CI/CD và Kubernetes. Khi một kỹ sư muốn tìm “dịch vụ thanh toán do nhóm nào sở hữu?”, “API nào được checkout sử dụng?” hoặc “tài liệu vận hành của service này ở đâu?”, họ phải tự ghép thông tin từ nhiều hệ thống.

**Software Catalog của Backstage** giải quyết vấn đề khám phá đó bằng cách xây dựng một danh mục thống nhất các thực thể phần mềm và mối quan hệ giữa chúng. Catalog giúp đội ngũ tìm kiếm, hiểu ngữ cảnh và điều hướng đến đúng mã nguồn, API, tài liệu, owner và hệ thống liên quan ngay trong developer portal.

Với module **DEVOPS_BACKSTAGE**, Catalog là nền tảng cho trải nghiệm tự phục vụ: metadata sở hữu giúp xác định nhóm chịu trách nhiệm; Software Templates có thể tạo entity metadata khi khởi tạo service; TechDocs gắn tài liệu với entity; plugin DevOps có thể hiển thị thông tin CI/CD, Kubernetes hoặc cloud theo cùng định danh entity.

Sau bài này, bạn có thể:

- Giải thích vai trò của Catalog trong việc tạo inventory phần mềm có thể tìm kiếm.
- Phân biệt **entity**, **kind**, **metadata**, **spec**, **entity reference** và **relation**.
- Mô tả cách Catalog thu thập, xử lý, lưu trữ và phục vụ metadata.
- Tổ chức quan hệ giữa Domain, System, Component, API, Resource, Group và User.
- Viết `catalog-info.yaml` có owner, tags, annotations và quan hệ phù hợp.
- Sử dụng Catalog để tìm phần mềm, xác định owner và lần theo phụ thuộc.

## 2. Catalog là bản đồ phần mềm của tổ chức

### 2.1. Catalog mô tả những gì?

Catalog lưu trữ và cung cấp khả năng khám phá **metadata về phần mềm**. Một entity có thể đại diện cho một service, thư viện, API, database, hệ thống nghiệp vụ, domain hoặc nhóm sở hữu. Các entity liên kết với nhau để hình thành bản đồ tài sản phần mềm.

Ví dụ, với một nền tảng thương mại điện tử:

- Domain `commerce` mô tả phạm vi nghiệp vụ thương mại.
- System `checkout` đại diện cho hệ thống xử lý quy trình thanh toán.
- Component `payments-api` là service thực thi một phần nghiệp vụ.
- API `payments-api` mô tả hợp đồng giao tiếp mà component cung cấp.
- Resource `payments-db` mô tả database mà service sử dụng.
- Group `payments` là nhóm chịu trách nhiệm vận hành service.

Người dùng có thể bắt đầu từ một entity rồi điều hướng đến các entity liên quan. Khi mở `payments-api`, họ có thể biết owner, system, API, dependency và tài liệu; khi mở Group `payments`, họ có thể tìm các service do nhóm phụ trách.

### 2.2. Catalog giải quyết những câu hỏi nào?

| Nhu cầu | Catalog hỗ trợ |
| --- | --- |
| Tìm service theo tên, loại hoặc tag | Tìm kiếm và lọc Component |
| Biết nhóm nào chịu trách nhiệm | Trường owner và quan hệ ownership |
| Hiểu service thuộc hệ thống nào | Quan hệ Component → System → Domain |
| Tìm hợp đồng API | Entity kind API, liên kết cung cấp/tiêu thụ API |
| Biết tài nguyên mà service phụ thuộc | Entity kind Resource và quan hệ dependency |
| Mở repository hoặc tài liệu | metadata.annotations, metadata.links và plugin tương ứng |
| Khám phá dịch vụ do một nhóm quản lý | Entity Group và bộ lọc owner |

Catalog cung cấp **ngữ cảnh và điểm điều hướng**. Nó không thay thế Git, hệ thống CI/CD, Kubernetes, cloud provider hay cơ sở dữ liệu vận hành. Ví dụ, entity Resource có thể mô tả một PostgreSQL instance và liên kết tới dashboard của nó; Catalog không tự trở thành nơi thực thi truy vấn hay đo tình trạng database.

### 2.3. Catalog không chỉ là một bảng danh sách

Một bảng inventory đơn giản thường chỉ có tên service và URL repository. Catalog còn có:

- **Định danh chuẩn:** entity có kind, namespace và name.
- **Metadata có cấu trúc:** mô tả, tag, annotation, link, owner và các thuộc tính theo kind.
- **Quan hệ:** service thuộc system nào, cung cấp API nào, phụ thuộc resource nào.
- **Nguồn metadata:** repository, cấu hình location hoặc provider tích hợp.
- **API và giao diện:** plugin Catalog cho phép tra cứu, lọc, xem chi tiết và lần theo quan hệ.

Nhờ đó, Catalog trở thành một đồ thị metadata có thể khám phá, thay vì chỉ là một trang danh sách link.

## 3. Mô hình entity: đơn vị cơ bản của Catalog

### 3.1. Entity descriptor

Một entity Backstage được mô tả bằng YAML hoặc JSON. Cấu trúc thường có các phần:

| Field | Vai trò | Ví dụ |
| --- | --- | --- |
| apiVersion | Phiên bản schema của entity descriptor | backstage.io/v1alpha1 |
| kind | Loại thực thể | Component, API, Resource, System, Group |
| metadata | Định danh và metadata chung | name, namespace, description, tags, annotations, links |
| spec | Thuộc tính nghiệp vụ theo từng kind | type, owner, lifecycle, system, dependsOn |

Ví dụ rút gọn:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
```

Trong đó metadata.name xác định tên entity; kind cho biết đây là Component; spec mô tả component là service production và thuộc nhóm payments.

metadata là phần dùng chung cho nhiều kind. spec phụ thuộc loại entity, vì vậy cấu trúc của Component khác với API hay Group. Khi tạo entity mới, cần tuân theo descriptor format của kind tương ứng và các quy ước metadata mà tổ chức thống nhất.

### 3.2. Entity reference: định danh không mơ hồ

Một entity thường được tham chiếu bằng cấu trúc:

```text
<kind>:<namespace>/<name>
```

Ví dụ:

| Entity reference | Ý nghĩa |
| --- | --- |
| component:default/payments-api | Component tên payments-api trong namespace default |
| api:default/payments-api | API cùng tên nhưng khác kind |
| resource:default/payments-db | Resource database payments-db |
| group:default/payments | Group payments |
| system:default/checkout | System checkout |
| domain:default/commerce | Domain commerce |

Nếu không khai báo metadata.namespace, Catalog thường dùng namespace mặc định default. Trong metadata quan hệ, có thể dùng short reference khi namespace mặc định được áp dụng, nhưng **dùng reference đầy đủ** giúp tài liệu rõ ràng và tránh nhầm lẫn khi tổ chức có nhiều namespace.

Hai entity có cùng name nhưng khác kind là hai định danh khác nhau. Chẳng hạn Component payments-api và API payments-api có thể cùng tồn tại: một entity mô tả ứng dụng triển khai, entity còn lại mô tả hợp đồng giao tiếp.

### 3.3. Những kind thường gặp

| Kind | Mô tả | Câu hỏi nó giúp trả lời |
| --- | --- | --- |
| **Domain** | Nhóm các hệ thống theo phạm vi nghiệp vụ lớn | Tổ chức có những miền nghiệp vụ nào? |
| **System** | Tập hợp các component và resource phối hợp để cung cấp một năng lực | Các phần nào tạo nên hệ thống checkout? |
| **Component** | Đơn vị phần mềm có thể triển khai hoặc quản lý như service, website, library, job | Service nào đang tồn tại? |
| **API** | Hợp đồng giao tiếp do hệ thống cung cấp hoặc tiêu thụ | API có schema và owner nào? |
| **Resource** | Tài nguyên hạ tầng hoặc phụ thuộc như database, bucket, queue | Service phụ thuộc tài nguyên nào? |
| **Group** | Nhóm người dùng hoặc đội ngũ trong tổ chức | Nhóm nào sở hữu component? |
| **User** | Danh tính người dùng được mô tả trong Catalog | Ai là thành viên nhóm? |
| **Location** | Vị trí chứa entity descriptor hoặc nguồn đăng ký | Catalog lấy metadata từ đâu? |
| **Template** | Mẫu tạo phần mềm, thường liên quan Scaffolder | Có thể tạo service mới từ mẫu nào? |

Không phải tổ chức nào cũng cần khai báo tất cả kind ngay từ đầu. Hãy bắt đầu với các loại entity trả lời được nhu cầu khám phá thực tế, thường là Component, API, Resource, System, Group và User; sau đó mở rộng Domain hoặc Template khi có mô hình quản trị phù hợp.

## 4. Owner và quan hệ: phần tạo nên ngữ cảnh

### 4.1. Metadata sở hữu

Trường spec.owner chỉ ra User hoặc Group chịu trách nhiệm cho entity. Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
```

Owner cho phép người dùng trả lời câu hỏi “Ai chịu trách nhiệm về service này?”. Catalog xử lý tham chiếu để tạo quan hệ ownedBy từ Component đến Group và chiều ngược lại ownerOf từ Group đến Component.

Entity Group được tham chiếu phải tồn tại và có thể được Catalog phân giải. Nếu group:default/payments không được ingest hoặc tên tham chiếu sai, quan hệ ownership sẽ không được hình thành như mong đợi. Vì vậy, metadata sở hữu chỉ có ích khi mô hình tổ chức (Group/User) cũng được đưa vào Catalog.

**Owner metadata không tự động là quyền truy cập.** spec.owner mô tả trách nhiệm sở hữu; quyết định ai được đọc entity, tạo task hoặc gọi API vẫn phụ thuộc authentication, permission policy và cấu hình backend.

### 4.2. Quan hệ giữa các entity

Một số quan hệ thường gặp:

| Quan hệ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| ownedBy / ownerOf | Entity thuộc trách nhiệm của User hoặc Group | Component được Group payments sở hữu |
| partOf / hasPart | Thành phần thuộc một System hoặc Domain | Component thuộc System checkout |
| dependsOn / dependencyOf | Một entity phụ thuộc entity khác | Component phụ thuộc Resource database |
| providesApi / apiProvidedBy | Component cung cấp API | payments-api được service thanh toán cung cấp |
| consumesApi / apiConsumedBy | Component tiêu thụ API | checkout-web gọi API thanh toán |

Các relation thường được Catalog tạo ra từ thuộc tính trong spec thông qua processing. Người khai báo entity mô tả các tham chiếu; Catalog xử lý và hiển thị các quan hệ tương ứng.

Ví dụ quan hệ:

```mermaid
flowchart TB
    D["Domain: commerce"]
    S["System: checkout"]
    C["Component: payments-api"]
    A["API: payments-api"]
    R["Resource: payments-db"]
    G["Group: payments"]

    S -->|"partOf"| D
    C -->|"partOf"| S
    C -->|"ownedBy"| G
    C -->|"providesApi"| A
    C -->|"dependsOn"| R
```

Các relation ngược chiều tương ứng là hasPart, ownerOf, apiProvidedBy và dependencyOf. Khi đọc trong giao diện, hãy kiểm tra chiều quan hệ và entity đích; một component cung cấp API khác với component tiêu thụ API.

## 5. Ví dụ mô tả một hệ thống thanh toán

Giả sử tổ chức có Domain commerce, System checkout, Component payments-api, API payments-api, Resource payments-db và Group payments. Các entity có thể được mô tả riêng bằng các file YAML trong repository.

### 5.1. Domain và System

```yaml
# commerce-domain.yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  description: Các năng lực nghiệp vụ thương mại
spec:
  owner: group:default/engineering
```

```yaml
# checkout-system.yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: checkout
  description: Hệ thống xử lý quy trình thanh toán
spec:
  domain: domain:default/commerce
  owner: group:default/payments
```

Domain nhóm các hệ thống theo phạm vi nghiệp vụ; System nhóm các component, API và resource liên quan đến một năng lực cụ thể. spec.domain liên kết System với Domain, còn spec.owner chỉ định nhóm chịu trách nhiệm.

### 5.2. Group sở hữu

```yaml
# payments-group.yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Nhóm phát triển và vận hành dịch vụ thanh toán
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments@example.com
  parent: group:default/engineering
  children: []
  members:
    - user:default/linh
```

Trong ví dụ, Group payments có một thành viên linh và có parent là Group engineering. Để quan hệ thành viên được phân giải, entity User user:default/linh và Group cha cũng phải tồn tại trong Catalog. Email trong ví dụ là địa chỉ minh họa; hãy dùng dữ liệu tổ chức đã được phê duyệt trong môi trường thật.

### 5.3. Component

```yaml
# catalog-info.yaml trong repository payments-api
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
  tags:
    - java
    - payments
    - backend
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/checkout
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/payments-db
```

Giải thích:

- type phân loại component, ví dụ service, website, library hoặc worker.
- lifecycle mô tả giai đoạn vòng đời theo quy ước tổ chức, ví dụ experimental, production, deprecated.
- owner liên kết tới Group sở hữu.
- system liên kết component với System checkout.
- providesApis khai báo API mà component cung cấp.
- dependsOn mô tả dependency tới database Resource.
- tags hỗ trợ phân loại và lọc.
- annotations cung cấp metadata để plugin khác tích hợp repository và TechDocs.

Annotation github.com/project-slug có ý nghĩa với integration/plugin GitHub tương ứng; annotation TechDocs liên kết entity với vị trí tài liệu theo cấu hình TechDocs. Annotation là chuỗi key/value có quy ước, không phải field tùy ý mà Catalog tự động hiểu thành một hành động.

### 5.4. API

```yaml
# payments-api-definition.yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  description: Hợp đồng HTTP của dịch vụ thanh toán
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/checkout
  definition: |
    openapi: 3.0.3
    info:
      title: Payments API
      version: 1.0.0
    paths:
      /payments:
        post:
          summary: Tạo yêu cầu thanh toán
          responses:
            '200':
              description: Yêu cầu được tiếp nhận
```

Entity API mô tả hợp đồng và thông tin quản trị của API. Nội dung definition trong ví dụ được rút gọn để minh họa cấu trúc; khi dùng thực tế, thay bằng OpenAPI document đầy đủ và hợp lệ. Entity API được component liên kết thông qua providesApis, nhờ đó người dùng có thể đi từ service đến hợp đồng mà service cung cấp.

### 5.5. Resource

```yaml
# payments-db.yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
  description: PostgreSQL lưu trữ giao dịch thanh toán
spec:
  type: database
  owner: group:default/payments
  system: system:default/checkout
```

Resource mô tả một dependency hạ tầng có ý nghĩa với phần mềm. Catalog có thể lưu link tới dashboard, runbook hoặc trang quản trị qua metadata.links/annotations. Thông tin kết nối thực tế, mật khẩu và credential không nên được đưa vào entity descriptor.

Trong ví dụ này, mỗi descriptor được đặt ở một file riêng. Catalog phải ingest từng file qua location phù hợp hoặc khám phá chúng bằng provider; chỉ đăng ký file catalog-info.yaml của Component không tự động làm cho các file Domain, System, Group, API và Resource khác được ingest. Nếu dùng một nguồn chứa nhiều entity, có thể đặt các YAML document trong cùng một nguồn theo định dạng mà location/provider hỗ trợ.

## 6. Metadata đến Catalog bằng cách nào?

Catalog cần biết **nguồn nào chứa entity descriptor**. Có hai cách khái quát:

### 6.1. Catalog location

Một location chỉ ra vị trí có entity descriptor. Với thử nghiệm hoặc số lượng repository nhỏ, có thể khai báo URL trong cấu hình:

```yaml
catalog:
  locations:
    - type: url
      target: https://raw.githubusercontent.com/acme/payments-api/main/catalog-info.yaml
      rules:
        - allow: [Component, API, Resource]
```

Đường dẫn ví dụ là URL raw của file YAML trong Git. Cấu hình location cho phép Catalog bắt đầu ingest các entity ở vị trí được chỉ định. Tùy loại location và integration, Catalog có thể hỗ trợ nhiều định dạng nguồn khác nhau.

Một cách phổ biến khác là người phát triển mở trang Catalog và dùng luồng **Register Existing Component** để đăng ký vị trí chứa catalog-info.yaml. Luồng này giúp đưa một repository hoặc descriptor vào Catalog; nó không tự động chứng minh rằng mọi metadata trong file đều chính xác.

### 6.2. Entity provider

Khi số repository lớn hoặc metadata cần đồng bộ từ tổ chức SCM/CMDB, có thể dùng **entity provider** của integration/plugin tương ứng. Provider khám phá nguồn theo cấu hình, sau đó phát hiện và cập nhật các entity vào Catalog. Ví dụ, provider có thể đồng bộ repository và thông tin tổ chức từ Git hosting.

Lựa chọn tổng quát:

| Phương thức | Phù hợp khi | Điểm cần quản lý |
| --- | --- | --- |
| Static location trong cấu hình | Demo, POC, một số nguồn cố định | Cập nhật URL, quyền truy cập và vòng đời location |
| Đăng ký từ giao diện | Onboarding repository hoặc thử nghiệm | Người đăng ký, quyền đăng ký và tính nhất quán metadata |
| Entity provider | Nhiều repository hoặc nguồn tổ chức được quản lý tập trung | Credential, lịch đồng bộ, phạm vi discovery và xử lý entity bị xóa |

Trong môi trường doanh nghiệp, nên xác định rõ **nguồn có thẩm quyền** cho từng nhóm metadata. Ví dụ, repository có thể là nguồn chuẩn cho mô tả service và annotation; hệ thống danh tính là nguồn chuẩn cho User/Group; integration hạ tầng là nguồn chuẩn cho một số Resource. Không nên để nhiều nguồn cùng ghi đè một thuộc tính mà không có quy tắc ưu tiên.

## 7. Pipeline xử lý entity

Catalog không chỉ đọc YAML rồi đưa nguyên văn lên trang. Entity đi qua pipeline xử lý để xác thực, chuẩn hóa và xây dựng quan hệ.

```mermaid
flowchart LR
    SRC["Git / URL location / Entity Provider"]
    ING["Ingestion"]
    PROC["Entity processors<br/>Validate, normalize,<br/>resolve references"]
    ST["Stitching<br/>Build relations"]
    DB[("Catalog database")]
    API["Catalog backend API"]
    UI["Catalog frontend / Search"]

    SRC --> ING --> PROC --> ST --> DB --> API --> UI
```

Các bước chính:

1. **Discovery và ingestion:** Catalog nhận entity từ location hoặc provider. Nguồn có thể chứa một hoặc nhiều descriptor.
2. **Processing:** các processor kiểm tra và xử lý entity; có thể chuẩn hóa thông tin, đọc annotation hoặc phân giải tham chiếu tùy loại processor.
3. **Validation:** descriptor phải có cấu trúc phù hợp và tuân thủ các rule được cấu hình. Entity lỗi có thể bị từ chối hoặc xuất hiện processing error.
4. **Stitching:** Catalog xây dựng các relation giữa entity dựa trên tham chiếu và processor.
5. **Persistence:** trạng thái entity đã xử lý được lưu trong database của Catalog để phục vụ truy vấn.
6. **Serving:** Catalog backend cung cấp API; frontend và các plugin sử dụng API để tìm kiếm và hiển thị.

Đồng bộ và processing không nhất thiết chạy đồng bộ với thao tác mở trang. Vì vậy, sau khi commit metadata, cần chờ lần refresh/processing tiếp theo hoặc kích hoạt refresh theo khả năng được cấu hình. Khi entity chưa xuất hiện, hãy kiểm tra nguồn ingest và processing status trước khi kết luận frontend bị lỗi.

## 8. Tìm kiếm và khám phá phần mềm

### 8.1. Tìm kiếm trong Catalog

Catalog frontend cho phép người dùng khám phá entity theo từ khóa và các thuộc tính như:

- **Kind:** chỉ xem Component, API, Resource hoặc System.
- **Owner:** tìm entity do Group/User phụ trách.
- **Lifecycle:** lọc theo giai đoạn như experimental hoặc production.
- **Tags:** tìm theo công nghệ, domain hoặc mục đích.
- **Namespace:** phân biệt entity cùng tên trong các phạm vi khác nhau.

Ví dụ, một kỹ sư muốn tìm các component thuộc nhóm payments, họ có thể chọn kind Component rồi lọc owner. Việc gắn tag nhất quán (java, payments, backend) cũng giúp người dùng tìm theo năng lực hoặc công nghệ.

### 8.2. Truy vấn Catalog API

Catalog backend cung cấp API để plugin hoặc công cụ khác truy vấn entity. Ví dụ:

```http
GET /api/catalog/entities?filter=kind=component
GET /api/catalog/entities?filter=kind=component&filter=spec.owner=group:default/payments
```

Request đầu lấy các Component; request sau thu hẹp theo owner. Đây là ví dụ filter theo thuộc tính entity; cú pháp và khả năng lọc chi tiết cần đối chiếu phiên bản Catalog API và dữ liệu thực tế. Client có thể dùng Catalog API client của Backstage để tránh tự xây dựng URL và xử lý response thủ công.

### 8.3. Catalog search và Search plugin

Cần phân biệt hai phạm vi:

- **Catalog** là nguồn dữ liệu có cấu trúc về entity và relation. Người dùng lọc theo kind, owner, lifecycle, tag và mở entity detail.
- **Search plugin** cung cấp trải nghiệm tìm kiếm rộng hơn cho nhiều loại nội dung trong portal. Có thể tích hợp nội dung Catalog cùng tài liệu hoặc dữ liệu do plugin khác lập chỉ mục.

Vì vậy, khi yêu cầu là “tìm mọi service do nhóm A sở hữu”, Catalog filter phù hợp vì owner là thuộc tính có cấu trúc. Khi yêu cầu là “tìm tài liệu hướng dẫn có nhắc đến quy trình thanh toán”, tìm kiếm toàn portal có thể phù hợp hơn.

## 9. Catalog kết nối các trải nghiệm Backstage khác

Catalog trở nên hữu ích hơn khi các tính năng khác dùng chung entity reference và metadata.

| Thành phần | Cách dùng Catalog |
| --- | --- |
| **Software Templates / Scaffolder** | Template tạo repository mới có thể sinh catalog-info.yaml với name, owner, system, tags và annotation chuẩn |
| **TechDocs** | Entity liên kết tới tài liệu bằng annotation; TechDocs frontend mở tài liệu theo entity |
| **CI/CD plugin** | Dùng entity và annotation/repository mapping để hiển thị pipeline hoặc build |
| **Kubernetes plugin** | Liên kết component với workload/cluster theo annotation và cấu hình plugin |
| **Search** | Lập chỉ mục entity hoặc kết hợp kết quả Catalog với các nguồn khác |
| **Ownership workflows** | Từ owner tìm nhóm chịu trách nhiệm, danh sách component và tài liệu liên quan |

Ví dụ, Software Template có thể yêu cầu người tạo chọn owner từ danh sách Group, rồi sinh descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ parameters.name }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ parameters.owner }}
```

Đây là đoạn minh họa cú pháp template parameter của Scaffolder; trong template thực tế, giá trị phải được khai báo trong schema và được kiểm tra trước khi render. Sau khi tạo repository, quy trình cần đưa descriptor vào nguồn Catalog để entity mới được ingest. Từ đó, nhóm có thể tiếp tục bổ sung tài liệu TechDocs và tích hợp công cụ DevOps.

## 10. Chất lượng metadata và quản trị Catalog

Một Catalog lớn chỉ hữu ích khi entity có thông tin đúng, có thể truy vết và được cập nhật. Tổ chức nên thống nhất các quy ước sau:

### 10.1. Quy ước bắt buộc hoặc khuyến nghị

- Mỗi component production cần có name, description, type, lifecycle và owner.
- owner phải tham chiếu tới User hoặc Group đã được ingest.
- Khai báo system và domain khi entity thực sự thuộc một hệ thống/nghiệp vụ đã được mô hình hóa.
- Dùng dependsOn, providesApis, consumesApis khi quan hệ có ý nghĩa và có entity đích tương ứng.
- Tags nên theo từ vựng chung, tránh tạo nhiều biến thể như payments, payment, pay.
- Annotation chỉ dùng cho tích hợp có ý nghĩa; tài liệu mô tả cách plugin tiêu thụ annotation đó.
- Không đưa token, password, private key hoặc dữ liệu nhạy cảm vào descriptor, annotation hay link.

### 10.2. Nguồn dữ liệu và quyền quản lý

Xác định ai có quyền thay đổi metadata, cách review và cách đồng bộ. Một mô hình phổ biến là metadata component được quản lý cùng mã nguồn bằng pull request; Group/User đến từ hệ thống danh tính; provider đồng bộ repository và team; Catalog xử lý và hiển thị dữ liệu tổng hợp.

Nên có quy trình phát hiện entity thiếu owner, tham chiếu không hợp lệ, repository đã xóa nhưng entity vẫn còn, hoặc annotation trỏ đến tài liệu không tồn tại. Catalog processing errors và log provider là điểm bắt đầu để điều tra.

### 10.3. Ownership khác authorization

spec.owner phục vụ khám phá trách nhiệm và liên kết entity. Nó không tự cấp quyền ghi repository, chạy deployment, đọc secret hay tạo Scaffolder task. Để kiểm soát hành động, phải cấu hình authentication, permission framework/policy và quyền riêng của hệ thống đích.

Ví dụ: một người có thể nhìn thấy entity payments-api và biết Group payments là owner, nhưng việc chạy template tạo repository hoặc xem dashboard nhạy cảm vẫn phải tuân theo quyền được cấp cho người đó.

## 11. Các lỗi thường gặp khi sử dụng Catalog

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Entity không xuất hiện | Chưa đăng ký location/provider chưa phát hiện repository | Kiểm tra location, provider logs và nguồn YAML |
| Entity báo processing error | YAML sai cấu trúc, thiếu field hoặc processor từ chối | Xem processing status/error của entity |
| Owner hiển thị thiếu hoặc không có quan hệ | Group/User chưa tồn tại hoặc reference sai | Kiểm tra spec.owner, namespace và entity Group/User |
| Entity xuất hiện nhưng không thuộc System | spec.system sai hoặc System chưa được ingest | Kiểm tra System reference và quan hệ partOf |
| Không thấy API từ trang Component | providesApis sai hoặc API entity chưa tồn tại | Kiểm tra API entity và entity reference |
| Tìm kiếm theo tag không ra kết quả | Tag không thống nhất hoặc filter sai | Kiểm tra metadata.tags và điều kiện lọc |
| Repository link không hoạt động | Annotation sai hoặc plugin integration chưa cấu hình | Kiểm tra annotation và SCM integration |
| TechDocs không hiển thị | Annotation/TechDocs artifact/build không đúng | Kiểm tra backstage.io/techdocs-ref, pipeline và publisher |
| Metadata cũ sau khi commit | Refresh chưa chạy hoặc provider chưa đồng bộ | Kiểm tra lịch refresh, provider và thời điểm processing |
| Người dùng thấy entity nhưng không thực hiện được thao tác | Nhầm ownership với quyền thực thi | Kiểm tra permission policy và quyền hệ thống đích |

Khi điều tra, nên theo thứ tự: **nguồn descriptor → ingestion/provider → processing errors → relation/reference → Catalog API → frontend**. Cách này giúp xác định vấn đề thuộc dữ liệu, pipeline hay giao diện.

## 12. Bài thực hành: xây dựng Catalog cho hệ thống checkout

### Bối cảnh

Một nhóm platform muốn người phát triển có thể tìm thấy service thanh toán, biết nhóm chịu trách nhiệm, xem API contract, tìm database phụ thuộc và mở tài liệu kỹ thuật.

### Các bước thực hiện

1. **Tạo entity tổ chức:** khai báo Group payments và User thành viên. Đảm bảo các entity được đưa vào Catalog.
2. **Tạo mô hình nghiệp vụ:** khai báo Domain commerce và System checkout, đặt owner phù hợp.
3. **Mô tả service:** thêm catalog-info.yaml cho Component payments-api, gồm description, type, lifecycle, owner, system, tags và annotations.
4. **Mô tả API:** khai báo entity API và liên kết bằng providesApis.
5. **Mô tả database:** khai báo Resource payments-db, sau đó liên kết bằng dependsOn.
6. **Đăng ký nguồn:** dùng luồng Register Existing Component hoặc cấu hình location/provider phù hợp.
7. **Kiểm tra entity:** mở trang Catalog, tìm payments-api, xem owner, System, API, Resource và relation.
8. **Thử truy vấn:** lọc Component theo owner group:default/payments và xác minh kết quả.
9. **Bổ sung trải nghiệm:** thêm TechDocs annotation, sau đó thử template tạo component mới với owner được chọn từ Group.

### Tiêu chí hoàn thành

- Component, API, Resource, System, Domain và Group có entity reference hợp lệ.
- Trang Component hiển thị đúng owner và quan hệ dự kiến.
- Có thể tìm service theo tên, kind, owner hoặc tag.
- Repository và tài liệu mở được qua annotation/link tương ứng.
- Người học giải thích được dữ liệu đến từ nguồn nào và Catalog xử lý ra sao.
- Không có secret hoặc credential trong metadata.

### Câu hỏi tự kiểm tra

1. Vì sao spec.owner cần tham chiếu tới một entity Group/User tồn tại?
2. Component và API cùng tên có phải cùng một entity không? Vì sao?
3. dependsOn và providesApis mô tả hai loại quan hệ nào?
4. Khi commit catalog-info.yaml, vì sao entity có thể chưa xuất hiện ngay?
5. Catalog khác Search plugin ở phạm vi dữ liệu và cách truy vấn như thế nào?
6. Vì sao owner metadata không thể thay thế permission policy?

## 13. Nguyên tắc sử dụng Catalog hiệu quả

- Xem Catalog là **inventory metadata có quan hệ** để khám phá phần mềm và trách nhiệm sở hữu.
- Chuẩn hóa entity reference, owner, tags và các quan hệ quan trọng để kết quả tìm kiếm có ý nghĩa.
- Đưa descriptor về nguồn có thẩm quyền và tự động đồng bộ khi số lượng repository tăng.
- Dùng Component, API, Resource, System, Domain, Group và User đúng ngữ nghĩa.
- Kết nối Catalog với Scaffolder, TechDocs và plugin DevOps để người dùng đi từ khám phá đến hành động.
- Theo dõi processing errors và chất lượng metadata; duy trì owner và link khi repository hoặc tổ chức thay đổi.
- Dùng permission framework cho hành động và dữ liệu cần bảo vệ; không xem owner là cơ chế cấp quyền.

## Tài liệu tham khảo

- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/): tổng quan chức năng và mô hình Catalog.
- [Backstage — System Model](https://backstage.io/docs/features/software-catalog/system-model/): entity kinds và quan hệ giữa các thực thể.
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): cấu trúc YAML/JSON của entity descriptor.
- [Backstage — Catalog Architecture](https://backstage.io/docs/features/software-catalog/architecture/): ingestion, processing và cách Catalog hoạt động.
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): cấu hình locations, providers và quy tắc Catalog.
- [Backstage — Search](https://backstage.io/docs/features/search/): tìm kiếm nội dung trong developer portal.
