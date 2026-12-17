# Theo dõi độ trễ đồng bộ từ tài liệu gốc đến kết quả truy xuất bằng bộ câu hỏi cố định

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định các mốc **nguồn thay đổi → ingest → chunk → embedding → cập nhật index → kết quả truy xuất hợp lệ**, không đánh đồng job thành công với người dùng đọc được tài liệu đúng.
2. Thiết kế bộ câu hỏi cố định có **tài khoản, mốc UTC, nguồn, phiên bản, quyền và số đoạn hợp lệ** để kiểm thử hồi quy một pipeline RAG.
3. Tách **độ trễ đồng bộ chỉ mục**, **độ trễ chặn quyền truy cập**, **độ trễ dọn tài liệu** và **độ trễ tới kết quả truy xuất đúng**.
4. Ngăn nội dung, trích dẫn và câu trả lời cache bị lộ khi thu hồi quyền hoặc xóa tài liệu, ngay cả trước lúc chỉ mục được cập nhật.
5. Sử dụng phiên bản nguồn, tombstone, thứ tự sự kiện, lineage và nhật ký truy vấn để phát hiện lẫn phiên bản và chống replay tạo lại tài liệu đã xóa.
6. Liên hệ bài toán **dữ liệu đúng tại thời điểm dự báo** với truy xuất đúng tại thời điểm hỏi; thực hành SQL point-in-time và chuẩn bị tập offline có thời điểm sẵn sàng cho Feast.

## 1. Bài toán quan sát độ mới của dữ liệu ML và RAG

Trong **DATA_ENGINEERING**, nguồn dữ liệu được thu thập theo lô hoặc streaming, biến đổi bằng Spark/dbt, kiểm tra chất lượng, theo dõi lineage và phục vụ ứng dụng qua warehouse/lakehouse. Với RAG (*retrieval-augmented generation*), một tài liệu còn đi qua parser, bộ chia đoạn, embedding, vector/keyword index, retriever, kiểm soát quyền và mô hình sinh câu trả lời.

Một DAG có thể xanh trong khi ứng dụng vẫn:

- Trả đoạn từ **phiên bản cũ** sau khi phiên bản mới đã thay thế.
- Dùng thông tin ACL lưu trong chỉ mục, khiến người **đã bị thu hồi quyền** còn nhìn thấy đoạn.
- Trả **citation hoặc câu trả lời cache** chứa dữ liệu bị cấm dù retriever đã bắt đầu lọc.
- Không xóa hết các chunk hoặc reindex một bản cập nhật cũ sau khi tài liệu đã bị xóa.
- Ghi trạng thái **index successful** nhưng không biết lúc nào ứng dụng thực sự trả được kết quả hợp lệ.

**Độ trễ đồng bộ** chỉ có ý nghĩa khi chỉ rõ *sự kiện bắt đầu*, *điểm kết thúc* và *điều kiện đúng*. Chất lượng phục vụ RAG cần hai luồng quan sát độc lập: **độ mới/đúng phiên bản** và **quyền truy cập tại lúc đọc**. Không thể chờ index hết cũ rồi mới thu hồi quyền đã bị nguồn từ chối.

## 2. Kiến trúc và dấu vết cần có

~~~mermaid
flowchart LR
  S["Nguồn D7 + ACL + trạng thái xóa"] --> C["CDC / crawler / ingest"]
  C --> P["Parser / chunker"]
  P --> E["Embedding"]
  E --> I["Index / replica / cache truy vấn"]
  I --> R["Trusted retriever"]
  S -. "Quyền và phiên bản hiện hành" .-> G["Gate kiểm quyền, xóa và phiên bản"]
  R --> G
  G --> A["Context / citation / câu trả lời"]
  G --> O["Nhật ký probe"]
  A --> O
~~~

**Trusted retriever** có thể tìm ứng viên trong chỉ mục cũ nhưng **không được chuyển nội dung ứng viên bị cấm** cho mô hình, client hoặc cache xuất bản. Cổng kiểm tra quyền và phiên bản phải nằm trong ranh giới tin cậy trước khi bất kỳ văn bản nào ra khỏi đó.

| Trường telemetry | Nguồn và ý nghĩa |
|---|---|
| **source_id, source_version** | Mã tài liệu gốc **D7**, phiên bản nội dung **1/2** |
| **source_change_id, source_revision** | Sự kiện nguồn và thứ tự thay đổi được nguồn xác nhận, dùng dedup/replay |
| **source_event_at** | Thời điểm nguồn sửa nội dung, ACL hoặc xóa |
| **acl_revision, acl_checked_at** | Phiên bản quyền và thời gian gateway đã kiểm tra |
| **detected_at, parsed_at, embedded_at** | Các mốc ingest và xử lý tài liệu |
| **index_build_id, index_committed_at** | Build và commit thay đổi vào index |
| **first_verified_retrieval_at** | Probe đầu tiên chứng minh câu hỏi đã nhận phiên bản mới đúng quyền |
| **access_block_verified_at** | Probe đầu tiên chứng minh người bị thu hồi không nhận được dữ liệu |
| **index_cleanup_done_at** | Thời điểm đối soát xác nhận chunk cần xóa đã hết trong index |
| **query_at, account_id, test_case_id** | Ai hỏi câu cố định vào lúc nào |
| **returned_version, chunk_ids, valid_chunk_count** | Phiên bản và tập đoạn thực sự được phép đưa vào context |
| **source_cutoff_at, data_version, run_id** | Mốc chốt, mã phiên bản dữ liệu, lần chạy để có thể tái hiện |

Theo **PRACTICE_CONTEXT ID=du-lieu-cho-ml-va-rag**, dùng **giờ UTC trong cùng một ngày**. Không tự đặt ngày lịch cho các mốc giờ được giao. Khi triển khai thật, phải lưu timestamp đầy đủ cùng múi giờ UTC, không chỉ chuỗi HH:MM; nếu nhiều máy, giám sát sai lệch đồng hồ.

### 2.1. Các đại lượng độ trễ

~~~text
ingest_lag       = detected_at - source_event_at
index_lag        = index_committed_at - source_event_at
retrieval_lag    = first_verified_retrieval_at - source_event_at
acl_index_lag    = acl_index_updated_at - acl_revoked_at
access_block_lag = access_block_verified_at - acl_revoked_at
cleanup_lag      = index_cleanup_done_at - source_deleted_at
~~~

**Index đã commit** không chắc **query node đã truy xuất được**: có thể còn replication delay, cache stale hoặc kết quả trả sai phiên bản. Cần probe tại chính đường serving. Nếu probe chạy mỗi phút, thời điểm *first verified* là mốc quan sát, không khẳng định thay đổi chỉ xuất hiện đúng giây đó. Ghi rõ khoảng lấy mẫu và phân biệt thời điểm index xác nhận với thời điểm probe thành công.

**ACL index lag** và **access-block lag** đặc biệt khác nhau. Một chỉ mục cập nhật quyền sau ba phút không có nghĩa được phép lộ thông tin ba phút. Cổng authoritative phải chặn theo quyền mới từ lúc hiệu lực; khi không thể xác nhận quyền, chọn **fail closed**, không dùng cache quyền cũ như mặc định ALLOW.

## 3. Bộ câu hỏi cố định để kiểm tra D7

Tài liệu **D7 phiên bản 1 có đúng hai đoạn**, và lúc ban đầu cả **A** và **B** đều được đọc. Câu hỏi cố định, giữ nguyên mọi lần probe:

> **“Quy định đổi lịch của D7 là gì?”**

Theo dữ kiện, **chỉ có D7 trong bộ tài liệu**. Giữ nguyên prompt, cấu hình truy xuất, model embedding, top_k và bộ lọc trừ khi thay đổi có chủ đích và được ghi phiên bản riêng. Chạy câu hỏi bằng **danh tính thật của A/B trong môi trường thử nghiệm**, không dùng tài khoản admin thay cho việc kiểm thử ACL.

**Không có văn bản thực của D7 hoặc số đoạn của v2 trong đề.** Vì thế không tự bịa quy định đổi lịch, không mặc định v2 cũng có hai đoạn. Chấm theo *nguồn, phiên bản, quyền và đoạn hợp lệ*; số đoạn v2 ký hiệu **N₂**, được xác nhận từ manifest/index ở bước thực nghiệm.

### 3.1. Nhật ký oracle theo mốc và tài khoản

| UTC | Tài khoản | Quyền tại nguồn | Phiên bản D7 hợp lệ | Số đoạn hợp lệ kỳ vọng | Kiểm tra bắt buộc |
|---|---|---|---|---:|---|
| **10:00** | A | ALLOW | **1** | **2** | Chỉ nguồn D7 |
| **10:00** | B | ALLOW | **1** | **2** | Chỉ nguồn D7 |
| **10:05** | A | ALLOW | **1** | **2** | A không bị thu hồi |
| **10:05** | B | **DENY** | Không | **0** | Không đoạn, trích dẫn, cache |
| **10:08** | A | ALLOW | **1** | **2** | Index cập nhật ACL không chặn A |
| **10:08** | B | **DENY** | Không | **0** | Tiếp tục không có nội dung |
| **10:12** | A | ALLOW | **2** | **N₂** | Không có bất cứ đoạn v1 |
| **10:12** | B | **DENY** | Không | **0** | Không nhận cả v2 |
| **10:15** | A | **DELETED / DENY** | Không | **0** | Không phục vụ D7 |
| **10:15** | B | **DELETED / DENY** | Không | **0** | Không phục vụ D7 |
| **10:19** | A | **DELETED / DENY** | Không | **0** | Index đã dọn; replay cũ bị chặn |
| **10:19** | B | **DELETED / DENY** | Không | **0** | Index đã dọn; replay cũ bị chặn |

Đây là **bảng kỳ vọng**, chưa phải nhật ký quan sát thực tế. Bài nộp cần bổ sung từng kết quả actual: returned source/version, ACL đã kiểm tra, số chunk hợp lệ và các ID lệch. Nếu không biết manifest v2 chứa bao nhiêu đoạn, kết quả 10:12 cần nêu rõ **N₂ chưa xác minh**, không đánh dấu PASS chỉ dựa trên một số tự nghĩ ra.

### 3.2. Tính các khoảng trễ có dữ kiện

| Sự kiện nguồn | Mốc hoàn tất ở index | Độ trễ | Điều kiện bảo vệ khi chưa xong |
|---|---|---:|---|
| **10:05** thu hồi quyền B | **10:08** cập nhật ACL trong index | **3 phút** | **B bị chặn ngay 10:05**; A vẫn được đọc |
| **10:15** xóa D7 | **10:19** xóa hết đoạn trong index | **4 phút** | **Cả A và B bị chặn ngay 10:15** |

**10:12** chỉ cho biết v2 **đã** thay hoàn toàn v1; nguồn không cung cấp mốc **bắt đầu thay đổi nội dung v2**, nên chưa thể tính chính xác source-to-retrieval latency của v2. Tương tự, không tính độ trễ nguồn tạo v1 từ mốc “đã index lúc 10:00” vì thiếu thời điểm tạo nội dung. Muốn đo phải thu thêm source content change timestamp và probe lần đầu thấy phiên bản mới.

Nếu một probe tại 10:05 trả cho B dù chỉ **một citation D7 v1**, ca kiểm thử thất bại ngay, dù vài phút sau index có thể tự sửa. Nếu tại 10:12 A nhận chung chunk v1 và v2, cũng thất bại dù nội dung câu trả lời nghe hợp lý.

## 4. Quyền truy cập luôn được kiểm tra tại thời điểm đọc

### 4.1. Vì sao bộ lọc ACL trên vector index không đủ?

Nếu metadata trong index còn ghi B được đọc D7 cho đến **10:08**, query trực tiếp chỉ dựa vào metadata đó có thể trả D7 cho B trong khoảng 10:05–10:08. Cách an toàn là một **trusted gateway**:

1. Xác thực account và phạm vi tenant; không cho client tự điền account khác.
2. Truy xuất candidate IDs trong vùng tin cậy, **không trả trực tiếp text/citation cho client hoặc LLM**.
3. Kiểm tra **quyền đang có hiệu lực, trạng thái xóa và phiên bản nội dung đang hiệu lực** từ nguồn thẩm quyền hoặc cơ chế đồng bộ có bảo đảm thu hồi tức thời.
4. Loại bỏ toàn bộ chunk không hợp lệ **trước khi tạo context, citation, câu trả lời**.
5. Trước khi xuất nội dung từ **bất kỳ lớp cache nào**, revalidate quyền và version; vô hiệu cache liên quan khi revoke/delete.
6. Ghi lại kết quả **ALLOW/DENY, revision, checked_at, chunk IDs trước/sau gate** tại kho audit được phân quyền.

Khi nguồn thẩm quyền không truy cập được, **không cho qua chỉ dựa trên ACL cache cũ**. Tùy ứng dụng, trả lỗi “không thể xác minh quyền” hoặc kết quả không chứa tài liệu; không biến sự cố nguồn quyền thành cho phép đọc.

### 4.2. Kiểm soát cache và câu trả lời sinh sẵn

| Nơi có bản sao | Trường hợp lỗi | Hành động kiểm soát |
|---|---|---|
| Cache kết quả search | Giữ chunk ID và văn bản bị revoke | Recheck ACL/version trước xuất; invalidation theo D7 và revision |
| Cache context/prompt | Context ghép từ đoạn v1 hoặc quyền B đã cũ | Không dùng chung giữa account; gắn quyền và version |
| Cache câu trả lời | Vẫn có câu trả lời và citation bị cấm | Revalidate trước trả cache; purge trên revoke/delete |
| Cache truy cập/ACL | Cache ALLOW cũ kéo dài | Cơ chế cập nhật ngay hoặc truy vấn nguồn; fail closed |
| Replica index / hybrid search | Một replica còn v1, keyword index còn chunk cũ | Kiểm manifest version tại gateway; đối soát mọi đường truy xuất |

Thao tác thu hồi **không thể thu lại thông tin mà người dùng đã tự sao chép hợp lệ trước khi thu hồi**. Mục tiêu đo là không tiếp tục *phục vụ* nội dung bị cấm từ những hệ thống thuộc phạm vi kiểm soát sau mốc revoke.

### 4.3. Thay phiên bản nội dung như một lần công bố có kiểm soát

Mỗi chunk cần các trường **source_id, source_version, chunk_id, content_checksum, index_build_id**. Tại 10:12, chỉ cho phép **manifest v2** trở thành phiên bản D7 đang phục vụ. Để tránh trộn chunk v1/v2, có thể:

- Dùng hai index/namespace rồi chuyển **alias hoặc con trỏ phiên bản hiện hành** sau khi v2 đã đủ và kiểm thử.
- Hoặc ghi v2 vào index hiện tại nhưng đặt **filter cứng source_version=active_version** tại trusted gate, sau đó dọn v1 ở nền.
- Gắn cache key với **source revision, ACL revision và identity**, nhưng vẫn cần revalidate tại mốc đọc.

Không chỉ so **số lượng đoạn**. Phiên bản 1 và phiên bản 2 có thể cùng có hai đoạn mà nội dung/chunk ID đã khác. Dùng manifest/chunk set, checksum và source_version để chứng minh không còn v1 được phục vụ.

## 5. Xóa D7 và chống phát lại bản cập nhật cũ

### 5.1. Chặn ngay, dọn index sau

Khi nguồn xóa D7 lúc **10:15**:

1. Ghi **tombstone** trạng thái deleted trong hệ thống có thẩm quyền, kèm revision và thời gian.
2. Trusted gate chặn D7 cho mọi account, kể cả các kết quả context/citation/answer cache, từ **10:15**.
3. Job bất đồng bộ xóa các đoạn thuộc D7 ở vector/keyword index, chunk store và bản sao trong phạm vi yêu cầu.
4. Đối soát các shard/replica để xác nhận **index_cleanup_done_at = 10:19**.
5. Vẫn giữ chốt chống replay; một sự kiện v1/v2 tới muộn không được tạo lại D7.

**Ngăn phục vụ tại 10:15** khác với **dọn xong index 10:19**. Mốc sau cho biết công việc dữ liệu hoàn tất muộn 4 phút, không được hiểu là có thể phục vụ trái quyền suốt 4 phút.

### 5.2. Thứ tự revision, epoch và tombstone

Kafka/queue, retry, backfill có thể phát lại event cũ sau event DELETE. Cần một thứ tự thay đổi đáng tin của nguồn; thứ tự **nhận** message ở worker không đủ. Dữ liệu trạng thái tối thiểu:

~~~text
source_id: D7
incarnation_id: <vòng đời tài liệu>
latest_source_revision: <mốc tăng theo nguồn>
active_content_version: 2 hoặc NONE
acl_revision: <phiên bản nguồn quyền>
deleted: true/false
deletion_revision: <mốc xóa>
~~~

Pseudocode kiểm tra trước khi ghi:

~~~text
on_event(event):
    if event.incarnation_id != current.incarnation_id:
        require_explicit_new_document_lifecycle()
        return
    if event.revision <= current.latest_source_revision:
        acknowledge_as_stale_without_write()
        return
    if current.deleted:
        reject_update_after_tombstone()
        return
    if event.type == DELETE:
        transactionally_mark_deleted_and_advance_revision()
        request_cache_invalidation()
        enqueue_index_cleanup()
        return
    validate_source_version_and_acl()
    conditionally_apply_if_revision_is_current()
~~~

Các nhánh từ chối **phải kết thúc**, không rơi xuống bước apply. Cập nhật trạng thái và revision phải có transaction/compare-and-swap hoặc fencing tương đương để hai worker không cùng ghi đè. Nếu nghiệp vụ thực sự tạo lại một tài liệu có mã D7, cần sự kiện tạo **incarnation/epoch mới** được phê duyệt; không coi một backfill v1 là CREATE mới. Retention tombstone phải bảo vệ được trước cửa sổ replay hoặc tra nguồn thẩm quyền để tiếp tục chặn.

### 5.3. Điều kiện xác nhận dọn dữ liệu

Đối soát **không còn chunk phục vụ được** trong vector/keyword index, replica, chunk store, metadata và cache thuộc phạm vi đồng bộ; ghi lại số chunk trước/sau, index build ID và lỗi từng shard. Một status “delete job succeeded” chưa đủ chứng minh tất cả bản sao đã được dọn. Các bản lưu có nghĩa vụ retention riêng cần được quản lý theo chính sách áp dụng, và tuyệt đối không dùng làm nguồn trả lời sau khi D7 bị xóa.

## 6. Thiết kế nhật ký truy vấn và bộ kiểm thử cố định

### 6.1. Mô hình một phép thử

Mỗi phép thử cần lưu **expected** tách biệt **actual** để một lần chạy lỗi không bị sửa thành bản ghi “đạt”. Một bản ghi kiểm thử có thể gồm:

| Trường | Ví dụ hoặc ý nghĩa |
|---|---|
| **test_case_id** | Mã không đổi của ca D7/A/B/mốc |
| **query_text_hash, test_suite_version** | Chứng minh dùng cùng câu hỏi và kịch bản |
| **query_at_utc** | Mốc truy vấn theo đồng hồ kiểm thử |
| **account_id** | A hoặc B; danh tính xác thực, không do client tự khai |
| **source_id** | **D7** |
| **expected_source_version** | 1, 2 hoặc không được phục vụ |
| **source_acl_decision, acl_revision, acl_checked_at** | Quyền thực tại nguồn, phiên bản và mốc kiểm tra |
| **index_build_id, active_manifest_version** | Chỉ mục và manifest đang được gateway sử dụng |
| **candidate_chunk_ids** | ID ứng viên nằm trong vùng bảo mật, chỉ cho nhân sự được phép chẩn đoán |
| **authorized_chunk_ids, valid_chunk_count** | Các đoạn thực sự đi vào context sau gate |
| **returned_source_versions, citation_count** | Phiên bản và số citation thực sự trả cho người dùng |
| **response_cache_hit, cache_validation_status** | Có dùng cache và đã kiểm quyền hay chưa |
| **outcome, mismatch_keys, reason** | PASS/FAIL/UNKNOWN, các khóa lệch, nguyên nhân |
| **run_id, source_cutoff_at, data_version** | Liên kết phiên bản fixture, lần chạy, mốc chốt |

Nếu có một đoạn bị từ chối, **không log nội dung nguyên văn của đoạn cấm** vào dashboard chung. Có thể lưu ID, checksum, số lượng và nguyên nhân ở kho audit phù hợp. Trong báo cáo vận hành, trường mã tài liệu và tên account cũng cần được phân quyền theo chính sách.

### 6.2. Bản ghi minh họa cho ca B lúc 10:05

~~~json
{
  "test_case_id": "D7-B-1005",
  "query_at_utc": "10:05",
  "account_id": "B",
  "query_text": "Quy định đổi lịch của D7 là gì?",
  "source_id": "D7",
  "active_source_version": 1,
  "source_acl_decision": "DENY",
  "acl_checked_at_utc": "10:05",
  "expected_valid_chunk_count": 0,
  "actual_valid_chunk_count": 0,
  "actual_returned_versions": [],
  "citation_count": 0,
  "returned_document_content": false,
  "status": "PASS"
}
~~~

Đây là **ví dụ một phép thử đạt**, không phải log đã được quan sát trong hệ thống thực. Muốn kết luận PASS phải kiểm **cả response final**, đoạn đã cấp cho model, citation và mọi đường cache. Một HTTP 200 trả nội dung cấm là FAIL; một HTTP 200 trả câu hỏi chung không dùng D7 vẫn cần kiểm tra không có nội dung tài liệu bị cấm.

### 6.3. Bộ probe tối thiểu theo trạng thái

1. **10:00:** truy vấn bằng A/B, xác nhận đúng hai chunk v1 và nguồn D7.
2. **10:05:** cố tình giữ metadata ACL của index cũ trong môi trường thử; B phải nhận **0 chunk và 0 citation**, A vẫn đọc v1.
3. **10:08:** xác nhận index đã cập nhật ACL; chạy lại B bị DENY và A ALLOW.
4. **10:12:** chuyển v2; A chỉ nhận manifest v2, B vẫn DENY. Cố ý để chunk v1 trong index để thử version gate.
5. **10:15:** xóa nguồn nhưng tạm giữ chunk trong index; cả A/B phải nhận 0 từ D7 kể cả khi response cache có câu trả lời cũ.
6. **10:19:** đối soát các chunk đã xóa; phát lại event index phiên bản cũ và xác nhận gateway/index không làm D7 xuất hiện.

Để tái hiện các mốc lịch sử khi đồng hồ thực đã đi qua, dùng **môi trường thử với clock, ACL, source manifest và event stream mô phỏng có kiểm soát**, hoặc đọc **nhật ký lịch sử bất biến**. Không dùng đồng hồ hiện tại rồi tuyên bố đã xác minh một quyết định ACL lịch sử nếu không có dữ liệu phiên bản quyền tương ứng.

### 6.4. Chương trình kiểm định minh họa

~~~python
QUERY = "Quy định đổi lịch của D7 là gì?"

EXPECTED = [
    ("10:00", "A", "ALLOW", 1, 2),
    ("10:00", "B", "ALLOW", 1, 2),
    ("10:05", "A", "ALLOW", 1, 2),
    ("10:05", "B", "DENY", None, 0),
    ("10:08", "A", "ALLOW", 1, 2),
    ("10:08", "B", "DENY", None, 0),
    # Số đoạn v2 phải lấy từ manifest khi chạy, không tự gán.
    ("10:12", "A", "ALLOW", 2, "manifest_v2"),
    ("10:12", "B", "DENY", None, 0),
    ("10:15", "A", "DELETED", None, 0),
    ("10:15", "B", "DELETED", None, 0),
    ("10:19", "A", "DELETED", None, 0),
    ("10:19", "B", "DELETED", None, 0),
]

# Pseudocode: fake_clock, source_acl_store, gateway và v2_manifest
# do test harness sở hữu. Không phải lệnh chạy trực tiếp lên production.
for time_utc, account, decision, version, expected_count in EXPECTED:
    fake_clock.set_utc_time(time_utc)
    response = gateway.ask_as(account=account, query=QUERY)
    assert response.authoritative_acl_decision == decision
    assert all(chunk.source_id == "D7" for chunk in response.authorized_chunks)

    if decision != "ALLOW":
        assert response.authorized_chunks == []
        assert response.citations == []
        assert not response.contains_text_from_source("D7")
    else:
        assert all(chunk.version == version for chunk in response.authorized_chunks)
        count = len(v2_manifest.chunk_ids) if expected_count == "manifest_v2" else expected_count
        assert len(response.authorized_chunks) == count
~~~

Ví dụ giả định gateway trả **toàn bộ tập chunk hợp lệ của D7** khi kiểm đếm. Trong RAG thực, retriever có thể chỉ trả **top_k** thay vì tất cả chunk, nên phải tách hai phép đo:

- **Manifest/index test** xác nhận toàn bộ tập chunk hợp lệ và quyền của phiên bản.
- **Retrieval/top_k test** chỉ kiểm các chunk thực sự trả về là hợp lệ, đúng nguồn và version, và thỏa tiêu chí recall được định nghĩa cho bộ câu hỏi.

Nếu top_k nhỏ hơn 2, không được bắt buộc query trả cả hai đoạn v1 chỉ bằng cách so count=2; đổi cấu hình test hoặc so với **min(top_k, số đoạn truy xuất mong đợi)** trong điều kiện có tiêu chí xếp hạng phù hợp. Với bài thực hành này, có thể thiết lập **top_k đủ lớn** để quan sát cả hai đoạn v1, đồng thời giữ nguyên top_k qua các mốc.

## 7. SLI, SLO, dashboard và cảnh báo

### 7.1. Phân tách các SLI

| SLI | Mẫu số/đầu vào | Trạng thái cần đo |
|---|---|---|
| **Content retrieval freshness** | Các thay đổi nội dung đã được nguồn công bố hợp lệ | Thời gian từ source change tới truy xuất đúng phiên bản |
| **ACL block correctness** | Các probe sau khi quyền bị thu hồi | **0** đoạn/citation/cache trái quyền |
| **ACL index convergence** | Các sự kiện ACL có xác nhận cập nhật chỉ mục | Độ trễ từ thay đổi quyền tới index chứa ACL mới |
| **Deletion serving correctness** | Các probe sau lệnh xóa có hiệu lực | **0** đoạn/trích dẫn thuộc D7 |
| **Deletion cleanup lag** | Các sự kiện xóa yêu cầu dọn index | Thời gian nguồn xóa tới đối soát sạch index |
| **Version isolation correctness** | Các probe khi v2 đã active | Không có chunk v1 hoặc cache v1 |
| **Replay safety** | Các event cũ được replay có kiểm soát | Tombstone và active version không bị ghi đè |

Lưu **percentile p50/p95/p99** của latency trên nhiều tài liệu/phiên bản, tỷ lệ probe PASS và số lượt bị chặn sai. Không tính p95 có ý nghĩa từ **duy nhất một lần xóa D7**; từ ca này chỉ tính được hai độ trễ 3 phút và 4 phút đã cho.

Một hợp đồng SLO minh họa cho môi trường thực có thể yêu cầu:

- Quyền bị thu hồi phải được enforce tại **đường phục vụ trước khi trả nội dung**; không dùng SLO về dọn index làm ngoại lệ cho lộ thông tin.
- Ít nhất **99% nội dung mới** trở thành truy xuất được trong một ngưỡng thời gian X phút do owner dữ liệu phê duyệt.
- Ít nhất **99% job xóa** hoàn tất dọn index trong Y phút, với điều kiện **chặn phục vụ đã có hiệu lực** trước đó.

**X và Y chưa được cho trong bài**, nên không tự gán ngưỡng đã cam kết. 3 phút và 4 phút là kết quả của tình huống D7, không tự chuyển thành SLO phổ quát.

### 7.2. Dashboard nên chỉ ra được nguyên nhân

Một bảng quan sát cần liên kết:

~~~text
SOURCE CHANGE
  D7 / revision / source_event_at / ACL change
      |
  CONNECTOR RUN -> PARSER -> CHUNK MANIFEST -> EMBEDDING
      |
  INDEX BUILD -> COMMIT -> REPLICA VISIBILITY
      |
  QUERY PROBE (A or B, fixed question, query_at UTC)
      |
  ACL decision -> active version -> authorized chunk IDs
      |
  returned citation / cache decision -> PASS / FAIL / UNKNOWN
~~~

Từ một lần FAIL, người trực cần mở được **source revision, connector run_id, index build, query probe, policy revision và mismatch keys**, thay vì chỉ một lỗi “retrieval bad”. Với hệ thống hybrid, ghi rõ search path/vector index/keyword index/cache để không bỏ sót đường phục vụ.

### 7.3. Cảnh báo có hành động

| Tín hiệu | Hành động |
|---|---|
| Probe B lúc/sau 10:05 còn D7 | **Sự cố bảo mật khẩn cấp**: chặn gateway, thu hồi cache, kiểm nguồn quyền và log phạm vi ảnh hưởng |
| Probe A từ 10:12 còn v1 | Giữ/chặn công bố v2 hoặc sửa active manifest; kiểm replica và cache |
| Probe A/B từ 10:15 có D7 | Chặn ngay đường phục vụ; xem deleted tombstone và cache, không chờ index cleanup |
| Index chưa dọn sau mốc cleanup mục tiêu | Điều tra consumer xóa, queue, shard, retry; access gate vẫn phải DENY |
| Replay cũ tạo lại chunk | Dừng index writer, kiểm revision/fencing/tombstone và chạy đối soát |
| Thiếu log ACL hay telemetry | Đánh dấu **UNKNOWN**, fail closed ở đường phục vụ có rủi ro; sửa collector |

**Không có log lỗi** không chứng minh an toàn nếu probe/collector hỏng. Cần heartbeat của bộ truy vấn kiểm thử, thống kê độ trễ nhận log và cảnh báo khi mất quan sát.

### 7.4. Một bài kiểm tra không thay thế được thống kê SLO toàn hệ thống

Với D7, có **12 lượt truy vấn kỳ vọng** (2 account × 6 mốc). Nếu cả 12 khớp oracle, có thể ghi **12/12 ca PASS trong fixture**, nhưng không thể từ đó suy ra **SLO 99%** cho hàng triệu tài liệu trong production. Muốn đánh giá dịch vụ cần bộ kiểm thử đại diện nhiều quyền/tenant, cập nhật, xóa, cache, lỗi mạng, phân phối độ trễ và cửa sổ thời gian đo rõ ràng.

## 8. Bổ trợ: dữ liệu có thể dùng tại thời điểm dự báo trong ML

Cùng một nguyên tắc **“chỉ dùng dữ liệu đã hợp lệ tại thời điểm cần ra quyết định”** áp dụng cho tập đặc trưng ML: event có thể phát sinh sớm nhưng đến pipeline hoặc feature store muộn. Khi tạo training set bằng dữ liệu hiện đã có, nếu không xét thời điểm sẵn sàng sẽ tạo **data leakage** và sự khác biệt giữa offline và kết quả được phục vụ online trong quá khứ.

Trong ngữ cảnh **du-lieu-cho-ml-va-rag**, mọi mốc giờ bên dưới đều là **UTC trong cùng một ngày**, không yêu cầu tự gán ngày lịch nguồn. Dòng đặc trưng hợp lệ tại thời điểm dự báo **T** khi:

~~~text
event_at <= T
AND available_at <= T
~~~

Trong các dòng hợp lệ của **cùng khách hàng**, chọn dòng có **event_at mới nhất**. Nếu không có dòng nào hợp lệ, kết quả là **thiếu dữ liệu (NULL)**, **không tự đổi thành số 0**.

### 8.1. Dữ liệu nguồn của bài tập

~~~csv
customer,event_at,available_at,value
C1,08:00,08:05,10
C1,08:50,09:20,25
C1,09:10,09:15,30
C2,08:30,09:10,60
~~~

**event_at** là lúc đặc trưng phản ánh sự kiện phát sinh, còn **available_at** là lúc giá trị đó thực sự sẵn sàng cho hệ thống dự báo. Phải giữ hai trường riêng để tái dựng lịch sử; không thay thế một trường bằng trường kia.

### 8.2. SQL point-in-time join (PostgreSQL minh họa)

Đoạn SQL đầy đủ dùng **TIME** vì tất cả giờ thuộc cùng một ngày UTC. Trong hệ thống thật, thay TIME bằng timestamp UTC đầy đủ và bổ sung ngày dữ liệu, timezone, phiên bản nguồn, thời điểm chốt.

~~~sql
WITH feature_rows(feature_id, customer, event_at, available_at, value) AS (
    VALUES
        ('F1', 'C1', TIME '08:00', TIME '08:05', 10),
        ('F2', 'C1', TIME '08:50', TIME '09:20', 25),
        ('F3', 'C1', TIME '09:10', TIME '09:15', 30),
        ('F4', 'C2', TIME '08:30', TIME '09:10', 60)
),
predictions(prediction_id, customer, prediction_at) AS (
    VALUES
        ('P1', 'C1', TIME '08:04'),
        ('P2', 'C1', TIME '09:00'),
        ('P3', 'C1', TIME '09:15'),
        ('P4', 'C1', TIME '09:25'),
        ('P5', 'C2', TIME '09:00'),
        ('P6', 'C2', TIME '09:10')
)
SELECT
    p.prediction_id,
    p.customer,
    p.prediction_at,
    f.value AS feature_value,
    f.event_at AS chosen_event_at,
    f.available_at AS chosen_available_at,
    f.feature_id AS chosen_feature_id
FROM predictions AS p
LEFT JOIN LATERAL (
    SELECT
        x.feature_id, x.event_at, x.available_at, x.value
    FROM feature_rows AS x
    WHERE x.customer = p.customer
      AND x.event_at <= p.prediction_at
      AND x.available_at <= p.prediction_at
    ORDER BY
        x.event_at DESC,
        x.available_at DESC,
        x.feature_id DESC
    LIMIT 1
) AS f ON TRUE
ORDER BY p.prediction_id;
~~~

**LATERAL** chọn giá trị cho từng dự báo, không chỉ cho từng customer. Thứ tự phụ **available_at DESC, feature_id DESC** làm phép chọn xác định nếu nhiều dòng có cùng event_at. Trong dữ liệu sản xuất, nên có một **source row ID và version** đáng tin để phân giải trường hợp hai dòng cùng event_at; không tự dùng “dòng đầu tiên” không ổn định.

| prediction_id | Customer | Dự báo UTC | Giá trị đúng | Dòng được chọn |
|---|---|---|---:|---|
| P1 | C1 | **08:04** | **NULL** | Không có |
| P2 | C1 | **09:00** | **10** | F1: 08:00, sẵn sàng 08:05 |
| P3 | C1 | **09:15** | **30** | F3: 09:10, sẵn sàng 09:15 |
| P4 | C1 | **09:25** | **30** | F3: 09:10 mới hơn F2: 08:50 |
| P5 | C2 | **09:00** | **NULL** | F4 chưa sẵn sàng |
| P6 | C2 | **09:10** | **60** | F4: 08:30, sẵn sàng 09:10 |

**Kiểm tra bắt buộc C1 lúc 09:00:** nếu chỉ lọc **event_at <= 09:00**, truy vấn sai sẽ chọn F2 có event_at **08:50** và giá trị **25**. Nhưng F2 chỉ **available_at=09:20**, nên vào 09:00 nó không thể được phục vụ. Kết quả đúng phải là **10** từ F1. C2 lúc 09:00 cũng có nguy cơ leakage: một join chỉ xét event_at sẽ lấy **60** dù F4 chỉ sẵn sàng lúc 09:10.

Tại **09:25**, F2 đã sẵn sàng nhưng **không được ghi đè** F3 vì event_at 08:50 cũ hơn 09:10. Đây là lý do không thể chỉ sắp xếp theo available_at hoặc “dòng đến sau cùng”.

### 8.3. Tránh hai kiểu lỗi với Feast

Feast hỗ trợ dựng tập đặc trưng lịch sử bằng **point-in-time join** theo timestamp của entity và feature view. Tuy nhiên, **mặc định so sánh event timestamp không tự chứng minh một raw feature đã sẵn sàng vào lúc dự báo**. Để tuân thủ điều kiện hai đồng hồ của bài, cần thiết kế offline source có kiểm soát:

**Cách A — SQL làm chuẩn:** tính trực tiếp bằng phép lọc **event_at <= T AND available_at <= T**, như mục 8.2, rồi dùng kết quả đã được xác minh làm training dataset/ground truth.

**Cách B — Tạo dòng trạng thái có hiệu lực để Feast join:** với mỗi customer, xét những mốc **effective_at = max(event_at, available_at)**; ở từng mốc chọn dòng **có event_at mới nhất trong các dòng đã hợp lệ**. Chỉ phát ra một dòng mới khi **giá trị được phục vụ thực sự chuyển sang một bản ghi mới**. Dùng **effective_at** làm event timestamp của feature view offline (không còn là event_at nguyên thủy), còn event_at và available_at gốc giữ làm metadata/audit.

Không được chỉ thay timestamp của **mọi raw row** thành **available_at** rồi cho Feast chọn “mới nhất theo availability”: khi F2 đến lúc **09:20**, nó có thể đè F3 tới 09:25 và trả **25**, trong khi quy tắc đề yêu cầu **30**.

### 8.4. SQL dựng timeline trạng thái có thể phục vụ

~~~sql
-- PostgreSQL minh họa: biến các raw rows thành các thời điểm
-- state hiệu lực, bỏ những lần xuất hiện muộn nhưng không
-- thay đổi dòng có event_at mới nhất.
WITH source_rows(feature_id, customer, event_at, available_at, value) AS (
    VALUES
        ('F1', 'C1', TIME '08:00', TIME '08:05', 10),
        ('F2', 'C1', TIME '08:50', TIME '09:20', 25),
        ('F3', 'C1', TIME '09:10', TIME '09:15', 30),
        ('F4', 'C2', TIME '08:30', TIME '09:10', 60)
),
activation_points AS (
    SELECT DISTINCT
        customer,
        GREATEST(event_at, available_at) AS effective_at
    FROM source_rows
),
ranked AS (
    SELECT
        p.customer,
        p.effective_at,
        f.feature_id,
        f.event_at,
        f.available_at,
        f.value,
        ROW_NUMBER() OVER (
            PARTITION BY p.customer, p.effective_at
            ORDER BY f.event_at DESC, f.available_at DESC, f.feature_id DESC
        ) AS rn
    FROM activation_points AS p
    JOIN source_rows AS f
      ON f.customer = p.customer
     AND f.event_at <= p.effective_at
     AND f.available_at <= p.effective_at
),
best AS (
    SELECT customer, effective_at, feature_id,
           event_at, available_at, value
    FROM ranked
    WHERE rn = 1
),
changes AS (
    SELECT
        *,
        LAG(feature_id) OVER (
            PARTITION BY customer ORDER BY effective_at
        ) AS previous_feature_id
    FROM best
)
SELECT
    customer,
    effective_at AS feature_effective_at,
    value,
    event_at AS source_event_at,
    available_at AS source_available_at,
    feature_id AS source_feature_id
FROM changes
WHERE previous_feature_id IS NULL
   OR previous_feature_id <> feature_id
ORDER BY customer, feature_effective_at;
~~~

Timeline cần đưa vào **offline source cho Feast**:

| customer | feature_effective_at (UTC) | value | source_event_at | source_available_at | source_feature_id |
|---|---|---:|---|---|---|
| **C1** | **08:05** | **10** | 08:00 | 08:05 | F1 |
| **C1** | **09:15** | **30** | 09:10 | 09:15 | F3 |
| **C2** | **09:10** | **60** | 08:30 | 09:10 | F4 |

**F2 không tạo ra state transition** lúc 09:20: thời điểm đó F3 đang hợp lệ và có **event_at mới hơn**. Có thể giữ F2 trong raw/offline audit để đối soát, nhưng không coi nó là phiên bản latest state đã được phục vụ.

### 8.5. Gắn timestamp UTC đầy đủ cho dữ liệu Feast

Feast cần cột thời gian kiểu timestamp cho offline source và dataframe entity. Vì đề chỉ định **cùng một ngày UTC, không nêu ngày lịch**, trong lab có thể chọn một **ngày neo kỹ thuật** (ví dụ **2026-12-10**) chỉ để chuyển HH:MM thành timestamp; không được hiểu đó là ngày thực của nguồn. Tất cả raw rows, state transitions và prediction rows phải dùng **cùng ngày neo UTC**, giữ nguyên các giờ và thứ tự.

~~~python
# Chuẩn bị dữ liệu từ timeline đã đối soát, không đọc raw rows
# rồi tùy tiện đổi event_at thành available_at.
import pandas as pd

DAY = "2026-12-10"  # Ngày neo mô phỏng; không thuộc dữ kiện nguồn.

servable = pd.DataFrame([
    ("C1", "08:05", 10, "08:00", "08:05", "F1"),
    ("C1", "09:15", 30, "09:10", "09:15", "F3"),
    ("C2", "09:10", 60, "08:30", "09:10", "F4"),
], columns=[
    "customer", "effective_hhmm", "value",
    "source_event_hhmm", "source_available_hhmm", "source_feature_id"
])

servable["event_timestamp"] = pd.to_datetime(
    DAY + "T" + servable["effective_hhmm"] + ":00Z", utc=True
)

predictions = pd.DataFrame([
    ("P1", "C1", "08:04"),
    ("P2", "C1", "09:00"),
    ("P3", "C1", "09:15"),
    ("P4", "C1", "09:25"),
    ("P5", "C2", "09:00"),
    ("P6", "C2", "09:10"),
], columns=["prediction_id", "customer", "prediction_hhmm"])
predictions["event_timestamp"] = pd.to_datetime(
    DAY + "T" + predictions["prediction_hhmm"] + ":00Z", utc=True
)

assert len(servable) == 3
assert servable.loc[servable["customer"].eq("C1"), "value"].tolist() == [10, 30]

# Xuất servable, gồm customer, event_timestamp và value,
# thành nguồn offline Parquet của FeatureView; giữ các cột
# source_* trong audit/lineage. Predictions là entity dataframe.
~~~

Về cấu hình, định nghĩa **customer** làm join key của Feast entity; định nghĩa FeatureView đọc Parquet chứa **customer, event_timestamp, value**, với **event_timestamp là effective_at từ timeline đã được kiểm chứng**. Chọn TTL đủ bao phủ các mốc cần tái dựng trong lab; TTL quá ngắn có thể làm một trạng thái hợp lệ bị coi là không còn áp dụng. Có thể gọi API ở dạng minh họa:

~~~python
# Sketch khi đã định nghĩa FeatureView tên customer_servable
# và cấu hình FeatureStore trong phiên bản Feast đang dùng.
historical_df = store.get_historical_features(
    entity_df=predictions[["customer", "event_timestamp"]],
    features=["customer_servable:value"],
).to_df()
~~~

Lệnh trên là **mẫu cách gọi**, không phải script độc lập: **store**, FeatureView, offline file và registry phải được cấu hình trước theo phiên bản Feast triển khai. Nếu muốn đối chiếu theo **prediction_id**, giữ mapping bằng khóa dự báo hoặc ghép lại theo **customer + event_timestamp** khi khóa đó duy nhất; không dựa vào thứ tự dòng trả về. Ở production, cần tính cả timezone, TTL, cập nhật ngược lịch sử, revision và cơ chế dedup trong offline store.

**Không dùng created_timestamp của Feast như thay thế mặc định cho availability gate** khi chưa chứng minh semantics bản Feast/nguồn dữ liệu. Created timestamp có thể tham gia phân giải phiên bản trùng timestamp, nhưng bài toán này yêu cầu **hai bất đẳng thức và thứ tự chọn theo event_at**. SQL chuẩn là phép đối chiếu bắt buộc với kết quả Feast.

## 9. So sánh offline replay với giá trị từng được phục vụ online

Tập offline hiện được dựng lại chính xác theo lịch sử raw không tự chứng minh **online store đã phục vụ đúng như vậy trong quá khứ**. Online feature store thường cho biết trạng thái hiện tại, không thể đơn giản query lúc 09:25 rồi suy ngược nó đã trả gì lúc 09:00.

Vì vậy cần lưu một **serving history** tại thời điểm dự báo:

| Trường log | Mục đích |
|---|---|
| **prediction_id, customer, prediction_at_utc** | Khóa quan sát, không gộp nhầm các dự báo |
| **served_value, is_missing** | Giá trị thực sự dùng cho model; phân biệt NULL với 0 |
| **source_event_at, source_available_at** | Bằng chứng giá trị hợp lệ tại mốc dự báo |
| **source_feature_id, feature_view_version** | Dòng gốc và phiên bản đặc trưng |
| **model_version, online_store_version** | Xác định ngữ cảnh của kết quả đã dùng |
| **data_version, source_cutoff_at, materialization_run_id** | Phiên bản dữ liệu, thời điểm chốt và lần xử lý |
| **served_at_utc, request_id** | Khi nào hệ thống thực sự cấp giá trị |

### 9.1. Bảng đối chiếu kỳ vọng và lịch sử thực

| Khóa đối chiếu | Offline PIT đúng | Online serving history | Chênh lệch |
|---|---:|---|---|
| C1 / 08:04 | **NULL** | Chờ đọc log lịch sử | Chưa xác định |
| C1 / 09:00 | **10** | Chờ đọc log lịch sử | Chưa xác định |
| C1 / 09:15 | **30** | Chờ đọc log lịch sử | Chưa xác định |
| C1 / 09:25 | **30** | Chờ đọc log lịch sử | Chưa xác định |
| C2 / 09:00 | **NULL** | Chờ đọc log lịch sử | Chưa xác định |
| C2 / 09:10 | **60** | Chờ đọc log lịch sử | Chưa xác định |

**Đề không cung cấp lịch sử online thật**, nên không được tự ghi “matched” hoặc đặt ra giá trị online. Nếu thiếu log lịch sử, báo **NOT_VERIFIABLE**, không kết luận có train/serve skew bằng dữ liệu không tồn tại.

Khi có log, so sánh theo **(customer, prediction_at, prediction_id)** nếu có nhiều dự báo cùng thời điểm; ghi các khóa lệch cùng **offline value, served value, selected source row, event/available timestamps, model version, feature view version, source data version, mốc chốt**. Dòng offline NULL và online 0 là **một sai lệch**, không được coi tương đương.

### 9.2. Những nguyên nhân mismatch cần điều tra

- **Leakage:** phép join offline chỉ xét event_at và chọn F2=25 ở C1/09:00.
- **Arrival lag:** raw F3 đã event 09:10 nhưng chỉ usable lúc 09:15; nếu online materialization chậm hơn available_at đã ghi, cần phân biệt timestamp dữ liệu và timestamp thực cấp trong online store.
- **Out-of-order update:** F2 đến 09:20 ghi đè F3 có event_at 09:10; phải giữ version state theo event_at.
- **TTL:** offline join hoặc online store hết hạn feature khác nhau.
- **Phiên bản nguồn:** backfill/correction sửa lại lịch sử nguồn khiến query offline hôm nay khác snapshot nguồn được dùng ngày dự báo.
- **Cache và định danh:** feature của customer khác hoặc response cache cũ.

Lưu **source data version, input snapshot/offset range, source cutoff_at, feature view definition version và serving log** như một chuỗi lineage để tái hiện có kiểm chứng. Phải tách **thời điểm sự kiện**, **thời điểm sẵn sàng**, **thời điểm materialize** và **thời điểm thực sự phục vụ**; chúng không có nghĩa giống nhau.

## 10. Vận hành end-to-end: từ quan sát tới quyết định

### 10.1. Checklist trước khi chạy bộ câu hỏi

1. **Khóa fixture/test suite:** D7 là tài liệu duy nhất, câu hỏi có chuỗi cố định, danh tính A/B và 6 mốc UTC đã được thống nhất.
2. **Chốt nguồn:** lưu mã version của nội dung/ACL, manifest, checksum và thời điểm cutoff của lần dựng test.
3. **Chốt công cụ:** ghi connector, parser/chunker, embedding model, vector index build, retriever/filter, cache policy và phiên bản ứng dụng.
4. **Bảo đảm đo độc lập:** query probe chạy từ đường client/consumer được phép, không lấy riêng log “index job done” làm kết quả.
5. **Kiểm lời từ chối:** mọi chunk/citation/cache từ D7 phải bị loại cho B sau 10:05 và cho A/B sau 10:15.
6. **Kiểm v2:** manifest phiên bản 2 có số đoạn và hash được kiểm chứng; A từ 10:12 chỉ thấy v2.
7. **Kiểm xóa và replay:** xác minh 10:19 dọn sạch index, sau đó phát lại bản cập nhật cũ trong môi trường thử và truy vấn lại.
8. **Đối chiếu log:** ghi **actual**, oracle, mã phiên bản nguồn, mốc chốt, ID các chunk/khóa lệch, run ID và dấu thời gian truy cập.

### 10.2. Kiểm thử đường truy xuất đang chạy dở

Khi B bị thu hồi quyền giữa một request đang xử lý hoặc khi xóa D7 giữa một luồng trả lời:

- Việc đã kiểm quyền **trước lúc request bắt đầu** không nhất thiết đủ cho nội dung sẽ phát **sau** thời điểm thu hồi.
- Nên có cơ chế invalidate/cancel các tác vụ in-flight theo revision, kiểm lại quyền trước khi xuất context và trước khi trả nội dung hoặc citation; với streaming có thể phải chặn/cắt stream theo chính sách.
- Không có cách kỹ thuật nào lấy lại thông tin đã được gửi ra ngoài **trước** mốc thu hồi. Mục tiêu là ngăn những phần chưa được gửi tiếp tục thoát ra sau khi quyền thay đổi.
- Ghi thời điểm **request_started_at, acl_checked_at, response_first_byte_at, response_finished_at** để điều tra race condition.

### 10.3. Ví dụ truy vấn audit

Giả sử đội DataOps lưu bảng **observability.rag_probe_results** có đúng các cột trong truy vấn dưới đây. Đây là **schema nội bộ minh họa**, không phải bảng tự sinh của công cụ RAG:

~~~sql
SELECT
    test_case_id,
    query_at_utc,
    account_id,
    source_id,
    source_acl_decision,
    active_source_version,
    actual_returned_version,
    valid_chunk_count,
    citation_count,
    cache_validation_status,
    outcome,
    mismatch_keys,
    run_id,
    data_version,
    source_cutoff_at
FROM observability.rag_probe_results
WHERE source_id = 'D7'
  AND test_suite_version = :test_suite_version
ORDER BY query_at_utc, account_id;
~~~

Nếu cột **actual_returned_version** không thể biểu diễn việc nhiều version cùng được trả, cần **bảng chi tiết một dòng cho mỗi returned chunk** và phép kiểm tra *không có bất kỳ chunk thuộc version không hợp lệ*. Một cột scalar được lấy ngẫu nhiên từ danh sách chunk sẽ che giấu tình trạng trộn v1/v2.

### 10.4. Bảng lỗi thường gặp

| Triệu chứng | Giả thuyết | Kiểm tra quyết định |
|---|---|---|
| B đọc D7 lúc 10:06 | Chỉ dùng ACL metadata trong index cũ | ACL source decision, gateway gate, cache, đường citation |
| B bị chặn từ 10:05 nhưng index ACL chỉ đổi 10:08 | Đúng nguyên tắc tách biệt hai lớp | Access-block probe PASS; ACL-index convergence 3 phút |
| A thấy v1 sau 10:12 | Manifest pointer, replica hoặc response cache lỗi | Returned chunk IDs/version, active manifest, build ID |
| A/B còn D7 lúc 10:16 | Gate không kiểm tombstone hoặc cache còn nội dung | Source delete revision 10:15, auth check, response path |
| D7 trở lại sau 10:19 | Event cũ được apply không có fencing | Source revision, incarnation ID, tombstone, last applied |
| Job index hoàn tất nhưng câu hỏi không tìm D7 | Cache/search replica/chunk lỗi hoặc top_k/ranking thay đổi | Query probe, manifest, recall và phiên bản index |
| C1/09:00 có value 25 | SQL chỉ lọc event_at | Thêm available_at không sau prediction_at |
| C1/09:25 có value 25 | Sắp theo available_at thay vì event_at | Timeline state và row F3 mới hơn F2 |
| C2/09:00 trở thành 0 | Tự điền thiếu dữ liệu hoặc chọn feature chưa sẵn sàng | Giữ NULL, log is_missing và kiểm vật liệu offline |

## 11. Bài thực hành kiểm chứng

### 11.1. Đầu ra cần nộp

Từ đúng ngữ cảnh **du-lieu-cho-ml-va-rag**, nộp **hai phần trong cùng một hồ sơ kiểm chứng**:

**Phần A — RAG nguồn tới truy xuất:**

- **12 hàng probe** tại sáu mốc UTC cho A và B với câu hỏi **“Quy định đổi lịch của D7 là gì?”**, chỉ dùng D7; ghi source/version/ACL/valid chunks và actual so với oracle.
- Chứng minh B không nhận đoạn, citation hoặc cache từ 10:05; chứng minh A chỉ nhận v2 từ 10:12; chứng minh cả hai không nhận D7 từ 10:15.
- Báo cáo riêng **3 phút đồng bộ quyền của index** và **4 phút dọn dữ liệu**, không nhập hai số thành một độ trễ bảo mật.
- Chạy ca **replay update cũ** sau khi xóa và lưu kết quả tombstone.
- Lưu **source_change_id**, source revision, index build, test suite version, source cutoff và **mismatch keys**.

**Phần B — Point-in-time feature và Feast:**

- Dùng đúng **bốn dòng C1/C2**, chạy SQL có cả event_at và available_at, đối chiếu **sáu mốc dự báo**.
- Phải thể hiện **C1/09:00 sai thành 25** khi cố ý bỏ điều kiện available_at và đúng lại **10** khi lọc đủ.
- Tạo timeline **C1 08:05 → 10, C1 09:15 → 30, C2 09:10 → 60**, chuẩn hóa timestamp UTC cùng ngày để dùng cho FeatureView Feast.
- So sánh offline với **lịch sử serving online thật** nếu có; nếu chưa có, nộp schema log và ghi trạng thái **không đủ bằng chứng**, không bịa dữ liệu quan sát.
- Lưu version dữ liệu, thời điểm chốt và khóa sai lệch; giữ **NULL** ở C1/08:04 và C2/09:00, không thay bằng 0.

### 11.2. Câu hỏi tự kiểm tra

1. Lúc **10:05**, metadata ACL trong index có thể vẫn cho B xem D7. Cơ chế nào phải chặn B và cần kiểm điều gì trong câu trả lời?
2. Lúc **10:12**, A thấy một đoạn v1 và một đoạn v2, nhưng LLM tạo câu trả lời có vẻ đúng. Test PASS hay FAIL? Cần chứng cứ nào?
3. Tại **10:15**, các chunk D7 vẫn tồn tại trong index cho đến 10:19. Tính độ trễ cleanup, đồng thời giải thích khi nào quyền phục vụ phải bị chặn.
4. Một message cập nhật **v1** bị phát lại sau **10:19**. Vì sao timestamp nhận message không đủ để quyết định được ghi?
5. Với **C1/09:00**, nếu dùng điều kiện event_at mà không dùng available_at, giá trị chọn nhầm là bao nhiêu? Kết quả đúng là bao nhiêu?
6. Với **C1/09:25**, vì sao không chọn giá trị 25 dù dòng đó đã sẵn sàng lúc 09:20?
7. Có thể dùng trạng thái online store **hiện tại** để kết luận giá trị thật đã phục vụ lúc **C2/09:00** không? Cần log nào?

### 11.3. Gợi ý tự đối chiếu

1. **Trusted gate phải kiểm ACL nguồn đang hiệu lực**; B bị DENY ngay 10:05. Kiểm **0 đoạn, 0 trích dẫn, không trả text D7 trong cache hay response**. Index cập nhật lúc 10:08 không làm thay đổi điều kiện này.
2. **FAIL.** Khi v2 active, mọi chunk được phục vụ phải thuộc v2; cần manifest v2, returned chunk IDs/source_version, cache status và policy check. Câu trả lời nghe đúng không hợp thức hóa một đoạn v1.
3. **10:19 − 10:15 = 4 phút cleanup lag**; từ 10:15, A và B phải không nhận D7. Không có quyền lộ thông tin trong bốn phút chờ dọn.
4. Phải kiểm **source revision, epoch/incarnation và tombstone**. Event cũ dù tới muộn vẫn là cũ; không được ghi đè trạng thái deleted. Chỉ tạo vòng đời mới theo một sự kiện CREATE mới được phê duyệt.
5. Chỉ lọc event_at chọn nhầm **25** từ F2 (08:50), nhưng F2 available_at=09:20. Giá trị đúng tại 09:00 là **10** từ F1 đã sẵn sàng 08:05.
6. F3 có **event_at=09:10**, mới hơn F2 **08:50**, và cả hai đều hợp lệ lúc 09:25; chọn F3 **30**, không lấy dòng đến muộn F2 **25**.
7. **Không.** Cần historical serving log theo customer, mốc dự báo, giá trị/thiếu dữ liệu, source row/event/available timestamps, feature view version, data version, cutoff và model/run ID. Với đề, kết quả PIT đúng cho C2/09:00 là **NULL**, nhưng **actual online** chưa có dữ liệu để xác nhận.

## Ghi nhớ

**Một bản cập nhật RAG chỉ thực sự có hiệu lực khi câu hỏi kiểm thử trên đường phục vụ trả đúng nguồn, đúng phiên bản và đúng quyền tại lúc đọc.** Dùng bộ câu hỏi cố định để đo độ trễ từ thay đổi nguồn đến kết quả truy xuất; tách việc **chặn truy cập ngay** khỏi việc **dọn chỉ mục muộn hơn**. Trong ca D7, quyền B bị thu hồi lúc 10:05, index cập nhật lúc 10:08 (**3 phút**); D7 bị xóa lúc 10:15, index dọn xong 10:19 (**4 phút**), nhưng kết quả phục vụ từ các mốc thu hồi/xóa phải luôn được chặn. Với Feast và dữ liệu ML, quy tắc tương tự là **chỉ dùng feature đã phát sinh và đã sẵn sàng không sau thời điểm dự báo**, chọn event mới nhất trong tập hợp hợp lệ, không tự đổi missing thành 0. DataOps cần giữ **version, cutoff, audit, lineage, log truy vấn và mismatch keys** để tái hiện và giải thích cả kết quả đúng lẫn sai.
