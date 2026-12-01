# Content data

## 1. Content data là gì?

**Content data (dữ liệu nội dung)** là thông tin thể hiện **nội dung thực tế** mà người dùng, nhân viên, đối tác hoặc hệ thống tạo ra, cung cấp, trao đổi hay lưu trữ để thực hiện một hoạt động. Ví dụ: nội dung tin nhắn, văn bản tài liệu, mô tả đơn hàng, yêu cầu hỗ trợ, ảnh tải lên, bản ghi âm, tệp đính kèm, nội dung biểu mẫu và phản hồi được tạo từ một quy trình xử lý. Nó trả lời câu hỏi **“Thông tin nói gì hoặc chứa gì?”**, thay vì chỉ mô tả thời điểm, định dạng hoặc đường truyền của thông tin.

Bài **“Content data”** thuộc chương **Nhóm dữ liệu** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. Content data là nhóm đặc biệt cần chú ý vì nội dung có thể chứa **nhiều loại dữ liệu nhạy cảm lẫn trong văn bản hoặc tệp không có schema cố định**.

Sau bài học, người học có thể:

1. Phân biệt content data với metadata, dữ liệu định danh, dữ liệu đo lường hoạt động và bí mật xác thực.
2. Phân loại nội dung theo **ngữ cảnh, tác động và nguồn gốc**, không chỉ dựa vào phần mở rộng tệp hoặc tên trường.
3. Nhận diện dữ liệu nhạy cảm trong nội dung tự do, tệp đính kèm, dữ liệu dẫn xuất, chỉ mục tìm kiếm và đầu ra công cụ AI.
4. Thiết kế data inventory và data map bao phủ nơi lưu bản gốc, bản sao, cache, log, backup, dữ liệu thử nghiệm và bên nhận.
5. Áp dụng tối thiểu hóa, masking/redaction, phân quyền, giới hạn chia sẻ, retention và xóa phù hợp với từng mục đích.
6. Kiểm thử để xác nhận nội dung không bị đưa vào đường xuất, hệ thống quan sát hoặc môi trường ít được bảo vệ ngoài phạm vi đã duyệt.

## 2. Phân biệt content data với những nhóm dữ liệu liên quan

Trong hệ thống thực, các nhóm dữ liệu **không loại trừ nhau**. Một nội dung chat có thể đồng thời là **content data**, **dữ liệu cá nhân**, **thông tin kinh doanh mật** và là nguồn của **metadata dẫn xuất**. Việc đặt tên nhóm giúp kiểm kê và thiết kế kiểm soát, không phải lý do để hạ nhãn bảo vệ.

| Nhóm | Câu hỏi đặc trưng | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Content data** | Thông tin chứa điều gì? | Nội dung email, ghi chú hỗ trợ, tệp hợp đồng, ảnh chụp | Có thể trộn nhiều mức nhạy cảm trong một đối tượng |
| **Metadata** | Ai tạo, khi nào, ở đâu, thuộc tài nguyên nào? | Mã tệp, tác giả, thời điểm gửi, kích thước, loại MIME | Metadata cũng có thể nhận dạng cá nhân hoặc tiết lộ hành vi |
| **Identity/profile data** | Ai là chủ thể hoặc tài khoản? | Tên đăng nhập, email, định danh khách hàng | Có thể xuất hiện nguyên văn bên trong content |
| **Transactional data** | Giao dịch/trạng thái nghiệp vụ nào xảy ra? | Mã đơn, số tiền, tình trạng thanh toán | Nội dung hóa đơn hoặc ghi chú đơn cũng là content |
| **Telemetry/log data** | Hệ thống đã hoạt động thế nào? | Mã lỗi, thời lượng, trạng thái request | Nếu log nguyên payload, log trở thành bản sao content |
| **Secrets/credentials** | Giá trị nào cấp quyền truy cập? | Token, mật khẩu, khóa API | Secret có thể bị dán vào chat, tài liệu hoặc ticket |
| **Derived data** | Kết quả biến đổi hoặc suy luận từ nguồn nào? | Bản tóm tắt, OCR, bản dịch, embedding, phân loại nội dung | Vẫn có thể tiết lộ thông tin nguồn và cần đánh giá riêng |

### 2.1. Nội dung có cấu trúc và phi cấu trúc

**Nội dung có cấu trúc** có thể nằm trong trường `description`, `note` hoặc `message_body` của bảng database. **Nội dung bán cấu trúc** có thể là JSON, XML hoặc HTML chứa cả văn bản và thuộc tính. **Nội dung phi cấu trúc** có thể là PDF, ảnh, ghi âm, video hoặc tài liệu văn phòng.

Không nên kết luận nội dung phi cấu trúc “không nhạy cảm vì không có cột `national_id`”. Người dùng có thể tải ảnh giấy tờ, gửi thông tin sức khỏe qua tin nhắn, đính kèm bảng lương hoặc dán mật khẩu vào phần mô tả lỗi. Những nội dung này cần được quản trị kể cả khi hệ thống không cố ý thu chúng.

### 2.2. Những lớp ẩn trong một tệp nội dung

Một đối tượng có thể có **nhiều lớp thông tin**:

- **Phần hiển thị:** đoạn văn bản, hình ảnh hoặc âm thanh mà người dùng nhìn/nghe.
- **Phần nhúng:** ghi chú, comment, trang/slide ẩn, bảng tính ẩn, attachment hoặc nội dung bên trong file nén.
- **Metadata nhúng:** tác giả, lịch sử sửa, vị trí GPS/EXIF của ảnh, người tạo, tên thiết bị.
- **Nội dung trích xuất:** OCR từ ảnh, transcript từ âm thanh, text extract từ PDF.
- **Nội dung dẫn xuất:** tóm tắt, bản dịch, embedding, tag tự động, kết quả tìm kiếm và đoạn trích.

**Che dữ liệu trên giao diện không đủ** nếu bản gốc, metadata nhúng hoặc bản OCR vẫn lưu thông tin cần che. Tương tự, xóa một tệp hiển thị chưa bảo đảm mọi bản trích xuất và chỉ mục liên quan đã được xử lý.

## 3. Content data xuất hiện trong những nghiệp vụ nào?

| Nghiệp vụ | Content data điển hình | Dữ liệu có thể vô tình đi kèm | Điểm cần xem xét |
| --- | --- | --- | --- |
| **Chăm sóc khách hàng** | Tin nhắn, mô tả khiếu nại, tệp đính kèm | Điện thoại, địa chỉ, ảnh giấy tờ, số đơn, secret | Giới hạn nhân viên xem, không log nội dung đầy đủ |
| **Thương mại điện tử** | Đánh giá, ghi chú giao hàng, hình ảnh sản phẩm | Thông tin liên hệ, vị trí, dữ liệu của người khác | Quy tắc nội dung công khai và nội dung nội bộ riêng |
| **Hợp đồng và nhân sự** | Tài liệu, ghi chú phê duyệt, hồ sơ | Thu nhập, thông tin cá nhân, dữ liệu kinh doanh mật | Phân quyền theo hồ sơ, hạn chế export và chia sẻ |
| **Họp và cộng tác** | Bản ghi âm, transcript, biên bản | Chiến lược, bí mật kinh doanh, thông tin nhân viên | Thông báo phù hợp, retention và quyền truy cập |
| **Ứng dụng hỗ trợ AI** | Prompt, tài liệu truy xuất, phản hồi và tóm tắt | Thông tin định danh, secret dán vào prompt, suy luận nhạy cảm | Kiểm soát dữ liệu gửi tới provider, log và output |
| **Lưu trữ tệp người dùng** | PDF, ảnh, video, bảng tính | Metadata nhúng, biểu mẫu có dữ liệu đặc biệt | Quét, kiểm tra tệp, quyền tải và vòng đời |
| **Hệ thống tìm kiếm** | Đoạn văn bản đã index, snippet, vector embedding | Trích đoạn tài liệu nội bộ hoặc dữ liệu cá nhân | Chỉ mục phải tôn trọng quyền và xóa của nguồn |

**Ví dụ:** một yêu cầu hỗ trợ chỉ có chủ đề “Không đăng nhập được”, nhưng phần nội dung có thể chứa ảnh chụp màn hình ứng dụng, token phiên hoặc thông tin tài khoản khác. Phân loại chỉ dựa vào `ticket_category=login` có thể bỏ sót dữ liệu cần bảo vệ.

## 4. Phân loại content data theo tác động và ngữ cảnh

Content data không có **một mức nhạy cảm cố định**. Nội dung blog được phê duyệt công khai khác với bản nháp hợp đồng, tài liệu kỹ thuật nội bộ, hồ sơ sức khỏe hoặc khóa API bị dán nhầm. Cần đánh giá tính chất thực tế của nội dung và hậu quả nếu **lộ, bị sửa, bị xóa hoặc sử dụng sai mục đích**.

Một thang nhãn nội bộ minh họa:

| Nhãn mẫu | Đặc điểm của nội dung | Ví dụ | Kiểm soát thường gặp |
| --- | --- | --- | --- |
| **PUBLIC – Công khai** | Đã được người có thẩm quyền duyệt công bố | Bài hướng dẫn công khai, ảnh sản phẩm đã duyệt | Quyền xuất bản, tính toàn vẹn, chống sửa trái phép |
| **INTERNAL – Nội bộ** | Không dành để công bố rộng, mức ảnh hưởng hạn chế | Ghi chú họp thông thường, tài liệu quy trình không mật | Truy cập theo tài khoản và vai trò nội bộ |
| **CONFIDENTIAL – Mật** | Có dữ liệu cá nhân, hợp đồng, thông tin thương mại hoặc vận hành quan trọng | Ticket chứa địa chỉ, hợp đồng chưa công bố | Quyền theo công việc, kiểm soát tải/xuất, masking phù hợp |
| **RESTRICTED – Hạn chế nghiêm ngặt** | Lộ hoặc sửa sai có thể gây hậu quả rất nghiêm trọng | Hồ sơ sức khỏe liên kết cá nhân, bí mật xác thực, dữ liệu kinh doanh tối quan trọng | Quyền đặc biệt, giới hạn sao chép, giám sát và phê duyệt tương ứng |

Đây là **mẫu chính sách nội bộ để học**, không phải thang pháp lý bắt buộc. Tổ chức cần đặt tiêu chí riêng và xác định các nhóm dữ liệu có yêu cầu đặc biệt theo pháp luật, hợp đồng và ngữ cảnh áp dụng.

### 4.1. Cấp nhãn cho nội dung trộn

Một tệp có thể chứa các đoạn có nhãn khác nhau. Ví dụ, một báo cáo dự án có phần giới thiệu nội bộ và phụ lục chứa số điện thoại khách hàng hoặc thông tin tài chính mật.

- Khi **không có cơ chế tách quyền đáng tin cậy**, bảo vệ **toàn đối tượng** theo mức nhạy cảm cao nhất cần thiết.
- Nếu có thể tách phần tài liệu, tạo bản **đã loại/redact nội dung nhạy cảm** phục vụ nhóm rộng hơn và giữ bản gốc ở kho có quyền hạn chế.
- Ghi **nhãn của từng bản** và quan hệ nguồn–dẫn xuất; không mặc định bản đã che được phép công khai.
- Khi phát hiện nội dung mới, ghép tệp, thay quyền hoặc thay mục đích, phải **đánh giá lại nhãn**.

**Nhãn theo nơi lưu không thay thế nhãn theo nội dung.** Tệp có dữ liệu nhạy cảm trên ổ đĩa nội bộ vẫn nhạy cảm. Việc mã hóa, ký số hoặc masking có thể giảm rủi ro nhưng không tự thay đổi bản chất thông tin gốc.

### 4.2. Xem đồng thời bí mật, toàn vẹn và sẵn sàng

| Chiều tác động | Ví dụ với content data | Câu hỏi đánh giá |
| --- | --- | --- |
| **Confidentiality – Bí mật** | Rò rỉ nội dung khiếu nại hoặc hồ sơ chưa công khai | Ai có thể bị ảnh hưởng, phạm vi bao nhiêu, có secret không? |
| **Integrity – Toàn vẹn** | Kẻ tấn công sửa nội dung hợp đồng, hướng dẫn vận hành hoặc kết quả kiểm tra | Ai dựa vào nội dung sai để ra quyết định? |
| **Availability – Sẵn sàng** | Tệp chứng từ quan trọng không tải được trong kỳ đối soát | Hoạt động nào bị chậm/ngừng, có bản khôi phục đáng tin không? |
| **Purpose misuse – Sử dụng sai mục đích** | Dùng nội dung chat hỗ trợ để quảng cáo hoặc profiling ngoài phạm vi | Mục đích mới có cần thiết, được phê duyệt và đáp ứng điều kiện xử lý không? |

Mức phân loại và mức ưu tiên rủi ro không đồng nghĩa: nhãn phản ánh hậu quả theo chính sách; **rủi ro của kịch bản** còn phụ thuộc khả năng xảy ra và hiệu quả kiểm soát đang có.

## 5. Data inventory cho content data

Để kiểm soát nội dung, phải biết **nội dung gì đang tồn tại, ai chịu trách nhiệm, ở đâu, vì mục đích gì và được chia sẻ thế nào**. Chỉ ghi “có bucket tài liệu” chưa đủ: cần xác định loại đối tượng, nhãn, nguồn và những điểm có thể sao chép.

### 5.1. Metadata cần lưu

| Nhóm metadata | Thuộc tính | Giá trị quản trị |
| --- | --- | --- |
| **Định danh** | `asset_id`, loại nội dung, kho/tập tài liệu | Truy ra nội dung và quan hệ với nghiệp vụ |
| **Owner/steward** | data owner, data steward, technical owner | Xác định người ra quyết định và người thực thi |
| **Nguồn gốc** | Người/hệ thống tạo, nơi nhập, hệ thống nguồn | Đánh giá nguồn tin và phạm vi sử dụng |
| **Nhãn và loại dữ liệu** | classification, loại dữ liệu cá nhân/secret nếu có | Ánh xạ quyền, bảo vệ và ưu tiên kiểm tra |
| **Mục đích** | purpose_id, hoạt động xử lý, căn cứ/phê duyệt tham chiếu | Không tái sử dụng nội dung ngoài mục đích đã duyệt |
| **Phạm vi** | tenant, hồ sơ/đơn/ticket, vai trò được nhận, bên ngoài | Giới hạn đối tượng và quyền truy cập |
| **Vị trí và bản sao** | object storage, database, log, index, OCR, cache, backup | Bao phủ đường phơi lộ và phạm vi xóa |
| **Vòng đời** | retention rule, trigger hết hạn, deletion workflow | Biết khi nào còn cần và xử lý thế nào |
| **Kiểm chứng** | last_verified_at, evidence refs, vấn đề đang mở | Kiểm tra catalog khớp với hệ thống thật |

Để tránh **catalog trở thành một kho nội dung nhạy cảm thứ hai**, metadata chỉ nên lưu loại nội dung, tham chiếu và bằng chứng đã kiểm soát, không copy văn bản hồ sơ, password hoặc token vào bản ghi inventory.

### 5.2. Ví dụ metadata YAML

~~~yaml
asset_id: support.customer_message
display_name: "Nội dung trao đổi trong yêu cầu hỗ trợ"
data_owner: customer-support-owner
data_steward: support-domain-steward
technical_owner: support-platform-team
content_types:
  - free_text_message
  - attachment
  - image
source_system: customer-support-service
classification:
  default_label: CONFIDENTIAL
  review_when:
    - sensitive_document_detected
    - credential_or_secret_detected
    - new_attachment_type
possible_data_categories:
  - personal_contact_information
  - transaction_details
  - incidental_sensitive_content
approved_purposes:
  - resolve_customer_request
record_scope: assigned_tickets_only
recipients:
  - authorized_support_agent
storage_locations:
  - support-message-db
  - support-private-attachment-store
  - support-controlled-backup
derived_locations:
  - support-search-index
log_policy: "Không ghi nội dung tin nhắn hoặc tệp đính kèm dạng thô"
test_data_policy: synthetic_only_by_default
retention_rule_ref: approved-support-retention
deletion_workflow_ref: approved-support-erasure
review:
  last_verified_at: "2026-11-30"
  evidence_refs:
    - support-api-permission-test
    - attachment-access-and-lifecycle-review
~~~

**YAML trên chỉ minh họa**, không phải chuẩn của phần mềm cụ thể. `CONFIDENTIAL` là nhãn mặc định của chính sách ví dụ, không có nghĩa hệ thống có thể bỏ qua việc **nâng mức hoặc xử lý sự cố** khi phát hiện secret, nội dung sức khỏe hoặc loại dữ liệu có nghĩa vụ đặc biệt. Các tham chiếu chính sách và bằng chứng phải được thay bằng hồ sơ thật.

## 6. Data map: nội dung được sao chép ở những đâu?

Một nội dung có thể được sao chép **trực tiếp** (tải file), **tự động** (log, index, cache, backup) hoặc **qua biến đổi** (OCR, transcript, tóm tắt, embedding). Tất cả nơi có khả năng chứa thông tin cần được xét theo mục đích, quyền và retention.

~~~mermaid
flowchart TD
    USER[Người dùng gửi tin nhắn và tệp] --> API[API tiếp nhận nội dung]
    API --> VALIDATE[Kiểm tra loại tệp, quyền, chính sách và an toàn]
    VALIDATE --> DB[(Kho tin nhắn)]
    VALIDATE --> OBJ[(Kho tệp riêng tư)]
    DB --> SEARCH[(Chỉ mục tìm kiếm có phân quyền)]
    OBJ --> EXTRACT[Xử lý OCR hoặc trích xuất có kiểm soát]
    EXTRACT --> DERIVED[(Nội dung dẫn xuất)]
    DB --> BACKUP[(Backup theo vòng đời)]
    OBJ --> BACKUP
    API --> LOG[(Log sự kiện không chứa payload thô)]
    DB --> SUPPORT[Nhân viên hỗ trợ được phân công]
    OBJ --> SUPPORT
    SYN[Dữ liệu thử nghiệm giả lập] --> TEST[(Môi trường test)]
    DB --> DELETE[Xử lý xóa khi hết mục đích]
    OBJ --> DELETE
    SEARCH --> DELETE
    DERIVED --> DELETE
~~~

Đây là sơ đồ **thiết kế mục tiêu**. Trên hệ thống thật phải xác minh liệu gateway, công cụ theo dõi lỗi, queue, dịch vụ quét tệp, CDN hoặc bên thứ ba có giữ bản sao ngoài sơ đồ không. Mũi tên tới log diễn tả yêu cầu **chỉ ghi metadata vận hành tối thiểu**, không xác nhận rằng chính sách ấy đã được triển khai.

### 6.1. Các điểm lưu cần kiểm tra

| Điểm | Rủi ro của content data | Quyết định nên ghi |
| --- | --- | --- |
| **Database nội dung** | Lỗi phân quyền, lộ truy vấn, dữ liệu cũ không được xóa | Owner, nhãn, quyền theo tenant/bản ghi, retention |
| **Object storage** | Bucket hoặc link tải sai quyền, tệp độc hại | Quyền download, link hết hạn, kiểm tra upload, lịch xóa |
| **Search index** | Snippet hoặc kết quả tìm vượt quyền tài liệu gốc | Đồng bộ ACL, loại khỏi index khi thu hồi quyền/xóa |
| **Cache/CDN** | Nội dung riêng tư bị cache công khai hoặc lưu quá lâu | Chính sách cache cho dữ liệu riêng tư, TTL, invalidation |
| **Queue/DLQ** | Payload nội dung còn trong hàng đợi lỗi | Retention, truy cập debug, loại trường thừa |
| **Log/tracing/APM** | Ghi nguyên message, body, secret hoặc query chứa nội dung | Chặn payload tại nguồn, xử lý bản ghi cũ khi phát hiện |
| **Analytics/AI** | Sao chép nội dung ngoài mục đích, tạo suy luận nhạy cảm | Dữ liệu tối thiểu, thỏa thuận/điều kiện phù hợp, quyền đầu ra |
| **Backup/archive** | Nội dung cũ tồn tại lâu sau khi xóa nguồn | Lịch hết hạn, quyền phục hồi và xử lý sau restore |
| **Staging/test** | Tệp thật bị đưa sang môi trường ít kiểm soát | Synthetic data, ngoại lệ được duyệt, dọn theo lịch |
| **Tệp export/thiết bị** | File tải xuống, chia sẻ ngoài tầm kiểm soát server | Quyền export, giới hạn người nhận, thời hạn và hướng dẫn xử lý |
| **SaaS/đối tác** | Bên nhận lưu nội dung, log hoặc chia sẻ tiếp | Phạm vi hợp đồng, mục đích, vị trí lưu, thời hạn và xóa |

**Không đồng nhất “đã xóa ở database” với “đã xóa mọi nội dung”** khi index, cache, bản OCR, file export và backup vẫn còn bản liên quan.

## 7. Tối thiểu hóa content data theo mục đích xử lý

Nội dung tự do dễ trở thành vùng thu thập quá mức vì người dùng có thể nhập **bất cứ điều gì**. Tối thiểu hóa không yêu cầu đọc hoặc phân loại mọi nội dung bằng tay mà đòi hỏi thiết kế **giới hạn hợp lý trước, trong và sau khi thu thập**.

| Chiều | Câu hỏi cần đặt | Biện pháp minh họa |
| --- | --- | --- |
| **Có cần nội dung gốc?** | Chỉ cần trạng thái đã xử lý hay toàn văn? | Lưu kết quả trạng thái hoặc mã tham chiếu thay cho bản sao nội dung |
| **Cần những phần nào?** | Có cần cả tài liệu hay chỉ một trường được kiểm tra? | Trích xuất có kiểm soát, chỉ lưu thuộc tính cần thiết |
| **Cần độ chính xác nào?** | Có cần ảnh, vị trí hoặc transcript đầy đủ? | Giảm metadata, độ chi tiết và các thuộc tính không phục vụ mục đích |
| **Cần bao nhiêu đối tượng?** | Có cần toàn bộ ticket hay chỉ ticket được giao? | Record scope theo tenant, người dùng, ticket, thời gian |
| **Cần ai nhận?** | Bộ phận khác cần nội dung hay chỉ thống kê? | Tách API, nhóm nhận và dữ liệu đã tổng hợp |
| **Cần tồn tại bao lâu?** | Nội dung cần giữ sau khi yêu cầu hoàn tất không? | Retention theo mục đích, TTL cho bản tạm, xóa đúng hạn |
| **Có cần bản sao?** | Bản OCR, index hoặc export có còn phục vụ chức năng? | Dừng luồng sao chép, vô hiệu hóa index, dọn export |

### 7.1. Ví dụ: ứng dụng hỗ trợ khách hàng

Người dùng gửi: “Đơn hàng ORD-204 giao sai. Địa chỉ đúng là …”, kèm ảnh xác nhận giao. Để **xử lý yêu cầu**, nhân viên được phân công có thể cần xem chi tiết đơn, đoạn mô tả và ảnh liên quan. Tuy nhiên:

- **Bộ phận báo cáo hiệu suất** có thể chỉ cần loại yêu cầu, thời gian xử lý và số lượng ticket theo tháng.
- **Nhóm kỹ thuật phân tích lỗi** có thể chỉ cần event ID, loại lỗi và trạng thái xử lý, không cần ảnh hoặc thông tin liên hệ.
- **Công cụ tìm kiếm nội bộ** phải không trả snippet của ticket ngoài quyền xem.
- **Nhà cung cấp xử lý ảnh**, nếu có, chỉ nên nhận dữ liệu cần cho tác vụ được phê duyệt và theo điều kiện chia sẻ áp dụng.
- **Dữ liệu thử nghiệm** nên dùng tình huống giả lập, không copy ảnh chứng từ thật.

**Một content data asset có thể phục vụ nhiều luồng nhưng từng luồng cần quyết định necessity riêng.** Phê duyệt cho nhân viên hỗ trợ đọc nội dung ticket không tự động cho phép chuyển toàn văn sang analytics hoặc hệ thống AI.

## 8. Bảo vệ nội dung trong quy trình upload và hiển thị

Content data vừa là **dữ liệu cần bảo vệ** vừa có thể là **đầu vào không đáng tin**. Một file được tải lên có thể chứa malware hoặc nội dung được thiết kế để khai thác hệ thống xử lý/hiển thị. Vì vậy, kiểm soát bảo mật nội dung không dừng ở mã hóa và phân quyền.

### 8.1. Ở bước tiếp nhận

- Xác thực danh tính, kiểm tra quyền tạo nội dung đúng tài khoản/tenant.
- Giới hạn kích thước, số lượng, loại file, tần suất và thời gian lưu tạm phù hợp với mục đích.
- Không tin tuyệt đối tên tệp, MIME do client gửi hoặc phần mở rộng; kiểm tra định dạng thực theo cách an toàn.
- Áp dụng cơ chế quét tệp, cách ly (quarantine) và xử lý định dạng nguy hiểm phù hợp với môi trường.
- Không mở/diễn giải tài liệu không tin cậy bằng thành phần có đặc quyền cao; dùng môi trường xử lý giới hạn quyền khi cần.
- Xác định chính sách với metadata nhúng, tệp nén, macro và loại nội dung không hỗ trợ.
- Không ghi nguyên file, body request hay token vào log lỗi khi upload thất bại.

### 8.2. Khi lưu và tải

Sử dụng **khóa định danh đối tượng không thể đoán dễ dàng**, kết hợp kiểm tra quyền tại server; không coi URL khó đoán là biện pháp duy nhất. Với đường dẫn tải có chữ ký thời hạn ngắn (presigned URL), phải xác minh **người xin link được phép xem tệp**, giới hạn hiệu lực, thao tác và quyền bên nhận.

Một link đã cấp không nhất thiết bị vô hiệu hóa ngay khi người dùng bị thu hồi quyền; thiết kế cần tính đến **thời hạn link, khả năng thu hồi hoặc cơ chế tải qua dịch vụ kiểm tra quyền** khi yêu cầu bảo mật cao. Không trả mọi attachment trong response chỉ vì frontend có thể ẩn chúng.

### 8.3. Khi hiển thị

Văn bản do người dùng nhập cần được **escape/encode theo ngữ cảnh đầu ra** để tránh XSS; HTML có chủ đích cần quy trình làm sạch và chính sách hiển thị phù hợp. Với PDF, ảnh hoặc tài liệu, cần kiểm soát cách preview, loại nội dung được chạy và việc tải các tài nguyên ngoài. Các kiểm soát chống malware/XSS nhằm bảo vệ ứng dụng, trong khi phân loại, quyền và retention nhằm bảo vệ **thông tin bên trong**; cả hai nhóm cần thiết.

## 9. Masking, redaction, pseudonymization và anonymization

Với dữ liệu nội dung, các kỹ thuật giảm phơi lộ có tác dụng khác nhau:

| Kỹ thuật | Bản chất | Ví dụ | Hạn chế cần hiểu |
| --- | --- | --- | --- |
| **Masking** | Che một phần khi hiển thị hoặc xuất | Chỉ hiển thị vài ký tự cuối số liên hệ | Bản gốc vẫn có thể tồn tại trong database/log |
| **Redaction** | Loại bỏ/che không thể khôi phục phần nhạy cảm khỏi **bản dẫn xuất công bố** khi thực hiện đúng | Tạo bản PDF đã xóa nội dung cá nhân | Phải kiểm tra text layer, annotation, metadata và bản gốc |
| **Pseudonymization** | Thay định danh bằng mã, giữ khả năng liên kết trong điều kiện nhất định | Mã người gửi thay cho tên ở dataset phân tích | Vẫn có thể là dữ liệu cá nhân; khóa ánh xạ cần bảo vệ |
| **Anonymization** | Biến đổi sao cho cá nhân không còn nhận dạng được theo đánh giá hợp lý trong bối cảnh | Báo cáo tổng hợp đáp ứng kiểm tra tái nhận dạng | Không được tuyên bố ẩn danh chỉ vì xóa tên hoặc băm email |
| **Encryption** | Bảo vệ dữ liệu khỏi việc đọc khi không có khóa phù hợp | Tệp mã hóa khi lưu và truyền | Người có quyền giải mã vẫn thấy nội dung gốc; không thay necessity |

**Cảnh báo với PDF:** vẽ một hình chữ nhật đen lên ảnh hiển thị mà không xóa text layer hoặc nội dung gốc có thể vẫn để lộ thông tin khi chọn văn bản hoặc trích xuất tệp. Redaction phải được thực hiện bằng quy trình có thể kiểm chứng, bao gồm cả metadata và nội dung nhúng.

### 9.1. Ví dụ đường đi của một bản tài liệu đã redaction

~~~mermaid
flowchart LR
    ORIGINAL[(Tài liệu gốc: Restricted)] --> REVIEW[Nhận diện thông tin cần ẩn]
    REVIEW --> REDACT[Loại thông tin nhạy cảm khỏi bản dẫn xuất]
    REDACT --> VERIFY[Kiểm tra text, ảnh, metadata và quyền]
    VERIFY --> RELEASE[(Bản phát hành: gắn nhãn sau đánh giá)]
    ORIGINAL -->|Chỉ lưu nơi được phép| VAULT[(Kho gốc có kiểm soát)]
~~~

Nhãn của **bản phát hành** phải được đánh giá theo nội dung còn lại và khả năng kết hợp với nguồn khác. Không thay nhãn của bản gốc thành Public chỉ vì đã tạo một bản redaction.

## 10. Content data khi được xử lý bằng công cụ AI

Văn bản prompt, file truy xuất, transcript và đầu ra của mô hình đều có thể chứa nội dung nhạy cảm. Một hệ thống AI có thể tạo thêm **bản tóm tắt, vector embedding, bản trích, kết quả phân loại và lịch sử hội thoại**; chúng cần được kiểm kê theo mục đích và vòng đời.

### 10.1. Câu hỏi kiểm soát trước khi gửi nội dung

1. **Mục đích cụ thể** của việc gửi nội dung cho mô hình/công cụ là gì?
2. Có thể gửi **đoạn liên quan thay vì toàn bộ tệp**, hoặc bỏ định danh không cần thiết?
3. Công cụ được triển khai ở đâu, bên nhận nào có thể xử lý dữ liệu và điều kiện xử lý đã được đánh giá chưa?
4. Dữ liệu đầu vào/đầu ra/log có được lưu, trong bao lâu, ở nơi nào và do ai quản lý?
5. Có cơ chế **lọc quyền theo nguồn tài liệu** trước khi truy xuất và khi trả kết quả không?
6. Có thể phát hiện hoặc ngăn secret, dữ liệu cá nhân không cần thiết và nội dung thuộc phạm vi hạn chế trước khi chuyển không?
7. Khi xóa tài liệu nguồn, có quy trình xử lý **index, embedding, cache và bản tóm tắt** liên quan không?

**Embedding không tự động là dữ liệu ẩn danh**; tùy nội dung, mô hình và bối cảnh, vector hoặc kết quả truy xuất có thể tiết lộ thuộc tính hoặc liên kết tới nguồn. Không giả định bất kỳ nhà cung cấp AI nào có một chính sách retention/chia sẻ cụ thể khi chưa kiểm chứng thỏa thuận và cấu hình thực tế.

### 10.2. Nội dung ngoài tổ chức là đầu vào không tin cậy

Văn bản trong tài liệu truy xuất hoặc prompt do người dùng gửi có thể chứa **chỉ dẫn độc hại nhằm thao túng quy trình xử lý** (ví dụ prompt injection). Ứng dụng không nên xem nội dung tài liệu là chỉ thị có thẩm quyền để truy cập dữ liệu, gọi công cụ hoặc tiết lộ bí mật. Quyền truy cập vẫn phải được kiểm tra tại nguồn và tại server, tách biệt với lời yêu cầu xuất hiện trong content.

## 11. Quản lý retention và xóa nội dung trên toàn bộ vòng đời

Đối với content data, câu hỏi “giữ bao lâu?” cần trả lời theo **mục đích và nghĩa vụ giữ áp dụng**. Nội dung chính, bản OCR, chỉ mục, tệp export và backup có thể có thời hạn khác nhau; không nên tự giữ mọi bản “để đề phòng sau này cần”.

| Vị trí | Retention/trigger cần xác định | Điều phải kiểm tra khi xóa |
| --- | --- | --- |
| **Nội dung nguồn** | Hết phiên làm việc, đóng ticket, kết thúc hợp đồng hoặc nghĩa vụ giữ | Xóa/khử nhận dạng đúng đối tượng và phạm vi |
| **Tệp đính kèm** | Có cần tồn tại cùng ticket hay sau xử lý vẫn có lý do giữ? | Tệp gốc, các phiên bản, bản thumbnail/preview |
| **Search index/embedding** | Cần cho tìm kiếm bao lâu, tần suất cập nhật ra sao? | Xóa khỏi index, kết quả truy vấn và bản dữ liệu dẫn xuất |
| **Cache/CDN** | TTL đủ cho chức năng, giới hạn cache nội dung riêng tư | Invalidate và ngăn phục vụ bản cũ khi thu hồi quyền |
| **Queue/DLQ** | Giới hạn phục vụ retry/điều tra lỗi | Hàng đợi lỗi và payload đã tiêu thụ |
| **Log/tracing** | Thời hạn phục vụ phát hiện và điều tra sự cố | Không log nội dung thô từ đầu; xử lý bản lộ theo quy trình |
| **Tệp export/file tạm** | Hạn tải, hạn tồn tại và xử lý lỗi/timeout | File còn trong object storage hoặc thiết bị tải về |
| **Backup/archive** | Mục tiêu khôi phục, lịch hết hạn, quyền restore | Xóa khi hết hạn và xử lý dữ liệu từng bị xóa sau restore |
| **Đối tác/AI/analytics** | Thỏa thuận mục đích, bên nhận, thời hạn | Luồng dữ liệu phụ và cơ chế xác nhận xử lý xóa |

### 11.1. Xóa đúng đối tượng và đúng bản sao

~~~mermaid
flowchart TD
    REQUEST[Yêu cầu xóa hợp lệ hoặc hết thời hạn] --> CHECK[Đối chiếu mục đích và nghĩa vụ giữ]
    CHECK --> IDENTIFY[Tra cứu tài sản, object ID và lineage]
    IDENTIFY --> SOURCE[Xóa hoặc khử nhận dạng bản nguồn]
    IDENTIFY --> DERIVED[Xử lý OCR, index, embedding, tóm tắt]
    IDENTIFY --> CACHE[Xóa cache, preview và tệp tạm]
    IDENTIFY --> PARTNER[Điều phối bản sao bên nhận]
    IDENTIFY --> BACKUP[Áp dụng chính sách hết hạn backup]
    SOURCE --> EVIDENCE[Xác minh và lưu bằng chứng]
    DERIVED --> EVIDENCE
    CACHE --> EVIDENCE
    PARTNER --> EVIDENCE
    BACKUP --> EVIDENCE
~~~

Với **backup bất biến**, xóa ngay một tài liệu riêng lẻ có thể không khả thi; cần giới hạn quyền khôi phục, quản lý thời gian hết hạn và có quy trình **áp dụng lại yêu cầu xóa sau khi restore**. Không tuyên bố dữ liệu đã biến mất khỏi mọi nơi nếu còn bản backup hợp lệ chưa đến hạn. Cũng không được xóa sớm nội dung đang phải giữ theo nghĩa vụ áp dụng; quyết định phải có owner và đánh giá phù hợp.

### 11.2. Hạn chế thời gian tồn tại của nội dung tạm

Một tệp upload đang chờ quét, tệp tạo để tải báo cáo hay output trích xuất trong job nên có **mục đích, owner, giới hạn quyền và cơ chế dọn dẹp**. Quy trình phải tính tới trường hợp thành công, lỗi, hủy, timeout và job bị dừng giữa chừng. Chỉ xóa sau khi tác vụ kết thúc bình thường có thể để lại lượng lớn bản tạm không được quản lý.

## 12. Thực thi kiểm soát tại API: ví dụ mã giả

Khi hệ thống trả nội dung cho người dùng, quyền không thể chỉ dựa trên việc họ biết `content_id`. Cần kiểm tra **tenant, mối quan hệ với tài nguyên, vai trò, mục đích và trạng thái xử lý**, đồng thời không ghi nội dung gốc vào log.

~~~python
def can_read_ticket_content(actor, ticket, approved_policy):
    if not actor.is_authenticated or not approved_policy.is_active:
        return False
    if actor.tenant_id != ticket.tenant_id:
        return False
    if ticket.status == "DELETED":
        return False
    return (
        actor.id == ticket.requester_id
        or (
            actor.has_role("support-agent")
            and actor.is_assigned_to(ticket.id)
        )
    )

def get_ticket_view(actor, ticket, policy):
    if not can_read_ticket_content(actor, ticket, policy):
        raise PermissionError("Access denied")

    return {
        "ticket_id": ticket.public_id,
        "status": ticket.status,
        "message": ticket.message_for_authorized_viewer(actor),
        "attachment_refs": ticket.allowed_attachment_refs(actor),
    }
~~~

Đây là **pseudocode minh họa**. Triển khai thật cần kiểm tra quyền tại **endpoint tải attachment**, kể cả sau khi API trả một reference. Quyền có thể cần thêm điều kiện theo phân loại hoặc trạng thái phê duyệt; môi trường nhiều tenant phải kiểm tra cách ly trên mọi đường đọc, tìm kiếm, export và background job.

**Test phủ định cần có:** người dùng A không thể đọc ticket của B dù đoán đúng ID; nhân viên hỗ trợ không được phân công không thể tải tệp; quyền bị thu hồi không còn thấy nội dung trong search/index/cache; log lỗi không chứa message hoặc token.

## 13. Phân công trách nhiệm và bằng chứng quản trị

| Vai trò | Trách nhiệm đối với content data |
| --- | --- |
| **Data owner** | Quyết định mục đích, nhãn và phạm vi sử dụng/chia sẻ trong thẩm quyền |
| **Data steward** | Duy trì inventory, loại nội dung, nguồn, lineage, trường nhạy cảm và lịch rà soát |
| **Product/Business owner** | Chứng minh nhu cầu thu thập và các trường hợp cần nội dung gốc |
| **Security** | Đánh giá tác động, quyền, upload không tin cậy, nguy cơ lộ và sự cố |
| **Privacy/Legal** | Đánh giá căn cứ/điều kiện xử lý và nghĩa vụ áp dụng với nội dung cá nhân/đặc biệt |
| **Engineering/Custodian** | Thực thi kiểm tra quyền, quét, bảo vệ storage, log, retention, xóa và test |
| **Data consumer/đối tác** | Tuân thủ mục đích, phạm vi nhận, quyền chia sẻ tiếp và thời hạn |

### 13.1. Kiểm chứng nội dung đã được kiểm soát

| Khẳng định muốn kiểm chứng | Bằng chứng có thể dùng |
| --- | --- |
| Content chỉ được xem bởi người có quyền | Test phân quyền theo tenant/bản ghi và kiểm tra quyền object |
| Tệp upload được xử lý an toàn | Cấu hình chấp nhận định dạng, giới hạn kích thước, quét và cách ly |
| Không log nội dung không cần thiết | Test log ở cả đường thành công và lỗi, kiểm tra pipeline log |
| Index tôn trọng quyền và xóa | Test tìm kiếm sau thu hồi quyền, xóa hoặc thay nhãn |
| Bản đã redaction không còn thông tin bị che | Kiểm tra text layer, ảnh, annotation, metadata và nội dung nhúng |
| AI/analytics chỉ nhận dữ liệu cần thiết | Contract của luồng, cấu hình bên nhận, kiểm tra input/output và retention |
| Tệp export có vòng đời | Quyền link tải, cấu hình TTL, kết quả dọn và audit |
| Backup và restore không làm lộ/tái tạo dữ liệu ngoài phạm vi | Quyền restore, lịch hết hạn và diễn tập áp dụng lại xóa |

Một tỷ lệ “100% ticket được gắn nhãn” không chứng minh kiểm soát đúng nếu có tệp đính kèm ngoài catalog hoặc chỉ mục vẫn trả nội dung sau khi bị thu hồi quyền.

### 13.2. Những tình huống kích hoạt rà soát lại

- Thêm loại file được tải lên, hệ thống OCR/transcript, trình preview hoặc module AI xử lý nội dung.
- Có mục đích mới như quảng cáo, hồ sơ hành vi, phân tích năng suất hoặc huấn luyện mô hình.
- Mở quyền export/bulk download, thêm bên nhận, chuyển SaaS hoặc thay vùng lưu dữ liệu.
- Đổi schema, cơ chế sinh snapshot, cache/CDN, index hoặc đường ghi log.
- Phát hiện người dùng đã gửi secret, dữ liệu đặc biệt, giấy tờ định danh hoặc dữ liệu bên thứ ba không phù hợp.
- Thay retention, chính sách xóa, yêu cầu khôi phục hoặc cách xử lý backup.
- Có sự cố như tài liệu bị xem sai quyền, link tải công khai, index lộ snippet hoặc malware qua upload.

## 14. Những lỗi thiết kế phổ biến

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| “Content chỉ là text nên không nhạy cảm” | Bỏ sót số định danh, tình trạng sức khỏe hoặc secret trong nội dung tự do | Phân loại theo nội dung và ngữ cảnh, xử lý ngoại lệ |
| Chỉ phân loại theo phần mở rộng PDF/JPG | Không nhận ra text layer, EXIF, file nhúng hoặc dữ liệu dẫn xuất | Kiểm kê lớp dữ liệu và kiểm tra định dạng thực |
| Chỉ kiểm tra quyền khi tải trang | URL tệp hoặc search API có thể cho truy cập trực tiếp | Kiểm tra quyền từng endpoint/đối tượng và tenant |
| Coi mọi metadata là công khai | Tên tệp, thời điểm, vị trí có thể tiết lộ hoạt động cá nhân | Phân loại metadata theo tác động riêng |
| Ghi toàn bộ body vào log khi lỗi | Tạo bản sao nội dung và có thể lộ secret | Log sự kiện tối thiểu, chặn payload từ nguồn |
| Gửi toàn bộ ticket sang BI/AI | Mở rộng mục đích, bên nhận và điểm lưu | Giảm trường, đoạn, người nhận; xem điều kiện xử lý |
| Dùng UI masking rồi tuyên bố dữ liệu đã bị xóa | Bản gốc và index vẫn giữ giá trị | Redaction phù hợp, xử lý nguồn và bản sao |
| Xóa file gốc nhưng quên OCR/embedding | Search hoặc AI còn khai thác nội dung đã xóa | Data lineage và quy trình xóa dẫn xuất |
| Dùng snapshot thật cho test mặc định | Tăng điểm chứa dữ liệu cá nhân ở môi trường kém kiểm soát | Synthetic data, ngoại lệ có phê duyệt |
| Giữ mọi nội dung mãi để tiện tìm kiếm | Tăng diện tích phơi lộ, khó xử lý yêu cầu xóa | Retention theo mục đích và nghĩa vụ giữ |
| Cho rằng nội dung từ tài liệu là chỉ thị đáng tin cho AI | Prompt injection có thể thao túng công cụ hoặc truy cập | Tách dữ liệu khỏi chỉ thị và thực thi quyền bên ngoài mô hình |

## 15. Bài tập tình huống: hệ thống tiếp nhận và tóm tắt yêu cầu hỗ trợ

**Bối cảnh.** Một công ty cung cấp cổng hỗ trợ khách hàng. Người dùng có thể gửi tin nhắn, ảnh chụp màn hình và file PDF. Hệ thống lưu tin nhắn trong database, attachment trong object storage, tạo chỉ mục tìm kiếm, gửi nội dung cho công cụ AI để tóm tắt ticket, ghi toàn bộ request body vào log khi lỗi, copy production sang staging để thử tính năng mới và giữ mọi ticket vô thời hạn. Một số khách hàng đã dán token, ảnh giấy tờ và thông tin tài chính trong phần mô tả.

**Yêu cầu:**

1. Liệt kê tài sản content data, metadata và dữ liệu dẫn xuất; xác định các điểm lưu/bản sao cần kiểm kê.
2. Giải thích vì sao không thể dùng một nhãn “Internal” mặc định cho mọi ticket.
3. Nêu cách phân tách quyền của khách hàng, nhân viên hỗ trợ, nhóm BI và công cụ AI.
4. Đề xuất ít nhất sáu biện pháp tối thiểu hóa và bảo vệ nội dung, gồm cả upload, log, search, tệp, test và retention.
5. Mô tả cách xử lý một yêu cầu xóa hợp lệ hoặc hết thời gian lưu trong trường hợp ticket có attachment, OCR, embedding và backup.
6. Cho biết bằng chứng nào có thể xác minh từng biện pháp sau khi triển khai.

### 15.1. Đáp án tham khảo

**Tài sản và điểm lưu:** message body, attachment, ảnh chụp, PDF và metadata; database ticket, object store, search index, AI request/output và dữ liệu dẫn xuất như embedding/tóm tắt, cache, log/APM, staging snapshot, backup, export và nhà cung cấp liên quan. Data map cần lưu luồng và thời gian tồn tại của mỗi điểm.

**Phân loại:** nội dung không có schema cố định và có thể chứa secret hoặc dữ liệu cá nhân nhạy cảm. Tổ chức cần nhãn mặc định thận trọng, phát hiện/đánh giá trường hợp đặc biệt và bảo vệ toàn đối tượng theo mức cao nhất khi không thể tách quyền đáng tin cậy.

**Phạm vi quyền:** khách chỉ xem ticket thuộc mình; nhân viên hỗ trợ xem ticket được phân công; BI chỉ nhận số lượng, trạng thái và thời gian xử lý đã tổng hợp; công cụ AI chỉ nhận nội dung đủ để tóm tắt theo mục đích được đánh giá và phê duyệt. Không trao quyền đọc toàn kho chỉ vì có kết nối kỹ thuật.

**Giảm phơi lộ:** giới hạn file upload, kiểm tra loại/định dạng và quét; không log body/token; chia nhỏ payload AI và loại định danh không cần thiết; index phải tôn trọng quyền; dùng dữ liệu giả cho staging; giới hạn export và link tải; đặt retention theo mục đích/nghĩa vụ, TTL cho file tạm; kiểm soát backup và các bản dẫn xuất.

**Xóa:** xác nhận yêu cầu và ngoại lệ giữ, xác định ticket và attachment, xử lý database, object/preview/OCR, index, embedding, cache, file export và bản sao bên nhận; đối với backup áp dụng lịch hết hạn và biện pháp khi khôi phục. Lưu bằng chứng chính xác thay vì tuyên bố mọi bản đã xóa khi còn ngoại lệ.

**Kiểm chứng:** kiểm thử quyền phủ định, hợp đồng API, quyền object store, phản hồi tìm kiếm sau thu hồi/xóa, log đường lỗi, danh mục staging, cấu hình TTL/lifecycle và kết quả xóa/restore. Đối với bản redaction cần kiểm tra cả metadata và text layer.

## 16. Checklist kiểm soát content data

- [ ] Có định nghĩa rõ **nội dung gốc, metadata, dữ liệu dẫn xuất** và owner.
- [ ] Đã đánh giá nhãn theo nội dung thực, không chỉ theo loại file hoặc nơi lưu.
- [ ] Có quy trình xử lý nội dung vô tình chứa dữ liệu đặc biệt, giấy tờ, token hoặc secret.
- [ ] Mục đích xử lý, bên nhận và phạm vi field/record được ghi trong inventory.
- [ ] Đã vẽ data map cho database, object store, index, cache, log, backup, test, export và đối tác.
- [ ] API và endpoint tải file thực thi quyền theo người dùng, tenant, bản ghi và purpose.
- [ ] Upload có giới hạn định dạng/kích thước và xử lý đầu vào không đáng tin phù hợp.
- [ ] Nội dung hiển thị được escape/sanitize theo ngữ cảnh; không tin vào tài liệu không xác minh.
- [ ] Không log payload nội dung hoặc secret không cần thiết, kể cả đường lỗi.
- [ ] Masking/redaction được phân biệt với xóa, pseudonymization và anonymization.
- [ ] BI/AI nhận lượng nội dung tối thiểu; có kiểm soát quyền, nơi lưu và đầu ra.
- [ ] Test/staging dùng dữ liệu giả theo mặc định; ngoại lệ có owner và thời hạn.
- [ ] Có retention/TTL và quy trình xóa đúng cho nguồn, attachment, preview, OCR, index, embedding, cache và bên nhận.
- [ ] Backup/restore có chính sách hết hạn, kiểm tra quyền và ngăn hồi sinh dữ liệu đã xóa ngoài phạm vi.
- [ ] Có bằng chứng kiểm thử, lịch rà soát và sự kiện kích hoạt đánh giá lại.

**Ghi nhớ:** content data là **thông tin thực sự được trao đổi hoặc lưu trong văn bản, tệp, ảnh, âm thanh và các kết quả xử lý của chúng**. Vì nội dung có thể trộn dữ liệu công khai, cá nhân, bí mật và dữ liệu suy luận trong một đối tượng, chính sách hiệu quả phải phân loại theo ngữ cảnh và tác động, giới hạn mục đích và người nhận, tránh sao chép không cần thiết, đồng thời quản lý mọi bản gốc, bản dẫn xuất, log, bản sao, test, retention và xóa trên toàn bộ vòng đời.
