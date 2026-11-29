# Cấu hình TokenTextSplitter và kiểm tra kết quả chia đoạn

Trong ứng dụng Retrieval-Augmented Generation (RAG) bằng Spring AI, chất lượng truy xuất phụ thuộc nhiều vào cách tài liệu được chia thành các đoạn nhỏ (chunk). Chunk quá dài có thể chứa nhiều chủ đề và vượt ngân sách ngữ cảnh; chunk quá ngắn có thể làm mất định nghĩa, điều kiện hoặc phần giải thích cần thiết để trả lời câu hỏi. Một ranh giới chunk đặt sai còn có thể tách tiêu đề khỏi nội dung, tách một hàng khỏi tiêu đề cột hoặc làm mất vị trí nguồn dùng để dẫn chứng.

Spring AI cung cấp `TokenTextSplitter` để chia `Document` theo giới hạn token. Thành phần này giúp chuẩn hóa kích thước đầu vào cho embedding và mô hình ngôn ngữ, đồng thời tạo ra các `Document` nhỏ hơn để lập chỉ mục. Tuy nhiên, cấu hình splitter chỉ là một phần của bài toán. Nhóm phát triển cần quan sát kết quả thực tế, kiểm tra metadata, phát hiện chunk bất thường và đánh giá khả năng tìm lại bằng chứng bằng các câu hỏi đại diện.

Bài học này hướng dẫn cách cấu hình `TokenTextSplitter`, hiểu các tham số chính, kiểm tra chunk sau khi chia và điều chỉnh dựa trên chất lượng retrieval của ứng dụng SPRING_AI_RAG.

## 1. Vì sao cần chia tài liệu theo token?

Một `Document` sau khi reader trích xuất có thể chứa toàn bộ một chương sách, một hợp đồng hoặc hàng chục trang hướng dẫn. Nếu đưa nguyên tài liệu vào embedding hoặc context, hệ thống có thể gặp các vấn đề:

- Nội dung quá dài so với giới hạn của embedding model hoặc context window của LLM.
- Một vector đại diện cho nhiều chủ đề, khiến truy vấn chỉ liên quan đến một phần nhưng kết quả trả về cả phần không cần thiết.
- Khi tìm thấy tài liệu, ứng dụng khó chỉ ra đoạn nào thực sự hỗ trợ câu trả lời.
- Một thay đổi nhỏ trong tài liệu có thể khiến phải tạo lại embedding cho một khối nội dung rất lớn.

Chunking chia tài liệu thành những đơn vị nhỏ hơn. Mỗi chunk có thể được embedding và truy xuất độc lập, nhưng vẫn phải giữ liên kết với tài liệu nguồn, phiên bản và vị trí ban đầu.

```mermaid
flowchart LR
    A[Document dài] --> B[TokenTextSplitter]
    B --> C[Chunk 1]
    B --> D[Chunk 2]
    B --> E[Chunk 3]
    C --> F[Embedding]
    D --> F
    E --> F
    F --> G[(Vector store)]
```

Chunking không tự làm nội dung chính xác hơn. Nếu reader trích xuất sai thứ tự, bảng bị mất cấu trúc hoặc tiêu đề không được giữ, splitter chỉ chia nhỏ dữ liệu lỗi. Vì vậy, hãy kiểm tra nội dung sau reader và chuẩn hóa trước khi chia đoạn.

## 2. Token khác ký tự như thế nào?

Token là đơn vị mà mô hình sử dụng để xử lý văn bản. Một token có thể tương ứng với một từ, một phần của từ, dấu câu hoặc chuỗi ký tự. Số token không bằng số ký tự và cũng không luôn bằng số từ. Với tiếng Việt, một cụm từ có dấu cách có thể được tách thành nhiều token theo cách tokenizer xử lý.

Do đó, cấu hình `chunkSize` theo token không thể được kiểm tra bằng cách chỉ đếm `String.length()`. Số ký tự vẫn hữu ích để phát hiện chunk rỗng hoặc quá ngắn, nhưng không thay thế phép đếm token bằng tokenizer tương thích.

Ba giới hạn cần phân biệt:

- **Kích thước chunk:** lượng nội dung tối đa mà splitter cố gắng đưa vào một đoạn, thường được cấu hình theo token.
- **Giới hạn embedding:** số token tối đa mà embedding model nhận trong một request hoặc một input, theo tài liệu của model được chọn.
- **Ngân sách context:** tổng token dành cho system instruction, câu hỏi, các chunk truy xuất và phần trả lời trong context window của LLM.

Chunk phải phù hợp với cả bước embedding và bước dựng context. Một chunk vừa giới hạn embedding vẫn có thể quá lớn nếu truy xuất nhiều chunk cùng lúc. Ngược lại, chia chunk quá nhỏ có thể làm tăng số vector, chi phí lập chỉ mục và số kết quả cần ghép lại.

## 3. TokenTextSplitter trong Spring AI

`TokenTextSplitter` là một document transformer: nó nhận danh sách `Document` và trả về danh sách document đã được chia nhỏ. Cách dùng khái niệm:

```java
TokenTextSplitter splitter = new TokenTextSplitter();
List<Document> chunks = splitter.apply(sourceDocuments);
```

Ở các phiên bản Spring AI có builder, có thể cấu hình tường minh các tham số trước khi tạo splitter:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkSizeChars(350)
    .withMinChunkLengthToEmbed(5)
    .withMaxNumChunks(10_000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.apply(sourceDocuments);
```

Đây là cấu hình minh họa để bắt đầu thử nghiệm, không phải bộ giá trị tối ưu cho mọi tài liệu. API builder, tên phương thức, giá trị mặc định và thuật toán tokenization có thể thay đổi theo phiên bản Spring AI. Hãy đối chiếu dependency đang dùng trước khi sao chép mã vào dự án. Nếu phiên bản cung cấp constructor hoặc API cấu hình khác, giữ nguyên ý nghĩa các tham số và điều chỉnh cách khởi tạo.

### 3.1. Ý nghĩa các tham số thường gặp

| Tham số | Vai trò | Cách cân nhắc |
|---|---|---|
| `chunkSize` | Kích thước mục tiêu của chunk theo token | Chọn theo embedding model, cấu trúc tài liệu và ngân sách context |
| `minChunkSizeChars` | Ngưỡng ký tự tối thiểu để tránh tạo các phần quá nhỏ trong quá trình chia | Tăng nếu tài liệu thường tạo ra nhiều đoạn vụn; kiểm tra ảnh hưởng đến ranh giới |
| `minChunkLengthToEmbed` | Ngưỡng độ dài tối thiểu để một phần được đưa vào bước embedding | Tránh lập chỉ mục các đoạn chỉ có vài ký tự hoặc nội dung không có giá trị |
| `maxNumChunks` | Giới hạn số chunk được tạo trong một lần xử lý tài liệu | Bảo vệ tài nguyên và phát hiện tài liệu bất thường; cần ghi nhận khi chạm giới hạn |
| `keepSeparator` | Quyết định có giữ dấu phân cách được dùng khi chia hay không | Giữ dấu phân cách có thể giúp văn bản đầu ra tự nhiên và không mất dấu câu/ranh giới |

Tên tham số và hành vi chi tiết phải được xác nhận theo phiên bản. Đặc biệt, `minChunkSizeChars` và `minChunkLengthToEmbed` là các ngưỡng liên quan đến ký tự, không nên hiểu chúng là giới hạn token.

### 3.2. Chọn chunkSize ban đầu

Có thể bắt đầu với một kích thước vừa phải, chẳng hạn cấu hình minh họa 800 token ở trên, rồi đo kết quả trên bộ câu hỏi thật. Kích thước cần điều chỉnh theo nội dung:

- Tài liệu hướng dẫn có mục ngắn, câu trả lời thường dựa trên một điều khoản: thử chunk nhỏ hơn để kết quả tập trung.
- Tài liệu giải thích khái niệm cần nhiều câu liên kết: thử chunk lớn hơn để giữ đủ lập luận.
- Bảng hoặc dữ liệu dạng bản ghi: ưu tiên giữ một hàng cùng header và ngữ cảnh cần thiết, thay vì chỉ chọn số token cố định.
- Mã nguồn hoặc cấu hình: cần giữ block, tên class, hàm và thông tin phụ thuộc liên quan.

Không nên tăng `chunkSize` chỉ vì thấy một câu trả lời thiếu thông tin. Nguyên nhân có thể nằm ở reader, metadata, truy xuất, reranking hoặc cách ghép context. Hãy kiểm tra chunk và kết quả retrieval trước khi thay đổi tham số.

### 3.3. Ranh giới và dấu phân cách

Một splitter có thể tận dụng xuống dòng, dấu câu hoặc dấu phân cách để chọn vị trí chia phù hợp. `keepSeparator` ảnh hưởng việc giữ dấu phân cách được dùng trong kết quả. Với tài liệu tiếng Việt, dấu chấm, dấu hai chấm, dấu chấm phẩy và xuống dòng có thể mang ý nghĩa cấu trúc; loại bỏ chúng thiếu kiểm soát làm câu văn khó hiểu.

Không phải mọi cấu trúc đều có thể xử lý bằng một splitter token tổng quát. Bảng, danh sách nhiều cấp, tiêu đề mục, code block hoặc dữ liệu biểu mẫu có thể cần tiền xử lý hoặc splitter chuyên biệt trước khi áp dụng giới hạn token.

### 3.4. Overlap không phải lúc nào cũng là tham số của TokenTextSplitter

Overlap là phần nội dung được lặp lại giữa hai chunk liên tiếp để giảm nguy cơ một khái niệm bị tách đúng tại ranh giới. Nó hữu ích khi câu trả lời cần kết hợp câu trước và câu sau. Tuy nhiên, overlap làm tăng số token được embedding và lưu trữ, đồng thời có thể tạo nhiều kết quả gần như trùng nhau.

Không nên giả định mọi phiên bản `TokenTextSplitter` có tham số overlap. Nếu yêu cầu sản phẩm cần overlap cụ thể, hãy kiểm tra API phiên bản đang dùng hoặc triển khai transformer bổ sung. Dù chọn cách nào, phải kiểm tra chunk thực tế để tránh lặp quá nhiều và phải giữ đúng metadata vị trí.

## 4. Chuẩn bị Document trước khi chia

Trước khi gọi splitter, cần xác nhận mỗi `Document` đầu vào có nội dung và metadata nguồn phù hợp. Một hợp đồng tối thiểu có thể gồm:

| Trường | Mục đích |
|---|---|
| `document_id` | Nhận diện tài liệu gốc |
| `document_version` | Phân biệt nội dung hiện tại và phiên bản cũ |
| `source_uri` | Dẫn về tài liệu gốc |
| `source_type` | Nhận biết PDF, HTML, DOCX hoặc loại nguồn khác |
| `tenant_id`, `access_groups` | Giữ phạm vi quyền truy cập |
| `page_number` hoặc `section_path` | Hỗ trợ định vị bằng chứng |

Các trường quyền phải được bổ sung từ hệ thống quản lý tài liệu đã xác thực. Không lấy tenant hoặc access group từ text tài liệu hay request do client tự khai báo.

Ví dụ tạo `Document` đầu vào:

```java
Map<String, Object> metadata = new HashMap<>();
metadata.put("document_id", "policy-hr-042");
metadata.put("document_version", "7");
metadata.put("source_uri", "knowledge://policies/hr-042");
metadata.put("source_type", "pdf");
metadata.put("tenant_id", "company-a");
metadata.put("page_number", 8);

Document source = new Document(
    "policy-hr-042:v7:source-page-8",
    extractedText,
    metadata
);
```

Đoạn mã minh họa hợp đồng dữ liệu. Constructor và cách truy cập `Document` cần khớp phiên bản Spring AI của dự án. Nếu reader trả một `Document` cho nhiều trang, hãy lưu vị trí ở mức đủ chi tiết để transformer có thể xác định chunk thuộc trang hoặc phạm vi nào.

## 5. Chia tài liệu và kiểm tra đầu ra

Sau khi tạo splitter, chạy trên một tập tài liệu đại diện và giữ lại kết quả để kiểm tra trước khi lập chỉ mục.

```java
List<Document> chunks = splitter.apply(sourceDocuments);

for (int index = 0; index < chunks.size(); index++) {
    Document chunk = chunks.get(index);
    String text = chunk.getText();

    System.out.printf(
        "chunk=%d id=%s chars=%d metadata=%s%n",
        index,
        chunk.getId(),
        text == null ? 0 : text.length(),
        chunk.getMetadata()
    );
}
```

Đoạn mã cho thấy cách quan sát ID, độ dài ký tự và metadata. Getter hoặc constructor có thể thay đổi theo phiên bản. Trong môi trường thật, không nên in toàn bộ text và metadata nhạy cảm ra log; chỉ ghi ID, độ dài, loại nguồn, số trang, số chunk và cảnh báo cần thiết. Có thể lưu một số mẫu đã che dữ liệu trong môi trường kiểm thử để người phát triển xem ranh giới.

### 5.1. Kiểm tra số lượng và nội dung

Với mỗi tài liệu đầu vào, cần kiểm tra:

- Có tạo chunk hay không.
- Số chunk có nằm trong giới hạn dự kiến hay không.
- Không có chunk rỗng hoặc chỉ chứa dấu câu, header/footer lặp lại.
- Chunk không bị cắt giữa một mã định danh, số hiệu điều khoản hoặc giá trị bảng quan trọng.
- Các câu và đoạn văn ở ranh giới vẫn có thể hiểu được.
- Nội dung quan trọng của tài liệu nguồn không bị mất trong quá trình chia.

Đếm ký tự giúp thống kê phân bố độ dài, nhưng không chứng minh chunk nằm trong `chunkSize` token. Nếu cần xác nhận giới hạn token chính xác, hãy dùng tokenizer tương thích với thuật toán và phiên bản splitter đang chạy. Không so sánh số ký tự trực tiếp với cấu hình token.

### 5.2. Kiểm tra metadata và lineage

Sau khi chia, mỗi chunk cần còn đủ thông tin để truy ngược nguồn và áp dụng quyền. Tùy reader và splitter, cần xác nhận:

- `document_id`, `document_version` và `source_uri` được giữ đúng.
- `tenant_id` và `access_groups` không bị mất hoặc thay đổi.
- ID chunk là duy nhất trong phạm vi collection/index.
- `chunk_index` phản ánh đúng thứ tự nếu ứng dụng tự bổ sung trường này.
- Vị trí trang hoặc section phù hợp với nội dung chunk.
- Không gán metadata của document đầu vào đầu tiên cho tất cả chunk từ các tài liệu khác nhau.

Một số transformer có thể sao chép metadata đầu vào, nhưng ứng dụng vẫn phải kiểm tra hành vi đó bằng contract test của phiên bản đang sử dụng. Nếu cần ID chunk ổn định hoặc metadata bổ sung, có thể dùng một bước hậu xử lý sau splitter để tạo ID và kiểm tra lineage.

### 5.3. Ví dụ hậu xử lý gắn ID chunk

```java
List<Document> addChunkIds(List<Document> chunks) {
    List<Document> result = new ArrayList<>();

    for (int index = 0; index < chunks.size(); index++) {
        Document chunk = chunks.get(index);
        Map<String, Object> metadata =
            new HashMap<>(chunk.getMetadata());

        String documentId = (String) metadata.get("document_id");
        String version = (String) metadata.get("document_version");
        if (documentId == null || version == null) {
            throw new IllegalStateException(
                "Chunk thiếu định danh tài liệu hoặc phiên bản"
            );
        }

        String chunkId = documentId + ":" + version + ":" + index;
        metadata.put("chunk_id", chunkId);
        metadata.put("chunk_index", index);
        metadata.put("parent_document_id", documentId);

        result.add(new Document(chunkId, chunk.getText(), metadata));
    }

    return result;
}
```

Đây là ví dụ hậu xử lý đơn giản khi danh sách chunk chỉ thuộc một tài liệu. Nếu `chunks` chứa nhiều tài liệu, cần nhóm theo `document_id` và `document_version` trước khi đánh số; nếu không, thứ tự và ID có thể không phản ánh đúng phạm vi. API `Document` cần được điều chỉnh theo phiên bản Spring AI.

## 6. Đánh giá chunk có phù hợp với câu hỏi không?

Một chunk nhìn có vẻ gọn gàng chưa chắc hữu ích cho RAG. Hãy đánh giá trên các câu hỏi mà người dùng thật sẽ đặt ra. Mỗi câu hỏi trong bộ kiểm thử nên có tài liệu hoặc đoạn bằng chứng mong đợi.

Ví dụ với tài liệu chính sách nhân sự:

| Câu hỏi | Đặc điểm chunk cần có |
|---|---|
| Nhân viên được nghỉ phép năm bao nhiêu ngày? | Giữ được con số, đơn vị, đối tượng áp dụng và điều kiện liên quan |
| Thời gian báo trước khi nghỉ là bao lâu? | Không tách thời hạn khỏi trường hợp ngoại lệ hoặc quy định áp dụng |
| Nhân viên thử việc có được áp dụng chính sách không? | Giữ tiêu đề hoặc phạm vi đối tượng cùng phần nội dung quy định |
| Quy trình xin nghỉ gồm những bước nào? | Giữ danh sách bước và thứ tự thực hiện |

Nếu chunk chỉ chứa con số mà không có đối tượng hoặc điều kiện, retrieval có thể tìm đúng từ khóa nhưng LLM không đủ căn cứ để trả lời. Có thể giải quyết bằng cách điều chỉnh ranh giới, giữ heading trong text, thêm ngữ cảnh cha hoặc lấy các chunk liền kề ở bước retrieval.

### 6.1. Chỉ số nên theo dõi

| Chỉ số | Ý nghĩa | Dấu hiệu cần xem xét |
|---|---|---|
| Số chunk trên mỗi tài liệu | Mức độ phân mảnh | Tăng bất thường có thể do parser tạo text lặp hoặc chunk quá nhỏ |
| Độ dài ký tự trung bình và phân vị | Phân bố kích thước đầu ra | Nhiều chunk rất ngắn hoặc một số chunk quá dài |
| Tỷ lệ chunk rỗng hoặc bị loại | Chất lượng đầu vào | Có thể reader hoặc chuẩn hóa đang tạo dữ liệu không hữu ích |
| Metadata completeness | Tỷ lệ chunk đủ trường bắt buộc | Thiếu nguồn, phiên bản hoặc quyền làm hỏng citation và filter |
| Recall@K | Bằng chứng đúng có xuất hiện trong top K không | Thấp có thể do chunk boundary, embedding hoặc retrieval |
| Precision@K | Kết quả top K có thực sự liên quan không | Thấp có thể do chunk chứa nhiều chủ đề hoặc truy vấn quá rộng |
| Citation validity | Nguồn có tồn tại và định vị đúng không | Thấp thường liên quan metadata lineage hoặc ánh xạ nguồn |

Không quy mọi chỉ số retrieval thấp cho chunk size. Khi điều chỉnh, thay đổi từng yếu tố có kiểm soát: giữ embedding model và retrieval settings cố định để so sánh chunking; sau đó mới thử kết hợp các yếu tố khác.

### 6.2. Thử nghiệm nhiều cấu hình

Tạo một bộ dữ liệu đánh giá có cùng tài liệu và câu hỏi, sau đó chạy nhiều cấu hình splitter, ví dụ:

| Thử nghiệm | Chunk size mục tiêu | Mục đích |
|---|---:|---|
| A | 400 token | Kiểm tra khả năng tìm đoạn tập trung |
| B | 800 token | Baseline cân bằng để so sánh |
| C | 1.200 token | Kiểm tra khả năng giữ ngữ cảnh dài hơn |

Các con số trên chỉ là cấu hình thử nghiệm. Chọn giá trị cuối cùng dựa trên Recall@K, Precision@K, chất lượng câu trả lời, citation, số lượng vector và chi phí embedding. Một cấu hình có Recall cao nhưng Precision thấp có thể đưa quá nhiều nội dung nhiễu vào context.

Khi so sánh, ghi lại phiên bản Spring AI, tokenizer hoặc model liên quan, cấu hình splitter, parser version và checksum tài liệu. Nếu không giữ các yếu tố này, kết quả giữa hai lần chạy có thể không so sánh được.

## 7. Các loại nội dung cần xử lý riêng

### 7.1. Tiêu đề và nội dung nhiều cấp

Nếu chunk chứa phần thân nhưng thiếu heading, người đọc và mô hình có thể không biết đoạn nói về chủ đề nào. Có thể thêm đường dẫn heading vào text của chunk hoặc giữ `section_path` trong metadata. Khi ghép context, ưu tiên hiển thị tiêu đề ngắn có ích để mô hình hiểu phạm vi.

### 7.2. Bảng và dữ liệu có cấu trúc

Không nên chia bảng theo số token một cách mù quáng. Hãy giữ header cùng các dòng dữ liệu tương ứng, hoặc chuyển mỗi hàng thành một đoạn có tên trường. Với bảng dài, tạo chunk theo nhóm hàng và giữ `sheet_name`, `row_start`, `row_end` hoặc vị trí tương ứng.

### 7.3. Code block và cấu hình

Mã nguồn thường cần giữ nguyên block, tên file, class hoặc hàm. Nếu một block dài vượt giới hạn, có thể chia theo cấu trúc cú pháp hoặc hàm và giữ metadata đường dẫn file. Chunk không nên tách một dòng cấu hình khỏi tên thuộc tính hoặc section chứa nó.

### 7.4. Danh sách và quy trình

Với quy trình nhiều bước, cần giữ số thứ tự và mối liên hệ giữa các bước. Nếu một danh sách bị chia, thêm heading hoặc nhãn quy trình vào từng chunk để không làm mất ngữ cảnh. Tránh ghép các bước của hai quy trình khác nhau chỉ vì chúng nằm gần nhau trong tài liệu.

## 8. Đưa chunk vào vector store

Chỉ lập chỉ mục sau khi chunk đã qua kiểm tra nội dung và metadata. Ví dụ:

```java
List<Document> chunks = splitter.apply(sourceDocuments);
List<Document> indexedChunks = addChunkIds(chunks);

assertChunkContract(indexedChunks);
vectorStore.add(indexedChunks);
```

`assertChunkContract` là hàm kiểm tra của ứng dụng, không phải API Spring AI. Trong môi trường sản xuất, có thể đưa validation vào ingestion pipeline và chuyển tài liệu không đạt sang trạng thái lỗi hoặc quarantine. Không tiếp tục lập chỉ mục nếu chunk thiếu metadata phân quyền bắt buộc.

Khi cập nhật tài liệu, cần xóa hoặc vô hiệu hóa chunk thuộc phiên bản cũ theo `document_id` và `document_version`. ID chunk nên ổn định trong cùng một lần nạp để thao tác retry không tạo bản sao. Nếu thay đổi splitter hoặc chunk size, cấu trúc chunk mới có thể khác; hãy lập chỉ mục theo phiên bản hoặc collection mới, kiểm tra xong rồi mới chuyển retrieval sang dữ liệu mới.

## 9. Kiểm thử TokenTextSplitter

Một bộ test hữu ích cần kiểm tra hành vi của splitter trên nhiều loại nội dung, thay vì chỉ kiểm tra một đoạn văn ngắn.

Các fixture nên gồm:

- Văn bản tiếng Việt có dấu, dấu câu và đoạn văn dài.
- Tài liệu có heading, danh sách nhiều cấp và các đoạn ngắn.
- Bảng có header, nhiều dòng và đơn vị đo lường.
- Code block, JSON hoặc cấu hình có dấu ngoặc và ký hiệu.
- Văn bản có nhiều khoảng trắng, dòng trống và ký tự Unicode.
- Document rỗng hoặc chỉ có header/footer.
- Tài liệu rất dài để kiểm tra giới hạn số chunk.

Ví dụ kiểm tra bất biến cơ bản:

```java
void verifyChunks(List<Document> chunks) {
    Set<String> ids = new HashSet<>();

    if (chunks.isEmpty()) {
        throw new IllegalStateException("Không tạo được chunk");
    }

    for (Document chunk : chunks) {
        if (chunk.getId() == null || chunk.getId().isBlank()) {
            throw new IllegalStateException("Chunk thiếu ID");
        }
        if (!ids.add(chunk.getId())) {
            throw new IllegalStateException("Chunk ID bị trùng");
        }
        if (chunk.getText() == null || chunk.getText().isBlank()) {
            throw new IllegalStateException("Chunk rỗng");
        }
        if (!chunk.getMetadata().containsKey("document_id")) {
            throw new IllegalStateException("Chunk thiếu document_id");
        }
    }
}
```

Tên getter và constructor trong ví dụ cần điều chỉnh theo phiên bản Spring AI. Test đầy đủ nên xác nhận thêm metadata quyền, phiên bản, vị trí nguồn, ID duy nhất và phân bố độ dài. Nếu splitter hoặc transformer có hành vi giới hạn số chunk, cần kiểm tra hệ thống có ghi cảnh báo khi chạm giới hạn thay vì coi tài liệu đã được xử lý toàn bộ.

### 9.1. Kiểm tra nội dung không bị mất

Với một tài liệu văn bản đơn giản, có thể kiểm tra các đoạn quan trọng xuất hiện trong tập chunk đầu ra. Không nên luôn nối chunk rồi so sánh bằng chuỗi tuyệt đối, vì splitter có thể chuẩn hóa dấu phân cách hoặc xử lý khoảng trắng. Thay vào đó, tạo các assertion cho heading, mã điều khoản, con số và câu quan trọng mà retrieval cần tìm.

Với bảng hoặc code, kiểm tra quan hệ giữa các trường và block. Với PDF theo trang, kiểm tra chunk còn gắn đúng trang. Những kiểm tra này phản ánh giá trị sử dụng thực tế tốt hơn chỉ so sánh số lượng chunk.

### 9.2. Kiểm tra khả năng truy xuất

Sau khi ghi chunk vào vector store kiểm thử, chạy các câu hỏi đã biết và kiểm tra bằng chứng mong đợi có xuất hiện trong top K. Kiểm tra cả trường hợp không có câu trả lời trong tài liệu để hệ thống không truy xuất những đoạn chỉ gần chủ đề rồi suy diễn.

Nếu kết quả không đạt, hãy kiểm tra theo thứ tự: text đầu vào sau reader, ranh giới chunk, metadata, embedding model, filter quyền, top K và reranking. Thay đổi chunk size chỉ khi có bằng chứng cho thấy cách chia đoạn là nguyên nhân.

## 10. Các lỗi thường gặp và cách điều chỉnh

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Chunk quá ngắn và nhiều | Ngưỡng chia hoặc nội dung đầu vào có nhiều đoạn ngắn | Kiểm tra reader, dấu phân cách và ngưỡng tối thiểu |
| Chunk chứa nhiều chủ đề | Kích thước quá lớn hoặc tài liệu thiếu heading rõ | Giảm chunk size hoặc chia theo cấu trúc trước |
| Câu trả lời thiếu điều kiện | Ranh giới tách điều kiện khỏi quy tắc chính | Giữ heading/ngữ cảnh, tăng kích thước hợp lý hoặc lấy chunk lân cận |
| Bảng khó truy xuất | Header tách khỏi dòng dữ liệu | Chuyển hàng thành text có nhãn hoặc dùng table-aware splitter |
| Citation sai trang | Metadata vị trí không được cập nhật sau chia | Gắn vị trí ở mức trang/section và contract test |
| Chunk bị lặp nhiều | Overlap quá lớn hoặc reader tạo nội dung lặp | Giảm phần lặp, loại trùng và kiểm tra header/footer |
| Số chunk tăng đột biến | Parser thay đổi, tài liệu lặp hoặc cấu hình quá nhỏ | So sánh parser version, checksum và phân bố kích thước |
| Một số tài liệu bị cắt | Chạm `maxNumChunks` hoặc giới hạn xử lý | Ghi cảnh báo, tăng giới hạn có kiểm soát hoặc chia ingestion thành phần |

Không có một cấu hình tối ưu cho mọi nguồn. Hãy lưu cấu hình theo nhóm tài liệu nếu cần, ví dụ tài liệu chính sách, hướng dẫn kỹ thuật và bảng dữ liệu có thể cần chiến lược chia khác nhau. Việc chọn cấu hình phải có bộ câu hỏi và chỉ số để kiểm chứng.

## 11. Quy trình thực hành đề xuất

Khi tích hợp `TokenTextSplitter` vào một ingestion pipeline Spring AI, có thể làm theo trình tự:

1. Chọn tài liệu đại diện cho từng loại nguồn và kiểm tra kết quả reader.
2. Xác định giới hạn token của embedding model và ngân sách context của LLM.
3. Cấu hình `TokenTextSplitter` với kích thước ban đầu cùng các ngưỡng phù hợp phiên bản.
4. Chạy splitter và lưu thống kê về số chunk, độ dài, ID và metadata.
5. Đọc mẫu đầu/cuối và các ranh giới để phát hiện đoạn bị cắt sai.
6. Xác nhận lineage, tenant, phiên bản và vị trí nguồn được giữ đúng.
7. Lập chỉ mục trong vector store kiểm thử và chạy bộ câu hỏi đánh giá.
8. So sánh các cấu hình, ghi lại kết quả rồi mới chọn cấu hình dùng cho ingestion chính thức.

Mỗi lần thay đổi chunk size, parser, tokenizer hoặc phiên bản Spring AI đều có thể làm thay đổi số lượng và nội dung chunk. Hãy lưu phiên bản cấu hình cùng `ingestion_id` để có thể tái tạo và điều tra kết quả.

## Kết luận

`TokenTextSplitter` giúp chia `Document` thành các chunk theo giới hạn token để chuẩn bị embedding và retrieval. Cấu hình `chunkSize`, các ngưỡng tối thiểu, giới hạn số chunk và cách giữ dấu phân cách cần được hiểu đúng theo API của phiên bản Spring AI. Sau khi chia, hãy kiểm tra nội dung, ranh giới, metadata, ID và vị trí nguồn; tiếp đó đánh giá bằng các câu hỏi thực tế và chỉ số retrieval. Chunk tốt là chunk giữ đủ ngữ cảnh để tìm đúng bằng chứng, có thể truy vết và phù hợp với ngân sách xử lý của toàn pipeline.
