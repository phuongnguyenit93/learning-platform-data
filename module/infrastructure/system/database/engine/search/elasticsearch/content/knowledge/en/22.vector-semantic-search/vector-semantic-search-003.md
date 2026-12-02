# Dense Vector, số chiều và lựa chọn độ tương đồng

## 1. Dense Vector trong tìm kiếm ngữ nghĩa

Elasticsearch có thể lưu vector số để biểu diễn nội dung, sau đó tìm những document có vector gần với vector truy vấn. Đây là nền tảng của **semantic search**: hệ thống tìm theo ý nghĩa mà mô hình embedding mã hóa, thay vì chỉ so khớp những từ xuất hiện giống nhau.

Ví dụ, người dùng tìm “cách giảm tiếng ồn khi làm việc”. Một document nói “tai nghe chống ồn chủ động cho văn phòng” có thể phù hợp dù không lặp lại nguyên cụm từ. Mô hình embedding chuyển văn bản thành một dãy số nhiều chiều. Elasticsearch lưu dãy số đó trong field `dense_vector` và so sánh vector truy vấn với vector đã index.

Một vector có thể được hình dung như một điểm trong không gian nhiều chiều. Mỗi thành phần là một tọa độ số. **Số chiều (dimensions)** là số thành phần của vector, còn **độ tương đồng (similarity)** là cách đo hai vector gần hoặc phù hợp với nhau.

Hai quyết định này gắn với mô hình embedding:

- Số chiều phải khớp với số chiều model tạo ra.
- Metric phải phù hợp với cách model được huấn luyện và cách vector được chuẩn hóa.

Không thể chọn số chiều hoặc metric tùy ý chỉ vì Elasticsearch chấp nhận cấu hình. Cấu hình sai có thể làm mất khả năng index, khiến điểm xếp hạng không có ý nghĩa hoặc làm tăng chi phí lưu trữ và truy vấn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích dense vector và vai trò của embedding trong semantic search.
2. Phân biệt số chiều của vector với số token, số field hoặc kích thước văn bản.
3. Thiết kế mapping `dense_vector` với `dims` rõ ràng.
4. Hiểu mối liên hệ giữa dimensions, model và vector space.
5. Phân biệt cosine similarity, dot product, L2 norm và maximum inner product.
6. Xác định khi nào cần chuẩn hóa vector về unit length.
7. Index vector và thực hiện approximate kNN search.
8. Dùng `script_score` để kiểm tra exact vector scoring trên tập document đã lọc.
9. Đánh giá ảnh hưởng của số chiều, HNSW và quantization đến tài nguyên.
10. Quản lý model version, embedding pipeline và tích hợp Java/Spring Data Elasticsearch.

## 2. Embedding là gì?

Embedding là biểu diễn một đối tượng thành vector số để mô hình hóa các đặc trưng mà model đã học. Đối tượng có thể là:

- Một câu hoặc đoạn văn.
- Một tài liệu đã chia chunk.
- Một hình ảnh.
- Một sản phẩm hoặc hồ sơ.
- Một đoạn âm thanh sau khi qua model phù hợp.

Với văn bản, pipeline phổ biến là:

1. Làm sạch và chuẩn hóa nội dung.
2. Chia tài liệu thành đoạn (chunk) theo chiến lược đã chọn.
3. Gửi từng chunk vào embedding model.
4. Nhận vector số từ model.
5. Lưu vector cùng nội dung, metadata và định danh chunk.
6. Khi truy vấn, tạo embedding cho câu hỏi bằng model tương thích.
7. Tìm các vector gần nhất rồi lấy nội dung tương ứng.

```mermaid
flowchart TD
    A["Văn bản nguồn"] --> B["Chuẩn hóa và chia chunk"]
    B --> C["Embedding model"]
    C --> D["Vector số nhiều chiều"]
    D --> E["Elasticsearch dense_vector"]
    Q["Câu hỏi người dùng"] --> M["Cùng embedding space"]
    M --> V["Query vector"]
    V --> K["kNN / vector similarity"]
    E --> K
    K --> R["Các chunk gần nhất"]
```

### 2.1. Vector biểu diễn ngữ nghĩa, không phải mã hóa từ điển đơn giản

Không nên diễn giải từng phần tử vector như một thuộc tính nghiệp vụ dễ đọc. Thành phần thứ 17 không nhất thiết có nghĩa là “mức độ nói về âm thanh”. Embedding là biểu diễn phân tán do model học; ý nghĩa thường nằm trong quan hệ giữa toàn bộ vector.

### 2.2. Hai vector chỉ so sánh có ý nghĩa khi cùng vector space

Vector do hai model khác nhau tạo ra có thể cùng 768 chiều nhưng vẫn không thể so sánh trực tiếp một cách đáng tin cậy. Chúng có thể được huấn luyện với dữ liệu, mục tiêu, tokenizer và cách chuẩn hóa khác nhau.

Ngay cả cùng một họ model, phiên bản hoặc cấu hình khác nhau cũng có thể tạo ra vector space khác. Hãy dùng model và preprocessing tương thích cho cả document vectors lẫn query vectors.

### 2.3. Dense và sparse vector

Dense vector thường có nhiều thành phần số, phần lớn khác 0. Sparse vector biểu diễn tập đặc trưng thưa, chỉ một số chiều có trọng số khác 0.

- `dense_vector` thường dùng cho embedding đặc và kNN.
- `sparse_vector` phù hợp với biểu diễn sparse do model sinh ra, ví dụ trọng số token.
- Lexical search như BM25 vẫn hữu ích cho từ khóa, mã sản phẩm và thuật ngữ chính xác.

Không chọn dense vector chỉ vì bài toán có chữ “semantic”. Có thể cần kết hợp lexical search, dense retrieval và reranking.

## 3. Số chiều (dimensions) có nghĩa gì?

Một vector có `dims = 4` gồm bốn thành phần:

```json
[0.12, -0.35, 0.80, 0.04]
```

Một vector 768 chiều có 768 giá trị số. Mỗi giá trị là một tọa độ trong không gian embedding.

Số chiều cho biết kích thước biểu diễn do model tạo ra. Nó không phải:

- Số từ trong văn bản.
- Số token đầu vào.
- Số document trong index.
- Số field của mapping.
- Số lượng chunk của tài liệu.

### 3.1. Dimensions được quyết định bởi model

Một model embedding có thể tạo vector 384, 768 hoặc 1024 chiều. Một số model hỗ trợ nhiều kích thước output hoặc Matryoshka representation, nhưng chỉ dùng kích thước rút gọn khi model và hướng dẫn của nhà cung cấp hỗ trợ rõ ràng.

Nếu model trả 768 giá trị, mapping và mọi query vector phải dùng cùng số chiều 768. Không tự cắt vector 768 chiều xuống 512 phần tử để “vừa” mapping 512 chiều nếu model không hỗ trợ cách rút gọn đó.

### 3.2. Số chiều không tự nói lên chất lượng

Vector nhiều chiều hơn không mặc định luôn tìm kiếm tốt hơn. Chất lượng phụ thuộc:

- Model được huấn luyện cho tác vụ nào.
- Dữ liệu và ngôn ngữ của corpus.
- Cách chia chunk và tiền xử lý.
- Kích thước vector model hỗ trợ.
- Metric và normalization.
- Chất lượng đánh giá retrieval trên dữ liệu thật.

Một model nhỏ hơn có thể phù hợp hơn nếu độ trễ, chi phí và chất lượng trên tập dữ liệu mục tiêu tốt hơn.

### 3.3. Không tự thay đổi dimensions giữa các document

Một field dense_vector có mapping dimensions cố định. Nếu document đầu vào có vector dài ngắn khác nhau, dữ liệu không phù hợp với cùng field đó.

Đừng cố thêm 0 vào cuối vector ngắn hoặc cắt bớt vector dài để vượt qua lỗi mapping. Việc đó thay đổi biểu diễn và làm metric mất ý nghĩa.

## 4. Mapping dense_vector

Field `dense_vector` lưu một vector số có số chiều xác định. Ví dụ mapping với vector 4 chiều cho lab:

```http
PUT /semantic-docs-lab
{
  "mappings": {
    "properties": {
      "doc_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 4,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

Các thuộc tính chính:

- `type`: khai báo dense_vector.
- `dims`: số chiều của vector.
- `index`: cho phép xây cấu trúc vector index phục vụ approximate kNN.
- `similarity`: metric được dùng cho vector search có index.

Ví dụ dùng 4 chiều chỉ để dễ đọc và kiểm tra. Embedding production thường có số chiều do model quy định.

### 4.1. Khai báo dimensions tường minh

Một số phiên bản Elasticsearch có thể hỗ trợ suy ra dimensions từ vector đầu tiên khi mapping không khai báo rõ. Trong hệ thống có schema được quản lý, khai báo `dims` tường minh giúp phát hiện lỗi ngay khi ingest và tránh phụ thuộc hành vi mặc định theo phiên bản.

### 4.2. Index true và index false

- `index: true` cho phép sử dụng approximate kNN với vector index tương ứng.
- `index: false` không tạo cấu trúc vector index cho approximate kNN; vẫn có thể dùng vector values trong các phép tính chính xác bằng script trên tập document phù hợp.

Cấu hình mặc định và các giới hạn liên quan có thể thay đổi theo phiên bản Elasticsearch. Trong ví dụ production, khai báo rõ ràng để ý định mapping dễ kiểm tra.

### 4.3. similarity là cấu hình quan trọng

Các lựa chọn phổ biến gồm:

- `cosine`.
- `dot_product`.
- `l2_norm`.
- `max_inner_product`.

Không chọn metric chỉ theo tên nghe quen thuộc. Cần hiểu model được huấn luyện với metric nào, vector có được normalize hay không và cách ranking mong muốn.

## 5. Dimensions phải khớp ở mọi điểm của pipeline

Giả sử mapping khai báo `dims: 4`. Document và query vector đều phải có bốn phần tử.

Document hợp lệ:

```http
PUT /semantic-docs-lab/_doc/doc-01
{
  "doc_id": "doc-01",
  "title": "Tai nghe chống ồn cho văn phòng",
  "category": "audio",
  "status": "published",
  "embedding": [0.90, 0.10, 0.20, 0.05]
}
```

Vector ba chiều không phù hợp:

```json
{
  "embedding": [0.90, 0.10, 0.20]
}
```

Vector năm chiều cũng không phù hợp:

```json
{
  "embedding": [0.90, 0.10, 0.20, 0.05, 0.01]
}
```

Cả hai đều không khớp mapping 4 chiều.

### 5.1. Kiểm tra dimensions tại application boundary

Trước khi gọi Elasticsearch, ứng dụng nên xác minh:

- Vector không null.
- Độ dài bằng dimensions đã cấu hình.
- Mọi phần tử là số hữu hạn.
- Không có NaN hoặc Infinity.
- Vector tuân theo yêu cầu normalization của metric.
- Model ID và model version đúng với index.

Điều này giúp trả lỗi rõ ràng ngay tại tầng ingest hoặc API, thay vì để batch indexing thất bại rải rác.

### 5.2. Không trộn nhiều model trong cùng field chỉ vì cùng dims

Một index có thể lưu metadata model, nhưng không nên trộn vector từ các model khác nhau vào cùng một trường rồi tìm chung như một vector space. Nếu cần chuyển model, dùng field/index version riêng hoặc re-embed toàn bộ dữ liệu theo kế hoạch migration.

## 6. Chọn similarity theo cách model tạo vector

Similarity là quy tắc đánh giá quan hệ giữa query vector và document vector. Với vector search, metric ảnh hưởng thứ tự kết quả.

| Metric | Đo lường | Khi phù hợp |
| --- | --- | --- |
| Cosine similarity | Góc giữa hai vector | Embedding quan tâm hướng, ít quan tâm độ lớn |
| Dot product | Tổng tích các cặp thành phần | Model được huấn luyện cho inner product; thường cần unit normalization với float vector |
| L2 norm | Khoảng cách Euclidean | Model hoặc tác vụ được thiết kế quanh khoảng cách Euclidean |
| Maximum inner product | Inner product lớn nhất | Model cần giữ thông tin về magnitude của vector |

Metric phải thống nhất giữa lúc index và lúc query. Nếu model card hoặc hướng dẫn embedding chỉ định cosine hoặc dot product, hãy bắt đầu từ chỉ định đó rồi đánh giá trên dữ liệu của bạn.

### 6.1. Không so sánh score giữa các metric một cách tùy tiện

Score của cosine, dot product và L2 có thang điểm, phép biến đổi và ý nghĩa khác nhau. Không nên so sánh trực tiếp score từ hai index dùng metric khác nhau rồi kết luận document ở index này “gần hơn”.

Nếu cần kết hợp nhiều nguồn retrieval, dùng chiến lược rank fusion hoặc reranker phù hợp thay vì trộn raw score không hiệu chỉnh.

## 7. Cosine similarity

Cosine similarity đo cosine của góc giữa hai vector:

\[
\operatorname{cosine}(A,B)=
\frac{A \cdot B}{\|A\|\|B\|}
\]

Trong đó:

- \(A \cdot B\) là dot product.
- \(\|A\|\) và \(\|B\|\) là độ dài Euclidean của vector.

Cosine tập trung vào hướng của vector. Nếu hai vector cùng hướng nhưng khác độ lớn, cosine vẫn bằng nhau.

### 7.1. Ví dụ trực quan

Hai vector:

```json
A = [1, 0]
B = [10, 0]
```

cùng hướng nên cosine bằng 1, dù B có độ lớn lớn hơn A.

Vector:

```json
C = [0, 1]
```

vuông góc với A nên cosine bằng 0.

Vector:

```json
D = [-1, 0]
```

ngược hướng A nên cosine bằng -1.

### 7.2. Khi nào dùng cosine?

Cosine là lựa chọn phổ biến cho text embedding và nhiều semantic embedding model. Nó phù hợp khi hướng biểu diễn là tín hiệu quan trọng hơn độ lớn vector.

Không giả định mọi model đều tối ưu cho cosine. Kiểm tra model documentation và đánh giá Recall@k, MRR hoặc nDCG trên query thật.

### 7.3. Vector zero không phù hợp với cosine

Cosine cần độ dài vector khác 0. Vector toàn số 0 không có hướng, vì vậy không tạo được cosine similarity có ý nghĩa. Không dùng vector rỗng/zero làm giá trị thay thế cho embedding bị lỗi.

### 7.4. Score trong Elasticsearch

Elasticsearch biến đổi similarity thành score không âm phù hợp với cơ chế ranking của Search API. Với cosine, score không nhất thiết bằng trực tiếp giá trị cosine thô. Khi cần hiển thị hoặc phân tích, hãy hiểu metric và phép biến đổi của phiên bản Elasticsearch đang dùng.

## 8. Dot product

Dot product của hai vector là tổng tích từng cặp thành phần:

\[
A \cdot B = \sum_{i=1}^{d} A_i B_i
\]

Khác với cosine, dot product bị ảnh hưởng bởi cả hướng và độ lớn vector.

### 8.1. Dot product và normalization

Với float vectors, Elasticsearch yêu cầu vector được dùng với similarity `dot_product` phải được chuẩn hóa về unit length. Khi cả query và document vector có norm bằng 1, dot product tương đương cosine similarity về thứ tự ranking.

Một vector unit length thỏa:

\[
\|V\|_2 = 1
\]

Chuẩn hóa vector A:

\[
A_{\text{normalized}}=\frac{A}{\|A\|_2}
\]

### 8.2. Ví dụ chuẩn hóa

Vector đầu vào:

```json
[3, 4]
```

Norm là 5, nên vector chuẩn hóa:

```json
[0.6, 0.8]
```

Khi dùng dot product với float vector, phải áp dụng cùng quy trình normalization cho document vectors và query vectors. Không chỉ normalize một phía.

### 8.3. Khi nào dùng dot product?

Dùng khi embedding model được thiết kế và huấn luyện cho inner product, đồng thời đảm bảo yêu cầu normalization của Elasticsearch. Một số model dùng dot product như metric chính; một số model có vector magnitude mang ý nghĩa nên không thể tùy ý normalize.

Nếu model hướng dẫn sử dụng cosine, không chuyển sang dot product chỉ để thử một setting mà chưa kiểm tra giả định vector.

## 9. L2 norm (Euclidean distance)

L2 norm đo khoảng cách Euclidean giữa hai vector:

\[
d(A,B)=\sqrt{\sum_{i=1}^{n}(A_i-B_i)^2}
\]

Khoảng cách càng nhỏ thì hai vector càng gần nhau theo metric này.

Ví dụ:

```json
A = [1, 2]
B = [1, 3]
C = [5, 8]
```

B gần A hơn C theo L2 distance.

### 9.1. L2 nhạy với magnitude

Nếu một vector được nhân với hệ số, vị trí của nó trong không gian thay đổi. L2 có thể phản ánh sự khác biệt về độ lớn mà cosine bỏ qua.

Điều này phù hợp khi magnitude có ý nghĩa theo cách model được huấn luyện. Nếu magnitude chỉ là biến thiên không mong muốn, hãy xem model có khuyến nghị normalization hay metric khác không.

### 9.2. Elasticsearch xếp hạng theo similarity score

Trong truy vấn kNN, Elasticsearch trả score theo chiều “cao hơn tốt hơn”. Với L2, hệ thống chuyển khoảng cách thành score tương ứng để vector gần hơn được xếp cao hơn.

Không đọc score như khoảng cách Euclidean thô. Nếu cần khoảng cách vật lý hoặc giá trị metric để hiển thị, hãy tính và diễn giải riêng theo yêu cầu ứng dụng.

## 10. Maximum inner product

Maximum inner product search (MIPS) tìm vector có inner product lớn nhất với query vector. Không giống cosine, MIPS có thể giữ thông tin về độ lớn vector.

Điều này quan trọng với model mà norm của vector mang thông tin học được. Tự normalize các vector đó có thể làm mất tín hiệu ranking.

### 10.1. Khi nào dùng max_inner_product?

Chỉ chọn `max_inner_product` khi model và quy trình embedding được thiết kế cho inner-product retrieval. Kiểm tra hướng dẫn model và benchmark trên tập đánh giá.

### 10.2. Score không phải raw inner product

Elasticsearch chuyển inner product thành score không âm theo quy tắc của engine. Vì vậy score trả về không nhất thiết bằng giá trị \(A \cdot B\) ban đầu.

Không dùng ngưỡng score của cosine cho một index MIPS. Calibrate threshold theo metric, model và dữ liệu thực tế.

## 11. Quyết định normalization

Normalization biến vector về một quy mô hoặc độ dài nhất định. Với unit normalization, vector được chia cho norm của nó để độ dài bằng 1.

| Metric | Có cần unit normalization? | Lưu ý |
| --- | --- | --- |
| Cosine | Không bắt buộc | Cosine tự chia theo norm; vector zero không hợp lệ về mặt toán học |
| Dot product với float vectors | Có | Elasticsearch yêu cầu vector unit length |
| L2 norm | Không mặc định | Chỉ normalize nếu model yêu cầu hoặc magnitude không mang ý nghĩa |
| Maximum inner product | Không mặc định | Normalize có thể làm mất thông tin magnitude |

### 11.1. Normalize cùng một cách ở hai phía

Nếu pipeline index document dùng một normalization transform, query pipeline cũng phải dùng cùng transform. Khác biệt preprocessing sẽ làm khoảng cách giữa hai vector không còn được diễn giải như thiết kế.

### 11.2. Không normalize nhiều lần

Một vector đã unit-normalized không cần chia norm lần nữa. Về số học, phép chuẩn hóa lặp có thể chỉ gây sai số làm tròn nhỏ, nhưng nó cho thấy pipeline thiếu trạng thái rõ ràng.

Lưu metadata về model và normalization version để tránh xử lý không nhất quán.

### 11.3. Kiểm tra norm

Với unit vectors, có thể kiểm tra:

\[
\left|\|V\|_2-1\right| \le \epsilon
\]

Chọn epsilon phù hợp với precision và quy trình serialization. Không đòi hỏi so sánh số thực bằng chính xác tuyệt đối.

## 12. Index vector mẫu và chạy kNN

Mapping lab ở mục 4 dùng 4 chiều và cosine. Nạp vài document có vector minh họa:

```http
PUT /semantic-docs-lab/_doc/doc-01
{
  "doc_id": "doc-01",
  "title": "Tai nghe chống ồn cho văn phòng",
  "category": "audio",
  "embedding": [0.90, 0.10, 0.20, 0.05]
}

PUT /semantic-docs-lab/_doc/doc-02
{
  "doc_id": "doc-02",
  "title": "Loa Bluetooth cho phòng khách",
  "category": "audio",
  "status": "published",
  "embedding": [0.82, 0.18, 0.15, 0.10]
}

PUT /semantic-docs-lab/_doc/doc-03
{
  "doc_id": "doc-03",
  "title": "Hướng dẫn chăm sóc cây trong nhà",
  "category": "garden",
  "status": "published",
  "embedding": [0.05, 0.15, 0.90, 0.20]
}

PUT /semantic-docs-lab/_doc/doc-04
{
  "doc_id": "doc-04",
  "title": "Bàn phím cơ cho lập trình viên",
  "category": "computer",
  "status": "published",
  "embedding": [0.20, 0.85, 0.10, 0.15]
}
```

Các vector này là số giả lập để minh họa cách gọi API. Chúng không phải embedding được sinh từ model ngôn ngữ và không thể dùng để kết luận chất lượng semantic search.

Query kNN:

```http
POST /semantic-docs-lab/_search
{
  "size": 2,
  "knn": {
    "field": "embedding",
    "query_vector": [0.88, 0.12, 0.18, 0.06],
    "k": 2,
    "num_candidates": 4
  }
}
```

- `field` chọn dense vector field.
- `query_vector` là embedding của câu truy vấn.
- `k` là số neighbor mong muốn.
- `num_candidates` điều khiển số candidate được xem xét trên mỗi shard cho approximate search.

Với lab nhỏ, kết quả có thể dễ kiểm tra bằng exact scoring. Trong production, chọn candidate count qua benchmark và recall evaluation.

### 12.1. Dimensions của query phải khớp

Query vector ví dụ có bốn phần tử, đúng với `dims: 4`. Nếu gửi ba hoặc năm phần tử, request sẽ lỗi vì dimension mismatch.

### 12.2. k và num_candidates

`k` xác định số neighbor mong muốn. `num_candidates` lớn hơn thường giúp tăng khả năng tìm được neighbor tốt hơn, nhưng có thể tăng latency và CPU. Nó được áp dụng theo shard; hãy xem tài liệu phiên bản để hiểu giới hạn và mặc định cụ thể.

Không đặt `num_candidates` bằng một con số rất lớn mà không đo. Tăng dần và theo dõi Recall@k, p95 latency, CPU và tải search.

## 13. Lọc kết quả kNN

Vector search thường phải kết hợp điều kiện nghiệp vụ: tenant, trạng thái xuất bản, danh mục, quyền truy cập hoặc ngôn ngữ.

Ví dụ chỉ tìm document đang published trong category audio:

```http
POST /semantic-docs-lab/_search
{
  "size": 5,
  "knn": {
    "field": "embedding",
    "query_vector": [0.88, 0.12, 0.18, 0.06],
    "k": 5,
    "num_candidates": 50,
    "filter": [
      {
        "term": {
          "category": "audio"
        }
      },
      {
        "term": {
          "status": "published"
        }
      }
    ]
  }
}
```

Field status cần có trong mapping và document nếu dùng filter này.

### 13.1. Prefilter trong knn

`filter` nằm trong knn clause là bộ lọc trước khi vector search chọn kết quả phù hợp. Đây là lựa chọn hữu ích khi chỉ một phần corpus được phép tham gia tìm kiếm.

### 13.2. post_filter có semantics khác

`post_filter` được áp dụng sau khi search đã chọn tập hits. Nó có thể khiến số kết quả cuối cùng ít hơn k vì một số neighbor bị loại sau khi chọn.

Nếu điều kiện là bắt buộc, chẳng hạn tenant isolation hoặc quyền truy cập, hãy thực hiện filter đúng ở backend và chọn semantics prefilter phù hợp. Không dùng post-filter như biện pháp authorization duy nhất.

### 13.3. Filter phải được kiểm soát ở server

Không để client gửi tùy ý tenant ID hoặc điều kiện quyền truy cập mà server không xác minh. Vector similarity không thay thế authorization.

## 14. Exact scoring với script_score

Approximate kNN dùng cấu trúc vector index như HNSW để tìm nhanh trên corpus lớn. Để kiểm tra chất lượng hoặc tìm chính xác trên một tập đã lọc nhỏ, có thể dùng `script_score`.

Ví dụ cosine scoring:

```http
POST /semantic-docs-lab/_search
{
  "size": 10,
  "query": {
    "script_score": {
      "query": {
        "term": {
          "category": "audio"
        }
      },
      "script": {
        "source": "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
        "params": {
          "query_vector": [0.88, 0.12, 0.18, 0.06]
        }
      }
    }
  }
}
```

Script chỉ chấm điểm document thuộc category audio. Cộng 1.0 để dịch miền cosine [-1,1] sang score không âm.

### 14.1. Exact search và approximate search

| Đặc điểm | kNN approximate | script_score exact |
| --- | --- | --- |
| Cách làm | Dùng vector index và ANN | Tính score cho từng document trong tập query |
| Corpus lớn | Phù hợp hơn | Có thể tốn kém |
| Độ chính xác | Có thể bỏ sót neighbor thật | Exact trong tập document được chấm |
| Filter | Có thể prefilter trong knn | Filter query xác định tập document |
| Use case | Retrieval production quy mô lớn | Evaluation, tập nhỏ, baseline |

Exact ở đây có nghĩa là tính metric cho mọi document trong tập candidate được query chọn; nếu query chỉ filter một phần index thì không phải exact trên toàn bộ index.

### 14.2. Dùng exact scoring làm ground truth

Để đánh giá HNSW:

1. Chọn một tập query đại diện.
2. Chạy exact scoring trên tập corpus hoặc subset có thể xử lý.
3. Lưu top-k kết quả exact.
4. Chạy approximate kNN với các giá trị num_candidates khác nhau.
5. Tính Recall@k so với exact result.
6. So sánh latency và tài nguyên.

Cách này giúp chọn cấu hình ANN dựa trên số liệu thay vì cảm giác.

### 14.3. Script có chi phí

Script score phải tính vector similarity cho mỗi document được xét. Không chạy script trên toàn bộ index lớn nếu không có filter và giới hạn phù hợp. Dùng nó làm baseline hoặc cho tập dữ liệu nhỏ, sau đó dùng ANN cho retrieval quy mô lớn.

## 15. HNSW và approximate nearest neighbor

HNSW (Hierarchical Navigable Small World) là cấu trúc đồ thị hỗ trợ approximate nearest neighbor search. Nó giúp tránh so sánh query vector với mọi vector trong corpus.

Với dense_vector được index cho kNN, Elasticsearch xây cấu trúc tìm kiếm vector dựa trên các tùy chọn index tương ứng của phiên bản.

### 15.1. Approximate có nghĩa gì?

ANN tối ưu tốc độ và khả năng mở rộng. Nó có thể không trả đúng toàn bộ top-k neighbor mà phép tính exhaustive search sẽ trả.

Đánh đổi thường là:

- Recall cao hơn có thể cần nhiều candidate hơn.
- Latency thấp hơn có thể đi kèm recall thấp hơn.
- Bộ nhớ và chi phí xây index tăng theo corpus và cấu hình.
- Filter selectivity ảnh hưởng hiệu quả truy vấn.

### 15.2. num_candidates là nút điều chỉnh quan trọng

Thử các mức candidate count khác nhau, ví dụ 50, 100, 200 hoặc cao hơn tùy corpus. Đo:

- Recall@k.
- p50, p95 và p99 latency.
- CPU và memory.
- Throughput khi có nhiều request đồng thời.

Không dùng cùng một con số cho mọi kích thước index và mọi phân bố vector.

### 15.3. Index option phụ thuộc phiên bản

Elasticsearch có các loại vector index và chiến lược quantization khác nhau theo phiên bản, ví dụ HNSW và các biến thể lượng tử hóa. Tên option, giới hạn dimensions và khả năng tương thích cần kiểm tra theo phiên bản cluster.

Không sao chép một mapping có `index_options` từ tài liệu của phiên bản khác mà chưa xác nhận cluster hỗ trợ.

## 16. Element type và độ chính xác lưu trữ

Dense vector có thể hỗ trợ các kiểu phần tử khác nhau tùy phiên bản Elasticsearch, chẳng hạn float, byte và bit.

- Float lưu giá trị số thực với độ chính xác cao hơn.
- Byte lưu giá trị nguyên trong phạm vi biểu diễn của kiểu byte, cần quantize/scale đúng.
- Bit biểu diễn vector nhị phân và dùng metric/operation tương ứng với phiên bản hỗ trợ.

Float là lựa chọn phổ biến cho embedding model thông thường. Chỉ chọn byte hoặc bit khi model/pipeline có chiến lược lượng tử hóa rõ ràng và metric tương thích.

### 16.1. Quantization

Quantization giảm độ chính xác biểu diễn để giảm bộ nhớ hoặc tăng hiệu quả tìm kiếm. Ví dụ chuyển float vector sang biểu diễn ít bit hơn.

Lợi ích có thể gồm:

- Giảm dung lượng vector index.
- Tăng khả năng chứa vector trong bộ nhớ.
- Giảm băng thông và chi phí tính toán ở một số giai đoạn.

Đánh đổi có thể gồm giảm recall hoặc thay đổi thứ tự ranking. Đánh giá trên tập query thật trước khi triển khai.

### 16.2. Không tự ép float thành byte

Không ép từng giá trị float sang integer bằng cách cast đơn giản rồi hy vọng giữ nguyên semantic similarity. Quantization cần scale, range, zero point hoặc chiến lược mã hóa được thiết kế và kiểm tra.

### 16.3. Lưu vector gốc khi cần

Nếu hệ thống cần reindex, đổi quantization hoặc audit, cân nhắc giữ embedding gốc ở nguồn dữ liệu có thể tái tạo. Không phải lúc nào cũng cần lưu hai bản trong Elasticsearch vì sẽ tăng dung lượng; có thể lưu tại object storage hoặc data lake tùy kiến trúc.

## 17. Tác động của dimensions đến tài nguyên

Với float32, riêng dữ liệu vector thô cần khoảng 4 byte cho mỗi chiều.

Ví dụ vector 768 chiều:

\[
768 \times 4 = 3072 \text{ bytes}
\]

Một triệu vector 768 chiều cần khoảng 3.072 GB theo đơn vị thập phân chỉ tính payload float thô. Đây chưa phải kích thước đầy đủ của index.

Dung lượng thực tế còn có:

- HNSW graph và metadata.
- Overhead của segment và Lucene.
- Document fields và stored source.
- Replicas.
- Buffer, cache và cấu trúc phục vụ query.
- Quantization hoặc bản sao vector tùy cấu hình.

### 17.1. Dimensions tăng thì chi phí tăng

Khi dimensions tăng, thường tăng:

- Bytes cần lưu cho mỗi vector.
- Công việc tính similarity.
- Memory và I/O khi xây hoặc truy vấn vector index.
- Thời gian ingest và merge trong một số workload.

Tuy nhiên, không thể suy ra latency chính xác chỉ từ dimensions. Số document, số shard, hardware, filter, index type và concurrency đều ảnh hưởng.

### 17.2. Chọn dimensions theo đo lường

Đánh giá các lựa chọn model/dimension trên cùng một tập dữ liệu và query:

| Tiêu chí | Câu hỏi cần trả lời |
| --- | --- |
| Retrieval quality | Recall@k, MRR, nDCG thay đổi thế nào? |
| Latency | p95/p99 có đạt SLO không? |
| Storage | Dung lượng vector và index tăng bao nhiêu? |
| Throughput | Cluster xử lý được bao nhiêu query/giây? |
| Ingest | Tạo embedding và index mất bao lâu? |
| Cost | Hạ tầng và embedding API tiêu tốn bao nhiêu? |

Chọn model/dimensions theo chất lượng trên dữ liệu thật và ngân sách vận hành.

## 18. Embedding model, chunking và versioning

Một vector chỉ có ý nghĩa trong ngữ cảnh model và pipeline đã tạo ra nó. Vì vậy, cần quản lý phiên bản như một phần của schema dữ liệu.

Metadata nên theo dõi:

- Model ID và model version.
- Dimensions.
- Similarity metric.
- Normalization strategy.
- Text normalization và language handling.
- Chunking strategy và chunk size.
- Embedding generation timestamp.
- Pipeline version.

### 18.1. Thay model thường cần re-embedding

Khi đổi model, vector space có thể thay đổi. Dù dimensions trùng nhau, vector cũ và mới không mặc định tương thích.

Quy trình migration an toàn thường là:

1. Tạo index mới với mapping/model version mới.
2. Re-embed corpus bằng model mới.
3. Index vectors và metadata vào index mới.
4. Đánh giá retrieval trên query benchmark.
5. Chuyển alias hoặc routing ứng dụng sang index mới.
6. Giữ đường rollback trong thời gian kiểm soát.

Không trộn embedding cũ và mới trong cùng field chỉ để tránh reindex.

### 18.2. Chunking thay đổi ý nghĩa retrieval

Một tài liệu lớn có thể được chia thành nhiều chunk. Vector của chunk giúp tìm đoạn liên quan hơn là chỉ lưu một vector cho toàn bộ tài liệu.

Nhưng chunk quá ngắn có thể mất ngữ cảnh; chunk quá dài có thể trộn nhiều chủ đề. Chunking strategy ảnh hưởng chất lượng tương đương việc chọn model.

### 18.3. Lưu metadata liên kết chunk

Mỗi chunk nên có document ID gốc, chunk ID, vị trí hoặc thứ tự, tiêu đề và quyền truy cập. Khi retrieval trả chunk, ứng dụng có thể ghép về tài liệu gốc và tạo citation đúng nguồn.

## 19. Kết hợp lexical search và vector search

Dense vector tìm theo quan hệ ngữ nghĩa; BM25 tìm theo token và mức độ khớp từ. Hai phương pháp bổ sung nhau.

Ví dụ:

- Tìm “máy ảnh Sony A7 IV”: lexical search giúp khớp model number chính xác.
- Tìm “máy chụp ảnh thiếu sáng tốt”: vector search giúp tìm nội dung mô tả cùng ý nghĩa dù từ ngữ khác nhau.
- Kết hợp hai nguồn có thể tăng recall và giữ các match chính xác.

### 19.1. Hybrid retrieval

Một pipeline hybrid có thể:

1. Chạy lexical retrieval.
2. Chạy vector kNN retrieval.
3. Hợp nhất thứ hạng bằng phương pháp rank fusion, ví dụ Reciprocal Rank Fusion (RRF) nếu phiên bản Elasticsearch hỗ trợ.
4. Rerank tập ứng viên nếu có model phù hợp.
5. Áp dụng quyền truy cập và business rules.
6. Trả nội dung và nguồn trích dẫn.

Không cộng raw BM25 score với cosine score một cách trực tiếp nếu chưa chuẩn hóa/calibrate. Hai score có thang đo và phân bố khác nhau.

### 19.2. Khi nào chỉ dùng vector search?

Vector-only có thể phù hợp với truy vấn ngôn ngữ tự nhiên và corpus nội dung tương đối đồng nhất. Với mã định danh, SKU, số hiệu tài liệu hoặc tên riêng, lexical search thường rất quan trọng.

Đánh giá theo tập query thực tế thay vì mặc định vector search luôn tốt hơn BM25.

## 20. Thiết kế mapping production

Một index production nên lưu vector và metadata cần cho retrieval:

```http
PUT /knowledge-chunks-v1
{
  "mappings": {
    "properties": {
      "chunk_id": {
        "type": "keyword"
      },
      "document_id": {
        "type": "keyword"
      },
      "model_id": {
        "type": "keyword"
      },
      "model_version": {
        "type": "keyword"
      },
      "language": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 768,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

Ở đây 768 chỉ là ví dụ. Phải thay bằng dimensions thực tế của model đã chọn.

### 20.1. Không đặt dimensions theo ví dụ

Nếu model thực tế trả 1024 chiều, mapping phải dùng 1024. Không giữ 768 chỉ vì ví dụ trong tài liệu.

### 20.2. Giữ model metadata nhất quán

Có thể lưu model ID/version để audit và filter. Nhưng filter model metadata không biến vector spaces khác nhau thành tương thích. Chỉ query vector từ model phù hợp mới được so sánh với vector của index đó.

### 20.3. Tách index theo model version khi cần

Nếu phải phục vụ nhiều model cùng lúc, dùng index hoặc field riêng có mapping và metadata rõ ràng. Alias có thể giúp ứng dụng chuyển index version mà không thay đổi endpoint công khai.

## 21. Tích hợp Java và Spring Data Elasticsearch

Trong Java, biểu diễn vector thường là mảng số thực hoặc list float. Cần validate trước khi serialize.

Ví dụ pseudocode:

```java
record EmbeddingVector(String modelVersion, float[] values) {
    EmbeddingVector {
        if (values == null || values.length != 768) {
            throw new IllegalArgumentException("Unexpected vector dimensions");
        }

        for (float value : values) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Vector contains non-finite value");
            }
        }
    }
}
```

Đây là pseudocode với dimensions minh họa là 768. Trong production, dimensions nên lấy từ cấu hình model/index đã quản lý, không hard-code không kiểm soát.

### 21.1. Normalize cho dot product

Pseudocode chuẩn hóa unit vector:

```java
static float[] normalize(float[] vector) {
    double sumSquares = 0.0;

    for (float value : vector) {
        sumSquares += (double) value * value;
    }

    double norm = Math.sqrt(sumSquares);
    if (norm == 0.0) {
        throw new IllegalArgumentException("Zero vector cannot be normalized");
    }

    float[] result = new float[vector.length];
    for (int i = 0; i < vector.length; i++) {
        result[i] = (float) (vector[i] / norm);
    }

    return result;
}
```

Áp dụng cùng quy trình cho query và document vectors nếu metric yêu cầu unit normalization. Nếu dùng cosine, không cần normalize chỉ để tính cosine, trừ khi model/pipeline có lý do riêng.

### 21.2. Java API Client và kNN

Tên builder có thể khác giữa các phiên bản Java API Client. Về cấu trúc, request cần:

- Index hoặc alias.
- Dense vector field.
- Query vector có đúng dimensions.
- k và num_candidates.
- Filter nghiệp vụ.
- Size của Search API response.

Mã giả:

```java
// Pseudocode: API builder phụ thuộc phiên bản Java API Client.
SearchRequest request = buildSearchRequest(
    indexAlias,
    knnField("embedding"),
    queryVector,
    k,
    numCandidates,
    trustedFilters
);

SearchResponse<KnowledgeChunk> response = client.search(
    request,
    KnowledgeChunk.class
);
```

Không nối JSON Query DSL trực tiếp từ input người dùng. Dùng builder hoặc serializer có kiểm soát.

### 21.3. Spring Data Elasticsearch

Spring Data Elasticsearch có thể map dense vector qua các abstraction/client phù hợp với phiên bản. Khả năng biểu diễn kNN, vector field và response metadata phụ thuộc phiên bản Spring Data và Elasticsearch Java API Client.

Khi tích hợp:

- Kiểm tra mapping thực tế trên cluster.
- Kiểm tra cách serialize float array.
- Xác minh dimensions trước khi gửi.
- Kiểm tra request kNN và filter.
- Đọc score như similarity score, không mặc định là cosine thô.
- Version hóa model và pipeline.
- Có test cho vector mismatch và vector không hữu hạn.

## 22. Bài lab tổng hợp

Lab dùng index `semantic-docs-lab` với vector 4 chiều đã tạo ở mục 12.

### Bài A — Kiểm tra mapping

```http
GET /semantic-docs-lab/_mapping
```

Xác minh embedding là dense_vector, dims bằng 4, index bật và similarity là cosine.

### Bài B — Index document vectors

Index bốn document mẫu ở mục 12. Xác minh mỗi vector có đúng bốn giá trị số hữu hạn.

### Bài C — kNN search

Chạy query vector bốn chiều và lấy top 2. Ghi lại document ID và score thực tế từ cluster.

### Bài D — Thử dimension mismatch

Gửi query vector ba chiều và năm chiều. Ghi nhận lỗi. Không thay đổi mapping production để làm request sai chạy được.

### Bài E — Thử metric khác trên index lab mới

Tạo một index khác với `similarity: dot_product`. Chuẩn hóa cả document và query vectors về unit length trước khi index/search. So sánh thứ tự kết quả với cosine trên vector đã chuẩn hóa.

### Bài F — L2 norm

Tạo index lab riêng dùng `similarity: l2_norm`. Dùng vector nhỏ có thể tính tay để hiểu vector gần hơn sẽ được xếp hạng cao hơn.

### Bài G — Script score

Chạy `script_score` với cosineSimilarity trên subset category audio. So sánh kết quả exact với approximate kNN.

### Bài H — Filter

Thêm filter category hoặc trạng thái. Xác minh chỉ document hợp lệ tham gia vector retrieval. Thử so sánh knn filter với post_filter để thấy khác biệt số hit.

### Bài I — Benchmark num_candidates

Thử nhiều mức num_candidates. Ghi Recall@k so với exact scoring, p95 latency và CPU. Dùng corpus lớn hơn lab nếu muốn đánh giá hiệu năng.

### Bài J — Ghi kết quả

| Cấu hình | Metric | Dimensions | k | num_candidates | Recall@k | p95 latency |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| A | cosine | 4 | … | … | … | … |
| B | dot_product | 4 | … | … | … | … |
| C | l2_norm | 4 | … | … | … | … |

Các giá trị đo phải lấy từ cluster thực tế. Không suy đoán score hoặc latency.

## 23. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Vector length không khớp dims | Model/index config không đồng nhất | Validate dimensions trước ingest/query |
| Cùng dims nhưng khác model | Vector spaces không tương thích | Tách index/model version hoặc re-embed |
| Dùng dot_product với vector float chưa normalize | Vi phạm giả định unit vector | Normalize cả document và query vectors |
| Normalize vector MIPS tùy tiện | Làm mất thông tin magnitude | Theo hướng dẫn model |
| Dùng cosine với zero vector | Norm bằng 0 | Loại vector lỗi hoặc tạo embedding lại |
| Nhầm score với metric thô | Elasticsearch biến đổi score để ranking | Diễn giải theo metric và phiên bản |
| num_candidates quá thấp | ANN bỏ sót neighbor tốt | Benchmark và tăng candidate count |
| num_candidates quá cao | Tốn CPU và latency | Chọn theo recall/latency SLO |
| Chỉ dùng script_score trên corpus lớn | Chấm điểm exhaustive quá tốn kém | Filter trước hoặc dùng ANN |
| post_filter làm thiếu kết quả | Lọc sau khi chọn neighbor | Dùng prefilter khi điều kiện phải áp dụng trước |
| Trộn model version trong cùng vector field | Không cùng embedding space | Version hóa index và pipeline |
| Dimensions quá lớn không cần thiết | Tốn storage và compute | Benchmark model/dimension nhỏ hơn |
| Ép float sang byte không có quantization | Mất thông tin và sai scale | Dùng quantization strategy được thiết kế |
| Chọn metric theo mặc định | Không khớp mục tiêu model | Kiểm tra model docs và đánh giá retrieval |

## 24. Checklist trước khi triển khai production

- [ ] Xác định embedding model và version.
- [ ] Xác minh model output dimensions.
- [ ] Khai báo dense_vector mapping với dimensions phù hợp.
- [ ] Chọn element type theo output và quantization strategy.
- [ ] Chọn similarity theo hướng dẫn model.
- [ ] Xác định normalization strategy.
- [ ] Validate độ dài vector và giá trị hữu hạn.
- [ ] Không trộn vector spaces khác nhau.
- [ ] Chọn index true/false theo ANN hoặc exact use case.
- [ ] Benchmark k, num_candidates và filter selectivity.
- [ ] Đánh giá ANN recall bằng exact baseline.
- [ ] Đo p50/p95/p99 latency, throughput và tài nguyên.
- [ ] Ước tính storage cả vector lẫn HNSW/metadata.
- [ ] Kiểm tra quantization ảnh hưởng recall.
- [ ] Version hóa chunking và preprocessing.
- [ ] Bảo đảm tenant và authorization filters ở backend.
- [ ] Có kế hoạch re-embedding/reindex khi đổi model.
- [ ] Kiểm thử Java/Spring serialization và dimension mismatch.
- [ ] Có benchmark trên dữ liệu và query đại diện.

## 25. Câu hỏi tự kiểm tra

1. Dense vector là gì và embedding model tạo ra nó như thế nào?
2. Dimensions biểu thị điều gì?
3. Dimensions có phải số token của văn bản không?
4. Vì sao mapping và query vector phải có cùng dimensions?
5. Hai model tạo vector cùng số chiều có mặc định tương thích không?
6. Cosine similarity đo điều gì?
7. Dot product khác cosine ở điểm nào?
8. Vì sao dot_product với float vectors cần unit normalization?
9. L2 norm xếp hạng vector theo nguyên tắc nào?
10. Khi nào max_inner_product phù hợp?
11. Vì sao zero vector không dùng được với cosine?
12. Elasticsearch biến đổi similarity thành score như thế nào?
13. `index` trong dense_vector mapping kiểm soát điều gì?
14. kNN approximate khác script_score exact ra sao?
15. num_candidates ảnh hưởng recall và latency thế nào?
16. Filter trong knn khác post_filter thế nào?
17. HNSW giúp tìm nearest neighbor ra sao?
18. Quantization có lợi ích và đánh đổi gì?
19. Dimensions ảnh hưởng storage và compute thế nào?
20. Khi đổi embedding model, vì sao thường phải re-embed?
21. Vì sao cần lưu model version và chunking strategy?
22. Khi nào nên kết hợp lexical search với vector search?
23. Làm thế nào đánh giá Recall@k của ANN?
24. Cần kiểm tra gì trước khi serialize vector từ Java?

**Ghi nhớ:** Dimensions là số phần tử của embedding do model tạo ra; mapping, document vector và query vector phải khớp nhau. Cosine tập trung vào góc, dot product phụ thuộc độ lớn và với float vector cần unit normalization, L2 đo khoảng cách Euclidean, còn maximum inner product giữ ý nghĩa inner product theo model. Dùng kNN/HNSW cho retrieval quy mô lớn, script_score làm exact baseline trên tập phù hợp. Version hóa model, preprocessing và chunking; đánh giá recall, latency và chi phí trước khi chọn cấu hình production.
