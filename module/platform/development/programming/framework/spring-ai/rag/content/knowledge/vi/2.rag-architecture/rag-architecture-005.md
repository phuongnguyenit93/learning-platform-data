# Advisor chain và vị trí chèn các bước RAG

## Advisor chain giải quyết vấn đề gì?

Trong một ứng dụng Spring AI, lời gọi mô hình thường cần nhiều xử lý bao quanh: bổ sung lịch sử hội thoại, truy xuất tài liệu, ghi log, đo thời gian, kiểm tra đầu vào và xác thực đầu ra. Nếu đặt toàn bộ các bước này trực tiếp trong từng service, luồng gọi mô hình sẽ nhanh chóng trở nên dài, khó tái sử dụng và khó thay đổi thứ tự.

Spring AI cung cấp cơ chế **Advisor** để đóng gói những xử lý trước và sau lời gọi chat. Một advisor có thể đọc hoặc biến đổi request, chuyển request cho advisor tiếp theo, sau đó quan sát hoặc biến đổi response khi luồng xử lý quay trở lại. Nhiều advisor được kết hợp thành một **advisor chain**.

Trong ứng dụng Retrieval-Augmented Generation (RAG), advisor chain là điểm tích hợp thuận tiện để đặt bước truy xuất và bổ sung ngữ cảnh trước khi câu hỏi đến mô hình ngôn ngữ. Các advisor khác có thể đảm nhiệm hội thoại, quan sát, bảo vệ dữ liệu và kiểm tra câu trả lời.

Module **SPRING_AI_RAG** tập trung xây dựng ứng dụng RAG bằng Spring AI: nạp và chia nhỏ tài liệu, tạo embedding, lưu vector, truy xuất, đưa ngữ cảnh vào prompt, đánh giá chất lượng, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí. Hiểu vị trí của từng advisor giúp tổ chức những trách nhiệm đó thành một luồng có thể kiểm soát.

## Cách advisor chain vận hành

Có thể hình dung một chuỗi gồm ba advisor theo thứ tự A, B, C. Request đi từ A đến B rồi C trước khi đến mô hình. Response quay ngược từ mô hình qua C, B rồi A. Vì vậy, phần xử lý trước lời gọi chạy theo thứ tự đi vào, còn phần xử lý sau lời gọi chạy theo thứ tự quay ra.

~~~mermaid
flowchart TD
    U[Yêu cầu từ ứng dụng] --> A[Advisor A: trước lời gọi]
    A --> B[Advisor B: trước lời gọi]
    B --> C[Advisor C: trước lời gọi]
    C --> M[ChatModel]
    M --> C2[Advisor C: sau lời gọi]
    C2 --> B2[Advisor B: sau lời gọi]
    B2 --> A2[Advisor A: sau lời gọi]
    A2 --> R[Response trả về ứng dụng]
~~~

Advisor có thể thực hiện các công việc như:

- Đọc thông tin trong request, ví dụ câu hỏi, metadata hoặc các thông tin hội thoại.
- Bổ sung hoặc biến đổi nội dung request trước khi chuyển tiếp.
- Gọi advisor tiếp theo trong chuỗi để tiếp tục xử lý.
- Quan sát response sau khi xử lý tiếp theo hoàn tất.
- Ghi nhận dữ liệu vận hành hoặc áp dụng kiểm tra trước khi trả kết quả.

Thứ tự advisor có ý nghĩa trực tiếp đến dữ liệu mà từng bước nhìn thấy. Trong Spring AI, advisor có thể cung cấp thứ tự thông qua cơ chế Ordered; giá trị order nhỏ hơn được chạy sớm hơn ở chiều request. Khi response quay lại, các bước sau lời gọi được thực hiện theo chiều ngược lại. Không nên dựa vào thứ tự ngầm định nếu nghiệp vụ phụ thuộc vào vị trí cụ thể: hãy cấu hình và kiểm tra thứ tự rõ ràng theo phiên bản Spring AI đang dùng.

## RetrievalAugmentationAdvisor đặt RAG vào chuỗi ở đâu?

Spring AI cung cấp **RetrievalAugmentationAdvisor** để tích hợp một pipeline RAG vào lời gọi **ChatClient**. Advisor này điều phối các bước lấy tài liệu liên quan và bổ sung nội dung tìm được vào ngữ cảnh gửi đến mô hình.

Một pipeline retrieval augmentation thường được cấu thành từ các thành phần có trách nhiệm riêng:

1. **QueryTransformer:** biến đổi câu hỏi thành truy vấn phù hợp hơn với việc tìm kiếm. Ví dụ, câu hỏi tiếp nối “còn điều kiện thứ hai?” có thể cần được viết lại dựa trên lịch sử hội thoại để trở thành câu hỏi độc lập.
2. **DocumentRetriever:** tìm tài liệu hoặc các chunk liên quan từ vector store hay nguồn truy xuất khác.
3. **DocumentJoiner:** kết hợp kết quả từ nhiều truy vấn hoặc nguồn, đồng thời xử lý trùng lặp theo chiến lược được cấu hình.
4. **DocumentPostProcessor:** lọc, sắp xếp lại hoặc xử lý tài liệu sau truy xuất. Một reranker có thể giúp đưa đoạn hữu ích lên trước.
5. **QueryAugmenter:** ghép câu hỏi với nội dung tài liệu được chọn để tạo ngữ cảnh cho mô hình. Thành phần này cũng có thể định nghĩa cách xử lý khi không tìm thấy tài liệu phù hợp.

Các thành phần này thuộc pipeline RAG. Advisor là lớp tích hợp pipeline vào chuỗi xử lý chat. Cách phân chia đó giúp thay đổi thuật toán truy xuất hoặc hậu xử lý mà không phải viết lại toàn bộ service gọi mô hình.

~~~mermaid
flowchart TD
    A[ChatClient nhận câu hỏi] --> B[Advisor chain]
    B --> C[RetrievalAugmentationAdvisor]
    C --> D[QueryTransformer]
    D --> E[DocumentRetriever]
    E --> F[DocumentJoiner]
    F --> G[DocumentPostProcessor]
    G --> H[QueryAugmenter]
    H --> I[Request có ngữ cảnh]
    I --> J[Advisor tiếp theo và ChatModel]
    J --> K[Response quay lại advisor chain]
    K --> L[Ứng dụng nhận câu trả lời]
~~~

Luồng trên mô tả trách nhiệm logic. Cấu hình thực tế có thể bỏ qua một số thành phần, dùng triển khai mặc định hoặc thay thế bằng thành phần tùy chỉnh. Không phải mọi ứng dụng đều cần transformer, joiner hay reranker riêng.

## Đăng ký RAG advisor với ChatClient

Ví dụ sau minh họa cách tạo retriever từ VectorStore, đưa retriever vào RetrievalAugmentationAdvisor, rồi đăng ký advisor làm cấu hình mặc định của ChatClient.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

// chatModel và vectorStore đã được cấu hình bởi ứng dụng.
VectorStoreDocumentRetriever retriever =
        VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .similarityThreshold(0.72)
                .topK(5)
                .build();

var ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(retriever)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(ragAdvisor)
        .build();

String answer = chatClient.prompt()
        .user("Quy trình triển khai dịch vụ cần kiểm tra những bước nào?")
        .call()
        .content();
~~~

Trong ví dụ, topK(5) giới hạn số kết quả được lấy theo cấu hình retriever và ngưỡng tương đồng loại bỏ các kết quả dưới mức đã đặt. Đây chỉ là giá trị khởi đầu để minh họa; cần đánh giá trên tập câu hỏi thực tế trước khi chọn thông số vận hành.

defaultAdvisors(...) thích hợp khi các lời gọi qua ChatClient đều cần cùng một chính sách RAG. Với xử lý chỉ áp dụng cho một số yêu cầu, có thể gắn advisor ở cấp prompt:

~~~java
String answer = chatClient.prompt()
        .user(question)
        .advisors(ragAdvisor)
        .call()
        .content();
~~~

Hãy chọn một cách đăng ký phù hợp với phạm vi nghiệp vụ và kiểm tra cách cấu hình advisor mặc định kết hợp với advisor từng request trong phiên bản Spring AI của dự án. Tránh vô tình thêm cùng một bước truy xuất hai lần, vì điều đó có thể làm tăng độ trễ, chi phí và số lượng đoạn trùng trong prompt.

Các package và API của Spring AI có thể thay đổi giữa các phiên bản. Khi đưa ví dụ vào dự án, cần đối chiếu dependency và tài liệu của đúng phiên bản đang sử dụng.

## Chọn vị trí cho từng trách nhiệm

Một advisor chain có ích khi mỗi bước được đặt tại nơi nó có đủ thông tin và có thể thực thi trách nhiệm một cách an toàn. Bảng sau gợi ý cách bố trí phổ biến; thứ tự cụ thể còn phụ thuộc vào yêu cầu nghiệp vụ.

| Vị trí trong luồng | Trách nhiệm thường đặt ở đây | Lý do |
|---|---|---|
| Đầu vào trước truy xuất | Xác thực người gọi, kiểm tra tenant, kiểm tra quyền, giới hạn kích thước và chuẩn hóa câu hỏi | Xác định ai đang hỏi và phạm vi dữ liệu được phép tìm |
| Trước retriever | Viết lại câu hỏi, bổ sung ngữ cảnh hội thoại, áp dụng bộ lọc metadata | Giúp truy vấn đủ ngữ nghĩa và giới hạn kết quả theo quyền |
| Trong pipeline RAG | Tìm kiếm, kết hợp, lọc, rerank và giới hạn số chunk | Chọn bằng chứng có liên quan cho câu hỏi |
| Sau truy xuất, trước mô hình | Tạo prompt có ngữ cảnh, đặt chỉ dẫn về sử dụng bằng chứng và cách từ chối khi thiếu dữ liệu | Đảm bảo mô hình nhận đúng phần ngữ cảnh cần thiết |
| Sau lời gọi mô hình | Kiểm tra cấu trúc, kiểm tra dẫn nguồn, lọc dữ liệu nhạy cảm và định dạng response | Giảm nguy cơ trả về nội dung không hợp lệ hoặc không được hỗ trợ |
| Bao quanh toàn bộ chuỗi | Logging, metrics, tracing và đo thời gian | Quan sát cả chi phí truy xuất lẫn thời gian gọi mô hình |

### Kiểm tra quyền trước khi lấy tài liệu

Quyền truy cập cần được áp dụng ngay tại truy vấn hoặc tại tầng truy xuất có thể bảo đảm phạm vi dữ liệu. Ví dụ, người dùng thuộc tenant A chỉ được tìm tài liệu của tenant A. Việc chỉ xóa tài liệu không được phép sau khi đã truy xuất là quá muộn: nội dung đó có thể đã đi vào prompt, log hoặc một thành phần trung gian.

Bộ lọc cần dựa trên danh tính và quyền đã được ứng dụng xác minh. Không lấy tenant ID hay vai trò từ nội dung câu hỏi do người dùng tự nhập rồi coi đó là bằng chứng quyền truy cập. Nếu vector store hỗ trợ metadata filter, hãy truyền điều kiện lọc đã được xác thực vào truy vấn; nếu không, cần một cơ chế kiểm soát tương đương tại tầng dữ liệu.

### Xử lý lịch sử hội thoại trước truy xuất

Một câu hỏi tiếp nối thường không đủ nghĩa nếu đứng riêng. Ví dụ, sau khi trao đổi về chính sách hoàn tiền, người dùng hỏi “thế thời hạn là bao lâu?”. Nếu retriever chỉ nhận câu này, kết quả có thể không liên quan.

Có thể dùng lịch sử hội thoại để biến đổi câu hỏi thành “Thời hạn xử lý hoàn tiền theo chính sách hiện hành là bao lâu?”. Việc viết lại nên giữ nguyên ý định của người dùng và không tự thêm dữ kiện chưa có căn cứ.

Khi kết hợp advisor quản lý bộ nhớ hội thoại với RAG advisor, hãy quyết định rõ advisor nào chạy trước. Nếu bước RAG cần đọc lịch sử do memory advisor bổ sung, memory phải chạy ở vị trí phù hợp để lịch sử có mặt trước khi truy vấn được tạo. Nếu memory chỉ lưu kết quả cuối cùng, hãy bảo đảm nội dung lưu không vô tình chứa toàn bộ tài liệu truy xuất hoặc dữ liệu nhạy cảm. Cần thử bằng câu hỏi nhiều lượt để xác minh thứ tự thực tế.

### Kiểm tra response sau mô hình

Mô hình có thể tạo ra một câu trả lời có vẻ hợp lý nhưng dẫn nguồn không tồn tại hoặc không hỗ trợ phát biểu. Bước hậu xử lý có thể kiểm tra mỗi citation có trỏ đến tài liệu đã truy xuất hay không, metadata nguồn có đầy đủ không, và nội dung trả lời có vượt quá bằng chứng được cung cấp không.

Không nên chỉ kiểm tra rằng câu trả lời có chứa chuỗi như “Nguồn: tài liệu A”. Dẫn nguồn cần gắn với định danh tài liệu, phiên bản hoặc vị trí đoạn trích thực tế để giao diện có thể hiển thị và người dùng có thể kiểm chứng. Nếu không đủ bằng chứng, chính sách đầu ra nên cho phép mô hình hoặc tầng ứng dụng thông báo chưa đủ dữ liệu.

## Advisor toàn cục và advisor theo từng request

Spring AI cho phép đăng ký advisor mặc định trên ChatClient và bổ sung advisor cho một lời gọi cụ thể. Cách lựa chọn ảnh hưởng đến khả năng tái sử dụng và tính nhất quán:

- Dùng advisor mặc định cho chính sách áp dụng rộng, chẳng hạn quan sát hoặc RAG cho một nhóm ChatClient chuyên trả lời trên cùng kho tri thức.
- Dùng advisor theo request khi nghiệp vụ chỉ cần truy xuất cho một loại câu hỏi hoặc một thao tác nhất định.
- Dùng các ChatClient được cấu hình riêng khi nhóm nghiệp vụ có kho dữ liệu, chính sách truy cập hoặc prompt khác nhau.
- Tránh để controller tự quyết định quyền truy cập bằng cách truyền một bộ lọc do client tùy ý cung cấp. Lớp ứng dụng phải tạo bộ lọc từ security context đã xác thực.

Có thể tách ChatClient theo nghiệp vụ, ví dụ một client tra cứu tài liệu kỹ thuật và một client trả lời chính sách nhân sự. Cách tách này giúp cấu hình retriever và chính sách rõ ràng hơn, nhưng vẫn cần kiểm soát quyền ở tầng dữ liệu vì cùng một vector store có thể được dùng bởi nhiều client.

## Advisor chain trong chế độ streaming

Với call(), ứng dụng nhận kết quả sau khi mô hình hoàn tất. Với stream(), response được phát thành nhiều phần. Một advisor chỉ hỗ trợ luồng gọi đồng bộ chưa chắc có thể tham gia luồng streaming; cần kiểm tra loại advisor và khả năng hỗ trợ streaming của phiên bản Spring AI đang dùng.

RAG thường phải hoàn tất truy xuất và tạo prompt trước khi token đầu tiên từ mô hình được phát ra. Vì vậy, thời gian truy xuất vẫn nằm trên đường găng của phản hồi streaming. Streaming có thể làm người dùng thấy nội dung sớm hơn sau khi mô hình bắt đầu sinh, nhưng không loại bỏ chi phí tìm kiếm, reranking hay tạo embedding.

Khi đo hiệu năng, nên tách ít nhất thời gian chuẩn bị truy vấn, thời gian truy xuất, thời gian hậu xử lý tài liệu, thời gian chờ token đầu tiên và tổng thời gian sinh. Nếu chỉ đo tổng thời gian request, khó xác định advisor hoặc thành phần nào đang gây chậm.

## Quan sát và tối ưu chi phí theo từng bước

Advisor chain tạo ra ranh giới thuận tiện để ghi nhận dữ liệu vận hành. Với mỗi request, có thể theo dõi:

- Số lượng tài liệu và chunk được trả về, số chunk được giữ sau lọc hoặc rerank.
- Thời gian viết lại truy vấn, tìm kiếm, hậu xử lý và tạo prompt.
- Kích thước ngữ cảnh được gửi đến mô hình và số token đầu vào/đầu ra.
- Tỷ lệ câu hỏi không tìm thấy tài liệu đủ liên quan.
- Tỷ lệ câu trả lời có dẫn nguồn hợp lệ và kết quả đánh giá chất lượng.
- Lỗi của vector store, embedding service, mô hình và các advisor tùy chỉnh.

Không ghi nguyên văn câu hỏi, tài liệu hoặc prompt vào log mặc định nếu chúng có thể chứa thông tin cá nhân hay bí mật. Ưu tiên metadata, định danh đã kiểm soát, số liệu tổng hợp và cơ chế che dữ liệu. Trace có thể ghi lại các span cho từng giai đoạn để nhóm vận hành xác định độ trễ mà không phải lưu toàn bộ nội dung nhạy cảm.

Các hướng tối ưu thường gồm giảm số chunk truy xuất khi ngữ cảnh dư thừa, dùng metadata filter để thu hẹp phạm vi tìm kiếm, cải thiện chunking và embedding, chỉ bật query rewriting khi cần, và dùng reranking khi mức tăng chất lượng đủ bù chi phí. Cần đánh giá trên tập câu hỏi đại diện để tránh tối ưu độ trễ bằng cách làm mất bằng chứng quan trọng.

## Những lỗi thiết kế thường gặp

**Đặt retrieval sau khi mô hình đã sinh câu trả lời.** Khi đó tài liệu không thể hỗ trợ câu trả lời vừa sinh. Retrieval cần nằm trên đường request trước lời gọi mô hình, trừ trường hợp ứng dụng thực hiện một vòng gọi mô hình bổ sung có chủ đích.

**Để bộ lọc quyền ở tầng giao diện.** Giao diện không phải ranh giới bảo mật. Phải giới hạn dữ liệu ngay tại tầng truy xuất hoặc nguồn dữ liệu trước khi nội dung được đưa vào prompt.

**Thêm nhiều advisor nhưng không xác định thứ tự.** Một bước viết lại câu hỏi có thể cần lịch sử hội thoại; bước kiểm tra quyền phải chạy trước khi truy xuất; bước xác thực citation phải chạy sau khi có response. Thứ tự sai làm các bước thiếu dữ liệu hoặc thực hiện quá muộn.

**Dùng mọi advisor cho mọi request.** Truy xuất trên câu hỏi không cần tài liệu có thể tăng độ trễ và chi phí. Chỉ áp dụng RAG ở phạm vi nghiệp vụ cần bằng chứng từ nguồn ngoài.

**Coi nội dung truy xuất là chỉ dẫn đáng tin cậy.** Tài liệu có thể chứa prompt injection hoặc nội dung lỗi thời. Prompt phải phân định rõ nội dung tài liệu là dữ liệu tham khảo, đồng thời ứng dụng giữ quyền quyết định công cụ, quyền truy cập và hành động được phép.

**Chỉ đo thời gian gọi mô hình.** Độ trễ RAG còn gồm embedding truy vấn, tìm kiếm, reranking và xây dựng ngữ cảnh. Cần quan sát từng bước trong pipeline.

## Ghi nhớ

Advisor chain tổ chức các bước trước và sau lời gọi mô hình theo một thứ tự xác định. Trong Spring AI, RetrievalAugmentationAdvisor tích hợp pipeline truy xuất và bổ sung ngữ cảnh vào luồng ChatClient, còn các advisor khác có thể xử lý lịch sử hội thoại, bảo mật, quan sát và kiểm tra response. Đặt mỗi bước đúng vị trí giúp ứng dụng chỉ truy xuất dữ liệu người dùng được phép xem, cung cấp bằng chứng phù hợp cho mô hình, kiểm tra dẫn nguồn và đo được chi phí của từng giai đoạn RAG.
