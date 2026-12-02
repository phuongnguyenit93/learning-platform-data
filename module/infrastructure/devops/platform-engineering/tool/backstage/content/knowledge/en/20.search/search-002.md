# Vai trò của document, collator, index và kết quả tìm kiếm

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích cách Backstage Search biến nội dung từ nhiều nguồn thành dữ liệu có thể tìm kiếm.
- Phân biệt document, collator, decorator, indexer, index và search engine.
- Mô tả luồng tạo index và luồng truy vấn từ frontend đến search engine.
- Giải thích vai trò của document type, query translator và scheduler.
- Nhận biết các collator mặc định cho Software Catalog và TechDocs.
- Chọn Lunr, PostgreSQL hoặc Elasticsearch/OpenSearch theo môi trường triển khai.
- Xây dựng collator cho nguồn dữ liệu riêng và kiểm tra kết quả tìm kiếm trong portal DEVOPS_BACKSTAGE.

## 1. Backstage Search giải quyết vấn đề gì?

Một portal lập trình viên có nhiều loại thông tin: Component trong Software Catalog, API contract, tài liệu TechDocs, runbook vận hành, hướng dẫn onboarding, bài viết kỹ thuật và dữ liệu từ các plugin nội bộ. Nếu mỗi plugin tự xây một ô tìm kiếm riêng, người dùng phải biết nội dung nằm ở đâu trước khi tìm.

Backstage Search cung cấp một lớp tìm kiếm chung để các plugin có thể đưa nội dung của mình vào một trải nghiệm thống nhất. Search không phải là một search engine cụ thể. Nó cung cấp hợp đồng chung giữa Backstage và engine lưu trữ/truy vấn, đồng thời cho phép plugin bổ sung dữ liệu thông qua collator.

Ví dụ trong DEVOPS_BACKSTAGE:

- Catalog đưa Component, API, System và Resource vào tìm kiếm.
- TechDocs đưa các trang hướng dẫn và runbook đã build vào tìm kiếm.
- Một plugin nội bộ có thể đưa quy trình cấp môi trường hoặc bài viết kỹ thuật vào tìm kiếm.

Người dùng nhập một từ khóa trên trang Search. Hệ thống trả về các kết quả có thể đến từ nhiều nguồn, mỗi kết quả có tiêu đề, phần mô tả và vị trí để mở nội dung gốc.

```mermaid
flowchart TD
    A[Nguồn nội dung] --> B[Collator]
    B --> C[Document stream]
    C --> D[Decorator tùy chọn]
    D --> E[Indexer]
    E --> F[Index theo document type]
    F --> G[Search engine]
    H[Người dùng nhập truy vấn] --> I[Search frontend]
    I --> J[Search backend]
    J --> K[Query translator]
    K --> G
    G --> L[Search results]
    L --> M[Result item phù hợp với từng type]
```

## 2. Document: đơn vị nội dung có thể tìm kiếm

### 2.1. Document đại diện cho điều gì?

Trong Backstage Search, document là một biểu diễn chuẩn hóa của một mục nội dung có thể tìm thấy. Document có thể đại diện cho:

- Một entity trong Software Catalog.
- Một trang Markdown đã được TechDocs build.
- Một bài viết trong knowledge base.
- Một runbook hoặc hướng dẫn triển khai.
- Một câu hỏi và câu trả lời từ hệ thống hỗ trợ.

Document không nhất thiết là một file vật lý. Nó là bản ghi mà collator tạo ra để search engine lập chỉ mục.

### 2.2. Các trường tối thiểu

Một document có ít nhất ba trường:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `title` | Tiêu đề kết quả hiển thị cho người dùng. | `Deploy Orders API` |
| `text` | Nội dung văn bản được dùng để tìm kiếm và tạo phần mô tả kết quả. | `Các bước triển khai Orders API lên Kubernetes...` |
| `location` | Đường dẫn hoặc URL mở nội dung gốc. | `/docs/default/component/orders-service/deploy` |

Document có thể chứa thêm các trường tùy theo nguồn dữ liệu, chẳng hạn `owner`, `tags`, `entityRef`, `author` hoặc `updatedAt`. Những trường bổ sung giúp filter, trình bày hoặc làm giàu kết quả; chúng không thay thế ba trường cơ bản.

Ví dụ một document runbook:

```ts
const document = {
  title: 'Deploy Orders API',
  text: 'Hướng dẫn triển khai Orders API lên Kubernetes...',
  location: '/runbooks/orders-api/deploy',
  owner: 'group:default/team-orders',
  tags: ['kubernetes', 'deployment', 'orders'],
};
```

### 2.3. Document cần có chất lượng như thế nào?

Document tốt cần đáp ứng ba yêu cầu:

1. **Tiêu đề có ý nghĩa:** người dùng có thể nhận ra nội dung chỉ qua title.
2. **Text đủ ngữ cảnh:** chứa thuật ngữ, mô tả và nội dung quan trọng mà người dùng có thể tìm.
3. **Location còn hiệu lực:** khi nhấn kết quả, người dùng mở được trang nguồn tương ứng.

Không nên đưa toàn bộ dữ liệu thô hoặc payload lớn vào text. Hãy trích nội dung hữu ích cho tìm kiếm, bỏ markup không cần thiết và giới hạn dữ liệu ở mức phù hợp. Không đưa token, password, private key hoặc thông tin nhạy cảm vào document.

### 2.4. Một mục nguồn có thể tạo nhiều document

Một repository TechDocs có thể chứa hàng chục trang Markdown. Collator TechDocs tạo document cho từng trang để người dùng tìm được đúng nội dung, thay vì chỉ tạo một kết quả đại diện cho toàn bộ repository.

Tương tự, một knowledge base có nhiều bài viết nên tạo một document cho mỗi bài. Cách chia nhỏ này giúp:

- Tìm được đúng trang hoặc bài viết.
- Mở kết quả trực tiếp tại nội dung phù hợp.
- Tạo snippet sát với truy vấn.
- Phân loại hoặc lọc kết quả theo từng mục.

Ranh giới document nên tương ứng với đơn vị mà người dùng muốn mở và đọc độc lập.

## 3. Collator: thu thập và chuẩn hóa document

### 3.1. Collator chịu trách nhiệm gì?

Collator là thành phần xác định **nguồn nào có thể tìm kiếm** và chuyển dữ liệu từ nguồn đó thành document theo cấu trúc Search hiểu được.

Một collator thường thực hiện các việc:

1. Kết nối tới nguồn dữ liệu như Catalog API, TechDocs storage hoặc một REST API nội bộ.
2. Đọc các bản ghi hoặc trang cần lập chỉ mục.
3. Chuẩn hóa dữ liệu thành document.
4. Phát từng document qua một readable stream để Search backend xử lý.

Một collator thường chịu trách nhiệm cho một loại nội dung. Ví dụ:

| Collator | Nguồn dữ liệu | Document được tạo |
| --- | --- | --- |
| Catalog collator | Software Catalog | Component, API, System, Resource và các entity khác. |
| TechDocs collator | TechDocs | Trang tài liệu đã build. |
| Runbooks collator | API quản lý runbook nội bộ | Mỗi runbook hoặc mỗi trang runbook. |
| FAQ collator | Knowledge base | Mỗi câu hỏi hoặc bài giải đáp. |

### 3.2. Document type của collator

Collator factory khai báo thuộc tính `type` để xác định loại document mà nó tạo ra. Ví dụ:

```ts
export class RunbooksCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'platform-runbooks';

  // Phần triển khai factory...
}
```

Giá trị type được dùng để phân biệt nhóm document/index. Frontend có thể dựa vào `result.type` để chọn component hiển thị tương ứng. Vì vậy, type của collator và predicate của result item phải thống nhất.

Không nhầm document type với định dạng nội dung. Ví dụ `platform-runbooks` là loại nội dung trong Search; nó không có nghĩa file runbook phải ở định dạng Markdown hay YAML.

### 3.3. Collator factory và document stream

Trong API Search, collator factory triển khai `DocumentCollatorFactory`. Factory cung cấp phương thức `getCollator()` để trả về readable stream. Mỗi phần tử của stream là một `IndexableDocument`.

Phương thức `execute()` thường được viết dưới dạng async generator để lấy dữ liệu và `yield` từng document. Cách này phù hợp với nguồn có nhiều bản ghi vì không cần giữ toàn bộ dữ liệu trong bộ nhớ cùng lúc.

Ví dụ rút gọn:

```ts
import { Readable } from 'node:stream';
import {
  type DocumentCollatorFactory,
  type IndexableDocument,
} from '@backstage/plugin-search-common';

export class RunbooksCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'platform-runbooks';

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    const runbooks = await loadRunbooks();

    for (const runbook of runbooks) {
      yield {
        title: runbook.title,
        text: runbook.summary + ' ' + runbook.body,
        location: '/runbooks/' + runbook.id,
        owner: runbook.owner,
      };
    }
  }
}
```

Đây là phần lõi của factory; hàm `loadRunbooks()` đại diện cho client truy xuất nguồn dữ liệu thực tế. Trong ứng dụng thật, cần xử lý timeout, lỗi HTTP, phân trang và xác thực với hệ thống nguồn.

### 3.4. Phân trang khi nguồn có nhiều dữ liệu

Không nên tải hàng trăm nghìn bản ghi vào một mảng rồi mới tạo document. Dùng cursor hoặc page token của API nguồn:

```ts
private async *execute(): AsyncGenerator<IndexableDocument> {
  let cursor: string | undefined;

  do {
    const page = await fetchRunbookPage(cursor);

    for (const item of page.items) {
      yield {
        title: item.title,
        text: item.summary + ' ' + item.body,
        location: '/runbooks/' + item.id,
      };
    }

    cursor = page.nextCursor;
  } while (cursor);
}
```

Nếu nguồn không có cursor, có thể dùng offset/page number, nhưng cần xử lý trường hợp dữ liệu thay đổi giữa các lần lấy trang để tránh bỏ sót hoặc lặp document.

## 4. Index và indexer: nơi document được tổ chức và ghi nhận

### 4.1. Index là gì?

Index là tập hợp document đã được tổ chức để có thể truy vấn nhanh. Search engine xây dựng cấu trúc dữ liệu phù hợp với cách tìm kiếm, chẳng hạn inverted index, token map, postings hoặc cấu trúc riêng của từng engine.

Trong Backstage Search, các document thường được nhóm theo type của collator. Ví dụ:

| Document type | Index có thể chứa |
| --- | --- |
| `software-catalog` | Các entity của Software Catalog. |
| `techdocs` | Các trang TechDocs. |
| `platform-runbooks` | Các runbook do collator nội bộ cung cấp. |

Index không phải bản sao nguyên trạng của database nguồn. Nó là biểu diễn phục vụ truy vấn, được tạo lại theo lịch hoặc theo cơ chế indexer của engine.

### 4.2. Indexer làm gì?

Indexer là quá trình nhận document đã được chuẩn hóa và ghi chúng vào search engine. Trong Backstage, đây không phải một component mà developer thường phải tự triển khai riêng. Search backend điều phối luồng dữ liệu từ collator, qua decorator nếu có, rồi tới indexer ghi vào engine.

Quy trình indexing:

1. Scheduler kích hoạt một lần chạy collator.
2. Collator đọc nguồn và phát document.
3. Decorator có thể biến đổi hoặc bổ sung metadata.
4. Indexer gửi document theo lô tới search engine.
5. Search engine cập nhật index tương ứng với document type.

### 4.3. Index theo type giúp tách nguồn dữ liệu

Tách index theo document type giúp Search:

- Quản lý lịch rebuild riêng cho từng nguồn.
- Áp dụng cách trình bày riêng cho từng loại kết quả.
- Lọc kết quả theo loại document.
- Tối ưu truy vấn hoặc cấu hình engine theo nhóm dữ liệu.

Không nên tạo type mới cho từng team nếu các document có cùng ý nghĩa và cùng cách hiển thị. Ví dụ, nếu tất cả runbook nội bộ có chung cấu trúc, hãy dùng một type `platform-runbooks` và đưa team/owner vào metadata.

### 4.4. Định danh document và tránh ghi đè

Mỗi document nên có `location` ổn định, trỏ về đúng nội dung nguồn. Với Elasticsearch, indexer mặc định có thể tạo document ID tự động; cấu hình `batchKeyField` cho phép chọn một trường làm ID ổn định khi cần. Giá trị đó phải duy nhất trong tập document của index, nếu không document khác có thể bị ghi đè.

Không dùng title làm định danh vì title có thể đổi hoặc trùng nhau. Nên dùng ID bất biến từ hệ thống nguồn hoặc một khóa duy nhất được kiểm soát.

## 5. Decorator: làm giàu document trước khi lập chỉ mục

### 5.1. Khi nào cần decorator?

Collator biết về nguồn dữ liệu của nó, nhưng không phải lúc nào cũng có đủ ngữ cảnh. Ví dụ:

- TechDocs collator biết trang tài liệu và entity nguồn, nhưng cần thông tin owner từ Catalog.
- Collator runbook biết nội dung và đường dẫn, nhưng cần thêm system hoặc team phụ trách.
- Một nguồn bài viết có dữ liệu author, nhưng portal muốn thêm tag theo domain sản phẩm.

Decorator là transform stream nằm giữa collator và indexer. Nó có thể:

- Thêm trường metadata.
- Sửa hoặc chuẩn hóa trường hiện có.
- Loại bỏ trường không cần thiết.
- Lọc document không được phép lập chỉ mục.
- Trong một số trường hợp, bổ sung document liên quan.

### 5.2. Collator và decorator khác nhau

| Thành phần | Trách nhiệm chính | Câu hỏi nó trả lời |
| --- | --- | --- |
| Collator | Đọc nguồn và tạo document. | Nội dung nào cần được tìm kiếm? |
| Decorator | Biến đổi/làm giàu document đã tạo. | Cần bổ sung ngữ cảnh nào trước khi index? |
| Indexer | Ghi document đã xử lý vào engine. | Làm thế nào để lưu và cập nhật index? |

Nếu một nguồn dữ liệu có thể tự cung cấp đầy đủ title, text, location và owner, không cần tạo decorator chỉ để chuyển dữ liệu qua một lớp khác. Decorator phù hợp khi metadata đến từ nguồn khác hoặc cần áp dụng chung cho nhiều collator.

## 6. Search engine: nơi thực hiện truy vấn

### 6.1. Search plugin không phải search engine

Backstage Search tách API và quy trình indexing khỏi engine cụ thể. Search backend giao tiếp với một Search Engine thông qua abstraction. Nhờ vậy, ứng dụng có thể thay đổi engine mà không cần viết lại toàn bộ collator và frontend.

Các engine được tài liệu Backstage hiện hành hỗ trợ:

| Engine | Đặc điểm | Môi trường phù hợp |
| --- | --- | --- |
| Lunr | Engine in-memory, cấu hình đơn giản, có sẵn trong Search backend. | Phát triển local hoặc thử nghiệm. |
| PostgreSQL | Dùng database PostgreSQL đã có của Backstage, không cần vận hành thêm search cluster. | Portal có quy mô vừa và muốn giảm thành phần hạ tầng. |
| Elasticsearch | Engine tìm kiếm chuyên dụng, hỗ trợ indexing/query quy mô lớn và cấu hình nâng cao. | Hệ thống cần khả năng tìm kiếm chuyên biệt và vận hành cluster. |
| OpenSearch | Engine tương thích với module Elasticsearch của Backstage. | Hệ thống đã vận hành OpenSearch hoặc cần dịch vụ search riêng. |

Lunr phù hợp khi phát triển local nhưng tài liệu Backstage khuyến nghị không dùng nó cho production. PostgreSQL Search yêu cầu PostgreSQL 12 trở lên. Tài liệu Search Engines hiện nêu Elasticsearch từ 8.19 trở lên và OpenSearch 1.x/2.x; cần đối chiếu lại compatibility khi nâng cấp.

### 6.2. Chọn engine theo nhu cầu

Khi lựa chọn engine cho DEVOPS_BACKSTAGE, cân nhắc:

- Số lượng document và tốc độ tăng dữ liệu.
- Tần suất collator rebuild index.
- Tài nguyên CPU, RAM, storage và connection pool.
- Khả năng vận hành, backup, monitoring và nâng cấp.
- Khả năng chịu tải truy vấn đồng thời.
- Nhu cầu fuzzy search, highlighting và tuning query.

Nếu portal chỉ có Catalog và vài nghìn trang TechDocs, PostgreSQL có thể là lựa chọn đơn giản nếu database hiện có đáp ứng tải. Nếu có nhiều nguồn, hàng trăm nghìn document hoặc yêu cầu tuning tìm kiếm chuyên sâu, cân nhắc Elasticsearch/OpenSearch và kiểm thử tải trước khi triển khai.

### 6.3. Cấu hình Lunr cho phát triển local

Lunr đã được tích hợp trong search backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));

backend.start();
```

Với cấu hình này, Backstage có thể chạy Search mà không cần cài thêm engine riêng. Dùng cấu hình này để phát triển local và kiểm tra luồng document; chọn engine phù hợp trước khi triển khai production.

### 6.4. Cấu hình PostgreSQL

Nếu Backstage đã dùng PostgreSQL và muốn dùng database này cho Search:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-pg
```

Đăng ký plugin/module:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));

backend.start();
```

Module PostgreSQL sử dụng database manager của Backstage. Nếu PostgreSQL không được cấu hình cho backend, Search có thể sử dụng Lunr in-memory theo cấu hình mặc định.

### 6.5. Cấu hình Elasticsearch/OpenSearch

Cài module:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-elasticsearch
```

Đăng ký:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-elasticsearch'));

backend.start();
```

Ví dụ cấu hình OpenSearch:

```yaml
search:
  elasticsearch:
    provider: opensearch
    node: http://localhost:9200
    auth:
      username: opensearch
      password: ${OPENSEARCH_PASSWORD}
```

Ví dụ dùng biến môi trường để giữ credential ngoài file cấu hình. Không commit password hoặc API key thật vào repository.

## 7. Query translator: chuyển truy vấn chung thành truy vấn engine

### 7.1. Vì sao cần query translator?

Người dùng nhập một truy vấn theo cách trung lập với engine: từ khóa, filter và loại document mong muốn. Tuy nhiên, Lunr, PostgreSQL, Elasticsearch và OpenSearch có cú pháp và khả năng truy vấn khác nhau.

Query translator chuyển abstract search query thành truy vấn cụ thể mà engine đang dùng có thể hiểu. Nó giúp frontend và plugin không phải biết chi tiết DSL của Elasticsearch hay cách Lunr token hóa nội dung.

Ví dụ truy vấn ở mức khái niệm:

```yaml
term: deployment
filters:
  type: platform-runbooks
  owner: group:default/team-platform
```

Translator và search engine sẽ diễn giải các điều kiện đó theo khả năng của engine. Các engine đi kèm Backstage có translator đơn giản; tổ chức có thể tùy chỉnh translator nếu cần tuning về scoring, fuzziness hoặc cách áp dụng filter.

### 7.2. Query translator không tạo document

Phân biệt rõ:

- Collator quyết định nội dung nào được đưa vào index.
- Decorator làm giàu hoặc lọc document trước khi index.
- Query translator chuyển truy vấn của người dùng sang ngôn ngữ engine.
- Search engine thực hiện truy vấn trên index.

Nếu document thiếu nội dung, cần sửa nguồn hoặc collator. Nếu document có đủ nhưng kết quả xếp hạng chưa phù hợp, cần xem query translator, cấu hình engine, field mapping và cách người dùng lọc.

## 8. Scheduler và chu kỳ xây dựng index

### 8.1. Search dùng scheduled bulk indexing

Backstage Search tập trung vào việc rebuild index theo lịch. Mỗi collator có thể có lịch chạy riêng vì nguồn dữ liệu thay đổi với tần suất khác nhau.

Ví dụ:

- Catalog metadata thay đổi tương đối thường xuyên.
- TechDocs có thể thay đổi sau mỗi lần CI build.
- Runbook nội bộ có thể cập nhật ít thường xuyên hơn.

Collator Catalog và TechDocs mặc định được cấu hình chạy theo chu kỳ 10 phút trong tài liệu hiện hành. Custom collator được scaffold cũng dùng mặc định 10 phút nếu không ghi đè.

### 8.2. Cấu hình schedule cho từng collator

Ví dụ điều chỉnh lịch Catalog và TechDocs:

```yaml
search:
  collators:
    catalog:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { minutes: 10 }
        timeout: { minutes: 3 }
    techdocs:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { minutes: 30 }
        timeout: { minutes: 15 }
```

Các trường:

- `initialDelay`: thời gian chờ trước lần chạy đầu.
- `frequency`: khoảng thời gian giữa các lần chạy.
- `timeout`: giới hạn thời gian cho một lần chạy.

Lịch thực tế cần dựa trên thời gian collator hoàn tất và mức độ mới mà người dùng yêu cầu. Không đặt timeout thấp hơn thời gian rebuild bình thường.

### 8.3. Vì sao có độ trễ giữa nguồn và kết quả?

Giả sử một trang TechDocs được publish lúc 10:02, nhưng collator chạy lúc 10:10. Trang có thể chỉ xuất hiện trong Search sau lần rebuild thành công đó. Đây là độ trễ do lịch indexing.

Kiến trúc hiện tại không hướng tới quản lý index theo event hoặc incremental update trực tiếp. Thay đổi ở nguồn thường được phản ánh khi lần chạy collator tiếp theo hoàn tất. Vì vậy, cần truyền thông rõ độ trễ đồng bộ dự kiến cho người dùng portal.

### 8.4. Nhiều backend instance và scheduler

Khi triển khai nhiều backend instance, cần cấu hình scheduler có khả năng điều phối phân tán để tránh nhiều node cùng chạy một lượt rebuild không cần thiết. Với Lunr in-memory, mỗi process có index riêng trong bộ nhớ; điều này có thể dẫn tới kết quả không nhất quán giữa các instance. Lunr cũng không phải lựa chọn production được khuyến nghị.

Với engine dùng chung như PostgreSQL hoặc Elasticsearch/OpenSearch, index được lưu tập trung, nhưng vẫn cần cấu hình scheduler và backend worker phù hợp để không tạo tải indexing trùng lặp.

## 9. Search result: document sau khi được truy vấn

### 9.1. Search result được tạo ra như thế nào?

Sau khi index đã có document, người dùng nhập từ khóa trên frontend. Search context quản lý term, filters, document types, kết quả và phân trang. Search API gửi truy vấn tới backend; backend chuyển truy vấn qua translator rồi gọi engine.

Engine tìm document phù hợp và trả kết quả. Search frontend hiển thị danh sách theo result type, có thể kèm phần text, rank hoặc highlight tùy engine và cấu hình.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant F as Search Frontend
    participant B as Search Backend
    participant T as Query Translator
    participant E as Search Engine
    U->>F: Nhập từ khóa và chọn filter
    F->>B: Search query
    B->>T: Abstract query
    T->>E: Engine-specific query
    E-->>B: Matched documents
    B-->>F: Search results
    F-->>U: Result list theo type
    U->>F: Mở một kết quả
    F-->>U: Điều hướng tới location
```

### 9.2. Những thông tin người dùng nhìn thấy

Một result item thường trình bày:

- Title: tên nội dung có thể nhấn để mở.
- Text: phần mô tả hoặc snippet.
- Icon: biểu tượng đại diện cho loại nội dung.
- Metadata bổ sung: owner, tags, loại tài liệu hoặc nguồn nếu component tùy chỉnh hỗ trợ.

Trường `location` quyết định nơi liên kết dẫn tới. Nếu location sai hoặc không còn tồn tại, document vẫn có thể được tìm thấy nhưng người dùng không mở được nội dung.

### 9.3. Result type quyết định cách trình bày

Search page có thể dùng result item khác nhau cho từng loại document. Catalog plugin cung cấp result item riêng cho Catalog; TechDocs plugin cung cấp result item riêng cho TechDocs. Các extension này được tự động phát hiện khi plugin tương ứng được cài đặt.

Với custom collator, kết quả có thể dùng default list item. Nếu muốn hiển thị thêm owner, tag hoặc trạng thái runbook, có thể tạo custom result list item và đăng ký predicate theo `result.type`.

Ví dụ:

```ts
const runbookResultItem = SearchResultListItemBlueprint.make({
  name: 'platform-runbooks',
  params: {
    predicate: result => result.type === 'platform-runbooks',
    component: async () => {
      const { RunbookSearchResultListItem } = await import(
        './components/RunbookSearchResultListItem'
      );
      return RunbookSearchResultListItem;
    },
  },
});
```

Điều kiện predicate phải khớp chính xác với type của collator factory. Nếu type khác nhau, custom component không được chọn và frontend có thể hiển thị bằng default result item.

## 10. Các collator mặc định của Backstage

### 10.1. Catalog collator

Catalog collator đưa các entity trong Software Catalog vào Search. Nhờ đó, lập trình viên có thể tìm Component, API, System, Group và các entity khác ngay từ trang Search.

Catalog collator hỗ trợ cấu hình filter. Ví dụ chỉ index API OpenAPI và Component production:

```yaml
search:
  collators:
    catalog:
      filter:
        - kind: ['API']
          spec.type: openapi
        - kind: ['Component']
          spec.lifecycle: production
```

Các nhóm filter ở dạng danh sách được kết hợp theo OR giữa các nhóm; các điều kiện trong cùng một nhóm được kết hợp theo AND. Vì vậy, ví dụ trên chọn API có type openapi hoặc Component có lifecycle production.

### 10.2. TechDocs collator

TechDocs collator đưa các trang TechDocs đã được Catalog nhận diện vào Search. Mặc định, collator lọc các entity có annotation `backstage.io/techdocs-ref`.

Điều này có nghĩa một Component có TechDocs source annotation mới được xem xét để index tài liệu. Nếu trang TechDocs không xuất hiện trong Search, cần kiểm tra:

- Entity đã được ingest vào Catalog chưa.
- Annotation `backstage.io/techdocs-ref` có tồn tại và đúng không.
- TechDocs site đã được build/publish chưa.
- TechDocs collator đã chạy thành công chưa.

### 10.3. Cài đặt các collator mặc định

Trong backend mới, có thể đăng ký Search backend và hai module Catalog/TechDocs:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
```

Kiểm tra cấu trúc ứng dụng hiện tại trước khi thêm module vì một số scaffold đã cài sẵn các module này. Tránh đăng ký trùng cùng một module.

## 11. Thiết lập Search frontend

### 11.1. Thêm Search plugin

Trong New Frontend System, cài:

```bash
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
```

Sau khi được cài đặt và app feature discovery nhận diện, Search cung cấp:

- Trang tìm kiếm tại `/search`.
- Mục điều hướng Search ở sidebar.
- Search modal có thể mở từ sidebar.
- Search result list item extensions từ các plugin đã cài.

### 11.2. Cấu hình Search page

Ví dụ tắt search result tracking:

```yaml
app:
  extensions:
    - page:search:
        config:
          noTrack: true
```

Search page có thể được tùy chỉnh qua frontend extensions, result list item, filters và result type filters. Giao diện cụ thể phụ thuộc nhu cầu portal; Search plugin quản lý state và logic truy vấn, còn app có thể quyết định cách sắp xếp và trình bày các thành phần.

## 12. Xây dựng custom collator cho DEVOPS_BACKSTAGE

Giả sử nhóm Platform Engineering có API nội bộ cung cấp danh sách runbook. Mỗi runbook có ID, title, summary, body và owner. Mục tiêu là đưa runbook vào Search để lập trình viên tìm được hướng dẫn vận hành.

### 12.1. Sinh backend module

Tại thư mục gốc Backstage, chạy:

```bash
yarn new --select search-collator-module
```

Chọn module ID, ví dụ `platform-runbooks`. CLI tạo package tương tự:

```text
plugins/
└── search-backend-module-platform-runbooks/
    └── src/
        ├── collator/
        │   ├── PlatformRunbooksCollatorFactory.ts
        │   └── PlatformRunbooksCollatorFactory.test.ts
        ├── index.ts
        └── module.ts
```

CLI có thể tự thêm module vào backend entry point. Kiểm tra file đã sinh và giữ import/API theo phiên bản Backstage của dự án.

### 12.2. Cấu hình nguồn dữ liệu

Trong `app-config.yaml`:

```yaml
platformRunbooks:
  baseUrl: https://platform-api.acme.example.com

search:
  collators:
    platformRunbooks:
      schedule:
        initialDelay: { seconds: 30 }
        frequency: { minutes: 30 }
        timeout: { minutes: 5 }
```

Trong ứng dụng thật, URL nguồn và credential phải được cấu hình theo môi trường. Không đưa token thật vào file cấu hình được commit.

### 12.3. Viết collator factory

Ví dụ phần cốt lõi:

```ts
import { type LoggerService } from '@backstage/backend-plugin-api';
import { type Config } from '@backstage/config';
import {
  type DocumentCollatorFactory,
  type IndexableDocument,
} from '@backstage/plugin-search-common';
import { Readable } from 'node:stream';

type Runbook = {
  id: string;
  title: string;
  summary: string;
  body: string;
  owner: string;
};

export class PlatformRunbooksCollatorFactory
  implements DocumentCollatorFactory
{
  public readonly type = 'platform-runbooks';

  private constructor(
    private readonly baseUrl: string,
    private readonly logger: LoggerService,
  ) {}

  static fromConfig(
    config: Config,
    options: { logger: LoggerService },
  ) {
    return new PlatformRunbooksCollatorFactory(
      config.getString('platformRunbooks.baseUrl'),
      options.logger,
    );
  }

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    this.logger.info('Indexing platform runbooks');

    const response = await fetch(this.baseUrl + '/runbooks');
    if (!response.ok) {
      throw new Error('Unable to fetch platform runbooks');
    }

    const runbooks = (await response.json()) as Runbook[];

    for (const runbook of runbooks) {
      yield {
        title: runbook.title,
        text: runbook.summary + ' ' + runbook.body,
        location: '/runbooks/' + runbook.id,
        owner: runbook.owner,
      };
    }
  }
}
```

Trong production, cần thêm timeout, xác thực với API, phân trang, xử lý lỗi và loại bỏ dữ liệu nhạy cảm. Nếu API trả về nhiều runbook, hãy dùng async generator và cursor để tránh tải toàn bộ nội dung cùng lúc.

### 12.4. Đăng ký collator trong backend module

Backend module nối factory vào Search index registry:

```ts
import {
  coreServices,
  createBackendModule,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';
import { searchIndexRegistryExtensionPoint } from '@backstage/plugin-search-backend-node/alpha';
import { PlatformRunbooksCollatorFactory } from './collator/PlatformRunbooksCollatorFactory';

const DEFAULT_SCHEDULE = {
  frequency: { minutes: 10 },
  timeout: { minutes: 15 },
  initialDelay: { seconds: 3 },
};

export const searchModulePlatformRunbooks = createBackendModule({
  pluginId: 'search',
  moduleId: 'platform-runbooks-collator',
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
          .getOptionalConfig('search.collators.platformRunbooks')
          ?.getOptionalConfig('schedule');

        const schedule = scheduleConfig
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(
              scheduleConfig,
            )
          : DEFAULT_SCHEDULE;

        indexRegistry.addCollator({
          schedule: scheduler.createScheduledTaskRunner(schedule),
          factory: PlatformRunbooksCollatorFactory.fromConfig(config, {
            logger,
          }),
        });
      },
    });
  },
});
```

Ví dụ dùng extension point theo cách được tài liệu custom collator hiện hành minh họa. Đường dẫn export có thể thay đổi theo phiên bản package; nếu TypeScript không tìm thấy export, kiểm tra đúng release của `@backstage/plugin-search-backend-node`.

### 12.5. Kiểm thử collator

Backstage cung cấp `TestPipeline` từ `@backstage/plugin-search-backend-node` để kiểm tra output stream:

```ts
const collator = await factory.getCollator();
const { error, documents } = await TestPipeline.fromCollator(
  collator,
).execute();

expect(error).toBeUndefined();
expect(documents).toHaveLength(1);
expect(documents[0]).toMatchObject({
  title: 'Deploy Orders API',
  location: '/runbooks/orders-api',
});
```

Test nên xác minh title, text, location, type và các metadata bổ sung. Đồng thời kiểm tra trường hợp API timeout, response lỗi, dữ liệu rỗng, bản ghi thiếu ID và phân trang.

## 13. Tùy chỉnh result item cho runbook

Custom collator có thể dùng default result item. Nếu muốn trình bày runbook với owner và tag, tạo frontend module và đăng ký result item theo type.

Ví dụ component hiển thị cơ bản:

```tsx
import { Link } from '@backstage/core-components';
import ListItemText from '@material-ui/core/ListItemText';
import { type SearchDocument } from '@backstage/plugin-search-common';

type Props = {
  result?: SearchDocument;
};

export function RunbookSearchResultListItem({ result }: Props) {
  if (!result) {
    return null;
  }

  return (
    <ListItemText
      primary={
        <Link to={result.location}>
          {result.title}
        </Link>
      }
      secondary={result.text}
    />
  );
}
```

Result item nên chỉ hiển thị metadata thực sự hữu ích cho người đọc. Không đưa thông tin nội bộ hoặc dữ liệu nhạy cảm vào snippet chỉ để làm kết quả phong phú hơn.

### 13.1. Đăng ký result item trong frontend module

Với New Frontend System, có thể tạo frontend module để đăng ký Search result list item:

```ts
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { SearchResultListItemBlueprint } from '@backstage/plugin-search-react/alpha';

const platformRunbooksResultItem = SearchResultListItemBlueprint.make({
  name: 'platform-runbooks',
  params: {
    predicate: result => result.type === 'platform-runbooks',
    component: () =>
      import('./components/RunbookSearchResultListItem').then(
        module => module.RunbookSearchResultListItem,
      ),
  },
});

export const searchModulePlatformRunbooks = createFrontendModule({
  pluginId: 'search',
  extensions: [platformRunbooksResultItem],
});
```

Predicate chọn kết quả theo type của collator. Khi type khớp, Search dùng component tùy chỉnh; những document type khác tiếp tục dùng result item tương ứng của plugin hoặc default item.

## 14. Bảo mật và quản trị dữ liệu tìm kiếm

Search index là một bản biểu diễn nội dung từ nhiều nguồn. Trước khi index dữ liệu nội bộ, cần xác định ai có quyền xem nội dung đó và liệu chính sách truy cập của nguồn có được áp dụng ở luồng Search hay không.

Các nguyên tắc cần thực hiện:

- Không index token, password, private key, cookie hoặc credential.
- Không đưa nội dung restricted vào một index dùng chung nếu query/result layer không có cơ chế lọc quyền tương ứng.
- Custom collator phải xác minh nguồn và chỉ đọc các bản ghi mà service account được phép truy cập.
- Không tin URL hoặc filter do người dùng gửi nếu chúng được dùng để truy cập nguồn bên ngoài.
- Giới hạn host, timeout, số lượng bản ghi và kích thước document.
- Chỉ ghi log số lượng document, thời gian và trạng thái; không log toàn bộ nội dung nhạy cảm.
- Khi nguồn xóa hoặc thu hồi nội dung, bảo đảm lần rebuild tiếp theo loại bỏ document cũ khỏi index.

Không nên giả định rằng quyền đọc ở Git host, wiki hoặc knowledge base tự động được chuyển thành quyền trên Search result. Hãy thiết kế và kiểm thử luồng authorization rõ ràng trước khi index nội dung có phân quyền.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy mục Search trong portal | Frontend plugin chưa được cài hoặc feature discovery chưa nhận diện. | Kiểm tra package frontend, app configuration và route. |
| Trang Search mở nhưng không có kết quả | Search backend, engine hoặc collator chưa được đăng ký. | Kiểm tra backend modules và log khởi động. |
| Catalog entity không xuất hiện trong Search | Catalog collator chưa chạy, bị filter hoặc index thất bại. | Kiểm tra module Catalog collator, schedule và filter. |
| TechDocs không xuất hiện | Entity thiếu techdocs-ref hoặc TechDocs chưa được publish. | Kiểm tra annotation, build/publish và TechDocs collator. |
| Custom source không được index | Module chưa đăng ký với searchIndexRegistryExtensionPoint. | Kiểm tra backend module, pluginId, moduleId và startup log. |
| Collator chạy nhưng không có document | API nguồn trả rỗng hoặc mapping không đúng. | Kiểm tra response, pagination và logic yield. |
| Document có nhưng kết quả mở 404 | location sai hoặc route nguồn đã thay đổi. | Xác minh location trực tiếp và cập nhật mapping. |
| Custom result item không được dùng | Predicate không khớp result.type. | Đồng bộ type của collator và predicate. |
| Nội dung mới chưa xuất hiện ngay | Collator chưa tới chu kỳ chạy tiếp theo. | Kiểm tra schedule, lần chạy gần nhất và thời gian rebuild. |
| Indexing timeout | Dataset lớn, API chậm hoặc timeout quá thấp. | Phân trang, tối ưu truy vấn nguồn và điều chỉnh timeout hợp lý. |
| Memory tăng cao khi indexing | Collator tải toàn bộ dữ liệu vào bộ nhớ. | Dùng async generator và cursor-based pagination. |
| PostgreSQL Search không hoạt động | PostgreSQL chưa cấu hình hoặc phiên bản thấp hơn yêu cầu. | Kiểm tra database connection và PostgreSQL 12 trở lên. |
| Elasticsearch bulk trả 429 | Batch size vượt khả năng thread pool hoặc cluster quá tải. | Giảm batchSize, kiểm tra tài nguyên và lịch indexing. |
| Kết quả khác nhau giữa các backend instance | Dùng Lunr in-memory trên nhiều node. | Dùng engine lưu trữ dùng chung và scheduler được điều phối phù hợp. |
| Document cũ vẫn còn trong kết quả | Lần rebuild gần nhất thất bại hoặc nguồn chưa được collate lại. | Kiểm tra lịch chạy, lỗi collator và index alias hiện tại. |
| Kết quả chứa nội dung người dùng không được phép xem | Collator index nội dung restricted mà không có authorization tương ứng. | Sửa phạm vi collator và cơ chế lọc quyền trước khi tiếp tục index. |

## 16. Bài thực hành: đưa runbook vào Search

### Đề bài

DEVOPS_BACKSTAGE có API nội bộ lưu các runbook vận hành. Hãy đưa nội dung này vào Backstage Search để lập trình viên có thể tìm hướng dẫn triển khai, xử lý lỗi và khôi phục service.

### Bước 1. Xác định document

Mỗi runbook tạo thành một document. Xác định:

- Title: tên runbook.
- Text: summary và phần nội dung cần tìm.
- Location: đường dẫn mở runbook trong portal.
- Metadata bổ sung: owner, system, tags.

### Bước 2. Tạo collator

- Sinh search collator backend module.
- Đọc danh sách runbook từ API nội bộ.
- Chuyển từng bản ghi thành IndexableDocument.
- Dùng type platform-runbooks.
- Phân trang nếu API trả về nhiều bản ghi.

### Bước 3. Đăng ký và lập lịch

- Add backend module vào backend entry point.
- Đăng ký factory qua searchIndexRegistryExtensionPoint.
- Cấu hình schedule phù hợp với tốc độ cập nhật runbook.

### Bước 4. Kiểm thử

- Dùng TestPipeline kiểm tra output.
- Xác minh document có title, text và location hợp lệ.
- Kiểm tra API lỗi và dữ liệu thiếu trường.
- Kiểm tra log không chứa thông tin nhạy cảm.

### Bước 5. Hiển thị kết quả

- Mở trang /search.
- Tìm một thuật ngữ có trong runbook.
- Xác nhận kết quả có đúng title và snippet.
- Mở kết quả để xác minh location.
- Nếu cần, tạo custom result item có predicate theo platform-runbooks.

### Tiêu chí hoàn thành

- [ ] Phân biệt document, collator, indexer và index.
- [ ] Mỗi runbook được ánh xạ thành một document phù hợp.
- [ ] Document có title, text và location hợp lệ.
- [ ] Collator factory có type ổn định.
- [ ] Backend module đăng ký collator và schedule.
- [ ] TestPipeline xác nhận stream tạo đúng document.
- [ ] Search result mở đúng runbook.
- [ ] Không index credential hoặc nội dung restricted không có authorization phù hợp.

### Câu hỏi tự kiểm tra

**1. Document là gì trong Backstage Search?**

Là biểu diễn chuẩn hóa của một mục nội dung có thể tìm kiếm, tối thiểu có title, text và location.

**2. Collator khác indexer như thế nào?**

Collator đọc nguồn và tạo document. Indexer nhận document đã xử lý và ghi chúng vào search engine.

**3. Index có vai trò gì?**

Index là tập hợp document được tổ chức để engine truy vấn nhanh, thường được nhóm theo document type.

**4. Decorator nằm ở đâu trong luồng indexing?**

Decorator nằm giữa collator và indexer, có thể thêm, sửa, loại bỏ hoặc lọc metadata/document.

**5. Vì sao cần query translator?**

Để chuyển truy vấn trừu tượng của Backstage thành truy vấn phù hợp với cú pháp và khả năng của engine cụ thể.

**6. Vì sao kết quả mới có thể xuất hiện trễ?**

Vì Search chủ yếu rebuild index theo lịch. Nội dung mới chỉ được phản ánh sau lần collator/indexing tiếp theo hoàn tất.

**7. Điều gì xảy ra nếu result type không khớp predicate?**

Custom result item không được chọn; kết quả có thể dùng default list item.

**8. Lunr có phù hợp cho production không?**

Tài liệu Backstage khuyến nghị dùng Lunr cho phát triển local và không khuyến nghị cho production. Nên chọn PostgreSQL hoặc Elasticsearch/OpenSearch tùy quy mô và yêu cầu vận hành.

## Tài liệu tham khảo

- [Backstage — Search Overview](https://backstage.io/docs/features/search/): phạm vi và khả năng của Search trong Backstage.
- [Backstage — Search Concepts](https://backstage.io/docs/features/search/concepts/): Search Engine, Query Translator, Document, Index, Collator, Decorator, Scheduler và Search Context.
- [Backstage — Search Architecture](https://backstage.io/docs/features/search/architecture/): kiến trúc tổng thể và định hướng scheduled bulk indexing.
- [Backstage — Getting Started with Search](https://backstage.io/docs/features/search/getting-started/): cài frontend/backend, Search page, modules và cấu hình.
- [Backstage — Search Engines](https://backstage.io/docs/features/search/search-engines/): Lunr, PostgreSQL, Elasticsearch và OpenSearch.
- [Backstage — Collators](https://backstage.io/docs/features/search/collators/): Catalog/TechDocs collators, schedule và filter.
- [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/): tạo backend module, document stream, pagination, TestPipeline và custom result item.

## Kết luận

Backstage Search biến nội dung từ nhiều plugin thành các document có cấu trúc để có thể lập chỉ mục và truy vấn thống nhất. Collator thu thập nguồn và tạo document; decorator làm giàu dữ liệu; indexer ghi document vào index của search engine; query translator chuyển truy vấn chung sang engine cụ thể; frontend trình bày kết quả theo document type. Khi DEVOPS_BACKSTAGE hiểu rõ vai trò từng thành phần, nhóm nền tảng có thể tích hợp Catalog, TechDocs và runbook nội bộ vào cùng một trải nghiệm tìm kiếm, đồng thời kiểm soát lịch cập nhật, chất lượng kết quả và quyền truy cập dữ liệu.
