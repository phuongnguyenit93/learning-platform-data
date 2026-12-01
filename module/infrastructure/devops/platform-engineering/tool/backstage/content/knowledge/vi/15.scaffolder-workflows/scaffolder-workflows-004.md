# Đăng ký catalog descriptor của thành phần mới

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Quy trình Scaffolder  
> **Mục tiêu:** Hoàn thiện vòng đời tạo thành phần bằng Backstage Software Templates: sinh descriptor trong repository, publish mã nguồn lên SCM, đăng ký descriptor với Software Catalog và xác minh entity đã được tiếp nhận. Bài học tập trung vào action catalog:register, dữ liệu đầu vào/đầu ra, repository con trong monorepo, quyền truy cập và xử lý lỗi.

## 1. Vai trò của bước đăng ký trong Scaffolder workflow

Một Software Template thường thực hiện nhiều bước liên tiếp: thu thập thông tin, tạo nội dung từ skeleton, publish repository và đăng ký component vào Software Catalog. Bước đăng ký kết nối repository vừa được tạo với Catalog để component có thể được tìm kiếm, xem owner, quan hệ System, API và các liên kết vận hành.

Một workflow điển hình:

1. Người dùng chọn template và nhập tên, owner, system cùng repository đích.
2. Scaffolder tạo workspace cho lần chạy.
3. Action fetch:template dựng các file từ skeleton và thay placeholder.
4. Action publish:github hoặc provider tương ứng tạo repository và đẩy nội dung lên SCM.
5. Action catalog:register đăng ký URL của file descriptor với Catalog.
6. Catalog tiếp nhận, đọc và xử lý descriptor để tạo entity.
7. Scaffolder trả liên kết repository và entity Catalog cho người dùng.

Bước register thường nằm sau publish vì Catalog cần một URL có thể truy cập tới descriptor đã được lưu ở SCM. Nếu đăng ký trước khi file tồn tại hoặc trước khi repository được publish, Catalog có thể không đọc được nguồn.

~~~mermaid
flowchart TD
  User["Người dùng điền template"]
  Form["Validate parameters"]
  Fetch["fetch:template<br/>Tạo workspace"]
  Publish["publish:github / gitlab / bitbucket"]
  Register["catalog:register"]
  Location["Catalog Location"]
  Process["Catalog ingestion<br/>processing + stitching"]
  Entity["Component / API / Resource"]
  Output["Output: repository + entityRef"]

  User --> Form --> Fetch --> Publish --> Register
  Register --> Location --> Process --> Entity --> Output
  Publish --> Output
~~~

## 2. Phân biệt catalog descriptor, Location và Catalog entity

Ba đối tượng thường xuất hiện trong workflow nhưng có vai trò khác nhau:

| Đối tượng | Ý nghĩa | Nơi tồn tại |
| --- | --- | --- |
| Catalog descriptor | File YAML mô tả Component, API, Resource, System hoặc Location | Repository hoặc URL nguồn |
| Location registration | Bản ghi cho Catalog biết URL nào cần tiếp nhận | Software Catalog |
| Catalog entity | Entity đã được đọc, validate, xử lý và lưu trong Catalog | Catalog database/API |

Ví dụ file catalog-info.yaml mô tả Component payments-api. Action catalog:register đăng ký URL tới file này. Catalog đọc file và tạo entity component:default/payments-api.

Đăng ký descriptor không có nghĩa action ghi trực tiếp một Component vào database. Nó tạo Location để Catalog tiếp nhận dữ liệu từ source of truth. File YAML vẫn được quản lý trong Git; thay đổi metadata về sau cần được commit vào repository và Catalog refresh/ingest lại.

~~~mermaid
flowchart LR
  Git["Git repository<br/>catalog-info.yaml"] --> URL["Location URL"]
  URL --> Registration["Location registration"]
  Registration --> Ingest["Catalog ingestion"]
  Ingest --> Entity["Catalog entity"]
  Entity --> UI["Catalog UI / API"]
~~~

Điều này giúp giữ lịch sử thay đổi descriptor trong Git, hỗ trợ code review và cho phép Catalog tái tạo dữ liệu từ nguồn có thẩm quyền.

## 3. Chuẩn bị descriptor trước khi đăng ký

Một Component descriptor tối thiểu thường khai báo apiVersion, kind, metadata.name và spec.type. Với thành phần được vận hành trong tổ chức, nên khai báo owner, lifecycle và System nếu đã có entity tương ứng.

Ví dụ catalog-info.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  description: API xử lý giao dịch thanh toán
  tags:
    - java
    - spring-boot
    - payments
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
~~~

Ý nghĩa các trường:

- apiVersion xác định phiên bản descriptor schema.
- kind xác định loại entity; ví dụ Component.
- metadata.name là định danh ổn định của entity trong namespace.
- metadata.title và description giúp Catalog hiển thị thông tin dễ đọc.
- spec.type phân loại component, ví dụ service, website hoặc library.
- spec.lifecycle thể hiện giai đoạn vòng đời theo quy ước tổ chức.
- spec.owner trỏ tới User hoặc Group chịu trách nhiệm.
- spec.system gắn component với System.
- annotations cung cấp metadata cho plugin, ví dụ TechDocs.

Entity reference đầy đủ của ví dụ là component:default/payments-api. Group và System được tham chiếu phải tồn tại hoặc được Catalog đồng bộ theo nguồn phù hợp. Đừng dùng tên owner tùy ý chỉ vì form cho nhập text.

### 3.1. Descriptor phải được sinh đúng từ template

Trong skeleton, descriptor có thể chứa placeholder:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
  system: ${{ values.system }}
~~~

Action fetch:template nhận giá trị từ parameters và render file:

~~~yaml
steps:
  - id: fetch
    name: Tạo source và descriptor
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        description: ${{ parameters.description }}
        owner: ${{ parameters.owner }}
        system: ${{ parameters.system }}
~~~

Kiểm tra đường dẫn file trong workspace trước publish. Nếu skeleton không chứa catalog-info.yaml, sai tên file hoặc render placeholder thành chuỗi rỗng, action register sẽ không thể tạo entity mong muốn.

## 4. catalog:register nhận những input nào?

Action built-in catalog:register hỗ trợ hai dạng input chính. Chọn một trong hai dạng cho mỗi step.

| Input | Dùng khi | Ý nghĩa |
| --- | --- | --- |
| catalogInfoUrl | Đã biết URL tuyệt đối của file descriptor | Đăng ký trực tiếp URL tới catalog descriptor |
| repoContentsUrl + catalogInfoPath | Có URL gốc của repository directory tree | Dùng SCM integration để giải quyết đường dẫn descriptor từ root repository |
| optional | Location có thể đã được đăng ký và workflow chấp nhận trường hợp đó | Cho phép registration có tính tùy chọn; mặc định false |

### 4.1. Dùng repoContentsUrl và catalogInfoPath

Đây là cách thường dùng sau action publish. repoContentsUrl phải là URL tuyệt đối trỏ tới root directory tree của repository. catalogInfoPath là đường dẫn tương đối từ root repository tới file descriptor; nếu bỏ qua, action dùng /catalog-info.yaml.

~~~yaml
- id: register
  name: Đăng ký component vào Catalog
  action: catalog:register
  input:
    repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
    catalogInfoPath: /catalog-info.yaml
~~~

Action dùng SCM integration phù hợp với host của repoContentsUrl để resolve URL của descriptor. Vì vậy, host tương ứng phải được cấu hình trong integrations của Backstage.

Không tự thay repoContentsUrl bằng remoteUrl hoặc URL trang repository nếu output publish action đã cung cấp repoContentsUrl. Hai URL có mục đích khác nhau: remoteUrl thường dùng để tạo liên kết cho người dùng, còn repoContentsUrl là đầu vào cho thao tác đọc nội dung repository.

### 4.2. Dùng catalogInfoUrl

Nếu descriptor đã tồn tại và có URL tuyệt đối, có thể truyền trực tiếp:

~~~yaml
- id: register-existing
  name: Đăng ký descriptor có sẵn
  action: catalog:register
  input:
    catalogInfoUrl: ${{ parameters.catalogInfoUrl }}
~~~

URL phải trỏ tới file descriptor có thể được Backstage đọc qua integration/URL Reader. Đây là cách phù hợp khi template onboarding một repository có sẵn hoặc khi URL descriptor được lấy từ một bước trước đó.

Không truyền đồng thời catalogInfoUrl và repoContentsUrl trong cùng input. Schema của action chọn một trong hai dạng.

### 4.3. optional có ý nghĩa gì?

Mặc định optional là false. Khi location đã tồn tại, thao tác add location có thể trả lỗi conflict và step thất bại. Đặt optional: true khi workflow chấp nhận location có thể đã được đăng ký trước đó.

~~~yaml
- id: register
  name: Đảm bảo descriptor đã được đăng ký
  action: catalog:register
  input:
    repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
    catalogInfoPath: /catalog-info.yaml
    optional: true
~~~

Trong implementation hiện hành, optional cho phép bỏ qua lỗi khi đăng ký và lỗi trong lượt dry-run tiếp theo. Vì vậy không nên dùng nó để che mọi lỗi Catalog. Khi bật optional, workflow cần kiểm tra output, xác minh entity trong Catalog và có bước theo dõi riêng nếu URL hoặc descriptor không hợp lệ.

## 5. Đầu ra của action và cách dùng trong workflow

catalog:register cung cấp các output quan trọng:

| Output | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| catalogInfoUrl | URL descriptor đã được resolve | Log tham chiếu hoặc hiển thị liên kết nguồn nếu cần |
| entityRef | Entity reference được phát hiện trong lượt phân tích descriptor | Tạo liên kết mở entity trong Catalog |

Ví dụ output template:

~~~yaml
output:
  links:
    - title: Repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps.register.output.entityRef }}
~~~

Không nhầm entityRef với catalogInfoUrl. entityRef là định danh entity như component:default/payments-api; catalogInfoUrl là URL của file YAML nguồn.

Trong implementation hiện hành, action chạy một lượt đăng ký location rồi thực hiện dry-run để lấy danh sách entity từ descriptor. Khi có entity, action ưu tiên Component không có tên bắt đầu bằng generated-, sau đó chọn entity phù hợp khác. Nếu không có entity nào được phân tích, output entityRef có thể không được tạo. Hãy kiểm tra source/version của action nếu workflow phụ thuộc vào hành vi chọn entity cụ thể.

## 6. Ghép publish và register trong một template

Ví dụ workflow GitHub đầy đủ:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Tạo service mới
  description: Tạo repository và đăng ký component vào Catalog
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Thông tin component
      required:
        - name
        - owner
      properties:
        name:
          title: Tên component
          type: string
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
        owner:
          title: Owner
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              - kind: Group
            allowArbitraryValues: false
    - title: Repository
      required:
        - repoUrl
      properties:
        repoUrl:
          title: Repository Location
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com

  steps:
    - id: fetch
      name: Tạo source
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}

    - id: publish
      name: Publish repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: Service ${{ parameters.name }}
        defaultBranch: main

    - id: register
      name: Register component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open in Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
~~~

Thứ tự quan trọng:

- fetch tạo file trong workspace.
- publish tạo repository và cung cấp output repoContentsUrl.
- register dùng output đó để tìm descriptor và đăng ký Location.
- output hiển thị repository và entity reference.

Nếu publish thất bại, register không nên chạy vì không có repository URL hợp lệ. Nếu register thất bại, repository có thể đã được tạo thành công nhưng entity chưa xuất hiện trong Catalog; cần thông báo rõ để người dùng có thể xử lý hoặc retry registration mà không tạo thêm repository mới.

## 7. Đăng ký descriptor trong monorepo

Trong monorepo, descriptor có thể nằm dưới thư mục con thay vì ở root. Ví dụ:

~~~text
commerce-platform/
├── catalog-info.yaml
├── services/
│   ├── payments/
│   │   └── catalog-info.yaml
│   └── identity/
│       └── catalog-info.yaml
└── libraries/
    └── pricing/
        └── catalog-info.yaml
~~~

Nếu action publish trả repoContentsUrl trỏ tới root repository, hãy đặt catalogInfoPath theo vị trí descriptor:

~~~yaml
- id: register-payments
  name: Đăng ký Payments API
  action: catalog:register
  input:
    repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
    catalogInfoPath: /services/payments/catalog-info.yaml
~~~

Nếu workflow tạo nhiều component trong một monorepo, có thể đăng ký từng descriptor bằng nhiều step hoặc tạo một Location descriptor gốc trỏ tới các file con bằng spec.targets.

Ví dụ Location descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: commerce-platform-components
spec:
  type: url
  targets:
    - ./services/payments/catalog-info.yaml
    - ./services/identity/catalog-info.yaml
    - ./libraries/pricing/catalog-info.yaml
~~~

Khi đăng ký file Location gốc, Catalog tiếp nhận Location và các target được khai báo. Cách này giúp quản lý nhiều entity từ một điểm vào, nhưng cần bảo đảm các đường dẫn tương đối đúng với vị trí file Location và các target đều có thể đọc được.

Không đăng ký root descriptor của monorepo nếu file đó không tồn tại. Đường dẫn sai có thể làm Catalog ghi processing error hoặc action thất bại ngay ở lượt phân tích.

## 8. Đăng ký repository có sẵn

Không phải mọi workflow đều tạo repository mới. Một template onboarding có thể chỉ nhận URL descriptor từ người dùng rồi đăng ký vào Catalog.

~~~yaml
parameters:
  - title: Repository hiện có
    required:
      - catalogInfoUrl
    properties:
      catalogInfoUrl:
        title: URL catalog-info.yaml
        type: string
        description: URL tuyệt đối tới descriptor đã có trong SCM

steps:
  - id: register-existing
    name: Đăng ký component hiện có
    action: catalog:register
    input:
      catalogInfoUrl: ${{ parameters.catalogInfoUrl }}

output:
  links:
    - title: Open in Catalog
      entityRef: ${{ steps.register-existing.output.entityRef }}
~~~

Với workflow này:

- Không cần fetch skeleton nếu chỉ đăng ký descriptor.
- Không cần publish repository.
- URL phải trỏ tới descriptor hợp lệ và backend phải đọc được.
- Cần giới hạn host/URL theo chính sách onboarding để tránh đăng ký nguồn không mong muốn.
- Nếu entity đã được đăng ký, xử lý trường hợp conflict hoặc dùng optional có kiểm tra kết quả.

Đây là quy trình phù hợp để onboarding service cũ, repository do nhóm khác quản lý hoặc component đã tồn tại trong SCM.

## 9. Catalog xử lý descriptor sau khi đăng ký như thế nào?

Khi action đăng ký Location thành công, Catalog tiếp nhận URL và đưa nguồn vào pipeline xử lý. Quá trình này gồm:

1. **Ingestion:** Catalog nhận Location và lấy nội dung descriptor.
2. **Parsing:** đọc YAML và xác định entity kind/apiVersion.
3. **Validation:** kiểm tra schema, metadata và các field bắt buộc.
4. **Processing:** processor chuẩn hóa dữ liệu, tạo relation hoặc xử lý annotation.
5. **Stitching:** ghép entity đã xử lý với relation và trạng thái lỗi.
6. **Persistence/API:** lưu entity và cung cấp qua Catalog API.

~~~mermaid
flowchart TD
  Location["Location đã đăng ký"]
  Read["Đọc URL descriptor"]
  Parse["Parse YAML"]
  Validate["Validate schema"]
  Process["Processors"]
  Stitch["Stitch entity + relations"]
  Persist[("Catalog database")]
  API["Catalog API"]
  UI["Entity page"]

  Location --> Read --> Parse --> Validate --> Process --> Stitch --> Persist --> API --> UI
~~~

Đăng ký Location thành công và entity đã sẵn sàng trong UI là hai mốc khác nhau. Processing có thể diễn ra bất đồng bộ. Nếu entity chưa xuất hiện ngay, kiểm tra Catalog processing status, location và log trước khi chạy lại toàn bộ template.

### 9.1. Refresh khi descriptor thay đổi

Sau khi repository được publish, người sở hữu có thể cập nhật catalog-info.yaml bằng commit mới. Catalog sẽ làm mới theo lịch hoặc cơ chế refresh/provider đang cấu hình. Nếu cần kiểm tra ngay, có thể yêu cầu refresh entity/location bằng UI hoặc Catalog API theo quyền được cấp.

Không cần tạo repository mới chỉ để cập nhật metadata. Hãy giữ descriptor trong source of truth và để Catalog đồng bộ lại.

## 10. Quyền truy cập và credential khi đăng ký

Action catalog:register gọi Catalog service để thêm Location. Trong implementation hiện hành, handler lấy credential của người khởi tạo bằng ctx.getInitiatorCredentials() rồi truyền credential đó vào catalog.addLocation. Vì vậy, quyền của người khởi tạo và cấu hình permission của Catalog backend có thể ảnh hưởng tới kết quả. Hãy kiểm tra chính sách cho thao tác tạo Location ở Catalog backend; không giả định quyền publish repository tự động bao gồm quyền đăng ký Location.

Các lớp cần kiểm tra:

- Người dùng đã đăng nhập và Scaffolder xác định được initiator.
- Backend Scaffolder có thể gọi Catalog service.
- Catalog backend chấp nhận đăng ký Location theo permission/policy đang bật.
- SCM integration có thể đọc host và repository URL.
- Repository private cho phép credential được chọn truy cập descriptor.
- URL không bị chặn bởi policy hoặc cấu hình URL Reader.

Không giả định token dùng để publish repository tự động là credential dùng để Catalog đọc descriptor. Publish action và Catalog URL Reader có thể sử dụng credential khác nhau. Với private repository, cần kiểm tra cách SCM integration/credential provider cấp quyền đọc cho Catalog.

### 10.1. Giới hạn nguồn được phép đăng ký

Nếu template cho phép người dùng nhập catalogInfoUrl tùy ý, hãy giới hạn host và kiểm tra URL ở backend. Không dùng picker/filter frontend như ranh giới bảo mật duy nhất.

Một workflow nội bộ có thể chỉ cho phép repository thuộc organization đã duyệt. Policy phải được thực thi ở backend trước khi đăng ký Location để tránh tạo nguồn dữ liệu ngoài phạm vi quản trị.

## 11. Xử lý đăng ký trùng lặp và chạy lại workflow

Location registration có định danh theo loại và target. Khi cùng URL đã được đăng ký, Catalog có thể trả conflict. Nếu workflow bị retry sau khi publish thành công nhưng trước khi register hoàn tất, cần xác định repository và location hiện tại trước khi chạy lại.

Các tình huống:

| Tình huống | Kết quả thường gặp | Cách xử lý |
| --- | --- | --- |
| URL descriptor chưa từng đăng ký | Tạo Location mới | Tiếp tục kiểm tra entity |
| URL đã đăng ký | Conflict khi optional false | Kiểm tra location hiện có và cân nhắc optional |
| Entity có nhưng Location khác đang quản lý | Không nên tạo location trùng | Xác định source of truth hiện tại |
| Publish thành công, register thất bại | Repository đã tồn tại nhưng Catalog chưa nhận | Retry riêng bước register sau khi sửa lỗi |
| Descriptor sai YAML | Registration hoặc dry-run có thể thất bại/processing error | Sửa file nguồn và refresh |
| URL đọc được nhưng không có entity | Output entityRef có thể không có | Kiểm tra file, kind và descriptor |
| URL private thiếu credential | Catalog không đọc được file | Cấu hình SCM integration/credential đúng |

### 11.1. optional không phải là cơ chế idempotency tổng quát

optional: true hữu ích khi location có thể đã tồn tại, nhưng không nên coi nó là bằng chứng entity đã được đăng ký đúng. Nếu action bỏ qua lỗi, output catalogInfoUrl có thể vẫn được tạo trong khi entityRef không có.

Với workflow quan trọng, hãy có bước xác minh sau register:

- Có entityRef output không?
- Entity reference có đúng kind/namespace/name dự kiến không?
- Entity có xuất hiện trong Catalog API không?
- Entity có processing error không?
- Entity có được quản lý bởi location mong muốn không?

Nếu cần idempotency cho toàn workflow, thiết kế riêng việc kiểm tra repository đã tồn tại, xử lý publish retry và kiểm tra location trước khi tạo mới. Không dựa duy nhất vào optional.

## 12. Kiểm thử và troubleshooting

### 12.1. Kiểm tra output và URL

Sau khi chạy workflow, ghi nhận:

- repoContentsUrl từ publish step.
- catalogInfoPath đã truyền.
- catalogInfoUrl output từ register.
- entityRef output nếu có.
- location target trong Catalog.

Không ghi credential vào log. Có thể ghi URL và entity reference nếu chúng không chứa dữ liệu bí mật.

### 12.2. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| No integration found for host | Host trong repoContentsUrl chưa được khai báo trong integrations | Thêm integration đúng host |
| 404 khi đọc descriptor | catalogInfoPath sai hoặc file chưa publish | Kiểm tra branch, path và publish output |
| 401 Unauthorized | Credential SCM thiếu hoặc hết hạn | Kiểm tra URL Reader/integration credential |
| 403 Forbidden | User/App thiếu quyền đọc repo hoặc đăng ký Location | Kiểm tra repository permission và Catalog policy |
| Conflict location already exists | URL đã được đăng ký | Kiểm tra location hiện có; cân nhắc optional |
| Không có entityRef output | Dry-run không tìm thấy entity hoặc optional đã bỏ qua lỗi | Kiểm tra descriptor và Catalog result |
| Entity có processing error | YAML/schema sai, target reference không hợp lệ hoặc processor lỗi | Xem processing status và sửa source |
| Entity chưa xuất hiện ngay | Catalog xử lý bất đồng bộ hoặc refresh chưa hoàn tất | Kiểm tra location và refresh trạng thái |
| Đăng ký nhầm entity | Descriptor có nhiều entity hoặc output ưu tiên entity khác | Dùng file descriptor chuyên biệt hoặc kiểm tra entityRef |
| Template chạy lại tạo repository trùng | Publish step không idempotent | Kiểm tra repo trước khi publish hoặc thiết kế retry riêng |

### 12.3. Phân biệt lỗi action và lỗi Catalog processing

- **Action thất bại:** Scaffolder step báo lỗi, ví dụ không tìm được integration, URL không resolve hoặc Catalog addLocation bị từ chối.
- **Action thành công nhưng processing lỗi:** Location đã được đăng ký, nhưng Catalog không thể đọc/validate/processing descriptor.
- **Action và processing thành công:** Location được đăng ký và entity xuất hiện trong Catalog.

Đừng chỉ nhìn trạng thái Scaffolder task để kết luận entity đã sẵn sàng. Cần kiểm tra cả entity trong Catalog.

## 13. Bài thực hành: tạo repository và đăng ký Payments API

### Mục tiêu

Tạo repository payments-api từ template, publish descriptor lên GitHub và đăng ký component vào Software Catalog.

### Bước 1 — Tạo skeleton

Tạo thư mục skeleton có các file:

~~~text
skeleton/
├── catalog-info.yaml
├── README.md
└── src/
    └── main/
~~~

Nội dung catalog-info.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
  system: system:default/commerce
~~~

### Bước 2 — Khai báo template parameters

- name: tên component, pattern chữ thường và dấu gạch ngang.
- description: mô tả service.
- owner: OwnerPicker chỉ chọn Group.
- repoUrl: RepoUrlPicker chỉ cho phép github.com và organization lab.

### Bước 3 — Fetch và publish

~~~yaml
steps:
  - id: fetch
    name: Fetch skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        description: ${{ parameters.description }}
        owner: ${{ parameters.owner }}

  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}
      defaultBranch: main
~~~

### Bước 4 — Register descriptor

~~~yaml
  - id: register
    name: Register component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

### Bước 5 — Xuất liên kết kết quả

~~~yaml
output:
  links:
    - title: Repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps.register.output.entityRef }}
~~~

### Bước 6 — Xác minh

1. Mở repository và kiểm tra catalog-info.yaml đã được commit.
2. Kiểm tra URL mà publish action trả về.
3. Mở Catalog, tìm component payments-api.
4. Kiểm tra owner, System, lifecycle và mô tả.
5. Kiểm tra location đang cung cấp entity.
6. Nếu entity chưa xuất hiện, xem processing status và log.
7. Chạy lại riêng bước register sau khi đã xử lý nguyên nhân, tránh tạo repository lần nữa.

### Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Descriptor ở root | Register với path /catalog-info.yaml thành công |
| Descriptor ở thư mục con | Register với catalogInfoPath đúng |
| Host chưa cấu hình integration | Action báo lỗi integration |
| URL descriptor sai | Action hoặc Catalog processing báo lỗi |
| Location đã tồn tại, optional false | Action báo conflict |
| Location đã tồn tại, optional true | Action tiếp tục theo semantics tùy chọn; vẫn phải xác minh entity |
| Owner Group không tồn tại | Catalog validation/processing báo lỗi hoặc relation không được tạo như mong muốn |
| Publish thành công và descriptor hợp lệ | Entity xuất hiện trong Catalog sau processing |

## 14. Những sai lầm cần tránh

- **Dùng remoteUrl thay repoContentsUrl:** hai output có mục đích khác nhau.
- **Đăng ký trước khi publish:** Catalog có thể không đọc được file nguồn.
- **Sai catalogInfoPath:** đặc biệt với monorepo và descriptor ở thư mục con.
- **Nghĩ register ghi Component trực tiếp vào database:** action đăng ký Location để Catalog tiếp nhận nguồn.
- **Nghĩ task thành công đồng nghĩa entity đã sẵn sàng:** Catalog processing có thể bất đồng bộ.
- **Dùng optional để che mọi lỗi:** optional có thể làm mất dấu lỗi và entityRef không được tạo.
- **Không kiểm tra entityRef:** workflow có thể mở liên kết rỗng hoặc sai entity.
- **Để descriptor thiếu owner:** component xuất hiện nhưng không có trách nhiệm rõ ràng.
- **Nhầm credential publish với credential đọc Catalog:** hai bước có thể dùng credential khác nhau.
- **Retry toàn template khi chỉ register thất bại:** có thể tạo repository trùng.
- **Đăng ký URL tùy ý không có allowlist:** mở rộng nguồn dữ liệu Catalog ngoài phạm vi tổ chức.

## 15. Checklist trước khi phát hành Scaffolder workflow

- [ ] Skeleton chứa descriptor ở đúng vị trí.
- [ ] Descriptor có apiVersion, kind, metadata.name và spec hợp lệ.
- [ ] Owner/System reference trỏ tới entity phù hợp.
- [ ] fetch:template render đúng các placeholder.
- [ ] publish action hoàn tất trước catalog:register.
- [ ] Dùng repoContentsUrl output của publish action.
- [ ] catalogInfoPath trỏ đúng file từ repository root.
- [ ] SCM integration được cấu hình cho host.
- [ ] catalog:register dùng đúng một trong hai dạng input.
- [ ] optional chỉ bật khi workflow thực sự chấp nhận location đã tồn tại.
- [ ] Permission và credential cho Catalog/SCM đã được kiểm tra.
- [ ] Output entityRef được kiểm tra trước khi tạo liên kết.
- [ ] Catalog processing status được xác minh sau đăng ký.
- [ ] Retry register không làm publish repository lần thứ hai.
- [ ] Có log đủ điều tra nhưng không chứa token/secret.
- [ ] Đã thử cả root descriptor, monorepo path, private repository và duplicate location.

## Tài liệu tham khảo

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): cấu trúc template, parameters, steps, publish và catalog:register.
- [Backstage — Adding Templates](https://backstage.io/docs/features/software-templates/adding-templates/): thêm template vào Catalog và refresh location.
- [Backstage — Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): cấu trúc Component và Location descriptor.
- [Backstage — Registering a Component](https://backstage.io/docs/getting-started/registering-a-component/): đăng ký descriptor và repository vào Catalog.
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/api/): Locations API, thêm location và conflict khi URL đã tồn tại.
- [Backstage — catalog:register implementation](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/actions/builtin/catalog/register.ts): input schema, resolve URL, optional, initiator credentials và output entityRef.

> **Lưu ý phiên bản:** Input/output và chi tiết triển khai của built-in action có thể thay đổi theo phiên bản package Scaffolder Backend. Bài sử dụng hai dạng input catalogInfoUrl và repoContentsUrl/catalogInfoPath được implementation hiện hành hỗ trợ; hãy kiểm tra action trong phiên bản Backstage mà repository đang khóa trước khi phát hành workflow.
