# Phân biệt Template entity, bộ khung mã và task được tạo

## Mục tiêu học tập

Sau bài học thuộc chương **Software Templates** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Phân biệt Template entity trong Software Catalog, bộ khung mã nguồn (skeleton) và task thực thi do Scaffolder tạo ra.
2. Đọc cấu trúc một Template descriptor, hiểu vai trò của metadata, parameters, steps và output.
3. Lần theo dữ liệu từ form người dùng nhập vào action và các file được sinh từ skeleton.
4. Giải thích cách task thực thi các action để tạo repository, đăng ký Component và trả liên kết kết quả.
5. Nhận biết các artifact tồn tại trước, trong và sau một lần chạy template.
6. Điều tra lỗi template không hiển thị, file không được render, action thiếu, task thất bại hoặc Component chưa xuất hiện trong Catalog.
7. Thiết kế template có thể tái sử dụng, dễ kiểm thử, an toàn với credential và phù hợp quy trình self-service của tổ chức.

## 1. Vì sao cần phân biệt ba khái niệm?

Trong Backstage, Software Templates giúp đội platform đóng gói quy trình khởi tạo phần mềm thành một trải nghiệm tự phục vụ. Một lập trình viên có thể chọn mẫu dịch vụ Java, nhập tên, owner, repository và môi trường, sau đó để Scaffolder tạo mã nguồn, publish lên Git và đăng ký Component vào Software Catalog.

Khi tìm hiểu tính năng này, ba khái niệm thường bị gọi chung là “template”:

- **Template entity:** định nghĩa template được đăng ký trong Software Catalog. Nó mô tả biểu mẫu cần nhập và các bước sẽ chạy.
- **Code skeleton:** thư mục chứa file mẫu và nội dung placeholder mà Scaffolder sao chép/render để tạo mã nguồn ban đầu.
- **Scaffolder task:** một lần thực thi cụ thể của Template entity. Task chạy các step/action, ghi log, lưu trạng thái và kết quả của lần chạy.

Sau khi task thành công, tổ chức có thể có thêm repository và một Component entity được đăng ký vào Catalog. Các kết quả này cũng là những đối tượng riêng, không phải Template entity hay task.

Hãy hình dung một Template tên **Java Spring Boot Service** được đăng ký một lần. Mỗi khi lập trình viên tạo một dịch vụ mới từ template đó, Scaffolder tạo một task mới. Task lấy skeleton, thay placeholder bằng dữ liệu người dùng, tạo repository và đăng ký Component. Một Template có thể được chạy nhiều lần để tạo nhiều dịch vụ.

## 2. Phân biệt các đối tượng trong một quy trình

| Đối tượng | Bản chất | Nơi tồn tại | Vòng đời |
| --- | --- | --- | --- |
| Template entity | Định nghĩa có cấu trúc, kind Template | Software Catalog | Tồn tại và được cập nhật theo nguồn descriptor |
| Template descriptor | File YAML mô tả Template entity | Repository hoặc location được Catalog đọc | Thay đổi qua Git/review và refresh Catalog |
| Code skeleton | Các file/folder mẫu có placeholder | Cùng repository template hoặc nguồn được tham chiếu | Được đọc khi task chạy |
| Step | Một bước khai báo trong spec.steps | Template descriptor | Được thực thi theo từng task |
| Action | Handler thực hiện một thao tác cụ thể | Built-in action hoặc backend module đã cài | Chạy trong task |
| Scaffolder task | Một lần thực thi template | Scaffolder backend/task store | Có trạng thái, log, ID và kết quả riêng |
| Workspace | Thư mục làm việc tạm cho task | Môi trường chạy backend | Được dùng trong khi task thực thi |
| Repository được tạo | Mã nguồn sau khi skeleton được render và publish | GitHub/GitLab/Azure DevOps... | Tồn tại độc lập sau khi task kết thúc |
| Component entity | Entity phần mềm được đăng ký từ catalog-info.yaml được sinh ra | Software Catalog | Được Catalog ingest và quản lý theo location |
| Task output | Link hoặc nội dung kết quả hiển thị sau chạy | Task result/UI | Gắn với lần chạy cụ thể |

### 2.1. Template entity là bản hướng dẫn có thể tái sử dụng

Template entity thường có entity reference dạng:

~~~text
template:default/java-service
~~~

Nó cho biết template có tên gì, ai chịu trách nhiệm, tạo loại Component nào, cần người dùng nhập dữ liệu gì và backend sẽ chạy các bước nào. Template entity không phải bản sao của repository được tạo.

### 2.2. Skeleton là nguyên liệu để tạo mã nguồn

Skeleton là cây thư mục chứa những file sẽ được đưa vào workspace. Ví dụ:

~~~text
template/
  catalog-info.yaml
  package.json
  README.md
  Dockerfile
  src/
    main/
      java/
        com/acme/Application.java
~~~

Các file có thể chứa placeholder như tên dịch vụ, owner, package name hoặc cấu hình runtime. Khi action fetch:template chạy, Scaffolder lấy file, render giá trị và ghi kết quả vào workspace của task.

Skeleton không phải entity trong Catalog. Catalog không hiển thị mỗi file Java hoặc Dockerfile như một Template; nó hiển thị Template entity được mô tả trong template.yaml.

### 2.3. Task là một lần chạy, không phải định nghĩa

Mỗi lần người dùng submit form và bấm Create, Scaffolder tạo một task có ID riêng. Task thực thi các step của Template entity với bộ parameters cụ thể cho lần chạy đó.

Task có thể đang chờ, đang xử lý, hoàn tất, thất bại hoặc bị hủy. Giao diện và Task API cho phép theo dõi log, kiểm tra chi tiết, hủy hoặc retry theo khả năng của phiên bản Scaffolder.

Task không thay đổi định nghĩa template chỉ vì nó được chạy. Sửa Template entity không làm thay đổi những task đã hoàn tất trước đó.

## 3. Kiến trúc tổng thể: từ Template đến Component mới

~~~mermaid
flowchart TD
    SRC["Repository chứa template.yaml và skeleton"] --> CAT["Software Catalog"]
    CAT --> TE["Template entity<br/>template:default/java-service"]
    TE --> UI["Scaffolder UI<br/>/create"]
    USER["Developer nhập parameters"] --> UI
    UI --> TASK["Tạo Scaffolder task<br/>task ID riêng"]
    TASK --> WS["Task workspace"]
    TE --> STEPS["spec.steps"]
    STEPS --> ACT["Actions"]
    ACT --> WS
    WS --> SK["fetch:template<br/>render skeleton"]
    SK --> PUB["publish:github / publish:gitlab"]
    PUB --> REPO["Repository mới"]
    REPO --> REG["catalog:register"]
    REG --> COMP["Component entity mới"]
    COMP --> CAT
    TASK --> OUT["Task output<br/>repository link + Catalog link"]
~~~

Quy trình gồm hai luồng có liên hệ:

1. **Luồng quản lý Template:** repository chứa template descriptor và skeleton được đăng ký vào Catalog. Catalog tạo Template entity để Scaffolder hiển thị.
2. **Luồng thực thi:** người dùng chọn Template entity, nhập parameters, Scaffolder tạo task, chạy actions, publish mã nguồn và đăng ký Component mới.

Luồng thứ hai có thể chạy nhiều lần từ cùng một Template entity. Mỗi lần chạy có task ID riêng và có thể tạo repository/Component khác nhau.

## 4. Cấu trúc repository chứa Template

Một repository template thường được tổ chức như sau:

~~~text
backstage-templates/
  templates/
    java-service/
      template.yaml
      template/
        catalog-info.yaml
        README.md
        pom.xml
        Dockerfile
        .github/
          workflows/
            ci.yaml
        src/
          main/
            java/
              com/acme/Application.java
    node-service/
      template.yaml
      template/
        catalog-info.yaml
        package.json
        src/
          index.ts
~~~

Trong ví dụ:

- templates/java-service/template.yaml là descriptor của Template entity Java Service.
- templates/java-service/template/ là skeleton của dịch vụ Java được sinh ra.
- templates/node-service/template.yaml là một Template entity khác.
- templates/node-service/template/ là skeleton tương ứng của Node Service.

Tên thư mục template/ chỉ là quy ước tổ chức. Có thể dùng tên khác nếu đường dẫn trong action fetch:template trỏ đúng tới thư mục skeleton.

### 4.1. Không nhầm template.yaml với catalog-info.yaml

Hai file có vai trò khác nhau:

| File | Mô tả | Entity liên quan |
| --- | --- | --- |
| template.yaml | Khai báo biểu mẫu, step/action và output của template | Template |
| template/catalog-info.yaml | Descriptor được render để mô tả dịch vụ mới | Component |

File template.yaml thường có apiVersion scaffolder.backstage.io/v1beta3 và kind Template. File catalog-info.yaml được sinh ra thường có apiVersion backstage.io/v1alpha1 và kind Component.

Khi Catalog ingest template.yaml, nó tạo Template entity để Scaffolder hiển thị. Khi task chạy xong và action catalog:register đăng ký catalog-info.yaml được publish trong repository mới, Catalog tạo Component entity. Đây là hai entity reference khác nhau.

## 5. Template entity: đọc định nghĩa và metadata

Một Template entity là entity thuộc Software Catalog. Ví dụ:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: java-service
  title: Java Spring Boot Service
  description: Tạo dịch vụ Spring Boot theo tiêu chuẩn của tổ chức
  tags:
    - java
    - spring-boot
    - backend
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Thông tin dịch vụ
      required:
        - name
        - owner
      properties:
        name:
          title: Tên dịch vụ
          type: string
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
        description:
          title: Mô tả
          type: string
        owner:
          title: Nhóm sở hữu
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group
    - title: Repository
      required:
        - repoUrl
      properties:
        repoUrl:
          title: Repository đích
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
            allowedOwners:
              - acme
  steps:
    - id: fetchBase
      name: Lấy skeleton và render file
      action: fetch:template
      input:
        url: ./template
        values:
          name: ${{ parameters.name }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}
    - id: publish
      name: Tạo repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.description }}
        defaultBranch: main
    - id: register
      name: Đăng ký Component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
  output:
    links:
      - title: Mở repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Mở Component trong Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
~~~

Đây là ví dụ minh họa theo schema Template v1beta3 được tài liệu Scaffolder sử dụng. Hãy đối chiếu schema với phiên bản Backstage của dự án trước khi đưa vào production.

### 5.1. metadata mô tả Template entity

Các trường metadata thường dùng:

- name: định danh ổn định của Template trong namespace.
- title: tên hiển thị cho lập trình viên.
- description: mục đích và loại artifact được tạo.
- tags: nhãn giúp tìm kiếm hoặc nhóm template.
- annotations: metadata bổ sung nếu plugin hoặc quy ước nội bộ cần.

Ví dụ Template có entity reference template:default/java-service. Nếu đổi metadata.name, entity reference thay đổi và các tham chiếu hoặc automation dựa vào tên cũ có thể bị ảnh hưởng.

### 5.2. spec.owner và spec.type

spec.owner xác định nhóm hoặc User chịu trách nhiệm duy trì Template. Đây là owner của chính Template entity, không phải owner của Component sẽ được sinh ra.

spec.type mô tả loại Component mà template hướng tới, ví dụ service, website hoặc library. Giá trị này giúp tổ chức phân loại template; nên thống nhất taxonomy với Component spec.type được tạo ra.

Owner của Template và owner của Component có thể khác nhau:

- Template owner có thể là Platform.
- Component owner được người dùng chọn là Payments.
- Platform chịu trách nhiệm duy trì quy trình tạo dịch vụ.
- Payments chịu trách nhiệm phát triển và vận hành dịch vụ được tạo.

### 5.3. spec.parameters: dữ liệu người dùng nhập

parameters là JSON Schema được Scaffolder dùng để dựng form trên frontend. Có thể chia thành nhiều bước nhập liệu.

Ví dụ:

- Tên và mô tả dịch vụ.
- Owner Group.
- Repository host/organization/name.
- Runtime hoặc ngôn ngữ.
- Tùy chọn database, cache, observability.
- Môi trường triển khai.

Các thuộc tính required, type, enum, pattern, minimum, maximum và format giúp kiểm tra dữ liệu. Các trường ui:field và ui:options chọn giao diện chuyên biệt như OwnerPicker hoặc RepoUrlPicker.

Form parameters chỉ là giao diện thu thập đầu vào. Backend vẫn cần kiểm tra dữ liệu và quyền thực thi ở action; không coi giá trị do frontend gửi là dữ liệu đáng tin tuyệt đối.

### 5.4. spec.steps: chuỗi hành động backend

steps là danh sách step mà Scaffolder thực thi. Mỗi step thường có:

- id: tên duy nhất trong Template, dùng tham chiếu output của step.
- name: nhãn hiển thị trên giao diện task.
- action: ID của action đã đăng ký trong backend.
- input: dữ liệu truyền cho action.
- if: điều kiện để bỏ qua hoặc chạy step.
- each: chạy cùng step nhiều lần theo tập dữ liệu.

Một Template có thể gọi built-in action như fetch:template, fetch:plain, publish:github, publish:gitlab và catalog:register. Một số action cần cài backend module tương ứng trước khi Template có thể sử dụng.

### 5.5. spec.output: kết quả hiển thị sau task

output định nghĩa những liên kết hoặc nội dung mà giao diện hiển thị sau khi task hoàn tất.

Ví dụ:

- Link tới repository vừa tạo.
- Link tới Component trong Catalog.
- Link tới pipeline CI.
- Tóm tắt tên dịch vụ và owner.

Output thường lấy giá trị từ parameters hoặc step outputs. Nó không phải skeleton và cũng không phải task record; nó là phần kết quả được Template định nghĩa để hiển thị cho người chạy.

## 6. Code skeleton: file mẫu được render thành source code

Skeleton là cây file được dùng làm đầu vào cho action fetch:template. Đây là nơi platform team đặt những nội dung tiêu chuẩn mà mọi dịch vụ sinh ra cần có.

Ví dụ:

~~~text
template/
  catalog-info.yaml
  README.md
  pom.xml
  Dockerfile
  .github/
    workflows/
      ci.yaml
  src/
    main/
      java/
        com/acme/Application.java
~~~

File skeleton có thể chứa giá trị cố định như cấu trúc thư mục, dependency, pipeline và quy ước logging. Các giá trị khác nhau theo từng dịch vụ được biểu diễn bằng placeholder.

### 6.1. Ví dụ catalog-info.yaml trong skeleton

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
  annotations:
    github.com/project-slug: acme/${{ values.name }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
~~~

Khi task chạy, action fetch:template nhận các giá trị trong input.values và render file. Ví dụ người dùng nhập:

~~~yaml
name: payment-api
description: API xử lý thanh toán
owner: group:default/payments
~~~

File được sinh ra sẽ có nội dung tương ứng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: API xử lý thanh toán
  annotations:
    github.com/project-slug: acme/payment-api
spec:
  type: service
  lifecycle: experimental
  owner: group:default/payments
~~~

Đây là Component descriptor được tạo trong repository đích. Nó không còn là Template descriptor.

### 6.2. Hai ngữ cảnh biểu thức khác nhau

Cần phân biệt biểu thức trong template.yaml với biểu thức trong skeleton:

| Vị trí | Cú pháp | Ý nghĩa |
| --- | --- | --- |
| template.yaml, parameters/steps/output | ${{ parameters.name }} | Lấy dữ liệu người dùng nhập |
| template.yaml, output của step trước | ${{ steps.publish.output.remoteUrl }} | Lấy kết quả action |
| template.yaml, secret parameter | ${{ secrets.token }} | Lấy secret được bảo vệ |
| Skeleton được fetch:template render | ${{ values.name }} | Lấy giá trị đã truyền vào input.values |

Ví dụ trong template.yaml:

~~~yaml
steps:
  - id: fetchBase
    action: fetch:template
    input:
      url: ./template
      values:
        name: ${{ parameters.name }}
~~~

Trong file README.md thuộc skeleton:

~~~markdown
# ${{ values.name }}

${{ values.description }}

Owner: ${{ values.owner }}
~~~

Nếu dùng parameters.name trực tiếp trong skeleton, file có thể không được render như mong muốn vì skeleton nhận ngữ cảnh values. Ngược lại, values.name không phải dữ liệu form để tham chiếu trực tiếp ở template.yaml.

### 6.3. Điều kiện và vòng lặp trong skeleton

Nunjucks-compatible templating có thể tạo nội dung có điều kiện:

~~~yaml
{% if values.enableDatabase %}
spring:
  datasource:
    url: ${DATABASE_URL}
{% endif %}
~~~

Có thể dùng vòng lặp cho danh sách module hoặc dependency nếu quy ước template cho phép. Nên giữ logic skeleton đơn giản, dễ đọc và dễ kiểm thử. Logic nghiệp vụ phức tạp, truy cập hệ thống ngoài hoặc tạo resource nên đặt trong action phù hợp.

### 6.4. Skeleton không nhất thiết chỉ là một thư mục local

Action fetch:template có thể đọc nguồn được cấu hình và được phép truy cập. Trong ví dụ phổ biến, url: ./template tham chiếu thư mục skeleton tương đối với vị trí Template descriptor. Có thể dùng nguồn được hỗ trợ khác nếu backend UrlReader và cấu hình đọc cho phép.

Khi sử dụng remote source, cần kiểm tra host integration, quyền đọc và quy tắc backend.reading.allow. Không mở rộng danh sách host đọc một cách tùy tiện.

## 7. Scaffolder task: một lần chạy cụ thể

Khi người dùng chọn Template trên trang /create, frontend hiển thị form dựa trên spec.parameters. Sau khi nhập dữ liệu và xác nhận trang Review, người dùng bấm Create. Scaffolder backend tạo một task mới.

Task có thể được xem như một execution record gồm:

- Task ID để truy vết lần chạy.
- Template được sử dụng.
- Parameters đã submit và secret được truyền qua cơ chế bảo vệ của Scaffolder; không xem secret là dữ liệu log/output công khai.
- Các step và action đã thực hiện.
- Trạng thái thực thi.
- Log/event theo tiến trình.
- Kết quả và output sau khi hoàn tất.

Một Template entity có thể tạo nhiều task:

~~~mermaid
flowchart TD
    T["Template entity<br/>java-service"]
    T --> A["Task #101<br/>payment-api"]
    T --> B["Task #102<br/>order-api"]
    T --> C["Task #103<br/>inventory-api"]
    A --> RA["Repository payment-api"]
    B --> RB["Repository order-api"]
    C --> RC["Repository inventory-api"]
    A --> CA["Component payment-api"]
    B --> CB["Component order-api"]
    C --> CC["Component inventory-api"]
~~~

Template entity là định nghĩa dùng chung; task #101, #102, #103 là ba lần thực thi độc lập với parameters và kết quả riêng.

### 7.1. Task workspace

Scaffolder chạy các action trong workspace của task. Action fetch:template thường tạo file trong workspace; action publish đọc file từ workspace để tạo repository.

Workspace là vùng làm việc trong backend, không phải thư mục skeleton gốc và cũng không phải repository cuối cùng. Nó tồn tại để các action trao đổi file trong một lần chạy.

### 7.2. Step và Action khác nhau thế nào?

- **Step** là một mục trong spec.steps, xác định thứ tự, tên, điều kiện và action cần gọi.
- **Action** là phần logic thực thi được backend đăng ký với một ID, schema input/output và handler.

Ví dụ:

~~~yaml
steps:
  - id: publish
    name: Publish to GitHub
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
~~~

publish là step ID; publish:github là action ID. Step này gọi action đã cài trong backend và truyền repoUrl làm input.

Nếu Template gọi một action mà backend chưa đăng ký, task sẽ thất bại tại step đó với lỗi action không tồn tại hoặc không được hỗ trợ.

### 7.3. Step output được truyền sang step tiếp theo

Một action có thể xuất dữ liệu để step sau dùng. Ví dụ action publish:github trả repoContentsUrl:

~~~yaml
steps:
  - id: publish
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
  - id: register
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

Step register dùng output của publish để đăng ký descriptor trong repository vừa tạo. Vì vậy, task là nơi điều phối chuỗi action và truyền kết quả giữa chúng.

### 7.4. Task log, cancel và retry

Giao diện Scaffolder cho phép người dùng xem tiến trình, mở log của step bị lỗi và hủy task đang chạy. Khi cancel, Scaffolder gửi tín hiệu hủy; step hiện tại chỉ dừng ngay nếu action hỗ trợ cancellation. Các step tiếp theo sẽ không tiếp tục theo luồng hủy.

Task API hỗ trợ các thao tác như liệt kê task, lấy chi tiết theo ID, hủy task, retry và đọc task events/log. Task list có thể lọc theo ownership hoặc trạng thái.

Phân biệt hai thao tác thường gặp:

- **Retry:** khởi động lại task từ điểm thất bại theo khả năng của task API/phiên bản đang dùng.
- **Start Over:** từ giao diện task list, tạo một lần thực thi mới với parameters đã điền trước đó; người dùng có thể sửa dữ liệu trước khi chạy lại.

Khi action đã tạo repository hoặc resource bên ngoài trước lúc task thất bại, retry có thể gặp resource đã tồn tại. Action tích hợp nên có tính idempotent hoặc kiểm tra trạng thái trước khi tạo lại.

## 8. Sau task: repository và Component mới

Một quy trình tạo dịch vụ thường có ít nhất ba kết quả:

1. Repository chứa mã nguồn được render từ skeleton.
2. Component entity được Catalog ingest từ catalog-info.yaml.
3. Task output chứa link giúp người dùng mở repository và Component.

Ví dụ repository mới:

~~~text
payment-api/
  catalog-info.yaml
  README.md
  pom.xml
  Dockerfile
  .github/
    workflows/
      ci.yaml
  src/
    main/
      java/
        com/acme/Application.java
~~~

File catalog-info.yaml trong repository là descriptor của Component. Khi action catalog:register chạy, Catalog tiếp nhận location của file đó và tạo hoặc cập nhật Component entity tương ứng.

Entity mới có thể có reference:

~~~text
component:default/payment-api
~~~

Trong khi Template entity ban đầu vẫn là:

~~~text
template:default/java-service
~~~

Task có ID riêng, ví dụ một UUID do Scaffolder cấp. Ba định danh này trả lời ba câu hỏi khác nhau:

- Template ref: người dùng đã chọn quy trình nào?
- Task ID: lần chạy cụ thể nào đã tạo ra kết quả?
- Component ref: phần mềm nào đã được đăng ký vào Catalog?

### 8.1. Component không tự động được tạo chỉ vì repository được publish

Nếu Template chỉ có action publish:github, Scaffolder có thể tạo repository nhưng Catalog chưa chắc đã có Component entity. Muốn đăng ký Component, cần có descriptor hợp lệ trong repository và một bước đăng ký như catalog:register hoặc một cơ chế discovery khác.

Ngược lại, nếu catalog:register chạy trước khi file được publish hoặc path không đúng, Catalog có thể không đọc được descriptor. Hãy kiểm tra thứ tự step và output URL từ action publish.

### 8.2. Task thành công không đảm bảo runtime service đã chạy

Một task có thể tạo source code, publish repository và đăng ký Component thành công. Điều đó chỉ chứng minh quy trình scaffolding đã hoàn tất. Nó không đồng nghĩa:

- CI build đã chạy và pass.
- Container image đã được build.
- Deployment đã lên Kubernetes.
- Health check của service đã thành công.
- Monitoring và alert đã được cấu hình đầy đủ.

Nếu Template có các action deploy hoặc provision, task có thể tạo thêm resource, nhưng trạng thái runtime vẫn cần được kiểm tra từ hệ thống đích và plugin tương ứng.

## 9. Đưa Template entity vào Software Catalog

Template descriptor phải được Catalog ingest trước khi xuất hiện trong trang Create. Có thể đăng ký bằng static location:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/backstage-templates/blob/main/templates/java-service/template.yaml
      rules:
        - allow:
            - Template
~~~

Hoặc đăng ký bằng file location trong môi trường phát triển:

~~~yaml
catalog:
  locations:
    - type: file
      target: ../../templates/java-service/template.yaml
      rules:
        - allow:
            - Template
~~~

Có thể dùng Catalog Import hoặc discovery/integration phù hợp để đưa Template vào Catalog. Quy tắc location phải cho phép kind Template; nếu không, file có thể được tìm thấy nhưng entity bị từ chối theo Catalog rules.

### 9.1. Backend modules cần có

Một cấu hình backend hiện đại thường cần:

- Scaffolder backend để nhận và thực thi task.
- Catalog backend để lưu Template/Component entity.
- Catalog Scaffolder entity model module để hỗ trợ Template kind trong Catalog.
- Action module theo SCM mà template sử dụng, ví dụ GitHub hoặc GitLab.
- Các module bổ sung nếu template gọi action từ hệ thống khác.

Ví dụ cài action module GitHub:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-github
~~~

Ví dụ đăng ký backend:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(
  import('@backstage/plugin-catalog-backend-module-scaffolder-entity-model'),
);
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));

backend.start();
~~~

Đây là cấu hình rút gọn minh họa phần Catalog và Scaffolder. Ứng dụng thực tế còn cần các plugin/module khác và cấu hình SCM integration trong app-config.yaml.

### 9.2. Template thay đổi nhưng trang Create vẫn hiển thị bản cũ

Khi thay template.yaml hoặc skeleton trong repository, Catalog có thể chưa đọc phiên bản mới ngay. Nếu Template entity được quản lý bởi location tĩnh hoặc URL, hãy refresh location tương ứng và kiểm tra lần processing mới.

Sau khi refresh, xác nhận:

- Template entity đã cập nhật.
- Các parameter form hiển thị đúng.
- Step/action mới đã được backend hỗ trợ.
- URL skeleton vẫn trỏ đúng.
- Task thử nghiệm render ra nội dung mới.

Đừng nhầm việc thay file trong Git với việc Catalog đã cập nhật Template entity.

## 10. Tích hợp SCM và action modules

Template có thể dùng các action để tạo repository hoặc gửi thay đổi lên hệ thống quản lý mã nguồn. Một số action modules phổ biến:

| SCM | Action/module thường dùng | Kết quả |
| --- | --- | --- |
| GitHub | publish:github | Tạo repository hoặc publish source lên GitHub |
| GitLab | publish:gitlab | Tạo project/repository hoặc publish source lên GitLab |
| Azure DevOps | Action module Azure DevOps | Publish repository theo khả năng của module |
| Bitbucket | Action module Bitbucket Cloud/Server | Publish source vào workspace/project tương ứng |

Các action không nhất thiết được cài mặc định trong backend. Cần cài module và khai báo integration host/token phù hợp. RepoUrlPicker chỉ nên cho phép host mà tổ chức đã cấu hình và muốn hỗ trợ.

Ngoài action publish, Template thường gọi:

- fetch:template để render skeleton.
- fetch:plain để lấy nội dung không cần render.
- catalog:register để đăng ký descriptor.
- debug:log để hỗ trợ thử nghiệm.
- Custom action để gọi API nội bộ hoặc thực hiện quy trình riêng.

Danh sách action đã đăng ký có thể xem tại trang /create/actions. Nếu action không xuất hiện, kiểm tra backend module đã được cài và nạp hay chưa.

## 11. Bảo mật parameters, secrets và task execution

Software Template có thể tạo repository, cấp tài nguyên cloud, cấu hình CI/CD hoặc gọi API nội bộ. Vì vậy, cần xem template như một workflow backend có quyền thực thi.

### 11.1. Parameters không phải nơi lưu secret lâu dài

Parameters thường là dữ liệu người dùng nhập như tên dịch vụ, owner, repository và runtime. Không đưa token, mật khẩu hoặc private key vào trường thông thường nếu có cách quản lý secret phù hợp.

Với secret parameter, có thể dùng field Secret và tham chiếu bằng secrets thay vì parameters:

~~~yaml
parameters:
  - title: Thông tin xác thực
    required:
      - deployToken
    properties:
      deployToken:
        type: string
        ui:field: Secret

steps:
  - id: deploy
    action: acme:deploy
    input:
      token: ${{ secrets.deployToken }}
~~~

Secret được bảo vệ khỏi hiển thị như một parameter thông thường. Tuy nhiên, action vẫn phải xử lý secret an toàn, không ghi token vào log, file skeleton hoặc output.

### 11.2. Default environment secrets

Scaffolder có thể cung cấp parameters và secrets mặc định qua cấu hình backend:

~~~yaml
scaffolder:
  defaultEnvironment:
    parameters:
      region: ap-southeast-1
      organizationName: acme
    secrets:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      DOCKER_REGISTRY_TOKEN: ${DOCKER_REGISTRY_TOKEN}
~~~

Trong template, có thể dùng:

~~~yaml
steps:
  - id: publish
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ environment.secrets.GITHUB_TOKEN }}
~~~

Default secrets chỉ dành cho backend action execution, không nên đưa vào frontend form. Dùng secret manager hoặc biến môi trường để cấp credential.

### 11.3. Giới hạn đích publish

Với RepoUrlPicker, dùng allowedHosts để giới hạn SCM host. Có thể thêm allowedOwners và allowedRepos nếu chỉ muốn publish vào một tập organization/repository nhất định.

Không cho phép người dùng nhập tùy ý host nội bộ hoặc endpoint nhạy cảm nếu action có thể gửi credential tới host đó. Backend integration và action phải thực hiện kiểm tra đích đến theo cấu hình tin cậy.

### 11.4. Permission và quyền của action

Người có thể xem Template không nhất thiết được phép chạy mọi Template hoặc mọi action. Scaffolder tích hợp Permission Framework để tổ chức kiểm soát task, parameter, step và action theo policy.

Hãy xem xét:

- Ai được chạy Template tạo repository public?
- Ai được chạy action provision hạ tầng?
- Ai được truyền secret hoặc tham số triển khai production?
- Ai được xem task log và output?
- Ai được retry hoặc cancel task của người khác?

Không dùng việc ẩn Template trên frontend như biện pháp bảo vệ duy nhất. Backend permission và quyền tại SCM/cloud/CI/CD vẫn phải được kiểm tra.

## 12. Kiểm thử Template trước khi đưa vào sử dụng

Template là quy trình có thể tạo tài nguyên thật. Hãy kiểm thử từ form đến kết quả repository và Catalog entity.

### Bước 1 — Kiểm tra Template entity

Tìm Template trong Catalog hoặc trang /create. Kiểm tra tên, mô tả, owner, tags và entity reference.

Nếu không xuất hiện, kiểm tra location đã đăng ký, rule allow Template và Catalog processing status.

### Bước 2 — Kiểm tra form parameters

- Trường required có đúng không?
- Pattern/enum/type có validate đúng không?
- OwnerPicker chỉ cho phép chọn Group phù hợp không?
- RepoUrlPicker chỉ cho phép host/owner dự kiến không?
- Các parameter có mô tả rõ để developer biết cần nhập gì không?

### Bước 3 — Kiểm tra skeleton render

Dùng Template Editor hoặc môi trường thử nghiệm để load template directory và xem kết quả dry-run. Kiểm tra:

- Tất cả file cần thiết có được fetch không?
- Placeholder values đã được thay đúng chưa?
- Điều kiện Nunjucks có hoạt động đúng không?
- File không chứa secret hoặc placeholder còn sót lại không?
- catalog-info.yaml có entity name và owner hợp lệ không?

### Bước 4 — Kiểm tra action modules

Xác nhận tất cả action ID trong spec.steps đã được đăng ký ở backend. Kiểm tra action schema input/output và các SCM integration credentials.

Có thể xem action list ở /create/actions để biết action nào đang được cài.

### Bước 5 — Chạy task thử nghiệm

Dùng repository thử nghiệm và quyền publish giới hạn. Theo dõi từng step và log:

1. fetch:template hoàn thành.
2. Các file đã được render trong workspace.
3. publish action tạo repository đúng visibility.
4. catalog:register nhận đúng URL và path.
5. Task output chứa link repository và Component.

### Bước 6 — Xác minh kết quả độc lập

Mở repository vừa tạo, đọc catalog-info.yaml, kiểm tra file build và pipeline. Sau đó tìm Component trong Catalog bằng entity reference. Kiểm tra task status, output và log nếu thiếu kết quả.

Task success chỉ là một tín hiệu. Cần xác minh repository và Component thực sự tồn tại ở hệ thống đích.

## 13. Troubleshooting: lỗi thuộc Template, skeleton hay task?

| Triệu chứng | Lớp cần kiểm tra | Nguyên nhân thường gặp |
| --- | --- | --- |
| Template không xuất hiện trong /create | Template entity | Location chưa đăng ký, Catalog rules không cho phép Template hoặc processing lỗi |
| Trang Create hiển thị nội dung cũ | Template entity/source | Location chưa refresh hoặc Catalog chưa đọc phiên bản mới |
| Form thiếu trường | spec.parameters | JSON Schema sai, field chưa khai báo hoặc ui:field extension chưa được cài |
| Task báo action không tồn tại | Step/action/backend | Thiếu backend action module hoặc action ID viết sai |
| File skeleton không xuất hiện | Skeleton/fetch:template | Sai URL, sai path, nguồn không đọc được hoặc targetPath không đúng |
| File có placeholder chưa render | Skeleton | Dùng sai ngữ cảnh parameters thay vì values hoặc thiếu input.values |
| Task lỗi ở bước publish | Action/SCM | Credential thiếu quyền, host sai, repository đã tồn tại hoặc visibility không hợp lệ |
| Repository có nhưng Component không xuất hiện | Step register/Catalog | Thiếu catalog-info.yaml, catalogInfoPath sai, URL output sai hoặc Catalog từ chối entity |
| Task bị treo hoặc chậm | Task/action/runtime | Action chờ API ngoài, timeout, network hoặc worker/backend quá tải |
| Retry tạo lỗi resource đã tồn tại | Task/action | Action không idempotent hoặc lần chạy trước đã tạo resource nhưng chưa ghi nhận output |
| Output không có link | spec.output/step output | Sai step ID, action không trả output hoặc biểu thức tham chiếu sai |
| Template có owner nhưng Component sai owner | Skeleton mapping | Owner của Template bị nhầm với owner parameter của Component |

### 13.1. Template không xuất hiện

Kiểm tra location của Template descriptor:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/backstage-templates/blob/main/templates/java-service/template.yaml
      rules:
        - allow: [Template]
~~~

Đảm bảo kind Template được phép. Sau đó kiểm tra entity trong Catalog và refresh location nếu nguồn đã thay đổi.

### 13.2. Skeleton không render

Đối chiếu:

- URL trong fetch:template có đúng thư mục skeleton không?
- Template descriptor có thể đọc thư mục tương đối đó không?
- input.values có chứa đủ key skeleton cần không?
- File dùng values.name hay parameters.name?
- Template syntax có tương thích Nunjucks subset mà Backstage hỗ trợ không?

Ví dụ đúng:

~~~yaml
input:
  url: ./template
  values:
    name: ${{ parameters.name }}
~~~

Trong file skeleton:

~~~text
Service name: ${{ values.name }}
~~~

### 13.3. Task thất bại sau khi publish

Nếu repository đã được tạo nhưng task thất bại ở bước register, không nên lập tức chạy lại mà không kiểm tra trạng thái repository. Task có thể đã hoàn thành một phần side effect bên ngoài.

Kiểm tra repository có tồn tại, catalog-info.yaml có được commit, URL có thể đọc và action catalog:register có nhận đúng repoContentsUrl hay không. Khi thiết kế action tùy chỉnh, hãy làm cho thao tác có tính idempotent hoặc có cơ chế phát hiện resource đã tồn tại.

## 14. Thiết kế Template bền vững cho DEVOPS_BACKSTAGE

Với một portal phục vụ nhiều nhóm, Template entity và skeleton nên được quản lý như sản phẩm nội bộ của Platform Engineering.

### 14.1. Phân vai rõ ràng

| Vai trò | Trách nhiệm |
| --- | --- |
| Template owner | Duy trì descriptor, form, steps và tiêu chuẩn của template |
| Skeleton maintainer | Cập nhật source files, dependencies, pipeline và cấu trúc project |
| Developer sử dụng template | Cung cấp parameters chính xác và chịu trách nhiệm về service mới |
| Platform team | Cung cấp action modules, integration và runtime capability |
| Security team | Xác định policy cho secret, permission và tài nguyên nhạy cảm |

Một Template entity có thể có owner là Platform, trong khi Component sinh ra có owner do developer chọn từ Catalog.

### 14.2. Version hóa và tương thích

Template source nên được quản lý trong Git với pull request và review. Có thể gắn tag/version hoặc duy trì các Template entity khác nhau khi cần hỗ trợ nhiều thế hệ công nghệ.

Khi thay skeleton:

- Xác định thay đổi có ảnh hưởng source code mới tạo không.
- Cập nhật test fixture và ví dụ.
- Kiểm tra các file sinh ra không còn placeholder cũ.
- Thử với parameters hợp lệ và không hợp lệ.
- Refresh Template entity để Catalog đọc phiên bản mới.
- Ghi rõ thay đổi trong description hoặc tài liệu template.

Không giả định task đã hoàn tất sẽ tự cập nhật theo skeleton mới. Repository đã tạo là sản phẩm độc lập; muốn nâng cấp phải có quy trình migration/update riêng.

### 14.3. Không nhồi mọi quy trình vào một Template

Template tốt nên có mục đích rõ ràng: Java service, Node API, frontend website, library hoặc infrastructure module. Tránh tạo một template duy nhất với quá nhiều nhánh điều kiện khiến form và step khó hiểu.

Có thể chia Template theo:

- Loại artifact.
- Runtime/framework.
- Mức độ tuân thủ hoặc môi trường.
- Mô hình deployment.
- Nhóm sở hữu template.

Dùng tags và description để developer chọn đúng template.

### 14.4. Task có thể tạo side effects

Một task không chỉ tạo file. Action có thể tạo repository, branch, pull request, cloud resource, namespace hoặc deployment. Nếu một step sau thất bại, những side effect trước đó vẫn có thể tồn tại.

Thiết kế workflow nên:

- Xác định thứ tự step để tránh tạo tài nguyên quá sớm.
- Kiểm tra quyền và đầu vào trước khi tạo resource.
- Dùng action idempotent khi có thể.
- Có bước cleanup khi phù hợp.
- Ghi log đủ để điều tra nhưng không làm lộ secret.
- Xác minh trạng thái hệ thống đích trước khi retry.

## 15. Bài tập thực hành

Team Platform muốn cung cấp Template Java Spring Boot Service cho các nhóm Payments và Identity. Khi developer sử dụng, hệ thống cần tạo repository GitHub, sinh catalog-info.yaml với owner do người dùng chọn, rồi đăng ký Component vào Catalog.

Hãy thiết kế:

1. Cây thư mục chứa template.yaml và skeleton.
2. Template entity có metadata, owner, type, parameters, steps và output.
3. Skeleton có pom.xml, README.md, Dockerfile và catalog-info.yaml.
4. Mapping từ parameters.name/owner sang values.name/owner.
5. Chuỗi action fetch:template → publish:github → catalog:register.
6. Các backend module và GitHub integration cần có.
7. Cách phân biệt Template entity, task ID và Component entity sau khi chạy.
8. Cách xử lý khi task publish thành công nhưng catalog:register thất bại.
9. Cách bảo vệ credential và giới hạn repository host/owner.
10. Cách kiểm thử dry-run và xác minh repository/Component sau task.

**Gợi ý đối chiếu:**

- Template entity có reference template:default/java-service.
- template.yaml mô tả form và steps; thư mục template/ chứa code skeleton.
- fetch:template nhận parameters qua input.values và render các file dùng values.*.
- publish:github tạo repository và trả output remoteUrl/repoContentsUrl.
- catalog:register dùng repoContentsUrl và catalogInfoPath để đăng ký catalog-info.yaml.
- Task có ID riêng cho mỗi lần chạy; Component mới có reference component:default/<service-name>.
- Nếu publish đã tạo repository, hãy kiểm tra repository và descriptor trước khi retry.
- Secret đặt ở backend environment/secret store và không xuất hiện trong skeleton hoặc task output.

## 16. Ghi nhớ

- **Template entity** là định nghĩa có kind Template trong Software Catalog.
- **Template descriptor** thường là template.yaml, chứa metadata, parameters, steps và output.
- **Code skeleton** là cây file mẫu mà fetch:template lấy và render thành source code.
- **Step** khai báo một bước trong quy trình; **Action** là logic backend thực thi bước đó.
- **Scaffolder task** là một lần chạy Template entity, có task ID, trạng thái, log và kết quả riêng.
- Một Template entity có thể tạo nhiều task; mỗi task có thể tạo một repository và Component riêng.
- parameters được tham chiếu bằng parameters.* trong template.yaml; skeleton dùng values.* sau khi fetch:template nhận input.values.
- catalog:register đăng ký Component descriptor được sinh ra; chỉ publish repository chưa đủ để bảo đảm Component xuất hiện.
- Task success không chứng minh service đã build, deploy hoặc khỏe trong runtime.
- Quản lý Template, skeleton, action modules, permissions và secrets như một quy trình self-service có kiểm soát.

## Tài liệu tham khảo

1. [Backstage — Software Templates Overview](https://backstage.io/docs/features/software-templates/) — trải nghiệm chọn template, nhập form, chạy task, xem kết quả và task list.
2. [Backstage — Adding your own Templates](https://backstage.io/docs/features/software-templates/adding-templates/) — đăng ký Template entity vào Catalog và refresh location.
3. [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/) — Template descriptor, parameters, steps, output, templating syntax và Template Editor.
4. [Backstage — Template Entity Descriptor](https://backstage.io/docs/features/software-catalog/descriptor-format/) — kind Template và các trường của spec.
5. [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/) — SCM integrations, publish defaults, default environment và secrets.
6. [Backstage — Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/) — action modules cho fetch, Catalog và các SCM provider.
7. [Backstage — Scaffolder Tasks API](https://backstage.io/docs/features/software-templates/api/tasks/) — tạo, liệt kê, kiểm tra, cancel, retry và đọc task events.
8. [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/) — mở rộng Scaffolder bằng action backend tùy chỉnh.
