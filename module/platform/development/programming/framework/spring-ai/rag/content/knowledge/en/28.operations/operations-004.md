# Thay embedding, splitter hoặc metadata schema theo phiên bản

Một hệ thống RAG không đứng yên sau lần ingestion đầu tiên. Nhóm phát triển có thể cần thay embedding model để cải thiện khả năng tìm kiếm, đổi splitter để giữ ngữ cảnh tốt hơn hoặc thay metadata schema để hỗ trợ tenant filter, ACL và phiên bản tài liệu. Những thay đổi này tác động trực tiếp đến dữ liệu đã lưu trong vector store. Nếu cập nhật không đồng bộ, truy vấn có thể dùng embedding không tương thích, tài liệu bị chia chunk theo nhiều quy tắc hoặc filter đọc metadata theo schema mới trong khi index vẫn chứa schema cũ.

Vận hành an toàn cần coi mỗi cấu hình index là một phiên bản có thể nhận diện và tái tạo. Index mới được xây dựng song song từ nguồn dữ liệu chuẩn, kiểm tra đầy đủ, chạy shadow và canary trước khi chuyển traffic. Cấu hình embedding, splitter, metadata schema, vector store và query path phải được chuyển cùng nhau. Index cũ được giữ đủ lâu để rollback và chỉ xóa sau khi hết thời hạn lưu giữ.

Trong Spring AI, VectorStore, EmbeddingModel, Document và các thành phần retrieval cung cấp nền tảng cho pipeline. Spring AI không tự thực hiện toàn bộ quy trình blue-green migration cho index đang phục vụ production; ứng dụng cần quản lý manifest, backfill, đồng bộ thay đổi, routing, validation và rollback. Bài học này trình bày cách tổ chức quy trình đó khi thay embedding model, splitter hoặc metadata schema.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao embedding, splitter và metadata schema cần được version hóa.
- Xác định các thành phần phải tương thích trong một index generation.
- Thiết kế manifest mô tả cấu hình index và corpus.
- Xây dựng index mới song song mà không làm gián đoạn truy vấn hiện tại.
- Backfill dữ liệu và đồng bộ các thay đổi phát sinh trong lúc rebuild.
- Kiểm tra tính đầy đủ, tính nhất quán, chất lượng retrieval và hiệu năng trước cutover.
- Dùng shadow read và canary để giảm rủi ro chuyển traffic.
- Thiết kế rollback có thể thực hiện được, kể cả khi dữ liệu tiếp tục thay đổi.
- Quản lý riêng migration embedding, splitter và metadata schema.
- Tổ chức state machine, quan sát và kiểm thử migration trong ứng dụng Spring AI.

## Vì sao cần version hóa index?

Vector store lưu vector và metadata được tạo theo một cấu hình cụ thể. Khi cấu hình thay đổi, dữ liệu cũ có thể không còn phù hợp với cách truy vấn mới.

Ví dụ:

- Embedding model cũ tạo vector 768 chiều; model mới tạo vector 1.024 chiều.
- Hai embedding model cùng tạo vector 1.024 chiều nhưng học hai không gian ngữ nghĩa khác nhau.
- Splitter cũ tạo chunk theo 500 token; splitter mới tạo chunk theo heading và giới hạn 800 token.
- Metadata cũ lưu visibility dưới dạng chuỗi; schema mới dùng enum hoặc các field ACL riêng.
- Filter mới yêu cầu tenantId và policyVersion nhưng index cũ không có hai trường này.

Nếu ghi đè dữ liệu cũ từng phần, index có thể chứa vector và metadata từ nhiều thế hệ. Một request có thể embed query bằng model mới nhưng tìm trong vector cũ; một filter mới có thể coi metadata thiếu là không giới hạn; một source update có thể xóa chunk mới nhưng để lại chunk cũ.

### Invariant của một index generation

Mỗi generation phải có một cấu hình nhất quán:

1. Embedding model dùng cho document phải tương thích với embedding model dùng cho query.
2. Dimension, normalization và distance metric phải phù hợp với vector đã lưu và backend index.
3. Splitter và quy tắc tạo chunk ID phải được xác định rõ.
4. Metadata schema và filter semantics phải tương thích với dữ liệu đã index.
5. Query transformer, retriever, reranker và citation mapping phải hiểu cùng phiên bản metadata.
6. Mỗi Document/chunk phải truy ngược được về source record và generation.
7. Routing phải chọn đúng bộ cấu hình cho cùng một request.

Không được ghép một phần cấu hình của generation mới với phần còn lại của generation cũ chỉ vì chúng cùng có thể khởi tạo thành bean.

## Kiến trúc versioned index

Thay vì sửa index đang phục vụ trực tiếp, tạo một generation mới có tên hoặc ID riêng. Ví dụ:

| Thành phần | Generation hiện tại | Generation mới |
| --- | --- | --- |
| Index ID | rag-v12 | rag-v13 |
| Embedding | embed-v2 | embed-v3 |
| Splitter | split-v4 | split-v4 |
| Metadata schema | meta-v3 | meta-v3 |
| Corpus snapshot | corpus-2026-10 | corpus-2026-11 |
| Trạng thái | ACTIVE | BUILDING |

Khi generation mới vượt qua validation, trạng thái có thể lần lượt chuyển BUILDING, VALIDATING, SHADOW, CANARY, ACTIVE. Generation cũ chuyển sang ROLLBACK_READY hoặc RETIRED tùy chính sách.

~~~mermaid
flowchart TD
    S["Source of truth + change log"] --> B1["Backfill generation v12"]
    S --> B2["Backfill generation v13"]
    B1 --> I1["Index v12: ACTIVE"]
    B2 --> I2["Index v13: BUILDING"]
    I2 --> V["Validate counts, schema, vectors, retrieval"]
    V --> H["Shadow read"]
    H --> C["Canary traffic"]
    C --> D{"Quality and SLO pass?"}
    D -->|Yes| A["Atomic route switch: v13 ACTIVE"]
    D -->|No| R["Keep v12 active / rollback"]
    A --> O["Observe and retain v12"]
~~~

Điểm chuyển traffic nên thay đổi một route hoặc một cấu hình generation đã được công bố nguyên tử. Không cập nhật riêng embedding bean, vector store bean và metadata parser qua nhiều bước độc lập.

### Index manifest

Manifest mô tả cách generation được tạo và truy vấn:

~~~json
{
  "generationId": "rag-v13",
  "corpusSnapshot": "corpus-2026-11",
  "embedding": {
    "model": "embedding-model-v3",
    "dimension": 1024,
    "documentMode": "document",
    "queryMode": "query",
    "normalization": "provider-default"
  },
  "chunking": {
    "splitter": "heading-token-splitter",
    "version": "4",
    "maxTokens": 800,
    "overlapTokens": 100
  },
  "metadataSchema": "meta-v3",
  "vectorStore": {
    "collection": "rag_v13",
    "distanceMetric": "cosine"
  },
  "createdAt": "2026-11-28T00:00:00Z"
}
~~~

Đây là manifest minh họa do ứng dụng định nghĩa. Model ID, dimension, mode, normalization, splitter parameters, metadata schema, vector collection và metric phải lấy từ cấu hình thực tế khi build index. Không tự suy dimension chỉ từ tên model.

Manifest nên bất biến sau khi generation bắt đầu build. Nếu thay một tham số, tạo manifest/generation mới hoặc đánh dấu build hiện tại không hợp lệ rồi khởi tạo lại. Lưu content hash hoặc version của prompt/query transform nếu chúng ảnh hưởng đến retrieval.

### Bundle cấu hình runtime

Runtime cần chọn một bundle thống nhất:

~~~java
public record IndexGeneration(
        String generationId,
        String embeddingVersion,
        String splitterVersion,
        String metadataSchemaVersion,
        EmbeddingModel embeddingModel,
        VectorStore vectorStore,
        DocumentRetriever documentRetriever) {
}
~~~

IndexGeneration là kiểu dữ liệu do ứng dụng định nghĩa; EmbeddingModel, VectorStore và DocumentRetriever là abstraction của Spring AI. Trong triển khai thực tế, bundle còn có thể chứa filter compiler, citation resolver, reranker, tokenizer và manifest. Không cho phép các thành phần lấy version độc lập từ nhiều nguồn cấu hình trong cùng request.

## Phân biệt ba loại migration

### Thay embedding model

Embedding model ánh xạ văn bản vào một không gian vector. Khi thay model:

- Vector của document cần được tạo lại bằng model mới.
- Query phải được embed bằng model tương thích với vector đã lưu.
- Dimension và cấu hình index của vector store phải phù hợp.
- Metric như cosine, dot product hoặc Euclidean distance cần được kiểm tra lại.
- Chuẩn hóa vector và chế độ query/document phải nhất quán theo hợp đồng của model.

Hai model có cùng dimension vẫn có thể tạo ra hai không gian vector không tương thích. Không thể chỉ cập nhật query embedding model rồi giữ nguyên vector cũ. Cần tạo index generation mới và re-embed toàn bộ nội dung cần tìm kiếm.

Nếu model hỗ trợ chế độ embedding riêng cho query và document, hãy lưu cả hai chế độ trong manifest và dùng đúng chế độ lúc ingestion/retrieval. Nếu provider thay model alias mà không giữ version cố định, cần ghi lại model version hoặc deployment revision quan sát được.

### Thay splitter

Splitter thay đổi ranh giới chunk, số lượng chunk, overlap và metadata về vị trí nguồn. Khi thay splitter:

- Re-chunk từ nội dung nguồn chuẩn, không chia lại từ chunk cũ nếu đã mất ngữ cảnh.
- Tạo chunk ID mới hoặc ID có chứa splitter version.
- Giữ sourceId, tenant, ACL, version tài liệu và provenance.
- Cập nhật mapping từ chunk đến trang, heading, offset hoặc đoạn nguồn.
- Tính lại embedding cho tất cả chunk mới.
- Đánh giá retrieval recall, context noise và citation location.

Không nên giữ chunk ID cũ nếu ID được tạo từ ordinal nhưng thứ tự hoặc ranh giới chunk đã thay đổi. Điều này có thể khiến cache, citation hoặc thao tác delete trỏ đến nội dung khác.

### Thay metadata schema

Metadata schema quyết định cách filter, authorization, versioning và citation hoạt động. Thay đổi schema có thể là:

- Thêm field mới.
- Đổi tên field.
- Đổi kiểu dữ liệu.
- Thay cách biểu diễn ACL.
- Thay ý nghĩa của giá trị hoặc default.
- Thay field được dùng làm filter bắt buộc.

Thêm field tùy chọn có thể hỗ trợ migration tương thích ngược nếu reader cũ bỏ qua field mới và reader mới xử lý được record cũ. Đổi kiểu dữ liệu, xóa field hoặc thay semantics filter thường cần backfill hoặc generation mới.

Đặc biệt, không dùng default rộng quyền khi metadata thiếu. Nếu tenantId, visibility hoặc ACL chưa được migrate, record phải bị loại khỏi kết quả hoặc generation chưa được đưa vào phục vụ.

## Quy trình migration chung

### Bước 1: Xác định phạm vi và lý do thay đổi

Ghi rõ vấn đề cần giải quyết:

- Embedding mới cải thiện retrieval cho nhóm query nào?
- Splitter mới giảm mất ngữ cảnh hoặc tăng citation precision ra sao?
- Metadata schema mới hỗ trợ filter/ACL hoặc source version nào?

Định nghĩa metric thành công trước khi build. Ví dụ: Recall@10 tăng, nDCG không giảm, citation coverage đạt ngưỡng, p95 retrieval dưới giới hạn và không có lỗi tenant filter.

### Bước 2: Chụp snapshot nguồn dữ liệu

Chọn một snapshot nhất quán của source of truth. Snapshot cần xác định:

- Danh sách source record.
- Version hoặc content hash của từng nguồn.
- Tenant và ACL.
- Trạng thái active/deleted.
- Thời điểm hoặc sequence watermark.

Trong lúc build, tài liệu vẫn có thể được thêm, sửa hoặc xóa. Vì vậy, snapshot cần đi kèm change log, outbox hoặc CDC để bắt các thay đổi sau watermark.

### Bước 3: Tạo generation mới

Tạo collection/index hoặc namespace mới. Xác minh dimension, distance metric, metadata filter capability, index parameters và quyền truy cập. Chỉ worker migration được ghi vào generation BUILDING; production query tiếp tục dùng generation ACTIVE.

### Bước 4: Backfill từ nguồn chuẩn

Đọc từng source record, áp dụng splitter/metadata schema mới và tạo embedding bằng model gắn với generation đích. Ghi theo batch có giới hạn, retry có kiểm soát và idempotency key.

Không lấy vector cũ rồi đổi metadata để giả vờ đã chuyển embedding. Nếu thay splitter, không tái sử dụng chunk cũ khi nội dung hoặc ranh giới đã thay đổi.

### Bước 5: Đồng bộ thay đổi trong lúc backfill

Ghi lại các sự kiện add, update và delete phát sinh sau snapshot watermark. Có thể dual-write hoặc replay từ change log:

- Backfill xử lý snapshot.
- Change log xử lý mọi thay đổi sau snapshot.
- Upsert phải idempotent.
- Delete phải được biểu diễn bằng tombstone hoặc sự kiện xóa có thứ tự.
- Chỉ đánh dấu catch-up hoàn tất khi target đã xử lý đến watermark mới nhất.

Không dựa vào dual-write đơn thuần nếu một trong hai lần ghi có thể thất bại mà không được retry/reconcile. Change log là bằng chứng để khôi phục và so sánh.

### Bước 6: Kiểm tra tính đầy đủ và nhất quán

Kiểm tra:

- Số source record cần index và số source đã xử lý.
- Số chunk kỳ vọng và số chunk thực tế theo từng source.
- Không thiếu tenant/ACL/source metadata bắt buộc.
- Không còn chunk của source đã xóa.
- Vector dimension và model version phù hợp manifest.
- Không có record trùng hoặc chunk mồ côi.
- Metadata filter trả đúng phạm vi.
- Mọi lỗi batch đã được retry hoặc ghi vào dead-letter queue.

Số lượng vector bằng nhau chưa chứng minh nội dung giống nhau. Có thể so sánh content hash, source version, chunk lineage và các aggregate theo tenant.

### Bước 7: Chạy retrieval evaluation

Chạy cùng representative query set trên generation cũ và mới:

- Recall@k, Precision@k, MRR và nDCG.
- Relevance, completeness, factual correctness và groundedness.
- Citation validity và citation coverage.
- Kết quả theo từng intent, ngôn ngữ, tenant và độ khó.
- Trường hợp không có nguồn và trường hợp filter ACL.

Không chỉ so sánh score trung bình. Kiểm tra các query có độ quan trọng cao và nhóm bị suy giảm. Với embedding mới, kiểm tra query/document mode và phân phối similarity threshold vì ngưỡng cũ có thể không còn phù hợp.

### Bước 8: Shadow read

Gửi bản sao query đến generation mới nhưng không dùng kết quả đó để tạo câu trả lời cho người dùng. So sánh:

- Latency và error rate.
- Document IDs/chunk IDs được trả về.
- Recall và thứ hạng trên tập có gold evidence.
- Filter/ACL correctness.
- Context token count và citation mapping.

Shadow traffic phải bảo đảm không nhân đôi side effect hoặc gọi model tốn kém ngoài ý muốn. Nếu shadow chỉ kiểm tra retrieval, không cần chạy generation lần hai. Nếu cần so sánh generation, phải giới hạn tỷ lệ và ghi rõ chi phí phát sinh.

### Bước 9: Canary và cutover

Chọn một tỷ lệ request hoặc tenant nhỏ để dùng generation mới. Theo dõi quality, latency, error, token usage và cost. Tăng tỷ lệ theo các nấc khi mọi guardrail đạt yêu cầu.

Cutover thực hiện bằng một thay đổi route/alias/configuration nguyên tử để mọi request mới chọn bundle generation mới. Request đang chạy cần giữ bundle đã chọn từ đầu đến cuối, không đổi index giữa query embedding và vector search.

### Bước 10: Giữ rollback window và retire generation cũ

Sau cutover, giữ generation cũ trong thời hạn rollback đã định. Trong thời gian này:

- Tiếp tục ghi hoặc replay các thay đổi cần thiết để index cũ vẫn có thể phục vụ nếu rollback.
- Theo dõi quality và SLO của generation mới.
- Kiểm tra delete/ACL changes được áp dụng nhất quán.
- Không xóa source snapshot hoặc change log cần cho rollback.

Chỉ retire generation cũ khi hết rollback window, dữ liệu đã ổn định và có phê duyệt vận hành theo quy trình nội bộ. Việc xóa cần có retention policy, backup và xác minh đúng tenant/index.

## Xử lý đồng bộ thay đổi và tính idempotent

### Vì sao backfill cần checkpoint?

Corpus lớn có thể mất nhiều giờ hoặc nhiều ngày để reprocess. Nếu worker dừng giữa chừng, cần tiếp tục từ checkpoint thay vì chạy lại toàn bộ hoặc tạo duplicate.

Checkpoint nên ghi:

- generationId.
- snapshot watermark.
- source partition hoặc cursor.
- sourceId cuối cùng đã xử lý.
- số record thành công/thất bại.
- batch ID và thời điểm.
- change log offset đã áp dụng.

Mỗi batch cần có trạng thái rõ. Khi retry, worker phải biết record nào đã được upsert thành công và không tạo thêm chunk trùng.

### Idempotency key và chunk identity

Một khóa chunk có thể được tạo từ:

~~~text
chunkId = hash(
  tenantId
  + sourceId
  + sourceVersion
  + splitterVersion
  + chunkContentHash
)
~~~

Đây là chiến lược minh họa. Khóa thực tế cần phù hợp giới hạn ID của vector store và phải ổn định trong cùng một generation. Đưa splitterVersion vào identity giúp chunk từ hai cách chia khác nhau không ghi đè nhau. Nếu embedding model thay đổi nhưng nội dung chunk không đổi, generation ID vẫn phải phân biệt vector mới với vector cũ.

### Thứ tự update và delete

Nếu source được update trong khi backfill:

1. Backfill có thể đọc version 5.
2. Source thay đổi thành version 6.
3. Change log phát sự kiện version 6.
4. Target phải kết thúc ở version 6, không để batch cũ ghi đè version mới.

Dùng source version, sequence number hoặc event ordering để loại sự kiện cũ. Với delete, ghi tombstone có version để một batch backfill chậm không thể khôi phục tài liệu đã bị xóa.

## Thay embedding model: quy trình chi tiết

### Kiểm tra tương thích trước khi build

Trước khi tạo target index, xác nhận:

- Model ID và version cụ thể.
- Vector dimension.
- Query/document embedding mode.
- Normalization và output type.
- Distance metric mà vector store hỗ trợ.
- Batch size, rate limit và quota.
- Chính sách xử lý lỗi và retry.

Dimension bằng nhau không có nghĩa vector tương thích. Không trộn vector từ hai model trong cùng một index trừ khi có thiết kế multi-vector riêng, tách field/namespace và query path rõ ràng.

### Re-embed và đánh giá

Re-embed từ chunk text chuẩn. Giữ nguyên splitter nếu mục tiêu chỉ là thay embedding để cô lập biến số. Sau khi index mới hoàn tất:

- So sánh retrieval metrics trên cùng dataset.
- Kiểm tra threshold và score distribution.
- Đo query embedding latency.
- Đo ingestion throughput và tổng chi phí re-embedding.
- Kiểm tra ngôn ngữ, tên riêng, mã và câu hỏi dài.

Không chọn threshold mới chỉ dựa trên một vài query. Chọn trên tập development rồi xác nhận trên benchmark/regression độc lập.

### Chi phí và thời gian

Ước tính số chunk cần embed, token hoặc request tính phí, tốc độ batch, quota và thời gian hoàn tất. Dành capacity riêng cho backfill để không chiếm hết quota phục vụ query production. Nếu provider có rate limit, dùng queue và worker concurrency giới hạn.

## Thay splitter: quy trình chi tiết

### Tạo lại chunk từ source of truth

Splitter mới cần đọc lại tài liệu gốc hoặc bản chuẩn đã lưu. Không nối các chunk cũ để tạo chunk mới vì ranh giới trước đó có thể đã loại bỏ heading, bảng, ngữ cảnh hoặc cấu trúc.

Giữ metadata lineage:

| Metadata | Ý nghĩa |
| --- | --- |
| sourceId | Tài liệu nguồn |
| sourceVersion | Phiên bản nội dung |
| splitterVersion | Quy tắc chia chunk |
| chunkId | Định danh chunk |
| page/section | Vị trí trong nguồn |
| startOffset/endOffset | Vị trí nếu parser cung cấp ổn định |
| parentChunkId | Liên kết nếu có chunk cha/con |
| contentHash | Hash nội dung chunk |

### Đánh giá chunking mới

Kiểm tra:

- Chunk không cắt mất câu, bảng hoặc heading quan trọng.
- Chunk có đủ ngữ cảnh để hiểu độc lập.
- Overlap không làm tăng duplicate quá mức.
- Số chunk và tổng token có thể vận hành được.
- Citation trỏ đúng page/section/offset.
- Recall@k và context precision không giảm ở nhóm query mục tiêu.

Splitter mới thường làm thay đổi số chunk. Không so sánh chỉ số dựa trên top-k giống nhau mà bỏ qua tổng token context; top-k 5 của hai generation có thể đại diện cho lượng văn bản rất khác.

## Thay metadata schema: quy trình chi tiết

### Phân loại thay đổi schema

| Loại thay đổi | Ví dụ | Cách migration thường dùng |
| --- | --- | --- |
| Thêm field tùy chọn | Thêm sourceVersion | Dual-read, backfill field, sau đó yêu cầu field |
| Đổi tên field | owner thành ownerId | Reader hỗ trợ cả hai, backfill, rồi bỏ field cũ |
| Đổi kiểu dữ liệu | createdAt string thành timestamp | Tạo field mới hoặc generation mới, validate chuyển đổi |
| Đổi semantics | visibility PUBLIC thành GLOBAL_APPROVED | Migration policy và re-evaluate authorization |
| Thay ACL model | allowedGroups thành policy references | Recompute metadata từ source of truth |
| Thêm filter bắt buộc | tenantId hoặc classification | Không activate index trước khi backfill và test filter |

### Expand-migrate-contract

Với thay đổi có thể tương thích ngược, dùng ba pha:

1. **Expand:** thêm field mới và cho reader hiểu cả schema cũ lẫn mới.
2. **Migrate:** backfill field mới, kiểm tra completeness và chuyển writer sang ghi cả hai nếu cần.
3. **Contract:** chỉ sau khi toàn bộ dữ liệu và consumer đã chuyển, bỏ field cũ và loại logic tương thích cũ.

Nếu thay đổi kiểu dữ liệu hoặc semantics có thể làm sai quyền truy cập, tạo generation mới an toàn hơn việc sửa tại chỗ. Không chuyển record thiếu ACL sang một default rộng quyền để tránh lỗi filter.

### Filter semantics phải được kiểm thử

Metadata không chỉ là dữ liệu mô tả. Nó có thể quyết định tenant isolation, visibility, retention và version. Mỗi migration cần test:

- Record thiếu field mới được xử lý thế nào.
- Null, empty string và empty array có semantics gì.
- Kiểu dữ liệu không hợp lệ có bị từ chối không.
- Filter kết hợp AND/OR có giữ đúng phạm vi không.
- Query theo version hiện hành có loại tài liệu hết hiệu lực không.
- ACL thay đổi có được áp dụng cho toàn bộ chunk không.

## Tổ chức migration state machine

Không điều phối migration bằng một boolean như isMigrating. Dùng state machine để xác định thao tác nào được phép:

| Trạng thái | Ý nghĩa | Điều kiện chuyển |
| --- | --- | --- |
| PLANNED | Manifest và kế hoạch đã được duyệt | Tạo target thành công |
| BUILDING | Đang backfill snapshot | Backfill và replay hoàn tất |
| CATCHING_UP | Đang áp dụng change log | Đạt watermark yêu cầu |
| VALIDATING | Kiểm tra cấu trúc và chất lượng | Tất cả gate đạt |
| SHADOW | So sánh query trên target | Shadow window đạt |
| CANARY | Một phần traffic dùng target | Canary guardrail đạt |
| ACTIVE | Target phục vụ chính | Cutover thành công |
| ROLLBACK_READY | Generation trước còn khả năng phục vụ | Hết rollback window |
| RETIRED | Đã ngừng phục vụ và chờ xóa theo retention | Retention hoàn tất |
| FAILED | Có lỗi cần xử lý | Retry hoặc tạo migration mới |

~~~mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> BUILDING
    BUILDING --> CATCHING_UP
    CATCHING_UP --> VALIDATING
    VALIDATING --> SHADOW
    SHADOW --> CANARY
    CANARY --> ACTIVE
    VALIDATING --> FAILED
    SHADOW --> FAILED
    CANARY --> FAILED
    FAILED --> BUILDING
    ACTIVE --> ROLLBACK_READY
    ROLLBACK_READY --> RETIRED
    RETIRED --> [*]
~~~

State transition phải được ghi bền vững và có điều kiện kiểm tra. Worker migration có thể restart; trạng thái và checkpoint phải đủ để tiếp tục. Không để hai worker cùng chạy một migration nếu chưa có lease hoặc lock phù hợp.

## Tích hợp với Spring AI

Spring AI cung cấp VectorStore abstraction để thêm và truy vấn Document, cùng EmbeddingModel để tạo vector. Ứng dụng có thể cấu hình các bean riêng cho từng generation và để một registry/router chọn bundle đang hoạt động. Các abstraction này không tự bảo đảm quy trình backfill, dual-write, catch-up, cutover hoặc rollback; đó là trách nhiệm của lớp vận hành ứng dụng.

### Khởi tạo bundle theo generation

Ví dụ cấu hình ở mức kiến trúc:

~~~java
@Configuration
class RagIndexConfiguration {

    @Bean("embeddingV2")
    EmbeddingModel embeddingV2(/* provider configuration */) {
        return createEmbeddingModelV2();
    }

    @Bean("embeddingV3")
    EmbeddingModel embeddingV3(/* provider configuration */) {
        return createEmbeddingModelV3();
    }

    @Bean("vectorStoreV12")
    VectorStore vectorStoreV12(/* index v12 configuration */) {
        return createVectorStoreV12();
    }

    @Bean("vectorStoreV13")
    VectorStore vectorStoreV13(/* index v13 configuration */) {
        return createVectorStoreV13();
    }
}
~~~

Các factory createEmbeddingModelV2/V3 và createVectorStoreV12/V13 là placeholder cho cấu hình provider/backend cụ thể. Không phải mọi VectorStore implementation đều nhận EmbeddingModel trong constructor; một số backend nhận vector đã được tạo qua integration layer hoặc cấu hình embedding riêng. Phải bảo đảm index writer và query path dùng đúng model/version theo manifest.

### Router chọn generation

~~~java
public final class ActiveIndexRouter {

    private final IndexGenerationRegistry registry;

    public ActiveIndexRouter(IndexGenerationRegistry registry) {
        this.registry = registry;
    }

    public IndexGeneration forNewRequest() {
        return registry.currentActiveGeneration();
    }
}
~~~

IndexGenerationRegistry là thành phần ứng dụng lưu route hiện hành. Một request phải lấy bundle đúng một lần khi bắt đầu và dùng bundle đó cho query embedding, retrieval, reranking và citation lookup. Nếu route đổi giữa chừng, request đang chạy vẫn hoàn tất với generation ban đầu.

### Backfill qua Document và VectorStore

Một adapter ingestion có thể thực hiện:

~~~java
void indexSource(
        SourceRecord source,
        IndexGeneration target) {

    List<Document> documents =
        documentReaderFor(target).read(source);

    List<Document> chunks =
        splitterFor(target).split(documents);

    List<Document> secured =
        metadataMapperFor(target).map(
            chunks,
            source,
            target.generationId()
        );

    validateGenerationDocuments(secured, target);

    target.vectorStore().add(secured);
}
~~~

documentReaderFor, splitterFor, metadataMapperFor và validateGenerationDocuments là factory/logic do ứng dụng định nghĩa. Ví dụ mô tả thứ tự xử lý; API cụ thể của reader, transformer và splitter phụ thuộc component Spring AI hoặc thư viện đang dùng. Khi target cần embedding model riêng, bảo đảm adapter tạo vector bằng model gắn với target trước khi ghi.

### Truy vấn bằng đúng generation

~~~java
Answer answer(QueryRequest request) {
    IndexGeneration generation = indexRouter.forNewRequest();

    Query query = queryFactory.create(
        request,
        generation
    );

    List<Document> documents =
        generation.documentRetriever().retrieve(query);

    return answerGenerator.generate(
        request,
        documents,
        generation.generationId()
    );
}
~~~

QueryFactory và AnswerGenerator là thành phần ứng dụng. generationId nên đi cùng trace và citation mapping để điều tra câu trả lời được tạo từ index nào. Không dùng query embedding của v3 với vector store v12.

## Shadow read, canary và cutover

### Shadow read

Shadow read gửi cùng một query tới active generation và candidate generation. Chỉ active result được trả cho người dùng. Candidate result dùng để đo:

- Tài liệu và thứ hạng khác biệt.
- Recall trên test query có gold evidence.
- Số chunk và context token.
- Filter correctness.
- Latency và lỗi.

Không ghi candidate result vào cache dùng chung với active generation. Cache key cần chứa generation ID và policy scope. Nếu chạy shadow generation, phải tính cả chi phí bổ sung vào benchmark.

### Canary

Canary có thể phân traffic theo:

- Tỷ lệ request ngẫu nhiên có kiểm soát.
- Nhóm tenant đã chọn.
- Nhóm người dùng nội bộ.
- Query class cụ thể.

Không dùng canary để bỏ qua kiểm thử ACL. Tất cả request vẫn phải giữ authorization giống production. Theo dõi guardrail theo từng cohort; không chỉ nhìn số liệu tổng.

### Điều kiện cutover

Trước khi chuyển active route, xác nhận:

- Backfill và change log đã catch up đến watermark.
- Không còn lỗi ingestion chưa xử lý.
- Count, hash, metadata và vector validation đạt.
- Retrieval quality đạt ngưỡng tổng và theo nhóm quan trọng.
- Latency, throughput, error và cost nằm trong SLO.
- Tenant/ACL filter tests đạt.
- Citation mapping trỏ đúng source và generation.
- Rollback generation vẫn sẵn sàng.

Thay route bằng thao tác nguyên tử hoặc cơ chế version pointer có consistency rõ. Ghi audit event gồm old generation, new generation, thời điểm, người thực hiện và manifest hash.

## Rollback và phục hồi

Rollback chỉ đáng tin nếu generation cũ vẫn có dữ liệu mới nhất cần thiết. Nếu trong canary hệ thống chỉ ghi target mới, generation cũ có thể bị tụt dữ liệu. Cần chọn một chiến lược:

- Dual-write vào cả hai generation trong rollback window.
- Ghi change log bền vững và replay ngược vào generation cũ trước khi rollback.
- Chấp nhận một khoảng dữ liệu stale có giới hạn và định nghĩa rõ nghiệp vụ cho phép hay không.

Khi rollback:

1. Ngừng tăng canary traffic.
2. Kiểm tra old generation đã catch up đến watermark được chấp nhận.
3. Chuyển active route về old generation một cách nguyên tử.
4. Giữ candidate generation để điều tra, không xóa ngay.
5. Ghi nguyên nhân, phạm vi request và manifest liên quan.
6. Khắc phục rồi tạo migration mới hoặc tiếp tục candidate theo checkpoint an toàn.

Không sửa manifest của candidate đang lỗi để biến nó thành một generation khác. Giữ bằng chứng cấu hình và tạo version mới cho lần thử tiếp theo.

### Các tình huống phục hồi

| Sự cố | Hành động |
| --- | --- |
| Backfill worker dừng | Khôi phục từ checkpoint và retry idempotent |
| Provider embedding bị rate limit | Giảm concurrency, giữ queue và tiếp tục theo quota |
| Một batch có metadata sai | Đưa vào dead-letter queue, sửa mapper rồi replay |
| Change log bị trễ | Không cutover; tiếp tục catch-up |
| Target index dimension sai | Đánh dấu FAILED, tạo index đúng dimension |
| Quality giảm sau canary | Dừng tăng traffic và rollback |
| Citation trỏ sai chunk | Dừng cutover, kiểm tra lineage và source mapping |
| Old index không còn catch up | Không rollback mù; khôi phục từ log hoặc snapshot mới |
| Delete event đến trễ | Áp dụng tombstone/version ordering trước khi activate |

## Kiểm thử migration

### Unit test

Kiểm tra:

- Manifest validation và compatibility rules.
- Generation router chọn đúng bundle.
- Chunk ID chứa generation/splitter identity phù hợp.
- Metadata mapper tạo đủ field và đúng kiểu.
- Embedding writer dùng đúng model được khai báo.
- Retry và checkpoint không tạo duplicate.
- Event version cũ không ghi đè version mới.
- Delete tombstone không bị backfill khôi phục.

### Integration test

Với vector store test:

- Tạo index cũ và mới độc lập.
- Ghi cùng source vào hai generation bằng cấu hình tương ứng.
- Kiểm tra dimension, metric, filter và metadata.
- Truy vấn mỗi generation bằng embedding model tương ứng.
- Xác minh không thể query nhầm generation qua router.
- Kiểm tra update/delete được đồng bộ và không để chunk mồ côi.

### Migration test với thay đổi đồng thời

Một kịch bản quan trọng:

1. Bắt đầu backfill từ snapshot watermark 100.
2. Trong khi backfill, cập nhật source A lên version 2.
3. Xóa source B.
4. Thêm source C.
5. Cho worker xử lý snapshot và change log theo thứ tự khác nhau.
6. Xác minh target cuối cùng có A version 2, không có B và có C.

Kịch bản này phát hiện lỗi race giữa backfill và event replay.

### Benchmark regression

Chạy cùng representative query set trên old/new generation. Báo:

- Retrieval Recall@k, MRR và nDCG.
- Relevance, completeness, factual correctness và groundedness.
- Citation validity.
- p50/p95/p99 retrieval và end-to-end latency.
- Query embedding cost, generation cost và tổng cost.
- Kết quả theo tenant, ngôn ngữ, intent và độ khó.

Chỉ số tổng không đủ. Một embedding mới có thể cải thiện tiếng Anh nhưng giảm retrieval tiếng Việt; một splitter mới có thể tăng recall nhưng làm citation offset sai.

## Quan sát và vận hành migration

Mỗi migration nên có dashboard và trace theo generation:

- Trạng thái migration và thời gian ở từng state.
- Tổng source, processed, failed, retried và pending.
- Chunk count theo source và tenant.
- Backfill throughput và estimated completion time.
- Change log lag và applied watermark.
- Embedding token/request usage và cost.
- Vector write latency, throttling và error rate.
- Validation failures theo loại.
- Shadow mismatch, canary quality, latency và cost.
- Route switch/rollback events.

Dùng generationId, migrationId và manifest hash trong log/trace. Tránh đưa query text, nội dung tài liệu hoặc tenant identifier nhạy cảm vào metric label có cardinality cao.

### Runbook cutover

Trước cutover:

- Xác nhận người chịu trách nhiệm và cửa sổ thay đổi.
- Kiểm tra target manifest và validation report.
- Kiểm tra change log lag bằng 0 hoặc nằm trong ngưỡng được duyệt.
- Xác nhận rollback route và dữ liệu old generation còn sẵn sàng.
- Chạy smoke query và ACL test trên target.

Trong cutover:

- Chuyển một cohort canary.
- Theo dõi lỗi, latency, quality và cost.
- Tăng traffic theo nấc, có thời gian quan sát giữa các nấc.
- Dừng ngay khi vi phạm guardrail.

Sau cutover:

- Ghi nhận active generation và manifest hash.
- Theo dõi trong rollback window.
- Kiểm tra cache và citation resolver đã theo generation mới.
- Chỉ retire index cũ sau khi hết thời gian giữ và hoàn tất phê duyệt.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đổi query embedding trước khi re-embed corpus | Query và document vector không cùng không gian | Tạo generation mới và re-embed toàn bộ |
| Cho rằng cùng dimension nghĩa là tương thích | Similarity không còn ý nghĩa | Pin model/version và kiểm tra vector space |
| Trộn chunk từ hai splitter | Duplicate, thiếu hoặc sai citation | Generation riêng và chunk identity có version |
| Sửa metadata schema tại chỗ không kiểm tra | Filter sai hoặc mở rộng quyền | Expand-migrate-contract hoặc generation mới |
| Backfill không có snapshot watermark | Bỏ sót hoặc ghi đè thay đổi mới | Snapshot + change log catch-up |
| Retry không idempotent | Tạo chunk/vector trùng | Idempotency key và checkpoint |
| Bỏ qua delete event | Tài liệu đã xóa vẫn truy xuất được | Tombstone và version ordering |
| Chỉ so sánh document count | Không phát hiện nội dung hoặc metadata sai | Hash, lineage, filter và retrieval validation |
| Cutover từng bean riêng | Một request dùng model và index khác version | Route theo bundle generation nguyên tử |
| Không giữ old index | Không rollback được | Retain old generation trong rollback window |
| Shadow traffic chạy generation khác nhưng không tính cost | Báo cáo cost thấp hơn thực tế | Tính riêng shadow workload |
| Xóa index cũ quá sớm | Mất đường phục hồi và đối chiếu | Retention và retirement gate |

## Checklist triển khai

- [ ] Mỗi index có generation ID và manifest bất biến.
- [ ] Manifest ghi embedding, dimension, mode, normalization, splitter, metadata schema và vector metric.
- [ ] Query embedding và document embedding dùng cấu hình tương thích.
- [ ] Thay embedding tạo index mới và re-embed corpus.
- [ ] Thay splitter tạo lại chunk từ source of truth và cập nhật lineage.
- [ ] Metadata migration có compatibility plan và không default rộng quyền.
- [ ] Source snapshot có watermark và change log/outbox.
- [ ] Backfill có checkpoint, bounded concurrency và idempotent upsert.
- [ ] Update/delete event có version ordering và tombstone.
- [ ] Target được validate count, hash, metadata, dimension và filter.
- [ ] Retrieval evaluation dùng cùng representative query set.
- [ ] Shadow read không ảnh hưởng response production và được tính chi phí.
- [ ] Canary có guardrail theo cohort và có thể dừng nhanh.
- [ ] Cutover chuyển nguyên tử cả bundle cấu hình.
- [ ] Request đang chạy giữ nguyên generation từ đầu đến cuối.
- [ ] Old generation được giữ đủ dữ liệu để rollback.
- [ ] Có unit, integration, race-condition và benchmark regression tests.
- [ ] Có dashboard cho backfill, lag, quality, latency, cost và route state.
- [ ] Chỉ retire generation cũ sau rollback window và retention approval.

## Ghi nhớ

Thay embedding, splitter hoặc metadata schema là một migration dữ liệu và runtime, không phải một lần đổi cấu hình đơn lẻ. Hãy version hóa index, tạo generation mới song song, backfill từ nguồn chuẩn, bắt kịp update/delete qua change log, kiểm tra dữ liệu và retrieval quality, sau đó shadow, canary và cutover bằng một bundle cấu hình nguyên tử. Giữ generation cũ cùng đường đồng bộ đủ lâu để rollback.

Trong Spring AI, VectorStore và EmbeddingModel cung cấp các abstraction để xây dựng từng generation. Ứng dụng cần quản lý manifest, source snapshot, chunk lineage, metadata compatibility, migration state machine, routing và runbook. Khi mọi request dùng đúng embedding model, vector store, splitter assumptions và metadata schema của cùng một generation, hệ thống có thể thay đổi dần mà vẫn duy trì khả năng truy xuất, kiểm soát quyền và phục hồi.

## Tài liệu tham khảo

- Spring AI Reference: Vector Stores — https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI Reference: ETL Pipeline — https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html
- Spring AI Reference: Embeddings — https://docs.spring.io/spring-ai/reference/api/embeddings.html
- Spring AI Reference: Retrieval Augmented Generation — https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Martin Fowler: Blue-Green Deployment — https://martinfowler.com/bliki/BlueGreenDeployment.html
- Martin Fowler: Parallel Change — https://martinfowler.com/bliki/ParallelChange.html
