# Kiểm tra quyền trước khi xóa theo định danh hoặc biểu thức metadata

Trong hệ thống tìm kiếm ngữ nghĩa, `VectorStore` lưu các vector embedding cùng định danh và metadata của từng `Document`. Khi tài liệu được chia thành nhiều chunk, mỗi chunk thường có một định danh riêng. Vì vậy, thao tác xóa một vector có thể làm mất một phần nội dung đã lập chỉ mục; thao tác xóa theo metadata có thể ảnh hưởng đến hàng trăm hoặc hàng nghìn vector cùng lúc.

Spring AI cung cấp các cách xóa theo danh sách ID và theo biểu thức lọc metadata. Hai cách này đều là thao tác thay đổi dữ liệu có tác động lớn. Ứng dụng phải xác thực người gọi, kiểm tra quyền trên phạm vi tài nguyên và tự tạo điều kiện giới hạn trước khi gọi `VectorStore.delete(...)`. Nếu bỏ qua bước này, một người dùng có thể đoán ID của tài liệu thuộc tenant khác, hoặc gửi điều kiện lọc quá rộng để xóa dữ liệu ngoài phạm vi được cấp quyền.

## 1. Phân biệt hai phạm vi xóa

Spring AI `VectorStore` hỗ trợ hai dạng thao tác thường dùng:

```java
vectorStore.delete(List<String> ids);
vectorStore.delete(Filter.Expression filterExpression);
```

Xóa theo ID phù hợp khi ứng dụng đã xác định chính xác những vector cần xóa. ID có thể đến từ yêu cầu của client, từ một bản ghi tài liệu trong cơ sở dữ liệu hoặc từ kết quả của một quy trình quản trị. Dù nguồn nào, ID vẫn phải được xem là dữ liệu đầu vào chưa đáng tin cậy. Biết một ID không đồng nghĩa với việc có quyền xóa tài nguyên mang ID đó.

Xóa theo biểu thức metadata phù hợp khi phạm vi cần xóa được xác định bằng thuộc tính như tenant, trạng thái vòng đời, loại tài liệu hoặc thời điểm hết hạn. Một biểu thức như `lifecycle = expired` có thể khớp với dữ liệu của nhiều người dùng. Do đó, biểu thức dùng để xóa phải luôn chứa điều kiện phạm vi truy cập do máy chủ xác định, chẳng hạn `tenant_id` của người đang đăng nhập.

| Tiêu chí | Xóa theo ID | Xóa theo metadata |
|---|---|---|
| Phạm vi | Danh sách vector cụ thể | Mọi vector khớp biểu thức |
| Nguồn điều kiện | ID đã được kiểm tra quyền | Metadata và chính sách do máy chủ ghép lại |
| Rủi ro thường gặp | IDOR, đoán ID, xóa thiếu hoặc nhầm chunk | Thiếu điều kiện tenant, biểu thức quá rộng |
| Kiểm tra quan trọng | Kiểm tra quyền trên tất cả ID trước khi xóa | Kiểm tra quyền thực hiện thao tác hàng loạt và luôn áp dụng phạm vi truy cập |

## 2. Xóa theo ID: kiểm tra quyền trên toàn bộ danh sách

### 2.1. Không coi ID là bằng chứng quyền sở hữu

Một API có thể nhận danh sách ID từ client:

```http
DELETE /api/vectors
Content-Type: application/json

{
  "ids": ["chunk-101", "chunk-102"]
}
```

Nếu controller chuyển thẳng danh sách này cho `vectorStore.delete(ids)`, người gọi có thể thay `chunk-101` bằng ID của tenant khác. Đây là lỗi kiểm soát truy cập ở cấp đối tượng (Insecure Direct Object Reference – IDOR).

Ứng dụng nên duy trì một kho dữ liệu nghiệp vụ có thẩm quyền để ánh xạ `vectorId` về tài liệu nguồn, tenant, chủ sở hữu và các thuộc tính phân quyền. Kho này có thể là cơ sở dữ liệu quan hệ của ứng dụng. Metadata trong vector store hữu ích cho tìm kiếm và lọc, nhưng không nên tự động trở thành nguồn duy nhất quyết định quyền sở hữu nếu ứng dụng có một kho dữ liệu nghiệp vụ đáng tin cậy hơn.

Ví dụ mô hình tham chiếu:

```java
public record VectorRecord(
        String vectorId,
        String documentId,
        String tenantId,
        String ownerId) {
}

public interface VectorRecordRepository {
    List<VectorRecord> findByVectorIds(Collection<String> vectorIds);
}

public interface VectorDeletionPolicy {
    boolean canDelete(ActorContext actor, VectorRecord record);
}
```

`ActorContext` phải được tạo từ danh tính đã xác thực trong security context. Không lấy `tenantId`, `ownerId` hoặc vai trò phân quyền từ phần body mà client có thể tự sửa.

### 2.2. Xác thực tất cả ID trước khi gọi VectorStore

Ví dụ service sau kiểm tra danh sách đầu vào, tra cứu toàn bộ bản ghi tương ứng và xác nhận quyền trên từng vector. Chỉ khi mọi ID đều tồn tại trong kho tham chiếu và đều được phép xóa, service mới gọi `VectorStore`:

```java
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class SecureVectorDeletionService {

    private final VectorStore vectorStore;
    private final VectorRecordRepository recordRepository;
    private final VectorDeletionPolicy deletionPolicy;

    public SecureVectorDeletionService(
            VectorStore vectorStore,
            VectorRecordRepository recordRepository,
            VectorDeletionPolicy deletionPolicy) {
        this.vectorStore = vectorStore;
        this.recordRepository = recordRepository;
        this.deletionPolicy = deletionPolicy;
    }

    public void deleteByIds(ActorContext actor, List<String> requestedIds) {
        List<String> ids = validateAndNormalize(requestedIds);

        List<VectorRecord> records = recordRepository.findByVectorIds(ids);
        Set<String> requested = new HashSet<>(ids);
        Set<String> found = records.stream()
                .map(VectorRecord::vectorId)
                .collect(Collectors.toSet());

        // Thiếu bản ghi hoặc kết quả tra cứu không khớp: từ chối theo nguyên tắc fail closed.
        if (!found.equals(requested)) {
            throw new AccessDeniedException("Không thể xóa một hoặc nhiều vector được yêu cầu");
        }

        // Kiểm tra toàn bộ danh sách trước khi thực hiện bất kỳ thao tác xóa nào.
        for (VectorRecord record : records) {
            if (!deletionPolicy.canDelete(actor, record)) {
                throw new AccessDeniedException("Không có quyền xóa một hoặc nhiều vector được yêu cầu");
            }
        }

        vectorStore.delete(ids);
    }

    private List<String> validateAndNormalize(List<String> requestedIds) {
        if (requestedIds == null || requestedIds.isEmpty()) {
            throw new IllegalArgumentException("Danh sách vector ID không được để trống");
        }

        if (requestedIds.stream().anyMatch(id -> id == null || id.isBlank())) {
            throw new IllegalArgumentException("Vector ID không được để trống");
        }

        List<String> ids = requestedIds.stream()
                .map(String::trim)
                .distinct()
                .toList();

        // Giới hạn này nên được cấu hình theo khả năng của ứng dụng và vector store.
        if (ids.size() > 100) {
            throw new IllegalArgumentException("Vượt quá số lượng vector tối đa trong một lần xóa");
        }

        return ids;
    }
}
```

Trong ví dụ, repository trả về một `VectorRecord` cho mỗi vector ID. Việc so sánh hai tập ID giúp phát hiện cả trường hợp thiếu bản ghi lẫn kết quả tra cứu bất thường. Khi một ID không tồn tại hoặc người gọi không có quyền, service từ chối toàn bộ yêu cầu. Cách xử lý này tránh tình trạng một phần danh sách đã bị xóa trước khi phát hiện phần còn lại không được phép.

Thông báo lỗi được giữ chung để hạn chế việc tiết lộ ID nào tồn tại trong hệ thống. Ứng dụng có thể ghi nguyên nhân chi tiết vào log kiểm toán nội bộ, nhưng không nên trả thông tin về tenant hoặc chủ sở hữu của tài nguyên khác cho client.

### 2.3. Xóa tài liệu gồm nhiều chunk

ID trong `VectorStore` thường là ID của từng vector hoặc chunk, còn người dùng thường thao tác với ID tài liệu nghiệp vụ. Hai loại ID này cần được phân biệt rõ:

1. Nhận `documentId` từ yêu cầu.
2. Tìm tài liệu trong kho dữ liệu nghiệp vụ và kiểm tra quyền xóa tài liệu đó.
3. Lấy toàn bộ `vectorId` thuộc tài liệu, bao gồm mọi chunk và phiên bản cần loại bỏ theo chính sách dữ liệu.
4. Xác nhận phạm vi đầy đủ rồi mới xóa các vector tương ứng.
5. Cập nhật trạng thái tài liệu nguồn và ghi nhận kết quả xử lý.

Không nên chỉ xóa một chunk đầu tiên hoặc một ID đại diện nếu tài liệu đã được chia thành nhiều đoạn. Ngược lại, cũng không nên suy ra các ID liên quan bằng cách ghép chuỗi nếu quy tắc tạo ID không bảo đảm quan hệ đó. Hãy lưu quan hệ `documentId` – `vectorId` trong kho dữ liệu có thẩm quyền.

## 3. Xóa theo biểu thức metadata: luôn ghép phạm vi truy cập

### 3.1. Điều kiện nghiệp vụ phải đi cùng điều kiện phân quyền

Giả sử một tác vụ quản trị cần xóa các vector đã hết hạn của một tenant. Điều kiện nghiệp vụ là `lifecycle = expired`; điều kiện bảo mật là `tenant_id` phải bằng tenant lấy từ danh tính đã xác thực.

Với `FilterExpressionBuilder`, có thể ghép hai điều kiện thành một biểu thức:

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.security.access.AccessDeniedException;

public void deleteExpiredVectors(ActorContext actor) {
    if (!deletionPolicy.canDeleteExpiredInTenant(actor)) {
        throw new AccessDeniedException("Không có quyền xóa vector đã hết hạn");
    }

    FilterExpressionBuilder builder = new FilterExpressionBuilder();
    Filter.Expression scope = builder.and(
            builder.eq("tenant_id", actor.tenantId()),
            builder.eq("lifecycle", "expired")
    ).build();

    vectorStore.delete(scope);
}
```

Trong ví dụ, `actor.tenantId()` được lấy từ context phía máy chủ. API không nhận tenant tùy ý từ client. Chính sách `canDeleteExpiredInTenant` kiểm tra người gọi có quyền thực hiện thao tác hàng loạt trong tenant đó hay không; điều kiện metadata sau đó giới hạn chính xác những vector được phép tác động.

Với người dùng chỉ được xóa tài liệu của chính mình, phạm vi có thể cần thêm điều kiện `owner_id`. Với vai trò quản trị tenant, chính sách có thể cho phép phạm vi toàn tenant. Quy tắc chọn phạm vi phải đến từ chính sách phân quyền của ứng dụng, không phụ thuộc vào biểu thức do client tự gửi.

### 3.2. Không nhận biểu thức xóa tùy ý từ client

Một API kiểu sau rất nguy hiểm:

```json
{
  "filter": "lifecycle == 'expired'"
}
```

Nếu ứng dụng chuyển nguyên biểu thức này đến vector store, client có thể thay điều kiện, bỏ điều kiện tenant hoặc tạo biểu thức khớp với gần như toàn bộ dữ liệu. Ngay cả khi cú pháp lọc không cho phép chèn mã, vấn đề phân quyền vẫn tồn tại: người gọi đang được quyền tự quyết định phạm vi dữ liệu bị xóa.

Thay vào đó, API nên nhận các tiêu chí nghiệp vụ có kiểu rõ ràng, ví dụ trạng thái được phép hoặc mốc hết hạn. Máy chủ xác thực từng tiêu chí, kiểm tra quyền thao tác hàng loạt, sau đó tự ghép chúng với phạm vi truy cập bắt buộc. Không cho phép tiêu chí nghiệp vụ ghi đè hoặc loại bỏ điều kiện tenant, owner hay project.

Ví dụ nguyên tắc xây dựng biểu thức:

```java
Filter.Expression deleteExpression = builder.and(
        authorizationScopeFor(actor),
        validatedBusinessCriteria(request)
).build();
```

Hai hàm `authorizationScopeFor` và `validatedBusinessCriteria` là logic của ứng dụng: hàm đầu chỉ tạo phạm vi mà actor được phép quản lý; hàm sau chỉ chấp nhận các tiêu chí nằm trong danh sách cho phép. Biểu thức cuối cùng phải luôn kết hợp cả hai bằng phép AND. Nếu không thể xác định phạm vi truy cập hoặc tiêu chí không hợp lệ, hãy từ chối thao tác.

### 3.3. Bảo vệ tính toàn vẹn của metadata

Điều kiện lọc chỉ đáng tin cậy khi metadata được ghi và quản lý đúng cách. Các trường dùng cho phân quyền như `tenant_id`, `owner_id` hoặc `project_id` cần được thiết lập từ context đã xác thực trong quá trình ingest. Client không được tự do sửa các trường này thông qua API cập nhật metadata.

Khi cập nhật hoặc di chuyển tài liệu giữa tenant, ứng dụng phải cập nhật nhất quán kho dữ liệu nghiệp vụ và metadata vector. Nếu hai nơi không đồng bộ, một biểu thức xóa có thể bỏ sót dữ liệu hoặc khớp nhầm phạm vi. Với các quyết định quyền quan trọng, hãy đối chiếu metadata với nguồn dữ liệu có thẩm quyền hoặc dùng cơ chế đồng bộ có thể kiểm tra và phục hồi.

## 4. Những giới hạn cần tính đến khi thực thi

**Hỗ trợ của từng vector store.** Spring AI cung cấp API thống nhất, nhưng khả năng lọc và xóa theo biểu thức có thể khác nhau giữa các triển khai. Cần xác minh vector store đang dùng hỗ trợ những toán tử, kiểu metadata và thao tác delete filter nào. Nếu backend không hỗ trợ điều kiện bắt buộc, hãy dừng thao tác hoặc dùng quy trình lấy ID, kiểm tra quyền và xóa theo ID đã được xác nhận.

**Không giả định giao dịch phân tán.** Một `@Transactional` trên service không tự làm cho cơ sở dữ liệu nghiệp vụ và vector store trở thành một giao dịch nguyên tử. Nếu xóa vector thành công nhưng cập nhật nguồn thất bại, hoặc ngược lại, hệ thống có thể ở trạng thái không đồng nhất. Với quy trình quan trọng, có thể đánh dấu tài liệu là `DELETION_PENDING`, ghi một sự kiện vào transactional outbox, thực hiện xóa vector theo sự kiện và chỉ chuyển sang trạng thái hoàn tất sau khi xác nhận. Một tác vụ đối soát cần phát hiện và xử lý các lần xóa lỗi hoặc bị gián đoạn.

**Tranh chấp giữa kiểm tra và xóa.** Quyền hoặc quan hệ sở hữu có thể thay đổi sau khi service kiểm tra nhưng trước khi vector store thực thi. Với dữ liệu nhạy cảm, cần phối hợp khóa hoặc phiên bản bản ghi, trạng thái xóa trung gian, hay một cơ chế thực thi có điều kiện nguyên tử ở tầng lưu trữ. Mức bảo vệ cần phù hợp với yêu cầu nhất quán của hệ thống.

**Xóa dữ liệu liên quan.** Xóa vector không nhất thiết xóa tài liệu gốc, tệp lưu trữ, bản sao, cache, log hoặc embedding ở hệ thống khác. Quy trình xóa dữ liệu phải liệt kê các nơi lưu giữ và áp dụng chính sách lưu trữ, khôi phục, kiểm toán tương ứng. Không ghi nội dung tài liệu hoặc thông tin bí mật vào log xóa.

**Phạm vi thao tác hàng loạt.** Cần giới hạn số lượng ID, tần suất gọi và số lượng bản ghi có thể bị tác động. Với thao tác xóa diện rộng, yêu cầu vai trò phù hợp, xác nhận bổ sung hoặc quy trình phê duyệt theo chính sách vận hành. Trước khi chạy trên môi trường thật, nên có chế độ xem trước số lượng và phạm vi bản ghi sẽ bị ảnh hưởng.

## 5. Ghi nhận và kiểm thử quyết định phân quyền

Mỗi lần xóa nên có bản ghi kiểm toán gồm actor, tenant, loại thao tác, số lượng ID hoặc điều kiện nghiệp vụ đã chuẩn hóa, thời điểm, mã tương quan, quyết định cho phép/từ chối và kết quả thực thi. Tránh ghi embedding, nội dung tài liệu hoặc toàn bộ metadata nhạy cảm. Với xóa theo biểu thức, log nên ghi các trường điều kiện và phạm vi đã áp dụng để có thể giải thích vì sao một nhóm vector bị tác động.

Các tình huống cần kiểm thử gồm:

- Người dùng xóa ID thuộc tenant của mình và có quyền: thao tác được thực hiện.
- Người dùng gửi ID thuộc tenant khác: yêu cầu bị từ chối và `VectorStore.delete` không được gọi.
- Một danh sách có nhiều ID hợp lệ nhưng chứa một ID không được phép: toàn bộ yêu cầu bị từ chối trước khi xóa.
- Danh sách rỗng, ID trống, danh sách quá lớn hoặc ID trùng: xử lý theo quy tắc xác thực đầu vào đã định nghĩa.
- Tác vụ xóa theo metadata luôn có điều kiện tenant hoặc owner do máy chủ tạo.
- Client cố gửi tenant khác hoặc biểu thức lọc tùy ý: dữ liệu đó bị bỏ qua hoặc yêu cầu bị từ chối theo hợp đồng API.
- Backend không hỗ trợ toán tử hoặc delete filter cần thiết: thao tác thất bại an toàn, không chuyển thành xóa không giới hạn.
- Vector store lỗi giữa quy trình: trạng thái nghiệp vụ và cơ chế retry/đối soát phản ánh đúng kết quả thực tế.

## 6. Quy trình triển khai đề xuất

Khi xây dựng chức năng xóa trong ứng dụng Spring AI, hãy thực hiện theo trình tự sau:

1. Xác thực người gọi và tạo `ActorContext` từ security context.
2. Xác định đối tượng nghiệp vụ mà người gọi muốn xóa; phân biệt ID tài liệu với ID từng vector.
3. Kiểm tra quyền trên toàn bộ đối tượng hoặc quyền thực hiện thao tác hàng loạt.
4. Tạo danh sách ID đã xác minh hoặc biểu thức metadata có phạm vi truy cập bắt buộc.
5. Kiểm tra giới hạn số lượng, tiêu chí lọc và khả năng hỗ trợ của backend.
6. Thực hiện `VectorStore.delete(...)`, ghi nhận kết quả và xử lý trạng thái đồng bộ với dữ liệu nguồn.
7. Ghi audit log và đưa các trường hợp lỗi vào cơ chế retry hoặc đối soát.

Điểm cốt lõi là quyết định quyền phải được đưa ra trước thao tác xóa và phạm vi dữ liệu phải được giới hạn ở phía máy chủ. Với xóa theo ID, điều đó có nghĩa là xác minh mọi vector trong danh sách. Với xóa theo metadata, điều đó có nghĩa là kiểm tra quyền thao tác hàng loạt và ghép điều kiện nghiệp vụ với phạm vi truy cập đáng tin cậy. Đây là nền tảng để sử dụng `VectorStore.delete` an toàn trong hệ thống Spring AI đa người dùng hoặc đa tenant.
