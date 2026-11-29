# Phân biệt kiến thức trong trọng số với dữ liệu được truy xuất

## Vì sao cần phân biệt hai loại kiến thức?

Một mô hình ngôn ngữ có thể trả lời câu hỏi về Java, giải thích một khái niệm quen thuộc hoặc viết một đoạn mã dựa trên những mẫu mà nó đã học trong quá trình huấn luyện. Nhưng khi được hỏi về chính sách nghỉ phép vừa thay đổi của công ty, phiên bản API nội bộ mới phát hành hoặc trạng thái của một đơn hàng, mô hình cần thông tin từ nguồn dữ liệu hiện hành.

Hai tình huống này dựa trên hai nguồn tri thức khác nhau:

- **Kiến thức trong trọng số (parametric knowledge)** là những mẫu và mối liên hệ mà mô hình đã học, được mã hóa phân tán trong các tham số của nó.
- **Dữ liệu được truy xuất (retrieved knowledge)** là nội dung lấy từ nguồn bên ngoài tại thời điểm xử lý câu hỏi, sau đó được đưa vào ngữ cảnh để mô hình sử dụng.

Retrieval-Augmented Generation (RAG) kết hợp hai nguồn này. Mô hình ngôn ngữ đảm nhiệm việc hiểu câu hỏi và diễn đạt câu trả lời; hệ thống truy xuất cung cấp bằng chứng phù hợp từ tài liệu hoặc kho dữ liệu mà ứng dụng quản lý.

## Kiến thức trong trọng số của mô hình

Trong giai đoạn huấn luyện, mô hình xử lý lượng lớn văn bản và điều chỉnh các tham số để dự đoán token tiếp theo. Qua quá trình đó, mô hình hình thành các biểu diễn về ngôn ngữ, khái niệm, quan hệ và nhiều thông tin đã xuất hiện trong dữ liệu huấn luyện. Những gì mô hình có thể vận dụng từ các tham số này thường được gọi là kiến thức trong trọng số.

Đặc điểm của nguồn kiến thức này:

- **Được tích lũy trước khi suy luận:** mô hình sử dụng những gì đã học khi được huấn luyện hoặc tinh chỉnh. Một lời nhắc thông thường không làm thay đổi các trọng số đó.
- **Được lưu trữ phân tán:** kiến thức không nằm trong một bảng dữ liệu có thể truy vấn theo khóa. Một khái niệm có thể được biểu diễn qua nhiều tham số và mối liên hệ.
- **Khó truy nguyên nguồn:** mô hình thường không thể chỉ ra chính xác tài liệu huấn luyện nào đã tạo nên một câu trả lời.
- **Không tự cập nhật theo sự kiện mới:** muốn thay đổi kiến thức đã học cần một quy trình cập nhật mô hình phù hợp, chẳng hạn huấn luyện hoặc tinh chỉnh lại. Việc này có chi phí và quy trình kiểm soát riêng.
- **Có thể tạo câu trả lời nghe hợp lý nhưng sai:** mô hình sinh nội dung dựa trên các mẫu đã học, không thực hiện tra cứu cơ sở dữ liệu cho từng phát biểu.

Ví dụ, mô hình có thể giải thích ý nghĩa của HTTP, cách hoạt động của dependency injection hoặc cú pháp Java phổ biến mà không cần ứng dụng gửi kèm tài liệu giải thích ở mỗi lượt hỏi. Tuy nhiên, không nên mặc định rằng mô hình biết chính xác phiên bản thư viện mới nhất hoặc quy định riêng của một tổ chức.

Kiến thức trong trọng số cũng không đồng nghĩa với một bản sao đầy đủ, chính xác của dữ liệu huấn luyện. Mô hình có thể không nhớ một chi tiết đã từng xuất hiện, có thể kết hợp thông tin theo cách không chính xác và không cung cấp được bằng chứng cho từng kết luận.

## Dữ liệu được truy xuất từ nguồn bên ngoài

Dữ liệu được truy xuất tồn tại ngoài trọng số của mô hình, trong các nguồn do ứng dụng hoặc tổ chức quản lý. Nguồn đó có thể là tài liệu hướng dẫn, quy trình nghiệp vụ, trang wiki, hợp đồng, cơ sở tri thức hoặc bản ghi được lấy từ một hệ thống khác.

Trong một hệ thống RAG điển hình, dữ liệu được chuẩn bị trước khi người dùng đặt câu hỏi:

1. **Nạp dữ liệu:** đọc tài liệu từ nguồn được cho phép, trích xuất văn bản và metadata như tên tài liệu, phiên bản, bộ phận sở hữu hoặc quyền truy cập.
2. **Chia nhỏ tài liệu:** tách nội dung thành các đoạn (chunk) có kích thước phù hợp. Mỗi đoạn cần giữ đủ ngữ cảnh để có thể hiểu khi được truy xuất riêng.
3. **Tạo embedding:** chuyển nội dung mỗi đoạn thành vector biểu diễn ngữ nghĩa bằng mô hình embedding.
4. **Lưu trữ:** lưu vector cùng nội dung hoặc tham chiếu đến nội dung và metadata trong vector store.

Khi có câu hỏi, ứng dụng tạo embedding cho câu hỏi, tìm những đoạn có độ tương đồng phù hợp, có thể kết hợp lọc metadata hoặc tìm kiếm từ khóa, rồi đưa các đoạn được chọn vào prompt gửi cho mô hình ngôn ngữ. Mô hình sử dụng ngữ cảnh đó để tạo câu trả lời.

Vector embedding không phải là bản thân tài liệu và cũng không phải một mô hình ngôn ngữ thu nhỏ. Nó là biểu diễn số phục vụ việc tìm kiếm các nội dung có liên quan về mặt ngữ nghĩa. Muốn kiểm tra bằng chứng, ứng dụng vẫn cần truy cập nội dung gốc hoặc phần văn bản đã được lưu cùng vector.

Vì dữ liệu nằm ngoài trọng số, tổ chức có thể cập nhật tài liệu, nạp lại các phần thay đổi và lập chỉ mục lại mà không cần huấn luyện lại mô hình ngôn ngữ. Cách cập nhật cụ thể phụ thuộc vào nguồn dữ liệu, chiến lược đồng bộ và vector store.

## So sánh hai nguồn tri thức

| Tiêu chí | Kiến thức trong trọng số | Dữ liệu được truy xuất |
|---|---|---|
| Vị trí lưu trữ | Trong các tham số của mô hình | Trong tài liệu, cơ sở dữ liệu, chỉ mục hoặc hệ thống bên ngoài |
| Thời điểm có được | Chủ yếu trong huấn luyện và tinh chỉnh | Được nạp trước và truy xuất khi xử lý câu hỏi |
| Cập nhật | Thường cần cập nhật hoặc thay mô hình | Có thể cập nhật nguồn, đồng bộ và lập chỉ mục lại |
| Truy nguyên | Khó xác định nguồn cụ thể | Có thể giữ metadata, định danh tài liệu và vị trí đoạn trích |
| Phạm vi phù hợp | Kiến thức nền, ngôn ngữ, mẫu lập luận đã học | Thông tin nội bộ, chuyên biệt, thay đổi thường xuyên hoặc cần bằng chứng |
| Giới hạn | Có thể thiếu, lỗi thời hoặc được diễn đạt sai | Có thể không tìm thấy, tìm nhầm, thiếu ngữ cảnh hoặc lấy từ nguồn kém chất lượng |
| Chi phí vận hành | Chi phí huấn luyện/cập nhật mô hình và suy luận | Chi phí nạp dữ liệu, embedding, lưu trữ, tìm kiếm và suy luận |

Hai nguồn này bổ sung cho nhau. Truy xuất tài liệu không thay thế khả năng hiểu ngôn ngữ và tổng hợp của mô hình; kiến thức trong trọng số cũng không thay thế được nguồn dữ liệu nghiệp vụ cần cập nhật và kiểm chứng.

## Hai nguồn tri thức phối hợp trong Spring AI RAG như thế nào?

Trong ứng dụng Spring AI, có thể xem RAG là một pipeline nằm giữa câu hỏi của người dùng và lời gọi mô hình. Các thành phần thường gặp gồm:

- **Document và bộ nạp dữ liệu:** biểu diễn nội dung cùng metadata, đồng thời đọc dữ liệu từ các nguồn được hỗ trợ.
- **Text splitter:** chia tài liệu thành những đoạn có thể truy xuất độc lập.
- **EmbeddingModel:** tạo vector cho các đoạn tài liệu và câu hỏi.
- **VectorStore:** lưu trữ vector, nội dung và metadata; thực hiện tìm kiếm tương đồng.
- **ChatModel hoặc ChatClient:** nhận câu hỏi cùng ngữ cảnh đã truy xuất và sinh câu trả lời.

Luồng xử lý có thể hình dung như sau:

```mermaid
flowchart TD
    A[Kho tài liệu bên ngoài] --> B[Nạp và chuẩn hóa]
    B --> C[Chia thành các chunk]
    C --> D[EmbeddingModel]
    D --> E[(VectorStore)]
    U[Câu hỏi người dùng] --> Q[Embedding câu hỏi]
    Q --> E
    E --> R[Chọn đoạn liên quan và metadata]
    R --> P[Tạo prompt có ngữ cảnh]
    U --> P
    P --> M[ChatModel]
    M --> O[Câu trả lời và dẫn nguồn]
```

Ở bước suy luận, mô hình vẫn dùng kiến thức trong trọng số để hiểu câu hỏi, kết nối các ý và tạo câu trả lời. Các đoạn được truy xuất bổ sung dữ kiện cụ thể mà ứng dụng muốn mô hình căn cứ vào. Việc đưa đoạn văn vào prompt chỉ bổ sung ngữ cảnh cho lượt gọi hiện tại; nó không ghi nội dung đó vào trọng số mô hình.

Ví dụ dưới đây minh họa cách yêu cầu `VectorStore` tìm các đoạn liên quan bằng Spring AI. Tên API và tùy chọn có thể thay đổi theo phiên bản Spring AI mà dự án sử dụng.

```java
SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.70)
        .build();

List<Document> retrievedDocuments = vectorStore.similaritySearch(request);
```

Kết quả `retrievedDocuments` là dữ liệu ứng dụng có thể dùng để xây dựng phần ngữ cảnh cho prompt. Trong một triển khai hoàn chỉnh, ứng dụng cần giữ metadata nguồn, áp dụng bộ lọc quyền truy cập trước khi cung cấp nội dung cho mô hình, giới hạn lượng ngữ cảnh và yêu cầu mô hình phân biệt thông tin có bằng chứng với phần chưa đủ căn cứ.

## Ví dụ: kiến thức Java và quy định nội bộ

Giả sử người dùng hỏi: “Dịch vụ thanh toán của công ty yêu cầu thời hạn lưu log giao dịch là bao lâu, và nên cấu hình điều này ở đâu trong Spring Boot?”

Mô hình có thể dùng kiến thức trong trọng số để giải thích cấu hình logging của Spring Boot, các mức log hoặc cách quản lý cấu hình theo môi trường. Nhưng thời hạn lưu log là quy định nội bộ. Nếu ứng dụng không truy xuất được chính sách hiện hành, mô hình không có cơ sở đáng tin cậy để khẳng định con số cụ thể.

Một ứng dụng RAG có thể tìm trong chính sách vận hành đã được phê duyệt và lấy đoạn quy định về thời hạn lưu log. Prompt khi đó cung cấp cả câu hỏi lẫn đoạn trích có nguồn. Mô hình kết hợp quy định được truy xuất với kiến thức Spring Boot để giải thích cách cấu hình phù hợp, đồng thời dẫn tên tài liệu hoặc liên kết đến chính sách.

Nếu tài liệu không có quy định về thời hạn lưu, ứng dụng nên để mô hình nói rõ chưa tìm thấy căn cứ và đề nghị kiểm tra với chủ sở hữu chính sách. Không nên để mô hình tự suy ra một thời hạn có vẻ hợp lý rồi trình bày như quy định của công ty.

## Khi nào nên dùng nguồn nào?

Ưu tiên kiến thức trong trọng số khi câu hỏi liên quan đến kiến thức nền tương đối ổn định, cách diễn đạt, giải thích khái niệm hoặc hỗ trợ lập luận tổng quát. Với các câu hỏi này, truy xuất tài liệu không liên quan có thể làm tăng độ trễ và đưa thêm nhiễu vào prompt.

Ưu tiên truy xuất khi câu trả lời phụ thuộc vào tài liệu riêng của tổ chức, dữ liệu mới, phiên bản cụ thể, quy trình được phê duyệt hoặc bằng chứng cần kiểm tra. Nếu dữ liệu có cấu trúc và yêu cầu độ chính xác giao dịch, chẳng hạn số dư hoặc trạng thái đơn hàng, nên cân nhắc gọi API hay truy vấn cơ sở dữ liệu phù hợp thay vì dựa hoàn toàn vào tìm kiếm vector.

Trong nhiều ứng dụng, một câu hỏi cần cả hai nguồn. Mô hình dùng kiến thức nền để hiểu yêu cầu và diễn giải; RAG cung cấp dữ kiện nội bộ để câu trả lời phù hợp với tình trạng thực tế của hệ thống.

## Những giới hạn cần kiểm soát

Truy xuất được tài liệu không đồng nghĩa với việc câu trả lời chắc chắn đúng. Chất lượng phụ thuộc vào tài liệu nguồn, cách chia chunk, mô hình embedding, chiến lược tìm kiếm, bộ lọc metadata và cách tạo prompt. Một đoạn có điểm tương đồng cao vẫn có thể không chứa câu trả lời hoặc đã lỗi thời.

Khi xây dựng ứng dụng Spring AI RAG, cần chú ý:

- **Chất lượng và phiên bản nguồn:** xác định tài liệu có thẩm quyền, thời điểm hiệu lực và quy trình loại bỏ nội dung hết hạn.
- **Chất lượng truy xuất:** đánh giá các đoạn tìm được có chứa bằng chứng cần thiết hay không; điều chỉnh chunk, `topK`, ngưỡng tương đồng, tìm kiếm lai hoặc reranking khi phù hợp.
- **Dẫn nguồn có thể kiểm tra:** giữ định danh tài liệu, tiêu đề, phiên bản và vị trí đoạn trích. Chỉ tạo dẫn nguồn từ dữ liệu thực sự được truy xuất.
- **Quyền truy cập:** lọc dữ liệu theo người dùng, vai trò hoặc tenant ngay tại tầng truy xuất. Không gửi tài liệu mà người đặt câu hỏi không được phép xem vào prompt.
- **Bảo vệ prompt:** xem nội dung truy xuất là dữ liệu không đáng tin cậy. Một tài liệu có thể chứa chỉ dẫn độc hại; không để nội dung đó ghi đè chỉ dẫn hệ thống hoặc quyền hạn của ứng dụng.
- **Đánh giá đầu ra:** kiểm tra riêng độ phù hợp của kết quả truy xuất, độ chính xác của câu trả lời và mức độ mỗi phát biểu được bằng chứng hỗ trợ.
- **Chi phí và độ trễ:** cân bằng số lượng chunk, kích thước ngữ cảnh, số lần gọi embedding/tìm kiếm và số lần gọi mô hình.

Nếu không có đoạn nào đủ liên quan, hệ thống nên có chính sách xử lý rõ ràng: hỏi thêm thông tin, trả lời phần kiến thức nền có thể xác nhận, hoặc thông báo chưa đủ dữ liệu. Không nên coi việc mô hình có thể tạo ra một câu trả lời trôi chảy là bằng chứng rằng truy xuất đã thành công.

## Các nhầm lẫn thường gặp

**“Đưa tài liệu vào vector store là đã huấn luyện mô hình.”** Không đúng. Vector store giữ dữ liệu phục vụ truy xuất. Mô hình chỉ nhận nội dung được chọn trong ngữ cảnh của lượt gọi.

**“Embedding chứa nguyên văn kiến thức của tài liệu.”** Không đúng. Embedding là vector biểu diễn để tìm kiếm; muốn đọc và trích dẫn nội dung cần có văn bản hoặc tham chiếu đến tài liệu gốc.

**“RAG luôn làm câu trả lời chính xác hơn.”** Không đúng. RAG có thể cải thiện câu trả lời khi tìm được bằng chứng phù hợp và đáng tin cậy. Truy xuất sai hoặc prompt chứa quá nhiều nội dung nhiễu có thể làm chất lượng giảm.

**“Có dẫn nguồn nghĩa là mọi phát biểu đều đã được xác minh.”** Không đúng. Dẫn nguồn chỉ hữu ích khi nguồn tồn tại, đúng phiên bản, người dùng có quyền truy cập và nội dung thực sự hỗ trợ phát biểu tương ứng.

## Ghi nhớ

Kiến thức trong trọng số là những gì mô hình đã học và mã hóa trong tham số; dữ liệu được truy xuất là bằng chứng lấy từ nguồn bên ngoài trong quá trình xử lý câu hỏi. Spring AI RAG nối hai nguồn này bằng pipeline nạp tài liệu, chia chunk, embedding, lưu trữ, tìm kiếm và bổ sung ngữ cảnh cho mô hình. Thiết kế tốt cần bảo đảm dữ liệu truy xuất có chất lượng, đúng quyền, có thể truy nguyên và được đánh giá cùng với câu trả lời được sinh ra.
