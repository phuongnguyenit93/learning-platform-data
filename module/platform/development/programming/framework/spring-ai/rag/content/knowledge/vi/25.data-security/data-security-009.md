# Xóa tài liệu, thu hồi quyền và vô hiệu dữ liệu còn trong cache

Trong RAG, một tài liệu sau khi được nạp có thể tạo ra nhiều bản sao và dữ liệu dẫn xuất: văn bản đã chuẩn hóa, chunk, embedding, bản ghi trong vector store, mục trong search index, summary, cache kết quả retrieval và nội dung được giữ trong bộ nhớ hội thoại. Vì vậy, xóa file gốc hoặc xóa một bản ghi vector chưa chắc đã khiến dữ liệu biến mất khỏi toàn bộ luồng truy xuất.

Khi chủ sở hữu yêu cầu xóa tài liệu hoặc quản trị viên thu hồi quyền, ứng dụng cần bảo đảm hai kết quả riêng biệt. Thứ nhất, dữ liệu không còn được truy cập ngay sau khi quyết định có hiệu lực. Thứ hai, các bản sao và dữ liệu dẫn xuất được xóa hoặc vô hiệu theo chính sách lưu trữ của hệ thống. Thu hồi quyền phải có hiệu lực nhanh, kể cả khi quá trình xóa vật lý cần thời gian để hoàn tất.

Trong module **SPRING_AI_RAG**, việc xóa tài liệu cần được thiết kế như một quy trình xuyên suốt vòng đời dữ liệu. Bài học này trình bày cách xác định dữ liệu liên quan, thu hồi ACL, xóa nguồn và vector, vô hiệu cache, xử lý tác vụ bất đồng bộ, kiểm chứng kết quả và giữ audit trail mà không làm lộ nội dung đã xóa.

## 1. Vì sao xóa tài liệu trong RAG phức tạp?

Một file PDF được nạp vào hệ thống có thể đi qua nhiều bước:

~~~text
File gốc
  |
  v
Object storage / Document repository
  |
  v
Parser và chuẩn hóa
  |
  v
Document + metadata
  |
  v
Chunking
  |
  +------> Chunk store
  |
  v
Embedding model
  |
  v
Vector store
  |
  +------> Search index / metadata index
  |
  +------> Retrieval cache
  |
  +------> Answer / semantic cache
  |
  +------> Summary / conversation memory
  |
  v
Prompt context và câu trả lời
~~~

Mỗi thành phần có thể dùng một kho lưu trữ, cơ chế replication và thời hạn lưu khác nhau. Ví dụ, xóa file trong object storage không tự động xóa embedding trong vector database. Xóa vector không tự xóa câu trả lời đã được lưu trong semantic cache. Thu hồi quyền ở nguồn gốc cũng không tự làm mới một cache chứa kết quả cũ.

Một quy trình xóa đầy đủ cần biết dữ liệu nào được tạo ra từ tài liệu, dữ liệu nào đang được tham chiếu, nơi nào có thể giữ bản sao và hệ thống nào cần nhận sự kiện xóa.

Các rủi ro phổ biến gồm:

- Retriever vẫn trả về chunk đã bị xóa.
- Cache trả lại câu trả lời được tạo từ tài liệu đã thu hồi.
- Một replica hoặc index phụ vẫn chứa bản ghi cũ.
- Tài liệu được đưa vào conversation summary và tiếp tục xuất hiện ở lượt sau.
- Tác vụ ingestion đang chạy tạo lại chunk sau khi xóa.
- Log hoặc trace lưu nguyên văn context.
- Một tenant có thể đọc bản sao của tài liệu thuộc tenant khác.
- Hệ thống báo xóa thành công dù một kho dữ liệu phụ chưa nhận được lệnh.

## 2. Phân biệt xóa tài liệu, thu hồi quyền và vô hiệu cache

Ba thao tác này có mục tiêu liên quan nhưng không giống nhau.

| Thao tác | Mục tiêu | Kết quả cần bảo đảm |
|---|---|---|
| Xóa tài liệu | Loại bỏ tài liệu và các bản sao/dữ liệu dẫn xuất theo chính sách | Tài liệu không còn tồn tại trong các kho được quản lý sau khi quy trình hoàn tất |
| Thu hồi quyền | Ngăn principal hoặc nhóm tiếp tục truy cập | Mọi request mới bị từ chối ngay theo policy hiện hành |
| Vô hiệu cache | Ngăn dữ liệu cũ được trả lại từ cache | Cache miss hoặc chỉ trả dữ liệu đã được xác minh còn hợp lệ |

Thu hồi quyền có thể áp dụng cho một người dùng, một nhóm hoặc toàn bộ tài liệu mà không cần xóa tài liệu. Ngược lại, xóa tài liệu thường làm dữ liệu không còn được cung cấp cho bất kỳ principal nào trong phạm vi quản lý, kể cả người từng có quyền.

Vô hiệu cache là thao tác cần thiết cho cả hai trường hợp. Một cache hit có thể bỏ qua bước truy vấn nguồn và ACL nếu key hoặc logic kiểm tra quyền được thiết kế sai.

Ví dụ, một tài liệu HR vẫn tồn tại nhưng người dùng chuyển khỏi nhóm HR. Ứng dụng cần thu hồi quyền ngay, vô hiệu các cache có thể chứa nội dung HR cho principal đó và giữ tài liệu cho các nhân viên HR còn quyền. Nếu tài liệu bị xóa theo yêu cầu lưu trữ, hệ thống phải xóa cả bản gốc và các bản sao dẫn xuất.

## 3. Xác định phạm vi dữ liệu phải xóa

Trước khi thực hiện, cần xác định định danh tài liệu và toàn bộ dữ liệu phát sinh từ nó. Chỉ dựa vào tên file là không đủ vì tên có thể trùng, đổi hoặc được tái sử dụng.

Một document identity có thể gồm:

- document ID ổn định.
- tenant ID hoặc workspace ID.
- source URI hoặc object key.
- source version hoặc revision.
- ingestion job ID.
- tập chunk ID được tạo ra.
- embedding/index record ID.
- các cache key hoặc tag liên quan.
- summary hoặc artifact dẫn xuất có tham chiếu nguồn.

Nên lưu quan hệ provenance giữa nguồn gốc và dữ liệu dẫn xuất ngay từ lúc ingestion. Ví dụ, mỗi chunk cần giữ document ID, source version, chunk ID và metadata cần thiết để xóa có mục tiêu.

Một bảng lineage khái niệm:

| Artifact | Khóa định danh | Quan hệ với tài liệu |
|---|---|---|
| File gốc | object key | Bản nguồn |
| Parsed text | document ID + version | Được trích xuất từ file |
| Chunk | chunk ID | Con của document version |
| Embedding | vector record ID | Được tính từ chunk |
| Search index entry | index key | Tham chiếu chunk hoặc document |
| Retrieval cache | cache key/tag | Có thể chứa ID hoặc nội dung chunk |
| Answer cache | cache key/tag | Câu trả lời có thể dựa trên document |
| Summary | summary ID + source refs | Có thể chứa thông tin tóm tắt từ document |

Nếu không có lineage, hệ thống có thể phải quét và so khớp nội dung để tìm bản sao, vừa tốn kém vừa dễ bỏ sót. Hãy tạo và duy trì mapping ngay từ pipeline ingestion.

## 4. Lập inventory các nơi có thể giữ dữ liệu

Mỗi ứng dụng RAG có kiến trúc khác nhau. Trước khi triển khai xóa, hãy lập inventory các thành phần đang lưu hoặc cache dữ liệu.

Các nhóm thường gặp:

- Object storage hoặc file repository.
- Document database lưu metadata và trạng thái ingestion.
- Kho nội dung đã parse hoặc chunk store.
- Vector store chứa embedding và metadata.
- Search engine hoặc full-text index.
- Cache retrieval, reranker và query result.
- Semantic/answer cache.
- Chat memory, conversation summary và session state.
- Queue hoặc dead-letter queue có payload tài liệu.
- Log, trace, analytics và data warehouse.
- Replica, snapshot và backup.
- Kho staging hoặc temporary file của parser.

Không phải mọi hệ thống đều lưu toàn bộ các loại này. Inventory phải dựa trên kiến trúc thực tế và data flow đã triển khai. Cần xác định cả nơi lưu dữ liệu lẫn nơi có thể tái tạo dữ liệu sau khi xóa.

Một bảng inventory nên ghi chủ sở hữu, loại dữ liệu, định danh, cách xóa, độ trễ dự kiến, cơ chế xác minh và thời hạn lưu. Nếu một provider không hỗ trợ xóa theo ID, cần có adapter hoặc quy trình thay thế được kiểm soát.

## 5. Thu hồi quyền trước khi xóa vật lý

Khi có yêu cầu xóa hoặc thu hồi quyền hợp lệ, hệ thống cần chặn khả năng truy cập trước khi thực hiện các bước xóa phân tán. Không nên đợi vector store, object storage và cache cùng hoàn tất rồi mới ngừng phục vụ tài liệu.

Một quy trình có thể bắt đầu bằng việc cập nhật trạng thái tài liệu:

~~~text
ACTIVE
  |
  v
REVOKED / DELETION_PENDING
  |
  +----> Chặn retrieval và cache hit
  |
  +----> Hủy hoặc chặn ingestion đang chạy
  |
  +----> Xóa các bản sao và dữ liệu dẫn xuất
  |
  v
DELETION_VERIFIED
~~~

Trạng thái **REVOKED** hoặc **DELETION_PENDING** cần được kiểm tra ở mọi đường truy cập, kể cả khi dữ liệu được lấy từ cache. Có thể lưu một tombstone (bản ghi đánh dấu vô hiệu) chứa document ID, version, thời điểm hiệu lực và trạng thái xử lý. Tombstone không chứa nội dung tài liệu; nó giúp các thành phần biết rằng dữ liệu không được phục vụ và cần được xóa.

Tombstone cần tồn tại đủ lâu để ngăn bản sao cũ hoặc tác vụ đến trễ tái tạo dữ liệu. Chỉ xóa tombstone khi đã bảo đảm mọi queue, replica, backup restore và pipeline ingestion liên quan không thể làm dữ liệu cũ xuất hiện trở lại.

## 6. Quy trình xóa theo trạng thái và idempotency

Một lệnh xóa có thể được gửi nhiều lần do retry, timeout hoặc người vận hành thao tác lại. Vì vậy, mỗi bước cần idempotent: chạy lại với cùng định danh không làm hỏng trạng thái hoặc tạo thêm dữ liệu.

Có thể thiết kế trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| ACTIVE | Tài liệu đang được phép sử dụng theo ACL |
| REVOCATION_PENDING | Đang ghi nhận yêu cầu thu hồi quyền |
| REVOKED | Request mới không được truy cập tài liệu |
| DELETION_PENDING | Đã khóa truy cập, đang xóa các bản sao |
| DELETION_PARTIAL | Một số kho đã xóa, còn bước chưa hoàn tất |
| DELETION_VERIFIED | Các đích thuộc phạm vi đã được xác minh |
| DELETION_FAILED | Có lỗi cần retry hoặc can thiệp |
| LEGAL_HOLD | Có lệnh giữ dữ liệu hợp lệ cần được xử lý theo policy |

**LEGAL_HOLD** là trạng thái chính sách cần được đánh giá trước khi xóa. Hệ thống không được tự bỏ qua một lệnh lưu giữ hợp lệ. Việc có được phép xóa hay không phụ thuộc quy định và chính sách của tổ chức; ứng dụng cần chuyển trường hợp xung đột cho người có thẩm quyền xử lý.

Một yêu cầu xóa nên có operation ID duy nhất. Mỗi bước lưu trạng thái, số lần thử, lỗi gần nhất và timestamp. Khi retry, worker chỉ thực hiện lại các bước chưa hoàn tất hoặc gọi thao tác xóa idempotent trên cùng tập ID.

## 7. Thiết kế workflow xóa nhiều kho dữ liệu

Vì nhiều kho dữ liệu không cùng tham gia một transaction phân tán, xóa thường là workflow eventual consistency. Ứng dụng cần chặn truy cập ngay, sau đó gửi tác vụ xóa tới từng đích và theo dõi đến khi hoàn tất.

Một workflow tổng quát:

~~~text
Delete request
     |
     v
Authenticate + authorize request
     |
     v
Check legal hold / policy
     |
     v
Mark document version REVOKED
     |
     v
Publish deletion event / outbox
     |
     +------> Invalidate retrieval cache
     |
     +------> Invalidate answer cache
     |
     +------> Delete vector records
     |
     +------> Delete parsed text / chunks
     |
     +------> Delete source object
     |
     +------> Update search indexes
     |
     +------> Remove derived summaries where required
     |
     v
Verify all destinations
     |
     +----> Retry / manual review if incomplete
     |
     v
DELETION_VERIFIED
~~~

Các bước có thể chạy song song nếu không phụ thuộc nhau. Tuy nhiên, bước khóa truy cập phải hoàn tất trước khi dữ liệu bị xóa dần. Một số đích có thể yêu cầu xóa theo thứ tự, ví dụ phải lấy danh sách chunk ID trước khi xóa metadata chứa mapping.

Không nên báo “đã xóa hoàn toàn” ngay sau khi ghi nhận request. API có thể trả về operation ID và trạng thái **DELETION_PENDING**; hệ thống cập nhật thành **DELETION_VERIFIED** sau khi tất cả đích cần thiết xác nhận.

## 8. Dùng transactional outbox để tránh mất sự kiện xóa

Một lỗi thường gặp là cập nhật database thành REVOKED rồi publish message riêng. Nếu ứng dụng dừng giữa hai thao tác, tài liệu đã bị khóa nhưng không có event để xóa dữ liệu còn lại. Chiều ngược lại, publish event trước khi transaction metadata commit cũng có thể khiến worker xử lý một trạng thái chưa tồn tại.

Transactional outbox giúp ghi thay đổi trạng thái và event trong cùng transaction database:

~~~text
Database transaction
  |
  +--> Update document status = REVOKED
  |
  +--> Insert deletion event into outbox
  |
  v
Commit
  |
  v
Outbox publisher
  |
  v
Message broker
  |
  v
Deletion workers
~~~

Worker có thể nhận event nhiều lần. Vì vậy, event cần có operation ID, document ID, version, tenant và danh sách đích cần xử lý. Không đưa nội dung tài liệu hoặc secret vào event nếu worker chỉ cần định danh để xóa.

Outbox publisher có thể gửi lặp khi không chắc broker đã nhận. Consumer phải idempotent và lưu trạng thái xử lý. Cần có dead-letter queue hoặc cơ chế cảnh báo cho event lỗi kéo dài.

## 9. Xóa Document và vector trong Spring AI

Trong Spring AI, dữ liệu được biểu diễn bằng **Document** và có thể được lưu qua abstraction **VectorStore**. Nhiều implementation của VectorStore hỗ trợ xóa theo danh sách ID, nhưng khả năng và ngữ nghĩa xóa thực tế còn phụ thuộc provider.

Một thao tác khái niệm:

~~~java
vectorStore.delete(List.of(
    "chunk-101",
    "chunk-102",
    "chunk-103"
));
~~~

Các ID phải là ID của bản ghi vector đã lưu, không mặc định rằng document ID nguồn cũng là vector ID. Nếu mỗi tài liệu được chia thành nhiều chunk, cần mapping từ document version sang toàn bộ chunk/vector ID.

Một service ứng dụng có thể định nghĩa:

~~~java
public interface VectorRecordDeletion {
    void deleteByDocumentVersion(
        String tenantId,
        String documentId,
        String version
    );
}
~~~

Adapter triển khai interface này sẽ lấy danh sách ID từ lineage store, gọi API xóa phù hợp của vector store và ghi nhận kết quả. Cần kiểm tra contract của provider về xóa đồng bộ hay bất đồng bộ, consistency, replica và cách xác nhận bản ghi đã biến mất.

Không nên xóa theo nội dung text hoặc embedding similarity. Hai tài liệu có thể có nội dung gần giống nhau nhưng thuộc chủ sở hữu và quyền khác nhau. Xóa phải dựa trên định danh ổn định và phạm vi tenant chính xác.

## 10. Xóa chunk, parsed text và metadata

Vector store có thể không phải nơi duy nhất giữ nội dung chunk. Một số ứng dụng lưu chunk riêng để dựng context, tạo citation hoặc phục vụ debug.

Khi xóa tài liệu, cần xử lý:

- Parsed text và bản chuẩn hóa.
- Chunk text.
- Chunk metadata.
- Mapping document-to-chunk.
- Nội dung OCR hoặc extracted tables.
- File tạm và staging artifact.
- Cache parser hoặc cache extraction.
- Bản summary trung gian nếu chứa nội dung nguồn.

Metadata cũng có thể nhạy cảm: tên tài liệu, chủ sở hữu, project code, đường dẫn, nhãn phân loại hoặc tên người dùng. Nếu policy yêu cầu xóa metadata, không nên giữ các trường này chỉ vì chúng không phải nội dung chính.

Một số metadata tối thiểu có thể cần giữ để chứng minh quy trình xóa đã chạy, nhưng audit record nên dùng operation ID, loại đích, trạng thái và timestamp; tránh lưu nguyên văn nội dung đã xóa.

## 11. Vô hiệu retrieval cache

Retrieval cache có thể lưu danh sách chunk ID, Document object hoặc toàn bộ text đã truy xuất. Nếu tài liệu bị thu hồi mà cache chưa được vô hiệu, ứng dụng có thể tiếp tục trả nội dung cũ dù vector store đã xóa.

Có thể dùng cache tag theo document ID và version:

~~~text
retrieval:{tenant}:{queryHash}
  -> [chunk-101, chunk-205, chunk-309]

tag:
document:doc-77:version-4
~~~

Khi xóa document version, hệ thống tìm các cache entry có tag tương ứng và invalidate. Nếu cache engine không hỗ trợ tag, có thể dùng index phụ để map document ID sang cache key hoặc dùng namespace/version epoch để làm cache cũ không còn được đọc.

Cache chứa kết quả retrieval nên giữ provenance của từng item. Nếu chỉ cache một danh sách text mà không có document ID, việc xóa chính xác rất khó. Khi không thể tìm hết cache key liên quan, lựa chọn an toàn là tăng cache generation/epoch hoặc xóa namespace rộng hơn trong phạm vi tenant.

## 12. Vô hiệu semantic cache và answer cache

Semantic cache có thể trả câu trả lời của một câu hỏi gần giống mà không chạy retrieval. Đây là rủi ro lớn khi câu trả lời trước được tạo từ tài liệu vừa bị xóa hoặc thu hồi quyền.

Một cache entry nên giữ metadata provenance:

- Tenant và principal scope.
- Document ID/version đã góp vào câu trả lời.
- ACL/policy version tại thời điểm tạo.
- Model và prompt version.
- Cache creation time và TTL.
- Loại dữ liệu được phép cache.

Khi document bị xóa, invalidate mọi answer cache có source reference tới document version. Khi ACL thay đổi, invalidate cache trong phạm vi principal hoặc policy bị ảnh hưởng.

Nếu semantic cache không giữ provenance, hệ thống không thể xác định câu trả lời nào bị ảnh hưởng. Khi đó, nên dùng TTL ngắn kết hợp namespace epoch hoặc vô hiệu toàn bộ cache trong phạm vi có thể chứa dữ liệu liên quan. Không nên chỉ dựa vào độ tương đồng của câu hỏi để đoán cache entry nào cần xóa.

## 13. Thu hồi quyền và cache theo principal

Thu hồi quyền có phạm vi khác với xóa tài liệu. Một tài liệu có thể tiếp tục được dùng bởi nhóm A nhưng không còn được phép cho người dùng B.

Cache key không nên chỉ gồm query hash. Cần đưa security scope vào key hoặc kiểm tra ACL lại trước khi trả cache hit.

Một key khái niệm:

~~~text
{tenantId}:{principalScope}:{policyVersion}:{queryHash}
~~~

Nếu quyền phụ thuộc nhóm, role hoặc entitlement, principal scope phải phản ánh chính sách đó. Không nên đưa danh sách quyền tùy tiện từ request vào key; ứng dụng cần tính scope từ security context đã xác thực.

Khi người dùng bị loại khỏi nhóm:

1. Cập nhật membership/entitlement.
2. Tăng policy version hoặc revoke epoch liên quan.
3. Cache key cũ không còn được dùng.
4. Xóa cache entries có thể chứa nội dung đã bị thu hồi.
5. Request mới kiểm tra ACL ở phía server trước khi trả dữ liệu.

Versioned cache key có thể làm dữ liệu cũ không thể truy cập ngay cả khi chưa xóa vật lý. Tuy nhiên, nó không thay thế việc dọn dữ liệu cache theo retention policy.

## 14. Ngăn ingestion tạo lại dữ liệu đã bị xóa

Một race condition phổ biến xảy ra khi xóa và ingestion chạy đồng thời:

~~~text
T0: Ingestion bắt đầu đọc file version 4
T1: Admin yêu cầu xóa document version 4
T2: Hệ thống đánh dấu version 4 REVOKED
T3: Deletion worker xóa các vector ID hiện có
T4: Ingestion cũ hoàn tất embedding và ghi vector mới
T5: Document version 4 xuất hiện lại trong index
~~~

Để ngăn điều này:

- Mỗi ingestion job phải gắn document version và generation token.
- Trước khi ghi chunk/vector, worker kiểm tra version còn ACTIVE.
- Deletion event hủy hoặc vô hiệu ingestion job liên quan.
- Khi ghi dữ liệu, dùng điều kiện compare-and-set hoặc kiểm tra trạng thái trong transaction phù hợp.
- Tombstone phải được kiểm tra trước mọi thao tác upsert.
- Tác vụ đến trễ không được phép hồi sinh version đã revoke.

Một version mới được nạp lại sau khi xóa cần là một ingestion operation được ủy quyền mới, có source revision và operation ID mới. Không được coi retry của job cũ là yêu cầu tái nạp hợp lệ.

## 15. Xử lý request đang chạy và context đã lấy trước đó

Thu hồi quyền có thể xảy ra trong khi một request RAG đang xử lý. Request đó có thể đã lấy Document vào bộ nhớ nhưng chưa gửi generation, hoặc đã gửi context tới model.

Cần xác định semantics của request đang chạy:

- Nếu policy yêu cầu quyền phải hợp lệ tại thời điểm sử dụng, kiểm tra lại trước generation và trước khi trả response.
- Nếu quyền bị thu hồi giữa chừng, hủy request nếu có thể hoặc bỏ kết quả và không hiển thị.
- Không lưu response vào cache sau khi document đã bị revoke.
- Kiểm tra lại citation trước khi render.
- Ghi nhận request bị hủy theo policy mà không ghi nội dung nhạy cảm.

Không phải mọi provider đều hỗ trợ hủy một model call đã gửi. Dù không thể dừng xử lý bên ngoài, ứng dụng vẫn có thể ngăn kết quả quay lại client hoặc cache sau khi phát hiện quyền đã bị thu hồi. Với dữ liệu nhạy cảm, nên giữ một policy epoch trong request và so sánh epoch hiện tại trước khi commit response.

## 16. Xóa conversation memory và summary có chứa dữ liệu nguồn

RAG hội thoại có thể lưu câu trả lời, summary hoặc trích đoạn được tạo từ tài liệu. Khi xóa tài liệu nguồn, cần đánh giá các dữ liệu hội thoại có chứa thông tin bắt nguồn từ tài liệu đó.

Không phải mọi conversation đều cần xóa toàn bộ. Có thể duy trì provenance ở mức claim hoặc memory item:

- Memory item ID.
- Conversation ID và owner.
- Source document ID/version.
- Loại nội dung: user-provided, assistant-generated hay source-derived.
- Retention policy.
- ACL scope.

Nếu summary chứa nội dung từ tài liệu đã xóa, ứng dụng có thể phải tạo lại summary từ các nguồn còn hợp lệ hoặc xóa memory item liên quan. Nếu không biết phần nào trong summary bắt nguồn từ tài liệu nào, cần đánh giá xóa rộng hơn theo chính sách thay vì giả định summary không còn nhạy cảm.

Chat memory không nên trở thành kho lưu trữ lâu dài cho bản sao nội dung tài liệu. Giữ reference và thông tin hội thoại tối thiểu giúp việc xóa và kiểm soát quyền dễ hơn.

## 17. Log, trace, analytics và bản sao vận hành

Nội dung tài liệu có thể xuất hiện ngoài kho RAG chính:

- Log request chứa prompt/context.
- Trace ghi input và output model.
- Error report lưu payload.
- Analytics event lưu câu hỏi và câu trả lời.
- Data warehouse nhận bản sao để phân tích.
- Queue hoặc dead-letter message chứa Document.
- File debug hoặc export do vận hành tạo.

Không phải hệ thống log nào cũng hỗ trợ xóa từng event. Cần phân loại dữ liệu và đặt retention ngay từ đầu. Tránh log nội dung đầy đủ nếu chỉ cần document ID, chunk ID, request ID và trạng thái.

Nếu một bản sao nằm trong hệ thống có retention bất biến, cần áp dụng biện pháp phù hợp như hạn chế truy cập, mã hóa, đánh dấu không còn được sử dụng và chờ hết retention theo policy đã được phê duyệt. Không được báo rằng mọi bản sao đã bị xóa nếu còn bản sao chưa thể xóa.

## 18. Backup, snapshot và khôi phục dữ liệu

Backup thường được lưu theo chu kỳ và có thể chứa tài liệu đã bị xóa sau thời điểm snapshot. Vì vậy, xóa trong môi trường chính chưa đồng nghĩa xóa ngay trong mọi backup.

Một chính sách cần xác định:

- Thời gian giữ backup.
- Backup có mã hóa và phân quyền riêng không.
- Có hỗ trợ selective deletion hay không.
- Khi restore, làm sao áp dụng lại tombstone và deletion ledger.
- Replica hoặc snapshot được xóa theo lịch nào.
- Khi nào có thể xác nhận hết retention của bản sao.

Một nguyên tắc quan trọng là deletion ledger hoặc tombstone phải tồn tại ngoài backup bị khôi phục, hoặc được replay sau restore. Nếu khôi phục một snapshot cũ mà không áp dụng lại các yêu cầu xóa sau snapshot, tài liệu đã xóa có thể xuất hiện trở lại.

Quy trình restore nên chạy reconciliation trước khi mở traffic: nạp deletion ledger, vô hiệu version đã revoke, xóa dữ liệu dẫn xuất và chỉ sau đó mới cho phép retrieval phục vụ người dùng.

## 19. Thiết kế service xóa trong ứng dụng Spring

Có thể tách API tiếp nhận yêu cầu, service điều phối và adapter cho từng kho dữ liệu. Không để controller gọi trực tiếp tất cả provider theo một chuỗi dài.

Contract ứng dụng minh họa:

~~~java
public record DocumentDeletionCommand(
    String operationId,
    String tenantId,
    String documentId,
    String version,
    String requestedBy
) {}

public record DeletionTargetResult(
    String target,
    boolean completed,
    String errorCode
) {}

public interface DocumentDeletionService {
    DeletionOperation requestDeletion(
        DocumentDeletionCommand command
    );
}

public interface DeletionTarget {
    String name();

    DeletionTargetResult delete(
        DocumentDeletionCommand command
    );
}
~~~

Các kiểu dữ liệu và interface trên là ví dụ thiết kế ứng dụng, không phải API chuẩn của Spring AI. Có thể triển khai các target riêng cho object storage, chunk repository, vector store, search index và cache.

Service điều phối nên:

1. Xác thực người yêu cầu có quyền xóa hoặc thu hồi.
2. Kiểm tra legal hold và policy.
3. Ghi trạng thái revoke/tombstone.
4. Tạo outbox event.
5. Trả operation ID cùng trạng thái đang xử lý.
6. Theo dõi từng target.
7. Retry bước lỗi và chuyển lỗi kéo dài sang review.
8. Đánh dấu hoàn tất sau khi xác minh.

## 20. Adapter xóa vector theo danh sách ID

Một adapter có thể dùng abstraction **VectorStore** của Spring AI để xóa các record theo ID đã được lineage store xác định.

~~~java
@Component
public class SpringAiVectorDeletionTarget implements DeletionTarget {

    private final VectorStore vectorStore;
    private final DocumentLineageRepository lineageRepository;
    private final VectorRecordVerifier vectorRecordVerifier;

    @Override
    public String name() {
        return "vector-store";
    }

    @Override
    public DeletionTargetResult delete(
            DocumentDeletionCommand command) {

        List<String> vectorIds =
            lineageRepository.findVectorIds(
                command.tenantId(),
                command.documentId(),
                command.version()
            );

        if (!vectorIds.isEmpty()) {
            vectorStore.delete(vectorIds);
        }

        boolean absent = vectorRecordVerifier.areAbsent(vectorIds);
        return new DeletionTargetResult(
            name(),
            absent,
            absent ? null : "VECTOR_RECORDS_STILL_VISIBLE"
        );
    }
}
~~~

Ví dụ giả định repository đã trả về đúng ID thuộc tenant và document version; **VectorRecordVerifier** là adapter ứng dụng để kiểm tra các ID không còn truy vấn được sau thao tác xóa. Trong code production cần xử lý exception, retry, kết quả partial và xác nhận từ provider. Nếu API delete của provider chỉ nhận một ID hoặc có semantics bất đồng bộ, adapter phải điều chỉnh theo contract đó.

Không coi việc phương thức delete không ném exception là bằng chứng cuối cùng dữ liệu đã biến mất khỏi mọi replica. Cần một bước xác minh phù hợp với khả năng của backend.

## 21. Kiểm chứng xóa sau khi thực hiện

Một operation chỉ nên được đánh dấu **DELETION_VERIFIED** khi tất cả target thuộc phạm vi đã có kết quả đủ tin cậy.

Các cách xác minh có thể gồm:

- Query theo vector ID và xác nhận không còn bản ghi.
- Đọc metadata repository và xác nhận trạng thái đã xóa.
- Kiểm tra object key không còn truy cập được.
- Query search index theo document ID/version.
- Kiểm tra cache key/tag đã bị invalidate.
- Thử retrieval bằng principal từng có quyền và xác nhận không còn kết quả.
- Kiểm tra deletion event đã được consumer xử lý.
- Kiểm tra ingestion job cũ không thể ghi lại version đã revoke.

Không dùng một truy vấn semantic chung làm bằng chứng duy nhất rằng tài liệu đã bị xóa. Retriever có thể không trả về tài liệu vì ranking hoặc filter, dù record vẫn còn tồn tại.

Verification cần có hai lớp: xác nhận vật lý/kho dữ liệu theo ID và xác nhận hành vi truy cập ở cấp ứng dụng. Hai lớp này trả lời hai câu hỏi khác nhau.

## 22. Audit trail mà không lưu lại nội dung đã xóa

Tổ chức có thể cần chứng minh ai yêu cầu xóa, khi nào, phạm vi nào và từng đích đã hoàn tất ra sao. Audit trail nên lưu metadata tối thiểu:

- Operation ID.
- Document ID hoặc định danh đã được bảo vệ.
- Tenant hoặc scope.
- Người yêu cầu và người phê duyệt theo policy.
- Lý do hoặc loại yêu cầu ở mức mã hóa phân loại.
- Thời điểm tiếp nhận, revoke và hoàn tất.
- Danh sách target cùng trạng thái.
- Số lần retry và mã lỗi.
- Kết quả verification.
- Phiên bản workflow hoặc policy.

Không lưu lại nội dung tài liệu, embedding hoặc prompt chỉ để chứng minh đã xóa. Nếu cần giữ định danh để chống tái nạp, hãy bảo vệ deletion ledger bằng ACL nghiêm ngặt và chỉ lưu trường cần thiết. Hash của nội dung cũng có thể là dữ liệu liên kết, nên chỉ giữ khi có mục đích và policy rõ ràng.

## 23. Kiểm thử quy trình xóa

Kiểm thử cần bao phủ cả trạng thái, các target riêng lẻ và hành vi truy cập sau khi revoke.

Các nhóm test:

| Nhóm | Trường hợp cần xác minh |
|---|---|
| Authorization | Người không có quyền không thể yêu cầu xóa |
| Legal hold | Yêu cầu xóa bị chặn hoặc chuyển review khi có hold |
| Revocation | Request mới bị từ chối ngay sau khi revoke |
| Vector deletion | Tất cả vector ID của đúng document version được xóa |
| Source deletion | File và parsed artifact được xử lý đúng |
| Cache invalidation | Retrieval và answer cache không trả nội dung cũ |
| Idempotency | Gửi lại cùng operation không gây lỗi hoặc tạo dữ liệu |
| Partial failure | Một target lỗi không làm workflow báo hoàn tất |
| Retry | Chỉ target chưa hoàn tất được thử lại |
| Race condition | Ingestion cũ không thể tạo lại version đã xóa |
| In-flight request | Response không được render hoặc cache sau khi quyền bị thu hồi |
| Restore | Tombstone được áp dụng sau khi khôi phục backup |

Một test tích hợp quan trọng: nạp tài liệu, xác nhận truy xuất được, yêu cầu xóa, chờ workflow hoàn tất, sau đó truy vấn lại bằng cùng principal và một principal khác. Không chỉ kiểm tra vector store, mà còn kiểm tra cache, citation và các đường truy cập ứng dụng.

## 24. Kiểm thử cache và thu hồi quyền

Cache invalidation thường khó kiểm tra vì dữ liệu cũ có thể nằm trong nhiều namespace.

Một kịch bản kiểm thử:

1. Principal A có quyền đọc tài liệu D.
2. A thực hiện query và tạo retrieval cache/answer cache.
3. Quản trị viên thu hồi quyền của A.
4. Policy version hoặc revoke epoch được cập nhật.
5. A gửi lại cùng query.
6. Ứng dụng không trả cache entry cũ.
7. Principal B còn quyền vẫn có thể đọc D nếu tài liệu chưa bị xóa.
8. Khi D bị xóa, cache của B cũng bị vô hiệu.

Cần test cả cache hit trước và sau invalidation, cache key cũ, cache entry không có provenance và cache namespace được tái tạo sau restart.

Nếu không thể bảo đảm cache invalidation ngay lập tức, cache read path phải kiểm tra policy epoch hoặc trạng thái document trước khi trả nội dung. TTL chỉ là lớp dự phòng; không nên dùng TTL dài làm cơ chế thu hồi quyền chính.

## 25. Những lỗi triển khai thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ xóa file gốc | Vector và chunk vẫn còn | Dùng lineage để xóa mọi artifact |
| Chỉ xóa vector | Cache hoặc parsed text còn dữ liệu | Lập inventory tất cả nơi lưu |
| Xóa vật lý trước khi revoke | Người dùng vẫn đọc trong lúc workflow chạy | Chặn truy cập trước |
| Cache key chỉ theo query | Dữ liệu có thể dùng chéo principal | Thêm security scope và policy version |
| Cache không giữ provenance | Không biết entry nào cần vô hiệu | Gắn source ID/version vào cache |
| Không dùng tombstone | Ingestion cũ tái tạo dữ liệu | Chặn upsert của version đã revoke |
| Báo hoàn tất khi một target lỗi | Tạo trạng thái xóa sai | Theo dõi partial và verify từng target |
| Retry không idempotent | Tác vụ chạy lặp gây trạng thái sai | Dùng operation ID và trạng thái từng bước |
| Xem log là ngoài phạm vi | Nội dung nhạy cảm còn trong trace | Lập retention và redaction policy |
| Restore không replay deletion | Tài liệu cũ xuất hiện lại | Reconcile deletion ledger trước khi mở traffic |
| Xóa nhầm theo nội dung tương tự | Ảnh hưởng tài liệu khác | Xóa theo ID, version và tenant |
| Không xử lý request đang chạy | Response cũ vẫn được trả sau revoke | Kiểm tra policy epoch trước render/cache |

## 26. Quy trình triển khai

Có thể triển khai theo thứ tự sau:

1. Lập inventory các kho dữ liệu, index, cache, memory, log và backup.
2. Chuẩn hóa document ID, version, chunk ID và lineage.
3. Xác định policy xóa, thu hồi quyền và legal hold.
4. Thiết kế trạng thái document, tombstone và deletion operation.
5. Chặn truy cập ngay sau khi yêu cầu được xác thực.
6. Dùng transactional outbox hoặc cơ chế bền vững tương đương để phát sự kiện.
7. Xây dựng deletion target adapter cho từng kho.
8. Vô hiệu retrieval cache, semantic cache và answer cache theo provenance.
9. Hủy ingestion cũ và chặn upsert cho version đã revoke.
10. Xử lý conversation summary, log và các artifact dẫn xuất theo policy.
11. Retry có giới hạn và theo dõi partial failure.
12. Xác minh theo ID tại từng target và thử lại retrieval ở cấp ứng dụng.
13. Chỉ đánh dấu **DELETION_VERIFIED** khi đủ bằng chứng hoàn tất.
14. Kiểm thử backup restore và replay deletion ledger.
15. Theo dõi thời gian revoke, thời gian xóa hoàn tất và số operation lỗi.

Nên ưu tiên bảo đảm đường đọc bị chặn ngay sau revoke. Sau đó hoàn thiện việc xóa phân tán và verification. Đây là hai mốc trạng thái khác nhau và cần được hiển thị chính xác cho vận hành.

## 27. Checklist trước khi phát hành

- Mỗi Document có ID và version ổn định.
- Có lineage từ file gốc tới parsed text, chunk, vector và cache.
- Đã lập inventory các kho dữ liệu và bản sao.
- Có policy xác thực yêu cầu xóa, thu hồi và legal hold.
- Revoke có hiệu lực trước khi xóa vật lý.
- Tombstone chặn retrieval và ingestion cũ.
- Mọi deletion operation có ID và idempotent.
- Event xóa được ghi bền vững qua outbox hoặc cơ chế tương đương.
- Vector ID được xác định chính xác theo document version và tenant.
- Parsed text, chunk, metadata và staging artifact được xử lý.
- Retrieval cache và answer cache có provenance để invalidate.
- Cache read path kiểm tra principal scope và policy version.
- Conversation memory, summary và log được đánh giá theo retention policy.
- In-flight request không render hoặc cache response sau revoke.
- Retry và partial failure được theo dõi riêng.
- Backup restore áp dụng lại deletion ledger trước khi mở traffic.
- Có verification theo ID và kiểm thử retrieval sau xóa.
- Audit trail không lưu lại nội dung nhạy cảm đã xóa.
- Chỉ báo **DELETION_VERIFIED** khi các target bắt buộc đã được xác minh.
- Có metric về thời gian revoke, thời gian xóa và operation thất bại.

Xóa tài liệu trong RAG là một quy trình quản lý vòng đời dữ liệu, không phải một lệnh xóa đơn lẻ. Ứng dụng Spring AI cần phối hợp document repository, chunk store, VectorStore, index, cache và memory thông qua định danh cùng lineage nhất quán. Khi quyền truy cập bị thu hồi ngay, tombstone ngăn dữ liệu cũ được phục vụ hoặc nạp lại, cache được vô hiệu theo provenance, và từng đích được xác minh trước khi báo hoàn tất, hệ thống có thể xử lý yêu cầu xóa đáng tin cậy qua nhiều thành phần lưu trữ.

## Tài liệu tham khảo

- [Spring AI — Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI — Document API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html#_document)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
