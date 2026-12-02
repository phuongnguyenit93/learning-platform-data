# Chia đoạn tài liệu, lưu nguồn và chiến lược cập nhật embedding

## Mục tiêu bài học

Trong chương **Vector và ngữ nghĩa** của module DATABASE_ENGINE_SEARCH_ELASTICSEARCH, tìm kiếm ngữ nghĩa thường bắt đầu từ một kho tài liệu lớn: hướng dẫn, bài viết, hợp đồng, catalog, ticket hỗ trợ hoặc tài liệu kỹ thuật. Mỗi tài liệu có thể dài hơn lượng văn bản mà một mô hình embedding xử lý hiệu quả trong một lần gọi. Vì vậy, hệ thống cần chia tài liệu thành các đoạn nhỏ, lưu quan hệ giữa đoạn và nguồn gốc, rồi duy trì embedding khi nội dung hoặc mô hình thay đổi.

Bài học tập trung vào ba quyết định thiết kế ảnh hưởng trực tiếp tới chất lượng truy xuất và khả năng vận hành:

1. **Chunking:** chia tài liệu thành các đoạn có ngữ cảnh đủ dùng, kích thước phù hợp và ranh giới hợp lý.
2. **Source tracking:** lưu ID, phiên bản, vị trí, tiêu đề, quyền truy cập và dấu vết để từ một chunk có thể quay lại đúng nguồn.
3. **Embedding lifecycle:** tạo, cập nhật, tái tạo và loại bỏ vector theo thay đổi nội dung, thuật toán chia đoạn hoặc mô hình embedding.

Sau bài học, bạn có thể:

- Chọn chiến lược chunking theo cấu trúc tài liệu và bài toán retrieval.
- Phân biệt kích thước chunk, overlap và giới hạn token của embedding model.
- Thiết kế source index và chunk index.
- Lưu metadata đủ để trích dẫn, hiển thị và kiểm tra nguồn.
- Tạo ID chunk ổn định và phát hiện nội dung thay đổi bằng hash.
- Lập kế hoạch cập nhật incremental, xóa chunk cũ và tránh dữ liệu mồ côi.
- Quản lý phiên bản chunker, embedding model, dimensions và preprocessing.
- Tổ chức full re-embedding bằng index mới và alias cutover.
- Xử lý retry, lỗi embedding, cập nhật đồng thời, xóa nguồn và kiểm tra chất lượng.
- Tích hợp quy trình với Java/Spring Data Elasticsearch.

Các ví dụ dùng Elasticsearch REST API trong Kibana Dev Tools. Vector minh họa trong lab chỉ kiểm tra mapping và luồng dữ liệu; chúng không phải embedding có ý nghĩa ngữ nghĩa. Cú pháp vector mapping/query và hành vi lưu source cần được đối chiếu với phiên bản Elasticsearch cùng model provider đang triển khai.

## 1. Vì sao phải chia đoạn tài liệu?

### 1.1. Tài liệu dài và giới hạn của embedding model

Một tài liệu kỹ thuật có thể dài hàng chục trang. Một mô hình embedding chỉ nhận được số token đầu vào tối đa nhất định. Nếu gửi toàn bộ tài liệu vượt giới hạn, request có thể bị từ chối, bị cắt hoặc tạo vector không đại diện cho phần nội dung mong muốn.

Ngay cả khi tài liệu nằm trong giới hạn, một vector duy nhất cho cả tài liệu thường làm mất chi tiết. Một cuốn hướng dẫn có thể chứa phần cài đặt, bảo mật, tối ưu truy vấn và xử lý lỗi. Vector tổng hợp có thể trộn các chủ đề đó vào một biểu diễn chung, khiến truy xuất câu hỏi cụ thể khó chính xác.

Chunking chia nguồn thành các đoạn nhỏ hơn để mỗi vector đại diện cho một đơn vị nội dung có ý nghĩa.

### 1.2. Ví dụ về tài liệu chưa chia đoạn

Giả sử tài liệu elasticsearch-operations.md có các phần:

```text
1. Cài đặt cluster
2. Thiết kế mapping
3. Phân tích văn bản
4. Query DSL
5. Backup và restore
6. Bảo mật
```

Nếu tạo một embedding cho toàn bộ tài liệu, câu hỏi “Làm thế nào khôi phục snapshot?” phải cạnh tranh với nội dung của năm chủ đề khác. Khi chia theo heading, đoạn backup có vector riêng, thường dễ được tìm thấy hơn.

### 1.3. Chunk là đơn vị retrieval, không nhất thiết là đơn vị hiển thị

Một chunk là đơn vị được index và truy xuất. Ứng dụng có thể hiển thị đúng đoạn đã match, một vài câu trước/sau, toàn bộ section chứa đoạn hoặc tài liệu gốc sau khi người dùng mở nguồn.

Không nên mặc định chunk retrieval phải là phần nội dung cuối cùng người dùng nhìn thấy. Hãy lưu metadata đủ để lấy lại section hoặc nguồn lớn hơn khi cần.

### 1.4. Sơ đồ tổng quan

```mermaid
flowchart TD
    A["Nguồn: PDF / HTML / Markdown / DOCX"] --> B["Trích xuất và chuẩn hóa"]
    B --> C["Tách theo cấu trúc"]
    C --> D["Chia thành chunks"]
    D --> E["Gắn source ID, vị trí, phiên bản"]
    E --> F["Tạo embedding cho từng chunk"]
    F --> G["Index chunk + vector + metadata"]
    H["Source registry / object storage"] --> G
    G --> I["Vector hoặc hybrid retrieval"]
    I --> J["Đọc chunk và provenance"]
    J --> K["Hiển thị đoạn + trích dẫn nguồn"]
```

Elasticsearch lưu projection phục vụ tìm kiếm; kho nguồn chuẩn có thể nằm trong object storage, database hoặc một index riêng. Cần giữ một khóa ổn định để nối kết quả retrieval với nguồn gốc.

## 2. Chọn chiến lược Chunking

### 2.1. Fixed-size chunking

Fixed-size chunking chia văn bản theo số token mục tiêu, thường có overlap giữa hai đoạn liền nhau.

Ví dụ minh họa:

```text
Chunk 0: token 0   ───────────────── token 400
Chunk 1:                    token 360 ───────────────── token 760
Chunk 2:                                              token 720 ───────────
                         <--- overlap 40 --->
```

Ưu điểm:
- Dễ triển khai và dự đoán số lượng chunk.
- Kích thước tương đối đồng đều.
- Phù hợp văn bản không có cấu trúc rõ hoặc làm baseline.

Nhược điểm:
- Có thể cắt giữa câu, bảng hoặc đoạn code.
- Một ý tưởng có thể bị chia đôi.
- Ranh giới chunk không phản ánh cấu trúc ngữ nghĩa.

Fixed-size phù hợp khi cần pipeline đơn giản, dữ liệu tương đối đồng nhất hoặc muốn có baseline để benchmark.

### 2.2. Sentence/paragraph chunking

Chiến lược này tách theo câu hoặc đoạn văn, sau đó ghép các đơn vị liên tiếp cho tới khi đạt kích thước mục tiêu.

Ưu điểm:
- Giữ nguyên ranh giới câu/đoạn.
- Dễ đọc và dễ hiển thị.
- Ít cắt đôi ý tưởng hơn fixed-size.

Nhược điểm:
- Độ dài chunk có thể dao động.
- Một đoạn văn quá dài vẫn có thể vượt giới hạn model.
- Chất lượng phụ thuộc bộ tách câu và ngôn ngữ.

Với tiếng Việt, cần thử bộ tách câu trên dấu chấm trong viết tắt, số thập phân, danh sách và nội dung kỹ thuật.

### 2.3. Structure-aware chunking

Structure-aware chunking tận dụng cấu trúc của nguồn:

- Markdown: heading, paragraph, list, code fence, table.
- HTML: title, heading, section, article.
- PDF: trang, heading, paragraph, bảng, vùng văn bản.
- DOCX: heading style, paragraph, table, section.
- Source code: file, class, method, function và comment.

Một quy trình thường dùng:
1. Trích xuất nội dung và cấu trúc.
2. Tách thành section theo heading hoặc node.
3. Ghép các block nhỏ liên tiếp nếu cần.
4. Chia block quá lớn theo paragraph/sentence/token.
5. Giữ metadata về heading, trang, block và offset.

Chiến lược này thường tạo chunk dễ hiểu hơn vì mỗi đoạn có chủ đề tương đối thống nhất.

### 2.4. Semantic chunking

Semantic chunking cố gắng đặt ranh giới tại nơi chủ đề hoặc nội dung chuyển ý. Có thể dùng embedding similarity giữa câu/đoạn liền kề hoặc heuristic theo cấu trúc để phát hiện điểm chuyển chủ đề.

Ưu điểm:
- Có thể giữ các ý liên quan trong cùng chunk.
- Hạn chế đoạn cắt ngang chủ đề.

Đánh đổi:
- Tốn thêm bước xử lý.
- Ngưỡng similarity cần được hiệu chỉnh.
- Khó tái lập nếu model hoặc thuật toán thay đổi.
- Có thể tạo chunk kích thước không đồng đều.

Semantic chunking phù hợp khi chất lượng retrieval quan trọng và có dữ liệu đánh giá để so sánh. Không nên mặc định nó luôn tốt hơn cấu trúc heading hoặc paragraph.

### 2.5. Chunk theo loại nội dung

Một corpus thường có nhiều loại tài liệu. Có thể dùng chiến lược khác nhau:

| Loại nội dung | Cách chia nên thử | Metadata cần giữ |
|---|---|---|
| Tài liệu hướng dẫn | Heading + paragraph | Section path, heading |
| FAQ | Một câu hỏi cùng câu trả lời | FAQ ID, category |
| Hợp đồng | Điều/khoản và tiểu mục | Clause number, page |
| Bài viết | Heading + paragraph | Author, published_at |
| Bảng dữ liệu | Một bảng hoặc nhóm hàng có header | Table ID, header, row range |
| Source code | Class/method/function | File path, symbol, line range |
| Ticket hỗ trợ | Message hoặc nhóm hội thoại | Ticket ID, speaker, timestamp |

Không dùng một chunker duy nhất cho mọi định dạng nếu cấu trúc và mục tiêu retrieval khác nhau rõ rệt.

## 3. Chọn kích thước chunk và overlap

### 3.1. Kích thước tính bằng token

Giới hạn của embedding model được tính theo token, không phải số ký tự. Một đoạn 1.000 ký tự tiếng Việt có thể có số token khác một đoạn 1.000 ký tự tiếng Anh hoặc code.

Hãy dùng tokenizer phù hợp với embedding model để đếm token trước khi gọi model, chặn chunk vượt giới hạn, ước lượng chi phí embedding và đảm bảo các đoạn không bị cắt ngầm.

Nếu không có tokenizer chính xác, hãy dùng ngưỡng an toàn thấp hơn giới hạn model và đo tỷ lệ request bị từ chối.

### 3.2. Không có một kích thước đúng cho mọi corpus

Kích thước chunk ảnh hưởng đồng thời tới:
- Độ tập trung chủ đề của vector.
- Lượng ngữ cảnh có sẵn khi retrieval.
- Số lượng vector và dung lượng index.
- Số chunk phải embedding lại khi nguồn thay đổi.
- Khả năng xếp hạng đúng đoạn chứa câu trả lời.

Chunk quá nhỏ có thể thiếu ngữ cảnh. Chunk quá lớn có thể trộn nhiều ý và khiến câu trả lời cụ thể bị chìm.

Có thể bắt đầu thử nghiệm với vài trăm token mỗi chunk, sau đó benchmark các mức nhỏ/lớn hơn trên tập câu hỏi đại diện. Con số cụ thể phải dựa trên tokenizer, model, loại tài liệu và context budget của ứng dụng.

### 3.3. Overlap là gì?

Overlap là phần token được lặp lại giữa hai chunk liên tiếp. Ví dụ chunk size 400 token và overlap 40 token:

```text
Chunk A: [0 ................................ 399]
Chunk B:                              [360 ................................ 759]
                                        40 token lặp
```

Overlap giúp giữ ngữ cảnh khi một câu hoặc ý tưởng nằm gần ranh giới. Nhưng overlap lớn làm tăng số chunk, số vector, chi phí embedding và khả năng trả về các đoạn gần trùng nhau.

### 3.4. Chọn overlap theo cấu trúc

- Với đoạn văn ngắn, ranh giới theo paragraph có thể không cần overlap.
- Với văn bản dài liên tục, overlap nhỏ có thể giảm mất ngữ cảnh ở biên.
- Với code, giữ nguyên function/method thường hữu ích hơn overlap theo token.
- Với bảng, lặp lại header trong mỗi chunk bảng có thể hữu ích hơn lặp một dải token tùy ý.
- Với hợp đồng, giữ nguyên số điều/khoản và tiêu đề giúp đoạn độc lập hơn.

Tỷ lệ overlap khoảng 10–20% đôi khi được dùng làm điểm bắt đầu thử nghiệm, không phải quy tắc bắt buộc. Hãy đo retrieval quality và chi phí để chọn.

### 3.5. Token budget của RAG

Chunk retrieval không phải toàn bộ context gửi cho LLM. Nếu context window của mô hình sinh là hữu hạn, ứng dụng còn phải dành token cho instructions, câu hỏi người dùng, nhiều chunk được truy xuất, metadata/trích dẫn và phần trả lời sinh ra.

Vì vậy, chunk size và số chunk top-k phải được thiết kế cùng nhau. Một chunk quá lớn có thể chiếm hết context; nhiều chunk quá nhỏ có thể làm mất mạch lập luận.

## 4. Giữ ngữ cảnh và cấu trúc khi chia đoạn

### 4.1. Heading path

Nếu chunk chỉ lưu paragraph mà không giữ heading, đoạn văn có thể trở nên mơ hồ. Ví dụ câu “Thời gian mặc định là 30 giây” không cho biết đang nói về timeout của request, cache hay retry.

Lưu đường dẫn heading:

```json
{
  "heading_path": [
    "Vận hành cluster",
    "Cấu hình client",
    "Timeout"
  ],
  "text": "Thời gian mặc định là 30 giây..."
}
```

Có thể ghép heading vào embedding input:

```text
Vận hành cluster > Cấu hình client > Timeout

Thời gian mặc định là 30 giây...
```

Lưu riêng text để hiển thị nguyên văn và embedding_text để biểu diễn nội dung đã thêm ngữ cảnh. Không ghi đè nội dung nguồn bằng chuỗi đã ghép heading.

### 4.2. Bảng

Khi chia bảng:
- Giữ header cùng mỗi nhóm hàng.
- Không tách một hàng thành hai chunk.
- Lưu số bảng, số trang hoặc hàng bắt đầu/kết thúc.
- Chuyển bảng sang dạng text có cấu trúc dễ embedding và dễ hiển thị.

Ví dụ:

```text
Bảng: HTTP status code

| Code | Ý nghĩa |
| 200 | Thành công |
| 404 | Không tìm thấy |
```

Nếu bảng quá dài, mỗi chunk có thể chứa header cùng một nhóm hàng. Header lặp lại có chủ đích để mỗi chunk vẫn hiểu được ý nghĩa cột.

### 4.3. Code và cấu hình

Không cắt tùy tiện giữa khai báo class và method, YAML block, JSON object, SQL statement hoặc stack trace có nhiều dòng liên quan.

Ưu tiên tách theo symbol hoặc block. Nếu một function quá dài, chia theo vùng logic nhưng lưu symbol, file_path và line_start/line_end.

### 4.4. PDF và vị trí trang

Với PDF, cần giữ:
- Tên tài liệu.
- Page number bắt đầu/kết thúc.
- Section hoặc heading nếu trích xuất được.
- Offset trong văn bản đã chuẩn hóa nếu cần.
- Vị trí bounding box nếu ứng dụng cần highlight chính xác trên trang.

Offset ký tự chỉ có ý nghĩa trong một biểu diễn văn bản cụ thể. Nếu normalize Unicode, bỏ header/footer hoặc sửa khoảng trắng, hãy tính offset trên phiên bản đã lưu hoặc giữ mapping offset từ text đã chuẩn hóa về nguồn gốc.

### 4.5. Ngữ cảnh trước/sau

Một chunk có thể được truy xuất riêng nhưng ứng dụng cần thêm chunk kề bên để giải thích đầy đủ. Lưu chunk_index hoặc quan hệ neighbor để lấy đoạn trước/sau khi cần.

Không nên luôn ghép neighbor vào mọi kết quả retrieval vì điều đó làm tăng token và có thể kéo theo nội dung không liên quan. Chỉ mở rộng khi chunk match cần thêm ngữ cảnh.

## 5. Mô hình lưu Source và Chunk

### 5.1. Tách source khỏi chunk

Một thiết kế dễ quản lý là hai loại record:

- **Source record:** metadata của tài liệu gốc, phiên bản, URI, hash, quyền truy cập và trạng thái xử lý.
- **Chunk record:** đoạn text, vector, vị trí trong nguồn và khóa tham chiếu về source.

Ví dụ quan hệ:

```mermaid
erDiagram
    SOURCE ||--o{ CHUNK : contains
    SOURCE {
        keyword source_id
        keyword source_version
        keyword source_hash
        keyword source_uri
        keyword status
    }
    CHUNK {
        keyword chunk_id
        keyword source_id
        integer chunk_index
        text text
        dense_vector embedding
        keyword source_version
    }
```

Source record thường chỉ có một bản ghi cho mỗi tài liệu hiện hành; chunk index có nhiều document cho một source.

### 5.2. Vì sao không lặp toàn bộ nguồn trong mỗi chunk?

Nếu một tài liệu 5 MB được chia thành 100 chunk, lưu toàn bộ nguồn lặp lại trong 100 document sẽ tăng dung lượng index, chi phí update, payload khi đọc và độ phức tạp đồng bộ.

Thay vào đó, lưu text chunk và metadata cần thiết trong chunk index. Nguồn gốc đầy đủ có thể nằm ở object storage hoặc source index; mỗi chunk giữ source_id và source_version.

### 5.3. Source index

Source index có thể lưu:

| Field | Vai trò |
|---|---|
| source_id | ID ổn định của tài liệu |
| source_version | Phiên bản nội dung |
| source_hash | Hash nội dung chuẩn hóa |
| title | Tiêu đề hiển thị |
| source_uri | Đường dẫn mở nguồn |
| source_type | PDF, HTML, Markdown, DOCX... |
| language | Ngôn ngữ |
| access_groups | Nhóm quyền được đọc |
| chunker_version | Phiên bản thuật toán chia đoạn |
| embedding_model | Model tạo vector |
| embedding_dimensions | Số chiều vector |
| chunk_count | Số chunk đã tạo |
| status | pending, processing, active, failed... |
| updated_at | Thời điểm cập nhật |

Nếu nguồn gốc nằm trong object storage, source_uri nên là khóa hoặc URL nội bộ do backend kiểm soát. Không trả URL truy cập trực tiếp nếu nó bỏ qua authorization.

### 5.4. Chunk index

Chunk index có thể lưu:

| Field | Vai trò |
|---|---|
| _id | ID chunk ổn định |
| source_id | Nối về source |
| source_version | Phiên bản source đã tạo chunk |
| chunk_index | Vị trí chunk trong source |
| text | Nội dung chunk hiển thị |
| embedding_text | Nội dung đưa vào embedding model |
| content_hash | Hash text/embedding input |
| heading_path | Cấu trúc heading |
| page_start, page_end | Vị trí trang |
| char_start, char_end | Offset trong bản text chuẩn hóa |
| chunker_version | Phiên bản chunker |
| embedding_model | Model/revision |
| embedding | Vector |
| access_groups | Metadata quyền để filter retrieval |
| created_at | Thời điểm tạo |

Không nhất thiết mọi corpus đều cần mọi field. Chọn metadata dựa trên nhu cầu citation, update, filter và audit.

### 5.5. Denormalize metadata cần thiết

Khi truy xuất vector, ứng dụng thường cần filter theo tenant, access group, language hoặc source type trước khi lấy top-k. Nếu metadata chỉ nằm trong source index, một truy vấn vector ở chunk index không tự join sang source index như quan hệ SQL.

Vì vậy, thường nên denormalize những metadata lọc cần thiết vào từng chunk, ví dụ tenant_id, access_groups, language, status. Source index vẫn là nơi quản lý chuẩn; chunk metadata là bản sao phục vụ truy vấn và phải được đồng bộ khi quyền hoặc trạng thái nguồn thay đổi.

### 5.6. Join field và parent-child

Elasticsearch hỗ trợ quan hệ parent-child bằng join field trong một index và routing theo parent. Tuy nhiên, parent-child có chi phí truy vấn và vận hành cao hơn mô hình document độc lập.

Đối với vector retrieval, cách thường đơn giản hơn là:
- Index chunk như document độc lập.
- Lưu source_id để nối nguồn.
- Denormalize metadata filter vào chunk.
- Lấy source record hoặc file gốc ở bước sau.

Dùng parent-child khi quan hệ cần thiết và đã benchmark; không chọn chỉ vì dữ liệu có quan hệ cha-con về mặt nghiệp vụ.

## 6. Mapping cho Chunk và Vector

### 6.1. Mapping cơ bản

Một chunk index có thể khai báo:

```http
PUT /knowledge-chunks-v1
{
  "mappings": {
    "properties": {
      "source_id": { "type": "keyword" },
      "source_version": { "type": "keyword" },
      "chunk_index": { "type": "integer" },
      "title": { "type": "text" },
      "heading_path": { "type": "keyword" },
      "text": { "type": "text" },
      "embedding_text": { "type": "text", "index": false },
      "content_hash": { "type": "keyword" },
      "chunker_version": { "type": "keyword" },
      "embedding_model": { "type": "keyword" },
      "access_groups": { "type": "keyword" },
      "page_start": { "type": "integer" },
      "page_end": { "type": "integer" },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

dims 3 chỉ dùng cho lab minh họa. Production phải khai báo số chiều đúng với model embedding. Không thể dùng vector có số chiều khác mapping đã khai báo.

Tùy phiên bản Elasticsearch, tùy chọn dense_vector, kiểu lưu source và thuật toán ANN có thể khác. Đọc tài liệu đúng phiên bản trước khi chốt mapping.

### 6.2. Vì sao phải lưu model và dimensions?

Hai embedding model có thể tạo vector khác số chiều hoặc không gian biểu diễn khác nhau. Ngay cả khi cùng số chiều, vector từ hai model/revision không mặc nhiên tương thích để so sánh cosine/dot product.

Mỗi chunk cần biết model và revision đã tạo vector, số chiều, cách normalize hoặc preprocessing, phiên bản chunker và embedding input template.

Không trộn vector từ nhiều model vào cùng một field rồi so sánh trực tiếp như cùng một không gian vector.

### 6.3. Similarity và chuẩn hóa vector

Một số metric thường gặp:
- Cosine similarity: so sánh hướng vector.
- Dot product: tích vô hướng; ý nghĩa phụ thuộc chuẩn hóa và model.
- L2 distance: khoảng cách Euclidean.

Chọn metric theo model và cách vector được tạo. Không tự normalize vector nếu model/provider đã quy định cách sử dụng khác. Với dot product, việc chuẩn hóa có thể thay đổi ranking; hãy theo đúng hướng dẫn của model.

### 6.4. Vector không thay thế text

Giữ text của chunk ngay cả khi vector đã được index. Text cần cho hiển thị kết quả, LLM context trong RAG, citation, debug retrieval và tái tạo embedding nếu cần.

Vector không thể đảo ngược thành câu gốc một cách đáng tin cậy. Nếu chỉ lưu vector, bạn sẽ mất nội dung để giải thích và kiểm tra kết quả.

### 6.5. _source và vector storage

Không nên giả định vector luôn được trả về giống field text trong _source. Hành vi lưu/loại vector khỏi _source, truy xuất vector qua fields API và các tùy chọn source có thể phụ thuộc phiên bản/cấu hình Elasticsearch.

Ứng dụng nên lưu text nguồn và metadata độc lập; chỉ đọc vector khi thực sự cần. Nếu cần tái tạo vector, hãy dùng embedding_text cùng model version thay vì phụ thuộc vào việc lấy lại vector từ search response.

## 7. Định danh Chunk và Provenance

### 7.1. ID ổn định

ID chunk cần xác định được source và vị trí/version. Một quy tắc đơn giản:

```text
chunk_id = source_id + ":" + source_version + ":" + chunk_index
```

Ví dụ:

```text
manual-42:v3:000
manual-42:v3:001
manual-42:v3:002
```

ID ổn định giúp retry indexing mà không tạo bản sao, ghi đè đúng chunk khi xử lý lại cùng version, xóa tất cả chunk của một version và phát hiện chunk còn sót sau khi source giảm số đoạn.

Không dùng thứ tự kết quả vector search làm ID; thứ tự ranking có thể thay đổi theo query.

### 7.2. ID dựa trên hash

Có thể tạo ID bằng hash từ source_id, source_version và chunk_index, hoặc từ content hash. Hash giúp ID ngắn và tránh ký tự đặc biệt, nhưng cần lưu các thành phần gốc trong field để debug.

Nếu dùng content hash làm ID, hai đoạn giống hệt ở vị trí khác nhau có thể bị gộp ngoài ý muốn. Chỉ dùng cách đó nếu deduplicate cross-source là chủ đích.

### 7.3. Source version và content hash

source_version xác định bản nguồn được xử lý. source_hash xác định nội dung chuẩn hóa đã xử lý.

Hash nên được tính trên biểu diễn đã thống nhất:
- Byte gốc nếu cần phát hiện mọi thay đổi file.
- Text đã trích xuất/normalize nếu cần phát hiện thay đổi nội dung retrieval.
- embedding_text nếu cần xác định vector có phải tạo lại không.

Có thể lưu nhiều hash với mục đích riêng: binary_hash, normalized_text_hash, embedding_input_hash.

### 7.4. Provenance cho citation

Để trích dẫn chính xác, mỗi chunk nên giữ source ID/version, title, source URI, page range nếu có, heading path, offset hoặc line range và chunk index.

Khi người dùng yêu cầu nguồn, ứng dụng có thể hiển thị tiêu đề, section, trang và liên kết tới đúng tài liệu. Không chỉ trả chunk text mà thiếu thông tin để truy nguyên.

### 7.5. Offset và chuẩn hóa Unicode

Nếu text được normalize (ví dụ chuẩn hóa Unicode, bỏ header/footer, gộp whitespace), offset của chunk có thể không còn tương ứng trực tiếp với byte hoặc vị trí trong file gốc.

Hãy định nghĩa rõ offset đo trên byte của file gốc, ký tự trong extracted text, ký tự trong normalized text hay token sequence. Đặt tên field thể hiện rõ quy ước, ví dụ normalized_char_start. Nếu cần highlight nguyên bản PDF/HTML, lưu mapping vị trí hoặc thông tin trang/bounding box từ parser.

## 8. Embedding Lifecycle và các loại thay đổi

### 8.1. Những gì làm embedding trở nên stale?

Embedding của chunk cần được tạo lại khi một trong các thành phần ảnh hưởng tới embedding input thay đổi:

- Nội dung chunk thay đổi.
- Chunk boundary thay đổi do chunker update.
- Heading/context prefix được thêm hoặc sửa.
- Preprocessing/normalization thay đổi.
- Embedding model hoặc revision thay đổi.
- Dimension hoặc similarity strategy thay đổi theo model mới.

Không cần tạo lại vector nếu chỉ metadata hiển thị thay đổi và embedding_input_hash không đổi, trừ khi metadata đó cũng được đưa vào embedding input.

### 8.2. Ma trận thay đổi

| Thay đổi | Có cần re-embed? | Hành động |
|---|---|---|
| Chỉ đổi URL hiển thị | Thường không | Cập nhật metadata |
| Chỉ đổi access group | Không | Đồng bộ ACL trên mọi chunk |
| Đổi title nhưng title không nằm trong embedding input | Không | Cập nhật title |
| Đổi heading prefix trong embedding input | Có | Tạo vector mới cho chunk liên quan |
| Sửa một đoạn nội dung | Có cho chunk bị ảnh hưởng | Re-chunk hoặc xác định chunk thay đổi |
| Đổi chunk size/overlap | Có | Chạy chunker mới và re-embed chunks mới |
| Đổi tokenizer/normalization | Có nếu embedding input thay đổi | Tạo phiên bản xử lý mới |
| Đổi model/revision | Có | Re-embed theo model mới |
| Đổi dimensions | Có và thường cần mapping/index mới | Tạo index tương thích dimensions mới |
| Xóa nguồn | Không cần re-embed | Xóa source và mọi chunk liên quan |

### 8.3. Phiên bản hóa pipeline

Nên lưu các version rõ ràng:

```json
{
  "extractor_version": "pdf-extract-v2",
  "normalizer_version": "normalize-v3",
  "chunker_version": "heading-token-v4",
  "embedding_model": "embedding-model-name",
  "embedding_model_revision": "2026-01",
  "embedding_dimensions": 768,
  "embedding_template_version": "template-v2"
}
```

Tên model/revision trong ví dụ chỉ minh họa. Hãy lưu định danh chính xác do provider cung cấp và cấu hình thực tế.

Version metadata giúp tái tạo pipeline, phân biệt chunk cũ/mới, điều tra chất lượng retrieval, lập kế hoạch re-embedding và tránh trộn vector không tương thích.

## 9. Cập nhật Incremental cho một Source

### 9.1. Quy trình cơ bản

Khi một tài liệu thay đổi:
1. Nhận sự kiện update và xác thực source.
2. Tải bản nguồn mới.
3. Trích xuất và normalize.
4. Tính source hash.
5. Nếu nội dung xử lý không đổi, chỉ cập nhật metadata cần thiết.
6. Nếu nội dung đổi, chunk lại.
7. So sánh chunk/hash để xác định phần cần embedding.
8. Tạo embedding cho chunk mới/thay đổi.
9. Index chunk mới với source_version mới.
10. Kiểm tra số chunk và trạng thái.
11. Chuyển source manifest sang version mới.
12. Dọn chunk version cũ sau khi không còn cần thiết.

### 9.2. Incremental theo chunk hash

Nếu chunker tạo các chunk ổn định và một phần tài liệu không đổi, có thể so sánh embedding_input_hash để tái sử dụng vector của chunk không đổi.

Tuy nhiên, thay đổi ở đầu tài liệu có thể làm dịch vị trí các chunk phía sau nếu ID dựa trên index. Khi đó, nhiều chunk có thể đổi ID dù nội dung tương tự. Có thể cân nhắc stable section ID + local chunk index, hash nội dung cùng heading path, diff theo block trước khi chunk hoặc reuse vector theo content hash khi embedding input giống hệt.

Không tái sử dụng vector chỉ vì text nhìn gần giống nếu model input hoặc version khác.

### 9.3. Xóa chunk cũ sau khi tài liệu ngắn lại

Ví dụ phiên bản trước có 10 chunk, phiên bản mới còn 7. Nếu chỉ ghi đè chunk 0–6, chunk 7–9 sẽ còn trong index và có thể tiếp tục xuất hiện trong retrieval.

Phải có bước loại bỏ các chunk thuộc version cũ hoặc xác định chính xác ID không còn tồn tại. Version ID riêng giúp xóa có phạm vi và dễ kiểm tra hơn.

### 9.4. Delete by query

Có thể xóa chunk theo source và version:

```http
POST /knowledge-chunks-v1/_delete_by_query
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "source_id": "manual-42" } },
        { "term": { "source_version": "v1" } }
      ]
    }
  }
}
```

Đây là ví dụ thao tác xóa; cần kiểm tra query và số lượng document trước khi chạy. Với tập lớn, Delete By Query có thể tốn tài nguyên và chạy theo batch. Không dùng query chỉ có source_id nếu mục tiêu là xóa một version cụ thể.

### 9.5. Tính idempotent

Một job update có thể được retry sau timeout. Thiết kế idempotent nghĩa là chạy lại cùng source version không tạo thêm chunk trùng hoặc làm sai trạng thái.

Các biện pháp:
- Deterministic chunk ID.
- Ghi rõ source_version.
- Dùng index action với _id ổn định để ghi đè cùng chunk.
- Lưu trạng thái job và hash đầu vào.
- Chỉ chuyển source manifest active sau khi đủ chunk.
- Retry theo chunk lỗi thay vì chạy lại toàn bộ khi không cần.

## 10. Chiến lược thay đổi nội dung an toàn

### 10.1. Delete-then-insert

Cách đơn giản:
1. Xóa chunk cũ của source.
2. Index chunk mới.
3. Cập nhật source metadata.

Ưu điểm là dễ hiểu và không có duplicate lâu dài. Nhược điểm là có khoảng thời gian không tìm thấy source trong khi đang xử lý, và lỗi giữa chừng có thể khiến source mất khỏi retrieval.

Phù hợp với corpus nhỏ, thời gian cập nhật ít quan trọng hoặc có thể chấp nhận khoảng trống.

### 10.2. Insert-then-delete

Cách khác:
1. Index chunk mới.
2. Refresh/kiểm tra.
3. Chuyển ứng dụng sang version mới hoặc đánh dấu version mới active.
4. Xóa chunk cũ.

Ưu điểm là có thể tránh khoảng trống. Nhược điểm là trong thời gian chuyển đổi, cả hai version có thể tồn tại và cần filter chính xác để không trả kết quả trùng.

Không chỉ index chunk mới rồi lập tức query tất cả; nếu query không filter version, kết quả có thể chứa cả nội dung cũ và mới.

### 10.3. Source manifest và active version

Source record có thể giữ active_version. Backend đọc manifest để biết version nào đang được phép truy xuất.

Ví dụ source manifest:

```json
{
  "source_id": "manual-42",
  "active_version": "v3",
  "status": "active",
  "chunk_count": 8
}
```

Khi query một source cụ thể, backend có thể filter theo version đang active. Với vector search trên nhiều source, việc lấy danh sách version active và truyền filter có thể phức tạp khi corpus lớn. Cần thiết kế manifest/cache hoặc chiến lược index phù hợp, không giả định Elasticsearch tự join active_version của source vào mọi vector query.

### 10.4. Hai pha với generation

Một cách quản lý:
- Pha 1: tạo generation mới, index toàn bộ chunk cho generation đó.
- Pha 2: kiểm tra số lượng, metadata, vector và chất lượng; sau đó chuyển traffic sang generation mới.
- Dọn generation cũ khi không còn reader.

Generation giúp rollback và kiểm tra trước cutover. Nó có thể được biểu diễn bằng index riêng, alias hoặc field version tùy quy mô.

### 10.5. Full index rebuild và alias swap

Khi đổi model hoặc dimensions, tạo index mới là lựa chọn an toàn và dễ rollback:

```mermaid
flowchart TD
    A["knowledge-chunks-v1 đang phục vụ"] --> B["Tạo knowledge-chunks-v2"]
    B --> C["Re-chunk / re-embed corpus"]
    C --> D["Kiểm tra counts, mapping, sample retrieval"]
    D --> E["Atomic alias swap"]
    E --> F["Traffic đọc chuyển sang v2"]
    F --> G["Giữ v1 trong thời gian rollback"]
    G --> H["Xóa v1 khi hết thời hạn giữ"]
```

Alias swap có thể đổi index đích trong một thao tác cluster state:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "knowledge-chunks-v1",
        "alias": "knowledge-chunks-read"
      }
    },
    {
      "add": {
        "index": "knowledge-chunks-v2",
        "alias": "knowledge-chunks-read"
      }
    }
  ]
}
```

Nếu alias chưa tồn tại, điều chỉnh request theo trạng thái thực tế. Thao tác alias cần quyền phù hợp. Không xóa index cũ ngay sau cutover; giữ một khoảng rollback đã xác định.

### 10.6. Đồng bộ write trong lúc rebuild

Nếu nguồn tiếp tục thay đổi khi đang rebuild toàn corpus, snapshot ban đầu có thể nhanh chóng lỗi thời. Cần một chiến lược đồng bộ:
- Tạm dừng cập nhật trong thời gian ngắn nếu nghiệp vụ cho phép.
- Ghi lại change log/event từ thời điểm snapshot rồi replay vào index mới.
- Dual-write sang index cũ và mới trong giai đoạn chuyển đổi, có cơ chế retry/đối soát.
- Chụp snapshot, rebuild, replay các event phát sinh, xác minh rồi cutover.

Không dựa vào một lần export nguồn nếu hệ thống có cập nhật liên tục mà không có change capture.

## 11. Xử lý lỗi và tính nhất quán

### 11.1. Embedding là tác vụ bất đồng bộ

Tạo embedding có thể gọi model service bên ngoài, tốn thời gian và có rate limit. Không nên chặn toàn bộ request cập nhật tài liệu cho tới khi hàng trăm chunk được embed nếu nghiệp vụ không yêu cầu đồng bộ tức thời.

Một pipeline bất đồng bộ có thể gồm event nhận source change, job extraction/chunking, queue embedding batches, bulk indexing, validation, activation và cleanup.

### 11.2. Retry và dead-letter queue

Retry cho lỗi tạm thời:
- Timeout.
- Rate limit.
- Lỗi kết nối.
- Provider tạm thời unavailable.

Không retry vô hạn cho lỗi vĩnh viễn:
- Input vượt token limit.
- Mapping sai dimensions.
- Dữ liệu không parse được.
- Model không tồn tại hoặc không được phép gọi.

Ghi nhận chunk ID, source version, model version, attempt count và lỗi cuối. Chuyển tác vụ không thể phục hồi vào dead-letter queue để điều tra.

### 11.3. Batch và concurrency

Batch embedding giúp giảm overhead, nhưng batch quá lớn có thể vượt token/request limit hoặc tăng latency. Chọn số chunk mỗi batch, tổng token mỗi batch, concurrency theo quota provider, retry delay/backoff và giới hạn queue để tránh backlog tăng vô hạn.

Theo dõi chi phí theo source và model để phát hiện một tài liệu bất thường tạo ra hàng nghìn chunk.

### 11.4. Bulk indexing errors

Bulk API có thể trả HTTP 200 nhưng một số item thất bại. Luôn kiểm tra errors và từng items[].

Chỉ đánh dấu source active khi:
- Tất cả chunk mong đợi đã được index thành công.
- Mỗi chunk có vector đúng dimensions.
- Source/version/chunker/model metadata đúng.
- Số lượng chunk thực tế khớp manifest.
- Các lỗi đã được retry hoặc ghi nhận rõ.

### 11.5. Cập nhật đồng thời

Hai job có thể cùng xử lý một source. Nếu job cũ hoàn thành sau job mới, nó có thể ghi đè manifest hoặc kích hoạt version lỗi thời.

Giải pháp:
- Dùng source version tăng đơn điệu hoặc revision từ hệ thống nguồn.
- Chỉ activate nếu version job vẫn là version mới nhất.
- Dùng optimistic concurrency control khi cập nhật manifest.
- Khóa theo source ID hoặc serialize job theo partition.
- Dọn generation không active sau khi xác nhận không còn reader.

### 11.6. Xóa nguồn

Khi tài liệu bị xóa hoặc thu hồi quyền:
1. Đánh dấu source là deleted/disabled ngay trong registry.
2. Đảm bảo retrieval filter loại nguồn đó.
3. Xóa các chunk liên quan.
4. Xóa cache và bản sao liên quan nếu có.
5. Ghi audit event.

Nếu việc xóa vật lý bất đồng bộ, bước đánh dấu disabled phải đủ nhanh để tài liệu không tiếp tục xuất hiện trong kết quả tìm kiếm.

## 12. Thực hành: lập chỉ mục source và chunks

Bài lab dùng Kibana Dev Tools Console. Tạo hai index riêng:
- es-lab-sources-007: metadata nguồn.
- es-lab-chunks-007: các đoạn tài liệu cùng vector minh họa.

Kiểm tra trước khi tạo:

```http
HEAD /es-lab-sources-007
HEAD /es-lab-chunks-007
```

Nếu index đã tồn tại, chọn tên mới và thay nhất quán trong mọi request. Không xóa hoặc ghi đè index chứa dữ liệu khác.

### 12.1. Tạo source index

```http
PUT /es-lab-sources-007
{
  "mappings": {
    "properties": {
      "source_id": { "type": "keyword" },
      "source_version": { "type": "keyword" },
      "source_hash": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": { "keyword": { "type": "keyword" } }
      },
      "source_uri": { "type": "keyword", "index": false },
      "source_type": { "type": "keyword" },
      "language": { "type": "keyword" },
      "access_groups": { "type": "keyword" },
      "chunker_version": { "type": "keyword" },
      "embedding_model": { "type": "keyword" },
      "chunk_count": { "type": "integer" },
      "status": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Trong ví dụ, source_uri không được index để tránh tìm kiếm theo URL. Backend vẫn có thể quản lý đường dẫn nguồn; tùy nhu cầu có thể lưu ở registry riêng hoặc cấu hình mapping phù hợp.

### 12.2. Tạo chunk index

```http
PUT /es-lab-chunks-007
{
  "mappings": {
    "properties": {
      "source_id": { "type": "keyword" },
      "source_version": { "type": "keyword" },
      "chunk_index": { "type": "integer" },
      "title": { "type": "text" },
      "heading_path": { "type": "keyword" },
      "text": { "type": "text" },
      "embedding_text": { "type": "text", "index": false },
      "content_hash": { "type": "keyword" },
      "chunker_version": { "type": "keyword" },
      "embedding_model": { "type": "keyword" },
      "access_groups": { "type": "keyword" },
      "page_start": { "type": "integer" },
      "page_end": { "type": "integer" },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

Số chiều 3 chỉ dùng để dễ đọc fixture. Production phải dùng dimensions thực của embedding model.

### 12.3. Tạo source metadata

```http
PUT /es-lab-sources-007/_doc/manual-42
{
  "source_id": "manual-42",
  "source_version": "v1",
  "source_hash": "sha256-source-v1",
  "title": "Elasticsearch Operations Manual",
  "source_uri": "s3://knowledge/manual-42-v1.pdf",
  "source_type": "pdf",
  "language": "vi",
  "access_groups": ["engineering"],
  "chunker_version": "heading-token-v1",
  "embedding_model": "demo-embedding-3d",
  "chunk_count": 3,
  "status": "processing",
  "updated_at": "2026-11-29T08:00:00Z"
}
```

URI và hash chỉ là dữ liệu giả lập. Trong hệ thống thật, dùng URI do backend quản lý và hash tính từ nội dung thực.

### 12.4. Index ba chunks với ID xác định

Dữ liệu dưới đây minh họa một nguồn có ba đoạn. Vector là số giả lập, chỉ để kiểm tra mapping và luồng index.

```http
POST /es-lab-chunks-007/_bulk
{"index":{"_id":"manual-42:v1:000"}}
{"source_id":"manual-42","source_version":"v1","chunk_index":0,"title":"Elasticsearch Operations Manual","heading_path":["Cluster","Installation"],"text":"Cài đặt cluster Elasticsearch và kiểm tra trạng thái node trước khi đưa dịch vụ vào sử dụng.","embedding_text":"Cluster > Installation\nCài đặt cluster Elasticsearch và kiểm tra trạng thái node trước khi đưa dịch vụ vào sử dụng.","content_hash":"sha256-c0-v1","chunker_version":"heading-token-v1","embedding_model":"demo-embedding-3d","access_groups":["engineering"],"page_start":1,"page_end":1,"embedding":[0.12,0.21,0.31]}
{"index":{"_id":"manual-42:v1:001"}}
{"source_id":"manual-42","source_version":"v1","chunk_index":1,"title":"Elasticsearch Operations Manual","heading_path":["Cluster","Snapshots"],"text":"Tạo snapshot repository, lập lịch snapshot và kiểm tra trạng thái snapshot trước khi restore.","embedding_text":"Cluster > Snapshots\nTạo snapshot repository, lập lịch snapshot và kiểm tra trạng thái snapshot trước khi restore.","content_hash":"sha256-c1-v1","chunker_version":"heading-token-v1","embedding_model":"demo-embedding-3d","access_groups":["engineering"],"page_start":2,"page_end":2,"embedding":[0.22,0.18,0.41]}
{"index":{"_id":"manual-42:v1:002"}}
{"source_id":"manual-42","source_version":"v1","chunk_index":2,"title":"Elasticsearch Operations Manual","heading_path":["Security","Access control"],"text":"Phân quyền người dùng theo role và chỉ cấp quyền index cần thiết cho từng service.","embedding_text":"Security > Access control\nPhân quyền người dùng theo role và chỉ cấp quyền index cần thiết cho từng service.","content_hash":"sha256-c2-v1","chunker_version":"heading-token-v1","embedding_model":"demo-embedding-3d","access_groups":["engineering","security"],"page_start":3,"page_end":3,"embedding":[0.31,0.14,0.25]}
```

Kiểm tra errors: false và từng bulk item. Nếu có item lỗi, sửa trước khi chuyển source sang trạng thái active.

### 12.5. Refresh và kiểm tra số lượng

```http
POST /es-lab-sources-007/_refresh
POST /es-lab-chunks-007/_refresh

GET /es-lab-sources-007/_count
GET /es-lab-chunks-007/_count
```

Expected:
- Source index: 1 document.
- Chunk index: 3 documents.
- Mọi chunk có source_id=manual-42 và source_version=v1.

Sau khi xác nhận đủ ba chunk và không có bulk item lỗi, mới chuyển source sang active:

```http
POST /es-lab-sources-007/_update/manual-42
{
  "doc": {
    "status": "active"
  }
}
```

### 12.6. Tìm tất cả chunk của một source

```http
GET /es-lab-chunks-007/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        { "term": { "source_id": "manual-42" } },
        { "term": { "source_version": "v1" } }
      ]
    }
  },
  "sort": [
    { "chunk_index": "asc" }
  ]
}
```

Kết quả phải có chunk 0, 1, 2 theo thứ tự. Ứng dụng có thể dùng source_id để lấy metadata nguồn và page_start/heading_path để tạo citation.

### 12.7. Lọc theo quyền truy cập

Một truy vấn retrieval phải áp dụng ACL filter trên chunk documents:

```http
GET /es-lab-chunks-007/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        { "term": { "source_id": "manual-42" } },
        { "term": { "access_groups": "engineering" } }
      ]
    }
  }
}
```

Trong production, access group phải được xác định từ identity đã xác thực ở backend. Không nhận tùy ý giá trị access_groups từ client và dùng nó làm quyền quyết định.

### 12.8. Cập nhật source sang v2

Giả sử tài liệu được sửa: section cài đặt được cập nhật, section snapshot không đổi, và nội dung bảo mật được mở rộng. Để đơn giản hóa lab, tạo ba chunk mới cho version v2 với ID mới.

Trước tiên index chunk v2:

```http
POST /es-lab-chunks-007/_bulk
{"index":{"_id":"manual-42:v2:000"}}
{"source_id":"manual-42","source_version":"v2","chunk_index":0,"title":"Elasticsearch Operations Manual","heading_path":["Cluster","Installation"],"text":"Cài đặt cluster Elasticsearch, cấu hình discovery và xác minh health của node trước khi mở traffic.","embedding_text":"Cluster > Installation\nCài đặt cluster Elasticsearch, cấu hình discovery và xác minh health của node trước khi mở traffic.","content_hash":"sha256-c0-v2","chunker_version":"heading-token-v1","embedding_model":"demo-embedding-3d","access_groups":["engineering"],"page_start":1,"page_end":1,"embedding":[0.13,0.23,0.33]}
{"index":{"_id":"manual-42:v2:001"}}
{"source_id":"manual-42","source_version":"v2","chunk_index":1,"title":"Elasticsearch Operations Manual","heading_path":["Cluster","Snapshots"],"text":"Tạo snapshot repository, lập lịch snapshot, kiểm tra trạng thái và thử restore trên môi trường xác minh.","embedding_text":"Cluster > Snapshots\nTạo snapshot repository, lập lịch snapshot, kiểm tra trạng thái và thử restore trên môi trường xác minh.","content_hash":"sha256-c1-v2","chunker_version":"heading-token-v1","embedding_model":"demo-embedding-3d","access_groups":["engineering"],"page_start":2,"page_end":2,"embedding":[0.24,0.19,0.42]}
{"index":{"_id":"manual-42:v2:002"}}
{"source_id":"manual-42","source_version":"v2","chunk_index":2,"title":"Elasticsearch Operations Manual","heading_path":["Security","Access control"],"text":"Phân quyền theo role, nguyên tắc least privilege và rà soát quyền index của từng service.","embedding_text":"Security > Access control\nPhân quyền theo role, nguyên tắc least privilege và rà soát quyền index của từng service.","content_hash":"sha256-c2-v2","chunker_version":"heading-token-v1","embedding_model":"demo-embedding-3d","access_groups":["engineering","security"],"page_start":3,"page_end":3,"embedding":[0.32,0.15,0.27]}
```

Refresh và kiểm tra v2 có đủ ba chunk trước khi kích hoạt:

```http
POST /es-lab-chunks-007/_refresh
GET /es-lab-chunks-007/_count
```

Tổng chunk tạm thời là 6: ba chunk v1 và ba chunk v2. Đây là trạng thái chuyển tiếp có chủ đích.

### 12.9. Chuyển source manifest sang v2

Sau khi xác minh chunk v2, cập nhật source record:

```http
POST /es-lab-sources-007/_update/manual-42
{
  "doc": {
    "source_version": "v2",
    "source_hash": "sha256-source-v2",
    "chunk_count": 3,
    "status": "active",
    "updated_at": "2026-11-29T09:00:00Z"
  }
}
```

Trong ứng dụng, đọc active source_version từ manifest rồi thêm điều kiện source_version=v2 khi truy vấn source này. Với truy vấn toàn corpus, cần một chiến lược quản lý active version có thể áp dụng hiệu quả; một document source không tự join vào mọi vector query.

### 12.10. Xóa version cũ sau khi chuyển

Khi không còn request nào cần v1:

```http
POST /es-lab-chunks-007/_delete_by_query
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "source_id": "manual-42" } },
        { "term": { "source_version": "v1" } }
      ]
    }
  }
}
```

Refresh và đếm lại:

```http
POST /es-lab-chunks-007/_refresh
GET /es-lab-chunks-007/_count
```

Expected chunk count trở về 3; cả ba chunk còn lại thuộc v2. Nếu count khác 3, kiểm tra bulk errors, delete-by-query response và version filter.

### 12.11. Tạo read alias cho chunk index

Trong production, ứng dụng có thể đọc qua alias thay vì tên index vật lý:

```http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "es-lab-chunks-007",
        "alias": "knowledge-chunks-read"
      }
    }
  ]
}
```

Sau đó query alias:

```http
GET /knowledge-chunks-read/_count
```

Alias giúp đổi index vật lý mà không phải thay tên trong mọi client. Với full re-embedding, tạo index generation mới, nạp và xác minh, rồi đổi alias bằng một request remove/add.

## 13. Tổ chức Full Re-embedding

### 13.1. Khi nào cần rebuild toàn bộ?

Full re-embedding thường cần khi chuyển sang embedding model mới, model revision thay đổi không tương thích, dimensions thay đổi, similarity/indexing strategy thay đổi, chunker thay đổi đáng kể hoặc preprocessing/embedding template thay đổi trên toàn corpus.

Nếu chỉ sửa một source, incremental update thường rẻ hơn.

### 13.2. Tạo index generation mới

Ví dụ:
- knowledge-chunks-v1: model cũ, dimensions 768.
- knowledge-chunks-v2: model mới, dimensions 1024.

Tạo mapping mới với dimensions đúng. Không cố index vector 1024 chiều vào field 768 chiều.

### 13.3. Rebuild và xác minh

Trước cutover:
- Đếm source được xử lý và chunk được tạo.
- Kiểm tra lỗi embedding và bulk indexing.
- Kiểm tra dimensions trên sample.
- So sánh retrieval trên tập query đánh giá.
- Kiểm tra filter ACL, language, tenant.
- Kiểm tra latency, memory và dung lượng.
- Xác nhận source version mới nhất đã được replay.

### 13.4. Alias cutover và rollback

Alias cho phép chuyển reader sang index mới bằng thao tác metadata. Giữ index cũ trong khoảng rollback; nếu phát hiện vấn đề, đổi alias về index cũ.

Alias cutover không tự giải quyết dual-write. Cần xử lý event phát sinh trong lúc rebuild và bảo đảm write target sau cutover được cập nhật đúng.

### 13.5. Dọn index cũ

Chỉ xóa index cũ sau khi thời gian rollback kết thúc, không còn reader sử dụng index cũ, snapshot/backup phù hợp đã được xác nhận nếu cần, chất lượng index mới ổn định và các job đồng bộ/alias đã được kiểm tra.

## 14. Chất lượng Chunk và Embedding

### 14.1. Đánh giá retrieval, không chỉ kiểm tra index

Index thành công không chứng minh chunking tốt. Cần một tập câu hỏi có relevance labels hoặc kết quả mong đợi.

Đo:
- Recall@k: có tìm thấy chunk liên quan trong top-k không.
- Precision@k: bao nhiêu kết quả top-k thực sự liên quan.
- MRR: vị trí của kết quả liên quan đầu tiên.
- NDCG: chất lượng thứ tự khi có relevance grade.
- Citation accuracy: nguồn/trang/section có đúng không.
- Context completeness: chunk có đủ thông tin để trả lời không.

### 14.2. Phân tích lỗi theo chunk boundary

Khi query không tìm được câu trả lời:
- Kiểm tra nội dung có bị parser bỏ sót không.
- Câu trả lời có nằm ở ranh giới hai chunk không.
- Chunk có thiếu heading/context không.
- Chunk size có quá nhỏ hoặc quá lớn không.
- Overlap có đủ để giữ ngữ cảnh không.
- Có filter sai source version hoặc ACL không.
- Embedding model có phù hợp ngôn ngữ/domain không.

Đừng thay model ngay nếu lỗi thực chất đến từ extraction hoặc chunk boundary.

### 14.3. Duplicate chunks

Overlap tạo ra đoạn gần trùng là bình thường ở một mức độ. Nhưng quá nhiều duplicate có thể khiến top-k bị chiếm bởi các chunk liền kề cùng nội dung.

Có thể giảm overlap, dedupe exact content hash, giới hạn số chunk cùng source trong top-k, gom kết quả theo source trước khi chọn context hoặc mở rộng chunk sau retrieval thay vì index đoạn quá lớn.

### 14.4. Reranking và neighbor expansion

Một pipeline RAG có thể:
1. Truy xuất top-k chunk bằng vector/hybrid search.
2. Loại duplicate và giới hạn số chunk mỗi source.
3. Rerank bằng model chuyên dụng nếu cần.
4. Lấy neighbor chunk hoặc section đầy đủ.
5. Đưa context và citation vào prompt.

Chunking tốt làm bước retrieval hiệu quả; neighbor expansion giúp phục hồi mạch văn khi câu trả lời trải qua nhiều chunk.

## 15. Bảo mật và vòng đời dữ liệu

### 15.1. ACL phải theo tới chunk

Nếu source chỉ được nhóm A đọc, tất cả chunk của source đó phải có ACL tương ứng. Nếu quyền thay đổi, cần cập nhật mọi chunk hoặc có cơ chế filter đảm bảo không trả chunk cũ.

Không lấy kết quả vector rồi mới kiểm tra quyền ở frontend. Quyền phải được áp dụng trong backend query trước khi nội dung được đưa vào prompt hoặc trả cho client.

### 15.2. Xóa và retention

Xóa source có thể kéo theo chunk documents, vector data, cache retrieval, bản sao trong index generation cũ, embedding job đang chờ và bản export/index summary liên quan.

Dùng tombstone/status để ngăn retrieval ngay lập tức, sau đó dọn dữ liệu theo retention policy. Cần có audit trail để biết source nào bị xóa và job nào đã xử lý.

### 15.3. Source URI và quyền truy cập

Không lưu public URL tạm thời hoặc signed URL có thời hạn dài trong chunk nếu không cần. Lưu source key ổn định; backend kiểm tra quyền rồi tạo link truy cập phù hợp.

### 15.4. Dữ liệu cá nhân trong embedding

Embedding không phải dữ liệu đã ẩn danh. Không đưa thông tin nhạy cảm vào embedding input nếu chính sách dữ liệu không cho phép. Áp dụng masking/redaction trước embedding nếu nghiệp vụ yêu cầu, đồng thời giữ rõ quy tắc để citation không làm lộ nội dung đã che.

## 16. Hiệu năng và chi phí

### 16.1. Số chunk quyết định chi phí

Nếu tài liệu có N token, chunk size C và overlap O, số chunk xấp xỉ tăng theo phần token hữu ích mỗi chunk là C-O. Overlap càng lớn, số chunk càng tăng.

Số chunk tăng làm tăng số lần gọi embedding, số vector và graph/index structures, dung lượng metadata, thời gian bulk indexing/refresh và chi phí truy vấn/merge kết quả.

### 16.2. Ước lượng vector storage

Một vector float32 có D dimensions cần khoảng D × 4 byte cho phần giá trị thô, chưa tính HNSW graph, metadata, segment, replicas và overhead khác.

Ví dụ 1 triệu vector 768 chiều:
- Phần vector thô xấp xỉ 1,000,000 × 768 × 4 byte.
- Con số thực tế trên disk/heap có thể cao hơn đáng kể do cấu trúc ANN và các bản sao.

Đây là ước lượng thô để lập ngân sách; hãy benchmark trên mapping, phiên bản và hardware thật.

### 16.3. Tối ưu pipeline indexing

- Batch embedding theo giới hạn token/request.
- Dùng Bulk API cho nhiều chunk.
- Hạn chế refresh trong lúc ingest lớn.
- Chọn số shard theo dung lượng và concurrency.
- Giữ metadata vừa đủ.
- Tránh index các field không cần search/sort/aggregation.
- Theo dõi merge, disk watermark và heap.
- Throttle job re-embedding để không cạnh tranh tài nguyên với search traffic.

### 16.4. Tách workload

Với corpus lớn, có thể tách source registry, chunk/vector index, raw object storage, embedding job queue và evaluation dataset/metrics.

Tách workload giúp mở rộng độc lập, nhưng cần xử lý consistency và observability giữa các thành phần.

## 17. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Embedding request bị từ chối | Chunk vượt token limit | Đếm token bằng tokenizer đúng model và chia lại |
| Retrieval bỏ sót câu trả lời | Chunk quá lớn/nhỏ hoặc boundary cắt ý | Kiểm tra chunk và thử strategy khác |
| Kết quả không có citation | Thiếu source_id/page/heading metadata | Bổ sung provenance trong chunk |
| Chunk cũ vẫn xuất hiện sau update | Không xóa version cũ hoặc stale chunk | Filter active version và cleanup theo source/version |
| Document ngắn lại nhưng chunk cuối vẫn còn | Chỉ overwrite các ID hiện có | Xóa chunk cũ dư hoặc dùng generation mới |
| Vector dimension mismatch | Mapping và model không cùng dimensions | Tạo index/mapping đúng hoặc re-embed |
| Vector từ hai model trộn lẫn | Thiếu model version metadata | Tách index/field hoặc filter model generation |
| Source active trước khi đủ chunks | Activate quá sớm | Chỉ cập nhật manifest sau validation |
| Job retry tạo duplicate | ID không deterministic | Dùng ID ổn định và thao tác idempotent |
| Job cũ ghi đè source mới | Concurrent update không có version guard | Serialize theo source hoặc optimistic concurrency |
| ACL bị stale ở chunk | Source permission đổi nhưng chunk chưa cập nhật | Đồng bộ ACL và filter backend |
| Index mới thiếu event trong rebuild | Không capture thay đổi trong thời gian snapshot | Replay change log trước cutover |
| Alias swap gây lỗi đọc | Index mới chưa được xác minh hoặc mapping không tương thích | Validate trước cutover, giữ rollback |
| Heap/disk tăng nhanh | Chunk quá nhỏ, overlap lớn hoặc quá nhiều metadata | Điều chỉnh chunking và mapping |
| Citation sai trang | Offset/page mapping mất khi normalize | Giữ provenance từ extractor và kiểm tra offset |
| Duplicate top-k | Overlap lớn hoặc chunk lân cận tương tự | Dedupe, diversify theo source và giảm overlap |

### Checklist trước khi đưa chunking/embedding vào production

```text
[ ] Chunker dùng tokenizer đúng với embedding model?
[ ] Ranh giới heading/paragraph/table/code được giữ phù hợp?
[ ] Chunk size và overlap đã được benchmark?
[ ] Embedding input được lưu/hash riêng với text hiển thị?
[ ] Mỗi chunk có source_id và source_version?
[ ] Có page/heading/offset để tạo citation?
[ ] Chunk ID deterministic và retry idempotent?
[ ] Model, revision, dimensions và chunker version được lưu?
[ ] ACL được denormalize và filter ở backend?
[ ] Update xử lý chunk cũ dư khi source ngắn lại?
[ ] Source chỉ active sau khi đủ chunk và vector hợp lệ?
[ ] Có retry/backoff/dead-letter cho embedding failures?
[ ] Có version guard cho update đồng thời?
[ ] Full rebuild có change capture/replay và alias rollback?
[ ] Đã đánh giá Recall@k, MRR, citation accuracy?
[ ] Đã benchmark vector storage, heap, disk và refresh?
[ ] Quy trình xóa source bao gồm chunk, cache và job đang chờ?
```

## 18. Tích hợp Java / Spring Data Elasticsearch

Trong ứng dụng Java, nên tách pipeline xử lý nguồn khỏi request tìm kiếm trực tuyến. Search API chỉ truy xuất chunk đã sẵn sàng; một ingestion worker chịu trách nhiệm trích xuất, chunking, embedding và indexing.

Một cấu trúc component có thể gồm:
- SourceIngestionService: nhận source event, quản lý source version và trạng thái.
- DocumentExtractor: trích xuất text/structure từ PDF, HTML, DOCX hoặc Markdown.
- TextNormalizer: chuẩn hóa whitespace, Unicode và nội dung không cần thiết.
- ChunkingStrategy: tạo chunk cùng heading/offset metadata.
- EmbeddingClient: gọi model embedding theo batch.
- ChunkRepository: bulk index, tìm và xóa chunk theo source/version.
- SourceRepository: quản lý source manifest, active version và ACL.
- ReembeddingJob: rebuild theo model/chunker generation.
- RetrievalService: vector/hybrid retrieval và lấy provenance.

### 18.1. DTO cho chunk

Một DTO có thể chứa:
- chunkId
- sourceId
- sourceVersion
- chunkIndex
- title
- headingPath
- text
- embeddingText
- contentHash
- chunkerVersion
- embeddingModel
- embeddingDimensions
- pageStart, pageEnd
- charStart, charEnd
- accessGroups
- embedding

Không buộc DTO domain phải giống hệt Elasticsearch mapping. Có thể dùng document model riêng cho persistence và domain model cho ingestion/retrieval.

### 18.2. Gọi embedding theo batch

Pseudo flow:

```java
List<ChunkDraft> drafts = chunker.split(sourceDocument);

List<EmbeddingInput> inputs = drafts.stream()
    .map(draft -> new EmbeddingInput(
        draft.embeddingText(),
        draft.contentHash()))
    .toList();

List<EmbeddingResult> vectors = embeddingClient.embedBatch(inputs);

List<ChunkDocument> documents = combine(
    sourceVersion,
    drafts,
    vectors,
    chunkerVersion,
    embeddingModelVersion);

chunkRepository.bulkIndex(documents);
```

Đây là pseudo code để thể hiện thứ tự xử lý; tên class/method cần điều chỉnh theo implementation thực tế. Trước khi ghép vector, kiểm tra số kết quả bằng số input và dimensions của từng vector.

### 18.3. Lưu trạng thái source

Source manifest có thể có trạng thái:
- pending: mới nhận sự kiện.
- extracting: đang trích xuất.
- chunking: đang chia đoạn.
- embedding: đang gọi model.
- indexing: đang ghi chunks.
- active: version đã sẵn sàng cho retrieval.
- failed: xử lý thất bại.
- deleted: nguồn đã bị thu hồi.

Không chuyển active trước khi hoàn tất validation. Nếu lỗi ở giữa, giữ version cũ active cho tới khi version mới sẵn sàng nếu nghiệp vụ cần tính liên tục.

### 18.4. Spring Data Elasticsearch và Java API Client

Spring Data Elasticsearch cung cấp repository/operations cho thao tác document và search; các phiên bản khác nhau có API builder khác nhau. Với vector field và query mới, có thể cần native query hoặc Elasticsearch Java API Client tùy phiên bản.

Nên:
- Khóa phiên bản Spring Data tương thích với Elasticsearch cluster.
- Kiểm tra mapping thực tế sau khi tạo index.
- Dùng bulk operations cho chunk batch.
- Xử lý item-level bulk errors.
- Không giả định repository saveAll tự quản lý lifecycle embedding.
- Viết integration test với Elasticsearch version tương thích.
- Giữ logic chunking/model invocation ở service layer, không nhúng vào entity callback khó kiểm soát.

### 18.5. Integration tests cần có

- Source mới tạo đúng số chunk.
- Cùng source version chạy lại không tạo duplicate.
- Nội dung thay đổi làm chunk/hash và vector được cập nhật.
- Source ngắn lại không để lại chunk dư.
- Model version/dimensions mới không bị ghi vào mapping cũ.
- Job cũ không ghi đè version mới.
- ACL update áp dụng tới mọi chunk.
- Delete source loại chunk khỏi retrieval.
- Bulk partial failure không activate source.
- Alias cutover có thể rollback.
- Citation trả đúng source, page và heading.

## 19. Câu hỏi tự kiểm tra

1. Vì sao cần chia tài liệu trước khi tạo embedding?
2. Fixed-size chunking khác structure-aware chunking như thế nào?
3. Vì sao chunk size phải tính theo token?
4. Overlap giúp gì và gây chi phí gì?
5. Khi nào nên giữ nguyên heading path trong embedding input?
6. Vì sao bảng cần lặp header khi chia thành nhiều chunk?
7. Source record và chunk record khác nhau ở trách nhiệm nào?
8. Vì sao cần denormalize ACL metadata vào chunk?
9. Parent-child join có phải lựa chọn mặc định cho chunk retrieval không?
10. Tại sao phải lưu embedding model và dimensions?
11. Những thay đổi nào làm embedding trở nên stale?
12. source_version khác content_hash như thế nào?
13. Vì sao chunk ID cần deterministic?
14. Điều gì xảy ra nếu tài liệu giảm từ 10 chunk còn 7 mà không xóa chunk cũ?
15. Delete-then-insert và insert-then-delete có trade-off gì?
16. Source manifest active version giúp điều gì và có giới hạn gì?
17. Vì sao đổi dimensions thường cần index mới?
18. Tại sao cần change capture/replay khi rebuild corpus?
19. Vì sao bulk HTTP 200 chưa đủ để đánh dấu source active?
20. Cần đánh giá những metric nào để biết chunking có hiệu quả?

**Đáp án định hướng:**

1. Để mỗi vector đại diện một đơn vị nội dung đủ tập trung và nằm trong token limit.
2. Fixed-size dùng độ dài; structure-aware giữ heading/paragraph/table/code boundary.
3. Model giới hạn input bằng token, không phải số ký tự.
4. Giữ ngữ cảnh ở ranh giới; tăng số chunk, vector và duplicate.
5. Khi đoạn văn sẽ mơ hồ nếu tách khỏi section chứa nó.
6. Để mỗi chunk bảng vẫn hiểu ý nghĩa của các cột.
7. Source giữ metadata/version/URI/trạng thái; chunk giữ text/vector/vị trí để retrieval.
8. Vì vector query trên chunk index không tự join source index.
9. Không; chunk độc lập + source_id và metadata denormalized thường đơn giản hơn.
10. Để biết vector thuộc không gian model nào và tránh so sánh không tương thích.
11. Nội dung, chunker, preprocessing, embedding template hoặc model/revision thay đổi.
12. Version nhận diện lần phát hành; hash nhận diện nội dung theo một biểu diễn xác định.
13. Để retry idempotent, ghi đè đúng chunk và xóa version có phạm vi.
14. Chunk 7–9 vẫn tồn tại và có thể trả về nội dung cũ.
15. Delete-first có khoảng trống; insert-first có giai đoạn duplicate và cần version filter.
16. Xác định version được phục vụ; vector query toàn corpus cần cơ chế áp dụng active version hiệu quả.
17. Field vector có dimensions cố định theo mapping và model mới có thể tạo vector khác chiều.
18. Để không mất các thay đổi nguồn phát sinh trong lúc rebuild.
19. Bulk có thể có item lỗi dù HTTP thành công; cần kiểm tra từng item.
20. Recall@k, Precision@k, MRR, NDCG, citation accuracy, context completeness và chi phí.

## 20. Ghi nhớ

**Chunking quyết định đơn vị nội dung mà vector search có thể tìm thấy; provenance giúp kết quả quay về đúng nguồn; versioning và update strategy giữ embedding đồng bộ với tài liệu.** Chia theo cấu trúc khi có heading/table/code, dùng token budget thay vì ký tự, và chọn overlap bằng thử nghiệm. Mỗi chunk nên có source ID, source version, vị trí, hash, chunker version và embedding model metadata.

Với thay đổi nhỏ, xử lý incremental theo source/version và chỉ tạo lại vector khi embedding input thay đổi. Với model hoặc dimensions mới, tạo index generation mới, re-embed, xác minh rồi chuyển alias; giữ đường rollback và replay các event phát sinh trong lúc rebuild. Trong Java/Spring Data Elasticsearch, tách ingestion worker khỏi retrieval request, kiểm tra bulk item-level errors, chỉ activate source sau validation và luôn áp dụng ACL trên chunk trước khi đưa nội dung vào context.

