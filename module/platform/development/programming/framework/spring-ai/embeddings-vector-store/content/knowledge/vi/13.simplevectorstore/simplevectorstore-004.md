# Lưu và nạp dữ liệu JSON bằng save và load

SimpleVectorStore là vector store đơn giản của Spring AI, lưu các document và embedding trong bộ nhớ của tiến trình ứng dụng. Nó phù hợp để học API, chạy thử semantic search hoặc làm dữ liệu mẫu cho một ứng dụng nhỏ. Để giữ dữ liệu sau khi ứng dụng khởi động lại, có thể ghi snapshot ra file JSON bằng phương thức save(File) và khôi phục bằng load(File).

Hai thao tác này tạo một cơ chế lưu/khôi phục ở mức file. Chúng không biến SimpleVectorStore thành database nhiều người dùng hoặc một dịch vụ lưu trữ phân tán. Ứng dụng vẫn giữ dữ liệu trong RAM khi chạy; file JSON là snapshot được ghi và nạp theo quy trình của ứng dụng.

## 1. Luồng hoạt động

```mermaid
flowchart TD
    A[Khởi động ứng dụng] --> B{Snapshot JSON tồn tại?}
    B -- Có --> C[SimpleVectorStore.load]
    B -- Không --> D[Khởi tạo store rỗng]
    C --> E[Store sẵn sàng tìm kiếm]
    D --> E
    E --> F[Nhận Document mới]
    F --> G[EmbeddingModel tạo vector]
    G --> H[SimpleVectorStore lưu trong RAM]
    H --> I[SimpleVectorStore.save]
    I --> J[(Snapshot JSON)]
    E --> K[similaritySearch]
    K --> L[EmbeddingModel tạo vector câu hỏi]
    L --> M[So sánh với vector trong RAM]
    M --> N[Document phù hợp]
```

Luồng nạp và lưu có thể tóm tắt như sau:

- **Nạp:** ứng dụng tạo SimpleVectorStore với EmbeddingModel, sau đó gọi load(file) nếu snapshot tồn tại.
- **Thêm:** gọi add(documents). Store sử dụng embedding model để tạo vector cho các document rồi giữ chúng trong bộ nhớ.
- **Tìm kiếm:** gọi similaritySearch(request). Store tạo embedding cho câu hỏi và tìm các document gần nhất.
- **Lưu:** gọi save(file) để ghi trạng thái hiện tại của store ra JSON.

Cần nạp snapshot trước khi nhận truy vấn của người dùng. Nếu ứng dụng mở endpoint tìm kiếm trước khi load hoàn tất, request đầu tiên có thể thấy store rỗng hoặc dữ liệu chưa đầy đủ.

## 2. Tạo SimpleVectorStore với EmbeddingModel

SimpleVectorStore cần một EmbeddingModel để chuyển văn bản thành vector. Trong ứng dụng Spring Boot, có thể khai báo bean như sau:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class VectorStoreConfig {

    @Bean
    SimpleVectorStore simpleVectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }
}
```

Spring AI cung cấp EmbeddingModel thông qua starter/provider mà ứng dụng đã cấu hình. Model cần hoạt động trước khi nạp tài liệu mới hoặc tìm kiếm câu hỏi. Nếu dùng provider từ xa, các thao tác thêm và tìm kiếm có thể phát sinh lời gọi mạng và chi phí embedding.

Một cấu hình ứng dụng có thể khai báo đường dẫn snapshot:

```yaml
app:
  vector-store:
    file: ./data/simple-vector-store.json
```

Đường dẫn tương đối được tính từ working directory của tiến trình Java. Với môi trường triển khai, nên dùng cấu hình bên ngoài để chỉ định vị trí lưu trữ rõ ràng; không giả định working directory luôn là thư mục dự án.

## 3. Thêm Document và lưu JSON

Ví dụ sau tạo hai document có metadata, thêm vào store rồi ghi snapshot:

```java
import java.io.File;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeStoreService {

    private final SimpleVectorStore vectorStore;
    private final File snapshotFile;

    public KnowledgeStoreService(
            SimpleVectorStore vectorStore,
            VectorStoreProperties properties) {
        this.vectorStore = vectorStore;
        this.snapshotFile = new File(properties.file());
    }

    public void addSampleDocuments() {
        List<Document> documents = List.of(
            new Document(
                "Spring AI cung cấp EmbeddingModel để biến văn bản thành vector.",
                Map.of(
                    "sourceId", "spring-ai-intro",
                    "category", "framework",
                    "language", "vi"
                )
            ),
            new Document(
                "VectorStore lưu document và hỗ trợ tìm kiếm theo độ tương đồng.",
                Map.of(
                    "sourceId", "vector-store-guide",
                    "category", "vector-search",
                    "language", "vi"
                )
            )
        );

        vectorStore.add(documents);
        vectorStore.save(snapshotFile);
    }
}
```

VectorStoreProperties là class cấu hình do ứng dụng định nghĩa để đọc app.vector-store.file; ví dụ không phụ thuộc vào một class properties có sẵn của Spring AI. Có thể thay bằng @Value hoặc inject Path theo cách dự án đang tổ chức cấu hình.

Trình tự trong phương thức rất quan trọng:

1. Tạo Document với nội dung và metadata.
2. Gọi vectorStore.add(documents) để tạo embedding và lưu các document vào store.
3. Gọi vectorStore.save(snapshotFile) để ghi snapshot sau khi thêm thành công.

Nếu chỉ gọi add mà không gọi save, dữ liệu mới chỉ tồn tại trong bộ nhớ của tiến trình. Khi ứng dụng dừng, những thay đổi chưa được snapshot sẽ mất.

Trong ứng dụng thực tế, không nhất thiết phải lưu sau mỗi request. Có thể lưu sau một batch ingestion, theo lịch snapshot hoặc sau một thao tác quản trị. Chính sách lưu cần cân bằng độ mới của snapshot với chi phí ghi file.

## 4. Tạo thư mục trước khi lưu

SimpleVectorStore.save(File) nhận một file đích. Thư mục cha cần tồn tại và tiến trình Java phải có quyền ghi. Có thể tạo thư mục trước khi gọi save:

```java
import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public void saveSnapshot(SimpleVectorStore vectorStore, Path snapshotPath)
        throws IOException {

    Path parent = snapshotPath.toAbsolutePath().getParent();
    if (parent != null) {
        Files.createDirectories(parent);
    }

    File file = snapshotPath.toFile();
    vectorStore.save(file);
}
```

Nếu đường dẫn là ./data/simple-vector-store.json, ví dụ sẽ tạo thư mục data khi chưa tồn tại. Không tạo thư mục từ một đường dẫn do client gửi trực tiếp; đường dẫn snapshot nên đến từ cấu hình server đã được kiểm soát.

save có thể báo lỗi runtime tùy phiên bản implementation nếu không thể ghi file. Hãy ghi log mã lỗi và đường dẫn đã cấu hình ở mức phù hợp, nhưng không log nội dung document hoặc metadata nhạy cảm.

## 5. Nạp snapshot khi ứng dụng khởi động

Để khôi phục dữ liệu trước khi ứng dụng nhận request, có thể dùng ApplicationRunner:

```java
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class VectorStoreStartupLoader implements ApplicationRunner {

    private final SimpleVectorStore vectorStore;
    private final VectorStoreProperties properties;

    public VectorStoreStartupLoader(
            SimpleVectorStore vectorStore,
            VectorStoreProperties properties) {
        this.vectorStore = vectorStore;
        this.properties = properties;
    }

    @Override
    public void run(ApplicationArguments args) throws Exception {
        Path snapshotPath = Path.of(properties.file());

        if (Files.exists(snapshotPath)) {
            vectorStore.load(snapshotPath.toFile());
        }
    }
}
```

ApplicationRunner chạy trong giai đoạn khởi động Spring Boot. Nếu file tồn tại, load đọc snapshot vào store đã được tạo. Nếu file chưa tồn tại, ví dụ để store ở trạng thái rỗng để ứng dụng có thể nạp dữ liệu ban đầu.

Cách xử lý khi thiếu file là quyết định nghiệp vụ. Với demo hoặc môi trường mới, khởi tạo store rỗng có thể phù hợp. Với hệ thống mà snapshot là bắt buộc, nên fail startup hoặc đánh dấu ứng dụng chưa sẵn sàng thay vì âm thầm phục vụ tìm kiếm trên dữ liệu rỗng.

Chỉ gọi load một lần trong quá trình khởi tạo store. Không gọi lặp lại trên mỗi request. Việc nạp nhiều lần vào một store đang hoạt động có thể tạo trạng thái khó dự đoán tùy cách implementation xử lý ID trùng và dữ liệu hiện có.

## 6. Tìm kiếm sau khi load

Sau khi nạp snapshot, có thể dùng cùng API semantic search:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.SimpleVectorStore;

public List<Document> search(
        SimpleVectorStore vectorStore,
        String query) {

    SearchRequest request = SearchRequest.builder()
        .query(query)
        .topK(5)
        .build();

    return vectorStore.similaritySearch(request);
}
```

Ví dụ câu hỏi có thể là “Thành phần nào chuyển văn bản thành vector trong Spring AI?”. Store tạo embedding cho câu hỏi rồi so sánh với các vector đã được nạp. Kết quả là các Document phù hợp, bao gồm nội dung và metadata đã lưu.

load khôi phục các vector đã được snapshot; thông thường không cần tạo lại embedding cho toàn bộ document chỉ để nạp file. Tuy vậy, câu hỏi vẫn cần embedding mới khi thực hiện semantic search. Vì thế EmbeddingModel phải sẵn sàng sau khi khôi phục snapshot.

## 7. JSON snapshot lưu những gì?

Snapshot là biểu diễn dữ liệu nội bộ mà SimpleVectorStore dùng để khôi phục trạng thái. Tùy phiên bản implementation, nội dung thường bao gồm thông tin định danh document, văn bản, metadata và vector embedding tương ứng.

Có thể hình dung dữ liệu logic của một bản ghi như sau:

```json
{
  "id": "chunk-001",
  "content": "Spring AI cung cấp EmbeddingModel để biến văn bản thành vector.",
  "metadata": {
    "sourceId": "spring-ai-intro",
    "category": "framework",
    "language": "vi"
  },
  "embedding": [0.012, -0.034, 0.056]
}
```

Đây là JSON minh họa cấu trúc logic, không phải cam kết về schema file của mọi phiên bản Spring AI. Không nên tự chỉnh sửa snapshot bằng tay hoặc coi nó là định dạng trao đổi dữ liệu ổn định giữa các hệ thống. Hãy dùng save và load của cùng implementation để ghi và khôi phục.

File JSON có thể lớn vì vector embedding chứa nhiều số thực cho mỗi document. Dung lượng phụ thuộc số chunk, số chiều vector, độ dài nội dung và metadata. Khi số lượng document tăng, việc serialize, ghi file, đọc file và giữ toàn bộ vector trong RAM sẽ tốn thời gian và bộ nhớ.

## 8. Lưu snapshot an toàn hơn bằng file tạm

Nếu tiến trình bị dừng giữa lúc ghi trực tiếp vào file snapshot, file có thể bị ghi dở hoặc hỏng. Một cách giảm rủi ro là ghi ra file tạm trong cùng thư mục, sau đó đổi tên file tạm thành file chính khi ghi hoàn tất:

```java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public void saveSnapshotSafely(
        SimpleVectorStore vectorStore,
        Path target) throws IOException {

    Path absoluteTarget = target.toAbsolutePath();
    Path parent = absoluteTarget.getParent();

    if (parent != null) {
        Files.createDirectories(parent);
    }

    Path temporary = absoluteTarget.resolveSibling(
        absoluteTarget.getFileName() + ".tmp"
    );

    vectorStore.save(temporary.toFile());

    try {
        Files.move(
            temporary,
            absoluteTarget,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    }
    catch (AtomicMoveNotSupportedException exception) {
        Files.move(
            temporary,
            absoluteTarget,
            StandardCopyOption.REPLACE_EXISTING
        );
    }
}
```

Cách làm này giúp file đích tiếp tục giữ snapshot cũ cho đến khi file tạm được ghi xong và thay thế. ATOMIC_MOVE phụ thuộc filesystem; nếu không hỗ trợ, ví dụ dùng thao tác replace thông thường. Nên đặt file tạm cùng filesystem với file đích để tăng khả năng đổi tên nguyên tử.

File tạm còn sót lại sau sự cố không nên được tự động xem là snapshot hợp lệ. Khi khởi động, chỉ nạp file chính đã được công bố; có thể ghi log hoặc dọn file tạm theo chính sách vận hành.

Đổi tên nguyên tử không giải quyết việc nhiều luồng cùng sửa store trong lúc snapshot. Nếu ứng dụng có ingestion đồng thời, cần phối hợp thao tác add/update/delete và save bằng cùng cơ chế đồng bộ hoặc tạo snapshot ở một thời điểm nhất quán. Không giả định save tự khóa toàn bộ thay đổi của ứng dụng.

## 9. Khi nào nên gọi save?

Có nhiều chiến lược snapshot:

| Chiến lược | Cách hoạt động | Đánh đổi |
|---|---|---|
| Sau mỗi lần add | Ghi snapshot ngay sau mỗi thao tác thêm | Dữ liệu ít bị mất nhưng ghi file thường xuyên |
| Sau mỗi batch ingestion | Ghi một lần khi hoàn tất batch | Cân bằng giữa độ mới và overhead |
| Theo lịch | Snapshot sau một khoảng thời gian | Có thể mất các thay đổi sau snapshot gần nhất |
| Theo sự kiện quản trị | Lưu khi người vận hành yêu cầu | Dễ kiểm soát nhưng phụ thuộc thao tác thủ công |
| Khi shutdown | Ghi snapshot khi ứng dụng dừng có trật tự | Không bảo vệ được khi máy hoặc tiến trình bị crash đột ngột |

Với demo, lưu sau khi thêm một nhóm document là đủ. Với ứng dụng có thay đổi thường xuyên, nên xác định rõ mức mất dữ liệu chấp nhận được và có cơ chế snapshot định kỳ cùng backup. Không dựa duy nhất vào hook shutdown vì quá trình dừng có thể bị kill hoặc mất điện.

## 10. Tương thích giữa snapshot và EmbeddingModel

File snapshot lưu vector đã tạo. Khi khôi phục, ứng dụng vẫn cần một EmbeddingModel để tạo vector cho câu hỏi mới. Model dùng lúc truy vấn phải tương thích với model đã tạo vector trong snapshot.

Nếu thay model, thay số chiều embedding hoặc thay cách tiền xử lý văn bản, vector câu hỏi mới có thể không còn nằm trong cùng không gian với vector đã lưu. Khi đó semantic search có thể lỗi do sai số chiều hoặc trả kết quả kém chính xác dù load thành công.

Nên quản lý một manifest riêng bên cạnh snapshot, ghi nhận tối thiểu:

- Tên provider và model embedding.
- Phiên bản hoặc cấu hình model liên quan.
- Số chiều vector.
- Phiên bản schema metadata.
- Phiên bản quy tắc chunking và tiền xử lý.
- Thời điểm snapshot và phiên bản nguồn dữ liệu.

Manifest là metadata vận hành do ứng dụng quản lý; không giả định SimpleVectorStore tự lưu đầy đủ các cấu hình này trong JSON. Trước khi load, có thể đối chiếu manifest với cấu hình hiện tại. Nếu không tương thích, yêu cầu tái tạo embedding hoặc nạp snapshot phù hợp.

## 11. Xử lý file thiếu, rỗng hoặc hỏng

Các trường hợp cần được phân biệt:

| Trường hợp | Cách xử lý |
|---|---|
| Snapshot chưa tồn tại | Khởi tạo store rỗng nếu môi trường cho phép; nếu dữ liệu bắt buộc, fail startup |
| File tồn tại nhưng rỗng | Báo lỗi snapshot và không đánh dấu store đã khôi phục |
| JSON bị cắt hoặc sai cấu trúc | Cách ly file, khôi phục backup hoặc tạo lại snapshot |
| Không có quyền đọc | Kiểm tra owner, permission và mount của volume |
| Không có quyền ghi | Kiểm tra thư mục cha, quota và filesystem |
| Snapshot quá lớn | Đánh giá lại việc dùng SimpleVectorStore; cân nhắc vector database |
| Model không tương thích | Kiểm tra manifest, model và dimensions; tái embedding nếu cần |

Không nên bắt mọi exception rồi bỏ qua để ứng dụng tiếp tục như thể đã khôi phục thành công. Nếu snapshot bắt buộc, trạng thái sẵn sàng của ứng dụng phải phản ánh lỗi load. Nếu snapshot tùy chọn, ghi nhận rõ store đang chạy ở chế độ rỗng để tránh nhầm lẫn khi tìm kiếm không có kết quả.

Khi file JSON bị hỏng, không chỉnh sửa thủ công các vector hoặc metadata để “vá” file nếu chưa hiểu schema. Ưu tiên bản backup hợp lệ hoặc tái tạo từ tài liệu nguồn.

## 12. Bảo mật và quyền truy cập file

Snapshot JSON có thể chứa nội dung tài liệu, metadata, ID và vector. Người có quyền đọc file có thể tiếp cận dữ liệu đã nạp vào ứng dụng. Vì vậy:

- Lưu snapshot trong thư mục dữ liệu riêng, không đặt trong thư mục public của web server.
- Giới hạn quyền đọc/ghi cho tài khoản chạy ứng dụng.
- Không commit snapshot chứa dữ liệu thật vào Git.
- Mã hóa volume hoặc file nếu dữ liệu và chính sách bảo mật yêu cầu.
- Không ghi nội dung JSON hoặc metadata nhạy cảm vào log.
- Backup và xóa snapshot theo cùng chính sách lưu giữ dữ liệu nguồn.
- Khi xóa một tài liệu khỏi hệ thống, cập nhật store và tạo snapshot mới; file backup cũ cũng phải tuân theo thời hạn lưu giữ.

Nếu snapshot được chia sẻ giữa các môi trường, cần kiểm tra tenant, quyền truy cập và model tương thích trước khi nạp. Không dùng file snapshot của môi trường production trong môi trường dev nếu chưa có phê duyệt và biện pháp bảo vệ dữ liệu phù hợp.

## 13. Giới hạn của SimpleVectorStore

SimpleVectorStore rất hữu ích để học và chạy thử, nhưng cần hiểu giới hạn trước khi dùng lâu dài:

- Dữ liệu hoạt động trong bộ nhớ của một tiến trình; mỗi instance ứng dụng có thể có trạng thái riêng.
- JSON snapshot là cơ chế lưu/khôi phục, không phải database có transaction và truy cập đồng thời nhiều instance.
- Toàn bộ vector phải được nạp vào RAM; bộ nhớ tăng theo số chunk và số chiều embedding.
- Không có đầy đủ năng lực quản trị, phân vùng, replication, backup và index chuyên dụng như vector database.
- Nhiều tiến trình cùng ghi một file snapshot có thể ghi đè hoặc tạo trạng thái không nhất quán nếu không có cơ chế điều phối.
- Không nên xem JSON nội bộ là định dạng export/import ổn định giữa phiên bản hoặc giữa các loại vector store.

Khi dữ liệu tăng, nhiều người dùng hoặc nhiều instance cần chia sẻ trạng thái, nên chuyển sang vector database như PGvector. Khi đó database quản lý dữ liệu bền vững và truy cập đồng thời; ứng dụng không cần tự điều phối một file JSON snapshot chung.

## 14. Quy trình thực hành hoàn chỉnh

Một trình tự thử nghiệm đơn giản:

1. Cấu hình EmbeddingModel và tạo bean SimpleVectorStore.
2. Chọn một đường dẫn file snapshot trong thư mục dữ liệu của ứng dụng.
3. Khi khởi động, nếu file tồn tại thì gọi load; nếu chưa tồn tại thì tạo store rỗng theo chính sách môi trường.
4. Tạo một vài Document với nội dung và metadata.
5. Gọi add(documents).
6. Gọi save(file) để ghi snapshot.
7. Dừng và khởi động lại ứng dụng.
8. Xác nhận startup loader gọi load(file) thành công.
9. Thực hiện similaritySearch với câu hỏi có cách diễn đạt khác văn bản nguồn.
10. Xác nhận kết quả có nội dung và metadata mong đợi.

Có thể kiểm tra thêm bằng cách lưu snapshot sau lần nạp đầu, sau đó chạy tìm kiếm trước và sau khi restart. Kết quả semantic có thể khác thứ tự đôi chút nếu cấu hình model hoặc dữ liệu thay đổi; mục tiêu của bài thực hành là xác nhận document đã được khôi phục và có thể truy xuất.

## 15. Kiểm thử save/load

Một số trường hợp kiểm thử hữu ích:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Store rỗng được lưu | Có snapshot hợp lệ theo implementation |
| Thêm document rồi save | Snapshot chứa trạng thái mới |
| Tạo store mới rồi load | Có thể tìm lại document đã lưu |
| Metadata có nhiều kiểu scalar | Giá trị được khôi phục theo khả năng serialize của adapter |
| File không tồn tại | Ứng dụng xử lý theo chính sách empty store hoặc fail startup |
| File JSON hỏng | Load thất bại rõ ràng và không báo khôi phục thành công |
| Ghi file khi thư mục cha chưa có | Ứng dụng tạo thư mục trước khi save |
| Model/dimensions thay đổi | Kiểm tra manifest và chặn truy vấn không tương thích |
| Hai tác vụ cùng snapshot | Cơ chế đồng bộ ngăn ghi đè hoặc snapshot không nhất quán |

Kiểm thử integration nên dùng một thư mục tạm và embedding model giả lập hoặc cấu hình test phù hợp để tránh gọi provider bên ngoài không cần thiết. Sau khi load, kiểm tra cả nội dung, metadata và khả năng semantic search.

## 16. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Khởi động lại thì mất document mới | Đã gọi add nhưng chưa save | Lưu snapshot sau batch hoặc theo chính sách đã chọn |
| load không tìm thấy file | Sai working directory hoặc mount path | Dùng đường dẫn cấu hình rõ ràng và kiểm tra file tồn tại |
| Không ghi được JSON | Thư mục cha chưa có hoặc thiếu quyền | Tạo thư mục và cấp quyền phù hợp |
| JSON bị hỏng sau khi ứng dụng dừng | Tiến trình bị dừng trong lúc ghi file | Ghi file tạm, thay thế snapshot sau khi ghi xong và giữ backup |
| Search trả kết quả kém sau khi đổi model | Vector cũ và query vector thuộc không gian khác nhau | Tái embedding toàn bộ dữ liệu với model tương thích |
| Load thành công nhưng search lỗi chiều vector | Dimensions trong snapshot và model hiện tại không khớp | Đối chiếu manifest và tái tạo snapshot |
| Nhiều instance có dữ liệu khác nhau | Mỗi tiến trình có SimpleVectorStore trong RAM riêng | Dùng vector database dùng chung |
| Snapshot ghi đè thay đổi mới | Nhiều writer cùng lưu file hoặc snapshot từ state cũ | Điều phối một writer và đồng bộ các thao tác thay đổi |

## 17. Ghi nhớ

- SimpleVectorStore lưu dữ liệu trong RAM; save(File) ghi snapshot JSON và load(File) khôi phục snapshot.
- Tạo store với EmbeddingModel tương thích trước khi nạp và truy vấn.
- Gọi save sau khi thêm hoặc thay đổi dữ liệu nếu muốn giữ thay đổi qua lần restart.
- Nạp snapshot một lần trong giai đoạn khởi động, trước khi nhận truy vấn.
- Tạo thư mục, kiểm tra quyền file và cân nhắc ghi file tạm trước khi thay thế snapshot chính.
- Quản lý model, dimensions, chunking và metadata schema cùng snapshot bằng manifest của ứng dụng.
- Bảo vệ JSON như dữ liệu tài liệu thật vì file có thể chứa nội dung và metadata nhạy cảm.
- Chuyển sang vector database khi cần lưu trữ bền vững, chia sẻ nhiều instance, truy cập đồng thời và mở rộng dữ liệu.

Khi hiểu đúng save và load, bạn có thể dùng SimpleVectorStore để thử nghiệm trọn luồng thêm, lưu, khôi phục và tìm kiếm ngữ nghĩa trong Spring AI, đồng thời biết khi nào cần chuyển sang một vector database chuyên dụng.
