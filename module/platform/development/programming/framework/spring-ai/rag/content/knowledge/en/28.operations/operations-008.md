# Quay lại phiên bản pipeline và đối chiếu chất lượng sau triển khai

Một thay đổi trong pipeline RAG có thể làm hệ thống nhanh hơn nhưng giảm recall, cải thiện retrieval nhưng khiến citation sai phiên bản, hoặc giữ nguyên chất lượng offline nhưng gây lỗi khi chạy với dữ liệu production. Khi sự cố xảy ra, đội vận hành cần biết chính xác phiên bản nào đang phục vụ, có thể quay về cấu hình đã hoạt động trước đó hay không và làm thế nào xác nhận chất lượng sau rollback.

Rollback RAG phức tạp hơn việc chỉ khôi phục một bản build ứng dụng. Kết quả phụ thuộc đồng thời vào mã ứng dụng, prompt, model, embedding, parser, chunker, vector index, metadata schema, retriever, reranker, context budget và chính sách truy cập. Nếu chỉ rollback code trong khi vector index đã được tạo bằng embedding model hoặc dimension mới, phiên bản cũ có thể không đọc được dữ liệu. Nếu khôi phục được dịch vụ nhưng không chạy lại tập kiểm chứng, nhóm vận hành cũng chưa biết chất lượng đã trở về mức an toàn hay chưa.

Bài học thuộc chương **Vận hành** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Quản lý phiên bản pipeline RAG như một tập hợp artifact có quan hệ tương thích.
- Lưu manifest để tái tạo cấu hình đã triển khai.
- Phân biệt rollback ứng dụng, rollback cấu hình và rollback dữ liệu/index.
- Chọn chiến lược blue-green, canary hoặc version routing phù hợp.
- Chuẩn bị điều kiện tương thích giữa embedding model, dimension, schema và vector index.
- Xác định trigger, quyền quyết định và quy trình rollback.
- Replay cùng tập kiểm chứng trước và sau triển khai để đối chiếu retrieval, citation và answer quality.
- Xác minh chất lượng sau rollback bằng benchmark, smoke test và metric production.
- Lưu audit trail, kiểm soát thay đổi và bảo vệ dữ liệu trong quá trình vận hành.

## 1. Vì sao pipeline RAG cần rollback có kiểm soát?

Một pipeline RAG không phải một model duy nhất. Ví dụ một request có thể đi qua:

```text
HTTP request
  -> query transformation
  -> query embedding
  -> vector retrieval + metadata filter
  -> deduplication / reranking
  -> context selection
  -> prompt assembly
  -> chat model generation
  -> citation validation
  -> response
```

Chất lượng có thể thay đổi khi một thành phần được cập nhật:

- Embedding model mới tạo vector có phân phối khác, làm thay đổi thứ hạng retrieval.
- Chunker mới thay đổi ranh giới chunk và ID evidence, khiến citation cũ không còn trỏ đúng đoạn.
- Parser mới trích xuất bảng hoặc số trang khác trước.
- Vector index được rebuild với dimension hoặc distance metric khác.
- Reranker mới đẩy các đoạn có vẻ liên quan lên trước nhưng làm mất ngoại lệ.
- Prompt mới khiến model khẳng định mạnh hơn mức bằng chứng hỗ trợ.
- Model generation mới thay đổi cách diễn đạt, output schema hoặc cách tham chiếu citation.
- Metadata filter hoặc ACL thay đổi làm kết quả retrieval khác đi.

Khi triển khai một thay đổi, cần có khả năng trả lời ba câu hỏi: phiên bản nào đã chạy, thành phần nào đã thay đổi và phiên bản trước có thể phục hồi an toàn đến mức nào. Một release chỉ được xem là có thể rollback khi các artifact và dữ liệu phụ thuộc đã được chuẩn bị tương thích.

## 2. Phiên bản pipeline là một manifest, không chỉ là số release

Nên gán một `pipelineVersion` cho tập cấu hình đã được kiểm thử cùng nhau. Manifest cần ghi những thành phần ảnh hưởng kết quả:

| Thành phần | Thông tin cần ghi |
|---|---|
| Application | Git commit, build ID, artifact digest |
| Prompt | Prompt ID, version hoặc checksum |
| Chat model | Provider, model ID, deployment/version, parameters |
| Embedding | Provider, model ID, dimension, preprocessing version |
| Parser | Parser name và version |
| Chunker | Strategy, chunk size, overlap và version |
| Vector store | Backend, schema/collection, dimension, distance metric, index config |
| Retriever | topK, threshold, filter policy và query transformation |
| Reranker | Model/version, candidate count, scoring policy |
| Context | Token budget, document selection và ordering policy |
| Citation | Evidence ID format, source resolver và validation rules |
| Security | ACL policy version, tenant filter và data classification rules |
| Evaluation | Dataset version, corpus snapshot và quality gate version |

Không nhất thiết mọi thành phần phải đổi cùng lúc. Manifest ghi lại chính xác thành phần nào được dùng trong một pipeline release, giúp phân biệt thay đổi ứng dụng với thay đổi dữ liệu hoặc model provider.

Ví dụ manifest YAML do ứng dụng quản lý:

```yaml
pipelineVersion: rag-2026-11-28.3
createdAt: "2026-11-28T08:30:00Z"
application:
  buildId: "build-8421"
  gitCommit: "8f3a1c2"
prompt:
  id: "policy-answer"
  version: "v12"
  checksum: "sha256:..."
chatModel:
  provider: "provider-a"
  model: "chat-model-x"
  parameters:
    temperature: 0.1
    maxOutputTokens: 900
embedding:
  provider: "provider-a"
  model: "embedding-model-y"
  dimension: 1536
  preprocessingVersion: "text-normalizer-v3"
ingestion:
  parserVersion: "pdf-parser-v4"
  chunkerVersion: "semantic-chunker-v6"
vectorStore:
  backend: "pgvector"
  collection: "rag_chunks_v6"
  schemaVersion: "12"
  dimension: 1536
  distance: "COSINE_DISTANCE"
retrieval:
  topK: 20
  scoreThreshold: 0.35
  filterPolicyVersion: "tenant-acl-v5"
reranker:
  model: "reranker-v3"
  candidateCount: 20
context:
  maxTokens: 8000
  selectionPolicy: "source-aware-v2"
citation:
  resolverVersion: "citation-resolver-v4"
  validationPolicy: "claim-support-v3"
evaluation:
  datasetVersion: "rag-golden-v9"
  corpusSnapshot: "corpus-2026-11-27"
```

Các giá trị trong manifest chỉ minh họa. Secret, API key, password và signed URL không được lưu trong manifest. Chỉ lưu tên secret reference hoặc cấu hình không nhạy cảm cần thiết để tái tạo release.

## 3. Phân biệt application version, pipeline version và corpus version

Ba phiên bản có vòng đời khác nhau:

| Version | Đại diện cho | Ví dụ thay đổi |
|---|---|---|
| Application version | Mã ứng dụng, API và orchestration | Sửa controller, retry, tool loop |
| Pipeline version | Cấu hình các thành phần RAG phối hợp | Đổi prompt, topK, reranker hoặc model |
| Corpus/index version | Snapshot tài liệu, chunk và vector index | Re-ingest tài liệu, đổi chunker hoặc embedding |

Một application build mới có thể tiếp tục dùng pipeline và corpus version cũ. Ngược lại, corpus có thể được cập nhật độc lập nếu schema và embedding tương thích. Nếu chỉ ghi application version, nhóm vận hành sẽ không biết model hoặc index nào đã tạo ra kết quả.

Mỗi request nên ghi nhận `pipelineVersion` và `corpusVersion` thực sự được dùng. Với rollout có nhiều phiên bản đồng thời, không suy ra version từ release mới nhất; lấy từ route hoặc deployment context của request.

## 4. Tạo snapshot có thể khôi phục

Trước khi triển khai, lưu các artifact cần để quay lại:

- Manifest pipeline và checksum.
- Application image hoặc package bất biến.
- Prompt version trước đó.
- Model/provider deployment identifier nếu provider hỗ trợ pin version.
- Vector collection/index cũ hoặc khả năng tái tạo từ snapshot dữ liệu.
- Schema/migration version và cách tương thích ngược.
- Evaluation dataset và corpus snapshot dùng làm baseline.
- Cấu hình feature flag, routing và ngưỡng cảnh báo.
- Runbook rollback cùng người có quyền thực hiện.

Không coi một file cấu hình trong branch Git là snapshot đầy đủ nếu nó tham chiếu model alias có thể tự thay đổi, collection đã bị xóa hoặc prompt được cập nhật tại một kho riêng.

Snapshot cần có thời hạn lưu và quyền truy cập phù hợp. Với tài liệu có dữ liệu cá nhân hoặc nhạy cảm, việc giữ corpus snapshot phải tuân theo retention policy, quyền xóa và yêu cầu pháp lý của tổ chức.

## 5. Rollback không phải lúc nào cũng là quay lui dữ liệu

Có thể chia rollback thành các loại:

| Loại | Hành động | Rủi ro chính |
|---|---|---|
| Application rollback | Chạy lại build ứng dụng trước | API/configuration incompatibility |
| Prompt rollback | Trỏ về prompt version trước | Prompt schema có thể không tương thích output mới |
| Model/config rollback | Chọn model deployment và parameters trước | Provider có thể không còn phục vụ model cũ |
| Retrieval config rollback | Khôi phục topK, threshold, filter hoặc reranker config | Có thể lệch với index/corpus hiện tại |
| Index rollback | Chuyển traffic về collection/index cũ | Snapshot cũ có thể thiếu tài liệu mới |
| Ingestion rollback | Phục hồi chunk/source snapshot hoặc chạy lại ingestion | Có thể mất cập nhật mới hoặc làm sai citation ID |
| Schema rollback | Hạ schema database | Migration có thể không đảo ngược an toàn |

Rollback an toàn thường ưu tiên chuyển traffic về một pipeline/index version đã được giữ nguyên, thay vì cố sửa ngược dữ liệu đang hoạt động. Không chạy destructive migration hoặc xóa index cũ ngay sau release nếu còn khả năng cần quay lại.

## 6. Tương thích giữa embedding model và vector index

Đây là một trong các phụ thuộc quan trọng nhất. Query vector phải tương thích với vector tài liệu đã lưu:

- Cùng dimension.
- Cùng embedding model/version hoặc model đã được chứng minh tương thích.
- Cùng preprocessing và normalization policy.
- Cùng cách xử lý ngôn ngữ, tokenization và truncation ở mức phù hợp.
- Distance metric và index config phù hợp với vector representation.

Không thể đổi query embedding model rồi dùng ngay vector cũ chỉ vì dimension giống nhau. Hai model cùng tạo vector 1536 chiều vẫn có thể nằm trong hai không gian embedding khác nhau. Similarity giữa query vector mới và document vector cũ có thể mất ý nghĩa.

Nếu đổi embedding model, thường cần tạo collection/index mới và re-embed corpus. Có thể giữ hai index song song để rollback hoặc so sánh chất lượng trước khi chuyển traffic.

## 7. Chiến lược giữ hai index song song

Với thay đổi embedding, parser hoặc chunker có ảnh hưởng lớn, có thể triển khai blue-green index:

```mermaid
flowchart TD
    S[Source snapshot] --> I1[Ingestion pipeline v5]
    S --> I2[Ingestion pipeline v6]
    I1 --> V1[Vector index v5]
    I2 --> V2[Vector index v6]
    R[Request router] -->|stable traffic| V1
    R -->|canary traffic| V2
    V1 --> A[Answer pipeline v5]
    V2 --> B[Answer pipeline v6]
    A --> C[Quality and latency comparison]
    B --> C
    C --> D{Quality gate}
    D -->|Pass| E[Promote v6]
    D -->|Fail| F[Keep v5 / rollback]
```

Hai index nên có collection hoặc namespace riêng. Không ghi vector của hai embedding model vào cùng một vector column nếu dimension hoặc không gian embedding khác nhau. Router chọn index phù hợp với pipeline version.

Ưu điểm là rollback có thể chỉ cần chuyển route về index cũ. Đổi lại, storage và ingestion cost tăng trong thời gian chạy song song; cần có chính sách đồng bộ cập nhật tài liệu giữa hai index.

## 8. Đồng bộ tài liệu khi chạy blue-green

Nếu corpus tiếp tục thay đổi trong thời gian build index mới, index cũ và mới có thể lệch nhau. Có thể chọn một trong các chiến lược:

1. **Snapshot cutover:** đóng băng corpus snapshot, build index mới từ snapshot đó, kiểm thử rồi chuyển traffic. Sau cutover, tiếp tục ingest thay đổi mới.
2. **Dual write:** mỗi thay đổi nguồn được ghi vào cả index cũ và mới trong thời gian chuyển tiếp.
3. **Change log replay:** build index mới từ snapshot, sau đó phát lại các event ingestion phát sinh kể từ snapshot.
4. **Read shadow:** giữ index cũ phục vụ người dùng, chạy query trên index mới ở chế độ shadow để so sánh nhưng không trả kết quả mới cho user.

Mỗi cách có tradeoff. Dual write có thể tạo trạng thái một index thành công, một index thất bại; cần retry và reconciliation. Change log cần event có ID idempotent. Snapshot cutover đơn giản nhưng có thể tạo khoảng trễ dữ liệu.

Không xóa index cũ cho đến khi:

- Pipeline mới vượt quality gate.
- Đã xác minh corpus freshness và số lượng document.
- Không còn request đang sử dụng version cũ.
- Thời hạn rollback theo vận hành đã qua.
- Snapshot cũ được lưu hoặc hết hạn theo retention policy.

## 9. Triển khai canary cho pipeline RAG

Canary đưa một phần traffic nhỏ qua pipeline mới trước khi tăng dần. Ví dụ:

| Giai đoạn | Tỷ lệ traffic mới | Điều kiện chuyển bước |
|---|---:|---|
| Shadow | 0% response mới; chạy so sánh nền | Không gây ảnh hưởng user, dữ liệu so sánh đủ |
| Canary 1 | 1–5% | Error, latency, citation và quality trong ngưỡng |
| Canary 2 | 10–25% | Không có regression theo nhóm câu hỏi/tenant |
| Expansion | 50% | Metrics ổn định trong cửa sổ quan sát |
| Full rollout | 100% | Quality gate và operational SLO đều đạt |

Tỷ lệ và thời gian quan sát cần phù hợp lưu lượng. Với lượng request thấp, 5% traffic có thể không tạo đủ mẫu để kết luận. Khi đó nên kết hợp replay benchmark và shadow evaluation thay vì chỉ nhìn phần trăm traffic.

Canary routing phải giữ sticky assignment nếu muốn so sánh các lượt tiếp theo của cùng conversation. Nếu một conversation luân phiên giữa hai pipeline, khác biệt prompt/history có thể gây kết quả khó diễn giải. Tuy nhiên, sticky routing không được vượt qua quyền hoặc tenant boundary.

## 10. Shadow traffic và giới hạn của phép so sánh

Shadow mode gửi bản sao request đến pipeline mới nhưng chỉ pipeline hiện tại trả lời người dùng. Kết quả shadow được dùng để so sánh:

- Candidate retrieval và thứ hạng.
- Citation ID và source/version.
- Answer quality trên các case có ground truth.
- Latency và token usage.
- Lỗi, timeout và độ ổn định.

Shadow request vẫn tiêu thụ tài nguyên và có thể phát sinh chi phí model. Cần giới hạn tỷ lệ, loại bỏ dữ liệu nhạy cảm không cần thiết và tránh thực hiện tool có side effect. Với Agentic RAG, tool trong shadow chỉ nên là read-only hoặc dùng môi trường cô lập.

Không so sánh hai answer bằng exact string nếu model có thể diễn đạt khác nhau. So sánh claim, evidence, citation, status và correctness theo rubric. Đảm bảo hai pipeline nhận cùng câu hỏi, cùng corpus snapshot và cùng quyền dữ liệu.

## 11. Quality gate trước khi promote

Không nên promote pipeline mới chỉ vì latency tốt hơn hoặc error rate thấp. Quality gate cần bao gồm:

| Nhóm | Chỉ số/điều kiện |
|---|---|
| Retrieval | Recall@k, MRR/nDCG, empty retrieval rate |
| Evidence | Evidence coverage, source/version correctness |
| Citation | Membership, source resolution, location validity, claim support, coverage |
| Answer | Correctness, faithfulness, relevance, completeness |
| Abstention | Unsupported answer rate và over-abstention rate |
| Conflict | Conflict detection và false resolution rate |
| Performance | p50/p95/p99, TTFT, throughput, timeout |
| Cost | Cost/request, embedding/rerank/generation usage |
| Security | Tenant isolation, ACL, data leakage và prompt injection checks |

Ngưỡng cụ thể phải do chủ sở hữu sản phẩm và nghiệp vụ xác định theo mức rủi ro. Không dùng một ngưỡng chung cho mọi loại câu hỏi. Câu hỏi chính sách hoặc quyền lợi có thể yêu cầu citation support và source validity cao hơn câu hỏi khám phá nội dung.

### 11.1. Ví dụ quality gate

Một gate minh họa có thể yêu cầu:

- Recall@5 không giảm quá 1 điểm phần trăm so với baseline.
- Citation membership và source/version validity đạt 100% trên benchmark bắt buộc.
- Claim support rate không giảm quá ngưỡng đã phê duyệt.
- Unsupported answer rate không tăng.
- p95 latency không vượt SLO.
- Cost/request không vượt ngân sách release.
- Không có lỗi tenant isolation hoặc citation ngoài quyền.

Đây là ví dụ về cách định nghĩa gate, không phải ngưỡng mặc định. Với sự cố bảo mật, một vi phạm có thể đủ để dừng rollout dù tỷ lệ tổng rất thấp.

## 12. Xác định trigger rollback

Rollback cần trigger đo được và có người chịu trách nhiệm. Có thể chia:

**Trigger kỹ thuật:**

- Error rate hoặc timeout vượt SLO.
- Vector store không truy cập được hoặc query lỗi dimension/schema.
- Model/provider lỗi liên tục hoặc rate limit nghiêm trọng.
- Application crash, memory pressure hoặc connection pool cạn.
- Migration gây lỗi đọc/ghi hoặc mất khả năng phục vụ.

**Trigger chất lượng:**

- Recall@k hoặc nDCG giảm vượt quality gate.
- Citation source/version/location invalid tăng.
- Claim support giảm hoặc unsupported answer rate tăng.
- Tỷ lệ abstention hoặc conflict resolution thay đổi bất thường.
- Một nhóm tenant, tài liệu hoặc loại câu hỏi có regression nghiêm trọng.

**Trigger bảo mật:**

- Có retrieval hoặc citation vượt tenant/ACL.
- Prompt hoặc document injection dẫn đến hành vi không được phép.
- Dữ liệu nhạy cảm xuất hiện trong log, trace hoặc output ngoài phạm vi.

Trigger bảo mật có thể yêu cầu dừng ngay, không chờ hết cửa sổ canary. Với metric chất lượng, cần xét sample count và mức độ tin cậy trước khi kết luận.

## 13. Phân biệt rollback tự động và rollback có phê duyệt

Có thể tự động rollback với điều kiện kỹ thuật rõ ràng và hành động đảo ngược đã được kiểm thử, ví dụ health check thất bại liên tục hoặc error rate vượt ngưỡng trong cửa sổ đủ mẫu.

Các thay đổi ảnh hưởng dữ liệu, schema, quyền truy cập hoặc nguồn có thẩm quyền thường cần quy trình phê duyệt và người chịu trách nhiệm. Không tự động xóa dữ liệu hoặc hạ schema chỉ vì quality metric giảm.

Runbook nên chỉ rõ:

- Ai được quyền kích hoạt rollback.
- Ai xác nhận rollback hoàn tất.
- Điều kiện dừng rollout.
- Version đích đã được phê duyệt.
- Hành động có thể tự động và hành động cần người xác nhận.
- Cách thông báo sự cố và lưu audit trail.

## 14. Chuẩn bị rollback trước khi triển khai

Trước khi bắt đầu rollout, kiểm tra:

1. Pipeline version trước vẫn còn deployable.
2. Manifest trước đầy đủ và checksum hợp lệ.
3. Index/collection cũ vẫn tồn tại và có dữ liệu mới nhất theo yêu cầu.
4. Application build cũ tương thích schema và API hiện tại.
5. Prompt/model version cũ còn truy cập được.
6. Router có thể chuyển traffic về version trước.
7. Migration mới tương thích ngược hoặc có chiến lược phục hồi riêng.
8. Evaluation dataset và baseline có thể replay.
9. Có người trực vận hành và quyền thực hiện.
10. Có runbook, dashboard và cảnh báo sẵn sàng.

Nếu một phụ thuộc không thể khôi phục, phải ghi rõ trước khi rollout và có phương án giảm rủi ro. Ví dụ model provider đã ngừng version cũ thì rollback sang alias cũ có thể không khôi phục đúng hành vi.

## 15. Quy trình rollback theo từng bước

Một runbook tổng quát:

1. **Declare:** ghi nhận incident ID, thời điểm, pipeline version và phạm vi ảnh hưởng.
2. **Stop expansion:** dừng tăng traffic vào version mới; nếu trigger nghiêm trọng, chuyển ngay về version ổn định.
3. **Select target:** chọn version cuối cùng đã vượt quality gate và còn tương thích dữ liệu.
4. **Route back:** chuyển request mới về application/pipeline/index version đó.
5. **Drain:** để request đang chạy hoàn tất hoặc hủy theo chính sách; không trộn kết quả hai version trong một response.
6. **Verify health:** kiểm tra endpoint, vector store, model, retrieval và generation.
7. **Replay smoke set:** chạy bộ câu hỏi đại diện và kiểm tra citation.
8. **Compare quality:** đối chiếu với baseline và ngưỡng SLO.
9. **Observe:** theo dõi metrics production sau rollback trong cửa sổ xác định.
10. **Record:** lưu version trước/sau, trigger, hành động, kết quả và người phê duyệt.

Không xóa artifact của release lỗi ngay lập tức. Giữ lại log và manifest để điều tra nguyên nhân; bảo đảm việc lưu trữ tuân thủ chính sách dữ liệu.

## 16. Version routing trong ứng dụng Spring

Một cách tổ chức là tạo registry cấu hình pipeline theo version rồi chọn implementation theo deployment/routing context. Ví dụ DTO nội bộ:

```java
public record RagPipelineDescriptor(
    String pipelineVersion,
    String corpusVersion,
    String vectorCollection,
    String embeddingModelId,
    String promptVersion,
    String chatModelId
) {}
```

Service điều phối nhận descriptor đã được router chọn:

```java
public interface RagPipeline {
    String version();
    RagAnswer answer(RagRequest request);
}

public final class RagPipelineRouter {

    private final Map<String, RagPipeline> pipelines;

    public RagPipelineRouter(List<RagPipeline> availablePipelines) {
        this.pipelines = availablePipelines.stream()
            .collect(Collectors.toUnmodifiableMap(
                RagPipeline::version,
                Function.identity()));
    }

    public RagPipeline route(String pipelineVersion) {
        RagPipeline pipeline = pipelines.get(pipelineVersion);
        if (pipeline == null) {
            throw new IllegalArgumentException(
                "Pipeline version chưa được triển khai: " + pipelineVersion);
        }
        return pipeline;
    }
}
```

Đây là abstraction của ứng dụng, không phải API cố định của Spring AI. Mỗi implementation có thể cấu hình `ChatClient`, retriever, advisors và vector store riêng. Router phải lấy version từ rollout configuration đã được backend tin cậy, không nhận một chuỗi tùy ý từ người dùng để truy cập pipeline nội bộ.

Với Spring Boot, có thể dùng properties hoặc configuration bean để khai báo version đang active. Tránh thay đổi mutable global bean giữa lúc request đang chạy; mỗi request nên giữ descriptor đã chọn đến khi hoàn tất.

## 17. Quản lý cấu hình bằng properties

Ví dụ cấu hình hai pipeline:

```yaml
rag:
  routing:
    default-version: v5
    canary-version: v6
    canary-percent: 5
  pipelines:
    v5:
      corpus-version: corpus-2026-11-20
      vector-collection: rag_chunks_v5
      embedding-model: embedding-model-old
      prompt-version: policy-answer-v11
      chat-model: chat-model-stable
    v6:
      corpus-version: corpus-2026-11-27
      vector-collection: rag_chunks_v6
      embedding-model: embedding-model-new
      prompt-version: policy-answer-v12
      chat-model: chat-model-new
```

Không lưu API key trong YAML này. Dùng secret manager hoặc environment binding. Cần validate khi startup rằng vector collection, embedding model và dimension tương thích; không đợi đến request đầu tiên mới phát hiện mismatch.

Canary percent nên được điều khiển bởi rollout controller hoặc cấu hình được kiểm soát, có audit. Khi rollback, cập nhật active version và xác minh router thực sự ngừng gửi request mới đến version lỗi.

## 18. Migration và schema compatibility

Schema database thường khó rollback hơn application configuration. Một migration có thể xóa cột hoặc đổi kiểu dữ liệu khiến ứng dụng cũ không đọc được. Có thể áp dụng chiến lược expand-and-contract:

1. **Expand:** thêm cột/bảng/index mới mà code cũ vẫn hoạt động.
2. **Deploy compatible code:** code mới có thể đọc schema cũ và mới hoặc ghi dữ liệu theo quy tắc tương thích.
3. **Backfill:** chuyển dữ liệu theo batch có kiểm soát.
4. **Switch:** chuyển traffic và xác minh.
5. **Contract:** chỉ xóa schema cũ sau khi hết cửa sổ rollback và đã có phê duyệt.

Với vector store, nếu thay dimension hoặc embedding space, tạo collection mới thường an toàn hơn thay kiểu vector tại chỗ. Giữ collection cũ đến khi version mới vượt quality gate và cửa sổ rollback kết thúc.

Không rollback migration destructive bằng cách chạy một migration ngược chưa được kiểm thử. Có thể cần phục hồi từ snapshot hoặc chạy forward-fix. Quyết định phải dựa trên tính toàn vẹn dữ liệu, không chỉ việc ứng dụng có khởi động lại được hay không.

## 19. Đối chiếu chất lượng trước và sau triển khai

Sau deploy hoặc rollback, chạy lại cùng tập kiểm chứng trên cùng corpus snapshot nếu mục tiêu là so sánh pipeline. Nếu corpus thay đổi, phải ghi nhận thay đổi đó và không quy toàn bộ khác biệt cho pipeline.

Các nhóm so sánh:

| Nhóm | Metric |
|---|---|
| Retrieval | Hit Rate@k, Recall@k, Precision@k, MRR, nDCG, empty-result rate |
| Score | Score distribution theo backend, score type và rank |
| Evidence | Evidence coverage, source/version correctness |
| Citation | Membership, source resolution, location validity, claim support, coverage |
| Answer | Correctness, faithfulness, relevance, completeness |
| Abstention/conflict | Unsupported answer rate, over-abstention, conflict detection/resolution |
| Performance | p50/p95/p99, TTFT, throughput, error và timeout |
| Cost | Input/output token, embedding/rerank calls, cost/request |

Không chỉ so sánh điểm trung bình. Hãy xem phân phối, nhóm câu hỏi khó và các trường hợp rủi ro cao. Một regression ở nhóm câu hỏi chính sách có thể bị che bởi điểm trung bình của nhiều câu hỏi FAQ đơn giản.

## 20. Giữ điều kiện so sánh công bằng

Để kết quả trước/sau có ý nghĩa, cố định hoặc ghi rõ:

- Dataset version và cách lấy mẫu.
- Corpus snapshot và source versions.
- User/tenant scope giả lập trong test.
- Query text và conversation history nếu là RAG hội thoại.
- Evaluation rubric và evaluator version.
- Model parameters, prompt và output schema.
- TopK, threshold, reranker candidate count và context budget.
- Timeout, retry và concurrency.

Nếu thay cả embedding model lẫn corpus, benchmark phản ánh hiệu quả của tổ hợp mới chứ không tách được tác động của từng thay đổi. Khi cần tìm nguyên nhân, chạy thí nghiệm từng biến hoặc thiết kế ma trận so sánh.

### 20.1. Ví dụ bảng đối chiếu

| Metric | Baseline v5 | Candidate v6 | Sau rollback v5 |
|---|---:|---:|---:|
| Recall@5 | 93,5% | 88,0% | 93,4% |
| nDCG@10 | 0,89 | 0,82 | 0,89 |
| Citation validity | 99,7% | 98,2% | 99,7% |
| Claim support | 95,0% | 90,5% | 94,9% |
| p95 latency | 2,8 s | 2,1 s | 2,9 s |
| Cost/request | 1,00x | 0,82x | 1,01x |

Các số liệu là ví dụ minh họa. Candidate v6 nhanh và rẻ hơn nhưng retrieval và citation giảm; rollback v5 khôi phục chất lượng gần baseline. p95 sau rollback hơi cao hơn baseline có thể do tải production hoặc cache state, nên cần tiếp tục quan sát chứ không kết luận chỉ từ một lần replay.

## 21. Đánh giá thống kê và cỡ mẫu

Một vài request thành công không chứng minh rollout an toàn. Khi so sánh hai phiên bản:

- Dùng cùng tập query hoặc phân nhóm tương đương.
- Báo cáo số case và số câu trả lời được đánh giá.
- Xem confidence interval hoặc bootstrap interval cho metric khi phù hợp.
- Với canary online, theo dõi cửa sổ đủ dài để bao phủ giờ cao điểm và các loại request.
- Phân tầng theo loại câu hỏi, tenant scope và nguồn dữ liệu.
- Không kết luận từ p95 nếu số request quá ít để ước lượng ổn định.

Nếu benchmark nhỏ, có thể báo cáo từng case regression và không tuyên bố khác biệt có ý nghĩa thống kê. Với metric bảo mật hoặc citation ngoài quyền, không cần chờ mẫu lớn mới xử lý một lỗi đã xác nhận.

## 22. Xác minh sau rollback

Rollback hoàn tất khi traffic đã chuyển về version đích và các kiểm tra sau đạt:

1. Router không còn phân phối request mới đến version lỗi.
2. Request mới mang đúng `pipelineVersion` và `corpusVersion`.
3. Vector store/collection đích có thể đọc và truy xuất.
4. Embedding query tương thích với vector index được chọn.
5. Prompt/model và tool/advisor cần thiết hoạt động.
6. Smoke query tìm thấy evidence mong đợi.
7. Citation resolve đúng source, version và location.
8. Tenant/ACL filter vẫn được áp dụng.
9. Error rate, latency và timeout trở về ngưỡng vận hành.
10. Benchmark hậu rollback đạt quality gate.

Không chỉ kiểm tra health endpoint. Một ứng dụng có thể healthy trong khi retrieval trả về rỗng hoặc citation resolver mở nhầm version.

## 23. Rollback khi pipeline mới đã ghi dữ liệu

Nếu pipeline mới đã ghi vector hoặc metadata vào store, cần xác định dữ liệu đó có ảnh hưởng version cũ hay không.

Các trường hợp:

- **Collection riêng:** chuyển route về collection cũ; giữ collection mới để điều tra.
- **Shared collection, metadata versioned:** lọc đúng corpus/pipeline version; kiểm tra không có chunk mới gây nhiễu retrieval cũ.
- **Shared collection, overwrite ID:** có nguy cơ dữ liệu cũ bị ghi đè; cần snapshot/backup hoặc re-ingest từ nguồn.
- **Schema đã thay đổi:** xác minh code cũ tương thích; nếu không, phục hồi snapshot hoặc forward-fix.
- **Source đã bị xóa/thu hồi:** không phục hồi tài liệu trái với retention hoặc deletion policy chỉ để rollback.

Ưu tiên thiết kế index versioned và write path có ID idempotent để rollback không cần sửa dữ liệu tại chỗ. Nếu không thể khôi phục chính xác, phải báo rõ giới hạn và chọn phương án phục hồi được chủ sở hữu dữ liệu phê duyệt.

## 24. Audit trail và quản lý incident

Mỗi lần promote hoặc rollback cần ghi:

- Incident/change ID.
- Version trước và version sau.
- Thời điểm bắt đầu, dừng và hoàn tất.
- Trigger hoặc lý do vận hành.
- Người hoặc automation đã khởi tạo hành động.
- Artifact/manifest checksum.
- Index/corpus version được route đến.
- Kết quả smoke test và benchmark.
- Metric trước/sau và thời điểm quan sát.
- Quyết định giữ rollback, retry rollout hay tạo hotfix.

Audit record không cần chứa toàn bộ query hoặc document text. Dùng version ID, trace ID, case ID và metric tổng hợp. Nếu cần lưu dữ liệu điều tra chi tiết, áp dụng quyền truy cập và retention riêng.

## 25. Ví dụ runbook: rollback sau khi citation validity giảm

Giả sử canary v6 cho thấy latency giảm 20% nhưng citation validity giảm từ 99,7% xuống 97,8%, chủ yếu do `VERSION_INVALID` và `LOCATION_INVALID` tăng.

Quy trình:

1. Dừng mở rộng canary v6.
2. Xác định lỗi đến từ chunker, metadata migration hay citation resolver.
3. Kiểm tra source snapshot và chunk ID của các citation thất bại.
4. Nếu v6 không thể sửa nhanh mà vẫn bảo đảm nguồn, route traffic về v5 và index v5.
5. Xác minh query embedding của v5 tương thích index v5.
6. Chạy smoke set có các case citation nhiều trang và nhiều version.
7. Replay benchmark để xác nhận citation validity, claim support và Recall@k trở về ngưỡng.
8. Theo dõi metric production sau rollback.
9. Giữ artifact v6 và failure sample trong vùng kiểm thử có kiểm soát để tìm nguyên nhân.
10. Chỉ mở lại rollout sau khi sửa lỗi và quality gate được chạy lại.

Không chỉ tăng threshold hoặc sửa URL citation để làm tỷ lệ hợp lệ đẹp hơn. Cần xác định vì sao source/version/location mapping sai.

## 26. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Rollback chỉ là deploy lại application build cũ | Cần khôi phục prompt, model config, index, schema và routing tương thích |
| Dimension giống nhau nghĩa là embedding tương thích | Hai model có thể tạo không gian vector khác nhau dù cùng dimension |
| Chuyển alias model về tên cũ luôn khôi phục hành vi cũ | Provider alias có thể trỏ sang deployment/model đã thay đổi |
| Index cũ có thể xóa ngay sau cutover | Cần giữ qua cửa sổ rollback và xác minh freshness |
| Canary 5% luôn đủ mẫu | Phụ thuộc traffic, loại request và thời gian quan sát |
| Latency tốt hơn nghĩa là release tốt hơn | Cần quality gate retrieval, citation, answer và security |
| Health check xanh chứng minh RAG hoạt động đúng | Cần smoke retrieval, citation và benchmark |
| Một benchmark thay đổi corpus vẫn so sánh công bằng | Cần cố định hoặc ghi rõ corpus snapshot |
| Rollback schema luôn chạy migration ngược | Migration destructive có thể cần snapshot hoặc forward-fix |
| Giữ corpus snapshot luôn được phép | Phải tuân thủ quyền xóa, retention và phân loại dữ liệu |

## 27. Checklist triển khai

- [ ] Có `pipelineVersion`, `corpusVersion` và application build ID riêng.
- [ ] Manifest ghi model, prompt, embedding, parser, chunker, index, retriever, reranker và citation policy.
- [ ] Artifact, checksum và cấu hình version trước được lưu có kiểm soát.
- [ ] Secret không nằm trong manifest hoặc log.
- [ ] Đã xác minh compatibility giữa embedding model, dimension và vector index.
- [ ] Index/corpus cũ được giữ đủ lâu để rollback.
- [ ] Có chiến lược đồng bộ dữ liệu khi chạy blue-green.
- [ ] Canary/shadow routing không trộn version trong một conversation ngoài chủ đích.
- [ ] Có quality gate cho retrieval, citation, answer, performance, cost và security.
- [ ] Trigger rollback và người có quyền quyết định đã được xác định.
- [ ] Runbook phân biệt rollback application, config, index và schema.
- [ ] Migration có chiến lược tương thích ngược hoặc phục hồi riêng.
- [ ] Sau rollback đã kiểm tra route, index, embedding compatibility, ACL và citation.
- [ ] Replay cùng dataset/corpus snapshot để đối chiếu chất lượng.
- [ ] Báo cáo cỡ mẫu, phân phối và nhóm câu hỏi regression.
- [ ] Có audit trail cho promote, rollback và kết quả xác minh.
- [ ] Retention và quyền xóa dữ liệu được tôn trọng khi giữ snapshot.

Rollback pipeline RAG cần khôi phục một tổ hợp tương thích gồm application, prompt, model, embedding, index, schema, retrieval và citation policy. Hãy version hóa manifest, giữ snapshot và index cũ, triển khai canary hoặc shadow để so sánh trước khi promote, rồi xác định trigger rollback theo cả chất lượng lẫn vận hành. Sau khi chuyển traffic về phiên bản ổn định, chạy smoke test và replay cùng tập kiểm chứng để xác nhận retrieval, citation, answer quality, bảo mật, latency và cost đã trở về ngưỡng chấp nhận được.
