# Khởi tạo package plugin và ranh giới phụ thuộc

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vì sao plugin Backstage được tổ chức thành package riêng trong Yarn workspace.
- Chọn đúng CLI template để tạo frontend plugin cho New Frontend System hoặc Legacy Frontend System.
- Khởi tạo plugin package với ID, tên package và cấu trúc source rõ ràng.
- Hiểu vai trò của package.json, backstage.role, backstage.pluginId và public entry point.
- Phân chia mã nguồn giữa frontend plugin, backend plugin, thư viện React, thư viện Node và common library.
- Thiết kế dependency graph không tạo vòng phụ thuộc hoặc import xuyên qua ranh giới plugin.
- Đăng ký package trong workspace, chạy plugin độc lập và xác minh trong ứng dụng DEVOPS_BACKSTAGE.

## 1. Vì sao cần tổ chức plugin thành package?

Backstage được xây dựng từ các package có thể kết hợp. Ứng dụng gồm frontend app, backend và nhiều plugin. Mỗi plugin đóng gói một nhóm chức năng có thể phát triển, kiểm thử, nâng cấp và phân phối độc lập.

Ví dụ trong DEVOPS_BACKSTAGE, nhóm Platform Engineering có thể xây plugin runbooks để:

- Tìm và mở runbook theo service hoặc môi trường.
- Hiển thị quy trình vận hành trên trang Software Catalog entity.
- Lấy dữ liệu từ API nội bộ thông qua backend.
- Chia sẻ các kiểu dữ liệu và client giữa plugin frontend, backend hoặc plugin khác.

Nếu toàn bộ mã được đặt trong một thư mục của app, component UI, API client, server route và kiểu dữ liệu dễ phụ thuộc lẫn nhau. Khi plugin lớn lên, thay đổi một phần có thể buộc app phải build và kiểm thử toàn bộ. Package riêng tạo ranh giới rõ ràng để nhóm phát triển có thể tái sử dụng hoặc phát hành chức năng mà không kéo theo mã nội bộ không cần thiết.

Một plugin không nhất thiết phải có đủ frontend, backend và tất cả thư viện. Hãy bắt đầu với số package tối thiểu cần thiết. Chỉ tách thư viện khi mã cần được dùng chung hoặc trở thành public API cho plugin khác.

## 2. Xác định loại plugin trước khi scaffold

Trước khi chạy CLI, xác định chức năng sẽ chạy ở đâu và cần truy cập nguồn dữ liệu nào.

| Hình thức | Nơi chạy | Khi phù hợp |
| --- | --- | --- |
| Frontend plugin độc lập | Trình duyệt | Trang thông tin tĩnh hoặc giao diện không cần backend riêng. |
| Frontend + backend plugin | Trình duyệt và Backstage backend | Cần gọi API nội bộ, bảo vệ credential, tổng hợp dữ liệu hoặc thực hiện logic phía server. |
| Frontend plugin dùng backend plugin có sẵn | Trình duyệt và backend hiện hữu | Muốn sử dụng Catalog, Scaffolder, Search hoặc API plugin đã có. |
| Frontend module | Trong một frontend plugin khác | Bổ sung extension cho plugin hiện hữu, không tạo một plugin độc lập mới. |

Ví dụ, trang hiển thị danh sách runbook tĩnh có thể chỉ cần frontend plugin. Nếu cần truy vấn hệ thống quản lý runbook bằng API key, nên đặt việc gọi API ở backend plugin; frontend gọi API của Backstage thay vì mang secret tới trình duyệt.

## 3. Tạo package bằng Backstage CLI

### 3.1. Dùng template cho New Frontend System

Trong workspace Backstage, chạy lệnh ở thư mục gốc:

```bash
yarn new --select frontend-plugin --option pluginId=runbooks
```

CLI tạo package có tên gần dạng `@@internal/plugin-runbooks` và thư mục `plugins/runbooks`. Tên package cụ thể phụ thuộc cấu hình `backstage.cli.new.globals` ở root `package.json`, chẳng hạn `namePrefix` và `namePluginInfix`.

Nếu muốn chọn bằng menu tương tác, chạy:

```bash
yarn new
```

Sau đó chọn template `frontend-plugin` và nhập plugin ID. Plugin ID nên ngắn, viết thường, dùng dấu gạch ngang khi có nhiều từ, ví dụ `service-health` hoặc `deployment-insights`.

Backstage CLI có các template riêng:

| Template | Mục đích |
| --- | --- |
| `frontend-plugin` | Frontend plugin theo New Frontend System. |
| `legacy-frontend-plugin` | Frontend plugin cho Legacy Frontend System. |
| `frontend-plugin-module` | Module bổ sung chức năng cho frontend plugin hiện hữu. |
| `backend-plugin` | Backend plugin độc lập. |
| `backend-plugin-module` | Module mở rộng backend plugin hiện hữu. |
| `plugin-web-library` | Thư viện frontend dùng chung trong hệ plugin. |
| `plugin-node-library` | Thư viện Node.js dùng chung trong hệ plugin. |
| `plugin-common-library` | Thư viện dùng chung chạy được ở frontend và backend. |

Không chọn `legacy-frontend-plugin` cho dự án mới chỉ vì tên template ngắn hơn. Template legacy dùng cơ chế wiring cũ và cần API frontend tương ứng.

### 3.2. Tên plugin và tên package

Plugin ID và package name có liên quan nhưng phục vụ mục đích khác nhau:

- Plugin ID xác định duy nhất plugin trong một Backstage app.
- Package name là định danh trong npm/Yarn workspace.
- Package role cho Backstage CLI biết package đó đóng vai trò gì.

Ví dụ plugin ID `runbooks` có thể dùng các package:

| Vai trò | Tên package minh họa |
| --- | --- |
| Frontend plugin | `@internal/plugin-runbooks` |
| Backend plugin | `@internal/plugin-runbooks-backend` |
| React library | `@internal/plugin-runbooks-react` |
| Node library | `@internal/plugin-runbooks-node` |
| Common library | `@internal/plugin-runbooks-common` |
| Frontend module tùy chọn | `@internal/plugin-runbooks-module-<name>` |
| Backend module tùy chọn | `@internal/plugin-runbooks-backend-module-<name>` |

Các package cùng plugin nên dùng chung prefix và plugin ID. Với package được phát hành, hãy chọn scope thuộc tổ chức và tuân theo quy ước tên package của Backstage.

### 3.3. Cấu hình prefix khi scaffold

Root `package.json` có thể cấu hình tên package được CLI sinh ra:

```json
{
  "name": "root",
  "backstage": {
    "cli": {
      "new": {
        "globals": {
          "namePrefix": "@acme/",
          "namePluginInfix": "backstage-plugin-"
        }
      }
    }
  }
}
```

Với cấu hình này, frontend package của plugin `runbooks` có thể được đặt tên `@acme/backstage-plugin-runbooks`. Dùng một prefix nhất quán cho các package mà tổ chức phát hành.

## 4. Cấu trúc package frontend

Sau khi scaffold, cấu trúc có thể gần như sau:

```text
plugins/
└── runbooks/
    ├── dev/
    │   └── index.tsx
    ├── src/
    │   ├── components/
    │   │   ├── RunbooksPage/
    │   │   └── RunbookList/
    │   ├── plugin.tsx
    │   ├── routes.ts
    │   ├── plugin.test.ts
    │   └── index.ts
    ├── package.json
    ├── README.md
    └── ...
```

Các file quan trọng:

| File/thư mục | Trách nhiệm |
| --- | --- |
| `src/plugin.tsx` | Khai báo frontend plugin và các extension mà plugin cung cấp. |
| `src/routes.ts` | Khai báo route reference để tránh phụ thuộc vòng giữa các page và plugin. |
| `src/index.ts` | Public entry point, export plugin instance mặc định. |
| `src/components/` | Page, card, hook và component nội bộ. |
| `src/plugin.test.ts` | Kiểm tra plugin và extension được khởi tạo đúng. |
| `dev/index.tsx` | App tối giản để chạy plugin độc lập khi phát triển. |
| `package.json` | Tên package, role, dependencies, scripts và metadata. |

### 4.1. Khai báo route reference

Trong `src/routes.ts`:

```ts
import { createRouteRef } from '@backstage/frontend-plugin-api';

export const rootRouteRef = createRouteRef();
```

Route reference là định danh route trong hệ thống frontend. Plugin có thể công bố route này để app hoặc plugin khác liên kết tới mà không phải hard-code URL nội bộ.

### 4.2. Tạo plugin instance

Trong `src/plugin.tsx`:

```tsx
import {
  createFrontendPlugin,
  PageBlueprint,
} from '@backstage/frontend-plugin-api';
import { rootRouteRef } from './routes';

const runbooksPage = PageBlueprint.make({
  params: {
    routeRef: rootRouteRef,
    path: '/runbooks',
    title: 'Runbooks',
    loader: () =>
      import('./components/RunbooksPage').then(m => <m.RunbooksPage />),
  },
});

export const runbooksPlugin = createFrontendPlugin({
  pluginId: 'runbooks',
  extensions: [runbooksPage],
  routes: {
    root: rootRouteRef,
  },
});
```

Plugin instance được tạo bằng `createFrontendPlugin`. Extension page được tạo qua `PageBlueprint`; component được tải động bằng `import()` để giữ code của page trong chunk riêng.

Plugin ID dùng kebab-case. Tên biến export nên là camelCase kèm hậu tố `Plugin`, ví dụ `runbooksPlugin`.

### 4.3. Công bố plugin qua entry point

Trong `src/index.ts`:

```ts
export { runbooksPlugin as default } from './plugin';
```

Frontend plugin instance phải là default export của package. Cách này cho phép feature discovery nhận diện plugin mà app không cần import trực tiếp từ một file nội bộ.

Không export từng extension riêng như public API nếu chúng chỉ là chi tiết triển khai. Extension có thể được truy cập thông qua plugin instance và extension ID.

### 4.4. Chạy plugin độc lập

Trong `dev/index.tsx`:

```tsx
import { createDevApp } from '@backstage/frontend-dev-utils';
import runbooksPlugin from '../src';

createDevApp({
  features: [runbooksPlugin],
});
```

Thư mục `dev/` tạo một app nhỏ chỉ nạp plugin đang phát triển. Khi cần thêm plugin hoặc API giả lập để kiểm thử, đưa feature tương ứng vào danh sách `features` hoặc cấu hình route binding phù hợp.

## 5. package.json và metadata của Backstage

Mỗi package có `package.json` riêng. Ngoài metadata npm tiêu chuẩn, Backstage sử dụng trường `backstage` để nhận diện vai trò và quan hệ của package.

Ví dụ rút gọn cho frontend plugin:

```json
{
  "name": "@internal/plugin-runbooks",
  "version": "0.1.0",
  "main": "src/index.ts",
  "backstage": {
    "role": "frontend-plugin",
    "pluginId": "runbooks"
  },
  "scripts": {
    "start": "backstage-cli package start",
    "build": "backstage-cli package build",
    "lint": "backstage-cli package lint",
    "test": "backstage-cli package test"
  }
}
```

Các trường cần chú ý:

| Trường | Ý nghĩa |
| --- | --- |
| `name` | Tên package trong npm/Yarn workspace. |
| `main` | Entry point trong workspace; package Backstage chuẩn thường trỏ tới source, ví dụ `src/index.ts`. |
| `backstage.role` | Vai trò package, ở ví dụ là `frontend-plugin`. |
| `backstage.pluginId` | Plugin ID trùng với ID truyền vào `createFrontendPlugin`. |
| `scripts` | Các lệnh start, build, lint và test do Backstage CLI cung cấp. |

Backstage CLI dùng package role để chọn cấu hình build, test và lint phù hợp. Không bỏ trường `backstage.role` hoặc tự đặt role ngoài danh sách được hỗ trợ.

### 5.1. Các package role thường gặp

| Role | Dùng cho |
| --- | --- |
| `frontend` | Ứng dụng frontend được bundle. |
| `backend` | Ứng dụng backend được bundle. |
| `frontend-plugin` | Plugin frontend. |
| `backend-plugin` | Plugin backend. |
| `frontend-plugin-module` | Module mở rộng frontend plugin. |
| `backend-plugin-module` | Module mở rộng backend plugin. |
| `web-library` | Thư viện dùng trong môi trường web. |
| `node-library` | Thư viện dành cho Node.js. |
| `common-library` | Thư viện isomorphic, chạy ở frontend và backend. |

Role phải mô tả đúng môi trường thực thi. Ví dụ, package chứa React component không được khai báo `node-library`; package common không được import React hoặc module Node-only.

### 5.2. Entry point và exports

Trong workspace, `main` và các trường entry point thường trỏ tới source. Khi chuẩn bị phát hành, Backstage CLI viết lại các đường dẫn này để trỏ tới output đã build.

Trường `exports` kiểm soát các đường dẫn public của package, gồm cả subpath export. Chỉ mở các entry point mà consumer cần sử dụng. Tránh cho package khác import trực tiếp từ đường dẫn nội bộ như `src/components/RunbooksPage`.

Trường `sideEffects` có thể đặt `false` cho frontend package không có side effect toàn cục để bundler loại bỏ code không dùng. Nếu package có đăng ký global listener hoặc side effect khi import, phải khai báo chính xác.

### 5.3. Public API và release stage

Chỉ công bố API mà nhóm sẵn sàng duy trì tương thích cho consumer:

- Export ổn định có thể nằm ở entry point chính.
- Export beta hoặc alpha phải được gắn release stage và truy cập qua subpath tương ứng theo quy ước Backstage.
- Không export extension nội bộ hoặc helper chỉ dùng trong plugin nếu không có nhu cầu tái sử dụng.

Với frontend plugin, package entry point thường chỉ export một plugin instance mặc định. Với library package, entry point export những type, client, hook hoặc component mà plugin khác được phép dùng.

## 6. Package trong Yarn workspace

Backstage project thường là monorepo sử dụng Yarn workspaces. Mỗi package có `package.json` riêng nhưng được quản lý trong cùng workspace và dùng chung lockfile.

Khi chạy `yarn new`, CLI tạo package trong thư mục `plugins/`, thêm package vào workspace theo cấu trúc dự án và có thể cập nhật dependency của app hoặc backend tùy template.

Với frontend plugin, kiểm tra:

1. Thư mục package đã được tạo dưới `plugins/runbooks`.
2. Root workspace nhận diện package mới.
3. `packages/app/package.json` có dependency tới package frontend khi template cần đăng ký trực tiếp.
4. Cấu hình feature discovery của app cho phép tự động nạp plugin nếu dự án sử dụng cơ chế này.

Trong New Frontend System, feature discovery được bật ở app mới. Ví dụ cấu hình:

```yaml
app:
  packages: all
```

Khi feature discovery hoạt động, app tự phát hiện frontend plugin trong dependency của app package. Nếu dự án chưa bật discovery, phải đăng ký plugin theo cách cài đặt frontend của phiên bản đang dùng.

### 6.1. Cài plugin vào app

Với package đã được tạo hoặc phát hành, có thể thêm dependency vào app:

```bash
yarn --cwd packages/app add @internal/plugin-runbooks
```

Trong monorepo, Yarn sẽ liên kết package workspace cục bộ khi tên package khớp. Không thêm frontend plugin vào backend package; mỗi plugin được cài ở app hoặc backend entry point tương ứng.

### 6.2. Thêm backend package

Nếu plugin có backend riêng, tạo package backend bằng template:

```bash
yarn new --select backend-plugin --option pluginId=runbooks
```

Backend package thường được đặt tại `plugins/runbooks-backend` và có role `backend-plugin`. CLI có thể thêm dependency vào `packages/backend` và đăng ký plugin trong backend entry point.

Backend plugin là package riêng. Frontend không import trực tiếp code từ backend package; frontend gọi HTTP API do backend cung cấp.

## 7. Ranh giới phụ thuộc giữa các package

Một plugin lớn có thể gồm tối đa năm package chính. Mỗi package có phạm vi runtime riêng:

| Package | Chứa nội dung | Consumer phù hợp |
| --- | --- | --- |
| Frontend plugin | Page, extension, route, UI và logic điều phối phía trình duyệt. | Backstage app. |
| React library (`-react`) | Hook, component, React context và UI API được chia sẻ. | Frontend plugin khác. |
| Backend plugin | Route, service, database access và logic phía server. | Backstage backend. |
| Node library (`-node`) | API client, helper Node và logic backend có thể tái sử dụng. | Backend plugin hoặc backend module khác. |
| Common library (`-common`) | Type, schema, model và hàm thuần không phụ thuộc môi trường. | Frontend, backend và các library khác. |

Các package library `-react`, `-node` và `-common` tạo ra public interface để plugin khác mở rộng hoặc tích hợp.

### 7.1. Sơ đồ dependency được khuyến nghị

```mermaid
flowchart TD
    APP[Backstage app] --> FE[Frontend plugin]
    FE --> REACT[React library]
    FE --> COMMON[Common library]
    REACT --> COMMON
    BACKEND[Backstage backend] --> BE[Backend plugin]
    BE --> NODE[Node library]
    BE --> COMMON
    NODE --> COMMON
    OTHERFE[Frontend plugin khác] --> REACT
    OTHERBE[Backend plugin khác] --> NODE
```

Sơ đồ thể hiện ranh giới khái niệm. Một package chỉ nên phụ thuộc các package mà runtime của nó có thể thực thi. Common library không được kéo React, DOM API hoặc Node-only module vào đồ thị dependency.

### 7.2. Khi nào đưa code vào package chính?

Giữ code trong frontend plugin hoặc backend plugin nếu chỉ plugin đó sử dụng. Chỉ tách thành library khi:

- Plugin khác cần import API đó.
- Có nhiều package trong cùng plugin cần dùng chung.
- Muốn cung cấp một hợp đồng ổn định cho bên tích hợp bên ngoài.
- Cần tách rõ code phụ thuộc runtime web, Node hoặc code dùng chung.

Không tách mọi helper thành package riêng ngay từ đầu. Mỗi package mới làm tăng chi phí quản lý version, build, test và public API.

### 7.3. Không import package triển khai của plugin khác

Không import trực tiếp từ package triển khai frontend hoặc backend của plugin khác để dùng component, service hay file nội bộ. Cách tích hợp được khuyến nghị:

- Frontend plugin chia sẻ component hoặc hook qua package `-react`.
- Backend plugin chia sẻ API client hoặc helper qua package `-node`.
- Type và model dùng chung đặt trong `-common`.
- Hai backend plugin trao đổi dữ liệu qua API/network contract, không gọi code nội bộ của nhau.

Quy tắc này giữ plugin độc lập và giảm phụ thuộc vào chi tiết triển khai có thể thay đổi mà không báo trước.

### 7.4. Ma trận dependency

| Package nguồn | Có thể phụ thuộc | Tránh phụ thuộc |
| --- | --- | --- |
| Frontend plugin | Frontend core, React library, common library và web libraries. | Backend plugin, Node library và Node-only package. |
| React library | Web libraries và common library. | Backend plugin, Node library và Node-only package. |
| Backend plugin | Backend core, Node library, common library và Node libraries. | Frontend plugin, React library và browser-only package. |
| Node library | Node libraries và common library. | Frontend plugin, React library và browser-only package. |
| Common library | Common libraries và dependency isomorphic. | Frontend/backend plugin, React library, Node library và runtime-specific API. |

Đây là quy tắc kiến trúc cho dependency runtime. Test package có thể cần dev dependency bổ sung để dựng môi trường kiểm thử, nhưng không nên để các dependency đó trở thành runtime import.

## 8. Frontend và backend giao tiếp qua hợp đồng API

Frontend plugin chạy trong trình duyệt. Backend plugin chạy trong Node.js và có thể truy cập database, credential hoặc hệ thống nội bộ theo quyền của server. Hai môi trường có ranh giới bảo mật và runtime khác nhau.

Khi plugin cần dữ liệu từ hệ thống ngoài:

1. Frontend gọi API của Backstage backend.
2. Backend xác thực người dùng hoặc service identity theo thiết kế.
3. Backend gọi API nội bộ/nhà cung cấp và giữ credential ở server.
4. Backend trả response đã chuẩn hóa cho frontend.

Không import backend plugin vào frontend plugin để gọi hàm trực tiếp. Không đặt API token trong frontend config hoặc bundle của trình duyệt.

### 8.1. Backend plugin có package riêng

Ví dụ package:

```text
plugins/
├── runbooks/
├── runbooks-backend/
├── runbooks-react/
├── runbooks-node/
└── runbooks-common/
```

Backend plugin thường dùng `createBackendPlugin` và có ID trùng với plugin ID, không kèm hậu tố `-backend`:

```ts
import { createBackendPlugin } from '@backstage/backend-plugin-api';

export const runbooksBackend = createBackendPlugin({
  pluginId: 'runbooks',
  register(env) {
    // Đăng ký router, service và các dependency phía backend.
  },
});
```

Public entry point của backend package export backend feature theo cấu trúc do CLI scaffold. Khi app dùng New Backend System, backend package được thêm vào backend entry point theo hướng dẫn của template.

### 8.2. Common library là hợp đồng dùng chung

Nếu frontend và backend cần cùng hiểu cấu trúc Runbook, đặt type/schema ở common package:

```ts
export type RunbookSummary = {
  id: string;
  title: string;
  serviceRef: string;
  severity: 'low' | 'medium' | 'high';
};
```

Common package không import React, Express, Node filesystem, database driver hoặc browser API. Chỉ đặt type, schema validation và hàm thuần có thể chạy trong cả hai môi trường.

### 8.3. Node library và React library

Node library chứa phần logic backend có thể tái sử dụng, ví dụ client gọi Runbook API, mapper hoặc helper xử lý pagination. React library chứa component, hook và UI abstraction có thể dùng bởi nhiều frontend plugin.

Nếu chỉ backend plugin runbooks dùng API client, có thể để client trong backend package. Chỉ tách sang Node library khi plugin backend khác cần dùng hoặc khi muốn công bố API đó cho consumer.

## 9. Quản lý dependencies đúng ranh giới

### 9.1. dependencies và devDependencies

Phân loại package theo lúc chúng cần được sử dụng:

| Nhóm | Dùng cho | Ví dụ |
| --- | --- | --- |
| dependencies | Import khi package chạy hoặc được consumer sử dụng. | Frontend plugin API, thư viện UI, runtime client. |
| devDependencies | Chỉ cần để phát triển, lint, test hoặc build package. | Backstage CLI, Jest, TypeScript types và test utilities. |
| peerDependencies | Khai báo package mà consumer cần cung cấp tương thích khi package được thiết kế theo mô hình peer. | Một số framework/library dependency theo template package. |

Không đưa Backstage CLI vào runtime dependency. CLI là công cụ phát triển/build và phải là development dependency.

Để tránh xung đột, giữ cấu hình dependency do template tạo ra làm điểm xuất phát. Khi thêm thư viện, dùng Yarn trong đúng workspace/package và kiểm tra dependency graph sau khi cài.

### 9.2. Đặt package vào đúng workspace

Ví dụ thêm thư viện UI vào frontend package:

```bash
yarn workspace @internal/plugin-runbooks add @backstage/ui
```

Thêm thư viện chỉ phục vụ test vào development dependency:

```bash
yarn workspace @internal/plugin-runbooks add -D @testing-library/react
```

Lệnh thực tế phụ thuộc package manager và template của workspace. Dùng đúng package name đang có trong `package.json`; không thêm dependency vào root package nếu nó chỉ được một plugin sử dụng.

### 9.3. Không tạo dependency vòng

Ví dụ sai:

```text
frontend plugin -> backend plugin
backend plugin  -> frontend plugin
common library  -> frontend plugin
common library  -> node library
```

Ví dụ đúng:

```text
frontend plugin -> react library -> common library
backend plugin  -> node library  -> common library
frontend plugin ----------------> common library
backend plugin  ----------------> common library
```

Common library nằm ở đáy dependency graph. Nó không biết component nào sẽ dùng mình và không chứa logic phụ thuộc môi trường.

## 10. Version compatibility và release stage

Backstage có release umbrella gồm nhiều package đã được xác minh tương thích. Version từng npm package vẫn có thể khác version release Backstage, vì vậy không nên suy luận version của package chỉ từ số release của app.

Các quy tắc tương thích cần nhớ:

- Các package thuộc cùng nhóm App Core trong một frontend/backend setup phải dùng cùng Backstage release.
- App Core phải cùng hoặc mới hơn Plugin Core mà app sử dụng.
- Các package Plugin Core và Library của cùng một plugin phải cùng Backstage release.
- Frontend plugin và backend plugin tương ứng phải cùng release; khi triển khai cập nhật, backend phải được deploy trước hoặc cùng lúc với frontend.
- Plugin Core và Library có thể ở release cũ hơn App Core; việc cài trùng một số library package cũng có thể được hỗ trợ.

### 10.1. Cập nhật version

Backstage CLI có lệnh cập nhật các package Backstage:

```bash
yarn backstage-cli versions:bump
```

Lệnh này cập nhật các package theo release line mặc định. Nếu cần thử release line tiếp theo, CLI có option riêng; chỉ dùng khi nhóm chủ động chấp nhận rủi ro tương thích của prerelease.

Nếu workspace dùng Backstage Yarn plugin, dependency của package Backstage có thể dùng range `backstage:^` và được giải quyết dựa trên `backstage.json`. Không áp dụng cú pháp này nếu workspace chưa cài plugin và chưa có cấu hình tương ứng.

### 10.2. Alpha, beta và public exports

Backstage đánh dấu độ ổn định của từng export:

| Release stage | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `@public` | API ổn định, có thể dùng từ entry point chính. | Import từ package entry point chính. |
| `@beta` | API đang thử nghiệm có kiểm soát. | Import từ subpath theo release stage. |
| `@alpha` | API chưa ổn định, có thể thay đổi đáng kể. | Import từ subpath alpha. |

Không dùng API alpha trong public API của package nếu chưa chấp nhận chi phí nâng cấp khi Backstage thay đổi. Nếu cần dùng alpha export, ghi rõ phạm vi và kiểm tra lại khi nâng cấp release.

## 11. Metadata cho package được phát hành

Package nội bộ chỉ chạy trong workspace có thể bắt đầu với metadata tối thiểu do CLI tạo. Khi phát hành lên npm registry hoặc registry nội bộ, cần hoàn thiện metadata package và public exports.

Các trường Backstage có thể cần:

| Trường | Áp dụng cho | Ý nghĩa |
| --- | --- | --- |
| `backstage.role` | Mọi Backstage package | Vai trò của package. |
| `backstage.pluginId` | Package thuộc plugin | Plugin ID tương ứng. |
| `backstage.pluginPackages` | Package chính của plugin | Danh sách các package cùng plugin, không bao gồm module. |
| `backstage.pluginPackage` | Package module | Package plugin mà module mở rộng. |
| `backstage.features` | Package công bố feature | Subpath export và loại feature được package cung cấp. |

Một số trường được CLI tạo tự động khi chạy quy trình prepack/fix; không cần tự điền nếu CLI có thể suy ra chính xác.

### 11.1. Kiểm tra metadata trước khi publish

Trong root `package.json`, nhiều workspace thiết lập script:

```json
{
  "scripts": {
    "fix": "backstage-cli repo fix --publish"
  }
}
```

Sau đó chạy:

```bash
yarn fix
yarn fix --check
```

`yarn fix` có thể bổ sung hoặc cập nhật metadata mà CLI suy ra được. `yarn fix --check` dùng trong CI để phát hiện package còn thiếu metadata cần thiết.

Lệnh `backstage-cli package prepack` cũng thực hiện kiểm tra và chuẩn bị package trước khi đóng gói. Hãy chạy theo quy trình release của workspace thay vì phát hành package chỉ dựa trên việc app chạy được ở local.

## 12. Phát triển, kiểm tra và tích hợp plugin

### 12.1. Chạy plugin ở chế độ độc lập

Từ thư mục package:

```bash
cd plugins/runbooks
yarn start
```

CLI chạy dev server dùng `dev/index.tsx`, hỗ trợ hot reload. Cách này phù hợp để phát triển page/component mà không cần khởi động toàn bộ portal.

### 12.2. Chạy toàn bộ Backstage app

Từ root workspace, chạy app theo script của dự án:

```bash
yarn start
```

Nếu plugin đã được thêm vào app và feature discovery hoạt động, mở đường dẫn do PageBlueprint khai báo, ví dụ `http://localhost:3000/runbooks`.

Nếu plugin không xuất hiện:

1. Kiểm tra dependency của app package.
2. Kiểm tra plugin package có `backstage.role: frontend-plugin` và `backstage.pluginId` đúng không.
3. Kiểm tra app feature discovery và `app.packages`.
4. Kiểm tra default export trong `src/index.ts`.
5. Kiểm tra log build/dev server và lỗi import.

### 12.3. Kiểm tra package

Chạy các script package:

```bash
yarn workspace @internal/plugin-runbooks lint
yarn workspace @internal/plugin-runbooks test
yarn workspace @internal/plugin-runbooks build
```

Kiểm tra TypeScript toàn workspace bằng script đã cấu hình trong root package:

```bash
yarn tsc:full
```

Tên script có thể khác giữa các workspace. Dùng script thực tế được scaffold và CI của dự án. Mục tiêu là kiểm tra package độc lập và dependency graph toàn workspace trước khi tích hợp.

### 12.4. Những gì cần kiểm tra trong pull request

- Plugin ID và package name theo đúng quy ước.
- Package role và pluginId được khai báo chính xác.
- Frontend package không import backend package hoặc Node-only module.
- Backend package không import React hoặc browser-only module.
- Common library không import frontend/backend dependency.
- Package khác chỉ import public entry point/library API, không import file nội bộ.
- Dependency runtime và dev dependency được phân loại đúng.
- Route reference, page extension và default export được kiểm tra.
- Version Backstage và plugin package tuân theo skew policy.
- README mô tả chức năng, cách cài, cấu hình và các giới hạn cần biết.

## 13. Lựa chọn package layout cho DEVOPS_BACKSTAGE

Giả sử nhóm Platform Engineering phát triển plugin Runbooks. Có thể bắt đầu với frontend package duy nhất nếu dữ liệu runbook là tĩnh hoặc được đọc từ API plugin hiện có. Khi cần API riêng và chia sẻ logic, mở rộng thành các package sau:

```text
plugins/
├── runbooks/
│   ├── src/                 # Frontend plugin và extensions
│   └── package.json
├── runbooks-backend/
│   ├── src/                 # Router và backend services
│   └── package.json
├── runbooks-react/
│   ├── src/                 # Hook và component dùng chung
│   └── package.json
├── runbooks-node/
│   ├── src/                 # API client và helper Node
│   └── package.json
└── runbooks-common/
    ├── src/                 # Type, schema và model dùng chung
    └── package.json
```

Không cần tạo cả năm package ngay từ đầu. Có thể phát triển frontend plugin trước, sau đó tách backend, React library, Node library hoặc common library khi có consumer thực tế.

### 13.1. Bảng quyết định đặt mã nguồn

| Câu hỏi | Nơi đặt mã |
| --- | --- |
| Chỉ page này sử dụng component? | Frontend plugin. |
| Nhiều frontend plugin dùng chung hook/component? | React library. |
| Chỉ backend plugin này gọi một API ngoài? | Backend plugin. |
| Nhiều backend plugin cần cùng API client? | Node library. |
| Frontend và backend cần cùng type/schema? | Common library. |
| Cần thêm một tính năng tùy chọn cho plugin hiện hữu? | Frontend module hoặc backend module. |

### 13.2. Thêm module thay vì tạo plugin mới

Nếu muốn bổ sung một phần chức năng tùy chọn cho plugin đã có, dùng module template:

```bash
yarn new --select frontend-plugin-module
```

Hoặc:

```bash
yarn new --select backend-plugin-module
```

Module gắn với plugin ID của plugin đích và có module ID riêng. Nó được cài cùng plugin mà nó mở rộng. Module không phải plugin độc lập và không nên được dùng để thay thế package library chia sẻ API.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| CLI không có template frontend-plugin | Backstage CLI cũ hoặc cấu hình template bị thay thế. | Kiểm tra phiên bản CLI và cấu hình backstage.cli.new.templates. |
| Plugin tạo ra dùng API frontend legacy | Chọn nhầm legacy-frontend-plugin. | Tạo bằng frontend-plugin hoặc chuyển wiring theo New Frontend System. |
| App không phát hiện plugin | Dependency chưa nằm trong app package hoặc feature discovery chưa bật. | Kiểm tra packages/app/package.json và app.packages. |
| Plugin ID bị trùng | Hai package trong cùng app dùng chung pluginId. | Chọn ID duy nhất trong ứng dụng và đồng bộ tên package. |
| Plugin không được nhận diện là Backstage package | Thiếu backstage.role hoặc role sai. | Bổ sung role đúng theo template và chạy repo fix. |
| Plugin không được export khi import package | src/index.ts không export default plugin instance. | Khai báo default export ở public entry point. |
| Import nội bộ hoạt động local nhưng lỗi khi publish | Consumer import đường dẫn không có trong exports. | Chỉ import public entry point/subpath đã khai báo. |
| Frontend build báo lỗi module Node | Frontend import package node-library hoặc backend package. | Chuyển code Node-only về backend/node library. |
| Backend build báo lỗi window/document/React | Backend import code phụ thuộc browser. | Di chuyển UI vào frontend/react library. |
| Common package không chạy ở một runtime | Common library phụ thuộc API riêng của Node hoặc browser. | Giữ common ở type/schema/hàm thuần; chuyển logic sang library đúng runtime. |
| Dependency graph có vòng lặp | Các package import chéo nhau hoặc common biết frontend/backend. | Thiết kế lại dependency một chiều và dùng API contract. |
| Package role khiến CLI chọn sai build/test config | Role khai báo không khớp nội dung package. | Chọn đúng frontend-plugin, backend-plugin, web-library, node-library hoặc common-library. |
| Plugin và backend plugin không tương thích | Hai package thuộc các Backstage release khác nhau. | Đồng bộ release theo skew policy; deploy backend trước hoặc cùng frontend. |
| Publish thất bại ở prepack | Thiếu pluginId, pluginPackages, exports hoặc metadata khác. | Chạy backstage-cli repo fix --publish rồi kiểm tra bằng prepack. |
| Package dùng alpha API bị lỗi sau upgrade | Export alpha thay đổi giữa release. | Kiểm tra changelog/API report và thay bằng public API khi có thể. |

## 15. Bài thực hành: khởi tạo Runbooks frontend plugin

### Đề bài

DEVOPS_BACKSTAGE cần một trang Runbooks để lập trình viên tìm hướng dẫn xử lý sự cố theo service. Hãy tạo frontend plugin có ID `runbooks` bằng New Frontend System và xác định ranh giới package nếu sau này cần backend API.

### Bước 1. Scaffold plugin

Chạy từ root Backstage workspace:

```bash
yarn new --select frontend-plugin --option pluginId=runbooks
```

Kiểm tra thư mục `plugins/runbooks` và các file do CLI tạo.

### Bước 2. Kiểm tra package metadata

- Tên package theo scope của workspace.
- Role là frontend-plugin.
- Plugin ID là runbooks.
- Entry point trỏ tới src/index.ts.
- Scripts start, build, lint và test có mặt.

### Bước 3. Khai báo page extension

- Tạo route reference trong routes.ts.
- Tạo PageBlueprint trong plugin.tsx.
- Đặt path /runbooks.
- Tải component RunbooksPage bằng dynamic import.
- Export plugin instance mặc định trong src/index.ts.

### Bước 4. Chạy plugin

Chạy dev server độc lập, mở page và xác nhận route hoạt động. Sau đó cài plugin vào app và xác minh feature discovery nhận diện.

### Bước 5. Thiết kế bước mở rộng

Giả sử Runbooks cần đọc API nội bộ có credential:

- Frontend plugin chỉ gọi API Backstage.
- Backend plugin gọi Runbook API và giữ credential ở server.
- Common library định nghĩa RunbookSummary.
- Node library chỉ được tạo khi API client cần được chia sẻ.
- React library chỉ được tạo khi component/hook cần dùng ở nhiều frontend plugin.

### Tiêu chí hoàn thành

- [ ] Chọn đúng frontend-plugin template.
- [ ] Plugin ID duy nhất và dùng kebab-case.
- [ ] Package có role và pluginId đúng.
- [ ] Frontend plugin instance là default export.
- [ ] Page extension và route reference hoạt động.
- [ ] Plugin chạy độc lập trong dev server.
- [ ] Plugin được phát hiện trong app hoặc được đăng ký theo cơ chế của workspace.
- [ ] Frontend không phụ thuộc backend package.
- [ ] Common library không phụ thuộc React hoặc Node-only API.
- [ ] Biết khi nào cần backend plugin, React library, Node library hoặc common library.

### Câu hỏi tự kiểm tra

**1. Vì sao Backstage plugin được tổ chức thành package riêng?**

Để cô lập chức năng, quản lý dependencies, tái sử dụng, kiểm thử và phát hành độc lập.

**2. Khi nào chọn frontend-plugin và khi nào chọn legacy-frontend-plugin?**

Chọn frontend-plugin cho New Frontend System. Chỉ chọn legacy-frontend-plugin khi ứng dụng vẫn dùng Legacy Frontend System.

**3. backstage.role và backstage.pluginId khác nhau thế nào?**

Role mô tả loại package trong build system. Plugin ID xác định plugin mà package thuộc về và phải khớp ID trong createFrontendPlugin/createBackendPlugin.

**4. Vì sao frontend không import backend plugin?**

Hai package chạy ở runtime khác nhau. Frontend cần giao tiếp với backend qua HTTP/API contract, không chia sẻ trực tiếp code server.

**5. Khi nào cần common library?**

Khi frontend và backend cần chia sẻ type, schema hoặc hàm thuần không phụ thuộc môi trường.

**6. Tại sao không đưa mọi helper vào library package?**

Mỗi package tạo thêm chi phí quản lý version, build, test và public API. Chỉ tách khi có nhu cầu dùng chung thực tế.

**7. Vì sao phải tuân thủ Backstage skew policy?**

Các package được kiểm thử theo nhóm release. Version lệch không đúng quy tắc có thể tạo lỗi runtime hoặc type incompatibility.

**8. Công cụ nào kiểm tra metadata package trước khi publish?**

Backstage CLI có `repo fix --publish` và `package prepack` để bổ sung/kiểm tra metadata trước khi phát hành.

## Tài liệu tham khảo

- [Backstage — Scaffolding a Frontend Plugin](https://backstage.io/docs/golden-path/plugins/frontend/first-steps/): tạo package frontend bằng CLI, cấu trúc thư mục, entry point và xác minh plugin.
- [Backstage — CLI Templates](https://backstage.io/docs/tooling/cli/templates/): template frontend-plugin, legacy-frontend-plugin, backend-plugin và các library package.
- [Backstage — Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/): createFrontendPlugin, plugin ID, extension, route và default export.
- [Backstage — Building Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/): PageBlueprint, routes, dev server và Utility APIs.
- [Backstage — Package Metadata](https://backstage.io/docs/tooling/package-metadata/): package name, entry points, backstage.role, pluginId, exports và publish metadata.
- [Backstage — Architecture Overview](https://backstage.io/docs/next/overview/architecture-overview/): app/backend entry points, plugin package architecture và ranh giới frontend/backend/common.
- [Backstage — Build System](https://backstage.io/docs/tooling/cli/build-system/): package roles, scripts, build, lint, test và development flow.
- [Backstage — Release & Versioning Policy](https://backstage.io/docs/overview/versioning-policy/): Backstage release, package skew policy và release stages.
- [Backstage — Keeping Backstage Updated](https://backstage.io/docs/getting-started/keeping-backstage-updated/): versions:bump, Yarn plugin và xử lý dependency mismatch.

## Kết luận

Khởi tạo plugin Backstage đúng cách bắt đầu bằng việc chọn template và plugin ID phù hợp, sau đó để CLI tạo package trong workspace. Frontend plugin công bố một plugin instance qua default entry point; package metadata xác định role và plugin ID để Backstage tooling xử lý đúng. Khi plugin mở rộng, frontend, backend, React library, Node library và common library cần giữ dependency một chiều theo runtime. Chỉ tách package khi có nhu cầu tái sử dụng hoặc public API rõ ràng. Tuân thủ naming convention, exports, package roles và skew policy giúp DEVOPS_BACKSTAGE phát triển plugin độc lập mà vẫn tương thích với nền tảng.
