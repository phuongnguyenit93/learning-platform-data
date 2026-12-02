# Khai báo owner, type, mô tả và hướng dẫn sử dụng

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích cấu trúc metadata và spec của một Software Template trong Backstage.
- Khai báo owner để xác định nhóm chịu trách nhiệm duy trì template.
- Chọn type nhất quán với loại Component mà template tạo ra.
- Viết title, description và tags giúp lập trình viên tìm đúng template.
- Viết hướng dẫn sử dụng ngay trong các bước và trường nhập liệu của Scaffolder form.
- Phân biệt owner của template với owner được người dùng chọn cho Component mới.
- Kiểm tra template từ giao diện Create, Template Editor và quy trình dry-run.

## 1. Software Template là một entity trong Catalog

Software Template là định nghĩa tự động hóa việc tạo phần mềm. Template có thể lấy skeleton source code, yêu cầu người dùng nhập thông tin, thay thế biến, thực hiện các action như tạo repository, cấu hình tài nguyên và đăng ký Component vào Software Catalog.

Trong Backstage, template được lưu dưới dạng entity có kind Template. Người dùng tìm và chạy các template đã được Catalog ingest tại trang **Create**, thường có URL /create. Một template có hai nhóm nội dung:

- **Metadata:** mô tả template là gì, ai chịu trách nhiệm, thuộc loại nào và có thể tìm bằng từ khóa nào.
- **Spec:** xác định owner, type, biểu mẫu nhập liệu (parameters), các bước tự động hóa (steps) và kết quả trả về (output).

Metadata tốt giúp lập trình viên quyết định có nên dùng template hay không. Phần hướng dẫn trong biểu mẫu giúp họ cung cấp đúng dữ liệu. Các step biến dữ liệu đó thành repository hoặc Component có thể vận hành.

```mermaid
flowchart TD
    A[Template YAML] --> B[Software Catalog ingest]
    B --> C[Template entity trong Catalog]
    C --> D[Create page / chọn template]
    D --> E[Hiển thị title, description, owner, type, tags]
    E --> F[Parameters form và hướng dẫn]
    F --> G[Review thông tin]
    G --> H[Scaffolder chạy steps]
    H --> I[Tạo repository / tài nguyên]
    I --> J[Register Component]
    J --> K[Output links]
```

### 1.1. Chọn đúng API version

Template YAML hiện đại dùng API version của Scaffolder:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
```

Đừng nhầm scaffolder.backstage.io/v1beta3 với API version thường gặp của Component như backstage.io/v1alpha1. Template là một loại entity có schema riêng; khi template tạo ra Component, file catalog-info.yaml của Component sẽ dùng API version của Component.

Ví dụ:

```yaml
# template.yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
```

```yaml
# catalog-info.yaml được sinh ra cho Component
apiVersion: backstage.io/v1alpha1
kind: Component
```

## 2. Khai báo owner của template

### 2.1. Owner chịu trách nhiệm duy trì template

spec.owner xác định cá nhân hoặc nhóm chịu trách nhiệm cuối cùng về template. Đây là nơi lập trình viên liên hệ khi template lỗi, cần bổ sung tính năng hoặc muốn đề xuất thay đổi quy trình tạo phần mềm.

Trong tổ chức, owner thường là một Group như Platform Engineering, Developer Experience hoặc một nhóm quản trị ngôn ngữ/framework. Ví dụ:

```yaml
spec:
  owner: group:default/platform-engineering
```

Có thể dùng User entity nếu một cá nhân thực sự là người chịu trách nhiệm:

```yaml
spec:
  owner: user:default/jane-doe
```

Nên dùng entity reference đầy đủ gồm kind:namespace/name để tránh mơ hồ. Dạng rút gọn như platform-engineering thường được hiểu theo mặc định là Group trong namespace default, nhưng full reference giúp reviewer nhìn thấy chính xác owner dự kiến.

Khi Catalog xử lý spec.owner, nó tạo quan hệ ownedBy từ Template tới owner và quan hệ ngược ownerOf. Vì vậy, người dùng có thể lần theo nhóm chịu trách nhiệm từ trang Catalog.

Tài liệu descriptor hiện tại liệt kê spec.owner là optional trong bảng tổng hợp nhưng phần mô tả ngữ nghĩa yêu cầu trường này. Với template dùng trong tổ chức, hãy luôn khai báo owner để trách nhiệm vận hành rõ ràng.

### 2.2. Owner của template khác owner của Component mới

Đây là điểm dễ nhầm nhất khi viết Software Template:

| Trường | Ý nghĩa | Ai quyết định? |
| --- | --- | --- |
| spec.owner của Template | Nhóm duy trì template và hỗ trợ người dùng template. | Nhóm quản trị template. |
| parameters.properties.owner | Owner của Component mà người dùng sắp tạo. | Người chạy template chọn trong biểu mẫu. |
| spec.owner trong catalog-info.yaml được sinh ra | Owner chính thức của Component mới. | Giá trị được template chuyển từ parameter vào skeleton. |

Ví dụ, Platform Engineering có thể duy trì template tạo Spring Boot service. Khi chạy template, nhóm Payments chọn group:default/team-payments làm owner cho service mới. Template vẫn thuộc Platform Engineering; Component được tạo thuộc Team Payments.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: spring-boot-service
  title: Spring Boot Service
  description: Tạo service Spring Boot theo chuẩn nền tảng.
spec:
  owner: group:default/platform-engineering
  type: service
```

Trong form, người dùng chọn owner của Component:

```yaml
parameters:
  - title: Thông tin service
    required:
      - componentOwner
    properties:
      componentOwner:
        title: Nhóm sở hữu service
        type: string
        description: Chọn nhóm sẽ chịu trách nhiệm vận hành service mới.
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group
```

Giá trị componentOwner cần được chuyển vào file catalog-info.yaml của Component mới. Không thay spec.owner của Template theo lựa chọn này; nếu làm vậy, template sẽ thay đổi owner theo từng lần chạy và thông tin trách nhiệm duy trì template trở nên sai lệch.

### 2.3. Cách chọn owner phù hợp

- Chọn một Group có khả năng duy trì skeleton, action, dependency và chính sách bảo mật của template.
- Đảm bảo Group tồn tại trong Catalog và có entity reference ổn định.
- Chọn nhóm có quyền review thay đổi trong repository chứa template.
- Ghi rõ kênh liên hệ hoặc liên kết tài liệu hỗ trợ trong metadata.links nếu tổ chức có quy ước đó.
- Khi chuyển quyền sở hữu, cập nhật spec.owner trong template và review thay đổi như một thay đổi quản trị.

spec.owner là metadata ownership để hiển thị trách nhiệm trong Catalog. Bản thân trường này không cấp quyền chạy template, không phân quyền repository và không thay thế Permission Framework.

## 3. Khai báo type của template

### 3.1. spec.type mô tả loại Component được tạo

spec.type là trường bắt buộc của Template. Nó mô tả loại Component mà template tạo ra, ví dụ service, website, library hoặc job.

```yaml
spec:
  type: service
```

Backstage dùng type để lọc và nhóm các template trên giao diện. Giá trị này nên khớp với spec.type trong Component descriptor được sinh ra. Nhờ vậy, khi người dùng chọn template service, Component tạo ra cũng được phân loại là service trong Catalog.

Ví dụ template tạo website:

```yaml
spec:
  type: website
```

Và Component sinh ra:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: customer-portal
spec:
  type: website
  lifecycle: production
  owner: group:default/team-web
```

### 3.2. Type không phải kind, tag hay tên action

| Trường | Chức năng | Ví dụ |
| --- | --- | --- |
| kind: Template | Xác định entity này là một template. | Template |
| spec.type | Phân loại loại Component được tạo. | service, website, library |
| metadata.tags | Từ khóa tìm kiếm và nhóm template. | java, spring-boot, kubernetes |
| steps[].action | Action backend được thực thi. | fetch:template, publish:github |

Không đặt kind: service cho Template. Không dùng spec.type để ghi công nghệ như spring-boot nếu tổ chức muốn type đại diện cho loại Component; công nghệ phù hợp hơn với metadata.tags.

### 3.3. Xây dựng taxonomy type nhất quán

Software Catalog chấp nhận giá trị type dưới dạng chuỗi. Tổ chức cần thống nhất taxonomy để người dùng có thể lọc và so sánh template.

Ví dụ taxonomy đơn giản cho DEVOPS_BACKSTAGE:

| Type | Mục đích | Template ví dụ |
| --- | --- | --- |
| service | Backend service hoặc API service. | Spring Boot Service, Node.js Service |
| website | Website hoặc frontend application. | React Website, Documentation Portal |
| library | Thư viện dùng lại giữa các ứng dụng. | Java Library, TypeScript Package |
| job | Worker, scheduled job hoặc batch process. | Kubernetes CronJob |

Đây là taxonomy gợi ý cho tổ chức, không phải danh sách enum bắt buộc của Backstage. Nên duy trì số lượng type vừa đủ và dùng tags để mô tả framework, runtime, cloud hoặc nền tảng triển khai.

## 4. Viết title, description và tags

### 4.1. metadata.title — tên hiển thị

metadata.title là tên thân thiện hiển thị trên giao diện. Tên nên cho người dùng biết họ sẽ tạo ra loại tài nguyên nào.

```yaml
metadata:
  name: spring-boot-service
  title: Spring Boot Service
```

metadata.name là định danh kỹ thuật ổn định của entity; metadata.title là nhãn hiển thị có thể viết hoa, có dấu cách và dễ đọc. Không dùng một title chung chung như Default Template nếu portal có nhiều template.

### 4.2. metadata.description — mô tả ngắn về giá trị và phạm vi

Description giúp người dùng quyết định template có phù hợp với nhu cầu hay không. Một mô tả hữu ích nên trả lời:

1. Template tạo ra sản phẩm gì?
2. Nó áp dụng cho trường hợp nào?
3. Những chuẩn nền tảng nào được tích hợp sẵn?

Ví dụ:

```yaml
metadata:
  description: >
    Tạo backend service Spring Boot với cấu trúc Gradle chuẩn,
    health endpoint, Dockerfile, CI pipeline và catalog-info.yaml.
```

Tránh description quá ngắn như Create service, vì nó không cho biết ngôn ngữ, runtime hoặc nội dung scaffold. Cũng không nên đưa toàn bộ tài liệu vận hành vào metadata description; hãy dùng mô tả ngắn để người dùng chọn đúng template và đặt hướng dẫn chi tiết trong các bước nhập liệu hoặc tài liệu liên kết.

### 4.3. metadata.tags — giúp tìm kiếm và lọc

Tags là danh sách chuỗi gắn với template. Frontend có thể hiển thị và dùng chúng để tìm kiếm/nhóm template.

```yaml
metadata:
  tags:
    - java
    - spring-boot
    - gradle
    - kubernetes
```

Chọn tags theo công nghệ, môi trường hoặc mục đích sử dụng. Không lặp lại title dưới nhiều biến thể không cần thiết. Tổ chức nên dùng cách viết thống nhất, ví dụ spring-boot thay vì nơi dùng SpringBoot, nơi khác dùng springboot.

### 4.4. Annotation bổ sung thông tin

Template có thể có annotation phục vụ tích hợp hoặc hiển thị. Ví dụ backstage.io/time-saved dùng ISO 8601 duration để ước tính thời gian tiết kiệm khi dùng template:

```yaml
metadata:
  annotations:
    backstage.io/time-saved: PT4H
```

PT4H biểu thị khoảng bốn giờ. Đây là số liệu ước tính cần có cơ sở thực tế; không đặt tùy tiện để làm template hấp dẫn hơn. Annotation không thay thế description, owner hoặc type.

## 5. Viết hướng dẫn sử dụng trong biểu mẫu

### 5.1. Hướng dẫn ở cấp bước nhập liệu

spec.parameters là JSON Schema mô tả các trường mà người dùng nhập trong Scaffolder wizard. Mỗi phần tử trong danh sách có thể là một bước riêng với:

- title: tiêu đề bước.
- description: hướng dẫn chung cho bước.
- required: danh sách trường bắt buộc.
- properties: các trường nhập liệu và mô tả chi tiết.

Ví dụ:

```yaml
parameters:
  - title: Thông tin service
    description: >
      Khai báo tên, mục đích và nhóm chịu trách nhiệm cho service.
      Dùng tên ngắn, chữ thường và dấu gạch ngang.
    required:
      - name
      - componentOwner
    properties:
      name:
        title: Tên service
        type: string
        description: >
          Tên duy nhất của service, ví dụ payment-api.
      componentOwner:
        title: Nhóm sở hữu
        type: string
        description: Chọn Group chịu trách nhiệm vận hành service.
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group
```

Trong wizard, title và description ở cấp step giúp người dùng hiểu mục tiêu của bước. Description của từng property giải thích chính xác dữ liệu cần nhập, định dạng và ví dụ hợp lệ.

### 5.2. Hướng dẫn ở cấp trường dữ liệu

Mỗi property có thể khai báo:

- title: nhãn trường hiển thị.
- type: kiểu dữ liệu như string, boolean, number, array hoặc object.
- description: cách nhập và ý nghĩa của giá trị.
- default: giá trị gợi ý nếu phù hợp.
- enum, pattern, minLength, maxLength: ràng buộc dữ liệu.
- ui:field và ui:options: custom field và tùy chọn giao diện.

Ví dụ trường repository URL:

```yaml
repoUrl:
  title: GitHub repository
  type: string
  description: >
    Chọn organization/project và tên repository mới.
    Repository sẽ được tạo trên GitHub.
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
```

RepoUrlPicker cung cấp giao diện chọn host, organization/project và repository. allowedHosts giới hạn host được chọn. Nếu template cần repository trên GitLab hoặc Bitbucket, cấu hình host theo SCM integration mà backend hỗ trợ.

### 5.3. Dùng nhiều bước để giảm tải nhận thức

Khi template cần nhiều dữ liệu, không nên gom tất cả vào một biểu mẫu dài. Chia thành các bước theo trình tự người dùng ra quyết định:

1. Thông tin cơ bản: tên, mô tả, owner.
2. Repository: SCM host, organization, repository name.
3. Runtime/deployment: Java version, region, namespace hoặc môi trường.

Ví dụ:

```yaml
parameters:
  - title: Thông tin service
    description: Đặt tên và chọn nhóm sở hữu service.
    required: [name, componentOwner]
    properties:
      name:
        type: string
        title: Tên service
        description: Ví dụ orders-api.
      componentOwner:
        type: string
        title: Owner của service
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group

  - title: Repository
    description: Chọn nơi lưu source code và tên repository.
    required: [repoUrl]
    properties:
      repoUrl:
        type: string
        title: Repository URL
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts: [github.com]

  - title: Runtime
    description: Chọn phiên bản Java được nền tảng hỗ trợ.
    required: [javaVersion]
    properties:
      javaVersion:
        type: string
        title: Java version
        enum: ['17', '21']
        default: '21'
```

Các step được hiển thị tuần tự trên giao diện. Với biểu mẫu có điều kiện, có thể dùng when để hiển thị bước phụ thuộc vào giá trị người dùng đã chọn ở bước trước; chỉ nên dùng khi có nhiều nhánh cấu hình thực sự khác nhau.

### 5.4. Viết hướng dẫn có thể hành động

Description tốt nói rõ người dùng cần làm gì và kết quả được dùng ở đâu.

| Mô tả yếu | Mô tả rõ hơn |
| --- | --- |
| Enter name | Nhập tên service duy nhất, dùng chữ thường và dấu gạch ngang, ví dụ orders-api. |
| Choose owner | Chọn Group sẽ chịu trách nhiệm xử lý cảnh báo và vận hành service. |
| Repository | Chọn GitHub organization và tên repository mới sẽ được tạo. |
| Java version | Chọn phiên bản Java được nhóm nền tảng hỗ trợ; mặc định là Java 21. |

Hướng dẫn cần phù hợp với validation. Nếu field có pattern, enum hoặc minLength, mô tả nên giải thích ràng buộc đó để người dùng không phải đoán lý do biểu mẫu từ chối giá trị.

## 6. Ví dụ hoàn chỉnh: template tạo Spring Boot service

Ví dụ sau kết hợp owner, type, metadata description, tags và hướng dẫn nhập liệu. Template lấy skeleton từ thư mục skeleton, publish repository lên GitHub và đăng ký Component vào Catalog.

### 6.1. File template.yaml

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: spring-boot-service
  title: Spring Boot Service
  description: >
    Tạo backend service Spring Boot với cấu trúc Gradle chuẩn,
    Dockerfile, CI pipeline và metadata cho Software Catalog.
  tags:
    - java
    - spring-boot
    - gradle
    - service
  annotations:
    backstage.io/time-saved: PT4H

spec:
  owner: group:default/platform-engineering
  type: service

  parameters:
    - title: Thông tin service
      description: >
        Đặt tên service và chọn nhóm chịu trách nhiệm vận hành.
        Tên cần duy nhất trong organization.
      required:
        - name
        - componentDescription
        - componentOwner
      properties:
        name:
          title: Tên service
          type: string
          description: >
            Dùng chữ thường và dấu gạch ngang, ví dụ orders-api.
          minLength: 3
          maxLength: 40
          pattern: '^[a-z][a-z0-9-]+$'
        componentDescription:
          title: Mô tả service
          type: string
          description: Mô tả ngắn chức năng nghiệp vụ của service.
          minLength: 10
        componentOwner:
          title: Nhóm sở hữu service
          type: string
          description: >
            Chọn Group chịu trách nhiệm vận hành, cảnh báo và bảo trì service.
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group

    - title: Repository
      description: >
        Chọn GitHub organization và tên repository sẽ được tạo.
        Kiểm tra bạn có quyền tạo repository trong organization đó.
      required:
        - repoUrl
      properties:
        repoUrl:
          title: GitHub repository
          type: string
          description: Chọn organization/project và repository name.
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com

    - title: Runtime
      description: Chọn runtime nền tảng hỗ trợ cho service mới.
      required:
        - javaVersion
      properties:
        javaVersion:
          title: Java version
          type: string
          enum:
            - '17'
            - '21'
          default: '21'
          description: Java 21 được khuyến nghị cho service mới.

  steps:
    - id: fetchBase
      name: Tạo source code từ skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          description: ${{ parameters.componentDescription }}
          owner: ${{ parameters.componentOwner }}
          javaVersion: ${{ parameters.javaVersion }}

    - id: publish
      name: Tạo GitHub repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.componentDescription }}
        defaultBranch: main

    - id: register
      name: Đăng ký Component vào Catalog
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
```

Trong ví dụ, spec.owner là platform-engineering, nhóm duy trì template. componentOwner là parameter do người dùng chọn và được chuyển vào skeleton để làm owner của Component. spec.type: service cho biết template tạo backend service.

metadata.description mô tả kết quả tổng quát để người dùng chọn template. Description ở từng step và property hướng dẫn người dùng cách nhập dữ liệu cụ thể.

### 6.2. File skeleton/catalog-info.yaml

Thư mục skeleton chứa các file sẽ được sao chép và render. Ví dụ descriptor Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
  tags:
    - java
    - spring-boot
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
```

Điểm cần kiểm tra:

- spec.type của Component là service, khớp với spec.type của Template.
- spec.owner của Component nhận giá trị từ parameter componentOwner.
- metadata.name và metadata.description nhận các giá trị người dùng nhập.
- Template action fetch:template truyền parameter vào values, vì vậy skeleton dùng values.*.

Trong template.yaml, các expression đọc dữ liệu form dùng parameters.*; trong file skeleton đã render, dữ liệu được truyền vào fetch:template được truy cập qua values.*.

### 6.3. Cấu trúc thư mục

```text
spring-boot-service/
├── template.yaml
└── skeleton/
    ├── catalog-info.yaml
    ├── build.gradle
    ├── Dockerfile
    ├── README.md
    └── src/
        └── main/
            └── java/
```

Đặt template.yaml cùng cấp với thư mục skeleton giúp action fetch:template tham chiếu ./skeleton theo vị trí của template. Khi thay đổi cấu trúc, cần kiểm tra lại URL và file được copy.

## 7. Đưa template vào Software Catalog

Sau khi viết template, cần đưa nó vào Catalog để xuất hiện trong trang Create. Có thể đăng ký Location trỏ tới file template.yaml, hoặc dùng discovery/provider phù hợp với repository chứa template.

Ví dụ cấu hình Location tĩnh:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-templates/blob/main/spring-boot-service/template.yaml
```

Backend cần có các module Scaffolder/Catalog phù hợp và action mà template gọi phải được đăng ký. Template có publish:github hoặc catalog:register sẽ không chạy thành công nếu backend thiếu action tương ứng hoặc credential SCM chưa được cấu hình.

Sau khi Catalog ingest thành công:

1. Mở trang /create.
2. Tìm Spring Boot Service.
3. Kiểm tra title, description, tags, owner và type.
4. Chọn template để mở wizard.
5. Đọc mô tả từng bước và nhập dữ liệu.
6. Kiểm tra trang Review trước khi tạo.
7. Theo dõi trạng thái task và mở output links khi hoàn tất.

## 8. Kiểm thử chất lượng metadata và hướng dẫn

### 8.1. Kiểm tra thông tin hiển thị

Hãy thử trả lời các câu hỏi sau chỉ bằng thông tin trên card template:

- Template tạo ra loại phần mềm gì?
- Ngôn ngữ/framework nào được sử dụng?
- Nhóm nào chịu trách nhiệm duy trì template?
- Template phù hợp với website, service hay library?
- Có cần một template khác cho trường hợp sử dụng khác không?

Nếu người dùng phải mở repository hoặc hỏi nhóm nền tảng mới trả lời được các câu hỏi cơ bản này, metadata còn thiếu.

### 8.2. Kiểm tra hướng dẫn trong wizard

- Mỗi bước có title thể hiện mục đích.
- Mỗi bước có description giải thích người dùng sắp cung cấp thông tin gì.
- Mỗi field có title và description dễ hiểu.
- Các field bắt buộc có trong required.
- Giá trị mặc định chỉ được đặt khi thực sự an toàn và phù hợp.
- Field có validation thì mô tả nêu định dạng hợp lệ.
- Owner picker chỉ lọc đúng loại entity mong muốn.
- Repository picker chỉ cho phép SCM host được hỗ trợ.
- Không yêu cầu người dùng nhập secret vào field thường.

### 8.3. Dùng Template Editor và dry-run

Backstage cung cấp Template Editor tại route mặc định /create/edit. Công cụ này cho phép nạp thư mục template local, chỉnh form, xem trước các field và chạy thử ở chế độ dry-run.

Dry-run giúp kiểm tra kết quả file sau khi render và log các action. Dùng nó để phát hiện:

- Parameter không được truyền vào fetch:template.
- Sai tên biến giữa parameters, values và skeleton.
- Field required bị thiếu hoặc schema không hợp lệ.
- File sinh ra có owner/type sai.
- Action nhận input không đúng định dạng.

Dry-run không thay thế kiểm thử tích hợp thật với SCM, credential và Catalog. Sau khi dry-run đạt yêu cầu, nên thử trên organization/repository sandbox trước khi công bố template cho toàn tổ chức.

## 9. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Template không xuất hiện trong /create | Template chưa được Catalog ingest hoặc YAML sai schema. | Kiểm tra Location/provider, backend log và API version của Template. |
| Owner không hiển thị đúng | spec.owner trỏ tới Group/User không tồn tại hoặc entity reference sai namespace. | Kiểm tra owner entity trong Catalog và dùng full entity reference. |
| Người dùng nghĩ Platform Engineering sở hữu service mới | Nhầm spec.owner của Template với owner parameter của Component. | Đổi tên field thành componentOwner, mô tả rõ và truyền nó vào Component descriptor. |
| Template bị lọc vào nhóm không phù hợp | spec.type không thống nhất với Component type hoặc taxonomy của tổ chức. | Chuẩn hóa type và giữ giá trị khớp với Component được sinh ra. |
| Card template không giải thích được kết quả | metadata.description quá chung chung. | Mô tả loại sản phẩm, framework và chuẩn được tạo sẵn. |
| Người dùng không hiểu cần nhập gì | Thiếu description ở parameter step hoặc property. | Viết hướng dẫn cụ thể, ví dụ giá trị và ràng buộc hợp lệ. |
| OwnerPicker hiển thị quá nhiều entity | catalogFilter chưa giới hạn kind hoặc namespace phù hợp. | Cấu hình filter Group/User đúng với chính sách ownership. |
| Repository picker không hoạt động | Host không nằm trong allowedHosts hoặc SCM integration chưa cấu hình. | Kiểm tra host, integration và credential. |
| File sinh ra còn nguyên placeholder | Dùng parameters.* trong skeleton thay vì values.*, hoặc không truyền giá trị vào fetch action. | So sánh tên parameter, values map và expression trong skeleton. |
| Component có owner/type khác thông tin đã chọn | Skeleton không dùng đúng parameter hoặc spec.type bị hard-code sai. | Kiểm tra catalog-info.yaml được render trước bước register. |
| Publish action lỗi | Backend thiếu action, thiếu credential hoặc caller không có quyền tạo repository. | Kiểm tra action registration, SCM integration và quyền tài khoản. |
| Register action lỗi | Repository chưa được publish hoặc repoContentsUrl/catalog path không đúng. | Kiểm tra output publish step và vị trí catalog-info.yaml. |

## 10. Bài thực hành: chuẩn hóa template của DEVOPS_BACKSTAGE

### Đề bài

Nhóm Platform Engineering đang duy trì ba template: Spring Boot Service, React Website và Java Library. Các template hiện có title chung chung, không ghi rõ owner và phần hướng dẫn biểu mẫu còn thiếu.

Hãy chuẩn hóa metadata và cách hướng dẫn sử dụng cho cả ba template theo nguyên tắc:

1. spec.owner trỏ tới Group duy trì template.
2. spec.type phản ánh đúng loại Component được tạo.
3. metadata.description nói rõ kết quả scaffold và phạm vi sử dụng.
4. metadata.tags chứa công nghệ và mục đích tìm kiếm.
5. Các bước và field trong spec.parameters có mô tả đủ để người mới sử dụng.
6. Owner của Component mới được người chạy template lựa chọn riêng.

### Bước 1. Xác định metadata cho từng template

| Template | spec.owner | spec.type | Tags gợi ý |
| --- | --- | --- | --- |
| Spring Boot Service | group:default/platform-engineering | service | java, spring-boot, gradle |
| React Website | group:default/platform-engineering | website | react, typescript, frontend |
| Java Library | group:default/platform-engineering | library | java, gradle, library |

### Bước 2. Viết description

Ví dụ cho ba template:

- **Spring Boot Service:** Tạo backend service Spring Boot với cấu trúc Gradle, health endpoint, Dockerfile và CI pipeline chuẩn.
- **React Website:** Tạo frontend React/TypeScript với cấu hình lint, test, build và triển khai static hosting.
- **Java Library:** Tạo Java library với Gradle, unit test, quy tắc versioning và pipeline publish package.

### Bước 3. Viết hướng dẫn cho parameter

Với mỗi template, tối thiểu phải có:

- Bước thông tin cơ bản, mô tả quy tắc đặt tên và cách chọn Component owner.
- Bước repository, mô tả SCM host và quyền tạo repository.
- Bước cấu hình riêng cho runtime/framework, giải thích các lựa chọn và giá trị mặc định.

### Bước 4. Đồng bộ owner và type vào Component

Kiểm tra skeleton của mỗi template để bảo đảm:

- spec.type của Component khớp với spec.type của Template.
- spec.owner của Component nhận giá trị do người dùng chọn.
- metadata.name và metadata.description được render đúng.
- Không dùng owner của Template để gán mặc định cho mọi Component nếu chưa có quyết định ownership rõ ràng.

### Bước 5. Kiểm thử trên Template Editor

Nạp từng template vào /create/edit, kiểm tra form, chạy dry-run và đọc file output. Sau đó thử publish vào repository sandbox và xác nhận Component xuất hiện trong Catalog với owner/type đúng.

### Tiêu chí hoàn thành

- [ ] Template có metadata.name ổn định và metadata.title dễ hiểu.
- [ ] spec.owner trỏ tới đúng Group/User chịu trách nhiệm duy trì template.
- [ ] spec.type được thống nhất với loại Component được tạo.
- [ ] Description mô tả rõ kết quả và trường hợp sử dụng.
- [ ] Tags giúp người dùng tìm kiếm theo công nghệ/mục đích.
- [ ] Các parameter step và field có hướng dẫn cụ thể.
- [ ] Owner của template và owner của Component được phân biệt.
- [ ] Dry-run tạo đúng file và expression được render đầy đủ.

### Câu hỏi tự kiểm tra

**1. spec.owner của Template đại diện cho ai?**

Đó là Group/User chịu trách nhiệm cuối cùng về việc phát triển, duy trì và hỗ trợ template.

**2. spec.owner của Template có phải owner của Component được tạo không?**

Không. Owner của Component nên là parameter do người dùng chọn và được ghi vào catalog-info.yaml của Component.

**3. spec.type của Template dùng để làm gì?**

Nó phân loại loại Component mà template tạo ra, hỗ trợ lọc template và nên khớp với Component spec.type.

**4. metadata.description có thay thế hướng dẫn trong form không?**

Không. Description ở metadata tóm tắt template để người dùng chọn. Hướng dẫn nhập liệu nên đặt trong description của từng parameter step và property.

**5. Vì sao skeleton dùng values.name thay vì parameters.name?**

Form values được truyền vào action fetch:template qua thuộc tính values. File skeleton được render trong context đó, còn parameters được dùng trong chính template.yaml.

**6. spec.owner có tự cấp quyền chỉnh sửa hoặc chạy template không?**

Không. Nó mô tả ownership trong Catalog. Quyền truy cập và chạy task cần được quản lý bằng authentication, authorization và permission policy phù hợp.

## Tài liệu tham khảo

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): metadata, parameters, steps, form descriptions, owner picker, template editor và presentation.
- [Backstage — Adding your own Templates](https://backstage.io/docs/features/software-templates/adding-templates/): lưu template, đăng ký vào Catalog và sử dụng giao diện Create.
- [Backstage — Descriptor Format: Kind Template](https://backstage.io/docs/features/software-catalog/descriptor-format/): spec.owner, spec.type, tags và ý nghĩa owner của template.
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/): trải nghiệm chọn template, nhập form, review, chạy task và xem kết quả.

## Kết luận

Một Software Template dễ sử dụng cần có metadata rõ ràng và biểu mẫu hướng dẫn tốt. spec.owner cho biết nhóm chịu trách nhiệm duy trì template; spec.type phân loại Component mà template tạo ra; metadata.title, description và tags giúp lập trình viên chọn đúng công cụ. Các mô tả ở spec.parameters hướng dẫn người dùng cung cấp dữ liệu chính xác. Với DEVOPS_BACKSTAGE, việc tách owner của template khỏi owner của Component mới và giữ type đồng nhất giữa Template với Component giúp quy trình tự phục vụ dễ hiểu, có trách nhiệm và nhất quán trong Software Catalog.
