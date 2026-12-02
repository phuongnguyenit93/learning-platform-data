# Phân biệt frontend plugin, backend plugin, module và core service trong Backstage

## 1. Vì sao cần phân biệt bốn thành phần?

Backstage là nền tảng xây dựng **developer portal**: nơi lập trình viên khám phá hệ thống qua Software Catalog, xem metadata sở hữu dịch vụ, dùng Software Templates để tự phục vụ, đọc TechDocs và truy cập các công cụ DevOps. Trong phạm vi **DEVOPS_BACKSTAGE**, một tính năng mới thường đi qua cả giao diện, API và hạ tầng tích hợp. Nếu không xác định đúng trách nhiệm, nhóm phát triển dễ đặt logic nghiệp vụ ở frontend, tạo plugin mới chỉ để thêm một bộ xử lý cho Catalog, hoặc biến core service thành nơi chứa logic sản phẩm.

Backstage phân biệt các thành phần chính:

- **Frontend plugin**: đóng gói tính năng chạy trên trình duyệt và các phần mở rộng giao diện.
- **Backend plugin**: sở hữu một năng lực phía máy chủ, gồm xử lý nghiệp vụ, API, trạng thái và tích hợp.
- **Backend module**: lắp thêm hoặc tùy biến hành vi cho **một backend plugin hiện có** thông qua extension point của plugin đó.
- **Core service**: cung cấp hạ tầng dùng chung cho backend plugin và module, chẳng hạn cấu hình, log, database hoặc HTTP router, qua cơ chế dependency injection.

**Mục tiêu học tập:** Sau bài này, người học có thể xác định thành phần phù hợp cho một yêu cầu, mô tả đường đi của request và viết được bộ khung code minh họa cho từng khái niệm.

## 2. Bản đồ kiến trúc

~~~mermaid
flowchart LR
  Dev["Lập trình viên"] --> App["Frontend app"]
  subgraph Browser["Trình duyệt"]
    App --> FE["Frontend plugin<br/>trang, thẻ, điều hướng"]
  end
  FE -->|"HTTP API + danh tính"| BP
  subgraph Server["Backend instance (đơn vị triển khai)"]
    BP["Backend plugin<br/>API + nghiệp vụ"]
    Mod["Backend module<br/>bổ sung chức năng"]
    EP["Extension point<br/>do plugin cung cấp"]
    Svc["Core services<br/>logger, config, database, router..."]
    Mod -->|"đăng ký qua"| EP
    EP --> BP
    BP -->|"yêu cầu qua ServiceRef"| Svc
    Mod -->|"yêu cầu qua ServiceRef"| Svc
  end
  BP --> External["Git, Kubernetes, CI/CD,<br/>database hoặc API khác"]
~~~

**App** là điểm lắp ghép các frontend feature; **backend instance** là điểm lắp ghép các backend plugin, module và service factory. Một backend instance có thể chứa nhiều plugin; có thể triển khai một hoặc nhiều backend instance tùy nhu cầu cô lập và mở rộng. Backend plugin vẫn có ranh giới logic độc lập ngay cả khi các plugin cùng chạy trong một tiến trình.

Một thao tác minh họa: người dùng mở trang kiểm tra trạng thái dịch vụ trên portal; frontend plugin hiển thị trang và gọi API; backend plugin xử lý truy vấn trạng thái với quyền của người gọi; backend module (nếu cần) thêm cách thu thập dữ liệu; core services cấp logger, config, database và những dịch vụ nền tảng liên quan.

## 3. Bảng so sánh nhanh

| Tiêu chí | Frontend plugin | Backend plugin | Backend module | Core service |
| --- | --- | --- | --- | --- |
| Nơi chạy | Frontend app, trong trình duyệt | Backend instance | Cùng backend instance với plugin được mở rộng | Trong backend instance, được cấp cho plugin/module |
| Vai trò chính | Trình bày, tương tác, điều hướng, frontend API | Cung cấp năng lực server và API nghiệp vụ | Bổ sung/tùy biến một backend plugin có sẵn | Cung cấp hạ tầng, tiện ích kỹ thuật dùng chung |
| Cách khai báo thường gặp | **createFrontendPlugin** | **createBackendPlugin** | **createBackendModule** | **coreServices.xxx** và service factory |
| Đơn vị kết nối | Frontend extensions, routes, utility APIs | HTTP, services, extension points | Extension point của plugin đích và services | ServiceRef được backend giải quyết thành implementation |
| Ví dụ | Trang Catalog, thẻ thông tin chủ sở hữu, giao diện TechDocs | Catalog backend, Scaffolder backend, API trạng thái dịch vụ | Catalog processor mới, Scaffolder action mới | Logger, config, database, discovery, httpRouter |
| Có độc lập về nghiệp vụ? | Có thể sở hữu trải nghiệm riêng | Có, là ranh giới chức năng server | Không: phụ thuộc plugin đích | Không: là hạ tầng hỗ trợ nhiều chức năng |

Một **frontend plugin không nhất thiết có backend plugin riêng**: nó có thể dùng API hiện có. Một **backend plugin không nhất thiết có frontend plugin riêng**: nó có thể chỉ cung cấp API cho các hệ thống khác. **Module** trong bảng là *backend module* của Backstage, khác với ES module thông thường của JavaScript/TypeScript.

## 4. Frontend plugin: trải nghiệm sử dụng portal

Frontend plugin tổ chức những gì người dùng nhìn thấy và thao tác: trang quản trị, dashboard, navigation, card trên trang thực thể của Software Catalog, liên kết route và các frontend utility API. Trong frontend system hiện đại của Backstage, plugin được định nghĩa bằng **createFrontendPlugin** từ **@backstage/frontend-plugin-api**; tính năng được cung cấp dưới dạng **extensions**, thường tạo qua các blueprint như **PageBlueprint**.

Ví dụ xây một trang hiển thị tình trạng dịch vụ. Giả sử dự án đã có component **ServiceHealthPage**:

~~~tsx
// plugins/service-health/src/routes.ts
import { createRouteRef } from '@backstage/frontend-plugin-api';

export const rootRouteRef = createRouteRef();
~~~

~~~tsx
// plugins/service-health/src/plugin.tsx
import {
  createFrontendPlugin,
  PageBlueprint,
} from '@backstage/frontend-plugin-api';
import { rootRouteRef } from './routes';

const healthPage = PageBlueprint.make({
  params: {
    routeRef: rootRouteRef,
    path: '/service-health',
    title: 'Service Health',
    loader: () =>
      import('./ServiceHealthPage').then(m => <m.ServiceHealthPage />),
  },
});

export const serviceHealthPlugin = createFrontendPlugin({
  pluginId: 'service-health',
  extensions: [healthPage],
  routes: { root: rootRouteRef },
  info: {
    packageJson: () => import('../package.json'),
  },
});
~~~

~~~ts
// plugins/service-health/src/index.ts
export { serviceHealthPlugin as default } from './plugin';
~~~

**Diễn giải:** **PageBlueprint** công bố một page extension tại đường dẫn mặc định **/service-health**; **routes** giúp các plugin khác tham chiếu trang mà không cần hard-code URL; **loader** tải component theo nhu cầu. Việc thêm plugin vào frontend app làm tính năng xuất hiện trong app theo cơ chế lắp ghép của frontend system. Ví dụ trên giả định đã có component và cấu hình package tương ứng.

Frontend nên tập trung vào dữ liệu trình bày, trạng thái UI, trải nghiệm tìm kiếm/lọc và gọi API đã được bảo vệ. Truy xuất dữ liệu hệ thống nội bộ bằng thông tin xác thực riêng của server, ghi database hoặc thực thi tác vụ DevOps cần được đưa về phía backend.

**Lưu ý về phiên bản:** Tài liệu/hệ thống cũ của Backstage có thể dùng **createPlugin** từ **@backstage/core-plugin-api** và khai báo route theo cách legacy. API **createFrontendPlugin** thuộc frontend system mới. Khi đọc code thực tế, nhận diện hệ frontend mà ứng dụng đang sử dụng trước khi áp dụng ví dụ.

## 5. Backend plugin: chủ thể của một năng lực phía server

Backend plugin sở hữu một miền chức năng tương đối độc lập, ví dụ Catalog quản lý entity, Scaffolder xử lý tác vụ tạo dự án, hoặc một plugin nội bộ cung cấp API tổng hợp trạng thái CI/CD. Backend plugin thường có route HTTP, logic nghiệp vụ, tích hợp bên ngoài và dữ liệu của chính nó. Plugin giao tiếp với plugin khác qua giao diện mạng thay vì gọi trực tiếp implementation nội bộ của plugin khác.

Trong backend system, plugin được tạo bằng **createBackendPlugin** từ **@backstage/backend-plugin-api**. Backend khởi tạo plugin, giải quyết các service dependency và gọi **init**:

~~~ts
// plugins/service-health-backend/src/plugin.ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const serviceHealthBackendPlugin = createBackendPlugin({
  pluginId: 'service-health',
  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
      },
      async init({ httpRouter, logger }) {
        const router = Router();
        router.get('/summary', (_request, response) => {
          // Dữ liệu mẫu; thực tế cần gọi service nghiệp vụ.
          response.json({ service: 'payments', state: 'healthy' });
        });
        httpRouter.use(router);
        logger.info('service-health backend initialized');
      },
    });
  },
});
~~~

Ví dụ đăng ký route **GET /summary** trong router của plugin. Theo cách mount HTTP mặc định của backend, endpoint của plugin thường nằm dưới **/api/service-health/summary**; cấu hình router/proxy của từng môi trường có thể thay đổi đường dẫn thực tế. Dữ liệu trả về ở đây là dữ liệu cố định để chỉ ra ranh giới trách nhiệm; trong ứng dụng thật phải kiểm tra xác thực, phân quyền và kết nối tới nguồn dữ liệu phù hợp.

Backend app lắp plugin bằng package export của plugin, ví dụ:

~~~ts
// packages/backend/src/index.ts — trích đoạn
backend.add(import('@internal/plugin-service-health-backend'));
~~~

Trong code thực tế, tên package phải khớp package được khai báo trong workspace. Nếu cần bổ sung một chức năng hoàn toàn mới với API, vòng đời và tài nguyên riêng, backend plugin thường là lựa chọn đúng. Nếu chỉ thêm một bộ xử lý vào plugin Catalog đang tồn tại, hãy cân nhắc backend module.

## 6. Backend module: mở rộng plugin đang có

Backend module là điểm tùy biến *theo hợp đồng* của một plugin. Một module khai báo **pluginId** của plugin đích và **moduleId** của mình; nó dùng **extension point** mà plugin đích công bố. Ví dụ điển hình là thêm **entity processor/provider** vào Catalog hoặc thêm **custom action** vào Scaffolder.

Điều kiện quan trọng:

1. Một backend module chỉ mở rộng **một backend plugin**; nó phải được cài trong **cùng backend instance** với plugin đích.
2. Module tương tác với plugin qua **extension point**, không import implementation riêng tư rồi sửa trực tiếp trạng thái của plugin.
3. Các module của plugin được hoàn tất bước **init trước plugin** để plugin nhận đủ phần mở rộng khi khởi tạo; không dùng extension point để đăng ký thêm sau khi **init** hoàn tất.
4. Module dùng cùng hệ service của plugin đích; không có tầng service instance chỉ dành riêng cho module.

Ví dụ một module gắn bộ xử lý metadata sở hữu vào Software Catalog. Giả sử lớp **TeamOwnershipProcessor** đã triển khai giao diện **CatalogProcessor** thích hợp:

~~~ts
// plugins/catalog-backend-module-team-ownership/src/module.ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from '@backstage/plugin-catalog-node';
import { TeamOwnershipProcessor } from './TeamOwnershipProcessor';

export const teamOwnershipModule = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'team-ownership',
  register(env) {
    env.registerInit({
      deps: {
        catalog: catalogProcessingExtensionPoint,
      },
      async init({ catalog }) {
        catalog.addProcessor(new TeamOwnershipProcessor());
      },
    });
  },
});
~~~

~~~ts
// packages/backend/src/index.ts — trích đoạn
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(
  import('@internal/plugin-catalog-backend-module-team-ownership'),
);
~~~

**Ý nghĩa:** Catalog backend vẫn sở hữu quy trình ingest và xử lý entity; module chỉ đăng ký một processor qua giao diện **catalogProcessingExtensionPoint** do Catalog công bố. Không cần nhân bản Catalog thành plugin riêng chỉ để thêm processor. Processor cần được hiện thực, kiểm thử và cấu hình phù hợp với dữ liệu thực tế; đoạn trên minh họa cách nối module vào kiến trúc.

### Extension point khác core service ở đâu?

Đây là hai cơ chế đều được tham chiếu trong **deps**, nhưng mục đích khác nhau:

| Khái niệm | Ai cung cấp? | Ai sử dụng? | Ví dụ |
| --- | --- | --- | --- |
| **Extension point** | Plugin/module muốn cho phép mở rộng | Module mở rộng đúng plugin tương ứng | **catalogProcessingExtensionPoint** để thêm Catalog processor |
| **Core service** | Backend system thông qua service factory | Nhiều backend plugin và module | **coreServices.logger**, **coreServices.database** |

Extension point biểu diễn một *chỗ cho phép bổ sung hành vi* của plugin; core service biểu diễn một *năng lực hạ tầng* được dependency injection cung cấp. Cũng cần phân biệt **backend extension point** với **frontend extension**: frontend extension gắn trang/card/điều hướng vào cấu trúc UI, trong khi backend extension point cho module đăng ký tính năng vào plugin server.

## 7. Core service: nền tảng chung do backend cấp

Backend có tập **core services** mặc định, được tham chiếu bằng đối tượng **coreServices**. Plugin/module khai báo dependency trong **deps**; backend xác định service factory phù hợp và chuyển implementation vào **init**. Nhờ đó, logic plugin dựa trên interface thay vì tự khởi tạo logger, mở kết nối database hay tự cài cơ chế khám phá plugin.

Một số service thường gặp:

| ServiceRef | Công việc tiêu biểu |
| --- | --- |
| **coreServices.logger** | Ghi log theo ngữ cảnh plugin |
| **coreServices.config** | Đọc cấu hình ứng dụng |
| **coreServices.database** | Truy cập database phù hợp với plugin |
| **coreServices.httpRouter** | Đăng ký các HTTP handler/route của plugin |
| **coreServices.discovery** | Xác định địa chỉ endpoint của backend plugin |
| **coreServices.scheduler** | Điều phối tác vụ định kỳ |
| **coreServices.auth**, **coreServices.httpAuth** | Xử lý danh tính/ủy quyền ở các giao tiếp backend phù hợp với API hiện hành |

Ví dụ kết hợp cấu hình và log:

~~~ts
import { coreServices, createBackendPlugin } from '@backstage/backend-plugin-api';

export const examplePlugin = createBackendPlugin({
  pluginId: 'example',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.config,
        logger: coreServices.logger,
      },
      async init({ config, logger }) {
        const environment = config.getOptionalString('example.environment') ?? 'dev';
        logger.info('Starting example plugin', { environment });
      },
    });
  },
});
~~~

Ví dụ trên **không tự tạo** logger hay config service. Backend inject implementation; app có thể thay implementation của service qua service factory nếu cần. Nếu muốn cung cấp service tùy chỉnh, cần định nghĩa **ServiceRef** và đăng ký factory; việc bổ sung một service không tự tạo ra API sản phẩm hay trang giao diện.

### Plugin scope và root scope

Service trong backend system có hai loại scope:

- **Plugin scope** (mặc định): instance/ngữ cảnh phục vụ từng plugin, phù hợp với logger có plugin ID, database hoặc cấu hình tách biệt theo plugin. Các module dùng dịch vụ trong ngữ cảnh plugin mà chúng mở rộng.
- **Root scope**: implementation được chia sẻ trong toàn backend instance, phù hợp với chức năng gốc dùng chung. Root service có thể chỉ phụ thuộc các root service khác. Ví dụ **rootLogger** cung cấp logger gốc, còn **logger** bổ sung ngữ cảnh plugin.

Không nên hiểu rằng tất cả plugin dùng chung một instance kết nối nghiệp vụ hay một namespace dữ liệu chỉ vì chúng cùng dùng **coreServices.database**. Service factory và plugin scope xác lập ngữ cảnh sử dụng; thiết kế lưu trữ, cô lập dữ liệu và quyền truy cập vẫn cần được cấu hình ở tầng tương ứng.

## 8. Ví dụ xuyên suốt: cổng tự phục vụ DEVOPS_BACKSTAGE

Giả sử một tổ chức muốn trang **Thông tin dịch vụ** có tên nhóm sở hữu, tài liệu, nút tạo service và trạng thái deployment.

~~~mermaid
sequenceDiagram
  actor User as Developer
  participant FE as Frontend plugin / trang thực thể
  participant CB as Catalog backend plugin
  participant CM as Catalog backend module
  participant SH as Service-health backend plugin
  participant CS as Core services
  User->>FE: Mở dịch vụ payments
  FE->>CB: Yêu cầu metadata entity
  Note over CM,CB: Module đã đăng ký processor ở lúc khởi tạo
  CB->>CS: Dùng database, config, logger...
  CB-->>FE: owner, links, techdocs...
  FE->>SH: Yêu cầu deployment health
  SH->>CS: Dùng auth/discovery/logger theo nhu cầu
  SH-->>FE: Trạng thái tổng hợp
  FE-->>User: Hiển thị Catalog + Health + link Templates/TechDocs
~~~

Ánh xạ trách nhiệm:

| Yêu cầu | Thành phần phù hợp | Giải thích |
| --- | --- | --- |
| Thêm một thẻ hiển thị nhóm sở hữu lên trang Catalog | Frontend plugin/extension | Đây là cách hiển thị metadata đã có |
| Lưu, xử lý và cung cấp entity của Software Catalog | Catalog backend plugin | Đây là năng lực server cốt lõi của Catalog |
| Chuẩn hóa hoặc bổ sung metadata entity khi ingest | Catalog backend module | Mở rộng pipeline của Catalog qua extension point |
| Tạo custom action cấp repository trong Software Templates | Scaffolder backend module | Đăng ký hành động vào Scaffolder đang chạy |
| Xây API tổng hợp trạng thái CI/CD và deployment độc lập | Backend plugin nội bộ | Có domain, API và tích hợp server riêng |
| Ghi log, lấy cấu hình, đặt lịch đồng bộ | Core services | Năng lực kỹ thuật dùng chung được inject |
| Hiển thị tài liệu trong TechDocs | Frontend TechDocs + backend TechDocs phù hợp | Frontend đọc/hiển thị, backend phục vụ luồng dữ liệu liên quan |

Khi thiết kế luồng này, metadata sở hữu thường được khai báo từ nguồn Catalog, chẳng hạn trường **spec.owner** trong **catalog-info.yaml** của entity thích hợp. Frontend sử dụng dữ liệu đã được Catalog backend xử lý. Thêm module để xử lý metadata chỉ cần thiết khi yêu cầu thực sự vượt quá các tính năng/cấu hình sẵn có.

## 9. Cách chọn thành phần khi nhận yêu cầu

Đặt các câu hỏi theo thứ tự:

1. **Chỉ đổi cách hiển thị hoặc tương tác trên portal?** Hãy xem frontend plugin, frontend extension và cấu hình app.
2. **Cần chức năng server riêng, API riêng, dữ liệu hoặc tích hợp riêng?** Hãy xem backend plugin.
3. **Cần chèn một khả năng vào plugin đã có extension point?** Hãy dùng backend module gắn với plugin đó, ví dụ Catalog hoặc Scaffolder.
4. **Nhiều plugin cần một tiện ích kỹ thuật dùng chung, có interface rõ?** Hãy dùng core service có sẵn hoặc cân nhắc custom service với ServiceRef/factory.
5. **Tính năng có thể đạt bằng cấu hình, extension hay module hiện hữu?** Ưu tiên cơ chế sẵn có trước khi tạo một hệ chức năng mới.

Ví dụ đối chiếu: “Thêm một nút **Restart deployment** trên entity page” là việc của frontend extension ở lớp UI; hành động restart được thực thi qua backend API có kiểm soát quyền và tích hợp Kubernetes/CD; nếu hành động này được thiết kế thành bước reusable trong Software Templates, phần mở rộng phù hợp có thể là **Scaffolder backend module**. Một tính năng người dùng thấy duy nhất có thể cần nhiều thành phần, mỗi thành phần giữ đúng ranh giới.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Plugin là tất cả phần frontend và backend trong cùng một package.” | Frontend plugin và backend plugin là các đơn vị riêng; chúng có thể dùng cùng plugin ID nhưng nằm trong package khác nhau. |
| “Backend module là một backend plugin nhỏ.” | Module gắn với **một plugin đích** và mở rộng qua extension point; không sở hữu domain server độc lập như plugin. |
| “Core service có thể chứa mọi logic dùng chung.” | Core service dành cho khả năng hạ tầng; nghiệp vụ có ranh giới riêng nên nằm trong plugin/API hoặc thư viện được thiết kế phù hợp. |
| “Dùng coreServices là gọi trực tiếp một singleton toàn cục.” | Service được resolve qua ServiceRef/factory; plugin scope khác root scope. |
| “Frontend extension và backend extension point là một.” | Frontend extension lắp chức năng UI; backend extension point mở điểm đăng ký cho module phía server. |
| “Các backend plugin cùng tiến trình thì có thể tùy ý import service nội bộ của nhau.” | Ranh giới plugin vẫn cần giữ độc lập; giao tiếp liên plugin qua network/API và hợp đồng công khai. |
| “Có module thì có thể thay đổi extension point bất kỳ lúc nào.” | Việc đăng ký qua extension point diễn ra trong giai đoạn khởi tạo, trước khi plugin đích init hoàn tất. |

## 11. Bài tập áp dụng

**Bối cảnh:** Team Platform muốn bổ sung một trang “Engineering Scorecard” vào portal. Trang phải hiển thị thông tin ownership trong Catalog, kết quả pipeline từ CI và nút tạo repository thông qua Software Templates. Team cũng muốn Catalog tự động gắn nhãn ownership từ nguồn dữ liệu nội bộ khi xử lý entity.

**Hãy thiết kế:**

1. Thành phần chịu trách nhiệm tạo trang Scorecard và gọi các API.
2. Thành phần cung cấp endpoint tổng hợp tình trạng CI nếu API hiện hữu chưa đáp ứng.
3. Thành phần bổ sung quy tắc xử lý ownership cho Catalog.
4. Thành phần cho phép Scaffolder chạy một custom action trong template.
5. Các core services phía backend sẽ cần sử dụng và lý do.

**Gợi ý lời giải:** (1) frontend plugin hoặc extension của app; (2) backend plugin cho tích hợp CI; (3) Catalog backend module dùng processing extension point; (4) Scaffolder backend module dùng actions extension point; (5) logger/config cho quan sát và cấu hình, discovery/auth cho gọi API phù hợp, database/scheduler khi cần lưu trữ hoặc đồng bộ định kỳ. Mọi thao tác sửa hạ tầng cần kiểm tra danh tính và quyền ở phía server.

## 12. Ghi nhớ

- **Frontend plugin = người dùng nhìn và tương tác với gì.**
- **Backend plugin = năng lực server nào sở hữu API và nghiệp vụ.**
- **Backend module = cài thêm hành vi cho plugin backend hiện có bằng extension point.**
- **Core service = hạ tầng chung mà backend cung cấp qua ServiceRef và dependency injection.**

Bốn thành phần phối hợp để portal có thể phát triển dần: Software Catalog giữ metadata và quyền sở hữu, Software Templates tự động hóa thao tác, TechDocs công bố tài liệu, còn các plugin/extension nội bộ mang công cụ DevOps vào một trải nghiệm tự phục vụ thống nhất.

## Tài liệu tham khảo

- [Backstage — Architecture overview](https://backstage.io/docs/overview/architecture-overview/)
- [Backstage — Frontend plugins](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Backstage — Building frontend plugins](https://backstage.io/docs/frontend-system/building-plugins/)
- [Backstage — Backend plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backstage — Backend plugin modules](https://backstage.io/docs/backend-system/architecture/modules/)
- [Backstage — Backend extension points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage — Backend services](https://backstage.io/docs/backend-system/architecture/services/)
