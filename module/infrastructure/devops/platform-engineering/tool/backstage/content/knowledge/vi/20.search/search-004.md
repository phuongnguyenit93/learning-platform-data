# Lựa chọn search engine theo tính năng và module được hỗ trợ

## 1. Mục tiêu bài học

Backstage Search là lớp tích hợp để tìm nội dung trong Developer Portal. Nó kết nối frontend và các plugin cung cấp dữ liệu với một search engine được lựa chọn cho từng Backstage instance. Khi thiết kế Search, nhóm platform phải quyết định hai việc độc lập: engine nào phù hợp với quy mô và yêu cầu vận hành; collator/module nào sẽ đưa dữ liệu mong muốn vào chỉ mục.

Ví dụ, PostgreSQL phù hợp khi Backstage đã sử dụng PostgreSQL và chỉ mục có quy mô vừa. Elasticsearch/OpenSearch phù hợp khi tổ chức cần một cụm tìm kiếm chuyên dụng và muốn tinh chỉnh query hoặc index. Lunr tiện cho phát triển local, nhưng tài liệu Backstage không khuyến nghị dùng làm engine production. Dù chọn engine nào, muốn tìm Software Catalog, TechDocs, Stack Overflow hay wiki nội bộ thì vẫn cần collator tương ứng.

Bài học thuộc chương **Tìm kiếm** của module **DEVOPS_BACKSTAGE**. Module kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Sau bài này, bạn có thể:

- Phân biệt Search backend, search engine, collator, document, index và query translator.
- So sánh Lunr, PostgreSQL và Elasticsearch/OpenSearch theo tính năng, quy mô và chi phí vận hành.
- Chọn engine theo database hiện có, số lượng tài liệu, yêu cầu relevance và năng lực vận hành.
- Xác định module lập chỉ mục Software Catalog, TechDocs và Stack Overflow.
- Phân biệt engine module với collator module.
- Bổ sung nguồn dữ liệu bằng community collator hoặc custom collator.
- Cấu hình backend và frontend Search, lịch index, filter và query.
- Kiểm thử, giám sát và xử lý sự cố của search index.

## 2. Kiến trúc Search: engine lưu chỉ mục, collator cung cấp dữ liệu

### 2.1. Các thành phần

Backstage Search không phải một search engine. Đây là lớp tích hợp với các thành phần:

- **Search backend** nhận truy vấn từ frontend, quản lý index và phối hợp các module.
- **Search engine** lưu trữ chỉ mục và thực hiện truy vấn.
- **Collator** lấy dữ liệu từ một nguồn, chuyển thành các document có thể tìm kiếm.
- **Decorator** bổ sung, biến đổi hoặc lọc metadata giữa collator và indexer.
- **Query translator** chuyển truy vấn trừu tượng của Backstage thành truy vấn mà engine cụ thể hiểu.
- **Search frontend** hiển thị ô tìm kiếm, bộ lọc, loại kết quả và danh sách kết quả.

Một document tối thiểu có các trường title, text và location. Có thể thêm kind, owner, tags, namespace hoặc lifecycle để hiển thị và lọc kết quả.

### 2.2. Luồng dữ liệu

```mermaid
flowchart TD
    A["Software Catalog"] --> C["Catalog collator"]
    B["TechDocs"] --> D["TechDocs collator"]
    X["Wiki / ADR / API nội bộ"] --> E["Community hoặc custom collator"]
    C --> F["Documents"]
    D --> F
    E --> F
    F --> G["Decorator / metadata transform"]
    G --> H["Search indexer"]
    H --> I["Lunr / PostgreSQL / Elasticsearch / OpenSearch"]
    U["Search frontend"] --> Q["Search backend API"]
    Q --> T["Query translator"]
    T --> I
    I --> Q
    Q --> U
```

Ví dụ, Catalog collator có thể tạo document cho Component payments-api; TechDocs collator tạo document cho từng trang tài liệu; custom collator có thể tạo document cho bài viết runbook trong hệ thống nội bộ.

### 2.3. Engine module và collator module

| Module | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| @backstage/plugin-search-backend | Search API và điều phối nền tảng | Backend Search |
| @backstage/plugin-search-backend-module-pg | Kết nối engine PostgreSQL | Lưu và truy vấn index trong PostgreSQL |
| @backstage/plugin-search-backend-module-elasticsearch | Kết nối Elasticsearch/OpenSearch | Lưu và truy vấn index trong cụm search |
| @backstage/plugin-search-backend-module-catalog | Đưa entity Catalog vào index | Component, API, System, Resource |
| @backstage/plugin-search-backend-module-techdocs | Đưa trang TechDocs vào index | Hướng dẫn, kiến trúc, runbook |
| @backstage/plugin-search-backend-module-stack-overflow-collator | Đưa câu hỏi Stack Overflow vào index | Câu hỏi kỹ thuật |

Engine module quyết định nơi lưu và cách truy vấn document. Collator module quyết định document nào được tạo từ nguồn dữ liệu. Cài Elasticsearch module không tự làm cho nội dung Confluence hoặc GitHub Discussions xuất hiện trong kết quả; cần cài collator cho từng nguồn đó.

## 3. So sánh ba search engine được hỗ trợ

Tài liệu Backstage hiện hành liệt kê Lunr, PostgreSQL và Elasticsearch/OpenSearch. Elasticsearch/OpenSearch và Lunr được đánh dấu hỗ trợ; PostgreSQL được đánh dấu community-supported.

### 3.1. Bảng so sánh

| Tiêu chí | Lunr | PostgreSQL | Elasticsearch / OpenSearch |
| --- | --- | --- | --- |
| Kiểu triển khai | In-memory trong Search backend | Dùng PostgreSQL đã có của Backstage | Cụm search riêng hoặc dịch vụ managed |
| Module | Search backend tích hợp sẵn | search-backend-module-pg | search-backend-module-elasticsearch |
| Hỗ trợ theo docs | Supported | Community supported | Supported |
| Phiên bản | Đi kèm Search backend | PostgreSQL 12 trở lên | Elasticsearch 8.19 trở lên; OpenSearch 1.x và 2.x |
| Dịch vụ bổ sung | Không | Không nếu đã có PostgreSQL | Có cluster/service search riêng |
| Phù hợp | Local development, demo | Portal vừa, muốn tận dụng PostgreSQL | Cần search service chuyên dụng và khả năng tinh chỉnh |
| Giới hạn | Index trong memory; không khuyến nghị production | Cần PostgreSQL 12+; tài liệu nêu hiệu năng tốt với hàng chục nghìn document | Cần vận hành cluster, xác thực, dung lượng index và nâng cấp tương thích |

Không chọn engine chỉ theo số document. Cần đo thời gian index, query latency, concurrency, kích thước document, số backend node, độ mới dữ liệu và khả năng vận hành của đội platform.

### 3.2. Lunr: phát triển local

Lunr là engine in-memory tích hợp trong Search backend và là mặc định trong scaffold app chưa thay đổi cấu hình. Cài Search backend:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend
```

Đăng ký backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@backstage/plugin-search-backend'));
backend.start();
```

Lunr phù hợp để phát triển UI Search, demo hoặc thử nghiệm collator. Index nằm trong memory của tiến trình và cần được tạo lại khi restart. Khi có nhiều backend node, mỗi node có thể giữ trạng thái index khác nhau nếu lịch refresh không được điều phối. Tài liệu Backstage khuyến cáo dùng PostgreSQL hoặc Elasticsearch/OpenSearch cho production.

### 3.3. PostgreSQL: tận dụng database hiện có

PostgreSQL Search dùng database manager mà các plugin Backstage khác cũng sử dụng. Tài liệu yêu cầu PostgreSQL 12 trở lên và mô tả hiệu năng phù hợp với hàng chục nghìn indexed documents.

Cài module:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-pg
```

Đăng ký backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.start();
```

Nếu ứng dụng đã cấu hình PostgreSQL, module PG có thể dùng cấu hình database đó. Không cần khai báo một PostgreSQL server thứ hai chỉ dành cho Search.

Module có tùy chọn highlight:

```yaml
search:
  pg:
    highlightOptions:
      useHighlight: true
      maxWord: 35
      minWord: 15
      shortWord: 3
      highlightAll: false
      maxFragments: 0
```

Highlight sử dụng ts_headline của PostgreSQL. Nếu việc tạo headline ảnh hưởng hiệu năng, có thể tắt:

```yaml
search:
  pg:
    highlightOptions:
      useHighlight: false
```

Chọn PostgreSQL khi tổ chức đã có database ổn định, muốn giảm số dịch vụ phải vận hành và chỉ mục ở mức vừa. Nếu index tăng nhanh, query phức tạp hoặc Search ảnh hưởng workload database nghiệp vụ, hãy benchmark và cân nhắc engine chuyên dụng.

### 3.4. Elasticsearch/OpenSearch: search service chuyên dụng

Backstage hỗ trợ Elasticsearch và OpenSearch. Phiên bản hiện hành được tài liệu liệt kê:

| Engine | Phiên bản |
| --- | --- |
| Elasticsearch | 8.19 trở lên |
| OpenSearch | 1.x và 2.x |

Elasticsearch 7.x không còn được hỗ trợ. Từ Backstage v1.55.0, module Elasticsearch dùng client v8 và yêu cầu Elasticsearch tối thiểu 8.19. Provider aws và opensearch dùng OpenSearch client.

Cài và đăng ký module:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-elasticsearch
```

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-elasticsearch'));
backend.start();
```

Ví dụ cấu hình OpenSearch self-hosted:

```yaml
search:
  elasticsearch:
    provider: opensearch
    node: https://search.internal.example.com:9200
    auth:
      username: ${SEARCH_USERNAME}
      password: ${SEARCH_PASSWORD}
```

Ví dụ Elastic Cloud:

```yaml
search:
  elasticsearch:
    provider: elastic
    cloudId: $ELASTIC_CLOUD_ID
    auth:
      username: ${ELASTIC_USERNAME}
      password: ${ELASTIC_PASSWORD}
```

Với AWS OpenSearch, cấu hình provider aws và endpoint. Authentication dùng AWS default credential chain hoặc cơ chế IAM phù hợp với runtime:

```yaml
search:
  elasticsearch:
    provider: aws
    node: https://search-example.eu-west-1.es.amazonaws.com
```

Không lưu mật khẩu, API key hoặc AWS secret trong file cấu hình được commit. Dùng environment variables, secret manager hoặc workload identity.

Elasticsearch/OpenSearch phù hợp khi cần tách workload Search khỏi database nghiệp vụ, có nhiều document type hoặc cần tinh chỉnh truy vấn, batch indexing và index lifecycle. Đội platform cần có năng lực vận hành cluster, shard, storage, backup và authentication.

Search backend có abstraction để tích hợp engine khác, nhưng tài liệu Backstage chỉ liệt kê Lunr, PostgreSQL và Elasticsearch/OpenSearch là các engine có module hỗ trợ sẵn. Nếu dùng engine khác như Solr, tổ chức cần tự xây dựng adapter SearchEngine và query translator phù hợp; không nên coi đó là một module built-in.

### 3.5. Các tính năng truy vấn riêng

Elasticsearch cho phép tinh chỉnh fuzzy matching và prefix length:

```yaml
search:
  elasticsearch:
    queryOptions:
      fuzziness: AUTO
      prefixLength: 3
```

- fuzziness điều chỉnh khoảng cách ký tự cho phép trong kết quả gần đúng.
- prefixLength quy định số ký tự đầu phải khớp chính xác.

Batch size mặc định của Elasticsearch là 1000. Với node nhỏ hoặc thread pool hạn chế, indexing có thể gặp 429 Too Many Requests ở bulk API. Có thể giảm batch size:

```yaml
search:
  elasticsearch:
    batchSize: 100
```

batchKeyField cho phép dùng một field làm _id ổn định cho document khi cần update/lookup thường xuyên. Giá trị này phải duy nhất; nếu hai document dùng cùng giá trị, document sau có thể ghi đè document trước. Hầu hết triển khai không cần tự cấu hình trường này.

## 4. Chọn module theo nguồn dữ liệu cần tìm

### 4.1. Các tích hợp được Backstage Search công bố

Trang Search overview liệt kê Software Catalog, TechDocs và Stack Overflow là các plugin tích hợp với Backstage Search.

| Nguồn dữ liệu | Collator/module | Nội dung được lập chỉ mục |
| --- | --- | --- |
| Software Catalog | @backstage/plugin-search-backend-module-catalog | Entity metadata và nội dung mô tả |
| TechDocs | @backstage/plugin-search-backend-module-techdocs | Trang tài liệu của entity có TechDocs annotation |
| Stack Overflow | @backstage/plugin-search-backend-module-stack-overflow-collator | Câu hỏi từ Stack Exchange API hoặc instance được cấu hình |
| Nguồn nội bộ khác | Community module hoặc custom collator | ADR, wiki, GitHub Discussions, thông báo, runbook |

Stack Overflow được liệt kê trong tích hợp Search overview; tài liệu Collators xếp package collator của nó trong nhóm community. Community module có thể khác nhau về phiên bản, chất lượng bảo trì, authentication và mức độ tương thích với Backstage release đang dùng. Cần kiểm tra package, repository và lịch phát hành trước khi đưa vào production.

Một số community collator được tài liệu liệt kê:

- @backstage-community/plugin-search-backend-module-explore
- @backstage-community/search-backend-module-adr
- @backstage-community/plugin-search-backend-module-announcements
- @backstage-community/plugin-search-backend-module-azure-devops
- @backstage-community/plugin-search-backend-module-confluence-collator
- @backstage-community/plugin-search-backend-module-github-discussions
- @backstage-community/plugin-search-backend-module-report-portal

### 4.2. Catalog collator

Catalog collator đưa entity từ Software Catalog vào index. Người dùng có thể tìm Component, API, System, Resource, Group hoặc entity kind khác theo dữ liệu collator xuất.

Có thể lọc entity được index:

```yaml
search:
  collators:
    catalog:
      filter:
        kind:
          - component
          - api
        spec.lifecycle: production
```

Ví dụ này chỉ lấy Component/API có lifecycle production. Filter dùng cú pháp EntityFilterQuery. Có thể dùng nhiều nhánh điều kiện để tạo các nhóm entity khác nhau.

Lịch mặc định của Catalog collator là 10 phút. Có thể thay đổi:

```yaml
search:
  collators:
    catalog:
      schedule:
        initialDelay:
          seconds: 90
        frequency:
          minutes: 15
        timeout:
          minutes: 5
```

Chỉ lọc entity khi có lý do nghiệp vụ rõ ràng. Nếu loại entity experimental hoặc API khỏi index, người dùng sẽ không tìm thấy chúng bằng Search dù chúng vẫn tồn tại trong Catalog.

### 4.3. TechDocs collator

TechDocs collator lập chỉ mục các trang TechDocs thuộc entity trong Catalog. Theo mặc định, collator tìm entity có annotation backstage.io/techdocs-ref.

Có thể cấu hình lịch riêng:

```yaml
search:
  collators:
    techdocs:
      schedule:
        initialDelay:
          seconds: 90
        frequency:
          minutes: 30
        timeout:
          minutes: 10
```

Nếu tài liệu đã publish nhưng không xuất hiện trong Search, kiểm tra annotation, TechDocs storage, module collator, lịch index và custom filter.

### 4.4. Stack Overflow collator

Stack Overflow collator bổ sung câu hỏi từ Stack Exchange API vào Search. Cài package:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-stack-overflow-collator
```

Đăng ký module:

```ts
backend.add(import('@backstage/plugin-search-backend'));
backend.add(
  import('@backstage/plugin-search-backend-module-stack-overflow-collator'),
);
```

Nguồn API được cấu hình theo môi trường:

```yaml
stackoverflow:
  baseUrl: https://api.stackexchange.com/2.2
```

Với Stack Overflow for Teams hoặc instance riêng, cần xem hướng dẫn của module về API key hoặc Personal Access Token. Không giả định module công khai có thể truy cập dữ liệu private nếu chưa cấu hình xác thực.

### 4.5. Khi nào cần custom collator?

Nếu nguồn dữ liệu chưa có module tương ứng, có thể viết custom collator cho runbook nội bộ, change log, deployment history hoặc bài viết kỹ thuật.

Collator chuyển dữ liệu nguồn thành IndexableDocument với tối thiểu title, text và location. Tạo package bằng template:

```bash
yarn new --select search-collator-module
```

Template sinh backend module và collator factory. Phần lõi minh họa:

```ts
import { Readable } from 'node:stream';
import type {
  DocumentCollatorFactory,
  IndexableDocument,
} from '@backstage/plugin-search-common';

type Runbook = {
  id: string;
  title: string;
  body: string;
};

export class RunbookCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'runbooks';

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    const response = await fetch('https://docs.internal.example/api/runbooks');

    if (!response.ok) {
      throw new Error('Cannot fetch runbooks for search indexing');
    }

    const runbooks = (await response.json()) as Runbook[];

    for (const runbook of runbooks) {
      yield {
        title: runbook.title,
        text: runbook.body,
        location: 'https://docs.internal.example/runbooks/' + runbook.id,
      };
    }
  }
}
```

Đây là phần lõi minh họa; module thực tế còn cần đăng ký collator với searchIndexRegistryExtensionPoint, inject logger/config/scheduler và viết test. Với nguồn lớn, dùng cursor pagination thay vì tải toàn bộ records vào memory. Thêm timeout, retry có giới hạn và xử lý lỗi API để một nguồn dữ liệu không làm treo toàn bộ indexing.

## 5. Cấu hình Search backend và frontend

### 5.1. Frontend Search

Trong frontend system mới, cài hai package:

```bash
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
```

Search page được tự động phát hiện và cung cấp route /search, mục Search trên sidebar và search modal. Các plugin frontend như Catalog và TechDocs có thể cung cấp result list item extension tương ứng.

### 5.2. Backend dùng PostgreSQL, Catalog và TechDocs

Một cấu hình khởi đầu cho portal đã có PostgreSQL:

```bash
yarn --cwd packages/backend add \
  @backstage/plugin-search-backend \
  @backstage/plugin-search-backend-module-pg \
  @backstage/plugin-search-backend-module-catalog \
  @backstage/plugin-search-backend-module-techdocs
```

Trong packages/backend/src/index.ts:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
```

Nếu dùng Elasticsearch/OpenSearch, thay module pg bằng elasticsearch và khai báo kết nối trong app-config.yaml. Hãy chọn một engine theo kiến trúc và kiểm tra cấu hình của phiên bản đang chạy.

### 5.3. Frontend result type và filter

Search page tự phát hiện result list item extensions được cung cấp bởi plugin đã cài. Có thể bổ sung filter hoặc result renderer riêng bằng blueprint của @backstage/plugin-search-react/alpha trong frontend system mới.

Ví dụ tạo renderer cho document type runbooks:

```ts
import { SearchResultListItemBlueprint } from '@backstage/plugin-search-react/alpha';

export const RunbookSearchResult = SearchResultListItemBlueprint.make({
  name: 'runbook-result',
  params: {
    predicate: result => result.type === 'runbooks',
    component: async () => {
      const { RunbookResultItem } = await import('./RunbookResultItem');
      return RunbookResultItem;
    },
  },
});
```

Đặt predicate đủ cụ thể. Khi nhiều extension cùng khớp, extension đầu tiên được chọn; renderer fallback không có predicate nên đặt cuối. Với ứng dụng dùng frontend system cũ, cách cài đặt và tùy biến khác; hãy theo đúng tài liệu của frontend system đang sử dụng.

## 6. Query, ranking và metadata

### 6.1. Query translator tạo lớp tương thích

Frontend gửi truy vấn trừu tượng gồm search terms, filters và document types. Query translator chuyển các thành phần đó thành truy vấn riêng của engine. Translator đi kèm cung cấp biến đổi cơ bản; tổ chức có thể cần translator riêng để điều chỉnh cách tìm kiếm theo từ vựng nội bộ.

Không nên đưa cú pháp query riêng của Elasticsearch hoặc PostgreSQL trực tiếp vào mọi component frontend. Giữ frontend dùng Search API chung giúp đổi engine hoặc tinh chỉnh backend ít ảnh hưởng UI hơn.

### 6.2. Ranking cần dữ liệu tốt

Kết quả phù hợp phụ thuộc vào cả engine lẫn document mà collator tạo. Các yếu tố có thể cải thiện:

- Tiêu đề dùng tên service/API quen thuộc.
- Text chứa description, tags và từ khóa quan trọng.
- Document có location đúng để mở nguồn.
- Owner, kind, lifecycle và namespace được đưa vào metadata khi phù hợp.
- Loại document được phân biệt rõ để frontend hiển thị đúng.
- Metadata bổ sung như usage hoặc quality có thể được thêm qua decorator.

Decorator chạy giữa collator và indexer, có thể bổ sung field, loại document hoặc thêm document. Ví dụ, có thể thêm thông tin usage vào entity để kết quả service đang được dùng nhiều dễ được nhận biết hơn. Đừng giả định mọi engine sẽ xếp hạng giống nhau; hãy đánh giá bằng bộ truy vấn thực tế của lập trình viên.

### 6.3. Tùy chỉnh document từ Catalog và TechDocs

DefaultCatalogCollatorFactory và DefaultTechDocsCollatorFactory hỗ trợ transformer để tùy chỉnh dữ liệu index. Ví dụ thêm tags vào entity:

```ts
const catalogEntityTransformer = (entity: Entity) => ({
  ...defaultCatalogCollatorEntityTransformer(entity),
  text: [
    entity.metadata.description ?? '',
    ...(entity.metadata.tags ?? []),
  ].join(' '),
});
```

Với TechDocs có thể thêm metadata từ entity hoặc từ từng document. Tuy nhiên, authorization không thể được sửa bằng entityTransformer; location chỉ có thể tùy chỉnh qua locationTemplate. Không xóa hoặc làm sai metadata liên quan tới quyền truy cập để khiến tài liệu riêng tư xuất hiện với người không có quyền.

### 6.4. Highlighting và fuzzy search không giống nhau

PostgreSQL module cung cấp highlight options thông qua ts_headline. Elasticsearch module có tùy chọn fuzziness và prefix length. Các khả năng này không hoàn toàn giống nhau giữa engine.

Khi lựa chọn engine, lập bộ truy vấn đại diện:

- Tên service viết đúng và viết sai một vài ký tự.
- Từ khóa nằm trong title so với nằm trong body.
- Tên viết tắt và alias nội bộ.
- Filter theo kind, owner hoặc lifecycle.
- Truy vấn tiếng Việt có dấu và không dấu nếu portal cần hỗ trợ cả hai.
- Truy vấn trả về nhiều document cùng loại và khác loại.

So sánh precision, recall, thời gian phản hồi và chất lượng snippet trên chính dữ liệu của tổ chức. Không chỉ dựa vào demo với một vài từ khóa tiếng Anh.

## 7. Lịch index và độ mới dữ liệu

### 7.1. Search index được rebuild theo lịch

Backstage Search tập trung vào lập chỉ mục bulk theo lịch, không cung cấp event-driven hoặc incremental index management như mục tiêu mặc định của kiến trúc. Mỗi collator có thể có lịch riêng. Catalog thường cần refresh thường xuyên hơn kho tài liệu ít thay đổi.

Ví dụ:

```yaml
search:
  collators:
    catalog:
      schedule:
        frequency:
          minutes: 10
        timeout:
          minutes: 5
    techdocs:
      schedule:
        frequency:
          minutes: 30
        timeout:
          minutes: 15
```

Chọn frequency theo tốc độ thay đổi dữ liệu và thời gian hoàn thành một lần indexing. Nếu timeout ngắn hơn thời gian collator thực tế cần, job có thể liên tục thất bại hoặc không hoàn thành.

### 7.2. Triển khai nhiều backend node

Khi nhiều backend node cùng chạy Search, lịch indexing phải được điều phối để tránh các node đồng thời rebuild một index. Scheduler phân tán của Backstage thường xử lý việc phối hợp này. Với Lunr in-memory, index của từng process không tự chia sẻ; vì vậy triển khai nhiều node có thể tạo kết quả khác nhau nếu mỗi node có lịch và trạng thái riêng.

Đây là một lý do nữa để chọn engine production có storage dùng chung thay vì Lunr.

### 7.3. Theo dõi độ mới và chất lượng index

Nên theo dõi:

- Lần chạy thành công gần nhất của từng collator.
- Thời gian chạy và số document được index.
- Số lỗi khi đọc API nguồn hoặc khi ghi engine.
- Tỷ lệ truy vấn không có kết quả.
- Query latency theo document type.
- Tình trạng dung lượng, memory, connection pool và bulk queue.
- Độ trễ giữa lúc cập nhật Catalog/TechDocs và lúc kết quả mới xuất hiện.

Một Search page phản hồi nhanh nhưng dữ liệu index cũ vẫn là trải nghiệm tìm kiếm kém. Cần theo dõi cả query path và indexing path.

## 8. Bảo mật và quyền truy cập

Search có thể gom nhiều nguồn dữ liệu vào một giao diện. Trước khi index một nguồn, xác định người dùng nào được phép đọc nó. Đặc biệt với wiki, issue, Stack Overflow for Teams hoặc runbook private:

- Chỉ index nội dung mà Backstage được phép truy cập.
- Dùng service identity có quyền đọc tối thiểu.
- Không đưa token, secret, private URL hoặc nội dung nhạy cảm vào text.
- Xác minh quyền đọc ở nơi đích; link trong Search không tự cấp quyền.
- Bảo đảm metadata authorization của Search được giữ nguyên.
- Không coi filter UI là ranh giới bảo mật; quyền cần được kiểm tra ở backend và nguồn dữ liệu.
- Nếu nguồn hỗ trợ phân quyền theo người dùng, cần thiết kế cách đồng bộ hoặc kiểm tra quyền tương ứng; không index toàn bộ nội dung private bằng một tài khoản service rộng quyền rồi hiển thị cho mọi người.

Với Elasticsearch/OpenSearch, bật TLS và authentication. Dùng API key hoặc service credential giới hạn quyền index/query theo nhu cầu. Luân chuyển secret và không commit credential vào repository.

## 9. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Search page không xuất hiện | Frontend plugin chưa cài hoặc frontend system cấu hình khác | Kiểm tra package Search, plugin-search-react và route |
| Search API trả lỗi | Backend Search chưa đăng ký hoặc engine module thiếu | Kiểm tra backend.add và log startup |
| Có Catalog nhưng không có TechDocs | Thiếu TechDocs collator hoặc entity chưa có annotation | Kiểm tra module TechDocs và backstage.io/techdocs-ref |
| Không thấy Stack Overflow | Chưa cài collator, sai base URL hoặc API credential | Kiểm tra module và cấu hình stackoverflow |
| Kết quả cũ | Lịch collator chưa chạy hoặc job thất bại | Kiểm tra scheduler, timeout và log indexing |
| Lunr trả kết quả không nhất quán | Nhiều backend node giữ index memory riêng | Dùng engine có storage dùng chung cho production |
| PostgreSQL connection error | PostgreSQL chưa đạt version hoặc database config sai | Xác nhận PostgreSQL 12+ và database manager |
| Elasticsearch 401/403 | Credential hoặc role thiếu quyền | Kiểm tra authentication, role index và query |
| Elasticsearch 429 khi bulk | Batch size lớn so với thread pool | Giảm search.elasticsearch.batchSize và benchmark lại |
| Elasticsearch 7 không kết nối sau upgrade | Backstage v1.55 yêu cầu Elasticsearch 8.19+ | Nâng cấp cluster hoặc lập kế hoạch migration |
| Kết quả không được highlight | Highlight config tắt hoặc engine xử lý khác | Kiểm tra search.pg.highlightOptions hoặc query config |
| Custom collator làm index chậm | Tải toàn bộ dữ liệu, API nguồn chậm hoặc pagination kém | Dùng cursor pagination, timeout và đo thời gian fetch |
| Kết quả không có snippet | Document thiếu text hoặc transformer thay nội dung sai | Kiểm tra title, text, location |
| Tài liệu private xuất hiện sai người | Collator không giữ metadata quyền hoặc nguồn index không phù hợp | Rà soát authorization và cách truy cập nguồn |

## 10. Bài thực hành: chọn engine và module cho Developer Portal

### Bối cảnh

Portal nội bộ hiện có PostgreSQL cho Catalog và Scaffolder. Người dùng cần tìm Component, API và TechDocs. Nhóm platform cũng muốn lập chỉ mục wiki vận hành và câu hỏi Stack Overflow for Teams. Tổng dữ liệu dự kiến ban đầu khoảng 15.000 document, có thể tăng theo số service và tài liệu.

### Các bước thực hiện

1. Ghi nhận số lượng entity, TechDocs page và nguồn dữ liệu cần index.
2. Xác minh PostgreSQL đang dùng đạt phiên bản 12 trở lên.
3. Dùng PostgreSQL Search module làm baseline vì portal đã có PostgreSQL và quy mô ban đầu ở mức vừa.
4. Cài Search backend, PostgreSQL engine module, Catalog collator và TechDocs collator.
5. Cài frontend Search plugin và kiểm tra route /search.
6. Đặt lịch Catalog 10 phút và TechDocs 30 phút; theo dõi thời gian thực tế để điều chỉnh.
7. Tạo bộ truy vấn kiểm thử cho tên service, API, owner, tag và cụm từ trong TechDocs.
8. Cài Stack Overflow collator và cấu hình API endpoint/credential phù hợp với Teams.
9. Tạo custom collator cho wiki vận hành; mỗi document có title, text, location và metadata cần thiết.
10. Lọc dữ liệu wiki theo quyền truy cập và kiểm tra không index nội dung không được phép.
11. Kiểm tra query latency, indexing duration, số document và chất lượng kết quả.
12. Nếu workload vượt khả năng PostgreSQL hoặc cần tinh chỉnh search chuyên sâu, benchmark Elasticsearch/OpenSearch bằng cùng bộ dữ liệu và truy vấn.
13. Nếu chọn Elasticsearch/OpenSearch, xác minh version hỗ trợ, authentication, TLS, batch size, index retention và backup.
14. Ghi lại quyết định engine/module, lý do chọn, yêu cầu vận hành và cách rollback.

### Tiêu chí hoàn thành

- Engine được chọn theo workload, tính năng và năng lực vận hành.
- Module engine và các collator được phân biệt rõ.
- Catalog và TechDocs xuất hiện trong Search.
- Stack Overflow hoặc wiki xuất hiện thông qua collator tương ứng.
- Lịch index phù hợp với độ mới dữ liệu.
- Bộ truy vấn kiểm thử có kết quả phù hợp và thời gian phản hồi đo được.
- Không index dữ liệu private vượt quyền.
- Có quy trình theo dõi lỗi indexing và độ trễ dữ liệu.
- Có phương án nâng cấp hoặc chuyển engine khi quy mô tăng.

### Câu hỏi tự kiểm tra

1. Vì sao Backstage Search không đồng nghĩa với một search engine cụ thể?
2. Collator khác engine module như thế nào?
3. Vì sao Lunr phù hợp cho local development nhưng không được khuyến nghị cho production?
4. PostgreSQL Search yêu cầu tối thiểu phiên bản nào?
5. Khi nào nên dùng Elasticsearch/OpenSearch thay PostgreSQL?
6. Vì sao cài engine module không làm cho mọi plugin tự động có dữ liệu trong index?
7. Catalog và TechDocs collator có vai trò gì?
8. Khi nào cần community collator hoặc custom collator?
9. Query translator giúp gì khi đổi engine?
10. Vì sao Search index thường có độ trễ so với dữ liệu nguồn?
11. batchSize ảnh hưởng ra sao tới Elasticsearch indexing?
12. Vì sao filter ở frontend không thể thay thế authorization ở backend?

## 11. Nguyên tắc lựa chọn search engine và module

- Chọn Lunr cho local development và thử nghiệm.
- Cân nhắc PostgreSQL khi đã có PostgreSQL 12+ và quy mô index vừa.
- Cân nhắc Elasticsearch/OpenSearch khi cần search cluster chuyên dụng và khả năng tinh chỉnh truy vấn.
- Kiểm tra Elasticsearch 8.19+ hoặc OpenSearch 1.x/2.x theo tài liệu hiện hành.
- Chọn engine module riêng với collator module theo từng nguồn dữ liệu.
- Cài Catalog và TechDocs collator nếu muốn tìm entity và trang tài liệu.
- Dùng Stack Overflow/community/custom collator cho nguồn ngoài các tích hợp cơ bản.
- Dùng query translator và decorator để điều chỉnh truy vấn và metadata có căn cứ.
- Điều chỉnh lịch indexing theo tốc độ thay đổi của nguồn.
- Đo query latency, indexing duration và độ mới dữ liệu trước khi quyết định mở rộng.
- Giữ authorization và credential an toàn khi index nội dung nội bộ.
- Kiểm tra tương thích package và migration notes trước khi nâng cấp Backstage.

## Tài liệu tham khảo

- [Backstage — Search Documentation](https://backstage.io/docs/features/search/): tính năng và danh sách plugin/engine được hỗ trợ.
- [Backstage — Search Engines](https://backstage.io/docs/features/search/search-engines/): Lunr, PostgreSQL, Elasticsearch/OpenSearch, phiên bản và cấu hình.
- [Backstage — Search Concepts](https://backstage.io/docs/features/search/concepts/): engine, query translator, document, collator, decorator và scheduler.
- [Backstage — Collators](https://backstage.io/docs/features/search/collators/): Catalog, TechDocs, Stack Overflow và community collators.
- [Backstage — Getting Started with Search](https://backstage.io/docs/features/search/getting-started/): cài frontend/backend và cấu hình module.
- [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/): tạo collator module và kiểm thử document.
- [Backstage — Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/): tùy chỉnh Catalog/TechDocs index, Search API và frontend.
- [Backstage — Release v1.55.0](https://backstage.io/docs/releases/v1.55.0/): thay đổi Elasticsearch client và yêu cầu phiên bản tối thiểu.
