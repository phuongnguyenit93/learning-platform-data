# Thiết kế định danh ổn định cho tài liệu gốc và từng đoạn

Trong hệ thống tìm kiếm ngữ nghĩa, một tài liệu nguồn thường được tách thành nhiều đoạn nhỏ (chunk) trước khi tạo embeddings và lưu vào vector store. Khi tài liệu được nhập lại, cập nhật hoặc xóa, ứng dụng cần biết chính xác những bản ghi nào thuộc tài liệu đó. Nếu mỗi lần xử lý lại sinh một ID ngẫu nhiên mới, vector store có thể tích lũy các bản sao cũ, trả về nội dung lỗi thời và làm tăng chi phí lưu trữ.

Vì vậy, cần thiết kế định danh ổn định cho cả tài liệu gốc và từng chunk. Định danh ổn định giúp nhận diện cùng một thực thể qua nhiều lần đồng bộ, hỗ trợ cập nhật có kiểm soát, xóa đúng phạm vi, chống ghi trùng và truy nguồn kết quả tìm kiếm.

Trong Spring AI, **Document** mang ID, nội dung và metadata. **VectorStore** dùng các Document để thêm, tìm kiếm và xóa dữ liệu. Ứng dụng nên chủ động tạo ID có ý nghĩa kỹ thuật và có quy tắc nhất quán trước khi gọi vector store, thay vì phụ thuộc vào ID tự sinh mỗi lần nạp dữ liệu.

## 1. Vì sao cần định danh ổn định?

Giả sử hệ thống nhập tài liệu hướng dẫn có mã nguồn là DOC-42 và chia thành 20 chunk. Lần nhập đầu tiên tạo 20 vector. Một ngày sau, tác vụ đồng bộ chạy lại vì lịch định kỳ. Nếu mỗi chunk nhận UUID mới, vector store có thể chứa 40 bản ghi cho cùng một phiên bản nội dung. Kết quả tìm kiếm có thể trả về cả đoạn mới và đoạn cũ, còn hệ thống phải tốn thêm dung lượng và chi phí embedding.

Nếu ID được xác định nhất quán từ danh tính tài liệu và khóa của chunk, lần nhập lại có thể nhận diện những chunk đã tồn tại. Ứng dụng có thể so sánh nội dung, cập nhật phần thay đổi và xóa những chunk không còn thuộc tài liệu hiện tại.

Định danh ổn định hỗ trợ các mục tiêu sau:

- **Chống nhập trùng:** cùng một tài liệu và cùng một chunk được nhận diện qua nhiều lần chạy pipeline.
- **Cập nhật có mục tiêu:** ứng dụng biết chunk nào thay đổi để tạo lại embedding hoặc cập nhật metadata.
- **Xóa đúng phạm vi:** khi tài liệu bị xóa hoặc thu hồi, ứng dụng tìm được toàn bộ chunk liên quan.
- **Truy nguồn:** kết quả truy xuất có thể dẫn về tài liệu gốc, phiên bản và vị trí nội dung.
- **Theo dõi vận hành:** có thể ghi nhận trạng thái xử lý, lỗi, số lần thử và thời điểm đồng bộ theo ID.
- **Phân tách dữ liệu:** namespace ID theo tenant và nguồn giúp tránh va chạm giữa các hệ thống hoặc khách hàng.

ID là khóa nhận diện bản ghi. Nó không phải nội dung tài liệu, không thể hiện mức độ liên quan và cũng không thay thế metadata hoặc cơ chế phân quyền.

## 2. Phân biệt định danh tài liệu gốc và định danh chunk

Một tài liệu nguồn có thể là file PDF, trang web, bản ghi trong CMS, bài viết trong wiki hoặc đối tượng từ hệ thống nghiệp vụ. Tài liệu đó có một định danh ở cấp nguồn. Sau khi chia nội dung, mỗi chunk cần một định danh riêng để vector store có thể quản lý từng đoạn độc lập.

~~~mermaid
flowchart TD
    A["Nguồn dữ liệu"] --> B["Định danh tài liệu gốc"]
    B --> C["Trích xuất và chia chunk"]
    C --> D["Chunk 0"]
    C --> E["Chunk 1"]
    C --> F["Chunk 2"]
    B --> G["Manifest tài liệu"]
    D --> H["Chunk ID 0"]
    E --> I["Chunk ID 1"]
    F --> J["Chunk ID 2"]
    H --> K[("VectorStore")]
    I --> K
    J --> K
~~~

### 2.1. Định danh tài liệu gốc

ID tài liệu gốc nhận diện một đối tượng trong hệ thống nguồn. Nên ưu tiên khóa ổn định do hệ thống nguồn cấp, chẳng hạn:

- ID bài viết trong CMS.
- ID tài liệu trong hệ thống quản lý hồ sơ.
- Khóa bản ghi trong cơ sở dữ liệu nghiệp vụ.
- ID đối tượng do kho lưu trữ file cấp.
- ID tài nguyên ổn định từ API bên ngoài.

Không nên dùng tiêu đề hoặc tên file làm ID chính. Tiêu đề có thể đổi, file có thể được đổi tên, còn hai tài liệu khác nhau có thể có cùng tên. URL cũng cần được cân nhắc vì đường dẫn có thể thay đổi khi hệ thống nguồn tổ chức lại nội dung.

Nếu nguồn không có khóa ổn định, ứng dụng có thể tạo một UUID khi tiếp nhận tài liệu lần đầu rồi lưu UUID đó trong cơ sở dữ liệu quản lý ingestion. Những lần đồng bộ sau phải tra cứu và tái sử dụng ID đã lưu, không tạo UUID mới cho cùng một tài liệu.

### 2.2. Định danh từng chunk

Chunk ID nhận diện một đoạn nội dung cụ thể thuộc tài liệu gốc. ID này cần duy nhất trong phạm vi vector store hoặc namespace được sử dụng.

Một khóa chunk có thể được xây dựng từ:

- ID tài liệu gốc.
- Khóa vị trí hoặc cấu trúc của đoạn trong tài liệu.
- Phiên bản thuật toán chia chunk.
- Namespace như tenant và hệ thống nguồn.

Ví dụ, tài liệu DOC-42 có các chunk gắn với những mục nội dung:

| Tài liệu gốc | Khóa chunk | Ý nghĩa |
|---|---|---|
| DOC-42 | section-1-paragraph-1 | Đoạn đầu trong mục 1 |
| DOC-42 | section-1-paragraph-2 | Đoạn thứ hai trong mục 1 |
| DOC-42 | section-2-paragraph-1 | Đoạn đầu trong mục 2 |

Khóa vị trí phải được xác định theo quy tắc ổn định. Nếu chỉ dùng số thứ tự chunk, việc thêm một đoạn ở đầu tài liệu có thể làm thay đổi ID của tất cả chunk phía sau. Với tài liệu có cấu trúc, khóa dựa trên ID phần tử nguồn, đường dẫn heading hoặc anchor ổn định thường ít biến động hơn.

## 3. Chọn chiến lược tạo chunk ID

Không có một chiến lược duy nhất phù hợp với mọi loại tài liệu. Cần chọn theo khả năng của nguồn dữ liệu và cách ứng dụng cập nhật nội dung.

| Chiến lược | Cách tạo | Ưu điểm | Hạn chế |
|---|---|---|---|
| ID theo vị trí | Document ID + số thứ tự chunk | Đơn giản, dễ triển khai | Chèn hoặc xóa đoạn có thể làm đổi ID của nhiều chunk |
| ID theo cấu trúc | Document ID + section/paragraph anchor | Bền hơn khi nội dung ở phần khác thay đổi | Cần nguồn có cấu trúc hoặc quy tắc tạo anchor |
| ID theo nội dung | Hash của văn bản chunk | Cùng nội dung tạo cùng hash | Nội dung đổi sẽ có ID mới; đoạn trùng nhau cần thêm ngữ cảnh |
| ID lai | Document ID + khóa cấu trúc; lưu hash nội dung riêng | Giữ danh tính logic và phát hiện thay đổi | Cần quản lý khóa cấu trúc và manifest |

### 3.1. ID theo vị trí

Một cách đơn giản là tạo ID từ tài liệu gốc và chỉ số chunk:

**chunkId = documentId + chunkIndex**

Cách này phù hợp khi thuật toán chia chunk luôn tạo ra cùng ranh giới và thứ tự. Tuy nhiên, nếu nội dung ở đầu tài liệu thay đổi, các chunk sau có thể bị dịch vị trí. Ứng dụng sẽ tưởng rằng nhiều chunk đã thay đổi dù nội dung của chúng vẫn giống trước.

Nếu dùng chiến lược này, nên gắn thêm phiên bản chunker và so sánh hash nội dung trước khi cập nhật vector. Không nên chỉ dựa vào số thứ tự để kết luận nội dung đã thay đổi.

### 3.2. ID theo cấu trúc

Với HTML, Markdown, tài liệu có heading hoặc hệ thống nguồn có ID cho từng block, có thể tạo khóa từ đường dẫn cấu trúc:

**chunkKey = sectionAnchor + paragraphAnchor**

Ví dụ, một đoạn trong mục “Cấu hình kết nối” có thể giữ khóa theo ID block của CMS. Khi nội dung trong mục khác thay đổi, ID của đoạn này vẫn giữ nguyên.

Anchor cần ổn định và duy nhất trong phạm vi tài liệu. Không nên chỉ dùng tiêu đề hiển thị nếu tiêu đề có thể trùng hoặc được biên tập thường xuyên. Có thể kết hợp ID block của nguồn với đường dẫn cấu trúc để tăng khả năng truy vết.

### 3.3. ID theo hash nội dung

Hash nội dung giúp nhận diện văn bản giống hệt nhau sau khi chuẩn hóa. Ví dụ, SHA-256 tạo ra dấu vân tay có độ dài cố định từ nội dung đầu vào.

Chiến lược này hữu ích để phát hiện nội dung trùng hoặc xác định chunk đã thay đổi. Tuy nhiên, nếu nội dung chỉ thay một ký tự, hash sẽ thay đổi hoàn toàn. Khi đó ID dựa trên hash sẽ không còn giữ danh tính logic của đoạn qua các lần biên tập.

Ngoài ra, hai đoạn giống hệt nhau có thể xuất hiện ở hai vị trí khác nhau trong cùng tài liệu. Nếu chỉ hash văn bản, chúng có cùng ID. Nếu cần quản lý hai lần xuất hiện riêng, phải đưa document ID và khóa vị trí/cấu trúc vào đầu vào hash.

### 3.4. Khuyến nghị: dùng ID lai

Với nhiều pipeline tài liệu, cách thực tế là dùng ID ổn định từ tài liệu gốc và khóa chunk, còn hash nội dung được lưu riêng để phát hiện thay đổi.

- **Chunk ID:** nhận diện danh tính logic của đoạn.
- **Content hash:** nhận diện phiên bản nội dung hiện tại.
- **Source version:** cho biết phiên bản tài liệu nguồn.
- **Chunker version:** cho biết quy tắc tạo ranh giới chunk.
- **Embedding profile:** cho biết model và cấu hình tạo vector.

Tách các khái niệm này giúp ứng dụng biết một chunk còn là cùng một thực thể logic nhưng nội dung đã đổi, hoặc cách chia chunk đã thay đổi dù tài liệu nguồn không đổi.

## 4. Quy tắc thiết kế ID ổn định

Một ID tốt cần đáp ứng một số thuộc tính:

1. **Duy nhất trong namespace:** không va chạm giữa tenant, nguồn dữ liệu và tài liệu khác nhau.
2. **Tái tạo được:** cùng một khóa logic và cùng quy tắc tạo ID phải cho cùng kết quả.
3. **Không phụ thuộc nội dung có thể thay đổi:** tiêu đề, đường dẫn hiển thị hoặc ngày cập nhật không nên làm đổi ID logic nếu danh tính tài liệu không đổi.
4. **Không chứa bí mật:** tránh đưa email, số điện thoại, access token hoặc thông tin cá nhân vào ID.
5. **Được chuẩn hóa:** các thành phần đầu vào cần có quy tắc encoding và chuẩn hóa nhất quán.
6. **Có phiên bản chiến lược:** thay đổi quy tắc tạo ID cần có kế hoạch chuyển đổi dữ liệu.

### 4.1. Namespace để tránh va chạm

ID nguồn như 12345 có thể xuất hiện trong nhiều hệ thống khác nhau. Một tài liệu có ID 12345 trong CMS A không nhất thiết là tài liệu có ID 12345 trong CMS B. Vì vậy, khóa logic nên bao gồm tenant và nguồn:

**sourceKey = tenantId + sourceSystem + externalDocumentId**

Chunk ID tiếp tục mở rộng khóa này bằng chunker version và chunk key:

**chunkKey = tenantId + sourceSystem + externalDocumentId + chunkerVersion + chunkAnchor**

Các trường cần được ghép theo cách không nhập nhằng. Nếu nối chuỗi bằng dấu phân cách, phải escape dấu phân cách trong dữ liệu hoặc dùng cách tuần tự hóa có ranh giới rõ ràng như length-prefix.

### 4.2. Hash để tạo ID ngắn và ổn định

Có thể dùng SHA-256 trên biểu diễn chuẩn của các thành phần khóa. Hash giúp ID có độ dài cố định và không để lộ trực tiếp giá trị nguồn trong chuỗi ID.

Hash không phải cơ chế mã hóa hay ẩn danh. Dữ liệu đầu vào có ít khả năng kết hợp vẫn có thể bị đoán bằng cách thử hash. Không đưa thông tin nhạy cảm vào khóa; nếu cần bảo vệ liên kết, dùng ID opaque do hệ thống quản lý hoặc cơ chế keyed hash phù hợp.

### 4.3. Không đưa mọi phiên bản vào ID

Không phải trường metadata nào cũng nên trở thành một phần của ID. Nếu đưa ngày cập nhật hoặc hash nội dung vào ID, mỗi lần biên tập sẽ tạo ID mới. Điều đó có thể hữu ích với kho lưu trữ bất biến theo phiên bản, nhưng làm phức tạp việc cập nhật một chunk logic trong vector store.

Thông thường:

- Đưa tenant, source system, external document ID, chunker version và chunk anchor vào ID.
- Lưu source version, content hash, embedding model và thời điểm xử lý trong metadata.
- Khi cần lưu nhiều thế hệ embeddings đồng thời, tách theo collection/index generation hoặc namespace tương ứng.

Chunker version có thể nằm trong ID vì thay đổi thuật toán chia đoạn có thể làm thay đổi ý nghĩa của khóa chunk. Embedding model version thường nên được theo dõi riêng; việc có đưa nó vào ID hay không phụ thuộc chiến lược lưu nhiều thế hệ vector và khả năng thay thế bản ghi của backend.

## 5. Tạo định danh ổn định trong Java

Ví dụ sau tạo ID dạng hash từ các thành phần đã chuẩn hóa. Hàm cập nhật digest dùng length-prefix để ranh giới các trường không bị nhập nhằng khi ghép chuỗi.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class StableIds {

    private StableIds() {
    }

    public static String sourceId(
            String tenantId,
            String sourceSystem,
            String externalDocumentId
    ) throws NoSuchAlgorithmException {
        return hashId(
                "source",
                tenantId,
                sourceSystem,
                externalDocumentId
        );
    }

    public static String chunkId(
            String tenantId,
            String sourceSystem,
            String externalDocumentId,
            String chunkerVersion,
            String chunkKey
    ) throws NoSuchAlgorithmException {
        return hashId(
                "chunk",
                tenantId,
                sourceSystem,
                externalDocumentId,
                chunkerVersion,
                chunkKey
        );
    }

    private static String hashId(String prefix, String... fields)
            throws NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        update(digest, prefix);
        for (String field : fields) {
            update(digest, field);
        }
        return prefix + "_" + HexFormat.of().formatHex(digest.digest());
    }

    private static void update(MessageDigest digest, String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        digest.update(ByteBuffer.allocate(Integer.BYTES)
                .putInt(bytes.length)
                .array());
        digest.update(bytes);
    }
}
~~~

Trước khi gọi hàm, ứng dụng cần kiểm tra đầu vào không null, không rỗng và chuẩn hóa theo quy tắc của nguồn. Với các giá trị Unicode, nên thống nhất NFC nếu chúng được dùng như một phần của khóa logic. Không tự ý chuyển chữ hoa thành chữ thường nếu hệ thống nguồn phân biệt hoa thường.

Hàm trên tạo cùng ID khi tất cả trường đầu vào giống nhau theo cùng encoding. Nếu source ID hoặc chunk key thay đổi, ID cũng thay đổi. Vì thế, chất lượng của định danh phụ thuộc vào việc chọn đúng khóa logic, không chỉ vào thuật toán hash.

## 6. Gắn ID và metadata vào Document của Spring AI

**Document** trong Spring AI biểu diễn một đơn vị nội dung có ID, văn bản và metadata. Với chunk, nên cấp ID rõ ràng khi tạo Document để có thể quản lý vòng đời bản ghi trong vector store.

Ví dụ sau giả định pipeline đã có source ID, chunk key, nội dung và các thông tin phiên bản:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIngestionService {

    private final VectorStore vectorStore;

    public KnowledgeIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void addChunks(
            String tenantId,
            String sourceId,
            String sourceVersion,
            String chunkerVersion,
            List<ChunkInput> chunks
    ) {
        List<Document> documents = chunks.stream()
                .map(chunk -> {
                    String id = chunk.stableId();
                    Map<String, Object> metadata = Map.of(
                            "tenantId", tenantId,
                            "sourceId", sourceId,
                            "sourceVersion", sourceVersion,
                            "chunkKey", chunk.chunkKey(),
                            "chunkerVersion", chunkerVersion,
                            "contentHash", chunk.contentHash()
                    );
                    return new Document(id, chunk.text(), metadata);
                })
                .toList();

        if (!documents.isEmpty()) {
            vectorStore.add(documents);
        }
    }
}

record ChunkInput(
        String stableId,
        String chunkKey,
        String text,
        String contentHash
) {
}
~~~

Trong ví dụ:

- ID của Document là định danh ổn định của chunk.
- **sourceId** liên kết chunk với tài liệu gốc.
- **sourceVersion** ghi nhận phiên bản nguồn đã được xử lý.
- **chunkKey** và **chunkerVersion** cho biết cách xác định đoạn.
- **contentHash** giúp phát hiện nội dung đã thay đổi.
- **tenantId** hỗ trợ lọc phạm vi dữ liệu theo tenant.

Tên metadata và kiểu dữ liệu cần thống nhất với adapter vector store. Nếu dùng metadata filter, cần kiểm tra khả năng hỗ trợ kiểu dữ liệu và cú pháp biểu thức của backend. Filter theo tenant phải được tạo từ ngữ cảnh xác thực ở phía máy chủ, không nhận giá trị tùy ý từ người dùng.

## 7. Đồng bộ tài liệu: thêm, cập nhật và xóa chunk

Định danh ổn định chỉ phát huy tác dụng khi pipeline quản lý được tập ID hiện tại của mỗi tài liệu. Một cách làm là lưu manifest ingestion trong cơ sở dữ liệu nghiệp vụ.

Manifest có thể lưu:

| Trường | Ý nghĩa |
|---|---|
| sourceId | ID tài liệu gốc |
| sourceVersion | Phiên bản hoặc ETag của nguồn |
| chunkerVersion | Phiên bản thuật toán chia chunk |
| chunkId | ID của từng chunk đã tạo |
| contentHash | Hash nội dung chunk |
| embeddingProfile | Model và cấu hình tạo embeddings |
| status | Trạng thái xử lý |
| processedAt | Thời điểm xử lý thành công |

### 7.1. Tạo mới tài liệu

Khi một tài liệu xuất hiện lần đầu, pipeline tạo source ID, chia nội dung thành chunk, tạo chunk ID, tạo embeddings và lưu Document. Sau khi ghi thành công, ứng dụng cập nhật manifest để biết tài liệu đang có những chunk nào.

Nên lưu manifest sau khi xác nhận thao tác ghi vector thành công hoặc dùng quy trình đồng bộ có thể phục hồi nếu một trong hai hệ thống gặp lỗi. Nếu cập nhật manifest trước khi vector store ghi thành công, hệ thống có thể tin rằng chunk đã tồn tại dù dữ liệu thực tế chưa được lưu.

### 7.2. Nhập lại tài liệu không đổi

Khi nguồn được quét lại, ứng dụng tạo lại danh sách chunk ID và content hash rồi so sánh với manifest:

- ID và hash không đổi: chunk không cần tạo lại embedding.
- ID giữ nguyên nhưng hash đổi: cùng chunk logic đã thay đổi nội dung; cần cập nhật vector và metadata.
- ID mới: chunk mới được thêm.
- ID cũ không còn trong danh sách mới: chunk đã bị loại bỏ và cần xóa khỏi vector store.

Nếu nguồn có version hoặc ETag đáng tin cậy, ứng dụng có thể bỏ qua bước tải và xử lý nội dung khi version chưa thay đổi. Đây là cách giảm chi phí trích xuất, chunking và embedding.

### 7.3. Cập nhật chunk đã tồn tại

Khi ID giữ nguyên nhưng nội dung thay đổi, ứng dụng cần cập nhật bản ghi tương ứng. Không nên giả định **VectorStore.add(...)** luôn có semantics upsert giống nhau ở mọi adapter. Một số backend có thể ghi đè theo ID, trong khi backend khác có thể báo trùng hoặc có hành vi riêng.

Hãy kiểm tra adapter đang dùng:

- Nếu có thao tác upsert được hỗ trợ, dùng thao tác đó để thay nội dung, metadata và vector.
- Nếu chỉ có add và delete, có thể xóa ID cũ rồi thêm Document mới theo ID đó, nhưng cần tính đến khoảng thời gian bản ghi chưa tồn tại và lỗi giữa hai thao tác.
- Với yêu cầu sẵn sàng cao, cân nhắc ghi sang một generation/index mới rồi chuyển alias hoặc tuyến truy vấn sau khi hoàn tất, nếu backend hỗ trợ.

Khi thay đổi model embeddings, cần xử lý tương thích không gian vector. Nếu model mới không tương thích với vector cũ, không ghi đè từng phần vào cùng index đang phục vụ truy vấn nếu điều đó làm trộn hai không gian vector. Có thể xây dựng index mới, tái tạo embeddings toàn bộ phạm vi rồi chuyển truy vấn sang index mới.

### 7.4. Xóa chunk không còn tồn tại

Sau khi tạo danh sách chunk mới, ứng dụng so sánh với manifest cũ. Các ID cũ không còn xuất hiện phải được xóa khỏi vector store và manifest. Nếu chỉ thêm chunk mới mà không xóa chunk cũ, kết quả tìm kiếm sẽ tiếp tục chứa nội dung đã bị loại khỏi nguồn.

Spring AI cung cấp thao tác xóa theo danh sách ID ở abstraction **VectorStore**. Cách gọi phổ biến là:

~~~java
vectorStore.delete(List.of(chunkId));
~~~

Khả năng và giới hạn xóa theo ID cần được kiểm tra với adapter cụ thể. Với tài liệu có nhiều chunk, ứng dụng nên xóa theo batch phù hợp với giới hạn backend.

### 7.5. Xóa toàn bộ tài liệu gốc

Khi một tài liệu bị xóa hoặc thu hồi, ứng dụng tra manifest theo source ID để lấy tất cả chunk ID, sau đó xóa các vector tương ứng. Việc xóa cần bao gồm cả những phiên bản hoặc generation còn được lưu nếu chính sách yêu cầu loại bỏ hoàn toàn dữ liệu.

Không nên xây dựng ID chunk bằng cách đoán lại thuật toán tại thời điểm xóa. Manifest lưu danh sách ID đã ghi là nguồn đối chiếu đáng tin cậy hơn, nhất là khi thuật toán chunking đã được nâng cấp.

## 8. Tính nhất quán và khả năng chạy lại pipeline

Vector store và cơ sở dữ liệu manifest thường là hai hệ thống lưu trữ riêng. Một thao tác ghi có thể thành công ở vector store nhưng thất bại khi cập nhật manifest, hoặc ngược lại. Do đó, ingestion cần có trạng thái và khả năng phục hồi.

Một quy trình thực tế có thể dùng các trạng thái:

**DISCOVERED → PROCESSING → VECTOR_WRITTEN → MANIFEST_COMMITTED**

Nếu tác vụ lỗi giữa chừng, worker có thể đọc trạng thái để tiếp tục hoặc chạy lại. ID ổn định giúp lần chạy lại nhận diện các bản ghi đích. Tuy nhiên, tính idempotent còn phụ thuộc semantics ghi của adapter và cách ứng dụng điều phối update/delete.

Các nguyên tắc hữu ích:

- Lưu trạng thái xử lý và version nguồn.
- Dùng retry có giới hạn và backoff cho lỗi tạm thời.
- Lưu danh sách ID dự kiến ghi và ID đã ghi để phục hồi.
- Chỉ đánh dấu hoàn tất sau khi vector store và manifest đạt trạng thái nhất quán theo quy trình.
- Dùng outbox hoặc hàng đợi sự kiện nếu cần bảo đảm cập nhật giữa nhiều hệ thống.
- Có tác vụ reconciliation định kỳ để phát hiện chunk mồ côi hoặc manifest thiếu dữ liệu.

Với tài liệu lớn, nên xử lý theo batch và lưu tiến độ. Nếu một batch thất bại, ứng dụng có thể tiếp tục từ phần chưa hoàn tất mà không tạo ra nhiều bản sao.

## 9. Kiểm thử định danh và vòng đời chunk

Định danh ổn định nên được kiểm tra bằng các tình huống cụ thể:

| Tình huống | Kết quả mong đợi |
|---|---|
| Nạp lại cùng tài liệu, cùng phiên bản | Tạo lại cùng source ID và chunk ID |
| Chạy pipeline hai lần | Không phát sinh bản ghi trùng |
| Sửa nội dung trong một chunk | ID logic được giữ theo chiến lược đã chọn; content hash thay đổi |
| Thêm một chunk mới | Chỉ thêm ID mới |
| Xóa một đoạn khỏi nguồn | Xóa đúng chunk ID cũ không còn được tham chiếu |
| Đổi tenant hoặc nguồn hệ thống | ID thuộc namespace khác |
| Thay chunker version | Có thể nhận diện generation chunk mới và dọn generation cũ |
| Thay model embeddings | Tạo lại vector và giữ index/model tương thích |
| Xóa tài liệu nguồn | Tất cả chunk thuộc tài liệu được xóa theo manifest |
| Chạy lại sau lỗi giữa chừng | Quy trình tiếp tục mà không tạo dữ liệu trùng |

Ngoài kiểm thử logic tạo ID, cần kiểm tra hành vi thực tế của adapter khi thêm cùng một ID hai lần, xóa ID không tồn tại, cập nhật metadata và xóa theo batch. Đây là những khác biệt có thể ảnh hưởng trực tiếp đến tính idempotent.

## 10. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Vector bị nhân đôi sau mỗi lần import | Tạo UUID mới cho mọi lần chạy | Tạo ID xác định từ source key và chunk key |
| Sửa một đoạn nhưng nhiều chunk bị thay ID | ID chỉ dựa trên vị trí hoặc thứ tự | Dùng anchor cấu trúc và lưu content hash riêng |
| Hai chunk khác nhau có cùng ID | Hash chỉ dựa trên nội dung | Thêm document ID và khóa vị trí/cấu trúc |
| Không xóa được dữ liệu cũ | Không lưu manifest chunk ID hoặc manifest đã lệch | Duy trì danh sách ID đã ghi và reconciliation |
| Add cùng ID gây lỗi trùng khóa | Adapter không hỗ trợ upsert theo cách giả định | Kiểm tra semantics adapter và dùng quy trình update phù hợp |
| Tìm kiếm trả về nội dung đã xóa | Pipeline chỉ thêm dữ liệu mới mà không xóa chunk cũ | So sánh tập ID cũ/mới và xóa ID lỗi thời |
| ID thay đổi sau khi đổi tiêu đề | Dùng tiêu đề làm khóa chính | Dùng external ID ổn định của nguồn |
| Lộ thông tin trong ID | Đưa email, tên hoặc mã nhạy cảm vào ID | Dùng opaque ID và không coi hash là mã hóa |
| Vector mới không tương thích vector cũ | Trộn model hoặc số chiều khác nhau trong cùng index | Quản lý embedding profile và generation index |

## 11. Nguyên tắc triển khai

Khi thiết kế định danh cho tài liệu và chunk trong ứng dụng Spring AI, nên:

- Lấy ID tài liệu từ khóa ổn định của hệ thống nguồn hoặc lưu UUID được cấp một lần.
- Namespace ID theo tenant và hệ thống nguồn.
- Tạo chunk ID từ document ID cùng khóa cấu trúc ổn định và phiên bản chunker.
- Lưu content hash riêng để nhận diện thay đổi nội dung.
- Lưu source version, chunker version và embedding profile trong manifest hoặc metadata.
- Cấp ID tường minh cho Document trước khi thêm vào VectorStore.
- Không giả định add là upsert; kiểm tra hành vi của adapter cụ thể.
- Duy trì manifest để cập nhật, xóa và phục hồi ingestion.
- Kiểm thử chạy lại, thay đổi nội dung, xóa nguồn và thay model.
- Không đưa thông tin bí mật hoặc dữ liệu cá nhân vào ID.

## 12. Kết luận

Định danh ổn định là nền tảng để quản lý vòng đời dữ liệu trong hệ thống embeddings và vector store. Tài liệu gốc cần một ID dựa trên danh tính ổn định của nguồn; mỗi chunk cần một ID riêng dựa trên tài liệu gốc và khóa cấu trúc hoặc vị trí được kiểm soát.

Chiến lược ID lai thường hữu ích: giữ chunk ID theo danh tính logic, lưu content hash để phát hiện thay đổi, và theo dõi source version, chunker version cùng embedding profile. Trong Spring AI, ứng dụng gắn ID và metadata vào **Document**, sau đó dùng **VectorStore** để thêm, tìm kiếm và xóa theo ID.

Khi kết hợp định danh ổn định với manifest, cơ chế đồng bộ có thể chạy lại và quy trình xóa/cập nhật rõ ràng, hệ thống tránh được bản ghi trùng, hạn chế nội dung lỗi thời và kiểm soát chi phí embedding tốt hơn.
