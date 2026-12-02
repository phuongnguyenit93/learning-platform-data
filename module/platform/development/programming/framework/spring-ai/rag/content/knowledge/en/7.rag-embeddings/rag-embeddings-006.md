# Tác động của chuẩn hóa văn bản và metadata được đưa vào embedding

Trong ứng dụng **SPRING_AI_RAG**, embedding model chuyển văn bản thành vector để hệ thống tìm các đoạn có ý nghĩa gần với câu hỏi. Chất lượng tìm kiếm vì vậy phụ thuộc trực tiếp vào văn bản mà mô hình nhận được. Nếu nội dung bị lỗi mã hóa, mất tiêu đề, trộn lẫn phần chân trang hoặc thiếu thông tin xác định phạm vi, vector tạo ra có thể không đại diện đúng cho đoạn tài liệu. Ngược lại, việc đưa mọi metadata vào văn bản embedding cũng có thể làm nhiễu biểu diễn và tăng chi phí.

Chuẩn hóa văn bản là quá trình làm sạch và thống nhất cách biểu diễn nội dung trước khi tạo embedding. Metadata là thông tin mô tả tài liệu hoặc đoạn tài liệu, chẳng hạn tiêu đề, loại tài liệu, phiên bản, nguồn, trang và phạm vi áp dụng. Một số metadata có ích về mặt ngữ nghĩa khi được đưa vào văn bản embedding; một số khác nên được giữ riêng để lọc, phân quyền, quản lý phiên bản hoặc dẫn nguồn.

Bài học này giải thích cách hai quyết định trên ảnh hưởng đến truy xuất, cách thiết kế văn bản embedding có kiểm soát và cách kiểm chứng thay đổi bằng thí nghiệm.

## 1. Embedding phản ánh văn bản đầu vào

Embedding model nhận một chuỗi văn bản và tạo ra vector số. Vector được dùng để so sánh mức độ gần nhau giữa câu hỏi và các đoạn tài liệu. Mô hình không tự biết một đoạn đến từ tài liệu nào, tiêu đề của nó là gì, áp dụng cho phiên bản nào hay người dùng hiện tại có quyền đọc nó, trừ khi những thông tin đó được cung cấp theo cách phù hợp.

Có thể mô tả quá trình đơn giản như sau:

```text
Tài liệu gốc
    |
    v
Trích xuất và chuẩn hóa văn bản
    |
    +----> Metadata được giữ riêng để lọc và dẫn nguồn
    |
    v
Chọn nội dung ngữ nghĩa cần biểu diễn
    |
    v
Embedding model
    |
    v
Vector + metadata trong vector store
```

Khi người dùng đặt câu hỏi, ứng dụng chuẩn hóa câu hỏi theo quy tắc tương thích, tạo vector truy vấn và tìm các vector gần nhất. Các đoạn được chọn sau đó mới được ghép vào ngữ cảnh cho chat model.

Một phép biến đổi văn bản có thể làm thay đổi vector. Ví dụ, xóa tiêu đề “Chính sách áp dụng cho khách hàng doanh nghiệp” có thể khiến nội dung phía dưới mất dấu hiệu về đối tượng áp dụng. Xóa dấu tiếng Việt có thể làm hai thuật ngữ khác nhau trở nên khó phân biệt. Thêm quá nhiều trường metadata như mã bản ghi, ngày cập nhật và tên hệ thống có thể khiến vector phản ánh các chuỗi lặp lại thay vì ý nghĩa của nội dung.

Vì vậy, mục tiêu không phải là làm văn bản ngắn nhất hoặc thêm nhiều thông tin nhất. Mục tiêu là cung cấp đầu vào rõ ràng, nhất quán và đủ ngữ cảnh để biểu diễn đúng ý nghĩa của từng chunk.

## 2. Chuẩn hóa văn bản trước khi tạo embedding

Văn bản thu thập từ PDF, Word, HTML, email hoặc hệ thống nghiệp vụ thường có định dạng không đồng nhất. Chuẩn hóa giúp giảm khác biệt kỹ thuật không mang ý nghĩa, đồng thời giữ lại các yếu tố có giá trị đối với truy xuất.

### 2.1. Chuẩn hóa mã hóa và Unicode

Một ký tự tiếng Việt có thể được biểu diễn bằng một mã ký tự dựng sẵn hoặc một chuỗi ký tự cơ sở kết hợp dấu. Hai chuỗi nhìn giống nhau trên màn hình nhưng khác dạng Unicode có thể gây khác biệt khi so sánh hoặc xử lý văn bản.

Có thể chuẩn hóa Unicode về dạng NFC để đưa các biểu diễn tương đương về dạng nhất quán. Cần thực hiện nhất quán cho cả tài liệu và câu hỏi. Việc chuẩn hóa Unicode không đồng nghĩa với xóa dấu tiếng Việt.

Ví dụ:

- Giữ nguyên dấu trong “bảo hiểm”, “bảo mật” và “bão”.
- Chuẩn hóa các dạng Unicode tương đương về cùng biểu diễn.
- Không chuyển toàn bộ tiếng Việt thành ASCII nếu chưa có thí nghiệm chứng minh cách đó có lợi cho mô hình và miền dữ liệu.

Với dữ liệu đa ngôn ngữ, cần giữ nguyên các ký tự thuộc hệ chữ khác và kiểm tra các trường hợp tên riêng, ký hiệu kỹ thuật hoặc văn bản kết hợp nhiều ngôn ngữ.

### 2.2. Chuẩn hóa khoảng trắng và cấu trúc dòng

Có thể thống nhất kiểu xuống dòng, bỏ khoảng trắng thừa ở đầu/cuối dòng và giảm các chuỗi dấu cách không cần thiết. Tuy nhiên, không nên gộp mọi dòng thành một đoạn liên tục.

Tiêu đề, danh sách, bảng và ranh giới đoạn thường mang thông tin cấu trúc. Ví dụ, các dòng “Điều kiện”, “Ngoại lệ” và “Cách xử lý” cần được giữ riêng hoặc chuyển thành cấu trúc dễ đọc. Nếu nối chúng thành một câu dài, quan hệ giữa nhãn và nội dung có thể bị mờ.

Với bảng, nên giữ tên cột cùng giá trị tương ứng. Thay vì embedding các ô số rời rạc, có thể chuyển từng hàng thành câu có nhãn:

```text
Loại khách hàng: Doanh nghiệp
Mức phí vận chuyển: 0 đồng
Điều kiện: Đơn hàng từ 2.000.000 đồng
```

Cách chuyển đổi phải giữ đúng đơn vị, điều kiện và quan hệ giữa các cột.

### 2.3. Làm sạch nội dung trích xuất và OCR

PDF hoặc ảnh quét có thể tạo ra lỗi như ký tự nhận dạng nhầm, từ bị ngắt giữa dòng, tiêu đề lặp lại ở mỗi trang hoặc thứ tự đọc sai. Những lỗi này làm giảm chất lượng embedding vì mô hình nhận văn bản không giống nội dung gốc.

Các thao tác thường hữu ích:

- Ghép từ bị ngắt dòng khi xác định chắc chắn đó là lỗi trình bày.
- Loại bỏ header/footer lặp lại không mang ý nghĩa đối với truy vấn.
- Sửa lỗi OCR theo quy tắc có thể kiểm tra, giữ lại bản gốc để đối chiếu.
- Khôi phục thứ tự đọc của cột và bảng.
- Giữ tiêu đề, chú thích, đơn vị đo và nội dung cảnh báo có ý nghĩa.

Không tự động xóa mọi dòng ngắn, ký hiệu hoặc số. Một mã lỗi, số điều khoản, số phiên bản hay số hiệu tiêu chuẩn có thể là thông tin mà người dùng truy vấn chính xác.

### 2.4. Xử lý chữ hoa, chữ thường và dấu câu

Việc chuyển chữ hoa thành chữ thường có thể giảm khác biệt không cần thiết đối với văn bản thông thường. Tuy nhiên, một số miền có tên viết tắt, mã định danh, tên lớp Java, biến môi trường và mã sản phẩm phân biệt chữ hoa/chữ thường.

Ví dụ, các chuỗi như ``JWT``, ``HTTP``, ``spring.ai.vectorstore`` hoặc ``RAG-API-401`` có thể cần được giữ nguyên. Dấu gạch nối, dấu chấm, dấu gạch dưới và dấu hai chấm cũng có thể là một phần của định danh.

Không nên xóa toàn bộ dấu câu theo một quy tắc chung. Dấu câu giúp phân tách câu, điều kiện, danh sách và biểu thức kỹ thuật. Hãy chỉ chuẩn hóa những khác biệt trình bày thực sự không làm thay đổi nghĩa.

### 2.5. Loại bỏ nội dung lặp và phần không hữu ích

Một tài liệu có thể chứa banner, thông tin bản quyền, menu điều hướng hoặc chân trang giống nhau trên mọi trang. Những phần lặp lại này có thể chiếm nhiều vị trí trong embedding và làm các chunk khác nhau trở nên giống nhau không cần thiết.

Có thể loại bỏ phần lặp khi đã xác định rõ đó là nội dung trình bày. Cần thận trọng với các đoạn giống nhau nhưng có vai trò nghiệp vụ, ví dụ cảnh báo bảo mật, điều kiện áp dụng chung hoặc định nghĩa được nhắc lại có chủ đích. Nếu xóa chúng, chunk có thể mất ngữ cảnh cần thiết.

### 2.6. Chuẩn hóa theo loại nội dung

Không nên áp dụng cùng một bộ quy tắc cho mọi tài liệu. Một số ví dụ:

| Loại nội dung | Nên giữ hoặc xử lý | Rủi ro khi làm sạch quá mức |
|---|---|---|
| Tài liệu chính sách | Tiêu đề, điều khoản, phạm vi, ngày hiệu lực, ngoại lệ | Mất điều kiện hoặc nhầm phiên bản |
| Tài liệu kỹ thuật | Tên API, mã lỗi, phiên bản, đoạn code và cấu hình | Hỏng định danh hoặc cú pháp |
| Bảng dữ liệu | Tên cột, đơn vị, quan hệ hàng-cột | Số liệu mất ý nghĩa |
| Tài liệu OCR | Thứ tự đọc, tiêu đề, chú thích, từ bị ngắt dòng | Nội dung sai hoặc thiếu |
| FAQ | Cặp câu hỏi-trả lời và chủ đề | Câu trả lời tách khỏi câu hỏi |
| Email hoặc biên bản | Người nói theo vai trò, thời điểm và chủ đề cần thiết | Mất ngữ cảnh hội thoại hoặc lộ dữ liệu cá nhân |

## 3. Metadata có thể ảnh hưởng đến embedding theo hai cách

Cần phân biệt rõ hai cơ chế:

1. **Metadata được giữ riêng:** lưu cùng tài liệu để lọc, phân quyền, quản lý phiên bản, hiển thị nguồn hoặc dẫn đến vị trí gốc. Các trường này không nhất thiết được chuyển thành văn bản để tạo embedding.
2. **Metadata được đưa vào văn bản embedding:** chọn một số trường có giá trị ngữ nghĩa, ghép chúng với nội dung chunk trước khi tạo vector. Nhờ vậy, vector có thể phản ánh thêm chủ đề, loại tài liệu hoặc phạm vi nghiệp vụ.

Trong Spring AI, ``Document`` tách nội dung văn bản và metadata thành các phần riêng. Cách một vector store hoặc integration tạo embedding từ ``Document`` phụ thuộc implementation và phiên bản. Không nên mặc định rằng mọi giá trị trong metadata map tự động được nối vào văn bản embedding. Nếu muốn một trường metadata tác động đến vector, hãy chủ động tạo văn bản đầu vào có chứa trường đó và xác minh đường đi dữ liệu trong phiên bản đang dùng.

### 3.1. Metadata ngữ nghĩa nên cân nhắc đưa vào

Những trường có thể giúp mô hình hiểu chunk đang nói về điều gì:

- Tiêu đề tài liệu hoặc tên chủ đề.
- Tên chương, mục hoặc tiêu đề gần nhất của chunk.
- Loại nội dung, chẳng hạn hướng dẫn, chính sách, FAQ hoặc tài liệu API.
- Tên sản phẩm, dịch vụ, thành phần hoặc miền nghiệp vụ.
- Đối tượng áp dụng nếu đối tượng đó là một phần ý nghĩa của nội dung.
- Tên quy trình hoặc thuật ngữ chuyên môn cần thiết để hiểu đoạn trích.

Ví dụ, một chunk chỉ có nội dung “Thời hạn mặc định là 30 ngày” rất thiếu ngữ cảnh. Nếu thêm tiêu đề và mục, nội dung embedding có thể trở thành:

```text
Tài liệu: Chính sách lưu trữ dữ liệu
Mục: Nhật ký ứng dụng
Loại nội dung: Quy định vận hành

Nội dung:
Thời hạn lưu nhật ký ứng dụng mặc định là 30 ngày để phục vụ điều tra sự cố.
```

Thông tin “Nhật ký ứng dụng” giúp phân biệt đoạn này với các quy định lưu trữ hồ sơ khách hàng, bản sao lưu hoặc dữ liệu giao dịch. Metadata được chọn đã bổ sung ngữ cảnh có ý nghĩa, thay vì chỉ thêm mã kỹ thuật.

### 3.2. Metadata thường nên giữ riêng để lọc hoặc quản lý

Một số trường chủ yếu phục vụ truy vấn có điều kiện, định danh hoặc vận hành:

| Trường metadata | Mục đích thường gặp | Có nên đưa vào embedding? |
|---|---|---|
| ``tenant_id`` | Cô lập dữ liệu theo khách hàng/tổ chức | Giữ riêng và dùng để lọc ở phía server |
| ``access_roles`` | Kiểm soát quyền đọc | Giữ riêng; không dùng vector thay thế kiểm tra quyền |
| ``document_id`` | Định danh và cập nhật tài liệu | Thường giữ riêng |
| ``source_uri`` | Mở nguồn gốc hoặc dẫn nguồn | Giữ riêng; có thể đưa tên nguồn có ý nghĩa vào văn bản |
| ``page_number`` | Xác định vị trí trích dẫn | Giữ riêng để hiển thị chính xác |
| ``version`` | Lọc phiên bản tài liệu | Giữ riêng và dùng để lọc; chỉ đưa nhãn phiên bản vào văn bản nếu nó có ý nghĩa với truy vấn |
| ``effective_from``, ``effective_to`` | Kiểm tra thời gian hiệu lực | Giữ riêng để lọc theo thời điểm |
| ``ingested_at`` | Theo dõi thời điểm nạp | Thường giữ riêng |
| ``checksum`` | Phát hiện nội dung thay đổi | Giữ riêng |
| ``embedding_profile`` | Theo dõi quy tắc và mô hình tạo vector | Giữ riêng để quản lý chỉ mục |

Không nên đưa mã tenant, danh sách quyền, token, bí mật hoặc thông tin cá nhân vào văn bản embedding chỉ vì chúng đang có sẵn trong metadata. Các trường này thường không giúp tìm kiếm ngữ nghĩa và có thể làm lộ thông tin nếu nội dung được gửi đến dịch vụ embedding bên ngoài.

Quan trọng hơn, việc một vector chứa thông tin về tenant hoặc quyền truy cập không tạo ra ranh giới bảo mật. Ứng dụng phải áp dụng bộ lọc theo danh tính đã xác thực ở phía server hoặc dùng cơ chế cô lập dữ liệu phù hợp. Không dựa vào similarity score hay prompt để ngăn truy cập trái phép.

## 4. Thiết kế văn bản embedding có cấu trúc

Khi chọn metadata để đưa vào embedding, hãy tạo một mẫu văn bản nhất quán. Nhãn trường giúp mô hình phân biệt giá trị nào là tiêu đề, mục, sản phẩm hoặc nội dung chính. Không nên ghép các giá trị rời rạc thành một chuỗi khó hiểu.

Một mẫu đơn giản:

```text
Tiêu đề: {title}
Mục: {section}
Loại tài liệu: {document_type}
Sản phẩm: {product_name}

Nội dung:
{normalized_chunk}
```

Không phải trường nào cũng cần xuất hiện trong mọi tài liệu. Nếu một trường trống, hãy bỏ nhãn đó thay vì tạo các dòng “Sản phẩm: null” hoặc “Mục: không xác định” lặp lại trong hàng nghìn chunk. Giá trị chuẩn hóa nên ngắn gọn và có nghĩa với người đọc.

Ví dụ, giả sử có hai chunk:

**Chunk A**

```text
Tiêu đề: Hướng dẫn tích hợp thanh toán
Mục: Xác thực webhook
Loại tài liệu: Hướng dẫn kỹ thuật

Nội dung:
Máy chủ cần kiểm tra chữ ký webhook trước khi xử lý sự kiện thanh toán.
```

**Chunk B**

```text
Tiêu đề: Hướng dẫn tích hợp thanh toán
Mục: Xử lý hoàn tiền
Loại tài liệu: Hướng dẫn kỹ thuật

Nội dung:
Chỉ thực hiện hoàn tiền sau khi xác minh trạng thái giao dịch và quyền của người yêu cầu.
```

Nếu chỉ embedding phần nội dung ngắn, hai chunk có thể thiếu ngữ cảnh để phân biệt khi câu hỏi chỉ nói “xác minh trước khi xử lý”. Tiêu đề và mục giúp xác định phạm vi của từng chunk. Tuy vậy, thêm metadata cũng làm tăng số token và có thể khiến nhiều chunk cùng tài liệu giống nhau hơn. Cần đo tác động thay vì mặc định rằng thêm nhiều trường sẽ tốt hơn.

### 4.1. Giữ metadata nhất quán ở cấp chunk

Khi chia một tài liệu thành nhiều chunk, mỗi chunk thường cần kế thừa các metadata cấp tài liệu như mã nguồn, phiên bản, loại tài liệu, tenant và trạng thái hiệu lực. Metadata cấp chunk có thể bổ sung trang, mục hoặc vị trí bắt đầu-kết thúc.

Cần tránh trường hợp một chunk được tạo từ trang của tài liệu A nhưng lại mang metadata của tài liệu B do lỗi ghép dữ liệu. Nên có quy tắc xác định metadata kế thừa, metadata riêng của chunk và cách xử lý khi một chunk đi qua ranh giới mục hoặc trang.

Nếu chunk chứa nhiều mục khác nhau, có thể cân nhắc chia lại hoặc ghi rõ nhiều nhãn mục. Không gán một tiêu đề duy nhất khi nó không còn đại diện cho toàn bộ nội dung.

### 4.2. Giữ bản gốc và phiên bản chuẩn hóa

Không ghi đè tài liệu gốc bằng văn bản đã làm sạch. Nên lưu hoặc có thể tái tạo:

- Tệp và nội dung nguồn.
- Văn bản sau trích xuất.
- Văn bản chuẩn hóa.
- Văn bản cuối cùng dùng để embedding.
- Metadata nguồn và metadata đã chuẩn hóa.
- Phiên bản pipeline chuẩn hóa và embedding profile.

Điều này giúp kiểm tra khi kết quả truy xuất sai, so sánh cách xử lý trước và sau thay đổi, đồng thời tái tạo chỉ mục khi cần.

## 5. Áp dụng trong pipeline Spring AI

Spring AI cung cấp ``Document`` để biểu diễn nội dung cùng metadata và ``VectorStore`` để lưu, tìm kiếm tài liệu. Khi tích hợp, cần xác định chính xác chuỗi nào được dùng để tạo embedding.

Ví dụ minh họa dưới đây tạo văn bản embedding từ các trường ngữ nghĩa đã chọn, trong khi metadata vận hành được lưu riêng:

```java
String normalizedChunk = normalizer.normalize(extractedChunk);

String embeddingText = """
        Tiêu đề: %s
        Mục: %s
        Loại tài liệu: %s

        Nội dung:
        %s
        """.formatted(title, section, documentType, normalizedChunk);

Map<String, Object> metadata = Map.of(
        "document_id", documentId,
        "source_uri", sourceUri,
        "page_number", pageNumber,
        "tenant_id", tenantId,
        "version", documentVersion,
        "normalization_profile", "vi-text-v2",
        "embedding_profile", "rag-embedding-v1"
);

Document document = new Document(embeddingText, metadata);
vectorStore.add(List.of(document));
```

Đây là ví dụ khái niệm; constructor và cách cấu hình bean phụ thuộc phiên bản Spring AI. Trong cấu hình thông thường, vector store nhận nội dung của ``Document`` để tạo embedding và lưu metadata đi kèm. Cần kiểm tra implementation cụ thể để xác nhận nó có sử dụng metadata map trong bước embedding hay không. Việc chủ động tạo ``embeddingText`` giúp những trường ngữ nghĩa đã chọn xuất hiện rõ trong nội dung đầu vào.

Ở thời điểm truy vấn, chuẩn hóa câu hỏi bằng quy tắc phù hợp và tạo truy vấn cho vector store:

```java
String normalizedQuestion = normalizer.normalizeQuery(question);

SearchRequest request = SearchRequest.builder()
        .query(normalizedQuestion)
        .topK(5)
        .build();

List<Document> candidates = vectorStore.similaritySearch(request);
```

Cú pháp tìm kiếm và lọc metadata có thể khác theo phiên bản. Nếu cần lọc theo tenant, trạng thái hiệu lực hoặc quyền truy cập, hãy áp dụng điều kiện lọc được xây dựng từ thông tin đã xác thực ở server. Không nhận trực tiếp tenant hoặc quyền từ nội dung câu hỏi của người dùng.

Trong ứng dụng thực tế, nên tách các trách nhiệm thành những thành phần dễ kiểm thử:

1. **Text extractor:** đọc PDF, HTML, Word hoặc nguồn dữ liệu khác và giữ lại cấu trúc cần thiết.
2. **Normalizer:** chuẩn hóa Unicode, khoảng trắng, cấu trúc và lỗi trích xuất theo profile.
3. **Metadata mapper:** tạo metadata cấp tài liệu và cấp chunk từ nguồn đáng tin cậy.
4. **Embedding text builder:** chọn và ghép các trường ngữ nghĩa vào nội dung embedding.
5. **Indexer:** tạo embedding, ghi vector và metadata vào vector store.
6. **Retriever:** chuẩn hóa truy vấn, áp dụng bộ lọc quyền và tìm các chunk ứng viên.
7. **Citation resolver:** dùng metadata nguồn và vị trí để tạo trích dẫn có thể kiểm chứng.

Các thành phần này giúp quan sát được văn bản trước và sau chuẩn hóa, đồng thời xác định thay đổi nào đã tác động đến kết quả truy xuất.

## 6. Những lỗi thiết kế thường gặp

| Lỗi | Tác động | Cách xử lý |
|---|---|---|
| Xóa dấu tiếng Việt hàng loạt | Làm mất khác biệt giữa các từ và giảm chất lượng ngữ nghĩa | Giữ dấu; chỉ thử biến đổi này khi có tập đánh giá chứng minh lợi ích |
| Xóa tiêu đề và heading | Chunk mất chủ đề và phạm vi | Kế thừa tiêu đề gần nhất hoặc ghép nhãn mục vào embedding text |
| Xóa mọi số và dấu câu | Mất mã lỗi, phiên bản, điều kiện và đơn vị | Giữ định danh, số liệu và dấu câu có ý nghĩa |
| Ghép toàn bộ metadata vào nội dung | Nhiễu vector, tăng token và có thể đưa dữ liệu nhạy cảm vào embedding | Chọn trường có giá trị ngữ nghĩa; giữ metadata vận hành riêng |
| Cho rằng metadata map tự động được embedding | Thiếu thông tin ngữ nghĩa dù metadata vẫn được lưu | Kiểm tra implementation và tạo embedding text tường minh khi cần |
| Dùng metadata thay cho bộ lọc quyền | Có thể trả về tài liệu ngoài phạm vi truy cập | Lọc phía server hoặc cô lập dữ liệu trước khi đưa kết quả cho mô hình |
| Chuẩn hóa tài liệu và truy vấn không nhất quán | Khoảng cách vector có thể thay đổi ngoài dự kiến | Dùng profile tương thích và kiểm thử cả hai luồng |
| Thay profile nhưng giữ vector cũ | Chỉ mục chứa các vector được tạo từ quy tắc khác nhau | Version hóa profile và lập chỉ mục lại khi đầu vào embedding thay đổi |
| Xóa nội dung lặp mà không kiểm tra | Mất cảnh báo hoặc điều kiện áp dụng chung | Chỉ loại bỏ phần trình bày đã được xác nhận là dư thừa |

Một lỗi đặc biệt khó phát hiện là chuẩn hóa làm văn bản trông gọn hơn nhưng xóa mất thông tin quyết định câu trả lời. Ví dụ, bỏ cụm “chỉ áp dụng cho môi trường thử nghiệm” có thể khiến một chunk bị hiểu nhầm là quy định cho môi trường sản xuất. Vì vậy, kiểm tra chất lượng văn bản sau chuẩn hóa cần có cả người đọc và các truy vấn đánh giá đại diện.

## 7. Đo tác động bằng thí nghiệm có kiểm soát

Không thể kết luận một profile chuẩn hóa tốt hơn chỉ bằng cách nhìn vector hoặc một vài kết quả tìm kiếm. Cần dùng cùng một tập tài liệu, câu hỏi và embedding model để so sánh các biến thể.

### 7.1. Tạo các biến thể đối chứng

Có thể bắt đầu với bốn cấu hình:

| Biến thể | Nội dung đưa vào embedding | Mục đích |
|---|---|---|
| A — Baseline | Văn bản trích xuất gần nguyên bản | Mốc so sánh |
| B — Normalized | Văn bản đã chuẩn hóa Unicode, khoảng trắng và lỗi trình bày | Đo tác động của chuẩn hóa |
| C — Contextual | Văn bản chuẩn hóa cộng tiêu đề và mục | Đo tác động của ngữ cảnh cấu trúc |
| D — Selected metadata | Cấu hình C cộng một số trường ngữ nghĩa như loại tài liệu hoặc sản phẩm | Đo lợi ích của metadata được chọn |

Giữ cố định kích thước chunk, overlap, embedding model, metric, top-k và bộ câu hỏi trong một lượt so sánh. Nếu thay nhiều yếu tố cùng lúc, sẽ khó xác định yếu tố nào tạo ra khác biệt.

### 7.2. Đánh giá chất lượng truy xuất

Chuẩn bị câu hỏi và các chunk bằng chứng đã được người hiểu nghiệp vụ xác nhận. Đo ít nhất:

- **Recall@k:** tỷ lệ câu hỏi có đoạn bằng chứng cần thiết xuất hiện trong top-k.
- **Precision@k:** tỷ lệ kết quả top-k thực sự liên quan.
- **MRR hoặc nDCG:** mức ưu tiên của các kết quả quan trọng.
- **Scope accuracy:** kết quả có đúng đối tượng, sản phẩm, phiên bản và phạm vi áp dụng không.
- **Filter correctness:** kết quả có tuân thủ tenant và quyền truy cập không.

Một profile có thể tăng Recall@k nhưng giảm Precision@k do nhiều chunk cùng tiêu đề được xếp gần nhau. Cần xem cả chất lượng và thứ tự kết quả, không chỉ số lượng tài liệu tìm thấy.

### 7.3. Đánh giá câu trả lời cuối cùng

Sau khi chọn cấu hình retrieval, kiểm tra ảnh hưởng đến câu trả lời của chat model:

- Tính đúng và đầy đủ của câu trả lời.
- Mức độ từng nhận định được bằng chứng hỗ trợ.
- Độ chính xác của trích dẫn và vị trí nguồn.
- Khả năng nhận biết thiếu bằng chứng và từ chối đúng lúc.
- Độ trễ, số token và chi phí tạo embedding/truy xuất/sinh câu trả lời.

Metadata được đưa vào embedding có thể giúp truy xuất đúng chủ đề nhưng không tự bảo đảm chat model dẫn nguồn chính xác. Trích dẫn vẫn phải được tạo từ metadata nguồn đã lưu và kiểm tra với nội dung thực tế.

### 7.4. Kiểm tra cả trường hợp truy vấn khó

Tập đánh giá nên có:

- Câu hỏi dùng từ đồng nghĩa hoặc diễn đạt khác tiêu đề.
- Câu hỏi chứa mã, tên API, số phiên bản và ký hiệu.
- Câu hỏi tiếng Việt tìm tài liệu tiếng Anh hoặc ngược lại.
- Tài liệu có nhiều mục gần nhau nhưng phạm vi khác nhau.
- Tài liệu cũ và mới có nội dung tương tự.
- Câu hỏi không có câu trả lời trong kho.
- Người dùng chỉ có quyền truy cập một phần tài liệu.

Chia tập dữ liệu thành phần phát triển và phần kiểm thử giữ riêng. Dùng tập phát triển để điều chỉnh profile; dùng tập kiểm thử để xác nhận kết quả cuối cùng, tránh tối ưu quá mức cho những câu hỏi đã biết.

## 8. Quản lý phiên bản chuẩn hóa và tái lập chỉ mục

Chuẩn hóa văn bản và cách ghép metadata là một phần của quy trình tạo embedding. Khi thay đổi các quy tắc này, vector mới có thể không còn tương thích với vector cũ về mặt ngữ nghĩa, ngay cả khi embedding model không đổi.

Nên lưu các thông tin sau cho mỗi lần lập chỉ mục:

- Phiên bản parser hoặc bộ trích xuất.
- Phiên bản normalization profile.
- Quy tắc chọn metadata và phiên bản embedding text template.
- Tên, phiên bản và số chiều embedding model.
- Cấu hình chunking, overlap và bộ lọc dữ liệu.
- Phiên bản tài liệu nguồn và thời điểm lập chỉ mục.

Khi thay đổi chỉ tác động đến metadata vận hành được giữ riêng, có thể chỉ cần cập nhật metadata nếu vector store hỗ trợ thao tác đó và nội dung embedding không đổi. Khi thay đổi nội dung chuẩn hóa, trường ngữ nghĩa được ghép vào embedding text, chunking hoặc embedding model, cần tạo lại vector cho các chunk chịu ảnh hưởng. Không trộn vector cũ và mới mà không có kế hoạch tương thích và kiểm soát phiên bản.

Quy trình cập nhật nên bảo đảm không có khoảng thời gian mà ứng dụng truy vấn nhầm chỉ mục đang xây dựng dở. Có thể tạo chỉ mục mới theo profile mới, kiểm tra số lượng bản ghi và chất lượng truy xuất, sau đó chuyển ứng dụng sang chỉ mục mới. Việc xóa chỉ mục cũ cần theo chính sách lưu giữ và quy trình khôi phục của hệ thống.

## 9. Nguyên tắc lựa chọn thực tế

Khi quyết định có nên chuẩn hóa hoặc đưa metadata vào embedding, hãy tự hỏi:

1. Thông tin này có giúp phân biệt ý nghĩa của chunk đối với câu hỏi không?
2. Thông tin đó có ổn định và đáng tin cậy trong nguồn dữ liệu không?
3. Nó có thể được xử lý tốt hơn bằng bộ lọc metadata thay vì similarity search không?
4. Việc đưa nó vào embedding có làm lộ dữ liệu nhạy cảm hoặc tăng chi phí không?
5. Có thể đo lợi ích bằng một tập truy vấn và bằng chứng chuẩn không?
6. Có thể tái tạo vector khi quy tắc chuẩn hóa hoặc mẫu ghép metadata thay đổi không?

Chuẩn hóa tốt loại bỏ khác biệt kỹ thuật không cần thiết nhưng giữ nguyên ngữ nghĩa. Metadata tốt bổ sung đúng ngữ cảnh cho embedding và hỗ trợ lọc, phân quyền, quản lý nguồn ở nơi phù hợp. Khi hai phần được thiết kế tách bạch, version hóa và đánh giá có kiểm soát, pipeline RAG có thể truy xuất đúng phạm vi hơn, tạo trích dẫn đáng tin cậy hơn và duy trì được khả năng tái lập thí nghiệm.
