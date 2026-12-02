# QueryExpander và mục đích tìm thêm cách diễn đạt

Một câu hỏi của người dùng có thể đúng về ý nghĩa nhưng chưa dùng đúng từ ngữ xuất hiện trong tài liệu. Người dùng hỏi “Bao lâu thì tôi nhận được hàng?”, trong khi tài liệu viết “thời gian giao hàng tiêu chuẩn là 3 đến 5 ngày làm việc kể từ khi bàn giao cho đơn vị vận chuyển”. Nếu chỉ truy vấn bằng một cách diễn đạt, hệ thống có thể bỏ lỡ đoạn tài liệu phù hợp vì khác biệt từ vựng, cách đặt câu hoặc góc nhìn.

QueryExpander giải quyết vấn đề này bằng cách biến một câu hỏi thành danh sách các truy vấn có cách diễn đạt hoặc góc tiếp cận khác nhau. Hệ thống chạy retrieval cho từng truy vấn rồi hợp nhất các Document tìm được. Mục tiêu là tăng khả năng tìm thấy bằng chứng liên quan, đặc biệt khi câu hỏi ngắn, dùng từ đồng nghĩa, chứa thuật ngữ không nhất quán hoặc có nhiều khía cạnh.

Trong Spring AI, QueryExpander là abstraction thuộc giai đoạn pre-retrieval. MultiQueryExpander là implementation dùng ChatModel để tạo các biến thể ngữ nghĩa. Bài học này trình bày cách dùng query expansion, phân biệt nó với query rewriting và query decomposition, tích hợp vào RetrievalAugmentationAdvisor, kiểm soát độ lệch ý nghĩa và đánh giá hiệu quả trong SPRING_AI_RAG.

## 1. Vì sao cần mở rộng truy vấn?

Vector search dựa trên embedding để tìm các đoạn có biểu diễn gần với câu hỏi. Embedding model có thể xử lý nhiều cách diễn đạt tương tự, nhưng không bảo đảm mọi thuật ngữ, tên gọi nội bộ, từ viết tắt hoặc cách hỏi đều được ánh xạ tốt.

Ví dụ, một người dùng hỏi:

~~~text
Bao lâu thì tôi nhận được hàng?
~~~

Trong tài liệu, nội dung có thể được viết:

~~~text
Thời gian giao hàng tiêu chuẩn là 3 đến 5 ngày làm việc kể từ khi
đơn hàng được bàn giao cho đơn vị vận chuyển.
~~~

Các cách diễn đạt có thể thử:

| Loại diễn đạt | Truy vấn thay thế |
|---|---|
| Giữ ý hỏi ban đầu | Bao lâu thì tôi nhận được hàng? |
| Dùng thuật ngữ trong chính sách | Thời gian giao hàng tiêu chuẩn là bao lâu? |
| Nêu mốc tính thời gian | Có bao nhiêu ngày làm việc kể từ lúc bàn giao cho đơn vị vận chuyển? |
| Dùng cách hỏi khác | Đơn hàng thường mất mấy ngày để được giao đến khách hàng? |

Mỗi truy vấn có thể tìm thấy một đoạn bằng chứng khác nhau. Truy vấn thứ nhất giữ ngôn ngữ tự nhiên của người dùng; truy vấn thứ hai gần với thuật ngữ tài liệu; truy vấn thứ ba nhấn mạnh mốc bắt đầu tính thời gian.

Query expansion đặc biệt hữu ích khi:

- Người dùng dùng từ đồng nghĩa hoặc cách diễn đạt khác tài liệu.
- Tài liệu và câu hỏi dùng thuật ngữ chuyên ngành khác nhau.
- Câu hỏi chứa từ viết tắt, tên gọi nội bộ hoặc nhiều tên gọi cho cùng một khái niệm.
- Câu hỏi rộng có thể tiếp cận từ nhiều góc độ.
- Một câu hỏi có nhiều khía cạnh cần tìm bằng chứng riêng.
- Retrieval baseline bỏ sót tài liệu có liên quan dù corpus đã chứa đáp án.

Mở rộng truy vấn không làm dữ liệu trong vector store đầy đủ hơn. Nó chỉ tạo thêm cách tìm trong dữ liệu hiện có. Nếu tài liệu không chứa câu trả lời, nhiều truy vấn hơn cũng không tạo ra bằng chứng còn thiếu.

## 2. QueryExpander làm gì?

QueryExpander nhận một đối tượng Query và trả về danh sách Query. Mỗi phần tử là một truy vấn được dùng để tìm tài liệu. Hợp đồng này cho phép thay thế cách tạo biến thể mà không phải viết lại toàn bộ phần retrieval.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Câu hỏi gốc"] --> B["QueryExpander"]
    B --> C1["Truy vấn gốc"]
    B --> C2["Biến thể 1"]
    B --> C3["Biến thể 2"]
    B --> C4["Biến thể 3"]
    C1 --> D["Retrieval"]
    C2 --> D
    C3 --> D
    C4 --> D
    D --> E["Các danh sách Document"]
    E --> F["DocumentJoiner"]
    F --> G["Tập Document hợp nhất"]
    G --> H["Rerank / tạo context"]
~~~

QueryExpander hoạt động trước retrieval. Nó không trực tiếp tìm tài liệu, không tạo embedding cho tài liệu và không sinh câu trả lời cuối cùng. Nhiệm vụ của nó là cung cấp nhiều truy vấn cho các thành phần truy xuất phía sau.

Trong Spring AI, interface QueryExpander có phương thức expand(Query) trả về List<Query>. Một implementation có thể dùng quy tắc xác định, từ điển thuật ngữ, taxonomy của doanh nghiệp hoặc ChatModel để tạo biến thể.

Một query expansion tốt cần giữ nguyên ý định của câu hỏi. Các biến thể được phép thay cách diễn đạt, làm rõ thuật ngữ hoặc tách các khía cạnh đã có trong yêu cầu. Chúng không được tự thêm điều kiện, giả định hay dữ kiện mà người dùng chưa nêu.

## 3. Phân biệt expansion, rewrite và decomposition

Ba kỹ thuật này có mục tiêu gần nhau nhưng đầu ra và cách dùng khác nhau.

| Kỹ thuật | Đầu ra | Mục đích |
|---|---|---|
| Query rewriting | Một truy vấn đã viết lại | Làm câu hỏi rõ và phù hợp hơn cho retrieval |
| Query expansion | Nhiều truy vấn thay thế hoặc bổ sung | Tìm thêm cách diễn đạt và góc nhìn |
| Query decomposition | Nhiều truy vấn con cho từng phần của câu hỏi | Chia câu hỏi phức tạp thành các phần có thể truy xuất riêng |

### Query rewriting

Rewrite thường tạo một câu hỏi chuẩn hóa duy nhất. Ví dụ:

~~~text
Câu hỏi gốc:
Cái này mất bao lâu?

Câu hỏi đã viết lại:
Thời gian giao hàng tiêu chuẩn của đơn hàng là bao lâu?
~~~

Rewrite phù hợp khi câu hỏi thiếu chủ thể hoặc chứa tham chiếu đến lượt hội thoại trước. Trong Spring AI, RewriteQueryTransformer và CompressionQueryTransformer giải quyết các bài toán query transformation tương ứng.

### Query expansion

Expansion giữ lại câu hỏi gốc và tạo thêm các cách diễn đạt có cùng mục tiêu tìm kiếm:

~~~text
1. Cái này mất bao lâu?
2. Thời gian giao hàng tiêu chuẩn là bao lâu?
3. Đơn hàng mất mấy ngày làm việc kể từ lúc bàn giao cho đơn vị vận chuyển?
~~~

Các truy vấn được tìm kiếm để mở rộng cơ hội tìm thấy bằng chứng. Một biến thể không nhất thiết phải là câu hỏi chuẩn hơn; nó có thể tiếp cận cùng chủ đề bằng từ vựng khác.

### Query decomposition

Decomposition tách một câu hỏi nhiều phần thành các truy vấn con có đáp án riêng:

~~~text
Câu hỏi:
So sánh thời gian giao hàng và thời hạn bảo hành của thiết bị.

Truy vấn con:
1. Thời gian giao hàng tiêu chuẩn là bao lâu?
2. Thiết bị được bảo hành trong bao lâu?
~~~

Đây là hai phần thông tin khác nhau, không phải hai cách nói tương đương. Sau khi truy xuất, ứng dụng cần giữ quan hệ giữa từng truy vấn con và phần câu trả lời tương ứng.

### Chọn đúng kỹ thuật

- Câu hỏi mơ hồ vì thiếu ngữ cảnh hội thoại: ưu tiên rewrite hoặc compression.
- Câu hỏi rõ ý nhưng thuật ngữ có nhiều cách diễn đạt: dùng expansion.
- Câu hỏi có nhiều yêu cầu độc lập: dùng decomposition.
- Câu hỏi chứa mã định danh hoặc chuỗi chính xác: kết hợp keyword search; không trông chờ expansion thay thế tìm kiếm chính xác.

Có thể kết hợp các kỹ thuật, nhưng cần theo dõi thứ tự và tránh tạo quá nhiều truy vấn trùng ý.

## 4. Các chiến lược mở rộng truy vấn

Query expansion có thể được thực hiện bằng quy tắc xác định hoặc bằng mô hình ngôn ngữ.

### Mở rộng bằng từ điển và synonym

Ứng dụng duy trì danh sách thuật ngữ tương đương trong miền nghiệp vụ.

Ví dụ:

| Thuật ngữ gốc | Biến thể |
|---|---|
| hoàn tiền | trả lại tiền, refund |
| giao hàng nhanh | giao nhanh, express delivery |
| bảo hành | warranty, thời hạn bảo hành |
| đặt lại mật khẩu | khôi phục mật khẩu, reset password |
| vector store | kho vector, vector database |

Ưu điểm là kết quả dễ kiểm soát, nhanh và không cần gọi LLM. Nhược điểm là cần duy trì từ điển, có thể bỏ sót cách nói mới và khó xử lý câu hỏi tự nhiên phức tạp.

Không nên thay thế từ trong câu hỏi một cách máy móc. Một từ có thể có nhiều nghĩa theo ngữ cảnh. Từ điển nên dựa trên miền nghiệp vụ và được kiểm thử với câu hỏi thật.

### Mở rộng bằng thuật ngữ và taxonomy

Một thuật ngữ có thể có tên chính thức, tên viết tắt, tên cũ hoặc tên sản phẩm. Ví dụ, câu hỏi về “MFA” có thể cần thêm biến thể “xác thực đa yếu tố” hoặc “multi-factor authentication”.

Taxonomy có thể mô tả quan hệ giữa khái niệm cha/con, sản phẩm, loại lỗi hoặc nhóm chính sách. Khi mở rộng, chỉ dùng các quan hệ hợp lệ trong taxonomy đã được quản lý. Không tự coi hai khái niệm gần nhau là đồng nghĩa.

### Mở rộng bằng LLM

LLM có thể tạo nhiều truy vấn đa dạng về ngữ nghĩa từ một câu hỏi. Cách này hữu ích khi không thể liệt kê trước mọi cách diễn đạt.

Spring AI cung cấp MultiQueryExpander cho mục đích đó. Component dùng ChatClient để tạo các biến thể và có thể tùy chỉnh prompt cùng số lượng truy vấn.

### Mở rộng theo nhiều góc nhìn

Một câu hỏi có thể được diễn đạt theo:

- Thuật ngữ trong tài liệu.
- Từ ngữ người dùng thường dùng.
- Tên gọi chính thức và tên viết tắt.
- Điều kiện hoặc mốc thời gian được hỏi.
- Khía cạnh liên quan của cùng chủ đề.

Các góc nhìn phải vẫn phục vụ cùng nhu cầu thông tin. Nếu câu hỏi hỏi thời hạn hoàn tiền, không mở rộng sang quy trình khiếu nại hoặc điều kiện bảo hành trừ khi người dùng đã yêu cầu những nội dung đó.

## 5. MultiQueryExpander trong Spring AI

MultiQueryExpander là implementation dùng ChatModel để tạo các biến thể truy vấn có ý nghĩa khác nhau. Nó giúp retrieval tiếp cận nội dung từ nhiều cách diễn đạt và tăng khả năng tìm thấy tài liệu phù hợp.

Ví dụ cấu hình:

~~~java
MultiQueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(3)
    .build();

List<Query> queries = queryExpander.expand(
    new Query("Bao lâu thì tôi nhận được hàng?")
);
~~~

Trong đó:

- chatClientBuilder cung cấp ChatClient.Builder dùng để gọi model.
- numberOfQueries đặt số lượng truy vấn biến thể mà expander yêu cầu tạo.
- expand nhận Query gốc và trả về danh sách Query.

Theo cấu hình mặc định, MultiQueryExpander đưa cả truy vấn gốc vào danh sách. Có thể tắt hành vi này nếu ứng dụng có lý do cụ thể:

~~~java
MultiQueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(3)
    .includeOriginal(false)
    .build();
~~~

Nếu giữ mặc định, số truy vấn thực tế có thể nhiều hơn số biến thể được yêu cầu vì danh sách còn chứa câu hỏi gốc. Trong phần đo lường, hãy ghi số truy vấn thực tế sau expansion thay vì chỉ ghi tham số builder.

Prompt của MultiQueryExpander có thể được tùy chỉnh bằng promptTemplate. Điều này hữu ích khi cần quy định ngôn ngữ, phong cách biến thể, thuật ngữ nghiệp vụ hoặc định dạng đầu ra.

### Cấu hình ChatClient cho expansion

Query expansion là tác vụ tạo truy vấn phục vụ tìm kiếm. Câu trả lời cần ổn định, ít sáng tạo và giữ đúng các ràng buộc của câu hỏi. Nên cấu hình model với temperature thấp, chẳng hạn 0.0 nếu provider hỗ trợ, và kiểm thử trên tập câu hỏi đại diện.

Không nên yêu cầu LLM “tạo càng nhiều câu hỏi càng tốt”. Hãy đặt số lượng hữu hạn, yêu cầu các biến thể khác nhau về từ vựng nhưng giữ nguyên mục tiêu thông tin, và cấm thêm thông tin không có trong câu hỏi gốc.

## 6. Tích hợp MultiQueryExpander với RetrievalAugmentationAdvisor

RetrievalAugmentationAdvisor có thể điều phối query expansion cùng bước document retrieval và document joining. Khi có QueryExpander, advisor mở rộng câu hỏi rồi thực hiện retrieval cho từng truy vấn. Các thao tác truy xuất có thể chạy song song bằng TaskExecutor được cấu hình cho advisor.

Ví dụ cấu hình:

~~~java
MultiQueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(3)
    .build();

DocumentRetriever documentRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.70)
        .build();

Advisor retrievalAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .queryExpander(queryExpander)
        .documentRetriever(documentRetriever)
        .documentJoiner(new ConcatenationDocumentJoiner())
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(retrievalAdvisor)
    .build();

String answer = chatClient.prompt()
    .user("Bao lâu thì tôi nhận được hàng?")
    .call()
    .content();
~~~

Ví dụ thể hiện các bước chính:

1. MultiQueryExpander tạo danh sách truy vấn.
2. DocumentRetriever tìm Document cho từng Query.
3. DocumentJoiner hợp nhất các danh sách kết quả.
4. RetrievalAugmentationAdvisor đưa tập Document đã hợp nhất vào bước bổ sung context.
5. ChatModel tạo câu trả lời dựa trên context.

Các class và builder thuộc module RAG của Spring AI. Cần thêm dependency spring-ai-rag và dùng import/version tương ứng với BOM của dự án. Ví dụ trên minh họa API của Spring AI Reference 2.1.0; nếu dự án dùng phiên bản khác, hãy kiểm tra API của phiên bản đó trước khi sao chép mã.

### Vai trò của DocumentJoiner

Khi nhiều truy vấn tìm kiếm cùng một kho dữ liệu, một Document có thể xuất hiện trong nhiều danh sách. Nếu giữ tất cả bản sao, context có thể bị lặp và một nguồn chiếm nhiều vị trí.

ConcatenationDocumentJoiner nối các danh sách kết quả, giữ lần xuất hiện đầu tiên khi gặp Document trùng và giữ score của Document. Đây là cách hợp nhất đơn giản cho nhiều truy vấn.

Khi cần kết hợp thứ hạng từ các danh sách truy vấn khác nhau, có thể cân nhắc chiến lược rank fusion phù hợp với phiên bản Spring AI. Không nên so sánh trực tiếp raw score nếu chúng được tính từ các query khác nhau hoặc từ metric không tương thích. Hãy ghi thứ hạng và nguồn truy vấn để có thể giải thích kết quả sau hợp nhất.

## 7. Thiết kế prompt expansion có kiểm soát

Chất lượng biến thể phụ thuộc nhiều vào chỉ dẫn dành cho model. Một prompt quá mở có thể tạo ra những câu hỏi mới nhưng không còn cùng ý định.

Một prompt tốt cần quy định:

- Giữ nguyên ý định và phạm vi câu hỏi gốc.
- Tạo các cách diễn đạt khác nhau, tránh lặp lại cùng một câu.
- Dùng thuật ngữ chuyên ngành và từ đồng nghĩa phù hợp với miền dữ liệu.
- Giữ nguyên tên riêng, mã định danh, số liệu và điều kiện được nêu.
- Không tự thêm ngày, địa điểm, loại sản phẩm hoặc giả định.
- Không biến một câu hỏi thành nhiều câu hỏi khác chủ đề.
- Trả kết quả theo định dạng mà component có thể phân tích.

Ví dụ chỉ dẫn bằng ngôn ngữ tự nhiên:

~~~text
Tạo tối đa ba truy vấn thay thế cho câu hỏi đầu vào để tìm tài liệu
trong kho chính sách dịch vụ.

Mỗi truy vấn phải:
- Giữ nguyên mục tiêu thông tin của câu hỏi gốc.
- Dùng cách diễn đạt hoặc thuật ngữ khác nhau.
- Ưu tiên thuật ngữ có thể xuất hiện trong tài liệu.
- Giữ nguyên tên riêng, mã, số liệu và điều kiện đã nêu.
- Không thêm giả định hoặc yêu cầu mới.
- Không lặp lại các biến thể có cùng ý nghĩa và cùng cấu trúc.

Chỉ trả về danh sách truy vấn theo định dạng yêu cầu.
~~~

Đây là nội dung gợi ý để tùy chỉnh promptTemplate; không phải prompt mặc định của MultiQueryExpander.

### Giữ lại câu hỏi gốc

Truy vấn gốc phản ánh chính xác ý định của người dùng. Nếu chỉ tìm bằng các biến thể do model tạo, hệ thống có thể mất một thuật ngữ quan trọng hoặc chuyển trọng tâm.

Mặc định includeOriginal giúp giữ lại câu hỏi gốc. Chỉ tắt khi ứng dụng đã có một bước khác bảo đảm truy vấn gốc được thực hiện, hoặc khi có lý do đánh giá cụ thể.

## 8. Kiểm soát semantic drift

Semantic drift xảy ra khi biến thể dần thay đổi ý nghĩa câu hỏi. Ví dụ:

~~~text
Câu hỏi gốc:
Tôi có bao lâu để yêu cầu hoàn tiền?

Biến thể phù hợp:
Thời hạn gửi yêu cầu hoàn tiền là bao nhiêu ngày?

Biến thể lệch ý:
Điều kiện nào để được hoàn tiền?

Biến thể lệch phạm vi:
Tôi cần làm gì để khiếu nại quyết định từ chối hoàn tiền?
~~~

Các câu sau có liên quan đến hoàn tiền nhưng hỏi những thông tin khác nhau. Nếu đưa chúng vào cùng một nhóm expansion, hệ thống có thể tìm tài liệu ngoài nhu cầu ban đầu và tạo context nhiễu.

Có thể giảm semantic drift bằng cách:

1. Giữ câu hỏi gốc trong tập truy vấn.
2. Giới hạn số biến thể.
3. Dùng prompt có ràng buộc về mục tiêu và phạm vi.
4. Kiểm tra các thực thể, con số, thời hạn và điều kiện quan trọng.
5. Loại biến thể trùng hoặc khác ý định bằng rule hoặc bộ đánh giá.
6. Theo dõi truy vấn nào thực sự tìm ra bằng chứng liên quan.
7. Kiểm thử riêng các câu hỏi có phủ định, ngoại lệ hoặc nhiều điều kiện.

Không nên chỉ đánh giá biến thể bằng cách xem câu có trôi chảy hay không. Một câu rất tự nhiên vẫn có thể hỏi sai nội dung.

## 9. Xử lý ngôn ngữ, từ viết tắt và thuật ngữ miền

Với ứng dụng tiếng Việt, câu hỏi và tài liệu có thể sử dụng nhiều cách gọi:

- “đăng nhập một lần” và “SSO”.
- “xác thực đa yếu tố” và “MFA”.
- “đặt lại mật khẩu” và “reset password”.
- “kho vector” và “vector database”.

Query expansion có thể tạo biến thể giữ cả thuật ngữ tiếng Việt và tiếng Anh nếu corpus có cả hai. Tuy nhiên, cần phân biệt expansion với translation.

- Expansion tạo nhiều cách diễn đạt hoặc góc nhìn.
- TranslationQueryTransformer chuyển câu hỏi sang ngôn ngữ phù hợp với embedding model.
- RewriteQueryTransformer tạo một truy vấn rõ ràng hơn.
- CompressionQueryTransformer dùng lịch sử hội thoại để tạo truy vấn độc lập.

Nếu embedding model hỗ trợ tiếng Việt tốt, không cần dịch mọi truy vấn sang tiếng Anh. Nếu model yếu với một ngôn ngữ, hãy đánh giá riêng chiến lược dịch bằng cùng tập câu hỏi và giữ lại truy vấn gốc để đối chiếu.

Với thuật ngữ nội bộ, có thể kết hợp từ điển được quản lý với MultiQueryExpander. Từ điển giúp bảo toàn tên chính thức và mã; LLM tạo thêm cách diễn đạt tự nhiên. Các thuật ngữ nhạy cảm hoặc tên định danh nên được kiểm soát bằng quy tắc xác định thay vì để model tự biến đổi.

## 10. Hợp nhất kết quả và xử lý trùng lặp

Sau khi chạy retrieval cho nhiều truy vấn, hệ thống có thể nhận nhiều lần cùng một Document. Cần xác định bản ghi trùng bằng ID ổn định hoặc metadata nguồn, không chỉ bằng nội dung hiển thị.

Các trường nên giữ trong kết quả hợp nhất:

| Trường | Mục đích |
|---|---|
| documentId/chunkId | Định danh đoạn tài liệu |
| docId | Tài liệu nguồn |
| source | Đường dẫn hoặc định danh nguồn |
| version | Phiên bản nội dung |
| queryId | Truy vấn expansion đã tìm thấy đoạn |
| rank | Vị trí trong kết quả của truy vấn đó |
| rawScore | Điểm do backend trả về |
| metric | Metric được dùng để tính điểm |

Một Document được tìm thấy bởi nhiều truy vấn có thể là bằng chứng hữu ích: nhiều cách diễn đạt cùng tìm thấy một đoạn cho thấy nó có độ bao phủ tốt. Tuy nhiên, không nên nhân bản Document trong context. Có thể lưu số lần được tìm thấy và danh sách queryId trong metadata hoặc trace, rồi chỉ đưa một bản nội dung vào context.

Nếu các truy vấn sử dụng cùng backend và metric, score có thể hữu ích để chẩn đoán. Nhưng score của các truy vấn khác nhau không nhất thiết có cùng phân bố. Khi hợp nhất, nên giữ thứ hạng gốc và cân nhắc rank fusion thay vì cộng raw score một cách tùy tiện.

## 11. Chi phí, latency và concurrency

Mở rộng truy vấn có thể cải thiện recall nhưng làm tăng số thao tác. Một lần gọi người dùng có thể phát sinh:

- Một lần gọi ChatModel để tạo biến thể nếu dùng MultiQueryExpander.
- Nhiều lần retrieval tương ứng với các Query.
- Nhiều thao tác embedding cho truy vấn tùy cơ chế batching của embedding provider.
- Một bước hợp nhất, khử trùng và có thể thêm reranking.

Nếu có Q truy vấn thực tế và topK là K, số candidate trước khi khử trùng có thể lên đến khoảng Q × K. Đây là cận trên đơn giản; số thực tế phụ thuộc threshold, filter, backend và số kết quả có sẵn.

Các cách kiểm soát chi phí:

- Chỉ expansion với nhóm câu hỏi có dấu hiệu cần nhiều cách diễn đạt.
- Giới hạn numberOfQueries.
- Giữ truy vấn gốc và tạo ít biến thể nhưng có tính bổ sung.
- Dùng cache theo câu hỏi đã chuẩn hóa, corpus/index version và cấu hình expander.
- Giới hạn concurrency của retrieval executor.
- Dedupe trước khi gọi reranker.
- Theo dõi số token cho prompt expansion và số lần embedding.
- Dùng timeout và giới hạn retry cho từng bước.

Chạy retrieval song song có thể giảm latency tổng thể nhưng tăng tải đồng thời lên vector store và embedding provider. Cần đặt giới hạn phù hợp với quota, connection pool và năng lực backend. Không tăng số truy vấn chỉ để hy vọng kết quả tốt hơn.

## 12. Đánh giá hiệu quả của query expansion

Cần so sánh baseline một truy vấn với pipeline có expansion trên cùng corpus và cùng tập câu hỏi. Giữ cố định embedding model, chunking, metric, filter, topK và cấu hình generation để xác định tác động của expansion.

### Chỉ số retrieval

- Recall@k: bằng chứng liên quan có xuất hiện trong top-k không?
- Precision@k: trong các kết quả đầu, bao nhiêu đoạn thực sự liên quan?
- MRR: kết quả liên quan đầu tiên đứng ở vị trí nào?
- nDCG: thứ hạng có ưu tiên các bằng chứng quan trọng không?
- Unique document ratio: kết quả sau dedupe có đến từ nhiều đoạn/tài liệu hữu ích không?

### Chỉ số chất lượng expansion

- Query count: số truy vấn thực tế sau khi mở rộng.
- Duplicate query rate: tỷ lệ biến thể trùng hoặc gần trùng.
- Semantic preservation: biến thể có giữ nguyên mục tiêu và điều kiện không?
- Query coverage: biến thể có bổ sung thuật ngữ hoặc góc nhìn mới không?
- Unsupported detail rate: tỷ lệ biến thể tự thêm thông tin không có trong câu hỏi.

### Chỉ số toàn pipeline

- Answer correctness và completeness.
- Citation validity và citation support.
- Abstention quality với câu hỏi ngoài phạm vi.
- Latency p50/p95.
- Token usage và cost per query.
- Tỷ lệ lỗi/timeout của expansion và retrieval.

Không kết luận expansion tốt chỉ vì số Document tăng. Nếu recall tăng nhưng precision giảm mạnh, context có thể nhiều nhiễu hơn. Nếu câu trả lời không cải thiện nhưng latency và chi phí tăng, nên giảm số biến thể hoặc chỉ bật expansion cho những nhóm câu hỏi thực sự cần.

## 13. Khi nào không nên dùng QueryExpander?

Query expansion không phải bước bắt buộc cho mọi yêu cầu. Các trường hợp sau thường không cần hoặc cần chiến lược khác:

| Tình huống | Lý do | Hướng xử lý |
|---|---|---|
| Câu hỏi ngắn nhưng đã truy xuất tốt | Không có bằng chứng expansion cải thiện | Dùng truy vấn gốc |
| Câu hỏi chứa mã chính xác | Biến thể có thể làm thay đổi mã | Kết hợp keyword/exact search |
| Câu hỏi phụ thuộc lịch sử | Cần khôi phục chủ thể và ngữ cảnh | Dùng query compression/rewrite |
| Câu hỏi gồm nhiều yêu cầu độc lập | Các phần cần câu trả lời riêng | Decompose thành sub-query |
| Corpus nhỏ, truy vấn đơn giản | Chi phí thêm không tạo giá trị rõ | Giữ pipeline cơ bản |
| Yêu cầu latency rất thấp | LLM expansion làm tăng thời gian | Dùng synonym rule hoặc không expansion |
| Câu hỏi có ràng buộc pháp lý/số liệu chính xác | LLM có thể làm lệch điều kiện | Dùng rule, từ điển và kiểm tra biến thể |

Nếu dữ liệu không có bằng chứng, query expansion không thể bù đắp bằng cách tạo thêm câu hỏi. Cần báo thiếu dữ liệu thay vì mở rộng vô hạn.

## 14. Quan sát và xử lý lỗi

Một pipeline có expansion cần ghi lại mối quan hệ giữa câu hỏi gốc, các biến thể và kết quả retrieval. Nếu chỉ lưu câu hỏi gốc và câu trả lời cuối, rất khó xác định biến thể nào tạo ra kết quả hữu ích hoặc gây nhiễu.

Một trace nên ghi:

| Trường | Ý nghĩa |
|---|---|
| requestId | Định danh yêu cầu người dùng |
| originalQuery | Câu hỏi gốc |
| expandedQueryCount | Số truy vấn thực tế |
| expandedQueries | Danh sách truy vấn đã che dữ liệu nếu cần |
| expanderModel | Model và revision tạo biến thể |
| retrievalResultsByQuery | Kết quả theo từng truy vấn |
| joinStrategy | Cách hợp nhất Document |
| deduplicatedCount | Số Document sau dedupe |
| rerankedCount | Số Document sau reranking |
| latencyByStage | Thời gian expansion/retrieval/join |
| tokenUsage/cost | Chi phí theo bước |
| errorStatus | Trạng thái và nguyên nhân lỗi |

Không ghi dữ liệu nhạy cảm hoặc lịch sử hội thoại đầy đủ vào log nếu không cần thiết. Cần phân quyền truy cập trace và áp dụng retention policy.

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Biến thể lặp lại | Prompt chưa yêu cầu đa dạng hoặc số lượng quá lớn | Giới hạn số lượng, dedupe truy vấn |
| Biến thể đổi ý định | Model tự thêm điều kiện | Siết prompt, giữ truy vấn gốc, kiểm tra semantic drift |
| Nhiều kết quả nhưng recall không tăng | Các biến thể quá giống nhau | Đánh giá query coverage và thay chiến lược |
| Context chứa nhiều bản sao | Chưa join/dedupe theo Document ID | Dùng DocumentJoiner và ID ổn định |
| Latency tăng đột biến | Retrieval chạy đồng thời không giới hạn | Giới hạn TaskExecutor/concurrency |
| Chi phí embedding tăng | Mỗi biến thể tạo thêm query embedding | Giảm số truy vấn, tận dụng batching/cache |
| Truy vấn ngoài quyền xuất hiện | Filter không được áp dụng cho mọi retrieval | Đặt retrieval scope ở phía server cho từng query |
| Model expansion lỗi | Timeout, rate limit hoặc đầu ra không hợp lệ | Có fallback về truy vấn gốc và ghi nhận lỗi |

Fallback về truy vấn gốc giúp ứng dụng tiếp tục phục vụ khi expansion thất bại. Cần ghi rõ lần chạy đã dùng fallback để không tính nhầm kết quả đó là một lần expansion thành công.

## 15. Bài thực hành: mở rộng câu hỏi về chính sách giao hàng

Dùng corpus giả lập có các tài liệu về giao hàng tiêu chuẩn, giao hàng nhanh và theo dõi đơn hàng.

1. Tạo baseline với câu hỏi “Bao lâu thì tôi nhận được hàng?” và chỉ dùng truy vấn gốc.
2. Ghi lại top-k, docId, chunkId, score và nội dung bằng chứng.
3. Cấu hình MultiQueryExpander với ba biến thể và giữ truy vấn gốc.
4. Ghi danh sách Query thực tế mà expander trả về.
5. Chạy retrieval cho từng Query và lưu kết quả riêng.
6. Hợp nhất bằng DocumentJoiner, kiểm tra các Document trùng.
7. So sánh tập kết quả trước và sau expansion; xác định tài liệu mới được tìm thấy.
8. Kiểm tra các biến thể có giữ nguyên câu hỏi về thời gian giao hàng không.
9. Tạo context từ tập Document đã hợp nhất và yêu cầu ChatModel trả lời có bằng chứng.
10. Chạy thêm câu hỏi có mã đơn hàng để xác định khi nào cần keyword search.
11. Chạy câu hỏi phụ thuộc lịch sử để phân biệt nhu cầu rewrite với expansion.
12. So sánh Recall@k, Precision@k, citation accuracy, latency và cost/query.

Bài thực hành đạt khi người học giải thích được biến thể nào giúp tìm thêm bằng chứng, biến thể nào trùng hoặc lệch ý, vì sao cần giữ truy vấn gốc và khi nào expansion không mang lại lợi ích.

## 16. Checklist trước khi đưa QueryExpander vào ứng dụng

- [ ] Đã có baseline retrieval bằng truy vấn gốc.
- [ ] Có bằng chứng cho thấy khác biệt từ vựng hoặc góc nhìn đang làm bỏ sót tài liệu.
- [ ] Đã phân biệt nhu cầu expansion với rewrite và decomposition.
- [ ] QueryExpander trả về danh sách Query có mục tiêu rõ.
- [ ] MultiQueryExpander được cấu hình số lượng biến thể phù hợp.
- [ ] Truy vấn gốc được giữ lại trừ khi có lý do rõ để bỏ.
- [ ] Prompt yêu cầu giữ ý định, thuật ngữ, mã và điều kiện.
- [ ] Biến thể được kiểm tra semantic drift và trùng lặp.
- [ ] Mọi truy vấn áp dụng cùng retrieval scope và quyền truy cập phía máy chủ.
- [ ] DocumentJoiner xử lý trùng lặp và giữ provenance.
- [ ] Raw score và thứ hạng theo từng truy vấn được ghi riêng.
- [ ] Có giới hạn concurrency, timeout và fallback về truy vấn gốc.
- [ ] Đã đo Recall@k, Precision@k, citation, latency và chi phí.
- [ ] Chỉ bật expansion cho nhóm truy vấn có lợi ích đo được.

QueryExpander mở rộng cơ hội tìm thấy bằng chứng bằng cách tạo thêm cách diễn đạt cho câu hỏi. Trong Spring AI, MultiQueryExpander kết hợp với RetrievalAugmentationAdvisor giúp tổ chức việc mở rộng, truy xuất nhiều lần và hợp nhất Document thành một pipeline rõ ràng. Khi giữ được ý định gốc, kiểm soát số lượng biến thể, áp dụng quyền cho mọi truy vấn và đánh giá bằng bộ câu hỏi có nhãn, SPRING_AI_RAG có thể cải thiện độ bao phủ retrieval mà vẫn kiểm soát được độ nhiễu, latency và chi phí.

## 17. Tài liệu tham khảo

- Spring AI Reference — Retrieval Augmented Generation: https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI API — QueryExpander: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/expansion/QueryExpander.html
- Spring AI API — MultiQueryExpander: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.html

