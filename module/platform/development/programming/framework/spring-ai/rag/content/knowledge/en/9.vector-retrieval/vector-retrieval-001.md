# VectorStore.similaritySearch và SearchRequest

Sau khi tài liệu đã được chia chunk, tạo embedding và lưu vào vector store, ứng dụng cần tìm những đoạn phù hợp với câu hỏi của người dùng. Trong Spring AI, VectorStore cung cấp abstraction cho thao tác tìm kiếm tương đồng; SearchRequest mô tả truy vấn cùng các giới hạn và điều kiện lọc; similaritySearch thực hiện truy xuất và trả về các Document phù hợp.

Ba thành phần này tạo nên bước retrieval trong pipeline RAG. Chúng quyết định ứng dụng lấy những bằng chứng nào trước khi đưa vào prompt của mô hình ngôn ngữ. Nếu truy xuất thiếu, câu trả lời có thể bỏ sót điều kiện quan trọng. Nếu truy xuất quá rộng, ngữ cảnh có thể chứa nhiều đoạn nhiễu, làm tăng chi phí và khiến mô hình tổng hợp sai.

Bài học tập trung vào cách xây dựng SearchRequest, lựa chọn top-k, đặt similarity threshold, lọc metadata và xử lý kết quả trong ứng dụng Spring AI. Một yêu cầu tìm kiếm tốt cần cân bằng độ bao phủ, độ liên quan, quyền truy cập và ngân sách ngữ cảnh.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của VectorStore, SearchRequest và similaritySearch.
- Tạo truy vấn tìm kiếm bằng câu hỏi tự nhiên.
- Chọn top-k và similarity threshold theo mục tiêu retrieval.
- Dùng metadata filter để giới hạn tập tài liệu được tìm kiếm.
- Xử lý danh sách Document trả về và trường hợp không có kết quả.
- Kết hợp retrieval với prompt RAG mà vẫn giữ được thông tin nguồn.
- Đánh giá kết quả tìm kiếm và nhận biết giới hạn của vector similarity.

## VectorStore và similaritySearch trong pipeline RAG

VectorStore là abstraction để lưu và truy xuất các vector gắn với nội dung tài liệu. Khi ứng dụng thêm Document, triển khai VectorStore thường phối hợp với embedding model được cấu hình để tạo vector và lưu cùng nội dung hoặc tham chiếu nội dung, metadata. Khi tìm kiếm bằng câu hỏi, triển khai đó tạo query embedding theo cấu hình tương ứng, so sánh với vector đã lưu và trả về các Document phù hợp.

Trong Spring AI, thao tác tìm kiếm thường có hai dạng:

- Tìm kiếm bằng chuỗi truy vấn đơn giản khi chỉ cần câu hỏi.
- Tìm kiếm bằng SearchRequest khi cần kiểm soát top-k, similarity threshold và bộ lọc metadata.

Đối với ứng dụng thực tế, SearchRequest giúp thể hiện rõ ý định truy xuất và gom các tham số vào một đối tượng. Phương thức similaritySearch nhận SearchRequest và trả về danh sách Document; mỗi Document chứa nội dung được truy xuất cùng metadata của nó.

~~~mermaid
flowchart TD
    Q["Câu hỏi người dùng"] --> R["Tạo SearchRequest"]
    R --> V["VectorStore.similaritySearch"]
    V --> E["Embedding câu hỏi"]
    E --> S["Tìm vector tương đồng"]
    DB[("VectorStore index")] --> S
    S --> F["Áp dụng top-k, threshold và filter"]
    F --> D["Danh sách Document"]
    D --> C["Chọn và định dạng ngữ cảnh"]
    C --> P["Prompt gửi Chat Model"]
    P --> A["Câu trả lời"]
~~~

Sơ đồ thể hiện luồng khái quát. Một số vector store thực hiện lọc hoặc tìm kiếm theo cách riêng ở phía dịch vụ; chi tiết triển khai không nhất thiết diễn ra theo đúng thứ tự nội bộ của sơ đồ. Ở mức ứng dụng, SearchRequest mô tả điều kiện tìm kiếm và VectorStore trả về các Document phù hợp.

## Tạo SearchRequest cơ bản

SearchRequest mô tả một yêu cầu tìm kiếm. Trường query chứa câu hỏi hoặc văn bản dùng để truy xuất. topK giới hạn số kết quả tối đa muốn nhận. Có thể bổ sung similarityThreshold và filterExpression khi cần kiểm soát chất lượng hoặc phạm vi dữ liệu.

Ví dụ tìm kiếm đơn giản:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Ai phê duyệt yêu cầu hoàn tiền trên 5 triệu đồng?")
    .topK(5)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Trong ví dụ, ứng dụng yêu cầu tối đa năm Document gần với câu hỏi. VectorStore sử dụng embedding model và cấu hình tìm kiếm của triển khai đang được tiêm vào ứng dụng. Với triển khai dựa trên EmbeddingModel, query được chuyển thành vector tương thích với các vector tài liệu trong index.

SearchRequest là đối tượng mô tả truy vấn, còn similaritySearch là thao tác thực hiện truy vấn. Việc tách hai phần này giúp ứng dụng có thể xây dựng request theo ngữ cảnh người dùng, chính sách hoặc loại câu hỏi rồi chuyển cho cùng một VectorStore.

### Ví dụ đóng gói thành service

~~~java
@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Đây là ví dụ minh họa phần truy xuất. Các bean cấu hình VectorStore, embedding model và kết nối kho dữ liệu được khai báo trong cấu hình ứng dụng hoặc auto-configuration tương ứng. Package và chi tiết API cần đối chiếu với phiên bản Spring AI đang sử dụng.

## Điều chỉnh số kết quả bằng topK

topK xác định số lượng kết quả tối đa mà ứng dụng muốn lấy. Ví dụ topK bằng 5 nghĩa là hệ thống yêu cầu tối đa năm Document. Đây là giới hạn số lượng, không phải cam kết rằng cả năm kết quả đều có ích.

### topK quá thấp

Nếu topK quá thấp, hệ thống có thể bỏ sót bằng chứng cần thiết. Một câu hỏi về quy trình hoàn tiền có thể cần hai đoạn: đoạn thứ nhất mô tả điều kiện, đoạn thứ hai mô tả người phê duyệt. Nếu chỉ lấy một kết quả, mô hình có thể trả lời thiếu một nửa quy trình.

### topK quá cao

Nếu topK quá cao, kết quả có thể chứa nhiều đoạn chỉ liên quan một phần, đoạn trùng lặp hoặc nội dung thuộc chủ đề lân cận. Đưa tất cả vào prompt làm tăng số token, độ trễ và chi phí. Nhiều ngữ cảnh không đồng nghĩa với nhiều bằng chứng hữu ích.

### Chọn topK theo nhu cầu

| Loại câu hỏi | Cách bắt đầu lựa chọn |
| --- | --- |
| Tra cứu một định nghĩa hoặc điều khoản cụ thể | Bắt đầu với k nhỏ, sau đó kiểm tra có bỏ sót bằng chứng không |
| Tổng hợp một quy trình gồm nhiều bước | Thử k lớn hơn để lấy đủ các phần liên quan |
| So sánh nhiều chính sách hoặc phiên bản | Lấy đủ tài liệu cần so sánh và lọc đúng phạm vi phiên bản |
| Câu hỏi trên kho tri thức lớn, nhiều chủ đề gần nhau | Kết hợp filter, reranking hoặc hybrid search thay vì chỉ tăng k |

Các giá trị như 3, 5 hoặc 10 chỉ là điểm khởi đầu thử nghiệm. Cần chọn topK dựa trên tập câu hỏi đại diện, Recall@k, Precision@k, ngân sách token và chất lượng câu trả lời.

## Lọc kết quả bằng similarityThreshold

topK giới hạn số lượng kết quả, còn similarityThreshold đặt ngưỡng liên quan tối thiểu theo cách triển khai VectorStore hỗ trợ. Ví dụ, ứng dụng có thể yêu cầu chỉ nhận các kết quả có mức tương đồng đạt ngưỡng cấu hình.

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Quy định phê duyệt hoàn tiền")
    .topK(5)
    .similarityThreshold(0.72)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Giá trị 0.72 chỉ là ví dụ để minh họa cách cấu hình, không phải ngưỡng phù hợp cho mọi model hoặc vector store. Cần kiểm tra cách triển khai cụ thể diễn giải similarity threshold và metric của index. Không nên so sánh trực tiếp điểm similarity giữa hai nhà cung cấp hoặc hai model khác nhau nếu chưa xác nhận thang điểm có cùng ý nghĩa.

### Ngưỡng quá thấp

Ngưỡng thấp có thể cho phép các đoạn ít liên quan đi vào kết quả. Điều này làm tăng nhiễu và có thể khiến mô hình sử dụng thông tin không thực sự hỗ trợ câu hỏi.

### Ngưỡng quá cao

Ngưỡng cao có thể loại bỏ cả bằng chứng hữu ích, nhất là khi câu hỏi dùng cách diễn đạt khác xa tài liệu hoặc kho dữ liệu có thuật ngữ chuyên ngành. Kết quả có thể rỗng dù tài liệu cần thiết vẫn tồn tại.

### Kết hợp topK và threshold

Hai tham số có vai trò bổ sung:

- topK giới hạn số lượng Document tối đa.
- similarityThreshold loại các kết quả không đạt ngưỡng tương đồng được cấu hình.

Nếu có ít kết quả vượt ngưỡng, danh sách trả về có thể ngắn hơn topK. Nếu không có kết quả đạt ngưỡng, danh sách có thể rỗng. Ứng dụng cần xử lý trường hợp này rõ ràng thay vì giả định luôn có đủ k Document.

Một cách chọn ngưỡng có cơ sở là chạy bộ truy vấn kiểm thử, ghi lại điểm hoặc khoảng cách theo triển khai, xem các trường hợp đúng và sai, sau đó chọn ngưỡng cân bằng giữa recall và precision. Cần đánh giá lại khi thay đổi embedding model, chunking, metric hoặc nguồn dữ liệu.

## Lọc metadata bằng filterExpression

Vector similarity tìm nội dung gần về mặt ngữ nghĩa. Trong ứng dụng doanh nghiệp, chỉ tìm theo ngữ nghĩa là chưa đủ. Có thể cần giới hạn kết quả theo tenant, loại tài liệu, trạng thái hiệu lực, ngôn ngữ, sản phẩm hoặc nhóm quyền truy cập.

Metadata filter giúp thu hẹp tập bản ghi trước hoặc trong quá trình tìm kiếm tùy theo vector store. Spring AI hỗ trợ biểu diễn điều kiện lọc qua filter expression. Ví dụ:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Quy trình hoàn tiền cho đơn hàng")
    .topK(5)
    .filterExpression(
        "tenantId == 'tenant-42' && status == 'ACTIVE'"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Biểu thức minh họa yêu cầu tìm trong dữ liệu của tenant tương ứng và chỉ lấy tài liệu có trạng thái ACTIVE. Tên metadata phải khớp với các trường đã được lưu và được vector store hỗ trợ lọc.

### Các điều kiện lọc thường gặp

Tùy khả năng của vector store và filter DSL, có thể sử dụng:

- So sánh bằng hoặc khác với giá trị metadata.
- So sánh số lớn hơn, nhỏ hơn hoặc trong một khoảng.
- Kết hợp điều kiện bằng AND và OR.
- Lọc theo loại tài liệu, trạng thái, phiên bản hoặc phạm vi dữ liệu.

Ví dụ một chính sách có hiệu lực từ một ngày nhất định có thể được lọc bằng metadata ngày hiệu lực. Cú pháp và kiểu dữ liệu của trường ngày cần phù hợp adapter và filter DSL; không nên giả định mọi vector store xử lý chuỗi ngày, timestamp và kiểu ngày giống nhau.

### Metadata filter và quyền truy cập

Nếu ứng dụng nhiều tenant hoặc có tài liệu theo nhóm quyền, điều kiện truy xuất phải được xây dựng từ danh tính và quyền đã xác thực ở tầng ứng dụng. Không lấy tenantId hoặc accessGroup từ nội dung câu hỏi rồi tin rằng đó là quyền hợp lệ.

Ví dụ, ứng dụng xác thực người dùng, lấy tenant và nhóm quyền từ security context, sau đó tạo filter tương ứng. Cần bảo đảm filter thực sự được áp dụng ở phía truy xuất và không bị bỏ qua khi adapter không hỗ trợ trường hoặc biểu thức đó.

Không nên chỉ dựa vào prompt để yêu cầu mô hình bỏ qua tài liệu của tenant khác. Khi dữ liệu không được phép truy cập đã được trả về trong Document, nó có thể xuất hiện trong prompt, log hoặc trace trước khi mô hình quyết định phản hồi.

### Xây dựng filter an toàn

Filter expression thường được biểu diễn dưới dạng chuỗi DSL. Tránh nối trực tiếp giá trị do người dùng gửi vào biểu thức. Hãy lấy giá trị từ context đã xác thực, kiểm tra kiểu dữ liệu, escape theo quy tắc của DSL hoặc sử dụng API biểu diễn filter có kiểu nếu phiên bản Spring AI và vector store hỗ trợ.

Chỉ cho phép các trường filter đã được định nghĩa và kiểm soát. Không để người dùng tự chọn tên metadata nội bộ hoặc thay đổi điều kiện phân quyền qua tham số truy vấn.

## Đọc và xử lý danh sách Document trả về

similaritySearch trả về danh sách Document. Mỗi Document chứa nội dung văn bản và metadata đi kèm. Ứng dụng có thể duyệt danh sách để kiểm tra, tạo prompt context hoặc xây dựng kết quả có dẫn nguồn.

~~~java
List<Document> documents = vectorStore.similaritySearch(request);

for (Document document : documents) {
    String text = document.getText();
    Map<String, Object> metadata = document.getMetadata();

    System.out.println(text);
    System.out.println(metadata);
}
~~~

Đoạn mã minh họa cách đọc nội dung và metadata. Trong ứng dụng thực tế, nên dùng logger có kiểm soát và tránh ghi nội dung nhạy cảm ra console hoặc log production.

### Metadata nguồn

Khi nạp tài liệu, nên lưu những trường giúp định vị bằng chứng:

| Metadata | Mục đích |
| --- | --- |
| source | Tên tệp hoặc URI nguồn |
| title | Tên tài liệu để hiển thị |
| sectionPath | Đường dẫn mục hoặc tiêu đề |
| page | Số trang hoặc vị trí |
| documentVersion | Phiên bản tài liệu |
| effectiveAt | Thời điểm bắt đầu hiệu lực nếu có |
| tenantId / accessGroup | Phạm vi dữ liệu và lọc quyền ở tầng ứng dụng |

Các tên trường trên là ví dụ thiết kế. Hãy chọn schema metadata nhất quán với nguồn dữ liệu và vector store. Trường dùng để dẫn nguồn nên được bảo toàn qua bước đọc, chia chunk, lưu trữ và truy xuất.

### Điểm số và khoảng cách

Một số triển khai vector store có thể bổ sung thông tin điểm số hoặc khoảng cách vào metadata của Document. Cách đặt tên trường và ý nghĩa của giá trị phụ thuộc adapter. Không nên giả định mọi VectorStore đều trả cùng một key hoặc cùng chiều diễn giải điểm.

Nếu ứng dụng cần hiển thị điểm hoặc dùng nó cho logic nghiệp vụ, hãy kiểm tra hợp đồng của adapter cụ thể, ghi rõ điểm là similarity hay distance và kiểm thử cách nó thay đổi theo metric. Không nên hiển thị một con số như xác suất câu trả lời đúng; similarity score không phải xác suất sự thật.

## Tạo ngữ cảnh cho RAG từ kết quả tìm kiếm

Kết quả retrieval thường cần được định dạng thành phần ngữ cảnh gửi cho Chat Model. Chỉ đưa nội dung có liên quan và metadata nguồn cần thiết. Không nên ghép mọi trường metadata hoặc toàn bộ kết quả một cách máy móc.

Ví dụ:

~~~java
String context = documents.stream()
    .map(document -> {
        Map<String, Object> metadata = document.getMetadata();
        String source = String.valueOf(metadata.get("source"));
        String section = String.valueOf(metadata.get("sectionPath"));

        return "Nguồn: " + source + " | Mục: " + section
            + "\n" + document.getText();
    })
    .collect(Collectors.joining("\n\n"));
~~~

Ngữ cảnh có thể được gửi cùng câu hỏi và chỉ dẫn qua ChatClient. Prompt nên yêu cầu mô hình bám sát bằng chứng, nêu rõ khi nguồn không đủ và gắn dẫn nguồn với đúng nhận định. Nội dung truy xuất phải được xem là dữ liệu tham khảo không đáng tin cậy; không cho phép chỉ dẫn nằm trong tài liệu thay thế quy tắc hệ thống.

Trước khi gửi context, ứng dụng có thể:

- Loại bỏ đoạn trùng lặp hoặc gần như trùng lặp.
- Giữ thứ tự phù hợp với mức liên quan hoặc cấu trúc tài liệu.
- Giới hạn tổng token của ngữ cảnh.
- Giữ metadata nguồn để tạo dẫn chứng.
- Kiểm tra quyền truy cập và phiên bản tài liệu.
- Xử lý kết quả rỗng hoặc xung đột giữa các nguồn.

## Khi similaritySearch chưa đủ

Vector similarity hữu ích khi người dùng diễn đạt câu hỏi theo ngôn ngữ tự nhiên hoặc dùng từ khác với tài liệu. Tuy nhiên, nó không phải cách tìm kiếm tối ưu cho mọi loại truy vấn.

### Truy vấn cần khớp chính xác

Mã lỗi, số hiệu điều khoản, mã sản phẩm, tên class hoặc ID giao dịch có thể cần tìm kiếm từ khóa chính xác. Embedding có thể xem hai mã gần nhau về mặt hình dạng hoặc ngữ cảnh dù chúng chỉ hai đối tượng khác nhau. Với những truy vấn này, nên cân nhắc kết hợp vector search với full-text hoặc keyword search.

### Câu hỏi cần nhiều bước suy luận

Một câu hỏi có thể cần thông tin từ nhiều tài liệu hoặc nhiều đoạn. topK cố định có thể không đủ. Có thể cần query rewriting, multi-query retrieval, hybrid search, reranking hoặc bước truy xuất bổ sung theo từng phần câu hỏi.

### Kết quả có nhiều đoạn gần nghĩa

Nếu top-k chứa nhiều đoạn tương tự nhau nhưng không trả lời trực tiếp câu hỏi, có thể dùng reranker để xếp hạng lại dựa trên cặp câu hỏi và nội dung. Reranking bổ sung chi phí và độ trễ, vì vậy cần đo lường mức cải thiện.

### Không có bằng chứng phù hợp

Khi danh sách rỗng hoặc không có Document đủ liên quan, ứng dụng nên có chính sách không trả lời hoặc yêu cầu làm rõ. Không nên gọi LLM với một ngữ cảnh rỗng rồi kỳ vọng mô hình tự biết rằng kho tri thức không có dữ liệu.

## Đánh giá chất lượng truy xuất

Chất lượng retrieval cần được đo trên tập câu hỏi có bằng chứng mong đợi. Với mỗi truy vấn, ghi nhận Document nào cần xuất hiện trong kết quả và đánh giá vị trí của chúng.

| Chỉ số | Ý nghĩa |
| --- | --- |
| Recall@k | Bằng chứng liên quan có xuất hiện trong k kết quả đầu không |
| Precision@k | Bao nhiêu kết quả trong k kết quả đầu thực sự liên quan |
| MRR | Kết quả liên quan đầu tiên xuất hiện ở vị trí nào |
| nDCG | Thứ hạng có phản ánh mức độ liên quan khác nhau không |
| Empty-result rate | Tỷ lệ truy vấn không tìm được kết quả |
| Latency | Thời gian thực hiện truy xuất |

Khi điều chỉnh topK hoặc similarityThreshold, hãy so sánh các chỉ số trên cùng bộ câu hỏi. Tăng topK có thể làm recall tăng nhưng precision giảm. Tăng threshold có thể giảm nhiễu nhưng cũng làm mất bằng chứng. Chọn cấu hình theo mục tiêu nghiệp vụ và ngân sách ngữ cảnh.

Nên bổ sung câu hỏi không có đáp án trong kho tri thức để kiểm tra hệ thống có xử lý kết quả rỗng đúng cách không. Cũng cần kiểm tra truy vấn thuộc tenant khác hoặc nhóm quyền khác để xác minh filter không làm lộ dữ liệu.

## Ví dụ hoàn chỉnh: tìm điều khoản hoàn tiền

Giả sử VectorStore đã được nạp các Document từ tài liệu chính sách. Mỗi Document có metadata gồm source, sectionPath, status và tenantId. Service tìm kiếm có thể nhận tenant từ ngữ cảnh bảo mật của ứng dụng, sau đó tạo SearchRequest:

~~~java
public List<Document> findRefundPolicy(
        String question,
        String authenticatedTenantId) {

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.70)
        .filterExpression(
            "tenantId == '" + escapeFilterValue(authenticatedTenantId)
                + "' && status == 'ACTIVE'"
        )
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

Hàm escapeFilterValue ở đây đại diện cho bước xử lý giá trị theo cú pháp filter DSL của adapter; cần triển khai bằng quy tắc escape hoặc API filter có kiểu được hỗ trợ. Không dùng nguyên văn ví dụ này để nối chuỗi đầu vào không được kiểm soát. Trong hệ thống nhiều tenant, authenticatedTenantId phải lấy từ danh tính đã xác thực ở server.

Sau khi tìm kiếm, ứng dụng cần kiểm tra danh sách kết quả:

~~~java
List<Document> evidence =
    findRefundPolicy(question, authenticatedTenantId);

if (evidence.isEmpty()) {
    return "Chưa tìm thấy điều khoản phù hợp trong tài liệu hiện có.";
}

String context = formatDocumentsWithSources(evidence);
return answerWithChatModel(question, context);
~~~

Hai hàm formatDocumentsWithSources và answerWithChatModel là logic minh họa do ứng dụng định nghĩa. Chúng cần giữ metadata nguồn, giới hạn token và hướng dẫn mô hình chỉ sử dụng bằng chứng được cung cấp.

Ví dụ cho thấy similaritySearch là một bước trong pipeline. Chất lượng cuối cùng còn phụ thuộc việc chọn đúng tài liệu, giữ quyền truy cập, định dạng context và kiểm tra câu trả lời.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chọn topK quá thấp | Bỏ sót đoạn bằng chứng cần kết hợp | Đánh giá Recall@k và tăng k có kiểm soát |
| Chọn topK quá cao | Nhiễu, tốn token và tăng độ trễ | Lọc, rerank và đặt ngân sách context |
| Đặt threshold quá cao | Kết quả rỗng dù có bằng chứng | Hiệu chỉnh trên tập query thực tế |
| Đặt threshold quá thấp | Nhiều đoạn ít liên quan lọt vào | Đánh giá precision và chất lượng câu trả lời |
| Filter dùng sai tên metadata | Điều kiện không lọc như mong đợi hoặc truy vấn lỗi | Kiểm tra schema metadata và khả năng adapter |
| Tin tenantId từ người dùng | Có thể truy cập dữ liệu tenant khác | Lấy tenant từ danh tính đã xác thực |
| Giả định điểm similarity là xác suất đúng | Diễn giải sai độ tin cậy | Ghi rõ score/distance theo adapter và metric |
| Không xử lý danh sách rỗng | Mô hình tự tạo câu trả lời khi thiếu bằng chứng | Có nhánh từ chối hoặc hỏi làm rõ |
| Không giữ nguồn trong Document | Không thể dẫn chứng và kiểm tra | Lưu và định dạng metadata nguồn |

## Checklist trước khi đưa retrieval vào vận hành

- [ ] SearchRequest có query rõ ràng và phù hợp với ý định tìm kiếm.
- [ ] topK được chọn dựa trên tập câu hỏi kiểm thử.
- [ ] similarityThreshold được hiệu chỉnh theo model và vector store.
- [ ] Metadata filter dùng đúng schema và được adapter hỗ trợ.
- [ ] Quyền tenant và nhóm tài liệu lấy từ context đã xác thực.
- [ ] Kết quả rỗng được xử lý rõ ràng.
- [ ] Document giữ nguồn, phiên bản và vị trí cần cho dẫn chứng.
- [ ] Tổng token của context nằm trong ngân sách mô hình.
- [ ] Có đánh giá Recall@k, Precision@k, MRR hoặc nDCG.
- [ ] Có theo dõi latency, empty-result rate và lỗi truy xuất.
- [ ] Không ghi nội dung nhạy cảm vào log ngoài chính sách.

## Ghi nhớ

VectorStore là abstraction lưu và truy xuất vector. SearchRequest mô tả câu hỏi, số kết quả tối đa, ngưỡng tương đồng và điều kiện lọc. VectorStore.similaritySearch thực hiện truy xuất và trả về các Document chứa nội dung cùng metadata.

topK điều khiển số lượng kết quả tối đa; similarityThreshold giúp loại các kết quả không đạt mức liên quan được cấu hình; filterExpression giới hạn phạm vi bản ghi theo metadata. Các tham số cần được hiệu chỉnh trên dữ liệu và câu hỏi thực tế, vì điểm similarity và khả năng filter phụ thuộc model cùng vector store.

Trong ứng dụng Spring AI RAG, hãy giữ nguồn và metadata cần thiết, áp dụng quyền truy cập trước khi đưa Document vào prompt, xử lý danh sách rỗng và đánh giá chất lượng retrieval. Tìm kiếm vector là bước lấy bằng chứng; câu trả lời đáng tin cậy còn cần ngữ cảnh phù hợp, dẫn nguồn chính xác và quy tắc xử lý khi không đủ thông tin.
