# Quản lý phiên bản template và cam kết tương thích cho người dùng

## 1. Vì sao Software Template cần versioning?

Trong module **DEVOPS_BACKSTAGE**, Software Templates cung cấp các golden path để lập trình viên khởi tạo service, website, thư viện, API hoặc cấu hình hạ tầng theo chuẩn của tổ chức. Một template có thể tạo repository, sinh mã nguồn, thêm CI/CD workflow, tạo Dockerfile, cấu hình deployment, sinh `catalog-info.yaml` và đăng ký Component vào Software Catalog.

Template là một hợp đồng giữa đội Platform và người sử dụng. Lập trình viên cung cấp các tham số theo form; template biến các tham số thành một bộ mã nguồn và cấu hình có thể vận hành. Nếu template thay đổi mà không có chính sách tương thích, một lần chạy mới có thể tạo ra cấu trúc khác với lần trước, action có thể không còn nhận input cũ, hoặc pipeline mới có thể yêu cầu runtime mà nhóm ứng dụng chưa hỗ trợ.

Quản lý phiên bản template giúp tổ chức trả lời:

- Người dùng đang chọn phiên bản golden path nào?
- Thay đổi nào tương thích ngược và thay đổi nào buộc người dùng chuyển đổi?
- Template mới hỗ trợ phiên bản Backstage, action và runtime nào?
- Người dùng đã tạo service từ template cũ có được cập nhật tự động không?
- Khi ngừng template cũ, làm sao để người dùng có thời gian migration?

**Mục tiêu của bài học:** xây dựng chiến lược versioning có thể kiểm soát, xác định cam kết tương thích cho form/action/mã nguồn được sinh ra, phát hành phiên bản mới song song với phiên bản cũ, kiểm thử trước khi công bố và quản lý deprecation có lộ trình.

## 2. Phân biệt các loại phiên bản trong Backstage

Trước khi thiết kế versioning, cần tách các khái niệm dễ bị nhầm:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Template API version | `scaffolder.backstage.io/v1beta3` | Phiên bản schema/contract mà Scaffolder dùng để đọc Template entity |
| Template EntityRef | `template:default/nodejs-service-v2` | Định danh entity trong Software Catalog |
| Template release version | `2.1.0` | Phiên bản do tổ chức tự quản lý theo chính sách, ví dụ SemVer |
| Template lifecycle | `experimental`, `production`, `deprecated` | Giai đoạn sử dụng, không phải số phiên bản |
| Template type | `service`, `website`, `library` | Loại artifact mà template tạo ra |
| Backstage release | `1.x.y` | Phiên bản nền tảng Backstage |
| Action package/version | Phiên bản package chứa custom action | Phiên bản implementation của action mà template gọi |

Ví dụ:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: nodejs-service-v2
  title: Node.js Service
spec:
  type: service
  lifecycle: production
~~~

Trong ví dụ:

- `apiVersion` chọn schema của Scaffolder Template.
- `metadata.name` tham gia tạo EntityRef của template.
- `spec.type` mô tả loại Component được tạo.
- `spec.lifecycle` mô tả giai đoạn sử dụng.

Không trường nào trong bốn trường trên tự động mang nghĩa release `2.1.0`.

### 2.1. Backstage không cung cấp trường version SemVer chuẩn cho Template entity

Schema Template hiện hành `scaffolder.backstage.io/v1beta3` có các trường như `spec.owner`, `spec.type`, `spec.lifecycle`, `spec.parameters`, `spec.steps`, `spec.output`, `spec.secrets` và `spec.presentation`. Schema chuẩn không định nghĩa `spec.version` như một bộ quản lý phiên bản phát hành template.

Vì vậy, nếu tổ chức cần SemVer, cần tự quy ước cách lưu và công bố version. Một cách đơn giản là dùng annotation thuộc namespace của tổ chức:

~~~yaml
metadata:
  annotations:
    acme.org/template-version: '2.1.0'
    acme.org/template-channel: stable
    acme.org/compatibility-contract: node-service-v2
~~~

Các annotation trên là convention riêng, không phải tính năng versioning tự động của Backstage. Catalog lưu metadata; việc so sánh version, kiểm tra tương thích, tạo release note hoặc chặn phiên bản cũ cần được xây dựng trong quy trình phát hành của tổ chức.

### 2.2. EntityRef không phải release version

EntityRef được tạo từ kind, namespace và name:

~~~text
template:default/nodejs-service-v2
~~~

Nếu nội dung template thay đổi nhưng giữ nguyên `metadata.name`, Catalog vẫn xem đó là cùng một entity logic. EntityRef không tự cho biết người dùng đã chạy release nào.

Ngược lại, có thể tạo EntityRef riêng cho các major version:

~~~text
template:default/nodejs-service-v1
template:default/nodejs-service-v2
~~~

Cách này giúp v1 và v2 cùng tồn tại trong Catalog để người dùng có thể tiếp tục tạo service theo hợp đồng cũ trong thời gian chuyển đổi.

## 3. Xác định hợp đồng tương thích của một template

Template không chỉ là một file YAML. Hợp đồng với người dùng bao gồm nhiều lớp:

| Lớp hợp đồng | Thành phần | Thay đổi có thể gây breaking |
| --- | --- | --- |
| Identity | EntityRef, tên template và location | Đổi tên template làm thay đổi ref mà người dùng/bookmark/tích hợp đang sử dụng |
| Form parameters | Tên field, kiểu, required, enum, default, validation | Đổi tên field, đổi kiểu hoặc thêm field bắt buộc |
| Templating expressions | `${{ parameters.* }}`, `${{ steps.*.output.* }}`, filters | Đổi tên output/action hoặc thay đổi kiểu dữ liệu |
| Action contract | Action ID, input schema, output schema | Xóa action, đổi input bắt buộc hoặc đổi output mà template đang dùng |
| Generated repository | Thư mục, file, module, package, API | Đổi cấu trúc khiến script hoặc quy trình hiện có không chạy |
| Runtime | Node.js, Java, Python, base image, framework | Nâng phiên bản runtime làm ứng dụng cũ không build được |
| CI/CD | Workflow, pipeline variables, deployment stages | Đổi tên secret/variable hoặc thay đổi điều kiện release |
| Catalog metadata | EntityRef, owner, tags, annotations, relations | Đổi quy ước khiến Catalog không còn nhận diện entity hoặc owner |
| Security | Secrets, credentials, permission, action allowlist | Nới quyền, thay đổi cách cấp token hoặc làm lộ secret |
| Platform compatibility | Backstage API version, Scaffolder actions và custom field extensions | Template gọi action/extension không có trong backend hiện tại |

Một template có thể vẫn hợp lệ về YAML nhưng phá vỡ hợp đồng của repository được sinh ra. Do đó, kiểm tra tương thích phải bao gồm cả template definition, action implementations và artifact đầu ra.

### 3.1. Hợp đồng form parameters

Ví dụ template v1 yêu cầu:

~~~yaml
parameters:
  - title: Service information
    required:
      - name
      - owner
    properties:
      name:
        type: string
        title: Service name
      owner:
        type: string
        title: Owner
~~~

Nếu v2 thêm một field optional:

~~~yaml
      description:
        type: string
        title: Description
        default: ''
~~~

thay đổi này thường tương thích ngược vì người dùng cũ không cần cung cấp thêm input.

Nếu v2 thêm `runtimeVersion` vào danh sách `required` mà không có default hoặc cơ chế chuyển đổi, template có thể không còn chấp nhận dữ liệu đầu vào cũ. Đây là thay đổi có khả năng breaking.

Quy tắc thực hành:

- Giữ nguyên tên và kiểu của field đã công bố.
- Thêm field mới dưới dạng optional khi có thể.
- Dùng default hợp lý để giảm yêu cầu nhập liệu mới.
- Không đổi ý nghĩa của một field mà vẫn giữ nguyên tên.
- Khi phải đổi tên/kiểu, phát hành major version mới và mô tả mapping.

### 3.2. Hợp đồng action

Mỗi step tham chiếu action bằng ID và truyền input:

~~~yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      defaultBranch: main
~~~

Template phụ thuộc vào:

- Action ID `publish:github` có được đăng ký hay không.
- Input `repoUrl` và `defaultBranch` có đúng schema hay không.
- Output mà step sau sử dụng có còn tồn tại và đúng kiểu hay không.

Ví dụ step đăng ký Catalog có thể dùng output từ step publish:

~~~yaml
  - id: register
    name: Register in Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

Nếu custom action đổi output từ `repoContentsUrl` sang `repositoryContentsUrl` mà không duy trì alias hoặc migration path, template đang dùng output cũ sẽ hỏng. Hãy version hóa action contract cùng template contract.

## 4. Áp dụng SemVer cho template release

Backstage không tự áp dụng SemVer cho template. Tổ chức có thể dùng quy ước SemVer để người dùng hiểu mức độ thay đổi:

~~~text
MAJOR.MINOR.PATCH
2.1.3
│ │ │
│ │ └─ Sửa lỗi, không thay đổi hợp đồng công bố
│ └─── Bổ sung tương thích ngược
└───── Thay đổi không tương thích
~~~

### 4.1. MAJOR

Tăng major khi có thay đổi khiến người dùng hoặc hệ thống đang dựa vào hợp đồng cũ cần sửa đổi:

- Xóa hoặc đổi tên parameter đã công bố.
- Đổi kiểu dữ liệu hoặc làm field optional thành required.
- Xóa action, đổi action ID hoặc thay đổi input/output không tương thích.
- Đổi cấu trúc repository khiến script/CI hiện tại không còn chạy.
- Thay runtime/framework theo cách không tương thích với workload cũ.
- Thay đổi owner, permission hoặc cách cấp credential khiến workflow cũ phải cấu hình lại.

Ví dụ: `nodejs-service 1.x` sinh ứng dụng Node.js 20 với npm; `2.0.0` chuyển sang Node.js 24, pnpm và workflow deployment mới yêu cầu người dùng cập nhật pipeline.

### 4.2. MINOR

Tăng minor khi bổ sung tính năng mà người dùng hiện tại có thể tiếp tục dùng hợp đồng cũ:

- Thêm parameter optional có default.
- Thêm file README hoặc workflow kiểm tra bổ sung mà không làm hỏng build cũ.
- Thêm tùy chọn observability hoặc health check mặc định an toàn.
- Bổ sung output link mới mà không xóa output cũ.
- Thêm action tùy chọn hoặc bước có điều kiện.

Ví dụ: từ `1.3.0` lên `1.4.0`, template thêm lựa chọn bật OpenTelemetry nhưng mặc định giữ nguyên hành vi trước đó.

### 4.3. PATCH

Tăng patch khi sửa lỗi mà không thay đổi hợp đồng đã công bố:

- Sửa sai đường dẫn file sinh ra.
- Sửa lỗi escape biến hoặc nội dung template.
- Cập nhật nội dung README sai.
- Sửa bug trong cấu hình CI mà không đổi giao diện hoặc yêu cầu đầu vào.

Nếu bản sửa thay đổi behavior mà người dùng đang dựa vào, cần đánh giá lại mức độ tương thích thay vì mặc định coi là patch.

### 4.4. Ví dụ changelog

~~~markdown
# Node.js Service Template

## 2.0.0
- BREAKING: Chuyển runtime mặc định từ Node.js 20 sang Node.js 24.
- BREAKING: Đổi package manager từ npm sang pnpm.
- Thay pipeline deploy theo chuẩn Platform v2.
- Thêm hướng dẫn migration từ v1.

## 1.4.0
- Thêm tùy chọn bật OpenTelemetry, mặc định tắt.
- Thêm workflow kiểm tra dependency.

## 1.3.1
- Sửa lỗi biến môi trường trong Dockerfile.
- Không thay đổi parameter hoặc output contract.
~~~

## 5. Chọn chiến lược phát hành và EntityRef

Có ba cách thường dùng. Có thể kết hợp chúng tùy nhu cầu về số lượng template và khả năng tái lập.

### 5.1. Một EntityRef cho kênh stable

Ví dụ:

~~~text
template:default/nodejs-service
~~~

EntityRef giữ ổn định; đội Platform cập nhật nội dung theo các release `1.3.0`, `1.4.0`, `1.4.1`. Annotation ghi release đang được publish.

Ưu điểm:

- Danh sách template gọn.
- Người dùng luôn nhìn thấy bản stable hiện tại.
- Đội Platform dễ cập nhật bản vá.

Hạn chế:

- Cùng một ref có thể chạy nội dung khác nhau theo thời điểm.
- Khó tái lập chính xác template cũ nếu source không được pin.
- Người dùng cần ghi lại release version ở thời điểm tạo.

Phù hợp khi tổ chức muốn một golden path mặc định và chấp nhận cập nhật minor/patch thường xuyên.

### 5.2. EntityRef riêng cho từng major version

Ví dụ:

~~~text
template:default/nodejs-service-v1
template:default/nodejs-service-v2
~~~

Mỗi major version có descriptor, source và contract riêng. Có thể cập nhật minor/patch trong cùng major nếu vẫn tương thích ngược theo chính sách.

Ưu điểm:

- Người dùng có thể tiếp tục chọn major version cũ trong thời gian migration.
- Breaking changes không âm thầm thay đổi form hoặc artifact của ref cũ.
- Dễ thông báo lịch deprecation theo major.

Hạn chế:

- Catalog có nhiều template entity hơn.
- Đội Platform phải duy trì nhiều phiên bản song song.
- Cần quy trình dọn phiên bản đã hết thời hạn hỗ trợ.

Đây thường là lựa chọn phù hợp cho golden paths quan trọng như service production, deployment hoặc data pipeline.

### 5.3. EntityRef bất biến cho từng release

Nếu cần tái lập chính xác, có thể tạo ref cho từng release:

~~~text
template:default/nodejs-service-v1-3-0
template:default/nodejs-service-v1-4-0
template:default/nodejs-service-v2-0-0
~~~

Mỗi entity trỏ tới một Git tag hoặc commit bất biến. Cách này dễ audit và tái lập nhưng số lượng entity tăng nhanh. Có thể dùng cho template có yêu cầu kiểm soát chặt hoặc phục vụ migration quan trọng.

### 5.4. Bảng chọn chiến lược

| Nhu cầu | Chiến lược |
| --- | --- |
| Luôn dùng bản stable mới nhất | Một ref stable |
| Duy trì hai major version trong thời gian migration | Một ref cho mỗi major |
| Tái lập đúng nội dung từng lần phát hành | Ref bất biến cho từng release hoặc lưu Git commit SHA |
| Template thử nghiệm cho nhóm Platform | Ref riêng với tag `experimental` |
| Template đã ngừng sử dụng | Giữ ref trong thời hạn deprecation, sau đó retire theo policy |

## 6. Gắn version và source provenance vào Template

Ví dụ Template release `2.1.0`:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: nodejs-service-v2
  namespace: default
  title: Node.js Service
  description: Tạo Node.js service theo Platform Golden Path v2
  tags:
    - golden-path
    - nodejs
    - stable
  annotations:
    acme.org/template-version: '2.1.0'
    acme.org/template-channel: stable
    acme.org/compatibility-contract: node-service-v2
spec:
  owner: group:default/platform-engineering
  type: service
  lifecycle: production
  parameters:
    - title: Service information
      required:
        - name
        - owner
        - repoUrl
      properties:
        name:
          type: string
          title: Service name
          pattern: '^[a-z][a-z0-9-]{2,38}$'
        owner:
          type: string
          title: Owner
          ui:field: OwnerPicker
          ui:options:
            allowedKinds:
              - Group
        repoUrl:
          type: string
          title: GitHub repository
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
  steps:
    - id: fetch
      name: Fetch service skeleton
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
    - id: register
      name: Register Component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
~~~

Ví dụ tập trung vào metadata version và cấu trúc contract; cần bổ sung các trường parameters, action inputs và cấu hình GitHub đúng với backend của tổ chức. Annotation `acme.org/template-version` và `acme.org/compatibility-contract` là convention tự quản lý.

### 6.1. Ghim source vào Git tag hoặc commit

Không nên để một release đã công bố trỏ tới branch `main` nếu cần khả năng tái lập. Có thể đăng ký location theo Git tag:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/backstage-templates/blob/v2.1.0/nodejs-service/template.yaml
      rules:
        - allow: [Template]
~~~

Tag `v2.1.0` cần được bảo vệ theo chính sách repository. Nếu yêu cầu audit cao, ghi cả commit SHA trong release manifest hoặc annotation để có thể truy nguyên chính xác nội dung đã phát hành.

Khi template được cập nhật, Catalog có thể cần refresh Location để đọc descriptor mới. Không nên sửa tag đã công bố để trỏ sang nội dung khác; hãy tạo release tag mới.

### 6.2. Ghi lại template version trong repository được sinh ra

Template nên thêm provenance vào `catalog-info.yaml` hoặc một file manifest để người vận hành biết repository được tạo từ template nào:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  annotations:
    acme.org/scaffolded-from-template: template:default/nodejs-service-v2
    acme.org/scaffolded-with-version: '2.1.0'
    acme.org/template-contract: node-service-v2
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
~~~

Các annotation `acme.org/*` là metadata do tổ chức định nghĩa, không phải relation/version fields mặc định của Catalog. Chúng giúp truy vết nguồn khởi tạo và hỗ trợ chiến dịch migration. Không đưa token, secret hoặc thông tin cá nhân vào provenance.

## 7. Cam kết tương thích với người dùng

Một template release nên công bố tối thiểu:

| Nội dung | Cam kết cần nêu |
| --- | --- |
| Tên và EntityRef | Người dùng chọn template nào và ref có ổn định không |
| Release version | SemVer hoặc quy ước phiên bản nội bộ |
| Template API version | Schema `scaffolder.backstage.io/v1beta3` hoặc phiên bản tương ứng |
| Backstage compatibility | Khoảng phiên bản Backstage/Scaffolder đã được kiểm thử |
| Action dependencies | Action ID và module/package cần có |
| Input contract | Field bắt buộc, optional, default và enum |
| Generated artifact | Runtime, package manager, cấu trúc thư mục và CI/CD |
| Security contract | Credential, secret, permission và quyền tạo repository |
| Support window | Thời gian hỗ trợ và ngày dự kiến deprecate |
| Migration path | Hướng dẫn nâng cấp và cách xử lý repository đã tạo |

### 7.1. Template API version khác với template release

`apiVersion: scaffolder.backstage.io/v1beta3` cho biết cách Backstage parse Template entity. Đây không phải `3.0.0` của golden path.

Khi nâng cấp schema/API version:

- Đọc migration guide của Backstage/Scaffolder.
- Kiểm tra thay đổi cấu trúc parameters, steps, expressions và actions.
- Xác minh plugin/backend hiện tại hỗ trợ API version mới.
- Không đổi `apiVersion` chỉ để biểu thị template release.

Template v1.4.0 và v2.1.0 hoàn toàn có thể cùng dùng `scaffolder.backstage.io/v1beta3`.

### 7.2. Backstage release và package compatibility

Backstage có release line và package versioning riêng; version của một package không nhất thiết trùng với version của toàn bộ Backstage. Template còn phụ thuộc vào các Scaffolder actions và custom field extensions được đăng ký trong backend.

Số phiên bản release chính của dự án Backstage có dạng `major.minor.patch`, nhưng chính sách release của toàn dự án không tuân theo SemVer một cách đầy đủ: một minor release vẫn có thể chứa breaking changes. Các package riêng lẻ được version hóa theo SemVer và có changelog riêng. Vì vậy, khi ghi ma trận tương thích, hãy ghi rõ Backstage release, package/action versions và API contract đã kiểm thử; đừng suy luận rằng nâng minor Backstage luôn không breaking.

Release manifest nên ghi:

- Backstage release đã kiểm thử.
- Phiên bản các package Scaffolder/action quan trọng.
- Các custom actions bắt buộc và schema tương ứng.
- Phiên bản Node.js/runtime của ứng dụng được sinh ra.

Đừng cam kết template chạy trên mọi Backstage version chỉ vì YAML dùng `v1beta3`. Cần kiểm thử đúng tổ hợp plugin/action mà hệ thống sẽ triển khai.

## 8. Thay đổi tương thích và không tương thích

| Thay đổi | Mức độ gợi ý | Ghi chú |
| --- | --- | --- |
| Thêm parameter optional có default | MINOR | Người dùng cũ vẫn có thể chạy |
| Thêm file tài liệu hoặc test không làm thay đổi build | MINOR/PATCH | Tùy thay đổi có mở rộng contract hay chỉ sửa lỗi |
| Sửa lỗi template expression | PATCH | Nếu không đổi kết quả đã công bố |
| Đổi tên parameter | MAJOR | Form và expressions cũ không còn hợp lệ |
| Đổi type string thành number | MAJOR | Input và template expressions cần cập nhật |
| Field optional thành required | MAJOR | Người dùng cũ thiếu giá trị |
| Xóa action hoặc đổi action ID | MAJOR | Step cũ không còn thực thi |
| Đổi tên output mà step sau sử dụng | MAJOR | Phải giữ alias hoặc phát hành major |
| Đổi Node.js runtime | Tùy phạm vi | MAJOR nếu làm ứng dụng hiện tại không tương thích |
| Thêm bước scan bảo mật không cần input mới | MINOR | Nếu không phá pipeline và có xử lý lỗi rõ |
| Thay credential từ integration token sang user token | Có thể MAJOR | Ảnh hưởng quyền và cách vận hành |
| Đổi default branch của repository | Tùy contract | MAJOR nếu automation đang phụ thuộc tên cũ |

Không phải mọi thay đổi file đều có cùng mức độ. Hãy đánh giá theo tác động thực tế tới form, action, generated repository, runtime và quy trình vận hành.

## 9. Deprecation và migration giữa các phiên bản

Khi phát hành major mới, nên duy trì bản cũ song song trong một khoảng thời gian. Ví dụ:

~~~yaml
# Template v1 còn được giữ để migration
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: nodejs-service-v1
  title: Node.js Service (v1 - Legacy)
  description: Phiên bản cũ. Hãy chuyển sang Node.js Service v2 trước 2027-06-30.
  tags:
    - nodejs
    - deprecated
spec:
  owner: group:default/platform-engineering
  type: service
  lifecycle: deprecated
  parameters:
    # Giữ contract cũ trong thời gian hỗ trợ
    - title: Service information
      required:
        - name
      properties:
        name:
          type: string
~~~

`spec.lifecycle: deprecated` và tag `deprecated` là tín hiệu cho người dùng biết template đang được ngừng hỗ trợ. Chúng không tự động chặn task execution và cũng không xóa Template entity khỏi Catalog.

### 9.1. Lộ trình deprecation

Một lộ trình nên có các mốc rõ ràng:

| Giai đoạn | Hành động |
| --- | --- |
| Announcement | Công bố major mới, breaking changes, owner và ngày kết thúc hỗ trợ |
| Migration available | Phát hành v2, cung cấp hướng dẫn và ví dụ chuyển đổi |
| Deprecation | Đánh dấu v1 là deprecated, giữ khả năng chạy trong thời hạn công bố |
| Restricted | Có thể giới hạn người dùng mới hoặc yêu cầu approval cho v1 bằng Permission Policy |
| Retirement | Ngừng nhận task mới và loại location/entity theo quy trình đã thông báo |

Không nên xóa v1 ngay khi v2 xuất hiện. Một số nhóm cần thời gian để nâng cấp pipeline, runtime hoặc quy trình vận hành.

### 9.2. Ẩn template deprecated khỏi danh sách mặc định

Frontend Scaffolder có thể lọc hoặc nhóm template theo tag/lifecycle. Ví dụ legacy JSX frontend:

~~~tsx
<ScaffolderPage
  templateFilter={entity =>
    !entity?.metadata?.tags?.includes('deprecated')
  }
/>
~~~

Với New Frontend System, có thể cấu hình `templateFilter` trên extension `sub-page:scaffolder/templates` bằng entity predicate query. Cách cấu hình phụ thuộc frontend system đang dùng.

Lưu ý: ẩn template trong danh sách chỉ là UI behavior. Người dùng có thể gọi API hoặc dùng một đường dẫn khác nếu backend vẫn cho phép. Muốn ngừng chạy v1, hãy dùng Scaffolder Permission Framework để kiểm soát task creation, template parameters/steps/actions và các quyền liên quan; sau đó mới retire template source.

### 9.3. Hướng dẫn migration

Hướng dẫn v1 sang v2 nên có:

1. Các parameter cũ và parameter tương ứng ở v2.
2. Field bị đổi tên/đổi kiểu và giá trị thay thế.
3. Action ID đã thay đổi và module mới cần cài.
4. File/đường dẫn trong repository đã đổi.
5. Runtime, package manager và CI/CD variables cần cập nhật.
6. Cách chuyển owner, secrets và permission.
7. Cách kiểm thử trước khi merge migration.
8. Cách rollback nếu pipeline hoặc deployment thất bại.

Template mới không tự cập nhật repository đã tạo trước đó. Nếu muốn đưa service hiện hữu lên baseline mới, cần một quy trình riêng như pull request automation, codemod, Renovate, workflow nâng cấp hoặc migration script có kiểm soát.

## 10. Ghi nhận template đã tạo ra entity nào

Để quản lý tương thích dài hạn, cần biết repository/service được tạo từ template nào và release nào. Có thể:

- Ghi EntityRef và release version vào annotation của `catalog-info.yaml`.
- Sinh file `platform-template.yaml` trong repository chứa provenance và contract version.
- Ghi template version vào commit message hoặc release manifest.
- Dùng audit event/task metadata của Scaffolder nếu tổ chức đã cấu hình.
- Duy trì báo cáo các repository theo template version để lập kế hoạch migration.

Ví dụ manifest riêng:

~~~yaml
template:
  ref: template:default/nodejs-service-v2
  version: 2.1.0
  contract: node-service-v2
  source:
    repository: https://github.com/acme/backstage-templates
    tag: v2.1.0
    commit: 7f4a1d2
generated:
  runtime:
    node: '24'
    packageManager: pnpm
~~~

Manifest này là file do tổ chức định nghĩa, không phải file chuẩn bắt buộc của Backstage. Nó giúp công cụ kiểm kê biết repository được sinh từ release nào và có thể xác định nhóm cần migration khi phát hành major mới.

## 11. Kiểm thử template trước khi phát hành

Một release template cần kiểm tra cả YAML, form, action và repository được sinh ra.

### 11.1. Validate descriptor

Kiểm tra:

- `apiVersion` được Scaffolder hiện tại hỗ trợ.
- `kind: Template` và `metadata.name` hợp lệ.
- `spec.type`, `spec.owner`, `spec.parameters`, `spec.steps` đúng schema.
- Tất cả action IDs đã được đăng ký trong backend.
- Các expression tham chiếu đúng parameter và step output.
- Các secrets được khai báo theo schema phù hợp.

### 11.2. Dùng Template Editor và dry run

Template Editor trong Scaffolder cho phép tải thư mục template, chỉnh form, xem trước và chạy dry-run để quan sát file được sinh ra cùng log từng action. Đường dẫn mặc định thường là `/create/edit`.

Dry run chỉ mô phỏng đúng những action có hỗ trợ. Custom action cần khai báo `supportsDryRun: true` và xử lý `ctx.isDryRun` để không thực hiện side effect thật trong chế độ thử nghiệm. Không coi một dry run thành công là bằng chứng publish/deploy thật sẽ thành công.

### 11.3. Test action contract

Với custom action, nên kiểm thử:

- Input hợp lệ và không hợp lệ.
- Output schema và tên output được template sử dụng.
- Lỗi từ Git provider, registry hoặc API ngoài.
- Hành vi retry/cancel nếu action có side effect.
- Idempotency nếu Scaffolder task recovery/retry có thể chạy lại action.
- Dry-run không tạo repository, secret hoặc tài nguyên thật.

### 11.4. Kiểm thử artifact đầu ra

Sau khi chạy template trong staging:

1. Build mã nguồn được sinh.
2. Chạy unit/integration tests.
3. Chạy lint, dependency/security scan.
4. Kiểm tra Dockerfile và image build.
5. Chạy CI workflow.
6. Kiểm tra deployment manifest và health checks.
7. Kiểm tra `catalog-info.yaml` và owner/entity registration.
8. Xác nhận secret không bị ghi vào repository hoặc task log.

### 11.5. Ma trận tương thích

Ví dụ ma trận release:

| Template release | Backstage/Scaffolder đã kiểm thử | Action contract | Generated runtime | Trạng thái |
| --- | --- | --- | --- | --- |
| `1.4.x` | Backstage 1.5x, Scaffolder tương ứng | `publish:github` schema v1 | Node.js 20 | Maintenance |
| `2.0.x` | Backstage 1.5x trở lên theo CI | `publish:github` schema v1, platform action v2 | Node.js 24, pnpm | Stable |
| `3.0.0-rc.1` | Backstage next trong staging | Platform action v3 | Node.js 24, pnpm | Preview |

Các giá trị trong bảng chỉ minh họa cách ghi ma trận; tổ chức cần thay bằng phiên bản thực tế đã kiểm thử. Không công bố một khoảng tương thích rộng hơn bằng chứng CI.

## 12. Kiểm soát bảo mật khi phát hành template

Template có thể thực thi action tạo repository, thay đổi cấu hình, mở pull request hoặc gọi API hệ thống. Do đó, versioning cũng phải giữ ổn định security contract:

- Không đưa token/secret vào skeleton hoặc default parameter.
- Dùng secret schema để khai báo dữ liệu bí mật cần có; không hiển thị secret trong form output hoặc task logs.
- Giới hạn action được đăng ký và quyền mà action có thể sử dụng.
- Kiểm tra permission cho task creation, task read/cancel, template parameters, steps và actions.
- Dùng SCM user credentials hoặc integration credentials theo chính sách tổ chức; không mặc định cấp quyền quá rộng.
- Kiểm tra repository target, namespace và environment trước khi thực hiện publish/deploy.
- Khi release mới thay đổi credential model, coi đó là thay đổi hợp đồng và công bố migration.

Template tags như `experimental`, `stable` hoặc `deprecated` chỉ giúp phân loại/hiển thị. Chúng không thay thế Permission Framework và không phải ranh giới bảo mật.

## 13. Vận hành release trong DEVOPS_BACKSTAGE

Một quy trình phát hành thực tế:

~~~mermaid
flowchart TD
    D["Đề xuất thay đổi template"] --> C["Phân loại tác động contract"]
    C --> V{"Breaking change?"}
    V -->|Không| M["Tăng MINOR/PATCH"]
    V -->|Có| N["Tạo major EntityRef mới"]
    M --> T["Validate + unit/dry-run"]
    N --> T
    T --> I["Integration test và build artifact"]
    I --> R{"Tất cả kiểm tra đạt?"}
    R -->|Không| F["Sửa lỗi / giữ release cũ"]
    R -->|Có| G["Gắn Git tag bất biến và changelog"]
    G --> P["Publish/refresh Catalog Template"]
    P --> O["Thông báo owner và người dùng"]
    O --> W["Theo dõi task và repository được tạo"]
    W --> X["Deprecate/retire bản cũ theo lịch"]
~~~

### 13.1. Release checklist

- [ ] Template có owner chịu trách nhiệm.
- [ ] Release version và compatibility contract đã được ghi.
- [ ] EntityRef và Git source tag/commit được xác định.
- [ ] Changelog nêu rõ added, changed, fixed và breaking changes.
- [ ] Form parameters không bị đổi ngoài dự kiến.
- [ ] Action IDs, input/output schemas và custom fields đã được kiểm tra.
- [ ] Dry run và integration test đã hoàn thành.
- [ ] Artifact đầu ra build/test/deploy được trong staging.
- [ ] Security/permission/secret handling đã được rà soát.
- [ ] Catalog location đã được refresh và template hiển thị đúng.
- [ ] Generated repository ghi nhận template provenance.
- [ ] Có kế hoạch rollback, support window và deprecation nếu cần.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Template cũ biến mất sau khi publish bản mới | Cùng EntityRef bị cập nhật nội dung hoặc location cũ bị gỡ | Dùng EntityRef riêng cho major version cần duy trì song song |
| Template hiển thị version sai | Annotation không được cập nhật cùng Git tag | Tạo release manifest và kiểm tra metadata trong CI |
| Người dùng không chạy được template sau nâng cấp Backstage | API version/action/custom field không tương thích | Kiểm tra ma trận Backstage/Scaffolder và migration |
| Template mới không xuất hiện trong Catalog | Location chưa được refresh hoặc Catalog chưa ingest | Refresh Location và kiểm tra processing errors |
| Template v2 phá repository cũ | Nghĩ template sẽ tự cập nhật repository đã sinh | Dùng PR automation/codemod/migration workflow riêng |
| Form không nhận input cũ | Parameter bị đổi tên, kiểu hoặc required | Giữ alias/default hoặc phát hành major mới |
| Step lỗi sau khi đổi custom action | Action ID/input/output không tương thích | Giữ contract cũ hoặc version hóa action |
| UI ẩn template deprecated nhưng API vẫn chạy | Chỉ lọc ở frontend | Dùng Scaffolder Permission Framework và retire source theo quy trình |
| Dry run tạo side effect | Custom action không xử lý `ctx.isDryRun` | Implement `supportsDryRun` và test action |
| Không truy nguyên được template đã tạo service | Không ghi release provenance | Thêm annotation/manifest vào repository output |

## 15. Nguyên tắc thiết kế cho DEVOPS_BACKSTAGE

1. **Tách schema version khỏi release version:** `apiVersion` là format; SemVer là quy ước của tổ chức.
2. **Giữ EntityRef ổn định có chủ đích:** dùng ref riêng cho major version khi cần song song.
3. **Định nghĩa compatibility contract:** form, action, generated repository, runtime, CI/CD và security đều thuộc hợp đồng.
4. **Không phá input đã công bố:** thêm optional/default trước khi cân nhắc field required.
5. **Version hóa action contract:** giữ ổn định action ID và output mà template khác đang dùng.
6. **Ghim source release:** dùng Git tag/commit bất biến để tái lập.
7. **Ghi provenance:** repository đầu ra cần biết template ref, release version và contract.
8. **Kiểm thử artifact, không chỉ YAML:** build, test, scan và deploy thử repository được sinh.
9. **Deprecate có thời hạn:** phát hành bản mới song song, cung cấp migration và ngày retire.
10. **Không nhầm UI filter với authorization:** permission phải được thực thi ở backend.
11. **Không kỳ vọng template tự nâng cấp code cũ:** dùng migration/PR automation riêng.
12. **Công bố đúng mức tương thích đã kiểm thử:** không hứa hỗ trợ phiên bản Backstage/action chưa được CI xác minh.

## 16. Bài thực hành định hướng

Giả sử DEVOPS_BACKSTAGE có template `nodejs-service-v1` đang tạo service Node.js 20, npm và GitHub Actions. Nhóm Platform muốn phát hành v2 dùng Node.js 24, pnpm, OpenTelemetry và pipeline deploy chuẩn mới.

Hãy thực hiện:

1. Ghi nhận EntityRef, Git source, release version và contract hiện tại của v1.
2. Xác định parameter/action/output và các file mà người dùng đang phụ thuộc.
3. Phân loại thay đổi: runtime, package manager và pipeline có breaking change hay không.
4. Tạo Template entity `nodejs-service-v2` với release `2.0.0`, giữ v1 hoạt động song song.
5. Ghim v1/v2 vào Git tag tương ứng và thêm annotation version/compatibility contract.
6. Bổ sung provenance vào `catalog-info.yaml` của repository được sinh.
7. Dùng Template Editor/dry-run để kiểm tra form và file output.
8. Chạy integration test publish vào organization thử nghiệm, build và deploy staging.
9. Viết changelog và migration guide cho repository được tạo từ v1.
10. Đánh dấu v1 là deprecated, công bố support window và theo dõi nhóm còn dùng v1.
11. Dùng permission policy nếu cần hạn chế việc tạo project mới từ v1 trước khi retire.
12. Xây workflow mở pull request nâng cấp Node.js, package manager và CI cho repository hiện hữu.

**Kết quả mong đợi:** người học có thể thiết kế chiến lược versioning cho Software Templates, phân biệt Template API version với release version, xác định breaking changes, công bố cam kết tương thích, phát hành nhiều phiên bản song song và xây lộ trình deprecation/migration an toàn cho người dùng.

## Tài liệu tham khảo

- [Backstage – Software Templates Overview](https://backstage.io/docs/features/software-templates/)
- [Backstage – Adding your own Templates](https://backstage.io/docs/features/software-templates/adding-templates/)
- [Backstage – Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage – Template Entity API](https://backstage.io/api/stable/interfaces/_backstage_plugin-scaffolder-common.index.TemplateEntityV1beta3.html)
- [Backstage – Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage – Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/)
- [Backstage – Authorizing Scaffolder Template Details](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage – Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Release and Versioning Policy](https://backstage.io/docs/overview/versioning-policy/)
