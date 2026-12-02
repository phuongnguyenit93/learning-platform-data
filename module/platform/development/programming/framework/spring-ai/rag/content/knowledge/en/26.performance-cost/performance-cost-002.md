# Tính số lượt gọi mô hình do rewrite và multi-query

Trong Retrieval-Augmented Generation (RAG), query rewriting và multi-query expansion có thể cải thiện khả năng tìm tài liệu khi câu hỏi mơ hồ, thiếu ngữ cảnh hoặc dùng từ khác với tài liệu. Đổi lại, các bước này có thể gọi thêm chat model, tạo thêm embedding và phát sinh nhiều truy vấn tới vector store. Nếu chỉ nhìn số câu hỏi của người dùng hoặc số lần gọi model cuối cùng để trả lời, nhóm phát triển sẽ đánh giá thiếu chi phí thực tế của pipeline.

Để ước lượng chính xác, cần phân biệt **lượt gọi ChatModel**, **lượt gọi EmbeddingModel**, **lượt truy vấn kho dữ liệu** và **số query variant được sinh ra**. Đây là các đơn vị khác nhau. Một lần gọi LLM có thể sinh ra nhiều query variant; mỗi variant có thể dẫn tới một truy vấn vector riêng; vector store có thể gọi embedding provider một lần cho mỗi query hoặc gom nhiều query theo khả năng adapter. Không thể lấy số variant làm số lượt gọi chat model.

Trong **SPRING_AI_RAG**, Spring AI cung cấp các abstraction như **QueryTransformer**, **RewriteQueryTransformer**, **CompressionQueryTransformer**, **MultiQueryExpander**, **DocumentRetriever**, **VectorStore** và **ChatClient** để xây dựng pipeline. Ứng dụng cần quyết định bước nào chạy, số biến thể cần tạo, có giữ query gốc hay không, cách batching, retry, cache và điều kiện bật/tắt theo từng loại câu hỏi. Bài này đưa ra cách đếm từng loại lời gọi, lập công thức chi phí, tính tác động latency và đo thực tế trong Spring AI.

## 1. Phân biệt bốn con số thường bị nhầm

Khi một câu hỏi đi qua rewrite và multi-query, cần ghi nhận ít nhất bốn đại lượng:

| Đại lượng | Ý nghĩa | Ví dụ |
|---|---|---|
| ChatModel invocation | Một lần ứng dụng yêu cầu chat model xử lý prompt | Một lần rewrite hoặc một lần expansion |
| Query variant | Một câu truy vấn độc lập được tạo ra để tìm kiếm | Query gốc, query viết lại, ba biến thể |
| Embedding request/item | Request gửi tới embedding provider và số văn bản được embed | Một request batch chứa bốn query |
| Retrieval request | Một truy vấn thực tế gửi tới vector store hoặc search backend | Bốn query × hai nguồn = tối đa tám lượt truy vấn |

Một lần gọi ChatModel có thể trả về một danh sách gồm bốn query variant. Khi đó số query variant là bốn nhưng số ChatModel invocation để tạo chúng vẫn là một. Ngược lại, nếu ứng dụng gọi một model riêng cho từng sub-question, số invocation sẽ tăng theo số sub-question.

Tương tự, một lần gọi VectorStore không nhất thiết là một lần gọi EmbeddingModel. Adapter có thể tự embed query bên trong, dùng vector đã có, hoặc dùng API batch. Vì vậy, khi tính chi phí phải đo theo từng ranh giới provider và backend, không suy ra một con số từ con số khác.

## 2. Rewrite query thường phát sinh bao nhiêu lượt gọi?

Rewrite query dùng một chat model để chuyển câu hỏi hiện tại thành một query phù hợp hơn với retrieval. Ví dụ:

~~~text
History:
Người dùng đang hỏi về chính sách bảo hành pin của mẫu X.

Original query:
Còn trường hợp đã thay pin một lần thì sao?

Rewritten query:
Theo chính sách bảo hành pin của mẫu X, thiết bị đã thay pin một lần
có còn đủ điều kiện bảo hành không?
~~~

Với một lần rewrite thông thường:

- Một input query được gửi tới một transformer.
- Transformer gọi ChatModel một lần để tạo query mới.
- Kết quả thường là một query đã được viết lại.
- Retriever sử dụng query mới để tìm kiếm.

Do đó, rewrite một lần thường làm tăng **một ChatModel invocation** cho mỗi request đủ điều kiện chạy rewrite. Nếu transformer chỉ chạy khi phát hiện câu hỏi phụ thuộc history, câu hỏi độc lập có thể không phát sinh lượt gọi này.

Một số pipeline có thể có nhiều bước model-backed như compression history, rewrite, translation hoặc intent classification. Nếu mỗi bước dùng một lần gọi ChatModel riêng, tổng số invocation là tổng số bước thực sự được thực thi. Không nên gộp chúng thành một lượt chỉ vì cùng phục vụ chuẩn bị query.

## 3. Multi-query expansion thường phát sinh bao nhiêu lượt gọi?

Multi-query expansion dùng LLM tạo nhiều cách diễn đạt hoặc các sub-query từ một câu hỏi. Mục tiêu là tăng recall khi một cách diễn đạt duy nhất không khớp với cách dùng từ trong tài liệu.

Ví dụ, câu hỏi “Làm sao khôi phục tài khoản bị khóa?” có thể được mở rộng thành:

1. Quy trình mở khóa tài khoản người dùng.
2. Điều kiện xác minh danh tính khi tài khoản bị khóa.
3. Các nguyên nhân khiến hệ thống khóa tài khoản.
4. Cách gửi yêu cầu hỗ trợ để khôi phục quyền truy cập.

Nếu **MultiQueryExpander** được cấu hình để sinh bốn biến thể trong một prompt và một response, thông thường chỉ có **một ChatModel invocation** để tạo cả bốn query. Số bốn là số biến thể, không phải bốn lượt gọi LLM.

Sau đó, mỗi query variant có thể được gửi tới retriever. Nếu có bốn query và một vector store, pipeline có thể thực hiện bốn retrieval requests. Nếu truy vấn hai nguồn độc lập cho từng variant, có thể có tối đa tám retrieval requests. Đây là lượt gọi search backend, không phải lượt gọi ChatModel.

Số biến thể thực tế phụ thuộc cấu hình expander, prompt, cách phân rã câu hỏi và việc có giữ query gốc hay không. Không nên giả định một giá trị mặc định cố định giữa các phiên bản Spring AI.

## 4. Tính tổng ChatModel invocation cho một request

Đặt:

- \(R\): số lần rewrite được thực thi.
- \(M\): số lần multi-query expansion được thực thi.
- \(D\): số lần query decomposition hoặc sub-question generation được thực thi.
- \(C\): số lần compression/translation/classification có dùng ChatModel.
- \(K\): số lần reranking hoặc document decision có dùng ChatModel.
- \(G\): số lần gọi ChatModel để tạo câu trả lời.
- \(A\): số lần gọi ChatModel cho các advisor hoặc bước phụ khác.

Tổng số ChatModel invocation ở mức ứng dụng:

\[
N_{chat} = R + M + D + C + K + G + A
\]

Đây là số lần gọi logic trước retry. Nếu một bước được bỏ qua theo điều kiện, biến tương ứng bằng 0. Nếu một bước được gọi hai lần để sửa output hoặc xử lý nhiều sub-question, phải tính cả hai.

Với một pipeline chỉ có rewrite, multi-query và answer generation:

\[
N_{chat} = R + M + G
\]

Nếu cả rewrite và expansion đều chạy đúng một lần, sau đó tạo câu trả lời đúng một lần:

\[
N_{chat} = 1 + 1 + 1 = 3
\]

Con số này là ba lần gọi ChatModel cho một request, không phải sáu hoặc bảy lần chỉ vì expansion tạo ra nhiều query variant.

## 5. Bảng so sánh các cấu hình thường gặp

Giả sử mỗi request chỉ có một câu hỏi, answer generation chạy một lần, chưa tính retry, reranker hoặc model-based filter:

| Cấu hình | Rewrite calls | Expansion calls | Answer calls | Tổng ChatModel calls |
|---|---:|---:|---:|---:|
| Không rewrite, không multi-query | 0 | 0 | 1 | 1 |
| Rewrite một lần | 1 | 0 | 1 | 2 |
| Multi-query một lần, sinh 4 variants | 0 | 1 | 1 | 2 |
| Rewrite rồi multi-query một lần | 1 | 1 | 1 | 3 |
| Hai sub-question, mỗi câu được rewrite riêng và mở rộng riêng | 2 | 2 | 1 | 5 |

Bảng giả định mỗi transformer gọi ChatModel một lần cho một lần thực thi. Nếu ứng dụng tạo một prompt gộp cho hai sub-question thì số invocation có thể khác; cần đo implementation thực tế.

## 6. Số query variant và số retrieval requests

Đặt:

- \(V\): số query variant được gửi tới retrieval sau toàn bộ bước biến đổi.
- \(S\): số nguồn retrieval được truy vấn cho mỗi variant.
- \(F\): số lượt retrieval requests.

Nếu mọi variant đều được gửi tới mọi nguồn:

\[
F = V \times S
\]

Ví dụ:

| Query variants | Số nguồn | Retrieval requests |
|---:|---:|---:|
| 1 | 1 | 1 |
| 4 | 1 | 4 |
| 4 | 2 | 8 |
| 6 | 3 | 18 |

Nếu router chỉ gửi từng variant tới một số nguồn, hãy tính theo số cặp query-source thực tế thay vì nhân toàn bộ. Nếu một retriever hỗ trợ batch search, số request mạng có thể ít hơn số query được xử lý; vẫn phải ghi nhận số query và số item để hiểu tải.

Khi kết hợp rewrite và expansion, cần định nghĩa rõ expansion nhận query nào:

- Rewrite tạo một query chuẩn hóa, rồi expansion sinh \(V\) biến thể từ query đó.
- Expansion có thể giữ query gốc trong danh sách kết quả nếu được cấu hình.
- Một số pipeline giữ cả original query và các rewritten variants.

Không cộng query gốc hai lần. Hãy đếm danh sách query cuối cùng thực sự được gửi tới retriever.

## 7. Multi-query không nhất thiết tạo một embedding request cho mỗi variant

Nếu vector store nhận văn bản query và tự tạo embedding, mỗi variant có thể làm phát sinh một thao tác embedding. Nhưng số request tới provider phụ thuộc adapter và khả năng batching.

Đặt:

- \(V\): số query text cần embedding.
- \(B\): số text tối đa có thể gửi trong một embedding batch theo adapter/provider.
- \(E\): số embedding requests nếu ứng dụng gom batch tối đa.

Ước lượng:

\[
E = \left\lceil \frac{V}{B} \right\rceil
\]

Nếu adapter chỉ embed từng query một, \(B=1\), do đó \(E=V\). Nếu adapter có thể embed cả danh sách trong một request, số request có thể nhỏ hơn \(V\). Giới hạn batch thực tế còn phụ thuộc provider, token limit, payload size và cách vector store adapter triển khai.

Ngoài số request, cần ghi số embedding input items và tổng token văn bản được embed. Một batch gồm tám query vẫn xử lý tám văn bản, nên chi phí embedding có thể gần tương ứng với tổng token của cả tám query dù chỉ có một HTTP request.

## 8. Ví dụ tính đầy đủ cho rewrite kết hợp multi-query

Giả sử một request có cấu hình:

- Rewrite query một lần.
- Multi-query expansion sinh ba biến thể, có bao gồm query gốc trong danh sách cuối nên tổng cộng ba query.
- Một vector store.
- Embedding provider chỉ nhận một query mỗi request.
- Answer generation một lần.
- Không có reranker, retry hoặc compression.

Kết quả:

| Thành phần | Số lượt |
|---|---:|
| ChatModel rewrite | 1 |
| ChatModel multi-query expansion | 1 |
| ChatModel answer generation | 1 |
| Tổng ChatModel invocations | 3 |
| Query variants | 3 |
| Embedding requests | 3 |
| Vector retrieval requests | 3 |

Nếu cùng cấu hình nhưng embedding adapter hỗ trợ batch ba query trong một request, embedding requests có thể giảm còn một, nhưng vẫn có ba query được embed. Tổng ChatModel invocations vẫn là ba.

Nếu truy vấn thêm một keyword search backend cho mỗi variant, có thêm ba retrieval requests tới keyword engine. Chúng không làm tăng ChatModel calls nếu keyword search không gọi model.

## 9. Tính chi phí theo từng loại model call

Không phải mọi ChatModel invocation có cùng chi phí. Rewrite và expansion thường có output ngắn hơn answer generation, nhưng prompt có thể chứa history dài hoặc nhiều ví dụ. Vì vậy, nên tính theo input/output tokens của từng stage.

Đặt:

- \(P_i\): giá trên một triệu input tokens của model ở stage \(i\).
- \(Q_i\): giá trên một triệu output tokens của model ở stage \(i\).
- \(T^{in}_i\): input tokens của stage \(i\).
- \(T^{out}_i\): output tokens của stage \(i\).

Chi phí ChatModel:

\[
Cost_{chat} =
\sum_i \left(
\frac{T^{in}_i P_i}{10^6} +
\frac{T^{out}_i Q_i}{10^6}
\right)
\]

Chi phí embedding:

\[
Cost_{embedding} =
\frac{T_{embedding} \times P_{embedding}}{10^6}
\]

Tổng chi phí truy xuất còn có thể bao gồm:

\[
Cost_{request} =
Cost_{chat} + Cost_{embedding} +
Cost_{vectorDB} + Cost_{keyword} + Cost_{rerank} + Cost_{infra}
\]

Các mức giá phụ thuộc provider, model, khu vực, tier và thời điểm. Dùng bảng giá thực tế của deployment để tính; không lấy một giá chung cho mọi model. Nếu reranker hoặc compression dùng model riêng, phải tính vào đúng nhóm chi phí tương ứng.

## 10. Ví dụ ước lượng chi phí bằng token

Giả sử một request có:

| Stage | Input tokens | Output tokens |
|---|---:|---:|
| Rewrite | 900 | 90 |
| Multi-query expansion | 500 | 220 |
| Answer generation | 5.000 | 500 |

Tổng:

- Input: 6.400 tokens.
- Output: 810 tokens.
- Tổng token qua ChatModel: 7.210 tokens.
- Số ChatModel invocations: 3.

Nếu bỏ rewrite và multi-query, chỉ còn answer generation:

- Input: 5.000 tokens.
- Output: 500 tokens.
- Số ChatModel invocations: 1.

Phần chi phí tăng thêm không chỉ là hai request. Rewrite và expansion có input/output tokens riêng; expansion có thể làm tăng số embedding và vector search; retrieval nhiều hơn cũng có thể làm tăng context size nếu joiner không deduplicate. Cần đo toàn bộ đường đi để tránh chỉ nhìn giá token của hai prompt phụ.

## 11. Tác động đến latency: tuần tự và song song

Rewrite và multi-query thường là hai bước có phụ thuộc nếu expansion dùng query đã rewrite:

~~~text
User query
   |
Rewrite model call
   |
Multi-query model call
   |
Generate V query variants
   |
Embedding / retrieval fan-out
   |
Merge / rerank / context build
   |
Answer model call
~~~

Nếu rewrite và expansion phải chạy tuần tự, thời gian tiền xử lý gần bằng tổng latency của hai lần gọi model, cộng thời gian retrieval và merge:

\[
T_{pre} \approx T_{rewrite} + T_{expand} +
T_{embedding/retrieval} + T_{merge}
\]

Các truy vấn retrieval theo từng variant có thể chạy song song. Khi đó thời gian chờ nhóm retrieval gần với truy vấn chậm nhất cộng overhead, không phải tổng latency của tất cả query. Tuy nhiên, parallel fan-out làm tăng tải đồng thời lên vector store và embedding provider.

Nếu rewrite và expansion độc lập, có thể cân nhắc chạy song song trên query gốc, nhưng kết quả sẽ khác pipeline rewrite-then-expand. Chỉ làm vậy khi chất lượng đã được đánh giá; không thay đổi thứ tự chỉ để giảm latency.

## 12. Đếm retry và fallback đúng cách

Một lời gọi logic có thể phát sinh nhiều lần thử:

- Timeout trước khi provider trả kết quả.
- HTTP 429 hoặc lỗi tạm thời.
- Output không parse được và ứng dụng yêu cầu sửa lại.
- Fallback sang model khác.
- Retry theo chính sách của SDK, framework hoặc gateway.

Phải phân biệt:

- **Logical invocation:** một yêu cầu nghiệp vụ, ví dụ rewrite một query.
- **Provider attempt:** mỗi lần gửi request tới model provider.
- **Successful response:** lần thử trả kết quả được chấp nhận.

Nếu rewrite có một logical invocation nhưng provider attempt hai lần do retry, chi phí thực tế có thể gồm cả hai lần gửi nếu provider tính phí. Không giả định retry luôn miễn phí hoặc luôn được tính như một lần.

Một công thức tổng quát:

\[
N_{attempts} = \sum_{j=1}^{N_{logical}} attempts_j
\]

Khi báo cáo, ghi cả số logical invocations và provider attempts. Nếu chỉ đếm lần thành công, dashboard sẽ đánh giá thấp chi phí khi có retry hoặc lỗi.

## 13. Cache làm thay đổi số lượt gọi như thế nào?

Cache có thể tránh lặp lại một số bước:

| Cache | Có thể giảm | Điều kiện cache key |
|---|---|---|
| Rewrite result | ChatModel rewrite calls | Query, relevant history, prompt version, model, language |
| Multi-query result | ChatModel expansion calls | Canonical query, expander prompt/model/version, config |
| Query embedding | Embedding requests | Exact query text, embedding model/version, preprocessing |
| Retrieval result | Vector/keyword search | Query/embedding, tenant, ACL, filter, index/corpus version |
| Final answer | Answer generation calls | Query, context/evidence version, prompt/model, user scope và policy |

Cache hit có thể làm số invocation của stage tương ứng bằng 0 cho request đó. Nhưng cache key thiếu history hoặc model version có thể trả query rewrite sai ngữ cảnh. Cache retrieval không được chia sẻ giữa tenant nếu quyền truy cập khác nhau.

Không cache query rewrite chỉ theo câu hỏi cuối nếu rewrite phụ thuộc conversation history. Không cache multi-query output qua lần đổi prompt hoặc số variant mà không invalidation. Cần theo dõi hit rate, miss rate và số lượt gọi thực sự được tránh.

## 14. Khi nào nên chạy rewrite và multi-query?

Không nên bật cả hai cho mọi request. Mỗi bước cần có một mục tiêu:

| Đặc điểm câu hỏi | Rewrite | Multi-query |
|---|---|---|
| Câu hỏi độc lập, rõ ràng | Thường không cần | Thường không cần |
| Có đại từ hoặc tham chiếu vào history | Có thể cần để làm rõ thực thể | Chỉ khi cần thêm cách diễn đạt sau khi đã làm rõ |
| Câu hỏi dùng thuật ngữ khác tài liệu | Có thể chuẩn hóa | Có thể hữu ích để tạo biến thể từ đồng nghĩa |
| Câu hỏi nhiều khía cạnh | Có thể viết lại thành câu rõ hơn | Có thể dùng để tăng coverage theo các khía cạnh |
| Query rất ngắn, mơ hồ | Rewrite hoặc hỏi lại | Không nên mở rộng một ý chưa rõ thành nhiều suy đoán |
| Từ khóa chính xác như mã lỗi/ID | Cẩn trọng, tránh thay đổi token | Có thể làm nhiễu nếu sinh biến thể không cần thiết |

Với query có ID, mã hợp đồng, version, số tiền, phủ định hoặc điều kiện, phải kiểm tra transformer giữ nguyên các ràng buộc. Nếu không chắc ý định, hỏi lại người dùng thay vì tạo nhiều biến thể dựa trên giả định.

## 15. Chọn số lượng query variant theo lợi ích biên

Tăng số variant thường tăng recall ở một mức nào đó, nhưng cũng làm tăng embedding, retrieval, merge và context noise. Không nên chọn số variant lớn chỉ vì model có thể tạo được.

Có thể đánh giá theo từng mức \(V\):

| Số variants | Điều cần đo |
|---:|---|
| 1 | Baseline với query gốc hoặc query đã rewrite |
| 2 | Recall tăng thêm có đáng kể không? |
| 3 | Có tìm được evidence mới hay chỉ lặp lại? |
| 4–5 | Mức tăng chất lượng có còn đủ bù chi phí và latency? |
| Cao hơn | Có tăng duplicate/noise hoặc vượt context budget không? |

Một tiêu chí đơn giản:

\[
MarginalBenefit(V) =
Quality(V) - Quality(V-1)
\]

So sánh marginal benefit với marginal cost và latency. Nếu tăng từ ba lên năm variants chỉ tăng recall rất nhỏ nhưng làm retrieval requests gần gấp đôi, cấu hình ba variants có thể phù hợp hơn. Ngưỡng chấp nhận cần dựa trên dataset và mục tiêu sản phẩm.

## 16. Multi-query và query decomposition không giống nhau

Hai kỹ thuật đều có thể tạo nhiều query nhưng phục vụ mục tiêu khác:

- **Multi-query expansion:** tạo nhiều cách diễn đạt của cùng một ý định để tăng khả năng khớp tài liệu.
- **Query decomposition:** chia một câu hỏi phức hợp thành các câu hỏi con cần bằng chứng riêng.

Ví dụ câu hỏi “So sánh thời hạn bảo hành và quy trình đổi pin của mẫu A với mẫu B” có thể được decomposition thành các sub-question về bảo hành mẫu A, bảo hành mẫu B, đổi pin mẫu A và đổi pin mẫu B. Mỗi sub-question có thể tiếp tục được mở rộng thành nhiều variant.

Nếu có \(D\) sub-question và mỗi sub-question sinh \(V\) variant, tổng số retrieval query có thể lên tới:

\[
Q_{retrieval} = D \times V
\]

Nhưng số ChatModel calls không nhất thiết là \(D \times V\). Nếu một lần decomposition tạo ra toàn bộ sub-question và một lần expansion xử lý danh sách, có thể chỉ có một hoặc một số ít invocation cho từng stage. Nếu ứng dụng gọi model riêng cho từng sub-question, invocation sẽ tăng tương ứng. Cần đo theo cách implementation thực tế.

## 17. Ví dụ pipeline có điều kiện trong Spring AI

Một service có thể quyết định transformer theo loại câu hỏi trước khi gọi retriever. Các interface Query, QueryTransformer và QueryExpander thuộc mô hình RAG của Spring AI; phần chọn chiến lược theo policy là logic ứng dụng.

Ví dụ minh họa luồng điều phối:

~~~java
Query prepared = new Query(userQuestion);

if (policy.requiresHistoryRewrite(userQuestion, history)) {
    prepared = rewriteQueryTransformer.transform(prepared);
}

List<Query> queries;
if (policy.requiresMultiQuery(prepared)) {
    queries = multiQueryExpander.expand(prepared);
}
else {
    queries = List.of(prepared);
}

List<Document> candidates = documentRetriever.retrieve(queries);
List<Document> context = documentPostProcessor.process(candidates);
String answer = answerGenerator.generate(userQuestion, context);
~~~

Đây là pseudocode mô tả thứ tự và điểm đếm, không phải một method signature hoàn chỉnh áp dụng cho mọi phiên bản Spring AI. Cần kiểm tra kiểu tham số và API của QueryExpander/DocumentRetriever ở dependency đang dùng. **policy** và **answerGenerator** cùng quyết định chạy transformer là thành phần ứng dụng.

Điểm cần đo:

- Counter rewrite tăng khi transformer thực sự được gọi.
- Counter multi-query tăng khi expander thực sự được gọi.
- Ghi số query variants sau expansion.
- Ghi số embedding items và provider requests.
- Ghi số retrieval requests theo source.
- Ghi số tài liệu trước/sau merge và post-processing.
- Ghi số ChatModel calls cho answer generation riêng.

## 18. Đo lượt gọi thực tế bằng Micrometer

Nên tạo metric theo stage thay vì chỉ đếm tổng request:

~~~java
import io.micrometer.core.instrument.MeterRegistry;

class RagCallMetrics {

    private final MeterRegistry registry;

    RagCallMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void recordRewrite() {
        registry.counter("rag.model.invocations", "stage", "rewrite")
            .increment();
    }

    void recordMultiQuery() {
        registry.counter("rag.model.invocations", "stage", "multi_query")
            .increment();
    }

    void recordAnswer() {
        registry.counter("rag.model.invocations", "stage", "answer")
            .increment();
    }

    void recordQueryVariants(int count) {
        registry.summary("rag.query.variants").record(count);
    }

    void recordRetrievalRequest(String source) {
        registry.counter("rag.retrieval.requests", "source", source)
            .increment();
    }
}
~~~

Đây là instrumentation do ứng dụng định nghĩa. Đặt counter tại ranh giới thực sự gọi model hoặc retriever; nếu đặt trước cache lookup, counter có thể đếm cả những lần không gửi request. Nếu cần đếm provider attempts, instrument ở HTTP client/provider boundary hoặc lấy usage/telemetry do provider cung cấp.

Không dùng raw query, conversation ID, document ID, tenant ID hoặc user ID làm metric tag vì cardinality có thể tăng không giới hạn và làm lộ dữ liệu. Dùng tag có tập giá trị nhỏ như stage, model family, source type và result. Trace/log chi tiết cần tuân theo quyền và retention.

## 19. Tính chi phí trung bình theo request volume

Giả sử có \(U\) user requests trong một khoảng thời gian. Tỷ lệ request chạy rewrite là \(p_r\), tỷ lệ chạy multi-query là \(p_m\), và mỗi stage chỉ chạy tối đa một lần:

\[
N_{rewrite} = U \times p_r
\]

\[
N_{multi} = U \times p_m
\]

\[
N_{answer} = U
\]

\[
N_{chat} = U(1 + p_r + p_m)
\]

Ví dụ, với 100.000 user requests/tháng, 30% chạy rewrite và 20% chạy multi-query:

| Stage | Tỷ lệ | Số logical invocations |
|---|---:|---:|
| Answer generation | 100% | 100.000 |
| Rewrite | 30% | 30.000 |
| Multi-query | 20% | 20.000 |
| Tổng | — | 150.000 |

Trong ví dụ, 150.000 là số ChatModel logical invocations, chưa tính retry, query decomposition, reranker hoặc compression. Nếu 20.000 expansion invocations sinh trung bình bốn variants, có 80.000 variant outputs (hoặc số khác nếu bao gồm query gốc), nhưng không có nghĩa 80.000 ChatModel calls.

Nếu cả rewrite và multi-query cùng chạy trên 10% request, cần xác định hai tỷ lệ có giao nhau hay không. Công thức tổng quát dùng số request thực tế chạy từng stage; không cộng tỷ lệ một cách mù quáng nếu các nhóm được định nghĩa chồng lấp và có nhiều lần thực thi.

## 20. Dự báo chi phí khi có retries và nhiều sub-question

Với request phức tạp, nên tính theo số lần thực thi từng stage:

\[
N_{chat} =
\sum_{u=1}^{U}
(R_u + M_u + D_u + C_u + K_u + G_u)
\]

Trong đó mỗi biến là số logical invocations thực tế của request \(u\), có thể lớn hơn một nếu stage chạy theo từng sub-question hoặc cần sửa output. Sau đó tính provider attempts để ước lượng hóa đơn thực tế.

Ví dụ:

- 1 lần rewrite.
- 1 lần decomposition.
- 3 sub-question, mỗi câu được expansion riêng một lần.
- 1 lần reranking.
- 1 lần answer generation.

Tổng logical ChatModel invocations là:

\[
1 + 1 + 3 + 1 + 1 = 7
\]

Nếu một lần expansion duy nhất xử lý cả ba sub-question, tổng có thể là năm thay vì bảy. Cách đóng gói prompt và API quyết định số invocation; số query được sinh ra không tự quyết định số lần gọi model.

## 21. Tối ưu mà không làm mất chất lượng retrieval

Các biện pháp có thể giảm chi phí:

- Chỉ rewrite khi query phụ thuộc history hoặc có cấu trúc mơ hồ.
- Chỉ chạy multi-query khi baseline cho thấy recall của một query còn thấp.
- Dùng một lần expansion để sinh danh sách variants thay vì gọi riêng từng variant.
- Giới hạn số variants và loại trùng trước retrieval.
- Dùng batch embedding khi provider và adapter hỗ trợ.
- Chạy retrieval song song với bounded concurrency.
- Cache kết quả transformer theo query, history và version.
- Bỏ qua reranker hoặc compression khi không cần và đã có đánh giá chứng minh.
- Dùng model nhỏ hơn cho query transformation nếu chất lượng được kiểm chứng.
- Đặt deadline và retry budget cho từng stage.

Không giảm số variant bằng cách loại bỏ các query mang điều kiện quan trọng. Không dùng cache chung giữa tenant hoặc giữa các phiên bản corpus. Mọi tối ưu phải được đo trên retrieval recall, context coverage, faithfulness, citation accuracy và latency.

## 22. Quy trình benchmark để chọn số lượt gọi phù hợp

Để chọn có dùng rewrite, multi-query hoặc cả hai:

1. Tạo baseline chỉ dùng query gốc.
2. Chạy cấu hình rewrite-only.
3. Chạy cấu hình multi-query-only với nhiều mức variant.
4. Chạy cấu hình rewrite-then-multi-query nếu có lý do cần cả hai.
5. Dùng cùng golden dataset và corpus snapshot.
6. Đo ChatModel invocations, provider attempts, token input/output.
7. Đo embedding requests/items, retrieval requests và số nguồn.
8. Đo Recall@k, Precision@k, MRR/nDCG, context coverage và answer quality.
9. Đo latency p50/p95/p99, cost/request và tỷ lệ lỗi.
10. So sánh paired theo domain, ngôn ngữ và độ khó.
11. Chọn cấu hình có lợi ích chất lượng phù hợp với ngân sách và SLO.
12. Đặt policy bật/tắt theo nhóm query và tiếp tục theo dõi production.

Không chọn cấu hình chỉ vì nó có Recall@k cao nhất. Nếu expansion tạo nhiều tài liệu nhiễu, context budget có thể bị chiếm chỗ và answer faithfulness giảm. Chất lượng end-to-end mới là mục tiêu cuối cùng.

## 23. Những lỗi thường gặp

- **Đếm mỗi query variant thành một ChatModel call:** nhầm số output của một lần expansion với số lần gọi model.
- **Bỏ qua embedding calls:** chỉ tính ChatModel mà quên vector store có thể embed từng query.
- **Không phân biệt retrieval requests và model calls:** làm sai dự báo tải và hóa đơn.
- **Cộng query gốc hai lần:** không xác định rõ expander có include original hay không.
- **Không tính retry:** số logical calls thấp hơn số provider attempts thực tế.
- **Bật rewrite và expansion cho mọi request:** tăng chi phí cả với query vốn đã rõ.
- **Mở rộng quá nhiều variants:** tăng retrieval noise, duplicate và latency.
- **Không đo token từng stage:** prompt rewrite có history dài có thể tốn hơn dự kiến.
- **Không version cache key:** dùng kết quả rewrite/expansion cũ sau khi đổi prompt hoặc model.
- **Không đo batching:** nhầm số item embedding với số request mạng.
- **Chỉ tối ưu số lần gọi:** làm giảm recall, coverage hoặc citation accuracy.

## 24. Quy trình áp dụng trong Spring AI RAG

Khi tính số lượt gọi mô hình do rewrite và multi-query, hãy thực hiện theo trình tự:

1. Vẽ pipeline theo từng stage: rewrite, expansion, decomposition, embedding, retrieval, rerank, compression và answer.
2. Đánh dấu stage nào thực sự gọi ChatModel, stage nào gọi EmbeddingModel và stage nào chỉ gọi search backend.
3. Xác định số logical invocations của mỗi transformer trên một request.
4. Xác định số query variants cuối cùng, kể cả quy tắc giữ query gốc.
5. Tính retrieval requests theo số query-source pairs hoặc batch thực tế.
6. Tính embedding requests và embedding items theo batching của provider/adapter.
7. Cộng retry/fallback thành provider attempts riêng.
8. Đo input/output tokens cho từng model stage và tính cost theo bảng giá tương ứng.
9. Đo latency tuần tự, fan-out và queueing riêng.
10. Dùng Micrometer counters/Observation theo stage; không gắn dữ liệu nhạy cảm vào metric tags.
11. Benchmark rewrite-only, multi-query-only và kết hợp trên cùng dataset.
12. Bật chiến lược theo điều kiện và theo dõi chất lượng, latency, cost sau triển khai.

Trong Spring AI, QueryTransformer và MultiQueryExpander giúp tổ chức các bước chuẩn bị query; VectorStoreDocumentRetriever và các adapter thực hiện retrieval. Để dự báo chi phí chính xác, ứng dụng phải đo số lần gọi thật ở từng ranh giới. Một lần expansion có thể tạo nhiều query nhưng chỉ cần một ChatModel invocation; chính số query cuối cùng, cách batching và số nguồn mới quyết định lượng embedding và retrieval phát sinh. Tách rõ các con số này giúp thiết kế RAG vừa đáp ứng chất lượng tìm kiếm vừa giữ được ngân sách và độ trễ.

## 25. Tự kiểm tra

1. Vì sao số query variants không bằng số ChatModel invocations?
2. Một lần MultiQueryExpander tạo bốn variants có thể chỉ phát sinh bao nhiêu ChatModel invocation?
3. Nếu rewrite chạy một lần, expansion chạy một lần và answer generation chạy một lần, tổng ChatModel calls là bao nhiêu?
4. Vì sao số retrieval requests có thể là số variants nhân số nguồn?
5. Batching ảnh hưởng thế nào tới số embedding requests và số embedding items?
6. Cần phân biệt logical invocation và provider attempt trong trường hợp retry ra sao?
7. Những trường nào phải có trong cache key của rewrite và multi-query result?
8. Khi nào nên bật rewrite, khi nào nên bật multi-query?
9. Vì sao cần benchmark rewrite-only, multi-query-only và kết hợp trên cùng golden dataset?
10. Những metric chất lượng nào cần theo dõi cùng cost và latency?
