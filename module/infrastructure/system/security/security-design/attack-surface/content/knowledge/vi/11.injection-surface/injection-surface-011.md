# Search query injection: kiểm kê và bảo vệ bề mặt truy vấn tìm kiếm

**Search query injection** xảy ra khi dữ liệu do người dùng kiểm soát làm thay đổi cấu trúc hoặc ngữ nghĩa của truy vấn mà hệ thống gửi đến công cụ tìm kiếm. Truy vấn có thể được xử lý bởi SQL full-text search, Lucene, Elasticsearch, OpenSearch, Solr, MongoDB hoặc một bộ phân tích truy vấn riêng. Nếu ứng dụng ghép chuỗi đầu vào vào cú pháp truy vấn, người dùng có thể tác động đến toán tử, trường tìm kiếm, bộ lọc, phạm vi hoặc mức độ phức tạp của truy vấn ngoài ý định của ứng dụng.

Khác với việc một từ khóa thông thường trả về nhiều kết quả, search query injection xảy ra ở ranh giới giữa **dữ liệu tìm kiếm** và **ngôn ngữ truy vấn**. Tác động không chỉ là truy cập trái phép. Truy vấn bị thay đổi có thể bỏ qua bộ lọc tenant, tìm kiếm trường không được phép, làm lộ tài liệu, thay đổi thứ tự hoặc phạm vi kết quả, tiêu tốn tài nguyên, gây lỗi parser hoặc làm sai lệch kết quả nghiệp vụ.

Trong quản lý bề mặt tấn công, **search query injection surface** là tập hợp các điểm nhận truy vấn, chuyển đổi cú pháp, xây dựng query DSL, gọi search backend và trả kết quả. Inventory cần ghi nhận nguồn đầu vào, parser, API tìm kiếm, trường và toán tử được phép, bộ lọc quyền, giới hạn tài nguyên, dữ liệu trả về, log và owner. Phải theo dõi toàn bộ đường đi từ ô tìm kiếm hoặc API đến backend, bởi một hệ thống có thể có nhiều parser và nhiều lớp chuyển đổi.

## 1. Search query injection là gì?

Một chức năng tìm kiếm thường nhận từ khóa, bộ lọc, thứ tự sắp xếp và phân trang. Ứng dụng chuyển những giá trị này thành truy vấn cho backend. Nếu người dùng chỉ được cung cấp một từ khóa, ứng dụng nên coi nó là dữ liệu và đặt nó vào cấu trúc truy vấn đã định nghĩa. Rủi ro xuất hiện khi chuỗi đầu vào được nối vào một biểu thức tìm kiếm có cú pháp riêng và parser diễn giải các ký tự hoặc từ khóa do người dùng cung cấp thành toán tử.

Ví dụ, ứng dụng muốn tìm cụm từ trong trường `title`. Thiết kế an toàn là tạo một truy vấn có cấu trúc, trong đó trường `title` được cố định bởi server và giá trị tìm kiếm được truyền như một tham số. Thiết kế rủi ro là tạo một chuỗi query language bằng cách nối tên trường, toán tử và đầu vào người dùng rồi gửi cho parser. Trong trường hợp thứ hai, đầu vào có thể thay đổi cấu trúc query.

### 1.1. Những dạng truy vấn thường gặp

| Loại truy vấn | Ví dụ sử dụng | Ranh giới cần bảo vệ |
|---|---|---|
| Full-text search | Tìm bài viết, sản phẩm, tài liệu | Từ khóa không được trở thành cú pháp ngoài ý muốn |
| Fielded search | Tìm theo `title`, `author`, `status` | Người dùng chỉ được chọn trường đã cho phép |
| Boolean query | Kết hợp nhiều điều kiện AND/OR/NOT | Toán tử và độ sâu biểu thức phải được giới hạn |
| Filter query | Lọc theo tenant, trạng thái, loại dữ liệu | Bộ lọc bảo mật phải do server kiểm soát |
| Range query | Lọc theo ngày, giá hoặc số lượng | Kiểu, biên và miền giá trị phải được xác thực |
| Wildcard/fuzzy/regex | Tìm gần đúng hoặc theo mẫu | Tránh truy vấn tốn tài nguyên và phạm vi quá rộng |
| Facet/aggregation | Đếm theo nhóm, thống kê kết quả | Giới hạn trường, kích thước và dữ liệu tổng hợp |
| Sort/highlight | Sắp xếp hoặc tô sáng kết quả | Trường và tùy chọn phải nằm trong allowlist |

### 1.2. Search query injection khác SQL injection như thế nào?

SQL injection xảy ra khi đầu vào thay đổi cấu trúc câu lệnh SQL. Search query injection có thể xảy ra ở một parser khác, chẳng hạn cú pháp Lucene hoặc ngôn ngữ truy vấn full-text của cơ sở dữ liệu. Hai lỗi có thể xuất hiện cùng lúc nếu ứng dụng xây dựng câu SQL động để gọi hàm tìm kiếm.

Parameterized SQL ngăn dữ liệu người dùng thay đổi cấu trúc câu lệnh SQL, nhưng không tự động biến chuỗi đầu vào thành văn bản thuần nếu giá trị đó tiếp tục được chuyển cho một full-text query parser. Ví dụ, tham số SQL an toàn vẫn có thể được diễn giải như cú pháp bởi hàm `to_tsquery` nếu ứng dụng cố ý truyền ngôn ngữ truy vấn. Cần bảo vệ cả ranh giới SQL lẫn ranh giới của search parser.

### 1.3. Phân biệt query injection với tìm kiếm nâng cao có chủ đích

Một sản phẩm có thể chủ động hỗ trợ cú pháp nâng cao như tìm theo trường, dấu ngoặc kép, toán tử hoặc biểu thức lọc. Đây không tự động là lỗ hổng. Rủi ro phát sinh khi ngôn ngữ được hỗ trợ không được giới hạn, không có kiểm tra quyền hoặc người dùng có thể tác động đến những trường và chức năng ngoài phạm vi được thiết kế.

Nếu cung cấp advanced search, cần công bố ngữ pháp, trường, toán tử, độ sâu và giới hạn rõ ràng. Parser nên tạo một biểu diễn trung gian có cấu trúc, sau đó server kiểm tra quyền và chuyển đổi sang backend query. Không nên chuyển nguyên văn chuỗi do người dùng nhập vào backend với quyền rộng.

## 2. Vì sao cần kiểm kê bề mặt tìm kiếm?

Tìm kiếm thường được dùng trên website công khai, cổng khách hàng, hệ thống nội bộ, kho tài liệu, CRM, log platform và dashboard vận hành. Một chức năng tìm kiếm có thể kết nối đến nhiều index hoặc database, mỗi nơi có schema và quyền truy cập khác nhau.

Kiểm kê giúp tổ chức:

- Nhận diện tất cả giao diện tìm kiếm trên web, API, ứng dụng nội bộ và tích hợp.
- Xác định parser hoặc query language được sử dụng ở từng lớp.
- Phân biệt từ khóa tự do với advanced query có cú pháp.
- Giới hạn trường, toán tử, sort, aggregation và tính năng tốn tài nguyên.
- Bảo đảm tenant, owner, classification và quyền truy cập được áp dụng phía server.
- Phát hiện truy vấn có thể mở rộng phạm vi tìm kiếm hoặc bỏ qua bộ lọc bắt buộc.
- Giảm nguy cơ lộ tài liệu, metadata, kết quả tổng hợp và thông tin nội bộ.
- Theo dõi truy vấn bất thường, lỗi parser và thay đổi cấu hình backend.

Search backend có thể chứa dữ liệu được sao chép từ nhiều nguồn. Một tài liệu có thể bị xóa hoặc đổi quyền ở hệ thống gốc nhưng vẫn tồn tại trong index một khoảng thời gian. Do đó, đánh giá không chỉ xem query syntax mà còn cần xem đồng bộ quyền, freshness và cách kết quả được kiểm tra trước khi trả về.

## 3. Các điểm vào và nguồn phát hiện

Không chỉ kiểm kê ô tìm kiếm trên website. Mọi API hoặc tác vụ có thể chuyển dữ liệu thành truy vấn đều nằm trong phạm vi.

| Điểm vào | Ví dụ | Điều cần xác định |
|---|---|---|
| Web search box | Tìm sản phẩm, bài viết hoặc FAQ | Từ khóa, autocomplete, filter và sort |
| Advanced search UI | Người dùng chọn trường và toán tử | Ngữ pháp được hỗ trợ và allowlist |
| Search API | `GET /search` hoặc `POST /query` | Schema request, auth, tenant và query builder |
| GraphQL filter | `where`, `filter`, `orderBy` | Độ sâu, trường và toán tử có thể chọn |
| Admin console | Tìm người dùng, log hoặc cấu hình | Quyền đặc quyền và dữ liệu nhạy cảm |
| Document portal | Tìm hợp đồng, hồ sơ hoặc tài liệu | ACL, phân loại và quyền theo tài liệu |
| Log/observability | Tìm log, trace hoặc event | Quyền xem log và truy vấn regex/aggregation |
| Database full-text | PostgreSQL, MySQL hoặc SQL Server | SQL parameterization và query parser riêng |
| Search cluster | Elasticsearch, OpenSearch, Solr, Lucene | Query DSL, query string parser và index permission |
| Background job | Tìm dữ liệu để đối soát hoặc xử lý batch | Nguồn truy vấn, service identity và giới hạn |
| Third-party integration | CRM, SaaS hoặc search provider | Credential, scope và dữ liệu gửi ra ngoài |

### 3.1. Nguồn nội bộ

Thu thập từ API specification, repository, query builder, schema, search client, database function, index mapping, API gateway, service mesh, IAM và cấu hình backend. Rà soát cả nơi nhận request lẫn nơi tạo query cuối cùng. Một endpoint có thể gọi một service trung gian rồi service đó mới tạo truy vấn backend.

### 3.2. Quan sát runtime

Access log, application log, tracing, query metrics và audit log có thể chỉ ra endpoint, backend, thời gian xử lý, lỗi parser và loại truy vấn. Dữ liệu log cần được làm sạch; không ghi nguyên văn truy vấn nếu có thể chứa thông tin cá nhân, bí mật hoặc dữ liệu nhạy cảm.

Không có truy vấn trong log không chứng minh tính năng không tồn tại. Chức năng có thể ít được dùng, chỉ xuất hiện trong tác vụ định kỳ hoặc được gọi từ một service khác. Đối chiếu với code, cấu hình và owner.

## 4. Các parser và query language cần nhận diện

Mỗi backend có quy tắc cú pháp riêng. Không dùng một hàm escape chung cho mọi loại truy vấn.

| Công nghệ | Cơ chế tìm kiếm | Rủi ro cần xem xét |
|---|---|---|
| Elasticsearch/OpenSearch | Query DSL dạng JSON và query string parser | Ghép chuỗi query, cho phép field/operator không cần thiết, wildcard hoặc regex quá rộng |
| Apache Solr/Lucene | Lucene query syntax, eDisMax và parser khác | Ký tự đặc biệt, fielded query, local parameters và parser options |
| PostgreSQL | Full-text search với `tsquery`/`tsvector` | Khác biệt giữa chuỗi ngôn ngữ truy vấn và văn bản tìm kiếm thông thường |
| MySQL/SQL Server | Full-text search functions/operators | Ghép SQL động, cú pháp full-text và giới hạn parser |
| MongoDB | Text search hoặc filter document | Xây dựng filter object từ input và quyền truy cập collection |
| GraphQL | Filter/sort arguments được chuyển thành query backend | Field exposure, query depth, resolver authorization và chi phí truy vấn |
| Search service riêng | Ngữ pháp hoặc DSL do ứng dụng định nghĩa | Parser tùy chỉnh, xử lý token, precedence và giới hạn biểu thức |

### 4.1. Lucene query syntax

Lucene query parser có thể hỗ trợ các thành phần như field, cụm từ, Boolean operator, range, wildcard, fuzzy và regex tùy parser/configuration. Nếu ứng dụng muốn người dùng tìm một chuỗi văn bản đơn giản nhưng gửi trực tiếp chuỗi đó vào query-string parser, các ký tự cú pháp có thể làm thay đổi ý nghĩa tìm kiếm.

Biện pháp phù hợp phụ thuộc mục đích:

- Với tìm kiếm từ khóa thông thường, dùng API dạng term/match hoặc cấu trúc query không diễn giải chuỗi thành ngôn ngữ nâng cao.
- Nếu buộc phải dùng query-string parser, escape theo đúng parser và phiên bản, giới hạn trường, toán tử và tính năng được phép.
- Không cho phép người dùng tự chọn field nội bộ hoặc trường chứa dữ liệu nhạy cảm.
- Giới hạn wildcard, fuzzy, regex, range và độ phức tạp biểu thức.

Không tự viết hàm escape bằng cách thay thế một vài ký tự theo phỏng đoán. Cần dùng thư viện hoặc API chính thức phù hợp với parser và kiểm thử các trường hợp mã hóa, Unicode và ký tự đặc biệt.

### 4.2. Elasticsearch và OpenSearch

Query DSL dạng JSON cho phép server xây dựng cấu trúc `match`, `term`, `bool`, `filter` hoặc các truy vấn khác. Nên dùng client library hoặc builder API để tạo đối tượng truy vấn, không nối chuỗi JSON hoặc query DSL bằng dữ liệu người dùng.

Query-string parser là một tính năng khác, có thể diễn giải cú pháp trường, toán tử và ký tự đặc biệt. Nếu sản phẩm không cần advanced search, ưu tiên query DSL có cấu trúc. Nếu có advanced search, cần giới hạn field, parser options, wildcard/regex, số clause, thời gian và kết quả.

### 4.3. SQL full-text search

Parameterized SQL bảo vệ cấu trúc SQL, nhưng hàm full-text có thể nhận một ngôn ngữ truy vấn riêng. Ví dụ PostgreSQL phân biệt `to_tsquery` với các hàm chuyển văn bản thông thường như `plainto_tsquery` hoặc `websearch_to_tsquery`. Chọn hàm theo mục đích sản phẩm và không đưa chuỗi không tin cậy vào query language khi người dùng chỉ cần tìm văn bản.

Nếu cần xây dựng câu SQL động cho tên cột, thứ tự sắp xếp hoặc tên bảng, parameter binding thường không áp dụng trực tiếp cho identifier. Dùng allowlist cố định cho identifier và parameterize giá trị. Không để người dùng truyền trực tiếp đoạn SQL hoặc fragment full-text vào query nếu chưa có parser và chính sách riêng.

## 5. Ranh giới giữa input, parser và backend query

Để xác định rủi ro, hãy theo dõi dữ liệu qua từng bước:

```mermaid
flowchart LR
    USER[Người dùng / client] --> INPUT[Search API hoặc UI]
    INPUT --> VALIDATE[Validate schema và quyền]
    VALIDATE --> PARSER[Parser hoặc query builder]
    POLICY[Policy: tenant, ACL, field allowlist] --> BUILDER[Query builder phía server]
    PARSER --> BUILDER
    BUILDER --> BACKEND[Search engine / database]
    BACKEND --> RESULTS[Kết quả tìm kiếm]
    RESULTS --> FILTER[Kiểm tra quyền và data minimization]
    FILTER --> RESPONSE[Response API]
    BACKEND --> OBS[Metrics / audit / trace]
```

Luồng an toàn nên tách rõ:

1. **Raw input:** dữ liệu người dùng gửi, chưa được tin cậy.
2. **Validated search intent:** từ khóa, bộ lọc, sort và phân trang đã được xác thực theo schema.
3. **Authorized query model:** biểu diễn truy vấn có cấu trúc, đã gắn bộ lọc quyền và giới hạn.
4. **Backend query:** cấu trúc được tạo bởi server/client library, không phải chuỗi tùy ý từ người dùng.
5. **Authorized result:** kết quả được kiểm tra quyền và trường được phép trước khi trả về.

Không để input của người dùng ghi đè bộ lọc tenant, owner, visibility hoặc classification. Bộ lọc bảo mật phải được tạo từ danh tính đã xác thực và policy phía server, không lấy từ query parameter mà client có thể sửa.

## 6. Xây dựng truy vấn an toàn

### 6.1. Ưu tiên query builder và API có cấu trúc

Với tìm kiếm thông thường, dùng API nhận giá trị riêng cho từ khóa và cấu trúc query. Ví dụ minh họa Elasticsearch Query DSL:

```json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "quarterly planning"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-from-authenticated-context"
          }
        },
        {
          "term": {
            "visibility": "published"
          }
        }
      ]
    }
  },
  "size": 20
}
```

Trong ứng dụng thật, `tenant_id` phải được lấy từ context danh tính đã xác thực và policy phía server, không nhận từ giá trị client tự khai báo. Tên trường, số kết quả và cấu trúc filter cần do server kiểm soát. Ví dụ JSON trên minh họa cấu trúc, không phải chuỗi cần nối thủ công.

### 6.2. Tách dữ liệu khỏi cú pháp

- Dùng parameter binding cho giá trị SQL.
- Dùng client library hoặc query builder cho Query DSL.
- Với từ khóa tự do, chọn API phân tích văn bản thay vì parser ngôn ngữ truy vấn.
- Với advanced search, parse thành AST hoặc biểu diễn trung gian có cấu trúc.
- Chuyển AST sang backend query sau khi kiểm tra trường, toán tử và quyền.
- Không cho người dùng cung cấp JSON DSL tùy ý nếu backend có quyền truy cập rộng.

Parameterization chỉ bảo vệ ranh giới mà nó được thiết kế cho. Một giá trị đã được parameterize trong SQL vẫn có thể bị diễn giải bởi full-text parser ở bước sau. Từng parser cần có cách xử lý riêng.

### 6.3. Allowlist trường và toán tử

Nếu người dùng được chọn trường tìm kiếm hoặc sort, ánh xạ tên hiển thị sang identifier cố định phía server. Ví dụ `date` có thể ánh xạ đến `created_at`, còn `name` ánh xạ đến `display_name`. Không chấp nhận tên trường backend tùy ý.

Tương tự, giới hạn toán tử theo từng kiểu dữ liệu. Trường ngày có thể cho phép range; trường văn bản có thể cho phép match; trường nhạy cảm có thể không được tìm kiếm hoặc chỉ được tìm qua một chức năng chuyên biệt. Không cho phép wildcard hoặc regex trên mọi trường theo mặc định.

### 6.4. Advanced search cần ngữ pháp giới hạn

Nếu sản phẩm hỗ trợ Boolean query hoặc fielded search, xây dựng grammar nhỏ, có giới hạn:

- Danh sách field và operator được phép.
- Độ sâu lồng nhau và số điều kiện tối đa.
- Số từ khóa, độ dài token và kích thước request.
- Quy tắc quote, escape, Unicode và ký tự điều khiển.
- Các tính năng bị cấm như truy vấn regex tùy ý hoặc wildcard đầu chuỗi nếu không cần.
- Thông báo lỗi parser không tiết lộ nội bộ.

Parser nên tạo AST rồi áp dụng authorization trên từng node. Không chỉ lọc chuỗi bằng regex để loại bỏ vài từ khóa; cách đó dễ bỏ sót biến thể cú pháp hoặc tạo khác biệt giữa parser ở gateway và backend.

## 7. Authorization và bảo vệ dữ liệu tìm kiếm

Một query hợp lệ về cú pháp vẫn có thể truy cập dữ liệu ngoài quyền. Search backend thường tập trung dữ liệu từ nhiều nguồn, nên bộ lọc quyền cần được áp dụng ở cấp tài liệu và tenant.

### 7.1. Tenant isolation

Tenant ID phải được xác định từ danh tính hoặc ngữ cảnh đã xác minh. Server thêm filter tenant vào query ở vị trí không thể bị ghi đè bởi input. Không tin `tenant_id`, `organization`, `owner` hoặc `visibility` do client gửi nếu các trường đó quyết định phạm vi truy cập.

Nếu dùng index riêng cho từng tenant, vẫn cần kiểm tra routing, index alias, credential và đường truy cập trực tiếp. Tách index không tự bảo đảm mọi API đều định tuyến đúng tenant.

### 7.2. Document-level và field-level authorization

Một người có thể được phép tìm một tài liệu nhưng không được xem mọi trường trong tài liệu đó. Cần xác định quyền theo tài liệu, nhóm, owner, classification và field. Nếu backend hỗ trợ document-level hoặc field-level security, cấu hình phải được kiểm tra cùng query service identity.

Không dựa vào việc giao diện ẩn một trường. Response mapper cần chỉ trả những trường được phép. Highlight, snippet, aggregation, facet và count cũng có thể tiết lộ nội dung hoặc sự tồn tại của dữ liệu bị hạn chế.

### 7.3. Kết quả và aggregation

Aggregation có thể làm lộ thông tin ngay cả khi không trả tài liệu gốc. Ví dụ, số lượng kết quả theo nhóm nhỏ hoặc facet có thể tiết lộ sự hiện diện của một nhóm người hoặc trạng thái nhạy cảm. Áp dụng policy cho aggregation, giới hạn kích thước bucket và cân nhắc ngưỡng tối thiểu khi dữ liệu có thể nhận dạng.

### 7.4. Quyền của search service identity

Credential mà ứng dụng dùng để gọi search backend thường có quyền đọc nhiều index. Cần cấp quyền tối thiểu theo index, alias và thao tác; tách credential theo dịch vụ hoặc miền tin cậy khi phù hợp. Nếu backend hỗ trợ document-level security, không bỏ qua nó chỉ vì ứng dụng có filter ở tầng API.

## 8. Giới hạn độ phức tạp và nguy cơ cạn kiệt tài nguyên

Một query có thể hợp lệ nhưng quá tốn kém. Wildcard rộng, regex phức tạp, fuzzy search, nhiều clause, aggregation lớn, sort trên trường không có index phù hợp hoặc phân trang quá sâu có thể làm tăng CPU, bộ nhớ và độ trễ.

Các giới hạn nên xem xét:

- Độ dài từ khóa và tổng kích thước request.
- Số điều kiện, số clause và độ sâu AST.
- Số field được tìm kiếm và số sort key.
- Wildcard, fuzzy, regex và range query.
- Số bucket aggregation, facet và kích thước response.
- Kích thước trang, giới hạn `from/size` hoặc cơ chế pagination phù hợp.
- Timeout, cancellation, concurrency và rate limit theo caller/tenant.
- Quota cho export hoặc truy vấn báo cáo nặng.

Không chỉ dựa vào timeout ở client. Backend, gateway và worker cần có giới hạn phù hợp để query không tiếp tục tiêu thụ tài nguyên sau khi client đã ngắt kết nối. Theo dõi query latency, rejected query, queue depth và resource utilization để điều chỉnh ngưỡng.

## 9. Error handling, logging và giám sát

Thông báo lỗi parser nên giúp client sửa request mà không tiết lộ schema nội bộ, index name, cluster topology, query backend đầy đủ hoặc stack trace. Dùng mã lỗi ổn định và request ID để liên kết với log nội bộ.

Log có thể ghi nhận:

- Endpoint, service, tenant đã xác minh và caller identity phù hợp.
- Backend/index alias và loại truy vấn ở mức cần thiết.
- Thời gian xử lý, số kết quả, số clause hoặc loại tính năng được dùng.
- Error category, status, timeout và request ID.
- Quyết định authorization và policy version.
- Dấu hiệu query bị từ chối do vượt giới hạn.

Không ghi token, secret hoặc toàn bộ query nếu query có thể chứa thông tin cá nhân, nội dung tìm kiếm nhạy cảm hoặc dữ liệu độc quyền. Nếu cần lưu query để điều tra, áp dụng masking, sampling, phân quyền và thời hạn lưu giữ.

Các tín hiệu cần theo dõi:

- Tỷ lệ query lỗi parser hoặc bị từ chối tăng bất thường.
- Caller liên tục thử field hoặc operator ngoài allowlist.
- Query latency, timeout và resource usage tăng đột biến.
- Một tenant tạo lượng truy vấn hoặc aggregation bất thường.
- Kết quả trả về có tài liệu ngoài tenant hoặc classification.
- Thay đổi index mapping, alias, analyzer hoặc query policy.
- Tài khoản dịch vụ tìm kiếm truy cập index ngoài phạm vi.

## 10. Ưu tiên phát hiện cần xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Nối input trực tiếp vào query string | Người dùng có thể thay đổi cú pháp và phạm vi truy vấn | Dùng query builder hoặc parser có allowlist |
| Cho phép gửi DSL/JSON tùy ý | Caller có thể chọn field, filter hoặc tính năng ngoài dự kiến | Chấp nhận schema tìm kiếm giới hạn và tạo query phía server |
| Bộ lọc tenant lấy từ client | Có thể tìm dữ liệu tenant khác | Lấy tenant từ identity context và áp dụng filter bất biến |
| SQL parameterized nhưng full-text parser nhận query language tùy ý | Có thể thay đổi semantics của tìm kiếm | Chọn API plain-text hoặc parser giới hạn riêng |
| Cho phép field và operator tùy ý | Lộ trường nhạy cảm hoặc truy vấn quá rộng | Field/operator allowlist theo role và kiểu dữ liệu |
| Wildcard/regex/fuzzy không giới hạn | Cạn kiệt tài nguyên hoặc làm chậm backend | Tắt hoặc giới hạn độ dài, độ sâu, timeout và quota |
| Aggregation/facet bỏ qua ACL | Tiết lộ số lượng hoặc metadata của dữ liệu hạn chế | Áp dụng policy trước aggregation và giới hạn bucket |
| Search service credential quá rộng | Lỗi ở một API có thể đọc nhiều index | Thu hẹp quyền index và tách credential |
| Error response tiết lộ query/index/stack trace | Hỗ trợ dò cấu trúc nội bộ | Chuẩn hóa lỗi và giữ chi tiết trong log bảo vệ |
| Index không cập nhật quyền kịp thời | Người dùng có thể thấy tài liệu đã bị thu hồi quyền | Đồng bộ ACL, kiểm tra quyền khi trả kết quả và theo dõi độ trễ |

Ưu tiên cao khi query có thể bỏ qua tenant/ACL, tìm trường nhạy cảm, truy cập index rộng hoặc gây tải lớn trên dịch vụ dùng chung. Một parser hỗ trợ cú pháp nâng cao không tự động là lỗ hổng nếu grammar, quyền và giới hạn được kiểm soát đúng.

## 11. Kiểm thử search query injection có phạm vi

Kiểm thử cần được giới hạn theo ứng dụng, endpoint, tenant, index, môi trường và quyền được phê duyệt. Bắt đầu bằng rà soát query builder, parser, schema và policy; sau đó mới kiểm tra runtime bằng dữ liệu giả lập.

Các bước xác minh phù hợp gồm:

1. Liệt kê mọi endpoint tìm kiếm và xác định backend/parser phía sau.
2. Rà soát nơi nối chuỗi, tạo SQL, tạo query DSL và chuyển query giữa các service.
3. Xác minh từ khóa tự do được truyền như dữ liệu, không trở thành cú pháp ngoài ý muốn.
4. Kiểm tra field, sort, filter và operator chỉ nhận giá trị trong allowlist.
5. Dùng hai tenant thử nghiệm để xác minh bộ lọc tenant không thể bị client thay đổi.
6. Kiểm tra quyền theo tài liệu, field, highlight, facet và aggregation.
7. Dùng truy vấn vô hại để xác minh giới hạn độ dài, số điều kiện, timeout và pagination.
8. Xác minh lỗi parser không trả stack trace, query backend hoặc index nội bộ.
9. Kiểm tra log và trace không lưu token hoặc nội dung nhạy cảm ngoài nhu cầu.
10. Đối chiếu kết quả backend với quyền ở nguồn dữ liệu và độ trễ đồng bộ ACL.

Với SQL full-text, kiểm tra cả parameter binding ở lớp SQL và cách hàm full-text diễn giải chuỗi. Với Lucene hoặc query-string parser, dùng test case vô hại cho ký tự đặc biệt và cú pháp không được hỗ trợ; không dùng truy vấn regex hoặc wildcard gây tải trên production. Không thử truy cập tenant khác bằng dữ liệu thật; dùng fixture và tài khoản thử nghiệm được phê duyệt.

## 12. Ví dụ bản ghi search query surface

Ví dụ dưới đây mô tả API tìm kiếm tài liệu trong một cổng khách hàng. Các giá trị chỉ nhằm minh họa cấu trúc inventory.

```yaml
search_query_surface:
  id: SEARCH-DOCS-001
  service: customer-document-search
  endpoint: POST /v1/documents/search
  environment: production
  backend:
    engine: opensearch
    index_alias: customer-documents-read
    query_mode: structured-query-dsl
  input:
    keyword: plain-text
    filters:
      - document_type
      - created_date_range
    sort:
      - created_at
    advanced_query_language: disabled
  authorization:
    tenant_source: authenticated-identity-context
    tenant_filter: server-enforced
    document_acl: enforced
    field_allowlist: enabled
    aggregation_acl: enforced
  limits:
    max_keyword_length: policy-defined
    max_page_size: 50
    max_filter_count: policy-defined
    request_timeout: policy-defined
    rate_limit: per-user-and-tenant
  response:
    fields: approved-document-metadata
    highlight: disabled-for-sensitive-fields
    parser_errors: normalized
  logging:
    raw_query: prohibited-by-default
    request_id: enabled
    sensitive_values: redacted
  ownership:
    owner_team: customer-platform
    security_contact: application-security
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: api-schema-query-builder-and-index-policy
    validation_status: owner-confirmed
```

Khi xác minh, cần kiểm tra keyword thực sự được truyền vào `match` hoặc API plain-text phù hợp, tenant filter được thêm từ identity context và không thể bị ghi đè, ACL được áp dụng trước khi trả kết quả, đồng thời aggregation không tiết lộ dữ liệu ngoài quyền. Các giá trị `policy-defined` phải được đối chiếu với cấu hình thực tế.

## 13. Vòng đời và theo dõi thay đổi

Search surface thay đổi khi thêm trường index, analyzer, filter, parser, advanced search hoặc backend mới. Những thay đổi này có thể ảnh hưởng cả khả năng tìm kiếm lẫn quyền truy cập.

Một vòng đời tham khảo:

1. **Đăng ký:** xác định endpoint, mục đích, backend, dữ liệu và owner.
2. **Thiết kế:** định nghĩa input schema, field/operator allowlist, ACL và giới hạn tài nguyên.
3. **Rà soát:** kiểm tra parser, query builder, tenant isolation và quyền service identity.
4. **Phê duyệt:** đánh giá thay đổi trường nhạy cảm, index alias, advanced query và aggregation.
5. **Triển khai:** version hóa schema, query policy và cấu hình backend.
6. **Vận hành:** theo dõi query latency, lỗi parser, quyền và hành vi caller.
7. **Đối soát:** so sánh ACL trong nguồn với index và kết quả tìm kiếm.
8. **Ngừng sử dụng:** gỡ endpoint, credential, alias và quyền không còn cần thiết.

Các thay đổi cần theo dõi gồm field mới được index, analyzer hoặc parser thay đổi, bật query-string/regex, mở rộng wildcard, thay đổi tenant filter, thêm aggregation, tăng page size, cấp quyền index mới hoặc đổi nguồn dữ liệu.

Chỉ số có thể theo dõi:

- Tỷ lệ endpoint search có owner, backend và parser được xác nhận.
- Tỷ lệ endpoint áp dụng tenant/document ACL phía server.
- Số trường nhạy cảm có thể tìm kiếm hoặc xuất hiện trong facet.
- Số query bị từ chối do field/operator ngoài allowlist.
- Số truy vấn vượt giới hạn và thời gian xử lý p95/p99.
- Độ trễ đồng bộ ACL từ hệ thống nguồn sang index.
- Số credential search có quyền vượt phạm vi index cần thiết.
- Thời gian xử lý thay đổi parser, schema hoặc query policy ngoài quy trình.

Chỉ số cần có phạm vi và mẫu số rõ ràng. Nếu chưa bao phủ search API nội bộ, tác vụ batch và truy vấn từ dashboard, tỷ lệ endpoint được rà soát không đại diện cho toàn bộ search surface.

## 14. Checklist kiểm kê search query injection surface

- [ ] Đã tìm search box, advanced search, API, GraphQL filter, batch job và integration.
- [ ] Mỗi điểm vào có backend, parser, owner và loại dữ liệu được xác định.
- [ ] Đã phân biệt plain-text search với query language có cú pháp.
- [ ] Dữ liệu đầu vào được tách khỏi cú pháp bằng query builder hoặc parameter binding phù hợp.
- [ ] SQL full-text parser được bảo vệ riêng với ranh giới SQL.
- [ ] Query DSL được tạo từ cấu trúc có kiểm soát, không nối chuỗi tùy ý.
- [ ] Field, operator, sort, filter và aggregation nằm trong allowlist.
- [ ] Tenant, document ACL và field-level policy được áp dụng phía server.
- [ ] Highlight, facet và aggregation không tiết lộ dữ liệu ngoài quyền.
- [ ] Wildcard, fuzzy, regex, query depth, page size và timeout được giới hạn.
- [ ] Search service identity có quyền tối thiểu trên index/alias cần thiết.
- [ ] Error response không tiết lộ query backend, index hoặc stack trace.
- [ ] Log không lưu token hoặc raw query nhạy cảm ngoài nhu cầu.
- [ ] ACL được đối soát giữa nguồn dữ liệu và search index.
- [ ] Kiểm thử dùng tenant, dữ liệu giả lập và giới hạn được phê duyệt.
- [ ] Thay đổi parser, mapping, index, quyền và query policy được rà soát định kỳ.

## Kết luận

Search query injection xuất hiện khi dữ liệu tìm kiếm làm thay đổi cấu trúc hoặc ngữ nghĩa của parser ở phía sau. Kiểm kê cần bao phủ mọi điểm vào, query language, backend, trường, toán tử, bộ lọc quyền và giới hạn tài nguyên. Dùng query builder hoặc API plain-text phù hợp, giới hạn advanced search bằng grammar và allowlist, áp dụng tenant/document ACL từ server và kiểm tra cả kết quả tổng hợp giúp giảm nguy cơ truy cập dữ liệu ngoài quyền. Khi theo dõi parser, index, ACL, credential và hành vi truy vấn theo vòng đời, tổ chức có thể duy trì chức năng tìm kiếm hữu ích mà vẫn kiểm soát được dữ liệu và tài nguyên mà nó có thể tiếp cận.
