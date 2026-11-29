# Ghi nhận phiên bản mô hình, chỉ mục, prompt và pipeline

Một câu trả lời RAG được tạo ra từ nhiều thành phần cùng tham gia: corpus tài liệu, bộ đọc và chia chunk, embedding model, vector index, query transformer, retriever, reranker, prompt template, chat model và các chính sách của ứng dụng. Khi câu trả lời hôm nay khác hôm qua, chỉ ghi lại tên model hoặc thời điểm request là chưa đủ để giải thích nguyên nhân. Index có thể đã được nạp lại, prompt có thể đổi, alias model có thể trỏ sang revision mới hoặc một feature flag có thể làm pipeline chạy theo nhánh khác.

Với **SPRING_AI_RAG**, cần ghi nhận phiên bản của các thành phần này như một phần provenance của mỗi request. Mục tiêu là biết chính xác request đã chạy trên cấu hình nào, truy xuất từ dữ liệu nào và dùng phiên bản prompt/model nào. Thông tin đó hỗ trợ điều tra lỗi, so sánh chất lượng, tái hiện gần đúng một lần chạy, kiểm toán và rollback.

Spring AI cung cấp các abstraction và quan sát cho những thành phần như ChatClient, ChatModel, EmbeddingModel và VectorStore. Tuy nhiên, framework không thể tự biết toàn bộ lịch sử phát hành của corpus, prompt nội bộ, cấu hình feature flag hay index generation do ứng dụng quản lý. Ứng dụng cần tạo một runtime manifest có định danh ổn định, gắn manifest với trace/request và lưu cùng kết quả RAG.

## 1. Vì sao phải ghi nhận phiên bản theo từng request?

Giả sử cùng một câu hỏi về điều kiện hoàn tiền được gửi vào hai ngày khác nhau. Ngày đầu hệ thống trả lời có ngoại lệ cho sản phẩm đã kích hoạt; ngày sau câu trả lời bỏ sót ngoại lệ đó. Có nhiều nguyên nhân có thể xảy ra:

- Tài liệu chính sách mới được ingest và thay thế phiên bản cũ.
- Chunker thay đổi khiến điều kiện và ngoại lệ bị tách khỏi nhau.
- Embedding model hoặc dimension thay đổi, làm thứ hạng retrieval khác đi.
- Index được rebuild từ corpus khác.
- Query rewrite prompt thay đổi và làm mất cụm “đã kích hoạt”.
- TopK hoặc similarity threshold thay đổi.
- Reranker hoặc context compression được bật.
- Chat model alias được provider cập nhật sang revision khác.
- System prompt thay đổi cách model diễn giải evidence.

Nếu log chỉ có câu hỏi, câu trả lời và tên model chung chung, gần như không thể xác định thay đổi nằm ở đâu. Nếu mỗi request liên kết tới manifest mô tả các phiên bản thành phần, đội vận hành có thể khoanh vùng theo thời điểm và so sánh hai lần chạy.

Ghi nhận version giúp trả lời:

1. Request đã dùng model và provider deployment nào?
2. Prompt template nào đã được áp dụng?
3. Index/corpus generation nào đã được truy vấn?
4. Query transformer, retriever và reranker nào đã chạy?
5. Cấu hình runtime và dependency nào đã được triển khai?
6. Những tài liệu và chunk nào thực sự đi vào context?
7. Có thể replay gần đúng request đó với dữ liệu và cấu hình cũ không?

Mục tiêu là truy nguyên được quyết định của hệ thống. Việc ghi lại version không tự bảo đảm có thể tái tạo chính xác từng token, vì model provider có thể thay đổi hạ tầng hoặc không công bố revision nội bộ.

## 2. Phân biệt version, identifier, alias và hash

Các khái niệm này thường bị dùng thay thế cho nhau nhưng có ý nghĩa khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Version | Nhãn phát hành do nhóm quản lý | prompt-v12, chunker-v4 |
| Identifier | Định danh một đối tượng hoặc lần chạy | index-generation-2026-11-28-03 |
| Alias | Tên logic có thể trỏ sang đối tượng khác theo thời gian | production, current, stable |
| Hash | Dấu vân tay tính từ nội dung/cấu hình | SHA-256 của prompt template hoặc manifest |
| Snapshot | Trạng thái dữ liệu được đóng băng tại một thời điểm | corpus snapshot hoặc index snapshot |
| Revision | Phiên bản cụ thể do provider hoặc hệ thống phát hành | model revision, Git commit SHA |

Alias thuận tiện cho triển khai nhưng không đủ để truy nguyên. Ví dụ, ghi model là production-chat hoặc index là current chỉ cho biết tên alias; nó không cho biết alias trỏ tới revision nào ở thời điểm request. Cần lưu cả alias và target identifier đã resolve nếu provider/backend cho phép.

Hash giúp phát hiện nội dung thay đổi, nhưng không thay thế version có ý nghĩa với con người. Hai prompt có hash khác nhau cho biết nội dung đã thay đổi, nhưng không giải thích thay đổi nhằm mục đích gì. Nên lưu cả version, hash và release metadata.

Không dùng timestamp làm định danh duy nhất nếu hệ thống có thể tạo nhiều artifact cùng thời điểm hoặc cần truy nguyên một release. Identifier nên ổn định, không tái sử dụng cho nội dung khác.

## 3. Runtime manifest là gì?

Runtime manifest là bản ghi mô tả cấu hình thực tế đã được sử dụng cho một request hoặc một nhóm request. Nó tập hợp các version thuộc những lớp khác nhau thành một cấu trúc có thể lưu trữ, tìm kiếm và so sánh.

Một manifest RAG có thể gồm:

- Ứng dụng: build version, Git commit, dependency/BOM version.
- Chat model: provider, model ID, deployment, revision, API version và generation parameters.
- Embedding: provider, model ID, revision, dimension và preprocessing.
- Corpus/index: corpus snapshot, index generation, collection, embedding schema và metadata schema.
- Ingestion: reader/parser version, chunker version, chunking configuration và ingestion run.
- Retrieval: query transformer, retriever, topK, threshold, filter policy, fusion và reranker.
- Prompt: system prompt version, answer template version, query rewrite prompt version và hash.
- Pipeline: flow version, feature flags và thứ tự các stage.
- Policy: authorization policy version, citation policy và fallback policy.

Manifest có thể được tạo khi deploy hoặc khi khởi tạo pipeline, sau đó gắn vào mỗi request. Nếu cấu hình có thể thay đổi theo tenant, route hoặc feature flag, cần ghi giá trị đã resolve cho request đó thay vì chỉ ghi cấu hình mặc định của ứng dụng.

## 4. Ví dụ cấu trúc manifest

Một manifest minh họa:

~~~yaml
rag_runtime:
  manifest_id: rag-runtime-2026-11-28-004
  created_at: 2026-11-28T10:30:00Z

  application:
    service: SPRING_AI_RAG
    build_version: 2.8.1
    git_commit: 8b1d2f4
    spring_ai_version: 2.1.0

  chat_model:
    provider: provider-a
    model_id: chat-model-x
    deployment_id: deployment-prod-03
    provider_revision: revision-2026-11-20
    api_version: v1
    temperature: 0.1
    max_output_tokens: 1200

  embedding_model:
    provider: provider-b
    model_id: embedding-model-y
    revision: embedding-r5
    dimensions: 1536

  corpus:
    corpus_snapshot: knowledge-2026-11-25
    index_generation: rag-index-0042
    collection: knowledge-prod
    chunker_version: semantic-chunker-v4
    metadata_schema_version: metadata-v3

  retrieval:
    pipeline_version: rag-flow-v8
    query_rewrite_prompt: rewrite-v5
    retriever_config: vector-search-v7
    top_k: 8
    reranker_version: reranker-v3
    fusion_policy: rrf-v2

  prompts:
    system_prompt_version: system-v11
    answer_prompt_version: answer-v14
    answer_prompt_sha256: 7b0c...example

  policies:
    authorization_policy: acl-v6
    citation_policy: citation-v4
    fallback_policy: fallback-v3
~~~

Các giá trị trong ví dụ là dữ liệu minh họa, không phải cấu hình mặc định của Spring AI. Manifest nên được validate theo schema và lưu dưới dạng immutable artifact. Nếu có thay đổi, tạo manifest/version mới thay vì sửa nội dung của manifest cũ.

## 5. Ghi nhận phiên bản chat model

Tên model trong code hoặc cấu hình có thể là alias. Một provider có thể cập nhật model phía sau alias mà không cần ứng dụng đổi cấu hình. Để truy nguyên, nên lưu:

- Provider hoặc endpoint đang sử dụng.
- Model ID và deployment ID.
- Revision/snapshot ID nếu provider công bố.
- API version hoặc model protocol version.
- Region hoặc deployment zone nếu ảnh hưởng tới model endpoint.
- Generation parameters: temperature, topP, max output tokens, stop sequences và seed nếu có.
- Response metadata: finish reason, token usage, model identifier trả về và request ID của provider nếu được cung cấp.

Không ghi API key, access token hoặc credential vào manifest. Các tham số nhạy cảm phải được loại bỏ trước khi lưu.

Nếu provider chỉ cung cấp alias mà không trả revision, hãy ghi rõ revision là unknown hoặc unavailable. Không tự suy đoán revision từ ngày gọi. Khi cần độ ổn định cao, ưu tiên model snapshot/version pin nếu provider hỗ trợ và kiểm tra quy trình nâng cấp trước khi đổi.

Generation parameters cũng là một phần của cấu hình. Hai request cùng model revision nhưng temperature hoặc max output tokens khác nhau có thể cho kết quả khác. Vì vậy, chỉ lưu model name là chưa đủ.

## 6. Ghi nhận embedding model và tương thích vector

Embedding model ảnh hưởng trực tiếp tới vector của tài liệu và query. Khi đổi model, preprocessing hoặc dimension, index cũ có thể không còn tương thích hoặc chất lượng retrieval suy giảm.

Nên ghi:

- Provider và model ID.
- Model revision.
- Dimension của vector.
- Chuẩn hóa văn bản trước embedding.
- Cách xử lý ngôn ngữ, ký tự đặc biệt và metadata.
- Phiên bản embedding pipeline.
- Ngày bắt đầu ingest bằng embedding version đó.

Query embedding và document embedding cần thuộc không gian vector tương thích. Không nên chỉ cập nhật model query trong runtime trong khi index vẫn chứa vector tạo từ một model khác, trừ khi kiến trúc và model đó hỗ trợ rõ việc tương thích.

Khi thay embedding model, nên tạo index generation mới, ingest lại dữ liệu và đánh giá retrieval trên cùng golden dataset. Có thể dùng blue-green index để so sánh và chuyển alias sau khi candidate đạt chất lượng.

## 7. Ghi nhận phiên bản corpus và vector index

Index là một trạng thái dữ liệu có thể thay đổi sau mỗi lần ingest, update hoặc delete. Tên collection không đủ để xác định request đã tìm trên tập dữ liệu nào.

Nên ghi:

- Corpus snapshot hoặc data release ID.
- Index generation ID.
- Vector database/provider và collection/index name.
- Schema version của metadata.
- Embedding model/revision và dimension được dùng để xây index.
- Ingestion run ID.
- Thời điểm index được build hoặc cập nhật.
- Trạng thái index: building, validated, active hoặc retired.
- Snapshot/backup identifier nếu backend hỗ trợ.

Phân biệt corpus snapshot và index generation:

- Corpus snapshot mô tả phiên bản tài liệu nguồn.
- Index generation mô tả kết quả ingest, chunking, embedding và indexing từ một snapshot/configuration.

Cùng một corpus snapshot nhưng đổi chunker hoặc embedding model sẽ tạo index generation khác. Ngược lại, cùng cấu hình pipeline nhưng corpus snapshot mới cũng tạo index generation mới.

Nếu backend không hỗ trợ snapshot bất biến, ứng dụng nên lưu ingestion manifest và tập document version đã được ingest. Khi đó khả năng replay có giới hạn, nhưng vẫn có thể truy nguyên những nguồn đã được sử dụng.

## 8. Ghi nhận reader, parser và chunker

Thay đổi ở bước ingestion có thể làm retrieval thay đổi dù model và prompt giữ nguyên. Một PDF parser mới có thể trích bảng khác đi; chunker mới có thể gộp heading với nội dung; overlap thay đổi có thể làm bằng chứng xuất hiện ở nhiều chunk.

Manifest nên có:

- Reader/parser implementation và version.
- OCR engine/version nếu có.
- Document transformer chain và thứ tự.
- Chunker version.
- Chunk size, overlap, tokenizer và separator policy.
- Parent-child mapping version nếu có.
- Metadata extraction version.
- Quy tắc tạo chunk ID và source ID.

Không chỉ ghi tên splitter. Hai cấu hình cùng dùng một class nhưng khác chunk size hoặc overlap vẫn tạo index khác. Nên lưu canonical configuration hoặc hash cấu hình đã chuẩn hóa.

Khi cần điều tra một citation, phải có khả năng lần ngược từ chunk ID về document ID, document version, source location và ingestion run. Nếu chunk ID được tạo lại mỗi lần ingest mà không có mapping, lịch sử citation sẽ khó kiểm toán.

## 9. Ghi nhận query transformation và retrieval configuration

Các bước pre-retrieval cũng cần version:

- Query compression/rewrite/translation prompt.
- Multi-query expander prompt và số variants.
- Query decomposition strategy.
- Router version và source selection policy.
- Retriever implementation và cấu hình.
- TopK, similarity threshold và metadata filter policy.
- Hybrid search weights hoặc fusion algorithm.
- Reranker model/prompt/version.
- Document filter và post-processing policy.

Đối với mỗi request, nên ghi các stage thực sự được chạy và stage bị bỏ qua. Nếu pipeline có conditional routing, manifest chỉ mô tả cấu hình chung là chưa đủ; trace cần ghi nhánh thực tế.

Không lưu raw user query vào metric label. Nếu cần điều tra nội dung query, lưu trong event store được kiểm soát quyền, có redaction và retention policy. Trace attribute nên ưu tiên stage name, source type và version; ID request-specific thuộc high-cardinality trace/log context.

## 10. Ghi nhận prompt template và nội dung prompt

Prompt là một artifact có ảnh hưởng lớn tới hành vi model. Một thay đổi nhỏ ở system instruction, cách đánh dấu context hoặc quy tắc citation có thể làm kết quả khác đi.

Nên version hóa riêng:

- System prompt.
- Answer prompt template.
- Query rewrite prompt.
- Multi-query prompt.
- Reranker/evaluator prompt.
- Prompt cho tool selection hoặc structured output nếu có.

Với mỗi template, lưu:

- Prompt ID và version có ý nghĩa.
- Hash nội dung template đã chuẩn hóa.
- Git commit hoặc artifact location.
- Schema của biến đầu vào.
- Ngày phát hành và người/phê duyệt nếu quy trình yêu cầu.
- Model family hoặc capability mà template đã được đánh giá.

Không nhất thiết lưu toàn bộ rendered prompt cho mọi request. Prompt runtime có thể chứa PII, lịch sử hội thoại hoặc tài liệu nội bộ. Thông thường, nên lưu template version/hash và các metadata không nhạy cảm; chỉ lưu rendered prompt khi có nhu cầu điều tra cụ thể, có kiểm soát quyền, redaction và thời hạn lưu.

Hash của template không đại diện cho prompt runtime nếu nội dung động thay đổi. Nếu cần xác minh một lần gọi, có thể ghi template hash và hash của rendered prompt đã canonicalize trong kho log được bảo vệ; không đưa hash per-request vào metric label.

## 11. Ghi nhận phiên bản pipeline và dependency

Pipeline version mô tả cách các stage được ghép và thứ tự thực thi. Cùng một tập module nhưng đổi thứ tự advisor, bật thêm reranker hoặc đổi fallback policy có thể tạo hành vi khác.

Nên ghi:

- Pipeline ID/version.
- Build version và Git commit của ứng dụng.
- Spring Boot và Spring AI BOM/dependency versions.
- Phiên bản adapter vector store và provider SDK.
- Danh sách stage cùng thứ tự.
- Feature flags đã resolve cho request.
- Timeout, retry, concurrency và fallback configuration.
- Tool schema hoặc function definitions nếu model có thể gọi tool.
- Authorization/citation/safety policy version.

Đối với ứng dụng có nhiều pipeline, không dùng một pipeline version chung nếu mỗi route có flow khác nhau. Ghi pipeline ID cụ thể theo request. Nếu feature flag thay đổi đường đi, lưu giá trị đã resolve hoặc một config fingerprint có thể truy nguyên.

Build version và pipeline version không nhất thiết giống nhau. Một build có thể chạy nhiều pipeline configuration; một pipeline version có thể được đóng gói trong nhiều build. Ghi cả hai khi chúng có thể thay đổi độc lập.

## 12. Liên kết manifest với request và trace

Manifest chỉ hữu ích khi có thể liên kết với request đã tạo câu trả lời. Mỗi request nên có:

- Request ID hoặc interaction ID.
- Trace ID và span ID.
- Runtime manifest ID.
- Pipeline ID/version.
- Thời điểm bắt đầu/kết thúc.
- Stage outcomes và lỗi.
- Evidence references đã được chọn.
- Model usage và response metadata phù hợp.

Một cấu trúc event nội bộ có thể như sau:

~~~json
{
  "request_id": "req-01JXYZ",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "runtime_manifest_id": "rag-runtime-2026-11-28-004",
  "pipeline_version": "rag-flow-v8",
  "index_generation": "rag-index-0042",
  "prompt_versions": {
    "system": "system-v11",
    "answer": "answer-v14",
    "rewrite": "rewrite-v5"
  },
  "evidence": [
    {
      "document_id": "refund-policy",
      "document_version": "v3",
      "chunk_id": "refund-policy-v3-08"
    }
  ]
}
~~~

Đây là schema minh họa do ứng dụng quản lý. Không đưa nội dung câu hỏi, câu trả lời hoặc tài liệu nhạy cảm vào event nếu không cần thiết. Evidence references cần tuân theo ACL; người xem trace không mặc nhiên được quyền mở tài liệu nguồn.

Manifest có thể được tạo ở thời điểm deploy và dùng lại cho nhiều request. Nhưng mỗi request vẫn phải ghi manifest ID cùng các lựa chọn runtime riêng như route, model fallback hoặc feature flag nếu những giá trị đó thay đổi.

## 13. Instrument pipeline bằng Micrometer Observation

Spring AI tích hợp observability với Micrometer cho các thành phần như ChatClient, ChatModel, EmbeddingModel và VectorStore. Những observation này giúp theo dõi thời gian, token usage và các thao tác model/vector store được instrument theo phiên bản thư viện.

Ứng dụng có thể bổ sung observation cho toàn pipeline hoặc các stage nghiệp vụ để gắn version và liên kết trace. Ví dụ dưới đây dùng API Micrometer Observation; đây là instrumentation do ứng dụng thêm, không phải một API manifest riêng của Spring AI:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

class RagPipelineObserver {

    private final ObservationRegistry observationRegistry;

    RagPipelineObserver(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    <T> T observe(
            RuntimeManifest manifest,
            String stage,
            java.util.function.Supplier<T> operation) {

        return Observation.createNotStarted(
                "rag.pipeline.stage",
                observationRegistry)
            .lowCardinalityKeyValue("rag.stage", stage)
            .lowCardinalityKeyValue(
                "rag.model.family",
                manifest.chatModelFamily())
            .highCardinalityKeyValue(
                "rag.manifest.id",
                manifest.manifestId())
            .highCardinalityKeyValue(
                "rag.pipeline.version",
                manifest.pipelineVersion())
            .observe(operation::get);
    }
}
~~~

RuntimeManifest và các accessor trong ví dụ là kiểu ứng dụng tự định nghĩa. Chỉ dùng low-cardinality tags cho các giá trị có tập hữu hạn, ổn định như stage hoặc model family. Manifest ID, commit SHA, index generation và request ID thường có cardinality cao; đưa chúng vào trace/span attributes hoặc event store thay vì metric labels.

Nếu Spring AI đã tạo observation cho ChatClient hoặc VectorStore, không cần tạo một metric trùng lặp cho cùng một thao tác chỉ để có thêm số liệu. Có thể thêm parent span hoặc metadata ứng dụng để kết nối observation framework với manifest. Kiểm tra tên observation và convention đúng với phiên bản Spring AI đang dùng.

## 14. Ví dụ manifest record trong Java

Ứng dụng có thể dùng record bất biến để biểu diễn phiên bản đã resolve:

~~~java
import java.time.Instant;

record ModelVersion(
    String provider,
    String modelId,
    String deploymentId,
    String revision,
    String apiVersion
) {}

record IndexVersion(
    String corpusSnapshot,
    String indexGeneration,
    String collection,
    String embeddingModelRevision,
    String chunkerVersion
) {}

record PromptVersion(
    String templateId,
    String version,
    String sha256
) {}

record RuntimeManifest(
    String manifestId,
    Instant createdAt,
    String applicationBuild,
    String pipelineVersion,
    ModelVersion chatModel,
    ModelVersion embeddingModel,
    IndexVersion index,
    PromptVersion systemPrompt,
    PromptVersion answerPrompt
) {}
~~~

Đây là mô hình dữ liệu ứng dụng, không phải class Spring AI. Có thể mở rộng thêm query transformer, reranker, policy và dependency version. Khi tạo manifest, cần resolve alias thành target version nếu có thể và kiểm tra trường bắt buộc trước khi cho request chạy.

Manifest nên được serialize theo schema có version. Khi thêm field mới, cần tương thích ngược hoặc có migration rõ ràng để công cụ phân tích lịch sử vẫn đọc được manifest cũ.

## 15. Gắn manifest với kết quả và evidence provenance

Một câu trả lời nên liên kết tới:

1. Runtime manifest.
2. Trace của request.
3. Danh sách document/chunk thực sự được đưa vào context.
4. Phiên bản nguồn và vị trí evidence.
5. Model response metadata và token usage.
6. Evaluation result nếu request được đánh giá.

Không chỉ lưu danh sách document đã được retrieval trả về. Cần phân biệt:

- Candidate documents: toàn bộ kết quả retriever.
- Selected evidence: tài liệu được giữ sau merge, rerank và context selection.
- Prompt context: phần nội dung thực tế được đưa vào model.
- Cited evidence: nguồn được model hoặc ứng dụng dẫn trong câu trả lời.

Các tập này có thể khác nhau. Một document được retrieval trả về nhưng bị loại trước generation không thể được xem là evidence đã hỗ trợ câu trả lời. Nếu model dẫn nguồn mà không có trong selected evidence, citation validator cần phát hiện.

Với mỗi evidence, lưu ID, version, chunk ID, source location và content hash nếu policy cho phép. Không cần lưu bản sao toàn bộ nội dung trong trace; có thể lưu reference tới kho tài liệu được bảo vệ.

## 16. Version hóa index theo kiểu immutable generation

Một cách triển khai an toàn là tạo index generation mới thay vì ghi đè index đang phục vụ:

~~~mermaid
flowchart TD
    A[Corpus snapshot N] --> B[Ingestion pipeline v4]
    B --> C[Embedding model r5]
    C --> D[Index generation 0042]
    D --> E[Validation: retrieval + ACL + quality]
    E -->|Pass| F[Promote alias current -> 0042]
    E -->|Fail| G[Keep previous generation]
    F --> H[Requests record generation 0042]
~~~

Quy trình:

1. Chụp corpus snapshot và ghi source version.
2. Chạy ingestion bằng reader/chunker/embedding version đã chọn.
3. Tạo index generation mới với ID duy nhất.
4. Kiểm tra dimension, document count, metadata và ACL.
5. Chạy golden retrieval tests và so sánh với index đang hoạt động.
6. Promote alias hoặc route sang generation mới khi đạt tiêu chí.
7. Giữ generation cũ trong thời gian rollback theo retention policy.
8. Ghi index generation đã resolve vào manifest của request.

Nếu backend chỉ hỗ trợ cập nhật in-place, cần có snapshot/backup hoặc ingestion manifest đủ chi tiết để khôi phục. Không ghi alias current làm version duy nhất.

## 17. Replay và khả năng tái hiện request

Ghi version giúp tái hiện gần đúng một request nếu còn đủ artifact:

- Runtime manifest và pipeline configuration.
- Prompt templates đúng version.
- Corpus/index snapshot hoặc evidence đã lưu.
- Query và conversation context được phép sử dụng.
- Model revision và generation parameters.
- Tool outputs hoặc external API responses nếu có.
- Provider response metadata.

Replay có thể vẫn khác do model sampling, provider infrastructure, hidden system changes, thời gian hiện tại, dữ liệu ngoài hoặc tool side effects. Vì vậy, phân biệt:

- **Trace reconstruction:** hiểu lại các bước đã xảy ra dựa trên trace và event.
- **Deterministic replay:** chạy lại cho kết quả giống hệt; chỉ khả thi khi mọi dependency có tính xác định và được đóng băng.
- **Approximate replay:** chạy lại với cùng artifact/version đã biết để so sánh hành vi gần đúng.

Không tuyên bố hệ thống có thể tái tạo chính xác output chỉ vì đã lưu model name và prompt version. Nếu provider không cho pin revision, cần ghi rõ giới hạn đó.

## 18. Cache key phải bao gồm version liên quan

Cache có thể trả kết quả cũ dù code đã cập nhật nếu key không phản ánh version. Ví dụ, cache answer chỉ theo query có thể trả câu trả lời dựa trên prompt hoặc corpus cũ.

Cache key nên bao gồm các yếu tố phù hợp:

| Cache | Các yếu tố nên có trong key |
|---|---|
| Query rewrite | Query, relevant history fingerprint, rewrite prompt version, model revision, language |
| Query embedding | Canonical query, embedding model revision, dimension và preprocessing version |
| Retrieval result | Query/embedding fingerprint, tenant/ACL scope, filter policy, index generation, retrieval config |
| Context assembly | Selected evidence IDs/versions, context policy version, token budget |
| Final answer | Query/history, evidence fingerprint, prompt version, model revision, generation parameters và policy |

Không phải cache nào cũng cần toàn bộ các trường trên, nhưng key phải phản ánh mọi yếu tố làm thay đổi kết quả. Cache chứa dữ liệu theo tenant phải phân vùng đúng quyền. Khi index, prompt, model hoặc policy đổi, cần invalidation hoặc namespace mới.

## 19. So sánh hai lần chạy để tìm regression

Khi câu trả lời thay đổi, có thể so sánh manifest theo thứ tự:

1. Build và dependency version có thay đổi không?
2. Chat model provider/revision/parameters có thay đổi không?
3. Embedding model hoặc preprocessing có thay đổi không?
4. Corpus snapshot hoặc index generation có thay đổi không?
5. Chunker, metadata schema hoặc ingestion pipeline có thay đổi không?
6. Query rewrite, topK, threshold, filter, fusion hoặc reranker có thay đổi không?
7. Prompt template hoặc prompt hash có thay đổi không?
8. Feature flag, timeout, fallback hoặc policy có thay đổi không?
9. Evidence candidates, selected context và cited evidence khác nhau ở đâu?
10. Evaluation score và latency/cost thay đổi như thế nào?

Nếu manifest khác nhau ở nhiều thành phần cùng lúc, không thể quy nguyên nhân cho một thay đổi duy nhất. Nên triển khai thay đổi theo từng nhóm, giữ baseline và dùng evaluation dataset để đo tác động.

Một báo cáo diff nên hiển thị cả thay đổi cấu hình và thay đổi evidence. Chỉ thấy prompt-v13 khác prompt-v12 chưa cho biết câu trả lời thay đổi do prompt hay vì index generation cũng vừa được rebuild.

## 20. Ghi version mà không làm lộ dữ liệu

Manifest và trace có thể chứa thông tin nhạy cảm gián tiếp như tenant ID, tên collection, source ID hoặc tên deployment nội bộ. Cần thiết kế quyền và retention:

- Không ghi API key, token, secret hoặc credential.
- Không đưa raw prompt, history, completion hoặc document content vào metric.
- Không dùng PII hoặc tenant ID làm metric tag.
- Dùng opaque identifier hoặc pseudonymous key khi cần liên kết.
- Giới hạn quyền đọc manifest, trace và evidence reference.
- Kiểm tra ACL khi người vận hành mở tài liệu nguồn.
- Redact dữ liệu nhạy cảm trước khi gửi trace ra hệ thống quan sát bên ngoài.
- Đặt retention phù hợp cho trace, event và artifact.

Hash không tự động làm dữ liệu trở nên vô danh. Nếu nội dung đầu vào có entropy thấp, hash có thể bị dò ngược bằng cách thử giá trị. Không dùng hash thay cho cơ chế bảo vệ dữ liệu hoặc phân quyền.

## 21. Kiểm thử tính đầy đủ của manifest

Manifest cần được kiểm tra như một hợp đồng. Có thể tạo unit test để bảo đảm mỗi pipeline request ghi đủ các trường bắt buộc:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.api.Test;

class RuntimeManifestValidatorTest {

    @Test
    void requiresResolvedModelIndexAndPromptVersions() {
        RuntimeManifest manifest = testManifest();

        assertNotNull(manifest.manifestId());
        assertFalse(manifest.manifestId().isBlank());
        assertNotNull(manifest.chatModel());
        assertNotNull(manifest.embeddingModel());
        assertNotNull(manifest.index());
        assertNotNull(manifest.systemPrompt());
        assertNotNull(manifest.answerPrompt());
        assertFalse(manifest.pipelineVersion().isBlank());
    }
}
~~~

Đây là ví dụ test cho schema nội bộ. Trong thực tế, validator cần kiểm tra cả revision unknown có được biểu diễn rõ ràng không, hash đúng format, manifest ID không bị tái sử dụng và mọi request event đều tham chiếu tới manifest tồn tại.

Integration test nên xác minh manifest thực tế của request khớp với model/index/prompt được gọi. Nếu request dùng fallback model, event phải ghi model fallback thay vì model mặc định ban đầu.

## 22. Những lỗi thường gặp

- **Chỉ ghi tên model:** alias có thể đổi revision mà log không nhận ra.
- **Chỉ ghi tên collection:** không xác định được index generation hoặc corpus snapshot.
- **Không version hóa prompt:** khó giải thích thay đổi hành vi sau khi chỉnh instruction.
- **Không ghi chunker config:** cùng tài liệu nhưng context retrieval thay đổi mà không có dấu vết.
- **Ghi manifest mặc định thay vì giá trị đã resolve:** bỏ sót route, fallback hoặc feature flag theo request.
- **Ghi alias nhưng không ghi target:** không biết request đã dùng artifact nào.
- **Sửa manifest cũ:** làm mất lịch sử và khiến trace cũ trỏ tới cấu hình mới.
- **Dùng version làm metric tag không giới hạn:** tạo high cardinality và tăng chi phí telemetry.
- **Lưu toàn bộ prompt vào log:** có thể làm lộ PII và tài liệu nội bộ.
- **Không liên kết evidence:** biết version pipeline nhưng không biết tài liệu nào đã hỗ trợ câu trả lời.
- **Tưởng versioning bảo đảm deterministic replay:** provider hoặc dữ liệu ngoài vẫn có thể thay đổi.
- **Không version hóa evaluator/rubric:** so sánh điểm giữa hai lần chạy không còn cùng thang đo.

## 23. Quy trình triển khai trong Spring AI RAG

Khi thiết kế version tracking cho pipeline RAG, hãy thực hiện theo trình tự:

1. Liệt kê các thành phần ảnh hưởng kết quả: app build, model, embedding, corpus, index, chunker, query transformer, retriever, reranker, prompt và policy.
2. Xác định version/identifier bất biến cho từng artifact; không dùng alias mutable làm định danh duy nhất.
3. Tạo schema RuntimeManifest có version và validate trước khi pipeline nhận request.
4. Resolve model deployment, index generation, prompt version và feature flags theo request thực tế.
5. Tạo manifest khi deploy hoặc khi cấu hình pipeline thay đổi; lưu immutable artifact.
6. Gắn manifest ID, request ID và trace ID vào event của mỗi request.
7. Ghi stage outcomes, provider metadata, token usage và evidence references ở mức cần thiết.
8. Dùng Micrometer Observation và tracing để liên kết ChatClient, ChatModel, EmbeddingModel, VectorStore với stage nghiệp vụ.
9. Phân biệt metric low-cardinality với trace attributes/high-cardinality event data.
10. Version hóa corpus snapshot, index generation, prompt template, model revision và pipeline configuration.
11. Tạo index generation mới, đánh giá và promote có kiểm soát; giữ khả năng rollback.
12. Kiểm thử manifest completeness, evidence provenance, cache invalidation và fallback model tracking.
13. So sánh manifest cùng evidence giữa các lần chạy khi điều tra regression.
14. Bảo vệ trace, manifest và source references bằng ACL, redaction và retention policy.

Trong Spring AI, các observation của framework cung cấp dấu vết cho những lời gọi model và vector store mà framework quản lý. Runtime manifest của ứng dụng bổ sung phần lịch sử phiên bản và quyết định nghiệp vụ mà framework không thể tự suy ra. Khi mỗi câu trả lời được liên kết với model revision, index generation, prompt version, pipeline version và evidence thực tế, đội ngũ có thể giải thích thay đổi, so sánh chất lượng và rollback có cơ sở.

## 24. Tự kiểm tra

1. Vì sao ghi alias model hoặc tên collection chưa đủ để truy nguyên một câu trả lời?
2. Runtime manifest cần mô tả những nhóm phiên bản nào?
3. Corpus snapshot và index generation khác nhau như thế nào?
4. Vì sao cần ghi embedding model revision cùng dimension và preprocessing?
5. Những prompt nào nên được version hóa trong một pipeline RAG?
6. Vì sao phải ghi feature flag và model fallback đã resolve theo từng request?
7. Metric label và trace attribute khác nhau thế nào về cardinality?
8. Vì sao evidence provenance cần phân biệt candidate, selected context và cited evidence?
9. Version tracking hỗ trợ replay đến mức nào và giới hạn ở đâu?
10. Những trường nào nên có trong cache key khi prompt, model hoặc index thay đổi?
11. Làm thế nào để version hóa index mà vẫn có khả năng rollback?
12. Cần bảo vệ dữ liệu nào trong manifest, trace và evidence references?
