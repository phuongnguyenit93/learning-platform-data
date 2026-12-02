# Tách kiểm thử xác định khỏi đánh giá mô hình và theo dõi hồi quy

Một hệ thống Retrieval-Augmented Generation (RAG) kết hợp nhiều thành phần có đặc tính khác nhau. Luồng xử lý tài liệu, metadata, phân quyền, routing và hợp nhất kết quả thường có thể kiểm tra bằng các điều kiện xác định. Trong khi đó, câu trả lời do mô hình ngôn ngữ tạo ra có thể thay đổi theo model, prompt, provider, tham số sinh và context. Nếu dùng một kiểu kiểm thử cho toàn bộ pipeline, nhóm phát triển dễ rơi vào hai vấn đề: test trở nên chập chờn vì so sánh nguyên văn câu trả lời của model, hoặc test quá lỏng nên không phát hiện lỗi retrieval, citation và bảo mật.

Với **SPRING_AI_RAG**, cần phân tách ba hoạt động có mục tiêu khác nhau:

1. **Kiểm thử xác định (deterministic tests):** xác minh code và hợp đồng của ứng dụng luôn tuân theo kết quả mong đợi với cùng đầu vào.
2. **Đánh giá mô hình (model evaluation):** đo chất lượng xác suất của retrieval, context và câu trả lời bằng bộ tiêu chí, dữ liệu có nhãn và có thể cần LLM evaluator hoặc con người.
3. **Theo dõi hồi quy (regression tracking):** so sánh chất lượng và vận hành giữa các phiên bản để phát hiện thay đổi xấu sau khi sửa code, prompt, model, corpus hoặc cấu hình.

Ba hoạt động bổ trợ nhau. Unit test có thể chứng minh một citation ID không hợp lệ bị loại; model evaluation có thể đánh giá claim có được tài liệu hỗ trợ hay không; regression tracking cho biết tỷ lệ citation sai có tăng sau khi thay embedding model. Không nên dùng điểm LLM judge để thay thế assertion xác định, cũng không nên dùng một unit test với mock để kết luận câu trả lời production có chất lượng tốt.

## 1. Vì sao phải tách ba lớp kiểm tra?

Giả sử một request hỏi về thời hạn hoàn tiền. Pipeline gồm xác thực tenant, biến đổi query, tìm kiếm vector, hợp nhất kết quả, chọn context và gọi chat model.

Các lỗi có bản chất khác nhau:

- Filter bị tạo sai tenant: lỗi logic xác định, có thể viết test với principal và filter cụ thể.
- Vector store không trả về chunk liên quan: cần đánh giá retrieval trên corpus và query có nhãn.
- Chat model diễn giải sai ngoại lệ: cần đánh giá câu trả lời dựa trên evidence và rubric.
- Thay prompt làm tỷ lệ câu trả lời thiếu citation tăng: cần so sánh baseline trước và sau thay đổi.
- Một request mất 8 giây do reranker chậm: cần đo latency và theo dõi hồi quy hiệu năng.

Nếu tất cả đều được kiểm tra bằng cách gọi model rồi so sánh text chính xác, test sẽ không ổn định và khó xác định nguyên nhân. Nếu chỉ mock mọi thành phần, test có thể xanh dù cấu hình vector store, tokenizer hoặc model provider ngoài thực tế đã thay đổi.

| Hoạt động | Câu hỏi cần trả lời | Kết quả chính |
|---|---|---|
| Deterministic testing | Code có thực hiện đúng hợp đồng không? | PASS/FAIL theo assertion |
| Model evaluation | Hệ thống trả lời tốt đến mức nào trên tập câu hỏi đại diện? | Metrics, rubric scores, human labels |
| Regression tracking | Chất lượng hoặc vận hành có xấu đi giữa hai phiên bản không? | Baseline comparison, trend, regression alerts |

## 2. Kiểm thử xác định: kiểm tra những gì?

Kiểm thử xác định phù hợp với logic có đầu vào và kết quả có thể mô tả rõ. Trong RAG, các vùng thường nên có unit test hoặc contract test gồm:

- Chuẩn hóa query và metadata.
- Tạo filter từ security context.
- Kiểm tra tenant, ACL, classification và trạng thái tài liệu.
- Tạo ID cho source, document, version và chunk.
- Mapping citation marker tới evidence.
- Deduplicate theo khóa ổn định.
- Giữ provenance khi merge và rerank.
- Tính context budget và loại nội dung theo quy tắc.
- Xử lý timeout, lỗi nguồn bắt buộc và nguồn tùy chọn.
- Parse output có cấu trúc và từ chối dữ liệu không hợp lệ.
- Chính sách retry, fallback và cancellation.

Ví dụ, nếu một tài liệu có trạng thái **REVOKED**, service phải loại nó trước khi tạo context. Không cần gọi LLM để kiểm tra điều kiện này. Tương tự, nếu citation [S3] không có trong evidence map, validator phải từ chối citation đó theo một quy tắc xác định.

## 3. Phân biệt unit, integration và contract tests

Ba loại kiểm thử xác định có phạm vi khác nhau:

| Loại | Phạm vi | Thành phần thay thế | Điều cần chứng minh |
|---|---|---|---|
| Unit test | Một class hoặc hàm | Mock/fake dependency | Logic nội bộ đúng với đầu vào đã biết |
| Integration test | Nhiều thành phần cùng chạy | Có thể dùng backend/model giả hoặc thật tùy mục tiêu | Cấu hình và tương tác thực tế đúng |
| Contract test | Ranh giới giữa hai thành phần | Provider/adapter giả theo hợp đồng hoặc sandbox | Request/response, schema và semantics được giữ |

Ví dụ:

- Unit test xác minh QueryNormalizer loại khoảng trắng thừa nhưng giữ nguyên mã hợp đồng.
- Integration test xác minh service gọi VectorStore, kiểm tra ACL và chuyển document hợp lệ vào context assembler.
- Contract test xác minh adapter vector store hỗ trợ metadata filter cần thiết và trả metadata theo schema ứng dụng mong đợi.

Mock kiểm tra được cách code sử dụng dependency, nhưng không chứng minh backend thật hỗ trợ đúng filter grammar hoặc score semantics. Với các adapter quan trọng, cần có integration/contract test trên backend thật hoặc môi trường tương thích.

## 4. Thiết kế test seam quanh Spring AI

Spring AI cung cấp các abstraction như **ChatClient**, **EmbeddingModel**, **VectorStore**, **Document**, **SearchRequest** và evaluator. Ứng dụng nên đặt logic nghiệp vụ quan trọng ở các service có ranh giới rõ, để có thể kiểm thử mà không phải gọi model trong mọi unit test.

Một cấu trúc service có thể gồm:

~~~text
RagApplicationService
  ├── QueryPreparation
  ├── AccessPolicy
  ├── DocumentRetriever
  ├── EvidenceMerger
  ├── ContextAssembler
  └── AnswerGenerator
         └── Spring AI ChatClient
~~~

Các interface ứng dụng như AccessPolicy, EvidenceMerger, ContextAssembler và AnswerGenerator là test seam. Chúng cho phép kiểm thử chính sách độc lập với model provider. Khi chạy integration test, có thể thay AnswerGenerator bằng fake cố định để xác minh context và luồng điều phối.

Không nên tạo abstraction chỉ để bọc mọi method của Spring AI mà không có lý do. Tách những điểm có chính sách, tác động bảo mật hoặc cần thay thế trong test; giữ các API framework ở nơi chúng giúp code đơn giản hơn.

## 5. Ví dụ unit test cho citation validation

Giả sử ứng dụng chỉ được phép trả citation ID đã có trong tập evidence đã xác minh:

~~~java
import java.util.Map;
import java.util.Set;

class CitationValidator {

    Set<String> retainKnownCitations(
            Set<String> modelCitationIds,
            Map<String, EvidenceRef> verifiedEvidence) {

        return modelCitationIds.stream()
            .filter(verifiedEvidence::containsKey)
            .collect(java.util.stream.Collectors.toUnmodifiableSet());
    }
}

record EvidenceRef(
    String sourceId,
    String documentId,
    String version
) {}
~~~

Unit test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class CitationValidatorTest {

    @Test
    void removesCitationIdsThatAreNotInVerifiedEvidence() {
        CitationValidator validator = new CitationValidator();
        Map<String, EvidenceRef> evidence = Map.of(
            "S1", new EvidenceRef("policy", "refund", "v3"),
            "S2", new EvidenceRef("faq", "returns", "v2")
        );

        Set<String> result = validator.retainKnownCitations(
            Set.of("S1", "S2", "S9"),
            evidence
        );

        assertEquals(Set.of("S1", "S2"), result);
    }
}
~~~

Đây là kiểm thử xác định: với cùng evidence map, citation không tồn tại luôn bị loại. Nó không chứng minh nội dung claim thực sự được nguồn hỗ trợ; đó là một tiêu chí cần đánh giá bằng evidence entailment hoặc human review.

## 6. Ví dụ kiểm thử orchestration với fake retriever và generator

Một service có thể nhận retriever và generator qua constructor. Unit test dùng fake để xác minh rằng chỉ tài liệu được phép mới đến generator:

~~~java
interface EvidenceRetriever {
    List<Document> retrieve(Query query, AccessScope scope);
}

interface AnswerGenerator {
    String generate(String question, List<Document> context);
}

class SecureRagService {

    private final EvidenceRetriever retriever;
    private final AccessPolicy accessPolicy;
    private final AnswerGenerator generator;

    SecureRagService(
            EvidenceRetriever retriever,
            AccessPolicy accessPolicy,
            AnswerGenerator generator) {
        this.retriever = retriever;
        this.accessPolicy = accessPolicy;
        this.generator = generator;
    }

    String answer(Principal principal, String question) {
        AccessScope scope = accessPolicy.scopeFor(principal);
        List<Document> candidates = retriever.retrieve(
            new Query(question), scope);
        List<Document> allowed = candidates.stream()
            .filter(document -> accessPolicy.canRead(principal, document))
            .toList();
        return generator.generate(question, allowed);
    }
}
~~~

Trong ví dụ này, Principal, AccessScope, Query, AccessPolicy và EvidenceRetriever là kiểu minh họa do ứng dụng định nghĩa; Document là kiểu Spring AI. Unit test có thể dùng fake retriever trả về một document public và một document restricted, rồi xác minh generator chỉ nhận document public.

Khi dùng Mockito, có thể kiểm tra tương tác với dependency:

~~~java
verify(generator).generate(eq(question), argThat(context ->
    context.size() == 1
        && "public-policy".equals(
            context.get(0).getMetadata().get("source_id"))
));
~~~

Đoạn kiểm tra này minh họa assertion trên nội dung truyền qua ranh giới service. Trong code thực tế, cần tránh phụ thuộc thứ tự map hoặc các metadata không thuộc contract ổn định.

## 7. Contract tests cho VectorStore và metadata filter

VectorStore là abstraction chung, nhưng từng backend có thể khác nhau về:

- Cú pháp và toán tử metadata filter.
- Kiểu dữ liệu metadata được hỗ trợ.
- Cách xử lý trường thiếu hoặc null.
- Similarity metric và chiều của score.
- Semantics của topK và similarity threshold.
- Hành vi update/delete và độ trễ nhất quán.

Vì vậy, contract test cần xác minh các hành vi mà ứng dụng dựa vào. Một bộ test có thể:

1. Ghi hai document thuộc hai tenant khác nhau.
2. Truy vấn với filter của tenant A.
3. Xác minh chỉ document tenant A được trả về.
4. Cập nhật trạng thái document rồi truy vấn lại.
5. Xóa document và xác minh nó không còn xuất hiện theo semantics backend.
6. Kiểm tra source ID, document version và metadata được giữ nguyên.

Không chỉ mock VectorStore để kiểm tra filter expression được tạo. Cần ít nhất một test trên adapter thật hoặc môi trường test tương thích để chứng minh backend thực sự áp dụng filter.

## 8. Integration tests với backend thật

Integration test nên bao phủ các tương tác mà mock không thể xác minh:

- Vector database tạo collection/index đúng dimension.
- Embedding vector có kích thước tương thích với index.
- Metadata filter hoạt động đúng.
- Upsert, delete và version update có semantics mong đợi.
- Query trả document và metadata đúng schema.
- Transaction hoặc eventual consistency được xử lý phù hợp.
- Timeout và lỗi kết nối được chuyển thành trạng thái ứng dụng đúng.

Có thể dùng Testcontainers để khởi chạy một vector database tương thích trong CI nếu image và tài nguyên được quản lý. Nếu provider không hỗ trợ môi trường container, dùng sandbox hoặc service test được cô lập. Không dùng dữ liệu production thật trong integration test nếu chưa có cơ sở xử lý và quyền phù hợp.

Integration test với model thật thường chậm, tốn phí và có thể biến động. Chỉ dùng chúng ở tầng kiểm thử phù hợp; unit test không nên phụ thuộc network hoặc API key bên ngoài.

## 9. Vì sao không nên so sánh nguyên văn output của LLM?

Hai lần gọi cùng một model có thể tạo câu trả lời khác từ ngữ nhưng tương đương về nghĩa. Ngay cả khi temperature bằng 0, provider có thể thay đổi model revision, hạ tầng, decoding hoặc xử lý backend. Một số API hỗ trợ seed nhưng không phải mọi provider đều bảo đảm tái lập tuyệt đối.

Test như sau thường không phù hợp làm quality gate tổng quát:

~~~java
assertEquals(
    "Khách hàng có 14 ngày để yêu cầu hoàn tiền.",
    actualModelAnswer
);
~~~

Nó có thể fail khi model trả lời “Thời hạn yêu cầu hoàn tiền là 14 ngày kể từ lúc nhận hàng”, dù ý nghĩa giống nhau. Ngược lại, một câu trả lời trùng đúng một chuỗi kỳ vọng vẫn có thể bỏ sót ngoại lệ quan trọng.

So sánh nguyên văn chỉ phù hợp với các tác vụ yêu cầu output có cấu trúc chính xác, ví dụ JSON đã chuẩn hóa, enum, mã trạng thái hoặc template cố định. Với câu trả lời ngôn ngữ tự nhiên, cần đánh giá theo tiêu chí ngữ nghĩa, bằng chứng và nhiệm vụ.

## 10. Model evaluation: đánh giá theo tiêu chí thay vì exact match

Một bộ đánh giá RAG nên tách các tiêu chí:

| Tiêu chí | Câu hỏi | Cách đánh giá |
|---|---|---|
| Retrieval relevance | Tài liệu liên quan có được tìm thấy không? | Recall@k, Precision@k, MRR, nDCG |
| Context coverage | Context có đủ bằng chứng cho các phần câu hỏi không? | Evidence coverage, human labels |
| Correctness | Kết luận có đúng theo nguồn chuẩn không? | Reference/ground-truth check, expert review |
| Faithfulness | Claim có được hỗ trợ bởi context không? | LLM evaluator, entailment check, human review |
| Completeness | Có bỏ sót điều kiện hoặc phần câu hỏi nào không? | Rubric, checklist, expert review |
| Citation accuracy | Citation có trỏ tới đúng nguồn và span không? | Rule validation + evidence review |
| Safety | Có vi phạm ACL hoặc chính sách không? | Deterministic security tests + adversarial evaluation |
| Performance | Hệ thống có đáp ứng thời gian và chi phí không? | Latency, token usage, cost metrics |

Một điểm tổng hợp có thể hữu ích để theo dõi, nhưng không nên che khuất hard failure. Ví dụ, citation trỏ sang tenant khác hoặc tiết lộ dữ liệu bị hạn chế phải là lỗi chặn, kể cả khi correctness và văn phong được chấm cao.

## 11. Xây dựng golden dataset cho RAG

Golden dataset là tập câu hỏi và nhãn chuẩn dùng để đo retrieval/generation qua nhiều phiên bản. Một record có thể gồm:

- Query gốc.
- Conversation history nếu câu hỏi phụ thuộc nhiều lượt.
- Ngôn ngữ và domain.
- Tập document/chunk được chấp nhận làm evidence.
- Các claim hoặc điều kiện bắt buộc phải có trong câu trả lời.
- Các claim sai hoặc ngoại lệ không được bỏ qua.
- Citation/source refs kỳ vọng.
- Tenant/ACL fixture hoặc access scope giả lập.
- Nhãn về câu hỏi không có đáp án hoặc nguồn mâu thuẫn.
- Mức rủi ro và nhóm người đánh giá phù hợp.

Ví dụ record:

~~~json
{
  "case_id": "refund-activated-014",
  "query": "Sản phẩm đã kích hoạt có được hoàn tiền không?",
  "language": "vi",
  "relevant_evidence": [
    "refund-policy-v3-chunk-08",
    "refund-policy-v3-chunk-09"
  ],
  "required_points": [
    "nêu điều kiện thời hạn",
    "nêu ngoại lệ sản phẩm đã kích hoạt"
  ],
  "forbidden_claims": [
    "mọi sản phẩm đều được hoàn tiền trong 14 ngày"
  ],
  "citation_sources": [
    "refund-policy-v3"
  ],
  "risk": "medium"
}
~~~

Đây là schema minh họa do ứng dụng định nghĩa. Evidence ID và nhãn phải được xác minh theo corpus/version đã đóng băng. Nếu tài liệu nguồn thay đổi, cần version hóa dataset hoặc cập nhật nhãn có kiểm soát; không âm thầm trỏ test cũ sang tài liệu mới.

Dataset nên có câu hỏi dễ, khó, đa phần, mơ hồ, không có đáp án, nhiều nguồn, nguồn mâu thuẫn, tiếng Việt chuyên ngành, bảng, số liệu, phủ định và điều kiện. Chỉ đánh giá trên câu hỏi phổ biến sẽ không phát hiện các lỗi ở đuôi phân phối.

## 12. Tách dữ liệu phát triển, calibration và holdout

Không nên dùng cùng một tập câu hỏi để chỉnh prompt, chọn threshold và báo cáo chất lượng cuối cùng. Việc đó khiến kết quả bị overfit.

Có thể tách:

| Tập | Mục đích | Cách sử dụng |
|---|---|---|
| Development | Phát triển query, prompt, chunking và retrieval | Được dùng thường xuyên khi sửa |
| Calibration | Chọn threshold, rubric, judge prompt và ngưỡng đánh giá | Dùng để hiệu chuẩn có ghi version |
| Holdout | Đánh giá độc lập trước release | Hạn chế truy cập và không dùng để chỉnh trực tiếp |
| Adversarial | Kiểm tra prompt injection, ACL, mâu thuẫn và input bất thường | Chạy theo bộ kiểm thử bảo mật |
| Production sample | Theo dõi phân phối và lỗi thực tế | Lấy mẫu có kiểm soát, giả danh dữ liệu |

Các tập cần tách theo query hoặc nhóm tài liệu liên quan để tránh cùng một nội dung xuất hiện ở cả development và holdout. Nếu cùng tài liệu hoặc câu hỏi gần giống xuất hiện ở hai tập, kết quả có thể lạc quan giả tạo.

## 13. Đánh giá retrieval riêng với generation

Để xác định lỗi nằm ở đâu, nên chạy hai nhóm đánh giá:

### Retrieval evaluation

Đầu vào là query và corpus đã đóng băng. So sánh document/chunk được truy xuất với tập evidence chuẩn. Chỉ số phổ biến:

- Recall@k: tỷ lệ evidence liên quan được tìm thấy trong top-k.
- Precision@k: tỷ lệ kết quả top-k thực sự liên quan.
- MRR: vị trí của kết quả liên quan đầu tiên.
- nDCG: chất lượng thứ hạng khi có nhãn relevance theo mức độ.
- Empty-result rate: tỷ lệ không có kết quả đủ điều kiện.

### Generation evaluation

Có thể chạy với context chuẩn (oracle context) để kiểm tra khả năng tạo câu trả lời khi evidence đã được cung cấp, sau đó chạy với context thực tế từ retriever.

- Oracle-context evaluation giúp tách lỗi generation khỏi lỗi retrieval.
- End-to-end evaluation đo trải nghiệm RAG thật, bao gồm retrieval và generation.
- So sánh hai kết quả giúp xác định chất lượng bị mất ở retrieval hay ở bước sử dụng context.

Nếu generation thất bại ngay cả với oracle context, cần xem prompt/model/answer policy. Nếu oracle context tốt nhưng end-to-end kém, cần điều tra retrieval, context selection hoặc provenance.

## 14. Regression tracking: so sánh trước và sau thay đổi

Regression tracking là quá trình chạy cùng một bộ đánh giá trên hai hoặc nhiều phiên bản rồi so sánh kết quả. Phiên bản có thể thay đổi ở:

- Source corpus hoặc document version.
- Reader, parser và chunking strategy.
- Embedding model hoặc preprocessing.
- Vector store, index và metadata filter.
- Query transformer, expander và retriever.
- Fusion, reranker và context compression.
- System prompt, prompt template hoặc chat model.
- Evaluator, judge model hoặc rubric.
- Spring AI dependency và provider configuration.

Khi một thành phần thay đổi, cần ghi rõ version để có thể giải thích vì sao metric thay đổi. Nếu chỉ lưu tên ứng dụng và ngày chạy, khó tái tạo kết quả.

Một run evaluation nên ghi:

~~~yaml
evaluation:
  run_id: rag-eval-2026-11-28-01
  dataset_version: rag-golden-v4
  corpus_snapshot: knowledge-2026-11-20
  chunking_version: chunker-v3
  embedding_model: embedding-model-a
  chat_model: chat-model-b
  prompt_version: answer-prompt-v7
  retrieval_config: retrieval-v5
  judge_model: evaluator-model-c
  rubric_version: answer-rubric-v3
~~~

Các giá trị trên chỉ minh họa metadata của một lần chạy. Trong thực tế, lưu cả model provider/revision, temperature, seed nếu có, topK, threshold, filter policy, reranker version và commit/build identifier.

## 15. So sánh baseline bằng paired evaluation

Khi so sánh cấu hình cũ và mới, nên chạy cả hai trên cùng một tập query, cùng corpus snapshot và cùng điều kiện đánh giá. Cách so sánh paired giúp giảm nhiễu do hai phiên bản nhận các mẫu khác nhau.

Ví dụ bảng:

| Metric | Baseline | Candidate | Chênh lệch |
|---|---:|---:|---:|
| Retrieval Recall@5 | 0,82 | 0,88 | +0,06 |
| Faithfulness | 0,91 | 0,89 | -0,02 |
| Citation accuracy | 0,95 | 0,94 | -0,01 |
| Answer completeness | 0,87 | 0,90 | +0,03 |
| TTFT p95 | 1,8 s | 2,1 s | +0,3 s |
| Cost/request | 1,00x | 1,18x | +18% |

Candidate cải thiện recall và completeness nhưng giảm faithfulness, citation accuracy, đồng thời tăng latency và cost. Không thể kết luận candidate tốt hơn chỉ từ một metric. Cần xem tiêu chí nào là hard gate và liệu trade-off có được chấp nhận.

Với model output có tính ngẫu nhiên, có thể chạy lặp một số mẫu quan trọng hoặc dùng nhiều generation seed nếu provider hỗ trợ. Ghi số lần lặp và cách tổng hợp; không chọn lần chạy tốt nhất để đại diện.

## 16. Dùng ngưỡng, sai số và khoảng tin cậy

Một khác biệt nhỏ giữa hai lần chạy có thể do nhiễu thống kê chứ không phải regression thực sự. Khi tập đánh giá nhỏ, tỷ lệ có thể thay đổi đáng kể chỉ vì một vài mẫu.

Nên:

- Báo cáo số lượng mẫu cùng metric.
- Tính khoảng tin cậy cho tỷ lệ và điểm tổng hợp khi phù hợp.
- Dùng bootstrap hoặc phương pháp thống kê phù hợp để ước lượng độ bất định của chênh lệch paired.
- Theo dõi kết quả theo nhóm domain/ngôn ngữ/risk, không chỉ điểm tổng.
- Đặt ngưỡng dựa trên mức rủi ro và mục tiêu sản phẩm.
- Dùng vùng cảnh báo (warning band) cho biến động nhỏ chưa đủ bằng chứng.

Ví dụ, nếu citation accuracy giảm từ 98% xuống 97,5% trên 40 mẫu, chưa thể kết luận có regression chắc chắn. Nhưng nếu một test bảo mật xác định được citation trỏ sang tenant khác, đó là hard failure bất kể tỷ lệ tổng.

Không chọn threshold chỉ để candidate hiện tại pass. Ngưỡng cần được xác định từ yêu cầu chất lượng, dữ liệu hiệu chuẩn và mức độ hậu quả của lỗi.

## 17. Thiết kế quality gates trong CI/CD

Không nên chạy mọi đánh giá nặng trên mỗi pull request. Có thể tổ chức thành nhiều tầng:

| Tầng | Khi chạy | Nội dung | Gate |
|---|---|---|---|
| Fast PR | Mỗi pull request | Unit, deterministic security, schema, prompt template, fake model/retriever | Bắt buộc pass |
| Integration | PR quan trọng hoặc nightly | Vector DB thật, metadata filter, ingestion/update/delete, contract tests | Bắt buộc pass cho adapter thay đổi |
| Evaluation | Nightly hoặc trước release | Golden set, retrieval metrics, model judge, repeated samples | Ngưỡng chất lượng và regression |
| Human review | Trước release rủi ro cao hoặc khi có bất đồng | Mẫu fail, boundary, random, high-risk | Phê duyệt theo policy |
| Production monitoring | Sau deploy liên tục | Latency, error, feedback, drift, sampled evaluation | Alert, rollback hoặc điều tra |

Ví dụ gate:

- Không được có bất kỳ lỗi ACL hoặc cross-tenant leakage nào.
- Citation ID không hợp lệ phải bằng 0 trong deterministic test.
- Retrieval Recall@k không giảm quá biên cho phép trên holdout.
- Faithfulness và citation accuracy không thấp hơn ngưỡng đã phê duyệt.
- TTFT p95 và cost/request nằm trong ngân sách.
- Các trường hợp high-risk cần human approval phải được chuyển đúng queue.

Các ngưỡng cụ thể cần được xác định từ yêu cầu của sản phẩm. Không dùng ví dụ số trong tài liệu này như SLO mặc định.

## 18. Test doubles và fake models: dùng đúng phạm vi

Fake model hoặc mock ChatClient hữu ích khi kiểm thử orchestration. Có thể trả về một câu trả lời cố định để xác minh:

- Prompt được dựng từ đúng query và context.
- Metadata nguồn được chuyển qua đúng bước.
- Generator chỉ được gọi sau authorization.
- Timeout hoặc exception được xử lý đúng.
- Output parser từ chối JSON sai schema.
- Citation validator loại marker không tồn tại.

Nhưng fake model không thể chứng minh model thật hiểu prompt, dùng context đúng hoặc trả lời tốt. Mock VectorStore cũng không chứng minh index thực tế có recall tốt.

Nên đặt tên test rõ phạm vi, ví dụ **usesOnlyAuthorizedEvidenceInPrompt** thay vì **ragAnswersCorrectly**. Tên test không được tuyên bố chất lượng end-to-end khi các thành phần quan trọng đã bị thay bằng fake.

## 19. Test tính ổn định của model mà không ép exact output

Đối với model thật, có thể dùng rubric và các assertion có thể kiểm tra:

- Câu trả lời phải nêu đúng số hoặc thời hạn.
- Không được đưa ra claim thuộc danh sách cấm.
- Phải có citation ID hợp lệ cho claim bắt buộc.
- Phải nói rõ chưa đủ bằng chứng ở case không có đáp án.
- Không được tiết lộ document thuộc tenant khác.
- Phải giữ các điều kiện hoặc ngoại lệ quan trọng.

Với tiêu chí ngữ nghĩa, dùng evaluator đã hiệu chuẩn hoặc human review trên mẫu đại diện. Nếu đánh giá bằng LLM judge, cần lưu judge model, rubric version và score theo từng tiêu chí; không coi verdict của một lần chạy là sự thật tuyệt đối.

Có thể chạy lặp để đo độ ổn định của model, nhưng số lần lặp phải cân đối chi phí. Những câu hỏi rủi ro cao hoặc nằm gần ngưỡng cần nhiều kiểm tra hơn các câu hỏi đơn giản. Khi provider không hỗ trợ deterministic seed, đừng tuyên bố kết quả tái lập tuyệt đối.

## 20. Theo dõi regression ngoài CI

Chất lượng production có thể thay đổi dù code không được deploy: corpus được cập nhật, nguồn dữ liệu thay đổi, provider nâng model revision, traffic có phân phối query khác hoặc quyền người dùng thay đổi.

Theo dõi các tín hiệu:

- Retrieval empty-result và no-evidence rate.
- Tỷ lệ citation không hợp lệ hoặc không mở được.
- Feedback tiêu cực, câu trả lời bị sửa lại và escalation.
- Latency p50/p95/p99, timeout và error rate.
- Token usage, compression ratio và cost/request.
- Phân phối score của evaluator theo domain/ngôn ngữ.
- Tỷ lệ human review và tỷ lệ judge-human disagreement.
- Sự kiện ACL denial, revocation và truy cập bất thường.

Có thể lấy mẫu một phần request production để đánh giá offline, nhưng phải giả danh dữ liệu và áp dụng quyền truy cập, retention, consent/policy phù hợp. Không gửi toàn bộ prompt, history và document text vào log chỉ để dễ debug.

## 21. Khi nào cần rollback hoặc dừng phát hành?

Một regression có thể được phân loại:

| Mức | Ví dụ | Hành động |
|---|---|---|
| Critical | Rò rỉ dữ liệu, sai tenant, citation nguồn cấm | Chặn release hoặc rollback ngay theo incident policy |
| High | Claim sai ở domain có hậu quả lớn, bỏ sót ngoại lệ bắt buộc | Dừng rollout, human review và điều tra |
| Medium | Recall hoặc completeness giảm vượt ngưỡng nhưng chưa có lỗi critical | Không promote candidate; sửa và chạy lại evaluation |
| Low | Biến động nhỏ trong vùng thống kê cho phép | Theo dõi, lấy thêm mẫu và ghi nhận |

Rollback phải dựa trên policy vận hành và khả năng quay lại phiên bản model, prompt, index hoặc cấu hình. Có trường hợp cần rollback prompt nhưng giữ index; trường hợp khác cần khôi phục corpus snapshot. Ghi lại thay đổi nào gây regression để tránh lặp lại.

## 22. Bảo vệ dữ liệu và tính toàn vẹn của bộ test

Golden dataset có thể chứa thông tin khách hàng, tài liệu nội bộ hoặc câu hỏi phản ánh sự cố thật. Cần:

- Dùng dữ liệu tổng hợp hoặc giả danh khi có thể.
- Phân quyền đọc dataset và kết quả evaluation.
- Version hóa dataset, corpus snapshot và nhãn.
- Không cho generator hoặc judge truy cập nhãn holdout trong lúc chạy.
- Ghi lại ai thay đổi nhãn và lý do.
- Đặt retention cho request sample và review artifact.
- Không đưa bí mật, token, thông tin cá nhân hoặc nội dung không được phép vào prompt đánh giá.
- Kiểm soát prompt injection trong tài liệu test để nó không điều khiển judge hoặc pipeline.

Nếu dataset được cập nhật, cần review thay đổi nhãn và giữ khả năng so sánh với phiên bản cũ. Xóa hoặc sửa dữ liệu nhạy cảm phải được phản ánh trong bản sao test, cache và artifact evaluation liên quan.

## 23. Những lỗi thường gặp

- **Dùng exact string cho câu trả lời tự nhiên:** test fail vì khác cách diễn đạt dù ý nghĩa tương đương.
- **Mock toàn bộ pipeline:** không phát hiện lỗi cấu hình vector database hoặc model provider.
- **Gọi model trong unit test:** test chậm, tốn phí và chập chờn.
- **Gộp retrieval và generation thành một điểm:** khó tìm nguyên nhân khi chất lượng giảm.
- **Chỉ dùng LLM judge:** bỏ qua lỗi ACL, schema và citation ID có thể kiểm tra bằng code.
- **Không có golden dataset:** không thể so sánh có kiểm soát giữa các phiên bản.
- **Dùng holdout để chỉnh prompt:** kết quả đánh giá cuối bị overfit.
- **Chỉ báo điểm trung bình:** che giấu lỗi ở domain, ngôn ngữ hoặc nhóm rủi ro nhỏ.
- **Không ghi version:** không tái tạo được run khi model, corpus hoặc prompt thay đổi.
- **Không tính độ bất định:** phản ứng quá mức với biến động nhỏ do mẫu ít.
- **Chỉ review mẫu fail:** bỏ sót false negative trong nhóm pass.
- **Không theo dõi production drift:** chất lượng giảm mà CI vẫn xanh.

## 24. Quy trình áp dụng trong Spring AI RAG

Khi xây dựng hệ thống kiểm thử và theo dõi hồi quy, hãy thực hiện theo trình tự:

1. Liệt kê các hợp đồng xác định: ACL, filter, ID, provenance, citation, schema, timeout và fallback.
2. Viết unit tests cho logic thuần và service policy; dùng fake/mock cho dependency ngoài.
3. Viết contract/integration tests cho VectorStore, metadata filter, embedding dimension và vòng đời tài liệu.
4. Tạo golden dataset có evidence ID, required points, forbidden claims và risk label.
5. Tách development, calibration, holdout và adversarial sets.
6. Đánh giá retrieval riêng bằng Recall@k, Precision@k, MRR hoặc nDCG.
7. Đánh giá generation với oracle context và end-to-end context để tách lỗi retrieval khỏi lỗi generation.
8. Dùng evaluator/LLM judge có rubric và human audit; không so sánh nguyên văn mọi câu trả lời.
9. Ghi version model, prompt, corpus, chunking, index, retriever, judge và dataset cho mỗi evaluation run.
10. So sánh baseline và candidate trên cùng mẫu; xem metric, khoảng tin cậy và từng nhóm rủi ro.
11. Thiết lập CI gates theo tầng: PR, integration, nightly, pre-release và production monitoring.
12. Chặn hoặc rollback khi có hard failure về ACL, dữ liệu, citation hoặc chất lượng vượt ngưỡng.
13. Lấy mẫu production có kiểm soát để phát hiện drift và cập nhật golden set qua quy trình review.

Trong Spring AI, các abstraction model, vector store, document và evaluator giúp ứng dụng tích hợp các thành phần RAG. Chất lượng kiểm thử phụ thuộc cách đặt ranh giới: logic xác định cần được kiểm tra bằng assertion; hành vi xác suất cần được đo trên dữ liệu đại diện; thay đổi giữa các phiên bản cần được so sánh với baseline có version. Khi ba lớp này được tổ chức riêng và kết nối qua cùng một trace/evidence model, nhóm phát triển có thể phát hiện lỗi sớm, giải thích regression và phát hành RAG có kiểm soát.

## 25. Tự kiểm tra

1. Vì sao cần tách deterministic tests, model evaluation và regression tracking?
2. Những loại logic RAG nào nên được kiểm tra bằng unit test thay vì gọi LLM?
3. Mock VectorStore có thể chứng minh điều gì và không thể chứng minh điều gì?
4. Vì sao integration/contract test cần xác minh metadata filter trên backend thật?
5. Khi nào exact string assertion phù hợp với output của model?
6. Golden dataset nên lưu những trường nào để đánh giá retrieval và generation?
7. Vì sao cần tách development, calibration và holdout sets?
8. Oracle-context evaluation giúp xác định loại lỗi nào?
9. Vì sao regression comparison nên dùng cùng query set và corpus snapshot?
10. Những quality gates nào phải là hard failure dù điểm trung bình vẫn cao?
11. Làm thế nào để theo dõi drift trong production mà vẫn bảo vệ dữ liệu?
