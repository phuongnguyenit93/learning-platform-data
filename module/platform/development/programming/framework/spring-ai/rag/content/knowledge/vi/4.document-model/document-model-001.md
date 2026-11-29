# Document và vai trò của nội dung, ID, metadata cùng điểm truy xuất

Trong Spring AI, `Document` là đơn vị dữ liệu trung tâm để biểu diễn nội dung tri thức mà pipeline Retrieval-Augmented Generation (RAG) nạp, lưu trữ, truy xuất và đưa vào ngữ cảnh cho mô hình ngôn ngữ. Một `Document` có thể đại diện cho cả tài liệu đã đọc hoặc một đoạn nhỏ (chunk) sau khi chia tài liệu. Nó kết hợp nội dung văn bản với định danh và metadata; khi được trả về từ một lần tìm kiếm, kết quả còn có thể mang điểm truy xuất.

Bốn khía cạnh này có mục đích khác nhau:

- **Nội dung (`text`)** cho biết đoạn tri thức thực sự chứa thông tin gì.
- **ID (`id`)** xác định một bản ghi cụ thể để có thể tham chiếu, cập nhật hoặc xóa.
- **Metadata** mô tả nguồn gốc và thuộc tính của nội dung, hỗ trợ lọc, phân quyền và dẫn nguồn.
- **Điểm truy xuất (`score`)** cho biết mức độ phù hợp của kết quả với một truy vấn theo cách tính của hệ thống tìm kiếm.

Hiểu đúng các trường này giúp thiết kế mô hình dữ liệu nhất quán từ bước nạp tài liệu đến lúc trả lời. Nếu ID không ổn định, hệ thống khó quản lý vòng đời chunk. Nếu metadata không đủ, câu trả lời khó dẫn nguồn hoặc lọc theo quyền. Nếu diễn giải score như xác suất đúng, ứng dụng có thể đưa ra quyết định sai về chất lượng bằng chứng.

## Document nằm ở đâu trong kiến trúc RAG?

Trong module `SPRING_AI_RAG`, mục tiêu là xây dựng ứng dụng RAG bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. `Document` nối các công đoạn đó với nhau: bộ đọc tài liệu tạo ra nội dung, bộ chia nhỏ tạo các `Document` phù hợp, `VectorStore` lưu và trả về chúng, còn tầng điều phối chọn nội dung để đưa vào prompt của `ChatClient`.

Một luồng điển hình:

```mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Đọc và chuẩn hóa"]
    B --> C["Chia thành các chunk"]
    C --> D["Tạo Document: text + id + metadata"]
    D --> E["EmbeddingModel"]
    E --> F["VectorStore lưu nội dung, vector, metadata"]
    Q["Câu hỏi người dùng"] --> G["Truy vấn VectorStore"]
    F --> G
    G --> H["Document kết quả + score nếu có"]
    H --> I["Chọn và ghép context, giữ liên kết nguồn"]
    I --> J["ChatClient"]
    J --> K["ChatModel sinh câu trả lời"]
```

Sơ đồ mô tả các trách nhiệm logic. Trong một số triển khai, `VectorStore` gọi `EmbeddingModel` khi thêm hoặc tìm kiếm; trong triển khai khác, ứng dụng có thể quản lý embedding riêng. Điểm quan trọng là đối tượng `Document` phải giữ được liên kết giữa nội dung, định danh và nguồn gốc qua từng bước.

## Cấu trúc và cách tạo Document

`Document` thuộc package `org.springframework.ai.document`. Các API Spring AI phổ biến cho phép tạo đối tượng từ nội dung, từ nội dung kèm metadata hoặc từ ID, nội dung và metadata. Cách khởi tạo cụ thể có thể thay đổi theo phiên bản Spring AI; các ví dụ dưới đây minh họa API constructor thường dùng.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

Document document = new Document(
        "policy-2025-v3-chunk-0007",
        "Mọi tài khoản quản trị phải bật xác thực đa yếu tố.",
        Map.of(
                "sourceId", "security-policy-001",
                "sourceName", "security-policy.pdf",
                "page", 12,
                "section", "3.2",
                "version", "2025-10",
                "tenantId", "tenant-a"
        )
);

vectorStore.add(List.of(document));
```

Trong ví dụ, `text` chứa một đoạn chính sách; `id` nhận diện chunk; metadata mô tả tài liệu, vị trí, phiên bản và phạm vi tenant. Khi gọi `vectorStore.add`, triển khai vector store được cấu hình sẽ lưu nội dung cùng biểu diễn vector và metadata theo cơ chế của nó.

Có thể tạo `Document` không chỉ từ văn bản thuần mà còn từ kết quả của bộ đọc PDF, HTML, Word hoặc các nguồn dữ liệu khác. Dù nguồn là gì, trước khi thêm vào kho cần chuẩn hóa nội dung, xác định ranh giới chunk và gắn metadata có ý nghĩa. Đừng để thông tin nguồn chỉ tồn tại trong tên file hoặc trong log của bộ nạp; nó cần đi cùng chunk để các bước sau có thể truy nguyên.

## Nội dung: phần bằng chứng mà mô hình có thể sử dụng

Trường nội dung thường được truy cập qua `getText()`. Đây là văn bản đại diện cho tài liệu hoặc chunk. Với RAG, nội dung cần đủ thông tin để có thể hiểu khi đứng trong context, nhưng cũng đủ tập trung để truy xuất chính xác.

Ví dụ, một chunk chỉ chứa câu “Áp dụng trong trường hợp này” sẽ khó có ý nghĩa nếu câu giải thích đối tượng áp dụng nằm ở chunk trước. Khi chia tài liệu, nên cân nhắc giữ tiêu đề, tên mục, định nghĩa hoặc câu điều kiện cùng phần nội dung mà chúng bổ nghĩa. Với bảng, cần bảo toàn quan hệ giữa tiêu đề cột và giá trị; với quy định, phải giữ nguyên phủ định, ngoại lệ, đơn vị, ngày hiệu lực và phạm vi áp dụng.

Nội dung của `Document` thường tham gia vào việc tạo embedding và sau đó có thể được ghép vào prompt. Metadata không tự động thay thế nội dung: nếu thông tin quan trọng chỉ được lưu trong metadata nhưng tầng dựng context không đưa nó vào prompt, mô hình có thể không biết thông tin đó. Ngược lại, không nên nhồi mọi thuộc tính quản trị vào `text`; hãy dùng metadata cho dữ liệu mô tả và lọc.

Các nguyên tắc quản lý nội dung:

- Giữ văn bản đã chuẩn hóa nhưng không làm thay đổi ý nghĩa hoặc số liệu nguồn.
- Không ghép những đoạn thuộc chủ đề hoặc phiên bản khác nhau chỉ để tạo chunk dài hơn.
- Giữ tiêu đề và thông tin định vị cần thiết để chunk có thể được hiểu độc lập.
- Tránh đưa bí mật, thông tin cá nhân không cần thiết hoặc dữ liệu không được phép xử lý vào nội dung embedding.
- Lưu dấu vết tới tài liệu nguồn để có thể kiểm tra lại khi phát hiện lỗi parse hoặc câu trả lời sai.

## ID: định danh của tài liệu và từng chunk

`id` xác định một đối tượng `Document` trong phạm vi lưu trữ. Nó hỗ trợ tham chiếu đến chunk cụ thể, phát hiện bản ghi trùng, cập nhật hoặc xóa dữ liệu khi tài liệu nguồn thay đổi. Một tài liệu gốc có thể sinh ra nhiều chunk; vì vậy, ID của tài liệu nguồn và ID của từng chunk cần được phân biệt.

Ví dụ một tài liệu `security-policy-001` có ba chunk có thể dùng các ID như:

| Loại đối tượng | ID ví dụ | Ý nghĩa |
|---|---|---|
| Tài liệu nguồn | `security-policy-001` | Định danh file hoặc bản tài liệu |
| Chunk thứ nhất | `security-policy-001-v3-0001` | Đoạn đầu của phiên bản 3 |
| Chunk thứ hai | `security-policy-001-v3-0002` | Đoạn thứ hai của phiên bản 3 |
| Chunk thứ ba | `security-policy-001-v3-0003` | Đoạn thứ ba của phiên bản 3 |

Trong hệ thống cần tái nạp dữ liệu, nên cân nhắc tạo ID chunk ổn định từ ID nguồn, phiên bản nội dung và chỉ số chunk hoặc một định danh xác định khác. Cách này giúp tìm lại đúng bản ghi khi đồng bộ. ID ổn định cần được thiết kế cùng chiến lược xử lý khi nội dung hoặc thuật toán chia chunk thay đổi; nếu không, một chunk mới có thể vô tình dùng lại ID của nội dung cũ.

Không nên dùng cùng một ID nguồn cho tất cả chunk. Cũng không nên giả định mọi `VectorStore` có cùng hành vi khi thêm bản ghi mang ID đã tồn tại: có triển khai thay thế, có triển khai báo lỗi hoặc có quy tắc riêng. Khi cập nhật tài liệu, cần kiểm tra hợp đồng của vector store đang dùng và thực hiện quy trình xóa/thêm hoặc upsert phù hợp để không giữ các chunk cũ ngoài ý muốn.

ID cũng không phải bằng chứng về quyền truy cập. Biết ID của một chunk không có nghĩa người dùng được phép đọc nội dung chunk đó. Mọi thao tác lấy dữ liệu theo ID vẫn phải kiểm tra quyền ở tầng ứng dụng hoặc cơ chế phân quyền của kho dữ liệu.

## Metadata: nguồn gốc, mô tả và điều kiện lọc

Metadata là tập thuộc tính đi kèm `Document`, thường được biểu diễn bằng `Map<String, Object>` và truy cập qua `getMetadata()`. Nó cung cấp thông tin mà văn bản chunk có thể không chứa hoặc không nên lặp lại, chẳng hạn nguồn, trang, mục, phiên bản, thời gian hiệu lực và phạm vi dữ liệu.

Một bộ metadata hữu ích cho tài liệu kỹ thuật hoặc chính sách có thể gồm:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `sourceId` | `security-policy-001` | Liên kết về tài liệu nguồn |
| `sourceName` | `security-policy.pdf` | Tên hiển thị để dẫn nguồn |
| `page` | `12` | Vị trí trang trong tài liệu |
| `section` | `3.2` | Vị trí theo cấu trúc tài liệu |
| `version` | `2025-10` | Phân biệt các phiên bản |
| `effectiveFrom` | `2025-10-01` | Ngày bắt đầu hiệu lực |
| `tenantId` | `tenant-a` | Giới hạn phạm vi dữ liệu |
| `classification` | `internal` | Phân loại mức độ nhạy cảm |

Chỉ lưu metadata có mục đích rõ ràng. Tên trường nên ổn định, kiểu dữ liệu nhất quán và giá trị có thể kiểm tra. Một số vector store giới hạn kiểu dữ liệu, tên trường hoặc khả năng lọc; vì vậy, nên ưu tiên các giá trị đơn giản như chuỗi, số, boolean và kiểm tra hỗ trợ của triển khai trước khi dùng cấu trúc lồng nhau.

### Metadata hỗ trợ lọc truy xuất

Giả sử một kho chứa tài liệu của nhiều tenant. Câu hỏi của tenant `tenant-a` chỉ được tìm trong các chunk mà người dùng có quyền truy cập. Với vector store hỗ trợ biểu thức lọc metadata, ứng dụng có thể gửi điều kiện tenant cùng truy vấn:

```java
SearchRequest request = SearchRequest.builder()
        .query("Tài khoản quản trị phải áp dụng biện pháp xác thực nào?")
        .topK(5)
        .filterExpression("tenantId == 'tenant-a'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Biểu thức trên là ví dụ minh họa; cú pháp và toán tử lọc được hỗ trợ phụ thuộc vector store. Giá trị tenant phải lấy từ danh tính đã xác thực ở phía máy chủ, không lấy trực tiếp từ dữ liệu người dùng gửi lên mà chưa kiểm tra. Với hệ thống có ACL chi tiết, điều kiện truy xuất phải phản ánh quyền trên từng tài liệu hoặc nhóm tài liệu.

Metadata filter giúp giới hạn tập ứng viên, nhưng metadata tự nó không phải một cơ chế phân quyền hoàn chỉnh. Nếu metadata bị gán sai hoặc filter bị bỏ qua, dữ liệu có thể rò rỉ giữa tenant. Cần kiểm tra quyền ở tầng ứng dụng và kiểm thử các tình huống truy cập chéo tenant. Không đưa chunk ngoài quyền vào prompt với hy vọng `ChatModel` sẽ tự từ chối tiết lộ.

### Metadata hỗ trợ dẫn nguồn

Khi trả lời, hệ thống thường cần chỉ ra tài liệu, trang hoặc mục đã hỗ trợ nhận định. `sourceId`, `sourceName`, `page` và `section` tạo thành cơ sở để dựng citation. Mỗi chunk cần giữ metadata nguồn từ lúc nạp đến lúc được chọn vào context.

Ví dụ tạo thông tin nguồn cho từng kết quả:

```java
for (Document result : results) {
    Map<String, Object> metadata = result.getMetadata();
    String sourceName = String.valueOf(metadata.get("sourceName"));
    Object page = metadata.get("page");

    // Dùng ID và metadata để tạo citation gắn với chunk này.
    log.info("documentId={}, source={}, page={}",
            result.getId(), sourceName, page);
}
```

Trong ứng dụng hoàn chỉnh, nên trả citation thành trường dữ liệu riêng, gồm ít nhất ID chunk, ID nguồn, tên nguồn và vị trí. Không yêu cầu mô hình tự bịa tên file hoặc số trang từ văn bản. Tầng ứng dụng có thể liên kết từng nhận định với danh sách chunk đã thực sự được gửi trong context, sau đó xác minh nguồn trước khi hiển thị.

## Điểm truy xuất (score): mức phù hợp theo một truy vấn

Khi `VectorStore` trả kết quả tìm kiếm, mỗi `Document` có thể mang một điểm truy xuất, thường được đọc qua API score của phiên bản Spring AI đang sử dụng. Điểm này phản ánh mức độ phù hợp giữa câu hỏi và tài liệu theo phép đo hoặc cách chuẩn hóa của vector store.

Score có ý nghĩa trong ngữ cảnh của một truy vấn cụ thể. Cùng một `Document` có thể có điểm khác nhau khi câu hỏi thay đổi. Điểm cũng có thể vắng mặt nếu triển khai không cung cấp hoặc không ánh xạ nó vào đối tượng kết quả.

Ví dụ quan sát ID, score và nguồn:

```java
List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query(question)
                .topK(5)
                .build()
);

for (Document result : results) {
    Double score = result.getScore();
    log.info("id={}, score={}, source={}",
            result.getId(),
            score,
            result.getMetadata().get("sourceName"));
}
```

Hãy kiểm tra API và hành vi của vector store cụ thể trong phiên bản đang dùng. Ý nghĩa, thang điểm, cách chuẩn hóa và chiều so sánh có thể phụ thuộc triển khai; không được giả định rằng mọi hệ thống đều dùng cùng một thang điểm hoặc điểm lớn hơn luôn có nghĩa giống nhau.

### Score không phải xác suất đúng

Một kết quả có score cao chỉ cho biết nó phù hợp hơn theo tiêu chí tìm kiếm đang dùng. Nó không chứng minh nội dung đúng, còn hiệu lực hoặc đủ để trả lời. Một tài liệu cũ có thể rất gần về ngữ nghĩa với câu hỏi nhưng không còn áp dụng. Một chunk có score thấp hơn vẫn có thể chứa điều kiện pháp lý hoặc ngoại lệ quan trọng.

Không nên:

- Diễn giải `0.85` thành xác suất 85% câu trả lời đúng.
- So sánh score giữa hai vector store, hai metric hoặc hai model embedding mà chưa hiệu chuẩn.
- Dùng một ngưỡng cố định cho mọi loại câu hỏi và mọi tập dữ liệu.
- Loại bỏ một tài liệu chỉ dựa trên score mà không đánh giá recall và tác động đến bằng chứng.
- Để mô hình tự suy ra score hoặc quyền truy cập từ nội dung văn bản.

Nên đánh giá score bằng bộ truy vấn có nhãn. Đo xem tài liệu liên quan xuất hiện trong top K hay không, vị trí của nó và score phân bố ra sao. Nếu cần ngưỡng lọc, hiệu chỉnh trên dữ liệu đại diện, theo dõi false negative và kiểm tra lại sau khi thay embedding model, index hoặc tập dữ liệu.

## Kết hợp bốn trường trong một quy trình thực tế

Giả sử ứng dụng lưu một chính sách xác thực đa yếu tố. Mỗi chunk có thể được tạo như sau:

```java
Document chunk = new Document(
        "security-policy-001-v3-0007",
        "Mọi tài khoản quản trị phải bật xác thực đa yếu tố trước khi "
                + "được cấp quyền truy cập môi trường production.",
        Map.of(
                "sourceId", "security-policy-001",
                "sourceName", "security-policy.pdf",
                "page", 12,
                "section", "3.2",
                "version", "v3",
                "effectiveFrom", "2025-10-01",
                "tenantId", "tenant-a",
                "classification", "internal"
        )
);

vectorStore.add(List.of(chunk));
```

Khi người dùng hỏi, ứng dụng tìm các chunk phù hợp rồi kiểm tra từng trường:

```java
List<Document> matches = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query("Tài khoản nào phải bật MFA trước khi truy cập production?")
                .topK(5)
                .filterExpression("tenantId == 'tenant-a'")
                .build()
);

for (Document match : matches) {
    log.info("id={}, score={}, text={}",
            match.getId(), match.getScore(), match.getText());
}
```

Trong quy trình này:

1. `text` chứa bằng chứng cụ thể về đối tượng và điều kiện áp dụng.
2. `id` cho phép xác định chính xác chunk đã được truy xuất.
3. Metadata chỉ ra tài liệu nguồn, trang, mục, phiên bản và phạm vi tenant.
4. `score` hỗ trợ xem xét thứ hạng tương đối của kết quả theo truy vấn hiện tại.

Sau khi chọn chunk, tầng RAG ghép nội dung cần thiết vào prompt của `ChatClient`. Ứng dụng giữ lại ID và metadata của các chunk đã sử dụng để tạo citation. Nếu câu trả lời nói rằng mọi tài khoản đều phải bật MFA trong khi chunk chỉ nói đến tài khoản quản trị, có thể đối chiếu prompt, đầu ra và ID nguồn để xác định mô hình đã suy diễn sai hay context đã bị mất điều kiện.

## Vòng đời Document khi tài liệu thay đổi

`Document` không chỉ là dữ liệu đầu vào của một lần gọi. Nó còn tham gia vào vòng đời của kho tri thức. Khi tài liệu nguồn được cập nhật, hệ thống cần biết chunk nào thuộc phiên bản cũ, chunk nào cần thêm và chunk nào cần xóa.

Một quy trình đồng bộ nên:

1. Xác định tài liệu nguồn và phiên bản mới.
2. Đọc lại, chuẩn hóa và chia chunk theo cấu hình hiện hành.
3. Tạo ID nhất quán cho các chunk của phiên bản mới.
4. Tạo embedding và ghi các chunk mới vào vector store.
5. Xóa hoặc vô hiệu hóa các chunk cũ theo chiến lược cập nhật của kho.
6. Xác nhận truy xuất không còn trả nội dung lỗi thời ngoài chính sách lưu phiên bản.

Không nên chỉ thêm chunk mới rồi để các chunk cũ tồn tại vô thời hạn. Khi có hai phiên bản mâu thuẫn, retrieval có thể trả về cả hai và làm mô hình tổng hợp sai. Metadata phiên bản và ngày hiệu lực giúp phát hiện mâu thuẫn, nhưng hệ thống vẫn cần quy tắc chọn phiên bản có thẩm quyền.

Nếu thuật toán chunking hoặc embedding model thay đổi, cần xem xét tái lập chỉ mục. ID ổn định theo phiên bản nguồn và cấu hình chunking giúp theo dõi thay đổi; metadata phiên bản embedding/index giúp tránh trộn các vector được tạo trong những không gian không tương thích.

## Những lỗi mô hình Document thường gặp

| Lỗi thiết kế | Hậu quả | Cách khắc phục |
|---|---|---|
| Mọi chunk dùng chung một ID | Ghi đè, trùng hoặc không thể quản lý từng chunk | Tạo ID riêng, ổn định cho mỗi chunk |
| ID thay đổi ngẫu nhiên mỗi lần nạp | Khó phát hiện bản ghi cũ và khó đồng bộ | Thiết kế ID dựa trên nguồn, phiên bản và vị trí hoặc định danh xác định |
| Nội dung bị cắt mất tiêu đề/điều kiện | Chunk mất nghĩa hoặc mô hình diễn giải sai | Điều chỉnh chunking và giữ cấu trúc liên quan |
| Metadata nguồn không được truyền sang chunk | Không thể dẫn nguồn hoặc truy nguyên | Sao chép và chuẩn hóa metadata nguồn khi chia chunk |
| Metadata tenant thiếu hoặc sai | Truy xuất nhầm phạm vi dữ liệu | Gắn metadata từ nguồn tin cậy và kiểm tra filter |
| Lưu dữ liệu nhạy cảm không cần thiết trong metadata | Tăng nguy cơ lộ dữ liệu qua log hoặc filter | Tối thiểu hóa dữ liệu, giới hạn quyền và thời hạn lưu |
| Coi score là độ tin cậy tuyệt đối | Loại nhầm bằng chứng hoặc chấp nhận kết quả sai | Hiệu chuẩn bằng tập đánh giá có nhãn |
| Chỉ giữ chuỗi citation do mô hình sinh | Nguồn có thể sai hoặc không hỗ trợ nhận định | Liên kết citation với ID chunk thực sự có trong context |

## Checklist thiết kế Document cho RAG

Trước khi đưa một nhóm tài liệu vào vận hành, hãy xác nhận:

- Mỗi `Document` có nội dung đủ rõ và không mất điều kiện quan trọng.
- Mỗi chunk có ID riêng, có thể truy nguyên và phù hợp với chiến lược cập nhật.
- Metadata nguồn, vị trí, phiên bản và phạm vi quyền được giữ xuyên suốt.
- Các kiểu metadata tương thích với vector store và biểu thức lọc đang sử dụng.
- Quyền truy cập được kiểm tra trước khi chunk đi vào context.
- Score được diễn giải theo hợp đồng của vector store và được hiệu chuẩn bằng dữ liệu đánh giá.
- Citation được dựng từ ID và metadata của chunk thực tế, không dựa vào nội dung mô hình tự tạo.
- Quy trình cập nhật có xử lý chunk cũ, phiên bản mâu thuẫn và thay đổi embedding.

`Document` là cầu nối giữa tri thức nguồn và câu trả lời do mô hình tạo ra. Nội dung cung cấp bằng chứng, ID duy trì khả năng nhận diện, metadata giữ ngữ cảnh và nguồn gốc, còn score hỗ trợ đánh giá thứ hạng của kết quả truy xuất. Khi bốn khía cạnh được quản lý nhất quán, ứng dụng Spring AI RAG dễ kiểm chứng câu trả lời, dẫn nguồn chính xác, bảo vệ dữ liệu và cải thiện chất lượng truy xuất.
