# Phân biệt nội dung được nhúng với metadata chỉ dùng để lưu trữ

Khi đưa tài liệu vào một vector store trong Spring AI, mỗi Document thường mang hai nhóm dữ liệu có mục đích khác nhau: phần văn bản làm đầu vào cho mô hình embedding và phần metadata mô tả tài liệu để lưu trữ, lọc, phân quyền hoặc truy vết. Hiểu ranh giới này giúp hệ thống tạo vector có ý nghĩa, tìm kiếm đúng phạm vi và quản lý dữ liệu dễ dàng.

Nội dung được nhúng quyết định vector đại diện cho điều gì. Metadata cung cấp thông tin cấu trúc và ngữ cảnh để ứng dụng quản lý bản ghi. Metadata không tự động trở thành một phần của văn bản được nhúng chỉ vì nó nằm trong cùng một Document. Nếu một thuộc tính cần ảnh hưởng đến ý nghĩa vector, ứng dụng phải chủ động đưa thông tin đó vào nội dung embedding theo cách có chủ đích.

Trong module SPRING_AI_EMBEDDINGS_VECTOR_STORE, sự phân biệt này đặc biệt quan trọng khi xử lý tài liệu, chia chunk, gắn nguồn, lọc theo tenant hoặc loại tài liệu, tích hợp PGvector và đánh giá chất lượng truy xuất.

## 1. Hai nhóm dữ liệu trong một Document

Một tài liệu dùng cho tìm kiếm vector thường có:

- **Nội dung (text):** câu, đoạn văn hoặc chunk mang thông tin mà người dùng có thể muốn tìm. Đây thường là đầu vào để EmbeddingModel tạo vector.
- **Metadata:** các thuộc tính mô tả hoặc quản lý nội dung, chẳng hạn mã tài liệu, nguồn, số trang, loại tài liệu, ngôn ngữ, tenant, thời điểm cập nhật hoặc trạng thái xử lý.

Ví dụ một đoạn trong tài liệu chính sách:

~~~text
Nội dung:
Khách hàng có thể yêu cầu hoàn tiền trong vòng bảy ngày kể từ khi nhận hàng,
với điều kiện sản phẩm còn nguyên trạng và có hóa đơn mua hàng.

Metadata:
documentId = "policy-2026"
source = "refund-policy.pdf"
page = 3
section = "Điều kiện hoàn tiền"
language = "vi"
tenantId = "tenant-a"
documentType = "policy"
~~~

Phần nội dung mô tả quy tắc hoàn tiền. Metadata cho biết đoạn đó đến từ tài liệu nào, ở trang nào, thuộc loại tài liệu nào và nằm trong phạm vi dữ liệu của tenant nào. Một truy vấn như “Tôi có thể lấy lại tiền trong bao lâu?” cần so sánh với phần nội dung về thời hạn hoàn tiền. Các thuộc tính nguồn và tenant thường phục vụ lọc, phân quyền hoặc hiển thị kết quả.

## 2. Nội dung nào nên được đưa vào embedding?

Nên đưa vào embedding những thông tin có giá trị ngữ nghĩa đối với câu hỏi mà hệ thống cần trả lời. Mục tiêu là để vector đại diện cho ý nghĩa của đoạn tài liệu một cách đủ rõ ràng.

Các thành phần thường nên có trong nội dung embedding:

- Câu hoặc đoạn giải thích chứa thông tin chính.
- Tiêu đề hoặc tên mục cần thiết để hiểu đoạn văn khi tách khỏi tài liệu gốc.
- Chủ thể, đối tượng, điều kiện và phạm vi áp dụng nếu chúng không xuất hiện rõ trong chính đoạn văn.
- Định nghĩa hoặc phần mở rộng thuật ngữ viết tắt khi thiếu chúng sẽ làm đoạn văn khó hiểu.
- Ngữ cảnh ngắn giúp phân biệt một thuật ngữ có nhiều nghĩa.

Ví dụ, một chunk chỉ có câu “Thời hạn là bảy ngày kể từ khi nhận hàng” có thể thiếu ngữ cảnh nếu đứng riêng. Có thể bổ sung tiêu đề vào phần văn bản được nhúng:

~~~text
Chính sách hoàn tiền - Thời hạn yêu cầu:
Khách hàng có thể yêu cầu hoàn tiền trong vòng bảy ngày kể từ khi nhận hàng.
~~~

Tiêu đề giúp mô hình nhận biết câu này nói về hoàn tiền. Nếu chỉ lưu tiêu đề trong metadata, vector được tạo từ câu văn có thể không thể hiện rõ chủ đề đó.

Không nên nhồi mọi thuộc tính quản lý vào văn bản embedding. Mã bản ghi ngẫu nhiên, đường dẫn file nội bộ, dấu thời gian nhập kho hoặc cờ trạng thái kỹ thuật thường không giúp mô hình hiểu ý nghĩa nội dung. Những giá trị này phù hợp hơn với metadata.

### 2.1. Khi nào nên đưa thuộc tính vào cả hai nơi?

Một thuộc tính có thể vừa là metadata để lọc, vừa là ngữ cảnh ngữ nghĩa có ích cho tìm kiếm. Ví dụ, tên sản phẩm, tên dịch vụ, tiêu đề chương hoặc tên chính sách có thể cần xuất hiện trong nội dung embedding để người dùng tìm theo tên đó.

Giả sử tài liệu có metadata:

~~~json
{
  "productName": "Máy lọc nước A",
  "category": "Thiết bị gia dụng",
  "sku": "WF-2048"
}
~~~

Nếu người dùng thường hỏi “Máy lọc nước A có thay lõi được không?”, tên sản phẩm nên xuất hiện trong nội dung embedding của đoạn mô tả khả năng thay lõi. Metadata productName vẫn hữu ích để lọc theo sản phẩm hoặc hiển thị thông tin có cấu trúc. SKU có thể được giữ trong metadata để khớp chính xác, đồng thời có thể được đưa vào nội dung nếu người dùng thường tìm bằng mã SKU và ứng dụng muốn vector search hỗ trợ trường hợp đó. Với mã định danh chính xác, nên cân nhắc thêm tìm kiếm từ khóa hoặc bộ lọc metadata.

Quy tắc thực tế là: nếu một thuộc tính cần ảnh hưởng đến ý nghĩa mà vector biểu diễn, hãy đưa nó vào nội dung embedding một cách có kiểm soát; nếu thuộc tính cần phục vụ lọc, định danh, sắp xếp, phân quyền hoặc truy vết, hãy lưu nó trong metadata. Có thể dùng cả hai khi hai mục đích đều cần thiết.

## 3. Metadata không tự động được nhúng

Trong Spring AI, Document tách phần văn bản và metadata thành các trường riêng. Khi EmbeddingModel nhận một chuỗi, mô hình chỉ xử lý chuỗi đó. Với luồng làm việc thông thường của VectorStore, embedding được tạo từ phần nội dung văn bản của Document; metadata được lưu cùng tài liệu để phục vụ truy xuất và các thao tác khác.

Ví dụ:

~~~java
Document document = Document.builder()
    .id("policy-2026-page-3-chunk-1")
    .text("""
        Chính sách hoàn tiền - Thời hạn yêu cầu:
        Khách hàng có thể yêu cầu hoàn tiền trong vòng bảy ngày kể từ khi nhận hàng.
        """)
    .metadata(Map.of(
        "source", "refund-policy.pdf",
        "page", 3,
        "language", "vi",
        "tenantId", "tenant-a",
        "documentType", "policy"
    ))
    .build();

vectorStore.add(List.of(document));
~~~

Trong ví dụ này, văn bản sau khi ghép tiêu đề và câu chính là nội dung được đưa vào embedding. Các giá trị source, page, language, tenantId và documentType là metadata đi kèm. VectorStore lưu tài liệu theo cơ chế của backend và sử dụng EmbeddingModel được cấu hình để tạo vector.

Nếu gọi trực tiếp:

~~~java
float[] vector = embeddingModel.embed(
    "Khách hàng có thể yêu cầu hoàn tiền trong vòng bảy ngày."
);
~~~

thì mô hình chỉ nhận đúng chuỗi được truyền vào. Nó không biết metadata source, page hay tenantId của một Document khác. Muốn một thông tin xuất hiện trong vector, phải đưa thông tin đó vào chuỗi đầu vào hoặc cấu trúc văn bản mà ứng dụng chủ động xây dựng.

Lưu ý: ví dụ dùng Document builder để minh họa API theo các phiên bản Spring AI hiện đại. Kiểm tra cách khởi tạo Document và chữ ký phương thức tương ứng với phiên bản mà dự án quản lý qua BOM.

## 4. Metadata dùng để làm gì?

Metadata có giá trị lớn ngay cả khi không tham gia vào embedding. Nó cho phép ứng dụng quản lý vòng đời tài liệu và giới hạn tập kết quả trước hoặc trong khi truy xuất.

### 4.1. Truy vết nguồn

Metadata như source, documentId, page, section hoặc chunkIndex giúp xác định kết quả đến từ đâu. Khi hệ thống RAG trả lời người dùng, ứng dụng có thể dùng các trường này để hiển thị tên tài liệu, số trang hoặc liên kết tới nguồn.

Không nên chỉ lưu nội dung chunk rồi bỏ nguồn gốc. Nếu không có định danh và vị trí trong tài liệu, việc kiểm tra câu trả lời, sửa nội dung hoặc xóa dữ liệu cũ sẽ khó khăn.

### 4.2. Lọc theo phạm vi dữ liệu

Metadata cho phép tìm kiếm trong một tập con phù hợp, ví dụ:

- Chỉ tìm tài liệu tiếng Việt.
- Chỉ tìm nhóm tài liệu chính sách.
- Chỉ tìm tài liệu thuộc một tenant.
- Chỉ tìm bản ghi đang có hiệu lực hoặc được phép sử dụng.
- Giới hạn theo loại nguồn hoặc phiên bản tài liệu.

Ví dụ truy vấn tìm kiếm khái quát:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Điều kiện để được hoàn tiền là gì?")
    .topK(5)
    .filterExpression("tenantId == 'tenant-a' && documentType == 'policy'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Biểu thức lọc cụ thể và tập toán tử được hỗ trợ phụ thuộc phiên bản Spring AI cùng backend vector store. Hãy kiểm tra cú pháp filter expression mà PGvector hoặc vector store đang dùng hỗ trợ. Nếu backend không hỗ trợ một điều kiện, ứng dụng cần chọn cách thực hiện tương ứng thay vì giả định mọi metadata đều có thể lọc.

### 4.3. Phân quyền và cách ly tenant

Metadata có thể lưu tenantId, classification hoặc thuộc tính phạm vi truy cập. Tuy nhiên, chỉ lưu trường đó chưa đủ để bảo vệ dữ liệu. Ứng dụng phải tạo điều kiện lọc từ danh tính đã xác thực và quyền do máy chủ xác định.

Không nhận tenantId hoặc accessScope từ nội dung truy vấn rồi dùng trực tiếp làm căn cứ phân quyền. Người dùng không được phép tự chọn tenant khác bằng cách thay giá trị trong request. Điều kiện lọc phải được xây dựng ở phía máy chủ và áp dụng cho mọi đường truy xuất, kể cả truy vấn vector, tìm kiếm lai và các chức năng xem tài liệu theo ID.

Metadata cũng được lưu trong vector store và có thể xuất hiện trong kết quả trả về. Không đưa mật khẩu, token, khóa API hoặc bí mật vận hành vào metadata. Nếu metadata chứa thông tin nhạy cảm, cần bảo vệ quyền truy cập và chính sách lưu giữ tương ứng.

## 5. Thiết kế metadata nhất quán

Metadata nên có tên trường rõ ràng, kiểu dữ liệu ổn định và ý nghĩa thống nhất giữa các tài liệu. Một schema tham khảo:

| Trường | Kiểu dữ liệu gợi ý | Mục đích |
|---|---|---|
| documentId | String | Định danh tài liệu nguồn |
| chunkIndex | Number | Vị trí chunk trong tài liệu |
| source | String | Tên hoặc định danh nguồn |
| page | Number | Số trang nếu nguồn có phân trang |
| section | String | Tên mục hoặc tiêu đề |
| language | String | Ngôn ngữ nội dung |
| documentType | String | Loại tài liệu |
| tenantId | String | Phạm vi tenant |
| version | String hoặc Number | Phiên bản dữ liệu nguồn |
| updatedAt | Thời điểm hoặc chuỗi chuẩn hóa | Thời điểm cập nhật |

Không phải tài liệu nào cũng cần tất cả các trường. Chỉ thêm metadata có mục đích sử dụng rõ ràng. Tránh tạo nhiều khóa gần giống nhau như tenant, tenant_id và tenantId cho cùng một ý nghĩa; sự không nhất quán khiến filter expression, báo cáo và xử lý cập nhật trở nên phức tạp.

Chọn kiểu dữ liệu phù hợp. Nếu cần lọc hoặc so sánh số trang, lưu page dưới dạng số thay vì chuỗi. Nếu cần so sánh thời điểm, dùng định dạng thời gian nhất quán theo khả năng của backend. Không chuyển mọi giá trị thành chuỗi chỉ để thuận tiện lúc ingest.

### 5.1. Phân biệt dữ liệu nguồn, nội dung chunk và metadata

Một tài liệu nguồn có thể được chia thành nhiều chunk. Mỗi chunk có phần văn bản riêng để nhúng, nhưng cùng tham chiếu về một documentId và source.

Ví dụ:

| Chunk | Nội dung được nhúng | Metadata |
|---|---|---|
| 0 | Tiêu đề “Chính sách hoàn tiền” và đoạn quy định thời hạn | documentId=policy-2026, chunkIndex=0, page=3 |
| 1 | Tiêu đề “Chính sách hoàn tiền” và đoạn quy định điều kiện sản phẩm | documentId=policy-2026, chunkIndex=1, page=3 |
| 2 | Tiêu đề “Chính sách hoàn tiền” và đoạn hướng dẫn gửi yêu cầu | documentId=policy-2026, chunkIndex=2, page=4 |

Mỗi vector đại diện cho nội dung của một chunk. Metadata cho phép gom các chunk về tài liệu gốc, xác định vị trí và xử lý phiên bản. Nếu chỉ nhúng một tài liệu dài thành một vector, kết quả có thể không tập trung vào chi tiết mà câu hỏi đang cần.

## 6. Xây dựng nội dung embedding từ dữ liệu có cấu trúc

Không nên nối mọi cột trong một bản ghi vào một chuỗi rồi gửi cho mô hình. Hãy xác định trường nào chứa thông tin ngữ nghĩa và tạo văn bản có cấu trúc, dễ đọc.

Giả sử dữ liệu sản phẩm có:

~~~json
{
  "id": "P-2048",
  "name": "Máy lọc nước A",
  "description": "Thiết bị lọc nước dùng cho gia đình.",
  "features": ["thay lõi định kỳ", "cảnh báo tuổi thọ lõi"],
  "category": "Thiết bị gia dụng",
  "warehouseId": "WH-02",
  "createdAt": "2026-10-12T09:30:00Z"
}
~~~

Một cách xây dựng nội dung embedding:

~~~java
String embeddingText = """
    Tên sản phẩm: Máy lọc nước A.
    Danh mục: Thiết bị gia dụng.
    Mô tả: Thiết bị lọc nước dùng cho gia đình.
    Tính năng: thay lõi định kỳ; cảnh báo tuổi thọ lõi.
    """;

Document productDocument = Document.builder()
    .id("product-P-2048")
    .text(embeddingText)
    .metadata(Map.of(
        "productId", "P-2048",
        "category", "Thiết bị gia dụng",
        "warehouseId", "WH-02",
        "createdAt", "2026-10-12T09:30:00Z"
    ))
    .build();
~~~

Tên, mô tả và tính năng được đưa vào văn bản vì chúng giúp trả lời các câu hỏi về sản phẩm. Mã sản phẩm, kho hàng và thời điểm tạo được lưu dưới dạng metadata để định danh, lọc hoặc truy vết. Danh mục được dùng cả hai nơi vì nó có thể giúp tìm theo ý nghĩa và cũng có thể là điều kiện lọc.

Việc đưa tên trường vào văn bản giúp mô hình phân biệt giá trị. Ví dụ “Danh mục: Thiết bị gia dụng” rõ nghĩa hơn một chuỗi ghép không nhãn như “Máy lọc nước A Thiết bị gia dụng Thiết bị lọc nước dùng cho gia đình”. Tuy nhiên, mẫu văn bản cần phù hợp với mô hình, ngôn ngữ và tập truy vấn thực tế; không có một template đúng cho mọi loại dữ liệu.

## 7. Những lỗi thiết kế thường gặp

### 7.1. Nghĩ rằng metadata đã được đưa vào vector

Ứng dụng lưu title hoặc category trong metadata nhưng chỉ embedding phần body. Sau đó người dùng tìm bằng tên tiêu đề và hệ thống không đạt kết quả như mong đợi. Hãy xác định thuộc tính đó có ý nghĩa ngữ nghĩa hay chỉ là điều kiện lọc. Nếu cần tìm theo ý nghĩa, đưa nó vào nội dung embedding; nếu cần khớp chính xác, cân nhắc metadata filter hoặc tìm kiếm từ khóa.

### 7.2. Đưa quá nhiều trường kỹ thuật vào văn bản

Nối ID ngẫu nhiên, đường dẫn lưu trữ, dấu thời gian, tên máy chủ và các cờ nội bộ vào embedding có thể làm nhiễu biểu diễn. Giữ các trường đó trong metadata, trừ khi chúng thực sự là nội dung người dùng tìm kiếm.

### 7.3. Chunk thiếu ngữ cảnh

Một đoạn như “Nó có thể được thay sau sáu tháng” khó hiểu khi tách khỏi phần trước. Bổ sung tiêu đề, tên đối tượng hoặc câu giải thích ngắn vào văn bản chunk để vector mang đủ ngữ cảnh. Metadata có thể lưu section và vị trí để truy vết.

### 7.4. Metadata không nhất quán

Một tài liệu dùng documentType, tài liệu khác dùng type; nơi này lưu page dạng số, nơi khác lưu chuỗi. Các điều kiện lọc có thể bỏ sót bản ghi. Hãy chuẩn hóa schema và kiểm tra dữ liệu khi ingest.

### 7.5. Dùng metadata như cơ chế phân quyền duy nhất

Nếu client tự gửi filter tenant hoặc backend không áp dụng filter ở mọi đường truy xuất, dữ liệu giữa các tenant có thể bị lộ. Xây dựng filter từ ngữ cảnh xác thực phía máy chủ và kiểm tra quyền trước khi trả nội dung.

### 7.6. Thay đổi cách tạo embedding nhưng giữ vector cũ

Nếu thay template nội dung, thêm trường ngữ nghĩa hoặc đổi embedding model, vector mới có thể không còn tương thích về ý nghĩa với vector cũ. Cần quản lý phiên bản pipeline embedding và lập kế hoạch tái tạo vector cho các tài liệu bị ảnh hưởng.

## 8. Kiểm tra nội dung và metadata trước khi lưu

Một pipeline ingest tốt nên xác minh từng Document trước khi gửi tới VectorStore:

1. Nội dung không rỗng và không chỉ gồm ký tự định dạng hoặc dữ liệu kỹ thuật.
2. Nội dung có đủ chủ thể và ngữ cảnh để đứng độc lập sau khi chunk.
3. Những trường cần ảnh hưởng đến ngữ nghĩa đã được đưa vào văn bản embedding.
4. Metadata bắt buộc như documentId, source, tenantId và version có mặt và đúng kiểu.
5. Metadata không chứa bí mật hoặc dữ liệu không cần thiết.
6. Giá trị tenant và quyền truy cập được xác định từ nguồn tin cậy.
7. Chunk có định danh ổn định để cập nhật hoặc xóa khi tài liệu nguồn thay đổi.

Có thể ghi lại phiên bản template và embedding model trong metadata, ví dụ embeddingModel và embeddingSchemaVersion. Những trường này giúp nhận biết vector được tạo từ pipeline nào, hỗ trợ tái lập quá trình ingest và lập kế hoạch tái tạo dữ liệu khi cấu trúc thay đổi.

## 9. Đánh giá ảnh hưởng của nội dung và metadata tới truy xuất

Không nên đánh giá thiết kế chỉ bằng cách xem vector có được lưu thành công hay không. Hãy tạo tập câu hỏi đại diện và kiểm tra kết quả trong các tình huống khác nhau:

- Câu hỏi dùng từ đồng nghĩa hoặc cách diễn đạt khác với tài liệu.
- Câu hỏi nhắc đến tiêu đề, tên sản phẩm hoặc tên chính sách.
- Câu hỏi cần lọc theo tenant, ngôn ngữ hoặc loại tài liệu.
- Câu hỏi yêu cầu một mã định danh chính xác.
- Câu hỏi có từ khóa gần giống nhưng thuộc tài liệu hoặc phạm vi khác.

So sánh các phương án: chỉ embedding phần body; embedding body cùng tiêu đề; embedding thêm một số trường ngữ nghĩa; và kết hợp vector search với metadata filter. Đo tỷ lệ tài liệu liên quan xuất hiện trong top-k, thứ hạng, mức độ chính xác của kết quả và độ trễ.

Metadata filter và embedding giải quyết hai câu hỏi khác nhau. Embedding giúp xếp hạng nội dung gần với ý nghĩa truy vấn. Filter giới hạn bản ghi nào được phép hoặc cần tham gia tìm kiếm. Một bộ lọc chính xác không làm cho nội dung embedding tốt hơn; một vector có độ tương đồng cao cũng không thay thế điều kiện phân quyền.

## 10. Nguyên tắc áp dụng trong Spring AI

Khi thiết kế Document cho EmbeddingModel và VectorStore, hãy áp dụng các nguyên tắc sau:

1. Xem text là nội dung ngữ nghĩa dùng để tạo vector và metadata là dữ liệu mô tả, quản lý hoặc lọc.
2. Đưa tiêu đề, tên đối tượng và ngữ cảnh quan trọng vào text nếu người dùng cần tìm theo những thông tin đó.
3. Giữ ID, nguồn, số trang, chunk index, tenant và trạng thái trong metadata khi chúng phục vụ truy vết hoặc quản lý.
4. Dùng cả text và metadata cho một thuộc tính khi cần cả tìm kiếm ngữ nghĩa lẫn lọc có cấu trúc.
5. Chuẩn hóa tên trường, kiểu dữ liệu và quy tắc ingest giữa các tài liệu.
6. Xây dựng metadata filter từ danh tính và quyền đã xác thực ở phía máy chủ.
7. Ghi nhận phiên bản mô hình và template để có thể đánh giá, cập nhật hoặc tái tạo embedding.
8. Đo chất lượng truy xuất bằng câu hỏi thực tế trước khi chốt cách xây dựng nội dung.

Trong Spring AI, Document giúp đóng gói phần text và metadata trong cùng một đối tượng để VectorStore lưu trữ và truy xuất. Việc đặt hai nhóm dữ liệu đúng chỗ giúp EmbeddingModel biểu diễn đúng ý nghĩa cần tìm, đồng thời metadata vẫn hỗ trợ lọc, phân quyền, hiển thị nguồn và quản lý vòng đời tài liệu.
