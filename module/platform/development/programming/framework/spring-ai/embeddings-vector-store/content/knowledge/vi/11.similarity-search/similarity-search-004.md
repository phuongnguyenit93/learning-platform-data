# Dùng similarityThreshold và xử lý trường hợp không có kết quả

Tìm kiếm vector thường trả về những tài liệu gần với câu hỏi nhất, nhưng “gần nhất” không đồng nghĩa với “đủ liên quan để sử dụng”. Ngay cả khi kho vector không có tài liệu phù hợp, thuật toán vẫn có thể xếp hạng một vài vector đứng đầu. Nếu ứng dụng luôn dùng các kết quả đó để tạo câu trả lời, hệ thống có thể đưa nội dung lạc đề vào ngữ cảnh và khiến mô hình ngôn ngữ suy diễn.

Spring AI cung cấp tham số **similarityThreshold** trong SearchRequest để giới hạn mức tương đồng tối thiểu của kết quả. Ứng dụng cần chọn ngưỡng dựa trên dữ liệu và mô hình thực tế, đồng thời xử lý rõ ràng khi truy vấn không trả về tài liệu nào. Một luồng tìm kiếm tốt phải phân biệt được truy vấn hợp lệ nhưng không có nội dung phù hợp, truy vấn quá hẹp, lỗi ingest và lỗi kết nối backend.

## 1. Vì sao cần ngưỡng tương đồng?

Giả sử kho tri thức có các đoạn:

- “Khách hàng có thể yêu cầu hoàn tiền trong vòng bảy ngày kể từ khi nhận hàng.”
- “Sản phẩm bị lỗi được tiếp nhận để kiểm tra và đổi mới theo điều kiện bảo hành.”
- “Đơn hàng được giao đến địa chỉ đã xác nhận trong thời gian dự kiến.”

Người dùng hỏi: “Tôi muốn lấy lại tiền sau khi mua hàng.”

Tìm kiếm vector có thể xếp đoạn về hoàn tiền lên đầu vì cách diễn đạt gần nghĩa. Nhưng nếu người dùng hỏi “Có chỗ gửi xe máy qua đêm không?” và kho chỉ chứa chính sách hoàn tiền, bảo hành và giao hàng, vector store vẫn có thể trả về một đoạn có điểm cao nhất trong tập dữ liệu. Đoạn đó chỉ là kết quả gần nhất tương đối, không nhất thiết liên quan đến câu hỏi.

Ngưỡng tương đồng giúp loại những kết quả không đạt mức phù hợp tối thiểu. Nếu không có kết quả vượt ngưỡng, ứng dụng có thể thông báo rằng kho tri thức chưa có thông tin phù hợp, yêu cầu người dùng làm rõ hoặc chuyển sang một phương thức tìm kiếm khác.

## 2. similarityThreshold là gì?

**similarityThreshold** là giá trị tối thiểu mà kết quả tìm kiếm phải đạt theo cách đánh giá tương đồng của vector store. Khi xây dựng SearchRequest, ứng dụng có thể chỉ định ngưỡng cùng câu truy vấn và số lượng kết quả tối đa.

Ví dụ với Spring AI:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Tôi có thể yêu cầu hoàn tiền trong bao lâu?")
    .topK(5)
    .similarityThreshold(0.72)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Ví dụ sử dụng 0.72 làm ngưỡng minh họa, không phải giá trị phù hợp cho mọi mô hình. Cú pháp builder cần khớp phiên bản Spring AI mà dự án sử dụng.

Trong nhiều tích hợp Spring AI, ngưỡng được biểu diễn trên thang điểm từ 0 đến 1, với giá trị lớn hơn biểu thị yêu cầu tương đồng cao hơn. Tuy nhiên, cách backend tính, chuẩn hóa hoặc chuyển đổi điểm có thể khác nhau. Hãy kiểm tra tài liệu và implementation của vector store đang dùng trước khi diễn giải một giá trị cụ thể.

### 2.1. Ngưỡng không phải xác suất đúng

Điểm tương đồng 0.8 không có nghĩa là tài liệu đúng 80%, cũng không có nghĩa mô hình chắc chắn trả lời chính xác. Đây là điểm dùng để xếp hạng hoặc lọc vector theo một phép đo nhất định.

Ngưỡng chỉ giúp kiểm soát mức liên quan của các ứng viên. Nó không xác minh nội dung là đúng, còn hiệu lực, đủ điều kiện áp dụng hay có thẩm quyền. Ví dụ, hai chính sách có câu chữ gần nhau nhưng áp dụng cho hai nhóm khách hàng khác nhau vẫn có thể có điểm tương đồng cao. Ứng dụng phải kết hợp metadata, phạm vi truy cập và kiểm tra nội dung khi nghiệp vụ yêu cầu.

### 2.2. Phân biệt topK và similarityThreshold

Hai tham số giải quyết hai mục tiêu khác nhau:

| Tham số | Vai trò | Tác động |
|---|---|---|
| topK | Giới hạn số kết quả tối đa được trả về | Giảm hoặc tăng số ứng viên |
| similarityThreshold | Đặt mức tương đồng tối thiểu | Loại kết quả không đạt ngưỡng |

Ví dụ, topK bằng 5 và threshold bằng 0.72 có nghĩa ứng dụng muốn nhận tối đa năm kết quả đạt điều kiện tương đồng. Có thể chỉ nhận ba kết quả hoặc danh sách rỗng nếu không đủ ứng viên đạt ngưỡng.

Tăng topK không thay thế việc đặt ngưỡng. Nếu topK quá lớn mà không có ngưỡng phù hợp, nhiều đoạn lạc đề có thể được đưa vào ngữ cảnh. Ngược lại, threshold quá cao có thể làm mất các tài liệu liên quan nhưng có cách diễn đạt khác câu hỏi.

## 3. Chọn ngưỡng thấp hay cao?

Ngưỡng thấp cho phép nhiều kết quả đi qua, thường giúp tăng khả năng tìm được tài liệu liên quan nhưng cũng có thể đưa thêm nội dung nhiễu. Ngưỡng cao yêu cầu kết quả gần hơn, thường giúp giảm kết quả lạc đề nhưng có thể bỏ sót tài liệu hữu ích.

| Thiết lập | Ưu điểm | Rủi ro |
|---|---|---|
| Ngưỡng thấp | Bao phủ nhiều ứng viên, giảm nguy cơ bỏ sót | Có thể nhận nhiều nội dung không liên quan |
| Ngưỡng cao | Kết quả thường tập trung hơn | Có thể trả danh sách rỗng dù kho có nội dung liên quan |
| Ngưỡng trung gian | Cân bằng ban đầu giữa độ bao phủ và độ chính xác | Vẫn cần hiệu chỉnh theo dữ liệu thực tế |

Không nên chọn ngưỡng chỉ bằng cảm giác hoặc lấy nguyên giá trị từ ví dụ trên mạng. Điểm số thay đổi theo embedding model, loại dữ liệu, ngôn ngữ, cách chunking, phép đo và backend. Ngưỡng tốt với bộ câu hỏi tiếng Anh có thể không phù hợp với kho tài liệu tiếng Việt.

## 4. Cấu hình SearchRequest trong Spring AI

Một truy vấn thường xác định câu hỏi, số kết quả tối đa, ngưỡng và điều kiện lọc metadata:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(5)
    .similarityThreshold(0.72)
    .filterExpression("tenantId == 'tenant-a'")
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

Trong ví dụ, filterExpression giới hạn phạm vi dữ liệu theo tenant. Biểu thức và tập toán tử được hỗ trợ phụ thuộc phiên bản Spring AI và backend. Điều kiện tenant phải được tạo từ danh tính đã xác thực ở phía máy chủ, không nhận trực tiếp giá trị quyền truy cập do client tự gửi.

Một số lưu ý khi cấu hình:

- Câu truy vấn không được null hoặc chỉ chứa khoảng trắng.
- topK phải phù hợp với giới hạn và mục đích sử dụng.
- similarityThreshold cần được cấu hình theo kết quả đánh giá.
- Filter phải giới hạn đúng tập tài liệu mà người dùng được phép truy cập.
- Model tạo embedding cho truy vấn phải tương thích với model đã dùng khi lưu tài liệu.

Nếu backend không hỗ trợ đầy đủ một tham số hoặc triển khai nó theo cách riêng, kiểm tra tài liệu implementation. Không giả định tất cả VectorStore có cùng hành vi chỉ vì đều nhận một SearchRequest.

## 5. Xử lý danh sách rỗng một cách có chủ đích

Khi gọi similaritySearch, ứng dụng cần kiểm tra danh sách kết quả trước khi chuyển tài liệu sang bước RAG hoặc hiển thị cho người dùng.

Ví dụ:

~~~java
public SearchResult search(String question) {
    if (question == null || question.isBlank()) {
        return SearchResult.invalidQuery();
    }

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.72)
        .build();

    List<Document> documents = vectorStore.similaritySearch(request);

    if (documents == null || documents.isEmpty()) {
        return SearchResult.noRelevantDocuments();
    }

    return SearchResult.found(documents);
}
~~~

**SearchResult** là kiểu kết quả do ứng dụng định nghĩa để phân biệt truy vấn không hợp lệ, không có tài liệu phù hợp và tìm thấy tài liệu. Đây không phải lớp có sẵn của Spring AI.

Không nên xử lý danh sách rỗng bằng cách tự động tạo câu trả lời từ kiến thức chung của mô hình nếu yêu cầu nghiệp vụ là chỉ trả lời dựa trên kho tri thức. Trong RAG, danh sách rỗng thường phải dừng bước tạo câu trả lời có căn cứ từ tài liệu, hoặc chuyển sang một luồng được phép sử dụng nguồn khác.

## 6. Vì sao có thể không có kết quả?

Danh sách rỗng không phải lúc nào cũng có cùng một nguyên nhân. Cần phân loại trước khi quyết định giảm ngưỡng hoặc yêu cầu người dùng hỏi lại.

| Nguyên nhân | Dấu hiệu | Hướng kiểm tra |
|---|---|---|
| Ngưỡng quá cao | Có ứng viên gần nhất nhưng không ứng viên nào đạt ngưỡng | Thử ngưỡng thấp hơn trên tập đánh giá |
| Kho chưa có dữ liệu phù hợp | Tìm kiếm không có ứng viên liên quan | Kiểm tra nguồn đã ingest và phạm vi tri thức |
| Filter quá hẹp | Bỏ filter hoặc dùng filter thử nghiệm thì có kết quả | Kiểm tra tenant, documentType, language và trạng thái |
| topK hoặc giới hạn backend | Số ứng viên bị hạn chế hoặc truy vấn không trả đủ kết quả | Kiểm tra tham số và giới hạn của backend |
| Chunking không phù hợp | Nội dung có trong nguồn nhưng chunk thiếu tiêu đề hoặc ngữ cảnh | Kiểm tra chunk và metadata đã lưu |
| Model không tương thích | Vector truy vấn và vector tài liệu không cùng không gian embedding | Kiểm tra model, phiên bản và số chiều |
| Dữ liệu chưa được ghi | Tài liệu nguồn tồn tại nhưng vector store không có chunk | Kiểm tra trạng thái ingest và số bản ghi |
| Câu hỏi mơ hồ hoặc sai ngôn ngữ | Cách diễn đạt không gần nội dung được lưu | Yêu cầu làm rõ hoặc thử truy vấn được chuẩn hóa |
| Lỗi backend hoặc kết nối | Có exception, timeout hoặc lỗi dịch vụ | Xử lý như lỗi kỹ thuật, không coi là không có tài liệu |

Phân biệt kết quả rỗng với lỗi. Nếu database không kết nối được hoặc provider gặp lỗi, không được trả thông báo “không tìm thấy tài liệu” như thể truy vấn đã chạy thành công.

## 7. Chiến lược xử lý khi không có tài liệu phù hợp

Một ứng dụng có thể chọn một hoặc kết hợp nhiều cách sau, tùy nghiệp vụ:

### 7.1. Thông báo rõ giới hạn tri thức

Nếu kho không có nội dung đạt ngưỡng, trả lời ngắn gọn rằng hệ thống chưa tìm thấy tài liệu đủ liên quan. Có thể hướng dẫn người dùng cung cấp tên sản phẩm, mã tài liệu, thời gian hoặc thuật ngữ cụ thể hơn.

Ví dụ:

~~~text
Hiện chưa tìm thấy tài liệu đủ liên quan để trả lời câu hỏi này.
Bạn có thể bổ sung tên sản phẩm hoặc mô tả rõ trường hợp cần tra cứu.
~~~

Thông báo không nên khẳng định rằng thông tin không tồn tại ở mọi nơi. Nó chỉ phản ánh phạm vi kho dữ liệu và cấu hình tìm kiếm hiện tại.

### 7.2. Yêu cầu người dùng làm rõ

Nếu câu hỏi quá ngắn hoặc có nhiều nghĩa, yêu cầu thêm một chi tiết có ích. Ví dụ, “thời hạn là bao lâu?” cần biết người dùng hỏi thời hạn hoàn tiền, bảo hành hay giao hàng.

Không nên tự mở rộng câu hỏi bằng cách đoán thông tin nhạy cảm hoặc tự chọn một chủ đề không có căn cứ. Nếu ứng dụng có thể nhận biết các cách hiểu khác nhau, hiển thị một câu hỏi làm rõ ngắn.

### 7.3. Thử lại với ngưỡng thấp hơn có kiểm soát

Trong một số hệ thống, có thể thực hiện lượt tìm kiếm thứ hai với ngưỡng thấp hơn và ghi rõ đây là kết quả có mức tin cậy thấp hơn. Ví dụ, lượt đầu dùng 0.75; nếu không có kết quả, lượt sau thử 0.65 trên cùng phạm vi filter.

Không giảm ngưỡng vô hạn hoặc tự động bỏ điều kiện phân quyền để ép có kết quả. Nếu lượt hai tìm được tài liệu, ứng dụng vẫn cần kiểm tra xem nội dung có thực sự liên quan trước khi đưa vào câu trả lời.

### 7.4. Kết hợp tìm kiếm từ khóa hoặc tìm kiếm lai

Vector search có thể bỏ lỡ mã định danh, tên riêng, số hiệu điều khoản hoặc cụm từ chính xác. Nếu người dùng tìm bằng mã sản phẩm hoặc tên class, tìm kiếm từ khóa có thể bổ sung ứng viên.

Tìm kiếm lai kết hợp kết quả vector và kết quả từ khóa, sau đó hợp nhất và xếp hạng. Cần loại trùng theo ID, giữ nguồn và đánh giá cách xếp hạng trên tập truy vấn mẫu.

### 7.5. Chuyển sang nguồn tri thức khác khi được phép

Một số ứng dụng có thể tìm trong kho dữ liệu khác hoặc gọi dịch vụ nghiệp vụ. Chỉ thực hiện khi nguồn đó nằm trong phạm vi được phép và có chính sách bảo mật phù hợp. Không âm thầm chuyển dữ liệu người dùng tới dịch vụ ngoài phạm vi đã cấu hình.

## 8. Ví dụ triển khai lượt tìm kiếm dự phòng

Có thể biểu diễn các lượt tìm kiếm bằng cấu hình riêng để dễ hiệu chỉnh:

~~~java
public List<Document> searchWithFallback(String question) {
    List<Document> results = searchAtThreshold(question, 0.75, 5);

    if (!results.isEmpty()) {
        return results;
    }

    return searchAtThreshold(question, 0.65, 8);
}

private List<Document> searchAtThreshold(
        String question,
        double threshold,
        int topK) {

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(topK)
        .similarityThreshold(threshold)
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

Đây là ví dụ minh họa chính sách hai lượt, không phải cấu hình mặc định được khuyến nghị. Trong ứng dụng thật, hai ngưỡng phải được xác định bằng đánh giá thực nghiệm. Filter quyền truy cập và điều kiện tenant cần được truyền nhất quán vào cả hai lượt. Nếu lượt hai có kết quả, nên gắn trạng thái fallback vào SearchResult để bước sau có thể áp dụng kiểm tra chặt hơn hoặc yêu cầu xác nhận.

Nếu vector store có lỗi kỹ thuật, không nên bắt lỗi rồi coi như danh sách rỗng để kích hoạt fallback. Hãy phân biệt exception do kết nối, xác thực, timeout hoặc quota với trường hợp tìm kiếm thành công nhưng không có tài liệu phù hợp.

## 9. Đánh giá và hiệu chỉnh threshold

Để chọn ngưỡng, cần có tập câu hỏi đại diện cho cách người dùng thực sự tìm kiếm. Mỗi câu hỏi nên có một hoặc nhiều tài liệu liên quan đã được xác định trước.

Một quy trình đánh giá:

1. Thu thập câu hỏi thật hoặc câu hỏi mô phỏng theo nhóm nghiệp vụ.
2. Gắn nhãn tài liệu liên quan cho từng câu hỏi.
3. Chạy tìm kiếm với nhiều ngưỡng và topK khác nhau.
4. Ghi lại tài liệu được trả về, thứ hạng và trường hợp không có kết quả.
5. Đo tỷ lệ tìm được tài liệu liên quan, tỷ lệ kết quả không liên quan và độ trễ.
6. Chọn ngưỡng phù hợp với mức rủi ro của nghiệp vụ.
7. Đánh giá lại khi thay embedding model, chunking, dữ liệu hoặc backend.

Các chỉ số có thể sử dụng:

| Chỉ số | Ý nghĩa |
|---|---|
| Precision@k | Tỷ lệ kết quả trong top-k thực sự liên quan |
| Recall@k | Tỷ lệ tài liệu liên quan được tìm thấy trong top-k |
| Hit Rate@k | Tỷ lệ câu hỏi có ít nhất một tài liệu liên quan trong top-k |
| MRR | Đánh giá vị trí của kết quả liên quan đầu tiên |
| nDCG@k | Đánh giá chất lượng thứ hạng khi có mức độ liên quan khác nhau |
| Empty-result rate | Tỷ lệ truy vấn không có kết quả vượt ngưỡng |
| Latency | Thời gian hoàn thành tìm kiếm |

Ngưỡng cao thường làm precision tăng và recall giảm; ngưỡng thấp thường làm recall tăng nhưng precision có thể giảm. Đây là xu hướng cần đo trên dữ liệu thực tế, không phải quy luật bảo đảm cho mọi hệ thống.

### 9.1. Chọn ngưỡng theo mức rủi ro

Với kho tri thức hỗ trợ tra cứu thông thường, có thể ưu tiên khả năng tìm đủ ứng viên rồi kiểm tra nội dung ở bước sau. Với chính sách tài chính, pháp lý hoặc quy trình vận hành quan trọng, cần thận trọng hơn với kết quả gần nghĩa nhưng sai phạm vi. Ngưỡng phù hợp phụ thuộc hậu quả của việc đưa một tài liệu sai vào ngữ cảnh.

Không nên dùng một threshold duy nhất cho mọi loại câu hỏi nếu chúng có phân bố điểm và mức rủi ro khác nhau. Có thể đánh giá riêng theo loại tài liệu, ngôn ngữ hoặc nhóm truy vấn, miễn là việc phân loại không làm suy yếu quyền truy cập.

## 10. Theo dõi truy vấn không có kết quả

Log tìm kiếm giúp nhận biết vì sao hệ thống thường xuyên không tìm được nội dung:

- Loại truy vấn hoặc mã truy vấn đã ẩn danh.
- Model và phiên bản embedding.
- Threshold, topK và filter đã áp dụng.
- Thời gian xử lý và trạng thái backend.
- Số ứng viên được trả về.
- Lý do kết thúc: danh sách rỗng, lỗi kỹ thuật hay bị loại bởi chính sách.
- Lượt fallback có chạy hay không và kết quả của lượt đó.

Không ghi toàn bộ câu hỏi hoặc nội dung tài liệu nhạy cảm vào log nếu không cần thiết. Có thể dùng ID truy vấn, hash, phân loại câu hỏi và số liệu tổng hợp theo chính sách lưu giữ.

Theo dõi empty-result rate theo thời gian và theo nhóm tài liệu. Tỷ lệ tăng đột ngột có thể báo hiệu ingest thất bại, filter thay đổi, model bị đổi hoặc ngưỡng vừa được nâng lên. Tỷ lệ quá thấp cũng cần xem xét vì có thể ứng dụng đang nhận cả những kết quả không liên quan.

## 11. Những lỗi cần tránh

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi threshold là xác suất đúng | Đánh giá quá mức độ tin cậy | Hiệu chỉnh bằng tập truy vấn có nhãn |
| Dùng một ngưỡng cho mọi model và backend | Chất lượng thay đổi khi chuyển hệ thống | Đánh giá lại sau mỗi thay đổi |
| Tự động hạ threshold liên tục | Kết quả nhiễu được đưa vào RAG | Giới hạn số lượt và mức fallback |
| Bỏ filter khi không có kết quả | Có thể lộ dữ liệu ngoài phạm vi | Giữ nguyên điều kiện phân quyền |
| Coi lỗi backend là kết quả rỗng | Che giấu sự cố vận hành | Phân biệt exception với kết quả không khớp |
| Luôn gọi LLM khi danh sách rỗng | Câu trả lời có thể không có căn cứ | Dừng RAG hoặc chuyển sang luồng được phép |
| Chỉ tăng topK để tìm thêm nội dung | Có thể thêm nhiều kết quả lạc đề | Hiệu chỉnh topK và threshold cùng nhau |
| Không ghi nhận truy vấn rỗng | Khó tìm nguyên nhân chất lượng thấp | Theo dõi empty-result rate và nguyên nhân |

## 12. Quy trình xử lý tìm kiếm tương đồng

Luồng xử lý có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A["Nhận câu hỏi"] --> B["Kiểm tra truy vấn"]
    B --> C["Tạo SearchRequest với topK, threshold và filter"]
    C --> D["VectorStore similaritySearch"]
    D --> E{"Có tài liệu đạt điều kiện?"}
    E -->|Có| F["Kiểm tra phạm vi và nội dung"]
    F --> G["Đưa tài liệu phù hợp vào RAG"]
    E -->|Không| H{"Có chính sách fallback?"}
    H -->|Có| I["Thử ngưỡng thấp hơn hoặc tìm kiếm lai"]
    I --> J{"Có kết quả phù hợp?"}
    J -->|Có| F
    J -->|Không| K["Yêu cầu làm rõ hoặc thông báo chưa có dữ liệu"]
    H -->|Không| K
    D -->|Lỗi kỹ thuật| L["Ghi nhận lỗi và xử lý sự cố"]
~~~

Ở bước kiểm tra nội dung, ứng dụng cần xác nhận tài liệu đúng tenant, đúng phiên bản và đúng phạm vi nghiệp vụ. Threshold chỉ là một điều kiện của truy xuất, không thay thế kiểm tra này.

## 13. Nguyên tắc áp dụng với Spring AI

Khi dùng similarityThreshold và xử lý trường hợp không có kết quả, hãy áp dụng các nguyên tắc sau:

1. Dùng similarityThreshold để loại ứng viên không đạt mức tương đồng tối thiểu.
2. Hiểu topK là số kết quả tối đa và threshold là điều kiện lọc; hiệu chỉnh cả hai.
3. Không diễn giải điểm tương đồng thành xác suất đúng.
4. Xác minh cách từng backend tính và áp dụng threshold.
5. Kiểm tra danh sách rỗng trước khi gọi mô hình ngôn ngữ.
6. Phân biệt truy vấn không có tài liệu phù hợp với lỗi kỹ thuật.
7. Nếu fallback, giới hạn số lượt, giữ nguyên filter phân quyền và đánh dấu kết quả fallback.
8. Yêu cầu làm rõ hoặc thông báo giới hạn kho tri thức khi không tìm thấy tài liệu phù hợp.
9. Dùng tìm kiếm từ khóa hoặc hybrid search khi cần khớp mã và tên chính xác.
10. Đánh giá threshold trên tập truy vấn có nhãn và theo dõi empty-result rate.

Trong Spring AI, SearchRequest giúp đặt ngưỡng và giới hạn kết quả cho VectorStore. Khi ứng dụng xử lý đúng trường hợp danh sách rỗng, người dùng nhận được phản hồi trung thực về phạm vi tri thức hiện có và mô hình ngôn ngữ chỉ sử dụng những tài liệu đã qua bước truy xuất phù hợp.
