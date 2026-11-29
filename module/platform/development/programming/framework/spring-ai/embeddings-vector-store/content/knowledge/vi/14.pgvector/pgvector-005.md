# Khớp số chiều giữa mô hình embeddings với schema hiện có

Mỗi embedding là một vector có số phần tử cố định, gọi là số chiều (dimension). Cột vector trong PGvector cũng có thể khai báo số chiều cố định, chẳng hạn `vector(1536)`. Hai giá trị này phải khớp: nếu model tạo vector 1.024 chiều nhưng cột yêu cầu 1.536 chiều, thao tác ghi sẽ thất bại. Ngay cả khi số chiều bằng nhau, vector từ hai model hoặc hai không gian embedding khác nhau vẫn có thể không so sánh ngữ nghĩa được với nhau.

Trong Spring AI, `EmbeddingModel` tạo vector và `PgVectorStore` lưu/truy vấn chúng trong PostgreSQL. Khi tích hợp vào một schema đã tồn tại, cần xác định dimension thật của model, kiểm tra kiểu cột hiện tại, cấu hình `PgVectorStore` đúng với schema và có kế hoạch tái tạo dữ liệu nếu thay model hoặc dimension.

## 1. Dimension là gì và vì sao phải khớp?

Một embedding là mảng số thực biểu diễn nội dung. Nếu model trả về mảng có 1.536 phần tử thì vector có 1.536 chiều. PGvector lưu các giá trị đó trong kiểu `vector`. Cột `vector(1536)` chỉ chấp nhận vector có đúng 1.536 chiều.

Ví dụ:

| Thành phần | Dimension |
|---|---:|
| Embedding model tạo vector | 1.536 |
| Cột PGvector khai báo `vector(1536)` | 1.536 |
| Vector ghi vào database | 1.536 |
| Vector câu hỏi dùng để tìm kiếm | 1.536 |

Ba phía cần đồng bộ:

1. Model tạo embedding cho tài liệu.
2. Schema và index của PGvector lưu vector.
3. Model tạo embedding cho câu hỏi truy vấn.

Nếu bất kỳ phía nào không khớp, có thể xuất hiện lỗi ngay khi ghi/truy vấn hoặc kết quả tìm kiếm sai về mặt ngữ nghĩa.

```mermaid
flowchart LR
    A[EmbeddingModel<br/>1536 dimensions] --> B[Document embedding<br/>1536 values]
    B --> C[PGvector column<br/>vector(1536)]
    D[Query EmbeddingModel<br/>1536 dimensions] --> E[Query vector<br/>1536 values]
    E --> F[Similarity search]
    C --> F
    F --> G[Ranked Documents]
```

Dimension chỉ mô tả độ dài vector. Nó không xác định toàn bộ ý nghĩa của vector. Hai model có thể cùng tạo vector 1.536 chiều nhưng học hai không gian biểu diễn khác nhau. Do đó, dimension bằng nhau là điều kiện cần để lưu và tính khoảng cách, nhưng chưa đủ để bảo đảm kết quả semantic search có ý nghĩa.

## 2. Xác định dimension thật của EmbeddingModel

Không suy ra dimension chỉ từ tên model hoặc ví dụ trên Internet. Cùng một dòng model có thể hỗ trợ nhiều kích thước output; một số model có dimension cố định, số khác cho phép cấu hình giảm chiều.

Spring AI cung cấp phương thức `EmbeddingModel.dimensions()`. Theo API, phương thức này trả về số chiều của embedding. Implementation mặc định có thể tạo một embedding thử để xác định độ dài, vì vậy việc gọi có thể phát sinh request tới provider. Một số implementation biết trước dimension và override phương thức này.

Ví dụ kiểm tra trực tiếp:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Component;

@Component
public class EmbeddingDimensionInspector {

    private final EmbeddingModel embeddingModel;

    public EmbeddingDimensionInspector(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public int inspect() {
        return embeddingModel.dimensions();
    }
}
```

Một cách kiểm tra tường minh khác là tạo embedding từ một chuỗi ngắn:

```java
float[] probe = embeddingModel.embed("dimension-check");
int actualDimensions = probe.length;
```

Chỉ nên thực hiện probe có chủ đích, chẳng hạn lúc startup hoặc trong kiểm tra triển khai. Không gọi model cho mỗi request chỉ để hỏi dimension. Nếu provider tính phí theo token, request thử cũng có thể phát sinh chi phí nhỏ.

Có thể ghi lại thông tin sau trong cấu hình hoặc manifest của ingestion:

- Provider và tên model chính xác.
- Phiên bản model hoặc revision nếu provider công bố.
- Dimension output đã cấu hình.
- Kiểu tác vụ embedding nếu model phân biệt document và query.
- Thời điểm kiểm tra và môi trường thực hiện.

Nếu model có tham số cấu hình output dimension, dimension thực tế phải được kiểm tra sau khi tham số đó được áp dụng. Không lấy dimension mặc định của model rồi giả định request runtime vẫn dùng giá trị đó.

## 3. Cấu hình dimension cho embedding provider

Một số model cho phép chọn dimension output. Ví dụ, các model OpenAI thuộc dòng `text-embedding-3` hỗ trợ cấu hình số chiều; không phải model embedding nào cũng có tùy chọn này.

Ví dụ cấu hình minh họa với OpenAI embedding model:

```yaml
spring:
  ai:
    openai:
      embedding:
        model: text-embedding-3-small
        dimensions: 1536
```

Trong trường hợp provider không hỗ trợ giảm chiều, hãy bỏ thuộc tính dimensions của provider và dùng dimension thực tế mà model trả về. Cú pháp property có thể thay đổi theo phiên bản Spring AI và starter đang dùng; đối chiếu tài liệu đúng phiên bản của dự án.

Không được nhầm lẫn hai cấu hình:

- Dimension của **EmbeddingModel** quyết định số phần tử model trả về.
- Dimension của **PgVectorStore/schema** quyết định kích thước vector mà database lưu.

Hai cấu hình phải bằng nhau. Chỉ đặt `spring.ai.vectorstore.pgvector.dimensions` mà không cấu hình đúng output dimension của provider không làm model tự tạo vector theo kích thước đó, trừ khi provider/model được cấu hình riêng để hỗ trợ.

## 4. Kiểm tra dimension của cột PGvector hiện có

Với schema hiện có, hãy kiểm tra kiểu cột trước khi khởi tạo store. Ví dụ schema phổ biến có bảng `vector_store` và cột `embedding`:

```sql
SELECT
    n.nspname AS table_schema,
    c.relname AS table_name,
    a.attname AS column_name,
    format_type(a.atttypid, a.atttypmod) AS column_type
FROM pg_attribute a
JOIN pg_class c ON c.oid = a.attrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relname = 'vector_store'
  AND a.attname = 'embedding'
  AND a.attnum > 0
  AND NOT a.attisdropped;
```

Kết quả có thể hiển thị `vector(1536)`. Tên schema, bảng và cột phải thay theo cấu hình thật của hệ thống.

Nếu cần kiểm tra dimension của các vector đã lưu, có thể dùng hàm PGvector:

```sql
SELECT id, vector_dims(embedding) AS dimensions
FROM public.vector_store
LIMIT 20;
```

Truy vấn này chỉ trả về dimension của các hàng hiện có. Nếu bảng rỗng, không có hàng nào để kiểm tra. Khi đó, hãy kiểm tra kiểu cột bằng metadata của PostgreSQL như truy vấn đầu tiên.

Cột khai báo kiểu `vector` không kèm dimension có thể chấp nhận các vector có độ dài khác nhau. Điều này không có nghĩa ứng dụng nên trộn các dimension trong cùng một tập dữ liệu. Index, toán tử khoảng cách và truy vấn giữa các vector vẫn có yêu cầu tương thích; một cột không giới hạn chiều có thể khiến lỗi chỉ xuất hiện ở giai đoạn truy vấn hoặc index thay vì lúc insert. Với một embedding space nhất quán, nên dùng dimension được xác định rõ trong schema.

## 5. Khai báo schema mới đúng dimension

Nếu tạo bảng mới, kiểu cột embedding phải dùng dimension thực tế của model. Ví dụ sau minh họa schema với 1.536 chiều:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS public.vector_store (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);

CREATE INDEX IF NOT EXISTS vector_store_embedding_hnsw_idx
ON public.vector_store
USING hnsw (embedding vector_cosine_ops);
```

Thay `1536` bằng dimension thực tế. Đây là ví dụ schema phổ biến; tên bảng, kiểu ID, tên cột, extension và index phải khớp phiên bản Spring AI, PGvector và cấu hình ứng dụng. Nếu adapter đã quản lý schema, không tạo một bảng khác theo ví dụ mà chưa đối chiếu schema mà adapter mong đợi.

Một số giới hạn của index phụ thuộc kiểu vector, phiên bản PGvector và operator class. Tài liệu Spring AI về PGvector hiện nêu giới hạn tối đa 2.000 chiều cho HNSW index trên kiểu `vector`; giới hạn cụ thể cần đối chiếu phiên bản PGvector và kiểu lưu trữ đang dùng. Nếu model tạo vector lớn hơn giới hạn của index đang chọn, cần kiểm tra khả năng hỗ trợ của phiên bản PGvector, kiểu lưu trữ/index phù hợp hoặc chọn dimension output thấp hơn nếu model hỗ trợ.

## 6. Cấu hình Spring AI PgVectorStore với schema hiện có

Spring AI có thể tự cấu hình `PgVectorStore` qua Boot starter. Với schema đã được tạo và quản lý bằng migration, cấu hình thường đặt dimension đúng với cột hiện tại và tắt khởi tạo schema tự động:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: DB_USERNAME
    password: DB_PASSWORD
  ai:
    vectorstore:
      pgvector:
        dimensions: 1536
        initialize-schema: false
        schema-name: public
        table-name: vector_store
        index-type: HNSW
        distance-type: COSINE_DISTANCE
```

Trong ví dụ, dimension `1536` phải khớp cả output của embedding model lẫn cột `embedding vector(1536)`. `initialize-schema: false` phù hợp khi schema đã được tạo và quản lý riêng. Không bật xóa bảng hiện có khi khởi động trên môi trường chứa dữ liệu cần giữ.

Nếu dùng manual configuration, builder có thể khai báo dimension:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;

@Bean
VectorStore vectorStore(
        JdbcTemplate jdbcTemplate,
        EmbeddingModel embeddingModel) {

    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
        .dimensions(1536)
        .initializeSchema(false)
        .build();
}
```

Tên package, builder method và property có thể thay đổi giữa các phiên bản Spring AI. Dùng đúng artifact và API của phiên bản đang cài. Nếu dimension không được chỉ định, PgVectorStore ở các phiên bản hiện hành có thể lấy dimension từ EmbeddingModel khi cần tạo schema; khi dùng schema đã tồn tại, cần kiểm tra cách adapter xác định dimension và validate vector theo index hiện tại.

## 7. Vì sao schema đã tồn tại không tự đổi dimension?

Giả sử bảng đang có cột:

```sql
embedding vector(1536)
```

Sau đó ứng dụng đổi model và model trả về 1.024 phần tử. Việc thay property của Spring AI thành `dimensions: 1024` không tự chuyển cột đang tồn tại từ 1.536 sang 1.024 chiều. Schema database là cấu trúc đã được tạo; property cấu hình không tự migrate dữ liệu cũ.

Các thao tác sau không giải quyết được vấn đề:

- Chỉ thay dimension trong `application.yml`.
- Chỉ thay tên model nhưng giữ vector cũ.
- Cắt 512 phần tử cuối của vector cũ.
- Thêm zero padding vào vector để đạt độ dài mới.
- Giữ embedding cũ nhưng thay đổi cách tạo query vector.

Vector cũ được tạo trong không gian embedding cũ. Cắt hoặc thêm số 0 không tương đương với việc model tạo embedding trong không gian mới. Cách đúng là tạo lại embedding từ nội dung nguồn bằng model và cấu hình mới.

## 8. Phân biệt lỗi dimension và lỗi khác embedding space

Có hai tình huống quan trọng:

**Dimension không khớp:** model trả 1.024 chiều nhưng cột yêu cầu 1.536 chiều. Database hoặc adapter thường báo lỗi khi ghi hoặc tính khoảng cách. Đây là lỗi có thể phát hiện bằng kiểm tra độ dài vector.

**Dimension bằng nhau nhưng embedding space khác:** model cũ và model mới đều trả 1.536 chiều, nhưng cách huấn luyện hoặc biểu diễn khác nhau. Database vẫn có thể nhận vector và truy vấn chạy bình thường, nhưng kết quả semantic search có thể vô nghĩa hoặc suy giảm rõ rệt. Database không thể tự biết hai vector đến từ hai model khác nhau.

Do đó, ngoài dimension, metadata hoặc manifest cần ghi nhận model và phiên bản embedding. Mỗi tập vector dùng chung cho truy vấn nên được tạo trong cùng embedding space và theo cùng quy tắc xử lý. Với model retrieval bất đối xứng, phải dùng đúng cấu hình/task type tương ứng cho document và query theo hướng dẫn provider.

## 9. Quy trình kiểm tra tương thích trước khi ghi

Nên thực hiện một bước kiểm tra tương thích trong quá trình triển khai hoặc startup trước khi cho ingestion chạy:

1. Đọc cấu hình model và dimension mong muốn.
2. Xác định dimension thực tế từ model hoặc một probe có kiểm soát.
3. Đọc kiểu cột embedding trong schema hiện tại.
4. So sánh model dimension với column dimension.
5. Kiểm tra model/version embedding space có khớp manifest của dữ liệu hiện có.
6. Kiểm tra index/operator class có hỗ trợ dimension đó.
7. Chỉ bật ingestion và retrieval khi các kiểm tra bắt buộc đạt.

Ví dụ kiểm tra dimension đầu ra:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Component;

@Component
public class EmbeddingCompatibilityCheck {

    private final EmbeddingModel embeddingModel;

    public EmbeddingCompatibilityCheck(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public void verify(int schemaDimensions) {
        int modelDimensions = embeddingModel.dimensions();

        if (modelDimensions != schemaDimensions) {
            throw new IllegalStateException(
                "Embedding dimension mismatch: model="
                    + modelDimensions
                    + ", schema="
                    + schemaDimensions
            );
        }
    }
}
```

Đoạn code này minh họa kiểm tra ở tầng ứng dụng. `embeddingModel.dimensions()` có thể phát sinh embedding probe tùy implementation; nếu ứng dụng đã có dimension được xác minh trong cấu hình và manifest, có thể so sánh các giá trị đó rồi chạy probe trong bước health check/deployment riêng.

Kiểm tra dimension model không tự đọc dimension của cột PGvector. Giá trị `schemaDimensions` cần lấy từ migration/configuration đã kiểm soát hoặc truy vấn metadata PostgreSQL. Không hard-code cùng một con số ở nhiều nơi mà không có một nguồn cấu hình chuẩn.

## 10. Migration khi thay đổi dimension

Khi cần chuyển từ 1.536 sang 1.024 chiều, nên xem đây là một lần tái lập chỉ mục dữ liệu. Không thay đổi cột ngay khi ứng dụng vẫn đang ghi hoặc truy vấn bằng model cũ.

Một quy trình an toàn có thể thực hiện theo các bước:

1. **Ghi nhận trạng thái hiện tại:** model, version, dimension, số document/chunk, schema, index và snapshot backup.
2. **Tạo schema đích:** tạo bảng mới hoặc schema/version mới với `embedding vector(1024)` và index phù hợp.
3. **Cấu hình model mới:** xác nhận provider thực sự trả vector 1.024 chiều.
4. **Re-embedding:** đọc lại nội dung nguồn, chunk theo quy tắc đã chọn và tạo lại toàn bộ embedding bằng model mới.
5. **Nạp và xác minh:** kiểm tra mọi vector đều đúng 1.024 chiều, số lượng chunk, metadata và truy vấn mẫu.
6. **Đánh giá chất lượng:** chạy bộ truy vấn chuẩn để so sánh Recall@K, MRR hoặc nDCG với baseline.
7. **Chuyển traffic:** cập nhật cấu hình để truy vấn và ingestion cùng dùng schema/model mới.
8. **Thu hồi dữ liệu cũ:** chỉ xóa bảng/index cũ sau khi xác nhận chuyển đổi thành công và thời hạn rollback đã hết.

```mermaid
flowchart TD
    A[Schema cũ: vector 1536] --> B[Tạo bảng mới: vector 1024]
    B --> C[EmbeddingModel mới: 1024]
    C --> D[Đọc lại nguồn và tạo embedding]
    D --> E[Validate dimension và metadata]
    E --> F[Đánh giá truy xuất]
    F --> G{Kết quả đạt?}
    G -- Không --> H[Giữ traffic ở schema cũ]
    G -- Có --> I[Chuyển ứng dụng sang schema mới]
    I --> J[Theo dõi và giữ rollback window]
    J --> K[Thu hồi schema cũ sau xác nhận]
```

Có thể dùng bảng song song để giảm thời gian chuyển đổi. Trong giai đoạn này, mỗi bảng phải gắn với model/dimension riêng. Không truy vấn một bảng chứa hỗn hợp embedding cũ và mới chỉ vì dimension tình cờ giống nhau.

## 11. Có thể ALTER COLUMN để đổi vector(n) không?

PostgreSQL có thể thay đổi kiểu cột bằng migration, nhưng việc đổi kiểu không tạo lại embedding đúng cho model mới. Các vector cũ có số phần tử khác với dimension đích không thể chuyển đổi có ý nghĩa chỉ bằng cast.

Nếu bảng chưa có dữ liệu, việc thay kiểu cột hoặc tạo lại bảng có thể đơn giản. Nếu bảng đã có dữ liệu, hãy tái tạo vector từ nội dung nguồn trước. Không xóa bảng production hoặc dùng tùy chọn remove-existing-table chỉ để thử đổi dimension khi chưa có backup và kế hoạch rollback.

Một số hệ thống chọn tạo bảng mới rồi swap tên hoặc đổi cấu hình table name. Cách chuyển đổi cụ thể cần xét foreign key, quyền, index, view, job ingestion và ứng dụng đang chạy. Dùng migration có version và thực hiện trong quy trình triển khai được kiểm soát.

## 12. Chọn dimension nhỏ hơn có lợi gì và đánh đổi gì?

Một số embedding model hỗ trợ output dimension tùy chỉnh. Dimension thấp hơn có thể giảm dung lượng lưu trữ, RAM/cache và chi phí tính khoảng cách. Tuy nhiên, giảm chiều có thể làm mất một phần thông tin và ảnh hưởng chất lượng truy xuất.

| Yếu tố | Dimension thấp hơn | Dimension cao hơn |
|---|---|---|
| Dung lượng vector | Thấp hơn | Cao hơn |
| Chi phí lưu trữ và truyền tải | Có thể thấp hơn | Có thể cao hơn |
| Tính toán khoảng cách | Ít phép toán hơn | Nhiều phép toán hơn |
| Chất lượng semantic | Có thể suy giảm tùy model/task | Có thể giữ nhiều thông tin hơn, không bảo đảm luôn tốt hơn |
| Giới hạn index | Dễ đáp ứng một số giới hạn hơn | Có thể vướng giới hạn kiểu/index |

Không chọn dimension chỉ dựa trên việc giảm dung lượng. Hãy đánh giá trên tập truy vấn đại diện, có ground truth hoặc relevance judgment. So sánh Recall@K, Precision@K, MRR, nDCG và latency; chọn dimension đáp ứng chất lượng nghiệp vụ với chi phí phù hợp.

## 13. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Insert báo vector dimension mismatch | Output model không khớp vector(n) | Kiểm tra dimension thật, cấu hình model và schema |
| Search báo lỗi dimension | Query embedding khác chiều vector đã lưu | Dùng model/cấu hình tương thích với dữ liệu |
| Insert thành công nhưng kết quả search kém | Model mới cùng dimension nhưng khác embedding space | Re-embedding toàn bộ dữ liệu theo một model/version thống nhất |
| Đổi property nhưng schema vẫn dimension cũ | Cấu hình không tự migrate bảng hiện có | Tạo schema mới hoặc migration có tái embedding |
| EmbeddingModel.dimensions() gọi API bất ngờ | Implementation mặc định probe bằng một input | Chỉ gọi có chủ đích, cache kết quả hoặc dùng manifest đã xác minh |
| Index không tạo được với dimension lớn | Giới hạn của index/operator class hoặc phiên bản PGvector | Kiểm tra phiên bản, kiểu vector và giới hạn index |
| Một số document ghi được, số khác lỗi | Dữ liệu embedding bị trộn dimension hoặc pipeline dùng nhiều model | Validate toàn bộ batch trước khi ghi và tách store theo embedding space |
| Search chạy nhưng so sánh không đúng | Document và query dùng task type/preprocessing khác nhau | Đồng bộ cấu hình document/query theo hướng dẫn model |

## 14. Checklist trước khi đưa PGvector vào sử dụng

- [ ] Xác định đúng provider, model và cấu hình embedding output.
- [ ] Đo hoặc xác minh dimension thật của model.
- [ ] Kiểm tra cột embedding trong schema hiện tại.
- [ ] Xác nhận vector(n) khớp dimension model.
- [ ] Kiểm tra index và operator class hỗ trợ dimension đó.
- [ ] Cấu hình spring.ai.vectorstore.pgvector.dimensions đúng giá trị.
- [ ] Tắt schema initialization tự động nếu migration đã quản lý schema hiện có.
- [ ] Kiểm tra model/version của các vector đã lưu.
- [ ] Tạo test insert, query và filter trên database thực.
- [ ] Có kế hoạch re-embedding, backup và rollback khi thay model hoặc dimension.

## 15. Ghi nhớ

- Dimension là số phần tử của vector embedding; cột vector(n) phải nhận đúng số chiều.
- EmbeddingModel.dimensions() giúp kiểm tra dimension nhưng implementation mặc định có thể gọi model để probe.
- Dimension model, dimension schema và dimension query phải khớp.
- Cùng dimension không đồng nghĩa cùng embedding space; cần quản lý model/version.
- Thay property không tự thay đổi schema hoặc chuyển đổi vector đã lưu.
- Khi đổi dimension hoặc embedding space, hãy tái tạo embedding từ nội dung nguồn và đánh giá lại retrieval.
- Quản lý migration bằng bảng/version mới giúp kiểm tra và rollback an toàn hơn.
- Chọn dimension dựa trên chất lượng truy xuất, dung lượng và hiệu năng đã đo.

Khi kiểm tra dimension ngay từ cấu hình và schema, ứng dụng Spring AI có thể tránh lỗi ghi vector, giữ cho document/query cùng embedding space và thay đổi model có kiểm soát trong hệ thống PGvector.

## Tài liệu tham khảo

- [Spring AI – PGvector Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI – Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI – OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [pgvector – PostgreSQL vector similarity search](https://github.com/pgvector/pgvector)
