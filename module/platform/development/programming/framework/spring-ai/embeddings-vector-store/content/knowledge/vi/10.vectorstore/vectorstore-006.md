# Xóa tài liệu theo danh sách định danh

Trong hệ thống tìm kiếm ngữ nghĩa, một tài liệu nguồn thường được chia thành nhiều chunk. Mỗi chunk được lưu thành một **Document** riêng trong **VectorStore**, kèm vector và metadata. Khi người dùng xóa tài liệu, ứng dụng cần xóa tất cả các Document tương ứng khỏi kho vector để nội dung đã bị thu hồi không tiếp tục xuất hiện trong kết quả tìm kiếm.

Spring AI cung cấp thao tác xóa theo danh sách định danh thông qua **VectorStore.delete(List<String>)**. Ứng dụng truyền ID của các Document cần xóa; adapter chuyển yêu cầu đó thành thao tác phù hợp với backend. Với pipeline đã chia chunk, ID cần truyền thường là ID của từng chunk, không phải ID tài liệu nguồn, trừ khi ứng dụng chỉ lưu một Document cho mỗi tài liệu.

Vì vậy, để xóa đúng và có thể phục hồi khi gặp lỗi, ứng dụng cần duy trì liên kết giữa tài liệu nguồn và các chunk ID đã ghi. Một manifest ingestion hoặc cơ sở dữ liệu quản lý tài liệu có thể cung cấp danh sách ID đó. Quy trình xóa cần kết hợp xác thực quyền, lấy danh sách ID, chia batch, gọi VectorStore, kiểm tra kết quả và cập nhật trạng thái sau khi hoàn tất.

## 1. Xóa theo ID trong VectorStore

**VectorStore** quản lý các Document đã được embedding và lưu vào hệ thống vector. Mỗi Document có một ID dùng để nhận diện bản ghi. Khi cần xóa một hoặc nhiều bản ghi, ứng dụng gửi danh sách ID tương ứng.

API ở mức abstraction có dạng:

~~~java
Optional<Boolean> result = vectorStore.delete(List.of("chunk-id-1", "chunk-id-2"));
~~~

Trong các phiên bản Spring AI có chữ ký trả về **Optional<Boolean>**, giá trị có thể cho biết kết quả xóa nếu adapter cung cấp thông tin đó. Ứng dụng cần phân biệt:

- **Optional chứa true:** adapter báo thao tác thành công theo hợp đồng của implementation.
- **Optional chứa false:** adapter báo thao tác không thành công.
- **Optional rỗng:** không có kết quả xác nhận ở mức abstraction; cần kiểm tra hợp đồng adapter hoặc xác minh bằng cơ chế riêng của backend.

Chữ ký và hành vi chi tiết cần được đối chiếu với phiên bản Spring AI cùng adapter đang sử dụng. Không nên coi Optional rỗng là bằng chứng rằng mọi bản ghi đã được xóa.

### 1.1. ID của Document và ID của tài liệu nguồn

Hai loại ID có vai trò khác nhau:

| Định danh | Phạm vi | Dùng để |
|---|---|---|
| sourceId | Một tài liệu trong hệ thống nguồn | Nhận diện tài liệu cần xóa |
| chunkId / Document ID | Một đoạn đã lưu trong VectorStore | Xóa đúng bản ghi vector |

Ví dụ, tài liệu HANDBOOK-42 được chia thành 12 chunk. Vector store có thể chứa 12 Document với ID khác nhau. Gọi delete với một ID nguồn HANDBOOK-42 sẽ không tự động xóa 12 chunk nếu ID đó không phải ID của các Document đã lưu.

Ứng dụng cần truy vấn manifest theo sourceId để lấy danh sách chunkId, sau đó truyền các chunkId này cho VectorStore.

### 1.2. Xóa nhiều ID trong một lần gọi

Khi một tài liệu có nhiều chunk, có thể truyền nhiều ID trong cùng một danh sách. Điều này giảm số lần gọi backend và thuận tiện cho việc xóa theo batch.

~~~java
List<String> chunkIds = List.of(
        "handbook-42-chunk-001",
        "handbook-42-chunk-002",
        "handbook-42-chunk-003"
);

Optional<Boolean> result = vectorStore.delete(chunkIds);
~~~

Không nên giả định mọi backend đều nhận được danh sách có kích thước không giới hạn. Cần chọn batch size theo adapter, giới hạn truy vấn, kích thước request và khả năng xử lý của database.

## 2. Lưu danh sách chunk ID để có thể xóa tài liệu

VectorStore thường được tối ưu cho truy xuất theo vector. Nó không nhất thiết là nơi quản lý đầy đủ vòng đời tài liệu nguồn. Để xóa toàn bộ chunk của một tài liệu, ứng dụng nên lưu quan hệ sourceId với chunkId ở một manifest hoặc cơ sở dữ liệu nghiệp vụ.

Một manifest có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| tenantId | Phạm vi khách hàng hoặc tổ chức sở hữu dữ liệu |
| sourceId | ID tài liệu gốc |
| sourceVersion | Phiên bản tài liệu đã nạp |
| chunkId | ID của Document đã ghi vào VectorStore |
| chunkerVersion | Phiên bản thuật toán chia chunk |
| embeddingProfile | Mô hình và cấu hình embeddings |
| status | Trạng thái ingestion hoặc deletion |
| deletedAt | Thời điểm hoàn tất xóa nếu có |

Khi pipeline ghi các Document, cần lưu lại chính xác ID đã gửi đến VectorStore. Nếu ID được tạo theo chiến lược ổn định, manifest giúp tái tạo và kiểm tra danh sách ID; nếu ID được cấp ngẫu nhiên, manifest cần lưu từng ID thực tế để dùng khi xóa.

### 2.1. Quan hệ một nguồn với nhiều Document

~~~mermaid
flowchart TD
    A["Tài liệu nguồn: HANDBOOK-42"] --> B["Manifest"]
    B --> C["chunk-001"]
    B --> D["chunk-002"]
    B --> E["chunk-003"]
    C --> V[("VectorStore")]
    D --> V
    E --> V
    X["Yêu cầu xóa tài liệu"] --> B
    B --> L["Danh sách chunk ID"]
    L --> R["VectorStore.delete(ids)"]
    R --> V
~~~

Manifest là nguồn đối chiếu để biết những Document nào được tạo từ một tài liệu nguồn. Không nên đoán ID bằng cách tự tạo lại chunk tại thời điểm xóa, vì thuật toán chunking có thể đã thay đổi kể từ lần ingestion.

### 2.2. Nếu không có manifest

Nếu hệ thống chưa lưu danh sách chunk ID, có thể cân nhắc những phương án sau tùy khả năng backend:

- Dùng metadata chứa sourceId và cơ chế xóa theo filter nếu adapter hỗ trợ.
- Truy vấn backend để tìm các ID có metadata sourceId tương ứng, sau đó xóa theo danh sách ID.
- Xây dựng tác vụ backfill manifest từ dữ liệu hiện có trước khi triển khai chức năng xóa.

Không phải mọi VectorStore adapter đều hỗ trợ cùng một dạng filter hoặc xóa theo biểu thức. Nếu API chung hoặc adapter không cung cấp thao tác phù hợp, cần dùng khả năng riêng của backend trong một lớp tích hợp được kiểm soát.

Không nên tải toàn bộ vector về ứng dụng chỉ để lọc sourceId nếu backend có thể thực hiện lọc ở phía máy chủ. Cách đó tốn băng thông, bộ nhớ và thời gian, đồng thời có thể làm lộ nội dung không cần thiết.

## 3. Quy trình xóa tài liệu hoàn chỉnh

Xóa tài liệu cần xử lý cả dữ liệu trong vector store và trạng thái quản lý nguồn. Một quy trình điển hình gồm:

1. Xác thực người yêu cầu và kiểm tra họ có quyền xóa tài liệu trong tenant hoặc phạm vi tương ứng.
2. Tìm manifest bằng tenantId và sourceId.
3. Chuyển trạng thái tài liệu sang DELETING để ngăn pipeline khác tiếp tục nạp hoặc cập nhật cùng tài liệu.
4. Lấy toàn bộ chunk ID đã ghi, loại bỏ ID trùng và kiểm tra danh sách.
5. Chia danh sách thành batch phù hợp với adapter.
6. Gọi **VectorStore.delete(batchIds)** cho từng batch.
7. Xử lý kết quả, retry có kiểm soát và xác minh những trường hợp adapter không cung cấp xác nhận.
8. Chỉ khi các batch đạt điều kiện hoàn tất, đánh dấu manifest đã xóa và cập nhật trạng thái tài liệu.

~~~mermaid
flowchart TD
    A["Yêu cầu xóa sourceId"] --> B["Xác thực và kiểm tra quyền"]
    B --> C["Đọc manifest"]
    C --> D["Đánh dấu DELETING"]
    D --> E["Lấy và khử trùng chunk ID"]
    E --> F["Chia danh sách thành batch"]
    F --> G["VectorStore.delete(batch)"]
    G --> H{"Có xác nhận thành công?"}
    H -->|Có| I["Xử lý batch tiếp theo"]
    H -->|Không hoặc lỗi| J["Retry / xác minh backend"]
    J --> K{"Đã xác minh xóa?"}
    K -->|Chưa| L["Giữ trạng thái DELETING và ghi lỗi"]
    K -->|Rồi| I
    I --> M{"Còn batch?"}
    M -->|Có| G
    M -->|Không| N["Đánh dấu DELETED"]
~~~

Trạng thái DELETING giúp các worker ingestion biết tài liệu đang trong quá trình xóa. Nếu không có bước khóa hoặc kiểm soát đồng thời, một worker có thể thêm lại chunk ngay sau khi thao tác delete hoàn tất.

## 4. Ví dụ Java: xóa tài liệu theo manifest

Ví dụ sau minh họa service lấy chunk ID từ manifest, chia batch và gọi VectorStore. Repository và bước xác minh được biểu diễn bằng interface thuộc ứng dụng vì cấu trúc lưu manifest và khả năng xác minh phụ thuộc hệ thống cụ thể.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

record DocumentManifest(
        String tenantId,
        String sourceId,
        List<String> chunkIds
) {
}

interface DocumentManifestRepository {
    Optional<DocumentManifest> find(String tenantId, String sourceId);

    void markDeleting(String tenantId, String sourceId);

    void markDeleted(String tenantId, String sourceId, Instant deletedAt);

    void recordDeletionFailure(
            String tenantId,
            String sourceId,
            String message
    );
}

interface VectorDeletionVerifier {
    boolean areAbsent(List<String> ids);
}

@Service
public class DocumentDeletionService {

    private static final int BATCH_SIZE = 100;

    private final VectorStore vectorStore;
    private final DocumentManifestRepository manifestRepository;
    private final VectorDeletionVerifier deletionVerifier;

    public DocumentDeletionService(
            VectorStore vectorStore,
            DocumentManifestRepository manifestRepository,
            VectorDeletionVerifier deletionVerifier
    ) {
        this.vectorStore = vectorStore;
        this.manifestRepository = manifestRepository;
        this.deletionVerifier = deletionVerifier;
    }

    public void deleteDocument(String tenantId, String sourceId) {
        DocumentManifest manifest = manifestRepository
                .find(tenantId, sourceId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Document not found"));

        manifestRepository.markDeleting(tenantId, sourceId);

        List<String> ids = manifest.chunkIds().stream()
                .filter(id -> id != null && !id.isBlank())
                .distinct()
                .toList();

        try {
            for (int start = 0; start < ids.size(); start += BATCH_SIZE) {
                int end = Math.min(start + BATCH_SIZE, ids.size());
                List<String> batch = ids.subList(start, end);

                Optional<Boolean> result = vectorStore.delete(batch);

                if (result.isPresent() && !result.get()) {
                    throw new IllegalStateException(
                            "VectorStore reported deletion failure");
                }

                if (result.isEmpty()
                        && !deletionVerifier.areAbsent(batch)) {
                    throw new IllegalStateException(
                            "Deletion could not be confirmed for batch");
                }
            }

            manifestRepository.markDeleted(
                    tenantId,
                    sourceId,
                    Instant.now()
            );
        } catch (RuntimeException exception) {
            manifestRepository.recordDeletionFailure(
                    tenantId,
                    sourceId,
                    exception.getMessage()
            );
            throw exception;
        }
    }
}
~~~

Ví dụ giả định:

- Manifest đã lưu ID của từng chunk thực tế được ghi vào vector store.
- Repository lọc đồng thời theo tenantId và sourceId.
- **VectorDeletionVerifier** có cách xác minh phù hợp với backend, chẳng hạn truy vấn trực tiếp theo ID hoặc kiểm tra trạng thái xóa.
- Batch size 100 chỉ là giá trị minh họa, cần cấu hình theo adapter và tải thực tế.

Đoạn code cho thấy cách xử lý giá trị Optional: nếu adapter trả về false thì xem là thất bại; nếu không có kết quả xác nhận thì cần bước verify. Trong một ứng dụng cụ thể, verifier có thể không cần thiết nếu adapter cung cấp kết quả xác nhận đáng tin cậy và đã được kiểm thử.

Lưu ý về transaction: không nên giả định một transaction của cơ sở dữ liệu manifest có thể rollback thao tác xóa ở một vector database bên ngoài. Trong ví dụ, trạng thái DELETING và thông tin lỗi cần được lưu bền vững. Có thể triển khai mỗi lần cập nhật manifest trong transaction riêng, kết hợp outbox hoặc workflow để phục hồi sau lỗi.

## 5. Xóa theo batch và giới hạn backend

Một tài liệu có thể được chia thành hàng trăm hoặc hàng nghìn chunk. Gửi toàn bộ ID trong một request có thể vượt giới hạn số tham số, kích thước payload hoặc thời gian xử lý của backend.

### 5.1. Chọn batch size

Batch size cần cân bằng:

- Số ID tối đa mà adapter hoặc backend hỗ trợ.
- Kích thước request và giới hạn tham số của database.
- Thời gian xử lý và timeout.
- Tải đồng thời từ các tác vụ ingestion, retrieval và deletion.
- Khả năng retry khi một batch gặp lỗi.

Batch quá nhỏ làm tăng số lần gọi và overhead. Batch quá lớn làm request nặng, tăng khả năng timeout và khó xác định phạm vi lỗi.

Nên đặt batch size trong cấu hình, đo thời gian xử lý và tỷ lệ lỗi trên dữ liệu thực tế. Không sao chép một con số cố định giữa các backend.

### 5.2. Xử lý danh sách ID trước khi gửi

Trước khi gọi delete:

- Loại bỏ ID null hoặc rỗng.
- Khử trùng ID để giảm thao tác thừa.
- Giữ thứ tự ổn định nếu cần ghi log và đối chiếu.
- Chỉ lấy ID thuộc đúng sourceId và tenant đã được xác thực.
- Chia danh sách theo giới hạn adapter.

Không đưa trực tiếp danh sách ID từ request của người dùng vào vector store mà chưa xác minh quyền sở hữu. Người dùng có thể đoán hoặc gửi ID của tài liệu thuộc tenant khác.

### 5.3. Theo dõi tiến độ theo batch

Với tài liệu lớn, nên ghi nhận:

| Trường | Mục đích |
|---|---|
| deletionJobId | Nhận diện tác vụ xóa |
| sourceId | Tài liệu đang được xóa |
| totalIds | Tổng số chunk ID cần xóa |
| completedIds | Số ID đã xử lý thành công hoặc xác minh vắng mặt |
| currentBatch | Batch đang xử lý |
| retryCount | Số lần thử lại |
| lastError | Lỗi gần nhất |
| updatedAt | Thời điểm cập nhật tiến độ |

Thông tin này giúp tác vụ có thể tiếp tục sau timeout hoặc restart mà không cần bắt đầu lại từ đầu.

## 6. Idempotency, retry và xử lý lỗi

Một thao tác xóa có thể bị gọi nhiều lần do người dùng gửi lại request, message queue phát lại sự kiện hoặc worker khởi động lại sau lỗi. Quy trình nên được thiết kế để lần chạy lại không làm hỏng trạng thái.

### 6.1. Xóa lặp lại

Ứng dụng nên coi việc xóa một ID đã không còn tồn tại là trạng thái đích đã đạt được, nếu hợp đồng backend xác nhận hành vi đó. Tuy nhiên, không nên mặc định mọi adapter phản hồi giống nhau khi xóa ID không tồn tại.

Để hỗ trợ idempotency:

- Dùng sourceId và deletionJobId ổn định cho yêu cầu xóa.
- Lưu danh sách ID dự kiến và tiến độ từng batch.
- Chỉ đánh dấu hoàn tất khi tất cả ID đạt điều kiện xóa hoặc xác minh vắng mặt.
- Khi retry, gửi lại batch chưa được xác nhận hoặc xác minh lại batch có trạng thái không rõ.
- Không xóa manifest trước khi hoàn tất bước xóa vector.

### 6.2. Phân loại lỗi

| Loại lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Lỗi tạm thời | Timeout, mất kết nối, giới hạn tải | Retry có backoff và giới hạn số lần |
| Lỗi cấu hình | Sai tên collection, thiếu quyền database | Dừng retry tự động kéo dài, cảnh báo vận hành |
| ID không hợp lệ | ID null, sai định dạng hoặc ngoài namespace | Ghi lỗi đầu vào và không gửi batch |
| Kết quả không rõ | Request timeout sau khi backend có thể đã xóa | Xác minh trạng thái trước khi quyết định retry |
| Lỗi một phần | Một số batch thành công, batch khác thất bại | Giữ trạng thái DELETING và tiếp tục từ batch chưa hoàn tất |

### 6.3. Timeout không có nghĩa là thao tác thất bại

Nếu client timeout, backend có thể đã thực hiện xóa nhưng phản hồi không đến được ứng dụng. Gửi lại thao tác thường là lựa chọn phù hợp nếu delete theo ID có tính idempotent ở adapter đó; tuy nhiên, cần xác minh hợp đồng và kiểm tra kết quả sau retry.

Không nên chuyển trạng thái tài liệu thành DELETED chỉ vì request không ném exception. Cũng không nên đánh dấu thất bại vĩnh viễn chỉ vì client không nhận được phản hồi. Cần phân biệt trạng thái thành công, thất bại và chưa xác định.

## 7. Cập nhật manifest và nguồn dữ liệu

Xóa vector là một phần trong vòng đời tài liệu. Tùy yêu cầu nghiệp vụ, ứng dụng có thể cần xóa hoặc đánh dấu xóa thêm:

- Manifest ingestion.
- Bản sao tài liệu trong object storage.
- Bản ghi trong cơ sở dữ liệu nghiệp vụ.
- Cache hoặc chỉ mục tìm kiếm khác.
- Nội dung đã được sao chép sang collection hoặc index generation khác.

Thứ tự thực hiện phụ thuộc chính sách giữ dữ liệu. Nếu xóa file nguồn trước khi hoàn tất xóa vector, ứng dụng có thể mất thông tin cần để tìm danh sách chunk ID. Vì vậy, nên giữ manifest và thông tin định danh cho đến khi các bước cần thiết hoàn tất.

### 7.1. Soft delete và hard delete

**Soft delete** đánh dấu tài liệu không còn được sử dụng nhưng vẫn giữ metadata phục vụ audit hoặc phục hồi theo chính sách. **Hard delete** loại bỏ bản ghi vector và dữ liệu liên quan khỏi hệ thống lưu trữ theo khả năng backend.

Soft delete trong manifest không tự động ngăn vector xuất hiện trong truy vấn. Nếu chọn soft delete, cần bảo đảm retrieval luôn lọc trạng thái hoặc quyền truy cập ở phía máy chủ. Nếu yêu cầu là xóa khỏi kết quả tìm kiếm, cần xóa vector hoặc có cơ chế chặn truy xuất đáng tin cậy trong thời gian chờ xóa.

### 7.2. Xóa trên nhiều index hoặc generation

Một tài liệu có thể tồn tại trong nhiều vector store, collection hoặc generation khi hệ thống triển khai re-embedding. Yêu cầu xóa cần xác định phạm vi:

- Chỉ index đang phục vụ truy vấn.
- Cả index cũ và index mới trong thời gian chuyển đổi.
- Các bản sao phục vụ môi trường hoặc tenant khác theo chính sách.

Manifest nên theo dõi embedding profile và generation để có thể tìm đủ các bản ghi cần xóa. Xóa một chunk ID trong một collection không có nghĩa dữ liệu đã biến mất khỏi mọi bản sao.

## 8. Bảo mật khi xóa theo ID

ID thường không phải bí mật và không nên được xem là cơ chế phân quyền. API xóa phải xác thực người gọi và kiểm tra quyền trên tài liệu nguồn trước khi lấy chunk ID.

Một số nguyên tắc:

- Tra manifest theo cả tenantId và sourceId.
- Lấy danh sách chunk ID từ dữ liệu phía máy chủ, không tin danh sách tùy ý do client gửi.
- Ghi nhận ai yêu cầu xóa, thời điểm và lý do theo chính sách audit.
- Không đưa nội dung tài liệu hoặc vector đầy đủ vào log xóa nếu không cần thiết.
- Giới hạn quyền database/service account ở đúng collection hoặc bảng cần thao tác.
- Kiểm thử trường hợp người dùng tenant A gửi sourceId hoặc chunkId của tenant B.

Nếu metadata filter được dùng để xóa, biểu thức lọc phải được tạo từ dữ liệu đã xác thực. Không ghép chuỗi filter trực tiếp từ input người dùng.

## 9. Kiểm chứng kết quả xóa

Một lời gọi delete thành công ở tầng client không phải lúc nào cũng chứng minh mọi bản sao đã biến mất khỏi hệ thống. Tùy backend, index có thể cập nhật bất đồng bộ hoặc có replica và cache.

Các cách kiểm chứng có thể gồm:

- Đọc trạng thái trả về từ adapter nếu có.
- Truy vấn theo ID sau khi xóa để xác nhận bản ghi không còn.
- Kiểm tra số lượng bản ghi hoặc trạng thái trong backend bằng công cụ quản trị phù hợp.
- Chạy truy vấn tìm kiếm có điều kiện trên sourceId để xác nhận nội dung không còn được trả về.
- Kiểm tra các collection/index generation khác nếu hệ thống dùng nhiều nơi lưu.

Không phải mọi VectorStore đều cung cấp API đọc trực tiếp theo ID. Khi đó, dùng adapter hoặc công cụ backend để xác minh theo cách được hỗ trợ. Không lấy việc similarity search không trả về một chunk làm bằng chứng tuyệt đối nếu truy vấn kiểm chứng không bảo đảm tìm đúng ID đó.

Nên ghi rõ trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| REQUESTED | Đã tiếp nhận yêu cầu |
| DELETING | Đang xử lý các ID |
| PARTIALLY_DELETED | Một phần batch đã hoàn tất |
| DELETE_UNCONFIRMED | Đã gửi yêu cầu nhưng chưa xác minh được |
| DELETED | Tất cả ID đạt điều kiện hoàn tất theo chính sách |
| DELETE_FAILED | Có lỗi cần can thiệp hoặc retry |

Các tên trạng thái là ví dụ cho workflow của ứng dụng, không phải enum bắt buộc của Spring AI.

## 10. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Xóa sourceId nhưng chunk vẫn còn | Truyền ID tài liệu nguồn thay vì các Document ID | Tra manifest và xóa toàn bộ chunk ID |
| Chỉ một phần tài liệu biến mất | Chỉ xử lý batch đầu hoặc batch sau gặp lỗi | Theo dõi tiến độ và tiếp tục từ batch chưa hoàn tất |
| Xóa xong nhưng tài liệu được nạp lại | Worker ingestion vẫn chạy hoặc nhận sự kiện cũ | Dùng trạng thái DELETING/DELETED và khóa đồng bộ |
| Request timeout nhưng không biết đã xóa chưa | Backend đã xử lý nhưng client mất phản hồi | Xác minh trạng thái rồi mới retry hoặc hoàn tất |
| Xóa nhầm dữ liệu tenant khác | Không lọc manifest theo tenant hoặc tin ID từ client | Tạo danh sách ID phía máy chủ sau khi kiểm tra quyền |
| Không thể xác nhận kết quả | Adapter không trả trạng thái hoặc không có API kiểm tra | Dùng verifier phù hợp với backend |
| Manifest mất trước khi vector bị xóa | Xóa metadata quản lý quá sớm | Giữ manifest cho đến khi hoàn tất hoặc có bản lưu phục hồi |
| Nội dung vẫn xuất hiện từ index cũ | Chỉ xóa collection hiện hành | Theo dõi generation và xóa mọi bản sao trong phạm vi chính sách |

## 11. Checklist triển khai

- Xác định rõ sourceId và Document/chunk ID.
- Duy trì manifest ánh xạ tài liệu nguồn tới tất cả chunk ID đã ghi.
- Tra manifest theo tenant và source sau khi xác thực quyền.
- Khử trùng và kiểm tra danh sách ID trước khi gửi.
- Chọn batch size theo giới hạn adapter/backend.
- Đọc và xử lý kết quả **VectorStore.delete(...)** theo đúng phiên bản Spring AI.
- Phân biệt thành công, thất bại và kết quả chưa xác định.
- Retry có backoff và lưu tiến độ để phục hồi sau lỗi.
- Ngăn ingestion ghi lại tài liệu trong khi đang xóa.
- Chỉ đánh dấu DELETED khi mọi ID đạt điều kiện hoàn tất.
- Kiểm tra các collection/index generation và bản sao liên quan.
- Ghi audit event mà không làm lộ nội dung nhạy cảm.

## 12. Kết luận

Spring AI cung cấp **VectorStore.delete(List<String>)** để xóa Document theo danh sách ID. Trong hệ thống có chunking, ứng dụng cần lấy đúng ID của từng chunk từ manifest gắn với tài liệu nguồn. ID nguồn và ID Document có phạm vi khác nhau; truyền nhầm loại ID có thể khiến thao tác xóa không loại bỏ được các vector cần thiết.

Một quy trình xóa đáng tin cậy cần xác thực quyền, tra manifest, khóa hoặc đánh dấu tài liệu đang xóa, xử lý danh sách theo batch, kiểm tra kết quả, retry có kiểm soát và chỉ cập nhật trạng thái hoàn tất sau khi xác minh. Cũng cần tính đến nhiều index, bản sao, ingestion đồng thời và chính sách lưu giữ dữ liệu.

Khi quản lý đầy đủ liên kết sourceId với chunk ID và trạng thái deletion, ứng dụng Spring AI có thể loại bỏ nội dung không còn hợp lệ khỏi vector store, giảm kết quả lỗi thời và duy trì vòng đời dữ liệu có thể kiểm soát.
