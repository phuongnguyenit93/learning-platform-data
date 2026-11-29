# Lập quy trình chẩn đoán sai số chiều, sai schema và kết quả rỗng

Một ứng dụng Spring AI có thể khởi động bình thường nhưng vẫn ghi vector thất bại, truy vấn không trả Document hoặc trả kết quả có vẻ hợp lý nhưng sai nội dung. Ba nhóm nguyên nhân thường gặp là vector dimension không tương thích, schema/collection không khớp với cấu hình ứng dụng, và truy vấn bị loại hết bởi dữ liệu, filter hoặc similarity threshold.

Chẩn đoán đúng cần tách ba lớp: **embedding được tạo ra**, **cấu trúc và dữ liệu đang lưu trong VectorStore**, và **điều kiện của truy vấn**. Chỉ nhìn exception ở tầng controller thường không đủ. Cùng một triệu chứng có thể bắt nguồn từ model đã đổi, ứng dụng kết nối nhầm database, collection rỗng, metadata filter sai kiểu hoặc ngưỡng similarity quá cao.

Bài viết xây dựng một runbook có thể áp dụng cho Spring AI với PgVector, Chroma, Qdrant, Milvus và các VectorStore khác. Quy trình ưu tiên thu thập bằng chứng, kiểm tra không phá hủy, cô lập từng điều kiện truy vấn và chỉ thay đổi schema sau khi đã có kế hoạch chuyển dữ liệu.

## 1. Nhận diện ba nhóm lỗi

| Nhóm lỗi | Biểu hiện thường thấy | Lớp cần kiểm tra đầu tiên |
|---|---|---|
| Sai số chiều (dimension mismatch) | Write/query bị từ chối, lỗi vector dimension hoặc vector length | EmbeddingModel và dimension của index/table/collection |
| Sai schema | Không tìm thấy table/collection, thiếu cột, sai database/schema, lỗi extension hoặc field mapping | Kết nối, schema thực tế và cấu hình VectorStore |
| Kết quả rỗng | API trả danh sách rỗng dù ứng dụng không báo lỗi | Dữ liệu đã ingest, collection/namespace, filter, topK và threshold |

Cần phân biệt **lỗi kỹ thuật** với **kết quả hợp lệ nhưng không có dữ liệu phù hợp**. Ví dụ, một filter không khớp Document nào có thể trả danh sách rỗng mà không có exception. Ngược lại, truy vấn thành công không chứng minh embedding space đang đúng: hai model khác nhau nhưng cùng số chiều có thể tạo ra vector không tương thích mà database vẫn chấp nhận.

## 2. Quy tắc nền tảng: ba điều phải tương thích

Để retrieval có ý nghĩa, ba thành phần phải thống nhất:

1. **Width/dimension:** số phần tử của vector do model tạo ra phải tương thích với vector field hoặc index.
2. **Embedding space:** vector tài liệu và vector truy vấn phải được tạo trong cùng không gian biểu diễn, thường là cùng model và cùng cấu hình.
3. **Query side:** query embedding phải dùng đúng model, task type và preprocessing tương ứng với vector đã lưu.

Dimension chỉ kiểm tra được độ dài. Nó không chứng minh hai vector có cùng ý nghĩa. Nếu một model tạo vector 768 chiều và model khác cũng tạo vector 768 chiều, database có thể chấp nhận cả hai; kết quả tìm kiếm trộn hai embedding space vẫn có thể vô nghĩa.

Một số embedding provider còn phân biệt cách mã hóa cho document và query, chẳng hạn input type hoặc task type riêng. Trường hợp này phải dùng cấu hình đúng cho từng phía theo hướng dẫn của provider. Không tự đổi model hoặc chế độ embedding ở query path trong khi dữ liệu cũ vẫn được tạo bằng cấu hình khác.

### 2.1. Ghi nhận fingerprint của embedding

Với mỗi batch ingest, nên lưu thông tin kỹ thuật có thể dùng để truy vết:

| Thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| provider | openai, ollama, mistral | Xác định nhà cung cấp |
| model | text-embedding-model-A | Xác định model |
| model revision | version hoặc deployment ID | Phát hiện model được cập nhật |
| dimension | 768, 1024, 1536 | So sánh với index |
| task/input type | document, query | Kiểm tra chế độ embedding |
| preprocessing version | chunk-normalization-v2 | Phát hiện thay đổi tiền xử lý |
| corpus version | knowledge-2026-11 | Xác định tập dữ liệu đã ingest |

Có thể lưu các giá trị này trong manifest ingestion, cấu hình triển khai hoặc metadata quản trị. Không nhất thiết phải đưa toàn bộ vào metadata của từng chunk nếu điều đó làm tăng kích thước và chi phí; điều quan trọng là có thể xác định chính xác model và pipeline đã tạo dữ liệu.

## 3. Thu thập bằng chứng trước khi sửa

Khi gặp lỗi, trước tiên ghi lại cấu hình và thời điểm xảy ra. Không drop table, xóa collection, đổi dimension hoặc ingest lại toàn bộ corpus trong bước đầu.

### 3.1. Thông tin ứng dụng

Thu thập:

- Spring AI BOM và phiên bản starter VectorStore.
- Provider đang dùng: PgVector, Chroma, Qdrant, Milvus hoặc provider khác.
- EmbeddingModel provider, model ID và cấu hình dimension.
- Tên database, schema, table, collection, namespace hoặc tenant.
- Các thuộc tính initialize-schema, dimensions, table/collection name và metadata field.
- SearchRequest thực tế: query, topK, threshold và filter.
- Thời điểm ingest gần nhất và kết quả job.
- Request ID, batch ID hoặc trace ID đã được kiểm soát để đối chiếu log.

### 3.2. Bằng chứng từ VectorStore

Ghi nhận:

- Table hoặc collection mà ứng dụng thực sự đang truy cập.
- Số Document đã ghi và số Document hiện có.
- Dimension khai báo trong vector field/index.
- Dimension thực tế của vector mẫu nếu backend cho phép đọc.
- Tên và kiểu các field content, metadata, embedding, ID.
- Index và metric similarity đã cấu hình.
- Tenant/database/namespace/partition đang được chọn.
- Filter có bao nhiêu kết quả trước và sau khi áp dụng.

### 3.3. Bằng chứng từ embedding provider

Với một chuỗi chẩn đoán không chứa dữ liệu nhạy cảm, gọi cùng EmbeddingModel đang được inject vào VectorStore và ghi lại:

- Số chiều của vector.
- Model/provider thực tế.
- Có lỗi timeout, rate limit hoặc fallback model không.
- Document và query có dùng cùng cấu hình embedding space không.

Không ghi raw query, tài liệu khách hàng, API key hoặc toàn bộ vector vào log production. Khi cần so sánh vector, dùng dữ liệu kiểm thử đã được phê duyệt.

## 4. Quy trình chẩn đoán tổng thể

Thực hiện theo thứ tự sau để mỗi bước loại trừ một nhóm nguyên nhân:

~~~text
Bắt đầu từ request hoặc batch lỗi
             |
             v
Xác nhận endpoint và target store
             |
             v
Kiểm tra embedding model + dimension
             |
             v
Kiểm tra schema / collection / namespace
             |
             v
Kiểm tra số lượng dữ liệu đã ghi
             |
             v
Chạy search tối giản:
không filter, threshold thấp, topK > 0
             |
       +-----+------+
       |            |
     Có kết quả   Rỗng
       |            |
       v            v
Thêm filter      Kiểm tra ingest,
từng điều kiện   target và embedding
       |            |
       v            v
Kiểm tra         Thử direct backend
threshold        query và query embedding
       |            |
       +-----+------+
             |
             v
Xác nhận metric, ranking và kết quả
             |
             v
Chọn remediation có migration plan
~~~

Nếu thao tác write thất bại, ưu tiên xử lý dimension và schema trước. Nếu write thành công nhưng search rỗng, không nên mặc định schema sai; hãy kiểm tra target, count, filter và threshold.

## 5. Chẩn đoán sai số chiều

### 5.1. Dấu hiệu

Các biểu hiện thường gặp:

- Database báo vector dimension khác với column/index.
- Provider từ chối ghi vì số phần tử không đúng.
- Một batch bị reject dù các Document trước đó đã ghi thành công.
- Một collection/index vừa đổi embedding model.
- Query embedding có dimension khác với document embedding.
- Ứng dụng chạy được sau deploy nhưng truy vấn bắt đầu lỗi vì model hoặc cấu hình mới.

Thông báo lỗi cụ thể phụ thuộc backend. Không nên viết logic bắt exception dựa trên một chuỗi thông báo cố định; hãy phân loại theo operation, provider error code và nguyên nhân gốc.

### 5.2. Đo dimension từ EmbeddingModel

Ví dụ với Spring AI:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Component;

@Component
public class EmbeddingDiagnostics {

    private final EmbeddingModel embeddingModel;

    public EmbeddingDiagnostics(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public int measureDimension() {
        float[] vector = embeddingModel.embed(
            "Chuỗi kiểm tra dimension không chứa dữ liệu nhạy cảm."
        );

        if (vector == null || vector.length == 0) {
            throw new IllegalStateException(
                "EmbeddingModel returned an empty vector"
            );
        }

        return vector.length;
    }
}
~~~

Chạy phép đo bằng đúng bean, profile, credentials và model deployment mà service production sử dụng. Một script chạy trên máy cá nhân với model khác không chứng minh ứng dụng đang dùng đúng dimension.

Nếu provider có nhiều deployment hoặc alias, ghi lại model/deployment ID thực tế. Một alias có thể được trỏ sang model revision khác mà code không đổi.

### 5.3. So sánh document và query embedding

Trong cùng một cấu hình, đo dimension của cả hai loại input:

~~~java
float[] documentVector = embeddingModel.embed(
    "Nội dung mẫu dùng để kiểm tra document embedding."
);

float[] queryVector = embeddingModel.embed(
    "Câu hỏi mẫu dùng để kiểm tra query embedding."
);

if (documentVector.length != queryVector.length) {
    throw new IllegalStateException(
        "Document and query embedding dimensions differ"
    );
}
~~~

Đoạn kiểm tra này chỉ xác nhận độ dài khi cả hai lời gọi dùng cùng EmbeddingModel. Nếu hệ thống dùng hai model hoặc hai adapter riêng cho document/query, hãy kiểm tra từng bean và xác nhận chúng thuộc cùng embedding space theo tài liệu provider.

### 5.4. So sánh với dimension của store

Dimension của model không phải dimension của index đang tồn tại. Cần đọc cả hai:

| Nguồn | Cần xác định |
|---|---|
| EmbeddingModel | Dimension được tạo ra tại runtime |
| PgVector column | vector(n) hoặc kiểu vector không giới hạn dimension |
| Chroma collection | Dimension đã được xác lập bởi vector đầu tiên |
| Qdrant collection | Kích thước vector và distance metric của named vector |
| Milvus collection | Dimension của vector field và schema collection |
| Elasticsearch/OpenSearch | dims của dense_vector mapping |
| Pinecone | Dimension khai báo trên index |

Nếu store đã tồn tại, không suy dimension chỉ từ cấu hình EmbeddingModel mới. Đọc cấu trúc thực tế từ backend.

### 5.5. Trường hợp cùng dimension nhưng khác embedding space

Đây là trường hợp nguy hiểm vì thường không có exception.

Ví dụ:

- Corpus được ingest bằng model A, 768 chiều.
- Sau deploy, query được embed bằng model B, cũng 768 chiều.
- Database chấp nhận query vector.
- Search trả về top-k bình thường nhưng ranking không còn đáng tin cậy.

Cách xác minh:

1. Kiểm tra manifest của batch ingest.
2. Kiểm tra model ID/revision ở runtime query.
3. Kiểm tra task type hoặc input mode.
4. Kiểm tra preprocessing và normalization.
5. Chạy một tập query chuẩn có relevance labels.
6. So sánh Recall@k, MRR hoặc nDCG trước và sau thay đổi.

Không dùng việc query trả về Document để kết luận embedding space tương thích.

## 6. Chẩn đoán sai schema

Sai schema có thể xuất hiện khi ứng dụng trỏ nhầm database, schema, table, collection hoặc khi cấu trúc backend khác với mapping mà Spring AI mong đợi.

### 6.1. Dấu hiệu

- Table hoặc collection không tồn tại.
- Thiếu cột ID, content, metadata hoặc embedding.
- Kiểu dữ liệu embedding không đúng.
- Không có extension hoặc index cần thiết.
- Spring AI không thể khởi tạo VectorStore.
- Ứng dụng chạy được nhưng đọc một table khác với nơi batch ingestion đã ghi.
- Lỗi quyền truy cập schema/table.
- Filter báo lỗi do metadata field hoặc kiểu dữ liệu không phù hợp.

### 6.2. Kiểm tra cấu hình và schema thực tế

Đối chiếu hai phía:

| Cấu hình ứng dụng | Đối tượng cần xác minh |
|---|---|
| JDBC URL / database | Database mà connection thực sự mở |
| schema-name | Schema chứa table |
| table-name | Tên table vector |
| content-field-name | Cột văn bản |
| metadata-field-name | Cột metadata |
| embedding-field-name | Cột vector |
| tenant/database/collection | Đúng phạm vi dữ liệu trên vector database |
| namespace/partition | Đúng namespace hoặc partition đã ingest |

Không chỉ xem application.yml. Environment variable, profile, secret và config server có thể ghi đè cấu hình file.

### 6.3. initialize-schema không phải công cụ tự sửa mọi schema

Nhiều VectorStore của Spring AI yêu cầu bật schema initialization rõ ràng. Ví dụ PgVectorStore mặc định không tự khởi tạo schema nếu chưa bật initialize-schema.

Cần hiểu sự khác nhau:

- Initialization có thể tạo các object còn thiếu theo cấu hình hiện tại.
- Initialization không có nghĩa tự động chuyển đổi mọi schema cũ sang cấu trúc mới.
- Initialization không sửa sai database URL hoặc sai collection name.
- Initialization không tự khắc phục vector dimension của dữ liệu đã tồn tại.
- Nếu bảng đã có nhưng sai kiểu cột, cần migration có kiểm soát.

Không bật chế độ xóa bảng hoặc remove-existing-table chỉ để làm hết lỗi khởi động. Một cấu hình có thể drop dữ liệu hiện có.

## 7. Chẩn đoán schema PgVector

PgVector là trường hợp phổ biến trong Spring AI vì schema nằm trong PostgreSQL và có thể kiểm tra bằng SQL.

### 7.1. Các extension cần có

Tài liệu Spring AI PgVector hiện hành yêu cầu PostgreSQL có các extension:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
~~~

Việc tạo extension cần quyền phù hợp. Nếu database do DBA quản lý, hãy yêu cầu cấp extension theo quy trình quản trị. Không cấp quyền superuser cho ứng dụng chỉ để vượt qua lỗi khởi tạo.

### 7.2. Kiểm tra database và search_path

~~~sql
SELECT
    current_database() AS database_name,
    current_schema() AS current_schema,
    current_user AS database_user;

SHOW search_path;
~~~

Kết quả giúp xác nhận connection đang dùng database, user và schema nào. Một ứng dụng có thể kết nối thành công nhưng vào database khác với database chứa dữ liệu ingest.

### 7.3. Kiểm tra extension

~~~sql
SELECT extname, extversion
FROM pg_extension
WHERE extname IN ('vector', 'hstore', 'uuid-ossp')
ORDER BY extname;
~~~

Nếu thiếu extension, xác định quyền và phiên bản PostgreSQL/pgvector trước khi cài đặt. Không chạy lệnh cài extension trên nhầm database.

### 7.4. Kiểm tra table và column

~~~sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_name = 'vector_store'
ORDER BY table_schema;
~~~

Sau khi biết schema thực tế, kiểm tra kiểu cột:

~~~sql
SELECT
    column_name,
    data_type,
    udt_name,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'vector_store'
ORDER BY ordinal_position;
~~~

Với PgVectorStore mặc định, tài liệu Spring AI minh họa các cột ID, content, metadata và embedding. Cột embedding thường có kiểu vector với dimension được khai báo khi tạo bảng. Nếu ứng dụng dùng custom schema/table/column, đối chiếu với các property tương ứng.

Có thể xem kiểu đầy đủ, bao gồm vector dimension, bằng catalog PostgreSQL:

~~~sql
SELECT
    a.attname AS column_name,
    format_type(a.atttypid, a.atttypmod) AS column_type
FROM pg_attribute a
JOIN pg_class c ON c.oid = a.attrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relname = 'vector_store'
  AND a.attnum > 0
  AND NOT a.attisdropped
ORDER BY a.attnum;
~~~

Kết quả có thể hiển thị embedding là vector(1536), vector(768) hoặc vector không khai báo dimension. Hãy so sánh với dimension runtime và cấu hình store.

### 7.5. Kiểm tra số lượng và dimension dữ liệu

~~~sql
SELECT COUNT(*) AS document_count
FROM public.vector_store;

SELECT
    vector_dims(embedding) AS dimensions,
    COUNT(*) AS row_count
FROM public.vector_store
WHERE embedding IS NOT NULL
GROUP BY vector_dims(embedding)
ORDER BY dimensions;
~~~

Truy vấn thứ hai dùng được khi cột embedding lưu vector có dimension truy vấn được. Nếu column được khai báo vector(n), dữ liệu đã bị ràng buộc theo dimension đó. Nếu column là vector không giới hạn, kiểm tra dữ liệu thực tế càng quan trọng.

### 7.6. Kiểm tra cấu hình PgVectorStore

Các property thường cần đối chiếu:

| Property | Ý nghĩa |
|---|---|
| spring.ai.vectorstore.pgvector.dimensions | Dimension dùng khi tạo vector column |
| spring.ai.vectorstore.pgvector.initialize-schema | Cho phép khởi tạo schema |
| spring.ai.vectorstore.pgvector.schema-name | Schema chứa table |
| spring.ai.vectorstore.pgvector.table-name | Tên table |
| spring.ai.vectorstore.pgvector.content-field-name | Cột nội dung |
| spring.ai.vectorstore.pgvector.metadata-field-name | Cột metadata |
| spring.ai.vectorstore.pgvector.embedding-field-name | Cột vector |
| spring.ai.vectorstore.pgvector.schema-validation | Kiểm tra schema/table name |

Nếu không cấu hình dimensions, PgVectorStore có thể lấy dimension từ EmbeddingModel khi tạo schema. Dimension được dùng lúc tạo cột; đổi dimension về sau đòi hỏi cấu trúc bảng mới hoặc migration. Schema validation hữu ích khi dùng custom schema/table name.

### 7.7. Thử truy vấn trực tiếp

Dùng một vector mẫu có đúng dimension của cột. Ví dụ dưới đây chỉ dành cho bảng thử nghiệm vector(3):

~~~sql
SELECT
    id,
    embedding <=> '[0.1, 0.2, 0.3]'::vector AS cosine_distance
FROM public.vector_store
ORDER BY embedding <=> '[0.1, 0.2, 0.3]'::vector
LIMIT 5;
~~~

Không chạy nguyên ví dụ vector(3) trên cột vector(1536). Thay bằng query embedding thật đã được tạo từ đúng model và dimension. Mục đích là xác nhận PostgreSQL có thể đọc vector, áp dụng operator và trả nearest neighbors.

## 8. Schema của các VectorStore khác

Không phải mọi backend đều dùng bảng SQL. Cần kiểm tra đúng object model của provider.

| Backend | Những điểm cần kiểm tra |
|---|---|
| Chroma | Host, tenant, database, collection, collection dimension, metadata keys |
| Qdrant | Endpoint, collection, vector name, size, distance, payload schema và filter |
| Milvus | Endpoint, database, collection, vector field, dimension, scalar fields, index và load state |
| Elasticsearch/OpenSearch | Index name, mapping, dense_vector field, dims, similarity và metadata mapping |
| Pinecone | Index name, dimension, metric và namespace |
| Redis | Index name, vector field, dimension, algorithm và key prefix |

Một số store giữ dimension từ vector đầu tiên; store khác khai báo dimension ngay khi tạo collection/index. Một số provider kiểm tra dimension trước khi ghi, trong khi một số kiểu dữ liệu hoặc cấu hình không giới hạn dimension có thể để database quyết định. Luôn kiểm tra cấu trúc đã tồn tại, không suy từ tên property hoặc starter.

Với Qdrant, kiểm tra collection có named vector hay vector mặc định và request đang truy vấn đúng vector name. Với Milvus, xác nhận collection đã được load và vector field trong schema có đúng dimension. Với Elasticsearch/OpenSearch, mapping của index có thể không tự thay đổi chỉ vì ứng dụng đã đổi cấu hình.

## 9. Chẩn đoán kết quả rỗng

Nếu không có exception nhưng search trả danh sách rỗng, kiểm tra theo các lớp dưới đây.

### 9.1. Lớp dữ liệu

- Batch ingestion có hoàn tất không?
- Có Document nào được gửi vào VectorStore không?
- Có batch nào bị reject hoặc retry thất bại không?
- Document có content rỗng sau parser/chunking không?
- ID có bị ghi vào collection khác không?
- Có thao tác delete hoặc cleanup sau ingestion không?

Bắt đầu bằng số lượng dữ liệu ở backend. Nếu count bằng 0, điều tra ingestion trước khi điều chỉnh query.

### 9.2. Lớp target

Xác nhận truy vấn đang đi tới cùng:

- Database.
- Schema/table.
- Collection.
- Tenant.
- Namespace.
- Partition.
- Index alias.

Một lỗi phổ biến là writer dùng collection A nhưng reader dùng collection B. Cả hai thao tác đều có thể thành công, nhưng reader luôn trả rỗng.

### 9.3. Lớp filter

Tạm bỏ metadata filter trong một lần thử có kiểm soát. Nếu kết quả xuất hiện, thêm lại từng điều kiện một.

Ví dụ:

~~~java
SearchRequest baseline = SearchRequest.builder()
    .query(query)
    .topK(10)
    .similarityThreshold(0.0)
    .build();

List<Document> allCandidates =
    vectorStore.similaritySearch(baseline);
~~~

Sau đó thử filter đơn giản:

~~~java
SearchRequest filtered = SearchRequest.builder()
    .query(query)
    .topK(10)
    .similarityThreshold(0.0)
    .filterExpression("language == 'vi'")
    .build();

List<Document> filteredResults =
    vectorStore.similaritySearch(filtered);
~~~

Nếu baseline có kết quả nhưng filtered không có, kiểm tra metadata key, kiểu dữ liệu, giá trị, cách viết hoa/thường và cách provider chuyển portable filter expression thành native filter.

Không bỏ filter ACL hoặc tenant trong production để lấy kết quả. Baseline không filter chỉ dùng trên dữ liệu kiểm thử hoặc môi trường được phép, không được làm lộ dữ liệu tenant khác.

### 9.4. Lớp threshold và topK

Spring AI SearchRequest có các tham số quan trọng:

- query: văn bản cần tìm.
- topK: số kết quả tối đa.
- similarityThreshold: ngưỡng similarity.
- filterExpression: điều kiện metadata.

Nếu threshold quá cao, tất cả candidate có thể bị loại. Để chẩn đoán, đặt threshold về mức thấp nhất được provider hỗ trợ hoặc dùng chế độ chấp nhận mọi kết quả theo semantics của store. Sau đó tăng dần và quan sát số lượng kết quả.

Đừng nhầm distance với similarity. Một số backend trả distance càng nhỏ càng tốt; abstraction có thể chuyển đổi thành similarity hoặc áp dụng threshold theo quy tắc riêng. Kiểm tra tài liệu provider để hiểu chiều điểm số.

TopK phải lớn hơn 0. Nếu topK bằng 0 hoặc bị cấu hình thành giá trị không hợp lệ, kết quả có thể rỗng hoặc request bị từ chối.

### 9.5. Lớp embedding space

Nếu backend có dữ liệu và truy vấn không filter vẫn trả kết quả nhưng kết quả không liên quan, hãy quay lại model fingerprint:

- Document được embed bằng model nào?
- Query được embed bằng model nào?
- Có đổi model alias sau khi ingest không?
- Có đổi task type hoặc input mode không?
- Có thay preprocessing, normalization hoặc ngôn ngữ không?
- Query có bị cắt cụt hoặc rewrite sai không?

Một embedding space sai thường không làm query rỗng tuyệt đối; nó thường tạo ranking kém hoặc kết quả không liên quan. Vì vậy, hãy phân biệt lỗi rỗng do filter/data với lỗi chất lượng do model mismatch.

## 10. Cô lập filter và metadata theo từng điều kiện

Metadata là nguồn gây kết quả rỗng phổ biến vì filter expression có thể hợp lệ về cú pháp nhưng không khớp dữ liệu.

Giả sử metadata được ghi như sau:

~~~java
Map<String, Object> metadata = Map.of(
    "tenantId", "tenant-a",
    "language", "vi",
    "version", 3,
    "active", true
);
~~~

Các filter cần giữ đúng kiểu:

~~~text
tenantId == 'tenant-a'
language == 'vi'
version == 3
active == true
~~~

Các giá trị sau không tương đương:

- Chuỗi "3" và số 3.
- Boolean true và chuỗi "true".
- tenant-a và TENANT-A nếu backend so sánh phân biệt chữ hoa/thường.
- status = active và status = published.

Cách cô lập:

1. Kiểm tra metadata thực tế của một Document đã lưu.
2. Thử filter chỉ với một key.
3. So sánh số lượng kết quả.
4. Thêm điều kiện thứ hai.
5. Thêm điều kiện thứ ba.
6. Kiểm tra AND/OR và toán tử in.
7. Kiểm tra null hoặc key không tồn tại.

Nếu filter được tạo từ dữ liệu client, phải validate key và value theo allowlist. Không ghép raw filter string từ request không tin cậy.

## 11. Kiểm tra metric similarity và index

Khi dữ liệu tồn tại và query trả kết quả nhưng ranking kém, kiểm tra:

- Metric được cấu hình: cosine, dot product hay Euclidean.
- Index được tạo theo đúng operator/metric.
- Vector có được normalize theo kỳ vọng không.
- Embedding model có thay đổi không.
- Candidate topK có đủ rộng không.
- Metadata filter có làm thu hẹp tập candidate quá nhiều không.

Với PgVector, toán tử và operator class của index phải tương thích với distance metric. Ví dụ cosine distance dùng operator class cosine tương ứng. Một index không phù hợp có thể ảnh hưởng hiệu năng; nó không nhất thiết làm query rỗng. Đừng kết luận schema sai chỉ vì query plan dùng sequential scan.

Để chẩn đoán, chạy query trực tiếp trên database bằng vector có dimension đúng và so sánh:

- Có row được trả về không?
- Distance có nằm trong miền hợp lý không?
- Có filter nào loại kết quả không?
- Query plan có dùng index không?
- Số candidate trước và sau filter là bao nhiêu?

Nếu kết quả trực tiếp có nhưng Spring AI trả rỗng, so sánh SQL/request mà provider tạo ra, threshold conversion và metadata filter mapping.

## 12. Mẫu SearchRequest có thể dùng làm baseline

Một baseline chẩn đoán nên đơn giản và dễ quan sát:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Câu hỏi kiểm thử đã được phê duyệt")
    .topK(10)
    .similarityThreshold(0.0)
    .build();

List<Document> results = vectorStore.similaritySearch(request);

if (results.isEmpty()) {
    // Ghi nhận empty-result metric và kiểm tra target/data/filter.
}
~~~

Baseline này không có metadata filter và đặt threshold thấp. Chỉ dùng nó trên môi trường hoặc corpus kiểm thử phù hợp với quyền truy cập. Khi có kết quả, thêm lại filter và threshold theo từng bước để tìm điều kiện gây rỗng.

Không ghi nội dung Document đầy đủ vào log. Ghi số lượng, operation, target alias, query ID, threshold và trạng thái filter là đủ cho phần lớn điều tra ban đầu.

## 13. Đối chiếu số liệu ingestion và retrieval

Tạo một bảng đối chiếu cho mỗi batch:

| Chỉ số | Nguồn | Câu hỏi |
|---|---|---|
| source_count | Reader | Có bao nhiêu nguồn đầu vào? |
| parsed_document_count | Parser | Bao nhiêu Document được tạo? |
| chunk_count | Chunker | Bao nhiêu chunk được tạo? |
| embedding_success_count | EmbeddingModel | Bao nhiêu chunk được embed? |
| vector_write_success_count | VectorStore | Bao nhiêu vector ghi thành công? |
| vector_write_failure_count | VectorStore | Bao nhiêu vector bị reject? |
| backend_row_count | Backend | Có bao nhiêu bản ghi hiện tại? |
| retrieval_candidate_count | Search | Có bao nhiêu candidate trước filter/threshold nếu backend cung cấp? |
| retrieval_result_count | Search | Có bao nhiêu Document cuối cùng? |

Các con số không nhất thiết bằng nhau: một source có thể sinh nhiều chunk, một số chunk có thể bị loại theo policy, và một số store có semantics upsert. Nhưng mọi chênh lệch phải giải thích được.

Nếu vector_write_success_count lớn hơn 0 nhưng backend_row_count bằng 0, kiểm tra target và transaction/commit. Nếu backend_row_count lớn hơn 0 nhưng retrieval_result_count bằng 0, kiểm tra query path, filter và threshold.

## 14. Quan sát lỗi bằng logs, metrics và traces

Spring AI có instrumentation cho VectorStore operations; metrics có thể phân biệt add, upsert, delete và query, cùng provider như pgvector, Chroma, Qdrant hoặc Milvus.

Nên theo dõi:

| Metric/log field | Ý nghĩa |
|---|---|
| db.system | Provider thực tế |
| db.operation.name | add, upsert, delete hoặc query |
| db.collection.name | Collection/table trong trace |
| db.vector.dimension_count | Dimension của vector khi instrumentation cung cấp |
| operation latency | Thời gian từng thao tác |
| error category | Dimension mismatch, schema error, timeout, auth hoặc filter |
| result count | Số Document trả về |
| model alias/revision | Model được dùng ở runtime |
| ingestion batch ID | Liên kết write với source batch |

Không đưa raw query, document ID số lượng lớn, tenant ID không giới hạn hoặc embedding payload vào metric labels. Dùng low-cardinality tags cho provider, operation và outcome; dùng trace/log có kiểm soát cho chi tiết request.

Khi điều tra một lần lỗi:

1. Tìm log theo request ID hoặc trace ID.
2. Xem span embedding và vector query.
3. Xác nhận provider và collection/table.
4. Đối chiếu latency, retry và exception category.
5. So sánh với metrics cùng thời điểm.
6. Ghi lại kết quả baseline search và từng filter.

## 15. Remediation khi dimension đã thay đổi

Nếu model mới có dimension khác, không thể đơn giản đổi property rồi tiếp tục ghi vào table/collection cũ có vector width cố định.

Một migration an toàn thường gồm:

1. Ghi lại model cũ, dimension cũ và số lượng dữ liệu.
2. Tạo table/collection/index mới với dimension mới.
3. Cấu hình EmbeddingModel mới và xác minh vector width.
4. Re-embed từ nguồn gốc, không dùng vector cũ để giả lập vector mới.
5. Ghi dữ liệu sang target mới bằng batch có checkpoint.
6. So sánh số lượng, metadata và relevance evaluation.
7. Chạy retrieval shadow hoặc canary.
8. Chuyển read/write routing sang target mới.
9. Giữ target cũ trong khoảng rollback đã định.
10. Chỉ xóa target cũ sau khi có phê duyệt và xác nhận backup/retention.

Với PgVector, cách ít rủi ro thường là tạo bảng mới như vector_store_v2 thay vì drop bảng đang phục vụ. Với Chroma/Qdrant/Milvus, tạo collection mới theo dimension/model mới rồi backfill. Tên target mới cần được cấu hình rõ trong ứng dụng.

Không trộn vector từ hai embedding space vào cùng collection chỉ vì dimension giống nhau.

## 16. Remediation khi schema không khớp

Chọn phương án theo nguyên nhân:

| Nguyên nhân | Cách xử lý |
|---|---|
| Sai database URL | Sửa profile/secret/config mapping rồi xác minh target |
| Sai schema/table | Sửa property hoặc provision đúng object |
| Thiếu extension | Yêu cầu DBA cài extension cần thiết |
| Thiếu table/collection | Provision theo migration hoặc bật initialize-schema trong môi trường được phép |
| Sai column type | Tạo migration và backfill sang cấu trúc mới |
| Sai metadata field | Chuẩn hóa mapping và kiểm tra filter |
| Sai namespace/tenant | Sửa routing và quyền truy cập |
| Sai index metric | Tạo index phù hợp với metric đã chọn, sau khi kiểm tra dữ liệu |

Với PgVector, custom schema/table name nên được xác thực bằng cấu hình schema validation. Tên column mặc định có thể được tùy chỉnh cho content, metadata và embedding, nhưng ID column có giới hạn theo implementation. Đọc tài liệu đúng phiên bản trước khi map một bảng legacy.

Không để ứng dụng production tự drop table để giải quyết lỗi schema. Dùng migration có version, backup và rollback plan.

## 17. Remediation khi kết quả rỗng

Nếu dữ liệu và schema đã đúng, xử lý theo thứ tự:

1. Xác nhận reader đang truy vấn đúng tenant/database/collection.
2. Chạy baseline không filter với topK dương.
3. Đặt threshold thấp theo semantics provider.
4. Kiểm tra count và một số metadata record.
5. Thêm từng filter.
6. Kiểm tra kiểu metadata và giá trị.
7. Xác minh query embedding cùng space với document embedding.
8. Kiểm tra metric/distance và cách chuyển threshold.
9. Kiểm tra collection/index đã load hoặc sẵn sàng.
10. Chạy relevance evaluation với query chuẩn.

Nếu baseline có kết quả nhưng kết quả không liên quan, đây là vấn đề ranking/embedding quality chứ không phải empty-result thuần túy. Tách hai loại sự cố để tránh thay schema hoặc ingest lại dữ liệu không cần thiết.

## 18. Các anti-pattern cần tránh

### 18.1. Drop table hoặc collection ngay khi gặp lỗi

Có thể xóa bằng chứng và dữ liệu gốc. Hãy kiểm tra schema, backup và ownership trước khi thay đổi.

### 18.2. Chỉ so sánh dimension

Cùng dimension không bảo đảm cùng embedding space. Kiểm tra model, revision, task type và preprocessing.

### 18.3. Bật initialize-schema trong mọi môi trường

Initialization không thay thế migration và có thể che giấu việc ứng dụng trỏ nhầm target. Giữ quyền tạo schema ở nơi cần thiết.

### 18.4. Bỏ toàn bộ filter để chữa lỗi production

Có thể làm lộ dữ liệu tenant khác. Baseline không filter chỉ dùng trong phạm vi dữ liệu được phép.

### 18.5. Tăng topK để chữa mọi trường hợp rỗng

Nếu filter không khớp hoặc collection sai, topK lớn hơn cũng không tạo ra dữ liệu. Tách từng lớp nguyên nhân.

### 18.6. Hạ threshold vĩnh viễn chỉ để có kết quả

Threshold thấp có thể trả nhiều nội dung không liên quan. Chỉ hạ tạm thời trong chẩn đoán rồi hiệu chỉnh bằng relevance labels.

### 18.7. Re-embed không có version và checkpoint

Job có thể tạo dữ liệu trùng, mất khả năng rollback hoặc trộn model. Dùng stable IDs, batch checkpoints và target version riêng.

### 18.8. Dựa vào log “write success” mà không kiểm tra backend

Write request thành công chưa chứng minh reader đang dùng đúng target hoặc transaction đã commit. Đối chiếu backend count và query trực tiếp.

## 19. Runbook ngắn cho sự cố production

| Bước | Hành động | Kết quả cần ghi |
|---|---|---|
| 1 | Phân loại exception hay empty result | error category / empty |
| 2 | Ghi model và dimension runtime | provider, model, dimension |
| 3 | Xác nhận target | database, schema, table/collection, tenant |
| 4 | Kiểm tra schema | field, type, dimension, index |
| 5 | Kiểm tra data count | row/document count |
| 6 | Chạy baseline search an toàn | result count, top scores |
| 7 | Thêm filter từng bước | count sau từng filter |
| 8 | Kiểm tra threshold | count trước/sau threshold |
| 9 | So sánh embedding space | model revision và task type |
| 10 | Chọn remediation | config fix, migration hoặc re-embedding |
| 11 | Đánh giá lại | Recall@k, MRR, nDCG và latency |
| 12 | Lưu incident evidence | trace ID, batch ID, thay đổi đã thực hiện |

Mỗi sự cố nên có một kết luận rõ: dimension mismatch, embedding-space mismatch, schema/target mismatch, ingest thiếu dữ liệu, filter mismatch, threshold quá cao hay ranking quality giảm. Tránh đóng incident bằng kết luận chung chung như “vector database lỗi”.

## 20. Checklist trước khi đóng sự cố

- [ ] Đã xác nhận database/collection/namespace mà writer và reader sử dụng.
- [ ] Đã đo dimension của EmbeddingModel đang chạy.
- [ ] Đã kiểm tra dimension của vector field/index/collection.
- [ ] Đã xác minh document và query embedding cùng embedding space.
- [ ] Đã ghi nhận model provider, revision và task type.
- [ ] Đã kiểm tra preprocessing và chunk version.
- [ ] Đã xác nhận schema, table/collection và column mapping.
- [ ] Đã kiểm tra extension và quyền database nếu dùng PgVector.
- [ ] Đã xác nhận initialize-schema phù hợp với môi trường.
- [ ] Đã kiểm tra số lượng Document thực tế ở backend.
- [ ] Đã chạy baseline search không filter trong phạm vi dữ liệu được phép.
- [ ] Đã kiểm tra topK và similarity threshold.
- [ ] Đã thêm lại metadata filter từng điều kiện.
- [ ] Đã kiểm tra kiểu dữ liệu và giá trị metadata.
- [ ] Đã kiểm tra distance metric và index configuration.
- [ ] Đã đối chiếu ingestion count với backend count.
- [ ] Đã ghi lại trace/log evidence mà không lộ dữ liệu nhạy cảm.
- [ ] Nếu đổi dimension, đã tạo target mới và re-embed bằng model tương ứng.
- [ ] Nếu đổi schema, đã có migration, backup và rollback plan.
- [ ] Đã chạy relevance evaluation sau khi sửa.
- [ ] Đã xác nhận không có filter hoặc quyền truy cập bị nới lỏng ngoài ý muốn.

## 21. Ghi nhớ

- Chẩn đoán phải tách embedding, schema/data và query conditions.
- Dimension là số chiều; embedding space còn phụ thuộc model, revision, task type và preprocessing.
- Hai model có cùng dimension vẫn có thể tạo vector không tương thích mà không phát sinh exception.
- Với PgVector, kiểm tra database, schema, extension, table, column type và dimension thực tế.
- initialize-schema mặc định tắt ở PgVectorStore hiện hành; bật nó không thay thế migration cho schema đã tồn tại nhưng sai.
- Với các backend collection-based, kiểm tra tenant, database, collection, namespace, vector name và dimension.
- Kết quả rỗng cần được điều tra qua count, target, filter, threshold và topK theo thứ tự.
- Thử baseline không filter chỉ trong phạm vi quyền được phép; không bỏ ACL trong production.
- Không drop table/collection hoặc re-embed toàn bộ corpus khi chưa có bằng chứng và kế hoạch rollback.
- Khi đổi dimension hoặc embedding space, tạo target mới, re-embed từ nguồn và chuyển traffic theo từng bước.
- Dùng logs, metrics, traces và relevance evaluation để xác nhận sự cố đã được khắc phục.

## Tài liệu tham khảo

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – PgVector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI – Vector Store Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [pgvector – PostgreSQL vector similarity search](https://github.com/pgvector/pgvector)
- [Spring AI – Chroma Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/chroma.html)
- [Spring AI – Qdrant Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Spring AI – Milvus Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html)

Property names, schema initialization behavior, vector dimension validation and provider-specific filter semantics can change between releases. Verify the Spring AI BOM, vector-store implementation and database version used by the application before applying a production migration.

