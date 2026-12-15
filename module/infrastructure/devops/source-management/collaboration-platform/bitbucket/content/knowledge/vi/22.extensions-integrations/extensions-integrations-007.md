# Phân biệt mô hình mở rộng Forge trên Cloud và plugin Data Center

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, các nhóm phát triển tổ chức cộng tác bằng workspace, repository Git, quyền truy cập, branch, pull request (PR), code review, merge checks, Pipelines, webhook và runner. Khi các chức năng có sẵn chưa đủ — ví dụ hiển thị đánh giá chất lượng trong PR, thêm trang quản trị nội bộ, áp dụng merge policy hoặc tự động phản hồi một sự kiện — nhóm có thể cần **mở rộng Bitbucket**.

Điểm quan trọng là **Bitbucket Cloud và Bitbucket Data Center dùng mô hình ứng dụng khác nhau**. Với Cloud, Atlassian định hướng phát triển ứng dụng mới bằng **Forge**. Với Data Center, mô hình phổ biến là **plugin Java chạy trong sản phẩm tự quản trị** sử dụng Atlassian Plugin SDK, Java API và `atlassian-plugin.xml`. Chúng có thể phục vụ những bài toán tương tự nhưng **không dùng chung runtime, artifact triển khai, module hoặc vòng đời vận hành**.

Sau bài học, người học có thể:

1. Nhận diện đúng **Bitbucket Cloud**, **Bitbucket Data Center** và **Connect (legacy Cloud)** trước khi chọn công nghệ.
2. So sánh Forge app với Data Center plugin về kiến trúc, điểm mở rộng, runtime, cài đặt, xác thực và dữ liệu.
3. Đọc cấu trúc `manifest.yml` của Forge và `atlassian-plugin.xml` của Data Center.
4. Biết các ví dụ module Bitbucket Forge: repository page/card, PR card, event trigger, custom merge check hoặc deployment check khi được hỗ trợ.
5. Hiểu quá trình tạo/cài một Forge app bằng Forge CLI và build một plugin Data Center bằng Atlassian SDK.
6. Phân biệt **Forge app deployment** với Bitbucket Pipelines deployment và **app installation** với Git clone.
7. Đánh giá bảo mật: scopes, workspace consent, quyền repository, xử lý sự kiện, dữ liệu, secrets, cluster safety và supply chain.
8. Xác định trường hợp nên dùng **REST API/webhook** thay vì viết plugin/app và hoạch định chuyển đổi khi đổi sản phẩm.

> **Phạm vi:** Nội dung dựa trên tài liệu Atlassian dành cho **Bitbucket Cloud Forge** và **Bitbucket Data Center** tại thời điểm biên soạn tháng 12/2026. Các ví dụ là mô hình học tập; không tự triển khai lên workspace/instance production. Danh sách Forge modules, tính năng beta, chính sách Connect, versions và requirements có thể thay đổi; trước khi phát triển thật phải đối chiếu tài liệu chính thức cuối bài.

## 1. Vì sao cần phân biệt Cloud và Data Center trước khi viết mở rộng?

### 1.1. Hai mô hình triển khai Bitbucket

| Đặc điểm | **Bitbucket Cloud** | **Bitbucket Data Center** |
| --- | --- | --- |
| Vị trí vận hành sản phẩm | Do Atlassian cung cấp dưới dịch vụ Cloud | Do tổ chức tự triển khai/quản lý hạ tầng |
| URL điển hình | `https://bitbucket.org/{workspace}/{repo_slug}` | URL riêng của tổ chức, ví dụ `https://bitbucket.internal.example` |
| Khái niệm quản lý | Workspace, project, repository | Project, repository, instance/cluster |
| Cơ chế mở rộng ứng dụng mới | **Forge** | **Atlassian plugin framework / Java plugin** |
| Metadata mở rộng | `manifest.yml` | `atlassian-plugin.xml` (và `pom.xml`) |
| Nơi chạy mã mở rộng | Forge platform/Forge Remote theo thiết kế | Tiến trình/cluster Bitbucket Data Center |
| Cách phát hành ứng dụng | Forge deploy/install/distribution/Marketplace | JAR/app quản lý bằng UPM/Marketplace trên instance |
| API nền tảng | Bitbucket Cloud REST API 2.0, Forge APIs/events | Bitbucket Data Center Java API và REST endpoints của instance |
| Người quản trị ứng dụng | Developer/app owner và workspace admin | Instance admin/đội vận hành DC |
| Hạ tầng nội bộ | Không được giả định có quyền chạy Java vào máy chủ Bitbucket Cloud | Có thể kiểm soát node, JVM, mạng, plugin lifecycle |
| Bài toán đặc biệt | Cloud extensibility, automation tích hợp UI | Deep server extension, repository hooks, cluster compatibility |

**Không suy ra** mọi tính năng Forge có module Data Center tương đương, hoặc một plugin Data Center có thể chỉ đổi tên file rồi cài lên Cloud. Ngay cả khi cùng một UI “PR panel”, điểm mở rộng và quyền truy cập backend có thể khác.

### 1.2. Ba thuật ngữ rất dễ nhầm

- **Forge app:** Ứng dụng dành cho Atlassian Cloud, có manifest, modules, quyền và lifecycle riêng. Mã có thể dùng functions do Forge quản lý hoặc backend từ xa qua **Forge Remote**.
- **Data Center plugin:** Gói mở rộng cho instance Bitbucket do tổ chức quản lý, thường viết bằng Java/Atlassian Plugin Framework, cài trong sản phẩm qua quản trị ứng dụng.
- **Atlassian Connect:** Mô hình **cũ dành cho Bitbucket Cloud**, dùng descriptor JSON, web app từ xa và xác thực kiểu Connect. **Không phải** plugin Data Center; cũng không phải tên khác của Forge.

Năm 2026 là thời điểm đáng chú ý: Bitbucket Cloud đã ngừng cho đăng ký/cài **Connect app mới** từ **02/02/2026**. Theo thông báo Atlassian ngày **16/10/2026**, hỗ trợ Bitbucket Cloud Connect kết thúc **31/01/2027**. App Connect đã cài trước đó **không tự ngừng hoạt động ngay ngày kết thúc hỗ trợ**, nhưng không còn được bảo trì framework và có nguy cơ không tương thích về sau. Với app Cloud mới, **ưu tiên Forge**. Đừng nhầm mốc này với hạn sử dụng của **Data Center plugin**.

### 1.3. Chọn theo nơi Bitbucket được vận hành

~~~mermaid
flowchart TD
    A["Cần mở rộng Bitbucket"] --> B{"Sản phẩm đang dùng?"}
    B -->|"bitbucket.org"| C["Bitbucket Cloud"]
    B -->|"Instance/cluster tự quản lý"| D["Bitbucket Data Center"]
    C --> E{"Cần UI hoặc tích hợp sâu với Bitbucket?"}
    E -->|"Có"| F["Đánh giá Forge modules và scopes"]
    E -->|"Chỉ gửi/nhận dữ liệu"| G["REST API / webhooks / Pipelines"]
    D --> H{"Cần server-side hook / giao diện tích hợp?"}
    H -->|"Có"| I["Data Center Java plugin + SDK"]
    H -->|"Chỉ tự động hóa ngoài"| J["Data Center REST API / webhook / hooks"]
    F --> K["Thử trên workspace Cloud sandbox"]
    I --> L["Thử trên DC test instance/cluster"]
~~~

## 2. Tư duy kiến trúc: Forge là ứng dụng Cloud, plugin Data Center sống trong server

### 2.1. Forge không được cài trực tiếp vào Bitbucket JVM

Một Forge app thường gồm:

1. **`manifest.yml`:** định nghĩa Forge modules, functions/resolvers, resources, permission scopes, app ID và những cấu hình cần thiết.
2. **Frontend:** UI Kit hoặc Custom UI hiển thị card, trang hoặc action.
3. **Backend:** Forge functions/resolvers, event handlers, storage hoặc Forge Remote.
4. **Quyền:** scopes được khai báo và được phê duyệt khi cài/upgrade app.
5. **Môi trường triển khai:** development, staging, production của chính Forge app.
6. **Installation:** app được cài vào **Bitbucket workspace** để người dùng được phép nhìn thấy tính năng.

Luồng ví dụ:

~~~mermaid
flowchart LR
    U["Người dùng mở PR / repository trên Cloud"] --> B["Bitbucket Cloud UI"]
    B --> M["Forge module trong manifest"]
    M --> UI["UI Kit / Custom UI"]
    UI --> R["Resolver / Forge function"]
    R --> API["Bitbucket Cloud REST API"]
    R --> S["Forge storage"]
    R --> REM["Forge Remote nếu dùng backend ngoài"]
~~~

**Không cần** truy cập file server hoặc cài JAR vào Bitbucket Cloud. Nhưng cũng **không có quyền tự chèn Java plugin** vào hạ tầng Atlassian Cloud. Nếu ứng dụng phải gọi dịch vụ bên ngoài, cần khai báo và kiểm soát egress/remote theo bảo mật Forge.

### 2.2. Data Center plugin được nạp vào ứng dụng Bitbucket

Một Data Center plugin thường có:

1. **`pom.xml`:** cấu hình Maven, dependencies, Atlassian SDK và packaging.
2. **Java classes:** hook, merge check, REST resource, listener, service.
3. **`atlassian-plugin.xml`:** descriptor đăng ký module/plugin components.
4. **Web resources/UI:** JavaScript/CSS, templates và các extension points phù hợp.
5. **JAR/app artifact:** được cài, bật/tắt, nâng cấp qua **Universal Plugin Manager (UPM)** hoặc cơ chế quản trị.
6. **Runtime:** thực thi trong môi trường Bitbucket Data Center, có phụ thuộc Java API, version sản phẩm và cluster.

~~~mermaid
flowchart LR
    U["Push Git / PR merge / Bitbucket UI"] --> D["Bitbucket Data Center"]
    D --> PF["Atlassian Plugin Framework"]
    PF --> J["Java module: hook, merge check, REST, UI"]
    J --> A["Bitbucket Java services"]
    J --> DB["Database / cluster-aware storage"]
    J --> X["External systems khi được cấu hình"]
~~~

Vì code chạy sát ứng dụng server, plugin có thể mở rộng nhiều tác vụ nội bộ nhưng cũng có thể ảnh hưởng hiệu năng, tính ổn định hoặc an toàn **toàn instance/cluster**. Một plugin lỗi trong hook đồng bộ có thể cản push/merge; một plugin lưu dữ liệu không cluster-safe có thể gây kết quả khác nhau giữa nodes.

### 2.3. Không phải hai dạng đóng gói của cùng mã

| Khía cạnh | Forge | Data Center |
| --- | --- | --- |
| Ngôn ngữ/chương trình phổ biến | JavaScript/TypeScript, React/UI Kit | Java, Maven, Atlassian SDK |
| File mô tả | `manifest.yml` | `atlassian-plugin.xml` |
| Đơn vị cài | Forge app vào workspace Cloud | Plugin JAR vào DC instance |
| Runtime JS server | Forge functions/remote | Không phải mô hình Java plugin mặc định |
| Runtime Java | Không được cài Java component trực tiếp vào server Cloud | Java component có thể dùng API sản phẩm |
| Vòng đời restart | Forge deploy qua CLI/console | Plugin enable/disable/upgrade; phụ thuộc UPM/plugin lifecycle |
| Lựa chọn cơ sở dữ liệu | Forge storage, remote database theo kiến trúc | Active Objects, plugin settings, service DB theo API được hỗ trợ |
| Thay đổi quyền | Manifest scopes, consent/upgrade | Plugin permissions + product permissions, server config |
| Cấu hình hạ tầng | Thường ít quản server, nhưng chịu limits/egress/cost | Quản JVM, cluster, memory, disk, upgrades |

**Không mang `atlassian-plugin.xml` sang Forge** hoặc dùng `forge deploy` để cài Java JAR vào Data Center. Muốn hỗ trợ cả hai sản phẩm phải có **hai adapter/implementation** hoặc một dịch vụ ngoài với các lớp tích hợp riêng.

## 3. Các điểm mở rộng Bitbucket Cloud Forge thường gặp

### 3.1. Module là gì?

Trong Forge, một **module** mô tả điểm mà app tích hợp với sản phẩm. Các module Bitbucket Cloud hiện được Atlassian liệt kê gồm:

| Nhóm module | Ví dụ | Tình huống |
| --- | --- | --- |
| Repository code overview | `bitbucket:repoCodeOverviewCard`, overview panel/action | Hiển thị health, thông tin repository hoặc công cụ trên Source |
| Repository menu/page | `bitbucket:repoMainMenuPage` | Thêm một trang ứng dụng trong navigation repository |
| Repository settings | `bitbucket:repoSettingsMenuPage` | Cấu hình app cho repository, người dùng có quyền phù hợp |
| Workspace pages/settings | `bitbucket:workspaceGlobalPage`, workspace settings page | Tổng quan hay cài đặt ứng dụng mức workspace |
| Pull request sidebar | `bitbucket:repoPullRequestCard` | Hiển thị thông tin trong sidebar PR |
| Pull request action/panel | PR action, overview panel | Mở dialog hoặc hiện phần mở rộng trên PR |
| Policy/integration | Custom merge check, deployment check | Mở rộng quy tắc kiểm tra nếu module phù hợp/gói hỗ trợ |
| Pipelines | Dynamic Pipelines provider | Điều chỉnh cấu hình pipeline theo cơ chế được hỗ trợ |
| Events | `trigger` cho Bitbucket events | Phản hồi push/PR/deployment |

Danh sách trên mang tính đại diện, **không phải** toàn bộ module có cùng quyền hoặc trạng thái GA. Một số Forge modules có thể đang beta, có ràng buộc plan hoặc thay đổi API. Chọn module theo **trang, event và khả năng thực sự cần** rồi kiểm tra tham chiếu tương ứng.

### 3.2. Ví dụ PR card

Module `bitbucket:repoPullRequestCard` thêm một card ở **sidebar phải trang pull request**. Nó có thể hiển thị:

- Kết quả kiểm tra liên kết issue/ticket.
- Checklist review do ứng dụng tự tạo.
- Tóm tắt rủi ro dựa trên metadata PR.
- Link tới báo cáo hoặc workflow nội bộ.

Nhưng hiển thị một card **không có nghĩa** đã chặn PR merge. Để thực thi chính sách merge, cần sử dụng **custom merge check được sản phẩm/gói hỗ trợ** hoặc merge checks có sẵn, tùy nhu cầu.

### 3.3. Ví dụ repo page và quyền hiển thị

Module `bitbucket:repoMainMenuPage` tạo mục trong **Apps** của sidebar repository và hiển thị nội dung trên trang riêng. Theo tài liệu, menu item này chỉ hiển thị cho **thành viên workspace** chứa repository. Điều đó không đồng nghĩa dữ liệu trong app được phép bỏ qua quyền repository.

**Phân biệt ba thứ:**

1. App có được cài vào workspace hay chưa?
2. Người dùng có nhìn thấy menu/module hay không?
3. Người dùng có quyền đọc dữ liệu repository/PR mà app đang truy vấn hay không?

Một app phải kiểm tra logic authorization phù hợp thay vì chỉ dựa vào việc menu có hiển thị.

### 3.4. Event trigger không phải webhook tự viết

Forge có thể subscribe các Bitbucket events, ví dụ:

~~~text
avi:bitbucket:push:repository
avi:bitbucket:created:pullrequest
avi:bitbucket:updated:pullrequest
avi:bitbucket:fulfilled:pullrequest
avi:bitbucket:created:build-status
avi:bitbucket:completed:deployment
~~~

Atlassian tài liệu hóa các event nhóm **Repositories, Pull requests, Deployments**. App cần scopes phù hợp cho event payload, như `read:pullrequest:bitbucket` khi đăng ký PR created, hoặc `read:pipeline:bitbucket` cho deployment events được hỗ trợ.

**Không giả định giao sự kiện chính xác một lần hoặc không trễ.** Atlassian lưu ý event có thể bị trễ đáng kể trong trường hợp hiếm; khi xử lý hậu quả quan trọng, nên dựa trên timestamp, ID, kiểm tra idempotency, và truy vấn trạng thái hiện tại trước khi cập nhật hệ thống khác.

## 4. Một Forge app tối thiểu cho Bitbucket Cloud

### 4.1. Công cụ chuẩn bị

Theo hướng dẫn **Getting started with Forge** và **Build a Bitbucket hello world app**:

- Atlassian account có thể dùng Forge CLI.
- Node.js phiên bản **LTS được Forge CLI hỗ trợ** (kiểm tra tài liệu hiện hành).
- `@forge/cli` cài qua npm và đã đăng nhập bằng cơ chế được hỗ trợ.
- **Shared team workspace** trên Bitbucket Cloud; tutorial nêu Forge app **không cài vào personal workspace**.
- Quyền cài app vào workspace thử nghiệm.
- Repository sandbox để xem card, không dùng production workspace.

Ví dụ các lệnh **tham khảo** trên máy phát triển được cấp phép:

~~~bash
node --version
npm install -g @forge/cli
forge --version
forge login

# Tạo project từ template Bitbucket UI Kit chính thức:
forge create --template bitbucket-repository-code-overview-card-ui-kit

# Di chuyển vào thư mục dự án Forge do CLI vừa tạo.
cd hello-world-app

# Kiểm tra manifest và mã nguồn rồi triển khai vào development:
forge lint
forge deploy

# Cài app đã deploy vào workspace thử nghiệm:
forge install
~~~

Trong quá trình `forge create`, CLI hỏi tên app; thư mục thực tế có thể khác `hello-world-app`. Khi `forge install`, chọn **Bitbucket**, nhập URL workspace thử nghiệm, xem permissions và xác nhận. **Forge deploy khác Forge install**: deploy đưa mã vào environment của Forge; install liên kết app đã deploy với workspace.

**Không chạy lệnh ví dụ trên server Data Center** để mong cài plugin; đây là quy trình Cloud. Không chạy `forge install` vào workspace production khi chưa có owner approval.

### 4.2. Cấu trúc project Forge

Template UI Kit có thể tạo:

~~~text
hello-world-app/
├── manifest.yml
├── package.json
├── package-lock.json
├── README.md
└── src/
    ├── frontend/
    │   └── index.jsx
    ├── index.js
    └── resolvers/
        └── index.js
~~~

Ý nghĩa:

| File | Vai trò |
| --- | --- |
| `manifest.yml` | App ID, modules, resources, resolver và permissions |
| `package.json` | Dependency, build scripts của ứng dụng |
| `package-lock.json` | Khóa phiên bản dependency cho môi trường build |
| `src/frontend/index.jsx` | Giao diện UI Kit của card |
| `src/index.js` | Điểm xuất handler/resolver theo template |
| `src/resolvers/index.js` | Định nghĩa xử lý backend, gọi API khi được cấp quyền |

### 4.3. Ví dụ `manifest.yml` theo template

Ví dụ **rút gọn** từ dạng manifest Forge Bitbucket chính thức:

~~~yaml
modules:
  bitbucket:repoCodeOverviewCard:
    - key: repository-health-card
      resource: main
      resolver:
        function: resolver
      render: native
      title: Repository health demo

  function:
    - key: resolver
      handler: index.handler

resources:
  - key: main
    path: src/frontend/index.jsx

permissions:
  scopes: []

app:
  id: "<APP_ID_GENERATED_BY_FORGE>"
~~~

Giải thích:

- `bitbucket:repoCodeOverviewCard`: nơi card xuất hiện trong repository Source/overview.
- `key`: định danh module trong app.
- `resource`: tham chiếu frontend `src/frontend/index.jsx`.
- `resolver.function` và `modules.function`: nối UI với backend handler.
- `render: native`: dùng UI Kit theo kiểu render được tham chiếu.
- `permissions.scopes: []`: app demo **không gọi API cần OAuth scope**; khi bổ sung đọc PR hoặc repository qua API, phải khai báo scope chính xác.
- `app.id`: **giữ giá trị được Forge CLI cấp**, không tự bịa hoặc dùng literal placeholder khi triển khai thật.

Đây là **sơ đồ manifest học tập**, không thay thế hoàn toàn template do CLI sinh. Khi chạy thật, giữ đúng code `handler` và frontend/resolvers tương ứng; nếu sửa manifest nhưng quên code handler, app có thể không render.

### 4.4. Cài, xem, cập nhật và gỡ ứng dụng

Theo tutorial:

1. Chạy `forge deploy` trong app project.
2. Chạy `forge install` vào **shared team workspace**.
3. Vào **Workspace settings → Installed apps**, xem mục Forge apps.
4. Mở repository thử nghiệm → Source; card xuất hiện tại khu vực repository details.
5. Thay đổi UI code, kiểm tra bằng `forge deploy` hoặc `forge tunnel` trong development.
6. Sau khi đã thử, redeploy build ổn định sang staging/production Forge theo quy trình.
7. Khi gỡ app thử nghiệm, dùng `forge uninstall` hoặc UI quản lý app phù hợp.

Forge có các môi trường **development, staging, production** của *app*. Chúng **không phải** các deployment environments Test/Staging/Production trong `bitbucket-pipelines.yml`. Đừng nhầm chạy `forge deploy -e production` với deploy ứng dụng trong repository vào môi trường production của chính công ty.

### 4.5. Thêm quyền để gọi Bitbucket API

Khi cần đọc pull requests, commit hoặc repository:

- Chọn API cụ thể từ tài liệu Bitbucket Cloud REST API.
- Xem OAuth scopes bắt buộc, ví dụ `read:pullrequest:bitbucket` cho PR reads, `read:repository:bitbucket` cho repository reads phù hợp.
- Khai báo quyền trong `manifest.yml` dưới `permissions.scopes`.
- Dùng API Forge/authentication client theo hướng dẫn, thường là request **asApp** hoặc **asUser** tùy mục đích.
- Triển khai và cập nhật app installation/consent nếu thay đổi quyền yêu cầu.
- Kiểm tra người dùng và app đều có quyền cần thiết; scopes **không tự cấp** quyền vượt chính sách của tài nguyên.

Ví dụ bổ sung scopes **chỉ để minh họa**, cần đối chiếu API trước khi dùng:

~~~yaml
permissions:
  scopes:
    - read:repository:bitbucket
    - read:pullrequest:bitbucket
~~~

**Không sao chép rộng mọi scope `write`/`admin`** chỉ để đọc thông tin PR. Không lưu PAT/token của developer trong frontend JS hoặc storage không được bảo vệ.

## 5. Forge backend, storage, events và remote

### 5.1. Forge Functions và resolvers

Forge Functions chạy logic server-side; resolver nối UI Kit/Custom UI với backend. Tình huống:

- Người dùng mở PR card.
- Frontend gửi yêu cầu tới resolver được định nghĩa.
- Resolver kiểm tra context/quyền, gọi Bitbucket API với scope phù hợp.
- Backend trả về dữ liệu tối thiểu cho card.
- UI hiển thị kết quả mà không nhận secret backend.

Không dựa vào dữ liệu người dùng tự gửi trong frontend (repository ID, workspace, user ID) để cấp quyền; cần validate context và kiểm tra quyền thực tế.

### 5.2. Forge Storage và dữ liệu nhạy cảm

Forge cung cấp storage APIs cho dữ liệu app; có thể dùng remote backend khi yêu cầu tích hợp ngoài. Tuy nhiên:

- **Không coi app storage là public database** cho mọi người.
- Phân loại dữ liệu trước khi lưu: metadata PR, user identity, cấu hình riêng, secret.
- Chỉ giữ tối thiểu dữ liệu, đặt retention và xóa khi uninstall theo yêu cầu chính sách.
- Khi lưu dữ liệu cá nhân/định danh, tuân thủ privacy policy và security guidance Atlassian.
- Không lưu token vô thời hạn chỉ vì có nơi lưu.
- Nếu dùng Forge Remote, đánh giá egress, vùng lưu trữ, auth, DPA và trách nhiệm vận hành.

### 5.3. Events và webhook bên ngoài

Nếu app phải tự phản ứng push/PR, có thể dùng **Forge trigger events** theo module hiện có. Nếu chỉ cần gửi sự kiện sang CI ngoài hoặc chat integration, **Bitbucket webhook** có thể đủ và đơn giản hơn.

| Nhu cầu | Forge event | Webhook |
| --- | --- | --- |
| App xử lý push/PR và hiển thị UI nội bộ | Phù hợp | Không tự tạo UI |
| Gửi event sang dịch vụ bên ngoài | Có thể thông qua Forge/Remote | Thường là lựa chọn gọn |
| Tự quản HTTP endpoint | Không nhất thiết | Cần endpoint nhận và bảo mật |
| Quản scope/consent | Theo manifest/installation | Theo cấu hình webhook và quyền tài nguyên |
| Xử lý event trùng/trễ | Vẫn phải tính đến | Cũng phải tính đến |

**Webhook không phải plugin**. Webhook chỉ là một kênh sự kiện; service nhận webhook là nơi chứa logic. Tương tự, việc gọi REST API từ Pipelines không làm pipeline trở thành Forge app.

## 6. Một plugin Bitbucket Data Center được tạo thế nào?

### 6.1. Công cụ và cấu trúc

Với Data Center, Atlassian hướng dẫn dùng **Atlassian Plugin SDK**. Mô hình cơ bản:

~~~text
bitbucket-approval-plugin/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/bitbucket/
        │       └── EnforceApprovalsMergeCheck.java
        └── resources/
            └── atlassian-plugin.xml
~~~

Trước khi phát triển, kiểm tra:

- Version Bitbucket Data Center được triển khai.
- Java/JDK và Atlassian SDK/Maven được version đó hỗ trợ.
- API plugin/extension point có còn tương thích trong phiên bản hiện tại.
- Có **test instance** hoặc cluster riêng để cài thử.
- Chức năng có thể làm bằng REST API/webhook hoặc rule có sẵn không.

Không tùy tiện cài JAR lạ vào Bitbucket production để “xem có chạy không”.

### 6.2. Lệnh Atlassian SDK tiêu biểu

~~~bash
# Trên môi trường phát triển đã cài Atlassian Plugin SDK:
atlas-create-bitbucket-plugin

# Trong thư mục plugin vừa tạo:
atlas-create-bitbucket-plugin-module

# Chạy Bitbucket test instance với plugin khi SDK/version hỗ trợ:
atlas-run

# Tạo artifact cho quá trình review/deployment:
atlas-package
~~~

Tùy SDK và version sản phẩm, cần điều chỉnh `pom.xml`, dependencies, cấu hình JVM và database. `atlas-run` khởi tạo môi trường test/dev, **không** tương đương `forge tunnel` của Cloud và không tự cài lên cluster production.

### 6.3. `atlassian-plugin.xml` là manifest của plugin server

Ví dụ mô tả một **repository merge check** trong Data Center:

~~~xml
<atlassian-plugin key="com.example.bitbucket.approvalcheck"
                 name="Approval Check" plugins-version="2">
    <plugin-info>
        <description>Demo policy for a test instance</description>
        <version>1.0.0</version>
        <vendor name="Example Team" url="https://example.invalid"/>
    </plugin-info>

    <repository-merge-check
        key="enforce-approvals"
        name="Enforce Approvals"
        class="com.example.bitbucket.EnforceApprovalsMergeCheck">
        <description>Require approvals before merge</description>
        <scopes>
            <scope>repository</scope>
            <scope>project</scope>
        </scopes>
    </repository-merge-check>
</atlassian-plugin>
~~~

Đoạn XML là **minh họa cấu trúc plugin module**, chưa phải gói có thể cài độc lập: phải có Java class implements `RepositoryMergeCheck`, dependencies/APIs tương thích và build artifact. Với chức năng thật, dùng schema/module reference theo phiên bản Data Center.

Tài liệu chính thức **Repository Hooks and Merge Checks Guide** đăng ký merge check bằng `<repository-merge-check>` để nó có thể xuất hiện trong khu vực Merge checks ở project/repository settings.

### 6.4. Logic Java sẽ làm gì?

Một Data Center repository merge check thường:

1. Được gọi khi có yêu cầu merge PR.
2. Nhận `PullRequestMergeHookRequest` và context.
3. Đọc số reviewer đã approve theo API và cấu hình.
4. Trả kết quả **accepted** nếu đạt điều kiện.
5. Trả **rejected** kèm message rõ ràng nếu chưa đạt.

Ví dụ **pseudocode**, không phải Java class biên dịch độc lập:

~~~java
public RepositoryHookResult preUpdate(
    PreRepositoryHookContext context,
    PullRequestMergeHookRequest request
) {
    int approvals = countApprovedReviewers(request.getPullRequest());
    int required = context.getSettings().getInt("approvals", 2);

    if (approvals < required) {
        return RepositoryHookResult.rejected(
            "Approval policy",
            "Not enough approved reviewers"
        );
    }
    return RepositoryHookResult.accepted();
}
~~~

Thành phần `countApprovedReviewers` chỉ là hàm pseudocode; cần hiện thực theo Java API và data model thực tế của phiên bản Bitbucket. Không copy vào production mà không build/test.

### 6.5. Repository hooks trong Data Center

Ngoài merge checks, Data Center có các loại:

- `PreRepositoryHook`: kiểm tra và có thể **từ chối** việc cập nhật refs theo policy.
- `RepositoryMergeCheck`: hook chuyên biệt cho **merge PR**.
- `PostRepositoryHook`: thực hiện logic sau khi ref được cập nhật theo lifecycle tương ứng.

Một merge check trên Data Center **không tự ngăn** người có quyền thao tác bằng cách merge local rồi push commit đã merge, nếu branch permissions không chặn đường push đó. Phải kết hợp Git branch restrictions, repository hooks và phân quyền phù hợp.

Forge có custom merge check module trên Cloud, nhưng **không được đánh đồng** với Java `RepositoryMergeCheck`: event shape, execution semantics, permission, timeout, enforcement và support plan cần đối chiếu riêng.

## 7. Cluster và vận hành: khác biệt sâu nhất ở Data Center

### 7.1. Plugin Data Center phải cluster-safe

Bitbucket Data Center có thể chạy trên **nhiều node/JVM**. Mỗi node có runtime plugin; không được giả định:

- Một `static Map` trong JVM là storage chung cho mọi node.
- Tạo file ở local home của node A thì node B cũng nhìn thấy.
- Hai scheduler trên hai nodes không cùng chạy một tác vụ.
- Cache local sẽ tự invalidation khi cấu hình thay đổi.
- Một action có side effect chỉ xảy ra duy nhất một lần mà không có coordination.

Tài liệu Atlassian về Data Center compatibility nhấn mạnh:

- **Clustering:** cần phân biệt local/shared state và concurrency.
- **Mirroring:** plugin trên upstream không tự được cài trực tiếp vào mirror; phải giữ tính nhất quán Git/mirror.
- **Disaster recovery:** database và filesystem được khôi phục có thể tạm không đồng nhất; plugin cần chịu được.
- **Shared home:** có API và quy tắc; không hardcode path.

### 7.2. Ví dụ lỗi lưu trạng thái không an toàn

~~~java
// CHỈ ĐỂ GIẢI THÍCH: sai nếu dùng làm trạng thái chung cho cluster.
static Map<String, Boolean> approvedPullRequests = new HashMap<>();
~~~

Nếu node A cập nhật map, node B chưa biết, dẫn đến merge check cho kết quả khác nhau tùy request được load balancer chuyển tới node nào.

Thiết kế nên dựa trên dữ liệu lưu trữ/API cluster-safe được Atlassian hỗ trợ, transaction, cache invalidation, idempotency và plugin scheduler phù hợp. Trong Data Center, **kiểm thử multi-node** quan trọng hơn việc chỉ thấy plugin hoạt động trên một local test instance.

### 7.3. Khác biệt nhiệm vụ vận hành

| Nhiệm vụ | Forge Cloud app | Data Center plugin |
| --- | --- | --- |
| Phân phối code | Forge deploy/release, app installation | Build JAR, install/upgrade qua UPM/Marketplace |
| Theo dõi hiệu năng | Forge logs/metrics, resource quotas, external backend | JVM heap/threads/GC, plugin logs, DB/cache, node health |
| Tương thích API | Forge platform/Bitbucket Cloud changes | Bitbucket DC version, Java API, plugin SDK, cluster |
| Storage | Forge storage/remote | DB, plugin settings, Active Objects/shared home |
| Sao lưu/khôi phục | Theo dịch vụ Forge và nguồn dữ liệu remote | Backup/restore instance, DB, shared home, plugin settings |
| Incident | Disable/redeploy/uninstall app và kiểm tra backend | Disable plugin, rollback JAR/version, kiểm tra cluster nodes |
| Quản người dùng | Workspace/app permissions | Project/repo/instance permissions |
| Quyền triển khai | Developer/app owner + workspace admin | Instance admin / change manager |

Một plugin Data Center lỗi có thể ảnh hưởng toàn Bitbucket instance. Một Forge app lỗi thường được cách ly theo cơ chế cloud/serverless hơn, nhưng vẫn có thể làm lộ dữ liệu qua scope rộng, webhook ngoài hoặc backend remote nếu cấu hình sai.

## 8. Bảo mật: không nhầm permission scope với business authorization

### 8.1. Forge: scopes và consent

Forge `manifest.yml` có `permissions.scopes`. Nguyên tắc:

1. Chỉ khai báo những scope mà API và events thực sự yêu cầu.
2. Tách app chỉ đọc metadata khỏi app cần thay đổi repository, PR hoặc build status.
3. Kiểm tra trường hợp cần **asApp** hay **asUser**; chúng có ngữ nghĩa quyền khác nhau.
4. Xác thực workspace/repo context, tránh lấy ID từ request và tin tưởng tuyệt đối.
5. Không trả secret/token backend về Custom UI/frontend.
6. Có thể cần admin/user approval khi cài đặt hoặc nâng scopes.
7. Ghi audit cho thay đổi policy, installation và accesses có rủi ro cao.

**Scope tối thiểu không phải business policy tự động.** Ví dụ app được scope đọc repository nhưng không vì thế được phép hiển thị dữ liệu private của repo A cho mọi thành viên repo B. Cần kiểm tra quyền của người xem và thiết kế response an toàn.

### 8.2. Data Center: plugin chạy trong vùng tin cậy của server

Với Data Center:

- Java plugin có thể truy cập các Java services theo API và quyền/ràng buộc runtime.
- Kiểm tra **authorization tại endpoint** (REST/servlet), không chỉ che menu UI.
- Không dùng database query hoặc service privilege để bỏ qua project/repository ACL.
- Chống CSRF/XSS/SSRF theo framework và CSP guidance.
- Không ghi token, mật khẩu, key, nội dung code nhạy cảm vào log.
- Kiểm tra dependency/CVE của JAR cùng supply chain của plugin.
- Phân tách service account và secrets, không hardcode vào `atlassian-plugin.xml`.

Một JAR có mã độc hoặc lỗi có thể tác động server, nên quy trình plugin review/signing và upgrade là phần cốt lõi của governance Data Center.

### 8.3. Forge Remote cần review dữ liệu ra ngoài

Forge giúp giảm gánh quản lý hạ tầng ứng dụng nhưng **không bảo đảm dữ liệu không ra ngoài** nếu developer bật Forge Remote/egress. Trước khi kết nối backend:

- Xác định hostname/remote/egress được phép.
- Đánh giá loại dữ liệu và quyền lấy dữ liệu ra ngoài Atlassian.
- Kiểm tra quy định data residency, retention, DPA và incident reporting.
- Sử dụng app token phù hợp và cơ chế xác thực remote; không tin client-supplied identity.
- Có cách revoke/uninstall/tắt integration khi vendor mất tin cậy.

### 8.4. Bảng quản trị quyền

| Rủi ro | Forge Cloud | Data Center plugin |
| --- | --- | --- |
| Quyền quá rộng | OAuth scopes, app installation, asApp/asUser | Java/service access, permission checks |
| Mã không được review | Manifest/handlers/dependencies | JAR/Java, plugin descriptor/dependencies |
| Lộ secret | Forge environment, remote, logs | JVM config, DB, logs, filesystem |
| Truy cập dữ liệu sai người | Resolver/context auth | REST resource/service/permission auth |
| Sự kiện bị lặp | Forge event idempotency/timestamp | Event listener/hook idempotency |
| Gián đoạn | Function errors, API changes, quotas | Node/cluster JVM, hooks, DB/cache |
| Nâng cấp | Deploy app, scopes consent | UPM upgrade, compatibility và rollback |
| External integration | Egress/remote policy | Firewall/proxy/network service accounts |

## 9. Cùng bài toán nhưng hai cách triển khai

### 9.1. Tình huống: thông tin chất lượng ngay trên PR

Nhóm muốn hiển thị:

- PR đã liên kết issue chưa?
- Build status của commit gần nhất như thế nào?
- Các static checks có đạt tiêu chuẩn không?
- Người review cần mở báo cáo nào?

**Trên Cloud Forge:**

1. Chọn `bitbucket:repoPullRequestCard` hoặc PR overview panel.
2. Khai báo modules, frontend, resolver và scopes đọc PR/build cần thiết.
3. Khi UI mở, resolver lấy metadata qua Bitbucket Cloud APIs, kiểm tra quyền.
4. Trả tóm tắt rủi ro và link báo cáo.
5. Nếu muốn thực thi merge gate, xem **Forge custom merge check** và plan/settings trước khi thiết kế, không nghĩ card UI là check.

**Trên Data Center:**

1. Xem client-side extension point/PR panel phù hợp version.
2. Tạo Java plugin với module UI và backend service.
3. Nếu cần chặn merge, đăng ký `repository-merge-check` trong `atlassian-plugin.xml`.
4. Kiểm tra product permissions và cluster compatibility.
5. Cài trên test instance, chạy test PR merge và review logs.

### 9.2. So sánh điểm kiểm soát

| Công việc | Cloud Forge | Data Center plugin |
| --- | --- | --- |
| Hiển thị PR metadata | Forge PR card/panel | DC UI extension/PR panel |
| Lấy build/commit | Bitbucket Cloud REST API, scopes | DC Java/REST API, permission context |
| Áp policy merge | Forge custom merge check nếu hỗ trợ và policy enforce phù hợp | Java RepositoryMergeCheck + branch permissions |
| Cài vào đâu | Bitbucket workspace | Data Center instance |
| Log/debug | Forge logs/tunnel/console | Bitbucket server/plugin logs/SDK |
| Test trước phát hành | Workspace Cloud sandbox | DC test/cluster staging |
| Dữ liệu riêng | Forge storage/remote | Plugin storage/DB/shared home |

### 9.3. Tình huống: cảnh báo khi Pipelines thất bại

Nếu mục tiêu chỉ là gửi thông báo đến chat/incident system khi một build fail:

- **Webhook/REST API** thường là hướng đơn giản hơn app/plugin phức tạp.
- Trên Cloud, có thể chọn Forge event trigger nếu cần stateful workflow và UI tích hợp.
- Trên Data Center, có thể chọn server webhook hoặc event/plugin khi nghiệp vụ đòi hỏi.
- Không cần viết Java plugin để gửi một HTTP POST nếu tính năng webhook sẵn có đáp ứng.

### 9.4. Tình huống: policy chặn push

Data Center có `PreRepositoryHook` để kiểm tra Git ref update trước khi chấp nhận. Không tự suy ra trên Cloud Forge có một **Java pre-receive hook** tương đương hoặc cho phép chạy tùy ý trên server Atlassian.

Với Cloud, hãy kiểm tra branch restrictions, push permissions và những Forge modules/policies Atlassian thực sự hỗ trợ. Khi thiếu một extension point cụ thể, có thể cần đổi thiết kế quy trình thay vì ép mô hình Data Center lên Cloud.

## 10. Khi nào REST API và webhook đủ dùng?

### 10.1. Câu hỏi chọn phương án nhẹ nhất

Trước khi xây một ứng dụng:

1. Tính năng có sẵn trong Bitbucket hoặc Pipelines chưa?
2. Chỉ cần **đọc/ghi dữ liệu từ ngoài Bitbucket** qua REST API?
3. Chỉ cần **nhận sự kiện** qua webhook?
4. Cần **giao diện mới trong Bitbucket UI**?
5. Cần **custom merge/deployment policy** được enforce?
6. Cần **truy cập Java server internals** trên Data Center?
7. Có yêu cầu backend ngoài Atlassian, dữ liệu nội bộ hoặc cluster?
8. Ai chịu trách nhiệm bảo trì app/plugin sau khi triển khai?

| Nhu cầu | Cách bắt đầu hợp lý |
| --- | --- |
| Tạo báo cáo repository/PR hằng ngày | API + scheduled automation |
| Đồng bộ sự kiện PR tới hệ thống ticket | Webhook + service nhận |
| CI test/build/deploy trong repo | Bitbucket Pipelines |
| Thêm card hỗ trợ reviewer trên Cloud | Forge app |
| Tạo custom UI page trong Cloud workspace | Forge modules |
| Tạo server merge check hoặc hook trên Data Center | Data Center Java plugin |
| Đồng bộ hệ thống lớn dùng nhiều sản phẩm | API/webhook/integration backend; Forge/Java adapter khi cần UI/hook |
| Tích hợp yêu cầu code chạy sâu trong instance DC | Plugin trên Data Center, kèm đánh giá an toàn/cluster |

**“Plugin” không phải nhãn chung** cho mọi webhook, workflow, shell script hoặc REST API client. Việc phân loại đúng giúp tránh chi phí triển khai, quyền và bảo trì không cần thiết.

## 11. Connect Cloud là mô hình thứ ba, không phải Data Center plugin

### 11.1. Connect dùng descriptor, không dùng Java plugin descriptor

Connect Bitbucket Cloud truyền thống dùng một **descriptor JSON** (có baseUrl, modules, scopes/lifecycle) và backend HTTP do vendor quản lý. Nó sử dụng cơ chế Connect authentication như JWT trong các flow phù hợp.

So sánh:

| Cấu hình | Forge Cloud | Connect Cloud (legacy) | Data Center plugin |
| --- | --- | --- | --- |
| App descriptor | `manifest.yml` | JSON descriptor | `atlassian-plugin.xml` |
| Vị trí mã | Forge platform/Remote | Backend remote HTTP | Bitbucket DC server JVM |
| API auth | OAuth scopes/Forge APIs | Connect JWT/OAuth theo tích hợp | Product Java services, user auth, REST |
| Phương án cho app mới | **Ưu tiên** | **Không đăng ký/cài mới từ 02/02/2026** | Phù hợp khi sản phẩm là Data Center |
| Triển khai | Forge CLI | Remote deployment/vendor process | JAR/UPM |
| Data Center compatible? | Không cài vào DC | Không phải plugin DC | Có, khi đáp ứng compatibility |

### 11.2. Mốc chuyển dịch được công bố

Dựa trên thông báo của Atlassian dành cho Bitbucket Cloud:

- **02/02/2026:** không còn đăng ký/cài **Connect app mới** vào workspaces.
- **Tháng 04/2026:** công bố giai đoạn mà các updates đối với Connect app cần được thực hiện qua Forge, ngoại trừ những điều chỉnh phục vụ migration theo hướng dẫn.
- **31/01/2027:** mốc **kết thúc hỗ trợ Connect trên Bitbucket Cloud** được Atlassian thông báo ngày 16/10/2026.
- **Sau ngày kết thúc hỗ trợ:** app Connect đã cài có thể vẫn hoạt động một thời gian; không được hứa ngừng ngay hoặc hoạt động mãi. Rủi ro không tương thích và thiếu fixes tăng dần.

Nếu team có app Connect cũ, cần inventory và kế hoạch chuyển đổi **Connect → Forge**, **không** phải Connect → Data Center plugin.

### 11.3. Migration Connect → Forge không chỉ đổi file

Không thể coi `manifest.yml` là bản đổi tên tự động của Connect JSON descriptor. Cần đánh giá:

1. Module tương ứng có hỗ trợ trên Forge hay không.
2. Quyền/scopes cũ tương ứng scopes mới.
3. Backend hiện dùng remote/JWT thì chuyển auth ra sao.
4. Dữ liệu user/repo/app properties và database được di chuyển thế nào.
5. Installation ở workspace nào, app ownership ra sao.
6. UI Kit/Custom UI có đáp ứng trải nghiệm cũ không.
7. Vendor/internal team nào chịu trách nhiệm upgrade và thông báo người dùng.
8. Có fallback/rollback/migration report hay không.

Atlassian có hướng dẫn thêm `forgeAppLink`/`forgeAppId` trong Connect descriptor nhằm liên kết với app Forge tương đương; khả năng **migration dữ liệu/installation tự động hoàn toàn** không được tự suy ra từ việc có liên kết này.

## 12. Có thể chạy cùng một sản phẩm trên Cloud và Data Center không?

### 12.1. Mô hình adapter dùng chung nghiệp vụ

Nếu một công ty đang vận hành cả hai loại Bitbucket, nên tách:

~~~text
Business policy:
  - kiểm tra tên nhánh
  - chuẩn hóa kết quả review
  - sinh báo cáo chất lượng
             |
             +------------------+
             |                  |
      Forge Cloud adapter    Data Center adapter
      manifest + JS          plugin.xml + Java
             |                  |
     Cloud APIs/events      DC Java/REST APIs
             |                  |
             +-------> Shared service <------+
                       (nếu cần)
~~~

Quy tắc nghiệp vụ có thể đồng nhất **về mặt yêu cầu**, nhưng mã tích hợp, metadata quyền, runtime, event và cơ chế deployment phải được triển khai riêng.

### 12.2. Những khác biệt khiến migration khó

- Workspace Cloud khác mô hình project/repository và instance Data Center.
- REST API paths/schema và auth khác nhau.
- Forge modules không tương đương 1:1 với Data Center plugin modules.
- DC Java hooks có thể chạy đồng bộ trong Git receive path, Cloud có API/event/policy khác.
- Dữ liệu user, group và quyền có mô hình khác.
- Plugin DC dùng Active Objects/shared home có schema/migration riêng; Forge storage khác.
- Không thể mang nguyên plugin JAR lên Cloud hoặc dùng Forge app như một JAR.
- Cloud có rate limits/platform quotas/egress, Data Center có CPU/JVM/DB/cluster capacity.
- Apps/Marketplace licensing và compatibility khác.

**Chiến lược:** lập bản đồ chức năng theo use case và đối chiếu từng extension point, không chuyển bằng phép ánh xạ tên module.

### 12.3. Bảng quyết định kỹ thuật

| Tiêu chí | Dùng Forge | Dùng Data Center plugin | Dùng API/webhook |
| --- | --- | --- | --- |
| Bitbucket Cloud | Có | Không | Có |
| Bitbucket Data Center | Không cài vào DC | Có | Có |
| Cần UI tích hợp trong Bitbucket | Phù hợp khi module có sẵn | Phù hợp theo DC extension point | Thường không |
| Cần server-side Java hook | Không | Có | Không thay hook đồng bộ |
| Cần phản hồi event không cần UI | Có thể | Có thể | Thường đủ |
| Quản server plugin runtime | Không | Có | Backend ngoài nếu dùng |
| Phân phối qua Marketplace | Có cơ chế Forge | Có cơ chế Data Center | Không cần |
| Phải kiểm soát vùng dữ liệu | Đánh giá Forge/Remote/Atlassian | Quản hạ tầng DC | Đánh giá nơi đặt service |
| Độ phức tạp vận hành | Forge scopes, limits, console | JVM, upgrade, cluster safety | Endpoint, token, retries |
| Người có quyền install | Workspace/admin phù hợp | Instance admin | Người có quyền tạo webhook/token |

## 13. Checklist kiểm thử và bảo mật trước khi phát hành extension

### 13.1. Đối với Forge Cloud

- [ ] Workspace sandbox là shared team workspace, không phải personal workspace.
- [ ] Forge module chọn đúng UI page/card/action/event cần tích hợp.
- [ ] `manifest.yml` có app ID từ CLI, resolver, resource và scopes đúng.
- [ ] App không yêu cầu Write/Admin khi chỉ cần Read.
- [ ] Installation đã được phê duyệt đúng workspace.
- [ ] Xác thực user/repo context, không chỉ che menu để làm security.
- [ ] API failures/rate limits và event trễ/trùng đã được xử lý.
- [ ] Secrets không xuất hiện ở frontend, logs, PR hoặc webhook URL.
- [ ] Có xử lý data retention, privacy và egress khi dùng remote.
- [ ] Đã kiểm tra `forge deploy`/`forge install`, logs, uninstall/upgrade.
- [ ] Có owner và quy trình phát hành theo development → staging → production của Forge.

### 13.2. Đối với plugin Data Center

- [ ] Plugin tương thích **version Bitbucket Data Center** đang dùng.
- [ ] JDK, Maven, Atlassian SDK và plugin dependencies được kiểm chứng.
- [ ] `atlassian-plugin.xml` đăng ký đúng module/key/class.
- [ ] Java classes và hooks có kiểm tra quyền theo resource.
- [ ] Plugin không giữ dữ liệu cần chia sẻ chỉ ở JVM memory.
- [ ] Đã test multi-node nếu instance chạy cluster.
- [ ] Đã đánh giá shared home, database/Active Objects và cache invalidation.
- [ ] Plugin hooks không làm chậm đáng kể Git push/PR merge.
- [ ] Đã có plan backup, rollback JAR/version và cách disable plugin.
- [ ] Artifact và dependencies được review/scanned.
- [ ] Có instance admin/operations owner phê duyệt install.
- [ ] Không cài plugin mới trực tiếp vào production để thử.

## 14. Bài thực hành A — Chọn kiến trúc cho một yêu cầu

### Bối cảnh

Nhóm vận hành hai môi trường:

~~~text
A. Bitbucket Cloud: https://bitbucket.org/team-platform
   - 35 repositories
   - cần hiển thị checklist trong PR
   - không có quyền cài phần mềm vào server Atlassian

B. Bitbucket Data Center: https://bitbucket.internal.example
   - 3-node cluster
   - cần chặn merge PR nếu thiếu phê duyệt
   - đội Platform quản trị JVM và plugin installation
~~~

### Nhiệm vụ

1. Chọn mô hình mở rộng cho A và B.
2. Cho A biết module Forge nào phù hợp để **hiển thị** checklist, không khẳng định chặn merge.
3. Cho B biết loại Java plugin module nào phù hợp để **chặn** merge.
4. Nêu thêm ít nhất một giải pháp khác dùng tính năng merge checks sẵn có trước khi viết code.
5. Đề xuất các quyền, người duyệt, test environment và logs.
6. Giải thích vì sao không thể copy plugin JAR từ B sang A.
7. Nêu rủi ro cluster của B khi dùng static map cho trạng thái approval.

### Gợi ý

- A: Forge `bitbucket:repoPullRequestCard` hoặc PR overview panel.
- B: Data Center Java `RepositoryMergeCheck` đăng ký qua `atlassian-plugin.xml`.
- Nếu nhu cầu đã đáp ứng bằng built-in merge checks/branch permissions, ưu tiên tính năng sẵn có.
- Kiểm tra API/version/plan tương ứng trước khi triển khai thật.

## 15. Bài thực hành B — Đọc và phân tích manifest Forge

Cho manifest mẫu:

~~~yaml
modules:
  bitbucket:repoPullRequestCard:
    - key: review-hints
      resource: main
      resolver:
        function: resolver
      render: native
      title: Review hints

  function:
    - key: resolver
      handler: index.handler

resources:
  - key: main
    path: src/frontend/index.jsx

permissions:
  scopes:
    - read:pullrequest:bitbucket

app:
  id: "<APP_ID_FROM_FORGE_CLI>"
~~~

### Yêu cầu

1. Chỉ ra module hiển thị ở đâu.
2. Phân biệt frontend resource và resolver function.
3. Giải thích vai trò `permissions.scopes`.
4. Trường nào phải do Forge CLI sinh và không được tự bịa?
5. Nếu app cần đọc thông tin repository qua API, cần đối chiếu thêm scope nào?
6. Nếu app muốn sửa PR, vì sao không nên tự thêm Write mà không có business approval?
7. Chỉ ra điều kiện cần khi install app vào Bitbucket Cloud.
8. Khi app được nâng quyền, ai cần review scopes mới?
9. Lập kế hoạch test chỉ đọc trên một workspace sandbox.
10. Nêu các dữ liệu không được đưa từ resolver ra frontend.

**Tiêu chí đạt:** Người học hiểu Forge manifest xác định module/permission, **không** phải Data Center plugin descriptor hoặc Pipelines YAML.

## 16. Bài thực hành C — Đọc descriptor Data Center và đánh giá cluster

Cho module XML minh họa:

~~~xml
<repository-merge-check
    key="approval-policy"
    name="Approval policy"
    class="com.example.bitbucket.ApprovalPolicyCheck">
    <description>Evaluate pull request approvals</description>
    <scopes>
        <scope>repository</scope>
        <scope>project</scope>
    </scopes>
</repository-merge-check>
~~~

### Nhiệm vụ

1. Tên Java class nào Bitbucket Data Center phải nạp?
2. Mô-đun được quản trị ở cấp nào theo `scopes`?
3. Vì sao Java class phải tương thích `RepositoryMergeCheck` API?
4. Nếu chỉ thêm XML mà không build class, điều gì xảy ra?
5. Vì sao hook có thể ảnh hưởng Git merge latency?
6. Nếu plugin ghi approval state vào static map, vì sao cluster 3 nodes có thể không nhất quán?
7. Đề xuất cách test trước khi install lên production.
8. Ai được phê duyệt và cài plugin trên instance?
9. Kế hoạch rollback là gì nếu plugin chặn mọi merge ngoài ý muốn?
10. Viết một đoạn tài liệu phân biệt XML này với Forge `manifest.yml`.

### Đáp án trọng tâm

- Java class phải tồn tại trong JAR và triển khai interface/hành vi tương thích Java API.
- Java hook chạy trong hệ sinh thái Data Center, có thể tác động trực tiếp PR merge.
- Trạng thái cần chia sẻ phải dùng cơ chế cluster-safe, không dựa vào memory riêng từng JVM.
- Test trên version và cluster tương đương production, kiểm tra enable/disable/upgrade và rollback.

## 17. Tình huống đánh giá và lỗi phổ biến

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `forge install` vào personal workspace thất bại | Forge Bitbucket chỉ hỗ trợ shared workspace theo hướng dẫn | Tạo/join shared team workspace |
| Forge app không xuất hiện trong repository | Chưa install đúng workspace, module không hiển thị tại trang đó hoặc thiếu quyền | Kiểm tra Installed apps, manifest và vị trí module |
| `forge deploy` thành công nhưng app không thấy | Chưa `forge install` hoặc context/version không phù hợp | Phân biệt deploy với install, kiểm tra environment |
| Forge UI trắng hoặc resolver lỗi | Handler/resource sai, runtime error | Kiểm tra manifest, Forge logs và tunnel |
| Forge API trả 401/403 | Thiếu scopes, consent, context hoặc quyền tài nguyên | Kiểm tra API scopes và authorization |
| Event không đến hoặc đến trễ | Chưa subscribe, scope thiếu, delivery delay | Kiểm tra event module, timestamps, logs/idempotency |
| App lộ dữ liệu repo private | Chỉ tin workspace membership hoặc frontend ID | Kiểm tra user/repository permissions và data minimization |
| Data Center JAR không load | Sai descriptor, Java class/dependency/version | Kiểm tra plugin diagnostics và product compatibility |
| Data Center plugin chặn mọi PR | Merge check lỗi logic hoặc mặc định quá nghiêm | Disable trên test/restore theo runbook, sửa policy |
| Plugin hoạt động trên node A, lỗi node B | State/cache/đường dẫn local không cluster-safe | Kiểm tra multi-node, shared storage và cache |
| Plugin chậm khi push | Hook sync gọi remote service lâu | Timeout, giới hạn I/O và phân tách async |
| Plugin upgrade gây lỗi | Không tương thích DC Java API hoặc migration DB | Test version/upgrade path, rollback có backup |
| Connect app mới không cài được trên Cloud | Connect new registrations/installations đã bị dừng | Chọn Forge, xem migration guidance |
| Connect app cũ còn chạy sau EOS | Hỗ trợ kết thúc không đồng nghĩa app tự dừng ngay | Lập kế hoạch chuyển Forge và kiểm tra vendor |
| Dùng `forge deploy` để cài JAR vào DC | Nhầm product/runtime | Dùng Atlassian SDK/JAR/UPM |
| Dùng `atlas-package` để cài app vào Cloud | Nhầm plugin Data Center với Forge app | Tạo manifest/modules Forge nếu Cloud |
| Webhook xử lý trùng sự kiện | Không idempotent | Dedup key, kiểm tra timestamp và current state |

### Quy trình chẩn đoán nhanh

~~~text
Extension không hoạt động?
├── Bitbucket Cloud hay Data Center?
│   ├── Cloud
│   │   ├── Là Forge hay legacy Connect?
│   │   ├── Đã deploy + install vào đúng workspace?
│   │   ├── Module đúng UI/event?
│   │   ├── Scopes/consent + repo permissions?
│   │   └── Forge logs / events / remote egress?
│   └── Data Center
│       ├── JAR/plugin installed + enabled?
│       ├── Product version/Java API compatible?
│       ├── atlassian-plugin.xml + class/handler đúng?
│       ├── User permission / hook policy?
│       └── Cluster nodes + DB/cache/logs có nhất quán?
└── Chỉ cần API/webhook? → Xem lại có cần app/plugin hay không.
~~~

## 18. Câu hỏi tự kiểm tra

1. Vì sao Bitbucket Cloud không thể cài Java plugin Data Center trực tiếp?
2. Khác nhau giữa Forge `manifest.yml` và `atlassian-plugin.xml` là gì?
3. `forge deploy` và `forge install` khác nhau như thế nào?
4. Forge app cài vào Bitbucket Cloud ở cấp nào trong tutorial chính thức?
5. Forge Bitbucket có hỗ trợ personal workspace theo hướng dẫn hello world không?
6. Module Forge nào hiển thị card ở PR sidebar?
7. Module nào tạo page trong repository navigation?
8. Forge Functions, UI Kit và Custom UI có vai trò khác nhau thế nào?
9. Vì sao khai báo `read:repository:bitbucket` không tự cho phép app đưa mã private của mọi repo cho mọi người xem?
10. Khi nào nên dùng Forge Remote, cần đánh giá điều gì về egress/dữ liệu?
11. Bitbucket Cloud events có thể bị trễ không, cần xử lý ra sao?
12. Data Center plugin thường dùng ngôn ngữ và công cụ build nào?
13. Công cụ nào tạo skeleton Bitbucket Data Center plugin?
14. `RepositoryMergeCheck` dùng để làm gì?
15. Vì sao merge check Data Center không thay branch restrictions cho local merge + push?
16. Tại sao `static Map` là rủi ro trên cluster nhiều JVM?
17. Sự khác nhau giữa webhook và plugin/app là gì?
18. Khi chỉ cần gửi sự kiện PR sang một service ngoài, có luôn cần Forge không?
19. Connect là một mô hình Cloud hay Data Center?
20. Mốc 02/02/2026 có ý nghĩa gì với Connect apps mới?
21. Mốc 31/01/2027 được Atlassian thông báo cho việc gì?
22. Ngày Connect hết hỗ trợ có tự khiến mọi installed app ngừng hoạt động không?
23. Có thể migrate Data Center plugin sang Forge bằng cách đổi tên file không?
24. Vì sao app/plugin phải có owner, release plan và rollback?
25. Khi một chức năng merge check đã có sẵn, có nên viết plugin mới ngay không?
26. Sự khác nhau giữa Bitbucket Pipelines deployment và Forge app deployment?
27. Một Data Center plugin chạy tốt trên một node có chứng minh cluster-safe không?
28. Khi muốn hỗ trợ cả Cloud lẫn Data Center, mô hình adapter giải quyết vấn đề gì?

### Gợi ý đáp án

- **Câu 1:** Cloud không cho cài mã Java trực tiếp vào server Atlassian; Forge có runtime/modules riêng.
- **Câu 2:** Manifest Forge mô tả Cloud app; XML mô tả modules của plugin Java Data Center.
- **Câu 3:** Deploy phát hành mã lên Forge environment; install liên kết app đã deploy với workspace.
- **Câu 5:** Tutorial Bitbucket yêu cầu shared team workspace, không personal workspace.
- **Câu 6:** `bitbucket:repoPullRequestCard`.
- **Câu 7:** `bitbucket:repoMainMenuPage`.
- **Câu 9:** Scopes và authorization của người dùng/repo khác nhau; app phải kiểm tra ranh giới dữ liệu.
- **Câu 14:** Có thể kiểm tra và veto một PR merge khi policy chưa đạt.
- **Câu 16:** Memory không được tự đồng bộ giữa JVM nodes.
- **Câu 17:** Webhook là event delivery; app/plugin là code mở rộng chức năng.
- **Câu 20:** Không đăng ký/cài Connect app mới vào Bitbucket workspaces.
- **Câu 21:** Kết thúc hỗ trợ Connect framework trên Bitbucket Cloud.
- **Câu 22:** Không tự động; app cũ có thể tiếp tục chạy nhưng không còn được hỗ trợ/fixes.
- **Câu 23:** Không; phải thiết kế lại runtime, APIs, auth, modules và dữ liệu.

## 19. Checklist chọn mô hình và đưa extension vào vận hành

- [ ] Tôi biết chắc môi trường cần tích hợp là Bitbucket Cloud hay Data Center.
- [ ] Tôi không nhầm Forge, Connect và Data Center Java plugin.
- [ ] Tôi đã kiểm tra tính năng có sẵn, API/webhook trước khi viết app/plugin.
- [ ] Tôi đã chọn đúng module/extension point được phiên bản sản phẩm hỗ trợ.
- [ ] Tôi phân biệt PR card hiển thị thông tin với policy thực sự chặn merge.
- [ ] Tôi biết tạo/cài Forge app bằng Forge CLI trên shared team workspace.
- [ ] Tôi hiểu `manifest.yml`, scopes, UI resource, resolver và app ID.
- [ ] Tôi hiểu `atlassian-plugin.xml`, Java class, SDK và UPM trên Data Center.
- [ ] Tôi đã đánh giá owner, permissions và phê duyệt installation.
- [ ] Tôi không dùng token/scopes rộng hơn yêu cầu.
- [ ] Tôi kiểm tra context/repository permissions ngay cả khi module UI hiển thị.
- [ ] Tôi có kế hoạch bảo vệ secrets, logs, data egress và retention.
- [ ] Tôi xử lý idempotency và event timing nếu tích hợp theo sự kiện.
- [ ] Với Data Center, tôi kiểm thử Java API compatibility và cluster safety.
- [ ] Tôi có kế hoạch build, test, release, monitoring và rollback rõ ràng.
- [ ] Tôi theo dõi chính sách Connect Cloud và lộ trình migration khi có legacy app.
- [ ] Tôi không cài vào production trước khi thử trên sandbox/staging phù hợp.
- [ ] Tôi có checklist hậu kiểm sau khi cài/upgrade/uninstall app hoặc plugin.

## Tài liệu Atlassian chính thức

- [Bitbucket Cloud — Getting started with Forge](https://developer.atlassian.com/cloud/bitbucket/getting-started-with-forge/): Forge là nền tảng mở rộng Cloud ưu tiên.
- [Forge — Build a Bitbucket hello world app](https://developer.atlassian.com/platform/forge/build-a-hello-world-app-in-bitbucket/): shared workspace, template, `manifest.yml`, `forge deploy/install` và demo.
- [Forge — Getting started](https://developer.atlassian.com/platform/forge/getting-started/): Node.js, Forge CLI, login và môi trường phát triển.
- [Forge — Bitbucket modules index](https://developer.atlassian.com/platform/forge/manifest-reference/modules/index-bitbucket/): các extension points Cloud đang hỗ trợ.
- [Forge — Bitbucket pull request card](https://developer.atlassian.com/platform/forge/manifest-reference/modules/bitbucket-repository-pull-request-card/): `bitbucket:repoPullRequestCard`, resource, resolver, render.
- [Forge — Bitbucket repository main menu page](https://developer.atlassian.com/platform/forge/manifest-reference/modules/bitbucket-repository-main-menu-page/): `bitbucket:repoMainMenuPage` và yêu cầu hiển thị.
- [Forge — Bitbucket events](https://developer.atlassian.com/platform/forge/events-reference/bitbucket/): push, PR, build status, deployment events và scopes.
- [Forge — Manifest permissions](https://developer.atlassian.com/platform/forge/manifest-reference/permissions/): quyền scopes và egress.
- [Forge — Environments](https://developer.atlassian.com/platform/forge/environments-and-versions/): development/staging/production và vòng đời Forge app.
- [Bitbucket Data Center developer docs](https://developer.atlassian.com/server/bitbucket/): Java, JavaScript/REST API và plugin modules.
- [Bitbucket Data Center — Beginner plugin development](https://developer.atlassian.com/server/bitbucket/how-tos/beginner-guide-to-bitbucket-server-plugin-development/): Atlassian SDK, Java plugin tutorials.
- [Bitbucket Data Center — Experienced plugin development](https://developer.atlassian.com/server/bitbucket/how-tos/experienced-guide-to-bitbucket-server-plugin-development/): `atlas-create-bitbucket-plugin`, module generation và `atlas-run`.
- [Bitbucket Data Center — Repository Hooks and Merge Checks](https://developer.atlassian.com/server/bitbucket/how-tos/hooks-merge-checks-guide/): `RepositoryMergeCheck`, Java API và `atlassian-plugin.xml`.
- [Bitbucket Data Center — Cluster-safe plugins](https://developer.atlassian.com/server/bitbucket/how-tos/cluster-safe-plugins/): multi-node, local/shared home, mirroring và disaster recovery.
- [Bitbucket Cloud — Forge primary platform / Connect end of support](https://developer.atlassian.com/cloud/bitbucket/forge/): hướng Forge và mốc hạn chế Connect.
- [Atlassian Developer Community — Connect end of support update (16/10/2026)](https://community.developer.atlassian.com/t/bitbucket-cloud-connect-end-of-support-understanding-app-migration-responsibilities/103316): kết thúc hỗ trợ Connect ngày 31/01/2027, trách nhiệm migration và ứng dụng đã cài.
- [Bitbucket Cloud — Link Connect to Forge equivalent](https://developer.atlassian.com/cloud/bitbucket/link-connect-to-its-equivalent-forge-app/): `forgeAppLink`/`forgeAppId` và hướng chuyển đổi.

> **Ghi nhớ:** Với **Bitbucket Cloud**, hãy bắt đầu từ **Forge modules, manifest, scopes và workspace installation** khi cần mở rộng UI hoặc workflow. Với **Bitbucket Data Center**, dùng **plugin Java, atlassian-plugin.xml, Atlassian SDK và kiểm thử cluster-safe** cho những phần mở rộng phù hợp. **Connect là nền tảng Cloud cũ đang kết thúc hỗ trợ**, không phải Data Center plugin. Luôn chọn cách nhẹ nhất giải quyết bài toán, giữ quyền tối thiểu và kiểm thử an toàn trước khi đưa extension vào quy trình Git/PR/Pipelines của nhóm.
