# Phân biệt hệ thống frontend hoặc backend hiện hành với kiến trúc cũ trong Backstage

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **frontend** và **backend** trong Backstage đảm nhiệm những trách nhiệm khác nhau, đồng thời mỗi phía có cách tổ chức **legacy** và **new system**.
- Nhận diện một ứng dụng Backstage đang dùng kiểu kiến trúc nào qua tệp khởi tạo, package và cách đăng ký plugin.
- So sánh cơ chế cấu hình giao diện, trang, API và extension của **new frontend system** với cách ghép React component và route trong frontend cũ.
- So sánh cơ chế plugin, module, service và dependency injection của **new backend system** với cách tự lắp Express router và truyền môi trường trong backend cũ.
- Lựa chọn lộ trình cập nhật phù hợp khi phát triển portal kết hợp **Software Catalog**, metadata sở hữu, **Software Templates**, **TechDocs**, plugin DevOps và quản lý danh tính.

## 1. Vì sao phải phân biệt hai thế hệ kiến trúc?

Backstage là nền tảng xây dựng *internal developer portal*: ứng dụng cho phép lập trình viên tìm dịch vụ, xem quyền sở hữu, truy cập tài liệu, tạo dự án theo mẫu và tiếp cận công cụ DevOps trong một trải nghiệm thống nhất. Trong module `DEVOPS_BACKSTAGE`, chúng ta quan tâm cả việc **sử dụng tính năng có sẵn** lẫn **phát triển và tích hợp plugin** vào portal an toàn.

Khi đọc hướng dẫn, ví dụ mã nguồn hoặc một repository Backstage đang vận hành, bạn có thể gặp hai cách tổ chức:

1. **Kiến trúc cũ (legacy):** ứng dụng tự ghép nhiều thành phần theo cách tường minh. Frontend tự khai báo phần lớn route, layout và API provider trong React app; backend tự tạo môi trường cho plugin và gắn các router vào Express.
2. **Hệ thống mới (new frontend system / new backend system):** các plugin và module công bố khả năng của mình thông qua giao diện mở rộng của framework. Ứng dụng lắp ghép chúng theo cơ chế đăng ký feature, extension, service và dependency injection.

Hai tên gọi này mô tả **cách tổ chức và API kiến trúc**, không phải chỉ “giao diện cũ/trông mới” hay “phiên bản thư viện cũ/mới”. Một ứng dụng có thể đã chuyển backend sang hệ thống mới nhưng vẫn dùng frontend legacy, hoặc ngược lại trong một giai đoạn nâng cấp.

> **Quy tắc nhận diện:** hãy đọc *cách ứng dụng khởi tạo và đăng ký plugin*. Tên một plugin như Catalog, Scaffolder hay TechDocs không đủ để kết luận nó đang chạy theo kiến trúc nào.

## 2. Hai trục độc lập: frontend, backend và ranh giới giữa chúng

**Frontend** là ứng dụng web hiển thị trang catalog, biểu mẫu template, tài liệu, điều hướng và kết quả tích hợp. Nó thường là ứng dụng React, truy cập các API qua HTTP.

**Backend** cung cấp các endpoint, xử lý nghiệp vụ và tích hợp với dịch vụ như Git provider, hệ thống CI/CD, cơ sở dữ liệu, nguồn catalog hoặc hệ thống xuất bản tài liệu. Nó cũng giải quyết các vấn đề hạ tầng như logging, xác thực, phân quyền, cấu hình và vòng đời khởi chạy.

```mermaid
flowchart TB
    Person[Người dùng portal] --> UI[Frontend Backstage]
    UI -->|HTTP / API| BE[Backend Backstage]
    UI -->|Điều hướng theo quyền| Links[Liên kết tới công cụ DevOps]
    BE --> CatalogDB[(Nguồn metadata / database)]
    BE --> Git[Git / SCM]
    BE --> CICD[CI/CD, triển khai]
    BE --> Docs[TechDocs / object storage]
    BE --> IAM[Danh tính và chính sách]
    BE --> Obs[Quan sát / monitoring]
```

Sơ đồ cho thấy các vai trò điển hình; từng tích hợp có thể nằm ở frontend, backend hoặc được cung cấp qua một dịch vụ riêng, tùy thiết kế. **Frontend mới không đồng nghĩa với backend mới**: hai hướng chuyển đổi có API và tác động khác nhau.

| Câu hỏi | Trục frontend | Trục backend |
| --- | --- | --- |
| Người dùng thấy gì? | Trang, navigation, component, biểu mẫu, thẻ thông tin | Dữ liệu và kết quả nghiệp vụ trả về cho giao diện |
| Khả năng mở rộng là gì? | Frontend plugin, frontend module, extension, extension blueprint | Backend plugin, backend module, extension point, service |
| Cách lắp ghép legacy | Route, React component, API và layout cấu hình trong app | Tự tạo router, khởi tạo plugin, gắn Express middleware |
| Cách lắp ghép mới | Đăng ký feature và extension để ứng dụng tổng hợp | Đăng ký backend feature, inject service và chạy lifecycle |
| Bảo mật quan trọng ở đâu? | Đăng nhập, hiển thị dữ liệu theo quyền, kiểm soát hành động UI | Xác minh danh tính, kiểm tra quyền tại API và bảo vệ thông tin bí mật |

Đừng dùng việc ẩn một nút ở frontend làm biện pháp phân quyền duy nhất. Các API và thao tác nguy hiểm phải được bảo vệ tại backend hoặc hệ thống đích.

## 3. Nhận diện nhanh trong một repository Backstage

Ở một repository tự quản lý theo cấu trúc phổ biến, điểm bắt đầu thường nằm tại `packages/app` và `packages/backend`. Đây là quy ước thường gặp, không phải đường dẫn cố định cho mọi tổ chức.

| Dấu hiệu | Legacy frontend | New frontend system |
| --- | --- | --- |
| Khởi tạo app | Thường dùng `createApp` từ `@backstage/app-defaults` | Thường dùng `createApp` từ `@backstage/frontend-defaults` |
| Cấu hình trang | `<FlatRoutes>`, `<Route>`, thành phần page ghép trong app | Trang được công bố qua extension, ví dụ dùng Page blueprint |
| Đăng ký API | `ApiRegistry` / `apis` và cấu hình app kiểu cũ | API được đưa vào hệ thống extension/feature hoặc cơ chế cấu hình phù hợp |
| Plugin UI | `createPlugin`, `createRoutableExtension` trong các plugin legacy | `createFrontendPlugin`, `createFrontendModule`, extension và blueprint |
| Cách bổ sung trang | Sửa route/layout trong app | Thêm, cấu hình, thay thế extension qua feature/app config theo khả năng từng phiên bản |

| Dấu hiệu | Legacy backend | New backend system |
| --- | --- | --- |
| Entry point | Tự tạo Express app/router, gọi `createRouter(...)` cho từng plugin | `createBackend()`, `backend.add(...)`, `backend.start()` |
| Plugin backend | Hàm khởi tạo, môi trường plugin do ứng dụng tự truyền | `createBackendPlugin(...)` và `registerInit(...)` |
| Mở rộng plugin | Thường sửa code khởi tạo plugin hoặc truyền option | `createBackendModule(...)`, đăng ký qua extension point |
| Dependency | Truyền `PluginEnvironment` hoặc tham số thủ công | Khai báo `deps` tới `coreServices` / service reference |
| Package đặc trưng | `@backstage/backend-common` trong nhiều dự án cũ | `@backstage/backend-defaults`, `@backstage/backend-plugin-api` |

**Đọc điểm vào ứng dụng trước.** Một repository có thể đồng thời chứa API legacy và mới vì đang chuyển đổi, do dependency hoặc vì một plugin sử dụng lớp tương thích. Việc có mặt một package trong lockfile **không chứng minh** cả ứng dụng đang dùng kiến trúc đó.

Có thể tìm các dấu hiệu bằng lệnh tra cứu đọc mã nguồn:

```bash
# Chạy tại thư mục repository (ví dụ khi có ripgrep)
rg -n "createBackend\(|backend\.add\(|createBackendPlugin\(" packages/backend
rg -n "FlatRoutes|createFrontendPlugin|frontend-defaults|createApp\(" packages/app plugins
```

Kết quả tìm kiếm chỉ là tín hiệu ban đầu. Tiếp tục xem **import**, nơi hàm được gọi và đối tượng nào thực sự được khởi chạy.

## 4. Frontend legacy: ứng dụng tự ghép phần lớn trang và điều hướng

Ở frontend legacy, ứng dụng Backstage thường định nghĩa một cây thành phần React và các route. Trang Catalog, Scaffolder, TechDocs hoặc trang plugin tự phát triển được thêm vào cây này theo cách tương đối trực tiếp.

Ví dụ **minh họa rút gọn**, thể hiện mô hình ghép route; đây không phải tệp `App.tsx` hoàn chỉnh để chạy độc lập:

```tsx
// Dạng frontend legacy: các route được lắp ghép trong ứng dụng
import { createApp } from '@backstage/app-defaults';
import { FlatRoutes } from '@backstage/core-app-api';
import { Route } from 'react-router-dom';
import { CatalogIndexPage } from '@backstage/plugin-catalog';
import { ScaffolderPage } from '@backstage/plugin-scaffolder';

const app = createApp();

const routes = (
  <FlatRoutes>
    <Route path="/catalog" element={<CatalogIndexPage />} />
    <Route path="/create" element={<ScaffolderPage />} />
  </FlatRoutes>
);

// Trong app thực tế, routes được bọc trong AppRouter/Root/layout
// cùng các provider và thành phần shell cần thiết.
```

Ở những app kiểu cũ, việc bổ sung một trang thường đi qua các công việc:

1. Import component hoặc extension do plugin cung cấp.
2. Thêm `<Route>` tại nơi định nghĩa các đường dẫn.
3. Nếu cần, bổ sung mục menu vào sidebar hoặc điều chỉnh layout.
4. Cấu hình API client, route binding, quyền hiển thị và các provider liên quan.

Cách này dễ đọc khi ứng dụng nhỏ: bạn mở `App.tsx` và thấy nhiều route được khai báo cùng một nơi. Tuy nhiên, khi portal có nhiều plugin và nhóm phụ trách, ứng dụng trung tâm có thể phải thay đổi mỗi khi một plugin bổ sung trang, navigation hay API. Điều đó làm tăng số điểm ghép nối, khiến khả năng tái sử dụng và nâng cấp độc lập trở nên khó khăn hơn.

**Legacy không đồng nghĩa với vô dụng.** Một portal đã hoạt động ổn định với frontend legacy vẫn có thể đáp ứng các hành trình Catalog, Templates và TechDocs. Lý do chuyển đổi cần gắn với khả năng mở rộng, bảo trì, tương thích plugin và lộ trình công nghệ thực tế.

## 5. New frontend system: plugin công bố extension để app tổng hợp

New frontend system chuyển trọng tâm từ “ứng dụng tự ghép từng React route” sang “plugin/module **công bố các extension**; ứng dụng tổng hợp và cấu hình chúng”.

Các khái niệm chính:

| Khái niệm | Trách nhiệm |
| --- | --- |
| **Frontend app** | Tập hợp các feature, khởi tạo runtime frontend và tạo giao diện gốc |
| **Frontend plugin** | Đơn vị đóng gói một nhóm khả năng của plugin, có định danh plugin và các extension |
| **Frontend module** | Bổ sung khả năng, extension hoặc cấu hình liên quan tới một plugin mà không cần sửa trực tiếp nội bộ plugin đó |
| **Extension** | Một nút có danh tính, dữ liệu đầu ra và các điểm nhận đầu vào trong đồ thị giao diện |
| **Extension blueprint** | Cách tạo extension theo mẫu có sẵn cho những trường hợp phổ biến như trang, navigation hay API |
| **Extension input / data** | Hợp đồng cho biết một extension nhận dữ liệu gì và công bố gì để runtime kết nối |

Hình dung luồng cấu thành một trang:

```mermaid
flowchart TD
    App[Frontend app] --> Features[Frontend plugin / module]
    Features --> Graph[Đồ thị extension]
    Graph --> Pages[Page extensions]
    Graph --> Nav[Navigation extensions]
    Graph --> API[API extensions]
    Pages --> Render[React UI hiển thị]
    Nav --> Render
    API --> Render
```

Trong ứng dụng sử dụng hệ thống mới, điểm vào thường có dạng:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import { catalogPlugin } from '@backstage/plugin-catalog/alpha';

const app = createApp({
  features: [catalogPlugin],
});

export default app.createRoot();
```

Đây là **ví dụ tối giản theo mẫu API** để thấy cách lắp feature; việc import một plugin cụ thể, cơ chế tự khám phá feature và cấu hình mặc định có thể khác giữa các phiên bản Backstage. Một portal dùng thực tế còn cần những feature cho ứng dụng nền, đăng nhập, điều hướng, lỗi và các trang khác theo cấu hình của nó.

### 5.1. Vì sao extension khác với React component thông thường?

Một React component là phần tử giao diện có thể render. Một *extension* còn mô tả **cách phần tử hoặc khả năng đó tham gia vào ứng dụng Backstage**: định danh, vị trí lắp ghép, dữ liệu cung cấp, tham số cấu hình và kết nối với extension khác.

Chẳng hạn, trang thông tin Catalog có thể cần đóng góp:

- Một trang được truy cập theo route dành cho Catalog.
- Mục điều hướng đến trang đó.
- Các card hoặc nội dung hiển thị bổ sung tại những vị trí mở rộng được hỗ trợ.
- API frontend để lấy thông tin liên quan từ backend.

Thay vì chỉnh thủ công nhiều chỗ trong `App.tsx`, một plugin hoặc module có thể công bố các khả năng này cho runtime. Cơ chế cụ thể cần dựa trên những *extension point* và *blueprint* mà phiên bản plugin đang dùng hỗ trợ.

### 5.2. Plugin, module và cấu hình không đồng nghĩa với nhau

- **Frontend plugin** là đơn vị tính năng có danh tính; thường gắn với một lĩnh vực như Catalog hoặc Search.
- **Frontend module** thêm khả năng cho plugin hoặc ứng dụng theo giao diện công bố; không nhất thiết trở thành một trang độc lập.
- **Extension** là một phần cụ thể trong đồ thị giao diện; một plugin có thể khai báo nhiều extension.
- **Cấu hình ứng dụng** chọn, bật/tắt hoặc thay đổi tham số của extension theo khả năng hỗ trợ, nhưng không thể thay thế mọi loại thay đổi mã tùy ý.

Điểm đáng chú ý: **frontend module và backend module là hai cơ chế khác nhau**, dù cùng mang từ “module”. Không thể lấy `createFrontendModule` và dùng thay `createBackendModule`.

### 5.3. Khi nào new frontend phát huy giá trị?

New frontend đặc biệt hữu ích khi portal có nhiều nhóm cùng phát triển plugin, cần đóng gói khả năng mở rộng rõ ràng hoặc muốn cấu hình, thay thế một số thành phần mà không sửa nhiều mã nguồn app trung tâm. Tuy nhiên, cần kiểm tra mức hỗ trợ thực tế của từng plugin: có plugin đã xuất bản entrypoint theo hệ thống mới; có plugin còn dựa vào API legacy hoặc lớp tương thích.

Không nên suy ra rằng cứ import được plugin React cũ thì nó tự trở thành một frontend plugin mới đầy đủ chức năng.

## 6. Backend legacy: ứng dụng tự khởi tạo và lắp các router

Ở backend legacy, ứng dụng thường chịu trách nhiệm tạo đối tượng môi trường cho từng plugin và lắp các router vào một Express API router. Phần khởi tạo plugin có thể nhận logger, database, config, discovery, token manager hoặc các dependency đã được dựng sẵn.

Mô hình minh họa bằng **mã giả gần với cấu trúc legacy**:

```ts
// Mã giả: minh họa cách backend legacy tự ghép plugin router.
const catalogEnv = createEnv('catalog');
const scaffolderEnv = createEnv('scaffolder');

const apiRouter = Router();
apiRouter.use('/catalog', await createCatalogRouter(catalogEnv));
apiRouter.use('/scaffolder', await createScaffolderRouter(scaffolderEnv));

app.use('/api', apiRouter);
```

Tên hàm `createCatalogRouter` và `createScaffolderRouter` trong đoạn trên chỉ là tên **minh họa**, không phải lời khẳng định về export của một package Backstage cụ thể. Dự án thực tế có thể sử dụng `createRouter` hoặc adapter có tên khác, tùy plugin và phiên bản.

Cách này mang lại quyền kiểm soát khá trực tiếp ở entrypoint backend, nhưng có các chi phí khi mở rộng:

- App trung tâm phải biết cách khởi tạo và nối nhiều plugin.
- Cần tự tạo và truyền môi trường, hoặc lặp cấu hình hạ tầng.
- Những điểm mở rộng của plugin có thể phụ thuộc vào hàm tạo hay thay đổi mã nguồn khởi tạo.
- Thứ tự khởi tạo và vòng đời dependency dễ bị gắn chặt vào code của app.

Những backend legacy vẫn có thể vận hành ổn định. Sự khác biệt cần chú ý là **cơ chế tích hợp và quản lý dependency**, không phải API nghiệp vụ Catalog hay TechDocs bỗng có nghĩa khác hoàn toàn.

## 7. New backend system: backend feature, service và dependency injection

New backend system đưa việc lắp plugin về giao diện của framework. Entry point thường ngắn hơn và khai báo các backend feature cần sử dụng:

```ts
// Ví dụ khung khởi tạo new backend system
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-techdocs-backend'));

backend.start();
```

Đoạn ví dụ minh họa **cách đăng ký backend feature**. Trong ứng dụng thực, cần đáp ứng yêu cầu dependency, cấu hình, dịch vụ hạ tầng, tích hợp plugin và điều kiện runtime theo bộ phiên bản được sử dụng. Việc thêm package không tự động cấu hình xong tích hợp Git, storage, TechDocs hoặc quyền truy cập.

### 7.1. Backend plugin là đơn vị tính năng được framework khởi tạo

Plugin mới thường khai báo định danh và bước khởi tạo qua `createBackendPlugin`. Những dịch vụ framework cần thiết được chỉ định trong `deps`.

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const examplePlugin = createBackendPlugin({
  pluginId: 'example',
  register(reg) {
    reg.registerInit({
      deps: {
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
      },
      async init({ logger, httpRouter }) {
        httpRouter.use('/health', (_req, res) => {
          res.json({ status: 'ok' });
        });
        logger.info('Example plugin initialized');
      },
    });
  },
});
```

Ý nghĩa của ví dụ:

1. `pluginId: 'example'` xác định phạm vi plugin.
2. `registerInit` mô tả bước khởi tạo cần runtime gọi.
3. `deps` yêu cầu `logger` và `httpRouter` thông qua service reference do framework cung cấp.
4. `init` được gọi khi các dependency thích hợp đã sẵn sàng; plugin đăng ký endpoint với router thuộc phạm vi của mình.

Đây là ví dụ tập trung vào hình thức API mới, **không phải endpoint health hoàn chỉnh cho production**. Endpoint thực tế cần chính sách truy cập, hành vi lỗi, quan sát, kiểm thử và phương án health check phù hợp. Ngoài ra, không nên nhầm endpoint minh họa này với cơ chế health của toàn bộ backend.

### 7.2. Backend service giải quyết nhu cầu hạ tầng chung

Thay vì từng plugin tự tạo một logger hoặc kết nối database, framework cung cấp các **service** và cơ chế thay thế cài đặt khi cần.

Một số vai trò điển hình:

| Service / nhóm dịch vụ | Trách nhiệm |
| --- | --- |
| `coreServices.logger` | Ghi log có ngữ cảnh phục vụ vận hành và phân tích lỗi |
| `coreServices.config` | Truy cập cấu hình ứng dụng được quản lý |
| `coreServices.database` | Hỗ trợ truy cập database theo phạm vi và quy tắc của framework |
| `coreServices.httpRouter` | Đăng ký route HTTP cho plugin |
| Discovery | Xác định địa chỉ endpoint của những plugin/service khác |
| Authentication / authorization integration | Xác thực caller, kiểm soát hành động, phối hợp với chính sách và identity |
| Scheduler / cache / lifecycle | Công việc định kỳ, lưu đệm và quản lý vòng đời |

Tên service reference và hợp đồng có thể phát triển theo phiên bản Backstage. Điều cần ghi nhớ là plugin **khai báo phụ thuộc vào hợp đồng service**, còn backend runtime quyết định cài đặt và cung cấp dependency phù hợp. Không tự động cấp quyền quản trị chỉ vì plugin đã inject được một service.

### 7.3. Backend module bổ sung khả năng vào backend plugin

Một backend plugin có thể công bố **extension point** để các module khác đăng ký nguồn dữ liệu, processor, action, endpoint hoặc logic tích hợp. Backend module dùng `createBackendModule` và khai báo **`pluginId` của plugin mà nó mở rộng** cùng `moduleId` của chính mình.

Ví dụ: một đơn vị trong tổ chức muốn bổ sung nguồn entity vào Software Catalog. Thay vì fork Catalog backend, nhóm có thể phát triển một module đăng ký **entity provider** thông qua extension point của Catalog khi giao diện và phiên bản có hỗ trợ.

```mermaid
flowchart LR
    Entry[backend.add(...)] --> Catalog[Catalog backend plugin]
    Entry --> Module[Custom Catalog backend module]
    Module --> EP[Catalog extension point]
    EP --> Catalog
    Module --> Provider[Entity provider]
    Provider --> Source[Nguồn metadata dịch vụ]
```

Sơ đồ mô tả quan hệ khái niệm. Module phải dùng đúng extension point được package plugin công bố; không phải module nào cũng có quyền thay đổi mọi thành phần nội bộ của plugin khác.

### 7.4. Plugin, module, service và extension point khác nhau thế nào?

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Backend plugin** | Tính năng backend độc lập nào được chạy? | Catalog backend, Scaffolder backend, TechDocs backend |
| **Backend module** | Phần tích hợp nào bổ sung cho một plugin? | Module tích hợp một nguồn entity hoặc action |
| **Backend service** | Plugin cần khả năng hạ tầng nào để chạy? | Logger, config, database, HTTP router |
| **Extension point** | Plugin cho phép module bổ sung điều gì? | Đăng ký nguồn entity hoặc processor ở nơi được hỗ trợ |
| **Backend feature** | Đơn vị nào được đăng ký vào backend runtime? | Plugin/module hoặc tập feature mà `backend.add` chấp nhận |

Điểm khác biệt quan trọng: **service là dependency do framework cung cấp**, còn **extension point là hợp đồng mà một plugin mở cho module đóng góp**. Chúng phục vụ hai mục đích khác nhau.

## 8. So sánh song song toàn bộ cách lắp ghép

```mermaid
flowchart TB
    subgraph Legacy["Kiến trúc legacy"]
      LA[App.tsx] --> LR[React routes và layout]
      LA --> LAPI[API/provider setup]
      LB[Backend entrypoint] --> LEnv[Plugin environments]
      LEnv --> LRouter[Plugin routers]
    end
    subgraph New["New systems"]
      NA[Frontend createApp] --> NF[Frontend features]
      NF --> NE[Extensions / blueprints]
      NB[Backend createBackend] --> BF[Backend plugins / modules]
      BF --> DI[Service injection]
      BF --> XP[Extension points]
    end
```

| Khía cạnh | Cách cũ | Hệ thống mới | Tác động thực tế |
| --- | --- | --- | --- |
| Tích hợp frontend | App tự ghép route và component | Plugin/module công bố extension | Giảm nhu cầu sửa app trung tâm khi khả năng mở rộng được hỗ trợ |
| Đăng ký backend | App tự khởi tạo router | `backend.add` với backend feature | Entry point tập trung hơn vào chọn feature |
| Dependency backend | Truyền qua env/tham số | Khai báo service reference | Dễ thay thế và kiểm thử dependency có hợp đồng rõ ràng |
| Mở rộng Catalog | Thường sửa chỗ khởi tạo hoặc truyền option | Module dùng extension point tương ứng | Có ranh giới tích hợp ổn định hơn khi API hỗ trợ |
| Cấu hình portal | Có nhiều cấu hình nằm trực tiếp trong code app | Nhiều lựa chọn được mô hình hóa qua feature/extension và config | Có thể tùy biến theo cơ chế công bố của plugin |
| Trách nhiệm vận hành | Chủ yếu do nhóm dựng app tự ghép | Vẫn cần nhóm vận hành, nay có thêm hợp đồng feature/service | Không loại bỏ nhu cầu bảo trì, bảo mật, kiểm thử |

Không nên kết luận mọi feature cũ đều có một đối ứng mới với cùng tên và cùng hành vi. Nhiều API đã được tái thiết kế; plugin và phụ thuộc được phát hành độc lập. **Hãy đọc hướng dẫn migration cho đúng phiên bản thư viện** trước khi chuyển một component hoặc router.

## 9. Áp dụng vào Catalog, Templates, TechDocs và plugin DevOps

Việc đổi kiến trúc là thay đổi cách **lắp ghép và mở rộng**, trong khi mục tiêu người dùng vẫn là trải nghiệm tự phục vụ có dữ liệu đáng tin cậy.

### 9.1. Software Catalog và metadata sở hữu

Về nghiệp vụ, người dùng vẫn cần trang Catalog, tìm entity theo tên, tra cứu `spec.owner`, quan hệ với System, API và Resource. Khác biệt nằm ở nơi đăng ký và mở rộng:

- **Frontend legacy:** thêm trang catalog vào route React, bổ sung tab/card bằng các API và điểm mở rộng kiểu cũ.
- **New frontend:** đưa frontend feature của Catalog vào app; trang, navigation và nội dung có thể được cấu hình qua extension nếu phiên bản hỗ trợ.
- **Backend legacy:** khởi tạo Catalog router và khai báo nguồn/processor trong logic backend theo API cũ.
- **New backend:** đăng ký Catalog backend plugin; dùng module và extension point phù hợp để bổ sung entity provider, processor hoặc nguồn metadata.

`spec.owner` là **metadata quan hệ sở hữu**, không phải bằng chứng người dùng có quyền đọc hoặc sửa dịch vụ. Việc quản lý User/Group và các quy tắc phân quyền phải được xem xét ở cả hai thế hệ kiến trúc.

### 9.2. Software Templates và Scaffolder

Trải nghiệm tạo dự án vẫn gồm lựa chọn template, điền tham số, chạy các bước dựng dự án và theo dõi kết quả. Các thành phần liên quan có thể nằm ở cả frontend và backend:

- Giao diện Scaffolder đưa người dùng qua biểu mẫu tạo dự án.
- Backend thực thi các action và workflow theo cấu hình, kiểm soát điều kiện và quyền thao tác.
- Ở backend mới, những khả năng mở rộng như custom action có thể được cung cấp qua backend module và extension point thích hợp.

Điểm cần kiểm tra khi nâng cấp không chỉ là trang biểu mẫu còn hiển thị hay không, mà còn là **custom action, schema, quyền thực thi, tích hợp SCM và cách lưu thông tin nhạy cảm** có tiếp tục hoạt động đúng không.

### 9.3. TechDocs

TechDocs có phần frontend để đọc tài liệu và phần backend/phương thức xây dựng, phân phối nội dung. Khi chuyển kiến trúc cần rà soát:

- Cách trang TechDocs và liên kết từ entity được đưa vào frontend.
- Cách TechDocs backend được đăng ký.
- Quy trình xây dựng, lưu trữ và phân phối tài liệu hiện hữu.
- Quyền truy cập nội dung tài liệu, nhất là tài liệu nội bộ có dữ liệu nhạy cảm.

Thay đổi cách đăng ký plugin không đồng nghĩa tự động chuyển được toàn bộ cấu hình generator, publisher hoặc storage.

### 9.4. Plugin DevOps tự phát triển

Giả sử nhóm nền tảng xây trang “Trạng thái triển khai” kết hợp thông tin từ CI/CD:

1. Phía frontend cần extension/trang hiển thị trạng thái và điều hướng đến công cụ phù hợp.
2. Phía backend cần đường gọi API an toàn, xử lý thông tin xác thực tới CI/CD, lỗi, timeout và giới hạn truy cập.
3. Trong hệ thống mới, UI có thể được đóng gói thành frontend plugin/module; API backend có thể là backend plugin cùng các service.
4. Nếu hỗ trợ một plugin cũ, phải xác định cơ chế tương thích trước khi cố đưa component hoặc router vào runtime mới.

Không đưa token CI/CD vào bundle trình duyệt. Việc chuyển sang kiến trúc mới không tự giải quyết xác thực, phân quyền hoặc an toàn khi gọi hệ thống đích.

## 10. Những tổ hợp kiến trúc có thể gặp khi nâng cấp

Frontend và backend có ranh giới giao tiếp qua API nên có thể được **đánh giá và chuyển đổi theo từng phía**. Tuy nhiên, từng tổ hợp vẫn phải kiểm chứng giao thức, khả năng tương thích plugin, authentication và yêu cầu phiên bản.

| Frontend | Backend | Cách hiểu |
| --- | --- | --- |
| Legacy | Legacy | Ứng dụng ghép React routes và backend routers theo các mẫu cũ |
| Legacy | New | Backend đã dùng `createBackend` nhưng giao diện vẫn được dựng theo legacy |
| New | Legacy | Giao diện dùng feature/extension mới, backend API còn ở mô hình cũ; cần xác thực tương thích |
| New | New | Cả hai phía dùng hệ thống mới, nhưng vẫn có thể chứa thành phần legacy qua adapter được hỗ trợ |

**Không có bảo đảm tương thích tự động** chỉ vì hai phía đều mang nhãn “Backstage”. Một frontend plugin cần contract API cụ thể, backend phải đáp ứng contract đó, và cơ chế đăng nhập/cấp quyền phải hoạt động xuyên suốt.

### 10.1. Phân biệt thay đổi code với thay đổi giao thức

- Đổi cách đăng ký trang ở frontend thường ảnh hưởng tới route, navigation và vị trí các thành phần.
- Đổi cách đăng ký backend plugin thường ảnh hưởng tới entrypoint, dependency, module và lifecycle.
- Nếu đường dẫn endpoint hoặc cách xác thực thay đổi, cần đánh giá **hợp đồng HTTP** giữa hai bên.
- Nếu chỉ thay đổi cơ chế lắp ghép nội bộ mà giữ API tương thích, các hành trình người dùng có thể ít thay đổi hơn.

### 10.2. Legacy compatibility cần được xác minh

Backstage có các cơ chế và tiện ích tương thích dành cho những giai đoạn chuyển đổi nhất định. Song không phải mọi plugin legacy, API provider, component hoặc router đều có thể được bọc lại mà giữ nguyên mọi tính năng. Mỗi quyết định cần dựa vào package và phiên bản đang dùng, tài liệu migration tương ứng và kiểm thử chức năng thực tế.

## 11. Lộ trình chuyển đổi có kiểm soát

Một portal đã hoạt động với Catalog, Templates, TechDocs và plugin DevOps tự phát triển nên chuyển đổi theo giá trị và rủi ro, thay vì thay toàn bộ cùng lúc.

### Bước 1 — Kiểm kê cấu trúc hiện tại

Liệt kê cách khởi tạo hai ứng dụng, phiên bản Backstage, plugin đang dùng và plugin do tổ chức tự viết. Phân biệt:

- Tệp entrypoint frontend và backend.
- Các frontend route, extension, API, sidebar và route binding tùy chỉnh.
- Các backend router, service, tích hợp, scheduler và extension point.
- Những thành phần phụ thuộc vào internals của plugin hoặc package đã cũ.

**Đầu ra mong muốn:** bảng ánh xạ “thành phần hiện tại → API/hình thức mới tương ứng → mức hỗ trợ → điểm cần kiểm chứng”.

### Bước 2 — Xác định hợp đồng và hành trình quan trọng

Chọn các tác vụ nghiệp vụ làm mốc kiểm thử:

1. Tìm `Component` trong Catalog và xác định đúng owner.
2. Mở entity, TechDocs và liên kết repository.
3. Tạo dịch vụ mới từ một template, kiểm tra repository và metadata được sinh.
4. Đăng nhập bằng danh tính tổ chức, kiểm tra quyền đối với API và thao tác.
5. Mở plugin DevOps, xem trạng thái và xử lý trường hợp hệ thống ngoài lỗi hoặc timeout.

Mục tiêu là biết sau chuyển đổi người dùng có tiếp tục hoàn thành công việc hay không.

### Bước 3 — Chọn phía chuyển đổi và giới hạn phạm vi

Chọn một hướng theo trở ngại thực tế. Ví dụ, nếu backend entrypoint khó bảo trì do phải ghép nhiều router và cấu hình, có thể đánh giá chuyển sang `createBackend` trước. Nếu vấn đề chính là bổ sung UI plugin tốn nhiều sửa đổi `App.tsx`, đánh giá new frontend system và mức sẵn sàng của plugin tương ứng.

**Không cần giả định phải chuyển cả frontend và backend trong một commit.** Mỗi nhánh chuyển đổi phải có kiểm tra tương thích và khả năng quay lại đã được chuẩn bị.

### Bước 4 — Chuyển plugin và tích hợp theo hợp đồng

Với backend:

- Thay luồng dựng router thủ công bằng backend feature có hỗ trợ.
- Kiểm tra `coreServices`, cấu hình, lifecycle và các dependency được inject.
- Chuyển phần mở rộng sang backend module/extension point nếu thích hợp.
- Giữ nguyên chính sách xác thực, phân quyền, audit và quản lý secret; rà soát từng khác biệt về mặc định.

Với frontend:

- Đưa plugin có entrypoint mới vào tập feature theo cơ chế phiên bản đang dùng.
- Tái cấu hình route, navigation, API và các thành phần tùy biến bằng extension/blueprint tương ứng.
- Xác định rõ các thành phần chỉ có API legacy; dùng adapter được hỗ trợ hoặc viết lại phần cần thiết.
- Kiểm tra định tuyến sâu (*deep link*), quyền hiển thị, trạng thái loading/error và khả năng điều hướng.

### Bước 5 — Kiểm thử và triển khai từng giai đoạn

| Nhóm kiểm chứng | Điều cần quan sát |
| --- | --- |
| Khởi động | Plugin/service khởi tạo thành công, không lỗi phụ thuộc hoặc extension |
| Chức năng | Catalog, Templates, TechDocs và plugin tự phát triển thực hiện được tác vụ cốt lõi |
| Hợp đồng API | Endpoint, payload và quyền truy cập tương thích với client đang sử dụng |
| Danh tính và bảo mật | Đăng nhập, kiểm tra token/identity, quyền thao tác, secret và log phù hợp |
| Vận hành | Health, log, tracing, metric, tác vụ nền và xử lý lỗi hạ tầng không suy giảm |
| Trải nghiệm | Route, navigation, deep link, trang lỗi, trạng thái rỗng và hiệu năng chấp nhận được |

Chỉ số thành công nên bám theo hành trình người dùng, chẳng hạn thời gian tìm đúng owner, tỷ lệ tạo dịch vụ thành công hoặc thời gian truy cập runbook. Số lượng plugin đã “nâng cấp” chỉ đo tiến độ kỹ thuật, không thay cho giá trị của portal.

## 12. Các lỗi suy luận phổ biến

| Nhận định dễ nhầm | Cách kiểm tra đúng |
| --- | --- |
| “Có `createApp` là frontend mới.” | Đọc package import: `@backstage/app-defaults` và `@backstage/frontend-defaults` thể hiện hai cách khởi tạo khác nhau. |
| “Có `@backstage/plugin-catalog-backend` nghĩa là backend mới.” | Xem plugin được khởi tạo bởi `createBackend`/`backend.add` hay cách dựng router legacy. |
| “Frontend và backend bắt buộc cùng một thế hệ.” | Đánh giá từng phía và tương thích giao tiếp; không suy luận qua tên nhánh hoặc phiên bản UI. |
| “Frontend extension chính là backend extension point.” | Frontend extension tổ chức giao diện/feature; backend extension point cho module đóng góp vào plugin backend. |
| “Backend service và backend module là một.” | Service cung cấp dependency hạ tầng; module mở rộng khả năng của plugin. |
| “New frontend chỉ là thay `<Route>` bằng tên package khác.” | Cần hiểu đồ thị extension, feature registration, route/navigation và cấu hình tương ứng. |
| “Dùng backend mới thì quyền truy cập tự an toàn.” | Chính sách authn/authz, credential và endpoint cần được kiểm tra độc lập. |
| “Chuyển sang API mới là xong migration.” | Cần kiểm tra dữ liệu Catalog, template action, TechDocs publishing và các plugin tích hợp thực tế. |

## 13. Bài tập nhận diện và thiết kế chuyển đổi

### Bài tập A — Nhận diện kiến trúc từ entrypoint

Xem hai đoạn mã giả sau:

**Ứng dụng A**

```ts
// backend/index.ts - trích đoạn minh họa
const catalogEnv = createEnv('catalog');
apiRouter.use('/catalog', await createCatalogRouter(catalogEnv));
app.use('/api', apiRouter);
```

**Ứng dụng B**

```ts
// backend/index.ts - trích đoạn minh họa
const backend = createBackend();
backend.add(import('@backstage/plugin-catalog-backend'));
backend.start();
```

Yêu cầu:

1. Cho biết ứng dụng nào sử dụng mẫu backend legacy và ứng dụng nào thể hiện new backend system.
2. Với ứng dụng A, nêu những trách nhiệm mà entrypoint đang tự xử lý.
3. Với ứng dụng B, xác định framework cần giải quyết những phần nào khi khởi tạo plugin.
4. Bạn có đủ thông tin để kết luận frontend của hai ứng dụng đang dùng thế hệ nào không? Vì sao?

**Gợi ý tự kiểm tra:** A mang mẫu legacy và B mang mẫu mới. B phụ thuộc vào cơ chế feature/service/lifecycle. Chỉ thấy mã backend thì chưa thể kết luận kiến trúc frontend.

### Bài tập B — Vạch kế hoạch cho portal `DEVOPS_BACKSTAGE`

Giả sử portal có:

- Trang Catalog với thông tin owner của 40 dịch vụ.
- Scaffolder với hai template tạo backend service và thư viện.
- TechDocs có hướng dẫn vận hành.
- Plugin tùy chỉnh hiển thị trạng thái pipeline.
- Hệ thống đăng nhập bằng danh tính tổ chức.

Bạn phát hiện frontend đang ghép route trong `App.tsx` và backend khởi tạo plugin router thủ công. Hãy lập một bảng chuyển đổi có các cột: **thành phần**, **kiến trúc hiện tại**, **hướng chuyển đổi**, **dependency cần kiểm tra**, **kiểm thử chấp nhận**. Ưu tiên ba thành phần có tác động lớn nhất tới trải nghiệm người dùng.

Với mỗi hướng, hãy chỉ ra rủi ro về owner, quyền truy cập, template action và liên kết tài liệu. Một thiết kế tốt phải giữ những hành trình tự phục vụ hoạt động ổn định trong khi cách tổ chức plugin thay đổi.

## 14. Ghi nhớ

Hai thế hệ kiến trúc Backstage khác nhau chủ yếu ở **cách đóng gói, khởi tạo, nối và mở rộng tính năng**. Frontend legacy ghép nhiều route và component tại ứng dụng; new frontend system tổ chức chúng bằng frontend feature và extension. Backend legacy tự dựng môi trường và router; new backend system lắp backend plugin/module qua runtime, service reference và dependency injection.

Khi xây portal với **Software Catalog, metadata sở hữu, Software Templates, TechDocs và plugin tích hợp DevOps**, hãy xác định thế hệ của **mỗi phía** trước khi áp dụng hướng dẫn hoặc viết mã. Luôn phân biệt API kiến trúc với yêu cầu nghiệp vụ, kiểm chứng hợp đồng giữa frontend/backend, và giữ quản lý danh tính, phân quyền cùng quy trình vận hành an toàn xuyên suốt quá trình nâng cấp.
