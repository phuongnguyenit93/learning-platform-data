# Tạo ID ổn định để nạp lại không sinh bản trùng

Một pipeline RAG có thể chạy lại nhiều lần vì retry, đồng bộ theo lịch, nhận sự kiện trùng hoặc khởi động lại sau lỗi. Nếu mỗi lần nạp đều tạo ID ngẫu nhiên cho từng chunk, cùng một nội dung có thể được ghi thành nhiều bản trong vector store. Khi truy xuất, các bản trùng chiếm vị trí trong `topK`, làm giảm độ đa dạng của bằng chứng và tăng dung lượng lưu trữ, chi phí embedding cùng chi phí vận hành.

Để việc nạp lại an toàn, mỗi chunk cần một định danh được tính theo quy tắc ổn định. Với cùng một tài liệu và cùng một chunk logic, pipeline phải tạo ra cùng ID qua mọi lần chạy. Khi nội dung thay đổi, ứng dụng cần có chiến lược cập nhật hoặc thay thế các chunk cũ. Trong Spring AI, `Document` mang ID và metadata; `VectorStore` cung cấp thao tác thêm và xóa tài liệu. Cần kết hợp các abstraction này với quy tắc ID và cơ chế đối soát của ứng dụng để tạo ingestion có tính lặp an toàn (*idempotent*).

## 1. Vì sao cần ID ổn định?

Giả sử một tài liệu chính sách được chia thành 12 chunk và được nạp mỗi đêm. Nếu mỗi lần tạo chunk đều gọi `UUID.randomUUID()`, lần chạy thứ hai có thể ghi thêm 12 vector mới dù nội dung không đổi. Sau 10 lần chạy, vector store có thể chứa nhiều bản sao của cùng nội dung.

ID ổn định giải quyết vấn đề nhận diện bản ghi qua các lần chạy. Khi pipeline tính ra cùng ID, nó biết chunk hiện tại tương ứng với bản ghi nào đã được lập chỉ mục. Từ đó, ứng dụng có thể cập nhật bản ghi theo ID, bỏ qua chunk không thay đổi hoặc đối soát những chunk đã biến mất khỏi tài liệu nguồn.

ID ổn định là một phần của thiết kế ingestion, không tự động bảo đảm mọi vector store ghi đè bản ghi khi nhận ID trùng. Hành vi của `add` khi ID đã tồn tại phụ thuộc implementation. Cần xác nhận implementation đang dùng hỗ trợ upsert, từ chối ID trùng hay tạo bản ghi mới; nếu không hỗ trợ upsert, ứng dụng phải dùng API cập nhật riêng hoặc quy trình xóa và ghi lại có kiểm soát.

## 2. Phân biệt ID tài liệu, ID chunk và phiên bản

Một nguồn có thể sinh ra nhiều chunk, vì vậy cần phân biệt các định danh:

| Định danh | Phạm vi | Ví dụ |
|---|---|---|
| `source_id` | Một tài liệu logic ở hệ thống nguồn | `policy-refund` |
| `source_version` | Một phiên bản nội dung của tài liệu | Commit SHA hoặc checksum |
| `chunk_key` | Một phần nội dung logic trong tài liệu | `section-4-refund-eligibility` |
| `chunk_id` | ID được ghi vào vector store | `rag_8f2a...` |
| `chunk_hash` | Dấu kiểm tra nội dung đã chuẩn hóa | SHA-256 của nội dung chunk |
| `index_version` | Phiên bản cấu trúc hoặc pipeline lập chỉ mục | `rag-schema-v3` |

`source_id` cần ổn định qua các lần đổi tên hoặc di chuyển tệp. Nếu dùng đường dẫn tệp làm ID, hãy xác định liệu đường dẫn có thể thay đổi hay không; với hệ thống nguồn có ID riêng, ưu tiên ID đó. `source_version` cho biết nội dung nào đã được nạp. `chunk_key` xác định phần nội dung trong tài liệu. `chunk_id` là định danh mà vector store dùng để nhận biết bản ghi.

Không nên đồng nhất `chunk_id` với `chunk_hash`. Hash nội dung trả lời câu hỏi “nội dung này có giống nội dung trước không?”, còn ID trả lời “đây là đơn vị logic nào?”. Hai chunk khác vị trí có thể có nội dung giống hệt nhau nhưng vẫn cần giữ riêng vì nguồn gốc, quyền truy cập hoặc ngữ cảnh khác nhau.

## 3. Chọn chiến lược tạo ID

Có hai chiến lược phổ biến, mỗi chiến lược phù hợp với cách cập nhật khác nhau.

| Chiến lược | Công thức khái niệm | Khi nội dung thay đổi | Điểm cần quản lý |
|---|---|---|---|
| ID theo vị trí logic | Hash của tenant + source ID + chunk key | Cùng chunk key giữ ID và được cập nhật; chunk bị xóa cần được đối soát | `chunk_key` phải ổn định qua các lần parse và chia đoạn |
| ID theo phiên bản | Hash của tenant + source ID + source version + chunk key | Phiên bản mới tạo ID mới | Phải chuyển phiên bản đang hoạt động và dọn phiên bản cũ |

### ID theo vị trí logic

Chiến lược này phù hợp khi muốn cập nhật một chunk tại cùng ID. Ví dụ, một mục có anchor ổn định trong tài liệu Markdown có thể dùng `section_id` làm `chunk_key`; một bản ghi trong hệ thống nguồn có thể dùng khóa chính của bản ghi. Khi nội dung mục thay đổi nhưng danh tính logic vẫn giữ nguyên, ID không đổi và vector store có thể cập nhật bản ghi đó nếu hỗ trợ upsert.

Không nên chỉ dùng số thứ tự chunk như `chunk-1`, `chunk-2`, `chunk-3` nếu việc thêm một đoạn ở đầu tài liệu sẽ làm đổi số thứ tự của tất cả đoạn phía sau. Một thay đổi nhỏ có thể khiến pipeline coi toàn bộ chunk là bản ghi mới. Nếu nguồn không có anchor ổn định, có thể dùng khóa được tạo từ tiêu đề và một phần ngữ cảnh chuẩn hóa, nhưng cần chấp nhận rằng đổi tiêu đề hoặc cấu trúc có thể tạo ID mới và phải đối soát bản cũ.

### ID theo phiên bản

Chiến lược này phù hợp khi muốn giữ nguyên chỉ mục cũ trong lúc chuẩn bị phiên bản mới, chẳng hạn đổi embedding model, thay đổi quy tắc chunking hoặc tái lập chỉ mục lớn. ID bao gồm `source_version` hoặc `index_version`, vì vậy các bản ghi của phiên bản mới không ghi đè phiên bản đang phục vụ.

Ứng dụng cần lưu phiên bản đang hoạt động và áp dụng filter tương ứng khi truy xuất. Sau khi kiểm tra phiên bản mới, chuyển trạng thái hoạt động sang phiên bản mới rồi mới dọn dữ liệu cũ. Nếu không có bước chuyển phiên bản và dọn dẹp, hai phiên bản sẽ cùng xuất hiện trong kết quả tìm kiếm.

## 4. Tạo ID xác định bằng hash

Một cách phổ biến là tạo ID từ các thành phần định danh đã chuẩn hóa rồi băm bằng SHA-256. Không đưa nội dung nhạy cảm trực tiếp vào ID; ID nên là giá trị opaque, còn thông tin nguồn được lưu trong metadata có kiểm soát truy cập.

Ví dụ Java:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ChunkIds {

    private ChunkIds() {}

    public static String stableId(
            String tenantId,
            String sourceId,
            String chunkKey) {

        String canonical = part(tenantId)
            + part(sourceId)
            + part(chunkKey);

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));

            // 128 bit từ SHA-256, biểu diễn bằng 32 ký tự hex.
            return "rag_" + HexFormat.of().formatHex(digest, 0, 16);
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }

    private static String part(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("ID component must not be blank");
        }
        return value.length() + ":" + value;
    }
}
```

Hàm `part` thêm độ dài trước từng thành phần để tránh nhập nhằng khi ghép chuỗi. Cùng một bộ `tenantId`, `sourceId` và `chunkKey` sẽ luôn cho cùng kết quả. Ví dụ dùng 128 bit đầu của SHA-256 giúp ID gọn; nếu hệ thống đòi hỏi độ dài hoặc định dạng khác, điều chỉnh theo giới hạn của vector store và chính sách va chạm. Với quy mô rất lớn hoặc yêu cầu định danh nghiêm ngặt, có thể dùng toàn bộ hash 256 bit.

Đầu vào phải được chuẩn hóa nhất quán. Ví dụ, nếu `sourceId` có thể khác chữ hoa/chữ thường hoặc Unicode normalization, hãy định nghĩa một quy tắc canonicalization trước khi băm. Không chuẩn hóa theo cách làm thay đổi ý nghĩa định danh của hệ thống nguồn.

## 5. Gắn ID vào Spring AI Document

`Document` của Spring AI có ID, nội dung và metadata. Tạo `Document` với ID xác định thay vì để một ID ngẫu nhiên mới được sinh cho mỗi lần nạp.

```java
String chunkId = ChunkIds.stableId(
    tenantId,
    sourceId,
    chunkKey
);

Document document = new Document(
    chunkId,
    chunkText,
    Map.of(
        "tenant_id", tenantId,
        "source_id", sourceId,
        "source_version", sourceVersion,
        "chunk_key", chunkKey,
        "chunk_hash", chunkHash,
        "index_version", "rag-schema-v3",
        "embedding_model", embeddingModelName
    )
);

vectorStore.add(List.of(document));
```

Đây là ví dụ với constructor `Document` nhận ID, văn bản và metadata; hãy đối chiếu chữ ký API theo phiên bản Spring AI của dự án. `chunkHash` có thể là SHA-256 của nội dung đã chuẩn hóa và được dùng để phát hiện chunk không thay đổi. `sourceVersion` và `embeddingModelName` phải phản ánh dữ liệu thật của lần nạp.

Khi ghi nhiều chunk, có thể tạo danh sách `Document` rồi gọi `vectorStore.add(documents)` theo batch. Chọn batch size phù hợp với giới hạn của embedding provider và vector store. Nếu một batch lỗi giữa chừng, retry với cùng ID sẽ giúp nhận diện đúng các bản ghi cần cập nhật, với điều kiện implementation có ngữ nghĩa upsert hoặc ứng dụng đã xử lý ID trùng theo cách tương ứng.

## 6. ID ổn định chưa đủ: cần đối soát chunk đã biến mất

Giả sử tài liệu có ba chunk A, B và C. Ở lần nạp tiếp theo, nội dung được sửa và chỉ còn A cùng B. Nếu ứng dụng chỉ ghi A và B với ID ổn định, chunk C vẫn tồn tại trong vector store. Vì vậy, ingestion phải biết tập ID mong muốn của tài liệu sau mỗi lần xử lý và so sánh với tập ID đang được quản lý.

Một quy trình đối soát có thể gồm:

1. Đọc và chuẩn hóa nguồn, xác định `source_id` và `source_version`.
2. Tạo chunk, `chunk_key`, ID xác định và `chunk_hash` cho từng chunk.
3. Ghi hoặc upsert toàn bộ chunk mong muốn.
4. Xác nhận các thao tác ghi thành công theo chính sách của vector store.
5. So sánh tập ID mong muốn với manifest của phiên bản trước.
6. Xóa những ID không còn tồn tại trong tài liệu mới.
7. Cập nhật manifest sau khi các thao tác cần thiết đã hoàn tất.

Ví dụ về phép đối soát tập ID:

```java
Set<String> desiredIds = newDocuments.stream()
    .map(Document::getId)
    .collect(Collectors.toSet());

Set<String> previouslyIndexedIds = manifestRepository
    .findChunkIds(tenantId, sourceId);

Set<String> staleIds = new HashSet<>(previouslyIndexedIds);
staleIds.removeAll(desiredIds);

// Chỉ chạy sau khi các chunk mong muốn đã được ghi thành công.
if (!staleIds.isEmpty()) {
    vectorStore.delete(new ArrayList<>(staleIds));
}

manifestRepository.replaceChunkIds(
    tenantId, sourceId, desiredIds, sourceVersion
);
```

`manifestRepository` là thành phần do ứng dụng xây dựng để lưu quan hệ giữa nguồn, phiên bản và các chunk đã lập chỉ mục. Ví dụ giả định `newDocuments` đã được ghi thành công trước khi đối soát; trong hệ thống thực cần kiểm tra kết quả từng batch và chỉ cập nhật manifest khi trạng thái ghi/xóa đã được xác nhận. API xóa theo danh sách ID có trong `VectorStore`, nhưng cần xác minh hành vi của implementation đang dùng.

Manifest thường được lưu trong cơ sở dữ liệu quan hệ hoặc kho trạng thái bền vững. Các trường hữu ích gồm `tenant_id`, `source_id`, `source_version`, `chunk_id`, `chunk_key`, `chunk_hash`, `index_version`, `embedding_model`, `status` và thời điểm xử lý. Manifest giúp xử lý xóa tài liệu, retry, tiếp tục sau lỗi và kiểm toán những chunk nào thuộc một phiên bản nguồn.

## 7. Xử lý thay đổi nội dung và chiến lược cập nhật

Khi nội dung chunk thay đổi, hành vi mong muốn phụ thuộc chiến lược ID:

| Tình huống | ID theo vị trí logic | ID theo phiên bản |
|---|---|---|
| Nội dung không đổi | Giữ ID; có thể bỏ qua embedding nếu `chunk_hash` giống | Giữ ID vì source version không đổi |
| Nội dung chunk thay đổi | Giữ ID và upsert nếu provider hỗ trợ | Tạo ID mới cho phiên bản mới |
| Chunk bị xóa khỏi nguồn | Xóa ID cũ qua manifest | Xóa bản ghi của phiên bản cũ sau khi chuyển phiên bản |
| Chunk mới được thêm | Tạo ID mới từ `chunk_key` mới | Tạo ID trong phiên bản mới |
| Thay embedding model | Tạo chỉ mục mới hoặc namespace mới; không trộn vector không tương thích | Tạo phiên bản index mới và chuyển đổi sau khi kiểm tra |

Nếu chỉ sửa một vài chunk, upsert theo ID logic có thể tiết kiệm chi phí. Nếu thay đổi cách chia đoạn hoặc embedding model, tạo chỉ mục phiên bản mới thường an toàn hơn vì vector cũ và mới có thể không tương thích hoặc có cách biểu diễn khác nhau.

Một quy trình chuyển phiên bản an toàn có thể là: tạo toàn bộ chunk mới trong namespace/collection mới; xác minh số lượng, truy xuất mẫu và metadata; chuyển cấu hình truy vấn sang phiên bản mới; sau đó xóa phiên bản cũ theo chính sách lưu giữ. Nếu không thể đổi collection nguyên tử, lưu `active_index_version` trong kho cấu hình và áp dụng filter theo phiên bản đang hoạt động.

## 8. Retry, chạy đồng thời và tính nhất quán

Trong hệ thống phân tán, cùng một sự kiện có thể được giao nhiều lần. Worker có thể mất kết nối sau khi vector store đã ghi xong nhưng trước khi ứng dụng nhận phản hồi. Khi retry, ứng dụng không biết thao tác trước đã thành công hay chưa. ID xác định giúp retry nhắm đúng bản ghi, nhưng chỉ an toàn khi thao tác ghi theo ID có ngữ nghĩa cập nhật hoặc được bảo vệ bởi logic tương ứng.

Nếu hai job cùng nạp một `source_id` nhưng xử lý hai phiên bản khác nhau, chúng có thể ghi đè hoặc xóa dữ liệu của nhau. Có thể dùng khóa theo nguồn, optimistic locking bằng `source_version`, hoặc lease cho ingestion job. Trước khi xóa chunk cũ, job cần xác nhận nó vẫn là chủ sở hữu phiên bản đang cập nhật.

Không nên giả định vector store và manifest repository dùng chung một transaction. Nếu ghi vector thành công nhưng cập nhật manifest thất bại, lần chạy sau cần có khả năng đối soát và sửa trạng thái. Nếu manifest được cập nhật trước nhưng ghi vector thất bại, hệ thống có thể mất dấu các bản ghi chưa được tạo. Vì vậy, lưu trạng thái trung gian như `PROCESSING`, `INDEXED`, `RECONCILIATION_PENDING` và `FAILED` có thể giúp khôi phục.

Một cách xử lý thực tế là ghi vector trước, xác minh kết quả, rồi mới chốt manifest. Nếu thao tác xóa stale ID thất bại, giữ trạng thái `RECONCILIATION_PENDING` để retry việc xóa mà không cần tạo lại embedding cho các chunk đã thành công. Với cập nhật toàn bộ phiên bản, dùng namespace mới và chuyển con trỏ hoạt động sau khi hoàn tất giúp tránh phục vụ một chỉ mục nửa cũ nửa mới.

## 9. Xử lý xóa tài liệu và quyền truy cập

Khi tài liệu nguồn bị xóa hoặc bị thu hồi quyền, cần xóa toàn bộ chunk liên quan khỏi vector store và manifest. Dùng `source_id` cùng `tenant_id` để xác định đúng phạm vi. Nếu implementation hỗ trợ xóa theo metadata filter, vẫn cần kiểm tra cú pháp và ngữ nghĩa filter; manifest chứa danh sách ID cụ thể thường giúp việc xóa có thể kiểm chứng hơn.

ID không phải cơ chế phân quyền. Việc ID có chứa tenant hoặc được băm từ tenant không thay thế filter truy xuất. Mọi chunk vẫn cần metadata quyền truy cập, và truy vấn phải áp dụng điều kiện quyền từ danh tính đã xác thực phía máy chủ. Không cho client tự cung cấp `tenant_id` để truy cập vector.

Nếu cùng một nội dung được chia sẻ giữa hai tenant, cần cân nhắc liệu có thể dùng chung một vector hay phải lập chỉ mục riêng. ID dùng chung có thể làm phức tạp việc xóa và quyền sở hữu. Thiết kế đơn giản, an toàn thường đưa tenant vào phạm vi định danh và quản lý vòng đời độc lập cho từng tenant.

## 10. Kiểm chứng ingestion có tính lặp an toàn

Đừng chỉ kiểm tra rằng lệnh `add` không báo lỗi. Hãy kiểm chứng kết quả qua nhiều lần chạy và qua thay đổi nguồn.

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Nạp lần đầu một tài liệu | Tạo đủ ID chunk và manifest tương ứng |
| Nạp lại cùng nguồn, cùng phiên bản | ID giống nhau; không tăng số bản ghi logic hoặc số chunk trùng |
| Nạp lại sau khi job timeout nhưng lần ghi trước có thể đã thành công | Retry hội tụ về cùng tập ID mong muốn |
| Sửa nội dung trong một chunk | Chunk được cập nhật hoặc tạo phiên bản mới theo chiến lược đã chọn |
| Thêm một section | Chỉ tạo ID cho chunk mới và giữ ID các chunk không đổi nếu key ổn định |
| Xóa một section | ID của chunk đã mất được xóa sau khi ghi thành công các chunk còn lại |
| Xóa toàn bộ tài liệu | Tất cả ID thuộc nguồn được xóa và manifest được đánh dấu đã xóa |
| Hai job cùng xử lý một nguồn | Cơ chế khóa/phiên bản ngăn job cũ xóa dữ liệu của job mới |
| Đổi embedding model hoặc schema index | Dữ liệu mới nằm trong index tương thích và được chuyển đổi có kiểm soát |

Nên kiểm tra cả số lượng bản ghi logic trong vector store, danh sách ID trong manifest và kết quả truy xuất. Với provider không cho liệt kê ID dễ dàng, manifest và truy vấn theo ID hoặc metadata là căn cứ chính để xác minh. Ghi nhận số chunk mong muốn, số chunk ghi thành công, số ID stale đã xóa, số chunk bỏ qua do không đổi và số lần retry.

## 11. Tối ưu chi phí embedding và vận hành

ID ổn định cho phép so sánh `chunk_hash` trước khi gọi embedding. Nếu nội dung và cấu hình embedding không đổi, ứng dụng có thể bỏ qua bước tạo embedding và ghi lại vector. Tuy nhiên, hash nội dung cần được tính sau các bước chuẩn hóa ổn định; nếu chuẩn hóa thay đổi, cùng một nội dung có thể tạo hash khác.

Khi quyết định bỏ qua embedding, cần so sánh thêm phiên bản embedding model, kích thước vector, cách tiền xử lý và `index_version`. Cùng văn bản nhưng đổi embedding model vẫn cần tạo vector mới. Nếu thay đổi metadata quyền hoặc source URI mà nội dung không đổi, có thể chỉ cập nhật metadata nếu vector store hỗ trợ; không nên bỏ qua thay đổi quyền chỉ vì `chunk_hash` giống nhau.

Các chỉ số vận hành hữu ích gồm:

- Số chunk mới, chunk thay đổi, chunk không đổi và chunk bị xóa mỗi lần nạp.
- Tỷ lệ retry và tỷ lệ batch ghi thất bại.
- Số ID trùng hoặc va chạm được phát hiện.
- Thời gian tạo embedding, ghi vector và đối soát manifest.
- Số tài liệu ở trạng thái `RECONCILIATION_PENDING` hoặc `FAILED`.
- Chi phí embedding ước tính theo số token thực sự được gửi đến provider.

Không ghi nội dung nhạy cảm vào log để chẩn đoán ID. Có thể log `source_id` đã được che hoặc ID chunk, phiên bản, số lượng và trạng thái xử lý. Với ID được tạo từ hash, không xem ID là bí mật hoặc token xác thực; bất kỳ ai có ID cũng không được mặc nhiên có quyền đọc tài liệu.

## 12. Quy trình triển khai trong ứng dụng Spring AI

Một luồng ingestion có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Đọc nguồn và xác định source_id] --> B[Chuẩn hóa và tạo source_version]
    B --> C[Parse và chia chunk]
    C --> D[Tạo chunk_key và chunk_hash]
    D --> E[Tính deterministic chunk_id]
    E --> F[So sánh manifest]
    F --> G[Embedding và upsert chunk cần thiết]
    G --> H[Xác minh ghi thành công]
    H --> I[Đối soát và xóa stale ID]
    I --> J[Chốt manifest và trạng thái]
```

Ở mức điều phối, mã ứng dụng có thể giữ các bước chính:

```java
IngestionPlan plan = ingestionPlanner.plan(source);

List<Document> documentsToWrite = plan.changedChunks().stream()
    .map(this::toDocumentWithStableId)
    .toList();

if (!documentsToWrite.isEmpty()) {
    vectorStore.add(documentsToWrite);
}

verifyIndexedChunks(plan.changedChunks());
deleteStaleChunks(plan.staleChunkIds());
manifestRepository.commit(plan);
```

`IngestionPlan`, `ingestionPlanner`, `toDocumentWithStableId`, `verifyIndexedChunks` và `deleteStaleChunks` là logic do ứng dụng xây dựng. `VectorStore.add` là abstraction Spring AI để thêm tài liệu; cần xác minh implementation có upsert theo ID hay không và dùng API riêng nếu provider yêu cầu. `manifestRepository.commit` chỉ chạy sau khi các thao tác ghi và đối soát cần thiết đã được xác nhận.

Khi triển khai, hãy bắt đầu với một tài liệu nhỏ và kiểm tra ID qua hai lần nạp liên tiếp. Sau đó thử sửa, thêm và xóa một section; mô phỏng lỗi sau khi ghi vector nhưng trước khi chốt manifest; cuối cùng thử hai job cạnh tranh cùng một nguồn. Khi tất cả trường hợp đều hội tụ về đúng tập chunk mong muốn mà không tạo bản trùng hoặc giữ lại nội dung đã thu hồi, pipeline mới có thể được xem là có tính lặp an toàn phù hợp với yêu cầu vận hành.
