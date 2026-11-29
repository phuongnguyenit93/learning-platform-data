# Điều chỉnh topK, kích thước đoạn và token ngữ cảnh

Trong ứng dụng **SPRING_AI_RAG**, hiệu năng và chi phí của một request RAG phụ thuộc nhiều vào ba quyết định liên quan chặt chẽ: kích thước đoạn tài liệu (chunk size), số kết quả truy xuất (topK) và ngân sách token dành cho ngữ cảnh gửi đến chat model. Chunk quá nhỏ có thể làm mất ngữ cảnh; chunk quá lớn có thể chứa nhiều nội dung không liên quan. topK thấp có thể bỏ sót bằng chứng, còn topK cao có thể đưa nhiều đoạn nhiễu vào bước reranking và generation. Context token budget quá hẹp làm thiếu bằng chứng, nhưng quá rộng làm tăng chi phí, độ trễ và nguy cơ câu trả lời bị phân tán.

Không có một bộ giá trị tối ưu cho mọi loại câu hỏi và mọi corpus. Cần điều chỉnh ba tham số dựa trên tập câu hỏi có nhãn, đặc điểm tài liệu, model context window, giới hạn của vector store và mục tiêu chất lượng. Bài học này trình bày cách hiểu từng tham số, cách chúng tác động lẫn nhau, cách đo hiệu quả và một quy trình tuning có thể lặp lại cho pipeline Spring AI.

## 1. Nhìn ba tham số trong cùng một pipeline

Một pipeline RAG thường có các bước:

1. Nạp tài liệu và chuẩn hóa nội dung.
2. Chia tài liệu thành chunk.
3. Tạo embedding và lưu chunk cùng metadata vào vector store.
4. Nhận câu hỏi và tạo query embedding.
5. Truy xuất topK ứng viên.
6. Lọc trùng, mở rộng ngữ cảnh hoặc rerank.
7. Chọn evidence trong ngân sách token.
8. Gửi prompt cùng evidence tới chat model.
9. Tạo câu trả lời và citation.

Ba tham số nằm ở những điểm khác nhau:

| Tham số | Quyết định | Tác động chính |
|---|---|---|
| Chunk size | Mỗi vector đại diện cho bao nhiêu nội dung | Độ hạt của evidence, ngữ cảnh nội tại, số lượng vector |
| topK | Bao nhiêu chunk được lấy từ retriever | Recall, nhiễu, chi phí retrieval/reranking |
| Context token budget | Bao nhiêu token evidence được đưa vào prompt | Độ đầy đủ, chi phí model, độ trễ và mức tập trung |

Không nên đánh đồng topK với số đoạn cuối cùng đưa vào prompt. Retriever có thể lấy 20 ứng viên, sau đó reranker chọn 6 đoạn, context assembler gộp các đoạn liền kề và cuối cùng chỉ giữ phần vừa ngân sách token. Mỗi tầng có một mục tiêu riêng.

## 2. Chunk size quyết định độ hạt của bằng chứng

Chunk size là lượng nội dung được giữ trong một đơn vị index. Tùy splitter, kích thước có thể được đo bằng token, ký tự, câu, đoạn hoặc cấu trúc tài liệu. Khi đánh giá, cần ghi rõ đơn vị và cách đếm.

### 2.1. Chunk quá nhỏ

Chunk nhỏ có một số lợi thế:

- Nội dung thường tập trung vào một chủ đề hoặc mệnh đề.
- Embedding ít bị pha loãng bởi các ý không liên quan.
- Retriever có thể định vị chính xác một câu hoặc một dữ kiện.
- Mỗi kết quả có thể tiêu tốn ít token hơn khi đưa vào context.

Nhưng chunk quá nhỏ dễ làm mất thông tin cần để hiểu đoạn:

- Một con số bị tách khỏi đối tượng hoặc đơn vị.
- Một điều kiện bị tách khỏi quy tắc chính.
- Một câu trong bảng bị tách khỏi tiêu đề cột.
- Đại từ như “quy trình này” không còn tham chiếu rõ.
- Một đoạn code bị chia giữa khai báo và cách sử dụng.
- Câu trả lời cần nhiều chunk rời rạc, làm tăng số lượng kết quả và chi phí hợp nhất.

Ví dụ, chunk chỉ chứa “45 ngày” không đủ để biết thời hạn đó áp dụng cho loại log nào, tenant nào hoặc môi trường nào.

### 2.2. Chunk quá lớn

Chunk lớn giữ được nhiều ngữ cảnh cục bộ, phù hợp với nội dung cần đọc liền mạch. Tuy nhiên:

- Một chunk có thể chứa nhiều chủ đề, làm embedding kém tập trung.
- Nội dung liên quan chỉ chiếm một phần nhỏ của chunk.
- Khi retriever trả về chunk, prompt phải nhận cả phần không cần thiết.
- Các chunk lớn có thể chồng lặp nhiều nội dung.
- Số vector giảm nhưng mỗi vector đại diện cho một vùng ngữ nghĩa rộng hơn.
- Reranker và chat model phải xử lý nhiều token hơn.

Chunk lớn không nhất thiết làm chi phí embedding giảm theo cùng tỷ lệ với số vector. Tổng token văn bản phải embedding vẫn gần như không đổi, ngoại trừ chi phí bổ sung do overlap, lặp nội dung hoặc giới hạn request theo batch.

### 2.3. Chọn đơn vị chunk phù hợp với loại tài liệu

| Loại nội dung | Cách chia nên cân nhắc | Lý do |
|---|---|---|
| Chính sách, quy định | Theo heading, mục và điều khoản | Giữ điều kiện, ngoại lệ và số mục |
| Hướng dẫn thao tác | Theo bước hoặc nhóm bước | Giữ thứ tự và tiền điều kiện |
| Code | Theo class, method hoặc khối logic | Tránh tách khai báo khỏi hành vi |
| FAQ | Theo từng cặp câu hỏi–trả lời | Giữ quan hệ trực tiếp |
| Bảng | Theo hàng/nhóm hàng kèm header | Giữ cột, đơn vị và chú thích |
| Tài liệu dài dạng văn xuôi | Theo đoạn/heading, sau đó giới hạn token | Giữ ngữ cảnh và kiểm soát kích thước |
| Log hoặc sự kiện | Theo record hoặc nhóm sự kiện có cấu trúc | Bảo toàn timestamp và field |

Nếu có thể, ưu tiên ranh giới cấu trúc trước rồi mới áp dụng giới hạn kích thước. Cắt theo số ký tự cố định có thể chia đôi câu, bảng, code hoặc điều khoản.

## 3. Overlap và chi phí nội dung lặp

Overlap là phần nội dung được lặp lại giữa hai chunk liên tiếp. Nó giúp giữ ngữ cảnh khi một ý quan trọng nằm gần ranh giới chunk.

Ví dụ, nếu chunk A kết thúc bằng điều kiện và chunk B bắt đầu bằng phần ngoại lệ, overlap có thể giúp một trong hai chunk chứa đủ thông tin để hiểu quan hệ giữa chúng.

Overlap quá thấp có thể làm mất liên kết giữa các đoạn. Overlap quá cao lại gây:

- Nhiều vector gần như trùng nhau.
- Tăng storage và indexing work.
- TopK chứa nhiều chunk lặp từ cùng một tài liệu.
- Giảm độ đa dạng nguồn.
- Tăng token context nhưng không tăng lượng thông tin mới.

Không chọn overlap theo một tỷ lệ cố định mà không đo. Hãy thử vài mức phù hợp với cấu trúc tài liệu, sau đó đánh giá evidence coverage, duplicate rate và chi phí.

Một cách ước lượng đơn giản: nếu chunk có độ dài C và overlap O, phần nội dung mới mỗi bước xấp xỉ C - O. Khi O tiến gần C, số chunk tăng mạnh. Đây chỉ là ước lượng cho splitter dạng cửa sổ; splitter theo cấu trúc có thể tạo kích thước không đều.

## 4. topK quyết định số ứng viên retrieval

topK là số kết quả tối đa mà retriever được yêu cầu trả về. Giá trị này thường được đặt trong SearchRequest của Spring AI hoặc cấu hình retriever tương ứng.

topK thấp giúp giới hạn số ứng viên và giảm tải cho bước sau. Nhưng nếu câu hỏi cần nhiều bằng chứng, topK thấp có thể bỏ sót facet hoặc nguồn cần thiết.

topK cao có thể tăng Recall@k, nhưng thường kéo theo:

- Nhiều chunk ít liên quan hơn.
- Nhiều đoạn trùng hoặc gần trùng.
- Nhiều tài liệu cũ hoặc sai phạm vi nếu filter chưa đủ.
- Reranker phải chấm nhiều ứng viên hơn.
- Context assembler cần thêm công việc khử trùng và chọn lọc.
- Tăng chi phí token nếu nhiều đoạn được giữ lại.

topK cao không bảo đảm câu trả lời tốt hơn. Nếu evidence được chọn không cải thiện, thêm chunk chỉ làm prompt dài hơn và có thể khiến model chú ý sai chỗ.

### 4.1. Phân biệt candidate topK và final context K

Một pipeline có thể dùng ba số lượng:

- Retrieval topK: số ứng viên lấy từ vector store.
- Rerank topN: số ứng viên đưa qua reranker hoặc số kết quả sau rerank.
- Context selection: số đoạn hoặc lượng token thực tế đưa vào model.

Ví dụ minh họa:

| Giai đoạn | Số lượng |
|---|---:|
| Vector retrieval | 30 chunks |
| Sau dedup và metadata validation | 22 chunks |
| Sau reranking | 8 chunks |
| Sau context budget selection | 5 chunks |

Các con số chỉ minh họa. Context selection không nhất thiết chỉ dựa vào số đoạn; một đoạn dài có thể chiếm nhiều token hơn vài đoạn ngắn.

### 4.2. topK phải đi cùng filter

Nếu retrieval không có filter tenant, ACL, phiên bản hoặc trạng thái tài liệu, tăng topK có thể làm tăng khả năng một kết quả ngoài phạm vi xuất hiện. Filter bảo mật và phạm vi phải được áp dụng ngay trong retrieval nếu adapter hỗ trợ; không dùng topK nhỏ để che một filter sai.

## 5. Context token budget là giới hạn cho evidence và prompt

Context window của model là giới hạn tổng lượng token mà model có thể xử lý trong một request. Ngân sách này phải dành chỗ cho system/developer instructions, câu hỏi, lịch sử hội thoại, evidence, metadata/citation, tool output và phần output dự kiến.

Công thức khái quát:

```text
evidence_budget =
    model_context_limit
    - system_and_developer_tokens
    - conversation_history_tokens
    - current_question_tokens
    - tool_and_format_overhead
    - reserved_output_tokens
    - safety_margin
```

Không dùng toàn bộ context window cho retrieved documents. Cần giữ phần dự phòng cho tokenization thực tế, template mở rộng, citation, metadata và output.

### 5.1. Ví dụ phân bổ ngân sách

Giả sử model có context window 16.000 token. Một request có thể phân bổ minh họa như sau:

| Thành phần | Token |
|---|---:|
| System/developer instructions | 1.200 |
| Lịch sử hội thoại đã chọn | 1.500 |
| Câu hỏi hiện tại | 300 |
| Metadata, citation và format overhead | 500 |
| Dự phòng | 1.000 |
| Output dự kiến | 1.500 |
| **Evidence budget còn lại** | **10.000** |
| **Tổng** | **16.000** |

Đây không phải cấu hình mặc định. Nếu lịch sử dài hơn hoặc output cần nhiều token hơn, evidence budget phải giảm. Nếu câu hỏi độc lập, không có tool và yêu cầu trả lời ngắn, có thể dành nhiều ngân sách hơn cho evidence.

### 5.2. Token count không phải số ký tự

Không nên quy đổi ký tự sang token bằng một tỷ lệ cố định. Tỷ lệ phụ thuộc tokenizer và model; tiếng Việt có dấu, mã nguồn, JSON, URL và chuỗi định danh có thể có mật độ token khác nhau.

Nên dùng tokenizer phù hợp với model/provider nếu có. Nếu không có tokenizer tại thời điểm chọn context, dùng ước lượng bảo thủ và chừa safety margin. Sau khi gọi model, ghi lại usage thực tế để hiệu chỉnh ước lượng.

### 5.3. Reserved output tokens

Nếu chỉ dành ngân sách cho input mà quên output, request có thể bị cắt hoặc model không còn đủ chỗ trả lời. Cần đặt giới hạn output theo độ phức tạp của tác vụ, ví dụ trả lời một dữ kiện, so sánh nhiều nguồn hay tạo báo cáo nhiều phần.

Không để model tự dùng hết context window cho câu trả lời dài. Output token cũng có chi phí và độ trễ.

## 6. Ba tham số tương tác với nhau như thế nào?

Chunk size, topK và context budget không độc lập.

### 6.1. Chunk nhỏ thường cần nhiều ứng viên hơn

Khi chunk nhỏ, một câu trả lời có thể nằm rải trên nhiều đoạn. Để tìm đủ bằng chứng, retrieval có thể cần topK lớn hơn. Tuy nhiên, nếu tăng topK mà không deduplicate, nhiều chunk kề nhau có thể chiếm phần lớn danh sách.

### 6.2. Chunk lớn thường cần ít ứng viên hơn nhưng nhiều token hơn

Chunk lớn có thể bao phủ nhiều thông tin trong một kết quả. topK thấp hơn đôi khi đã đủ, nhưng mỗi chunk có thể tiêu tốn nhiều context token và chứa phần không liên quan.

### 6.3. Context budget đặt giới hạn thực tế cho topK

Dù topK là 30, nếu evidence budget chỉ đủ cho 5 chunk thì context assembler phải chọn lọc. Ngược lại, tăng evidence budget không có nghĩa phải tăng topK nếu retrieval đã tìm đúng nguồn.

### 6.4. Ví dụ so sánh cấu hình

| Cấu hình | Chunk size | topK | Evidence budget | Đặc điểm |
|---|---:|---:|---:|---|
| A | 250 tokens | 20 | 4.000 | Chunk nhỏ, nhiều kết quả, dễ phân mảnh |
| B | 600 tokens | 10 | 4.000 | Chunk trung bình, candidate ít hơn |
| C | 1.000 tokens | 6 | 4.000 | Chunk lớn, ít candidate nhưng mỗi đoạn dài |
| D | 600 tokens | 20 | 8.000 | Nhiều candidate, có thể giữ nhiều evidence hơn |

Các con số chỉ là điểm khởi đầu để tạo thí nghiệm, không phải khuyến nghị phổ quát. Cấu hình tốt nhất phụ thuộc corpus và query distribution.

## 7. Đo chất lượng retrieval trước khi tối ưu generation

Nếu câu trả lời sai do retriever không tìm được evidence, thay prompt generation hoặc tăng output token thường không giải quyết được nguyên nhân.

Dùng tập câu hỏi có gold evidence để đo:

- Recall@k: bằng chứng chuẩn có xuất hiện trong topK không?
- Precision@k: tỷ lệ kết quả có liên quan trong topK.
- MRR: vị trí của kết quả đúng đầu tiên.
- nDCG: chất lượng thứ hạng khi có nhiều mức relevance.
- Facet coverage: các phần bắt buộc của câu hỏi có được hỗ trợ không?
- Source/version correctness: nguồn có đúng thẩm quyền và phiên bản không?
- Duplicate rate: tỷ lệ kết quả trùng hoặc gần trùng.
- Context evidence coverage: sau khi chọn theo token budget, còn giữ đủ bằng chứng chuẩn không?

Cần đo cả retrieval candidate set và final context. Một cấu hình có Recall@20 cao nhưng context selector loại mất đoạn quan trọng vẫn có thể tạo câu trả lời sai.

## 8. Đo chất lượng câu trả lời và chi phí cùng lúc

Tối ưu RAG không chỉ là tối đa hóa Recall. Cần đo các chỉ số đầu ra:

| Nhóm | Chỉ số |
|---|---|
| Chất lượng | Correctness, groundedness, completeness, citation accuracy |
| Retrieval | Recall@k, MRR, nDCG, facet coverage |
| Token | Input tokens, evidence tokens, output tokens |
| Độ trễ | p50, p95 cho retrieval, reranking và generation |
| Chi phí | Embedding, reranking, input token, output token |
| Ổn định | Timeout, retry, invalid output, empty retrieval |
| Dữ liệu | Số chunk, storage, index size, duplicate rate |

Nên đặt mục tiêu theo ràng buộc, ví dụ: đạt groundedness tối thiểu và completeness tối thiểu, sau đó giảm p95 latency và chi phí trung bình. Không chọn cấu hình rẻ nhất nếu nó làm giảm chất lượng dưới ngưỡng sản phẩm.

## 9. Ước lượng chi phí theo từng thành phần

Một request RAG có thể phát sinh chi phí ở nhiều bước:

- Query embedding.
- Vector database read/search.
- Keyword search hoặc hybrid retrieval.
- Reranking.
- Context compression hoặc query rewriting.
- Chat model input tokens.
- Chat model output tokens.
- Logging, storage và network nếu tính theo usage.

Một công thức tổng quát:

```text
cost_per_request =
    query_embedding_cost
    + vector_search_cost
    + reranker_cost
    + prompt_input_token_cost
    + model_output_token_cost
    + other_service_cost
```

Nếu provider tính giá theo token:

```text
model_cost =
    input_tokens * input_price_per_token
    + output_tokens * output_price_per_token
```

Đơn giá cần lấy từ hợp đồng hoặc bảng giá hiện hành của provider tại thời điểm đo. Không hardcode giá vào benchmark nếu có thể thay đổi theo model, region hoặc tier.

Cần phân biệt chi phí ingestion một lần với chi phí online theo request. Chunking và embedding tài liệu ảnh hưởng chi phí ingestion, storage và index; query topK, reranking và context budget ảnh hưởng chi phí phục vụ request. Khi tính tổng chi phí sở hữu, phân bổ cả hai theo lượng request và chu kỳ cập nhật corpus.

## 10. Chọn topK theo loại truy vấn

Không phải câu hỏi nào cũng cần cùng số lượng bằng chứng.

| Query type | Hướng chọn ban đầu |
|---|---|
| Tra cứu một dữ kiện | topK nhỏ, ưu tiên passage trực tiếp |
| Câu hỏi nhiều facet | topK lớn hơn hoặc decomposition theo facet |
| So sánh hai phiên bản | Bảo đảm truy xuất từ cả hai version cần so sánh |
| Multi-hop | Candidate pool rộng hơn, sau đó rerank và kiểm tra từng bước |
| FAQ đơn giản | topK nhỏ nếu câu trả lời thường nằm trong một passage |
| Câu hỏi mơ hồ | Làm rõ trước retrieval; không dùng topK lớn để đoán ý |
| Không có đáp án | Dùng threshold/abstention; không tăng topK vô hạn |

Có thể xây topK thích ứng dựa trên query type, độ phức tạp, số facet hoặc độ tin cậy của kết quả. Tuy nhiên, mọi policy thích ứng cần được đánh giá trên benchmark để tránh nhóm truy vấn khó bị cấp quá ít candidate.

Một chiến lược đơn giản:

- Query đơn: topK nhỏ.
- Query nhiều facet: topK lớn hơn hoặc chạy retrieval theo từng facet.
- Multi-hop: lấy candidate rộng, rerank rồi kiểm tra evidence coverage.
- Kết quả score thấp hoặc thiếu facet: có thể thực hiện một vòng retrieval bổ sung có giới hạn.
- Query mơ hồ: hỏi lại thay vì mở rộng tìm kiếm một cách mù quáng.

## 11. Reranking, deduplication và diversity trước khi dùng token

Khi topK retrieval lớn, không nên gửi toàn bộ candidate vào chat model. Có thể dùng các bước trung gian.

### 11.1. Deduplication

Loại các chunk giống nhau hoặc có overlap quá lớn. Dedup có thể dựa trên chunk ID, document ID, content hash hoặc similarity giữa nội dung.

Không loại hai đoạn chỉ vì chúng cùng document. Một tài liệu có thể có hai đoạn khác nhau hỗ trợ hai facet riêng.

### 11.2. Reranking

Reranker sắp xếp candidate theo mức liên quan sâu hơn so với embedding similarity. Có thể lấy topK rộng từ vector store rồi rerank thành topN nhỏ hơn.

Reranking tăng thêm chi phí và độ trễ. Cần đo xem mức cải thiện MRR, nDCG, facet coverage và answer quality có đủ bù chi phí không.

### 11.3. Diversity

Nếu topK toàn là các chunk từ một tài liệu, câu trả lời có thể thiếu nguồn bổ sung. Có thể áp dụng diversity theo document, source hoặc facet, nhưng không ép đa dạng khi một nguồn chính thức là đủ.

Một cách là giới hạn số chunk tối đa từ cùng tài liệu, sau đó kiểm tra lại evidence completeness. Diversity là mục tiêu xếp hạng phụ; tính đúng và thẩm quyền của nguồn vẫn ưu tiên hơn.

### 11.4. Mở rộng ngữ cảnh liền kề

Nếu retriever tìm được một chunk rất liên quan, có thể lấy thêm chunk liền trước/sau từ cùng tài liệu để giữ điều kiện hoặc định nghĩa. Việc mở rộng phải tuân thủ cùng ACL, tenant và token budget. Không tự động mở rộng sang phần tài liệu có quyền khác.

## 12. Chọn context theo token budget

Context assembler quyết định đoạn nào được đưa vào prompt. Một chiến lược có thể:

1. Giữ các passage hỗ trợ trực tiếp facet bắt buộc.
2. Giữ điều kiện, ngoại lệ và định nghĩa cần thiết.
3. Loại duplicate và nội dung chỉ liên quan chủ đề.
4. Ưu tiên nguồn đúng thẩm quyền và phiên bản.
5. Thêm nguồn bổ sung nếu còn ngân sách.
6. Dừng khi đạt evidence budget.
7. Ghi lại lý do loại đoạn và các facet còn thiếu.

Không chỉ sắp xếp theo similarity rồi cắt phần cuối. Nếu một facet chỉ được hỗ trợ bởi đoạn xếp hạng thấp hơn, cắt theo top rank có thể làm mất một phần quan trọng của câu trả lời.

Có thể phân bổ ngân sách theo facet:

- Mỗi facet bắt buộc có ít nhất một bằng chứng đủ dùng.
- Dành thêm token cho facet phức tạp hoặc cần nhiều nguồn.
- Dành một phần cho ngoại lệ và mâu thuẫn.
- Giới hạn số token từ một tài liệu nếu có nguy cơ lặp.

Nếu không đủ ngân sách để giữ evidence cần thiết, ứng dụng nên giảm phần history hoặc yêu cầu một truy vấn hẹp hơn; không âm thầm loại bằng chứng quan trọng rồi yêu cầu model trả lời đầy đủ.

## 13. Ví dụ cấu hình retrieval trong Spring AI

Spring AI cung cấp abstraction VectorStore và SearchRequest. Có thể cấu hình topK cho một lần tìm kiếm:

```java
SearchRequest request = SearchRequest.builder()
        .query(retrievalQuery)
        .topK(12)
        .build();

List<Document> candidates =
        vectorStore.similaritySearch(request);
```

Đây là ví dụ minh họa. API builder và filter expression cần được xác minh theo phiên bản Spring AI cùng vector store adapter. topK là số ứng viên retrieval; nó không tự quyết định số đoạn cuối cùng được đưa vào prompt.

Một context selection service có thể nhận candidate, token budget và yêu cầu facet:

```java
public record ContextSelectionRequest(
        List<Document> candidates,
        Set<String> requiredFacets,
        int evidenceTokenBudget) {
}

public record SelectedContext(
        List<Document> documents,
        int estimatedTokens,
        Set<String> coveredFacets,
        Set<String> missingFacets) {
}
```

Đây là kiểu dữ liệu do ứng dụng định nghĩa. Selection service có thể thực hiện deduplication, kiểm tra metadata, reranking, ưu tiên facet và ước lượng token. Trong production, token count nên dùng tokenizer phù hợp với model đích; không dùng số ký tự làm số token chính xác.

### 13.1. Tách cấu hình retrieval khỏi context assembly

Không nên gộp topK và evidence token budget thành một tham số. Chúng phục vụ hai mục tiêu khác nhau:

- Retriever tìm candidate để tối đa hóa khả năng có bằng chứng.
- Context assembler chọn evidence có giá trị trong ngân sách model.

Tách cấu hình giúp điều chỉnh retrieval mà không phải thay đổi prompt assembly, và ngược lại.

## 14. Ví dụ thiết kế một tuning experiment

Giả sử nhóm có benchmark 300 câu hỏi, trong đó có câu hỏi một facet, nhiều facet, so sánh phiên bản và multi-hop. Mỗi câu có gold evidence, expected source và facet label.

### 14.1. Chọn baseline

Ghi lại cấu hình hiện tại:

- Chunk size và đơn vị.
- Overlap.
- topK.
- Reranker topN.
- Evidence token budget.
- Model và context window.
- Prompt version.
- Vector store filter.
- Corpus snapshot.

Đo retrieval metrics, answer metrics, p50/p95 latency, token usage và chi phí.

### 14.2. Thử từng nhóm tham số có kiểm soát

Không thay mọi thứ cùng lúc ngay từ đầu. Có thể chạy:

| Experiment | Chunk size | topK | Token budget | Mục tiêu |
|---|---:|---:|---:|---|
| Baseline | 600 | 10 | 4.000 | Mốc so sánh |
| E1 | 350 | 10 | 4.000 | Đo ảnh hưởng chunk nhỏ |
| E2 | 900 | 10 | 4.000 | Đo ảnh hưởng chunk lớn |
| E3 | 600 | 20 | 4.000 | Đo recall và nhiễu khi tăng topK |
| E4 | 600 | 10 | 6.000 | Đo ảnh hưởng evidence budget |
| E5 | 600 | 20 | 6.000 | Đo tương tác topK và budget |

Các con số chỉ là ví dụ. Cần giữ nguyên corpus snapshot, query set, model, prompt và filter khi so sánh một yếu tố. Khi thay chunk size, phải tạo index mới vì chunking làm thay đổi đơn vị lưu trữ.

### 14.3. Đánh giá theo từng nhóm câu hỏi

Một cấu hình có thể tốt cho FAQ nhưng kém cho multi-hop. Báo cáo cần chia theo query type, độ dài tài liệu, số facet và mức độ khó.

Ví dụ, tăng chunk size có thể cải thiện completeness cho câu hỏi cần ngữ cảnh điều khoản nhưng giảm precision cho câu hỏi tìm một con số. topK cao có thể giúp multi-hop nhưng làm tăng latency của FAQ đơn giản.

### 14.4. Chọn cấu hình theo ràng buộc

Không nhất thiết chọn cấu hình có điểm tổng cao nhất. Có thể chọn cấu hình Pareto: không có phương án khác vừa cải thiện chất lượng vừa giảm chi phí/độ trễ.

Một policy chọn cấu hình:

1. Loại cấu hình có critical failure hoặc vi phạm bảo mật.
2. Loại cấu hình dưới ngưỡng correctness, groundedness hoặc completeness.
3. Trong các cấu hình còn lại, so sánh p95 latency và cost/request.
4. Chọn phương án đáp ứng SLO với chi phí thấp nhất.
5. Giữ một tập regression để kiểm tra sau mỗi lần thay đổi.

## 15. Đọc các dấu hiệu khi tuning

| Dấu hiệu | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Recall@k thấp ở mọi topK | Chunking, embedding hoặc query không phù hợp | Kiểm tra passage mapping, chunk boundary và query |
| Recall tăng nhưng answer quality giảm | Candidate nhiễu hoặc context selection kém | Rerank, dedup, filter và facet coverage |
| Context token tăng nhưng completeness không tăng | Đoạn lặp hoặc ít thông tin mới | Dedup và đo evidence contribution |
| Chunk nhỏ làm topK tăng mạnh | Evidence bị phân mảnh | Điều chỉnh chunk boundary/overlap |
| Chunk lớn làm precision giảm | Nhiều chủ đề trong một embedding | Chia theo cấu trúc và giới hạn token |
| p95 tăng khi topK tăng | Search/reranker/context processing nặng hơn | Tối ưu candidate pool và rerank topN |
| Token usage cao nhưng câu trả lời vẫn thiếu | Evidence cần thiết bị loại hoặc bị cắt | Kiểm tra facet selection và token count |
| Chi phí generation tăng đột ngột | Context budget hoặc history tăng | Theo dõi input token theo thành phần |
| Kết quả dao động giữa các lần chạy | Corpus, index hoặc model không cố định | Khóa snapshot và ghi cấu hình |

## 16. Tối ưu theo chi phí trên một câu trả lời đạt

Một chỉ số thực tế là chi phí trung bình cho một câu trả lời đạt tiêu chí chất lượng. Cấu hình rẻ nhưng fail nhiều có thể có tổng chi phí cao nếu phải retry, escalations hoặc xử lý thủ công.

Có thể theo dõi:

```text
cost_per_passing_answer =
    total_evaluation_and_serving_cost
    / number_of_answers_that_pass
```

Cũng cần theo dõi tỷ lệ pass để tránh cách tính này che giấu số lượng request thất bại. Báo cáo nên có cả cost/request, pass rate và cost/passing answer.

Nếu hệ thống có retry retrieval hoặc gọi model lần hai khi evidence thiếu, tính toàn bộ chi phí retry vào request gốc. Không chỉ ghi chi phí của lần gọi cuối.

## 17. Adaptive retrieval và budget theo độ phức tạp

Sau khi có baseline ổn định, có thể dùng policy thích ứng:

- Câu hỏi đơn giản: topK thấp và budget nhỏ.
- Câu hỏi nhiều facet: retrieval theo từng facet hoặc topK cao hơn.
- Câu hỏi multi-hop: candidate pool rộng hơn, rerank và kiểm tra coverage.
- Evidence thiếu: một vòng retrieval bổ sung với query mở rộng có kiểm soát.
- Câu hỏi mơ hồ: yêu cầu clarification trước khi tăng tài nguyên.
- Câu hỏi cần tổng hợp nhiều nguồn: tăng budget có giới hạn và ưu tiên nguồn đa dạng, có thẩm quyền.

Adaptive policy phải có giới hạn tối đa để tránh một câu hỏi bất thường tiêu tốn quá nhiều token hoặc thời gian. Ghi lý do hệ thống chọn topK và budget cho từng request để có thể phân tích.

## 18. Quan sát hiệu năng và chi phí trong production

Ghi metadata theo từng stage:

- Chunking configuration version, chunk size, overlap và splitter.
- Corpus snapshot và index generation.
- topK yêu cầu và số candidate thực tế.
- Số candidate sau filter, dedup và rerank.
- Evidence token budget và token thực tế đã chọn.
- Số facet được hỗ trợ và còn thiếu.
- Input/output token usage của model.
- Retrieval, reranking, context assembly và generation latency.
- Retry count, timeout và empty retrieval.
- Cost estimate theo model/provider và service.

Không ghi toàn bộ nội dung tài liệu hoặc prompt nhạy cảm vào metric label. Dùng ID và metadata đã kiểm soát, tránh cardinality quá lớn trong hệ thống metrics.

Các percentile như p50, p95 và p99 hữu ích hơn chỉ số trung bình khi có request phức tạp. Theo dõi latency riêng theo query type và theo stage để biết topK, reranker hay model đang tạo bottleneck.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ tăng topK khi câu trả lời sai | Thêm nhiễu mà không sửa chunking hoặc query | Kiểm tra gold evidence và retrieval miss |
| Dùng chunk size cố định cho mọi loại tài liệu | Mất cấu trúc hoặc tạo chunk quá lớn | Chia theo cấu trúc và giới hạn token |
| Tăng overlap quá cao | Chunk lặp, index lớn và context dư thừa | Đo duplicate rate và evidence coverage |
| Dùng topK như số đoạn gửi model | Prompt phình to | Tách candidate topK và final context selection |
| Cắt context theo thứ hạng đơn thuần | Bỏ mất facet quan trọng | Chọn theo evidence coverage và token budget |
| Dùng số ký tự thay token | Vượt context hoặc ước lượng sai chi phí | Dùng tokenizer/ước lượng bảo thủ |
| Quên reserved output tokens | Model không đủ chỗ trả lời | Trừ output budget trước khi chọn evidence |
| So sánh cấu hình trên corpus khác nhau | Kết luận không công bằng | Khóa corpus snapshot và index manifest |
| Chỉ đo điểm tổng | Không thấy nhóm truy vấn bị suy giảm | Phân tích theo query type và facet |
| Bỏ qua chi phí ingestion | Đánh giá thiếu tổng chi phí vận hành | Tách batch ingestion và online serving cost |
| Tối ưu chỉ theo cost/request | Cấu hình rẻ nhưng tỷ lệ fail cao | Theo dõi cost/passing answer và pass rate |

## 20. Quy trình điều chỉnh theo từng bước

1. Đóng băng corpus snapshot, benchmark, model và prompt version.
2. Ghi baseline chunk size, overlap, topK, reranker topN và evidence token budget.
3. Đo Recall@k, MRR, nDCG, facet coverage và duplicate rate.
4. Kiểm tra chunk boundary trên các mẫu truy vấn đúng và sai.
5. Thử một số chunk size/overlap có kiểm soát và tạo index tương ứng.
6. Chọn topK theo query type và đo candidate quality.
7. Đánh giá reranking, deduplication và diversity.
8. Đo token thực tế của prompt và phân bổ evidence budget.
9. Chạy answer evaluation với cùng rubric/evaluator version.
10. Ghi p50/p95 latency, token usage, cost/request và cost/passing answer.
11. Chọn cấu hình đáp ứng ngưỡng chất lượng và SLO.
12. Lưu manifest để tái lập và theo dõi regression sau triển khai.

## 21. Checklist trước khi đưa cấu hình vào production

- [ ] Chunk size có đơn vị rõ ràng và phù hợp cấu trúc tài liệu.
- [ ] Chunk không tách rời điều kiện, ngoại lệ, header bảng hoặc code logic.
- [ ] Overlap được đo để cân bằng continuity và duplicate rate.
- [ ] Mọi chunk giữ metadata nguồn, phiên bản và quyền truy cập.
- [ ] topK là candidate count, tách biệt final context selection.
- [ ] Filter tenant/ACL và trạng thái tài liệu được áp dụng trong retrieval.
- [ ] Có deduplication và reranking khi cần.
- [ ] Context assembler ưu tiên facet bắt buộc và nguồn có thẩm quyền.
- [ ] Evidence budget được tính sau khi trừ instruction, history, question, overhead và output.
- [ ] Token usage được đo bằng tokenizer phù hợp hoặc ước lượng có safety margin.
- [ ] Có benchmark cho query đơn, multi-facet, multi-hop và unanswerable.
- [ ] Đo retrieval metrics và answer quality trên cùng corpus snapshot.
- [ ] Theo dõi p50/p95 latency, input/output tokens và cost/request.
- [ ] Có ngưỡng chất lượng tối thiểu trước khi tối ưu chi phí.
- [ ] Lưu cấu hình, index generation và evaluation manifest để tái lập.

Điều chỉnh topK, kích thước đoạn và token ngữ cảnh là bài toán cân bằng giữa khả năng tìm đủ bằng chứng, độ tập trung của nội dung và tài nguyên xử lý. Chunk size xác định độ hạt của evidence; topK mở rộng tập ứng viên; context token budget chọn lượng bằng chứng thực sự được model sử dụng. Khi đo riêng từng stage rồi đánh giá kết hợp trên cùng benchmark, nhóm phát triển có thể chọn cấu hình đáp ứng chất lượng và SLO với chi phí hợp lý cho ứng dụng Spring AI RAG.
