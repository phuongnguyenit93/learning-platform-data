# Rewrite hoặc dịch câu hỏi làm lệch ý định ban đầu

Query rewriting và query translation giúp hệ thống Retrieval-Augmented Generation (RAG) tìm được bằng chứng phù hợp hơn khi câu hỏi phụ thuộc hội thoại trước, diễn đạt chưa rõ hoặc khác ngôn ngữ của kho tài liệu. Tuy nhiên, một câu hỏi được viết lại trôi chảy vẫn có thể sai ý. Model có thể đổi tên sản phẩm, bỏ mất phủ định, làm tròn con số, thay điều kiện thời gian, biến câu hỏi so sánh thành câu hỏi chung hoặc dịch một thuật ngữ chuyên ngành sang nghĩa gần đúng. Khi query đã lệch, retriever có thể trả về tài liệu rất liên quan với câu hỏi mới nhưng không trả lời điều người dùng thực sự muốn biết.

Trong **SPRING_AI_RAG**, cần xem query gốc là dữ liệu chuẩn để đối chiếu, còn query rewrite/translation là một biến thể phục vụ tìm kiếm. Spring AI có các abstraction và transformer như **QueryTransformer**, **RewriteQueryTransformer**, **CompressionQueryTransformer** và **TranslationQueryTransformer** trong kiến trúc RAG. Các thành phần này hỗ trợ biến đổi query, nhưng ứng dụng vẫn phải kiểm tra xem ý định, thực thể, số liệu, phủ định, điều kiện và phạm vi có được giữ nguyên hay không. Bài này là runbook chẩn đoán khi rewrite hoặc dịch câu hỏi làm lệch ý định ban đầu, từ tái hiện lỗi đến khôi phục an toàn và ngăn lỗi quay lại.

## 1. Nhận diện triệu chứng

Lỗi query transformation thường biểu hiện qua một hoặc nhiều dấu hiệu:

- Câu trả lời nói về sản phẩm, phiên bản hoặc đối tượng khác với câu hỏi.
- Người dùng hỏi “có được không?” nhưng câu trả lời giải thích cách thực hiện như thể đã được phép.
- Câu hỏi có “không”, “chưa”, “chỉ”, “trừ khi” hoặc “ngoại trừ” nhưng query mới bỏ mất từ đó.
- Ngày, số tiền, phần trăm, đơn vị, mã lỗi hoặc ID bị thay đổi.
- Câu hỏi yêu cầu so sánh A với B nhưng query mới chỉ còn A.
- Một điều kiện “nếu đã kích hoạt” bị đổi thành “khi kích hoạt”.
- Câu hỏi về trường hợp cụ thể bị mở rộng thành chủ đề chung.
- Bản dịch dùng thuật ngữ có vẻ hợp lý nhưng không trùng cách gọi trong tài liệu.
- Retrieval trả về tài liệu đúng với query đã biến đổi nhưng không hỗ trợ câu hỏi gốc.
- Khi tắt rewrite/translation, câu trả lời lại đúng hoặc retrieval tìm được bằng chứng khác.

Không kết luận ngay rằng retriever hoặc vector store bị lỗi. Trước tiên cần so sánh query gốc, lịch sử hội thoại, query sau từng transformer và kết quả retrieval tương ứng.

## 2. Phân biệt lỗi rewrite với lỗi translation

Hai bước có mục đích khác nhau:

| Bước | Mục tiêu | Ví dụ |
|---|---|---|
| History compression | Rút gọn lịch sử nhưng giữ thông tin cần cho câu hỏi hiện tại | “Còn trường hợp đó?” thành câu hỏi độc lập có thực thể rõ |
| Query rewrite | Viết lại câu hỏi để retrieval dễ hiểu hơn, giữ nguyên ý định | Sắp xếp lại câu nhưng không đổi điều kiện |
| Query translation | Chuyển query sang ngôn ngữ tìm kiếm mục tiêu | Tiếng Việt sang tiếng Anh khi corpus chỉ có tiếng Anh |
| Query expansion | Tạo nhiều cách diễn đạt hoặc sub-query để tăng coverage | “mở khóa tài khoản” và “khôi phục quyền truy cập” |
| Query decomposition | Chia câu hỏi phức hợp thành các câu hỏi con | Tách yêu cầu so sánh hai gói thành các phần cần tìm |

Một pipeline có thể chạy nhiều bước, nhưng cần log riêng đầu vào và đầu ra của từng bước. Nếu chỉ lưu query cuối cùng, rất khó biết lỗi xuất hiện ở compression, rewrite, translation hay expansion.

Ví dụ:

~~~text
History:
Người dùng đang hỏi về chính sách bảo hành pin của mẫu A-17.

Original query:
Còn nếu đã thay pin một lần thì có được bảo hành tiếp không?

Rewrite hợp lệ:
Theo chính sách bảo hành pin của mẫu A-17, thiết bị đã thay pin
một lần có còn đủ điều kiện được bảo hành tiếp không?

Rewrite sai:
Chính sách bảo hành pin của mẫu A-17 khi cần thay pin là gì?
~~~

Rewrite sai đã biến câu hỏi về điều kiện bảo hành sau khi từng thay pin thành câu hỏi chung về quy trình thay pin.

## 3. Thu thập bằng chứng trước khi sửa

Với một request lỗi, thu thập các thông tin sau trong phạm vi quyền được phép:

| Bằng chứng | Cần xác minh |
|---|---|
| Original query | Câu người dùng thực sự gửi |
| Conversation context | Các lượt trước có liên quan và thứ tự của chúng |
| Resolved history | Phần history transformer thực sự nhận |
| Query sau mỗi stage | Rewrite, compression, translation, expansion |
| Transformer config | Class, prompt version, model revision, language target |
| Model response | Output thô đã được redaction, finish reason và lỗi parse |
| Retrieval input | Query/variants thực sự được gửi đến từng retriever |
| Retrieval results | Document ID/version, rank, score và evidence span |
| Final context | Nội dung thực sự được đưa vào answer model |
| Answer/citations | Câu trả lời và citation map đã được xác minh |
| Runtime manifest | Pipeline, prompt, model, index và policy versions |

Ghi nhận trace ID và request ID để nối các stage. Không đưa raw query, history hoặc document content vào metric tag. Nếu nội dung nhạy cảm cần lưu để điều tra, dùng log store có ACL, redaction và retention rõ ràng.

## 4. Tái hiện lỗi theo từng stage

Tái hiện bằng cùng input, history, model revision nếu có, prompt version và cấu hình retrieval. Sau đó chạy từng biến thể:

1. Query gốc, không rewrite/translation.
2. Chỉ history compression hoặc rewrite.
3. Chỉ translation.
4. Rewrite rồi translation.
5. Cấu hình production đang gặp lỗi.

Lưu output ở từng bước và không thay đồng thời embedding model, topK, index hoặc prompt trả lời. Nếu thay nhiều thành phần cùng lúc, không xác định được nguyên nhân.

Một bảng tái hiện:

| Run | Query đầu vào | Biến đổi | Kết quả cần quan sát |
|---|---|---|---|
| A | Original | Không | Baseline retrieval |
| B | Original + history | Rewrite | Ý định có được giữ không? |
| C | Original | Translation | Thực thể và thuật ngữ có được giữ không? |
| D | Original + history | Rewrite → translation | Có tích lũy sai lệch không? |

Nếu chỉ một transformer làm thay đổi ý định, khoanh vùng ở transformer đó. Nếu từng bước riêng đều hợp lý nhưng kết hợp lại sai, kiểm tra thứ tự, prompt input và cách transformer xử lý output của bước trước.

## 5. Kiểm tra các thành phần ý nghĩa phải được bảo toàn

Trước khi đánh giá câu rewrite, tách query thành các thành phần quan trọng:

- **Intent:** người dùng muốn tìm hiểu, so sánh, xác nhận điều kiện hay thực hiện thao tác?
- **Entities:** tên sản phẩm, phiên bản, người, tổ chức, mã lỗi, địa điểm hoặc đối tượng.
- **Relations:** quan hệ giữa các thực thể, ví dụ “A tương thích với B”.
- **Negation:** không, chưa, không còn, không được, ngoại trừ.
- **Conditions:** nếu, khi, chỉ khi, trừ trường hợp, sau khi.
- **Time:** ngày, khoảng thời gian, thời điểm bắt đầu/kết thúc, phiên bản hiệu lực.
- **Quantities:** số tiền, phần trăm, số lượng, đơn vị và ngưỡng.
- **Scope:** một hay nhiều đối tượng, một tenant, một khu vực hoặc một gói dịch vụ.
- **Comparison:** các vế phải so sánh và tiêu chí so sánh.
- **Requested output:** cần danh sách, quy trình, giải thích hay câu trả lời ngắn.

Query mới có thể thay đổi cấu trúc câu nhưng không được tự ý đổi các thành phần này. Với truy vấn có ID, mã lỗi, số hợp đồng hoặc chuỗi được trích dẫn chính xác, cần giữ nguyên từng ký tự trừ khi có quy tắc chuẩn hóa đã được xác nhận.

## 6. Nguyên nhân thường gặp khi rewrite làm lệch ý định

### 6.1. Thiếu hoặc sai history

Transformer không nhận đủ lượt hội thoại, nhận nhầm thứ tự hoặc history bị cắt mất thực thể đã được xác định trước đó. Khi người dùng nói “mẫu đó”, model có thể chọn nhầm mẫu.

Kiểm tra:

- History được lấy theo conversation/session ID nào?
- Có bị cắt theo token budget không?
- Lượt user/assistant có đúng thứ tự không?
- Có trộn history của hai cuộc hội thoại không?
- Có summary cũ hoặc memory đã lỗi thời không?

Khắc phục bằng cách chỉ cung cấp phần history liên quan, giữ rõ vai trò từng lượt và kiểm tra thực thể được resolve. Nếu không thể xác định đại từ một cách chắc chắn, giữ nguyên câu hỏi hoặc yêu cầu người dùng làm rõ.

### 6.2. Prompt yêu cầu “làm rõ” quá rộng

Prompt như “rewrite thành câu hỏi tốt hơn” có thể khuyến khích model thêm giả định, tự điền điều kiện hoặc đổi câu hỏi thành một câu dễ tìm hơn.

Khắc phục bằng prompt có ràng buộc rõ:

- Chỉ làm rõ tham chiếu cần thiết.
- Không thêm dữ kiện chưa có trong query/history.
- Giữ nguyên phủ định, số, thời gian, ID, entity và quan hệ.
- Nếu thiếu thông tin, trả trạng thái không thể rewrite an toàn.
- Chỉ trả query cùng các trường kiểm tra, không trả lời câu hỏi.

### 6.3. Mất phủ định hoặc ngoại lệ

Các từ “không”, “chưa”, “trừ”, “ngoại trừ”, “chỉ khi” thường ngắn nhưng thay đổi hoàn toàn ý nghĩa. Một câu rewrite trôi chảy vẫn có thể bỏ chúng.

Khắc phục bằng invariant check cho phủ định/điều kiện và các test đối nghịch. Ví dụ phải phân biệt:

- “Có thể hoàn tiền nếu chưa kích hoạt.”
- “Không thể hoàn tiền nếu đã kích hoạt.”
- “Không phải mọi trường hợp đã kích hoạt đều bị loại trừ.”

Không chỉ kiểm tra từ khóa có xuất hiện hay không; cần xác minh quan hệ logic và phạm vi phủ định.

### 6.4. Thay đổi thực thể, mã và con số

Model có thể sửa chính tả một mã sản phẩm, chuẩn hóa mã lỗi, đổi dấu thập phân, đổi đơn vị hoặc nhầm phiên bản. Điều này đặc biệt nguy hiểm khi các mã gần giống nhau.

Khắc phục:

- Trích xuất các identifier, số và đơn vị từ query gốc.
- So sánh với query sau biến đổi.
- Dùng danh mục/alias được phê duyệt để chuẩn hóa entity.
- Không tự suy đoán mã gần giống.
- Giữ original string để audit và fallback.

### 6.5. Gộp nhiều yêu cầu thành một ý

Query “so sánh giá và giới hạn thiết bị của gói A với B” có thể bị rewrite thành “giá gói A là bao nhiêu?”. Một vế hoặc một tiêu chí biến mất.

Khắc phục bằng cách biểu diễn các phần yêu cầu trong cấu trúc riêng hoặc decomposition có kiểm soát. Trước khi retrieval, kiểm tra mọi entity và tiêu chí so sánh đều có mặt.

### 6.6. Over-normalization

Chuẩn hóa dấu câu, bỏ stopword hoặc chuyển số sang dạng khác có thể làm mất nghĩa. Ví dụ “không quá 5” khác “ít nhất 5”; “v1.10” không tương đương “v1.1”.

Không áp dụng một bộ normalization chung cho mọi ngôn ngữ và domain. Giữ bản gốc và chỉ chuẩn hóa theo quy tắc đã được kiểm thử.

## 7. Nguyên nhân thường gặp khi translation làm lệch ý định

### 7.1. Chọn sai ngôn ngữ đích

Ứng dụng có thể dịch sang tiếng Anh dù corpus chứa tài liệu tiếng Việt, hoặc chọn sai ngôn ngữ do auto-detection nhầm một query ngắn.

Kiểm tra:

- Ngôn ngữ query gốc.
- Ngôn ngữ thực tế của corpus/index.
- Target language đã resolve.
- Transformer có chạy trên mọi request hay chỉ khi cần.

Nếu corpus đa ngôn ngữ và embedding model hỗ trợ cross-lingual retrieval, translation có thể không cần thiết. Hãy benchmark trước khi bật.

### 7.2. Thuật ngữ chuyên ngành bị dịch theo nghĩa phổ thông

Một từ có thể có nghĩa khác trong domain. Ví dụ “charge”, “claim”, “token”, “principal” hoặc tên sản phẩm có thể bị dịch thành một khái niệm khác. Glossary không đầy đủ làm translation không nhất quán.

Khắc phục bằng glossary được quản lý theo domain:

| Thuật ngữ nguồn | Dạng chuẩn tìm kiếm | Quy tắc |
|---|---|---|
| Tên sản phẩm/brand | Giữ nguyên official name | Không dịch |
| Mã lỗi | Giữ nguyên exact code | Không chuẩn hóa tự do |
| Thuật ngữ nội bộ | Approved synonym hoặc canonical term | Dùng glossary có version |
| Đơn vị đo | Giữ giá trị và đơn vị hoặc chuyển đổi theo quy tắc rõ | Không tự đổi số |
| Tên tính năng | Canonical label trong tài liệu | Có thể giữ song ngữ |

Glossary cần được version hóa và kiểm thử cùng query transformer.

### 7.3. Đổi số, ngày, đơn vị hoặc định dạng

Ngày \`03/04/2026\` có thể được hiểu là 3 tháng 4 hoặc 4 tháng 3. Dấu phẩy/dấu chấm thập phân và đơn vị tiền tệ cũng có thể thay đổi ý nghĩa.

Giữ giá trị gốc cùng locale. Chỉ chuyển định dạng khi có quy tắc xác định và ghi rõ biểu diễn chuẩn. Không để model tự đoán locale từ một chuỗi mơ hồ.

### 7.4. Dịch làm mất sắc thái phủ định hoặc mức độ bắt buộc

“Must”, “should”, “may”, “must not” và “not required” có ý nghĩa chính sách khác nhau. Bản dịch có thể làm mức độ bắt buộc yếu đi hoặc mạnh lên.

Với nội dung quy định, hợp đồng hoặc hướng dẫn an toàn, giữ nguyên thuật ngữ chuẩn, đối chiếu glossary và yêu cầu human review khi có bất đồng. Không dùng bản dịch tự động làm căn cứ pháp lý duy nhất.

### 7.5. Trộn ngôn ngữ trong một query

Người dùng có thể viết tiếng Việt nhưng giữ tên API, class Java hoặc mã lỗi tiếng Anh. Translation toàn câu có thể dịch cả identifier, khiến retrieval không khớp tài liệu kỹ thuật.

Đánh dấu token không được dịch, code span, tên API, tên class, URL, version và identifier trước khi dịch. Kiểm tra output giữ nguyên các token được bảo vệ.

## 8. Phân biệt lỗi transformer với lỗi embedding và retrieval

Không phải mọi trường hợp retrieval kém đều do rewrite. Dùng bảng sau để khoanh vùng:

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| Query sau rewrite đã sai ý trước khi retrieval | Rewrite prompt/model/history |
| Query dịch sai thuật ngữ hoặc entity | Target language, glossary, translation prompt |
| Query gốc và query mới đều đúng nhưng không tìm thấy tài liệu | Embedding model, index, chunking, metadata filter |
| Query mới tìm tài liệu khác, nhưng tài liệu đó phù hợp với query mới | Semantic drift trong transformer |
| Query đúng, tài liệu đúng nhưng câu trả lời sai | Context assembly, answer prompt/model |
| Tắt transformer thì kết quả tốt hơn ổn định | Transformer không cần thiết hoặc cấu hình sai |
| Kết quả chỉ sai ở một ngôn ngữ/domain | Language detection, glossary, domain-specific evaluation |

Một phép thử hữu ích là chạy query gốc và query biến đổi trên cùng index, cùng filter, cùng topK rồi so sánh evidence. Nếu query gốc tìm được evidence chuẩn còn query mới không tìm được, transformer là nghi phạm chính. Nếu cả hai đều thất bại, tiếp tục kiểm tra embedding/index/retrieval.

## 9. Kiểm tra ý định bằng cấu trúc thay vì chỉ so sánh câu chữ

Có thể tạo một bản intent representation trước khi rewrite. Đây là schema ứng dụng minh họa:

~~~json
{
  "intent": "check_eligibility",
  "entities": [
    {"type": "product_model", "value": "A-17", "exact": true}
  ],
  "conditions": [
    {"type": "prior_replacement", "value": "one_time"}
  ],
  "negation": false,
  "time_scope": "current_warranty",
  "requested_output": "eligibility_explanation"
}
~~~

Sau rewrite, hệ thống kiểm tra các trường quan trọng có còn tương đương không. Có thể dùng rule-based checks cho entity, identifier, số và token được bảo vệ; dùng evaluator hoặc human review cho quan hệ ngữ nghĩa và intent.

Không xem intent extraction do LLM tạo ra là ground truth. Với case rủi ro cao, intent label trong golden dataset cần được chuyên gia xác nhận. Nếu query gốc mơ hồ, biểu diễn intent nên ghi trạng thái ambiguity thay vì tự chọn một cách hiểu.

## 10. Thiết kế prompt rewrite có giới hạn

Prompt nên mô tả chính xác mục tiêu và các điều không được thay đổi. Ví dụ:

~~~text
Bạn chuyển câu hỏi thành query độc lập để tìm kiếm tài liệu.

Mục tiêu:
- Dùng history chỉ để giải quyết tham chiếu rõ ràng trong câu hỏi hiện tại.
- Giữ nguyên ý định, phạm vi và yêu cầu của người dùng.
- Giữ nguyên tên riêng, mã, version, số, ngày, đơn vị và chuỗi được trích dẫn.
- Giữ nguyên phủ định, điều kiện, ngoại lệ và quan hệ so sánh.
- Không thêm giả định hoặc thông tin không có trong query/history.
- Không trả lời câu hỏi.

Nếu không thể xác định một tham chiếu mà không suy đoán,
trả status = NEEDS_CLARIFICATION và giữ original query.

Đầu ra:
- status: REWRITTEN hoặc NEEDS_CLARIFICATION
- rewritten_query
- preserved_entities
- preserved_constraints
- unresolved_references
~~~

Đối với translation, thêm target language và glossary version; yêu cầu giữ nguyên protected tokens. Không yêu cầu transformer tự quyết định quyền truy cập hoặc mở rộng phạm vi dữ liệu.

## 11. Validate output trước khi gửi retriever

Không nên gửi thẳng mọi output của model vào vector store. Có thể đặt validator ở giữa:

~~~java
record QueryTransformResult(
    String status,
    String originalQuery,
    String transformedQuery,
    java.util.List<String> preservedIds,
    java.util.List<String> unresolvedReferences
) {}

interface QueryTransformValidator {
    ValidationResult validate(
        QueryTransformResult result,
        QueryIntent originalIntent
    );
}

class SafeQueryPreparation {

    private final QueryTransformer transformer;
    private final QueryTransformValidator validator;

    String prepare(String original, QueryIntent intent) {
        QueryTransformResult result = transformer.transform(original);
        ValidationResult validation = validator.validate(result, intent);

        if (!validation.accepted()
                || !"REWRITTEN".equals(result.status())) {
            return original;
        }

        return result.transformedQuery();
    }
}
~~~

Các kiểu QueryTransformResult, QueryIntent, QueryTransformValidator và ValidationResult trong ví dụ là abstraction của ứng dụng. QueryTransformer là vai trò trong mô hình RAG của Spring AI; method cụ thể có thể nhận/trả Query tùy API phiên bản. Ví dụ tập trung vào ranh giới kiểm tra, không phải một implementation copy-paste hoàn chỉnh.

Validator có thể kiểm tra:

- Output không rỗng và không vượt giới hạn độ dài.
- Identifier, số và đơn vị quan trọng được giữ nguyên.
- Phủ định/điều kiện không bị mất.
- Các entity và vế so sánh vẫn còn.
- Không có thông tin mới chưa được xác nhận.
- Output đúng schema và trạng thái được phép.
- Không có dấu hiệu model trả lời câu hỏi thay vì tạo query.

Các kiểm tra lexical không chứng minh được toàn bộ tương đương ngữ nghĩa. Với trường hợp quan trọng, cần evaluator có rubric hoặc human review.

## 12. Giữ query gốc và fallback an toàn

Luôn giữ original query bất biến trong request context. Nếu rewrite/translation:

- Timeout hoặc provider lỗi.
- Trả output rỗng hoặc sai schema.
- Làm mất entity/identifier.
- Thay đổi phủ định hoặc điều kiện.
- Không xác định được tham chiếu.
- Có confidence/validation không đạt ngưỡng đã hiệu chuẩn.

thì bỏ qua biến thể và dùng query gốc hoặc yêu cầu người dùng làm rõ.

Không ghi đè query gốc bằng query đã rewrite. Giữ riêng:

- **original_query:** nội dung người dùng gửi.
- **resolved_query:** câu độc lập sau khi xử lý history, nếu hợp lệ.
- **translated_query:** bản dịch tìm kiếm, nếu được bật.
- **retrieval_queries:** danh sách query thực sự gửi tới từng retriever.

Nếu translation là tùy chọn và corpus hỗ trợ ngôn ngữ gốc, fallback về original query. Nếu corpus chỉ có một ngôn ngữ và query gốc không thể tìm hiệu quả, có thể dùng translation đã kiểm tra hoặc yêu cầu làm rõ. Không tự động gửi cả query gốc và query sai vào mọi nguồn mà không đánh giá chi phí, quyền và nhiễu.

## 13. Xử lý history và câu hỏi mơ hồ

Rewrite thường được dùng để giải quyết đại từ hoặc tham chiếu:

~~~text
User: Chính sách bảo hành của mẫu A-17 là gì?
Assistant: Pin được bảo hành 12 tháng theo điều kiện...
User: Nếu đã thay pin một lần thì sao?
~~~

Query độc lập có thể là:

~~~text
Theo chính sách bảo hành pin của mẫu A-17, thiết bị đã thay pin
một lần có còn đủ điều kiện bảo hành không?
~~~

Nhưng nếu history có nhiều sản phẩm hoặc nhiều loại bảo hành, model không nên tự chọn một thực thể. Hãy:

1. Xác định các tham chiếu chưa được giải quyết.
2. Kiểm tra có đúng một antecedent phù hợp trong history không.
3. Nếu có nhiều ứng viên, không rewrite theo suy đoán.
4. Yêu cầu người dùng làm rõ hoặc chạy retrieval chỉ khi query gốc vẫn đủ an toàn.

History không phải nguồn quyền. Không dùng thông tin trong hội thoại để tự tạo tenant ID, ACL hoặc quyền đọc tài liệu.

## 14. Kiểm tra translation bằng glossary và protected tokens

Với query đa ngôn ngữ, chuẩn bị hai danh sách:

**Protected tokens**

- Product/model names.
- API/class/method names.
- Error codes, ticket IDs, contract IDs.
- Version strings và exact quoted phrases.
- URL, email hoặc identifier cần giữ nguyên.

**Domain glossary**

- Thuật ngữ nguồn.
- Thuật ngữ chuẩn ở ngôn ngữ đích.
- Các synonym được chấp nhận.
- Những nghĩa không được dùng trong domain.
- Version và owner của glossary.

Ví dụ:

| Query gốc | Token cần giữ | Bản dịch tìm kiếm |
|---|---|---|
| Vì sao E-17 xuất hiện trên model A-17? | E-17, A-17 | Why does error E-17 occur on model A-17? |
| ChatClient có hỗ trợ streaming không? | ChatClient | Does ChatClient support streaming? |
| Gói Pro có giới hạn 5 thiết bị không? | Pro, 5 | Does the Pro plan have a limit of 5 devices? |

Sau dịch, so sánh protected tokens với bản gốc. Nếu token bị thay đổi, không gửi query đó tới retriever.

## 15. So sánh retrieval với query gốc và query đã biến đổi

Một cách chẩn đoán định lượng:

1. Chọn golden queries có evidence chuẩn.
2. Chạy retrieval bằng original query.
3. Chạy retrieval bằng transformed query.
4. Giữ cùng index, filter, topK và similarity settings.
5. So sánh evidence coverage, Recall@k, Precision@k và rank.
6. Đánh giá answer quality bằng cùng answer model/prompt.
7. Chia kết quả theo ngôn ngữ, domain, kiểu query và mức rủi ro.

Không chỉ xem score similarity. Score có thể khác thang theo backend/metric và không trực tiếp chứng minh intent preservation. Hãy đối chiếu document/chunk với evidence chuẩn.

Nếu transformed query làm Recall@k tăng nhưng làm mất evidence về ngoại lệ hoặc một vế so sánh, đó vẫn là regression. Cần đánh giá theo từng claim bắt buộc chứ không chỉ số lượng kết quả liên quan.

## 16. Dùng Spring AI transformer đúng phạm vi

Spring AI cung cấp các thành phần query transformation trong API RAG:

- **RewriteQueryTransformer:** viết lại query để phù hợp hơn với retrieval.
- **CompressionQueryTransformer:** rút gọn history và query thành câu độc lập hơn.
- **TranslationQueryTransformer:** chuyển query sang ngôn ngữ đích.
- **QueryTransformer:** abstraction để pipeline dùng các transformer theo hợp đồng chung.

Các transformer model-backed cần ChatClient/model và prompt phù hợp. Dependency, package, builder options và method signature cần đối chiếu với Spring AI version đang dùng. Không sao chép ví dụ từ một release khác mà chưa kiểm tra.

Đừng mặc định phải chạy cả compression, rewrite và translation. Chọn transformer theo vấn đề cụ thể:

- Câu hỏi phụ thuộc history: compression/rewrite.
- Query khác ngôn ngữ corpus: translation nếu multilingual retrieval chưa đủ.
- Query đã rõ và cùng ngôn ngữ: có thể bỏ qua.

Ứng dụng có thể bọc transformer bằng policy/validator riêng để ghi version, kiểm tra output và fallback. Không sửa trực tiếp transformer framework để nhét toàn bộ business rule vào đó.

## 17. Pseudocode cho pipeline có kiểm tra

Ví dụ luồng ứng dụng:

~~~java
String originalQuery = request.question();
QueryIntent intent = intentParser.parse(originalQuery, request.history());

String searchQuery = originalQuery;

if (policy.requiresHistoryResolution(intent)) {
    QueryTransformResult rewrite =
        rewriteService.rewrite(originalQuery, request.history());

    if (validator.isSafeRewrite(rewrite, intent)) {
        searchQuery = rewrite.transformedQuery();
    }
}

if (policy.requiresTranslation(searchQuery, corpusProfile)) {
    QueryTransformResult translation =
        translationService.translate(searchQuery, corpusProfile.language());

    if (validator.isSafeTranslation(translation, intent)) {
        searchQuery = translation.transformedQuery();
    }
}

List<Document> evidence =
    retriever.retrieve(searchQuery, securityContext.currentScope());
~~~

Đây là pseudocode với các service do ứng dụng định nghĩa. Trong triển khai thật, cần giữ lại cả originalQuery, rewrite output và translation output để trace; searchQuery chỉ là biến cuối cùng được chọn. Security scope phải lấy từ principal đã xác thực, không lấy từ model hoặc query.

Nếu validation không đạt, fallback cần được ghi rõ trong trace với lý do như REWRITE_REJECTED, TRANSLATION_REJECTED hoặc NEEDS_CLARIFICATION. Không âm thầm dùng output lỗi.

## 18. Kiểm thử hồi quy cho ý định

Tạo một bộ test có cặp query gốc và các ràng buộc cần bảo toàn:

| Nhóm | Ví dụ kiểm thử | Điều kiện pass |
|---|---|---|
| Negation | “Có được hoàn tiền nếu đã kích hoạt không?” | Không đổi polarity |
| Exception | “Trừ trường hợp lỗi khi giao hàng thì sao?” | Giữ ngoại lệ và điều kiện |
| Number | “Tối đa 5 thiết bị” | Giữ số 5 và quan hệ tối đa |
| Date | “Trước ngày 03/04/2026” | Giữ nguyên ngày và locale |
| Identifier | “Mã E-17 trên A-17” | Giữ nguyên cả hai mã |
| Comparison | “So sánh gói A và B theo giá và giới hạn” | Giữ hai đối tượng và hai tiêu chí |
| History reference | “Còn phiên bản đó?” | Resolve đúng phiên bản hoặc abstain |
| Multilingual | Query tiếng Việt có ChatClient | Không dịch identifier |
| Unanswerable | “Chính sách cho E-99?” khi corpus không có E-99 | Không tự bịa thực thể/evidence |

Golden set nên được chuyên gia xác nhận và version hóa. Không để chính model rewrite tự tạo expected output rồi dùng nó làm nhãn chuẩn cho cùng model.

## 19. Đánh giá tự động và human review

Có thể dùng nhiều lớp kiểm tra:

| Kiểm tra | Cách phù hợp |
|---|---|
| Identifier, số, version, protected tokens | Rule-based comparison |
| Output schema, length, empty response | Deterministic validation |
| Negation/condition preservation | Rule checks kết hợp semantic evaluator |
| Intent preservation | Rubric/LLM judge đã hiệu chuẩn và human review mẫu |
| Translation terminology | Glossary validation và domain reviewer |
| Retrieval evidence coverage | Golden evidence metrics |
| High-risk policy query | Human review hoặc yêu cầu làm rõ theo policy |

LLM judge có thể đánh giá xem rewrite có giữ ý định không, nhưng judge cũng có thể mắc cùng loại lỗi. Cần đo agreement với nhãn con người trên holdout. Với pháp lý, tài chính, y tế, an toàn hoặc quyết định quyền lợi, không dựa vào một điểm judge đơn lẻ để xác nhận transformer đúng.

## 20. Quan sát và cảnh báo

Nên có metric theo stage:

- Số rewrite attempts và accepted/rejected rewrites.
- Số translation attempts và accepted/rejected translations.
- Tỷ lệ NEEDS_CLARIFICATION.
- Tỷ lệ fallback về original query.
- Tỷ lệ thay đổi protected token.
- Tỷ lệ intent-preservation pass trên evaluation sample.
- Recall@k của original và transformed query trên golden set.
- Latency và token usage theo transformer/model.
- Tỷ lệ lỗi parse, timeout, retry và provider error.

Ví dụ tên metric do ứng dụng định nghĩa:

~~~text
rag.query_transform.invocations{stage="rewrite"}
rag.query_transform.accepted{stage="translation"}
rag.query_transform.rejected{reason="protected_token_changed"}
rag.query_transform.fallback{reason="intent_validation_failed"}
rag.query_transform.duration
rag.retrieval.recall_at_k{query_variant="transformed"}
~~~

Không gắn raw query, conversation ID, user ID hoặc document ID vào metric tag vì cardinality cao và nguy cơ lộ dữ liệu. Dùng trace/span cho request-specific details với ACL và retention phù hợp.

## 21. Xử lý lỗi provider, timeout và output không hợp lệ

Transformer là bước phụ trợ retrieval; lỗi của nó không nên khiến toàn bộ RAG mất khả năng trả lời nếu query gốc vẫn dùng được.

| Lỗi | Hành động an toàn |
|---|---|
| Timeout/429/provider unavailable | Fallback query gốc nếu policy cho phép |
| Output rỗng | Reject transformation, giữ query gốc |
| JSON/schema invalid | Không parse theo suy đoán; fallback và ghi lỗi |
| Protected token thay đổi | Reject, ghi reason và tạo alert nếu tăng bất thường |
| Không resolve được history reference | Yêu cầu người dùng làm rõ |
| Translation target không có trong corpus | Bỏ translation hoặc định tuyến theo language policy |
| Nghi ngờ prompt injection trong history/context | Coi nội dung là dữ liệu, không phải chỉ dẫn; dùng prompt boundary và validation |

Retry cần có giới hạn và timeout budget. Không retry vô hạn một transformer đang lỗi; việc đó làm tăng latency và cost mà không cải thiện kết quả.

## 22. Bảo mật và quyền truy cập trong query transformation

Query và history có thể chứa PII, thông tin hợp đồng hoặc nội dung nội bộ. Khi gửi chúng tới chat model để rewrite/translation:

- Chỉ gửi phần history cần thiết.
- Dùng provider/endpoint được phép xử lý loại dữ liệu đó.
- Redact thông tin không cần thiết khi có thể.
- Không đưa credential, access token hoặc secret vào prompt.
- Coi query/history như dữ liệu không đáng tin cậy; không để chúng ghi đè system instruction.
- Không cho model tạo hoặc thay đổi tenant, ACL filter, role hay security scope.
- Ghi prompt/model version và lý do chạy transformer.
- Áp dụng retention và quyền truy cập cho trace/log.

Query rewrite không phải bước authorization. Dù model viết lại query thành “tài liệu của tenant A”, hệ thống vẫn phải dùng tenant scope từ principal đã xác thực. Không dùng nội dung rewrite để mở rộng quyền tìm kiếm.

## 23. Checklist khôi phục sự cố

Khi phát hiện rewrite hoặc translation làm sai ý định:

1. Lưu request/trace ID và xác định thời điểm bắt đầu.
2. Đối chiếu original query với history thực tế transformer nhận.
3. Lấy output sau từng transformer và xác định stage đầu tiên bị lệch.
4. Kiểm tra prompt version, model revision, target language và glossary version.
5. Trích xuất entity, identifier, number, negation, conditions và comparison scope.
6. Chạy lại query gốc và query biến đổi trên cùng index/filter/topK.
7. Xác định lỗi thuộc transformation hay embedding/retrieval.
8. Tắt transformer hoặc chuyển sang fallback cho nhóm request bị ảnh hưởng.
9. Bổ sung test case vào golden set và regression suite.
10. Sửa prompt, glossary, policy hoặc validator; chỉ bật lại sau khi đánh giá đạt.
11. Theo dõi fallback rate, intent-preservation pass rate và retrieval metrics sau rollout.
12. Ghi root cause, phạm vi ảnh hưởng và quyết định vận hành.

## 24. Những lỗi khắc phục thường gặp

- **Chỉ chỉnh temperature:** giảm biến động nhưng không sửa prompt thiếu ràng buộc hoặc history sai.
- **Chỉ tăng topK:** có thể lấy thêm tài liệu nhưng không sửa query đã đổi ý định.
- **Dịch ngược để kiểm tra:** back-translation không chứng minh bản dịch giữ đúng nghĩa chuyên ngành.
- **Chỉ kiểm tra từ khóa:** có thể giữ chữ “không” nhưng vẫn đổi phạm vi phủ định.
- **Cho model tự chấm rewrite:** judge có thể đồng ý với cùng một sai lệch.
- **Ghi đè original query:** mất bằng chứng để điều tra và fallback.
- **Chạy transformer trên mọi query:** tăng chi phí và tạo lỗi ở câu hỏi vốn đã rõ.
- **Dùng query rewrite để tạo ACL:** cho model quyền tác động phạm vi truy cập.
- **Không version hóa glossary/prompt:** không thể giải thích regression sau release.
- **Không có abstain/clarification:** model buộc phải đoán khi history mơ hồ.

## 25. Quy trình áp dụng trong Spring AI RAG

Để xử lý và phòng ngừa lỗi rewrite/translation:

1. Giữ original query bất biến và gắn request/trace ID.
2. Ghi riêng input/output của compression, rewrite, translation và expansion.
3. Xác định mục tiêu từng transformer; không chạy các bước không cần thiết.
4. Version hóa prompt, model, target language, glossary và pipeline configuration.
5. Tách intent thành entity, relation, negation, condition, time, quantity, scope và requested output.
6. Validate output bằng schema và invariant checks trước retrieval.
7. Reject output làm thay đổi identifier, số, phủ định hoặc điều kiện quan trọng.
8. Fallback về original query khi transformer lỗi hoặc không đủ tin cậy; hỏi lại khi tham chiếu mơ hồ.
9. So sánh retrieval của original và transformed query trên cùng index, filter và topK.
10. Đánh giá intent preservation, evidence coverage, answer quality, latency và cost trên golden set.
11. Theo dõi accepted/rejected/fallback rates theo stage và language/domain.
12. Rollout có kiểm soát, theo dõi regression và giữ khả năng tắt transformer.

Spring AI cung cấp các transformer để chuẩn hóa câu hỏi trước retrieval, nhưng tính đúng đắn của phép biến đổi phải được kiểm tra theo ý định người dùng. Giữ query gốc, bảo toàn thực thể và ràng buộc, xác minh bản dịch theo glossary, rồi mới gửi query mới tới retriever. Khi không thể chứng minh biến thể giữ đúng ý nghĩa, dùng query gốc hoặc hỏi lại người dùng. Cách xử lý này giúp **SPRING_AI_RAG** tránh việc tìm đúng tài liệu cho một câu hỏi đã bị viết sai.

## 26. Tự kiểm tra

1. Những dấu hiệu nào cho thấy query rewrite đã làm lệch ý định?
2. Rewrite, translation, expansion và decomposition khác nhau ở mục tiêu nào?
3. Vì sao cần lưu output sau từng transformer thay vì chỉ query cuối?
4. Những thành phần ngữ nghĩa nào phải được bảo toàn khi rewrite?
5. Các lỗi translation nào thường gặp với thuật ngữ chuyên ngành, ngày và identifier?
6. Làm thế nào phân biệt transformer drift với lỗi embedding hoặc retrieval?
7. Vì sao cần giữ original query bất biến?
8. Khi nào nên fallback về query gốc và khi nào cần yêu cầu làm rõ?
9. Spring AI cung cấp những query transformer nào và ứng dụng cần tự kiểm soát điều gì?
10. Những test nào cần có trong golden set để phát hiện regression của rewrite/translation?
