# Phát hiện tài liệu mới, sửa đổi hoặc bị xóa

Kho tri thức của một ứng dụng Retrieval-Augmented Generation (RAG) luôn thay đổi. Tài liệu mới được phát hành, chính sách cũ được cập nhật, tệp bị thu hồi hoặc quyền truy cập thay đổi. Nếu vector store chỉ nhận dữ liệu thêm vào mà không theo dõi thay đổi từ nguồn, kết quả truy xuất có thể chứa nội dung lỗi thời, bản trùng lặp hoặc thông tin đã bị xóa.

Vì vậy, lập chỉ mục cần có cơ chế đồng bộ vòng đời của tài liệu nguồn với các dữ liệu dẫn xuất như nội dung trích xuất, chunk, embedding và metadata trong chỉ mục. Cơ chế đó phải nhận diện được tài liệu mới, xác định nội dung thực sự thay đổi và xử lý xóa một cách an toàn. Nó cũng cần chịu được event trùng, event đến sai thứ tự, job bị gián đoạn và lỗi tạm thời của nguồn hoặc vector store.

Bài học thuộc chương **Lập chỉ mục** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Thiết kế cơ chế phát hiện tài liệu mới, sửa đổi, đổi tên và bị xóa.
- Kết hợp polling, change event và đối soát định kỳ.
- Dùng version, ETag, timestamp và content hash đúng mục đích.
- Đồng bộ chunk và embedding theo phiên bản nguồn, tránh dữ liệu cũ xuất hiện trong truy xuất.
- Xử lý tombstone, event trùng, event sai thứ tự và job có thể chạy lại.
- Tích hợp quy trình đồng bộ với Spring AI `Document` và `VectorStore`.

## 1. Vì sao cần phát hiện thay đổi ở nguồn?

Một pipeline RAG thường tạo ra nhiều dữ liệu từ một tài liệu gốc:

```text
Tài liệu nguồn
    -> Nội dung trích xuất
    -> Chunk và metadata
    -> Embedding
    -> Vector store / search index
```

Các dữ liệu này là bản dẫn xuất. Khi nguồn thay đổi, chúng cần được cập nhật hoặc loại bỏ theo một quy trình nhất quán. Nếu ứng dụng chỉ thực hiện thao tác thêm, những vấn đề sau có thể xảy ra:

- **Tài liệu mới chưa được tìm thấy:** người dùng hỏi về chính sách vừa phát hành nhưng vector store chưa có nội dung đó.
- **Nội dung cũ vẫn được trả về:** tài liệu đã sửa nhưng chunk của phiên bản trước vẫn còn trong chỉ mục.
- **Chunk bị nhân đôi:** mỗi lần chạy job lại thêm một bộ chunk mới mà không nhận diện dữ liệu đã nạp.
- **Nguồn đã xóa vẫn bị truy xuất:** tệp gốc bị thu hồi nhưng embedding vẫn tồn tại.
- **Quyền truy cập bị lỗi thời:** tài liệu chuyển từ công khai nội bộ sang giới hạn cho một nhóm, nhưng metadata quyền trên chunk chưa được cập nhật.
- **Dữ liệu giữa các hệ thống lệch nhau:** kho tài liệu đã cập nhật nhưng vector store chưa hoàn tất đồng bộ.

Phát hiện thay đổi là bước điều phối giữa hệ thống nguồn và pipeline ingest. Nó xác định tài liệu nào cần nạp mới, tài liệu nào cần xử lý lại, và tài liệu nào cần ngừng xuất hiện trong kết quả tìm kiếm.

## 2. Các trạng thái thay đổi của tài liệu

Đối với một nguồn đã được quản lý, có thể phân loại thay đổi như sau:

| Trạng thái | Ý nghĩa | Hành động lập chỉ mục |
|---|---|---|
| `NEW` | Nguồn chưa có trong trạng thái đồng bộ | Đọc, trích xuất, chia chunk, tạo embedding và ghi chỉ mục |
| `UNCHANGED` | Nội dung và thuộc tính ảnh hưởng đến chỉ mục không đổi | Bỏ qua embedding; cập nhật lần kiểm tra nếu cần |
| `MODIFIED` | Nội dung hoặc thuộc tính cần lập chỉ mục đã thay đổi | Tạo bản dẫn xuất mới và thay thế bản cũ |
| `DELETED` | Nguồn đã bị xóa hoặc thu hồi theo xác nhận đáng tin cậy | Xóa hoặc vô hiệu hóa toàn bộ dữ liệu dẫn xuất theo chính sách |
| `RENAMED` / `MOVED` | Đường dẫn hoặc tên nguồn thay đổi | Cập nhật định danh vị trí; xác định có cần tạo lại nội dung hay không |
| `ACCESS_CHANGED` | ACL, tenant, classification hoặc phạm vi truy cập thay đổi | Cập nhật metadata quyền hoặc lập chỉ mục lại theo thiết kế |
| `ERROR` | Không thể xác định trạng thái do nguồn hoặc hệ thống lỗi | Giữ trạng thái đồng bộ trước đó, ghi lỗi và thử lại theo chính sách |

Không phải mọi thay đổi metadata đều yêu cầu tạo embedding mới. Ví dụ, thay đổi tên hiển thị có thể chỉ cần cập nhật metadata; thay đổi nội dung văn bản hoặc cấu hình chunker có thể cần tạo lại chunk và embedding. Thay đổi quyền truy cập thường cần cập nhật bộ lọc hoặc metadata quyền ngay cả khi text không đổi.

Nên lưu trạng thái của nguồn và trạng thái của lần xử lý chỉ mục riêng biệt. Một tài liệu có thể đang ở phiên bản nguồn mới nhất nhưng chỉ mục vẫn đang xử lý, hoặc đã thất bại khi cập nhật. Gộp hai trạng thái thành một cờ `indexed=true/false` sẽ khó biểu diễn các tình huống này.

## 3. Định danh ổn định và dấu vết đồng bộ

Để so sánh qua nhiều lần chạy, ứng dụng cần một định danh nguồn ổn định. Không nên dùng riêng tên tệp hoặc đường dẫn làm ID nếu nguồn có thể đổi tên hoặc di chuyển.

Ví dụ một bản ghi quản lý nguồn:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `sourceId` | `policy-042` | ID ổn định của tài liệu logic |
| `sourceUri` | `hr/policies/leave.pdf` | Vị trí hiện tại của nguồn |
| `sourceVersion` | `v4` | Version hoặc revision do nguồn cung cấp |
| `etag` | `"a1b2c3"` | Validator do nguồn cung cấp, nếu hỗ trợ |
| `lastModified` | `2026-10-10T08:30:00Z` | Thời điểm nguồn báo sửa đổi gần nhất |
| `contentHash` | SHA-256 của nội dung chuẩn hóa | So sánh nội dung thực tế |
| `metadataHash` | Hash của metadata liên quan đến chỉ mục | Phát hiện thay đổi thuộc tính cần đồng bộ |
| `pipelineVersion` | `ingestion-v3` | Phiên bản parser/chunker và quy tắc xử lý |
| `embeddingModel` | ID model và revision | Xác định vector được tạo bởi model nào |
| `indexedVersion` | `v4` | Phiên bản nguồn đã được đưa vào chỉ mục thành công |
| `syncStatus` | `SUCCEEDED` | Trạng thái xử lý gần nhất |
| `checkedAt` | Thời điểm kiểm tra | Theo dõi lần polling gần nhất |

Định danh chunk nên gắn với tài liệu và phiên bản, ví dụ:

```text
policy-042:v4:chunk:0001
policy-042:v4:chunk:0002
policy-042:v4:chunk:0003
```

Nhờ đó, ứng dụng có thể xóa hoặc thay thế đúng tập chunk thuộc phiên bản cũ. Nếu chỉ dùng `chunk:0001`, nhiều tài liệu có thể trùng ID. Nếu ID chỉ dựa vào đường dẫn, việc đổi tên có thể tạo bản ghi mới trong khi dữ liệu cũ vẫn còn.

Với nguồn không có ID ổn định, cần tạo khóa nội bộ từ định danh hệ thống nguồn và một khóa logic đã được xác định. Hash đường dẫn có thể dùng làm một phần khóa vị trí, nhưng không nên mặc định đường dẫn là danh tính lâu dài của tài liệu.

## 4. Phát hiện tài liệu mới

Một tài liệu được xem là mới khi hệ thống nguồn trả về một ID chưa có trong sổ đăng ký đồng bộ, hoặc một lần quét đầy đủ xác nhận nguồn tồn tại nhưng chưa có bản ghi tương ứng.

Quy trình nạp mới:

1. Nhận diện `sourceId` và xác thực quyền đọc nguồn.
2. Lấy nội dung cùng version, ETag hoặc metadata nguồn nếu có.
3. Tạo content hash và metadata fingerprint.
4. Ghi nhận một ingestion job với ID ổn định.
5. Trích xuất, chuẩn hóa, chia chunk và gắn metadata nguồn.
6. Tạo embedding và ghi chunk vào vùng chỉ mục dành cho phiên bản mới.
7. Kiểm tra kết quả, sau đó đánh dấu phiên bản đã lập chỉ mục thành công.

Nếu cùng một event tạo mới được gửi nhiều lần, job phải idempotent. Có thể dùng khóa duy nhất như `(sourceId, sourceVersion, pipelineVersion, embeddingModel)` để nhận diện lần xử lý tương đương. Trước khi tạo thêm dữ liệu, kiểm tra trạng thái job hoặc sử dụng thao tác upsert theo ID chunk.

## 5. Phát hiện tài liệu sửa đổi

Không phải cứ `lastModified` thay đổi là nội dung văn bản chắc chắn cần tạo embedding lại. Ngược lại, timestamp không đổi cũng không bảo đảm nội dung không đổi nếu hệ thống nguồn không cập nhật timestamp đúng cách. Nên kết hợp nhiều tín hiệu và xác định rõ độ tin cậy của từng tín hiệu.

### 5.1. Version hoặc revision từ hệ thống nguồn

Nếu nguồn cung cấp version tăng đơn điệu, revision ID hoặc sequence number, đây thường là tín hiệu tốt để phát hiện thay đổi. Version cho biết nguồn đã phát hành một revision khác, nhưng ứng dụng vẫn cần quyết định thay đổi đó ảnh hưởng đến text, metadata, quyền hay chỉ trạng thái.

Ví dụ:

```text
policy-042: version v3 -> v4
```

Khi version thay đổi, ứng dụng lấy bản mới và so sánh hash nội dung cùng metadata cần lập chỉ mục. Không giả định version mới luôn đồng nghĩa nội dung text khác; có thể chỉ có metadata hoặc trạng thái hiệu lực thay đổi.

### 5.2. ETag và conditional request

HTTP server có thể cung cấp `ETag` như một validator đại diện cho phiên bản của resource. Ứng dụng lưu ETag sau lần tải thành công và gửi lại trong `If-None-Match` ở lần kiểm tra tiếp theo. Nếu resource không thay đổi theo validator, server có thể trả `304 Not Modified` để tránh tải toàn bộ body.

```http
GET /documents/policy-042 HTTP/1.1
If-None-Match: "a1b2c3"
```

Kết quả `304 Not Modified` cho biết representation tương ứng chưa thay đổi theo validator. ETag có thể là hash nội dung, nhưng không phải mọi server đều định nghĩa ETag như content hash; không tự diễn giải cấu trúc hoặc so sánh ETag giữa các nguồn khác nhau.

### 5.3. Last-Modified và If-Modified-Since

Một số HTTP source cung cấp `Last-Modified`. Client có thể gửi `If-Modified-Since` để yêu cầu server chỉ trả nội dung khi resource đã thay đổi kể từ thời điểm đã lưu.

Timestamp có thể có độ phân giải hạn chế, sai lệch đồng hồ hoặc không được cập nhật đúng. Vì vậy, `Last-Modified` hữu ích cho polling tiết kiệm băng thông nhưng không nên là bằng chứng duy nhất cho tính toàn vẹn của nội dung.

### 5.4. Content hash

Content hash được tính từ byte hoặc nội dung sau một bước chuẩn hóa đã xác định. Nếu hash khác nhau, nội dung đầu vào của phép hash đã thay đổi. Ví dụ dùng SHA-256:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(String text) throws NoSuchAlgorithmException {
    byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(text.getBytes(StandardCharsets.UTF_8));
    return HexFormat.of().formatHex(digest);
}
```

Hash từ byte gốc phát hiện mọi thay đổi byte, kể cả metadata nhúng hoặc newline. Hash từ văn bản chuẩn hóa chỉ phát hiện thay đổi trong representation sau chuẩn hóa. Hai cách phục vụ mục đích khác nhau; cần ghi rõ hash được tính trên lớp dữ liệu nào.

Không nên chỉ hash nội dung text nếu metadata ảnh hưởng đến kết quả truy xuất hoặc quyền. Có thể tính thêm `metadataHash` từ các trường được chọn như title, source URI, ACL, tenant, classification, trạng thái hiệu lực và các thuộc tính hiển thị nguồn.

## 6. Phân biệt thay đổi nội dung với thay đổi metadata

Một tài liệu có nhiều thuộc tính. Mỗi thuộc tính có thể tác động đến một phần khác nhau của chỉ mục.

| Loại thay đổi | Ví dụ | Hành động gợi ý |
|---|---|---|
| Nội dung text | Sửa điều khoản trong PDF | Trích xuất và tạo lại chunk/embedding liên quan |
| Cấu trúc hoặc parser | Parser mới đọc được bảng trước đây bị bỏ sót | Trích xuất và lập chỉ mục lại theo pipeline version mới |
| Chunker | Đổi kích thước chunk hoặc chiến lược overlap | Tạo lại chunk và embedding cho tài liệu thuộc phạm vi thay đổi |
| Embedding model | Chuyển sang model hoặc dimension khác | Re-embed và re-index theo namespace/collection tương thích |
| Tiêu đề hoặc URI | Đổi tên hiển thị hoặc di chuyển vị trí | Cập nhật metadata hoặc tham chiếu nguồn; không nhất thiết embed lại text |
| ACL hoặc tenant | Tài liệu chuyển sang nhóm giới hạn | Cập nhật quyền và lọc truy xuất ngay; xác minh không còn truy cập qua metadata cũ |
| Trạng thái hiệu lực | Chính sách hết hiệu lực | Cập nhật trạng thái để loại khỏi truy xuất hiện hành |

Để phân loại thay đổi, có thể duy trì các fingerprint riêng:

- `contentHash`: nội dung đã trích xuất và chuẩn hóa.
- `retrievalMetadataHash`: các metadata dùng để lọc, xếp hạng hoặc hiển thị.
- `accessPolicyHash`: thông tin tenant, ACL và classification.
- `pipelineFingerprint`: phiên bản parser, chunker, cấu hình embedding và các quy tắc chuyển đổi.

Khi chỉ `accessPolicyHash` thay đổi, ứng dụng phải ưu tiên cập nhật quyền. Không cần tạo embedding mới nếu text và model không đổi, nhưng không được trì hoãn việc cập nhật ACL chỉ vì job embedding chưa chạy.

## 7. Phát hiện tài liệu bị xóa

Xóa là thay đổi cần xử lý cẩn thận vì nó có thể khiến dữ liệu không còn được phép sử dụng tiếp tục xuất hiện trong câu trả lời. Có hai nguồn tín hiệu thường gặp:

1. **Delete event hoặc tombstone:** hệ thống nguồn gửi thông báo rõ ràng rằng `sourceId` đã bị xóa hoặc thu hồi.
2. **Đối soát danh sách:** ứng dụng quét toàn bộ tập nguồn có thẩm quyền, so sánh với sổ đăng ký và phát hiện ID đã biến mất.

Không nên coi một lần truy vấn nguồn bị lỗi, timeout, thiếu quyền hoặc trả về danh sách chưa hoàn chỉnh là bằng chứng tài liệu đã bị xóa. Chỉ đánh dấu xóa khi có tín hiệu có thẩm quyền hoặc một lần đối soát đầy đủ đã xác nhận theo chính sách.

### 7.1. Tombstone

Tombstone là bản ghi cho biết một tài liệu đã bị xóa hoặc ngừng sử dụng. Thay vì xóa ngay mọi dấu vết quản lý, ứng dụng ghi lại sự kiện xóa với ID nguồn, version hoặc sequence, thời điểm và trạng thái xử lý.

Ví dụ:

```json
{
  "sourceId": "policy-042",
  "eventType": "DELETED",
  "sourceVersion": "v5",
  "eventSequence": 105,
  "occurredAt": "2026-10-12T09:15:00Z"
}
```

Tombstone giúp xử lý event trùng, ngăn một event cập nhật cũ khôi phục dữ liệu đã xóa và hỗ trợ retry xóa các chunk còn sót. Thời gian lưu tombstone cần phù hợp với thời gian có thể nhận event trễ và yêu cầu kiểm toán.

### 7.2. Xóa dữ liệu dẫn xuất

Khi xác nhận xóa, ứng dụng cần xác định toàn bộ dữ liệu thuộc `sourceId` và các version của nó:

- Chunk và vector trong vector store.
- Bản trích xuất hoặc cache nội dung.
- Tài liệu trong chỉ mục từ khóa hoặc search engine khác.
- Bản sao ở các collection, namespace hoặc môi trường thử nghiệm theo phạm vi chính sách.
- Cache câu trả lời hoặc cache retrieval có thể chứa nội dung đã xóa.
- Log và trace chứa nội dung nguồn, theo chính sách lưu giữ dữ liệu.

Nếu vector store hỗ trợ xóa theo ID, lưu danh sách ID chunk đã tạo cho mỗi version sẽ giúp xóa chính xác. Nếu xóa theo metadata filter, phải xác nhận filter khớp đúng tài liệu và tenant. Không dùng một filter rộng có thể xóa nhầm dữ liệu của nguồn khác.

Trong Spring AI, `VectorStore` có các thao tác xóa theo ID hoặc filter tùy API và implementation. Cần kiểm tra khả năng của vector store cụ thể, đặc biệt khi xóa theo metadata hoặc khi dữ liệu được lưu ở nhiều collection. Xóa record trong một vector store không tự xóa bản gốc trong object storage hoặc cache của ứng dụng.

## 8. Polling, event-driven và đối soát định kỳ

Có ba cách phổ biến để phát hiện thay đổi. Hệ thống thực tế thường kết hợp chúng.

| Cơ chế | Cách hoạt động | Ưu điểm | Hạn chế |
|---|---|---|---|
| Polling | Định kỳ hỏi nguồn về danh sách, version hoặc validator | Dễ triển khai với nguồn không có webhook | Có độ trễ phát hiện, tốn request và cần phân trang/đối soát |
| Change event | Nguồn gửi webhook, message hoặc notification khi thay đổi | Phát hiện nhanh, giảm việc quét toàn bộ | Event có thể trùng, trễ, sai thứ tự hoặc bị mất |
| Reconciliation | Định kỳ so sánh trạng thái nguồn với trạng thái đã lập chỉ mục | Phát hiện sai lệch do event bị mất hoặc job lỗi | Có thể tốn thời gian với kho lớn; cần snapshot hoặc cursor đáng tin cậy |

### 8.1. Polling theo cursor hoặc thời gian

Nếu nguồn hỗ trợ API liệt kê thay đổi từ một cursor hoặc timestamp, ứng dụng lưu checkpoint sau khi xử lý thành công. Lần chạy tiếp theo tiếp tục từ checkpoint đó.

```text
checkpoint = loadCheckpoint(source)
changes = source.listChangesSince(checkpoint)

for change in changes:
    processIdempotently(change)
    persistProcessedPosition(change.position)

commitCheckpoint(changes.lastPosition)
```

Không cập nhật checkpoint trước khi các thay đổi tương ứng được lưu bền vững hoặc có thể khôi phục. Nếu job dừng giữa chừng, checkpoint sớm có thể khiến những event chưa xử lý bị bỏ qua.

Với nguồn chỉ hỗ trợ listing, cần xử lý pagination nhất quán. Snapshot có thể thay đổi trong lúc quét; nên dùng cursor/snapshot token của nguồn nếu có. Chỉ kết luận tài liệu bị xóa sau khi hoàn thành toàn bộ lần quét hợp lệ.

### 8.2. Change event và webhook

Event nên chứa ID nguồn, loại thay đổi, version hoặc sequence, thời điểm phát sinh và thông tin định vị cần thiết. Tránh gửi toàn bộ nội dung tài liệu qua event nếu chỉ cần thông báo để worker tải phiên bản mới.

Webhook cần xác thực chữ ký hoặc cơ chế xác thực của nguồn, giới hạn kích thước, chống replay và ghi nhận event ID để khử trùng lặp. Khi nhận event, thường nên ghi vào hàng đợi bền vững rồi trả xác nhận nhanh; worker nền mới thực hiện tải, parse, embedding và cập nhật vector store.

### 8.3. Reconciliation

Đối soát định kỳ là lớp kiểm tra độc lập với event. Nó có thể phát hiện:

- Nguồn đã thay đổi nhưng webhook bị mất.
- Job ingest thất bại sau khi nguồn đã phát hành version mới.
- Chunk cũ còn sót sau lần cập nhật hoặc xóa không hoàn tất.
- Metadata quyền trong vector store khác với chính sách nguồn.
- Tài liệu có trong sổ đăng ký nhưng không còn tồn tại ở nguồn có thẩm quyền.

Reconciliation cần có báo cáo số lượng nguồn, version, chunk và trạng thái; các chênh lệch nên được đưa vào queue xử lý thay vì sửa hàng loạt không có kiểm soát.

## 9. Quy trình đồng bộ có thể chạy lại an toàn

Một quy trình đồng bộ cần chịu được việc worker bị restart, event đến nhiều lần hoặc một bước hoàn thành còn bước kế tiếp thất bại.

Một state machine đơn giản:

```mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> FETCHING
    FETCHING --> PROCESSING
    PROCESSING --> STAGING
    STAGING --> ACTIVE: kiểm tra thành công
    FETCHING --> RETRY_WAIT: lỗi tạm thời
    PROCESSING --> RETRY_WAIT: lỗi tạm thời
    STAGING --> RETRY_WAIT: lỗi ghi chỉ mục
    RETRY_WAIT --> FETCHING
    DISCOVERED --> DELETING: tombstone
    ACTIVE --> DELETING: nguồn bị xóa
    DELETING --> DELETED: xác minh xóa
    ACTIVE --> DISCOVERED: phát hiện version mới
```

Các bước cho một tài liệu sửa đổi:

1. **Discover:** nhận event hoặc kết quả polling, xác định `sourceId` và version mới.
2. **Fetch:** tải đúng representation của version đó; kiểm tra validator và quyền đọc.
3. **Fingerprint:** tính hash nội dung, metadata và pipeline configuration cần thiết.
4. **Decide:** phân loại thay đổi để quyết định chỉ cập nhật metadata hay phải trích xuất, chunk và embedding lại.
5. **Process:** tạo nội dung dẫn xuất và kiểm tra chất lượng.
6. **Stage:** ghi chunk mới vào vùng chỉ mục chưa được truy xuất công khai hoặc namespace/version mới.
7. **Validate:** xác nhận số chunk, metadata, embedding dimension và truy xuất thử.
8. **Activate:** chuyển trạng thái version mới thành hiện hành theo cơ chế nguyên tử hoặc có kiểm soát.
9. **Retire:** xóa hoặc vô hiệu hóa chunk cũ khi version mới đã sẵn sàng và chính sách cho phép.
10. **Record:** cập nhật checkpoint, trạng thái job và audit record.

Không nên xóa toàn bộ chunk cũ trước khi phiên bản mới đã được xử lý thành công nếu hệ thống cần duy trì khả năng truy xuất liên tục. Với yêu cầu xóa khẩn cấp hoặc thu hồi quyền, ưu tiên vô hiệu hóa truy cập ngay; quy trình tái tạo chỉ mục có thể tiếp tục sau.

## 10. Xử lý event trùng và sai thứ tự

Message broker và webhook thường có thể gửi lại event. Event cũng có thể đến sai thứ tự: thông báo `MODIFIED v4` có thể đến sau `DELETED v5`. Nếu worker chỉ xử lý theo thời điểm nhận, dữ liệu cũ có thể được kích hoạt trở lại.

Một số biện pháp:

- Dùng event ID hoặc idempotency key để khử trùng lặp.
- So sánh `sourceVersion` hoặc `eventSequence` với trạng thái đã xử lý.
- Chỉ áp dụng event có version mới hơn theo quy tắc của nguồn.
- Giữ tombstone để từ chối event cũ hơn có thể khôi phục tài liệu đã xóa.
- Dùng compare-and-set hoặc transaction khi cập nhật trạng thái hiện hành.
- Nếu nguồn không có sequence đáng tin cậy, fetch lại trạng thái mới nhất từ nguồn trước khi activate.

Ví dụ:

```text
Đã xử lý: MODIFIED v4
Event đến: DELETED v5
Event đến muộn: MODIFIED v4

Kết quả mong muốn:
    trạng thái vẫn là DELETED v5
    event MODIFIED v4 được ghi nhận là stale và không activate
```

Không nên dùng timestamp nhận event làm thứ tự duy nhất. Đồng hồ giữa hệ thống có thể lệch, event có thể bị queue giữ lâu và một tài liệu có thể được sửa nhiều lần trong thời gian ngắn.

## 11. Đồng bộ với Spring AI `Document` và `VectorStore`

Spring AI cung cấp các abstraction để ứng dụng thao tác với `Document` và `VectorStore`. Phần phát hiện thay đổi thường thuộc service ingest hoặc lớp tích hợp với hệ thống nguồn; `VectorStore` đảm nhiệm lưu, tìm và xóa các bản ghi vector theo khả năng của implementation.

Một `Document` trong chỉ mục nên giữ metadata truy ngược:

```java
Map<String, Object> metadata = new HashMap<>();
metadata.put("sourceId", "policy-042");
metadata.put("sourceVersion", "v4");
metadata.put("chunkId", "policy-042:v4:chunk:0001");
metadata.put("pipelineVersion", "ingestion-v3");
metadata.put("isCurrent", true);

Document chunk = Document.builder()
    .id("policy-042:v4:chunk:0001")
    .text("Nội dung chunk đã được trích xuất và chuẩn hóa...")
    .metadata(metadata)
    .build();

vectorStore.add(List.of(chunk));
```

Ví dụ minh họa metadata và thao tác thêm; API cụ thể, kiểu metadata filter và khả năng upsert phụ thuộc phiên bản Spring AI cùng vector store được chọn.

Khi thay thế phiên bản, ứng dụng cần một cách xác định tập ID chunk cũ. Có thể lưu danh sách ID trong bảng quản lý ingest, hoặc dùng metadata filter nếu vector store hỗ trợ biểu thức lọc chính xác. Ví dụ về thao tác xóa theo ID trong những implementation hỗ trợ:

```java
vectorStore.delete(oldChunkIds);
```

Không nên giả định mọi vector store có cùng semantics khi xóa, cập nhật hoặc filter. Cần kiểm tra implementation cụ thể, đặc biệt nếu thao tác xóa bất đồng bộ hoặc eventual consistency. Sau xóa, nên kiểm tra lại rằng chunk cũ không còn được truy xuất.

Một chiến lược an toàn là dùng collection/namespace hoặc version field riêng cho mỗi đợt index. Khi tất cả chunk mới đã được nạp và kiểm tra, ứng dụng chuyển pointer hoặc trạng thái active sang version mới. Cách activate phụ thuộc kiến trúc; không phải vector store nào cũng hỗ trợ alias hoặc transaction nhiều bản ghi.

## 12. Thay đổi quyền truy cập cũng là thay đổi cần đồng bộ

Một tài liệu có thể không thay đổi text nhưng quyền truy cập thay đổi. Ví dụ, một quy trình trước đây mọi nhân viên đều xem được nay chỉ dành cho bộ phận nhân sự. Nếu metadata ACL trong vector store vẫn giữ giá trị cũ, người dùng có thể truy xuất chunk mà họ không còn quyền đọc.

Khi nhận thay đổi ACL:

1. Cập nhật trạng thái quyền trong hệ thống quản lý tài liệu.
2. Cập nhật hoặc vô hiệu hóa metadata quyền trên toàn bộ chunk của tài liệu.
3. Bảo đảm truy vấn mới áp dụng bộ lọc từ nguồn quyền đáng tin cậy.
4. Xóa cache retrieval và cache câu trả lời liên quan nếu chúng có thể chứa dữ liệu đã bị hạn chế.
5. Kiểm tra bằng danh tính thuộc nhóm được phép và nhóm không được phép.

Đối với thu hồi quyền khẩn cấp, nên có cơ chế deny hoặc block theo `sourceId` ở lớp truy xuất trong khi metadata của toàn bộ chunk đang được cập nhật. Điều này giảm khoảng thời gian dữ liệu cũ còn khả năng được trả về.

Không giao việc quyết định quyền cho LLM. Nội dung được truy xuất chỉ là dữ liệu tham khảo; quyền phải được thực thi ở backend trước khi chunk được đưa vào context.

## 13. Đối soát và kiểm tra tính đầy đủ

Một lần đồng bộ được đánh dấu thành công khi trạng thái nguồn và chỉ mục đã đạt điều kiện nhất quán do hệ thống quy định. Chỉ kiểm tra rằng `VectorStore.add` không ném exception là chưa đủ.

Các kiểm tra nên có:

- Số chunk dự kiến và số chunk thực tế đã lưu.
- ID chunk không trùng và tất cả đều liên kết đúng `sourceId`, version.
- Metadata nguồn, vị trí, tenant và ACL đầy đủ.
- Embedding có đúng dimension và được tạo bởi model đã cấu hình.
- Truy xuất thử trả về chunk mới theo câu hỏi đại diện.
- Chunk của version cũ không còn xuất hiện trong truy xuất hiện hành.
- Tài liệu bị xóa không còn vector hoặc cache trong phạm vi cần xóa.
- Checkpoint chỉ tiến lên sau khi công việc tương ứng đã được ghi nhận bền vững.

Nên định kỳ so sánh danh sách nguồn hiện tại với bảng quản lý ingest, và so sánh ID chunk được quản lý với các ID trong vector store nếu hạ tầng hỗ trợ. Chênh lệch cần được đưa vào hàng đợi sửa chữa, có audit log và có giới hạn tốc độ để tránh tạo một đợt re-index ngoài dự kiến.

## 14. Quan sát pipeline và xử lý lỗi

Để theo dõi quá trình đồng bộ, nên ghi nhận:

| Chỉ số | Ý nghĩa |
|---|---|
| Sources discovered | Số nguồn được phát hiện trong khoảng thời gian |
| New / modified / deleted | Số nguồn theo từng loại thay đổi |
| Unchanged ratio | Tỷ lệ nguồn không cần xử lý lại |
| Ingestion lag | Thời gian từ khi nguồn thay đổi đến khi chỉ mục được activate |
| Processing duration | Thời gian fetch, parse, chunk, embed và write |
| Failed jobs / retries | Số job lỗi và số lần thử lại |
| Orphan chunks | Chunk không còn nguồn quản lý tương ứng |
| Stale versions | Chunk thuộc version không còn hiện hành |
| Deletion completion time | Thời gian từ tombstone đến khi xóa được xác minh |
| ACL propagation lag | Độ trễ cập nhật quyền từ nguồn xuống chỉ mục |

Các lỗi như timeout, lỗi mạng, rate limit hoặc lỗi vector store tạm thời có thể retry có giới hạn. Lỗi parse, charset, schema hoặc quyền truy cập cần phân loại riêng để sửa nguyên nhân. Không đánh dấu nguồn đã xóa chỉ vì không tải được nó trong một lần fetch.

Log và trace nên có `sourceId`, version, event ID, job ID, pipeline version, số chunk và mã lỗi. Hạn chế ghi toàn bộ nội dung tài liệu hoặc thông tin cá nhân vào log. Bảo vệ checkpoint, tombstone và bảng trạng thái vì chúng quyết định dữ liệu nào được đưa vào chỉ mục.

## 15. Ví dụ xuyên suốt: cập nhật chính sách nghỉ phép

Giả sử hệ thống lưu chính sách nghỉ phép `leave-policy` và vector store hiện chứa các chunk của version `v3`.

**Tài liệu được sửa đổi:**

1. Nguồn phát event `MODIFIED` với version `v4`.
2. Worker kiểm tra event ID và version; event đã xử lý thì bỏ qua.
3. Worker tải nội dung `v4`, tính hash và phát hiện text thay đổi.
4. Pipeline trích xuất, chuẩn hóa, chunk và tạo embedding cho `v4`.
5. Các chunk mới được ghi vào vùng staging với `sourceVersion=v4`.
6. Hệ thống kiểm tra số chunk, metadata, quyền và truy xuất mẫu.
7. Chuyển `v4` thành phiên bản hiện hành; `v3` bị loại khỏi truy xuất và được xóa theo chính sách.
8. Ghi trạng thái `SUCCEEDED` cùng checkpoint.

**Tài liệu bị xóa:**

1. Nguồn gửi tombstone `DELETED` cho `leave-policy` ở sequence mới hơn.
2. Worker ghi tombstone và ngăn event `MODIFIED v3` đến muộn activate lại tài liệu.
3. Lớp truy xuất chặn `sourceId=leave-policy` ngay theo chính sách thu hồi.
4. Worker xóa toàn bộ chunk và cache liên quan đến các version.
5. Reconciliation xác nhận không còn chunk có thể truy xuất và đánh dấu `DELETED`.

Nếu bước xóa vector store gặp lỗi tạm thời, tombstone vẫn giữ trạng thái chặn truy xuất và job xóa được retry. Nhờ vậy, tài liệu không quay trở lại chỉ vì một thao tác cleanup chưa hoàn tất.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Chỉ cần thêm tài liệu mới vào vector store | Phải phát hiện sửa đổi và xóa để tránh nội dung cũ hoặc đã thu hồi |
| Timestamp thay đổi luôn có nghĩa text thay đổi | Có thể chỉ thay metadata; cần fingerprint theo lớp dữ liệu |
| Timestamp không đổi nghĩa là nội dung không đổi | Nguồn có thể không cập nhật timestamp đúng; hash hoặc version có thể cần thiết |
| ETag luôn là content hash | ETag là validator theo semantics của server; không tự giả định cách tạo |
| Không thấy tài liệu trong một lần listing là đã xóa | Listing có thể lỗi, phân trang chưa hết hoặc thiếu quyền; cần xác nhận bằng snapshot/đối soát đầy đủ |
| Event chỉ đến một lần và đúng thứ tự | Event có thể trùng, trễ hoặc sai thứ tự; cần idempotency và version/sequence |
| Xóa tài liệu gốc tự xóa embedding | Dữ liệu dẫn xuất cần được xóa hoặc vô hiệu hóa riêng |
| Chỉ text thay đổi mới cần cập nhật index | ACL, tenant, trạng thái hiệu lực, parser hoặc embedding model cũng có thể yêu cầu đồng bộ |
| Job ingest thành công khi vector store nhận lệnh add | Cần xác minh đủ chunk, metadata, version và khả năng truy xuất |

## 17. Checklist triển khai đồng bộ tài liệu

- [ ] Có ID ổn định cho từng tài liệu nguồn.
- [ ] Lưu version, ETag hoặc validator phù hợp với khả năng của nguồn.
- [ ] Có content hash và fingerprint cho metadata/pipeline khi cần.
- [ ] Phân loại rõ `NEW`, `UNCHANGED`, `MODIFIED`, `DELETED` và `ACCESS_CHANGED`.
- [ ] Kết hợp event hoặc polling với reconciliation định kỳ.
- [ ] Xác nhận đầy đủ trước khi kết luận tài liệu đã bị xóa.
- [ ] Có tombstone và cơ chế chống event cũ khôi phục tài liệu.
- [ ] Job ingest idempotent, có checkpoint và trạng thái bền vững.
- [ ] Chunk ID gắn với source ID và version.
- [ ] Phiên bản mới được kiểm tra trước khi activate; version cũ được retire theo chính sách.
- [ ] Xóa chunk, vector, cache và bản sao dẫn xuất theo đúng phạm vi.
- [ ] Thay đổi ACL được lan truyền kịp thời và kiểm tra ở backend.
- [ ] Có đối soát orphan chunk, stale version và trạng thái xóa.
- [ ] Theo dõi ingestion lag, retry, deletion completion và ACL propagation.

Phát hiện tài liệu mới, sửa đổi hoặc bị xóa là một phần thiết yếu của vận hành RAG liên tục. Hãy dùng ID nguồn ổn định, version hoặc validator, content hash và metadata fingerprint để xác định đúng phạm vi thay đổi; kết hợp event, polling và reconciliation; xử lý job theo cách idempotent; đồng thời dùng tombstone để bảo vệ trạng thái xóa. Khi tích hợp Spring AI `Document` và `VectorStore`, mỗi chunk cần truy ngược được về nguồn và version để ứng dụng cập nhật, thu hồi, phân quyền và kiểm chứng chỉ mục một cách đáng tin cậy.
