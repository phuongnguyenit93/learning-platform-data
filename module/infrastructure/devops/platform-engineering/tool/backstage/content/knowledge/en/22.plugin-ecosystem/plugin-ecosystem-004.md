# Phân biệt cài package, đăng ký backend và ghép giao diện

## 1. Mục tiêu bài học

Một Backstage plugin thường được phân phối qua một hoặc nhiều package npm. Tuy nhiên, thêm package vào workspace mới chỉ làm mã nguồn có mặt trong dependency graph của ứng dụng. Để plugin thực sự hoạt động, cần đưa đúng package vào đúng runtime, đăng ký phần backend nếu plugin có xử lý phía server và ghép các page, card, tab hoặc navigation extension vào frontend.

Ba thao tác này có liên quan nhưng không thay thế nhau:

1. **Cài package**: khai báo dependency trong workspace phù hợp, thường là packages/app cho frontend và packages/backend cho backend.
2. **Đăng ký backend**: thêm backend plugin hoặc backend module vào instance backend để nó được khởi tạo và cung cấp API.
3. **Ghép giao diện**: đưa frontend plugin/extension vào app, kết nối route và bố trí nội dung trên trang phù hợp.

Một plugin có thể chỉ có frontend, chỉ có backend hoặc có cả hai. Ví dụ, một trang Tech Radar đơn giản có thể chỉ cần frontend; một API đồng bộ hệ thống bên ngoài cần backend; plugin Kubernetes thường cần frontend để hiển thị và backend để truy vấn cluster. Hiểu rõ cấu trúc package giúp tránh tình trạng giao diện đã xuất hiện nhưng API chưa được bật, hoặc backend đã chạy nhưng người dùng không có đường dẫn để mở chức năng.

Bài học thuộc chương **Hệ sinh thái plugin** của module **DEVOPS_BACKSTAGE**. Module xây dựng cổng thông tin lập trình viên bằng Software Catalog, metadata sở hữu, Software Templates và TechDocs; các plugin bổ sung kết nối CI/CD, giám sát, cloud, kiểm thử và công cụ DevOps vào trải nghiệm tự phục vụ. Sau bài này, bạn có thể:

- Giải thích vai trò của package frontend, backend, common và library package.
- Xác định package cần cài vào app hay backend workspace.
- Phân biệt cài dependency với đăng ký runtime feature.
- Đăng ký backend plugin và backend module trong New Backend System.
- Ghép frontend plugin vào New Frontend System bằng feature discovery hoặc import thủ công.
- Tích hợp plugin vào app dùng Legacy Frontend System.
- Kết nối route giữa plugin và bố trí page, sidebar, entity content.
- Cấu hình plugin, credential, authentication và permission theo tài liệu của plugin.
- Kiểm tra tương thích, bảo trì, bảo mật và chất lượng của plugin bên thứ ba.
- Kiểm thử plugin từ dependency đến API và giao diện sau khi triển khai.

## 2. Hiểu cấu trúc plugin trước khi cài

### 2.1. App, backend và plugin

Backstage có ba phần chính:

- **Core** cung cấp các chức năng nền tảng của framework.
- **App** là frontend portal mà tổ chức cấu hình và triển khai.
- **Plugins** bổ sung chức năng cho app, có thể là plugin mã nguồn mở hoặc plugin nội bộ.

App và backend là hai entry point của một Backstage project. App tập hợp các frontend plugin và tùy biến trải nghiệm người dùng. Backend chạy backend plugin, core services và tích hợp hệ thống. Một triển khai có thể tách nhiều backend service để cô lập hoặc mở rộng từng nhóm chức năng.

```mermaid
flowchart TD
    U["Developer"] --> A["Backstage App"]
    A --> F["Frontend plugins / extensions"]
    F -->|"HTTP API"| B["Backstage backend"]
    B --> P["Backend plugins"]
    P --> I["External systems"]
    P --> D["Database / storage"]
    F --> C["Catalog entity pages"]
    F --> T["TechDocs / Search / Scaffolder"]
```

Một frontend plugin không tự động tạo API phía server. Một backend plugin cũng không tự động tạo page, sidebar item hoặc entity card. App phải có đúng phần giao diện, backend phải có đúng API, và hai phần phải dùng hợp đồng tương thích.

### 2.2. Các loại package thường gặp

Một plugin có thể được chia thành nhiều package để tái sử dụng code và tách trách nhiệm:

| Hậu tố package | Vai trò | Thường được dùng ở đâu |
| --- | --- | --- |
| plugin-<id> | Frontend plugin chính, page và extension | packages/app |
| plugin-<id>-backend | Backend plugin chính, API và logic server | packages/backend |
| plugin-<id>-react | Component, hook hoặc tiện ích React dùng chung | Frontend plugin khác |
| plugin-<id>-node | Utility cho Node.js/backend dùng chung | Backend plugin khác |
| plugin-<id>-common | Type, model, client hoặc tiện ích dùng được nhiều môi trường | Frontend/backend |
| plugin-<id>-backend-module-<name> | Module mở rộng một backend plugin qua extension point | packages/backend |
| plugin-<id>-module-<name> | Module hoặc phần mở rộng frontend tùy kiến trúc plugin | packages/app |

Tên package là quy ước phổ biến, không phải bảo đảm rằng mọi plugin đều phát hành đủ các loại package trên. Có plugin chỉ có frontend, plugin chỉ có backend, hoặc nhiều package tùy nhu cầu. Luôn đọc README và package metadata của đúng plugin version.

### 2.3. Plugin và module khác nhau thế nào?

**Plugin** cung cấp một chức năng nền tảng có ID riêng. Ví dụ Catalog backend cung cấp API quản lý entity. **Module** bổ sung hành vi cho một plugin hiện có thông qua extension point mà plugin đó công bố.

Ví dụ, Catalog backend có thể được mở rộng bằng module cung cấp processor hoặc entity provider. Module không phải một backend plugin độc lập có thể thay thế Catalog; nó phụ thuộc vào extension point của plugin đích. Trong New Backend System, module phải được đăng ký trong backend để extension point được cấu hình trước khi plugin đích khởi tạo.

Khi đọc hướng dẫn cài đặt, hãy xác định package được tài liệu gọi là:

- Frontend plugin.
- Backend plugin.
- Backend module.
- Frontend extension hoặc frontend module.
- Library package chỉ cung cấp API, type hoặc component.

Cài một library package không đồng nghĩa đã cài plugin có page hoặc API.

## 3. Bước một: cài package vào đúng workspace

### 3.1. Frontend package

Frontend package được thêm làm dependency của app:

```bash
yarn --cwd packages/app add @backstage-community/plugin-tech-radar
```

Không thêm frontend plugin vào packages/backend chỉ vì muốn backend biết tới plugin. App là nơi biên dịch và đóng gói giao diện. Khi package được cài, package manager cập nhật dependency và lockfile; bước tiếp theo phụ thuộc frontend system mà app đang dùng.

### 3.2. Backend package

Backend package được thêm vào backend workspace:

```bash
yarn --cwd packages/backend add @backstage/plugin-kubernetes-backend
```

Lệnh này tải dependency và cập nhật lockfile. Với New Backend System, package vẫn cần được đăng ký bằng backend.add(...) trong entry point backend. Với một số legacy backend plugin, việc cài package phải đi cùng cách khởi tạo router và mount route của backend cũ.

### 3.3. Package dùng chung

Một số plugin khác phụ thuộc vào package -react, -node hoặc -common. Các package này thường là dependency của plugin khác và không tạo ra page hay API độc lập.

Không nên tự cài tất cả package có cùng prefix nếu tài liệu không yêu cầu. Hãy dùng đúng package entry point được hướng dẫn, để package manager giải quyết các dependency gián tiếp và tránh nhiều phiên bản library không cần thiết.

### 3.4. Dependency được cài chưa có nghĩa chức năng đã bật

Có thể hình dung trạng thái theo từng lớp:

| Thao tác | Điều đã có | Điều chưa chắc đã có |
| --- | --- | --- |
| Cài frontend package | Mã frontend nằm trong dependency graph | Page đã được bật nếu app không dùng feature discovery; route và extension đã được cấu hình |
| Cài backend package | Mã backend nằm trong dependency graph | Plugin đã được khởi tạo và API đã được mount |
| Đăng ký backend plugin | Backend feature được khởi tạo | Frontend có page hoặc card để hiển thị |
| Ghép frontend page | Người dùng có thể mở page | API, credential và dữ liệu backend đã sẵn sàng |
| Cấu hình plugin | Runtime nhận giá trị cấu hình | Credential có quyền đúng hoặc hệ thống ngoài có thể truy cập |

Vì vậy, sau mỗi thao tác cần kiểm tra đúng dấu hiệu tương ứng: dependency trong workspace, plugin registration trong backend, route/extension trong app và kết nối thật tới hệ thống ngoài.

## 4. Bước hai: đăng ký backend plugin

### 4.1. New Backend System

New Backend System là hệ thống được khuyến nghị cho các triển khai Backstage hiện đại. Nó tạo backend instance bằng createBackend, sau đó thêm các plugin/module muốn chạy bằng backend.add.

Ví dụ đăng ký Kubernetes backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-kubernetes-backend'));

backend.start();
```

backend.add(import(...)) cho phép backend nạp feature từ package. Việc gọi backend.start() khởi động backend sau khi đã khai báo các feature cần thiết.

Đối với plugin tự viết, package thường export plugin instance làm default export; vì vậy có thể đăng ký bằng dynamic import tương tự. ID plugin phải duy nhất trong backend.

### 4.2. Đăng ký backend module

Nếu plugin yêu cầu module mở rộng, cài module package riêng rồi đăng ký cả plugin đích lẫn module:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(
  import('@backstage/plugin-catalog-backend-module-example'),
);

backend.start();
```

Tên module ở ví dụ là minh họa; hãy thay bằng package thực tế mà plugin cung cấp. Module thường mở rộng extension point của plugin đích, ví dụ thêm entity provider, processor hoặc route integration.

Cài module nhưng quên backend.add có thể khiến tính năng mở rộng không được khởi tạo. Đăng ký module nhưng thiếu plugin đích hoặc phiên bản extension point không tương thích cũng có thể làm backend khởi động lỗi.

### 4.3. Cấu hình backend plugin

Plugin backend thường đọc cấu hình từ app-config.yaml, theo namespace gắn với plugin ID. Ví dụ minh họa:

```yaml
example:
  baseUrl: https://service.internal.example
  requestTimeout:
    seconds: 10
```

Cấu trúc key và kiểu dữ liệu phải theo schema/tài liệu của plugin. Không tự đặt tên field rồi kỳ vọng plugin hiểu. Nếu plugin cần token, password hoặc private key, tham chiếu secret qua biến môi trường/secret manager và cấp quyền tối thiểu.

Sau khi đăng ký và cấu hình, cần khởi động lại hoặc triển khai lại backend theo quy trình của tổ chức. Kiểm tra log startup để xác nhận plugin đã khởi tạo, route được đăng ký và credential có thể truy cập.

### 4.4. Kiểm tra API của backend plugin

Một backend plugin thường cung cấp API dưới namespace riêng, ví dụ /api/<plugin-id>. Kiểm tra endpoint health hoặc endpoint được README công bố:

```bash
curl http://localhost:7007/api/example/health
```

Đường dẫn và response trên chỉ là ví dụ; dùng đúng API của plugin thực tế. Kiểm tra:

- Endpoint có được mount đúng prefix không.
- Backend có trả lỗi authentication/authorization không.
- Plugin có kết nối được database hoặc external service không.
- Log có lỗi cấu hình hoặc dependency version không.
- API response có đúng contract mà frontend plugin mong đợi không.

Nếu package được cài nhưng backend chưa đăng ký, request thường không tới plugin route. Nếu route tồn tại nhưng API trả 401/403, cần kiểm tra token, identity, permission policy và quyền của service account.

### 4.5. Legacy backend

Một số plugin cũ chưa chuyển sang New Backend System. Tài liệu của plugin có thể hướng dẫn tạo router bằng createRouter và mount qua service builder của backend legacy. Khi gặp trường hợp này:

1. Xác định plugin version hỗ trợ backend system nào.
2. Làm theo đúng entry point và lifecycle API mà plugin công bố.
3. Mount router tại prefix đúng.
4. Kiểm tra thứ tự router và middleware.
5. Lập kế hoạch chuyển sang New Backend System khi plugin đã hỗ trợ.

Không trộn ví dụ legacy createRouter/addRouter vào backend mới chỉ bằng cách sao chép code. Hai hệ thống có cơ chế dependency injection, service và đăng ký feature khác nhau.

## 5. Bước ba: ghép giao diện với New Frontend System

### 5.1. Feature discovery

New Frontend System hỗ trợ tự phát hiện frontend plugin từ dependency của app. Với app mới, app.packages: all là cấu hình mặc định và được khuyến nghị:

```yaml
app:
  packages: all
```

Khi cài frontend plugin vào packages/app, Backstage CLI sẽ phát hiện feature tương thích và đưa vào app. Phần lớn trường hợp không cần import plugin thủ công hoặc thêm route bằng tay.

Có thể dùng include hoặc exclude để giới hạn package được phát hiện:

```yaml
app:
  packages:
    include:
      - '@backstage/plugin-catalog'
      - '@backstage/plugin-search'
```

Hoặc loại trừ package:

```yaml
app:
  packages:
    exclude:
      - '@backstage/plugin-example'
```

Feature discovery cần app được build bằng @backstage/cli. Đây là cách build mặc định của Backstage app. Khi dùng include/exclude, hãy kiểm tra package có nằm trong danh sách cho phép hay không nếu plugin đã cài nhưng không xuất hiện.

### 5.2. Import plugin thủ công

Khi muốn kiểm soát thứ tự, cấu hình hoặc app chưa bật feature discovery, có thể import plugin vào features của createApp:

```ts
import { createApp } from '@backstage/frontend-defaults';
import techRadarPlugin from '@backstage-community/plugin-tech-radar/alpha';

const app = createApp({
  features: [techRadarPlugin],
});

export default app.createRoot();
```

Plugin import cần là frontend feature export đúng của package và tương thích với frontend system đang dùng. Không import backend package vào features.

### 5.3. Page và navigation tự động

Trong New Frontend System, plugin cung cấp page extension có thể tự đăng ký route và navigation item. Sidebar mặc định được tạo từ các page extension; thường không cần thêm SidebarItem thủ công.

Có thể cấu hình extension qua app.extensions trong app-config.yaml, ví dụ thay đổi path của page:

```yaml
app:
  extensions:
    - page:tech-radar:
        config:
          path: /engineering/radar
```

ID extension và key cấu hình phụ thuộc plugin thực tế. Đọc tài liệu extension của plugin trước khi cấu hình. Nếu muốn đổi thứ tự, nhóm hoặc thêm mục navigation, hãy tùy biến extension app/nav theo New Frontend System thay vì sửa một Sidebar component theo hướng legacy.

### 5.4. Route references và liên kết giữa plugin

Plugin không nên phụ thuộc cứng vào URL nội bộ của plugin khác. New Frontend System dùng route reference để tạo liên kết giữa các plugin mà không cần biết path cụ thể của nhau.

- routes là các route mà plugin cung cấp cho plugin khác liên kết tới.
- externalRoutes là các route mà plugin muốn liên kết tới, được app binding với route đích.
- App integrator có thể cấu hình path cụ thể cho route reference.

Khi ghép nhiều plugin, kiểm tra các external route mà README yêu cầu bind. Nếu không bind, trang chính có thể mở được nhưng các liên kết nội bộ như “View in Catalog” hoặc “Open TechDocs” có thể không hoạt động.

### 5.5. Extension trong trang entity

Một số plugin không cung cấp trang độc lập mà thêm card, tab hoặc content vào trang entity của Catalog. Ví dụ, plugin Kubernetes hiển thị thông tin cluster cho Component có annotation phù hợp; plugin API Docs hiển thị định nghĩa API; plugin TechDocs gắn tài liệu vào entity.

Trong New Frontend System, những phần này thường được cung cấp dưới dạng extension, có thể được phát hiện và cấu hình riêng. Vì vậy cần phân biệt:

- Plugin page độc lập.
- Entity content hoặc entity card.
- Search result item.
- Homepage widget.
- Sidebar/navigation extension.
- API frontend hoặc hook dùng chung.

Một package đã cài không có nghĩa mọi extension của nó đều được bật. Hãy xem danh sách extension và cách cấu hình trong tài liệu plugin.

## 6. Ghép giao diện với Legacy Frontend System

### 6.1. Khi nào dùng cách legacy?

Các Backstage app cũ có thể vẫn dùng createApp, FlatRoutes, Route, EntityPage và Root.tsx. Trong mô hình này, cài frontend package chưa tự ghép route. Người phát triển phải import component và đưa vào cấu trúc app.

Ví dụ thêm một page Tech Radar:

```tsx
import { FlatRoutes, Route } from '@backstage/core-app-api';
import { TechRadarPage } from '@backstage-community/plugin-tech-radar';

const routes = (
  <FlatRoutes>
    <Route
      path="/tech-radar"
      element={<TechRadarPage width={1500} height={800} />}
    />
  </FlatRoutes>
);
```

Đây là ví dụ cho plugin Tech Radar theo hướng dẫn Legacy Frontend System. Import và component cụ thể phải khớp phiên bản plugin đang dùng.

### 6.2. Thêm mục Sidebar

Trong app legacy, sidebar thường được định nghĩa ở packages/app/src/components/Root/Root.tsx. Sau khi thêm route, cần thêm mục điều hướng để người dùng tìm thấy page:

```tsx
import RadarIcon from '@material-ui/icons/Assessment';
import { SidebarItem } from '@backstage/core-components';

// Bên trong Sidebar
<SidebarItem
  icon={RadarIcon}
  to="tech-radar"
  text="Tech Radar"
/>
```

to trỏ tới route tương ứng trong app. Nếu thêm SidebarItem nhưng route chưa tồn tại, người dùng có thể bấm vào mục điều hướng nhưng không mở được page.

### 6.3. Thêm plugin vào EntityPage

Với plugin cung cấp card hoặc tab cho Catalog entity, app legacy thường cần chỉnh packages/app/src/components/catalog/EntityPage.tsx:

```tsx
import { EntityLayout } from '@backstage/plugin-catalog';

const entityPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <EntityOverviewContent />
    </EntityLayout.Route>
    <EntityLayout.Route path="/operations" title="Operations">
      <EntityOperationsContent />
    </EntityLayout.Route>
  </EntityLayout>
);
```

Tên component trong ví dụ là placeholder minh họa. Thay bằng content extension mà plugin thực tế export. Đảm bảo route chỉ được hiển thị cho entity phù hợp bằng predicate hoặc entity switch mà plugin yêu cầu.

### 6.4. Không trộn hai cách ghép giao diện

| Tác vụ | New Frontend System | Legacy Frontend System |
| --- | --- | --- |
| Cài frontend package | Dependency trong packages/app | Dependency trong packages/app |
| Đưa plugin vào app | Feature discovery hoặc features | Import component/extension vào app |
| Route | Page extension và route reference | FlatRoutes và Route |
| Sidebar | Navigation extension tự sinh, có thể override app/nav | SidebarItem trong Root.tsx |
| Entity page | Entity extensions | Ghép content trong EntityPage.tsx |
| Cấu hình UI | app.extensions và plugin config | Props, app config và code app |

Xác định frontend system trước khi làm theo tutorial. Một số trang hướng dẫn cũ vẫn có thể tìm thấy trên mạng; nếu dùng nhầm ví dụ, app có thể lỗi import hoặc cấu hình trùng.

## 7. Ghép đầy đủ frontend và backend

### 7.1. Ma trận yêu cầu theo loại plugin

| Loại plugin | Cài package | Đăng ký backend | Ghép giao diện |
| --- | --- | --- | --- |
| Frontend-only | packages/app | Không | Page/extension theo frontend system |
| Backend-only | packages/backend | Có | Không có UI; consumer khác gọi API |
| Full-stack | App và backend package tương ứng | Có | Page/card/extension |
| Backend module | packages/backend | Có, cùng plugin đích | Thường không có UI riêng |
| Frontend library | Dependency của app/plugin khác | Không | Component/hook được plugin khác sử dụng |
| Common library | Dependency của package cần dùng | Không tự đăng ký | Không tự tạo UI |

Không phải mọi plugin đều cần đủ ba bước. Với plugin frontend-only, chỉ cần cài và ghép giao diện. Với backend-only, cần cài và đăng ký backend. Với full-stack, cần hoàn thành cả hai phía và xác minh contract API.

### 7.2. Ví dụ tích hợp Kubernetes

Kubernetes là ví dụ về plugin cần cả frontend lẫn backend:

1. Cài frontend package vào app.
2. Cài backend package vào backend.
3. Đăng ký Kubernetes backend trong New Backend System.
4. Cấu hình cluster supplier, credential và API access theo tài liệu Kubernetes plugin.
5. Bật Kubernetes entity content trong app theo frontend system đang sử dụng.
6. Thêm annotation Kubernetes ID vào entity Catalog tương ứng.
7. Mở trang Component để xác minh dữ liệu cluster hiển thị.

Cài riêng frontend package có thể làm UI được biên dịch nhưng API backend không sẵn sàng. Cài riêng backend package có thể làm API hoạt động nhưng người dùng không có entity content để xem dữ liệu.

### 7.3. Cấu hình plugin và kết nối hệ thống ngoài

Plugin có thể yêu cầu thêm các cấu hình:

- Base URL hoặc endpoint của hệ thống ngoài.
- Integration token hoặc OAuth provider.
- Danh sách cluster/project/tenant được phép truy cập.
- Entity annotation hoặc label để liên kết dữ liệu.
- Permission policy và role mapping.
- Timeout, retry, pagination hoặc cache.
- Database hoặc storage riêng.

Các cấu hình này không tự được suy ra từ việc cài package. Hãy dùng schema và ví dụ của đúng plugin release, đặt secret trong secret manager/environment và giới hạn quyền của backend identity.

### 7.4. Xác minh contract frontend-backend

Khi frontend gọi backend, kiểm tra:

- API base path và route prefix.
- Auth token được gửi đúng cách.
- Backend có xác thực user hoặc service identity phù hợp.
- Response shape khớp phiên bản frontend.
- CORS/proxy và URL môi trường đúng.
- Permission policy cho phép thao tác.
- Error được hiển thị rõ thay vì biến thành trang trống.

Không coi việc page render thành công là bằng chứng plugin đã tích hợp đầy đủ. Hãy thử một luồng nghiệp vụ thực tế, ví dụ mở entity, xem dữ liệu, thao tác hoặc tải tài nguyên.

## 8. Đánh giá plugin bên thứ ba trước khi đưa vào portal

### 8.1. Kiểm tra nguồn và mức độ bảo trì

Trước khi cài plugin, kiểm tra:

- Plugin có nằm trong Backstage Plugin Directory hoặc Community Plugins Repository không.
- Repository có release gần đây, issue/PR được phản hồi và maintainer rõ ràng không.
- Package hỗ trợ Backstage version và frontend/backend system của app không.
- Có README, config schema, migration notes và hướng dẫn production không.
- Có test, type definitions và build pipeline không.
- License có phù hợp chính sách tổ chức không.
- Dependency tree có package lỗi thời hoặc có lỗ hổng không.

Plugin cộng đồng vẫn cần được đánh giá như dependency bên thứ ba. Việc xuất hiện trong directory không thay thế security review hoặc kiểm thử tương thích.

### 8.2. Kiểm tra package và compatibility

Xem package.json của plugin:

- peerDependencies cho biết phiên bản Backstage/core mà plugin kỳ vọng.
- dependencies cho biết package runtime cần cài.
- exports cho biết entry point được hỗ trợ, ví dụ /alpha.
- backstage.role hoặc metadata liên quan có thể giúp nhận diện loại package.
- Các package frontend/backend đi kèm có version và release đồng bộ không.

Không tự ép cài một phiên bản core package khác chỉ để giải quyết peer dependency warning. Kiểm tra release notes và version matrix trước khi override. Các export có /alpha là API thử nghiệm; cần chấp nhận khả năng thay đổi và theo dõi migration.

### 8.3. Bảo mật và quyền hạn

Plugin có thể chạy code trong browser hoặc backend process. Trước khi cấp quyền, đánh giá:

- Backend plugin cần đọc/ghi hệ thống nào.
- Credential có phạm vi rộng hơn nhu cầu không.
- Frontend plugin có gửi dữ liệu nhạy cảm tới endpoint bên ngoài không.
- API có kiểm tra authentication và authorization không.
- Plugin có ghi log token hoặc payload nhạy cảm không.
- Có endpoint cho phép thao tác phá hủy hoặc thay đổi production không.
- Cấu hình có cho phép người dùng không tin cậy điều khiển URL hoặc query không.

Không đưa secret vào frontend config công khai. Credential dùng để truy cập hệ thống ngoài phải nằm ở backend hoặc secret manager, trừ trường hợp tài liệu plugin xác định rõ đó là public client configuration.

### 8.4. Kiểm soát version và dependency drift

Dùng package manager và lockfile của repository để quản lý version. Khi nâng cấp:

1. Đọc release notes của plugin và Backstage.
2. Kiểm tra breaking changes và migration.
3. Cập nhật các package cùng họ nếu plugin yêu cầu version đồng bộ.
4. Chạy typecheck, lint và test phù hợp.
5. Build frontend/backend.
6. Smoke test route, API và entity extension.
7. Deploy theo canary/staging trước production nếu hệ thống có quy trình đó.

Tránh trộn plugin được phát hành cho các Backstage release cách xa nhau mà chưa xác minh tương thích. Plugin cũ có thể còn import API đã deprecated hoặc phụ thuộc frontend system legacy.

## 9. Quy trình tích hợp plugin có thể lặp lại

### 9.1. Checklist trước khi bắt đầu

| Hạng mục | Cần xác định |
| --- | --- |
| Mục tiêu | Người dùng cần chức năng nào? |
| Plugin package | Frontend, backend, full-stack hay module? |
| Compatibility | Backstage version và system nào được hỗ trợ? |
| Dependencies | Cần cài package nào, ở workspace nào? |
| Registration | Backend plugin/module nào phải được add? |
| UI integration | Page, sidebar, entity card, tab hay search result? |
| Configuration | Những key nào bắt buộc? |
| Security | Credential, permission, endpoint và data scope? |
| Verification | API, route, UI và dữ liệu cần test ra sao? |
| Operations | Log, metrics, timeout, retry và upgrade owner? |

### 9.2. Thứ tự triển khai

```mermaid
flowchart TD
    A["Chọn plugin và đọc docs"] --> B["Kiểm tra compatibility / security"]
    B --> C["Cài package đúng workspace"]
    C --> D{"Có backend package?"}
    D -->|"Có"| E["Đăng ký plugin/module"]
    D -->|"Không"| F["Bỏ qua backend registration"]
    E --> G["Cấu hình credential và service"]
    F --> H["Ghép frontend nếu có UI"]
    G --> H
    H --> I["Build và test API / route / entity"]
    I --> J{"Kiểm tra đạt?"}
    J -->|"Chưa"| K["Sửa config hoặc version"]
    K --> I
    J -->|"Đạt"| L["Deploy và theo dõi"]
```

### 9.3. Smoke test sau khi tích hợp

Một bộ smoke test tối thiểu:

- Backend khởi động thành công, không có lỗi module resolution.
- Log xác nhận backend plugin/module đã được khởi tạo.
- API endpoint phản hồi đúng và có auth.
- Frontend build thành công, không lỗi import/export.
- Route hiển thị hoặc extension xuất hiện trên đúng trang.
- Sidebar hoặc link điều hướng tới đúng path.
- Entity annotation/metadata được đọc đúng nếu plugin phụ thuộc Catalog.
- Người dùng có quyền xem và thực hiện thao tác theo role.
- Lỗi hệ thống ngoài được hiển thị có kiểm soát.
- Không có credential hoặc dữ liệu nhạy cảm trong browser bundle/log.

## 10. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Package cài thành công nhưng page không xuất hiện | Feature discovery chưa bật, package bị exclude hoặc app dùng legacy system | Kiểm tra app.packages, import feature hoặc cấu hình route legacy |
| Backend API trả 404 | Package chưa được đăng ký hoặc route prefix sai | Kiểm tra backend.add, plugin ID và API path |
| Page mở nhưng không có dữ liệu | Backend chưa cài, API lỗi hoặc entity chưa có annotation | Kiểm tra backend plugin, network và Catalog metadata |
| Module not found khi build | Package cài sai workspace hoặc export path không tồn tại | Kiểm tra dependency và entry point đúng version |
| peer dependency warning | Plugin/core version không tương thích | Kiểm tra peerDependencies và release notes |
| Sidebar không có mục plugin | Plugin không cung cấp page extension hoặc đang dùng legacy app | Kiểm tra extension hoặc thêm SidebarItem ở app legacy |
| Link giữa hai plugin không hoạt động | External route chưa được bind hoặc route path hard-code | Kiểm tra route references và app route config |
| Entity card không hiển thị | Chưa cài entity extension hoặc filter không khớp entity | Kiểm tra extension ID, predicate và annotation |
| API trả 401 | Token thiếu, hết hạn hoặc auth provider chưa cấu hình | Kiểm tra identity và token flow |
| API trả 403 | User/service identity thiếu permission | Kiểm tra permission policy và quyền nguồn |
| Backend crash lúc startup | Plugin/module version lệch hoặc config schema sai | Đọc log init, kiểm tra dependency và config schema |
| Frontend lỗi runtime | Component/export không tương thích hoặc extension dependency thiếu | Kiểm tra package release, browser console và feature registration |
| Plugin chạy local nhưng lỗi production | Environment variables, network, CORS hoặc secret khác nhau | So sánh cấu hình runtime và endpoint thực tế |
| Nâng cấp plugin làm app mất route | Breaking change, route ref hoặc extension ID thay đổi | Đọc migration guide và cập nhật app bindings |

## 11. Bài thực hành: tích hợp một plugin full-stack vào Developer Portal

### Bối cảnh

Nhóm Platform Engineering muốn đưa thông tin Kubernetes vào trang Component để lập trình viên xem workload và trạng thái cluster. App hiện dùng New Backend System và New Frontend System. Catalog đã có entity service nhưng chưa có Kubernetes integration.

### Các bước thực hiện

1. Đọc tài liệu Kubernetes plugin và xác định frontend package, backend package, cấu hình cluster và annotation cần dùng.
2. Kiểm tra phiên bản Backstage, peer dependencies và các release note của plugin.
3. Cài frontend package vào packages/app.
4. Cài backend package vào packages/backend.
5. Thêm backend plugin vào packages/backend/src/index.ts bằng backend.add(import(...)).
6. Cấu hình cluster supplier, API endpoint, credential và quyền truy cập theo tài liệu plugin.
7. Bật frontend feature/extension theo New Frontend System.
8. Cập nhật một entity thử nghiệm trong Catalog với annotation Kubernetes ID phù hợp.
9. Khởi động backend và frontend, kiểm tra log startup.
10. Kiểm tra API backend và xác nhận request có authentication.
11. Mở trang Component, xác nhận Kubernetes content hiển thị và dữ liệu đúng cluster.
12. Thử với user không có quyền để xác minh authorization.
13. Thử khi cluster không truy cập được để kiểm tra error state.
14. Ghi lại package versions, config keys, quyền cần cấp và quy trình upgrade.

### Tiêu chí hoàn thành

- Xác định đúng frontend và backend package.
- Dependency được cài vào đúng workspace.
- Backend plugin được đăng ký và khởi tạo thành công.
- Frontend extension được phát hiện và ghép đúng trang.
- Catalog entity được liên kết tới cluster qua metadata hợp lệ.
- API hoạt động với authentication và authorization đúng.
- User không có quyền không xem được dữ liệu ngoài phạm vi.
- Có smoke test cho startup, API, UI và lỗi external system.
- Có tài liệu cấu hình và quy trình nâng cấp plugin.

### Câu hỏi tự kiểm tra

1. Vì sao cài package không đồng nghĩa plugin đã hoạt động?
2. Frontend package thường được cài vào workspace nào?
3. Backend package thường được cài vào workspace nào?
4. backend.add(import(...)) thực hiện vai trò gì?
5. Backend module khác backend plugin ở điểm nào?
6. Feature discovery hoạt động như thế nào trong New Frontend System?
7. Khi nào cần import plugin thủ công vào features?
8. Vì sao Legacy Frontend System cần ghép route và sidebar bằng code?
9. Route reference giúp giảm phụ thuộc giữa các plugin ra sao?
10. Vì sao một page có thể mở được nhưng vẫn không hiển thị dữ liệu?
11. Cần kiểm tra gì trước khi đưa plugin community vào production?
12. Vì sao không được đặt secret trong frontend configuration?

## 12. Nguyên tắc tích hợp plugin

- Đọc tài liệu và xác định đúng loại package trước khi cài.
- Cài frontend package vào app workspace và backend package vào backend workspace.
- Phân biệt dependency installation với runtime registration.
- Đăng ký backend plugin/module bằng cơ chế phù hợp với backend system đang dùng.
- Dùng feature discovery của New Frontend System khi phù hợp.
- Ghép route, sidebar và entity content theo đúng frontend system; không trộn ví dụ legacy với new system.
- Kiểm tra route references và extension bindings khi plugin liên kết với plugin khác.
- Cấu hình endpoint, credential, permission và entity metadata theo tài liệu plugin.
- Đánh giá nguồn gốc, maintenance, compatibility, dependency và security trước khi dùng plugin cộng đồng.
- Kiểm thử backend, frontend và luồng dữ liệu thật sau khi cài.
- Pin version, đọc migration notes và kiểm thử trước khi nâng cấp production.
- Theo dõi log, API errors, frontend runtime và tình trạng hệ thống ngoài sau triển khai.

## Tài liệu tham khảo

- [Backstage — Architecture Overview](https://backstage.io/docs/overview/architecture-overview/): quan hệ giữa core, app, frontend, backend và plugin.
- [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/): cài frontend package, feature discovery, include/exclude và manual installation.
- [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/): quy trình cài plugin frontend trong New Frontend System.
- [Backstage — Configuring App with Plugins (Old Frontend System)](https://backstage.io/docs/next/getting-started/configure-app-with-plugins--old/): route và sidebar trong app legacy.
- [Backstage — Backend System: Building Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/index/): tạo backend plugin và module.
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/): đăng ký backend features và trạng thái migration.
- [Backstage — Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/): plugin, extension, route và external route.
- [Backstage — Frontend Routes](https://backstage.io/docs/next/frontend-system/architecture/routes/): route reference và điều hướng giữa plugin.
- [Backstage — Migrating Apps](https://backstage.io/docs/frontend-system/building-apps/migrating/): chuyển từ Legacy Frontend System sang New Frontend System.
