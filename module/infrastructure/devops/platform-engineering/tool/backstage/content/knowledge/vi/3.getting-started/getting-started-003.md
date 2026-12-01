# Khảo sát cấu trúc packages, plugins và workspace trong Backstage

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một dự án Backstage thường được tổ chức dưới dạng **monorepo** với nhiều **Yarn workspaces**.
2. Phân biệt **workspace**, **package**, **ứng dụng frontend**, **ứng dụng backend**, **plugin** và **plugin module**.
3. Đọc cấu trúc thư mục từ gốc dự án đến mã nguồn plugin, nhận diện vai trò của `package.json`, `app-config.yaml`, `catalog-info.yaml` và các entry point.
4. Lần theo đường đi từ **Software Catalog**, metadata sở hữu, **Software Templates**, **TechDocs** đến backend và công cụ DevOps liên quan.
5. Xác định vị trí thích hợp để cài đặt package, phát triển plugin nội bộ, chia sẻ kiểu dữ liệu và quản lý phụ thuộc.
6. Thực hiện một lượt **khảo sát chỉ đọc** và tạo bản đồ kiến trúc cơ bản cho dự án Backstage trước khi sửa mã nguồn.

> **Ngữ cảnh module DEVOPS_BACKSTAGE:** Mục tiêu của module là xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời thực hành plugin, tích hợp DevOps, quản lý danh tính và triển khai portal an toàn. Bài này tập trung vào cách **đọc và hiểu cấu trúc mã nguồn** làm nền tảng cho những công việc đó.

## 1. Phân biệt năm khái niệm dễ nhầm lẫn

Backstage là một **nền tảng có khả năng mở rộng bằng plugin**. Một dự án Backstage triển khai cho tổ chức thường đặt nhiều gói JavaScript/TypeScript trong cùng một kho mã nguồn để sử dụng thống nhất hệ thống build, quản lý phiên bản và quy trình phát triển.

| Khái niệm | Bản chất | Ví dụ | Điều cần ghi nhớ |
| --- | --- | --- | --- |
| **Monorepo** | Một repository chứa nhiều project hoặc package liên quan | Repository `developer-portal` | Đây là cách tổ chức mã nguồn, không tự nói lên số lượng dịch vụ deploy |
| **Workspace** | Một package được công cụ quản lý gói nhận diện trong cấu hình workspaces | `packages/app`, `packages/backend`, `plugins/release-insights` | Workspace có `package.json` riêng và có thể phụ thuộc workspace khác |
| **Package** | Đơn vị mã nguồn/dependency có tên, phiên bản, scripts và exports | `@backstage/plugin-catalog` hoặc `@internal/plugin-release-insights` | Có thể là package nội bộ hoặc được phát hành lên registry |
| **App/backend** | Các package đầu vào để chạy portal | `packages/app`, `packages/backend` | Thường là hai entry point riêng, có vai trò runtime khác nhau |
| **Plugin/module** | Đơn vị chức năng mở rộng một hệ thống frontend/backend | Catalog frontend plugin, Catalog backend plugin, SCM module | Một tính năng nghiệp vụ có thể trải qua nhiều package |

**Không đồng nhất plugin với một thư mục UI.** Plugin có thể là package chạy trên frontend, backend, module tích hợp hoặc thư viện dùng chung. Tương tự, một workspace không nhất thiết là một ứng dụng độc lập để chạy production.

Trong Backstage, **frontend** trình bày các trang, thẻ và tương tác người dùng; **backend** thực thi các nghiệp vụ phía máy chủ như đồng bộ Catalog, tương tác API, quản lý tác vụ scaffolding và xử lý tích hợp cần quyền máy chủ. Cả hai có thể ở cùng monorepo nhưng chạy như những tiến trình/chức năng riêng.

## 2. Bức tranh tổng thể của dự án Backstage

Khi khởi tạo một dự án bằng công cụ chính thức, bạn thường thấy bộ khung rút gọn:

```text
developer-portal/
├── app-config.yaml
├── catalog-info.yaml
├── package.json
├── yarn.lock
└── packages/
    ├── app/
    │   ├── package.json
    │   └── src/
    └── backend/
        ├── package.json
        └── src/
```

**Đây là cấu trúc minh họa**, không phải bộ danh sách file cố định của mọi phiên bản. Khi dự án phát triển, có thể xuất hiện thêm `app-config.local.yaml`, `app-config.production.yaml`, `.yarnrc.yml`, `tsconfig.json`, `plugins/`, `examples/`, `docs/`, Dockerfile, CI configuration hoặc các thư mục tùy biến. Một số tệp chỉ xuất hiện khi người phát triển chủ động thêm chúng.

Một cấu trúc mở rộng có plugin nội bộ có thể trông như sau:

```text
developer-portal/
├── app-config.yaml                 # Cấu hình chung của Backstage
├── app-config.production.yaml      # Cấu hình dành riêng môi trường, nếu có
├── catalog-info.yaml               # Descriptor entity, nếu dự án cung cấp
├── package.json                    # Scripts và danh sách workspaces
├── yarn.lock                       # Khóa phiên bản dependency
├── .yarnrc.yml                     # Cấu hình Yarn, nếu được sử dụng
├── packages/
│   ├── app/                        # Frontend app
│   │   ├── package.json
│   │   └── src/
│   │       ├── App.tsx             # Điểm lắp ráp frontend trong nhiều mẫu app
│   │       └── index.tsx           # Entry point trong một số mẫu
│   └── backend/                    # Backend app
│       ├── package.json
│       └── src/
│           └── index.ts           # Điểm đăng ký backend features
└── plugins/                         # Các plugin tự phát triển, nếu có
    ├── release-insights/            # Plugin frontend ví dụ
    │   ├── package.json
    │   ├── dev/
    │   └── src/
    ├── release-insights-backend/    # Plugin backend ví dụ
    │   ├── package.json
    │   └── src/
    └── release-insights-common/     # Kiểu dữ liệu dùng chung, nếu cần
        ├── package.json
        └── src/
```

Đừng tìm cách sửa mọi thư mục ngay khi mới tạo app. Bước khảo sát nhằm trả lời **mã nguồn nằm ở đâu**, **ai tiêu thụ package đó**, **nó chạy ở runtime nào** và **nơi cấu hình việc đăng ký**.

### 2.1. Tập trung vào ranh giới, không chỉ tên folder

```mermaid
flowchart TB
    DEV[Developer trong trình duyệt] --> APP[packages/app<br/>Frontend Backstage]
    APP -->|HTTP API qua quyền phù hợp| BACK[packages/backend<br/>Backend Backstage]
    APP --> FP[Frontend plugins<br/>Trang, thẻ, extension]
    BACK --> BP[Backend plugins và modules]
    BP --> GIT[Git / SCM]
    BP --> CI[CI/CD và công cụ DevOps]
    BP --> DOCS[Catalog, TechDocs và dịch vụ dữ liệu]
    IDP[Identity Provider / SSO] -.-> APP
    IDP -.-> BACK
    COMMON[Shared types / common package] -.-> FP
    COMMON -.-> BP
```

Các mũi tên cho biết hướng tương tác khái niệm. SSO, đăng nhập và kiểm tra quyền cụ thể tùy cơ chế xác thực của dự án. Plugin frontend không nên cất token máy chủ hoặc tự truy cập tài nguyên bí mật chỉ vì package backend và frontend nằm chung repository.

## 3. Khám phá các tệp ở thư mục gốc

### 3.1. `package.json` gốc: định nghĩa workspace và scripts chung

Một ví dụ cấu hình **minh họa** (không phải bản sao chính xác của mọi dự án Backstage):

```json
{
  "name": "developer-portal",
  "private": true,
  "workspaces": [
    "packages/*",
    "plugins/*"
  ],
  "scripts": {
    "start": "backstage-cli repo start"
  }
}
```

Hãy đọc ba nội dung:

- `private`: repository ứng dụng thường được quản lý nội bộ, không chủ đích phát hành package gốc lên registry.
- `workspaces`: quy tắc đường dẫn nơi Yarn tìm các package; glob phải phù hợp thư mục thực tế.
- `scripts`: lệnh dùng chung như `start`, `build`, `lint`, `test` hoặc kiểm tra TypeScript. **Danh sách và cách triển khai chính xác do project quyết định.**

Không nên thêm dependency của plugin frontend vào `dependencies` của root chỉ vì root là nơi chạy lệnh Yarn. Package nào sử dụng dependency thì thông thường package đó phải khai báo dependency của mình.

### 3.2. `yarn.lock` và cấu hình trình quản lý gói

`yarn.lock` ghi lại các phiên bản dependency đã được giải quyết, hỗ trợ cài đặt lặp lại giữa máy thành viên và CI. Các tệp như `.yarnrc.yml` cho biết cấu hình Yarn (nếu có), nhưng phiên bản Yarn và chế độ liên kết package có thể khác giữa các dự án.

Khi khảo sát, hãy ghi lại:

- Node.js và Yarn được dự án yêu cầu qua `engines`, cấu hình hoặc hướng dẫn chính thức phù hợp phiên bản.
- `packageManager` nếu có trong `package.json`.
- Cấu hình workspace và cách resolver liên kết package cục bộ.
- Script kiểm thử/build được dự án cung cấp; không tự giả định một lệnh tồn tại.

### 3.3. `app-config.yaml` và file cấu hình theo môi trường

`app-config.yaml` mô tả cấu hình runtime của Backstage. Ví dụ các nhóm cấu hình thường cần nhận diện:

| Nhóm cấu hình | Mục đích khi khảo sát |
| --- | --- |
| `app` | Địa chỉ frontend, thông tin giao diện và cấu hình tính năng frontend |
| `backend` | Địa chỉ API, kết nối dịch vụ và cấu hình backend |
| `auth` | Cơ chế đăng nhập, nhà cung cấp danh tính và các thiết lập liên quan |
| `catalog` | Nguồn khai báo/thu thập entity và quy tắc Catalog |
| `integrations` | Điểm kết nối với GitHub, GitLab hoặc nguồn SCM khác nếu dự án dùng |
| `techdocs` | Cơ chế xây dựng/lưu trữ/hiển thị tài liệu phù hợp hệ thống |
| `permission` hoặc cấu hình plugin riêng | Chính sách và điểm tích hợp liên quan đến phân quyền, nếu được khai báo |

Một số giá trị nhạy cảm được truyền qua **biến môi trường và bộ quản lý bí mật**. Không đưa token thực, private key hay mật khẩu vào ví dụ, mã nguồn frontend hoặc lịch sử Git. Cấu hình có thể khác giữa local và production; cần đọc chính xác chuỗi config được nạp ở từng môi trường.

### 3.4. `catalog-info.yaml` không phải `app-config.yaml`

Hai file này có tên gần nhau nhưng chức năng khác nhau:

| File | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| `app-config.yaml` | Backstage chạy và kết nối hệ thống ra sao? | `backend.baseUrl`, nguồn Catalog, tích hợp SCM |
| `catalog-info.yaml` | Một thành phần hoặc tập entity là gì, ai sở hữu? | `Component`, `Group`, `System`, `spec.owner` |

Ví dụ một descriptor service:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: API xử lý thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: checkout
```

Để tham chiếu `owner` và `system` có giá trị, Catalog cần có entity `Group` tương ứng và `System` tương ứng. Sự tồn tại của file YAML trong repository **chưa bảo đảm** nó đã được Catalog thu thập: cần cấu hình đăng ký/đọc entity phù hợp.

## 4. `packages/app`: cửa vào của frontend portal

`packages/app` là package chạy ứng dụng giao diện. Tại đây, bạn tìm thấy phần mã lắp ráp frontend, các dependency UI và cách plugin xuất hiện trong portal.

| Vị trí thường gặp | Vai trò |
| --- | --- |
| `packages/app/package.json` | Khai báo dependency frontend và scripts của app |
| `packages/app/src/App.tsx` | Thiết lập hoặc lắp ráp ứng dụng frontend trong nhiều mẫu Backstage |
| `packages/app/src/index.tsx` hoặc entry point tương đương | Khởi chạy React app theo template |
| `packages/app/src/components/` | Các thành phần UI cấp app, nếu dự án tạo riêng |
| Các file layout/route/extension overrides | Điều chỉnh điều hướng, trang Catalog, thẻ entity, quyền hiển thị |

### 4.1. Frontend system mới và ứng dụng cũ

Backstage hiện có **frontend system mới**. Trong các mẫu mới, việc xây dựng app thường đi qua `createApp` từ `@backstage/frontend-defaults`; plugin có thể được **feature discovery** nhận diện tự động khi app khai báo dependency và cấu hình thích hợp.

Ví dụ lắp ráp app thủ công bằng một feature **đã được định nghĩa ở nơi khác**:

```tsx
// packages/app/src/App.tsx (ví dụ tối giản cho new frontend system)
import { createApp } from '@backstage/frontend-defaults';
import { internalPlugin } from './plugins';

const app = createApp({
  features: [internalPlugin],
});

export default app.createRoot();
```

Đoạn trên **chỉ minh họa nơi lắp ghép**; nó giả định module `./plugins` đã xuất `internalPlugin` hợp lệ. App mới sử dụng feature discovery có thể không cần thêm từng plugin vào mảng `features`.

Trong các mã nguồn **legacy frontend**, bạn có thể thấy `createApp` từ `@backstage/app-defaults`, `createPlugin` từ `@backstage/core-plugin-api`, các route và component được nối thủ công. Khi khảo sát một dự án có sẵn, **xác định hệ frontend bằng import thực tế** rồi mới quyết định cách đăng ký plugin. Không ghép ngẫu nhiên ví dụ API mới với cấu hình legacy.

### 4.2. Ranh giới frontend

Frontend nên đảm nhiệm điều hướng, biểu diễn entity, tương tác và gọi API được cấp quyền. Các nghiệp vụ cần khóa bí mật, truy vấn hệ thống nội bộ không công khai hoặc thực thi tác vụ đặc quyền nên đặt ở backend/plugin phù hợp.

Ví dụ một trang “Release Insights” có thể hiển thị lịch sử deployment của `payment-api`. UI chỉ gửi yêu cầu có ngữ cảnh người dùng; backend xử lý kết nối tới hệ thống CI/CD, kiểm tra quyền và định dạng dữ liệu trả về.

## 5. `packages/backend`: cửa vào của các backend feature

`packages/backend` là package lắp ráp backend Backstage. Nhiều mẫu dùng **backend system mới**, nơi ứng dụng gọi `createBackend` và đăng ký từng plugin/module bằng `backend.add`.

Ví dụ tối giản về hình thức:

```ts
// packages/backend/src/index.ts (minh họa cấu trúc)
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-techdocs-backend'));

backend.start();
```

Đoạn code mô tả cách kết nối backend features. Các package cần được cài đúng vào `packages/backend`, cấu hình runtime đáp ứng yêu cầu của từng plugin và các module tùy nhu cầu. Đoạn ví dụ không có nghĩa là đã cấu hình provider SCM, identity, quyền hay storage phục vụ production.

| Thành phần | Trách nhiệm chính khi khảo sát |
| --- | --- |
| `createBackend` | Tạo và khởi động ứng dụng backend |
| `backend.add(...)` | Đăng ký backend plugin hoặc module hỗ trợ |
| Catalog backend | Đăng ký, đồng bộ, xử lý và phục vụ entity Catalog |
| Scaffolder backend | Chạy tác vụ Software Templates và các action đã được cho phép |
| TechDocs backend | Phục vụ tài liệu theo chiến lược lưu trữ/xây dựng đã cấu hình |
| Auth backend và modules | Cung cấp thành phần phục vụ xác thực theo nhà cung cấp đã chọn |
| Permission backend/policy | Tham gia thực thi chính sách quyền tại những điểm tích hợp áp dụng |

Trong các dự án cũ có thể thấy các thư mục triển khai backend plugin thủ công, ví dụ `packages/backend/src/plugins/` hoặc entry point chứa các lời gọi `createRouter`. Đây là dấu hiệu kiến trúc legacy hoặc giai đoạn chuyển đổi. **Không giả định mọi backend đều dùng một bố cục duy nhất.**

### 5.1. Backend plugin so với backend module

- **Backend plugin** cung cấp một nhóm năng lực độc lập, ví dụ Catalog.
- **Backend module** mở rộng một backend plugin có sẵn, ví dụ thêm một processor, provider, SCM integration hoặc action phù hợp API extension của plugin.
- **Backend app** lắp ráp các plugin/module được chọn và chạy chúng.

Plugin/module là **package code**, còn một backend app có thể nạp nhiều plugin/module trong cùng tiến trình triển khai. Việc tách repository package không buộc phải tách thành các microservice độc lập.

## 6. `plugins/`: các phần mở rộng nội bộ

Thư mục `plugins/` thường chứa các package do tổ chức tự phát triển hoặc chỉnh sửa. Một app mới có thể chưa có plugin nội bộ, vì các plugin phổ biến được cài từ registry trực tiếp vào `packages/app` hoặc `packages/backend`.

Backstage khuyến nghị chia package theo runtime và mục đích tái sử dụng. Với plugin giả định `release-insights`, có thể xuất hiện:

| Package | Vai trò | Được dùng bởi |
| --- | --- | --- |
| `plugins/release-insights` | Frontend plugin, trang và extension | `packages/app` |
| `plugins/release-insights-backend` | API/logic server phục vụ lịch sử phát hành | `packages/backend` |
| `plugins/release-insights-backend-module-foo` | Module tích hợp tùy chọn cho backend plugin | Backend app hoặc backend plugin tương ứng |
| `plugins/release-insights-react` | Components/hooks tái sử dụng giữa frontend plugins | Frontend packages |
| `plugins/release-insights-node` | API và tiện ích chia sẻ ở backend | Backend packages |
| `plugins/release-insights-common` | Kiểu dữ liệu/logic dùng được ở nhiều runtime | Frontend và backend nếu tương thích |

Không bắt buộc phải có đủ sáu loại package. Chỉ tách khi có lý do như ranh giới runtime, thư viện public cần tái sử dụng hoặc tính năng mở rộng độc lập.

### 6.1. Cấu trúc một frontend plugin

Ví dụ bố cục tham khảo:

```text
plugins/release-insights/
├── package.json
├── dev/
│   └── index.ts                 # App phát triển plugin độc lập, nếu có
└── src/
    ├── index.ts                 # Các export công khai
    ├── plugin.ts                # Khai báo frontend plugin
    ├── components/              # UI, thẻ, trang
    └── ...                      # Hook, extension, test theo nhu cầu
```

Trong **new frontend system**, hãy tìm `createFrontendPlugin` từ `@backstage/frontend-plugin-api` và các extension mà plugin cung cấp. Với **legacy frontend system**, hãy tìm `createPlugin` từ `@backstage/core-plugin-api` và các `createRoutableExtension`/route references tương ứng. Nhận diện sự khác biệt trước khi tham khảo mã mẫu.

### 6.2. Cấu trúc một backend plugin

```text
plugins/release-insights-backend/
├── package.json
├── dev/                         # Môi trường chạy thử riêng, nếu có
└── src/
    ├── index.ts                 # Export backend feature
    ├── plugin.ts                # createBackendPlugin và đăng ký thành phần
    ├── router.ts                # HTTP routes, nếu plugin cần
    └── services/                # Logic truy cập API và nghiệp vụ
```

Ở backend system mới, logic thường tổ chức quanh `createBackendPlugin` từ `@backstage/backend-plugin-api`, kết hợp các core services và extension points phù hợp. Mã quản lý token DevOps hoặc truy cập API nội bộ nên tập trung tại đây hay ở integration/backend module phù hợp.

### 6.3. Phân biệt plugin frontend với plugin backend cùng tên

Một tính năng Catalog có thể gồm **nhiều package**: frontend để hiển thị entity, backend để cung cấp dữ liệu, module để bổ sung phương thức thu thập, thư viện kiểu dữ liệu cho các package khác. Vì thế:

- Cài một **frontend plugin** không tự làm backend API có mặt.
- Cài một **backend plugin** không tự tạo trang UI.
- Backend module phụ thuộc extension point và plugin chủ; chỉ thêm package vào repository chưa đồng nghĩa module đã được đăng ký.
- Mỗi package cần được liệt kê đúng trong workspace, dependency và hệ thống plugin tương ứng.

## 7. Hiểu quan hệ dependency giữa các package

Một monorepo có thể chứa hàng chục workspace. Muốn hiểu cấu trúc, hãy **đọc `package.json` của từng package**, không chỉ nhìn thư mục.

Ví dụ một frontend plugin nội bộ có package metadata **giả định**:

```json
{
  "name": "@internal/plugin-release-insights",
  "version": "0.1.0",
  "private": true,
  "main": "src/index.ts",
  "dependencies": {}
}
```

Phần `dependencies` đang để rỗng nhằm tránh gợi ý một phiên bản không tương thích; package frontend thực tế cần khai báo các dependency mà nó sử dụng, chẳng hạn `@backstage/frontend-plugin-api`, với phiên bản được repository/Backstage CLI quản lý. Cũng cần tuân theo `exports`/`main`/`types` thực tế được tạo bởi generator.

Các trường cần đọc:

| Trường | Câu hỏi khảo sát |
| --- | --- |
| `name` | Tên package Yarn dùng để định danh workspace là gì? |
| `private` | Package chỉ dùng nội bộ hay dự kiến publish? |
| `dependencies` | Runtime package cần những gói nào? |
| `devDependencies` | Những công cụ phục vụ phát triển, type checking, test là gì? |
| `peerDependencies` | Package yêu cầu consumer cung cấp dependency nào? |
| `scripts` | Có thể chạy kiểm tra/build/start riêng package này ra sao? |
| `main` / `types` / `exports` | Những điểm nhập khẩu công khai nằm ở đâu? |
| `backstage.role` nếu có | Công cụ Backstage CLI nhận diện vai trò package như thế nào? |

Dù hai workspace cùng repository, dependency vẫn phải được **khai báo rõ** nếu package này import package kia. Không dựa vào việc node_modules hiện đang vô tình chứa dependency gián tiếp.

### 7.1. Ranh giới phụ thuộc

Một quy tắc thực hành hữu ích:

```mermaid
flowchart TB
    APP[packages/app] --> FRONT[plugin frontend]
    BACK[packages/backend] --> BPLUGIN[plugin backend]
    FRONT --> REACT[plugin-react nếu có]
    FRONT --> COMMON[plugin-common nếu có]
    BPLUGIN --> NODE[plugin-node nếu có]
    BPLUGIN --> COMMON
    REACT --> COMMON
    NODE --> COMMON
```

Không import mã backend Node.js (ví dụ driver database, secret manager, `fs`) trực tiếp vào frontend plugin. Thư viện `-common` chỉ nên chứa mô hình/logic tương thích runtime mà các bên thực sự dùng. Nếu cần trao đổi giữa frontend và backend, thiết kế API contract và xử lý phân quyền rõ ràng.

### 7.2. Ba kiểu liên kết dễ gặp

1. **Package từ registry:** `@backstage/plugin-catalog` được liệt kê trong `dependencies` của app.
2. **Package local workspace:** `@internal/plugin-release-insights` được phát triển trong `plugins/release-insights` và app phụ thuộc vào nó.
3. **Tích hợp qua API runtime:** frontend gửi yêu cầu HTTP tới backend; backend gọi hệ thống DevOps. Đây là tương tác runtime, không đồng nghĩa `packages/app` import trực tiếp mã `packages/backend`.

Phân biệt ba kiểu này giúp truy vết lỗi “plugin tồn tại nhưng không xuất hiện trong portal”, “API trả về 404” hoặc “build lỗi vì import nhầm package”.

## 8. Lần theo một hành trình thực tế qua workspace

Giả sử người dùng muốn tạo service mới, xem owner, đọc tài liệu và biết pipeline ở đâu. Có thể lần theo các thành phần sau:

```mermaid
sequenceDiagram
    actor U as Developer
    participant A as Frontend app
    participant S as Scaffolder backend
    participant G as Git/SCM
    participant C as Catalog backend
    participant T as TechDocs
    participant CI as CI/CD

    U->>A: Chọn Software Template
    A->>S: Gửi tác vụ tạo service (đã xác thực)
    S->>S: Kiểm tra quyền/đầu vào theo cấu hình
    S->>G: Tạo repository và metadata
    S-->>A: Trạng thái tác vụ
    G-->>C: Metadata được thu thập theo cơ chế cấu hình
    U->>A: Tìm Component và owner
    A->>C: Truy vấn entity
    C-->>A: Thông tin Component/Group
    U->>A: Mở TechDocs
    A->>T: Yêu cầu tài liệu
    T-->>A: Nội dung được phép hiển thị
    U->>A: Xem pipeline
    A->>CI: Truy cập qua plugin/API được phân quyền
```

Sơ đồ là **hành trình khái niệm**: đường đi thực tế tới CI/CD có thể đi qua một backend integration/plugin thay vì truy cập trực tiếp; TechDocs có thể dùng hệ thống storage và publisher riêng. Mục đích là xác định nơi chịu trách nhiệm, không mặc định tất cả tác vụ được hệ thống tạo sẵn hỗ trợ.

| Nhu cầu người dùng | Nơi nên bắt đầu khảo sát | Câu hỏi kiểm tra |
| --- | --- | --- |
| Tìm `payment-api` trong danh mục | Catalog frontend, Catalog backend, nguồn entity | Entity được thu thập ở đâu? Có owner hợp lệ không? |
| Xem thành viên nhóm sở hữu | Catalog `Group`, identity/SSO integration | `spec.owner` trỏ đúng nhóm được duy trì không? |
| Chạy template tạo service | Scaffolder frontend/backend, template descriptor | Ai có quyền chạy? Action nào tạo repository? |
| Đọc TechDocs | TechDocs frontend/backend, docs trong repository | Tài liệu được build và publish bằng cơ chế nào? |
| Xem CI/CD | Plugin giao diện, backend integration/proxy hoặc API nguồn | Có token, quyền đọc, liên kết service–pipeline phù hợp không? |
| Mở rộng một plugin nội bộ | `plugins/<tên-plugin>` và package consumer | Package frontend/backend nào cần thêm dependency? |

## 9. Quy trình khảo sát dự án trong 20–30 phút

Các thao tác dưới đây chủ yếu là **đọc và quan sát**. Hãy chạy từ **thư mục gốc dự án Backstage đang khảo sát**, tức thư mục chứa root `package.json`. Không nhầm với thư mục module học tập `DEVOPS_BACKSTAGE`.

### Bước 1 — Nhận diện công cụ quản lý gói

```bash
node --version
yarn --version
```

Đối chiếu phiên bản Node.js/Yarn với yêu cầu của phiên bản Backstage bạn đang dùng. Nếu thiếu Yarn hoặc Node không được hỗ trợ, ghi nhận điều kiện môi trường trước khi thử chạy lệnh cài đặt.

### Bước 2 — Xác định root và workspaces

Mở root `package.json` để kiểm tra `workspaces`, `packageManager` và `scripts`. Tại các môi trường Yarn hỗ trợ cú pháp tương ứng, có thể dùng:

```bash
yarn workspaces list
```

**Lưu ý:** Câu lệnh liệt kê workspaces khác nhau giữa Yarn phiên bản cũ và mới; nếu lệnh không được nhận diện, hãy đọc cấu hình `workspaces` trực tiếp và tham khảo `yarn --help`/`yarn workspaces --help` của phiên bản đã cài. Không thay đổi phiên bản Yarn chỉ để sử dụng một cú pháp trong ví dụ.

Trong một số dự án, danh sách workspaces có thể gồm cả `packages/*`, `plugins/*` và các gói công cụ nội bộ khác. Đừng mặc định tên workspace bằng tên thư mục; xem trường `name`.

### Bước 3 — Dò entry point frontend/backend

Tìm trong các file:

- `packages/app/package.json`: dependency frontend; script `start`.
- `packages/app/src/App.tsx` hoặc entry point tương ứng: `createApp`, feature discovery, import plugin, layout/routes.
- `packages/backend/package.json`: backend plugin, modules, scripts.
- `packages/backend/src/index.ts` hoặc entry point tương ứng: `createBackend`, `backend.add`, `backend.start`.

Nếu có công cụ `rg` (ripgrep), những lệnh khảo sát ví dụ:

```bash
rg -n "createApp|createFrontendPlugin|createPlugin" packages/app plugins
rg -n "createBackend|backend.add|createBackendPlugin" packages/backend plugins
rg -n "plugin-catalog|plugin-techdocs|plugin-scaffolder" packages plugins
```

Lệnh `rg` sẽ báo lỗi nếu thư mục `plugins` chưa có; điều đó không đồng nghĩa dự án Backstage không có plugin, vì nhiều plugin được lấy từ registry. Nếu không có `rg`, dùng chức năng **Find in Files** của IDE hoặc công cụ tìm kiếm file sẵn có.

### Bước 4 — Lập bảng package và người tiêu thụ

Với mỗi package quan trọng, ghi lại:

| Package | Vai trò | Runtime | Được tiêu thụ bởi | Nguồn dữ liệu / tác vụ |
| --- | --- | --- | --- | --- |
| `packages/app` | App UI | Browser | Người dùng portal | Catalog, TechDocs, trang plugin |
| `packages/backend` | Backend app | Node.js | App UI và hệ thống tích hợp phù hợp | API/logic backend |
| `plugins/release-insights` (giả định) | UI plugin | Browser | App UI | Hiển thị trạng thái release |
| `plugins/release-insights-backend` (giả định) | Backend plugin | Node.js | Backend app | Gọi API CI/CD qua quyền máy chủ |

Bảng này là **bản đồ phụ thuộc**, không phải checklist thư mục bắt buộc phải có.

### Bước 5 — Kiểm tra cấu hình và dữ liệu đầu vào

Đọc cấu hình để xác định địa chỉ frontend/backend, nguồn entity, SCM integration, auth và TechDocs. Tìm một Component thật trong Catalog, lần theo owner đến Group và theo URL về repository. Với mỗi dữ liệu, hỏi “nó được cập nhật từ đâu, do ai chịu trách nhiệm, theo chu kỳ nào?”

Không sao chép secret khỏi file môi trường hoặc log vào tài liệu khảo sát. Nếu cần minh họa, dùng tên biến thay vì giá trị thật, ví dụ `GITHUB_TOKEN`.

### Bước 6 — Quan sát khi chạy ứng dụng (chỉ khi môi trường đã sẵn sàng)

Lệnh thường gặp ở root app đã được cài đặt:

```bash
yarn start
```

Trong scaffold chính thức, lệnh này có thể chạy frontend và backend cùng lúc. Quan sát log để nhận diện package đang khởi động, plugin/backend module đã nạp, địa chỉ UI/API và lỗi cấu hình. Trên môi trường phát triển thông dụng, UI có thể ở `http://localhost:3000`, nhưng phải tin vào log và cấu hình `app.baseUrl` thực tế.

**Không cần tạo thêm Backstage app chỉ để làm bài khảo sát** nếu đã có workspace cần nghiên cứu. Bắt đầu từ dự án đang vận hành giúp kết luận phù hợp phiên bản và tùy chỉnh hiện hữu.

## 10. Thêm plugin đúng nơi, đúng vai trò

Giả sử nhóm muốn tích hợp một trang hiển thị độ ổn định deployment. Nên xác định kiến trúc trước khi cài package:

1. Trang có chỉ hiển thị một URL CI/CD đã có sẵn hay cần dữ liệu tổng hợp?
2. API CI/CD có thể được gọi an toàn từ frontend không? Nếu cần token máy chủ, hãy đưa logic kết nối vào backend plugin hoặc cơ chế proxy được cấu hình phù hợp.
3. Dữ liệu và quyền được gắn với `Component` nào, người dùng nào?
4. Năng lực đã có trong plugin registry hay cần tạo plugin nội bộ?
5. Phần mở rộng có được dùng lại trong các plugin khác không, để cân nhắc gói `-common`/`-react`/`-node`?

### 10.1. Ví dụ cài frontend plugin từ registry

Theo mô hình package riêng, một plugin frontend thường được thêm vào `packages/app`:

```bash
# Ví dụ package có thật trong hệ sinh thái Backstage
yarn --cwd packages/app add @backstage/plugin-catalog
```

Đây là lệnh **thay đổi dependency**, chỉ dùng khi thực sự cần cài plugin. Ở hệ frontend mới có feature discovery, việc khai báo dependency có thể đủ để plugin được phát hiện; ở hệ legacy hoặc tích hợp đặc thù, cần thêm bước import/route/extension theo tài liệu plugin. Nếu package đã được cài thì không cần thực hiện lại.

### 10.2. Ví dụ thêm backend plugin

Một backend plugin phải được khai báo tại package backend, rồi đăng ký/cấu hình theo backend system đang sử dụng:

```bash
# Ví dụ thao tác cài dependency; không thực hiện trong bài khảo sát chỉ đọc
yarn --cwd packages/backend add @backstage/plugin-catalog-backend
```

Trong backend system mới, entry point có thể dùng `backend.add(import('@backstage/plugin-catalog-backend'))`. Các module bổ sung cần được lựa chọn và đăng ký riêng. Quyền truy cập dữ liệu không tự xuất hiện từ thao tác cài package.

### 10.3. Ví dụ tạo plugin nội bộ

Công cụ generator của Backstage thường cung cấp:

```bash
# Chạy ở root của Backstage app khi bạn thật sự muốn tạo package
yarn new
```

Sau đó chọn mẫu phù hợp, chẳng hạn `frontend-plugin` hoặc `backend-plugin`. Generator tạo package, cấu hình mã mẫu và có thể cập nhật dependency hoặc hệ thống build tùy phiên bản. Vì vậy, **không chạy generator khi mục tiêu chỉ là kiểm kê cấu trúc**.

Các lệnh cài đặt và generator trong mục này nhằm chỉ ra **đúng nơi thay đổi**; chưa phải thao tác được thực thi trong bài học này.

## 11. Cách nhận diện lỗi kiến trúc từ cấu trúc workspace

| Hiện tượng | Nguồn cần kiểm tra đầu tiên | Cách suy luận |
| --- | --- | --- |
| Plugin đã có trong `plugins/` nhưng không thấy trên portal | `packages/app/package.json`, feature discovery/routes | Package có được app sử dụng và extension có được lắp ráp không? |
| Backend API của plugin trả 404 | `packages/backend`, `backend.add`, route registration | Plugin có được cài và đăng ký, endpoint có đúng không? |
| Import package nội bộ báo không tìm thấy | `name`, `workspaces`, `dependencies`, exports và lockfile | Package có thuộc workspace và được khai báo dependency đúng không? |
| Mã frontend đòi Node built-in | Đường import từ app/frontend plugin | Có vô tình import gói `-backend` hoặc tiện ích chỉ chạy server không? |
| Catalog không thấy service | Entity descriptor, cấu hình `catalog`, log ingestion | YAML đã được đăng ký/thu thập, có hợp lệ không? |
| Có `spec.owner` nhưng liên kết Group hỏng | Descriptor Component/Group và entity ref | Group có tồn tại và entity ref có đúng namespace/kind/name không? |
| Template tạo repository nhưng service không xuất hiện | Scaffolder task, metadata đầu ra, Catalog registration | Luồng tạo đã thiết lập cơ chế đăng ký hoặc discovery chưa? |
| TechDocs mở lỗi hoặc rỗng | Repository docs, builder/publisher, `techdocs` config | Nguồn tài liệu và quy trình build/publish đã khớp chưa? |
| Đăng nhập được nhưng bị từ chối một hành động | Identity mapping, permission policy, backend và quyền hệ thống đích | Xác thực thành công không tương đương được phép thực hiện mọi hành động |

Khi chẩn đoán, đi theo luồng **package → dependency → đăng ký feature → cấu hình → dữ liệu/quyền → runtime**. Cách này giúp phân biệt lỗi bố cục mã nguồn với lỗi tích hợp hoặc lỗi chất lượng metadata.

## 12. Những nguyên tắc giữ workspace dễ bảo trì

### 12.1. Đặt mã ở gần nơi thực thi

- Trang UI, thẻ Catalog và điều hướng thuộc frontend plugin/app.
- Tích hợp API có khóa bí mật, nghiệp vụ server và lịch tác vụ thuộc backend plugin/module.
- Model/kiểu dữ liệu sử dụng cả hai runtime thuộc thư viện `-common` nếu cần.
- UI widgets dùng lại giữa plugin thuộc `-react` nếu việc tái sử dụng đã rõ ràng.
- Cấu hình môi trường thuộc cơ chế config được dự án quản lý, không nhúng vào React component.

### 12.2. Tôn trọng đường biên dependency

Cố gắng giữ các package có nhiệm vụ rõ ràng và phụ thuộc một chiều phù hợp runtime. Tránh tạo dependency vòng, ví dụ frontend plugin nhập backend plugin rồi backend plugin lại nhập logic UI. Những liên kết dạng này khiến build khó đoán và làm lộ API không nên công khai.

### 12.3. Có ownership cho cả package và dữ liệu

Một plugin nội bộ cần người chịu trách nhiệm, test, changelog và quy trình cập nhật. Tương tự, entity Catalog có owner; file TechDocs có người bảo trì; Software Template có nhóm xét duyệt hành động và quyền. **Sở hữu plugin/package** và **sở hữu service trong Catalog** liên quan nhưng không phải cùng một khái niệm.

### 12.4. Duy trì cách cập nhật phiên bản có kiểm soát

Backstage và các plugin phát triển nhanh. Khi nâng cấp, xem phiên bản của `@backstage/*`, yêu cầu Node/Yarn, thay đổi frontend/backend API và hướng dẫn migration. Tránh kết hợp ví dụ legacy với new frontend system mà không kiểm tra tương thích. Sử dụng cơ chế cập nhật do dự án lựa chọn và xác nhận qua kiểm tra build/test thực tế.

## 13. Bài thực hành: lập bản đồ workspace DEVOPS_BACKSTAGE

**Bối cảnh:** Bạn được bàn giao một repository Backstage đang được dùng làm developer portal. Tổ chức muốn mở rộng trang Catalog, đưa TechDocs vào quy trình làm việc và bổ sung plugin hiển thị trạng thái CI/CD.

**Nhiệm vụ:** Hoàn thành bản đồ cấu trúc trong khoảng một trang tài liệu, theo các bước:

1. Xác định root `package.json` và các đường dẫn `workspaces`. Ghi tên package thực tế của `packages/app` và `packages/backend`.
2. Tìm entry point của frontend và backend. Ghi bằng chứng (tên file/import) xác nhận frontend system và backend system đang dùng.
3. Chọn một frontend plugin và một backend plugin đang tồn tại. Ghi package name, loại package, entry point, dependency và nơi chúng được đăng ký.
4. Tìm nguồn của một entity Catalog và phân biệt `catalog-info.yaml` với `app-config.yaml`. Lần theo `owner` tới `Group` nếu dữ liệu có đủ.
5. Từ nhu cầu hiển thị trạng thái deployment, đề xuất phần nào nên đặt ở frontend, backend và thư viện dùng chung. Nêu nơi kiểm tra quyền và bảo vệ token.
6. Lập bảng các package cần thay đổi nếu dự án muốn tích hợp thêm một Software Template và TechDocs cho service đó.
7. Nêu hai điều bạn **chưa thể kết luận** chỉ từ cấu trúc thư mục (chẳng hạn plugin có chạy thành công hay dữ liệu owner có đúng không), và bằng chứng runtime/data cần thu thêm.

Mẫu ghi chép:

```markdown
# Workspace map: Developer Portal

- Root package: ...
- Yarn/Node version: ...
- Workspaces: ...
- Frontend entry point: ...
- Backend entry point: ...
- Frontend system nhận diện từ import: ...
- Backend system nhận diện từ import: ...

| Package | Loại | Runtime | Consumer | Đăng ký tại |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

Hành trình Catalog → TechDocs → Templates → CI/CD:
- Dữ liệu entity: ...
- Owner và nguồn quản lý Group: ...
- Backend feature: ...
- Frontend plugin: ...
- Quyền/credential: ...

Nhận định có bằng chứng:
1. ...
2. ...

Điểm chưa xác minh:
1. ...
2. ...
```

**Tiêu chí tự đánh giá:**

- Mỗi kết luận gắn với tên file, import, trường `package.json` hoặc log quan sát được.
- Không nhầm package phát hành từ registry với plugin local trong `plugins/`.
- Chỉ ra đúng consumer của frontend/backend plugin và đường giao tiếp ở runtime.
- Phân biệt `app-config.yaml` với descriptor entity Catalog.
- Không đề xuất lưu credential hoặc xử lý quyền máy chủ trong package frontend.
- Có thể giải thích package nào cần sửa nếu thêm tính năng mới, và vì sao.

## 14. Bản đồ tư duy để tiếp tục học

Sau khi khảo sát, bạn nên trả lời được bốn câu hỏi theo thứ tự:

1. **Workspace chứa gì?** — Root `package.json` mô tả các package, `packages/app` chạy frontend, `packages/backend` chạy backend, `plugins/` chứa các plugin nội bộ nếu có.
2. **Tính năng nằm ở đâu?** — Một hành trình Catalog, TechDocs hay Scaffolder có thể đi qua nhiều plugin frontend/backend và cấu hình riêng.
3. **Các package kết nối thế nào?** — Quan hệ dependency được khai báo qua `package.json`; giao tiếp frontend/backend dùng API runtime, không nhập trực tiếp mã server vào trình duyệt.
4. **Dữ liệu và quyền do ai quản lý?** — Catalog có nguồn metadata và owner; TechDocs có nguồn nội dung; Templates có tác vụ và quyền; backend integration có credential và chính sách vận hành.

Khi nắm bản đồ này, bạn có nền tảng để triển khai các phần tiếp theo của **DEVOPS_BACKSTAGE**: tinh chỉnh Software Catalog, mô hình hóa metadata sở hữu, phát triển Software Templates/TechDocs, xây plugin tích hợp DevOps, cấu hình danh tính, kiểm tra quyền và vận hành portal an toàn.

## Tài liệu tham khảo

Các tài liệu chính thức sau mô tả kiến trúc và quy trình hiện hành; cần đối chiếu với phiên bản Backstage cụ thể của dự án khi áp dụng:

- [Backstage — Standalone Installation](https://backstage.io/docs/getting-started/): cấu trúc app và hai package chính.
- [Backstage — Building Frontend Apps](https://backstage.io/docs/frontend-system/building-apps/): `createApp` và cách lắp ráp frontend system mới.
- [Backstage — Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/): cấu trúc plugin frontend hiện hành.
- [Backstage — Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/): backend plugins và vai trò runtime.
- [Backstage — Build System](https://backstage.io/docs/tooling/cli/build-system/): công cụ build, test và phát triển package.
- [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/): cài frontend plugin và feature discovery.
- [Backstage — ADR011: Plugin Package Structure](https://backstage.io/docs/next/architecture-decisions/adrs-adr011/): quy ước tổ chức các package plugin.
