# Lập chỉ mục Software Catalog và TechDocs

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của Backstage Search và phân biệt Search với search engine.
- Mô tả luồng dữ liệu từ Catalog/TechDocs qua collator, indexer tới search engine.
- Cài đặt và đăng ký Catalog collator, TechDocs collator trong backend.
- Hiểu cách chọn Lunr, PostgreSQL hoặc Elasticsearch/OpenSearch cho từng môi trường.
- Cấu hình lịch lập chỉ mục và bộ lọc dữ liệu.
- Giải thích điều kiện để một TechDocs site được đưa vào chỉ mục.
- Tùy biến metadata, viết custom collator và mở rộng kết quả tìm kiếm.
- Kiểm tra freshness, authorization và các lỗi thường gặp trong quá trình indexing.

## 1. Vì sao developer portal cần lập chỉ mục?

Một developer portal chỉ thực sự hữu ích khi lập trình viên tìm được đúng Component, API hoặc trang hướng dẫn tại thời điểm cần. Nếu phải mở Catalog rồi lọc từng owner, hoặc mở từng TechDocs site để tìm một câu lệnh vận hành, người dùng vẫn phải tự lần theo cấu trúc của tổ chức.

Backstage Search tạo một điểm tìm kiếm chung cho nội dung trong portal. Trong module **DEVOPS_BACKSTAGE**, hai nguồn dữ liệu quan trọng nhất là:

- **Software Catalog:** các entity như Component, API, System, Resource, Domain và Group.
- **TechDocs:** các trang tài liệu được generate từ Markdown và liên kết với Catalog entity.

Ví dụ, khi người dùng tìm `orders`, Search có thể trả về Component `orders-api`, API contract của service và các trang TechDocs nói về cách phát triển hoặc xử lý sự cố. Kết quả có thể chứa title, đoạn nội dung phù hợp, owner, loại tài liệu và liên kết mở đúng trang.

Backstage Search là một lớp tích hợp giữa ứng dụng Backstage và search engine. Nó cung cấp cơ chế thu thập tài liệu, lập chỉ mục, truy vấn và hiển thị kết quả; tổ chức có thể chọn search engine và mở rộng những nguồn dữ liệu được tìm kiếm. [Search Overview](https://backstage.io/docs/features/search/)

## 2. Kiến trúc lập chỉ mục

Luồng indexing có thể hình dung như sau:

~~~mermaid
flowchart TD
    CAT[Software Catalog] --> CC[Catalog Collator]
    TD[TechDocs sites] --> TC[TechDocs Collator]
    EXT[External data sources] --> XC[Custom Collator]
    CC --> DOC[Search documents]
    TC --> DOC
    XC --> DOC
    DOC --> DEC[Decorators / transformers]
    DEC --> IDX[Search Indexer]
    IDX --> ENG[(Search Engine)]
    USER[Developer] --> UI[Search Page]
    UI --> API[Search Backend]
    API --> QT[Query Translator]
    QT --> ENG
    ENG --> API
    API --> UI
~~~

Các thành phần có nhiệm vụ riêng:

| Thành phần | Vai trò |
| --- | --- |
| **Collator** | Đọc một nguồn dữ liệu và chuyển nội dung thành các search document |
| **Search document** | Biểu diễn một mục có thể tìm kiếm, tối thiểu có title, text và location |
| **Decorator/transformer** | Bổ sung, sửa hoặc loại metadata trong lúc indexing |
| **Indexer** | Nhận các document đã xử lý và ghi vào index |
| **Search engine** | Lưu index và thực hiện truy vấn |
| **Query translator** | Chuyển query trừu tượng của Backstage sang dạng truy vấn mà engine hiểu |
| **Scheduler** | Lập lịch để collator thu thập và xây dựng lại index |
| **Search Page** | Nhận từ khóa, filter, loại kết quả và hiển thị kết quả cho người dùng |

### 2.1. Document và index

Một search document đại diện cho một mục có thể tìm thấy. Với Catalog, document có thể đại diện cho một Component hoặc API. Với TechDocs, document thường đại diện cho một trang tài liệu.

Document cơ bản có:

- `title`: tên hiển thị của mục.
- `text`: nội dung được dùng để so khớp từ khóa và tạo đoạn trích.
- `location`: URL hoặc đường dẫn đích khi người dùng mở kết quả.

Collator có thể thêm metadata như `kind`, `owner`, `lifecycle`, `namespace`, `type`, `path` hoặc `tags`. Mỗi loại document được lưu trong index tương ứng để truy vấn có thể lọc theo loại.

### 2.2. Collator và decorator

Collator quyết định nguồn nào được đưa vào Search. Catalog collator lấy entity từ Catalog; TechDocs collator lấy trang từ các TechDocs site đủ điều kiện. Một custom collator có thể đọc dữ liệu từ hệ thống khác như ADR, wiki hoặc API nội bộ.

Decorator nằm giữa luồng document và indexer. Ví dụ, Catalog collator biết owner của Component nhưng không biết mức độ sử dụng service. Một decorator có thể bổ sung số liệu usage hoặc quality score để kết quả được xếp hạng hữu ích hơn.

Decorator cũng có thể loại metadata hoặc lọc document. Vì vậy, hãy xác định rõ field nào là nội dung tìm kiếm, field nào là metadata hiển thị và field nào phục vụ authorization.

## 3. Cài đặt Search backend

Với backend dùng PostgreSQL và cần lập chỉ mục Catalog cùng TechDocs, cài các package sau nếu ứng dụng chưa có:

~~~bash
yarn --cwd packages/backend add \
  @backstage/plugin-search-backend \
  @backstage/plugin-search-backend-module-pg \
  @backstage/plugin-search-backend-module-catalog \
  @backstage/plugin-search-backend-module-techdocs
~~~

Đăng ký plugin và các module trong `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
~~~

Search backend cung cấp API truy vấn. Search engine module cung cấp cách lưu và tìm document. Catalog và TechDocs modules đăng ký collator tương ứng. Trong một số app được tạo từ template, một hoặc nhiều module có thể đã được đăng ký; hãy kiểm tra backend hiện tại trước khi thêm lần nữa.

## 4. Chọn search engine

Backstage hỗ trợ các lựa chọn phổ biến sau:

| Engine | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| **Lunr** | In-memory, cấu hình đơn giản, đi kèm Search backend | Phát triển local, demo hoặc kiểm tra nhanh |
| **PostgreSQL** | Dùng database PostgreSQL của Backstage, không cần vận hành thêm search cluster | Portal vừa và nhỏ muốn giảm số dịch vụ hạ tầng |
| **Elasticsearch / OpenSearch** | Search engine chuyên dụng, có khả năng mở rộng và tùy chỉnh truy vấn | Portal lớn, cần tách tải tìm kiếm khỏi database ứng dụng |

Lunr hữu ích trong quá trình phát triển nhưng Backstage không khuyến nghị dùng nó cho production. Search module PostgreSQL yêu cầu PostgreSQL 12 trở lên; tài liệu hiện hành đánh dấu hỗ trợ PostgreSQL ở mức Community. Tài liệu Search Engines hiện liệt kê Elasticsearch từ 8.19 trở lên và OpenSearch 1.x/2.x; cần kiểm tra compatibility matrix của phiên bản Backstage và engine đang triển khai trước khi nâng cấp. [Search Engines](https://backstage.io/docs/features/search/search-engines/)

Ví dụ cấu hình kết nối PostgreSQL nếu Backstage chưa có cấu hình database:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
~~~

Search PostgreSQL sử dụng database manager của Backstage. Không commit thông tin kết nối thật vào repository; dùng biến môi trường hoặc secret manager theo môi trường triển khai.

Nếu dùng Elasticsearch/OpenSearch, cấu hình node và credential theo nhà cung cấp. Ví dụ minh họa:

~~~yaml
search:
  elasticsearch:
    provider: opensearch
    node: ${SEARCH_ENGINE_URL}
    auth:
      username: ${SEARCH_ENGINE_USERNAME}
      password: ${SEARCH_ENGINE_PASSWORD}
~~~

Tên provider và các trường cấu hình phải khớp module engine đã cài. Với AWS OpenSearch hoặc Elastic Cloud, có thể cần cấu hình provider/credential riêng theo hướng dẫn của module tương ứng.

## 5. Lập chỉ mục Software Catalog

Catalog collator thu thập entity trong Software Catalog và chuyển chúng thành search document. Những field thường có ích cho tìm kiếm và lọc gồm:

- Tên và mô tả entity.
- Kind và namespace.
- Owner.
- Lifecycle.
- Type của Component hoặc API.
- URL dẫn về trang entity trong Backstage.

Catalog collator có thể được đăng ký qua module `@backstage/plugin-search-backend-module-catalog`. Nếu cần thêm thủ công:

~~~ts
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
~~~

### 5.1. Lịch chạy Catalog collator

Lịch mặc định của Catalog collator là 10 phút một lần. Có thể thay đổi bằng `app-config.yaml`:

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
~~~

`frequency` là khoảng thời gian giữa các lần chạy; `timeout` giới hạn thời gian một lần indexing được phép chạy. `initialDelay` giúp trì hoãn lần chạy đầu khi backend vừa khởi động.

Nếu Catalog có ít thay đổi, có thể tăng chu kỳ để giảm tải. Nếu metadata thay đổi thường xuyên và người dùng cần kết quả cập nhật nhanh, có thể giảm chu kỳ nhưng phải đo thời gian indexing và tải lên database/search engine.

### 5.2. Lọc entity được đưa vào index

Không phải portal nào cũng muốn lập chỉ mục mọi entity. Ví dụ, chỉ index Component và API đang ở lifecycle production:

~~~yaml
search:
  collators:
    catalog:
      filter:
        kind: ['component', 'api']
        spec.lifecycle: production
~~~

Trong ví dụ này, entity phải thỏa mãn `kind` là Component hoặc API và `spec.lifecycle` là `production`.

Có thể dùng danh sách điều kiện để biểu diễn các nhánh OR:

~~~yaml
search:
  collators:
    catalog:
      filter:
        - kind: ['api']
          spec.type: openapi
        - kind: ['component']
          spec.lifecycle: experimental
~~~

Ví dụ trên đưa vào index các API có `spec.type: openapi` hoặc các Component có `spec.lifecycle: experimental`. Cú pháp filter dựa trên `EntityFilterQuery`; các field và giá trị phải khớp với entity metadata thực tế.

Lưu ý: filter của collator quyết định entity nào được lập chỉ mục. Nó là công cụ quản lý phạm vi tìm kiếm, không thay thế authorization. Nếu người dùng không được phép đọc một entity, backend vẫn phải áp dụng permission policy khi trả kết quả.

## 6. Lập chỉ mục TechDocs

TechDocs collator thu thập các trang từ TechDocs site được liên kết với Catalog entity. Khác với Catalog collator vốn lập chỉ mục entity, TechDocs collator giúp người dùng tìm nội dung bên trong tài liệu, ví dụ một lệnh deploy, tên biến cấu hình hoặc quy trình khôi phục.

Điều kiện quan trọng: TechDocs collator mặc định chỉ xét các Catalog entity có annotation `backstage.io/techdocs-ref`. Nếu Component chưa có annotation này, site của nó sẽ không được TechDocs collator đưa vào index theo mặc định.

Ví dụ `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: API quản lý đơn hàng
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
~~~

TechDocs site cần được generate và có thể truy cập thông qua cấu hình TechDocs. Collator đọc nội dung đã generate, tạo document cho các trang và lưu metadata như title, path, owner, lifecycle, location.

### 6.1. Đăng ký TechDocs collator

Thêm module nếu backend chưa có:

~~~ts
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));
~~~

Lịch mặc định của TechDocs collator cũng là 10 phút. Có thể điều chỉnh độc lập với Catalog:

~~~yaml
search:
  collators:
    techdocs:
      schedule:
        initialDelay:
          seconds: 90
        frequency:
          minutes: 10
        timeout:
          minutes: 15
~~~

Catalog và TechDocs có lịch riêng vì tần suất thay đổi của entity metadata có thể khác với nội dung tài liệu. Ví dụ, Component owner ít đổi nhưng TechDocs có thể được cập nhật sau mỗi lần merge tài liệu.

### 6.2. Lọc thêm TechDocs entity

Mặc định collator đã lọc theo annotation TechDocs. Nếu cần giới hạn theo kind, lifecycle hoặc annotation riêng, có thể dùng extension point `techDocsCollatorEntityFilterExtensionPoint` để bổ sung filter từ Catalog API hoặc một hàm lọc entity.

Ví dụ về ý tưởng lọc:

~~~ts
customCollatorFilter.setEntityFilterFunction((entities: Entity[]) =>
  entities.filter(entity =>
    entity.metadata.annotations?.['acme.io/docs-search'] === 'enabled',
  ),
);
~~~

Đoạn code trên chỉ minh họa điều kiện lọc; cần đăng ký module Search backend và extension point đúng theo phiên bản package đang sử dụng. Nếu dùng annotation riêng, hãy thống nhất schema và giá trị giữa các repository.

## 7. Tùy biến document trước khi indexing

Đôi khi metadata mặc định chưa đủ cho trải nghiệm tìm kiếm. Ví dụ, người dùng muốn lọc Component theo tier hoặc TechDocs theo nhóm chủ đề.

Default collator factory hỗ trợ transformer để bổ sung field. Với Catalog, có thể dùng `entityTransformer`; với TechDocs có thể dùng `entityTransformer` và `documentTransformer`.

Ví dụ thêm tag từ Catalog entity:

~~~ts
const catalogEntityTransformer = (entity: Entity) => ({
  ...defaultCatalogCollatorEntityTransformer(entity),
  tags: entity.metadata.tags ?? [],
});
~~~

Ví dụ thêm tag từ entity vào TechDocs document:

~~~ts
const techDocsEntityTransformer = (entity: Entity) => ({
  tags: entity.metadata.tags ?? [],
});
~~~

Khi tùy biến, hãy giữ lại các field mặc định cần thiết. Search document phải còn title, text và location hợp lệ. Không được dùng `entityTransformer` để sửa `authorization`; location chỉ có thể tùy chỉnh bằng `locationTemplate`. Đây là giới hạn quan trọng để tránh vô tình làm sai liên kết hoặc chính sách hiển thị kết quả. [Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/)

### 7.1. Decorator để làm giàu kết quả

Nếu dữ liệu bổ sung không thuộc Catalog hoặc TechDocs, decorator có thể lấy thông tin từ một nguồn khác rồi gắn vào document trước khi ghi index. Ví dụ:

- Thêm usage score từ hệ thống analytics.
- Thêm trạng thái chứng nhận bảo mật.
- Thêm thông tin ngày cập nhật gần nhất.
- Chuẩn hóa tag hoặc từ khóa nội bộ.

Không nên thêm dữ liệu có tính thay đổi liên tục vào document nếu việc đồng bộ quá tốn kém. Hãy cân nhắc độ trễ, chi phí lấy dữ liệu và cách xử lý khi nguồn bổ sung không phản hồi.

## 8. Viết custom collator cho nguồn dữ liệu khác

Backstage Search có thể index dữ liệu ngoài Catalog và TechDocs. Ví dụ, tổ chức muốn tìm kiếm Architecture Decision Records (ADR) hoặc runbook lưu trong một API nội bộ.

Có thể tạo module bằng lệnh:

~~~bash
yarn new --select search-collator-module
~~~

Template tạo backend module để đăng ký collator và một collator factory để lấy dữ liệu. Mỗi document được yield tối thiểu cần có `title`, `text` và `location`.

Ví dụ rút gọn:

~~~ts
import {
  DocumentCollatorFactory,
  IndexableDocument,
} from '@backstage/plugin-search-common';
import { Readable } from 'node:stream';

export class RunbookCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'runbooks';

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  async *execute(): AsyncGenerator<IndexableDocument> {
    const response = await fetch('https://internal-api.example/runbooks');
    if (!response.ok) {
      throw new Error('Runbook API failed: ' + response.status);
    }

    const runbooks = (await response.json()) as Array<{
      id: string;
      title: string;
      body: string;
    }>;

    for (const runbook of runbooks) {
      yield {
        title: runbook.title,
        text: runbook.body,
        location: '/runbooks/' + runbook.id,
      };
    }
  }
}
~~~

Đây là phần lõi minh họa cho việc yield document; module thực tế còn cần factory registration, logger, cấu hình endpoint, lịch chạy và xử lý credential. Với nguồn lớn, dùng cursor-based pagination thay vì tải toàn bộ dữ liệu vào bộ nhớ. [Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/)

## 9. Cấu hình Search frontend

Trong frontend system mới, cài:

~~~bash
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
~~~

Search plugin cung cấp trang `/search`, mục điều hướng ở sidebar và search modal. Khi cài plugin Catalog và TechDocs tương ứng, frontend tự khám phá các result list item như `CatalogSearchResultListItem` và `TechDocsSearchResultListItem`.

Search page có thể kết hợp:

- Search bar để nhập từ khóa.
- Filter theo loại document hoặc metadata.
- Result list để hiển thị title, text snippet và link.
- Pagination để điều hướng qua nhiều trang kết quả.

Search Context giữ trạng thái từ khóa, filter, document type, kết quả và page cursor. Các component như `SearchBar`, `SearchFilter` và `SearchResult` dùng chung context để cập nhật giao diện.

### 9.1. Filter và loại kết quả

Người dùng có thể thu hẹp kết quả theo loại, ví dụ chỉ xem Catalog entity hoặc chỉ xem TechDocs. Frontend system mới hỗ trợ extension point để đăng ký filter tùy chỉnh bằng `SearchFilterBlueprint` hoặc `SearchFilterResultTypeBlueprint`.

Nếu cần giao diện riêng cho một loại document, có thể tạo `SearchResultListItemBlueprint` và dùng predicate kiểm tra `result.type`. Ví dụ, result type `runbooks` có thể hiển thị icon cảnh báo, owner và đường dẫn runbook.

Với ứng dụng còn dùng frontend system cũ, cách cấu hình trang Search và component khác với hướng dẫn cho frontend system mới. Hãy chọn tài liệu phù hợp với frontend system của ứng dụng. [Getting Started with Search](https://backstage.io/docs/features/search/getting-started/)

## 10. Lịch indexing, freshness và vận hành

Backstage Search xây dựng lại index theo lịch. Đây không phải cơ chế cập nhật tức thời theo từng thay đổi của repository. Nếu Catalog collator chạy mỗi 10 phút, một thay đổi owner có thể chưa xuất hiện trong Search ngay sau khi merge hoặc ingest.

Một số điểm vận hành cần theo dõi:

| Chỉ số/hiện tượng | Ý nghĩa |
| --- | --- |
| Thời gian chạy collator | Nguồn dữ liệu có đang tăng nhanh hay không |
| Số document được yield | Có entity hoặc trang tài liệu bị bỏ sót không |
| Thời gian index | Search engine có đang chịu tải cao không |
| Lần chạy thành công gần nhất | Index có đang stale không |
| Timeout/failure | Collator có lấy đủ dữ liệu trước khi hết thời gian không |
| Dung lượng index | Số lượng document và metadata có tăng bất thường không |

Khi chạy nhiều Search backend node, dùng scheduler có cơ chế distributed coordination để tránh các lần indexing đè lên nhau. Với Lunr in-memory, nhiều node có thể có index độc lập; cần một scheduler không phân tán hoặc một database không phân tán phù hợp để giữ tính nhất quán, hoặc chuyển sang engine dùng storage chia sẻ.

Với Elasticsearch, mỗi lần indexing tạo index mới và di chuyển alias sang index mới sau khi thành công. Engine giữ index hiện tại và index trước đó trong một khoảng thời gian để các truy vấn đang chạy có thể hoàn tất. Vì vậy, cần dự trù dung lượng cho nhiều index trong thời gian refresh.

## 11. Authorization và dữ liệu nhạy cảm trong Search

Search result có thể hiển thị title, snippet và location của document. Nếu một tài liệu bị giới hạn theo quyền, cần bảo đảm search result cũng tuân theo cùng chính sách. Ẩn một link ở frontend không đủ để bảo vệ dữ liệu nếu API vẫn trả nội dung.

Search document có field `authorization` tùy chọn với `resourceRef`. Field này cung cấp định danh resource để Search xác định người dùng nào được nhìn thấy kết quả. Các kiểu document của Catalog và TechDocs đều có thể chứa metadata authorization này.

Khi viết custom collator hoặc transformer:

- Xác định document có cần gắn resource authorization hay không.
- Không xóa hoặc ghi đè `authorization.resourceRef` của document có bảo vệ.
- Không đưa secret, token, password hoặc thông tin vận hành nhạy cảm vào `text`.
- Kiểm thử bằng user có quyền và user không có quyền.
- Kiểm tra cả Search API trực tiếp, không chỉ giao diện.

Catalog và TechDocs transformer có giới hạn không được sửa `authorization`. Nếu cần thay đổi cách kiểm soát kết quả, hãy thiết kế permission policy và resource reference đúng ở lớp tạo document, thay vì sửa metadata authorization trong transformer. [CatalogEntityDocument API](https://backstage.io/api/next/interfaces/_backstage_plugin-catalog-common.index.CatalogEntityDocument.html) · [TechDocsDocument API](https://backstage.io/api/next/interfaces/_backstage_plugin-techdocs-node.TechDocsDocument.html)

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Không có kết quả Catalog | Catalog collator chưa được đăng ký hoặc filter loại entity | Kiểm tra backend module và `search.collators.catalog.filter` |
| Không có kết quả TechDocs | Entity thiếu `backstage.io/techdocs-ref` hoặc site chưa được generate/publish | Kiểm tra annotation, TechDocs site và collator logs |
| Nội dung mới chưa xuất hiện | Collator chưa tới lịch chạy hoặc lần chạy gần nhất thất bại | Kiểm tra schedule, timeout và log indexing |
| Kết quả bị lặp | Có nhiều collator cùng index một nguồn hoặc document ID không ổn định | Rà soát module đăng ký và quy tắc định danh document |
| Search backend không kết nối được engine | Sai URL, credential, network hoặc engine version | Kiểm tra config, secret và compatibility |
| Search chạy tốt local nhưng chậm production | Đang dùng Lunr in-memory hoặc index quá lớn | Chọn engine production và đo thời gian indexing |
| Một số trang TechDocs không được index | TechDocs entity filter hoặc source site không đầy đủ | Kiểm tra annotation, filter extension và build site |
| Filter không trả đúng entity | Dùng sai path hoặc sai kiểu dữ liệu trong EntityFilterQuery | Đối chiếu Catalog entity và cú pháp filter |
| Result link mở sai trang | `location` được tạo sai trong transformer/collator | Kiểm tra `location` và `locationTemplate` |
| User không có quyền vẫn thấy snippet | Thiếu authorization metadata hoặc policy chưa áp dụng cho Search | Kiểm tra `authorization.resourceRef`, Permission Framework và API response |
| Nhiều backend node có index khác nhau | Dùng Lunr in-memory với scheduler không phù hợp | Dùng scheduler/database không phân tán hoặc engine chia sẻ |

## 13. Quy trình thực hành end-to-end

Thực hiện với một Component tên `orders-api`:

1. Đăng ký Component trong Catalog với owner và lifecycle hợp lệ.
2. Thêm annotation `backstage.io/techdocs-ref`.
3. Xác nhận TechDocs site đã được generate và Reader mở được.
4. Cài Search backend, engine và hai collator Catalog/TechDocs.
5. Cài Search frontend và mở `/search`.
6. Chạy hoặc chờ lịch indexing đầu tiên.
7. Tìm `orders-api` và xác nhận Catalog entity xuất hiện.
8. Tìm một thuật ngữ chỉ có trong trang TechDocs, xác nhận trang tương ứng xuất hiện.
9. Thay đổi description hoặc nội dung tài liệu.
10. Chờ collator chạy lại và xác nhận kết quả mới.
11. Thử filter theo document type, owner hoặc lifecycle.
12. Kiểm thử bằng user có quyền và user không có quyền nếu hệ thống bật Permission Framework.

Kết quả mong đợi là người dùng tìm được cả entity và nội dung tài liệu từ một trang Search, kết quả có link đúng và được cập nhật theo lịch indexing.

## 14. Bài tập thực hành

### Bài tập A — Đăng ký hai collator mặc định

Một Backstage backend đã có PostgreSQL nhưng chưa index Catalog và TechDocs.

Yêu cầu:

1. Cài Search backend, PostgreSQL module, Catalog collator và TechDocs collator.
2. Đăng ký các module trong `createBackend()`.
3. Giải thích vai trò từng module.
4. Xác nhận Search frontend có thể query hai loại document.

### Bài tập B — Chọn filter cho Catalog

Portal có nhiều entity thử nghiệm, nhưng trang Search chỉ nên hiển thị Component production và OpenAPI.

Yêu cầu:

1. Viết `search.collators.catalog.filter`.
2. Giải thích khác nhau giữa điều kiện AND trong một object và OR giữa các object trong array filter.
3. Xác nhận entity bị loại khỏi index nhưng vẫn còn trong Catalog.
4. Giải thích vì sao filter không thay thế authorization.

### Bài tập C — Tìm nguyên nhân TechDocs không xuất hiện

Component đã có trong Catalog nhưng tìm kiếm không trả về trang tài liệu.

Yêu cầu:

1. Kiểm tra annotation `backstage.io/techdocs-ref`.
2. Kiểm tra site đã được generate/publish.
3. Kiểm tra TechDocs collator và lịch chạy.
4. Kiểm tra custom entity filter nếu có.
5. Đề xuất cách xác nhận document đã được index.

### Bài tập D — Tùy biến metadata kết quả

Nhóm Platform muốn tìm Component theo tag và ưu tiên service có usage cao.

Yêu cầu:

1. Dùng `entityTransformer` để thêm tags.
2. Đề xuất decorator lấy usage score từ hệ thống analytics.
3. Giữ nguyên các field bắt buộc và authorization metadata.
4. Thiết kế cách xử lý khi analytics API không phản hồi.

### Bài tập E — Viết custom collator

Runbook đang nằm trong API nội bộ và cần được tìm kiếm cùng TechDocs.

Yêu cầu:

1. Tạo module bằng `yarn new --select search-collator-module`.
2. Viết collator yield document có title, text và location.
3. Thêm pagination, timeout và logging.
4. Tạo result list item cho `type` riêng.
5. Kiểm thử quyền truy cập và link của kết quả.

## 15. Ghi nhớ

Backstage Search kết nối nguồn dữ liệu với search engine thông qua collator và indexer. Catalog collator lập chỉ mục entity; TechDocs collator lập chỉ mục các trang thuộc entity có annotation `backstage.io/techdocs-ref`. Decorator và transformer làm giàu metadata, scheduler giữ index được cập nhật theo lịch, còn frontend cung cấp query, filter và result list.

Hãy chọn search engine phù hợp với quy mô, cấu hình lịch riêng cho từng collator, kiểm tra TechDocs annotation và giữ metadata authorization khi tùy biến document. Khi indexing và permission được thiết kế cùng nhau, lập trình viên có thể tìm đúng service và đúng hướng dẫn trong developer portal mà vẫn giữ được ranh giới truy cập của tổ chức.

## Tài liệu chính thức để đối chiếu

- [Backstage Search Overview](https://backstage.io/docs/features/search/)
- [Getting Started with Search](https://backstage.io/docs/features/search/getting-started/)
- [Search Concepts](https://backstage.io/docs/features/search/concepts/)
- [Search Engines](https://backstage.io/docs/features/search/search-engines/)
- [Collators](https://backstage.io/docs/features/search/collators/)
- [Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/)
- [Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/)
- [CatalogEntityDocument API](https://backstage.io/api/next/interfaces/_backstage_plugin-catalog-common.index.CatalogEntityDocument.html)
- [TechDocsDocument API](https://backstage.io/api/next/interfaces/_backstage_plugin-techdocs-node.TechDocsDocument.html)
