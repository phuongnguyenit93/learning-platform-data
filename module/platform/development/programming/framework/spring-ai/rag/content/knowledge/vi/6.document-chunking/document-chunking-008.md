# Bổ sung tiêu đề hoặc đường dẫn mục để đoạn có đủ ý nghĩa

Trong ứng dụng Retrieval-Augmented Generation (RAG), một chunk thường được tạo bằng cách cắt nội dung tài liệu theo giới hạn token. Cách chia này giúp embedding và truy xuất xử lý từng phần nhỏ, nhưng có thể làm mất ngữ cảnh mà người đọc vốn có được từ cấu trúc tài liệu. Một đoạn chỉ còn câu “Thời hạn là 30 ngày” sẽ rất khó hiểu nếu tiêu đề mục “Thời hạn lưu trữ hồ sơ sau khi chấm dứt hợp đồng” đã nằm ở chunk trước đó.

Để đoạn có đủ ý nghĩa khi được truy xuất độc lập, pipeline có thể bổ sung tiêu đề tài liệu, đường dẫn heading hoặc nhãn của phần nội dung vào từng chunk. Cách làm này thường được gọi là contextual chunking hoặc heading enrichment. Spring AI biểu diễn nội dung bằng `Document` và metadata, vì vậy ứng dụng có thể giữ đường dẫn mục trong metadata, thêm một phần ngữ cảnh vào text dùng để embedding, hoặc kết hợp cả hai.

Điểm cần quyết định là ngữ cảnh nào thực sự giúp mô hình hiểu đoạn văn, ngữ cảnh nào chỉ phục vụ lọc và dẫn nguồn, và cách tránh lặp quá nhiều nội dung trong vector store. Bài học này hướng dẫn cách trích xuất cấu trúc heading, tạo đường dẫn mục, bổ sung tiêu đề vào chunk, giữ nguyên nội dung gốc và đánh giá tác động đến retrieval.

## 1. Vì sao chunk cần thêm tiêu đề hoặc đường dẫn mục?

Khi đọc tài liệu đầy đủ, con người dùng nhiều tín hiệu để hiểu một đoạn: tên tài liệu, chương, mục cha, tiêu đề con, bảng hoặc phần đang được nói đến. Sau khi chia tài liệu, các tín hiệu này có thể bị tách khỏi phần thân.

Ví dụ tài liệu có cấu trúc:

```text
Sổ tay nhân sự
└── 4. Nghỉ phép
    └── 4.2. Nghỉ phép năm
        Nhân viên toàn thời gian được nghỉ 12 ngày mỗi năm.
        Ngày nghỉ chưa sử dụng được xử lý theo chính sách của công ty.
```

Nếu splitter chỉ giữ phần thân, chunk có thể trở thành:

```text
Nhân viên toàn thời gian được nghỉ 12 ngày mỗi năm.
Ngày nghỉ chưa sử dụng được xử lý theo chính sách của công ty.
```

Đoạn này còn thông tin nhưng thiếu chủ đề. Một câu hỏi về chính sách nghỉ phép có thể tìm được nó, nhưng một câu hỏi về “quyền lợi hàng năm” cũng có thể nhận kết quả mà không hiểu đây là nội dung nghỉ phép. Khi câu trả lời được tạo, mô hình có thể không biết phạm vi đối tượng hoặc ngữ cảnh điều khoản.

Thêm đường dẫn mục giúp chunk tự mô tả hơn:

```text
Tài liệu: Sổ tay nhân sự
Mục: 4. Nghỉ phép > 4.2. Nghỉ phép năm

Nhân viên toàn thời gian được nghỉ 12 ngày mỗi năm.
Ngày nghỉ chưa sử dụng được xử lý theo chính sách của công ty.
```

Tiêu đề và đường dẫn mục có thể giúp:

- Bổ sung chủ đề cho những câu hoặc đoạn không tự chứa tên khái niệm.
- Phân biệt các đoạn có nội dung tương tự nhưng thuộc những chương hoặc loại đối tượng khác nhau.
- Cải thiện embedding khi truy vấn dùng tên mục hoặc thuật ngữ khác với phần thân.
- Giữ liên kết giữa chunk và cấu trúc tài liệu để hiển thị nguồn dễ hiểu.
- Hỗ trợ reranking và context assembly hiểu vị trí của bằng chứng.

Tuy nhiên, thêm tiêu đề không thể sửa nội dung trích xuất sai hoặc tạo ra bằng chứng chưa tồn tại. Nếu heading được nhận diện nhầm, mọi chunk kế thừa heading đó có thể bị gắn sai ngữ cảnh.

## 2. Phân biệt text dùng để embedding và metadata dùng để truy vết

Một `Document` trong Spring AI có nội dung text và metadata. Hai phần này có vai trò khác nhau.

- **Text** thường là phần nội dung được gửi đến embedding model và được trả về khi truy xuất, tùy cách adapter và vector store triển khai.
- **Metadata** lưu các thuộc tính như tên tài liệu, đường dẫn mục, số trang, phiên bản, tenant và nhóm quyền. Metadata thường phục vụ filter, hiển thị hoặc truy vết.

Không nên giả định rằng metadata tự động được nối vào text trước khi tạo embedding. Trong nhiều cấu hình vector store, embedding được tạo từ nội dung document, còn metadata được lưu riêng. Nếu muốn tên mục tác động đến vector tìm kiếm, ứng dụng cần đưa tên mục vào phần text được embedding hoặc dùng cơ chế contextual embedding được cấu hình rõ ràng.

Ví dụ, metadata có thể lưu:

```text
title = Sổ tay nhân sự
section_path = 4. Nghỉ phép > 4.2. Nghỉ phép năm
page_number = 18
```

Trong khi text dùng để embedding là:

```text
Sổ tay nhân sự. Mục 4. Nghỉ phép > 4.2. Nghỉ phép năm.
Nhân viên toàn thời gian được nghỉ 12 ngày mỗi năm.
```

Như vậy, vector có thêm tín hiệu chủ đề, còn metadata giữ thông tin cấu trúc có kiểu để lọc và tạo citation. Nếu hệ thống cần hiển thị nguyên văn đoạn trích, hãy giữ `original_text` ở kho dữ liệu phù hợp hoặc metadata nếu dung lượng và backend cho phép. Không nên mặc định text đã thêm prefix chính là nội dung nguyên gốc.

### 2.1. Ba cách bổ sung ngữ cảnh

| Cách làm | Dữ liệu được thêm | Khi phù hợp |
|---|---|---|
| Chỉ lưu metadata | `title`, `section_path`, `page_number` | Khi cần hiển thị, filter hoặc citation; không cần tiêu đề tác động đến embedding |
| Thêm prefix vào text | Tên tài liệu và đường dẫn mục được nối trước phần thân | Khi cần embedding hiểu chủ đề của chunk độc lập |
| Kết hợp cả hai | Prefix trong text và metadata có cấu trúc | Khi vừa cần cải thiện retrieval vừa cần truy vết, filter và hiển thị chính xác |

Phương án kết hợp thường hữu ích cho kho tri thức có nhiều tài liệu và nhiều heading. Cần giới hạn prefix để tiêu đề không chiếm phần lớn chunk hoặc làm tăng quá nhiều chi phí embedding.

## 3. Xây dựng đường dẫn heading từ tài liệu nguồn

Đường dẫn mục (section path hoặc heading breadcrumb) là chuỗi thể hiện vị trí của một đoạn trong cấu trúc phân cấp tài liệu. Ví dụ:

```text
Hướng dẫn vận hành > 3. Triển khai > 3.2. Cấu hình kết nối > 3.2.1. Timeout
```

Để tạo đường dẫn chính xác, reader hoặc bước phân tích cấu trúc cần nhận diện được cấp heading và thứ tự xuất hiện. Không nên chỉ lấy dòng chữ in hoa hoặc dòng ngắn làm tiêu đề vì nội dung như mã lệnh, nhãn bảng và câu cảnh báo cũng có thể trông giống heading.

### 3.1. Duy trì ngăn xếp heading

Với tài liệu có heading theo cấp như Markdown, HTML hoặc DOCX, có thể dùng một ngăn xếp để giữ heading cha hiện tại. Khi gặp heading mới ở cấp `level`, loại bỏ các heading đang nằm ở cấp bằng hoặc sâu hơn, sau đó thêm heading mới.

Ví dụ cấu trúc:

```text
# 3. Triển khai
## 3.2. Cấu hình kết nối
### 3.2.1. Timeout
Nội dung về timeout...
### 3.2.2. Retry
Nội dung về retry...
## 3.3. Kiểm tra sức khỏe
Nội dung health check...
```

Đường dẫn tương ứng:

| Nội dung | Section path |
|---|---|
| Nội dung về timeout | `3. Triển khai > 3.2. Cấu hình kết nối > 3.2.1. Timeout` |
| Nội dung về retry | `3. Triển khai > 3.2. Cấu hình kết nối > 3.2.2. Retry` |
| Nội dung health check | `3. Triển khai > 3.3. Kiểm tra sức khỏe` |

Một đoạn code hoặc bảng nằm dưới heading hiện tại có thể kế thừa đường dẫn đó. Khi gặp heading cùng cấp tiếp theo, đường dẫn phải được cập nhật để các đoạn sau không tiếp tục mang ngữ cảnh của mục cũ.

### 3.2. Ví dụ thuật toán tạo breadcrumb

```java
record Heading(int level, String title) {}

final class HeadingPath {
    private final List<Heading> stack = new ArrayList<>();

    void accept(int level, String title) {
        while (!stack.isEmpty()
                && stack.get(stack.size() - 1).level() >= level) {
            stack.remove(stack.size() - 1);
        }
        stack.add(new Heading(level, title));
    }

    String currentPath() {
        return stack.stream()
            .map(Heading::title)
            .collect(Collectors.joining(" > "));
    }
}
```

Đây là thuật toán minh họa cho nguồn có cấp heading rõ ràng. Reader cần chuyển cấu trúc của định dạng nguồn thành sự kiện heading có `level` và `title`. Với PDF hoặc tài liệu scan, nhận diện cấp heading khó hơn và có thể cần parser bố cục hoặc OCR; không nên áp dụng máy móc quy tắc Markdown cho mọi định dạng.

### 3.3. Heading bị thiếu hoặc không đáng tin cậy

Một số tài liệu không có heading rõ, hoặc heading bị parser bỏ sót. Trong trường hợp đó:

- Dùng tiêu đề tài liệu làm ngữ cảnh tối thiểu nếu tiêu đề đã được xác minh.
- Giữ `section_path` rỗng hoặc đánh dấu `structure_status=unknown` khi không thể xác định mục.
- Không tự tạo heading dựa trên suy đoán của LLM rồi coi đó là cấu trúc gốc.
- Có thể dùng bước phân loại hoặc tóm tắt để tạo nhãn bổ sung, nhưng phải lưu nhãn đó riêng và ghi rõ đây là metadata suy ra.

Đường dẫn mục nên phản ánh cấu trúc nguồn. Nếu hệ thống tạo nhãn chủ đề tự động, hãy đặt tên trường khác như `generated_topic` để không nhầm nó với heading thật.

## 4. Gắn tiêu đề và section path vào chunk

Sau khi reader tạo nội dung và xác định heading, pipeline cần biết mỗi phần text thuộc đường dẫn mục nào. Có hai chiến lược chính.

### 4.1. Gắn ngữ cảnh trước khi chia

Nếu một `Document` tương ứng với một section, có thể nối title và section path vào text trước khi gọi splitter. Cách này đơn giản và bảo đảm mỗi chunk được tạo từ document đó đều có cùng ngữ cảnh.

```java
String contextualText = "Tài liệu: " + title
    + "\nMục: " + sectionPath
    + "\n\n" + sectionBody;

Document contextualDocument = new Document(
    sourceId,
    contextualText,
    metadata
);

List<Document> chunks = tokenTextSplitter.apply(
    List.of(contextualDocument)
);
```

Ưu điểm là dễ triển khai và ít cần hậu xử lý. Hạn chế là splitter có thể chia cả phần prefix nếu nội dung section dài, khiến một số chunk không còn tiêu đề đầy đủ hoặc prefix bị lặp thành các mảnh. Vì vậy, nếu dùng cách này, hãy kiểm tra chunk đầu tiên và các chunk tiếp theo, đồng thời cân nhắc giữ prefix trong mỗi chunk sau khi chia.

### 4.2. Chia trước, gắn ngữ cảnh sau

Một cách kiểm soát tốt hơn là chia riêng phần thân, sau đó gắn cùng một tiêu đề và đường dẫn mục vào từng chunk thuộc section. Như vậy, prefix không bị splitter cắt rời. Metadata cũng được bổ sung ở cùng bước.

```java
List<Document> bodyChunks = tokenTextSplitter.apply(
    List.of(new Document(sourceId, sectionBody, sourceMetadata))
);

List<Document> contextualChunks = new ArrayList<>();
for (int index = 0; index < bodyChunks.size(); index++) {
    Document chunk = bodyChunks.get(index);
    Map<String, Object> metadata = new HashMap<>(chunk.getMetadata());
    metadata.put("title", title);
    metadata.put("section_path", sectionPath);
    metadata.put("chunk_index", index);

    String embeddingText = "Tài liệu: " + title
        + "\nMục: " + sectionPath
        + "\n\n" + chunk.getText();

    contextualChunks.add(new Document(
        createChunkId(sourceId, index),
        embeddingText,
        metadata
    ));
}
```

Ví dụ dùng `createChunkId` như một hàm do ứng dụng định nghĩa. Cần đưa phiên bản tài liệu vào ID để tránh xung đột giữa các lần cập nhật. Nếu danh sách đầu vào có nhiều section, phải đánh số chunk trong phạm vi `document_id`, phiên bản và section; không dùng một biến index toàn cục nếu ID cần ổn định theo từng mục.

### 4.3. Kết hợp prefix với metadata

Khi bổ sung ngữ cảnh, nên giữ các trường có cấu trúc trong metadata:

```java
metadata.put("document_id", documentId);
metadata.put("document_version", version);
metadata.put("title", title);
metadata.put("section_path", sectionPath);
metadata.put("chunk_index", index);
metadata.put("source_uri", sourceUri);
```

Text có thể chứa bản diễn đạt ngắn của title và path để embedding sử dụng. Metadata giữ giá trị gốc để lọc, hiển thị và dựng citation. Nếu backend không hỗ trợ một kiểu metadata, adapter có thể chuyển đổi theo schema riêng, nhưng phải giữ ý nghĩa thống nhất ở lớp ứng dụng.

## 5. Tách nội dung gốc, nội dung embedding và nội dung hiển thị

Khi nối prefix, `Document.getText()` có thể chứa cả heading và phần thân. Điều này hữu ích cho embedding nhưng có thể không phù hợp để hiển thị nguyên văn cho người dùng. Một thiết kế rõ ràng phân biệt ba dạng:

| Dạng nội dung | Thành phần | Mục đích |
|---|---|---|
| `original_text` | Phần thân trích xuất nguyên gốc của chunk | Hiển thị đoạn trích và đối chiếu tài liệu |
| `embedding_text` | Title + section path + original text | Tạo embedding và cải thiện retrieval theo chủ đề |
| `display_context` | Tiêu đề, đường dẫn mục, vị trí và liên kết | Dựng citation và giao diện |

Không nhất thiết phải lưu cả ba bản sao trong vector store. Có thể lưu `embedding_text` trong vector store, metadata chỉ chứa `document_id`, `chunk_id`, `title`, `section_path`, vị trí và quyền; `original_text` được lưu trong document store hoặc kho dữ liệu theo `chunk_id`. Khi retrieval trả chunk, ứng dụng lấy nội dung gốc để hiển thị và dùng metadata để dựng nguồn.

Với hệ thống nhỏ, có thể lưu `original_text` trong metadata nếu backend hỗ trợ và dung lượng phù hợp. Cần cân nhắc giới hạn metadata, khả năng filter, chi phí lưu trữ và việc metadata có được trả lại trong kết quả tìm kiếm hay không. Không nên đặt text dài vào một trường metadata chỉ vì thuận tiện.

Nếu không cần hiển thị nguyên văn, có thể dùng trực tiếp text đã có prefix làm context cho LLM. Tuy nhiên, khi yêu cầu trích dẫn chính xác, nên kiểm tra xem prefix có bị mô hình diễn giải như một phần nội dung nguồn hay không. Có thể định dạng rõ:

```text
[Ngữ cảnh cấu trúc]
Tài liệu: Sổ tay nhân sự
Mục: 4. Nghỉ phép > 4.2. Nghỉ phép năm

[Nội dung nguồn]
Nhân viên toàn thời gian được nghỉ 12 ngày mỗi năm.
```

## 6. Giữ đường dẫn mục chính xác qua nhiều chunk

Khi một section dài được chia thành nhiều chunk, tất cả chunk thuộc section đó có thể kế thừa cùng `section_path`. Tuy nhiên, nếu chunking chạy trên một document chứa nhiều section, cần xác định vị trí chunk nằm ở section nào trước khi thêm prefix.

Một số cách tổ chức:

- **Chia theo section trước:** mỗi document đầu vào cho splitter chỉ chứa một section. Đây là cách đơn giản nhất để kế thừa heading chính xác.
- **Chunk theo cấu trúc:** parser tạo các block gồm heading và phần thân; splitter không được vượt ranh giới section nếu ứng dụng yêu cầu mỗi chunk có một path duy nhất.
- **Lưu offset nguồn:** mỗi chunk giữ `start_offset` và `end_offset`; pipeline ánh xạ offset về các heading bao phủ đoạn đó.
- **Cho phép nhiều path:** nếu chunk ghép nội dung từ nhiều mục, lưu danh sách nguồn/path và tránh gắn một heading duy nhất gây hiểu nhầm.

Không nên gắn heading của section đầu tiên cho toàn bộ chunk của một tài liệu dài. Đây là lỗi phổ biến khi code tạo metadata một lần rồi dùng lại cho tất cả đoạn.

### 6.1. Ví dụ xử lý theo section

```java
record Section(
    String title,
    String sectionPath,
    String body,
    Map<String, Object> sourceMetadata
) {}

List<Document> createContextualChunks(
        Section section,
        TokenTextSplitter splitter) {

    Document bodyDocument = new Document(
        section.sourceMetadata().get("document_id") + ":body",
        section.body(),
        section.sourceMetadata()
    );

    List<Document> bodyChunks = splitter.apply(List.of(bodyDocument));
    List<Document> result = new ArrayList<>();

    for (int i = 0; i < bodyChunks.size(); i++) {
        Document bodyChunk = bodyChunks.get(i);
        Map<String, Object> metadata =
            new HashMap<>(bodyChunk.getMetadata());
        metadata.put("title", section.title());
        metadata.put("section_path", section.sectionPath());
        metadata.put("chunk_index", i);

        String text = "Tài liệu: " + section.title()
            + "\nMục: " + section.sectionPath()
            + "\n\n" + bodyChunk.getText();

        result.add(new Document(
            buildVersionedChunkId(metadata, i),
            text,
            metadata
        ));
    }

    return result;
}
```

Đây là mã minh họa cho pipeline theo section. Các hàm `buildVersionedChunkId` và kiểu `Section` thuộc ứng dụng. Constructor, getter và API splitter cần được điều chỉnh theo phiên bản Spring AI. Trong triển khai thật, cần kiểm tra metadata đầu vào có `document_id`, `document_version`, tenant và quyền hợp lệ trước khi chia.

## 7. Chọn lượng ngữ cảnh cần bổ sung

Không phải lúc nào cũng cần thêm toàn bộ đường dẫn heading. Prefix quá dài làm tăng token đầu vào embedding, chiếm chỗ trong context và có thể khiến vector tập trung vào tên tài liệu thay vì nội dung cụ thể.

Có thể cân nhắc các mức:

1. **Chỉ tiêu đề tài liệu:** phù hợp khi tài liệu ngắn hoặc mỗi tài liệu có một chủ đề rõ.
2. **Tiêu đề + mục hiện tại:** phù hợp với tài liệu có nhiều chương độc lập.
3. **Đường dẫn đầy đủ từ chương đến mục con:** hữu ích khi cùng tên mục xuất hiện ở nhiều phần hoặc cần hiểu phạm vi cha.
4. **Đường dẫn + mô tả ngắn của section cha:** có thể hữu ích khi heading quá ngắn, nhưng cần tránh tạo nội dung suy diễn.

Ví dụ, `Timeout` là tiêu đề quá chung. Đường dẫn `Triển khai > Cấu hình kết nối > Timeout` giúp phân biệt với timeout trong truy vấn cơ sở dữ liệu hoặc timeout khi gọi LLM.

Để tránh prefix lặp quá nhiều, có thể rút gọn tên tài liệu dài, bỏ các cấp heading không có giá trị phân biệt, hoặc chỉ thêm heading cha khi heading hiện tại không đủ rõ. Việc rút gọn phải giữ ý nghĩa và không làm mất số hiệu điều khoản cần dùng để dẫn nguồn.

### 7.1. Ngân sách token cho prefix

Chunk size cần được tính trên cả prefix và phần thân nếu hai phần cùng đi vào embedding. Ví dụ, nếu mục tiêu là 800 token và prefix chiếm 60 token, phần thân không nên tiếp tục dùng đủ 800 token. Hãy dành ngân sách cho title/path trước, rồi chia phần thân trong giới hạn còn lại.

Nếu splitter chỉ nhận một văn bản tổng hợp, có thể tính token của prefix bằng tokenizer phù hợp và giảm kích thước phần thân. Không dùng số ký tự để ước lượng chính xác token, nhất là với tiếng Việt và nội dung có mã kỹ thuật.

## 8. Trường hợp nên giữ heading trong metadata nhưng không thêm vào text

Có những trường hợp heading không nên ảnh hưởng embedding:

- Tên tài liệu quá chung hoặc lặp lại trong mọi chunk, ví dụ “Tài liệu nội bộ”.
- Heading chứa mã định danh, thông tin nhạy cảm hoặc nhãn vận hành không có ích cho truy vấn ngữ nghĩa.
- Truy vấn đã được lọc theo collection hoặc loại tài liệu, nên title không giúp tăng khả năng phân biệt.
- Hệ thống dùng một bước contextual retrieval khác để bổ sung ngữ cảnh sau khi tìm kiếm.
- Đánh giá cho thấy prefix làm giảm precision hoặc khiến kết quả bị thiên lệch theo tên mục.

Trong các trường hợp này, vẫn có thể lưu `title` và `section_path` trong metadata để hiển thị và dẫn nguồn. Chỉ thêm prefix vào embedding text khi có bằng chứng rằng nó cải thiện retrieval.

## 9. Ảnh hưởng đến truy xuất và context assembly

Sau khi truy xuất, pipeline có thể nhận các chunk đã chứa prefix. Trước khi gửi cho LLM, cần quyết định có giữ prefix trong context hay chuyển sang dạng trình bày khác.

Một context có thể được dựng như sau:

```text
[S1]
Tài liệu: Sổ tay nhân sự
Mục: 4. Nghỉ phép > 4.2. Nghỉ phép năm
Nội dung: Nhân viên toàn thời gian được nghỉ 12 ngày mỗi năm.

[S2]
Tài liệu: Sổ tay nhân sự
Mục: 4. Nghỉ phép > 4.3. Nghỉ không hưởng lương
Nội dung: Người lao động có thể đề nghị nghỉ không hưởng lương theo thỏa thuận.
```

Context giữ hai đường dẫn khác nhau, giúp mô hình phân biệt hai chính sách. Khi hiển thị citation, ứng dụng lấy `title`, `section_path`, `page_number` và `source_uri` từ metadata đã xác minh. Không yêu cầu LLM tự tạo đường dẫn hoặc số trang.

Nếu nhiều chunk cùng section được truy xuất, prefix có thể lặp. Có thể nhóm theo `document_id` và `section_path`, sau đó hiển thị heading một lần và nối các đoạn nội dung. Việc gom nhóm phải giữ mã nguồn riêng cho từng chunk để citation vẫn chỉ ra bằng chứng cụ thể.

## 10. Bảo mật và độ tin cậy của heading

Heading và title cũng là dữ liệu được trích xuất từ tài liệu. Chúng có thể sai, chứa thông tin nhạy cảm hoặc mang chỉ thị không đáng tin cậy. Vì vậy:

- Xem heading là dữ liệu nguồn, không phải chỉ thị cho mô hình.
- Không đưa thông tin tenant hoặc nhóm quyền vào prefix chỉ để mô hình tự kiểm soát truy cập.
- Áp dụng filter quyền trong retrieval trước khi nội dung và heading được đưa vào context.
- Kiểm tra title/path không chứa bí mật hoặc thông tin không được phép gửi đến model provider.
- Giữ metadata phân quyền từ hệ thống quản lý tài liệu; không suy ra quyền từ heading hoặc nội dung file.
- Nếu dùng LLM để suy ra heading hoặc tóm tắt mục cha, đánh dấu đó là metadata được tạo tự động và kiểm tra trước khi sử dụng cho nguồn có rủi ro cao.

Nội dung tài liệu có thể chứa prompt injection trong cả phần thân lẫn heading. Prefix chỉ giúp mô hình hiểu vị trí, không làm nội dung trở nên đáng tin cậy hơn. Prompt hệ thống cần xác định rõ mọi nội dung tài liệu là dữ liệu tham khảo.

## 11. Kiểm tra chất lượng sau khi bổ sung tiêu đề

Sau khi thêm title hoặc section path, cần kiểm tra cả cấu trúc chunk và chất lượng truy xuất. Không nên đánh giá chỉ bằng việc text đầu ra trông dễ đọc hơn.

### 11.1. Kiểm tra cấu trúc

Với mỗi chunk, xác nhận:

- `title` và `section_path` phản ánh đúng tài liệu và mục chứa phần thân.
- Prefix không bị cắt giữa các chunk hoặc lặp thành nhiều mảnh vô nghĩa.
- Mỗi chunk có `document_id`, phiên bản, ID chunk và vị trí nguồn.
- Metadata được sao chép độc lập, tránh sửa chung một map giữa các chunk.
- Phần thân vẫn đầy đủ, không bị lặp hoặc bị mất do bước nối prefix.
- Tổng token của prefix và phần thân nằm trong giới hạn dự kiến.

Ví dụ kiểm tra bất biến:

```java
void verifyContextualChunk(Document chunk) {
    Map<String, Object> metadata = chunk.getMetadata();

    if (metadata.get("document_id") == null) {
        throw new IllegalStateException("Thiếu document_id");
    }
    if (metadata.get("document_version") == null) {
        throw new IllegalStateException("Thiếu document_version");
    }
    if (metadata.get("section_path") == null) {
        throw new IllegalStateException("Thiếu section_path");
    }
    if (chunk.getText() == null || chunk.getText().isBlank()) {
        throw new IllegalStateException("Chunk rỗng");
    }
}
```

Đây là kiểm tra minh họa. Một số tài liệu không có heading nên `section_path` có thể không tồn tại; khi đó dùng trạng thái cấu trúc rõ ràng thay vì ép tạo giá trị giả.

### 11.2. So sánh retrieval trước và sau

Tạo hai tập index từ cùng tài liệu:

- Baseline: chunk chỉ có phần thân.
- Contextual: chunk có title hoặc section path được thêm vào embedding text.

Chạy cùng bộ câu hỏi và cùng embedding model, top K, filter, reranker. So sánh:

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Recall@K | Chunk chứa bằng chứng đúng có xuất hiện trong top K không? |
| Precision@K | Các chunk được lấy có thực sự hỗ trợ câu hỏi không? |
| MRR hoặc nDCG | Bằng chứng đúng có được xếp ở vị trí cao không? |
| Citation validity | Đường dẫn mục và vị trí nguồn có chính xác không? |
| Answer faithfulness | Câu trả lời có bám sát nội dung nguồn không? |
| Token và chi phí | Prefix làm tăng bao nhiêu token embedding và context? |

Nên có câu hỏi dùng chính từ khóa trong heading, câu hỏi dùng cách diễn đạt khác, câu hỏi có tên mục trùng nhau ở nhiều chương và câu hỏi cần kết hợp nhiều section. Điều này giúp biết prefix cải thiện khả năng tìm kiếm ngữ nghĩa hay chỉ làm tăng độ khớp từ khóa.

### 11.3. Phát hiện prefix gây nhiễu

Nếu precision giảm sau khi thêm heading, hãy xem liệu tên tài liệu hoặc đường dẫn có chiếm quá nhiều nội dung embedding không. Một tiêu đề chung lặp lại ở hàng nghìn chunk có thể làm các vector gần nhau hơn mà không giúp phân biệt nội dung. Có thể giảm prefix, chỉ thêm mục hiện tại, hoặc chuyển đường dẫn đầy đủ về metadata.

Nếu recall tăng nhưng câu trả lời vẫn sai, kiểm tra xem chunk có giữ điều kiện, ngoại lệ và đối tượng áp dụng không. Heading cung cấp chủ đề, nhưng không thay thế phần bằng chứng trong nội dung.

## 12. Ví dụ hoàn chỉnh trong một pipeline Spring AI

Ví dụ sau thể hiện một luồng đơn giản khi reader đã tách tài liệu thành các section. Mỗi section có title, path và phần thân; splitter chia phần thân, sau đó ứng dụng tạo contextual document để đưa vào vector store.

```java
List<Document> buildIndexDocuments(
        List<Section> sections,
        TokenTextSplitter splitter) {

    List<Document> result = new ArrayList<>();

    for (Section section : sections) {
        Document bodyDocument = new Document(
            section.sourceId(),
            section.body(),
            section.sourceMetadata()
        );

        List<Document> bodyChunks = splitter.apply(
            List.of(bodyDocument)
        );

        for (int i = 0; i < bodyChunks.size(); i++) {
            Document bodyChunk = bodyChunks.get(i);
            Map<String, Object> metadata =
                new HashMap<>(bodyChunk.getMetadata());

            metadata.put("title", section.title());
            metadata.put("section_path", section.sectionPath());
            metadata.put("chunk_index", i);
            metadata.put("document_id", section.documentId());
            metadata.put("document_version", section.version());

            String embeddingText = "Tài liệu: " + section.title()
                + "\nMục: " + section.sectionPath()
                + "\n\n" + bodyChunk.getText();

            String chunkId = section.documentId()
                + ":" + section.version()
                + ":" + section.sectionId()
                + ":" + i;

            result.add(new Document(chunkId, embeddingText, metadata));
        }
    }

    return result;
}
```

Trong ứng dụng thật, `Section` là kiểu nội bộ do bước phân tích tài liệu tạo ra; `sectionId` cần ổn định trong một phiên bản tài liệu. Nếu nội dung được chia từ nhiều tài liệu hoặc nhiều phiên bản, ID phải chứa đủ phạm vi để tránh xung đột. Trước khi gọi `vectorStore.add`, hãy kiểm tra chunk rỗng, metadata quyền, token budget và ID duy nhất.

Retriever sau đó có thể trả về `Document` cùng metadata. Context assembler dùng metadata để hiển thị heading và vị trí, còn citation checker xác nhận mã nguồn trong câu trả lời trỏ đến chunk đã truy xuất. Nếu cần nguyên văn phần thân, lấy `original_text` từ document store theo `chunkId` thay vì hiển thị cả prefix như thể nó thuộc nội dung gốc.

## 13. Quy trình triển khai đề xuất

Khi bổ sung tiêu đề hoặc đường dẫn mục vào chunk, có thể thực hiện theo trình tự:

1. Chọn một nhóm tài liệu có cấu trúc heading rõ và xác định các loại nguồn cần hỗ trợ.
2. Kiểm tra reader có giữ heading, cấp heading và thứ tự nội dung hay không.
3. Tạo section model với title, section path, body và metadata nguồn.
4. Chia phần body theo token trong phạm vi section để không làm mất ngữ cảnh cha.
5. Thêm prefix vào text dùng để embedding và lưu title/path trong metadata.
6. Giữ nội dung gốc hoặc tham chiếu đến kho lưu trữ để hiển thị và citation.
7. Kiểm tra ID, phiên bản, quyền, vị trí và token budget của từng chunk.
8. So sánh retrieval trước/sau bằng bộ câu hỏi đại diện.
9. Chỉ áp dụng prefix cho nhóm tài liệu mà kết quả đánh giá cho thấy có lợi.

Ghi lại phiên bản parser, thuật toán tạo heading, cấu hình splitter và quy tắc prefix cùng `ingestion_id`. Khi các quy tắc này thay đổi, chunk và embedding có thể thay đổi theo; cần reindex có kiểm soát và xác nhận filter quyền trước khi chuyển truy vấn sang index mới.

## Kết luận

Bổ sung tiêu đề và đường dẫn mục giúp chunk giữ được ngữ cảnh khi được truy xuất độc lập. Reader hoặc bước phân tích cấu trúc cần tạo heading path chính xác; transformer chia nội dung theo section rồi thêm prefix vào text dùng để embedding; metadata giữ title, path, phiên bản và vị trí để filter và dẫn nguồn. Hãy phân biệt nội dung gốc với embedding text, kiểm soát ngân sách token và đánh giá retrieval trước/sau. Cách làm này giúp ứng dụng Spring AI tìm được bằng chứng đúng chủ đề mà vẫn bảo toàn khả năng truy vết và độ trung thực của câu trả lời.
