# Xử lý lập chỉ mục lỗi, kết quả thiếu hoặc liên kết không còn đúng

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Tìm kiếm  
> **Mục tiêu:** Chẩn đoán và khắc phục các sự cố Backstage Search: collator không chạy, tài liệu không được đưa vào index, kết quả tìm kiếm thiếu hoặc cũ, truy vấn trả dữ liệu sai và liên kết mở tới trang không còn tồn tại. Bài học áp dụng cho Software Catalog, TechDocs và custom search collators trong developer portal.

## 1. Hiểu luồng dữ liệu trước khi sửa lỗi

Backstage Search cung cấp lớp tích hợp giữa giao diện tìm kiếm, bộ lập chỉ mục và search engine. Nó không tự biết mọi nội dung trong portal. Mỗi nguồn dữ liệu phải có collator cung cấp tài liệu cần lập chỉ mục; decorator có thể bổ sung hoặc lọc metadata; indexer ghi tài liệu vào search engine; query backend chuyển truy vấn của người dùng thành truy vấn phù hợp với engine.

Một tài liệu được lập chỉ mục thường có tối thiểu:

- title: tiêu đề kết quả.
- text: nội dung được tìm kiếm và trích đoạn hiển thị.
- location: URL đích khi người dùng mở kết quả.
- type và metadata bổ sung: phân loại tài liệu, owner, namespace, tags hoặc dữ liệu riêng của collator.

Luồng tổng quát:

~~~mermaid
flowchart LR
  Catalog["Software Catalog"]
  TechDocs["TechDocs storage<br/>search index"]
  Source["Nguồn ngoài<br/>API / Wiki"]
  Collators["Collators"]
  Decorators["Decorators / transformers"]
  Indexer["Indexer"]
  Engine[("Search engine<br/>Lunr / Postgres / Elasticsearch")]
  Query["Search backend<br/>query + filters"]
  UI["Search page<br/>result items"]

  Catalog --> Collators
  TechDocs --> Collators
  Source --> Collators
  Collators --> Decorators --> Indexer --> Engine
  Engine --> Query --> UI
~~~

Vì vậy, khi một tài liệu không xuất hiện, cần xác định nó mất ở bước nào: nguồn chưa có dữ liệu, collator không thu thập, indexer không ghi, query lọc mất kết quả hay giao diện không hiển thị đúng.

Backstage hiện dùng cơ chế lập chỉ mục theo lịch và rebuild index theo lô. Kiến trúc Search chưa đặt mục tiêu đồng bộ event-driven hoặc cập nhật từng document ngay khi nguồn thay đổi. Tham khảo Search Architecture và Search Concepts trong tài liệu Backstage.

## 2. Phân loại triệu chứng trước khi điều tra

| Triệu chứng | Vùng cần kiểm tra đầu tiên |
| --- | --- |
| Search page không mở hoặc mọi truy vấn đều lỗi | Frontend route, Search backend, search engine và authentication |
| Không có kết quả của một nguồn | Backend module/collator, lịch chạy và filter |
| Catalog entity có trong Catalog nhưng không có trong Search | Catalog collator, filter, index task và query filters |
| TechDocs mở được nhưng không tìm thấy nội dung | Annotation techdocs-ref, TechDocs search index, TechDocs collator và lịch indexing |
| Chỉ thiếu một số trang của một nguồn | Pagination, lỗi từng trang API, filter hoặc nội dung không có trong document text |
| Kết quả xuất hiện chậm | Chu kỳ scheduler và thời gian build/publish nguồn |
| Kết quả có tiêu đề đúng nhưng nội dung cũ | Nguồn chưa publish lại hoặc collator chưa hoàn thành lượt rebuild |
| Kết quả có link 404 | location, locationTemplate, entity identity hoặc route frontend |
| Kết quả chỉ mất khi bật filter | Query type/filter, quyền truy cập hoặc custom frontend |
| Kết quả trùng lặp | Custom collator, document identity hoặc batchKeyField không duy nhất |

Không bắt đầu bằng việc xóa index hoặc đổi search engine. Trước tiên xác nhận nguồn dữ liệu và xác định chính xác loại document bị thiếu.

## 3. Kiểm tra Search backend và các module collator

Search backend và từng nguồn tích hợp là các package riêng. Cài Search backend mà thiếu module Catalog hoặc TechDocs sẽ khiến nguồn tương ứng không được lập chỉ mục.

Với backend dùng hệ thống backend mới, các module thường được đăng ký như sau:

~~~typescript
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
~~~

Các package cần có trong dependency của backend:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-search-backend
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-pg
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-catalog
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-techdocs
~~~

Nếu dùng Elasticsearch/OpenSearch, đăng ký module engine tương ứng thay cho module Postgres. Nếu dùng engine Postgres, database của Backstage phải đáp ứng phiên bản Search hỗ trợ.

Ở frontend, Search page và các result item extension cũng cần được cài đúng. Trong new frontend system, các extension kết quả của Catalog và TechDocs được tự động khám phá khi plugin tương ứng được cài. Với old frontend system, kiểm tra cách wiring theo tài liệu dành cho kiến trúc đó.

~~~text
packages/backend/src/index.ts
  ├── @backstage/plugin-search-backend
  ├── Search engine module
  ├── @backstage/plugin-search-backend-module-catalog
  ├── @backstage/plugin-search-backend-module-techdocs
  └── Custom collator modules

packages/app
  ├── @backstage/plugin-search
  ├── @backstage/plugin-search-react
  ├── Catalog result item extension
  └── TechDocs result item extension
~~~

Sau khi kiểm tra package, xem log lúc backend khởi động để xác nhận module được nạp. Nếu một package không được cài, sai import hoặc module không được thêm vào backend, collator sẽ không đăng ký vào Search index.

## 4. Xác minh dữ liệu nguồn trước khi kiểm tra index

### 4.1. Với Software Catalog

Tìm entity trong Catalog trước. Xác nhận:

- Entity đã được ingest và xuất hiện trong Catalog.
- kind, metadata.namespace, metadata.name đúng.
- Metadata title, description, tags và spec đã có dữ liệu.
- Entity không ở trạng thái processing error.
- Source Location và repository chứa descriptor vẫn đọc được.

Catalog collator chỉ lập chỉ mục những entity mà Catalog API trả về. Nếu entity chưa tồn tại trong Catalog, Search không thể tự tạo kết quả cho entity đó.

### 4.2. Với TechDocs

Kiểm tra entity có annotation nguồn tài liệu:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

TechDocs collator mặc định chỉ chọn các entity có backstage.io/techdocs-ref. Nếu annotation thiếu, sai path hoặc entity chưa được Catalog ingest, tài liệu sẽ không được collator thu thập.

Tiếp theo, mở TechDocs từ entity và xác minh trang tài liệu đã được build/publish. Nếu site chưa được publish, hoặc search index của site chưa được tạo, Search collator không có dữ liệu mới để lập chỉ mục.

### 4.3. Với nguồn ngoài

Đối với Wiki, ADR, GitHub Discussions hoặc custom source:

- Gọi API nguồn bằng đúng credential mà backend sử dụng.
- Xác nhận record tồn tại và tài khoản tích hợp có quyền đọc.
- Kiểm tra phân trang, filter và trạng thái archive/deleted.
- Xác nhận endpoint trả đủ nội dung cần tìm kiếm.
- Kiểm tra rate limit và timeout của nguồn.

Hãy tách lỗi của hệ thống nguồn khỏi lỗi của Search. Nếu API nguồn đã trả thiếu dữ liệu, thay search engine sẽ không khắc phục được.

## 5. Kiểm tra lịch indexing và timeout của collator

Catalog và TechDocs collator mặc định chạy theo chu kỳ 10 phút. Mỗi nguồn có thể dùng lịch riêng trong app-config.yaml.

Ví dụ cấu hình:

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
          minutes: 15
~~~

Ý nghĩa:

- initialDelay: thời gian chờ trước lần chạy đầu tiên.
- frequency: khoảng cách giữa các lần indexing.
- timeout: giới hạn thời gian cho một lần chạy.

Nếu nguồn có nhiều entity hoặc tài liệu lớn, timeout quá ngắn có thể làm indexing không hoàn tất. Kiểm tra thời lượng thực tế trong log rồi điều chỉnh timeout và frequency phù hợp với tải.

Search rebuild index theo lịch, không đảm bảo nội dung xuất hiện ngay khi Catalog entity hoặc TechDocs site vừa thay đổi. Sau khi cập nhật nguồn, cần chờ một lượt collator thành công. Nếu kết quả vẫn cũ sau nhiều chu kỳ, điều tra lỗi của task thay vì tiếp tục giảm frequency.

### 5.1. Khi chạy nhiều backend replica

Scheduler phân tán có thể phối hợp các lần chạy indexing giữa nhiều backend node. Nếu dùng Lunr in-memory trên nhiều replica, mỗi tiến trình có thể giữ index trong bộ nhớ riêng và trạng thái kết quả không đồng nhất.

Lunr phù hợp phát triển hoặc thử nghiệm, nhưng tài liệu Backstage không khuyến nghị dùng nó trong production. Với triển khai nhiều replica, ưu tiên Postgres hoặc Elasticsearch/OpenSearch và scheduler/storage được cấu hình phù hợp.

## 6. Kiểm tra filter của Catalog collator

Catalog collator mặc định lập chỉ mục các entity trong Catalog. Nếu cấu hình search.collators.catalog.filter, entity không khớp filter sẽ bị loại khỏi index.

Ví dụ chỉ lập chỉ mục Component và API ở lifecycle production:

~~~yaml
search:
  collators:
    catalog:
      filter:
        kind:
          - Component
          - API
        spec.lifecycle: production
~~~

Trong một object filter, các điều kiện được kết hợp theo AND. Nếu cấu hình một danh sách object filter, mỗi object là một nhánh OR.

Ví dụ lập chỉ mục API OpenAPI hoặc Component experimental:

~~~yaml
search:
  collators:
    catalog:
      filter:
        - kind:
            - API
          spec.type: openapi
        - kind:
            - Component
          spec.lifecycle: experimental
~~~

Khi một entity bị thiếu, đối chiếu trực tiếp entity với filter:

1. Kiểm tra kind có khớp không.
2. Kiểm tra spec.lifecycle, spec.type và metadata được dùng trong filter.
3. Kiểm tra cách viết hoa/thường của giá trị kind.
4. Kiểm tra filter có nằm trong đúng nhánh search.collators.catalog không.
5. Kiểm tra cấu hình runtime thực tế, kể cả các file config override theo môi trường.

Đừng xóa filter chỉ để làm kết quả xuất hiện nếu filter đang thể hiện chính sách sản phẩm. Hãy sửa điều kiện sai hoặc bổ sung entity vào phạm vi được phép lập chỉ mục.

## 7. Kiểm tra TechDocs collator và search index của tài liệu

TechDocs collator thu thập tài liệu từ các entity có backstage.io/techdocs-ref. Module có thể được đăng ký như sau:

~~~typescript
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
~~~

Một số nguyên nhân thường gặp:

- Entity không có backstage.io/techdocs-ref.
- Annotation trỏ tới thư mục hoặc repository không còn đúng.
- TechDocs build thất bại hoặc site chưa được publish.
- Nội dung Markdown đã thay đổi nhưng CI chưa generate/publish lại.
- Search index của site được sinh từ bản build cũ.
- TechDocs collator bị filter thêm bởi extension nội bộ.
- Backend không đọc được storage hoặc Catalog API.

TechDocs collator có thể được giới hạn thêm qua techDocsCollatorEntityFilterExtensionPoint. Nếu tổ chức đã đăng ký extension này, kiểm tra cả Catalog API filters và custom entity filter function.

Ví dụ filter tùy chỉnh:

~~~typescript
customCollatorFilter.setEntityFilterFunction(entities =>
  entities.filter(
    entity => entity.metadata.annotations?.['platform.example.com/search-enabled'] === 'true',
  ),
);
~~~

Đây là ví dụ minh họa cho filter nội bộ. Nếu filter đang bật trong backend, entity phải có annotation tương ứng mới được đưa vào tập TechDocs cần lập chỉ mục.

Đối với một trang cụ thể, kiểm tra file có mặt trong site đã publish, search index của site có chứa trang đó và đường dẫn page không bị đổi. Build lại TechDocs trước, sau đó để TechDocs collator chạy một lượt thành công.

## 8. Kiểm tra custom collator và phân trang nguồn dữ liệu

Custom collator phải tạo tài liệu có đủ title, text và location. Nếu thiếu một trong các trường này, kết quả có thể không hợp lệ hoặc không thể mở.

Ví dụ kiểm tra response và duyệt hết các trang của API:

~~~typescript
private async *execute(): AsyncGenerator<IndexableDocument> {
  let cursor: string | undefined;

  do {
    const url = cursor
      ? this.baseUrl + '/documents?cursor=' + encodeURIComponent(cursor)
      : this.baseUrl + '/documents';

    const response = await fetch(url);

    if (!response.ok) {
      throw new Error('Source API failed with status ' + response.status);
    }

    const page = await response.json();

    for (const item of page.items) {
      yield {
        title: item.title,
        text: item.body,
        location: '/internal-docs/' + encodeURIComponent(item.id),
      };
    }

    cursor = page.nextCursor;
  } while (cursor);
}
~~~

Các lỗi cần tìm:

- Chỉ đọc trang đầu tiên rồi dừng.
- Không theo nextCursor hoặc continuation token.
- Dùng page size quá nhỏ nhưng không lặp qua các trang.
- Gặp lỗi HTTP nhưng trả về danh sách rỗng.
- Bỏ qua record vì field mapping sai.
- title, text hoặc location bị undefined/rỗng.
- location tạo từ slug cũ hoặc ID không ổn định.
- Dùng type khác với type mà frontend result extension mong đợi.

Không bắt lỗi rồi trả về [] khi nguồn thực sự bị lỗi. Hãy log context cần thiết và để indexing task thất bại rõ ràng; nếu lỗi bị biến thành một lượt indexing thành công với dữ liệu rỗng, việc điều tra và phát hiện index thiếu sẽ khó hơn.

Với dữ liệu lớn, dùng cursor-based pagination thay vì tải toàn bộ record vào bộ nhớ. Kiểm thử cả trường hợp trang cuối không có nextCursor, trang rỗng và nguồn trả lỗi giữa chừng.

## 9. Kiểm tra decorator, transformer và metadata tài liệu

Decorator là transform stream nằm giữa collator và indexer. Nó có thể bổ sung metadata, lọc document hoặc tạo thêm document. Một decorator có lỗi có thể làm tài liệu biến mất dù collator đã thu thập đúng.

Với Catalog và TechDocs, có thể dùng entityTransformer hoặc documentTransformer để tùy chỉnh dữ liệu index. Ví dụ bổ sung tags từ Catalog entity:

~~~typescript
const techDocsEntityTransformer = (entity: Entity) => ({
  tags: entity.metadata.tags ?? [],
});
~~~

Khi tùy chỉnh, giữ lại các field mặc định cần thiết. Nếu transformer trả một document mới nhưng bỏ title, text hoặc location, kết quả sẽ không còn đúng cấu trúc.

Có hai giới hạn quan trọng:

- authorization không thể được sửa qua entityTransformer.
- location không thể được sửa qua entityTransformer; hãy dùng locationTemplate để thay đổi URL kết quả.

Nếu một transformer chỉ xử lý một kind, bảo đảm nhánh còn lại vẫn trả document mặc định. Kiểm tra cả decorator custom vì nó có thể lọc document sau khi collator đã tạo ra.

## 10. Kiểm tra search engine và lỗi indexer

Backstage có các engine được hỗ trợ gồm Lunr, Postgres và Elasticsearch/OpenSearch. Kiểm tra engine thực tế trong packages/backend/src/index.ts, package đã cài và cấu hình runtime.

| Engine | Điều cần kiểm tra |
| --- | --- |
| Lunr | Bộ nhớ tiến trình, backend replica và scheduler |
| Postgres | Kết nối DB, migration, quyền và tải truy vấn |
| Elasticsearch | Cluster health, bulk indexing, thread pool và authentication |
| OpenSearch | Endpoint, authentication, quyền index và bulk request |

Tài liệu Search hiện yêu cầu Postgres 12 trở lên; tài liệu Elasticsearch/OpenSearch liệt kê Elasticsearch từ 8.19 và OpenSearch 1.x/2.x. Hãy đối chiếu phiên bản thực tế của Backstage với ma trận hỗ trợ hiện hành.

### 10.1. Elasticsearch/OpenSearch trả 429 khi bulk indexing

Một cluster nhỏ có thể không xử lý được batch mặc định 1000 document và trả:

~~~text
429 Too Many Requests
/_bulk
~~~

Backstage cho phép giảm search.elasticsearch.batchSize:

~~~yaml
search:
  elasticsearch:
    batchSize: 100
~~~

Giảm batch size có thể giảm áp lực lên thread pool và bộ nhớ, đổi lại số request bulk tăng lên. Điều chỉnh dựa trên log và năng lực cluster; không chọn một giá trị cố định cho mọi môi trường.

### 10.2. Kiểm tra batchKeyField

Elasticsearch mặc định tạo _id tự động cho mỗi document. Nếu cấu hình batchKeyField, giá trị field đó phải duy nhất trong tập document. Nếu nhiều document có cùng key, document sau có thể ghi đè document trước.

Chỉ đặt batchKeyField khi thực sự cần định danh ổn định và đã kiểm chứng tính duy nhất. Không dùng title làm key nếu nhiều trang hoặc entity có thể trùng tiêu đề.

### 10.3. Postgres chậm khi tạo highlight

Search Postgres có thể dùng ts_headline để tạo đoạn trích highlight. Nếu truy vấn chậm và log cho thấy chi phí nằm ở highlight, có thể tắt tính năng này:

~~~yaml
search:
  pg:
    highlightOptions:
      useHighlight: false
~~~

Việc tắt highlight thay đổi cách trích đoạn hiển thị; nó không sửa lỗi collator hoặc làm tăng số document được index.

## 11. Phân biệt lỗi indexing với lỗi query và filter giao diện

Một document có thể đã nằm trong index nhưng không xuất hiện trên Search page do truy vấn hoặc bộ lọc.

Kiểm tra theo thứ tự:

1. Từ khóa có xuất hiện trong title hoặc text của document không?
2. Search page có filter theo type, kind, owner hoặc lifecycle không?
3. Query có giới hạn document type không?
4. Có filter extension nội bộ đang loại document không?
5. Người dùng hiện tại có quyền xem document không?
6. Kết quả có nằm ở trang tiếp theo do pagination không?
7. Query translator có diễn giải ký tự đặc biệt, dấu tiếng Việt hoặc cụm từ theo cách mong muốn không?

Search context quản lý term, filters, types, results và page cursor. Search UI cũng hỗ trợ filter extensions và result type filters. Vì vậy, hãy thử cùng truy vấn với bộ lọc tối thiểu trước khi kết luận index bị thiếu.

Nếu backend query trả document nhưng giao diện không hiển thị, kiểm tra result item extension:

~~~typescript
const docsResultItem = SearchResultListItemBlueprint.make({
  name: 'internal-docs-result',
  params: {
    predicate: result => result.type === 'internal-docs',
    component: async () => {
      const { InternalDocsResultItem } = await import('./components');
      return InternalDocsResultItem;
    },
  },
});
~~~

Giá trị result.type phải trùng với type do collator cung cấp. Khi có nhiều result item extension, predicate đầu tiên khớp sẽ được dùng; extension fallback không có predicate nên nằm sau các extension chuyên biệt.

## 12. Xử lý liên kết kết quả Catalog và TechDocs không còn đúng

Mỗi search document có location, tức URL mà người dùng mở khi chọn kết quả. Nếu location không còn khớp với route hiện tại, kết quả vẫn có thể được tìm thấy nhưng click dẫn tới 404 hoặc sai entity.

Mặc định:

| Nguồn | locationTemplate mặc định |
| --- | --- |
| Catalog | /catalog/:namespace/:kind/:name |
| TechDocs | /docs/:namespace/:kind/:name/:path |

Ví dụ cấu hình lại location của Catalog:

~~~yaml
search:
  collators:
    catalog:
      locationTemplate: '/catalog/:namespace/:kind/:name'
~~~

Ví dụ cấu hình location của TechDocs:

~~~yaml
search:
  collators:
    techdocs:
      locationTemplate: '/docs/:namespace/:kind/:name/:path'
~~~

Chỉ thay template khi route thực tế của frontend đã thay đổi. Các placeholder phải tương ứng với namespace, kind, name và path của document. Không trỏ mọi kết quả tới một trang chung vì như vậy sẽ làm mất khả năng mở đúng entity hoặc trang tài liệu.

### 12.1. Vì sao không sửa location trong entityTransformer?

entityTransformer dùng để tùy chỉnh metadata và nội dung tìm kiếm. Backstage không cho phép thay location bằng transformer; cấu hình locationTemplate là điểm điều khiển URL cho Catalog/TechDocs collator.

Nếu đã thay đổi route frontend:

1. Xác nhận route mới tồn tại và hoạt động khi mở trực tiếp.
2. Kiểm tra locationTemplate tương ứng với nguồn kết quả.
3. Kiểm tra namespace/kind/name hoặc path có đúng không.
4. Để collator chạy lại để document được tạo với location mới.
5. Mở một kết quả cũ và một kết quả mới để xác minh.

### 12.2. Entity đổi tên hoặc namespace

Catalog entity identity bao gồm kind, namespace và name. Khi entity đổi tên hoặc namespace, URL kết quả cũng thay đổi. Kiểm tra source descriptor và Catalog entity hiện tại, sau đó để Catalog collator rebuild index.

Nếu link trỏ đúng entity nhưng trang vẫn 404, kiểm tra Catalog route, entity ref và quyền truy cập. Nếu chỉ link TechDocs sai, kiểm tra path của trang trong site đã publish và locationTemplate của TechDocs collator.

### 12.3. Đường dẫn TechDocs thay đổi

Khi file Markdown đổi tên hoặc chuyển thư mục, TechDocs cần được build/publish lại. Search index của TechDocs site cũng phải được cập nhật. Sau đó TechDocs collator mới có thể tạo document với path mới.

Nếu chỉ sửa nội dung Markdown mà không publish site mới, Search vẫn đọc nội dung từ bản site cũ. Nếu site mới đã publish nhưng Search vẫn trỏ tới path cũ sau nhiều chu kỳ, kiểm tra TechDocs collator task, location template và trạng thái indexer.

## 13. Kiểm tra authorization và dữ liệu nhạy cảm

Search có thể chứa document đến từ Catalog, TechDocs và nguồn ngoài. Không nên xem việc một document có thể truy vấn được là bằng chứng người dùng nào cũng được phép đọc nội dung nguồn.

Khi dùng permission framework:

- Kiểm tra authorization metadata của document và resource reference.
- Không xóa metadata authorization trong custom transformer.
- Không dùng frontend filter làm ranh giới bảo mật.
- Không đưa tài liệu bí mật vào collator công khai nếu chưa có cơ chế authorization tương ứng.
- Kiểm tra kết quả bằng cả user được phép và user không được phép.
- Kiểm tra các thay đổi permission sau khi source entity hoặc document được cập nhật.

authorization là metadata riêng của Search document và không thể chỉnh sửa qua entityTransformer. Nếu cần thay đổi chính sách truy cập, hãy sửa cấu hình permission/collator phù hợp thay vì cố ghi đè field này trong transformer.

## 14. Quy trình điều tra sự cố theo từng lớp

Dùng runbook sau để tránh sửa nhiều thành phần cùng lúc:

~~~mermaid
flowchart TD
  Start["Kết quả thiếu hoặc link sai"]
  Source{"Nguồn có dữ liệu đúng?"}
  Module{"Module + collator đã đăng ký?"}
  Task{"Lượt indexing gần nhất thành công?"}
  Index{"Document có trong index/query?"}
  UI{"Query/filter/UI có loại kết quả?"}
  Link{"location có khớp route?"}
  FixSource["Sửa Catalog / TechDocs / nguồn ngoài"]
  FixCollator["Sửa package, filter, schedule hoặc transformer"]
  FixEngine["Sửa kết nối, quyền, batch size hoặc engine"]
  FixQuery["Sửa query filter / type / renderer"]
  FixLocation["Sửa locationTemplate hoặc route"]
  Verify["Chờ lượt rebuild thành công và kiểm tra lại"]
  Start --> Source
  Source -->|Không| FixSource
  Source -->|Có| Module
  Module -->|Không| FixCollator
  Module -->|Có| Task
  Task -->|Không| FixCollator
  Task -->|Có| Index
  Index -->|Không| FixEngine
  Index -->|Có| UI
  UI -->|Có vấn đề| FixQuery
  UI -->|Ổn| Link
  Link -->|Sai| FixLocation
  Link -->|Đúng| Verify
  FixSource --> Verify
  FixCollator --> Verify
  FixEngine --> Verify
  FixQuery --> Verify
  FixLocation --> Verify
~~~

Trình tự kiểm tra chi tiết:

1. Ghi lại truy vấn, user, filter, type và URL đang lỗi.
2. Xác minh nguồn trong Catalog/TechDocs/hệ thống ngoài.
3. Xác minh module và collator được đăng ký.
4. Kiểm tra lịch scheduler, timeout và lần chạy gần nhất.
5. Đọc log để tìm lỗi nguồn, credential, pagination hoặc indexer.
6. Xác minh document có các field title/text/location.
7. Kiểm tra engine và query/filter.
8. Kiểm tra result item extension.
9. Kiểm tra URL location và route frontend.
10. Sau khi sửa, chờ một lượt indexing hoàn tất và kiểm thử lại.

## 15. Bài thực hành: khôi phục tìm kiếm TechDocs của Payments API

### Tình huống

Trang TechDocs của Payments API mở bình thường nhưng Search không tìm thấy trang operations/runbook.md. Một số kết quả cũ vẫn mở tới URL không tồn tại sau khi nhóm đổi cấu trúc tài liệu.

### Bước 1 — Kiểm tra Catalog entity

Xác minh entity có annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

Xác nhận entity có trong Catalog và annotation trỏ đúng repository/path.

### Bước 2 — Kiểm tra site đã publish

- Xác nhận CI đã build/publish sau lần đổi cấu trúc.
- Kiểm tra site output có trang runbook mới.
- Kiểm tra TechDocs search index có entry của trang mới.
- Mở trực tiếp trang từ TechDocs để xác minh.

### Bước 3 — Kiểm tra TechDocs collator

- Backend có @backstage/plugin-search-backend-module-techdocs.
- Collator có schedule và không timeout.
- Không có custom filter loại Payments API.
- Không có lỗi đọc TechDocs storage hoặc Catalog API.

### Bước 4 — Kiểm tra URL kết quả

Đảm bảo location template khớp route frontend:

~~~yaml
search:
  collators:
    techdocs:
      locationTemplate: '/docs/:namespace/:kind/:name/:path'
~~~

Nếu app dùng route tùy chỉnh, cập nhật template tương ứng. Không thay location trong entityTransformer.

### Bước 5 — Xác minh sau indexing

- Chạy truy vấn với filter type tối thiểu.
- Tìm tiêu đề Runbook và một cụm từ đặc trưng trong nội dung.
- Mở kết quả mới và xác nhận path không còn 404.
- Xác minh kết quả cũ không còn xuất hiện sau một lượt rebuild thành công.
- Thử bằng tài khoản có quyền và không có quyền nếu tài liệu được bảo vệ.

### Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Entity không có techdocs-ref | Không được TechDocs collator thu thập |
| Entity có annotation hợp lệ | Nằm trong tập entity cần index |
| Site chưa publish lại | Search chưa có nội dung mới |
| Site có trang runbook và search index mới | Trang được collator thu thập |
| Collator chạy thành công | Document được ghi vào search engine |
| Filter type không giới hạn | Kết quả xuất hiện nếu từ khóa khớp |
| Route mới và locationTemplate đúng | Click mở đúng trang |
| locationTemplate sai | Kết quả có thể tìm thấy nhưng click sai route |
| Collator timeout | Task indexing báo lỗi và cần điều tra |
| Search backend user thiếu quyền | Kết quả bị giới hạn theo permission policy |

## 16. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không có kết quả Catalog | Thiếu Catalog collator hoặc entity không có trong Catalog | Đăng ký module và kiểm tra Catalog trước |
| Chỉ thấy Component production | Filter Catalog đang giới hạn lifecycle | Rà soát search.collators.catalog.filter |
| Không có kết quả TechDocs | Thiếu module hoặc thiếu techdocs-ref | Kiểm tra annotation và TechDocs collator |
| Nội dung TechDocs cũ | Site chưa build/publish hoặc collator chưa chạy lại | Publish site mới rồi kiểm tra lượt indexing |
| Thiếu một phần record từ API ngoài | Chưa xử lý hết pagination | Lặp tới khi hết cursor/continuation token |
| Index task timeout | Timeout thấp hoặc nguồn/engine xử lý chậm | Xem log, tối ưu batch/pagination và điều chỉnh timeout |
| Elasticsearch trả 429 | Bulk batch vượt khả năng thread pool | Giảm search.elasticsearch.batchSize |
| Kết quả trùng hoặc mất document | batchKeyField không duy nhất | Dùng key ổn định và duy nhất hoặc bỏ cấu hình |
| Kết quả chỉ thiếu khi bật filter | Query type/filter hoặc permission loại kết quả | Thử truy vấn tối thiểu và kiểm tra policy |
| Kết quả không render | Result item predicate không khớp type | Đồng bộ type giữa collator và frontend extension |
| Click Catalog trả 404 | locationTemplate không khớp route hoặc entity ref cũ | Kiểm tra Catalog route, namespace/kind/name |
| Click TechDocs trả 404 | Path trang đổi hoặc location template sai | Publish site, kiểm tra page path và template |
| Kết quả cũ còn sau khi đổi route | Chưa có lượt rebuild mới thành công | Kiểm tra scheduler và lỗi collator |
| Lunr trả kết quả không đồng nhất giữa replica | Mỗi backend node giữ index in-memory riêng | Dùng engine phù hợp production và cấu hình scheduler nhất quán |
| Postgres query chậm khi highlight | ts_headline tốn tài nguyên | Đánh giá highlightOptions.useHighlight |
| Search page lỗi nhưng engine khỏe | Frontend plugin/API/filter có vấn đề | Kiểm tra SearchApi, route, extension và network |

## 17. Checklist vận hành Search

- [ ] Search backend được cài và đăng ký trong backend app.
- [ ] Engine module đúng với cấu hình và database hiện tại.
- [ ] Catalog collator được đăng ký.
- [ ] TechDocs collator được đăng ký nếu portal cần tìm tài liệu.
- [ ] Custom collator được đăng ký và có schedule.
- [ ] Catalog filter không loại nhầm entity cần tìm.
- [ ] TechDocs entity có backstage.io/techdocs-ref.
- [ ] Nguồn TechDocs đã build/publish phiên bản mới.
- [ ] Scheduler frequency và timeout phù hợp với thời gian indexing.
- [ ] Log thể hiện lần indexing gần nhất hoàn thành.
- [ ] Custom collator xử lý hết pagination và kiểm tra HTTP errors.
- [ ] Mỗi document có title, text, location hợp lệ.
- [ ] Transformer giữ các field cần thiết và không loại document ngoài ý muốn.
- [ ] authorization được xử lý theo permission policy.
- [ ] Elasticsearch/OpenSearch không có bulk 429 hoặc lỗi cluster.
- [ ] Postgres version và connection phù hợp.
- [ ] Không dùng Lunr in-memory làm search engine production.
- [ ] locationTemplate khớp route Catalog/TechDocs.
- [ ] Result item predicate khớp document type.
- [ ] Query type, filter và pagination được kiểm thử.
- [ ] Có kiểm thử truy vấn cho Catalog, TechDocs và nguồn ngoài.
- [ ] Có kiểm thử URL của kết quả sau khi đổi entity identity hoặc đường dẫn tài liệu.

## Tài liệu tham khảo

- [Backstage — Search Overview](https://backstage.io/docs/features/search/): tổng quan Search, các nguồn tích hợp và search engine.
- [Backstage — Getting Started with Search](https://backstage.io/docs/features/search/getting-started/): cài frontend/backend, đăng ký module và cấu hình scheduler.
- [Backstage — Search Concepts](https://backstage.io/docs/features/search/concepts/): documents, indices, collators, decorators và scheduled rebuild.
- [Backstage — Search Architecture](https://backstage.io/docs/features/search/architecture/): mô hình bulk indexing và giới hạn event-driven/incremental indexing.
- [Backstage — Collators](https://backstage.io/docs/features/search/collators/): Catalog/TechDocs collator, schedule, filter và TechDocs entity filter.
- [Backstage — Search Engines](https://backstage.io/docs/features/search/search-engines/): Lunr, Postgres, Elasticsearch/OpenSearch và xử lý bulk batch.
- [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/): document fields, pagination, schedule và test collator.
- [Backstage — Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/): entity/document transformers, location và custom result rendering.
- [Backstage — TechDocs Search Collator Config](https://github.com/backstage/backstage/blob/master/plugins/search-backend-module-techdocs/config.d.ts): locationTemplate, parallelismLimit, legacyPathCasing và schedule.

> **Lưu ý phiên bản:** API, package và tùy chọn Search có thể thay đổi theo phiên bản Backstage. Các ví dụ sử dụng backend system mới và module Search hiện hành. Trước khi thay đổi index engine, location template hoặc custom transformer, hãy đối chiếu package version trong lockfile, cấu hình runtime và route frontend của portal.
