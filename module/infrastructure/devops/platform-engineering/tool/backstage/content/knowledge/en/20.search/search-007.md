# Tùy chỉnh bộ lọc, loại kết quả và cách hiển thị

## 1. Mục tiêu của Search trong Backstage

Developer portal chỉ hữu ích khi người dùng tìm được đúng service, API, tài liệu và quy trình cần thiết. Khi Catalog có hàng trăm Component, API, Resource và System, TechDocs có nhiều runbook, còn các hệ thống DevOps lưu thêm pipeline hoặc bài hướng dẫn, một ô tìm kiếm chung giúp người dùng đi tới thông tin từ một điểm duy nhất.

Backstage Search cung cấp nền tảng tìm kiếm có thể mở rộng. Nó kết nối frontend Search với search backend và search engine; các plugin cung cấp dữ liệu qua collator; frontend cho phép lọc theo metadata, chọn loại kết quả và tùy chỉnh component hiển thị từng kết quả.

Trong module **DEVOPS_BACKSTAGE**, Search giúp developer tìm Software Catalog entities, API definitions, TechDocs, runbooks và nội dung DevOps được tích hợp. Bài này tập trung vào ba điểm tùy chỉnh mà người dùng nhìn thấy: **bộ lọc (filters), loại kết quả (result types) và renderer (result list items)**; đồng thời giải thích các thành phần backend cần thiết để các tùy chỉnh đó hoạt động.

## 2. Kiến trúc tổng quan: frontend, backend và search engine

Backstage Search không phải một search engine độc lập. Nó cung cấp lớp tích hợp để Backstage có thể dùng search engine phù hợp với quy mô và hạ tầng của tổ chức.

```mermaid
flowchart TD
    UI[Search Page / Search Modal] --> API[SearchApi]
    API --> BE[Search Backend]
    BE --> Q[Query Translator]
    Q --> ENG[(Search Engine)]
    COLL[Catalog / TechDocs / Custom Collators] --> IDX[IndexBuilder]
    DEC[Decorators / Transformers] --> IDX
    IDX --> ENG
    SCH[Scheduler] --> IDX
    ENG --> BE
    BE --> API
    API --> UI
```

| Thành phần | Vai trò |
| --- | --- |
| Search frontend | Nhận từ khóa, filter, result type; hiển thị danh sách và pagination |
| `SearchApi` | Gửi query từ frontend tới search backend |
| Search backend | Điều phối query và truy cập search engine |
| Search engine | Lưu index và thực hiện truy vấn |
| Collator | Thu thập tài liệu từ một nguồn và chuyển thành search documents |
| IndexBuilder | Chạy collators, xử lý stream và ghi documents vào engine |
| Decorator/Transformer | Bổ sung, biến đổi hoặc loại metadata/documents trong quá trình index |
| Scheduler | Lập lịch xây dựng lại index theo chu kỳ |
| Query translator | Chuyển query trừu tượng thành query cụ thể của engine |

Frontend filter chỉ có tác dụng nếu document trong index có field tương ứng và backend/engine hiểu query đó. Thêm một dropdown ở UI không tự tạo metadata hoặc làm nguồn dữ liệu mới xuất hiện trong kết quả.

## 3. Các khái niệm cốt lõi

| Khái niệm | Ý nghĩa | Ví dụ trong DEVOPS_BACKSTAGE |
| --- | --- | --- |
| Search document | Một đối tượng có thể tìm được; tối thiểu có `title`, `text`, `location` | Component, trang TechDocs, bài viết runbook |
| Document type | Nhóm/nguồn của document, thường là `type` của collator | `software-catalog`, `techdocs`, `runbooks` |
| Index | Tập hợp documents của một type | Index Catalog hoặc TechDocs |
| Collator | Đọc dữ liệu từ một nguồn và phát documents | Catalog collator, TechDocs collator, custom pipeline collator |
| Filter | Điều kiện giới hạn documents theo metadata | Owner, lifecycle, kind, environment |
| Result type filter | Chọn nguồn/loại document muốn xem | Chỉ xem API hoặc chỉ xem TechDocs |
| Result list item | Component hiển thị một kết quả | Catalog result card hoặc runbook result row |
| Decorator | Bổ sung hoặc thay đổi metadata trong lúc index | Gắn team tags hoặc mức ưu tiên |

Phân biệt `filter` và `type`: filter giới hạn documents theo field/giá trị; type chọn index hoặc nhóm document. Ví dụ, `type=techdocs` giới hạn kết quả ở tài liệu TechDocs, còn `owner=group:default/platform-team` chỉ lọc những document có owner tương ứng nếu collator đã index field đó.

## 4. Cài Search frontend

Với ứng dụng dùng **New Frontend System**, thêm hai package:

```bash
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
```

Sau khi cài, default feature discovery tự phát hiện Search plugin. Ứng dụng có trang `/search`, mục Search ở sidebar và Search modal theo cấu hình plugin.

Ví dụ tắt tracking kết quả trong `app-config.yaml`:

```yaml
app:
  extensions:
    - page:search:
        config:
          noTrack: true
```

`noTrack` điều khiển việc theo dõi analytics của Search page; nó không thay đổi indexing hoặc quyền đọc documents. Nếu muốn đổi page title hoặc route, hãy dùng extension configuration mà đúng phiên bản Search plugin hỗ trợ.

## 5. Cài Search frontend trong Classic Frontend System

Với ứng dụng dùng frontend classic, cài các package Search:

```bash
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
```

Thêm `SearchPage` vào `FlatRoutes` trong `packages/app/src/App.tsx` theo hướng dẫn của phiên bản plugin đang cài:

```tsx
import { SearchPage } from '@backstage/plugin-search';

// Trong FlatRoutes hiện có
<Route path="/search" element={<SearchPage />} />
```

Classic app thường tự xây bố cục Search page từ các component `SearchBar`, `SearchFilter`, `SearchResult`, `SearchResultPager` của `@backstage/plugin-search-react`. Không trộn extension IDs của New Frontend System với route/component registration của classic app.

## 6. Cài Search backend và các collator cơ bản

Search backend cần plugin xử lý query, một search engine và các collator cung cấp dữ liệu. Với Catalog và TechDocs, có thể cài các module:

```bash
yarn --cwd packages/backend add \
  @backstage/plugin-search-backend \
  @backstage/plugin-search-backend-module-catalog \
  @backstage/plugin-search-backend-module-techdocs
```

Đăng ký trong backend entrypoint:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
```

Hai collator này tạo index cho Catalog entities và TechDocs. Nếu ứng dụng đã có Search module hoặc các package được cài qua template, không đăng ký trùng. Hãy xác nhận backend plugin graph của đúng phiên bản Backstage trước khi thêm module.

## 7. Chọn search engine

Backstage hiện hỗ trợ các engine chính sau:

| Engine | Đặc điểm | Phù hợp |
| --- | --- | --- |
| Lunr | In-memory, ít cấu hình, đi kèm Search backend | Local development và thử nghiệm; không khuyến nghị production |
| PostgreSQL | Dùng PostgreSQL database hiện có của Backstage; Search yêu cầu PostgreSQL 12 trở lên | Tổ chức muốn giảm số dịch vụ phải vận hành và có lượng documents vừa phải |
| Elasticsearch / OpenSearch | Engine tìm kiếm chuyên dụng, có khả năng mở rộng và cấu hình query/index chi tiết | Portal lớn, nhiều nguồn dữ liệu hoặc cần scale độc lập |

Thêm module PostgreSQL:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-pg
```

```ts
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
```

Hoặc Elasticsearch/OpenSearch:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-elasticsearch
```

```ts
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-elasticsearch'));
```

Lựa chọn engine phụ thuộc lượng documents, tần suất index, hạ tầng vận hành, khả năng backup và yêu cầu truy vấn. Tài liệu Backstage hiện liệt kê Elasticsearch từ `8.19` trở lên và OpenSearch `1.x`/`2.x`; Elasticsearch 7.x không còn được hỗ trợ. Kiểm tra lại compatibility matrix trước khi nâng cấp engine.

## 8. Cấu hình loại kết quả và số kết quả mặc định

Search có thể đặt loại document mặc định và page limit ban đầu trong `app-config.yaml`:

```yaml
search:
  defaultType: 'software-catalog'
  query:
    pageLimit: 25
```

Các giá trị `pageLimit` được tài liệu plugin mô tả gồm `10`, `25`, `50` và `100`. Cấu hình này phản ánh initial state khi Search React components khởi tạo hoặc reset; nó không tự đặt giới hạn cứng cho mọi API request hoặc thay thế pagination ở backend.

Nếu muốn ưu tiên người dùng tìm service trước, có thể đặt `defaultType: software-catalog`. Nếu portal có nhiều tài liệu, hãy cân nhắc loại mặc định phù hợp và cho phép người dùng chuyển giữa Catalog, TechDocs và các loại document khác.

## 9. Phân biệt filter, result type và query term

Một truy vấn Search thường có ba nhóm điều kiện:

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Term | Người dùng đang tìm từ nào? | `payments timeout` |
| Filters | Chỉ lấy document có metadata nào? | Owner là Payments Team, lifecycle production |
| Types | Muốn tìm trong nguồn/nhóm document nào? | `software-catalog`, `techdocs`, `runbooks` |

Ví dụ:

```text
term = "payments timeout"
filters = { owner: ["group:default/payments-team"] }
types = ["techdocs"]
```

Query này tìm từ khóa trong nhóm TechDocs, giới hạn documents theo owner. Để hoạt động, TechDocs collator hoặc custom transformer phải đưa field owner vào documents và query translator/search engine phải hỗ trợ filter đó.

## 10. Tùy chỉnh bộ lọc trên New Frontend System

New Frontend System cho phép cài custom filter extensions bằng `SearchFilterBlueprint` và filter theo result type bằng `SearchFilterResultTypeBlueprint` từ `@backstage/plugin-search-react/alpha`.

Hai blueprint có mục đích khác nhau:

- `SearchFilterBlueprint`: thêm filter metadata/field để giới hạn kết quả, ví dụ owner, team, lifecycle hoặc environment.
- `SearchFilterResultTypeBlueprint`: tùy chỉnh filter chọn loại document/index, ví dụ Catalog, TechDocs hoặc runbooks.

Các blueprint này nằm trong entrypoint `/alpha`; API có thể thay đổi giữa các phiên bản. Hãy đọc type definitions và ví dụ của version đang pin để xác định component props, filter value và cách xuất extension. Sau khi tạo extension, export từ frontend plugin/module để Search tự phát hiện.

Ví dụ đăng ký filter component đã được viết trong ứng dụng:

```tsx
import { SearchFilterBlueprint } from '@backstage/plugin-search-react/alpha';
import { OwnerFilter } from './components/OwnerFilter';

export const OwnerSearchFilter = SearchFilterBlueprint.make({
  name: 'owner-filter',
  params: {
    component: OwnerFilter,
  },
});
```

`OwnerFilter` là React component nhận prop `className` do Search truyền vào. Component chịu trách nhiệm tạo UI và cập nhật search context theo contract của phiên bản `@backstage/plugin-search-react` đang dùng. Không giả định chỉ cần khai báo blueprint là backend tự có field `owner` trong index.

Result type filter khai báo biểu tượng, nhãn và giá trị type tương ứng với `type` mà collator phát ra:

```tsx
import { SearchFilterResultTypeBlueprint } from '@backstage/plugin-search-react/alpha';

export const RunbooksResultType = SearchFilterResultTypeBlueprint.make({
  name: 'runbooks',
  params: {
    icon: <span aria-hidden="true">📖</span>,
    name: 'Runbooks',
    value: 'runbooks',
  },
});
```

Export cả hai extension trong frontend module gắn với plugin ID `search`. Giá trị `value: 'runbooks'` phải trùng `type` của custom collator; nếu khác nhau, filter type sẽ không chọn đúng index.

## 11. Tùy chỉnh filter trong Classic Frontend System

Với classic frontend, có thể tự viết filter control dựa trên `useSearch` trong `@backstage/plugin-search-react`. Hook cung cấp `filters` và `setFilters` để đọc/cập nhật trạng thái filter.

Ví dụ component filter theo owner:

```tsx
import { useSearch } from '@backstage/plugin-search-react';

type OwnerFilterProps = { className: string };

export function OwnerFilter({ className }: OwnerFilterProps) {
  const { filters, setFilters } = useSearch();
  const selectedOwners = (filters.owner as string[] | undefined) ?? [];

  const toggleOwner = (owner: string) => {
    setFilters(previous => {
      const current = (previous.owner as string[] | undefined) ?? [];
      const next = current.includes(owner)
        ? current.filter(value => value !== owner)
        : [...current, owner];

      return { ...previous, owner: next };
    });
  };

  return (
    <div className={className}>
      <label>
        <input
          type="checkbox"
          checked={selectedOwners.includes('group:default/payments-team')}
          onChange={() => toggleOwner('group:default/payments-team')}
        />
        Payments Team
      </label>
      <label>
        <input
          type="checkbox"
          checked={selectedOwners.includes('group:default/platform-team')}
          onChange={() => toggleOwner('group:default/platform-team')}
        />
        Platform Team
      </label>
    </div>
  );
}
```

Đặt component bên trong `SearchContextProvider`/Search page để nó có search context. Khi filter thay đổi, query được thực thi lại và results cập nhật. Giữ nguyên các filter khác khi gọi `setFilters`; không ghi đè toàn bộ state nếu chỉ thay đổi một field.

## 12. Tùy chỉnh loại kết quả

Result type là `type` do collator gắn cho index/documents. Các built-in collators thường tạo type tương ứng với Catalog và TechDocs. Khi tạo custom collator, hãy chọn một type ổn định, ví dụ `runbooks` hoặc `deployment-guides`.

Result type filter giúp người dùng:

- Chỉ xem Software Catalog entities.
- Chỉ xem TechDocs pages.
- Chỉ xem runbooks hoặc deployment documents.
- Chuyển qua lại giữa API contracts, services và tài liệu hướng dẫn.

Trong frontend, state `types` có thể được thiết lập ban đầu bằng `SearchContextProvider`:

```tsx
const initialState = {
  term: 'payments',
  types: ['techdocs'],
  filters: {},
};

<SearchContextProvider initialState={initialState}>
  <SearchBar />
  <SearchResult />
</SearchContextProvider>
```

Trong New Frontend System, có thể thêm result type filter extension qua `SearchFilterResultTypeBlueprint`. Chỉ tạo filter type sau khi collator tương ứng đã được đăng ký và có documents trong index; nếu không, người dùng sẽ chọn một loại kết quả luôn rỗng.

## 13. Tùy chỉnh cách hiển thị kết quả bằng Result List Item

Search page tự động phát hiện result list item extensions từ plugin đã cài. Ví dụ Catalog plugin cung cấp `CatalogSearchResultListItem`, TechDocs plugin cung cấp `TechDocsSearchResultListItem`. Khi có custom collator, có thể viết renderer riêng để hiển thị icon, owner, trạng thái hoặc thông tin domain-specific.

New Frontend System dùng `SearchResultListItemBlueprint`:

```tsx
import { SearchResultListItemBlueprint } from '@backstage/plugin-search-react/alpha';

export const RunbookSearchResultListItem = SearchResultListItemBlueprint.make({
  name: 'runbook-result',
  params: {
    predicate: result => result.type === 'runbooks',
    component: async () => {
      const { RunbookResultItem } = await import('./components/RunbookResultItem');
      return RunbookResultItem;
    },
  },
});
```

Renderer chỉ được chọn khi `predicate` khớp result type. Nếu có nhiều renderer cùng khớp, extension đầu tiên phù hợp được sử dụng; renderer fallback không có predicate nên đặt sau các renderer chuyên biệt.

Đăng ký renderer trong frontend module:

```tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { RunbookSearchResultListItem } from './RunbookSearchResultListItem';

export const searchCustomizations = createFrontendModule({
  pluginId: 'search',
  extensions: [RunbookSearchResultListItem],
});
```

Và thêm module vào app:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import { searchCustomizations } from './search/searchModule';

const app = createApp({
  features: [searchCustomizations],
});

export default app.createRoot();
```

## 14. Thiết kế component kết quả dễ đọc

Một result list item nên trả lời nhanh bốn câu hỏi: kết quả là gì, thuộc nguồn nào, vì sao khớp và người dùng sẽ mở tới đâu.

Ví dụ component custom cho runbook:

```tsx
import { Link } from '@backstage/core-components';
import { SearchDocument } from '@backstage/plugin-search-common';
import { ReactNode } from 'react';

type RunbookResultItemProps = {
  icon?: ReactNode;
  result?: SearchDocument;
  rank?: number;
};

export function RunbookResultItem({ icon, result }: RunbookResultItemProps) {
  if (!result) return null;

  return (
    <div className="runbook-result">
      {icon}
      <div>
        <Link to={result.location}>{result.title}</Link>
        <p>{result.text}</p>
        <small>Runbook</small>
      </div>
    </div>
  );
}
```

`location` phải là URL/path mà người dùng được phép truy cập và được tạo từ nguồn tin cậy. Không render HTML tùy ý từ document text. Với kết quả dài, nên cắt snippet ở mức hiển thị và giữ title/link có thể truy cập bằng bàn phím.

## 15. Tạo Custom Collator để index nguồn dữ liệu mới

Nếu muốn tìm runbooks từ hệ thống quản lý vận hành, cần custom collator. Backstage khuyến nghị tạo module từ template:

```bash
yarn new --select search-collator-module
```

Scaffolder tạo package `search-backend-module-<name>` với backend module, collator factory và test. Module đăng ký collator vào `searchIndexRegistryExtensionPoint` cùng schedule.

Một collator triển khai `DocumentCollatorFactory`, khai báo `type`, cung cấp `getCollator()` và phát `IndexableDocument` qua async generator. Mỗi document tối thiểu cần `title`, `text`, `location`.

Ví dụ factory rút gọn:

```ts
import { LoggerService } from '@backstage/backend-plugin-api';
import { Config } from '@backstage/config';
import {
  DocumentCollatorFactory,
  IndexableDocument,
} from '@backstage/plugin-search-common';
import { Readable } from 'node:stream';

type Runbook = {
  id: string;
  title: string;
  body: string;
  owner: string;
};

export class RunbooksCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'runbooks';

  private constructor(
    private readonly baseUrl: string,
    private readonly logger: LoggerService,
  ) {}

  static fromConfig(config: Config, logger: LoggerService) {
    return new RunbooksCollatorFactory(
      config.getString('runbooks.baseUrl'),
      logger,
    );
  }

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    const response = await fetch(`${this.baseUrl}/runbooks`);
    if (!response.ok) {
      throw new Error(`Runbook API failed with HTTP ${response.status}`);
    }

    const runbooks = (await response.json()) as Runbook[];
    for (const runbook of runbooks) {
      yield {
        title: runbook.title,
        text: runbook.body,
        location: `/docs/runbooks/${encodeURIComponent(runbook.id)}`,
        owner: runbook.owner,
      };
    }
  }
}
```

Ví dụ minh họa hợp đồng collator; trong production cần thêm timeout, pagination, schema validation, credential handling, logging an toàn và xử lý cancellation theo API client của hệ thống nguồn. Với dữ liệu lớn, dùng cursor-based pagination và `yield` từng document thay vì tải toàn bộ records vào memory.

## 16. Đăng ký collator và cấu hình lịch index

Backend module kết nối collator với Search index registry. Một schedule mặc định có thể chạy mỗi 10 phút; có thể cấu hình trong `app-config.yaml`:

```yaml
runbooks:
  baseUrl: https://ops-api.internal.example

search:
  collators:
    runbooks:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { minutes: 15 }
        timeout: { minutes: 5 }
```

Backend module (rút gọn theo New Backend System):

```ts
import {
  coreServices,
  createBackendModule,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';
import { searchIndexRegistryExtensionPoint } from '@backstage/plugin-search-backend-node/alpha';

export const searchRunbooksModule = createBackendModule({
  pluginId: 'search',
  moduleId: 'runbooks-collator',
  register({ registerInit }) {
    registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
        scheduler: coreServices.scheduler,
        indexRegistry: searchIndexRegistryExtensionPoint,
      },
      async init({ config, logger, scheduler, indexRegistry }) {
        const scheduleConfig = config.getOptionalConfig('search.collators.runbooks.schedule');
        const schedule = scheduleConfig
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(scheduleConfig)
          : {
              initialDelay: { seconds: 3 },
              frequency: { minutes: 10 },
              timeout: { minutes: 15 },
            };

        indexRegistry.addCollator({
          schedule: scheduler.createScheduledTaskRunner(schedule),
          factory: RunbooksCollatorFactory.fromConfig(config, logger),
        });
      },
    });
  },
});
```

Đăng ký module vào backend entrypoint:

```ts
backend.add(searchRunbooksModule);
```

Đảm bảo `runbooks.baseUrl` là endpoint tin cậy do backend quản lý. Không để user-controlled search query biến thành URL nguồn mà collator truy cập.

## 17. Lọc documents tại collator và tùy chỉnh metadata

Có thể giới hạn Catalog collator chỉ index các entity cần thiết bằng `search.collators.catalog.filter`:

```yaml
search:
  collators:
    catalog:
      filter:
        kind: ['component', 'api']
        spec.lifecycle: production
```

Điều kiện trong cùng filter object được kết hợp bằng AND: entity phải là Component hoặc API và có lifecycle production.

Có thể dùng danh sách filter object để biểu diễn OR giữa các nhóm điều kiện:

```yaml
search:
  collators:
    catalog:
      filter:
        - kind: ['API']
          spec.type: openapi
        - kind: ['Component']
          spec.lifecycle: experimental
```

Ví dụ này index API loại OpenAPI hoặc Component lifecycle experimental. Cú pháp filter dựa trên `EntityFilterQuery`.

Nếu cần bổ sung dữ liệu vào document, có thể dùng `entityTransformer` trong `DefaultCatalogCollatorFactory` hoặc `DefaultTechDocsCollatorFactory`. Ví dụ gắn tags cho entity:

```ts
const catalogEntityTransformer = (entity: Entity) => ({
  ...defaultCatalogCollatorEntityTransformer(entity),
  text: `${entity.metadata.description ?? ''} ${entity.metadata.tags?.join(' ') ?? ''}`,
});
```

Lưu ý quan trọng: `authorization` và `location` không thể sửa qua `entityTransformer`; `location` chỉ được tùy chỉnh bằng `locationTemplate`. Không loại bỏ metadata authorization của document để làm kết quả “dễ thấy hơn”.

## 18. Decorators, ranking và highlight

Decorator nằm giữa collator stream và indexer. Nó có thể thêm metadata mà nguồn gốc không cung cấp, loại field không cần thiết, lọc documents hoặc bổ sung documents trong quá trình index.

Ví dụ về metadata có thể giúp cải thiện tìm kiếm:

- `owner`: nhóm chịu trách nhiệm.
- `tags`: domain như payments, security, platform.
- `lifecycle`: experimental, production hoặc deprecated.
- `serviceTier`: tier vận hành do hệ thống chuẩn cung cấp.
- `popularity`/`usage`: tín hiệu được tính từ dữ liệu vận hành đã kiểm chứng.

Chỉ dùng dữ liệu có nguồn gốc và ý nghĩa rõ ràng. Nếu thêm `boost`/ranking metadata, hãy đo chất lượng kết quả bằng truy vấn thực tế thay vì tăng trọng số tùy cảm tính.

Search có thể hiển thị phần text khớp từ khóa bằng highlighting. Mặc định phần khớp sử dụng HTML `<mark>`; có thể tùy chỉnh style trong unified theme, ví dụ làm chữ đậm hoặc gạch chân. Với PostgreSQL engine, `ts_headline` có thể ảnh hưởng hiệu năng; nếu gặp vấn đề, có thể tắt highlight qua `search.pg.highlightOptions.useHighlight: false`.

## 19. Lập lịch index và độ mới của kết quả

Backstage Search xây dựng lại index theo lịch. Catalog collator và TechDocs collator mặc định thường chạy mỗi 10 phút; custom collator có thể có lịch riêng.

Ví dụ Catalog chạy mỗi 6 giờ:

```yaml
search:
  collators:
    catalog:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { hours: 6 }
        timeout: { minutes: 3 }
```

Chọn tần suất theo tốc độ thay đổi nguồn dữ liệu:

- Catalog metadata ít thay đổi có thể chạy thưa hơn.
- TechDocs và runbooks vận hành có thể cần cập nhật thường xuyên hơn.
- Dữ liệu pipeline/deployment trạng thái nhanh có thể cần nguồn search khác hoặc UI chuyên biệt thay vì full index rebuild quá dày.

Khi Search backend chạy trên nhiều node, cần scheduler phân tán để phối hợp index jobs và tránh nhiều node rebuild cùng lúc. Với Lunr in-memory, nhiều backend node có thể giữ index khác nhau; không dùng cấu hình này cho production cluster.

## 20. Tìm kiếm trong một plugin hoặc trang riêng

Không phải mọi trải nghiệm tìm kiếm đều cần dùng toàn bộ Search page. Một plugin có thể tạo search nhỏ theo ngữ cảnh, ví dụ tìm runbook cho service đang mở.

`SearchContextProvider` khởi tạo trạng thái tìm kiếm; `SearchBar`, `SearchFilter` và `SearchResult` dùng context đó. Ví dụ tìm TechDocs cho một service:

```tsx
import {
  SearchContextProvider,
  useSearch,
} from '@backstage/plugin-search-react';
import { SearchBar, SearchResult } from '@backstage/plugin-search-react';

export function ServiceDocsSearch() {
  return (
    <SearchContextProvider
      initialState={{
        term: '',
        types: ['techdocs'],
        filters: { entityRef: ['component:default/payments-api'] },
      }}
    >
      <SearchBar />
      <SearchResult />
    </SearchContextProvider>
  );
}
```

Đây là ví dụ minh họa; field filter như `entityRef` phải có trong TechDocs documents/index và query engine phải hỗ trợ filter đó. Nếu field chưa được index, component vẫn render nhưng kết quả sẽ rỗng. Với trang chuyên biệt, có thể dùng `useSearch` để xây controls riêng và cập nhật `filters`, `types`, `term` mà vẫn dùng chung Search API.

## 21. Bảo mật và quyền truy cập kết quả

Search index có thể chứa metadata từ nhiều nguồn. Cần bảo đảm người dùng chỉ tìm và mở những nội dung họ được phép truy cập.

- Không index password, access token, private key, secret values hoặc dữ liệu cá nhân không cần thiết.
- Giữ metadata `authorization` do collator/backend tạo; không sửa nó qua `entityTransformer`.
- Không coi filter UI là cơ chế bảo vệ dữ liệu. Người dùng có thể gọi API trực tiếp; backend phải thực thi authorization.
- Custom collator cần áp dụng quyền đọc của nguồn dữ liệu khi tạo documents và location.
- Không tạo `location` trỏ tới URL không được kiểm soát hoặc resource mà user không có quyền truy cập.
- Kiểm tra quyền truy cập khi document được index và khi người dùng mở đích; quyền có thể thay đổi sau lần indexing.
- Dùng service credential tối thiểu khi collator đọc nguồn nội bộ; không log credential hoặc payload nhạy cảm.
- Cân nhắc dữ liệu nhạy cảm trong `text` và highlight snippet vì chúng có thể xuất hiện trực tiếp trong kết quả.

Search giúp tìm tài liệu; nó không thay thế authorization của Catalog, TechDocs, SCM hoặc hệ thống đích. Một link ẩn khỏi kết quả không đồng nghĩa resource đã được bảo vệ.

## 22. Troubleshooting Search

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `/search` không tồn tại | Search frontend chưa cài hoặc extension/page chưa được đăng ký | Kiểm tra package, feature discovery hoặc route classic |
| Không có Catalog results | Catalog collator chưa đăng ký hoặc index job lỗi | Kiểm tra backend module và collator logs |
| Không có TechDocs results | TechDocs collator chưa đăng ký, entity thiếu `techdocs-ref` hoặc site chưa publish | Kiểm tra Catalog annotation, TechDocs source và collator |
| Custom type không xuất hiện | Collator chưa đăng ký hoặc chưa chạy | Kiểm tra `indexRegistry.addCollator`, schedule và document `type` |
| Filter không làm thay đổi kết quả | Field không có trong index hoặc filter key/value sai | Kiểm tra document metadata và query context |
| Filter mới không xuất hiện | Frontend blueprint/module chưa được phát hiện | Kiểm tra export, plugin ID và alpha entrypoint |
| Renderer custom không được dùng | Predicate không khớp `result.type` | Đồng bộ type của collator và renderer |
| Renderer mặc định che renderer custom | Extension predicate/fallback ordering không đúng | Đặt renderer cụ thể trước fallback |
| Kết quả cũ | Collator schedule chưa chạy hoặc indexing fail | Kiểm tra lần index thành công gần nhất và schedule |
| Lunr kết quả khác giữa các pod | In-memory index không được chia sẻ | Chọn engine bền vững và scheduler phù hợp |
| PostgreSQL query chậm | Highlight `ts_headline` hoặc index/database chưa phù hợp | Đo query và cân nhắc tắt highlight |
| Elasticsearch bulk trả 429 | Batch size vượt khả năng cluster | Giảm `search.elasticsearch.batchSize` và kiểm tra thread pool |
| Không thấy kết quả vì filter collator | Entity bị loại bởi `search.collators.catalog.filter` | Kiểm tra AND/OR và giá trị kind/lifecycle |
| Link kết quả trả 404 | `location` sai hoặc nguồn đã bị xóa | Kiểm tra collator `location` và source of truth |

Thứ tự điều tra nên là **frontend extension → Search API/backend → engine → collator schedule → source documents → filters/type → renderer/location**. Với lỗi dữ liệu nhạy cảm, kiểm tra authorization trước khi thay đổi filter hoặc transformer.

## 23. Bài thực hành

Tùy chỉnh Search trong Backstage development environment:

1. Cài `@backstage/plugin-search` và `@backstage/plugin-search-react` trong frontend.
2. Cài Search backend cùng Catalog và TechDocs collators.
3. Chọn engine cho môi trường thử nghiệm; bắt đầu bằng Lunr local hoặc PostgreSQL đã cấu hình.
4. Mở `/search`, tìm Component và TechDocs để xác nhận hai nguồn mặc định đã được index.
5. Đặt `search.defaultType` và `search.query.pageLimit`, kiểm tra initial state.
6. Tạo filter Owner trong frontend; kiểm tra owner field có trong documents trước khi mong kết quả lọc hoạt động.
7. Thêm result type `runbooks` bằng custom collator đọc dữ liệu từ API thử nghiệm.
8. Đăng ký collator với schedule và xác nhận documents có `title`, `text`, `location`.
9. Tạo `SearchResultListItemBlueprint` có predicate `result.type === 'runbooks'`.
10. Tạo frontend module và thêm custom renderer vào app.
11. Tạo một result type filter để người dùng chọn Catalog, TechDocs hoặc Runbooks.
12. Dùng `entityTransformer` để bổ sung metadata không nhạy cảm; giữ nguyên authorization/location.
13. Thử thay đổi lịch collator và xác nhận thời gian dữ liệu cập nhật.
14. Thử một user không có quyền đọc tài liệu và xác nhận Search không làm lộ nội dung/đường dẫn bị cấm.
15. Ghi nhận truy vấn mẫu và kiểm tra chất lượng thứ tự kết quả.

Bảng ghi nhận:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Search frontend | `/search` và modal mở được | ... |
| Backend/engine | Query trả kết quả ổn định | ... |
| Catalog collator | Entity được index | ... |
| TechDocs collator | Trang tài liệu được index | ... |
| Custom filter | Owner/lifecycle filter hoạt động | ... |
| Result type | Chọn `runbooks` chỉ hiển thị runbook | ... |
| Custom renderer | Result type được hiển thị bằng component riêng | ... |
| Schedule | Index cập nhật theo tần suất cấu hình | ... |
| Security | Không lộ dữ liệu user không được phép đọc | ... |

## 24. Checklist và tiêu chí hoàn thành

Trước khi đưa Search customization vào portal, hãy xác nhận:

- [ ] Search frontend và `SearchApi` được cài đúng theo frontend system.
- [ ] Search backend có search engine được cấu hình phù hợp môi trường.
- [ ] Catalog và TechDocs collators được đăng ký nếu cần tìm hai nguồn này.
- [ ] Mỗi custom collator có type ổn định và document tối thiểu gồm `title`, `text`, `location`.
- [ ] Collator xử lý pagination, timeout, lỗi nguồn và logging an toàn.
- [ ] Schedule phù hợp với tốc độ thay đổi nguồn; indexing job không chồng lấn.
- [ ] Chọn engine production phù hợp; không dùng Lunr in-memory cho production cluster.
- [ ] Filter frontend khớp field thực sự được index và query translator hỗ trợ.
- [ ] Phân biệt filter metadata với result type filter.
- [ ] New Frontend System dùng đúng `SearchFilterBlueprint`, `SearchFilterResultTypeBlueprint` và `SearchResultListItemBlueprint` của phiên bản cài.
- [ ] Classic frontend dùng Search context/components và giữ filter state hiện có.
- [ ] Custom renderer predicate khớp `result.type`; fallback renderer được đặt sau.
- [ ] Custom transformer không thay đổi `authorization` hoặc `location`; location chỉ qua `locationTemplate`.
- [ ] Highlight, page limit và result ranking được đánh giá bằng truy vấn thực tế.
- [ ] Không index secret hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Backend thực thi authorization; filter UI không được xem là ranh giới bảo mật.
- [ ] Link `location` của mỗi result trỏ tới resource hợp lệ và có kiểm soát quyền.
- [ ] Đã kiểm tra lịch index, stale results, engine performance và lỗi collator.

Người học hoàn thành chủ đề **Tìm kiếm — Tùy chỉnh bộ lọc, loại kết quả và cách hiển thị** khi có thể giải thích Search architecture, cấu hình engine/collators, thiết kế filter theo metadata, phân biệt result type, tạo custom result renderer và mở rộng nguồn dữ liệu bằng collator. Đây là kỹ năng giúp **DEVOPS_BACKSTAGE** biến Catalog, TechDocs và dữ liệu DevOps thành một trải nghiệm tìm kiếm thống nhất, dễ mở rộng và có kiểm soát quyền truy cập.

## Tài liệu tham khảo

- [Backstage — Search Overview](https://backstage.io/docs/features/search/)
- [Backstage — Getting Started with Search](https://backstage.io/docs/features/search/getting-started/)
- [Backstage — Search Concepts](https://backstage.io/docs/features/search/concepts/)
- [Backstage — Search Engines](https://backstage.io/docs/features/search/search-engines/)
- [Backstage — Collators](https://backstage.io/docs/features/search/collators/)
- [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/)
- [Backstage — Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/)
- [Backstage — Integrating Search into a Plugin](https://backstage.io/docs/plugins/integrating-search-into-plugins/)
