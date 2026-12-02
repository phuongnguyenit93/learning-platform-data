# Di chuyển nội dung legacy sang frontend hoặc backend system phù hợp

Backstage đang phát triển các hệ thống frontend và backend mới để chuẩn hóa cách plugin khai báo chức năng, nhận dependency và mở rộng portal. Nhiều instance hiện hữu vẫn có plugin được xây dựng theo kiến trúc legacy: frontend app tự lắp ráp plugin, route và API; backend khởi tạo plugin bằng các môi trường và factory cũ; các module dùng trực tiếp service hoặc phụ thuộc vào cách khởi động của backend.

Di chuyển legacy không chỉ là đổi tên import. Mục tiêu là đặt mỗi trách nhiệm vào đúng hệ thống: giao diện, page, navigation và extension thuộc frontend system; HTTP route, database, scheduler, permission và integration service thuộc backend system. Hợp đồng API và dữ liệu nằm giữa hai phía cần được giữ tương thích trong suốt quá trình chuyển đổi.

Bài học này hướng dẫn kiểm kê plugin legacy, xác định phần nào nên chuyển sang frontend system hoặc backend system, thiết kế adapter khi cần, triển khai theo từng đợt và loại bỏ đường legacy sau khi có bằng chứng. Các ví dụ minh họa những pattern phổ biến của Backstage; API cụ thể có thể thay đổi theo phiên bản package đang cài. Luôn xác minh package và migration guide tương ứng với release train của portal.

Sau bài học, người học có thể:

- Phân biệt frontend system, backend system và các contract dùng chung.
- Nhận diện page, route, navigation, API client và entity extension trong frontend legacy.
- Nhận diện plugin router, PluginEnvironment, database, scheduler và service dependency trong backend legacy.
- Lập inventory và dependency map trước khi di chuyển.
- Chuyển frontend plugin sang mô hình extension-based mà không thay đổi URL hoặc trải nghiệm người dùng ngoài kế hoạch.
- Chuyển backend plugin sang service dependency và initialization lifecycle của backend system mới.
- Dùng backend module hoặc extension point để bổ sung hành vi cho plugin khác.
- Bảo toàn API contract, permission, Catalog entity, database schema và scheduled task.
- Thiết kế compatibility adapter, feature flag và staged rollout.
- Kiểm thử, quan sát, rollback và xóa code legacy an toàn.

## 1. Hiểu hai hệ thống mới và ranh giới trách nhiệm

Frontend system và backend system giải quyết hai bài toán khác nhau. Không nên chuyển một thành phần frontend vào backend chỉ vì nó gọi API; cũng không nên để frontend nắm quyền truy cập database hoặc secret.

### 1.1. Frontend system

Frontend system tổ chức cách portal khai báo và kết hợp các extension. Một plugin có thể cung cấp page, navigation item, entity content, entity card, API integration hoặc các extension point khác. App tập hợp các feature và cấu hình cách chúng xuất hiện.

Các trách nhiệm thường thuộc frontend:

- Page, route và navigation.
- Component, layout, entity tab/card và search UI.
- API client chạy trong browser.
- UI permission check để ẩn/hiện chức năng.
- Extension data và extension input.
- Theme, icon và cấu hình hiển thị.
- Link tới TechDocs, Catalog entity và các trang portal.

Frontend permission check hỗ trợ trải nghiệm người dùng; backend vẫn phải kiểm tra quyền cho mọi thao tác được bảo vệ.

### 1.2. Backend system

Backend system tổ chức plugin và module thông qua plugin lifecycle, service dependency và extension point. Plugin khai báo service cần dùng, rồi đăng ký phần khởi tạo trong lifecycle của backend.

Các trách nhiệm thường thuộc backend:

- HTTP route và API endpoint.
- Database client, migration và transaction.
- Authentication, authorization và permission policy enforcement.
- Scheduler, task runner và background processing.
- Catalog processing, ingestion và integration.
- Discovery, configuration, logger, cache và external service.
- Secret access, outbound network và credential handling.
- Metrics, audit và backend event handling.

### 1.3. Shared contract

Một số phần không thuộc riêng frontend hay backend:

| Contract | Nội dung cần giữ ổn định |
|---|---|
| HTTP API | URL, method, schema, error, pagination và version |
| Route reference | Liên kết giữa page, navigation và plugin |
| Entity model | Kind, namespace, name, relation và annotation |
| Permission | Action, resource, policy và response |
| Config | Key, default, validation và secret reference |
| Database | Schema, migration history và dữ liệu |
| Event/task | Payload, idempotency, schedule và retry |
| Identity | User/group entity, ownership và token claims |

Khi di chuyển, giữ nguyên contract nếu không có yêu cầu thay đổi rõ ràng. Nếu phải đổi contract, lập migration plan riêng và bảo đảm version cũ/mới cùng hoạt động trong khoảng chuyển tiếp.

### 1.4. Bảng phân loại nhanh

| Thành phần legacy | Đích phù hợp | Lý do |
|---|---|---|
| React page và route | Frontend system | Là cấu trúc giao diện và điều hướng |
| Navigation item | Frontend system | Thuộc portal composition |
| Entity tab/card | Frontend system | Là extension hiển thị entity |
| Browser API client | Frontend system | Gọi backend qua contract công khai |
| HTTP router | Backend system | Phục vụ API và xử lý request |
| Database access | Backend system | Truy cập dữ liệu và transaction |
| Scheduled task | Backend system hoặc job platform | Chạy nền và điều phối |
| Permission policy | Backend system | Enforcement phải ở server |
| External integration secret | Backend system/secret manager | Không để credential trong browser |
| Catalog entity YAML | Catalog data contract | Không phải UI hay backend plugin code; giữ entity semantics khi migrate |
| TechDocs markdown | Documentation content | Giữ nội dung, cập nhật navigation/build nếu cần |

## 2. Inventory trước khi di chuyển

Không bắt đầu bằng cách thay tất cả import. Hãy tạo inventory cho từng plugin và ghi rõ chức năng, dependency, consumer và trạng thái hiện tại.

### 2.1. Inventory frontend

Thu thập:

- Plugin ID và package name.
- createPlugin, route reference và routable extension đang dùng.
- Page, nav item, entity content/card và search extension.
- API references, discovery URL và config usage.
- App wiring, route mounting và plugin dependency.
- Permission checks ở UI.
- Deep link hoặc URL được bookmark bên ngoài.
- Test, story, docs và ownership.

### 2.2. Inventory backend

Thu thập:

- Plugin ID và cách backend đăng ký plugin.
- Router, middleware và route path.
- Plugin environment hoặc legacy service locator.
- Database client, schema, migration và pool.
- Scheduler/task runner và scope.
- Authenticator, token, permission policy và identity mapping.
- Catalog processor, entity provider, collator hoặc integration.
- Config key, secret, external API và network dependency.
- Metrics, audit, logs và health checks.

### 2.3. Dependency map

Với mỗi plugin, lập bảng:

| Trường | Ví dụ |
|---|---|
| Plugin | catalog |
| Frontend entry | Catalog page, entity page, search |
| Backend entry | Catalog API, entity provider |
| Depends on | Identity, permission, database, discovery |
| Consumed by | Portal home, scaffolder, custom dashboard |
| Data | Catalog entities và relations |
| External systems | Git provider, Kubernetes, CI |
| Owner | Platform/catalog team |
| Migration target | Frontend system, backend system hoặc giữ nguyên |
| Risk | URL, permission, data, task, runtime |

Không giả định plugin frontend và backend luôn được migrate cùng lúc. Chúng có thể được phát hành độc lập nếu API contract vẫn tương thích.

### 2.4. Phân loại mức sẵn sàng

| Nhóm | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Ready | API tương ứng đã ổn định, ít dependency legacy | Pilot sớm |
| Adapter needed | Còn consumer hoặc extension cũ | Tạo compatibility layer |
| Contract change | Cần đổi route/API/schema/permission | RFC và migration riêng |
| Blocked | Phụ thuộc package chưa hỗ trợ hoặc plugin chưa có replacement | Giữ legacy có kiểm soát, ghi owner và điều kiện thoát |

## 3. Chọn thứ tự di chuyển

Frontend và backend system là hai luồng công việc có thể chạy song song nhưng cần một kế hoạch tích hợp.

### 3.1. Ưu tiên frontend trước khi

- Backend API đã ổn định và có test contract.
- Page/navigation có thể được chuyển độc lập.
- Không cần thay đổi database hoặc task.
- Muốn thử frontend composition mới với một plugin nhỏ.

### 3.2. Ưu tiên backend trước khi

- Backend legacy dùng dependency không được hỗ trợ hoặc khó test.
- Permission enforcement, auth hoặc database lifecycle cần chuẩn hóa.
- Có nhiều frontend consumer cần một API backend thống nhất.
- Cần chuyển background task hoặc integration ra khỏi frontend.

### 3.3. Di chuyển đồng thời

Chỉ chuyển cả frontend và backend cùng đợt khi contract, rollout và rollback đã được kiểm thử. Ví dụ, một plugin mới chưa có consumer có thể được triển khai end-to-end trong một release. Với plugin production lớn, tách các đợt thường giảm blast radius.

### 3.4. Không di chuyển chỉ để đổi kiến trúc

Trước khi bắt đầu, xác định lợi ích cụ thể:

- Giảm coupling và global state.
- Tách dependency hoặc lifecycle.
- Cải thiện testability.
- Hỗ trợ plugin/module composition.
- Giảm quyền truy cập quá rộng.
- Nâng khả năng quan sát và vận hành.
- Chuẩn bị cho upgrade framework.

Nếu không có mục tiêu hoặc đo lường, việc rewrite có thể tạo ra rủi ro mà không cải thiện vận hành.

## 4. Di chuyển frontend plugin legacy

Frontend legacy thường khai báo plugin, route và extension rồi lắp chúng vào app thủ công. Frontend system mới chuyển sang cách khai báo extension có metadata và dependency rõ ràng.

### 4.1. Pattern legacy thường gặp

Một plugin cũ có thể có cấu trúc khái niệm như sau:

~~~typescript
// Minh họa phong cách legacy; import và API cụ thể phụ thuộc phiên bản.
export const reportsPlugin = createPlugin({
  id: 'reports',
  routes: {
    root: reportsRouteRef,
  },
});

export const ReportsPage = reportsPlugin.provide(
  createRoutableExtension({
    name: 'ReportsPage',
    component: () =>
      import('./components/ReportsPage').then(m => m.ReportsPage),
    mountPoint: reportsRouteRef,
  }),
);
~~~

App legacy có thể mount page vào route và navigation bằng cấu hình tập trung. Trước khi chuyển, ghi lại route path, route ref, sidebar entry, entity tab và API dependency. Những URL đã được bookmark hoặc liên kết từ TechDocs cần tiếp tục hoạt động hoặc có redirect.

### 4.2. Mapping sang frontend system

| Legacy concept | Frontend system concept |
|---|---|
| Plugin factory | Frontend plugin/feature |
| Routable extension | Page extension |
| Route mounting trong app | Extension route và app composition |
| Sidebar item tự khai báo | Navigation extension |
| Entity tab/card tự gắn | Entity content/card extension |
| API ref | API/extension dependency được khai báo |
| App-level wiring | Feature discovery/composition |
| Plugin config | Frontend config schema/extension config |

Tên API và cách tạo extension thay đổi theo package/version. Dùng mapping này để thiết kế, sau đó tra API thực tế của release đang dùng.

### 4.3. Skeleton plugin theo frontend system

Đoạn dưới đây chỉ minh họa hình dạng feature: plugin khai báo page/navigation extension và để app compose chúng. Đây không phải file có thể build nguyên trạng vì factory cụ thể phụ thuộc API frontend system của phiên bản Backstage:

~~~typescript
// Pseudo-code: thay pageExtension/navigationExtension bằng factory
// được export bởi package frontend system trong release đang sử dụng.
export const reportsFrontendPlugin = createFrontendPlugin({
  pluginId: 'reports',
  extensions: [
    pageExtension({
      id: 'reports-page',
      path: '/reports',
      component: ReportsPage,
    }),
    navigationExtension({
      id: 'reports-navigation',
      title: 'Reports',
      path: '/reports',
      icon: ReportsIcon,
    }),
  ],
});
~~~

Trong implementation thật:

- Dùng factory và extension blueprint có trong package đã cài.
- Đặt plugin ID ổn định nếu identity của plugin không thay đổi.
- Khai báo route/page metadata theo API được hỗ trợ.
- Dùng extension input/output thay vì import nội bộ không được công khai.
- Giữ component presentation độc lập với app composition.
- Khai báo dependency API rõ ràng.
- Thêm test cho extension registration và route.

### 4.4. Giữ URL và route reference

URL là một contract với người dùng và hệ thống khác. Khi chuyển page:

1. Ghi lại path hiện tại và route ref.
2. Xác định consumer trong navigation, entity links, TechDocs và external bookmarks.
3. Giữ path cũ nếu frontend system cho phép.
4. Nếu path thay đổi, tạo redirect hoặc compatibility route.
5. Test direct navigation, refresh và deep link.
6. Kiểm tra base path/reverse proxy trong môi trường production.

Không chỉ test việc click từ trang chủ; test mở URL trực tiếp trong browser mới và refresh page.

### 4.5. API và state phía browser

Frontend chỉ gọi API công khai qua client/service được hỗ trợ. Không chuyển logic có secret, database query hoặc quyền đặc biệt vào browser.

Kiểm tra:

- Base URL và discovery.
- Authentication token và audience.
- Error mapping, retry và timeout.
- Pagination/filter contract.
- Loading/error/empty state.
- Cache và invalidation.
- Permission UI.
- Telemetry và correlation ID.

### 4.6. Entity extensions

Nếu plugin cũ thêm tab/card vào Catalog entity page:

- Xác định entity kind và entityRef được hỗ trợ.
- Giữ điều kiện hiển thị theo kind/annotation nếu cần.
- Giữ link và action behavior.
- Kiểm tra permission cho entity nhạy cảm.
- Không coi annotation do user kiểm soát là bằng chứng authorization.
- Test với entity thiếu metadata, entity sai namespace và entity không có quyền đọc.

### 4.7. Frontend configuration

Rà soát:

- app-config.yaml và config schema.
- Route/path và feature flags.
- API endpoint/discovery.
- Plugin enable/disable.
- Theme, icon và navigation.
- Public config so với secret.

Config phía browser có thể được người dùng xem. Không đưa credential, private URL nhạy cảm hoặc policy secret vào frontend config.

## 5. Di chuyển backend plugin legacy

Backend legacy thường phụ thuộc vào một environment chứa logger, config, database, discovery, token manager và các service khác. Backend system mới khuyến khích plugin khai báo dependency qua service references và đăng ký initialization theo lifecycle.

### 5.1. Pattern legacy thường gặp

Code cũ có thể nhận một PluginEnvironment, tự tạo router và đăng ký plugin qua backend startup file. Các dependency thường được truyền qua object environment hoặc import singleton.

Trước khi migrate, ghi lại:

- Router path và middleware order.
- Auth/permission behavior.
- Database client và schema.
- External API clients.
- Scheduler/task registration.
- Catalog processor/provider.
- Health, metrics và shutdown behavior.

### 5.2. Mapping sang backend system mới

| Legacy concept | Backend system concept |
|---|---|
| Plugin startup registration | createBackendPlugin và backend feature registration |
| PluginEnvironment | Dependency injection qua service references |
| Logger/config/discovery | Core services |
| Plugin database manager | Database service |
| Router factory | HTTP router service và router middleware |
| Plugin extension hook | Backend module hoặc extension point |
| Global singleton | Service factory hoặc dependency được quản lý |
| Startup side effect | registerInit lifecycle |
| Scheduled task | Scheduler service/task runner |

Không giữ dependency trong module-level singleton nếu lifecycle yêu cầu mỗi backend instance có thể khởi tạo và shutdown độc lập.

### 5.3. Ví dụ backend plugin mới

Đây là skeleton theo pattern backend system mới. Chữ ký service và cách mount router cần khớp package/API của release đang dùng:

~~~typescript
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export default createBackendPlugin({
  pluginId: 'reports',
  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
        database: coreServices.database,
      },
      async init({ httpRouter, logger, database }) {
        const db = await database.getClient();
        httpRouter.use(createReportsRouter({ logger, db }));
      },
    });
  },
});
~~~

Skeleton này thể hiện ba ý chính: plugin khai báo dependency, khởi tạo trong lifecycle và nhận database/logger qua service. Cần kiểm tra chính xác import, database client API và router contract của phiên bản đang dùng; không copy vào production trước khi compile/test.

### 5.4. Đăng ký backend feature

Backend system cho phép app backend thêm plugin/module bằng feature registration, ví dụ:

~~~typescript
const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('./plugins/reports'));

backend.start();
~~~

Ví dụ trên minh họa cách đăng ký feature; các package có thể export default feature hoặc yêu cầu cách import khác theo phiên bản. Xác minh package entrypoint và cách start backend thực tế.

### 5.5. Backend module và extension point

Dùng backend module khi muốn mở rộng một plugin đã tồn tại mà không fork hoặc sửa trực tiếp code plugin đó. Ví dụ:

- Thêm catalog entity provider.
- Đăng ký scaffolder action.
- Thêm permission policy hoặc integration module.
- Bổ sung processor hoặc processor extension.

Module nên khai báo pluginId, moduleId, dependency và lifecycle. Không truy cập internal state của plugin bằng import private path. Nếu plugin chưa có extension point công khai, cân nhắc đóng góp extension point upstream hoặc giữ adapter riêng có owner.

### 5.6. Router và middleware

Khi chuyển router:

- Giữ route path và response contract.
- Kiểm tra authentication middleware.
- Giữ permission enforcement trên server.
- Giữ CORS, body parsing, rate limit và request size limit.
- Giữ error mapping và correlation ID.
- Không mount router trước khi dependency cần thiết sẵn sàng.
- Đóng connection/worker khi backend shutdown.

Thay đổi thứ tự middleware có thể thay đổi behavior bảo mật. Viết test cho unauthenticated, authenticated-but-forbidden và authorized request.

### 5.7. Database và migration

Di chuyển backend plugin không nên đồng thời thay schema phá vỡ nếu chưa có kế hoạch riêng:

1. Xác định database/schema và migration history.
2. Giữ plugin ID và data ownership nếu chức năng vẫn là cùng một plugin.
3. Chạy migration theo một owner đã chọn.
4. Bảo đảm version cũ và mới cùng đọc/ghi được trong rollout.
5. Dùng expand-and-contract cho thay đổi schema.
6. Kiểm tra pool budget khi backend surge.
7. Backup/PITR và rehearsal trước destructive change.
8. Xác minh dữ liệu sau cutover.

Không xóa database chỉ vì thay đổi backend system. Kiến trúc plugin mới không đồng nghĩa dữ liệu cũ có thể bỏ.

## 6. Chuyển các nội dung legacy không phải plugin code

Một portal có thể có nội dung và metadata được tạo trong thời kỳ legacy. Cần phân biệt code migration với content/data migration.

### 6.1. Catalog entity

Catalog entity là dữ liệu mô tả component, API, resource, system, domain, group và user. Khi chuyển frontend/backend plugin:

- Giữ kind, namespace, name và entityRef nếu không có lý do đổi.
- Giữ owner, lifecycle, relations và annotations cần thiết.
- Kiểm tra processor/provider mới đọc cùng nguồn dữ liệu.
- Không tạo duplicate entity khi bật ingestion song song.
- So sánh số entity, relation và processing errors trước/sau.
- Giữ quyền truy cập và permission filtering.

Nếu phải đổi entity identity, tạo mapping cũ/mới và xử lý consumer của entityRef cũ.

### 6.2. TechDocs

Markdown docs không cần viết lại chỉ vì backend/frontend system thay đổi. Kiểm tra:

- backstage.io/techdocs-ref và repository location.
- mkdocs.yml, nav và docs directory.
- TechDocs generator/publisher version.
- Backend publisher/storage configuration.
- Build pipeline và permissions.
- Link từ Catalog entity và route.

Nếu chỉ thay UI route, giữ content và link ổn định. Nếu thay generator/publisher, chạy migration riêng và so sánh artifact trước khi chuyển traffic.

### 6.3. Scaffolder templates và actions

Khi chuyển Scaffolder backend:

- Giữ template entity và parameter schema.
- Kiểm tra action ID, input/output và permission.
- Di chuyển custom action registration theo extension/module API phù hợp.
- Giữ task state và log access theo policy.
- Đảm bảo external side effect có idempotency.
- Test template cũ trên backend mới.

Không đổi action ID cùng lúc với backend system migration trừ khi có compatibility mapping.

### 6.4. Config và secrets

Tách config public khỏi secret. Chuyển secret sang secret manager/Kubernetes Secret theo quy trình hiện hành; kiểm tra service account, RBAC, rotation và audit. Không ghi secret vào catalog-info, TechDocs, frontend config hoặc migration report.

### 6.5. Identity và permission

Kiểm tra user/group entity, provider mapping, ownership resolution, token claims và permission policy. Không coi owner của Catalog entity là quyền truy cập tự động tới mọi API. Khi chuyển backend, xác minh authorization vẫn được enforce server-side.

## 7. Compatibility layer và chuyển đổi từng phần

Không phải plugin nào cũng có thể chuyển ngay. Compatibility layer giúp giữ contract trong khi implementation bên dưới thay đổi.

### 7.1. Khi nên dùng adapter

- Frontend mới cần gọi API backend cũ trong một thời gian.
- Backend mới phải phục vụ consumer frontend cũ.
- Một plugin khác vẫn import extension hoặc service legacy.
- Route cũ cần được giữ trong khi page mới được lắp vào.
- Database schema chưa thể thay đổi cùng lúc.

Adapter cần có owner, mục tiêu, metric usage và ngày loại bỏ. Nếu adapter tồn tại vĩnh viễn, nó trở thành một API thứ hai phải bảo trì.

### 7.2. Adapter API

Ví dụ frontend client mới vẫn dùng endpoint cũ:

~~~typescript
export interface ReportsApi {
  listReports(): Promise<Report[]>;
}

export class LegacyReportsApi implements ReportsApi {
  constructor(private readonly fetchApi: FetchApi) {}

  async listReports(): Promise<Report[]> {
    const response = await this.fetchApi.fetch('/api/reports');
    if (!response.ok) {
      throw new Error('Reports request failed: ' + response.status);
    }
    return response.json();
  }
}
~~~

Đây là minh họa contract client, không phải API Backstage được cung cấp sẵn. Trong code thật, dùng discovery/auth fetch service phù hợp thay vì hard-code origin; kiểm tra token, timeout, error schema và permission.

### 7.3. Feature flag cho cutover

Có thể dùng flag để chọn implementation cũ/mới:

~~~typescript
const result = useNewReportsBackend
  ? await reportsV2Api.listReports()
  : await legacyReportsApi.listReports();
~~~

Đoạn code chỉ minh họa lựa chọn implementation. Flag không phải security boundary. Giữ một path mặc định an toàn, log release/config version và không dual-write nếu chưa có idempotency/reconciliation.

### 7.4. Strangler migration

Chuyển dần từng capability:

1. Đặt façade/contract ổn định trước.
2. Chuyển một route hoặc API nhỏ sang implementation mới.
3. Đo usage, latency và lỗi.
4. Chuyển consumer tiếp theo.
5. Khi không còn traffic legacy, loại bỏ adapter và code cũ.

Không chuyển toàn bộ plugin nếu chỉ một phần chức năng có thể được tách an toàn.

## 8. Dependency và package alignment

Backstage plugin thường phụ thuộc nhiều package nội bộ và package framework. Khi nâng cấp system, package version skew có thể tạo lỗi type, duplicate dependency hoặc runtime mismatch.

### 8.1. Kiểm tra package

- Xác định release version của Backstage app.
- Kiểm tra peer dependencies của plugin.
- Đồng bộ các package @backstage/* theo release train được hỗ trợ.
- Kiểm tra package frontend/backend system có mặt và tương thích.
- Tìm dependency private/internal hoặc API deprecated.
- Kiểm tra duplicate React/core package.
- Xác minh lockfile và package manager.

Không bump một package framework riêng lẻ chỉ để làm type error biến mất. Đọc peer dependency và upgrade guidance trước.

### 8.2. API surface

Ưu tiên public API:

- Import từ package entrypoint được tài liệu hóa.
- Tránh import file nội bộ trong dist hoặc src.
- Không truy cập internal service registry.
- Không dùng global singleton nếu lifecycle cần dependency injection.
- Không dựa vào implementation detail của plugin khác.

Nếu thiếu public extension point, ghi nhận gap và chọn giải pháp có owner thay vì tạo coupling mới.

### 8.3. Kiểm tra build

Chạy các lệnh của repository hiện tại, ví dụ:

~~~bash
yarn install --immutable
yarn tsc --noEmit
yarn lint
yarn test
yarn build
~~~

Các lệnh trên chỉ là ví dụ; monorepo có thể dùng script khác hoặc package manager khác. Không chạy mù lệnh trên production. Ghi lại phiên bản Node, package manager, lockfile và output của CI.

## 9. Kiểm thử migration

Migration hoàn tất khi behavior, security và vận hành còn đúng, không chỉ khi TypeScript compile.

### 9.1. Frontend tests

- Extension được đăng ký và xuất hiện đúng.
- Page route hoạt động khi click và direct navigation.
- Deep link và refresh không lỗi.
- Navigation active state đúng.
- Entity tab/card hiển thị theo điều kiện.
- API client xử lý auth, timeout, error và pagination.
- Permission UI không làm lộ chức năng.
- Responsive/accessibility và theme không regression.

### 9.2. Backend tests

- Plugin khởi tạo dependency đúng lifecycle.
- Router path và middleware giữ contract.
- Unauthorized/forbidden request bị từ chối.
- Database client và migration hoạt động.
- Shutdown đóng connection/task.
- Scheduler scope đúng khi nhiều replica.
- Retry/idempotency không tạo side effect trùng.
- Health/metrics/logging có đầy đủ.

### 9.3. Contract tests

Chạy test giữa frontend client và backend API:

- Request/response schema.
- Error status và error body.
- Pagination/filter/sort.
- Auth token audience và claims.
- Permission decisions.
- API version và backward compatibility.

### 9.4. Integration và end-to-end

Kiểm thử luồng người dùng:

1. Mở Catalog.
2. Mở một Component và entity tab.
3. Mở TechDocs.
4. Chạy Software Template.
5. Kiểm tra Scaffolder task và action.
6. Truy cập plugin page mới.
7. Thử thao tác với user không có quyền.
8. Kiểm tra deep link và browser refresh.

### 9.5. Data validation

So sánh:

- Entity count và entityRef.
- Owner và relation.
- Annotation cần thiết.
- Database row count/checksum theo domain.
- Task execution state.
- Permission decision.
- Catalog processing error.

Không chỉ so sánh số lượng; kiểm tra mẫu record và invariant nghiệp vụ.

## 10. Rollout theo từng wave

Một lộ trình mẫu cho portal có nhiều plugin:

| Wave | Phạm vi | Gate |
|---|---|---|
| 0 — Baseline | Inventory, dependency map, tests và metrics | Có owner, rollback và contract |
| 1 — Foundation | Package alignment, compatibility và CI | Build/test pass |
| 2 — Pilot frontend | Một page/plugin ít dependency | Route, extension và UX đạt |
| 3 — Pilot backend | Một plugin API đơn giản | Startup, API, permission và DB đạt |
| 4 — Integration | Consumer và module phụ thuộc | Contract/integration tests đạt |
| 5 — Broad rollout | Các plugin còn lại theo nhóm | SLO, error và support load đạt |
| 6 — Cleanup | Xóa adapter và legacy wiring | Không còn legacy usage |

Không bắt đầu wave tiếp theo khi wave trước còn lỗi nghiêm trọng chưa có containment.

### 10.1. Canary cho backend

- Deploy backend mới ở staging.
- Nếu có thể, route một nhóm request hoặc environment test tới backend candidate.
- Theo dõi startup, API error, latency, DB pool và task.
- Tăng exposure theo gate.
- Giữ schema tương thích với backend cũ trong mixed-version window.

Nếu backend mới và cũ cùng truy cập DB, kiểm tra migration và dual-run behavior trước khi tăng traffic.

### 10.2. Canary cho frontend

- Bật feature cho internal users hoặc một cohort.
- Theo dõi page load, JS error, API error và navigation.
- Kiểm tra direct link, browser cache và service worker nếu có.
- Tăng cohort khi UX và contract ổn định.

Frontend asset có thể được cache ở CDN/browser; rollback cần xem xét cache invalidation và versioned asset path.

### 10.3. Gate

Gate nên bao gồm:

- Error rate và p95/p99 latency.
- Startup/readiness và restart count.
- Database connection/pool usage.
- Permission denied bất thường.
- Catalog processing errors.
- Task failure/duplicate count.
- Frontend JS errors và page load.
- Developer feedback và support tickets.

## 11. Rollback và phục hồi

Rollback cần được định nghĩa trước cutover. Một số thay đổi code có thể revert nhanh; schema, data và external side effect có thể không đảo ngược.

### 11.1. Frontend rollback

- Chuyển app composition về plugin/extension legacy nếu compatibility còn.
- Khôi phục route/navigation mapping.
- Phát hành asset version trước.
- Purge cache nếu cần và có kiểm soát.
- Giữ API backend tương thích với cả frontend version cũ và mới.

### 11.2. Backend rollback

- Roll back image/artifact về version đã pin.
- Kiểm tra schema vẫn tương thích với version cũ.
- Không chạy down migration phá dữ liệu trong incident.
- Giữ API contract tương thích.
- Dừng task mới và xử lý task đang chạy theo checkpoint.
- Xác minh pool, health và error rate.

### 11.3. Data rollback

Nếu migration đã ghi dữ liệu:

- Xác định record/field đã thay đổi.
- Dùng backup/PITR hoặc forward repair theo recovery plan.
- Reconcile dual-write hoặc event.
- Không xóa dữ liệu mới chỉ để khớp code cũ nếu chưa xác minh.
- Giữ audit và incident evidence.

### 11.4. Rollback decision matrix

| Triệu chứng | Hành động ưu tiên |
|---|---|
| UI lỗi nhưng backend/API ổn định | Rollback frontend composition/assets |
| API mới lỗi, schema tương thích | Rollback backend artifact hoặc route traffic về implementation cũ |
| Permission regression | Disable route/action hoặc rollback ngay; xác minh server enforcement |
| Migration fail trước khi thay schema | Pause rollout, repair migration owner |
| Migration đã commit một phần | Đánh giá schema/data, không chạy down migration mù |
| Task duplicate | Pause task registration, deduplicate/reconcile side effect |
| DB pool saturation | Giảm concurrency/surge, xử lý pool budget trước khi restart |

## 12. Security và identity trong quá trình di chuyển

Di chuyển system có thể làm thay đổi nơi xác thực, nơi enforce permission hoặc cách truyền token.

### 12.1. Frontend

- Chỉ dùng public config.
- Không chứa credential trong bundle.
- Dùng API client/discovery/auth integration được hỗ trợ.
- Không dựa vào việc ẩn button để bảo vệ API.
- Không lưu token lâu hơn cần thiết.
- Xử lý session expiry và logout.

### 12.2. Backend

- Khai báo service dependency rõ ràng.
- Dùng identity/token service phù hợp.
- Enforce permission ở endpoint.
- Kiểm tra ownership và resource permission.
- Dùng least privilege cho database và external integration.
- Đưa secret qua secret manager.
- Audit hành động đặc quyền.

### 12.3. Identity mapping

Nếu thay đổi identity provider hoặc resolver:

- Giữ entityRef user/group ổn định khi có thể.
- Kiểm tra normalization của email/username.
- Kiểm tra group membership và nested group.
- Kiểm tra ownership relation.
- Test user bị disable hoặc mất membership.
- Test permission deny khi identity không xác định.

Không migrate identity và frontend/backend system trong cùng một bước nếu không có lý do; tách thay đổi giúp dễ xác định nguyên nhân regression.

## 13. Observability và vận hành sau migration

Gắn release/version vào logs, traces và metrics để phân biệt request từ code legacy và code mới trong thời gian chuyển tiếp.

### 13.1. Backend signals

- Plugin initialization duration.
- Request rate, error rate, p95/p99 latency.
- Database pool wait/usage và migration duration.
- Scheduler execution, retry và duplicate.
- Permission decision count.
- Catalog ingestion/processing error.
- Restart, readiness và shutdown duration.

### 13.2. Frontend signals

- Page load và route navigation time.
- JavaScript exception.
- API error theo endpoint.
- Extension render failure.
- User cohort và app version.
- Direct link/refresh failure.

### 13.3. Migration progress

Dashboard nên cho biết:

- Plugin nào còn legacy.
- Plugin nào đã chuyển frontend/backend.
- Adapter nào còn traffic.
- Consumer nào chưa migrate.
- Exception/blocker.
- Error rate theo implementation.
- Cutover và rollback event.

### 13.4. Log và correlation

Gắn request/correlation ID, plugin ID, release ID và version vào log. Tránh log access token, secret hoặc dữ liệu người dùng không cần thiết. Khi chuyển router, giữ correlation header và error schema để trace không bị đứt.

## 14. Những lỗi di chuyển thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Plugin không xuất hiện trong app mới | Feature/extension chưa được đăng ký hoặc dependency thiếu | Kiểm tra feature composition và package export |
| Page có trong navigation nhưng direct link lỗi | Route mapping/base path sai | Test route ref, path và proxy |
| Entity tab biến mất | Extension filter hoặc entity kind condition đổi | So sánh condition và entity metadata |
| API 401/403 sau migration | Token audience, identity hoặc permission policy đổi | Trace auth context và server policy |
| Backend plugin không khởi tạo | Service dependency chưa đăng ký hoặc init fail | Đọc init log và dependency graph |
| DB schema lệch | Migration owner hoặc version mismatch | So sánh migration history và schema |
| Task chạy hai lần | Legacy và new scheduler cùng đăng ký | Chọn một scheduler, deduplicate và kiểm tra scope |
| Package build lỗi | Version skew hoặc private API | Đồng bộ release train và dùng public API |
| Frontend bundle tăng lớn | Import không cần thiết hoặc duplicate package | Inspect bundle và dependency graph |
| Rollback không hoạt động | Contract/schema đã phá vỡ version cũ | Thiết kế expand-contract và test rollback trước |

## 15. Runbook di chuyển một plugin legacy

### 15.1. Trước thay đổi

1. Ghi plugin ID, owner và version.
2. Đọc code, config và public API hiện tại.
3. Lập frontend/backend dependency map.
4. Ghi route, API, permission, database và task contract.
5. Ghi baseline metrics và test.
6. Chọn target system và migration order.
7. Xác định adapter, feature flag và rollback.

### 15.2. Thực hiện

1. Đồng bộ package version.
2. Tạo implementation mới trong branch riêng.
3. Giữ contract và data schema tương thích.
4. Chuyển một capability nhỏ.
5. Viết unit, contract và integration test.
6. Build app/backend và chạy static checks.
7. Deploy staging, kiểm tra health và permission.
8. Pilot cohort/internal users.
9. Mở rộng theo gate.

### 15.3. Sau cutover

1. Theo dõi error, latency và developer feedback.
2. Xác minh không còn consumer dùng route/API cũ.
3. Kiểm tra task và data integrity.
4. Xóa adapter khi usage bằng 0 qua chu kỳ phù hợp.
5. Xóa legacy registration/import/config.
6. Cập nhật TechDocs và Catalog metadata.
7. Lưu migration decision và release notes.

### 15.4. Dừng hoặc rollback khi

- Permission regression hoặc data leakage.
- API contract phá vỡ consumer quan trọng.
- Database migration không tương thích.
- Error rate hoặc latency vượt SLO.
- Task side effect bị duplicate.
- Không thể quan sát hoặc xác định implementation đang phục vụ.

## 16. Bài thực hành: chuyển plugin Reports

Thực hiện trên Backstage sandbox hoặc branch thử nghiệm. Không đổi production app hoặc database khi chưa có change approval.

### Bối cảnh

Plugin Reports hiện dùng frontend legacy page và một backend router cũ. Page hiển thị danh sách báo cáo; backend đọc dữ liệu từ database và có một scheduled task đồng bộ dữ liệu mỗi giờ.

### Phần A — Inventory

1. Tìm plugin ID, package và owner.
2. Ghi route path, navigation entry và entity link.
3. Ghi endpoint, auth/permission và response schema.
4. Ghi database schema/migration và pool configuration.
5. Ghi scheduled task frequency, scope và idempotency.
6. Vẽ dependency map.

### Phần B — Frontend

1. Tách page component khỏi app wiring.
2. Định nghĩa API contract client.
3. Tạo frontend plugin/extension theo API của phiên bản lab.
4. Khai báo page và navigation extension.
5. Giữ route cũ hoặc tạo redirect.
6. Test direct URL, refresh, permission và API error.

### Phần C — Backend

1. Chuyển plugin router sang backend plugin lifecycle mới.
2. Khai báo logger, HTTP router và database service dependency.
3. Giữ endpoint và response contract.
4. Chuyển task registration sang scheduler service phù hợp.
5. Xác minh task scope và idempotency khi chạy hai replica.
6. Test authentication, authorization và graceful shutdown.

### Phần D — Rollout

1. Deploy backend mới ở staging với schema tương thích.
2. Kiểm tra API contract từ frontend cũ.
3. Deploy frontend mới và kiểm tra route.
4. Pilot một nhóm user.
5. Theo dõi error/latency/task/DB pool.
6. Thực hiện rollback drill.
7. Chỉ xóa adapter khi legacy usage không còn.

### Deliverables

- Plugin inventory và dependency map.
- Bảng mapping legacy sang frontend/backend system.
- Frontend extension/page/navigation implementation.
- Backend plugin/module implementation.
- API contract và permission tests.
- Database/task compatibility plan.
- Rollout và rollback plan.
- Dashboard migration progress.
- Cleanup checklist.

### Tiêu chí hoàn thành

- Xác định đúng phần frontend, backend và shared contract.
- URL và API contract giữ ổn định hoặc có migration plan.
- Backend permission được enforce server-side.
- Database migration có một owner và tương thích mixed-version.
- Scheduled task không chạy duplicate khi nhiều replica.
- Tests bao phủ direct route, API, auth, data và task.
- Rollback đã được thử trong staging.
- Legacy adapter chỉ bị xóa khi consumer inventory và telemetry xác nhận không còn usage.

## 17. Checklist production

### Inventory và thiết kế

- [ ] Plugin owner, ID và version đã được ghi.
- [ ] Frontend/backend/shared responsibility được phân loại.
- [ ] Route, API, permission, database và task contract đã được lập.
- [ ] Dependency và consumer đã được inventory.
- [ ] Target system và migration order có rationale.
- [ ] Adapter có owner và ngày cleanup.

### Frontend

- [ ] Page/navigation/entity extension được đăng ký.
- [ ] Route và deep link hoạt động.
- [ ] API client dùng discovery/auth phù hợp.
- [ ] Permission UI và server policy nhất quán.
- [ ] Không có secret trong bundle/config.
- [ ] Browser refresh/cache và direct URL đã test.

### Backend

- [ ] Plugin/module khai báo dependency qua service.
- [ ] Router/middleware contract được giữ.
- [ ] Auth/permission được enforce server-side.
- [ ] Database/migration ownership rõ.
- [ ] Pool budget có tính surge replica.
- [ ] Scheduler scope, idempotency và overlap được kiểm thử.
- [ ] Shutdown/health/metrics/logging hoạt động.

### Rollout và rollback

- [ ] Package versions tương thích.
- [ ] Unit/contract/integration/E2E tests pass.
- [ ] Schema tương thích trong mixed-version window.
- [ ] Canary/bake window và gate được xác định.
- [ ] SLO, permission và data integrity được theo dõi.
- [ ] Rollback frontend/backend/data có kế hoạch riêng.
- [ ] Có owner trực và change window.

### Cleanup

- [ ] Legacy usage được đo từ source và runtime.
- [ ] Consumer đã chuyển hết.
- [ ] Adapter và duplicate registration được xóa.
- [ ] Catalog/TechDocs/config được cập nhật.
- [ ] Release notes và decision log được lưu.

**Nguyên tắc vận hành:** di chuyển legacy sang đúng frontend hoặc backend system bằng cách giữ ổn định contract, chuyển từng capability và kiểm chứng bằng telemetry. Frontend chịu trách nhiệm composition và trải nghiệm; backend chịu trách nhiệm API, dữ liệu, permission và công việc nền. Chỉ loại bỏ đường legacy sau khi consumer, dữ liệu và khả năng rollback đã được xác minh.
