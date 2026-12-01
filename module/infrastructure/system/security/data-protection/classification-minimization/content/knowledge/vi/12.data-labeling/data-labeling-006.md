# Label trên record: gắn nhãn và thực thi chính sách ở cấp bản ghi

**Label trên record (record-level labeling)** là việc gắn **metadata phân loại và quản trị dữ liệu vào từng bản ghi** — chẳng hạn một đơn hàng, một hồ sơ khách hàng, một tài liệu hoặc một sự kiện — thay vì chỉ gắn nhãn cho toàn bộ bảng, cơ sở dữ liệu hay dịch vụ. Nhãn giúp hệ thống biết **bản ghi đang chứa loại thông tin nào, nhạy cảm ra sao, được xử lý cho mục đích nào và cần được đánh giá theo chính sách nào**.

Bài thuộc chương **Label** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Trong phạm vi thiết kế chính sách phân loại và tối thiểu hóa dữ liệu, record-level label là cầu nối giữa **data inventory/data map**, phân loại độ nhạy cảm, hạn chế thu thập/chia sẻ, masking, quyền truy cập, retention và xóa dữ liệu — bao gồm cả bản sao trong event, log, backup, kho phân tích và môi trường kiểm thử.

> **Nguyên tắc cốt lõi:** Nhãn là **thông tin để hỗ trợ quyết định kiểm soát**, không tự biến dữ liệu thành an toàn. Gắn `CONFIDENTIAL` lên một bản ghi không thay thế phân quyền; gắn `PERSONAL` không tự tạo cơ sở xử lý hợp pháp; gắn `RETENTION_EXPIRED` không tự xóa dữ liệu.

## 1. Record là gì, và vì sao phải gắn nhãn ở cấp record?

**Record** là một đơn vị dữ liệu mà ứng dụng nhận diện và quản lý tương đối độc lập, thường có khóa/ID, nguồn gốc và vòng đời riêng. Record có thể là một hàng trong bảng quan hệ, tài liệu trong document store, đối tượng trong object storage hoặc event trong hệ thống messaging.

Xét bảng `customer_documents`:

| Record ID | Loại tài liệu | Nội dung minh họa | Nhãn phù hợp có thể khác nhau |
| --- | --- | --- | --- |
| `doc-101` | Bài hướng dẫn công khai | Hướng dẫn đặt hàng đã xuất bản | `PUBLIC` cho đúng phiên bản đã duyệt |
| `doc-102` | Hợp đồng có tên và địa chỉ | Thông tin của khách và điều khoản giao dịch | `CONFIDENTIAL`, loại `PERSONAL` |
| `doc-103` | Tệp xác minh tài khoản | Ảnh giấy tờ nhận dạng | Mức bảo vệ cao hơn theo chính sách |
| `doc-104` | Báo cáo tổng hợp | Số đơn theo ngày/khu vực | Phân loại sau khi đánh giá rủi ro nhận diện và quyền công bố |

Cả bốn record có thể nằm trong **cùng một bảng**. Nếu mọi record đều được gắn `PUBLIC` theo tên bảng thì các tài liệu nhạy cảm bị hạ mức sai; nếu mọi record đều bị áp chế bởi một nhãn cao duy nhất, nhu cầu chia sẻ bản hướng dẫn công khai có thể trở nên khó vận hành.

**Nhận xét:** Nhãn ở cấp bảng vẫn có ích để ghi **giới hạn hoặc mức mặc định**; nhãn ở cấp cột hữu ích để nhận diện trường như `email` hoặc `account_number`. Record-level label bổ sung **ngữ cảnh của từng hàng**: hồ sơ đã được công bố chưa, có thông tin nhạy cảm cụ thể không, thuộc đối tượng và mục đích nào, trạng thái giữ/xóa ra sao.

### Ba mức gắn nhãn thường kết hợp

| Cấp gắn nhãn | Câu hỏi | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Dataset/table** | Tập dữ liệu này thường thuộc loại nào? | Rẻ để quản trị, làm mặc định, hỗ trợ inventory. | Không phân biệt các record có nội dung khác nhau. |
| **Field/column** | Trường nào có khả năng chứa dữ liệu cá nhân hoặc bí mật? | Hỗ trợ projection, masking và kiểm tra schema. | Không luôn biết giá trị của trường trong từng record. |
| **Record/row** | Bản ghi cụ thể này có nội dung, quyền và vòng đời gì? | Phù hợp dữ liệu hỗn hợp, multi-tenant, điều kiện động. | Cần quy trình gắn/đổi nhãn, đồng bộ và kiểm toán. |

Không cần chọn đúng **một** cấp. Kiến trúc tốt thường có **mặc định ở dataset**, **quy tắc theo field** và **nhãn theo record** khi dữ liệu biến thiên.

## 2. Phân biệt label với tag, quyền và chính sách

Một record có thể mang nhiều metadata khác nhau, nhưng không nên dồn tất cả vào một chuỗi `label`.

| Metadata | Mục đích | Ví dụ | Không nên hiểu nhầm |
| --- | --- | --- | --- |
| **Classification level** | Độ nhạy cảm và mức bảo vệ theo chính sách tổ chức. | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` (minh họa). | Không phải quyền truy cập được cấp. |
| **Data category** | Loại thông tin có trong record. | `PERSONAL`, `FINANCIAL`, `CONTRACTUAL`, `CREDENTIAL`. | Không tự quyết định cấp bảo mật. |
| **Purpose tag** | Mục đích được cho phép/xác định khi xử lý. | `ORDER_FULFILLMENT`, `CUSTOMER_SUPPORT`. | Không chứng minh lawful basis chỉ bằng tên tag. |
| **Owner/tenant** | Tổ chức, nhóm hoặc khách sở hữu/quản lý. | `tenant_id`, `data_owner`. | Không tự chứng minh người đọc có quyền. |
| **Handling flags** | Điều kiện xử lý đặc thù. | `REVIEW_REQUIRED`, `EXPORT_RESTRICTED`. | Không thay thế logic kiểm soát thực thi. |
| **Lifecycle metadata** | Thời hạn, mốc kết thúc nhu cầu, trạng thái xóa. | `retention_until`, `deletion_state`. | Không phải mọi record cùng thời hạn. |
| **Provenance/evidence** | Ai hoặc quy tắc nào gắn nhãn, phiên bản nào. | `label_policy_version`, `assigned_at`. | Không nên lưu nội dung nhạy cảm làm bằng chứng. |

**Policy (chính sách)** là quy tắc xác định ai được làm gì với record trong ngữ cảnh cụ thể. **Label** là một số thuộc tính đầu vào cho policy. Ví dụ, policy có thể cho phép nhân viên hỗ trợ đã xác thực **xem trạng thái đơn của khách được phân công** nhưng không cho tải tài liệu `RESTRICTED`; bản thân nhãn `RESTRICTED` không triển khai phép kiểm tra ấy.

### Tránh nhồi nhiều nghĩa vào một trường

Một giá trị như `VIP_PERSONAL_PRIVATE_7Y` trộn loại dữ liệu, mức nhạy cảm, nhóm kinh doanh và retention thành một nhãn khó bảo trì. Tốt hơn là phân tách:

```yaml
classification: CONFIDENTIAL
data_categories: [PERSONAL, FINANCIAL]
business_segment: VIP
purposes: [ORDER_FULFILLMENT]
retention_policy_id: transaction_record_policy
```

Đây là ví dụ về **mô hình metadata**, không phải bộ giá trị bắt buộc. Mỗi tổ chức cần định nghĩa taxonomy, các giá trị được phép và quy tắc áp dụng.

## 3. Khi nào record-level labeling thực sự hữu ích?

Một số tình huống nên cân nhắc:

- **Bảng chứa dữ liệu có độ nhạy cảm hỗn hợp:** công bố bài viết đã duyệt và lưu bản nháp biên tập trong cùng một kho.
- **Bản ghi thuộc các tenant khác nhau:** đơn hàng, tài liệu hoặc sự kiện cần giới hạn theo tổ chức/khách hàng quản lý.
- **Nhạy cảm phụ thuộc nội dung:** bình luận người dùng có thể chứa số điện thoại, ảnh giấy tờ hoặc bí mật dù schema chỉ là `body TEXT`.
- **Phân loại thay đổi theo vòng đời:** tài liệu nội bộ trước công bố, Public sau phê duyệt; bản khác vẫn là Confidential.
- **Nhiều mục đích xử lý:** record dùng giao hàng, kế toán, chống gian lận, nhưng mỗi mục đích được phép giữ bộ trường khác nhau.
- **Quy tắc chia sẻ theo record:** chỉ hồ sơ có đủ bằng chứng và trạng thái `approved_for_export` mới được gửi đối tác.
- **Từng record có thời hạn/ngoại lệ hợp lệ khác nhau:** hồ sơ đang tranh chấp có quy trình giữ và hạn chế sử dụng khác hồ sơ đã hoàn tất.

**Không phải lúc nào cũng cần cột label trên mỗi row.** Nếu tất cả dữ liệu thật sự đồng nhất và không có quy tắc ở cấp record, nhãn cấp dataset có thể đủ và dễ quản trị hơn. Việc chọn mức chi tiết nên dựa trên tác động, số lượng record, tần suất đổi nhãn, khả năng thực thi policy và chi phí vận hành.

## 4. Thiết kế taxonomy nhãn có ý nghĩa rõ ràng

Một taxonomy tốt phải giúp người tạo record, người xem dữ liệu và công cụ policy hiểu **cùng một nghĩa**.

### 4.1. Cấp độ nhạy cảm

Bộ cấp độ dưới đây chỉ là **ví dụ minh họa**, không phải tiêu chuẩn pháp lý phổ quát:

| Cấp | Ý nghĩa vận hành | Ví dụ cách xử lý |
| --- | --- | --- |
| `PUBLIC` | Bản thông tin đã được cho phép đọc công khai. | Chỉ công bố phiên bản được duyệt; bảo vệ quyền sửa và tính toàn vẹn. |
| `INTERNAL` | Thông tin dành cho nội bộ theo nhu cầu nghiệp vụ. | Xác thực, kiểm soát chia sẻ và audit phù hợp. |
| `CONFIDENTIAL` | Tiết lộ trái phép có thể gây ảnh hưởng đáng kể. | Quyền theo nhiệm vụ, giới hạn export, bảo vệ bản sao. |
| `RESTRICTED` | Hậu quả cao hoặc dữ liệu cần kiểm soát đặc biệt. | Phê duyệt hạn chế, truy cập tối thiểu, giám sát và quy trình xử lý chặt. |
| `UNCLASSIFIED_PENDING` | Chưa đủ bằng chứng để kết luận. | Cách ly/giới hạn quyền, review theo chính sách; không coi như Public. |

Cấp độ nhạy cảm có thể được xây từ **tác động đến tính bí mật**, trong khi mức ảnh hưởng đến **tính toàn vẹn và tính sẵn sàng** cần đánh giá thêm khi ứng dụng yêu cầu. Một bản hướng dẫn Public có thể quan trọng với availability, còn một record tài chính cần integrity rất cao.

### 4.2. Nhãn loại dữ liệu và cờ xử lý

Ví dụ các tag độc lập:

```yaml
data_categories:
  - PERSONAL
  - FINANCIAL
handling_flags:
  - EXPORT_REVIEW_REQUIRED
  - DO_NOT_LOG_CONTENT
purpose_tags:
  - PAYMENT_RECONCILIATION
```

**Không xem `PERSONAL` đồng nghĩa `RESTRICTED` trong mọi hoàn cảnh.** Cần đánh giá loại thông tin, khả năng nhận diện, quy định áp dụng, rủi ro và chuẩn phân loại nội bộ. Một email công khai của tổ chức và một hồ sơ nhận dạng nhạy cảm không nhất thiết có cùng kiểm soát, dù cả hai có thể liên quan dữ liệu cá nhân.

### 4.3. Nhãn mặc định và khả năng “hạ nhãn”

Khi không biết đủ thông tin, không nên gán `PUBLIC` để bỏ qua bước review. Một record mới có thể nhận mức bảo vệ mặc định theo loại tài sản, sau đó được phân loại cụ thể.

**Nâng mức** nhãn khi phát hiện trường nhạy cảm mới phải có quy trình hiệu lực nhanh. **Hạ mức** nhãn (declassification) cần bằng chứng rằng dữ liệu đã thay đổi/được làm sạch hoặc có quyết định công bố hợp lệ; chỉ đổi chuỗi `RESTRICTED` thành `PUBLIC` không loại thông tin nhạy cảm khỏi record.

## 5. Mô hình metadata record nên lưu những gì?

Một bản ghi nhãn thực tế cần đủ thông tin cho **truy vấn, thực thi, review và đối soát**, nhưng không cần sao chép nội dung nhạy cảm vào metadata.

| Trường minh họa | Ý nghĩa | Ghi chú |
| --- | --- | --- |
| `record_id` | ID bất biến hoặc ổn định để truy vết. | Không dùng thông tin cá nhân làm ID nếu không cần. |
| `tenant_id` / `owner_id` | Phạm vi sở hữu/kiểm soát record. | Cần được xác thực từ nguồn tin cậy. |
| `classification` | Cấp độ nhạy cảm hiện hành. | Enum/giá trị được duyệt; không nhận chuỗi tùy ý. |
| `categories` | Tập tag loại dữ liệu. | Có thể là bảng liên kết nếu cần tìm kiếm linh hoạt. |
| `purpose_policy_ref` | Tham chiếu các mục đích/cơ sở được đánh giá. | Không thay thế hồ sơ lawful basis. |
| `label_source` | Quy tắc tự động, người review hoặc nguồn đã duyệt. | Hữu ích cho audit. |
| `label_policy_version` | Bộ quy tắc gắn nhãn đã dùng. | Để tái kiểm tra khi policy đổi. |
| `label_reason_code` | Mã lý do chuẩn hóa, không chứa nội dung cá nhân. | Ví dụ `SENSITIVE_ATTACHMENT`. |
| `label_review_state` | `PENDING`, `APPROVED`, `REVIEW_REQUIRED`. | Tách trạng thái review khỏi mức nhạy cảm. |
| `record_version` | Phiên bản record phục vụ xử lý đồng thời. | Tránh ghi đè nhãn mới bằng thay đổi cũ. |
| `retention_policy_ref` | Quy tắc thời hạn theo mục đích/loại hồ sơ. | Không nên mặc định một TTL cho mọi dữ liệu. |
| `retention_until` | Mốc nếu đã xác định và phù hợp với quy tắc. | Có thể cần tính lại khi trigger thay đổi. |
| `updated_at` / `reviewed_at` | Khi nào record và nhãn được cập nhật, duyệt. | Hỗ trợ kiểm tra drift. |

Mô hình này có thể lưu ngay trong cùng record hoặc ở **bảng metadata liên kết** khi cần quản lý version/history riêng. Nếu lưu tách, phải thiết kế **tính nhất quán**: không đưa bản ghi ra môi trường ít bảo vệ khi metadata chưa đến kịp.

### Ví dụ record minh họa

```json
{
  "record_id": "doc_8f21",
  "tenant_id": "tenant_acme",
  "document_ref": "protected://docs/doc_8f21",
  "classification": "CONFIDENTIAL",
  "data_categories": ["PERSONAL", "CONTRACTUAL"],
  "purpose_policy_ref": "customer_contract_handling",
  "label_source": "reviewed_ruleset",
  "label_policy_version": 4,
  "label_review_state": "APPROVED",
  "label_reason_code": "SIGNED_CONTRACT_HAS_CONTACT_DETAILS",
  "retention_policy_ref": "contract_records_policy",
  "record_version": 12
}
```

Các giá trị giả định để học mô hình; `document_ref` chỉ nên là định danh nội bộ, **không phải URL công khai tự cấp quyền truy cập**. Bất cứ ai có ID vẫn phải vượt qua kiểm soát truy cập ở hệ thống tài liệu.

## 6. Quy trình gắn nhãn từ lúc tạo record đến khi hết vòng đời

Record-level labeling là **một quy trình**, không phải chỉ một cột trong database.

```mermaid
flowchart TD
    A["Tạo/nhập record"] --> B["Xác thực nguồn và mục đích"]
    B --> C["Kiểm tra schema, field và nội dung cần thiết"]
    C --> D["Gán mặc định an toàn + nhãn theo quy tắc"]
    D --> E{"Đủ tin cậy để phê duyệt nhãn?"}
    E -- "Chưa" --> F["Giới hạn quyền, cách ly hoặc review"]
    F --> G["Người có thẩm quyền đánh giá"]
    G --> H["Ghi nhãn, lý do và phiên bản"]
    E -- "Có" --> H
    H --> I["Lưu record + metadata nhất quán"]
    I --> J["Kiểm soát đọc, xuất, copy, sử dụng theo mục đích"]
    J --> K{"Record, mục đích hoặc policy đổi?"}
    K -- "Có" --> C
    K -- "Không" --> L["Theo dõi retention, review, xóa/hạn chế"]
    L --> M["Xử lý cả bản sao và dữ liệu dẫn xuất"]
```

### Các điểm kiểm soát quan trọng

1. **Create:** ứng dụng lấy tenant, chủ sở hữu và mục đích từ ngữ cảnh tin cậy; không nhận nhãn `PUBLIC` do client tự khẳng định.
2. **Label:** dùng schema và quy tắc đủ rõ; thông tin khó xác định được gắn trạng thái cần review.
3. **Approve:** chỉ vai trò/phương thức được ủy quyền mới xác nhận hoặc hạ mức.
4. **Store:** dữ liệu và metadata phải nhất quán; tránh cửa sổ record chưa gắn nhãn nhưng đã có thể truy cập.
5. **Read/export:** chính sách kiểm tra người gọi, hành động, mục đích và các tag thực tế.
6. **Update:** khi nội dung hoặc policy thay đổi, đánh giá lại nhãn và quyền.
7. **Copy:** truyền metadata cần thiết hoặc tính nhãn đích từ lineage, không mặc định bản dẫn xuất đã an toàn.
8. **Retain/delete:** áp dụng vòng đời dữ liệu và theo dõi kết quả ở các bản sao liên quan.

## 7. Gắn nhãn tự động và gắn nhãn thủ công

**Gắn nhãn theo quy tắc** phù hợp khi schema và điều kiện rõ ràng: tài liệu có trường `government_id_image` được phân loại theo nhóm nhạy cảm tương ứng; báo cáo công khai phải có trạng thái `publication_approved`.

**Gắn nhãn thủ công** hữu ích khi nội dung có ngữ cảnh khó phân tích bằng máy, ví dụ nội dung hợp đồng, ghi chú hỗ trợ hoặc bản PDF chứa thông tin ẩn.

| Cách xác định | Ưu điểm | Điểm hạn chế cần kiểm soát |
| --- | --- | --- |
| Theo schema/cột | Dễ dự đoán, chi phí thấp, nhanh. | Dữ liệu tùy ý trong `description` có thể bị bỏ sót. |
| Theo nguồn/loại record | Hợp với tài sản đồng nhất và luồng chuẩn. | Nguồn thay đổi schema hoặc mục đích sẽ gây drift. |
| Regex/DLP scanner | Tự động phát hiện dấu hiệu email, tài khoản, định danh. | False positive/false negative, ảnh hoặc văn bản nhiều ngữ cảnh. |
| NLP/AI-assisted classification | Có thể hỗ trợ phân tích văn bản tự do. | Không chứng minh tính đúng tuyệt đối; cần quy trình kiểm soát dữ liệu đưa vào mô hình. |
| Review của data owner | Hiểu mục đích, bối cảnh và quyền công bố. | Tốn công, cần audit và ngăn duyệt sai. |
| Kết hợp rule + review | Vừa tự động hóa vừa có người xử lý trường hợp khó. | Cần quản lý version, SLA và phân quyền duyệt. |

**Không đưa nội dung nhạy cảm sang dịch vụ phân loại bên ngoài** nếu chưa kiểm tra mục đích, phạm vi xử lý, điều kiện bảo vệ và trách nhiệm của bên nhận. Công cụ gắn nhãn cũng có thể tạo log, cache hoặc bản sao dữ liệu.

### Một ví dụ quy tắc phân loại

```text
IF record contains verified credential or high-impact identity artifact:
    candidate_classification = RESTRICTED
ELSE IF record contains identifiable customer contract details:
    candidate_classification = CONFIDENTIAL
ELSE IF record is approved_public_release AND content review passed:
    candidate_classification = PUBLIC
ELSE:
    candidate_classification = UNCLASSIFIED_PENDING

Never downgrade because a scan returned "no findings" alone.
Escalate to review if signals conflict or scanner cannot inspect content.
```

Đây là ví dụ học tập. Các rule thật phải xét dữ liệu nhúng, loại dữ liệu nhạy cảm theo chính sách, trường hợp đã công bố, quyền sử dụng và khả năng kết hợp để tái nhận diện. **Một nhãn không làm thay đổi nội dung record**: nếu phát hiện dữ liệu nhạy cảm trong tập được dự kiến công khai, phải sửa nguồn hoặc tạo bản xuất đã loại thông tin đó trước khi phê duyệt.

## 8. Nhãn record và kiểm soát truy cập: không phải một thứ

Nhật ký “record = Confidential” không ngăn được ai đọc nếu API vẫn trả toàn bộ object. Chính sách truy cập phải kiểm tra nhiều yếu tố theo ngữ cảnh, chẳng hạn:

- **Subject:** người gọi là ai, vai trò nào, thuộc tenant/nhóm nào, mức ủy quyền gì?
- **Object:** record nào, nhãn nào, owner, trạng thái xử lý và dữ liệu gì?
- **Action:** chỉ xem, tải bản gốc, sửa, chia sẻ, export, đổi nhãn hay xóa?
- **Purpose:** mục đích hiện tại có nằm trong phạm vi được phê duyệt cho record và người gọi không?
- **Environment:** thời điểm, kênh, thiết bị, mức xác thực hoặc điều kiện khác nếu policy cần.

Đây là cách tư duy của **attribute-based access control (ABAC)**. Các điều kiện này không thể được thay bằng một phép so sánh nhãn duy nhất.

### Ma trận ví dụ về quyết định

| Người gọi và hành động | Record | Quyết định minh họa | Lý do |
| --- | --- | --- | --- |
| Người xem không xác thực, xem bài đã xuất bản | `PUBLIC`, trạng thái `PUBLISHED` | Có thể cho xem | Chỉ đúng phiên bản được phê duyệt công khai. |
| Nhân viên hỗ trợ đọc đơn được phân công | `CONFIDENTIAL`, tenant khớp | Có thể xem **một số trường** | Nhu cầu xử lý hỗ trợ và chính sách cho phép. |
| Nhân viên hỗ trợ tải hợp đồng của tenant khác | `CONFIDENTIAL` | Từ chối | Sai phạm vi tenant/owner dù cùng cấp nhãn. |
| Phân tích viên xuất danh sách liên hệ toàn bộ khách | `PERSONAL`, nhiều tenant | Từ chối hoặc cần quy trình phê duyệt riêng | Không có lý do cần dữ liệu chi tiết cho báo cáo tổng hợp. |
| Biên tập viên công bố bản nháp | `INTERNAL`, chưa review | Từ chối publish | Chưa có quyết định công bố bản này. |
| Chủ sở hữu dữ liệu đề xuất hạ nhãn tài liệu đã loại dữ liệu | `RESTRICTED` → `PUBLIC` | Chờ review/kiểm tra đầu ra | Phải xác minh đã loại thông tin thực, không chỉ đổi nhãn. |

**Tenant ID không phải classification level.** Một record nhãn `PUBLIC` vẫn có thể chưa được phép hiển thị trên endpoint dành cho tenant khác nếu chưa có quyết định xuất bản toàn cục. Ngược lại, cùng tenant không đồng nghĩa nhân viên nào cũng được đọc record `RESTRICTED`.

## 9. Ví dụ SQL: lưu record-level label có cấu trúc

Ví dụ PostgreSQL sau minh họa cách quản lý **nhãn trong bảng tài liệu**, không đại diện cho một hệ thống phân quyền hoàn chỉnh.

```sql
CREATE TABLE document_records (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    object_ref TEXT NOT NULL,
    classification TEXT NOT NULL
        CHECK (classification IN (
            'PUBLIC', 'INTERNAL', 'CONFIDENTIAL',
            'RESTRICTED', 'UNCLASSIFIED_PENDING'
        )),
    review_state TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (review_state IN ('PENDING', 'APPROVED', 'REVIEW_REQUIRED')),
    label_policy_version INTEGER NOT NULL,
    label_reason_code TEXT NOT NULL,
    record_version BIGINT NOT NULL DEFAULT 1,
    retention_policy_ref TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX document_records_tenant_class_idx
    ON document_records (tenant_id, classification);
```

- `classification` **NOT NULL** và `CHECK` ngăn giá trị ngoài danh mục; trạng thái chưa phân loại được thể hiện rõ.
- `review_state` được lưu riêng để phân biệt *đang chờ duyệt* với *đã xác nhận mức nhạy cảm*.
- `tenant_id` là thuộc tính phân vùng sở hữu, cần nguồn tin cậy và **không thể mặc định tin giá trị do client gửi**.
- `retention_policy_ref` chỉ tham chiếu đến chính sách; chưa có job xóa thì chưa có vòng đời tự động.
- Cần thêm audit, quyền sửa, transaction, trigger hoặc application logic phù hợp; ví dụ không tự tạo đầy đủ cơ chế này.

Một truy vấn nghiệp vụ nên ràng buộc **tenant đã xác thực** và **các record người gọi được phép xem**:

```sql
-- Các tham số phải do tầng kiểm soát quyền đáng tin cung cấp,
-- không để client tự chọn tenant hay danh sách nhãn.
SELECT id, object_ref, classification, review_state
FROM document_records
WHERE tenant_id = :authorized_tenant_id
  AND classification = ANY(:authorized_classifications)
  AND review_state = 'APPROVED';
```

Đây là **minh họa lọc dữ liệu**, không đủ làm bảo vệ độc lập. Việc một người “có quyền xem Confidential” chưa chứng minh họ được đọc tất cả record Confidential trong tenant: vẫn phải đánh giá **owner, mục đích, record-specific ACL và quyền hành động**. Các trường trả về cũng cần được giới hạn; `object_ref` không được biến thành liên kết tải file không kiểm tra quyền.

### Row-Level Security (RLS) là một lựa chọn bổ sung

Một số database như PostgreSQL hỗ trợ **Row-Level Security** để hạn chế hàng mà một vai trò có thể đọc/sửa. RLS có thể giúp tách tenant hoặc áp dụng một phần điều kiện theo record ở lớp DB, nhưng:

- RLS **không tự suy ra** lawful basis, mục đích hay dữ liệu nhạy cảm; cần thiết kế policy rõ ràng.
- Phải kiểm soát **vai trò, quyền bypass, chủ sở hữu bảng**, hành vi mặc định và quyền ghi/chỉnh nhãn.
- Với connection pooling, ngữ cảnh tenant/subject cần được thiết lập từ nguồn tin cậy trong phạm vi request/transaction và **không rò qua request khác**.
- Cần kiểm thử truy vấn trực tiếp, background job, export, migration, backup/restore và các đường truy cập không đi qua application API.

Cách triển khai có thể kết hợp **RLS cho tenant isolation**, **ABAC ở dịch vụ cho hành động/mục đích**, và **DTO/field-level filtering** cho nội dung thực sự trả ra. Một nhãn record không thay thế các lớp này.

## 10. Cập nhật nhãn khi nội dung record thay đổi

Nhãn phải phản ánh **trạng thái nội dung hiện hành**, không chỉ trạng thái ở lúc record được tạo.

Ví dụ: một ticket hỗ trợ ban đầu chỉ có câu hỏi chung `INTERNAL`; khách tải thêm ảnh giấy tờ vào ticket. Nếu attachment đã xuất hiện mà ticket vẫn `INTERNAL`, quyền truy cập cũ có thể không còn phù hợp.

Quy trình cập nhật nên:

1. **Nhận diện sự kiện** thay đổi nội dung, field, attachment, nguồn hoặc trạng thái công bố.
2. **Đánh giá lại nhãn** theo policy phiên bản hiện hành và thành phần mới.
3. **Ưu tiên không hạ mức bảo vệ trong giai đoạn chưa chắc chắn**; tạm giới hạn khi nhãn đang được tính lại.
4. **Ghi atomically hoặc theo cơ chế nhất quán rõ ràng** giữa nội dung và metadata; không để record nhạy cảm được đọc khi update chưa hoàn tất.
5. **Cập nhật hoặc vô hiệu hóa** cache, search index, preview và bản xuất theo quyền/nội dung mới.
6. **Lưu dấu vết thay đổi** vừa đủ cho audit, không lưu trùng payload nhạy cảm trong log phân loại.

### Tránh “ghi đè ngược thời gian” khi cập nhật đồng thời

Giả sử hai worker cùng phân loại một record. Worker A kiểm tra bản `record_version = 10`, trong khi worker B đã thêm tệp nhạy cảm và nâng lên `RESTRICTED` ở phiên bản 11. Không được để kết quả từ phiên bản 10 hạ nhãn ở phiên bản mới.

Có thể dùng **optimistic concurrency**:

```sql
UPDATE document_records
SET classification = :new_classification,
    label_policy_version = :new_policy_version,
    label_reason_code = :reason_code,
    record_version = record_version + 1,
    updated_at = now()
WHERE id = :record_id
  AND record_version = :expected_version;
```

Nếu không cập nhật hàng nào vì `record_version` đã đổi, phải **đọc lại trạng thái hiện hành, phân loại lại và qua kiểm soát thẩm quyền**. Đoạn SQL không có bước xét quyền/hạ nhãn; các bước đó là trách nhiệm bắt buộc của dịch vụ hoặc quy trình có thẩm quyền.

## 11. Gắn nhãn trên record không đồng nghĩa được phép giữ mọi trường

Giả sử một đơn hàng có record-level label `CONFIDENTIAL` và category `PERSONAL`. Nó vẫn có thể chứa trường **không cần thiết** cho một consumer. Nhãn cho biết mức bảo vệ; **data minimization** quyết định tập dữ liệu có nên được thu, lưu hoặc gửi hay không.

| Mục đích | Tập dữ liệu cần xem xét | Thiết kế ít dữ liệu hơn |
| --- | --- | --- |
| Tạo vận đơn | Mã đơn, tên/địa chỉ hoặc liên hệ thật sự cần cho giao hàng. | DTO chỉ chứa trường giao nhận cần thiết. |
| Đồng bộ trạng thái đơn | Mã đơn, trạng thái, thời điểm và event ID nếu cần. | Không phát toàn bộ địa chỉ hoặc điện thoại lên event chung. |
| Báo cáo số đơn theo ngày | Ngày, số lượng và phân nhóm phù hợp. | Tổng hợp; kiểm tra nhóm nhỏ và rủi ro suy luận. |
| Chẩn đoán lỗi | Mã tương quan, lỗi và độ trễ. | Không ghi request body, secret hoặc thông tin người nhận đầy đủ. |
| Kiểm thử | Giá trị sinh giả phản ánh trường hợp biên. | Không sao chép record production theo mặc định. |
| Chứng từ/đối soát | Tập trường theo nghĩa vụ hoặc mục đích hợp lệ. | Lưu riêng và hạn chế dùng lại cho mục đích khác. |

**Một record có thể phục vụ nhiều mục đích**, nhưng mỗi luồng phải có đánh giá riêng về cơ sở/điều kiện xử lý, dữ liệu cần thiết, bên nhận và retention. Trường `purpose_tags` trong record là metadata điều phối, không thay thế hồ sơ giải trình hay yêu cầu minh bạch theo pháp luật áp dụng.

## 12. Lan truyền record label sang event, cache, index và bản sao

Bản ghi có thể rời database nguồn qua API, CDC, message broker, data warehouse, file export hoặc backup. Nhãn chỉ có tác dụng nếu **nơi nhận hiểu và thực thi chính sách phù hợp**.

```mermaid
flowchart LR
    S[("Record nguồn + label")] --> A["Service/ABAC"]
    A --> API["API response theo mục đích"]
    S --> O["Outbox / CDC event"]
    O --> Q["Broker / DLQ"]
    Q --> W[("Warehouse dẫn xuất")]
    S --> C[("Cache / search index")]
    S --> B[("Backup / snapshot")]
    A --> X["Export được duyệt"]
    X --> P["Đối tác / người nhận"]
```

### Những nguyên tắc lan truyền

**Một là, giữ nguồn gốc:** event và dataset dẫn xuất cần có ID hoặc lineage để biết dữ liệu đến từ record nào, phiên bản nào và chính sách nào.

**Hai là, không giả định bản sao “an toàn hơn”:** một message chỉ chứa `order_id` vẫn có thể liên kết đến cá nhân; warehouse gom nhiều nguồn có thể **tăng** nguy cơ suy luận.

**Ba là, truyền metadata theo nhu cầu:** có thể kèm nhãn và version trong event envelope, hoặc quản lý qua registry/metadata store. Không cần gửi toàn bộ policy, PII hoặc lý do chi tiết chứa nội dung nhạy cảm đến mọi consumer.

**Bốn là, áp dụng policy ở đích:** nếu event gắn `CONFIDENTIAL` nhưng topic cho mọi đội đọc, nhãn không bảo vệ nội dung. Consumer cần kiểm tra quyền, phạm vi và cách xử lý.

**Năm là, cập nhật khi record đổi nhãn/quyền:** invalidate cache, reindex, cập nhật dataset dẫn xuất và theo dõi event bị chậm hoặc trong DLQ. Không bảo đảm nhãn trên message bất biến còn phù hợp mãi khi nguồn đổi.

### Event envelope minh họa

```json
{
  "event_id": "evt_92a",
  "source_record_id": "doc_8f21",
  "source_record_version": 12,
  "event_type": "document_reviewed",
  "classification": "CONFIDENTIAL",
  "data_categories": ["PERSONAL", "CONTRACTUAL"],
  "label_policy_version": 4,
  "payload": {
    "document_ref": "doc_8f21",
    "review_status": "APPROVED"
  }
}
```

Ví dụ không chứa nội dung hợp đồng. Trên thực tế cần cân nhắc liệu consumer có cần `document_ref` và category không; nếu không, giảm tiếp payload. Các consumer không nên **tin tuyệt đối nhãn do một nguồn không đáng tin khai báo**; phải xác minh nguồn sự kiện và chính sách xử lý tương ứng.

### Backup là trường hợp đặc biệt

Backup chứa snapshot record cùng nhãn ở **thời điểm sao lưu**. Sau khi record bị xóa hoặc hạ/nâng nhãn, snapshot cũ không tự thay đổi. Khi restore, phải đối chiếu lại trạng thái hiện hành, áp dụng các thay đổi quyền/xóa hợp lệ sau snapshot và ngăn đưa dữ liệu cũ trở lại phục vụ trái chính sách.

## 13. Khi join, aggregate hoặc chuyển đổi record thì chọn nhãn nào?

Nhãn không nhất thiết được sao chép nguyên xi sang mọi bản dẫn xuất. Cần có **chính sách suy diễn nhãn** theo nội dung thực, khả năng liên kết và mục đích.

| Phép xử lý | Ví dụ | Quy tắc thận trọng |
| --- | --- | --- |
| Copy nguyên record | Sao chép tài liệu hợp đồng qua kho mới. | Giữ các yêu cầu bảo vệ tương ứng, kiểm tra bên nhận/quyền/retention. |
| Projection trường | Chỉ chọn `order_id` và trạng thái. | Đánh giá liệu định danh vẫn có thể liên kết với cá nhân; không tự thành Public. |
| Join hai nguồn | Đơn hàng kết hợp hồ sơ và dữ liệu tài chính. | Xét nguy cơ **tăng** độ nhạy cảm và mục đích sử dụng. |
| Aggregate | Tổng số đơn theo tháng. | Xem khả năng tái nhận diện, nhóm nhỏ và dữ liệu suy luận. |
| Redact | Tạo bản PDF đã thực sự loại thông tin. | Chỉ hạ nhãn bản **đầu ra** sau xác minh; bản nguồn giữ nhãn riêng. |
| Pseudonymize/tokenize | Thay tên bằng mã nội bộ. | Còn khả năng truy ngược/liên kết thì vẫn cần kiểm soát. |
| Export cho đối tác | Trích bộ trường theo hợp đồng. | Tạo asset/bản xuất riêng, gắn nhãn và ghi người nhận, vòng đời. |
| Merge bản ghi | Hợp nhất hai hồ sơ khách. | Gộp các loại dữ liệu và điều kiện xử lý; review nhãn, lineage và quyền. |

Có thể dùng nguyên tắc **kế thừa mức bảo vệ ít nhất bằng mức nghiêm ngặt nhất của đầu vào** làm **điểm xuất phát thận trọng cho bản sao giữ nguyên nội dung**. Nhưng đây **không phải phép tính đúng trong mọi tình huống**: bản dẫn xuất đã loại dữ liệu, dữ liệu tổng hợp hoặc dữ liệu kết hợp phải được đánh giá trên **nội dung và nguy cơ thực tế**. Không đơn giản lấy `MAX(label)` rồi coi đó là quyết định pháp lý cuối cùng.

## 14. Thiết kế retention và xóa ở cấp record

Với tài sản mà mỗi record có mốc thời hạn khác nhau, metadata vòng đời giúp thực thi chính sách **đúng bản ghi**, nhưng cần tách khỏi level phân loại.

Ví dụ:

| Record | Mục đích và trạng thái | Quy tắc vòng đời cần xác định |
| --- | --- | --- |
| Hợp đồng đang hiệu lực | Thực hiện thỏa thuận, xử lý liên quan. | Giữ theo nghĩa vụ/mục đích, mốc bắt đầu thích hợp. |
| Hồ sơ đã hết nhu cầu hỗ trợ | Không còn tác vụ hỗ trợ hợp lệ. | Xóa/rút gọn dữ liệu hỗ trợ dư thừa theo chính sách. |
| Chứng từ kế toán cần lưu | Nghĩa vụ lưu có căn cứ. | Hạn chế mục đích và quyền, giữ đúng phần cần thiết. |
| Bản nháp tạm | Soạn/duyệt tài liệu. | Hết hạn nhanh hơn bản chính thức nếu không còn mục đích. |
| Bản export dùng một lần | Chia sẻ đã duyệt cho mục đích cụ thể. | TTL/thu hồi ở phạm vi kiểm soát và xử lý bản lưu ở bên nhận. |

**Không chọn thời hạn lưu chỉ từ nhãn `CONFIDENTIAL`.** Hai record cùng độ nhạy cảm nhưng phục vụ nghĩa vụ khác nhau có thể có thời hạn khác nhau. Record bị đặt `LEGAL_HOLD` cũng cần **lý do, thẩm quyền, phạm vi và quy trình gỡ giữ hợp lệ**, không phải cờ mà mọi người có thể tự bật để giữ dữ liệu vô thời hạn.

Khi hết hạn:

1. Xác minh mục đích, nghĩa vụ, trạng thái đang tranh chấp và ngoại lệ áp dụng.
2. Lựa chọn xóa, rút gọn, ẩn danh thực sự hoặc hạn chế sử dụng theo chính sách.
3. Theo lineage, xử lý cache, index, event/dataset, export và bên nhận trong phạm vi có thể.
4. Với backup bất biến, thực thi thời hạn và quy trình reapply trạng thái xóa sau restore.
5. Lưu bằng chứng **tối thiểu** về việc xử lý, không sao chép nội dung đã xóa vào audit log.

## 15. Multi-tenant, quyền sở hữu và điều kiện “need to know”

Record-level label không thay thế **tenant isolation**. Cùng một record có thể thuộc tenant A nhưng chứa nhãn `INTERNAL`; nhân viên tenant B không được đọc chỉ vì cũng có quyền nội bộ ở tổ chức của mình.

Thiết kế thường cần đồng thời:

- **Tenant boundary:** tách dữ liệu, kiểm soát session, query, cache key, export và background job.
- **Object ownership:** ai được xem/chỉnh sửa **record cụ thể**? Chủ đơn, người hỗ trợ được phân công hay bộ phận chuyên trách?
- **Classification:** record có độ nhạy cảm và handling flags nào?
- **Purpose and action:** người gọi cần đọc trường gì để hoàn thành nhiệm vụ nào, hay đang muốn tải toàn bộ bản gốc?
- **Time and lifecycle:** record đang chờ review, đã công bố, hết hạn hoặc đã bị hạn chế sử dụng?

**Một câu lệnh `WHERE classification = 'PUBLIC'` không phải giấy phép để bỏ điều kiện tenant hoặc quyền sở hữu.** Tương tự, chỉ thêm `tenant_id` vào WHERE không chứng minh một nhân viên được xem hồ sơ tài chính của mọi người trong cùng tenant.

Với hệ thống nhiều tenant, test quan trọng gồm truy cập chéo tenant, thay tenant trong request, job background không đặt context, cache dùng chung key, export không ràng buộc phạm vi và restore từ backup sang môi trường khác.

## 16. Kiểm toán, đánh giá sai lệch và thay đổi taxonomy

Nhãn bị lỗi thời khi schema, luồng dữ liệu hoặc mục đích thay đổi. Một số tín hiệu cần đánh giá lại:

| Tín hiệu | Ví dụ | Hành động |
| --- | --- | --- |
| Schema thay đổi | Thêm trường `bank_account` trong record profile. | Tính lại nhãn và quyền trước khi trường mới được phục vụ. |
| Nội dung tự do thay đổi | Ticket có file đính kèm chứa ID hoặc số tài khoản. | Scan/review lại; ngăn truy cập bằng quyền cũ nếu cần. |
| Thêm người nhận | Xuất record sang BI hoặc nhà cung cấp. | Review purpose, projection, nhãn và retention ở đích. |
| Đổi mục đích | Dữ liệu giao hàng được dùng thêm cho marketing. | Đánh giá điều kiện xử lý mới; không coi nhãn cũ là chấp thuận. |
| Thay policy version | Taxonomy mở thêm nhóm dữ liệu nhạy cảm. | Lập kế hoạch relabel/migration và theo dõi độ bao phủ. |
| Công bố/hủy công bố | Tài liệu chuyển trạng thái published/retired. | Kiểm tra quyền công bố và bản sao CDN/cache. |
| Xóa/sửa dữ liệu cá nhân | Record đổi nội dung, bị rút phạm vi sử dụng. | Cập nhật nhãn và lan truyền xóa/quyền tới bản sao. |

### Audit cần đủ để chứng minh quyết định, không nhân bản PII

Một bản ghi thay đổi nhãn có thể gồm:

```json
{
  "record_ref": "doc_8f21",
  "previous_classification": "CONFIDENTIAL",
  "new_classification": "RESTRICTED",
  "reason_code": "NEW_SENSITIVE_ATTACHMENT",
  "policy_version": 5,
  "actor_role": "data_steward",
  "decision_ref": "review_62d1",
  "changed_at": "2026-11-30T07:00:00Z"
}
```

Không đưa toàn bộ ảnh giấy tờ hoặc văn bản hợp đồng vào audit log để giải thích vì sao đổi nhãn. Nếu cần bằng chứng review, dùng tham chiếu tới bản kiểm tra có kiểm soát truy cập và retention riêng.

### Tránh các trạng thái không nhất quán

- Record bị xóa nhưng index vẫn hiển thị snippet và nhãn cũ.
- Nội dung đã chuyển sang `RESTRICTED`, còn cache/API vẫn trả theo policy `INTERNAL`.
- Một worker xử lý nhãn theo `policy_version=3` ghi đè review đã phê duyệt ở version 5.
- Khi nhập dữ liệu từ nguồn ngoài, nhãn người gửi được coi ngay là nhãn nội bộ đã xác minh.
- Một bản export được tạo trước khi hạ/cấm chia sẻ vẫn còn link tải công khai.

Hãy ghi **source-of-truth cho label**, trạng thái đồng bộ, độ trễ được phép và quy trình reconcile; không chỉ thêm cột nhãn rồi cho rằng mọi downstream đã tuân thủ.

## 17. Kiểm thử thực thi policy theo record

Chất lượng của record labeling phải được kiểm thử **tại nơi thực thi**, không chỉ ở unit test của hàm phân loại.

| Trường hợp kiểm thử | Kết quả cần xác nhận |
| --- | --- |
| Record chưa có đủ dữ liệu phân loại | Mặc định không bị xuất công khai; có trạng thái chờ review. |
| Người dùng sửa request thành `classification=PUBLIC` | Server không tin nhãn client; kiểm tra thẩm quyền và nội dung. |
| Record `CONFIDENTIAL` trong cùng tenant | Chỉ người có quyền với record và hành động được phép truy cập. |
| Record cùng nhãn nhưng khác tenant | Không đọc được dữ liệu cross-tenant qua API, query, cache và export. |
| Record được thêm attachment nhạy cảm | Nhãn/quyền được cập nhật trước khi tiếp tục chia sẻ. |
| Job phân loại cũ gửi kết quả muộn | Không được hạ nhãn record mới; xử lý version conflict. |
| DTO export cho báo cáo | Chỉ có field cần, có nhãn/metadata đích phù hợp; không lộ PII qua log. |
| Record bị xóa hoặc hạn chế dùng | Cache, index, dataset và bản dẫn xuất được xử lý theo thiết kế. |
| Restore backup có nhãn cũ | Áp dụng lại trạng thái phân loại và xóa/thay đổi quyền sau điểm sao lưu. |
| Dữ liệu tổng hợp hoặc pseudonymized | Không tự gắn Public nếu còn khả năng tái nhận diện. |
| Tài khoản hỗ trợ tải bản gốc | Phải kiểm tra quyền action riêng, không dựa vào quyền xem tóm tắt. |
| Đổi taxonomy/policy version | Có kế hoạch relabel, kiểm tra độ bao phủ và cơ chế xử lý record chưa đánh giá. |

**Test dữ liệu âm tính (negative tests)** rất quan trọng: policy chỉ có giá trị khi các trường hợp **không được phép** thật sự bị từ chối. Với dữ liệu thực, tránh tạo fixture chứa thông tin cá nhân; dùng record giả có cùng cấu trúc và trường hợp biên.

## 18. Theo dõi vận hành và hiệu quả record-level labeling

Một số chỉ số nên theo dõi theo tài sản, chủ sở hữu và mức ảnh hưởng:

| Chỉ số | Mục đích | Lưu ý |
| --- | --- | --- |
| **Tỷ lệ record có nhãn hợp lệ** | Phát hiện hàng không phân loại/nhãn ngoài taxonomy. | “Có nhãn” chưa chứng minh nhãn đúng. |
| **Tỷ lệ record đang chờ review** | Đánh giá tồn đọng và nguy cơ tiếp cận trước phê duyệt. | Cần phân theo độ nhạy cảm và tuổi tồn đọng. |
| **Độ trễ relabel sau đổi nội dung** | Phát hiện cửa sổ chính sách cũ còn áp dụng. | Ưu tiên đóng cửa sổ không bảo vệ trước. |
| **Số lần hạ nhãn không có bằng chứng** | Kiểm soát declassification không hợp lệ. | Mục tiêu là không cho phép hạ ngoài quy trình. |
| **Drift giữa source và downstream** | Đo cache/index/event còn nhãn cũ hoặc thiếu quyền. | Có thể cần đối soát với data map và version. |
| **Số policy denials theo nguyên nhân** | Phát hiện truy cập sai tenant, sai purpose hoặc nhãn. | Không log PII hay toàn bộ nội dung record khi từ chối. |
| **Tỷ lệ export dùng projection** | Theo dõi mức giảm dữ liệu chia sẻ. | Không chỉ đếm số field; xét mục đích thật sự. |
| **Xử lý xóa đúng hạn theo record** | Đánh giá vòng đời và bản sao. | Phải xét ngoại lệ giữ hợp lệ và giới hạn backup. |

Không cần đặt một mục tiêu phần trăm giống nhau cho mọi hệ thống. Một tập dữ liệu rất nhạy cảm với ít record chưa review có thể cần ưu tiên hơn kho dữ liệu lớn với nhiều record công khai đã duyệt.

## 19. Tình huống thực hành: hồ sơ hỗ trợ đa tenant

**Bối cảnh:** nền tảng phục vụ hai khách hàng tổ chức (tenant A và B). Mỗi ticket hỗ trợ có `ticket_id`, `tenant_id`, `subject`, `body`, `attachments`, `assigned_agent`, `status` và `created_at`. Hệ thống hiện gắn toàn bộ bảng `tickets` là `INTERNAL`, cho phép mọi nhân viên hỗ trợ xem và export, sau đó đồng bộ full record sang kho phân tích.

Có bốn bản ghi:

1. **T1, tenant A:** hỏi cách dùng sản phẩm, không có attachment.
2. **T2, tenant A:** chứa ảnh chứng từ có địa chỉ và tài khoản ngân hàng.
3. **T3, tenant B:** hỏi về lỗi giao diện, có log kỹ thuật đã được lọc.
4. **T4, tenant B:** gồm nội dung hợp đồng chưa công bố, đang chờ xác minh độ nhạy cảm.

### Nhiệm vụ

1. Đề xuất taxonomy phân biệt **classification**, **data category**, **tenant** và **review state** cho từng ticket.
2. Thiết kế record metadata tối thiểu, giải thích nhãn nào có thể tự động gán và nhãn nào phải review.
3. Mô tả điều kiện để một nhân viên tenant A được xem T1/T2 nhưng không được xem T3/T4; trong cùng tenant, ai được tải attachment nhạy cảm?
4. Thiết kế event thông báo trạng thái ticket tối thiểu và dataset phân tích số ticket theo ngày không tự động gửi `body`/attachment.
5. Đề xuất luồng cập nhật nhãn khi khách thêm tệp nhạy cảm và cách ngăn kết quả phân loại cũ hạ nhãn.
6. Xác định cách xử lý index, cache, bản export và backup khi ticket thay đổi quyền hoặc hết hạn.
7. Nêu bốn negative tests và ba chỉ số vận hành quan trọng.

### Hướng giải tham khảo

| Ticket | Nhãn ứng viên | Điều cần xác minh |
| --- | --- | --- |
| **T1** | `INTERNAL`, category hỗ trợ cơ bản, tenant A | Nội dung tự do có thực sự không chứa PII ngoài dự kiến không; quyền nhân viên theo ticket. |
| **T2** | `CONFIDENTIAL` hoặc `RESTRICTED` tùy policy, tags `PERSONAL`, `FINANCIAL`, tenant A | Review ảnh/attachment; giới hạn người xem, tải, chia sẻ; không ghi bản ảnh vào log. |
| **T3** | `INTERNAL` hoặc mức phù hợp, tenant B | Log đã được lọc đến mức nào; quyền không lan sang tenant A. |
| **T4** | `UNCLASSIFIED_PENDING` cùng mức bảo vệ tạm thời chặt, tenant B | Không công bố hoặc chia sẻ rộng trước review; hợp đồng có dữ liệu nhạy cảm nào? |

- **Tenant separation** phải được kiểm tra độc lập với nhãn. Nhân viên tenant A không được đọc ticket tenant B chỉ vì cùng mức `INTERNAL`.
- **Attachment T2** không được trả về chỉ nhờ quyền xem danh sách ticket. Hành động download cần quyền và điều kiện riêng.
- **Event trạng thái** có thể chỉ chứa `ticket_id`, `status`, thời điểm và version/ID chống trùng nếu consumer cần; không phát nội dung body hoặc attachment tới mọi subscriber.
- **Phân tích số ticket** có thể dùng thống kê theo ngày/kênh đã được duyệt và đánh giá các nhóm nhỏ, thay vì copy toàn bộ nội dung hỗ trợ.
- **Tăng nhãn** ngay khi thêm file nhạy cảm; kết quả worker chạy với version cũ bị từ chối. Cache/index phải phản ánh quyền mới.
- **Retention và xóa** theo mục đích, nghĩa vụ và copy register; sau restore cần áp dụng lại xóa, nhãn và thay đổi quyền theo nguồn tin cậy.
- Negative tests gồm cross-tenant, client tự gán `PUBLIC`, đọc attachment trái quyền và worker cũ ghi đè nhãn. Chỉ số có thể là pending review, độ trễ relabel và số drift downstream.

### Câu hỏi tư duy nâng cao

Nếu ticket T2 được tạo thành **bài hướng dẫn chung không còn dữ liệu cá nhân**, có thể gắn bản hướng dẫn `PUBLIC` hay không? Câu trả lời phụ thuộc **quy trình biến đổi nội dung, quyền công bố, kiểm tra khả năng liên kết/tái nhận diện và phê duyệt phiên bản đầu ra**. Không được hạ nhãn T2 hoặc cho tải tài liệu gốc chỉ vì bản dẫn xuất đã được duyệt công khai.

## 20. Checklist triển khai label trên record

- [ ] Đã xác định **record boundary**, ID ổn định và nguồn tạo/sửa nội dung.
- [ ] Phân biệt classification level, data categories, tenant/owner, purpose và retention.
- [ ] Có taxonomy nhãn và chính sách xử lý record chưa phân loại, xung đột hoặc không quét được.
- [ ] Nhãn được lấy từ quy tắc/nguồn tin cậy; không nhận `PUBLIC` do client tự gán.
- [ ] Record mới được lưu cùng metadata với trạng thái nhất quán; không có cửa sổ truy cập sai trước phân loại.
- [ ] Quy tắc **nâng mức/hạ mức** có quyền, lý do và bằng chứng; thay đổi nội dung kích hoạt review nhãn.
- [ ] Kiểm soát truy cập kết hợp **tenant, subject, action, purpose, classification và quyền record cụ thể**.
- [ ] API và export dùng projection/field allowlist; gắn nhãn không thay thế minimization.
- [ ] Cache, index, queue/DLQ, warehouse, log, backup và đối tác có cơ chế bảo vệ/bản sao phù hợp.
- [ ] Nhãn bản dẫn xuất được xét theo nội dung mới; không mặc nhiên bỏ nhãn khi token hóa, tổng hợp hoặc che dữ liệu.
- [ ] Retention và xóa theo record/mục đích và nghĩa vụ; xử lý thay đổi quyền/xóa sau restore.
- [ ] Có chống ghi đè nhãn do worker chậm, version cũ hoặc stale cache.
- [ ] Audit lưu metadata quyết định tối thiểu, không chép payload cá nhân/bí mật vào log.
- [ ] Có negative tests cho cross-tenant, download trái quyền, hạ nhãn sai và truy cập qua đường phụ.
- [ ] Có owner, KPI, quy trình xử lý drift và lịch review khi schema/policy/mục đích đổi.

**Kết luận:** Label trên record giúp phân biệt chính xác **từng bản ghi** trong một tập dữ liệu có độ nhạy cảm, chủ sở hữu, mục đích và vòng đời khác nhau. Nhưng giá trị bảo vệ chỉ xuất hiện khi nhãn được **xác định đáng tin cậy, thay đổi có kiểm soát và được các hệ thống đọc, xuất, đồng bộ, lưu và xóa sử dụng để thực thi policy**. Kết hợp record-level labeling với data inventory, data map, phân quyền, minimization và retention giúp kiểm soát dữ liệu xuyên suốt thay vì chỉ gắn một chuỗi nhãn trên database.

