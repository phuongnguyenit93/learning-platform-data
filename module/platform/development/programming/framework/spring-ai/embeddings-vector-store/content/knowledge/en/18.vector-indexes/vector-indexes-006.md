# Lượng tử hóa vector và đánh đổi giữa dung lượng với độ chính xác

EmbeddingModel thường tạo vector dưới dạng số thực 32-bit (FP32). Khi kho dữ liệu có hàng triệu vector, phần vector và chỉ mục tìm kiếm có thể chiếm nhiều RAM, dung lượng đĩa và băng thông đọc. Lượng tử hóa (quantization) giảm số bit dùng để biểu diễn mỗi thành phần, nhờ đó giảm bộ nhớ và có thể tăng tốc so sánh.

Đổi lại, vector sau lượng tử hóa chỉ xấp xỉ vector gốc. Khoảng cách và thứ hạng tài liệu có thể thay đổi, làm giảm Recall@k hoặc khiến một số kết quả liên quan bị bỏ sót. Bài học này trình bày các kiểu lượng tử hóa thường gặp, cách ước lượng dung lượng, cơ chế lấy ứng viên và xếp hạng lại, cùng cách cấu hình theo backend khi dùng Spring AI VectorStore.

## 1. Lượng tử hóa vector là gì?

EmbeddingModel tạo ra vector gồm nhiều thành phần số thực. Ví dụ vector bốn chiều:

~~~text
[0.1274, -0.5831, 0.0318, 0.7442]
~~~

Với FP32, mỗi thành phần thường chiếm 32 bit, tức 4 byte. Lượng tử hóa ánh xạ các giá trị này sang một biểu diễn ít bit hơn, chẳng hạn FP16, INT8 hoặc một bit cho mỗi chiều.

Quy trình tổng quát:

~~~mermaid
flowchart TD
    A["Embedding FP32"] --> B["Bộ lượng tử hóa"]
    B --> C["Vector nén"]
    C --> D["Index và tìm kiếm gần đúng"]
    D --> E["Danh sách ứng viên"]
    E --> F["Xếp hạng lại bằng vector gốc nếu có"]
    F --> G["Top-k kết quả"]
~~~

Lượng tử hóa có thể giảm kích thước vector lưu trữ và chi phí đọc dữ liệu. Nó không tự làm giảm số chiều embedding: vector 1536 chiều vẫn có 1536 vị trí, nhưng mỗi vị trí dùng ít bit hơn hoặc được mã hóa bằng một mã ngắn.

Cần phân biệt ba việc:

- **Quantization:** giảm số bit biểu diễn mỗi thành phần hoặc mã hóa các nhóm chiều bằng codebook.
- **Dimensionality reduction:** giảm số chiều vector, ví dụ PCA hoặc model tạo embedding có ít chiều hơn.
- **ANN indexing:** tổ chức cấu trúc tìm kiếm gần đúng như HNSW hoặc IVF để tránh so sánh toàn bộ vector.

Một hệ thống có thể kết hợp cả ba, nhưng chúng giải quyết những vấn đề khác nhau và cần được đánh giá riêng.

## 2. Ước lượng dung lượng vector

Với N vector, mỗi vector có D chiều và mỗi chiều dùng B byte, dung lượng thô xấp xỉ:

\[
S = N \times D \times B
\]

Với biểu diễn một bit cho mỗi chiều:

\[
S_{bit} = N \times \left\lceil \frac{D}{8} \right\rceil
\]

Ví dụ một triệu vector, mỗi vector có 1536 chiều:

| Biểu diễn | Số bit mỗi chiều | Dung lượng thô xấp xỉ | So với FP32 |
|---|---:|---:|---:|
| FP32 | 32 bit | 6,144 GB (5.72 GiB) | 1× |
| FP16 | 16 bit | 3,072 GB (2.86 GiB) | 2× nhỏ hơn |
| INT8 | 8 bit | 1,536 GB (1.43 GiB) | 4× nhỏ hơn |
| Binary | 1 bit | 192 MB (183 MiB) | 32× nhỏ hơn |

Các con số chỉ tính phần vector thô, chưa gồm metadata, payload, ID, cấu trúc HNSW/IVF, codebook, allocator overhead, bản sao và replication. Dung lượng thực tế của database hoặc index vì vậy không giảm đúng theo tỷ lệ trong bảng.

Một số backend giữ cả vector gốc lẫn vector lượng tử hóa để có thể xếp hạng lại. Khi đó, dung lượng tổng sẽ bao gồm cả hai biểu diễn. Lợi ích có thể nằm ở việc giảm lượng dữ liệu phải nạp vào RAM hoặc đọc khi tìm kiếm, thay vì giảm toàn bộ dung lượng lưu trữ theo tỷ lệ tối đa.

## 3. Các phương pháp lượng tử hóa phổ biến

### Giảm độ chính xác dấu phẩy động: FP32 sang FP16

FP16 dùng 16 bit để biểu diễn mỗi thành phần thay vì 32 bit. Vector vẫn giữ cùng số chiều, nhưng độ chính xác số học thấp hơn.

Ưu điểm:

- Dễ hiểu và thường ít làm thay đổi hình học vector hơn các dạng lượng tử hóa mạnh.
- Dung lượng thành phần vector giảm một nửa.
- Có thể được hỗ trợ trực tiếp bởi kiểu dữ liệu hoặc index của backend.

Hạn chế:

- Vẫn cần 2 byte cho mỗi chiều.
- Giá trị rất lớn, rất nhỏ hoặc phân bố đặc biệt có thể bị làm tròn hoặc tràn phạm vi.
- Không phải mọi vector store hay mọi đường truy vấn đều hỗ trợ FP16 như nhau.

Trong pgvector, kiểu `halfvec` lưu vector half-precision. Có thể tạo index trên biểu thức ép kiểu sang `halfvec` để tìm kiếm ở độ chính xác thấp hơn, trong khi vẫn giữ cột vector gốc. Xem [pgvector — Half-Precision Vectors](https://github.com/pgvector/pgvector#half-precision-vectors).

### Scalar quantization: FP32 sang INT8

Scalar quantization lượng tử hóa từng thành phần riêng lẻ. Thay vì giữ số thực 32-bit, hệ thống ánh xạ giá trị sang một số nguyên 8-bit, thường dựa trên scale và offset hoặc các ngưỡng được ước lượng từ phân bố dữ liệu.

Một giá trị liên tục được ánh xạ vào một trong các mức rời rạc:

~~~text
Giá trị FP32  ->  lượng tử hóa  ->  mã INT8/UINT8
  0.1274                            143
 -0.5831                             21
  0.0318                            132
  0.7442                            255
~~~

Các số trong ví dụ chỉ minh họa việc ánh xạ; chúng không phải kết quả của một bộ scale/offset cụ thể.

Scalar INT8 thường giảm phần vector thô khoảng 4 lần so với FP32. Sai số phụ thuộc vào cách chọn miền lượng tử hóa, phân bố thành phần vector và outlier. Nếu miền giá trị bị chi phối bởi một số outlier, các giá trị còn lại có thể bị dồn vào ít mức lượng tử hóa hơn.

Qdrant hỗ trợ scalar quantization với INT8. Tham số `quantile` có thể loại một phần giá trị cực đoan khỏi miền dùng để lượng tử hóa; cần thử nghiệm trên chính phân bố embedding của collection. Xem [Qdrant — Scalar Quantization](https://qdrant.tech/documentation/quantization/).

### Binary quantization: một bit cho mỗi chiều

Binary quantization ánh xạ mỗi thành phần thành một bit, thường dựa trên dấu của giá trị:

~~~text
FP32:   [ 0.42, -0.18, 0.05, -0.71, 0.33 ]
Binary: [   1,     0,    1,     0,    1   ]
~~~

Mỗi chiều chỉ cần một bit, nên phần vector thô nhỏ hơn FP32 khoảng 32 lần. Khoảng cách giữa các mã nhị phân có thể được tính bằng Hamming distance, tức số bit khác nhau.

Binary quantization rất tiết kiệm nhưng làm mất thông tin về độ lớn. Hai giá trị 0.01 và 4.0 đều có thể trở thành bit 1; hai giá trị -0.01 và -4.0 đều có thể thành bit 0. Những thành phần gần 0 đặc biệt nhạy với nhiễu dấu.

Phương pháp này thường phù hợp hơn với vector có số chiều cao và phân bố được căn giữa phù hợp. Không nên bật binary quantization chỉ vì tỷ lệ nén 32× hấp dẫn; phải đo Recall@k và kiểm tra nhu cầu xếp hạng lại.

### Product quantization (PQ)

Product quantization chia vector thành nhiều subvectors. Mỗi subvector được đại diện bằng mã của một centroid trong codebook đã học từ dữ liệu.

Ví dụ vector 8 chiều được chia thành bốn nhóm, mỗi nhóm hai chiều:

~~~text
Vector gốc:
[x1, x2 | x3, x4 | x5, x6 | x7, x8]

Mỗi nhóm -> tìm centroid gần nhất -> lưu mã centroid

Mã lưu:
[c17 | c03 | c91 | c22]
~~~

Thay vì lưu toàn bộ số thực, hệ thống lưu các mã ngắn. Codebook chứa các centroid được dùng để giải mã gần đúng hoặc tính khoảng cách xấp xỉ.

Ưu điểm:

- Có thể đạt tỷ lệ nén cao hơn scalar quantization.
- Phù hợp khi số lượng vector lớn và bộ nhớ là giới hạn chính.
- Có thể tính khoảng cách gần đúng bằng bảng tra cứu.

Hạn chế:

- Cần huấn luyện hoặc xây codebook từ mẫu dữ liệu.
- Chất lượng phụ thuộc vào việc mẫu huấn luyện đại diện cho dữ liệu thật.
- Mã hóa và tính khoảng cách phức tạp hơn.
- Sai số có thể lớn hơn FP16 hoặc INT8, đặc biệt khi dữ liệu thay đổi so với phân bố lúc huấn luyện.

Qdrant và Milvus đều có các lựa chọn Product Quantization. Milvus mô tả PQ theo cách chia vector thành subvectors và mã hóa bằng codebook; một số index hỗ trợ refiner FP32 để xếp hạng lại ứng viên bằng vector độ chính xác cao. Xem [Milvus — Index Explained](https://milvus.io/docs/index-explained.md).

## 4. Đánh đổi giữa dung lượng, tốc độ và chất lượng

Lượng tử hóa không chỉ ảnh hưởng kích thước dữ liệu. Nó còn ảnh hưởng đến số lần đọc đĩa, khả năng giữ vector trong RAM, tốc độ tính khoảng cách và thứ hạng kết quả.

| Phương pháp | Mức nén thô thường gặp | Mức mất thông tin | Khi nên thử |
|---|---:|---|---|
| FP16 | 2× | Thấp đến vừa, tùy dữ liệu | Muốn giảm bộ nhớ với thay đổi nhỏ |
| Scalar INT8 | 4× | Thường thấp đến vừa | Cần giảm RAM và tăng tốc so sánh |
| Binary 1-bit | 32× | Cao hơn | Vector nhiều chiều, có thể oversample và rescore |
| Product Quantization | Phụ thuộc codebook, có thể rất cao | Phụ thuộc dữ liệu và cấu hình | Bộ nhớ là giới hạn chính, chấp nhận tinh chỉnh |

Đây là định hướng thử nghiệm, không phải bảo đảm chất lượng. Cùng một phương pháp có thể cho kết quả khác nhau giữa hai embedding model, hai ngôn ngữ hoặc hai tập dữ liệu.

Ngoài độ chính xác, cần đo:

- Recall@k so với tìm kiếm chính xác trên vector gốc.
- Precision@k, MRR hoặc nDCG nếu có nhãn liên quan.
- Latency p50/p95 và throughput.
- RAM thực tế của vector và index.
- Dung lượng đĩa, thời gian xây index và thời gian cập nhật.
- Chi phí đọc vector gốc khi rescore.
- Mức tăng số ứng viên cần lấy để bù sai số lượng tử hóa.

## 5. Oversampling và reranking để khôi phục chất lượng

Một cách phổ biến để hạn chế mất recall là dùng vector lượng tử hóa để lấy nhiều ứng viên hơn top-k cần trả về, sau đó tính lại khoảng cách bằng vector gốc.

Ví dụ ứng dụng cần 10 kết quả:

1. Tìm kiếm trên biểu diễn lượng tử hóa và lấy 50 ứng viên.
2. Đọc vector FP32 gốc của 50 ứng viên.
3. Tính lại cosine similarity hoặc distance theo metric chính.
4. Sắp xếp lại và trả về 10 kết quả đầu.

~~~mermaid
flowchart TD
    A["Query vector"] --> B["ANN trên vector lượng tử hóa"]
    B --> C["50 ứng viên"]
    C --> D["Đọc vector FP32 gốc"]
    D --> E["Tính lại khoảng cách chính xác"]
    E --> F["Sắp xếp lại"]
    F --> G["Top 10"]
~~~

Hệ số oversampling là tỷ lệ giữa số ứng viên lấy ở bước đầu và số kết quả cuối cùng. Nếu top-k là 10 và oversampling là 5×, hệ thống lấy 50 ứng viên trước khi rerank.

Oversampling quá thấp có thể bỏ lỡ tài liệu liên quan ngay từ vòng đầu; reranking không thể khôi phục ứng viên chưa được chọn. Oversampling quá cao tăng số lần đọc vector gốc và chi phí tính lại khoảng cách. Cần thử nhiều mức trên tập validation.

Qdrant hỗ trợ `rescore` để đánh giá lại ứng viên bằng vector gốc và `oversampling` để điều chỉnh số lượng ứng viên ban đầu. Tùy chọn cụ thể phụ thuộc phiên bản Qdrant và phương thức truy vấn. Xem [Qdrant — Quantization Search Parameters](https://qdrant.tech/documentation/quantization/).

## 6. Ví dụ với pgvector: halfvec và binary quantization

Spring AI PgVectorStore cung cấp API `VectorStore` để thêm Document và tìm kiếm. Các kiểu lưu trữ hoặc index lượng tử hóa là khả năng native của pgvector; không có một thuộc tính chung của `VectorStore` để bật mọi dạng quantization cho tất cả backend.

### Tìm kiếm trên halfvec

Giả sử bảng vẫn lưu embedding gốc ở kiểu `vector(1536)`. Có thể tạo HNSW index trên biểu thức ép kiểu sang `halfvec`:

~~~sql
CREATE INDEX items_embedding_half_hnsw
ON items
USING hnsw ((embedding::halfvec(1536)) halfvec_cosine_ops);
~~~

Truy vấn lấy ứng viên theo half precision:

~~~sql
SELECT id, embedding
FROM items
ORDER BY embedding::halfvec(1536) <=> CAST(:query_vector AS halfvec(1536))
LIMIT 50;
~~~

Sau đó có thể xếp hạng lại bằng cột `embedding` gốc:

~~~sql
SELECT id
FROM (
    SELECT id, embedding
    FROM items
    ORDER BY embedding::halfvec(1536)
        <=> CAST(:query_vector AS halfvec(1536))
    LIMIT 50
) AS candidates
ORDER BY embedding <=> CAST(:query_vector AS vector(1536))
LIMIT 10;
~~~

Tên bảng, cột, kiểu dữ liệu và cú pháp cast cần khớp schema thực tế. Nếu ứng dụng dùng cosine distance, operator class của index cũng phải tương ứng với cosine.

### Tìm kiếm bằng binary quantization

pgvector có hàm `binary_quantize` và kiểu `bit`. Có thể tạo expression index dùng Hamming distance:

~~~sql
CREATE INDEX items_embedding_binary_hnsw
ON items
USING hnsw (
    (binary_quantize(embedding)::bit(1536)) bit_hamming_ops
);
~~~

Lấy ứng viên theo biểu diễn nhị phân:

~~~sql
SELECT id, embedding
FROM items
ORDER BY
    binary_quantize(embedding)::bit(1536)
    <~>
    binary_quantize(CAST(:query_vector AS vector(1536)))::bit(1536)
LIMIT 50;
~~~

Rerank ứng viên bằng vector gốc:

~~~sql
SELECT id
FROM (
    SELECT id, embedding
    FROM items
    ORDER BY
        binary_quantize(embedding)::bit(1536)
        <~>
        binary_quantize(CAST(:query_vector AS vector(1536)))::bit(1536)
    LIMIT 50
) AS candidates
ORDER BY embedding <=> CAST(:query_vector AS vector(1536))
LIMIT 10;
~~~

Ví dụ minh họa mẫu truy vấn hai giai đoạn. Cần kiểm tra phiên bản pgvector, operator class và kế hoạch thực thi bằng `EXPLAIN (ANALYZE, BUFFERS)` trên database thật. Xem [pgvector — Binary Quantization](https://github.com/pgvector/pgvector#binary-quantization).

Với Spring AI, có thể dùng `PgVectorStore.getNativeClient()` để tiếp cận `JdbcTemplate` cho các truy vấn hoặc cấu hình native mà abstraction chung chưa biểu diễn. Hãy giữ phần SQL đặc thù trong repository hoặc adapter riêng; không rải truy vấn native vào mọi service nghiệp vụ.

## 7. Ví dụ với Qdrant và Milvus

### Qdrant

Qdrant cấu hình quantization ở cấp collection hoặc named vector. Ví dụ cấu hình scalar INT8 theo dạng payload API:

~~~json
{
  "quantization_config": {
    "scalar": {
      "type": "int8",
      "quantile": 0.99,
      "memory": "pinned"
    }
  }
}
~~~

Đây là phần cấu hình quantization minh họa; khi tạo hoặc cập nhật collection, cần ghép nó với vector size, distance và cấu trúc collection đang dùng. Giá trị hỗ trợ và cách cập nhật phụ thuộc phiên bản Qdrant.

Có thể bật binary hoặc product quantization nếu workload phù hợp. Qdrant giữ vector lượng tử hóa song song với vector gốc theo cấu hình của nó, cho phép dùng biểu diễn nén để tìm ứng viên và vector gốc để rescore.

Với Spring AI, nên tạo collection bằng native Qdrant API với cấu hình quantization mong muốn trước, rồi cấu hình `QdrantVectorStore` kết nối collection đó. Không dựa vào `initialize-schema` của adapter để tự suy ra quantization: adapter generic chỉ khởi tạo cấu trúc cơ bản mà nó hỗ trợ. Có thể dùng native client của QdrantVectorStore cho thao tác riêng của backend. Tham khảo [Spring AI — Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html) và [Qdrant — Quantization](https://qdrant.tech/documentation/quantization/).

### Milvus

Milvus cung cấp nhiều kiểu index và phương pháp nén như scalar quantization (ví dụ SQ8) và product quantization. SQ8 biểu diễn mỗi chiều bằng một byte, giảm phần vector thô khoảng 75% so với FP32. PQ chia vector thành subvectors và lưu mã codebook, có thể nén mạnh hơn nhưng độ chính xác phụ thuộc dữ liệu và cấu hình.

Một số index Milvus hỗ trợ refiner để tính lại khoảng cách của ứng viên bằng FP32. Đây là cùng nguyên tắc lấy ứng viên rẻ hơn rồi xếp hạng lại bằng biểu diễn chính xác hơn.

Khi dùng Spring AI MilvusVectorStore, hãy tạo schema/index theo khả năng của phiên bản Milvus trước khi kết nối nếu cấu hình quantization không nằm trong abstraction của adapter. Đọc native API và tài liệu index của phiên bản Milvus đang triển khai; không sao chép tham số index giữa các phiên bản khác nhau. Tham khảo [Milvus — Index Explained](https://milvus.io/docs/index-explained.md).

## 8. Ranh giới giữa Spring AI VectorStore và native quantization

`VectorStore` giúp ứng dụng dùng chung các thao tác như thêm Document, xóa và similarity search. Các lựa chọn lượng tử hóa thường nằm ở cấu hình collection, index hoặc kiểu cột của từng backend.

| Lớp | Trách nhiệm |
|---|---|
| EmbeddingModel | Tạo vector đầu vào, quyết định số chiều và không gian embedding |
| Spring AI VectorStore | Ghi Document, tạo embedding theo adapter và tìm kiếm qua API chung |
| Backend native configuration | Chọn kiểu vector nén, quantization, index và rescoring |
| Retrieval evaluation | Đo recall, latency, dung lượng và hiệu quả sau cấu hình |

Một trình tự tích hợp hợp lý:

1. Chọn model embedding và cố định dimensions.
2. Tạo collection/table/index bằng native API với cấu hình quantization.
3. Cấu hình Spring AI adapter trỏ đến đúng collection hoặc bảng.
4. Nạp dữ liệu và kiểm tra vector được lưu đúng số chiều.
5. Chạy tìm kiếm qua VectorStore và xác minh backend có sử dụng index/quantization dự kiến.
6. Nếu cần oversampling hoặc rescore native, tạo một adapter/repository riêng cho đường truy vấn đó.
7. Đánh giá chất lượng và chi phí trước khi bật cho toàn bộ traffic.

Không giả định `spring.ai.vectorstore.*` có một property `quantization` dùng chung cho pgvector, Qdrant và Milvus. Mỗi backend có mô hình dữ liệu, cấu hình index và khả năng native khác nhau.

## 9. Chọn phương pháp theo workload

| Đặc điểm workload | Phương án nên thử đầu tiên | Lý do |
|---|---|---|
| Corpus vừa, ưu tiên độ chính xác | FP32 | Giữ biểu diễn gốc làm baseline |
| RAM hạn chế, cần thay đổi ít | FP16/halfvec | Giảm khoảng một nửa dung lượng vector |
| Corpus lớn, cần cân bằng | Scalar INT8 | Giảm khoảng 4× phần vector thô |
| Hàng chục triệu vector, vector nhiều chiều | Binary hoặc PQ | Giảm mạnh bộ nhớ, cần benchmark kỹ |
| Cần recall cao sau nén mạnh | Quantized ANN + oversampling + reranking | Vector nén lấy ứng viên, vector gốc xếp hạng lại |
| Tập dữ liệu thay đổi liên tục | Phương pháp ít phụ thuộc huấn luyện codebook hoặc quy trình retrain rõ ràng | Hạn chế codebook không còn đại diện |

Không chọn chỉ dựa vào dung lượng. Nếu dữ liệu nhỏ đến mức FP32 vẫn nằm vừa RAM, chi phí vận hành và độ phức tạp của quantization có thể lớn hơn lợi ích.

## 10. Đánh giá chất lượng trước và sau lượng tử hóa

Cần có baseline dùng vector gốc và một tập truy vấn có nhãn liên quan. Giữ nguyên model, chunking, metadata filter và metric khi so sánh các cấu hình quantization.

Quy trình benchmark:

1. Tạo tập tài liệu và truy vấn đại diện cho workload.
2. Chạy exact search trên vector FP32 để tạo ground truth top-k.
3. Tạo cấu hình FP16, INT8, binary hoặc PQ trong collection/index thử nghiệm riêng.
4. Chạy ANN với cùng tập truy vấn, cùng metric và cùng top-k.
5. Đo Recall@k so với ground truth, đồng thời đo Precision@k, MRR hoặc nDCG nếu có relevance labels.
6. Thử nhiều mức oversampling và bật/tắt reranking bằng vector gốc.
7. Ghi RAM, dung lượng đĩa, index build time, latency p50/p95 và throughput.
8. Chọn cấu hình đáp ứng SLO chất lượng và độ trễ, sau đó kiểm thử lại trên tập test độc lập.

Bảng kết quả nên ghi:

| Cấu hình | Recall@10 | p95 latency | RAM index | Disk | Ghi chú |
|---|---:|---:|---:|---:|---|
| FP32 + HNSW | Baseline | Đo thực tế | Đo thực tế | Đo thực tế | Mốc so sánh |
| FP16 + HNSW | Đo | Đo | Đo | Đo | Kiểm tra sai số làm tròn |
| INT8 + ANN | Đo | Đo | Đo | Đo | Thử quantile/calibration |
| Binary + rerank | Đo | Đo | Đo | Đo | Thử oversampling |
| PQ + refiner | Đo | Đo | Đo | Đo | Đo thêm chi phí codebook |

Không dùng số benchmark từ tài liệu nhà cung cấp như cam kết cho dữ liệu của ứng dụng. Kết quả phụ thuộc model, phân bố vector, ngôn ngữ, metric, kích thước corpus và phần cứng.

## 11. Những lỗi thường gặp

**Chỉ nhìn tỷ lệ nén.** Giảm 32× dung lượng vector không có ích nếu Recall@k giảm quá mức hoặc rescore làm p95 latency vượt SLO. Đo đồng thời chất lượng, RAM, disk và latency.

**Bỏ vector gốc quá sớm.** Khi cần reranking, vector gốc là nguồn để khôi phục thứ hạng. Hãy xác định có giữ original vectors hay không trước khi chọn chế độ lưu trữ.

**Không oversample đủ.** Nếu vòng đầu chỉ lấy đúng top-k, một số tài liệu liên quan có thể bị loại do sai số lượng tử hóa. Thử lấy nhiều ứng viên hơn rồi rerank.

**Dùng binary cho vector có phân bố không phù hợp.** Giá trị gần 0 dễ đổi dấu và mất thông tin độ lớn. Kiểm tra phân bố từng chiều và đánh giá trên dữ liệu thật.

**Không cập nhật codebook sau khi dữ liệu thay đổi.** Product quantization phụ thuộc dữ liệu dùng để huấn luyện codebook. Nếu phân bố vector thay đổi, cần đánh giá và huấn luyện lại theo quy trình của backend.

**Nhầm quantization với giảm số chiều.** Quantization thay đổi độ chính xác biểu diễn; giảm chiều thay đổi kích thước không gian embedding. Hai thay đổi có ảnh hưởng khác nhau và có thể yêu cầu tái tạo index.

**Giữ threshold cũ sau khi nén.** Điểm khoảng cách có thể thay đổi. Hiệu chỉnh lại similarity threshold và top-k trên validation set.

**Cho rằng Spring AI có một cấu hình chung cho mọi backend.** Quantization thường là tính năng native. Kiểm tra adapter, collection/index và phiên bản backend trước khi triển khai.

## 12. Checklist trước khi bật quantization

- [ ] Đã có baseline FP32 và tập truy vấn có nhãn hoặc ground truth.
- [ ] Đã xác định mục tiêu chính: giảm RAM, giảm disk, tăng throughput hay giảm chi phí.
- [ ] Đã chọn kiểu quantization phù hợp với phân bố vector và metric.
- [ ] Đã tính dung lượng vector thô và overhead của index/metadata.
- [ ] Đã xác định có giữ vector gốc để reranking hay không.
- [ ] Đã thử oversampling và rescore trên dữ liệu thực tế.
- [ ] Đã đo Recall@k, Precision@k, MRR hoặc nDCG.
- [ ] Đã đo RAM, disk, build time, latency p50/p95 và throughput.
- [ ] Đã kiểm tra quantization ở native backend và khả năng adapter Spring AI.
- [ ] Đã hiệu chỉnh lại similarity threshold sau khi thay đổi biểu diễn.
- [ ] Có kế hoạch reindex, rollback và theo dõi sau triển khai.
- [ ] Đã kiểm thử trên tập test độc lập trước khi chuyển traffic production.

Lượng tử hóa giúp kho vector mở rộng tốt hơn khi RAM, dung lượng đĩa hoặc tốc độ đọc trở thành giới hạn. FP16 và INT8 thường là điểm bắt đầu ít rủi ro hơn; binary và product quantization có thể tiết kiệm nhiều hơn nhưng cần kiểm tra kỹ phân bố dữ liệu và chất lượng truy xuất. Với yêu cầu recall cao, hãy kết hợp lấy ứng viên bằng biểu diễn nén với xếp hạng lại bằng vector gốc. Trong Spring AI, quản lý phần lượng tử hóa ở đúng lớp native của backend, còn `VectorStore` giữ vai trò API truy xuất chung.

## Tài liệu tham khảo

- [pgvector — Half-Precision Vectors](https://github.com/pgvector/pgvector#half-precision-vectors)
- [pgvector — Binary Quantization](https://github.com/pgvector/pgvector#binary-quantization)
- [Qdrant — Quantization](https://qdrant.tech/documentation/quantization/)
- [Milvus — Index Explained](https://milvus.io/docs/index-explained.md)
- [Spring AI — PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI — Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
