# Đánh giá mức ổn định API và thay đổi của hệ thống frontend

Trong module `DEVOPS_BACKSTAGE`, nâng cấp portal không chỉ là cập nhật version của package. Backstage được ghép từ app frontend, backend, plugin, API extension, Catalog, TechDocs, identity provider và các integration. Một thay đổi ở frontend system hoặc plugin API có thể ảnh hưởng tới route, entity page, component extension, cấu hình, quyền truy cập và cách plugin giao tiếp với backend. Vì vậy, trước khi nâng cấp cần đánh giá mức ổn định của API và phạm vi thay đổi frontend để chọn lộ trình phù hợp.

Bài học này hướng dẫn kiểm kê dependency, phân loại API theo mức ổn định, đọc deprecation và migration notes, đánh giá thay đổi từ frontend system cũ sang frontend system mới, xây compatibility matrix, kiểm thử compile/runtime/behavior và triển khai theo từng giai đoạn. Mục tiêu là nâng cấp có bằng chứng, biết rõ phần nào tương thích, phần nào cần migration và điều kiện nào cho phép rollback.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt package version với mức ổn định của API được package công bố.
- Nhận diện API public/stable, beta, alpha, internal và deprecated.
- Đánh giá breaking change trong plugin API, backend API, config schema và frontend extension.
- Kiểm tra ảnh hưởng của thay đổi frontend system tới plugin registration, route và entity page.
- Lập compatibility matrix giữa Backstage core, app, backend và plugin.
- Đọc changelog, release notes, migration guide và deprecation warning để xác định bước chuyển đổi.
- Thiết kế kiểm thử tĩnh, unit, integration, visual và end-to-end trước khi rollout.
- Triển khai nâng cấp theo môi trường, theo dõi lỗi và xác định rollback boundary.

## 2. Vì sao cần đánh giá API stability trước khi upgrade?

Một Backstage app thường có nhiều package được phát hành độc lập. Plugin có thể dùng API từ `@backstage/core-plugin-api`, `@backstage/plugin-catalog-react`, `@backstage/frontend-plugin-api`, backend service API hoặc thư viện UI. Một package tăng version không có nghĩa mọi API trong đó có cùng mức ổn định.

Ví dụ, team nâng cấp frontend plugin nhưng plugin nội bộ vẫn import một module implementation path không được công bố. Build có thể fail vì export đã đổi; hoặc build vẫn pass nhưng runtime behavior thay đổi do route/provider lifecycle khác. Nếu chỉ xem version number, nhóm có thể bỏ sót rủi ro.

Đánh giá API stability trả lời bốn câu hỏi:

1. API mà ứng dụng đang dùng có được công bố cho consumer bên ngoài không?
2. API đang ở giai đoạn ổn định nào và có bị deprecated không?
3. Bản nâng cấp thay đổi signature, semantics, lifecycle hoặc contract nào?
4. Consumer nào bị ảnh hưởng và có migration path/test evidence nào chứng minh tương thích?

## 3. Phân loại mức ổn định API

Trong hệ sinh thái Backstage, cần đọc API documentation, API report, package exports, JSDoc tags và release notes của đúng package/version. Các mức dưới đây là khung đánh giá để lập kế hoạch nâng cấp:

| Mức | Ý nghĩa khi sử dụng | Cách xử lý khi upgrade |
|---|---|---|
| Public/stable | API được công bố cho consumer và có kỳ vọng tương thích rõ ràng | Có thể dùng làm nền tảng; vẫn kiểm tra changelog và breaking changes |
| Beta | API đã có hình dạng tương đối rõ nhưng còn có thể thay đổi trước khi ổn định | Giới hạn phạm vi sử dụng, pin version và kiểm tra migration notes |
| Alpha/experimental | API đang phát triển, contract có thể thay đổi đáng kể | Cô lập adapter, tránh phụ thuộc rộng và chuẩn bị thay thế |
| Internal/private | Implementation detail không phải contract công khai | Không phụ thuộc trực tiếp; thay bằng API công bố |
| Deprecated | API vẫn có thể tồn tại nhưng đã có cảnh báo hoặc hướng thay thế | Lập kế hoạch chuyển đổi trước khi bị loại bỏ |

Một số package dùng API review/report tags như `@public`, `@beta`, `@alpha`, `@internal`; code cũng có thể đánh dấu `@deprecated` trong JSDoc. Cách biểu diễn cụ thể tùy package và tooling. Không suy ra mức ổn định chỉ từ tên package hoặc số version.

### 3.1. Stable không có nghĩa là không bao giờ thay đổi

API stable vẫn có thể thay đổi qua major release, có thể có security fix, behavior correction hoặc migration cần thiết. “Stable” giúp đặt kỳ vọng về compatibility, không thay thế việc đọc release notes và kiểm thử. Đặc biệt, API public có thể thay đổi semantics mà TypeScript compiler không phát hiện.

### 3.2. Package version và API stability là hai trục khác nhau

| Trục | Câu hỏi | Ví dụ |
|---|---|---|
| Package version | Đang cài bản phát hành nào? | Version trong `package.json` và lockfile |
| API stability | Contract đang dùng được bảo vệ ở mức nào? | Public, beta, alpha, internal, deprecated |
| Runtime compatibility | Hai thành phần có chạy cùng nhau được không? | Plugin frontend và backend có cùng protocol/config không? |
| Migration status | Đã thực hiện bước chuyển đổi chưa? | API cũ còn dùng, đã thay import hay đã bỏ extension cũ? |

Một package có version cao vẫn có thể chứa API alpha; một package version thấp có thể đã cung cấp một API ổn định lâu dài. Ghi nhận cả bốn trục trong upgrade inventory.

```mermaid
flowchart TD
    A[Inventory app, backend và plugins] --> B[Đọc API reports, changelog, deprecations]
    B --> C[Compatibility matrix và migration owner]
    C --> D[Align dependency và config]
    D --> E[Migration frontend/backend]
    E --> F[Static, unit, integration, visual và E2E tests]
    F --> G{Các gate đạt?}
    G -->|Không| H[Hold, sửa migration hoặc rollback]
    H --> E
    G -->|Có| I[Staging rồi production rollout]
    I --> J[Observe và quyết định promote]
```

## 4. Lập inventory dependency của Backstage app

Trước khi thay đổi, lưu baseline:

- Version Backstage CLI và package app/backend.
- Các package `@backstage/*` trực tiếp và gián tiếp.
- Plugin nội bộ và plugin bên thứ ba.
- Node.js, package manager, TypeScript và React version.
- Frontend system đang dùng và các extension/route được đăng ký.
- Backend system, plugin router, service API và config schema.
- Database migration, cache, identity provider và integration credential.
- Các custom component, theme, permission policy và entity page.

Ví dụ lệnh kiểm tra dependency:

```bash
node --version
yarn --version
yarn backstage-cli --help
yarn why @backstage/core-plugin-api
yarn why @backstage/plugin-catalog-react
yarn why @backstage/frontend-plugin-api
yarn why @backstage/plugin-kubernetes
```

Các lệnh `yarn why` giúp xem package được kéo vào bởi dependency nào. Nếu repository dùng npm hoặc pnpm, dùng lệnh tương ứng. Chỉ dùng command mà CLI hiện tại hỗ trợ; kiểm tra `--help` trước khi chạy lệnh nâng version hoặc migration.

### 4.1. Phân biệt direct và transitive dependency

Direct dependency được khai báo trong package manifest của app/plugin. Transitive dependency được package khác kéo vào. Một plugin có thể build với API của version X nhưng app lại resolve version Y do dependency tree hoặc peer dependency mismatch.

Kiểm tra:

- `package.json` của app, backend và plugin nội bộ.
- Lockfile (`yarn.lock`, `package-lock.json` hoặc `pnpm-lock.yaml`) để biết version thực tế được cài.
- Peer dependency warnings khi install.
- Duplicate package copies có thể gây type identity/context mismatch.
- Package exports và API report của package đang được import.

Không sửa lockfile bằng cách xóa thủ công để “giải quyết” mismatch. Dùng package manager và quy trình dependency update của repository.

## 5. Đọc release notes và deprecation signals

Với mỗi package có thay đổi, ghi lại:

1. Release notes/changelog từ version hiện tại đến version đích.
2. Breaking changes và migration guide.
3. API bị deprecated, thời điểm dự kiến loại bỏ và API thay thế.
4. Config key đổi tên, thay default hoặc chuyển vị trí.
5. Thay đổi peer dependencies và runtime requirements.
6. Thay đổi database schema, backend service hoặc network protocol.
7. Security fixes và thay đổi auth/permission behavior.

### 5.1. Tạo deprecation register

| API/package hiện tại | Mức ổn định | Tín hiệu | API thay thế | Consumer | Hạn chuyển đổi |
|---|---|---|---|---|---|
| Custom entity page extension | Deprecated (nếu release notes xác nhận) | Warning hoặc migration guide | Route/extension tương ứng trong frontend system mới | `packages/app` | Trước khi bỏ support ở version mục tiêu |
| Plugin import từ internal path | Internal | Import path không nằm trong exports | Public package export | Plugin nội bộ | Trong upgrade hiện tại |
| Beta frontend extension point | Beta | API report tag | API stable nếu đã có | Plugin team | Theo policy adoption |
| Config key cũ | Deprecated | Schema warning | Config key mới | Backend deployment | Trước release xóa key |

Các hàng là ví dụ về cách ghi register, không khẳng định một API cụ thể đã bị deprecated trong mọi phiên bản Backstage. Chỉ ghi một API là deprecated khi changelog, JSDoc hoặc migration guide của đúng phiên bản xác nhận.

### 5.2. Ưu tiên xử lý deprecation

Ưu tiên theo mức ảnh hưởng:

- **Critical:** API/config sẽ bị loại bỏ ở version đích hoặc làm app không khởi động.
- **High:** API alpha/internal được dùng trong nhiều plugin hoặc nằm trên đường truy cập chính.
- **Medium:** API beta/deprecated có migration rõ ràng và phạm vi giới hạn.
- **Low:** Warning không ảnh hưởng runtime, có thể xử lý trong chu kỳ tiếp theo theo policy.

Không trì hoãn một API internal chỉ vì build hiện tại đang pass. Implementation detail có thể biến mất mà không có compatibility guarantee.

## 6. Đánh giá thay đổi frontend system

Backstage frontend có thể được xây theo mô hình app/plugin truyền thống hoặc frontend system mới. Trước upgrade, xác định app đang dùng mô hình nào và phạm vi migration mà release mục tiêu yêu cầu.

### 6.1. Frontend system truyền thống

Ứng dụng truyền thống thường đăng ký plugin, API factory, route ref và component extension trong app package. Entity page thường được compose trực tiếp bằng layout và route.

Ví dụ minh họa:

```tsx
import { createPlugin, createRouteRef } from '@backstage/core-plugin-api';
import { createRoutableExtension } from '@backstage/core-plugin-api';

export const rootRouteRef = createRouteRef();

export const examplePlugin = createPlugin({
  id: 'example',
  routes: {
    root: rootRouteRef,
  },
});

export const ExamplePage = examplePlugin.provide(
  createRoutableExtension({
    name: 'ExamplePage',
    component: () => import('./components/ExamplePage'),
    mountPoint: rootRouteRef,
  }),
);
```

Đây là ví dụ minh họa pattern plugin/route truyền thống; API signature và import thực tế phải khớp phiên bản package đang dùng. Trong nhiều app, route và component extension được đăng ký ở `packages/app/src/App.tsx` hoặc `EntityPage.tsx`.

### 6.2. Frontend system mới

Frontend system mới hướng tới composition qua plugin, extension và blueprint thay vì để app tự nối mọi component theo cách thủ công. Plugin có thể công bố extension; app cấu hình hoặc lắp ghép các extension theo mô hình mới.

Ví dụ khái niệm về plugin mới:

```typescript
import {
  createFrontendPlugin,
  createRouteRef,
} from '@backstage/frontend-plugin-api';

const rootRouteRef = createRouteRef();

export const exampleFrontendPlugin = createFrontendPlugin({
  pluginId: 'example',
  routes: {
    root: rootRouteRef,
  },
});
```

Đoạn code thể hiện hình dạng API của frontend plugin system mới; cấu trúc extension, page, blueprint và cách đăng ký app phải theo tài liệu của phiên bản Backstage cụ thể. Không copy một ví dụ mới vào app legacy mà chưa thực hiện migration guide.

### 6.3. Các bề mặt frontend cần đánh giá

| Bề mặt | Câu hỏi tương thích |
|---|---|
| Plugin registration | Plugin được khởi tạo và discover theo cơ chế nào? |
| Route refs | Route path, mount point và route binding có thay đổi không? |
| Entity page | Entity content/card/tab được compose theo API cũ hay extension mới? |
| API factories | API dependency và service refs có còn được cung cấp đúng không? |
| App configuration | Plugin/extension có đọc cùng config key và schema không? |
| Identity/permissions | Sign-in resolver, permission checks và user context có giữ semantics không? |
| UI components | Theme, design tokens, MUI/React compatibility và layout có thay đổi không? |
| Routing/navigation | Deep link, sidebar, route params và external links có hoạt động không? |
| Error boundaries | Lỗi plugin có làm hỏng toàn app hay được cô lập? |
| Lazy loading | Dynamic import và chunk splitting có hoạt động sau build không? |

### 6.4. Không đánh đồng frontend migration với backend migration

Frontend system có thể đổi cách compose UI trong khi backend plugin API vẫn tương thích; ngược lại, backend service API có thể thay đổi dù frontend page không đổi. Tách workstream frontend/backend, nhưng giữ một compatibility matrix chung cho release để tránh app mới gọi backend cũ bằng contract không còn hỗ trợ.

## 7. Đánh giá plugin API và extension contract

Plugin bên thứ ba và plugin nội bộ thường là nơi xuất hiện phụ thuộc không ổn định.

### 7.1. Kiểm tra public exports

Ưu tiên import từ package entrypoint được công bố:

```typescript
// Ưu tiên: API được package export
import { createApiRef } from '@backstage/core-plugin-api';

// Tránh: import trực tiếp implementation path không được công bố
// import { InternalApiRef } from '@backstage/core-plugin-api/src/...
```

Import internal path tạo coupling với cấu trúc source. Khi package tái cấu trúc build output hoặc exports, consumer có thể lỗi dù API công khai vẫn tồn tại.

### 7.2. Kiểm tra API extension

Với mỗi plugin, ghi:

- Plugin ID và package version.
- API refs/service refs mà plugin yêu cầu.
- Route refs và component extensions được export.
- Extension point mà plugin đóng góp hoặc tiêu thụ.
- Config schema và permission requirements.
- Frontend system compatibility.
- Backend endpoint/service dependency.
- API stability tag và deprecation status nếu có.

Không chỉ kiểm tra TypeScript compile. Một extension có thể compile nhưng không còn được đăng ký trong app composition, khiến tab biến mất khi runtime.

### 7.3. Plugin nội bộ nên có adapter boundary

Nếu plugin nội bộ phải dùng beta API hoặc API thay đổi thường xuyên, đặt dependency đó sau một adapter nhỏ. Các component nghiệp vụ sử dụng interface nội bộ ổn định; adapter duy nhất chịu trách nhiệm chuyển đổi sang Backstage API.

Lợi ích:

- Giảm số file phải sửa khi API đổi.
- Có thể test adapter độc lập bằng mock.
- Dễ thay beta API bằng stable API.
- Dễ phát hiện dependency nội bộ bị rò rỉ sang các package khác.

Không tạo adapter chỉ để che một API internal mà chưa có kế hoạch thay thế. Adapter phải có owner, test và deprecation target.

## 8. Compatibility matrix cho một đợt nâng cấp

Ví dụ app đang nâng từ frontend composition truyền thống lên mô hình frontend system mới, đồng thời nâng plugin Catalog và Kubernetes:

| Thành phần | Hiện tại | Đích | Rủi ro | Bằng chứng cần có |
|---|---|---|---|---|
| Backstage app | Frontend system truyền thống | Frontend system mới hoặc giai đoạn chuyển tiếp được hỗ trợ | Plugin/route composition thay đổi | App build, route tests, smoke test |
| Catalog plugin | Version đang dùng | Version tương thích core mới | Entity page extension/API đổi | Catalog entity page và relation tests |
| Kubernetes plugin | Frontend/backend package hiện tại | Package pair tương thích | API backend/frontend, annotation mapping | Workload tab, RBAC, cluster query |
| Custom plugin | Dùng legacy extension | Dùng extension contract đích | Import/API stability và lifecycle | Compile, unit, integration, runtime |
| Identity | Sign-in provider hiện tại | Provider/config tương thích | User identity hoặc permission context đổi | Login, group resolution, authorization tests |
| TechDocs | Backend/publisher hiện tại | Backend/frontend plugin đích | Config/publisher/storage compatibility | Generate, publish, serve, permission tests |
| Config | Key/schema hiện tại | Config schema mới | Key bị rename hoặc default đổi | Config validation và staging boot |

Mỗi hàng cần có owner, migration action, test evidence và rollback plan. Đừng ghi “compatible” chỉ vì package manager cài được dependency.

## 9. Quy trình đánh giá upgrade theo giai đoạn

### Giai đoạn 1 — Baseline và scope

1. Chọn version đích và lý do nâng cấp.
2. Lưu commit hiện tại, lockfile và artifact build đang chạy.
3. Chạy build/test baseline để phân biệt lỗi cũ với lỗi mới.
4. Inventory package, plugin, frontend system và backend service.
5. Chốt phạm vi thay đổi: patch/minor/major, frontend migration hay plugin-only.

**Gate 1:** Có dependency inventory và baseline build/test tái lập được.

### Giai đoạn 2 — API stability review

1. Đọc release notes/changelog cho từng package quan trọng.
2. Tìm API deprecated, alpha, beta và internal mà app đang dùng.
3. Đối chiếu package exports/API reports và migration guide.
4. Liệt kê consumer nội bộ, plugin bên thứ ba và app config liên quan.
5. Phân loại severity và xác định migration owner.

**Gate 2:** Không còn breaking change chưa có owner hoặc migration path.

### Giai đoạn 3 — Dependency alignment

1. Chọn bộ version tương thích theo release guidance.
2. Cập nhật package manifest theo từng nhóm liên quan.
3. Dùng package manager cập nhật lockfile.
4. Kiểm tra peer dependency, duplicate package và Node/React/TypeScript requirements.
5. Không ép một package lên version mới nếu peer dependency chưa hỗ trợ.

**Gate 3:** Dependency tree cài đặt ổn định, không có peer conflict chưa giải quyết.

### Giai đoạn 4 — Frontend migration

1. Chọn plugin/page có phạm vi nhỏ làm pilot.
2. Chuyển route/plugin registration theo migration guide.
3. Chuyển custom entity page extension và API factories nếu cần.
4. Kiểm tra app config, identity, permission và theme.
5. Xác minh plugin legacy còn hoạt động hay cần adapter/migration.

**Gate 4:** Routes, navigation, entity pages và plugin extensions hiển thị đúng trong staging.

### Giai đoạn 5 — Backend và config compatibility

1. Kiểm tra backend plugin/service API và endpoint contract.
2. Validate config bằng schema của phiên bản đích.
3. Chạy database migration theo thứ tự yêu cầu.
4. Kiểm tra auth, permission, storage và external integration.
5. Đảm bảo frontend mới và backend mới tương thích trong rollout window.

**Gate 5:** Backend boot, health checks, auth và integration tests pass.

### Giai đoạn 6 — Release và quan sát

1. Deploy staging bằng artifact bất biến.
2. Chạy smoke, functional, visual và end-to-end tests.
3. Canary hoặc rollout theo môi trường/replica nếu kiến trúc cho phép.
4. Theo dõi error rate, latency, frontend exceptions và backend dependency failures.
5. Promote khi tất cả guardrail đạt.

**Gate 6:** Có evidence vận hành và quyết định promote/hold/rollback được ghi nhận.

## 10. Kiểm thử tương thích trước khi nâng cấp

### 10.1. Kiểm thử tĩnh và build

Các lệnh tùy package manager/repository:

```bash
# Cài dependency theo lockfile
yarn install --frozen-lockfile

# Kiểm tra type và lint theo script của workspace
yarn tsc
yarn lint

# Chạy unit tests
yarn test

# Build frontend/backend theo script của repository
yarn build:all
```

Tên script có thể khác nhau giữa Backstage repository và package manager. Xem `scripts` trong `package.json` của workspace trước khi chạy. Với Yarn Berry, dùng install mode tương ứng (ví dụ `--immutable`); với npm/pnpm, dùng frozen lockfile option của công cụ. Không copy command rồi giả định repository có script `build:all`.

### 10.2. Kiểm thử API contract

Với plugin nội bộ, tạo test cho:

- API ref được resolve từ app context.
- API method trả đúng kiểu dữ liệu và error semantics.
- Permission check cho phép/chặn đúng user.
- Config schema chấp nhận cấu hình hợp lệ và từ chối cấu hình sai.
- Backend endpoint giữ contract mà frontend gọi.
- Plugin xử lý API unavailable, timeout và partial response.

Nếu backend và frontend deploy độc lập, kiểm tra cả hai tổ hợp trong rollout window: frontend mới với backend cũ, frontend cũ với backend mới, nếu kiến trúc yêu cầu chúng cùng tồn tại.

### 10.3. Kiểm thử frontend behavior

Kiểm tra ít nhất:

- App khởi động và render navigation.
- Catalog entity page, overview card, tab và deep link.
- Search, filters, pagination và route parameters.
- Plugin lazy loading và error boundary.
- Sign-in, sign-out, session expiry và user/group mapping.
- Permission-based visibility và backend authorization.
- Theme, responsive layout, accessibility và browser console.
- Không có API call 401/403/404/5xx bất thường.

### 10.4. Visual regression và end-to-end

Ảnh chụp màn hình trước/sau có thể giúp phát hiện thay đổi layout, nhưng không thay thế functional test. E2E test nên đi qua luồng người dùng quan trọng: đăng nhập, mở entity, xem TechDocs, mở Kubernetes tab, tạo hoặc xem template, kiểm tra quyền và sign out.

Chạy test trong browser/môi trường staging tương đương production, với fixture và user role khác nhau. Không chỉ test tài khoản admin vì có thể bỏ sót lỗi permission của developer thông thường.

## 11. Kiểm tra config schema và backend compatibility

Backstage config là một contract khác với TypeScript API. Package có thể đổi key, cấu trúc hoặc default. Kiểm tra:

- `app-config.yaml` và các overlay theo môi trường.
- Schema config do plugin/backend package cung cấp.
- Secret references và environment variable names.
- Proxy endpoints, target URL và auth headers.
- Publisher/storage settings của TechDocs.
- Kubernetes cluster locator và auth provider.
- Identity provider, sign-in resolver và permission policy.
- Backend plugin registration và service dependencies.

Chạy config validation theo CLI/tooling của đúng phiên bản Backstage. Không đưa secret thật vào file config dùng cho test hoặc commit. Nếu config key cũ bị deprecated, có thể giữ song song trong giai đoạn tương thích nếu migration guide cho phép; sau đó bỏ key cũ trong release riêng.

## 12. Rollout frontend/backend an toàn

### 12.1. Tách artifact frontend và backend

Frontend bundle và backend server có thể được build/deploy khác nhịp. Đảm bảo contract API giữa hai bên tương thích trong thời gian rollout. Nếu frontend mới gọi endpoint chưa có ở backend cũ, không deploy frontend trước trừ khi có feature flag hoặc fallback.

Một trình tự thường an toàn:

1. Deploy backend có hỗ trợ cả contract cũ và mới.
2. Xác minh health, auth và endpoint mới.
3. Deploy frontend mới sử dụng contract mới.
4. Quan sát client errors và backend metrics.
5. Khi hết rollback window, loại bỏ contract cũ ở release sau.

Nếu thay đổi không tương thích và không thể hỗ trợ song song, cần maintenance/cutover có kế hoạch hoặc chiến lược Recreate phù hợp. Không giả định Rolling Update tự làm API contract tương thích.

### 12.2. Canary/gradual rollout

Nếu portal chạy nhiều replica hoặc hỗ trợ traffic split, có thể tăng exposure theo từng bước. Theo dõi:

- Frontend uncaught exceptions và failed chunk loads.
- API 4xx/5xx theo endpoint/plugin.
- Backend latency, timeout và connection pool.
- Login failure và permission denial.
- Catalog/TechDocs/Kubernetes plugin availability.
- Page load performance và user journey success.

Một frontend bundle mới có thể được cache ở CDN/browser; đảm bảo asset versioning và compatibility khi frontend/backend rollout lệch thời gian. Nếu rollback frontend, backend vẫn cần hỗ trợ bundle cũ trong cửa sổ rollback.

### 12.3. Database migration

Nếu upgrade plugin hoặc backend yêu cầu database migration, đọc migration notes và đánh giá khả năng tương thích. Với migration additive, có thể dùng expand-migrate-contract. Với migration destructive/irreversible, cần backup, rehearsal, downtime budget và rollback/roll-forward plan. Rollback image không tự hoàn tác database schema.

## 13. Theo dõi và quyết định Promote/Hold/Rollback

| Tín hiệu | Promote | Hold | Rollback/Abort |
|---|---|---|---|
| Frontend runtime errors | Trong baseline/SLO | Tăng nhẹ hoặc chưa đủ mẫu | Tăng mạnh, ảnh hưởng luồng chính |
| API errors/latency | Trong guardrail | Có regression cần điều tra | Hard threshold hoặc outage |
| Auth/permission | Login và authorization đúng | Có mismatch nhóm nhỏ chưa rõ | User sai quyền hoặc không thể truy cập portal |
| Plugin availability | Các plugin trọng yếu hoạt động | Một plugin phụ lỗi có workaround | Catalog/identity/core portal hỏng |
| Config/migration | Schema và migration pass | Migration đang chạy/chưa validate | Data corruption hoặc config không thể phục hồi |
| Frontend assets | Bundle và lazy chunks load đúng | CDN propagation chưa hoàn tất | Chunk 404 diện rộng hoặc version mismatch |

Không promote chỉ vì container healthy. Cần xác minh user journey và các integration cốt lõi. Ghi release ID, package versions, commit, config revision, test evidence và người ra quyết định.

## 14. Rollback và giới hạn

Rollback cần phân loại:

- **Frontend rollback:** phục hồi bundle/container trước, đảm bảo CDN/cache không giữ tham chiếu asset đã xóa.
- **Backend rollback:** quay lại artifact tương thích với frontend đang phục vụ.
- **Plugin rollback:** chỉ khi plugin version cũ còn tương thích với core/backend/config hiện tại.
- **Config rollback:** phục hồi key/value cũ nhưng không đưa secret vào log hoặc commit.
- **Database recovery:** migration ngược, restore hoặc roll-forward; quyết định riêng với image rollback.

Trước khi rollback, xác định frontend bundle đang được cache, backend contract nào đã thay đổi và database migration đã chạy tới đâu. Một rollback không đồng bộ có thể làm app cũ gọi API mới hoặc app mới gọi backend cũ.

### 14.1. Rollback matrix

| Sự cố | Hành động ưu tiên | Kiểm tra sau rollback |
|---|---|---|
| Frontend route/plugin biến mất | Phục hồi frontend artifact hoặc config extension | Deep links và entity pages hoạt động |
| Plugin API compile fail | Revert dependency/plugin migration hoặc hoàn thiện adapter | Type/build/unit tests pass |
| Backend endpoint 5xx | Rollback backend nếu contract còn tương thích | Frontend cũ/mới đều hoạt động theo matrix |
| Auth/permission sai | Revert policy/config, thu hồi token bị lộ nếu có | Login và access control đúng |
| Config schema invalid | Khôi phục config revision đã biết tốt | Backend boot và plugin health pass |
| Database migration lỗi | Dừng rollout, đánh giá restore/roll-forward | Schema/data invariant được xác minh |
| Frontend chunk cache lỗi | Phục hồi asset version và cache policy | Không còn chunk 404 trên browser mới/cũ |

## 15. Ví dụ thực hành: plugin nội bộ chuyển sang frontend system mới

### Bối cảnh

Portal có plugin nội bộ `service-health` hiển thị trạng thái health trong entity page. Plugin dùng API ref từ core, đăng ký route theo mô hình truyền thống và được gắn thủ công vào `EntityPage.tsx`. Tổ chức muốn nâng cấp app sang frontend system mới theo migration path của Backstage release đang sử dụng.

### Bước 1 — Inventory

1. Ghi version app, backend, plugin Catalog và plugin `service-health`.
2. Tìm tất cả import từ `@backstage/*` và xác định internal path.
3. Liệt kê route ref, entity page extension, API factory và config key.
4. Xác định plugin có dùng alpha/beta/internal API không.

### Bước 2 — API review

1. Đọc release notes và migration guide của frontend system đích.
2. Kiểm tra API report/JSDoc deprecation.
3. Tạo deprecation register và mapping API cũ sang API mới.
4. Xác định phần nào có adapter hoặc cần viết lại.

### Bước 3 — Pilot migration

1. Tạo branch riêng cho plugin `service-health`.
2. Chuyển plugin registration/extension theo đúng API của release đích.
3. Giữ business logic và API contract độc lập với UI composition.
4. Viết test cho entity route, API loading, permission và error state.

### Bước 4 — Compatibility test

1. Build app/frontend và backend.
2. Chạy unit/integration tests.
3. Chạy E2E với user thuộc Group payments và user không có quyền.
4. Xác minh entity page hiển thị đúng và deep link không đổi ngoài dự kiến.
5. Kiểm tra frontend/backend compatibility khi deploy lệch thời gian.

### Bước 5 — Staging rollout

1. Deploy backend tương thích trước nếu migration yêu cầu.
2. Deploy frontend mới vào staging.
3. Theo dõi runtime exceptions, failed API calls và page load.
4. So sánh ảnh chụp UI và user journey với baseline.
5. Ghi quyết định promote/hold/rollback.

### Bước 6 — Production và cleanup

1. Triển khai theo release window và rollout policy.
2. Theo dõi dashboard trong rollback window.
3. Khi ổn định, loại bỏ legacy route/extension và deprecation adapter trong release riêng.
4. Cập nhật dependency inventory, runbook và ownership của plugin.

**Gate hoàn thành:** Plugin hoạt động trong frontend system đích; API import chỉ dùng public export được chấp nhận; entity page, auth, permission và deep link pass; có evidence rollback và không còn dependency legacy ngoài danh sách được miễn.

## 16. Checklist đánh giá API và frontend trước upgrade

### API stability

- [ ] Ghi package version và API stability level cho API đang dùng.
- [ ] Xác định public/stable, beta, alpha, internal và deprecated usage.
- [ ] Đọc release notes, changelog, API reports và migration guide.
- [ ] Không import internal implementation path nếu có public export.
- [ ] Mỗi deprecation có consumer, owner, replacement và deadline.
- [ ] Plugin nội bộ có adapter/test cho API dễ thay đổi.

### Frontend system

- [ ] Xác định app đang dùng frontend system truyền thống hay mới.
- [ ] Inventory plugin registration, routes, route refs và entity page extensions.
- [ ] Kiểm tra API factories, config, identity, permission và theme.
- [ ] Xác định plugin nào chưa tương thích với frontend system đích.
- [ ] Migration theo hướng dẫn của đúng release; không trộn pattern tùy tiện.
- [ ] Kiểm tra lazy loading, deep links, error boundaries và assets.

### Dependency/config/backend

- [ ] Version app/core/frontend/backend/plugin được align theo release guidance.
- [ ] Lockfile và peer dependencies không có conflict chưa giải quyết.
- [ ] Node.js, package manager, React và TypeScript đáp ứng yêu cầu.
- [ ] Config schema và secret injection được validate.
- [ ] Backend endpoints và database migration có compatibility plan.
- [ ] Identity provider và permission policy được test.

### Release và recovery

- [ ] Có baseline build/test và artifact digest.
- [ ] Unit, integration, visual và E2E tests pass.
- [ ] Staging user journey pass với nhiều role.
- [ ] Dashboard có frontend exception, API errors, latency và plugin health.
- [ ] Frontend/backend rollout order được xác định.
- [ ] Rollback matrix bao gồm asset cache, config, plugin và database.
- [ ] Có owner, release decision và rollback window.

Đánh giá API stability và thay đổi frontend trước upgrade giúp nhóm hiểu rõ contract nào có thể tin cậy, contract nào cần migration và phần nào chỉ là implementation detail. Hãy kết hợp API inventory, deprecation register, compatibility matrix và kiểm thử người dùng thực tế. Chuyển frontend system theo migration path của đúng phiên bản, align dependency/config, triển khai backend/frontend theo thứ tự tương thích và chỉ promote khi plugin, identity, entity page cùng các user journey trọng yếu hoạt động đúng. Rollback phải bao phủ cả bundle, backend, config và dữ liệu, không chỉ quay lại một image cũ.
