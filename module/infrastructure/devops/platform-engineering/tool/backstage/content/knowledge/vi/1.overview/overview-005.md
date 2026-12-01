# Quan hệ giữa Software Catalog, Software Templates, TechDocs và plugins trong Backstage

## 1. Bức tranh tổng thể

Backstage là nền tảng để xây dựng **cổng thông tin dành cho lập trình viên** (internal developer portal). Trong module `DEVOPS_BACKSTAGE`, mục tiêu là kết hợp thông tin về phần mềm, quyền sở hữu, thao tác tạo dự án, tài liệu kỹ thuật và công cụ DevOps vào một trải nghiệm tự phục vụ. Bốn khái niệm thường xuất hiện cùng nhau nhưng đảm nhận các trách nhiệm khác nhau:

| Thành phần | Câu hỏi chính được giải quyết | Dữ liệu hoặc kết quả tiêu biểu |
| --- | --- | --- |
| **Software Catalog** | “Chúng ta đang có phần mềm nào và ai chịu trách nhiệm?” | Entity `Component`, `API`, `System`, `Resource`, `Group`; metadata, quan hệ và liên kết |
| **Software Templates / Scaffolder** | “Tạo một dịch vụ mới theo tiêu chuẩn tổ chức như thế nào?” | Biểu mẫu, các bước khởi tạo mã nguồn, tạo repository và đăng ký entity |
| **TechDocs** | “Tìm và đọc hướng dẫn kỹ thuật của dịch vụ ở đâu?” | Tài liệu Markdown được dựng thành website và gắn với entity |
| **Plugins** | “Mở rộng portal để tương tác với hệ thống nào?” | Trang, tab, thẻ thông tin, API và tích hợp như CI/CD, Kubernetes, quan sát hệ thống |

**Ý quan trọng:** Catalog mô tả và liên kết đối tượng; Templates tạo đối tượng và tài nguyên ban đầu; TechDocs hiển thị tri thức gắn với đối tượng; plugins là cơ chế mở rộng và kết nối các khả năng này. Về mặt kiến trúc, bản thân Catalog, Scaffolder và TechDocs cũng được triển khai bằng những plugin Backstage.

Một ví dụ xuyên suốt: nhóm `payments-team` tạo dịch vụ `payment-api` từ Software Template. Scaffolder sinh repository có `catalog-info.yaml`, `mkdocs.yml` và `docs/index.md`; một bước workflow đăng ký dịch vụ vào Catalog. Sau đó, trang entity của `payment-api` hiển thị đội sở hữu, quan hệ API, đường dẫn tài liệu TechDocs và các tab do plugin CI/CD hoặc Kubernetes cung cấp khi đã tích hợp.

## 2. Quan hệ kiến trúc và luồng dữ liệu

```mermaid
flowchart LR
    U["Lập trình viên"] --> T["Software Templates / Scaffolder"]
    T -->|"Sinh mã và publish"| R[("Repository Git")]
    T -->|"catalog:register"| C["Software Catalog"]
    R -->|"catalog-info.yaml: nguồn metadata"| C
    R -->|"Markdown + mkdocs.yml"| B["TechDocs build / CI"]
    B -->|"Xuất tài liệu tĩnh"| S[("Storage tài liệu")]
    C --> E["Trang Catalog Entity"]
    E -->|"Entity ref và techdocs-ref"| D["TechDocs Reader"]
    S --> D
    E --> P["Plugin bổ sung: CI/CD, Kubernetes, Monitoring"]
    P --> X["API công cụ DevOps bên ngoài"]
```

Sơ đồ thể hiện **luồng điển hình có cấu hình đầy đủ**, không phải hành vi tự động mặc định của mọi Backstage. Ví dụ, bước `catalog:register` chỉ xảy ra nếu template định nghĩa bước đó; việc build và publish TechDocs cần được cấu hình; một plugin Kubernetes không thể hiện dữ liệu hữu ích nếu chưa kết nối cluster và ánh xạ entity phù hợp.

Có hai hướng sử dụng cần phân biệt:

1. **Tạo mới (write path):** người dùng mở `/create` → chạy Template → Scaffolder tạo repository → đăng ký metadata vào Catalog → hệ thống build tài liệu → các plugin bổ sung truy xuất dữ liệu liên quan.
2. **Khám phá và vận hành (read path):** người dùng tìm entity trong Catalog → xem đội sở hữu, các thành phần phụ thuộc → mở TechDocs hoặc tab plugin để đọc tài liệu, xem pipeline, triển khai và tình trạng vận hành.

Catalog là **điểm neo nhận dạng** cho nhiều màn hình, thông qua entity reference như `component:default/payment-api`. Repository Git giữ mã nguồn và thường giữ các khai báo metadata, còn CI/CD, Kubernetes, Git và hệ thống monitoring tiếp tục là nguồn dữ liệu vận hành riêng.

## 3. Software Catalog: điểm nối giữa metadata và các tính năng

### 3.1. Entity là gì?

Backstage biểu diễn một đối tượng bằng **entity descriptor**, thường viết trong `catalog-info.yaml`. Các trường gốc tiêu biểu gồm:

- `apiVersion`, `kind`: xác định kiểu entity; ví dụ `kind: Component` cho một dịch vụ.
- `metadata.name`, `metadata.namespace`: định danh đối tượng; namespace thường ngầm định là `default`.
- `metadata.description`, `metadata.tags`, `metadata.links` và `metadata.annotations`: thông tin hỗ trợ hiển thị hoặc tích hợp.
- `spec`: dữ liệu theo từng `kind`, chẳng hạn `type`, `lifecycle`, `owner`, `system`, `providesApis`, `dependsOn`.

Ví dụ `catalog-info.yaml` của một dịch vụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: API xử lý thanh toán của hệ thống thương mại
  annotations:
    backstage.io/techdocs-ref: dir:.
  tags:
    - java
    - spring-boot
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: commerce
  providesApis:
    - api:default/payment-public-api
```

Các tham chiếu `group:default/payments-team`, `system:default/commerce` và `api:default/payment-public-api` là quan hệ đến entity tương ứng; nhóm, hệ thống và API cần được khai báo và đăng ký để người dùng điều hướng được đầy đủ. `spec.owner` ghi nhận **đội chịu trách nhiệm** và hỗ trợ quan hệ `ownedBy/ownerOf`; riêng trường này không tự cấp quyền truy cập cho nhóm trong GitHub, Kubernetes hay Backstage.

### 3.2. Catalog lấy thông tin từ đâu?

Catalog có thể đọc entity descriptor từ các **Location** được đăng ký, bộ cung cấp dữ liệu (entity providers), hoặc các luồng đăng ký do plugin thực hiện. Hệ thống xử lý, chuẩn hóa và lưu các entity cùng quan hệ để phục vụ tìm kiếm, lọc, hiển thị.

**Catalog không phải bản sao runtime của hạ tầng.** Metadata như tên dịch vụ, owner hay hệ thống liên quan có thể ở Catalog; trạng thái pod, lần deploy gần nhất hoặc kết quả pipeline thường được plugin lấy từ hệ thống tương ứng. Vì vậy, có tên dịch vụ trong Catalog không đồng nghĩa rằng plugin CI/CD, Kubernetes hoặc TechDocs đã sẵn sàng.

### 3.3. Quan hệ và nhận dạng dùng chung

Entity có thể liên hệ với entity khác thông qua `spec.system`, `spec.providesApis`, `spec.consumesApis`, `spec.dependsOn` hoặc `spec.owner`. Ví dụ, `payment-api` thuộc `commerce`, thuộc quyền sở hữu của `payments-team` và cung cấp `payment-public-api`. Trang Catalog có thể hiển thị các liên hệ này để người vận hành xác định thành phần phụ thuộc hoặc đầu mối hỗ trợ.

Các plugin sử dụng metadata và entity reference làm **ngữ cảnh điều hướng**. Chúng có thể đọc annotation, labels hoặc thông tin quan hệ để quyết định dữ liệu nào cần truy vấn. Điều này giúp một trang dịch vụ hợp nhất nhiều loại thông tin, dù chúng thuộc các nguồn khác nhau.

## 4. Software Templates: đưa tiêu chuẩn vào luồng tạo mới

### 4.1. Template cũng là một entity

Software Template được mô tả bằng `kind: Template` và thường dùng `apiVersion: scaffolder.backstage.io/v1beta3`. Một template có `metadata` để hiển thị trong trang Create, `spec.parameters` định nghĩa biểu mẫu, và `spec.steps` định nghĩa những **Scaffolder actions** cần chạy. Template được đăng ký vào Catalog để Scaffolder tìm và trình bày cho người dùng.

Quan hệ hai chiều ở đây là:

- **Catalog → Templates:** Catalog lưu entity `Template` để người dùng có thể tìm thấy quy trình tạo mới.
- **Templates → Catalog:** quy trình Scaffolder có thể gọi `catalog:register` sau khi tạo repository, nhờ đó kết quả trở thành entity có thể tra cứu trong Catalog.

Không nên nhầm **Template entity** (bản thiết kế tạo phần mềm) với **Component entity** (phần mềm đã được tạo hoặc được khai báo). Chúng có vòng đời và mục đích khác nhau.

### 4.2. Ví dụ template tạo dịch vụ kèm metadata và docs

File `template.yaml` dưới đây minh họa phần cốt lõi. Ví dụ giả sử tổ chức đã cấu hình tích hợp GitHub, quyền publish, plugin Scaffolder và một thư mục `./skeleton` có mã nguồn mẫu.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: spring-service-with-docs
  title: Tạo Spring Boot service kèm TechDocs
  description: Tạo repository, khai báo Catalog và chuẩn bị docs
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Thông tin dịch vụ
      required:
        - name
        - repoUrl
      properties:
        name:
          title: Tên dịch vụ
          type: string
          description: Dùng làm tên component trong Catalog
        repoUrl:
          title: Vị trí repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
  steps:
    - id: fetch
      name: Kết xuất skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
    - id: publish
      name: Tạo repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: Dịch vụ được tạo từ Backstage
        defaultBranch: main
    - id: register
      name: Đăng ký Component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Component trong Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

Trong thư mục skeleton, `catalog-info.yaml` có thể sử dụng giá trị template như `${{ values.name }}` cho `metadata.name`. Có thể chuẩn bị sẵn `mkdocs.yml`, `docs/index.md`, pipeline build/publish docs, tệp CI và các quy ước dự án khác. Đoạn ví dụ cố ý giữ ít input để làm rõ mối quan hệ; môi trường thực tế nên bổ sung lựa chọn owner từ Catalog, kiểm tra tên và chính sách repository.

Trình tự tác động:

1. Scaffolder nhận dữ liệu người dùng, thay biến trong skeleton.
2. Action `publish:github` đưa nội dung đã kết xuất lên repository.
3. Action `catalog:register` đăng ký đường dẫn `catalog-info.yaml` trong repository với Catalog.
4. Catalog nạp metadata; khi thành công, entity mới xuất hiện trong màn hình tìm kiếm và trang chi tiết.
5. Nếu skeleton có cấu hình TechDocs hợp lệ và quy trình dựng tài liệu hoạt động, liên kết Docs của entity sẽ dẫn đến nội dung đã publish.

**Giới hạn quan trọng:** Scaffolder là công cụ thực thi các bước được khai báo; nó không mặc định tạo repository, đăng ký entity, triển khai ứng dụng hay publish TechDocs nếu template không chỉ định hoặc môi trường chưa cung cấp các action/tích hợp phù hợp.

## 5. TechDocs: tài liệu gắn theo entity trong Catalog

TechDocs theo hướng **docs-as-code**: tài liệu Markdown được quản lý cùng mã nguồn, thường dùng MkDocs để sinh HTML tĩnh. Catalog cung cấp entity và annotation liên kết đến nguồn tài liệu; TechDocs cung cấp cơ chế build, lưu trữ và đọc nội dung.

Trong ví dụ `payment-api`, repository tối thiểu có thể tổ chức như sau:

```text
payment-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   └── index.md
└── src/
    └── ...
```

File `mkdocs.yml` minh họa:

```yaml
site_name: Payment API
nav:
  - Giới thiệu: index.md
plugins:
  - techdocs-core
```

Annotation trong `catalog-info.yaml`:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

Giá trị `dir:.` yêu cầu TechDocs xác định nguồn tài liệu ở thư mục cùng vị trí với descriptor. Cấu hình `mkdocs.yml` chỉ ra file Markdown và cấu trúc điều hướng. Khi mở tab Docs, TechDocs Reader dùng định danh entity để yêu cầu `techdocs-backend` cung cấp các tệp tài liệu tĩnh tương ứng.

Hai cách dựng tài liệu thường gặp:

| Cách dựng | Cơ chế | Phù hợp |
| --- | --- | --- |
| `techdocs.builder: local` | Backend của Backstage có thể build docs khi người dùng truy cập | Học tập, thử nghiệm, triển khai đơn giản |
| `techdocs.builder: external` | CI/CD của repository build và publish ra storage; Backend đọc kết quả | Mô hình được khuyến nghị cho production, dễ kiểm soát tài nguyên và độ ổn định |

Ở production, có thể lưu bản build trong S3, Google Cloud Storage hoặc Azure Blob Storage; giới hạn quyền ghi cho pipeline và quyền đọc cho TechDocs backend. Annotation chỉ **liên kết nguồn**; riêng nó không bảo đảm rằng docs được sinh, được publish hay người dùng đã được cấp quyền xem.

## 6. Plugins: lớp mở rộng kết nối Catalog, Templates và TechDocs

Backstage được ghép từ nhiều plugin. Nhìn từ người dùng cuối:

- **Catalog plugin** cung cấp màn hình khám phá và trang chi tiết entity; backend Catalog xử lý metadata.
- **Scaffolder plugin** cung cấp biểu mẫu Create, lịch sử tác vụ và chạy các action tạo tài nguyên.
- **TechDocs plugin** cung cấp trình đọc tài liệu; backend TechDocs phục vụ nội dung đã build.
- **Plugin DevOps khác** bổ sung dữ liệu hoặc thao tác liên quan như trạng thái build, deployment, giám sát và quản lý hạ tầng.

Plugin có thể là **frontend plugin** (trang, thành phần React, extension, API phía giao diện), **backend plugin/module** (API, logic kết nối dịch vụ, xử lý nền) hoặc phối hợp cả hai. Một module backend có thể bổ sung processor cho Catalog, action cho Scaffolder hoặc điểm mở rộng được hệ thống plugin hỗ trợ. Trên giao diện entity, plugin có thể gắn thêm tab/card theo điều kiện và cấu hình của ứng dụng.

Ví dụ, một plugin CI/CD có thể dùng liên kết repository hoặc annotation của `payment-api` để tìm pipeline tương ứng; plugin Kubernetes có thể dựa vào annotation, namespace và cấu hình cluster để hiển thị workloads. **Trang entity cung cấp ngữ cảnh**, còn mỗi plugin vẫn cần quyền truy cập, cấu hình, API và ánh xạ dữ liệu riêng.

Các phiên bản Backstage có cách cấu hình frontend và backend khác nhau. Frontend system mới dùng plugin và extension; backend system mới dùng backend plugin, module, service và extension point. Do đó, khi viết plugin, cần theo đúng API của phiên bản Backstage đang triển khai; không giả định rằng một ví dụ cấu hình plugin từ kiến trúc cũ áp dụng nguyên vẹn cho ứng dụng mới.

### Ranh giới trách nhiệm cần nhớ

| Nhu cầu | Thành phần nên chịu trách nhiệm | Không nên suy diễn |
| --- | --- | --- |
| Xác định ai sở hữu dịch vụ | `Component.spec.owner` và quan hệ Catalog | Owner tự động có quyền admin ở các hệ thống |
| Tạo repository đúng cấu trúc | Template + Scaffolder actions + Git integration | Mọi Template đều có thể publish |
| Đăng ký dịch vụ sau khi tạo | `catalog:register` hoặc cơ chế đăng ký Catalog khác | Repository mới luôn xuất hiện trong Catalog |
| Hiển thị hướng dẫn vận hành | Annotation Catalog + TechDocs build/storage/reader | Chỉ thêm annotation là Docs hiện đầy đủ |
| Xem pipeline và workload thực | Plugin tương ứng + API + thông tin ánh xạ | Catalog tự theo dõi trạng thái runtime |
| Kiểm soát truy cập portal, action và tài liệu | Auth, permissions, identity, cấu hình tích hợp và storage | `spec.owner` thay thế chính sách phân quyền |

## 7. Tình huống thực hành: một dịch vụ mới đi vào sử dụng

Giả sử công ty muốn các nhóm có thể tự tạo Spring Boot service theo chuẩn chung.

**Giai đoạn thiết lập của platform team:** chuẩn bị entity `Group` cho các đội; xây Template với skeleton có `catalog-info.yaml`, `mkdocs.yml` và hướng dẫn vận hành ban đầu; cài Catalog, Scaffolder, TechDocs cùng các plugin cần thiết; cấu hình tích hợp Git, action và quyền; chuẩn bị pipeline build/publish TechDocs. Nếu cần quan sát deployment, tích hợp thêm plugin Kubernetes/CI/CD và các annotation hoặc cấu hình liên kết.

**Giai đoạn lập trình viên tự phục vụ:** người dùng vào Create và nhập tên `payment-api`, repository, đội sở hữu; Scaffolder chạy các action, tạo mã nguồn và đăng ký Catalog. Nhóm bắt đầu bổ sung code, tài liệu, API entity và các quan hệ cần thiết. Catalog trở thành địa chỉ để người khác tìm ra dịch vụ và đội phụ trách; TechDocs cung cấp hướng dẫn sử dụng và runbook; các plugin vận hành hiển thị dữ liệu từ hệ thống thật.

**Giai đoạn thay đổi và bảo trì:** khi owner chuyển sang nhóm khác, sửa metadata nguồn và để Catalog đồng bộ. Khi tài liệu thay đổi, cập nhật Markdown và chạy lại pipeline docs. Khi công cụ CI/CD đổi, sửa hoặc thay plugin/tích hợp. Bốn phần liên quan nhau bằng định danh và cấu hình, nhưng mỗi phần có chu kỳ cập nhật riêng.

### Các lỗi thường gặp khi ghép nối

| Hiện tượng | Nơi nên kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| Template không thấy ở `/create` | Template entity, Location, trạng thái xử lý Catalog, quyền hiển thị | Đăng ký/refresh template, kiểm tra `kind` và plugin Scaffolder |
| Tạo repo thành công nhưng không thấy Component | Log task Scaffolder, action `catalog:register`, đường dẫn `catalog-info.yaml` | Kiểm tra output URL, lỗi xử lý entity và quyền truy cập repository |
| Component có nhưng không thấy Docs | Annotation `backstage.io/techdocs-ref`, `mkdocs.yml`, TechDocs plugin | Sửa nguồn docs, bảo đảm frontend TechDocs được tích hợp vào entity page |
| Có tab Docs nhưng lỗi tải trang | Job build/publish, storage, cấu hình `techdocs-backend` và quyền đọc | Chạy lại pipeline docs, kiểm tra đường dẫn và storage |
| Trang entity không có trạng thái CI/Kubernetes | Cấu hình plugin, credential, annotation/labels hoặc ánh xạ entity | Kết nối đúng hệ thống và đối tượng vận hành |
| Owner hiện đúng nhưng thao tác bị từ chối | Identity và Backstage permission policy hoặc quyền phía hệ thống đích | Kiểm tra quyền thực tế; không dùng owner metadata để suy quyền |

Các lỗi trên cần được chẩn đoán theo ranh giới thành phần. Ví dụ, khi Docs không mở được, việc sửa `spec.owner` sẽ không giải quyết lỗi build hoặc storage của TechDocs.

## 8. Thiết kế cổng thông tin Backstage có thể mở rộng

Để giữ trải nghiệm tự phục vụ nhất quán, platform team nên quy ước cách đặt tên entity, namespace, owner, lifecycle, annotation và cấu trúc skeleton; đưa các quy ước đó vào Template để những dịch vụ mới tự mang metadata chuẩn. Việc áp dụng quy ước vào Template chỉ kiểm soát tốt **luồng tạo mới**, nên những repository cũ vẫn cần cơ chế khai báo, nhập và cải thiện Catalog riêng.

Thiết lập kiểm soát truy cập cũng phải đi qua nhiều lớp: danh tính người dùng, Backstage permission framework, quyền API backend, quyền Git provider, credential dùng khi Scaffolder chạy action, khả năng truy cập cụm hạ tầng và nơi lưu TechDocs. Không gắn quyền runtime trực tiếp với `spec.owner` nếu chưa có chính sách và cơ chế xác thực/ủy quyền độc lập.

Có thể đánh giá portal theo những dấu hiệu đo lường được: tỷ lệ dịch vụ có `owner` hợp lệ, tỷ lệ entity có Docs truy cập được, tỷ lệ Template task hoàn tất, thời gian từ “Create” đến khi Component xuất hiện, và mức độ bao phủ các plugin vận hành. Đây là những thước đo riêng cho từng lớp, giúp tìm đúng điểm nghẽn thay vì coi portal là một màn hình duy nhất.

## 9. Bài tập kiểm chứng hiểu biết

Hãy phác thảo quy trình tạo `inventory-service` bằng Backstage, với yêu cầu repository có tài liệu vận hành, entity `Component` thuộc `inventory-team` và có trang xem pipeline.

1. Xác định những file phải có trong skeleton; nêu nơi khai báo owner và annotation TechDocs.
2. Chỉ ra action nào tạo repository, action nào đưa Component vào Catalog và bước nào build/publish Docs.
3. Phân biệt các dữ liệu Catalog lưu với dữ liệu plugin CI/CD cần gọi từ provider bên ngoài.
4. Giải thích điều gì xảy ra nếu `catalog:register` bị bỏ khỏi template hoặc `techdocs.builder: external` được bật nhưng pipeline chưa publish tài liệu.
5. Mô tả cách kiểm tra quyền của người dùng muốn tạo repository và truy cập tài liệu của dịch vụ.

**Tiêu chí đạt:** người học vẽ được luồng Template → Repository → Catalog → TechDocs/plugins, xác định được entity làm điểm nối, nêu rõ các bước cần cấu hình và giải thích vì sao quyền sở hữu trong metadata khác với quyền truy cập thực tế.

## Tài liệu tham khảo chính thức

- [Backstage: Software Catalog – Entity Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage: Well-known Relations between Catalog Entities](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage: Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage: Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage: TechDocs – Creating and Publishing](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage: TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage: Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Backstage: Backend System Architecture](https://backstage.io/docs/backend-system/architecture/index/)
