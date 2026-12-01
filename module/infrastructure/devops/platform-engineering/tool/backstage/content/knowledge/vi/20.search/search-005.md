# Thiết lập lịch cập nhật và kiểm tra độ mới chỉ mục

## Mục tiêu học tập

Sau bài học thuộc chương **Tìm kiếm**, bạn có thể:

1. Giải thích cách Backstage Search thu thập dữ liệu và tạo chỉ mục.
2. Phân biệt lịch cập nhật của Catalog, TechDocs và custom collator.
3. Cấu hình `frequency`, `timeout`, `initialDelay` và `scope` trong scheduler.
4. Chọn search engine phù hợp với quy mô và cách triển khai backend.
5. Theo dõi lần chạy, thời lượng, lỗi và thời điểm cập nhật gần nhất của collator.
6. Ước lượng độ trễ từ lúc dữ liệu nguồn thay đổi đến lúc tìm kiếm thấy kết quả mới.
7. Xử lý chỉ mục lỗi thời, task timeout, indexing chậm và tình trạng không đồng nhất giữa các backend node.

Trong mô-đun **DEVOPS_BACKSTAGE**, Search giúp developer tìm Component, API, tài liệu TechDocs và nội dung từ các hệ thống DevOps. Dữ liệu trong Catalog hoặc repository có thể thay đổi liên tục, trong khi Search cần thời gian thu thập, xây dựng và công bố chỉ mục. Vì vậy, vận hành Search cần một lịch refresh phù hợp và cách đo độ mới có thể kiểm chứng.

## 1. Độ mới của chỉ mục là gì?

Độ mới của chỉ mục (index freshness) thể hiện khoảng thời gian giữa lúc dữ liệu nguồn thay đổi và lúc nội dung mới có thể được tìm thấy trong Backstage Search.

Ví dụ:

- 09:00, nhóm Platform cập nhật mô tả của Component `invoice-api` trong Catalog.
- 09:05, Catalog collator bắt đầu chạy.
- 09:07, chỉ mục Catalog mới được ghi thành công.
- 09:08, developer tìm `invoice-api` và thấy mô tả mới.

Trong ví dụ này, độ trễ quan sát được là khoảng 8 phút kể từ khi dữ liệu nguồn thay đổi. Nếu pipeline TechDocs publish tài liệu lúc 09:00 nhưng TechDocs collator chỉ chạy lúc 09:20 và hoàn tất lúc 09:25, kết quả tìm kiếm nội dung tài liệu có thể chậm hơn trang TechDocs đang mở.

Độ trễ tổng thể có thể được phân tích thành:

`Search freshness delay = source propagation + schedule wait + collation/indexing duration + visibility/cache delay`

Trong đó:

- **Source propagation:** thời gian để dữ liệu mới có mặt ở hệ thống mà collator đọc, ví dụ Catalog API hoặc storage TechDocs.
- **Schedule wait:** thời gian chờ đến lần chạy collator tiếp theo.
- **Collation/indexing duration:** thời gian lấy dữ liệu, chuyển thành documents và ghi chỉ mục.
- **Visibility/cache delay:** thời gian để chỉ mục mới có thể được truy vấn và các cache liên quan hết hạn.

Không nên đồng nhất thời gian chạy task với độ trễ freshness. Một task có thể chạy rất nhanh nhưng bắt đầu ngay trước khi source cập nhật; hoặc task đã thành công nhưng người dùng vẫn truy vấn nhầm index cũ do cấu hình engine, cache hay backend node.

## 2. Search indexing hoạt động như thế nào?

Backstage Search là lớp tích hợp giữa giao diện Search, dữ liệu từ các plugin và một search engine. Nó không tự biết nội dung nào cần tìm; mỗi nguồn dữ liệu cần một collator cung cấp documents.

```mermaid
flowchart LR
  CAT["Software Catalog"]
  DOCS["TechDocs storage"]
  EXT["External systems"]
  C1["Catalog collator"]
  C2["TechDocs collator"]
  C3["Custom collator"]
  SCH["Scheduler"]
  IDX["Index builder"]
  ENG[("Search engine<br/>Postgres / Elasticsearch / OpenSearch")]
  API["Search backend API"]
  UI["Search UI"]
  CAT --> C1
  DOCS --> C2
  EXT --> C3
  SCH --> C1
  SCH --> C2
  SCH --> C3
  C1 --> IDX
  C2 --> IDX
  C3 --> IDX
  IDX --> ENG
  UI --> API
  API --> ENG
```

Các thành phần có trách nhiệm riêng:

| Thành phần | Vai trò |
| --- | --- |
| **Search engine** | Lưu trữ và thực thi truy vấn trên documents đã index |
| **Collator** | Đọc một nguồn dữ liệu và chuyển mỗi mục thành document có thể tìm kiếm |
| **Decorator** | Bổ sung, lọc hoặc biến đổi metadata trong luồng indexing |
| **Index builder** | Điều phối collator và ghi documents vào search engine |
| **Scheduler** | Kích hoạt quá trình indexing theo lịch và điều phối lần chạy |
| **Search backend** | Nhận query từ frontend, chuyển query sang search engine và trả kết quả |
| **Search frontend** | Nhập từ khóa, hiển thị kết quả, filter và pagination |

Một document tối thiểu có `title`, `text` và `location`. Collator có thể cung cấp thêm metadata như loại tài liệu, entity reference, owner hoặc các trường phục vụ filter. Mỗi collator chịu trách nhiệm cho một loại document/index riêng.

### Backstage sử dụng scheduled bulk indexing

Backstage Search hiện duy trì chỉ mục bằng cách **xây dựng lại index theo lịch**. Mỗi collator có thể có chu kỳ riêng tùy tần suất thay đổi của nguồn dữ liệu. Kiến trúc Search tập trung vào scheduled, bulk index management; không nên giả định Catalog event hoặc một lần publish TechDocs sẽ tự động cập nhật chỉ mục Search theo kiểu incremental/event-driven.

Điều này dẫn đến hai hệ quả vận hành:

1. Muốn dữ liệu xuất hiện nhanh hơn, điều chỉnh lịch của đúng collator hoặc kích hoạt task theo cơ chế được hỗ trợ.
2. Muốn tránh tải quá lớn, cần đo thời gian full refresh và chọn tần suất phù hợp với quy mô dữ liệu.

Lịch Search là một lớp độc lập. Ví dụ Catalog ingestion có thể cập nhật entity gần như ngay lập tức, nhưng Search Catalog collator vẫn đợi đến lần chạy tiếp theo mới đưa metadata mới vào index.

## 3. Chọn search engine trước khi thiết kế lịch

Lịch refresh không thể bù cho search engine không phù hợp với quy mô triển khai. Backstage hiện có ba lựa chọn chính:

| Engine | Đặc điểm | Khuyến nghị vận hành |
| --- | --- | --- |
| Lunr | In-memory, cấu hình đơn giản, phù hợp phát triển local | Không khuyến nghị cho production; dữ liệu index nằm trong bộ nhớ từng process |
| PostgreSQL | Search engine module do cộng đồng duy trì, dùng database PostgreSQL đã có của Backstage và phù hợp hàng chục nghìn documents theo tài liệu hiện hành | Lựa chọn hợp lý nếu muốn tránh vận hành thêm search cluster; yêu cầu PostgreSQL 12 trở lên |
| Elasticsearch / OpenSearch | Search cluster chuyên dụng, có cấu hình bulk indexing, alias và khả năng mở rộng riêng | Phù hợp khi cần search cluster chuyên biệt; kiểm tra phiên bản và tài nguyên shard/index |

Tài liệu Backstage hiện liệt kê Elasticsearch từ 8.19 trở lên và OpenSearch 1.x/2.x là các phiên bản được hỗ trợ. Elasticsearch 7.x không còn được hỗ trợ. Hãy kiểm tra compatibility matrix đúng phiên bản Backstage trước khi nâng cấp engine.

### Cấu hình PostgreSQL search engine

Nếu Backstage đã dùng PostgreSQL làm database, có thể thêm module search Postgres:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-pg @backstage/plugin-search-backend-module-catalog @backstage/plugin-search-backend-module-techdocs
```

Đăng ký các module trong backend:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
```

Module Postgres sử dụng database manager của Backstage. Tài liệu Search liệt kê Postgres là lựa chọn community-supported; search Postgres cần PostgreSQL 12 trở lên. Nếu bật highlighting mà `ts_headline` ảnh hưởng hiệu năng, có thể cân nhắc tắt `search.pg.highlightOptions.useHighlight` sau khi đo tải và xác nhận ảnh hưởng đến trải nghiệm kết quả.

### Cấu hình Elasticsearch / OpenSearch

Cài module:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-elasticsearch
```

Ví dụ kết nối OpenSearch:

```yaml
search:
  elasticsearch:
    provider: opensearch
    node: https://search.internal.example
    auth:
      username: ${SEARCH_USERNAME}
      password: ${SEARCH_PASSWORD}
```

Với Elastic Cloud, có thể dùng Cloud ID và thông tin xác thực. Với AWS OpenSearch, cấu hình provider tương ứng và dùng credential chain/identity của môi trường. Không commit password hoặc API key vào repository.

Nếu bulk indexing gặp `429 Too Many Requests` do thread pool hoặc tài nguyên cluster hạn chế, giảm `search.elasticsearch.batchSize` rồi theo dõi lại throughput. Giá trị mặc định hiện hành là 1000; ví dụ giảm xuống 100:

```yaml
search:
  elasticsearch:
    batchSize: 100
```

Không chọn batch size chỉ dựa vào số lượng document. Cần đo CPU, memory, bulk latency, số shard và tỷ lệ lỗi của cluster.

## 4. Các collator tích hợp sẵn

Backstage cung cấp collator cho Software Catalog và TechDocs. Các module này có thể được thêm vào backend riêng biệt và được cấu hình lịch độc lập.

### Catalog collator

Catalog collator thu thập entities từ Software Catalog. Theo tài liệu hiện hành, lịch mặc định là mỗi 10 phút. Có thể giới hạn entity được index bằng `search.collators.catalog.filter`.

Ví dụ chỉ index Component production và API:

```yaml
search:
  collators:
    catalog:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { minutes: 10 }
        timeout: { minutes: 15 }
      filter:
        - kind: ['Component']
          spec.lifecycle: production
        - kind: ['API']
```

Danh sách filter trong ví dụ là các nhánh điều kiện OR; trong mỗi nhánh, các thuộc tính được kết hợp theo AND. Ví dụ này index Component có lifecycle production hoặc mọi API. Dùng `EntityFilterQuery` để thiết kế filter phức tạp và kiểm tra kỹ vì filter có thể khiến một entity không xuất hiện trong Search dù entity vẫn tồn tại trong Catalog.

### TechDocs collator

TechDocs collator index tài liệu TechDocs của các entity trong Catalog. Theo mặc định, collator chỉ xem xét entity có annotation `backstage.io/techdocs-ref`. Lịch mặc định cũng là mỗi 10 phút.

Ví dụ đặt lịch 30 phút:

```yaml
search:
  collators:
    techdocs:
      schedule:
        initialDelay: { seconds: 120 }
        frequency: { minutes: 30 }
        timeout: { minutes: 25 }
```

Khi CI/CD publish site TechDocs, Search không nhất thiết được refresh ngay tại thời điểm publish. TechDocs page có thể đã hiển thị nội dung mới trong khi kết quả tìm kiếm nội dung vẫn dùng index của lần chạy trước. Hãy đưa độ trễ này vào freshness target của portal.

### Vì sao nên đặt lịch riêng?

Catalog metadata thường nhỏ và thay đổi thường xuyên; TechDocs có thể gồm nhiều trang, ảnh và nội dung lớn. Đặt cùng một tần suất cho tất cả collator có thể làm tăng tải không cần thiết hoặc khiến nguồn quan trọng cập nhật quá chậm.

| Loại dữ liệu | Chu kỳ khởi điểm tham khảo | Lý do |
| --- | --- | --- |
| Catalog | 5–10 phút | Metadata owner, lifecycle, tên và mô tả có thể thay đổi thường xuyên |
| TechDocs | 15–30 phút | Nội dung thường được publish theo pipeline và có thể lớn hơn Catalog |
| FAQ/ADR/knowledge base nội bộ | 30–60 phút | Phụ thuộc tần suất cập nhật nguồn |
| Dữ liệu ít thay đổi | 2–6 giờ hoặc cron | Giảm số lần full refresh |

Đây là điểm bắt đầu để đo, không phải SLA mặc định của Backstage. Hãy điều chỉnh theo freshness target, p95 thời gian chạy và tải nguồn dữ liệu thực tế.

## 5. Thiết kế schedule: frequency, timeout, initialDelay và scope

Backstage dùng `SchedulerServiceTaskRunner` để chạy collator theo lịch. Một schedule có các thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa | Cách chọn |
| --- | --- | --- |
| `frequency` | Chu kỳ dự kiến giữa các lần chạy | Chọn theo freshness target và thời gian full refresh |
| `timeout` | Thời gian tối đa một lần chạy được phép kéo dài trước khi bị coi là timeout | Lớn hơn p95/p99 runtime hợp lý, có khoảng dự phòng |
| `initialDelay` | Thời gian chờ trước lần chạy đầu tiên của mỗi worker | Dùng để backend ổn định và tránh dồn tác vụ nặng ngay khi khởi động |
| `scope` | Phạm vi điều phối chạy task giữa các worker | Dùng `global` cho một lần refresh trên cả cluster; chỉ dùng `local` khi thật sự cần mỗi node chạy riêng |

`frequency` có thể khai báo bằng duration, ISO duration hoặc cron expression. Với task định kỳ, scheduler cố gắng tránh các lần chạy chồng lấn. Nếu runtime dài hơn frequency, lần chạy tiếp theo có thể bị lùi đến khi lần trước hoàn tất. `timeout` là ngưỡng để task bị coi là quá hạn và được giải phóng cho lần thử tiếp theo; không nên đặt quá ngắn vì một lần indexing bình thường có thể bị đánh dấu timeout.

Ví dụ đặt Catalog refresh mỗi 10 phút, TechDocs mỗi 30 phút:

```yaml
search:
  collators:
    catalog:
      schedule:
        initialDelay: { seconds: 60 }
        frequency: { minutes: 10 }
        timeout: { minutes: 20 }
        scope: global
    techdocs:
      schedule:
        initialDelay: { seconds: 120 }
        frequency: { minutes: 30 }
        timeout: { minutes: 45 }
        scope: global
```

Đây là ví dụ cấu hình, không phải giá trị áp dụng cho mọi deployment. Đo runtime trên dữ liệu thực tế trước khi chốt `timeout`. Nếu TechDocs index mất 35 phút ở p95, timeout 20 phút sẽ gây timeout lặp lại và làm index khó cập nhật.

### Tránh dồn nhiều collator vào cùng thời điểm

Nếu Catalog, TechDocs và custom collator đều bắt đầu ngay sau khi backend khởi động, chúng có thể cùng tải Catalog API, storage và search engine. Có thể đặt `initialDelay` khác nhau để giãn thời điểm khởi chạy:

| Collator | Initial delay minh họa | Frequency |
| --- | --- | --- |
| Catalog | 30 giây | 10 phút |
| TechDocs | 2 phút | 30 phút |
| Blog posts | 4 phút | 1 giờ |

`initialDelay` áp dụng cho từng worker. Với task có `scope: global`, worker khác trong cluster vẫn có thể thực hiện task trong khi một worker mới đang chờ initial delay. Đây không phải cơ chế pause toàn cluster.

### Chọn scope khi có nhiều backend node

- `global` là mặc định. Scheduler cố gắng chỉ cho một worker trong cluster chạy task tại một thời điểm. Dùng cho collator đọc nguồn dùng chung và ghi một search index dùng chung.
- `local` không khóa giữa các host. Mỗi host chạy task theo cadence riêng, nhưng không chạy chồng lấn trên cùng host. Chỉ chọn khi mỗi host có index độc lập và cần refresh riêng.

Với Postgres hoặc Elasticsearch/OpenSearch dùng chung, thường chọn `global` để tránh nhiều backend node cùng full-refresh một loại index. Không đổi sang `local` chỉ để làm chỉ mục cập nhật nhanh hơn; điều đó có thể nhân tải lên source API và search engine.

### Lưu ý riêng cho Lunr

Lunr giữ index trong bộ nhớ process. Khi có nhiều Search backend node, một scheduler phân tán kiểu `global` có thể chỉ refresh index của một node trong khi các node khác giữ index riêng cũ hoặc rỗng. Tài liệu Getting Started khuyến nghị dùng một `SchedulerServiceTaskRunner` không phân tán cho trường hợp Lunr nhiều node, hoặc dùng một database/search engine không phân tán phù hợp như SQLite theo hướng dẫn. Với production, Backstage khuyến nghị dùng Postgres hoặc Elasticsearch/OpenSearch thay cho Lunr.

## 6. Lập lịch cho custom collator

Khi cần tìm kiếm nội dung từ hệ thống nội bộ như FAQ, ADR, knowledge base hoặc dữ liệu vận hành, có thể tạo custom collator module. Backstage có template để sinh cấu trúc ban đầu:

```bash
yarn new --select search-collator-module
```

Template tạo một backend module và một collator factory. Backend module đăng ký collator vào Search index registry và đọc schedule từ `app-config.yaml`. Factory lấy dữ liệu nguồn và yield các `IndexableDocument`.

Ví dụ cấu hình schedule cho nguồn blog:

```yaml
blogPosts:
  baseUrl: https://engineering.example.internal
search:
  collators:
    blogPosts:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { hours: 1 }
        timeout: { minutes: 20 }
        scope: global
```

Module có thể đọc schedule và đăng ký collator như sau:

```ts
import {
  coreServices,
  createBackendModule,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';
import { searchIndexRegistryExtensionPoint } from '@backstage/plugin-search-backend-node/alpha';
import { BlogPostsCollatorFactory } from './collator/BlogPostsCollatorFactory';

const DEFAULT_SCHEDULE = {
  frequency: { minutes: 10 },
  timeout: { minutes: 15 },
  initialDelay: { seconds: 3 },
};

export const searchModuleBlogPosts = createBackendModule({
  pluginId: 'search',
  moduleId: 'blog-posts-collator',
  register({ registerInit }) {
    registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
        scheduler: coreServices.scheduler,
        indexRegistry: searchIndexRegistryExtensionPoint,
      },
      async init({ config, logger, scheduler, indexRegistry }) {
        const scheduleConfig = config.getOptionalConfig(
          'search.collators.blogPosts.schedule',
        );
        const schedule = scheduleConfig
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(scheduleConfig)
          : DEFAULT_SCHEDULE;

        indexRegistry.addCollator({
          schedule: scheduler.createScheduledTaskRunner(schedule),
          factory: BlogPostsCollatorFactory.fromConfig(config, { logger }),
        });
      },
    });
  },
});
```

Đăng ký module này trong backend app bằng `backend.add(import('@internal/plugin-search-backend-module-blog-posts'))`. `searchIndexRegistryExtensionPoint` thuộc API alpha của Search backend node ở tài liệu hiện hành; cần kiểm tra API và package version trong Backstage app trước khi dùng.

### Yêu cầu đối với document

Factory triển khai `DocumentCollatorFactory`. Mỗi document cần tối thiểu:

- `title`: tiêu đề kết quả.
- `text`: nội dung được tìm kiếm.
- `location`: URL hoặc đường dẫn mà người dùng có thể mở.

Ví dụ:

```ts
yield {
  title: post.title,
  text: post.body,
  location: '/blog-posts/' + post.id,
};
```

Không đưa secret, token, nội dung chỉ dành cho operator hoặc thông tin cá nhân không được phép tìm kiếm vào document. Nếu nguồn có hàng nghìn mục, dùng cursor-based pagination trong async generator thay vì tải toàn bộ dữ liệu vào memory. Kiểm tra HTTP status, timeout và rate limit của nguồn; nếu fetch lỗi giữa chừng, để lần chạy báo lỗi rõ ràng và giữ khả năng retry.

## 7. Kiểm tra trạng thái scheduler và kích hoạt refresh

Backstage Scheduler Service cung cấp REST API để xem trạng thái task của từng plugin. Với Search backend, base URL thường là `/api/search`.

### Liệt kê task của Search

Gửi request:

```bash
curl https://backstage.example.com/api/search/.backstage/scheduler/v1/tasks
```

Trong response, tìm task thuộc plugin `search` tương ứng với collator cần kiểm tra. Không nên đoán `taskId` theo tên hiển thị; hãy lấy đúng ID do backend trả về.

Các trường hữu ích:

| Trường | Ý nghĩa |
| --- | --- |
| `taskId` | ID task đã đăng ký |
| `pluginId` | Plugin sở hữu task, ví dụ `search` |
| `scope` | `global` hoặc `local` |
| `settings.cadence` | Chu kỳ hoặc cron expression |
| `settings.initialDelayDuration` | Độ trễ ban đầu |
| `settings.timeoutAfterDuration` | Ngưỡng timeout |
| `taskState.status` | `idle` hoặc `running` |
| `taskState.startedAt` | Thời điểm lần chạy hiện tại bắt đầu |
| `taskState.startsAt` | Thời điểm dự kiến chạy tiếp khi task idle |
| `taskState.lastRunEndedAt` | Thời điểm lần chạy gần nhất kết thúc |
| `taskState.lastRunError` | Lỗi của lần chạy gần nhất, nếu có |
| `workerState.status` | Worker đang chờ, chạy hoặc idle |

Nếu `lastRunError` có giá trị, không chỉ tăng frequency để thử lại. Trước hết xác định lỗi nguồn, timeout, quyền truy cập hay search engine.

### Kích hoạt task ngay

Khi cần kiểm tra sau khi sửa cấu hình hoặc muốn refresh trước kỳ chạy tiếp theo, có thể trigger task:

```bash
curl -X POST "https://backstage.example.com/api/search/.backstage/scheduler/v1/tasks/<taskId>/trigger"
```

Thay `<taskId>` bằng ID lấy từ danh sách task. Nếu ID chứa ký tự đặc biệt như dấu hai chấm, URL-encode trước khi đưa vào path. Scheduler có thể trả:

- `200 OK`: yêu cầu trigger được chấp nhận.
- `404 Not Found`: task ID không tồn tại trong plugin.
- `409 Conflict`: task đang chạy và không thể trigger thêm lần nữa.

Trigger chỉ khởi động lần chạy; cần theo dõi task đến khi kết thúc và xác minh kết quả tìm kiếm. Không coi phản hồi `200` là bằng chứng index đã refresh thành công.

### Dùng lịch manual cho tác vụ có kiểm soát

Scheduler hỗ trợ `frequency: { trigger: 'manual' }` cho task chỉ chạy khi được trigger. Cách này có thể hữu ích với nguồn dữ liệu ít thay đổi hoặc quy trình reindex có kiểm soát, nhưng không phù hợp nếu yêu cầu freshness tự động. Hãy xác nhận collator và phiên bản Backstage đang dùng chấp nhận schedule manual trước khi áp dụng.

## 8. Đo độ mới và đặt freshness target

Backstage Scheduler API cung cấp trạng thái lần chạy, thời điểm kết thúc và lỗi. Nó không tự cung cấp một chỉ số chung có thể đại diện cho độ trễ từ source update đến kết quả Search của mọi collator. Đội Platform nên kết hợp scheduler state với timestamp từ nguồn và một truy vấn kiểm tra.

### Các mốc thời gian nên thu thập

| Mốc | Nguồn đo | Mục đích |
| --- | --- | --- |
| `source_updated_at` | Catalog entity, TechDocs publish pipeline hoặc API nguồn | Khi dữ liệu gốc thay đổi |
| `collation_started_at` | Log/metric của collator hoặc scheduler task | Khi bắt đầu đọc dữ liệu |
| `indexing_completed_at` | Log/metric sau khi index ghi thành công | Khi lần refresh hoàn tất |
| `query_visible_at` | Synthetic search hoặc kiểm tra thủ công | Khi kết quả mới thực sự truy vấn được |

Từ đó tính:

- **Schedule lag:** `collation_started_at - source_updated_at`.
- **Indexing duration:** `indexing_completed_at - collation_started_at`.
- **End-to-end freshness:** `query_visible_at - source_updated_at`.

Nếu source không có timestamp tin cậy, tạo một canary record với giá trị duy nhất và thời điểm cập nhật. Ví dụ, thay đổi mô tả entity thành một chuỗi có timestamp, sau đó truy vấn chuỗi đó bằng Search API/UI và ghi lại thời gian xuất hiện. Không dùng timestamp của lần chạy task làm đại diện tuyệt đối cho source update.

### Chọn freshness target

Ví dụ target vận hành cho portal:

| Nguồn | Freshness target minh họa | Cách kiểm tra |
| --- | --- | --- |
| Catalog metadata | 15 phút | Canary Component hoặc timestamp cập nhật do source cung cấp |
| TechDocs content | 45 phút | Publish trang canary, truy vấn một cụm từ chỉ có trong bản mới |
| FAQ/ADR nội bộ | 2 giờ | Canary record ở custom collator |

Đây là SLO do tổ chức lựa chọn, không phải cam kết mặc định của Backstage. Nếu collator chạy mỗi 30 phút và mất 10 phút để hoàn tất, target 5 phút là không khả thi với lịch đó.

Một cách ước lượng ban đầu cho giới hạn bình thường là:

`freshness budget ≈ frequency + p95 indexing duration + visibility delay`

Thực tế còn có queue delay, thời gian source propagation và lỗi/retry. Đặt cảnh báo dựa trên dữ liệu quan sát được, ví dụ freshness vượt 2 lần target hoặc task không có lần chạy thành công trong nhiều chu kỳ liên tiếp.

### Log/metric tối thiểu cho custom collator

Khi triển khai custom collator, nên ghi nhận:

- Thời điểm bắt đầu và kết thúc.
- Tổng số documents đọc từ source.
- Số documents yield thành công.
- Cursor/page cuối cùng hoặc watermark nguồn đã xử lý.
- Thời gian gọi API và thời gian indexing.
- Số lần retry, HTTP status và lỗi đã chuẩn hóa.

Không log token, password, raw response hoặc nội dung tài liệu nhạy cảm. Dùng request ID/correlation ID để nối log của collator với log của hệ thống nguồn.

## 9. Hiểu index rotation và tác động khi refresh

Với Elasticsearch, mỗi lần indexing tạo một index mới cho document type, sau đó chuyển alias tìm kiếm sang index mới. Cách này cho phép truy vấn đang chạy tiếp tục đọc index trước trong lúc alias được chuyển.

Theo tài liệu Backstage hiện hành:

- Index hiện tại và index trước đó được giữ lại theo từng document type.
- Index trước được xóa sau lần indexing thành công tiếp theo của document type đó.
- Cluster cần đủ dung lượng cho ít nhất hai index mỗi document type giữa các lần chạy, và tạm thời có thể cần ba index trong lúc một lần indexing đang chạy.

Vì vậy, khi tăng tần suất refresh hoặc tăng số lượng documents, cần tính cả dung lượng index tạm thời và shard. Không chỉ nhìn dung lượng index đang được alias trỏ tới.

Nếu bulk indexing trên Elasticsearch/OpenSearch bị quá tải:

1. Kiểm tra bulk error, CPU, memory, heap và thread pool.
2. Kiểm tra `batchSize`; giảm nếu xuất hiện 429 hoặc queue saturation.
3. Xem p95 indexing duration sau khi điều chỉnh.
4. Kiểm tra số lượng shard và số document của từng collator.
5. Tăng tài nguyên cluster hoặc phân bổ dữ liệu khi giảm batch size không đủ.

Với PostgreSQL, theo dõi database CPU, I/O, lock, connection pool, dung lượng và thời gian query. Tắt highlighting nếu `ts_headline` là điểm nghẽn đã được xác nhận; không thay đổi cấu hình chỉ dựa trên cảm giác Search chậm.

## 10. Phối hợp Search với Catalog và TechDocs

Độ mới trong portal là kết quả của nhiều pipeline độc lập:

```mermaid
sequenceDiagram
  participant Repo as Source repository
  participant CI as CI/CD TechDocs
  participant Store as TechDocs storage
  participant Cat as Catalog
  participant Search as Search collator
  participant User as Developer
  Repo->>CI: Commit tài liệu mới
  CI->>Store: Generate và publish site
  Repo->>Cat: catalog-info.yaml / entity metadata
  Cat->>Cat: Ingest entity
  Note over Cat,Search: Catalog và TechDocs có lịch collator riêng
  Search->>Cat: Đọc entities
  Search->>Store: Đọc nội dung TechDocs
  Search->>Search: Build và publish index
  User->>Search: Query
  Search-->>User: Kết quả mới sau khi index hoàn tất
```

Khi developer báo tài liệu mới đã publish nhưng Search chưa tìm thấy:

1. Mở TechDocs page và xác nhận nội dung mới thực sự đã publish.
2. Kiểm tra entity có annotation `backstage.io/techdocs-ref` và xuất hiện trong Catalog.
3. Kiểm tra TechDocs collator có chạy sau thời điểm publish không.
4. Kiểm tra task state, `lastRunError` và indexing duration.
5. Truy vấn một cụm từ mới, đủ đặc trưng trong Search.
6. Nếu task đã chạy trước lúc publish, đợi kỳ tiếp theo hoặc trigger task sau khi xác nhận source đã sẵn sàng.

Catalog entity xuất hiện trong Search không có nghĩa nội dung TechDocs của entity đó cũng đã được index. Đây là hai collator và hai document type khác nhau.

## 11. Bảo mật và chất lượng dữ liệu trong chỉ mục

Chỉ mục Search có thể sao chép một phần nội dung từ Catalog, TechDocs và hệ thống nội bộ. Hãy coi dữ liệu được index là một bản sao có thể truy vấn, có thể tồn tại lâu hơn source trong thời gian refresh lỗi.

Các nguyên tắc vận hành:

1. Không index token, password, private key, secret hoặc payload xác thực.
2. Dùng filter để giới hạn loại entity/document cần tìm, nhưng không coi filter là cơ chế phân quyền người dùng.
3. Với dữ liệu cần authorization theo user/resource, dùng cơ chế permission của Backstage và kiểm tra hành vi search query bằng user có quyền khác nhau.
4. Khi custom collator lấy dữ liệu từ hệ thống khác, chỉ index nội dung mà người dùng portal được phép tìm kiếm.
5. Khi source record bị xóa hoặc quyền truy cập thay đổi, xác nhận lần full refresh tiếp theo loại bỏ document cũ khỏi index.
6. Không log toàn bộ document stream nếu nội dung có dữ liệu nội bộ.

`entityTransformer` của Catalog/TechDocs collator có thể bổ sung hoặc thay đổi một số trường của document, nhưng không được dùng để thay đổi `authorization`; `location` chỉ được thay đổi thông qua `locationTemplate`. Nếu cần thay đổi cách kiểm soát quyền, hãy theo hướng dẫn permission/search của đúng phiên bản Backstage.

### Kiểm tra document cũ sau khi source thay đổi

Khi entity hoặc tài liệu bị xóa:

- Xác nhận source đã xóa hoặc cập nhật thành công.
- Chờ collator chạy thành công sau thay đổi.
- Tìm lại bằng tiêu đề cũ hoặc một cụm từ đặc trưng để xác nhận document không còn xuất hiện.
- Nếu kết quả vẫn tồn tại, kiểm tra index type, alias, filter và task lỗi trước khi xóa index thủ công.

Không xóa index đang được alias sử dụng để xử lý một kết quả cũ nếu chưa hiểu cơ chế rotation. Với Elasticsearch, lần indexing tiếp theo sẽ chuyển alias sau khi index mới được tạo thành công; index trước được giữ thêm một chu kỳ để query đang chạy hoàn tất.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Entity mới có trong Catalog nhưng chưa tìm thấy | Catalog collator chưa chạy sau thay đổi | Kiểm tra `lastRunEndedAt`, trigger task và truy vấn lại |
| TechDocs page mới nhưng Search trả nội dung cũ | TechDocs collator chạy trước pipeline publish | Xác nhận site đã publish, sau đó chờ hoặc trigger TechDocs collator |
| Task không chạy theo lịch | Schedule sai, task chưa đăng ký hoặc worker scheduler lỗi | Kiểm tra scheduler task list, cadence, `startsAt` và backend log |
| Task liên tục timeout | Timeout ngắn hơn runtime hoặc nguồn quá chậm | Đo p95 runtime, tăng timeout hợp lý và tối ưu fetch/pagination |
| Task báo lỗi quyền truy cập | Credential hoặc permission của source/search engine thiếu quyền | Kiểm tra identity, token scope và endpoint |
| Search backend trả kết quả không đồng nhất giữa các node | Dùng Lunr in-memory hoặc mỗi node có index riêng | Kiểm tra engine, scheduler scope và topology backend |
| Elasticsearch trả 429 khi bulk index | Batch size lớn hoặc cluster/thread pool quá tải | Giảm `search.elasticsearch.batchSize`, theo dõi bulk queue và tài nguyên |
| Một số document biến mất khỏi Search | Collator filter quá hẹp hoặc transformer loại document | Kiểm tra `search.collators.*.filter` và custom transform |
| Document cũ vẫn tồn tại sau khi xóa source | Refresh thất bại hoặc alias/index chưa được thay thế | Kiểm tra lần chạy thành công gần nhất và index/alias |
| Search không index TechDocs | Entity thiếu `backstage.io/techdocs-ref` hoặc TechDocs collator chưa cài | Kiểm tra annotation và module backend |
| Lần chạy kế tiếp bị trễ | Runtime dài hơn frequency hoặc task đang chạy | Xem `startedAt`, timeout và cadence; tối ưu full rebuild |
| Custom collator dùng nhiều memory | Tải hết nguồn vào array trước khi yield | Dùng async generator và cursor-based pagination |

### Quy trình điều tra nhanh

Khi có báo cáo “dữ liệu mới chưa tìm thấy”, kiểm tra theo thứ tự:

1. Source đã thực sự cập nhật chưa?
2. Đúng collator nào chịu trách nhiệm index loại document đó?
3. Task có được đăng ký và có lịch chạy không?
4. Lần chạy gần nhất có thành công không?
5. Số lượng documents và runtime có bất thường không?
6. Search engine có nhận index mới và chuyển alias thành công không?
7. Query có dùng đúng type/filter và user có quyền xem document không?

Trình tự này giúp phân biệt lỗi source, scheduler, collator, index engine và query/UI.

## 13. Checklist vận hành production

- [ ] Production dùng Postgres hoặc Elasticsearch/OpenSearch thay cho Lunr in-memory.
- [ ] Phiên bản search engine tương thích với release Backstage.
- [ ] Catalog và TechDocs collator đã được cài và xuất hiện trong scheduler task list.
- [ ] Mỗi collator có `frequency`, `timeout` và `initialDelay` phù hợp với runtime đo được.
- [ ] Task dùng `scope: global` khi ghi vào index dùng chung trên nhiều backend node.
- [ ] Nếu dùng Lunr nhiều node, đã xử lý tính nhất quán của index in-memory.
- [ ] Custom collator có pagination, timeout, retry và log/metric rõ ràng.
- [ ] Có theo dõi `lastRunEndedAt`, `lastRunError`, runtime và document count.
- [ ] Có synthetic search để đo end-to-end freshness.
- [ ] Có freshness target riêng cho Catalog, TechDocs và nguồn ngoài.
- [ ] Filter chỉ loại dữ liệu không cần index và không thay thế permission policy.
- [ ] Không có secret hoặc dữ liệu nhạy cảm trong documents/logs.
- [ ] Elasticsearch/OpenSearch có đủ dung lượng cho index rotation và batch indexing.
- [ ] Có cảnh báo khi task lỗi nhiều chu kỳ, timeout hoặc freshness vượt target.
- [ ] Có runbook trigger task và kiểm tra kết quả sau trigger.

## 14. Bài thực hành

**Bối cảnh:** developer cập nhật mô tả Component và publish một trang TechDocs mới. Catalog page và TechDocs page đã hiển thị nội dung mới, nhưng Search vẫn trả dữ liệu cũ. Nhóm Platform cần thiết lập lịch và quy trình đo freshness.

**Yêu cầu:**

1. Đăng ký Search backend, Catalog collator và TechDocs collator.
2. Chọn Postgres hoặc Elasticsearch/OpenSearch làm engine production.
3. Cấu hình Catalog collator chạy mỗi 10 phút và TechDocs collator mỗi 30 phút.
4. Đặt timeout dựa trên thời gian refresh đo được; dùng `scope: global` nếu index dùng chung.
5. Tạo custom collator cho một nguồn FAQ với schedule riêng và cursor pagination.
6. Gọi Scheduler REST API để xem task state, cadence, `lastRunEndedAt` và `lastRunError`.
7. Thay đổi một Catalog entity và một trang TechDocs; ghi lại thời điểm source update.
8. Đo thời điểm Search bắt đầu thấy dữ liệu mới và tính end-to-end freshness.
9. Trigger task thủ công, chờ hoàn tất và xác minh kết quả.
10. Mô phỏng task timeout hoặc source API trả lỗi; xác nhận cảnh báo và runbook chỉ ra đúng nguyên nhân.
11. Kiểm tra document đã xóa khỏi source không còn xuất hiện sau lần refresh thành công.

**Tiêu chí hoàn thành:** lịch của từng collator rõ ràng; task state có thể quan sát; freshness được đo bằng source timestamp và synthetic query; lỗi/timeout có cảnh báo; refresh không tạo tải quá mức; dữ liệu nhạy cảm không bị index.

## 15. Câu hỏi tự kiểm tra

1. Backstage Search duy trì index theo scheduled bulk rebuild có ý nghĩa gì?
2. Vì sao Catalog ingestion và Search Catalog collator có thể cho kết quả ở hai thời điểm khác nhau?
3. `frequency`, `timeout` và `initialDelay` khác nhau như thế nào?
4. Khi nào nên dùng `scope: global`, khi nào cần cân nhắc `local`?
5. Vì sao Lunr in-memory có vấn đề khi chạy nhiều Search backend node?
6. TechDocs collator mặc định lọc entity theo điều kiện nào?
7. Scheduler REST API cho biết những thông tin nào để điều tra freshness?
8. Vì sao `lastRunEndedAt` chưa đủ để chứng minh dữ liệu mới đã tìm kiếm được?
9. Elasticsearch index rotation cần thêm dung lượng tạm thời vì sao?
10. Custom collator cần làm gì khi nguồn có hàng trăm nghìn records?

**Gợi ý:** Search xây lại index theo lịch; Catalog và Search là hai pipeline; frequency là cadence, timeout là giới hạn runtime, initialDelay là độ trễ lúc khởi động; global điều phối một worker trên cluster; Lunr lưu index trong memory từng process; TechDocs cần annotation techdocs-ref; scheduler trả cadence, trạng thái, lần chạy và lỗi; cần synthetic query để đo kết quả thật; Elasticsearch giữ index trước trong thời gian chuyển alias; custom collator nên yield theo cursor pagination.

## Tài liệu tham khảo

- [Backstage – Search Getting Started](https://backstage.io/docs/features/search/getting-started/) — cài Search, đăng ký collator và cấu hình SchedulerServiceTaskRunner.
- [Backstage – Search Concepts](https://backstage.io/docs/features/search/concepts/) — documents, indices, collators, decorators và scheduled full rebuild.
- [Backstage – Search Collators](https://backstage.io/docs/features/search/collators/) — lịch mặc định, filter Catalog và TechDocs collator.
- [Backstage – Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/) — module scaffold, schedule, document factory, pagination và test.
- [Backstage – Search Engines](https://backstage.io/docs/features/search/search-engines/) — Lunr, Postgres, Elasticsearch/OpenSearch, batch size và index retention.
- [Backstage – Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/) — REST API task list, trigger/cancel, task state và scope.
- [Backstage – SchedulerServiceTaskScheduleDefinition](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskScheduleDefinition.html) — frequency, timeout, initialDelay và scope.
- [Backstage – Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/) — tùy chỉnh trường Catalog/TechDocs index và Search API.

Ví dụ trong bài phản ánh tài liệu Backstage hiện hành về scheduled indexing, scheduler và các search engine. Package, API alpha, engine version và cấu hình có thể thay đổi theo release; hãy đối chiếu tài liệu đúng phiên bản Backstage của portal trước khi áp dụng.
