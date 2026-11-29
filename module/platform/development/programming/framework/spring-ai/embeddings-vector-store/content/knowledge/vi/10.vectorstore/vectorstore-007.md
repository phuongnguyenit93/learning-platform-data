# Xóa tài liệu theo biểu thức metadata khi tích hợp hỗ trợ

Trong ứng dụng tìm kiếm ngữ nghĩa, một tài liệu thường được chia thành nhiều chunk và mỗi chunk được lưu thành một Document trong VectorStore. Khi người dùng xóa tài liệu nguồn, đổi phiên bản hoặc thu hồi quyền truy cập, ứng dụng cần xóa tất cả vector thuộc tài liệu đó.

Nếu chỉ giữ ID của từng chunk, ứng dụng phải tìm lại danh sách ID trước khi xóa. Metadata filter cho phép chọn các Document theo thuộc tính như tenantId, documentId hoặc version rồi yêu cầu VectorStore xóa các bản ghi phù hợp. Spring AI cung cấp API xóa theo Filter.Expression và biểu thức chuỗi; khả năng thực thi và hiệu năng cụ thể phụ thuộc vào từng adapter và backend.

## 1. Vì sao cần xóa theo metadata?

Một tài liệu nguồn có thể sinh ra nhiều chunk:

~~~text
Tài liệu: employee-handbook.pdf
  tenantId = tenant-42
  documentId = handbook-2026
  version = 3

  Chunk 1 -> vector + metadata
  Chunk 2 -> vector + metadata
  Chunk 3 -> vector + metadata
  ...
~~~

Khi tài liệu bị thay thế hoặc không còn được phép truy cập, ứng dụng cần xử lý tất cả chunk thuộc tài liệu đó. Nếu chỉ xóa một chunk hoặc chỉ ẩn tài liệu ở giao diện, các vector còn lại vẫn có thể xuất hiện trong kết quả truy xuất.

Metadata filter phù hợp khi:

- Cần xóa tất cả chunk thuộc một tài liệu.
- Cần xóa dữ liệu của một tenant hoặc knowledge base.
- Cần dọn phiên bản cũ sau khi thay tài liệu.
- Cần xóa một nhóm dữ liệu theo trạng thái hoặc thuộc tính nghiệp vụ.
- Không lưu sẵn toàn bộ ID chunk ở tầng ứng dụng.

Filter phải nhắm chính xác nhóm dữ liệu dự định xóa. Với VectorStore dùng chung cho nhiều tenant, tenantId cần nằm trong điều kiện xóa cùng documentId hoặc khóa nghiệp vụ tương ứng.

## 2. Gắn metadata nhất quán khi ghi dữ liệu

Xóa theo metadata chỉ hoạt động khi metadata cần lọc đã được ghi cùng từng Document. Trong pipeline RAG, metadata cần được thêm trước khi ghi chunk vào VectorStore và được giữ lại qua bước chia đoạn.

Ví dụ tạo Document có metadata:

~~~java
import java.util.Map;

import org.springframework.ai.document.Document;

Document chunk = new Document(
        "Nội dung chunk hướng dẫn nhân sự...",
        Map.of(
                "tenantId", "tenant-42",
                "documentId", "handbook-2026",
                "version", 3,
                "source", "employee-handbook.pdf"
        )
);
~~~

Nếu một tài liệu tạo ra nhiều chunk, tất cả chunk cần mang cùng tenantId, documentId và version. Có thể bổ sung chunkIndex hoặc sourcePage để truy vết vị trí nội dung.

| Metadata | Mục đích |
|---|---|
| tenantId | Phân vùng dữ liệu theo khách hàng hoặc tổ chức |
| documentId | Nhận diện tài liệu nguồn qua các lần nạp |
| version | Phân biệt các phiên bản của tài liệu |
| chunkIndex | Theo dõi vị trí chunk trong tài liệu |
| source | Tên hoặc định danh nguồn để hiển thị, trích dẫn |
| status | Trạng thái nghiệp vụ nếu cần lọc theo vòng đời |

Không lấy tenantId hoặc quyền truy cập từ nội dung file do người dùng tải lên. Những giá trị này phải do backend xác định từ danh tính và chính sách truy cập đã xác thực.

Nếu metadata thiếu ở một số chunk, lệnh xóa theo filter có thể chỉ xóa một phần tài liệu. Vì vậy, cần kiểm tra metadata của chunk trước khi ghi và có thể kiểm thử tính đầy đủ sau khi ingestion.

## 3. API xóa của Spring AI VectorStore

Trong Spring AI 2.1.0, interface VectorStore cung cấp ba cách xóa chính:

~~~java
void delete(List<String> idList);

void delete(Filter.Expression filterExpression);

default void delete(String filterExpression);
~~~

Ý nghĩa:

- **delete(List<String>)**: xóa các Document có ID nằm trong danh sách.
- **delete(Filter.Expression)**: xóa các Document thỏa biểu thức metadata.
- **delete(String)**: nhận biểu thức dạng chuỗi, chuyển thành Filter.Expression rồi gọi phương thức xóa theo expression.

Xóa theo ID phù hợp khi ứng dụng đã biết chính xác các ID cần xóa. Xóa theo metadata phù hợp khi muốn chọn một nhóm Document dựa trên thuộc tính nghiệp vụ.

Các phương thức xóa không trả về số lượng bản ghi đã xóa. Nếu cần số lượng chính xác, cần dùng API hoặc truy vấn quản trị riêng của backend, hoặc duy trì thông tin kiểm kê ở tầng ứng dụng.

## 4. Xây dựng Filter.Expression bằng FilterExpressionBuilder

Nên dùng FilterExpressionBuilder để tạo điều kiện theo kiểu dữ liệu rõ ràng. Ví dụ xóa tất cả chunk của một tài liệu trong một tenant:

~~~java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class DocumentDeletionService {

    private final VectorStore vectorStore;

    public DocumentDeletionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void deleteDocument(String tenantId, String documentId) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
        if (documentId == null || documentId.isBlank()) {
            throw new IllegalArgumentException("documentId is required");
        }

        FilterExpressionBuilder b = new FilterExpressionBuilder();

        Filter.Expression filter = b.and(
                b.eq("tenantId", tenantId),
                b.eq("documentId", documentId)
        ).build();

        vectorStore.delete(filter);
    }
}
~~~

Điều kiện AND buộc cả tenantId và documentId phải khớp. Nhờ vậy, nếu hai tenant cùng có documentId là handbook-2026, lệnh chỉ nhắm đến tài liệu trong tenant được truyền vào.

Có thể mở rộng filter để xóa một phiên bản cụ thể:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression oldVersion = b.and(
        b.and(
                b.eq("tenantId", tenantId),
                b.eq("documentId", documentId)
        ),
        b.eq("version", 2)
).build();

vectorStore.delete(oldVersion);
~~~

Giá trị version trong ví dụ là số nguyên. Kiểu dữ liệu dùng trong filter phải phù hợp với kiểu metadata đã ghi. Tránh lưu version lúc là chuỗi "2", lúc là số 2, vì backend có thể so sánh hai kiểu đó khác nhau.

## 5. Xóa bằng biểu thức chuỗi

Spring AI cũng cho phép truyền biểu thức dạng chuỗi:

~~~java
vectorStore.delete(
        "tenantId == 'tenant-42' && documentId == 'handbook-2026'");
~~~

Một số toán tử thường gặp trong biểu thức filter:

| Nhóm | Cú pháp | Ví dụ |
|---|---|---|
| So sánh bằng | == | tenantId == 'tenant-42' |
| Khác | != | status != 'active' |
| So sánh số | >, >=, <, <= | version >= 3 |
| Kết hợp | &&, AND, ||, OR | tenantId == 't1' && version < 3 |
| Tập giá trị | in, not in | status in ['draft', 'archived'] |
| Giá trị null | is null, is not null | source is not null |

Không phải backend nào cũng hỗ trợ toàn bộ toán tử; đặc biệt các phép kiểm tra null chưa được triển khai ở mọi vector store. Hãy kiểm tra danh sách toán tử và cách ánh xạ của adapter đang dùng.

Với dữ liệu động, ưu tiên FilterExpressionBuilder. Không nối trực tiếp chuỗi do client gửi vào biểu thức filter. Cách đó có thể làm thay đổi ý nghĩa điều kiện, gây xóa ngoài phạm vi dự kiến hoặc tạo biểu thức không hợp lệ.

## 6. Bảo vệ phạm vi xóa trong hệ thống nhiều tenant

VectorStore có thể lưu tài liệu của nhiều tenant, project hoặc knowledge base trong cùng một index. Metadata filter là một lớp chọn nhóm dữ liệu cho thao tác xóa.

Một quy tắc an toàn là mọi thao tác xóa theo tài liệu phải có cả khóa tenant đã xác thực và khóa tài liệu:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression scope = b.and(
        b.eq("tenantId", authenticatedTenantId),
        b.eq("documentId", requestedDocumentId)
).build();

vectorStore.delete(scope);
~~~

authenticatedTenantId phải lấy từ security context hoặc dịch vụ phân quyền của backend. Không tin tenantId được gửi tùy ý trong request body. Người dùng có thể cung cấp documentId, nhưng backend phải xác nhận tài liệu đó thuộc tenant hiện tại trước khi thực hiện xóa.

Tránh tạo một filter rỗng hoặc chỉ chứa điều kiện chung như status == 'archived' nếu index dùng chung cho nhiều tenant. Điều kiện thiếu tenant có thể xóa dữ liệu của tổ chức khác.

Nếu nghiệp vụ cho phép xóa toàn bộ dữ liệu của một tenant, hãy đặt thao tác này trong một service riêng, yêu cầu quyền quản trị phù hợp, ghi audit log và cân nhắc xác nhận phạm vi trước khi gọi VectorStore.

## 7. Quy trình xóa và thay thế tài liệu

Khi tài liệu nguồn thay đổi, ứng dụng thường cần xóa các chunk cũ rồi thêm chunk mới. Cách đơn giản:

~~~java
public void replaceDocument(
        String tenantId,
        String documentId,
        List<Document> newChunks) {

    FilterExpressionBuilder b = new FilterExpressionBuilder();

    Filter.Expression oldDocument = b.and(
            b.eq("tenantId", tenantId),
            b.eq("documentId", documentId)
    ).build();

    vectorStore.delete(oldDocument);
    vectorStore.add(newChunks);
}
~~~

Cách này dễ hiểu nhưng có một rủi ro: nếu xóa thành công rồi thêm mới thất bại, tài liệu sẽ tạm thời không còn trong VectorStore. Nếu việc xóa và thêm không nằm trong cùng một transaction được backend bảo đảm, ứng dụng cần thiết kế khả năng phục hồi.

Với tài liệu quan trọng, có thể dùng quy trình versioned replacement:

1. Giữ phiên bản hiện tại đang được truy xuất.
2. Tạo version mới với version ID riêng và metadata đầy đủ.
3. Chia chunk, embedding và ghi toàn bộ chunk mới.
4. Kiểm tra số lượng chunk, metadata và truy xuất thử của version mới.
5. Chuyển trạng thái active version trong hệ thống quản lý tài liệu.
6. Sau khi version mới hoạt động ổn định, xóa version cũ bằng filter gồm tenantId, documentId và version cũ.

Ví dụ filter xóa phiên bản cũ:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression oldVersion = b.and(
        b.and(
                b.eq("tenantId", tenantId),
                b.eq("documentId", documentId)
        ),
        b.eq("version", oldVersionNumber)
).build();

vectorStore.delete(oldVersion);
~~~

Cách này giảm khoảng thời gian tài liệu không thể truy xuất nếu ingestion phiên bản mới gặp lỗi. Trạng thái phiên bản đang hoạt động nên được quản lý ở một nguồn dữ liệu có khả năng cập nhật nhất quán.

## 8. Khả năng và hiệu năng phụ thuộc backend

API chung của Spring AI giúp ứng dụng biểu diễn cùng một điều kiện filter, nhưng không bảo đảm mọi vector store thực thi nó giống nhau.

| Backend hoặc tình huống | Điều cần kiểm tra |
|---|---|
| PostgreSQL với pgvector | Metadata được lưu trong cột JSON; kiểm tra cách adapter chuyển filter thành truy vấn và index phù hợp |
| S3 Vector Store | Filter-delete được thực hiện bằng cách liệt kê vector theo trang và đánh giá filter ở phía client; tài liệu Spring AI 2.1.0 nêu mỗi trang 500 vector |
| Vector store khác | Kiểm tra adapter có hỗ trợ delete theo Filter.Expression, các toán tử nào được hỗ trợ và thao tác được thực hiện phía server hay client |

Với S3 Vector Store, filter-delete có thể phải duyệt toàn bộ index. Chi phí tăng theo tổng số vector trong index, ngay cả khi số vector khớp điều kiện rất nhỏ. Với dữ liệu lớn, cần cân nhắc cách phân vùng, xóa theo ID hoặc API native của backend.

Đối với pgvector, Spring AI hỗ trợ metadata filter và chuyển biểu thức filter sang PostgreSQL JSON path expressions. Tuy nhiên, cần kiểm tra phiên bản adapter, kế hoạch truy vấn và chỉ mục metadata thực tế để dự đoán hiệu năng của thao tác xóa.

Trước khi đưa filter-delete vào production, hãy kiểm tra:

- Adapter có hỗ trợ phương thức xóa theo expression trong phiên bản đang dùng hay không.
- Backend hỗ trợ các toán tử được sử dụng hay không.
- Filter có được đẩy xuống server hay phải duyệt dữ liệu ở client.
- Số vector có thể bị ảnh hưởng và thời gian thao tác dự kiến.
- Có giới hạn batch, timeout hoặc throttling từ backend hay không.

## 9. Xác minh kết quả và ghi nhận audit

Vì phương thức delete không trả về số bản ghi đã xóa, ứng dụng cần có cách xác minh phù hợp. Trong kiểm thử, có thể tìm kiếm lại bằng cùng filter trên một tập dữ liệu nhỏ:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression target = b.and(
        b.eq("tenantId", tenantId),
        b.eq("documentId", documentId)
).build();

vectorStore.delete(target);

SearchRequest verifyRequest = SearchRequest.builder()
        .query("nội dung đại diện của tài liệu")
        .topK(20)
        .filterExpression(target)
        .build();

List<Document> remaining = vectorStore.similaritySearch(verifyRequest);

if (!remaining.isEmpty()) {
    throw new IllegalStateException(
            "Document chunks are still retrievable after deletion");
}
~~~

Ví dụ xác minh này phù hợp cho dữ liệu kiểm thử nhỏ và truy vấn đại diện. Một lần similarity search không phải phép đếm đầy đủ toàn bộ bản ghi phù hợp, vì kết quả còn chịu ảnh hưởng của topK, metric và giới hạn truy xuất. Với yêu cầu kiểm kê chính xác, hãy dùng API quản trị hoặc truy vấn native của backend.

Mỗi thao tác xóa nên có audit record gồm:

- Người hoặc service thực hiện thao tác.
- Tenant và documentId thuộc phạm vi được phép.
- Version hoặc nhóm metadata bị xóa.
- Thời điểm, lý do và correlation ID.
- Backend, index hoặc collection được tác động.
- Kết quả xác minh và lỗi nếu có.

Không ghi nội dung tài liệu nhạy cảm vào audit log. Ghi đủ thông tin để điều tra nhưng phải tuân thủ chính sách bảo vệ dữ liệu.

## 10. Xóa vật lý và trạng thái ẩn

Một số ứng dụng chỉ cần ngừng đưa tài liệu vào kết quả tìm kiếm. Khi đó, có thể cập nhật metadata trạng thái và áp dụng filter status == 'active' cho mọi truy vấn.

Cách này là ẩn về mặt truy xuất, không phải xóa vật lý. Vector và nội dung vẫn có thể tồn tại trong VectorStore. Nếu nghiệp vụ yêu cầu xóa dữ liệu, thu hồi dữ liệu cá nhân hoặc đáp ứng chính sách lưu giữ, cần thực hiện thao tác xóa vật lý theo khả năng backend và xử lý cả các bản sao liên quan như cache, bản sao lưu hoặc kho tài liệu nguồn theo quy định.

Nên phân biệt rõ:

| Hành động | Kết quả |
|---|---|
| Đổi status thành archived | Tài liệu có thể bị loại khỏi truy vấn nếu filter được áp dụng |
| Xóa theo metadata filter | Các bản ghi khớp filter được yêu cầu xóa khỏi VectorStore |
| Xóa file nguồn | Xóa dữ liệu ở kho tài liệu gốc; không tự động xóa vector đã tạo |
| Xóa cache/backup | Xử lý các bản sao ngoài VectorStore theo chính sách lưu giữ |

Không coi việc xóa file nguồn là đủ để xóa embedding đã lưu. Cũng không coi metadata deleted=true là bằng chứng dữ liệu đã được xóa vật lý.

## 11. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Xóa xong vẫn tìm thấy chunk | Một số chunk thiếu metadata hoặc filter không khớp kiểu dữ liệu | Kiểm tra metadata của tất cả chunk và kiểu giá trị |
| Xóa nhầm dữ liệu tenant khác | Filter thiếu tenantId hoặc tenantId lấy từ request không đáng tin | Lấy tenant từ security context và bắt buộc điều kiện scope |
| Filter không hợp lệ | Sai cú pháp hoặc toán tử không được adapter hỗ trợ | Dùng FilterExpressionBuilder và kiểm tra capability |
| Xóa chậm | Backend phải quét nhiều vector hoặc xử lý filter ở client | Xem xét phân vùng, batch, index metadata hoặc xóa theo ID |
| Lệnh xóa báo lỗi | Backend timeout, mất kết nối hoặc từ chối thao tác | Ghi nhận lỗi, retry có kiểm soát và xác minh trạng thái |
| Tài liệu mới không còn sau khi cập nhật | Đã xóa phiên bản cũ nhưng ingestion phiên bản mới thất bại | Dùng quy trình versioned replacement và phục hồi theo trạng thái |
| Không biết đã xóa bao nhiêu bản ghi | API delete trả về void | Dùng API native hoặc cơ chế kiểm kê riêng của backend |

Không nuốt lỗi bằng cách chỉ ghi log rồi trả về thành công cho caller. Nếu backend báo thao tác xóa thất bại, trạng thái nghiệp vụ cần phản ánh thất bại hoặc kết quả chưa xác định cho đến khi được xác minh.

## 12. Checklist trước khi dùng metadata filter để xóa

- [ ] Mọi chunk có metadata tenantId và documentId cần thiết.
- [ ] Metadata được tạo từ nguồn dữ liệu đã xác thực.
- [ ] Filter bao gồm đầy đủ phạm vi tenant và tài liệu.
- [ ] Đã kiểm tra toán tử và kiểu dữ liệu được backend hỗ trợ.
- [ ] Đã xác minh adapter thực thi filter-delete theo cách nào.
- [ ] Đã đánh giá hiệu năng với quy mô dữ liệu gần production.
- [ ] Đã thử nghiệm xóa trên tenant và document giả lập riêng.
- [ ] Có audit log và cơ chế xác minh kết quả.
- [ ] Có phương án phục hồi khi thay tài liệu và thêm version mới thất bại.
- [ ] Đã phân biệt xóa vật lý với việc chỉ đánh dấu archived hoặc deleted.

Xóa theo biểu thức metadata giúp quản lý các nhóm chunk mà không cần thu thập thủ công toàn bộ ID. Để thao tác chính xác, mỗi chunk phải mang metadata nhất quán, filter phải giới hạn đúng tenant và tài liệu, còn khả năng thực thi phải được xác minh theo backend. Với thao tác ảnh hưởng đến nhiều dữ liệu, hãy kiểm thử phạm vi, ghi audit và thiết kế quy trình phục hồi trước khi bật trong môi trường production.

## Tài liệu tham khảo

- [Spring AI — Vector Databases và thao tác xóa theo Filter.Expression](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI — PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI — S3 Vector Store và hiệu năng filter-delete](https://docs.spring.io/spring-ai/reference/api/vectordbs/s3-vector-store.html)
- [Spring AI VectorStore API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/VectorStore.html)
