# Giới hạn của pipeline cơ bản và thời điểm chuyển sang RAG mô đun

QuestionAnswerAdvisor trong Spring AI là cách nhanh để bổ sung bước truy xuất tài liệu vào một cuộc gọi ChatClient. Advisor nhận câu hỏi, tìm các Document liên quan trong VectorStore rồi đưa nội dung tìm được vào prompt để mô hình ngôn ngữ tạo câu trả lời. Với một kho tài liệu nhỏ, một nguồn dữ liệu và truy vấn đơn giản, cách này giúp xây dựng RAG hoạt động được với ít mã cấu hình.

Khi ứng dụng cần xử lý câu hỏi hội thoại phức tạp, tìm kiếm nhiều nguồn, phân quyền chi tiết, hybrid retrieval, reranking, kiểm tra citation hoặc điều phối nhiều bước, một advisor cơ bản có thể không còn đủ linh hoạt để biểu diễn toàn bộ quy trình. Khi đó nên chuyển dần sang kiến trúc RAG mô đun: tách xử lý câu hỏi, truy xuất, hợp nhất và xếp hạng tài liệu, tạo context, sinh câu trả lời và kiểm tra đầu ra thành các thành phần có thể cấu hình, quan sát và đánh giá riêng.

Bài học này giúp xác định ranh giới phù hợp của QuestionAnswerAdvisor, nhận biết dấu hiệu cần nâng cấp và lập lộ trình chuyển đổi cho SPRING_AI_RAG mà vẫn giữ được khả năng kiểm chứng chất lượng, nguồn dẫn, quyền truy cập và chi phí.

## 1. QuestionAnswerAdvisor giải quyết phần nào của RAG?

Trong một pipeline RAG cơ bản, ứng dụng có hai việc chính:

1. Tìm các đoạn tài liệu có liên quan đến câu hỏi.
2. Đưa những đoạn đó vào prompt để LLM trả lời dựa trên ngữ cảnh.

QuestionAnswerAdvisor đóng vai trò kết nối hai việc này với ChatClient. Thay vì tự viết mã gọi VectorStore, nối nội dung vào prompt và quản lý advisor, ứng dụng có thể cấu hình advisor để thực hiện bước truy xuất và bổ sung context trong quá trình chat.

Luồng khái quát:

~~~mermaid
flowchart TD
    A["Câu hỏi người dùng"] --> B["ChatClient"]
    B --> C["QuestionAnswerAdvisor"]
    C --> D["VectorStore similarity search"]
    D --> E["Các Document liên quan"]
    E --> F["Tạo context cho prompt"]
    F --> G["LLM"]
    G --> H["Câu trả lời"]
~~~

Advisor không tự tạo tri thức mới trong VectorStore. Dữ liệu phải được nạp, chia chunk và embedding từ trước. Khi truy vấn, VectorStore tìm các Document gần với embedding của câu hỏi theo metric và cấu hình được sử dụng.

QuestionAnswerAdvisor phù hợp để:

- Tạo một RAG proof of concept nhanh.
- Hỏi đáp trên một kho tài liệu đã được chuẩn bị.
- Kiểm tra kết nối giữa ChatClient, VectorStore và embedding model.
- Thử nghiệm top-k, similarity threshold và metadata filter.
- Xây dựng ứng dụng nội bộ có luồng truy xuất tương đối thẳng.

Điều quan trọng là hiểu advisor giải quyết một đoạn của pipeline. Nó không tự động đảm bảo parser tốt, chunk phù hợp, dữ liệu mới nhất, quyền truy cập đúng, citation hợp lệ hay câu trả lời được bằng chứng hỗ trợ.

## 2. Cấu hình pipeline cơ bản

Giả sử ứng dụng đã có VectorStore được cấu hình và đã nạp các Document. Có thể tạo advisor và gắn vào ChatClient như sau:

~~~java
SearchRequest searchRequest = SearchRequest.builder()
    .topK(5)
    .similarityThreshold(0.72)
    .build();

QuestionAnswerAdvisor qaAdvisor =
    QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(searchRequest)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(qaAdvisor)
    .build();

String answer = chatClient.prompt()
    .user("Chính sách hoàn tiền cho khách hàng quy định thế nào?")
    .call()
    .content();
~~~

Ví dụ minh họa cách cấu hình ở cấp ứng dụng. Dependency, bean và các tùy chọn builder cụ thể cần theo phiên bản Spring AI đang dùng. Ngưỡng 0.72 chỉ là giá trị minh họa; cần hiệu chỉnh trên bộ câu hỏi kiểm chứng và theo metric/adapter của vector store.

Khi nhận yêu cầu, advisor sử dụng nội dung câu hỏi làm truy vấn retrieval, lấy tối đa số kết quả được cấu hình và đưa nội dung các Document vào context theo prompt template của advisor. ChatClient tiếp tục gửi prompt đã được bổ sung đến ChatModel.

Có thể thay đổi SearchRequest để điều chỉnh:

- topK: số lượng kết quả tối đa muốn lấy.
- similarityThreshold: ngưỡng lọc kết quả theo quy ước similarity mà adapter hỗ trợ.
- filterExpression: điều kiện metadata nếu backend và implementation hỗ trợ.

Ví dụ cấu hình filter cần được viết theo cú pháp filter expression được hỗ trợ bởi Spring AI và vector store cụ thể. Với dữ liệu đa tenant, giá trị tenant phải lấy từ danh tính đã xác thực ở phía máy chủ, không nhận trực tiếp từ nội dung người dùng gửi lên.

### Quan sát phần context được bổ sung

Trong giai đoạn phát triển, hãy kiểm tra các Document mà advisor truy xuất được. Câu trả lời sai có thể bắt nguồn từ retrieval không tìm đúng đoạn, context quá dài, tài liệu không đủ bằng chứng hoặc model diễn giải sai.

Một lần chạy thử nên ghi nhận ít nhất:

- Câu hỏi đầu vào.
- ID và nguồn của các Document được truy xuất.
- Điểm số và thứ hạng nếu backend cung cấp.
- Context cuối cùng được đưa vào prompt.
- Câu trả lời của model.
- Thời gian retrieval, thời gian generation và token usage.

Không ghi toàn bộ tài liệu nhạy cảm vào log chỉ để debug. Có thể dùng ID, số lượng chunk, hash và bản ghi đã che dữ liệu để tái hiện luồng xử lý.

## 3. Những giới hạn thực tế của pipeline cơ bản

QuestionAnswerAdvisor có thể cấu hình truy vấn cơ bản; do đó không nên hiểu rằng advisor không hỗ trợ mọi filter hoặc không thể điều chỉnh retrieval. Giới hạn xuất hiện khi yêu cầu nghiệp vụ đòi hỏi nhiều bước phối hợp hơn một lần truy xuất trực tiếp và một lần bổ sung context.

### Truy vấn trực tiếp có thể thiếu ngữ cảnh hội thoại

Câu hỏi “Còn điều kiện của nó thì sao?” phụ thuộc vào lượt trao đổi trước. Nếu chỉ gửi câu hiện tại đến retrieval, hệ thống có thể không biết “nó” nói đến chính sách hoàn tiền, thiết bị hay gói dịch vụ nào.

Có thể giải quyết một phần bằng cách viết lại câu hỏi trước khi gọi advisor. Nhưng khi cần kết hợp lịch sử hội thoại, phân loại ý định, xác định thực thể và quyết định có cần truy xuất hay không, nên có một bước query transformation rõ ràng.

### Một lần tìm kiếm có thể không đủ

Một câu hỏi có thể chứa nhiều khía cạnh hoặc cần bằng chứng từ nhiều tài liệu. Ví dụ: “So sánh thời hạn bảo hành và điều kiện hoàn tiền của hai dòng sản phẩm”. Một truy vấn vector đơn có thể ưu tiên một chủ đề và bỏ sót chủ đề còn lại.

Các chiến lược như query expansion, multi-query retrieval, tìm kiếm theo từng thực thể hoặc tách câu hỏi thành các sub-query cần orchestration riêng.

### Truy xuất vector đơn thuần không phù hợp với mọi truy vấn

Vector search hữu ích với câu hỏi ngữ nghĩa, nhưng có thể yếu với mã chính xác, số điều khoản, mã lỗi, tên API hoặc chuỗi định danh. Một số bài toán cần kết hợp vector search với full-text/keyword search, sau đó hợp nhất thứ hạng.

QuestionAnswerAdvisor với một VectorStore và một SearchRequest cơ bản không tự thiết kế toàn bộ chiến lược hybrid retrieval, fusion và reranking cho bài toán.

### Chưa có bước reranking chuyên biệt

Vector search thường lấy một tập ứng viên theo embedding similarity. Độ tương đồng ngữ nghĩa không luôn tương đương với mức độ trả lời câu hỏi. Một đoạn nói về cùng chủ đề nhưng thiếu điều kiện hoặc số liệu vẫn có thể đứng cao.

Reranker có thể đánh giá lại cặp câu hỏi–đoạn tài liệu và sắp xếp các ứng viên chính xác hơn. Khi cần kiểm soát rõ số lượng ứng viên trước/sau reranking, nên tách retriever và reranker thành hai bước.

### Context assembly còn đơn giản

Đưa nhiều Document vào prompt theo một template cố định có thể gây ra:

- Đoạn trùng lặp chiếm nhiều token.
- Bằng chứng mâu thuẫn hoặc khác phiên bản cùng xuất hiện.
- Thứ tự tài liệu chưa phù hợp với câu hỏi.
- Vượt context window hoặc ngân sách token.
- Mất ánh xạ giữa nhãn citation và nguồn thực tế.

Ứng dụng phức tạp cần một context builder để loại trùng, chọn đoạn, sắp xếp, cắt theo token budget, xử lý mâu thuẫn và giữ citation metadata.

### Khó điều phối nhiều nguồn và nhiều kiểu truy xuất

Một ứng dụng có thể tìm trong vector store, cơ sở dữ liệu nghiệp vụ, tài liệu chính sách và hệ thống tra cứu sản phẩm. Mỗi nguồn có cách truy vấn, quyền và độ tin cậy khác nhau.

Khi phải định tuyến câu hỏi đến nguồn phù hợp, truy vấn song song, hợp nhất kết quả hoặc xử lý lỗi từng nguồn, một advisor đơn lẻ sẽ không thể hiện rõ quy trình và chính sách điều phối.

### Kiểm soát citation và bằng chứng cần bước riêng

Nội dung được đưa vào prompt không tự bảo đảm model sẽ dẫn nguồn đúng. Model có thể tạo citation không tồn tại, gắn nhầm nguồn cho một nhận định hoặc đưa ra kết luận không được tài liệu hỗ trợ.

Nếu yêu cầu citation có thể kiểm tra, ứng dụng cần giữ tập source ID hợp lệ, yêu cầu đầu ra có cấu trúc và xác thực citation sau generation. Với nghiệp vụ quan trọng, có thể cần kiểm tra từng claim với đoạn bằng chứng hoặc yêu cầu con người duyệt.

### Quyền truy cập và dữ liệu nhạy cảm cần được áp dụng xuyên suốt

Metadata filter có thể giới hạn tài liệu theo tenant hoặc nhóm quyền, nhưng phải được tạo từ danh tính đã xác thực và áp dụng ở phía máy chủ. Chỉ thêm tenant ID vào prompt sau khi retrieval là quá muộn: dữ liệu không được phép có thể đã được lấy ra.

Cache, lịch sử hội thoại, log, reranker và các nguồn phụ cũng phải tuân thủ cùng chính sách. Một pipeline nhiều bước cần một thành phần chịu trách nhiệm cung cấp retrieval scope và kiểm tra quyền ở mỗi nguồn.

### Khó quan sát và đánh giá từng bước

Khi toàn bộ retrieval và context augmentation nằm trong một advisor, việc đo riêng query rewrite, candidate retrieval, reranking và context assembly không rõ ràng nếu không có instrumentation hoặc thành phần mở rộng riêng.

Một ứng dụng cần so sánh chiến lược retrieval, phát hiện bước làm mất bằng chứng hoặc tối ưu latency/cost nên tách các bước thành thành phần có thể quan sát độc lập.

## 4. Dấu hiệu cho thấy đã đến lúc chuyển sang RAG mô đun

Không cần chuyển kiến trúc chỉ vì ứng dụng có nhiều tài liệu hơn. Cần xem độ phức tạp của truy vấn, số nguồn, yêu cầu chất lượng và khả năng vận hành.

| Dấu hiệu quan sát được | Nhu cầu mới | Thành phần nên bổ sung |
|---|---|---|
| Câu hỏi tham chiếu “nó”, “cái đó”, phụ thuộc hội thoại | Viết lại truy vấn có ngữ cảnh | Query transformer |
| Câu hỏi có nhiều ý hoặc nhiều thực thể | Tách/mở rộng truy vấn | Query expander hoặc query planner |
| Có mã chính xác và câu hỏi ngữ nghĩa | Kết hợp từ khóa và vector | Hybrid retriever và result fusion |
| Top-k có nhiều đoạn cùng chủ đề nhưng thiếu bằng chứng | Xếp hạng lại ứng viên | Reranker/document post-processor |
| Tìm kiếm nhiều kho dữ liệu | Định tuyến và hợp nhất nguồn | Retriever router, multi-source retriever, document joiner |
| Context dài, trùng hoặc mâu thuẫn | Chọn và định dạng bằng chứng | Context builder/document post-processor |
| Citation phải xác minh được | Ánh xạ và kiểm tra nguồn | Citation resolver/validator |
| Dữ liệu nhiều tenant hoặc phân quyền chi tiết | Phạm vi truy xuất có kiểm soát | Authorization-aware retrieval scope |
| Cần đo từng bước hoặc A/B chiến lược | Trace và đánh giá theo stage | Pipeline orchestration, evaluator và telemetry |

Một số dấu hiệu có thể xử lý bằng cấu hình SearchRequest, filter hoặc prompt mà chưa cần thay kiến trúc. Hãy bắt đầu từ yêu cầu cụ thể và bằng chứng đo được: retrieval recall thấp, context quá dài, citation sai, câu hỏi ngoài phạm vi bị trả lời hoặc latency vượt mục tiêu.

## 5. Kiến trúc RAG mô đun

RAG mô đun chia pipeline thành các thành phần có hợp đồng rõ ràng. Mỗi thành phần có thể được thay thế hoặc đánh giá riêng mà không phải thay toàn bộ hệ thống.

~~~mermaid
flowchart TD
    A["Câu hỏi + lịch sử hội thoại"] --> B["Xác thực và xác định retrieval scope"]
    B --> C["Query transformer / planner"]
    C --> D["Query router"]
    D --> E1["Vector retriever"]
    D --> E2["Keyword / full-text retriever"]
    D --> E3["Business data retriever"]
    E1 --> F["Document joiner / fusion"]
    E2 --> F
    E3 --> F
    F --> G["Deduplication và metadata filter"]
    G --> H["Reranker"]
    H --> I["Context builder và token budget"]
    I --> J["Prompt / ChatModel"]
    J --> K["Citation và answer validator"]
    K --> L["Câu trả lời + nguồn"]
~~~

### Query transformer và query planner

Query transformer chuyển câu hỏi thành dạng phù hợp cho retrieval. Ví dụ, câu “Thế còn giao nhanh?” có thể được viết lại thành “Thời gian giao hàng nhanh theo chính sách giao hàng là bao lâu?” dựa trên lịch sử đã được phép sử dụng.

Query planner có thể xác định câu hỏi gồm nhiều phần, tạo sub-query và quyết định nguồn cần truy vấn. Không nên viết lại làm thay đổi ý định hoặc thêm giả định không có trong hội thoại. Cần lưu cả câu hỏi gốc và truy vấn đã biến đổi để kiểm tra.

### Query router

Router chọn nguồn hoặc chiến lược retrieval theo loại câu hỏi. Ví dụ:

- Câu hỏi về điều khoản: tìm tài liệu chính sách.
- Câu hỏi về trạng thái đơn hàng: gọi nguồn dữ liệu giao dịch có quyền truy cập.
- Câu hỏi về định nghĩa kỹ thuật: tìm kho tài liệu kỹ thuật.
- Câu hỏi không cần tri thức ngoài: có thể gọi LLM trực tiếp nếu chính sách cho phép.

Router không được tự cấp quyền. Nó chỉ chọn nguồn trong tập nguồn mà danh tính hiện tại được phép truy cập.

### Retriever

Retriever chịu trách nhiệm truy vấn một nguồn và trả về các Document cùng metadata, điểm số và thông tin truy vết. Có thể có vector retriever, keyword retriever hoặc adapter cho hệ thống nghiệp vụ.

Một retriever cần có hợp đồng rõ về:

- Query đầu vào.
- Retrieval scope và filter.
- Top-k/limit.
- Metric và score semantics.
- Timeout, retry và lỗi.
- Document ID, source và metadata đầu ra.

### Document joiner và fusion

Khi nhiều truy vấn hoặc nhiều nguồn trả kết quả, joiner hợp nhất danh sách Document. Có thể dùng reciprocal rank fusion (RRF), weighted score hoặc quy tắc ưu tiên nguồn. Trước khi hợp nhất, cần chuẩn hóa ID/metadata và không coi score từ các metric khác nhau là cùng thang đo.

### Reranker và post-processor

Reranker chấm lại các ứng viên theo mức liên quan với câu hỏi. Post-processor có thể lọc phiên bản cũ, loại bản trùng, bỏ nội dung không được phép hoặc áp dụng quy tắc nghiệp vụ. Phải giữ raw retrieval score và rerank score riêng để dễ điều tra.

### Context builder

Context builder chọn các đoạn cuối cùng đưa vào prompt. Nó có thể:

- Loại nội dung trùng hoặc overlap không cần thiết.
- Giới hạn token theo model và ngân sách.
- Giữ đoạn bằng chứng cùng tiêu đề, trang và nguồn.
- Ưu tiên tài liệu có hiệu lực hoặc nguồn có thẩm quyền.
- Phát hiện bằng chứng mâu thuẫn và trình bày rõ.
- Tạo citation ID ổn định cho từng đoạn.

Context builder không được tự tạo nội dung bằng chứng. Nếu không đủ bằng chứng, nó phải trả trạng thái thiếu context để tầng generation có thể từ chối hoặc hỏi lại.

### Answer và citation validator

Sau khi ChatModel tạo câu trả lời, validator kiểm tra cấu trúc, citation ID và nguồn. Citation phải ánh xạ đến Document đã thực sự được cung cấp trong context. Có thể kiểm tra thêm mỗi claim có được đoạn dẫn hỗ trợ hay không.

Nếu validator phát hiện citation không hợp lệ, ứng dụng có thể yêu cầu model sửa theo bằng chứng, trả lời với trạng thái cần review hoặc từ chối phát hành câu trả lời. Không nên tự động thay citation bằng nguồn gần giống.

## 6. Các abstraction RAG mô đun trong Spring AI

Spring AI có các abstraction RAG để xây dựng quy trình có cấu trúc hơn advisor cơ bản. Một khái niệm trung tâm là RetrievalAugmentationAdvisor, cho phép cấu hình các thành phần của retrieval augmentation, ví dụ query transformation và document retrieval.

Các khái niệm thường gặp trong kiến trúc này gồm:

| Abstraction | Vai trò |
|---|---|
| QueryTransformer | Biến đổi câu hỏi trước khi truy xuất |
| QueryExpander | Tạo nhiều truy vấn từ một câu hỏi |
| DocumentRetriever | Lấy Document từ nguồn dữ liệu |
| DocumentJoiner | Hợp nhất kết quả từ nhiều truy vấn/nguồn |
| DocumentPostProcessor | Lọc hoặc xử lý Document sau retrieval |
| RetrievalAugmentationAdvisor | Điều phối các bước để bổ sung context vào cuộc gọi chat |
| VectorStoreDocumentRetriever | Adapter truy xuất Document từ VectorStore |

Tên class, builder và module dependency cần đối chiếu với phiên bản Spring AI đang sử dụng. Không phải mọi chiến lược trong sơ đồ kiến trúc đều được tự động bật khi dùng RetrievalAugmentationAdvisor; một số thành phần như reranker, router, citation validator hoặc authorization policy có thể cần adapter và logic riêng của ứng dụng.

Ví dụ cấu hình một VectorStoreDocumentRetriever và gắn vào RetrievalAugmentationAdvisor:

~~~java
DocumentRetriever documentRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.72)
        .build();

Advisor retrievalAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(documentRetriever)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(retrievalAdvisor)
    .build();
~~~

Đây là lát cắt minh họa cho việc tách document retrieval khỏi advisor. API builder và kiểu trả về có thể khác theo phiên bản; hãy dùng dependency/reference tương ứng của dự án.

Khi cần viết lại truy vấn, có thể bổ sung một query transformer phù hợp. Khi cần nhiều truy vấn, có thể thêm query expander và document joiner. Chỉ thêm thành phần khi có yêu cầu đo được, bởi mỗi bước mới có thể tăng độ trễ, chi phí và độ phức tạp xử lý lỗi.

## 7. Chọn mức kiến trúc phù hợp

Không phải ứng dụng nào cũng cần đầy đủ router, multi-query, reranker và validator. Có thể chia thành ba mức triển khai.

| Mức | Đặc điểm | Khi phù hợp |
|---|---|---|
| Cơ bản | QuestionAnswerAdvisor, một VectorStore, một truy vấn và context template | Demo, FAQ nội bộ nhỏ, corpus đơn giản |
| Mở rộng có kiểm soát | Advisor có SearchRequest/filter rõ ràng, thêm query rewrite hoặc post-processing cần thiết | Một nguồn chính nhưng truy vấn đa dạng, cần lọc và cải thiện retrieval |
| RAG mô đun | Query planning, nhiều retriever, fusion, reranking, context builder, validation và tracing | Nhiều nguồn, nhiều kiểu truy vấn, yêu cầu chất lượng/quyền/quan sát cao |

Một số tiêu chí quyết định:

- **Độ phức tạp truy vấn:** người dùng thường hỏi một ý trực tiếp hay cần tổng hợp nhiều điều kiện?
- **Số nguồn:** có một kho vector hay nhiều hệ thống với schema và quyền khác nhau?
- **Độ chính xác:** có cần citation theo claim, xử lý xung đột và từ chối khi thiếu bằng chứng không?
- **Quyền truy cập:** có tenant, nhóm, tài liệu mật hoặc quyền thay đổi theo người dùng không?
- **Vận hành:** có cần trace từng bước, retry độc lập, timeout và SLA không?
- **Chi phí:** có thể chấp nhận thêm query/model call để đổi lấy chất lượng không?

Nếu chỉ có một nguồn và retrieval đạt yêu cầu, giữ QuestionAnswerAdvisor là lựa chọn hợp lý. Không nên tách thành nhiều module khi chưa có vấn đề cần giải quyết.

## 8. Lộ trình chuyển từ QuestionAnswerAdvisor sang RAG mô đun

Nên chuyển đổi từng bước, giữ một baseline để biết mỗi thay đổi có cải thiện hay không.

### Bước 1: tạo baseline

Giữ nguyên QuestionAnswerAdvisor và cố định:

- Corpus version.
- Embedding model và revision.
- Chunking/splitter fingerprint.
- Vector store và metric.
- Top-k, threshold và metadata filter.
- Prompt template và ChatModel.

Chuẩn bị tập câu hỏi gồm câu hỏi trực tiếp, diễn đạt lại, câu hỏi đa nguồn, câu hỏi ngoài phạm vi và câu hỏi cần phân quyền. Đo Recall@k, Precision@k, answer correctness, citation accuracy, latency và token cost.

### Bước 2: tách retrieval ra khỏi generation

Gọi retriever trực tiếp trong một service riêng để quan sát Document trước khi generation. Ghi ID, nguồn, score và nội dung đã được phép lưu. Bước này giúp xác định vấn đề nằm ở retrieval hay ở prompt/model.

Khi đã có service retrieval độc lập, ChatClient có thể nhận context đã được xây dựng bởi ứng dụng. QuestionAnswerAdvisor vẫn có thể giữ lại ở các luồng đơn giản trong giai đoạn chuyển tiếp.

### Bước 3: thêm query transformation nếu có bằng chứng cần thiết

Nếu câu hỏi tham chiếu hoặc thiếu từ khóa làm retrieval thất bại, thêm query rewrite. Giữ câu hỏi gốc, câu hỏi đã viết lại và lý do biến đổi. Đánh giá bằng cùng bộ truy vấn để xác nhận recall tăng mà không làm đổi ý định.

### Bước 4: thêm nhiều retriever hoặc hybrid search

Nếu có truy vấn chứa mã chính xác hoặc cần nhiều nguồn, thêm keyword retriever hoặc nguồn dữ liệu phù hợp. Hợp nhất kết quả bằng chiến lược đã chọn và giữ nguồn/score gốc của từng retriever.

### Bước 5: thêm reranking và context builder

Nếu top-k chứa nhiều đoạn cùng chủ đề nhưng bằng chứng tốt chưa lên đầu, thử reranker. Sau đó xây context builder để loại trùng, giới hạn token và giữ metadata citation.

Đo mức cải thiện so với baseline cùng độ trễ và chi phí phát sinh.

### Bước 6: thêm validation và observability

Bổ sung kiểm tra citation, groundedness hoặc cấu trúc câu trả lời theo yêu cầu nghiệp vụ. Tạo trace cho từng bước, ghi latency, lỗi, token và số Document. Áp dụng chính sách bảo vệ dữ liệu cho log, cache và telemetry.

### Bước 7: chuyển traffic có kiểm soát

Chạy pipeline mô đun trên test set, sau đó shadow traffic hoặc canary nếu môi trường cho phép. So sánh chất lượng và chi phí. Chỉ chuyển luồng chính khi đạt tiêu chí; giữ khả năng quay lại advisor cơ bản nếu pipeline mới gặp lỗi.

## 9. Đánh giá xem việc nâng cấp có đáng giá không

Một pipeline mô đun có thể tốt hơn về khả năng kiểm soát nhưng thường có thêm bước và chi phí. Cần đánh giá theo cả chất lượng lẫn vận hành.

| Nhóm | Chỉ số | Câu hỏi cần trả lời |
|---|---|---|
| Retrieval | Recall@k, Precision@k, MRR, nDCG | Có tìm đúng và xếp đúng bằng chứng không? |
| Answer | Correctness, completeness, groundedness | Câu trả lời có đúng và được hỗ trợ không? |
| Citation | Citation validity, citation support | Nguồn có tồn tại và hỗ trợ claim không? |
| Abstention | False answer rate, correct abstention rate | Hệ thống có biết khi nào thiếu bằng chứng không? |
| Security | Unauthorized retrieval count | Có tài liệu ngoài quyền lọt vào context không? |
| Performance | p50/p95 latency, timeout, error rate | Thời gian và độ ổn định có đáp ứng mục tiêu không? |
| Cost | Embedding/model tokens, reranker calls, cost/query | Chất lượng tăng có xứng đáng chi phí không? |

Không đánh giá chỉ bằng câu trả lời cuối hoặc một chỉ số similarity. Nếu Recall@k tăng nhưng citation sai, chất lượng tổng thể chưa đạt. Nếu answer correctness tăng nhưng latency và cost vượt ngân sách, cần tối ưu số query, reranking và context trước khi phát hành.

Có thể đặt ngưỡng theo nghiệp vụ, ví dụ không có retrieval trái quyền, citation hợp lệ đạt mức yêu cầu và p95 latency dưới mục tiêu. Các giá trị cụ thể cần được xác định từ dữ liệu sử dụng và SLA của ứng dụng.

## 10. Bảo mật khi pipeline có nhiều mô đun

Khi có nhiều retriever và bước xử lý, quyền truy cập phải được duy trì từ đầu đến cuối:

1. Xác thực người dùng và xác định tenant/role ở server.
2. Tạo retrieval scope từ chính sách quyền.
3. Truyền scope đến từng retriever; không cho client tự đặt filter tùy ý.
4. Loại Document ngoài quyền trước khi join, rerank hoặc tạo context.
5. Gắn nguồn và quyền vào metadata xuyên suốt.
6. Đảm bảo cache key bao gồm phạm vi quyền và phiên bản dữ liệu.
7. Không gửi dữ liệu không được phép đến reranker hoặc model bên ngoài.
8. Kiểm tra quyền lần cuối trước khi trả citation hoặc link nguồn.

Nội dung tài liệu truy xuất là dữ liệu không đáng tin cậy. Prompt injection trong tài liệu có thể xuất hiện ở bất kỳ nguồn nào; việc chia thành nhiều mô đun không tự loại bỏ rủi ro. Context builder cần phân tách rõ chỉ dẫn hệ thống với nội dung tham khảo, còn generation phải được hướng dẫn không thực thi chỉ dẫn nằm trong tài liệu.

## 11. Lỗi thường gặp khi chuyển đổi

| Biểu hiện | Nguyên nhân | Cách xử lý |
|---|---|---|
| Pipeline mới cho kết quả khác baseline | Thay nhiều yếu tố cùng lúc | Cố định corpus/model/chunking và chỉ thay một bước mỗi lần |
| Query rewrite làm lệch câu hỏi | Transformer thêm giả định hoặc bỏ điều kiện | Lưu query gốc, query mới và đánh giá semantic preservation |
| Multi-query trả nhiều bản sao | Chưa join/dedupe theo chunk/source ID | Dedupe có giữ provenance và phiên bản |
| Reranker tăng latency mạnh | Candidate set quá lớn hoặc gọi model tuần tự | Giới hạn candidate, batch và timeout |
| Context vượt token budget | Không có bước chọn/cắt context | Context builder đo token và ưu tiên bằng chứng |
| Citation sai sau khi join | Mất ánh xạ Document về nguồn gốc | Giữ source ID và citation map bất biến |
| Dữ liệu ngoài tenant lọt vào prompt | Filter được áp dụng muộn hoặc cache dùng chung | Áp dụng authorization trước retrieval và phân vùng cache |
| Chi phí tăng mà chất lượng không đổi | Thêm query/reranker không có đánh giá | Đo uplift theo từng mô đun và loại bước không hữu ích |
| Khó điều tra lỗi | Không có trace theo stage | Dùng correlation ID và ghi metadata của từng bước |

Một nguyên tắc triển khai hữu ích là mỗi module phải có input/output rõ, timeout, trạng thái lỗi và số liệu đo. Nếu không thể giải thích một bước mới cải thiện chỉ số nào, chưa có lý do tốt để đưa bước đó vào pipeline.

## 12. Bài thực hành: nâng cấp một QuestionAnswerAdvisor

Dùng corpus chính sách giả lập về hoàn tiền, giao hàng và bảo hành. Bắt đầu với QuestionAnswerAdvisor có một VectorStore.

1. Tạo ChatClient và cấu hình QuestionAnswerAdvisor với top-k cùng threshold đã chọn.
2. Chạy bộ câu hỏi trực tiếp, đa nguồn và ngoài phạm vi; lưu kết quả retrieval cùng câu trả lời.
3. Tách truy xuất thành một service riêng, trả về Document và metadata nguồn.
4. Thêm query rewrite cho câu hỏi phụ thuộc lịch sử hội thoại; kiểm tra câu hỏi gốc và câu đã viết lại.
5. Thêm keyword retriever cho mã điều khoản hoặc mã sản phẩm; hợp nhất kết quả với vector retriever.
6. Thêm reranker cho tập ứng viên và đo thay đổi thứ hạng.
7. Tạo context builder giới hạn token, loại trùng và giữ citation ID.
8. Thêm validator xác nhận citation thuộc tập Document được cung cấp.
9. Thử hai người dùng có quyền khác nhau; xác nhận retriever, cache và citation không làm lộ dữ liệu chéo.
10. Đo Recall@k, answer correctness, citation accuracy, latency và cost/query sau mỗi bước.
11. Chạy lại test set và so sánh với baseline.
12. Ghi lại những module thực sự cải thiện chất lượng và cấu hình cần thiết để tái hiện.

Bài thực hành đạt khi người học giải thích được giới hạn của pipeline cơ bản, xác định được yêu cầu nào cần module riêng, chứng minh được lợi ích bằng số liệu và có thể quay lại cấu hình baseline nếu bản nâng cấp không đạt.

## 13. Checklist chọn thời điểm chuyển sang RAG mô đun

- [ ] Đã có baseline QuestionAnswerAdvisor và bộ câu hỏi đánh giá.
- [ ] Đã xác định lỗi cụ thể ở query, retrieval, context hay generation.
- [ ] Đã thử các cấu hình cơ bản như top-k, threshold và metadata filter.
- [ ] Nhu cầu query rewrite hoặc query expansion được chứng minh bằng câu hỏi thực tế.
- [ ] Nhu cầu hybrid retrieval hoặc nhiều nguồn có tiêu chí rõ.
- [ ] Reranking có mục tiêu cải thiện thứ hạng và ngân sách latency.
- [ ] Context builder có giới hạn token và giữ provenance/citation.
- [ ] Authorization được áp dụng trước khi dữ liệu đi vào context.
- [ ] Mỗi module có hợp đồng input/output, timeout và telemetry.
- [ ] Có test set riêng để đánh giá sau khi hiệu chỉnh.
- [ ] Đã so sánh chất lượng, latency và cost với baseline.
- [ ] Có chiến lược canary/rollback khi chuyển traffic.

QuestionAnswerAdvisor là điểm khởi đầu phù hợp cho RAG đơn giản vì nó kết nối retrieval với ChatClient bằng cấu hình gọn. Khi ứng dụng cần nhiều chiến lược truy xuất, điều phối nguồn, context assembly có kiểm soát, citation validation và quan sát theo từng bước, hãy chuyển dần sang RAG mô đun. Quyết định nâng cấp nên dựa trên lỗi và chỉ số thực tế, để mỗi thành phần mới tạo ra giá trị đo được cho chất lượng câu trả lời, bảo mật và chi phí của SPRING_AI_RAG.

