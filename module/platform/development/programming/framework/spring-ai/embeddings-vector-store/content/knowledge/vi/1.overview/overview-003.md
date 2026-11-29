# Tìm kiếm từ khóa và tìm kiếm ngữ nghĩa giải quyết những bài toán nào

Khi người dùng nhập một câu hỏi, hệ thống cần tìm ra những tài liệu có ích để trả lời câu hỏi đó. Khó khăn nằm ở chỗ cách người dùng diễn đạt thường khác với cách thông tin được viết trong tài liệu. Một người có thể hỏi “làm sao lấy lại quyền truy cập?”, trong khi tài liệu dùng cụm “khôi phục thông tin xác thực”. Nếu chỉ so khớp các từ giống nhau, hệ thống có thể bỏ lỡ tài liệu phù hợp.

Tìm kiếm từ khóa và tìm kiếm ngữ nghĩa xử lý hai khía cạnh khác nhau của vấn đề. Tìm kiếm từ khóa tìm dấu hiệu văn bản trùng khớp; tìm kiếm ngữ nghĩa tìm nội dung có ý nghĩa gần với câu hỏi. Ứng dụng Spring AI có thể dùng `EmbeddingModel` để biến văn bản thành vector và `VectorStore` để lưu, truy xuất các vector đó. Khi hiểu rõ mỗi phương pháp giải quyết loại truy vấn nào, ta có thể chọn đúng cách tìm kiếm hoặc kết hợp chúng để tăng chất lượng truy xuất.

## 1. Bài toán chung: tìm đúng thông tin dù cách diễn đạt khác nhau

Giả sử một hệ thống hỗ trợ kỹ thuật lưu các hướng dẫn xử lý sự cố. Người dùng hỏi:

> Dịch vụ không kết nối được cơ sở dữ liệu sau khi đổi mật khẩu.

Tài liệu liên quan có thể mang tiêu đề “Cập nhật secret khi xoay vòng thông tin xác thực database”. Hai đoạn văn không có nhiều từ giống nhau, nhưng chúng mô tả cùng một tình huống. Tìm kiếm từ khóa có thể không xếp tài liệu này lên cao nếu các từ quan trọng không trùng nhau. Tìm kiếm ngữ nghĩa có cơ hội nhận ra mối liên hệ giữa “đổi mật khẩu” và “xoay vòng thông tin xác thực”.

Ở chiều ngược lại, nếu người dùng tìm mã sự cố `INC-2026-0412`, tên bảng `customer_order` hoặc phiên bản `Spring AI 1.0.0`, hệ thống cần giữ nguyên các ký hiệu chính xác. Một kết quả có nội dung gần nghĩa nhưng chứa mã hoặc phiên bản khác sẽ không đáp ứng yêu cầu. Đây là trường hợp tìm kiếm từ khóa thường phù hợp hơn.

Vì vậy, trước khi chọn công nghệ, cần xác định người dùng đang tìm một chuỗi cụ thể, một ý nghĩa, hay đồng thời cả hai.

## 2. Tìm kiếm từ khóa hoạt động như thế nào?

Tìm kiếm từ khóa (keyword search hoặc lexical search) so sánh các từ và cụm từ trong truy vấn với nội dung đã được lập chỉ mục. Một hệ thống tìm kiếm thường chuẩn hóa văn bản, tách từ, loại bỏ hoặc xử lý một số biến thể, rồi tạo chỉ mục để tra cứu nhanh. Chỉ mục đảo (inverted index) ánh xạ một từ tới những tài liệu có chứa từ đó.

Khi nhận truy vấn, hệ thống tìm các tài liệu có từ phù hợp và xếp hạng chúng. Những thuật toán như TF-IDF hoặc BM25 có thể đánh giá mức độ quan trọng của từ trong tài liệu và trong toàn bộ tập dữ liệu. Việc xếp hạng còn có thể xét độ dài tài liệu, trường dữ liệu, mức độ khớp cụm từ và các trọng số do ứng dụng cấu hình.

Ví dụ, với truy vấn `HTTP 429 rate limit`, hệ thống có thể ưu tiên tài liệu chứa chính xác `HTTP 429`, `rate limit` hoặc các trường mã lỗi tương ứng. Người vận hành cũng có thể tìm một mã ticket, tên class Java, tên bảng, mã sản phẩm hay một phiên bản thư viện mà không cần diễn giải ý nghĩa của chuỗi đó.

### Những bài toán phù hợp

- **Tra cứu định danh chính xác:** mã đơn hàng, mã ticket, mã lỗi, ID tài liệu, tên người dùng hoặc mã sản phẩm.
- **Tra cứu thuật ngữ và cú pháp:** tên API, class, method, tên bảng, tên trường, tên cấu hình, thông báo lỗi và đoạn log.
- **Tìm nội dung có cụm từ bắt buộc:** điều khoản hợp đồng, câu chữ trong chính sách, tên tiêu chuẩn hoặc một cụm từ được trích dẫn.
- **Lọc tập dữ liệu theo điều kiện rõ ràng:** kết hợp từ khóa với bộ lọc ngày, trạng thái, loại tài liệu, tenant hoặc quyền truy cập.
- **Tìm kiếm có thể giải thích bằng dấu vết văn bản:** người vận hành có thể xem từ nào hoặc trường nào đã khớp để hiểu vì sao tài liệu xuất hiện.

### Giới hạn của tìm kiếm từ khóa

Tìm kiếm từ khóa phụ thuộc nhiều vào cách viết và cách lập chỉ mục. Nếu câu hỏi và tài liệu dùng từ đồng nghĩa, cách diễn đạt khác nhau hoặc ngôn ngữ khác nhau, tài liệu đúng có thể không xuất hiện ở nhóm kết quả đầu. Việc thêm từ đồng nghĩa, từ điển chuyên ngành, stemming hoặc cấu hình phân tích ngôn ngữ có thể cải thiện kết quả, nhưng đòi hỏi phải duy trì các quy tắc đó.

Từ khóa cũng không tự hiểu quan hệ giữa các khái niệm. Một tài liệu chứa nhiều từ giống truy vấn có thể vẫn không trả lời đúng ý định. Chẳng hạn, truy vấn về “khôi phục quyền truy cập” có thể khớp một bài viết nói về “thu hồi quyền truy cập” vì các từ gần nhau về mặt chữ, dù hành động và kết quả trái ngược nhau. Người dùng cần kiểm tra nội dung thực tế trước khi sử dụng kết quả.

## 3. Tìm kiếm ngữ nghĩa hoạt động như thế nào?

Tìm kiếm ngữ nghĩa (semantic search) biểu diễn nội dung thành các vector số bằng một mô hình embedding. Vector là biểu diễn được mô hình học từ dữ liệu huấn luyện; các văn bản có ý nghĩa gần nhau thường có vector gần nhau trong không gian embedding. Hệ thống cũng biến câu truy vấn thành vector, sau đó tìm các vector tài liệu gần vector truy vấn theo độ đo mà vector store hỗ trợ, chẳng hạn cosine similarity, dot product hoặc khoảng cách Euclid.

Ví dụ, các câu “đổi mật khẩu database”, “xoay vòng thông tin xác thực cơ sở dữ liệu” và “cập nhật secret kết nối” có thể được biểu diễn thành những vector gần nhau nếu mô hình embedding hiểu được ngôn ngữ và lĩnh vực đang dùng. Khi người dùng đặt câu hỏi bằng một cách diễn đạt khác, hệ thống vẫn có thể tìm thấy tài liệu liên quan mà không yêu cầu các từ phải trùng khớp hoàn toàn.

Trong Spring AI, `EmbeddingModel` cung cấp khả năng tạo embedding. `VectorStore` cung cấp giao diện lưu và tìm kiếm các tài liệu theo vector; tùy cấu hình, vector store còn lưu nội dung tài liệu và metadata đi kèm. Với truy vấn, ứng dụng gửi văn bản tới thao tác tìm kiếm của vector store; tầng tích hợp sẽ thực hiện các bước embedding và truy xuất tương ứng.

### Những bài toán phù hợp

- **Câu hỏi bằng ngôn ngữ tự nhiên:** người dùng mô tả vấn đề theo cách của họ thay vì biết trước thuật ngữ trong tài liệu.
- **Từ đồng nghĩa và diễn đạt tương đương:** “hoàn tiền”, “trả lại tiền” và “refund” có thể dẫn tới cùng nhóm hướng dẫn nếu mô hình hỗ trợ tốt ngôn ngữ liên quan.
- **Tìm theo chủ đề hoặc ý định:** truy vấn mô tả một mục tiêu, một triệu chứng hay một tình huống thay vì một cụm từ cố định.
- **Truy xuất tài liệu cho RAG:** tìm các đoạn nội dung có khả năng cung cấp ngữ cảnh cho mô hình ngôn ngữ tạo câu trả lời.
- **Khám phá nội dung trong kho tài liệu lớn:** người dùng chưa biết tên chính xác của tài liệu nhưng có thể mô tả điều họ cần tìm.

### Giới hạn của tìm kiếm ngữ nghĩa

Vector gần nhau không đồng nghĩa hai nội dung hoàn toàn tương đương hoặc một nội dung chắc chắn trả lời đúng câu hỏi. Mô hình có thể đưa về gần nhau những câu nói cùng chủ đề nhưng khác hành động, điều kiện hoặc kết quả. Các từ phủ định, con số, ngày tháng, mã định danh và phiên bản thường cần được kiểm tra bằng nội dung gốc hoặc một cơ chế khớp chính xác.

Chất lượng truy xuất còn phụ thuộc vào mô hình embedding, ngôn ngữ, lĩnh vực, cách chia tài liệu thành các đoạn (chunking), metadata và cấu hình độ tương đồng. Một mô hình không phù hợp với tiếng Việt hoặc thuật ngữ nội bộ có thể tạo vector kém hữu ích. Đoạn quá dài làm lẫn nhiều chủ đề; đoạn quá ngắn có thể mất ngữ cảnh. Việc tạo embedding và truy vấn vector cũng tiêu tốn tài nguyên, có độ trễ và chi phí cần được theo dõi.

Điểm tương đồng là tín hiệu để xếp hạng, không phải xác suất tài liệu đúng. Ngưỡng similarity cố định không bảo đảm chất lượng như nhau trên mọi bộ dữ liệu hoặc mọi loại câu hỏi. Ứng dụng cần đánh giá bằng truy vấn thực tế và kiểm tra nội dung được truy xuất.

## 4. So sánh hai phương pháp theo nhu cầu

| Khía cạnh | Tìm kiếm từ khóa | Tìm kiếm ngữ nghĩa |
|---|---|---|
| Tín hiệu chính | Từ, cụm từ và trường văn bản khớp với truy vấn | Mức gần nhau giữa vector truy vấn và vector nội dung |
| Cách diễn đạt | Hiệu quả khi từ ngữ giống hoặc có quy tắc đồng nghĩa phù hợp | Có thể tìm được nội dung dùng cách diễn đạt khác |
| Mã và ký hiệu | Thường phù hợp với mã lỗi, ID, tên API, phiên bản | Có thể xem mã khác là nội dung gần chủ đề; không nên dựa riêng vào vector |
| Ý định và chủ đề | Khó suy ra nếu không có từ khớp | Phù hợp hơn với câu hỏi mô tả ý định hoặc tình huống |
| Khả năng kiểm soát | Có thể điều khiển bằng trường, cụm từ, toán tử và bộ phân tích | Phụ thuộc mô hình embedding, dữ liệu, độ đo và ngưỡng |
| Chi phí chuẩn bị | Cần xây dựng và duy trì chỉ mục văn bản | Cần tạo embedding, lưu vector và quản lý vòng đời embedding |
| Trường hợp dễ sai | Tài liệu đúng dùng từ khác với truy vấn | Tài liệu cùng chủ đề nhưng sai điều kiện, phiên bản hoặc ý nghĩa phủ định |

Không có phương pháp nào luôn tốt hơn. Chọn phương pháp theo loại thông tin mà người dùng cần tìm, đặc điểm dữ liệu và mức độ chính xác mà nghiệp vụ yêu cầu.

## 5. Ví dụ chọn phương pháp theo truy vấn

| Truy vấn | Phương pháp nên ưu tiên | Lý do |
|---|---|---|
| `INC-2026-0412` | Từ khóa | Đây là mã định danh cần khớp chính xác. |
| `Spring AI 1.0.0 SearchRequest` | Từ khóa, có thể kết hợp bộ lọc phiên bản | Tên thư viện, phiên bản và API phải được giữ nguyên. |
| “Làm sao xử lý dịch vụ mất kết nối sau khi đổi secret?” | Ngữ nghĩa | Người dùng mô tả triệu chứng; tài liệu có thể dùng thuật ngữ khác. |
| “Chính sách cho phép hoàn tiền trong trường hợp nào?” | Ngữ nghĩa để tìm tài liệu, từ khóa hoặc lọc cấu trúc để kiểm tra điều kiện | Cần tìm theo ý định rồi xác minh chính xác điều khoản. |
| “Các tài liệu có cụm `data retention period`” | Từ khóa | Người dùng yêu cầu một cụm từ cụ thể. |
| “Tài liệu về cách giảm thời gian phản hồi của API” | Ngữ nghĩa | Có thể có các tài liệu dùng “latency”, “response time” hoặc “performance tuning”. |

Một truy vấn có thể chứa cả hai loại tín hiệu. Ví dụ “hướng dẫn xử lý lỗi `ORA-01017` khi đổi mật khẩu” vừa có mã lỗi cần khớp chính xác, vừa có phần mô tả tình huống cần hiểu theo ngữ nghĩa. Với loại truy vấn này, kết hợp hai phương pháp thường đem lại kết quả tốt hơn.

## 6. Khi nào nên kết hợp tìm kiếm từ khóa và ngữ nghĩa?

Tìm kiếm kết hợp (hybrid search) thu thập ứng viên từ cả chỉ mục từ khóa và vector store, sau đó hợp nhất hoặc xếp hạng lại kết quả. Cách làm này tận dụng khả năng giữ nguyên mã và cụm từ chính xác của lexical search, đồng thời tận dụng khả năng tìm nội dung tương đương về ý nghĩa của semantic search.

Một luồng xử lý thường gặp:

1. Nhận truy vấn và xác định các điều kiện rõ ràng như tenant, loại tài liệu, trạng thái, ngôn ngữ hoặc phạm vi thời gian.
2. Chạy tìm kiếm từ khóa để lấy các tài liệu khớp cụm từ, mã hoặc thuật ngữ.
3. Chạy tìm kiếm ngữ nghĩa để lấy các tài liệu có vector gần với embedding của truy vấn.
4. Hợp nhất danh sách ứng viên, loại bỏ bản ghi trùng và kết hợp thứ hạng. Có thể dùng Reciprocal Rank Fusion (RRF), chuẩn hóa điểm hoặc một mô hình reranking.
5. Áp dụng quy tắc nghiệp vụ và quyền truy cập, rồi trả về các đoạn có liên quan nhất cùng nguồn gốc của chúng.

Ví dụ minh họa bằng mã giả Java:

```java
List<Document> lexicalResults = keywordSearch.search(query, filters);

SearchRequest request = SearchRequest.builder()
        .query(query)
        .topK(10)
        .filterExpression(metadataFilter)
        .build();

List<Document> semanticResults = vectorStore.similaritySearch(request);

List<Document> results = rankFusion.combine(
        lexicalResults,
        semanticResults
);
```

`keywordSearch` và `rankFusion` trong ví dụ là các thành phần do ứng dụng lựa chọn hoặc triển khai; đoạn mã mô tả cách phối hợp hai nguồn kết quả, không phải một API hybrid search có sẵn của mọi `VectorStore`. Cú pháp bộ lọc và các tùy chọn của `SearchRequest` cần được đối chiếu với phiên bản Spring AI và vector store mà dự án sử dụng.

Không phải hệ thống nào cũng cần hybrid search ngay từ đầu. Nếu kho dữ liệu nhỏ và truy vấn chủ yếu là mã định danh, một chỉ mục từ khóa có thể đủ. Nếu người dùng thường đặt câu hỏi tự nhiên trên tài liệu hướng dẫn, tìm kiếm ngữ nghĩa có thể là điểm khởi đầu phù hợp. Khi dữ liệu và truy vấn có cả hai đặc điểm, hãy đo chất lượng từng phương pháp rồi mới quyết định cách hợp nhất.

## 7. Vai trò của EmbeddingModel và VectorStore trong Spring AI

Trong ứng dụng Spring AI, quy trình truy xuất ngữ nghĩa thường có hai giai đoạn.

**Giai đoạn nạp dữ liệu:** ứng dụng đọc tài liệu từ nguồn, chuẩn hóa nội dung, chia tài liệu thành các chunk phù hợp, gắn metadata rồi đưa các tài liệu vào `VectorStore`. Vector store sử dụng `EmbeddingModel` được cấu hình để tạo embedding và lưu vector cùng dữ liệu cần thiết. Metadata có thể chứa nguồn, loại tài liệu, mã tenant, phiên bản, ngày hiệu lực hoặc quyền truy cập.

**Giai đoạn truy vấn:** ứng dụng nhận câu hỏi, gửi yêu cầu tìm kiếm tới `VectorStore`, giới hạn số kết quả và áp dụng bộ lọc metadata khi phù hợp. Vector store tạo embedding cho truy vấn, so sánh với các vector đã lưu và trả về những tài liệu gần nhất. Với các trường hợp cần khớp mã hoặc cụm từ chính xác, ứng dụng bổ sung một bộ tìm kiếm văn bản và hợp nhất kết quả.

Ví dụ truy vấn vector store bằng API Spring AI:

```java
SearchRequest request = SearchRequest.builder()
        .query("Làm sao khôi phục kết nối database sau khi đổi mật khẩu?")
        .topK(5)
        .similarityThreshold(0.70)
        .build();

List<Document> documents = vectorStore.similaritySearch(request);
```

Ví dụ minh họa này giả định ứng dụng đã cấu hình `VectorStore` và dependency tương ứng. Giá trị `topK` giới hạn số tài liệu được yêu cầu; `similarityThreshold` lọc theo ngưỡng tương đồng nếu implementation hỗ trợ tùy chọn đó. Ngưỡng `0.70` chỉ là giá trị minh họa, không phải mức chuẩn áp dụng cho mọi embedding model hoặc vector store. Cần kiểm tra API của phiên bản Spring AI đang dùng và hiệu chỉnh bằng dữ liệu đánh giá.

Với PostgreSQL và PGvector, vector có thể được lưu trong cột kiểu `vector` và truy vấn bằng các toán tử khoảng cách do extension cung cấp. Nếu cần tìm kiếm từ khóa, ứng dụng có thể dùng full-text search của PostgreSQL hoặc một hệ thống chỉ mục văn bản khác. Hai kết quả có thể được kết hợp ở tầng ứng dụng hoặc bằng một truy vấn được thiết kế phù hợp với cơ sở dữ liệu.

Metadata filter có vai trò quan trọng trong cả truy xuất ngữ nghĩa và kiến trúc hybrid. Ví dụ, một câu hỏi chỉ được phép tìm trong tài liệu đã xuất bản của tenant hiện tại. Bộ lọc giúp thu hẹp phạm vi ứng viên, giảm nhiễu và hỗ trợ phân tách dữ liệu. Tuy nhiên, bộ lọc truy xuất không thay thế việc kiểm tra quyền truy cập ở tầng ứng dụng; hệ thống vẫn phải bảo đảm người dùng chỉ nhận được tài liệu mà họ được phép xem.

## 8. Đánh giá chất lượng tìm kiếm

Không nên chọn phương pháp chỉ dựa trên vài truy vấn thử nghiệm hoặc cảm giác rằng kết quả “có vẻ đúng”. Hãy xây dựng một tập truy vấn đại diện cho cách người dùng thực sự tìm kiếm. Với mỗi truy vấn, ghi lại tài liệu hoặc đoạn nội dung được xem là liên quan, mức độ liên quan và những ràng buộc bắt buộc như phiên bản, tenant hay thời gian hiệu lực.

Một số chỉ số thường dùng:

- **Precision@k:** trong `k` kết quả đầu, có bao nhiêu kết quả liên quan. Chỉ số này hữu ích khi người dùng chỉ xem một số ít kết quả.
- **Recall@k:** trong số tài liệu liên quan đã biết, hệ thống tìm được bao nhiêu tài liệu trong `k` kết quả đầu. Chỉ số này quan trọng khi bỏ sót tài liệu có thể gây hậu quả.
- **MRR (Mean Reciprocal Rank):** đo vị trí của kết quả liên quan đầu tiên; phù hợp khi người dùng thường chỉ cần tìm thấy một câu trả lời tốt.
- **nDCG:** xét cả vị trí và mức độ liên quan của nhiều kết quả, phù hợp khi có nhãn liên quan theo nhiều cấp độ.
- **Độ trễ và chi phí:** đo thời gian truy xuất, chi phí tạo embedding, lưu trữ vector và chi phí reranking nếu có.

Hãy phân nhóm truy vấn khi đánh giá: truy vấn chứa mã, truy vấn tự nhiên, truy vấn đa ngôn ngữ, truy vấn có điều kiện phủ định và truy vấn có bộ lọc metadata. Một phương pháp có thể đạt điểm trung bình tốt nhưng vẫn thất bại ở nhóm truy vấn quan trọng. Với ứng dụng RAG, cần đánh giá thêm việc các đoạn được truy xuất có đủ căn cứ để tạo câu trả lời đúng hay không; điểm retrieval tốt không tự bảo đảm câu trả lời cuối cùng chính xác.

## 9. Những lỗi thiết kế thường gặp

- **Dùng vector search cho mọi loại truy vấn:** mã lỗi, số hợp đồng, phiên bản và tên định danh cần cơ chế khớp chính xác.
- **Coi điểm similarity là xác suất đúng:** điểm số phụ thuộc mô hình, vector store và độ đo; cần hiệu chỉnh bằng dữ liệu thực tế.
- **Chia chunk không phù hợp:** chunk quá dài làm trộn nhiều chủ đề, còn chunk quá ngắn làm mất điều kiện và ngữ cảnh.
- **Không quản lý phiên bản embedding:** khi đổi embedding model hoặc cách tiền xử lý, vector cũ và vector mới có thể không còn tương thích; cần có kế hoạch tạo lại chỉ mục.
- **Bỏ qua metadata và quyền truy cập:** kết quả có thể đúng về ngữ nghĩa nhưng sai phạm vi tenant, trạng thái hoặc quyền xem.
- **Không cập nhật dữ liệu đã thay đổi:** tài liệu cũ vẫn có thể được truy xuất nếu quy trình đồng bộ, xóa hoặc đánh dấu hết hiệu lực không đầy đủ.
- **Chỉ kiểm tra một vài câu hỏi thuận lợi:** cần có tập đánh giá gồm cả truy vấn khó, truy vấn không có kết quả và trường hợp gần giống nhưng khác điều kiện.

## 10. Cách ra quyết định

Hãy ưu tiên **tìm kiếm từ khóa** khi yêu cầu xoay quanh chuỗi chính xác, mã, tên kỹ thuật hoặc điều khoản bắt buộc phải khớp. Ưu tiên **tìm kiếm ngữ nghĩa** khi người dùng mô tả ý định, triệu chứng hoặc chủ đề bằng ngôn ngữ tự nhiên và tài liệu có thể dùng cách diễn đạt khác. Chọn **hybrid search** khi truy vấn thường chứa đồng thời mã hoặc thuật ngữ chính xác và phần mô tả ý nghĩa.

Trong Spring AI, `EmbeddingModel` và `VectorStore` tạo nền tảng cho tìm kiếm ngữ nghĩa. Để triển khai hiệu quả, cần chuẩn bị tài liệu và chunk có chất lượng, gắn metadata phù hợp, chọn vector store theo yêu cầu vận hành, rồi đo chất lượng truy xuất bằng dữ liệu đại diện. Nếu nghiệp vụ yêu cầu tìm chính xác, hãy bổ sung chỉ mục từ khóa và cơ chế hợp nhất kết quả. Quyết định cuối cùng nên dựa trên mức độ liên quan, khả năng kiểm soát, độ trễ và chi phí của chính hệ thống đang xây dựng.
