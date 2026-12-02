# topK và giới hạn số đoạn được trả về

Trong ứng dụng Retrieval-Augmented Generation (RAG), truy xuất vector thường trả về nhiều đoạn tài liệu có độ tương đồng với câu hỏi. Tham số `topK` giới hạn số kết quả mà bước tìm kiếm yêu cầu lấy về. Chọn `topK` ảnh hưởng trực tiếp đến khả năng tìm đủ bằng chứng, lượng ngữ cảnh gửi cho mô hình ngôn ngữ, độ trễ và chi phí.

Nếu `topK` quá thấp, đoạn quan trọng có thể nằm ngoài danh sách kết quả. Nếu `topK` quá cao, hệ thống có thể đưa nhiều đoạn nhiễu hoặc lặp lại vào prompt, làm tăng token và khiến mô hình khó tập trung. Vì vậy, `topK` cần được chọn dựa trên chất lượng truy xuất và ngân sách context, đồng thời phối hợp với similarity threshold, metadata filter, reranking và bước chọn đoạn cuối cùng.

Bài học thuộc chương **Truy xuất vector** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Giải thích `topK` giới hạn kết quả truy xuất như thế nào trong Spring AI.
- Phân biệt số candidate được tìm kiếm với số đoạn thực sự đưa vào prompt.
- Đánh giá ảnh hưởng của `topK` đến recall, precision, độ trễ và chi phí.
- Kết hợp `topK` với similarity threshold và metadata filter.
- Thiết kế bước reranking, loại trùng và giới hạn context theo token.
- Điều chỉnh `topK` bằng bộ câu hỏi đánh giá thay vì chọn một giá trị cố định theo cảm tính.

## 1. `topK` là gì?

`topK` là số lượng kết quả tối đa mà một truy vấn tìm kiếm yêu cầu lấy về từ vector store. Với câu hỏi đầu vào, hệ thống tạo embedding truy vấn, so sánh với các vector đã lưu, xếp hạng theo độ tương đồng và trả về tối đa K tài liệu hoặc chunk phù hợp nhất theo chiến lược của vector store.

Ví dụ, nếu `topK=5`, truy vấn yêu cầu tối đa năm kết quả. Vector store có thể trả ít hơn năm kết quả nếu chỉ có ít bản ghi phù hợp, nếu similarity threshold loại các kết quả yếu hoặc nếu metadata filter thu hẹp tập dữ liệu.

`topK` không có nghĩa là:

- Số lượng tài liệu gốc trong kho.
- Số lượng chunk được tạo ra trong lúc ingest.
- Số câu trả lời hoặc số nguồn trích dẫn bắt buộc.
- Số đoạn chắc chắn được gửi vào LLM.
- Một ngưỡng điểm tương đồng.

Nó là giới hạn số kết quả của một bước truy xuất. Ứng dụng có thể lấy một tập candidate lớn hơn, rồi chọn một tập con nhỏ hơn để đưa vào prompt.

## 2. Luồng truy xuất và vị trí của `topK`

Một luồng RAG phổ biến có các bước:

1. Nhận câu hỏi và xác định danh tính, tenant cùng phạm vi dữ liệu được phép truy cập.
2. Chuẩn hóa hoặc viết lại câu hỏi nếu cần.
3. Tạo embedding cho câu hỏi.
4. Tìm kiếm trong vector store với `topK` và các bộ lọc phù hợp.
5. Loại kết quả không đạt ngưỡng hoặc không còn hiệu lực.
6. Có thể rerank, loại trùng hoặc tăng tính đa dạng của kết quả.
7. Chọn số đoạn phù hợp với ngân sách context.
8. Ghép các đoạn cùng thông tin nguồn vào prompt để LLM trả lời.

```mermaid
flowchart TD
    Q[Câu hỏi] --> E[Tạo query embedding]
    E --> R[Vector search: topK candidates]
    F[Metadata filter và quyền truy cập] --> R
    R --> T[Similarity threshold]
    T --> X[Rerank / loại trùng / tăng đa dạng]
    X --> B[Chọn đoạn theo token budget]
    B --> P[Ghép context và citation]
    P --> L[LLM]
    L --> A[Câu trả lời có nguồn]
```

Ở đây, `topK` kiểm soát số candidate ở bước vector search. Các bước sau có thể tiếp tục loại bớt, vì vậy số đoạn cuối cùng thường nhỏ hơn hoặc bằng số candidate ban đầu.

## 3. Cấu hình `topK` với Spring AI

Spring AI cung cấp `SearchRequest` để mô tả truy vấn tìm kiếm và `VectorStore` để thực hiện similarity search. Ví dụ:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .build();

List<Document> candidates = vectorStore.similaritySearch(request);
```

Trong ví dụ, ứng dụng yêu cầu tối đa tám `Document` phù hợp với `question`. Giá trị `8` chỉ là giá trị minh họa; cần điều chỉnh theo dữ liệu, vector store, model và ngân sách context của ứng dụng.

Có thể đặt thêm similarity threshold nếu implementation và phiên bản Spring AI đang dùng hỗ trợ:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .similarityThreshold(0.70)
    .build();

List<Document> candidates = vectorStore.similaritySearch(request);
```

Trong ví dụ, `topK` đặt giới hạn số candidate; threshold yêu cầu loại các kết quả có mức tương đồng thấp hơn ngưỡng theo semantics của API. Không nên coi `0.70` là ngưỡng đúng cho mọi model hoặc vector store. Cách biểu diễn score, chiều tăng/giảm và việc áp dụng threshold có thể khác giữa các implementation; hãy kiểm tra tài liệu của vector store đang dùng.

Nếu không cấu hình `topK`, Spring AI hoặc implementation có thể dùng giá trị mặc định. Không nên phụ thuộc vào default khi hành vi truy xuất là một phần quan trọng của chất lượng ứng dụng. Hãy cấu hình rõ và ghi nhận giá trị đã dùng trong trace hoặc cấu hình vận hành.

## 4. `topK` ảnh hưởng đến recall và precision

Khi tăng K, hệ thống thường có cơ hội lấy được nhiều bằng chứng liên quan hơn, nhưng cũng có thể đưa thêm kết quả ít liên quan vào danh sách.

- **Recall@K** đo xem các bằng chứng liên quan cần thiết có xuất hiện trong K kết quả đầu hay không.
- **Precision@K** đo tỷ lệ kết quả trong K kết quả đầu thực sự liên quan.

Ví dụ, một câu hỏi có ba chunk được đánh giá là bằng chứng cần thiết. Vector store xếp hạng các kết quả như sau:

| Thứ hạng | Chunk | Đánh giá |
|---:|---|---|
| 1 | A | Liên quan |
| 2 | B | Liên quan |
| 3 | C | Không liên quan |
| 4 | D | Liên quan |
| 5 | E | Không liên quan |
| 6 | F | Không liên quan |

Trong ví dụ:

| K | Số bằng chứng liên quan được tìm thấy | Recall@K | Precision@K |
|---:|---:|---:|---:|
| 2 | 2/3 | 66,7% | 100% |
| 3 | 2/3 | 66,7% | 66,7% |
| 4 | 3/3 | 100% | 75% |
| 6 | 3/3 | 100% | 50% |

Các tỷ lệ trên chỉ minh họa cách tính với ba bằng chứng liên quan đã được gán nhãn. Chúng cho thấy K lớn hơn có thể cải thiện recall nhưng làm giảm precision nếu các kết quả bổ sung kém liên quan. Giá trị K phù hợp phụ thuộc mục tiêu của ứng dụng và cách xử lý candidate sau truy xuất.

Không nên tối ưu recall hoặc precision một cách tách rời. Nếu ứng dụng cần câu trả lời đầy đủ theo nhiều điều khoản, bỏ sót bằng chứng có thể nghiêm trọng. Nếu ứng dụng cần câu trả lời ngắn dựa trên một quy định cụ thể, nhiều đoạn nhiễu có thể làm mô hình suy diễn sai.

## 5. Chọn `topK` quá thấp hoặc quá cao

| Lựa chọn | Lợi ích | Rủi ro |
|---|---|---|
| K thấp | Ít dữ liệu phải xử lý; prompt ngắn; độ trễ và chi phí thường thấp hơn | Bỏ sót bằng chứng, thiếu ngữ cảnh hoặc không tìm đủ các phần của câu trả lời |
| K cao | Có nhiều candidate hơn; tăng cơ hội tìm được bằng chứng nằm sâu trong xếp hạng | Thêm đoạn nhiễu, trùng lặp; tăng reranking, token, độ trễ và chi phí |

K cao không tự động làm câu trả lời tốt hơn. Nếu các đoạn bổ sung lặp lại cùng một nội dung hoặc mâu thuẫn do khác phiên bản, mô hình có thể bị phân tán. Ngược lại, K quá thấp có thể khiến hệ thống chỉ lấy một đoạn định nghĩa nhưng bỏ sót đoạn quy định ngoại lệ.

Ví dụ, câu hỏi “Nhân viên cần đáp ứng điều kiện nào và trường hợp ngoại lệ ra sao?” có thể cần nhiều chunk: một chunk mô tả điều kiện chung, một chunk mô tả ngoại lệ và một chunk nêu quy trình áp dụng. K nhỏ chỉ lấy đoạn đầu có thể tạo câu trả lời thiếu. K lớn hơn giúp tìm đủ các phần, nhưng vẫn cần lọc phiên bản và loại đoạn không liên quan.

## 6. Phân biệt số candidate với số đoạn đưa vào prompt

Một thiết kế thực tế nên tách ít nhất hai tham số:

- `candidateK`: số kết quả ban đầu lấy từ vector store.
- `contextK`: số đoạn tối đa được giữ lại sau reranking, lọc trùng và kiểm tra ngân sách context.

Thông thường `candidateK` lớn hơn `contextK`. Ví dụ, lấy 20 candidate, rerank và chọn tối đa 5 đoạn để đưa vào prompt. Những con số này chỉ minh họa; cần đánh giá với dữ liệu thực tế.

```text
Vector store: lấy tối đa 20 candidate
    -> lọc theo quyền và hiệu lực
    -> rerank
    -> loại đoạn trùng hoặc gần trùng
    -> giữ tối đa 5 đoạn phù hợp với ngân sách token
    -> đưa vào prompt
```

Lợi ích của cách tách này là có thể tăng khả năng tìm thấy bằng chứng ở giai đoạn đầu mà không buộc LLM phải đọc toàn bộ candidate. Tuy nhiên, candidateK quá cao sẽ làm tăng chi phí truy xuất hoặc reranking; cần cân bằng với độ trễ.

Không nên đặt `contextK` cố định mà bỏ qua độ dài đoạn. Năm chunk ngắn có thể phù hợp với context window, trong khi năm chunk dài có thể vượt ngân sách. Bước chọn cuối cần xét cả số đoạn và số token.

## 7. Kết hợp `topK` với similarity threshold

`topK` và similarity threshold giải quyết hai vấn đề khác nhau:

- `topK` giới hạn số lượng kết quả.
- Similarity threshold giới hạn mức độ tương đồng tối thiểu theo cách tính của implementation.

Có thể hình dung như sau: vector store xếp hạng các kết quả, lấy tối đa K kết quả, rồi chỉ giữ các kết quả đạt điều kiện score. Thứ tự thực thi cụ thể có thể phụ thuộc implementation.

Nếu chỉ dùng `topK`, hệ thống vẫn có thể trả đủ K kết quả ngay cả khi tất cả đều kém liên quan, tùy hành vi của vector store. Nếu chỉ dùng threshold, một truy vấn có thể trả về nhiều kết quả nếu có nhiều bản ghi vượt ngưỡng. Kết hợp hai giới hạn giúp kiểm soát cả số lượng lẫn mức độ phù hợp.

### 7.1. Chọn threshold bằng dữ liệu đánh giá

Không có một ngưỡng similarity chung cho mọi embedding model. Score có thể phụ thuộc metric như cosine similarity, dot product hoặc distance; một số API chuẩn hóa score theo cách riêng. Không so sánh trực tiếp score giữa các model hoặc vector store khác nhau nếu chưa xác nhận cùng semantics.

Để chọn threshold:

1. Tạo bộ câu hỏi đại diện và gán nhãn các đoạn liên quan.
2. Thu thập score của kết quả đúng và sai trên model cùng vector store đang triển khai.
3. Thử nhiều threshold và đo recall, precision cùng tỷ lệ truy vấn không có kết quả.
4. Kiểm tra riêng nhóm câu hỏi khó, ngắn, đa nghĩa hoặc dùng thuật ngữ chuyên ngành.
5. Chọn ngưỡng phù hợp với rủi ro khi bỏ sót và rủi ro khi đưa đoạn nhiễu vào prompt.

Nếu threshold quá cao, truy vấn có thể trả về danh sách rỗng dù có bằng chứng hữu ích ở mức score thấp hơn. Nếu quá thấp, danh sách có thể chứa nhiều đoạn yếu. Ứng dụng cần có hành vi rõ ràng khi không có kết quả đủ tin cậy, ví dụ hỏi lại, thông báo thiếu dữ liệu hoặc chuyển sang nguồn tra cứu khác đã được kiểm soát.

## 8. Kết hợp metadata filter và quyền truy cập

Metadata filter thu hẹp tập tài liệu được phép tìm kiếm theo các thuộc tính như tenant, loại tài liệu, trạng thái hiệu lực hoặc ngôn ngữ. Filter nên được áp dụng ngay trong truy vấn nếu vector store hỗ trợ để candidate không chứa dữ liệu ngoài phạm vi.

Ví dụ về ý tưởng truy vấn có filter:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression("tenantId == 'company-a' && isCurrent == true")
    .build();

List<Document> candidates = vectorStore.similaritySearch(request);
```

Cú pháp filter expression và kiểu metadata được hỗ trợ phụ thuộc Spring AI version và vector store. Ví dụ trên chỉ minh họa ý tưởng; cần xác minh cú pháp thực tế trước khi sử dụng.

Giá trị tenant, ACL và trạng thái hiệu lực phải được lấy từ backend sau khi xác thực người dùng. Không ghép trực tiếp chuỗi filter từ input chưa tin cậy, vì có thể gây lỗi biểu thức hoặc mở rộng phạm vi dữ liệu. Nếu vector store không hỗ trợ filter đầy đủ, ứng dụng cần một lớp kiểm soát quyền khác trước khi nội dung được đưa vào context; không dựa vào LLM để loại bỏ dữ liệu trái phép.

Filter làm thay đổi tập candidate mà `topK` lựa chọn. Nếu filter quá chặt hoặc metadata chưa được đồng bộ, số kết quả trả về có thể thấp hơn K hoặc bằng không. Cần theo dõi tỷ lệ kết quả rỗng theo tenant và loại câu hỏi để phát hiện lỗi metadata.

## 9. Reranking sau khi lấy candidate

Vector search nhanh chóng tìm các candidate dựa trên embedding, nhưng thứ tự ban đầu không phải lúc nào cũng tối ưu cho câu hỏi cụ thể. Reranker đánh giá lại cặp câu hỏi và đoạn văn để sắp xếp candidate theo mức độ liên quan chi tiết hơn.

Một chiến lược thường dùng:

1. Dùng vector store lấy `candidateK` tương đối rộng.
2. Gửi các cặp câu hỏi và candidate qua reranker.
3. Sắp xếp lại theo điểm rerank.
4. Chọn `contextK` đoạn tốt nhất trong ngân sách token.

Reranking có thể cải thiện thứ tự kết quả nhưng cũng tăng độ trễ và chi phí tính toán. Không nên tăng candidateK quá lớn nếu reranker phải xử lý toàn bộ danh sách. Đo lợi ích tăng thêm của reranking so với chi phí thực tế.

Điểm similarity từ vector store và điểm rerank không nhất thiết cùng thang đo. Không cộng hoặc so sánh hai loại score trực tiếp nếu chưa có bước hiệu chuẩn. Có thể lưu riêng `vectorScore`, `rerankScore` và thứ hạng để phân tích.

## 10. Loại trùng và tăng tính đa dạng của kết quả

Một tài liệu dài có thể tạo nhiều chunk liền kề. Truy vấn có thể trả về năm chunk gần như giống nhau, khiến phần lớn context chỉ lặp một ý. Nếu câu hỏi cần thông tin từ nhiều mục, kết quả tập trung vào một vùng tài liệu sẽ làm giảm độ bao phủ.

Một số cách xử lý:

- Loại chunk có cùng ID hoặc cùng hash nội dung.
- Giới hạn số chunk tối đa từ một tài liệu hoặc một section.
- Gộp các chunk liền kề khi cần giữ ngữ cảnh, nhưng bảo toàn metadata nguồn.
- Dùng reranking để ưu tiên các đoạn hỗ trợ những khía cạnh khác nhau của câu hỏi.
- Dùng Maximum Marginal Relevance (MMR) hoặc chiến lược đa dạng hóa tương đương nếu vector store hoặc lớp ứng dụng hỗ trợ.

MMR cân bằng độ liên quan với độ khác biệt giữa các kết quả đã chọn. Mục tiêu là chọn các đoạn vừa liên quan đến câu hỏi vừa không lặp quá nhiều thông tin. Tăng tính đa dạng không có nghĩa là lấy những đoạn xa chủ đề; relevance vẫn phải là điều kiện quan trọng.

Giới hạn số chunk trên mỗi tài liệu cần cân nhắc loại câu hỏi. Với câu hỏi yêu cầu phân tích một tài liệu cụ thể, nhiều chunk từ cùng tài liệu có thể cần thiết. Với câu hỏi tổng hợp trên nhiều nguồn, đa dạng nguồn có thể quan trọng hơn.

## 11. Giới hạn số đoạn theo ngân sách context

Ngay cả khi candidateK và contextK đã được chọn, ứng dụng vẫn cần kiểm soát tổng token của prompt. Context window còn phải chứa system instruction, câu hỏi, lịch sử hội thoại, metadata nguồn và phần dành cho câu trả lời.

Có thể mô hình hóa ngân sách:

\[
T_{available} = T_{window} - T_{instructions} - T_{history} - T_{question} - T_{output} - T_{margin}
\]

Trong đó `Tavailable` là số token tối đa dành cho các đoạn truy xuất. Mỗi đoạn cần được đếm token theo tokenizer phù hợp với chat model, không dùng số ký tự để thay thế.

Ví dụ chọn đoạn theo ngân sách:

```java
List<Document> selected = new ArrayList<>();
int usedTokens = 0;

for (Document document : rerankedDocuments) {
    int tokens = tokenCounter.count(document.getText());

    if (usedTokens + tokens > contextTokenBudget) {
        continue;
    }

    selected.add(document);
    usedTokens += tokens;
}
```

Đây là ví dụ đơn giản chọn theo thứ tự đã rerank. Ứng dụng thực tế có thể cần thêm token cho tiêu đề nguồn, dấu phân cách, citation và định dạng prompt. Nếu bỏ qua một đoạn quá dài, cần ghi nhận lý do và cân nhắc chia nhỏ hoặc trích đoạn theo cấu trúc thay vì cắt tùy tiện.

Nếu đoạn đầu tiên đã vượt ngân sách, danh sách kết quả có thể rỗng. Hãy định nghĩa cách xử lý như lấy excerpt có kiểm soát, chia lại chunk ở giai đoạn ingest hoặc thông báo không đủ ngữ cảnh. Không âm thầm bỏ mất phần cuối của một đoạn quan trọng.

## 12. Chọn `topK` động theo loại câu hỏi

Một giá trị K duy nhất có thể không phù hợp cho mọi truy vấn. Câu hỏi định nghĩa ngắn có thể cần ít đoạn; câu hỏi so sánh nhiều điều khoản hoặc tổng hợp từ nhiều tài liệu có thể cần nhiều candidate hơn.

Có thể xây dựng chính sách K động dựa trên:

- Loại tác vụ: tra cứu một sự kiện, giải thích, so sánh, tổng hợp hoặc tìm quy trình.
- Độ phức tạp và số khía cạnh của câu hỏi.
- Độ dài và cấu trúc của các chunk trong kho dữ liệu.
- Mức độ phân tán của bằng chứng qua nhiều tài liệu.
- Ngân sách token và giới hạn độ trễ.
- Chất lượng truy xuất đo được trên từng nhóm câu hỏi.

Ví dụ chính sách ban đầu:

| Loại truy vấn | Hướng điều chỉnh |
|---|---|
| Tra cứu định nghĩa hoặc một thuộc tính | CandidateK thấp hơn, contextK nhỏ |
| Hỏi về nhiều điều kiện hoặc ngoại lệ | CandidateK cao hơn để tìm đủ các phần bằng chứng |
| So sánh hai hay nhiều tài liệu | CandidateK đủ rộng và giới hạn số đoạn theo từng nguồn |
| Tổng hợp chủ đề qua nhiều nguồn | Ưu tiên đa dạng nguồn, reranking và ngân sách context rõ ràng |
| Câu hỏi mơ hồ hoặc thiếu thực thể | Làm rõ hoặc viết lại truy vấn trước khi tăng K |

Không nên tăng K để bù cho câu hỏi quá mơ hồ hoặc embedding không phù hợp. Khi query không xác định đúng chủ đề, lấy thêm kết quả có thể chỉ làm tăng nhiễu. Có thể cần query rewriting, hybrid search hoặc hỏi lại người dùng.

## 13. Đánh giá và hiệu chỉnh `topK`

Việc chọn K nên dựa trên tập đánh giá có nhãn, bao gồm câu hỏi thực tế và các chunk được xem là bằng chứng phù hợp. Với mỗi giá trị K, chạy cùng một tập câu hỏi và ghi nhận cả chất lượng truy xuất lẫn chất lượng câu trả lời.

Các chỉ số nên xem xét:

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Recall@K | Có tìm thấy các chunk cần thiết trong K candidate không? |
| Precision@K | Bao nhiêu candidate thực sự liên quan? |
| MRR | Kết quả liên quan đầu tiên xuất hiện sớm đến mức nào? |
| nDCG@K | Các kết quả có mức độ liên quan khác nhau được xếp hạng tốt không? |
| Context utilization | Bao nhiêu token context thực sự đóng góp bằng chứng hữu ích? |
| Citation accuracy | Trích dẫn có trỏ đúng nguồn và đoạn hỗ trợ không? |
| Answer correctness / faithfulness | Câu trả lời có đúng và bám sát bằng chứng không? |
| Latency and cost | Việc tăng K làm tăng thời gian và chi phí bao nhiêu? |

Một quy trình thử nghiệm:

1. Chọn một số giá trị K trong phạm vi hạ tầng cho phép.
2. Chạy truy vấn trên cùng bộ câu hỏi và cùng dữ liệu chỉ mục.
3. Đo recall, precision, thứ hạng, số đoạn trùng và số kết quả rỗng.
4. Chạy bước rerank/context selection và đo số token thực tế đưa vào prompt.
5. Đánh giá câu trả lời, độ chính xác citation, latency và chi phí.
6. Chọn K đạt cân bằng tốt cho từng nhóm truy vấn; theo dõi lại sau khi đổi chunking, embedding model hoặc vector store.

Nên xem các trường hợp lỗi riêng: câu hỏi không tìm được bằng chứng, câu hỏi có nhiều nguồn, tài liệu dài có chunk lặp, tài liệu mới cập nhật và truy vấn bị metadata filter thu hẹp. Điểm trung bình toàn bộ có thể che giấu nhóm câu hỏi mà K hiện tại quá thấp hoặc quá cao.

## 14. Quan sát truy xuất trong production

Mỗi lần truy xuất nên ghi nhận các thông tin vận hành đủ để phân tích:

- `topK` yêu cầu và số candidate thực tế được trả về.
- Similarity threshold, loại metric hoặc thông tin score theo implementation.
- Metadata filter đã áp dụng, dưới dạng an toàn không làm lộ dữ liệu nhạy cảm.
- Số kết quả bị loại bởi threshold, quyền, trạng thái hiệu lực hoặc deduplication.
- CandidateK, contextK và số đoạn cuối cùng được đưa vào prompt.
- Token context, thời gian vector search, reranking và tổng độ trễ.
- Tỷ lệ truy vấn không có kết quả và tỷ lệ câu trả lời thiếu citation.

Không nên ghi toàn bộ nội dung chunk hoặc câu hỏi nhạy cảm vào log mặc định. Có thể ghi ID, score, source version, số token và trace ID; nội dung cần được bảo vệ theo chính sách dữ liệu. Khi cần debug, dùng môi trường và dữ liệu đã được phép.

Nếu K tăng nhưng contextK không đổi, vector search và reranker có thể tốn thêm thời gian mà lượng context cho LLM không tăng. Cần đo riêng chi phí của từng bước để biết candidate bổ sung có đem lại bằng chứng tốt hơn hay không.

## 15. Ví dụ thiết kế retrieval trong trợ lý chính sách

Giả sử trợ lý nội bộ trả lời câu hỏi về chính sách nghỉ phép. Một câu hỏi đơn giản như “Số ngày nghỉ phép năm là bao nhiêu?” có thể cần một hoặc hai đoạn bằng chứng. Câu hỏi “Điều kiện, trường hợp ngoại lệ và quy trình phê duyệt có gì khác nhau giữa nhân viên chính thức và thử việc?” cần tìm nhiều đoạn từ các mục hoặc tài liệu khác nhau.

Một cấu hình thử nghiệm có thể:

1. Lấy tối đa 12 candidate từ vector store sau khi áp dụng tenant và trạng thái hiệu lực.
2. Loại candidate dưới threshold đã được đánh giá cho embedding model hiện tại.
3. Rerank các candidate còn lại theo câu hỏi.
4. Giới hạn số chunk trên mỗi section để tránh lặp, nhưng cho phép nhiều đoạn từ cùng tài liệu khi câu hỏi cần so sánh.
5. Chọn tối đa 5 đoạn theo ngân sách token của chat model.
6. Đưa các đoạn cùng source ID, version và vị trí vào prompt để tạo câu trả lời có citation.

Các con số trên chỉ là cấu hình khởi đầu minh họa. Cần kiểm tra trên bộ câu hỏi có nhãn. Nếu câu hỏi tổng hợp thường bỏ sót một section, có thể tăng candidateK hoặc cải thiện query rewriting. Nếu prompt thường chứa nhiều đoạn không được dùng, cần xem lại threshold, reranking, chunking hoặc contextK.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| `topK=5` nghĩa là LLM nhận đúng năm đoạn | Đây là số candidate tối đa của bước tìm kiếm; bước sau có thể loại bớt hoặc chọn ít hơn |
| K càng cao thì câu trả lời luôn tốt hơn | K cao có thể tăng recall nhưng cũng tăng nhiễu, độ trễ và chi phí |
| `topK` là similarity threshold | `topK` giới hạn số lượng; threshold giới hạn score theo semantics của implementation |
| Mọi vector store có cùng thang điểm similarity | Score và metric phụ thuộc implementation; cần hiệu chuẩn riêng |
| Có thể chọn threshold từ một ví dụ duy nhất | Cần bộ câu hỏi đại diện và đánh giá precision, recall cùng tỷ lệ rỗng |
| Năm chunk luôn vừa context window | Phải đếm token thực tế, vì độ dài các chunk khác nhau |
| Tăng K có thể sửa query mơ hồ | Query rewriting hoặc làm rõ câu hỏi có thể cần thiết hơn việc lấy thêm kết quả |
| Lọc quyền sau khi gửi context cho LLM vẫn an toàn | Phải áp dụng quyền trước khi nội dung được đưa vào context |

## 17. Checklist cấu hình `topK`

- [ ] Đã xác định `topK` là giới hạn số candidate của vector search.
- [ ] Đã phân biệt candidateK với contextK.
- [ ] Đã kiểm tra hành vi mặc định và giới hạn của vector store đang dùng.
- [ ] Đã đánh giá `topK` trên bộ câu hỏi đại diện có nhãn.
- [ ] Đã đo recall, precision, thứ hạng và tỷ lệ truy vấn không có kết quả.
- [ ] Similarity threshold được hiệu chuẩn theo model và metric thực tế.
- [ ] Metadata filter và quyền truy cập được áp dụng trước khi tạo context.
- [ ] Có bước reranking, deduplication hoặc diversity khi phù hợp.
- [ ] Số đoạn cuối cùng tuân theo ngân sách token của chat model.
- [ ] Citation giữ source ID, version và vị trí của từng đoạn.
- [ ] Đã đo latency, token, chi phí và chất lượng câu trả lời khi thay đổi K.
- [ ] Có log/trace đủ để điều tra nhưng không làm lộ nội dung nhạy cảm.

`topK` là một nút điều khiển quan trọng của truy xuất vector: nó xác định độ rộng của tập candidate trước khi ứng dụng chọn bằng chứng đưa vào prompt. Trong Spring AI, hãy cấu hình `SearchRequest` rõ ràng, kết hợp threshold và metadata filter phù hợp, rồi dùng reranking cùng ngân sách token để chọn context cuối. Giá trị K tốt cần được chứng minh bằng recall, precision, chất lượng câu trả lời, citation, độ trễ và chi phí trên dữ liệu đại diện.
