# Cập nhật tài liệu, dọn đoạn cũ và chứng minh nhập lại không tạo trùng

Trong hệ thống RAG, một tài liệu thường được chia thành nhiều đoạn (*chunk*) trước khi tạo embedding và lưu vào `VectorStore`. Khi nội dung nguồn thay đổi, số lượng và ranh giới đoạn cũng có thể thay đổi. Nếu chỉ thêm các đoạn mới, những đoạn cũ không còn thuộc tài liệu vẫn nằm trong kho vector. Khi người dùng tìm kiếm, hệ thống có thể trả về nội dung lỗi thời hoặc nhiều kết quả gần trùng nhau.

Bài thực hành này xây dựng một quy trình cập nhật tài liệu có thể chạy lặp lại an toàn: tạo ID xác định cho từng đoạn, ghi nhận danh sách ID đã nạp, thêm phiên bản mới, xóa các đoạn không còn cần thiết và kiểm chứng rằng nhập lại cùng một nội dung không làm tăng số bản ghi.

Nội dung thuộc chương **Thực hành** của module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`. Module sử dụng Spring AI để tạo embedding, lưu vector và tìm kiếm theo mức tương đồng ngữ nghĩa qua `EmbeddingModel` và `VectorStore`; các khái niệm về tài liệu, chunking, metadata/filter và PGvector được kết hợp trong lab này để xử lý vòng đời dữ liệu. Các chữ ký API hoặc ngữ nghĩa upsert có thể khác theo phiên bản Spring AI và vector store; hãy xác minh với backend đang cấu hình trong dự án.

## 1. Mục tiêu và tình huống thực hành

Giả sử ứng dụng lưu tài liệu hướng dẫn triển khai có các thuộc tính:

```text
tenant_id = tenant-a
source_id = deployment-handbook
```

Phiên bản đầu tiên có bốn đoạn. Sau khi nhóm cập nhật nội dung, tài liệu chỉ còn hai đoạn. Ta cần bảo đảm:

1. Mỗi đoạn có ID xác định từ tenant, nguồn, phiên bản nội dung, phiên bản chunker, vị trí và nội dung đoạn.
2. Chạy lại cùng một tài liệu với cùng cấu hình tạo đúng các ID cũ.
3. Nếu nội dung hoặc chính sách chia đoạn thay đổi, hệ thống nhận diện được tập đoạn mới.
4. Sau khi phiên bản mới được ghi thành công, các ID cũ không còn được lưu hoặc truy xuất.
5. Nếu quy trình thất bại giữa chừng, lần chạy tiếp theo có thể tiếp tục mà không tạo bản ghi trùng.

Kết quả mong đợi:

| Lần chạy | Số đoạn mong đợi | Thay đổi |
|---|---:|---|
| Nạp lần đầu v1 | 4 | Thêm 4 đoạn |
| Nạp lại v1 | 4 | Không thêm hoặc xóa đoạn |
| Cập nhật v2 | 2 | Thêm 2 đoạn mới, xóa 4 đoạn cũ |
| Nạp lại v2 | 2 | Không thêm hoặc xóa đoạn |

## 2. Hiểu luồng cập nhật

Một quy trình ingest có thể chia thành các bước: chuẩn hóa nội dung, xác định phiên bản nguồn, chia đoạn, tạo ID, ghi manifest, ghi vector, dọn ID cũ và xác nhận phiên bản hiện hành.

```mermaid
flowchart TD
    A["Nhận tài liệu và tenant/source"] --> B["Chuẩn hóa nội dung"]
    B --> C["Tính source_version"]
    C --> D["Chunk theo chunker_version"]
    D --> E["Tạo ID xác định cho từng chunk"]
    E --> F["Đối chiếu manifest hiện tại"]
    F --> G["Lưu trạng thái pending"]
    G --> H["VectorStore.add các chunk mới"]
    H --> I["VectorStore.delete các ID cũ"]
    I --> J["Cập nhật manifest và active version"]
    J --> K["Hoàn tất"]
```

Thứ tự thêm phiên bản mới trước rồi mới xóa phiên bản cũ giúp tránh khoảng trống dữ liệu khi bước thêm mới thất bại. Trong khoảng thời gian giữa hai thao tác, có thể tồn tại cả hai phiên bản. Với lab tuần tự, ta hoàn tất cleanup trước khi xác nhận lần cập nhật đã xong. Hệ thống cần tính nhất quán nghiêm ngặt hơn nên bổ sung cơ chế version switch hoặc namespace/collection riêng để điều khiển khả năng hiển thị của phiên bản.

`VectorStore` cung cấp các thao tác lưu trữ phổ biến, nhưng không phải backend nào cũng có cùng ngữ nghĩa upsert, transaction hoặc delete. Một yêu cầu quan trọng của lab là xác minh backend được chọn xử lý việc thêm lại cùng ID như thế nào. Nếu backend không upsert theo ID, cần dùng cơ chế upsert đặc thù của backend hoặc một adapter có khả năng bảo đảm tính lặp an toàn.

## 3. Chuẩn bị môi trường

Lab cần một ứng dụng Spring Boot đã cấu hình Spring AI, một `EmbeddingModel` và một `VectorStore`. Có thể dùng PGvector để quan sát trực tiếp các bản ghi trong PostgreSQL. Trong test, nên thay embedding provider từ xa bằng embedding model giả có số chiều cố định để tránh phụ thuộc mạng và chi phí.

Các dependency thường có trong dự án:

```groovy
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-vector-store-pgvector")
    // Chọn starter EmbeddingModel phù hợp với provider của dự án.
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:postgresql")
}
```

Tên artifact và cách cấu hình PGvector phụ thuộc dòng phiên bản Spring AI. Hãy dùng BOM tương ứng và giữ các starter cùng một phiên bản tương thích. Database kiểm thử phải có extension `vector` và schema được khởi tạo theo cấu hình `PgVectorStore` của dự án.

Trong các ví dụ, giả định ứng dụng đã inject được:

```java
private final VectorStore vectorStore;
```

Và có một bộ chia đoạn được cấu hình cố định. Để làm rõ phần cập nhật, ví dụ đầu tiên dùng các đoạn cố định thay vì phụ thuộc vào thuật toán chunking. Sau khi kiểm chứng quy trình, thay bộ chia đoạn mẫu bằng `TokenTextSplitter` hoặc splitter riêng của dự án và quản lý phiên bản cấu hình đó.

## 4. Chuẩn bị dữ liệu v1 và v2

Tạo hai nội dung đại diện cho cùng một tài liệu. Bốn đoạn của v1:

```java
List<String> version1Chunks = List.of(
    "Sổ tay triển khai: chuẩn bị môi trường và quyền truy cập.",
    "Kiểm tra cấu hình database và kết nối dịch vụ.",
    "Triển khai ứng dụng, sau đó kiểm tra health endpoint.",
    "Nếu triển khai lỗi, xem log và thực hiện rollback."
);
```

Phiên bản mới rút gọn còn hai đoạn:

```java
List<String> version2Chunks = List.of(
    "Sổ tay triển khai: xác nhận quyền, database và cấu hình dịch vụ.",
    "Triển khai ứng dụng, kiểm tra health endpoint và rollback khi cần."
);
```

Trong ứng dụng thật, `version1Chunks` và `version2Chunks` được sinh từ nội dung tài liệu qua cùng một quy trình chuẩn hóa và splitter. Điều quan trọng là cùng một nội dung cùng cấu hình phải cho cùng ranh giới chunk. Nếu thuật toán hoặc tham số chia đoạn thay đổi, cập nhật `chunker_version` để hệ thống nhận ra tập ID mới.

## 5. Tạo source version và chunk ID xác định

Không nên dùng UUID ngẫu nhiên mới cho mỗi lần ingest. UUID ngẫu nhiên khiến cùng một đoạn có ID khác sau mỗi lần chạy, vì vậy vector store có thể tích lũy nhiều bản ghi cho cùng nội dung.

Ta tạo `source_version` từ nội dung nguồn đã chuẩn hóa bằng SHA-256. Sau đó tạo ID của mỗi chunk từ các thành phần:

```text
tenant_id
source_id
source_version
chunker_version
chunk_index
chunk_content_hash
```

Với cùng một đầu vào, các thành phần này không đổi và ID được sinh ra giống nhau. Khi nội dung nguồn thay đổi, `source_version` thay đổi; khi thuật toán hoặc cấu hình chia đoạn thay đổi, `chunker_version` thay đổi. Hai trường hợp đều làm ID của tập chunk mới khác tập cũ.

Ví dụ helper tạo hash:

```java
public final class ContentHash {

    private ContentHash() {}

    public static byte[] sha256(byte[] input) {
        try {
            return MessageDigest.getInstance("SHA-256").digest(input);
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }

    public static String sha256Hex(String value) {
        return HexFormat.of().formatHex(
            sha256(value.getBytes(StandardCharsets.UTF_8)));
    }
}
```

Với PGvector, cột ID mặc định thường dùng kiểu UUID. Hàm sau lấy 128 bit đầu của SHA-256 và đặt version/variant bits theo dạng UUID v8 để tạo UUID xác định, phù hợp với cột UUID:

```java
public final class ChunkIdentity {

    private ChunkIdentity() {}

    public static String create(
            String tenantId,
            String sourceId,
            String sourceVersion,
            String chunkerVersion,
            int chunkIndex,
            String chunkContentHash) {

        ByteArrayOutputStream identityBytes = new ByteArrayOutputStream();
        try (DataOutputStream data = new DataOutputStream(identityBytes)) {
            writePart(data, tenantId);
            writePart(data, sourceId);
            writePart(data, sourceVersion);
            writePart(data, chunkerVersion);
            data.writeInt(chunkIndex);
            writePart(data, chunkContentHash);
        } catch (IOException exception) {
            throw new UncheckedIOException(exception);
        }

        byte[] hash = ContentHash.sha256(identityBytes.toByteArray());
        ByteBuffer buffer = ByteBuffer.wrap(hash);
        long mostSignificant = buffer.getLong();
        long leastSignificant = buffer.getLong();

        // UUID version 8 (custom) và RFC variant.
        mostSignificant = (mostSignificant & 0xffffffffffff0fffL)
            | 0x0000000000008000L;
        leastSignificant = (leastSignificant & 0x3fffffffffffffffL)
            | 0x8000000000000000L;

        return new UUID(mostSignificant, leastSignificant).toString();
    }

    private static void writePart(DataOutputStream data, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        data.writeInt(bytes.length);
        data.write(bytes);
    }
}
```

Các trường được mã hóa theo thứ tự cố định với length-prefix để tránh nhập nhằng dấu phân cách. Chuẩn hóa Unicode và nội dung phải được thực hiện nhất quán trước khi băm. Nếu backend hỗ trợ ID chuỗi tùy ý thay vì UUID, có thể dùng trực tiếp hash SHA-256 đầy đủ.

## 6. Tạo Document cùng metadata

Mỗi `Document` lưu vào Spring AI cần có ID xác định và metadata đủ để truy nguyên nguồn. Không để `VectorStore` tự tạo ID ngẫu nhiên nếu ứng dụng cần đối chiếu các lần ingest.

```java
public List<Document> toDocuments(
        String tenantId,
        String sourceId,
        String sourceVersion,
        String chunkerVersion,
        List<String> chunks) {

    List<Document> documents = new ArrayList<>();

    for (int index = 0; index < chunks.size(); index++) {
        String text = chunks.get(index);
        String contentHash = ContentHash.sha256Hex(text);
        String id = ChunkIdentity.create(
            tenantId,
            sourceId,
            sourceVersion,
            chunkerVersion,
            index,
            contentHash
        );

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("tenant_id", tenantId);
        metadata.put("source_id", sourceId);
        metadata.put("source_version", sourceVersion);
        metadata.put("chunker_version", chunkerVersion);
        metadata.put("chunk_index", index);
        metadata.put("chunk_count", chunks.size());
        metadata.put("content_hash", contentHash);

        documents.add(Document.builder()
            .id(id)
            .text(text)
            .metadata(metadata)
            .build());
    }

    return documents;
}
```

Các import chính trong ví dụ gồm `org.springframework.ai.document.Document`, `java.util.*`, `java.nio.*`, `java.nio.charset.StandardCharsets`, `java.security.*` và `java.io.*`. `HexFormat` có từ Java 17. Nếu dự án dùng Java cũ hơn, có thể dùng một hàm chuyển byte sang chuỗi hex tương ứng.

Không lấy `tenant_id` từ metadata do người tải tài liệu tự gửi lên. Giá trị tenant phải đến từ ngữ cảnh xác thực/ủy quyền đã được ứng dụng xác minh. `source_id` cũng cần được kiểm tra quyền sở hữu trước khi cập nhật hoặc xóa.

## 7. Lưu manifest để biết đoạn nào đang tồn tại

`VectorStore` lưu nội dung và vector phục vụ tìm kiếm. Ứng dụng vẫn cần một manifest để biết tập ID nào thuộc về một tài liệu và phiên bản nào đang được quản lý. Manifest có thể nằm trong PostgreSQL cùng hệ thống hoặc một database nghiệp vụ phù hợp.

Một schema tối giản:

```sql
CREATE TABLE rag_source_state (
    tenant_id          text        NOT NULL,
    source_id          text        NOT NULL,
    active_version     text        NOT NULL,
    chunker_version    text        NOT NULL,
    updated_at         timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, source_id)
);

CREATE TABLE rag_chunk_manifest (
    tenant_id          text        NOT NULL,
    source_id          text        NOT NULL,
    source_version     text        NOT NULL,
    chunker_version    text        NOT NULL,
    chunk_id           uuid        NOT NULL,
    chunk_index        integer     NOT NULL,
    state              text        NOT NULL
        CHECK (state IN ('PENDING', 'ACTIVE', 'CLEANUP_PENDING')),
    PRIMARY KEY (tenant_id, source_id, source_version, chunk_id),
    UNIQUE (tenant_id, source_id, source_version, chunk_index)
);

CREATE INDEX idx_rag_chunk_manifest_source
    ON rag_chunk_manifest (tenant_id, source_id, state);
```

Manifest có thể dùng các trạng thái `PENDING`, `ACTIVE` và `CLEANUP_PENDING`. Trước khi gọi `VectorStore.add`, ghi nhận tập ID dự kiến ở trạng thái pending để lần chạy sau biết thao tác nào đã bắt đầu. Sau khi ghi vector và cleanup thành công, cập nhật source state, đánh dấu tập mới active và xóa manifest cũ trong một transaction của database quản lý manifest. Hàm `findActiveChunkIds` cần trả về cả các hàng `ACTIVE` và `CLEANUP_PENDING` thuộc phiên bản đang hoạt động, để lần retry tiếp tục dọn những ID đã được đánh dấu chờ cleanup.

Manifest trong ví dụ lưu ID và trạng thái, không lưu toàn bộ nội dung chunk. Job reconcile phải đọc lại đúng revision bất biến của tài liệu rồi chạy lại cùng phiên bản chunker, hoặc lưu nội dung chunk vào vùng staging có thời hạn và quyền truy cập phù hợp. Không lấy phiên bản mới nhất của nguồn nếu nội dung đã thay đổi sau khi run pending được tạo. `savePending` cần ghi tập ID theo cách lặp an toàn, chẳng hạn insert-on-conflict, để retry không tạo nhiều hàng manifest cho cùng ID.

Các thao tác repository cần có:

```java
public interface ChunkManifestRepository {
    Optional<SourceState> findSourceState(String tenantId, String sourceId);

    Set<String> findActiveChunkIds(String tenantId, String sourceId);

    void savePending(
        String tenantId,
        String sourceId,
        String sourceVersion,
        String chunkerVersion,
        List<Document> desiredDocuments
    );

    void completeVersion(
        String tenantId,
        String sourceId,
        String sourceVersion,
        String chunkerVersion,
        Set<String> desiredIds,
        Set<String> staleIds
    );

    void markCleanupPending(
        String tenantId,
        String sourceId,
        Set<String> staleIds
    );

}
```

Đây là hợp đồng repository của bài lab; có thể triển khai bằng JDBC, Spring Data JDBC hoặc JPA. Các thao tác manifest nên được transaction trong database nghiệp vụ. Không giả định transaction đó tự động bao trùm được lời gọi embedding hoặc một vector store nằm ngoài database.

## 8. Viết quy trình ingest có thể chạy lặp lại

Quy trình so sánh tập ID hiện tại với tập ID mong muốn:

- `toAdd = desiredIds - activeIds`: những đoạn cần thêm.
- `stale = activeIds - desiredIds`: những đoạn cũ cần xóa.
- Nếu hai tập đều rỗng, tài liệu đã ở đúng trạng thái; không cần gọi vector store.

Ví dụ service điều phối:

```java
public IngestResult ingest(
        String tenantId,
        String sourceId,
        String normalizedText,
        String chunkerVersion) {

    String sourceVersion = ContentHash.sha256Hex(normalizedText);
    List<String> chunks = chunker.split(normalizedText);
    if (chunks.isEmpty()) {
        throw new IllegalArgumentException("Source produced no chunks");
    }
    List<Document> desiredDocuments = toDocuments(
        tenantId, sourceId, sourceVersion, chunkerVersion, chunks);

    Set<String> desiredIds = desiredDocuments.stream()
        .map(Document::getId)
        .collect(Collectors.toSet());
    Set<String> activeIds = manifestRepository.findActiveChunkIds(
        tenantId, sourceId);

    Set<String> toAdd = new HashSet<>(desiredIds);
    toAdd.removeAll(activeIds);

    Set<String> staleIds = new HashSet<>(activeIds);
    staleIds.removeAll(desiredIds);

    if (toAdd.isEmpty() && staleIds.isEmpty()) {
        return IngestResult.unchanged(sourceVersion, desiredIds.size());
    }

    manifestRepository.savePending(
        tenantId, sourceId, sourceVersion, chunkerVersion, desiredDocuments);

    List<Document> documentsToAdd = desiredDocuments.stream()
        .filter(document -> toAdd.contains(document.getId()))
        .toList();

    if (!documentsToAdd.isEmpty()) {
        vectorStore.add(documentsToAdd);
    }

    try {
        if (!staleIds.isEmpty()) {
            vectorStore.delete(new ArrayList<>(staleIds));
        }

        manifestRepository.completeVersion(
            tenantId, sourceId, sourceVersion, chunkerVersion,
            desiredIds, staleIds);

        return IngestResult.updated(sourceVersion, desiredIds.size(),
            documentsToAdd.size(), staleIds.size());
    } catch (RuntimeException exception) {
        manifestRepository.markCleanupPending(tenantId, sourceId, staleIds);
        throw exception;
    }
}
```

Đây là skeleton minh họa cách điều phối; `IngestResult`, `SourceState`, `chunker` và repository cần được định nghĩa trong ứng dụng. `completeVersion` phải là một transaction duy nhất trong database manifest: chuyển tập mới sang active, cập nhật source state và xóa các hàng manifest của ID cũ đã được xóa khỏi vector store. Khi triển khai, cần xử lý riêng lỗi xảy ra trong `vectorStore.add`, lỗi lưu manifest và lỗi delete. Trạng thái pending phải được giữ đủ lâu để một job reconcile có thể tiếp tục sau khi process dừng đột ngột.

Để retry an toàn sau khi vector đã được ghi nhưng manifest chưa commit, backend phải bảo đảm ghi cùng ID là upsert/idempotent. Nếu backend không có hành vi đó, `VectorStore.add` đơn thuần chưa đủ để chứng minh không trùng; hãy cung cấp thao tác upsert đặc thù hoặc cơ chế kiểm tra/ghi theo ID trước khi retry. Kiểm thử integration cần xác nhận hợp đồng này thay vì suy luận từ tên phương thức `add`.

Trong code production, cũng cần serialize cập nhật cùng một cặp `(tenant_id, source_id)` hoặc dùng optimistic locking để hai lần ingest đồng thời không cùng đọc một active version cũ rồi xóa nhầm dữ liệu của nhau. Có thể dùng row lock trong manifest, version check hoặc distributed lock phù hợp với kiến trúc.

## 9. Chạy lab theo bốn lần thao tác

### Lần 1 — Nạp tài liệu v1

Gọi service với `tenant-a`, `deployment-handbook`, nội dung đã chuẩn hóa của v1 và `chunkerVersion = fixed-v1`.

Kết quả cần thấy:

- `source_version` được tính từ nội dung v1.
- Bốn `Document` được tạo với bốn ID khác nhau.
- Bốn ID được ghi vào manifest ở trạng thái pending trước khi ghi vector.
- `VectorStore.add` nhận bốn document.
- Manifest chuyển sang active và `rag_source_state` ghi phiên bản v1.
- Không có ID cũ cần xóa vì đây là lần ingest đầu.

Ghi lại bốn ID hoặc truy vấn manifest để dùng trong các bước tiếp theo.

### Lần 2 — Nhập lại nguyên vẹn v1

Gọi service lần nữa với cùng nội dung, tenant, source và `chunkerVersion`.

Do nội dung chuẩn hóa không đổi nên `source_version` không đổi. Các chunk có cùng vị trí và nội dung nên ID cũng không đổi. Tập `desiredIds` bằng `activeIds`; `toAdd` và `staleIds` đều rỗng. Service trả `UNCHANGED` và không gọi `add` hoặc `delete`.

Số bản ghi trong vector store vẫn là bốn. Đây là bằng chứng đầu tiên cho thấy lần nhập lại không tạo trùng.

### Lần 3 — Cập nhật nội dung thành v2

Gọi service với nội dung v2 và cùng tenant/source/chunker version. Hash nguồn thay đổi nên ID của hai đoạn mới khác tập bốn ID cũ.

Quy trình thêm hai đoạn mới trước. Sau khi thao tác add thành công, xóa bốn ID của v1 rồi cập nhật manifest sang v2. Kết quả cuối cùng chỉ còn hai đoạn active thuộc `source_version` của v2.

Kiểm tra cả hai chiều: đoạn mới tìm kiếm được; nội dung chỉ có trong v1 không còn xuất hiện trong kết quả. Việc chỉ thấy hai đoạn mới trong manifest là chưa đủ nếu các bản ghi cũ vẫn còn trong vector store.

### Lần 4 — Nhập lại nguyên vẹn v2

Gọi lại service với đúng nội dung v2. Tập ID mong muốn trùng với tập active. Kết quả phải là `UNCHANGED`, số bản ghi vẫn là hai và không phát sinh thêm thao tác add/delete.

## 10. Kiểm chứng bằng test

Tách quy tắc identity và phép so sánh tập ID thành unit test. Dùng mock để kiểm tra số lần gọi `VectorStore`, sau đó dùng integration test với backend thật để xác minh ID và ngữ nghĩa upsert/delete.

### 10.1. Unit test cho identity

```java
@Test
void sameChunkInputProducesSameId() {
    String first = ChunkIdentity.create(
        "tenant-a", "deployment-handbook", "version-1", "fixed-v1", 0, "hash-a");
    String second = ChunkIdentity.create(
        "tenant-a", "deployment-handbook", "version-1", "fixed-v1", 0, "hash-a");

    assertThat(first).isEqualTo(second);
}

@Test
void changedVersionProducesDifferentId() {
    String first = ChunkIdentity.create(
        "tenant-a", "deployment-handbook", "version-1", "fixed-v1", 0, "hash-a");
    String second = ChunkIdentity.create(
        "tenant-a", "deployment-handbook", "version-2", "fixed-v1", 0, "hash-a");

    assertThat(first).isNotEqualTo(second);
}

@Test
void differentTenantsProduceDifferentIds() {
    String first = ChunkIdentity.create(
        "tenant-a", "deployment-handbook", "version-1", "fixed-v1", 0, "hash-a");
    String second = ChunkIdentity.create(
        "tenant-b", "deployment-handbook", "version-1", "fixed-v1", 0, "hash-a");

    assertThat(first).isNotEqualTo(second);
}
```

### 10.2. Unit test cho lần ingest lặp lại

Với service đã mock `VectorStore` và manifest repository, kiểm tra lần đầu thêm đúng bốn đoạn. Sau khi manifest đã active, gọi lại cùng dữ liệu và xác nhận không gọi thêm thao tác ghi hoặc xóa:

```java
verify(vectorStore, times(1)).add(argThat(docs -> docs.size() == 4));
verify(vectorStore, never()).delete(anyList());

IngestResult repeated = service.ingest(
    "tenant-a", "deployment-handbook", normalizedV1, "fixed-v1");

assertThat(repeated.status()).isEqualTo("UNCHANGED");
verifyNoMoreInteractions(vectorStore);
```

Đoạn verify trên cần đặt trong test có cấu hình mock và thứ tự gọi phù hợp; nếu service thực hiện các thao tác vector store khác trong cùng test, hãy dùng `InOrder` hoặc reset mock ở ranh giới giữa hai lần chạy để kiểm tra rõ từng lượt.

### 10.3. Integration test cho cập nhật và cleanup

Chạy PostgreSQL/PGvector cô lập bằng Testcontainers. Nạp v1, ghi lại các ID cũ, nạp v2, rồi xác minh:

- Có đúng hai ID của v2.
- Không còn ID nào trong tập ID v1.
- Số bản ghi của `tenant-a` và `deployment-handbook` là hai.
- Nạp lại v2 không làm tăng số bản ghi.
- Truy vấn với metadata filter chỉ trả nội dung thuộc nguồn và phiên bản hiện hành.

Kiểm tra riêng tính upsert của backend bằng cách gửi cùng một `Document` có cùng ID hai lần, sau đó đếm theo ID trong bảng vector store. Kết quả phải là một hàng cho ID đó. Thao tác này mô phỏng trường hợp process đã ghi vector nhưng dừng trước khi cập nhật manifest; lần retry sẽ gửi lại cùng ID. Nếu backend tạo thêm bản ghi hoặc từ chối ID trùng, phải thay `add` bằng upsert đặc thù hoặc bổ sung cơ chế ghi theo ID trước khi bật retry tự động.

Ví dụ SQL kiểm tra metadata trong bảng vector store:

```sql
SELECT COUNT(*)
FROM vector_store
WHERE metadata ->> 'tenant_id' = 'tenant-a'
  AND metadata ->> 'source_id' = 'deployment-handbook';
```

Tên bảng và cấu trúc cột phải khớp cấu hình `PgVectorStore` của ứng dụng. Nếu table name hoặc schema được tùy chỉnh, thay `vector_store` bằng tên thực tế. Có thể truy vấn danh sách ID và phiên bản để kiểm tra chi tiết:

```sql
SELECT id,
       metadata ->> 'source_version' AS source_version,
       metadata ->> 'chunk_index' AS chunk_index
FROM vector_store
WHERE metadata ->> 'tenant_id' = 'tenant-a'
  AND metadata ->> 'source_id' = 'deployment-handbook'
ORDER BY chunk_index;
```

Nếu cấu hình backend lưu metadata hoặc ID theo schema khác, dùng truy vấn tương ứng. Không dựa duy nhất vào `similaritySearch` để đếm tất cả bản ghi vì tìm kiếm tương đồng chỉ trả về topK ứng viên, không phải phép liệt kê toàn bộ dữ liệu.

## 11. Kiểm thử lỗi giữa chừng và chạy reconcile

Một pipeline nhiều bước có thể dừng sau khi đã ghi một phần dữ liệu. Cần mô phỏng ít nhất ba điểm lỗi:

| Điểm lỗi | Trạng thái có thể còn lại | Hành vi retry |
|---|---|---|
| Trước khi gọi add | Manifest pending, vector chưa có | Tạo lại cùng ID rồi ghi |
| Sau add, trước khi cleanup | Vector có tập mới, tập cũ còn | Upsert lại cùng ID, sau đó xóa tập cũ |
| Trong lúc delete | Có thể còn một phần ID cũ | Gửi lại danh sách ID cũ; delete cần lặp an toàn |
| Sau delete, trước khi commit manifest | Vector mới đã có, ID cũ có thể đã mất | Upsert cùng ID mới, delete ID cũ lần nữa, rồi commit |

Một job reconcile có thể đọc các run pending hoặc cleanup pending, dựng lại danh sách ID từ manifest và tiếp tục thao tác còn thiếu. Không xóa manifest cũ trước khi xác nhận delete đã hoàn tất; nếu mất danh sách ID cũ, ứng dụng sẽ khó tìm và dọn những vector mồ côi.

Ví dụ quy tắc cho job reconcile:

1. Lấy các run pending theo thời gian tạo và khóa theo `(tenant_id, source_id)`.
2. Đọc target version, tập ID mong muốn và tập ID của phiên bản active cũ.
3. Bảo đảm tập ID mới đã được ghi bằng thao tác upsert có tính lặp an toàn.
4. Gửi lại delete cho toàn bộ ID cũ còn được đánh dấu cleanup pending.
5. Chỉ sau khi các thao tác thành công mới cập nhật active version và dọn manifest cũ.
6. Ghi log kết quả, thời gian retry và số ID còn chờ xử lý.

Nếu thao tác cleanup thất bại kéo dài, phát cảnh báo và giữ manifest để điều tra. Không âm thầm đánh dấu tài liệu hoàn tất trong khi vector cũ vẫn còn.

## 12. Các trường hợp biên cần thử thêm

- Nội dung nguồn rỗng hoặc chỉ chứa khoảng trắng: theo chính sách, từ chối hoặc xóa toàn bộ đoạn cũ sau khi xác nhận nguồn mới thực sự rỗng.
- Tài liệu tăng số đoạn: thêm các ID mới, giữ lại các ID trùng nếu chiến lược identity cho phép và dọn những ID không còn cần.
- Tài liệu giảm số đoạn: xóa toàn bộ ID dư của phiên bản cũ.
- Nội dung thay đổi nhưng số đoạn không đổi: ID vẫn phải thay đổi theo content hash/source version.
- Chunker thay đổi nhưng nội dung không đổi: `chunker_version` làm rõ lý do tạo lại vector.
- Hai tenant có cùng source ID và nội dung: ID phải khác nhau để không ghi đè chéo.
- Hai tài liệu có cùng nội dung nhưng khác source ID: phải được quản lý như hai nguồn riêng.
- Hai lần cập nhật đồng thời: khóa hoặc kiểm soát version để lần chạy cũ không xóa dữ liệu của lần chạy mới.
- Lỗi embedding hoặc lỗi ghi database: không chuyển manifest sang trạng thái active.

## 13. Những điểm cần quyết định khi đưa vào production

**Chiến lược version.** Hash toàn bộ nội dung chuẩn hóa là cách đơn giản để phát hiện thay đổi. Một hệ thống khác có thể dùng revision ID từ nguồn dữ liệu. Dù chọn cách nào, revision phải ổn định và có thể truy nguyên.

**Chiến lược ID.** ID phải chứa đủ phạm vi tenant, source, version, chunker và vị trí/nội dung để tránh va chạm giữa các đoạn. Nếu backend giới hạn kiểu ID, chọn định dạng tương thích và kiểm tra trên database thật.

**Ngữ nghĩa add/upsert.** Xác minh ghi cùng ID hai lần có tạo một bản ghi hay cập nhật bản ghi hiện có. Nếu không, dùng upsert riêng của backend. Đây là điều kiện quan trọng để retry sau lỗi không tạo trùng.

**Tính nhất quán khi cập nhật.** Thêm mới trước rồi xóa cũ giúp giảm nguy cơ mất dữ liệu, nhưng có thể có khoảng thời gian hai phiên bản cùng tồn tại. Nếu không chấp nhận trạng thái này, cần cơ chế staging và chuyển phiên bản đang hoạt động có kiểm soát.

**Quản lý tenant.** Luôn lấy tenant từ danh tính đã xác thực; mọi truy vấn, cập nhật và xóa phải giới hạn theo tenant. Không cho phép client tự chọn tenant tùy ý.

**Chi phí.** Khi thay đổi splitter hoặc embedding model, số đoạn cần tạo lại có thể lớn. Theo dõi số input, batch size, retry và chi phí trước khi chạy backfill diện rộng.

## 14. Checklist nghiệm thu lab

- [ ] `source_version` ổn định với cùng nội dung đã chuẩn hóa.
- [ ] `chunk_id` ổn định với cùng tenant, nguồn, version, chunker, vị trí và nội dung.
- [ ] Metadata có `tenant_id`, `source_id`, `source_version`, `chunker_version` và `chunk_index`.
- [ ] Manifest lưu được tập ID hiện tại và các thao tác đang chờ.
- [ ] Lần đầu nạp v1 tạo đúng bốn chunk.
- [ ] Nhập lại v1 không gọi add/delete và số bản ghi vẫn là bốn.
- [ ] Cập nhật sang v2 tạo đúng hai chunk mới và xóa đủ bốn chunk cũ.
- [ ] Truy vấn không còn trả nội dung chỉ tồn tại trong v1 sau cleanup.
- [ ] Nhập lại v2 không tăng số bản ghi và không tạo ID mới.
- [ ] Test xác minh backend upsert cùng ID có tính idempotent.
- [ ] Retry sau lỗi add/delete tiếp tục được từ manifest pending.
- [ ] Cập nhật đồng thời và phạm vi tenant được kiểm soát.

Khi kết thúc lab, hệ thống phải có đúng hai đoạn của phiên bản v2 cho `deployment-handbook` thuộc `tenant-a`. Hai lần nạp lại cùng phiên bản không làm tăng số bản ghi. Manifest giữ được dấu vết các ID đã xử lý và những thao tác cleanup còn dang dở, giúp nhóm vận hành có thể tiếp tục sau lỗi mà không để dữ liệu vector cũ tồn tại vô thời hạn.
