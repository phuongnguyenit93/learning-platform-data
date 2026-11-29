# Kiến trúc PostgreSQL kết hợp phần mở rộng pgvector

PostgreSQL có thể lưu dữ liệu nghiệp vụ, nội dung tài liệu và vector embedding trong cùng một hệ quản trị. Phần mở rộng pgvector bổ sung kiểu dữ liệu vector, các phép đo khoảng cách và chỉ mục tìm kiếm láng giềng gần nhất. Spring AI kết nối kiến trúc này qua PgVectorStore, EmbeddingModel và JDBC, giúp ứng dụng thêm Document, tạo embedding, tìm kiếm tương đồng và lọc metadata bằng các API quen thuộc.

Kiến trúc này phù hợp khi hệ thống muốn giữ dữ liệu có cấu trúc và dữ liệu vector trong cùng PostgreSQL, tận dụng transaction, SQL, JOIN, phân quyền, backup và công cụ vận hành hiện có. Tuy nhiên, hiệu năng tìm kiếm phụ thuộc vào số chiều, metric, loại index, bộ lọc và cấu hình PostgreSQL. Cần hiểu phần nào thuộc PostgreSQL, phần nào do pgvector bổ sung và phần nào do Spring AI đảm nhiệm.

Sau bài học, bạn có thể:

- Giải thích vai trò của PostgreSQL, extension pgvector và Spring AI PgVectorStore.
- Mô tả cấu trúc bảng lưu ID, nội dung, metadata và embedding.
- Hiểu luồng ingestion và similarity search qua EmbeddingModel và JDBC.
- Phân biệt exact nearest-neighbor search với approximate search.
- Chọn metric và index HNSW hoặc IVFFlat theo workload.
- Cấu hình PgVectorStore, schema và số chiều embedding.
- Nhận diện ảnh hưởng của metadata filter, multi-tenancy và giới hạn index.
- Vận hành, giám sát và bảo vệ kho vector trong PostgreSQL.

## 1. PostgreSQL và pgvector là hai lớp khác nhau

PostgreSQL là hệ quản trị cơ sở dữ liệu quan hệ. Nó quản lý database, schema, table, transaction, role, connection, WAL, replication, backup và bộ tối ưu truy vấn SQL.

pgvector là một extension cài vào PostgreSQL. Extension bổ sung khả năng lưu và so sánh vector ngay trong các bảng PostgreSQL. Nó cung cấp kiểu dữ liệu như vector, các toán tử khoảng cách và các access method/index như HNSW, IVFFlat để tìm kiếm gần đúng.

Spring AI PgVectorStore là adapter ở tầng ứng dụng. Nó dùng JDBC để ghi và đọc bảng vector, phối hợp với EmbeddingModel để chuyển văn bản thành vector, đồng thời cung cấp API VectorStore chung cho mã Java.

| Thành phần | Trách nhiệm |
|---|---|
| PostgreSQL | Quản lý dữ liệu, transaction, SQL, quyền, backup và vận hành |
| pgvector | Kiểu vector, toán tử khoảng cách, operator class và ANN index |
| Spring AI PgVectorStore | Ánh xạ Document/SearchRequest sang thao tác JDBC và truy vấn vector |
| Spring AI EmbeddingModel | Chuyển nội dung tài liệu hoặc câu hỏi thành vector |
| Ứng dụng Spring Boot | Điều phối ingestion, truy xuất, phân quyền và nghiệp vụ RAG |

pgvector không phải một database độc lập hoặc một dịch vụ vector bên ngoài. Vector được lưu trong table PostgreSQL và được truy vấn bằng SQL thông qua các toán tử do extension cung cấp.

## 2. Kiến trúc tổng thể

Một hệ thống Spring AI kết hợp PostgreSQL và pgvector có thể được nhìn thành hai luồng: ingestion để tạo và lưu vector, retrieval để tìm các Document phù hợp với câu hỏi.

~~~mermaid
flowchart TB
    subgraph APP["Ứng dụng Spring Boot + Spring AI"]
        A[DocumentReader / nguồn nghiệp vụ]
        B[Chuẩn hóa và chunking]
        C[EmbeddingModel]
        D[PgVectorStore]
        E[SearchRequest]
        F[Document kết quả / RAG]
    end
    subgraph PG["PostgreSQL"]
        G[Table: id, content, metadata, embedding]
        H[pgvector extension]
        I[HNSW / IVFFlat index]
        J[SQL, transaction, role, backup]
    end
    A --> B --> C --> D
    D --> G
    G --- H
    H --- I
    J --- G
    E --> D
    D --> F
~~~

Ở chiều ghi, PgVectorStore nhận Document, yêu cầu EmbeddingModel tạo vector rồi ghi ID, nội dung, metadata và embedding vào PostgreSQL. Ở chiều đọc, SearchRequest chứa query text, topK, threshold và filter. PgVectorStore tạo query embedding, chạy truy vấn similarity trên pgvector và ánh xạ các hàng kết quả thành Document.

Điểm quan trọng là PostgreSQL lưu vector cùng dữ liệu liên quan. Ứng dụng có thể JOIN metadata hoặc bảng nghiệp vụ, áp dụng transaction và dùng công cụ quản trị PostgreSQL quen thuộc. Tuy vậy, extension và index vector vẫn cần cấu hình riêng; không phải mọi truy vấn SQL thông thường đều tự động tận dụng được vector index.

## 3. Extension pgvector bổ sung những gì?

Sau khi cài extension vào máy chủ PostgreSQL, cần bật extension trong từng database sẽ sử dụng:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
~~~

Spring AI PgVectorStore hiện yêu cầu database có các extension vector, hstore và uuid-ossp. vector cung cấp kiểu dữ liệu và phép toán vector; uuid-ossp có thể cung cấp hàm tạo UUID được dùng trong schema mặc định; hstore là một phần trong các prerequisite của integration. Việc cài extension trên máy chủ và việc chạy CREATE EXTENSION trong database là hai thao tác khác nhau.

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
~~~

Các extension phải có sẵn trong PostgreSQL instance và được bật trong đúng database. Tài khoản triển khai cần quyền phù hợp để cài extension và tạo schema/index. Trong môi trường được quản trị tập trung, DBA có thể cài extension trước rồi cấp quyền cho role ứng dụng sử dụng các object đã tạo.

### 3.1. Kiểu dữ liệu vector

pgvector bổ sung kiểu vector(n), trong đó n là số chiều. Ví dụ:

~~~sql
CREATE TABLE sample_embeddings (
    id BIGSERIAL PRIMARY KEY,
    embedding VECTOR(3)
);

INSERT INTO sample_embeddings (embedding)
VALUES ('[0.1, 0.2, 0.3]');
~~~

Vector thực tế có thể có hàng trăm hoặc hàng nghìn chiều tùy model embedding. Số chiều của mọi vector trong một cột có ràng buộc vector(n) phải phù hợp với n. PostgreSQL cũng hỗ trợ các kiểu vector khác của pgvector như halfvec, bit và sparsevec, mỗi kiểu có đặc điểm lưu trữ và giới hạn index riêng.

Đối với embedding float thông thường, vector là kiểu bắt đầu phổ biến. Không nên chọn số chiều dựa trên ví dụ SQL; hãy lấy đúng dimensions từ model đang dùng.

### 3.2. Toán tử khoảng cách

pgvector cung cấp các toán tử để sắp xếp vector theo độ gần:

| Toán tử | Phép đo | Cách hiểu khi sắp xếp tăng dần |
|---|---|---|
| <-> | Euclidean / L2 distance | Khoảng cách nhỏ hơn gần hơn |
| <#> | Negative inner product | Giá trị âm nhỏ hơn tương ứng inner product lớn hơn |
| <=> | Cosine distance | Khoảng cách cosine nhỏ hơn gần hơn |
| <+> | L1 distance | Khoảng cách Manhattan nhỏ hơn gần hơn |
| <~> | Hamming distance cho vector nhị phân | Số bit khác nhau ít hơn gần hơn |
| <%> | Jaccard distance cho vector nhị phân | Khoảng cách Jaccard nhỏ hơn gần hơn |

Với embedding văn bản, cosine distance là lựa chọn thường gặp. Nếu vector đã được chuẩn hóa về độ dài 1, inner product hoặc L2 có thể tạo thứ tự tương đương trong các điều kiện toán học tương ứng. Hãy dùng metric được khuyến nghị cho model và giữ cùng metric ở lúc tạo index và truy vấn.

Toán tử <#> trả về negative inner product vì PostgreSQL cần toán tử có thể dùng với index scan theo thứ tự tăng dần. Nếu cần giá trị inner product dương để hiển thị, phải đổi dấu kết quả.

## 4. Bảng lưu trữ của Spring AI PgVectorStore

Spring AI dùng bảng để lưu ba phần chính của một Document cùng vector embedding:

- id: định danh Document.
- content: văn bản của Document hoặc chunk.
- metadata: thuộc tính bổ sung dạng key-value.
- embedding: vector do EmbeddingModel tạo ra.

Schema mặc định được tài liệu Spring AI minh họa như sau:

~~~sql
CREATE TABLE IF NOT EXISTS vector_store (
    id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
    content TEXT,
    metadata JSON,
    embedding VECTOR(1536)
);

CREATE INDEX ON vector_store
USING HNSW (embedding vector_cosine_ops);
~~~

1536 chỉ là số chiều ví dụ. Cột phải khớp với model embedding thực tế. Spring AI có thể lấy dimensions từ EmbeddingModel nếu cấu hình không chỉ định rõ; khi đổi số chiều, schema cột vector cần được tạo lại hoặc migration theo thiết kế mới.

metadata trong schema mặc định của tài liệu Spring AI là kiểu JSON. PostgreSQL còn có JSONB với cách lưu trữ và index riêng. Nếu tự thiết kế bảng hoặc thay đổi metadata column type, cần kiểm tra tương thích với phiên bản PgVectorStore và cách integration sinh filter.

### 4.1. Một hàng tương ứng một Document

Ví dụ một hàng có thể đại diện cho một chunk:

| Cột | Ví dụ |
|---|---|
| id | c45d... |
| content | Người quản trị có thể thu hồi quyền truy cập... |
| metadata | {"tenant_id":"tenant-42","source_id":"policy-01","chunk_index":3} |
| embedding | [0.012, -0.034, ...] |

Một tài liệu dài thường được chia thành nhiều chunk trước khi ghi. Mỗi chunk có ID riêng, nội dung riêng và metadata trỏ về tài liệu nguồn. Điều này cho phép truy xuất đoạn cụ thể thay vì luôn trả toàn bộ tài liệu.

### 4.2. Định danh ổn định

ID ổn định giúp pipeline có thể cập nhật cùng một Document khi ingestion chạy lại. Nếu mỗi lần nạp lại đều sinh UUID ngẫu nhiên, các phiên bản cũ có thể vẫn nằm trong bảng và xuất hiện trong kết quả tìm kiếm.

Với một tài liệu có nhiều chunk, ID có thể được tạo từ source ID, version và chunk index hoặc hash nội dung. Cần có chiến lược xóa chunk cũ khi tài liệu thay đổi cấu trúc.

## 5. PostgreSQL thực hiện similarity search như thế nào?

Với một query vector, pgvector có thể sắp xếp các hàng theo toán tử khoảng cách rồi giới hạn kết quả bằng LIMIT.

Ví dụ tìm năm vector gần query vector nhất theo cosine distance:

~~~sql
SELECT
    id,
    content,
    metadata,
    embedding <=> '[0.1, 0.2, 0.3]'::vector AS distance
FROM vector_store
ORDER BY embedding <=> '[0.1, 0.2, 0.3]'::vector
LIMIT 5;
~~~

Vector ba chiều ở ví dụ chỉ minh họa cú pháp. Nó không phù hợp với cột VECTOR(1536) ở ví dụ schema. Trong ứng dụng thật, query vector phải có cùng số chiều với cột và phải được bind qua JDBC theo cách mà driver/integration hỗ trợ.

<=> trả về cosine distance, vì vậy giá trị nhỏ hơn biểu thị gần hơn. Nếu muốn tính cosine similarity để hiển thị, có thể lấy 1 - distance. Khi cần index, nên giữ biểu thức toán tử trực tiếp trong ORDER BY và LIMIT theo mẫu mà pgvector hỗ trợ; bọc biểu thức bằng phép biến đổi khác có thể khiến planner không dùng đúng index.

### 5.1. Exact nearest-neighbor search

Khi chưa có ANN index phù hợp, pgvector có thể thực hiện exact nearest-neighbor search bằng cách tính khoảng cách với toàn bộ tập vector ứng viên. Cách này có recall chính xác đối với metric và điều kiện truy vấn, nhưng chi phí tăng theo số hàng và số chiều.

Exact search hữu ích khi:

- Dataset còn nhỏ.
- Cần kết quả chuẩn để làm baseline đánh giá.
- Query có filter chọn lọc mạnh khiến số hàng còn lại ít.
- Độ chính xác quan trọng hơn latency.

Không nhất thiết phải tạo ANN index ngay khi bắt đầu. Hãy đo latency và tài nguyên trên quy mô dữ liệu thực tế trước khi quyết định.

### 5.2. Approximate nearest-neighbor search

ANN index giảm số vector phải xem xét bằng cách xây cấu trúc tìm kiếm. Nó đổi một phần recall lấy tốc độ và hiệu quả tài nguyên. Kết quả có thể khác exact search, vì thuật toán chỉ duyệt một tập ứng viên gần đúng.

pgvector hỗ trợ hai loại index phổ biến là HNSW và IVFFlat. Việc tạo index cần chọn operator class tương ứng với metric sẽ dùng trong truy vấn.

## 6. HNSW và IVFFlat

Hai loại index có đặc điểm và chi phí khác nhau:

| Tiêu chí | HNSW | IVFFlat |
|---|---|---|
| Cấu trúc | Đồ thị nhiều tầng | Chia vector thành các danh sách/cụm |
| Xây dựng index | Chậm hơn, dùng nhiều bộ nhớ hơn | Thường xây nhanh hơn và dùng ít bộ nhớ hơn |
| Chuẩn bị dữ liệu | Có thể tạo index khi bảng chưa có dữ liệu | Nên tạo sau khi bảng đã có dữ liệu đại diện |
| Truy vấn | Thường có speed-recall tradeoff tốt | Phải chọn số list và số probe phù hợp |
| Điều chỉnh query | hnsw.ef_search và iterative scan | ivfflat.probes và iterative scan |
| Phù hợp | Workload cần recall tốt và dữ liệu thay đổi thường xuyên | Workload có phân bố dữ liệu tương đối ổn định, cần giảm chi phí xây index |

### 6.1. Tạo HNSW index

Ví dụ index cho cosine distance:

~~~sql
CREATE INDEX vector_store_embedding_hnsw_idx
ON vector_store
USING HNSW (embedding vector_cosine_ops);
~~~

Các operator class thường dùng:

| Metric | Toán tử truy vấn | Operator class |
|---|---|---|
| L2 | <-> | vector_l2_ops |
| Inner product | <#> | vector_ip_ops |
| Cosine | <=> | vector_cosine_ops |
| L1 | <+> | vector_l1_ops |

HNSW có tham số xây index như m và ef_construction. m điều khiển số liên kết tối đa mỗi tầng; ef_construction điều khiển kích thước danh sách ứng viên trong lúc xây đồ thị. Tăng các tham số có thể cải thiện recall nhưng làm tăng thời gian xây index, tốc độ ghi hoặc dung lượng.

Ở lúc truy vấn, hnsw.ef_search điều khiển kích thước danh sách ứng viên tìm kiếm. Tăng giá trị thường cải thiện recall nhưng làm tăng thời gian truy vấn. Có thể dùng SET LOCAL trong transaction để áp dụng cấu hình cho một truy vấn thay vì thay đổi toàn bộ session.

### 6.2. Tạo IVFFlat index

Ví dụ:

~~~sql
CREATE INDEX vector_store_embedding_ivfflat_idx
ON vector_store
USING IVFFlat (embedding vector_cosine_ops)
WITH (lists = 100);
~~~

IVFFlat chia vector thành các list bằng quá trình clustering. Khi truy vấn, ivfflat.probes quyết định số list được dò. Dò nhiều list hơn thường tăng recall nhưng làm tăng thời gian tìm kiếm.

Nên tạo IVFFlat sau khi bảng đã có lượng dữ liệu đủ đại diện cho phân bố vector. Nếu tạo khi bảng còn quá ít dữ liệu, chất lượng phân cụm có thể không phù hợp. Sau khi dữ liệu tăng hoặc phân bố thay đổi đáng kể, cần đánh giá lại số list, số probes và khả năng xây lại index.

### 6.3. Chọn index type trong Spring AI

PgVectorStore hỗ trợ các lựa chọn NONE, HNSW và IVFFlat qua cấu hình index-type. NONE dùng exact search không dựa trên ANN index do PgVectorStore tạo; HNSW là mặc định trong tài liệu hiện hành; IVFFlat phù hợp khi nhóm vận hành muốn kiểm soát chiến lược list/probe.

Chọn index bằng benchmark trên tập query thực tế. Không chọn chỉ dựa trên số hàng vì độ dài vector, độ chọn lọc của filter, tần suất cập nhật, RAM và mục tiêu recall đều ảnh hưởng kết quả.

## 7. Giới hạn số chiều và kiểu vector

Số chiều của model phải tương thích với cột và index. pgvector có giới hạn khác nhau giữa kiểu lưu trữ và kiểu index. Theo tài liệu pgvector hiện hành, HNSW/IVFFlat hỗ trợ tối đa 2.000 chiều với vector, 4.000 chiều với halfvec, và 64.000 chiều với bit; sparsevec có giới hạn số phần tử khác 0 riêng. Các giới hạn này phụ thuộc kiểu dữ liệu, index type và phiên bản extension.

Điều đó có nghĩa một vector có thể lưu được trong cột nhưng chưa chắc index ANN có thể lập chỉ mục theo cùng kiểu. Nếu model trả về số chiều vượt giới hạn của index đang chọn, cần đánh giá một trong các hướng:

- Dùng model hoặc cấu hình dimensions thấp hơn nếu model hỗ trợ.
- Dùng kiểu halfvec hoặc chiến lược quantization nếu phù hợp.
- Dùng expression index hoặc custom SQL nếu integration hỗ trợ.
- Dùng exact search hoặc một index strategy khác khi quy mô cho phép.

Không tự cắt vector hoặc thêm số 0 để làm cho số chiều vừa cột. Việc đó phá vỡ không gian embedding và làm kết quả similarity không còn ý nghĩa.

## 8. Tích hợp Spring AI PgVectorStore

Spring AI cung cấp starter cho PostgreSQL/pgvector:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
</dependency>
~~~

Với Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-vector-store-pgvector'
}
~~~

Dependency version nên được quản lý bằng Spring AI BOM tương ứng với phiên bản Spring Boot/Spring AI của dự án. Ứng dụng cũng cần một EmbeddingModel implementation, ví dụ starter của nhà cung cấp embedding đang sử dụng.

### 8.1. Cấu hình kết nối và PgVectorStore

Ví dụ application.yml:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: \${DB_USERNAME}
    password: \${DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
        index-type: HNSW
        distance-type: COSINE_DISTANCE
        dimensions: 1536
        max-document-batch-size: 256
        schema-name: public
        table-name: vector_store
        schema-validation: true
~~~

Các giá trị là ví dụ cho môi trường phát triển. dimensions phải bằng số chiều của EmbeddingModel. Nếu không cấu hình, PgVectorStore có thể lấy số chiều từ model được cung cấp. max-document-batch-size giới hạn số Document xử lý trong một batch, không phải giới hạn token của embedding provider.

initialize-schema hiện mặc định là false; ứng dụng phải chủ động bật bằng property hoặc constructor nếu muốn PgVectorStore tạo schema và extension cần thiết. Trong production, nhiều nhóm quản lý extension, table và index bằng Flyway/Liquibase hoặc migration riêng, sau đó để ứng dụng dùng schema đã được chuẩn bị.

Không bật remove-existing-vector-store-table trong môi trường có dữ liệu cần giữ. Tùy chọn này có thể xóa bảng vector hiện có khi khởi động. Nếu dùng schema/table tùy chỉnh, cân nhắc bật schema-validation để integration kiểm tra tên schema/table hợp lệ và tồn tại.

### 8.2. Ghi Document vào PostgreSQL

Khi gọi vectorStore.add(documents), PgVectorStore phối hợp với EmbeddingModel để tạo vector và ghi các Document:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIngestionService {

    private final VectorStore vectorStore;

    public KnowledgeIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexPolicy(String policyId, String tenantId, String content) {
        Document document = new Document(
            content,
            Map.of(
                "source_type", "policy",
                "source_id", policyId,
                "tenant_id", tenantId
            )
        );

        vectorStore.add(List.of(document));
    }
}
~~~

Ví dụ minh họa một Document ngắn. Với tài liệu dài, cần chunk trước khi ghi, gắn ID ổn định và metadata như source_id, chunk_index, version để cập nhật hoặc xóa đúng các đoạn.

### 8.3. Tìm kiếm Document

VectorStore.similaritySearch nhận SearchRequest. Với query text, PgVectorStore sử dụng EmbeddingModel đã cấu hình để tạo query vector, sau đó thực hiện tìm kiếm:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Quy trình thu hồi quyền truy cập")
    .topK(5)
    .similarityThreshold(0.72)
    .filterExpression("tenant_id == 'tenant-42' && source_type == 'policy'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

topK là số kết quả tối đa yêu cầu. Threshold và filter có thể làm số kết quả thực tế ít hơn K. Filter metadata của Spring AI được PgVectorStore chuyển thành PostgreSQL JSON path expression. Với ứng dụng nhiều tenant, tenant ID phải lấy từ security context phía server, không lấy trực tiếp từ query hoặc request body do người dùng tự khai báo.

### 8.4. Upsert embedding đã có sẵn

Trong một số pipeline, ứng dụng đã tạo embedding ở một hệ thống khác hoặc cần kiểm soát riêng quá trình embedding. PgVectorStore hỗ trợ upsert(List<EmbeddedDocument>), cho phép ghi nội dung cùng vector được cung cấp. Dùng ID ổn định giúp ghi lại cùng ID để thay thế hàng hiện có thay vì tạo bản sao mới.

## 9. Metadata filter và SQL

Một lợi ích của việc lưu vector trong PostgreSQL là có thể kết hợp similarity search với điều kiện metadata. Metadata thường chứa tenant, loại tài liệu, trạng thái, nguồn và thời gian cập nhật.

Ví dụ SQL minh họa:

~~~sql
SELECT id, content, metadata
FROM vector_store
WHERE metadata ->> 'tenant_id' = 'tenant-42'
  AND metadata ->> 'source_type' = 'policy'
ORDER BY embedding <=> '[0.1, 0.2, 0.3]'::vector
LIMIT 5;
~~~

Ví dụ query vector ba chiều chỉ để minh họa. Trong ứng dụng thật, số chiều phải khớp schema. Câu SQL chính xác mà PgVectorStore sinh ra có thể khác; Spring AI dùng filter translator riêng để chuyển Filter.Expression sang PostgreSQL JSON path expressions.

Khi filter là điều kiện thường xuyên, cần thiết kế index phù hợp cho metadata. Với schema tự quản lý dùng JSONB, có thể cân nhắc GIN index hoặc expression index theo đường dẫn được truy vấn. Nếu dùng JSON column mặc định của Spring AI, cần kiểm tra kiểu cột và cách translator tạo biểu thức trước khi áp dụng index. Không tạo index chỉ vì một field tồn tại; index làm tăng dung lượng và chi phí ghi.

## 10. Filter và ANN index có thể ảnh hưởng số kết quả

Với exact search, PostgreSQL có thể áp dụng điều kiện WHERE và tính khoảng cách trên tập hàng phù hợp. Với ANN index, pgvector có thể quét index vector trước rồi mới áp dụng filter. Vì vậy, filter chọn lọc mạnh có thể khiến số kết quả còn lại ít hơn topK.

Ví dụ nếu filter chỉ khớp 10% bản ghi, một lần quét ANN với danh sách ứng viên nhỏ có thể chỉ để lại vài hàng sau lọc. Điều này không nhất thiết là lỗi của SearchRequest; có thể là hệ quả của thứ tự lọc và số ứng viên index xem xét.

Từ pgvector 0.8.0, iterative index scans có thể tiếp tục quét thêm index khi filter làm số kết quả chưa đủ, cho đến khi đủ kết quả hoặc chạm giới hạn scan. Với HNSW có hnsw.iterative_scan; với IVFFlat có ivfflat.iterative_scan. Cấu hình cụ thể cần được áp dụng đúng transaction/session và kiểm thử trên phiên bản extension đang chạy.

Với workload nhiều tenant:

- Gắn tenant metadata cho mọi Document ngay từ ingestion.
- Luôn áp dụng filter tenant từ server ở mọi truy vấn.
- Tạo index trên metadata field được lọc thường xuyên nếu phù hợp.
- Cân nhắc partition theo tenant hoặc tách table khi cần cô lập và hiệu năng riêng.
- Đánh giá recall theo từng tenant; một ANN index dùng chung có thể làm vector của tenant khác ảnh hưởng đến tốc độ và recall.

Metadata filter là điều kiện truy vấn, không tự động thay thế authorization. Cần bảo vệ cả search, update và delete; không để client tự bỏ hoặc sửa filter phân quyền.

## 11. Kết hợp pgvector với SQL và dữ liệu nghiệp vụ

Vì vector nằm trong PostgreSQL, ứng dụng có thể kết hợp kết quả similarity với dữ liệu quan hệ khác. Ví dụ một chunk có source_id trỏ tới bảng tài liệu nghiệp vụ:

~~~sql
SELECT
    vs.id,
    vs.content,
    vs.metadata,
    d.title,
    d.status
FROM vector_store vs
JOIN knowledge_document d
  ON d.id = (vs.metadata ->> 'source_id')::uuid
WHERE d.status = 'PUBLISHED'
ORDER BY vs.embedding <=> :query_vector
LIMIT 10;
~~~

Đây là truy vấn minh họa cho schema có source_id dạng UUID. Cần kiểm tra dữ liệu trước khi ép kiểu và dùng parameter binding cho query vector. Trong hệ thống thực tế, nếu JOIN và filter nghiệp vụ phức tạp, có thể cần repository SQL riêng thay vì cố biểu diễn tất cả bằng VectorStore.similaritySearch.

PostgreSQL cũng có full-text search. Có thể kết hợp full-text và vector retrieval thành hybrid search, sau đó hợp nhất thứ hạng bằng Reciprocal Rank Fusion (RRF) hoặc reranker. Điều này hữu ích khi truy vấn chứa mã định danh, thuật ngữ chính xác hoặc tên riêng mà semantic search đơn lẻ có thể xếp hạng chưa tốt.

## 12. Vận hành PostgreSQL có pgvector

### 12.1. Connection pool và transaction

PgVectorStore dùng JDBC nên chia sẻ connection pool và giới hạn kết nối với phần còn lại của ứng dụng. Nếu ingestion tạo embedding chậm hoặc gửi batch lớn, không nên giữ transaction database mở trong suốt thời gian gọi model bên ngoài. Tách bước tạo embedding và ghi database khi cần để tránh chiếm connection lâu.

Đặt kích thước batch phù hợp với:

- Token limit và rate limit của EmbeddingModel.
- max-document-batch-size của PgVectorStore.
- Bộ nhớ JVM và payload JDBC.
- Thời gian transaction và tải ghi của PostgreSQL.

Batch lớn giảm round-trip nhưng có thể tăng bộ nhớ và thời gian xử lý. Hãy benchmark theo độ dài chunk và số lượng tài liệu thực tế.

### 12.2. Xây và bảo trì index

Tạo HNSW trên bảng lớn có thể tốn thời gian và RAM. pgvector sử dụng maintenance_work_mem trong quá trình xây index; tăng quá cao có thể làm cạn bộ nhớ máy chủ. Trong production, có thể tạo index bằng CREATE INDEX CONCURRENTLY để giảm chặn ghi, nhưng cần tuân thủ giới hạn transaction của lệnh này.

Sau khi tải dữ liệu lớn, chạy ANALYZE để planner có thống kê phù hợp. Theo dõi quá trình tạo index qua các view tiến độ của PostgreSQL. Với HNSW, thao tác VACUUM có thể mất thời gian; tài liệu pgvector gợi ý cân nhắc REINDEX trước VACUUM trong một số tình huống bảo trì.

### 12.3. Đo hiệu năng truy vấn

Dùng EXPLAIN (ANALYZE, BUFFERS) để xác nhận PostgreSQL có dùng đúng vector index và metadata index không:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, content
FROM vector_store
ORDER BY embedding <=> :query_vector
LIMIT 10;
~~~

Theo dõi:

- Latency p50, p95 và p99 của similarity search.
- Số hàng được quét và số kết quả trả về.
- Tỷ lệ truy vấn có metadata filter.
- Recall của ANN so với exact search.
- Dung lượng bảng, vector index và metadata index.
- Thời gian xây index, tốc độ insert/upsert/delete và mức sử dụng RAM.
- Connection pool wait, CPU, I/O và cache hit của PostgreSQL.

Không đánh giá ANN chỉ bằng latency. Cần so sánh kết quả với exact search trên tập query đại diện để đo mức giảm recall.

### 12.4. Backup, WAL và phục hồi

Vector và dữ liệu Document là dữ liệu PostgreSQL nên được đưa vào chiến lược backup/restore, replication và point-in-time recovery của database. Khi khôi phục sang một instance mới, cần bảo đảm phiên bản pgvector tương thích và extension được cài/bật trong database đích.

Index ANN có thể được xây lại từ dữ liệu vector nếu cần, nhưng quá trình đó tốn tài nguyên và thời gian. Kế hoạch DR cần tính cả thời gian tạo lại index và kiểm tra chất lượng truy vấn sau phục hồi.

## 13. Bảo mật và quản trị schema

Một kiến trúc PostgreSQL chung cho nghiệp vụ và vector cần quản lý quyền ở cấp database:

- Dùng role riêng cho ứng dụng và role riêng cho migration/DBA.
- Chỉ cấp quyền cần thiết trên schema và table vector.
- Không dùng tài khoản superuser trong ứng dụng.
- Bảo vệ thông tin kết nối bằng secret manager hoặc biến môi trường.
- Dùng TLS khi kết nối qua mạng không tin cậy.
- Kiểm soát quyền truy cập native JdbcTemplate vì nó có thể chạy SQL rộng hơn API VectorStore.
- Giữ tenant/access metadata nhất quán và kiểm thử cách ly dữ liệu.

Nếu dùng schema/table tùy chỉnh, bật schema-validation khi phù hợp và kiểm tra tên cột. Theo tài liệu Spring AI, tên cột id không đổi được qua các field-name properties; tên cột không được quote và PostgreSQL xử lý chúng như chữ thường. Các tên cột tạo bằng quoted mixed-case không được hỗ trợ bởi cấu hình field name này.

Trong production, nên quản lý extension, table, constraint và index bằng migration có version. Không nên để nhiều instance ứng dụng cùng thực hiện thay đổi schema ngoài ý muốn khi khởi động.

## 14. Khi nào PostgreSQL + pgvector phù hợp?

| Tình huống | Mức phù hợp | Lý do |
|---|---|---|
| Ứng dụng đã dùng PostgreSQL cho dữ liệu nghiệp vụ | Cao | Tận dụng hạ tầng và mô hình vận hành hiện có |
| Cần JOIN vector result với dữ liệu quan hệ | Cao | SQL và transaction nằm trong cùng hệ quản trị |
| Dữ liệu vừa hoặc lớn, workload có thể benchmark và tối ưu | Cao | HNSW/IVFFlat hỗ trợ ANN |
| Muốn giữ quyền, backup và giám sát trong PostgreSQL | Cao | Không cần một dịch vụ vector riêng cho use case cơ bản |
| Cần scale vector search độc lập ở quy mô rất lớn | Cần đánh giá | Có thể cần partition, replica, sharding hoặc dịch vụ chuyên biệt |
| Cần nhiều tính năng native đặc thù của vector database | Cần đánh giá | pgvector có phạm vi tính năng và cách index riêng |
| Embedding dimensions vượt giới hạn index đang chọn | Cần thiết kế | Phải xem xét halfvec, quantization, giảm chiều hoặc exact search |

Lựa chọn không chỉ dựa trên số lượng vector. Cần xem xét số chiều, kích thước metadata, tốc độ ghi, số truy vấn đồng thời, filter selectivity, recall mục tiêu, dung lượng RAM và năng lực vận hành PostgreSQL.

## 15. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Coi pgvector là database độc lập | Cấu hình sai nơi cài extension và quản trị | Cài extension trong PostgreSQL và bật trong từng database |
| Quên bật vector hoặc prerequisite của Spring AI | PgVectorStore không tạo hoặc truy vấn được schema | Kiểm tra extension trước khi khởi động ứng dụng |
| Để initialize-schema mặc định rồi kỳ vọng tự tạo bảng | Bảng/index không xuất hiện | Chủ động bật initialize hoặc chạy migration |
| Dùng dimensions khác model | Lỗi ghi/query hoặc vector không tương thích | Khóa embedding profile và schema cùng số chiều |
| Chọn operator class không khớp metric | Index không được dùng hoặc truy vấn không đúng chiến lược | Ghép distance operator với operator class tương ứng |
| Tạo IVFFlat khi bảng chưa có dữ liệu đại diện | Recall kém | Nạp dữ liệu trước rồi tạo/tune index |
| Chỉ đo latency, không đo recall | ANN nhanh nhưng bỏ sót tài liệu | So sánh với exact search trên tập query chuẩn |
| Filter tenant sau ANN nhưng không xem xét scan | Trả ít kết quả hơn topK | Đánh giá iterative scan, index metadata và partition |
| Gọi model trong transaction dài | Giữ connection và lock lâu | Tách embedding khỏi transaction ghi |
| Dùng remove-existing-vector-store-table không đúng môi trường | Mất dữ liệu vector | Không bật tùy chọn xóa bảng trên dữ liệu cần giữ |
| Không có kế hoạch backup extension/index | Phục hồi xong nhưng search chưa sẵn sàng | Chuẩn bị extension và thời gian rebuild index |

## Ghi nhớ

- PostgreSQL quản lý database; pgvector bổ sung kiểu vector, toán tử và index; Spring AI PgVectorStore kết nối các thành phần đó qua JDBC.
- Một hàng vector store thường chứa ID, content, metadata và embedding.
- EmbeddingModel tạo vector; pgvector lưu và tìm vector.
- Exact search mặc định cho recall chính xác; HNSW và IVFFlat đổi một phần recall lấy tốc độ.
- Metric và operator class phải khớp: cosine dùng <=> và vector_cosine_ops, L2 dùng <-> và vector_l2_ops, inner product dùng <#> và vector_ip_ops.
- Dimensions phải đồng nhất giữa model, cột và index; giới hạn index khác nhau theo kiểu vector và phiên bản pgvector.
- Spring AI hiện yêu cầu bật schema initialization một cách tường minh; initialize-schema mặc định là false.
- Metadata filter được chuyển sang PostgreSQL JSON path; filter ANN có thể làm giảm số kết quả nếu scan không đủ ứng viên.
- Hãy benchmark cả latency và recall, dùng EXPLAIN, quản lý migration, backup, role và tenant scope.

## Tài liệu tham khảo

- [Spring AI Reference – PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): starter, prerequisite extension, schema, cấu hình PgVectorStore, metadata filter và native JDBC client.
- [Spring AI Reference – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore API, Document, SearchRequest, EmbeddingModel và retrieval.
- [pgvector – README chính thức](https://github.com/pgvector/pgvector): kiểu vector, toán tử, exact search, HNSW, IVFFlat, filter, iterative scans và vận hành.
