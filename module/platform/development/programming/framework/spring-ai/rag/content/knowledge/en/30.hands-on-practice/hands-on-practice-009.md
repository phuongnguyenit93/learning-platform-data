# Cập nhật hoặc xóa tài liệu rồi xác minh chỉ mục cùng cache

Trong một ứng dụng Retrieval-Augmented Generation (RAG), cập nhật file nguồn chưa có nghĩa là dữ liệu trong vector store đã được cập nhật. Các chunk và embedding cũ có thể vẫn tồn tại; retrieval cache có thể trả danh sách chunk trước lần cập nhật; answer cache có thể trả câu trả lời dựa trên phiên bản chính sách đã bị thay thế. Khi xóa một tài liệu, các bản sao trong index và cache cũng cần được xử lý theo đúng phạm vi tenant và quyền truy cập.

Bài thực hành này xây dựng quy trình cập nhật phiên bản tài liệu và xóa tài liệu trong một ứng dụng Spring AI. Bạn sẽ tạo chunk có ID và metadata ổn định, ghi phiên bản mới vào vector store, xác minh dữ liệu mới, chuyển phiên bản đang hoạt động trong source catalog, xóa phiên bản cũ, tăng generation để vô hiệu hóa retrieval/answer cache và chạy kiểm thử sau cùng.

Quy trình sử dụng `VectorStore`, `Document`, `SearchRequest` và `FilterExpressionBuilder` của Spring AI. Các thành phần `SourceCatalog`, `IndexGenerationRepository`, `CacheInvalidator` và `DocumentIngestionService` là service do ứng dụng định nghĩa; chúng đại diện cho nơi lưu trạng thái nguồn, phiên bản đang hoạt động và chính sách cache.

## 1. Mục tiêu và kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Phân biệt cập nhật file nguồn với cập nhật vector index và cache.
2. Tạo `Document` có `tenantId`, `sourceId`, `sourceVersion`, `chunkId` và `contentHash`.
3. Cập nhật một nguồn tài liệu bằng version mới mà không làm mất bản đang hoạt động khi ingestion thất bại.
4. Xóa một nguồn theo ID hoặc metadata filter có tenant scope.
5. Xác minh index chứa đúng chunk/version mới và không còn version đã bị thu hồi.
6. Vô hiệu hóa retrieval cache và answer cache sau thay đổi.
7. Kiểm tra embedding cache có thể tái sử dụng hoặc phải xóa theo yêu cầu dữ liệu.
8. Kiểm thử tenant isolation, idempotency, partial failure và cache stale.

<text color="secondary" size="sm">Thời lượng tham khảo: 90–120 phút. Các đoạn code là phần triển khai mẫu cho một service Spring Boot có sẵn bean `VectorStore`, `CacheManager` và repository của ứng dụng.</text>

## 2. Kịch bản thực hành

Giả sử knowledge base có một tài liệu chính sách:

| Thuộc tính | Giá trị ban đầu |
|---|---|
| Tenant | `tenant-a` |
| Source ID | `POL-ACCESS-001` |
| Source version | `v1` |
| Nội dung | Yêu cầu cấp quyền production phải được phê duyệt trong 2 ngày làm việc |
| Số chunk | 2 |

Chính sách được cập nhật thành `v2`: yêu cầu cấp quyền production phải được phê duyệt trong 1 ngày làm việc. Sau đó, một tài liệu khác `POL-LEGACY-009` bị xóa vì đã hết hiệu lực.

Kết quả mong đợi:

- Request mới chỉ sử dụng phiên bản `v2` của `POL-ACCESS-001`.
- Chunk `v1` không còn được truy xuất hoặc được rehydrate thành context.
- Retrieval cache và answer cache cũ không được tái sử dụng.
- Embedding của chunk không thay đổi có thể được tái sử dụng nếu model, preprocessing và policy cho phép.
- Tài liệu `POL-LEGACY-009` không còn xuất hiện trong retrieval và answer cache.
- Dữ liệu của tenant khác không bị thay đổi.

## 3. Kiến trúc và luồng cập nhật

```mermaid
flowchart TD
    A[Source file / event] --> B[Ingestion service]
    B --> C[Parse và chunk]
    C --> D[Document IDs + metadata]
    D --> E[Write staged version]
    E --> F[Verify index]
    F --> G{Index đủ và hợp lệ?}
    G -->|Không| H[Giữ version cũ active]
    H --> I[Cleanup staged IDs / retry]
    G -->|Có| J[Commit active version + generation]
    J --> K[Invalidate retrieval / answer cache]
    K --> L[Delete old version IDs]
    L --> M[Verify old version absent]
    M --> N[Smoke test retrieval và citations]
```

Luồng này dùng source catalog làm nguồn có thẩm quyền về phiên bản đang hoạt động. Version mới được ghi và kiểm tra trước khi catalog chuyển sang version mới. Khi commit thành công, retrieval layer chỉ chấp nhận version đang active. Nếu thao tác xóa version cũ thất bại, dữ liệu cũ vẫn bị loại khi rehydrate vì catalog đã đổi version; job cleanup có thể chạy lại sau.

Đối với thao tác xóa, hãy đánh dấu source là tombstoned trong catalog trước. Từ thời điểm đó, retrieval và answer cache phải từ chối source này dù vector store hoặc cache vật lý chưa xóa xong.

## 4. Chuẩn bị metadata và ID cho chunk

Mọi chunk cần có metadata đủ để tìm, xác minh, xóa và kiểm tra quyền:

| Field | Ví dụ | Mục đích |
|---|---|---|
| `tenantId` | `tenant-a` | Phân vùng dữ liệu và kiểm soát quyền |
| `sourceId` | `POL-ACCESS-001` | Nhận diện tài liệu nguồn |
| `sourceVersion` | `v2` | Nhận diện phiên bản nội dung |
| `chunkId` | `section-approval-01` | Nhận diện chunk logic |
| `chunkIndex` | `0` | Thứ tự chunk |
| `contentHash` | SHA-256 | Phát hiện nội dung thay đổi |
| `ingestionRunId` | `run-2026-11-28-01` | Truy vết lần ingest |
| `documentStatus` | `ACTIVE` | Trạng thái nghiệp vụ nếu cần filter |

ID vector store nên xác định được tenant, source, version và chunk. Ví dụ:

```text
tenant-a:POL-ACCESS-001:v2:section-approval-01
```

Không dùng ID ngẫu nhiên nếu quy trình cần xóa theo manifest hoặc retry idempotent. Nếu chunking thay đổi, chunk ID cần phản ánh identity mới; không tái sử dụng ID cũ cho nội dung khác trừ khi backend hỗ trợ replace-by-ID và quy trình đã được kiểm chứng.

Ví dụ model của ứng dụng:

```java
import java.util.List;

public record SourceChunk(
    String tenantId,
    String sourceId,
    String sourceVersion,
    String chunkId,
    int chunkIndex,
    String text,
    String contentHash
) {}

public record SourceManifest(
    String tenantId,
    String sourceId,
    String activeVersion,
    List<String> activeChunkIds,
    long indexGeneration,
    boolean deleted
) {}
```

Các record trên thuộc application domain. Manifest phải được lưu trong database có transaction và backup; không lấy danh sách ID từ cache để quyết định xóa.

## 5. Chuyển SourceChunk thành Spring AI Document

Spring AI `Document` chứa ID, text và metadata. Có thể tạo ID tường minh bằng constructor hoặc builder. Dùng builder giúp thể hiện rõ ID và metadata:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

static Document toDocument(SourceChunk chunk, String ingestionRunId) {
    String id = String.join(":",
        chunk.tenantId(),
        chunk.sourceId(),
        chunk.sourceVersion(),
        chunk.chunkId()
    );

    Map<String, Object> metadata = Map.of(
        "tenantId", chunk.tenantId(),
        "sourceId", chunk.sourceId(),
        "sourceVersion", chunk.sourceVersion(),
        "chunkId", chunk.chunkId(),
        "chunkIndex", chunk.chunkIndex(),
        "contentHash", chunk.contentHash(),
        "ingestionRunId", ingestionRunId
    );

    return Document.builder()
        .id(id)
        .text(chunk.text())
        .metadata(metadata)
        .build();
}
```

Metadata bảo mật như `tenantId` phải do server gán từ authenticated context hoặc source catalog. Không tin tenant, owner hoặc ACL do file upload tự khai báo. `contentHash` nên được tính trên nội dung canonical được embed, kèm preprocessing version trong manifest hoặc metadata nếu pipeline có nhiều cách chuẩn hóa.

## 6. Tạo dữ liệu ban đầu và xác minh baseline

Giả sử `VectorStore` đã được cấu hình bằng một backend phù hợp và có bean `vectorStore`. Tạo hai chunk cho phiên bản đầu:

```java
import java.util.List;

List<SourceChunk> v1Chunks = List.of(
    new SourceChunk(
        "tenant-a", "POL-ACCESS-001", "v1",
        "section-approval-01", 0,
        "Yêu cầu cấp quyền production phải được phê duyệt trong 2 ngày làm việc.",
        "hash-v1-a"
    ),
    new SourceChunk(
        "tenant-a", "POL-ACCESS-001", "v1",
        "section-review-02", 1,
        "Người phê duyệt phải là quản lý hệ thống hoặc người được ủy quyền.",
        "hash-v1-b"
    )
);

List<Document> v1Documents = v1Chunks.stream()
    .map(chunk -> toDocument(chunk, "run-seed-v1"))
    .toList();

vectorStore.add(v1Documents);
```

`VectorStore.add(List<Document>)` ghi danh sách document vào vector store. Hành vi với ID đã tồn tại có thể phụ thuộc backend; không mặc định `add` luôn là upsert. Ghi manifest `v1` và danh sách `Document.getId()` vào source catalog sau khi xác minh index thành công.

Chạy truy vấn baseline với filter tenant và source:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression sourceScope = b.and(
    b.eq("tenantId", "tenant-a"),
    b.eq("sourceId", "POL-ACCESS-001")
).build();

List<Document> baseline = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("Thời hạn phê duyệt quyền production là bao lâu?")
        .topK(10)
        .similarityThresholdAll()
        .filterExpression(sourceScope)
        .build()
);
```

Ghi lại ID, `sourceVersion`, `chunkId` và score của kết quả. Baseline xác nhận tài liệu cũ đã được index và query có thể tìm thấy nội dung 2 ngày làm việc.

## 7. Thực hành cập nhật tài liệu từ v1 sang v2

### Bước 1: Đọc manifest hiện tại

Lấy manifest bằng khóa `(tenantId, sourceId)` từ source catalog:

```java
SourceManifest current = sourceCatalog.requireActive(
    authenticatedTenantId,
    "POL-ACCESS-001"
);

if (current.deleted()) {
    throw new IllegalStateException("Source is deleted");
}
```

Không lấy tenant từ tham số client. `authenticatedTenantId` phải được xác định từ principal đã xác thực. Kiểm tra optimistic version hoặc lock để hai job không đồng thời cập nhật cùng một source.

### Bước 2: Ingest version mới vào vùng staged

Tạo `v2` với ID khác `v1`. Ở giai đoạn này, version mới chưa được coi là active trong source catalog:

```java
import java.util.List;

List<SourceChunk> v2Chunks = List.of(
    new SourceChunk(
        "tenant-a", "POL-ACCESS-001", "v2",
        "section-approval-01", 0,
        "Yêu cầu cấp quyền production phải được phê duyệt trong 1 ngày làm việc.",
        "hash-v2-a"
    ),
    new SourceChunk(
        "tenant-a", "POL-ACCESS-001", "v2",
        "section-review-02", 1,
        "Người phê duyệt phải là quản lý hệ thống hoặc người được ủy quyền.",
        "hash-v1-b"
    )
);

String runId = "run-update-v2";
List<Document> v2Documents = v2Chunks.stream()
    .map(chunk -> toDocument(chunk, runId))
    .toList();

vectorStore.add(v2Documents);
```

Chunk thứ hai có cùng nội dung nên có cùng content hash, nhưng ID vẫn thuộc version `v2`. Có thể tái sử dụng embedding đã cache nếu model, dimensions, preprocessing và quyền lưu trữ phù hợp. Việc tái sử dụng vector không có nghĩa được tái sử dụng metadata/ID của version cũ.

Nếu backend hỗ trợ `VectorStore.upsert(List<EmbeddedDocument>)` trong Spring AI 2.1.0, có thể dùng nó với embedding đã tính sẵn và ID ổn định. `upsert` replace-by-ID giúp retry idempotent hơn, nhưng implementation của từng vector store có thể không hỗ trợ; mặc định interface có thể ném `UnsupportedOperationException`. Kiểm tra adapter đang dùng trước khi chọn cách ghi này.

### Bước 3: Xác minh version mới đã được ghi

Tạo filter chỉ nhắm đúng tenant, source và version:

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression v2Scope = b.and(
    b.eq("tenantId", "tenant-a"),
    b.and(
        b.eq("sourceId", "POL-ACCESS-001"),
        b.eq("sourceVersion", "v2")
    )
).build();

List<Document> v2Results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("Thời hạn phê duyệt quyền production là bao lâu?")
        .topK(v2Documents.size())
        .similarityThresholdAll()
        .filterExpression(v2Scope)
        .build()
);

assertThat(v2Results)
    .anySatisfy(document -> assertThat(document.getText())
        .contains("1 ngày làm việc"));

// Backend-specific inventory adapter; VectorStore has no generic scan-all method.
Set<String> foundIds = indexInventory.findIds(v2Scope);

Set<String> expectedIds = v2Documents.stream()
    .map(Document::getId)
    .collect(Collectors.toSet());

assertThat(foundIds).containsExactlyInAnyOrderElementsOf(expectedIds);
```

`indexInventory` là adapter ứng dụng triển khai bằng API inventory/query của vector store cụ thể. Spring AI `VectorStore` không định nghĩa một phương thức scan toàn bộ index dùng chung cho mọi backend. Vì vậy, dùng `similaritySearch` làm smoke test nội dung mới, còn đối chiếu toàn bộ ID bằng inventory adapter hoặc manifest/index reconciliation job. Không diễn giải kết quả similarity search rỗng là bằng chứng duy nhất rằng dữ liệu đã bị xóa.

Ở retrieval path production, sau khi lấy kết quả từ vector store, hãy rehydrate qua source catalog và loại mọi chunk có source tombstoned hoặc `sourceVersion` khác active version. Chỉ sau đó mới chuyển `Document` sang reranker/context augmenter. Đây là hàng rào bảo vệ trong khoảng thời gian version mới đã được ghi nhưng chưa active, hoặc version cũ đã tombstone nhưng backend chưa xóa xong.

```java
import java.util.List;

import org.springframework.ai.document.Document;

List<Document> authorizedCurrentVersion = retrieved.stream()
    .filter(document -> sourceCatalog.isActiveVersion(
        authenticatedTenantId,
        (String) document.getMetadata().get("sourceId"),
        (String) document.getMetadata().get("sourceVersion")
    ))
    .filter(document -> authorizationService.canRead(
        authenticatedPrincipal,
        document.getMetadata()
    ))
    .toList();
```

`sourceCatalog.isActiveVersion` và `authorizationService.canRead` là API ứng dụng minh họa. Nếu source catalog hoặc ACL service không xác minh được trạng thái, request cần fail closed thay vì trả nguyên danh sách chưa kiểm tra.

Trong production, tránh gọi source catalog một lần cho mỗi chunk. Gom `sourceId` duy nhất trong kết quả, tải active version/tombstone theo batch, rồi lọc trong bộ nhớ; ACL cũng nên có API batch. Nếu không thể xác minh một source, loại source đó hoặc fail request theo mức độ nhạy cảm của knowledge base.

### Bước 4: Commit version mới làm active

Chỉ sau khi xác minh version mới, cập nhật source catalog trong một transaction:

```java
long newGeneration = sourceCatalog.activateVersionAndBumpGeneration(
    current.tenantId(),
    current.sourceId(),
    current.activeVersion(),
    "v2",
    v2Documents.stream().map(Document::getId).toList()
);
```

`activateVersionAndBumpGeneration` là API ứng dụng minh họa. Nó cần kiểm tra `activeVersion` hiện tại vẫn bằng version mà job đã đọc, rồi ghi `v2`, danh sách chunk IDs mới và tăng `indexGeneration` trong cùng transaction. Nếu catalog commit thất bại, không xóa `v1`; nó vẫn là version đang hoạt động. Có thể dọn `v2` staged rồi retry.

Trong production, ghi sự kiện `SOURCE_VERSION_ACTIVATED` vào transactional outbox cùng transaction với catalog. Consumer dùng generation đã commit để invalidation cache và lên lịch xóa version cũ. Điều này tránh trường hợp catalog đã commit nhưng event invalidation bị mất.

### Bước 5: Xóa version cũ

Sau khi `v2` active, xóa các ID thuộc manifest `v1`:

```java
vectorStore.delete(current.activeChunkIds());
```

Xóa theo ID thường phù hợp khi manifest giữ danh sách chunk chính xác. Nếu manifest không có danh sách ID, có thể xóa bằng metadata filter đã scope:

```java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression oldVersionScope = b.and(
    b.eq("tenantId", current.tenantId()),
    b.and(
        b.eq("sourceId", current.sourceId()),
        b.eq("sourceVersion", current.activeVersion())
    )
).build();

vectorStore.delete(oldVersionScope);
```

Không xóa chỉ theo `sourceId` trong shared index nếu thiếu `tenantId`; cũng không dùng raw filter do client cung cấp. Nếu delete lỗi hoặc timeout, trạng thái kết quả có thể chưa rõ. Giữ version cũ ở trạng thái không active trong catalog và retry cleanup bằng manifest. Retrieval phải kiểm tra active version trước khi đưa chunk vào prompt.

### Bước 6: Vô hiệu hóa cache theo generation mới

Generation mới đã được tăng cùng transaction với việc activate version ở bước 4. Dùng generation đó để đổi namespace cache và loại bỏ entry cũ:

```java
cacheInvalidator.invalidateTenantGeneration(
    current.tenantId(),
    newGeneration
);
```

Retrieval cache key phải có generation. Answer cache key phải có generation hoặc evidence fingerprint chứa source version. Request mới sẽ không dùng key được tạo trước lần cập nhật. Generation theo tenant dễ triển khai và an toàn nhưng làm mất cache hit của các truy vấn khác trong cùng tenant; nếu cần invalidation hẹp hơn, có thể quản lý generation theo knowledge base/source và đưa tập generation liên quan vào key.

## 8. Cập nhật cache đúng cách

Ba tầng cache không có cùng quy tắc invalidation:

| Cache | Khi update source | Khi delete source |
|---|---|---|
| Embedding cache | Có thể giữ vector cho text/model/preprocessing không đổi; text thay đổi cần key mới | Xóa nếu retention/deletion policy yêu cầu xóa cả dữ liệu dẫn xuất |
| Retrieval cache | Invalidate key của tenant/index generation hoặc source liên quan | Invalidate ngay; không trả reference đến source đã tombstone |
| Answer cache | Invalidate response dựa trên evidence version cũ | Invalidate response/citation có chứa source đã xóa |

Embedding cache chỉ lưu vector theo nội dung và model. Nếu một chunk trong `v2` có text giống `v1`, có thể tái sử dụng vector theo key `(textHash, modelVersion, dimensions, preprocessingVersion)` khi policy cho phép. Nhưng nếu người dùng yêu cầu xóa dữ liệu hoàn toàn, embedding dẫn xuất cũng có thể phải xóa; kiểm tra data retention policy.

### 8.1. Version retrieval cache key

```java
public record RetrievalCacheKey(
    String tenantId,
    String accessScopeHash,
    String policyVersion,
    long indexGeneration,
    String queryHash,
    String filterHash,
    int topK,
    String retrieverVersion
) {}
```

Tạo key từ tenant và generation lấy ở server, cùng query/filter đã canonicalize. Không dùng tenant hoặc raw filter string từ client để quyết định security scope. Nếu có reranker, hybrid weights hoặc query transformer, thêm version tương ứng.

### 8.2. Version answer cache key

```java
public record AnswerCacheKey(
    String tenantId,
    String accessScopeHash,
    String policyVersion,
    long indexGeneration,
    String questionHash,
    String conversationStateHash,
    String evidenceHash,
    String promptVersion,
    String modelVersion
) {}
```

`evidenceHash` nên được tạo từ danh sách source ID, source version, chunk ID và content hash theo thứ tự context assembly. Nếu câu trả lời phụ thuộc conversation/topic state, phải đưa state fingerprint vào key. Khi nguồn thay đổi hoặc bị xóa, generation và evidence hash thay đổi.

### 8.3. Invalidation khi generation thay đổi

Ví dụ application service:

```java
public void onSourceVersionChanged(String tenantId, long newGeneration) {
    cacheGenerationRegistry.update(tenantId, newGeneration);
    cacheInvalidator.evictRetrievalEntries(tenantId);
    cacheInvalidator.evictAnswerEntries(tenantId);
}
```

Các interface `CacheGenerationRegistry` và `CacheInvalidator` là thành phần ứng dụng. Nếu cache backend không hỗ trợ tag eviction, có thể dùng versioned keys để entry cũ không còn được đọc và để TTL dọn dẹp sau. Nếu dữ liệu nhạy cảm cần xóa vật lý ngay, duy trì reverse index từ source/tenant tới cache keys hoặc dùng cache namespace riêng có thể xóa được.

Không dựa vào `Cache.clear()` trên cache dùng chung giữa nhiều tenant nếu không có chủ đích xóa toàn bộ. Invalidation phải giới hạn đúng tenant/source, và việc xóa cache không thay thế authorization check khi cache hit.

## 9. Thực hành xóa một tài liệu

Xóa tài liệu cần ngăn retrieval ngay cả khi vector store delete hoặc cache eviction chưa hoàn tất. Bắt đầu bằng source catalog:

```java
SourceManifest legacy = sourceCatalog.requireActive(
    authenticatedTenantId,
    "POL-LEGACY-009"
);

long generation = sourceCatalog.tombstoneAndBumpGeneration(
    legacy.tenantId(),
    legacy.sourceId(),
    legacy.activeVersion()
);

cacheInvalidator.invalidateTenantGeneration(legacy.tenantId(), generation);
```

Sau commit, mọi retrieval rehydrate phải từ chối source tombstoned. Generation mới làm retrieval/answer cache cũ không còn được dùng. Sau đó xóa vector IDs:

```java
vectorStore.delete(legacy.activeChunkIds());
```

Nếu cần xóa theo filter:

```java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression legacyScope = b.and(
    b.eq("tenantId", legacy.tenantId()),
    b.eq("sourceId", legacy.sourceId())
).build();

vectorStore.delete(legacyScope);
```

Filter xóa theo source phải luôn bao gồm tenant scope trong shared index. Nếu một source có nhiều version, filter source có thể xóa tất cả version thuộc source đó; xác nhận đây là ý định trước khi chạy.

Tiếp theo, phát sự kiện `SOURCE_DELETED`, xóa retrieval/answer cache liên quan và áp dụng retention policy cho embedding cache, bản file gốc, bản sao lưu và log. Xóa vector index không tự động xóa file trong object storage hoặc mọi bản sao khác.

## 10. Xác minh vector index sau update/delete

Không chỉ kiểm tra thao tác ghi/xóa không ném exception. Cần xác minh theo nhiều góc độ:

| Kiểm tra | Cách thực hiện | Điều cần chứng minh |
|---|---|---|
| Manifest | So sánh active version và expected chunk IDs | Source catalog ghi đúng version |
| Inventory | Dùng API inventory/count của backend hoặc reconciliation job | Số ID và metadata trong index khớp manifest |
| Positive retrieval | Query nội dung mới với filter tenant/source/version | Chunk mới có thể được tìm thấy |
| Negative retrieval | Query nội dung cũ với filter source và kiểm tra version | Version cũ không còn là kết quả hợp lệ |
| Metadata | Kiểm tra mọi kết quả theo tenant/source/version | Không có dữ liệu sai phạm vi |
| Citation | Resolve source version và locator | Citation trỏ đúng file/section hiện tại |
| Cache | So sánh generation/key trước và sau mutation | Entry cũ không còn được sử dụng |

### 10.1. Positive retrieval sau update

```java
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression v2Scope = b.and(
    b.eq("tenantId", "tenant-a"),
    b.and(
        b.eq("sourceId", "POL-ACCESS-001"),
        b.eq("sourceVersion", "v2")
    )
).build();

List<Document> updatedResults = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("Thời hạn phê duyệt quyền production là bao lâu?")
        .topK(10)
        .similarityThresholdAll()
        .filterExpression(v2Scope)
        .build()
);

assertThat(updatedResults)
    .anySatisfy(document -> {
        assertThat(document.getMetadata().get("tenantId")).isEqualTo("tenant-a");
        assertThat(document.getMetadata().get("sourceVersion")).isEqualTo("v2");
        assertThat(document.getText()).contains("1 ngày làm việc");
    });
```

### 10.2. Kiểm tra version cũ

Truy vấn có filter `sourceVersion == 'v1'` sau khi cleanup. Kết quả kỳ vọng là rỗng. Tuy nhiên, vì similarity search chỉ trả top K theo query và backend có thể có tính nhất quán cuối cùng, hãy kết hợp với inventory API hoặc native query để xác nhận không còn ID `v1`.

Nếu backend là eventually consistent, dùng bounded retry với deadline và backoff ở integration test; không dùng vòng lặp vô hạn. Trong thời gian chờ, source catalog vẫn phải ngăn version cũ đi vào context.

### 10.3. Kiểm tra xóa

Sau delete, dùng backend inventory/filter query để kiểm tra ID của `POL-LEGACY-009` không còn. Đồng thời thử retrieval với query đặc trưng của tài liệu và xác nhận không có kết quả mang source ID đó. Kiểm tra cả tenant khác vẫn còn tài liệu hợp lệ.

## 11. Xây dựng workflow update có thể retry

Một workflow cập nhật nên có trạng thái rõ ràng:

```text
DISCOVERED
  -> PARSED
  -> CHUNKED
  -> STAGED
  -> INDEX_VERIFIED
  -> ACTIVE
  -> OLD_VERSION_CLEANED
```

Nếu thất bại trước `ACTIVE`, version cũ tiếp tục là nguồn chính. Nếu thất bại sau `ACTIVE` nhưng trước `OLD_VERSION_CLEANED`, retrieval chỉ chấp nhận active version mới; cleanup job tiếp tục xóa version cũ. Trạng thái này giúp retry không phải đoán thao tác trước đó đã thành công đến đâu.

Ví dụ orchestration ở mức application service:

```java
public UpdateResult updateSource(
        String tenantId,
        String sourceId,
        ParsedSource newSource) {

    SourceManifest old = sourceCatalog.requireActive(tenantId, sourceId);
    String newVersion = versionPolicy.nextVersion(old, newSource.contentHash());

    List<Document> staged = ingestionService.createDocuments(
        tenantId, sourceId, newVersion, newSource
    );
    List<String> newIds = staged.stream().map(Document::getId).toList();

    try {
        vectorStore.add(staged);
        indexVerifier.verifyExpectedVersion(
            tenantId, sourceId, newVersion, staged
        );
    }
    catch (RuntimeException ex) {
        cleanupService.deleteIdsBestEffort(newIds);
        sourceCatalog.markAttemptFailed(tenantId, sourceId, newVersion, ex);
        throw ex;
    }

    Activation activation = sourceCatalog.activateAndBumpGeneration(
        tenantId,
        sourceId,
        old.activeVersion(),
        newVersion,
        newIds
    );

    cacheInvalidator.invalidateTenantGeneration(
        tenantId, activation.indexGeneration()
    );

    cleanupQueue.enqueueOldVersionDeletion(
        tenantId, sourceId, old.activeVersion(), old.activeChunkIds()
    );

    return new UpdateResult(newVersion, activation.indexGeneration(), newIds.size());
}
```

Đây là skeleton cần bổ sung transaction, optimistic locking, outbox và error mapping theo database/backend thực tế. `cleanupIdsBestEffort` không được nuốt lỗi mà không ghi trạng thái retry. Nếu backend hỗ trợ `upsert` và đã kiểm thử semantics, có thể dùng cho ghi version staged có ID xác định. Không giả định `add` có cùng semantics trên mọi provider.

## 12. Kiểm thử idempotency và partial failure

Tình huống cần kiểm tra:

1. Chạy cùng một ingestion run hai lần không tạo duplicate chunk.
2. Retry sau khi vector store đã ghi một phần không làm active version thay đổi sai.
3. Lỗi verify giữ version cũ active.
4. Lỗi catalog commit không kích hoạt version mới.
5. Lỗi delete version cũ không làm version mới biến mất.
6. Cleanup chạy lại nhiều lần vẫn an toàn.
7. Hai update đồng thời cùng source không ghi đè active version của nhau.

Với backend hỗ trợ upsert, dùng `Document` ID ổn định và `EmbeddedDocument` có embedding đã tính để retry replace-by-ID. Tài liệu Spring AI 2.1.0 mô tả `upsert` có semantics replace-by-ID, nhưng implementation vector store có thể chưa hỗ trợ; kiểm tra trước và có fallback được thiết kế rõ.

Nếu chỉ dùng `add`, hãy quản lý danh sách staged IDs trong manifest và dọn các ID đã ghi trước khi retry hoặc dùng version ID mới cho mỗi run. Không dùng ID ngẫu nhiên rồi hy vọng cleanup có thể tìm hết dữ liệu dở dang.

## 13. Integration test với VectorStore

Một test tích hợp nên chạy với vector store thật của môi trường test hoặc Testcontainers nếu backend có image phù hợp. Ví dụ skeleton:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest
class SourceLifecycleIntegrationTest {

    @Autowired
    VectorStore vectorStore;

    @Autowired
    SourceLifecycleService lifecycleService;

    @Test
    void updateReplacesOldVersionAndInvalidatesRetrieval() {
        lifecycleService.ingestInitialVersion("tenant-a", "POL-ACCESS-001", "v1");

        long before = lifecycleService.currentGeneration("tenant-a");
        lifecycleService.updateToVersion("tenant-a", "POL-ACCESS-001", "v2");

        assertThat(lifecycleService.currentGeneration("tenant-a"))
            .isGreaterThan(before);
        assertThat(lifecycleService.activeVersion("tenant-a", "POL-ACCESS-001"))
            .isEqualTo("v2");

        List<Document> results = lifecycleService.search(
            "tenant-a", "POL-ACCESS-001", "Thời hạn phê duyệt quyền production?"
        );

        assertThat(results).isNotEmpty();
        assertThat(results).allSatisfy(document ->
            assertThat(document.getMetadata().get("sourceVersion")).isEqualTo("v2")
        );
        assertThat(results.stream().map(Document::getText).toList())
            .anyMatch(text -> text.contains("1 ngày làm việc"));
    }
}
```

`SourceLifecycleService` là service của bài thực hành. Trong test thực tế, cần cleanup namespace/tenant test trước và sau mỗi case. Không dùng shared production index cho test destructive.

Test xóa tài liệu:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

@Test
void deleteTombstonesSourceAndRemovesItsChunks() {
    lifecycleService.ingestInitialVersion("tenant-a", "POL-LEGACY-009", "v1");

    lifecycleService.deleteSource("tenant-a", "POL-LEGACY-009");

    assertThat(lifecycleService.isDeleted("tenant-a", "POL-LEGACY-009"))
        .isTrue();
    assertThat(lifecycleService.search(
        "tenant-a", "POL-LEGACY-009", "nội dung đặc trưng của tài liệu legacy"
    )).isEmpty();
}
```

Nếu vector store có eventual consistency, phần assert index vật lý cần polling có deadline; phần assert source tombstone và authorization phải có hiệu lực ngay sau transaction commit theo thiết kế của ứng dụng.

## 14. Kiểm thử cache stale

Cache test phải chứng minh request mới không dùng entry trước mutation:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

@Test
void indexGenerationMakesOldRetrievalAndAnswerKeysUnreachable() {
    long generationV1 = generationRepository.current("tenant-a");
    RetrievalCacheKey retrievalV1 = retrievalKey("tenant-a", generationV1);
    AnswerCacheKey answerV1 = answerKey("tenant-a", generationV1, "evidence-v1");

    retrievalCache.put(retrievalV1, cachedChunkRefsV1());
    answerCache.put(answerV1, cachedAnswerV1());

    long generationV2 = generationRepository.bump("tenant-a");

    RetrievalCacheKey retrievalV2 = retrievalKey("tenant-a", generationV2);
    AnswerCacheKey answerV2 = answerKey("tenant-a", generationV2, "evidence-v2");

    assertThat(retrievalCache.get(retrievalV2)).isNull();
    assertThat(answerCache.get(answerV2)).isNull();
    assertThat(retrievalV1).isNotEqualTo(retrievalV2);
    assertThat(answerV1).isNotEqualTo(answerV2);
}
```

Ví dụ kiểm tra versioned key: entry cũ có thể còn vật lý trong cache cho đến khi TTL hoặc cleanup chạy, nhưng request mới không thể dùng nó vì generation đã thay đổi. Nếu policy yêu cầu xóa vật lý ngay, test thêm `CacheInvalidator` để xác nhận các key liên quan được evict.

Thêm test quyền khi cache hit: tạo retrieval/answer entry lúc user có quyền, revoke quyền, rồi gửi lại request. Kết quả phải bị từ chối hoặc được tạo lại từ evidence hiện tại. Không chấp nhận trả response chỉ vì cache key còn tồn tại.

## 15. Xác minh embedding cache sau update/delete

Embedding cache có thể giữ vector của chunk không đổi nếu:

- `contentHash` không đổi.
- Embedding provider/model/revision không đổi.
- Dimensions và preprocessing version không đổi.
- Policy retention cho phép giữ vector dẫn xuất.

Chunk có nội dung thay đổi phải có hash/key mới. Nếu heading prefix, OCR output, normalization hoặc chunk boundary thay đổi, text đưa vào embedding có thể đã đổi dù body nhìn gần giống. Kiểm tra embedding input canonical, không chỉ source file.

Khi xóa source, quyết định xóa embedding cache theo policy dữ liệu. Nếu yêu cầu xóa cả dữ liệu dẫn xuất, cần map source/chunk tới embedding cache keys hoặc dùng namespace có thể xóa. Không thể xóa một entry chỉ bằng `sourceId` nếu cache key chỉ chứa text hash và model; đây là lý do nên duy trì mapping hoặc metadata lineage.

## 16. Bảo vệ tenant và tránh xóa nhầm

Thao tác delete có rủi ro lớn vì filter sai có thể xóa dữ liệu của tenant khác. Các quy tắc bắt buộc:

- Lấy `tenantId` từ principal hoặc service identity phía server.
- Khi delete theo metadata filter trong shared index, ghép `tenantId AND sourceId`.
- Ưu tiên delete theo danh sách ID lấy từ manifest đã xác thực.
- Không nhận raw filter expression từ client.
- Kiểm tra số lượng ID dự kiến xóa và source/version trước thao tác.
- Audit actor, tenant, source, version, run ID và kết quả.
- Không log nội dung tài liệu hoặc token nhạy cảm.
- Với yêu cầu xóa toàn hệ thống, dùng service principal và quy trình riêng có phê duyệt.

Ví dụ tạo filter bằng builder thay vì nối chuỗi:

```java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder builder = new FilterExpressionBuilder();
Filter.Expression scopedDelete = builder.and(
    builder.eq("tenantId", authenticatedTenantId),
    builder.eq("sourceId", sourceId)
).build();

vectorStore.delete(scopedDelete);
```

Builder tránh lỗi quote/escape khi giá trị có ký tự đặc biệt. Tuy nhiên, kiểm tra quyền vẫn phải diễn ra trước khi tạo biểu thức; builder không tự xác thực tenant hoặc quyền sở hữu.

## 17. Quan sát và vận hành cleanup

Theo dõi các metric sau theo tenant tier hoặc môi trường, tránh gắn raw tenant/user vào metric label có cardinality cao:

| Metric | Mục đích |
|---|---|
| `ingestion_update_total` | Số lần update source |
| `ingestion_update_failed_total` | Số update thất bại trước/sau activation |
| `vector_documents_staged` | Số chunk đã ghi ở staged version |
| `vector_documents_deleted` | Số chunk đã xóa |
| `vector_cleanup_pending` | Số source/version chờ cleanup |
| `index_verification_failure_total` | Số lần manifest không khớp index |
| `index_generation` | Generation hiện tại theo tenant/knowledge base |
| `retrieval_cache_hit_rate` | Tỷ lệ hit retrieval cache |
| `answer_cache_hit_rate` | Tỷ lệ hit answer cache |
| `cache_stale_rejected_total` | Entry stale bị từ chối |
| `source_tombstone_total` | Số source đã tombstone |
| `source_version_reconcile_lag` | Độ trễ giữa catalog và index |

Dashboard nên phân biệt:

- Catalog active version đã đổi nhưng index cleanup còn pending.
- Cache generation đã tăng nhưng physical cache eviction còn pending.
- Vector store delete đã gửi nhưng backend chưa xác nhận nhất quán.
- Source đã tombstone nhưng bản sao ở object storage/backup còn theo retention.

Job reconciliation định kỳ so sánh manifest với vector index inventory, phát hiện chunk mồ côi, chunk thiếu, version không active và source tombstoned còn trong index. Job phải chạy theo tenant scope và có dry-run trước khi xóa số lượng lớn.

## 18. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Query vẫn trả nội dung cũ sau update | Version cũ còn trong index hoặc retrieval cache chưa invalidated | Kiểm tra active version, index generation và cache key |
| Kết quả mới và cũ xuất hiện cùng lúc | Cả hai version vẫn được coi là active | Rehydrate theo source catalog; chỉ chấp nhận active version |
| Update retry tạo duplicate | Dùng ID ngẫu nhiên hoặc giả định `add` là upsert | ID xác định theo version/chunk; dùng upsert nếu backend hỗ trợ |
| Delete xóa nhầm tenant | Filter thiếu tenant clause | Delete theo manifest IDs hoặc filter `tenantId AND sourceId` |
| Delete thành công nhưng câu trả lời cũ vẫn xuất hiện | Answer cache không có evidence/version/generation | Version hóa answer key, revalidate citations và evict entry liên quan |
| Index query không thấy chunk vừa ghi | Backend eventual consistency hoặc filter/metadata sai | Kiểm tra inventory, đợi bounded retry và đối chiếu metadata |
| Similarity search rỗng bị hiểu là đã xóa sạch | Search topK không phải scan toàn index | Dùng native inventory/count hoặc reconciliation API |
| Cleanup cũ thất bại sau activation | Delete backend timeout hoặc partial failure | Giữ tombstone/version state và retry cleanup idempotent |
| Embedding cache còn dữ liệu sau delete | Cache không lưu lineage source/chunk | Duy trì reverse mapping hoặc namespace có thể xóa theo policy |
| Tenant generation tăng nhưng cache cũ còn chiếm RAM | Versioned key chỉ làm entry cũ unreachable | TTL/eviction hoặc physical eviction qua key registry |

## 19. Bài tập mở rộng

Sau khi hoàn thành luồng cơ bản, hãy tự triển khai các trường hợp sau:

1. Update chỉ một section trong tài liệu 20 section và chỉ re-embed các chunk thay đổi.
2. Thay đổi heading nhưng giữ nguyên body; xác minh heading prefix và embedding cache key thay đổi theo preprocessing policy.
3. Xóa một source có nhiều phiên bản cũ còn sót trong index.
4. Giả lập vector store timeout sau khi đã ghi một phần batch.
5. Giả lập cache backend unavailable trong lúc source version được activate.
6. Chạy hai update đồng thời cho cùng source và xác minh optimistic locking.
7. Kiểm thử tenant A xóa source không ảnh hưởng source có cùng `sourceId` ở tenant B.
8. Thêm transactional outbox và worker cleanup có retry/backoff.
9. Đo retrieval cache hit rate và answer cache hit rate trước/sau khi tăng generation.
10. Thêm dry-run mode cho delete filter và reconciliation report.

## 20. Tiêu chí hoàn thành

- [ ] Có source manifest với active version và chunk IDs.
- [ ] Chunk có deterministic/versioned ID cùng metadata tenant/source/version.
- [ ] Đã index baseline và ghi nhận kết quả truy xuất ban đầu.
- [ ] Version mới được ghi và xác minh trước khi activate.
- [ ] Update thất bại không làm mất version đang active.
- [ ] Active version được commit cùng index generation.
- [ ] Version cũ được xóa theo ID hoặc filter có tenant scope.
- [ ] Source delete được tombstone trước khi cleanup index.
- [ ] Retrieval chỉ rehydrate tài liệu thuộc active version và ACL hiện tại.
- [ ] Retrieval/answer cache cũ không được sử dụng sau mutation.
- [ ] Embedding cache được xử lý theo content/model key và retention policy.
- [ ] Positive, negative và inventory verification đều có kết quả.
- [ ] Có test idempotency, partial failure, tenant isolation và cache stale.
- [ ] Có audit, metrics và job reconciliation cho cleanup pending.

Quy trình cập nhật hoặc xóa tài liệu RAG cần đồng bộ ba lớp: source catalog, vector index và cache. Hãy ghi version mới trước, xác minh dữ liệu, commit active version cùng generation, rồi cleanup version cũ. Khi xóa, tombstone source trước để retrieval không còn chấp nhận tài liệu ngay cả khi backend cleanup đang chờ. Spring AI cung cấp `VectorStore.add`, `delete` theo ID hoặc metadata filter và `similaritySearch(SearchRequest)`; ứng dụng phải quản lý manifest, version, cache invalidation, quyền truy cập và reconciliation. Một thao tác được xem là hoàn tất khi index, cache và trạng thái nguồn đều nhất quán theo cùng một version và tenant scope.

## Tài liệu tham khảo

- [Spring AI 2.1.x API — VectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI 2.1.x API — Document](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html)
- [Spring AI 2.1.x API — SearchRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html)
- [Spring AI Reference — Vector Database Metadata Filters and Deleting Documents](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
