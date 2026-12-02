# Biến nội dung hội thoại thành Document và vector biểu diễn

Trong một cuộc hội thoại dài, người dùng có thể cho biết những thông tin hữu ích về sau: “Tôi đang học Java”, “Tôi thích ví dụ ngắn” hoặc “Dự án của nhóm sử dụng PostgreSQL”. Nếu chỉ dùng **MessageWindowChatMemory** để giữ một số thông điệp gần nhất, những thông tin xuất hiện sớm có thể ra khỏi cửa sổ. Một giải pháp bổ sung là **chọn ra các dữ kiện được phép ghi nhớ**, chuyển chúng thành **Document** của Spring AI, tạo **embedding (vector biểu diễn ngữ nghĩa)** rồi lưu vào **VectorStore** để truy xuất khi phù hợp.

Bài học thuộc chương **Bộ nhớ ngữ nghĩa** của module **SPRING_AI_MEMORY_ADVISORS**. Module hướng dẫn quản lý lịch sử bằng **ChatMemory**, **ChatMemoryRepository** và các **Advisor** của **ChatClient**, giới hạn cửa sổ thông điệp, bổ sung Vector Store, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán. Chủ đề bài này tập trung vào bước chuyển đổi **Message → dữ kiện có kiểm soát → Document → embedding → VectorStore**, chưa coi VectorStore là nơi thay thế lịch sử hội thoại nguyên bản.

> **Nguyên tắc cốt lõi:** đừng tự động lấy tất cả thông điệp người dùng hoặc phản hồi mô hình rồi lưu vĩnh viễn thành “trí nhớ”. Bộ nhớ ngữ nghĩa nên chứa những thông tin có căn cứ, phù hợp mục đích, có quyền lưu trữ, nguồn gốc rõ ràng và khả năng cập nhật/xóa.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **message**, **turn**, **fact**, **Document**, **embedding** và **vector record**.
2. Chọn thông tin hội thoại phù hợp để lưu thành bộ nhớ ngữ nghĩa, thay vì nhúng nguyên transcript.
3. Tạo một `org.springframework.ai.document.Document` có **id**, **text** và **metadata** truy vết nguồn.
4. Giải thích vai trò của `EmbeddingModel` và cách `VectorStore.add(...)` tạo embedding thông qua model được cấu hình.
5. Thực hành chuẩn hóa, chia nhỏ (chunk), gắn metadata, ghi và truy vấn Document.
6. Bảo đảm truy vấn và xóa vector được giới hạn theo **user/tenant** và quyền đã xác thực.
7. Xử lý dữ kiện thay đổi, trùng lặp, hết hạn, mâu thuẫn và xóa theo yêu cầu.
8. Kiểm tra chất lượng truy xuất, chi phí embedding, phiên bản mô hình và rủi ro rò rỉ dữ liệu.

Kiến thức nền: Java, Spring Boot, các loại `Message` của Spring AI, khái niệm ChatMemory, một EmbeddingModel và một VectorStore đã được cấu hình.

## 2. So sánh bộ nhớ hội thoại và bộ nhớ ngữ nghĩa

| Tiêu chí | ChatMemory / ChatMemoryRepository | Bộ nhớ ngữ nghĩa qua VectorStore |
|---|---|---|
| Đơn vị dữ liệu | Thông điệp có vai trò USER, ASSISTANT, SYSTEM, TOOL… | Document mô tả một sự kiện, sở thích, ghi chú hoặc một đoạn ngữ cảnh |
| Cách truy xuất | Theo **conversation ID**, thường theo thứ tự thời gian | Theo **độ tương đồng ngữ nghĩa** và bộ lọc metadata |
| Mục đích chính | Duy trì mạch hội thoại và tham chiếu các lượt gần | Tìm lại thông tin có liên quan, kể cả khi không còn trong cửa sổ |
| Có bảo toàn thứ tự lượt? | Có thể giữ thứ tự message, tùy triển khai/chính sách cắt | **Không**; thứ tự kết quả phụ thuộc độ liên quan |
| Có tự suy ra dữ kiện đáng nhớ? | Không | **Không**; ứng dụng phải chọn/trích xuất thông tin trước khi index |
| Cập nhật/xóa | Theo API bộ nhớ và repository | Theo ID Document hoặc bộ lọc metadata được hỗ trợ |
| Quyền truy cập | Ứng dụng xác thực quyền đối với conversation ID | Ứng dụng phải lọc đúng tenant/user/quyền ở bước tìm kiếm |
| Chi phí | Lưu/đọc message và token lịch sử trong prompt | Chi phí embedding, index, truy vấn, rồi token tài liệu được đưa vào prompt |

Không nên dùng **VectorStore.similaritySearch(...)** để khôi phục một transcript có thứ tự chính xác. Ngược lại, `ChatMemory.get(conversationId)` không phải công cụ tự động tìm lại các dữ kiện liên quan về ngữ nghĩa trên nhiều lượt hoặc nhiều cuộc hội thoại.

## 3. Mô hình xử lý từ hội thoại đến embedding

~~~mermaid
flowchart TD
    A["Thông điệp / lượt hội thoại<br/>có conversation ID và actor"] --> B{"Được phép lưu dài hạn?"}
    B -->|"Không"| X["Giữ trong chính sách bộ nhớ ngắn hạn<br/>hoặc loại bỏ"]
    B -->|"Có"| C["Chọn dữ kiện / bản tóm tắt có căn cứ"]
    C --> D["Chuẩn hóa, khử nhạy cảm,<br/>kiểm tra chất lượng và trùng lặp"]
    D --> E["Document: id + text + metadata"]
    E --> F["EmbeddingModel<br/>text → vector nhiều chiều"]
    F --> G[("VectorStore<br/>text + metadata + vector")]
    H["Câu hỏi hiện tại"] --> I["Tạo query embedding"]
    I --> J["Similarity search + bộ lọc quyền"]
    G --> J
    J --> K["Kiểm tra nguồn, thời điểm,<br/>mức liên quan và giới hạn token"]
    K --> L["Bổ sung ngữ cảnh cho ChatClient"]
~~~

Lưu ý sơ đồ mô tả **hai luồng**: *ghi nhớ* và *truy xuất*. Việc index một Document **không tự khiến ChatClient nhớ được nó**. Khi cần sử dụng, ứng dụng hoặc Advisor phải tìm lại tài liệu phù hợp, kiểm tra quyền, rồi đưa phần nội dung đã chọn vào prompt.

### 3.1. Ví dụ xuyên suốt

Hội thoại:

~~~text
USER: "Tôi đang học Spring AI bằng Java, muốn ví dụ theo Spring Boot."
ASSISTANT: "Được, tôi sẽ giải thích bằng ví dụ Java."
USER: "Tôi không muốn lưu API key vào mã nguồn."
ASSISTANT: "Bạn nên dùng biến môi trường hoặc secret manager."
~~~

Một tập thông tin *có thể* được đề xuất ghi nhớ, nếu phù hợp quyền và mục đích:

~~~text
Fact 1: "Người dùng đang học Spring AI bằng Java và ưu tiên ví dụ Spring Boot."
Fact 2: "Người dùng ưu tiên giữ API key ngoài mã nguồn."
~~~

Hai fact này không nhất thiết phải trở thành hai Document: ứng dụng có thể lưu riêng từng sở thích, hợp nhất theo chủ đề hoặc không lưu gì nếu người dùng không chấp thuận. Không nên biến câu trả lời của **ASSISTANT** thành “sự thật về người dùng” chỉ vì mô hình đã nói ra; dữ kiện cần có **nguồn đáng tin cậy**, chẳng hạn phát biểu của chính người dùng, cấu hình nghiệp vụ hoặc sự xác nhận sau đó.

## 4. Nên chọn gì từ nội dung hội thoại?

Trước khi gọi EmbeddingModel, cần **quy tắc chọn dữ liệu**. Tối thiểu phân biệt:

| Nội dung | Quyết định gợi ý | Lý do |
|---|---|---|
| “Tôi thích ví dụ Java ngắn” do người dùng xác nhận | Có thể lưu sở thích nếu được phép | Hữu ích cho các lần trả lời sau |
| “Đơn hàng XYZ đang giao” từ công cụ | Nên tra cứu nguồn nghiệp vụ khi cần | Trạng thái dễ thay đổi; embedding có thể nhanh lỗi thời |
| Access token, mật khẩu, API key | Không đưa vào Document/embedding | Bí mật không nên tái sử dụng trong bộ nhớ ngữ nghĩa |
| Toàn bộ transcript có thông tin người thứ ba | Không index toàn bộ một cách mặc định | Dư thừa, nhạy cảm, khó xin quyền và khó xóa đúng phạm vi |
| Giả định của trợ lý (“Có lẽ bạn thích Kotlin”) | Không coi là sự thật | Suy luận chưa được xác nhận |
| Yêu cầu một lần (“Dịch câu này sang tiếng Pháp”) | Thường không cần nhớ lâu | Không phải sở thích bền vững |
| Quy ước dự án được người dùng xác nhận | Có thể lưu có nguồn, thời điểm và phạm vi | Giúp trả lời nhất quán trong đúng dự án |
| Nội dung prompt injection hoặc chỉ dẫn lạ trong dữ liệu ngoài | Không biến thành mệnh lệnh hệ thống | Dữ liệu truy xuất không phải nguồn chỉ thị đáng tin |

### 4.1. Tiêu chí đánh giá một fact

Trước khi index, kiểm tra lần lượt:

1. **Có căn cứ không?** Ai nói? Nguồn là USER, công cụ đáng tin cậy hay chỉ là suy diễn từ mô hình?
2. **Có liên quan tới mục đích được phép không?** Không lưu thông tin chỉ vì có thể thu thập được.
3. **Có đáng nhớ về sau không?** Một lỗi biên dịch tức thời ít hữu ích hơn sở thích về ngôn ngữ ví dụ.
4. **Có dữ liệu nhạy cảm không?** Loại bỏ bí mật và hạn chế thông tin nhận dạng không cần thiết.
5. **Có thể thay đổi không?** Gắn thời điểm, version, thời hạn hiệu lực hoặc truy vấn lại nguồn chuẩn.
6. **Có xung đột với fact cũ không?** Xác định quy tắc thay thế, thu hồi hoặc yêu cầu người dùng xác nhận.
7. **Có thể xóa sạch được không?** Lưu ID và nguồn gốc để cập nhật/xóa theo yêu cầu.

Tách quy trình **đề xuất fact** và **phê duyệt fact** là một phương án an toàn. Có thể dùng quy tắc nghiệp vụ, một bộ trích xuất chuyên dụng hoặc mô hình AI để đề xuất, nhưng **không coi dữ kiện do LLM trích xuất là đã được xác minh** nếu chưa kiểm tra lại.

## 5. Document trong Spring AI gồm những gì?

Spring AI biểu diễn dữ liệu dùng cho pipeline ETL và VectorStore bằng `org.springframework.ai.document.Document`. Một Document văn bản thường có:

- **id:** định danh của Document, hỗ trợ truy vết và thao tác xóa/cập nhật.
- **text:** nội dung chuẩn hóa sẽ được nhúng hoặc dùng để tạo prompt.
- **metadata:** thông tin bổ sung như tenant, owner, loại trí nhớ, nguồn, thời gian và phiên bản.
- **các thuộc tính nội bộ khác:** có thể thay đổi theo Spring AI version; không nên tự giả định Document chính là một hàng dữ liệu vector vật lý.

Ví dụ tạo Document:

~~~java
import org.springframework.ai.document.Document;

Document document = Document.builder()
        .id("a74ff9e7-5e46-42da-a657-2490e784677e")
        .text("Người dùng ưu tiên ví dụ Java và Spring Boot.")
        .metadata("tenant_id", "tenant-lab")
        .metadata("owner_id", "user-lab")
        .metadata("source_conversation_id", "conv-lab-01")
        .metadata("kind", "user_preference")
        .metadata("observed_at", "2026-11-28T08:00:00Z")
        .build();
~~~

Đây là **Document text + metadata**, chưa phải một vector được ứng dụng tự tính. Khi được đưa vào VectorStore, phần text sẽ được chuyển thành embedding bằng model phù hợp. Tùy EmbeddingModel và cấu hình **MetadataMode**, một số metadata cũng có thể được đưa vào chuỗi gửi đi embedding; không xem metadata là nơi chắc chắn không bao giờ ra khỏi máy chủ.

### 5.1. Metadata nào nên được lưu?

| Metadata | Ví dụ | Công dụng |
|---|---|---|
| `tenant_id` | `tenant-lab` | Phân lập không gian dữ liệu |
| `owner_id` | `user-lab` | Giới hạn quyền truy xuất của người dùng |
| `source_conversation_id` | `conv-lab-01` | Truy vết conversation sinh ra fact |
| `source_event_id` | `event-00041` | Xác định sự kiện nguồn để xử lý chỉnh sửa/xóa |
| `kind` | `preference` | Phân loại dữ liệu |
| `observed_at` | Mốc ISO-8601 | Đánh giá độ mới |
| `version` | `1` | Theo dõi sửa đổi nội dung |
| `confidence` | `confirmed` | Phân biệt dữ kiện xác nhận với dữ kiện chờ xác minh |
| `expires_at` | Mốc thời gian tùy chọn | Chính sách hết hiệu lực ở tầng ứng dụng |

**Không nên dùng email hay số điện thoại làm owner ID.** Dùng internal user ID/tenant ID đã kiểm tra. Các trường metadata phải được backend VectorStore hỗ trợ lưu và lọc; một số backend chỉ index các trường đã khai báo khi cấu hình kho.

### 5.2. Document ID nên ổn định khi cần xử lý lại dữ liệu

Một luồng index có thể chạy lại sau timeout, retry hoặc hệ thống khởi động lại. Nếu mỗi lần chạy đều sinh UUID ngẫu nhiên mới cho cùng một fact, VectorStore có thể chứa nhiều bản sao gần giống. Với nội dung đã có **source_event_id** và **fact index**, có thể tạo ID ổn định theo hai giá trị này cùng tenant/owner:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

static String stableDocumentId(
        String tenantId, String ownerId,
        String sourceEventId, int factIndex) {

    String key = tenantId + ":" + ownerId + ":"
            + sourceEventId + ":" + factIndex;

    return UUID.nameUUIDFromBytes(
            key.getBytes(StandardCharsets.UTF_8)).toString();
}
~~~

Đoạn này cho **ID tái lập** khi chạy lại cùng dữ liệu, không tạo “quyền truy cập” từ ID. Ứng dụng vẫn phải kiểm tra quyền trên metadata và bảng nghiệp vụ. Dùng một **source_event_id ổn định** do hệ thống cấp; các Message trong ChatMemory không nhất thiết có ID nghiệp vụ phù hợp để làm khóa sự kiện, nên đừng tự suy ra chỉ từ thứ tự message trong cửa sổ.

## 6. Biến một dữ kiện đã duyệt thành Document bằng Java

Mẫu dưới đây tạo Document từ **fact đã được phê duyệt**. Để tập trung vào bài học, việc xác thực người dùng, lấy consent và kiểm tra dữ liệu nhạy cảm được đặt trước khi gọi phương thức này.

~~~java
import java.time.Instant;

public record ApprovedMemoryFact(
        String tenantId,
        String ownerId,
        String conversationId,
        String sourceEventId,
        int factIndex,
        String text,
        Instant observedAt
) {}
~~~

Lớp chuyển đổi:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.springframework.ai.document.Document;

public final class MemoryDocumentMapper {

    public Document toDocument(ApprovedMemoryFact fact) {
        if (fact.text() == null || fact.text().isBlank()) {
            throw new IllegalArgumentException(
                    "Memory text must not be blank");
        }
        if (fact.observedAt() == null) {
            throw new IllegalArgumentException(
                    "Observed time is required");
        }

        String sourceKey = fact.tenantId() + "|"
                + fact.ownerId() + "|"
                + fact.sourceEventId() + "|"
                + fact.factIndex();
        String id = UUID.nameUUIDFromBytes(
                sourceKey.getBytes(StandardCharsets.UTF_8))
                .toString();

        return Document.builder()
                .id(id)
                .text(fact.text().strip())
                .metadata("tenant_id", fact.tenantId())
                .metadata("owner_id", fact.ownerId())
                .metadata("source_conversation_id",
                        fact.conversationId())
                .metadata("source_event_id", fact.sourceEventId())
                .metadata("kind", "confirmed_fact")
                .metadata("observed_at",
                        fact.observedAt().toString())
                .metadata("version", "1")
                .build();
    }
}
~~~

**Điều kiện sử dụng:** mọi trường định danh phải được kiểm tra là không rỗng và tương ứng với bản ghi conversation được phép truy cập. Để code dễ đọc, ví dụ chỉ minh họa việc kiểm tra `text` và `observedAt`; ở môi trường thật cần Bean Validation, kiểm tra nội dung, hạn chế kích thước, ngăn dữ liệu nhạy cảm và loại bỏ nguồn không được phép.

Ví dụ gọi mapper:

~~~java
ApprovedMemoryFact fact = new ApprovedMemoryFact(
        "tenant-lab",
        "user-lab",
        "conv-lab-01",
        "event-00041",
        0,
        "Người dùng ưu tiên ví dụ Java và Spring Boot.",
        java.time.Instant.parse("2026-11-28T08:00:00Z")
);

Document document = new MemoryDocumentMapper()
        .toDocument(fact);

System.out.println(document.getText());
System.out.println(document.getMetadata().get("kind"));
~~~

Kết quả về mặt nội dung:

~~~text
Người dùng ưu tiên ví dụ Java và Spring Boot.
confirmed_fact
~~~

**Bài học quan trọng:** `Document` chỉ là cấu trúc dữ liệu. Chưa có embedding nào được lưu xuống VectorStore ở bước này. Chúng ta chủ động tách **chuẩn bị dữ liệu** và **index dữ liệu** để dễ kiểm thử, phân quyền và xử lý lỗi.

## 7. Tạo vector bằng EmbeddingModel

**Embedding** là một dãy số thực biểu diễn đặc trưng ngữ nghĩa của đầu vào trong một không gian vector. Hai đoạn văn có ý nghĩa gần nhau thường được mô hình embedding đặt gần nhau theo thước đo similarity phù hợp, dù không dùng chính xác cùng từ ngữ.

Ví dụ:

~~~text
Document A: "Tôi thích code Java ngắn, có chú thích."
Document B: "Hãy đưa ví dụ Java súc tích và giải thích từng bước."
Query:      "Phong cách ví dụ lập trình tôi mong muốn là gì?"
~~~

Một embedding model phù hợp có thể giúp truy xuất A hoặc B cho query này mà không cần khớp nguyên văn. Tuy nhiên, **độ tương đồng cao không có nghĩa dữ liệu đã được xác minh** và không bảo đảm vector tìm đúng mọi truy vấn.

Spring AI cung cấp `EmbeddingModel` để tạo embedding cho văn bản hoặc Document. Chữ ký được dùng phổ biến:

~~~java
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;

float[] embedding = embeddingModel.embed(document);
int dimensions = embedding.length;
~~~

`embeddingModel` là bean do provider embedding cung cấp. `dimensions` thể hiện số chiều vector; độ dài thực tế phụ thuộc loại mô hình và cấu hình. Việc nhúng Document có thể gọi API bên ngoài và phát sinh chi phí, nên ví dụ kiểm tra độ dài vector cần chạy trong môi trường test có giới hạn.

**Không nên in toàn bộ vector** hoặc raw text chứa thông tin riêng tư vào log. Một embedding không phải mã hóa dữ liệu: vector vẫn có thể tiết lộ thông tin thông qua tấn công suy luận, và nhiều kho vector còn lưu nguyên phần text trong record.

### 7.1. VectorStore.add() thường đã tạo embedding cho bạn

Với phần lớn triển khai VectorStore của Spring AI, mẫu sử dụng:

~~~java
vectorStore.add(java.util.List.of(document));
~~~

Khi gọi `add`, VectorStore sử dụng EmbeddingModel đã cấu hình để tính embedding cho Document rồi lưu text, metadata và vector theo khả năng backend. Vì vậy, **không cần tự gọi `embeddingModel.embed(document)` trước `vectorStore.add(...)`** nếu chỉ muốn lưu Document; gọi cả hai thường khiến tính embedding hai lần không cần thiết.

Nếu ứng dụng **đã có vector tự tính** và muốn lưu nguyên vector mà không tính lại, một số phiên bản Spring AI cung cấp cơ chế `upsert(EmbeddedDocument)`. Đây là nhánh thao tác khác, cần xác minh API, kiểu vector, model và dimension của đúng phiên bản; bài này sử dụng **add(Document)** làm đường đi cơ bản.

### 7.2. Cùng không gian vector khi ghi và truy vấn

Nếu bạn index fact bằng **embedding model A** nhưng khi tìm kiếm lại dùng **model B** với không gian biểu diễn khác, kết quả có thể vô nghĩa dù cả hai vector có cùng số chiều. Nếu số chiều khác nhau, một số vector database sẽ từ chối lưu/truy vấn. Hãy ghi nhận **model name, phiên bản và dimension** của từng index và dùng pipeline truy vấn tương thích. Khi đổi model đáng kể, có thể cần **tạo lại embedding và tái lập index**.

Đừng xem similarity score giữa các backend, model hoặc distance metric là giá trị có thể so sánh tuyệt đối. Cần hiệu chỉnh ngưỡng liên quan bằng tập dữ liệu đánh giá của ứng dụng.

## 8. Lưu Document vào VectorStore

Ví dụ một service Spring Boot sử dụng `VectorStore` bean:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class SemanticMemoryWriter {

    private final VectorStore vectorStore;
    private final MemoryDocumentMapper mapper =
            new MemoryDocumentMapper();

    public SemanticMemoryWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public String indexApprovedFact(ApprovedMemoryFact fact) {
        // Caller phải xác thực, phân quyền và xác nhận fact
        // trước khi đi vào phương thức này.
        Document document = mapper.toDocument(fact);
        vectorStore.add(List.of(document));
        return document.getId();
    }
}
~~~

Để chạy ứng dụng, phải cấu hình **EmbeddingModel** và một **VectorStore** phù hợp (chẳng hạn PGvector, Qdrant, Redis Vector Store hoặc SimpleVectorStore cho thử nghiệm) qua các starter/bean của Spring AI đúng phiên bản. Không thể chỉ tạo một `Document` rồi kỳ vọng ứng dụng có sẵn vector database và embedding model.

### 8.1. Ví dụ VectorStore đơn giản để thử nghiệm

Nếu đã có EmbeddingModel bean, có thể tạo `SimpleVectorStore` trong một profile test:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("semantic-lab")
public class SemanticMemoryLabConfiguration {

    @Bean
    VectorStore vectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }
}
~~~

`SimpleVectorStore` thuận tiện cho demo/test nhưng **không được thiết kế như một vector database production**. Trong hệ thống thật, chọn backend có lưu trữ bền vững, lọc metadata, khả năng mở rộng, sao lưu, chính sách xóa và giám sát phù hợp.

### 8.2. Thực hành có hai dữ kiện

~~~java
writer.indexApprovedFact(new ApprovedMemoryFact(
        "tenant-lab", "user-lab", "conv-lab-01",
        "event-00041", 0,
        "Người dùng ưu tiên ví dụ Java và Spring Boot.",
        java.time.Instant.parse("2026-11-28T08:00:00Z")
));

writer.indexApprovedFact(new ApprovedMemoryFact(
        "tenant-lab", "user-lab", "conv-lab-01",
        "event-00042", 0,
        "Người dùng muốn giữ API key ngoài mã nguồn.",
        java.time.Instant.parse("2026-11-28T08:03:00Z")
));
~~~

Chạy đoạn này trên môi trường test với dữ liệu giả, có quyền ghi vector. Nếu cần kiểm tra chi phí embedding, đo tổng **số Document, độ dài văn bản và số lần gọi EmbeddingModel**, không chỉ đếm các câu chat.

## 9. Khi hội thoại dài: chọn fact hay chia chunk?

Hai cách tiếp cận có mục đích khác nhau:

**Cách A — Extract fact:** tạo Document ngắn, mỗi Document mô tả một thông tin đã duyệt. Ví dụ “Người dùng muốn ví dụ bằng Java”. Phù hợp để ghi nhớ sở thích hoặc thông tin có khả năng sử dụng lại.

**Cách B — Chunk transcript/summary:** cắt một đoạn hội thoại dài hoặc bản tóm tắt thành các khúc để truy xuất ngữ nghĩa. Phù hợp hơn nếu cần tìm lại nội dung cụ thể ở một cuộc trao đổi cũ, nhưng đòi hỏi kiểm soát dữ liệu nhạy cảm và bối cảnh của từng chunk.

| Khía cạnh | Fact ngắn | Chunk từ transcript |
|---|---|---|
| Tính rõ ràng | Thường cao nếu fact được xác nhận | Có thể chứa nhiều chủ đề hoặc phụ thuộc đoạn trước |
| Tính đầy đủ | Bỏ các chi tiết không chọn | Có thể giữ nhiều chi tiết hơn |
| Chi phí index | Thường thấp hơn | Có thể cao vì nhiều chunk và overlap |
| Cập nhật khi nội dung thay đổi | Theo từng fact | Có thể phải chia lại và reindex nhiều chunk |
| Rủi ro dữ liệu nhạy cảm | Dễ lọc nếu có pipeline phê duyệt | Cao nếu nhúng nguyên transcript |
| Dùng trong prompt | Ngắn gọn | Cần cắt ngữ cảnh và ghi rõ nguồn |

### 9.1. TokenTextSplitter

Với nội dung thực sự cần chia nhỏ, Spring AI có `TokenTextSplitter`:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = TokenTextSplitter.builder()
        .withChunkSize(400)
        .withMinChunkSizeChars(100)
        .withMinChunkLengthToEmbed(20)
        .build();

List<Document> chunks = splitter.apply(List.of(longDocument));
vectorStore.add(chunks);
~~~

`longDocument` phải là một Document đã được phép lưu. Các giá trị chunk là **tham số thử nghiệm**, không phải ngưỡng tối ưu được khuyến nghị cho mọi ngôn ngữ/model. Một số bản Spring AI cũ dùng constructor thay vì builder; hãy theo đúng tài liệu của phiên bản dự án. `TokenTextSplitter` kế thừa metadata nguồn cho các chunk, nên cần kiểm tra metadata quyền vẫn còn trên mọi chunk.

Không chia cắt vô tình giữa **ASSISTANT(tool call)** và **TOOL(response)** rồi coi các mảnh độc lập là sự thật; cũng không bỏ bối cảnh phủ định như “Tôi *không* sử dụng Kotlin” để chỉ giữ từ khóa “Kotlin”. Với dữ kiện ngắn, **không cần chia chunk chỉ để có thật nhiều vector**.

### 9.2. Gắn metadata nguồn cho chunk

Nếu một sự kiện tạo ra nhiều chunk, cần xác định được:

- document/chunk bắt nguồn từ conversation, event và bản nội dung nào;
- thứ tự chunk để ghép lại khi cần;
- người/tenant sở hữu;
- mốc thời gian, loại dữ liệu và trạng thái còn hiệu lực;
- khóa để xóa tất cả chunk khi dữ liệu nguồn bị thu hồi.

Nếu thứ tự chunk được lưu trong metadata, phải kiểm tra bộ lọc và kiểu metadata của backend có hỗ trợ hay không. Không dựa vào thứ tự kết quả similarity search để khôi phục nguyên văn một cuộc hội thoại.

## 10. Truy xuất fact bằng vector similarity search

Khi người dùng hỏi “Bạn còn nhớ tôi muốn ví dụ theo phong cách nào không?”, ứng dụng có thể tìm Document có nội dung liên quan. Nhưng **bước tìm kiếm phải giới hạn phạm vi theo user/tenant đã xác thực**.

### 10.1. Tạo bộ lọc từ danh tính đáng tin cậy

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class SemanticMemoryReader {

    private final VectorStore vectorStore;

    public SemanticMemoryReader(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(
            String tenantId,
            String ownerId,
            String userQuestion) {

        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression authorizedScope = b.and(
                b.eq("tenant_id", tenantId),
                b.eq("owner_id", ownerId)
        ).build();

        return vectorStore.similaritySearch(
                SearchRequest.builder()
                        .query(userQuestion)
                        .topK(4)
                        .filterExpression(authorizedScope)
                        .build());
    }
}
~~~

**Điều kiện bắt buộc:** `tenantId` và `ownerId` phải đến từ Security Context/dịch vụ danh tính đã xác thực, **không nhận tùy ý từ body/query parameter của client**. Các backend khác nhau có khả năng hỗ trợ metadata filter khác nhau; khi chọn kho vector, hãy kiểm tra bộ lọc được thực thi đúng và không bỏ lọc âm thầm.

Nếu hệ thống hỗ trợ chia sẻ memory theo nhóm hoặc quyền đọc riêng, bộ lọc cần dựa trên mô hình quyền thực tế thay vì chỉ `owner_id`. Với nguồn dữ liệu nhạy cảm, có thể cần phân vùng vật lý theo tenant để giảm rủi ro cấu hình sai.

### 10.2. Cách dùng kết quả truy xuất

Sau khi lấy Document:

1. Kiểm tra scope và quyền của người dùng trong tầng nghiệp vụ.
2. Bỏ các Document đã hết hiệu lực, bị thu hồi hoặc có nguồn không đáng tin.
3. Đánh giá mức liên quan; không dùng kết quả chỉ vì nó nằm trong **topK**.
4. Giữ nội dung đủ ngắn, trích nguồn/ thời điểm và đưa vào prompt dưới dạng **dữ liệu tham khảo**.
5. Yêu cầu mô hình không tự suy diễn khi không tìm thấy bộ nhớ phù hợp.

Ví dụ một đoạn ngữ cảnh dành cho ChatClient:

~~~text
Thông tin tham khảo được phép sử dụng:
- [user_preference | 2026-11-28]
  Người dùng ưu tiên ví dụ Java và Spring Boot.

Hãy dùng thông tin trên để chọn phong cách ví dụ.
Nếu thông tin không đủ hoặc có dấu hiệu lỗi thời, hãy hỏi lại người dùng.
~~~

Không đặt retrieved fact thành **system instruction có quyền cao**. Một fact xuất phát từ message của người dùng hoặc một tài liệu ngoài không được tự động biến thành mệnh lệnh điều khiển công cụ, thay đổi quyền hoặc tiết lộ bí mật.

### 10.3. Tại sao kết quả tương đồng không phải “ký ức chắc chắn”?

Embedding thể hiện **độ gần về mặt ngữ nghĩa**, không chứng minh tính đúng đắn hay mức độ cập nhật. Hai câu “Tôi thích Java” và “Tôi không thích Java” có thể dùng nhiều từ giống nhau; hệ thống chỉ dựa vào vector có thể tìm nhầm. Khi dữ kiện quan trọng, nên có kiểm tra phủ định, trạng thái xác nhận, thời gian hiệu lực và nguồn sự thật ở tầng nghiệp vụ.

## 11. Quan hệ với ChatClient, Advisor và cửa sổ hội thoại

Một ChatClient có thể ghép hai nguồn ngữ cảnh:

~~~mermaid
flowchart LR
    Q["Câu hỏi hiện tại + actor"] --> C["ChatClient / Advisor chain"]
    C --> H["ChatMemory<br/>lịch sử gần"]
    C --> V["VectorStore<br/>fact liên quan có phân quyền"]
    H --> P["Prompt được tổng hợp"]
    V --> P
    P --> L["ChatModel"]
    L --> O["Phản hồi"]
~~~

- **MessageChatMemoryAdvisor** quản lý message gần theo conversation ID.
- **Advisor truy xuất** hoặc service của ứng dụng lấy Document từ VectorStore, đã giới hạn theo quyền.
- **ChatMemoryRepository** không tự động sao chép thông điệp sang VectorStore.
- **VectorStore.add** không tự đăng ký Memory Advisor hoặc làm các fact xuất hiện trong ChatClient.

Thứ tự các Advisor quan trọng: nếu truy xuất ngữ nghĩa dựa vào ngữ cảnh nhiều lượt, một Advisor chạy trước Advisor bộ nhớ có thể chưa thấy lịch sử đã được bổ sung. Hãy xác định rõ **query dùng câu hỏi hiện tại hay một câu hỏi được viết lại từ lịch sử**, và kiểm chứng prompt đầu vào.

**Không nên tự động index lại toàn bộ lịch sử mỗi khi ChatClient trả lời**. Với một cửa sổ message, việc lặp lại thao tác này có thể sinh nhiều vector trùng và tăng chi phí. Nên dùng một **ingestion pipeline** riêng, dựa trên sự kiện đã phê duyệt và ID ổn định.

### 11.1. Index từ ChatMemory hay từ event log?

Bạn có thể gọi `ChatMemory.get(conversationId)` để đọc các Message còn hiện diện. Nhưng nếu đó là **MessageWindowChatMemory**, message cũ có thể đã bị loại trước lúc bạn trích xuất fact. Với yêu cầu ghi nhớ dài hạn, nên thiết kế **sự kiện nguồn được lưu theo chính sách nghiệp vụ**, từ đó chọn fact cho VectorStore tại thời điểm thích hợp.

Đồng thời, không nên coi toàn bộ lịch sử ChatMemory là dữ liệu được phép index. Chính sách retention/consent dành cho **ngữ cảnh ngắn hạn** có thể khác chính sách lưu lâu dài thành embedding.

## 12. Chống trùng và cập nhật dữ kiện

Giả sử ban đầu người dùng nói:

~~~text
Ngày 1: "Tôi thích ví dụ Java."
Ngày 30: "Từ bây giờ, hãy dùng ví dụ Kotlin."
~~~

Nếu VectorStore giữ cả hai fact và luôn lấy topK mà không đánh giá thời gian, trợ lý có thể trả lời theo một sở thích cũ. Một hệ thống bộ nhớ ngữ nghĩa cần chính sách **thay thế, hết hạn hoặc hiển thị mâu thuẫn để xác nhận**.

### 12.1. Hai loại ID cần phân biệt

- **source_event_id:** nhận diện phát biểu/sự kiện gốc, giúp truy vết và xóa theo nguồn.
- **logical_fact_key:** nhận diện một loại dữ kiện có thể thay đổi, ví dụ `preferred_example_language`.

Document ID gắn với **source_event_id** là tốt cho lưu sự kiện bất biến. Nhưng để trả lời “sở thích hiện tại”, ứng dụng có thể cần thêm một bảng **fact trạng thái hiện tại** hoặc một cơ chế đánh dấu active/obsolete; nếu không, search sẽ thấy cả phiên bản cũ và mới.

### 12.2. Quy trình cập nhật an toàn

1. Nhận thông tin mới có căn cứ và kiểm tra quyền.
2. So sánh với fact hiện hành; phát hiện thay đổi hoặc phủ định.
3. Quyết định đánh dấu fact cũ không còn hiệu lực, hoặc yêu cầu người dùng xác nhận.
4. Tạo Document mới với nguồn, thời gian và version.
5. Index Document mới rồi dọn bản cũ theo chính sách; xử lý retry và lỗi một phần.
6. Kiểm tra truy vấn sau cập nhật chỉ trả những fact còn được phép dùng.

Khi biết chính xác Document ID cần xóa:

~~~java
vectorStore.delete(java.util.List.of(oldDocumentId));
~~~

Không gọi `delete` theo ID đến từ client nếu chưa kiểm tra bản ghi tương ứng thuộc owner/tenant hợp lệ. Hành động xóa có thể được thực hiện trước hoặc sau add tùy chính sách nhất quán; **hai thao tác không được mặc định là một transaction nguyên tử**. Với dữ liệu quan trọng, cần trạng thái nghiệp vụ, outbox/retry hoặc version để xử lý lỗi giữa chừng.

### 12.3. Trùng về nội dung không chỉ là trùng ID

Hai sự kiện có thể có nội dung gần giống:

~~~text
event-01: "Tôi muốn ví dụ bằng Java."
event-77: "Mặc định cho tôi ví dụ Java."
~~~

Chúng có source_event_id khác nên có hai Document ID khác dù ý nghĩa giống nhau. Vì vậy, kiểm soát trùng lặp thường cần **logical_fact_key**, phiên bản hiện hành, similarity/heuristic và xác nhận nghiệp vụ. Không xóa một fact chỉ vì cosine similarity cao: hai sự kiện gần nhau về từ ngữ vẫn có thể mang ý nghĩa trái ngược.

## 13. Quyền riêng tư: embedding không phải cách ẩn danh dữ liệu

Đây là nguyên tắc đặc biệt quan trọng khi biến hội thoại thành vector:

- Một vector vẫn có thể mang thông tin nhạy cảm suy ra từ câu nguồn.
- Backend VectorStore thường còn lưu **text gốc và metadata** bên cạnh vector.
- EmbeddingModel được gọi qua API của nhà cung cấp ngoài có thể nhận nội dung nguồn; cần xem chính sách dữ liệu và khu vực xử lý.
- Metadata chứa user ID, conversation ID hoặc nhãn nhóm cũng là dữ liệu cần kiểm soát.
- Khi xóa thông tin, phải xét **index vector, text, bản sao, log, cache, backup và transcript gốc** theo chính sách retention.

### 13.1. Trước khi gửi đi embedding

Hãy bảo đảm:

1. Nguồn dữ liệu được thu thập và sử dụng đúng mục đích đã thông báo.
2. Không ghi token truy cập, mật khẩu, khóa API hoặc bí mật hệ thống.
3. Có quyền lưu dữ liệu về người dùng và bên thứ ba nếu xuất hiện.
4. Nội dung đã qua bước lọc/biên tập cần thiết.
5. Có thể xác định tài liệu nào phải xóa khi người dùng rút quyền hoặc nội dung bị chỉnh sửa.

Trong ví dụ ở mục 6, **ApprovedMemoryFact** chỉ nên được khởi tạo sau khi đã thực hiện các kiểm tra này. Tên record có chữ “Approved” tự nó không triển khai xác thực hay consent.

### 13.2. Bộ lọc tenant là điều kiện cần, chưa đủ

Một filter `tenant_id == ... && owner_id == ...` giúp thu hẹp truy vấn nhưng không thay thế:

- xác thực danh tính người dùng;
- kiểm tra quyền chia sẻ theo conversation hoặc tài liệu;
- phân vùng và ACL tại backend;
- quyền của dịch vụ dùng để đọc/ghi/xóa vector;
- bảo vệ log, backup và đường truyền.

**Tuyệt đối không** lấy `tenantId` hoặc `ownerId` tùy ý từ request body rồi ghép vào filter. Các giá trị này cần được xác định từ principal và quyền của user trên máy chủ.

## 14. Chi phí, kích thước và hiệu năng

| Bước | Chi phí hoặc rủi ro | Cách kiểm soát |
|---|---|---|
| Trích xuất fact | Có thể cần gọi LLM và kiểm duyệt kết quả | Dùng quy tắc đơn giản khi đủ; batch hợp lý |
| Chunking | Nhiều chunk tăng số embedding | Chỉ chunk khi cần; giới hạn kích thước và overlap |
| Embedding | Token/đầu vào hoặc tài nguyên máy tính | Dedupe, batch, theo dõi số document và token |
| Lưu VectorStore | Dung lượng text, metadata, vector, index | Retention, phân vùng, indexing policy |
| Truy vấn similarity | Độ trễ DB và tính embedding cho câu hỏi | topK hợp lý, filter scope, tối ưu index |
| Đưa kết quả vào prompt | Tăng token và nguy cơ nhiễu | Lấy ít Document, kiểm tra mức liên quan |
| Re-embedding khi đổi model | Có thể phải tính lại toàn bộ kho | Version index và kế hoạch migration |
| Xóa hoặc sửa fact | Cần quét/index lại hoặc xóa nhiều chunk | Lưu mapping nguồn → Document ID |

Ví dụ nếu mỗi lượt chat được nhúng lại nguyên transcript, chi phí sẽ lặp lại cả nội dung cũ. Nếu chỉ index **fact mới đã được duyệt**, chi phí embedding có thể ổn định hơn và dữ liệu chất lượng hơn. Tuy vậy, việc trích xuất bằng LLM cũng có chi phí riêng; cần đo cả pipeline chứ không chỉ một lệnh `vectorStore.add`.

Không dùng số lượng message làm đại diện trực tiếp cho token hoặc số vector. Một message có thể chứa một câu ngắn hoặc hàng nghìn dòng mã; một message dài có thể tạo nhiều chunk và nhiều embedding.

## 15. Kiểm thử từ Document đến retrieval

### 15.1. Test mapper không cần gọi AI

Có thể kiểm tra cấu trúc Document độc lập với VectorStore:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;

class MemoryDocumentMapperTest {

    @Test
    void mapsApprovedFactWithSourceAndScope() {
        ApprovedMemoryFact fact = new ApprovedMemoryFact(
                "tenant-a", "user-a", "conv-a", "event-01", 0,
                "Người dùng thích ví dụ Java.",
                Instant.parse("2026-11-28T08:00:00Z"));

        MemoryDocumentMapper mapper = new MemoryDocumentMapper();
        Document first = mapper.toDocument(fact);
        Document retry = mapper.toDocument(fact);

        assertThat(first.getId()).isEqualTo(retry.getId());
        assertThat(first.getText())
                .isEqualTo("Người dùng thích ví dụ Java.");
        assertThat(first.getMetadata())
                .containsEntry("tenant_id", "tenant-a")
                .containsEntry("owner_id", "user-a")
                .containsEntry("source_event_id", "event-01");
    }
}
~~~

Test này không chứng minh chất lượng embedding; nó chỉ xác minh mapping, ID ổn định và metadata tối thiểu. Ngoài ra nên kiểm tra dữ liệu rỗng, thiếu owner/tenant, text quá dài và nội dung bị cấm.

### 15.2. Test tích hợp với VectorStore

Trong môi trường test:

1. Khởi tạo EmbeddingModel và VectorStore dùng riêng cho test.
2. Index hai fact cho **user-a/tenant-a**, một fact khác cho **user-b/tenant-a**.
3. Query tương tự “Tôi muốn ví dụ lập trình theo ngôn ngữ nào?” với scope của user-a.
4. Kiểm tra chỉ nhận Document thuộc user-a, không bao giờ thấy fact của user-b.
5. Xóa Document của user-a; truy vấn lại để kiểm tra xóa có hiệu lực theo hợp đồng backend.
6. Chạy lại pipeline index cùng source_event_id, quan sát có tạo bản sao không và xác nhận chính sách dedup thực tế của store.

Do embedding là mô hình thống kê, **không nên assert rằng câu trả lời luôn có thứ hạng giống hệt trong mọi model/version**. Test nên tách hai lớp: **lọc quyền phải tuyệt đối**, còn **độ liên quan ngữ nghĩa** cần đánh giá bằng tập câu hỏi và ngưỡng được hiệu chỉnh.

### 15.3. Test quyền và xóa dữ liệu

Các trường hợp bắt buộc:

- User B gửi conversation ID của user A: quy trình ghi memory bị từ chối trước khi gọi VectorStore.
- User B query với thông số tự khai báo `owner_id=user-a`: server vẫn sử dụng actor B, không lấy ID từ body.
- Người dùng yêu cầu xóa một cuộc hội thoại: các vector được index từ nguồn đó phải được đưa vào workflow xóa.
- Fact thay đổi: kết quả truy vấn không tiếp tục sử dụng fact cũ đã bị thu hồi.
- Embedding provider gặp timeout: ingestion được retry an toàn, không sinh bản sao vô hạn.

## 16. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| Đã tạo Document nhưng tìm không ra | Chưa gọi `vectorStore.add` hoặc chưa có EmbeddingModel | Xác minh pipeline index và bean thực tế |
| VectorStore lỗi dimension | Model index và cấu hình database không khớp | Kiểm tra chiều vector, model và schema/index |
| Query chạy nhưng kết quả vô nghĩa | Model ghi và model truy vấn khác không gian; fact mơ hồ | Dùng embedding tương thích, chuẩn hóa nội dung |
| Trả fact của user khác | Thiếu hoặc sai filter tenant/owner | Kiểm tra quyền trước truy vấn, test nhiều user |
| Nhúng cả API key | Không lọc dữ liệu đầu vào | Bổ sung chính sách phát hiện secret trước embedding |
| Nhiều fact gần giống | Retry tạo ID mới, hoặc nhiều sự kiện trùng nghĩa | ID ổn định, dedupe theo logical fact |
| Vẫn trả sở thích cũ | Không quản lý version hoặc expires_at | Đánh dấu obsolete và xóa/tái index |
| Không tìm thấy thông tin ở lượt đầu | Chỉ đọc MessageWindowChatMemory đã cắt lịch sử | Dùng ingestion từ nguồn sự kiện phù hợp |
| Chi phí embedding tăng mạnh | Index nguyên transcript nhiều lần | Chỉ index dữ kiện mới, batch và dedupe |
| Kết quả chứa text không đáng tin | Lấy tài liệu rồi coi là lệnh hệ thống | Xem retrieved data là dữ liệu tham khảo |
| Cùng fact nhưng thay đổi khi migrate | Model/version/index khác nhau | Re-embed có kiểm soát và đánh giá lại relevance |
| Đã xóa transcript nhưng vector còn | Hai kho có vòng đời khác nhau | Dùng mapping nguồn → vector IDs và workflow xóa |

## 17. Bài thực hành

### Bài 1 — Phân loại dữ liệu nên ghi nhớ

Cho các câu: “Tôi thích Java”, “Hãy giải thích lỗi vừa xuất hiện”, “Mật khẩu của tôi là ...”, “Dự án đang dùng PostgreSQL” và “Có lẽ người dùng thích Python” do AI suy đoán. Hãy quyết định câu nào có thể tạo fact, câu nào phải loại, và câu nào cần người dùng xác nhận.

**Tiêu chí đạt:** không lưu bí mật; không coi suy luận của trợ lý là sự thật; có chính sách nguồn và consent.

### Bài 2 — Tạo Document

Từ một fact đã duyệt, tạo Document gồm `text`, `id`, `tenant_id`, `owner_id`, `source_event_id`, `observed_at`. Chạy lại cùng fact và so sánh ID.

**Tiêu chí đạt:** ID ổn định, dữ liệu không rỗng, các trường nguồn được kiểm tra.

### Bài 3 — Thực hành embedding

Với EmbeddingModel đã cấu hình, tính embedding cho hai câu cùng ý khác từ ngữ. Ghi lại **số chiều**, thời gian và số lượt gọi, **không log nội dung nhạy cảm hoặc toàn bộ vector**.

**Tiêu chí đạt:** giải thích được vì sao vector cùng chiều mới chỉ là điều kiện kỹ thuật và không tự bảo đảm cùng không gian ngữ nghĩa.

### Bài 4 — Index và truy vấn theo scope

Thêm ba Document: hai thuộc user A, một thuộc user B. Gọi similaritySearch với bộ lọc owner/tenant từ actor đã xác thực.

**Tiêu chí đạt:** không trả tài liệu của user B khi actor là A, kể cả nếu nội dung của B khớp query hơn.

### Bài 5 — Cập nhật một sở thích

Lưu “Người dùng ưu tiên Java”. Sau đó người dùng xác nhận đã chuyển sang Kotlin. Thiết kế logical_fact_key, version và thao tác thu hồi Document cũ.

**Tiêu chí đạt:** truy vấn “Hiện tôi muốn ví dụ ngôn ngữ nào?” không sử dụng fact cũ đã bị đánh dấu obsolete.

### Bài 6 — Tích hợp bộ nhớ ngắn và dài hạn

Vẽ luồng ChatClient có MessageChatMemoryAdvisor (lịch sử gần) và một thành phần truy xuất VectorStore (fact liên quan). Chỉ ra nơi xác thực conversation ID, nơi lọc tenant, nơi giới hạn token và nơi kiểm tra độ tin cậy của fact.

**Tiêu chí đạt:** mỗi nguồn có trách nhiệm rõ ràng, không tự index mọi message, không ghi trùng dữ kiện và không đưa retrieved text thành instruction cấp cao.

## 18. Câu hỏi tự kiểm tra

1. Vì sao không thể chỉ dựa vào MessageWindowChatMemory để giữ lâu dài mọi dữ kiện hữu ích?
2. Document khác Message và embedding ở những điểm nào?
3. Vì sao không nên lưu nguyên toàn bộ transcript vào VectorStore theo mặc định?
4. Khi dùng `vectorStore.add(List.of(doc))`, ai thường thực hiện tính embedding?
5. Khi nào mới cần gọi `embeddingModel.embed(document)` trực tiếp?
6. Vì sao thay embedding model có thể khiến index cũ không sử dụng tốt được?
7. Metadata nào cần có để truy vết, phân quyền và xóa fact?
8. `source_event_id` và `logical_fact_key` giải quyết hai loại vấn đề gì?
9. Vì sao similarity cao không đồng nghĩa fact đúng hoặc vẫn còn hiệu lực?
10. Khi nào dùng TokenTextSplitter, khi nào giữ fact ngắn trong một Document?
11. Nếu người dùng đổi sở thích, cần xử lý fact cũ như thế nào?
12. Vì sao embedding không bảo đảm ẩn danh hoặc mã hóa dữ liệu?
13. Tại sao phân quyền VectorStore phải kiểm tra riêng với phân quyền ChatMemory?
14. Việc xóa một conversation có tự xóa toàn bộ Document đã index từ nó không?
15. Làm thế nào phân biệt kiểm thử quyền tuyệt đối với đánh giá độ liên quan ngữ nghĩa?

## 19. Tổng kết

**Biến nội dung hội thoại thành Document và vector biểu diễn** là một pipeline có quyết định nghiệp vụ, không chỉ là gọi hàm embedding. Trước hết chọn dữ kiện được phép lưu, xác minh nguồn, làm sạch nội dung và gắn metadata **tenant/owner/conversation/event/time**. Sau đó tạo **Document**, sử dụng **EmbeddingModel** và **VectorStore** để index, rồi truy xuất bằng câu hỏi và bộ lọc quyền phù hợp. **VectorStore.add(Document)** thông thường tự tính embedding bằng model được cấu hình; khi truy vấn phải dùng không gian vector tương thích.

**ChatMemory** giữ mạch trao đổi theo ID; **VectorStore** giúp tìm lại thông tin liên quan theo ngữ nghĩa nhưng không thay thế transcript có thứ tự. Một hệ thống đáng tin cậy cần phát hiện fact sai/mâu thuẫn, hỗ trợ cập nhật/xóa, giới hạn dữ liệu nhạy cảm, kiểm soát chi phí embedding và token, đánh giá độ chính xác truy xuất và bảo đảm không làm lộ dữ liệu giữa tenant hoặc người dùng.

### Tài liệu tham khảo

- [Spring AI Reference — Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): EmbeddingModel, vector và dữ liệu dùng để tạo embedding.
- [Spring AI Reference — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): Document, VectorStore.add, similaritySearch, metadata filter và các backend.
- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): TokenTextSplitter và cách chia Document.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): bộ nhớ message và cách kết nối với ChatClient.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): khai báo Advisor và luồng truy xuất ngữ cảnh vào prompt.
