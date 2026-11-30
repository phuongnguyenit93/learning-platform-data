# Segment bất biến và vòng đời tài liệu bên trong Lucene

**Chương:** Lucene và lưu trữ  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Bối cảnh học tập:** Elasticsearch lập chỉ mục và tìm kiếm document bằng các cấu trúc của Apache Lucene. Hiểu vòng đời segment giúp giải thích hành vi của mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search; đồng thời hỗ trợ tối ưu truy vấn, hoạch định shard, kiểm soát dung lượng, giám sát và tích hợp với ứng dụng Java/Spring Data Elasticsearch.

## 1. Mục tiêu của bài học

Một ứng dụng gửi `PUT /articles/_doc/42` thành công nhưng tìm kiếm ngay lập tức lại không thấy tài liệu. Vài phút sau, tài liệu được cập nhật nhiều lần và Elasticsearch cho biết có một lượng `docs.deleted` lớn mặc dù người dùng chưa xóa bản ghi nào. Sau một thời gian chạy, số lượng segment giảm, dung lượng đĩa thay đổi và thời gian truy vấn cũng khác trước.

Các hiện tượng này có chung một nguyên nhân kiến trúc: **Lucene tổ chức dữ liệu đã lập chỉ mục thành các segment gần như bất biến**, còn Elasticsearch điều phối quá trình ghi, làm dữ liệu có thể tìm kiếm, cập nhật/xóa và hợp nhất các segment.

Sau khi học, người học có thể:

1. Giải thích quan hệ giữa Elasticsearch index, shard, Lucene index và segment.
2. Mô tả nội dung cơ bản của một segment và lý do ghi mới không sửa trực tiếp inverted index cũ.
3. Phân biệt việc ghi thành công, đọc document theo ID và khả năng nhìn thấy document trong `_search`.
4. Giải thích cập nhật/xóa logic, đánh dấu document không còn hiệu lực, soft delete và giải phóng dung lượng khi merge.
5. Phân biệt `refresh`, `flush` và `merge`, cùng tác động của chúng đến search, độ bền và tài nguyên.
6. Quan sát vòng đời segment bằng các REST API mà không phụ thuộc vào số lượng segment cố định.
7. Liên hệ kiến trúc segment với độ trễ indexing, search, BM25, snapshot, cấu hình shard và các quyết định vận hành.

## 2. Segment là gì và “bất biến” nghĩa là gì?

Ở mức khái niệm, mỗi **Lucene segment** là một tập cấu trúc chỉ mục được tạo ra từ một nhóm document tại một thời điểm. Mỗi segment có từ điển thuật ngữ, danh sách posting, dữ liệu phục vụ đọc/sắp xếp/aggregation và các cấu trúc khác tùy field được lập chỉ mục.

Khi một segment đã được tạo, Lucene **không liên tục chỉnh lại posting list của segment cũ để chèn các token mới vào đúng vị trí**. Thay vào đó, dữ liệu mới được lập chỉ mục vào bộ đệm và các segment mới. Các segment có thể được **merge** thành segment lớn hơn.

“Bất biến” ở đây cần hiểu chính xác:

- **Phần lớn cấu trúc chỉ mục của segment được ghi theo kiểu write-once**: các posting, term dictionary và nhiều dữ liệu nền không bị viết lại tại chỗ mỗi lần có document mới.
- **Trạng thái document còn hiệu lực có thể thay đổi**: Lucene theo dõi tài liệu bị xóa hoặc thay thế thông qua metadata/bitset, ví dụ `live docs`; một số dữ liệu phụ trợ như cập nhật `doc values` có cơ chế riêng. Vì vậy không nên hiểu “mọi byte liên quan đến segment đều không bao giờ thay đổi”.
- **Segment mới thay thế tập segment cũ sau merge**: Lucene ghi các tệp segment mới rồi công bố tập segment được sử dụng; các tệp cũ chỉ có thể bị thu hồi khi không còn reader/snapshot hoặc cơ chế giữ tham chiếu nào cần đến.
- **Searcher nhìn một tập segment tại một thời điểm**: reader mở trước đó có thể tiếp tục nhìn một trạng thái cũ trong khi reader mới sau refresh nhìn dữ liệu đã cập nhật.

### Sự phân cấp cần nhớ

~~~mermaid
flowchart TD
    C["Elasticsearch cluster"] --> I["Elasticsearch index: articles"]
    I --> P["Primary shard 0"]
    I --> P2["Primary shard 1"]
    P --> L["Lucene index của shard"]
    L --> S1["Segment A"]
    L --> S2["Segment B"]
    L --> S3["Segment C"]
    P2 --> L2["Lucene index khác"]
    L2 --> S4["Segment D"]
    L2 --> S5["Segment E"]
~~~

Một Elasticsearch index có thể có nhiều primary shard; mỗi shard vận hành trên một Lucene index và một tập segment của nó. Replica shard có bản dữ liệu phục vụ khả năng sẵn sàng và truy vấn; tổ chức tệp/segment thực tế có thể khác nhau theo cơ chế replication và phiên bản. **Không đồng nhất “một Elasticsearch index = một Lucene segment”.**

| Đơn vị | Vai trò | Có thể có nhiều hơn một? |
|---|---|---|
| Elasticsearch index | Không gian tên và cấu hình/mapping của tập document | Một cluster có nhiều index |
| Primary shard | Phân vùng dữ liệu của index; tham gia ghi và tìm kiếm | Một index có thể có nhiều primary |
| Lucene index trong shard | Quản lý reader, writer và tập segment | Mỗi bản shard thường có một Lucene index |
| Segment | Tập tệp/cấu trúc chỉ mục tương đối bất biến | Một Lucene index thường chứa nhiều segment |
| Lucene document | Đơn vị lập chỉ mục nội bộ; một document Elasticsearch có thể sinh nhiều Lucene document với kiểu `nested` | Một segment có nhiều document |

## 3. Bên trong segment có những gì?

Một document JSON không được lưu và tìm kiếm như một chuỗi JSON duy nhất. Mapping quyết định field nào được index và phải dùng cấu trúc nào; analyzer xử lý các field toàn văn trước khi ghi vào Lucene.

Giả sử ứng dụng gửi:

~~~json
{
  "title": "Tối ưu tìm kiếm Elasticsearch",
  "category": "search",
  "published_at": "2026-10-10T08:00:00Z",
  "views": 120
}
~~~

Với `title` là `text`, `category` là `keyword`, `published_at` là `date` và `views` là số, các cấu trúc thường liên quan gồm:

| Cấu trúc Lucene | Phục vụ việc gì? | Ví dụ sử dụng trong Elasticsearch |
|---|---|---|
| Term dictionary | Danh sách thuật ngữ đã lập chỉ mục cho một field | Tìm term, tìm từ trong văn bản sau analyzer |
| Postings lists | Liên hệ term với document; có thể kèm tần suất và vị trí | `match`, `multi_match`, phrase query, BM25 |
| Norms | Thông tin phục vụ scoring, ví dụ độ dài field ở dạng mã hóa | BM25 và một số dạng similarity |
| Doc values | Biểu diễn theo cột của field, thích hợp cho truy xuất theo document | Sort, aggregation, script; thường bật mặc định với `keyword`, số, ngày |
| Stored fields | Dữ liệu field được lưu để trả về, không nhất thiết dùng cho tìm kiếm | Dữ liệu dùng tái tạo/đọc `_source` hoặc các field được lưu theo cấu hình |
| Points / BKD tree | Lập chỉ mục dữ liệu số, ngày, tọa độ thích hợp | `range`, truy vấn geo/numeric |
| Vector structures | Lưu trữ/tìm gần đúng trên vector tùy cấu hình và phiên bản | kNN, semantic search |
| Live-docs/deletion metadata | Theo dõi document nào còn được nhìn thấy như tài liệu hiện hành | Không trả document đã bị xóa/thay thế |

Không phải field nào cũng có mọi cấu trúc. Ví dụ `text` thường tạo postings; `keyword` thường kết hợp index phù hợp với truy vấn chính xác và `doc_values` cho aggregation/sort. Một số cấu hình mapping có thể tắt `index` hoặc `doc_values`, thay đổi tập thao tác thực hiện được.

### Ví dụ về inverted index

Giả sử analyzer đưa hai tiêu đề vào các token sau:

- Tài liệu A: `["toi", "uu", "tim", "kiem"]`
- Tài liệu B: `["tim", "kiem", "elasticsearch"]`

Một phần inverted index có thể hình dung:

| Term | Posting list minh họa |
|---|---|
| `toi` | A |
| `uu` | A |
| `tim` | A, B |
| `kiem` | A, B |
| `elasticsearch` | B |

Lucene thực tế quản lý các số ID nội bộ và có thể lưu thêm tần suất, position, offset. Danh sách trên chỉ minh họa ý tưởng. Với tiếng Việt, **tokenization phải được kiểm chứng bằng `_analyze`**; không giả định analyzer mặc định tạo chính xác các token đã minh họa.

### Lucene doc ID khác Elasticsearch `_id`

Lucene sử dụng **doc ID nội bộ theo từng segment/reader** để tham chiếu dữ liệu. Các doc ID này có thể thay đổi sau merge hoặc khi mở reader mới; chúng không phải khóa nghiệp vụ ổn định. Elasticsearch có `_id` để ứng dụng gọi API và có các trường metadata phục vụ điều phối cập nhật.

Vì vậy, khi đồng bộ dữ liệu từ MySQL/PostgreSQL bằng Java hoặc Spring Data Elasticsearch, hãy dùng **ID nghiệp vụ ổn định** làm `_id` hay khóa ánh xạ phù hợp; đừng lưu doc ID nội bộ của Lucene làm tham chiếu lâu dài.

## 4. Vòng đời một document mới: từ HTTP request tới search

Để hiểu hành vi near real-time, hãy tách **ghi nhận thao tác**, **độ bền dữ liệu** và **hiển thị với search**.

~~~mermaid
flowchart TD
    A["Index API / Bulk API"] --> B["Mapping và analyzer"]
    B --> C["IndexWriter / in-memory indexing buffer"]
    A --> T["Translog: phục vụ khôi phục thao tác"]
    C --> D["Tạo segment mới khi cần"]
    D --> R["Refresh: mở searcher/reader mới"]
    R --> Q["Query DSL thấy document mới"]
    D --> K["Lucene commit / Elasticsearch flush"]
    K --> F["Tập segment đã commit và translog được quản lý"]
    D --> M["Background merge"]
    M --> N["Segment lớn hơn, ít segment hơn"]
    N --> R
~~~

Đây là sơ đồ khái niệm. Thứ tự xử lý thực tế còn tùy shard engine, version, thread và thời điểm hoạt động. Đặc biệt, refresh có thể tạo điều kiện cho reader nhìn dữ liệu trong bộ đệm hoặc segment mới mà **không đòi hỏi đã có Lucene commit bền vững cùng thời điểm**.

### Bước 1 — Elasticsearch nhận thao tác ghi

Ví dụ:

~~~http
PUT /articles/_doc/article-42
{
  "title": "Giải thích immutable segment",
  "category": "search",
  "status": "published"
}
~~~

Elasticsearch định tuyến thao tác đến primary shard dựa trên `_id` và routing, kiểm tra mapping và tính hợp lệ, rồi thực hiện lập chỉ mục. Trong cấu hình vận hành thông dụng, translog giúp ghi lại thao tác để phục hồi sau sự cố và bảo vệ tính bền vững theo chính sách `index.translog.durability`. Replica cũng tham gia đường đi ghi theo cơ chế replication.

**Không đánh đồng** việc API trả `result: "created"` với việc tài liệu lập tức có trong truy vấn `_search`.

### Bước 2 — Lucene xây dựng cấu trúc tìm kiếm

Với field toàn văn, analyzer có thể biến chuỗi thành token; Lucene xây dựng postings, norms và các cấu trúc tương ứng trong bộ đệm. Khi đủ điều kiện, dữ liệu được ghi thành một hoặc nhiều segment mới. Các segment đã tồn tại không phải mở ra để chèn trực tiếp từng posting mới.

Trong khoảng thời gian chưa refresh, các dữ liệu mới vẫn có thể chưa xuất hiện với searcher đang phục vụ truy vấn.

### Bước 3 — Refresh cho phép searcher nhìn thấy dữ liệu mới

**Refresh** mở/cập nhật searcher dựa trên trạng thái chỉ mục mới nhất. Khi refresh hoàn tất, những thay đổi có hiệu lực tại thời điểm refresh trở nên **searchable** với các search mới.

~~~http
POST /articles/_refresh
~~~

Refresh là một thao tác phục vụ **khả năng nhìn thấy trên search**, không phải cơ chế backup hay bảo đảm mọi thay đổi đã thành một Lucene commit bền vững. Nó có chi phí tạo reader và tài nguyên liên quan, vì vậy việc ép refresh liên tục có thể gây nhiều segment nhỏ và tăng merge overhead.

**Đọc theo ID khác search:** `GET /articles/_doc/article-42` mặc định hỗ trợ đọc gần thời gian thực theo cơ chế realtime GET của Elasticsearch, trong khi `_search` cần refresh để thấy thay đổi mới. Hãy dùng hai API này đúng mục đích.

### Bước 4 — Searcher dùng snapshot của các segment

Một truy vấn Query DSL được chạy trên các searcher/reader hiện hành ở các shard. Reader đang phục vụ một request có thể giữ tham chiếu đến một tập segment cũ trong khi refresh tạo reader mới. Bởi vậy, **hai truy vấn tại hai thời điểm sát nhau có thể quan sát hai thế hệ segment khác nhau**.

Điều này cũng giải thích vì sao không nên suy luận trạng thái search chỉ từ thời điểm HTTP write trả về. Khi cần chuỗi thao tác “ghi rồi tìm ngay”, hãy cân nhắc `refresh=wait_for` hoặc chiến lược đọc theo ID, tùy yêu cầu và tải.

## 5. Update bên trong Lucene: xóa logic rồi thêm phiên bản mới

Một thao tác cập nhật Elasticsearch không đơn giản là chỉnh lại vài byte của postings trong segment cũ.

Ví dụ:

~~~http
PUT /articles/_doc/article-42
{
  "title": "Giải thích segment bất biến và merge",
  "category": "search",
  "status": "published"
}
~~~

Về mặt lập chỉ mục, bản cũ thường được **đánh dấu không còn hiệu lực**, còn phiên bản mới được thêm như document Lucene mới. Sau refresh, searcher mới chỉ nhìn thấy phiên bản hiện hành; trước refresh, searcher cũ có thể tiếp tục thấy phiên bản trước đó.

~~~mermaid
flowchart LR
    A["Segment A: doc V1 còn sống"] --> U["Cập nhật cùng Elasticsearch _id"]
    U --> D["Bản V1 bị loại khỏi kết quả hiện hành"]
    U --> B["Buffer / Segment B: doc V2 mới"]
    B --> R["Refresh"]
    D --> R
    R --> S["Searcher mới thấy V2"]
    D --> M["Merge về sau"]
    B --> M
    M --> N["Segment mới chỉ giữ document cần thiết"]
~~~

Với `_update` API, Elasticsearch có thể đọc nội dung hiện tại, áp dụng script/partial document rồi lập chỉ mục lại document theo ngữ nghĩa của thao tác. Cơ chế xử lý no-op, cập nhật doc values thấp tầng hoặc tối ưu của engine có thể khác theo phiên bản và loại field; **không suy luận rằng Elasticsearch update JSON luôn là cập nhật trực tiếp tại chỗ trong một segment**.

### Tránh lost update do thao tác đồng thời

Hai writer cùng cập nhật `article-42` có thể ghi đè thay đổi của nhau nếu không có kiểm soát. Elasticsearch cung cấp các cơ chế optimistic concurrency control dựa trên `_seq_no` và `_primary_term`, hoặc điều kiện phiên bản phù hợp. Ví dụ khi đã đọc được giá trị metadata cần thiết:

~~~http
PUT /articles/_doc/article-42?if_seq_no=8&if_primary_term=1
{
  "title": "Segment và kiểm soát cập nhật đồng thời",
  "category": "search",
  "status": "published"
}
~~~

Các số `8` và `1` chỉ là **giá trị giả định minh họa**; phải lấy từ response thật trước khi gửi yêu cầu có điều kiện. Nếu document đã thay đổi, server có thể trả lỗi conflict thay vì âm thầm chấp nhận ghi đè.

### Tại sao cập nhật làm tăng số document “đã xóa”?

Một document Elasticsearch được cập nhật 20 lần có thể tạo nhiều phiên bản Lucene ở các segment trước khi merge dọn các phiên bản không còn hiệu lực. Vì thế `docs.deleted` là số liệu của chỉ mục Lucene, **không đồng nghĩa với số thao tác `DELETE` mà người dùng gọi**.

Sự khác biệt còn lớn hơn với kiểu `nested`, vì một document JSON có thể sinh nhiều Lucene document nội bộ. Không so trực tiếp `docs.count` trong thống kê Lucene với số bản ghi nghiệp vụ mà không hiểu mapping.

## 6. Delete: không còn hiện trong search chưa có nghĩa dung lượng đã được trả lại

~~~http
DELETE /articles/_doc/article-42
~~~

Khi xóa, Elasticsearch ghi nhận trạng thái xóa theo cơ chế của engine và các thao tác Lucene liên quan. Sau refresh, phiên bản document bị xóa sẽ không còn được searcher mới trả về. Tuy nhiên:

- Thông tin liên quan đến document đã xóa có thể vẫn còn trong segment cũ.
- Dung lượng đĩa không nhất thiết giảm ngay sau HTTP `DELETE` hoặc `_refresh`.
- Một reader còn mở có thể giữ tham chiếu đến các tệp segment cũ cho đến khi kết thúc hoạt động.
- **Merge** thường là cơ hội để xây dựng segment mới chỉ chứa các document còn cần giữ, từ đó từng bước thu hồi không gian của những document bị loại bỏ.

### Hard delete, live docs, soft delete và retention

Cần phân biệt những tầng khái niệm sau:

| Khái niệm | Ý nghĩa |
|---|---|
| Logical deletion | Document không còn xuất hiện như tài liệu hiện hành với searcher mới |
| Live docs | Trạng thái trong Lucene cho biết tài liệu nào còn có thể được coi là live trong một tập chỉ mục/reader |
| Soft deletes | Cơ chế Lucene/Elasticsearch có thể giữ lại phiên bản lịch sử dưới dạng không hiển thị thông thường để hỗ trợ phục hồi, replication và retention theo chính sách |
| Physical reclamation | Các tệp cũ được giải phóng sau merge và sau khi các tham chiếu còn cần chúng đã kết thúc |
| Translog/operation history | Thông tin thao tác phục vụ recovery, replication hoặc quản lý lịch sử; không phải bản sao của toàn bộ segment có thể tìm kiếm |

Elasticsearch hiện đại sử dụng cơ chế quản lý lịch sử thao tác, retention lease và soft deletes trong nhiều ngữ cảnh. Chi tiết giữ/xóa lịch sử khác nhau theo phiên bản, cấu hình và trạng thái replication. Đừng đưa ra kết luận “một lần force merge chắc chắn xóa sạch mọi dấu vết của một document đã xóa” vì còn các cơ chế retention, snapshot, replica và backup khác nhau.

Nếu cần xóa dữ liệu theo yêu cầu bảo mật hoặc tuân thủ, phải xem xét **toàn bộ vòng đời dữ liệu**: index chính, replica, snapshot, log, bản sao nghiệp vụ, chính sách retention và thời gian loại bỏ bản lưu.

## 7. Merge: biến nhiều segment nhỏ thành ít segment lớn

Khi ghi liên tục, số lượng segment tăng. Search phải thực hiện công việc trên những segment liên quan, trong khi nhiều segment nhỏ làm tăng metadata, file handle và chi phí điều phối.

**Segment merge** thường hoạt động theo ý tưởng:

1. Chọn một nhóm segment theo merge policy.
2. Đọc dữ liệu còn được giữ theo quy tắc hiện hành.
3. Ghi một segment mới hợp nhất từ dữ liệu của nhóm cũ.
4. Công bố segment mới trong tập chỉ mục được sử dụng.
5. Khi không còn thành phần nào cần các segment cũ, giải phóng các tệp cũ phù hợp.

~~~mermaid
flowchart LR
    subgraph BEFORE["Trước merge"]
      A["Segment A: 4 docs, 1 deleted"]
      B["Segment B: 3 docs"]
      C["Segment C: 5 docs, 2 deleted"]
    end
    A --> M["Merge policy / scheduler"]
    B --> M
    C --> M
    M --> D["Segment D: 9 docs còn được giữ"]
~~~

Số liệu minh họa: 4 + 3 + 5 = 12 document Lucene ban đầu; trong đó 3 đã bị xóa logic, nên có thể chỉ còn 9 document được giữ nếu không có retention bổ sung. Hệ thống thực tế có nhiều lý do để chưa loại bỏ ngay mọi phiên bản lịch sử.

### Merge cải thiện điều gì?

- Có thể giảm số segment mà một searcher cần quản lý.
- Có thể loại bỏ những document không còn cần lưu trong các segment được merge, giúp thu hồi dung lượng.
- Có thể cải thiện cách bố trí dữ liệu cho đọc tuần tự và giảm chi phí quản lý nhiều tệp nhỏ.
- Cũng có thể thay đổi một số thống kê chỉ mục liên quan đến tài liệu đã xóa, từ đó ảnh hưởng nhẹ đến scoring ở những truy vấn nhất định.

### Merge tốn tài nguyên gì?

Merge là thao tác **đọc và ghi lại dữ liệu**. Nó sử dụng I/O, CPU, bộ nhớ, dung lượng đĩa tạm thời và có thể tranh chấp tài nguyên với indexing/search. Trong thời gian các segment cũ và mới cùng tồn tại, dung lượng đĩa có thể **tăng trước khi giảm**.

Elasticsearch/Lucene có merge policy và cơ chế điều tiết tác vụ nền. Không nên đặt mục tiêu “càng ít segment càng tốt” theo mọi giá; số lượng hợp lý phụ thuộc kích thước shard, tốc độ ghi, workload tìm kiếm và dung lượng.

### Force merge không phải lệnh bảo trì định kỳ cho index đang ghi

Elasticsearch có API force merge:

~~~http
POST /articles_archive/_forcemerge?max_num_segments=1
~~~

**Chỉ là ví dụ cú pháp; không chạy trên index đang nhận ghi như một thao tác mặc định.** Force merge có thể tạo segment rất lớn, tốn I/O và dung lượng tạm, đồng thời ảnh hưởng đến quá trình merge bình thường nếu index tiếp tục ghi nhiều. Lệnh thường phù hợp hơn với index **đã chuyển sang trạng thái không ghi thêm** (chẳng hạn một số giai đoạn vòng đời dữ liệu lịch sử), sau khi kiểm tra nhu cầu thực tế và có kế hoạch dung lượng.

Không cần force merge chỉ để sửa triệu chứng `docs.deleted` cao khi index đang cập nhật liên tục; trước hết phải phân tích retention, tốc độ update và tình trạng background merge.

## 8. Refresh, flush và merge không thay thế nhau

Đây là ba thao tác liên quan đến Lucene nhưng giải quyết **ba mục tiêu khác nhau**.

| Cơ chế | Mục tiêu chính | Điều thường xảy ra | Điều **không** nên suy luận |
|---|---|---|---|
| **Refresh** | Làm thay đổi mới có thể tìm kiếm | Mở searcher/reader mới; tạo hoặc công bố dữ liệu chỉ mục mới cần thiết | Không phải backup hay Lucene commit bền vững |
| **Flush** | Thiết lập điểm commit bền vững và quản lý translog | Elasticsearch thực hiện Lucene commit và tạo/đổi thế hệ translog theo cơ chế engine | Không phải cách buộc xóa hết mọi document đã deleted |
| **Merge** | Hợp nhất segment và có thể dọn bản ghi không còn cần giữ | Ghi segment hợp nhất, thay thế segment cũ khi có thể | Không bảo đảm dữ liệu mới lập tức searchable thay cho refresh |

### Refresh

~~~http
POST /articles/_refresh
~~~

Thường được thực thi tự động theo chính sách refresh của index; hành vi tự động có thể chịu ảnh hưởng cấu hình và hoạt động tìm kiếm. Gọi thủ công sau mỗi lần ghi có thể làm giảm throughput do nhiều segment nhỏ và refresh overhead.

Khi cần ghi rồi tìm, tham số `refresh=wait_for` thường là lựa chọn cân bằng hơn so với `refresh=true`, **nếu index có cơ chế refresh sẽ thực sự chạy**. `wait_for` đợi một refresh phù hợp cho đến khi dữ liệu nhìn thấy; nó không nhất thiết tự khởi tạo refresh ngay lập tức. Nếu đã tắt refresh định kỳ, yêu cầu chờ có thể bị trì hoãn cho đến khi có refresh do tác nhân khác.

~~~http
PUT /articles/_doc/article-43?refresh=wait_for
{
  "title": "Refresh và segment",
  "category": "search"
}
~~~

### Flush

~~~http
POST /articles/_flush
~~~

Elasticsearch chủ động flush khi cần; người vận hành thường **không phải gọi flush sau từng request**. Translog và chính sách durability tham gia đảm bảo khả năng phục hồi giữa các commit. Một write acknowledgment, một refresh, một flush và một snapshot mang bốn ngữ nghĩa khác nhau.

### Merge

Merge chủ yếu là công việc nền theo chính sách. Nó **không** phải thao tác lập lại index từ dữ liệu nguồn và cũng không tự bảo đảm mọi query nhanh hơn. Nếu có quá nhiều segment, cần chẩn đoán vì sao: tốc độ ghi, refresh quá thường xuyên, shard quá nhỏ, áp lực tài nguyên, cấu hình và tình trạng merge.

## 9. Một timeline từ create đến update rồi delete

Hình dung index đã được tạo và chưa có document ID `article-42`:

| Thời điểm | Thao tác | Realtime GET theo ID | Searcher mới nhất được mở | Trạng thái segment có thể quan sát |
|---|---|---|---|---|
| T0 | Chưa ghi | Không có | Không có | Segment có thể trống |
| T1 | Index V1 thành công, **chưa refresh** | Thường trả V1 | Có thể vẫn không thấy V1 | Dữ liệu mới trong buffer/segment chưa công bố cho search |
| T2 | Refresh | Trả V1 | Thấy V1 | Searcher mới nhìn tập segment cập nhật |
| T3 | Index V2 cùng `_id`, **chưa refresh** | Thường trả V2 | Có thể vẫn thấy V1 | V1 chưa còn là bản hiện hành theo ghi mới, reader cũ vẫn có snapshot cũ |
| T4 | Refresh | Trả V2 | Thấy V2, không thấy V1 | V1 được loại khỏi tập kết quả hiện hành |
| T5 | Delete V2, **chưa refresh** | Trả not found | Có thể vẫn thấy V2 | Deletion chưa hiển thị với reader cũ |
| T6 | Refresh | Trả not found | Không thấy document | Bản cũ vẫn có thể chiếm dung lượng |
| T7 | Background merge khi đủ điều kiện | Không có | Không có | Segment mới có thể bỏ qua các bản đã xóa và giải phóng tệp cũ |

**Cảnh báo về tính xác định:** Số segment thực tế, thời điểm ghi thành tệp và thời điểm merge không cố định. Các ô “có thể” trong bảng phản ánh tình huống khi chưa có refresh tự động nào chen vào. Hệ thống production có refresh tự động nên kết quả giữa hai lệnh có thể khác bảng nếu chạy chậm.

### Search là một snapshot có giới hạn thời gian

Searcher đang mở giúp mỗi tác vụ đọc có một trạng thái chỉ mục nhất quán trong phạm vi reader của nó, nhưng nếu ứng dụng phân trang qua nhiều request thường mà không quản lý ngữ cảnh, tập kết quả có thể thay đổi vì refresh xảy ra ở giữa.

Đối với phân trang sâu và cần ảnh chụp ổn định trong một phiên tìm kiếm, **point in time (PIT)** cùng `search_after` là kỹ thuật cần học. PIT giữ tham chiếu đến các tài nguyên chỉ mục cần thiết; giữ PIT quá lâu có thể làm các segment cũ chưa được thu hồi và tăng áp lực đĩa, file descriptor.

Điều này nối trực tiếp khái niệm immutable segment với chức năng tìm kiếm thực tế.

## 10. Lab: quan sát vòng đời segment bằng REST API

Thực hiện **chỉ trong môi trường phát triển**. Các câu lệnh theo cú pháp Kibana Dev Tools. Index `lucene_segment_lab` được dùng riêng cho bài thực hành; đừng chạy lệnh xóa trên index nghiệp vụ.

### Bước 1 — Tạo index có mapping rõ ràng

Để nhìn rõ thời điểm thay đổi search, lab **tắt refresh định kỳ** rồi gọi refresh thủ công. Cấu hình một primary shard và không replica chỉ dành cho lab một node.

~~~http
PUT /lucene_segment_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "-1"
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "published_at": { "type": "date" }
    }
  }
}
~~~

Với `refresh_interval=-1`, đừng dùng `refresh=wait_for` trong lab khi không có tiến trình khác chủ động refresh, vì yêu cầu có thể phải chờ lâu. Việc tắt refresh ở đây nhằm cho phép quan sát, **không phải cấu hình gợi ý cho hệ thống tìm kiếm thời gian thực**.

### Bước 2 — Index V1 và so sánh realtime GET với search

~~~http
PUT /lucene_segment_lab/_doc/doc-1
{
  "title": "Lucene tạo segment bất biến",
  "category": "storage",
  "published_at": "2026-11-01T00:00:00Z"
}

GET /lucene_segment_lab/_doc/doc-1

GET /lucene_segment_lab/_search
{
  "query": { "match_all": {} }
}
~~~

Ghi nhận: response ghi thành công; GET theo ID có thể trả document mới nhờ chế độ realtime; search chưa được refresh dự kiến chưa thấy document. Nếu môi trường có tác nhân khác làm refresh, hãy kiểm tra cấu hình và thời điểm refresh trước khi kết luận.

Sau đó:

~~~http
POST /lucene_segment_lab/_refresh

GET /lucene_segment_lab/_search
{
  "query": { "match": { "title": "Lucene" } }
}
~~~

Lúc này truy vấn có thể tìm thấy V1. `refresh` đã thay đổi khả năng nhìn thấy của search mà không cần thao tác `flush` thủ công.

### Bước 3 — Quan sát segment

~~~http
GET /lucene_segment_lab/_segments
GET /_cat/segments/lucene_segment_lab?v
GET /lucene_segment_lab/_stats/docs,segments,refresh,flush,merges
~~~

Quan sát các giá trị có sẵn trong phản hồi phiên bản đang dùng:

- Tên và thế hệ segment; số Lucene document bên trong, số document bị đánh dấu deleted.
- Kích thước segment và trạng thái commit/search (nếu API/version hiển thị).
- Các thống kê `docs`, `segments`, `refresh`, `flush`, `merges`; một số giá trị có thể tính theo shard hoặc node.

Không kỳ vọng sau một lệnh index sẽ có đúng một segment: hoạt động tối ưu nền, thời điểm flush bộ đệm và reader mở trước đó có thể làm số lượng thay đổi.

### Bước 4 — Update cùng ID và kiểm tra hai phiên bản

~~~http
PUT /lucene_segment_lab/_doc/doc-1
{
  "title": "Lucene tạo segment mới sau cập nhật",
  "category": "storage",
  "published_at": "2026-11-02T00:00:00Z"
}

GET /lucene_segment_lab/_doc/doc-1

GET /lucene_segment_lab/_search
{
  "query": { "match_all": {} }
}

POST /lucene_segment_lab/_refresh

GET /lucene_segment_lab/_search
{
  "query": { "match_all": {} }
}
~~~

Trước refresh, GET theo ID thường phản ánh V2 còn search có thể vẫn thấy V1. Sau refresh, search thấy V2. Thử kiểm tra lại `_segments` và `_stats`; có thể thấy tài liệu cũ được đánh dấu deleted, nhưng số đếm thực tế phụ thuộc merge và engine.

### Bước 5 — Delete, refresh và quan sát việc thu hồi

~~~http
DELETE /lucene_segment_lab/_doc/doc-1
GET /lucene_segment_lab/_doc/doc-1

POST /lucene_segment_lab/_refresh

GET /lucene_segment_lab/_search
{
  "query": { "match_all": {} }
}

GET /lucene_segment_lab/_segments
GET /lucene_segment_lab/_stats/docs,segments,merges
~~~

Sau refresh, search dự kiến không còn hit. Không yêu cầu dung lượng segment phải về 0 hoặc `docs.deleted` lập tức tăng/giảm theo một giá trị cụ thể, vì merge có thể diễn ra nền và cách giữ lịch sử còn phụ thuộc phiên bản.

### Bước 6 — So sánh refresh và flush

~~~http
POST /lucene_segment_lab/_flush
GET /lucene_segment_lab/_stats/flush,segments
~~~

Xem các chỉ số liên quan tới flush và segment. Lệnh flush giúp quan sát mốc commit/quản lý translog; nó **không tạo ra phiên bản document hiện hành mới**, và cũng không thay cho bài toán merge giải phóng deleted docs.

### Bước 7 — Dọn index thử nghiệm

~~~http
DELETE /lucene_segment_lab
~~~

Chỉ chạy khi index lab được tạo riêng, không chứa dữ liệu cần giữ. Nếu muốn thử `force merge`, nên dùng index thử nghiệm khác đã ngừng ghi và có đủ dung lượng, rồi đo trạng thái trước/sau; không đưa force merge vào bước mặc định của lab.

## 11. Segment ảnh hưởng đến hiệu năng như thế nào?

### 11.1. Nhiều segment nhỏ

Khi `refresh` quá thường xuyên hoặc ingest sinh nhiều batch nhỏ, hệ thống có thể tạo nhiều segment nhỏ. Search phải duy trì cấu trúc và truy cập đến nhiều segment; Lucene có thể thực hiện thêm công việc quản lý postings, metadata và cache.

Hệ quả thường cần quan sát:

- Chi phí mở/giữ searcher và file descriptor.
- Heap và bộ nhớ liên quan đến metadata; khác với toàn bộ dung lượng segment nằm trên đĩa.
- Thời gian tìm kiếm khi số segment tăng.
- I/O và CPU dùng để merge liên tục.

Không có một ngưỡng segment “đẹp” chung cho mọi workload. Một shard chứa 10 GB dữ liệu tìm kiếm ít cập nhật có hành vi khác shard nhỏ ghi 100.000 update/phút.

### 11.2. Cập nhật thường xuyên và deleted docs

Hệ thống cập nhật trạng thái bài viết, tồn kho, log hoặc document nhiều lần thường tạo thêm phiên bản Lucene và làm tăng nhu cầu merge. Nếu `docs.deleted` tăng nhanh:

1. Xác định tốc độ update/delete theo index và theo shard.
2. Phân biệt `_count` document hiện hành với số Lucene document và deleted docs.
3. Kiểm tra hoạt động merge và áp lực disk/CPU/I/O.
4. Kiểm tra PIT, scroll, snapshot và các reader tham chiếu segment cũ còn tồn tại bất thường lâu hay không.
5. Kiểm tra refresh policy và ingest batching trước khi thay đổi cấu hình sâu.

Mức deleted docs cao trong một thời điểm không tự động là sự cố; nó có thể là đặc tính bình thường của workload nhiều cập nhật.

### 11.3. Merge và tail latency

Merge nền có thể tranh tài nguyên với các truy vấn đang chạy. Nếu disk gần đầy hoặc CPU/I/O quá tải, thời gian phản hồi p95/p99 có thể tăng ngay cả khi truy vấn Query DSL không thay đổi.

Để tối ưu, nên đo đồng thời:

| Nhóm metric | Câu hỏi cần trả lời |
|---|---|
| `indices.segments` và số segment theo shard | Segment có tăng bất thường không? |
| `docs.count`, `docs.deleted` | Có nhiều cập nhật/xóa logic hoặc giữ lịch sử không? |
| `indices.merges.current`, thời gian, kích thước, throttling | Merge có đang bận hoặc bị giới hạn không? |
| `indices.refresh` | Refresh có quá dày so với throughput không? |
| Disk usage và disk watermarks | Có đủ chỗ cho segment mới trong quá trình merge không? |
| Heap/GC, CPU, I/O, file descriptors | Tài nguyên nào thực sự trở thành nút thắt? |
| Search p50/p95/p99, indexing rate, rejection | Tác động của segment đến trải nghiệm và khả năng nhận ghi? |

Tên và cấu trúc chi tiết của thống kê thay đổi theo API/version và công cụ giám sát. Bảng dùng các nhóm chỉ số để định hướng điều tra, không quy định một schema JSON bất biến.

### 11.4. Quan hệ với BM25 và relevance

BM25 sử dụng thống kê về thuật ngữ và độ dài field để tính độ liên quan. Khi document được thêm, xóa và segment được merge, thống kê chỉ mục có thể thay đổi theo cơ chế Lucene; điểm `_score` của một hit có thể dao động dù nội dung hit đó không đổi.

Đừng diễn giải mọi thay đổi `_score` là lỗi. Hãy đánh giá relevance trên **thứ hạng và tập truy vấn đại diện**, đồng thời biết shard, analyzer, query và dữ liệu thay đổi ra sao. Với Elasticsearch phân tán, sự khác nhau về thống kê giữa các shard cũng có thể ảnh hưởng scoring; tính toán DFS là một chủ đề riêng.

### 11.5. Quan hệ với aggregation và vector search

Aggregation trên `keyword`, số hoặc ngày thường dựa vào cấu trúc cột như `doc_values`; tìm từ khóa dùng postings, còn vector search dùng cấu trúc phù hợp với vector và thuật toán tìm hàng xóm. Tất cả vẫn chịu ảnh hưởng của số segment, cách mở searcher và merge, nhưng **mức độ và kiểu chi phí khác nhau**.

Ví dụ, merge vector segment có thể tốn tính toán hơn merge các cấu trúc chỉ mục đơn giản, tùy kỹ thuật lưu trữ/phiên bản. Vì vậy khi tối ưu hệ thống hybrid search, cần đo tách biệt search latency, indexing throughput, merge load và mức sử dụng đĩa.

## 12. Liên hệ segment với tính bền vững, replica và snapshot

### 12.1. Translog phục vụ recovery; segment phục vụ search

Một write được ghi nhận có thể chưa có Lucene commit mới. Translog giúp Elasticsearch phục hồi thao tác theo chính sách durability; refresh làm dữ liệu searchable; flush giúp commit và quản lý translog. Ba cơ chế này phối hợp để phục vụ độ bền và near real-time search.

Khi vận hành, cần hiểu đúng RPO/RTO và durability theo cấu hình cụ thể. Không dùng `_refresh` thay cho snapshot hay xem `_flush` là backup.

### 12.2. Mỗi shard có vòng đời riêng

Primary và replica có thể phục vụ search trong cùng index nhưng reader, refresh, segment và merge được điều phối theo trạng thái từng shard copy và cơ chế replication đang dùng. Thứ tự/timing nhìn thấy dữ liệu, phục hồi shard và sử dụng tài nguyên có thể khác nhau.

Vì thế, khi điều tra một node chậm hoặc một shard có rất nhiều segment, phải nhìn **thống kê theo shard**, không chỉ nhìn giá trị tổng cluster.

### 12.3. Snapshot phải tính đến tham chiếu segment

Snapshot Elasticsearch bảo vệ dữ liệu index trong một repository theo cơ chế snapshot của hệ thống, tận dụng đặc điểm segment tương đối bất biến để lưu trữ hiệu quả theo nhiều tình huống. Tuy vậy snapshot có quy trình và điểm nhất quán riêng, cần kiểm chứng khả năng restore. Không mặc định snapshot chỉ là “copy thư mục dữ liệu Lucene khi node đang chạy”.

Sao chép trực tiếp data directory của node đang chạy không phải phương pháp backup an toàn được khuyến nghị. Cần dùng snapshot API và quy trình restore tương thích với phiên bản Elasticsearch, cấu hình bảo mật và chính sách lưu trữ.

## 13. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Index Elasticsearch là một tệp segment” | Một index có nhiều shard; mỗi shard có nhiều segment |
| “Immutable nghĩa là không thể xóa document” | Xóa logic được ghi nhận; không cần viết lại mọi postings cũ ngay |
| “Update sửa dữ liệu trực tiếp trong segment cũ” | Với Elasticsearch document update, phiên bản cũ thường được loại và phiên bản mới được lập chỉ mục |
| “PUT thành công thì search thấy ngay” | Search nhìn thay đổi sau refresh phù hợp |
| “Refresh giống flush” | Refresh phục vụ visibility; flush phục vụ Lucene commit/translog |
| “Delete xong sẽ giảm disk tức thì” | Thu hồi vật lý còn phụ thuộc merge, reference và retention |
| “docs.deleted là số document người dùng cố ý xóa” | Update và nested cũng có thể tạo deleted Lucene docs |
| “Force merge càng nhiều càng tốt” | Force merge rất tốn tài nguyên, thường không phù hợp với index còn ghi |
| “Không thấy thay đổi segment nghĩa là API hỏng” | Các quá trình refresh/merge/flush chạy bất đồng bộ và còn phụ thuộc phiên bản |
| “Lucene doc ID dùng được làm khóa nghiệp vụ” | Doc ID nội bộ có thể thay đổi theo reader/merge; dùng Elasticsearch `_id` ổn định |
| “Snapshot có thể thay bằng copy thư mục index” | Backup/restore cần API và quy trình được Elasticsearch hỗ trợ |

## 14. Câu hỏi tự kiểm tra và bài tập ứng dụng

1. Vì sao thiết kế ghi vào segment mới giúp Lucene đơn giản hóa công việc lập chỉ mục và hỗ trợ nhiều reader đồng thời?
2. Một document `_id=42` được cập nhật năm lần. Có phải luôn có đúng năm document deleted trong thống kê Lucene không? Những điều kiện nào làm kết quả khác?
3. Sau khi `PUT` thành công, vì sao realtime `GET` và `_search` có thể cho kết quả khác nhau?
4. Refresh tác động đến reader/searcher ra sao? Vì sao gọi refresh sau từng document có thể gây áp lực merge?
5. Flush làm gì với commit/translog? Tại sao flush không thay thế refresh hay snapshot?
6. Vì sao merge có thể khiến disk tăng tạm thời rồi mới giảm?
7. Tại sao một PIT kéo dài có thể làm chậm việc thu hồi segment cũ?
8. Khi `docs.deleted` tăng nhanh nhưng `_count` ổn định, bạn sẽ kiểm tra những metric và nghiệp vụ nào?
9. Vì sao không lấy Lucene doc ID để đồng bộ document từ cơ sở dữ liệu quan hệ?
10. Nếu một dịch vụ Spring Data Elasticsearch cần cập nhật bài viết rồi tìm theo từ khóa ngay, nên thiết kế chính sách refresh/đọc như thế nào?
11. Một index có 20 shard nhỏ, mỗi shard nhiều segment. Việc tăng heap có luôn giải quyết được vấn đề không? Nêu kế hoạch đo đạc trước khi điều chỉnh.
12. Vì sao việc giữ bản xóa logic và việc xóa hoàn toàn dữ liệu khỏi snapshot phải được đánh giá riêng?

### Bài tập tình huống

Một hệ thống tìm kiếm sản phẩm có **1 triệu sản phẩm**, cập nhật giá và tồn kho thường xuyên. Sau khi triển khai tính năng đồng bộ mới, nhóm vận hành quan sát thấy:

- `docs.deleted` tăng nhanh trong khi số sản phẩm không tăng.
- Số segment và thời gian merge tăng.
- Search p95 tăng vào giờ đồng bộ nhiều sản phẩm.
- Disk giảm chậm dù đã xóa một số sản phẩm.

Hãy viết báo cáo ngắn trả lời: (a) cơ chế Lucene nào có thể giải thích mỗi hiện tượng; (b) số liệu nào cần thu thập trước khi kết luận; (c) khi nào điều chỉnh refresh/bulk/concurrency, khi nào cần xem lại mô hình dữ liệu và tốc độ update; (d) vì sao không nên force merge liên tục khi sản phẩm vẫn đang cập nhật; (e) đề xuất kiểm thử xác nhận trước/sau tối ưu.

**Tiêu chí hoàn thành:** Người học có thể kể lại chính xác vòng đời một document từ ingest đến search, update, delete và merge; tự quan sát API `_segments`/ `_stats`; phân biệt refresh, flush và merge; và giải thích được ít nhất một hệ quả hiệu năng hay phục hồi dựa trên kiến trúc segment thay vì chỉ dựa vào số lượng request HTTP.
