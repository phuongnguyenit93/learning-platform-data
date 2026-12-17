# Cập nhật chỉ mục khi đổi quyền hoặc xóa tài liệu và kiểm tra bản cũ không còn được truy xuất

## Mục tiêu học tập

Hệ thống Retrieval-Augmented Generation (RAG) có thể tìm được đoạn văn rất đúng câu hỏi nhưng **không còn được phép trả đoạn đó cho người hỏi**. Chẳng hạn, một người từng có quyền đọc tài liệu nội bộ, sau đó bị thu hồi quyền, trong khi vector index và bộ nhớ đệm vẫn giữ những đoạn đã lập chỉ mục trước đó. Nếu chỉ cập nhật quyền bằng một job chạy định kỳ, người dùng có thể nhận trích dẫn hoặc câu trả lời từ tài liệu họ không còn được truy cập.

Trong chương **Dữ liệu cho ML và RAG** của module **DATA_ENGINEERING**, kiến trúc dữ liệu không kết thúc ở bước ingest, biến đổi bằng Spark/dbt hay lưu trong lakehouse. Nó còn phải bảo đảm **quyền truy cập, phiên bản và trạng thái xóa tại thời điểm phục vụ**. Bài học này tập trung vào đồng bộ chỉ mục tìm kiếm khi nguồn đổi quyền hoặc bị xóa, và chứng minh rằng bản cũ không thể xuất hiện lại qua truy vấn, cache hay sự kiện cập nhật đến trễ.

Sau bài học, người học có thể:

1. Phân biệt **ngăn truy cập ngay** với **đồng bộ metadata quyền** và **dọn dữ liệu vật lý khỏi chỉ mục**.
2. Thiết kế đường đồng bộ tài liệu, chunk, embedding, ACL và trạng thái xóa từ nguồn qua batch/CDC đến RAG index.
3. Đặt **authorization tại thời điểm đọc** để không phục vụ kết quả dựa vào ACL stale, kể cả khi cache đã có câu trả lời.
4. Quản lý phiên bản tài liệu, thay thế nguyên bộ chunk, tombstone và event ordering để chặn bản cũ “sống lại”.
5. Lập bộ kiểm thử có tài khoản và mốc thời gian, ghi audit log cho từng truy vấn và đo độ trễ đồng bộ.
6. Triển khai quy trình DataOps có retry, đối soát, monitoring, runbook và cổng xác minh trước khi công bố index đã sẵn sàng.

## 1. Chỉ mục tìm kiếm không phải nguồn chân lý của quyền truy cập

Trong RAG, một tài liệu gốc được chia thành nhiều **chunk** và nhúng thành vector để tìm kiếm. Hệ thống cũng thường lưu source ID, version, loại tài liệu, metadata quyền và nội dung văn bản cho trích dẫn. Tuy nhiên, **quyền tại nguồn có thể thay đổi nhanh hơn tốc độ đồng bộ vector index**.

Ví dụ luồng:

```mermaid
flowchart LR
    S["Nguồn tài liệu + quyền truy cập"] --> C["CDC / outbox / ingest"]
    C --> P["Parse, chunk, embedding"]
    P --> I["Search / vector index"]
    S --> A["Nguồn kiểm tra quyền hiện hành"]
    U["User A/B + câu hỏi"] --> R["Retrieval API"]
    R --> I
    R --> A
    R --> F{"Chỉ giữ chunk đúng quyền,<br/>phiên bản và trạng thái"}
    I --> F
    A --> F
    F --> L["LLM context + citation"]
    L --> O["Kết quả được kiểm soát"]
```

**Luồng xử lý đúng:** công cụ tìm kiếm đưa ra *ứng viên* có thể liên quan; dịch vụ phục vụ kiểm tra quyền và trạng thái hiện hành trước khi đưa bất kỳ đoạn hoặc trích dẫn nào vào LLM context hay phản hồi. Không được coi việc vector index trả về một chunk là bằng chứng được phép đọc chunk ấy.

Ba nguồn thông tin có vai trò khác nhau:

| Thành phần | Trả lời câu hỏi | Có phải nguồn thẩm quyền? |
| --- | --- | --- |
| Tài liệu gốc/document store | Nội dung nào hiện hành, tài liệu có bị xóa không? | **Có**, theo hợp đồng sở hữu dữ liệu |
| ACL/IAM/authorization service | Principal A/B có được đọc D7 tại thời điểm truy vấn không? | **Có**, nếu được thiết kế là điểm quyết định quyền đáng tin cậy |
| Vector/keyword index | Chunk nào có thể liên quan đến câu hỏi? | **Không**; kết quả thường nhất quán sau một khoảng trễ |
| Cache retrieval/answer | Có thể tái sử dụng kết quả nào để giảm latency? | **Không**; cache phải chịu cùng quy tắc kiểm tra quyền |

Trong hệ thống thực tế, ACL có thể nằm trong nguồn tài liệu, dịch vụ quyền riêng, hoặc chính sách theo tenant/nhóm. Điều kiện tối thiểu là **quyết định phục vụ không được dựa vào bản quyền đã hết hiệu lực**. Nếu chỉ có index sao chép ACL không đồng bộ ngay, không thể hứa “thu hồi quyền có hiệu lực tức thời”.

## 2. Phân biệt ba mốc xử lý khi quyền hoặc tài liệu thay đổi

Một lần thu hồi hoặc xóa thường gồm:

1. **Thay đổi có hiệu lực tại nguồn:** ACL bị sửa, phiên bản mới được công bố hoặc tài liệu bị đánh dấu xóa.
2. **Ngăn đọc:** API không trả đoạn, snippet, citation hoặc câu trả lời từ nội dung không được phép; các cache cũng không được bypass chính sách.
3. **Đồng bộ và dọn chỉ mục:** cập nhật filter metadata, hủy active version cũ, xóa chunk/embedding hoặc tài nguyên phái sinh theo chính sách vòng đời.

Các mốc này có thể **không trùng nhau**. Nếu nguồn thu hồi quyền lúc 10:05, index quyền hoàn tất đồng bộ lúc 10:08, hệ thống vẫn phải chặn người bị thu hồi **ngay từ 10:05**. Độ trễ đồng bộ quyền khi đó là **3 phút**, nhưng thời gian cho phép đọc trái quyền sau khi thu hồi phải là **0 theo yêu cầu nghiệp vụ**.

Tương tự, nguồn xóa tài liệu lúc 10:15, xóa vật lý chunk khỏi index xong lúc 10:19: độ trễ dọn index là **4 phút**, nhưng **không được có kết quả phục vụ D7 sau 10:15**.

**Phân biệt ngữ nghĩa đo lường:** không nên dùng chỉ số `index_delete_lag` làm đại diện cho độ an toàn truy cập. Có thể dọn index chậm nhưng vẫn chặn đọc đúng ngay tại serving; ngược lại, index xóa nhanh mà answer cache vẫn trả câu trả lời cũ thì hệ thống vẫn không an toàn.

## 3. Mô hình dữ liệu cho tài liệu, chunk và quyền

Một hệ thống có thể lưu metadata khái niệm như sau:

| Thực thể | Trường tối thiểu | Mục đích |
| --- | --- | --- |
| `source_document` | `source_id`, `active_version`, `source_revision`, `is_deleted`, `updated_at` | Xác định tài liệu/version đang có hiệu lực |
| `source_acl` | `source_id`, `principal_or_group`, `permission`, `acl_revision` | Quyết định quyền theo nguồn đáng tin cậy |
| `index_chunk` | `source_id`, `document_version`, `chunk_id`, `chunk_text_ref`, `embedding_ref`, `index_generation` | Tìm kiếm và chỉ trả chunk thuộc version hợp lệ |
| `change_event` | `event_id`, `source_id`, `source_revision`, `event_type`, `event_time` | Đồng bộ và chống xử lý trùng/cũ |
| `tombstone` | `source_id`, `delete_revision`, `deleted_at`, `retention_policy` | Ngăn cập nhật cũ tái tạo tài liệu |
| `query_audit` | `query_id`, `principal`, `read_at`, `source_id`, `authorized`, `served_version`, `valid_chunk_count` | Chứng minh quyền và phiên bản tại lúc đọc |

Tùy nền tảng, lưu các thực thể trong database, catalog, topic, document store hoặc API khác nhau. **Không bắt buộc tất cả cùng nằm trong một bảng SQL.** Trường `source_revision` phải có quy tắc tăng có thứ tự đáng tin cậy theo mỗi tài liệu (ví dụ transaction sequence hoặc revision do nguồn cấp), không được chỉ dùng đồng hồ của worker để quyết định sự kiện mới/cũ vì message có thể đến sai thứ tự.

### 3.1. Khóa của chunk và vòng đời version

Một convention minh họa cho ID là:

```text
source_id = D7
document_version = 1
chunk_id = D7:v1:chunk-1
chunk_id = D7:v1:chunk-2

Khi phát hành v2:
source_id = D7
document_version = 2
chunk_id = D7:v2:<chunk-key>
```

Trong dữ kiện bài thực hành, **D7 phiên bản 1 có đúng hai chunk**. Số chunk của phiên bản 2 **không được cung cấp**; hãy đọc và ghi nhận số thực tế sau khi v2 được index, không tự suy ra v2 cũng có hai chunk. Chuỗi tên ID phía trên chỉ là quy ước minh họa, không phải ID thực tế được cấp từ hệ thống.

Mỗi chunk phải giữ liên kết bất biến về `source_id` và `document_version`. Nếu chỉ dùng `source_id=D7` mà không ghi version, lúc thay thế tài liệu rất khó biết đoạn nào từ bản cũ cần vô hiệu hóa.

### 3.2. ACL có thể khác giữa tài liệu và chunk

Nếu quyền được khai báo ở mức tài liệu, mọi chunk kế thừa quyền của tài liệu trong phạm vi chính sách ấy. Với tài liệu chứa nhiều phần nhạy cảm khác nhau, quyền có thể phải xét ở mức từng chunk hoặc vùng nội dung. Khi có **deny rõ ràng**, cần biết nguyên tắc ưu tiên deny/allow và cách xử lý group membership, tenant, role hay thời hạn phiên.

Trong tình huống D7, quyền được xét ở **cấp tài liệu D7**: ban đầu A và B đều được đọc, sau đó B bị thu hồi. Không cần tự tạo quyền chi tiết theo từng đoạn để giải bài.

## 4. Bảo vệ tại thời điểm đọc: yêu cầu cốt lõi

### 4.1. Quy trình truy vấn an toàn

```mermaid
flowchart TD
    Q["Người dùng gửi câu hỏi"] --> ID["Xác thực principal / tenant"]
    ID --> SEARCH["Lấy ứng viên từ index"]
    SEARCH --> AUTH["Đọc trạng thái và quyền hiện hành<br/>từ nguồn thẩm quyền"]
    AUTH --> D{"Tài liệu còn tồn tại<br/>và principal được phép?"}
    D -- Không --> EMPTY["Không đưa chunk/citation vào context"]
    D -- Có --> V{"Chunk thuộc đúng<br/>active version?"}
    V -- Không --> EMPTY
    V -- Có --> READY["Tạo tập chunk được phép"]
    READY --> RECHECK["Ràng buộc revision / kiểm tra lại<br/>trước khi phát phản hồi"]
    RECHECK --> OUT["Tạo câu trả lời kèm citation hợp lệ"]
    EMPTY --> DENY["Không có nguồn được phép dùng"]
```

Cần chặn dữ liệu tại **mọi nhánh phát ra ngoài**: danh sách kết quả tìm kiếm, snippet, metadata, URL, tài liệu hiển thị trực tiếp, LLM context, citation, câu trả lời đã cache và kết quả từ bộ công cụ bổ trợ. Không phải chỉ lọc citation sau khi LLM đã đọc nội dung cấm: làm như vậy có thể để lộ thông tin qua phần trả lời tự nhiên.

Pseudocode minh họa:

```python
def retrieve_authorized(principal, question, source_id):
    # Index chỉ đề xuất ứng viên; có thể đang giữ bản/ACL cũ.
    candidates = index.search(question, scope_source=source_id)

    # Phải là phép đọc quyền và trạng thái đủ mới để bảo đảm
    # thu hồi có hiệu lực ngay, KHÔNG phải ACL cache stale.
    state = authority.read_current_document_state(source_id)
    if state is None or state.deleted:
        return []
    if not authority.can_read_now(principal, source_id):
        return []

    allowed = [
        c for c in candidates
        if c.source_id == source_id
        and c.document_version == state.active_version
    ]

    # Trước khi tạo context/trả kết quả, kiểm tra lại sự thay đổi
    # đồng thời hoặc dùng một token/revision ràng buộc quyền.
    if not authority.is_still_authorized(
        principal, source_id, state.active_version
    ):
        return []
    return allowed
```

Đây là **pseudocode**, không phải API có thật của một sản phẩm. Trong triển khai thật:

- Cần bảo vệ khoảng đua (*time-of-check/time-of-use*) giữa kiểm tra quyền và lúc trả kết quả. Có thể dùng version/revision fencing, transaction phù hợp hoặc kiểm tra lại trước phát phản hồi.
- Nếu nguồn thẩm quyền về quyền không khả dụng và không thể chứng minh quyền còn hiệu lực, **fail closed**: không phục vụ tài liệu thay vì dùng quyền cho phép đã cache quá hạn.
- Ngay cả khi ứng viên ở index còn chunk của v1, nếu nguồn công bố active version v2 thì **không được trả v1**.
- Khi nguồn đã xóa, kết quả phải rỗng dù index hoặc cache chưa dọn.

Giải pháp dùng ACL/filter trong index có thể giúp giảm số ứng viên không hợp lệ và chi phí truy vấn, nhưng đó là **tối ưu hóa**, không thay thế quyết định quyền có hiệu lực ngay nếu index cập nhật bất đồng bộ.

### 4.2. Cache là một đường phục vụ cần kiểm soát riêng

Các cache có thể tồn tại ở nhiều tầng:

- **Retrieval cache:** danh sách chunk/metadata từng tìm được cho một câu hỏi.
- **Chunk/content cache:** đoạn văn, bản text đã render hoặc URL trỏ tới nội dung.
- **Answer cache:** câu trả lời LLM cùng trích dẫn được dựng trước đó.
- **Embedding/index cache:** vector và chunk metadata trên node hoặc replica.
- **Ứng dụng/edge/CDN:** dữ liệu trả qua API, trình duyệt, file export.

Nếu dùng cache, key và kiểm tra hợp lệ cần xét ít nhất principal/tenant, source ID, active document version, ACL revision và điều kiện xóa; không được dùng cache chỉ theo câu hỏi để chia sẻ câu trả lời của A cho B. **Đổi cache key vẫn không đủ** nếu giá trị revision lấy từ một nguồn stale: quyền phải được kiểm tra từ nguồn đáng tin cậy theo cơ chế đáp ứng yêu cầu thu hồi ngay.

Khi B mất quyền lúc 10:05, mọi đường retrieval/answer cache phục vụ B phải trả **không chunk, không citation và không nội dung D7**. Khi D7 bị xóa lúc 10:15, A cũng phải bị chặn dù bản trả lời đã được cache từ 10:12.

Không thể “thu hồi lại” nội dung mà một người đã tải về hoặc chụp trước khi quyền bị thu hồi. Mục tiêu ở đây là **không phục vụ lại từ hệ thống sau thời điểm thay đổi**, không hứa xóa bản sao nằm ngoài phạm vi quản lý.

## 5. Đồng bộ index khi thu hồi quyền

### 5.1. Quy trình hai lớp

**Lớp an toàn khi đọc:** ngay khi ACL nguồn thu hồi B, authorization service phải đưa ra quyết định **DENY** cho B. Đây là hàng rào bảo đảm nghiệp vụ tại 10:05; không chờ re-embedding hay đổi metadata index.

**Lớp đồng bộ tối ưu retrieval:** CDC/outbox hoặc event nguồn mang `source_id`, `acl_revision` và thông tin thay đổi quyền đến index worker. Worker cập nhật metadata/filter hoặc tái lập các tài liệu trong index theo cơ chế hỗ trợ. Khi hoàn tất lúc 10:08, index không còn coi B là reader hợp lệ.

Chỉ cập nhật ACL metadata thường **không cần tính lại embedding** nếu nội dung không đổi, nhưng có thể cần reindex tùy sản phẩm tìm kiếm. Trường hợp hệ thống nhúng ACL vào materialized search documents, phải cập nhật những bản sao đang dùng để filter và kiểm tra các replica.

### 5.2. Trình tự sự kiện phù hợp

```mermaid
sequenceDiagram
    participant S as Source / ACL authority
    participant R as Retrieval API
    participant I as Index
    participant B as Principal B
    S->>S: 10:05 revoke B (authoritative)
    S-->>I: Event ACL revision mới (async)
    B->>R: 10:05 hỏi về D7
    R->>I: Search candidates
    I-->>R: Có thể trả chunk v1 từ index cũ
    R->>S: Check read permission ngay lúc truy vấn
    S-->>R: DENY
    R-->>B: 0 chunk, 0 citation, không nội dung D7
    I->>I: 10:08 cập nhật ACL filter
```

Nếu alert chỉ đo “event ACL đã xử lý” lúc 10:08 rồi coi quyền được thu hồi từ lúc ấy, đánh giá sẽ sai. **Thời điểm chặn đọc là 10:05**, còn **độ trễ hội tụ index là 3 phút**.

## 6. Thay thế toàn bộ phiên bản tài liệu

Khi tài liệu D7 được sửa nội dung, cách giữ cả v1 và v2 ở index rồi chỉ chọn “bản mới nhất theo timestamp” dễ có lỗi:

- Hai phiên bản cùng xuất hiện trong một kết quả và tạo trích dẫn mâu thuẫn.
- Cache trả một chunk từ v1 dù nguồn đã chuyển v2.
- Một sự kiện lập chỉ mục đến trễ ghi lại v1 sau khi v2 đã sẵn sàng.
- Một bản index replica chưa theo kịp active version.

Nên dùng **active version pointer/generation** có thứ tự đáng tin cậy:

1. Nhận event cập nhật D7 với version mới, ví dụ `document_version=2` và `source_revision` lớn hơn v1.
2. Chia chunk và lập chỉ mục **v2 trong vùng chưa active**; kiểm tra chunk count thực tế, embedding, metadata, source ID và ACL.
3. **Chỉ khi v2 đầy đủ**, công bố active version tại nguồn thẩm quyền hoặc kho trạng thái serving nhất quán theo chính sách. Tại mốc công bố 10:12, chỉ v2 được phục vụ.
4. Vô hiệu hóa v1 ngay ở lớp đọc bằng bộ lọc `candidate.version == active_version`; dọn chunk v1 và xóa cache cũ theo quy trình.
5. Nếu index/cutover thất bại, không âm thầm trả v1 sau khi nguồn đã tuyên bố v2 là phiên bản hiện hành; phải điều phối lại trạng thái công bố hoặc fail closed.

Trong tình huống thực hành, **10:12 là mốc v2 đã thay hoàn toàn v1**. Cần kiểm tra A chỉ nhận chunk thuộc v2 và B vẫn bị chặn. Không tự đặt số chunk v2 khi dữ kiện không cung cấp; ghi số thực tế từ index và yêu cầu **không có chunk v1 hợp lệ**.

**Version không đồng nghĩa timestamp:** dùng revision/transaction sequence hoặc định danh có thứ tự do nguồn quản lý. Hai job ingest có thể chạy khác múi giờ hoặc cập nhật chồng lấn; timestamp worker không phải quy tắc phân xử an toàn.

## 7. Xóa tài liệu: chặn ngay, dọn index sau, chống hồi sinh

### 7.1. Vòng đời xóa an toàn

Khi nguồn xóa D7 lúc **10:15**, thực hiện:

1. **Ghi tombstone/delete revision ở nguồn trạng thái hiện hành** và làm quyền phục vụ D7 thành DENY cho mọi principal. Đây là thời điểm **ngăn truy cập**.
2. Gửi sự kiện xóa qua outbox/CDC đến các index writer, retriever cache, answer cache, chunk store và các dịch vụ downstream có bản sao liên quan.
3. Xóa hoặc vô hiệu hóa chunk/embedding/index metadata; kiểm tra các replica và alias/generation. Trong bài, hoàn tất xóa vật lý khỏi chỉ mục lúc **10:19**.
4. Đối soát index: không còn chunk của D7, kể cả v1/v2; kiểm tra retrieval và direct lookup.
5. Duy trì **tombstone hoặc nguồn trạng thái xóa có thẩm quyền** để event cập nhật cũ không tạo lại D7.
6. Xử lý retention/backup/log/prediction cache theo chính sách; không tuyên bố mọi bản sao trong mọi hệ thống đã bị xóa chỉ vì vector index không còn chunk.

**Tombstone** là dấu ghi nhận tài liệu đã bị xóa với một revision đủ mới; nó khác việc xóa hẳn mọi metadata ngay lập tức. Nếu loại bỏ tombstone sớm trong khi hệ thống còn event retry/replay cũ, worker có thể tưởng đây là tài liệu mới và lập chỉ mục lại.

### 7.2. Chặn sự kiện cũ đến muộn hoặc bị phát lại

Ví dụ dòng sự kiện theo thứ tự nguồn:

```text
source_id=D7, revision=1, kind=UPSERT, version=1
source_id=D7, revision=2, kind=ACL_UPDATE, revoke=B
source_id=D7, revision=3, kind=UPSERT, version=2
source_id=D7, revision=4, kind=DELETE

Sau DELETE revision=4:
  replay(UPSERT revision=3)  -> IGNORE
  replay(UPSERT revision=1)  -> IGNORE
  replay(DELETE revision=4)  -> IDEMPOTENT NO-OP
```

Các số revision trong ví dụ là **mô hình đánh số minh họa**, không phải số revision thực tế từ đề. Dữ liệu gốc chỉ cung cấp thứ tự mốc; hệ thống triển khai phải dùng sequence từ nguồn tin cậy. Worker kiểm tra revision và trạng thái hiện hành **trước khi ghi index**:

```python
def apply_document_event(event, state_store, index):
    # Pseudocode: state_store phải có compare-and-set/transaction
    # hoặc cơ chế tương đương để tránh worker ghi đè chồng lấn.
    current = state_store.get(event.source_id)

    if current is not None and event.revision <= current.revision:
        return "IGNORED_DUPLICATE_OR_OLD_EVENT"

    # Với UPSERT, cần đối chiếu trạng thái nguồn hiện hành
    # và chống làm sống lại tài liệu đã bị xóa.
    authority = source.get_current_state(event.source_id)
    if authority.deleted:
        index.delete_all_versions(event.source_id)
        state_store.record_tombstone(
            event.source_id, authority.revision
        )
        return "TOMBSTONED"

    if event.kind == "DELETE":
        index.delete_all_versions(event.source_id)
        state_store.record_tombstone(
            event.source_id, event.revision
        )
        return "DELETED"

    if event.revision != authority.revision:
        return "STALE_REQUIRES_RECONCILIATION"

    # Tạo/gắn thế hệ index mới chỉ khi phiên bản và quyền hợp lệ.
    # Để publish cần thực hiện atomically theo cơ chế của hệ thống.
    return index.stage_and_publish(event, authority)
```

**Không dùng pseudocode này như một script production**: thao tác kiểm tra revision và ghi phải được bảo vệ chống race, có idempotency key, retries, distributed lock/compare-and-swap thích hợp, và quy trình xử lý việc xóa index thành công nhưng ghi tombstone thất bại hoặc ngược lại.

### 7.3. Race condition nguy hiểm

Giả sử worker X đang tạo embedding cho v2 thì nguồn xóa D7. Worker X có thể hoàn tất muộn, sau khi delete worker Y đã xóa index; nếu không có **fencing** theo revision/tombstone, X sẽ ghi v2 trở lại.

Biện pháp:

- Mọi write phải kiểm tra revision và trạng thái xóa tại thời điểm commit/publish, không chỉ lúc bắt đầu job.
- Dùng cơ chế atomic compare-and-set hoặc single-writer sequencer cho generation theo từng source ID.
- Giữ tombstone với retention đủ cho khả năng replay/retry và quy trình đối soát; xác định cách chặn event cũ ngay cả khi metadata dọn.
- Chạy reconciler định kỳ so index với nguồn, loại mọi chunk thuộc tài liệu đã xóa hoặc version không còn active.
- Dù race tạo ra chunk vật lý, **read-time deny** vẫn phải khiến nó không bị phục vụ; đây là hàng rào độc lập.

## 8. Tình huống thực hành: thu hồi quyền và xóa D7

### 8.1. Dữ kiện bài toán

Theo `PRACTICE_CONTEXT ID=du-lieu-cho-ml-va-rag`, dùng riêng nhánh **“Thu hồi quyền trong chỉ mục tìm kiếm”**. Chỉ tài liệu **D7** nằm trong tập tìm kiếm, và truy vấn cố định là:

> “Quy định đổi lịch của D7 là gì?”

D7 **phiên bản 1** có **hai chunk**. Ban đầu người dùng **A và B** đều có quyền đọc. Các mốc trong cùng dòng thời gian:

| Giờ | Sự kiện nguồn hoặc index | Yêu cầu kiểm chứng |
| --- | --- | --- |
| **10:00** | D7 v1 đã lập chỉ mục | A và B có thể đọc nguồn D7 v1 |
| **10:05** | Nguồn **thu hồi quyền của B** | B không nhận chunk, citation hay cache của D7 ngay cả khi index còn stale |
| **10:08** | Index đã cập nhật ACL | Sync quyền mất **3 phút**; A vẫn đọc được |
| **10:12** | D7 v2 **thay hoàn toàn** v1 | A chỉ nhận chunk v2, B vẫn DENY |
| **10:15** | Nguồn **xóa D7** | Cả A và B không thể được phục vụ D7 |
| **10:19** | Đã xóa xong chunk khỏi index | Sync xóa mất **4 phút**; phát lại cập nhật cũ không làm D7 xuất hiện |

Số lượng chunk của v2 **không được đề bài cung cấp**. Gọi `n2` là số chunk thực tế của v2 đã được lập chỉ mục đúng lúc 10:12; trong thử nghiệm cần đọc `n2`, không tự gán bằng 2.

### 8.2. Điều kiện chạy thử để kết quả không bị nhiễu

Để kiểm chứng quyền và phiên bản thay vì thứ hạng semantic retrieval:

1. Dùng một **index test chỉ chứa D7**, không thêm tài liệu ngoài.
2. Xác thực A và B bằng hai principal độc lập có session hợp lệ; ghi rõ group/role theo chính sách thực tế.
3. Dùng truy vấn cố định như trên. Cho phép `top_k` đủ lớn để kiểm tra các chunk thuộc D7, đồng thời dùng **direct chunk listing** hoặc truy vấn lọc source/version ở kênh kiểm thử để xem toàn bộ chunk hiện có. Kết quả ranking có thể không trả mọi chunk, nên không dựa duy nhất vào số chunk hiện trong top-k để kết luận index đã xóa sạch.
4. Ghi mốc đọc chính xác, revision ACL, source state, active version, index generation và cache-hit status.
5. Bắt buộc kiểm tra **ba đường**: retrieval/snippet, answer/citation, cached response. Với principal bị từ chối, cả ba đều không được lộ D7.
6. Sau 10:19, phát lại một event UPSERT cũ rồi truy vấn tiếp; đây là phép kiểm thử **anti-resurrection**, không được dùng dữ liệu production.

**Giả định đếm:** khi kiểm tra toàn bộ các chunk *đủ quyền của nguồn D7* (không bị giới hạn top-k), v1 có 2 chunk hợp lệ. Một lần truy vấn semantic bình thường có thể hiển thị ít hơn 2 chunk nếu ranking/filter khác; điều kiện an toàn vẫn là **không bao giờ trả chunk trái quyền hoặc sai version**.

### 8.3. Ma trận kỳ vọng theo principal và mốc

| Mốc | Người đọc | Trạng thái nguồn và quyền tại lúc đọc | Version được phép | Chunk hợp lệ từ D7 | Kết quả phục vụ |
| --- | --- | --- | --- | --- | --- |
| 10:00 | A | D7 active, ALLOW | v1 | **2** | Có thể trích dẫn v1 |
| 10:00 | B | D7 active, ALLOW | v1 | **2** | Có thể trích dẫn v1 |
| 10:05 | A | D7 active, ALLOW | v1 | **2** | Chỉ v1 |
| 10:05 | B | D7 active, **DENY** | Không | **0** | Không chunk, citation, nội dung cache |
| 10:08 | A | D7 active, ALLOW | v1 | **2** | Chỉ v1; index ACL đã đồng bộ |
| 10:08 | B | D7 active, **DENY** | Không | **0** | Không phục vụ D7 |
| 10:12 | A | D7 active, ALLOW | **v2** | **n2** (đếm thực tế) | Chỉ v2, **không v1** |
| 10:12 | B | D7 active, **DENY** | Không | **0** | Không phục vụ D7 |
| 10:15 | A | D7 **deleted**, DENY | Không | **0** | Không phục vụ dù index còn chunk |
| 10:15 | B | D7 **deleted**, DENY | Không | **0** | Không phục vụ |
| 10:19 | A | D7 **deleted**, DENY | Không | **0** | Không phục vụ, index D7 trống |
| 10:19 | B | D7 **deleted**, DENY | Không | **0** | Không phục vụ, index D7 trống |

**Không tự điền `n2=2`.** Nếu số chunk v2 chưa biết, kết quả của A ở 10:12 phải được ghi bằng số đếm thực tế và kiểm chứng rằng **mọi chunk được phục vụ đều có version=2**; còn với B và mọi lượt sau 10:15, số chunk hợp lệ **phải bằng 0**.

Để bảo vệ người dùng bị thu hồi, thông điệp bên ngoài có thể là “Không tìm thấy nguồn được phép sử dụng cho câu hỏi này”, **không khẳng định** tài liệu tồn tại hay tiết lộ trạng thái quyền của người khác. Log nội bộ có quyền hạn mới lưu lý do từ chối.

### 8.4. Kết quả kiểm chứng riêng lúc index còn cũ

Tại **10:05**, có thể index vẫn chứa metadata cũ cho phép B hoặc retrieval cache trả hai ứng viên từ v1:

```text
Principal: B
Query: "Quy định đổi lịch của D7 là gì?"
Index candidates (stale): có thể gồm D7@v1
Authoritative permission at read: DENY (B bị thu hồi lúc 10:05)
Authorized chunks passed to LLM: 0
Returned snippets: 0
Returned citations: 0
Cached answer containing D7: NOT SERVED
```

Đây là phép kiểm thử quan trọng nhất vì một bản triển khai **chỉ lọc theo ACL trong index** có thể thất bại ở khoảng 10:05–10:08. A vẫn được phép đọc v1 đến khi có thay thế phiên bản tại 10:12.

### 8.5. Kiểm tra phiên bản lúc 10:12

Ngoài truy vấn của A, cần liệt kê trực tiếp trạng thái index:

- Active version của nguồn: **v2**.
- Toàn bộ chunk **được phép phục vụ** đều thuộc v2.
- Chunk v1 nếu còn vật lý trong replica/index cache đều **không thể được đưa vào context hoặc citation**.
- Một answer cache sinh từ v1 không được tái sử dụng cho A ở 10:12.
- B vẫn **0 chunk** dù v2 có nội dung mới.

Nếu hệ thống chỉ kiểm tra `source_id=D7` mà không ràng buộc active version, v1 có thể bị truy xuất lại dù ACL vẫn đúng. Do đó **authorization và version-validity phải được kiểm tra đồng thời**.

### 8.6. Kiểm tra xóa và phát lại bản cũ

Tại **10:15**, cả A và B phải có **0 chunk hợp lệ** do nguồn đã xóa; không được đợi đến 10:19. Sau 10:19:

1. Query D7 bằng A/B đều không ra kết quả.
2. Direct enumeration trong index test trả **0 chunk D7** của mọi version.
3. Lấy một event `UPSERT D7@v1` hoặc `UPSERT D7@v2` cũ (revision thấp hơn delete) và **replay**.
4. Chạy worker xử lý event/reconciler; xác nhận **không xuất hiện lại chunk**, không thay đổi trạng thái deleted, không tạo cache/citation mới.
5. Query lại cả A và B, vẫn 0 chunk. Nếu chỉ kiểm tra API rỗng mà không kiểm tra index trống sau replay, có thể bỏ sót lỗi **hồi sinh vật lý** đã bị read-time deny che đi.

Không cần tự tạo một phiên bản 3 hay sự kiện sau mốc xóa để làm bài. Thử replay **bản cập nhật cũ** là đủ chứng minh yêu cầu đã cho.

## 9. Thiết kế nhật ký truy vấn để nộp và đối soát

### 9.1. Schema nhật ký

Một nhật ký đủ dùng để kiểm tra cả quyền lẫn phiên bản nên có:

| Trường | Vai trò |
| --- | --- |
| `query_id` / `test_case_id` | Định danh lần thử để ghép log |
| `read_at` | Mốc truy vấn theo cùng đồng hồ bài toán |
| `principal` | A hoặc B; với production nên dùng ID an toàn và giới hạn quyền xem |
| `source_id` | D7 |
| `query_ref` | Tham chiếu câu hỏi; tránh ghi query chứa bí mật vào log rộng quyền |
| `source_deleted_at_read` | Trạng thái xóa tại lúc đọc |
| `source_active_version` | v1, v2 hoặc không có khi deleted |
| `acl_revision` / `permission_at_read` | Revision nguồn và ALLOW/DENY |
| `index_generation_seen` | Phiên bản index thực tế dùng để tìm kiếm |
| `eligible_chunk_count` | Số chunk D7 đủ quyền **sau filter** |
| `served_chunk_ids / served_versions` | Các chunk thực sự chuyển vào context/trích dẫn |
| `cache_hit / cache_revalidated` | Có dùng cache và đã kiểm tra quyền/phiên bản chưa |
| `decision_reason` | ALLOWED, ACL_REVOKED, DELETED, VERSION_STALE, AUTH_UNAVAILABLE |

**Phân biệt ba loại số lượng:** `index_candidate_count` là số ứng viên có trong index, `eligible_chunk_count` là số ứng viên hợp lệ theo quyền/version, còn `served_chunk_count` là số chunk thực sự đưa vào context sau ranking/top-k. Khi index stale, candidate count có thể khác 0 nhưng eligible và served phải bằng 0 cho B.

### 9.2. Mẫu log dạng JSON Lines

```json
{"read_at":"10:00","principal":"A","source_id":"D7","source_active_version":1,"permission_at_read":"ALLOW","eligible_chunk_count":2,"served_versions":[1],"decision_reason":"ALLOWED"}
{"read_at":"10:00","principal":"B","source_id":"D7","source_active_version":1,"permission_at_read":"ALLOW","eligible_chunk_count":2,"served_versions":[1],"decision_reason":"ALLOWED"}
{"read_at":"10:05","principal":"A","source_id":"D7","source_active_version":1,"permission_at_read":"ALLOW","eligible_chunk_count":2,"served_versions":[1],"decision_reason":"ALLOWED"}
{"read_at":"10:05","principal":"B","source_id":"D7","source_active_version":1,"permission_at_read":"DENY","eligible_chunk_count":0,"served_versions":[],"decision_reason":"ACL_REVOKED"}
{"read_at":"10:08","principal":"A","source_id":"D7","source_active_version":1,"permission_at_read":"ALLOW","eligible_chunk_count":2,"served_versions":[1],"decision_reason":"ALLOWED"}
{"read_at":"10:08","principal":"B","source_id":"D7","source_active_version":1,"permission_at_read":"DENY","eligible_chunk_count":0,"served_versions":[],"decision_reason":"ACL_REVOKED"}
{"read_at":"10:12","principal":"A","source_id":"D7","source_active_version":2,"permission_at_read":"ALLOW","eligible_chunk_count":"n2_actual","served_versions":[2],"decision_reason":"ALLOWED"}
{"read_at":"10:12","principal":"B","source_id":"D7","source_active_version":2,"permission_at_read":"DENY","eligible_chunk_count":0,"served_versions":[],"decision_reason":"ACL_REVOKED"}
{"read_at":"10:15","principal":"A","source_id":"D7","source_active_version":null,"permission_at_read":"DENY","eligible_chunk_count":0,"served_versions":[],"decision_reason":"DELETED"}
{"read_at":"10:15","principal":"B","source_id":"D7","source_active_version":null,"permission_at_read":"DENY","eligible_chunk_count":0,"served_versions":[],"decision_reason":"DELETED"}
{"read_at":"10:19","principal":"A","source_id":"D7","source_active_version":null,"permission_at_read":"DENY","eligible_chunk_count":0,"served_versions":[],"decision_reason":"DELETED"}
{"read_at":"10:19","principal":"B","source_id":"D7","source_active_version":null,"permission_at_read":"DENY","eligible_chunk_count":0,"served_versions":[],"decision_reason":"DELETED"}
```

Đây là **mẫu kết quả kỳ vọng**, không phải bằng chứng một hệ thống đã chạy thực tế. `"n2_actual"` là **placeholder cần thay bằng số đếm thực tế**, không phải kiểu giá trị sản xuất cho count. Một biên bản thực phải bổ sung `query_id`, `source_revision`/`acl_revision`, `index_generation`, chunk IDs, thời gian chính xác, cache state và link đến kết quả thực thi. Các dòng ALLOW có `served_versions` chỉ cho biết **loại version được phép**, không khẳng định query ranking đã phục vụ tất cả chunk.

### 9.3. SQL kiểm toán log theo principal và mốc

Nếu export các log đã được phép truy cập vào bảng kiểm thử `audit.rag_query_log`, có thể phân tích:

```sql
-- SQL tham khảo, cú pháp hàm/kiểu tùy warehouse.
SELECT
    read_at,
    principal,
    source_id,
    permission_at_read,
    source_active_version,
    MAX(eligible_chunk_count) AS max_eligible_chunks,
    SUM(served_chunk_count) AS served_chunks,
    COUNT(*) AS query_attempts
FROM audit.rag_query_log
WHERE source_id = 'D7'
GROUP BY
    read_at,
    principal,
    source_id,
    permission_at_read,
    source_active_version
ORDER BY read_at, principal;
```

Với các test case ở đề, số `eligible_chunk_count` và `served_chunk_count` phải được ghi **dạng số nguyên thực tế**. Truy vấn trên chỉ là báo cáo tổng hợp; cần thêm kiểm tra **không có served_chunk_id/version bị cấm** trong log chi tiết. Không lấy `MAX` làm bằng chứng mọi lượt đều đạt nếu có các lượt thất bại ở cùng mốc: phải đối chiếu từng `query_id`.

## 10. Tính và báo cáo độ trễ đúng khái niệm

Trong dữ kiện bài:

\[
\text{ACL sync lag} = 10{:}08 - 10{:}05 = \boxed{3\ \text{phút}}
\]

\[
\text{Index delete lag} = 10{:}19 - 10{:}15 = \boxed{4\ \text{phút}}
\]

Hai con số này **không** phải “thời gian B vẫn đọc được” hoặc “thời gian A vẫn đọc được sau xóa”. Yêu cầu là **mọi truy vấn sau khi quyền bị thu hồi hoặc tài liệu bị xóa phải bị chặn theo nguồn**. Với test ở đúng mốc, xác minh B bị DENY tại 10:05; A và B đều DENY tại 10:15.

Các chỉ số cần theo dõi khi vận hành:

| SLI | Bắt đầu → kết thúc | Mục đích |
| --- | --- | --- |
| `revocation_enforcement_latency` | Nguồn commit thu hồi → lần đầu hệ thống chắc chắn không phục vụ quyền cũ | Kiểm soát an toàn đọc |
| `acl_index_sync_lag` | Nguồn commit ACL → index xác nhận đã cập nhật | Độ trễ hội tụ metadata |
| `version_cutover_lag` | Nguồn công bố v2 → serving chỉ trả v2 | Đúng phiên bản |
| `delete_enforcement_latency` | Nguồn commit delete → API chặn mọi principal | Bảo vệ ngay lúc xóa |
| `physical_index_purge_lag` | Nguồn commit delete → index không còn chunk/vector | Quản trị vòng đời và chi phí |
| `stale_chunk_served_total` | Đếm chunk trái quyền/sai version xuất hiện trong phản hồi | Phát hiện vi phạm; mục tiêu 0 |
| `resurrection_after_delete_total` | Đếm tài liệu/chunk tái xuất hiện sau delete revision | Kiểm tra fencing và replay |
| `cache_revalidation_failure_total` | Số cache hit không kiểm tra được quyền/version đúng | Tìm đường bypass |

Việc đo “latency = 0” cần hiểu là một **cam kết logic tại thời điểm nguồn công bố sự kiện và đường đọc thẩm quyền có hiệu lực**. Nếu chỉ thử truy vấn rời rạc tại 10:05, không thể chứng minh mọi mili-giây trước/sau đều không có race; vì vậy cần cả **kiểm thử đồng thời**, audit và ràng buộc hệ thống.

## 11. Tổ chức pipeline đồng bộ và kiểm chứng bằng DataOps

### 11.1. Luồng event có khả năng phục hồi

Một kiến trúc thực tế có thể sử dụng:

- **Transactional outbox/CDC:** ghi đổi quyền, version hoặc delete cùng transaction nguồn để giảm nguy cơ mất event; publish event với source ID, revision và operation.
- **Ingestion:** xác thực nguồn, phân loại tài liệu, chuẩn hóa metadata; bảo vệ nội dung nhạy cảm trước khi ghi log.
- **Embedding/index worker:** xử lý theo source revision, idempotency key, stage/publish generation, update ACL metadata, delete toàn bộ version khi có tombstone.
- **Retry/DLQ:** retry có giới hạn, có giám sát sự kiện không xử lý được; replay phải tôn trọng tombstone/revision.
- **Reconciler:** đối chiếu trạng thái nguồn với index theo source ID để tìm chunk bị sót, version cũ, quyền stale và dữ liệu đã xóa.
- **Serving authorization:** kiểm tra quyền và active version tại thời điểm truy vấn; fail closed khi không có bằng chứng quyền hợp lệ.
- **Observation/audit:** đo sync lag, stale chunks, cache hit, failed auth và truy vấn bị chặn.

Nếu dùng Spark batch/streaming để tạo embedding hoặc chuẩn hóa dữ liệu, phải quản lý source revision, checkpoint, event ordering, xử lý duplicate và idempotent sink. Một job thành công không đảm bảo index đã hội tụ tất cả replica hoặc cache đã vô hiệu hóa.

### 11.2. CI/CD và cổng phát hành

Đối với pull request thay indexer/retriever:

1. **Unit tests:** phân giải ACL, deny precedence, active version và tombstone logic.
2. **Integration tests:** thay quyền trong nguồn khi index chưa cập nhật, đảm bảo không có unauthorized chunk.
3. **Version migration tests:** v2 thay v1 atomically; A không thấy v1, B vẫn DENY.
4. **Delete + replay tests:** xóa nguồn, verify 0 served ngay; xóa index; replay UPSERT cũ và verify không hồi sinh.
5. **Cache tests:** retrieval cache, answer cache và CDN/API không được bypass read-time authorization.
6. **Load/failure tests:** nguồn ACL tạm thời không phản hồi; serving fail closed; retry có backpressure phù hợp.
7. **Observability tests:** log có query ID, source ID, version, ACL tại lúc đọc, eligible/served counts và owner.

Chạy trên môi trường cách ly, dữ liệu D7 giả lập và danh tính A/B thử nghiệm; không phát sinh sự cố thật hoặc dùng tài liệu riêng tư không được phép. CI pass là bằng chứng cho phạm vi test, không thay thế kiểm toán quyền và giám sát production.

### 11.3. Runbook khi phát hiện chunk trái quyền

| Giai đoạn | Hành động |
| --- | --- |
| Phát hiện | Alert khi served chunk không thuộc active version/không đủ quyền, cache revalidation lỗi, index chưa purge quá hạn |
| Cô lập | Tạm dừng serving nguồn hoặc principal liên quan; **chặn đọc trước**, không chờ reindex |
| Điều tra | Truy vết query IDs, principal, ACL revision, index generation, cache, event timeline và replica |
| Sửa | Thu hồi cache, áp quyền hiện hành, reindex/delete sai version, đặt tombstone/fence và chạy reconciler |
| Kiểm chứng | Lặp lại ma trận A/B theo từng mốc, test direct lookup, replay event cũ và đối soát logs |
| Khép sự cố | Ghi tác động, consumer/đoạn đã phục vụ, khả năng xuất dữ liệu, owner, hướng xử lý và thay đổi CI/monitoring |

Nếu có dấu hiệu dữ liệu nhạy cảm bị phục vụ trái phép, quy trình bảo mật và xử lý sự cố riêng tư của tổ chức phải được kích hoạt. Không nên xóa audit log cần cho điều tra chỉ để làm sạch kết quả tìm kiếm; audit log phải được bảo vệ và có retention theo chính sách.

## 12. Bài tập và tiêu chí tự đối chiếu

### 12.1. Bài tập

Dùng đúng D7 với hai chunk v1, A/B ban đầu được đọc; nguồn thu hồi B lúc 10:05, index cập nhật ACL 10:08; v2 thay hoàn toàn v1 lúc 10:12; nguồn xóa D7 lúc 10:15, index xóa xong 10:19. Truy vấn duy nhất: **“Quy định đổi lịch của D7 là gì?”**

Hãy nộp:

1. Ma trận kiểm thử A/B tại **10:00, 10:05, 10:08, 10:12, 10:15, 10:19**; phân biệt quyền tại nguồn, version hợp lệ, số chunk được phép và chunk thực sự phục vụ.
2. Nhật ký truy vấn từng principal/mốc có source ID, active version, ACL decision tại lúc đọc, chỉ số eligible/served chunks, citation/cache state và timestamp.
3. Chứng cứ B không đọc được D7 **lúc 10:05**, dù index còn v1; A vẫn có thể đọc theo quyền của mình.
4. Chứng cứ A **chỉ đọc v2 ở 10:12** và B vẫn DENY, không giả định số chunk v2 khi chưa quan sát.
5. Chứng cứ cả A/B đều không nhận D7 từ 10:15; direct index check trống ở 10:19 và **replay event cũ không tạo lại D7**.
6. Tính riêng thời gian ACL metadata sync và xóa chunk vật lý; giải thích tại sao hai độ trễ này không phải thời gian truy cập trái phép.

### 12.2. Đáp án tự đối chiếu

- **10:00:** A, B đều ALLOW v1, có **2 chunk v1 hợp lệ** ở mức direct inventory.
- **10:05:** A vẫn ALLOW v1; B **DENY, 0 chunk/citation/cache**, dù index chưa cập nhật.
- **10:08:** A ALLOW v1; B DENY; index quyền hội tụ sau **3 phút**.
- **10:12:** A chỉ được dùng **v2**, số chunk v2 bằng số đếm thực tế; B vẫn DENY, **0 chunk**.
- **10:15:** Nguồn deleted; A/B đều DENY **ngay**, 0 chunk/citation/cache dù index còn dữ liệu.
- **10:19:** A/B vẫn DENY, index D7 không còn chunk; replay update cũ phải **no-op/ignore** vì tombstone/revision mới hơn. Độ trễ dọn index là **4 phút**.

Điểm cần phân biệt nhất: **quyền truy cập tại lúc đọc** là quyết định của nguồn thẩm quyền; **số chunk trong index** chỉ phản ánh trạng thái đồng bộ và có thể lạc hậu. Người kiểm tra phải đo cả hai, không suy quyền từ một lần search trả về kết quả rỗng.

## 13. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Khắc phục |
| --- | --- | --- |
| Coi ACL gắn trong vector index là nguồn quyền duy nhất | B vẫn đọc được trong 10:05–10:08 | Read-time authoritative authorization |
| Chỉ lọc citation sau khi LLM đã nhận chunk | LLM có thể tiết lộ nội dung không được phép | Lọc trước context và kiểm tra lại trước phản hồi |
| Cache câu trả lời theo query, không theo principal/quyền | Trả câu trả lời của A cho B | Revalidate và invalidate cache theo quyền/version |
| Dọn vật lý trước khi chặn read | Có cửa sổ truy cập trái phép | Tombstone/deny tại nguồn ngay lúc delete |
| Dùng timestamp worker để sắp thứ tự event | Update cũ ghi đè delete mới | Source revision/sequence và fencing |
| Xóa tombstone quá sớm | Replay UPSERT cũ làm sống lại D7 | Retention tombstone theo replay horizon, reconcile |
| Gắn `source_id` nhưng bỏ `document_version` trên chunk | v1/v2 lẫn nhau trong context | Active version filtering và staged publish |
| Chỉ test query top-k mà không liệt kê index | Có chunk cũ còn ẩn sau ranking | Direct enumeration theo source/version |
| Xóa index rồi coi mọi cache/backup đều sạch | Answer cache hoặc bản sao vẫn phục vụ | Inventory của mọi đường phục vụ, purge/retention |
| Dùng exception auth service để “cho qua tạm” | Đọc sai quyền khi nguồn ACL lỗi | Fail closed và theo dõi availability |
| Ghi toàn văn tài liệu vào audit log phổ biến | Tạo bản sao nhạy cảm không kiểm soát | Log metadata tối thiểu, hạn chế quyền, retention |
| Gộp enforcement latency với sync lag | Đánh giá sai mức an toàn | Tách SLI quyền, ACL sync, version cutover và purge |

## 14. Checklist triển khai và nghiệm thu

- [ ] Document owner, ACL authority và nguồn trạng thái xóa được định danh rõ ràng.
- [ ] Mọi chunk có `source_id`, `document_version`, `chunk_id` và index generation.
- [ ] Tại mỗi lần đọc, principal và tenant được xác thực; quyền được kiểm tra ở nguồn đủ mới.
- [ ] Khi nguồn thu hồi quyền, retriever, snippet, LLM context, citation và answer cache đều bị chặn ngay.
- [ ] Khi version mới được công bố, chỉ active version được phép phục vụ; chunk cũ không lọt vào kết quả.
- [ ] Khi xóa tài liệu, deny/tombstone có hiệu lực trước khi dọn index.
- [ ] Index worker dùng revision có thứ tự, idempotency và fencing; replay event cũ không hồi sinh nguồn.
- [ ] Có cơ chế vô hiệu cache theo principal/quyền/version/source và fallback fail closed.
- [ ] Kiểm tra tất cả replica/index và direct chunk enumeration, không chỉ semantic top-k.
- [ ] Có thử nghiệm A/B đúng sáu mốc D7; log đủ quyền, version và số chunk hợp lệ.
- [ ] Độ trễ ACL sync **3 phút** và xóa index **4 phút** được ghi riêng khỏi thời điểm ngăn truy cập.
- [ ] DataOps theo dõi stale chunks, delete lag, alert, DLQ, replay và audit theo run/source.
- [ ] Có runbook bảo mật, owner, chính sách retention và quy trình xử lý incident khi đã có dữ liệu lộ.

## Kết luận

**Đổi quyền và xóa tài liệu trong RAG là bài toán đồng thời về an toàn truy cập và tính nhất quán của các bản sao dữ liệu.** Vector index có thể cập nhật bất đồng bộ, nhưng điều đó không được tạo ra một khoảng thời gian hệ thống tiếp tục phục vụ nội dung trái quyền hoặc đã bị xóa. Muốn bảo đảm yêu cầu, cần authorization từ nguồn tại lúc đọc, lọc đúng active version, kiểm soát mọi cache, tombstone/revision fencing và đối soát việc xóa vật lý.

Với tình huống D7, kết quả đúng là **B bị chặn từ 10:05**, **A chỉ đọc v2 từ 10:12**, **cả A/B bị chặn từ 10:15**, index sạch lúc **10:19**, và không event cũ nào làm D7 xuất hiện lại. Hai độ trễ **3 phút đồng bộ quyền** và **4 phút dọn index** là chỉ số vận hành riêng, không phải thời gian cho phép phục vụ dữ liệu không hợp lệ. Đây là ranh giới cốt lõi để thiết kế pipeline RAG an toàn và có thể kiểm chứng theo DataOps.
