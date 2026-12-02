# Tài liệu hóa quyền truy cập, vòng đời dữ liệu và quy trình xử lý sự cố

Một ứng dụng Retrieval-Augmented Generation (RAG) không chỉ vận hành một chat model và một vector store. Nó tiếp nhận tài liệu từ nhiều nguồn, biến đổi nội dung thành chunk và embedding, lưu metadata, truy xuất theo câu hỏi, đưa bằng chứng vào prompt, rồi trả lời cho một người dùng có phạm vi quyền cụ thể. Nếu quyền truy cập chỉ được kiểm tra ở giao diện hoặc chỉ áp dụng lúc nạp tài liệu, hệ thống có thể đưa dữ liệu sai tenant vào context. Nếu tài liệu bị thu hồi nhưng vector, cache hoặc bản sao vẫn còn, nội dung đó có thể tiếp tục xuất hiện trong câu trả lời. Khi xảy ra rò rỉ hoặc dữ liệu bị hỏng, nhóm vận hành cần một quy trình có thể thực hiện ngay.

Trong **SPRING_AI_RAG**, tài liệu vận hành cần mô tả rõ ai được đọc, nạp, sửa, xóa và quản trị tài liệu; dữ liệu đi qua những hệ thống nào; trạng thái nào cho phép truy xuất; cách thu hồi quyền và xóa dữ liệu; cách ghi audit; và ai phải làm gì khi có sự cố. Spring AI cung cấp các abstraction như **Document**, **VectorStore**, **SearchRequest**, **ChatClient** và các thành phần retrieval. Ứng dụng vẫn phải thiết kế authorization policy, data lifecycle, retention, audit trail, incident response và quy trình khôi phục phù hợp với dữ liệu cùng trách nhiệm của tổ chức.

## 1. Phạm vi tài liệu vận hành RAG

Tài liệu vận hành cần bao phủ toàn bộ vòng đời dữ liệu và request:

1. Nguồn dữ liệu và chủ sở hữu nội dung.
2. Phân loại dữ liệu và mục đích được phép sử dụng.
3. Danh tính người dùng, service account và quyền quản trị.
4. Ingestion, parsing, chunking, embedding và indexing.
5. Authorization trước retrieval và trước khi hiển thị citation.
6. Lưu trữ prompt, history, cache, trace và evaluation artifacts.
7. Retention, archive, revoke, delete và legal hold.
8. Audit, giám sát, cảnh báo và xử lý sự cố.
9. Backup, restore, kiểm tra tính toàn vẹn và diễn tập.

Tài liệu phải xác định owner, người thực hiện, người phê duyệt, hệ thống liên quan, điều kiện bắt đầu, kết quả mong đợi và bằng chứng cần lưu cho mỗi quy trình. Một danh sách nguyên tắc chung không đủ để trực ca thực hiện khi có sự cố.

## 2. Phân loại dữ liệu trước khi cấp quyền

Không phải tài liệu nào trong corpus cũng có cùng mức độ nhạy cảm. Nên định nghĩa các lớp dữ liệu và quy tắc xử lý tương ứng. Ví dụ:

| Lớp dữ liệu | Ví dụ | Quy tắc truy cập và vận hành |
|---|---|---|
| Public | Tài liệu đã công bố công khai | Có thể truy cập rộng theo điều kiện sử dụng |
| Internal | Hướng dẫn nội bộ không nhạy cảm | Chỉ người dùng nội bộ đã xác thực |
| Confidential | Hợp đồng, chính sách chưa công bố, dữ liệu khách hàng | Cần nhóm/tenant/thuộc tính quyền phù hợp |
| Restricted | Hồ sơ cá nhân nhạy cảm, bí mật kinh doanh, dữ liệu có giới hạn đặc biệt | Quyền tối thiểu, phê duyệt bổ sung, audit chi tiết và retention nghiêm ngặt |

Tên lớp và cách phân loại cần khớp chính sách dữ liệu của tổ chức. Không dùng nhãn “internal” thay cho việc xác định quyền cụ thể. Hai tài liệu cùng lớp Confidential vẫn có thể thuộc hai tenant hoặc hai nhóm người dùng không được phép xem chéo.

Mỗi tài liệu nên có metadata tối thiểu:

- **document_id** ổn định.
- **source_id** hoặc hệ thống nguồn.
- **tenant_id** hoặc phạm vi tổ chức nếu có.
- **classification**.
- **owner** hoặc nhóm chịu trách nhiệm nội dung.
- **allowed_groups**/**access_policy_ref** theo thiết kế.
- **status** và **effective_from**/**effective_to**.
- **document_version** và **content_hash**.
- **ingestion_run_id** cùng thời điểm ingest.

Metadata chỉ là dữ liệu đầu vào cho policy. Việc có allowed_groups trong document không tự bảo đảm truy xuất an toàn nếu query filter bị bỏ qua hoặc metadata bị ghi sai.

## 3. Xác định chủ thể, vai trò và trách nhiệm

Nên tách quyền của người dùng cuối khỏi quyền của các service vận hành pipeline.

| Chủ thể | Trách nhiệm | Quyền tối thiểu |
|---|---|---|
| End user | Đặt câu hỏi và xem câu trả lời/evidence được phép | Truy vấn trong phạm vi đã cấp |
| Content owner | Xác nhận nguồn, hiệu lực và quyền của tài liệu | Đề nghị publish, sửa, revoke |
| Ingestion service | Đọc nguồn, tạo document/chunk và cập nhật index | Đọc nguồn được chỉ định, ghi collection tương ứng |
| RAG runtime service | Truy xuất và tạo câu trả lời | Search theo policy; không tự quản trị nguồn |
| Reviewer/auditor | Điều tra, đánh giá và kiểm tra bằng chứng | Read-only theo phạm vi được phê duyệt |
| Platform operator | Vận hành hạ tầng, backup, restore và sự cố | Quyền quản trị kỹ thuật có kiểm soát |
| Security/privacy owner | Phê duyệt policy, điều tra sự cố dữ liệu | Quyền audit và điều phối theo trách nhiệm |

Không dùng một service account toàn quyền cho ingestion, retrieval, delete và backup nếu có thể tách thành các identity riêng. Quyền xóa index hoặc thay đổi ACL nên giới hạn cho service/role được phê duyệt và phải có audit.

## 4. Thiết kế authorization theo RBAC và ABAC

RBAC (Role-Based Access Control) gán quyền theo vai trò như nhân viên, quản lý, reviewer hoặc administrator. ABAC (Attribute-Based Access Control) quyết định dựa trên thuộc tính của principal, tài liệu và môi trường, ví dụ tenant, department, classification, project, thời gian hiệu lực hoặc trạng thái tài liệu.

Trong RAG, một quyết định truy cập thường cần kết hợp:

\[
Allow = PrincipalPermission
\land TenantMatch
\land DocumentPolicy
\land LifecycleEligible
\land PurposeAllowed
\]

Đây là mô hình logic minh họa. Policy thực tế có thể phức tạp hơn và cần xử lý deny override, delegation, emergency access hoặc quan hệ theo dự án.

Ví dụ: người dùng thuộc tenant A có role SUPPORT_AGENT, được phép đọc tài liệu hướng dẫn hỗ trợ của tenant A ở trạng thái PUBLISHED. Người đó không được đọc hợp đồng Restricted của tenant A chỉ vì cùng tenant; cần kiểm tra thêm classification và nhóm quyền.

Không để LLM quyết định người dùng có quyền đọc tài liệu. Model có thể hỗ trợ phân loại hoặc đề xuất, nhưng authorization phải được thực thi bởi code/policy service đáng tin cậy.

## 5. Kiểm tra quyền ở nhiều ranh giới

Một kiểm tra ở đầu request không đủ nếu dữ liệu có thể thay đổi hoặc có nhiều đường truy cập. Cần kiểm soát ở các ranh giới chính:

1. **API boundary:** xác thực token/session và xác định principal.
2. **Conversation boundary:** xác minh người dùng được phép đọc history/session.
3. **Retrieval boundary:** tạo metadata filter từ security context và áp dụng policy cho từng nguồn.
4. **Post-retrieval boundary:** kiểm tra lại document status, tenant, classification và ACL trước khi tạo context.
5. **Citation boundary:** xác minh người dùng còn quyền mở nguồn tại thời điểm trả citation.
6. **Cache boundary:** phân vùng cache theo tenant, policy và phạm vi quyền.
7. **Operations boundary:** kiểm soát ai được xem trace, prompt, document snapshot và backup.

Kiểm tra lại sau retrieval có ích để phòng lỗi filter hoặc dữ liệu cũ, nhưng không thay thế filter phía backend. Nếu backend trả về tài liệu ngoài quyền, không được đưa tài liệu đó vào prompt dù bước sau có ý định loại bỏ; nội dung đã có thể bị ghi log, cache hoặc xử lý ở tầng khác.

## 6. Tạo metadata filter từ security context

Với Spring AI, **VectorStore** và **SearchRequest** cho phép truyền điều kiện tìm kiếm/metadata filter theo khả năng của adapter. Filter phải được tạo từ principal đã xác thực ở server.

Ví dụ minh họa:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression(
        "tenant_id == 'tenant-a' && status == 'PUBLISHED'"
    )
    .build();

List<Document> candidates =
    vectorStore.similaritySearch(request);
~~~

Ví dụ dùng chuỗi filter minh họa và cần thay bằng cách dựng filter an toàn của backend. Không nối trực tiếp tenant hoặc group do client gửi vào expression; phải lấy chúng từ principal/policy đã xác thực và escape/parameterize theo cú pháp adapter. Không phải mọi vector store hỗ trợ cùng toán tử hoặc cùng kiểu metadata.

Nếu truy vấn nhiều nguồn, mỗi retriever phải nhận cùng security scope hoặc policy tương đương. Một nguồn SQL an toàn không làm cho nguồn vector tự động an toàn.

## 7. Quy trình cấp, thay đổi và thu hồi quyền

Quyền truy cập thay đổi khi nhân viên chuyển nhóm, khách hàng đổi tenant, dự án kết thúc hoặc tài liệu chuyển classification.

Một quy trình chuẩn:

1. Yêu cầu cấp/thay đổi/thu hồi quyền có người yêu cầu và lý do.
2. Chủ sở hữu dữ liệu hoặc người phê duyệt xác nhận phạm vi.
3. IAM/identity service cập nhật group, role hoặc attribute.
4. Policy service cập nhật quyết định truy cập.
5. Cache quyền và retrieval cache được invalidation theo chính sách.
6. Các session đang mở được xử lý theo yêu cầu: kiểm tra lại quyền ở mỗi request hoặc revoke session.
7. Audit ghi actor, subject, quyền cũ/mới, thời điểm và approval reference.
8. Kiểm tra truy cập sau thay đổi bằng test account hoặc policy simulation.

Thu hồi quyền cần có hiệu lực trong khoảng thời gian xác định. Không chờ đến lần rebuild vector index tiếp theo mới chặn người dùng. ACL nên được áp dụng ở runtime dựa trên trạng thái quyền mới nhất; metadata index có thể cần đồng bộ để tăng hiệu năng nhưng không nên là nguồn duy nhất quyết định quyền.

## 8. Vòng đời dữ liệu từ nguồn đến câu trả lời

Một tài liệu có thể đi qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> INGESTING
    INGESTING --> VALIDATING
    VALIDATING --> PUBLISHED
    VALIDATING --> QUARANTINED
    PUBLISHED --> SUPERSEDED
    PUBLISHED --> REVOKED
    PUBLISHED --> EXPIRED
    QUARANTINED --> INGESTING
    QUARANTINED --> DELETED
    SUPERSEDED --> ARCHIVED
    REVOKED --> DELETED
    EXPIRED --> ARCHIVED
    ARCHIVED --> DELETED
    DELETED --> [*]
~~~

Tên trạng thái là ví dụ cho state machine của ứng dụng. Mỗi chuyển trạng thái cần điều kiện, actor được phép, thời điểm, lý do và audit event. Không nên cho phép bất kỳ người dùng nào tự đổi status metadata trong vector store.

| Trạng thái | Ý nghĩa | Có được retrieval không? |
|---|---|---|
| DISCOVERED | Đã phát hiện nguồn, chưa ingest | Không |
| INGESTING | Đang đọc/chuyển đổi/embedding | Không |
| VALIDATING | Đang kiểm tra metadata, ACL, nội dung và index | Không |
| PUBLISHED | Đã kiểm tra và được phép sử dụng | Có, nếu principal đủ quyền |
| QUARANTINED | Có lỗi hoặc nghi vấn cần điều tra | Không |
| SUPERSEDED | Có phiên bản mới thay thế | Không, trừ nhu cầu lịch sử được phê duyệt |
| REVOKED | Bị thu hồi do quyền, nội dung hoặc sự cố | Không |
| EXPIRED | Hết thời hạn hiệu lực | Không |
| ARCHIVED | Lưu theo retention, không phục vụ truy xuất thông thường | Không |
| DELETED | Đã xóa theo quy trình và xác minh | Không |

## 9. Ingestion và publish an toàn

Một document chỉ nên được publish sau khi vượt qua các bước kiểm tra:

- Nguồn và content owner được xác định.
- Quyền đọc nguồn của ingestion service hợp lệ.
- Classification và ACL metadata được gán từ nguồn tin cậy.
- Parser không báo lỗi nghiêm trọng hoặc nội dung bị cắt ngoài dự kiến.
- Document version, source ID và content hash được tạo.
- Chunking giữ cấu trúc cần thiết và metadata được kế thừa đúng.
- Embedding model/index dimension tương thích.
- Index write hoàn tất và số lượng document/chunk được kiểm tra.
- Retrieval smoke test xác minh filter và source provenance.
- Trạng thái được chuyển sang PUBLISHED sau khi validation thành công.

Nếu validation thất bại, chuyển document sang QUARANTINED, ghi lỗi và không cho retrieval sử dụng. Không publish một phần index chỉ vì một số chunk đã được ghi thành công.

Với update, nên ingest phiên bản mới vào generation hoặc namespace riêng, kiểm tra rồi promote. Khi promote thành công, đánh dấu phiên bản cũ SUPERSEDED; nếu có lỗi, giữ bản đang phục vụ và rollback.

## 10. Retention, archive và legal hold

Retention xác định dữ liệu được giữ trong bao lâu và khi nào phải xóa. Chính sách phải áp dụng cho cả tài liệu gốc và dữ liệu phát sinh:

- File nguồn và bản sao tải về.
- Text đã parse, OCR output và metadata.
- Chunks và embeddings trong vector store.
- Search result cache và query embedding cache.
- Conversation history, summaries và memory.
- Prompt/completion logs, traces và evaluation records.
- Backup, snapshot và bản sao phục hồi.

Retention period phụ thuộc loại dữ liệu, mục đích xử lý, hợp đồng và quy định áp dụng. Tài liệu này không đặt một thời hạn chung cho mọi corpus. Data owner và privacy/legal owner phải xác định lịch lưu cùng căn cứ phù hợp.

Legal hold là trạng thái tạm dừng xóa theo yêu cầu pháp lý/điều tra đã được phê duyệt. Khi có legal hold, hệ thống cần ghi phạm vi, người phê duyệt, ngày bắt đầu, điều kiện kết thúc và nơi lưu. Không tự xóa dữ liệu đang thuộc phạm vi hold; đồng thời vẫn cần giới hạn quyền truy cập và mục đích sử dụng.

## 11. Thu hồi tài liệu và xóa dữ liệu xuyên suốt pipeline

Xóa file nguồn không đồng nghĩa dữ liệu đã biến mất khỏi RAG. Nội dung có thể còn trong vector store, cache, history, trace, index replica hoặc backup.

Một quy trình revoke/delete:

1. Nhận yêu cầu từ content owner, privacy/security hoặc hệ thống nguồn.
2. Xác minh document ID, tenant, version và phạm vi xóa.
3. Kiểm tra legal hold và yêu cầu retention.
4. Đánh dấu document là REVOKED hoặc DELETION_PENDING để chặn retrieval ngay.
5. Invalidate retrieval cache, context cache và answer cache liên quan.
6. Xóa document/chunk/embedding khỏi active index và các replica theo khả năng backend.
7. Xóa hoặc xử lý bản text parse, OCR và file staging theo retention policy.
8. Xử lý summaries, conversation artifacts hoặc evaluation samples có chứa nội dung bị xóa theo policy.
9. Ghi tombstone/deletion event để ngăn ingestion job cũ đưa dữ liệu trở lại.
10. Xác minh bằng truy vấn theo ID/hash và kiểm tra các nguồn lưu trữ liên quan.
11. Ghi kết quả, phần chưa thể xóa ngay và lịch xử lý backup expiry.

Với backup bất biến, có thể không xóa riêng từng bản ghi ngay lập tức. Khi đó cần cô lập backup, hạn chế restore, áp dụng deletion ledger sau khi phục hồi và để dữ liệu hết hạn theo lịch backup đã phê duyệt. Không tuyên bố xóa hoàn toàn nếu bản sao còn tồn tại.

## 12. Audit trail cho truy cập và thay đổi dữ liệu

Audit trail giúp trả lời ai đã làm gì, trên đối tượng nào, khi nào và theo lý do nào. Các sự kiện quan trọng:

- Đọc hoặc export tài liệu nhạy cảm.
- Thay đổi ACL, classification hoặc owner.
- Ingest, publish, update, supersede, revoke và delete.
- Thay đổi index alias, collection hoặc generation.
- Truy cập trace, prompt, conversation memory và backup.
- Thay đổi model/prompt/pipeline có ảnh hưởng tới xử lý dữ liệu.
- Thực hiện emergency access hoặc break-glass.
- Xử lý incident và phê duyệt khôi phục.

Một audit event nên có:

| Field | Mục đích |
|---|---|
| event_id | ID duy nhất |
| timestamp | Thời điểm UTC |
| actor_id/actor_type | Người hoặc service thực hiện |
| action | Hành động |
| object_type/object_id | Đối tượng chịu tác động |
| tenant/scope | Phạm vi phù hợp, có thể giả danh |
| result | Success/denied/failure |
| reason/ticket | Lý do hoặc mã yêu cầu |
| trace/request_id | Liên kết request nếu có |
| before/after reference | Tham chiếu thay đổi, tránh lưu nội dung nhạy cảm không cần thiết |

Audit log cần chống sửa đổi trái phép, có quyền đọc riêng và retention rõ ràng. Không ghi credential, full prompt hoặc toàn bộ document body vào audit chỉ để có thêm chi tiết. Với hành động bị từ chối, vẫn ghi event đủ để phát hiện probing hoặc truy cập bất thường.

## 13. Phân biệt audit log, application log, trace và metric

Các loại telemetry có mục đích khác nhau:

| Loại | Dùng để | Nội dung phù hợp |
|---|---|---|
| Audit log | Chứng minh hành động và thay đổi | Actor, action, object, result, approval |
| Application log | Điều tra lỗi runtime | Error code, stage, exception đã lọc dữ liệu |
| Trace | Theo dõi một request qua nhiều service | Span, duration, stage, request/manifest references |
| Metric | Theo dõi xu hướng và SLO | Count, duration, error rate, queue size |

Không dùng metric tag có cardinality cao như raw query, user ID, document ID hoặc conversation ID. Không dùng application log thay audit log vì log có thể bị rotate, sampling hoặc thiếu bảo đảm toàn vẹn.

Trace có thể chứa ID giúp liên kết tới audit event nhưng không nên chứa tài liệu nhạy cảm theo mặc định. Khi điều tra, người vận hành mở evidence thông qua service kiểm tra ACL, không truy cập thẳng object store bằng quyền rộng.

## 14. Mô hình xử lý sự cố

Incident response cần có người chỉ huy, người điều tra kỹ thuật, người phụ trách dữ liệu và người liên lạc với stakeholder. Tổ chức có thể dùng các mức severity khác nhau; ví dụ:

| Mức | Ví dụ | Phản ứng |
|---|---|---|
| SEV-1 Critical | Rò rỉ dữ liệu chéo tenant, lộ Restricted data, credential bị chiếm quyền có phạm vi rộng | Kích hoạt incident command, containment ngay, thông báo theo policy |
| SEV-2 High | ACL/filter sai trên một nhóm tài liệu, index bị poisoning, deletion không được áp dụng | Dừng nhánh ảnh hưởng, khoanh vùng, điều tra ưu tiên |
| SEV-3 Medium | Retrieval sai nguồn, index thiếu dữ liệu, latency/error tăng nhưng chưa có dấu hiệu lộ dữ liệu | Giảm tác động, khôi phục service và theo dõi |
| SEV-4 Low | Lỗi tài liệu đơn lẻ hoặc cảnh báo chưa gây ảnh hưởng người dùng | Xử lý theo ticket/runbook thông thường |

Severity phải dựa trên phạm vi, độ nhạy cảm, khả năng khai thác và tác động. Một sự cố nhỏ về số lượng vẫn có thể là SEV-1 nếu liên quan dữ liệu đặc biệt nhạy cảm.

## 15. Quy trình phản ứng sự cố chung

Một quy trình chuẩn có thể gồm sáu giai đoạn:

1. **Detect:** nhận alert, báo cáo người dùng, audit anomaly hoặc kiểm tra phát hiện lỗi.
2. **Triage:** xác định loại sự cố, thời điểm bắt đầu, phạm vi, tenant, tài liệu và severity.
3. **Contain:** chặn truy cập, revoke credential, tắt route/index/feature hoặc cô lập nguồn bị ảnh hưởng.
4. **Eradicate:** loại bỏ nguyên nhân, tài liệu độc hại, cấu hình sai hoặc quyền thừa.
5. **Recover:** khôi phục từ index/corpus đã xác minh, kiểm tra quyền và chất lượng trước khi mở lại.
6. **Learn:** lưu timeline, root cause, tác động, hành động khắc phục và thay đổi runbook.

Không xóa log hoặc artifact điều tra trong lúc containment nếu chưa có quyết định của incident commander và data/privacy owner. Bảo toàn evidence theo chính sách, đồng thời giới hạn người được truy cập.

## 16. Runbook: nghi ngờ truy cập trái phép hoặc rò rỉ dữ liệu

Tình huống: người dùng nhận được nội dung thuộc tenant khác hoặc tài liệu Restricted.

**Phát hiện**

- Người dùng báo câu trả lời/citation bất thường.
- Audit cho thấy principal truy vấn nguồn ngoài scope.
- Trace cho thấy retrieval result có tenant/classification không khớp.
- DLP hoặc monitoring phát hiện nội dung nhạy cảm trong response.

**Xử lý**

1. Kích hoạt severity theo độ nhạy cảm và phạm vi.
2. Tạm dừng route hoặc retriever/collection có khả năng trả dữ liệu ngoài quyền.
3. Thu hồi hoặc rotate credential nếu có dấu hiệu service account bị lộ.
4. Chặn response/citation liên quan và invalidation cache.
5. Xác định request, principal, tenant, evidence IDs, index generation và thời gian bị ảnh hưởng.
6. Kiểm tra metadata filter, ACL sync, cache key, fallback path và secondary sources.
7. Xác minh phạm vi dữ liệu đã được hiển thị hoặc gửi ra ngoài.
8. Thực hiện thông báo và xử lý theo incident/privacy policy của tổ chức.
9. Chỉ mở lại sau khi test tenant isolation và authorization pass.

Không chỉ sửa filter rồi đóng incident. Cần xác định liệu nội dung đã đi vào prompt, trace, cache, answer history hoặc export nào khác hay chưa.

## 17. Runbook: tài liệu độc hại hoặc prompt injection trong nguồn

Tình huống: một tài liệu chứa chỉ dẫn yêu cầu model bỏ qua system prompt, tiết lộ dữ liệu hoặc gọi tool trái phép.

**Xử lý**

1. Đánh dấu document/source liên quan là QUARANTINED hoặc REVOKED.
2. Chặn truy xuất document/chunk ngay tại policy và active index.
3. Xác định nguồn gốc, uploader, thời điểm ingest và các bản sao.
4. Tìm các request đã sử dụng evidence đó qua trace/evidence references.
5. Kiểm tra output, tool calls và hành động downstream có bị ảnh hưởng không.
6. Xóa cache hoặc context artifacts liên quan theo policy.
7. Phân tích parser/chunker có làm mất dấu phân cách hoặc metadata tin cậy không.
8. Bổ sung kiểm thử adversarial và kiểm tra source approval trước publish.

Nội dung retrieved phải được xem là dữ liệu không đáng tin cậy. Guardrail hoặc classifier hỗ trợ phát hiện nhưng không thay thế quyền tool, authorization và giới hạn hành động ở server.

## 18. Runbook: index sai, thiếu hoặc bị hỏng

Tình huống: sau ingest/reindex, kết quả retrieval giảm mạnh, tài liệu cũ xuất hiện hoặc document mới không tìm được.

**Xử lý**

1. Xác định thời điểm bắt đầu và index generation đang active.
2. So sánh corpus snapshot, ingestion run, chunker, embedding model và metadata schema.
3. Kiểm tra document/chunk counts, dimension, null metadata và lỗi upsert/delete.
4. Chạy smoke query trên tập evidence đã biết.
5. Kiểm tra ACL filter và trạng thái document.
6. Nếu candidate generation không đạt, chuyển route/alias về generation trước đã được xác minh.
7. Giữ candidate lỗi ở trạng thái cô lập để điều tra.
8. Sửa ingestion pipeline, chạy lại trên snapshot kiểm soát và đánh giá trước khi promote.

Không ghi đè index đang phục vụ bằng một lần rebuild chưa qua validation. Nếu backend không có immutable generation, cần snapshot/backup và kế hoạch phục hồi đã thử nghiệm.

## 19. Runbook: yêu cầu revoke hoặc xóa không được áp dụng

Tình huống: tài liệu đã bị thu hồi ở nguồn nhưng vẫn xuất hiện trong câu trả lời.

**Xử lý**

1. Xác nhận document ID, version, tenant và thời điểm yêu cầu.
2. Kiểm tra trạng thái nguồn và deletion/revocation event.
3. Đặt deny/tombstone ở runtime để chặn retrieval ngay.
4. Kiểm tra active index, replica, cache, summary và các pipeline ingest đang chạy.
5. Hủy job cũ có thể ghi lại dữ liệu đã thu hồi.
6. Xóa các bản sao trong phạm vi policy và lập danh sách phần còn trong backup.
7. Truy vấn lại theo ID/hash để xác minh không còn trong đường truy xuất.
8. Kiểm tra các request sau thời điểm revoke và xác định có exposure hay không.
9. Ghi audit kết quả, phần chưa thể xóa ngay và thời điểm hoàn tất.

Tombstone cần được lưu đủ lâu để ngăn job đồng bộ cũ đưa tài liệu trở lại. Nếu nguồn vẫn gửi lại tài liệu đã bị xóa, connector phải xử lý deletion ledger trước khi ingest.

## 20. Runbook: credential hoặc service account bị lộ

Tình huống: API key của model provider, credential vector store hoặc token đọc nguồn bị phát hiện trong log, repository hay hệ thống bên ngoài.

**Xử lý**

1. Xác định credential, owner, quyền và hệ thống có thể bị ảnh hưởng.
2. Revoke/rotate theo quy trình khẩn cấp.
3. Kiểm tra audit provider, vector store và source system trong khoảng thời gian nghi vấn.
4. Giới hạn quyền service account mới theo least privilege.
5. Xóa secret khỏi nơi lưu sai và kiểm tra log/artifact có chứa bản sao.
6. Kiểm tra truy cập bất thường, export dữ liệu và thay đổi index/ACL.
7. Cập nhật secret manager và xác minh ứng dụng đã dùng credential mới.
8. Theo dõi lỗi xác thực và truy cập bất thường sau rotation.

Không ghi giá trị secret vào incident ticket hoặc audit. Chỉ ghi secret reference, fingerprint phù hợp và thời điểm rotate.

## 21. Khôi phục sau sự cố và kiểm tra trước khi mở lại

Khôi phục không chỉ là đưa service lên trạng thái healthy. Trước khi mở lại pipeline, cần xác minh:

- Nguồn dữ liệu và corpus snapshot là bản được phê duyệt.
- Index generation có document count, dimension và metadata đúng.
- ACL và tenant isolation đã được kiểm tra.
- Tài liệu revoked/expired không xuất hiện trong retrieval.
- Prompt, model và pipeline version đúng với release đã chọn.
- Cache đã được invalidation hoặc namespace đúng version.
- Citation map trỏ tới nguồn có quyền truy cập.
- Integration tests, security tests và smoke evaluation đạt ngưỡng.
- Alert, audit và trace hoạt động.
- Incident commander hoặc owner được chỉ định phê duyệt mở lại.

Nếu chưa thể khôi phục đủ bằng chứng hoặc quyền, có thể mở lại một phần chức năng với nguồn đã xác minh và giới hạn rõ phạm vi. Không bật lại toàn bộ retrieval chỉ vì health check của vector database đã xanh.

## 22. Backup, restore và kiểm tra khả năng phục hồi

Backup cần bao gồm các thành phần cần thiết để khôi phục một trạng thái RAG nhất quán:

- Tài liệu nguồn hoặc reference tới kho nguồn được quản lý.
- Corpus snapshot và document version.
- Metadata schema, ACL mapping và deletion ledger.
- Ingestion configuration, parser/chunker version.
- Embedding model identifier và index generation metadata.
- Prompt/pipeline manifests và release artifacts.
- Các secret reference, không lưu secret thô trong backup.

Vector index có thể được rebuild từ corpus và pipeline artifacts, nhưng thời gian rebuild, chi phí và độ chính xác phụ thuộc hệ thống. Cần xác định RPO/RTO cho source, metadata, index, manifest và audit log; không mặc định mọi thành phần có cùng mục tiêu phục hồi.

Diễn tập restore phải kiểm tra cả quyền và deletion state. Nếu restore một backup cũ, cần áp dụng các quyền đã thay đổi và deletion events phát sinh sau thời điểm backup trước khi cho phép truy vấn. Nếu bỏ qua bước này, dữ liệu đã thu hồi có thể xuất hiện trở lại.

## 23. Quản lý thay đổi và phát hành

Thay đổi có thể ảnh hưởng tới quyền hoặc vòng đời dữ liệu cần quy trình change management:

- Thay metadata schema hoặc filter expression.
- Thay IAM role/group mapping hoặc authorization policy.
- Thay nguồn ingestion hoặc service account.
- Thay retention/deletion workflow.
- Thay collection/index generation hoặc alias.
- Thay prompt, model, retriever, reranker hoặc cache key.
- Thay logging, trace exporter hoặc quyền vận hành.

Mỗi change request nên có mục tiêu, phạm vi, owner, risk assessment, test evidence, kế hoạch rollout, rollback và thời điểm hiệu lực. Thay đổi ACL hoặc deletion policy cần được review bởi data/security owner phù hợp.

Với thay đổi lớn, dùng staged rollout hoặc blue-green. Ghi manifest version trước và sau để điều tra nếu chất lượng hoặc quyền truy cập thay đổi.

## 24. Runbook trực ca và ma trận liên hệ

Runbook cần cung cấp thông tin hành động, không chứa bí mật:

| Tình huống | Người nhận đầu tiên | Nhóm phối hợp |
|---|---|---|
| Rò rỉ dữ liệu/ACL sai | Security incident lead | Data owner, platform, privacy/legal |
| Ingestion lỗi hoặc dữ liệu sai | Data/ingestion owner | Source system owner, platform |
| Index/VectorStore không khả dụng | Platform on-call | RAG service owner, database owner |
| Model provider lỗi hoặc latency cao | AI platform on-call | Application owner, provider contact |
| Yêu cầu xóa/thu hồi | Data owner/privacy owner | Ingestion, vector store, cache owners |
| Prompt injection hoặc nội dung độc hại | Security lead | Content owner, RAG owner |

Danh bạ, escalation path, SLA và contact provider cần được lưu trong hệ thống vận hành nội bộ có quyền truy cập phù hợp và được kiểm tra định kỳ. Không ghi số điện thoại cá nhân hoặc thông tin bí mật vào tài liệu được phát hành rộng.

## 25. Checklist vận hành định kỳ

**Hàng ngày hoặc theo ca**

- Kiểm tra error rate, latency, queue backlog và provider availability.
- Kiểm tra ingestion jobs lỗi, quarantine queue và deletion backlog.
- Xem cảnh báo truy cập bất thường và audit failure.
- Kiểm tra index/collection health và cache invalidation errors.

**Hàng tuần**

- Đối chiếu source inventory với corpus/index.
- Kiểm tra mẫu ACL và tenant isolation.
- Kiểm tra tài liệu hết hạn, revoked và superseded.
- Rà soát service account và quyền quản trị phát sinh.
- Xem xu hướng retrieval quality, citation error và user feedback.

**Hàng tháng hoặc theo lịch policy**

- Review access matrix, owner và reviewer permissions.
- Kiểm tra retention, legal hold và deletion completion.
- Thử restore hoặc kiểm tra backup theo lịch.
- Diễn tập một kịch bản incident.
- Review runbook, contact và version manifest.

Tần suất cần điều chỉnh theo volume, risk và yêu cầu nội bộ. Checklist phải có người chịu trách nhiệm và bằng chứng hoàn thành; đánh dấu checkbox mà không thực hiện kiểm tra không tạo ra assurance.

## 26. Những lỗi vận hành thường gặp

- **Chỉ lọc ở giao diện:** API hoặc một nhánh retrieval khác vẫn có thể truy cập tài liệu.
- **Tin metadata do client cung cấp:** người dùng có thể tự chọn tenant hoặc classification.
- **Chỉ kiểm tra ACL lúc ingest:** quyền có thể thay đổi sau đó.
- **Chỉ xóa file nguồn:** vector, cache, summary và backup vẫn còn.
- **Không có tombstone:** ingestion job cũ đưa tài liệu đã xóa trở lại.
- **Không phân biệt REVOKED và DELETED:** tài liệu cần điều tra bị xóa mất evidence hoặc dữ liệu đã xóa vẫn được truy xuất.
- **Dùng chung service account toàn quyền:** tăng phạm vi thiệt hại khi credential bị lộ.
- **Không audit hành động bị từ chối:** bỏ lỡ dấu hiệu probing.
- **Chỉ dựa vào model guardrail:** model vẫn có thể bị prompt injection hoặc hiểu sai quyền.
- **Restore backup không áp dụng deletion ledger:** dữ liệu đã thu hồi xuất hiện trở lại.
- **Không ghi index generation:** khó xác định request đã tìm trên corpus nào.
- **Mở lại service chỉ theo health check:** backend khỏe nhưng ACL hoặc evidence vẫn sai.

## 27. Quy trình áp dụng trong Spring AI RAG

Để tài liệu vận hành có thể sử dụng trong production, hãy thực hiện theo trình tự:

1. Phân loại dữ liệu và xác định owner cho từng nguồn/corpus.
2. Xây access matrix cho user, reviewer, ingestion service, RAG runtime và operator.
3. Triển khai RBAC/ABAC tại API và tạo security scope từ principal đã xác thực.
4. Áp dụng metadata filter cho từng retriever, sau đó kiểm tra lại trạng thái và quyền trước context assembly.
5. Kiểm tra ACL khi mở citation và phân vùng cache theo tenant/policy/version.
6. Định nghĩa state machine của document cùng điều kiện publish, quarantine, supersede, revoke, expire và delete.
7. Xây deletion workflow có tombstone, cache invalidation, replica/backup handling và xác minh.
8. Ghi audit event cho truy cập, thay đổi quyền, ingestion, publish, revoke, delete và emergency action.
9. Tạo runbook cho data leakage, prompt injection, index corruption, deletion failure và credential compromise.
10. Xác định severity, incident roles, escalation, containment, recovery và communication policy.
11. Thiết kế backup/restore có áp dụng lại ACL và deletion ledger.
12. Kiểm thử authorization, tenant isolation, lifecycle transition, deletion propagation và incident playbook.
13. Diễn tập định kỳ, lưu evidence và cập nhật runbook theo bài học thực tế.

Spring AI cung cấp các thành phần để đọc, truy xuất và đưa document vào luồng chat, nhưng quyền truy cập và vòng đời dữ liệu thuộc trách nhiệm vận hành của ứng dụng. Khi policy được thực thi ở mọi ranh giới, trạng thái tài liệu có thể kiểm tra, thay đổi được audit và sự cố có runbook rõ ràng, RAG mới có thể phục vụ dữ liệu nội bộ một cách kiểm soát và khôi phục được khi có lỗi.

## 28. Tự kiểm tra

1. Vì sao phân loại dữ liệu phải được thực hiện trước khi đưa tài liệu vào corpus?
2. RBAC và ABAC giải quyết những khía cạnh nào của authorization?
3. Những ranh giới nào cần kiểm tra quyền trong một request RAG?
4. Vì sao metadata filter phải được tạo từ security context ở server?
5. Một tài liệu cần trải qua trạng thái nào trước khi được retrieval?
6. Vì sao thu hồi quyền phải có hiệu lực trước khi index được rebuild?
7. Những bản sao nào cần xem xét trong quy trình xóa dữ liệu RAG?
8. Audit log khác application log, trace và metric như thế nào?
9. Khi nghi ngờ rò rỉ dữ liệu chéo tenant, các bước containment đầu tiên là gì?
10. Vì sao restore backup phải áp dụng deletion ledger và ACL mới nhất?
11. Những điều kiện nào phải được kiểm tra trước khi mở lại RAG sau sự cố?
12. Runbook vận hành cần có những vai trò, bằng chứng và bước escalation nào?
