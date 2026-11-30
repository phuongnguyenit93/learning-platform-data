# Lộ trình từ lập chỉ mục tài liệu đến vận hành hệ thống tìm kiếm

**Chương:** Tổng quan  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Elasticsearch trong hệ thống ứng dụng: lập chỉ mục document, tìm kiếm toàn văn, phân tích dữ liệu, đánh giá độ liên quan, vector search, quản lý tài nguyên phân tán, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch.

## 1. Đích đến của lộ trình

Hãy hình dung một nền tảng học tập có hàng trăm nghìn bài viết và tài liệu kỹ thuật. Người dùng muốn tìm “cấu hình kết nối cơ sở dữ liệu trong Spring Boot”, lọc theo chủ đề, sắp xếp kết quả phù hợp và xem những từ khóa được tô sáng. Người quản trị muốn biết chủ đề nào được tìm nhiều, còn đội vận hành cần bảo đảm truy vấn nhanh, dữ liệu được cập nhật và hệ thống phục hồi được khi một nút gặp sự cố.

Elasticsearch giải quyết phần **tìm kiếm và phân tích trên document** của bài toán này. Dữ liệu được gửi vào các **index**; một document gồm những field có kiểu và cách phân tích đã xác định qua **mapping**. Elasticsearch dùng Lucene để xây dựng cấu trúc hỗ trợ tìm kiếm hiệu quả, trong đó **inverted index** đặc biệt quan trọng với dữ liệu văn bản. Truy vấn được mô tả bằng **Query DSL**; kết quả có thể được tính điểm liên quan, lọc, phân trang, tô sáng và tổng hợp bằng **aggregation**.

Sau lộ trình, người học phải có khả năng:

1. Phân biệt yêu cầu tìm kiếm với yêu cầu lưu trữ giao dịch, xác định dữ liệu nguồn và chất lượng kết quả mong muốn.
2. Thiết kế index, document, mapping và analyzer dựa trên nhu cầu truy vấn thực tế.
3. Xây dựng luồng lập chỉ mục tin cậy, kể cả cập nhật, xóa, nhập hàng loạt và đồng bộ với cơ sở dữ liệu nguồn.
4. Viết truy vấn tìm kiếm từ cơ bản đến nâng cao; hiểu ảnh hưởng của analyzer, filter và relevance scoring.
5. Thực hiện phân tích dữ liệu bằng aggregation, tìm kiếm ngữ nghĩa bằng vector khi có nhu cầu phù hợp.
6. Tích hợp Elasticsearch với Java hoặc Spring Data Elasticsearch, đồng thời xử lý timeout, retry và sự khác nhau giữa tìm kiếm với giao dịch.
7. Vận hành cluster: shard, replica, vòng đời index, hiệu năng, bảo mật, giám sát, snapshot, restore và nâng cấp có kiểm soát.

**Nguyên tắc xuyên suốt:** Một hệ thống tìm kiếm tốt phải đồng thời đúng dữ liệu, hữu ích với người dùng và vận hành được. Truy vấn chạy thành công trong môi trường thử nghiệm mới là bước đầu.

## 2. Bản đồ tư duy: document đi vào đâu và kết quả trở về thế nào?

~~~mermaid
flowchart LR
    A["Cơ sở dữ liệu nguồn / CMS"] --> B["Đồng bộ hoặc ingest"]
    B --> C["Mapping + analyzer"]
    C --> D["Index Elasticsearch"]
    U["Người dùng"] --> API["Search API"]
    API --> Q["Query DSL"]
    Q --> D
    D --> R["Kết quả + _score + aggregation"]
    R --> API
    API --> U
    D --> OPS["Giám sát + snapshot + bảo mật"]
~~~

Đọc sơ đồ từ trái sang phải:

- **Nguồn dữ liệu:** Hệ thống nghiệp vụ thường vẫn giữ bản ghi chuẩn trong PostgreSQL, MySQL, CMS hoặc dịch vụ khác. Elasticsearch nhận bản sao phục vụ tìm kiếm khi kiến trúc yêu cầu như vậy.
- **Ingest/indexing:** Ứng dụng đẩy document qua Index API hoặc Bulk API, hoặc đồng bộ thay đổi qua hàng đợi và các quy trình phù hợp. Mỗi lần ghi phải có quy tắc cho tạo mới, cập nhật và xóa.
- **Mapping/analyzer:** Mapping quy định kiểu field; analyzer biến văn bản thành các token lúc lập chỉ mục hoặc tìm kiếm. Hai quyết định này ảnh hưởng trực tiếp đến khả năng tìm thấy tài liệu.
- **Search API:** Ứng dụng nhận ý định người dùng, áp dụng giới hạn truy cập, chuyển thành Query DSL và trình bày kết quả.
- **Vận hành:** Độ trễ, lỗi đồng bộ, dung lượng đĩa, heap, trạng thái shard, quyền truy cập và khả năng khôi phục cần được quan sát liên tục.

### Những khái niệm phải phân biệt ngay từ đầu

| Khái niệm | Cách hiểu thực dụng | Dễ nhầm với |
|---|---|---|
| Document | Một bản ghi JSON được lập chỉ mục; có thể chứa field lồng nhau | Một dòng quan hệ có thể join tùy ý |
| Index | Tập hợp document với cấu hình và mapping; được chia thành shard | B-tree index trong RDBMS |
| Field kiểu text | Phục vụ tìm kiếm toàn văn; thường được analyzer phân tích thành token | Trường để lọc/sắp xếp chính xác |
| Field kiểu keyword | Phục vụ so khớp chính xác, filter, sort và aggregation | Tìm từ gần đúng trong đoạn văn |
| Analyzer | Chuỗi xử lý ký tự, tokenizer và token filter | Bộ lọc kết quả Query DSL |
| Query context | Đánh giá mức độ phù hợp và có thể tạo điểm số | Filter context, thường chỉ xét điều kiện khớp |
| Shard/replica | Cách phân chia và sao chép dữ liệu để phân phối tải, tăng khả năng sẵn sàng | Bản sao lưu có thể khôi phục lịch sử |
| Refresh | Làm các thay đổi gần đây có thể nhìn thấy với search | Flush, commit giao dịch hay snapshot |

Elasticsearch có tính **near real-time** trong tìm kiếm: document vừa ghi có thể chưa xuất hiện ngay ở truy vấn search cho đến khi refresh. Do đó cần thiết kế kỳ vọng nhất quán dữ liệu ngay từ đầu; không giả định mọi thao tác giống một database giao dịch có khả năng đọc ngay sau ghi trong mọi tình huống.

## 3. Dự án mẫu xuyên suốt: tìm kiếm thư viện bài viết

Để tránh học API rời rạc, các giai đoạn dưới đây dùng một bài toán nhất quán:

**Bối cảnh:** Nền tảng có bài viết với mã nguồn, tiêu đề, nội dung, chuyên mục, thẻ, tác giả, thời gian đăng và trạng thái xuất bản. Người dùng tìm bằng từ khóa, lọc theo chuyên mục hoặc thẻ, nhận gợi ý, phân trang; quản trị viên xem phân bố bài viết theo chuyên mục và hoạt động lập chỉ mục.

**Yêu cầu tối thiểu cho bản đầu tiên:**

| Nhóm yêu cầu | Hành vi quan sát được |
|---|---|
| Lập chỉ mục | Tạo/cập nhật/xóa bài viết theo mã ổn định; nhập nhiều bài bằng bulk |
| Tìm kiếm | Tìm trong tiêu đề và nội dung; bài chưa xuất bản không hiển thị cho độc giả |
| Chất lượng | Kết quả khớp tiêu đề được ưu tiên hợp lý; hỗ trợ truy vấn tiếng Việt trên tập dữ liệu đã kiểm thử |
| Điều hướng | Lọc chuyên mục, sắp xếp, phân trang và tô sáng đoạn khớp |
| Phân tích | Đếm bài theo chuyên mục/thẻ và theo khoảng thời gian |
| Tích hợp | Search API cho ứng dụng Java/Spring; kiểm tra quyền trước khi trả dữ liệu |
| Vận hành | Có chỉ số độ trễ, lỗi ghi, dung lượng, tình trạng shard và kế hoạch restore |

**Hợp đồng dữ liệu gợi ý:**

~~~json
{
  "source_id": "article-1024",
  "title": "Tối ưu truy vấn Elasticsearch",
  "body": "Giới thiệu filter context, mapping và công cụ profiling.",
  "category": "search",
  "tags": ["elasticsearch", "performance"],
  "status": "published",
  "author_id": "author-17",
  "published_at": "2026-10-15T09:30:00Z"
}
~~~

Field như tiêu đề và nội dung phục vụ tìm kiếm toàn văn; danh mục, thẻ, trạng thái, mã nguồn và mã tác giả phục vụ đối sánh chính xác. Ngày xuất bản phục vụ lọc theo thời gian và sắp xếp. Nếu một bài có nhiều thuộc tính con và cần giữ quan hệ giữa các thuộc tính trong cùng phần tử mảng, phải cân nhắc kiểu **nested** thay vì dựa vào object mặc định.

Đây là một bản đồ học tập, không phải mẫu kiến trúc dùng ngay cho mọi quy mô. Hệ thống thực tế cần quyết định thêm ràng buộc phân quyền, tần suất cập nhật, quy mô dữ liệu và giới hạn chi phí.

## 4. Lộ trình học theo các giai đoạn có sản phẩm đầu ra

Không nên chỉ học lần lượt tên API. Mỗi giai đoạn cần tạo một kết quả có thể kiểm chứng, làm đầu vào cho giai đoạn tiếp theo.

| Giai đoạn | Trọng tâm học | Bài thực hành/sản phẩm đầu ra | Điều kiện hoàn thành |
|---|---|---|---|
| **0. Thiết kế yêu cầu** | Use case, nguồn dữ liệu, SLO và chất lượng tìm kiếm | Danh sách truy vấn mẫu, trường lọc, tập đánh giá kết quả | Nói rõ tìm gì, ai được thấy gì, dữ liệu mới đến chậm tối đa bao lâu |
| **1. Môi trường & REST API** | Node/cluster, xác thực, index, document, health | Môi trường phát triển; lệnh kiểm tra cluster và CRUD | Có thể xác minh lỗi, trạng thái cluster và vòng đời document |
| **2. Mô hình và lập chỉ mục** | Mapping, kiểu field, multi-fields, analyzer, bulk | Index đầu tiên, tài liệu mẫu, kịch bản tạo/cập nhật/xóa | Truy vấn chính xác không phụ thuộc mapping được suy đoán ngẫu nhiên |
| **3. Query DSL** | term, match, multi_match, bool, range, sort, highlight, phân trang | Search API trả kết quả đúng bộ lọc | Query trả đúng tập tài liệu và hạn chế dữ liệu trả về |
| **4. Relevance & trải nghiệm** | BM25, boost, giải thích điểm, gợi ý, truy vấn thử nghiệm | Bộ truy vấn chuẩn và so sánh thứ hạng | Chất lượng được đánh giá bằng ví dụ/nhãn liên quan |
| **5. Aggregation & tìm kiếm nâng cao** | Buckets, metrics, date histogram, geo, vector | Facet theo danh mục; báo cáo; bản thử nghiệm semantic search | Kết quả tổng hợp được giải thích đúng ý nghĩa và giới hạn |
| **6. Tích hợp ứng dụng** | Java client, Spring Data, timeout, retry, đồng bộ dữ liệu | Endpoint ứng dụng có lỗi trả về nhất quán | Tìm kiếm, cập nhật và xóa chạy được qua luồng nghiệp vụ |
| **7. Quản trị và tối ưu** | Shard, replica, ILM, profiling, observability, security, snapshot | Bộ chỉ số, kế hoạch dung lượng, chính sách backup/restore | Có thể tìm nguyên nhân chậm và diễn tập phục hồi |
| **8. Kiểm thử & triển khai** | Đúng dữ liệu, hiệu năng, rolling change, reindex, upgrade | Test suite và runbook phát hành | Thay mapping/deploy có đường quay lui được kiểm chứng |

### Giai đoạn 0 — Xác định bài toán trước khi chọn công cụ

**Câu hỏi thiết kế:** Người dùng đang tìm bài viết, log, sản phẩm hay hồ sơ? Cần tìm theo từ, cụm từ, phép lọc chính xác, tọa độ hay vector? Kết quả “đúng” nghĩa là gì?

Ghi thành tài liệu yêu cầu ngắn nhưng đủ:

- Các truy vấn thật mà người dùng hay nhập; ví dụ “spring data elasticsearch”, “lỗi indexing”, “hướng dẫn backup”.
- Các field dùng để filter, sort, aggregate, highlight; danh sách trường nhạy cảm không được lập chỉ mục hoặc trả về.
- Kỳ vọng độ trễ và độ mới của dữ liệu. Ví dụ mục tiêu minh họa: p95 search dưới 300 ms với tải đã định và thay đổi dữ liệu xuất hiện trong vài giây; những con số này chỉ có nghĩa khi gắn với môi trường và khối lượng kiểm thử cụ thể.
- Mức độ sẵn sàng, khả năng phục hồi, chi phí lưu trữ và cách lấy lại dữ liệu nguồn.
- Một **bộ câu hỏi đánh giá (evaluation set)**: truy vấn, document liên quan, trường hợp không liên quan và các trường hợp cần phân quyền.

**Mốc đạt:** Có bộ truy vấn chuẩn và tiêu chí kiểm thử; chưa cần viết câu lệnh Elasticsearch.

### Giai đoạn 1 — Hiểu cluster, API và quy tắc thử nghiệm

Bắt đầu từ một môi trường thử nghiệm có version Elasticsearch xác định, kết nối HTTPS và thông tin xác thực hợp lệ. Dùng Kibana Dev Tools hoặc công cụ HTTP tương đương để gửi request.

Những lệnh quan sát nền tảng:

~~~http
GET /
GET /_cluster/health
GET /_cat/indices?v
GET /_cat/shards?v
~~~

Học ý nghĩa health status: **green** nghĩa mọi primary và replica shard được phân bổ; **yellow** nghĩa primary đã phân bổ nhưng vẫn còn replica chưa phân bổ; **red** nghĩa có primary chưa được phân bổ. Với cluster một node và index có replica, yellow có thể xuất hiện vì replica không được đặt trên cùng node chứa primary; điều này vẫn phải được hiểu và xử lý theo mục tiêu môi trường.

Tập phân biệt thao tác quản lý cluster, quản lý index và thao tác document. Hãy quan sát response, mã HTTP và các trường như kết quả ghi, thay vì chỉ dựa vào việc công cụ hiển thị “thành công”.

**Mốc đạt:** Có môi trường tái lập, ghi được một document, đọc theo ID, kiểm tra được cluster health và diễn giải được các trạng thái chính.

### Giai đoạn 2 — Thiết kế mapping và đường đi của dữ liệu

Mapping nên xuất phát từ cách truy vấn, không chỉ từ JSON mẫu. Với dự án bài viết:

- Dùng **text** cho title/body; cân nhắc multi-field **keyword** khi cần so khớp/sắp xếp nguyên giá trị.
- Dùng **keyword** cho category, tags, status, author_id và source_id.
- Dùng **date** cho published_at; các số đếm là kiểu số thích hợp.
- Với tiếng Việt, kiểm tra cách tách token và dấu bằng Analyze API. Analyzer chuẩn không tự bảo đảm chất lượng stemming, dấu, từ ghép hoặc đồng nghĩa tiếng Việt theo yêu cầu nghiệp vụ.
- Chọn ID ổn định để ghi lặp không tạo document trùng. Bulk cần đọc kết quả **từng item** và có quy trình retry cho lỗi có thể phục hồi.

Các quyết định cần ghi rõ: index có bao nhiêu primary shard; replica trong môi trường phát triển và sản xuất; field nào được phép dynamic; chính sách đổi mapping; cách reindex; index alias nào ứng dụng sẽ đọc.

**Mốc đạt:** Mapping có chủ đích, bộ dữ liệu mẫu được lập chỉ mục, các phép filter/sort/aggregate cơ bản trả dữ liệu đúng.

### Giai đoạn 3 — Biến yêu cầu thành Query DSL

Đi từ phép tìm khớp chính xác (**term**) và tìm toàn văn (**match/multi_match**) đến **bool**. Dùng **filter context** cho các điều kiện như status, category, quyền xem; dùng query context cho các điều kiện cần đánh giá liên quan. Tìm hiểu range, sort, highlight, search_after và point in time (PIT) khi phân trang sâu và cần ảnh chụp nhất quán trong một phiên tìm kiếm.

Đọc kết quả gồm **hits**, **_source**, **_score**, tổng số kết quả và các bucket của aggregation. Lưu ý:

- Query trên field text thường cần **match** để trải qua bước phân tích văn bản; **term** thích hợp cho giá trị keyword hoặc các giá trị chính xác đã chuẩn hóa.
- Phân trang đơn giản dùng **from/size** có giới hạn và trở nên đắt khi đi sâu; với lượng lớn kết quả nên học **search_after** cùng thứ tự sắp xếp ổn định, thường kết hợp PIT.
- **_score** có ý nghĩa trong ngữ cảnh một truy vấn cụ thể, không phải thước đo chất lượng tuyệt đối giữa mọi truy vấn.
- Phép lọc bảo mật phải đặt ở tầng thực thi đáng tin cậy. Không tin vào filter do người dùng tự gửi để bảo đảm phân quyền.

**Mốc đạt:** Viết được truy vấn tổng hợp trả đúng tập tài liệu được phép xem, thứ tự hợp lý, tổng số và facet phù hợp.

### Giai đoạn 4 — Hiểu vì sao kết quả đứng trước kết quả khác

Tìm hiểu BM25 ở mức đủ dùng: mức độ xuất hiện của thuật ngữ, mức độ hiếm trong tập dữ liệu và độ dài field cùng các tham số liên quan ảnh hưởng đến điểm số. Kiểm chứng bằng **explain** và **profile** trong trường hợp cần phân tích, đồng thời hiểu profile có chi phí đo lường và không thay thế phép thử tải.

Các bước cải thiện relevance theo thứ tự nên thử:

1. Đảm bảo **đúng document** đã được lập chỉ mục với analyzer phù hợp.
2. Tách nhu cầu **lọc** khỏi nhu cầu **xếp hạng**.
3. Áp dụng boost có lý do, chẳng hạn tiêu đề quan trọng hơn thân bài.
4. Xem xét phrase query, synonym, search-as-you-type, completion suggester hoặc các cách xử lý từ gần đúng theo yêu cầu thực tế.
5. Đánh giá trên tập truy vấn cố định; so sánh kết quả trước/sau bằng chỉ số như Precision@k, Recall@k hoặc NDCG@k khi có nhãn phù hợp.

Không tối ưu điểm số đơn thuần bằng cách tăng boost vô hạn. Khi đầu vào, analyzer và cách đánh giá không rõ, việc chỉnh boost có thể giúp một ví dụ nhưng làm hỏng nhiều truy vấn khác.

**Mốc đạt:** Giải thích được ít nhất vài trường hợp kết quả xếp hạng sai và có bằng chứng sau khi sửa.

### Giai đoạn 5 — Phân tích dữ liệu và mở rộng kiểu tìm kiếm

**Aggregation** trả lời những câu như “có bao nhiêu bài cho từng chuyên mục?”, “số bài theo tháng?” hoặc “giá trị trung bình của một chỉ số là bao nhiêu?”. Học phân biệt **bucket aggregation**, **metric aggregation** và các phép tổng hợp lồng nhau. Kiểm tra phạm vi document đầu vào: bucket được tính trên tập phù hợp với query và các ngữ cảnh lọc được áp dụng.

Mở rộng sau khi thành thạo truy vấn văn bản:

- **Geospatial:** lưu geo_point/geo_shape khi dữ liệu có vị trí; xây truy vấn khoảng cách hoặc vùng địa lý.
- **Scripting/runtime fields:** dùng khi cần tính toán tại truy vấn, nhưng đánh giá chi phí CPU và khả năng cache.
- **Vector/semantic search:** sinh embedding có phiên bản và số chiều ổn định, lưu field vector theo cấu hình phiên bản Elasticsearch, truy vấn k-nearest neighbors (kNN) hoặc kết hợp với lexical search. Thiết kế quy trình cập nhật embedding khi model thay đổi.
- **Hybrid search:** kết hợp tín hiệu từ khóa với tín hiệu ngữ nghĩa và đánh giá lại trên cùng tập truy vấn; chất lượng phụ thuộc dữ liệu, embedding, chuẩn hóa điểm và chiến lược kết hợp.

Vector search không tự thay thế được filter, quyền truy cập hay chất lượng dữ liệu. Một hệ thống có thể cần vừa tìm chính xác mã kỹ thuật vừa tìm ngữ nghĩa cho câu hỏi tự nhiên.

**Mốc đạt:** Có facet đúng ngữ nghĩa, báo cáo phân tích cơ bản và một thí nghiệm so sánh tìm kiếm từ khóa với ngữ nghĩa khi thật sự cần.

### Giai đoạn 6 — Kết nối ứng dụng Java/Spring

Thiết kế luồng tích hợp theo nghiệp vụ:

~~~mermaid
sequenceDiagram
    participant W as Dịch vụ ghi dữ liệu
    participant DB as Database nguồn
    participant O as Outbox/Queue
    participant I as Indexer
    participant ES as Elasticsearch
    participant S as Search API
    participant U as Người dùng
    W->>DB: Lưu bài viết
    DB-->>O: Sự kiện thay đổi đã được ghi bền vững
    I->>O: Nhận sự kiện
    I->>ES: Index/Update/Delete theo source_id
    U->>S: Tìm kiếm
    S->>ES: Query DSL + filter quyền truy cập
    ES-->>S: Hits + aggregations
    S-->>U: Kết quả được phép xem
~~~

Đây là một mô hình đồng bộ bất đồng bộ điển hình, không phải yêu cầu bắt buộc mọi hệ thống phải có outbox. Nếu ghi database nguồn rồi lập chỉ mục trong một bước ứng dụng, hãy nhận diện trường hợp một bên thành công nhưng bên kia thất bại. Outbox, CDC hoặc cơ chế đồng bộ có checkpoint giúp tăng khả năng xử lý lại và đối soát dữ liệu.

Với **Elasticsearch Java API Client**, học khởi tạo client theo phiên bản tương thích, cấu hình kết nối, xác thực, tạo/search/bulk document và xử lý response. Với **Spring Data Elasticsearch**, học entity mapping, repository, template/operations và cách dịch truy vấn; kiểm tra khả năng hỗ trợ của phiên bản Spring Data và Elasticsearch đang dùng trước khi chọn API. Không nên giả định mọi tính năng Query DSL mới nhất đều có cùng API cấp cao trong mọi bản thư viện.

Các tình huống lỗi tối thiểu: timeout, mạng gián đoạn, lỗi mapping, phản hồi bulk thành công một phần, cluster quá tải, thiếu quyền, sự kiện đến sai thứ tự và người dùng search ngay sau khi ghi. Retry phải có giới hạn, backoff và cơ chế idempotent; tránh retry mù quáng các lỗi 4xx mang tính dữ liệu hoặc phân quyền.

**Mốc đạt:** Ứng dụng có API search và indexer riêng rẽ về trách nhiệm, log đủ để truy vết một document từ nguồn đến chỉ mục.

### Giai đoạn 7 — Biến bài thực hành thành hệ thống có thể vận hành

Elasticsearch là hệ thống phân tán. Mỗi index có **primary shard**; **replica shard** giúp tăng khả năng chịu lỗi và có thể phục vụ truy vấn, nhưng không thay thế snapshot. Shard là đơn vị có chi phí quản lý, vì vậy số lượng shard quá lớn ở quy mô nhỏ có thể làm lãng phí tài nguyên.

Những mảng vận hành phải học đồng thời:

| Mảng | Câu hỏi phải trả lời được | Công cụ/khái niệm tiêu biểu |
|---|---|---|
| Dung lượng | Dữ liệu tăng bao nhiêu, shard có quá lớn/nhỏ không? | shard sizing, disk watermarks, capacity planning |
| Hiệu năng | Search chậm vì truy vấn, mapping, GC hay I/O? | slow logs, Search Profile API, thread pools, heap, cache |
| Vòng đời | Dữ liệu cũ chuyển tầng hoặc xóa thế nào? | ILM, rollover, data streams khi phù hợp |
| Độ sẵn sàng | Nếu node rơi, primary/replica ở đâu? | health, allocation, recovery, cluster roles |
| Bảo mật | Ai có quyền xem index, field, document? | TLS, authentication, authorization, roles, API keys |
| Sao lưu | Nếu index bị xóa nhầm hoặc dữ liệu hỏng thì sao? | snapshot repository, snapshot policy, restore drill |
| Quan sát | Khi có sự cố, dấu hiệu cảnh báo đầu tiên là gì? | độ trễ, error rate, indexing lag, heap, disk, rejected tasks |

**Tối ưu có thứ tự:** đo hệ thống trước, khoanh vùng truy vấn và mẫu tải, xem mapping/analyzer, kích thước shard, cấu hình bulk và lượng field được trả về; sau đó mới điều chỉnh phần cứng hoặc tham số JVM. Các ngưỡng cấu hình phụ thuộc phiên bản, workload và tài nguyên; không áp dụng “một con số chuẩn” cho mọi cluster.

**Bảo mật và phục hồi:** Dùng TLS và quyền tối thiểu, bảo vệ dữ liệu nhạy cảm từ lúc ingest đến lúc trả kết quả; giới hạn tài khoản indexer so với tài khoản đọc. Bảo vệ snapshot repository bằng phân quyền độc lập; định kỳ kiểm tra khả năng restore và mục tiêu RPO/RTO. Replication chống một số lỗi phần cứng, còn snapshot giúp phục hồi những kịch bản như xóa nhầm, hỏng logic hoặc khôi phục về thời điểm trước.

**Mốc đạt:** Đã chạy một bài tải phù hợp, có dashboard các chỉ số trọng yếu, quy trình xử lý cluster yellow/red và có biên bản thử restore.

### Giai đoạn 8 — Kiểm thử, triển khai và thay đổi không gián đoạn

Kết thúc hành trình bằng một quy trình triển khai có thể lặp lại:

1. Kiểm tra mapping và analyzer trên tập dữ liệu mẫu đại diện, gồm tiếng Việt có dấu/không dấu nếu sản phẩm yêu cầu.
2. Chạy integration test cho lập chỉ mục, cập nhật, xóa, filter quyền truy cập, sort, pagination và aggregation.
3. Đối soát document giữa nguồn và Elasticsearch: tổng số, mẫu ID, bản ghi thiếu/trùng, sự kiện đồng bộ trễ hoặc lỗi.
4. Đo độ trễ p50/p95/p99, throughput, tỷ lệ lỗi và tài nguyên với tải gần thực tế, bao gồm cả thời điểm bulk indexing.
5. Khi cần đổi mapping không hỗ trợ cập nhật trực tiếp, tạo index mới, reindex/đồng bộ dữ liệu, xác minh chất lượng, rồi chuyển **alias** để ứng dụng đọc index mới với kế hoạch quay lui.
6. Kiểm tra tương thích phiên bản Elasticsearch, Java client và Spring Data trước khi upgrade; thực hành backup và restoration theo hướng dẫn của phiên bản đang chạy.

**Mốc đạt:** Có tài liệu vận hành (runbook), kiểm thử tự động, bộ đánh giá relevance, cảnh báo, snapshot và quy trình triển khai index mới có đường khôi phục.

## 5. Lab đầu tiên: từ document JSON đến kết quả tìm kiếm

Lab này minh họa các mốc ở giai đoạn 1–3, áp dụng trong **môi trường phát triển** đã có Elasticsearch và quyền thao tác. Các request dùng cú pháp Kibana Dev Tools; khi dùng curl hoặc Java client, cần thêm URL máy chủ, HTTPS, xác thực và content type tương ứng.

### Bước 1 — Tạo index với mapping chủ động

~~~http
PUT /knowledge_articles_v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "source_id":    { "type": "keyword" },
      "title":        { "type": "text" },
      "body":         { "type": "text" },
      "category":     { "type": "keyword" },
      "tags":         { "type": "keyword" },
      "status":       { "type": "keyword" },
      "author_id":    { "type": "keyword" },
      "published_at": { "type": "date" }
    }
  }
}
~~~

Ở đây, một primary shard và không có replica chỉ phục vụ lab trên một node; đây **không phải cấu hình khuyến nghị cho production**. Với hệ thống chạy thật, cần xác định số shard và replica theo tải, dung lượng và khả năng chịu lỗi mong muốn.

### Bước 2 — Thêm document và kiểm tra analyzer

~~~http
PUT /knowledge_articles_v1/_doc/article-1024
{
  "source_id": "article-1024",
  "title": "Tối ưu truy vấn Elasticsearch",
  "body": "Giới thiệu filter context, mapping và công cụ profiling.",
  "category": "search",
  "tags": ["elasticsearch", "performance"],
  "status": "published",
  "author_id": "author-17",
  "published_at": "2026-10-15T09:30:00Z"
}

PUT /knowledge_articles_v1/_doc/article-1025
{
  "source_id": "article-1025",
  "title": "Sử dụng Spring Data Elasticsearch",
  "body": "Kết nối ứng dụng Spring Boot, tạo repository và xây dựng API tìm kiếm.",
  "category": "integration",
  "tags": ["spring-data", "elasticsearch"],
  "status": "published",
  "author_id": "author-23",
  "published_at": "2026-10-16T11:00:00Z"
}

POST /knowledge_articles_v1/_analyze
{
  "field": "title",
  "text": "Tìm kiếm toàn văn với Elasticsearch"
}
~~~

Đọc token do Analyze API trả về. Thử những chuỗi có dấu, không dấu và từ chuyên ngành; xác nhận analyzer hiện tại có phù hợp yêu cầu tìm kiếm tiếng Việt hay chưa. Không suy ra rằng hệ thống tự hỗ trợ mọi biến thể tiếng Việt chỉ vì một truy vấn ngắn có kết quả.

Để bản lab có kết quả ổn định ngay sau khi ghi, có thể gọi:

~~~http
POST /knowledge_articles_v1/_refresh
~~~

Trong vận hành bình thường, không nên refresh thủ công sau mỗi document vì có chi phí. Lựa chọn refresh interval hoặc tham số refresh cho tác vụ ghi cần dựa trên nhu cầu nhìn thấy dữ liệu và thông lượng.

### Bước 3 — Tìm kiếm theo mức độ phù hợp và lọc nghiệp vụ

~~~http
GET /knowledge_articles_v1/_search
{
  "track_total_hits": true,
  "size": 10,
  "_source": ["source_id", "title", "category", "published_at"],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "Elasticsearch",
            "fields": ["title^3", "body"]
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "published_at": "desc" }
  ],
  "highlight": {
    "fields": {
      "title": {}
    }
  },
  "aggs": {
    "by_category": {
      "terms": { "field": "category", "size": 10 }
    }
  }
}
~~~

Quan sát các phần trong phản hồi:

- **hits.hits:** document được tìm thấy, trường **_source** được giới hạn theo yêu cầu và **_score** khi phép truy vấn có chấm điểm.
- **highlight:** các mảnh văn bản khớp do bộ highlighter tạo ra, có thể không xuất hiện với mọi kết quả.
- **aggregations.by_category:** số document theo category trong phạm vi query, phục vụ giao diện facet.
- **hits.total:** số document phù hợp; ở đây yêu cầu đếm chính xác bằng track_total_hits.

Thử sửa filter thành category không tồn tại và so sánh kết quả. Thử đổi trường truy vấn từ title sang category bằng term query để thấy sự khác nhau giữa **tìm toàn văn** và **so khớp giá trị chính xác**.

### Bước 4 — Nhập hàng loạt và xử lý lỗi từng mục

Bulk API nhận các dòng **NDJSON** (mỗi JSON nằm trọn trên một dòng; có ký tự xuống dòng cuối payload). Ví dụ:

~~~http
POST /_bulk
{"index":{"_index":"knowledge_articles_v1","_id":"article-1026"}}
{"source_id":"article-1026","title":"Thiết kế mapping","body":"Chọn text và keyword theo nhu cầu truy vấn.","category":"search","tags":["mapping"],"status":"published","author_id":"author-17","published_at":"2026-10-17T00:00:00Z"}
{"index":{"_index":"knowledge_articles_v1","_id":"article-1027"}}
{"source_id":"article-1027","title":"Sao lưu Elasticsearch","body":"Tìm hiểu snapshot và thử khôi phục.","category":"operations","tags":["snapshot"],"status":"published","author_id":"author-31","published_at":"2026-10-18T00:00:00Z"}
~~~

Trong HTTP client thực tế, đặt Content-Type là **application/x-ndjson**. Một phản hồi HTTP thành công không bảo đảm tất cả item thành công: kiểm tra **errors** và từng phần tử của **items**. Cần quyết định idempotency, retry có backoff và cách ghi nhận document không thể lập chỉ mục do dữ liệu hoặc mapping sai.

### Bước 5 — Kiểm chứng vòng đời document

~~~http
GET /knowledge_articles_v1/_doc/article-1024
GET /knowledge_articles_v1/_mapping
GET /knowledge_articles_v1/_stats
DELETE /knowledge_articles_v1/_doc/article-1027
~~~

Xác minh document đã xóa theo ID; sau refresh, kiểm tra nó không còn xuất hiện trong search. Thảo luận vì sao cần chuyển thao tác xóa từ nguồn thành sự kiện xóa trong indexer; nếu chỉ đồng bộ thêm/cập nhật, kết quả tìm kiếm sẽ chứa document đã bị xóa khỏi hệ thống nghiệp vụ.

**Tiêu chí hoàn thành lab:** Tự giải thích được vì sao title là text, category là keyword, filter status không dùng để tính relevance, khi nào refresh ảnh hưởng đến kết quả và vì sao bulk phải kiểm tra từng item.

## 6. Những ranh giới kiến trúc quan trọng

### Elasticsearch và cơ sở dữ liệu nguồn có trách nhiệm khác nhau

Không nên mặc định mọi dữ liệu cần lưu duy nhất trong Elasticsearch. Với hệ thống có giao dịch và nhiều quan hệ nghiệp vụ, database nguồn thường quản lý tính đúng đắn và trạng thái chính thức; Elasticsearch phục vụ chỉ mục tìm kiếm được xây dựng từ nguồn đó. Điều này cho phép tái tạo index khi đổi mapping hay analyzer, nhưng kéo theo yêu cầu đồng bộ, đối soát và khả năng xử lý chậm trễ.

### Mapping có thể là quyết định dài hạn

Một số thay đổi mapping không thể áp dụng trực tiếp cho dữ liệu đã lập chỉ mục theo cách mong muốn. Ví dụ, đổi analyzer của field đã có dữ liệu thường cần index mới và tái lập chỉ mục. Vì vậy nên dùng **versioned indices** và **alias** làm lớp ổn định cho ứng dụng, chẳng hạn ứng dụng truy vấn alias knowledge_articles_read trong khi dữ liệu thực nằm ở knowledge_articles_v1 hoặc knowledge_articles_v2.

### Tìm kiếm có liên quan đến phân quyền

Nếu tài liệu có phạm vi theo tổ chức, nhóm hoặc tác giả, kiến trúc phải bảo đảm user chỉ truy cập document được phép. Khi thiết kế, cần cân nhắc quy tắc phân quyền ở ứng dụng và khả năng kiểm soát tại Elasticsearch. Không hiển thị field nhạy cảm trong **_source**, highlight, aggregation hoặc log khi người dùng không được phép biết nội dung đó.

### Chất lượng từ khóa và vector không thể thay thế quan sát vận hành

Một truy vấn có độ liên quan cao nhưng p95 quá chậm hoặc thường xuyên lỗi vẫn là trải nghiệm tìm kiếm kém. Ngược lại, cluster rất nhanh nhưng trả sai kết quả cũng không đạt yêu cầu. Bộ đo đạc nên cùng lúc theo dõi **chất lượng tìm kiếm**, **độ mới dữ liệu**, **độ trễ** và **độ tin cậy**.

## 7. Tiêu chí tự đánh giá sau mỗi chặng

| Câu hỏi kiểm tra | Bằng chứng cần có |
|---|---|
| Vì sao field này dùng text hay keyword? | Mapping và ít nhất một truy vấn chứng minh quyết định |
| Analyzer xử lý tiếng Việt thế nào? | Kết quả Analyze API và truy vấn thực tế có dấu/không dấu |
| Vì sao document không xuất hiện ngay sau khi ghi? | Giải thích refresh và phép thử ghi rồi search |
| Vì sao kết quả A đứng trước B? | Giải thích query, boost và điểm số trên ví dụ cụ thể |
| Vì sao facet có số đếm như vậy? | Nêu tập dữ liệu đầu vào và phạm vi filter |
| Bulk một phần bị lỗi thì xử lý sao? | Lưu item lỗi, retry có giới hạn, đối soát ID |
| Thay mapping mà không ngừng tìm kiếm bằng cách nào? | Index mới, reindex, xác minh và alias switch |
| Một node mất thì điều gì xảy ra? | Diễn giải phân bổ primary/replica và health |
| Nếu xóa nhầm index thì khôi phục ở đâu? | Snapshot repository và biên bản restore thử nghiệm |
| Chứng minh hệ thống đáp ứng tải bằng cách nào? | Dữ liệu kiểm thử, p95/p99, error rate và thông số môi trường |

Nếu một câu hỏi chưa có bằng chứng, quay lại giai đoạn tương ứng và thực hành trên dữ liệu nhỏ nhưng có thể tái tạo. Mục tiêu là hiểu nguyên nhân, không ghi nhớ tên endpoint.

## 8. Bài tập tổng hợp cuối lộ trình

Xây dựng dịch vụ **Article Search** với một database nguồn, một tiến trình indexer và một Search API trong Java/Spring Boot. Tập dữ liệu nên có trường hợp bài viết trùng từ khóa, bài chưa xuất bản, bài đã bị xóa, truy vấn tiếng Việt, dữ liệu cập nhật đồng thời và một lượng đủ để thử hiệu năng.

**Yêu cầu nghiệm thu:**

1. Có chỉ mục versioned, mapping rõ ràng, ingest theo ID ổn định và quy trình bulk có báo cáo lỗi.
2. Có endpoint tìm kiếm toàn văn, filter, sort, highlight, phân trang và facet; kết quả tuân thủ quyền truy cập.
3. Có bộ đánh giá relevance trước/sau một thay đổi analyzer hoặc boosting, ghi lại kết quả cụ thể.
4. Có một thử nghiệm aggregation và một thử nghiệm vector/semantic search nếu bài toán thật có yêu cầu.
5. Có kiểm thử đồng bộ thêm/sửa/xóa, sự kiện thất bại và dữ liệu tìm kiếm chậm xuất hiện.
6. Có số liệu độ trễ dưới tải, chỉ số cluster/indexing, chính sách snapshot và một lần restore thành công.
7. Có kịch bản tạo index v2, tái lập chỉ mục, chuyển alias và khôi phục khi triển khai lỗi.

Từ bài tập này, người học có thể phát triển hai hướng chuyên sâu: **search engineering** (analysis, relevance, retrieval, vector/hybrid search) và **search operations** (distributed architecture, capacity, lifecycle, security, monitoring, disaster recovery). Năng lực cốt lõi là kết nối hai hướng đó thành một hệ thống tìm kiếm có dữ liệu đúng, kết quả hữu ích và vận hành an toàn.
