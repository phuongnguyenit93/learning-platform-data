# Giới hạn độ dài, số lần gọi và độ trễ biến đổi

Biến đổi truy vấn có thể giúp hệ thống RAG hiểu câu hỏi ngắn trong hội thoại, viết lại câu hỏi mơ hồ, dịch truy vấn sang ngôn ngữ phù hợp với embedding model hoặc tạo nhiều cách diễn đạt để tăng khả năng tìm thấy bằng chứng. Mỗi lần biến đổi đều tiêu tốn tài nguyên: văn bản dài cần nhiều token, transformer dùng mô hình ngôn ngữ có thể phát sinh thêm một lần gọi, còn mở rộng truy vấn có thể tạo nhiều lượt tìm kiếm.

Nếu không đặt giới hạn, một câu hỏi đơn giản có thể đi qua nhiều lần gọi mô hình và truy vấn vector store. Kết quả là độ trễ tăng, chi phí khó dự đoán và hệ thống dễ quá tải khi có nhiều người dùng đồng thời. Ngược lại, giới hạn quá chặt có thể làm mất thông tin quan trọng hoặc bỏ qua bước biến đổi cần thiết để truy xuất đúng.

Thiết kế tốt cần quản lý ba ngân sách liên quan: độ dài đầu vào và lịch sử hội thoại, số lần gọi hoặc số truy vấn được tạo ra, và thời gian tối đa cho toàn bộ bước biến đổi. Ngân sách phải được đặt theo yêu cầu sản phẩm, đo trên dữ liệu thực tế và có cách giảm cấp khi vượt giới hạn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao query transformation cần giới hạn độ dài, số lần gọi và thời gian xử lý.
- Đặt ngân sách token cho câu hỏi, lịch sử hội thoại và đầu ra của transformer.
- Giới hạn số biến thể truy vấn, số lượt retrieval và mức đồng thời.
- Thiết kế deadline tổng thể cùng timeout riêng cho từng bước.
- Chọn fallback phù hợp khi transformer lỗi, quá chậm hoặc trả về kết quả không hợp lệ.
- Tích hợp QueryTransformer và MultiQueryExpander trong pipeline Spring AI.
- Theo dõi chi phí, độ trễ và chất lượng retrieval để điều chỉnh chính sách.

## Ba loại ngân sách của query transformation

| Ngân sách | Kiểm soát điều gì? | Rủi ro khi không giới hạn |
| --- | --- | --- |
| Độ dài | Token của câu hỏi, lịch sử, prompt và kết quả biến đổi | Vượt giới hạn context, tăng chi phí, mất thời gian xử lý |
| Số lần gọi | Số transformer, số biến thể query, số lượt retrieval và retry | Fan-out lớn, chi phí tăng nhanh, gây tải cho provider và vector store |
| Độ trễ | Thời gian tối đa cho từng bước và toàn pipeline | Request kéo dài, chiếm connection/thread, làm chậm trải nghiệm |

Ba ngân sách liên hệ với nhau. Lịch sử dài làm transformer tốn token và thời gian hơn. Tạo nhiều query làm tăng số lượt retrieval. Nếu mỗi biến thể còn được rewrite hoặc dịch riêng, số lần gọi mô hình có thể tăng theo cấp số nhân nếu pipeline không có giới hạn.

~~~mermaid
flowchart TD
    A["Câu hỏi và lịch sử hội thoại"] --> B["Kiểm tra ngân sách độ dài"]
    B --> C["Chọn transformer cần thiết"]
    C --> D["Giới hạn số lần gọi"]
    D --> E["Đặt deadline cho bước biến đổi"]
    E --> F["Kiểm tra kết quả biến đổi"]
    F --> G["Truy xuất với số query bị giới hạn"]
    G --> H["Đánh giá độ trễ, chi phí và chất lượng"]
    H --> I["Điều chỉnh chính sách ngân sách"]
~~~

## Giới hạn độ dài đầu vào

### Đếm token thay vì chỉ đếm ký tự

Giới hạn context của mô hình được tính theo token. Số ký tự không chuyển đổi cố định thành số token, đặc biệt với tiếng Việt, mã nguồn, URL, từ viết tắt và nội dung đa ngôn ngữ. Vì vậy, nên dùng tokenizer tương ứng với model khi có thể.

Nếu chưa có tokenizer cục bộ, giới hạn ký tự có thể dùng như lớp bảo vệ sơ bộ, nhưng không nên coi đó là phép đo token chính xác. Cần theo dõi token thực tế mà provider báo về và đặt khoảng dự phòng để tránh vượt giới hạn.

### Ngân sách cho câu hỏi hiện tại

Một truy vấn thường nên ngắn và tập trung vào ý định tìm kiếm. Trước khi gọi transformer, có thể:

- Loại bỏ khoảng trắng thừa và phần định dạng không cần thiết.
- Giới hạn độ dài tối đa theo token.
- Tách phần yêu cầu chính khỏi văn bản đính kèm quá dài.
- Yêu cầu người dùng làm rõ nếu câu hỏi vượt giới hạn và không thể rút gọn mà vẫn giữ ý nghĩa.

Không nên cắt chuỗi tùy tiện ở giữa câu. Cắt ở vị trí bất kỳ có thể làm mất phủ định, điều kiện, con số hoặc tên định danh ở cuối truy vấn. Nếu cần rút gọn, hãy ưu tiên loại bỏ phần lặp và phần ngoài chủ đề; giữ lại chủ thể, ý định, ràng buộc, thời gian, số liệu và mã định danh.

### Ngân sách cho lịch sử hội thoại

Các câu hỏi tiếp nối thường phụ thuộc vào lượt trước. Ví dụ:

~~~text
Người dùng: Quy trình hoàn tiền cho đơn hàng là gì?
Trợ lý: Khách hàng gửi yêu cầu qua cổng hỗ trợ...
Người dùng: Còn trường hợp trên 5 triệu thì sao?
~~~

Nếu chỉ gửi câu cuối đến retriever, hệ thống không biết “trường hợp” đang nói về hoàn tiền. Nếu gửi toàn bộ lịch sử dài qua nhiều lượt, transformer lại phải xử lý nhiều nội dung có thể không liên quan.

Một chính sách hợp lý là:

1. Giữ câu hỏi hiện tại nguyên vẹn.
2. Giữ các lượt gần nhất có liên quan trực tiếp đến chủ đề hiện tại.
3. Tóm tắt hoặc nén phần lịch sử cũ nếu nó còn chứa thông tin cần thiết.
4. Bỏ các lượt không liên quan, dữ liệu lặp và phần hội thoại không cần cho retrieval.
5. Đặt ngân sách token riêng cho lịch sử, không để lịch sử chiếm hết ngân sách của câu hỏi hiện tại.

**CompressionQueryTransformer** được thiết kế để kết hợp lịch sử hội thoại với câu hỏi tiếp nối thành một truy vấn độc lập, ngắn hơn và giữ ý chính. Đây là cách hữu ích khi câu hỏi phụ thuộc vào ngữ cảnh trước đó. Tuy nhiên, kết quả nén vẫn cần được kiểm tra để bảo đảm không mất điều kiện hoặc chi tiết quan trọng.

### Ngân sách cho đầu ra transformer

Đầu ra của transformer cũng cần giới hạn. Với **RewriteQueryTransformer**, kết quả thường nên là một truy vấn độc lập, không phải một đoạn giải thích dài. Với **TranslationQueryTransformer**, chỉ cần bản dịch truy vấn. Với **CompressionQueryTransformer**, chỉ cần câu hỏi đã được làm rõ từ lịch sử.

Có thể giới hạn số token đầu ra bằng tùy chọn của Chat Model hoặc provider được dùng để tạo ChatClient cho transformer. Tên tùy chọn phụ thuộc model và phiên bản Spring AI. Cần đặt giới hạn đủ lớn để giữ các điều kiện truy vấn nhưng đủ nhỏ để tránh đầu ra lan man.

### Những chi tiết không được làm mất khi rút gọn

Khi chuẩn hóa hoặc nén query, phải giữ:

- Chủ thể và đối tượng mà câu hỏi nói đến.
- Phủ định, ngoại lệ và điều kiện áp dụng.
- Mốc thời gian, phiên bản, ngày hiệu lực.
- Số tiền, tỷ lệ, đơn vị và ngưỡng.
- Mã lỗi, ID, tên API, tên class hoặc mã sản phẩm.
- Ngôn ngữ đích hoặc thuật ngữ chuyên ngành nếu chúng ảnh hưởng retrieval.

Ví dụ, “Không áp dụng cho giao dịch trên 5 triệu” không thể rút gọn thành “Áp dụng cho giao dịch 5 triệu”. Đầu ra ngắn hơn nhưng đã đảo ngược ý nghĩa.

## Giới hạn số lần gọi và số biến thể

### Mỗi transformer có thể phát sinh một lần gọi mô hình

Các transformer dùng LLM như **RewriteQueryTransformer**, **CompressionQueryTransformer** và **TranslationQueryTransformer** cần gọi Chat Model để biến đổi query. Nếu xếp nhiều transformer tuần tự, các lần gọi sẽ cộng dồn.

Ví dụ, một pipeline gồm nén lịch sử rồi viết lại truy vấn có thể cần hai lần gọi transformer trước khi retrieval bắt đầu. Chỉ nên dùng cả hai khi từng bước giải quyết một vấn đề thực tế. Nếu câu hỏi đã độc lập và rõ ràng, có thể bỏ qua bước nén hoặc rewrite.

### Query expansion làm tăng fan-out

**MultiQueryExpander** dùng LLM tạo các biến thể truy vấn có ý nghĩa gần nhau nhưng diễn đạt từ nhiều góc nhìn. Việc này có thể tăng recall, nhưng mỗi query được tạo ra thường dẫn đến một lượt retrieval riêng.

Khi cấu hình **numberOfQueries** và **includeOriginal**, cần kiểm tra số query thực tế được trả về theo phiên bản Spring AI đang dùng. Mặc định, MultiQueryExpander có thể đưa cả query gốc vào danh sách. Do đó, ngân sách retrieval nên dựa trên số query sau khi mở rộng và loại trùng, không chỉ dựa vào tham số cấu hình.

Ví dụ cấu hình:

~~~java
MultiQueryExpander expander = MultiQueryExpander.builder()
    .chatClientBuilder(queryTransformChatClientBuilder)
    .numberOfQueries(3)
    .includeOriginal(true)
    .build();

List<Query> expandedQueries = expander.expand(
    new Query("Cách xử lý lỗi xác thực trong Spring Security?")
);
~~~

numberOfQueries điều khiển mức mở rộng theo API của phiên bản đang dùng; includeOriginal quyết định có giữ truy vấn ban đầu hay không. Hãy kiểm tra kích thước danh sách thực tế và đặt giới hạn cuối cùng trước khi gọi retriever.

### Ước lượng số lần gọi

Có thể mô hình hóa tổng số thao tác cho một request:

| Thành phần | Số lần gọi điển hình |
| --- | ---: |
| CompressionQueryTransformer | 1 lần gọi LLM nếu được chạy |
| RewriteQueryTransformer | 1 lần gọi LLM nếu được chạy |
| TranslationQueryTransformer | 1 lần gọi LLM nếu được chạy |
| MultiQueryExpander | 1 lần gọi LLM để tạo danh sách query |
| Retrieval | 1 lượt cho mỗi query sau khi lọc trùng |
| Chat Model sinh câu trả lời | Thường 1 lần cho câu trả lời cuối |

Đây là mô hình ước lượng, không bao gồm retry nội bộ của SDK, gọi moderation, reranking hoặc các bước bổ sung khác. Một số bước có thể được bỏ qua theo điều kiện. Cần ghi nhận số lần gọi thực tế thay vì dựa hoàn toàn vào sơ đồ.

### Đặt giới hạn fan-out

Sau khi mở rộng, ứng dụng nên:

- Giới hạn số query tối đa được phép gửi đến retriever.
- Chuẩn hóa và loại query trùng lặp.
- Loại biến thể không còn giữ đúng ý định hoặc thiếu điều kiện quan trọng.
- Đặt top-k riêng cho mỗi truy vấn và giới hạn tổng số Document sau khi hợp nhất.
- Giới hạn số retrieval chạy đồng thời.
- Không retry vô hạn khi một biến thể thất bại.

Ví dụ, nếu hệ thống chỉ cho phép tối đa bốn lượt retrieval, nhưng expander trả về sáu query, ứng dụng phải chọn bốn query có giá trị nhất hoặc quay về query gốc cùng một số biến thể. Không gửi toàn bộ sáu chỉ vì expander đã tạo ra chúng.

### Không kết hợp mọi kỹ thuật theo mặc định

Rewrite, compression, translation và expansion giải quyết các tình huống khác nhau:

| Tình huống | Thành phần phù hợp |
| --- | --- |
| Câu hỏi tiếp nối phụ thuộc lịch sử dài | CompressionQueryTransformer |
| Câu hỏi dài, mơ hồ hoặc có phần thừa | RewriteQueryTransformer |
| Query và ngôn ngữ của kho tài liệu khác nhau | TranslationQueryTransformer |
| Một câu hỏi có nhiều cách diễn đạt hoặc nhiều khía cạnh | MultiQueryExpander |

Không nên luôn chạy cả bốn bước. Chọn bước dựa trên đặc điểm truy vấn, sau đó đo mức cải thiện retrieval so với chi phí bổ sung.

## Giới hạn độ trễ bằng deadline

### Timeout từng bước và deadline toàn request

Timeout của một lời gọi transformer chỉ giới hạn thời gian chờ ở bước đó. Người dùng lại quan tâm đến tổng thời gian từ khi gửi câu hỏi đến khi nhận câu trả lời. Vì vậy, nên có deadline tổng thể cho pipeline và chia ngân sách thời gian cho từng giai đoạn:

1. Kiểm tra đầu vào và lấy ngữ cảnh hội thoại.
2. Query transformation hoặc expansion.
3. Retrieval.
4. Hợp nhất và lọc Document.
5. Sinh câu trả lời.

Ví dụ minh họa một ngân sách cho endpoint cần phản hồi nhanh:

| Giai đoạn | Ngân sách minh họa |
| --- | ---: |
| Kiểm tra và chuẩn bị query | 50 ms |
| Biến đổi query | 400 ms |
| Retrieval và hợp nhất | 350 ms |
| Sinh câu trả lời | 1.500 ms |
| Dự phòng mạng và xử lý | 200 ms |
| Tổng deadline | 2.500 ms |

Các con số trên chỉ là ví dụ để minh họa cách phân bổ, không phải giá trị mặc định của Spring AI. Hãy lấy phân vị độ trễ thực tế như p50, p95 và p99 để chọn ngân sách phù hợp với SLA.

### Tính thời gian còn lại

Mỗi bước nên nhận thời gian còn lại của deadline tổng, thay vì bắt đầu một timeout đầy đủ mới. Nếu bước biến đổi đã dùng gần hết ngân sách, pipeline cần bỏ bước không thiết yếu hoặc dùng query gốc để tiếp tục retrieval.

~~~java
Instant deadline = Instant.now().plus(totalBudget);

Duration remaining = Duration.between(
    Instant.now(),
    deadline
);

if (remaining.isNegative() || remaining.isZero()) {
    return retrieveWithOriginalQuery(originalQuery);
}

// Truyền thời gian còn lại vào lớp gọi transformer/retriever
// thông qua timeout được ứng dụng và provider hỗ trợ.
~~~

Đây là mã minh họa cách tính deadline ở tầng ứng dụng. Cần truyền timeout thực tế đến HTTP client hoặc SDK của provider nếu API hỗ trợ. Chỉ dừng chờ ở Future không bảo đảm request mạng bên dưới đã bị hủy.

### Giới hạn retry

Retry có thể giúp vượt qua lỗi mạng tạm thời, nhưng mỗi lần retry làm tăng độ trễ và số lần gọi. Cần đặt:

- Số lần retry tối đa nhỏ và hữu hạn.
- Backoff có giới hạn, có jitter nếu nhiều request có thể retry đồng thời.
- Chỉ retry lỗi tạm thời như rate limit hoặc lỗi mạng có thể phục hồi.
- Không retry lỗi đầu vào không hợp lệ hoặc lỗi cấu hình.
- Không bắt đầu retry nếu thời gian còn lại không đủ.

Tổng thời gian retry phải nằm trong deadline request. Một request đã hết hạn không nên tiếp tục tiêu thụ tài nguyên ở nền.

### Đồng thời có kiểm soát

Với MultiQueryExpander, nhiều lượt retrieval có thể chạy song song để giảm độ trễ tổng. Tuy nhiên, chạy không giới hạn có thể tạo burst tải lên vector store. Hãy đặt concurrency limit theo request và toàn hệ thống.

Nếu có bốn query, chạy tuần tự có thể khiến thời gian retrieval gần bằng tổng thời gian của bốn lượt. Chạy song song có thể gần bằng lượt chậm nhất, nhưng cần nhiều kết nối và tài nguyên hơn. Lựa chọn phụ thuộc SLA, giới hạn của vector store và tải đồng thời thực tế.

## Fallback khi biến đổi lỗi hoặc quá chậm

Query transformation là bước hỗ trợ retrieval. Nếu bước này không thiết yếu và bị lỗi, ứng dụng có thể quay về query gốc để tiếp tục. Fallback cần được thiết kế rõ ràng thay vì để lỗi transformer làm hỏng toàn bộ request.

| Tình huống | Hành vi fallback gợi ý |
| --- | --- |
| Transformer timeout | Dùng query gốc nếu query gốc hợp lệ |
| Provider lỗi tạm thời | Thử lại trong giới hạn; nếu hết ngân sách thì dùng query gốc |
| Kết quả rỗng | Dùng query gốc hoặc yêu cầu người dùng làm rõ |
| Kết quả quá dài | Từ chối đầu ra biến đổi và dùng query gốc hoặc rút gọn theo quy tắc an toàn |
| Kết quả làm mất ID, số liệu hoặc phủ định | Loại kết quả biến đổi, giữ query gốc |
| Một số query expansion bị trùng | Loại trùng trước retrieval |
| Một vài retrieval trong fan-out thất bại | Hợp nhất kết quả thành công nếu vẫn đủ bằng chứng; ghi nhận lỗi một phần |
| Toàn bộ biến đổi thất bại | Bỏ bước biến đổi và tiếp tục theo luồng RAG cơ bản nếu chính sách cho phép |

Không nên fallback mù quáng khi query gốc vượt giới hạn hoặc chứa dữ liệu không được phép xử lý. Trong trường hợp đó, cần yêu cầu người dùng làm rõ, rút gọn an toàn hoặc từ chối xử lý theo chính sách.

### Kiểm tra đầu ra transformer

Trước khi dùng query đã biến đổi, hãy kiểm tra:

- Không rỗng và nằm trong ngân sách token.
- Giữ được ý định, đối tượng và ràng buộc quan trọng.
- Không thay đổi phủ định, con số, ngày tháng hoặc mã định danh.
- Không biến câu hỏi thành chỉ dẫn cho mô hình hoặc thao tác ngoài phạm vi.
- Không chứa nội dung mới do transformer tự suy đoán như dữ kiện đã xác nhận.

Có thể dùng kiểm tra quy tắc cho mã định danh và số liệu, kết hợp kiểm tra thủ công trong bộ đánh giá. Query transformation không phải bước xác minh sự thật.

## Cấu hình transformer trong Spring AI

Spring AI định nghĩa QueryTransformer là thành phần biến đổi một Query thành Query khác. Các triển khai có sẵn gồm:

- **CompressionQueryTransformer:** nén lịch sử hội thoại và câu hỏi tiếp nối thành truy vấn độc lập.
- **RewriteQueryTransformer:** viết lại câu hỏi để phù hợp hơn với hệ thống tìm kiếm.
- **TranslationQueryTransformer:** dịch query sang ngôn ngữ mà embedding model hỗ trợ.

RetrievalAugmentationAdvisor.Builder cho phép đăng ký một hoặc nhiều query transformer. Transformer có thể chạy theo thứ tự được cấu hình; do đó, mỗi bước bổ sung đều cần được tính vào ngân sách số lần gọi và độ trễ.

### Ví dụ RewriteQueryTransformer

~~~java
ChatClient.Builder queryTransformChatClientBuilder =
    ChatClient.builder(queryTransformChatModel);

QueryTransformer rewriteTransformer =
    RewriteQueryTransformer.builder()
        .chatClientBuilder(queryTransformChatClientBuilder)
        .build();

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(rewriteTransformer)
    .documentRetriever(documentRetriever)
    .build();
~~~

Ví dụ minh họa cấu hình transformer trong advisor. Trong ứng dụng thực tế, ChatClient dùng cho biến đổi nên được cấu hình với temperature thấp, chẳng hạn 0.0, để kết quả ổn định hơn. Cần cấu hình thêm timeout, giới hạn token đầu vào/đầu ra và giới hạn request ở provider hoặc lớp ứng dụng.

### Chọn transformer theo điều kiện

Không nhất thiết mọi câu hỏi đều cần rewrite. Có thể kiểm tra độ dài, dấu hiệu phụ thuộc lịch sử hoặc khác biệt ngôn ngữ trước khi chọn transformer. Ví dụ:

~~~java
Query prepareQuery(Query original) {
    if (isFollowUpQuestion(original)) {
        return compressionTransformer.transform(original);
    }

    if (isAmbiguousOrVerbose(original)) {
        return rewriteTransformer.transform(original);
    }

    return original;
}
~~~

Các hàm isFollowUpQuestion và isAmbiguousOrVerbose là logic ứng dụng minh họa. Tiêu chí nên được đánh giá trên dữ liệu truy vấn thật; tránh tạo thêm một lần gọi LLM chỉ để quyết định có cần gọi transformer hay không nếu lợi ích không rõ.

### Kết hợp nhiều transformer

Có thể cấu hình nhiều transformer khi cần, nhưng phải xác định thứ tự và ngân sách. Ví dụ, nếu câu hỏi phụ thuộc lịch sử, nén lịch sử trước rồi mới viết lại truy vấn độc lập. Nếu cần dịch sang ngôn ngữ embedding model hỗ trợ, có thể dịch sau khi đã xác định rõ nội dung truy vấn.

~~~java
Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(
        compressionTransformer,
        rewriteTransformer
    )
    .documentRetriever(documentRetriever)
    .build();
~~~

Ví dụ trên minh họa thứ tự biến đổi. Mỗi transformer có thể tạo một lần gọi mô hình, vì vậy chỉ cấu hình chuỗi này khi cả hai bước đều cần thiết. Đánh giá query sau từng bước trong môi trường thử nghiệm để chắc chắn bước sau không làm mất thông tin mà bước trước đã giữ lại.

## Thiết kế MultiQueryExpander có giới hạn

MultiQueryExpander hữu ích khi một câu hỏi có thể được diễn đạt theo nhiều thuật ngữ hoặc nhiều góc nhìn. Tuy nhiên, số biến thể càng nhiều thì số lượt retrieval và lượng Document cần hợp nhất càng lớn.

Một chính sách ứng dụng nên có:

1. Số biến thể tối đa.
2. Quyết định có giữ query gốc hay không.
3. Loại trùng sau chuẩn hóa.
4. Giới hạn retrieval đồng thời.
5. Giới hạn số Document lấy từ mỗi query.
6. Giới hạn tổng Document sau hợp nhất.
7. Quy tắc xử lý khi một phần query hoặc retrieval thất bại.

Ví dụ cấu hình expander:

~~~java
MultiQueryExpander expander = MultiQueryExpander.builder()
    .chatClientBuilder(queryTransformChatClientBuilder)
    .numberOfQueries(3)
    .includeOriginal(true)
    .build();
~~~

Sau khi mở rộng, ứng dụng nên đo số query thực tế và loại các biến thể trùng nhau. Khi truy xuất nhiều query, có thể dùng DocumentJoiner để hợp nhất kết quả. Cần xử lý trùng Document và giới hạn tổng số bằng chứng đưa vào prompt.

Không nên tăng số query chỉ vì muốn tăng recall. Nếu các biến thể gần như giống nhau, chúng chỉ lặp lại cùng kết quả và tiêu tốn thêm tài nguyên. Đánh giá mức tăng Recall@k so với số lượt retrieval và chi phí bổ sung.

## Ước lượng chi phí và tải

Có thể ước lượng chi phí biến đổi theo các thành phần:

~~~text
Chi phí biến đổi =
  token đầu vào của các lần gọi transformer
  + token đầu ra của các lần gọi transformer
  + chi phí embedding query nếu có
  + chi phí các lượt retrieval
  + chi phí hợp nhất, rerank hoặc xử lý bổ sung
~~~

Với một request có nhiều biến thể, tổng số lượt retrieval tăng theo số query sau khi lọc trùng. Nếu mỗi request còn chạy song song, tải đỉnh lên vector store phụ thuộc số request đồng thời nhân với concurrency của từng request.

Ví dụ, nếu mỗi request cho phép tối đa bốn lượt retrieval đồng thời và hệ thống có 50 request cùng lúc, vector store có thể nhận tới 200 lượt retrieval đang chạy nếu không có giới hạn toàn cục. Đây là phép tính tải lý thuyết để minh họa; tải thực tế phụ thuộc thời điểm bắt đầu, giới hạn connection pool và cách scheduler hoạt động.

Để kiểm soát chi phí:

- Dùng transformer nhỏ hoặc rẻ hơn nếu chất lượng đủ cho nhiệm vụ rewrite.
- Chỉ bật transformation khi truy vấn có dấu hiệu cần hỗ trợ.
- Giới hạn độ dài lịch sử và đầu ra.
- Giới hạn số query expansion và số Document mỗi query.
- Loại biến thể trùng trước retrieval.
- Theo dõi chi phí theo tenant hoặc tính năng nếu cần phân bổ ngân sách.
- Đặt quota và rate limit để bảo vệ provider khi tải tăng đột biến.

## Quan sát độ trễ và chất lượng

Không nên chỉ đo thời gian toàn request. Hãy ghi nhận riêng từng giai đoạn để biết ngân sách bị tiêu thụ ở đâu:

| Tín hiệu | Ý nghĩa |
| --- | --- |
| Query input tokens | Độ dài câu hỏi và lịch sử trước biến đổi |
| Query output tokens | Độ dài kết quả transformer |
| Transformer call count | Số lần gọi LLM cho transformation |
| Expanded query count | Số biến thể sau khi loại trùng |
| Retrieval call count | Số lượt truy vấn vector store thực tế |
| Transformer latency | Thời gian từng transformer |
| Retrieval latency | Thời gian từng lượt retrieval và hợp nhất |
| Timeout/fallback rate | Tần suất bước biến đổi vượt thời gian hoặc phải dùng query gốc |
| Retrieval quality | Recall@k, Precision@k, MRR hoặc nDCG |
| End-to-end latency | Thời gian từ nhận câu hỏi đến khi trả lời |

Theo dõi p50, p95 và p99 thay vì chỉ dùng trung bình. Một transformer có trung bình 200 ms nhưng p99 lên đến vài giây vẫn có thể làm hỏng SLA. Cần xem cả tỷ lệ timeout, lỗi provider và mức độ giảm chất lượng khi fallback.

Khi thử nghiệm chính sách ngân sách, so sánh ít nhất:

- Query gốc không biến đổi.
- Query sau một transformer.
- Query sau chuỗi transformer.
- Query expansion với số biến thể khác nhau.

Đánh giá trên cùng tập câu hỏi và cùng tập bằng chứng mong đợi. Nếu chi phí hoặc độ trễ tăng nhưng retrieval không cải thiện đáng kể, nên giảm bớt bước biến đổi.

Không ghi toàn bộ lịch sử hội thoại hoặc query nhạy cảm vào metric label. Dùng trace ID, loại transformer, số token, số lượt gọi và thời gian xử lý; nội dung truy vấn chỉ được lưu khi có mục đích, quyền và chính sách lưu trữ phù hợp.

## Ví dụ chính sách ngân sách cho một endpoint RAG

Bảng dưới đây là cấu hình khởi đầu minh họa cho một endpoint hỏi đáp nội bộ. Các con số cần được điều chỉnh theo model, ngôn ngữ, SLA và tải thực tế.

| Hạng mục | Giới hạn minh họa |
| --- | ---: |
| Câu hỏi hiện tại | 256 token |
| Lịch sử đưa vào compression | 1.500 token |
| Đầu ra query transformer | 160 token |
| Transformer LLM mỗi request | Tối đa 1 |
| Query sau expansion | Tối đa 3 sau khi lọc trùng |
| Retrieval mỗi request | Tối đa 3 lượt |
| Retrieval đồng thời mỗi request | Tối đa 2 |
| Retry cho transformer | 0 hoặc 1 lần có điều kiện |
| Deadline cho biến đổi | 500 ms |
| Deadline retrieval | 600 ms |

Một request có thể áp dụng chính sách:

1. Kiểm tra query không vượt 256 token; nếu vượt, yêu cầu làm rõ hoặc rút gọn an toàn.
2. Nếu là câu hỏi tiếp nối, chạy compression trong tối đa 500 ms với lịch sử không quá 1.500 token.
3. Nếu transformer timeout hoặc trả kết quả không hợp lệ, dùng query gốc nếu nó vẫn đạt điều kiện.
4. Chỉ dùng expansion cho câu hỏi phức tạp; giới hạn tối đa ba query sau khi loại trùng.
5. Chạy tối đa hai retrieval đồng thời và không vượt quá ba lượt.
6. Hợp nhất Document, loại trùng và giới hạn context theo ngân sách token của Chat Model.
7. Ghi nhận latency, số token, số lượt gọi, tỷ lệ fallback và chất lượng retrieval.

Chính sách này tạo ra hành vi dễ dự đoán hơn khi tải tăng. Tuy nhiên, cần đánh giá trên dữ liệu thật: một kho tri thức có nhiều thuật ngữ đồng nghĩa có thể cần expansion, còn một kho có mã định danh chính xác có thể hoạt động tốt hơn với query gốc và tìm kiếm từ khóa.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Giới hạn bằng ký tự nhưng không đếm token | Vượt context hoặc cắt quá sớm | Dùng tokenizer của model, ký tự chỉ làm lớp bảo vệ sơ bộ |
| Cắt query ở giữa chuỗi | Mất phủ định, ID hoặc điều kiện | Rút gọn theo cấu trúc và kiểm tra các trường quan trọng |
| Gửi toàn bộ lịch sử vào transformer | Tăng token và độ trễ | Chọn lượt liên quan hoặc dùng compression có giới hạn |
| Luôn chạy mọi transformer | Tăng số lần gọi không cần thiết | Chọn transformer theo dấu hiệu của query |
| Expansion không giới hạn | Fan-out lớn và retrieval trùng lặp | Giới hạn biến thể, deduplicate và giới hạn concurrency |
| Retry không gắn deadline | Request kéo dài ngoài SLA | Giới hạn retry và chỉ retry khi còn ngân sách |
| Chỉ timeout Future mà không timeout HTTP | Request nền vẫn tiếp tục tiêu thụ tài nguyên | Cấu hình timeout ở provider client và lớp ứng dụng |
| Fallback không kiểm tra query gốc | Dùng đầu vào quá dài hoặc không hợp lệ | Xác thực query gốc trước khi tiếp tục |
| Không đo latency theo từng bước | Không xác định được điểm nghẽn | Ghi metric riêng cho transform, retrieval và generation |
| Chỉ tối ưu tốc độ | Có thể làm giảm recall và độ chính xác | Đo chất lượng retrieval cùng chi phí và độ trễ |

## Checklist triển khai

- [ ] Có ngân sách token riêng cho query, history và transformer output.
- [ ] Dùng tokenizer phù hợp với embedding/chat model khi có thể.
- [ ] Không cắt mất phủ định, số liệu, ID, thời gian hoặc điều kiện.
- [ ] Chỉ chạy transformer khi truy vấn thực sự cần.
- [ ] Giới hạn số lần gọi LLM và số biến thể query.
- [ ] Loại query trùng trước khi gọi retriever.
- [ ] Giới hạn số retrieval và concurrency theo request lẫn toàn hệ thống.
- [ ] Có deadline tổng thể và timeout cho từng provider call.
- [ ] Retry hữu hạn, có backoff và không vượt deadline.
- [ ] Có fallback an toàn khi transformer timeout hoặc trả kết quả sai định dạng.
- [ ] Đặt temperature thấp cho model dùng query transformation.
- [ ] Theo dõi token, call count, fan-out, latency, timeout và fallback rate.
- [ ] Đánh giá Recall@k, Precision@k và chất lượng câu trả lời sau mỗi thay đổi.
- [ ] Không ghi lịch sử hoặc query nhạy cảm vào log ngoài chính sách.

## Ghi nhớ

Query transformation cải thiện khả năng truy xuất nhưng tiêu tốn token, số lần gọi mô hình và thời gian. Cần đặt ba ngân sách rõ ràng: giới hạn độ dài câu hỏi/lịch sử/đầu ra; giới hạn số transformer, số biến thể và lượt retrieval; deadline cho từng bước và toàn request.

Trong Spring AI, QueryTransformer có thể được gắn vào RetrievalAugmentationAdvisor; CompressionQueryTransformer, RewriteQueryTransformer và TranslationQueryTransformer giải quyết các nhu cầu khác nhau. MultiQueryExpander mở rộng một query thành nhiều biến thể nên cần giới hạn fan-out, loại trùng và giới hạn concurrency. Hãy chọn transformation theo tình huống, kiểm tra đầu ra, fallback về query gốc khi phù hợp và đo đồng thời chất lượng retrieval, chi phí cùng p95/p99 latency.

## Tài liệu tham khảo

- [Spring AI Reference: Retrieval Augmented Generation – Query Transformation and Expansion](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API: QueryTransformer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/QueryTransformer.html)
- [Spring AI API: RewriteQueryTransformer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/RewriteQueryTransformer.html)
