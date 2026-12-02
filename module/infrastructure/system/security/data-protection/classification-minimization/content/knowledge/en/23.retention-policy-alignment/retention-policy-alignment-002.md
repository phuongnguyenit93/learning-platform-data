# Retention theo purpose: Liên kết thời hạn lưu dữ liệu với mục đích xử lý

Một ứng dụng đặt lịch lưu email để gửi xác nhận, giữ trạng thái cuộc hẹn để hỗ trợ khách hàng, ghi log để chẩn đoán lỗi và tạo báo cáo số lịch theo tháng. Nếu nhóm phát triển đặt `retention_days = 365` cho mọi dữ liệu liên quan cuộc hẹn, họ đã gộp **nhiều mục đích có vòng đời khác nhau** vào một quy tắc. Email phục vụ một lần gửi, log phục vụ điều tra sự cố, hồ sơ giao dịch có thể có nghĩa vụ riêng và số liệu tổng hợp có thể cần giữ để so sánh dài hạn. Khi một mục đích kết thúc, không phải mọi dữ liệu đều phải bị xóa lập tức; nhưng cũng không được tiếp tục sử dụng tất cả chỉ vì còn một lý do giữ một phần hồ sơ.

**Retention theo purpose** là thực hành thiết kế **thời gian và điều kiện tiếp tục lưu giữ** theo **mục đích xử lý cụ thể**, loại dữ liệu, mốc vòng đời, nghĩa vụ liên quan và phạm vi bản sao. Thay vì hỏi “bảng này giữ bao nhiêu ngày?”, hãy hỏi **“trường hoặc tập bản ghi này đang được giữ cho mục đích nào; mục đích ấy kết thúc khi nào; khi kết thúc cần xóa, giảm dữ liệu, tách riêng hay hạn chế sử dụng?”**.

Bài thuộc chương **Retention liên kết** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm đến mục đích, phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể:

- Phân biệt **purpose limitation**, **storage limitation**, **retention schedule**, **data minimization**, **archive**, **legal hold** và **deletion**.
- Xây ma trận **purpose → data scope → time anchor → retention condition → action** cho dữ liệu nghiệp vụ, log, audit, export và bản dẫn xuất.
- Xử lý chính xác trường hợp **nhiều purpose cùng áp dụng cho một record hoặc field** mà không đồng nhất “được giữ” với “được dùng cho mọi mục đích”.
- Thiết kế policy có version, owner, điều kiện kết thúc, ngoại lệ, nơi nhận, kiểm chứng và khả năng sửa đổi.
- Xác định cơ chế xóa/giảm dữ liệu trong database, cache, queue, logs, backup, vendor, search và AI/RAG.
- Viết YAML, SQL khảo sát, pseudocode policy evaluator, sơ đồ luồng, test cases và checklist nghiệm thu.
- Tránh những kết luận sai như “SECRET phải giữ lâu nhất”, “xóa khỏi dashboard là xóa hoàn toàn” hoặc “cứ lấy thời hạn dài nhất cho cả bảng”.

> **Giới hạn:** Bài đưa ra phương pháp quản trị và thiết kế kỹ thuật, không phải tư vấn pháp lý. Không có số ngày retention chung cho mọi dữ liệu hoặc mọi khu vực pháp lý. Thời hạn, điều kiện xử lý, nghĩa vụ giữ và trường hợp xóa phải được xác minh theo luật, hợp đồng, mục đích nghiệp vụ và thẩm quyền của tổ chức.

## 1. Retention theo purpose là gì?

**Retention** chỉ việc duy trì dữ liệu trong một khoảng thời gian hoặc cho đến khi một **điều kiện vòng đời** được thỏa mãn. Nó không nhất thiết là một số ngày tính từ lúc record được tạo.

Ví dụ:

- Dữ liệu gửi thông báo có thể cần trong quá trình gửi và retry theo policy.
- Hồ sơ hỗ trợ có thể được giữ trong suốt thời gian ticket đang mở và một khoảng hoặc điều kiện tiếp theo đã được phê duyệt.
- Log chẩn đoán được giữ để điều tra vấn đề vận hành trong một khoảng phù hợp.
- Audit về hành động đặc quyền có thể có mục đích và yêu cầu bảo toàn riêng.
- Dữ liệu tổng hợp theo tháng có thể tiếp tục phục vụ phân tích, nhưng bản chi tiết từng người không nhất thiết phải đi theo.
- Bản export tạm có thể hết mục đích sau khi yêu cầu được hoàn tất, dù dữ liệu nguồn chưa hết hạn.

**Retention theo purpose** yêu cầu kết nối ba yếu tố:

1. **Vì sao giữ?** Purpose hoặc nghĩa vụ còn hiệu lực.
2. **Giữ chính xác cái gì?** Asset, field, record, category, bản copy và bản dẫn xuất cần thiết.
3. **Đến khi nào và làm gì tiếp?** Anchor, điều kiện hết hạn, ngoại lệ và hành động cụ thể.

### 1.1. Khác biệt với các nguyên tắc liên quan

| Khái niệm | Câu hỏi chính | Quan hệ với retention theo purpose |
|---|---|---|
| **Collection minimization** | Có cần thu field này từ đầu không? | Không thu sẽ không phát sinh trách nhiệm giữ/xóa về sau |
| **Processing minimization** | Có được đọc, dùng, truyền hoặc suy luận từ dữ liệu này không? | Một bản được giữ không tự được phép dùng cho mọi mục đích |
| **Purpose limitation** | Dữ liệu được xử lý vì mục đích nào? | Mỗi mục đích cần điều kiện và scope riêng |
| **Storage limitation** | Có đang giữ lâu hơn nhu cầu/điều kiện cho phép không? | Cơ sở để review thời gian giữ |
| **Retention schedule** | Quy tắc thời hạn/điều kiện theo asset và purpose là gì? | Artifact có thể triển khai và kiểm toán |
| **Deletion/disposal** | Khi không còn phải giữ, làm gì với dữ liệu và bản sao? | Hành động cuối vòng đời có kiểm chứng |
| **Archive** | Chuyển dữ liệu sang vùng ít truy cập? | Vẫn lưu dữ liệu; không đồng nghĩa đã xóa |
| **Legal/regulatory hold** | Có nghĩa vụ bảo toàn cụ thể ngăn xóa không? | Ngoại lệ có phạm vi, căn cứ và review riêng |

**Mã hóa dữ liệu không làm thời hạn giữ tự hợp lý hơn.** Nó là kiểm soát bảo mật cho phần dữ liệu vẫn được phép hoặc bắt buộc phải giữ.

## 2. Vì sao “một TTL cho cả bảng” thường không đủ?

Bảng `appointments` có thể chứa các trường với những mục đích và vòng đời khác nhau:

| Nhóm trường | Purpose điển hình | Kết thúc nhu cầu có thể dựa vào | Vấn đề nếu dùng một TTL |
|---|---|---|---|
| `contact_email` | Gửi xác nhận/nhắc lịch | Trạng thái thông báo và điều kiện retry | Giữ lâu chỉ vì record giao dịch còn tồn |
| `appointment_time`, `status` | Quản lý lịch | Vòng đời cuộc hẹn, nghĩa vụ dịch vụ | Xóa sớm có thể làm mất hồ sơ còn cần |
| `free_text_notes` | Xử lý yêu cầu đặc thù | Khi nhu cầu hỗ trợ liên quan kết thúc | Dữ liệu nhạy cảm tồn cùng bảng dù không cần |
| `transaction_ref` | Đối soát giao dịch | Nghĩa vụ hoặc chu kỳ đối soát phù hợp | Không thể quyết định chỉ theo tuổi cuộc hẹn |
| `error_code`, `duration` | Chẩn đoán lỗi | Cửa sổ điều tra/quan sát | Bản log có mục đích và nơi lưu khác bảng nghiệp vụ |
| `monthly_count` | Phân tích xu hướng | Mục đích báo cáo đã duyệt | Có thể giữ aggregate mà bỏ chi tiết |
| `audit_action_ref` | Truy vết thao tác | Chính sách kiểm toán/nghĩa vụ riêng | Audit không nên thừa kế TTL của application log |

Không có nghĩa từng field luôn phải đặt một TTL độc lập trong database. Một hệ thống có thể thiết kế **phân vùng, bảng phụ, view/projection, quy trình giảm trường hoặc chính sách trạng thái**. Điều quan trọng là quyết định retention theo **mục đích và phạm vi thực**, không do sự tiện lợi của cấu trúc lưu trữ.

### 2.1. Classification không phải công thức tính thời hạn

Một dữ liệu SECRET có thể cần tồn rất ngắn; một bản ghi INTERNAL có thể phải được giữ lâu theo nghĩa vụ có hiệu lực. **Classification cho biết mức bảo vệ, không cho biết thời hạn hợp lệ một cách tự động**.

| Thuộc tính | Quyết định điều gì? |
|---|---|
| Classification level | Cách bảo vệ dữ liệu khi còn tồn tại |
| Data category | Nhóm thông tin và rủi ro chuyên biệt |
| Purpose | Lý do xử lý và scope cần thiết |
| Retention condition | Khi nào tiếp tục giữ hoặc hết điều kiện giữ |
| Legal/contractual obligation | Những nghĩa vụ hoặc ngoại lệ cần được xác minh |
| Storage/recipient location | Đâu là bản sao phải áp chính sách và kiểm chứng |
| Deletion capability | Cách và thời điểm xử lý thực tế, kể cả hạn chế của nền tảng |

Việc cần bảo vệ mạnh **không tự biện minh cho lưu lâu**, và lưu ít ngày **không tự biện minh cho thu thập hoặc xử lý quá mức**.

## 3. Cấu trúc của một retention rule có thể thực thi

Một rule có ích không chỉ là `duration_days`. Nó cần đủ metadata để đánh giá quyền, phạm vi và vòng đời.

| Trường của rule | Câu hỏi phải trả lời | Ví dụ minh họa |
|---|---|---|
| `purpose_id` | Giữ để làm gì? | `SEND_APPOINTMENT_REMINDER` |
| `asset_id` / `field_scope` | Dữ liệu nào thuộc phạm vi? | Contact value của lịch hẹn đủ điều kiện |
| `record_scope` | Nhóm bản ghi nào? | Cuộc hẹn chưa gửi xong |
| `classification` / `category` | Bảo vệ dữ liệu ra sao? | PERSONAL_CONTACT, CONFIDENTIAL |
| `retention_anchor` | Mốc bắt đầu hoặc sự kiện tính retention? | `notification_completed_at` |
| `retention_condition` | Khi nào hết nhu cầu giữ? | Retry kết thúc và thời hạn được duyệt trôi qua |
| `timezone/clock` | So sánh thời gian theo cách nào? | UTC instant cho xử lý kỹ thuật |
| `allowed_uses` | Trong thời gian giữ được làm gì? | Gửi thông báo và đối soát kết quả |
| `recipients` | Bản sao nào được phép nhận/giữ? | Notification provider được duyệt |
| `action_on_expiry` | DELETE, REDUCE, AGGREGATE hay REVIEW? | Xóa working copy; giữ metadata trạng thái phù hợp |
| `hold_checks` | Có ngoại lệ giữ cụ thể không? | Reference hold đã xác minh |
| `owner` / `approvals` | Ai quyết định và phê duyệt? | Data owner + reviewer cần thiết |
| `policy_version` | Dùng bản chính sách nào? | `BOOKING_RETENTION_V3` |
| `evidence` | Chứng minh đã thực thi thế nào? | Job ID, số record, verification status |

**Một rule thiếu time anchor hoặc thiếu điều kiện kết thúc không nên mặc định biến thành “giữ mãi”.** Nên đưa vào hàng đợi review, hạn chế quyền/uses trong lúc chờ, có owner và mốc xử lý, không tự xóa khi chưa đủ căn cứ.

### 3.1. Anchor phải gắn với nghiệp vụ

Giả sử hồ sơ hỗ trợ được tạo ngày 01/02 nhưng hoàn tất ngày 28/03. Một policy định nghĩa retention sau khi **ticket đóng** khác đáng kể với policy tính từ **ticket được tạo**. Cần biết:

- Ticket có thể được mở lại không?
- `closed_at` được tính ở lần đóng đầu hay lần đóng có hiệu lực cuối?
- Có trạng thái `resolved` nhưng chưa `closed`?
- Có quy trình khiếu nại/tranh chấp còn hiệu lực?
- Event cập nhật có thể đến muộn không?

Không dùng `created_at` chỉ vì cột đó luôn có sẵn trong bảng.

## 4. Ma trận purpose–retention

Một retention schedule hữu ích có thể lập trước ở dạng bảng để được data owner, engineering, security và privacy/legal cùng xem.

| Purpose | Phạm vi dữ liệu | Anchor / sự kiện kết thúc | Hành động sau kết thúc | Ghi chú |
|---|---|---|---|---|
| Tạo và quản lý lịch | Dữ liệu cuộc hẹn cần để cung cấp dịch vụ | Hoàn thành/hủy và điều kiện liên quan | Giảm hoặc xóa phần hết nhu cầu | Hồ sơ giao dịch có thể có nghĩa vụ riêng |
| Gửi xác nhận | Kênh liên hệ và payload thông báo tối thiểu | Kết quả gửi, retry hoặc workflow kết thúc | Xóa working copy; quản lý status metadata riêng | Không lưu credential hoặc raw request trong log |
| Hỗ trợ ticket | Ticket được giao, nội dung liên quan | Kết thúc hỗ trợ theo policy | Review/giảm/xóa nội dung không cần | Attachment có thể có dữ liệu ngoài dự kiến |
| Đo độ trễ | Route template, duration, error code | Event time hoặc ingest theo rule | Xóa/roll off telemetry | Không cần email hay body |
| Kiểm toán truy cập | Actor ref, asset ref, action, decision | Sự kiện audit và điều kiện kiểm toán riêng | Retention theo nghĩa vụ đã xác nhận | Giữ toàn vẹn, không copy payload |
| Báo cáo tháng | Tháng, nhóm chỉ số, bộ đếm | Kỳ báo cáo và mục đích phân tích | Giữ aggregate trong scope; xử lý chi tiết riêng | Đánh giá suy luận nhóm nhỏ |
| Giao dữ liệu cho vendor | Dataset tối thiểu theo agreement | Kết thúc yêu cầu/chấm dứt theo điều khoản | Return/delete hoặc ngoại lệ có căn cứ | Theo dõi bản sao bên nhận |
| Điều tra an ninh cụ thể | Dữ liệu liên quan vụ việc được phê duyệt | Kết thúc điều tra và điều kiện giữ | Hạn chế/xóa đúng phạm vi | Không biến điều tra thành giữ mọi dữ liệu vô hạn |

Bảng không có số ngày cố định bởi **số ngày phải được xác minh và phê duyệt**. Trong triển khai có thể thêm `period`, `business_calendar`, `timezone` hoặc điều kiện cụ thể theo từng policy.

### 4.1. Cần phân biệt hạn dùng với hạn giữ

Một bản ghi có thể có:

- **Processing eligibility:** mục đích A chỉ cho phép dùng dữ liệu đến khi hoàn tất tác vụ A.
- **Storage retention:** dữ liệu vẫn phải được giữ vì nghĩa vụ B, nhưng không thể tiếp tục dùng cho A.
- **Archive access:** bản giữ được cách ly, chỉ một nhóm được cấp quyền theo điều kiện có hiệu lực.
- **Deletion eligibility:** khi mọi điều kiện giữ hợp lệ kết thúc và không có ngoại lệ, có thể lập kế hoạch xóa/giảm theo scope.

“Còn được giữ” **không đồng nghĩa “còn được mọi service đọc”**.

## 5. Purpose lifecycle: từ phê duyệt đến kết thúc

Một purpose không nên chỉ có cờ boolean `active=true/false`. Những trạng thái có thể hữu ích gồm:

| Trạng thái | Ý nghĩa | Hành vi dữ liệu |
|---|---|---|
| **DRAFT** | Mục đích mới được đề xuất | Chưa cấp quyền xử lý mới |
| **APPROVED** | Đã được duyệt theo điều kiện xác minh | Chỉ mở quyền trong scope |
| **ACTIVE** | Tác vụ đang diễn ra | Xử lý trường và bản ghi tối thiểu |
| **COMPLETING** | Kết thúc, còn job/retry/đối soát | Không mở luồng mới ngoài phạm vi |
| **ENDED** | Mục đích xử lý tương ứng đã kết thúc | Chặn uses mới của purpose này |
| **RETENTION_ONLY** | Dữ liệu cần giữ vì điều kiện khác hoặc nghĩa vụ | Chỉ lưu/đọc trong scope được phép, không tái sử dụng |
| **ELIGIBLE_FOR_DISPOSAL** | Không còn điều kiện giữ được xác minh | Lập kế hoạch xóa/giảm có phê duyệt |
| **PENDING_REVIEW** | Chưa đủ dữ kiện hoặc có xung đột | Hạn chế và chuyển review, không tự mở rộng |
| **COMPLETED** | Đã xử lý và kiểm chứng theo phạm vi | Lưu evidence metadata; nêu ngoại lệ còn lại |

Đây là **state model minh họa**, không phải tiêu chuẩn bắt buộc. Tùy hệ thống có thể gộp trạng thái, nhưng cần tránh để một cờ `is_deleted` che lấp nhiều giai đoạn khác nhau.

### 5.1. Khi một purpose kết thúc

Các bước cần xem:

1. Dừng tác vụ **mới** dùng dữ liệu cho purpose đó.
2. Kiểm tra batch, queue, retry và cache đang hoạt động.
3. Xác định asset/field/record nào chỉ phục vụ purpose đã kết thúc.
4. Kiểm tra purpose độc lập và nghĩa vụ lưu còn hiệu lực.
5. Chuyển phần phải giữ sang trạng thái/vùng quyền phù hợp, không tiếp tục dùng cho purpose cũ.
6. Lập kế hoạch giảm/xóa những phần đủ điều kiện, kể cả bản sao.
7. Đối soát và ghi bằng chứng, không tuyên bố hoàn tất khi chưa xử lý hết.

Một purpose `ENDED` cũng có thể cần được lưu như **metadata kiểm toán** trong thời gian có căn cứ. Không cần giữ lại toàn bộ payload gốc để chứng minh nó từng tồn tại.

## 6. Một bản ghi phục vụ nhiều mục đích: bài toán cốt lõi

Giả sử record `order` được dùng để:

- **A — Hoàn tất đơn hàng:** cần địa chỉ giao hàng trong khi giao.
- **B — Hỗ trợ:** cần mã đơn và một số tình tiết liên quan trong khoảng hỗ trợ.
- **C — Đối soát tài chính:** cần trường giao dịch trong phạm vi nghĩa vụ đã xác nhận.
- **D — Báo cáo xu hướng:** chỉ cần kết quả tổng hợp.
- **E — Chẩn đoán lỗi:** chỉ cần mã lỗi và metadata kỹ thuật.

Khi A kết thúc, **không được tự xóa cả record** nếu B/C còn điều kiện giữ, nhưng cũng **không được coi B/C là giấy phép tiếp tục giữ và sử dụng địa chỉ giao hàng cho D/E**.

### 6.1. Vì sao “lấy thời hạn dài nhất” thường là sai?

Một thuật toán ngây thơ:

~~~text
retention_until(record) = MAX(
    purpose_A_expiry,
    purpose_B_expiry,
    purpose_C_expiry,
    ...
)
~~~

Nó có thể tránh xóa sớm dữ liệu thật sự bắt buộc phải giữ nhưng **giữ quá mức toàn bộ các field** và mở đường cho mục đích hết hiệu lực tiếp tục dùng dữ liệu. Nó cũng bỏ qua việc mỗi purpose có **scope record, field và allowed operations** khác nhau.

Phương án tốt hơn:

1. Xác định tập field và record **thực sự cần cho từng purpose**.
2. Đánh giá riêng điều kiện xử lý/retention và ngoại lệ cho từng purpose.
3. Khi A kết thúc, **thu hồi quyền A**, kể cả khi bản vật lý còn tồn vì B/C.
4. Tách/giảm dữ liệu: xóa field chỉ phục vụ A, hoặc cô lập phần còn phải giữ.
5. Nếu cần giữ bản nguyên cho một nghĩa vụ riêng, **hạn chế quyền đọc, sử dụng và chia sẻ** theo phạm vi nghĩa vụ đó.
6. Khi không còn điều kiện giữ nào hợp lệ cho một đơn vị dữ liệu, xem xét xử lý cuối vòng đời.
7. Theo dõi bản sao/dẫn xuất theo purpose và retention riêng.

**Không phải mọi hệ thống đều có thể xóa từng field ngay lập tức.** Có thể cần migration, phân tách bảng hoặc archival có kiểm soát; giới hạn khả năng triển khai cần được ghi minh bạch và xử lý theo kế hoạch.

### 6.2. Ví dụ ma trận field và purpose

| Field | Purpose A: giao hàng | Purpose B: hỗ trợ | Purpose C: đối soát | Purpose D: báo cáo |
|---|---|---|---|---|
| `order_ref` | Có | Có | Có thể cần | Không nhất thiết xuất |
| `shipping_address` | Có trong giai đoạn giao | Chỉ khi tình huống hỗ trợ cụ thể cần | Thường không; cần xác minh | Không |
| `customer_contact` | Theo kênh cần | Có điều kiện theo case | Không mặc định | Không |
| `transaction_ref` | Có thể cần | Có thể cần | Theo policy | Không cần bản chi tiết |
| `error_code` | Tùy nghiệp vụ | Tùy case | Có thể không cần | Có thể dùng bản tổng hợp |
| `monthly_count` | Không | Không | Không | Có |

Bảng này là **ví dụ phân tích**, không tự kết luận nghĩa vụ của ngành thanh toán hay thương mại. Khi triển khai, business/data owner và vai trò pháp lý phải xác nhận phạm vi thực.

## 7. Retention theo field, record, asset và bản dẫn xuất

### 7.1. Field-level retention

Một cột `notes` nhạy cảm có thể chỉ cần trong thời gian xử lý ticket. Nếu bảng ticket vẫn phải giữ metadata theo mục đích khác, có thể:

- Xóa/giảm nội dung notes ở những record đủ điều kiện.
- Tách nội dung nhạy cảm vào bảng hoặc object có retention riêng.
- Thay nội dung gốc bằng mã trạng thái hoặc bản tổng hợp đã kiểm chứng.
- Đảm bảo log, search index, snapshot và export được xử lý tương ứng.

**Masking ở UI không phải field-level deletion** nếu nội dung gốc vẫn nằm ở database hoặc index.

### 7.2. Record-level retention

Các record có thể khác mốc:

- Ticket đang mở.
- Ticket đã đóng.
- Ticket mở lại.
- Hồ sơ đang tranh chấp/điều tra.
- Hồ sơ đủ điều kiện xóa.

Không nên xóa hàng loạt bằng `created_at < now() - interval 'N days'` nếu policy thực tế dựa trên `closed_at`, trạng thái và nghĩa vụ giữ.

### 7.3. Asset-level retention

Một tập log hoặc bucket export có thể dùng vòng đời theo **event time, object creation hoặc thời điểm hoàn tất export**, nhưng điều đó không bảo đảm mọi object trong bucket có cùng purpose. Cần phân vùng/metadata hoặc phân loại asset để tránh kết hợp các luồng không cùng thời hạn.

### 7.4. Derived-data retention

Một báo cáo tổng hợp, search index, OCR text, embedding hoặc cached answer có **purpose và vòng đời riêng**, nhưng vẫn có quan hệ lineage tới nguồn. Nếu nguồn bị sửa/xóa hoặc quyền thay đổi, cần đánh giá dẫn xuất nào phải cập nhật/xóa và dẫn xuất nào còn có điều kiện độc lập để giữ.

**Giảm dữ liệu có thể làm thay đổi mức bảo vệ**, nhưng không được tự tuyên bố output “ẩn danh” chỉ vì đã hash ID hoặc tổng hợp; còn phải xét nhóm nhỏ, khả năng join và tái nhận diện.

## 8. Xác định time anchor và phép tính retention

Một retention rule có thể dùng số ngày, tháng, năm, đến sự kiện nghiệp vụ hoặc một điều kiện hỗn hợp. Tuy nhiên **độ dài không đủ**, phải định nghĩa mốc và ngữ nghĩa thời gian.

| Asset | Anchor thường cần xem xét | Rủi ro khi dùng sai |
|---|---|---|
| Application log | `event_at` hoặc `ingested_at` theo policy | Event gửi trễ làm dữ liệu bị giữ lâu hơn hoặc xóa bất ngờ |
| Audit event | Thời điểm sự kiện kiểm toán | Trộn với TTL của log debug |
| Ticket support | Lần đóng có hiệu lực, hoặc sự kiện xác định trong policy | Ticket mở lại nhưng vẫn bị xóa theo mốc cũ |
| Temporary export | Hoàn tất chuyển giao hoặc yêu cầu kết thúc | File vẫn tồn sau khi link hết hạn |
| Session/cache | Hết hiệu lực, kết thúc tác vụ hoặc mốc tuyệt đối | Chỉ đặt TTL trượt khiến session tồn quá lâu |
| Backup | Snapshot time và vòng quay backup | Hiểu nhầm backup là có thể xóa mọi record tức thì |
| Data warehouse snapshot | Cutoff/snapshot version | Nhầm dữ liệu lịch sử đúng “as-of” với dữ liệu hiện hành |
| AI index | Source/purpose lifecycle, indexed version | Chunks còn sau khi tài liệu hết quyền |

### 8.1. Thời gian tuyệt đối và thời gian trượt

- **Absolute expiry:** hết hiệu lực vào một thời điểm được tính từ anchor xác định.
- **Sliding expiry:** hoạt động hợp lệ có thể làm mới cửa sổ; chỉ nên dùng nếu purpose cho phép.
- **Event-based expiry:** chờ ticket đóng, case kết thúc hoặc nghĩa vụ cụ thể hết hiệu lực.
- **State-dependent retention:** các trạng thái OPEN, CLOSED, UNDER_REVIEW có quy tắc khác.
- **Combined condition:** cần nhiều điều kiện cùng thỏa trước khi xử lý.

**Không tự reset retention clock mỗi lần record được đọc**, nếu đó chỉ là truy cập tự động không liên quan nhu cầu nghiệp vụ; nếu không, một dashboard cũ có thể khiến dữ liệu không bao giờ hết hạn.

### 8.2. Timezone, lịch tháng và đồng hồ

- Dùng UTC instant nhất quán cho nhiều xử lý kỹ thuật.
- Với thời hạn tính theo ngày/tháng lịch, phải định nghĩa timezone và quy tắc ngày kết thúc.
- Không dùng `created_at` thay `closed_at` nếu policy yêu cầu vòng đời.
- Dùng nguồn thời gian đáng tin, phân biệt `event_at` do client gửi với `ingested_at` do hệ thống ghi.
- Kiểm soát clock skew, late event và thứ tự cập nhật.
- Phiên bản hóa chính sách để biết một quyết định xóa dựa trên rule nào.

Một giá trị `2026-11-30T08:00:00Z` và `2026-11-30T15:00:00+07:00` có thể là cùng một thời điểm; không báo retention inconsistency khi khác chuỗi timezone nhưng cùng instant.

## 9. Nhãn phân loại và purpose liên kết với retention

Classification giúp xác định rủi ro trong giai đoạn dữ liệu còn tồn, còn purpose giúp xác định **vì sao tiếp tục lưu**.

| Nhãn/loại | Kiểm soát liên quan | Không được suy diễn |
|---|---|---|
| PUBLIC đã xác minh | Quyền/retention theo mục đích công bố và quản trị | Được giữ vô hạn chỉ vì public |
| INTERNAL | Giới hạn người dùng và bản sao nội bộ | Có thể dùng cho mọi purpose nội bộ |
| CONFIDENTIAL | Need-to-know, hạn chế export, mã hóa phù hợp | Phải giữ lâu hơn INTERNAL |
| SECRET/credential | Tránh ghi/thừa nhận bản sao, quyền rất hẹp | Log được secret để phục vụ điều tra |
| UNKNOWN/UNSCANNED | Tạm hạn chế, có owner review | Mặc định PUBLIC hoặc tự xóa ngay |
| PERSONAL_CONTACT | Scope liên hệ, người nhận và mục đích rõ | Mọi service đều cần email nếu một service cần |
| FREE_TEXT/ATTACHMENT | Phân loại theo nội dung và giới hạn vòng đời | Regex không phát hiện là an toàn |

Ví dụ một file chứa thông tin CONFIDENTIAL nhưng chỉ dùng cho mục đích chẩn đoán một lỗi có thể cần **retention rất ngắn** trong kho được bảo vệ; trong khi một audit record ít nội dung hơn có thể có nghĩa vụ giữ riêng. Hai asset không cần có cùng expiry.

### 9.1. Label propagation và retention metadata

Khi tạo bản dẫn xuất, ít nhất cần biết:

- `source_asset_id`, `source_version`, `derived_asset_id`.
- Nhãn nguồn và kết quả đánh giá nhãn dẫn xuất.
- `purpose_id` của việc tạo dẫn xuất.
- Retention policy và anchor áp cho đầu ra.
- Quyền/bên nhận được phép và trạng thái phê duyệt.
- Cách xử lý khi nguồn thay đổi, hết hạn hoặc bị xóa.

Không truyền mọi metadata tới từng ứng dụng khi không cần; có thể dùng catalog/registry đáng tin. Nhưng việc thiếu metadata phải dẫn tới **review hoặc hạn chế**, không cấp quyền mặc định rộng.

## 10. Retention gắn với data map và lineage

Một rule chỉ áp ở primary database là chưa đủ nếu dữ liệu đã được sao chép.

~~~mermaid
flowchart LR
    A["Nguồn và purpose đã duyệt"] --> B["Primary database"]
    B --> C["Service API / worker"]
    B --> D["ETL / BI / reporting"]
    C --> E["Cache / queue / DLQ"]
    C --> F["Log / trace / audit"]
    B --> G["Search / OCR / vector index"]
    B -. "Replica / backup" .-> H["Backup và snapshot"]
    C --> I["Export / vendor"]
    B --> J["Non-production copy"]
    D --> K["Bản tổng hợp / dẫn xuất"]
    E --> L["Retention/Deletion coordinator"]
    F --> L
    G --> L
    H --> L
    I --> L
    J --> L
    K --> L
~~~

**Lineage** phải thể hiện mối quan hệ giữa bản gốc và bản dẫn xuất cùng người nhận. Không có nghĩa mọi bản sao luôn thừa kế cùng thời gian giữ; mỗi bản cần được **đánh giá mục đích riêng**, nhưng quan hệ nguồn rất quan trọng khi quyền, nhãn hoặc dữ liệu đã thay đổi.

### 10.1. Các vị trí thường bị bỏ sót

- Queue retry, dead-letter queue và local spool sau lỗi.
- File CSV trong ticket, email hoặc thư mục dùng chung.
- Trình duyệt, download và bản export đã mở rộng chia sẻ.
- Session replay, RUM, crash dumps, trace và SDK bên thứ ba.
- Object versions, thumbnail, metadata và multipart upload chưa dọn.
- BI snapshots và notebook tạm.
- Bản sao production sang staging/dev.
- OCR, transcript, chunks, embeddings, prompt/response caches.
- Vendor và subprocessor ở nhiều hệ thống.
- Backup chưa tới chu kỳ hết hạn và bản khôi phục chưa áp lại deletion.

Không khẳng định “không có bản sao” chỉ vì inventory chưa liệt kê; cần phân biệt **đã kiểm chứng** và **chưa có bằng chứng**.

## 11. Retention riêng cho logs, audit và telemetry

Một dòng application log chứa mã lỗi và duration có purpose khác với event audit ghi quyết định truy cập dữ liệu. Không nên áp một policy retention giống nhau chỉ vì cùng sử dụng Elasticsearch, object storage hoặc nền tảng observability.

| Loại dữ liệu | Purpose | Dữ liệu tối thiểu nên giữ | Vấn đề vòng đời |
|---|---|---|---|
| **Application logs** | Chẩn đoán lỗi | Event code, service, route template, correlation ref | Không ghi request body/credential |
| **Traces** | Phân tích hiệu năng phân tán | Span ID, operation, duration, status | Baggage/headers có thể chứa dữ liệu thừa |
| **Metrics** | Đo xu hướng | Counter/histogram theo nhãn hữu hạn | User ID/email trong metric labels gây rủi ro |
| **Security events** | Phát hiện hành vi bất thường | Actor ref, event, result, context cần thiết | Need-to-know, truy xuất có kiểm soát |
| **Audit records** | Truy vết hành động có trách nhiệm | Actor, asset, action, decision, policy version | Tính toàn vẹn, retention theo nghĩa vụ riêng |
| **Debug capture tạm** | Điều tra một vụ việc | Field được phê duyệt, số lượng giới hạn | Tự tắt, owner, vùng lưu và purge riêng |

**Không ghi secret thô chỉ vì định giữ log trong thời gian ngắn.** Khi token hoặc credential đã lọt vào log, cần đánh giá tác động, thu hồi/rotation khi thích hợp và bản sao, không chỉ xóa một dòng.

### 11.1. Log cũng phải được chia sẻ tối thiểu

Một nhà cung cấp observability chỉ cần dữ liệu chẩn đoán theo schema, không tự được nhận email hoặc payload nghiệp vụ. Retention theo purpose phải áp tại **producer, collector, backend, export và vendor**, không chỉ ở dashboard.

### 11.2. Audit của quá trình xóa

Khi một batch xóa thành công, log audit có thể lưu:

- Job ID và thời điểm.
- Policy ID/version và purpose.
- Asset ID, phạm vi batch dưới dạng reference.
- Số record dự kiến, số đã xử lý, số lỗi/ngoại lệ.
- Người hoặc workload đã phê duyệt/thực hiện.
- Kết quả kiểm chứng các bản sao.

Không giữ toàn bộ record đã xóa trong audit để “làm bằng chứng”, nếu mục đích không yêu cầu và điều kiện không cho phép.

## 12. Retention theo mục đích khi chia sẻ dữ liệu cho vendor

**Data sharing agreement (DSA)** hoặc các điều khoản hợp đồng liên quan phải giúp xác định **bên nhận giữ dữ liệu gì và đến khi nào**. Một thỏa thuận bảo mật (NDA) không tự giải quyết thời hạn, mục đích và xóa bản sao.

Với một luồng chia sẻ nên xác định:

1. Purpose và owner của từng bên.
2. Dataset, field, record và độ chi tiết tối thiểu.
3. Người nhận được phê duyệt, địa điểm, subprocessor.
4. Ngày/điều kiện kết thúc mục đích và retention tương ứng.
5. Bản gốc đã nhận, working copy, báo cáo, log, cache, backup, AI index.
6. Điều kiện return/delete, bản sao được giữ theo nghĩa vụ, hạn chế sử dụng.
7. Cách đối soát và xác nhận hoàn thành; các phần không thể kiểm tra trực tiếp.
8. Thay đổi mục đích, schema, recipient hoặc thời gian giữ phải review ra sao.

### 12.1. Hết hạn link không đồng nghĩa bên nhận đã xóa

Một signed URL có thể hết hạn, nhưng đối tác đã tải file và tạo bản copy. **Quyền tải thêm bị thu hồi** và **dữ liệu đã được bên nhận lưu** là hai trạng thái khác nhau.

Nếu có yêu cầu xóa, cần biết bản nào thuộc scope hợp đồng, ai có trách nhiệm, kết quả thực hiện và bằng chứng phù hợp. Không tự tuyên bố “vendor đã xóa” khi chỉ biết link nguồn không còn truy cập được.

## 13. Backup, snapshot và retention theo purpose

Backup thường có một **mục đích khôi phục hệ thống** độc lập với mục đích nghiệp vụ của từng record. Điều đó không biến backup thành kho dữ liệu được phép truy vấn tự do.

Cần phân biệt:

- **Retention của dữ liệu phục vụ chính:** khi nào record bị xóa/giảm ở primary.
- **Retention của backup:** chu kỳ và điều kiện giữ snapshot cho khôi phục.
- **Access restriction:** ai được xem/restore bản backup.
- **Restore replay:** cách áp lại deletion/permission/policy xảy ra sau thời điểm snapshot.
- **Expiry:** khi snapshot không còn cần hoặc đủ điều kiện giữ, xử lý theo vòng đời.
- **Exception:** yêu cầu bảo toàn có căn cứ, phạm vi và lịch review.

~~~mermaid
flowchart TD
    A["Dữ liệu đã đủ điều kiện xóa"] --> B["Quyết định/version được phê duyệt"]
    B --> C["Purge primary, cache và index"]
    B --> D["Ghi deletion ledger/tombstone tối thiểu"]
    C --> E["Đối soát bản sao có thể xóa trực tiếp"]
    D --> F["Backup cũ được bảo vệ theo vòng đời"]
    F --> G{"Có khôi phục backup?"}
    G -- "Có" --> H["Cách ly và áp lại quyết định xóa/quyền"]
    H --> I["Kiểm chứng trước khi mở phục vụ"]
    G -- "Không" --> J["Snapshot hết hạn theo chính sách"]
    E --> K["Ghi evidence + phần còn mở"]
    I --> K
    J --> K
~~~

**Lưu ý:** không phải mọi backup cho phép xóa từng record lập tức. Một thiết kế có thể dùng vòng quay đã duyệt, hạn chế truy cập và biện pháp khi restore. Nhưng không được nhầm “khó xóa” với “có quyền giữ vô thời hạn”. Cần đánh giá giới hạn kỹ thuật, nghĩa vụ và rủi ro.

### 13.1. Object versioning và delete marker

Một nền tảng object storage có thể tạo `delete marker` nhưng giữ phiên bản cũ trong lịch sử. Nếu policy yêu cầu xử lý các version trước, phải dùng chức năng và lifecycle phù hợp, có kiểm chứng. File biến mất khỏi danh sách mặc định **không phải bằng chứng mọi phiên bản đã bị loại bỏ**.

### 13.2. Cryptographic erasure

Xóa khóa mã hóa có thể làm dữ liệu không thể giải mã trong những điều kiện nhất định. Tuy nhiên cần chứng minh khóa **thật sự không còn bản copy đủ dùng**, quản lý key versions, backups, rotation và sự phụ thuộc giữa nhiều asset. Không dùng nhãn “crypto erasure” thay cho kiểm chứng thực tế.

## 14. Search, OCR, AI/RAG và dữ liệu dẫn xuất

Một tài liệu bị xóa ở nguồn có thể vẫn xuất hiện qua OCR text, vector index, prompt cache hoặc kết quả được lưu. Những asset này có **purpose và retention cần đánh giá riêng**.

| Dạng dữ liệu | Rủi ro | Cách liên kết retention |
|---|---|---|
| OCR text | Sao chép nội dung nhạy cảm từ ảnh/scan | Source ID, classification, retention/ref xóa |
| Transcript | Thông tin nhạy cảm trong lời nói | Purpose trích xuất và thời hạn dữ liệu gốc/dẫn xuất |
| Search index | Nội dung hoặc metadata tìm kiếm tồn sau xóa | Reindex/delete theo nguồn và policy |
| RAG chunks | Tách khỏi file nên dễ mất nhãn/ACL | Giữ source version, label, ACL và expiry |
| Embeddings | Có thể liên kết hoặc suy luận thông tin | Không coi tự động vô danh, có deletion sync |
| Prompt/response cache | Lưu đoạn trích hoặc câu trả lời chứa dữ liệu | Purpose riêng, giới hạn log/retention |
| Tập huấn luyện | Dữ liệu đi vào xử lý dài hạn | Cần đánh giá mục đích, điều kiện, giới hạn kỹ thuật |
| Model output export | Tạo bản dẫn xuất mới cho người nhận | Phân loại output, recipient và vòng đời |

### 14.1. Không đánh đồng xóa file với xóa mọi ảnh hưởng trong mô hình

Nếu dữ liệu đã được sử dụng để huấn luyện mô hình, việc xóa file nguồn **không tự chứng minh ảnh hưởng của nó đã biến mất khỏi tham số mô hình**. Cần phân biệt inference/RAG với training và xem điều kiện xử lý, khả năng kiểm chứng kỹ thuật, dữ liệu đào tạo, bản mô hình và nghĩa vụ áp dụng.

### 14.2. Quyền và retention phải nhất quán trước retrieval

Trong RAG, dữ liệu đã quá hạn hoặc không còn quyền không nên đi vào prompt rồi mới hy vọng mô hình từ chối trả lời. Cần lọc tài liệu theo **identity, tenant, purpose, ACL, classification và trạng thái retention/deletion** trước retrieval và trước khi gửi context sang model.

## 15. Policy YAML liên kết mục đích và vòng đời

Mẫu dưới đây là **định dạng khái niệm phục vụ học tập**, không phải schema mặc định của công cụ lưu trữ hay policy engine cụ thể. Các mã, tên policy và điều kiện phải được xác minh khi áp dụng thực tế.

~~~yaml
policy_set_id: RETENTION_BY_PURPOSE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: data-governance
policy_state: APPROVED_EXAMPLE

defaults:
  unknown_purpose: RESTRICT_AND_REVIEW
  unknown_retention_anchor: RESTRICT_AND_REVIEW
  unknown_classification: RESTRICT_AND_REVIEW
  unknown_recipient: DENY_NEW_SHARING
  no_automatic_indefinite_retention: true
  no_unapproved_early_deletion: true

purposes:
  APPOINTMENT_CONFIRMATION:
    business_owner: booking-data-owner
    source_assets:
      - booking/appointments
    field_scope:
      - appointment_ref
      - selected_contact_channel
      - selected_contact_value
      - appointment_time
    processing_scope:
      allowed: [SEND_CONFIRMATION, CHECK_DELIVERY_RESULT]
      denied: [MARKETING, UNAPPROVED_TRAINING]
    time_anchor: notification_workflow_completed_at
    expiry_condition_ref: BOOKING_NOTIFICATION_EXPIRY_V2
    on_expiry:
      working_contact_copy: DELETE
      delivery_status_metadata: REVIEW_OTHER_PURPOSE
    recipients:
      - approved-notification-provider
    classification_ref: BOOKING_CONTACT_LABEL_V3
    hold_check_required: true

  SUPPORT_CASE:
    business_owner: customer-support-owner
    source_assets:
      - support/tickets
      - support/attachments
    record_scope: assigned_cases_only
    time_anchor: case_closed_at
    reopening_policy_ref: SUPPORT_REOPEN_RULE_V2
    expiry_condition_ref: SUPPORT_CASE_EXPIRY_V2
    on_expiry: REVIEW_AND_DISPOSE_BY_FIELD
    allowed_recipients_ref: SUPPORT_RECIPIENTS_V2
    hold_check_required: true

  APPLICATION_DIAGNOSTICS:
    business_owner: platform-observability-owner
    source_assets:
      - telemetry/application-events
    allowed_fields:
      - event_name
      - error_code
      - route_template
      - duration_ms
      - safe_correlation_ref
    forbidden_fields:
      - raw_request_body
      - auth_token
      - contact_email
      - free_text_notes
    time_anchor: event_at
    expiry_condition_ref: APP_DIAGNOSTIC_RETENTION_V2
    on_expiry: DELETE
    raw_payload_logging: forbidden

  MONTHLY_BOOKING_ANALYTICS:
    business_owner: analytics-owner
    source_assets:
      - booking/monthly-aggregates
    allowed_fields:
      - report_month
      - completed_count
    time_anchor: reporting_period_end
    expiry_condition_ref: REPORTING_RETENTION_V2
    on_expiry: REVIEW_OR_DELETE
    small_group_inference_review_required: true

  SECURITY_AUDIT:
    business_owner: security-audit-owner
    source_assets:
      - audit/privileged-actions
    allowed_fields:
      - actor_ref
      - asset_ref
      - operation
      - decision
      - policy_version
    time_anchor: event_at
    expiry_condition_ref: SECURITY_AUDIT_RETENTION_V2
    on_expiry: OBLIGATION_CHECK_THEN_DISPOSE
    integrity_controls_ref: AUDIT_INTEGRITY_V2

multi_purpose_resolution:
  keep_only_fields_with_current_approved_retention: true
  expired_purpose_loses_processing_rights: true
  evaluate_record_field_and_copy_scope: true
  require_approved_hold_before_suspending_deletion: true
  record_reason_for_restricted_retention: true
  no_implicit_max_duration_for_full_record: true

downstream:
  track_primary_and_derived_assets: true
  cache_queue_log_export_vendor_review: required
  restore_reapplies_deletion_and_access_decisions: true
  record_unverified_recipients_as_open_issues: true

governance:
  policy_version: 1
  require_owner_for_exception: true
  review_when_purpose_changes: true
  review_when_field_changes: true
  review_when_new_recipient: true
  review_when_retention_anchor_changes: true
  metadata_only_execution_evidence: true
~~~

**Lưu ý:** Các tham chiếu `expiry_condition_ref` cố ý không chứa số ngày. Chúng phải trỏ đến quy tắc đã được phê duyệt, có nghĩa rõ về thời gian, sự kiện và nghĩa vụ. Chỉ vì YAML ghi `policy_state: APPROVED_EXAMPLE` không có nghĩa có phê duyệt thật.

### 15.1. Một rule mới có làm thay đổi dữ liệu cũ?

Không tự động. Khi thay policy phải xác định:

- Phạm vi hiệu lực đối với record mới và record lịch sử.
- Điều kiện xử lý/giữ đã tồn tại và quyền liên quan.
- Việc có được áp rule mới cho record cũ theo nghĩa vụ áp dụng không.
- Kế hoạch migration và kiểm thử hậu quả.
- Policy version, người phê duyệt, thời điểm hiệu lực.
- Cách xử lý job đang chạy với policy cache cũ.

Không kéo dài retention cho tất cả record lịch sử chỉ vì ai đó sửa `expiry_condition_ref`; cũng không tự xóa ngay những record đang thuộc ngoại lệ hợp lệ.

## 16. Pseudocode: đánh giá retention ở cấp đơn vị dữ liệu

Một policy evaluator có thể xác định **hành động đề xuất** cho từng field/record/copy. Đây là mô hình tư duy, không phải implementation dùng ngay.

~~~text
evaluateRetention(dataUnit, evaluationInstant):
    asset = catalog.getVerified(dataUnit.assetId)
    if asset is missing or asset.owner is missing:
        return PENDING_REVIEW("UNKNOWN_ASSET_OR_OWNER")

    labels = classificationRegistry.getVerified(dataUnit)
    purposes = purposeRegistry.getApplicablePurposes(dataUnit)
    lineage = dataMap.getKnownCopiesAndDerivatives(dataUnit)

    if labels are missing or purposes are uncertain:
        return PENDING_REVIEW("UNVERIFIED_CLASSIFICATION_OR_PURPOSE")

    if lineage.hasMaterialGaps:
        flagScopeGapForReview(dataUnit)

    activeUseScopes = []
    justifiedRetentionScopes = []

    for purpose in purposes:
        rule = retentionRegistry.getEffectiveRule(
            purpose.id,
            asset.id,
            dataUnit.fieldScope,
            dataUnit.recordScope
        )

        if rule is missing or rule.anchorIsUnverified(dataUnit):
            return PENDING_REVIEW("NO_VERIFIED_RETENTION_RULE_OR_ANCHOR")

        decision = rule.evaluate(evaluationInstant, dataUnit)

        if decision.processingAllowed:
            activeUseScopes.add(decision.allowedOperationsAndRecipients)

        if decision.retentionRequiredOrPermitted:
            justifiedRetentionScopes.add(
                decision.fieldAndRecordScope,
                decision.expiryCondition,
                decision.reason
            )

    holds = legalHoldRegistry.getVerifiedActiveHolds(dataUnit)
    if holds.exist:
        justifiedRetentionScopes.add(
            holds.exactScope,
            holds.restrictedPurpose,
            holds.reviewCondition
        )

    if justifiedRetentionScopes.isEmpty:
        return PROPOSE_DISPOSAL_WITH_APPROVAL(
            dataUnit,
            verifyCurrentStateAndCopies = true
        )

    if activeUseScopes.isEmpty:
        return RETAIN_RESTRICTED_ONLY(
            exactScope = justifiedRetentionScopes
        )

    if someFieldsNoLongerRequired:
        return PROPOSE_FIELD_REDUCTION(
            keptScope = justifiedRetentionScopes,
            allowedUses = activeUseScopes
        )

    return KEEP_WITH_SCOPED_ACCESS_AND_NEXT_REVIEW(
        justifiedRetentionScopes,
        activeUseScopes
    )
~~~

### 16.1. Những bảo đảm cần bổ sung khi triển khai

- **Điều kiện xử lý hiện hành** phải được xác minh ở nguồn có thẩm quyền; việc có `purpose_id` trong payload do client gửi không tạo quyền.
- **Field-level tracking** khó nếu dữ liệu được nhúng trong tài liệu tự do; có thể cần review asset và biến đổi nội dung.
- **TOCTOU:** một hold mới hoặc trạng thái record thay đổi giữa lúc chọn candidate và thực thi.
- **Late events:** event nghiệp vụ đến muộn có thể làm thay đổi anchor hoặc trạng thái.
- **Policy version:** job phải biết đang áp bản nào, và cách xử lý khi rule đổi.
- **Partial failures:** xóa DB thành công nhưng xóa search/vendor lỗi không được báo toàn bộ COMPLETE.
- **Retention-only state:** dữ liệu giữ vì nghĩa vụ không tự mở lại quyền marketing/analytics.
- **Audit:** ghi metadata quyết định, không ghi dữ liệu gốc bị xóa.

**Không chạy xóa trực tiếp trong hàm đánh giá.** Hãy tách bước đánh giá, phê duyệt, dry run, thực thi và verification để tránh dùng một kết quả không chắc chắn làm quyết định phá hủy dữ liệu.

## 17. SQL: khảo sát và lập candidate theo purpose

Ví dụ bảng metadata giả định trong PostgreSQL. Dữ liệu không chứa payload cá nhân; record ID vẫn có thể liên kết với dữ liệu nguồn và cần quyền truy vấn phù hợp.

~~~sql
CREATE TABLE data_retention_state (
    data_unit_id UUID PRIMARY KEY,
    asset_id TEXT NOT NULL,
    purpose_id TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    retention_anchor_at TIMESTAMPTZ,
    policy_ref TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    hold_status TEXT NOT NULL,
    last_review_at TIMESTAMPTZ
);
~~~

### 17.1. Kiểm kê trạng thái và policy

~~~sql
SELECT
    asset_id,
    purpose_id,
    lifecycle_state,
    policy_ref,
    policy_version,
    COUNT(*) AS unit_count
FROM data_retention_state
GROUP BY
    asset_id, purpose_id, lifecycle_state,
    policy_ref, policy_version
ORDER BY asset_id, purpose_id, lifecycle_state;
~~~

Query chỉ thống kê metadata. Nó không cho biết bản ghi đã đến hạn xóa nếu chưa có cách đánh giá `expiry_condition_ref`, nghĩa vụ và trạng thái lifecycle.

### 17.2. Kiểm tra bản ghi thiếu anchor

~~~sql
SELECT
    asset_id,
    purpose_id,
    policy_ref,
    COUNT(*) AS missing_anchor_count
FROM data_retention_state
WHERE retention_anchor_at IS NULL
GROUP BY asset_id, purpose_id, policy_ref;
~~~

Không tự biến `NULL` thành ngày hiện tại hoặc ngày tạo record. Nếu anchor còn chưa được xác định, cần review và bảo vệ tạm thời.

### 17.3. Một truy vấn nguy hiểm

~~~sql
-- KHÔNG CHẠY: ví dụ phản diện.
DELETE FROM appointments
WHERE created_at < now() - interval '365 days';
~~~

Vấn đề:

- Một số record có purpose còn hiệu lực hoặc nghĩa vụ giữ riêng.
- `created_at` có thể không phải retention anchor.
- Một số field cần xóa trước nhưng record vẫn cần giữ.
- Quyền của người đang xử lý hoặc legal hold có thể thay đổi.
- Query xóa bảng chính không xử lý object storage, index, vendor, queue hoặc backup.

### 17.4. Cách tạo candidate an toàn hơn

Tùy hệ thống có thể có một bảng `approved_disposal_candidates` được tạo từ policy evaluator đã xác minh, chứa **ID/version, loại hành động, policy version, trạng thái hold, scope và thời điểm đánh giá**. Trước mỗi batch thực thi cần so sánh lại điều kiện hiện hành.

Không lưu toàn bộ payload người dùng vào candidate manifest. Một record ở manifest cũng không phải lệnh xóa đã được phê duyệt; vẫn cần kiểm tra quyền, ngoại lệ và version ở thời điểm chạy.

## 18. Luồng từ mục đích đến xóa có kiểm chứng

~~~mermaid
flowchart TD
    A["Inventory: asset/field/record/copies"] --> B["Purpose + retention policy registry"]
    B --> C["Time anchor + current lifecycle"]
    C --> D["Evaluate obligations, holds, approved uses"]
    D --> E{"Đủ bằng chứng?"}
    E -- "Không" --> F["PENDING_REVIEW + giới hạn quyền"]
    F --> B
    E -- "Có" --> G{"Còn điều kiện giữ hợp lệ?"}
    G -- "Có" --> H["KEEP đúng scope / REDUCE / RETAIN_RESTRICTED"]
    G -- "Không" --> I["PROPOSE_DISPOSAL"]
    H --> J["Đặt mốc review/expiry tiếp theo"]
    I --> K["Approval + dry run + dependency check"]
    K --> L["Version/hold recheck"]
    L --> M{"An toàn để thực thi?"}
    M -- "Không" --> F
    M -- "Có" --> N["Batch deletion/reduction có checkpoint"]
    N --> O["Propagate tới cache, index, export, vendor"]
    O --> P["Backup lifecycle + restore safeguards"]
    P --> Q["Verify từng đích + evidence"]
    Q --> R{"Tất cả scoped targets xong?"}
    R -- "Không" --> S["PARTIAL + retry/escalate"]
    R -- "Có" --> T["COMPLETE + metadata audit"]
~~~

### 18.1. Các trạng thái thực thi cần phân biệt

| Trạng thái | Ý nghĩa |
|---|---|
| `CANDIDATE` | Chỉ là đề xuất, chưa thể xóa |
| `PENDING_APPROVAL` | Chờ người có thẩm quyền |
| `APPROVED` | Phạm vi đã duyệt; còn cần kiểm tra trước thực thi |
| `RUNNING` | Đang xử lý theo batch |
| `PARTIAL` | Một số đích thành công, còn lỗi/chưa xác minh |
| `BLOCKED_BY_HOLD` | Ngoại lệ giữ đang có hiệu lực |
| `PENDING_VENDOR_CONFIRMATION` | Bên ngoài chưa cung cấp đủ bằng chứng |
| `VERIFIED` | Đã xác minh phạm vi mục tiêu |
| `CLOSED_WITH_DOCUMENTED_LIMITATIONS` | Đã đóng theo quy trình và có ngoại lệ/giới hạn rõ, không giả vờ xóa mọi nơi |

Không bao giờ đổi từ `PARTIAL` sang `COMPLETE` chỉ vì job đã chạy hết thời gian hoặc kho chính trả kết quả OK.

## 19. Legal hold và những nghĩa vụ giữ độc lập

Một yêu cầu bảo toàn chứng cứ hợp lệ có thể làm thay đổi thời điểm xử lý cuối vòng đời. Tuy nhiên, hold **không được trở thành lý do giữ mọi dữ liệu vô thời hạn hoặc mở lại mọi purpose**.

Thông tin cần quản trị:

- Hold ID, owner, phạm vi asset/record/field.
- Lý do và thẩm quyền đã được xác minh.
- Thời điểm bắt đầu và điều kiện kết thúc.
- Những thao tác được phép trong thời gian giữ.
- Người có quyền truy cập, nơi lưu và biện pháp bảo vệ.
- Mốc review và người xác nhận release.
- Tác động đến bản sao và backup.
- Cách khôi phục retention bình thường khi hold kết thúc.

### 19.1. Hold không có nghĩa một bản copy được dùng rộng hơn

Nếu dữ liệu phải giữ để phục vụ tranh chấp, nhóm marketing không vì thế được truy vấn lại toàn bộ email. Có thể chuyển bản phải giữ sang một **vùng retention-only** với quyền hẹp và không tham gia ETL mới.

### 19.2. Không tự xóa dữ liệu khi chưa xác minh nghĩa vụ

Khi thấy một record quá hạn theo business purpose, cần kiểm tra nghĩa vụ/ngoại lệ đang có trước khi thực thi. Ngược lại, khi retention policy mơ hồ, cũng không nên tự tạo `hold_forever=true`. Trạng thái phù hợp là **review có owner, quyền hạn chế và hạn xử lý rõ**.

## 20. Trường hợp policy thay đổi hoặc mục đích mới xuất hiện

Một thay đổi phổ biến: báo cáo trước đây dùng chi tiết khách hàng, nay chỉ cần số liệu theo tháng; hoặc một nhóm đề nghị giữ dữ liệu để huấn luyện AI.

### 20.1. Khi nhu cầu cũ bị thu hẹp

1. Dừng tạo bản sao mới không cần.
2. Đánh giá dữ liệu cũ trong warehouse, cache, report, export.
3. Tạo dataset tối thiểu thay thế nếu cần.
4. Kiểm tra quyền, provenance và retention của dữ liệu nguồn và dẫn xuất.
5. Xử lý những trường/bản sao đã hết nhu cầu theo điều kiện có hiệu lực.
6. Cập nhật policy, tests, data map và recipient.

### 20.2. Khi có purpose mới

Không được kết luận rằng vì dữ liệu còn trong archive nên có thể dùng cho mục đích mới. Cần:

- Xác định purpose cụ thể, điều kiện và thẩm quyền xử lý.
- Chứng minh mức dữ liệu thực sự cần, xét synthetic/aggregate trước.
- Xác định classification, người nhận, vùng xử lý và rủi ro.
- Tạo policy/retention mới được phê duyệt.
- Kiểm tra mục đích và điều kiện của dữ liệu lịch sử, không tự sử dụng lại.
- Thiết kế vòng đời của bản dẫn xuất và quy trình thu hồi/xóa.

### 20.3. Versioning và hiệu lực thời gian

Một policy retention mới có thể là:

- Áp dụng cho record tạo sau thời điểm có hiệu lực.
- Áp dụng cho nhóm record cũ đủ điều kiện sau khi migration được duyệt.
- Thay quy tắc trong một phạm vi cụ thể theo nghĩa vụ đã xác minh.
- Chưa có hiệu lực đối với record còn trong trạng thái review/hold.

Cần lưu **decision evidence và policy version** để giải thích vì sao một record được giữ hoặc xóa tại thời điểm nhất định. Không áp phiên bản mới một cách âm thầm cho dữ liệu lịch sử mà không đánh giá hậu quả.

## 21. Tình huống xuyên suốt: nền tảng đặt lịch đa mục đích

**Bối cảnh giả định:** Nền tảng có Spring Boot API, PostgreSQL, Redis, broker, object storage, log/trace, BI warehouse, search index, vendor gửi thông báo, backup và staging. Các asset gồm:

- `appointments`: mã lịch, tenant, service, thời gian, trạng thái, email liên hệ, ghi chú.
- `notification_jobs`: lịch gửi, kênh liên hệ, kết quả gửi và retry.
- `support_tickets`: mô tả lỗi, attachment và trạng thái case.
- `application_logs` và `security_audit`.
- `monthly_booking_aggregate`.
- `report_exports`, `search_chunks` và `backups`.

Sau một đợt review, nhóm phát hiện: email vẫn được giữ trong hàng đợi gửi nhắc dù cuộc hẹn đã kết thúc; báo cáo BI giữ bản chi tiết có danh tính; ticket cũ chứa PDF nhưng không còn owner; link export đã hết hạn nhưng vendor có bản copy; backup cũ vẫn có dữ liệu trước khi xóa.

### 21.1. Tách purpose

| Asset / field | Purpose | Hướng đánh giá |
|---|---|---|
| Email tại notification worker | Gửi nhắc đã yêu cầu | Khi workflow/retry kết thúc, xóa working copy nếu không có điều kiện giữ khác |
| Delivery status metadata | Chẩn đoán/truy vết gửi | Cần retention và quyền riêng, không nhất thiết giữ email |
| Ticket attachment | Giải quyết vụ việc | Kiểm tra case đã đóng, nội dung, nghĩa vụ, phân loại và quyền |
| Monthly count | Báo cáo xu hướng | Có thể giữ kết quả aggregate được phê duyệt |
| CSV BI chứa email | Báo cáo đếm số lịch | Trường email có khả năng thừa; cần giảm và xử lý copy |
| Application logs | Chẩn đoán lỗi | Không ghi raw payload mới; đánh giá tồn cũ và thời hạn |
| Security audit | Truy vết | Policy riêng, bảo vệ toàn vẹn |
| Vendor export | Purpose trong DSA | Xác định điều kiện xóa/return và bản sao bên nhận |
| Backup snapshot | Khôi phục | Vòng đời riêng và áp lại deletion khi restore |

### 21.2. Những quyết định cần tránh

**Sai lầm 1:** Đặt retention theo tuổi của `appointments` rồi xóa toàn bộ record, không biết ticket hoặc nghĩa vụ khác còn hiệu lực.

**Sai lầm 2:** Vì một trường giao dịch phải giữ, nên giữ **mọi email, notes và attachment** bằng cùng thời hạn và cho analytics tiếp tục đọc.

**Sai lầm 3:** Khi email chỉ cần cho notification, giữ lại email trong `notification_jobs` và DLQ không có TTL/điều kiện.

**Sai lầm 4:** Vì BI đã tổng hợp, cho phép vendor tiếp tục giữ bản CSV có email không được dùng nữa.

**Sai lầm 5:** Tuyên bố xóa hoàn tất khi primary DB sạch nhưng bản search, backup hoặc vendor chưa được kiểm chứng.

### 21.3. Thiết kế lại

1. Gắn `purpose_id`, owner, data category, policy ref cho từng asset và phần dữ liệu quan trọng.
2. Định nghĩa time anchor theo nghiệp vụ (completion, closure, event time, reporting period).
3. Phân biệt **active-use data** với **retention-only data**.
4. Dùng projection hoặc bảng phụ để tránh giữ contact value cùng toàn bộ dữ liệu giao dịch.
5. Tạo dữ liệu BI tổng hợp và xem xét xử lý bản chi tiết không còn mục đích.
6. Giới hạn consumer và recipient, không forward full object sang mọi hệ thống.
7. Dùng lifecycle coordinator có hold check, version và idempotent jobs.
8. Kiểm chứng cache, queue, logs, index, vendor, staging và backup/restore.
9. Lưu evidence metadata cùng trạng thái phần chưa xử lý.
10. Review lại khi thêm purpose, vendor, loại dữ liệu hoặc obligation.

## 22. Retention engine và deletion orchestration: trách nhiệm kỹ thuật

Một **retention engine** có thể đánh giá các rule và chọn candidate; một **deletion coordinator** có thể điều phối xử lý các nơi lưu. Không bắt buộc phải dùng hai sản phẩm riêng, nhưng nên tách **quyết định** và **hành động không thể đảo ngược**.

### 22.1. Thiết kế ranh giới

| Thành phần | Trách nhiệm |
|---|---|
| **Data inventory/catalog** | Asset, field, owner, classification |
| **Purpose registry** | Mục đích và phạm vi xử lý được duyệt |
| **Retention policy registry** | Rule, anchor, điều kiện, version và phê duyệt |
| **Hold/exception registry** | Ngoại lệ giữ có hiệu lực và phạm vi |
| **Lineage registry** | Bản gốc, bản dẫn xuất, nơi nhận |
| **Policy evaluator** | Đề xuất KEEP/RESTRICT/REDUCE/DELETE/REVIEW |
| **Approval workflow** | Người có quyền xác nhận quyết định |
| **Execution coordinator** | Batch, checkpoint, retry, idempotency |
| **Verification service** | Đối soát kết quả từng đích, backup/restore |
| **Audit/metrics** | Metadata quyết định, kết quả và backlog |

Đừng để một lỗi tra cứu retention registry dẫn tới `DELETE_ALL` hoặc `KEEP_FOREVER` một cách vô thức.

### 22.2. Thực thi có kiểm soát

- Dry run đếm candidates và tính tác động.
- Kiểm tra dependency và thông tin từ nguồn hiện hành.
- Bảo đảm quyền hạn tối thiểu của executor.
- Recheck active purpose và hold tại ranh giới batch.
- Xóa/giảm theo transaction ở từng hệ thống khi khả thi.
- Dùng checkpoint và idempotency, tránh lặp gây hậu quả khác.
- Giữ trạng thái `PARTIAL` nếu downstream lỗi.
- Chống event cũ hoặc restore làm dữ liệu xuất hiện lại.
- Cảnh báo tồn đọng thay vì âm thầm bỏ qua.
- Không ghi raw dữ liệu bị xóa vào log, ticket hoặc file chứng cứ.

### 22.3. Khả năng rollback có giới hạn

Xóa vật lý có thể không thể rollback theo nghĩa khôi phục nguyên trạng, và khôi phục từ backup có thể vi phạm chính quyết định xóa. Kế hoạch phải ưu tiên **dry run, kiểm tra điều kiện, version, phê duyệt và rollout từng bước**, đồng thời định nghĩa cách xử lý sự cố mà không tự tái tạo dữ liệu đã được xóa hợp lệ.

## 23. Kiểm thử retention theo purpose

Cần test **logic rule, trạng thái quyền, data copies và end-to-end deletion**, không chỉ test phép tính ngày.

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| **Purpose chưa tồn tại** | Record không có mục đích xác minh | REVIEW/RESTRICT, không tự xóa hoặc mở quyền |
| **Purpose đang active** | Workflow thông báo còn trong điều kiện được duyệt | Giữ đúng working data và scope cần thiết |
| **Purpose kết thúc** | Notification hoàn thành và hết điều kiện retry | Không tiếp tục gửi; đánh giá xóa working contact |
| **Hai purpose cùng record** | Hỗ trợ kết thúc, đối soát còn điều kiện giữ | Xóa/giảm field chỉ dùng hỗ trợ, giữ phần thật cần với quyền hẹp |
| **Retain-only** | Dữ liệu còn nghĩa vụ lưu nhưng không còn mục đích vận hành | Chặn analytics/marketing mới; lưu trong vùng phù hợp |
| **Unknown anchor** | `closed_at` thiếu | Không thay bằng `created_at` hoặc now tùy tiện |
| **Ticket reopen** | Ticket mở lại hợp lệ | Đánh giá lại anchor/version theo policy |
| **Event đến muộn** | Completion event tới sau job candidate | Không xóa với quyết định stale |
| **Timezone** | Hai timestamp cùng instant khác offset | Không tính lệch hạn do so chuỗi |
| **Calendar month** | Retention tính theo tháng lịch | Dùng timezone và quy tắc lịch đã duyệt |
| **Policy version đổi** | Job pending với rule cũ | Không tiếp tục xóa khi điều kiện hiện hành thay đổi ngoài dự kiến |
| **Legal hold mới** | Hold có hiệu lực sau dry run | Recheck và block record nằm trong hold |
| **Hold release** | Ngoại lệ kết thúc | Quay lại đánh giá theo policy, không tự giữ mãi |
| **Unknown classification** | Dataset chưa có nhãn đáng tin | Hạn chế xử lý/chia sẻ và review |
| **Field reduction** | Giữ status nhưng không còn cần email | Bản ghi đã giảm field và bản sao được xử lý |
| **Log purpose** | Application log có field nhạy cảm | Ngừng phát mới; retention/existing copy review |
| **Audit purpose** | Audit retention khác app log | Không bị xóa do TTL log chẩn đoán |
| **Queue/DLQ** | Worker lỗi, message còn trong DLQ | Có lifecycle và không dùng raw payload ngoài scope |
| **Cache** | Key không TTL hoặc TTL trượt bất ngờ | Phát hiện và xử lý theo purpose |
| **BI aggregate** | Báo cáo chỉ cần monthly_count | Không tiếp tục giữ customer list không cần |
| **Small groups** | Aggregate cho nhóm một người | Không tự xem PUBLIC, đánh giá suy luận |
| **Export recipient** | DSA hết hạn, bản vendor còn tồn | Theo dõi xóa/return và chứng cứ, không chỉ revoke link |
| **Object versions** | Xóa object nhưng version cũ còn | Không báo xóa hoàn toàn |
| **Backup restore** | Snapshot cũ chứa record đã xóa | Áp deletion/ACL trước khi cho phục vụ |
| **AI index** | Tài liệu hết hạn nhưng chunks còn | Retrieval không trả dữ liệu hết quyền, xử lý index/cache |
| **Training output** | Source xóa sau khi đã training | Không tuyên bố ảnh hưởng trên model đã bị xóa mà không có chứng cứ |
| **Concurrent update** | Record sửa trong lúc purge batch chạy | Recheck version/state; tránh xóa sai |
| **Partial deletion** | DB xong, search lỗi | PARTIAL, có retry/đối soát |
| **Vendor no-response** | Chưa xác nhận xử lý bản copy | Giữ open issue, không đánh dấu VERIFIED |
| **Non-production** | Staging có bản production cũ | Review và xử lý theo policy |
| **Metric/log canary** | Job deletion lỗi có dữ liệu giả nhạy cảm | Không ghi raw payload vào telemetry |
| **Export ngoài purpose** | Analytics yêu cầu email từ retention-only store | Bị chặn theo purpose/operation/recipient |
| **Access revocation** | Purpose kết thúc, service account còn quyền | Không tiếp tục đọc/ghi ngoài scope |
| **Record chưa có owner** | Không ai xác nhận hành động | PENDING_REVIEW có người chịu trách nhiệm mới |
| **Idempotency** | Deletion job chạy lại | Không tạo lỗi ngoài ý muốn hoặc hồi sinh dữ liệu |
| **Verification evidence** | Auditor xem job results | Có metadata, số lượng, phạm vi và ngoại lệ, không raw payload |

### 23.1. Thử ở điểm tiếp nhận thực

Một unit test `isExpired(record)` có thể đúng trong khi broker giữ message cũ hoặc index vẫn trả dữ liệu. Cần kiểm tra:

- Primary DB và các view/projection.
- Cache, queue, retry và DLQ.
- Application logs, audit logs và collector.
- Warehouse, BI export, object storage versions.
- Vendor/recipient ở mức có thể kiểm chứng.
- Search, OCR, vector index và RAG retrieval.
- Staging/test và CI artifacts.
- Backup lifecycle và restore isolation.
- Permission và purpose sau khi chuyển sang `RETENTION_ONLY`.

Dùng **dữ liệu giả lập và canary**, không dùng token thật hoặc hồ sơ khách hàng thật để thử sai lệch.

## 24. Chỉ số theo dõi retention alignment

| KPI | Ý nghĩa |
|---|---|
| Tỷ lệ asset có purpose, owner và retention policy ref | Bao phủ quản trị |
| Tỷ lệ rule có time anchor và expiry condition xác minh | Chất lượng policy |
| Tỷ lệ field/record có mapping đa purpose | Khả năng tránh giữ quá mức |
| Số asset giữ theo purpose đã kết thúc nhưng chưa xử lý | Backlog storage minimization |
| Số dữ liệu trong trạng thái RETENTION_ONLY vẫn bị truy cập ngoài scope | Hiệu lực purpose limitation |
| Số record thiếu owner/anchor/label | Rủi ro quyết định thiếu chứng cứ |
| Số hold/exception không có mốc review | Nguy cơ lưu vô hạn |
| Tỷ lệ batch deletion có recheck/version và evidence | Chất lượng execution |
| Tỷ lệ bản sao có lineage và retention xác định | Hiểu được downstream |
| Tỷ lệ yêu cầu vendor deletion có xác nhận | Đảm bảo bên nhận |
| Số lỗi purge/partial jobs và thời gian khắc phục | Khả năng hoàn tất vòng đời |
| Số dữ liệu đã xóa xuất hiện lại sau restore | Chất lượng backup safeguards |
| Tỷ lệ SDK/log/analytics không giữ dữ liệu thừa | Minimization thực tế |
| Tỷ lệ release có regression tests cho rule đổi | Ngăn policy drift |
| Số asset AI/RAG thiếu deletion propagation | Rủi ro dẫn xuất |

**Không đo hiệu quả chỉ bằng số TB đã xóa.** Xóa nhầm hồ sơ có nghĩa vụ giữ gây rủi ro nghiêm trọng; ngược lại một thao tác loại field nhạy cảm khỏi pipeline có thể giảm rủi ro đáng kể dù không tiết kiệm nhiều dung lượng.

### 24.1. Chỉ số phải đi cùng trạng thái bằng chứng

Phân biệt:

- `VERIFIED`: có bằng chứng phù hợp.
- `PARTIAL`: xử lý một phần.
- `UNKNOWN`: chưa đủ khả năng xác minh.
- `EXEMPT_WITH_REASON`: ngoại lệ có căn cứ và review.
- `OVERDUE`: quá hạn theo policy mà chưa xử lý.

Không báo compliance 100% bằng cách bỏ các bản sao không biết khỏi mẫu số mà không ghi chú phạm vi.

## 25. Phân vai và quản trị thay đổi

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner** | Xác định purpose, dữ liệu thực sự cần, mốc kết thúc và quyết định nghiệp vụ |
| **Business/process owner** | Xác minh workflow, trạng thái kết thúc, việc mở lại và dependency |
| **Privacy/legal/compliance** | Xác định nghĩa vụ retention/xóa, điều kiện xử lý và ngoại lệ có hiệu lực |
| **Security owner** | Đánh giá classification, quyền, nhãn, rủi ro bản sao và bảo vệ trong lúc giữ |
| **Data steward/catalog owner** | Duy trì field–purpose mapping, lineage, policy metadata và chất lượng thông tin |
| **Engineering/storage owner** | Thiết kế cấu trúc lưu, TTL, purge, idempotency, backup/restore và tests |
| **Platform/SRE** | Vận hành jobs, metrics, retry, DLQ, cảnh báo và diễn tập phục hồi |
| **Vendor/contract owner** | Data sharing terms, người nhận phụ, xác nhận return/delete |
| **Risk owner có thẩm quyền** | Phê duyệt ngoại lệ và rủi ro còn lại trong phạm vi được giao |

### 25.1. Trigger cần đánh giá lại

- Thêm purpose hoặc đổi định nghĩa mục đích.
- Thêm field nhạy cảm, attachment hoặc nguồn dữ liệu.
- Thêm vendor, subprocessor, region hoặc AI model.
- Đổi trạng thái nghiệp vụ làm time anchor thay đổi.
- Đổi retention policy, legal hold hoặc nghĩa vụ.
- Chuyển job từ synchronous API sang event/CDC.
- Tạo warehouse, data lake, vector index hoặc bản export mới.
- Thay cơ chế backup, object versioning hoặc restore.
- Mở quyền đọc từ retention-only store.
- Phát hiện bản sao quá hạn, log thừa hoặc dữ liệu tái xuất sau xóa.

Mỗi thay đổi nên có **impact assessment, owner, policy version, evidence và regression tests** trước khi được phép mở rộng dữ liệu thực tế.

## 26. Sai lầm phổ biến

1. **Áp một TTL cho mọi trường và record** mà không xét mục đích khác nhau.
2. **Lấy thời hạn dài nhất của một purpose để giữ nguyên toàn bộ bảng** và cho mọi purpose tiếp tục dùng.
3. **Cho rằng dữ liệu được phép giữ thì được phép phân tích/marketing.**
4. **Mặc định SECRET phải giữ lâu nhất hoặc PUBLIC có thể giữ mãi.**
5. **Không định nghĩa time anchor**, tự dùng `created_at`.
6. **Reset retention khi job đọc bản ghi**, làm dữ liệu tồn vô thời hạn.
7. **Không xử lý ticket mở lại và event đến muộn.**
8. **Xem chuyển cold storage là đã xóa hoặc minimization.**
9. **Chỉ masking trên dashboard**, dữ liệu gốc và bản sao vẫn tồn.
10. **Tách email khỏi bảng chính nhưng tiếp tục gửi vào log/queue.**
11. **Gộp audit và application log chung retention** vì cùng nền tảng lưu.
12. **Không theo dõi field–purpose mapping**, chỉ theo asset/bảng.
13. **Không rà soát retention của vendor và subprocessor.**
14. **Coi hết hạn signed URL là bằng chứng xóa bản tải xuống.**
15. **Cho rằng object delete marker đã loại mọi version.**
16. **Bỏ qua backup restore**, tái phục vụ dữ liệu/quyền đã xóa.
17. **Xóa source mà bỏ quên OCR, chunks, embeddings hoặc output cache.**
18. **Khẳng định model đã unlearn chỉ vì source file được xóa.**
19. **Tự lấy lý do “phòng tranh chấp” để tạo hold không thời hạn.**
20. **Xóa khi chưa xác minh nghĩa vụ hoặc owner**, có thể làm mất chứng cứ.
21. **Thiếu scope khi chuyển trạng thái RETENTION_ONLY**, khiến ETL cũ vẫn đọc.
22. **Không recheck hold/policy trước batch**, dựa vào dry run cũ.
23. **Job xóa lỗi downstream vẫn báo COMPLETE.**
24. **Không tách quyền của actor và quyền của service account.**
25. **Ghi toàn bộ payload đã xóa vào audit để chứng minh việc xóa.**
26. **Mặc định thiếu retention = giữ vô hạn không review.**
27. **Mặc định thiếu retention = xóa ngay**, không xem nghĩa vụ có hiệu lực.
28. **Không xác định rule version và phạm vi áp dụng dữ liệu lịch sử.**
29. **Dùng thống kê tổng hợp nhưng không xét nhóm nhỏ/khả năng suy luận.**
30. **Đo số byte đã xóa thay cho khả năng tuân thủ đúng purpose.**

## 27. Bài tập thực hành: xây retention theo purpose cho hệ thống đặt lịch

**Bối cảnh:** Một nền tảng có Spring Boot API, PostgreSQL, Redis, message broker, log/trace, audit, object storage, BI, vendor gửi thông báo, search/RAG và backup. Nó xử lý:

~~~text
appointments(
  appointment_id,
  tenant_id,
  appointment_time,
  status,
  contact_email,
  notes,
  payment_reference,
  completed_at
)

notification_jobs(
  job_id,
  appointment_ref,
  contact_reference,
  delivery_status,
  retry_state,
  completed_at
)

support_tickets(
  ticket_id,
  appointment_ref,
  assigned_team,
  free_text_description,
  attachment_ref,
  closed_at,
  reopened_at
)
~~~

Những tình huống đang xảy ra:

- Email trong notification worker còn tồn sau khi nhắc lịch kết thúc.
- Ticket cũ chứa PDF và chưa có người xác nhận retention.
- Một số cuộc hẹn có giao dịch đang tranh chấp.
- Báo cáo BI chỉ cần số lịch theo tháng nhưng giữ file CSV chứa email.
- Hệ thống audit đang dùng TTL chung với application log.
- Vendor giữ bản export và không rõ thời điểm phải xóa.
- Search index và RAG chunks còn dữ liệu đã được quyết định xóa.
- Một backup cũ có thể phục hồi những quyền truy cập đã bị thu hồi.

### Nhiệm vụ 1 — Purpose inventory

Định nghĩa các purpose cho đặt lịch, gửi nhắc, hỗ trợ, đối soát, analytics, diagnostics và audit. Ghi owner, kết quả cần đạt và các hoạt động được phép.

### Nhiệm vụ 2 — Retention matrix

Lập ma trận theo **purpose–field–record–anchor–expiry condition–action–recipient–policy ref**. Giải thích vì sao không dùng một TTL cho `appointments`, `notification_jobs` và `support_tickets`.

### Nhiệm vụ 3 — Multi-purpose resolution

Cho một record `appointment` mà gửi nhắc đã kết thúc, hỗ trợ còn mở và nghĩa vụ đối soát chưa hết. Chỉ rõ dữ liệu nào có thể giảm/xóa, dữ liệu nào tiếp tục giữ và quyền của purpose nào phải bị thu hồi. Không chọn `MAX(expiry)` cho toàn bộ payload.

### Nhiệm vụ 4 — Time anchor

Xác định anchor cho ticket, application log, audit, export tạm, BI aggregate, backup và notification queue. Nêu cách xử lý ticket mở lại, event đến muộn, timezone và clock skew.

### Nhiệm vụ 5 — Policy YAML

Soạn YAML gồm `policy_id`, `purpose_id`, `field_scope`, `record_scope`, `time_anchor`, `expiry_condition_ref`, `hold_check`, `on_expiry`, `recipients`, `policy_version` và `evidence_required`.

### Nhiệm vụ 6 — SQL khảo sát

Viết truy vấn thống kê số record theo purpose và lifecycle, kiểm tra anchor bị thiếu. Trình bày lý do không chạy DELETE chỉ theo `created_at` trước khi đánh giá purpose/holds.

### Nhiệm vụ 7 — Workflow xóa

Vẽ luồng inventory → policy evaluator → phê duyệt → dry run → recheck → batch → downstream → verify. Thiết kế trạng thái PARTIAL, retry, checkpoint và chứng cứ metadata.

### Nhiệm vụ 8 — Vendor và bản sao

Đề xuất data map gồm DB, cache, broker/DLQ, logs, vendor, object versions, staging, BI, search, RAG và backup. Xác định cơ chế yêu cầu return/delete, giới hạn quyền và xác nhận từng đích.

### Nhiệm vụ 9 — AI/RAG và backup

Mô tả cách giữ source lineage, classification, expiry và ACL cho chunks. Thiết kế test không còn truy xuất tài liệu đã hết quyền **trước khi đưa vào prompt**. Trình bày cách tránh hồi sinh dữ liệu sau restore.

### Nhiệm vụ 10 — Ngoại lệ giữ

Giả lập một hold có hiệu lực trên một nhóm record đang tranh chấp. Ghi scope, owner, căn cứ đã xác minh, người phê duyệt, quyền read và review condition. Giải thích tại sao hold không mở lại mục đích analytics.

### Nhiệm vụ 11 — Kiểm thử

Thiết kế ít nhất **15 test** gồm anchor missing, purpose ended, multi-purpose, classification unknown, legal hold mới, policy version đổi, vendor không xác nhận, DLQ, object version, AI index, restore, partial purge và access từ retention-only store.

### Nhiệm vụ 12 — KPI và governance

Đề xuất KPI cho policy coverage, mapping field–purpose, số bản sao quá hạn, retention-only access violations, hold quá hạn review, purge backlog, vendor confirmation và deletion verification. Phân công data owner, privacy/legal, security, engineering, platform và vendor manager.

### Gợi ý hướng giải

- Tách **được phép giữ** khỏi **được phép xử lý cho purpose hiện tại**.
- Không dùng time anchor tùy tiện; phải gắn với business lifecycle.
- Chỉ giữ các trường thực sự cần cho purpose/obligation còn hiệu lực.
- Trường thiếu policy hoặc có nghĩa vụ chưa xác minh cần **review và bảo vệ**, không xóa ngay hoặc giữ vô hạn.
- Xóa cần bao phủ primary, caches, logs, indexes, exports, vendor và backup/restore theo khả năng và nghĩa vụ thực.
- Một DSA hoặc retention YAML chỉ có giá trị khi được biến thành quyền, lifecycle jobs, tests và bằng chứng.

## 28. Checklist nghiệm thu retention theo purpose

- [ ] Mọi nhóm dữ liệu thuộc phạm vi có owner và purpose rõ ràng.
- [ ] Các purpose có trạng thái, quyền sử dụng và điều kiện kết thúc được định nghĩa.
- [ ] Retention policy có version, phạm vi field/record/asset và time anchor đáng tin.
- [ ] Mỗi loại asset có expiry condition được phê duyệt, không tự áp TTL ngẫu nhiên.
- [ ] Có xử lý khi nhiều purpose cùng dùng một record mà không giữ thừa mọi field.
- [ ] Dữ liệu retention-only không được dùng cho mục đích đã kết thúc.
- [ ] Các nghĩa vụ hoặc hold có scope, căn cứ, thẩm quyền và lịch review.
- [ ] Classification được dùng để bảo vệ, không dùng làm công thức thời hạn.
- [ ] Có data map tới logs, queue/DLQ, cache, export, vendor, test, index và backup.
- [ ] Bản dẫn xuất có source ID, purpose, label, retention và quyền phù hợp.
- [ ] Quyền mới/recipient mới không tự được cấp vì dữ liệu vẫn còn trong archive.
- [ ] Policy evaluator tách khỏi execution, không xóa khi thiếu bằng chứng.
- [ ] Có approval, dry run, hold/version recheck và batching có checkpoint.
- [ ] Job lỗi downstream báo PARTIAL với cách retry và đối soát.
- [ ] Log/audit xóa chỉ lưu metadata thích hợp, không nhân bản payload nhạy cảm.
- [ ] Vendor có retention/return/delete workflow và tracking chứng cứ.
- [ ] Backup có vòng đời, phân quyền và cơ chế áp lại deletion khi restore.
- [ ] Những bản sao chưa kiểm chứng được ghi rõ, không tự tính thành hoàn tất.
- [ ] Thay purpose, schema, vendor, time anchor hoặc retention rule kích hoạt review.
- [ ] Có negative/end-to-end tests tại nơi dữ liệu thật sự được nhận.
- [ ] Metrics phản ánh đúng scope, nghĩa vụ và phần còn tồn, không chỉ số byte đã xóa.

**Ghi nhớ:** *Retention theo purpose* liên kết **việc tiếp tục lưu dữ liệu** với **mục đích còn hiệu lực, phạm vi dữ liệu thực sự cần, mốc vòng đời, nghĩa vụ và ngoại lệ được xác minh**. Không nên lấy một TTL cho mọi bảng hay dùng thời hạn dài nhất của một mục đích để giữ và tiếp tục sử dụng toàn bộ payload. Khi mục đích kết thúc, phải **dừng xử lý ngoài scope, giảm hoặc xóa phần không còn cần**, bảo vệ phần buộc phải giữ và kiểm chứng bản sao ở logs, cache, export, vendor, AI index và backup. Quy tắc chỉ có giá trị khi được triển khai, version hóa, giám sát và đối soát trong thực tế.
