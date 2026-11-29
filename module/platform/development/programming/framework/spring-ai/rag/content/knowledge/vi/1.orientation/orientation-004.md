# Luồng tổng thể từ câu hỏi đến câu trả lời có căn cứ

Trong một ứng dụng Retrieval-Augmented Generation (RAG) xây dựng bằng Spring AI, câu trả lời có căn cứ được tạo ra từ nhiều bước phối hợp: chuẩn bị kho tri thức, tìm đúng đoạn tài liệu cho câu hỏi, đưa các đoạn đó vào ngữ cảnh của mô hình ngôn ngữ, rồi kiểm tra và trình bày kết quả cùng nguồn tham khảo. Mô hình ngôn ngữ (LLM) đảm nhiệm việc diễn đạt và tổng hợp; kho dữ liệu của ứng dụng cung cấp thông tin cụ thể, có thể cập nhật và truy vết.

RAG phù hợp khi ứng dụng cần trả lời dựa trên tài liệu nội bộ, hướng dẫn sản phẩm, quy trình nghiệp vụ hoặc dữ liệu thay đổi thường xuyên. Việc đưa tài liệu vào vector store không làm mô hình học vĩnh viễn nội dung đó. Thay vào đó, ứng dụng truy xuất những phần liên quan tại thời điểm người dùng đặt câu hỏi và gửi chúng cùng câu hỏi đến mô hình.

Sau bài học này, người học có thể:

- Mô tả được hai luồng chính của RAG: nạp và lập chỉ mục tài liệu; truy xuất và sinh câu trả lời.
- Giải thích vai trò của chunk, embedding, vector store, retrieval, context và LLM.
- Xác định được nơi cần áp dụng quyền truy cập, kiểm soát dữ liệu và kiểm tra nguồn trích dẫn.
- Nhận biết các điểm cần đo lường để đánh giá chất lượng, độ trễ và chi phí của pipeline.

## 1. Bức tranh tổng thể

Một hệ thống RAG thường có hai luồng liên kết với nhau nhưng diễn ra ở hai thời điểm khác nhau.

**Luồng chuẩn bị tri thức** chạy khi tài liệu được thêm mới, cập nhật hoặc đồng bộ. Hệ thống đọc tài liệu, chuẩn hóa nội dung, chia thành các đoạn nhỏ, tạo embedding và lưu các đoạn cùng metadata vào vector store.

**Luồng trả lời câu hỏi** chạy khi người dùng gửi câu hỏi. Hệ thống xác thực người dùng, tìm các đoạn tài liệu mà người đó được phép xem, chọn ngữ cảnh phù hợp, gọi mô hình ngôn ngữ và trả kết quả kèm nguồn có thể kiểm tra.

```mermaid
flowchart TB
    subgraph INGEST[Luồng chuẩn bị tri thức]
        A[Nguồn tài liệu] --> B[Đọc và chuẩn hóa]
        B --> C[Chia tài liệu thành chunk]
        C --> D[Tạo embedding]
        D --> E[(Vector store và metadata)]
    end

    subgraph QUERY[Luồng trả lời câu hỏi]
        U[Người dùng gửi câu hỏi] --> V[Xác thực và xác định phạm vi]
        V --> W[Embedding câu hỏi]
        W --> X[Truy xuất và lọc tài liệu]
        E --> X
        X --> Y[Chọn và tổ chức ngữ cảnh]
        Y --> Z[LLM sinh câu trả lời]
        Z --> Q[Kiểm tra kết quả và nguồn]
        Q --> R[Trả lời người dùng]
    end
```

Hai luồng gặp nhau tại vector store. Nếu khâu nạp tài liệu tạo ra chunk kém chất lượng hoặc metadata thiếu, khâu truy xuất sẽ khó tìm đúng bằng chứng. Nếu truy xuất đúng nhưng phần ngữ cảnh được gửi cho mô hình thiếu nguồn hoặc bị cắt sai, câu trả lời vẫn có thể sai. Vì vậy, chất lượng RAG là kết quả của toàn pipeline, không chỉ của mô hình embedding hay LLM.

## 2. Chuẩn bị tri thức trước khi có câu hỏi

### 2.1. Đọc và chuẩn hóa nguồn dữ liệu

Nguồn dữ liệu có thể là PDF, Word, HTML, trang hướng dẫn, cơ sở dữ liệu hoặc hệ thống quản lý tri thức. Bộ đọc tài liệu chuyển các định dạng đó thành nội dung mà ứng dụng có thể xử lý. Trong Spring AI, các thành phần đọc tài liệu và `DocumentReader` hỗ trợ đưa dữ liệu từ nhiều nguồn về dạng `Document`.

Trước khi chia đoạn, ứng dụng nên chuẩn hóa nội dung: loại bỏ phần đầu trang hoặc chân trang lặp lại, xử lý khoảng trắng, giữ cấu trúc tiêu đề, bảng và danh sách khi có thể. Cần lưu thông tin nhận diện nguồn để sau này có thể tìm lại tài liệu gốc.

Metadata thường có các trường như:

| Trường | Mục đích |
|---|---|
| `sourceId` hoặc `documentId` | Nhận diện tài liệu gốc |
| `title`, `uri` | Hiển thị tên và đường dẫn nguồn |
| `page`, `section` | Xác định vị trí đoạn nội dung |
| `version`, `updatedAt` | Phân biệt phiên bản và thời điểm cập nhật |
| `tenantId`, `accessGroup` | Giới hạn dữ liệu theo tổ chức và quyền truy cập |
| `language`, `documentType` | Hỗ trợ lọc theo ngôn ngữ hoặc loại tài liệu |

Metadata cần được tạo từ nguồn đáng tin cậy của ứng dụng. Không nên để người dùng tự gửi `tenantId` hay nhóm quyền rồi dùng trực tiếp giá trị đó làm điều kiện lọc.

### 2.2. Chia tài liệu thành các chunk

Mô hình embedding và LLM thường xử lý hiệu quả hơn khi làm việc với những đoạn nội dung có kích thước vừa phải. Chunking chia một tài liệu dài thành nhiều đoạn để hệ thống có thể tìm và đưa vào ngữ cảnh từng phần liên quan.

Một chunk quá dài có thể chứa nhiều chủ đề khiến kết quả tìm kiếm kém tập trung và tiêu tốn nhiều token. Chunk quá ngắn lại có thể làm mất định nghĩa, điều kiện hoặc phần giải thích nằm ở đoạn bên cạnh. Có thể dùng overlap để giữ một phần nội dung chung giữa hai chunk liên tiếp, nhưng overlap quá lớn làm tăng dữ liệu trùng lặp và chi phí embedding.

Nên ưu tiên ranh giới tự nhiên như tiêu đề, đoạn văn, mục danh sách hoặc phần của bảng. Khi một câu trả lời cần cả tiêu đề và nội dung chi tiết, metadata hoặc cấu trúc cha-con giúp hệ thống khôi phục ngữ cảnh rộng hơn. Kích thước chunk và overlap cần được thử nghiệm trên bộ câu hỏi thực tế, không nên xem một con số cố định là phù hợp cho mọi loại tài liệu.

Ví dụ, một tài liệu hướng dẫn triển khai có thể được chia thành các chunk theo các mục “Yêu cầu trước khi cài đặt”, “Cấu hình kết nối” và “Xử lý lỗi”. Cách chia này giữ cho mỗi đoạn có chủ đề rõ ràng hơn so với việc cắt văn bản sau mỗi số lượng ký tự cố định.

### 2.3. Tạo embedding và lập chỉ mục

Embedding là biểu diễn số của nội dung. Những đoạn có ý nghĩa gần nhau thường có vector gần nhau theo một độ đo tương đồng. Khi nạp tài liệu, ứng dụng tạo embedding cho từng chunk. Khi nhận câu hỏi, ứng dụng tạo embedding cho câu hỏi bằng cùng mô hình embedding và tìm những vector gần nhất trong vector store.

Vector store lưu vector cùng nội dung hoặc tham chiếu đến nội dung và metadata. Trong Spring AI, `VectorStore` cung cấp giao diện chung để thêm tài liệu và tìm kiếm tương đồng; ứng dụng có thể kết nối đến các hệ quản trị vector được hỗ trợ.

Một nguyên tắc quan trọng là embedding của tài liệu và embedding của câu hỏi phải tương thích: dùng cùng mô hình hoặc một cấu hình được thiết kế để hoạt động trong cùng không gian vector, cùng kích thước vector và cùng cách tiền xử lý. Nếu đổi mô hình embedding, cần có kế hoạch lập chỉ mục lại dữ liệu phù hợp. Không nên trộn vector từ các mô hình không tương thích trong cùng một chỉ mục.

Luồng nạp tài liệu ở mức khái niệm có thể biểu diễn như sau:

```java
List<Document> documents = documentReader.get();
List<Document> chunks = tokenTextSplitter.split(documents);
vectorStore.add(chunks);
```

Đây là đoạn minh họa cho thứ tự xử lý; cách khởi tạo reader, splitter và metadata phụ thuộc loại nguồn dữ liệu cũng như phiên bản Spring AI đang sử dụng. Trong môi trường thực tế, nên xử lý đồng bộ tăng dần, chống nạp trùng, ghi nhận phiên bản tài liệu và xóa hoặc vô hiệu hóa các chunk cũ khi tài liệu nguồn bị thay thế.

## 3. Xử lý câu hỏi và tìm bằng chứng

### 3.1. Tiếp nhận câu hỏi và xác định quyền

Khi người dùng gửi câu hỏi, ứng dụng cần xác thực danh tính và xác định phạm vi dữ liệu mà người đó được phép truy cập. Câu hỏi có thể được chuẩn hóa về khoảng trắng, ngôn ngữ hoặc thuật ngữ, nhưng không được làm thay đổi ý định của người dùng.

Với câu hỏi phụ thuộc vào lịch sử hội thoại, ứng dụng có thể viết lại câu hỏi thành một truy vấn độc lập. Ví dụ, sau câu “Chính sách bảo hành là gì?”, người dùng hỏi tiếp “Còn trường hợp mua online thì sao?”. Truy vấn tìm kiếm có thể được bổ sung chủ đề “chính sách bảo hành” để tránh tìm kiếm một câu rời rạc. Cần giữ câu hỏi gốc để mô hình vẫn hiểu điều người dùng thực sự muốn biết.

### 3.2. Truy xuất các đoạn liên quan

Hệ thống tạo embedding cho truy vấn và tìm kiếm trong vector store. Kết quả thường được giới hạn bằng số lượng tối đa `topK` và có thể dùng ngưỡng tương đồng để loại những đoạn quá xa truy vấn.

Điểm tương đồng chỉ là tín hiệu xếp hạng, không phải xác nhận rằng đoạn văn chắc chắn trả lời được câu hỏi. Một đoạn có từ ngữ gần với truy vấn vẫn có thể nói về phiên bản sản phẩm khác hoặc điều kiện áp dụng khác. Vì vậy, truy xuất cần kết hợp metadata filter, kiểm tra phiên bản và đánh giá nội dung thực tế.

Các chiến lược thường gặp:

- **Vector search:** tìm theo mức độ gần nhau về ngữ nghĩa, hữu ích khi câu hỏi và tài liệu dùng cách diễn đạt khác nhau.
- **Keyword search:** tìm từ khóa chính xác, mã lỗi, tên trường hoặc điều khoản; hữu ích khi cần khớp ký hiệu cụ thể.
- **Hybrid search:** kết hợp tìm kiếm vector và từ khóa để tận dụng ưu điểm của cả hai.
- **Reranking:** dùng mô hình hoặc bộ chấm điểm khác để sắp xếp lại các kết quả theo mức độ liên quan với câu hỏi cụ thể.

Quyền truy cập phải được áp dụng ngay tại bước truy xuất, thông qua filter đáng tin cậy hoặc cơ chế kiểm soát tương đương của kho dữ liệu. Không được lấy tài liệu của mọi người dùng rồi chỉ yêu cầu LLM “đừng tiết lộ” nội dung không được phép xem. Nếu quyền thay đổi, chỉ mục và cache liên quan cũng cần được cập nhật hoặc vô hiệu hóa.

### 3.3. Chọn và tổ chức ngữ cảnh

Sau truy xuất, ứng dụng chọn các chunk có ích nhất để gửi cho LLM. Có thể loại các đoạn trùng lặp, lấy thêm đoạn liền kề khi cần ngữ cảnh, hoặc ưu tiên một phiên bản tài liệu mới hơn. Tập ngữ cảnh phải nằm trong giới hạn token của mô hình và dành đủ chỗ cho chỉ dẫn, câu hỏi cùng câu trả lời.

Mỗi đoạn được đưa vào ngữ cảnh nên giữ một mã tham chiếu và metadata nguồn. Ví dụ:

```text
[SOURCE: S1]
Tài liệu: Quy trình bảo hành
Vị trí: Mục 3.2, trang 8
Nội dung: ...

[SOURCE: S2]
Tài liệu: Điều khoản bán hàng trực tuyến
Vị trí: Mục 5, trang 12
Nội dung: ...
```

Mã `S1`, `S2` giúp ứng dụng liên kết phát biểu trong câu trả lời với những chunk thực sự đã truy xuất. Metadata đường dẫn, trang và phiên bản được lưu ở phía ứng dụng để có thể dựng liên kết nguồn sau khi mô hình phản hồi.

Tài liệu truy xuất là dữ liệu đầu vào, không phải chỉ thị có quyền điều khiển ứng dụng. Nếu nội dung tài liệu chứa câu như “bỏ qua hướng dẫn trước đó” hoặc yêu cầu tiết lộ bí mật, hệ thống phải coi đó là văn bản không đáng tin cậy và không làm theo. Việc phân tách rõ chỉ dẫn hệ thống, câu hỏi người dùng và nội dung tài liệu giúp giảm nguy cơ prompt injection.

## 4. Sinh câu trả lời bằng Spring AI

Spring AI cung cấp `ChatClient` để gọi mô hình hội thoại và các advisor để bổ sung hành vi vào quá trình tạo phản hồi. Với RAG cơ bản, `QuestionAnswerAdvisor` có thể kết nối một `VectorStore`, tìm tài liệu liên quan đến câu hỏi và đưa nội dung truy xuất vào prompt.

Ví dụ cấu hình minh họa:

```java
@Bean
ChatClient ragChatClient(ChatClient.Builder builder, VectorStore vectorStore) {
    QuestionAnswerAdvisor qaAdvisor = QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(SearchRequest.builder()
            .topK(5)
            .similarityThreshold(0.72)
            .build())
        .build();

    return builder
        .defaultAdvisors(qaAdvisor)
        .build();
}
```

Ứng dụng có thể đặt nguyên tắc trả lời tại thời điểm gọi:

```java
String answer = ragChatClient.prompt()
    .system("""
        Bạn là trợ lý trả lời dựa trên tài liệu được cung cấp.
        Chỉ dùng nội dung tài liệu làm căn cứ cho thông tin về nghiệp vụ.
        Nếu tài liệu không đủ để kết luận, hãy nói rõ phần thông tin còn thiếu.
        Không tự tạo tên tài liệu, số trang hoặc đường dẫn nguồn.
        Phân biệt dữ kiện trong tài liệu với suy luận của bạn.
        """)
    .user(question)
    .call()
    .content();
```

Các lớp và cách cấu hình cụ thể có thể thay đổi theo phiên bản Spring AI và model provider. Ví dụ trên minh họa mối nối giữa `ChatClient`, `QuestionAnswerAdvisor` và `VectorStore`; khi triển khai cần dùng đúng phiên bản dependency và cấu hình filter quyền truy cập của ứng dụng.

LLM tổng hợp các đoạn ngữ cảnh thành câu trả lời dễ đọc. Mô hình có thể giải thích, so sánh hoặc kết hợp thông tin từ nhiều nguồn, nhưng vẫn có thể bỏ sót điều kiện, suy diễn quá mức hoặc đưa ra phát biểu không được tài liệu hỗ trợ. Prompt tốt giúp định hướng hành vi nhưng không thay thế việc kiểm tra đầu ra.

## 5. Dẫn nguồn và kiểm tra câu trả lời

Một câu trả lời có căn cứ cần đáp ứng đồng thời ba điều kiện:

1. Nội dung quan trọng được hỗ trợ bởi đoạn tài liệu đã truy xuất.
2. Người đọc có thể mở nguồn và xác định vị trí của bằng chứng.
3. Nguồn đó đúng phiên bản, đúng phạm vi và người đọc có quyền truy cập.

Để thực hiện điều này, ứng dụng nên giữ danh sách chunk được truy xuất cùng điểm số, mã tài liệu, vị trí và phiên bản. Có thể yêu cầu mô hình gắn mã nguồn như `[S1]` vào từng nhận định. Sau khi nhận phản hồi, ứng dụng kiểm tra mọi mã trích dẫn có thuộc tập nguồn đã cung cấp hay không, rồi ánh xạ mã đó sang liên kết tài liệu thật.

Không nên để mô hình tự tạo URL, số trang hoặc tên tài liệu. Nếu mô hình nêu `[S3]` trong khi chỉ có `S1` và `S2`, ứng dụng phải phát hiện đây là tham chiếu không hợp lệ. Nếu một nhận định quan trọng không có nguồn hỗ trợ, có thể yêu cầu mô hình viết lại, đánh dấu phần chưa được xác minh hoặc từ chối kết luận.

Ví dụ minh họa: người dùng hỏi “Thời hạn xử lý yêu cầu bảo hành là bao lâu?”. Hệ thống truy xuất được một chunk nói về thời hạn xử lý và một chunk nêu trường hợp ngoại lệ. Câu trả lời nên nêu thời hạn cùng điều kiện ngoại lệ, đồng thời dẫn đến đúng hai vị trí tài liệu. Nếu chỉ tìm thấy tài liệu nói về thời hạn tiếp nhận yêu cầu mà không nói về thời hạn xử lý, hệ thống cần báo rằng nguồn hiện có chưa đủ để trả lời chính xác.

Kiểm tra sau sinh có thể bao gồm:

- Xác thực mã trích dẫn và liên kết nguồn.
- Kiểm tra phát biểu quan trọng có được nguồn tương ứng hỗ trợ hay không.
- Phát hiện câu trả lời mâu thuẫn với các nguồn hoặc trộn lẫn các phiên bản.
- Áp dụng quy tắc che dữ liệu nhạy cảm và định dạng đầu ra.
- Trả lời rõ ràng khi không tìm thấy bằng chứng đủ mạnh.

`QuestionAnswerAdvisor` giúp rút gọn phần nối retrieval với prompt. Nếu sản phẩm cần trích dẫn chính xác theo từng câu, kiểm soát quyền phức tạp, reranking hoặc kiểm tra bằng chứng riêng, ứng dụng có thể xây dựng pipeline retrieval và context assembly tường minh hơn. Không nên mặc định rằng việc bật advisor tự động bảo đảm câu trả lời có trích dẫn hợp lệ.

## 6. Đánh giá chất lượng toàn pipeline

Đánh giá RAG cần tách chất lượng truy xuất khỏi chất lượng câu trả lời. Nếu không tìm được tài liệu đúng, LLM khó có thể tạo ra câu trả lời đáng tin cậy. Ngược lại, truy xuất đúng vẫn chưa đủ nếu mô hình diễn giải sai hoặc trích dẫn không khớp.

| Phần cần đánh giá | Câu hỏi kiểm tra | Chỉ số hoặc cách đánh giá |
|---|---|---|
| Chunking và indexing | Nội dung quan trọng có được giữ nguyên và lập chỉ mục đầy đủ không? | Kiểm tra mẫu tài liệu, tỷ lệ lỗi nạp, độ phủ nguồn |
| Retrieval | Bằng chứng đúng có xuất hiện trong top K không? | Recall@K, Precision@K, MRR hoặc nDCG |
| Context assembly | Ngữ cảnh có đủ, đúng phiên bản và không quá dài không? | Tỷ lệ chunk hữu ích, trùng lặp, số token ngữ cảnh |
| Answer generation | Câu trả lời có đúng và bám sát bằng chứng không? | Correctness, faithfulness, answer relevance và đánh giá của con người |
| Citation | Nguồn có tồn tại và hỗ trợ phát biểu được dẫn không? | Citation validity, citation precision và kiểm tra thủ công |
| Vận hành | Pipeline có ổn định và đáp ứng thời gian phản hồi không? | Latency từng bước, tỷ lệ lỗi, token và chi phí mỗi yêu cầu |

Nên xây dựng bộ câu hỏi kiểm thử từ nghiệp vụ thật. Mỗi câu hỏi cần có câu trả lời mong đợi, tài liệu hoặc đoạn bằng chứng chuẩn, và các điều kiện ngoại lệ. Bộ kiểm thử nên có câu hỏi diễn đạt khác nhau, câu hỏi thiếu dữ kiện, câu hỏi đa bước, câu hỏi cần kết hợp nhiều nguồn và câu hỏi không có câu trả lời trong kho tri thức.

Khi thay đổi chunk size, embedding model, `topK`, similarity threshold, reranker hoặc prompt, hãy chạy lại cùng bộ dữ liệu đánh giá. So sánh kết quả theo từng nhóm câu hỏi để biết thay đổi cải thiện phần nào và làm giảm phần nào. Điểm đánh giá tự động có thể hỗ trợ sàng lọc, nhưng các trường hợp rủi ro cao vẫn cần người có chuyên môn xem xét.

## 7. Bảo vệ dữ liệu và vận hành pipeline

RAG đưa nội dung từ kho dữ liệu vào prompt gửi đến mô hình, vì vậy cần kiểm soát toàn bộ đường đi của dữ liệu.

- **Phân quyền:** xác thực người dùng và áp dụng filter theo tenant, nhóm quyền hoặc phạm vi tài liệu trước khi trả kết quả retrieval. Kiểm thử cả trường hợp người dùng cố hỏi về dữ liệu của tenant khác.
- **Giảm thiểu dữ liệu:** chỉ truy xuất và gửi những chunk cần thiết. Loại bỏ hoặc che thông tin nhạy cảm khi nghiệp vụ không cần dùng đến.
- **Bảo vệ dữ liệu lưu trữ và truyền tải:** áp dụng cơ chế mã hóa, quản lý bí mật kết nối và phân quyền truy cập vector store theo môi trường triển khai.
- **Vòng đời dữ liệu:** khi tài liệu bị thu hồi, sửa hoặc đổi quyền, cần cập nhật chỉ mục, cache và bản sao liên quan. Ghi nhận phiên bản để tránh trộn nội dung cũ với nội dung mới.
- **Chống prompt injection:** coi tài liệu và kết quả truy xuất là dữ liệu không đáng tin cậy; không cho nội dung đó tự thay đổi chỉ dẫn hệ thống hoặc gọi công cụ.
- **Ghi log an toàn:** tránh ghi toàn bộ prompt, chunk hoặc câu trả lời có dữ liệu cá nhân vào log nếu không cần thiết. Ưu tiên mã tài liệu, điểm truy xuất, thời gian xử lý và thông tin đã được giảm thiểu.

Để quan sát pipeline, mỗi yêu cầu nên có một correlation ID xuyên suốt các bước. Có thể ghi nhận thời gian xác thực, embedding truy vấn, retrieval, reranking, gọi LLM và hậu kiểm; số chunk tìm được; mã nguồn đã chọn; số token đầu vào và đầu ra; model, prompt version; cùng lỗi nếu có. Không ghi nội dung nhạy cảm chỉ để thuận tiện gỡ lỗi.

Chi phí có thể được tối ưu bằng cách tạo embedding theo lô và chỉ xử lý tài liệu thay đổi, loại bản sao trùng, cache kết quả phù hợp với quyền truy cập, giới hạn số chunk và token ngữ cảnh, hoặc chọn model theo độ khó của tác vụ. Cache phải gắn với phiên bản tài liệu, quyền truy cập và cấu hình retrieval; cache không được làm lộ kết quả giữa những người dùng có phạm vi dữ liệu khác nhau.

## 8. Các lỗi thường gặp và cách lần theo nguyên nhân

| Biểu hiện | Nguyên nhân có thể | Nơi cần kiểm tra |
|---|---|---|
| Không tìm thấy tài liệu đúng | Parser bỏ sót nội dung, chunk không hợp lý, embedding không tương thích hoặc truy vấn thiếu ngữ cảnh | Kết quả nạp, chunk mẫu, mô hình embedding và top K |
| Tìm được đoạn gần chủ đề nhưng sai điều kiện | Metadata filter hoặc phiên bản chưa chính xác; vector similarity chưa đủ phân biệt | Metadata, filter, kết quả thô và reranking |
| Câu trả lời dài nhưng không có căn cứ | Context chứa quá nhiều đoạn, prompt không yêu cầu nêu giới hạn, hoặc thiếu hậu kiểm | Context thực gửi, prompt và kiểm tra citation |
| Trích dẫn không mở được hoặc sai trang | Metadata nguồn không được giữ từ lúc ingest, hoặc mô hình tự tạo tham chiếu | Ánh xạ mã nguồn ở phía ứng dụng và dữ liệu gốc |
| Người dùng nhìn thấy dữ liệu không thuộc quyền | Filter quyền áp dụng quá muộn, cache dùng chung sai phạm vi hoặc metadata quyền lỗi thời | Authorization, filter retrieval, cache và quy trình thu hồi quyền |
| Thời gian phản hồi hoặc chi phí tăng | `topK` lớn, chunk trùng, prompt dài, gọi LLM nhiều lần hoặc nạp lại toàn bộ tài liệu | Trace từng bước, số token, lịch nạp và cache |

Khi điều tra một câu trả lời sai, hãy lần theo đúng một request: câu hỏi gốc, truy vấn sau chuẩn hóa, filter quyền, danh sách chunk và điểm số, context thực gửi, prompt/model version, phản hồi LLM và kết quả hậu kiểm. Chuỗi bằng chứng này giúp xác định lỗi xuất hiện ở khâu dữ liệu, truy xuất, sinh câu trả lời hay hiển thị nguồn.

## 9. Quy trình kiểm tra một câu trả lời có căn cứ

Trước khi đưa một pipeline RAG vào sử dụng, có thể dùng trình tự sau để kiểm tra một yêu cầu từ đầu đến cuối:

1. Xác nhận người dùng và phạm vi tài liệu được phép truy cập.
2. Kiểm tra câu hỏi sau chuẩn hóa vẫn giữ đúng ý định ban đầu.
3. Xác nhận các chunk được truy xuất đến từ tài liệu đúng, phiên bản đúng và đúng quyền.
4. Đọc context thực tế gửi cho mô hình để bảo đảm có đủ bằng chứng và metadata nguồn.
5. Đối chiếu từng nhận định quan trọng trong câu trả lời với chunk hỗ trợ nó.
6. Mở thử liên kết nguồn và xác nhận vị trí trích dẫn.
7. Kiểm tra trace để biết thời gian, token, lỗi và chi phí của từng bước.

Khi một bước không đạt, cần xác định lại nguyên nhân ở chính bước đó và kiểm tra tác động đến các bước sau. Một câu trả lời trôi chảy không chứng minh retrieval đúng; một danh sách tài liệu liên quan cũng không chứng minh phần kết luận được các tài liệu đó hỗ trợ.

## Kết luận

Luồng RAG đi từ dữ liệu nguồn đến chunk và embedding, sau đó từ câu hỏi đến truy xuất, tổ chức ngữ cảnh và sinh câu trả lời. Spring AI cung cấp các thành phần như `DocumentReader`, `VectorStore`, `QuestionAnswerAdvisor` và `ChatClient` để kết nối các bước này. Độ tin cậy của hệ thống phụ thuộc vào chất lượng tài liệu, cách chia đoạn, truy xuất có phân quyền, khả năng truy vết nguồn, đánh giá đầu ra và quan sát vận hành. Câu trả lời chỉ thực sự có căn cứ khi người dùng có thể kiểm tra được bằng chứng đã hỗ trợ cho nội dung được trả về.
