# Sử dụng extension point để bổ sung chức năng cho một plugin

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao backend plugin công bố extension point để cho phép module bổ sung hành vi.
2. Thiết kế interface extension point và tạo reference bằng createExtensionPoint.
3. Đăng ký implementation của extension point trong register của plugin.
4. Viết backend module bằng createBackendModule và tiêu thụ extension point qua deps.
5. Hiểu thứ tự khởi tạo giữa module và plugin, cùng giới hạn thời điểm đăng ký extension.
6. Tổ chức package để module phụ thuộc node library công bố extension point thay vì import plugin implementation.
7. Chọn giữa extension point đơn giản và factory-based extension point.
8. Kiểm thử plugin cùng module và xử lý các lỗi thường gặp.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Developer portal kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. Backend extension point cho phép nhóm Platform Engineering giữ lõi plugin ổn định, trong khi các nhóm tích hợp có thể bổ sung provider, processor, action hoặc adapter qua backend module. Ví dụ xuyên suốt bài là plugin Release Insights cho phép module đăng ký các nguồn thông tin release của service.

## 1. Vì sao cần extension point?

Một backend plugin thường sở hữu một chức năng cốt lõi, nhưng mỗi tổ chức có thể muốn tùy biến cách chức năng đó hoạt động.

Ví dụ, plugin Release Insights cần hiển thị phiên bản mới nhất của một Component. Mỗi tổ chức có thể lấy dữ liệu release từ:

- GitHub Releases.
- GitLab Releases.
- Container registry.
- Hệ thống artifact nội bộ.
- Một nền tảng release management riêng.

Nếu plugin import trực tiếp mọi provider, plugin sẽ phải biết về từng hệ thống, từng SDK và từng cấu hình credential. Điều này làm lõi plugin phình to, khó nâng cấp và khó kiểm thử.

Backend extension point tạo một hợp đồng để module bổ sung các implementation. Plugin định nghĩa chức năng cần được mở rộng; module cung cấp implementation phù hợp với môi trường triển khai.

```mermaid
flowchart TD
    PLUGIN[Release Insights plugin]
    EP[ReleaseSourcesExtensionPoint]
    MOD1[GitHub release module]
    MOD2[GitLab release module]
    MOD3[Internal registry module]
    PLUGIN --> EP
    MOD1 -->|register source| EP
    MOD2 -->|register source| EP
    MOD3 -->|register source| EP
    EP --> REGISTRY[Provider registry]
    REGISTRY --> API[Plugin init and HTTP API]
```

Extension point phù hợp khi muốn cho phép module bổ sung hành vi trong cùng backend instance. Nó giúp plugin không phải phụ thuộc trực tiếp vào package của từng nhà cung cấp.

## 2. Extension point là gì?

Extension point là một reference có kiểu dữ liệu, đại diện cho một hợp đồng mở rộng do backend plugin công bố.

Nó giống service reference ở chỗ đóng gói một interface và một ID. Tuy nhiên, có khác biệt quan trọng:

| Đặc điểm | Backend service | Backend extension point |
| --- | --- | --- |
| Ai cung cấp | Service factory | Plugin sở hữu extension point |
| Ai tiêu thụ | Plugin hoặc module có dependency | Module mở rộng plugin sở hữu |
| Cách resolve | Backend tìm service factory | Plugin đăng ký implementation trong register |
| Mục đích | Cung cấp năng lực dùng chung | Bổ sung hành vi cho một plugin cụ thể |
| Phạm vi | Theo service scope | Chỉ module mở rộng plugin sở hữu có thể dùng |

Extension point không phải frontend extension. Frontend extension thuộc Frontend System và dùng API khác như createExtension từ @backstage/frontend-plugin-api. Bài này tập trung vào backend system mới.

Extension point của plugin chỉ được các module mở rộng đúng plugin đó tiêu thụ. Module không thể tùy ý lấy extension point của một plugin khác rồi gắn vào plugin mà nó không mở rộng.

## 3. Thiết kế interface và tạo extension point

Trước tiên, xác định interface mà plugin muốn module cung cấp. Interface nên mô tả năng lực cần thiết, không ràng buộc vào SDK của một provider cụ thể.

Ví dụ Release Insights cần nhận các nguồn release:

```ts
export interface ReleaseInfo {
  version: string;
  releasedAt: string;
  url?: string;
}

export interface ReleaseSource {
  id: string;

  getLatestRelease(
    entityRef: string,
  ): Promise<ReleaseInfo | undefined>;
}

export interface ReleaseSourcesExtensionPoint {
  addSource(source: ReleaseSource): void;
}
```

Tạo reference bằng createExtensionPoint từ @backstage/backend-plugin-api:

```ts
import { createExtensionPoint } from '@backstage/backend-plugin-api';

export const releaseSourcesExtensionPoint =
  createExtensionPoint<ReleaseSourcesExtensionPoint>({
    id: 'release-insights.sources',
  });
```

Trong ví dụ:

- ReleaseSource là interface mà provider cần triển khai.
- ReleaseSourcesExtensionPoint là interface mà plugin cung cấp cho module.
- addSource là thao tác để module đăng ký một provider.
- release-insights.sources là ID định danh extension point trong backend wiring.

Nên đặt ID có namespace theo plugin và mục đích, tránh tên chung như providers hoặc extensions dễ trùng và khó hiểu.

### 3.1. Đặt extension point ở package nào?

Extension point của plugin nên được export từ package node library, ví dụ một package nội bộ có tên @internal/plugin-release-insights-node.

Cấu trúc package gợi ý:

```text
plugins/
├── release-insights-node/
│   └── src/
│       ├── types.ts
│       ├── extensionPoints.ts
│       └── index.ts
├── release-insights-backend/
│   └── src/
│       ├── plugin.ts
│       └── index.ts
└── release-insights-backend-module-github/
    └── src/
        ├── module.ts
        └── index.ts
```

Node library package công bố interface và extension point. Backend plugin import reference này để đăng ký implementation; backend module cũng import từ node package để tiêu thụ reference.

Ví dụ entry point của node package:

```ts
export type {
  ReleaseInfo,
  ReleaseSource,
  ReleaseSourcesExtensionPoint,
} from './types';

export { releaseSourcesExtensionPoint } from './extensionPoints';
```

Cách tổ chức này tránh việc module phụ thuộc trực tiếp vào package backend plugin, giảm nguy cơ kéo theo một bản cài plugin trùng lặp và giúp API mở rộng có vòng đời riêng.

## 4. Plugin đăng ký implementation bằng registerExtensionPoint

Plugin cần đăng ký implementation của extension point trong callback register. Một cách phổ biến là lưu các provider vào một registry dùng chung giữa register và init.

Ví dụ:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { releaseSourcesExtensionPoint } from '@internal/plugin-release-insights-node';
import type { ReleaseSource } from '@internal/plugin-release-insights-node';
import { createReleaseRouter } from './router';

export const releaseInsightsPlugin = createBackendPlugin({
  pluginId: 'release-insights',

  register(env) {
    const sources = new Map<string, ReleaseSource>();

    env.registerExtensionPoint(
      releaseSourcesExtensionPoint,
      {
        addSource(source) {
          if (sources.has(source.id)) {
            throw new Error(
              'Release source already registered: ' + source.id,
            );
          }

          sources.set(source.id, source);
        },
      },
    );

    env.registerInit({
      deps: {
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
      },

      async init({ logger, httpRouter }) {
        const installedSources = Array.from(sources.values());

        logger.info('Release sources registered', {
          count: installedSources.length,
          ids: installedSources.map(source => source.id),
        });

        const router = createReleaseRouter(installedSources);
        httpRouter.use(router);
      },
    });
  },
});
```

Router helper mà plugin dùng ở trên có thể trả danh sách provider đã cài:

```ts
import { Router } from 'express';
import type { ReleaseSource } from '@internal/plugin-release-insights-node';

export function createReleaseRouter(sources: ReleaseSource[]) {
  const router = Router();

  router.get('/sources', (_req, res) => {
    res.json(sources.map(source => source.id));
  });

  return router;
}
```

Plugin thực hiện hai việc:

1. registerExtensionPoint công bố implementation mà module có thể gọi. Trong ví dụ, implementation nhận provider và lưu vào Map.
2. registerInit đọc các provider đã được đăng ký và khởi tạo phần còn lại của plugin.

Map nằm trong closure của callback register, vì vậy implementation extension point và hàm init có thể truy cập cùng registry.

### 4.1. Vì sao plugin có thể đọc registry trong init?

Backend bảo đảm tất cả module mở rộng một plugin được khởi tạo hoàn tất trước khi init của plugin đó chạy. Do đó, khi init của Release Insights bắt đầu, các module đã gọi addSource và registry đã có đầy đủ provider.

Sau khi init của module hoàn tất, module không thể tiếp tục tương tác với extension point trong giai đoạn runtime. Extension point là cơ chế đăng ký cấu hình mở rộng trong quá trình startup; không phải event bus hoặc API động để thêm provider bất cứ lúc nào.

## 5. Module tiêu thụ extension point qua deps

Module được tạo bằng createBackendModule. Module khai báo plugin đích qua pluginId, định danh module qua moduleId, sau đó thêm extension point vào deps của registerInit.

Ví dụ module cung cấp nguồn GitHub Releases:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { releaseSourcesExtensionPoint } from '@internal/plugin-release-insights-node';
import { GitHubReleaseSource } from './GitHubReleaseSource';

export const releaseInsightsGitHubModule = createBackendModule({
  pluginId: 'release-insights',
  moduleId: 'github-release-source',

  register(env) {
    env.registerInit({
      deps: {
        releaseSources: releaseSourcesExtensionPoint,
        config: coreServices.rootConfig,
        logger: coreServices.logger,
      },

      async init({ releaseSources, config, logger }) {
        const source = new GitHubReleaseSource({
          config,
          logger,
        });

        releaseSources.addSource(source);

        logger.info('GitHub release source registered');
      },
    });
  },
});
```

Trong deps:

- releaseSources là extension point mà module muốn sử dụng.
- config và logger là core services được inject như dependency thông thường.
- init nhận cả extension point instance và service instance.

Đây là khác biệt quan trọng so với plugin init: module có thể khai báo extension point trong deps cùng với service reference. Plugin init thường nhận các service reference; plugin sở hữu extension point và đọc các đóng góp thông qua registry do chính plugin quản lý.

### 5.1. Export module và cài vào backend

Mỗi module package thường export module instance làm default export:

```ts
// src/index.ts
export {
  releaseInsightsGitHubModule as default,
} from './module';
```

Cài plugin và module trong cùng backend instance:

```ts
import { createBackend } from '@backstage/backend-defaults';
import { releaseInsightsPlugin } from '@internal/plugin-release-insights-backend';

const backend = createBackend();

backend.add(releaseInsightsPlugin);

backend.add(
  import('@internal/plugin-release-insights-backend-module-github'),
);

backend.start();
```

Module phải được cài cùng backend instance với plugin mà nó mở rộng. Một module chỉ mở rộng một plugin đích, nhưng có thể tiêu thụ nhiều extension point do plugin đó công bố.

## 6. Thứ tự khởi tạo và lifecycle

Backend module và plugin đều có init. Backend bảo đảm các module của một plugin hoàn tất init trước khi init của plugin đích chạy.

```mermaid
sequenceDiagram
    participant B as Backend
    participant M as GitHub module
    participant P as Release Insights plugin
    B->>M: Resolve module dependencies
    B->>M: Run module init
    M->>P: releaseSources.addSource(provider)
    M-->>B: Module init resolved
    B->>P: Run plugin init
    P->>P: Read registered providers
    P->>P: Build router and runtime
    P-->>B: Plugin init resolved
    B->>B: Serve requests
```

Thứ tự này cho phép plugin đọc registry đã được các module hoàn thiện.

Các hệ quả cần nhớ:

- Module phải hoàn thành mọi đăng ký trong promise init của nó.
- Plugin chỉ nên dùng registry sau khi bước đăng ký module đã hoàn tất.
- Không giữ một timer hoặc callback startup để tiếp tục gọi extension point sau init.
- Nếu module init bị reject, quá trình khởi động module/backend có thể thất bại tùy cách lỗi được xử lý.
- Một module chưa được cài sẽ không đóng góp provider; plugin cần xử lý trường hợp registry rỗng.

### 6.1. Module có thể dùng service của plugin đích

Module có thể phụ thuộc vào các service của plugin mà nó mở rộng. Với plugin-scoped service, module nhận đúng instance mà plugin đích sẽ nhận sau đó, được scope theo pluginId của plugin đích (giá trị pluginId mà module khai báo).

Điều này hữu ích khi module cần cùng database, router hoặc service riêng của plugin. Tuy nhiên, module vẫn nên dùng extension point cho hợp đồng mở rộng và chỉ dùng service khi service đó được plugin công bố phù hợp.

## 7. Nhiều module, nhiều extension point và kiểm soát xung đột

Một plugin có thể công bố nhiều extension point, ví dụ:

- release-insights.sources để thêm nguồn release.
- release-insights.enrichers để bổ sung metadata.
- release-insights.filters để lọc kết quả theo quy tắc tổ chức.

Một module có thể tiêu thụ nhiều extension point của cùng plugin nếu các phần mở rộng có liên quan. Có thể kết hợp các extension point và core service trong cùng deps.

Khi thiết kế registry, hãy xác định rõ quy tắc xung đột:

- ID của provider phải duy nhất.
- Hai module đăng ký cùng ID phải tạo lỗi rõ ràng hoặc theo chính sách override đã định.
- Thứ tự provider không nên quyết định kết quả nếu không có hợp đồng về priority.
- Plugin cần xử lý trường hợp không có provider nào.
- Nếu một provider lỗi khi lấy dữ liệu, cần log và trả lỗi phù hợp mà không làm hỏng toàn bộ kết quả không liên quan.

Ví dụ kiểm tra ID trùng:

```ts
const providers = new Map<string, ReleaseSource>();

function addSource(source: ReleaseSource): void {
  if (providers.has(source.id)) {
    throw new Error('Duplicate release source: ' + source.id);
  }

  providers.set(source.id, source);
}
```

Không âm thầm ghi đè provider cũ. Nếu cho phép override, hãy quy định rõ module nào có quyền override và cách xác định thứ tự.

## 8. Factory-based extension point

Cách đăng ký đơn giản truyền một implementation dùng chung cho tất cả module. Trong một số trường hợp, plugin muốn tạo implementation riêng cho từng module hoặc cần biết module nào đã đăng ký implementation.

Khi đó, dùng overload registerExtensionPoint nhận options gồm extensionPoint và factory.

Factory nhận ExtensionPointFactoryContext. Context này cung cấp reportModuleStartupFailure để báo lỗi khởi động gắn với module đã cung cấp extension.

Ví dụ khái quát:

```ts
import type { ExtensionPointFactoryContext } from '@backstage/backend-plugin-api';

type RegisteredSource = {
  source: ReleaseSource;
  context: ExtensionPointFactoryContext;
};

const registeredSources: RegisteredSource[] = [];

env.registerExtensionPoint({
  extensionPoint: releaseSourcesExtensionPoint,

  factory: context => ({
    addSource(source) {
      registeredSources.push({
        source,
        context,
      });
    },
  }),
});
```

Trong ví dụ này, registeredSources là một mảng có kiểu { source: ReleaseSource; context: ExtensionPointFactoryContext } được khai báo trong closure của register. Plugin có thể lưu context cùng provider. Nếu quá trình khởi tạo provider thất bại trong plugin init, plugin có thể báo lỗi cho module đã cung cấp provider:

```ts
import { assertError, ForwardedError } from '@backstage/errors';

for (const entry of registeredSources) {
  try {
    await initializeSource(entry.source);
  } catch (error: unknown) {
    assertError(error);

    entry.context.reportModuleStartupFailure({
      error: new ForwardedError(
        'Failed to initialize release source',
        error,
      ),
    });
  }
}
```

Cơ chế này hữu ích khi plugin quản lý nhiều extension độc lập và muốn quy lỗi đúng module. Nếu plugin chỉ cần lưu một danh sách provider đơn giản, overload registerExtensionPoint trực tiếp thường dễ đọc và ít phức tạp hơn.

## 9. Thiết kế extension point bền vững

Extension point là public API mà plugin phải duy trì. Một interface được công bố sẽ ảnh hưởng đến mọi module đang sử dụng nó.

Các nguyên tắc thiết kế:

### 9.1. Interface nhỏ và tập trung

Ưu tiên nhiều extension point nhỏ với ít method hơn một extension point lớn có nhiều chức năng không liên quan. Ví dụ, tách source registration khỏi result enrichment nếu hai trách nhiệm có vòng đời khác nhau.

### 9.2. Ưu tiên khả năng mở rộng dạng add-only

Module được cài đặt có chủ đích. Khi gỡ module, phần đóng góp của nó không còn được đăng ký. Vì vậy, extension point thường chỉ cần addSource hoặc addProcessor; không nhất thiết phải có removeSource.

### 9.3. Xác định rõ singleton hay multi-provider

Nếu nhiều module có thể đóng góp, dùng method addX và registry. Nếu chỉ một module được phép thay thế hành vi mặc định, dùng setX và throw error khi có nhiều module cố gắng đăng ký.

### 9.4. Có quy tắc lỗi và trùng ID

Định nghĩa cách xử lý duplicate ID, provider lỗi, provider không phản hồi và cấu hình thiếu. Không để module có thể âm thầm làm hỏng dữ liệu hoặc hành vi của module khác.

### 9.5. Versioning và breaking change

Nếu cần thay đổi interface theo cách không tương thích, nên deprecate extension point cũ và tạo extension point mới với ID khác, ví dụ release-insights.sources.v2. Không âm thầm thay đổi kiểu method đang được module bên ngoài sử dụng.

### 9.6. Không phơi bày implementation nội bộ

Export interface và reference cần thiết từ node library package. Không export Map nội bộ, database model hoặc class private của plugin chỉ để module có thể can thiệp trực tiếp.

### 9.7. Xem module là mã backend đáng tin cậy

Backend module chạy trong backend instance và có thể dùng các service được inject, bao gồm những service có quyền truy cập dữ liệu hoặc hệ thống bên ngoài. Extension point chỉ là hợp đồng để đăng ký implementation; nó không sandbox module và cũng không tự cấp authorization cho hành động mà provider thực hiện.

Chỉ cài module có nguồn gốc đã được review. Kiểm tra dependency, credential, network destination và quyền của provider. Plugin vẫn phải kiểm tra permission ở backend trước khi trả dữ liệu hoặc thực hiện side effect; không dựa vào việc module được cài đặt để mặc định mọi thao tác của nó đều được phép.

## 10. Extension point, configuration và plugin options

Không phải mọi tùy biến đều cần extension point.

| Cách mở rộng | Dùng khi | Ví dụ |
| --- | --- | --- |
| Static configuration | Tùy chỉnh giá trị hoặc bật/tắt hành vi có sẵn | Khoảng refresh, feature flag |
| Plugin options | Cấu hình instance plugin khi đăng ký backend | Chọn chế độ hoạt động hoặc default |
| Backend extension point | Cần module bổ sung implementation hoặc behavior | Thêm GitHub/GitLab release provider |
| Backend service | Cần năng lực dùng chung do backend cung cấp | Logger, database, HTTP router |
| Frontend extension | Thêm UI contribution trong Frontend System | Thêm tab hoặc page vào frontend app |

Extension point không phải cơ chế thay thế config. Nếu chỉ cần thay đổi URL hoặc khoảng thời gian refresh, cấu hình thường đơn giản hơn. Nếu cần đưa một implementation mới vào plugin mà không sửa plugin lõi, extension point phù hợp hơn.

Cũng không nhầm backend extension point với extension của frontend system. Hai cơ chế có API, lifecycle và mục đích khác nhau.

## 11. Kiểm thử plugin và module

Nên kiểm thử hai lớp:

1. Plugin khi không có module mở rộng.
2. Plugin khi module đã đăng ký extension implementation.

Backstage cung cấp startTestBackend và mock services trong @backstage/backend-test-utils. Một test integration có thể cài plugin cùng module như các feature trong backend test harness.

Ví dụ cấu trúc:

```ts
import { startTestBackend } from '@backstage/backend-test-utils';
import { releaseInsightsPlugin } from './plugin';
import { releaseInsightsGitHubModule } from '../module';

describe('release insights extensions', () => {
  it('loads a source contributed by a backend module', async () => {
    const { server } = await startTestBackend({
      features: [
        releaseInsightsPlugin,
        releaseInsightsGitHubModule,
      ],
    });

    expect(server).toBeDefined();
  });
});
```

Đoạn test này xác nhận plugin và module có thể cùng khởi động trong backend harness. Để kiểm tra response của route, test cần gửi credentials phù hợp với auth policy của HTTP router trong ứng dụng; không nên mở route production thành unauthenticated chỉ để làm test đơn giản.

Bổ sung các trường hợp kiểm thử:

- Không cài module nào: plugin vẫn khởi động và xử lý registry rỗng.
- Cài một module: provider xuất hiện đúng một lần.
- Cài hai module khác nhau: cả hai provider được nhận.
- Hai module đăng ký cùng ID: backend báo lỗi theo quy tắc đã thiết kế.
- Module init thất bại: lỗi được log hoặc báo về module phù hợp.
- Provider gọi API ngoài bị lỗi: plugin trả lỗi có kiểm soát.
- Module bị gỡ khỏi backend: provider không còn xuất hiện sau khi restart.

Test nên xác nhận cả contract của extension point và hành vi cuối cùng của plugin. Chỉ kiểm tra rằng module compile thành công chưa chứng minh provider được đăng ký hoặc được sử dụng.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Module không resolve được extension point | Plugin không đăng ký reference hoặc module trỏ sai ID | Kiểm tra createExtensionPoint và registerExtensionPoint |
| Module import được plugin nhưng lỗi duplicate package | Module phụ thuộc trực tiếp package backend plugin | Import extension point từ node library package |
| Plugin init không thấy provider | Module chưa được cài cùng backend hoặc init chưa đăng ký xong | Kiểm tra backend.add và module init promise |
| TypeScript không nhận extension point trong deps | Sai interface hoặc import reference không đúng | Kiểm tra generic type và package export |
| Provider bị đăng ký hai lần | Nhiều module dùng cùng ID | Thêm duplicate check và quy ước ID duy nhất |
| Extension point không hoạt động sau startup | Tiếp tục gọi extension point sau module init | Chỉ dùng extension point trong startup registration |
| Module mở rộng nhầm plugin | pluginId không khớp plugin sở hữu extension point | Dùng đúng pluginId của plugin đích |
| Provider lỗi làm plugin startup thất bại | Không phân loại startup error theo module | Cân nhắc factory-based extension point và reportModuleStartupFailure |
| Thay đổi interface làm module cũ compile lỗi | Breaking change không có versioning | Deprecate extension point cũ và tạo bản v2 |
| Dùng extension point cho một giá trị cấu hình đơn giản | Chọn sai cơ chế mở rộng | Dùng app-config hoặc plugin options |

## 13. Bài thực hành: bổ sung GitHub Release provider

**Bối cảnh:** DEVOPS_BACKSTAGE có plugin Release Insights hiển thị release mới nhất cho mỗi Component. Nhóm Platform Engineering muốn GitHub là provider đầu tiên; sau này các nhóm khác có thể thêm GitLab hoặc registry nội bộ mà không sửa plugin lõi.

**Nhiệm vụ:**

1. Tạo package node library chứa ReleaseInfo, ReleaseSource và ReleaseSourcesExtensionPoint.
2. Tạo releaseSourcesExtensionPoint bằng createExtensionPoint với ID release-insights.sources.
3. Export interface và reference từ node package.
4. Trong Release Insights plugin, gọi registerExtensionPoint và lưu provider vào Map.
5. Kiểm tra ID trùng trước khi thêm provider.
6. Trong plugin init, đọc registry và tạo router/service sử dụng các provider đã đăng ký.
7. Tạo backend module với pluginId release-insights và moduleId github-release-source.
8. Khai báo releaseSourcesExtensionPoint cùng rootConfig/logger trong deps của module.
9. Khởi tạo GitHubReleaseSource và gọi addSource trong module init.
10. Export module làm default export của package.
11. Cài plugin và module trong cùng backend instance.
12. Kiểm thử trường hợp không có module, có một module và có hai module.
13. Thử duplicate provider ID và xác nhận backend báo lỗi rõ ràng.
14. Ghi lại cách versioning extension point nếu interface cần thay đổi.

Mẫu ghi chép:

```markdown
# Backend Extension Point Design

Plugin:
- Plugin ID:
- Extension point ID:
- Node library package:

Contract:
- Provider interface:
- Extension point methods:
- Duplicate ID behavior:
- Error behavior:

Module:
- Module ID:
- Target plugin:
- Imported extension point:
- Core services used:
- Provider implementation:

Lifecycle:
- Module init completed:
- Plugin init reads registry:
- Behavior when no module is installed:

Validation:
- Empty registry:
- Single provider:
- Multiple providers:
- Duplicate provider:
- Provider initialization failure:

Compatibility:
- Extension point version:
- Deprecation plan:
- Internal owner:
```

### Tiêu chí tự đánh giá

- Tạo đúng extension point bằng createExtensionPoint.
- Plugin đăng ký implementation bằng registerExtensionPoint.
- Module tiêu thụ reference trong deps của registerInit.
- Module dùng đúng pluginId và moduleId.
- Extension point được export từ node library package.
- Plugin init chỉ đọc registry sau khi module init hoàn tất.
- Xử lý được duplicate ID và trường hợp không có provider.
- Hiểu factory-based extension point và module startup failure.
- Phân biệt backend extension point với config, service và frontend extension.

## 14. Kết nối với các năng lực DEVOPS_BACKSTAGE

Backend extension point giúp developer portal tích hợp nhiều hệ thống mà vẫn giữ được ranh giới trách nhiệm:

- **Software Catalog:** bổ sung entity provider, processor hoặc validator thông qua module.
- **Software Templates:** đăng ký custom action để tạo repository, cấu hình pipeline hoặc cấp tài nguyên.
- **TechDocs:** bổ sung reader, publisher hoặc nguồn tài liệu phù hợp với nền tảng nội bộ.
- **API Catalog:** bổ sung provider hoặc enrichment để đồng bộ metadata API.
- **CI/CD và cloud integration:** đăng ký provider cho GitHub, GitLab, Kubernetes, registry và deployment platform.
- **Identity và Permission:** mở rộng policy hoặc resource integration theo cơ chế được plugin công bố.
- **Platform governance:** tách plugin lõi khỏi module tích hợp theo từng nhóm và từng hệ thống.

Plugin công bố một hợp đồng nhỏ, module triển khai phần mở rộng và backend quản lý thứ tự khởi tạo. Mô hình này giúp DEVOPS_BACKSTAGE hỗ trợ nhiều môi trường tích hợp mà vẫn kiểm soát được dependency, versioning và trách nhiệm bảo trì.

## Tài liệu tham khảo

Tài liệu chính thức của Backstage:

- [Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/): định nghĩa, đăng ký, factory-based extension point và nguyên tắc thiết kế.
- [Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/): lifecycle của module, quan hệ với plugin và thứ tự init.
- [Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/): tạo backend plugin/module và ví dụ tích hợp extension point.
- [Backend Plugin Registration API](https://backstage.io/api/next/interfaces/_backstage_backend-plugin-api.index.BackendPluginRegistrationPoints.html): registerExtensionPoint và registerInit.
- [createExtensionPoint API](https://backstage.io/api/stable/functions/_backstage_backend-plugin-api.index.createExtensionPoint.html): tạo extension point reference.
- [Frontend Extensions](https://backstage.io/docs/frontend-system/architecture/extensions/): cơ chế extension riêng của Frontend System để phân biệt với backend extension point.
