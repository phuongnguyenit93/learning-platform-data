# Kiến trúc Search frontend, backend và search engine

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ cho lập trình viên. Khi số lượng Component, API, tài liệu kỹ thuật, hướng dẫn vận hành và công cụ DevOps tăng lên, developer cần một cách tìm kiếm thống nhất để khám phá thông tin từ nhiều plugin và nguồn dữ liệu.

Backstage Search cung cấp nền tảng tìm kiếm có thể mở rộng. Search frontend cung cấp trang, hộp tìm kiếm, bộ lọc và cách hiển thị kết quả. Search backend nhận truy vấn, lập chỉ mục nội dung và kết nối tới search engine. Các **collator** lấy dữ liệu từ Catalog, TechDocs hoặc hệ thống bên ngoài; **decorator** có thể bổ sung metadata; **indexer** chuyển các document vào engine đã chọn.

Bài học giúp người học:

- Hiểu vì sao Backstage Search không phải một search engine độc lập.
- Phân biệt Search frontend, Search backend, collator, decorator, indexer và search engine.
- Mô tả hai luồng query và indexing trong hệ thống.
- Chọn Lunr, PostgreSQL hoặc Elasticsearch/OpenSearch theo quy mô.
- Cài đặt và đăng ký Search frontend/backend cùng các collator.
- Điều chỉnh lịch indexing, filter nội dung và cấu hình engine.
- Mở rộng Search bằng custom collator, transformer và result component.
- Vận hành, bảo mật và xử lý lỗi tìm kiếm trong developer portal.

## 2. Search là nền tảng kết nối, không phải search engine

Backstage Search tạo một lớp giao tiếp thống nhất giữa các plugin trong Backstage và search engine do tổ chức lựa chọn. Search có thể tìm entity trong Software Catalog, tài liệu TechDocs và nội dung từ nguồn khác như knowledge base, ADR, wiki hoặc hệ thống nội bộ.

Điều này có nghĩa:

- **Search frontend** chịu trách nhiệm nhận truy vấn và trình bày kết quả.
- **Search backend** cung cấp API truy vấn và điều phối indexing.
- **Collator** thu thập nội dung từ một nguồn và chuyển thành document có thể index.
- **Decorator** bổ sung metadata cho document đã được collator tạo.
- **Indexer** ghi document vào index của search engine.
- **Search engine** lưu index và thực thi truy vấn thực tế.

~~~mermaid
flowchart TB
  subgraph Frontend["Search frontend"]
    Page["Search page / modal"]
    Query["Search API client"]
    Filters["Filters / result types"]
    Results["Result list items"]
    Page --> Query
    Page --> Filters
    Query --> Results
  end
  subgraph Backend["Search backend"]
    API["Search query API"]
    Translator["Query translator"]
    Indexer["Indexer"]
    Collators["Collators"]
    Decorators["Decorators"]
    API --> Translator
    Collators --> Decorators --> Indexer
  end
  Engine[("Search engine<br/>Lunr / PostgreSQL / Elasticsearch / OpenSearch")]
  Sources["Catalog / TechDocs / SCM / Wiki / Internal APIs"]
  Query --> API
  Translator <--> Engine
  Sources --> Collators
  Indexer --> Engine
~~~

Search không bắt buộc mọi nội dung phải là entity của Software Catalog. Một plugin có thể cung cấp document riêng miễn là document tuân theo contract của Search. Tổ chức cũng có thể thay engine mà vẫn giữ cùng frontend và các collator, nếu engine module hỗ trợ contract backend tương ứng.

## 3. Hai luồng chính: query và indexing

### 3.1. Luồng query — người dùng tìm kiếm

Khi developer nhập từ khóa:

1. Search page hoặc Search modal nhận từ khóa, filter và loại kết quả mong muốn.
2. Frontend Search API gửi truy vấn tới Search backend.
3. Backend chuẩn hóa truy vấn và chuyển nó qua query translator phù hợp.
4. Translator tạo truy vấn tương ứng với search engine.
5. Engine tìm document trong index và trả kết quả/ranking.
6. Backend trả document cùng metadata cần thiết cho frontend.
7. Frontend chọn result list item phù hợp với loại document và hiển thị link tới tài nguyên gốc.

~~~mermaid
sequenceDiagram
  actor Developer
  participant UI as Search frontend
  participant API as Search backend API
  participant Translator as Query translator
  participant Engine as Search engine
  Developer->>UI: Nhập từ khóa và filter
  UI->>API: Gửi query
  API->>Translator: Chuẩn hóa query
  Translator->>Engine: Engine-specific query
  Engine-->>Translator: Ranked documents
  Translator-->>API: Search results
  API-->>UI: Documents + metadata
  UI-->>Developer: Result items và liên kết
~~~

Frontend không cần biết query syntax riêng của PostgreSQL hay Elasticsearch. Query translator giúp giữ một API truy vấn thống nhất trong khi engine module xử lý khác biệt của từng engine.

### 3.2. Luồng indexing — đưa nội dung vào index

Luồng indexing thường chạy theo lịch:

1. Scheduler kích hoạt collator theo cấu hình.
2. Collator đọc nguồn dữ liệu, ví dụ Catalog hoặc TechDocs.
3. Collator chuyển dữ liệu thành document gồm tối thiểu title, text và location.
4. Decorator có thể bổ sung owner, tags, namespace hoặc metadata liên quan.
5. Indexer ghi batch document vào engine.
6. Engine cập nhật index và cho phép query tìm nội dung mới.

~~~mermaid
flowchart LR
  Schedule["Scheduler"]
  Catalog["Catalog collator"]
  Docs["TechDocs collator"]
  Custom["Custom collator"]
  Decorator["Decorators"]
  Indexer["Indexer / bulk writer"]
  Engine[("Search index")]
  Schedule --> Catalog
  Schedule --> Docs
  Schedule --> Custom
  Catalog --> Decorator
  Docs --> Decorator
  Custom --> Decorator
  Decorator --> Indexer --> Engine
~~~

Một điểm quan trọng của kiến trúc hiện tại: Backstage Search tập trung vào **scheduled, bulk index management**. Thiết kế mặc định không nhắm tới việc cập nhật index theo từng event hoặc incremental indexing theo thời gian thực. Vì vậy, thời điểm một thay đổi trong Catalog hoặc TechDocs xuất hiện trong Search phụ thuộc vào lịch collator và thời gian hoàn thành indexing.

## 4. Các thành phần trong Search frontend

### 4.1. Search plugin và Search React library

Các package frontend chính:

| Package | Vai trò |
| --- | --- |
| `@backstage/plugin-search` | Search plugin và trải nghiệm Search page |
| `@backstage/plugin-search-react` | React components, hooks, Search API và extension cho giao diện |
| `@backstage/plugin-search-common` | Kiểu dữ liệu và contract dùng chung giữa frontend/backend |

Với frontend system mới, cài Search plugin và Search React:

~~~sh
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
~~~

Trong ứng dụng mới dùng frontend system hiện hành, feature discovery tự phát hiện Search page và các extension kết quả do plugin đã cài cung cấp. Người dùng có thể mở Search page tại `/search`, dùng mục điều hướng Search hoặc mở Search modal từ sidebar.

Ứng dụng vẫn dùng frontend system cũ cần làm theo hướng dẫn cài đặt dành cho old frontend system. Không trộn ví dụ extension blueprint của frontend system mới với cách khai báo route/component của ứng dụng cũ.

### 4.2. Search page và Search modal

Search page thường phục vụ truy vấn đầy đủ với ô nhập từ khóa, bộ lọc theo loại document hoặc metadata, danh sách kết quả và result item được chọn theo document type. Search modal phù hợp với thao tác tìm nhanh từ bất kỳ vị trí nào trong portal. Cả hai giao diện có thể dùng cùng Search API backend.

### 4.3. Cấu hình Search page

Một ví dụ cấu hình frontend system mới:

~~~yaml
app:
  extensions:
    - page:search:
        config:
          noTrack: true
~~~

`noTrack` có thể tắt việc tracking tương tác với kết quả tìm kiếm của Search page. Tùy phiên bản và nhu cầu analytics, hãy quyết định có bật tracking hay không và tuân theo chính sách dữ liệu nội bộ.

### 4.4. Result list items

Mỗi loại document có thể có cách trình bày riêng:

- Catalog result hiển thị tên entity, kind, owner hoặc mô tả.
- TechDocs result hiển thị tiêu đề trang tài liệu và đường dẫn.
- Runbook result có thể hiển thị service, môi trường và trạng thái tài liệu.
- ADR result có thể hiển thị trạng thái quyết định và ngày cập nhật.

Các plugin Catalog và TechDocs cung cấp result list item riêng. Search page mới tự phát hiện các extension này khi plugin tương ứng được cài. Với loại document riêng, có thể tạo result component và đăng ký extension theo `SearchResultListItemBlueprint`.

### 4.5. Search filters

Filter giúp người dùng giới hạn kết quả theo loại tài liệu, kind, owner, namespace hoặc metadata mà document đã index. Search frontend hiện cung cấp extension để plugin bổ sung filter và filter result type.

Filter chỉ có thể lọc trên field được đưa vào index và được backend/engine hỗ trợ. Nếu muốn lọc theo owner, collator/decorator cần đưa owner vào document trước khi index.

## 5. Các thành phần trong Search backend

### 5.1. Backend plugin và backend libraries

| Package | Trách nhiệm |
| --- | --- |
| `@backstage/plugin-search-backend` | Search backend plugin, API và indexing orchestration |
| `@backstage/plugin-search-backend-node` | Abstraction/node APIs cho collator, indexer, decorator và engine integration |
| `@backstage/plugin-search-common` | Document/query contracts dùng chung |
| `@backstage/plugin-search-backend-module-pg` | Search engine module dùng PostgreSQL |
| `@backstage/plugin-search-backend-module-elasticsearch` | Search engine module dùng Elasticsearch/OpenSearch |
| `@backstage/plugin-search-backend-module-catalog` | Collator cho Software Catalog |
| `@backstage/plugin-search-backend-module-techdocs` | Collator cho TechDocs |

Backend plugin cung cấp API truy vấn và indexing framework. Engine module kết nối framework với nơi lưu index. Collator module đăng ký các nguồn document. Có thể cài các module riêng biệt để chỉ index những nguồn tổ chức cần.

### 5.2. Search query API

Search frontend dùng Search API để gửi query và nhận document. API mặc định giao tiếp với Search backend. Khi tổ chức có một backend tìm kiếm riêng, có thể triển khai `SearchApi` tùy chỉnh và thay API extension frontend bằng implementation đó.

Chỉ nên thay Search API khi cần kết nối một search service bên ngoài hoặc thay đổi giao thức truy vấn đáng kể. Nếu nhu cầu chỉ là bổ sung nguồn dữ liệu, custom collator thường là extension đúng tầng hơn.

### 5.3. Query translator

Query translator chuyển biểu diễn query chung của Backstage thành truy vấn riêng của engine. Lớp này giúp frontend và plugin không phải viết logic riêng cho Lunr, PostgreSQL hay Elasticsearch/OpenSearch.

Khi triển khai custom engine, cần có cách chuyển search terms, document type, filters và ranking/score hoặc các tùy chọn query được hỗ trợ. Không nên để frontend ghép trực tiếp câu truy vấn Elasticsearch hoặc SQL; làm vậy sẽ gắn chặt UI với một engine và gây khó khăn khi đổi hạ tầng.

## 6. Collator: đưa dữ liệu vào Search

Collator là thành phần xác định **nội dung nào có thể được tìm kiếm**. Mỗi collator phụ trách một nguồn hoặc một loại document.

Backstage cung cấp collator tích hợp cho Catalog và TechDocs. Các collator cộng đồng có thể index nội dung từ plugin Explore, ADR, Announcements, Azure DevOps Wiki, Confluence, GitHub Discussions, Stack Overflow hoặc nguồn khác tùy package đang được duy trì.

### 6.1. Document contract

Mỗi document do custom collator phát ra phải có ít nhất:

| Field | Ý nghĩa |
| --- | --- |
| `title` | Tiêu đề kết quả |
| `text` | Nội dung được dùng để tìm kiếm |
| `location` | URL/path để mở tài nguyên gốc |

Document thường có thêm `type` để xác định loại kết quả và các field metadata như owner, namespace, tags hoặc entity reference. Kiểu dữ liệu và các field tùy chọn phải phù hợp với contract `IndexableDocument` của phiên bản đang sử dụng.

Ví dụ một runbook:

~~~ts
const document = {
  title: 'Payments API - Production Runbook',
  text: 'Cách kiểm tra latency, xử lý lỗi thanh toán và rollback deployment.',
  location: '/docs/default/component/payments-api/operations/runbook',
  owner: 'group:commerce/payments-team',
};
~~~

Loại document `runbooks` được xác định bởi thuộc tính `type` của collator factory. `location` phải dẫn tới tài nguyên mà người dùng có thể mở. Tránh tạo link giả, link hết hạn hoặc link yêu cầu credential được nhúng trong URL.

### 6.2. Catalog collator

Catalog collator index các entity trong Software Catalog. Đây là cách giúp developer tìm Component, API, Resource, System, Domain, Group hoặc entity kind khác mà tổ chức cho phép index.

Ví dụ cấu hình filter chỉ index Component và API production:

~~~yaml
search:
  collators:
    catalog:
      filter:
        kind: ['Component', 'API']
        spec.lifecycle: production
~~~

Điều kiện trong cùng object filter được kết hợp bằng AND. Với danh sách các object filter, mỗi object là một nhánh OR. Ví dụ:

~~~yaml
search:
  collators:
    catalog:
      filter:
        - kind: ['API']
          spec.type: openapi
        - kind: ['Component']
          spec.lifecycle: experimental
~~~

Ví dụ trên index API có type OpenAPI hoặc Component có lifecycle experimental. Filter dùng cú pháp EntityFilterQuery của Catalog.

### 6.3. TechDocs collator

TechDocs collator index nội dung tài liệu đã được TechDocs quản lý. Người dùng có thể tìm thấy từ khóa nằm trong trang hướng dẫn, kiến trúc, development hoặc runbook và mở đúng trang tài liệu.

Việc có TechDocs entity trong Catalog chưa đủ để Search hiển thị nội dung nếu TechDocs collator chưa được đăng ký, chưa chạy hoặc chưa đọc được site đã publish. Hãy kiểm tra cả TechDocs pipeline lẫn Search indexing schedule.

### 6.4. Custom collator

Khi muốn index một nguồn chưa có collator, có thể tạo custom collator module. Ví dụ ADR từ repository, wiki nội bộ, incident postmortem, release notes, runbook từ hệ thống quản lý vận hành hoặc nội dung từ CMDB nội bộ.

Custom collator đọc dữ liệu từ nguồn, chuyển mỗi bản ghi thành `IndexableDocument` và phát ra một stream document cho indexer.

## 7. Scheduler và chu kỳ indexing

Catalog và TechDocs collator có lịch mặc định chạy mỗi 10 phút. Có thể thay đổi theo nhu cầu:

~~~yaml
search:
  collators:
    catalog:
      schedule:
        initialDelay:
          seconds: 90
        frequency:
          minutes: 10
        timeout:
          minutes: 15
    techdocs:
      schedule:
        initialDelay:
          seconds: 90
        frequency:
          minutes: 10
        timeout:
          minutes: 20
~~~

Các trường thường dùng:

- `initialDelay`: chờ bao lâu trước lần chạy đầu tiên.
- `frequency`: khoảng thời gian giữa các lần chạy.
- `timeout`: giới hạn thời gian cho một lần chạy.

Lịch nên phù hợp với tốc độ thay đổi nguồn, số lượng document và thời gian index. Chạy quá dày có thể tăng tải Catalog, TechDocs storage và search engine; chạy quá thưa làm nội dung mới xuất hiện chậm.

Với dữ liệu lớn, collator cần phân trang theo cursor thay vì tải toàn bộ record vào memory. Cũng cần giới hạn thời gian gọi API, xử lý rate limit và log lỗi theo nguồn.

### Bulk indexing thay vì event-driven indexing

Kiến trúc Search hiện tập trung vào lịch chạy collator và cập nhật index theo batch. Một commit docs hoặc thay đổi entity không nhất thiết lập tức tạo ra kết quả Search mới. Hãy thiết kế kỳ vọng freshness dựa trên thời điểm source thay đổi, lịch collator bắt đầu, thời gian lấy dữ liệu, thời gian bulk indexing và thời điểm index mới được kích hoạt để query.

Nếu nghiệp vụ yêu cầu cập nhật gần thời gian thực, cần đánh giá giải pháp event-driven riêng hoặc một search service khác; không nên giả định scheduler mặc định của Backstage là event consumer.

## 8. Search engine: chọn nơi lưu và truy vấn index

Backstage hỗ trợ ba lựa chọn phổ biến:

| Engine | Đặc điểm | Khuyến nghị |
| --- | --- | --- |
| **Lunr** | In-memory, cấu hình đơn giản, có sẵn trong Search backend | Local development và thử nghiệm |
| **PostgreSQL** | Dùng database PostgreSQL đã có của Backstage; tránh vận hành thêm search service | Production vừa/nhỏ, khi workload và khả năng query phù hợp |
| **Elasticsearch/OpenSearch** | Search engine chuyên dụng, có khả năng mở rộng và tùy chỉnh query/index | Portal lớn, nhiều document hoặc cần tuning chuyên sâu |

### 8.1. Lunr

Lunr được bật mặc định nếu ứng dụng scaffold chưa cấu hình engine khác:

~~~ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));

backend.start();
~~~

Lunr phù hợp để phát triển các phần khác của Backstage mà chưa cần dựng search service riêng. Tài liệu Backstage không khuyến nghị Lunr cho production vì engine in-memory không phải lựa chọn phù hợp cho triển khai có yêu cầu mở rộng và độ sẵn sàng cao.

### 8.2. PostgreSQL

PostgreSQL Search module sử dụng database PostgreSQL đã được cấu hình cho Backstage, giúp giảm số hệ thống phải vận hành. Search yêu cầu PostgreSQL phiên bản 12 trở lên.

~~~sh
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-pg
~~~

~~~ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));

backend.start();
~~~

PostgreSQL Search là lựa chọn đáng cân nhắc nếu tổ chức đã vận hành PostgreSQL tốt và số document nằm trong phạm vi workload mà database có thể đáp ứng. Theo tài liệu hiện hành, giải pháp được định hướng cho các triển khai cần tìm kiếm hàng chục nghìn document mà không phải duy trì một dịch vụ Elasticsearch riêng.

PostgreSQL engine có tùy chọn highlight kết quả. Ví dụ tắt highlight nếu `ts_headline` ảnh hưởng hiệu năng:

~~~yaml
search:
  pg:
    highlightOptions:
      useHighlight: false
~~~

### 8.3. Elasticsearch và OpenSearch

Backstage hỗ trợ kết nối Elasticsearch/OpenSearch, gồm dịch vụ hosted và cluster tự vận hành. Theo tài liệu Search hiện hành:

- Elasticsearch: phiên bản từ 8.19 trở lên.
- OpenSearch: phiên bản 1.x và 2.x.
- Elasticsearch 7.x không còn được hỗ trợ.

~~~sh
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-elasticsearch
~~~

~~~ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-elasticsearch'));

backend.start();
~~~

Ví dụ cấu hình OpenSearch:

~~~yaml
search:
  elasticsearch:
    provider: opensearch
    node: https://search.example.com
    auth:
      username: search-reader
      password: ${SEARCH_OPENSEARCH_PASSWORD}
~~~

Với Elasticsearch tự host, có thể dùng node URL và credential tương ứng. Với Elastic Cloud, cấu hình provider và Cloud ID. Với Amazon OpenSearch Service, dùng provider AWS và credential chain/SigV4 theo tài liệu của module.

Không commit password/API key vào repository. Dùng biến môi trường hoặc secret manager của môi trường triển khai.

### 8.4. So sánh để lựa chọn

| Tiêu chí | Lunr | PostgreSQL | Elasticsearch/OpenSearch |
| --- | --- | --- | --- |
| Vận hành | Rất đơn giản | Tận dụng database có sẵn | Cần cluster/dịch vụ search |
| Lưu index | Memory | PostgreSQL | Search cluster |
| Production | Không khuyến nghị | Phù hợp nếu workload đáp ứng | Phù hợp quy mô lớn/tuning |
| Tìm kiếm nâng cao | Hạn chế | Dựa trên khả năng PostgreSQL module | Nhiều tùy chọn query/index |
| Mở rộng | Hạn chế trong môi trường nhiều replica | Theo năng lực PostgreSQL | Có thể scale cluster |
| Chi phí vận hành | Thấp cho local | Thấp nếu đã có DB | Cao hơn do hạ tầng riêng |

Không chọn engine chỉ theo số lượng entity Catalog. Hãy ước lượng tổng document, độ dài text TechDocs, tần suất bulk indexing, số query đồng thời, latency mục tiêu, nhu cầu ranking/highlight và khả năng vận hành của đội Platform.

## 9. Cài đặt Search end-to-end

### 9.1. Frontend

~~~sh
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
~~~

Với frontend system mới, Search page được tự động phát hiện sau khi package được cài. Nếu ứng dụng dùng frontend system cũ, cần đăng ký route/page theo hướng dẫn phiên bản đó.

### 9.2. Backend với PostgreSQL, Catalog và TechDocs

~~~sh
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-pg @backstage/plugin-search-backend-module-catalog @backstage/plugin-search-backend-module-techdocs
~~~

~~~ts
const backend = createBackend();

// Các plugin backend khác

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
~~~

Nếu dùng Elasticsearch/OpenSearch, thay module `pg` bằng module `elasticsearch`. Không đăng ký hai engine chỉ vì đã cài cả hai package; chọn engine theo cấu hình và kiến trúc triển khai.

### 9.3. Backend với Elasticsearch/OpenSearch

~~~ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-elasticsearch'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
~~~

Các backend module khác của ứng dụng vẫn được giữ lại. Sau khi backend khởi động, xác nhận Search API hoạt động và collator Catalog/TechDocs đã đăng ký.

## 10. Mở rộng indexing: transformer và decorator

### 10.1. Entity transformer

Catalog collator có thể tùy chỉnh document dựa trên entity bằng `entityTransformer`. Ví dụ thêm field `team` hoặc chuẩn hóa nội dung hiển thị:

~~~ts
const catalogEntityTransformer = (entity: Entity) => ({
  ...defaultCatalogCollatorEntityTransformer(entity),
  team: entity.spec?.owner,
  text: [
    entity.metadata.description,
    entity.spec?.type,
    entity.spec?.lifecycle,
  ]
    .filter(Boolean)
    .join(' '),
});
~~~

Sau đó truyền transformer vào `DefaultCatalogCollatorFactory`. Có thể tùy biến TechDocs collator bằng transformer tương ứng.

Lưu ý: `authorization` và `location` không thể được thay đổi qua `entityTransformer`; `location` có cơ chế cấu hình riêng bằng `locationTemplate`. Không sửa hai field này trong transformer để tránh phá contract hoặc hành vi truy cập.

### 10.2. Decorator

Decorator bổ sung metadata vào document mà collator đã cung cấp. Ví dụ bổ sung owner hoặc team từ Catalog vào TechDocs document, thêm namespace/domain/system, metadata nguồn/môi trường/tag hoặc field phục vụ filter/ranking.

Decorator hữu ích khi nguồn document không biết metadata liên quan. Ví dụ TechDocs page có thể được bổ sung owner từ entity Component tương ứng để người dùng lọc theo team.

### 10.3. Không đưa mọi metadata vào text

Chỉ đưa nội dung hữu ích vào text index. Metadata nên ở field riêng nếu cần filter, display hoặc ranking. Tránh đưa secret, token, email cá nhân hoặc nội dung hạn chế truy cập vào index chỉ vì muốn tăng khả năng tìm kiếm.

## 11. Tạo custom collator cho nguồn nội bộ

Giả sử DEVOPS_BACKSTAGE có hệ thống runbook riêng và muốn developer tìm được tài liệu này từ Search. Có thể scaffold custom collator module:

~~~sh
yarn new --select search-collator-module
~~~

Chọn module ID, ví dụ `runbooks`. Backstage tạo package dạng:

~~~text
plugins/search-backend-module-runbooks/
├── package.json
└── src/
    ├── collator/
    │   ├── RunbooksCollatorFactory.ts
    │   └── RunbooksCollatorFactory.test.ts
    ├── module.ts
    └── index.ts
~~~

### 11.1. Collator factory

Ví dụ rút gọn:

~~~ts
import { Readable } from 'node:stream';
import { Config } from '@backstage/config';
import { LoggerService } from '@backstage/backend-plugin-api';
import {
  DocumentCollatorFactory,
  IndexableDocument,
} from '@backstage/plugin-search-common';
import { RunbooksApiClient } from '../services/RunbooksApiClient';

type Runbook = {
  id: string;
  title: string;
  body: string;
  url: string;
  owner?: string;
};

type RunbooksApi = {
  listRunbooks(): AsyncIterable<Runbook>;
};

export class RunbooksCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'runbooks';

  static fromConfig(
    config: Config,
    options: { logger: LoggerService },
  ): RunbooksCollatorFactory {
    const api = new RunbooksApiClient({
      baseUrl: config.getString('runbooks.baseUrl'),
      logger: options.logger,
    });
    return new RunbooksCollatorFactory(api);
  }

  constructor(private readonly api: RunbooksApi) {}

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    for await (const runbook of this.api.listRunbooks()) {
      yield {
        title: runbook.title,
        text: runbook.body,
        location: runbook.url,
        owner: runbook.owner,
      };
    }
  }
}
~~~

`RunbooksApiClient` là client nội bộ do nhóm Platform triển khai. Client cần xử lý authentication, timeout, pagination, rate limit và lỗi upstream. Dùng async iterator/cursor để không tải toàn bộ runbook vào memory.

### 11.2. Đăng ký collator bằng backend module

Ví dụ theo backend system:

~~~ts
import {
  coreServices,
  createBackendModule,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';
import { searchIndexRegistryExtensionPoint } from '@backstage/plugin-search-backend-node/alpha';
import { RunbooksCollatorFactory } from './collator/RunbooksCollatorFactory';

const DEFAULT_SCHEDULE = {
  frequency: { minutes: 10 },
  timeout: { minutes: 15 },
  initialDelay: { seconds: 3 },
};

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
        const scheduleConfig = config
          .getOptionalConfig('search.collators.runbooks')
          ?.getOptionalConfig('schedule');
        const schedule = scheduleConfig
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(scheduleConfig)
          : DEFAULT_SCHEDULE;

        indexRegistry.addCollator({
          schedule: scheduler.createScheduledTaskRunner(schedule),
          factory: RunbooksCollatorFactory.fromConfig(config, { logger }),
        });
      },
    });
  },
});
~~~

`RunbooksCollatorFactory.fromConfig` là factory do module nội bộ triển khai để đọc endpoint và tạo API client. `searchIndexRegistryExtensionPoint` thuộc API alpha; cần đối chiếu package/version của Backstage workspace trước khi nâng cấp.

Đăng ký module trong backend entry point:

~~~ts
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@internal/plugin-search-backend-module-runbooks'));
~~~

### 11.3. Cấu hình lịch cho custom collator

~~~yaml
search:
  collators:
    runbooks:
      schedule:
        initialDelay:
          seconds: 30
        frequency:
          minutes: 15
        timeout:
          minutes: 10
~~~

Lịch này chỉ là ví dụ. Chọn tần suất theo SLA freshness, số lượng runbook và giới hạn API nguồn. Không đặt timeout ngắn hơn thời gian collator cần để đọc hết nguồn dữ liệu.

### 11.4. Kiểm thử custom collator

Backstage cung cấp `TestPipeline` để chạy collator và xác nhận document output:

~~~ts
import { TestPipeline } from '@backstage/plugin-search-backend-node';

const collator = await factory.getCollator();
const { error, documents } = await TestPipeline.fromCollator(collator).execute();

expect(error).toBeUndefined();
expect(documents).toContainEqual(
  expect.objectContaining({
    title: 'Payments API Production Runbook',
    location: 'https://runbooks.example.com/payments/production',
  }),
);
~~~

Kiểm tra thêm nguồn rỗng, nhiều trang dữ liệu/cursor, record thiếu title hoặc URL, lỗi 401/403/429/5xx, timeout/retry, duplicate document, link không còn tồn tại và field metadata chứa dữ liệu nhạy cảm.

## 12. Tùy chỉnh cách hiển thị kết quả

Nếu custom collator chỉ trả document contract cơ bản, Search có thể dùng result renderer mặc định. Khi cần giao diện riêng cho runbook, có thể tạo frontend module và `SearchResultListItemBlueprint`.

Ví dụ khung đăng ký:

~~~tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { SearchResultListItemBlueprint } from '@backstage/plugin-search-react/alpha';

const runbookResultListItem = SearchResultListItemBlueprint.make({
  name: 'runbooks',
  params: {
    predicate: result => result.type === 'runbooks',
    component: async () => {
      const { RunbookSearchResultListItem } = await import(
        './components/RunbookSearchResultListItem'
      );
      return RunbookSearchResultListItem;
    },
  },
});

export const searchRunbooksFrontendModule = createFrontendModule({
  pluginId: 'search',
  extensions: [runbookResultListItem],
});
~~~

`predicate` cần khớp với `type` của document từ collator. Result component có thể hiển thị owner, environment hoặc loại runbook, nhưng link mở tài liệu phải lấy từ `location` đã được collator xác thực.

Có thể tạo filter riêng bằng `SearchFilterBlueprint` hoặc `SearchFilterResultTypeBlueprint`. Các blueprint hiện nằm trong API alpha; kiểm tra phiên bản và compatibility trước khi sử dụng.

## 13. Elasticsearch/OpenSearch: indexing, batch và retention

Khi dùng Elasticsearch/OpenSearch, cần theo dõi batch indexing và dung lượng index.

### 13.1. Batch size

Elasticsearch engine có batch size mặc định là 1000 document. Nếu cluster có tài nguyên thấp, bulk indexing có thể nhận lỗi `429 Too Many Requests` do giới hạn thread pool hoặc năng lực xử lý.

Có thể giảm batch size:

~~~yaml
search:
  elasticsearch:
    batchSize: 100
~~~

Giảm batch size giúp giảm áp lực mỗi request nhưng có thể làm tăng số request và tổng thời gian indexing. Điều chỉnh dựa trên log, CPU, memory, queue và latency thực tế.

### 13.2. Index prefix

Có thể đặt prefix để phân biệt index của từng môi trường:

~~~yaml
search:
  elasticsearch:
    indexPrefix: backstage-prod-
~~~

Ví dụ index Catalog sẽ có dạng prefix + document type + ngày. Dùng prefix khác nhau cho development, staging và production nếu các môi trường dùng chung cluster.

### 13.3. Index rotation và retention

Elasticsearch indexer tạo index mới cho mỗi lần indexing theo document type rồi chuyển alias sang index mới. Index trước đó được giữ thêm một lần chạy để các query đang thực hiện có thời gian hoàn tất; sau lần indexing thành công tiếp theo, index cũ được xóa.

Vì vậy, cluster cần dung lượng cho index hiện tại, index trước đó đang được giữ và có thể tạm thời thêm một index trong lúc indexing run mới diễn ra. Khi lập sizing, không chỉ tính dung lượng của một index; cần dự phòng shard, replica, segment merge và tăng trưởng document.

### 13.4. Query tuning

Elasticsearch query có thể điều chỉnh fuzziness và prefix length:

~~~yaml
search:
  elasticsearch:
    queryOptions:
      fuzziness: AUTO
      prefixLength: 2
~~~

Fuzziness cho phép khớp từ gần đúng; prefix length yêu cầu một số ký tự đầu phải khớp chính xác. Tăng fuzziness có thể cải thiện tìm kiếm khi người dùng gõ sai nhưng cũng làm tăng kết quả không liên quan. Kiểm tra query thực tế và đánh giá chất lượng ranking trước khi thay đổi.

## 14. Bảo mật và quyền truy cập

Search làm tăng khả năng khám phá dữ liệu, vì vậy nội dung được index cần được chọn cẩn thận:

- Không index token, password, private key hoặc credential.
- Không đưa nội dung restricted vào index dùng chung nếu chưa có mô hình authorization phù hợp.
- Đảm bảo collator chỉ đọc nguồn mà backend identity được phép truy cập.
- Giới hạn endpoint và credential của custom collator.
- Không cho frontend tự tạo link hoặc query để truy cập tài nguyên nội bộ tùy ý.
- Giữ `location` trỏ tới URL/path hợp lệ, không nhúng token vào query string.
- Review dữ liệu được bổ sung bởi transformer/decorator trước khi index.
- Không coi việc ẩn result item hoặc filter ở frontend là cơ chế authorization.

Nếu nguồn dữ liệu có phân quyền theo người dùng hoặc nhóm, cần thiết kế cách biểu diễn và enforce quyền ở backend/query layer hoặc tại nguồn đích. Một index dùng chung không tự động bảo đảm mỗi người chỉ tìm thấy nội dung họ được phép đọc.

Search engine credentials cũng cần được quản lý riêng: dùng secret manager/environment injection, identity có quyền cần thiết cho index/query, TLS khi kết nối tới search cluster, và theo dõi rotation credential cùng lỗi authentication.

## 15. Quan sát và vận hành Search

Nên theo dõi từng phần của Search thay vì chỉ kiểm tra trang `/search` có mở được hay không.

| Chỉ số | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Collator run duration | Thời gian thu thập từng nguồn | Tăng đột biến hoặc vượt timeout |
| Collator success/failure | Độ ổn định nguồn dữ liệu | Lỗi API, credential hoặc schema |
| Documents indexed | Số document theo type | Giảm bất thường hoặc bằng 0 |
| Indexing lag | Độ trễ từ source update tới index | Người dùng thấy nội dung cũ |
| Query latency | Thời gian trả kết quả | Engine quá tải hoặc query kém |
| Query error rate | Lỗi Search API/engine | Authentication, timeout, translator |
| Bulk rejection | Lỗi bulk indexing | Elasticsearch/OpenSearch trả 429 |
| Index size/shards | Dung lượng và phân mảnh | Tăng storage hoặc thiếu shard capacity |
| Empty-result rate | Tỷ lệ truy vấn không có kết quả | Sai mapping, filter quá chặt hoặc thiếu collator |

Ghi log theo collator type, task run, document type và lỗi nguồn. Tránh log toàn bộ nội dung document nếu có thể chứa dữ liệu nội bộ.

### Freshness SLO tham khảo

- Catalog entity: đặt mục tiêu phản ánh thay đổi trong một vài chu kỳ scheduler.
- TechDocs: freshness phụ thuộc cả pipeline publish TechDocs và TechDocs collator.
- Runbook critical: chọn lịch ngắn hơn nguồn ít thay đổi nếu cần tra cứu nhanh.
- Wiki/knowledge base lớn: dùng cursor pagination và lịch phù hợp với giới hạn API.

Đây là SLO do tổ chức quyết định. Backstage không bảo đảm một thời gian cập nhật tức thời cố định cho mọi collator.

## 16. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không thấy Search page | Frontend plugin chưa cài hoặc feature discovery không nhận extension | Kiểm tra package và frontend system |
| Search page mở nhưng không có kết quả | Backend/engine chưa đăng ký hoặc index chưa được tạo | Kiểm tra backend modules và indexer logs |
| Catalog entity không xuất hiện | Catalog collator chưa chạy, filter loại entity hoặc lỗi indexing | Kiểm tra schedule, filter và task logs |
| TechDocs page không tìm thấy | TechDocs collator chưa chạy hoặc site chưa publish | Kiểm tra TechDocs storage và collator |
| Nội dung mới chưa xuất hiện | Chưa tới chu kỳ indexing hoặc collator thất bại | Kiểm tra lần chạy thành công gần nhất |
| Custom document không xuất hiện | Custom collator chưa đăng ký hoặc execute không yield document | Kiểm tra module, factory và TestPipeline |
| Click result trả 404 | location sai hoặc tài nguyên đã di chuyển | Sửa mapping location và reindex |
| Search query trả 500 | Backend API, translator hoặc engine gặp lỗi | Xem log Search backend và engine |
| PostgreSQL engine không khởi động | PostgreSQL quá cũ hoặc database config sai | Kiểm tra phiên bản tối thiểu 12 và connection |
| Elasticsearch trả 401/403 | Credential/role không hợp lệ | Kiểm tra auth, TLS và quyền index/query |
| Elasticsearch bulk trả 429 | Batch size lớn hoặc cluster quá tải | Giảm batch size, kiểm tra thread pool và tài nguyên |
| Search kết quả thiếu metadata | Transformer/decorator không bổ sung field | Kiểm tra document trước khi index |
| Search result renderer không đúng | Predicate không khớp document type | Đồng bộ type giữa collator và frontend blueprint |
| Lunr không nhất quán giữa nhiều replica | In-memory engine/scheduler không phù hợp topology | Dùng engine production và lịch indexing nhất quán |
| Search vẫn hiện nội dung đã xóa | Index chưa chạy lại hoặc nguồn vẫn trả record cũ | Kiểm tra collator, lịch indexing và index rotation |

### Quy trình chẩn đoán

1. Xác nhận Search frontend hoạt động.
2. Gọi Search API và kiểm tra lỗi trả về.
3. Kiểm tra backend Search plugin và engine module.
4. Kiểm tra collator tương ứng đã đăng ký.
5. Kiểm tra lần chạy indexing gần nhất và số document tạo ra.
6. Kiểm tra document có title, text, location hợp lệ.
7. Kiểm tra engine index, alias, batch và query logs.
8. Kiểm tra frontend filter, result type và location.

Không xử lý lỗi thiếu kết quả bằng cách xóa toàn bộ index trước khi xác định collator nào không tạo document. Nếu chỉ một loại kết quả gặp lỗi, khoanh vùng đúng collator/type.

## 17. Bài tập thực hành

**Tình huống:** DEVOPS_BACKSTAGE có 250 Component, hàng nghìn trang TechDocs và hệ thống Runbook nội bộ. Developer muốn tìm service, API, tài liệu và runbook từ một Search page. Portal hiện đang dùng Lunr trong local development.

**Yêu cầu:**

1. Vẽ kiến trúc Search frontend, backend, query translator và engine.
2. Mô tả riêng luồng query và luồng indexing.
3. Chọn PostgreSQL hoặc Elasticsearch/OpenSearch cho production và giải thích trade-off.
4. Cài Search frontend và backend modules.
5. Đăng ký Catalog và TechDocs collators.
6. Điều chỉnh lịch indexing và filter Catalog phù hợp.
7. Tạo custom collator cho Runbook API với cursor pagination.
8. Bổ sung owner và service metadata vào document.
9. Tạo custom result list item cho Runbook type.
10. Viết TestPipeline test cho dữ liệu hợp lệ, nguồn rỗng và lỗi API.
11. Kiểm tra credential, URL, dữ liệu nhạy cảm và quyền truy cập.
12. Xây dashboard theo dõi indexing lag, query latency và collator failure.

**Tiêu chí hoàn thành:** Một truy vấn có thể trả kết quả Catalog, TechDocs và Runbook; mỗi kết quả mở đúng tài nguyên; collator chạy theo lịch; document được chuẩn hóa; engine production phù hợp; không index secret hoặc nội dung bị hạn chế.

## 18. Checklist trước production

- [ ] Search frontend và Search backend được cài đúng phiên bản.
- [ ] Search engine production được chọn có chủ đích; không dùng Lunr mặc định cho production.
- [ ] Engine module và collator modules đã được đăng ký.
- [ ] Catalog/TechDocs collator có schedule và filter phù hợp.
- [ ] Custom collator tuân theo IndexableDocument contract.
- [ ] Document có title, text, location hợp lệ.
- [ ] location dẫn tới tài nguyên tồn tại và không chứa credential.
- [ ] Nguồn dữ liệu lớn dùng cursor pagination.
- [ ] API client có timeout, retry và rate-limit handling.
- [ ] Transformer/decorator chỉ bổ sung metadata cần thiết.
- [ ] Không index secret hoặc nội dung restricted ngoài chính sách.
- [ ] Query result type khớp result list item predicate.
- [ ] Engine có TLS, credential và quyền tối thiểu.
- [ ] Có giám sát collator, indexing lag, query latency và engine health.
- [ ] Có kiểm thử custom collator bằng TestPipeline.
- [ ] Có kế hoạch reindex và phục hồi khi indexing thất bại.

## 19. Ghi nhớ

Backstage Search là nền tảng tìm kiếm mở rộng được, không phải một search engine duy nhất. **Frontend** nhận query và hiển thị kết quả; **backend** điều phối query và indexing; **collator** lấy document từ Catalog, TechDocs hoặc nguồn khác; **decorator** bổ sung metadata; **indexer** ghi dữ liệu vào **search engine**. Lunr phù hợp local development, PostgreSQL tận dụng database có sẵn, còn Elasticsearch/OpenSearch phù hợp nhu cầu search cluster và tuning chuyên sâu. Kiến trúc indexing hiện dựa trên lịch chạy và bulk update, vì vậy DEVOPS_BACKSTAGE cần thiết kế freshness, pagination, security và monitoring theo từng nguồn dữ liệu.

## Tài liệu tham khảo

- [Backstage — Search Overview](https://backstage.io/docs/features/search/)
- [Backstage — Search Architecture](https://backstage.io/docs/features/search/architecture/)
- [Backstage — Getting Started with Search](https://backstage.io/docs/features/search/getting-started/)
- [Backstage — Search Engines](https://backstage.io/docs/features/search/search-engines/)
- [Backstage — Collators](https://backstage.io/docs/features/search/collators/)
- [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/)
- [Backstage — Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/)
- [Backstage — Search Backend Node API](https://backstage.io/api/stable/modules/_backstage_plugin-search-backend-node.html)
