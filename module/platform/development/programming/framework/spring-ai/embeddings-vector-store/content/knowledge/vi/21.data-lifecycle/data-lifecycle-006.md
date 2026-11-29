# Tái tạo toàn bộ embeddings khi đổi mô hình hoặc số chiều

Embedding vector được tạo bởi một mô hình cụ thể, với phiên bản, cách tiền xử lý và số chiều xác định. Khi thay mô hình hoặc thay số chiều embedding, vector cũ và vector mới có thể thuộc các không gian biểu diễn khác nhau. Dù hai vector có cùng số chiều, điều đó không có nghĩa chúng có thể so sánh trực tiếp. Nếu tiếp tục dùng query embedding mới để tìm trong kho chứa document embedding cũ, thứ hạng similarity có thể sai mà không phát sinh lỗi kỹ thuật rõ ràng.

Vì vậy, thay đổi embedding model hoặc dimension cần được xem là một lần chuyển thế hệ dữ liệu (embedding generation migration). Hệ thống phải tạo lại embedding cho toàn bộ tập document/chunk còn hiệu lực, kiểm tra độ đầy đủ và chất lượng, chuyển truy vấn sang thế hệ mới, đồng thời giữ khả năng quay lại thế hệ cũ trong thời gian quan sát.

Bài này trình bày cách quản lý phiên bản embedding, thiết kế schema, backfill có checkpoint, đồng bộ dữ liệu phát sinh trong lúc migration, xác minh kết quả và cutover an toàn với Spring AI và PGvector.

## 1. Vì sao phải tái tạo embeddings?

Embedding model biến văn bản thành một vector số. Vector là kết quả của một hàm biểu diễn phụ thuộc vào model và cấu hình:

\[
v = E_{m,r,p}(x)
\]

Trong đó:

- \(x\) là văn bản đầu vào.
- \(m\) là model hoặc model family.
- \(r\) là revision/version của model.
- \(p\) là cấu hình tiền xử lý, normalization và các tùy chọn embedding.
- \(v\) là vector đầu ra.

Nếu thay model, revision hoặc cấu hình làm thay đổi phép biểu diễn, vector mới có thể không còn tương thích với vector cũ. Việc giữ nguyên số chiều không bảo đảm hai không gian có cùng trục, phân bố hoặc ý nghĩa hình học.

### 1.1. Thay model nhưng giữ nguyên dimension

Giả sử model A và model B đều trả vector 1.536 chiều. Một document được embed bằng A tạo ra vector \(v_A\); query được embed bằng B tạo ra vector \(q_B\). Phép tính cosine giữa \(q_B\) và \(v_A\) vẫn chạy được về mặt số học, nhưng khoảng cách không còn có ý nghĩa như khi cả hai vector được tạo trong cùng không gian biểu diễn.

Đây là lỗi nguy hiểm vì hệ thống có thể trả kết quả, chỉ là thứ hạng kém hoặc khó giải thích. Không nên coi dimension bằng nhau là bằng chứng tương thích.

### 1.2. Thay dimension

Nếu model cũ tạo vector 1.536 chiều và model mới tạo vector 768 chiều, hai vector không thể được đưa vào cùng một cột khai báo vector(1536) hoặc so sánh trực tiếp. Schema, index và cấu hình PgVectorStore phải khớp với dimension mới.

### 1.3. Các thay đổi khác cũng có thể yêu cầu tái tạo

Ngoài model và dimension, cần đánh giá việc tái tạo embedding khi thay đổi:

- Phiên bản model hoặc provider có thay đổi trọng số/không gian vector.
- Tiền xử lý văn bản, chuẩn hóa Unicode hoặc cách loại bỏ boilerplate.
- Chunking, overlap, cấu trúc heading hoặc cách ghép nội dung.
- Tùy chọn dimensions của model có hỗ trợ xuất vector rút gọn.
- Quy tắc normalization nếu vector được lưu sau khi biến đổi.

Nếu chỉ đổi metadata như classification hoặc owner mà nội dung embedding không đổi, thường có thể cập nhật metadata mà không cần gọi lại model. Nếu chỉ đổi distance metric nhưng vector vẫn tương thích, có thể chỉ cần tạo lại index và benchmark; không tự động kết luận phải re-embed. Phải phân biệt thay đổi dữ liệu vector với thay đổi cách truy vấn vector.

## 2. Quản lý embedding generation như một phiên bản dữ liệu

Mỗi thế hệ embedding cần có một manifest ghi lại toàn bộ thông tin cần để tạo và truy vấn vector tương thích.

Ví dụ manifest:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| generation_id | embed-v2-2026-11 | Định danh một lần tạo embedding |
| provider | provider-a | Nhà cung cấp hoặc runtime model |
| model_id | embedding-model-b | Model cụ thể |
| model_revision | revision-2026-10 | Phiên bản model được pin |
| dimensions | 768 | Số chiều vector |
| distance_metric | cosine | Metric được dùng khi truy vấn |
| normalization | provider-default | Quy tắc chuẩn hóa vector |
| preprocessing_version | text-clean-v3 | Phiên bản tiền xử lý |
| chunking_version | chunk-v5 | Phiên bản tạo chunk |
| created_at | 2026-11-29T10:00:00Z | Thời điểm tạo thế hệ |
| status | BUILDING | Trạng thái migration |

Không nên chỉ lưu tên model trong application.yml rồi giả định rằng tên đó luôn trỏ tới cùng trọng số. Nếu provider cho phép model alias tự cập nhật, cần ghi revision hoặc deployment identifier mà provider cung cấp. Nếu không có revision bất biến, cần ghi thời điểm, endpoint/deployment và thông tin vận hành đủ để tái lập hoặc giải thích khác biệt.

### 2.1. Trạng thái của một generation

Một vòng đời đơn giản:

| Trạng thái | Ý nghĩa |
|---|---|
| PLANNED | Đã khai báo generation và phạm vi migration |
| BUILDING | Đang tạo schema/index và backfill |
| VALIDATING | Đã backfill, đang kiểm tra coverage và chất lượng |
| READY | Đạt tiêu chí, sẵn sàng nhận traffic |
| ACTIVE | Đang phục vụ truy vấn production |
| RETIRED | Không nhận truy vấn mới, còn giữ trong thời gian rollback |
| DELETING | Đang xóa dữ liệu và index cũ |
| DELETED | Đã hoàn tất xóa theo retention policy |
| FAILED | Migration dừng do lỗi cần xử lý |

Chỉ một generation nên được chọn làm active cho một nhóm corpus/tenant tại một thời điểm, trừ khi kiến trúc có chủ đích chạy nhiều thế hệ song song.

### 2.2. Không trộn vector khác generation

Mỗi document embedding cần gắn với generation đã tạo ra nó. Một query phải được embed bằng model tương ứng với generation đang truy vấn.

Quy tắc:

- Document vector của generation A chỉ được tìm bằng query vector tương thích với A.
- Document vector của generation B chỉ được tìm bằng query vector tương thích với B.
- Không trộn kết quả từ A và B bằng cách so sánh trực tiếp distance nếu chưa có chiến lược hiệu chỉnh/reranking được đánh giá riêng.
- Khi cần chạy shadow evaluation, tạo hai query embedding riêng và truy vấn từng generation độc lập.

## 3. Kiến trúc dữ liệu cho migration

Nên tách định danh tài liệu/chunk ổn định khỏi artifact embedding theo generation.

~~~mermaid
flowchart TD
    A[Document source] --> B[Stable document ID]
    B --> C[Chunking version]
    C --> D[Stable chunk ID / content hash]
    D --> E1[Embedding generation v1]
    D --> E2[Embedding generation v2]
    E1 --> F1[VectorStore v1]
    E2 --> F2[VectorStore v2]
    G[Active generation pointer] --> H[Query router]
    H --> I1[Query model v1]
    H --> I2[Query model v2]
    I1 --> F1
    I2 --> F2
~~~

Document ID và chunk ID ổn định giúp đối chiếu dữ liệu cũ/mới, retry idempotent và xóa đúng bản ghi. Embedding generation xác định model và schema nhận vector.

### 3.1. Bảng manifest generation

Ví dụ bảng quản lý generation:

~~~sql
CREATE TABLE embedding_generation (
    generation_id text PRIMARY KEY,
    provider text NOT NULL,
    model_id text NOT NULL,
    model_revision text,
    dimensions integer NOT NULL CHECK (dimensions > 0),
    distance_metric text NOT NULL,
    preprocessing_version text NOT NULL,
    chunking_version text NOT NULL,
    status text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
~~~

Bảng này là metadata vận hành của migration. Không lưu API key hoặc secret provider vào manifest.

### 3.2. Bảng vector riêng cho từng dimension/generation

Với PGvector, một thiết kế dễ kiểm soát là tạo bảng mới cho generation mới, đặc biệt khi dimension thay đổi:

~~~sql
CREATE TABLE vector_store_v1 (
    id uuid PRIMARY KEY,
    document_id uuid NOT NULL,
    chunk_id text NOT NULL,
    content text NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    embedding vector(1536) NOT NULL,
    content_hash text NOT NULL,
    generation_id text NOT NULL
);

CREATE TABLE vector_store_v2 (
    id uuid PRIMARY KEY,
    document_id uuid NOT NULL,
    chunk_id text NOT NULL,
    content text NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    embedding vector(768) NOT NULL,
    content_hash text NOT NULL,
    generation_id text NOT NULL
);
~~~

Các dimension trong ví dụ chỉ để minh họa. Phải thay bằng số chiều thật do model trả về và kiểm tra giới hạn kiểu dữ liệu/index của phiên bản pgvector đang triển khai.

Tạo index phù hợp cho từng bảng:

~~~sql
CREATE INDEX vector_store_v1_hnsw
ON vector_store_v1
USING hnsw (embedding vector_cosine_ops);

CREATE INDEX vector_store_v2_hnsw
ON vector_store_v2
USING hnsw (embedding vector_cosine_ops);
~~~

Chỉ tạo ANN index sau khi đã nạp đủ dữ liệu hoặc theo chiến lược migration đã benchmark. Tạo index trước có thể làm tăng chi phí ghi trong backfill; tạo sau có thể cần thời gian build và dung lượng tạm thời. Chọn cách phù hợp với kích thước corpus và cửa sổ triển khai.

### 3.3. Vì sao tách bảng thường an toàn hơn?

- Dimension được ràng buộc ở schema và dễ kiểm tra.
- Index chỉ chứa vector của một generation.
- Query router chọn đúng bảng và model.
- Có thể backfill, validate và rollback độc lập.
- Có thể giữ v1 phục vụ production trong khi xây v2.
- Không cần sửa cột embedding đang được traffic sử dụng.

Nếu hai generation có cùng dimension, có thể dùng chung một bảng với generation_id và partial index riêng. Tuy nhiên, phải bảo đảm mọi truy vấn luôn lọc đúng generation và planner chọn index phù hợp. Nếu dimension khác nhau, không thể dùng một cột vector(n) cố định cho cả hai generation; cần tách cột/bảng hoặc dùng một thiết kế lưu trữ khác đã được kiểm chứng.

## 4. Chọn chiến lược migration

### 4.1. Blue-green: tạo kho mới rồi chuyển traffic

Đây thường là chiến lược dễ kiểm soát nhất:

1. Giữ vector store v1 phục vụ production.
2. Tạo generation manifest v2 và bảng/index mới.
3. Backfill toàn bộ document/chunk đang có hiệu lực sang v2.
4. Đồng bộ các thay đổi phát sinh trong lúc backfill.
5. Kiểm tra coverage, dimension, retrieval quality và latency.
6. Chạy shadow query hoặc canary traffic trên v2.
7. Chuyển active generation pointer sang v2.
8. Giữ v1 trong thời gian rollback.
9. Sau khi hết thời hạn rollback, retire và xóa v1 theo retention policy.

Ưu điểm là không làm gián đoạn đường truy vấn hiện tại và có thể quay lại nhanh. Nhược điểm là cần dung lượng cho hai bộ vector/index, chi phí embedding tăng trong thời gian dual-write và phải quản lý đồng bộ dữ liệu.

### 4.2. In-place rebuild

In-place rebuild xóa hoặc thay thế vector cũ trong cùng vùng lưu trữ. Cách này có thể tiết kiệm dung lượng nhưng rủi ro cao:

- Không có bản cũ để rollback nhanh.
- Query có thể gặp khoảng trống khi dữ liệu đang bị xóa và tạo lại.
- Thay dimension có thể yêu cầu thay đổi schema và index.
- Một lỗi giữa chừng có thể để corpus ở trạng thái nửa cũ nửa mới.

Chỉ cân nhắc khi corpus nhỏ, có maintenance window, có backup/restore đã thử nghiệm và có thể dừng truy vấn hoặc chuyển sang fallback an toàn. Không nên dùng in-place rebuild làm mặc định cho hệ thống đang phục vụ production.

### 4.3. Chuyển đổi theo tenant hoặc partition

Với corpus lớn, có thể chuyển từng tenant hoặc partition:

- Mỗi nhóm có generation active riêng trong giai đoạn migration.
- Backfill và validation được thực hiện theo nhóm.
- Query router đọc generation từ tenant context.
- Chỉ chuyển nhóm đã đạt tiêu chí.

Chiến lược này giảm peak resource nhưng tăng độ phức tạp vì hệ thống có thể phục vụ nhiều generation đồng thời. Cần bảo đảm query model, vector store và metadata filter được chọn cùng một generation cho từng request.

## 5. Lập kế hoạch trước khi backfill

Trước khi gọi embedding model cho hàng triệu chunk, cần biết chính xác phạm vi và chi phí.

### 5.1. Inventory corpus

Thu thập số liệu:

- Số document còn hiệu lực.
- Số chunk sau khi áp dụng chunking version mục tiêu.
- Tổng token hoặc ký tự cần embed.
- Kích thước vector mới và index dự kiến.
- Tỷ lệ document lỗi hoặc không thể parse.
- Số document bị xóa/thu hồi trong thời gian migration.
- Tần suất cập nhật nội dung.

Phân biệt document count và chunk count. Embedding thường được tạo trên từng chunk, nên số request và chi phí có thể tỷ lệ với số chunk chứ không phải số file nguồn.

### 5.2. Ước lượng chi phí

Nếu có \(N\) chunk, chi phí trung bình cho mỗi chunk là \(c\), thì chi phí embedding cơ bản:

\[
C_{embedding} \approx N \times c
\]

Nếu provider tính theo token, dùng tổng token đầu vào và bảng giá của model. Cộng thêm:

- Chi phí lưu vector mới và metadata.
- Dung lượng index HNSW/IVFFlat.
- Network egress và thời gian xử lý.
- Retry, chunk lỗi và reprocessing.
- Tài nguyên CPU/RAM/IO để ghi dữ liệu và build index.
- Chi phí dual-write trong thời gian chuyển đổi.

Không dùng số lượng document làm đại diện cho token cost nếu độ dài tài liệu chênh lệch lớn.

### 5.3. Ước lượng thời gian

Nếu pipeline xử lý trung bình \(r\) chunk mỗi giây:

\[
T_{backfill} \approx \frac{N}{r}
\]

Đây là ước lượng ban đầu. Throughput thực tế bị giới hạn bởi rate limit của provider, batch size, concurrency, thời gian embedding, tốc độ ghi database và retry.

Chạy thử một mẫu đại diện để đo throughput, token usage, latency và lỗi trước khi đặt thời gian hoàn thành.

## 6. Quy trình backfill có checkpoint

Backfill phải có thể tiếp tục sau khi process bị restart mà không tạo dữ liệu trùng hoặc bỏ sót.

### 6.1. Tạo snapshot và phạm vi công việc

Chọn một thời điểm hoặc một snapshot dữ liệu để làm mốc. Mỗi chunk cần có:

- document_id ổn định.
- chunk_id ổn định trong cùng chunking version.
- content_hash của nội dung được embed.
- source_updated_at hoặc version nguồn.
- generation_id mục tiêu.
- trạng thái xử lý.

Nếu thay chunking version, chunk_id có thể thay đổi. Khi đó cần ánh xạ document/version nguồn sang tập chunk mới, không giả định chunk cũ và mới có cùng ID.

### 6.2. Idempotency key

Một key có thể được tạo từ:

\[
K_{job}=hash(documentId, chunkId, contentHash, generationId)
\]

Nếu cùng một chunk của cùng generation được xử lý lại, pipeline nhận ra artifact đã tồn tại và không cần tạo bản ghi mới. Nếu content_hash thay đổi, artifact cũ được đánh dấu stale hoặc thay thế theo policy.

### 6.3. Bảng checkpoint

Ví dụ bảng theo dõi job:

~~~sql
CREATE TABLE embedding_backfill_job (
    job_id uuid PRIMARY KEY,
    generation_id text NOT NULL,
    document_id uuid NOT NULL,
    chunk_id text NOT NULL,
    content_hash text NOT NULL,
    status text NOT NULL,
    attempt_count integer NOT NULL DEFAULT 0,
    last_error_code text,
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (generation_id, document_id, chunk_id, content_hash)
);
~~~

Không lưu raw text hoặc secret trong last_error_code. Có thể lưu mã lỗi, provider request ID đã được làm sạch và thông tin retry.

### 6.4. Xử lý theo batch

Luồng backfill:

1. Đọc một batch document/chunk theo cursor ổn định.
2. Kiểm tra document còn hiệu lực và quyền xử lý.
3. Tính content_hash và kiểm tra artifact đã có chưa.
4. Gọi EmbeddingModel của generation đích.
5. Kiểm tra vector không rỗng, số chiều đúng và giá trị hữu hạn.
6. Upsert vector cùng metadata vào vector store đích.
7. Đánh dấu job thành công và lưu checkpoint.
8. Tiếp tục batch tiếp theo.

Không nên dùng offset pagination trên một corpus đang thay đổi vì bản ghi mới/xóa có thể làm dịch chuyển vị trí và gây bỏ sót. Ưu tiên keyset pagination theo ID ổn định, snapshot hoặc danh sách work item đã materialize.

### 6.5. Retry và dead-letter

Lỗi tạm thời:

- HTTP 429/rate limit.
- Timeout.
- Provider 5xx.
- Database connection reset.

Có thể retry với exponential backoff và jitter, giới hạn số lần thử. Lỗi dữ liệu:

- File hỏng.
- Text rỗng sau preprocessing.
- Vector dimension không đúng.
- Document bị thu hồi quyền hoặc bị xóa.

Cần phân loại để bỏ qua có kiểm soát, quarantine hoặc yêu cầu xử lý thủ công. Không retry vô hạn và không để một document lỗi chặn toàn bộ backfill.

## 7. Ví dụ upsert idempotent vào PGvector

Giả sử bảng đích dùng chunk_id làm định danh ổn định trong generation:

~~~sql
CREATE UNIQUE INDEX vector_store_v2_chunk_uq
ON vector_store_v2 (document_id, chunk_id);
~~~

Khi ghi lại một chunk đã có, upsert thay vector và nội dung theo content hash:

~~~sql
INSERT INTO vector_store_v2 (
    id,
    document_id,
    chunk_id,
    content,
    metadata,
    embedding,
    content_hash,
    generation_id
)
VALUES (
    :id,
    :document_id,
    :chunk_id,
    :content,
    CAST(:metadata AS jsonb),
    CAST(:embedding AS vector),
    :content_hash,
    :generation_id
)
ON CONFLICT (document_id, chunk_id)
DO UPDATE SET
    content = EXCLUDED.content,
    metadata = EXCLUDED.metadata,
    embedding = EXCLUDED.embedding,
    content_hash = EXCLUDED.content_hash,
    generation_id = EXCLUDED.generation_id
WHERE vector_store_v2.content_hash
      IS DISTINCT FROM EXCLUDED.content_hash
   OR vector_store_v2.content
      IS DISTINCT FROM EXCLUDED.content
   OR vector_store_v2.metadata
      IS DISTINCT FROM EXCLUDED.metadata;
~~~

Đoạn SQL là mẫu cho bảng tùy chỉnh; cần điều chỉnh kiểu ID, tên cột và cách bind vector theo JDBC driver/pgvector adapter đang dùng. Nếu mỗi generation có bảng riêng, generation_id vẫn hữu ích để audit nhưng không nhất thiết cần trong từng row.

Không dùng document_id đơn lẻ làm khóa nếu một document có nhiều chunk. Nếu chunk_id không ổn định qua các lần chunking, cần lưu chunking_version hoặc một mapping rõ ràng.

## 8. Đồng bộ thay đổi phát sinh trong lúc backfill

Trong khi backfill chạy, người dùng vẫn có thể tạo, sửa hoặc xóa document. Nếu chỉ quét snapshot một lần, vector store v2 có thể thiếu các thay đổi mới hoặc giữ nội dung đã bị xóa.

Có ba chiến lược phổ biến:

### 8.1. Tạm dừng ghi

Tạm dừng ingestion trong maintenance window, hoàn tất backfill, xác minh và chuyển generation. Cách này đơn giản nhưng có thể không phù hợp với hệ thống cần cập nhật liên tục.

### 8.2. Dual-write

Trong thời gian migration, mỗi thay đổi mới được ghi vào cả generation cũ và mới:

~~~mermaid
flowchart TD
    A[Document create/update] --> B[Preprocess và chunk]
    B --> C1[Embedding model v1]
    B --> C2[Embedding model v2]
    C1 --> D1[VectorStore v1]
    C2 --> D2[VectorStore v2]
~~~

Dual-write giúp hai generation theo kịp dữ liệu mới. Tuy nhiên, lời gọi model và hai lần ghi không nằm trong cùng một transaction phân tán. Có thể xảy ra trường hợp v1 thành công nhưng v2 thất bại. Cần outbox/retry hoặc trạng thái đồng bộ để sửa lệch.

### 8.3. Outbox hoặc CDC

Một phương án bền vững là ghi sự kiện thay đổi document vào outbox trong cùng transaction với dữ liệu nguồn. Worker đọc sự kiện và cập nhật từng generation:

- Document created/updated: tạo hoặc cập nhật chunk và embedding.
- Document deleted: xóa artifact ở mọi generation còn tồn tại.
- Permission changed: cập nhật metadata/filter hoặc loại bỏ bản ghi theo policy.

CDC có thể phát hiện thay đổi từ database nguồn, nhưng cần xử lý thứ tự sự kiện, duplicate, replay và tombstone. Không giả định event chỉ đến một lần hoặc luôn đúng thứ tự.

### 8.4. Bắt kịp phần chênh lệch

Sau khi backfill snapshot hoàn tất:

1. Đọc event/outbox từ watermark đã ghi lúc bắt đầu.
2. Áp dụng lần lượt các thay đổi vào v2.
3. Chạy thêm một lượt reconciliation để tìm document thiếu hoặc stale.
4. Xác nhận backlog đã về 0 hoặc nằm trong ngưỡng chấp nhận.
5. Chốt một watermark cutover và kiểm tra không còn thay đổi trước mốc bị bỏ sót.

## 9. Kiểm tra dimension và tính hợp lệ của vector

Không chỉ dựa vào cấu hình. Hãy kiểm tra vector thực tế trả về từ model.

Các điều kiện cơ bản:

- Vector không null và không rỗng.
- Số phần tử bằng dimensions trong manifest và schema.
- Mọi phần tử là số hữu hạn, không NaN hoặc Infinity.
- Vector không bị cắt bớt hoặc nối thêm do lỗi serialization.
- Normalization đúng với contract của model và metric.

Ví dụ kiểm tra dimension trong Java:

~~~java
public void validateEmbedding(float[] vector, int expectedDimensions) {
    if (vector == null || vector.length != expectedDimensions) {
        throw new IllegalArgumentException("Unexpected embedding dimensions");
    }

    for (float value : vector) {
        if (!Float.isFinite(value)) {
            throw new IllegalArgumentException("Embedding contains non-finite value");
        }
    }
}
~~~

Nếu model có tùy chọn output dimension, cần cấu hình đồng nhất giữa ingestion và query. Không chỉ đặt vector(768) ở database mà quên cấu hình model trả 768 chiều.

## 10. Tích hợp với Spring AI

Spring AI tách model tạo embedding khỏi VectorStore. Khi đổi generation, cần chọn đồng bộ hai thành phần:

- EmbeddingModel tương ứng generation.
- VectorStore/table tương ứng generation.

### 10.1. Khai báo hai generation trong giai đoạn migration

Ví dụ cấu hình khái niệm:

~~~yaml
app:
  embeddings:
    generations:
      v1:
        model: embedding-model-a
        dimensions: 1536
        vector-table: vector_store_v1
      v2:
        model: embedding-model-b
        dimensions: 768
        vector-table: vector_store_v2
    active-generation: v1
~~~

Đây là cấu hình do ứng dụng quản lý để minh họa mapping generation. Tên property cụ thể của EmbeddingModel provider và PgVectorStore phụ thuộc Spring AI starter/version đang dùng. Không coi các key app.embeddings trên là property built-in của Spring AI.

### 10.2. Cấu hình PgVectorStore cho bảng đích

Khi khởi tạo PgVectorStore v2, cần cấu hình:

- JDBC datasource trỏ đúng database.
- Tên schema và vector table mới.
- Dimensions đúng model v2.
- Distance type khớp metric.
- Index type theo thiết kế đã benchmark.
- Schema initialization được bật có chủ đích hoặc quản lý bằng migration.

Trong production, nên tạo extension, table, constraint và index bằng migration/DBA role; runtime application chỉ có quyền DML cần thiết. Nếu dùng Spring Boot properties hoặc builder API, hãy kiểm tra đúng tài liệu của release đang pin vì tên option có thể thay đổi giữa các phiên bản.

### 10.3. Query router chọn model và store cùng generation

Ví dụ Java mô tả cách chọn generation:

~~~java
public record EmbeddingGeneration(
        String id,
        VectorStore vectorStore,
        int dimensions
) {}

public class GenerationAwareSearchService {

    private final GenerationRegistry registry;

    public GenerationAwareSearchService(GenerationRegistry registry) {
        this.registry = registry;
    }

    public List<Document> search(String query) {
        EmbeddingGeneration generation = registry.activeGeneration();

        // VectorStore bean này đã được tạo với EmbeddingModel cùng generation.
        return generation.vectorStore().similaritySearch(
                SearchRequest.builder()
                        .query(query)
                        .topK(10)
                        .build()
        );
    }
}
~~~

Ví dụ dùng VectorStore abstraction để minh họa việc chọn store. Trong thực tế, VectorStore có thể tự gọi EmbeddingModel đã được inject khi xử lý query. Vì vậy, registry phải tạo PgVectorStore với đúng EmbeddingModel của generation đó; không chỉ chọn bảng mà bỏ qua model.

Đọc active-generation một lần cho mỗi request để tránh tình trạng query model được chọn theo v1 nhưng store bị đổi sang v2 giữa chừng.

## 11. Xác minh coverage sau backfill

Không cutover chỉ vì job báo hoàn thành. Cần kiểm tra tính đầy đủ và tính nhất quán.

### 11.1. Coverage

Đối chiếu:

- Tổng số chunk hợp lệ trong snapshot.
- Số chunk có embedding v2.
- Số chunk bị quarantine hoặc lỗi có lý do.
- Số chunk bị xóa/thu hồi trong lúc migration.
- Số chunk mới phát sinh sau snapshot đã được catch-up.

Một tỷ lệ coverage:

\[
Coverage = \frac{\text{Chunk hợp lệ có embedding v2}}{\text{Tổng chunk hợp lệ cần embed}}
\]

Coverage cần đạt tiêu chí đã đặt trước. Với tài liệu bắt buộc, không nên che giấu lỗi bằng cách chỉ báo tỷ lệ tổng thể; phải liệt kê các document còn thiếu theo trạng thái an toàn.

### 11.2. Kiểm tra dữ liệu stale

So sánh content_hash của nguồn/chunk với content_hash đã embed. Nếu khác nhau, artifact v2 có thể đã cũ do document được sửa trong lúc backfill.

Kiểm tra:

- Không có chunk đã xóa nhưng còn trong v2.
- Không có chunk mới mà v2 chưa có.
- Không có hai artifact active cho cùng chunk/generation nếu thiết kế yêu cầu duy nhất.
- Metadata tenant, classification và ACL được đồng bộ.
- Mọi artifact đều gắn đúng generation.

### 11.3. Kiểm tra dimension trong database

Với bảng vector(768), có thể kiểm tra số vector và dimension khai báo qua schema/catalog phù hợp với phiên bản PostgreSQL/pgvector. Ngoài catalog, nên có kiểm tra runtime trên mẫu vector đọc ra và xác minh insert không bị lỗi dimension.

Không chuyển mọi lỗi insert thành retry vô hạn. Dimension mismatch là lỗi cấu hình hoặc dữ liệu cần dừng batch và cảnh báo.

## 12. Đánh giá chất lượng retrieval của generation mới

Coverage đầy đủ không có nghĩa chất lượng tìm kiếm tốt. Model mới có thể thay đổi cách xếp hạng, độ phân bố vector và hiệu quả trên từng loại query.

### 12.1. Dùng tập query đánh giá cố định

Tạo tập truy vấn đại diện, có nhãn tài liệu liên quan:

- Query phổ biến và query dài.
- Query tiếng Việt có dấu/không dấu, từ đồng nghĩa và cách diễn đạt khác nhau.
- Query chứa thuật ngữ kỹ thuật, mã lỗi và tên sản phẩm.
- Query có metadata filter/tenant.
- Query không có kết quả phù hợp.
- Query cho từng nhóm dữ liệu hoặc domain.

### 12.2. Metric đánh giá

| Metric | Mục đích |
|---|---|
| Recall@K | Tỷ lệ tài liệu liên quan được tìm thấy trong top K |
| Precision@K | Tỷ lệ kết quả top K thực sự liên quan |
| MRR | Đánh giá vị trí kết quả liên quan đầu tiên |
| nDCG@K | Đánh giá thứ hạng khi relevance có nhiều mức |
| Empty-result rate | Tỷ lệ truy vấn không trả kết quả |
| Latency p50/p95/p99 | Độ trễ retrieval |
| Cost per query | Chi phí embedding query và tìm kiếm |

So sánh v1 và v2 trên cùng query set, filter, corpus snapshot và tiêu chí relevance. Không so sánh chỉ bằng vài query thủ công.

### 12.3. Shadow query

Trong shadow mode:

- Query production được xử lý theo luồng active v1 như bình thường.
- Một bản query đã được phép sử dụng được embed bằng model v2.
- Search v2 chạy độc lập, không ảnh hưởng response người dùng.
- Chỉ lưu ID, rank, latency và metric đã được làm sạch.
- Không log raw query hoặc dữ liệu nhạy cảm nếu policy không cho phép.

Shadow traffic giúp quan sát khác biệt trong workload thật. Cần giới hạn tỷ lệ để không làm tăng chi phí provider hoặc tải database quá mức.

## 13. Cutover an toàn

Chỉ cutover khi:

- Backfill đạt coverage mục tiêu.
- Delta/outbox backlog đã được xử lý.
- Không còn lỗi dimension hoặc generation mismatch.
- Filter, tenant isolation và ACL được kiểm tra.
- Retrieval quality đạt ngưỡng.
- Latency và throughput nằm trong ngân sách.
- Có rollback plan và người chịu trách nhiệm.

### 13.1. Active generation pointer

Có thể lưu generation đang hoạt động trong bảng cấu hình:

~~~sql
CREATE TABLE active_embedding_generation (
    corpus_name text PRIMARY KEY,
    generation_id text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
~~~

Khi chuyển đổi, cập nhật pointer trong một transaction:

~~~sql
BEGIN;

UPDATE active_embedding_generation
SET generation_id = 'embed-v2-2026-11',
    updated_at = now()
WHERE corpus_name = 'knowledge';

COMMIT;
~~~

Ứng dụng nên cache pointer với cơ chế invalidation/version rõ ràng. Mỗi request phải dùng một generation nhất quán từ lúc tạo query embedding đến lúc đọc kết quả.

### 13.2. Canary trước khi chuyển toàn bộ

Có thể chuyển một tỷ lệ nhỏ traffic hoặc một nhóm tenant được chọn:

1. Chuyển canary group sang v2.
2. Theo dõi lỗi, latency, empty-result rate và phản hồi chất lượng.
3. Mở rộng theo các đợt có kiểm soát.
4. Dừng rollout nếu metric vượt ngưỡng rollback.
5. Chỉ chuyển toàn bộ sau khi canary ổn định.

Không trả kết quả trộn v1/v2 trong cùng một danh sách chỉ bằng cách so sánh raw distance. Nếu cần hybrid ranking giữa hai generation, phải có lớp reranker/score calibration và đánh giá riêng.

## 14. Rollback và thời gian giữ generation cũ

Không xóa v1 ngay sau khi pointer chuyển sang v2.

Trong rollback window:

- Giữ bảng và index v1.
- Giữ model/deployment v1 còn khả dụng.
- Tiếp tục đồng bộ cập nhật hoặc có thể replay event để v1 bắt kịp.
- Giữ cấu hình và manifest v1.
- Theo dõi sự cố và ngưỡng quay lại.

Nếu v2 có lỗi nghiêm trọng, rollback cần chuyển đồng thời:

1. Active generation pointer về v1.
2. Query EmbeddingModel về model v1.
3. VectorStore về bảng v1.
4. Các filter/schema mapping về phiên bản tương thích.

Chỉ đổi bảng mà không đổi query model có thể tái tạo lỗi không tương thích ban đầu.

Rollback chỉ đáng tin cậy nếu v1 vẫn nhận được các thay đổi document mới hoặc có khả năng replay đầy đủ. Nếu ngừng dual-write trước cutover, phải có bước catch-up trước khi quay lại.

## 15. Retire và xóa generation cũ

Sau thời gian rollback và khi owner nghiệp vụ chấp thuận:

1. Đánh dấu v1 RETIRED, không nhận query mới.
2. Xác nhận không còn consumer hoặc job đọc v1.
3. Kiểm tra retention, legal hold và yêu cầu xóa dữ liệu.
4. Xóa vector, index và metadata của v1 theo policy.
5. Xử lý backup, replica, snapshot và bản sao theo quy trình lưu trữ.
6. Xóa hoặc vô hiệu hóa model/deployment v1 nếu không còn cần.
7. Giữ manifest/audit record tối thiểu để giải thích migration, không giữ secret.
8. Đánh dấu generation DELETED khi đã hoàn tất.

Nếu document bị xóa theo yêu cầu privacy trong lúc có nhiều generation, phải áp dụng tombstone/xóa tới tất cả generation còn tồn tại, kể cả generation đang backfill. Không để backfill tạo lại vector cho document đã bị xóa.

## 16. Bảo vệ dữ liệu và quyền truy cập trong migration

Migration thường tạo thêm bản sao nội dung và vector. Vì vậy:

- Chỉ worker migration có quyền đọc nguồn và ghi vector store đích.
- Dùng credential riêng, scope tối thiểu và rotation.
- Không ghi raw document hoặc query vào log của backfill.
- Áp dụng redaction/classification trước khi gửi embedding provider.
- Đồng bộ tenant, classification và ACL sang v2.
- Kiểm thử quyền truy cập trên cả v1 và v2 trước cutover.
- Bảo vệ file export, checkpoint và dead-letter queue.
- Xóa artifact tạm sau khi migration kết thúc.

Nếu model mới chạy ở provider hoặc region khác, cần đánh giá lại data residency, retention và điều khoản xử lý dữ liệu trước khi backfill.

## 17. Vận hành job tái tạo embeddings

### 17.1. Giới hạn concurrency và rate

Không tăng concurrency đến mức tối đa ngay từ đầu. Cần dựa trên:

- Rate limit provider.
- Token throughput và request limit.
- Connection pool và write capacity của PostgreSQL.
- CPU/RAM cho xử lý chunk và index maintenance.
- Latency của provider và database.

Sử dụng bounded queue, backpressure và batch size có cấu hình. Nếu provider trả 429, giảm tốc độ và retry theo backoff thay vì tiếp tục tăng tải.

### 17.2. Theo dõi tiến độ

Các metric vận hành hữu ích:

| Metric | Ý nghĩa |
|---|---|
| backfill_total_chunks | Tổng chunk dự kiến |
| backfill_completed_chunks | Chunk đã ghi thành công |
| backfill_failed_chunks | Chunk lỗi cuối cùng |
| backfill_retried_chunks | Chunk phải retry |
| backfill_rate | Chunk/giây |
| backfill_lag | Độ trễ so với event mới nhất |
| embedding_provider_429 | Số lần rate limit |
| embedding_latency | Độ trễ gọi model |
| vector_write_latency | Độ trễ ghi database |
| dimension_mismatch_count | Số vector sai dimension |
| stale_embedding_count | Artifact không khớp content hash |

Metric và log chỉ nên chứa ID nội bộ đã được làm sạch, mã lỗi và số liệu tổng hợp. Không gắn raw text, email hoặc secret làm label vì dễ rò rỉ và tạo cardinality lớn.

### 17.3. Dừng và tiếp tục job

Job cần hỗ trợ:

- Pause/resume.
- Checkpoint bền vững.
- Retry theo nhóm lỗi.
- Quarantine document không thể xử lý.
- Tăng/giảm concurrency mà không làm mất tiến độ.
- Reconcile kết quả sau khi restart.

Khi resume, đọc checkpoint và kiểm tra idempotency key. Không giả định rằng một batch chưa nhận được response là chưa được ghi; provider hoặc database có thể đã hoàn thành trước khi client timeout.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra dimension bằng nhau | Trộn không gian vector của hai model khác nhau | Quản lý generation/model revision và tạo lại vector |
| Đổi query model trước khi backfill xong | Query mới tìm trong document vector cũ | Dùng query router gắn model với store cùng generation |
| Thay dimension trên bảng đang phục vụ | DDL/index có thể gián đoạn hoặc không tương thích | Tạo bảng/schema mới rồi cutover |
| Backfill không có checkpoint | Restart gây bỏ sót hoặc xử lý lặp không kiểm soát | Dùng job table và idempotency key |
| Chỉ quét snapshot một lần | Bỏ sót document mới hoặc giữ dữ liệu đã xóa | Dual-write, outbox/CDC và reconciliation |
| Retry vô hạn lỗi dữ liệu | Job không hoàn tất và tốn chi phí | Phân loại lỗi, giới hạn retry, dead-letter |
| Không kiểm tra content hash | Vector v2 có thể đại diện nội dung cũ | So sánh hash và source version |
| Cutover khi chưa đo retrieval | Chất lượng tìm kiếm giảm sau đổi model | Dùng query set, shadow và canary |
| Xóa v1 ngay sau cutover | Không thể rollback nhanh | Giữ rollback window và đồng bộ dữ liệu |
| Rollback chỉ đổi bảng | Query model vẫn không tương thích | Chuyển cả model, store và filter mapping |
| Xóa generation cũ nhưng quên backup/cache | Dữ liệu còn tồn tại ở bản sao khác | Thực hiện deletion theo toàn bộ retention lifecycle |
| Backfill dùng credential production chung | Khó giới hạn quyền và điều tra | Tách credential migration với scope tối thiểu |

## 19. Quy trình migration mẫu từ v1 sang v2

1. **Chốt contract v2:** model, revision, dimensions, metric, normalization, preprocessing và chunking version.
2. **Lập manifest:** tạo generation v2 ở trạng thái PLANNED.
3. **Inventory:** thống kê document, chunk, token, dữ liệu lỗi và chi phí.
4. **Tạo storage:** tạo vector_store_v2, constraint, metadata index và vector index theo dimension mới.
5. **Kiểm tra mẫu:** embed một tập nhỏ, xác nhận dimension và query kết quả.
6. **Bật đồng bộ thay đổi:** dual-write hoặc outbox/CDC trước khi bắt đầu snapshot backfill.
7. **Backfill:** chạy batch có checkpoint, idempotency, retry và dead-letter.
8. **Catch-up:** replay event sau watermark và reconcile document mới/sửa/xóa.
9. **Validate:** coverage, hash, dimension, metadata, ACL và lỗi còn lại.
10. **Đánh giá:** Recall@K, Precision@K, MRR/nDCG, latency, cost và shadow query.
11. **Canary:** chuyển nhóm nhỏ sang model/store v2.
12. **Cutover:** cập nhật active generation pointer và chuyển query model/store cùng lúc.
13. **Rollback window:** giữ v1, tiếp tục đồng bộ và theo dõi metric.
14. **Retire:** xóa v1 sau khi hết thời hạn và hoàn tất retention/deletion.

## 20. Checklist trước khi cutover

- [ ] Manifest generation mới ghi rõ provider, model, revision, dimension và preprocessing.
- [ ] Query model và document model tương thích cùng generation.
- [ ] Vector table/schema mới có dimension đúng.
- [ ] Index được tạo theo metric và dimension được hỗ trợ.
- [ ] Stable document/chunk ID và content hash có thể đối chiếu.
- [ ] Backfill có checkpoint, idempotency và retry giới hạn.
- [ ] Thay đổi mới được dual-write hoặc replay qua outbox/CDC.
- [ ] Document xóa/thu hồi quyền không bị tái tạo trong backfill.
- [ ] Coverage và stale artifact đạt ngưỡng đã đặt.
- [ ] Không có dimension mismatch hoặc vector không hữu hạn.
- [ ] Metadata, tenant và ACL được đồng bộ.
- [ ] Retrieval quality được đánh giá trên query set cố định.
- [ ] Shadow/canary không làm rò rỉ query hoặc dữ liệu nhạy cảm.
- [ ] Latency, throughput, provider cost và database load nằm trong ngân sách.
- [ ] Rollback đã được thử và model/store cũ còn khả dụng.
- [ ] Có thời hạn retire và kế hoạch xóa generation cũ.

## 21. Ghi nhớ

- Embedding thuộc về một model, revision, dimension và preprocessing contract cụ thể.
- Cùng dimension không có nghĩa hai model tạo ra vector tương thích.
- Khi đổi model hoặc dimension, tạo generation mới và tái tạo embedding cho toàn bộ chunk còn hiệu lực.
- Tách bảng theo generation giúp quản lý dimension, index, cutover và rollback rõ ràng.
- Backfill phải có snapshot, checkpoint, idempotency, retry giới hạn và reconciliation.
- Dual-write hoặc outbox/CDC giúp không bỏ sót thay đổi phát sinh trong lúc migration.
- Query embedding và VectorStore phải được chọn cùng generation trong một request.
- Coverage đầy đủ cần đi cùng kiểm tra content hash, dimension, ACL và retrieval quality.
- Giữ generation cũ trong rollback window; chỉ xóa sau khi hoàn tất retention và deletion policy.

Tái tạo embeddings là một migration dữ liệu có kiểm soát, không chỉ là thay tên model trong cấu hình. Khi quản lý generation rõ ràng, tạo kho mới, backfill có thể tiếp tục, xác minh chất lượng và chuyển query model cùng vector store theo một điểm cutover, hệ thống Spring AI có thể đổi không gian embedding mà vẫn giữ tính nhất quán và khả năng rollback.
