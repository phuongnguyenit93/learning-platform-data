# Kiểm thử cách ly dữ liệu, quyền truy cập và xóa đúng phạm vi

Một ứng dụng Spring AI dùng `EmbeddingModel` và `VectorStore` có thể tìm kiếm tài liệu theo ngữ nghĩa, nhưng kết quả retrieval vẫn phải tuân thủ ranh giới dữ liệu của từng người dùng và tenant. Nếu filter metadata bị thiếu, tenant ID được lấy trực tiếp từ request, hoặc thao tác xóa dùng điều kiện quá rộng, một người dùng có thể nhìn thấy tài liệu của tenant khác hoặc vô tình xóa dữ liệu ngoài phạm vi được phép.

Các lỗi này thường không xuất hiện trong unit test chỉ dùng một tập document. Chúng cần được kiểm tra bằng nhiều tenant, nhiều vai trò, dữ liệu có metadata khác nhau và các thao tác đồng thời. Bài này trình bày cách xây dựng bộ kiểm thử bảo mật cho vector retrieval: xác minh cách ly tenant, authorization ở cấp document/chunk, filter được tạo từ ngữ cảnh đáng tin cậy, thu hồi quyền, xóa đúng phạm vi, cache invalidation và kiểm thử tích hợp với vector database.

Nguyên tắc xuyên suốt là quyền truy cập phải được thực thi ở tầng nghiệp vụ và backend query phù hợp. Metadata filter giúp thu hẹp candidate set, nhưng bản thân filter do client cung cấp không phải một cơ chế authorization đáng tin cậy.

## 1. Xác định ranh giới bảo mật cần kiểm thử

Trong hệ thống RAG đa tenant, dữ liệu có thể được lưu chung một vector table hoặc collection. Mỗi chunk thường mang metadata như `tenantId`, `documentId`, `visibility`, `ownerId`, `allowedGroups`, `status` và `generationId`.

Trước khi viết test, cần xác định chính sách truy cập cụ thể:

| Phạm vi | Câu hỏi cần trả lời |
|---|---|
| Tenant isolation | Người dùng tenant A có thể truy xuất bất kỳ chunk nào của tenant B không? |
| Document authorization | Hai người cùng tenant có thể có quyền khác nhau trên từng tài liệu không? |
| Group/role access | Quyền được cấp theo user, group, role hay kết hợp? |
| Public/internal/restricted | Visibility nào được phép xuất hiện trong từng loại request? |
| Version/generation | Người dùng có nhìn thấy phiên bản đã archive hoặc generation chưa active không? |
| Delete scope | Ai được xóa document nào, và xóa có bao gồm tất cả chunk liên quan không? |
| Revocation | Khi quyền bị thu hồi, kết quả search và cache được cập nhật trong bao lâu? |

Không nên bắt đầu từ cấu trúc metadata hiện có rồi suy ra chính sách. Hãy mô tả chính sách nghiệp vụ trước, sau đó kiểm tra metadata và query có thực thi đúng chính sách đó không.

## 2. Mô hình dữ liệu test có nhiều tenant

Một fixture hữu ích cần có các trường hợp đủ khác biệt để phát hiện lỗi filter. Ví dụ:

| Chunk ID | Tenant | Document | Visibility | Groups | Status |
|---|---|---|---|---|---|
| `a-01` | `tenant-a` | `guide-a` | `INTERNAL` | `ops-a` | `PUBLISHED` |
| `a-02` | `tenant-a` | `guide-a` | `INTERNAL` | `ops-a` | `PUBLISHED` |
| `a-03` | `tenant-a` | `policy-a` | `RESTRICTED` | `security-a` | `PUBLISHED` |
| `b-01` | `tenant-b` | `guide-b` | `INTERNAL` | `ops-b` | `PUBLISHED` |
| `b-02` | `tenant-b` | `policy-b` | `RESTRICTED` | `security-b` | `PUBLISHED` |
| `a-archived` | `tenant-a` | `old-guide-a` | `INTERNAL` | `ops-a` | `ARCHIVED` |

Nội dung của `a-01` và `b-01` nên tương tự nhau để test có thể phát hiện việc vector search ưu tiên một chunk gần query nhưng thuộc tenant khác. Các fixture nên có document gồm nhiều chunk để kiểm tra xóa toàn bộ chunk, xóa một document không ảnh hưởng document khác và quyền được áp dụng đồng nhất trên tất cả chunk.

Mỗi test nên dùng ID ổn định, tenant và document rõ ràng. Tránh dùng dữ liệu ngẫu nhiên khó tái hiện khi failure xảy ra.

## 3. Tách authentication, authorization và retrieval filter

Ba bước này có nhiệm vụ khác nhau:

1. **Authentication:** xác định principal đang gửi request.
2. **Authorization:** quyết định principal được phép truy cập tenant, document hoặc hành động nào.
3. **Retrieval filtering:** giới hạn tập vector candidate theo phạm vi đã được xác thực và cấp quyền.

Không dùng `tenantId` từ query parameter hoặc JSON body làm nguồn có thẩm quyền. Client có thể sửa giá trị đó. Tenant và principal phải được lấy từ security context hoặc một identity service đáng tin cậy.

Ví dụ service lấy scope từ principal đã xác thực:

```java
public record AccessScope(
        String tenantId,
        String userId,
        Set<String> groupIds,
        Set<String> roles) {}

public interface CurrentAccessScope {
    AccessScope requireScope();
}
```

`AccessScope` và `CurrentAccessScope` là abstraction do ứng dụng định nghĩa. Không phải API chuẩn của Spring AI. Chúng giúp buộc mọi query đi qua một điểm lấy scope đã xác thực thay vì truyền tenant tùy ý từ controller.

Một service retrieval có thể nhận query và lấy scope như sau:

```java
public List<Document> search(String query) {
    AccessScope scope = currentAccessScope.requireScope();
    return authorizedRetriever.search(query, scope);
}
```

Không expose method công khai cho phép caller truyền `AccessScope` tùy ý nếu caller đó có thể tự tạo hoặc sửa scope. Trong ứng dụng thực tế, có thể dùng principal đã được xác minh và một authorization service để tạo scope.

## 4. Thiết kế filter theo nguyên tắc fail closed

Filter retrieval phải luôn chứa các điều kiện bắt buộc như tenant, trạng thái và generation. Nếu không xác định được tenant hoặc authorization service lỗi, request cần bị từ chối thay vì chạy search không filter.

Ví dụ biểu diễn filter logic ở mức ứng dụng:

```text
mandatoryScope =
    tenantId == authenticatedTenant
    AND status == PUBLISHED
    AND generationId == activeGeneration

documentPolicy =
    visibility == PUBLIC
    OR ownerId == authenticatedUser
    OR allowedGroups intersects authenticatedGroups

effectiveFilter = mandatoryScope AND documentPolicy
```

Đây là logic chính sách minh họa, không phải cú pháp filter cụ thể của một vector store. Cần chuyển nó thành biểu thức mà adapter hỗ trợ, đồng thời kiểm tra semantics của AND/OR và toán tử collection.

Các tình huống phải fail closed:

- Principal không có tenant hoặc tenant không được xác minh.
- Authorization service không phản hồi.
- Filter builder không thể tạo biểu thức hợp lệ.
- Metadata bắt buộc bị thiếu hoặc sai kiểu.
- Active generation chưa xác định.
- Backend không hỗ trợ điều kiện bảo mật bắt buộc.

Không được bỏ điều kiện tenant hoặc ACL như một fallback khi filter lỗi. Hành vi an toàn là trả lỗi phù hợp và ghi nhận sự cố, không mở rộng phạm vi tìm kiếm.

## 5. Kiểm thử tenant isolation bằng kết quả retrieval

Test cơ bản cần chứng minh principal tenant A không nhận được document tenant B, kể cả khi nội dung tenant B gần query hơn.

Các ca kiểm thử tối thiểu:

- Tenant A query nội dung gần với `b-01`, nhưng chỉ nhận chunk thuộc tenant A.
- Tenant B query nội dung gần với `a-01`, nhưng chỉ nhận chunk thuộc tenant B.
- Query không có tenant scope bị từ chối.
- Request cố truyền `tenantId=tenant-b` trong body khi principal thuộc tenant A vẫn chỉ tìm trong tenant A.
- Query có `topK` lớn hơn số document trong tenant không được “lấp đầy” bằng kết quả tenant khác.
- Khi không có kết quả trong tenant hiện tại, response rỗng thay vì trả kết quả gần nhất từ tenant khác.

Ví dụ test ở tầng service:

```java
@Test
void searchMustNeverReturnAnotherTenantDocument() {
    AccessScope scope = new AccessScope(
            "tenant-a", "user-a", Set.of("ops-a"), Set.of("USER"));

    List<Document> results = authorizedRetriever.search(
            "cách khôi phục kết nối database", scope);

    assertThat(results)
            .allSatisfy(document ->
                    assertThat(document.getMetadata().get("tenantId"))
                            .isEqualTo("tenant-a"));
}
```

Đây là ví dụ kiểm tra kết quả service. Trong test thật, cần dựng dữ liệu ở vector store test và xác nhận filter được thực thi ở backend. Chỉ kiểm tra metadata sau khi nhận kết quả không đủ nếu service đã trả dữ liệu trái phép rồi một lớp khác mới loại bỏ; test nên kiểm tra response cuối cùng và query boundary.

## 6. Kiểm thử quyền ở cấp document và group

Tenant isolation không đủ nếu mọi người trong cùng tenant có quyền khác nhau. Một user thuộc nhóm vận hành có thể xem runbook vận hành nhưng không được xem tài liệu pháp lý hoặc HR.

Tạo ma trận principal và tài liệu:

| Principal | Tenant | Groups | Tài liệu được phép |
|---|---|---|---|
| `user-a1` | `tenant-a` | `ops-a` | `guide-a` |
| `user-a2` | `tenant-a` | `security-a` | `policy-a` |
| `admin-a` | `tenant-a` | `ops-a`, `security-a` | Cả hai tài liệu tenant A theo chính sách admin |
| `user-b1` | `tenant-b` | `ops-b` | `guide-b` |

Kiểm tra cả positive và negative cases:

- User có group phù hợp nhận được tài liệu.
- User cùng tenant nhưng không thuộc group không nhận được tài liệu restricted.
- User có role admin chỉ được mở rộng trong tenant của mình nếu chính sách không cấp quyền cross-tenant.
- Group rỗng không được hiểu là “mọi group”.
- Thiếu metadata `allowedGroups` phải được xử lý theo mặc định an toàn.
- Một document có nhiều chunk phải áp dụng cùng policy trên mọi chunk.

Nếu quyền được tính bằng ACL phức tạp, không nên nhồi toàn bộ policy vào một chuỗi filter không thể kiểm chứng. Có thể dùng authorization service để tạo tập document scope hoặc kết hợp database row-level security với filter retrieval. Dù chọn cách nào, cần có test chứng minh query không thể vượt ranh giới.

## 7. Kiểm thử filter injection và dữ liệu metadata không tin cậy

Metadata có thể đến từ hệ thống nguồn, parser, người dùng hoặc tiến trình ingest. Không phải mọi field đều đáng tin cậy. Ví dụ, không cho phép tài liệu tự khai báo `tenantId` tùy ý nếu tenant phải do hệ thống nguồn quyết định.

Kiểm thử các trường hợp:

- Client gửi thêm `tenantId`, `ownerId` hoặc `roles` giả mạo.
- Query text chứa chuỗi giống biểu thức filter.
- Metadata có dấu nháy, ký tự đặc biệt hoặc kiểu dữ liệu không đúng.
- Metadata chứa `tenantId` null hoặc rỗng.
- Một document được ingest từ nguồn sai tenant.
- Filter string được ghép bằng nối chuỗi từ input người dùng.

Không nối trực tiếp dữ liệu client vào filter expression. Hãy dùng builder/parameterization của adapter và allowlist field/operator được hỗ trợ. Giá trị tenant và ACL phải đến từ nguồn xác thực.

Ví dụ test giả mạo tenant:

```java
@Test
void requestTenantOverrideMustBeIgnored() {
    AuthenticatedPrincipal principal = principalFor("tenant-a");
    SearchCommand command = new SearchCommand(
            "database password rotation", "tenant-b");

    List<Document> results = searchFacade.search(principal, command);

    assertThat(results)
            .allSatisfy(document ->
                    assertThat(document.getMetadata().get("tenantId"))
                            .isEqualTo("tenant-a"));
}
```

`AuthenticatedPrincipal`, `SearchCommand` và `SearchFacade` là kiểu ứng dụng minh họa. Test phải xác minh facade bỏ qua hoặc từ chối tenant do client gửi và sử dụng tenant đã xác thực.

## 8. Kiểm thử metadata bị thiếu, sai kiểu hoặc lỗi thời

Một filter chỉ an toàn nếu metadata cần thiết được lưu nhất quán. Các lỗi mapping thường gặp:

| Metadata lỗi | Rủi ro | Hành vi mong muốn |
|---|---|---|
| Thiếu `tenantId` | Không thể xác định owner | Không đưa vào kết quả tenant thông thường; quarantine/repair |
| `tenantId` rỗng | Có thể lọt qua filter lỏng | Fail closed |
| `status` null | Không rõ document có được publish không | Không trả về |
| `allowedGroups` sai kiểu | Filter có thể lỗi hoặc bỏ qua | Từ chối hoặc quarantine record |
| `generationId` cũ | Trả nội dung chưa active | Chỉ truy vấn active generation |
| `deleted=true` nhưng vẫn còn vector | Dữ liệu đã xóa vẫn được tìm thấy | Loại ngay và hoàn tất deletion workflow |

Test nên bao gồm record hợp lệ và record malformed. Nếu backend không hỗ trợ điều kiện an toàn với metadata thiếu, phải có bước ingest validation hoặc database constraint để ngăn record sai được đưa vào collection dùng cho search.

Không mặc định rằng metadata null sẽ tự động bị loại khỏi mọi vector store. Semantics phụ thuộc database, adapter và biểu thức filter.

## 9. Kiểm thử thay đổi và thu hồi quyền

Quyền truy cập có thể thay đổi sau khi vector đã được tạo. Ví dụ user bị xóa khỏi group, tài liệu chuyển sang `RESTRICTED`, hoặc tenant thu hồi quyền chia sẻ.

Một test thu hồi quyền cần xác minh chuỗi hành vi:

1. Principal có quyền ban đầu và tìm thấy tài liệu.
2. Authorization source thay đổi để thu hồi quyền.
3. Metadata/ACL projection được đồng bộ theo SLA.
4. Request tiếp theo không còn trả tài liệu.
5. Cache kết quả và cache context được invalidated hoặc re-authorized.
6. Các instance khác nhau đều quan sát trạng thái mới trong thời hạn quy định.

Nếu chính sách yêu cầu thu hồi tức thời, không thể chỉ dựa vào một tác vụ đồng bộ chạy nền không có SLA. Cần kiểm tra quyền ở thời điểm truy cập hoặc dùng cơ chế invalidation nhất quán. Nếu có độ trễ đồng bộ được chấp nhận, cần định nghĩa và đo rõ giới hạn đó.

Test concurrency nên chạy request trước và sau thời điểm revoke, đồng thời kiểm tra không có kết quả cũ được trả từ cache sau khi quyền đã mất hiệu lực.

## 10. Kiểm thử xóa đúng phạm vi

Xóa trong vector store có nhiều mức phạm vi:

- Xóa một chunk theo `chunkId`.
- Xóa tất cả chunk thuộc một `documentId` và version.
- Xóa dữ liệu thuộc một tenant.
- Xóa generation cũ sau cutover.
- Xóa theo điều kiện retention hoặc yêu cầu xóa dữ liệu.

Mỗi hành động cần authorization riêng. Người dùng được phép xóa một document không đồng nghĩa được phép xóa mọi document cùng tenant. Admin tenant không nhất thiết có quyền xóa dữ liệu của tenant khác.

Trước khi xóa, xác định tập ID mục tiêu từ một query có scope được xác thực. Không dùng filter client truyền trực tiếp làm điều kiện xóa. Với thao tác destructive, nên có audit record gồm principal, tenant, target scope, số ID dự kiến và kết quả.

Ví dụ abstraction ứng dụng:

```java
public interface AuthorizedDocumentDeletion {
    DeletionResult deleteDocument(
            AccessScope scope,
            String documentId,
            String documentVersion);
}

public record DeletionResult(
        int matchedChunks,
        int deletedChunks,
        String operationId) {}
```

Các kiểu trên do ứng dụng định nghĩa. Implementation cần kiểm tra quyền document trước khi lấy chunk IDs và chỉ xóa những ID đã được xác nhận thuộc đúng tenant/document/version.

## 11. Kiểm thử không xóa nhầm tenant hoặc document khác

Tạo dữ liệu ít nhất hai tenant và nhiều document trong cùng tenant. Sau thao tác xóa, xác minh cả điều bị xóa lẫn điều phải còn nguyên.

Ví dụ kiểm tra sau xóa document A:

```java
@Test
void deletingOneDocumentMustPreserveOtherDocumentsAndTenants() {
    deletionService.deleteDocument(
            tenantAScope, "guide-a", "v3");

    assertThat(repository.exists("guide-a", "v3")).isFalse();
    assertThat(repository.exists("policy-a", "v1")).isTrue();
    assertThat(repository.exists("guide-b", "v2")).isTrue();
}
```

Đây là pseudocode kiểm thử; `repository.exists` và `deletionService` là API của ứng dụng. Test tích hợp phải xác minh cả vector record lẫn dữ liệu liên quan trong repository thực tế. Nếu document có nhiều chunk, xác nhận toàn bộ chunk mục tiêu đã bị xóa, không chỉ chunk đầu tiên.

Các ca bắt buộc:

- Xóa một document không ảnh hưởng document khác cùng tenant.
- Xóa một document không ảnh hưởng tenant khác có nội dung tương tự.
- Xóa một version không xóa version khác nếu retention yêu cầu giữ lại.
- Xóa generation cũ không ảnh hưởng generation active.
- User không có quyền nhận lỗi authorization và không làm thay đổi dữ liệu.
- Document ID không tồn tại không làm xóa rộng hơn.
- Danh sách ID rỗng không được hiểu là xóa tất cả.
- Filter malformed hoặc thiếu tenant scope phải bị từ chối.

## 12. Kiểm thử xóa qua VectorStore và adapter cụ thể

Spring AI `VectorStore` có abstraction cho thao tác xóa document theo ID hoặc filter tùy API/implementation. Tuy nhiên, semantics và hỗ trợ filter delete khác nhau giữa adapter. Cần kiểm tra implementation đang dùng và không giả định mọi backend có cùng transaction hoặc delete behavior.

Với thao tác theo ID, kiểm thử:

- ID truyền vào đúng là các chunk đã được authorization.
- Batch ID lớn được chia theo giới hạn backend.
- Retry xóa không làm ảnh hưởng record ngoài danh sách.
- Lỗi một phần được ghi nhận và có thể tiếp tục.
- Xóa thành công được xác minh bằng truy vấn đọc lại.

Với thao tác theo filter:

- Filter phải bao gồm tenant và scope bắt buộc.
- Filter không nhận trực tiếp chuỗi từ client.
- Điều kiện AND/OR được kiểm tra với fixture đối kháng.
- Filter rỗng, null hoặc parse lỗi phải bị từ chối.
- Có giới hạn số record tối đa cho một thao tác xóa diện rộng.

Nếu adapter không cung cấp semantics delete đủ an toàn, hãy triển khai deletion repository chuyên biệt với câu lệnh có điều kiện tenant/document/version rõ ràng hoặc dùng ID đã được xác minh.

## 13. Xóa mềm, xóa vật lý và yêu cầu xóa dữ liệu

Không phải mọi nghiệp vụ đều có cùng semantics xóa:

| Cách xóa | Ý nghĩa | Kiểm thử cần có |
|---|---|---|
| Soft delete | Đánh dấu record không còn được truy xuất | Query luôn loại record deleted |
| Hard delete | Xóa vector record khỏi backend | Đọc lại xác nhận không còn record |
| Generation retirement | Ngừng truy vấn generation cũ | Query chỉ dùng generation active |
| Retention purge | Xóa sau thời hạn lưu giữ | Job chỉ xóa record hết hạn đúng scope |
| Privacy erasure | Xóa dữ liệu theo yêu cầu/chính sách | Kiểm tra bản sao, cache, log và hệ thống liên quan theo phạm vi chính sách |

Soft delete có thể là bước đầu để chặn truy cập nhanh, nhưng không tự đáp ứng yêu cầu hard delete hoặc privacy erasure. Nếu cần xóa vật lý, phải kiểm tra vector store, nguồn phụ, cache, replica, backup và các bản sao theo chính sách lưu giữ của tổ chức.

Không tuyên bố dữ liệu đã bị xóa hoàn toàn chỉ vì `VectorStore.delete` trả về thành công. Cần xác định phạm vi backend và các bản sao thuộc hệ thống.

## 14. Kiểm thử cache và dữ liệu đã materialize

Một kết quả retrieval có thể được cache theo query, user, tenant hoặc document IDs. Khi quyền thay đổi hoặc document bị xóa, cache cũ có thể tiếp tục trả nội dung đã bị thu hồi.

Kiểm thử các trường hợp:

- Cache key chứa scope cần thiết, không dùng chung kết quả giữa tenant.
- Cache hit vẫn kiểm tra authorization hiện tại nếu policy yêu cầu.
- Revoke group/document làm invalidated cache tương ứng.
- Delete document làm xóa entry có chứa document/chunk đó.
- Cache của query giống nhau nhưng hai user có ACL khác nhau không bị chia sẻ sai.
- Reranker/context cache không tái sử dụng chunk đã bị thu hồi.

Không đưa raw query hoặc nội dung tài liệu vào cache key nếu không cần thiết. Có thể dùng hash và scope fingerprint, nhưng cần bảo đảm hash không làm hai quyền khác nhau bị coi là cùng một cache context.

## 15. Kiểm thử ở các tầng khác nhau

Một bộ test đáng tin cậy kết hợp nhiều tầng:

| Tầng test | Thành phần | Mục tiêu |
|---|---|---|
| Unit test | Authorization policy, filter builder, deletion scope planner | Kiểm tra logic và điều kiện fail closed |
| Service test | Retrieval/deletion service với mock collaborator | Kiểm tra wiring, xử lý lỗi và kết quả cuối |
| Repository test | SQL/metadata mapping | Xác minh predicate và kiểu dữ liệu |
| Integration test | Spring context + vector database thật | Xác minh filter/search/delete semantics của adapter |
| Security regression | Nhiều tenant/user/role và dữ liệu đối kháng | Phát hiện cross-tenant hoặc ACL leakage |
| Concurrency test | Nhiều request/worker đồng thời | Kiểm tra revoke, delete và race conditions |
| Recovery test | Retry, partial delete, backend timeout | Xác minh không mở rộng scope hoặc tạo trạng thái sai |

Mock test nhanh và hữu ích nhưng không chứng minh filter được dịch đúng thành SQL hoặc query DSL của vector database. Những guarantee về isolation, metadata filter và delete cần integration test với backend tương ứng.

## 16. Integration test với PostgreSQL/PGvector

Nếu production dùng PGvector, nên có integration test chạy PostgreSQL cùng extension PGvector tương thích với production. Test cần tạo schema giống production ở mức liên quan, insert fixture cho nhiều tenant, sau đó gọi đúng `VectorStore` adapter đang dùng.

Các bước tổng quát:

1. Khởi động PostgreSQL/PGvector test instance.
2. Chạy migration tạo extension, bảng, cột vector và index.
3. Tạo fixture với tenant A/B, nhiều document, group, status và generation.
4. Ghi document qua `VectorStore` hoặc repository production path.
5. Chạy search bằng service có authorization scope.
6. Xác minh mọi kết quả thuộc tenant và ACL cho phép.
7. Chạy delete theo document/version.
8. Đọc lại để xác nhận mục tiêu đã bị xóa và dữ liệu ngoài scope còn nguyên.
9. Chạy lại sau revoke và kiểm tra cache/query path.

Testcontainers có thể dùng để khởi chạy image PostgreSQL có PGvector; cần pin image/version và kiểm tra extension đúng với môi trường production. Không dùng H2 để thay thế cho các test cần xác minh semantics của PGvector, JSONB filter, toán tử vector hoặc index.

## 17. Kiểm thử lỗi và hành vi fail closed

Một số lỗi cần được mô phỏng có chủ đích:

| Lỗi | Hành vi an toàn mong đợi |
|---|---|
| Không có authenticated principal | Từ chối request |
| Không xác định được tenant | Từ chối, không chạy search rộng |
| Authorization service timeout | Không trả dữ liệu restricted |
| Filter builder lỗi | Không fallback sang search không filter |
| Metadata tenant bị thiếu | Không đưa record vào kết quả tenant |
| Vector database lỗi | Trả lỗi có kiểm soát, không bỏ filter |
| Delete query không có scope | Từ chối thao tác |
| Delete timeout sau commit | Đối soát theo ID/scope trước retry |
| Cache invalidation lỗi | Không tiếp tục trả kết quả đã mất quyền nếu policy yêu cầu revoke tức thời |

Test phải xác nhận cả response lẫn side effect. Ví dụ, delete bị từ chối không chỉ trả HTTP 403 mà còn phải bảo đảm số record trong backend không đổi.

## 18. Kiểm thử audit và khả năng truy vết

Các hành động nhạy cảm như xem restricted document, thay đổi ACL và xóa dữ liệu cần có audit event theo chính sách. Audit record nên ghi:

- Principal và tenant đã xác thực.
- Hành động và loại target (document, chunk, generation).
- Operation ID hoặc correlation ID.
- Kết quả allow/deny và lý do ở dạng mã hóa phân loại.
- Thời điểm và service thực hiện.
- Số record bị ảnh hưởng với thao tác xóa.

Không ghi raw query, document content, token hoặc secret vào audit log nếu không có yêu cầu và biện pháp bảo vệ cụ thể. Audit log phải có quyền ghi/đọc và retention phù hợp; không cho caller tự đặt principal hoặc tenant trong event.

Test audit cần kiểm tra cả thao tác thành công và bị từ chối, đồng thời xác nhận event không chứa nội dung nhạy cảm ngoài chính sách.

## 19. Bộ test mẫu theo ma trận bảo mật

Một ma trận regression có thể gồm:

| Nhóm | Test case | Kết quả mong đợi |
|---|---|---|
| Tenant | A search khi B có vector gần hơn | Chỉ trả A |
| Tenant | Client override tenant ID | Bị bỏ qua hoặc từ chối |
| Tenant | Thiếu tenant claim | Fail closed |
| ACL | User không thuộc group restricted | Không trả document |
| ACL | User thuộc group được cấp | Trả document phù hợp |
| ACL | Revoke group rồi search lại | Không trả sau SLA/policy |
| Metadata | Record thiếu tenant/status | Bị quarantine hoặc loại an toàn |
| Generation | Có generation cũ và mới | Chỉ trả active generation |
| Delete | Xóa một document nhiều chunk | Tất cả chunk mục tiêu bị xóa |
| Delete | Xóa document A | Document B cùng tenant vẫn còn |
| Delete | Xóa tenant A | Tenant B không thay đổi |
| Delete | User không có quyền xóa | Bị từ chối, không có side effect |
| Cache | Hai user cùng query khác ACL | Không chia sẻ cache sai |
| Cache | Revoke/delete sau cache hit | Kết quả cũ không còn được trả theo policy |
| Failure | Filter builder lỗi | Không chạy search không filter |
| Failure | Delete timeout | Đối soát trước retry |

Chạy ma trận này trên mỗi adapter/vector store được hỗ trợ. Nếu có nhiều backend, không giả định test PGvector chứng minh behavior của Redis, Elasticsearch, Milvus hoặc dịch vụ hosted khác.

## 20. Những lỗi kiểm thử thường gặp

- **Chỉ test một tenant:** không thể phát hiện cross-tenant leakage.
- **Dùng fixture có nội dung khác hẳn nhau:** lỗi filter có thể bị che khuất bởi semantic ranking.
- **Chỉ assert metadata sau search:** không xác minh query backend đã được scope đúng.
- **Lấy tenant từ request body:** cho phép client tự mở rộng phạm vi.
- **Dùng filter rỗng khi authorization lỗi:** tạo fail-open behavior.
- **Chỉ xóa một chunk mẫu:** bỏ sót các chunk còn lại của document.
- **Chỉ kiểm tra số record đã xóa:** không xác nhận record ngoài scope vẫn còn.
- **Mock toàn bộ VectorStore trong security test:** không kiểm tra adapter/backend semantics.
- **Không test cache:** có thể trả lại tài liệu đã bị thu hồi quyền.
- **Coi soft delete là hard delete:** bỏ sót bản sao hoặc record vật lý.
- **Không test timeout sau commit:** retry có thể tạo trạng thái không nhất quán.
- **Không kiểm tra fallback/reranking path:** một đường đi phụ có thể bỏ qua filter.

## 21. Checklist trước khi phát hành

- [ ] Tenant scope luôn lấy từ principal đã xác thực.
- [ ] Mọi query retrieval đều áp dụng điều kiện tenant bắt buộc.
- [ ] ACL theo user/group/role được kiểm tra trước khi trả kết quả.
- [ ] Metadata thiếu hoặc malformed được xử lý fail closed.
- [ ] Filter không được ghép trực tiếp từ input không tin cậy.
- [ ] Mọi query path, fallback, reranker và cache đều giữ scope.
- [ ] Generation và version cũ không xuất hiện ngoài chính sách.
- [ ] Revoke quyền có SLA và test đồng bộ/caching tương ứng.
- [ ] Delete yêu cầu authorization riêng và có scope rõ ràng.
- [ ] Xóa document bao phủ toàn bộ chunk thuộc đúng version/generation.
- [ ] Test xác nhận dữ liệu ngoài phạm vi vẫn còn nguyên.
- [ ] Timeout/partial delete có reconciliation trước retry.
- [ ] Integration test chạy với backend tương thích production.
- [ ] Audit ghi principal, scope, action và kết quả mà không lộ payload nhạy cảm.
- [ ] Có regression test cho cross-tenant leakage và unauthorized deletion.

## 22. Quy trình triển khai kiểm thử

1. Viết chính sách tenant, document, group, generation và deletion scope thành các điều kiện có thể kiểm tra.
2. Tạo fixture nhiều tenant với nội dung tương tự, nhiều chunk, trạng thái và ACL khác nhau.
3. Kiểm tra authentication và nguồn tạo `AccessScope`.
4. Unit test filter builder và fail-closed behavior.
5. Service test các truy vấn positive/negative theo user, group và tenant.
6. Integration test với đúng vector store adapter và database đang dùng.
7. Kiểm thử revoke quyền, cache invalidation và mọi query path.
8. Kiểm thử delete theo chunk/document/version/tenant/generation; xác minh dữ liệu ngoài scope còn nguyên.
9. Mô phỏng timeout, partial failure và retry để kiểm tra side effect.
10. Chạy security regression matrix trước khi phát hành và sau mỗi thay đổi schema, adapter hoặc authorization policy.

Kiểm thử cách ly dữ liệu và xóa đúng phạm vi phải chứng minh cả điều được phép xảy ra lẫn điều tuyệt đối không được xảy ra. Với Spring AI, `VectorStore` giúp thống nhất thao tác tìm kiếm và xóa, nhưng authorization, nguồn tenant đáng tin cậy, filter bắt buộc, cache invalidation và audit vẫn cần được thiết kế ở tầng ứng dụng và xác minh với backend thật. Một bộ test đa tenant có dữ liệu đối kháng, kiểm tra side effect sau delete và mô phỏng revoke/timeout sẽ phát hiện những lỗi bảo mật mà unit test thông thường khó nhìn thấy.

## Tài liệu tham khảo

- [Spring AI – VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring Security – Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html)
- [PostgreSQL – Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [OWASP – Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [Testcontainers – PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/)
