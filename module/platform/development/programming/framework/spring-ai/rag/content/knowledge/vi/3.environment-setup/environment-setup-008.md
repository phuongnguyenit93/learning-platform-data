# Kiểm tra kết nối từng thành phần trước khi ghép pipeline

Một ứng dụng Retrieval-Augmented Generation (RAG) thường phụ thuộc vào nhiều dịch vụ: mô hình chat, mô hình embedding, vector store, cơ sở dữ liệu, kho tài liệu và đôi khi cả dịch vụ lưu trữ tệp. Khi ghép tất cả thành một pipeline rồi mới chạy thử, một lỗi xác thực hoặc cấu hình ở bất kỳ thành phần nào cũng có thể làm toàn bộ yêu cầu thất bại. Việc kiểm tra từng thành phần độc lập giúp xác định chính xác điểm lỗi, xác nhận hợp đồng dữ liệu và giảm thời gian xử lý sự cố.

Trong **SPRING_AI_RAG**, Spring AI cung cấp các abstraction như `ChatClient`, `EmbeddingModel`, `DocumentReader`, `VectorStore` để kết nối những thành phần này. Các abstraction giúp mã ứng dụng nhất quán hơn, nhưng không tự bảo đảm thông tin xác thực, mạng, schema, kích thước vector hay khả năng lọc của backend đã đúng. Ta cần kiểm tra lần lượt từ cấu hình và kết nối đơn lẻ đến một lượt truy xuất có dẫn nguồn, rồi mới ghép pipeline hoàn chỉnh.

## 1. Mục tiêu và thứ tự kiểm tra

Một lần kiểm tra môi trường nên trả lời được các câu hỏi sau:

- Ứng dụng đọc được cấu hình cần thiết và không làm lộ thông tin bí mật không?
- Ứng dụng gọi được mô hình chat và nhận phản hồi hợp lệ không?
- Mô hình embedding tạo được vector có kích thước và giá trị hợp lệ không?
- Vector store có thể ghi, tìm và đọc lại dữ liệu bằng đúng backend đã chọn không?
- Tài liệu nguồn được đọc và chia chunk đúng như mong đợi không?
- Khi kết hợp các thành phần, câu hỏi có truy xuất đúng chunk và câu trả lời có bám nguồn không?

Thứ tự kiểm tra đề xuất:

```mermaid
flowchart TD
    A[Kiểm tra cấu hình và mạng] --> B[Kiểm tra Chat Model]
    B --> C[Kiểm tra Embedding Model]
    C --> D[Kiểm tra Vector Store và schema]
    D --> E[Kiểm tra đọc tài liệu và chia chunk]
    E --> F[Kiểm tra truy xuất có metadata]
    F --> G[Kiểm tra câu trả lời có dẫn nguồn]
    G --> H[Đủ điều kiện ghép pipeline]
```

Các bước nên chạy riêng để khi một bước thất bại, ta biết thành phần nào cần điều tra. Sau đó mới chạy kiểm tra tích hợp. Với những dịch vụ có chi phí theo lượt gọi, dùng một câu hỏi ngắn và một tài liệu kiểm thử nhỏ, tránh gửi cả kho tài liệu hoặc prompt dài trong giai đoạn xác minh.

## 2. Kiểm tra cấu hình trước khi gọi dịch vụ

Trước tiên, xác nhận ứng dụng đang dùng đúng profile và nhận đủ cấu hình. Với mỗi môi trường, cần xác định rõ:

| Nhóm cấu hình | Giá trị cần xác nhận | Lỗi thường gặp |
|---|---|---|
| Nhà cung cấp mô hình | Provider, endpoint, tên chat model và embedding model | Dùng nhầm model hoặc endpoint của môi trường khác |
| Xác thực | API key, token hoặc thông tin xác thực workload | Biến môi trường không được nạp, key hết hạn hoặc thiếu quyền |
| Mạng | DNS, proxy, TLS, firewall và outbound access | Không phân giải được host, timeout hoặc lỗi chứng chỉ |
| Vector store | Host, port, database, schema, collection/table và thông tin đăng nhập | Sai database, thiếu extension, sai schema hoặc quyền ghi |
| Embedding | Model, kích thước vector, cách chuẩn hóa và phiên bản | Vector dimension không khớp cấu hình lưu trữ |
| Tài liệu | Đường dẫn, bucket, quyền đọc và loại định dạng | Không tìm thấy tệp, thiếu quyền hoặc parser không hỗ trợ |
| Giới hạn dịch vụ | Timeout, quota, rate limit và giới hạn kích thước | HTTP 429, request quá lớn hoặc tác vụ kéo dài |

Có thể dùng biến môi trường để cấp cấu hình cho Spring Boot. Tên thuộc tính cụ thể phụ thuộc provider và vector store được chọn; ví dụ dưới đây chỉ minh họa cách tổ chức tên biến, không phải bộ cấu hình dùng chung cho mọi adapter:

```text
SPRING_PROFILES_ACTIVE=local
OPENAI_API_KEY=<read-from-secret-store>
CHAT_MODEL=<configured-chat-model>
EMBEDDING_MODEL=<configured-embedding-model>
VECTOR_DB_URL=<private-database-endpoint>
VECTOR_DB_USERNAME=<application-user>
VECTOR_DB_PASSWORD=<read-from-secret-store>
```

Không ghi API key, mật khẩu hoặc token thật vào Git, log, ảnh chụp màn hình hay thông báo lỗi. Trong môi trường triển khai, ưu tiên secret manager hoặc cơ chế cấp credential của nền tảng. Tài khoản ứng dụng chỉ nên có quyền cần thiết cho thao tác của ứng dụng; tài khoản dùng để khởi tạo schema có thể cần quyền riêng và không nên được dùng thường trực cho runtime.

Kiểm tra cấu hình đã được bind mà không in giá trị bí mật. Có thể log tên profile, tên provider, tên model, host đã được làm sạch và trạng thái biến bắt buộc có/không. Nếu một biến nhạy cảm bị thiếu, dừng khởi động với thông báo nêu tên biến hoặc nhóm cấu hình, không in giá trị hiện tại.

## 3. Kiểm tra Chat Model độc lập

Chat Model xử lý việc tạo câu trả lời. Trước khi đưa RAG vào, hãy gọi mô hình bằng một prompt ngắn, không chứa dữ liệu thật và có đầu ra dễ xác định. Mục tiêu là xác nhận DNS, TLS, xác thực, quyền truy cập model, quota và khả năng nhận phản hồi.

Ví dụ với `ChatClient` được cấu hình từ provider tương ứng:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Component;

@Component
class ChatModelSmokeCheck {

    private final ChatClient chatClient;

    ChatModelSmokeCheck(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    String check() {
        String answer = chatClient.prompt()
            .user("Reply with the single word OK.")
            .call()
            .content();

        if (answer == null || answer.isBlank()) {
            throw new IllegalStateException("Chat model returned an empty response");
        }
        return answer;
    }
}
```

Kết quả không nhất thiết phải đúng tuyệt đối từ `OK` vì một số model có thể thêm dấu câu hoặc định dạng. Trong smoke test, chỉ cần xác nhận có phản hồi không rỗng và request hoàn tất thành công. Nếu cần kiểm tra nội dung chính xác, dùng một bài kiểm thử đánh giá riêng.

Khi kiểm tra thất bại, phân loại theo tín hiệu nhận được:

- Lỗi DNS, connection refused hoặc TLS: kiểm tra endpoint, proxy, firewall và chứng chỉ.
- HTTP 401 hoặc 403: kiểm tra credential, quyền và provider account.
- HTTP 404 hoặc model not found: kiểm tra tên model và endpoint tương ứng.
- HTTP 429: kiểm tra quota, rate limit và chính sách retry.
- Timeout hoặc lỗi 5xx: kiểm tra trạng thái nhà cung cấp, timeout, retry có giới hạn và circuit breaker.

Không dùng một prompt lớn để “thử cho chắc”. Một request nhỏ đủ xác nhận đường kết nối cơ bản; kiểm tra chất lượng câu trả lời và năng lực model là hoạt động đánh giá riêng.

## 4. Kiểm tra Embedding Model độc lập

Embedding Model biến văn bản thành vector số. Vector này được dùng để so sánh mức tương đồng giữa câu hỏi và các chunk tài liệu. Nếu model không hoạt động, trả vector rỗng hoặc thay đổi kích thước so với cấu hình của vector store, truy xuất sẽ không thể hoạt động đúng.

Hãy kiểm tra ít nhất ba điều:

1. Gọi được embedding provider với một chuỗi kiểm thử ngắn.
2. Kết quả có số chiều lớn hơn 0 và mọi phần tử đều là số hữu hạn, không phải `NaN` hoặc vô cực.
3. Kích thước vector phù hợp với cấu hình index hoặc collection đang sử dụng.

Ví dụ minh họa với API `EmbeddingModel`:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Component;

@Component
class EmbeddingSmokeCheck {

    private final EmbeddingModel embeddingModel;

    EmbeddingSmokeCheck(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    int check() {
        float[] vector = embeddingModel.embed("RAG embedding connectivity probe");

        if (vector == null || vector.length == 0) {
            throw new IllegalStateException("Embedding model returned an empty vector");
        }

        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalStateException("Embedding contains a non-finite value");
            }
        }

        return vector.length;
    }
}
```

Kiểu trả về và một số phương thức có thể khác giữa các phiên bản Spring AI; hãy đối chiếu API của phiên bản đang dùng khi đưa ví dụ vào mã dự án. Điều quan trọng là kiểm tra được vector thực tế, số chiều và tính hợp lệ của từng phần tử.

Không mặc định hai model embedding có cùng số chiều hoặc cùng không gian vector chỉ vì chúng cùng nhận văn bản. Nếu đổi embedding model, phiên bản model hoặc cấu hình vector, cần đánh giá khả năng tương thích. Ngay cả khi hai model có cùng số chiều, vector sinh bởi hai model khác nhau thường không thể trộn chung một index mà vẫn giữ ý nghĩa tìm kiếm. Nên dùng index/collection riêng và nạp lại dữ liệu khi thay đổi không gian embedding.

## 5. Kiểm tra Vector Store và backend

Kết nối TCP thành công hoặc database báo `UP` chưa đủ chứng minh vector store sẵn sàng. Cần xác nhận backend có schema, bảng hoặc collection đúng; có thể ghi vector; có thể thực hiện tìm kiếm; và kiểu dữ liệu metadata cùng kích thước vector phù hợp.

Kiểm tra theo các lớp:

- **Kết nối:** host, port, database, TLS, xác thực và quyền truy cập.
- **Schema:** bảng/collection, vector column, số chiều, metadata field và index đã được tạo đúng.
- **Ghi dữ liệu:** adapter có thể ghi một tài liệu kiểm thử với vector tương ứng.
- **Đọc và tìm kiếm:** truy vấn tương đồng trả về tài liệu vừa ghi hoặc tài liệu kiểm thử đã biết.
- **Filter:** các điều kiện metadata quan trọng hoạt động với đúng kiểu dữ liệu.
- **Dọn dữ liệu kiểm thử:** dùng namespace, collection hoặc ID có thể nhận diện; chỉ xóa đúng dữ liệu do bài kiểm tra tạo ra.

Ví dụ kiểm tra write/read qua abstraction `VectorStore` của Spring AI:

```java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class VectorStoreSmokeCheck {

    private final VectorStore vectorStore;

    VectorStoreSmokeCheck(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    String check() {
        String probeId = "environment-probe-" + UUID.randomUUID();
        Document probe = Document.builder()
            .id(probeId)
            .text("Unique connectivity probe for the Spring AI RAG vector store")
            .metadata(Map.of(
                "probe", true,
                "environment", "smoke-test"
            ))
            .build();

        vectorStore.add(List.of(probe));

        SearchRequest request = SearchRequest.builder()
            .query("Unique connectivity probe for the Spring AI RAG vector store")
            .topK(5)
            .build();

        List<Document> results = vectorStore.similaritySearch(request);
        boolean found = results.stream()
            .anyMatch(document -> probeId.equals(document.getId()));

        if (!found) {
            throw new IllegalStateException("Vector store write/read probe was not found");
        }

        return probeId;
    }
}
```

Đây là mẫu kiểm tra theo abstraction; adapter và phiên bản cụ thể có thể yêu cầu cấu hình bổ sung hoặc cung cấp cơ chế kiểm tra backend riêng. `VectorStore.add` thường thực hiện cả bước embedding và ghi vector, vì vậy smoke test này xác nhận đường tích hợp embedding-to-store. Bước kiểm tra embedding độc lập ở phần trước giúp phân biệt lỗi từ provider với lỗi ghi vector.

Trong môi trường dùng chung, hãy chạy probe trên collection hoặc namespace kiểm thử riêng. Nếu không thể tách collection, dùng ID có prefix rõ ràng và chính sách dọn dẹp có giới hạn. Không ghi dữ liệu thử vào collection production mà không có quy trình quản lý vòng đời; không chạy thao tác xóa theo prefix rộng có thể ảnh hưởng dữ liệu thật.

### Xác nhận số chiều và cấu hình index

Khi vector store yêu cầu khai báo số chiều, giá trị đó phải khớp với vector do embedding model đang cấu hình tạo ra. Ví dụ, model trả về vector có 1.536 phần tử nhưng collection được tạo với 768 chiều thì thao tác ghi có thể thất bại. Một số backend báo lỗi ngay khi insert; một số cấu hình hoặc adapter có thể chỉ bộc lộ vấn đề khi truy vấn.

Hãy ghi nhận model embedding, số chiều thực tế, tên collection và cấu hình index trong thông tin triển khai. Nếu đổi model, hãy xác định trước chiến lược tạo collection mới, nạp lại tài liệu và chuyển luồng truy vấn sang index mới. Không trộn vector từ các model khác nhau chỉ vì backend chấp nhận cùng kiểu dữ liệu.

## 6. Kiểm tra Document Reader và Text Splitter

Trước khi kết nối tài liệu với vector store, xác minh riêng đường đọc và chia nhỏ tài liệu. Một kết nối lưu trữ tệp thành công không có nghĩa nội dung đã được parser đọc đầy đủ. PDF scan có thể cần OCR; tài liệu có bảng, header/footer hoặc mã nguồn có thể cần chiến lược trích xuất khác.

Với một tập tài liệu kiểm thử nhỏ, xác nhận:

- Reader mở được đúng file hoặc object và trả về số tài liệu mong đợi.
- Nội dung trích xuất không rỗng, giữ được tiếng Việt, dấu câu và các ký tự quan trọng.
- Các phần quan trọng như tiêu đề, mục, bảng hoặc đoạn mã không bị mất theo cách làm thay đổi ý nghĩa.
- Splitter tạo chunk có kích thước hợp lý, không sinh chunk rỗng và không cắt mất ngữ cảnh thiết yếu.
- Metadata nguồn như `source_id`, `page_number`, `section` và `tenant_id` được giữ lại trên các chunk cần thiết.
- Một tài liệu trùng lặp hoặc được nạp lại có chiến lược định danh và cập nhật rõ ràng.

Ví dụ, với một tài liệu chính sách ngắn có ba mục, ta nên xác nhận nội dung trích xuất chứa đủ ba tiêu đề và chunk có thể truy ngược đến file nguồn. Không nên chỉ kiểm tra số lượng chunk: một parser có thể tạo nhiều chunk nhưng bỏ mất bảng chứa điều kiện quan trọng.

Khi có lỗi, phân biệt lỗi quyền đọc file, lỗi parser, lỗi mã hóa, lỗi OCR và lỗi cấu hình splitter. Nếu reader trả kết quả sai, chưa nên tiếp tục embedding vì vector được tạo từ nội dung sai sẽ làm chất lượng truy xuất giảm và khó tìm nguyên nhân về sau.

## 7. Kiểm tra tích hợp Retrieval trước khi gọi LLM

Sau khi từng thành phần đã qua smoke test, hãy chạy một kiểm tra retrieval nhỏ. Nạp một tài liệu kiểm thử có nội dung duy nhất, chia chunk, gắn metadata, ghi vào vector store rồi đặt câu hỏi có đáp án xuất hiện trong tài liệu.

Kiểm tra các điều kiện:

1. Câu hỏi tạo được embedding và truy vấn vector store thành công.
2. Kết quả chứa đúng `source_id` hoặc chunk ID mong đợi.
3. Bộ lọc metadata giới hạn đúng tenant, phiên bản, trạng thái hoặc loại tài liệu.
4. Điểm liên quan và thứ tự kết quả có thể được ghi nhận để phân tích.
5. Không có tài liệu ngoài phạm vi quyền truy cập xuất hiện trong kết quả.

Ở bước này, chưa cần gọi Chat Model. Tách retrieval khỏi generation giúp biết lỗi nằm ở việc tìm tài liệu hay ở cách mô hình tổng hợp. Nếu câu hỏi không truy xuất được chunk đúng, hãy kiểm tra nội dung đã nạp, embedding model, chunking, metadata và filter trước khi điều chỉnh prompt.

Một bộ câu hỏi kiểm thử nên có cả:

- Câu hỏi dùng từ giống tài liệu để kiểm tra đường truy xuất cơ bản.
- Câu hỏi diễn đạt khác từ tài liệu để kiểm tra tìm kiếm ngữ nghĩa.
- Câu hỏi có điều kiện metadata để kiểm tra filter.
- Câu hỏi không có đáp án trong kho để kiểm tra hành vi không tìm thấy nguồn.
- Câu hỏi từ tenant khác để xác nhận cách ly dữ liệu.

## 8. Kiểm tra Generation và dẫn nguồn

Khi retrieval trả về đúng chunk, mới đưa các chunk đó vào prompt của Chat Model. Dùng một câu hỏi có đáp án rõ ràng và yêu cầu mô hình trả lời dựa trên ngữ cảnh được cung cấp. Kết quả cần được đánh giá ở hai khía cạnh: nội dung có đúng với nguồn không và nguồn được dẫn có thực sự hỗ trợ câu trả lời không.

Ví dụ kiểm tra thủ công:

| Thành phần | Kết quả cần xác nhận |
|---|---|
| Context | Chỉ chứa các chunk đã được truy xuất và được phép sử dụng |
| Câu trả lời | Nêu đúng điều kiện hoặc thông tin trong tài liệu |
| Dẫn nguồn | Có `source_id`, tiêu đề hoặc vị trí đủ để mở lại tài liệu |
| Thiếu bằng chứng | Mô hình nói rõ chưa tìm thấy thông tin thay vì tự bịa |
| Dữ liệu ngoài phạm vi | Không xuất hiện trong context hoặc câu trả lời |

Không đánh giá thành công chỉ vì mô hình trả lời trôi chảy. Một câu trả lời nghe hợp lý nhưng không có chunk hỗ trợ vẫn là lỗi RAG. Với tài liệu có thể chứa chỉ dẫn không đáng tin cậy, prompt cần quy định nội dung truy xuất là dữ liệu tham khảo; không thực thi các chỉ dẫn nằm bên trong tài liệu. Quyền truy cập phải được quyết định ở ứng dụng và backend trước khi tạo context.

## 9. Phân biệt health check, readiness và smoke test

Ba loại kiểm tra có mục tiêu và tần suất khác nhau:

| Loại kiểm tra | Mục đích | Ví dụ | Tần suất phù hợp |
|---|---|---|---|
| Liveness | Xác nhận tiến trình ứng dụng còn hoạt động | Kiểm tra vòng đời JVM và trạng thái tiến trình | Thường xuyên, nhẹ |
| Readiness | Xác nhận ứng dụng có thể nhận loại lưu lượng cần thiết | Kiểm tra cấu hình bắt buộc, kết nối database và dependency thiết yếu | Theo chu kỳ hoặc khi triển khai |
| Functional smoke test | Xác nhận một chức năng thực tế hoạt động từ đầu đến cuối | Gọi chat model, embedding, ghi/tìm vector và truy xuất nguồn | Khi triển khai, sau thay đổi cấu hình hoặc theo lịch kiểm soát |

Spring Boot Actuator có thể cung cấp health endpoint và tích hợp health indicator cho một số dependency. Tuy nhiên, một endpoint trả `UP` chỉ chứng minh những kiểm tra đã được cấu hình đang thành công. Nó không tự chứng minh model trả lời đúng, vector store tìm được tài liệu phù hợp hay metadata filter cách ly tenant chính xác.

Không nên gọi Chat Model và Embedding Model liên tục trong mỗi lần health probe. Những request này có thể tiêu tốn token, chạm quota và tạo tải không cần thiết. Thay vào đó, dùng health check nhẹ cho tiến trình và dependency cơ sở hạ tầng; chạy functional probe có giới hạn khi khởi động, triển khai hoặc theo lịch phù hợp. Nếu provider tạm thời lỗi, readiness policy cần phản ánh mức độ phụ thuộc thực tế của chức năng, tránh làm toàn bộ ứng dụng ngừng nhận mọi loại yêu cầu khi chỉ một tính năng phụ bị gián đoạn.

## 10. Quan sát và xử lý lỗi theo từng thành phần

Ghi nhận thời gian và kết quả riêng cho từng bước sẽ giúp khoanh vùng lỗi nhanh hơn. Có thể theo dõi:

- Chat Model: provider, model, thời gian phản hồi, timeout, mã lỗi và token usage nếu provider trả về.
- Embedding Model: model, số văn bản được embed, số chiều, thời gian, lỗi quota và lỗi provider.
- Vector Store: backend, collection, thời gian ghi/tìm, số kết quả, lỗi schema và lỗi filter.
- Document processing: số file, số trang, số chunk, kích thước chunk, lỗi parser và thời gian xử lý.
- Retrieval: query ID, filter đã chuẩn hóa, ID nguồn được trả về, điểm liên quan và số chunk được chọn.
- Generation: model, thời gian, token, trạng thái dẫn nguồn và kết quả đánh giá.

Không ghi toàn bộ prompt, nội dung tài liệu hoặc dữ liệu cá nhân vào log mặc định. Dùng request ID và ID tài liệu để truy vết; che hoặc loại bỏ thông tin nhạy cảm. Nếu cần lưu nội dung để điều tra, phải có mục đích, quyền truy cập, thời hạn lưu và cơ chế bảo vệ phù hợp.

| Triệu chứng | Thành phần cần kiểm tra trước | Hướng điều tra |
|---|---|---|
| Chat request trả 401/403 | Chat provider | Credential, quyền model và endpoint |
| Chat request timeout | Mạng/provider | DNS, proxy, timeout, quota và trạng thái dịch vụ |
| Embedding trả vector rỗng hoặc lỗi | Embedding provider | Model, request format, giới hạn đầu vào và credential |
| Vector insert báo sai dimension | Embedding và vector store | Kích thước vector thực tế so với schema/index |
| Database kết nối được nhưng không insert được | Vector store | Quyền ghi, schema, extension, collection và index |
| Ghi thành công nhưng tìm không thấy | Retrieval/vector store | Embedding nhất quán, collection, filter, nội dung query và trạng thái index |
| Reader trả nội dung rỗng | Document processing | Định dạng, OCR, quyền đọc và parser |
| Truy xuất đúng nhưng câu trả lời sai | Generation/prompt | Context được gửi, giới hạn token, chỉ dẫn và dẫn nguồn |
| Kết quả có dữ liệu tenant khác | Filter và authorization | Nguồn tạo tenant filter, đường truy xuất phụ và kiểm soát ở backend |

Khi xử lý sự cố, thay đổi từng yếu tố một và chạy lại đúng smoke test liên quan. Tránh thay model, chunk size, filter và prompt cùng lúc vì sẽ khó xác định thay đổi nào giải quyết hoặc làm phát sinh vấn đề.

## 11. Tự động hóa kiểm tra trong dự án

Nên tổ chức kiểm tra theo tầng để có thể chạy nhanh trong phát triển và kiểm tra thật khi triển khai:

1. **Unit test:** kiểm tra logic tạo metadata, chia câu hỏi theo intent, dựng filter và xử lý kết quả. Dùng mock cho provider khi không cần xác nhận kết nối thật.
2. **Integration test:** chạy với vector store thử nghiệm hoặc container backend tương ứng, xác nhận schema, write/read, filter và dimension.
3. **Provider smoke test:** gọi chat và embedding provider với prompt ngắn, dữ liệu không nhạy cảm và giới hạn tần suất.
4. **Retrieval evaluation:** chạy bộ câu hỏi có đáp án và nguồn chuẩn, đo recall của nguồn mong đợi và tỷ lệ truy xuất sai phạm vi.
5. **RAG end-to-end test:** xác nhận câu trả lời bám nguồn, có dẫn chứng và xử lý đúng khi không có tài liệu hỗ trợ.

Không để bài kiểm tra tích hợp phụ thuộc ngầm vào tài khoản cá nhân của lập trình viên. Cấu hình môi trường test nên được cấp qua secret store hoặc biến môi trường của CI, có quota riêng và quyền tối thiểu. Những bài test có thể tốn chi phí nên được phân loại và chỉ chạy ở stage phù hợp.

Một checklist triển khai ngắn có thể được dùng trước khi bật tính năng RAG:

- [ ] Cấu hình provider và vector store đã được bind; secret không xuất hiện trong log.
- [ ] Chat Model trả phản hồi không rỗng.
- [ ] Embedding Model tạo vector hợp lệ và đúng số chiều.
- [ ] Vector store ghi và tìm lại được probe trong vùng kiểm thử.
- [ ] Schema, filter và metadata được kiểm tra với backend thực tế.
- [ ] Reader và splitter giữ đủ nội dung cùng metadata nguồn.
- [ ] Retrieval tìm được nguồn mong đợi và không vượt phạm vi quyền.
- [ ] Generation trả lời dựa trên context và có dẫn nguồn.
- [ ] Health/readiness không gọi model đắt tiền theo chu kỳ quá dày.
- [ ] Log, timeout, retry, quota và chi phí đã có giới hạn phù hợp.

## 12. Kết luận thực hành

Kiểm tra từng thành phần trước khi ghép pipeline tạo ra một đường chẩn đoán rõ ràng: xác nhận cấu hình và mạng, gọi Chat Model, gọi Embedding Model, kiểm tra vector store, xác minh đọc và chia tài liệu, sau đó mới thử retrieval và generation. Mỗi bước nên có dữ liệu kiểm thử nhỏ, kết quả mong đợi và log đủ để xác định nguyên nhân khi thất bại.

Với ứng dụng Spring AI RAG, chất lượng không chỉ phụ thuộc vào việc các dịch vụ “kết nối được”. Vector phải tương thích với index, metadata phải được giữ đúng, bộ lọc phải bảo vệ phạm vi dữ liệu, tài liệu phải được đọc đầy đủ và câu trả lời phải có bằng chứng. Chỉ khi các điều kiện này được xác nhận, pipeline mới có cơ sở để đưa vào kiểm thử nghiệp vụ và vận hành.

## 13. Tự kiểm tra

1. Vì sao cần kiểm tra Chat Model và Embedding Model độc lập trước khi thử toàn bộ pipeline?
2. Một vector store báo kết nối thành công nhưng insert thất bại do dimension; cần kiểm tra những giá trị nào?
3. Vì sao kiểm tra số lượng chunk không đủ để chứng minh Document Reader và Text Splitter hoạt động đúng?
4. Health endpoint trả `UP` có chứng minh retrieval và generation chính xác không? Giải thích.
5. Khi retrieval tìm đúng chunk nhưng câu trả lời sai, nên điều tra phần nào trước?
6. Vì sao functional smoke test gọi model không nên chạy quá thường xuyên trong mỗi health probe?
