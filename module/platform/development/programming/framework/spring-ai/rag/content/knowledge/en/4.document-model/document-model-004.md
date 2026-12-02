# Metadata cho tiêu đề, URL, số trang và vị trí mục

## Metadata giúp Document có thể truy nguyên như thế nào?

Trong một ứng dụng Retrieval-Augmented Generation (RAG), nội dung văn bản của một chunk giúp mô hình hiểu và trả lời câu hỏi. Nhưng chỉ có văn bản thường chưa đủ để ứng dụng biết đoạn đó đến từ tài liệu nào, thuộc phiên bản nào, nằm ở trang nào hoặc người dùng có quyền xem hay không.

Spring AI biểu diễn nội dung được đưa vào pipeline bằng **Document**. Ngoài phần văn bản, mỗi Document có thể mang một tập metadata dạng key-value. Metadata mô tả nguồn gốc và ngữ cảnh của nội dung, hỗ trợ lọc kết quả, quản lý phiên bản, hiển thị dẫn nguồn và kiểm soát quyền truy cập.

Với module **SPRING_AI_RAG**, metadata là một phần của dữ liệu RAG cần được thiết kế ngay từ bước nạp tài liệu. Pipeline không chỉ cần tìm được đoạn có ý nghĩa gần với câu hỏi; nó còn cần giữ được thông tin để xác định đoạn đó đến từ đâu, chứng minh câu trả lời dựa trên nguồn nào, và chỉ cung cấp dữ liệu mà người dùng được phép truy cập.

## Document gồm nội dung và metadata

Một Document có hai phần chính:

- **Text:** nội dung văn bản được trích xuất hoặc chuẩn hóa từ nguồn.
- **Metadata:** các thuộc tính mô tả Document, chẳng hạn tiêu đề, URI nguồn, số trang, vị trí mục, phiên bản và thông tin phân loại.

Ví dụ, một đoạn trích từ tài liệu hướng dẫn có thể có nội dung “Dịch vụ cần xác thực token trước khi xử lý yêu cầu” và metadata cho biết đoạn đó thuộc tài liệu “Hướng dẫn tích hợp”, ở trang 12, mục “3.2 Xác thực”.

Trong Spring AI, metadata được biểu diễn bằng Map với khóa là chuỗi và giá trị là đối tượng. Ví dụ:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

Map<String, Object> metadata = new LinkedHashMap<>();
metadata.put("source_id", "integration-guide-v3");
metadata.put("title", "Hướng dẫn tích hợp dịch vụ");
metadata.put("source_uri", "https://docs.example.org/integration-guide");
metadata.put("page_number", 12);
metadata.put("section_id", "3.2");
metadata.put("section_path", "3. Tích hợp > 3.2 Xác thực");

Document document = new Document(
        "Dịch vụ cần xác thực token trước khi xử lý yêu cầu.",
        metadata
);
~~~

Các khóa trong ví dụ là quy ước metadata do ứng dụng định nghĩa. Không nên giả định mọi DocumentReader, VectorStore hoặc provider đều tự sinh đúng các khóa như `title`, `page_number` hay `section_path`. Reader có thể dùng tên khóa khác, trả về kiểu dữ liệu khác hoặc không có thông tin vị trí. Ứng dụng nên chuẩn hóa metadata sau khi đọc tài liệu để mọi nguồn dữ liệu tuân theo cùng một schema.

## Thiết kế schema metadata nhất quán

Một schema hữu ích cần trả lời được các câu hỏi: tài liệu nào, phiên bản nào, nội dung nằm ở đâu, thuộc phạm vi nào và giao diện cần thông tin gì để dẫn nguồn?

Bảng dưới đây là một schema gợi ý. Tùy loại nguồn, một số trường có thể không có giá trị.

| Khóa metadata | Kiểu giá trị gợi ý | Mục đích |
|---|---|---|
| `source_id` | Chuỗi | Định danh ổn định của tài liệu trong hệ thống |
| `title` | Chuỗi | Tên dễ đọc để hiển thị trong kết quả và citation |
| `source_uri` | Chuỗi | URI ổn định để mở tài liệu hoặc nguồn gốc |
| `document_version` | Chuỗi | Phiên bản hoặc revision của tài liệu tại thời điểm nạp |
| `page_number` | Số nguyên | Số trang vật lý, quy ước bắt đầu từ 1, khi chunk thuộc một trang |
| `page_start` | Số nguyên | Trang vật lý đầu tiên nếu chunk trải qua nhiều trang |
| `page_end` | Số nguyên | Trang vật lý cuối cùng nếu chunk trải qua nhiều trang |
| `page_label` | Chuỗi | Nhãn trang được in trong tài liệu, nếu khác số trang vật lý |
| `section_id` | Chuỗi | Mã mục như 3.2 hoặc A.1.4 |
| `section_path` | Chuỗi | Đường dẫn phân cấp tiêu đề, giúp định vị mục trong tài liệu |
| `chunk_index` | Số nguyên | Thứ tự chunk trong một tài liệu và phiên bản |
| `tenant_id` | Chuỗi | Phạm vi tenant do hệ thống xác định để lọc dữ liệu |
| `visibility` | Chuỗi | Phân loại truy cập do ứng dụng quản lý, nếu nghiệp vụ cần |

Nên thống nhất cách đặt tên, kiểu dữ liệu và ý nghĩa của từng khóa. Ví dụ, `page_number` luôn là số nguyên một-based; không để một reader trả số trang bắt đầu từ 0 trong khi reader khác trả số bắt đầu từ 1 mà không chuẩn hóa. Nếu cần phân biệt số trang vật lý trong PDF với số trang được in trên tài liệu, hãy lưu riêng `page_number` và `page_label`.

Không phải mọi vector store đều hỗ trợ đầy đủ mọi kiểu metadata hoặc biểu thức lọc. Các trường dùng để lọc nên có kiểu đơn giản, ổn định như chuỗi, số hoặc boolean theo khả năng của backend. Cần kiểm tra giới hạn độ dài, kiểu dữ liệu, tên khóa và khả năng lập chỉ mục của vector store đang sử dụng. Metadata dạng object lồng nhau hoặc cấu trúc tùy ý có thể được lưu không đồng nhất hoặc không lọc được.

## Gắn tiêu đề và URI nguồn

Tiêu đề giúp người dùng nhận ra nguồn trong danh sách kết quả. URI giúp giao diện mở tài liệu gốc hoặc trang tài liệu tương ứng. Hai trường này nên được gắn từ nguồn dữ liệu đáng tin cậy khi nạp tài liệu.

Ví dụ:

~~~java
metadata.put("title", "Chính sách vận hành hệ thống");
metadata.put("source_uri", "https://kb.example.org/policies/operations");
metadata.put("document_version", "2026-04");
~~~

Một số nguyên tắc khi quản lý nguồn:

- Dùng `source_id` ổn định để liên kết các chunk cùng tài liệu, kể cả khi tiêu đề thay đổi.
- Lưu URI chuẩn (canonical URI) thay vì URL tạm có chữ ký, token truy cập hoặc thông tin xác thực trong query string.
- Giữ phiên bản hoặc revision để có thể xác định tài liệu đã được dùng khi câu trả lời được tạo.
- Nếu tài liệu là file nội bộ, dùng mã định danh hoặc đường dẫn logic được phép hiển thị; tránh đưa đường dẫn tuyệt đối trên máy chủ vào citation.
- Chuẩn hóa URL và loại bỏ tham số theo dõi không cần thiết, nhưng không xóa tham số thực sự xác định phiên bản hoặc nội dung.
- Xác minh scheme và host được phép trước khi giao diện tạo liên kết có thể nhấp.

Không lấy `title` hoặc `source_uri` từ nội dung do người dùng cuối tự nhập rồi coi đó là nguồn đã xác minh. Với dữ liệu được crawl hoặc nhập từ bên ngoài, ứng dụng cần xác định URL gốc từ bộ nạp dữ liệu và áp dụng chính sách miền tin cậy.

## Lưu số trang và vị trí mục

Số trang và đường dẫn mục là thông tin quan trọng để người đọc kiểm tra bằng chứng. Khi trích xuất PDF, số trang vật lý thường khác số trang in ở chân trang vì tài liệu có thể có trang bìa, mục lục hoặc đánh số La Mã. Cần chọn một quy ước rõ ràng và giữ nguyên trong toàn bộ pipeline.

Ví dụ:

~~~java
metadata.put("page_number", 12);       // Trang vật lý, bắt đầu từ 1
metadata.put("page_label", "9");       // Nhãn in trên tài liệu, nếu có
metadata.put("section_id", "3.2.1");
metadata.put("section_path", "3. Tích hợp > 3.2 Xác thực > 3.2.1 Token");
~~~

Với tài liệu HTML hoặc Markdown, vị trí có thể được mô tả bằng tiêu đề và anchor thay vì số trang. Với tài liệu Word, có thể dùng tiêu đề, số thứ tự mục hoặc bookmark nếu bộ trích xuất cung cấp được. Không nên tự tạo số trang cho nguồn không có khái niệm trang.

Một chunk có thể chứa nội dung từ nhiều trang. Trong trường hợp đó, lưu một `page_number` duy nhất sẽ tạo citation sai hoặc gây hiểu nhầm. Có thể dùng `page_start` và `page_end`, hoặc chia chunk theo ranh giới trang nếu việc đó vẫn giữ đủ ngữ cảnh. Tương tự, nên ưu tiên chia theo ranh giới heading để chunk thuộc một mục rõ ràng. Nếu một chunk bắt buộc đi qua nhiều mục, hãy lưu phạm vi hoặc danh sách vị trí theo một quy ước mà backend và giao diện hỗ trợ.

## Bảo toàn metadata khi chia nhỏ tài liệu

Document thường được chia thành nhiều chunk trước khi tạo embedding và lưu vào vector store. Mỗi chunk phải giữ metadata nguồn để khi tìm kiếm trả về, ứng dụng vẫn biết nội dung đó đến từ tài liệu và vị trí nào.

Có thể dùng TextSplitter của Spring AI để chia Document. Ví dụ sau minh họa việc bổ sung chỉ số chunk sau khi chia; nó kết hợp metadata gốc với metadata do chunk cung cấp, rồi tạo Document mới để giữ lại ngữ cảnh nguồn.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = new TokenTextSplitter();
List<Document> splitDocuments = splitter.split(document);

List<Document> enrichedChunks = new ArrayList<>();

for (int i = 0; i < splitDocuments.size(); i++) {
    Document splitDocument = splitDocuments.get(i);

    Map<String, Object> chunkMetadata =
            new HashMap<>(document.getMetadata());
    chunkMetadata.putAll(splitDocument.getMetadata());
    chunkMetadata.put("chunk_index", i);

    enrichedChunks.add(new Document(
            splitDocument.getText(),
            chunkMetadata
    ));
}
~~~

Đoạn mã minh họa cách bảo toàn metadata nguồn và gắn chỉ số chunk; cách dùng constructor hoặc API của TextSplitter cần đối chiếu phiên bản Spring AI của dự án. Chỉ số `chunk_index` trong ví dụ bắt đầu từ 0 và có ý nghĩa trong phạm vi một tài liệu, một phiên bản. Nếu cần định danh ổn định qua các lần nạp, nên tạo thêm `chunk_id` dựa trên source ID, phiên bản và quy tắc phân đoạn; không dựa vào chỉ số đơn lẻ khi nội dung có thể thay đổi.

Một số splitter có thể sao chép metadata từ Document cha sang các chunk; vẫn cần kiểm tra hành vi thực tế của splitter và reader đang dùng. Nếu metadata trang hoặc mục bị mất trong quá trình chia, citation sẽ không còn chính xác. Nếu chunk được ghép từ nhiều đoạn đầu vào, metadata phải phản ánh đúng toàn bộ phạm vi nguồn thay vì tùy tiện lấy vị trí của đoạn đầu tiên.

Khi chia tài liệu, nên ưu tiên ranh giới có ý nghĩa như tiêu đề, đoạn văn, bảng hoặc trang. Một chunk quá lớn làm tăng token và có thể chứa nhiều chủ đề; chunk quá nhỏ lại thiếu ngữ cảnh và làm citation khó hiểu. Metadata giúp định vị chunk, nhưng không thể bù cho chiến lược chia nhỏ kém.

## Metadata tham gia vào truy xuất như thế nào?

Vector search so sánh embedding của câu hỏi với embedding của nội dung. Metadata có vai trò bổ sung: lọc phạm vi tài liệu, phân loại kết quả, xác định nguồn và hỗ trợ hậu xử lý. Metadata không tự động làm thay đổi embedding hoặc điểm tương đồng ngữ nghĩa.

Ví dụ, một ứng dụng đa tenant có thể chỉ truy xuất tài liệu thuộc tenant đã xác thực. Một ứng dụng quản lý tài liệu có thể giới hạn kết quả theo phiên bản hiện hành hoặc loại tài liệu. Spring AI cung cấp cơ chế filter expression cho một số VectorStore; cú pháp và các kiểu metadata được hỗ trợ phụ thuộc backend.

~~~java
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.70)
        .filterExpression("tenant_id == 'tenant-a'")
        .build();

List<Document> matches = vectorStore.similaritySearch(request);
~~~

Biểu thức trên chỉ minh họa ý tưởng lọc theo metadata; cú pháp thực tế cần được kiểm tra với VectorStore cụ thể. Giá trị `tenant-a` trong hệ thống thật phải đến từ security context đã xác thực, không được lấy trực tiếp từ tham số do người dùng tự khai báo. Nếu backend không hỗ trợ filter cần thiết, phải thiết kế cơ chế kiểm soát quyền tương đương ở tầng truy xuất hoặc kho dữ liệu trước khi nội dung được đưa vào prompt.

Metadata cũng có thể giúp hậu xử lý kết quả: ưu tiên tài liệu có phiên bản mới, loại bỏ bản nháp, gom các chunk cùng nguồn hoặc giới hạn số đoạn từ một tài liệu. Những quy tắc này cần được thiết kế rõ; không nên mặc định rằng điểm tương đồng cao nhất luôn tương ứng với tài liệu có thẩm quyền cao nhất.

## Dùng metadata để tạo dẫn nguồn

Sau khi truy xuất, ứng dụng có thể dùng metadata để tạo danh sách nguồn hiển thị cạnh câu trả lời. Một citation hữu ích thường gồm tiêu đề tài liệu, liên kết mở nguồn và vị trí trang hoặc mục.

Ví dụ cấu trúc dữ liệu đầu ra mà tầng ứng dụng có thể tạo:

~~~json
{
  "title": "Hướng dẫn tích hợp dịch vụ",
  "sourceUri": "https://docs.example.org/integration-guide",
  "documentVersion": "v3",
  "page": 12,
  "section": "3.2 Xác thực",
  "chunkId": "integration-guide-v3-0007"
}
~~~

Đây là cấu trúc minh họa cho response của ứng dụng, không phải định dạng citation bắt buộc của Spring AI. Citation phải được tạo từ metadata của những Document thực sự được truy xuất. Nếu mô hình tự sinh một URL, số trang hoặc tên tài liệu không có trong kết quả, ứng dụng không nên tin các giá trị đó.

Một cách triển khai đáng tin cậy là giữ quan hệ giữa câu trả lời và tập Document đã đưa vào prompt. Tầng ứng dụng tạo danh sách nguồn từ metadata của tập này, sau đó kiểm tra citation được mô hình tham chiếu có nằm trong tập nguồn hợp lệ không. Với câu trả lời nhiều phát biểu, có thể yêu cầu mô hình trả về định danh nguồn theo cấu trúc đã quy định, rồi kiểm tra từng định danh ở phía server.

Nếu URL mở tài liệu cần thêm anchor trang, giao diện có thể kết hợp URI chuẩn với số trang đã được xác thực. Không ghép URL từ chuỗi tùy ý do mô hình tạo. Với tài liệu nội bộ, endpoint mở nguồn vẫn phải kiểm tra quyền của người dùng tại thời điểm truy cập; việc một chunk từng được truy xuất không tự động cấp quyền xem toàn bộ tài liệu.

## Metadata và bảo vệ dữ liệu

Metadata có thể tiết lộ thông tin nhạy cảm ngay cả khi nội dung chunk đã được che. Tên tài liệu, URL nội bộ, mã khách hàng, tenant ID, đường dẫn máy chủ hoặc nhãn phân loại có thể cho biết cấu trúc và hoạt động của tổ chức.

Cần áp dụng các nguyên tắc sau:

- Chỉ lưu trường metadata thực sự cần cho truy xuất, kiểm soát quyền, vận hành hoặc dẫn nguồn.
- Không đưa API key, mật khẩu, token truy cập hay URL có chữ ký vào metadata.
- Tạo các trường tenant, owner, classification và access scope từ hệ thống xác thực hoặc nguồn quản trị đáng tin cậy.
- Không cho phép người dùng sửa metadata quyền truy cập qua API nạp tài liệu.
- Áp dụng filter quyền ở tầng truy xuất trước khi gửi Document vào prompt.
- Giới hạn metadata được ghi log; không dump toàn bộ Map khi có thể chứa dữ liệu nội bộ.
- Khi xóa hoặc cập nhật tài liệu, cập nhật cả vector và metadata liên quan để tránh kết quả cũ vẫn được truy xuất.

Metadata là dữ liệu mô tả do pipeline quản lý, không phải bằng chứng xác thực độc lập. Ví dụ, một Document có `visibility=public` không tự chứng minh tài liệu thực sự được phép công khai nếu giá trị này đến từ nguồn không đáng tin cậy.

## Kiểm tra chất lượng metadata

Chất lượng metadata nên được kiểm tra ngay khi nạp tài liệu. Có thể định nghĩa validation theo loại nguồn:

| Kiểm tra | Ví dụ điều kiện |
|---|---|
| Định danh | `source_id` không rỗng và ổn định |
| Tiêu đề | `title` có giá trị đọc được hoặc có quy tắc thay thế |
| URI | Scheme và host hợp lệ, không chứa credential hoặc token |
| Phiên bản | `document_version` được gắn nếu nguồn có revision |
| Trang | Số trang là số nguyên dương theo quy ước one-based |
| Mục | `section_path` và `section_id` nhất quán với cấu trúc đã trích xuất |
| Chunk | `chunk_index` duy nhất trong phạm vi tài liệu và phiên bản |
| Quyền | Tenant và classification đến từ nguồn đã xác thực |

Ngoài validation từng trường, nên kiểm tra tính nhất quán giữa các chunk: các chunk cùng source ID có cùng tiêu đề và phiên bản; số trang bắt đầu không lớn hơn số trang kết thúc; chunk index không bị trùng; URI nguồn không thay đổi ngoài quy tắc chuẩn hóa.

Một quy trình đánh giá RAG cũng nên đo tỷ lệ kết quả có metadata nguồn đầy đủ, tỷ lệ citation mở đúng tài liệu và vị trí, và tỷ lệ chunk không thể truy nguyên. Nếu câu trả lời đúng nhưng người dùng không thể xác minh nguồn, hệ thống vẫn chưa đáp ứng yêu cầu dẫn nguồn.

## Những lỗi thường gặp

**Chỉ lưu nội dung mà không lưu nguồn.** Kết quả truy xuất có thể hữu ích cho mô hình nhưng ứng dụng không thể chỉ ra tài liệu gốc. Hãy gắn source ID, title và URI ngay từ lúc nạp.

**Gán một số trang cho chunk trải qua nhiều trang.** Citation có thể dẫn người đọc đến sai vị trí. Hãy lưu phạm vi trang hoặc chia chunk theo ranh giới trang phù hợp.

**Dùng metadata từ nguồn không tin cậy để quyết định quyền.** Kẻ tấn công có thể sửa tenant hoặc nhãn visibility trong tài liệu nạp vào. Trường kiểm soát truy cập phải do ứng dụng xác định và bảo vệ.

**Giả định mọi vector store lọc metadata giống nhau.** Backend có thể khác về kiểu dữ liệu, cú pháp filter, khả năng lập chỉ mục và xử lý giá trị null. Cần kiểm tra adapter thực tế.

**Metadata bị mất sau khi chia chunk.** Khi đó nội dung con không còn thông tin để tạo citation. Hãy xác minh metadata được sao chép hoặc gắn lại sau mỗi bước biến đổi.

**Dùng URL tạm làm nguồn lâu dài.** Link có chữ ký có thể hết hạn hoặc chứa token. Hãy lưu URI chuẩn và tạo link truy cập theo cơ chế xác thực tại thời điểm người dùng mở.

**Đổi tài liệu nhưng giữ metadata phiên bản cũ.** Citation có thể trỏ đến phiên bản không còn khớp với nội dung đã dùng. Cần cập nhật hoặc loại bỏ vector và metadata theo cùng một quy trình phiên bản.

## Ghi nhớ

Document trong Spring AI mang nội dung văn bản cùng metadata dạng key-value. Các trường như title, source URI, page number, section path, document version và chunk index giúp ứng dụng lọc dữ liệu, bảo toàn vị trí sau khi chia nhỏ và tạo citation có thể kiểm chứng. Hãy chuẩn hóa schema ngay từ bước nạp, xác minh hành vi của reader, splitter và vector store, đồng thời coi metadata quyền truy cập là dữ liệu nhạy cảm do hệ thống kiểm soát.
