# Khởi tạo Backstage lab và quản lý cấu hình bằng Git

## 1. Mục tiêu bài thực hành

Trong module **DEVOPS_BACKSTAGE**, người học xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Bài thực hành này tập trung vào việc khởi tạo một Backstage lab có thể chạy local, quản lý cấu hình và các định nghĩa portal bằng Git, rồi chuẩn bị nền tảng để mở rộng sang plugin, công cụ DevOps và danh tính.

Một portal nội bộ thường phát triển nhanh từ một ứng dụng thử nghiệm thành điểm truy cập chung của nhiều đội. Nếu cấu hình chỉ tồn tại trên máy của một người, thay đổi khó review, khó tái tạo và dễ thất lạc khi nâng cấp. Nếu đưa secret hoặc cấu hình môi trường riêng vào Git, portal có thể vô tình làm lộ credential hoặc kết nối nhầm hệ thống.

Bài này xây dựng một quy trình có thể lặp lại:

1. Tạo ứng dụng Backstage từ bộ khởi tạo chính thức.
2. Chạy portal local và xác minh frontend/backend.
3. Đưa cấu hình không nhạy cảm vào Git.
4. Tách cấu hình theo môi trường và quản lý secret bên ngoài repository.
5. Khai báo Software Catalog bằng entity descriptor.
6. Chuẩn bị Software Template và TechDocs theo cấu trúc có thể review.
7. Kiểm tra cấu hình, tài liệu và catalog trước khi merge.
8. Thiết lập quy tắc review, ownership và bảo vệ nhánh.
9. Xác minh portal có thể được dựng lại từ repository sạch.

Sau bài học, người học có thể giải thích cấu trúc một Backstage app, khởi tạo và chạy lab, phân biệt cấu hình dùng chung với cấu hình riêng của môi trường, quản lý thay đổi bằng pull request, và chuẩn bị một catalog entry, template cùng TechDocs tối thiểu.

## 2. Kiến trúc lab và phạm vi thực hành

### 2.1. Thành phần của lab

Lab mô phỏng một tổ chức có nhóm Platform Engineering và một service tên Payments API. Portal cung cấp:

- **Software Catalog:** danh mục service, system, API, resource và owner.
- **Metadata ownership:** xác định nhóm chịu trách nhiệm, lifecycle và quan hệ phụ thuộc.
- **Software Templates:** tạo repository service mới theo chuẩn tổ chức.
- **TechDocs:** hiển thị tài liệu kỹ thuật gần source code.
- **Plugin surface:** nơi tích hợp thêm CI/CD, source control, Kubernetes hoặc công cụ quan sát.
- **Identity:** xác thực người dùng và ánh xạ danh tính vào nhóm/role.

Bài này tạo app local và chuẩn bị file cấu hình, catalog descriptor, skeleton template và tài liệu. Việc kết nối hệ thống doanh nghiệp thật cần endpoint, quyền và secret do tổ chức cấp; không dùng credential production trong lab.

### 2.2. Sơ đồ kiến trúc

~~~mermaid
flowchart TB
    Dev["Developer"] --> Portal["Backstage Web App"]
    Portal --> Backend["Backstage Backend"]
    Backend --> Catalog["Software Catalog"]
    Backend --> Scaffolder["Software Templates"]
    Backend --> Docs["TechDocs"]
    Backend --> Identity["Identity Provider"]
    Backend --> Integrations["Git / CI / Kubernetes plugins"]
    Git["Git repository"] --> Config["app-config and catalog metadata"]
    Git --> Template["templates/"]
    Git --> Documentation["docs/ and mkdocs.yml"]
    Config --> Backend
    Template --> Scaffolder
    Documentation --> Docs
~~~

Backstage app là một ứng dụng web có frontend và backend. Các plugin được tích hợp vào app, trong khi catalog entity, template, TechDocs source và cấu hình có thể được quản lý trong một hoặc nhiều repository Git tùy mô hình tổ chức.

### 2.3. Quy ước lab

Dùng các giá trị giả lập:

| Thành phần | Giá trị trong lab |
|---|---|
| Portal | backstage-lab |
| Tổ chức | Example Engineering |
| Nhóm sở hữu | platform-engineering |
| Service mẫu | payments-api |
| System | commerce |
| Môi trường | local development |
| Repository | backstage-lab |
| Port frontend thường dùng | 3000 |
| Port backend thường dùng | 7007 |

Các port là mặc định thường gặp trong app template; kiểm tra cấu hình được sinh ra nếu project của bạn dùng giá trị khác.

## 3. Chuẩn bị môi trường phát triển

### 3.1. Công cụ cần có

- Git.
- Node.js phiên bản LTS được phiên bản Backstage đã chọn hỗ trợ.
- Corepack hoặc Yarn theo package manager của project.
- Trình soạn thảo hỗ trợ TypeScript, YAML và Markdown.
- Terminal.
- Trình duyệt web hiện đại.

Docker hữu ích khi lab cần database, identity provider hoặc dependency giả lập. Không bắt buộc để chạy portal local cơ bản.

### 3.2. Kiểm tra phiên bản

Trước khi tạo app, kiểm tra môi trường:

~~~bash
node --version
corepack --version
yarn --version
git --version
~~~

Không chọn Node version chỉ dựa trên máy cá nhân đang cài. Đọc yêu cầu engines và package manager của template Backstage sẽ dùng. Ghi phiên bản Node, Yarn và Backstage vào tài liệu lab để các thành viên tái tạo cùng môi trường.

### 3.3. Cố định toolchain

Một repository dùng chung nên xác định phiên bản Node và package manager. Có thể dùng file cấu hình Node version của tổ chức và trường packageManager trong package manifest nếu template hỗ trợ.

Không nâng đồng thời Node, Yarn, Backstage packages và plugin versions trong một thay đổi lớn nếu chưa có lý do. Khi dependency thay đổi, giữ lockfile trong Git để các lần cài đặt có thể tái lập.

### 3.4. Kiểm tra quyền truy cập

Nếu tạo repository trên Git hosting, cần quyền tạo repository và cấu hình branch protection. Nếu chỉ thực hành local, có thể tạo repository Git cục bộ trước rồi kết nối remote sau.

Không đưa access token vào lệnh shell được lưu trong history, file README hoặc output CI. Dùng credential manager hoặc secret store phù hợp.

## 4. Tạo Backstage application

### 4.1. Khởi tạo từ app scaffolder

Backstage cung cấp công cụ tạo app ban đầu. Tại thư mục làm việc:

~~~bash
npx @backstage/create-app@latest
~~~

Khi công cụ hỏi tên ứng dụng, nhập **backstage-lab**. Bộ khởi tạo sẽ tạo cấu trúc project, dependencies, app package và backend package theo phiên bản hiện hành.

Đối với lab dùng chung hoặc môi trường có yêu cầu tái lập, ghi lại phiên bản generator đã dùng. Nếu cần tái tạo chính xác, dùng phiên bản generator đã được nhóm phê duyệt thay vì luôn lấy latest.

### 4.2. Cấu trúc project điển hình

Một Backstage app thường có cấu trúc gần như sau; tên thư mục có thể thay đổi theo template và phiên bản:

~~~text
backstage-lab/
  app-config.yaml
  app-config.local.yaml
  catalog-info.yaml
  package.json
  yarn.lock
  packages/
    app/
      src/
        App.tsx
        components/
    backend/
      src/
        index.ts
  plugins/
  examples/
  README.md
  .gitignore
~~~

Ý nghĩa chính:

- app-config.yaml: cấu hình mặc định dùng chung.
- app-config.local.yaml: cấu hình riêng cho máy phát triển nếu project được cấu hình nạp file này.
- packages/app: frontend app và các route/plugin được gắn vào giao diện.
- packages/backend: backend app và backend plugin.
- plugins: plugin nội bộ hoặc plugin được phát triển cùng repository.
- examples: entity mẫu hoặc nội dung tham khảo.
- yarn.lock: khóa dependency để cài đặt tái lập.
- catalog-info.yaml: metadata của chính portal nếu repository đăng ký nó vào catalog.

Không giả định mọi file đều có sẵn. Đọc cấu trúc do generator tạo ra và giữ các convention của phiên bản project.

### 4.3. Cài dependencies

Đi vào thư mục app và dùng package manager được project khai báo:

~~~bash
cd backstage-lab
yarn install
~~~

Nếu project dùng Yarn phiên bản mới, CI có thể dùng chế độ immutable install để phát hiện lockfile không đồng bộ. Chọn cú pháp theo Yarn release đã pin trong repository.

Nếu cài đặt thất bại, kiểm tra Node version, package manager, registry, proxy và lỗi native dependency trước khi thay đổi package version.

### 4.4. Chạy portal local

~~~bash
yarn dev
~~~

Mở địa chỉ frontend được terminal hiển thị, thường là http://localhost:3000. Backend thường lắng nghe cổng 7007 trong template tiêu chuẩn.

Xác minh:

- Trang portal tải được.
- Frontend gọi được backend.
- Catalog page hiển thị được.
- Không có lỗi cấu hình nghiêm trọng trong terminal.
- Backend không lộ stack trace hoặc secret lên giao diện.
- Có thể dừng app bằng thao tác interrupt trong terminal.

Nếu app không khởi động, kiểm tra port conflict, Node version, dependencies và config parsing trước khi sửa plugin.

## 5. Quản lý cấu hình bằng Git

### 5.1. Nguyên tắc config as code

Cấu hình ảnh hưởng hành vi portal cần được review và có lịch sử thay đổi. Repository nên chứa:

- Cấu hình mặc định không nhạy cảm.
- Cấu hình theo môi trường không chứa secret.
- Catalog locations và entity descriptors.
- Software Template definitions.
- TechDocs source và mkdocs configuration.
- Plugin registration và permission policy.
- Tài liệu vận hành, owner và quyết định kiến trúc.

Git cung cấp lịch sử, diff, review, rollback và khả năng tái tạo. Git không phải secret manager. Không commit password, OAuth client secret, signing key, token, private key hoặc credential database.

### 5.2. Khởi tạo repository

Nếu generator chưa tạo Git repository:

~~~bash
git init
git status
git add .
git commit -m "chore: initialize Backstage lab"
~~~

Trước khi add, xem .gitignore và kiểm tra file cấu hình local, cache, build output, log và secret. Không dùng git add -f để ép file local hoặc secret vào repository.

### 5.3. Phân chia cấu hình

Một cách tổ chức phổ biến:

| File | Mục đích | Có commit? |
|---|---|---|
| app-config.yaml | Cấu hình mặc định không nhạy cảm | Có |
| app-config.production.yaml | Cấu hình production không chứa secret | Có |
| app-config.local.yaml | Cấu hình riêng máy phát triển | Thường không |
| app-config.<environment>.yaml | Overlay theo môi trường | Có nếu không chứa secret |
| .env hoặc file secret local | Giá trị nhạy cảm cho máy cá nhân | Không |
| catalog-info.yaml | Metadata entity của repository | Có |
| templates/** | Định nghĩa template | Có |
| docs/**, mkdocs.yml | Tài liệu TechDocs | Có |

Backstage config loader có thể ghép nhiều config file theo thứ tự được truyền khi khởi chạy. Không giả định mọi file overlay tự động được nạp trong mọi lệnh; kiểm tra script start và cấu hình deployment của app.

### 5.4. Ví dụ app-config.yaml tối thiểu

Ví dụ sau minh họa cấu hình local cơ bản. Điều chỉnh theo config schema và plugin đang cài:

~~~yaml
app:
  title: Backstage Lab
  baseUrl: http://localhost:3000

organization:
  name: Example Engineering

backend:
  baseUrl: http://localhost:7007
  listen:
    port: 7007
  cors:
    origin: http://localhost:3000
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true

catalog:
  rules:
    - allow: [Component, System, API, Resource, Location, Group, User]

techdocs:
  builder: local
  generator:
    runIn: local
  publisher:
    type: local
~~~

Đây là cấu hình minh họa cho lab. Cấu hình backend CORS, CSP, auth, catalog provider và TechDocs cần khớp phiên bản plugin thực tế. Không mở origin thành wildcard trong production chỉ để khắc phục lỗi CORS.

### 5.5. Tách config theo môi trường

Cấu hình chung nên giữ giá trị mặc định an toàn. Overlay môi trường chỉ thay đổi những gì thực sự khác:

- Base URL của portal.
- Backend URL.
- CORS origin.
- Catalog provider endpoint.
- TechDocs publisher.
- Auth provider.
- Integrations.
- Logging/observability.
- Feature hoặc plugin settings.

Không copy toàn bộ app-config vào từng môi trường nếu chỉ một vài field khác nhau. Config trùng lặp dễ drift và làm một môi trường bỏ lỡ bản sửa bảo mật.

### 5.6. Secret bằng environment variable hoặc secret manager

Khi config cần secret, dùng tham chiếu environment variable theo cú pháp cấu hình được Backstage hỗ trợ và inject giá trị từ môi trường triển khai. Không ghi giá trị secret thật vào ví dụ hoặc Git.

~~~yaml
integrations:
  github:
    - host: github.com
      token: <GITHUB_TOKEN_FROM_SECRET_STORE>
~~~

Placeholder trong ví dụ phải được thay bằng cơ chế tham chiếu secret thực tế của runtime, không phải chuỗi literal. Tên biến và cách inject cần nhất quán giữa local, CI và production.

Các quy tắc:

- Secret không nằm trong Git history.
- Secret không xuất hiện trong CI log hoặc config dump.
- Mỗi môi trường dùng credential riêng.
- Cấp quyền tối thiểu cho token.
- Có rotation và revoke.
- Không chia sẻ token cá nhân cho service runtime.
- Nếu secret đã commit, xóa khỏi file là chưa đủ; cần revoke/rotate và xử lý lịch sử theo quy trình security.

### 5.7. Git workflow cho thay đổi config

Một thay đổi config nên đi theo luồng:

1. Tạo branch từ main.
2. Chỉnh app-config, catalog descriptor hoặc plugin config.
3. Chạy config validation và lint.
4. Chạy app/test phù hợp.
5. Review diff, đặc biệt URL, CORS, auth, catalog locations và quyền.
6. Mở pull request.
7. CODEOWNERS hoặc owner nhóm Platform review.
8. Merge sau khi checks pass.
9. Deploy cấu hình từ commit đã được phê duyệt.
10. Theo dõi portal và lưu release reference.

Không chỉnh trực tiếp production config trên server rồi quên đưa thay đổi về Git. Nếu có emergency change, phải tạo commit/hotfix và reconcile để Git tiếp tục là nguồn chuẩn.

## 6. Xác thực và kiểm tra cấu hình

### 6.1. Config schema

Backstage và plugin khai báo schema cho cấu hình của mình. Sai key, sai kiểu dữ liệu hoặc thiếu required field có thể làm backend không khởi động hoặc plugin không hoạt động.

Trước khi merge:

- Kiểm tra YAML parse.
- Kiểm tra schema config của app/plugin.
- Kiểm tra required value theo environment.
- Kiểm tra URL và port.
- Kiểm tra CORS/CSP.
- Kiểm tra không có secret literal.
- Kiểm tra config overlay được nạp đúng thứ tự.

Có thể dùng lệnh config check của Backstage CLI nếu phiên bản project cung cấp:

~~~bash
yarn backstage-cli config:check
~~~

Kiểm tra lệnh có trong CLI của project đang dùng và chạy trong thư mục phù hợp. Nếu CLI báo plugin schema hoặc config path không hợp lệ, xử lý nguyên nhân thay vì bỏ qua check.

### 6.2. Kiểm tra cấu hình hiệu lực

Trong môi trường phát triển, xác minh app thực sự nhận đúng config file và environment. Nếu cần in config để debug, thực hiện trong môi trường an toàn, lọc/redact secret và không lưu output vào CI log.

Không dùng config dump chứa secret làm artifact chia sẻ. Kiểm tra cả config precedence để tránh local override che lỗi trong file dùng chung.

### 6.3. Kiểm tra startup

Sau khi config thay đổi:

1. Khởi động backend.
2. Xem log startup.
3. Kiểm tra plugin đã được khởi tạo.
4. Mở frontend.
5. Kiểm tra request tới backend.
6. Mở Catalog và trang liên quan.
7. Xác minh không có lỗi authorization hoặc integration.
8. Kiểm tra health endpoint theo hướng dẫn của app.

Một app khởi động được không đồng nghĩa mọi integration đã kết nối thành công. Test từng plugin hoặc catalog provider riêng.

## 7. Đưa Software Catalog vào Git

### 7.1. Entity descriptor là gì?

Software Catalog lưu metadata về phần mềm và quan hệ của nó. Entity descriptor thường là YAML file tên catalog-info.yaml được đặt trong repository của component hoặc được cung cấp qua catalog location.

Một entity cần định danh, loại, metadata và spec theo schema của kind. Owner nên tham chiếu tới một User hoặc Group entity hợp lệ.

### 7.2. Ví dụ Component payments-api

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán cho hệ thống commerce
  annotations:
    github.com/project-slug: example-org/payments-api
    backstage.io/techdocs-ref: dir:.
  tags:
    - payments
    - backend
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-engineering
  system: commerce
  dependsOn:
    - resource:default/payments-database
~~~

Ví dụ yêu cầu Group, System và Resource được đăng ký trong catalog. Nếu các reference chưa tồn tại hoặc sai namespace, catalog có thể hiển thị relation unresolved.

### 7.3. Khai báo Group và System

Một nhóm sở hữu cần có entity Group hợp lệ. Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-engineering
  description: Nhóm xây dựng và vận hành developer platform
spec:
  type: team
  profile:
    displayName: Platform Engineering
  children: []
~~~

System mô tả tập hợp component có mục đích chung:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce
  description: Hệ thống thương mại điện tử
spec:
  owner: group:default/platform-engineering
~~~

Nếu dùng Identity Provider hoặc organizational catalog provider, xác định rõ nguồn chuẩn của User/Group. Tránh khai báo trùng entity thủ công với dữ liệu đồng bộ từ IdP.

### 7.4. Đăng ký location

Có thể đăng ký entity qua Catalog UI trong lab hoặc cấu hình catalog location trỏ tới file/repository đã được phê duyệt. Với môi trường thật, ưu tiên source control là nguồn chuẩn và giới hạn ai có quyền đăng ký location.

Catalog location chỉ nên trỏ tới repository tin cậy. Không cho phép người dùng tùy ý đăng ký URL bên ngoài nếu policy không cho phép; điều đó có thể đưa entity hoặc nguồn dữ liệu không được kiểm soát vào portal.

### 7.5. Metadata ownership phải có trách nhiệm thật

Owner không nên là tên cá nhân rời rạc hoặc nhóm không tồn tại. Cần:

- Group có owner và membership được duy trì.
- Component có owner rõ.
- System có owner.
- Lifecycle đúng với trạng thái thực.
- Relation phụ thuộc phản ánh kiến trúc.
- Metadata được cập nhật khi team hoặc service thay đổi.

Catalog chỉ hữu ích khi dữ liệu được duy trì và có quy trình review.

## 8. Chuẩn bị Software Template

### 8.1. Template giải quyết vấn đề gì?

Software Template giúp developer tạo service theo chuẩn tổ chức mà không phải tự nhớ mọi bước:

- Tạo repository từ skeleton.
- Tạo cấu trúc source và tài liệu.
- Thêm catalog-info.yaml.
- Thêm pipeline mẫu.
- Áp dụng owner, lifecycle và system.
- Đăng ký component vào catalog.

Template không nên nhúng token hoặc quyền quản trị. Các action publish cần được cấu hình với identity backend có scope phù hợp.

### 8.2. Cấu trúc template

~~~text
templates/
  node-service/
    template.yaml
    skeleton/
      catalog-info.yaml
      package.json
      README.md
      mkdocs.yml
      docs/
        index.md
~~~

Template descriptor mô tả form, input validation và các bước scaffolder. Skeleton chứa file được render để tạo repository mới.

### 8.3. Ví dụ Template descriptor tối thiểu

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service
  title: Node.js Service
  description: Tạo service Node.js theo chuẩn nội bộ
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Thông tin service
      required:
        - name
        - owner
      properties:
        name:
          title: Tên service
          type: string
          pattern: '^[a-z0-9-]+$'
        owner:
          title: Nhóm sở hữu
          type: string
          ui:field: OwnerPicker
  steps:
    - id: fetch
      name: Tạo source từ skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: payments-api
  output:
    text:
      - title: Source đã được tạo
        content: Kiểm tra output của scaffolder và đăng ký repository vào catalog.
~~~

Đây là skeleton để minh họa cấu trúc, không phải template publish hoàn chỉnh. Trong template thật, giá trị đầu vào phải được truyền từ parameters, validate, rồi dùng action publish repository và catalog register đã được cài đặt, cấu hình và cấp quyền. Không hardcode tên service như ví dụ vào template production.

### 8.4. Guardrails cho template

- Validate tên repository và namespace.
- Owner phải là Group được phép.
- Chỉ publish tới organization/repository host allowlist.
- Không cho người dùng nhập tùy ý URL action hoặc script.
- Không đưa secret vào skeleton.
- Không cho template tạo quyền admin.
- Gắn catalog-info.yaml và TechDocs annotation đúng.
- Ghi version/template owner.
- Test template bằng repository thử nghiệm trước khi publish cho toàn tổ chức.

## 9. Chuẩn bị TechDocs

### 9.1. Tài liệu gần source code

TechDocs biến tài liệu Markdown trong repository thành site được Backstage hiển thị. Cách làm này giúp tài liệu đi cùng thay đổi code và có thể review bằng pull request.

Một cấu trúc thường gặp:

~~~text
payments-api/
  catalog-info.yaml
  mkdocs.yml
  docs/
    index.md
    architecture.md
    operations.md
    troubleshooting.md
~~~

### 9.2. Cấu hình mkdocs.yml

~~~yaml
site_name: Payments API
nav:
  - Tổng quan: index.md
  - Kiến trúc: architecture.md
  - Vận hành: operations.md
  - Xử lý sự cố: troubleshooting.md
plugins:
  - techdocs-core
~~~

Nội dung docs phải có owner, hướng dẫn chạy local, dependency, dashboard, alert và quy trình recovery. Không đưa secret, private endpoint không cần thiết hoặc dữ liệu khách hàng vào tài liệu.

### 9.3. Annotation catalog

Component cần annotation TechDocs trỏ tới source docs. Trong ví dụ ở mục Catalog, annotation dir:. cho biết tài liệu nằm cùng repository và được lấy theo cách phù hợp với publisher/build pipeline đã cấu hình.

Đảm bảo TechDocs generator, publisher và backend reader cùng sử dụng storage location đúng. Local publisher tiện cho lab nhưng không nên mặc định dùng cho production nhiều replica nếu không có storage chia sẻ và retention phù hợp.

### 9.4. Build và kiểm tra tài liệu

- Kiểm tra Markdown links.
- Kiểm tra navigation.
- Build TechDocs bằng generator được project cấu hình.
- Kiểm tra plugin TechDocs hiển thị index và reader.
- Kiểm tra quyền đọc tài liệu nếu có nội dung nội bộ.
- Kiểm tra artifact được publish đúng location.

Không đánh dấu tài liệu hoàn tất chỉ vì Markdown tồn tại trong Git; cần xác minh build và portal đọc được.

## 10. Identity và tích hợp công cụ DevOps

### 10.1. Authentication khác ownership

Authentication xác định người dùng là ai. Catalog ownership mô tả team chịu trách nhiệm về component. Hai thứ liên quan nhưng không thay thế nhau.

Một người đăng nhập thành công chưa chắc được phép chạy mọi template hoặc xem mọi dữ liệu. Một Group trong catalog cũng không tự động chứng minh thành viên của IdP nếu chưa có cơ chế đồng bộ/mapping.

### 10.2. Chuẩn bị identity provider

Trong lab:

- Dùng provider development phù hợp với template hoặc IdP sandbox.
- Tạo user/group test.
- Xác minh identity mapping và namespace.
- Không dùng guest access trong production.
- Không đưa client secret vào Git.
- Kiểm tra session, logout và callback URL.

Khi tích hợp OIDC hoặc provider khác, dùng module provider tương ứng với phiên bản Backstage và cấu hình backend đã cài. Kiểm tra redirect URI, issuer, audience, client ID, secret và claim mapping.

### 10.3. Tích hợp Git hosting

Git integration có thể hỗ trợ đọc repository, import catalog, publish template và hiển thị liên kết source. Token nên:

- Thuộc service account hoặc app identity.
- Có quyền tối thiểu.
- Giới hạn organization/repository nếu có thể.
- Được lưu trong secret manager.
- Có expiration/rotation.
- Không dùng token cá nhân của developer cho runtime.

### 10.4. Tích hợp CI/CD và Kubernetes

Plugin CI/CD có thể hiển thị pipeline status; Kubernetes plugin có thể hiển thị workload metadata. Trước khi bật:

- Xác định API endpoint và authentication.
- Cấp quyền read-only khi chỉ cần quan sát.
- Hạn chế namespace/cluster.
- Tránh expose Secret hoặc workload environment.
- Bật audit.
- Kiểm tra thông tin nhạy cảm không xuất hiện trong UI.
- Xác định hành động nào chỉ hiển thị và hành động nào có thể thay đổi hệ thống.

Portal là mặt phẳng truy cập tập trung. Một plugin có quyền rộng có thể làm tăng blast radius; cấp quyền cho backend plugin theo least privilege.

## 11. Plugin extension và cấu trúc frontend/backend

### 11.1. Plugin gồm những gì?

Một plugin Backstage có thể bao gồm frontend, backend, API contract, config schema và permission integration. Không phải plugin nào cũng cần backend; không phải plugin frontend nào cũng được phép gọi trực tiếp hệ thống bên ngoài.

Tạo plugin theo CLI và convention của phiên bản app. Giữ code plugin tách biệt để có thể test, review và nâng cấp độc lập.

### 11.2. Frontend route và entity page

Plugin frontend thường được gắn vào route của app hoặc tab/entity page. Khi thêm plugin:

- Kiểm tra package version tương thích.
- Import đúng extension.
- Đăng ký route.
- Kiểm tra navigation.
- Kiểm tra permission/visibility.
- Kiểm tra empty/loading/error states.
- Không đưa credential vào frontend bundle.

### 11.3. Backend plugin

Backend plugin là nơi tích hợp secret, service credentials, API và policy. Cần:

- Dùng config schema.
- Xác thực caller.
- Kiểm tra authorization.
- Giới hạn outbound network.
- Timeout/retry có kiểm soát.
- Redact log.
- Không expose raw secret hoặc internal stack trace.
- Có health/metrics phù hợp.

### 11.4. Quy trình review plugin

1. Xác định use case và owner.
2. Kiểm tra plugin source, license và maintenance.
3. Kiểm tra dependency compatibility.
4. Review permission và outbound calls.
5. Kiểm tra config schema.
6. Chạy unit/integration tests.
7. Test trong lab.
8. Thêm docs và runbook.
9. Merge qua pull request.
10. Theo dõi sau deploy.

## 12. CI checks cho repository Backstage

### 12.1. Những kiểm tra nên có

- Install dependencies từ lockfile.
- TypeScript compile/type check.
- Lint.
- Unit tests.
- Config schema check.
- YAML parse.
- Catalog entity validation.
- Template validation.
- TechDocs build.
- Dependency/security scan theo policy.
- Build frontend/backend.
- Secret scanning.

Không nhất thiết mọi check phải chạy ở mọi commit nếu chi phí lớn. Có thể tách fast checks cho pull request và full build cho merge/release.

### 12.2. Pipeline mẫu ở mức khái niệm

~~~yaml
name: backstage-checks
on:
  pull_request:
    branches: [main]
jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Node
        uses: actions/setup-node@v4
        with:
          node-version-file: .nvmrc
      - name: Enable package manager
        run: corepack enable
      - name: Install dependencies
        run: yarn install --immutable
      - name: Lint
        run: yarn lint
      - name: Unit tests
        run: yarn test --watchAll=false
      - name: Backstage config validation
        run: yarn backstage-cli config:check
~~~

Pipeline này là mẫu tham khảo. Điều chỉnh theo Node/Yarn và scripts được tạo trong repository. Một số project có script test hoặc build khác nhau. Không copy pipeline vào production mà chưa xác minh action versions, permissions, package manager và secret exposure.

### 12.3. Branch protection

Nhánh chính nên yêu cầu:

- Pull request.
- Review từ owner.
- Required status checks.
- Không force push tùy tiện.
- Không commit trực tiếp từ bot không được kiểm soát.
- CODEOWNERS cho app-config, catalog, templates và permission policy.
- Audit cho thay đổi cấu hình production.

Ví dụ CODEOWNERS ở mức ý tưởng:

~~~text
/app-config*.yaml        @example-org/platform-engineering
/catalog/                @example-org/platform-engineering
/templates/              @example-org/platform-engineering
/packages/backend/       @example-org/platform-engineering
~~~

Thay organization/team bằng team slug thực tế và kiểm tra Git hosting có bật CODEOWNERS review.

## 13. Quản lý thay đổi và rollback cấu hình

### 13.1. Config change là release change

Thay đổi app-config có thể làm portal không khởi động, mất catalog source hoặc mở rộng quyền. Vì vậy config cần:

- Diff review.
- Schema validation.
- Owner approval.
- Environment scope.
- Release reference.
- Post-deploy verification.
- Rollback commit hoặc config revision.

### 13.2. Rollback bằng Git

Nếu thay đổi config gây lỗi:

1. Xác định commit gây lỗi.
2. Kiểm tra impact và secret rotation.
3. Revert commit hoặc tạo hotfix đã review.
4. Chạy lại validation.
5. Deploy config revision đã được phê duyệt.
6. Xác minh backend startup và plugin behavior.
7. Ghi incident/release evidence.

Không dùng Git revert để khôi phục secret đã bị lộ; secret cần revoke/rotate riêng.

### 13.3. Tránh config drift

Config drift xuất hiện khi local, staging và production có giá trị khác nhau ngoài ý muốn. Giảm drift bằng:

- Shared defaults.
- Environment overlays nhỏ.
- Secret injection ngoài Git.
- Versioned config.
- CI validation.
- Runtime config inventory.
- Periodic diff giữa desired và actual.
- Không chỉnh trực tiếp trên server nếu không có reconciliation.

## 14. Bài thực hành: dựng portal và quản lý config qua pull request

### Mục tiêu

Tạo Backstage app local, đưa cấu hình cơ bản vào Git, đăng ký một Component và Group, chuẩn bị template skeleton và TechDocs, rồi thực hành thay đổi config qua branch/PR.

### Chuẩn bị

- Node LTS phù hợp với Backstage release đã chọn.
- Corepack/Yarn theo project.
- Git.
- Backstage app mới.
- Repository local hoặc Git hosting sandbox.
- User/group giả lập.
- Không dùng secret production.

### Bước 1 — Khởi tạo app

1. Chạy create-app.
2. Đặt tên backstage-lab.
3. Cài dependencies.
4. Chạy yarn dev.
5. Mở portal.
6. Kiểm tra frontend/backend và terminal log.
7. Ghi Node/Yarn/Backstage version vào lab README.

### Bước 2 — Đưa config vào Git

1. Kiểm tra app-config.yaml.
2. Tạo cấu hình local nếu cần và xác nhận file đó được ignore.
3. Tách base URL, CORS và plugin settings theo môi trường.
4. Xóa secret literal khỏi config.
5. Thêm README mô tả biến môi trường cần có.
6. Chạy config check.
7. Khởi động lại app và xác minh config được nạp.
8. Commit cấu hình không nhạy cảm.

### Bước 3 — Tạo catalog entity

1. Tạo Group platform-engineering.
2. Tạo System commerce.
3. Tạo Component payments-api.
4. Gán owner và system.
5. Thêm annotation repository và TechDocs.
6. Đăng ký catalog location.
7. Kiểm tra entity page và relations.
8. Sửa reference nếu owner/system unresolved.

### Bước 4 — Chuẩn bị Software Template

1. Tạo thư mục templates/node-service.
2. Tạo template.yaml.
3. Tạo skeleton gồm README, package manifest và catalog-info.
4. Thêm owner input và validation.
5. Kiểm tra action publish/register đã được cấu hình trong lab.
6. Chạy thử template với repository sandbox.
7. Xác minh component được tạo và xuất hiện trong catalog.

Nếu chưa cấu hình publisher action, dừng ở bước validate form và fetch skeleton; không giả định template đã publish repository thành công.

### Bước 5 — Chuẩn bị TechDocs

1. Tạo docs/index.md và operations.md.
2. Tạo mkdocs.yml.
3. Thêm TechDocs annotation vào Component.
4. Chạy generator/build theo cấu hình lab.
5. Xác minh docs được publish và hiển thị trong portal.
6. Kiểm tra links và navigation.

### Bước 6 — Thực hành Git review

1. Tạo branch feature/catalog-and-docs.
2. Thay đổi description hoặc owner của component.
3. Chạy YAML/config validation.
4. Xem git diff.
5. Mở pull request.
6. Yêu cầu owner review.
7. Merge sau khi checks pass.
8. Xác minh portal phản ánh metadata mới.
9. Nếu cấu hình gây lỗi, revert trong branch riêng và kiểm tra lại.

### Bảng ghi kết quả

| Hạng mục | Bằng chứng | Kết quả |
|---|---|---|
| App khởi động | Terminal và portal URL |  |
| Toolchain | Node/Yarn version |  |
| Config được quản lý bằng Git | Commit và diff |  |
| Secret không nằm trong Git | Secret scan/review |  |
| Catalog Group/System/Component | Entity page và relations |  |
| Owner metadata | Group reference hợp lệ |  |
| Template | Form và skeleton output |  |
| TechDocs | Build và portal reader |  |
| CI checks | Pipeline result |  |
| Config rollback | Revert commit và portal health |  |

### Câu hỏi phân tích

- Vì sao cấu hình dùng chung cần được quản lý bằng Git?
- Những file nào nên commit và file nào phải ignore?
- Vì sao Git không thay thế secret manager?
- Làm thế nào tránh app-config.local che lỗi ở cấu hình dùng chung?
- Catalog owner cần tham chiếu tới entity nào?
- Vì sao Group trong catalog không tự động đồng nghĩa với membership trong IdP?
- Template nên giới hạn repository host và owner ra sao?
- TechDocs build thành công nhưng portal không hiển thị thì cần kiểm tra gì?
- Plugin backend cần quyền gì để gọi hệ thống bên ngoài?
- Khi config production lỗi, quy trình rollback và secret rotation khác nhau thế nào?

### Tiêu chí hoàn thành

- Backstage app được tạo và chạy local.
- Toolchain và lockfile được ghi nhận.
- Config không nhạy cảm được quản lý bằng Git.
- Local secret/config không bị commit.
- Config validation và startup check đạt.
- Catalog có Group, System và Component với owner hợp lệ.
- Template skeleton có thể validate và tạo source mẫu.
- TechDocs build và hiển thị trong portal.
- Git pull request có review và checks.
- Có thể rollback config bằng commit/revert và xác minh portal hoạt động.

## 15. Troubleshooting thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| App không start | Node/Yarn không tương thích hoặc config sai | Version, terminal log, config check |
| Port đã được dùng | App khác chiếm cổng | Kiểm tra process và port mapping |
| Frontend không gọi backend | Base URL/CORS/backend chưa chạy | Browser network, backend log |
| Catalog entity không xuất hiện | Location chưa đăng ký hoặc parse lỗi | Catalog processing status và YAML |
| Owner unresolved | Group/User chưa có trong catalog hoặc sai namespace | Entity reference và org provider |
| Template không chạy | Action chưa cài/cấu hình hoặc input sai | Scaffolder task log |
| Template publish bị từ chối | Token thiếu quyền hoặc host không allowlist | Backend log và integration scope |
| TechDocs trống | Annotation, generator hoặc publisher sai | TechDocs build log và entity annotation |
| Git CI khác local | Toolchain/lockfile/config drift | Node/Yarn version và env overlay |
| Secret bị thiếu runtime | Environment variable chưa được inject | Secret store và deployment environment |
| Plugin không hiển thị | Chưa gắn route/extension hoặc version mismatch | App route registration và package tree |
| CORS bị chặn | Origin không khớp cấu hình | Browser console và backend CORS config |

Không sửa bằng cách tắt toàn bộ security policy hoặc mở wildcard origin. Xác định đúng lớp gây lỗi và thay đổi nhỏ nhất cần thiết.

## 16. Checklist trước khi chia sẻ Backstage lab

### Toolchain và source

- [ ] Node version tương thích với Backstage release.
- [ ] Package manager và lockfile được pin.
- [ ] README có hướng dẫn cài đặt/chạy.
- [ ] Project có thể cài từ repository sạch.
- [ ] Không commit cache, build output hoặc local state.

### Configuration

- [ ] app-config dùng chung không chứa secret.
- [ ] Local config được ignore.
- [ ] Environment overlay được nạp có chủ đích.
- [ ] CORS/CSP giới hạn theo môi trường.
- [ ] Config schema validation được chạy.
- [ ] Không log config chứa secret.

### Catalog và Templates

- [ ] Entity có name/kind/spec hợp lệ.
- [ ] Owner Group tồn tại và có trách nhiệm.
- [ ] System/Resource relations hợp lệ.
- [ ] Catalog location là nguồn tin cậy.
- [ ] Template có owner, validation và host allowlist.
- [ ] Template không chứa credential.

### TechDocs và Plugins

- [ ] mkdocs.yml và docs được quản lý bằng Git.
- [ ] TechDocs build và reader hoạt động.
- [ ] Plugin version tương thích.
- [ ] Backend plugin dùng least privilege.
- [ ] Log và UI không lộ dữ liệu nhạy cảm.

### Git và vận hành

- [ ] Pull request yêu cầu review.
- [ ] CODEOWNERS/branch protection được cấu hình.
- [ ] CI có lint/test/config validation.
- [ ] Có quy trình rollback config.
- [ ] Secret có rotation và owner.
- [ ] Handover có dashboard/runbook nếu lab được triển khai dùng chung.

## 17. Tự đánh giá

Người học hoàn thành bài khi có thể dựng lại Backstage lab từ repository, giải thích cấu hình nào được quản lý bằng Git và cấu hình nào phải lấy từ secret store, đăng ký catalog entity có ownership hợp lệ, validate template và build TechDocs.

**Sai lầm cần tránh:** commit local config hoặc secret; dùng token cá nhân lâu dài cho backend; thay đổi trực tiếp cấu hình production ngoài Git; bỏ qua config schema; khai báo owner không tồn tại; mở catalog location tùy ý; cho template publish tới host không kiểm soát; và xem portal khởi động thành công là bằng chứng mọi plugin/integration đã hoạt động.

Kết quả cuối cùng là một Backstage lab có thể tái tạo, review và mở rộng: cấu hình được version hóa, secret nằm ngoài Git, metadata có owner, template có guardrail, TechDocs đi cùng source và các tích hợp được bổ sung qua quy trình có kiểm soát.

