# Tổ chức app, backend, plugin và package dùng chung trong monorepo Backstage

## 1. Bức tranh tổng thể

Backstage là nền tảng xây dựng **developer portal** theo kiến trúc plugin. Trong module **DEVOPS_BACKSTAGE**, mục tiêu là kết hợp **Software Catalog**, metadata sở hữu, **Software Templates**, **TechDocs**, các tích hợp DevOps và quản lý danh tính thành một cổng tự phục vụ có thể mở rộng và triển khai an toàn. Để làm được điều đó, cần hiểu cách một dự án Backstage phân chia mã nguồn trong monorepo, nơi giao diện, máy chủ, plugin và thư viện dùng chung được phát triển cùng nhau nhưng có ranh giới phụ thuộc rõ ràng.

Một ứng dụng Backstage điển hình gồm bốn nhóm thành phần:

| Thành phần | Vai trò chính | Vị trí thường gặp |
| --- | --- | --- |
| **Frontend app** | Lắp ráp các trang và plugin giao diện thành một ứng dụng React; cấu hình điều hướng, giao diện và API phía trình duyệt | `packages/app` |
| **Backend app** | Khởi động máy chủ Backstage; đăng ký backend plugin, module, dịch vụ nền tảng và cấu hình chạy | `packages/backend` |
| **Plugin** | Đóng gói một năng lực: trang Catalog, tạo project, tài liệu, tích hợp CI/CD hoặc tính năng nội bộ | `plugins/<name>`, `plugins/<name>-backend`, ... |
| **Shared package** | Cung cấp kiểu dữ liệu, contract, tiện ích hoặc thành phần UI có thể tái sử dụng, không gắn vào một app cụ thể | `plugins/<name>-common`, `plugins/<name>-react`, `packages/<shared-name>` hoặc thư mục workspace khác |

Điểm cần phân biệt: **monorepo** mô tả cách quản lý source code và dependency; **plugin** mô tả đơn vị mở rộng chức năng; còn **app/backend** là nơi ghép các phần đó thành sản phẩm thực thi. Một repository có thể chứa nhiều package, nhưng không phải mỗi package đều tạo ra một service hoặc một container riêng.

```mermaid
flowchart TB
    Dev[Người phát triển] --> UI[Frontend app<br/>packages/app]
    UI --> F[Frontend plugins<br/>Catalog / Scaffolder / TechDocs / nội bộ]
    F -->|Discovery API + Fetch API| API[Backend app<br/>packages/backend]
    API --> B[Backend plugins<br/>Catalog / Scaffolder / TechDocs / nội bộ]
    B --> I[Git, CI/CD, cloud, database,<br/>object storage và hệ thống danh tính]
    F -. phụ thuộc vào contract .-> C[Shared packages<br/>types / API contracts / UI utilities]
    B -. phụ thuộc vào contract .-> C
```

Ở thời điểm chạy, trình duyệt gửi yêu cầu đến các endpoint backend; backend thực hiện xử lý có kiểm soát, liên lạc với hệ thống ngoài và trả kết quả. Các package dùng chung tạo ra một **hợp đồng thống nhất** giữa các lớp mà không bắt chúng phụ thuộc trực tiếp vào mã triển khai của nhau.

## 2. Cấu trúc monorepo điển hình

Một cấu trúc minh họa cho portal nội bộ có thể như sau. Tên `portal` và scope `@internal` chỉ dùng làm ví dụ; tên package thực tế phụ thuộc vào dự án:

```text
developer-portal/
├── package.json                    # Workspace và các script cấp root
├── yarn.lock                       # Khóa phiên bản dependency
├── app-config.yaml                 # Cấu hình ứng dụng
├── app-config.production.yaml      # Cấu hình theo môi trường, nếu sử dụng
├── packages/
│   ├── app/
│   │   ├── package.json
│   │   └── src/
│   │       ├── App.tsx             # Ghép trang, routes, API (frontend classic)
│   │       └── ...
│   └── backend/
│       ├── package.json
│       └── src/
│           ├── index.ts           # Ghép backend plugins (new backend system)
│           └── ...
└── plugins/
    ├── portal/                     # Plugin React cho trang portal nội bộ
    │   ├── package.json
    │   └── src/
    ├── portal-backend/             # Backend plugin cung cấp API của portal
    │   ├── package.json
    │   └── src/
    ├── portal-common/              # Contract/types chia sẻ hai phía
    │   ├── package.json
    │   └── src/
    ├── portal-react/               # React components/hooks dùng chung, nếu cần
    │   └── ...
    └── catalog-backend-module-internal/
        └── ...                    # Module mở rộng Catalog backend, nếu cần
```

Mô hình này không phải khuôn bắt buộc: `packages/app` và `packages/backend` là cách đặt tên phổ biến, còn số lượng plugin, package chia sẻ và vị trí đặt chúng có thể thay đổi. Plugin chính thức của Backstage thường được cài như dependency từ npm; **không cần chép mã nguồn của mọi plugin chính thức** vào thư mục `plugins/` của repository ứng dụng.

Monorepo thường dùng **Yarn workspaces** để nhiều package có thể phụ thuộc lẫn nhau theo tên package khai báo trong `package.json`. Cấu hình mang tính minh họa ở root:

```json
{
  "private": true,
  "workspaces": {
    "packages": ["packages/*", "plugins/*"]
  }
}
```

Thực tế, cấu hình có thể khác theo phiên bản Yarn và template Backstage. Điểm quan trọng là mỗi thư mục workspace có `package.json` riêng với `name`, dependency phù hợp và entrypoint xuất bản nội bộ. **Workspace liên kết package theo tên**, còn lockfile cố định đồ thị phiên bản dependency; đặt hai thư mục cạnh nhau không tự làm cho chúng có quyền import lẫn nhau.

## 3. Frontend app: điểm lắp ráp trải nghiệm người dùng

`packages/app` là **composition root** phía trình duyệt. Nó quyết định portal có những trang gì, hiển thị chúng trên route nào và cung cấp các API triển khai như định tuyến, nhận dạng người dùng hoặc thông báo. Ví dụ:

- Trang `/catalog` hiển thị các entity phần mềm và chủ sở hữu.
- Trang `/create` cung cấp Software Templates để khởi tạo service mới.
- Trang `/docs` hoặc tab tài liệu trên trang entity hiển thị TechDocs.
- Trang `/portal` cung cấp dashboard nội bộ do nhóm tự phát triển.

Với **frontend classic**, ứng dụng thường cấu hình `createApp`, `App.tsx`, `FlatRoutes`, `Route` và các extension hoặc trang export từ plugin. Đoạn sau chỉ minh họa thao tác **lắp ráp**; những phần `App.tsx` khác như API registry, auth provider và entity routes vẫn được giữ theo template thực tế:

```tsx
// packages/app/src/App.tsx (trích đoạn minh họa, frontend classic)
import { FlatRoutes } from '@backstage/core-app-api';
import { Route } from 'react-router-dom';
import { CatalogIndexPage } from '@backstage/plugin-catalog';
import { ScaffolderPage } from '@backstage/plugin-scaffolder';
import { PortalPage } from '@internal/plugin-portal';

const routes = (
  <FlatRoutes>
    <Route path="/catalog" element={<CatalogIndexPage />} />
    <Route path="/create" element={<ScaffolderPage />} />
    <Route path="/portal" element={<PortalPage />} />
  </FlatRoutes>
);
```

Đây là vai trò khác với **frontend plugin**: app chọn và ghép tính năng, còn plugin tự đóng gói logic UI của tính năng đó (page, component, API reference, route reference). Nếu plugin `portal` có thể tái sử dụng ở một app khác, logic của nó không nên phụ thuộc ngược vào `packages/app`.

Ở **new frontend system**, Backstage hỗ trợ cách lắp ráp dựa trên frontend extensions và feature discovery, thay vì chỉ đăng ký route thủ công theo mẫu classic. Khi bảo trì một repository, cần xác định nó đang dùng hệ thống nào qua mã nguồn thực tế rồi theo một mô hình thống nhất; không ghép nguyên xi ví dụ classic vào cấu hình new frontend system.

## 4. Backend app: điểm lắp ráp dịch vụ và plugin máy chủ

`packages/backend` là entrypoint khởi động server, ghép các backend plugin và backend module với dịch vụ nền tảng của Backstage. Trong **new backend system**, cách thể hiện thường gặp là `createBackend()` và `backend.add(...)`:

```ts
// packages/backend/src/index.ts (minh họa new backend system)
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-techdocs-backend'));
backend.add(import('@internal/plugin-portal-backend'));

backend.start();
```

Các dòng `backend.add(...)` thể hiện ý nghĩa kiến trúc: **backend app chọn plugin để chạy**; plugin tự đăng ký phần khởi tạo của nó và khai báo dịch vụ cần dùng. Trong hệ thống mới, backend plugin có thể yêu cầu `coreServices.logger`, `coreServices.httpRouter`, `coreServices.database`, `coreServices.config`, các dịch vụ danh tính/xác thực và permission phù hợp. Hạ tầng cung cấp các dịch vụ đó thông qua cơ chế dependency injection.

Backend app không nên chứa toàn bộ logic Catalog, CI/CD, TechDocs hay mọi API nghiệp vụ nội bộ. Logic đó thuộc backend plugin hoặc backend module tương ứng. Nếu logic xuất hiện trực tiếp trong entrypoint backend, việc thay thế, tái sử dụng và kiểm thử từng tính năng sẽ khó hơn.

### Backend plugin và backend module khác gì nhau?

**Backend plugin** là một năng lực cấp backend được lắp vào server, chẳng hạn Catalog, Scaffolder, TechDocs hoặc API dashboard nội bộ. **Backend module** mở rộng một backend plugin qua những extension point mà plugin ấy công bố. Ví dụ, muốn thêm **entity provider** hoặc **processor** cho Catalog, nhóm có thể viết module riêng cho Catalog thay vì sửa mã của plugin Catalog chính thức.

```text
packages/backend
  ├── @backstage/plugin-catalog-backend       (backend plugin)
  ├── @backstage/plugin-scaffolder-backend    (backend plugin)
  └── @internal/plugin-catalog-backend-module-internal
       └── đăng ký tích hợp Catalog qua extension point
```

Điều kiện quan trọng: module chỉ dùng extension point được plugin công bố, theo phiên bản tương thích. Không coi một file private bên trong plugin là API ổn định.

**Lưu ý về legacy backend:** một số dự án cũ dùng `packages/backend/src/plugins/*.ts` và một `createRouter`/`createEnv` được ghép trong `index.ts`. Đó là mẫu **legacy backend system**. New backend system thường chuyển logic vào backend plugin/module với `createBackendPlugin`, `createBackendModule` và `backend.add`. Khi nâng cấp, phải xem version và hướng dẫn migration tương ứng; không coi hai kiểu entrypoint là tương đương để copy từng đoạn mã qua lại.

## 5. Plugin và package dùng chung: phân định trách nhiệm

Một tính năng portal có cả UI và API thường nên tách thành các package theo **ranh giới runtime**, ví dụ:

| Package ví dụ | Chạy ở đâu? | Nên chứa gì? | Không nên chứa gì? |
| --- | --- | --- | --- |
| `@internal/plugin-portal` | Trình duyệt | Trang React, frontend extension, hook, API client, route | Driver DB, secret hoặc logic cấp quyền backend |
| `@internal/plugin-portal-backend` | Node.js backend | REST router, xử lý nghiệp vụ, kết nối DevOps, truy cập DB qua service | React UI và phần điều hướng app |
| `@internal/plugin-portal-common` | Cả hai phía | TypeScript types, DTO, constants và contract không phụ thuộc môi trường | `fs`, database client, Express hoặc React DOM |
| `@internal/plugin-portal-react` | Trình duyệt | Component/hook React chia sẻ cho nhiều frontend plugin | Thành phần server, secret và kết nối trực tiếp DB |
| `@internal/plugin-catalog-backend-module-internal` | Node.js backend | Phần đăng ký mở rộng Catalog qua extension point | Bản fork của Catalog plugin hoặc app bootstrap |

Đôi khi hệ sinh thái còn dùng hậu tố `-node` cho các contract hoặc tiện ích chỉ dành cho backend Node.js (chẳng hạn định nghĩa extension point hoặc interface backend). Vì vậy `-common` và `-node` không thể hoán đổi: chỉ đưa vào `-common` những gì thực sự sử dụng được ở cả browser lẫn server.

### Hướng phụ thuộc là một quy tắc kiến trúc

```mermaid
flowchart TD
    A[packages/app] --> F[plugin-portal]
    B[packages/backend] --> S[plugin-portal-backend]
    F --> C[plugin-portal-common]
    S --> C
    F --> R[plugin-portal-react]
    R --> C
    S --> N[backend contracts / -node khi cần]
```

Các mũi tên chỉ **import/dependency ở mức mã nguồn**, không phải request runtime. Những phụ thuộc sau cần tránh:

1. Frontend plugin import trực tiếp source hoặc router của backend plugin.
2. Backend plugin import từ `packages/backend` chỉ để lấy config hoặc helper; đây là phụ thuộc ngược vào app bootstrap.
3. Package `-common` phụ thuộc vào React, Node.js API hoặc thư viện server khiến browser bundle không dùng được.
4. Hai plugin import vòng tròn để gọi lẫn nhau; thay bằng shared contract, API hoặc extension point rõ ràng.
5. `packages/app` biến thành thư viện chứa mọi component dùng chung, khiến các plugin phải phụ thuộc ngược vào app.

Kiểm soát hướng phụ thuộc ngay từ `package.json` và các `import`. Một module nội bộ chỉ có ý nghĩa nếu có ranh giới API, ownership và thay đổi phiên bản được quản lý rõ.

## 6. Ví dụ end-to-end: một trang portal hiển thị dữ liệu backend

Giả sử nhóm platform muốn thêm trang **Service Health** để người phát triển xem tình trạng tích hợp của một service. Tính năng này phải trình bày trên UI, gọi API backend và có contract dữ liệu chung.

**Bước 1 — Định nghĩa contract ở package dùng chung.** TypeScript type này chỉ dùng kiểu dữ liệu cơ bản và không tham chiếu React hoặc Node.js:

```ts
// plugins/portal-common/src/types.ts
export type ServiceHealth = {
  entityRef: string;
  state: 'healthy' | 'degraded' | 'unknown';
  checkedAt: string; // Thời gian dạng ISO 8601
};
```

Type được export qua entrypoint công khai của package, rồi cả frontend và backend khai báo dependency vào `@internal/plugin-portal-common`. Một type chia sẻ giúp phát hiện sai khác lúc biên dịch; **nó không tự kiểm tra JSON ở runtime**. Dữ liệu từ hệ thống ngoài vẫn cần validate ở boundary backend.

**Bước 2 — Backend plugin cung cấp endpoint.** Ví dụ tối giản dưới đây minh họa cách tạo plugin với HTTP router ở new backend system. Dữ liệu cố định chỉ để thấy luồng gọi; hệ thống thực tế cần dùng service tích hợp, xử lý lỗi và kiểm tra quyền truy cập:

```ts
// plugins/portal-backend/src/plugin.ts
import { Router } from 'express';
import { createBackendPlugin, coreServices } from '@backstage/backend-plugin-api';
import type { ServiceHealth } from '@internal/plugin-portal-common';

export const portalBackendPlugin = createBackendPlugin({
  pluginId: 'portal',
  register(env) {
    env.registerInit({
      deps: { httpRouter: coreServices.httpRouter },
      async init({ httpRouter }) {
        const router = Router();
        router.get('/health', (_req, res) => {
          const result: ServiceHealth = {
            entityRef: 'component:default/payments-api',
            state: 'healthy',
            checkedAt: new Date().toISOString(),
          };
          res.json(result);
        });
        httpRouter.use(router);
      },
    });
  },
});

export default portalBackendPlugin;
```

Để `backend.add(import('@internal/plugin-portal-backend'))` nhận được plugin từ package, entrypoint công khai của package cần re-export giá trị mặc định này, chẳng hạn `plugins/portal-backend/src/index.ts` chứa `export { default } from './plugin';`. Tương tự, entrypoint của `portal-common` cần export kiểu `ServiceHealth` để các package khác import theo tên workspace.

Khi package này được backend app đăng ký, router được mount dưới đường dẫn API tương ứng với plugin ID; với cấu hình Backstage thường gặp, endpoint minh họa sẽ là `/api/portal/health`. Không nên hardcode origin backend trong frontend vì host, prefix hoặc proxy có thể thay đổi giữa local và production.

**Bước 3 — Frontend plugin truy cập backend qua API của Backstage.** Ví dụ một hàm trong frontend plugin có thể nhận `DiscoveryApi` và `FetchApi` để tìm đúng địa chỉ rồi gọi HTTP:

```ts
// plugins/portal/src/api/getServiceHealth.ts
import type { DiscoveryApi, FetchApi } from '@backstage/core-plugin-api';
import type { ServiceHealth } from '@internal/plugin-portal-common';

export async function getServiceHealth(
  discoveryApi: DiscoveryApi,
  fetchApi: FetchApi,
): Promise<ServiceHealth> {
  const baseUrl = await discoveryApi.getBaseUrl('portal');
  const response = await fetchApi.fetch(`${baseUrl}/health`);
  if (!response.ok) {
    throw new Error(`Portal API trả về HTTP ${response.status}`);
  }
  return (await response.json()) as ServiceHealth;
}
```

Trong React component, frontend plugin lấy những API này bằng cơ chế API reference/hook phù hợp với frontend system của repository, quản lý loading/error state rồi render dữ liệu. `packages/app` chỉ import và gắn `PortalPage` vào route. Trong sản phẩm thật, cần xác thực đầu vào và phản hồi, enforce permission ở backend, không để dữ liệu hoặc token bí mật trong trình duyệt.

**Luồng cuối cùng:** `Browser → PortalPage → DiscoveryApi/FetchApi → /api/portal/health → portal-backend → DevOps integration → response DTO → UI`. Contract chung kiểm soát hình dạng dữ liệu, còn các lớp runtime giữ trách nhiệm riêng.

## 7. Ghép Catalog, Software Templates và TechDocs trong một portal

Kiến trúc monorepo trở nên có giá trị khi nhiều tính năng Backstage cộng tác trên **cùng một mô hình entity** nhưng được triển khai bằng plugin độc lập:

| Nhu cầu | Frontend | Backend | Dữ liệu/điểm tích hợp |
| --- | --- | --- | --- |
| Tra cứu service, owner, lifecycle | Catalog UI, trang chi tiết entity | Catalog backend và các provider/processor | Entity metadata, `catalog-info.yaml`, nguồn discovery |
| Khởi tạo service qua mẫu | Scaffolder UI | Scaffolder backend và action/module | Software Template, Git provider, pipeline bootstrap |
| Đọc tài liệu cùng entity | TechDocs UI | TechDocs backend | Docs được build/publish, kho lưu trữ tài liệu |
| Xem trạng thái CI/CD hoặc cloud | Plugin UI nội bộ | Backend plugin/module tích hợp | CI/CD API, cloud API, observability systems |
| Đăng nhập và kiểm soát truy cập | Frontend auth integration | Backend identity/auth và permission integration | Identity provider, chính sách và quyền theo hành động |

**Ví dụ hành trình tự phục vụ:** người dùng mở Software Template, nhập tên và owner, Scaffolder thực thi các action phù hợp để tạo repository, cấu hình pipeline và sinh metadata entity. Catalog nhận biết entity từ nguồn đã cấu hình; người dùng vào trang entity để xem chủ sở hữu, TechDocs và trạng thái triển khai. Plugin tích hợp DevOps truy xuất dữ liệu thực tế qua backend, thay vì bổ sung thông tin động tùy tiện vào file metadata.

Tệp `catalog-info.yaml` khai báo metadata của **entity được Catalog quản lý**; nó có thể nằm trong các repository dịch vụ và được Catalog đọc từ những location đã đăng ký. Tệp này **khác** `app-config.yaml` ở root Backstage: `app-config.yaml` cấu hình chính ứng dụng portal và các tích hợp. Phân biệt hai loại file giúp không nhầm dữ liệu Catalog với thiết lập hệ thống.

Quản lý ownership cần được thiết kế xuyên suốt: metadata `spec.owner` gắn entity với group/user trong Catalog; hệ thống identity ánh xạ người đăng nhập với danh tính Backstage; permission policy quyết định ai được thực hiện hành động nhạy cảm. **Owner trong metadata tự nó không đủ để cấp quyền** tạo tài nguyên, truy cập secret hoặc chạy action có đặc quyền.

## 8. Thiết kế ranh giới khi mở rộng portal

### Khi nào thêm plugin, module hoặc shared package?

| Tình huống | Quyết định hợp lý | Lý do |
| --- | --- | --- |
| Cần một trang quản trị riêng và endpoint riêng | Frontend plugin + backend plugin; `-common` nếu có contract chia sẻ | Chia rõ trình duyệt và server |
| Chỉ muốn thêm entity processor/provider cho Catalog | Catalog backend module | Mở rộng Catalog qua extension point chính thức |
| Nhiều plugin cùng dùng type DTO hoặc entity utilities không phụ thuộc runtime | Package `-common` | Tránh sao chép contract |
| Nhiều frontend plugin tái sử dụng bảng hoặc hook React | Package `-react` | Giữ UI reusable và tránh phụ thuộc app |
| Một helper chỉ dùng cho plugin backend, cần Node.js APIs | Package `-node` hoặc thư viện backend riêng | Không kéo code backend vào browser |
| Chỉ thêm một route tới plugin UI đã có | Điều chỉnh app composition | Chưa có nhu cầu tạo package mới |

Mọi package mới đều tạo chi phí duy trì API, test và dependency. Nên tách khi có ranh giới chức năng/runtime hoặc nhu cầu tái sử dụng rõ ràng; không tách package chỉ vì có một file hay một component mới.

### Config, secret và API boundary

Tổ chức source code đúng chưa đủ để vận hành an toàn:

- Cấu hình ứng dụng được đọc qua Backstage config API/service phù hợp; giá trị thay đổi theo môi trường được quản lý bằng cấu hình triển khai. Secret và credential phải chỉ được truy cập ở backend, không đưa vào frontend config hoặc bundle JavaScript.
- Tích hợp Git, CI/CD và cloud thực hiện ở backend khi cần token đặc quyền; frontend gọi qua backend endpoint có xác thực và kiểm tra quyền tương ứng.
- Backend cần xác minh đầu vào, thiết lập timeout, xử lý rate limit/lỗi từ upstream và hạn chế trả về dữ liệu nhạy cảm. Endpoint đang hoạt động không có nghĩa endpoint đã được bảo vệ đúng chính sách.
- Khi gọi API giữa các plugin backend, ưu tiên hợp đồng dịch vụ được hỗ trợ bởi backend system hoặc giao tiếp HTTP có xác thực phù hợp; không import implementation private của plugin khác.
- Dùng `DiscoveryApi` và `FetchApi` để frontend đi qua cấu hình URL và cơ chế auth đúng của Backstage; kiểm tra CORS, base URL và reverse proxy khi triển khai.

### Versioning và migration

Các tài liệu hoặc ví dụ Backstage có thể thuộc **classic frontend**, **new frontend system**, **legacy backend** hoặc **new backend system**. Chúng khác nhau ở API lắp ráp plugin và package tích hợp. Khi mở rộng một dự án đang chạy, phải xác định hệ thống hiện dùng trước khi thêm dependency và lựa chọn các phiên bản Backstage tương thích. Tránh trộn hai kiểu bootstrap hoặc lẫn các API đã deprecate mà không có lộ trình migration.

Trong monorepo, một thay đổi ở package dùng chung có thể làm hỏng cả frontend lẫn backend. Cần quản lý API export công khai, tương thích kiểu dữ liệu, thay đổi schema HTTP, version của các package Backstage và các dependency transitive. Nếu phải đổi breaking contract, cập nhật tất cả caller trong cùng PR hoặc có chiến lược chuyển tiếp rõ ràng.

## 9. Kiểm thử và triển khai theo ranh giới kiến trúc

Một monorepo cho phép build và kiểm thử tập trung nhưng vẫn cần kiểm tra theo từng runtime:

| Lớp | Kiểm thử nên ưu tiên | Lỗi thường phát hiện |
| --- | --- | --- |
| `-common` | Unit test hàm thuần, kiểm tra type/schema contract | Field DTO sai, contract đổi không tương thích |
| Frontend plugin | Component test, API mock, loading/error/permission states | Route hỏng, render sai, thiếu xử lý lỗi |
| Backend plugin/module | Unit/integration test router, service dependencies, auth/permission và dữ liệu ngoài | HTTP sai, lỗi kết nối, xử lý quyền không đúng |
| App/backend composition | Smoke test, kiểm tra route/backend registration và cấu hình môi trường | Thiếu dependency, plugin không khởi tạo, URL sai |
| End-to-end portal | Luồng từ template → entity → docs → tích hợp | Các plugin hoạt động riêng nhưng không nối được hành trình |

Các lệnh thực thi phụ thuộc `scripts` trong `package.json` của repository. Chạy lint, type-check, build và các test liên quan đến package đã sửa; sau đó kiểm tra ít nhất một hành trình đi qua frontend và backend trong môi trường phù hợp. Workspace dependency graph có thể dùng để xác định phạm vi ảnh hưởng, nhưng test E2E vẫn cần cho những luồng kết hợp Catalog, Scaffolder và TechDocs.

Khi triển khai, frontend có thể được phục vụ cùng backend hoặc tách theo hạ tầng; backend là nơi cần cấu hình identity, permission, database, network egress và secret. Đơn vị deploy tùy kiến trúc vận hành, **không suy trực tiếp từ số package**. Mọi environment phải cấu hình URL, lưu trữ TechDocs, provider Catalog và endpoint tích hợp theo cách nhất quán.

## 10. Checklist khi xem xét một thay đổi trong Backstage monorepo

Trước khi tạo package hoặc chỉnh sửa kiến trúc, hãy trả lời các câu hỏi:

1. Thay đổi thuộc app composition, backend bootstrap, plugin tính năng hay contract dùng chung?
2. Mã này chạy trong browser, Node.js backend hay cả hai? Dependency có phù hợp runtime đó không?
3. Package đã được export qua entrypoint công khai và khai báo dependency theo tên package workspace chưa?
4. Có import ngược từ plugin vào app, phụ thuộc vòng tròn hoặc phụ thuộc private implementation của plugin khác không?
5. Backend extension có dùng extension point chính thức và service injection thay vì sửa mã plugin bên thứ ba không?
6. API từ UI đến server có dùng discovery, auth, kiểm tra input, permission và xử lý lỗi đúng không?
7. Catalog entity, owner, Software Template và TechDocs có liên kết qua metadata và route phù hợp không?
8. Những package/caller nào bị tác động bởi thay đổi contract? Build và test liên quan đã bao phủ chúng chưa?
9. Repository đang dùng classic hay new frontend/backend system? Mẫu mã mới có tương thích phiên bản hiện tại không?

Một kiến trúc tốt cho **DEVOPS_BACKSTAGE** giữ `packages/app` và `packages/backend` gọn ở vai trò **lắp ráp**, giữ tính năng trong plugin, giữ contract ở package phù hợp runtime và mở rộng plugin chính thức qua extension point được hỗ trợ. Nhờ vậy, Software Catalog, Templates, TechDocs và tích hợp DevOps có thể phát triển độc lập nhưng vẫn tạo ra một developer portal thống nhất, có thể kiểm thử và vận hành an toàn.
