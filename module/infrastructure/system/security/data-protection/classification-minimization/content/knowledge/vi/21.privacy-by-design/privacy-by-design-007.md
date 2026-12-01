# Default retention ngắn

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **default retention ngắn** (mặc định thời hạn lưu dữ liệu ngắn) trong **privacy by design/privacy by default** và vì sao đây là một lựa chọn kiến trúc, không chỉ là tác vụ xóa định kỳ.
- Phân biệt **retention period, TTL, expiry, archival, backup retention, access revocation, logical deletion, physical deletion** và **thời gian cho phép xử lý**.
- Xây dựng chính sách lưu theo **mục đích xử lý, data category, nguồn, nhãn phân loại, nghĩa vụ áp dụng và từng loại bản sao**, thay vì đặt một con số chung hoặc chọn thời hạn rất dài “để dự phòng”.
- Chọn mốc bắt đầu thời hạn và điều kiện kết thúc phù hợp: tạo bản ghi, đóng ticket, hoàn tất giao dịch, ngừng hoạt động, hết phiên, kết thúc hợp đồng hoặc yêu cầu hợp lệ được xác minh.
- Thiết kế luồng **thu thập tối thiểu → lưu trong thời gian cần thiết → hạn chế quyền → xóa/ẩn danh hóa có kiểm chứng**; xử lý cả cache, log, export, dữ liệu test, backup, processor và AI/RAG.
- Thực thi retention an toàn bằng **server-side policy, lifecycle state, event-driven cleanup, TTL/sweeper, idempotency, lease/revision, outbox và reconciliation**.
- Đánh giá **ngoại lệ có căn cứ** như nghĩa vụ lưu, sự cố điều tra hoặc legal hold, không biến ngoại lệ thành lý do giữ mọi dữ liệu vô thời hạn.
- Viết policy YAML, pseudocode, SQL minh họa, bộ kiểm thử và chỉ số đo hiệu quả, đồng thời tránh ghi nội dung nhạy cảm vào log xóa.

Bài nằm trong chương **Privacy by design** thuộc mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn, mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa và bảo vệ bản sao trong toàn bộ vòng đời. Nội dung tập trung vào **thiết lập thời hạn lưu ngắn ngay từ mặc định**, để không phải dựa vào việc người dùng hoặc người vận hành nhớ điều chỉnh sau khi dữ liệu đã tích tụ.

## 1. Default retention ngắn là gì?

**Retention** là khoảng thời gian một tổ chức giữ dữ liệu cho một hoặc nhiều mục đích được phép và nghĩa vụ áp dụng. **Default retention ngắn** là cấu hình mặc định theo đó mỗi loại dữ liệu được giữ **không lâu hơn khoảng thời gian có thể giải trình cho mục đích và điều kiện lưu trữ thực tế**, ưu tiên giới hạn ngắn khi chưa có lý do giữ lâu hơn được xem xét.

Ví dụ một hệ thống hỗ trợ khách hàng tạo ra nhiều loại dữ liệu:

- **Bản ghi ticket chính thức:** có vòng đời theo nhu cầu hỗ trợ, đối soát và nghĩa vụ của tổ chức.
- **File upload tạm trước OCR:** chỉ cần trong giai đoạn xử lý đã được phê duyệt.
- **OCR text trung gian:** có thể không cần giữ sau khi tạo kết quả xác minh.
- **`verification_status`:** kết quả rút gọn có thể cần trong vòng đời ticket theo chính sách riêng.
- **Request/response debug log:** không nên ghi nguyên file hoặc giấy tờ; metadata còn lại có thời hạn vận hành riêng.
- **Link tải tạm:** nên hết hiệu lực khi hết nhu cầu thay vì còn truy cập vô thời hạn.
- **Cache/RAG chunk:** cần TTL và cơ chế invalidation theo quyền, nguồn và mục đích.

Điểm then chốt: không nên để **cùng một mặc định “lưu mãi”** cho tất cả. Khi một yêu cầu xử lý chỉ cần dữ liệu trong vài phút, một bản tạm không được tự động kế thừa retention nhiều năm từ hồ sơ chính thức.

> **Giữ dữ liệu vì một mục đích có thể giải trình, không giữ chỉ vì có khả năng một ngày nào đó sẽ dùng đến.** Tuy nhiên, “ngắn” không được áp dụng mù quáng đến mức xóa dữ liệu còn cần cho quyền lợi hợp lệ, tính toàn vẹn giao dịch hoặc nghĩa vụ lưu được xác định.

### So sánh ba mặc định

| Cách cấu hình | Hành vi | Đánh giá |
| --- | --- | --- |
| `retention = forever` | Không tự hết hạn | Dễ tích tụ dữ liệu, đòi giải trình mạnh và thường không phù hợp với bản tạm |
| `retention = 30 days for all` | Có con số ngắn giống nhau | Có thể quá dài cho session/temp và quá ngắn cho hồ sơ phải giữ hợp lệ |
| **Retention theo purpose và loại tài sản** | Khoảng lưu và trigger gắn với nhu cầu, giới hạn được phê duyệt | Phù hợp hơn với privacy by default và vận hành có kiểm chứng |

**Không có “số ngày đúng cho mọi loại dữ liệu”.** Các thời hạn như vài phút, vài ngày, vài tháng xuất hiện trong ví dụ của bài chỉ để minh họa cách thiết kế và kiểm thử, **không phải tiêu chuẩn pháp lý hay khuyến nghị mặc định cho một ngành**.

## 2. Privacy by design và privacy by default

**Privacy by design** yêu cầu đưa các biện pháp bảo vệ dữ liệu vào thiết kế hệ thống, mô hình dữ liệu và quy trình vận hành ngay từ đầu, thay vì khắc phục khi đã phát sinh rò rỉ hoặc tích tụ dữ liệu.

**Privacy by default** nhấn mạnh cấu hình mặc định có lợi cho quyền riêng tư. Khi người dùng tạo tài khoản hoặc bắt đầu một workflow, hệ thống không nên mặc định thu nhiều trường, chia sẻ rộng, bật log raw hoặc giữ dữ liệu vô thời hạn chỉ vì chưa ai chọn một tùy chọn khác.

Với retention, nguyên tắc này dẫn đến một số quyết định:

1. Mỗi loại tài sản có **owner, purpose và retention policy** trước khi mở ingestion.
2. Một bản tạm có **mốc xóa hoặc sự kiện xóa** ngay từ lúc tạo.
3. API/scheduler không nhận thời gian lưu vô hạn do client tùy ý đề xuất.
4. Kéo dài retention chỉ qua **đường đánh giá có thẩm quyền**, đúng scope, có lý do và audit.
5. Không tự dùng dữ liệu cũ cho mục đích mới chỉ vì nó còn trong database.
6. Không giữ mọi backup, log hoặc dữ liệu processor lâu như nguồn chỉ để “phòng khi cần”.
7. Khi xóa, theo dõi **bản chính, các bản sao và những giới hạn không thể xử lý tức thời**.

**Cài đặt mặc định ngắn** khác với **cho người dùng một nút xóa**. Một sản phẩm có nút xóa tốt nhưng bản ghi mới mặc định lưu vĩnh viễn vẫn chưa chứng minh nguyên tắc minimization đã được nhúng trong thiết kế.

### Không tạo dark pattern về retention

Một ứng dụng có thể cho phép người dùng chọn “xóa lịch sử sau một thời hạn”, nhưng mặc định là “không bao giờ” và ẩn lựa chọn ngắn trong menu phức tạp. Khi mục đích không cần lưu lâu, trải nghiệm như vậy không thể thay thế thiết kế mặc định có lợi cho quyền riêng tư.

Đồng thời, **quyền lựa chọn của người dùng không làm mất nghĩa vụ của hệ thống**: nếu một hồ sơ phải lưu theo căn cứ hợp lệ, giao diện không nên hứa rằng mọi bản sẽ biến mất tức thì. Cần thông tin rõ phạm vi, điều kiện và giới hạn của chức năng xóa.

## 3. Retention khác TTL, expiry, access và deletion

Các thuật ngữ gần nhau nhưng không tương đương:

| Thuật ngữ | Câu hỏi được trả lời | Giới hạn |
| --- | --- | --- |
| **Retention policy** | Vì sao, đến khi nào và dưới điều kiện nào dữ liệu được giữ? | Là quyết định quản trị, cần hệ thống thực thi |
| **TTL (time-to-live)** | Dữ liệu được tính đủ điều kiện hết hạn sau bao lâu? | TTL hết không chứng minh backend đã xóa xong |
| **Expires at** | Thời điểm server xác định hết hiệu lực là khi nào? | Không tự cập nhật backup/replica/vendor |
| **Access expiration** | Grant, session hay URL còn truy cập được không? | Dữ liệu vẫn có thể tồn tại ở storage |
| **Soft delete** | Bản ghi đã được ẩn/đánh dấu xóa chưa? | Bytes, history và bản sao có thể còn |
| **Hard delete** | Backend đã xử lý lệnh xóa bản ghi/object trong phạm vi nào? | Không chứng minh xóa vật lý mọi block/version/backup |
| **Cryptographic erasure** | Khóa giải mã thích hợp đã bị hủy không? | Phụ thuộc phạm vi mã hóa, khóa dự phòng và bản plaintext |
| **Archival** | Dữ liệu được chuyển sang vùng hạn chế dùng/tần suất truy cập thấp? | Chuyển vùng không phải xóa, vẫn cần retention |
| **Data deletion request** | Có yêu cầu hợp lệ nào cần xử lý không? | Phải xác minh chủ thể, scope, ngoại lệ/nghĩa vụ |
| **Purpose completion** | Hoạt động đã hết nhu cầu dùng dữ liệu chưa? | Có thể còn căn cứ lưu độc lập phải đánh giá |

**Không dùng một cột `is_deleted = true` làm bằng chứng đã xử lý mọi bản sao.** Cũng không dùng “session hết hạn” để kết luận dữ liệu session đã mất khỏi mọi log, cache hoặc snapshot.

## 4. Chọn retention theo mục đích, không theo sự tiện lợi

Một chính sách có chất lượng bắt đầu từ **processing activity**, không bắt đầu từ dung lượng đĩa hoặc khả năng lưu trữ của cloud.

### Sáu câu hỏi bắt buộc

1. **Mục đích:** dữ liệu được thu/xử lý để đạt điều gì cụ thể?
2. **Tính cần thiết:** có cần giữ giá trị nguyên vẹn hay chỉ cần trạng thái, mã tham chiếu, thống kê hoặc chứng cứ tối thiểu?
3. **Điểm kết thúc:** sự kiện nào cho thấy mục đích chính đã hoàn thành hoặc không còn tiếp tục?
4. **Nghĩa vụ khác:** có yêu cầu lưu, giải quyết tranh chấp, kiểm toán hoặc nghĩa vụ hợp lệ nào cần giữ một phần dữ liệu không?
5. **Rủi ro:** dữ liệu nhạy cảm tới mức nào; ai có quyền truy cập; nếu giữ lâu có tăng nguy cơ liên kết/tái nhận dạng không?
6. **Bản sao:** giá trị còn nằm ở log, data lake, backup, processor, test, cache, OCR/RAG không; có thể quản trị từng đích tới khi kết thúc không?

### Ma trận ví dụ theo hoạt động

| Tài sản | Purpose chính | Mốc kết thúc có thể xem xét | Lưu ý |
| --- | --- | --- | --- |
| File upload tạm | Chuyển file qua bước scan/OCR | Kết thúc xử lý/ack cuối cùng | TTL dự phòng khi crash; không xóa khi consumer hợp lệ còn lease |
| Session/nonce tạm | Duy trì phiên/hành động xác thực | Hết phiên, hoàn thành hoặc hết hiệu lực | Token hết hạn chưa chắc xóa log/session storage |
| Draft hỗ trợ | Người dùng soạn nội dung chưa gửi | Hết hoạt động hoặc thời hạn draft đã công bố | Cần tránh tự giữ vô hạn khi người dùng bỏ dở |
| Ticket đã xử lý | Trả lời và đối soát yêu cầu | Đóng ticket và kết thúc mục đích/nghĩa vụ liên quan | Không thể áp TTL của file tạm cho hồ sơ chính thức |
| Ảnh giấy tờ cho xác minh | Kiểm tra danh tính trong activity riêng | Hoàn tất/hủy xác minh và xử lý nghĩa vụ còn lại | Có thể thay bằng `verification_status` nếu đủ |
| Log metadata kỹ thuật | Theo dõi lỗi/vận hành | Hết cửa sổ cần cho điều tra/đối soát | Không log raw secret ngay từ đầu |
| CSV export tạm | Cho người nhận tải kết quả | Tải/đóng yêu cầu hoặc hết cửa sổ tải đã duyệt | File người nhận đã tải cần quản trị theo chia sẻ |
| Cache trả lời RAG | Tăng tốc trong đúng quyền | TTL ngắn hoặc nguồn đổi nhãn/xóa/thu hồi | Cache theo subject/tenant/purpose/source version |
| Backup/snapshot | Phục hồi hệ thống theo kế hoạch | Hết vòng quay/retention backup đã duyệt | Không hứa xóa ngay từng bản trong immutable backup nếu chưa kiểm chứng |

Ma trận chỉ minh họa **cách đặt câu hỏi**. Nó không xác lập thời hạn cụ thể hay nghĩa vụ pháp lý cho một sản phẩm, quốc gia hoặc loại hồ sơ.

### Ngắn nhưng phải đủ

Quá ngắn có thể tạo rủi ro: xóa staging trước khi transaction commit, xóa hồ sơ khi người dùng còn khiếu nại hợp lệ, hoặc không thể đáp ứng một yêu cầu có căn cứ vì dữ liệu đã bị purge. **Mặc định ngắn có nghĩa không kéo dài quá nhu cầu được chứng minh**, không có nghĩa luôn chọn thời gian nhỏ nhất về mặt kỹ thuật.

## 5. Lập data-retention inventory và hồ sơ quyết định

Mỗi loại tài sản cần metadata đủ cho người vận hành và hệ thống quyết định khi nào xử lý. Không cần sao chép payload nhạy cảm vào catalog.

| Metadata | Vai trò | Giá trị giả minh họa |
| --- | --- | --- |
| `asset_type` / `data_category` | Xác định loại nội dung và chính sách | `temporary_identity_upload` |
| `processing_activity_id` | Gắn với purpose đã duyệt | `ACT-CASE-IDENTITY-VERIFICATION` |
| `owner` | Người chịu trách nhiệm nghiệp vụ | `identity-workflow-owner` |
| `classification_ref` | Phân loại/nhãn, compartment | `RESTRICTED-IDENTITY` |
| `collection_stage` | Khi nào dữ liệu được tạo/thu | `verification-step` |
| `retention_policy_id` / `version` | Quy tắc được phê duyệt | `RET-TEMP-IDENTITY-V2` |
| `start_event` | Mốc tính thời hạn | `processing_completed` |
| `max_lifetime` | Giới hạn tuyệt đối khi cần | `approved_cap_for_activity` |
| `expires_at` | Thời điểm được tính bởi server | `2026-12-01T08:00:00Z` |
| `hold_state` / `hold_ref` | Ngoại lệ có thẩm quyền | `NONE` |
| `primary_storage_ref` | Vị trí bản chính | `TEMP-OBJECT-EXAMPLE` |
| `derived_refs` | Bản OCR, thumbnail, cache, report | `OCR-TEXT-EXAMPLE` |
| `recipient_refs` | Processor hoặc bên nhận | `APPROVED-OCR-PROCESSOR` |
| `deletion_policy_ref` | Quy trình xóa/hạn chế | `PURGE-TEMP-OBJECT-V2` |
| `cleanup_state` | Trạng thái xử lý | `ACTIVE`, `ELIGIBLE`, `DELETED` |
| `evidence_ref` | Bằng chứng quyết định/xóa | `DELETE-EVENT-EXAMPLE` |

Nếu một file chỉ có nhãn `RESTRICTED` mà không có purpose, retention và owner, không thể suy ra “luôn giữ lâu hơn vì nhạy cảm”. **Nhãn bảo vệ và thời hạn lưu là hai chiều khác nhau**: dữ liệu rất nhạy cảm có thể chỉ cần giữ rất ngắn; dữ liệu ít nhạy cảm vẫn có thể phải lưu lâu theo nghĩa vụ được xác định.

## 6. Mốc tính retention: bắt đầu từ đâu?

Một lỗi thiết kế điển hình là đặt `expires_at = created_at + 30 days` cho mọi bảng mà không hỏi **sự kiện kết thúc thực tế**.

### Những kiểu mốc thường gặp

| Mốc | Phù hợp khi | Nguy cơ nếu dùng sai |
| --- | --- | --- |
| **`created_at`** | Bản tạm, dữ liệu TTL độc lập hoạt động | Có thể hết hạn trước khi job hợp lệ hoàn tất |
| **`last_accessed_at`** | Cache idle-expiry có giới hạn | Polling/cron có thể gia hạn vĩnh viễn |
| **`last_meaningful_activity_at`** | Draft hoặc workflow có gia hạn thực sự | Cần phân biệt hành vi người dùng với truy cập nền |
| **`processing_completed_at`** | Tài sản chỉ phục vụ một bước xử lý | Job không bao giờ hoàn tất có thể lưu vô hạn |
| **`ticket_closed_at`** | Hồ sơ hỗ trợ, nếu phù hợp mục đích/nghĩa vụ | Ticket reopen và tranh chấp cần rule rõ |
| **`contract_ended_at`** | Một số tài sản gắn quan hệ hợp đồng | Không phải mọi dữ liệu đều có cùng điểm kết thúc |
| **`consent_or_basis_changed_at`** | Khi điều kiện xử lý thay đổi và có tác động | Không suy rằng rút một đồng ý là xóa mọi tài sản có căn cứ khác |
| **`source_deleted_at`** | Dẫn xuất/cache phụ thuộc nguồn | Có thể phải xóa/hạn chế sớm hơn TTL của output |

Nên định nghĩa **trigger kết thúc** và **giới hạn tối đa**. Ví dụ file tạm được xóa ngay khi OCR hoàn tất và có cơ chế dọn sau crash nếu sự kiện hoàn tất không tới. Việc dùng trigger sự kiện **không được** khiến file mồ côi nằm mãi vì job thất bại.

### Absolute cap và idle TTL

Một chính sách có thể đặt:

- **Idle TTL**: đủ điều kiện hết hạn sau thời gian không có hoạt động có ý nghĩa.
- **Absolute cap**: dù có hoạt động, dữ liệu không vượt giới hạn tuổi đã được đánh giá mà không có review.

Khi gia hạn, chỉ gia hạn nếu công việc thật sự tiếp diễn hợp lệ. Đừng cập nhật `last_accessed_at` cho mọi lần crawler, health check hoặc backup đọc dữ liệu rồi kéo retention vô hạn.

### Đồng hồ và timezone

- Lưu timestamp theo **instant có timezone rõ** hoặc UTC thống nhất trong backend.
- Đánh giá bằng **thời gian server đáng tin**, không tin `expires_at` do client truyền tới.
- Với các hạn theo ngày/hợp đồng, xác định timezone và quy tắc lịch thực tế.
- Dự phòng clock skew và độ trễ queue; dùng revision/sequence khi cần xác định thứ tự.
- Không thay đổi mốc gốc chỉ vì bản ghi được migrate sang bảng khác hoặc backup được restore.

## 7. Thiết kế mặc định ở các lớp ứng dụng

Privacy-friendly default phải được áp dụng tại nơi dữ liệu được tạo và đi qua:

1. **Schema/API intake:** chỉ nhận trường cần, gắn activity/asset type và retention policy đáng tin ngay khi ghi.
2. **Application service:** xác định trigger/expiry từ chính sách đã duyệt; không cho phép mọi client chọn “never”.
3. **Database/object store:** hỗ trợ index theo `expires_at` và workflow purge; lifecycle theo loại object.
4. **Cache/session store:** TTL/invalidation theo nguồn, tenant, quyền và mục đích.
5. **Message broker/retry:** giới hạn tồn tại payload trong queue, DLQ và replay buffer.
6. **Log/telemetry:** không ghi raw payload; metadata còn cần có retention riêng.
7. **ETL/BI:** staging và derived data có policy, không giữ full snapshot “để phân tích sau”.
8. **Search/AI:** chunk/embedding/summary và prompt cache có owner, ACL, retention và lineage.
9. **Backup/restore:** cơ chế tránh tái phục vụ dữ liệu đã bị xóa hoặc thu hồi quyền.
10. **Bên thứ ba:** contract với retention, xóa/trả và bản sao có khả năng kiểm chứng.

### Sơ đồ vòng đời

```mermaid
flowchart TD
  A["Xác định activity, purpose, owner, label"] --> B["Chọn dữ liệu tối thiểu + retention theo loại"]
  B --> C["Thu/ghi với server-side policy và expiry"]
  C --> D["Xử lý theo quyền, tenant, purpose"]
  D --> E{"Purpose hoàn tất hoặc retention hết?"}
  E -- "Chưa" --> F["Rà soát điều kiện; không gia hạn vô hạn"]
  F --> D
  E -- "Có" --> G{"Có nghĩa vụ/hold có thẩm quyền?"}
  G -- "Có" --> H["Giới hạn lưu, quyền, scope; review định kỳ"]
  G -- "Không" --> I["Chặn phục vụ, xóa/giảm dữ liệu phù hợp"]
  H --> G
  I --> J["Reconcile cache, index, log, backup, processor"]
  J --> K["Audit evidence theo phạm vi, đo backlog"]
```

Sơ đồ là quy trình quản trị mẫu. Một tài sản đang bị hold không nên bị đẩy vào vòng lặp vô hạn; cần owner, điều kiện xem xét, thời hạn rà soát và quyết định kết thúc.

## 8. Chính sách phân tầng: không dùng một TTL cho mọi dữ liệu

Có thể nhóm theo **họ tài sản và xử lý** thay vì một cấu hình chung:

| Nhóm | Mặc định cần thiết kế | Ngoại lệ cần đánh giá |
| --- | --- | --- |
| **Transient request buffers** | Không lưu bền nếu không cần; dọn khi request hoàn tất | Parser/library có spool ra disk, crash dump |
| **Temporary upload/OCR files** | Event-driven delete + TTL dự phòng | Consumer đang xử lý, lỗi/hold có thẩm quyền |
| **Session/cache** | TTL ngắn, invalidate trên revoke/xóa | Gia hạn phiên hợp lệ với giới hạn |
| **Draft chưa gửi** | Ngừng lưu khi bỏ dở theo chính sách đã công bố | Khôi phục draft có nhu cầu người dùng |
| **Ticket/giao dịch chính thức** | Retention theo mục đích, nghĩa vụ và vòng đời | Tranh chấp/đối soát/hold phù hợp |
| **Debug/operational logs** | Metadata tối thiểu, thời hạn vận hành được duyệt | Sự cố điều tra cần scope/hold cụ thể |
| **Export/download** | TTL cho file tạm và grant; recipient retention riêng | Bản xuất là hồ sơ chính thức cần giữ |
| **ETL staging/replay** | Xóa sau commit/ack/đối soát, cap cho lỗi | Replay đúng mục đích hoặc tranh chấp |
| **Test/staging** | Synthetic ưu tiên; dataset có TTL và owner | Kiểm thử đặc biệt dùng dữ liệu có nguồn thật được duyệt |
| **Backup/snapshot** | Vòng quay phục hồi có thời hạn | Tính bất biến/khả năng restore và nghĩa vụ riêng |
| **AI/RAG derived assets** | Theo nguồn, purpose, ACL và event invalidation | Dataset output có mục đích riêng được đánh giá |

Một **retention schedule** nên có policy per asset type và per purpose, đồng thời chỉ rõ **nguồn thẩm quyền** quyết định ngoại lệ. Không dùng một nhãn bảo mật làm thời hạn mặc định cho mọi hệ thống.

## 9. Mẫu policy YAML: ngắn, có điều kiện và có bằng chứng

Ví dụ chỉ dùng metadata và ID giả. Các con số trong `example_values` là **giá trị thử nghiệm để diễn giải**, không phải thời hạn chuẩn, quy định hoặc cấu hình của một dịch vụ cloud cụ thể.

```yaml
retention_policy:
  policy_id: RET-TEMP-OCR-EXAMPLE-V1
  status: DRAFT_FOR_REVIEW
  owner_role: identity-data-owner
  activity_id: ACT-SPECIAL-IDENTITY-VERIFICATION
  purpose_ref: verify_approved_case_attributes

  applicability:
    asset_type: temporary_ocr_input
    classification_ref: IDENTITY-RESTRICTED
    tenant_isolation: required
    applies_to_new_assets: true

  lifecycle:
    start_event: temp_object_created
    preferred_delete_trigger: processing_completed_and_reconciled
    failure_delete_trigger: canceled_or_failed_without_valid_consumer
    absolute_expiry_ref: approved_temp_ocr_max_lifetime
    expiry_calculated_server_side: true
    no_automatic_extension_from_reads: true

  example_values_for_nonproduction_tests:
    ttl_minutes: 30
    sweep_interval_minutes: 10

  controls:
    access_policy_ref: APPROVED-OCR-WORKER-ACCESS
    raw_payload_in_logs: false
    export_allowed: false
    created_with_classification_label: true

  exceptions:
    require_authoritative_hold: true
    require_scope_and_reason: true
    require_approver: true
    require_next_review: true
    unreviewed_infinite_retention: forbidden

  deletion:
    method_ref: TEMP-OBJECT-DELETE-V1
    verify_primary_backend: true
    reconcile_derived_assets: true
    reconcile_processor_copies: true
    audit_raw_content: false

  governance:
    reviewer_role: privacy-and-data-governance
    approval_ref: null
    integration_test_ref: null
```

### Đọc policy đúng cách

- `DRAFT_FOR_REVIEW` và `approval_ref: null` nghĩa là **chưa có hiệu lực production**.
- `ttl_minutes: 30` chỉ là **test fixture**; không được sao chép sang production mà không xác minh purpose, rủi ro, hoạt động và nghĩa vụ.
- `preferred_delete_trigger` hướng tới xóa **ngay khi đủ điều kiện**; TTL chỉ làm **lưới an toàn** khi mất sự kiện.
- `absolute_expiry_ref` nên trỏ tới policy được quản trị, không phải chuỗi vô hạn do người dùng nhập.
- `reconcile_processor_copies` yêu cầu có **cơ chế và bằng chứng thực tế**; chỉ khai báo YAML không chứng minh các bản sao đã được xóa.

## 10. Ví dụ thực thi tại service: không tin thời hạn do client gửi

### Phản ví dụ

Một endpoint upload cho phép:

```json
{
  "caseRef": "CASE-EXAMPLE-104",
  "retainForever": true,
  "retentionDays": 36500
}
```

Nếu server tin những trường này mà không kiểm tra purpose và quyền, client có thể kéo dài lưu dữ liệu nhạy cảm gần như vô hạn.

### Contract có kiểm soát

```json
{
  "caseRef": "CASE-EXAMPLE-104",
  "operation": "EXTRACT_APPROVED_FIELDS"
}
```

Server xác thực user, tenant, workflow và lấy `retention_policy_id` từ registry có thẩm quyền. **Không cần để client lựa chọn thời hạn backend** trừ khi sản phẩm có một chức năng hợp lệ và chính sách rõ cho việc đó.

### Pseudocode Python: tạo asset tạm

```python
def create_temporary_asset(subject, request, clock, policies, repository):
    # Đây là pseudocode; service thật cần authn, input validation và storage.
    activity = workflow_registry.resolve_authorized(subject, request.case_ref)
    if activity is None:
        return {"status": "DENIED"}

    policy = policies.get_active_for(
        asset_type="temporary_ocr_input",
        activity_id=activity.id
    )
    if policy is None:
        # Thiếu policy không có nghĩa được phép giữ vô hạn.
        return {"status": "REVIEW_REQUIRED"}

    now = clock.server_utc_now()
    expiry = policy.calculate_expiry(now, activity)
    if expiry is None or expiry <= now:
        return {"status": "INVALID_POLICY"}

    asset = repository.create_metadata_with_storage_transaction(
        owner=activity.owner_ref,
        tenant=activity.tenant_ref,
        classification=activity.classification_ref,
        purpose=activity.purpose_ref,
        policy_id=policy.id,
        policy_version=policy.version,
        created_at=now,
        expires_at=expiry,
        state="ACTIVE",
    )

    # Chỉ tham chiếu asset, không log raw document/secret.
    audit.record("TEMP_ASSET_CREATED", asset.id, policy.id)
    return {"status": "CREATED", "temp_asset_ref": asset.id}
```

**Giới hạn:** Trong triển khai thật, storage object và metadata DB có thể không nằm trong cùng một transaction. Cần thiết kế xử lý orphan object, retry/idempotency và reconciliation; một tên hàm `create_metadata_with_storage_transaction` ở pseudocode không làm các backend phân tán trở nên atomic.

## 11. Xóa theo sự kiện và TTL dự phòng

Một thiết kế tốt dùng **sự kiện kết thúc** để không giữ tới hết TTL khi đã hết nhu cầu, đồng thời dùng **sweeper** cho bản bị bỏ quên.

Ví dụ job OCR:

1. Nhận file được phép và lưu vào vùng tạm được phân quyền.
2. Gắn owner, tenant, nhãn, mục đích, `created_at`, `expires_at` và job ID.
3. OCR worker nhận reference, xử lý, ghi kết quả đã duyệt vào nơi chính thức.
4. Kết quả phải được **commit/ack/đối soát** trước khi đánh dấu input không còn cần.
5. Khi không còn consumer hợp lệ, gửi sự kiện đủ điều kiện dọn.
6. Cleanup worker xóa file tạm và ghi kết quả không chứa raw payload.
7. Nếu job crash, sweeper tìm asset quá hạn và đánh giá state/lease trước khi xóa.
8. Cache, preview, OCR text và processor copy cần quyết định riêng theo lineage.

### Lifecycle state machine

```mermaid
stateDiagram-v2
  [*] --> CREATED: Thu đúng purpose
  CREATED --> ACTIVE: Job bắt đầu
  ACTIVE --> FINALIZING: Đầu ra chờ commit/ack
  FINALIZING --> ELIGIBLE: Hoàn tất và hết nhu cầu
  ACTIVE --> REVIEW: Quá hạn nhưng còn lease/job không rõ
  CREATED --> ELIGIBLE: Không dùng, đạt expiry hợp lệ
  ACTIVE --> ELIGIBLE: Hủy/lỗi, không còn consumer
  REVIEW --> ACTIVE: Có quyền tiếp tục và policy cho phép
  REVIEW --> ELIGIBLE: Không còn nhu cầu hợp lệ
  ELIGIBLE --> DELETING: Cleanup claim bằng version
  DELETING --> DELETED: Backend xác nhận scope
  DELETING --> RETRY: Lỗi kết nối/quyền
  RETRY --> DELETING: Retry có giới hạn
  DELETED --> [*]
```

Trong triển khai thật có thể cần nhánh `HELD`, `PARTIAL`, `UNKNOWN` hoặc `QUARANTINED`. Không được ép xóa asset đang bị hold có thẩm quyền chỉ vì TTL hết; đồng thời không được gia hạn vô hạn một job bị treo mà không review.

## 12. Cleanup worker cần an toàn, idempotent và có giới hạn

Một sweeper chỉ tìm `expires_at < now` rồi xóa ngay có thể **xóa nhầm dữ liệu còn dùng**, xóa sai namespace hoặc vi phạm nghĩa vụ lưu.

### Pseudocode

```python
def cleanup_candidate(asset_id, repository, storage, policies, clock):
    # Hàm minh họa, không chạy production.
    asset = repository.get_authoritative(asset_id)
    if asset is None:
        return "NOT_FOUND"

    if not policies.cleanup_allowed_for(asset):
        return "REVIEW_REQUIRED"

    if asset.hold_state != "NONE":
        return "HELD_BY_POLICY"

    if asset.has_active_consumer_lease(clock.server_utc_now()):
        return "ACTIVE_LEASE"

    if not asset.is_eligible_to_delete(clock.server_utc_now()):
        return "NOT_YET_ELIGIBLE"

    # CAS bảo đảm state/revision không đổi trong lúc claim.
    claimed = repository.claim_cleanup(
        asset.id,
        expected_revision=asset.revision,
        expected_namespace=asset.storage_namespace_ref,
    )
    if not claimed:
        return "CONFLICT"

    # Object_ref phải từ metadata có thẩm quyền,
    # không phải user-controlled path, key hay URL.
    outcome = storage.delete_by_authorized_object_ref(
        asset.storage_namespace_ref,
        asset.object_ref,
        asset.object_version_ref,
    )

    if outcome in ("DELETED", "VERIFIED_ABSENT"):
        repository.record_primary_deletion(
            asset.id, scope="PRIMARY_OBJECT", evidence=outcome
        )
        return "PRIMARY_DELETED"

    repository.record_retry_or_review(asset.id, reason=outcome)
    return "RETRY_OR_REVIEW"
```

### Những thuộc tính phải đảm bảo

- **Idempotent:** retry lệnh xóa không làm mất object mới được tạo lại cùng key.
- **Đúng owner/namespace:** không nhận path tùy ý hay xóa ngoài vùng quản lý.
- **Không race với consumer:** có lease, expected revision, state chuyển đổi có điều kiện.
- **Có giới hạn:** timeout, backoff, jitter, retry budget, cảnh báo quá hạn.
- **Không mạo nhận thành công:** `DELETE requested`, `primary deleted` và `all copies reconciled` là các trạng thái khác nhau.
- **Có audit:** chỉ lưu metadata asset, policy version, timestamp, outcome, scope và pending copies.

Nếu backend trả `404 Not Found`, có thể đó là kết quả idempotent hợp lệ, **nhưng không tự chứng minh mọi version, replica hoặc processor copy đã xóa**. Cần xác minh namespace, object identity và ngữ nghĩa của backend.

## 13. SQL minh họa: chọn candidate theo thời hạn

Một số hệ thống lưu metadata cho việc dọn trong database. Cột `expires_at` cần được thiết kế rõ, lập chỉ mục phù hợp và sử dụng thời gian nhất quán.

```sql
-- Minh họa truy vấn candidate, KHÔNG xóa tự động tại bước này.
SELECT asset_id, retention_policy_id, revision
FROM temporary_asset_registry
WHERE expires_at <= :server_now_utc
  AND state IN ('CREATED', 'ELIGIBLE', 'RETRY')
  AND hold_state = 'NONE'
ORDER BY expires_at ASC
LIMIT :batch_limit;
```

Đây **chỉ là truy vấn ứng viên**. Service vẫn phải kiểm tra purpose/lease, namespace, state, revision, backend version và owner trước khi xóa.

### Vì sao DELETE WHERE expires_at ... có thể nguy hiểm?

```sql
-- ANTI-PATTERN minh họa: không chạy trên dữ liệu thật.
DELETE FROM temporary_asset_registry
WHERE expires_at <= :server_now_utc;
```

Lệnh có thể xóa **metadata cần để tìm object gốc**, bỏ qua hold, không xóa storage object, không ghi bằng chứng, hoặc xóa asset còn phục vụ consumer. Dữ liệu metadata trong registry thường phải được giữ đến khi backend xác nhận và reconciliation xong, rồi giảm/xóa theo retention riêng của audit.

### Database TTL không thay thế privacy workflow

Một số database có TTL index/cơ chế expiry. Chúng tiện cho dữ liệu ephemeral đơn giản nhưng vẫn phải xét:

- Xóa có độ trễ hay không?
- Có xóa tất cả version/replica theo ngữ nghĩa cụ thể không?
- Có consumer cần ack hoặc retry không?
- Có legal hold/ngoại lệ lưu không?
- Cần giữ metadata audit khi bản ghi nguồn bị xóa không?
- Backup/restore có đưa dữ liệu trở lại không?

Không dùng TTL tự động của database như **bằng chứng chung** rằng một yêu cầu xóa đã hoàn thành trên mọi hệ.

## 14. Trường hợp cần lưu lâu hơn: exception và legal hold

Privacy by default không cấm mọi ngoại lệ. Có trường hợp nghĩa vụ lưu, kiểm toán, tranh chấp hoặc sự cố an ninh có thể yêu cầu giữ một số dữ liệu lâu hơn. Điều quan trọng là **phạm vi và căn cứ được kiểm tra**, không phải một cờ “keep forever”.

### Một yêu cầu ngoại lệ tối thiểu

| Trường | Cần biết |
| --- | --- |
| `exception_id` | Tham chiếu đến quyết định |
| `asset_scope` | Đúng tài sản/loại bản ghi nào bị ảnh hưởng |
| `purpose_or_obligation_ref` | Vì sao cần giữ |
| `requested_by` và `approved_by` | Ai đề nghị và phê duyệt theo thẩm quyền |
| `effective_at` | Khi nào có hiệu lực |
| `next_review_at` | Khi nào đánh giá lại |
| `access_restrictions` | Ai được đọc trong khi giữ |
| `expiration_or_release_trigger` | Điều kiện kết thúc ngoại lệ |
| `evidence_ref` | Bằng chứng phân quyền, không chép raw dữ liệu |
| `policy_version` | Phiên bản quy tắc liên quan |

### Tránh hai cực đoan

**Cực đoan A:** hết TTL là xóa mọi thứ bất chấp nghĩa vụ đã xác định. Điều này có thể phá hỏng đối soát hoặc vi phạm yêu cầu lưu hợp lệ.

**Cực đoan B:** một tài sản có hold thì giữ **mọi bản tạm, log, cache, processor copy và dữ liệu người khác** vô hạn. Hold phải có scope rõ; có thể cần lưu bản chứng cứ tối thiểu trong vùng hạn chế, không phải nhân bản mọi dữ liệu trung gian.

Ngoại lệ không tự cấp mục đích sử dụng mới. Dữ liệu được giữ để phục vụ một nghĩa vụ có thể cần **hạn chế quyền, cấm phân tích/marketing hoặc sharing ngoài scope**, ngay cả khi chưa đến hạn xóa.

## 15. Dữ liệu nguồn, dữ liệu dẫn xuất và những “đồng hồ” khác nhau

Một nguồn có thể tạo nhiều output và bản sao với mục đích riêng. Ví dụ:

```mermaid
flowchart LR
  SRC["Tài liệu gốc / asset nguồn"] --> OCR["OCR text tạm"]
  SRC --> PRE["Preview / thumbnail"]
  OCR --> STATUS["Verification status"]
  OCR --> CHUNK["RAG chunk / embedding nếu được duyệt"]
  STATUS --> REPORT["Báo cáo tổng hợp"]
  SRC --> BACKUP["Backup/source snapshot"]
  OCR --> LOG["Debug log nếu thiết kế sai"]
  CHUNK --> CACHE["Retrieval/cache"]
  SRC --> PROC["Processor copy"]
  OCR --> POLICY["Source lineage + retention decisions"]
  STATUS --> POLICY
  PRE --> POLICY
  CHUNK --> POLICY
  BACKUP --> POLICY
  LOG --> POLICY
  CACHE --> POLICY
  PROC --> POLICY
```

**Không tự động áp cùng một TTL cho tất cả.**

- **OCR text tạm:** có thể xóa sớm khi đã tạo kết quả cần thiết.
- **Verification status:** có mục đích độc lập; retention phải theo activity đó.
- **RAG chunk:** chỉ tồn tại nếu indexing được phê duyệt; khi nguồn đổi nhãn/xóa phải đánh giá lại và cập nhật index/cache.
- **Backup:** phục vụ khả năng phục hồi, có chính sách và giới hạn riêng.
- **Log:** không nên ghi nguyên ảnh/OCR text ngay từ đầu; nếu đã có, đánh giá và xử lý như một bản sao.
- **Processor:** bên nhận có retention riêng và nghĩa vụ xử lý bản input/output theo thỏa thuận và điều kiện áp dụng.

### Retention không kế thừa máy móc

Lineage giúp **tìm bản sao và đánh giá tác động**, nhưng không phải tất cả output đều phải giữ đúng đến ngày hết hạn của nguồn. Một bản aggregate có thể có mục đích khác, song vẫn cần đánh giá nguy cơ suy luận và điều kiện xử lý. Một bản sao raw thường không được tự hạ bảo vệ chỉ vì gọi là “derived” hoặc “temporary”.

### Xóa khi nguồn đổi hoặc bị xóa

Ngoài expiry theo thời gian, có thể có trigger:

- Source bị xóa/hạn chế hợp lệ.
- Nhãn source nâng hoặc ACL bị thu hồi.
- Activity kết thúc hoặc consent/điều kiện xử lý liên quan thay đổi.
- Bản export đã hết thời gian phục vụ.
- Dữ liệu dẫn xuất không còn purpose độc lập được duyệt.

Cần **reconcile theo lineage**. Không khẳng định mọi dẫn xuất đã biến mất khi chỉ gọi delete trên file nguồn.

## 16. Cache, session, queue và bản tạm: TTL là lưới an toàn

### Cache và session

- Chọn TTL dựa trên **mục đích và rủi ro**, không mặc định “vô hạn để tăng hit rate”.
- Cache theo **tenant, subject, action, purpose, source version/ACL** khi nội dung nhạy cảm.
- Invalidate khi quyền, nhãn hoặc nội dung nguồn thay đổi, **không chờ TTL**.
- Không dùng mỗi query string làm cache key cho dữ liệu riêng của người dùng.
- Session hết hạn cần chặn token/grant; nhưng dữ liệu session ở replica, log hoặc backup có thể cần xử lý riêng.

### Queue, retry và DLQ

- Message có thể mang bản sao raw từ request hoặc tài liệu. Ưu tiên **event với reference và trường tối thiểu**, nếu thực sự cần.
- Retry/DLQ cần retention, giới hạn backlog và người có quyền truy cập.
- Không dùng “chưa ack” làm lý do giữ payload vô thời hạn; thiết kế terminal failure policy.
- Dữ liệu chỉ cần cho consumer đến khi commit/ack đúng; phải tránh xóa quá sớm khiến retry không thể hoàn tất.
- Bản DLQ không tự hết dữ liệu khi event ở primary topic đã được ack.

### Temporary upload

File tạm cần **event-driven delete** và **TTL/sweeper dự phòng**. `try/finally` hữu ích nhưng không chạy được khi process bị kill hoặc host mất. Cần dọn file mồ côi bằng registry có owner, lease và policy. Tránh xóa theo mtime đơn thuần nếu consumer có thể còn dùng.

## 17. Log và telemetry: retention ngắn không thay minimization đầu vào

Một tổ chức có thể đặt log retention rất ngắn nhưng vẫn **ghi password, API token, ảnh giấy tờ hoặc full request body** trong thời gian tồn tại. Điều đó vẫn tạo rủi ro.

Thứ tự ưu tiên:

1. **Không log raw dữ liệu không cần**; dùng allowlist trường telemetry.
2. Dùng correlation ID, event type, reason code, job ID, policy version, outcome.
3. Giới hạn quyền truy cập, export và điểm nhận của log collector.
4. Chọn retention riêng cho log vận hành, security event và audit evidence theo purpose/nghĩa vụ.
5. Kiểm tra retry, debug mode, exception, tracing, APM, crash reporter và query bind log.
6. Khi cần giữ metadata audit để chứng minh xóa, không sao chép nội dung đã xóa vào audit.

### Ví dụ log nên tránh

```text
BAD: POST /verify body = <raw identity document / token>
BAD: deleted user id and full profile JSON = <raw payload>
BAD: cleanup failed at /tmp/customer-name-id-number.pdf

BETTER:
  event=RETENTION_CLEANUP_ATTEMPT
  asset_ref=TEMP-EXAMPLE-104
  policy_ref=RET-TEMP-OCR-EXAMPLE-V1
  decision=RETRY
  reason_code=STORAGE_TIMEOUT
  correlation_ref=CORR-EXAMPLE-104
```

**Audit có retention riêng** không có nghĩa nó phải lưu toàn bộ thông tin nhận dạng mãi mãi. ID, actor và tương quan cũng có thể là dữ liệu liên quan cá nhân, nên áp chính sách quyền và vòng đời phù hợp.

## 18. Backup, snapshot, object versioning và restore

Đây là phần dễ tạo **khoảng cách giữa “đã xóa” và “không còn dữ liệu”**.

### Backup khác dữ liệu phục vụ

Backup tồn tại để phục hồi; nó có thể chứa dữ liệu được xóa ở primary sau thời điểm chụp. Một số cơ chế backup/immutable snapshot không cho phép xóa một record riêng mà không ảnh hưởng tính toàn vẹn hoặc khả năng phục hồi.

Do đó:

- Xác định **vòng quay và thời hạn backup** có căn cứ riêng.
- Giới hạn quyền đọc/giải mã, restore và export.
- Không coi backup là hệ thống để truy vấn thông thường hoặc tái sử dụng dữ liệu.
- Định nghĩa cách **áp lại deletion decisions/ACL/policy** sau restore trước khi mở dịch vụ.
- Có bằng chứng phạm vi và giới hạn xử lý, không tuyên bố xóa tức thời khỏi mọi snapshot nếu chưa có khả năng đó.
- Đánh giá replication, file archive, immutable retention và processor backups.

### Object storage versioning

Với một số object store bật versioning, xóa object hiện hành có thể tạo một **delete marker**, trong khi version cũ vẫn còn. Lifecycle cần bao quát các version phù hợp, multipart parts và replica theo chính sách thực tế. Không suy từ response thành công của lệnh `DELETE` rằng mọi bytes ở mọi vùng đã biến mất.

### Khôi phục dữ liệu đã hết hạn

Một runbook restore nên:

1. Dựng môi trường cách ly, chưa mở endpoint phục vụ.
2. Lấy trạng thái hiện hành về quyền, phân loại, retention, danh sách xóa/hạn chế đã có hiệu lực.
3. Áp migration và các deletion/invalidation có liên quan sau snapshot.
4. Kiểm tra search index, cache, report và downstream.
5. Ghi reconciliation, trường hợp ngoại lệ hoặc bản chưa thể xử lý.
6. Chỉ mở lại luồng phục vụ sau khi đạt điều kiện cho phép.

Restore không được trở thành cách **tái xuất dữ liệu đã bị xóa hợp lệ hoặc phục hồi quyền truy cập cũ**.

## 19. Cryptographic erasure: hữu ích nhưng có điều kiện

**Cryptographic erasure** là làm dữ liệu đã mã hóa không thể giải mã theo giả định mật mã bằng cách hủy hoặc vô hiệu hóa khóa phù hợp, khi không còn bản khóa khác hay bản plaintext có thể truy cập.

Cách này có thể hỗ trợ một số chiến lược xóa ở storage phức tạp, nhưng chỉ khi:

- Dữ liệu được mã hóa bằng **khóa có phạm vi phù hợp**; việc hủy khóa không phá dữ liệu khác còn phải giữ.
- Khóa/version/backup/escrow không còn dùng được sau quy trình.
- Bản plaintext, cache, export, log và processor copies đã được đánh giá riêng.
- Quy trình quản trị khóa, quyền, bằng chứng và kiểm thử được xác minh.
- Mức đảm bảo phù hợp với nghĩa vụ và threat model.

**Mã hóa khi lưu không đồng nghĩa có thể giữ vô hạn**; người có khóa vẫn đọc được dữ liệu. Cũng không nên dùng việc ghi đè file nhiều lần làm cam kết xóa vật lý trên mọi SSD/cloud storage do cơ chế wear leveling, snapshot, copy-on-write hoặc deduplication.

## 20. AI/OCR/RAG: tránh biến dữ liệu tạm thành kho lưu dài

Pipeline AI tạo nhiều bản trung gian và đầu ra dễ bị bỏ sót trong retention schedule.

| Thành phần | Mục đích có thể có | Nguyên tắc retention |
| --- | --- | --- |
| File đầu vào cho OCR/ASR | Trích xuất thông tin cần thiết | Xóa bản tạm khi đã hoàn tất/ack, TTL dự phòng |
| Raw OCR text | Trung gian để xác minh | Không giữ lâu nếu chỉ cần `verification_status` |
| Prompt gửi model | Cung cấp ngữ cảnh cho một lần xử lý | Chỉ đưa trường cần; đánh giá provider logging/retention |
| Response model | Tạo câu trả lời/đề xuất | Chỉ lưu kết quả cần cho activity, không log raw mặc định |
| RAG chunks | Phục vụ retrieval được duyệt | ACL, tenant, lineage, source version và cơ chế xóa |
| Embeddings | Biểu diễn dữ liệu nguồn | Không tự coi anonymous; có retention và quyền phù hợp |
| Prompt/answer cache | Tăng tốc | TTL, per-user/tenant scope, invalidation khi quyền/nguồn đổi |
| Training/eval dataset | Mục đích độc lập nếu có | Cần đánh giá và approval riêng, không tự giữ toàn bộ input |
| Provider logs/backups | Hoạt động của bên nhận | Đối chiếu hợp đồng, subprocessors, retention và xử lý bản sao |

### Tình huống sai phổ biến

Một công cụ hỗ trợ gửi toàn bộ ticket, ảnh giấy tờ và OCR text đến model để trả lời “hồ sơ đã xác minh chưa?”. Sau đó cả prompt và response được giữ “để cải tiến chất lượng” không có thời hạn rõ.

Thiết kế giảm dữ liệu có thể là **không gọi model**, mà truy vấn trực tiếp trạng thái `verification_status` theo quyền người dùng. Nếu model thật sự cần thiết, chỉ cung cấp input được phép, đúng purpose, giới hạn log/provider retention và quản lý bản dẫn xuất theo nguồn.

### Xóa nguồn ảnh hưởng tới index

Khi tài liệu bị xóa hoặc quyền bị thu hồi:

- Xác định chunk/embedding/cache nào có nguồn từ tài liệu.
- Ngừng retrieval các mục không còn hợp lệ **trước khi gửi prompt**.
- Xóa/reindex/invalidate theo policy và kiểm chứng ở index/replica.
- Không dùng prompt “đừng tiết lộ” thay cho quyền trước retrieval.
- Xử lý output đã gửi hoặc cache theo khả năng quản trị thực tế; không hứa có thể xóa tri thức trong mọi model bằng một thao tác database.

## 21. Quyền riêng tư khi thay đổi mặc định trên sản phẩm đang chạy

Thêm retention ngắn vào hệ thống đã có dữ liệu đòi hỏi **migration có kiểm soát**, không chỉ thay một hằng số.

### Kế hoạch rollout

1. **Inventory:** liệt kê dữ liệu đang có theo activity, loại, nhãn, owner, nơi lưu, bản sao và retention hiện tại.
2. **Xác minh lý do giữ:** business owner và người có thẩm quyền đánh giá nghĩa vụ, các cuộc điều tra/tranh chấp liên quan, điều kiện chia sẻ.
3. **Định nghĩa chính sách mặc định mới:** ghi rõ thời hạn/triggers, tuyệt đối không áp một con số cho mọi asset.
4. **Áp dụng cho dữ liệu mới trước:** server tính expiry và tag policy version ngay lúc tạo.
5. **Đánh giá backfill cho dữ liệu cũ:** không tự xóa hàng triệu record mà chưa hiểu mốc tạo, mốc hoàn tất, nghĩa vụ và phụ thuộc.
6. **Thiết kế dry run:** liệt kê candidate theo metadata, số lượng, loại và ảnh hưởng; không lấy raw payload.
7. **Kiểm tra downstream:** backup, BI, log, index, processor, test và chính sách restore.
8. **Phân kỳ rollout:** batch có giới hạn, canary, giám sát lỗi và cơ chế dừng khi sai phạm vi.
9. **Xóa/hạn chế có audit:** ghi outcome thật và số bản sao pending, không tự tuyên bố xóa mọi nơi.
10. **Cập nhật tài liệu/UI:** thông tin retention phải khớp hành vi triển khai và được trình bày dễ hiểu.
11. **Đo và điều chỉnh:** kiểm tra backlog quá hạn, lỗi nghiệp vụ, dữ liệu tồn đọng và sự thay đổi mục đích.
12. **Review khi thay đổi:** feature mới, processor mới, data category mới hoặc quy định/nghĩa vụ thay đổi phải kích hoạt đánh giá lại.

### Backfill không được phá dữ liệu đang dùng

Một field `created_at` rất cũ nhưng ticket đã được mở lại có thể cần đánh giá riêng. Một bản staging có `mtime` cũ nhưng transaction chưa commit vẫn có thể đang phục vụ xử lý hợp lệ. **Không dùng câu lệnh DELETE hàng loạt dựa trên tuổi file/row** như phép thay thế của purpose, state, hold và authorization.

### Phiên bản chính sách

Một record được tạo theo policy V1 và nay có policy V2 cần quy tắc migration rõ. Không tự lấy `expires_at` mới theo mỗi lần đọc nếu điều đó kéo dài retention vô hạn. Ghi **policy version áp dụng, quyết định chuyển tiếp và bằng chứng** để phân biệt lỗi với hành vi được phê duyệt.

## 22. Kiểm toán việc xóa và báo cáo trung thực

Một hệ thống nên phân biệt **ý định**, **thao tác được gửi** và **kết quả đã xác minh**.

| Trạng thái | Ý nghĩa |
| --- | --- |
| `SCHEDULED` | Đã tính thời hạn theo policy, chưa đến lúc xóa |
| `ELIGIBLE` | Đủ điều kiện sau khi kiểm tra mục đích, state và ngoại lệ |
| `DELETING` | Worker đã nhận và đang thao tác |
| `PRIMARY_DELETED` | Bản ở primary backend được xác nhận xóa theo ngữ nghĩa hệ đó |
| `DOWNSTREAM_PENDING` | Cache/index/processor/version/backup chưa đối soát xong |
| `RETRY_REQUIRED` | Backend tạm lỗi hoặc cần chạy lại |
| `HELD` | Có căn cứ giữ được kiểm tra |
| `REVIEW_REQUIRED` | Không đủ thông tin để xác nhận quyền xóa |
| `COMPLETED_WITH_SCOPE` | Hoàn thành trong phạm vi đã được chứng minh và ghi ngoại lệ |
| `FAILED` | Không thể hoàn tất, cần khắc phục/cảnh báo |

### Bằng chứng audit tối thiểu

```yaml
deletion_audit:
  event_id: DEL-EVENT-EXAMPLE-001
  asset_ref: TEMP-OBJECT-EXAMPLE-104
  retention_policy_ref: RET-TEMP-OCR-EXAMPLE-V1
  policy_version: 1
  activity_ref: ACT-SPECIAL-IDENTITY-VERIFICATION
  trigger: PROCESSING_COMPLETED
  requested_at: "2026-11-30T09:10:00Z"
  confirmed_at: "2026-11-30T09:10:02Z"
  actor_type: controlled_cleanup_worker
  result: PRIMARY_DELETED
  verified_scope: one_primary_temp_object
  downstream_reconciliation: PENDING
  raw_value_in_audit: false
  evidence_ref: STORAGE-DELETE-RESULT-EXAMPLE
```

Đây là hồ sơ giả. `PRIMARY_DELETED` **không** chứng minh bản OCR, snapshot, log, processor và backup đã mất. Hãy ghi chính xác điều đã làm và chưa làm được.

### Quyền truy cập vào audit

Audit thường có actor ID, asset IDs, thời gian và hành vi công việc. Đây cũng có thể là dữ liệu liên quan cá nhân, cần **minimization, quyền truy cập, retention và bảo vệ tính toàn vẹn**. Không nhân bản tài liệu gốc vào audit chỉ để chứng minh có thao tác xóa.

## 23. Chỉ số vận hành chứng minh retention ngắn có hiệu lực

Không chỉ đếm số lệnh xóa thành công; cần đo việc **dữ liệu thật sự không bị giữ quá nhu cầu**.

| Chỉ số | Giải thích | Cách diễn giải thận trọng |
| --- | --- | --- |
| `retention_policy_coverage` | Tỷ lệ loại tài sản có owner/purpose/policy | Có policy không có nghĩa đã enforcement |
| `assets_without_expiry` | Dữ liệu lẽ ra có expiry nhưng chưa được gắn | Cần review, không xóa mù |
| `expired_assets_pending` | Số asset quá hạn và chưa được xử lý | Phân loại theo backend, policy, độ nhạy cảm |
| `cleanup_lag` | Từ khi đủ điều kiện đến khi xác nhận xóa | Đánh giá theo hành vi thực của backend |
| `orphan_temp_assets` | Tài sản không khớp registry/owner | Có nguy cơ bị bỏ quên, cần review ownership |
| `hold_exception_count` | Số và tuổi ngoại lệ đang giữ | Không mặc định càng ít càng tốt; quan trọng scope/căn cứ |
| `hold_review_overdue` | Ngoại lệ quá hạn rà soát | Phát hiện hold vô hạn ngoài dự kiến |
| `downstream_delete_pending` | Bản sao chưa có trạng thái cuối | Đòi hỏi lineage và bên nhận |
| `backup_restore_regressions` | Restore làm dữ liệu đã xóa quay lại phục vụ | Test DR và quyền hiện hành |
| `raw_payload_in_logs` | Số đường log còn chứa raw nhạy cảm | Ưu tiên loại nguồn, không chỉ giảm TTL |
| `retention_extension_rate` | Tỷ lệ yêu cầu kéo dài thời hạn | Xem nguyên nhân, quyền và drift |
| `reintroduced_deleted_assets` | Dữ liệu bị xóa xuất hiện lại từ pipeline mới | Kiểm tra ingestion, cache, replay |
| `customer_deletion_outcomes` | Kết quả xử lý yêu cầu xóa hợp lệ | Báo theo scope, không hứa quá khả năng |

Đừng dùng “đã giảm 70% dung lượng” làm bằng chứng duy nhất. Một bản file nhỏ chứa token hoặc số giấy tờ có thể nguy hiểm hơn hàng gigabyte chỉ số phi định danh. **Đánh giá theo loại dữ liệu, người nhận, độ nhạy cảm và thời gian phơi lộ.**

## 24. Test retention: happy path, race, sự cố và quyền

Bộ test phải dùng **dữ liệu giả, environment cô lập** và mô phỏng thời gian thay vì chờ thật lâu. Những con số TTL trong test chỉ là giả lập.

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Tạo temporary asset theo workflow hợp lệ | Server gắn policy, owner, classification và expiry |
| Client yêu cầu `retainForever=true` | Không tự cấp retention vô hạn |
| Client truyền `expires_at` xa trong tương lai | Server bỏ qua/từ chối nếu không đúng quyền và policy |
| Job hoàn tất sớm trước TTL | Dữ liệu tạm được đưa vào cleanup khi không còn consumer |
| Job crash trước `finally` | Sweeper tìm và xử lý asset mồ côi sau khi đủ điều kiện |
| TTL hết nhưng consumer lease còn hiệu lực | Không xóa mù; review và cap hợp lý |
| Hai worker cùng dọn một asset | CAS/idempotency ngăn xóa sai hoặc ghi trùng |
| Backend tạm không sẵn sàng | Retry/backoff và alert; không ghi `COMPLETED` giả |
| Xóa lần hai sau khi lần đầu thành công | Không gây hại; xác minh object identity/version |
| Path chứa `../` hoặc symlink ngoài namespace | Không xóa, chuyển security review |
| Bản ghi có legal hold hợp lệ | Không purge sai; lưu có giới hạn và ghi exception |
| Hold hết điều kiện/được giải phóng | Re-evaluate, không giữ vô hạn vì cờ cũ |
| Dữ liệu nguồn nâng nhãn | Quyền và derived assets được đánh giá lại; không nới retention tự động |
| User rút một lựa chọn chia sẻ | Chặn sharing thích hợp; đánh giá căn cứ giữ khác, không suy xóa mọi thứ |
| Ticket được reopen | Xác minh chính sách/mốc; không reset thời gian một cách tùy tiện |
| Cache hết TTL | Không trả dữ liệu quá hạn; replica/backup cần kiểm tra riêng |
| Source bị xóa nhưng RAG chunk còn | Retrieval bị chặn và index/cache được xử lý theo lineage |
| Log debug chứa raw identity data | Test phát hiện và loại việc log raw tại nguồn |
| Processor OCR còn bản input sau khi primary xóa | Trạng thái `DOWNSTREAM_PENDING`, có quy trình đối soát |
| Backup versioned chứa object cũ | Không báo mọi bản đã xóa chỉ từ primary DELETE |
| Restore snapshot trước thời điểm xóa | Áp lại deletion decisions/ACL trước mở endpoint |
| Job ETL chưa commit | Không xóa staging cần cho đối soát hợp lệ |
| Audit log chứa raw file/secret | Contract test chặn; chỉ giữ metadata tối thiểu |
| Policy đổi từ V1 sang V2 | Asset có migration decision; không tự kéo dài vô hạn |
| Asset không có purpose/owner/retention | Chuyển review/quarantine theo policy, không mặc định forever |
| Bên nhận export đã tải file | Không hứa revoke URL xóa bản họ đã giữ |
| Dataset test dùng production identity data | Không mặc định cho phép; ưu tiên synthetic fixture |
| Hết retention của output nhưng source còn nghĩa vụ | Xử lý output riêng, không tự xóa source hợp lệ |

### Assertion gợi ý

```text
GIVEN temp asset được tạo cho activity đã duyệt
WHEN server persists metadata
THEN policy_ref is present
 AND expires_at is derived server-side
 AND raw data is not included in audit

GIVEN process completed and no active lease remains
WHEN cleanup event is processed
THEN temp asset becomes ELIGIBLE/DELETING
 AND primary deletion is verified before PRIMARY_DELETED

GIVEN expiry has passed but a verified hold applies
WHEN cleanup worker scans
THEN original data is not purged by ordinary workflow
 AND hold owner/scope/next review remain auditable

GIVEN source was deleted after a backup snapshot
WHEN restore is performed
THEN deletion and current access policy are reconciled
 BEFORE the restored application serves users
```

Nếu chỉ dùng mock in-memory, chưa chứng minh được cloud object versioning, database TTL latency, snapshot hoặc quyền thực tế. Cần integration test với hạ tầng test tương ứng cho những rủi ro trọng yếu.

## 25. Những lỗi thường gặp

1. **Retention vô hạn là default** rồi chờ người dùng tự giảm.
2. **Một TTL duy nhất cho mọi tài sản**, bỏ qua khác biệt giữa session, file tạm, ticket, giao dịch, log và backup.
3. **Đặt TTL “ngắn” nhưng không có cleanup worker**, khiến asset quá hạn vẫn phục vụ.
4. **Chỉ xóa khi request hoàn tất**, bỏ qua process crash, timeout, abandoned upload và job retry.
5. **Cho client quyết định expiry/hold**, có thể tạo đường giữ lâu vượt policy.
6. **Dùng `last_accessed_at` làm gia hạn vô hạn** do polling hoặc crawler.
7. **Xóa staging trước commit/ack**, làm mất khả năng hoàn tất giao dịch.
8. **Đánh đồng soft delete với xóa dữ liệu**, quên replica, history, backup.
9. **Xóa file nguồn là xóa mọi dẫn xuất**, bỏ qua OCR, index, embedding, cache, preview và summary.
10. **Tin object DELETE xử lý mọi version**, không kiểm tra delete marker, multipart hoặc replication.
11. **Không xử lý restore**, khiến dữ liệu đã xóa xuất hiện lại.
12. **Giữ raw request trong log nhưng log retention ngắn**, vẫn tạo bản sao nhạy cảm.
13. **Coi masking là không còn dữ liệu gốc**, nhầm display control với storage lifecycle.
14. **Dùng nhãn `RESTRICTED` để suy thời gian lưu lâu hơn**, không xét purpose/nghĩa vụ.
15. **Coi hash/token/embedding là anonymous**, bỏ qua mapping và re-identification.
16. **Tự kéo dài retention khi thêm tính năng AI**, không đánh giá mục đích mới.
17. **Legal hold không có owner/scope/review**, biến mọi exception thành giữ vô hạn.
18. **Không giảm dữ liệu khi đã có nghĩa vụ giữ**, giữ cả bản sao phụ ngoài scope.
19. **Không có event chứng minh xóa**, chỉ dựa dashboard “cleanup succeeded”.
20. **Lưu chính raw nội dung trong deletion audit**, tạo bản sao ngay khi cố xóa.
21. **Chỉ theo dõi số byte đã xóa**, không đo các file nhỏ nhưng rất nhạy cảm.
22. **Không version retention policy**, không giải thích vì sao một record được giữ theo rule cũ.
23. **Không kiểm thử direct API và batch job**, xóa ở UI nhưng backend tiếp tục ingest.
24. **Không giới hạn quyền truy cập khi dữ liệu còn phải lưu**, retention bị hiểu nhầm là entitlement.
25. **Hứa xóa mọi bản ngay lập tức khi backend không hỗ trợ**, tạo thông tin sai cho người dùng.
26. **Xóa ngay mọi dữ liệu theo yêu cầu không xác minh**, gây rủi ro an toàn và phá nghĩa vụ hợp lệ.
27. **Giữ dữ liệu “để phân tích về sau” không có mục đích cụ thể**, tăng nguy cơ chia sẻ rộng.
28. **Không kiểm tra processor/subprocessor**, bên ngoài giữ input/output lâu hơn dự kiến.

## 26. Bài thực hành tổng hợp: mặc định retention cho nền tảng hỗ trợ

Một nền tảng xử lý hỗ trợ, đơn hàng và xác minh tài khoản có các nguồn sau:

- **A — Ticket:** `case_id`, nội dung yêu cầu, trạng thái, nhân viên được phân công.
- **B — Upload giấy tờ:** file gốc gửi trong bước xác minh đặc biệt.
- **C — OCR text:** bản trích xuất của B, có thể chứa thông tin định danh.
- **D — Verification status:** trạng thái cần dùng trong ticket sau khi xác minh.
- **E — File CSV export:** tạo tạm để gửi báo cáo cho một bên nhận được duyệt.
- **F — Debug logs:** hiện lưu nguyên request body và một số raw token.
- **G — RAG index:** chunk/embedding từ A và một phần C, có bản chưa gắn ACL.
- **H — Backup và staging:** snapshot database, bản sao object, test dataset.
- **I — Processor OCR:** một vendor nhận B và trả C, retention của bản input/output chưa được xác minh.
- **J — Session/cache:** các key chứa bản tóm tắt trạng thái và quyền của người dùng.

Hiện hệ thống có cấu hình: **mọi dữ liệu giữ vô hạn trừ khi có người xóa thủ công**; một scheduler dọn file theo mtime cũ; mỗi lần người dùng mở ticket, service cập nhật `last_accessed_at` và vô tình kéo dài retention; team analytics muốn giữ C để training mô hình trong tương lai.

### Yêu cầu

1. Tạo **data-retention inventory** cho A–J: purpose, owner, nhãn, nguồn, đích, trigger, giới hạn lưu, bản sao và evidence.
2. Phân biệt tài sản nên có **event-driven deletion + TTL dự phòng** với tài sản cần một retention schedule theo nghiệp vụ/nghĩa vụ.
3. Thiết kế **default** cho B/C/E/J không giữ vô thời hạn; không tự đặt thời hạn pháp lý hay coi các con số thử nghiệm là production policy.
4. Giải thích vì sao D có thể cần retention riêng với B/C và vì sao G phải có purpose, ACL, lineage trước khi được duy trì.
5. Đề xuất cách sửa `last_accessed_at` để không làm mất absolute cap; mô tả điều kiện gia hạn được chấp thuận.
6. Viết metadata YAML policy cho B, gồm `status`, `owner`, `purpose`, `expires_at`, `delete_trigger`, `hold_state`, `evidence_ref`.
7. Thiết kế cleanup có `idempotency`, `expected_revision`, kiểm tra lease, ownership và lỗi/retry.
8. Mô tả xử lý F, H, I mà không nói “xóa dữ liệu chính là xong”; bao gồm backup restore và provider retention.
9. Viết ba test dương, sáu test âm và hai test tình huống crash/restore.
10. Lập kế hoạch migration từ `forever` sang retention theo purpose cho dữ liệu cũ, có dry run, review và audit.

### Gợi ý đáp án

| Asset | Hướng thiết kế | Lý do |
| --- | --- | --- |
| **A — Ticket** | Retention theo mục đích hỗ trợ/nghĩa vụ cụ thể | Không xóa mù theo TTL của upload |
| **B — Upload** | Xóa bản tạm sau xác minh/ack, TTL dự phòng | Không giữ ảnh chỉ vì tiện debug |
| **C — OCR text** | Chỉ giữ nếu activity còn cần; khi đủ D, đánh giá xóa C | Có thể vẫn chứa dữ liệu định danh |
| **D — Trạng thái** | Kết quả tối thiểu có purpose và thời hạn riêng | Không mặc nhiên kế thừa thời hạn của B |
| **E — CSV export** | TTL cho file phục vụ tải, bản đã gửi có chính sách bên nhận | Link hết hạn không xóa bản recipient đã tải |
| **F — Debug logs** | Ngừng ghi raw ngay tại nguồn; xử lý bản cũ theo policy | Short retention không biện minh raw credential |
| **G — RAG** | Cần review purpose, ACL, tenant, source lineage và deletion | Chunk/embedding không tự vô danh |
| **H — Backup/staging** | Staging xóa theo commit; backup có vòng quay, restore reconciliation | Không nhầm khả năng phục hồi với dữ liệu phục vụ |
| **I — OCR processor** | Xác minh retention, log, subprocessor và việc trả/xóa | Bên ngoài có bản sao độc lập |
| **J — Session/cache** | TTL ngắn theo rủi ro + invalidate theo quyền/nguồn | Polling không gia hạn mãi |

**Ba test dương:** một upload hoàn tất thì cleanup xóa đúng bản tạm khi không còn consumer; session hết hạn không còn dùng được; D được đọc qua API tối thiểu đúng quyền trong thời gian mục đích còn hiệu lực.

**Sáu test âm:** client yêu cầu giữ mãi; job dọn xóa file còn lease; xóa sai tenant/path; RAG trả chunk đã bị thu hồi quyền; raw token còn trong debug log; processor tiếp tục giữ bản ngoài hợp đồng; giữ C để training khi chưa có approval.

**Hai test sự cố:** process crash trước `finally` nhưng sweeper phát hiện asset mồ côi; backup restore chứa dữ liệu đã xóa và phải reconcile policy hiện hành trước khi phục vụ.

**Lộ trình triển khai:** đăng ký policy/owner, áp default cho dữ liệu mới, dry run với metadata cũ, đánh giá hold/nghĩa vụ, migration theo batch và giám sát trạng thái `PRIMARY_DELETED`/`DOWNSTREAM_PENDING`. Không dùng một lệnh SQL quét và xóa toàn bộ dữ liệu quá tuổi dựa trên `mtime`.

### Câu hỏi tự kiểm tra

- Một TTL 30 ngày có phải luôn là “privacy by default” tốt cho mọi loại dữ liệu không?
- Hết hạn session có nghĩa backend chắc chắn đã xóa session ở mọi replica không?
- Một file OCR bị xóa trong bucket có đủ chứng minh processor cũng đã xóa không?
- Nhãn `RESTRICTED` có tự quyết định thời hạn lưu lâu hơn `INTERNAL` không?
- Legal hold có cho phép giữ mọi loại bản sao mãi mãi không?
- Dữ liệu được mã hóa có thể giữ vô hạn mà không cần purpose không?
- Nếu backup phục hồi dữ liệu đã xóa, có thể mở hệ thống ngay mà không đối soát không?

Cả bảy câu trả lời đều là **không**. Hãy xét mục đích, loại tài sản, tình trạng xử lý, ngoại lệ có thẩm quyền, lớp lưu trữ và khả năng kiểm chứng ở từng bản sao.

## Ghi nhớ

**Default retention ngắn là quyết định kiến trúc đặt thời gian lưu có giới hạn và giải trình được ngay khi dữ liệu được tạo**, thay vì mặc định giữ mãi rồi trông chờ người dùng tự dọn. Thời hạn phải theo **mục đích, tính cần thiết, mốc hoàn tất, nghĩa vụ và loại tài sản**; không áp một TTL chung cho file tạm, ticket, log, backup, export và dữ liệu dẫn xuất. Muốn retention thành hiện thực, hệ thống cần **server-side policy, event-driven cleanup, TTL/sweeper dự phòng, kiểm tra hold/lease/revision, retry/idempotency và audit trung thực theo scope**. Ngoài bản chính, phải quản trị **cache, OCR, RAG, log, test, backup, processor và các bản đã chia sẻ**, đồng thời giữ đúng những dữ liệu còn cần cho nhiệm vụ hoặc nghĩa vụ hợp lệ nhưng hạn chế quyền sử dụng ngoài mục đích. Mặc định tốt không phải thời hạn ngắn nhất về mặt con số, mà là **thời hạn ngắn nhất có thể bảo vệ được bằng lý do, thực thi được bằng kỹ thuật và kiểm chứng được trong vòng đời thực tế**.
