# Phân quyền tài liệu ngay ở bước thu thập và truy xuất

Trong ứng dụng **SPRING_AI_RAG**, việc đưa tài liệu vào vector store và tìm các đoạn liên quan đều phải tuân theo quyền truy cập của người dùng. Retriever có thể tìm đúng đoạn văn về mặt ngữ nghĩa nhưng vẫn trả về dữ liệu mà người gửi câu hỏi không được phép xem. Nếu chỉ kiểm tra quyền ở giao diện hoặc sau khi câu trả lời đã được tạo, nội dung nhạy cảm có thể đã lọt vào prompt, log, cache hoặc response.

Phân quyền cần được thiết kế xuyên suốt vòng đời dữ liệu: xác định quyền tại nguồn khi thu thập tài liệu, gắn metadata quyền vào tài liệu và các chunk, áp dụng filter dựa trên danh tính đã xác thực khi truy xuất, rồi kiểm tra lại quyền trước khi đưa evidence vào chat model. Quyền phải được lấy từ nguồn quản lý danh tính và chính sách đáng tin cậy ở phía server; không để client hoặc mô hình tự quyết định phạm vi được phép.

Bài học này trình bày cách tổ chức access control cho RAG bằng Spring AI, từ ingestion đến retrieval, bao gồm tenant isolation, ACL, metadata, filter expression, thay đổi và thu hồi quyền, cache, logging và kiểm thử bảo mật. Mục tiêu là bảo đảm người dùng chỉ nhận được bằng chứng mà họ được phép truy cập, kể cả khi dữ liệu được chia nhỏ, lập chỉ mục hoặc truy xuất qua nhiều nguồn.

## 1. Vì sao phải phân quyền ở cả ingestion và retrieval?

Có hai thời điểm quan trọng trong pipeline:

- **Ingestion:** hệ thống đọc tài liệu, xác định nguồn, chủ sở hữu, tenant, nhóm được phép và phạm vi sử dụng. Quyền cần được ghi nhận cùng metadata để index có thể lọc.
- **Retrieval:** hệ thống xác thực người gọi, xác định principal và quyền hiện hành, sau đó chỉ tìm trong phạm vi dữ liệu được phép.

Nếu chỉ phân quyền lúc ingestion, quyền có thể thay đổi sau khi tài liệu đã được index. Một nhân viên chuyển phòng ban hoặc bị thu hồi quyền vẫn có thể tìm thấy chunk cũ nếu index không được cập nhật.

Nếu chỉ phân quyền ở retrieval mà metadata tài liệu không có tenant hoặc ACL đáng tin cậy, retriever không có đủ thông tin để giới hạn tìm kiếm. Hệ thống có thể phải tải quá nhiều nội dung rồi mới lọc, làm tăng nguy cơ rò rỉ qua log, cache hoặc các bước reranking.

Vì vậy, ingestion tạo ra thông tin quyền có nguồn gốc; retrieval sử dụng quyền hiện hành để giới hạn tìm kiếm. Với dữ liệu nhạy cảm, cần thêm bước kiểm tra quyền cuối cùng trước khi đưa tài liệu vào context của chat model.

## 2. Mô hình bảo mật cho tài liệu RAG

Một thiết kế phân quyền nên mô tả rõ các thành phần:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Principal | Danh tính đang thực hiện request | user ID, service account |
| Tenant | Ranh giới dữ liệu của tổ chức hoặc khách hàng | tenant-42 |
| Resource | Tài liệu hoặc đoạn dữ liệu được bảo vệ | policy-hr-001 |
| Action | Hành động cần được cấp quyền | read, search, download |
| ACL/Policy | Quy tắc xác định principal nào được phép làm gì | nhóm HR được đọc tài liệu |
| Scope | Phạm vi áp dụng của quyền | phòng ban, dự án, môi trường |
| Decision | Kết quả kiểm tra quyền | allow hoặc deny |
| Policy version | Phiên bản chính sách đã áp dụng | acl-revision-18 |

Cần phân biệt danh tính với quyền. User ID chỉ cho biết ai đang gọi; nó không tự chứng minh người đó được phép đọc mọi tài liệu trong tenant. Tương tự, việc một tài liệu có metadata tenant trùng với người dùng không có nghĩa người dùng được đọc tài liệu đó.

Một quyết định truy cập thường phụ thuộc nhiều yếu tố: tenant, principal, group membership, resource classification, action, thời điểm hiệu lực và trạng thái tài liệu. Ứng dụng cần xác định rõ quy tắc kết hợp giữa các điều kiện này.

## 3. Phân biệt tenant isolation, RBAC và ABAC

Các mô hình kiểm soát truy cập có thể kết hợp với nhau.

### 3.1. Tenant isolation

Tenant isolation tách dữ liệu của các tổ chức hoặc khách hàng. Mỗi tài liệu được gắn tenant ID từ nguồn đáng tin cậy. Khi truy xuất, server bắt buộc giới hạn trong tenant của principal đã xác thực.

Tenant filter là điều kiện nền tảng. Không được bỏ filter tenant chỉ vì một user có vai trò quản trị ứng dụng, trừ khi có một luồng cross-tenant được cấp quyền rõ ràng và được audit riêng.

### 3.2. Role-Based Access Control (RBAC)

RBAC cấp quyền thông qua vai trò. Ví dụ:

- HR_READER được đọc chính sách nhân sự.
- SECURITY_AUDITOR được đọc bằng chứng audit.
- FINANCE_APPROVER được đọc quy trình phê duyệt tài chính.

RBAC dễ quản lý khi nhóm người dùng có trách nhiệm tương đối ổn định. Tuy nhiên, role có thể quá rộng nếu mọi người trong một bộ phận đều được đọc tất cả tài liệu.

### 3.3. Attribute-Based Access Control (ABAC)

ABAC quyết định quyền dựa trên thuộc tính của principal, resource và môi trường. Ví dụ, user chỉ được đọc tài liệu khi cùng tenant, thuộc dự án được gán, tài liệu đang hiệu lực và mức phân loại không vượt clearance của user.

Một biểu thức logic minh họa:

```text
ALLOW khi:
  principal.tenant_id == resource.tenant_id
  AND principal có quyền read
  AND (
       resource.visibility == "tenant"
       OR principal nằm trong resource.allowed_principals
       OR principal có group nằm trong resource.allowed_groups
  )
  AND resource.status == "published"
  AND resource.classification <= principal.clearance
```

Đây là mô hình minh họa. Quy tắc thực tế cần phản ánh chính sách của tổ chức, bao gồm deny rule, ngoại lệ, thời hạn và quan hệ kế thừa.

### 3.4. Kết hợp RBAC và ABAC

Một ứng dụng RAG thường dùng tenant isolation làm điều kiện bắt buộc, RBAC để kiểm soát chức năng và ABAC để giới hạn tài liệu theo thuộc tính cụ thể. Không nên cố gắng nhồi toàn bộ chính sách phức tạp vào một role duy nhất.

## 4. Xác định quyền ở nguồn tài liệu khi ingestion

Ingestion là nơi hệ thống tiếp nhận nội dung và metadata từ nguồn. Quyền cần được lấy từ nguồn có thẩm quyền, chẳng hạn hệ thống quản lý tài liệu, kho đối tượng, DMS, SharePoint hoặc dịch vụ IAM.

Thông tin cần thu thập tùy mô hình bảo mật:

- tenant_id: tenant sở hữu tài liệu.
- source_id: hệ thống nguồn.
- document_id: định danh tài liệu gốc.
- owner_id: chủ sở hữu hoặc đơn vị chịu trách nhiệm.
- allowed_users: danh sách principal được phép nếu ACL theo user.
- allowed_groups: nhóm được phép.
- visibility: phạm vi như private, group hoặc tenant.
- classification: mức phân loại dữ liệu.
- status: published, draft, archived hoặc revoked.
- effective_from và effective_to: thời gian hiệu lực.
- acl_version: phiên bản ACL đã đồng bộ.
- source_revision: revision nội dung từ hệ thống nguồn.

Không để người tải file tự khai báo tenant_id, owner_id hoặc allowed_groups rồi coi đó là metadata đã xác minh. Nếu user có thể sửa những trường này, họ có thể tự cấp quyền cho mình hoặc đưa tài liệu vào tenant khác.

### 4.1. Lấy ACL từ nguồn có thẩm quyền

Một quy trình ingestion nên:

1. Xác thực connector hoặc service account truy cập nguồn.
2. Đọc nội dung tài liệu và metadata bảo mật từ API nguồn.
3. Chuẩn hóa user/group ID theo danh tính nội bộ.
4. Xác định tenant và resource owner từ hệ thống quản lý.
5. Kiểm tra trạng thái, classification và thời hạn hiệu lực.
6. Tạo metadata ACL có version.
7. Chia tài liệu thành chunk và kế thừa metadata bảo mật.
8. Index nội dung và metadata theo cách nguyên tử hoặc có trạng thái publish rõ ràng.
9. Lưu mapping để cập nhật hoặc xóa tất cả chunk khi quyền thay đổi.

Nếu không thể xác minh ACL, không nên index tài liệu vào corpus có thể truy cập bởi người dùng. Có thể đưa tài liệu vào vùng quarantine chờ xử lý.

### 4.2. Không suy diễn quyền từ nội dung

Một tài liệu có dòng “chỉ dành cho ban điều hành” không đủ để hệ thống tự tạo ACL nếu nguồn quản lý quyền không xác nhận. Nội dung văn bản và metadata quyền là hai loại dữ liệu khác nhau. Metadata bảo mật phải có nguồn gốc và quy trình xác minh riêng.

## 5. Kế thừa ACL xuống từng chunk

Vector store thường lưu các đoạn nhỏ thay vì tài liệu nguyên bản. Vì vậy, metadata bảo mật của tài liệu phải được kế thừa xuống mọi chunk được tạo ra từ tài liệu đó.

Ví dụ, một tài liệu có metadata:

```yaml
tenant_id: tenant-42
document_id: policy-hr-001
allowed_groups:
  - hr-operations
  - hr-audit
classification: confidential
status: published
acl_version: 18
```

Mọi chunk từ tài liệu này phải mang cùng phạm vi bảo mật tương ứng. Nếu một chunk thiếu tenant_id hoặc allowed_groups, nó có thể trở thành lỗ hổng khi truy xuất.

### 5.1. Metadata chunk nên giữ những trường nào?

| Metadata | Ý nghĩa |
|---|---|
| tenant_id | Ranh giới tenant |
| document_id | Tài liệu gốc |
| chunk_id | Định danh chunk |
| source_id | Nguồn xuất xứ |
| allowed_principals | Principal được phép đọc |
| allowed_groups | Group được phép đọc |
| visibility | Phạm vi chia sẻ |
| classification | Mức nhạy cảm |
| document_status | Trạng thái tài liệu |
| effective_from/to | Thời hạn hiệu lực |
| acl_version | Phiên bản quyền |
| source_revision | Phiên bản nội dung |

Không phải vector store nào cũng hỗ trợ cùng kiểu dữ liệu, mảng, phép so sánh hoặc filter phức tạp. Cần xác minh khả năng filter của adapter đang dùng. Nếu store không hỗ trợ mảng group, có thể chuẩn hóa thành một bản ghi quyền riêng, dùng trường scalar đã mã hóa phù hợp hoặc thực hiện prefilter qua một hệ thống metadata được bảo vệ.

### 5.2. Không để chunk tự mở rộng quyền

Chunk chỉ kế thừa hoặc thu hẹp quyền theo quy tắc đã định. Không để bước summarization, enrichment hoặc chunk transformation tự đặt visibility rộng hơn tài liệu gốc.

Nếu một chunk tổng hợp nội dung từ nhiều tài liệu, quyền của chunk tổng hợp phải là giao của các quyền nguồn hoặc được xác định bằng một policy riêng đã phê duyệt. Không lấy hợp của ACL vì điều đó có thể làm lộ nội dung của nguồn hạn chế cho nhóm người dùng rộng hơn.

### 5.3. Tài liệu có nhiều vùng quyền khác nhau

Nếu các phần trong cùng một tài liệu có ACL khác nhau, không gán một ACL chung rộng nhất cho toàn bộ tài liệu. Cần chia resource theo vùng bảo mật trước khi chunking hoặc gắn metadata riêng cho từng vùng. Chunk không được vượt qua ranh giới quyền bằng cách ghép đoạn công khai và đoạn hạn chế vào cùng một nội dung.

## 6. Lưu ACL và metadata trong kiến trúc RAG

Có hai cách phổ biến để tổ chức thông tin quyền.

### 6.1. ACL snapshot trong metadata index

Khi ingestion, sao chép một snapshot ACL vào metadata của chunk. Khi retrieval, vector store dùng metadata filter để giảm tập ứng viên.

Ưu điểm:

- Filter được thực hiện gần nơi tìm kiếm.
- Giảm khả năng chunk ngoài quyền đi vào reranker và prompt.
- Ít round-trip tới hệ thống ACL khi truy vấn.

Hạn chế:

- ACL có thể thay đổi sau khi index.
- Đồng bộ quyền có độ trễ.
- Một số vector store giới hạn khả năng biểu diễn danh sách group hoặc biểu thức phức tạp.

Snapshot cần có acl_version và cơ chế cập nhật. Với dữ liệu nhạy cảm, không nên coi snapshot là nguồn quyền cuối cùng nếu có thể bị stale.

### 6.2. ACL lookup động

Thay vì sao chép toàn bộ ACL, index lưu định danh tài liệu và tenant; ứng dụng tra cứu quyền từ policy service khi cần.

Ưu điểm:

- Quyền mới có thể được áp dụng nhanh hơn.
- Policy tập trung ở một nơi.
- Hỗ trợ rule phức tạp và điều kiện theo thời gian.

Hạn chế:

- Thêm độ trễ và tải cho policy service.
- Cần batch authorization để tránh gọi từng chunk.
- Phải xử lý khi policy service timeout hoặc không sẵn sàng.

### 6.3. Mô hình kết hợp

Một thiết kế thực tế thường dùng snapshot để prefilter trong vector store và kiểm tra động với policy service trước khi sử dụng evidence. Snapshot giảm tập ứng viên; policy hiện hành xác nhận quyền cuối cùng.

Nếu policy service không thể xác nhận quyền cho tài liệu nhạy cảm, hành vi mặc định phải là từ chối sử dụng tài liệu đó trong request hiện tại. Không fallback sang kết quả chưa được kiểm tra.

## 7. Xác thực principal và xây dựng security context

Khi nhận request, ứng dụng phải xác thực người dùng trước khi tạo retrieval filter.

Security context nên được tạo từ token/session đã xác minh và chứa các thông tin tối thiểu:

- Principal ID ổn định.
- Tenant ID đã xác thực.
- Group membership hoặc reference tới group claims.
- Roles/scopes.
- Clearance hoặc classification level nếu có.
- Thời điểm xác thực và thời hạn token.
- Correlation ID cho audit.

Không tin các trường quyền do client gửi trong JSON body, query parameter hoặc custom header nếu chưa được server xác minh. Client có thể gửi tenant_id=tenant-42, nhưng server phải xác định tenant thật từ identity/session và kiểm tra membership.

### 7.1. Security context phải theo request

Trong ứng dụng Spring, không lưu principal hiện tại vào field mutable của singleton service. Nhiều request chạy đồng thời có thể ghi đè context của nhau và làm query của user A dùng quyền user B.

Có thể truyền một object bất biến qua các service:

```java
public record RetrievalSecurityContext(
        String principalId,
        String tenantId,
        Set<String> roles,
        Set<String> groups,
        String classificationClearance,
        String correlationId) {
}
```

Đây là kiểu dữ liệu minh họa do ứng dụng định nghĩa. Trong Spring Security, thông tin xác thực thường được lấy từ SecurityContextHolder ở luồng xử lý tương ứng hoặc từ principal của reactive security context trong WebFlux. Với tác vụ async/reactive, cần dùng cơ chế truyền context phù hợp; không giả định ThreadLocal tự động đi qua mọi scheduler hoặc reactive chain.

### 7.2. Phân quyền ở service layer

Controller xác thực request nhưng service chịu trách nhiệm áp dụng policy trước khi truy xuất. Không chỉ dựa vào việc endpoint đã được bảo vệ bằng role chung như ROLE_USER.

Ví dụ, hai user đều có quyền gọi endpoint /ask, nhưng có thể có quyền đọc các tài liệu khác nhau. Authorization phải được áp dụng ở mức resource/document.

## 8. Tạo retrieval filter từ quyền phía server

Khi principal đã được xác thực, ứng dụng tạo filter expression dựa trên security context. Filter phải được xây từ các giá trị đã xác minh, không lấy trực tiếp chuỗi filter do client cung cấp.

Một điều kiện cơ bản:

```text
tenant_id == authenticatedTenant
AND document_status == "published"
AND (
    visibility == "tenant"
    OR principal_id IN allowed_principals
    OR group_id IN authenticatedGroups
)
```

Cú pháp thực tế phụ thuộc vector store. Một số store hỗ trợ metadata filter với biểu thức AND/OR, một số hỗ trợ hạn chế hơn hoặc cần chuyển filter sang cú pháp riêng.

### 8.1. Ví dụ Filter Expression trong Spring AI

Spring AI cung cấp abstraction filter expression cho các vector store adapter hỗ trợ metadata filtering. Ví dụ minh họa cách tạo điều kiện bằng builder:

```java
Filter.ExpressionBuilder builder = new Filter.ExpressionBuilder();

Filter.Expression tenantFilter =
        builder.eq("tenant_id", security.tenantId());

Filter.Expression publishedFilter =
        builder.eq("document_status", "published");

Filter.Expression scopeFilter =
        builder.or(
                builder.eq("visibility", "tenant"),
                builder.in("allowed_principals",
                        List.of(security.principalId())),
                builder.in("allowed_groups",
                        new ArrayList<>(security.groups()))
        );

Filter.Expression finalFilter =
        builder.and(
                tenantFilter,
                publishedFilter,
                scopeFilter
        );

SearchRequest request = SearchRequest.builder()
        .query(retrievalQuery)
        .topK(10)
        .filterExpression(finalFilter)
        .build();

List<Document> documents =
        vectorStore.similaritySearch(request);
```

Đây là ví dụ khái niệm. Tên package, overload của Filter.ExpressionBuilder, phép in và cách chuyển expression sang adapter phụ thuộc phiên bản Spring AI và vector store. Cần đối chiếu API cụ thể trước khi sử dụng. Nếu adapter không hỗ trợ một phép toán, phải chuyển sang chiến lược lọc tương đương đã được kiểm tra; không được bỏ điều kiện quyền để code chạy.

### 8.2. Luôn có tenant filter bắt buộc

Tenant filter phải được thêm ở server cho mọi truy vấn tenant-scoped. Không cho phép caller truyền filter tùy ý để thay thế hoặc ghi đè điều kiện tenant.

Có thể tách filter thành hai phần:

- Mandatory security filter: tenant, status, classification và ACL.
- Business filter: loại tài liệu, ngày, chủ đề hoặc các tiêu chí nghiệp vụ do request yêu cầu.

Filter cuối là phép AND giữa hai phần. Business filter không được phép nới lỏng mandatory security filter.

### 8.3. Xử lý danh sách group lớn

Nếu user thuộc hàng trăm hoặc hàng nghìn group, một biểu thức IN lớn có thể vượt giới hạn store hoặc làm query chậm. Có thể dùng group hierarchy đã chuẩn hóa, quyền theo resource collection, ACL lookup động theo batch, materialized access scope có thời hạn ngắn hoặc search partition theo tenant/security domain.

Không cắt bớt group list theo cách tùy tiện vì có thể làm thiếu kết quả hợp lệ hoặc thay đổi ý nghĩa quyền. Nếu không thể biểu diễn an toàn, chuyển sang authorization service hoặc partition phù hợp.

## 9. Phân quyền trước và sau retrieval

Filter tại vector store là lớp bảo vệ đầu tiên nhưng không phải lúc nào cũng đủ.

Một pipeline an toàn có thể gồm:

1. Xác thực principal.
2. Tạo security context từ server.
3. Tạo mandatory metadata filter.
4. Chạy vector/hybrid retrieval trong phạm vi filter.
5. Batch kiểm tra quyền hiện hành của các document ID được trả về.
6. Loại kết quả không còn quyền hoặc metadata không nhất quán.
7. Rerank các kết quả đã được xác nhận.
8. Chọn context và tạo prompt.
9. Trước khi trả response, kiểm tra citation và quyền của nguồn nếu policy yêu cầu.

Kiểm tra lại sau retrieval giúp xử lý ACL vừa bị thu hồi nhưng snapshot trong index chưa cập nhật. Tuy nhiên, nó không thể thay thế prefilter: tài liệu ngoài quyền không nên đi vào các bước reranking, telemetry hoặc model prompt ngay từ đầu.

Nếu vector store không thể áp dụng ACL filter, có thể tìm ứng viên trong một partition an toàn hoặc metadata service được kiểm soát rồi authorize trước khi đọc nội dung. Không được lấy nội dung nhạy cảm ra ngoài rồi chỉ ẩn khỏi câu trả lời cuối cùng.

## 10. Không để query rewriting làm mất điều kiện quyền

Trong conversational RAG, query rewriting có thể chuyển câu hỏi phụ thuộc lịch sử thành truy vấn độc lập. Bước này chỉ được thay đổi nội dung tìm kiếm, không được quyết định danh tính hoặc quyền.

Ví dụ:

- User hỏi: “Tài liệu của dự án Alpha nói gì về thời hạn?”
- Query rewriting tạo câu hỏi: “Thời hạn lưu nhật ký của dự án Alpha là bao lâu?”
- Server vẫn tạo tenant và ACL filter từ principal đã xác thực.

Không để LLM tự sinh tenant_id, allowed_groups, classification hoặc raw filter expression. Nếu câu hỏi nhắc đến tenant khác, đó chỉ là nội dung người dùng yêu cầu; nó không cấp quyền truy cập tenant đó.

Các filter quyền phải được áp dụng sau query rewriting và được xây dựng độc lập với kết quả từ model.

## 11. Phân quyền cho hybrid retrieval và reranking

RAG có thể kết hợp vector search, keyword search, BM25, full-text search hoặc nhiều retriever. Mỗi nhánh phải dùng cùng một security scope.

Một lỗi thường gặp là vector retriever có tenant filter nhưng keyword retriever không có. Khi hợp nhất kết quả, nhánh keyword có thể đưa tài liệu ngoài quyền vào danh sách cuối.

Các yêu cầu:

- Áp dụng mandatory security filter ở từng retriever.
- Không gộp kết quả từ nguồn chưa được authorize.
- Deduplicate theo document/chunk ID sau khi đã xác nhận quyền.
- Rerank chỉ trên candidate đã được phép.
- Context compression chỉ nhận nội dung đã authorize.
- Nếu một nguồn không hỗ trợ filter, dùng partition hoặc authorization layer phù hợp trước khi lấy nội dung.

Reranker không phải thành phần bảo mật. Nó chỉ sắp xếp độ liên quan. Không dựa vào reranker để loại tài liệu ngoài quyền.

## 12. Cache phải gắn với security scope

Cache RAG có thể lưu query embedding, retrieval result, context đã ghép hoặc câu trả lời. Nếu cache key không chứa phạm vi quyền, kết quả của user A có thể được trả cho user B.

Một cache key nên xem xét tenant ID, principal hoặc security scope hash, ACL/policy version, query đã chuẩn hóa, retrieval filter, corpus/index snapshot và model/prompt version nếu cache answer.

Ví dụ:

```text
cache_key = hash(
    tenant_id,
    principal_scope_hash,
    acl_version,
    normalized_query,
    retrieval_filter,
    corpus_snapshot
)
```

Không chỉ dùng query text làm cache key. Hai user hỏi cùng một câu nhưng có quyền khác nhau có thể nhận tập evidence khác nhau.

Khi ACL thay đổi hoặc quyền bị thu hồi, cần invalidate cache liên quan hoặc bảo đảm cache entry hết hạn đủ nhanh và có bước authorization lại trước khi sử dụng. Với tài liệu nhạy cảm, cache context/answer có thể cần tắt hoặc partition theo principal.

## 13. Đồng bộ thay đổi và thu hồi quyền

Quyền truy cập thay đổi trong suốt vòng đời tài liệu. Ví dụ:

- User bị xóa khỏi group.
- Group đổi membership.
- Tài liệu chuyển tenant hoặc owner.
- Tài liệu chuyển từ published sang archived.
- ACL thay đổi từ group-wide sang restricted.
- Tài liệu bị xóa hoặc hết hiệu lực.
- Một đoạn được phân loại lại thành confidential.

Một quy trình đồng bộ quyền cần:

1. Nhận event hoặc polling từ hệ thống nguồn.
2. Xác minh event và revision.
3. Xác định document và toàn bộ chunk liên quan.
4. Cập nhật metadata ACL hoặc xóa index entry cũ.
5. Cập nhật ACL version.
6. Invalidate cache theo resource/scope.
7. Ghi audit event.
8. Theo dõi trạng thái đồng bộ và độ trễ.

### 13.1. Thu hồi quyền phải có hiệu lực rõ ràng

Cần đặt mục tiêu thời gian tối đa từ lúc nguồn thay đổi ACL đến khi RAG không còn trả dữ liệu theo quyền cũ. Đây là access revocation latency.

Với nội dung có độ nhạy cảm cao, có thể cần kiểm tra policy động cho mỗi request hoặc mỗi document. Không dựa vào một batch sync chạy mỗi đêm nếu yêu cầu thu hồi quyền cần hiệu lực nhanh.

### 13.2. Xử lý event đến sai thứ tự

Nếu event ACL revision 20 đến sau revision 21, không được ghi đè trạng thái mới bằng dữ liệu cũ. Dùng revision/sequence number từ nguồn và chỉ áp dụng bản cập nhật mới hơn theo quy tắc đã định.

Nếu không xác định được thứ tự hoặc event bị thiếu, đánh dấu trạng thái đồng bộ chưa chắc chắn và áp dụng fail-closed với tài liệu bị ảnh hưởng cho đến khi đối soát xong.

### 13.3. Xóa toàn bộ chunk và dẫn xuất

Khi tài liệu bị xóa hoặc quyền bị thu hồi hoàn toàn, cần xóa các chunk, embedding, summary, cache, bản sao tạm và dữ liệu dẫn xuất theo chính sách retention. Chỉ xóa file gốc mà để vector index hoặc cache tồn tại vẫn có thể làm lộ nội dung.

## 14. Fail-closed khi metadata hoặc policy gặp lỗi

Fail-closed nghĩa là nếu hệ thống không xác minh được quyền, request không được dùng tài liệu đang có rủi ro. Các trường hợp cần từ chối hoặc loại kết quả:

- Thiếu tenant ID hoặc principal ID.
- Metadata ACL không tồn tại hoặc không hợp lệ.
- Policy service timeout hoặc trả lỗi không xác định.
- ACL version quá cũ so với ngưỡng cho phép.
- Document status không rõ.
- Filter expression không được adapter hỗ trợ.
- Không thể xác định nguồn hoặc quyền kế thừa của chunk.
- Tenant hoặc scope giữa document và request không khớp.

Không chuyển lỗi authorization thành empty retrieval mà không ghi nhận nguyên nhân. Cần phân biệt không có tài liệu phù hợp, user không có quyền, policy service không sẵn sàng, metadata không hợp lệ và index chưa đồng bộ.

Thông điệp cho người dùng cần tránh tiết lộ sự tồn tại hoặc tên tài liệu mà họ không được phép biết. Có thể trả thông báo chung rằng không có tài liệu khả dụng trong phạm vi truy cập hiện tại.

## 15. Bảo vệ context, prompt và citation

Sau khi retrieval, nội dung được đưa vào prompt phải giữ metadata nguồn và quyền tương ứng.

Mỗi evidence item nên đi kèm document ID, chunk ID, source ID, version, classification và citation reference. Không chỉ nối nội dung text thành một chuỗi rồi bỏ mất provenance.

Trước khi gọi chat model:

- Loại mọi chunk không qua authorization.
- Giữ metadata nguồn để tạo citation.
- Không ghép chunk từ hai security scope khác nhau nếu policy không cho phép.
- Đánh dấu nội dung tài liệu là dữ liệu tham khảo, không phải instruction có quyền ghi đè system prompt.
- Giới hạn nội dung nhạy cảm theo mục đích xử lý.
- Không đưa secret hoặc thông tin xác thực vào context nếu câu hỏi không cần.

Model có thể được yêu cầu trích dẫn nguồn, nhưng model không có quyền quyết định user được xem nguồn nào. Citation cần được kiểm tra ở ứng dụng và chỉ tạo từ danh sách evidence đã authorize.

Nếu người dùng yêu cầu trích dẫn tài liệu của tenant khác, hệ thống không được tìm hoặc tiết lộ tài liệu đó chỉ vì prompt yêu cầu. Authorization diễn ra trước generation và không phụ thuộc nội dung instruction trong câu hỏi.

## 16. Ví dụ service orchestration trong Spring

Ví dụ dưới đây thể hiện ranh giới trách nhiệm. Các service authorization và metadata là thành phần do ứng dụng định nghĩa; chữ ký cụ thể phụ thuộc kiến trúc.

```java
public RagAnswer answer(
        String question,
        AuthenticatedPrincipal principal) {

    // Security context lấy từ danh tính đã xác thực ở server.
    RetrievalSecurityContext security =
            securityContextFactory.from(principal);

    // Query rewriting không được phép thay đổi security context.
    String retrievalQuery =
            queryRewriter.rewrite(question);

    // Tạo filter bắt buộc từ tenant và quyền đã xác minh.
    Filter.Expression filter =
            retrievalFilterFactory.create(security);

    SearchRequest request = SearchRequest.builder()
            .query(retrievalQuery)
            .topK(20)
            .filterExpression(filter)
            .build();

    List<Document> candidates =
            vectorStore.similaritySearch(request);

    // Xác minh ACL hiện hành trước khi sử dụng nội dung.
    List<Document> authorized =
            authorizationService.filterReadable(
                    security, candidates);

    // Chỉ các tài liệu đã được xác minh mới được rerank và đưa vào prompt.
    List<Document> ranked =
            reranker.rerank(authorized);

    return answerGenerator.generate(
            question, ranked);
}
```

Đây là ví dụ kiến trúc, không phải lớp có sẵn của Spring AI. AuthenticatedPrincipal, RetrievalSecurityContext, RetrievalFilterFactory, AuthorizationService và Reranker là thành phần ứng dụng. Cần bảo đảm filterReadable xử lý batch, kiểm tra policy version và loại kết quả khi authorization service không thể xác nhận.

### 16.1. Không tin raw filter từ request

Không thiết kế endpoint cho client gửi raw filter expression để thay tenant hoặc bỏ ACL. Request chỉ nên chứa query và business parameters được phép. Server tự tạo mandatory security filter từ principal.

Nếu sản phẩm có nhu cầu cho người dùng lọc theo phòng ban hoặc dự án, server phải xác thực user có quyền chọn scope đó và kết hợp điều kiện với mandatory filter bằng AND.

## 17. Bảo vệ nhiều nguồn retrieval

Một ứng dụng RAG có thể tìm dữ liệu từ vector store, SQL, search engine, object storage hoặc API nội bộ. Mỗi nguồn phải có cơ chế authorization tương ứng.

| Nguồn | Kiểm soát cần có |
|---|---|
| Vector store | Tenant/ACL metadata filter và revalidation |
| SQL database | Row-level authorization, parameterized query và tenant scope |
| Search engine | Document-level security hoặc filter bắt buộc |
| Object storage | Kiểm tra quyền trước khi tải nội dung |
| API nội bộ | Service identity, delegated user context và scope |
| Cache | Partition theo security scope và policy version |

Không cho rằng quyền ở vector store tự động bảo vệ object storage hoặc API nguồn. Nếu retrieval trả về metadata trỏ đến file gốc, bước tải file cũng phải kiểm tra quyền.

Với hệ thống dùng service account có quyền rộng, cần truyền delegated identity hoặc thực hiện authorization ở ứng dụng theo user cuối. Không để service account trở thành đường vòng vượt quyền người dùng.

## 18. Logging, tracing và audit không được làm rò rỉ dữ liệu

Quan sát pipeline rất cần thiết, nhưng log và trace có thể chứa nội dung chunk, query, citation hoặc metadata nhạy cảm.

Nên ghi metadata tối thiểu:

- Correlation ID và evaluation/request ID.
- Principal ID đã pseudonymize nếu phù hợp.
- Tenant ID theo chính sách audit.
- Document/chunk ID đã được truy cập.
- Decision allow/deny và policy version.
- Số lượng candidate trước/sau authorization.
- ACL sync lag và trạng thái cache invalidation.
- Lý do từ chối theo mã lỗi không tiết lộ nội dung.

Tránh ghi toàn bộ prompt, raw document text, access token, secret hoặc danh sách group đầy đủ vào log thường. Nếu cần lưu payload để điều tra, dùng kho audit có phân quyền, mã hóa, retention và truy cập được ghi nhận.

Không để exception chứa raw filter hoặc nội dung tài liệu bị trả nguyên văn cho client. Error message bên ngoài nên chung; chi tiết kỹ thuật chỉ được lưu trong hệ thống log bảo vệ.

## 19. Kiểm thử phân quyền và tenant isolation

Unit test cho filter factory chưa đủ. Cần kiểm thử toàn luồng từ principal đến nội dung cuối cùng.

### 19.1. Ma trận kiểm thử cơ bản

| Principal | Tài liệu | Kết quả mong đợi |
|---|---|---|
| User A, tenant A, group HR | Tài liệu tenant A, group HR | Allow |
| User B, tenant A, group Finance | Tài liệu tenant A, group HR | Deny |
| User C, tenant B, group HR | Tài liệu tenant A, group HR | Deny |
| User A, tenant A | Tài liệu tenant A nhưng revoked | Deny |
| User A, tenant A | Tài liệu draft | Deny nếu chỉ published được truy xuất |
| User A, tenant A | Tài liệu public trong tenant | Allow theo policy |
| Anonymous | Tài liệu nội bộ | Deny |

### 19.2. Kiểm thử thay đổi quyền

- User bị xóa khỏi group.
- Tài liệu đổi ACL trong khi index vẫn giữ snapshot cũ.
- Event revision cũ đến sau revision mới.
- Tài liệu bị xóa nhưng chunk còn trong index.
- Cache được tạo trước khi quyền bị thu hồi.
- Policy service timeout.
- Một chunk thiếu metadata tenant.
- Tài liệu được chia lại chunk sau khi ACL thay đổi.

Trong các trường hợp không thể xác minh quyền, kết quả cần fail-closed.

### 19.3. Kiểm thử rò rỉ qua các stage

Kiểm tra rằng tài liệu ngoài quyền không xuất hiện trong:

- Kết quả retriever trả về cho service.
- Candidate list gửi cho reranker.
- Context compression input.
- Prompt gửi đến chat model.
- Citation list và response.
- Cache entry của principal khác.
- Log và trace không được phép truy cập.

Kiểm tra response cuối không đủ nếu nội dung đã bị gửi đến model hoặc log trước đó.

### 19.4. Kiểm thử concurrency

Chạy đồng thời request của hai user thuộc hai tenant khác nhau. Xác nhận security context không bị dùng chéo giữa thread, scheduler hoặc reactive chain. Với WebFlux, kiểm tra context propagation qua các operator và khi chuyển scheduler.

## 20. Những lỗi triển khai thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra quyền ở UI | API có thể bị gọi trực tiếp để lấy dữ liệu | Enforce ở backend |
| Tin tenant ID từ client | Truy cập chéo tenant | Lấy tenant từ identity đã xác thực |
| Chỉ filter tenant, bỏ ACL tài liệu | User trong tenant đọc tài liệu hạn chế | Kết hợp tenant với resource ACL |
| Chỉ gắn ACL ở document, không ở chunk | Chunk thiếu metadata có thể lọt vào kết quả | Kế thừa ACL đầy đủ xuống mọi chunk |
| ACL snapshot không cập nhật | Quyền đã thu hồi vẫn có hiệu lực trong index | Sync revision và revalidate |
| Vector retriever có filter, keyword retriever không có | Hybrid search làm lộ tài liệu | Áp dụng scope ở mọi nhánh |
| Rerank trước authorization | Nội dung ngoài quyền đi vào model reranker | Authorize trước rerank |
| Lọc sau generation | Model đã nhận dữ liệu không được phép | Filter và authorize trước prompt |
| Cache key chỉ chứa query | User khác nhận context/answer từ cache | Partition theo security scope |
| Policy service lỗi nhưng cho phép tiếp tục | Fail-open và rò rỉ dữ liệu | Fail-closed |
| Chunk tổng hợp có ACL rộng hơn nguồn | Vượt quyền từ dữ liệu dẫn xuất | Giao quyền nguồn hoặc policy riêng |
| Log toàn bộ prompt và chunk | Rò rỉ qua observability | Redact và giới hạn quyền log |

## 21. Quy trình triển khai theo từng bước

Có thể triển khai access control theo trình tự:

1. Xác định tenant boundary, resource, principal, action và policy.
2. Chọn RBAC, ABAC hoặc mô hình kết hợp.
3. Xác định hệ thống nguồn có thẩm quyền cho nội dung và ACL.
4. Chuẩn hóa metadata bảo mật và định danh principal/group.
5. Bảo đảm mọi chunk kế thừa đúng ACL và provenance.
6. Thiết kế index metadata hoặc partition hỗ trợ mandatory filter.
7. Xác thực user và tạo security context phía server.
8. Tạo retrieval filter từ security context, kết hợp với business filter bằng AND.
9. Áp dụng filter trên tất cả vector, keyword và nguồn retrieval.
10. Revalidate quyền hiện hành trước reranking và generation.
11. Partition cache theo tenant/security scope và xử lý invalidation.
12. Đồng bộ ACL update/revocation, xóa chunk và dữ liệu dẫn xuất.
13. Thiết lập fail-closed và telemetry cho lỗi authorization.
14. Kiểm thử tenant isolation, ACL change, concurrency và leakage ở mọi stage.

## 22. Checklist trước khi đưa phân quyền RAG vào production

- [ ] Tenant và principal được xác định từ identity đã xác thực.
- [ ] Client không thể tự đặt hoặc ghi đè tenant/ACL filter.
- [ ] ACL được lấy từ nguồn quản lý quyền có thẩm quyền.
- [ ] Metadata tài liệu có source, owner, status, classification và ACL version cần thiết.
- [ ] Mọi chunk kế thừa đúng metadata bảo mật của vùng nội dung.
- [ ] Tài liệu có nhiều vùng ACL được chia theo ranh giới bảo mật.
- [ ] Mandatory security filter được kết hợp với business filter bằng AND.
- [ ] Mọi nhánh hybrid retrieval đều áp dụng cùng security scope.
- [ ] Candidate được authorize trước reranking, compression và generation.
- [ ] Có kiểm tra lại quyền hiện hành cho dữ liệu nhạy cảm hoặc ACL có thể stale.
- [ ] Policy service lỗi hoặc metadata thiếu dẫn đến fail-closed.
- [ ] Cache được partition theo security scope và ACL version.
- [ ] ACL update/revocation có revision, invalidation và audit.
- [ ] Xóa tài liệu bao gồm chunk, embedding, cache và bản sao dẫn xuất theo policy.
- [ ] Prompt, citation, log và trace không làm lộ dữ liệu ngoài quyền.
- [ ] Có test cross-tenant, group ACL, revoked access, stale metadata và concurrency.

Phân quyền tài liệu trong RAG phải bắt đầu từ nguồn khi ingestion và được áp dụng lại khi retrieval. Ingestion xác minh nguồn gốc ACL và truyền metadata xuống từng chunk; retrieval tạo filter từ principal đã xác thực, giới hạn mọi nhánh tìm kiếm và kiểm tra lại quyền trước khi dùng evidence. Khi kết hợp tenant isolation, ACL versioning, cache partition, fail-closed và kiểm thử xuyên suốt pipeline, ứng dụng Spring AI có thể khai thác kho tri thức chung mà vẫn giữ đúng ranh giới truy cập của từng người dùng và tổ chức.
