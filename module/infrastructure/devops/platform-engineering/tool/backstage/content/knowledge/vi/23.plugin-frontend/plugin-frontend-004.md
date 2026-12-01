# Lựa chọn extension blueprint, cấu hình hoặc override phù hợp

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Plugin frontend  
> **Mục tiêu:** Chọn đúng cơ chế mở rộng Backstage Frontend System khi cần điều chỉnh giao diện portal. Bài học phân biệt extension blueprint, extension configuration, makeWithOverrides, extension override và plugin/frontend module; hướng dẫn xác định extension ID, cài đặt và kiểm tra thay đổi trong ứng dụng.

## 1. Bắt đầu từ nhu cầu thay đổi

Backstage Frontend System mới xây dựng ứng dụng từ các plugin và extension. Plugin đóng gói chức năng; extension đóng góp một phần cụ thể vào cây ứng dụng, chẳng hạn page, tab, card, API, navigation item hoặc wrapper. Blueprint cung cấp mẫu có kiểu cho một loại extension để plugin và app tạo extension theo cùng một hợp đồng.

Khi cần tùy chỉnh giao diện DEVOPS_BACKSTAGE, hãy mô tả chính xác điều cần thay đổi:

- Đổi một giá trị đã có sẵn như title, icon, path, layout hoặc danh sách hiển thị?
- Thêm page, tab, card, API hoặc thành phần độc lập mới?
- Thêm input hoặc setting mới cho một extension được tạo từ blueprint?
- Thay implementation của extension hiện tại vì cấu hình và input không đủ?
- Thay toàn bộ plugin, bỏ một extension hoặc bổ sung một extension vào plugin có sẵn?

Câu trả lời quyết định cơ chế cần dùng. Chọn sai cơ chế thường làm app phức tạp hơn: ví dụ thay cả trang Search chỉ để đổi cách render một kết quả, hoặc tạo override trong khi extension đã có cấu hình cho đúng nhu cầu.

## 2. Phân biệt plugin, extension, blueprint và frontend module

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Plugin | Đóng gói một nhóm chức năng và các extension liên quan | Catalog, Search, TechDocs |
| Extension | Một đơn vị đóng góp vào cây giao diện hoặc API của app | page:catalog, card trên entity page |
| Extension blueprint | Mẫu tạo extension cùng loại với API tham số có kiểu | PageBlueprint, EntityCardBlueprint |
| Frontend module | Gói extension tùy chỉnh gắn với một plugin đã cài | Module thêm hoặc override Search page |
| Extension configuration | Giá trị cấu hình mà extension đã công bố trong schema | Đổi path hoặc title |
| Extension override | Tạo extension có cùng identity để thay đổi extension đang có | Thay loader của Catalog page |

Một extension có attachment point, inputs, outputs, config schema và factory. Parent extension nhận output từ các extension con qua input tương ứng. Do đó, một card muốn xuất hiện trong trang Catalog entity phải attach đúng page/input và cung cấp đúng loại output mà input đó yêu cầu.

Blueprint là abstraction ở mức cao hơn createExtension. Backstage cung cấp nhiều blueprint chuyên biệt để plugin author không phải tự khai báo toàn bộ attachment point, output và factory. Chỉ dùng createExtension trực tiếp khi thực sự cần một extension cấp thấp mà blueprint có sẵn không đáp ứng.

## 3. Quy tắc chọn cơ chế tùy chỉnh

Tài liệu Backstage khuyến nghị dùng cơ chế ít xâm lấn nhất đáp ứng được yêu cầu:

| Nhu cầu | Cơ chế phù hợp | Lý do |
| --- | --- | --- |
| Đổi một setting đã được extension công bố | app.extensions trong app-config.yaml | Không cần viết code mới |
| Thêm page, theme, API hoặc extension độc lập | Blueprint và frontend module/plugin | Tạo phần đóng góp mới theo hợp đồng có sẵn |
| Tạo nhiều extension cùng loại | Blueprint .make() | Tái sử dụng một mẫu có kiểu |
| Bổ sung config/input khi tạo extension từ blueprint | .makeWithOverrides() | Giữ blueprint gốc và mở rộng điểm tích hợp |
| Thay hành vi extension hiện có khi config/input không đủ | .override() hoặc plugin.withOverrides() | Giữ phần còn lại của plugin |
| Tùy biến nhiều extension thuộc cùng plugin | plugin.withOverrides() hoặc frontend module | Đóng gói thay đổi theo plugin |
| App dùng old frontend system | Cơ chế legacy tương ứng hoặc migration theo giai đoạn | Blueprint/override NFS không thay thế trực tiếp wiring cũ |

Hãy kiểm tra README và API của plugin trước khi viết override. Nhiều plugin đã có extension inputs để bổ sung nội dung, renderer hoặc card. Dùng extension point được thiết kế sẵn thường dễ bảo trì hơn thay cả extension cha.

Quy trình quyết định có thể tóm tắt như sau:

~~~mermaid
flowchart TD
  Need["Xác định điều cần tùy chỉnh"]
  Setting{"Extension đã có setting phù hợp?"}
  New{"Cần thêm extension độc lập?"}
  Blueprint{"Đã có blueprint phù hợp?"}
  Existing{"Cần thay extension hiện có?"}
  Config["Cấu hình app.extensions"]
  Make["Blueprint .make()"]
  MakeOverrides["Blueprint .makeWithOverrides()"]
  Override[".override() / plugin.withOverrides()"]
  Legacy["Kiểm tra old frontend system / hybrid"]
  Need --> Setting
  Setting -->|Có| Config
  Setting -->|Không| New
  New -->|Có| Blueprint
  Blueprint -->|Có| Make
  Blueprint -->|Cần thêm input/config| MakeOverrides
  Blueprint -->|Không| MakeOverrides
  New -->|Không| Existing
  Existing -->|Có| Override
  Existing -->|Không| Legacy
~~~

## 4. Tìm blueprint và cấu hình mà plugin hỗ trợ

Blueprint thường được export với tên <Kind>Blueprint, ví dụ PageBlueprint, SubPageBlueprint, ApiBlueprint hoặc EntityCardBlueprint. Hãy tìm các export *Blueprint trong API package của Backstage hoặc package *-react của plugin.

Các nhóm blueprint thường gặp:

| Package | Blueprint/extension | Dùng để |
| --- | --- | --- |
| @backstage/frontend-plugin-api | PageBlueprint | Tạo page và route |
| @backstage/frontend-plugin-api | SubPageBlueprint | Tạo tab/sub-page trong page |
| @backstage/frontend-plugin-api | ApiBlueprint | Đăng ký Utility API factory |
| @backstage/frontend-plugin-api | PluginHeaderActionBlueprint | Thêm action vào header của plugin |
| @backstage/frontend-plugin-api | PluginWrapperBlueprint | Bọc nội dung plugin bằng provider/wrapper |
| @backstage/plugin-app-react | SignInPageBlueprint | Thay sign-in page |
| @backstage/plugin-app-react | SwappableComponentBlueprint | Thay implementation component có điểm hoán đổi |

Danh sách này là các ví dụ phổ biến; plugin có thể export blueprint riêng cho entity card, search result, tab hoặc widget. Kiểm tra đúng phiên bản package đang dùng vì export và tham số blueprint có thể thay đổi theo release.

## 5. Dùng configuration khi extension đã công bố setting

Extension có thể khai báo configSchema bằng thư viện hỗ trợ Standard Schema và JSON Schema, chẳng hạn Zod. Schema xác thực giá trị runtime và cung cấp default. App truyền cấu hình theo extension ID trong app-config.yaml.

Ví dụ extension navigation có setting title:

~~~typescript
import { z } from 'zod';
import { createExtension, coreExtensionData } from '@backstage/frontend-plugin-api';

const navigationExtension = createExtension({
  namespace: 'app',
  name: 'nav',
  configSchema: {
    title: z.string().default('Sidebar Title'),
  },
  output: [coreExtensionData.reactElement],
  factory({ config }) {
    return [
      coreExtensionData.reactElement(
        <nav>
          <span>{config.title}</span>
        </nav>,
      ),
    ];
  },
});
~~~

Extension có namespace app và name nav, nên ID là app/nav. Có thể đổi title mà không thay factory:

~~~yaml
app:
  extensions:
    - app/nav:
        config:
          title: Backstage
~~~

Với plugin Tech Radar, tài liệu ví dụ dùng ID page:tech-radar để cấu hình path:

~~~yaml
app:
  extensions:
    - page:tech-radar:
        config:
          path: /technology-radar
~~~

Chỉ những field được khai báo trong config schema mới có thể được cấu hình. Nếu cần thêm hành vi mà schema chưa công bố, trước hết xem plugin có extension input hay setting khác hỗ trợ hay không.

## 6. Bật, tắt và điều kiện hóa extension

Một extension có thể được bật/tắt theo cấu hình. Ví dụ, để tắt hẳn Catalog page extension:

~~~yaml
app:
  extensions:
    - page:catalog: false
~~~

Tắt extension có nghĩa extension không được khởi tạo và parent không nhận output từ nó. Đây là cách bỏ extension khỏi app tree; nếu chỉ muốn ẩn navigation item nhưng vẫn giữ route, hãy tùy biến navigation để không render item đó.

Extension cũng có thể được khai báo disabled mặc định trong code, sau đó bật ở từng môi trường. Điều này hữu ích khi nhiều lựa chọn cùng attach vào một điểm nhưng chỉ một số lựa chọn được phép xuất hiện.

Có thể dùng if predicate để bật extension theo feature flag hoặc permission:

~~~typescript
const experimentalPage = PageBlueprint.make({
  params: {
    path: '/experimental',
    loader: () =>
      import('./ExperimentalPage').then(m => <m.ExperimentalPage />),
  },
  if: {
    featureFlags: { $contains: 'experimental-features' },
  },
});
~~~

Điều kiện có thể kết hợp bằng $all, $any và $not. Permission predicate có thể dùng dạng permission#action để kiểm tra action cụ thể. Điều kiện được đánh giá khi app tree được chuẩn bị; nếu feature flag hoặc permission thay đổi, cần chuẩn bị lại/reload app để cập nhật cây extension.

Điều kiện hiển thị ở frontend không thay thế authorization ở backend. API và dữ liệu nhạy cảm vẫn phải được bảo vệ bằng permission policy ở server.

## 7. Thêm page mới bằng PageBlueprint

Nếu nhu cầu là tạo page độc lập mới, dùng PageBlueprint.make():

~~~tsx
import { PageBlueprint, createFrontendPlugin } from '@backstage/frontend-plugin-api';

const operationsPage = PageBlueprint.make({
  params: {
    path: '/operations',
    loader: () =>
      import('./components/OperationsPage').then(m => <m.OperationsPage />),
  },
});

export default createFrontendPlugin({
  pluginId: 'operations',
  title: 'Operations',
  extensions: [operationsPage],
});
~~~

Trong ví dụ, plugin operations cung cấp page có path /operations. Page được lazy-load thông qua loader, giúp chỉ tải component khi người dùng mở page.

Khi page thuộc một plugin do nhóm phát triển, đặt extension trong plugin đó. Nếu page là phần tùy biến riêng của app và không cần phát hành thành plugin độc lập, có thể đóng gói extension trong frontend module gắn với plugin app.

Page extension tự đăng ký với app routes và thường tạo navigation item từ title/icon của plugin. Không cần tự thêm một SidebarItem legacy chỉ để hiển thị page mới.

## 8. Thêm extension riêng cho ứng dụng bằng frontend module

Frontend module là một feature chứa các extension gắn với plugin đã cài. Ví dụ app cần thêm một page nội bộ ở cấp ứng dụng:

~~~tsx
import {
  PageBlueprint,
  createFrontendModule,
} from '@backstage/frontend-plugin-api';

const platformRunbooksPage = PageBlueprint.make({
  params: {
    path: '/platform-runbooks',
    loader: () =>
      import('./PlatformRunbooksPage').then(m => <m.PlatformRunbooksPage />),
  },
});

const platformRunbooksModule = createFrontendModule({
  pluginId: 'app',
  extensions: [platformRunbooksPage],
});
~~~

Cài module vào app:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import platformRunbooksModule from './modules/platformRunbooks';

const app = createApp({
  features: [platformRunbooksModule],
});

export default app.createRoot();
~~~

pluginId là plugin mà module đóng góp extension vào. Plugin đó phải được cài trong app để module được nạp. Với extension app-level, dùng plugin ID app; với module bổ sung tab cho Catalog hoặc override Search, dùng ID plugin tương ứng.

Frontend module có thể gom nhiều extension cùng thuộc một plugin, có điều kiện if chung và có ownership riêng trong workspace.

## 9. Dùng .make() hay .makeWithOverrides()?

.make() là lựa chọn đơn giản khi các tham số của blueprint đã đủ:

~~~typescript
const runbookPage = PageBlueprint.make({
  params: {
    path: '/runbooks',
    loader: () => import('./RunbooksPage').then(m => <m.RunbooksPage />),
  },
});
~~~

Dùng .makeWithOverrides() khi cần thêm config schema, input hoặc logic tính tham số từ context. Ví dụ một page có layout grid hoặc rows và nhận thêm nội dung từ extension con:

~~~tsx
import { z } from 'zod';
import {
  PageBlueprint,
  createExtensionInput,
  coreExtensionData,
} from '@backstage/frontend-plugin-api';

const configurablePage = PageBlueprint.makeWithOverrides({
  configSchema: {
    layout: z.enum(['grid', 'rows']).default('grid'),
  },
  inputs: {
    content: createExtensionInput([coreExtensionData.reactElement], {
      singleton: true,
      optional: true,
    }),
  },
  factory(originalFactory, { config, inputs }) {
    return originalFactory({
      path: '/runbooks',
      loader: () =>
        import('./RunbooksPage').then(m => (
          <m.RunbooksPage
            layout={config.layout}
            extraContent={inputs.content?.get(coreExtensionData.reactElement)}
          />
        )),
    });
  },
});
~~~

Ở đây blueprint factory gốc vẫn tạo Page extension; phần makeWithOverrides bổ sung setting và input trước khi chuyển tham số vào factory gốc. Dùng cách này khi đang tạo một extension mới từ blueprint nhưng muốn mở rộng contract của extension đó.

makeWithOverrides không phải cách thay extension đã được cài từ plugin khác. Khi muốn sửa extension hiện có, hãy tìm extension gốc và dùng .override() hoặc plugin.withOverrides().

## 10. Override extension hiện có khi config không đủ

Mỗi extension tạo bằng createExtension hoặc blueprint đều có method .override(). Method này tạo extension mới có cùng identity để thay extension gốc khi cài trong cùng app; nó không sửa object extension ban đầu.

Ví dụ thay loader của Catalog page nhưng giữ route và phần cấu hình khác:

~~~tsx
import catalogPlugin from '@backstage/plugin-catalog/alpha';

const customCatalogPage = catalogPlugin
  .getExtension('page:catalog')
  .override({
    factory(originalFactory) {
      return originalFactory({
        loader: () =>
          import('./CustomCatalogPage').then(m => <m.CustomCatalogPage />),
      });
    },
  });
~~~

originalFactory cho phép giữ nguyên các output và hành vi gốc mà extension có thể cung cấp. Trong ví dụ, chỉ thay loader component. Nếu không cần thay đổi gì, có thể forward nguyên kết quả từ factory gốc.

Hãy giữ override nhỏ và có mục đích. Nếu chỉ đổi path, dùng config. Nếu cần thêm một page mới, tạo page extension riêng. Chỉ thay loader của Catalog page khi thật sự muốn thay implementation của chính page đó.

## 11. Giữ output và input gốc khi override

Override factory có thể gọi originalFactory() để lấy output ban đầu rồi bổ sung hoặc thay output. Ví dụ thêm wrapper vào React element gốc:

~~~tsx
const decoratedExtension = originalExtension.override({
  factory(originalFactory) {
    const originalOutput = originalFactory();
    const originalElement = originalOutput.get(coreExtensionData.reactElement);

    return [
      ...originalOutput,
      coreExtensionData.reactElement(
        <section className="portal-extension-frame">
          {originalElement}
        </section>,
      ),
    ];
  },
});
~~~

Khi cùng một extension data reference được trả về nhiều lần, output cuối cùng cho reference đó được sử dụng. Vì vậy, việc bổ sung output mới có thể thay output cũ nếu cùng reference; hãy hiểu contract của parent trước khi làm.

Override có thể khai báo thêm input mới. Input cũ vẫn được giữ; factory override có thể đọc input mới và chuyển chúng vào component. Khi gọi factory gốc với context mới, cần forward các input gốc mà muốn giữ lại.

Nếu thay toàn bộ khai báo output, phải khai báo lại mọi output cần forward. Nếu bỏ một input khỏi context chuyển vào factory gốc, extension gốc sẽ không nhận input đó. Đây là nguyên nhân thường gây lỗi khi override một extension có nhiều child contributions.

## 12. Override cấu hình và tham số blueprint

Khi extension được tạo từ blueprint, .override() có thể sửa các blueprint params đã truyền ban đầu. Ví dụ thay component loader nhưng giữ path:

~~~tsx
const originalPage = PageBlueprint.make({
  params: {
    path: '/example',
    loader: () =>
      import('./ExamplePage').then(m => <m.ExamplePage />),
  },
});

const replacementPage = originalPage.override({
  params: {
    loader: () =>
      import('./CustomExamplePage').then(m => <m.CustomExamplePage />),
  },
});
~~~

Có thể truyền params mới khi gọi originalFactory trong override factory. Các params mới được merge với params blueprint ban đầu.

Override cũng có thể bổ sung config schema mới. Các field mới được merge với schema cũ; không khai báo lại field đã tồn tại. Khi truyền config mới vào originalFactory, lưu ý object config được truyền sẽ thay toàn bộ config đã xử lý của factory gốc, không tự merge với config cũ và không chạy lại default của schema.

Vì vậy, nếu override thay config context, hãy forward các giá trị gốc cần giữ và bổ sung giá trị mới một cách tường minh.

## 13. Cài override bằng plugin.withOverrides()

Khi tùy chỉnh một plugin, plugin.withOverrides() tạo bản sao plugin với các extension bổ sung hoặc override. Đây là cách được khuyến nghị để cài extension override trong app.

Ví dụ override Catalog plugin:

~~~tsx
import catalogPlugin from '@backstage/plugin-catalog/alpha';

const customizedCatalogPlugin = catalogPlugin.withOverrides({
  extensions: [
    catalogPlugin.getExtension('page:catalog').override({
      factory(originalFactory) {
        return originalFactory({
          loader: () =>
            import('./CustomCatalogPage').then(m => <m.Page />),
        });
      },
    }),
  ],
});
~~~

Sau đó dùng customizedCatalogPlugin trong features của createApp, hoặc xuất nó từ package nội bộ để app import. Override extension được hợp nhất với các extension ban đầu của plugin.

Có thể tạo extension mới bằng blueprint hoặc createExtension rồi đưa vào withOverrides. Nếu extension mới có cùng kind, namespace và name với extension hiện tại, nó tạo cùng extension ID và có thể override extension đó.

Nếu chỉ cần thêm một module tùy chỉnh mà không muốn tạo bản plugin mới, createFrontendModule({ pluginId, extensions }) cũng là lựa chọn phù hợp.

## 14. Hiểu extension ID trước khi override

Extension ID được hình thành từ kind, namespace và name. Dạng tổng quát:

~~~text
[kind:]namespace[/name]
~~~

Ví dụ:

| Kind | Namespace | Name | Extension ID |
| --- | --- | --- | --- |
| page | catalog | — | page:catalog |
| page | search | — | page:search |
| page | app | runbooks | page:app/runbooks |
| entity-card | catalog | about | entity-card:catalog/about |

Extension do plugin cung cấp thường lấy namespace mặc định từ plugin ID. Khi override, extension mới phải có đúng identity để được nhận diện là thay thế extension cũ.

Không đổi tên extension một cách tùy tiện. Đổi namespace hoặc name có thể tạo extension mới thay vì override extension cũ, khiến app hiển thị cả hai page/card hoặc gặp xung đột route.

Một app chỉ có thể có một extension cho mỗi ID. Nếu nhiều extension cùng ID được cài, kết quả có thể là lỗi hoặc một extension ghi đè extension còn lại theo quy tắc lựa chọn của app.

## 15. Kết hợp feature discovery và import tường minh

Trong New Frontend System, app có thể tự phát hiện plugin từ package đã cài:

~~~yaml
app:
  packages: all
~~~

Với cấu hình này, plugin được thêm vào workspace có thể được tự động cài mà không cần import thủ công. Nếu cần kiểm soát chính xác feature nào được nạp hoặc app chưa bật feature discovery, có thể import plugin rõ ràng:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import searchPlugin from '@backstage/plugin-search/alpha';

const app = createApp({
  features: [searchPlugin],
});

export default app.createRoot();
~~~

Nếu cùng một plugin vừa được auto-discover vừa import tường minh, app deduplicate theo plugin ID và bản import tường minh được ưu tiên. Điều này quan trọng khi package còn export legacy plugin ở root nhưng phiên bản New Frontend System nằm ở subpath /alpha.

Trước khi viết override, xác nhận app đang nạp đúng plugin entrypoint. Nếu đang override plugin legacy trong khi app đã nạp bản /alpha, extension mới có thể không được sử dụng như mong đợi.

## 16. Ứng dụng old frontend system và giai đoạn hybrid

Các ví dụ PageBlueprint, createFrontendModule, app.extensions và plugin.withOverrides thuộc New Frontend System. Ứng dụng cũ dùng createApp từ @backstage/app-defaults, createRoutableExtension, route JSX và các helper legacy.

Không áp dụng cú pháp app.extensions vào app cũ nếu app chưa chạy New Frontend System. Với app cũ:

- Kiểm tra plugin README và cách cài plugin legacy.
- Route page thường được nối trong packages/app/src/App.tsx.
- Entity page contributions thường được thêm vào EntityPage.tsx.
- Plugin có thể cần createRoutableExtension và route refs.
- Kiểm tra phiên bản plugin có hỗ trợ New Frontend System hay chưa.

Backstage hỗ trợ chuyển đổi theo hai giai đoạn: bật hybrid mode với thay đổi tối thiểu, sau đó dần chuyển plugin và route sang extension. Không nên duy trì hybrid lâu dài vì compatibility helpers và legacy support sẽ bị loại bỏ theo lộ trình framework.

Trong giai đoạn hybrid, feature discovery có thể phát hiện plugin mới nhưng route legacy cùng plugin ID vẫn có thể được ưu tiên. Khi chuyển một plugin, cần di chuyển đầy đủ các route của plugin đó, xác minh phiên bản mới hoạt động rồi mới xóa wiring legacy.

## 17. Các lỗi thường gặp khi chọn cơ chế

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| app.extensions không thay đổi giao diện | App đang dùng old frontend system hoặc sai extension ID | Xác minh frontend system và ID của extension |
| Config bị từ chối | Field không có trong configSchema hoặc sai kiểu | Đọc schema và plugin README |
| Extension mới không xuất hiện | Chưa cài module/plugin hoặc sai pluginId | Kiểm tra feature registration và plugin dependency |
| Page bị trùng | Tạo extension mới nhưng identity trùng hoặc route legacy vẫn tồn tại | Kiểm tra extension ID, route và plugin registration |
| Override không có tác dụng | Sai kind/namespace/name hoặc app nạp plugin khác entrypoint | Kiểm tra getExtension() và /alpha export |
| Override làm mất child card/tab | Không forward input gốc | Chuyển tiếp input mà factory gốc cần |
| Override làm mất output | Thay output declaration nhưng quên khai báo output gốc | Khai báo và forward các output cần giữ |
| Config gốc bị mất sau override | Truyền config object mới thay cho config đã validate | Forward đầy đủ giá trị gốc cần dùng |
| Module không được load | Plugin được module nhắm tới chưa cài | Cài plugin trước hoặc xác nhận feature discovery |
| Permission-gated extension làm app không khởi động | Permission backend lỗi hoặc permission không được cấp | Kiểm tra policy/backend; điều kiện được đánh giá khi app tree chuẩn bị |
| Page ẩn khỏi sidebar nhưng URL vẫn truy cập được | Chỉ ẩn nav item | Tắt page extension nếu muốn bỏ route; bảo vệ dữ liệu bằng backend authorization |
| Plugin legacy vẫn xuất hiện | Feature discovery chọn default export cũ | Import /alpha entrypoint và kiểm tra precedence |

## 18. Bài thực hành: tùy biến portal bằng ba cơ chế

### Tình huống

DEVOPS_BACKSTAGE muốn đổi đường dẫn Tech Radar, thêm một trang runbook riêng và thay implementation của Catalog index bằng giao diện tùy chỉnh.

### Bước 1 — Đổi path Tech Radar bằng config

Extension Tech Radar công bố setting path, vì vậy chỉ cần cấu hình:

~~~yaml
app:
  extensions:
    - page:tech-radar:
        config:
          path: /technology-radar
~~~

Kiểm tra schema của phiên bản plugin trước khi dùng. Nếu một extension khác không có field path trong schema, không tự thêm field vào config rồi kỳ vọng framework chấp nhận.

### Bước 2 — Thêm page runbook độc lập bằng blueprint

~~~tsx
const runbooksPage = PageBlueprint.make({
  params: {
    path: '/runbooks',
    loader: () =>
      import('./RunbooksPage').then(m => <m.RunbooksPage />),
  },
});

const runbooksModule = createFrontendModule({
  pluginId: 'app',
  extensions: [runbooksPage],
});
~~~

Đăng ký runbooksModule trong features của app và xác nhận route /runbooks hoạt động.

### Bước 3 — Override Catalog page khi cần thay implementation

~~~tsx
import catalogPlugin from '@backstage/plugin-catalog/alpha';

const customCatalog = catalogPlugin.withOverrides({
  extensions: [
    catalogPlugin.getExtension('page:catalog').override({
      factory(originalFactory) {
        return originalFactory({
          loader: () =>
            import('./CustomCatalogPage').then(m => <m.Page />),
        });
      },
    }),
  ],
});
~~~

Đăng ký customCatalog thay cho plugin Catalog gốc trong features. Kiểm tra app không cài đồng thời hai bản Catalog độc lập và route cũ không còn xung đột.

### Bước 4 — Xác minh

- Kiểm tra page Catalog ở đường dẫn mới.
- Kiểm tra page Runbooks xuất hiện trên navigation.
- Kiểm tra Catalog index render implementation tùy chỉnh.
- Kiểm tra các entity page, route liên kết và chức năng Catalog còn hoạt động.
- Kiểm tra browser console và backend API khi tải page.
- Kiểm tra app với feature discovery bật và tắt nếu hai cấu hình được hỗ trợ.

### Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Config đổi field có trong schema | Extension nhận giá trị mới |
| Config dùng field không có trong schema | Validation báo lỗi |
| Blueprint tạo page mới với ID riêng | Page mới được cài độc lập |
| Module gắn với plugin chưa được cài | Module không được nạp như mong đợi |
| Override dùng đúng extension ID | Extension gốc được thay thế |
| Override forward output/input gốc | Child contributions và contract được giữ |
| Override thay output nhưng bỏ output cũ | Parent có thể mất dữ liệu cần thiết |
| Feature discovery và import tường minh cùng plugin ID | Bản import tường minh được ưu tiên |
| App dùng legacy frontend system | Cấu hình NFS không tự áp dụng |
| Page chỉ bị ẩn khỏi nav | Route vẫn có thể tồn tại |

## 19. Checklist trước khi merge customization

- [ ] Xác nhận app đang dùng New Frontend System, old system hay hybrid mode.
- [ ] Xác định đúng plugin package và entrypoint được cài.
- [ ] Đọc README/API của plugin và kiểm tra phiên bản.
- [ ] Xác định extension ID từ kind, namespace, name.
- [ ] Kiểm tra extension config schema trước khi thêm app.extensions.
- [ ] Dùng config cho setting đã được công bố.
- [ ] Dùng blueprint cho page, tab, card, API hoặc extension mới.
- [ ] Dùng makeWithOverrides khi tạo extension mới từ blueprint và cần thêm config/input.
- [ ] Dùng override khi cần thay extension hiện có ngoài khả năng config/input.
- [ ] Dùng plugin.withOverrides để đóng gói plugin override.
- [ ] Dùng frontend module khi thêm extension app-level hoặc module-specific.
- [ ] Module pluginId trỏ tới plugin đã được cài.
- [ ] Override giữ các input/output gốc cần thiết.
- [ ] Config mới không vô tình xóa giá trị đã validate của factory gốc.
- [ ] Không tạo nhiều extension trùng ID hoặc route.
- [ ] Kiểm tra feature discovery và explicit import precedence.
- [ ] Kiểm tra feature flag/permission predicate nếu có.
- [ ] Không dùng điều kiện hiển thị frontend thay cho backend authorization.
- [ ] Kiểm thử route, navigation, entity page và plugin interactions.
- [ ] Có kế hoạch bỏ compatibility helper và legacy wiring nếu đang hybrid.

## Tài liệu tham khảo

- [Backstage — Frontend System: Extensions](https://backstage.io/docs/frontend-system/architecture/extensions/): cấu trúc extension, ID, inputs, outputs, config schema, disabled và conditions.
- [Backstage — Extension Blueprints](https://backstage.io/docs/frontend-system/architecture/extension-blueprints/): make, makeWithOverrides và tạo blueprint.
- [Backstage — Extension Overrides](https://backstage.io/docs/frontend-system/architecture/extension-overrides/): override factory, params, inputs, outputs và cài đặt override.
- [Backstage — Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/): plugin creation, plugin.withOverrides, extension registration và feature discovery.
- [Backstage — Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/): các blueprint có sẵn trong frontend framework và plugin packages.
- [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/): cài plugin, feature discovery và cấu hình extension.
- [Backstage — Migrating Apps](https://backstage.io/docs/frontend-system/building-apps/migrating/): chọn customization mechanism và chuyển old frontend system sang hybrid/NFS.

> **Lưu ý phiên bản:** New Frontend System là mặc định của app Backstage mới, nhưng nhiều app hiện hữu vẫn dùng old frontend system hoặc hybrid mode. Cú pháp, blueprint export và plugin entrypoint cần được đối chiếu với version trong lockfile. Bài tập trung vào New Frontend System; phần legacy chỉ mô tả ranh giới tương thích và hướng migration.
