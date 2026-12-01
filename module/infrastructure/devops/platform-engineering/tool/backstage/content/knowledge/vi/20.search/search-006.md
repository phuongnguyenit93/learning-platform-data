# Tạo collator cho nguồn dữ liệu riêng

## Mục tiêu học tập

Sau bài học thuộc chương **Tìm kiếm** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Giải thích vai trò của collator trong kiến trúc Backstage Search và phân biệt collator với search engine, indexer, decorator.
2. Xác định khi nào cần tạo custom collator thay vì tái sử dụng Catalog hoặc TechDocs collator.
3. Thiết kế document có các trường cần thiết để đưa dữ liệu từ một hệ thống riêng vào Search index.
4. Tạo backend module và đăng ký collator qua Search index registry.
5. Lấy dữ liệu từ API nội bộ bằng pagination, chuyển đổi thành IndexableDocument và tạo location có thể mở được.
6. Cấu hình lịch index, timeout, credential và nguồn dữ liệu trong app-config.yaml.
7. Kiểm thử collator bằng TestPipeline, mock API và xác minh document đầu ra.
8. Tùy chỉnh result item ở frontend khi giao diện mặc định chưa phù hợp.
9. Bảo vệ nội dung hạn chế quyền, vận hành index và xử lý lỗi đồng bộ dữ liệu.

## 1. Khi nào cần custom collator?

Backstage Search có thể tìm kiếm nhiều loại dữ liệu trong developer portal. Các collator có sẵn đưa Software Catalog entities và TechDocs pages vào index. Tuy nhiên, một tổ chức thường có thêm nguồn tri thức nằm ngoài hai hệ thống này:

- Runbook trong hệ thống quản lý vận hành.
- Bài viết kỹ thuật trong knowledge base nội bộ.
- Hướng dẫn xử lý sự cố trong Incident Management.
- Release notes trong hệ thống quản lý phát hành.
- FAQ hoặc bài viết hỗ trợ developer.
- Tài liệu quy trình từ hệ thống quản lý dịch vụ nội bộ.
- Metadata của pipeline hoặc môi trường triển khai từ API riêng.

Nếu muốn người dùng tìm các nội dung đó ngay trên Search page của DEVOPS_BACKSTAGE, có thể tạo một **custom collator** để đọc nguồn dữ liệu và chuyển từng bản ghi thành Search document.

Ví dụ, Platform team có API Knowledge Base trả về các bài viết với ID, tiêu đề, nội dung, tác giả và thời điểm cập nhật. Collator đọc các bài viết, chuẩn hóa tiêu đề/nội dung/đường dẫn rồi đưa chúng vào Search index. Developer tìm từ khóa như "rollback payment service" và nhận được kết quả trỏ tới bài runbook tương ứng.

Custom collator chỉ chịu trách nhiệm cung cấp dữ liệu cho Search. Nó không phải nơi xây dựng giao diện tìm kiếm, không thay thế API của hệ thống nguồn và không tự tạo search engine.

## 2. Vị trí của collator trong kiến trúc Search

Backstage Search tách quá trình lập chỉ mục khỏi công nghệ tìm kiếm. Collator cung cấp documents; Search backend điều phối indexing; search engine lưu index và thực hiện truy vấn; frontend gửi truy vấn và hiển thị kết quả.

~~~mermaid
flowchart LR
    SRC["Nguồn dữ liệu riêng<br/>Knowledge Base API"] --> COL["Custom Collator<br/>DocumentCollatorFactory"]
    CAT["Software Catalog"] --> CC["Catalog Collator"]
    DOC["TechDocs"] --> TC["TechDocs Collator"]
    COL --> PIPE["Search indexing pipeline"]
    CC --> PIPE
    TC --> PIPE
    PIPE --> DEC["Decorator (nếu có)"]
    DEC --> IDX["Indexer"]
    IDX --> ENG["Search Engine<br/>Lunr / Postgres / Elasticsearch / OpenSearch"]
    UI["Search UI"] --> API["Search Backend API"]
    API --> ENG
    ENG --> API
    API --> UI
~~~

Các thành phần có nhiệm vụ khác nhau:

| Thành phần | Trách nhiệm |
| --- | --- |
| Source system | Lưu dữ liệu gốc và cung cấp API/connector để đọc |
| Collator | Đọc dữ liệu, chuyển thành stream các Search documents |
| Decorator | Bổ sung, thay đổi hoặc lọc metadata trên documents trong quá trình indexing |
| Indexer | Nhận documents đã xử lý và ghi vào index |
| Search engine | Lưu trữ index và xử lý truy vấn |
| Search backend | Điều phối collator, decorator, indexer và API truy vấn |
| Search frontend | Thu thập từ khóa/bộ lọc và hiển thị kết quả |

Một collator được gắn với một document type. Thuộc tính type của factory xác định loại/index mà Search dùng cho tập document đó. Hãy chọn tên ổn định và duy nhất, ví dụ knowledge-base, internal-runbooks hoặc release-notes.

### 2.1. Collator khác search engine

Collator không cần biết index được lưu trong Lunr, Postgres, Elasticsearch hay OpenSearch. Nó chỉ trả về các document theo interface của Search. Việc chọn engine nằm ở cấu hình Search backend.

Điều này cho phép Platform thay search engine mà không phải viết lại logic đọc Knowledge Base. Ngược lại, nếu nguồn dữ liệu thay đổi API, phần cần sửa chủ yếu là collator.

### 2.2. Collator khác decorator

Dùng custom collator khi muốn đưa một tập nội dung mới vào Search, ví dụ bài viết từ Incident Management.

Dùng decorator hoặc transformer khi muốn bổ sung metadata cho document đã được collator khác tạo ra. Ví dụ, nếu chỉ cần thêm tags hoặc trường chất lượng cho Catalog entities hoặc TechDocs pages, hãy xem entityTransformer/documentTransformer của collator mặc định trước khi tạo một nguồn document thứ hai.

Tránh index cùng một nội dung bằng cả custom collator và built-in collator vì kết quả trùng lặp khiến người dùng khó chọn.

### 2.3. Backstage Search cập nhật theo lịch

Kiến trúc Search tập trung vào scheduled, bulk index management. Collator thường chạy theo lịch, đọc nguồn dữ liệu và tạo lại tập documents của document type tương ứng.

Điều đó có nghĩa:

- Bản ghi mới xuất hiện trong Search sau lần index tiếp theo.
- Bản ghi được sửa sẽ phản ánh sau lần index tiếp theo.
- Bản ghi bị xóa khỏi nguồn sẽ biến mất khỏi index sau lần chạy đồng bộ thành công.
- Collator không tự tạo cơ chế event-driven hoặc incremental indexing chỉ bằng cách phát một document khi nguồn thay đổi.

Nếu dữ liệu cần gần thời gian thực, cần cân nhắc khoảng lịch phù hợp, quy mô nguồn và khả năng của Search architecture; không giả định custom collator mặc định là streaming event consumer.

## 3. Cấu trúc Search document

Một document tối thiểu cần có ba trường:

| Trường | Vai trò | Ví dụ |
| --- | --- | --- |
| title | Tiêu đề hiển thị làm tên kết quả | Runbook: Rollback Payments API |
| text | Nội dung văn bản để tìm kiếm | Các bước kiểm tra deployment, rollback và xác minh health |
| location | Đường dẫn đích khi người dùng mở kết quả | https://knowledge.example.internal/runbooks/payments-rollback |

Có thể bổ sung metadata khác nếu cần cho result type hoặc cơ chế tìm kiếm. Tuy nhiên, ba trường title, text và location là nền tảng để tạo kết quả hữu ích.

### 3.1. Chọn nội dung cho title

Title cần ngắn gọn và phân biệt được các document. Tránh dùng tên chung như "Documentation" hoặc "Article 1".

Ví dụ tốt:

- Rollback Payments API sau khi deploy lỗi.
- Quy trình rotate credential cho GitHub App.
- Điều tra Kafka consumer lag.
- Khôi phục database từ backup gần nhất.

### 3.2. Chuẩn hóa text

Text là nội dung Search engine dùng để tìm kiếm. Có thể kết hợp:

- Tóm tắt.
- Nội dung chính.
- Từ khóa.
- Tên hệ thống hoặc service liên quan.
- Nhãn môi trường hoặc loại tài liệu nếu người dùng cần tìm theo các thuộc tính đó.

Không nên đưa toàn bộ JSON response hoặc HTML thô vào text. Hãy chuyển dữ liệu thành văn bản có ý nghĩa, loại bỏ markup không cần thiết và giới hạn độ dài nếu nguồn có tài liệu quá lớn.

Ví dụ:

~~~ts
const text = [
  article.summary,
  article.body,
  article.tags?.join(' '),
]
  .filter(Boolean)
  .join('\n\n');
~~~

### 3.3. location phải mở đúng tài liệu

Location là đích đến khi người dùng bấm kết quả. Có thể là đường dẫn tương đối trong Backstage hoặc URL tuyệt đối tới hệ thống nguồn.

Không dùng API endpoint trả JSON làm location nếu developer cần mở giao diện bài viết. Không tạo URL từ title vì title có thể thay đổi; hãy dùng ID ổn định hoặc URL canonical do nguồn cung cấp.

Nếu nguồn dữ liệu trả về URL, cần kiểm tra host được phép trước khi đưa vào index. Điều này tránh việc dữ liệu không tin cậy tạo liên kết tới scheme hoặc host không mong muốn.

### 3.4. Định danh và document type

Factory khai báo:

~~~ts
public readonly type = 'knowledge-base';
~~~

Giá trị này đại diện cho document set. Frontend result extension có thể dựa vào type để chọn cách hiển thị. Không đổi type tùy tiện sau khi đã vận hành vì tên type gắn với index và cách frontend nhận diện kết quả.

Mỗi document nên có location ổn định và duy nhất trong tập dữ liệu. Nếu API nguồn có nhiều bản ghi cùng ID theo tenant hoặc namespace, hãy đưa namespace vào đường dẫn hoặc định danh.

## 4. Tạo collator module

Backstage cung cấp template để tạo backend module cho custom collator. Từ thư mục gốc của Backstage, chạy:

~~~bash
yarn new --select search-collator-module
~~~

Khi được hỏi module ID, nhập một tên như:

~~~text
knowledge-base
~~~

Template tạo package tương tự:

~~~text
plugins/
  search-backend-module-knowledge-base/
    config.d.ts
    package.json
    src/
      collator/
        KnowledgeBaseCollatorFactory.ts
        KnowledgeBaseCollatorFactory.test.ts
      index.ts
      module.ts
~~~

Template cũng cập nhật backend package để thêm module được sinh ra. Hãy xem lại import trong packages/backend/src/index.ts để xác nhận package name và module path đúng.

### 4.1. Hai phần quan trọng

- KnowledgeBaseCollatorFactory.ts triển khai DocumentCollatorFactory, đọc API và yield documents.
- module.ts đăng ký factory với Search index registry và gắn lịch chạy.

File index.ts export module để backend import package. Test file dùng TestPipeline để xác minh kết quả collator.

### 4.2. Dependencies

Module thường cần các package:

~~~bash
yarn workspace @internal/plugin-search-backend-module-knowledge-base add @backstage/plugin-search-common @backstage/plugin-search-backend-node
~~~

Tên workspace/package thực tế phụ thuộc package.json do template tạo. Hãy dùng chính xác package name trong workspace thay vì sao chép tên ví dụ nếu module ID của dự án khác.

## 5. Triển khai DocumentCollatorFactory

Ví dụ dưới đây index các bài viết từ một Knowledge Base API. API trả về danh sách theo cursor:

~~~json
{
  "items": [
    {
      "id": "runbook-payments-rollback",
      "title": "Rollback Payments API",
      "summary": "Khôi phục phiên bản Payments API trước đó",
      "body": "Kiểm tra deployment, chọn image ổn định và xác minh health..."
    }
  ],
  "nextCursor": null
}
~~~

Factory chuyển từng bài thành Search document.

~~~ts
import { LoggerService } from '@backstage/backend-plugin-api';
import { Config } from '@backstage/config';
import {
  DocumentCollatorFactory,
  IndexableDocument,
} from '@backstage/plugin-search-common';
import { Readable } from 'node:stream';

type KnowledgeArticle = {
  id: string;
  title: string;
  summary?: string;
  body: string;
};

type KnowledgeResponse = {
  items: KnowledgeArticle[];
  nextCursor?: string;
};

type KnowledgeBaseCollatorFactoryOptions = {
  logger: LoggerService;
};

export class KnowledgeBaseCollatorFactory
  implements DocumentCollatorFactory
{
  public readonly type = 'knowledge-base';

  private readonly apiBaseUrl: string;
  private readonly contentBaseUrl: string;
  private readonly token?: string;
  private readonly logger: LoggerService;

  static fromConfig(
    config: Config,
    options: KnowledgeBaseCollatorFactoryOptions,
  ): KnowledgeBaseCollatorFactory {
    return new KnowledgeBaseCollatorFactory(
      {
        apiBaseUrl: config
          .getString('search.collators.knowledgeBase.apiBaseUrl')
          .replace(/\/$/, ''),
        contentBaseUrl: config
          .getString('search.collators.knowledgeBase.contentBaseUrl')
          .replace(/\/$/, ''),
        token: config.getOptionalString(
          'search.collators.knowledgeBase.token',
        ),
      },
      options,
    );
  }

  private constructor(
    settings: {
      apiBaseUrl: string;
      contentBaseUrl: string;
      token?: string;
    },
    options: KnowledgeBaseCollatorFactoryOptions,
  ) {
    this.apiBaseUrl = settings.apiBaseUrl;
    this.contentBaseUrl = settings.contentBaseUrl;
    this.token = settings.token;
    this.logger = options.logger;
  }

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    this.logger.info('Collating Knowledge Base documents');

    let cursor: string | undefined;
    const seenCursors = new Set<string>();

    do {
      const url = new URL(this.apiBaseUrl + '/articles');
      if (cursor) {
        url.searchParams.set('cursor', cursor);
      }

      const response = await fetch(url, {
        headers: this.token
          ? { Authorization: 'Bearer ' + this.token }
          : undefined,
      });

      if (!response.ok) {
        throw new Error(
          'Knowledge Base API returned HTTP ' + response.status,
        );
      }

      const payload = (await response.json()) as KnowledgeResponse;

      if (!Array.isArray(payload.items)) {
        throw new Error('Knowledge Base API returned an invalid items list');
      }

      for (const article of payload.items) {
        if (!article.id || !article.title) {
          throw new Error('Knowledge Base article is missing id or title');
        }

        const location = new URL(
          'articles/' + encodeURIComponent(article.id),
          this.contentBaseUrl + '/',
        ).toString();

        yield {
          title: article.title,
          text: [article.summary, article.body]
            .filter(Boolean)
            .join('\n\n'),
          location,
        };
      }

      if (payload.nextCursor && seenCursors.has(payload.nextCursor)) {
        throw new Error('Knowledge Base API returned a repeated cursor');
      }

      if (payload.nextCursor) {
        seenCursors.add(payload.nextCursor);
      }

      cursor = payload.nextCursor;
    } while (cursor);
  }
}
~~~

### 5.1. Giải thích các phần chính

- type là tên document set do collator cung cấp.
- fromConfig đọc API URL, content URL và token từ app-config.
- getCollator trả về Readable được tạo từ async generator.
- execute đọc từng trang API và yield documents.
- title là tiêu đề bài viết.
- text chứa summary và body để Search có thể lập chỉ mục nội dung.
- location mở giao diện bài viết trên Knowledge Base.

Ví dụ giả định API có endpoint GET /articles và hỗ trợ query cursor. Nếu API thực tế dùng page/offset, GraphQL connection hoặc continuation token khác, thay logic pagination theo hợp đồng nguồn.

### 5.2. Vì sao dùng async generator?

Async generator cho phép phát từng document khi đọc được, thay vì phải giữ toàn bộ dữ liệu nguồn trong một mảng lớn. Search indexing pipeline có thể tiêu thụ stream tuần tự.

Với hàng chục nghìn bài viết, pagination giúp:

- Giới hạn bộ nhớ của backend.
- Tránh tải một response quá lớn.
- Hỗ trợ API có giới hạn số bản ghi mỗi request.
- Ghi nhận lỗi theo từng trang.
- Dừng khi hết cursor.

Không nên gom toàn bộ documents vào một mảng rồi mới trả Readable nếu nguồn dữ liệu có thể tăng lớn.

### 5.3. Xử lý HTTP errors

Ví dụ kiểm tra response.ok và ném lỗi khi API trả status không thành công. Điều này giúp scheduled indexing run ghi nhận thất bại thay vì âm thầm index một tập dữ liệu thiếu.

Trong môi trường production, có thể bổ sung:

- Timeout cho request.
- Retry có giới hạn với lỗi tạm thời như 429 hoặc 5xx.
- Backoff và tôn trọng Retry-After.
- Giới hạn số trang tối đa hoặc phát hiện cursor lặp.
- Kiểm tra response schema.
- Metrics cho số document, số trang, thời gian và lỗi.

Không retry vô hạn vì có thể làm task vượt timeout và gây tải lên hệ thống nguồn.

### 5.4. Không log token hoặc nội dung nhạy cảm

Logger chỉ nên ghi tên nguồn, số trang, số document và trạng thái. Không ghi Authorization header, token, toàn bộ response hoặc nội dung tài liệu hạn chế quyền.

Nếu nguồn trả lỗi có chứa request URL hoặc query string, hãy loại bỏ token và tham số nhạy cảm trước khi log.

## 6. Đăng ký collator trong backend module

Factory cần được đăng ký với Search index registry extension point. Backend module sử dụng scheduler để chạy indexing theo lịch.

Ví dụ module.ts:

~~~ts
import {
  coreServices,
  createBackendModule,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';
import { searchIndexRegistryExtensionPoint } from '@backstage/plugin-search-backend-node/alpha';
import { KnowledgeBaseCollatorFactory } from './collator/KnowledgeBaseCollatorFactory';

const DEFAULT_SCHEDULE = {
  frequency: { minutes: 10 },
  timeout: { minutes: 15 },
  initialDelay: { seconds: 3 },
};

export const searchModuleKnowledgeBase = createBackendModule({
  pluginId: 'search',
  moduleId: 'knowledge-base-collator',
  register({ registerInit }) {
    registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
        scheduler: coreServices.scheduler,
        indexRegistry: searchIndexRegistryExtensionPoint,
      },
      async init({ config, logger, scheduler, indexRegistry }) {
        const scheduleConfig = config
          .getOptionalConfig('search.collators.knowledgeBase')
          ?.getOptionalConfig('schedule');

        const schedule = scheduleConfig
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(
              scheduleConfig,
            )
          : DEFAULT_SCHEDULE;

        indexRegistry.addCollator({
          schedule: scheduler.createScheduledTaskRunner(schedule),
          factory: KnowledgeBaseCollatorFactory.fromConfig(config, {
            logger,
          }),
        });
      },
    });
  },
});
~~~

File index.ts:

~~~ts
export { searchModuleKnowledgeBase as default } from './module';
~~~

### 6.1. Vai trò của index registry

searchIndexRegistryExtensionPoint cho phép backend module đăng ký collator với Search backend. Registry nhận:

- schedule: lịch mà Scheduler Service dùng để chạy collator.
- factory: factory tạo stream documents.
- type: được factory cung cấp để phân loại tập documents.

Module dùng pluginId là search vì nó mở rộng Search backend. moduleId phải duy nhất trong phạm vi plugin.

### 6.2. Vì sao có schedule?

Search không cần gọi API nguồn mỗi khi developer nhập một từ khóa. Collator chạy nền theo lịch, xây dựng index; truy vấn của người dùng đọc dữ liệu đã index.

Lịch quá dày có thể làm tăng tải API nguồn và indexing engine. Lịch quá thưa làm dữ liệu Search cũ. Hãy chọn frequency theo mức độ thay đổi và yêu cầu freshness của nguồn dữ liệu.

## 7. Cấu hình nguồn dữ liệu và lịch chạy

Ví dụ app-config.yaml:

~~~yaml
search:
  collators:
    knowledgeBase:
      apiBaseUrl: https://knowledge-api.example.internal
      contentBaseUrl: https://knowledge.example.internal
      token: ${KNOWLEDGE_BASE_TOKEN}
      schedule:
        initialDelay:
          seconds: 30
        frequency:
          minutes: 30
        timeout:
          minutes: 10
~~~

Các trường:

| Cấu hình | Ý nghĩa |
| --- | --- |
| apiBaseUrl | Base URL của API cung cấp dữ liệu |
| contentBaseUrl | Base URL giao diện người dùng mở khi click kết quả |
| token | Credential đọc nguồn nếu API yêu cầu |
| initialDelay | Thời gian chờ trước lần chạy đầu |
| frequency | Khoảng cách giữa các lần indexing |
| timeout | Thời gian tối đa cho một lần chạy |

Token nên được truyền qua biến môi trường hoặc secret manager. Không commit token thật vào app-config.yaml trong repository.

### 7.1. Cấu hình môi trường riêng

Có thể dùng app-config.yaml cho cấu hình chung và app-config.production.yaml cho môi trường production. Giữ endpoint và credential theo môi trường để local development không vô tình đọc dữ liệu production.

Ví dụ:

~~~yaml
search:
  collators:
    knowledgeBase:
      apiBaseUrl: https://knowledge-api.staging.example.internal
      contentBaseUrl: https://knowledge.staging.example.internal
~~~

### 7.2. Lịch chạy mặc định

Ví dụ module dùng lịch mặc định 10 phút, timeout 15 phút và initial delay 3 giây. Nếu khai báo schedule trong config, các giá trị đó thay thế lịch mặc định.

Có thể dùng cron, ISO duration hoặc human duration theo Scheduler Service Task Schedule Definition. Hãy kiểm tra cú pháp được phiên bản Backstage của ứng dụng hỗ trợ.

## 8. Đăng ký module trong Backstage backend

Thêm package custom module vào dependencies của backend. Với package nội bộ được scaffold, tên thường có dạng:

~~~bash
yarn --cwd packages/backend add @internal/plugin-search-backend-module-knowledge-base
~~~

Sau đó đăng ký Search backend và module:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(
  import('@internal/plugin-search-backend-module-knowledge-base'),
);

backend.start();
~~~

Nếu ứng dụng đã cài Catalog và TechDocs collator, giữ các module hiện có:

~~~ts
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));
backend.add(
  import('@internal/plugin-search-backend-module-knowledge-base'),
);
~~~

Custom collator bổ sung document type knowledge-base bên cạnh các index Catalog và TechDocs. Nó không yêu cầu thay thế hai collator mặc định.

### 8.1. Kiểm tra backend khởi động

Sau khi thêm module:

- Xác minh package đã có trong dependencies.
- Kiểm tra import module trong backend index.
- Kiểm tra log khởi động để tìm lỗi module registration.
- Xác minh config bắt buộc có mặt.
- Kiểm tra Search backend có khởi tạo engine.
- Theo dõi log của scheduled task ở lần chạy đầu.

Nếu module không được nạp, collator sẽ không được đăng ký và index knowledge-base không được tạo.

## 9. Search engine và custom collator

Collator không phụ thuộc vào một search engine cụ thể. Backstage có các lựa chọn:

| Engine | Đặc điểm | Gợi ý sử dụng |
| --- | --- | --- |
| Lunr | In-memory, cấu hình đơn giản | Local development và thử nghiệm |
| Postgres | Dùng database Postgres của Backstage; Search module yêu cầu Postgres 12 trở lên | Tổ chức muốn tránh vận hành thêm search cluster |
| Elasticsearch/OpenSearch | Search service riêng, có khả năng mở rộng và cấu hình index | Hệ thống production cần search cluster chuyên biệt |

Lunr hữu ích khi phát triển nhưng Backstage không khuyến nghị dùng nó trong production. Postgres được hỗ trợ qua module cộng đồng của Search platform. Elasticsearch/OpenSearch có backend module chính thức với cấu hình riêng.

Custom collator vẫn yield cùng một loại IndexableDocument dù engine thay đổi. Hãy benchmark nguồn và engine với số document, kích thước text, tần suất index và số truy vấn thực tế.

## 10. Kiểm thử collator với TestPipeline

Template tạo sẵn test file cho collator. Backstage cung cấp TestPipeline trong @backstage/plugin-search-backend-node để chạy stream và kiểm tra documents được yield.

Ví dụ test:

~~~ts
import { mockServices } from '@backstage/backend-test-utils';
import { TestPipeline } from '@backstage/plugin-search-backend-node';
import { KnowledgeBaseCollatorFactory } from './KnowledgeBaseCollatorFactory';

describe('KnowledgeBaseCollatorFactory', () => {
  afterEach(() => {
    jest.restoreAllMocks();
  });

  it('maps Knowledge Base articles to search documents', async () => {
    jest.spyOn(global, 'fetch').mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        items: [
          {
            id: 'payments-rollback',
            title: 'Rollback Payments API',
            summary: 'Khôi phục phiên bản ổn định',
            body: 'Kiểm tra deployment và xác minh health.',
          },
        ],
      }),
    } as Response);

    const factory = KnowledgeBaseCollatorFactory.fromConfig(
      mockServices.rootConfig({
        data: {
          search: {
            collators: {
              knowledgeBase: {
                apiBaseUrl: 'https://kb-api.example.internal',
                contentBaseUrl: 'https://kb.example.internal',
              },
            },
          },
        },
      }),
      { logger: mockServices.logger.mock() },
    );

    const collator = await factory.getCollator();
    const { error, documents } = await TestPipeline.fromCollator(
      collator,
    ).execute();

    expect(error).toBeUndefined();
    expect(documents).toHaveLength(1);
    expect(documents[0]).toMatchObject({
      title: 'Rollback Payments API',
      text: 'Khôi phục phiên bản ổn định\n\nKiểm tra deployment và xác minh health.',
      location: 'https://kb.example.internal/articles/payments-rollback',
    });
  });
});
~~~

### 10.1. Những trường hợp cần kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| API trả một trang có dữ liệu | Mỗi item thành một Search document |
| API trả nhiều trang | Collator đọc hết cursor và không bỏ sót item |
| API trả danh sách rỗng | Collator hoàn tất với 0 document |
| API trả 401/403 | Index run báo lỗi xác thực |
| API trả 429/5xx | Lỗi được ghi nhận; retry/backoff nếu đã triển khai |
| API trả JSON sai schema | Collator báo lỗi rõ ràng |
| Cursor lặp | Collator dừng và báo lỗi thay vì chạy vô hạn |
| Article bị xóa khỏi nguồn | Document biến mất sau lần bulk index thành công |
| Location sai host/path | Test phát hiện link không hợp lệ |
| Text chứa HTML hoặc dữ liệu nhạy cảm | Bộ chuẩn hóa loại bỏ markup/secret trước indexing |

### 10.2. Kiểm tra pagination

Với API trả nextCursor, tạo test có ít nhất hai trang. Mock trang đầu trả nextCursor, trang tiếp theo trả null. Xác minh tổng document bằng tổng số item ở cả hai trang và cursor được truyền đúng.

### 10.3. Kiểm tra lỗi API

Không nên catch lỗi rồi trả stream rỗng như thể nguồn không có dữ liệu. Điều đó có thể khiến lần index thất bại bị hiểu nhầm thành một tập rỗng hợp lệ. Hãy để lỗi quan trọng nổi lên để scheduler/indexer ghi nhận run không thành công và vận hành có thể điều tra.

## 11. Hiển thị kết quả ở frontend

Custom collator documents xuất hiện trong Search page và dùng result list item mặc định nếu không cài renderer riêng. Vì vậy, bước đầu chỉ cần backend module và Search frontend đang hoạt động.

Nếu ứng dụng chưa cài Search frontend, thêm các package:

~~~bash
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
~~~

Trong frontend system mới, plugin được tự động phát hiện và cung cấp trang tìm kiếm tại /search cùng mục Search trên navigation. Với ứng dụng dùng frontend system cũ, hãy làm theo hướng dẫn cài đặt tương ứng của phiên bản đó.

Nếu muốn hiển thị nhãn "Knowledge Base", icon riêng hoặc metadata bổ sung, có thể tạo frontend module cung cấp SearchResultListItemBlueprint.

### 11.1. Tạo frontend module

Từ thư mục gốc Backstage:

~~~bash
yarn new --select frontend-plugin-module
~~~

Khi được hỏi plugin ID, nhập search; module ID có thể là knowledge-base. Template tạo package frontend module và thêm package vào ứng dụng theo cấu hình frontend system.

### 11.2. Đăng ký result item theo document type

Ví dụ module frontend:

~~~tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { SearchResultListItemBlueprint } from '@backstage/plugin-search-react/alpha';

const knowledgeBaseResultItem = SearchResultListItemBlueprint.make({
  name: 'knowledge-base',
  params: {
    predicate: result => result.type === 'knowledge-base',
    component: () =>
      import('./components/KnowledgeBaseSearchResultListItem').then(
        module => module.KnowledgeBaseSearchResultListItem,
      ),
  },
});

export const searchModuleKnowledgeBase = createFrontendModule({
  pluginId: 'search',
  extensions: [knowledgeBaseResultItem],
});
~~~

Predicate kiểm tra result.type trùng với factory type. Nếu không khớp, custom renderer không được chọn.

Khi nhiều result item extensions được cài, Search page dùng predicate để tìm renderer phù hợp. Extension đầu tiên khớp sẽ được dùng; extension không có predicate nên đóng vai trò fallback và cần đặt sau các renderer chuyên biệt.

### 11.3. Khi nào cần custom result item?

Tạo renderer riêng khi người dùng cần nhìn thấy thông tin đặc thù như:

- Loại tài liệu: runbook, FAQ, release note.
- Hệ thống nguồn.
- Ngày cập nhật.
- Nhóm sở hữu hoặc nhãn domain.
- Icon giúp phân biệt nguồn.

Nếu chỉ cần title, text và link, renderer mặc định thường đủ dùng. Đừng tạo frontend module chỉ để thay đổi một nhãn nếu cấu trúc kết quả chưa cần thiết.

## 12. Bảo mật dữ liệu và quyền hiển thị

Collator thường đọc dữ liệu bằng credential của backend. Nếu nguồn chứa nội dung nội bộ hoặc phân quyền theo user/group, cần thiết kế quyền hiển thị trước khi index.

Không giả định quyền ACL của hệ thống nguồn tự động được chuyển sang Search. Nếu collator đọc được một tài liệu bằng service token và index nội dung đó, tài liệu có thể xuất hiện trong kết quả tìm kiếm nếu Search không được cấu hình authorization tương ứng.

### 12.1. Chỉ index dữ liệu được phép tìm kiếm

Nếu tất cả tài liệu được phép hiển thị cho mọi người dùng Backstage, có thể index chúng như một document set thông thường.

Nếu tài liệu chỉ dành cho một nhóm:

- Lọc nguồn ngay trong collator theo chính sách rõ ràng nếu chỉ cần index một tập chung.
- Không đưa nội dung nhạy cảm vào text hoặc metadata.
- Dùng Search permission integration nếu cần kiểm soát quyền xem.
- Kiểm thử bằng user thuộc nhóm được phép và user không được phép.

### 12.2. Permission ở cấp document set và từng document

DocumentCollatorFactory hỗ trợ visibilityPermission để chỉ định permission kiểm soát khả năng xem tài nguyên thuộc document set của collator.

IndexableDocument cũng có thể mang authorization.resourceRef để liên kết một kết quả với resource reference cụ thể. Cách này cần permission resource model, policy và quy trình authorization tương ứng.

Hai cơ chế này không tự tạo ACL từ hệ thống nguồn. Tổ chức phải định nghĩa permission, resource reference và policy phù hợp; sau đó kiểm tra kết quả với các identity thực tế.

### 12.3. Credential của collator

- Dùng token chỉ có quyền đọc.
- Đặt token trong secret manager hoặc biến môi trường.
- Không ghi token vào log.
- Không đưa token vào Search document.
- Không để người dùng nhập URL tùy ý khiến backend gửi credential tới host không tin cậy.
- Giới hạn host/API endpoint theo cấu hình.
- Rotate token theo chính sách của hệ thống nguồn.

### 12.4. Dữ liệu cá nhân và nội dung nhạy cảm

Không index mật khẩu, API key, access token, private key, dữ liệu khách hàng hoặc nội dung sự cố có thông tin cá nhân nếu người dùng Search không được phép xem chúng. Nếu cần tìm metadata của tài liệu nhạy cảm, chỉ index metadata đã được phê duyệt và giữ nội dung ở hệ thống nguồn có kiểm soát quyền.

## 13. Vận hành và tối ưu collator

### 13.1. Chọn frequency theo dữ liệu

| Nguồn dữ liệu | Lịch gợi ý ban đầu | Lý do |
| --- | --- | --- |
| Release notes | Mỗi 1–6 giờ | Nội dung thay đổi theo release |
| Knowledge Base | Mỗi 15–60 phút | Có thể cập nhật trong ngày |
| Runbook vận hành | Mỗi 10–30 phút | Cần cập nhật tương đối nhanh |
| FAQ ít thay đổi | Mỗi 6–24 giờ | Giảm tải API và indexer |

Đây là điểm bắt đầu để benchmark, không phải giá trị cố định. Theo dõi thời gian chạy, số document, tần suất thay đổi và giới hạn API để điều chỉnh.

### 13.2. Tránh tải nguồn quá mức

Với nguồn dữ liệu lớn:

- Dùng cursor pagination.
- Chỉ lấy field cần thiết.
- Giới hạn concurrency nếu API có rate limit.
- Không tải binary hoặc attachment vào text.
- Dùng timeout hợp lý.
- Tận dụng ETag/Last-Modified của nguồn nếu API có cơ chế cache, nhưng nhớ Search indexing hiện tập trung bulk rebuild theo lịch.
- Tránh chạy nhiều collator trùng lịch và cùng gọi một API nặng.

### 13.3. Theo dõi chất lượng index

Các chỉ số nên quan sát:

- Thời gian mỗi lần chạy.
- Số trang API đã đọc.
- Số documents được yield.
- Số lỗi HTTP/parse.
- Tỷ lệ document có title/text/location hợp lệ.
- Thời gian từ lúc nguồn cập nhật tới lúc kết quả xuất hiện.
- Dung lượng index và thời gian query.
- Số kết quả trùng lặp hoặc location không mở được.

Nếu số document giảm bất thường, kiểm tra nguồn API và pagination trước khi kết luận dữ liệu đã bị xóa.

### 13.4. Thay đổi schema nguồn

Khi API nguồn đổi response shape, collator có thể không còn đọc đúng field. Nên version hóa API contract hoặc kiểm tra response schema trước khi yield.

Nếu cần thay đổi document type hoặc location format, cập nhật đồng thời:

- Factory type và mapping.
- Frontend result predicate.
- Test fixtures.
- Schedule/monitoring nếu nguồn thay đổi quy mô.
- Tài liệu vận hành và troubleshooting.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Search không có kết quả từ nguồn riêng | Module chưa đăng ký hoặc task chưa chạy | Kiểm tra backend index và scheduled task |
| Backend báo unknown module | Package chưa cài hoặc import sai | Kiểm tra package name và backend registration |
| API trả 401/403 | Token thiếu quyền hoặc hết hạn | Kiểm tra secret và scope read-only |
| Index run timeout | Nguồn lớn, pagination chậm hoặc timeout thấp | Tối ưu page size, API latency và schedule timeout |
| Chỉ index trang đầu | Cursor không được đọc hoặc truyền sai | Kiểm tra nextCursor và test pagination |
| Kết quả trùng lặp | API trả trùng item hoặc nhiều collator index cùng nội dung | Dùng stable ID/location và loại nguồn trùng |
| Click kết quả trả 404 | location dùng sai base URL hoặc ID | Kiểm tra contentBaseUrl và URL canonical |
| Kết quả cũ vẫn xuất hiện | Index run mới chưa thành công hoặc chưa tới lịch | Kiểm tra scheduler/indexer log |
| Một số tài liệu biến mất | Filter nguồn thay đổi hoặc API phân trang thiếu dữ liệu | So sánh source count và yielded document count |
| Text không tìm thấy từ khóa | Text mapping thiếu body hoặc chứa HTML không chuẩn hóa | Kiểm tra trường text trước khi yield |
| Frontend dùng sai renderer | Predicate không khớp result.type | So sánh Search document type với predicate |
| Người dùng thấy tài liệu không được phép | Chưa cấu hình permission hoặc collator index dữ liệu quá rộng | Kiểm tra visibilityPermission, resourceRef và policy |
| Search index quá lớn | Index nhiều field/binary hoặc duplicate content | Chỉ index nội dung cần tìm kiếm và lọc nguồn |
| Collator lặp cursor vô hạn | API trả cursor không đổi | Phát hiện cursor lặp và dừng task |

### 14.1. Collator không chạy

Kiểm tra theo thứ tự:

1. Search backend đã được đăng ký chưa?
2. Custom module đã được import vào backend chưa?
3. moduleId có trùng module khác không?
4. app-config có đúng key search.collators.knowledgeBase không?
5. Lịch có được tạo thành công không?
6. Log scheduler có hiển thị lần chạy không?
7. Factory có đọc được cấu hình bắt buộc không?

### 14.2. Collator chạy nhưng index rỗng

Kiểm tra API response trước. Sau đó xác minh:

- Response có items không?
- Cursor có tiếp tục đúng không?
- Filter nguồn có loại hết item không?
- Factory có yield trong vòng lặp không?
- Document có được tạo với title/text/location không?
- Task log có error bị catch và bỏ qua không?

### 14.3. Search có kết quả nhưng click không mở được

Location phải là URL tới giao diện người dùng có thể truy cập. Nếu dùng relative path, path phải được resolve đúng trong Backstage frontend. Nếu dùng absolute URL, host phải có thể truy cập từ trình duyệt của developer và không phụ thuộc session backend.

### 14.4. Tài liệu bị lộ qua Search

Kiểm tra Search index chứa những document nào và credential của collator đọc được nguồn nào. Xác định permission ở cấp collator/document, resourceRef và policy. Sau khi sửa, chạy lại index và kiểm thử với user không có quyền.

Nếu dữ liệu nhạy cảm đã được index, chỉ sửa giao diện hoặc ẩn link không đủ. Phải loại nội dung khỏi nguồn index và xác minh index đã được tạo lại thành công.

## 15. Bài tập thực hành cho DEVOPS_BACKSTAGE

Platform Engineering có một Knowledge Base API nội bộ chứa runbook của các service. API trả về cursor pagination với các field id, title, summary, body, serviceName và updatedAt.

Hãy tạo collator tên knowledge-base để đưa runbook vào Backstage Search:

1. Scaffold module bằng yarn new --select search-collator-module.
2. Tạo KnowledgeBaseCollatorFactory triển khai DocumentCollatorFactory.
3. Khai báo type là knowledge-base.
4. Đọc apiBaseUrl, contentBaseUrl và token từ app-config.
5. Gọi API theo cursor pagination.
6. Chuyển mỗi bài thành title, text và location.
7. Đăng ký factory bằng searchIndexRegistryExtensionPoint.
8. Cấu hình schedule mỗi 30 phút và timeout phù hợp.
9. Đăng ký custom backend module cùng Search backend.
10. Viết TestPipeline test cho dữ liệu một trang, nhiều trang và API lỗi.
11. Mở Search page và tìm một runbook bằng từ khóa.
12. Nếu cần, tạo SearchResultListItemBlueprint cho type knowledge-base.
13. Xác định permission nếu một số runbook chỉ dành cho nhóm vận hành.
14. Kiểm tra document đã bị xóa khỏi nguồn sẽ được loại khỏi index sau lần đồng bộ thành công.

**Gợi ý đối chiếu:**

- Factory cần getCollator() trả về Readable.
- execute() có thể là async generator yield IndexableDocument.
- Mỗi document cần title, text và location.
- Factory type là tên document set và phải khớp result.type của frontend predicate.
- Backend module đăng ký collator qua searchIndexRegistryExtensionPoint.
- Lịch được tạo bằng Scheduler Service.
- TestPipeline.fromCollator giúp kiểm tra stream document.
- Search frontend mặc định hiển thị custom result bằng renderer chung.
- Không coi token đọc Knowledge Base là quyền xem nội dung cho mọi Backstage user.

## 16. Checklist production

- [ ] Xác định nguồn dữ liệu và mục đích đưa nguồn đó vào Search.
- [ ] Xác nhận nội dung chưa được Catalog/TechDocs collator index trùng.
- [ ] Chọn document type ổn định và duy nhất.
- [ ] Mỗi document có title, text và location hợp lệ.
- [ ] Location mở được từ trình duyệt của developer.
- [ ] Dùng stable ID và tránh duplicate documents.
- [ ] Pagination xử lý hết dữ liệu mà không giữ toàn bộ nguồn trong bộ nhớ.
- [ ] HTTP errors và response schema được kiểm tra.
- [ ] Có timeout, retry/backoff và giới hạn rate phù hợp.
- [ ] Secret chỉ được đọc từ cấu hình bảo mật.
- [ ] Log không chứa token hoặc nội dung nhạy cảm.
- [ ] Có chính sách visibility/authorization nếu nguồn bị giới hạn quyền.
- [ ] Backend module được đăng ký với Search backend.
- [ ] Schedule phù hợp với freshness và tải hệ thống nguồn.
- [ ] TestPipeline kiểm tra document mapping và lỗi.
- [ ] Kiểm thử pagination và cursor lặp.
- [ ] Search result type khớp frontend predicate nếu có custom renderer.
- [ ] Theo dõi thời gian index, document count và lỗi.
- [ ] Chạy thử với dữ liệu sandbox trước production.
- [ ] Xác minh tài liệu bị xóa/sửa được phản ánh sau lần index thành công.

## 17. Ghi nhớ

- Collator là nguồn cung cấp Search documents; nó không phải search engine.
- Custom collator dùng để đưa dữ liệu từ hệ thống riêng vào Backstage Search.
- Document tối thiểu cần title, text và location.
- DocumentCollatorFactory khai báo type và trả Readable từ getCollator().
- Async generator giúp đọc nguồn lớn theo từng trang và yield document dần.
- searchIndexRegistryExtensionPoint đăng ký factory với Search backend.
- Scheduler Service điều khiển thời điểm collator chạy.
- Backstage Search hiện tập trung scheduled bulk indexing, không mặc định event-driven/incremental.
- Catalog và TechDocs đã có collator riêng; tránh index trùng nội dung.
- Decorator/transformer phù hợp khi chỉ muốn làm giàu document đã có.
- Custom result item là tùy chọn; result type phải khớp factory type.
- Credential đọc nguồn và quyền xem kết quả là hai vấn đề khác nhau.
- Không index nội dung hạn chế quyền nếu chưa thiết kế authorization phù hợp.
- Dùng TestPipeline, kiểm tra pagination, location, lỗi API và document count trước production.

## Tài liệu tham khảo

1. [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/) — scaffold module, DocumentCollatorFactory, async generator, pagination, TestPipeline, schedule và custom result item.
2. [Backstage — Collators](https://backstage.io/docs/features/search/collators/) — Catalog/TechDocs collators, cấu hình schedule và filter.
3. [Backstage — Search Architecture](https://backstage.io/docs/features/search/architecture/) — collator, decorator, indexer, search engine và scheduled bulk indexing.
4. [Backstage — Search Concepts](https://backstage.io/docs/features/search/concepts/) — documents, indices, query translators, collators và decorators.
5. [Backstage — Search Getting Started](https://backstage.io/docs/features/search/getting-started/) — đăng ký Search backend, collator và lịch index.
6. [Backstage — Search Engines](https://backstage.io/docs/features/search/search-engines/) — Lunr, Postgres, Elasticsearch và OpenSearch.
7. [Backstage — Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/) — tùy chỉnh Catalog/TechDocs documents và frontend result extensions.
8. [Backstage — DocumentCollatorFactory API](https://backstage.io/api/next/interfaces/_backstage_plugin-search-common.DocumentCollatorFactory.html) — type, getCollator và visibilityPermission.
9. [Backstage — Search Glossary](https://backstage.io/docs/references/glossary/) — định nghĩa collator, document, decorator và indexer.
