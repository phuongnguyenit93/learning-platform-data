# Đọc entity, trạng thái xử lý và liên kết nguồn

## Mục tiêu học tập

Sau bài học thuộc chương **Software Catalog** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Đọc entity Backstage theo các phần apiVersion, kind, metadata, spec, relations và status.
2. Xác định entity duy nhất bằng bộ ba kind, namespace và name; tra cứu qua Catalog UI hoặc REST API.
3. Giải thích entity đi qua ingestion, processing và stitching như thế nào, cũng như vì sao dữ liệu trong Catalog có thể cập nhật trễ.
4. Phân biệt trạng thái xử lý Catalog, trạng thái orphan, trạng thái runtime và trạng thái build/deployment.
5. Lần theo liên kết từ entity đến location quản lý metadata, repository mã nguồn, TechDocs và công cụ DevOps.
6. Điều tra entity không xuất hiện, metadata cũ, relation bị thiếu hoặc nguồn YAML không đọc được.

## 1. Entity là gì và đọc từ đâu?

**Software Catalog** là danh mục các thực thể mô tả phần mềm và hệ sinh thái kỹ thuật của tổ chức. Một entity có thể đại diện cho dịch vụ, website, thư viện, API, hệ thống, tài nguyên hạ tầng, nhóm hoặc người dùng. Entity giúp lập trình viên tìm phần mềm, biết ai chịu trách nhiệm, hiểu quan hệ phụ thuộc và mở đúng công cụ liên quan.

Backstage thường lưu định nghĩa entity dưới dạng YAML trong repository, gần với mã nguồn mà entity mô tả. Tệp thường được đặt tên là catalog-info.yaml, nhưng tên file và vị trí không bắt buộc phải theo một quy ước duy nhất. Tệp YAML được đăng ký hoặc phát hiện qua Catalog; Catalog đọc, xử lý, kết nối quan hệ và cung cấp entity đã hoàn thiện qua API.

Hãy phân biệt ba thứ:

- **Entity descriptor:** dữ liệu YAML/JSON mô tả một thực thể.
- **Entity trong Catalog:** kết quả đã được Catalog tiếp nhận, xử lý và stitching.
- **Entity page:** giao diện Backstage hiển thị dữ liệu entity, quan hệ, cảnh báo và các plugin card.

Ba thứ có liên hệ nhưng không đồng nhất. Một file YAML hợp lệ về cú pháp chưa chắc đã xuất hiện thành entity trong Catalog. Một entity hiển thị trong UI cũng không chứng minh rằng mọi annotation hoặc relation đang phản ánh đúng trạng thái mới nhất ở nguồn.

## 2. Đọc cấu trúc entity

Một entity tiêu chuẩn có cấu trúc bao ngoài gồm apiVersion, kind, metadata và spec. Catalog còn có thể bổ sung relations, status và một số dữ liệu đã tính toán trong quá trình xử lý.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: payment-api
  title: Payment API
  description: API xử lý thanh toán
  tags:
    - java
    - spring-boot
  labels:
    example.com/criticality: high
  annotations:
    github.com/project-slug: acme/payment-api
    backstage.io/techdocs-ref: dir:.
    backstage.io/source-location: url:https://github.com/acme/payment-api/
  links:
    - url: https://grafana.example.com/d/payment-api
      title: Service dashboard
      icon: dashboard
      type: monitoring
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: commerce
  providesApis:
    - payment-api
  dependsOn:
    - resource:default/payments-db
~~~

Ví dụ minh họa một Component; Group payments, System commerce, API payment-api và Resource payments-db cần tồn tại hoặc được đăng ký phù hợp trong Catalog để các tham chiếu có thể được điều hướng đến entity tương ứng.

### 2.1. apiVersion và kind

- apiVersion cho biết phiên bản mô hình descriptor. Các entity built-in thường dùng backstage.io/v1alpha1.
- kind xác định loại thực thể, ví dụ Component, API, System, Domain, Resource, Group, User hoặc Location.
- kind không phải spec.type. Component là loại entity, còn spec.type: service mô tả phân loại Component theo quy ước của tổ chức.

Catalog mặc định cho phép một số kind phổ biến từ các location, thường gồm Component, API và Location. Nếu muốn ingest thêm kind khác, cần cấu hình catalog.rules hoặc rule trên location. Khi khai báo catalog.rules, danh sách đó thay thế giá trị mặc định; phải giữ lại những kind mặc định mà tổ chức vẫn muốn chấp nhận.

### 2.2. metadata: danh tính, mô tả và liên kết

| Trường | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| metadata.name | Tên định danh entity trong namespace | Dùng để tạo entity reference |
| metadata.namespace | Phạm vi tên | Nếu không khai báo, thường dùng namespace default |
| metadata.title | Tên hiển thị thân thiện | Có thể khác name |
| metadata.description | Mô tả ngắn | Giúp người dùng hiểu entity |
| metadata.tags | Danh sách tag | Phân loại và lọc |
| metadata.labels | Key/value metadata | Phân loại theo quy ước tổ chức |
| metadata.annotations | Key/value tích hợp với công cụ | Cung cấp thông tin cho plugin hoặc Catalog |
| metadata.links | Liên kết bổ sung | Dashboard, runbook, API docs hoặc hệ thống ngoài |

name nên ổn định và phù hợp quy tắc định danh. title có thể được đổi để hiển thị dễ đọc mà không phải đổi entity reference. Tránh dùng description để nhồi dữ liệu vận hành thay đổi liên tục.

labels thường phù hợp cho phân loại và lọc. annotations phù hợp cho dữ liệu có semantics theo integration, ví dụ slug repository, source location hoặc tham chiếu TechDocs. Annotation không tự tạo plugin và cũng không tự xác minh rằng hệ thống ngoài đang hoạt động.

### 2.3. spec: ngữ nghĩa theo kind

spec thay đổi theo kind. Với Component, các trường thường gặp gồm:

- type: loại Component như service, website, library.
- lifecycle: giai đoạn vòng đời như experimental, production, deprecated.
- owner: entity chịu trách nhiệm chính.
- system: System mà Component thuộc về.
- providesApis, consumesApis: API mà Component cung cấp hoặc sử dụng.
- dependsOn: entity mà Component cần để hoạt động.

Với API, spec có thể mô tả loại API, định dạng định nghĩa hoặc giao thức. Với Group/User, spec mô tả thông tin tổ chức và quan hệ thành viên. Không áp dụng một schema spec chung cho mọi kind.

### 2.4. relations: quan hệ đã được Catalog tạo ra

relations thường xuất hiện trong entity trả về từ Catalog API. Các relation được sinh từ thông tin trong spec hoặc bởi processor. Ví dụ:

~~~yaml
relations:
  - type: ownedBy
    targetRef: group:default/payments
  - type: partOf
    targetRef: system:default/commerce
  - type: providesApi
    targetRef: api:default/payment-api
  - type: dependsOn
    targetRef: resource:default/payments-db
~~~

Trong API hiện hành, đích relation được biểu diễn bằng targetRef, là một entity reference đầy đủ. Các consumer tích hợp nên đọc relation.targetRef; không dựa vào cấu trúc relation.target cũ đã bị loại bỏ.

### 2.5. status: thông tin trạng thái gắn với entity

status có thể chứa các status item do Catalog hoặc extension tạo ra. Một loại được Backstage sử dụng là backstage.io/catalog-processing, thể hiện khía cạnh lỗi trong quá trình ingest/processing, ví dụ không đọc được repository hoặc YAML sai cú pháp.

~~~yaml
status:
  items:
    - type: backstage.io/catalog-processing
      level: error
      message: 'NotFoundError: File not found'
      error:
        name: NotFoundError
        message: File not found
~~~

Đây là ví dụ minh họa một status item có thể xuất hiện trong entity được Catalog trả về; không nên thêm thủ công status này vào catalog-info.yaml như thể đó là metadata do team sở hữu.

Tài liệu Backstage hiện mô tả status model là phần đang phát triển và cảnh báo rằng cấu trúc có thể thay đổi. Khi viết integration riêng, hãy kiểm tra tài liệu và schema đúng phiên bản đang cài; không nên phụ thuộc cứng vào status item nội bộ nếu chưa có hợp đồng ổn định. Trên entity page, lỗi processing được hiển thị bằng component `EntityProcessingErrorsPanel` nếu trang đã đặt component này trong layout.

## 3. Entity reference: xác định đúng một entity

Một entity được định danh duy nhất bằng ba thành phần:

\[
\text{EntityRef} = \text{kind}:\text{namespace}/\text{name}
\]

Ví dụ:

~~~text
component:default/payment-api
group:default/payments
system:default/commerce
resource:default/payments-db
~~~

Dạng chuỗi đầy đủ thường có cấu trúc [kind:][namespace/]name. Trong descriptor, một số ngữ cảnh cho phép rút gọn kind hoặc namespace vì Catalog có thể suy ra mặc định. Tuy nhiên, khi truyền entity reference giữa API, plugin và hệ thống bên ngoài, nên dùng đầy đủ cả ba phần.

Ví dụ payment-api có thể được suy ra trong ngữ cảnh một field cụ thể, nhưng component:default/payment-api rõ ràng hơn khi lưu vào API contract hoặc log. Entity refs nên được chuẩn hóa chữ thường theo quy tắc Backstage; phía nhận cần xử lý không phân biệt hoa thường để tránh sai khác từ hệ thống gửi.

**Lỗi thường gặp:** hai entity cùng metadata.name nhưng khác kind hoặc namespace không phải cùng một entity. Khi điều tra 404 hoặc relation trỏ nhầm, hãy xác minh đủ ba phần thay vì chỉ nhìn tên hiển thị.

## 4. Catalog xử lý entity qua những giai đoạn nào?

Entity không đi thẳng từ YAML vào trang UI. Catalog backend xử lý qua ba giai đoạn chính:

~~~mermaid
flowchart LR
    S["Nguồn dữ liệu<br/>Git / app-config / provider"] --> I["Ingestion<br/>Entity Providers"]
    I --> P["Processing<br/>Policies + Processors"]
    P --> T["Stitching<br/>Ghép entity, errors, relations"]
    T --> API["Final Entity<br/>Catalog REST API"]
    API --> UI["Catalog UI / Plugins"]
    P -. "Entity con, relation, errors" .-> T
~~~

### 4.1. Ingestion — tiếp nhận dữ liệu

Entity Provider lấy dữ liệu từ nguồn có thẩm quyền, chuyển thành entity và thông báo cho Catalog về các entity được thêm, cập nhật hoặc xóa. Nguồn phổ biến là các YAML file trong Git, static locations từ app-config và các hệ thống tổ chức hoặc SCM được tích hợp.

Ở giai đoạn này, Catalog thực hiện kiểm tra thô để bảo đảm entity có cấu trúc tối thiểu, ví dụ có kind và metadata.name. Những quy tắc validation chi tiết hơn được áp dụng ở processing.

Có thể gặp hai kiểu nguồn:

- **Location được đăng ký:** một URL/file hoặc Location entity trỏ tới descriptor.
- **Entity Provider:** integration chủ động phát entity từ hệ thống ngoài như SCM, LDAP hoặc CMDB.

Provider có danh tính riêng và quản lý tập entity do nó phát ra. Khi provider thông báo xóa entity, Catalog có thể xóa entity cùng dữ liệu phụ thuộc được tạo từ nó. Vì vậy phải hiểu quyền sở hữu nguồn trước khi thay đổi hoặc xóa registration.

### 4.2. Processing — kiểm tra và biến đổi

Catalog lấy từng unprocessed entity đến hạn, chạy qua các policy và processor. Processor có thể:

- Kiểm tra cấu trúc và schema.
- Chuẩn hóa hoặc bổ sung dữ liệu.
- Tạo relation từ các field trong spec.
- Phát sinh entity liên quan.
- Phát hiện và ghi nhận lỗi xử lý.

Nếu processor phát sinh lỗi, entity mới không thay thế phiên bản hợp lệ cũ trong final catalog khi có thể giữ lại phiên bản đó. Vì thế, một entity vẫn xuất hiện trong Catalog không đồng nghĩa lần đồng bộ gần nhất đã thành công.

### 4.3. Stitching — ghép thành entity cuối cùng

Stitching kết hợp dữ liệu entity đã xử lý, errors và các relation đến/từ entity khác để tạo đối tượng cuối cùng mà Catalog API trả về. Search/filter index của Catalog cũng được cập nhật theo entity đã stitch.

Entity chỉ hiển thị qua Catalog API sau khi hoàn tất bước này. Entity đang pending hoặc failed có thể chưa xuất hiện trong danh sách Catalog thông thường.

### 4.4. Tính nhất quán cuối cùng

Catalog liên tục phản ánh nguồn dữ liệu bên ngoài. Thay đổi YAML, Git provider, Group hoặc processor có thể cần một khoảng thời gian để đi qua ingestion, processing và stitching.

Khi người dùng vừa sửa file nhưng UI chưa đổi, hãy phân biệt:

- Thay đổi chưa được provider phát hiện.
- Entity đang chờ processing.
- Processing gặp lỗi, nên phiên bản hợp lệ cũ vẫn được hiển thị.
- Processing hoàn tất nhưng entity được stitch hoặc query index chưa phản ánh như mong đợi.
- UI/plugin đang cache dữ liệu hoặc hiển thị một nguồn khác.

Không nên mặc định đây là lỗi frontend.

## 5. Đọc trạng thái xử lý và tìm entity bị lỗi

### 5.1. Processing error trên entity đã tồn tại

Khi Catalog không thể đọc nguồn mới hoặc xử lý phiên bản mới, entity cũ có thể vẫn còn trong final catalog. Status item backstage.io/catalog-processing có thể giải thích lỗi. Ví dụ:

| Status | Ý nghĩa cần điều tra | Hành động đầu tiên |
| --- | --- | --- |
| error với NotFoundError | Nguồn hoặc file không còn truy cập được | Kiểm tra URL, branch, path và quyền đọc |
| error với lỗi parse YAML | Descriptor sai cú pháp hoặc cấu trúc | Kiểm tra YAML, indent, kiểu dữ liệu |
| error với lỗi validation | Entity không tuân theo policy/schema | Đối chiếu kind, apiVersion và các field bắt buộc |
| error từ processor | Logic enrichment hoặc relation generation thất bại | Xem log backend và tên processor |
| Không có status processing error | Chưa thấy lỗi processing được biểu diễn trên entity | Tiếp tục kiểm tra source, location và provider |

Không suy diễn rằng không có status lỗi nghĩa là mọi hệ thống DevOps đều khỏe. Status Catalog không phải deployment health, CI status hay uptime.

### 5.2. Entity chưa xuất hiện trong Catalog

Nếu entity hoàn toàn không có trong /catalog, cần tìm ở khu vực unprocessed. Plugin **Catalog Unprocessed Entities** hỗ trợ phân biệt:

- **Failed:** entity có lỗi validation hoặc parsing khiến processing không hoàn tất.
- **Pending:** entity đã được phát hiện hoặc xếp hàng nhưng chưa xử lý xong.

Plugin có thể hiển thị raw entity dưới dạng JSON để operator xem dữ liệu đầu vào. Tùy phiên bản và cấu trúc app, cần cài frontend package @backstage/plugin-catalog-unprocessed-entities và backend module @backstage/plugin-catalog-backend-module-unprocessed; trang standalone có thể bị tắt mặc định, hoặc tab có thể xuất hiện trong DevTools nếu plugin tương ứng đã được cài.

Việc bật plugin chẩn đoán không tự sửa YAML hay quyền truy cập. Nó giúp nhìn rõ entity đang bị kẹt ở đâu để xử lý đúng nguồn.

### 5.3. Entity orphan

Một entity orphan là entity không còn được giữ sống bởi registered location hoặc config location. Catalog có thể tự thêm annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/orphan: 'true'
~~~

Annotation này do Catalog quản lý; không thêm thủ công vào descriptor. Orphan có thể xảy ra khi Location cha ngừng tham chiếu đến file con, file metadata bị chuyển chỗ mà registration không được cập nhật, hoặc discovery processor không còn tìm thấy entity.

Orphan **không đồng nghĩa với processing error**:

- Processing error: nguồn không đọc được hoặc dữ liệu mới không xử lý được.
- Orphan: entity không còn được một location/nguồn đăng ký giữ hoạt động.
- Missing entity: entity không có trong final catalog, có thể do chưa ingest, pending, failed, bị xóa hoặc không được phép ingest.

Theo cấu hình mặc định, Catalog có chiến lược tự dọn orphan; có thể thay bằng catalog.orphanStrategy: keep nếu tổ chức muốn giữ entity orphan để operator xử lý. Trước khi xóa, hãy xác định nguyên nhân và nguồn sở hữu.

## 6. Liên kết nguồn: entity đến từ đâu?

Một entity page thường có nhiều loại liên kết. Không phải link nào cũng có cùng ý nghĩa.

| Loại liên kết | Annotation hoặc trường | Ý nghĩa |
| --- | --- | --- |
| Nơi quản lý entity trong Catalog | backstage.io/managed-by-location | Location mà Catalog dùng để lấy entity |
| Nơi đăng ký gốc | backstage.io/managed-by-origin-location | Location ban đầu dẫn tới entity; có thể khác location quản lý hiện tại |
| Mã nguồn của entity | backstage.io/source-location | Location tham chiếu repository hoặc thư mục source |
| Xem descriptor | backstage.io/view-url | URL canonical để xem file metadata |
| Sửa descriptor | backstage.io/edit-url | URL mở file metadata ở chế độ chỉnh sửa |
| Nguồn tài liệu | backstage.io/techdocs-ref | Vị trí source TechDocs |
| Repository GitHub | github.com/project-slug | Slug repository để plugin GitHub nhận diện |

### 6.1. managed-by-location và managed-by-origin-location

Hai annotation này do Catalog tự thêm khi ingest entity và thường không nên viết thủ công.

- backstage.io/managed-by-location chỉ location mà entity hiện được quản lý/tìm thấy.
- backstage.io/managed-by-origin-location chỉ location mà việc đăng ký ban đầu dẫn tới entity.

Trong trường hợp đơn giản, hai giá trị giống nhau. Nếu location gốc tham chiếu tới một Location khác hoặc một location trung gian, chúng có thể khác nhau.

Giá trị có dạng `type:target`, ví dụ `url:https://github.com/acme/payment-api/blob/main/catalog-info.yaml`. Không nên tách chuỗi một cách ngây thơ tại mọi dấu `:` vì target có thể chứa dấu hai chấm.

Một location có thể là nguồn của nhiều entity; do đó không nên giả định mỗi annotation location tương ứng một file duy nhất.

### 6.2. source-location, view-url và edit-url

Nếu metadata được quản lý tập trung trong một repository riêng, còn mã nguồn nằm ở repository của từng dịch vụ, backstage.io/source-location giúp liên kết đến nơi chứa source code.

Nếu entity được sinh từ Jsonnet, Helm, template hoặc một file trung tâm thay vì chính catalog-info.yaml trong repo dịch vụ, backstage.io/view-url và backstage.io/edit-url có thể tùy chỉnh liên kết xem/sửa metadata.

Ví dụ:

~~~yaml
metadata:
  annotations:
    backstage.io/view-url: https://github.com/acme/platform-catalog/blob/main/services/payment-api.yaml
    backstage.io/edit-url: https://github.com/acme/platform-catalog/edit/main/services/payment-api.yaml
    backstage.io/source-location: url:https://github.com/acme/payment-api/
    github.com/project-slug: acme/payment-api
~~~

source-location là location reference. Nếu URL trỏ đến thư mục, nên kết thúc bằng dấu / để xử lý đường dẫn tương đối ổn định.

### 6.3. Liên kết TechDocs

backstage.io/techdocs-ref cho biết vị trí source tài liệu để TechDocs đọc và tạo trang docs. Cách phổ biến là dir:., tức thư mục tương đối với vị trí catalog-info.yaml có file mkdocs.yml.

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

Nếu tài liệu được lưu ở một repository hoặc entity khác, có thể cần dùng backstage.io/techdocs-entity và backstage.io/techdocs-entity-path theo mô hình được hỗ trợ. Không nhầm techdocs-ref với source code link: một dịch vụ có thể có source code ở repo A và docs ở repo B.

### 6.4. Link trong metadata.links

Khi chỉ cần một URL tới dashboard, runbook hoặc hệ thống ngoài, metadata.links thường dễ đọc hơn tự tạo annotation mới:

~~~yaml
metadata:
  links:
    - url: https://grafana.example.com/d/payment-api
      title: Metrics dashboard
      icon: dashboard
      type: monitoring
    - url: https://runbooks.example.com/payment-api
      title: Incident runbook
      type: runbook
~~~

Link này là metadata hiển thị; nó không kiểm tra quyền hoặc tính sẵn sàng của URL. Nếu dashboard nhạy cảm, hệ thống dashboard vẫn phải áp dụng authentication/authorization riêng.

## 7. Đọc relations để hiểu hệ sinh thái phần mềm

Catalog xây dựng đồ thị từ entity và relation. Mỗi relation có:

- **Source:** entity đang chứa relation.
- **Type:** ý nghĩa quan hệ.
- **Target:** entity được tham chiếu, biểu diễn bằng targetRef.

Các relation thường có cặp chiều ngược lại. Ví dụ Component ownedBy Group, còn Group có thể có ownerOf Component. Relation có hướng; không nên giả định một relation luôn được lưu thành hai dòng đối xứng độc lập ở descriptor.

### 7.1. Các relation phổ biến

| Relation | Relation ngược | Ý nghĩa |
| --- | --- | --- |
| ownedBy | ownerOf | Entity thuộc trách nhiệm của User/Group |
| partOf | hasPart | Entity là một phần của System/Domain hoặc cấu trúc khác |
| providesApi | apiProvidedBy | Component cung cấp API |
| consumesApi | apiConsumedBy | Component sử dụng API |
| dependsOn | dependencyOf | Entity phụ thuộc vào entity khác |
| memberOf | hasMember | User hoặc Group là thành viên của Group |

Các relation built-in thường được sinh từ field trong spec. Ví dụ spec.owner có thể tạo ownedBy; spec.dependsOn tạo dependsOn; spec.providesApis tạo providesApi.

### 7.2. Ví dụ đồ thị dịch vụ thanh toán

~~~mermaid
flowchart TD
    TEAM["Group: payments"] -->|"ownerOf"| SVC["Component: payment-api"]
    SYS["System: commerce"] -->|"hasPart"| SVC
    SVC -->|"providesApi"| API["API: payment-api"]
    SVC -->|"dependsOn"| DB["Resource: payments-db"]
    SVC -->|"dependsOn"| AUTH["Component: identity-service"]
~~~

Từ Component payment-api, lập trình viên có thể lần theo owner, API được cung cấp, database phụ thuộc và dịch vụ xác thực. Khi chọn entity liên quan trên trang Catalog, họ có thể tiếp tục điều hướng qua đồ thị.

### 7.3. Relation có thể dangling

Một relation có thể tham chiếu tới entity chưa tồn tại trong Catalog. Ví dụ Component khai báo spec.owner: group:default/payments nhưng Group payments chưa được ingest. Relation vẫn có thể được phát ra; việc target chưa tồn tại không nhất thiết làm entity nguồn biến mất.

Khi điều tra relation không mở được trang đích:

1. Đọc targetRef đầy đủ.
2. Tra cứu entity đích bằng kind, namespace, name.
3. Kiểm tra Group/User/Component đích có được ingest hay không.
4. Kiểm tra namespace và cách viết entity reference.
5. Kiểm tra processor hoặc model tạo relation.
6. Xác định đây là dangling reference tạm thời hay lỗi metadata thực sự.

Không nên gọi Catalog API từ bên trong processor chỉ để kiểm tra mọi target có tồn tại hay không. Catalog là hệ thống eventually consistent; việc hard-fail relation chỉ vì entity đích chưa kịp xuất hiện có thể tạo race condition và làm processing chậm. Có thể kiểm tra chất lượng relation bằng tác vụ kiểm toán riêng, plugin cảnh báo hoặc quy trình governance.

### 7.4. Ownership không phải quyền runtime

ownedBy thể hiện ai chịu trách nhiệm duy trì entity và là đầu mối liên hệ khi có sự cố. Nó chủ yếu phục vụ con người hiểu quyền sở hữu trong Catalog. Không dùng relation này làm quyết định authorization runtime cho Kubernetes, cloud hoặc CI/CD.

Nếu cần team chỉ được deploy vào namespace nhất định, hãy cấu hình RBAC/IAM/policy ở hệ thống thực thi. Catalog có thể cung cấp ngữ cảnh owner cho trải nghiệm, nhưng không thay thế enforcement.

## 8. Đọc entity bằng Catalog REST API

Catalog backend cung cấp JSON REST API. Trong nhiều triển khai, base URL là backend.baseUrl cộng /api/catalog; URL cụ thể có thể khác nếu reverse proxy hoặc deployment cấu hình prefix riêng.

Một số endpoint hữu ích:

| Endpoint | Mục đích |
| --- | --- |
| GET /entities/by-query | Tìm entity theo filter, text, field, sort và cursor |
| GET /entities/by-name/{kind}/{namespace}/{name} | Đọc một entity theo entity reference |
| POST /entities/by-refs | Đọc một nhóm entity theo danh sách refs |
| GET /locations/by-entity/{kind}/{namespace}/{name} | Tìm location liên quan đến entity |
| POST /refresh | Yêu cầu refresh một entity theo entityRef |
| POST /validate-entity | Kiểm tra descriptor có lỗi schema qua API |

Một số endpoint có thể yêu cầu header Authorization: Bearer với Backstage token tùy policy và cấu hình instance.

### 8.1. Đọc một entity

Ví dụ lấy Component payment-api:

~~~bash
curl -sS \
  "http://localhost:7007/api/catalog/entities/by-name/component/default/payment-api"
~~~

Kết quả là entity JSON cuối cùng sau processing và stitching, không phải bản raw YAML ban đầu. Có thể thấy relations, annotation do Catalog thêm hoặc status nếu có lỗi processing.

### 8.2. Tìm nhiều entity

Ví dụ tìm các Component có type service:

~~~bash
curl -sS \
  "http://localhost:7007/api/catalog/entities/by-query?filter=kind=component,spec.type=service&limit=20"
~~~

Response có items, totalItems và pageInfo. Nếu có pageInfo.nextCursor, dùng cursor để lấy trang kế tiếp. Endpoint by-query hỗ trợ filter, fields, orderField, full-text search và cursor pagination; không nên dùng endpoint /entities cũ cho truy vấn mới khi đã có by-query.

Có thể lọc theo relation, ví dụ tất cả Component do Group payments sở hữu:

~~~text
/api/catalog/entities/by-query?filter=kind=component,relations.ownedBy=group:default/payments
~~~

Hoặc tìm entity orphan:

~~~text
/api/catalog/entities/by-query?filter=metadata.annotations.backstage.io/orphan=true
~~~

Khi gọi bằng URL thực, cần encode các ký tự đặc biệt nếu client hoặc proxy yêu cầu. Các điều kiện trong một filter set được kết hợp AND; nhiều filter set được kết hợp OR.

### 8.3. Tìm location của entity

Ví dụ:

~~~bash
curl -sS \
  "http://localhost:7007/api/catalog/locations/by-entity/component/default/payment-api"
~~~

Endpoint trả location liên quan đến entity, thường gồm id, target và type. Đây là manh mối để tìm nguồn mà Catalog đăng ký. Nếu không tìm thấy location, hãy xem entity được tạo bởi provider hay bởi một luồng khác, và xem các annotation managed-by có sẵn hay không.

### 8.4. Refresh không có nghĩa là sửa dữ liệu nguồn

Endpoint POST /refresh yêu cầu Catalog xử lý lại entity theo entityRef. Nó không tự sửa YAML, không cấp quyền truy cập Git và không tạo relation còn thiếu nếu dữ liệu nguồn không khai báo quan hệ tương ứng.

Ví dụ body:

~~~json
{
  "entityRef": "component:default/payment-api"
}
~~~

Sau khi refresh, vẫn cần chờ processing và stitching hoàn tất rồi đọc lại entity. Nếu nguyên nhân là repository không truy cập được, refresh liên tục sẽ không giải quyết được vấn đề gốc.

## 9. Phân biệt các trạng thái thường bị nhầm

| Khái niệm | Được biểu diễn ở đâu | Câu hỏi nó trả lời |
| --- | --- | --- |
| Catalog processing status | status.items, processing error | Catalog đọc và xử lý metadata có thành công không? |
| Pending/failed unprocessed entity | Unprocessed Entities plugin/backend module | Entity chưa xuất hiện trong final catalog vì đang chờ hay lỗi? |
| Orphan | backstage.io/orphan: 'true' | Entity còn được location/nguồn đăng ký giữ sống không? |
| Build status | CI plugin hoặc CI provider | Pipeline/build gần nhất thành công hay thất bại? |
| Deployment/runtime health | CD, Kubernetes, monitoring plugin | Workload đang chạy và khỏe không? |
| Ownership | spec.owner và relation ownedBy | Đội nào chịu trách nhiệm với entity? |

Một Component có thể đồng thời:

- Có status processing error vì lần đọc repository mới nhất thất bại.
- Vẫn hiển thị metadata của phiên bản trước đó.
- Có ownedBy trỏ đến Group payments.
- Có CI card báo build gần nhất thành công từ một pipeline cũ.
- Có dashboard runtime báo workload đang lỗi.

Các dữ liệu này không mâu thuẫn nếu chúng có nguồn và thời điểm cập nhật khác nhau. Entity page cần làm rõ nguồn dữ liệu và thời điểm cập nhật khi plugin hiển thị trạng thái động.

## 10. Quy trình điều tra thực tế

Giả sử lập trình viên báo: “payment-api vẫn hiển thị trong Catalog, nhưng owner và link repository đã cũ; trang còn báo lỗi processing.”

Thực hiện theo thứ tự:

1. **Xác định entity:** dùng component:default/payment-api, kiểm tra đúng kind/namespace/name.
2. **Đọc entity JSON:** lấy entity qua /entities/by-name/..., xem metadata, spec, relations, status.
3. **Kiểm tra lỗi processing:** đọc status.items và message; nếu cần, xem log backend hoặc event liên quan.
4. **Lần theo location:** xem managed-by-location, managed-by-origin-location và endpoint /locations/by-entity/....
5. **Kiểm tra nguồn:** mở repository/branch/file, xác nhận quyền đọc, đường dẫn, nội dung YAML và commit mới nhất.
6. **Kiểm tra entity owner:** xác minh spec.owner trỏ đúng Group/User reference và entity đích có tồn tại.
7. **Kiểm tra orphan:** nếu có annotation orphan, xác định location cha hoặc provider nào đã ngừng giữ entity.
8. **Sửa ở nguồn có thẩm quyền:** cập nhật metadata trong Git hoặc integration provider, không sửa trực tiếp bản JSON trả về từ API.
9. **Đợi xử lý hoặc yêu cầu refresh:** sau đó đọc lại entity và xác nhận status/relation/link đã cập nhật.
10. **Kiểm tra plugin nguồn:** repository link, TechDocs, CI/CD hoặc dashboard có hoạt động và quyền truy cập phù hợp không.

Không xóa entity đang được nguồn hoạt động quản lý chỉ để ép UI cập nhật. Entity có thể được provider/location đưa trở lại ngay sau đó. Khi muốn loại bỏ entity, phải gỡ hoặc cập nhật đúng location/provider sở hữu nó; thao tác xóa trực tiếp chỉ phù hợp trong những trường hợp như entity orphan theo quy trình quản trị.

## 11. Checklist đọc một entity trước khi hỗ trợ đội phát triển

- [ ] Xác định đầy đủ kind:namespace/name.
- [ ] Kiểm tra apiVersion, kind, metadata.name, metadata.namespace.
- [ ] Đọc title, description, tags, labels, annotations, links.
- [ ] Kiểm tra spec.owner, spec.system, spec.type, spec.lifecycle và các dependency phù hợp với kind.
- [ ] Đọc relations theo type và targetRef.
- [ ] Xem status.items để nhận diện lỗi Catalog processing nếu có.
- [ ] Kiểm tra annotation backstage.io/orphan.
- [ ] Xác định managed-by-location và managed-by-origin-location.
- [ ] Mở đúng source location, metadata view/edit link và TechDocs source.
- [ ] Đối chiếu trạng thái CI/CD/runtime ở hệ thống nguồn tương ứng.
- [ ] Nếu entity không xuất hiện, kiểm tra Unprocessed Entities để phân biệt pending và failed.
- [ ] Ghi lại nguồn sự thật, commit hoặc thời điểm cập nhật khi báo lỗi.

## 12. Bài tập thực hành

Một entity trả về từ Catalog API có dữ liệu sau:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-api
  namespace: default
  annotations:
    backstage.io/managed-by-location: url:https://git.example.com/platform/catalog.yaml
    backstage.io/managed-by-origin-location: url:https://git.example.com/platform/root-location.yaml
    backstage.io/orphan: 'true'
spec:
  type: service
  owner: group:default/commerce
relations:
  - type: ownedBy
    targetRef: group:default/commerce
  - type: dependsOn
    targetRef: resource:default/orders-db
status:
  items:
    - type: backstage.io/catalog-processing
      level: error
      message: 'NotFoundError: File not found'
~~~

Hãy trả lời:

1. Entity được định danh bằng entity reference nào?
2. Hai annotation managed-by-location và managed-by-origin-location nói gì về nguồn?
3. backstage.io/orphan: 'true' có nghĩa là entity đã bị xóa khỏi Catalog chưa?
4. status.items đang báo vấn đề thuộc loại nào?
5. Vì sao entity vẫn xuất hiện dù có lỗi processing?
6. Cần kiểm tra gì để tìm nguyên nhân owner hoặc database dependency không điều hướng được?
7. Nếu muốn sửa metadata, nên sửa ở đâu?

**Gợi ý đối chiếu:**

- Entity ref là component:default/order-api.
- Hai location có thể khác nhau vì location gốc tham chiếu đến location khác.
- Orphan marker là cảnh báo Catalog tự thêm khi entity không còn được giữ bởi location; entity vẫn có thể tồn tại trong một khoảng thời gian theo orphan strategy.
- Status processing báo lỗi nguồn/file không tìm thấy; Catalog có thể giữ bản entity hợp lệ cũ.
- Tra cứu group:default/commerce và resource:default/orders-db, xác minh nguồn và relation target.
- Sửa location hoặc file nguồn có thẩm quyền, sau đó để Catalog ingest/process/stitch lại.

## 13. Ghi nhớ

- Entity là bản mô tả có cấu trúc; entity reference được tạo từ kind, namespace và name.
- Catalog API trả entity cuối cùng sau ingestion, processing và stitching, không phải raw YAML.
- status.items phản ánh một số lỗi xử lý Catalog; không phải trạng thái runtime của ứng dụng.
- Entity cũ có thể vẫn xuất hiện khi lần ingest mới gặp lỗi; luôn kiểm tra status và nguồn.
- backstage.io/orphan được Catalog quản lý và báo entity không còn được location giữ sống.
- managed-by-location, managed-by-origin-location, source-location, view-url, edit-url và techdocs-ref phục vụ những mục đích liên kết khác nhau.
- Relation là cạnh có hướng trong đồ thị entity; dùng targetRef đầy đủ và không xem ownedBy như RBAC.
- Sửa dữ liệu ở nguồn có thẩm quyền, rồi kiểm tra lại Catalog API sau khi xử lý hoàn tất.

## Tài liệu tham khảo

1. [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — ingestion, processing, stitching, errors và orphaning.
2. [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/) — cấu trúc entity và ý nghĩa các trường.
3. [Backstage — Entity References](https://backstage.io/docs/features/software-catalog/references/) — entity reference theo kind, namespace và name.
4. [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/) — managed-by, source location, TechDocs và các liên kết nguồn.
5. [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/) — ownership, API và dependency relations.
6. [Backstage — Well-known Statuses](https://backstage.io/docs/next/features/software-catalog/well-known-statuses/) — status item và backstage.io/catalog-processing; lưu ý trạng thái tài liệu đang phát triển.
7. [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/) — truy vấn entity, location, relations và refresh API.
8. [Backstage — Unprocessed Entities](https://backstage.io/docs/next/features/software-catalog/unprocessed-entities/) — xem entity pending, failed và raw data.
9. [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/) — tổng quan Catalog và các cách đưa entity vào hệ thống.
