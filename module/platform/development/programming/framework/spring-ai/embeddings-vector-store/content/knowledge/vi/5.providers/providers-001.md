# Tiêu chí chọn mô hình: ngôn ngữ, miền dữ liệu, chất lượng, chi phí và độ trễ

Trong ứng dụng Spring AI tạo embedding và tìm kiếm bằng VectorStore, lựa chọn embedding model ảnh hưởng trực tiếp đến những tài liệu được truy xuất, tốc độ phản hồi và chi phí vận hành. Một mô hình có điểm benchmark cao vẫn có thể cho kết quả kém nếu không hiểu tốt tiếng Việt, thuật ngữ kỹ thuật của hệ thống hoặc kiểu câu hỏi mà người dùng thường đặt.

Vì vậy, việc chọn mô hình cần dựa trên dữ liệu và mục tiêu của ứng dụng. Hãy đánh giá đồng thời khả năng ngôn ngữ, mức phù hợp với miền nội dung, chất lượng truy xuất, chi phí, độ trễ và yêu cầu vận hành. Spring AI cung cấp abstraction **EmbeddingModel** để ứng dụng tích hợp mô hình; **VectorStore** lưu vector cùng tài liệu và metadata để hỗ trợ tìm kiếm. Hai thành phần này cần được cấu hình và đánh giá như một luồng thống nhất.

## 1. Xác định đúng bài toán trước khi chọn mô hình

Embedding model chuyển văn bản thành vector số. Vector của câu truy vấn được so sánh với vector của các đoạn tài liệu để tìm nội dung có khả năng liên quan. Chất lượng của bước này ảnh hưởng đến toàn bộ luồng retrieval-augmented generation (RAG): nếu tài liệu cần thiết không xuất hiện trong kết quả truy xuất, mô hình sinh câu trả lời khó có thể sử dụng đúng bằng chứng.

Trước khi so sánh các nhà cung cấp hoặc mô hình, cần mô tả rõ bài toán:

- **Đối tượng dữ liệu:** tài liệu hướng dẫn, mã nguồn, ticket hỗ trợ, log, quy trình nội bộ, hợp đồng hay dữ liệu sản phẩm.
- **Ngôn ngữ:** tiếng Việt, tiếng Anh, nhiều ngôn ngữ hoặc nội dung trộn nhiều ngôn ngữ trong cùng tài liệu.
- **Kiểu truy vấn:** câu hỏi tự nhiên, từ khóa, tên class, mã lỗi, câu viết tắt hoặc truy vấn chứa phiên bản.
- **Mục tiêu tìm kiếm:** tìm đoạn giải thích, tìm ví dụ code, tìm tài liệu theo ý định, tìm nội dung chính xác hoặc kết hợp semantic search với keyword search.
- **Quy mô:** số tài liệu, số chunk, số truy vấn mỗi ngày, tốc độ cập nhật và mức tăng trưởng dự kiến.
- **Yêu cầu vận hành:** thời gian phản hồi, tính sẵn sàng, quyền riêng tư, nơi lưu trữ dữ liệu và ngân sách.

Ví dụ, một hệ thống tra cứu tài liệu Spring AI có thể nhận những câu hỏi như:

- “Làm thế nào để cấu hình EmbeddingModel?”
- “Tại sao vector dimension của PGvector không khớp?”
- “Cấu hình spring.ai nào dùng để kết nối model?”
- “How do I configure a PGvector index?”
- “Lỗi class not found khi nâng Spring AI BOM xử lý thế nào?”

Các truy vấn này đòi hỏi mô hình xử lý được tiếng Việt và tiếng Anh, thuật ngữ Java/Spring, tên lớp và mã lỗi. Một mô hình mạnh với văn bản phổ thông chưa chắc đáp ứng tốt các truy vấn kỹ thuật như vậy.

Không nên bắt đầu bằng câu hỏi “nhà cung cấp nào nổi tiếng nhất?”. Câu hỏi đầu tiên nên là “mô hình nào tìm đúng tài liệu nhất trên tập dữ liệu và truy vấn thật của ứng dụng?”.

## 2. Phân biệt nhà cung cấp, mô hình và cách triển khai

Ba khái niệm này có liên quan nhưng không đồng nhất:

| Khái niệm | Ý nghĩa | Ví dụ về quyết định |
|---|---|---|
| Nhà cung cấp (provider) | Đơn vị cung cấp API, nền tảng hoặc dịch vụ mô hình | Dùng dịch vụ embedding trên cloud hay tự vận hành |
| Mô hình (model) | Thành phần được huấn luyện để tạo vector từ văn bản | Chọn model đa ngôn ngữ hay model chuyên cho một ngôn ngữ |
| Cách triển khai (deployment) | Nơi và cách mô hình được phục vụ | API dùng chung, endpoint riêng, máy chủ nội bộ hoặc thiết bị tại chỗ |

Một nhà cung cấp có thể cung cấp nhiều mô hình với kích thước, ngôn ngữ, giới hạn đầu vào và mức giá khác nhau. Cùng một mô hình cũng có thể được cung cấp qua các hình thức triển khai khác nhau tùy hệ sinh thái.

Do đó, không nên chọn chỉ dựa trên tên provider. Cần xác định model ID cụ thể, phiên bản hoặc snapshot, cấu hình embedding và cách triển khai. Những thông tin này cần được lưu cùng cấu hình lập chỉ mục để có thể tái tạo kết quả sau này.

### 2.1. Dịch vụ embedding được quản lý

Dịch vụ managed thường cung cấp API qua mạng. Ứng dụng gửi văn bản và nhận vector.

Ưu điểm thường gặp:

- Không phải tự quản lý máy chủ phục vụ mô hình.
- Có thể bắt đầu nhanh với hạ tầng sẵn có.
- Nhà cung cấp đảm nhận phần lớn việc triển khai, mở rộng và cập nhật dịch vụ.
- Có thể thanh toán theo lượng dữ liệu hoặc số token xử lý.

Các yếu tố cần kiểm tra:

- Dữ liệu được gửi đến khu vực nào và được lưu giữ trong bao lâu.
- Chính sách sử dụng dữ liệu, mã hóa, quyền truy cập và hợp đồng xử lý dữ liệu.
- Hạn mức request, token, concurrency và batch.
- Độ trễ mạng từ ứng dụng đến endpoint.
- Cách tính phí, giới hạn đầu vào và chính sách thay đổi model.
- Khả năng dùng endpoint riêng, private networking hoặc vùng triển khai được yêu cầu.

### 2.2. Mô hình tự triển khai

Mô hình có thể được phục vụ trên máy chủ hoặc hạ tầng do tổ chức quản lý.

Ưu điểm có thể có:

- Kiểm soát tốt hơn vị trí xử lý và luồng dữ liệu.
- Chủ động cấu hình tài nguyên, batch, cache và lịch nâng cấp.
- Có thể tối ưu cho tải ổn định hoặc khối lượng lớn.
- Giảm phụ thuộc vào API bên ngoài khi hạ tầng được thiết kế phù hợp.

Đổi lại, đội ngũ phải quản lý tài nguyên tính toán, triển khai model server, giám sát, cập nhật, bảo mật, khả năng mở rộng và dự phòng. Chi phí không chỉ là GPU hoặc CPU mà còn gồm vận hành, điện, lưu trữ, nhân sự và phần tài nguyên nhàn rỗi.

### 2.3. Kết hợp nhiều mô hình hoặc provider

Một hệ thống có thể dùng một mô hình cho tài liệu phổ thông, một mô hình khác cho dữ liệu chuyên ngành hoặc một dịch vụ dự phòng. Tuy nhiên, mỗi mô hình tạo ra một không gian embedding riêng. Không thể tùy tiện trộn vector từ nhiều mô hình vào cùng một chỉ mục chỉ vì chúng có cùng số chiều.

Nếu cần nhiều mô hình, hãy thiết kế chỉ mục hoặc collection riêng, lưu thông tin model/version và định tuyến truy vấn đến đúng không gian tương ứng. Chỉ so sánh vector trực tiếp khi có phương pháp căn chỉnh không gian đã được kiểm chứng.

## 3. Khả năng xử lý ngôn ngữ

Khả năng ngôn ngữ là tiêu chí đầu tiên cần kiểm tra khi dữ liệu và truy vấn có tiếng Việt hoặc nhiều ngôn ngữ.

### 3.1. Tiếng Việt có dấu và không dấu

Tập kiểm thử nên bao gồm:

- Câu tiếng Việt đầy đủ dấu.
- Truy vấn không dấu do người dùng gõ nhanh.
- Tên riêng, tên sản phẩm và từ viết tắt.
- Câu có dấu câu, số, mã phiên bản và ký hiệu kỹ thuật.
- Nội dung trộn tiếng Việt với tiếng Anh.

Ví dụ, các câu “cấu hình kết nối cơ sở dữ liệu”, “cau hinh ket noi co so du lieu” và “configure database connection” có thể thể hiện cùng một nhu cầu. Mô hình đa ngôn ngữ phù hợp cần đưa những cách diễn đạt liên quan đến gần nhau trong không gian embedding ở mức đủ tốt cho tác vụ.

Không nên giả định mọi mô hình đa ngôn ngữ xử lý tiếng Việt tương đương nhau. Một số mô hình hỗ trợ nhiều ngôn ngữ trên tài liệu giới thiệu nhưng chất lượng thực tế có thể chênh lệch theo ngôn ngữ, độ dài câu và miền dữ liệu.

### 3.2. Truy vấn đa ngôn ngữ và nội dung trộn ngôn ngữ

Trong tài liệu kỹ thuật, một đoạn có thể viết bằng tiếng Việt nhưng chứa class name, method name, exception và cấu hình tiếng Anh. Ví dụ:

~~~text
Khi gọi EmbeddingModel, ứng dụng nhận vector có số chiều
không khớp với cấu hình dimension của PGvector.
~~~

Mô hình cần giữ được quan hệ giữa cách diễn đạt tự nhiên và các thuật ngữ nguyên gốc. Khi đánh giá, nên tạo cặp truy vấn và tài liệu có cách dùng ngôn ngữ khác nhau:

- Câu hỏi tiếng Việt, tài liệu tiếng Anh.
- Câu hỏi tiếng Anh, tài liệu tiếng Việt.
- Câu hỏi tiếng Việt có tên class hoặc API tiếng Anh.
- Truy vấn dùng từ đồng nghĩa hoặc cách diễn đạt không trùng nguyên văn tài liệu.

Đây là cách kiểm tra khả năng cross-lingual retrieval, tức tìm kiếm xuyên ngôn ngữ.

### 3.3. Từ viết tắt, thuật ngữ và định danh kỹ thuật

Embedding được thiết kế cho ngữ nghĩa có thể làm tốt với câu hỏi diễn đạt lại, nhưng truy vấn kỹ thuật thường có các chuỗi cần khớp chính xác:

- EmbeddingModel
- VectorStore
- PGvector
- dimension
- spring-ai-bom
- NoSuchMethodError
- SQLState

Hãy kiểm tra mô hình có giữ được quan hệ giữa tên định danh và phần giải thích hay không. Với truy vấn yêu cầu tìm chính xác mã lỗi, tên API, version hoặc tên cấu hình, semantic search đơn lẻ có thể chưa đủ. Nên cân nhắc hybrid search kết hợp vector similarity với full-text hoặc keyword search.

### 3.4. Ngôn ngữ của tài liệu và ngôn ngữ của truy vấn

Hai ngôn ngữ có thể xuất hiện ở hai phía khác nhau. Một tài liệu tiếng Anh vẫn cần được tìm thấy khi người dùng hỏi bằng tiếng Việt. Nếu hệ thống chủ yếu có tài liệu tiếng Việt, hãy dành tỷ trọng kiểm thử tương ứng cho tiếng Việt thay vì chỉ dựa vào benchmark tiếng Anh.

Nên phân nhóm kết quả theo ngôn ngữ để biết mô hình yếu ở trường hợp nào. Một điểm trung bình tốt có thể che giấu việc truy xuất tiếng Việt kém hoặc truy vấn trộn ngôn ngữ thất bại.

## 4. Mức phù hợp với miền dữ liệu

Miền dữ liệu (domain) là lĩnh vực và ngữ cảnh mà tài liệu mô tả. Các miền khác nhau có từ vựng, cấu trúc và quan hệ khái niệm riêng.

Ví dụ:

- Tài liệu hạ tầng chứa tên dịch vụ, port, giao thức, cấu hình và sơ đồ.
- Tài liệu lập trình chứa API, class, code, exception và phiên bản thư viện.
- Tài liệu tài chính chứa thuật ngữ kế toán, mã giao dịch và đơn vị tiền tệ.
- Tài liệu y tế chứa tên thuốc, chỉ số, thuật ngữ chuyên môn và ngữ cảnh lâm sàng.

Một mô hình có chất lượng tốt với văn bản thông thường chưa chắc hiểu được cách dùng thuật ngữ trong một miền cụ thể.

### 4.1. Kiểm tra thuật ngữ chuyên ngành

Tạo truy vấn có:

- Thuật ngữ chính xác.
- Từ đồng nghĩa và cách viết tắt.
- Mô tả bằng ngôn ngữ tự nhiên của một khái niệm kỹ thuật.
- Quan hệ giữa thành phần và chức năng.
- Câu hỏi về lỗi hoặc tình huống vận hành.

Ví dụ trong miền Spring AI:

| Cách hỏi | Nội dung cần truy xuất |
|---|---|
| “BOM dùng để làm gì?” | Vai trò quản lý phiên bản dependency |
| “vector size bị lệch” | Ràng buộc số chiều vector của database |
| “model tạo vector từ câu hỏi” | EmbeddingModel và query embedding |
| “tìm cả từ khóa lẫn ý nghĩa” | Hybrid search |
| “lọc theo quyền truy cập” | Metadata filter và kiểm soát truy cập |

Mô hình phù hợp cần tìm được nội dung liên quan ngay cả khi câu hỏi không lặp lại chính xác từ ngữ trong tài liệu.

### 4.2. Code, cấu hình và cấu trúc tài liệu

Nếu kho dữ liệu chứa code hoặc file cấu hình, hãy đánh giá riêng các truy vấn về:

- Tên class, method, package và artifact.
- Đoạn YAML, XML, JSON hoặc properties.
- Stack trace và mã lỗi.
- Tên bảng, cột và truy vấn SQL.
- Version, ngày phát hành và thông số cấu hình.

Không nên loại bỏ toàn bộ dấu chấm, dấu gạch ngang, dấu gạch dưới hoặc ký tự đặc biệt trong preprocessing nếu chúng là một phần của định danh. Cũng không nên giả định tokenizer của mô hình sẽ xử lý mọi cấu trúc code như văn bản thông thường.

Trong nhiều ứng dụng, chiến lược kết hợp embedding với keyword index có hiệu quả hơn việc buộc một embedding model xử lý tất cả truy vấn chính xác.

### 4.3. Khả năng thích nghi miền

Một số mô hình được huấn luyện tổng quát; một số mô hình được tinh chỉnh cho tác vụ hoặc miền nhất định. Có thể cân nhắc model chuyên biệt khi dữ liệu có thuật ngữ hẹp, cấu trúc đặc thù hoặc yêu cầu truy xuất cao.

Trước khi chọn mô hình chuyên biệt, cần xác minh:

- Mô hình hỗ trợ ngôn ngữ của dữ liệu.
- Điều kiện sử dụng và giấy phép phù hợp.
- Cách triển khai và khả năng tích hợp với Spring AI.
- Khả năng cập nhật và nguồn cung model ổn định.
- Chất lượng trên tập dữ liệu nội bộ có tốt hơn mô hình tổng quát hay không.

Không nên mặc định mô hình có nhãn “domain-specific” sẽ luôn tốt hơn. Cần đo trên truy vấn thật và so sánh với baseline.

## 5. Chất lượng embedding và chất lượng truy xuất

Điểm benchmark tổng quát là một nguồn tham khảo, nhưng quyết định cuối cùng cần dựa trên chất lượng truy xuất của ứng dụng.

### 5.1. Xây dựng tập dữ liệu đánh giá

Một tập đánh giá tối thiểu nên có ba thành phần:

1. **Corpus:** các tài liệu hoặc chunk đại diện cho dữ liệu thực tế.
2. **Queries:** những câu hỏi người dùng có thể đặt.
3. **Relevance judgments:** danh sách chunk liên quan cho mỗi câu hỏi, được đánh giá hoặc gán nhãn trước.

Ví dụ:

| Query | Tài liệu liên quan | Loại truy vấn |
|---|---|---|
| “Cấu hình model embedding trong Spring AI” | Đoạn hướng dẫn EmbeddingModel | Khái niệm/API |
| “dimension của vector không khớp” | Đoạn về schema và số chiều | Lỗi kỹ thuật |
| “spring-ai-bom có tác dụng gì?” | Đoạn về BOM và dependency management | Từ khóa chính xác |
| “How to find documents by meaning?” | Đoạn về vector similarity search | Xuyên ngôn ngữ |
| “Tài liệu nào nói về lọc quyền truy cập?” | Đoạn metadata filter và access control | Metadata/ngữ cảnh |

Một query có thể có nhiều chunk liên quan. Nhãn liên quan nên ghi nhận mức độ phù hợp nếu ứng dụng cần phân biệt tài liệu rất hữu ích với tài liệu chỉ liên quan một phần.

### 5.2. Dùng cùng điều kiện để so sánh

Khi so sánh hai model, cần giữ các yếu tố khác nhất quán:

- Cùng tập tài liệu và cùng phiên bản dữ liệu.
- Cùng chiến lược làm sạch và preprocessing.
- Cùng quy tắc chunking và overlap.
- Cùng tập query và relevance judgments.
- Cùng top-k, metadata filter và cấu hình tìm kiếm.
- Cùng metric hoặc metric phù hợp được ghi rõ.
- Cùng điều kiện tải và môi trường đo độ trễ.

Nếu một mô hình được thử với chunk nhỏ còn mô hình khác được thử với chunk lớn, kết quả không còn phản ánh riêng chất lượng embedding. Có thể thử nhiều cấu hình chunking sau khi có baseline, nhưng phải thay đổi từng yếu tố có kiểm soát.

Nếu provider yêu cầu prefix hoặc task instruction khác nhau cho query và document, hãy dùng đúng cách sử dụng được tài liệu của model khuyến nghị. Đây là một phần của cấu hình model cần ghi lại trong benchmark.

### 5.3. Các chỉ số đánh giá retrieval

Một số chỉ số thường dùng:

| Chỉ số | Ý nghĩa | Khi nào hữu ích |
|---|---|---|
| Recall@k | Tỷ lệ tài liệu liên quan được tìm thấy trong k kết quả đầu | Đo khả năng không bỏ sót bằng chứng |
| Precision@k | Tỷ lệ kết quả trong k vị trí đầu thực sự liên quan | Đo mức nhiễu của kết quả |
| MRR | Đánh giá vị trí xuất hiện của kết quả liên quan đầu tiên | Khi người dùng cần thấy câu trả lời tốt sớm |
| nDCG@k | Đánh giá thứ hạng có xét mức độ liên quan | Khi relevance có nhiều mức |
| Hit Rate@k | Tỷ lệ query có ít nhất một kết quả liên quan trong top-k | Chỉ số dễ theo dõi cho baseline |

Ví dụ, Recall@5 cao cho biết nhiều tài liệu liên quan xuất hiện trong năm kết quả đầu. Tuy nhiên, nếu Precision@5 thấp, danh sách có thể chứa nhiều đoạn không cần thiết. Cần cân bằng các chỉ số theo cách ứng dụng sử dụng kết quả.

Chỉ số retrieval không thay thế đánh giá câu trả lời cuối cùng. Trong RAG, có thể bổ sung kiểm tra mức độ câu trả lời được hỗ trợ bởi tài liệu, độ chính xác, khả năng trích dẫn và tỷ lệ không trả lời khi thiếu bằng chứng.

### 5.4. Đánh giá định tính

Ngoài metric tự động, cần đọc thủ công một mẫu kết quả:

- Kết quả có đúng ý định của câu hỏi không?
- Có bỏ sót đoạn chứa chi tiết quyết định không?
- Có ưu tiên tài liệu cũ hoặc sai phiên bản không?
- Có nhầm giữa hai thuật ngữ gần nhau không?
- Có truy xuất nội dung không liên quan chỉ vì trùng từ không?
- Khi câu hỏi phủ định hoặc yêu cầu điều kiện cụ thể, kết quả có giữ đúng ngữ cảnh không?

Nên ghi lại lỗi theo nhóm. Ví dụ: lỗi ngôn ngữ, lỗi định danh code, lỗi version, lỗi chunking, lỗi metadata filter hoặc lỗi do metric. Phân loại giúp xác định vấn đề nằm ở model hay ở phần khác của pipeline.

### 5.5. Chọn baseline trước khi tối ưu

Nên bắt đầu với một mô hình dễ triển khai, có tài liệu rõ ràng và đáp ứng điều kiện sử dụng. Đo chất lượng retrieval, độ trễ và chi phí của baseline. Sau đó thử các ứng viên khác trên cùng bộ đánh giá.

Một model chỉ nên được chọn vì cải thiện rõ ràng một tiêu chí quan trọng, chẳng hạn Recall@k tăng, độ trễ p95 giảm hoặc tổng chi phí thấp hơn mà chất lượng vẫn đạt yêu cầu.

## 6. Chi phí sử dụng mô hình

Chi phí embedding không chỉ là giá mỗi lần gọi API. Tổng chi phí phụ thuộc vào lượng văn bản được lập chỉ mục, số truy vấn, cách batch, việc cập nhật dữ liệu và hạ tầng vận hành.

### 6.1. Chi phí tạo embedding cho tài liệu

Khi ingest dữ liệu, ứng dụng thường chia tài liệu thành chunk rồi tạo embedding cho từng chunk. Nếu provider tính phí theo token đầu vào, chi phí có thể ước lượng:

\[
C_{\text{index}} =
\frac{T_{\text{documents}}}{10^6}
\times P_{\text{input}}
\]

Trong đó:

- \(T_{\text{documents}}\) là tổng số token được gửi để tạo embedding.
- \(P_{\text{input}}\) là giá cho một triệu token đầu vào theo bảng giá áp dụng.
- \(C_{\text{index}}\) là chi phí embedding cho lần lập chỉ mục đó.

Công thức này là mô hình ước tính. Cần xem cách provider tính token, đơn vị tiền tệ, mức giá theo vùng, batch pricing, free tier và các khoản phí bổ sung.

### 6.2. Chi phí embedding truy vấn

Mỗi lần tìm kiếm có thể cần tạo embedding cho câu hỏi. Với \(Q\) truy vấn trong kỳ và trung bình \(t_q\) token mỗi truy vấn:

\[
T_{\text{query}} = Q \times t_q
\]

Chi phí tương ứng:

\[
C_{\text{query}} =
\frac{Q \times t_q}{10^6}
\times P_{\text{input}}
\]

Nếu số truy vấn lớn, chi phí query-time có thể trở thành phần đáng kể. Có thể giảm chi phí bằng cache cho truy vấn lặp lại, nhưng cache key phải phản ánh nội dung và cấu hình embedding để tránh dùng vector cũ sau khi thay model hoặc preprocessing.

### 6.3. Tổng chi phí cần tính

Một ước lượng tổng quát:

\[
C_{\text{total}} =
C_{\text{index}} +
C_{\text{query}} +
C_{\text{reindex}} +
C_{\text{infrastructure}} +
C_{\text{operations}}
\]

Trong đó:

- \(C_{\text{index}}\): chi phí embedding tài liệu mới.
- \(C_{\text{query}}\): chi phí embedding truy vấn.
- \(C_{\text{reindex}}\): chi phí tạo lại embedding khi thay model hoặc cấu hình.
- \(C_{\text{infrastructure}}\): hạ tầng model server, database, lưu trữ và chỉ mục.
- \(C_{\text{operations}}\): giám sát, dự phòng, bảo trì và nhân lực vận hành.

Không nên so sánh giá API với chi phí GPU chỉ dựa trên một đơn giá. Cần tính theo tải thực tế, mức sử dụng trung bình, đỉnh tải và công suất nhàn rỗi.

### 6.4. Batch và cache

Nếu provider hỗ trợ batch embedding, ứng dụng có thể gửi nhiều đoạn trong một request hoặc một job. Batch có thể giảm overhead request và tăng throughput, nhưng cần kiểm tra:

- Giới hạn số input và tổng token mỗi batch.
- Kích thước payload tối đa.
- Thời gian xử lý và timeout.
- Hành vi retry khi một batch lỗi.
- Cách nhận diện và xử lý các phần tử bị lỗi.
- Chi phí và giới hạn riêng của batch API.

Cache có thể hữu ích cho nội dung không đổi hoặc truy vấn lặp lại. Cache key nên bao gồm ít nhất nội dung đã chuẩn hóa, model ID/version và các tùy chọn ảnh hưởng đến embedding. Khi thay model, cần tránh trả lại vector đã tạo bởi model cũ.

### 6.5. Chi phí lưu trữ và tìm kiếm vector

Số chiều embedding ảnh hưởng đến dung lượng vector và cấu trúc chỉ mục. Một mô hình có vector lớn hơn có thể tăng bộ nhớ, storage và chi phí tìm kiếm. Tuy nhiên, chọn vector ít chiều hơn chỉ để tiết kiệm database có thể làm giảm chất lượng retrieval.

Hãy đánh giá tổng chi phí trên một truy vấn thành công hoặc một tài liệu được truy xuất đúng, thay vì chỉ so sánh giá tạo một vector.

## 7. Độ trễ và năng lực xử lý

Độ trễ là thời gian từ khi ứng dụng gửi yêu cầu embedding đến khi nhận được vector. Trong luồng truy xuất, độ trễ này cộng với thời gian tìm kiếm vector và các bước xử lý khác.

### 7.1. Phân rã độ trễ

Có thể mô tả thời gian phản hồi truy xuất:

\[
L_{\text{total}} =
L_{\text{embedding}} +
L_{\text{vector-search}} +
L_{\text{filter}} +
L_{\text{application}}
\]

Đây là mô hình khái quát; một số bước có thể chạy song song hoặc được gộp trong backend. \(L_{\text{embedding}}\) thường bao gồm:

- Thời gian chuẩn bị và tokenize input.
- Thời gian mạng và TLS.
- Thời gian chờ hàng đợi ở provider.
- Thời gian tính toán embedding.
- Thời gian serialize và truyền vector về ứng dụng.

Nếu truy xuất chậm, cần đo riêng từng thành phần để biết bottleneck nằm ở model endpoint, network, vector database hay code ứng dụng.

### 7.2. Đo p50, p95 và p99

Không nên chỉ đo thời gian trung bình. Hãy ghi nhận:

- **p50:** một nửa request có độ trễ thấp hơn hoặc bằng giá trị này.
- **p95:** 95% request hoàn tất trong hoặc dưới giá trị này.
- **p99:** phản ánh nhóm request chậm nhất và các tình huống tail latency.

Ví dụ, p50 tốt nhưng p99 rất cao có thể cho thấy provider bị queue khi tải tăng, giới hạn concurrency hoặc mạng không ổn định.

Đo trong các điều kiện:

- Request đơn lẻ và tải đồng thời.
- Văn bản ngắn và dài.
- Batch nhỏ và batch lớn.
- Tải bình thường và tải đỉnh.
- Lần gọi đầu sau thời gian nhàn rỗi và các lần gọi tiếp theo.
- Cùng vùng triển khai thực tế với ứng dụng.

### 7.3. Throughput và concurrency

Throughput là số văn bản hoặc số token có thể xử lý trong một đơn vị thời gian. Concurrency là số request được xử lý đồng thời.

Provider có thể giới hạn request mỗi phút, token mỗi phút hoặc số tác vụ đồng thời. Nếu vượt hạn mức, ứng dụng có thể nhận lỗi rate limit hoặc phải chờ retry.

Khi thiết kế ingestion:

- Dùng batch phù hợp với giới hạn provider.
- Giới hạn số request đồng thời.
- Áp dụng retry có exponential backoff và jitter cho lỗi tạm thời.
- Không retry vô hạn với lỗi xác thực hoặc request không hợp lệ.
- Theo dõi queue length và thời gian chờ.
- Có cơ chế tiếp tục từ checkpoint khi job ingest lớn bị gián đoạn.

Khi thiết kế query-time, ưu tiên giới hạn độ trễ phù hợp với trải nghiệm người dùng. Không nên để một request chờ lâu chỉ vì batch quá lớn.

## 8. Các giới hạn kỹ thuật cần so sánh

Ngoài ngôn ngữ, chất lượng, chi phí và độ trễ, cần kiểm tra các thuộc tính kỹ thuật của từng model.

| Thuộc tính | Câu hỏi cần trả lời | Ảnh hưởng |
|---|---|---|
| Dimension | Vector có bao nhiêu chiều? Có tùy chỉnh được không? | Schema và dung lượng VectorStore |
| Input limit | Một input nhận tối đa bao nhiêu token? | Chunking và batch |
| Batch limit | Một request nhận tối đa bao nhiêu văn bản? | Throughput ingestion |
| Output type | Vector được trả về với kiểu số nào? | Bộ nhớ và chuyển đổi dữ liệu |
| Normalization | Vector có được chuẩn hóa không? | Metric và ranking |
| Query/document mode | Có prefix hoặc task type riêng cho query và document không? | Cách tạo vector nhất quán |
| Rate limit | Có giới hạn request/token/concurrency nào? | Điều tiết tải và retry |
| Version policy | Model ID có cố định hay alias có thể đổi? | Tái lập kết quả và reindex |
| Availability | Có SLA, vùng dự phòng hoặc endpoint dự phòng không? | Tính sẵn sàng |
| License/terms | Điều khoản có cho phép use case dự kiến không? | Khả năng sử dụng trong tổ chức |

### 8.1. Số chiều và khả năng tương thích VectorStore

VectorStore thường cần biết số chiều của vector. Nếu model trả về vector 1.024 chiều nhưng collection được tạo cho 1.536 chiều, thao tác ghi hoặc truy vấn có thể thất bại.

Ngay cả khi hai model cùng tạo vector 1.024 chiều, vector của chúng cũng không mặc nhiên tương thích. Số chiều bằng nhau chỉ là điều kiện hình dạng; không bảo đảm cùng hệ tọa độ ngữ nghĩa.

Khi thay model hoặc dimension:

1. Ghi nhận model ID và cấu hình cũ.
2. Tạo schema hoặc collection mới nếu cần.
3. Tạo lại embedding cho tài liệu bằng model mới.
4. Đánh giá retrieval trên tập query đã gán nhãn.
5. Chuyển traffic sau khi xác nhận chất lượng.
6. Lưu kế hoạch rollback về chỉ mục cũ trong thời gian chuyển đổi.

### 8.2. Giới hạn độ dài đầu vào

Tài liệu dài cần được chia thành chunk trước khi embedding nếu vượt giới hạn đầu vào. Tuy nhiên, chunk quá nhỏ có thể làm mất ngữ cảnh; chunk quá lớn có thể chứa nhiều chủ đề và làm vector kém tập trung.

Hãy kiểm tra token limit thực tế của model và đo các cấu hình chunk size/overlap. Token count không nhất thiết bằng số từ hoặc số ký tự, vì tokenizer của từng model có thể khác nhau.

### 8.3. Prefix và task type

Một số model khuyến nghị hoặc yêu cầu cách biểu diễn khác nhau cho query và document, ví dụ prefix mô tả tác vụ hoặc task type cụ thể. Nếu bỏ qua hướng dẫn này, chất lượng truy xuất có thể giảm.

Cần ghi nhận chính xác cách tạo embedding cho từng phía. Khi đổi provider, không nên tái sử dụng prefix của model cũ nếu tài liệu model mới không khuyến nghị.

### 8.4. Metric và chuẩn hóa

Cosine similarity, dot product và Euclidean distance có thể tạo thứ hạng khác nhau tùy đặc tính vector. Hãy xác định model có chuẩn hóa vector hay không, sau đó cấu hình metric của VectorStore phù hợp.

Điểm similarity hoặc distance từ hai model khác nhau không nhất thiết cùng thang đo. Không nên chuyển nguyên một threshold từ model cũ sang model mới mà chưa hiệu chỉnh bằng dữ liệu đánh giá.

## 9. Bảo mật, quyền riêng tư và độ tin cậy của provider

Văn bản được gửi đến embedding endpoint có thể chứa thông tin nội bộ, dữ liệu khách hàng hoặc bí mật kỹ thuật. Trước khi chọn provider, cần xác minh cách dữ liệu được xử lý.

Các câu hỏi cần trả lời:

- Dữ liệu được xử lý ở quốc gia hoặc khu vực nào?
- Provider có lưu request và output không? Thời gian lưu là bao lâu?
- Dữ liệu có được dùng để huấn luyện hoặc cải thiện dịch vụ không?
- Có tùy chọn không lưu dữ liệu hoặc endpoint riêng không?
- Dữ liệu có được mã hóa khi truyền và khi lưu không?
- Có cơ chế xác thực, phân quyền, audit log và quản lý secret không?
- Có đáp ứng chính sách nội bộ và nghĩa vụ hợp đồng của tổ chức không?

Nếu dữ liệu nhạy cảm, có thể cần loại bỏ hoặc che thông tin nhận dạng trước khi gửi embedding. Tuy nhiên, việc che dữ liệu phải được đánh giá vì nó có thể làm mất ngữ cảnh cần thiết cho truy xuất.

Cũng cần lưu ý rằng embedding không phải lúc nào cũng vô hại. Vector có thể tiết lộ thông tin về nội dung gốc trong một số tình huống phân tích hoặc tấn công suy luận. Vì vậy, vector store cần được kiểm soát truy cập và bảo vệ tương tự dữ liệu mà nó đại diện.

Đối với độ tin cậy dịch vụ, hãy xem xét SLA, lịch bảo trì, giới hạn quota, cơ chế báo lỗi, vùng dự phòng và chính sách thay đổi model. Một endpoint có chất lượng tốt nhưng thường xuyên bị rate limit hoặc không đáp ứng yêu cầu vùng dữ liệu có thể không phù hợp với ứng dụng production.

## 10. Tích hợp và quản lý mô hình qua Spring AI

Spring AI cung cấp abstraction EmbeddingModel để ứng dụng làm việc với mô hình embedding thông qua một giao diện chung. Các provider integration có thể cung cấp bean tương ứng thông qua starter và auto-configuration.

Luồng tổng quát:

~~~text
              Nội dung tài liệu
                     |
                     v
              Document / Chunk
                     |
                     v
                EmbeddingModel
                     |
                     v
                Vector số
                     |
                     v
                 VectorStore
                     |
                     v
             Chỉ mục có metadata


               Câu truy vấn
                     |
                     v
                EmbeddingModel
                     |
                     v
               Query vector
                     |
                     v
                 VectorStore
                     |
                     v
            Top-k tài liệu liên quan
~~~

Ứng dụng có thể inject EmbeddingModel để tạo vector và dùng VectorStore để thêm hoặc tìm kiếm tài liệu. Ví dụ kiểm tra số chiều đầu ra:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Component;

@Component
public class EmbeddingModelProbe {

    private final EmbeddingModel embeddingModel;

    public EmbeddingModelProbe(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public int inspectDimension(String sampleText) {
        float[] vector = embeddingModel.embed(sampleText);

        if (vector == null || vector.length == 0) {
            throw new IllegalStateException(
                "Embedding model returned an empty vector"
            );
        }

        return vector.length;
    }
}
~~~

Ví dụ trên giúp kiểm tra vector có được tạo và số chiều thực tế. Nó không đánh giá chất lượng ngữ nghĩa. Để đánh giá model, cần gửi một tập query và tài liệu có nhãn liên quan, sau đó so sánh kết quả truy xuất trong VectorStore.

### 10.1. Giữ cấu hình model có thể tái lập

Nên lưu các thông tin sau cùng phiên bản dữ liệu hoặc chỉ mục:

- Provider và model ID.
- Phiên bản hoặc snapshot của model nếu provider cung cấp.
- Dimension đầu ra.
- Cấu hình query/document prefix hoặc task type.
- Quy tắc chuẩn hóa.
- Preprocessing và chunking version.
- Metric tìm kiếm và cấu hình index.
- Thời điểm tạo embedding và mã phiên bản pipeline.

Các thông tin này giúp điều tra khi kết quả truy xuất thay đổi và xác định có cần re-embedding hay không.

### 10.2. Tách cấu hình khỏi mã nguồn

API key, endpoint và các thông tin môi trường nên được đưa vào biến môi trường hoặc secret manager theo hướng dẫn của provider integration. Không commit key vào source control hoặc log request có chứa thông tin nhạy cảm.

Cấu hình cụ thể của từng provider có thể khác nhau. Hãy dùng đúng property và option được tài liệu Spring AI của phiên bản đang chạy công bố. Không nên sao chép tên property từ một integration khác chỉ vì chúng cùng triển khai EmbeddingModel.

### 10.3. Thay provider hoặc model

Abstraction EmbeddingModel giảm phụ thuộc vào API cụ thể trong mã ứng dụng, nhưng không làm cho vector giữa các model tương thích.

Khi thay provider:

- Xác minh model mới hỗ trợ ngôn ngữ và miền dữ liệu.
- Chạy lại bộ benchmark trên cùng tập đánh giá.
- Kiểm tra dimension, input limit, normalization và task mode.
- Ước tính chi phí tạo lại toàn bộ vector.
- Tạo chỉ mục mới nếu không gian embedding thay đổi.
- Chỉ chuyển truy vấn sang model mới khi query vector và document vector cùng được tạo trong không gian tương thích.

## 11. Quy trình benchmark và chọn mô hình

Có thể áp dụng quy trình có kiểm soát sau:

### Bước 1: Xác định yêu cầu tối thiểu

Ghi rõ ngôn ngữ, miền dữ liệu, số lượng tài liệu, số query, giới hạn chi phí, độ trễ mục tiêu, dimension và yêu cầu bảo mật. Đây là điều kiện loại trừ các ứng viên không phù hợp.

### Bước 2: Chọn một số ứng viên

Chọn vài model đại diện cho các lựa chọn khác nhau: model đa ngôn ngữ, model chuyên cho miền dữ liệu, model managed và model tự triển khai nếu phù hợp. Ghi rõ model ID, phiên bản, provider và điều khoản sử dụng.

### Bước 3: Chuẩn bị corpus và query có nhãn

Lấy mẫu tài liệu thật, bảo đảm có đủ các loại nội dung và ngôn ngữ. Tạo query đại diện cho người dùng, bao gồm cả truy vấn khó, từ viết tắt, tên API, mã lỗi và câu hỏi diễn đạt lại. Gán nhãn tài liệu liên quan trước khi chạy benchmark.

### Bước 4: Tạo chỉ mục cho từng ứng viên

Mỗi ứng viên cần có chỉ mục tương ứng với không gian embedding của nó. Giữ nguyên corpus, chunking, metadata và quy tắc lọc để so sánh công bằng.

### Bước 5: Đo chất lượng retrieval

Chạy cùng tập query và ghi nhận Recall@k, Precision@k, MRR hoặc nDCG. Đọc thủ công các trường hợp sai để hiểu nguyên nhân. Nếu cần, đánh giá riêng theo ngôn ngữ, domain, truy vấn code và truy vấn lỗi.

### Bước 6: Đo chi phí và hiệu năng

Ghi lại token xử lý, chi phí ingest, chi phí query, throughput, p50, p95, p99, tỷ lệ lỗi và mức sử dụng hạ tầng. Đo ở tải gần với production.

### Bước 7: Đánh giá điều kiện vận hành

Xác minh data residency, bảo mật, SLA, quota, khả năng retry, khả năng mở rộng và quy trình nâng cấp model. Một model có điểm retrieval cao nhưng không đáp ứng điều kiện dữ liệu hoặc vận hành cần được loại khỏi danh sách.

### Bước 8: Chọn và ghi lại quyết định

Chọn model đạt yêu cầu chất lượng tối thiểu và có tổng chi phí, độ trễ, rủi ro phù hợp. Ghi lại lý do chọn, kết quả benchmark, giới hạn đã biết và điều kiện cần đánh giá lại.

## 12. Ma trận so sánh ứng viên

Có thể dùng bảng sau để tổng hợp kết quả benchmark. Không nên điền điểm bằng cảm tính; mọi giá trị cần có nguồn đo hoặc đánh giá cụ thể.

| Tiêu chí | Ứng viên A | Ứng viên B | Ứng viên C |
|---|---|---|---|
| Ngôn ngữ | Kết quả kiểm thử | Kết quả kiểm thử | Kết quả kiểm thử |
| Miền dữ liệu | Kết quả kiểm thử | Kết quả kiểm thử | Kết quả kiểm thử |
| Recall@k | Đo thực tế | Đo thực tế | Đo thực tế |
| Precision@k | Đo thực tế | Đo thực tế | Đo thực tế |
| MRR / nDCG | Đo thực tế | Đo thực tế | Đo thực tế |
| Dimension | Theo model | Theo model | Theo model |
| Input limit | Theo model | Theo model | Theo model |
| Chi phí ingest | Tính theo tải | Tính theo tải | Tính theo tải |
| Chi phí query | Tính theo tải | Tính theo tải | Tính theo tải |
| Latency p95 | Đo thực tế | Đo thực tế | Đo thực tế |
| Throughput | Đo thực tế | Đo thực tế | Đo thực tế |
| Data residency | Theo hợp đồng | Theo hợp đồng | Theo hợp đồng |
| Vận hành | Đánh giá | Đánh giá | Đánh giá |

Nếu cần chấm điểm tổng hợp, hãy đặt trọng số theo ưu tiên ứng dụng. Ví dụ, hệ thống tra cứu nội bộ có dữ liệu kỹ thuật nhạy cảm có thể ưu tiên chất lượng tiếng Việt, truy vấn định danh chính xác và yêu cầu vị trí dữ liệu. Ứng dụng tra cứu công khai với lưu lượng lớn có thể quan tâm nhiều hơn đến p95, throughput và tổng chi phí.

Không nên dùng một điểm tổng hợp duy nhất để che giấu điều kiện bắt buộc. Nếu provider không đáp ứng yêu cầu bảo mật, điểm retrieval cao cũng không làm nó trở thành ứng viên hợp lệ.

## 13. Ví dụ quyết định cho hệ thống tài liệu Spring AI

Giả sử ứng dụng quản lý tài liệu về Java, Spring Boot, Spring AI, PostgreSQL và vận hành hạ tầng. Người dùng hỏi chủ yếu bằng tiếng Việt nhưng tài liệu có nhiều tên API và đoạn cấu hình tiếng Anh.

Nhóm phát triển có thể xây dựng tập kiểm thử với:

- Câu hỏi tiếng Việt có dấu và không dấu.
- Câu hỏi tiếng Anh về cùng chủ đề.
- Truy vấn chứa EmbeddingModel, VectorStore, PGvector và tên artifact.
- Truy vấn mã lỗi và thông báo exception.
- Câu hỏi diễn đạt lại không trùng từ khóa trong tài liệu.
- Truy vấn yêu cầu phiên bản hoặc cấu hình cụ thể.

Sau đó so sánh các ứng viên trên cùng corpus và cùng cấu hình chunking. Nếu một model có Recall@10 tốt nhưng thường xuyên đưa các tài liệu sai phiên bản lên đầu, cần kiểm tra relevance ranking và kết hợp filter theo version hoặc metadata. Nếu model xử lý tốt câu hỏi tự nhiên nhưng kém với class name và mã lỗi, có thể kết hợp keyword search với vector search.

Khi kết quả chất lượng tương đương, hãy so sánh chi phí trên số query dự kiến, p95 ở tải đỉnh, giới hạn quota và yêu cầu bảo mật. Chọn cấu hình đáp ứng các ngưỡng bắt buộc rồi ghi lại model ID, dimension, metric và pipeline version.

Ví dụ này cho thấy lựa chọn embedding model không kết thúc ở bước gọi được API. Mô hình phải phù hợp với ngôn ngữ, dữ liệu và kiểu truy vấn, đồng thời hoạt động tốt trong toàn bộ pipeline Spring AI và VectorStore.

## 14. Những sai lầm thường gặp khi lựa chọn mô hình

### 14.1. Chọn theo leaderboard mà không có dữ liệu nội bộ

Benchmark công khai giúp sàng lọc ứng viên nhưng không đại diện đầy đủ cho tiếng Việt, tài liệu nội bộ hoặc truy vấn kỹ thuật của hệ thống. Luôn cần kiểm tra bằng tập đánh giá của chính ứng dụng.

### 14.2. Chỉ đánh giá bằng một vài câu hỏi dễ

Một vài truy vấn phổ biến không phản ánh các trường hợp khó như viết tắt, code identifier, nội dung đa ngôn ngữ hoặc câu hỏi có điều kiện. Tập đánh giá cần đa dạng và có cả hard negatives.

### 14.3. Chỉ nhìn vào Recall hoặc chỉ nhìn vào chi phí

Recall cao có thể đi cùng nhiều kết quả nhiễu. Giá API thấp có thể đi cùng độ trễ cao hoặc chất lượng kém khiến hệ thống phải tăng top-k và tốn thêm chi phí ở các bước sau. Cần xem đồng thời chất lượng, chi phí và độ trễ.

### 14.4. So sánh model khi chunking khác nhau

Chunk size, overlap và preprocessing ảnh hưởng mạnh đến retrieval. Nếu thay đổi cùng lúc model và chunking, khó xác định yếu tố nào tạo ra khác biệt. Hãy thiết lập baseline và thay đổi từng biến có kiểm soát.

### 14.5. Nghĩ rằng cùng dimension là có thể dùng chung vector

Hai model có thể tạo vector cùng số chiều nhưng khác hệ tọa độ. Trộn vector hoặc query embedding từ hai model có thể làm kết quả tìm kiếm sai lệch. Cần giữ model và cấu hình tương thích cho cả document lẫn query.

### 14.6. Không đánh giá sau khi provider cập nhật model

Một alias có thể trỏ đến phiên bản model mới theo chính sách provider. Nếu vector được tạo ở các thời điểm khác nhau bằng các phiên bản khác nhau, chất lượng và tính nhất quán có thể thay đổi. Nên pin model version khi có thể và định kỳ chạy lại benchmark.

### 14.7. Bỏ qua chi phí re-embedding

Đổi model có thể cần tạo lại vector cho toàn bộ corpus. Với hàng triệu chunk, chi phí và thời gian lập chỉ mục lại có thể lớn hơn chi phí query hàng tháng. Hãy đưa re-embedding vào tổng chi phí sở hữu.

### 14.8. Dùng một ngưỡng similarity cho mọi model

Similarity score và distance distribution phụ thuộc model, normalization và metric. Khi thay model, phải hiệu chỉnh threshold và top-k bằng tập đánh giá mới.

## 15. Theo dõi chất lượng sau khi đưa vào vận hành

Benchmark trước triển khai chỉ phản ánh một thời điểm. Dữ liệu và hành vi người dùng có thể thay đổi theo thời gian.

Nên theo dõi:

- Tỷ lệ query không tìm thấy kết quả hữu ích.
- Tỷ lệ người dùng mở hoặc chọn kết quả được truy xuất.
- Phản hồi đánh giá kết quả nếu sản phẩm có thu thập.
- Latency p50/p95/p99 của embedding và vector search.
- Tỷ lệ lỗi provider, timeout, rate limit và retry.
- Chi phí theo số token, số query và lượng tài liệu ingest.
- Số lượng tài liệu mới, số vector được tạo lại và tuổi của chỉ mục.
- Chênh lệch chất lượng theo ngôn ngữ hoặc nhóm nội dung.

Cần bảo vệ dữ liệu khi ghi log. Không nên lưu nguyên văn query hoặc tài liệu nhạy cảm nếu không có cơ sở và chính sách phù hợp. Có thể ghi model ID, dimension, latency, token count và mã truy vấn đã được ẩn danh để phục vụ vận hành.

Khi phát hiện chất lượng giảm, hãy phân biệt các nguyên nhân: provider thay model, corpus thay đổi, chunking thay đổi, metadata filter sai, chỉ mục cũ, lỗi tạo embedding hoặc query distribution mới. Chỉ nâng cấp model khi có bằng chứng rằng model mới giải quyết được vấn đề.

## 16. Ghi nhớ

- Chọn embedding model dựa trên dữ liệu và truy vấn thực tế của ứng dụng, không chỉ dựa trên tên provider hoặc leaderboard.
- Kiểm tra riêng chất lượng tiếng Việt, đa ngôn ngữ, thuật ngữ chuyên ngành, code identifier và mã lỗi.
- Đánh giá retrieval bằng corpus, query và relevance judgments; dùng Recall@k, Precision@k, MRR hoặc nDCG kết hợp kiểm tra thủ công.
- So sánh ứng viên trong cùng điều kiện chunking, preprocessing, metadata filter, top-k và tải đo.
- Tính chi phí gồm ingest, query, re-embedding, hạ tầng và vận hành.
- Đo latency p50/p95/p99, throughput, concurrency và tỷ lệ lỗi ở tải thực tế.
- Kiểm tra dimension, input limit, batch limit, normalization, prefix/task type, rate limit và chính sách dữ liệu.
- Trong Spring AI, EmbeddingModel tạo vector và VectorStore lưu/truy xuất vector; document embedding và query embedding phải thuộc cùng không gian tương thích.
- Khi thay model hoặc phiên bản làm thay đổi embedding space, cần tạo lại chỉ mục và đánh giá lại threshold, metric cùng chất lượng retrieval.
- Lưu lại model ID/version và cấu hình pipeline để có thể tái lập, giám sát và nâng cấp có kiểm soát.

