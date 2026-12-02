# Data consistency: Tính nhất quán dữ liệu trong toàn bộ vòng đời

Một khách hàng cập nhật email liên hệ trong ứng dụng đặt lịch. Database chính đã lưu giá trị mới, nhưng dịch vụ gửi thông báo vẫn đọc địa chỉ cũ từ cache, kho báo cáo nhận hai giá trị khác nhau và một bản export đã chuyển cho đối tác vẫn chứa email trước đó. Cùng lúc, quyền truy cập của một ticket đã bị thu hồi nhưng search index vẫn cho phép người dùng cũ tìm thấy nội dung. Các thành phần có thể hoạt động “đúng” theo logic cục bộ mà **trạng thái tổng thể của dữ liệu lại thiếu nhất quán**.

**Data consistency** (tính nhất quán dữ liệu) là mức độ mà các giá trị, quan hệ, trạng thái và quy tắc của dữ liệu **không mâu thuẫn ngoài những sai khác đã được xác định và quản lý** khi xét trong cùng một ngữ cảnh, qua các hệ thống và theo thời gian. Trong bảo vệ dữ liệu, nhất quán không chỉ là email giống nhau ở hai bảng: **phân loại, nhãn nhạy cảm, mục đích sử dụng, quyền truy cập, các bản dẫn xuất, thời hạn lưu và quyết định xóa** cũng phải được áp dụng nhất quán ở những nơi chúng có hiệu lực.

Bài học thuộc chương **Accuracy và chất lượng** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến masking, giới hạn thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử xuyên suốt vòng đời.

Sau bài học, người học có thể:

- Phân biệt **consistency** với accuracy, validity, completeness, integrity, freshness và các nghĩa khác của từ “consistency” trong hệ quản trị cơ sở dữ liệu.
- Xác định các quy tắc bất biến (*invariants*) và nguồn dữ liệu có thẩm quyền (*source of truth*) cho một thuộc tính hoặc quy trình.
- Phát hiện mâu thuẫn ở cấp **field, record, quan hệ, phiên bản, bản sao, nhãn, quyền, mục đích và vòng đời**.
- Thiết kế đồng bộ qua API, sự kiện, CDC, outbox, idempotency, versioning và đối soát (*reconciliation*) mà không nhân rộng dữ liệu nhạy cảm không cần thiết.
- Xử lý sai lệch giữa các hệ thống với chiến lược **chọn nguồn đúng, giải quyết xung đột, kiểm chứng và sửa có kiểm soát**, không ghi đè bừa.
- Áp dụng tính nhất quán cho masking, labeling, DLP, retention, deletion, backup/restore, analytics và AI/RAG.
- Viết SQL, policy metadata, pseudocode, test cases và chỉ số đo lường phục vụ quản trị dữ liệu chất lượng.

> **Ngữ cảnh:** Bài dùng những thuật ngữ kỹ thuật và nguyên tắc quản trị chung. Quyền sửa/xóa, mốc retention hoặc điều kiện xử lý dữ liệu cá nhân thực tế phải được xác định theo mục đích, nghĩa vụ và bối cảnh áp dụng; không có một chính sách thời hạn chung cho mọi hệ thống.

## 1. Tính nhất quán nằm ở đâu trong chất lượng dữ liệu?

Trong quản trị dữ liệu, **consistency** là một chiều của chất lượng: các biểu diễn và quan hệ phải thỏa mãn **quy tắc được xác định rõ**. Quy tắc có thể nằm trong một record, giữa nhiều bảng, hoặc giữa các bản sao ở những thời điểm cụ thể.

Ví dụ:

- Trạng thái cuộc hẹn `CANCELLED` không được đồng thời được báo là `COMPLETED` trong cùng một workflow version nếu hai trạng thái loại trừ nhau.
- Một `appointment_id` phải liên hệ với đúng tenant đã xác minh; bảng export không được tự gán tenant khác.
- Báo cáo tổng hợp của cùng tập nguồn, cùng cutoff và cùng định nghĩa trạng thái không nên cho hai kết quả không giải thích được.
- File chứa dữ liệu CONFIDENTIAL không nên mất nhãn hoặc ACL khi chuyển sang OCR, search index và export.
- Một quyết định xóa đã có hiệu lực không nên bị đảo ngược âm thầm khi khôi phục backup cũ.

Nhưng **hai bản sao hoàn toàn giống nhau vẫn có thể cùng sai**. Nếu người dùng nhập nhầm email ngay từ đầu, việc đồng bộ 100% địa chỉ sai không làm dữ liệu trở nên chính xác.

### 1.1. So sánh các chiều chất lượng

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Accuracy — chính xác** | Giá trị có phản ánh thực tế hoặc nguồn có thẩm quyền không? | Email còn dùng được và đúng chủ tài khoản |
| **Consistency — nhất quán** | Các biểu diễn/quan hệ có tuân cùng quy tắc trong ngữ cảnh đã xác định? | Email liên hệ đang hiệu lực khớp giữa hệ thống nguồn và bản sao đã đồng bộ |
| **Validity — hợp lệ** | Giá trị có đúng định dạng, kiểu, domain và constraint? | Email đúng cú pháp theo validator áp dụng |
| **Completeness — đầy đủ** | Những thông tin bắt buộc cho mục đích có đủ? | Cuộc hẹn yêu cầu thông báo có kênh liên hệ hợp lệ |
| **Uniqueness — duy nhất** | Một thực thể có bị tạo bản ghi trùng ngoài quy tắc? | Một idempotency key không tạo hai lần gửi |
| **Timeliness/freshness — kịp thời** | Giá trị có đủ mới so với nhu cầu và SLA? | Cache phản ánh cập nhật trong cửa sổ đã cam kết |
| **Integrity — toàn vẹn** | Quy tắc quan hệ, tính hợp lệ và bảo vệ khỏi sửa trái phép có được giữ? | Foreign key, lịch sử và policy không bị sửa sai quyền |

**Ví dụ:** hai database đều lưu số điện thoại `0000000000`. Chúng nhất quán về chuỗi nhưng có thể không chính xác. Ngược lại, hai nguồn hiển thị ngày `2026-11-30T08:00:00Z` và `2026-11-30T15:00:00+07:00` là **cùng thời điểm**, không phải sai lệch nếu chuẩn hóa timezone đúng.

### 1.2. Nhất quán phải được đánh giá theo ngữ nghĩa

Không nên áp dụng nguyên tắc “các chuỗi phải giống hệt” một cách máy móc:

- Tên người có thể được lưu với Unicode normalization khác nhau.
- Đơn vị đo có thể là mét và centimet; cần chuyển đổi đúng.
- Giá tiền có thể sử dụng các đồng tiền và quy tắc làm tròn khác nhau.
- Timestamps khác timezone nhưng biểu diễn cùng một instant.
- Một số hệ thống giữ **lịch sử** địa chỉ, hệ khác giữ **địa chỉ liên hệ hiện hành**.
- Dữ liệu đã masking có thể cố ý khác dữ liệu nguồn.
- Báo cáo theo ngày, tuần hoặc tháng có độ hạt và cutoff khác nhau.

Vì vậy, trước khi so sánh phải xác định **business meaning, scope, as-of time, version và transformation**.

## 2. Ba nghĩa kỹ thuật khác nhau của “consistency”

Từ “consistency” dễ gây nhầm nếu không chỉ rõ tầng đang nói tới.

| Bối cảnh | Ý nghĩa | Cần kiểm tra |
|---|---|---|
| **Data quality consistency** | Dữ liệu không mâu thuẫn với quy tắc và nguồn có thẩm quyền | Business rules, semantic mapping, duplicate, lineage |
| **ACID Consistency** | Một transaction đưa database từ trạng thái thỏa invariants sang trạng thái cũng thỏa invariants | Constraints, trigger, transaction logic và tính đúng của chương trình |
| **Distributed consistency model** | Các thao tác đọc/ghi được quan sát thế nào giữa các node và thời điểm | Linearizability, causal/session guarantees, eventual convergence, latency |
| **Policy consistency** | Quyền, nhãn, retention và hạn chế xử lý có hiệu lực tương ứng tại nhiều nơi | Policy version, authorization, label propagation, deletion |

**ACID Consistency không đồng nghĩa mọi database trong công ty có cùng giá trị.** Nó chỉ là một phần của mô hình transaction và phụ thuộc các quy tắc được thực thi. Tương tự, tính “consistency” trong định lý CAP liên quan các bảo đảm khi hệ phân tán bị phân hoạch mạng, không phải một thước đo trực tiếp cho dữ liệu có đúng email thật của khách hàng hay không.

### 2.1. Strong consistency và eventual consistency

Trong một số kiến trúc, cập nhật ở nguồn có thể chưa xuất hiện ngay tại replica hoặc index. Cần phân biệt:

- **Strong/linearizable behavior** trong phạm vi một API/hệ thống được thiết kế bảo đảm: một số thao tác đọc phải thấy kết quả phù hợp thứ tự ghi và mô hình nhất quán đã cam kết.
- **Eventual consistency:** khi không có cập nhật mới và hệ thống hoạt động theo giả định thích hợp, các bản sao **được kỳ vọng hội tụ**; không hứa mọi lần đọc đều thấy giá trị mới ngay.
- **Bounded staleness:** chấp nhận sai khác về độ trễ trong giới hạn được định nghĩa.
- **Read-your-writes hoặc session guarantees:** có thể bảo đảm một người dùng thấy cập nhật của chính họ qua một số đường đọc.

Không thể nói “eventual consistency nghĩa là chắc chắn sau vài giây sẽ đúng”. Cần **cơ chế giao sự kiện đáng tin, theo dõi lag, retry, DLQ, version và đối soát** mới có thể vận hành theo mục tiêu đặt ra.

### 2.2. Mức yêu cầu khác nhau theo tác vụ

| Tác vụ | Sai khác có thể chấp nhận? | Hướng thiết kế |
|---|---|---|
| Xác minh quyền xem một hồ sơ nhạy cảm | Quyền cũ còn mở thường không chấp nhận | Kiểm tra quyền tại nguồn đáng tin và có cơ chế thu hồi kịp thời |
| Trạng thái người dùng vừa cập nhật | Nên đọc giá trị mới theo trải nghiệm đã cam kết | Read-your-writes hoặc truy vấn nguồn phù hợp |
| Dashboard số lượng theo ngày | Có thể chấp nhận lag được công bố | Cutoff, watermark, quality status |
| Đồng bộ search index | Có thể có khoảng trễ vận hành | Version, lag monitoring, filter quyền trước retrieval |
| Gửi thông báo giao dịch | Trùng/sai người nhận gây tác động đáng kể | Idempotency, kiểm tra contact và trạng thái trước khi gửi |
| Xóa dữ liệu đã hết mục đích | Có thể có quy trình nhiều tầng, nhưng không được tái mở xử lý sai | Tombstone, propagation, verification, restore suppression |

Đặc biệt, **độ trễ trong đồng bộ dữ liệu** và **độ trễ trong thu hồi quyền** không nhất thiết được chấp nhận ở cùng mức. Phải xác định rủi ro cho từng use case.

## 3. Những dạng thiếu nhất quán thường gặp

### 3.1. Mâu thuẫn trong một bản ghi

Ví dụ:

~~~json
{
  "appointment_ref": "appt-demo-004",
  "status": "CANCELLED",
  "completed_at": "2026-11-30T10:00:00Z",
  "cancellation_reason": null
}
~~~

Có thể có mâu thuẫn với quy tắc nghiệp vụ nếu một cuộc hẹn bị hủy không thể có `completed_at`. Nhưng **quy tắc thực tế phải rõ ràng**: một hệ thống có thể cho phép hoàn tất rồi hoàn tiền/hủy về mặt tài chính. Không thể suy ra dữ liệu sai từ tên field khi chưa hiểu state machine.

### 3.2. Mâu thuẫn giữa bảng và quan hệ

Một `support_ticket` tham chiếu `customer_id` không tồn tại hoặc thuộc tenant khác. Foreign key có thể bắt lỗi mất quan hệ cơ bản, nhưng không nhất thiết phát hiện **lỗi tenant isolation** hoặc sai đối tượng nghiệp vụ. Quy tắc cần xét cả ID và thuộc tính bối cảnh.

### 3.3. Mâu thuẫn giữa hệ thống

Ứng dụng đã sửa email, notification service vẫn dùng contact cũ. Hoặc dữ liệu từ CRM và booking có cùng tên trường `status` nhưng ý nghĩa khác nhau. Đây có thể là **lag hợp lệ** hoặc **mapping sai**; cần so thời điểm, business semantics và nguồn.

### 3.4. Mâu thuẫn theo thời gian

Một hệ thống ghi `updated_at` theo clock local, hệ khác theo UTC; một event đến muộn và ghi đè một event mới. Nếu chọn “timestamp lớn nhất” mà đồng hồ hoặc event time không đáng tin, có thể mất bản cập nhật hợp lệ.

### 3.5. Mâu thuẫn về policy bảo vệ

Những ví dụ quan trọng cho module:

- Dataset nguồn có label CONFIDENTIAL nhưng file export bị gắn INTERNAL.
- Một ticket đổi ACL nhưng vector index vẫn lưu ACL cũ.
- Mục đích xử lý đã kết thúc nhưng scheduled job vẫn phân tích dữ liệu.
- API đã chặn chia sẻ ngoài công ty nhưng BI export có public link.
- Retention của dữ liệu gốc hết hạn nhưng cache, log hoặc file tạm vẫn còn.
- Người dùng được phép sửa một địa chỉ liên hệ nhưng bản thông báo trong queue chưa kiểm tra lại trạng thái trước khi gửi.

**Policy inconsistency có thể dẫn tới lộ dữ liệu dù giá trị nghiệp vụ hoàn toàn chính xác.**

## 4. Định nghĩa bất biến dữ liệu (data invariants)

Một invariant là điều kiện được hệ thống yêu cầu phải luôn đúng **trong phạm vi và trạng thái đã xác định**. Invariant khác một “kỳ vọng thông thường” có nhiều ngoại lệ chưa mô tả.

Ví dụ:

| Invariant | Phạm vi | Ví dụ kiểm chứng |
|---|---|---|
| Mỗi record luôn thuộc đúng một tenant đã xác minh | Bảng nghiệp vụ multi-tenant | `tenant_id` không NULL và authorization quan hệ đúng |
| Một trạng thái không thể chuyển ngược khi chưa có workflow hợp lệ | State machine | Valid state transitions và event version |
| Không có bản export thô ngoài field allowlist đã duyệt | Export theo purpose | Output schema validation |
| Một destination chỉ nhận dữ liệu đúng recipient scope | API/message/vendor | Kiểm tra policy trước truyền |
| Nhãn nhạy cảm phải theo quy tắc lan truyền/đánh giá lại | Copy và derived asset | Label provenance và source version |
| Dữ liệu đã xóa theo quyết định còn hiệu lực không được phục vụ lại | Primary/replica/restore | Deletion ledger và restore validation |
| Log chẩn đoán không chứa credential thô | Log/trace/collector | Canary và schema allowlist |
| Mỗi sự kiện nhận lặp không tạo hai tác dụng ngoài ý muốn | Consumer | Idempotency key/deduplication |

**Đừng định nghĩa invariants bất khả thi.** Ví dụ “mọi cache phải chứa cùng một giá trị tại mọi mili giây” mâu thuẫn với cache bất đồng bộ nếu không có cơ chế và chi phí phù hợp. Thay bằng cam kết về độ trễ, cách phát hiện hoặc nguồn đọc trong tác vụ nhạy cảm.

### 4.1. Quy tắc nghiệp vụ phải có owner

Các quy tắc như “hồ sơ hoàn tất không được sửa” có thể bị ngoại lệ bởi hoạt động hiệu chỉnh hoặc yêu cầu hợp lệ. Business/data owner xác định ngữ nghĩa; engineering triển khai; security đánh giá quyền; privacy/legal xác định điều kiện xử lý khi có dữ liệu cá nhân.

Không tự tạo một `CHECK` constraint rồi coi đó là quyết định nghiệp vụ đã được duyệt.

## 5. Source of truth và system of record

**Source of truth** là nguồn được chỉ định có thẩm quyền đối với một khái niệm hoặc thuộc tính trong một phạm vi. Một tổ chức có thể có nhiều nguồn có thẩm quyền **cho các thuộc tính khác nhau**.

Ví dụ:

- Booking service có thẩm quyền về trạng thái cuộc hẹn.
- Identity service có thẩm quyền về định danh tài khoản.
- Preference service có thẩm quyền về lựa chọn liên hệ hiện hành.
- Policy registry có thẩm quyền về classification và quyền xử lý đã phê duyệt.
- Retention registry có thẩm quyền về mốc giữ/xóa theo asset/purpose.
- Audit service ghi lịch sử quyết định có trách nhiệm theo chức năng riêng.

Không nhất thiết dùng một database làm “nguồn duy nhất cho mọi dữ liệu”. Điều quan trọng là **định nghĩa ranh giới sở hữu và quy tắc giải quyết xung đột**.

### 5.1. Ma trận sở hữu thuộc tính

| Thuộc tính / quyết định | Nguồn có thẩm quyền (minh họa) | Bản sao được phép | Điều kiện đồng bộ |
|---|---|---|---|
| `appointment.status` | Booking service | Notification, BI | Event version + cutoff |
| `account.contact_email` | Profile/contact service | Notification | Chỉ trong purpose được duyệt, theo freshness cần |
| `ticket.assignee` | Support assignment service | Support UI, search | Thu hồi truy cập khi assignment đổi |
| `asset.classification` | Classification registry | API, object metadata, index | Version/provenance; chưa có nhãn thì hạn chế |
| `purpose.approval` | Purpose registry | Policy decision caches | Thu hồi/đổi mục đích có hiệu lực |
| `retention.rule` | Retention registry | Data lifecycle jobs | Đúng policy version và time anchor |
| `deletion_decision` | Deletion coordinator/ledger | Replica, cache, index | Tái áp dụng sau restore |

Ma trận này cần có **owner, độ trễ chấp nhận, lỗi xử lý và cơ chế reconciliation**. Nếu nguồn có thẩm quyền là service có thể bị ngưng, phải thiết kế hành vi an toàn khi nó không sẵn sàng.

### 5.2. Không sửa dữ liệu nguồn theo bản sao một cách tùy tiện

Ví dụ warehouse lưu địa chỉ cũ hơn profile service. Không được lấy địa chỉ trong warehouse để ghi đè profile chỉ vì job warehouse chạy sau. Cần:

1. Xác nhận trường đang so sánh có cùng ý nghĩa.
2. Kiểm tra source version và event history.
3. Xác định giá trị có thẩm quyền.
4. Kiểm tra bản ghi thuộc người/tenant nào.
5. Đánh giá nghĩa vụ hoặc hạn chế trong việc cập nhật.
6. Áp dụng bản sửa có version/audit và kiểm chứng downstream.

## 6. Canonical data model và chuẩn hóa ngữ nghĩa

Các hệ thống có thể khác nhau về tên trường, enum, timezone, precision và quy tắc `NULL`. Để nhất quán phải có **data contract** mô tả những khác biệt này.

### 6.1. Những vấn đề thường gặp

| Vấn đề | Hệ thống A | Hệ thống B | Cách kiểm soát |
|---|---|---|---|
| Trạng thái | `DONE` | `COMPLETED` | Mapping có version, không so chuỗi trực tiếp |
| Timezone | UTC | GMT+7 | Chuẩn hóa instant và định nghĩa lịch địa phương |
| Giá trị thiếu | `NULL` | `""` | Quy định missing/unknown/not-applicable |
| Phone | Định dạng quốc tế | Chuỗi người dùng nhập | Chuẩn hóa có ngữ cảnh quốc gia, không suy đoán |
| Đơn vị | giây | mili giây | Schema có đơn vị và validation |
| Amount | số nguyên đơn vị nhỏ | decimal đơn vị tiền | Quy tắc chuyển đổi, currency và làm tròn |
| Nhãn nhạy cảm | `RESTRICTED` | `CONFIDENTIAL` | Taxonomy mapping được phê duyệt |
| ID | ID nội bộ | Partner reference | Bảng ánh xạ theo purpose, bảo vệ join |

Cẩn trọng khi chuẩn hóa dữ liệu cá nhân: **tên người không phải lúc nào cũng có thể quy về một biểu diễn duy nhất**. Việc “sửa cho giống nhau” có thể tạo sai lệch văn hóa/ngôn ngữ hoặc ghi đè giá trị người dùng cung cấp hợp lệ.

### 6.2. Data contract nên mô tả ngữ nghĩa

Một schema tốt nêu **type, unit, nullable, domain, owner, purpose, classification và version**. Một trường tên `timestamp` là chưa đủ nếu không biết đó là thời điểm phát sinh sự kiện, thời điểm ghi database hay thời điểm ingest vào warehouse.

Với timezone, báo cáo “theo ngày tại Việt Nam” có thể cần nhóm theo lịch địa phương của nghiệp vụ, không chỉ `date_trunc` trên timestamp UTC. Phải định nghĩa cả lịch tính ngày và quy tắc biên.

## 7. Nhất quán dữ liệu và tính tối thiểu hóa

Càng tạo nhiều bản sao và field không cần, hệ thống càng khó duy trì nhất quán.

Một dashboard chỉ cần số lịch hẹn theo tháng nhưng lại copy toàn bảng `appointments` chứa email, điện thoại và ghi chú. Khi người dùng sửa email hoặc có yêu cầu xóa, mọi bản sao của những trường ấy đều phải được xử lý. Nếu dashboard chỉ nhận **kết quả tổng hợp đã đánh giá rủi ro**, số điểm đồng bộ và phạm vi dữ liệu nhạy cảm giảm đi.

**Minimization là một biện pháp giảm độ phức tạp consistency**:

- Ít field → ít quy tắc chuyển đổi, cập nhật và xung đột.
- Ít bản sao → ít nơi cần propagation và deletion.
- Ít recipient → phạm vi đối soát nhỏ hơn.
- Retention phù hợp → ít dữ liệu lịch sử phải đồng bộ.
- Purpose rõ → dễ xác định nguồn đúng và độ chính xác cần thiết.

Tuy nhiên, **không xóa các record cần giữ chỉ để đạt consistency metric**. Data owner và vai trò thẩm quyền phải xác nhận mục đích, nghĩa vụ và scope trước khi sửa/xóa.

## 8. Mô hình đồng bộ: event, CDC, outbox và reconciliation

Trong hệ thống nhiều dịch vụ, việc cập nhật một bản ghi nguồn thường cần lan tới read model, cache, search, BI hoặc vendor. Có nhiều lựa chọn, mỗi cách có trade-off.

| Cơ chế | Công dụng | Rủi ro cần kiểm soát |
|---|---|---|
| **Synchronous API lookup** | Đọc trạng thái hiện hành từ nguồn khi cần | Độ trễ, availability, quyền và truy vấn quá mức |
| **CDC (Change Data Capture)** | Phát thay đổi từ database | Có thể đưa cả field nhạy cảm vào pipeline; mapping schema |
| **Transactional outbox** | Ghi state và bản ghi outbox trong cùng transaction | Consumer lặp, lag, cleanup và phân quyền outbox |
| **Event-driven integration** | Consumer nhận domain events | Event trễ, trùng, sai thứ tự, thiếu schema version |
| **Periodic reconciliation** | Đối chiếu nguồn với bản sao hoặc policy | Chi phí scan, privacy và dữ liệu trung gian |
| **On-demand refresh** | Chỉ cập nhật khi có truy vấn | Dữ liệu cũ trước refresh; race |
| **Batch snapshot** | BI hoặc báo cáo theo cutoff | Không phải trạng thái realtime; cần snapshot version |

### 8.1. Vì sao outbox hữu ích?

Nếu service sửa trạng thái rồi gửi message theo hai thao tác độc lập, có thể xảy ra:

1. Database commit thành công nhưng publish event thất bại → downstream không biết thay đổi.
2. Publish event thành công nhưng database rollback → consumer nhận trạng thái chưa có hiệu lực.

Mẫu **transactional outbox** ghi thay đổi nghiệp vụ và một record outbox trong cùng transaction của database, sau đó publisher gửi event. Tuy nhiên, nó **không tự bảo đảm exactly-once processing tại mọi consumer**: publisher có thể gửi trùng; consumer phải có idempotency/deduplication.

### 8.2. Event nên tối thiểu hóa nội dung

Một event kiểu `appointment_contact_updated` không nhất thiết phát địa chỉ email mới cho toàn bộ consumer. Có thể phát **reference, version và loại thay đổi**, rồi consumer được phép lấy projection cần thiết qua API.

Ví dụ event đã giảm dữ liệu:

~~~json
{
  "event_id": "evt-demo-884",
  "event_type": "appointment_contact_updated",
  "asset_ref": "appointment-demo-104",
  "source_version": 18,
  "occurred_at": "2026-11-30T08:05:00Z",
  "schema_version": 2,
  "source_service": "booking"
}
~~~

Các ID chỉ là dữ liệu giả lập; một asset reference vẫn có thể liên kết tới cá nhân, nên cần permission, purpose và retention phù hợp.

### 8.3. Không giả định mọi consumer cần cùng sự kiện

BI có thể chỉ cần cập nhật count, notification cần contact hiện hành, còn security audit chỉ cần metadata. Dùng một event chứa full object cho mọi consumer tạo thêm rủi ro lộ và tăng gánh nặng consistency. Nên thiết kế **event contract theo mục đích**.

## 9. Event ordering, versioning và idempotency

Một consumer có thể nhận:

- Event phiên bản 19 trước phiên bản 18.
- Cùng event phiên bản 18 nhiều lần do retry.
- Event `delete` đến trước bản `update` cũ bị trì hoãn.
- Hai cập nhật hợp lệ từ hai nguồn nhưng chưa có quy tắc phân xử.

Nếu consumer áp “event đến sau thì thắng”, dữ liệu có thể bị đảo về trạng thái cũ hoặc **tái xuất hiện sau khi xóa**.

### 9.1. Quy tắc phiên bản

Đối với một thực thể có nguồn có thẩm quyền, có thể áp một **monotonic source version** do nguồn cấp theo thứ tự cập nhật. Consumer:

1. Tìm state hiện tại và version đã áp.
2. Nếu event trùng ID → bỏ qua tác dụng lặp.
3. Nếu version cũ hơn hoặc bằng đã xử lý → không ghi đè state mới.
4. Nếu có khoảng trống version → chờ, gọi API lấy trạng thái, hoặc chuyển reconciliation tùy thiết kế.
5. Nếu là sự kiện xóa/hạn chế → thực thi theo rule vòng đời và tombstone, tránh phục hồi bằng event cũ.

Không phải mọi nguồn hỗ trợ số version toàn cục; có thể dùng sequence theo entity, CDC position hoặc cơ chế ordering tương đương. Phải nêu **miền bảo đảm** của mỗi version: version theo record không thể dùng để sắp thứ tự tất cả record.

### 9.2. Idempotency không chỉ là bỏ trùng message

Một notification worker có thể nhận event hai lần. Nếu dùng event ID để deduplicate nhưng mỗi lần gọi email provider vẫn tạo tác dụng lặp, logic chưa idempotent ở **toàn bộ nghiệp vụ**.

Cần thiết kế:

- Idempotency key gắn với thao tác và phạm vi.
- Storage ghi nhận kết quả có transaction/đối soát phù hợp.
- Retry và trạng thái chưa chắc chắn khi provider đã nhận nhưng callback thất bại.
- Giới hạn lưu idempotency key theo chu kỳ thực tế.
- Không lưu request payload nhạy cảm vào bảng dedup nếu chỉ cần key/hash an toàn.

## 10. Sơ đồ nhất quán xuyên hệ thống

~~~mermaid
flowchart TD
    A["Người dùng cập nhật dữ liệu"] --> B["API kiểm tra purpose, owner, record scope"]
    B --> C["Primary source: transaction + version"]
    C --> D["Transactional outbox"]
    D --> E["Event broker có retry/DLQ"]
    E --> F["Consumer: version + idempotency"]
    F --> G["Read model / cache"]
    F --> H["Search / index"]
    F --> I["BI projection / aggregate"]
    C --> J["Policy/label & lineage registry"]
    J --> K["Authorization và retention"]
    K --> F
    C --> L["Reconciliation jobs theo scope"]
    G --> L
    H --> L
    I --> L
    E -. "Lag hoặc event lỗi" .-> M["Monitor + quarantine metadata"]
    M --> L
    L --> N["Repair có review + evidence"]
~~~

Sơ đồ là minh họa **một kiến trúc**. Một ứng dụng monolith nhỏ có thể không cần message broker/outbox; một database transaction và constraints có thể đáp ứng phần lớn nhu cầu. Chọn giải pháp theo số hệ thống, độ trễ chấp nhận, rủi ro và năng lực vận hành.

**Mọi luồng phải dùng đúng nhãn và mục đích**, không biến pipeline đồng bộ thành kênh sao chép toàn bộ dữ liệu nhạy cảm.

## 11. SQL: kiểm tra consistency tại database

Ví dụ giả định về bảng lịch hẹn và lịch sử trạng thái trong PostgreSQL:

~~~sql
CREATE TABLE appointments (
    appointment_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status TEXT NOT NULL,
    status_version BIGINT NOT NULL,
    appointment_time TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    contact_ref TEXT
);

CREATE TABLE appointment_status_history (
    appointment_id UUID NOT NULL,
    source_version BIGINT NOT NULL,
    event_time TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (appointment_id, source_version),
    FOREIGN KEY (appointment_id) REFERENCES appointments(appointment_id)
);
~~~

Lược đồ chỉ minh họa; `contact_ref` có thể vẫn liên kết đến người dùng và cần bảo vệ. Không dùng bảng lịch sử này để giữ vô thời hạn nếu không có purpose/retention được phê duyệt.

### 11.1. Kiểm tra trạng thái với quy tắc cụ thể

Giả sử nghiệp vụ quy định **nếu trạng thái là COMPLETED thì phải có completed_at**. Có thể khảo sát:

~~~sql
SELECT COUNT(*) AS invalid_completed_count
FROM appointments
WHERE status = 'COMPLETED'
  AND completed_at IS NULL;
~~~

Đây chỉ là **một chiều kiểm tra**. Không kết luận các trạng thái khác bắt buộc phải `completed_at IS NULL` nếu quy trình cho phép đã hoàn thành rồi phát sinh trạng thái khác.

Trong hệ có rule bất biến thích hợp, có thể dùng `CHECK` constraint; mọi ngoại lệ và migration của dữ liệu cũ cần được xem trước khi thêm constraint.

### 11.2. Đếm xung đột phiên bản trong history

~~~sql
-- Giả sử version được tăng liên tục theo một appointment.
SELECT appointment_id,
       COUNT(*) AS history_rows,
       MIN(source_version) AS first_version,
       MAX(source_version) AS last_version
FROM appointment_status_history
GROUP BY appointment_id
HAVING COUNT(*) <> MAX(source_version) - MIN(source_version) + 1;
~~~

Query này **chỉ phù hợp nếu** source version theo entity tăng từng đơn vị, history chứa đủ mọi lần cập nhật được yêu cầu và không có hành vi gộp event; nếu không, số lỗ hổng có thể là bình thường. Cần định nghĩa semantics trước khi coi kết quả là lỗi.

### 11.3. Kiểm tra tenant và quyền

Trong hệ đa tenant, chỉ so khớp ID chưa đủ. Một query reconciliation dùng ID từ tenant A để đọc bản ghi tenant B có thể làm lộ dữ liệu.

Những câu lệnh kiểm tra phải có **tenant scope, purpose, thời gian và quyền** từ nguồn đáng tin. Không tạo một endpoint “quality check” có thể truy vấn toàn bộ danh tính khách hàng.

## 12. Mẫu data contract có version và phân loại

Có thể mô tả một domain event và trách nhiệm chất lượng bằng metadata. YAML dưới đây chỉ là **mẫu học tập**, không phải cú pháp cấu hình mặc định của Spring Boot, Kafka hoặc một policy engine.

~~~yaml
contract_id: BOOKING_APPOINTMENT_STATUS_V2
contract_version: 2
owner: booking-data-owner
source_of_truth: booking-service
source_asset_id: booking/appointments

purpose:
  id: APPOINTMENT_WORKFLOW_SYNC
  approved_consumers:
    - booking-notification-service
    - booking-reporting-projection
  secondary_use: requires_separate_review

record_identity:
  key: appointment_ref
  tenant_scope: verified_tenant_from_source
  source_version_field: source_version

fields:
  appointment_ref:
    type: string
    required: true
    category: PSEUDONYMOUS_REFERENCE
  status:
    type: enum
    values: [CREATED, CONFIRMED, COMPLETED, CANCELLED]
    required: true
  source_version:
    type: integer
    required: true
    rule: monotonically_increasing_per_appointment
  event_time:
    type: timestamp
    format: iso8601_utc
    required: true

consistency:
  source_version_precedence: true
  reject_unknown_schema_version: true
  duplicate_event_action: IGNORE_SIDE_EFFECT
  stale_event_action: DO_NOT_OVERWRITE
  gap_action: RECONCILE_FROM_VERIFIED_SOURCE
  bounded_lag_policy_ref: BOOKING_EVENT_FRESHNESS_V2

classification:
  source_label_registry_ref: DATA_LABELS_BOOKING_V3
  unknown_label_action: RESTRICT_AND_REVIEW
  prohibit_raw_contact_fields: true

downstream:
  log_raw_payload: false
  consumer_identity_required: true
  lineage_required: true
  retention_policy_ref: BOOKING_EVENT_LIFECYCLE_V2
  deletion_sync_ref: BOOKING_DATA_DELETION_V2

governance:
  review_on_schema_change: true
  review_on_recipient_change: true
  review_on_purpose_change: true
  audit_metadata_only: true
~~~

Một hợp đồng có field version giúp consumer từ chối thay đổi không tương thích thay vì đoán cách xử lý. Nhưng YAML này **không tự tạo tính nhất quán**; nguồn, publisher, consumer và kiểm thử phải thực thi các quy tắc tương ứng.

### 12.1. Phân loại PSEUDONYMOUS_REFERENCE không có nghĩa vô danh

Một mã `appointment_ref` có thể được join với database nguồn để xác định chủ thể. Hãy xem category này là **mô tả mức liên kết**, không phải căn cứ hạ nhãn tự động. Cần đánh giá lại classification của các bản dẫn xuất tùy nội dung và khả năng tái nhận diện.

## 13. Pseudocode: consumer chống event cũ và trùng

~~~text
onAppointmentEvent(event, consumerIdentity):
    validateTrustedProducer(event)
    validateSchemaVersion(event)
    authorizeConsumerPurpose(consumerIdentity, event.contractId)

    if event.containsFieldsOutsideAllowlist:
        rejectAndReviewWithoutLoggingRawPayload()

    key = verifiedTenant(event) + ":" + event.appointmentRef

    with databaseTransaction():
        state = projectionRepository.lockState(key)

        if processedEvents.contains(event.eventId):
            return ALREADY_PROCESSED

        if state.deletionDecisionBlocks(event):
            recordMetadataOnly(event.eventId, "SUPPRESSED_AFTER_DELETE")
            return REJECTED

        if event.sourceVersion <= state.sourceVersion:
            processedEvents.register(event.eventId)
            return STALE_OR_DUPLICATE

        if not expectedVersionTransition(state, event):
            enqueueReconciliation(key, event.sourceVersion)
            return PENDING_RECONCILIATION

        projected = approvedMinimalProjection(event)
        projectionRepository.update(key, projected, event.sourceVersion)
        processedEvents.register(event.eventId)

    emitMetadataOnly("APPOINTMENT_PROJECTION_UPDATED", key)
    return APPLIED
~~~

Pseudocode minh họa một consumer với transaction cục bộ. Cần thiết kế đầy đủ hơn cho trường hợp:

- Bản ghi chưa tồn tại và event khởi tạo hợp lệ.
- Transaction commit nhưng message acknowledgment thất bại.
- Hai consumer xử lý cùng entity đồng thời.
- Bản ghi đang chịu legal hold, có quyết định xóa, hoặc quyền đã thay đổi.
- Event thiếu version, producer đổi schema và bộ nhớ cache dùng version cũ.
- Reconciliation kết luận phải sửa source hay projection.

**Không lưu event payload nhạy cảm vào bảng processed_events** nếu chỉ cần event ID, version, source và timestamp metadata. Khi trạng thái không chắc chắn, đừng ghi đè bằng giá trị “mới nhất theo thời điểm nhận”.

## 14. Reconciliation: đối soát mà không nhân bản dữ liệu thừa

**Reconciliation** là quy trình phát hiện và xử lý sai khác giữa các hệ thống hoặc giữa trạng thái thực với invariant. Nó không nhất thiết đồng nghĩa **copy toàn bộ nguồn sang một file để so sánh**.

Một quy trình tốt:

1. Xác định câu hỏi và scope: asset, tenant, record range, cutoff, version.
2. Xác định nguồn có thẩm quyền và transformation mong đợi.
3. Dùng metadata, counts, aggregate checks hoặc checksum phù hợp để **phát hiện vùng sai khác**.
4. Chỉ truy xuất dữ liệu chi tiết của những record cần kiểm tra trong vùng được phân quyền.
5. Phân loại lỗi: lag, schema mapping, duplicate, stale event, quyền, xóa, sai nguồn hoặc lỗi nghiệp vụ.
6. Xác định tác động và người có thẩm quyền quyết định sửa.
7. Sửa theo batch có checkpoint và idempotency; không làm quá trình repair tạo thêm bản sao nhạy cảm.
8. Kiểm chứng sau sửa, ghi bằng chứng metadata và phòng ngừa tái phát.

### 14.1. Không dùng checksum ngây thơ cho dữ liệu cá nhân

Hash một chuỗi email không tự làm dữ liệu vô danh: có thể bị đoán qua từ điển, dùng để join hoặc trở thành định danh ổn định. Nếu dùng fingerprint để đối soát, hãy đánh giá khả năng liên kết, khóa HMAC, phạm vi giữ, thời hạn và quyền so sánh. Tránh truyền bảng hash của mọi khách hàng tới vendor chỉ vì “không có email bản rõ”.

**Counts, sum và checksums có thể cho kết quả giống dù các record khác nhau**, hoặc khác do thứ tự, encoding và chuẩn hóa. Chọn phép so sánh theo yêu cầu chất lượng; không coi một checksum khớp là chứng minh tính chính xác nghiệp vụ.

### 14.2. Khi nào cần dữ liệu chi tiết?

Một lỗi có thể là một số tài khoản bị gán sai email. Để sửa chính xác, có thể cần kiểm tra record trong nguồn đáng tin. Khi đó:

- Hạn chế case/tenant/field.
- Không export nguyên bảng sang ticket/CSV để đối soát.
- Dùng quyền truy cập có thời hạn, audit metadata.
- Phân biệt **thông tin liên hệ người dùng cung cấp** với một giá trị đoán từ nguồn khác.
- Tham vấn data owner và vai trò phù hợp nếu ảnh hưởng quyền của cá nhân hoặc nghĩa vụ xử lý.

## 15. Conflict resolution: không dùng “last write wins” tùy tiện

Trong một số hệ thống, chiến lược **last-write-wins** có thể phù hợp với giá trị không quan trọng và clock đáng tin. Nhưng với dữ liệu cá nhân, quyền truy cập hoặc trạng thái xóa, quyết định này có thể nguy hiểm.

### 15.1. Những chiến lược cần cân nhắc

| Chiến lược | Khi phù hợp | Rủi ro |
|---|---|---|
| Source-of-truth wins | Một nguồn có thẩm quyền rõ cho field | Cần bảo đảm nguồn không sai và biết thời gian hiệu lực |
| Monotonic version | Cập nhật có thứ tự theo entity | Không giải quyết xung đột giữa hai nguồn độc lập |
| Business rule precedence | Có luật nghiệp vụ rõ về trạng thái | Sai khi luật chưa xét ngoại lệ |
| Compare-and-swap | Tránh ghi đè cập nhật đồng thời | Cần xử lý conflict và retry |
| Merge theo field | Nhiều field có owner độc lập | Có thể tạo record không hợp lệ nếu quan hệ giữa field |
| Human review | Sai khác ảnh hưởng cá nhân hoặc tính pháp lý | Chậm, cần giữ an toàn trong lúc chờ |
| CRDT hoặc cấu trúc hội tụ chuyên biệt | Một số kiểu dữ liệu cho phép hợp nhất phi tập trung | Không dùng chung cho mọi record hay quyết định quyền/xóa |

**Không nên lấy giá trị mới nhất rồi xóa lịch sử ngay** nếu còn yêu cầu truy vết hoặc sửa sai. Tuy nhiên lịch sử cũng phải có purpose, classification và retention phù hợp.

### 15.2. Ví dụ xung đột địa chỉ liên hệ

Một CRM update email lúc 08:00 và người dùng tự đổi email trên profile lúc 08:03. Nếu chính sách xác định profile service là nguồn hiện hành của email do người dùng kiểm soát, update CRM đến muộn không nên ghi đè profile.

Cần xác định timestamp biểu thị **thời điểm thay đổi nghiệp vụ** hay chỉ **thời điểm ingest**. Với dữ liệu có ảnh hưởng cá nhân, trường hợp không rõ phải được chuyển review hoặc xác minh chứ không “chọn ngẫu nhiên”.

## 16. Consistency của nhãn phân loại dữ liệu

Hệ thống có thể đồng bộ đúng giá trị nhưng làm mất **metadata bảo vệ**. Ví dụ một file nguồn được gắn SECRET, nhưng khi tạo bản export mới nó không có nhãn và được công bố như INTERNAL.

Những thành phần cần đồng bộ:

- Data category và classification level đã được xác minh.
- Policy version, owner và lý do phân loại.
- Mục đích và những hạn chế sử dụng.
- Quyền truy cập theo actor, record, field và recipient.
- Quan hệ source–derived asset và độ tin cậy của biến đổi.
- Các ngoại lệ/hold, retention và deletion conditions.

### 16.1. Kế thừa và đánh giá lại nhãn

| Biến đổi | Quy tắc cần cân nhắc |
|---|---|
| Exact copy | Giữ nhãn và hạn chế tương ứng hoặc kiểm soát tương đương |
| Projection bỏ field | Đánh giá nội dung còn lại trước khi đổi mức |
| Aggregation | Xét nhóm nhỏ, khả năng suy luận và nguồn join |
| Masking | Không tự xem output là vô danh nếu còn liên kết |
| OCR/transcript | Nội dung trích xuất vẫn có thể nhạy cảm như nguồn |
| Chunk/embedding | Giữ lineage và ACL, không tự hạ xuống PUBLIC |
| Join | Có thể tăng độ nhạy cảm; cần review classification của đầu ra |
| Export sang vendor | Kiểm tra scope và áp nhãn phù hợp ở nơi nhận |

Không phải “mọi đầu ra luôn phải giữ nhãn cao nhất của mọi nguồn”: nếu đã giảm dữ liệu và kiểm chứng rủi ro, có thể có quyết định phân loại lại được phê duyệt. Nhưng **consumer không tự hạ mức vì thiếu metadata**.

### 16.2. Nhãn sai có thể gây inconsistency nghiệp vụ và bảo mật

Nếu cùng một field có label INTERNAL ở catalog, CONFIDENTIAL ở API và PUBLIC ở BI, cần biết:

1. Các nhãn có dùng cùng taxonomy/version không?
2. Có đang so nguồn và **đầu ra đã giảm dữ liệu** khác nhau không?
3. Có đánh giá lại bằng chứng và thẩm quyền khi hạ nhãn không?
4. Có lag, cache stale hoặc mapping sai không?
5. Hệ thống đang thực thi quyền theo nhãn nào?

Trong lúc chưa giải quyết, cần giữ mức bảo vệ phù hợp và ngăn chia sẻ ngoài scope, thay vì tự chọn nhãn thấp nhất cho dễ sử dụng.

## 17. Consistency của quyền truy cập và purpose

Một nhân viên hỗ trợ được phân công ticket hôm qua nhưng hôm nay assignment chuyển sang nhóm khác. Nếu search index cập nhật chậm, một lần truy xuất có thể vẫn thấy quyền cũ. Đây không chỉ là sai khác trạng thái: nó có thể tạo **truy cập ngoài phạm vi**.

### 17.1. Không chỉ dựa vào ACL được snapshot lâu ngày

Đối với dữ liệu nhạy cảm, có thể:

- Kiểm tra quyền hiện hành tại API hoặc service đáng tin trước khi trả nội dung.
- Dùng ACL/version được ký hoặc xác minh, cache có cơ chế thu hồi.
- Lọc theo tenant/assignment và purpose tại query/retrieval.
- Đặt TTL phù hợp cho policy cache nhưng không coi TTL là cơ chế thu hồi duy nhất khi yêu cầu mạnh hơn.
- Đảm bảo export/download và RAG cũng áp dụng quyền, không chỉ UI.

**Không đưa chunk ngoài quyền vào prompt rồi hy vọng mô hình tự từ chối trả lời.** Authorization phải xảy ra trước khi nội dung được chuyển tới model hoặc user.

### 17.2. Purpose consistency

Khi dữ liệu chỉ được dùng để gửi xác nhận, một ETL downstream không thể tự coi là được dùng cho marketing chỉ vì cùng bảng có email. Purpose phải được kiểm tra **tại mỗi ranh giới mới**. Việc mở mục đích mới cần governance và điều kiện phù hợp, không được suy ra từ role hay database permission.

## 18. Consistency của retention và deletion

Một vấn đề đặc biệt quan trọng là **giữ dữ liệu đúng phạm vi và xóa nhất quán qua bản sao**.

### 18.1. Xóa trong hệ phân tán không phải một thao tác duy nhất

Giả sử một record đã được quyết định xóa đúng điều kiện. Những nơi cần xem có thể gồm:

| Vị trí | Sai lệch thường gặp | Cách xử lý |
|---|---|---|
| Primary DB | Record đã xóa | Ghi decision ref, audit metadata |
| Replica | Replica lag hoặc snapshot cũ | Theo dõi propagation/restore |
| Cache | Key còn TTL dài | Invalidate hoặc purge theo policy |
| Search index | Vẫn tìm thấy document | Delete/reindex và kiểm tra query |
| Event broker/DLQ | Message cũ tái nhập | Tombstone/version-aware consumer |
| Analytics/warehouse | Copy chi tiết vẫn tồn tại | Đối chiếu lineage và retention riêng |
| File export | Link đã hết nhưng file còn | Quản lý recipient/copy và deletion |
| Log/trace | Payload thô từ trước còn lưu | Chính sách riêng, ngừng phát sinh thêm |
| Vendor/subprocessor | Chưa xác nhận xóa | Theo dõi yêu cầu, bằng chứng và ngoại lệ |
| Backup/restore | Snapshot khôi phục dữ liệu đã xóa | Áp lại deletion decisions trước phục vụ |
| Test/staging | Copy production ngoài vòng đời | Synthetic replacement và purge |

**Không công bố “đã xóa khỏi mọi hệ thống” chỉ vì không thấy record ở database chính**. Cần báo cáo những bản sao đã xử lý, bản chưa thể xóa ngay và điều kiện/chu kỳ xử lý còn lại.

### 18.2. Tombstone và deletion ledger

Một số hệ thống giữ **tombstone/deletion marker** để biết rằng entity đã bị xóa theo một version. Khi sự kiện UPDATE cũ tới sau DELETE, consumer không được tạo lại entity.

Tombstone cũng là thông tin cần bảo vệ: có thể liên kết tới người dùng, nên phải giới hạn trường, quyền và retention. Nếu dùng để ngăn tái xuất hiện sau backup restore, cần mô tả rõ thời hạn và phạm vi cần giữ.

~~~mermaid
flowchart TD
    A["Quyết định xóa đã được duyệt"] --> B["Ghi deletion decision/version"]
    B --> C["Xóa primary theo phạm vi"]
    C --> D["Propagate đến cache, replica, index, downstream"]
    D --> E["Đối soát và bằng chứng"]
    B --> F["Tombstone bảo vệ khỏi event cũ"]
    F --> G{"Consumer nhận update stale?"}
    G -- "Có" --> H["Không hồi sinh record"]
    G -- "Không" --> I["Xử lý theo policy/version"]
    B --> J["Backup restore guard"]
    J --> K["Áp lại deletion trước mở phục vụ"]
    K --> E
~~~

### 18.3. Retention có thể khác giữa các loại bản sao

Log ứng dụng, security audit và bản export tạm có thể có mục đích và retention khác nhau. “Consistency” không có nghĩa mọi bản sao giữ **chính xác cùng số ngày**. Nó có nghĩa mỗi asset tuân **retention policy có thẩm quyền phù hợp với mục đích**, và các mối quan hệ với nguồn được duy trì đúng.

Không suy ra một thời hạn luật định từ classification level. Với legal hold, điều kiện giữ, phạm vi, owner và mốc rà soát phải được ghi nhận; không dùng một cờ vô hạn để hợp thức hóa mọi dữ liệu tồn.

## 19. Backup/restore và tính nhất quán sau phục hồi

Khôi phục backup cũ có thể đưa hệ thống về trạng thái trước những cập nhật:

- Email trước khi người dùng sửa.
- Assignment cũ của ticket.
- Classification cũ.
- Quyền công khai bị thu hồi.
- Dữ liệu đã được xóa.
- Retention policy hết hiệu lực.

Do đó, một quy trình restore an toàn cần:

1. Xác minh snapshot, thời điểm và phạm vi tài sản.
2. **Cách ly hệ thống phục hồi** chưa được phép phục vụ truy vấn nhạy cảm.
3. So sánh với các quyết định mới hơn có thẩm quyền: quyền, label, deletion, retention.
4. Phát lại hoặc đối soát những quyết định cần thiết theo thiết kế.
5. Kiểm tra schema/policy version tương thích.
6. Xác minh record scope, cache, search và API trước khi mở quyền.
7. Ghi bằng chứng phục hồi mà không tạo raw dump nhạy cảm ngoài phạm vi.

Một restore thành công về mặt kỹ thuật (database khởi động) **chưa đủ để kết luận dữ liệu và quyền nhất quán**.

### 19.1. Chọn ưu tiên trong phục hồi

Phải phân biệt **khôi phục dịch vụ nhanh** với **khôi phục đúng trạng thái dữ liệu**. Trong những hệ thống chứa thông tin nhạy cảm, mở dịch vụ với ACL đã bị thu hồi có thể gây lộ dữ liệu. Cần đưa bước kiểm chứng policy và deletion vào tiêu chí “ready to serve”, theo mức rủi ro đã đánh giá.

## 20. Data consistency trong analytics và báo cáo

Hai dashboard báo số lịch hẹn hoàn tất khác nhau chưa chắc có lỗi nếu một bên tính theo `completed_at`, bên kia theo `appointment_time`, hoặc cutoff khác nhau.

Trước khi so khớp số liệu cần định nghĩa:

- Metric name và công thức, trạng thái được tính.
- Timezone và khoảng `[start, end)`.
- Cutoff/watermark của dữ liệu.
- Scope tenant, region, product và filters.
- Dữ liệu loại trừ: test, cancel, duplicate, refund.
- Version của pipeline và source snapshot.
- Độ trễ chấp nhận và trạng thái completeness.

### 20.1. Ví dụ định nghĩa metric nhất quán

Một định nghĩa có thể là:

> `completed_appointments_monthly` là số appointment có trạng thái `COMPLETED` theo `completed_at` trong kỳ báo cáo, cho tenant được phê duyệt, loại trừ dữ liệu test theo rule version đã công bố. Mọi báo cáo chỉ có thể so sánh trực tiếp khi dùng cùng timezone, cutoff, rule version và phạm vi.

Đây chỉ là một **định nghĩa minh họa**. Trong nghiệp vụ khác, trạng thái `COMPLETED` có thể thay đổi sau hoàn tiền và cần chính sách “as of” rõ.

### 20.2. SQL đếm theo tiêu chí đã định nghĩa

~~~sql
SELECT
    date_trunc('month', completed_at) AS report_month,
    COUNT(*) AS completed_count
FROM appointments
WHERE tenant_id = :verified_tenant_id
  AND status = 'COMPLETED'
  AND completed_at >= :approved_start
  AND completed_at < :approved_end
GROUP BY date_trunc('month', completed_at)
ORDER BY report_month;
~~~

Truy vấn này giả định bảng chứa `completed_at` và các điều kiện được xác minh; với một định nghĩa tháng theo timezone nghiệp vụ, cần điều chỉnh grouping tương ứng. Kết quả chỉ là số lượng; không truyền email/ghi chú sang BI nếu báo cáo không cần.

Nhóm thống kê rất nhỏ vẫn có thể gây suy luận danh tính trong bối cảnh có dữ liệu phụ trợ. Không mặc định aggregate là dữ liệu public.

## 21. Data consistency trong RAG, search và hệ thống AI

Một kho tài liệu có thể trải qua nhiều bước:

~~~mermaid
flowchart LR
    A["Nguồn có version/label/ACL"] --> B["OCR hoặc parser"]
    B --> C["Chunks có source reference"]
    C --> D["Vector/search index"]
    D --> E["Retrieval theo identity và purpose"]
    E --> F["Model context tối thiểu"]
    F --> G["Output và cache"]
    A -. "Sửa, đổi quyền, xóa" .-> H["Change & deletion propagation"]
    H --> D
    H --> G
~~~

### 21.1. Các tình huống inconsistency

- Tài liệu đã cập nhật nhưng index vẫn trả đoạn cũ, tạo câu trả lời không còn đúng.
- ACL của tài liệu bị thu hồi nhưng chunk giữ snapshot ACL cũ.
- Tài liệu nguồn được phân loại SECRET, index lưu nhãn INTERNAL.
- Một bản ghi đã xóa nhưng cache câu trả lời hoặc vector vẫn còn.
- Document ID ở index không có source version, không biết khi nào phải reindex.
- OCR trích thiếu trường hoặc nhầm ký tự khiến kết quả tìm kiếm sai.
- Một bản tóm tắt của mô hình diễn giải sai số liệu, nhưng được coi như bản nguồn.

### 21.2. Kiểm soát

1. Gắn `source_id`, `source_version`, `label_version`, `acl_policy_ref`, `indexed_at` cho chunks.
2. Khi nguồn thay đổi, phát event để reindex hoặc invalidate theo phạm vi.
3. Retrieval kiểm tra **quyền hiện hành hoặc cơ chế tương đương đáp ứng yêu cầu thu hồi** trước khi đưa chunk vào prompt.
4. Dùng status `STALE`, `PENDING_REINDEX` hoặc chặn khi không xác định freshness quan trọng.
5. Đồng bộ deletion với vector, search, cache và bản sao được quản lý.
6. Giảm dữ liệu trong context; không đưa mọi chunk của một user vào model chỉ vì có thể liên quan.
7. Phân biệt **dữ liệu nguồn** với **output mô hình suy đoán**, cần nguồn dẫn và kiểm tra đối với quyết định quan trọng.

**Không được xem embedding là tự động vô danh hoặc mất nhãn.** Data consistency của nhãn và ACL là một phần trực tiếp của security.

## 22. Logging và quan sát consistency mà không lộ dữ liệu

Để đối soát, hệ thống cần telemetry: event lag, mismatch count, retry count, version gap, job duration, outcome. Nhưng logging “trước và sau” với toàn bộ object có thể tạo thêm bản sao dữ liệu nhạy cảm.

Một event audit an toàn hơn:

~~~json
{
  "event_name": "data_consistency_mismatch_detected",
  "asset_ref": "booking/appointments",
  "source_system": "booking-service",
  "target_system": "booking-search-index",
  "rule_id": "APPOINTMENT_STATUS_VERSION_MATCH",
  "rule_version": 3,
  "mismatch_count": 7,
  "source_cutoff": "2026-11-30T08:00:00Z",
  "severity": "needs_review",
  "investigation_ref": "quality-case-demo-27"
}
~~~

Các giá trị là giả lập. Những reference, count và timestamps vẫn có thể nhạy cảm khi liên kết tới nhóm nhỏ; cần phân loại/audit/retention theo mục đích.

### 22.1. Những gì không nên ghi

- Full request/response body và customer profile.
- Thông tin trước/sau của email, số giấy tờ, token hoặc mật khẩu.
- SQL parameters chứa giá trị nhạy cảm.
- Raw event bị từ chối trong DLQ error log.
- Full document/chunk content trong thông báo lỗi reindex.
- Hash không có bảo vệ được dùng làm định danh bền vững cho người dùng.

Đặt **structured event allowlist** tại producer, thêm validation ở collector, kiểm thử cả luồng lỗi. Không chỉ masking sau khi dữ liệu đã đến hệ thống log hoặc vendor.

## 23. Quy trình xử lý một inconsistency có tác động

Ví dụ: nhóm support phát hiện hồ sơ đã đổi email, nhưng notification worker gửi xác nhận vào địa chỉ cũ.

### 23.1. Thứ tự xử lý

1. **Xác định tác động:** có gửi tới địa chỉ không còn được ủy quyền không? Có dữ liệu nhạy cảm nào trong thông báo?
2. **Ngăn phát sinh tiếp:** tạm hạn chế luồng gửi sai, chỉnh source lookup hoặc áp cơ chế kiểm tra trước send.
3. **Xác minh nguồn có thẩm quyền:** lịch sử thay đổi, scope và thời điểm hiệu lực.
4. **Tìm bản sao:** notification cache, queue, retry, export, logs và hệ thống vendor.
5. **Phân loại nguyên nhân:** stale cache, event trễ, ghi đè sai, mapper dùng field cũ, race condition hay lỗi input nguồn.
6. **Đánh giá sự cố bảo mật/quyền riêng tư:** phối hợp security/privacy/legal nếu có khả năng gửi lộ dữ liệu; không tự kết luận nghĩa vụ thông báo.
7. **Khắc phục:** sửa cache/queue với version đúng; thu hồi hoặc xử lý những bản sao có thể kiểm soát.
8. **Đối soát:** xác minh consumer đạt trạng thái dự kiến và không tiếp tục dùng dữ liệu cũ.
9. **Phòng ngừa:** regression tests, lag alert, sửa contract/consumer và owner rõ.
10. **Đóng hồ sơ:** nêu bằng chứng và những recipient/bản sao không thể xác minh hoàn toàn.

Không dùng thao tác “update tất cả email giống bản ghi mới” nếu không rõ những hệ thống đang giữ **giá trị hiện hành** hay **lịch sử đúng tại thời điểm cũ**. Lịch sử không nhất thiết phải được viết lại để khớp state hiện tại.

### 23.2. Chỉnh sửa thông tin cá nhân cần đúng scope

Nếu phát hiện dữ liệu người dùng không chính xác, cần kiểm tra nguồn, quyền của người yêu cầu sửa, điều kiện xử lý và hệ quả cho những bản sao, quyết định dựa trên dữ liệu đó. Sửa dữ liệu **không phải** cơ hội mở rộng xử lý hoặc tạo thêm bản export ngoài mục đích.

## 24. Kiểm thử data consistency từ đơn lẻ đến toàn tuyến

| Nhóm | Tình huống | Kết quả mong đợi |
|---|---|---|
| **Schema validity** | Event status không thuộc enum được duyệt | Reject/quarantine an toàn, không đoán mapping |
| **Business invariant** | COMPLETED thiếu completed_at theo rule | Phát hiện, không tự thay giá trị |
| **Referential integrity** | Ticket tham chiếu customer không tồn tại | Phát hiện và chuyển repair |
| **Cross-tenant** | Bản ghi kết hợp dữ liệu tenant A/B | Chặn, audit metadata, không rò raw data |
| **Semantic mapping** | DONE chuyển sang COMPLETED | Mapping đúng version |
| **Timezone** | UTC và local biểu diễn cùng instant | Không báo lệch sai |
| **Null semantics** | Unknown khác not-applicable | Không tự hợp nhất thành chuỗi rỗng |
| **Freshness** | Replica trễ quá bounded lag | Cảnh báo, chọn nguồn đọc phù hợp |
| **Read-your-writes** | Người dùng cập nhật rồi đọc lại | Thấy kết quả theo bảo đảm API |
| **Outbox atomicity** | DB commit thành công, publisher lỗi | Outbox còn event có thể retry |
| **Duplicate events** | Broker gửi event hai lần | Không sinh hai side effects |
| **Out-of-order** | Version 19 đến trước 18 | Không ghi đè version mới bằng cũ |
| **Version gap** | Thiếu version 18 | Reconcile hoặc chờ theo policy |
| **Concurrent writes** | Hai tác vụ sửa cùng record | Phát hiện xung đột, bảo toàn invariant |
| **Unknown producer** | Event thiếu provenance đáng tin | Không áp update vào nguồn/bản sao |
| **Contract drift** | Producer thêm field nhạy cảm | Consumer không tự nhận raw |
| **CDC privacy** | Thêm cột secret vào source | CDC/connector không gửi field ngoài scope |
| **Cache stale** | Contact thay đổi, cache còn bản cũ | Refresh/revoke theo freshness requirement |
| **Recipient scope** | Consumer mới subscribe topic | Không nhận payload ngoài purpose |
| **Classification drift** | Copy thiếu nhãn nguồn | Hạn chế sử dụng và review |
| **Label downgrade** | Consumer tự chuyển SECRET thành INTERNAL | Không hạ nhãn thiếu thẩm quyền |
| **ACL revocation** | Ticket đổi assignee | Người cũ không truy xuất được nội dung |
| **Policy cache** | Quyền mới hẹp hơn nhưng worker giữ policy cũ | Không vượt quyền trong ranh giới đã đặt |
| **Export state** | Vendor nhận bản chưa đúng version | Phát hiện, xử lý theo DSA/purpose |
| **Retention anchor** | created_at khác closed_at | TTL theo mốc được phê duyệt |
| **Deletion old event** | UPDATE cũ đến sau DELETE | Không hồi sinh dữ liệu |
| **Search indexing** | Nguồn sửa nhưng index còn nội dung cũ | Lag metric và reindex/guard |
| **RAG ACL** | User A hỏi tài liệu user B | Chunk bị loại trước prompt |
| **AI stale answer** | Tài liệu nguồn đổi version | Không dùng bản cũ khi yêu cầu freshness quan trọng |
| **Backup restore** | Snapshot chứa dữ liệu/quyền đã xóa | Áp lại quyết định mới trước phục vụ |
| **Reconciliation counts** | Cùng cutoff, scope nhưng số lượng khác | Detect sai khác và phân loại nguyên nhân |
| **Data repair audit** | Job sửa hàng loạt | Có approval, job ID, count, policy version |
| **Test data** | Staging copy production | Không dùng nguyên bản trái scope |
| **Partial failure** | Đã sửa DB, sửa index lỗi | Không đánh dấu COMPLETE; retry và report |
| **Log canary** | Event giả chứa secret trong error | Không phát giá trị vào collector/backend |

### 24.1. Unit tests chưa đủ

Một unit test `isEventNewer()` có thể đúng nhưng consumer vẫn ghi log full payload trước khi gọi hàm. Cần test tích hợp:

- Database transaction và outbox.
- Producer event schema và broker payload.
- Consumer state sau duplicate/out-of-order.
- Search/BI/data lake sau transformation.
- Authorization tại API và RAG retrieval.
- Logging, metrics, retries và DLQ.
- Deletion/retention propagation và backup restore.
- Khả năng phát hiện lỗi ở nơi nhận thực, không chỉ tại mock.

Sử dụng dữ liệu giả lập/canary, không dùng token thật hay bản sao hồ sơ nhạy cảm để thử nghiệm.

## 25. Chỉ số đo lường và data quality SLO

Một chương trình consistency nên theo dõi chất lượng theo **rủi ro và mục đích**, không chỉ số lượng lỗi.

| KPI/SLO | Định nghĩa gợi ý | Lưu ý |
|---|---|---|
| **Consistency rule pass rate** | Tỷ lệ record/asset thỏa invariant trong phạm vi review | Có thể che nhóm lỗi nghiêm trọng nếu gộp quá rộng |
| **Mismatch rate** | Số sai khác trên tổng record so sánh cùng cutoff/scope | So sánh giá trị tương đương đã chuẩn hóa |
| **Propagation lag** | Thời gian từ source commit tới downstream applied | Theo percentile và workload |
| **Unresolved conflict backlog** | Số conflict chưa có owner/quyết định | Phân mức rủi ro |
| **Stale event rejected** | Số lần event cũ không được ghi đè | Không phải lúc nào số cao cũng tốt |
| **Duplicate side-effect rate** | Tác dụng lặp ngoài ý muốn | Cần gần mục tiêu phù hợp nghiệp vụ |
| **Unknown provenance count** | Tài sản hoặc event không có nguồn đáng tin | Cần chặn sử dụng nhạy cảm |
| **Label/version drift** | Số copy sai nhãn hoặc policy version | Bao gồm search và export |
| **ACL propagation delay** | Độ trễ thu hồi quyền ở những nơi phục vụ dữ liệu | Ưu tiên đánh giá theo rủi ro |
| **Deletion verification coverage** | Tỷ lệ bản sao được kiểm chứng xử lý theo scope | Không coi chưa kiểm chứng là PASS |
| **Restore inconsistency incidents** | Dữ liệu/quyền cũ tái xuất hiện sau restore | Cần diễn tập |
| **Data repair completion** | Tỷ lệ job repair có evidence và owner | Báo PARTIAL đúng thực tế |
| **Contracts with versioning** | Tỷ lệ event/API data product có contract/owner | Chỉ số phòng ngừa |
| **Sensitive-data leak in diagnostics** | Số phát hiện payload nhạy cảm trong log/trace/test | Kết hợp scanning và schema controls |

Không có một ngưỡng SLO áp dụng cho mọi use case. Tỷ lệ 99% đúng ở báo cáo tổng hợp có thể không đủ với quyền xem dữ liệu bí mật. Cần **phân tầng theo classification, tác động, recipient và loại thao tác**.

### 25.1. Không tạo thêm dữ liệu nhạy cảm khi đo quality

Một dashboard chất lượng không nên xuất danh sách email hoặc raw ticket chỉ để minh họa lỗi. Ưu tiên counts, rule IDs, event refs được bảo vệ, phân bố thống kê và link tới quy trình review có quyền. Metadata có thể liên kết vẫn cần classification và retention phù hợp.

## 26. Quản trị: ai chịu trách nhiệm nhất quán?

| Vai trò | Trách nhiệm |
|---|---|
| **Data/business owner** | Quy tắc nghiệp vụ, mục đích, source of truth và quyết định sửa ảnh hưởng nghiệp vụ |
| **Data steward/quality owner** | Data contracts, taxonomy, quality dimensions, rule catalog và theo dõi sai lệch |
| **Engineering/service owner** | Schema, constraints, API, outbox/CDC, consumer idempotency, reconciliation và sửa lỗi |
| **Security owner** | Nhãn, quyền, cross-tenant, DLP, truy cập vào quá trình repair và ảnh hưởng khi lệch policy |
| **Privacy/legal/compliance** | Điều kiện xử lý, nghĩa vụ sửa/xóa, ngoại lệ giữ và phản ứng khi sai lệch ảnh hưởng dữ liệu cá nhân |
| **Platform/SRE** | Lag, retry, DLQ, backup/restore, reliability và cảnh báo |
| **Analytics/AI owner** | Metric definition, cutoff, index freshness, ACL của RAG và deletion sync |
| **Vendor/recipient owner** | Contract, phạm vi dữ liệu, thay đổi và bằng chứng xử lý bên nhận |

### 26.1. Khi nào phải review lại quy tắc consistency?

- Thêm field, enum, trạng thái nghiệp vụ hoặc mapping.
- Thay source of truth, vendor, CRM hoặc hệ thống lưu trữ.
- Thêm event consumer, CDC connector hoặc data product.
- Tách monolith thành microservices hoặc thay giao thức.
- Thay classification taxonomy, purpose, permission hoặc retention.
- Thay đổi timezone, cách tính kỳ báo cáo, unit hoặc currency.
- Dùng dữ liệu cho AI/RAG, thêm corpus hoặc model endpoint.
- Có incident dữ liệu sai người nhận, truy cập trái scope, deletion thất bại.
- Thay chính sách backup/restore, replication hoặc disaster recovery.

Mọi thay đổi đáng kể nên có **schema/contract version, tác động downstream, owner, test và kế hoạch migration**. Thay tên field mà không đánh giá consumers có thể tạo inconsistent mappings dù producer hoạt động đúng.

## 27. Những sai lầm phổ biến

1. **Nhầm consistency với accuracy.** Hai bản sao cùng sai vẫn nhất quán.
2. **Áp dụng so sánh chuỗi trực tiếp cho dữ liệu khác timezone, đơn vị hoặc định dạng.**
3. **Không chỉ định source of truth theo thuộc tính và nghiệp vụ.**
4. **Cho rằng ACID transaction bảo đảm đồng bộ mọi microservice.**
5. **Giả định eventual consistency nghĩa là chắc chắn đúng trong vài giây** mà không có cơ chế và SLO.
6. **Dùng last-write-wins cho mọi loại dữ liệu**, kể cả quyền/xóa và dữ liệu cá nhân quan trọng.
7. **Không version events hoặc data contracts.**
8. **Không xử lý event trùng, trễ và sai thứ tự.**
9. **Cho rằng outbox tạo exactly-once end-to-end.**
10. **Đọc full table rồi lọc ở UI**, làm tăng dữ liệu thừa và bản sao.
11. **Đối soát bằng cách export toàn bộ dữ liệu cá nhân** khi chỉ cần counts và metadata.
12. **Dùng hash email không bảo vệ như dữ liệu vô danh.**
13. **Đồng bộ giá trị nhưng làm mất classification hoặc purpose restrictions.**
14. **Thu hồi quyền tại UI nhưng không tại API, search index hoặc RAG.**
15. **Xóa source mà quên tombstone**, để event cũ tạo lại record.
16. **Chỉ kiểm tra primary DB sau xóa**, không xem backup, vendor, test và index.
17. **Không xác định metric cutoff và timezone**, khiến hai báo cáo hợp lệ bị coi là mâu thuẫn.
18. **Coi output AI là source of truth**, không kiểm tra bằng chứng.
19. **Không có trạng thái PARTIAL khi repair thất bại ở downstream.**
20. **Bỏ qua dữ liệu lịch sử có ý nghĩa đúng tại thời điểm cũ** và ghi đè hết thành trạng thái hiện tại.
21. **Không kiểm tra cross-tenant và actor permissions** trong job đối soát.
22. **Log raw trước/sau của record** khiến một bài toán quality tạo sự cố dữ liệu.
23. **Quên policy cache và restore** sau khi scope bảo vệ bị thu hẹp.
24. **Đo tỷ lệ record khớp nhưng không phân loại tác động**, khiến lỗi quyền nghiêm trọng bị che bởi hàng triệu record không quan trọng.
25. **Tự sửa dữ liệu nhạy cảm khi thiếu owner hoặc điều kiện xác minh**, gây thêm sai lệch.
26. **Không xét retention của bản repair/evidence**, biến bản chứng cứ thành một kho dữ liệu thừa.

## 28. Bài tập thực hành: consistency cho hệ thống đặt lịch

**Bối cảnh giả định:** Một nền tảng dùng Spring Boot, PostgreSQL, Redis, message broker, data warehouse, API gửi thông báo, log/trace, object storage, backup và chatbot RAG. Dữ liệu nguồn có:

~~~text
appointments(
    appointment_id,
    tenant_id,
    status,
    source_version,
    appointment_time,
    completed_at,
    contact_ref,
    notes
)
~~~

Bảng contact ở service riêng lưu email hiện hành. Search index chứa ticket hỗ trợ, BI có chỉ số tháng và một vendor hỗ trợ nhận dataset chẩn đoán lỗi. Hệ thống sử dụng các nhãn PUBLIC/INTERNAL/CONFIDENTIAL/SECRET theo taxonomy nội bộ được phê duyệt.

Nhóm vận hành phát hiện các tình huống:

- Người dùng đổi email nhưng worker thông báo sử dụng email cũ.
- Event trạng thái version 18 đến **sau** version 19.
- BI báo 1.002 cuộc hẹn hoàn tất, database báo 1.000 do cutoff khác nhau.
- Người support vừa bị thu hồi quyền vẫn có thể tìm một chunk trong RAG.
- Một file export từ nguồn CONFIDENTIAL thiếu nhãn.
- Một record đã xóa xuất hiện lại khi backup được restore.
- CDC connector gửi thêm `notes` tới một topic không cần trường này.

### Nhiệm vụ 1 — Khái niệm

Giải thích vì sao consistency khác accuracy và validity. Cho ví dụ hai giá trị cùng sai nhưng nhất quán; một cặp timestamps khác chuỗi nhưng cùng instant.

### Nhiệm vụ 2 — Invariants

Viết ít nhất **sáu invariants** gồm business status, tenant isolation, version monotonicity, export field scope, label propagation và deletion consistency. Nêu rõ phạm vi và điều kiện ngoại lệ.

### Nhiệm vụ 3 — Source of truth

Xây bảng source-of-truth theo thuộc tính: status, contact, assignment, classification, purpose, retention và deletion. Định nghĩa owner và nguồn đọc khi bản sao chậm.

### Nhiệm vụ 4 — Data contract

Thiết kế YAML cho event `appointment_status_changed` có event ID, source version, tenant scope, schema version, status, policy refs, consumer purpose và retention. Không đưa email/notes vào event nếu consumer không cần.

### Nhiệm vụ 5 — Outbox và idempotency

Mô tả cách ghi trạng thái và outbox cùng transaction. Viết pseudocode consumer chống duplicate và out-of-order. Giải thích vì sao publisher retry vẫn có thể gửi event hai lần.

### Nhiệm vụ 6 — Reconciliation

Thiết kế job đối soát theo tenant/cutoff, ưu tiên counts và metadata; chỉ dùng record chi tiết khi cần và có quyền. Phân biệt lag tạm thời với mapping sai hoặc data loss.

### Nhiệm vụ 7 — Analytics

Đề xuất metric contract cho `completed_appointments_monthly`: time anchor, timezone, cutoff, status mapping, test data exclusion và version. Giải thích hai dashboard có thể khác nhau dù mỗi bên tính đúng theo định nghĩa của mình.

### Nhiệm vụ 8 — Policy consistency

Nêu cách đảm bảo bản export giữ đúng nhãn và điều kiện xử lý. Thiết kế kiểm tra ACL ở RAG **trước khi** chunk vào prompt; xử lý policy cache cũ và nguồn thiếu classification.

### Nhiệm vụ 9 — Xóa/restore

Vẽ luồng deletion decision → primary → replica/cache/index → vendor → backup. Dùng tombstone/version để chặn update cũ hồi sinh record. Nêu cách kiểm chứng sau restore trước mở phục vụ.

### Nhiệm vụ 10 — Incident

Đặt runbook cho trường hợp email cũ được gửi tới người nhận không còn phù hợp: cách ngăn gửi tiếp, khoanh vùng, xác minh, đánh giá privacy/security, xử lý bản sao và regression test.

### Nhiệm vụ 11 — Kiểm thử

Viết ít nhất **15 test** có cả positive/negative: schema drift, duplicate, order đảo, version gap, stale cache, cross-tenant, event ACL, policy label, retention, deletion, RAG, log canary, vendor, restore và partial repair.

### Nhiệm vụ 12 — Metrics và governance

Đề xuất KPI/SLO theo nhóm rủi ro: mismatch rate, propagation lag, ACL revocation delay, label drift, deletion verification coverage, repair backlog. Phân công data owner, steward, engineering, security, privacy/legal và vendor owner.

### Gợi ý hướng giải

- Không chọn nguồn “đến sau” khi chưa rõ thẩm quyền và ngữ nghĩa thời gian.
- Một event reference và version có thể đủ cho nhiều consumer, hạn chế phát full payload.
- Với BI, kiểm tra cùng cutoff, timezone và metric contract trước khi gọi dữ liệu sai.
- Với quyền và xóa, độ trễ chấp nhận phải được thiết kế theo rủi ro, không đánh đồng với lag dashboard.
- Khi sửa consistency, đừng tạo thêm bản dump chứa dữ liệu cá nhân ngoài mục đích.
- Sự kiện DELETE/tombstone phải được xử lý để dữ liệu không tự hồi sinh sau event cũ hoặc restore.

## 29. Checklist nghiệm thu data consistency

- [ ] Mỗi nhóm dữ liệu có quy tắc ngữ nghĩa, owner và source có thẩm quyền.
- [ ] Các invariants được định nghĩa với phạm vi, ngoại lệ và cách kiểm chứng.
- [ ] Data contracts ghi schema/version, unit, timezone, NULL semantics và classification.
- [ ] API/backend kiểm tra tenant, purpose, field/record scope trước đọc/ghi.
- [ ] Dữ liệu không cần không tự được copy qua event/CDC/export.
- [ ] Các consumer xử lý duplicate, stale và out-of-order theo version được thiết kế.
- [ ] Có cơ chế retry/DLQ và reconciliation cho event mất hoặc lỗi.
- [ ] Các tác vụ nhạy cảm không dựa vào ACL/permission snapshot không đủ freshness.
- [ ] Classification/purpose/recipient restrictions có provenance và được giữ trên bản dẫn xuất.
- [ ] ETL/BI dùng metric contract, cutoff và timezone thống nhất khi so kết quả.
- [ ] Search/RAG kiểm tra ACL và freshness thích hợp trước retrieval.
- [ ] Retention và deletion decisions được đồng bộ tới bản sao thuộc phạm vi.
- [ ] Tombstone/restore guard ngăn dữ liệu đã xóa bị phục hồi vào luồng hoạt động.
- [ ] Quy trình repair có owner, approval, dry run, checkpoint, retry và evidence.
- [ ] Reconciliation không ghi bản raw dữ liệu nhạy cảm vào log, ticket hoặc CI.
- [ ] Kiểm thử end-to-end bao phủ event, cache, database, analytics, log, RAG và vendor.
- [ ] KPI đánh giá độ trễ và tác động, không chỉ tỷ lệ record khớp.
- [ ] Những sai khác chưa giải quyết có người phụ trách và trạng thái rõ.
- [ ] Thay đổi schema, purpose, retention hoặc classification kích hoạt review.
- [ ] Có diễn tập backup restore và kiểm chứng quyền/xóa trước phục vụ lại.

**Ghi nhớ:** *Data consistency* là sự nhất quán có thể kiểm chứng giữa **ý nghĩa, giá trị, trạng thái, quan hệ, phiên bản và chính sách xử lý** trong đúng ngữ cảnh và thời điểm. Nó không đồng nghĩa dữ liệu đã chính xác, không chỉ là transaction ACID và cũng không bắt buộc mọi bản sao luôn giống nhau tức thời. Với dữ liệu nhạy cảm, cần duy trì **source of truth, hợp đồng dữ liệu, giới hạn mục đích, nhãn, quyền, retention và xóa** qua các hệ thống. Versioning, idempotency, reconciliation, telemetry tối thiểu và kiểm thử end-to-end giúp phát hiện và sửa sai lệch mà không tạo thêm dữ liệu thừa hoặc mở rộng phạm vi xử lý ngoài quyền.
