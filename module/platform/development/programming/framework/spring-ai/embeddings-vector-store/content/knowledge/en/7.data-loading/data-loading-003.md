# Đọc JSON và chọn trường nội dung bằng JsonReader

Trong một ứng dụng Spring AI, dữ liệu JSON cần được chuyển thành `Document` trước khi có thể chia đoạn, tạo embedding và đưa vào `VectorStore`. `JsonReader` là `DocumentReader` có sẵn của Spring AI, giúp đọc JSON từ một Spring `Resource`, chọn các trường cần dùng làm nội dung văn bản và tạo metadata cho từng tài liệu.

Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, cách làm này phù hợp khi nguồn tri thức được lưu dưới dạng mảng JSON hoặc một đối tượng JSON. Ví dụ, một file chứa nhiều bài viết có thể có các trường `id`, `title`, `content`, `category` và `source`. Ta thường muốn `title` cùng `content` trở thành nội dung để embedding, còn `id`, `category` và `source` trở thành metadata để truy vết hoặc lọc kết quả.

## 1. JsonReader chuyển JSON thành Document như thế nào?

`JsonReader` nằm trong package `org.springframework.ai.reader` và nhận một đối tượng Spring `Resource`. Lớp này cung cấp ba constructor chính:

```java
new JsonReader(resource)
new JsonReader(resource, "title", "content")
new JsonReader(resource, jsonMetadataGenerator, "title", "content")
```

- `Resource` xác định file JSON cần đọc, chẳng hạn file trong classpath hoặc file system.
- `jsonKeysToUse` là danh sách các key sẽ được trích xuất làm nội dung của `Document`.
- `JsonMetadataGenerator` là bộ chuyển các trường của từng object JSON thành metadata cho `Document`.

`JsonReader` hỗ trợ JSON array và một JSON object đơn. Mỗi object được chuyển thành một `Document`. Khi chỉ định nhiều key, reader ghép các giá trị của những key đó thành nội dung theo đúng thứ tự key truyền vào constructor. Nếu không truyền `jsonKeysToUse`, reader dùng toàn bộ object làm nội dung.

Vì vậy, cần kiểm tra cấu trúc JSON và tên trường trước khi nạp dữ liệu. Nếu tên key không khớp, nội dung có thể thiếu phần văn bản cần embedding; không nên dựa vào reader để tự suy luận tên trường thay thế.

Kết quả `get()` là `List<Document>`. `JsonReader` cũng triển khai `DocumentReader`, do đó có thể gọi `read()` để nhận danh sách tương tự.

## 2. Chuẩn bị dữ liệu JSON

Giả sử file `src/main/resources/data/knowledge.json` chứa các bài viết như sau:

```json
[
  {
    "id": "policy-001",
    "title": "Cấp quyền truy cập cho nhân viên",
    "content": "Quyền truy cập phải được phê duyệt theo vai trò công việc và nhu cầu sử dụng.",
    "category": "access-control",
    "source": "security-policy"
  },
  {
    "id": "policy-002",
    "title": "Thu hồi quyền khi nhân viên nghỉ việc",
    "content": "Tài khoản và quyền truy cập cần được vô hiệu hóa theo quy trình offboarding.",
    "category": "identity-lifecycle",
    "source": "employee-handbook"
  }
]
```

Trong ví dụ này:

- `title` và `content` mang thông tin cần được tìm kiếm theo ngữ nghĩa.
- `id` định danh bản ghi nguồn.
- `category` cho phép lọc theo nhóm nội dung.
- `source` cho biết tài liệu đến từ nguồn nào.

Việc tách nội dung và metadata giúp vector store embedding phần văn bản có ý nghĩa, trong khi vẫn giữ được thông tin để truy vết và lọc kết quả. Không nên đưa mọi trường kỹ thuật, mã nội bộ hoặc dữ liệu không liên quan vào nội dung embedding nếu chúng không giúp ích cho truy xuất.

## 3. Đọc Resource và chọn trường nội dung

Để đọc file từ classpath, Spring có thể inject `Resource` bằng `@Value`. Ví dụ sau chỉ định `title` và `content` làm nội dung của từng `Document`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.JsonReader;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Component;

@Component
public class KnowledgeJsonReader {

    private final Resource resource;

    public KnowledgeJsonReader(
            @Value("classpath:data/knowledge.json") Resource resource) {
        this.resource = resource;
    }

    public List<Document> readDocuments() {
        JsonReader reader = new JsonReader(resource, "title", "content");
        return reader.get();
    }
}
```

Với dữ liệu mẫu, reader tạo hai `Document`. Nội dung của document đầu tiên có dạng:

```text
Cấp quyền truy cập cho nhân viên
Quyền truy cập phải được phê duyệt theo vai trò công việc và nhu cầu sử dụng.
```

Thứ tự `title`, `content` trong constructor quyết định thứ tự các giá trị được ghép vào nội dung. Nếu muốn thêm một trường vào nội dung, chỉ cần truyền thêm key, ví dụ `new JsonReader(resource, "title", "summary", "content")`. Chỉ nên đưa các trường thực sự có ích cho tìm kiếm vào danh sách này.

Khi JSON có một object đơn thay vì array, `JsonReader` vẫn tạo một danh sách chứa một `Document`. Điều này giúp phần xử lý phía sau luôn làm việc với `List<Document>`.

## 4. Đưa các trường còn lại vào metadata

Chọn trường nội dung không tự động biến mọi trường còn lại thành metadata. Để giữ `id`, `category` và `source`, truyền một `JsonMetadataGenerator` vào constructor. Đây là functional interface với phương thức `generate(Map<String, Object> jsonMap)`.

Ví dụ dưới đây là phiên bản thay thế của `KnowledgeJsonReader` ở phần trước, có thêm bước tạo metadata:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.JsonMetadataGenerator;
import org.springframework.ai.reader.JsonReader;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Component;

@Component
public class KnowledgeJsonReader {

    private final Resource resource;

    public KnowledgeJsonReader(
            @Value("classpath:data/knowledge.json") Resource resource) {
        this.resource = resource;
    }

    public List<Document> readDocuments() {
        JsonMetadataGenerator metadataGenerator = json -> {
            Map<String, Object> metadata = new HashMap<>();

            if (json.get("id") != null) {
                metadata.put("source_id", json.get("id").toString());
            }
            if (json.get("category") != null) {
                metadata.put("category", json.get("category").toString());
            }
            if (json.get("source") != null) {
                metadata.put("source", json.get("source").toString());
            }

            return metadata;
        };

        JsonReader reader = new JsonReader(
            resource,
            metadataGenerator,
            "title",
            "content"
        );

        return reader.get();
    }
}
```

Với document đầu tiên, metadata sẽ có dạng:

```json
{
  "source_id": "policy-001",
  "category": "access-control",
  "source": "security-policy"
}
```

`JsonMetadataGenerator` được gọi cho từng object JSON. Nó nhận map đại diện cho object và trả về map chỉ chứa các trường muốn lưu vào metadata. Dùng `HashMap` và kiểm tra null giúp tránh lỗi `Map.of()` khi một trường tùy chọn không xuất hiện hoặc có giá trị null.

Metadata nên chứa các giá trị có thể lọc và truy vết như mã tài liệu, loại tài liệu, nguồn, tenant hoặc quyền truy cập. Hãy chuẩn hóa kiểu dữ liệu và tên key giữa các bản ghi. Không đưa nội dung dài vào metadata nếu nội dung đó nên được embedding; cũng không dùng metadata do nguồn bên ngoài cung cấp để quyết định quyền truy cập nếu chưa có bước xác thực và kiểm tra tin cậy.

Nếu không cần tùy chỉnh metadata, có thể dùng constructor `new JsonReader(resource, "title", "content")`. Spring AI sẽ sử dụng metadata generator rỗng mặc định.

## 5. Đọc một nhánh JSON lồng nhau bằng JSON Pointer

Không phải JSON nào cũng đặt mảng bản ghi ở cấp cao nhất. Một API có thể trả về cấu trúc như sau:

```json
{
  "dataset": "security-knowledge",
  "generatedAt": "2026-11-28T10:00:00Z",
  "data": {
    "articles": [
      {
        "id": "article-001",
        "title": "Quản lý khóa mã hóa",
        "content": "Khóa mã hóa cần được tạo, lưu trữ, luân chuyển và thu hồi an toàn.",
        "category": "encryption"
      }
    ]
  }
}
```

`JsonReader` có overload `get(String pointer)` để chọn phần tử theo JSON Pointer (RFC 6901). Ví dụ, để đọc mảng `data.articles`:

```java
JsonReader reader = new JsonReader(resource, "title", "content");
List<Document> documents = reader.get("/data/articles");
```

Nếu pointer trỏ đến một object, reader trả về danh sách có một document. Nếu pointer trỏ đến một array, reader tạo một document cho mỗi object trong array đó. Pointer không hợp lệ hoặc không trỏ đến phần tử tồn tại sẽ gây exception; cần kiểm tra cấu trúc đầu vào và xử lý lỗi phù hợp.

Một vài ví dụ JSON Pointer:

| Pointer | Phần tử được chọn |
|---|---|
| `/data/articles` | Mảng bài viết trong ví dụ trên |
| `/data/articles/0` | Object bài viết đầu tiên |
| `/store/books/1` | Object thứ hai trong mảng `books` dưới `store` |

Trong JSON Pointer, dấu `/` phân tách các cấp. Nếu tên key chứa ký tự `~`, thay bằng `~0`; nếu tên key chứa `/`, thay bằng `~1`. Ví dụ, key `a/b` được viết thành `/a~1b` trong pointer. JSON Pointer giúp định vị nhánh dữ liệu; `jsonKeysToUse` vẫn quyết định những trường trực tiếp của từng object được đưa vào nội dung document.

## 6. Kết hợp JsonReader với VectorStore

Sau khi đọc JSON, danh sách `Document` có thể được đưa vào `VectorStore`. Vector store sử dụng `EmbeddingModel` đã cấu hình để tạo vector cho nội dung rồi lưu vector, text và metadata.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeImportService {

    private final KnowledgeJsonReader jsonReader;
    private final VectorStore vectorStore;

    public KnowledgeImportService(
            KnowledgeJsonReader jsonReader,
            VectorStore vectorStore) {
        this.jsonReader = jsonReader;
        this.vectorStore = vectorStore;
    }

    public int importKnowledge() {
        List<Document> documents = jsonReader.readDocuments();
        if (documents.isEmpty()) {
            return 0;
        }

        vectorStore.add(documents);
        return documents.size();
    }
}
```

Ví dụ này thể hiện luồng tối thiểu: đọc JSON, nhận `Document`, sau đó thêm tài liệu vào kho vector. Trong ứng dụng thực tế, nên kiểm tra bản ghi trùng, validate nội dung bắt buộc, ghi nhận phiên bản nguồn và xử lý lỗi theo từng batch trước khi import một tập dữ liệu lớn.

### Chia đoạn trước khi lưu

Một object JSON có thể chứa trường `content` dài. Nếu đưa nguyên văn bản quá dài vào embedding model, request có thể vượt giới hạn token hoặc kết quả truy xuất kém tập trung. Khi đó, có thể áp dụng text splitter sau khi `JsonReader` tạo document:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

List<Document> documents = jsonReader.readDocuments();
List<Document> chunks = TokenTextSplitter.builder()
    .build()
    .apply(documents);

vectorStore.add(chunks);
```

Splitter xử lý phần nội dung thành các chunk phù hợp hơn cho embedding. Metadata của document được giữ để có thể truy vết các chunk về nguồn, nhưng nên kiểm tra hành vi của splitter và vector store trong phiên bản đang dùng. Nếu cần metadata bổ sung như số thứ tự chunk, version hoặc đường dẫn nguồn, hãy bổ sung trước hoặc sau bước chia đoạn theo quy tắc nhất quán.

## 7. Xử lý JSON có chất lượng không đồng đều

Nguồn JSON thực tế có thể chứa trường bị thiếu, giá trị null, nội dung rỗng hoặc kiểu dữ liệu không đồng nhất. Trước khi thêm vào vector store, nên xác định quy tắc kiểm tra dữ liệu.

Ví dụ, chỉ chấp nhận object có ít nhất `title` hoặc `content`:

```java
List<Document> validDocuments = jsonReader.readDocuments().stream()
    .filter(document -> document.getText() != null)
    .filter(document -> !document.getText().isBlank())
    .toList();
```

Đoạn lọc trên chỉ kiểm tra nội dung tổng thể của `Document`. Nếu nghiệp vụ yêu cầu bắt buộc có cả title và content, cần kiểm tra trực tiếp JSON trước khi tạo `Document`, hoặc dùng một bước validate riêng để phát hiện record thiếu trường. Không nên coi chuỗi `"null"`, object rỗng hoặc nội dung chỉ có mã định danh là văn bản tri thức hợp lệ.

Một số lỗi cần xử lý:

| Lỗi hoặc tình huống | Nguyên nhân có thể gặp | Cách xử lý |
|---|---|---|
| Không tìm thấy Resource | Sai đường dẫn classpath hoặc file chưa được đóng gói | Kiểm tra `src/main/resources` và tên file |
| JSON parse thất bại | Thiếu dấu phẩy, dấu ngoặc, encoding hoặc JSON không hợp lệ | Validate JSON trước khi import; ghi log nguồn và vị trí lỗi |
| Document chứa cả object thay vì nội dung mong muốn | Không truyền key hoặc tên key không khớp dữ liệu | Kiểm tra `jsonKeysToUse` và schema nguồn |
| Metadata rỗng | Không truyền generator hoặc generator không trả trường nào | Kiểm tra `JsonMetadataGenerator` và tên field |
| JSON Pointer không tìm thấy phần tử | Pointer sai cấp, sai index hoặc key chưa escape đúng | Kiểm tra cấu trúc JSON và cú pháp RFC 6901 |
| Không thể embedding | Content rỗng, quá dài hoặc provider từ chối request | Validate, chia chunk và xử lý lỗi theo batch |
| Không lưu được vào VectorStore | Metadata không hợp lệ, vector sai số chiều hoặc lỗi kết nối | Kiểm tra metadata type, model dimensions và database |

Nên ghi lại số lượng object đã đọc, số document hợp lệ, số chunk tạo ra, số bản ghi thành công và thất bại. Các thống kê này giúp xác định dữ liệu bị loại ở bước đọc, kiểm tra, chia đoạn hay lưu trữ.

## 8. Kích thước dữ liệu, hiệu năng và an toàn

`JsonReader` sử dụng Jackson và hỗ trợ streaming khi xử lý JSON array trong Spring AI 2.1.0. Tuy vậy, ứng dụng vẫn cần kiểm soát kích thước nguồn, độ dài nội dung từng bản ghi, số `Document` tạo ra và bộ nhớ phát sinh ở các bước chia đoạn, embedding và ghi vector. Với nguồn dữ liệu không giới hạn hoặc cấu trúc đặc biệt, hãy cân nhắc một `DocumentReader` chuyên biệt và xử lý theo batch.

Một số nguyên tắc vận hành:

- Dùng `Resource` từ classpath hoặc đường dẫn do ứng dụng kiểm soát. Tránh khởi tạo reader trực tiếp từ URL do người dùng nhập; việc phân giải resource không được kiểm soát có thể dẫn đến truy cập ngoài ý muốn.
- Giới hạn kích thước file, số object, độ dài trường văn bản và độ sâu cấu trúc trước khi xử lý.
- Chỉ chọn trường nội dung cần thiết. Không embedding access token, thông tin xác thực, dữ liệu cá nhân hoặc trường nội bộ không phục vụ tìm kiếm.
- Kiểm tra metadata trước khi lưu. Không cho phép nguồn JSON tùy ý ghi đè các metadata bảo mật như tenant, owner hoặc ACL nếu chưa xác thực nguồn.
- Xử lý theo batch có giới hạn và có khả năng tiếp tục sau lỗi; tránh nạp lại toàn bộ file khi chỉ một phần nhỏ thất bại.
- Dùng ID nguồn ổn định để hỗ trợ upsert, cập nhật và xóa tài liệu khi nguồn thay đổi. Cơ chế ID và upsert cụ thể phụ thuộc `VectorStore` implementation.
- Lưu thông tin nguồn và phiên bản dữ liệu trong metadata để truy vết kết quả tìm kiếm và tái lập chỉ mục.

## 9. Quy trình áp dụng JsonReader

Khi tích hợp JSON vào pipeline Spring AI, có thể thực hiện theo thứ tự sau:

1. Xác định schema JSON và vị trí object hoặc array chứa bản ghi cần tìm kiếm.
2. Inject một `Resource` an toàn trỏ đến nguồn JSON.
3. Chọn các trường văn bản bằng `jsonKeysToUse`, ví dụ `title` và `content`.
4. Viết `JsonMetadataGenerator` để giữ ID, nguồn, category hoặc các trường dùng cho filter.
5. Dùng `get()` cho cấu trúc ở gốc hoặc `get(pointer)` khi cần chọn một nhánh lồng nhau.
6. Kiểm tra document rỗng, dữ liệu sai kiểu và bản ghi trùng; chia chunk nếu văn bản dài.
7. Gọi `VectorStore.add()` theo batch và ghi nhận kết quả nạp dữ liệu.
8. Kiểm thử truy xuất bằng câu hỏi khác cách diễn đạt với văn bản nguồn và kiểm tra metadata filter.

`JsonReader` giải quyết bước đọc và chuyển đổi JSON thành `Document`. Chất lượng tìm kiếm vẫn phụ thuộc vào việc chọn đúng trường nội dung, cách chia chunk, embedding model, metadata và cấu hình vector store. Vì vậy, cần đánh giá cả kết quả sau khi nạp thay vì chỉ xác nhận rằng JSON đã được đọc thành công.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – ETL Pipeline và JSON Document Reader](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI 2.1.x API – JsonReader](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/reader/JsonReader.html)
- [Spring AI 2.1.x API – JsonMetadataGenerator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/reader/JsonMetadataGenerator.html)
- [RFC 6901 – JavaScript Object Notation (JSON) Pointer](https://www.rfc-editor.org/rfc/rfc6901)
