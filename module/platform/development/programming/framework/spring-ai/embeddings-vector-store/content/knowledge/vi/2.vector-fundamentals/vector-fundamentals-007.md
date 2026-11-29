# Embeddings đa ngôn ngữ và ảnh hưởng của tiếng Việt đến truy xuất

Một ứng dụng tìm kiếm ngữ nghĩa có thể lưu tài liệu bằng tiếng Việt nhưng nhận câu hỏi bằng tiếng Anh, hoặc ngược lại. Để tìm được nội dung liên quan trong những trường hợp này, mô hình embeddings cần biểu diễn văn bản thuộc nhiều ngôn ngữ trong một không gian vector có khả năng so sánh phù hợp. Khả năng đó thường được gọi là embeddings đa ngôn ngữ (multilingual embeddings).

Với ứng dụng Spring AI, **EmbeddingModel** là abstraction dùng để tạo vector từ văn bản, còn **VectorStore** lưu các tài liệu cùng embeddings và hỗ trợ truy xuất theo mức tương đồng. Spring AI giúp ứng dụng tích hợp mô hình và kho vector qua API chung. Chất lượng truy xuất đa ngôn ngữ vẫn phụ thuộc vào mô hình được chọn, chất lượng văn bản đầu vào, cách chia chunk, metadata và cách đánh giá trên dữ liệu thực tế.

Tiếng Việt đặt ra một số yêu cầu riêng. Dấu thanh và dấu chữ có thể làm thay đổi nghĩa; khoảng trắng thường phân tách âm tiết chứ không luôn tương ứng với ranh giới từ; văn bản kỹ thuật thường trộn tiếng Việt với tiếng Anh; người dùng cũng có thể gõ không dấu hoặc viết tắt. Nếu không tính đến các đặc điểm này, hệ thống có thể tạo embeddings không ổn định hoặc bỏ sót tài liệu liên quan.

## 1. Embeddings đa ngôn ngữ là gì?

Embedding là một vector số được mô hình tạo ra để biểu diễn nội dung của văn bản. Khi hai đoạn văn có ý nghĩa gần nhau, mô hình được huấn luyện tốt cho tác vụ đó thường đặt các vector của chúng gần nhau theo một độ đo như cosine similarity hoặc một metric mà vector store hỗ trợ.

Mô hình đơn ngữ thường được tối ưu chủ yếu cho một ngôn ngữ hoặc một nhóm dữ liệu hẹp. Mô hình đa ngôn ngữ được huấn luyện trên nhiều ngôn ngữ nhằm biểu diễn nội dung của chúng trong một không gian có thể hỗ trợ so sánh giữa các ngôn ngữ.

Ví dụ, một kho tri thức có thể chứa tài liệu tiếng Anh với nội dung “Reset your account password” và tài liệu tiếng Việt với nội dung “Hướng dẫn đặt lại mật khẩu tài khoản”. Nếu mô hình học được quan hệ ngữ nghĩa giữa hai ngôn ngữ, câu hỏi tiếng Việt “Tôi quên mật khẩu và muốn đặt lại” có thể tìm thấy tài liệu tiếng Anh dù hai bên không dùng cùng ngôn ngữ.

Khả năng tìm kiếm tài liệu bằng ngôn ngữ khác với ngôn ngữ của câu hỏi được gọi là truy xuất xuyên ngôn ngữ (cross-lingual retrieval). Đây là một khả năng quan trọng của nhiều mô hình đa ngôn ngữ, nhưng không phải mọi mô hình hỗ trợ nhiều ngôn ngữ đều có chất lượng tương đương cho mọi cặp ngôn ngữ.

### 1.1. Không gian vector chung

Để so sánh vector của câu hỏi và vector của tài liệu, hai vector cần thuộc không gian biểu diễn tương thích. Mô hình đa ngôn ngữ được thiết kế cho truy xuất xuyên ngôn ngữ cố gắng đặt những câu tương đương về nghĩa ở các ngôn ngữ khác nhau gần nhau trong không gian đó.

Ví dụ minh họa:

| Câu hỏi hoặc tài liệu | Ngôn ngữ | Ý định |
|---|---|---|
| Tôi muốn đổi mật khẩu tài khoản | Tiếng Việt | Đổi mật khẩu |
| How do I change my account password? | Tiếng Anh | Đổi mật khẩu |
| ¿Cómo cambio la contraseña de mi cuenta? | Tiếng Tây Ban Nha | Đổi mật khẩu |

Một mô hình có khả năng căn chỉnh đa ngôn ngữ tốt có thể tạo ra các vector gần nhau cho ba câu trên. Tuy nhiên, vị trí vector cụ thể và điểm tương đồng phụ thuộc vào mô hình, cách huấn luyện và metric; không thể suy ra chất lượng chỉ từ việc nhà cung cấp ghi nhãn mô hình là multilingual.

### 1.2. Hỗ trợ nhiều ngôn ngữ không đồng nghĩa chất lượng ngang nhau

Một mô hình có thể hỗ trợ hàng chục ngôn ngữ nhưng chất lượng không đồng đều. Ngôn ngữ có ít dữ liệu huấn luyện hơn, cách diễn đạt khác biệt hoặc nhiều nội dung chuyên ngành có thể cho kết quả yếu hơn các ngôn ngữ phổ biến.

Vì vậy, cần kiểm tra riêng:

- Chất lượng tìm kiếm khi câu hỏi và tài liệu cùng là tiếng Việt.
- Khả năng tìm tài liệu tiếng Anh bằng câu hỏi tiếng Việt.
- Khả năng tìm tài liệu tiếng Việt bằng câu hỏi tiếng Anh.
- Khả năng xử lý câu có cả thuật ngữ tiếng Việt và tiếng Anh.
- Mức ổn định khi người dùng gõ thiếu dấu, sai chính tả hoặc dùng từ viết tắt.

## 2. Những đặc điểm của tiếng Việt ảnh hưởng đến embeddings

### 2.1. Dấu thanh và dấu chữ mang thông tin về nghĩa

Tiếng Việt dùng dấu thanh và dấu chữ để phân biệt âm và nghĩa. Các dạng như “ma”, “má”, “mà”, “mả”, “mã”, “mạ” có cách đọc và ý nghĩa khác nhau. Từ “ban” cũng khác “bàn”, “bán” hoặc “bạn”.

Nếu loại bỏ toàn bộ dấu tiếng Việt trước khi tạo embeddings, hệ thống làm mất một phần thông tin ngôn ngữ. Nhiều từ khác nghĩa sẽ trở thành cùng một chuỗi ký tự, khiến mô hình khó phân biệt ý định của người dùng.

Do đó, nội dung chuẩn dùng để tạo embeddings nên giữ dấu tiếng Việt. Trường hợp người dùng nhập không dấu cần được xử lý như một biến thể đầu vào riêng, thay vì biến toàn bộ kho tài liệu thành văn bản không dấu.

### 2.2. Chuẩn hóa Unicode

Một ký tự tiếng Việt có dấu đôi khi được biểu diễn bằng một mã Unicode dựng sẵn, đôi khi bằng ký tự cơ sở kết hợp với dấu. Hai chuỗi có thể hiển thị giống nhau nhưng khác dãy mã nếu chúng dùng dạng chuẩn hóa Unicode khác nhau.

Ví dụ, ký tự “ế” có thể được biểu diễn theo dạng dựng sẵn hoặc theo chuỗi gồm ký tự “e” và các dấu kết hợp. Nếu pipeline không chuẩn hóa, thao tác so sánh chuỗi, loại trùng, lập chỉ mục hoặc một số bước tiền xử lý có thể cho kết quả không nhất quán.

Ứng dụng nên thống nhất dạng chuẩn hóa Unicode, thường chọn NFC, cho cả tài liệu và truy vấn trước khi thực hiện các bước xử lý văn bản. Chuẩn hóa Unicode không giống với loại bỏ dấu: NFC giữ nguyên nội dung ngôn ngữ trong khi đưa những cách mã hóa tương đương về một dạng thống nhất.

### 2.3. Khoảng trắng và ranh giới từ

Trong tiếng Việt, khoảng trắng thường phân tách âm tiết. Một từ có thể gồm nhiều âm tiết, chẳng hạn “sinh viên”, “công nghệ thông tin” hoặc “hệ quản trị cơ sở dữ liệu”. Vì vậy, đếm số từ bằng cách tách chuỗi tại mọi dấu cách không phản ánh chính xác số đơn vị từ vựng.

Điều này ảnh hưởng đến cách chia chunk và ước lượng độ dài đầu vào. Nếu cắt văn bản sau một số lượng khoảng trắng cố định, hệ thống có thể tách một cụm từ khỏi phần ngữ cảnh cần thiết hoặc tạo các đoạn có kích thước không cân đối.

Mô hình embeddings thường có bộ tokenizer riêng, có thể chia văn bản thành token theo quy tắc khác với từ hoặc âm tiết. Khi giới hạn độ dài đầu vào, cần quan tâm đến token của mô hình thay vì chỉ dựa vào số từ được đếm bằng khoảng trắng.

Với tài liệu tiếng Việt, nên chia theo cấu trúc nội dung như tiêu đề, đoạn văn, câu và phần ngữ nghĩa; sau đó kiểm tra độ dài theo tokenizer hoặc giới hạn đầu vào của mô hình. Có thể dùng bộ tách từ tiếng Việt khi bài toán cần phân tích từ vựng, nhưng không nên mặc định rằng mọi mô hình embeddings đều yêu cầu văn bản phải được tách từ trước.

### 2.4. Văn bản trộn tiếng Việt và tiếng Anh

Tài liệu kỹ thuật thường chứa thuật ngữ tiếng Anh như “embedding”, “vector store”, “chunking”, “metadata filter”, “Spring Boot” hoặc “PGvector”. Người dùng có thể hỏi bằng tiếng Việt nhưng giữ nguyên tên API, tên sản phẩm và thuật ngữ tiếng Anh.

Ví dụ:

- Tài liệu: “Configure the vector store to persist embeddings.”
- Câu hỏi: “Cấu hình vector store để lưu embeddings như thế nào?”

Một mô hình đa ngôn ngữ phù hợp có thể liên kết các cách diễn đạt này. Tuy nhiên, không nên dịch hoặc thay thế máy móc tên API, tên lớp, mã lỗi, tên sản phẩm và định danh kỹ thuật. Những chuỗi như **EmbeddingModel**, **VectorStore**, **PGvector** hoặc **similaritySearch** cần được giữ chính xác để người đọc có thể đối chiếu tài liệu và mã nguồn.

Khi cần mở rộng từ đồng nghĩa, ứng dụng có thể lưu thêm tên gọi phổ biến hoặc thuật ngữ tương đương trong metadata hay nội dung được biên tập. Việc bổ sung cần có kiểm soát để không làm sai nghĩa chuyên môn.

### 2.5. Không dấu, lỗi gõ và cách diễn đạt vùng miền

Người dùng có thể nhập “huong dan cai dat spring ai” thay cho “hướng dẫn cài đặt Spring AI”, gõ nhầm dấu, viết tắt hoặc sử dụng từ ngữ quen thuộc theo vùng miền. Nội dung được OCR từ ảnh hay trích xuất từ PDF cũng có thể chứa lỗi ký tự.

Các biến thể này làm tăng khoảng cách giữa câu hỏi và tài liệu trong không gian vector. Mức ảnh hưởng tùy thuộc vào dữ liệu huấn luyện và khả năng chịu lỗi của mô hình.

Có thể cải thiện bằng cách:

- Giữ văn bản gốc và chuẩn hóa Unicode, khoảng trắng, ký tự điều khiển theo quy tắc nhất quán.
- Dùng bước sửa lỗi hoặc viết lại truy vấn có kiểm soát khi phát hiện đầu vào thiếu dấu hay sai chính tả.
- Bổ sung từ đồng nghĩa, tên gọi khác và viết tắt có xác nhận trong dữ liệu tri thức.
- Kiểm thử bằng câu hỏi thực tế, gồm cả dạng có dấu, không dấu và cách diễn đạt khác nhau.

Không nên tự động chuyển mọi câu hỏi không dấu thành một câu có dấu duy nhất khi có nhiều cách hiểu. Nếu cần sửa hoặc viết lại truy vấn, nên giữ câu gốc để đối chiếu và đánh giá xem bước xử lý có làm thay đổi ý định hay không.

## 3. Chọn mô hình embeddings đa ngôn ngữ

Việc chọn mô hình cần dựa trên đặc điểm dữ liệu và yêu cầu truy xuất của ứng dụng. Các tiêu chí quan trọng gồm:

| Tiêu chí | Câu hỏi cần kiểm tra |
|---|---|
| Phạm vi ngôn ngữ | Mô hình hỗ trợ tiếng Việt và những ngôn ngữ thực sự xuất hiện trong dữ liệu hay không? |
| Truy xuất xuyên ngôn ngữ | Câu hỏi tiếng Việt có tìm được tài liệu tiếng Anh và chiều ngược lại không? |
| Chất lượng theo miền | Mô hình hiểu thuật ngữ của lĩnh vực tài chính, giáo dục, y tế hoặc kỹ thuật của ứng dụng đến mức nào? |
| Số chiều vector | Kích thước embeddings có được vector store và cấu hình index hỗ trợ không? |
| Giới hạn đầu vào | Độ dài tài liệu hoặc chunk có nằm trong giới hạn của mô hình không? |
| Độ trễ và thông lượng | Thời gian tạo embeddings có đáp ứng lưu lượng nạp và truy vấn không? |
| Chi phí | Chi phí tạo embeddings, gọi API và lưu trữ có phù hợp quy mô dữ liệu không? |
| Điều kiện vận hành | Dữ liệu được gửi đến dịch vụ bên ngoài hay xử lý trong hạ tầng do tổ chức quản lý? |

Không nên chỉ chọn mô hình theo số lượng ngôn ngữ được công bố. Một mô hình hỗ trợ nhiều ngôn ngữ nhưng chất lượng tiếng Việt thấp có thể làm giảm Recall@K và khiến người dùng phải thử nhiều truy vấn hơn.

### 3.1. Dùng nhất quán mô hình khi nạp và truy vấn

Vector của tài liệu và vector của câu hỏi cần được tạo trong cùng không gian biểu diễn hoặc trong những không gian mà nhà cung cấp xác nhận tương thích. Trong thực tế, ứng dụng nên dùng cùng mô hình, phiên bản và cấu hình cho cả hai luồng.

Một số mô hình có hướng dẫn riêng cho đầu vào dạng truy vấn và đầu vào dạng tài liệu. Nếu nhà cung cấp yêu cầu tiền tố hoặc tham số tác vụ khác nhau, cần tuân thủ đúng hướng dẫn đó ở cả bước nạp và bước truy xuất. Không tự ý thêm tiền tố chỉ vì thấy ví dụ của một mô hình khác.

Nếu thay mô hình, phiên bản, số chiều hoặc cách tiền xử lý, cần đánh giá lại dữ liệu cũ. Vector được tạo bởi hai mô hình khác nhau không mặc nhiên so sánh được. Khi không có bảo đảm tương thích, cần tạo lại embeddings và cập nhật index theo một kế hoạch chuyển đổi có kiểm soát.

### 3.2. Chọn mô hình đơn ngữ hay đa ngôn ngữ?

Nếu toàn bộ tài liệu và câu hỏi chỉ dùng một ngôn ngữ, mô hình được tối ưu tốt cho ngôn ngữ đó có thể là lựa chọn phù hợp. Nếu kho dữ liệu có nhiều ngôn ngữ hoặc người dùng thường tìm kiếm xuyên ngôn ngữ, mô hình đa ngôn ngữ là ứng viên đáng thử nghiệm.

Quyết định cuối cùng nên dựa trên tập dữ liệu đánh giá của ứng dụng. Có thể so sánh một mô hình đơn ngữ tiếng Việt, một mô hình đa ngôn ngữ và một chiến lược kết hợp từ khóa với vector. Cần đo chất lượng, độ trễ và tổng chi phí trong cùng điều kiện.

## 4. Thiết kế pipeline xử lý tiếng Việt

Một pipeline tốt giữ được ý nghĩa của văn bản, tạo chunk có ngữ cảnh và bảo đảm tài liệu cùng truy vấn được xử lý theo quy tắc tương thích.

~~~mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Trích xuất văn bản"]
    B --> C["Chuẩn hóa Unicode NFC và khoảng trắng"]
    C --> D["Giữ dấu, thuật ngữ và định danh"]
    D --> E["Chia chunk theo cấu trúc và giới hạn token"]
    E --> F["Tạo Document và metadata"]
    F --> G["EmbeddingModel"]
    G --> H[("VectorStore")]

    Q["Câu hỏi người dùng"] --> N["Chuẩn hóa truy vấn"]
    N --> V["EmbeddingModel"]
    V --> S["Tìm kiếm vector"]
    H --> S
    S --> R["Document được truy xuất"]
~~~

### 4.1. Trích xuất và chuẩn hóa

Sau khi trích xuất nội dung từ PDF, HTML, Word hoặc nguồn dữ liệu khác, ứng dụng nên:

1. Chuẩn hóa Unicode về một dạng thống nhất, chẳng hạn NFC.
2. Chuẩn hóa khoảng trắng và loại bỏ ký tự điều khiển không cần thiết.
3. Giữ dấu tiếng Việt, dấu câu có ý nghĩa, số liệu và ký hiệu chuyên ngành.
4. Giữ nguyên tên lớp, tên phương thức, mã lỗi, URL, mã sản phẩm và định danh.
5. Kiểm tra lỗi OCR, ký tự bị mất hoặc văn bản bị đảo thứ tự khi trích xuất.

Không nên áp dụng quy tắc xóa dấu, bỏ toàn bộ dấu câu hoặc chuyển mọi ký tự thành chữ thường mà không đánh giá. Những thao tác đó có thể làm mất khác biệt về nghĩa, định danh hoặc cú pháp trong nội dung kỹ thuật.

### 4.2. Chia chunk phù hợp với tiếng Việt

Nên ưu tiên ranh giới tiêu đề, đoạn văn và câu để giữ ngữ cảnh. Với tài liệu có bảng, đoạn mã hoặc danh sách, cần giữ mối liên hệ giữa tiêu đề và nội dung của chúng. Không nên chia một đoạn chỉ dựa trên số lượng từ được tách bằng khoảng trắng.

Kích thước chunk phải phù hợp với giới hạn token của mô hình embeddings và mục tiêu truy xuất. Chunk quá dài có thể gom nhiều chủ đề vào một vector; chunk quá ngắn có thể làm mất chủ thể, điều kiện hoặc quan hệ trong câu. Phần chồng lấn giữa các chunk có thể giúp giữ ngữ cảnh ở ranh giới, nhưng làm tăng số vector và chi phí lưu trữ.

Đối với tài liệu đa ngôn ngữ, cần cân nhắc giữ mỗi chunk tập trung vào một đoạn nội dung và ngôn ngữ chính nếu cấu trúc tài liệu cho phép. Không cần tách mọi tài liệu thành các kho riêng theo ngôn ngữ nếu mục tiêu là truy xuất xuyên ngôn ngữ; việc lưu thông tin ngôn ngữ trong metadata thường hữu ích hơn cho phân tích và lọc có chủ đích.

### 4.3. Lưu metadata về ngôn ngữ

Metadata có thể ghi nhận ngôn ngữ chính, nguồn, loại tài liệu, phiên bản, tenant và quyền truy cập. Trường ngôn ngữ giúp phân tích chất lượng theo nhóm và hỗ trợ những kịch bản cần giới hạn kết quả theo ngôn ngữ.

Ví dụ metadata:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| language | vi | Nhận biết tài liệu chủ yếu bằng tiếng Việt |
| source | support-guide-01 | Truy nguồn tài liệu |
| category | guide | Phân loại nội dung |
| tenantId | tenant-a | Giới hạn phạm vi dữ liệu theo tenant |
| version | 3 | Theo dõi phiên bản tài liệu |

Không nên lọc theo ngôn ngữ một cách mặc định nếu ứng dụng cần truy xuất xuyên ngôn ngữ. Chẳng hạn, thêm điều kiện **language == 'vi'** sẽ loại bỏ tài liệu tiếng Anh trước khi xếp hạng, dù tài liệu đó có thể là câu trả lời phù hợp nhất cho câu hỏi tiếng Việt.

Điều kiện phân quyền như tenant hoặc quyền truy cập cần được áp dụng theo chính sách bảo mật của ứng dụng. Không được bỏ filter phân quyền chỉ để tăng khả năng tìm kiếm đa ngôn ngữ.

## 5. Tích hợp EmbeddingModel và VectorStore trong Spring AI

Spring AI cung cấp abstraction **EmbeddingModel** để tạo embeddings và **VectorStore** để thêm, tìm kiếm, xóa các **Document**. Với adapter vector store được cấu hình theo cách thông dụng, thao tác thêm tài liệu sẽ phối hợp với mô hình embeddings để tạo vector; thao tác tìm kiếm sẽ embedding câu truy vấn rồi gửi yêu cầu truy xuất đến kho vector.

Ví dụ sau minh họa một kho tri thức chứa cả tài liệu tiếng Việt và tiếng Anh. Câu hỏi được đặt bằng tiếng Việt. Ứng dụng không thêm filter ngôn ngữ, để mô hình và vector store có cơ hội tìm tài liệu phù hợp ở cả hai ngôn ngữ.

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class MultilingualKnowledgeService {

    private final VectorStore vectorStore;

    public MultilingualKnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexKnowledge() {
        List<Document> documents = List.of(
                new Document(
                        "Hướng dẫn đặt lại mật khẩu tài khoản khi người dùng quên mật khẩu.",
                        Map.of(
                                "language", "vi",
                                "category", "account-help",
                                "source", "account-guide-vi"
                        )
                ),
                new Document(
                        "To reset an account password, open the sign-in page and select Forgot password.",
                        Map.of(
                                "language", "en",
                                "category", "account-help",
                                "source", "account-guide-en"
                        )
                )
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Khi gọi phương thức search với câu hỏi “Tôi quên mật khẩu, làm thế nào để đặt lại?”, adapter tạo embedding cho câu hỏi và tìm các vector gần nhất. Nếu mô hình hỗ trợ căn chỉnh tiếng Việt và tiếng Anh đủ tốt, tài liệu tiếng Anh có thể xuất hiện trong kết quả cùng tài liệu tiếng Việt.

Ví dụ chỉ minh họa cách dùng abstraction. Khả năng truy xuất xuyên ngôn ngữ không đến từ việc gọi **VectorStore** đơn thuần; nó phụ thuộc vào mô hình embeddings được cấu hình, dữ liệu được nạp và chất lượng không gian vector. Cần xác nhận adapter, model và phiên bản Spring AI đang dùng hỗ trợ các cấu hình tương ứng.

Trong ứng dụng nhiều tenant, có thể bổ sung filter theo tenant hoặc quyền truy cập do máy chủ xác định. Filter ngôn ngữ chỉ nên thêm khi sản phẩm thực sự cần giới hạn ngôn ngữ, chẳng hạn giao diện có tùy chọn “chỉ tìm tài liệu tiếng Việt”.

## 6. Chiến lược xử lý truy vấn không dấu và truy vấn hỗn hợp

Một hệ thống có thể gặp các dạng câu hỏi như:

- Có dấu: “Cách cấu hình kho vector trong Spring AI?”
- Không dấu: “Cach cau hinh kho vector trong Spring AI?”
- Trộn ngôn ngữ: “Làm sao configure metadata filter cho VectorStore?”
- Viết tắt: “Cách cấu hình PGVector?”
- Sai chính tả: “Cách cấu hinh vector store?”

Không có một bước tiền xử lý duy nhất phù hợp với mọi trường hợp. Có thể triển khai theo các lớp:

1. **Chuẩn hóa an toàn:** chuẩn hóa Unicode, khoảng trắng và ký tự không cần thiết nhưng giữ dấu, tên riêng và định danh.
2. **Nhận diện biến thể:** phát hiện đầu vào không dấu, lỗi gõ hoặc câu trộn ngôn ngữ khi có cơ sở.
3. **Viết lại truy vấn có kiểm soát:** tạo một hoặc một số biến thể để tăng khả năng tìm kiếm, giữ lại câu gốc và tránh thay đổi thuật ngữ kỹ thuật.
4. **Kết hợp nhiều tín hiệu:** khi cần, kết hợp tìm kiếm vector với tìm kiếm từ khóa để xử lý tên API, mã lỗi, mã sản phẩm hoặc cụm từ chính xác.
5. **Đánh giá và xếp hạng:** so sánh kết quả giữa truy vấn gốc và truy vấn đã xử lý, sau đó chọn kết quả theo tiêu chí được kiểm chứng.

Ví dụ, tìm kiếm vector có thể hiểu quan hệ giữa “đặt lại mật khẩu” và “reset password”, trong khi tìm kiếm từ khóa có thể chính xác hơn với tên phương thức **similaritySearch**. Kết hợp hai cách tìm kiếm có thể hữu ích cho kho tri thức kỹ thuật.

## 7. Đánh giá chất lượng truy xuất đa ngôn ngữ

Không nên đánh giá mô hình chỉ bằng một vài câu hỏi dễ. Cần xây dựng tập truy vấn đại diện cho người dùng, ngôn ngữ tài liệu và lĩnh vực của ứng dụng.

### 7.1. Xây dựng tập đánh giá

Mỗi mẫu nên có câu hỏi, ngôn ngữ câu hỏi, tài liệu liên quan đã biết và mức độ liên quan nếu cần xếp hạng nhiều kết quả. Tập dữ liệu nên bao gồm:

- Câu hỏi tiếng Việt tìm tài liệu tiếng Việt.
- Câu hỏi tiếng Việt tìm tài liệu tiếng Anh.
- Câu hỏi tiếng Anh tìm tài liệu tiếng Việt.
- Câu hỏi có dấu và không dấu.
- Cách diễn đạt đồng nghĩa, viết tắt và thuật ngữ chuyên ngành.
- Câu hỏi có tên API, tên sản phẩm, mã lỗi hoặc định danh chính xác.
- Câu hỏi trộn tiếng Việt và tiếng Anh.
- Trường hợp không có tài liệu phù hợp để kiểm tra hành vi trả về kết quả.

Nên chia tập dữ liệu thành phần phát triển và phần kiểm thử. Không dùng cùng một câu hỏi để vừa điều chỉnh cấu hình vừa kết luận chất lượng cuối cùng.

### 7.2. Chỉ số cần theo dõi

| Chỉ số | Ý nghĩa | Câu hỏi đánh giá |
|---|---|---|
| Recall@K | Tỷ lệ tài liệu liên quan xuất hiện trong K kết quả đầu | Có tìm thấy tài liệu cần thiết không? |
| Precision@K | Tỷ lệ kết quả trong K mục đầu thực sự liên quan | Các kết quả trả về có hữu ích không? |
| MRR | Đánh giá vị trí của kết quả liên quan đầu tiên | Tài liệu tốt nhất xuất hiện sớm đến đâu? |
| nDCG@K | Đánh giá chất lượng xếp hạng khi có nhiều mức độ liên quan | Các kết quả quan trọng có được ưu tiên không? |
| Latency | Thời gian xử lý truy vấn | Hệ thống phản hồi có đủ nhanh không? |
| Cost per query | Chi phí tạo embedding và truy xuất liên quan | Chất lượng đạt được có tương xứng chi phí không? |

Nên phân tích các chỉ số theo cặp ngôn ngữ câu hỏi và tài liệu, ví dụ **vi → vi**, **vi → en**, **en → vi**, thay vì chỉ xem một điểm tổng hợp. Cách phân tích này giúp phát hiện mô hình hoạt động tốt với tiếng Việt đơn ngữ nhưng yếu khi truy xuất xuyên ngôn ngữ.

### 7.3. So sánh mô hình và cấu hình

Khi so sánh hai mô hình, cần dùng cùng tập tài liệu, quy tắc chunking, tập truy vấn và cách tính chỉ số. Nếu mô hình có kích thước vector hoặc metric khác nhau, cần cấu hình index tương ứng và ghi nhận điều kiện thử nghiệm.

Có thể thử nghiệm các biến thể:

- Mô hình đa ngôn ngữ với văn bản gốc đã chuẩn hóa NFC.
- Mô hình đa ngôn ngữ với bước viết lại truy vấn không dấu.
- Tìm kiếm vector kết hợp tìm kiếm từ khóa.
- Các kích thước chunk và mức overlap khác nhau.
- Các giá trị topK và ngưỡng tương đồng khác nhau.

Ngưỡng tương đồng không nên được sao chép từ một mô hình hoặc vector store khác. Điểm số có thể có phân bố khác nhau theo model, metric và adapter. Cần chọn ngưỡng bằng dữ liệu đánh giá, đồng thời kiểm tra trường hợp không có tài liệu đủ liên quan.

## 8. Những lỗi thường gặp khi truy xuất tiếng Việt

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Câu hỏi có dấu tìm được kết quả kém | Mô hình không phù hợp tiếng Việt hoặc dữ liệu bị tiền xử lý sai | Kiểm tra model, dữ liệu gốc và quy tắc chuẩn hóa |
| Câu hỏi không dấu không tìm thấy tài liệu | Mô hình nhạy với dấu hoặc thiếu bước xử lý biến thể | Bổ sung tập đánh giá không dấu và thử viết lại truy vấn có kiểm soát |
| Câu hỏi tiếng Việt không tìm thấy tài liệu tiếng Anh | Mô hình căn chỉnh xuyên ngôn ngữ yếu hoặc filter loại tài liệu khác ngôn ngữ | Kiểm tra model, metadata filter và nhóm đánh giá vi → en |
| Thuật ngữ kỹ thuật bị tìm sai | Tên API hoặc định danh bị dịch, sửa hoặc chuẩn hóa quá mức | Giữ nguyên token kỹ thuật; cân nhắc kết hợp tìm kiếm từ khóa |
| Kết quả không ổn định giữa tài liệu và truy vấn | Khác quy tắc Unicode, model, phiên bản hoặc tiền xử lý | Thống nhất pipeline và ghi nhận phiên bản embeddings |
| Kết quả chứa nhiều đoạn không liên quan | Chunk quá dài, dữ liệu nhiễu hoặc threshold/topK chưa phù hợp | Điều chỉnh chunking và đánh giá lại cấu hình truy xuất |
| Chi phí tăng nhanh | Chunk quá nhỏ, overlap lớn hoặc truy vấn tạo quá nhiều biến thể | Đo số vector, token và số lần gọi model; tối ưu theo dữ liệu đánh giá |

Khi điều tra, cần xác định lỗi phát sinh ở khâu trích xuất, chuẩn hóa, chia chunk, tạo embeddings, lưu vector, lọc metadata hay xếp hạng. Kiểm tra riêng từng cặp ngôn ngữ giúp tránh kết luận sai từ điểm số tổng hợp.

## 9. Nguyên tắc triển khai cho ứng dụng tiếng Việt

Khi xây dựng tìm kiếm ngữ nghĩa cho người dùng tiếng Việt, nên áp dụng các nguyên tắc sau:

- Giữ dấu tiếng Việt trong nội dung chuẩn và chuẩn hóa Unicode nhất quán.
- Không xem khoảng trắng là ranh giới từ tuyệt đối khi chia chunk hoặc tính độ dài.
- Giữ nguyên tên API, mã lỗi, tên sản phẩm và thuật ngữ kỹ thuật.
- Chọn mô hình dựa trên đánh giá thực tế cho tiếng Việt và các cặp ngôn ngữ cần hỗ trợ.
- Dùng cùng mô hình, phiên bản và quy tắc xử lý tương thích cho tài liệu và truy vấn.
- Ghi nhận ngôn ngữ tài liệu trong metadata để phân tích, nhưng không lọc ngôn ngữ nếu cần truy xuất xuyên ngôn ngữ.
- Tạo bộ đánh giá gồm truy vấn có dấu, không dấu, trộn ngôn ngữ và cách diễn đạt thực tế.
- Theo dõi Recall@K, chất lượng xếp hạng, độ trễ và chi phí theo từng nhóm ngôn ngữ.
- Bảo đảm filter phân quyền được áp dụng độc lập với lựa chọn ngôn ngữ.

## 10. Kết luận

Embeddings đa ngôn ngữ cho phép ứng dụng tìm kiếm tài liệu có ý nghĩa tương đương dù câu hỏi và tài liệu được viết bằng những ngôn ngữ khác nhau. Khả năng này phụ thuộc vào việc mô hình có tạo được không gian vector tương thích giữa các ngôn ngữ hay không; nhãn hỗ trợ đa ngôn ngữ tự nó không bảo đảm chất lượng truy xuất cho tiếng Việt.

Tiếng Việt cần được xử lý cẩn thận ở dấu thanh, chuẩn hóa Unicode, ranh giới từ, văn bản trộn ngôn ngữ, lỗi gõ và cách viết không dấu. Ứng dụng nên giữ nguyên thông tin ngôn ngữ, chia chunk theo cấu trúc, lưu metadata phù hợp và đánh giá bằng những cặp truy vấn/tài liệu thực tế.

Trong Spring AI, **EmbeddingModel** chịu trách nhiệm tạo vector và **VectorStore** cung cấp thao tác lưu trữ, tìm kiếm. Khi mô hình, pipeline văn bản và cấu hình truy xuất được kiểm chứng cùng nhau, ứng dụng có thể xây dựng tìm kiếm ngữ nghĩa tiếng Việt và truy xuất xuyên ngôn ngữ với chất lượng, độ trễ và chi phí có thể đo lường.
