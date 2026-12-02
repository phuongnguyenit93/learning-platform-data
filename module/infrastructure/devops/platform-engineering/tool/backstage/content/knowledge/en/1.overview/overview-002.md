# Cổng thông tin lập trình viên nội bộ và trải nghiệm tự phục vụ

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao tổ chức cần **Internal Developer Portal** (cổng thông tin lập trình viên nội bộ) khi số lượng dịch vụ, nhóm và công cụ DevOps tăng lên.
2. Mô tả cách **Backstage** kết nối Software Catalog, metadata sở hữu, Software Templates, TechDocs và plugin để tạo hành trình tự phục vụ.
3. Phân biệt vai trò của portal, nền tảng kỹ thuật bên dưới và nhóm Platform Engineering; xác định đâu là thao tác tra cứu, đâu là thao tác cần quyền thực thi.
4. Thiết kế hành trình mẫu từ tìm kiếm dịch vụ, tạo service theo mẫu, xem tài liệu đến theo dõi vận hành, với các kiểm soát quyền và tiêu chí đánh giá rõ ràng.

Trong phạm vi mô-đun **DEVOPS_BACKSTAGE**, Backstage là framework nguồn mở dùng để xây dựng developer portal cho ứng dụng và nền tảng DevOps. Mục tiêu xuyên suốt là kết hợp **Software Catalog**, metadata về chủ sở hữu, **Software Templates**, **TechDocs**, phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn thành một trải nghiệm nhất quán.

## 1. Vấn đề mà developer portal giải quyết

Một tổ chức có vài ứng dụng thường có thể tìm repository, tài liệu và người phụ trách bằng cách hỏi trực tiếp đồng nghiệp. Khi hệ thống lớn dần thành hàng trăm service, API, pipeline, dashboard và môi trường, cách làm này tạo ra các vấn đề lặp lại:

- **Khó tìm thông tin:** lập trình viên không biết service nào đã tồn tại, repository nằm ở đâu, API nào có thể tái sử dụng.
- **Không rõ trách nhiệm:** sự cố xảy ra nhưng không rõ nhóm sở hữu hệ thống, kênh liên hệ hoặc người trực.
- **Quy trình tạo mới rời rạc:** muốn tạo service phải xin repository, chọn cấu trúc project, cấu hình CI/CD, bổ sung monitoring và nhờ người khác đăng ký hạ tầng.
- **Tài liệu phân tán:** hướng dẫn khởi chạy, sơ đồ kiến trúc, runbook và tiêu chuẩn triển khai nằm trên nhiều wiki, repository hoặc tin nhắn.
- **Gánh nặng hỗ trợ tăng:** nhóm nền tảng liên tục xử lý những yêu cầu giống nhau thay vì cải tiến khả năng dùng chung.

Ví dụ, một lập trình viên mới cần tạo API hóa đơn. Họ phải tự tìm mẫu Spring Boot đang dùng, hỏi cách đặt tên repository, liên hệ nhóm DevOps để có pipeline, tìm nơi đăng ký service và dò dashboard sau khi triển khai. Các bước này có thể đúng về kỹ thuật nhưng tạo nhiều điểm chờ, phụ thuộc vào kiến thức truyền miệng và dễ thiếu kiểm soát thống nhất.

Developer portal cung cấp **một điểm bắt đầu có cấu trúc**: tìm dịch vụ hiện có, xem owner và tài liệu, sử dụng mẫu tạo mới đã được phê duyệt, truy cập công cụ liên quan và theo dõi kết quả của chính thao tác mình thực hiện.

## 2. Portal, nền tảng nội bộ và Backstage liên hệ với nhau thế nào?

**Internal Developer Portal (IDP)** là giao diện và tập trải nghiệm giúp lập trình viên khám phá, thao tác, tìm hỗ trợ và sử dụng năng lực kỹ thuật đã được tổ chức cung cấp.

**Internal Developer Platform** là tập hợp những dịch vụ, API, quy trình tự động hóa và hạ tầng phục vụ việc xây dựng, triển khai, vận hành phần mềm. Hai khái niệm đều thường được viết tắt là *IDP*; khi trao đổi nên nói rõ **portal** hay **platform**.

**Backstage** cung cấp framework để xây portal: frontend, backend, hệ thống plugin và các tính năng nền tảng. Các hệ thống Git, CI/CD, cloud, Kubernetes, secret management và observability tiếp tục cung cấp chức năng thực thi chuyên môn; portal tích hợp chúng thành hành trình chung.

| Nhu cầu của lập trình viên | Năng lực Backstage phù hợp | Hệ thống hoặc nguồn dữ liệu liên quan |
| --- | --- | --- |
| “Ai sở hữu `invoice-api`? Mã nguồn ở đâu?” | Software Catalog và entity metadata | `catalog-info.yaml`, nhà cung cấp Git, nguồn tổ chức |
| “Tạo service mới theo chuẩn công ty” | Software Templates / Scaffolder | Git provider, repository mẫu, CI/CD, API provisioning |
| “Đọc hướng dẫn deploy và xử lý sự cố” | TechDocs và liên kết tài liệu | Markdown, MkDocs, kho lưu tài liệu đã build |
| “Pipeline, deployment, cảnh báo có ổn không?” | Plugin tích hợp DevOps | CI/CD, Kubernetes, monitoring, incident management |
| “Tôi được phép tạo hoặc sửa tài nguyên nào?” | Đăng nhập, danh tính, permission framework | Identity Provider (IdP), chính sách quyền, quyền của hệ thống đích |

Đặc điểm cốt lõi của portal hiệu quả là **giảm số quyết định lặp lại** mà mỗi nhóm ứng dụng phải tự giải. Nhóm Platform Engineering xây dựng những quy trình chuẩn có thể sử dụng lại, thường gọi là **golden paths**: đường đi được khuyến nghị để tạo, kiểm thử, triển khai và vận hành một loại phần mềm.

Golden path nên đủ hữu ích để nhóm sản phẩm chủ động lựa chọn. Các trường hợp khác chuẩn vẫn có thể tồn tại nếu có cơ chế phê duyệt và quản trị phù hợp.

## 3. Một trải nghiệm “tự phục vụ” có những bước nào?

**Self-service** nghĩa là người dùng có thể hoàn thành một tác vụ đã được chuẩn hóa thông qua giao diện hoặc API với quyền hạn phù hợp, nhận kết quả và biết cách xử lý khi tác vụ thất bại. Một nút bấm chỉ tạo ticket rồi chờ xử lý thủ công mới tự động hóa được phần gửi yêu cầu; năng lực tự phục vụ đầy đủ cần có hệ thống thực thi phía sau.

Một hành trình hữu ích thường gồm năm giai đoạn:

1. **Discover – khám phá:** tìm service, API, hướng dẫn hoặc template; xác định chủ sở hữu và trạng thái vòng đời.
2. **Choose – chọn đường đi:** xem mô tả, điều kiện đầu vào, tiêu chuẩn áp dụng và quyền cần có.
3. **Execute – thực thi:** gửi tham số vào workflow; hệ thống thực hiện các bước đã định nghĩa qua API hoặc pipeline.
4. **Observe – quan sát:** theo dõi trạng thái công việc, lỗi, lịch sử thực thi và liên kết đến tài nguyên được tạo.
5. **Operate – sử dụng và duy trì:** mở tài liệu, truy cập dashboard, cập nhật metadata, xử lý sự cố và cải tiến service.

Ví dụ, thao tác “Tạo Spring Boot service” nên tạo được repository theo cấu trúc chuẩn, đính kèm pipeline và tài liệu ban đầu, đăng ký Catalog, sau đó trả về liên kết đến repository và trang service. Tùy chính sách, việc cấp tài nguyên cloud có thể do bước riêng đảm nhiệm và cần được phê duyệt.

Những câu hỏi xác định mức độ tự phục vụ thực chất gồm: **ai được dùng**, **đầu vào được kiểm tra thế nào**, **hệ thống nào thực hiện**, **kết quả có thể truy vết ở đâu**, và **lỗi được khắc phục ra sao**.

## 4. Kiến trúc chức năng: Backstage kết nối các hệ thống

Sơ đồ sau mô tả các vai trò chính, không ràng buộc vào một cách triển khai hay nhà cung cấp cụ thể:

```mermaid
flowchart TB
    DEV["Lập trình viên / Nhóm sản phẩm"] --> UI["Backstage Frontend"]
    IDP["Identity Provider / SSO"] -. "Đăng nhập" .-> UI
    UI --> BACK["Backstage Backend và plugins"]
    POLICY["Permission policy"] -. "Quyết định quyền" .-> BACK

    BACK --> CAT["Software Catalog"]
    BACK --> SCAF["Software Templates / Scaffolder"]
    BACK --> DOCS["TechDocs"]
    BACK --> PLUG["Plugin DevOps"]

    GIT["Git repositories + metadata"] --> CAT
    SCAF --> GIT
    SCAF --> PIPE["CI/CD và API tạo tài nguyên"]
    PIPE --> CLOUD["Cloud / Kubernetes"]
    GIT --> BUILD["CI build tài liệu"]
    BUILD --> STORE["Kho tài liệu đã build"]
    STORE --> DOCS
    PLUG --> OPS["Monitoring / CI/CD / Incident tools"]
```

Trong kiến trúc này:

- **Frontend** là nơi tìm kiếm và thao tác. **Backend** xử lý dữ liệu và kết nối đến hệ thống ngoài bằng plugin hoặc dịch vụ tích hợp.
- **Catalog** tập hợp metadata về tài sản phần mềm và quan hệ giữa chúng. Metadata có thể được đọc từ file trong Git hoặc nguồn tích hợp khác.
- **Scaffolder** chạy các bước tạo tài nguyên như kết xuất project mẫu, xuất bản repository và đăng ký entity.
- **TechDocs** hiển thị tài liệu được viết cùng mã nguồn. Trong cấu hình triển khai được khuyến nghị, CI/CD build tài liệu và xuất bản vào nơi lưu trữ để Backstage phục vụ nội dung.
- **Plugin** mở rộng portal bằng giao diện, API và tích hợp nghiệp vụ, chẳng hạn hiển thị kết quả kiểm thử hoặc thông tin deployment.
- **Danh tính, quyền và audit** cần được thiết kế xuyên suốt từ thao tác trên portal đến API của công cụ đích.

Các đường nối là **luồng dữ liệu hoặc lời gọi tích hợp**, không hàm ý rằng mọi tính năng đã tự hoạt động ngay khi cài Backstage. Tổ chức phải cấu hình nguồn dữ liệu, kết nối, credential, workflow và chính sách tương ứng.

## 5. Software Catalog: tìm đúng phần mềm và đúng người sở hữu

Software Catalog dùng các **entity** để biểu diễn tài sản kỹ thuật và tổ chức. Những `kind` thường gặp là:

| Entity | Ý nghĩa và ví dụ |
| --- | --- |
| `Component` | Đơn vị phần mềm như service, website, library hoặc pipeline |
| `API` | Giao diện được cung cấp/tiêu thụ, ví dụ REST API hóa đơn |
| `Resource` | Phụ thuộc hạ tầng, ví dụ database hoặc object storage |
| `System` | Tập hợp component và resource cùng phục vụ một hệ thống |
| `Domain` | Miền nghiệp vụ chứa các system liên quan |
| `Group` / `User` | Nhóm và thành viên, phục vụ metadata sở hữu, điều hướng và ngữ cảnh danh tính |

Entity có tên tham chiếu theo dạng **`kind:namespace/name`**, chẳng hạn `component:default/invoice-api` hoặc `group:default/team-billing`. Việc dùng tên và phân loại nhất quán giúp tránh trùng lặp và tạo quan hệ có ý nghĩa.

### Ví dụ metadata của một service

Một repository có thể chứa file `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  title: Invoice API
  description: Dịch vụ phát hành và tra cứu hóa đơn
  tags:
    - java
    - spring-boot
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing
```

Ý nghĩa từng phần:

- `apiVersion` và `kind` chỉ ra định dạng và loại entity mà Catalog xử lý.
- `metadata.name` là định danh máy đọc; `title` và `description` giúp người dùng tìm hiểu dịch vụ.
- `spec.type` phân loại component; `spec.lifecycle` mô tả giai đoạn vòng đời.
- `spec.owner` thể hiện nhóm chịu trách nhiệm chính về service; đây là **metadata sở hữu**, tự nó không cấp quyền thao tác vào Git hay Kubernetes.
- `spec.system` liên kết service với entity `System` tên `billing`; mối quan hệ này có ý nghĩa đầy đủ khi entity được đăng ký phù hợp.
- `backstage.io/techdocs-ref: dir:.` chỉ vị trí nguồn tài liệu TechDocs tương đối với file khai báo entity.

Để entity xuất hiện trong Catalog, Backstage cần **được cấu hình để nạp nguồn metadata tương ứng** hoặc người vận hành đăng ký location phù hợp. Việc chỉ tạo file trong repository chưa đảm bảo Catalog đã đọc file.

Catalog hữu ích khi dữ liệu được duy trì: mỗi component có owner thực tế, mô tả đủ tìm kiếm, liên kết đúng repository, vòng đời rõ ràng và quy trình xử lý service đã ngừng hoạt động. Tổ chức có thể thêm quan hệ `providesApis`, `consumesApis` hoặc `dependsOn` khi những entity liên quan đã được mô hình hóa.

## 6. Software Templates: biến quy trình chuẩn thành thao tác tạo mới

Software Templates là tính năng thường xuất hiện tại trang **`/create`**. Một template mô tả **thông tin người dùng nhập**, **các bước thực thi** và **đường dẫn kết quả**. Bộ xử lý Scaffolder gọi các action sẵn có hoặc custom action của tổ chức.

Ví dụ khung template sau thể hiện các bước chính. Đây là **mẫu minh họa**, chỉ hoạt động sau khi ứng dụng Backstage đã cài plugin Scaffolder, cấu hình Git integration, credential, quyền và thư mục `./skeleton`:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: spring-service
  title: Spring Boot Service
  description: Tạo repository cho service theo chuẩn đội nền tảng
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Thông tin service
      required: [name, owner, repoUrl]
      properties:
        name:
          title: Tên service
          type: string
        owner:
          title: Nhóm sở hữu
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group
        repoUrl:
          title: Repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts: [github.com]
  steps:
    - id: fetchBase
      name: Kết xuất project mẫu
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}
    - id: publish
      name: Tạo repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
    - id: register
      name: Đăng ký vào Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
  output:
    links:
      - title: Repository mới
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Trang service
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

Thư mục `skeleton` cần cung cấp các file nguồn thực tế, bao gồm `catalog-info.yaml` với giá trị được kết xuất từ `values.name` và `values.owner`, cấu trúc project, hướng dẫn khởi chạy và cấu hình CI phù hợp. `fetch:template` tạo nội dung, `publish:github` xuất bản repository và `catalog:register` đăng ký entity. Nếu một action thất bại, người dùng cần xem được lỗi và biết tài nguyên nào đã được tạo để xử lý.

Trong tổ chức thực tế, golden path còn có thể bổ sung kiểm tra quy tắc đặt tên, cấu hình policy, kiểm thử bảo mật, dependency scanning, yêu cầu review hoặc bước cấp tài nguyên. Các bước gây tác động lớn cần kiểm soát quyền, giới hạn phạm vi và lưu dấu vết hoạt động.

## 7. TechDocs: tài liệu được duy trì cùng vòng đời mã nguồn

TechDocs theo cách tiếp cận **docs as code**: tác giả viết Markdown trong repository, review qua pull request và công bố qua quy trình build tài liệu. Với entity ở ví dụ trên, cấu trúc tối thiểu có thể là:

```text
invoice-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   └── runbook.md
└── src/
```

File `mkdocs.yml` minh họa:

```yaml
site_name: Invoice API
nav:
  - Giới thiệu: index.md
  - Kiến trúc: architecture.md
  - Xử lý sự cố: runbook.md
plugins:
  - techdocs-core
```

Người dùng mở entity trong Catalog rồi truy cập trang Docs để xem tài liệu. Chất lượng trải nghiệm phụ thuộc vào quy ước nội dung: mô tả mục đích, cách chạy local, contract API, sơ đồ phụ thuộc, quy trình deploy/rollback, dashboard quan sát, hướng xử lý lỗi và liên hệ owner.

Đối với môi trường dùng chung hoặc production, nên cân nhắc cách triển khai TechDocs được tài liệu chính thức khuyến nghị: **CI/CD build tài liệu, đẩy bản đã build lên kho lưu trữ và Backstage đọc nội dung từ đó**. Chế độ build tại Backstage có thể phù hợp để thử nghiệm và làm quen.

## 8. Plugin và tích hợp công cụ DevOps

Backstage được mở rộng qua plugin. Một trang service có thể kết hợp:

- **Thông tin mã nguồn:** repository, pull request, thay đổi gần đây.
- **Trạng thái chất lượng:** kết quả CI, test, code quality, lỗ hổng đã phát hiện.
- **Trạng thái vận hành:** deployment, môi trường, metric, log, cảnh báo và incident.
- **Tác vụ thường dùng:** mở pipeline, xem runbook, tạo môi trường thử nghiệm hoặc gửi yêu cầu được tự động hóa.

Tích hợp tốt nên trả lời một câu hỏi của người dùng ngay tại nơi họ đang xem service. Chẳng hạn, trên trang `invoice-api`, plugin CI/CD cần biết repository hoặc project tương ứng qua metadata/annotation, có xử lý khi dữ liệu chưa tồn tại và có đường dẫn về hệ thống nguồn để xem chi tiết.

**Một trang tổng hợp thông tin không đồng nghĩa với quyền thực thi.** Khi plugin cho phép chạy deployment hoặc tạo tài nguyên, backend và API đích phải kiểm tra quyền của người yêu cầu, hạn chế thao tác theo môi trường và ghi nhận lịch sử. Không dựa vào việc ẩn nút trên giao diện để bảo vệ API.

## 9. Hành trình thực tế: từ nhu cầu đến service được quản lý

Giả sử nhóm `team-billing` cần tạo `invoice-api` bằng Backstage. Hành trình mong muốn:

| Bước | Hành động của developer | Kết quả có thể kiểm tra |
| --- | --- | --- |
| 1. Khám phá | Tìm “invoice”, kiểm tra các service/API hiện có | Biết có thể tái sử dụng hay cần tạo mới |
| 2. Chọn mẫu | Mở mẫu “Spring Boot Service” và xem điều kiện | Chọn đúng golden path của tổ chức |
| 3. Nhập thông tin | Điền tên, nhóm sở hữu, vị trí repository | Dữ liệu được xác thực, owner rõ ràng |
| 4. Thực thi | Chạy template với quyền được cấp | Repository và skeleton được tạo; có log tác vụ |
| 5. Đăng ký | Template đăng ký `catalog-info.yaml` | Tìm thấy `component:default/invoice-api` |
| 6. Hoàn thiện | Kiểm tra CI, thêm tài liệu, dashboard | Service có pipeline, TechDocs và liên kết vận hành |
| 7. Vận hành | Theo dõi cảnh báo, cập nhật runbook và ownership | Nhóm chịu trách nhiệm và thông tin được duy trì |

Đây là một **kịch bản mục tiêu**, không phải lời khẳng định rằng mọi bản cài Backstage sẵn có đầy đủ các bước. Khả năng tạo pipeline, cấp hạ tầng và hiển thị monitoring phụ thuộc vào công cụ, plugin và workflow mà tổ chức đã tích hợp.

Khi thiết kế biểu mẫu tự phục vụ, nên yêu cầu vừa đủ thông tin để tự động hóa an toàn. Ví dụ chọn nhóm sở hữu từ Catalog sẽ ít lỗi hơn nhập chuỗi tùy ý; lựa chọn môi trường production nên được kiểm tra quyền và có quy trình phê duyệt nếu tổ chức yêu cầu.

## 10. Vận hành portal như một sản phẩm nội bộ

Developer portal có người dùng, nhu cầu, vòng đời sản phẩm và chi phí vận hành. Nhóm Platform Engineering thường chịu trách nhiệm thiết kế trải nghiệm, duy trì tích hợp, hỗ trợ người dùng và cải tiến golden paths. Nhóm ứng dụng duy trì metadata, tài liệu và chất lượng service mà họ sở hữu.

### Các nguyên tắc quản trị

1. **Nguồn dữ liệu rõ ràng:** xác định metadata nào lấy từ Git, nguồn nhân sự/nhóm, CMDB hoặc hệ thống đích; quy định ai được cập nhật và cách đồng bộ.
2. **Owner có trách nhiệm:** gắn `Group`/`User` phù hợp, thiết lập quy trình chuyển giao khi thay đổi tổ chức hoặc ngừng vận hành service.
3. **Danh tính nhất quán:** tích hợp SSO/IdP và ánh xạ user sang nhóm; phân biệt danh tính portal với quyền thực tế của Git, cloud và hệ thống DevOps.
4. **Quyền theo hành động và tài nguyên:** định nghĩa policy cho đọc dữ liệu nhạy cảm, chạy template, tạo repository, triển khai production và các thao tác nguy hiểm. Backstage cung cấp permission framework để tích hợp chính sách; tổ chức cần cấu hình và kiểm tra enforcement.
5. **Bảo vệ bí mật:** giữ token và credential trong cơ chế quản lý bí mật phù hợp; tránh đưa vào metadata, template công khai, log hoặc output của tác vụ.
6. **Quan sát và truy vết:** lưu trạng thái tác vụ, lỗi, actor, thời điểm và liên kết đến tài nguyên bên ngoài; đo thời gian phản hồi của các tích hợp.
7. **Duy trì nội dung:** có lịch rà soát metadata, tài liệu, link hỏng, ownership thiếu và template lỗi thời.

Portal thường hiển thị dữ liệu do các hệ thống khác quản lý. Vì vậy cần xử lý được tình huống nguồn ngoài bị lỗi, quá hạn, thiếu permission hoặc thay đổi API: hiển thị trạng thái phù hợp, cho biết nguồn dữ liệu và cung cấp đường dẫn hỗ trợ. Những workflow có tác động cần thiết kế khả năng chạy lại an toàn, tránh tạo trùng tài nguyên và cung cấp cách xử lý kết quả thực thi dở dang.

### Chọn chỉ số đo hiệu quả

| Chỉ số | Cách đo gợi ý | Ý nghĩa |
| --- | --- | --- |
| **Tỷ lệ bao phủ Catalog** | Số service thuộc phạm vi đã đăng ký / tổng service được xác nhận trong phạm vi | Mức độ tìm thấy tài sản |
| **Độ đầy đủ metadata** | % entity có owner hợp lệ, mô tả, lifecycle, liên kết repository | Chất lượng thông tin |
| **Thời gian đến service đầu tiên** | Từ lúc bắt đầu yêu cầu đến khi có repository và pipeline sử dụng được | Hiệu quả onboarding/tạo mới |
| **Tỷ lệ thành công template** | Số lần chạy hoàn tất / số lần chạy được khởi tạo, có phân loại hủy bỏ | Độ tin cậy tự phục vụ |
| **Mức độ dùng golden path** | Số service mới tạo bằng template chuẩn / tổng service mới trong phạm vi | Mức độ chấp nhận chuẩn |
| **Khả năng tìm và dùng tài liệu** | Tỷ lệ entity có tài liệu hữu ích, phản hồi tìm kiếm và tỷ lệ link lỗi | Chất lượng TechDocs |

Cần xác định cùng một phạm vi và thời gian đo, đồng thời kết hợp phản hồi định tính. Ví dụ, số lượt đăng nhập cao chưa chắc chứng minh developer hoàn thành việc nhanh hơn; nên theo dõi cả thời gian, tỷ lệ thành công và mức độ hài lòng sau khi thực hiện tác vụ.

### Lộ trình triển khai khả thi

**Giai đoạn 1 – Khảo sát:** chọn vài hành trình tốn công nhất, chẳng hạn tìm owner, tạo service hoặc tìm runbook. Ghi nhận thời gian và lỗi hiện tại.

**Giai đoạn 2 – Nền móng Catalog:** tích hợp đăng nhập, nhóm người dùng, nguồn metadata; thống nhất quy ước tên, loại entity, owner và vòng đời.

**Giai đoạn 3 – Golden path đầu tiên:** xây một Software Template trọn vẹn, kèm repository mẫu, CI, TechDocs và quy trình đăng ký Catalog. Thử nghiệm với một số nhóm có nhu cầu thực.

**Giai đoạn 4 – Mở rộng có kiểm soát:** bổ sung plugin vận hành và các workflow ưu tiên theo dữ liệu sử dụng; đưa audit, permission, hỗ trợ sự cố và đo lường vào quy trình quản trị.

## 11. Những sai lầm thường gặp

- **Catalog chỉ là danh sách tên:** thiếu owner, tài liệu và quan hệ khiến người dùng vẫn phải đi hỏi qua tin nhắn.
- **Template tạo repository nhưng bỏ sót vận hành:** chưa có pipeline, hướng dẫn chạy, quy ước logging hoặc đăng ký Catalog; người dùng phải hoàn thiện thủ công quá nhiều.
- **Metadata không được cập nhật:** service đổi tên, chuyển nhóm hoặc ngừng hoạt động nhưng dữ liệu trên portal vẫn giữ trạng thái cũ.
- **Đồng nhất đăng nhập với phân quyền:** người dùng đã SSO không mặc nhiên có quyền chạy mọi Scaffolder action hoặc quản lý mọi tài nguyên.
- **Plugin quá nhiều và rời rạc:** thêm màn hình cho từng công cụ mà không nối dữ liệu theo service hoặc nhu cầu của developer.
- **Thiếu xử lý khi tác vụ thất bại:** không biết repository đã được tạo hay chưa, ai xử lý và có thể thử lại an toàn như thế nào.

Khi gặp những vấn đề này, nên kiểm tra lại từng hành trình người dùng và dữ liệu đầu vào/đầu ra trước khi bổ sung thêm tính năng.

## 12. Bài thực hành thiết kế

**Bối cảnh:** tổ chức có ba nhóm ứng dụng dùng Git và CI/CD, có một số service Spring Boot và tài liệu nằm rải rác. Bạn cần đề xuất trải nghiệm self-service đầu tiên với Backstage.

**Yêu cầu thực hiện:**

1. Xác định ba câu hỏi mà trang Catalog của mỗi service phải trả lời được, gồm chủ sở hữu và cách tìm tài liệu.
2. Viết hoặc phác thảo `catalog-info.yaml` cho `invoice-api`, gắn `owner`, `lifecycle` và TechDocs annotation.
3. Mô tả form tạo service mới, các Scaffolder action cần có và đầu ra người dùng nhận được.
4. Chỉ ra nơi áp dụng xác thực đầu vào, permission, credential, audit và xử lý lỗi.
5. Chọn hai chỉ số dùng để so sánh trước/sau khi có portal, giải thích cách thu thập.

**Tiêu chí hoàn thành:** một đồng nghiệp có thể dùng bản thiết kế để trả lời “tìm gì ở đâu”, “bấm gì để tạo mới”, “sau khi bấm nhận được gì”, “ai chịu trách nhiệm” và “hệ thống kiểm soát rủi ro ra sao”. Với môi trường demo, kết quả tốt nhất là tạo được repository bằng template, đăng ký entity và đọc được trang TechDocs từ liên kết Catalog.

## 13. Câu hỏi tự kiểm tra

1. Vì sao việc tập trung liên kết tới nhiều công cụ vẫn có thể chưa tạo ra self-service thực chất?
2. `spec.owner` trong Catalog giải quyết vấn đề gì? Vì sao vẫn cần kiểm tra quyền ở backend và hệ thống đích?
3. Những bước nào nối một Software Template với một entity hiển thị trong Software Catalog?
4. TechDocs sử dụng nguồn tài liệu và quy trình xuất bản như thế nào?
5. Nếu tỷ lệ thành công của template thấp, bạn sẽ kiểm tra những dữ liệu và điểm tích hợp nào trước?

**Gợi ý:** self-service cần hành động hoàn tất và quan sát được; owner là trách nhiệm/metadata; Scaffolder kết xuất → xuất bản → đăng ký; TechDocs dùng tài liệu dạng mã nguồn và có thể build bằng CI/CD; khi lỗi template cần xem input, quyền, action log, kết nối Git, trạng thái đăng ký và tài nguyên đã tạo.

## Tài liệu tham khảo

- [Backstage – What is Backstage?](https://backstage.io/docs/overview/what-is-backstage/)
- [Backstage – Software Catalog descriptor format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Software Templates](https://backstage.io/docs/features/software-templates/) và [Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage – TechDocs](https://backstage.io/docs/features/techdocs/) và [TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage – Permission Framework](https://backstage.io/docs/permissions/overview/)

Các ví dụ dùng cú pháp minh họa từ tài liệu Backstage; cấu hình plugin, danh tính, quyền và action khả dụng cần được kiểm tra theo phiên bản Backstage và môi trường tổ chức đang sử dụng.
