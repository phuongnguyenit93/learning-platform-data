# Sai mô hình embedding, số chiều hoặc cấu hình chỉ mục

Khi hệ thống RAG bắt đầu trả về kết quả tìm kiếm kém, không có kết quả hoặc lỗi ngay lúc truy vấn, nguyên nhân có thể nằm ở embedding model và vector index. Một lỗi phổ biến là ứng dụng tạo vector truy vấn bằng model hoặc cấu hình khác với vector đã được lưu. Một lỗi khác là số chiều của vector không khớp với schema của vector store. Ngay cả khi số chiều bằng nhau, model, phiên bản, cách tiền xử lý hoặc metric tìm kiếm không tương thích vẫn có thể làm kết quả sai.

Trong SPRING_AI_RAG, vector không chỉ là một mảng số. Nó được tạo ra theo một hợp đồng gồm model, revision, số chiều, tokenizer, cách chuẩn hóa, cách tạo input và phiên bản chunking. Vector index cũng có hợp đồng riêng: dimensions, distance metric, operator class, index algorithm, metadata schema và filter policy. Hai hợp đồng này phải tương thích trong cả ingestion lẫn retrieval.

Bài học này giúp nhận diện triệu chứng, thu thập bằng chứng, kiểm tra cấu hình runtime và schema, phân biệt lỗi dimension với lỗi semantic compatibility, sau đó khôi phục bằng cách re-embedding và migration có kiểm soát. Mục tiêu là sửa đúng nguồn sai lệch mà không làm trộn vector không tương thích trong cùng một index.

## 1. Nhận diện các nhóm lỗi

Lỗi embedding/index thường rơi vào bốn nhóm:

1. **Lỗi số chiều:** vector do model tạo ra có dimensions khác với dimensions của cột hoặc collection.
2. **Lỗi model/profile:** ingestion và query dùng model, revision, output dimension hoặc preprocessing không tương thích.
3. **Lỗi metric/index:** distance metric, operator class hoặc index algorithm không khớp với cách truy vấn.
4. **Lỗi dữ liệu/version:** index chứa vector từ nhiều profile, chunker hoặc nguồn dữ liệu khác nhau mà không được phân biệt.

Cần xác định nhóm lỗi trước khi thay đổi cấu hình. Nếu dimension mismatch, request có thể thất bại ngay tại provider adapter hoặc database. Nếu dimensions khớp nhưng model không tương thích, request có thể chạy thành công nhưng retrieval quality giảm mà không có exception.

| Nhóm | Biểu hiện điển hình | Bằng chứng cần tìm |
|---|---|---|
| Dimension mismatch | Lỗi insert/query, vector size invalid | Dimension thực tế và dimension schema |
| Model mismatch | Query chạy nhưng recall giảm mạnh | Model/revision lúc ingest và lúc query |
| Metric/index mismatch | Ranking bất thường hoặc index không được dùng | Metric, operator class và query plan |
| Mixed profile | Một số tài liệu tìm được, số khác biến mất | Metadata profile/version theo chunk |
| Preprocessing mismatch | Query gần nghĩa nhưng không tìm thấy | Prefix, normalization, tokenizer, chunking |
| Stale configuration | Chỉ một instance lỗi | Effective config và deployment version |

## 2. Hiểu hợp đồng embedding

Mỗi vector phải được tạo theo một cấu hình có thể nhận diện và tái hiện. Không nên chỉ lưu tên model trong một biến cấu hình rồi cho rằng mọi vector từ model đó đều tương thích.

Một embedding profile nên mô tả ít nhất:

| Thành phần | Ví dụ | Tại sao cần lưu |
|---|---|---|
| Provider | OpenAI, Azure, local runtime | Xác định cách gọi và semantics |
| Model ID | Tên model embedding | Chọn encoder |
| Model revision | Version/deployment/release | Tránh alias thay đổi âm thầm |
| Output dimensions | 768, 1024, 1536 | Phải khớp schema |
| Tokenizer/encoding | Encoding tương ứng model | Kiểm soát input length |
| Document input template | Prefix hoặc task instruction | Ảnh hưởng vector tài liệu |
| Query input template | Prefix hoặc task instruction | Ảnh hưởng vector truy vấn |
| Normalization | Raw hoặc L2 normalized | Phải tương thích metric |
| Preprocessing version | Clean text, language handling | Đảm bảo input nhất quán |
| Chunker version | Splitter và overlap | Thay đổi nội dung vector |
| Index metric | Cosine, inner product, L2 | Xác định phép so sánh |
| Profile version | ID cấu hình bất biến | Phân biệt các lần migration |

Model ID giống nhau chưa chắc profile giống nhau. Một provider có thể cho phép chọn output dimensions; model alias có thể được cập nhật; một ứng dụng có thể thêm prefix cho document nhưng quên prefix cho query.

### Dimensions bằng nhau chưa chứng minh tương thích

Hai model có thể cùng tạo vector 1.536 chiều nhưng dùng không gian embedding khác nhau. Vector của model A và vector của model B không tự động có thể so sánh với nhau. Phép tính cosine vẫn trả ra một con số, nhưng con số đó không mang ý nghĩa relevance đáng tin cậy.

Không trộn vector giữa hai model chỉ vì chúng có cùng số chiều. Phải xác nhận chúng thuộc cùng một embedding contract hoặc một cặp query/document encoder được nhà cung cấp thiết kế tương thích.

## 3. Phân biệt document encoder và query encoder

Một số hệ thống dùng cùng một encoder cho document và query. Một số embedding model hỗ trợ cách mã hóa bất đối xứng: document và query có task instruction hoặc prefix khác nhau nhưng được huấn luyện để tạo vector trong cùng không gian.

Vì vậy, không bắt buộc chuỗi input của query và document phải giống nhau. Điều bắt buộc là cặp encoder và preprocessing phải tuân theo hướng dẫn của model.

Ví dụ minh họa:

~~~text
Document input:
passage: Chính sách hoàn tiền áp dụng trong vòng 14 ngày...

Query input:
query: Tôi có thể yêu cầu hoàn tiền sau bao lâu?
~~~

Nếu model được thiết kế cho hai task riêng, việc bỏ prefix query hoặc dùng prefix passage cho cả hai có thể làm giảm chất lượng. Ngược lại, không tự thêm prefix nếu model không yêu cầu.

Lưu lại document input template và query input template riêng. Khi thay đổi một trong hai, coi đó là thay đổi embedding profile cần đánh giá lại và có thể phải re-embed.

## 4. Các triệu chứng cần phân biệt

### Lỗi rõ ràng khi ghi vector

Provider trả vector nhưng VectorStore hoặc database từ chối vì số chiều không đúng. Ví dụ index khai báo vector(1536) nhưng model trả vector 768 chiều.

### Lỗi ngay khi truy vấn

Query embedding có dimensions khác với cột vector hoặc collection. Lỗi có thể xuất hiện khi similarity search thực thi.

### Truy vấn thành công nhưng kết quả kém

Đây là trường hợp khó phát hiện hơn. Vector dimensions khớp nhưng query model khác document model, preprocessing thay đổi hoặc metric sai. Không có exception nhưng topK không còn liên quan.

### Chỉ tài liệu mới hoặc cũ tìm được

Có thể index đang chứa vector của hai profile. Tài liệu mới được embed bằng model mới, còn tài liệu cũ giữ vector model cũ. Nếu query dùng một profile duy nhất, một nhóm tài liệu sẽ bị giảm chất lượng hoặc không thể tìm đúng.

### Một môi trường hoạt động, môi trường khác lỗi

Có thể staging và production dùng khác model alias, dimensions, database schema, extension version, environment variable hoặc secret/config map. So sánh cấu hình thực tế sau khi ứng dụng khởi động, không chỉ so sánh file cấu hình trong repository.

## 5. Đọc lỗi dimension mismatch

Thông báo lỗi thường chỉ ra hai giá trị:

- Dimension thực tế của vector được gửi.
- Dimension được khai báo trong schema hoặc index.

Ví dụ:

~~~text
expected 1536 dimensions, not 768
~~~

Cách đọc: dữ liệu đầu vào có 768 phần tử nhưng cột/index yêu cầu 1.536. Đây là lỗi cấu trúc, không phải lỗi cosine threshold hay topK.

Một số backend có thể báo lỗi dưới dạng:

- Invalid vector size.
- Dimension mismatch.
- Vector length does not match column type.
- Embedding dimension is incompatible with collection.
- Cannot insert vector with N dimensions into vector(M).

Ghi lại tên operation, model profile ID, expected dimensions và actual dimensions. Không log raw text hoặc vector đầy đủ để chẩn đoán lỗi này.

### Không sửa bằng cách thêm số 0

Không pad vector 768 chiều thành 1.536 chiều bằng cách thêm số 0. Cũng không cắt 1.536 chiều xuống 768 tùy ý. Những thao tác này không biến hai embedding space thành tương thích.

Chỉ dùng output dimension reduction nếu model/provider chính thức hỗ trợ tham số dimensions hoặc một quy trình projection được thiết kế, version hóa và đánh giá. Khi output dimensions thay đổi, schema/index và toàn bộ vector của profile tương ứng phải được xử lý nhất quán.

## 6. Kiểm tra model và dimensions tại runtime

Đừng chỉ xem application.yml hoặc environment file. Hãy xác định cấu hình hiệu lực mà instance đang dùng.

Thu thập các thông tin sau từ runtime:

- Provider và endpoint/region.
- Model ID và revision/deployment.
- Output dimensions đã cấu hình.
- Query/document input template version.
- Preprocessing và normalization version.
- Index/collection được truy vấn.
- Index dimensions và distance metric.
- Application build/config version.
- Instance/pod đang xử lý request.

Nếu dùng model alias, xác định alias đó có pin revision hay có thể trỏ sang model khác theo thời gian. Nếu provider không cung cấp revision cố định, ghi model alias, deployment, region và thời điểm xác nhận.

### Kiểm tra vector thực tế

Tạo một input synthetic và gọi đúng EmbeddingModel đang chạy. Kiểm tra:

1. Vector không null.
2. Vector không rỗng.
3. Số phần tử bằng dimensions mong đợi.
4. Mọi phần tử là số hữu hạn, không phải NaN hoặc Infinity.
5. Norm có giá trị hợp lý và không bằng 0 nếu profile không cho phép zero vector.
6. Output dimension không thay đổi giữa các request cùng profile.

Ví dụ validator do ứng dụng định nghĩa:

~~~java
public final class EmbeddingVectorValidator {

    public static void validate(
            float[] vector,
            int expectedDimensions) {

        if (vector == null || vector.length == 0) {
            throw new IllegalStateException(
                "Embedding vector is empty"
            );
        }

        if (vector.length != expectedDimensions) {
            throw new IllegalStateException(
                "Embedding dimension mismatch: expected "
                    + expectedDimensions
                    + ", actual "
                    + vector.length
            );
        }

        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalStateException(
                    "Embedding contains a non-finite value"
                );
            }
        }
    }

    private EmbeddingVectorValidator() {}
}
~~~

Validator chỉ ghi expected/actual dimensions, không ghi vector hoặc nội dung input. Trong triển khai thực tế, exception được chuyển thành error code an toàn trước khi log.

## 7. Kiểm tra profile ingestion và query có tương thích

So sánh profile dùng lúc nạp tài liệu với profile dùng lúc tạo query embedding. Đừng chỉ so sánh model name.

Ví dụ manifest do ứng dụng quản lý:

~~~yaml
embeddingProfile:
  id: knowledge-embedding-v3
  provider: provider-a
  model: embedding-model-x
  revision: pinned-revision-2026-01
  dimensions: 1536
  normalization: l2
  documentTemplateVersion: passage-v2
  queryTemplateVersion: query-v2
  preprocessingVersion: text-clean-v4
  chunkerVersion: semantic-chunker-v3
vectorIndex:
  name: knowledge_v3
  dimensions: 1536
  distanceMetric: cosine
  operatorClass: vector_cosine_ops
  algorithm: hnsw
  embeddingProfileId: knowledge-embedding-v3
~~~

Đây là schema minh họa do ứng dụng định nghĩa, không phải cấu hình YAML chuẩn của Spring AI. Mục đích là tạo một manifest có thể kiểm tra và lưu cùng index.

Một kiểm tra tương thích có thể so sánh các trường bắt buộc:

~~~java
public record EmbeddingProfile(
    String id,
    String provider,
    String model,
    String revision,
    int dimensions,
    String normalization,
    String documentTemplateVersion,
    String queryTemplateVersion,
    String preprocessingVersion,
    String chunkerVersion
) {}

public void assertCompatible(
        EmbeddingProfile ingestion,
        EmbeddingProfile query) {

    if (!ingestion.id().equals(query.id())
            || !ingestion.provider().equals(query.provider())
            || !ingestion.model().equals(query.model())
            || !ingestion.revision().equals(query.revision())
            || ingestion.dimensions() != query.dimensions()
            || !ingestion.normalization().equals(query.normalization())
            || !ingestion.documentTemplateVersion()
                .equals(query.documentTemplateVersion())
            || !ingestion.queryTemplateVersion()
                .equals(query.queryTemplateVersion())
            || !ingestion.preprocessingVersion()
                .equals(query.preprocessingVersion())
            ) {
        throw new IllegalStateException(
            "Embedding profiles are incompatible"
        );
    }
}
~~~

Đoạn code là ví dụ đơn giản cho hệ thống dùng cùng encoder. Với model bất đối xứng, thay so sánh document/query template bằng một contract đã khai báo rõ cặp encoder hợp lệ. chunkerVersion có thể khác nếu index chứa nhiều document generation, nhưng phải được ghi nhận và đánh giá riêng; nó không tự động làm vector space không tương thích.

Metric và index target thuộc cấu hình vector index, không phải thuộc tính của encoder. Hãy kiểm tra riêng rằng vector index có dimensions đúng, profile ID đúng, metric/operator class tương thích và index algorithm phù hợp.

Có thể biểu diễn phần kiểm tra index riêng:

~~~java
public record VectorIndexProfile(
    String name,
    String embeddingProfileId,
    int dimensions,
    String distanceMetric,
    String operatorClass,
    String algorithm
) {}

public void assertIndexCompatible(
        EmbeddingProfile embedding,
        VectorIndexProfile index) {

    if (!embedding.id().equals(index.embeddingProfileId())
            || embedding.dimensions() != index.dimensions()) {
        throw new IllegalStateException(
            "Vector index does not match embedding profile"
        );
    }
}
~~~

Kiểm tra operator class và algorithm cần adapter riêng theo backend. Với pgvector, đối chiếu metric với operator class tương ứng; không áp tên operator class của pgvector cho backend khác.

## 8. Kiểm tra cấu hình Spring AI

Spring AI sử dụng EmbeddingModel để tạo vector và VectorStore để lưu/truy xuất Document. Tùy implementation, VectorStore có thể nhận EmbeddingModel trong cấu hình và tự tạo embedding khi add hoặc similarity search.

Điểm cần xác minh:

- EmbeddingModel được inject vào VectorStore là model nào?
- Đường ingestion có gọi đúng model đó không?
- Đường query có dùng cùng profile hoặc query encoder tương thích không?
- Có service tùy chỉnh tự gọi EmbeddingModel ngoài VectorStore không?
- Có nơi nào tạo embedding một lần rồi VectorStore lại embed lần nữa không?
- VectorStore đang trỏ đến index/collection nào?
- Dimensions và metric được cấu hình ở đâu?

### Một đường đi thống nhất

Với cách dùng VectorStore quản lý embedding:

~~~java
vectorStore.add(documents);

List<Document> matches =
    vectorStore.similaritySearch(searchRequest);
~~~

Trong cấu hình này, cần xác minh VectorStore được tạo với đúng EmbeddingModel và index. Không thay EmbeddingModel trong một bean nhưng giữ collection cũ với vector profile khác.

Nếu ứng dụng tự tạo query vector rồi gọi backend tìm kiếm trực tiếp, phải kiểm tra query encoder và document encoder cùng contract. Không giả định similaritySearch ở mọi adapter có cùng hành vi; kiểm tra implementation đang dùng.

### Đặt profile ở một nơi có kiểm soát

Tránh khai báo model name và dimensions rải rác trong nhiều service. Tạo một cấu hình profile duy nhất để ingestion, query, migration và diagnostics cùng sử dụng. Khi profile thay đổi, thay version hoặc ID rõ ràng.

## 9. Kiểm tra schema và dimensions của vector store

Schema phải phản ánh dimensions của embedding profile đang dùng. Nếu model tạo vector 1.536 chiều, column hoặc collection phải hỗ trợ đúng dimensions đó.

Với PostgreSQL và pgvector, có thể khai báo column:

~~~sql
CREATE TABLE knowledge_chunk_v3 (
    id           text PRIMARY KEY,
    tenant_id    text NOT NULL,
    document_id  text NOT NULL,
    profile_id   text NOT NULL,
    content_hash text NOT NULL,
    embedding    vector(1536) NOT NULL
);
~~~

Con số 1.536 chỉ là ví dụ. Phải lấy dimensions từ model profile đã được xác minh.

Có thể kiểm tra kiểu cột:

~~~sql
SELECT
    table_schema,
    table_name,
    column_name,
    format_type(a.atttypid, a.atttypmod) AS data_type
FROM information_schema.columns c
JOIN pg_class t
  ON t.relname = c.table_name
JOIN pg_namespace n
  ON n.oid = t.relnamespace
 AND n.nspname = c.table_schema
JOIN pg_attribute a
  ON a.attrelid = t.oid
 AND a.attname = c.column_name
 AND a.attnum > 0
 AND NOT a.attisdropped
WHERE c.table_name = 'knowledge_chunk_v3'
  AND c.column_name = 'embedding';
~~~

Trong database có nhiều schema hoặc bảng trùng tên, bổ sung điều kiện schema và relation identity để truy vấn đúng cột. Có thể dùng psql để xem schema trực tiếp.

### Kiểm tra phiên bản extension

~~~sql
SELECT extversion
FROM pg_extension
WHERE extname = 'vector';
~~~

Phiên bản pgvector có thể ảnh hưởng khả năng index, giới hạn dimensions và tính năng được hỗ trợ. Đối chiếu với phiên bản backend thực tế thay vì dựa vào môi trường local.

## 10. Kiểm tra distance metric và operator class

Vector store cần dùng metric phù hợp với embedding profile và index operator class.

Với pgvector, các operator phổ biến:

| Operator | Phép đo | Ý nghĩa |
|---|---|---|
| <=> | Cosine distance | Khoảng cách cosine |
| <-> | L2 distance | Euclidean distance |
| <#> | Negative inner product | Trả về âm của inner product để hỗ trợ sắp xếp tăng dần |

Các operator class HNSW thường tương ứng:

| Metric | Operator class |
|---|---|
| Cosine | vector_cosine_ops |
| L2 | vector_l2_ops |
| Inner product | vector_ip_ops |

Ví dụ index cosine:

~~~sql
CREATE INDEX knowledge_chunk_v3_embedding_hnsw
ON knowledge_chunk_v3
USING hnsw (embedding vector_cosine_ops);
~~~

Nếu query dùng cosine nhưng index được tạo với operator class cho L2 hoặc inner product, query có thể không tận dụng index như mong đợi hoặc kế hoạch tìm kiếm không phù hợp. Cần kiểm tra SQL thực tế do adapter phát ra và query plan.

Không chọn metric chỉ vì một metric phổ biến. Dùng metric theo model/provider recommendation và benchmark trên tập truy vấn có nhãn. Với vector đã L2-normalize, cosine similarity và inner product có quan hệ toán học đơn giản hơn; tuy vậy, phải xác nhận normalization thực sự được áp dụng nhất quán.

### Kiểm tra index hiện tại

~~~sql
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE tablename = 'knowledge_chunk_v3';
~~~

Xem operator class trong indexdef, đồng thời kiểm tra query plan bằng EXPLAIN (ANALYZE, BUFFERS) trên truy vấn thử nghiệm phù hợp. Không chạy truy vấn phân tích nặng trên production trong giờ cao điểm nếu chưa đánh giá tác động.

## 11. Kiểm tra normalization và phân bố vector

Một số embedding pipeline chuẩn hóa vector về unit length; một số giữ nguyên output gốc. Nếu ingestion và query có cách xử lý khác nhau, ranking có thể thay đổi.

Có thể tính norm:

\[
\|v\|_2 = \sqrt{\sum_{i=1}^{d} v_i^2}
\]

Với vector L2-normalized, norm xấp xỉ 1. Sai số dấu phẩy động có thể làm giá trị hơi lệch.

Kiểm tra trên một tập mẫu:

- Norm trung bình, nhỏ nhất và lớn nhất.
- Tỷ lệ vector zero hoặc gần zero.
- Giá trị NaN/Infinity.
- Dimension thực tế.
- Tỷ lệ vector theo profile ID.
- Phân bố theo thời điểm ingestion.

Không cần ghi vector đầy đủ vào log. Chỉ ghi thống kê tổng hợp và profile reference.

Nếu model đã trả vector normalized, không chuẩn hóa lần hai theo cách không được thiết kế. Nếu model không yêu cầu normalization, không tự thêm chỉ vì metric là cosine mà không xác nhận behavior của adapter.

## 12. Kiểm tra preprocessing và chunking

Model đúng và dimensions đúng vẫn có thể cho kết quả kém nếu nội dung đưa vào embedding thay đổi.

Những khác biệt thường gặp:

- Bỏ tiêu đề tài liệu ở ingestion nhưng thêm tiêu đề vào query path.
- Thay đổi Unicode normalization hoặc xử lý dấu tiếng Việt.
- Loại bỏ bảng, code hoặc ký tự đặc biệt.
- Thêm prefix vào một bên nhưng không bên còn lại.
- Đổi tokenizer hoặc cách đếm token.
- Thay chunk size, overlap hoặc semantic splitter.
- Đưa metadata vào text ở ingestion nhưng không làm tương tự trong pipeline mới.

Không phải mọi thay đổi preprocessing đều buộc phải đổi model hoặc schema dimensions, nhưng chúng có thể làm vector phân bố khác và retrieval quality thay đổi. Ghi version và đánh giá trên benchmark trước khi rollout.

### Ví dụ kiểm tra input đã chuẩn hóa

Tạo synthetic fixture với cùng nội dung và chạy qua document preprocessing và query preprocessing. So sánh các bước biến đổi, không log nội dung thật. Nếu model yêu cầu prefix khác nhau, test phải xác nhận đúng prefix cho từng task.

## 13. Kiểm tra model alias và cấu hình giữa các môi trường

Một số hệ thống dùng tên alias thay cho revision cố định. Alias có thể trỏ sang deployment hoặc model revision khác sau khi thay cấu hình.

Kiểm tra:

- Environment variables và secrets tại runtime.
- ConfigMap/Secret version của pod.
- Provider endpoint và region.
- Model deployment name.
- Output dimension parameter.
- Model version được provider trả về nếu có.
- Spring profile đang active.
- Bean nào thực sự được inject vào VectorStore.
- Instance cũ còn chạy sau deployment hay không.

Nếu chỉ một số pod lỗi, so sánh effective profile fingerprint của từng instance. Có thể rolling deployment khiến một phần pod dùng model mới trong khi index vẫn chứa vector cũ.

Không in API key hoặc toàn bộ environment variables ra log khi điều tra. Chỉ hiển thị các trường profile đã allowlist và đã loại secret.

## 14. Tạo profile fingerprint và metadata index

Để phát hiện index bị trộn profile, gắn profile ID/version vào metadata của từng chunk hoặc lưu trong index manifest.

Ví dụ metadata:

~~~json
{
  "embedding_profile_id": "knowledge-embedding-v3",
  "embedding_dimensions": 1536,
  "embedding_model": "embedding-model-x",
  "embedding_revision": "pinned-revision-2026-01",
  "preprocessing_version": "text-clean-v4",
  "chunker_version": "semantic-chunker-v3",
  "source_version": "policy-2026-04"
}
~~~

Metadata này không thay thế schema validation. Nó giúp truy vết và phát hiện dữ liệu thuộc profile khác.

Một fingerprint có thể được tạo từ các trường profile canonicalized. Không dùng Object.hashCode() làm fingerprint bền vững vì kết quả không phải hợp đồng lưu trữ giữa runtime/version. Dùng canonical serialization và cryptographic hash do ứng dụng định nghĩa.

Mỗi index nên có manifest mô tả:

- Index/collection ID.
- Embedding profile ID và fingerprint.
- Dimensions.
- Distance metric và operator class.
- Vector index algorithm.
- Metadata schema version.
- Ngày tạo và trạng thái migration.
- Corpus snapshot hoặc ingestion generation.

## 15. Cây chẩn đoán nhanh

~~~mermaid
flowchart TD
    A["RAG search lỗi hoặc kết quả kém"] --> B{"Có dimension error?"}
    B -->|Có| C["So sánh actual vector dimensions với schema"]
    C --> D{"Không khớp?"}
    D -->|Có| E["Xác định profile sai và re-embed/migrate"]
    D -->|Không| F["Kiểm tra adapter, payload và schema thực tế"]
    B -->|Không| G{"Query chạy nhưng recall giảm?"}
    G -->|Có| H["So sánh model/revision/preprocessing"]
    H --> I["Kiểm tra metric, normalization, mixed profile"]
    G -->|Không| J["Kiểm tra index target, filter, query plan"]
    E --> K["Canary, verify và cutover"]
    I --> K
    J --> K
~~~

Thứ tự kiểm tra giúp tránh thay nhiều biến cùng lúc. Bắt đầu từ bằng chứng lỗi cụ thể, sau đó mới kiểm tra semantic compatibility và quality.

## 16. Runbook: xử lý dimension mismatch

Khi thấy lỗi dimensions:

1. Dừng hoặc pause job ingestion đang ghi vector sai profile.
2. Ghi lại expected dimensions từ schema/index.
3. Gọi đúng EmbeddingModel runtime và đo actual dimensions bằng input synthetic.
4. Kiểm tra model, revision, output dimension parameter và provider endpoint.
5. Kiểm tra pod/instance nào đang dùng cấu hình khác.
6. Xác định vector sai đã được ghi vào index chưa.
7. Nếu chưa ghi, sửa profile hoặc schema theo kế hoạch được duyệt.
8. Nếu đã ghi một phần, cách ly generation đó và lập danh sách chunk/document bị ảnh hưởng.
9. Re-embed từ source text bằng profile thống nhất.
10. Upsert vào index generation tương thích.
11. Chạy dimension check và retrieval canary.
12. Chỉ resume ingestion khi preflight profile/schema pass.

Không tự đổi column dimensions trên index đang phục vụ traffic mà không có migration plan. Thay schema có thể ảnh hưởng index, query plan, adapter và các instance đang chạy.

## 17. Runbook: dimensions khớp nhưng retrieval quality giảm

Nếu request thành công nhưng kết quả sai:

1. So sánh model provider/model ID/revision giữa ingestion và query.
2. So sánh output dimension parameter.
3. Kiểm tra document/query input template.
4. Kiểm tra normalization và preprocessing.
5. Kiểm tra index có vector từ nhiều profile hay không.
6. Xác minh distance metric và operator class.
7. Xác minh query threshold và score interpretation.
8. Kiểm tra topK, metadata filter và tenant scope.
9. Chạy benchmark query có gold evidence trên index snapshot.
10. So sánh Recall@k, nDCG, empty retrieval và latency.
11. Nếu profile không tương thích, tạo index mới và re-embed.
12. Nếu profile đúng, tiếp tục điều tra chunking, filter và retrieval strategy.

Đừng vội tăng topK hoặc hạ threshold để che lỗi model mismatch. Điều đó có thể làm tăng noise và chi phí mà không sửa được không gian embedding sai.

## 18. Không sửa vector cũ bằng cách chuyển đổi tùy tiện

Không thể tái tạo embedding mới từ vector cũ một cách đáng tin cậy nếu không có phép biến đổi được model/provider hỗ trợ. Vector cũ đã mất thông tin văn bản và được biểu diễn trong không gian khác.

Khi đổi model hoặc profile không tương thích:

- Lấy lại source document/chunk text.
- Chạy preprocessing và chunking theo profile mục tiêu.
- Tạo vector mới.
- Lưu vector vào index mới hoặc generation riêng.
- Kiểm tra metadata, tenant và ACL.
- Đánh giá retrieval trước cutover.

Nếu source text không còn, không giả vờ chuyển vector cũ bằng cách pad, truncate hoặc random projection. Đánh dấu tài liệu thiếu nguồn và xử lý theo quy trình phục hồi dữ liệu.

## 19. Migration an toàn sang embedding profile mới

Không nên thay model trong runtime rồi tiếp tục ghi vào index cũ. Tạo một index generation mới giúp giữ được rollback và so sánh.

Quy trình tham khảo:

1. Chọn embedding profile mới và ghi manifest.
2. Tạo collection/table/index mới đúng dimensions và metric.
3. Kiểm tra adapter có thể insert và query vector synthetic.
4. Chụp corpus/source snapshot hoặc xác định generation dữ liệu.
5. Re-embed theo batch có checkpoint và idempotency.
6. Ghi profile metadata cho từng chunk.
7. Giữ nguyên tenant ID, ACL, document version và source reference.
8. Xác minh số chunk, dimensions và profile distribution.
9. Chạy benchmark offline trên index mới.
10. Chạy shadow query hoặc canary traffic.
11. So sánh quality, latency, cost và lỗi.
12. Chuyển routing/alias sang index mới khi đạt tiêu chí.
13. Giữ index cũ trong thời gian rollback được phê duyệt.
14. Xóa index cũ sau khi hết thời gian giữ và đã xác minh cutover.

~~~mermaid
flowchart LR
    A["Current index v1"] --> B["Serve production"]
    A --> C["Read source snapshot"]
    C --> D["Re-embed with profile v2"]
    D --> E["Build index v2"]
    E --> F["Validate dimensions and retrieval"]
    F --> G["Shadow / canary"]
    G --> H["Switch alias or routing"]
    H --> I["Monitor and retain rollback window"]
    I --> J["Retire v1 after approval"]
~~~

Nếu cần dual-write trong thời gian migration, ghi rõ index generation nào nhận dữ liệu và bảo đảm retry idempotent. Không để một document update chỉ được ghi vào một index mà không có reconciliation.

## 20. Kiểm tra consistency sau re-embedding

Sau khi tạo index mới, so sánh:

| Kiểm tra | Điều kiện đạt |
|---|---|
| Chunk count | Khớp snapshot và quy tắc loại trừ |
| Dimension | Mọi vector cùng dimensions của profile |
| Finite values | Không NaN/Infinity |
| Profile metadata | Không có profile ngoài dự kiến |
| Tenant/ACL metadata | Được giữ nguyên và đúng nguồn |
| Document version | Không trộn phiên bản cũ/mới ngoài kế hoạch |
| Duplicate IDs | Không có duplicate ngoài quy tắc |
| Index readiness | Backend xác nhận index hoạt động |
| Retrieval canary | Tìm được evidence mong đợi |
| Query metric | Đúng metric/operator class |

Đếm số row là chưa đủ. Có thể đủ row nhưng một số vector được tạo từ sai model hoặc metadata tenant bị gán sai.

## 21. Kiểm thử canary cho embedding profile

Tạo một tập nhỏ các cặp query và document có expected match rõ ràng, dùng dữ liệu synthetic hoặc đã được phép.

Ví dụ:

| Query | Document kỳ vọng |
|---|---|
| Thời hạn hoàn tiền là bao lâu? | Chính sách quy định thời hạn hoàn tiền |
| Làm sao đổi địa chỉ giao hàng? | Quy trình cập nhật địa chỉ |
| Bảo hành áp dụng cho phụ kiện không? | Điều khoản bảo hành phụ kiện |
| Mã hợp đồng AB-2048 | Tài liệu có mã AB-2048 |

Kiểm tra:

- Query và document encoder theo đúng profile.
- Vector dimensions và norm.
- TopK có chứa gold document.
- Distance score nằm trong phân bố mong đợi.
- Metadata filter và tenant scope đúng.
- Kết quả ổn định giữa các instance.

Không dùng một ngưỡng similarity cố định cho mọi model và metric. Recalibrate threshold trên benchmark của profile mới.

## 22. Kiểm tra score và threshold sau khi đổi metric

Score của cosine distance, L2 distance và inner product không cùng thang đo hoặc cùng chiều tốt/xấu. Một ứng dụng có thể đang dùng điều kiện score lớn hơn threshold, nhưng adapter trả distance mà giá trị nhỏ hơn mới là gần hơn.

Cần xác minh:

- Adapter trả similarity hay distance.
- Giá trị score có được biến đổi trước khi trả về không.
- Higher-is-better hay lower-is-better.
- Threshold áp dụng trước hay sau reranking.
- Metric backend có đúng với cấu hình ứng dụng không.

Không copy threshold từ model/index cũ sang profile mới nếu chưa benchmark. Một threshold không phù hợp có thể làm retrieval trả rỗng dù vector và index vẫn hoạt động.

## 23. Kiểm tra index algorithm và query plan

Vector index như HNSW hoặc IVFFlat có tham số ảnh hưởng tốc độ và recall. Chúng không sửa được model mismatch nhưng có thể gây kết quả kém nếu cấu hình quá thấp hoặc query không dùng index như mong đợi.

Với pgvector:

- HNSW có tham số như m và ef_construction lúc build; hnsw.ef_search ảnh hưởng search.
- IVFFlat có lists khi build và probes khi query.
- Operator class phải khớp metric.
- Query plan cần được kiểm tra để xác định index có được sử dụng.

Điều chỉnh index algorithm sau khi xác nhận embedding contract và metric. Nếu model/profile sai, tối ưu HNSW chỉ làm hệ thống tìm nhanh hơn trong không gian vector không tương thích.

## 24. Theo dõi lỗi embedding/index bằng observability

Các trường telemetry hữu ích mà không cần log nội dung:

| Metric/event | Mục đích |
|---|---|
| embedding_profile_id | Nhận biết profile đang chạy |
| embedding_dimensions | Kiểm tra dimension thực tế |
| index_profile_id | Kiểm tra profile index |
| vector_store_name | Xác định backend/collection |
| embedding_error_total | Đếm lỗi theo error code |
| dimension_mismatch_total | Phát hiện sai chiều |
| embedding_latency | Theo dõi provider |
| vector_upsert_latency | Theo dõi lưu vector |
| retrieval_latency | Theo dõi truy vấn |
| retrieval_empty_rate | Phát hiện truy vấn không có kết quả |
| retrieval_quality_score | Theo dõi benchmark/canary |
| reembedding_progress | Theo dõi migration |
| profile_mismatch_total | Phát hiện profile không tương thích |

Không ghi raw question, document text hoặc vector values vào telemetry. Dùng request ID, batch ID và profile ID để nối log/trace. Không dùng tenant ID hoặc document ID làm metric label có cardinality cao nếu không có kiểm soát.

## 25. Cấu hình kiểm tra khi ứng dụng khởi động

Có thể fail fast nếu dimensions runtime không khớp với index manifest. Điều này tránh đợi đến request production đầu tiên mới phát hiện lỗi.

Ví dụ interface do ứng dụng định nghĩa:

~~~java
public interface EmbeddingProfileInspector {
    EmbeddingProfile activeProfile();
    int probeDimensions();
}

public interface VectorIndexInspector {
    String profileId();
    int dimensions();
    String distanceMetric();
    String operatorClass();
}

public void verifyAtStartup(
        EmbeddingProfileInspector embedding,
        VectorIndexInspector index,
        VectorIndexProfile expectedIndex) {

    EmbeddingProfile profile = embedding.activeProfile();

    if (embedding.probeDimensions() != profile.dimensions()) {
        throw new IllegalStateException(
            "Runtime embedding dimensions do not match profile"
        );
    }

    if (!expectedIndex.embeddingProfileId().equals(profile.id())
            || expectedIndex.dimensions() != profile.dimensions()
            || index.dimensions() != expectedIndex.dimensions()) {
        throw new IllegalStateException(
            "Embedding profile does not match vector index dimensions"
        );
    }

    if (!index.profileId().equals(profile.id())) {
        throw new IllegalStateException(
            "Embedding profile ID does not match vector index"
        );
    }

    if (!index.distanceMetric().equals(expectedIndex.distanceMetric())
            || !index.operatorClass().equals(expectedIndex.operatorClass())) {
        throw new IllegalStateException(
            "Vector index metric/operator class does not match manifest"
        );
    }
}
~~~

Inspector là adapter nội bộ cần triển khai theo provider và VectorStore cụ thể. Probe nên dùng input synthetic, không dùng dữ liệu người dùng. Với môi trường có nhiều profile hoặc index generation, kiểm tra từng route/alias thay vì giả định chỉ có một index.

## 26. Bảng xử lý sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Bước xác minh |
|---|---|---|
| Insert báo expected N dimensions | Model output khác schema | Probe actual dimensions, inspect column |
| Search báo dimension mismatch | Query encoder khác index | Kiểm tra query model/profile |
| Search không lỗi nhưng recall giảm | Model/revision hoặc preprocessing khác | So sánh profile fingerprint và benchmark |
| Chỉ tài liệu mới tìm được | Index trộn profile hoặc re-embed một phần | Group count theo profile ID |
| Kết quả xếp hạng bất thường | Metric/operator class sai | Inspect indexdef và score semantics |
| Index không được dùng | Operator class/query không khớp | EXPLAIN ANALYZE và SQL thực tế |
| Một pod lỗi, pod khác bình thường | Config drift | So sánh runtime profile theo instance |
| Sau deploy query trả rỗng | Index target/alias hoặc filter sai | Kiểm tra routing, metadata và canary |
| Model mới dimension giống cũ nhưng quality giảm | Không gian embedding khác | So sánh model revision và chạy re-embed |
| Migration xong thiếu tài liệu | Checkpoint hoặc source snapshot sai | Reconcile chunk IDs và source version |

## 27. Bài thực hành: điều tra và khôi phục index không tương thích

Tạo môi trường thử nghiệm có vector store và hai embedding profile giả lập. Profile A dùng dimensions 768; profile B dùng dimensions 1.024. Có thể dùng model thật trong môi trường test hoặc mock embedding adapter, nhưng phải kiểm tra đúng contract.

1. Tạo index A với dimensions 768 và metric cosine.
2. Nạp một tập tài liệu synthetic bằng profile A.
3. Ghi manifest profile A và metadata trên chunk.
4. Thay query embedding sang profile B nhưng giữ index A.
5. Quan sát lỗi dimension mismatch hoặc kết quả không hợp lệ tùy backend.
6. Khôi phục query profile A và xác nhận canary tìm được tài liệu.
7. Tạo profile C có cùng dimensions 768 nhưng model ID khác.
8. Chứng minh dimensions bằng nhau không chứng minh semantic compatibility bằng benchmark.
9. Tạo index C riêng với manifest profile C.
10. Re-embed source documents bằng profile C.
11. Kiểm tra count, dimensions, finite values, tenant metadata và source version.
12. Chạy Recall@k/nDCG trên cùng query set.
13. Kiểm tra metric, operator class và query plan.
14. Chạy shadow query hoặc canary.
15. Chuyển routing sang index C sau khi đạt tiêu chí.
16. Giữ index A trong rollback window.
17. Mô phỏng rollback và xác nhận query profile/index routing quay lại đồng bộ.

Bài thực hành đạt khi người học có thể xác định lỗi nằm ở dimensions, model profile hay metric/index; giải thích vì sao vector cùng chiều vẫn có thể không tương thích; và thực hiện re-embedding/migration mà không trộn profile hoặc làm mất tenant metadata.

## 28. Checklist trước khi phát hành

- [ ] Có embedding profile được version hóa.
- [ ] Đã ghi provider, model, revision và output dimensions.
- [ ] Document encoder và query encoder là một cặp tương thích.
- [ ] Prefix/task instruction được áp dụng đúng.
- [ ] Preprocessing, tokenizer và chunker version được ghi nhận.
- [ ] Normalization policy nhất quán.
- [ ] Runtime vector dimensions được kiểm tra.
- [ ] Vector không null, rỗng, NaN hoặc Infinity.
- [ ] Index schema dimensions khớp profile.
- [ ] Distance metric và operator class tương thích.
- [ ] Score semantics và threshold được xác nhận.
- [ ] Index manifest có profile ID/fingerprint.
- [ ] Không trộn vector của model không tương thích.
- [ ] Ingestion và query dùng đúng model/profile.
- [ ] Spring AI VectorStore được cấu hình với đúng EmbeddingModel.
- [ ] Không embedding trùng ngoài ý muốn trong pipeline.
- [ ] Migration dùng index generation mới khi profile thay đổi.
- [ ] Re-embedding lấy lại source text và có checkpoint.
- [ ] Tenant, ACL, document version và metadata được bảo toàn.
- [ ] Có canary query và benchmark retrieval.
- [ ] Đã kiểm tra query plan/index usage.
- [ ] Có shadow/canary, rollback và thời gian giữ index cũ.
- [ ] Observability chỉ ghi profile, dimensions và error code; không ghi nội dung/vector.
- [ ] Có startup compatibility check và regression test.

Khi chẩn đoán lỗi embedding, hãy kiểm tra dimensions trước vì đây là lỗi cấu trúc dễ xác nhận. Nếu dimensions khớp nhưng chất lượng giảm, so sánh toàn bộ embedding profile, preprocessing, metric và index metadata. Trong SPRING_AI_RAG, chỉ dùng vector có cùng hợp đồng hoặc cặp encoder tương thích trong một index generation. Khi đổi model hoặc dimensions, tạo index mới, re-embed từ source và kiểm chứng bằng canary trước khi chuyển traffic.

## 29. Tài liệu tham khảo

- Spring AI Reference — Embeddings: https://docs.spring.io/spring-ai/reference/api/embeddings.html
- Spring AI Reference — Vector Databases: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- pgvector — Vector similarity search: https://github.com/pgvector/pgvector
- PostgreSQL Documentation — Information Schema: https://www.postgresql.org/docs/current/information-schema.html
- PostgreSQL Documentation — EXPLAIN: https://www.postgresql.org/docs/current/using-explain.html

