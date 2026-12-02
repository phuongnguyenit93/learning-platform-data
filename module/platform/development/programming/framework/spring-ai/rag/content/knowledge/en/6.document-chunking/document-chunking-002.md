# Token khác ký tự và ảnh hưởng của ngôn ngữ tài liệu

Khi chia tài liệu cho hệ thống Retrieval-Augmented Generation (RAG), một câu hỏi quan trọng là mỗi chunk nên chứa bao nhiêu token. Token không đồng nghĩa với ký tự, byte, từ hay âm tiết. Mô hình ngôn ngữ xử lý văn bản theo chuỗi token do tokenizer của nó tạo ra; cùng một đoạn văn có thể được biểu diễn bằng số token khác nhau tùy mô hình, tokenizer và ngôn ngữ. Vì vậy, chia tài liệu theo một số ký tự cố định không bảo đảm chunk nằm trong giới hạn đầu vào của embedding model hoặc vừa với ngữ cảnh mà chat model có thể xử lý.

Trong **SPRING_AI_RAG**, pipeline thường đọc tài liệu, chuẩn hóa nội dung, chia thành chunk, tạo embedding, lưu vào vector store và truy xuất các chunk để bổ sung vào prompt. Chất lượng chia chunk ảnh hưởng trực tiếp đến khả năng tìm đúng đoạn, lượng ngữ cảnh đưa vào mô hình, độ trễ và chi phí. Ngôn ngữ tài liệu cũng ảnh hưởng đến số token, vì tokenizer được huấn luyện trên phân bố dữ liệu và cách viết khác nhau. Bài này giải thích cách hiểu token, cách ngôn ngữ làm thay đổi độ dài token và cách chọn, đo, kiểm thử kích thước chunk cho dữ liệu đa ngôn ngữ.

## 1. Token là đơn vị của tokenizer

Tokenizer chuyển văn bản thành một dãy đơn vị mà mô hình có thể xử lý. Tùy thiết kế, một token có thể tương ứng với một ký tự, một phần của từ, một từ ngắn, dấu câu, khoảng trắng gắn với từ hoặc một chuỗi ký tự thường gặp. Tokenizer không nhất thiết cắt văn bản theo ranh giới từ mà con người nhìn thấy.

Ví dụ minh họa:

```text
Văn bản:  Retrieval-Augmented Generation giúp tìm tài liệu.

Ký tự:    Đếm các ký tự hiển thị trong chuỗi.
Từ:       Đếm các đơn vị theo quy ước ngôn ngữ.
Token:    Chia theo vocabulary và quy tắc của tokenizer cụ thể.
```

Một từ dài hoặc hiếm có thể bị tách thành nhiều token. Một cụm từ xuất hiện thường xuyên có thể được biểu diễn bằng ít token hơn. Dấu câu, số, URL, mã nguồn, emoji và chuỗi định danh cũng có thể được tách theo cách khác với dự đoán bằng mắt.

Vì vậy, không có công thức cố định như “một token bằng bốn ký tự” đúng cho mọi văn bản và mọi model. Những tỷ lệ gần đúng đôi khi hữu ích để ước lượng sơ bộ, nhưng không thể thay thế phép đếm bằng tokenizer phù hợp khi cần bảo đảm giới hạn đầu vào hoặc dự toán chi phí.

## 2. Vì sao cùng văn bản có số token khác nhau?

Tokenizer có vocabulary và thuật toán riêng. Các tokenizer khác nhau có thể chia cùng một từ thành các mảnh khác nhau. Một tokenizer có thể giữ nguyên một từ phổ biến thành một token, trong khi tokenizer khác chia nó thành nhiều phần. Việc cập nhật model hoặc chuyển provider cũng có thể làm thay đổi cách đếm.

Một số yếu tố thường làm số token thay đổi:

- **Độ phổ biến của từ và cụm từ:** chuỗi thường gặp trong dữ liệu huấn luyện có thể có biểu diễn ngắn hơn chuỗi hiếm.
- **Độ dài và cấu tạo từ:** từ ghép, từ chuyên ngành, tên riêng và từ viết tắt có thể bị chia thành nhiều mảnh.
- **Dấu câu và định dạng:** Markdown, bảng, JSON, XML, URL và mã nguồn có phân bố token khác văn xuôi thông thường.
- **Chữ số và mã định danh:** số serial, UUID, mã đơn hàng hoặc chuỗi ký tự ngẫu nhiên thường không được nén thành một token duy nhất.
- **Unicode và cách chuẩn hóa:** ký tự có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc một ký tự cơ sở kết hợp dấu; tokenizer và bước chuẩn hóa có thể xử lý hai dạng khác nhau.
- **Ngôn ngữ và hệ chữ:** ngôn ngữ có cách viết, khoảng trắng và phân bố ký tự khác nhau sẽ có đặc tính tokenization khác nhau.

Điều cần ghi nhớ là token count thuộc về cặp văn bản và tokenizer cụ thể. Khi thay chat model hoặc embedding model, hãy đo lại bằng tokenizer tương ứng thay vì tái sử dụng một hệ số quy đổi cũ.

## 3. Ngôn ngữ tài liệu ảnh hưởng đến token như thế nào?

### Tiếng Anh và các ngôn ngữ dùng khoảng trắng giữa từ

Trong tiếng Anh, khoảng trắng thường phân tách từ, nhưng tokenizer vẫn có thể chia một từ thành nhiều token. Từ ghép, biến thể ít gặp, tên kỹ thuật và từ có hậu tố có thể tạo nhiều token hơn một từ ngắn, phổ biến. Mã nguồn hoặc tài liệu API xen trong văn bản cũng làm thay đổi mật độ token.

Do đó, đếm từ bằng cách tách theo khoảng trắng chỉ là một thống kê văn bản. Nó không cho biết chính xác số token mà model sẽ nhận.

### Tiếng Việt

Tiếng Việt thường viết các âm tiết cách nhau bằng khoảng trắng, trong khi một từ có thể gồm nhiều âm tiết. Ví dụ, cụm “hệ thống quản lý dữ liệu” có năm đơn vị tách bằng khoảng trắng, nhưng cách đếm từ theo ngữ nghĩa có thể khác. Tokenizer không nhất thiết coi mỗi âm tiết có khoảng trắng là một token; một âm tiết có dấu có thể được biểu diễn thành một hoặc nhiều token tùy vocabulary.

Tiếng Việt còn sử dụng nhiều dấu thanh và dấu phụ. Cần bảo đảm pipeline đọc và chuẩn hóa Unicode nhất quán, giữ nguyên dấu tiếng Việt và không vô tình biến văn bản thành dạng lỗi mã hóa. Hai chuỗi hiển thị giống nhau có thể có biểu diễn Unicode khác nhau, chẳng hạn ký tự dựng sẵn và ký tự cơ sở kèm combining mark. Chuẩn hóa Unicode có thể giúp dữ liệu nhất quán, nhưng phải kiểm tra để không làm thay đổi nội dung hoặc định danh cần giữ nguyên.

Ví dụ, các chuỗi “tài liệu”, “tai lieu” và một chuỗi bị mất dấu không phải là cùng một văn bản đối với tokenizer. Việc bỏ dấu để giảm token có thể làm thay đổi nghĩa, gây nhầm tên riêng hoặc làm giảm chất lượng truy xuất. Không nên bỏ dấu tiếng Việt như một thủ thuật tối ưu chunk.

### Ngôn ngữ không dùng khoảng trắng để phân tách từ theo cùng cách

Tiếng Trung và tiếng Nhật có cách biểu diễn văn bản khác với tiếng Anh. Khoảng trắng có thể không xuất hiện giữa các đơn vị từ theo cách quen thuộc, và một chuỗi ký tự có thể mang nhiều thông tin ngữ nghĩa. Đếm số từ bằng khoảng trắng vì thế càng không đáng tin cậy. Tokenizer được huấn luyện cho những ngôn ngữ này có thể chia văn bản theo đơn vị ký tự, cụm ký tự hoặc mảnh từ tùy vocabulary.

Các ngôn ngữ dùng hệ chữ khác, văn bản pha trộn nhiều ngôn ngữ và nội dung có emoji cũng có thể có tỷ lệ token trên ký tự khác đáng kể. Không nên lấy kết quả đo của một tập tài liệu tiếng Anh để suy ra kích thước chunk phù hợp cho kho tài liệu tiếng Việt, Nhật hoặc Trung.

### Tài liệu đa ngôn ngữ và nội dung pha trộn

Một tài liệu kỹ thuật có thể trộn tiếng Việt, tiếng Anh, tên class Java, câu SQL, URL và bảng Markdown. Những đoạn này có phân bố token khác nhau. Nếu dùng kích thước ký tự cố định, chunk chứa nhiều mã nguồn hoặc URL có thể vượt giới hạn token dù có số ký tự tương đương một đoạn văn xuôi.

Với kho tri thức đa ngôn ngữ, nên đo token count theo từng ngôn ngữ và loại tài liệu. Ít nhất cần phân nhóm văn xuôi, mã nguồn, bảng, dữ liệu có cấu trúc và tài liệu pha trộn để hiểu phân bố thực tế.

## 4. Token ảnh hưởng đến chunk size và giới hạn model

Chunk cần thỏa nhiều giới hạn cùng lúc:

1. **Giới hạn đầu vào của embedding model:** văn bản của một chunk phải nằm trong giới hạn token mà model embedding chấp nhận.
2. **Ngân sách ngữ cảnh của chat model:** các chunk được truy xuất, system prompt, câu hỏi, hướng dẫn, lịch sử hội thoại và phần trả lời dự kiến phải vừa với context window.
3. **Chất lượng retrieval:** chunk phải đủ nội dung để biểu diễn một ý hoàn chỉnh, nhưng không quá dài khiến nhiều chủ đề không liên quan bị trộn vào nhau.
4. **Chi phí và độ trễ:** chunk lớn làm tăng token embedding và token đưa vào prompt; chunk nhỏ làm tăng số vector, metadata và số kết quả cần xếp hạng.

Giới hạn context window không phải ngân sách dành riêng cho tài liệu RAG. Ví dụ, nếu model có context window 16.000 token, không thể mặc định đưa 16.000 token tài liệu vào prompt. Cần dành chỗ cho system prompt, câu hỏi, lịch sử, hướng dẫn, metadata nguồn và câu trả lời. Ngoài ra, embedding model có giới hạn đầu vào riêng, có thể thấp hơn nhiều so với context window của chat model.

Một cách tính ngân sách đơn giản:

\[
T_{docs} = T_{context} - T_{system} - T_{history} - T_{question} - T_{instructions} - T_{answer} - T_{margin}
\]

Trong đó:

- (T_{docs}) là tổng token tối đa dành cho các chunk được truy xuất.
- (T_{context}) là giới hạn ngữ cảnh của chat model đang dùng.
- Các thành phần còn lại là ngân sách cho prompt, câu hỏi, lịch sử, câu trả lời và phần dự phòng.

Nếu truy xuất (k) chunk có kích thước gần bằng nhau, có thể ước lượng ngân sách trung bình mỗi chunk là (T_{docs}/k). Đây chỉ là ước lượng; số token thực tế cần đo trên prompt đã dựng hoàn chỉnh vì metadata, dấu phân cách và nguồn dẫn cũng tiêu thụ token.

## 5. Không nhầm token của embedding model với token của chat model

Một pipeline RAG thường dùng embedding model để mã hóa chunk và câu hỏi, sau đó dùng chat model để tạo câu trả lời. Hai model có thể dùng tokenizer khác nhau và có giới hạn đầu vào khác nhau.

Điều đó tạo ra hai phép kiểm tra riêng:

- Khi ingest, chunk phải phù hợp với tokenizer và giới hạn đầu vào của embedding model.
- Khi generation, tập chunk được chọn phải phù hợp với tokenizer và ngân sách context của chat model.

Ví dụ, một chunk có thể nằm trong giới hạn của embedding model nhưng khi ghép với system prompt, lịch sử và các chunk khác lại làm prompt vượt giới hạn chat model. Ngược lại, một đoạn văn có thể vừa với context window của chat model nhưng vượt giới hạn đầu vào embedding model khi ingest.

Vì vậy, không nên lưu một trường `token_count` duy nhất rồi coi nó chính xác cho mọi model. Nếu cần theo dõi, hãy lưu rõ model/tokenizer hoặc phiên bản dùng để tính, chẳng hạn `embedding_token_count` cùng tên model embedding. Token count của prompt generation nên được đo tại thời điểm dựng prompt bằng tokenizer của chat model tương ứng.

## 6. Chọn kích thước chunk theo dữ liệu thực tế

Không có một chunk size tối ưu cho mọi kho tài liệu. Chunk quá nhỏ có thể tách tiêu đề khỏi phần giải thích, tách điều kiện khỏi ngoại lệ hoặc làm mất tham chiếu trong bảng. Chunk quá lớn có thể chứa nhiều ý không liên quan, giảm độ chính xác của truy xuất và tiêu tốn nhiều token khi đưa vào prompt.

Hãy bắt đầu từ đặc điểm tài liệu và câu hỏi dự kiến:

| Loại nội dung | Rủi ro khi chunk quá nhỏ | Rủi ro khi chunk quá lớn |
|---|---|---|
| Chính sách, quy trình | Tách điều kiện, ngoại lệ khỏi quy tắc | Trộn nhiều điều khoản không liên quan |
| Tài liệu kỹ thuật | Mất quan hệ giữa mô tả và ví dụ | Đưa quá nhiều chủ đề vào một kết quả |
| Mã nguồn | Tách hàm khỏi chữ ký hoặc ngữ cảnh class | Trộn nhiều hàm và trách nhiệm |
| Bảng | Mất header hoặc đơn vị của cột | Gộp nhiều bảng hoặc hàng không liên quan |
| FAQ | Tách câu hỏi khỏi câu trả lời | Gộp nhiều câu hỏi khác nhau |
| Văn bản đa ngôn ngữ | Cắt giữa cụm từ hoặc câu | Dồn nhiều ngôn ngữ và chủ đề vào cùng chunk |

Nên giữ cấu trúc tài liệu trước khi áp dụng giới hạn token: chia theo heading, mục, đoạn, hàng bảng hoặc ranh giới hàm; sau đó mới gộp các đơn vị nhỏ hoặc tách đơn vị quá dài. Cách này giúp chunk có ý nghĩa hơn so với cắt văn bản tại một vị trí ký tự bất kỳ.

### Overlap có vai trò gì?

Overlap là phần nội dung được lặp lại giữa hai chunk liền kề. Nó có thể giữ ngữ cảnh khi ranh giới chunk rơi vào giữa một đoạn giải thích. Tuy nhiên, overlap quá lớn làm tăng số token được embed, dung lượng vector store và nguy cơ truy xuất nhiều chunk gần như trùng nhau.

Ví dụ, nếu một mục có 900 token và chia thành hai chunk, có thể giữ một phần cuối của chunk đầu trong chunk sau. Mức overlap cần được đánh giá trên tập câu hỏi thực tế; không nên mặc định tỷ lệ cố định cho mọi ngôn ngữ và loại tài liệu. Với tài liệu có heading hoặc ranh giới mục rõ ràng, giữ metadata heading và cấu trúc thường hữu ích hơn việc tăng overlap thật lớn.

## 7. Dùng TokenTextSplitter trong Spring AI

Spring AI cung cấp `TokenTextSplitter` như một lựa chọn để chia tài liệu theo chiến lược dựa trên token. Thành phần này có thể được đưa vào bước transform giữa reader và vector store. API và tham số cấu hình có thể thay đổi theo phiên bản Spring AI, do đó cần đối chiếu tài liệu/Javadoc của đúng phiên bản đang khai báo trong dự án.

Ví dụ sử dụng ở mức cơ bản:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;

class IngestionService {

    private final VectorStore vectorStore;

    IngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void ingest(List<Document> documents) {
        TokenTextSplitter splitter = new TokenTextSplitter();
        List<Document> chunks = splitter.apply(documents);
        vectorStore.add(chunks);
    }
}
```

Đoạn mã minh họa luồng reader → splitter → vector store. Cần kiểm tra implementation của `TokenTextSplitter` trong phiên bản Spring AI được khóa để hiểu chính xác cách ước lượng token, giới hạn chunk, xử lý dấu phân cách và metadata. Không mặc định rằng mọi phiên bản hoặc mọi splitter đều gọi đúng tokenizer của provider đang dùng. Nếu yêu cầu phải bảo đảm chặt chẽ giới hạn token theo một model cụ thể, hãy dùng tokenizer tương ứng hoặc một bộ đếm đã được xác minh, rồi kiểm tra lại chunk sau khi tạo.

Một bước ingest có kiểm soát nên ghi nhận số chunk, phân bố token count, chunk rỗng, chunk vượt giới hạn và metadata nguồn. Nếu splitter chỉ cung cấp cách ước lượng gần đúng, có thể chạy bộ đếm model-specific ở bước kiểm tra trước khi gửi dữ liệu đến embedding API.

## 8. Đo token cho dữ liệu đa ngôn ngữ

Để chọn chunk size đáng tin cậy, hãy lấy một mẫu đại diện từ kho dữ liệu thực tế. Mẫu nên bao gồm nhiều ngôn ngữ, định dạng và loại nội dung; không chỉ lấy các đoạn văn xuôi dễ đọc.

Quy trình đo đề xuất:

1. **Lấy mẫu có phân tầng:** chọn tài liệu tiếng Việt, tiếng Anh, ngôn ngữ khác, tài liệu song ngữ, mã nguồn, bảng và PDF đã trích xuất.
2. **Giữ nguyên cách xử lý văn bản dự kiến:** áp dụng cùng bước giải mã, chuẩn hóa Unicode, bỏ header/footer và xử lý OCR như pipeline thật.
3. **Đo bằng tokenizer của embedding model:** tính token count của các đơn vị tài liệu sẽ được embed.
4. **Đo bằng tokenizer của chat model:** dựng prompt mẫu gồm system prompt, câu hỏi, chunk và nguồn dẫn rồi tính tổng token.
5. **Xem phân bố thay vì chỉ xem trung bình:** theo dõi median, p90, p95 và giá trị cực đại để phát hiện nhóm văn bản có mật độ token cao.
6. **Thử nhiều cấu hình chunk:** so sánh kích thước, overlap và chiến lược giữ cấu trúc trên cùng tập tài liệu.
7. **Đánh giá chất lượng:** đo khả năng tìm đúng chunk, mức đầy đủ của ngữ cảnh, tỷ lệ câu trả lời có dẫn nguồn và số lần vượt giới hạn.

Ví dụ bảng theo dõi có thể có dạng:

| Nhóm tài liệu | Ký tự trung bình/chunk | Token embedding p50 | Token embedding p95 | Token chat p95 | Ghi chú |
|---|---:|---:|---:|---:|---|
| Tiếng Việt | Đo thực tế | Đo thực tế | Đo thực tế | Đo prompt thực tế | Chú ý dấu và cách tách âm tiết |
| Tiếng Anh | Đo thực tế | Đo thực tế | Đo thực tế | Đo prompt thực tế | Có thể trộn từ kỹ thuật và mã |
| Mã nguồn | Đo thực tế | Đo thực tế | Đo thực tế | Đo prompt thực tế | Ký hiệu và identifier |
| Bảng/JSON | Đo thực tế | Đo thực tế | Đo thực tế | Đo prompt thực tế | Key, dấu phân cách, số và giá trị |
| Song ngữ | Đo thực tế | Đo thực tế | Đo thực tế | Đo prompt thực tế | Phân bố token hỗn hợp |

Không điền số ước lượng vào bảng rồi dùng như giới hạn cố định. Giá trị cần lấy từ tokenizer và tập dữ liệu đang triển khai. Nếu không thể truy cập tokenizer của provider, hãy dùng bộ đếm được provider khuyến nghị hoặc cách ước lượng bảo thủ, sau đó xác minh bằng phản hồi API và theo dõi lỗi input-too-long.

## 9. Ví dụ: cùng giới hạn ký tự nhưng chunk có số token khác nhau

Giả sử pipeline cắt mọi tài liệu thành đoạn tối đa 1.000 ký tự. Một chunk tiếng Anh có nhiều từ phổ biến và câu ngắn có thể tạo ra số token thấp hơn một chunk cùng số ký tự chứa tên class, URL, JSON hoặc nhiều thuật ngữ hiếm. Một chunk tiếng Việt có dấu, một đoạn tiếng Nhật hoặc một đoạn mã nguồn cũng có thể có tỷ lệ token/ký tự khác nhau. Kết quả chính xác phụ thuộc tokenizer nên không thể kết luận chỉ dựa trên số ký tự.

Điều này dẫn đến hai tình huống:

- **Chunk vượt giới hạn dù không dài theo ký tự:** embedding request bị từ chối hoặc phải cắt cụt đầu vào. Nếu cắt cụt âm thầm, phần cuối có thể mất mà pipeline vẫn tưởng đã ingest đủ.
- **Chunk quá ngắn theo token dù dài theo ký tự:** chunk có thể chứa nhiều ký tự Unicode hoặc chuỗi biểu diễn dài nhưng ít nội dung ngữ nghĩa; chia tiếp theo ký tự có thể làm mất cấu trúc mà không cải thiện retrieval.

Vì vậy, giới hạn ký tự có thể được dùng như một giới hạn phụ để tránh văn bản bất thường, nhưng giới hạn token phải được đo riêng. Hãy kiểm tra cả chunk lớn nhất và phân bố toàn bộ chunk thay vì chỉ xem một ví dụ.

## 10. Tác động đến chi phí và chất lượng truy xuất

Chunk size ảnh hưởng đến chi phí ở nhiều giai đoạn:

- **Embedding:** số token được gửi để tạo vector ảnh hưởng đến chi phí hoặc quota của dịch vụ embedding. Overlap làm tăng lượng văn bản lặp cần embed.
- **Lưu trữ:** chunk nhỏ thường làm tăng số vector, ID và metadata; chunk lớn có thể giảm số bản ghi nhưng mỗi bản ghi chứa nhiều nội dung.
- **Retrieval:** chunk lớn có thể đưa nhiều thông tin không liên quan vào top-k; chunk nhỏ có thể khiến cần truy xuất nhiều kết quả để ghép đủ ngữ cảnh.
- **Generation:** tổng token của các chunk, nguồn dẫn và prompt ảnh hưởng đến chi phí chat model và độ trễ.
- **Đánh giá:** nhiều chunk trùng lặp có thể làm giảm độ đa dạng của kết quả và khiến reranker xử lý nhiều nội dung tương tự.

Không tối ưu chi phí chỉ bằng cách giảm chunk size hoặc top-k. Hãy đánh giá đồng thời recall của nguồn liên quan, độ chính xác câu trả lời, tỷ lệ dẫn nguồn, độ trễ và token tiêu thụ. Một cấu hình rẻ hơn nhưng bỏ mất điều kiện quan trọng trong tài liệu có thể làm tăng chi phí xử lý lại hoặc gây sai lệch nghiệp vụ.

## 11. Những lỗi thường gặp khi xử lý token và ngôn ngữ

- **Coi token là ký tự hoặc từ:** dẫn đến ước lượng sai giới hạn model.
- **Dùng tokenizer của chat model để kiểm tra embedding input:** hai model có thể có vocabulary và giới hạn khác nhau.
- **Dùng một hệ số ký tự/token cho mọi ngôn ngữ:** bỏ qua khác biệt ngôn ngữ, hệ chữ, định dạng và nội dung kỹ thuật.
- **Bỏ dấu tiếng Việt để giảm token:** làm thay đổi ý nghĩa, tên riêng và khả năng tìm kiếm.
- **Chuẩn hóa Unicode không nhất quán:** tạo ra nội dung hoặc khóa định danh khác nhau giữa ingest và query.
- **Chỉ đo token trung bình:** không phát hiện chunk cực dài hoặc nhóm tài liệu có mật độ token cao.
- **Không dành ngân sách cho prompt và câu trả lời:** khiến tổng context vượt giới hạn dù từng chunk hợp lệ.
- **Giả định splitter luôn dùng tokenizer của provider:** có thể dẫn tới sai khác giữa ước lượng và request thực tế.
- **Tăng overlap quá mức:** làm tăng chi phí embedding và tạo nhiều kết quả gần trùng lặp.

## 12. Quy trình thực hành cho kho tài liệu nhiều ngôn ngữ

Khi thiết kế hoặc điều chỉnh document chunking, hãy thực hiện theo trình tự:

1. Xác định embedding model và chat model thực tế, bao gồm phiên bản, tokenizer và giới hạn đầu vào.
2. Thu thập mẫu tài liệu đại diện cho từng ngôn ngữ, định dạng và loại nội dung.
3. Chuẩn hóa encoding và Unicode một cách nhất quán, giữ nguyên dấu và nội dung có ý nghĩa.
4. Chia theo cấu trúc tài liệu trước, sau đó áp dụng giới hạn token phù hợp với embedding model.
5. Đo lại token count của chunk bằng tokenizer phù hợp; kiểm tra giá trị p95 và chunk cực đại.
6. Dựng prompt mẫu để kiểm tra tổng token theo tokenizer của chat model, dành ngân sách cho lịch sử và câu trả lời.
7. Thử các cấu hình chunk size và overlap trên bộ câu hỏi chuẩn, bao gồm câu hỏi tiếng Việt và câu hỏi đa ngôn ngữ.
8. Đo retrieval, độ chính xác câu trả lời, dẫn nguồn, độ trễ và chi phí trước khi chọn cấu hình.
9. Lưu phiên bản chiến lược chunking và model embedding cùng metadata để có thể tái tạo hoặc re-index khi thay đổi.

Với dữ liệu tiếng Việt, cần kiểm tra riêng các trường hợp có dấu, từ ghép nhiều âm tiết, tên riêng, thuật ngữ tiếng Anh xen kẽ và văn bản bị OCR. Với dữ liệu đa ngôn ngữ, hãy đánh giá theo từng nhóm thay vì chỉ dùng một bộ câu hỏi đơn ngữ. Một cấu hình tốt là cấu hình giữ được đơn vị ý nghĩa, nằm trong giới hạn token của model và cho kết quả truy xuất tốt trên dữ liệu thực tế.

## 13. Tự kiểm tra

1. Vì sao số ký tự hoặc số từ không thể thay thế token count của tokenizer cụ thể?
2. Vì sao tiếng Việt có khoảng trắng giữa các âm tiết nhưng vẫn không thể đếm token bằng cách đếm từ tách theo khoảng trắng?
3. Khi ingest, cần dùng giới hạn token của embedding model hay chat model? Khi dựng prompt, cần kiểm tra giới hạn nào?
4. Vì sao không nên bỏ dấu tiếng Việt hoặc chuẩn hóa Unicode tùy tiện để giảm token?
5. Những thành phần nào ngoài chunk được truy xuất cần được tính vào ngân sách context của chat model?
6. Vì sao nên theo dõi p95 và chunk cực đại thay vì chỉ theo dõi token count trung bình?
