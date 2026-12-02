# Override approval: phê duyệt ghi đè nhãn phân loại dữ liệu

**Override approval** là quy trình **xem xét và phê duyệt một yêu cầu thay đổi quyết định phân loại hoặc cách xử lý dữ liệu so với kết quả/quy tắc đang có hiệu lực**. Trong **phân loại thủ công (manual classification)**, quy trình này đặc biệt quan trọng khi người dùng muốn **sửa nhãn do công cụ tự động gắn**, thay đổi mức nhạy cảm vì ngữ cảnh mới hoặc xin ngoại lệ có kiểm soát để hoàn thành một công việc hợp lệ.

Bài thuộc chương **Phân loại thủ công** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module hướng tới thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ **kiểm kê, gắn nhãn nhạy cảm, giới hạn mục đích/chia sẻ**, cho đến **masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử**. Một override được phê duyệt phải tiếp tục tuân thủ tất cả các nguyên tắc đó, chứ không phải “giấy phép” bỏ qua kiểm soát.

**Mục tiêu học tập:** Sau bài này, người học có thể phân biệt override nhãn với ngoại lệ chính sách, xác định ai được yêu cầu/duyệt, thiết kế bằng chứng và phạm vi hiệu lực, triển khai kiểm soát kỹ thuật có audit, xử lý thu hồi/hết hạn, và kiểm thử các tình huống nâng nhãn, hạ nhãn, false positive hoặc dữ liệu đã được chia sẻ.

> **Quy ước:** Các nhãn `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` và tên vai trò dưới đây là **mô hình minh họa**. Tổ chức phải dùng taxonomy, quy trình phê duyệt và yêu cầu pháp luật/hợp đồng thực sự áp dụng. Việc có một nút “Approve” trên giao diện không tự tạo quyền chia sẻ hay cơ sở pháp lý để xử lý dữ liệu.

## 1. Override là gì và khác thao tác chỉnh nhãn bình thường ở đâu?

Một **nhãn phân loại** mô tả cách tổ chức đánh giá mức nhạy cảm của dữ liệu. Nhãn có thể được gắn từ schema, quy tắc DLP, mô hình phân loại, data owner hoặc một reviewer được ủy quyền.

**Override** xuất hiện khi có sự bất đồng hoặc một thay đổi cần quyết định có trách nhiệm, chẳng hạn:

- Công cụ gắn `RESTRICTED` cho tài liệu đào tạo chứa số tài khoản giả; reviewer muốn điều chỉnh kết quả.
- Bộ phận nghiệp vụ phát hiện một file `INTERNAL` thực tế chứa hợp đồng chưa công bố; yêu cầu nâng lên `CONFIDENTIAL`.
- Một bản báo cáo từ nguồn nhạy cảm đã được tổng hợp và redaction để xuất bản; data owner muốn xét **bản dẫn xuất** là `PUBLIC`, không đổi nhãn bản gốc.
- Người phụ trách hợp đồng đề xuất cho phép đối tác xem **một bản xuất rút gọn** thay vì toàn bộ file đang mang nhãn hạn chế.
- Chính sách phân loại đổi, cần xem lại nhãn đã từng được phê duyệt thủ công theo quy tắc cũ.

Một thay đổi từ `RESTRICTED` xuống `INTERNAL` có thể làm rộng tập người xem, nên cần chứng minh dữ liệu thật sự đáp ứng điều kiện hạ nhãn. Ngược lại, **nâng nhãn** khi phát hiện dữ liệu nhạy cảm cần được áp dụng nhanh; không nên trì hoãn biện pháp bảo vệ cần thiết chỉ vì chưa xong thủ tục hành chính.

### Override không đồng nghĩa “đổi một giá trị trong database”

Nếu một công cụ ghi `classification='PUBLIC'` rồi API bắt đầu công bố file, hệ thống đã đồng thời thực hiện **thay đổi nhãn** và **thay đổi khả năng truy cập**. Đây là hai quyết định có liên quan nhưng phải được xét rõ ràng.

Một approval đúng phải trả lời:

1. **Đối tượng nào** được thay đổi: file gốc, phiên bản cụ thể, record, trường hay bản xuất?
2. **Từ nhãn nào sang nhãn nào**, căn cứ vào bằng chứng nào?
3. **Ai được yêu cầu, ai được phê duyệt, ai thực thi**?
4. **Quyền truy cập/chia sẻ** có thay đổi không và phải được kiểm tra riêng thế nào?
5. **Khi nào quyết định bắt đầu và hết hiệu lực**, hoặc khi nào cần đánh giá lại?
6. **Các bản sao/dẫn xuất** nào cần cập nhật hoặc hạn chế?

## 2. Ba loại quyết định dễ bị nhầm lẫn

Một hệ thống phê duyệt có thể xử lý ba yêu cầu nhìn bề ngoài giống nhau nhưng **ý nghĩa bảo mật khác nhau**.

| Loại | Câu hỏi thực tế | Kết quả hợp lý | Không được suy ra |
| --- | --- | --- | --- |
| **Classification override** | Nhãn hiện hành có phản ánh đúng nội dung và rủi ro của tài sản không? | Cập nhật nhãn/metadata sau review. | Không tự cho mọi người truy cập hoặc xuất file. |
| **Policy/access exception** | Có thể cho một người, hành động và mục đích cụ thể được phép dù policy mặc định chặn không? | Ngoại lệ có phạm vi và thời hạn. | Không có nghĩa dữ liệu không còn nhạy cảm. |
| **False-positive verdict** | Một tín hiệu tự động có phải báo nhầm đối với lớp dữ liệu đang phát hiện không? | Sửa kết quả detector/đưa về review thích hợp. | Không chứng minh toàn bộ record an toàn hoặc được phép công khai. |

**Ví dụ:** PDF thực sự có thông tin tài chính cá nhân và đã được đối tác xử lý theo điều kiện hợp lệ. Việc được gửi tới **đối tác cụ thể** là quyết định về chia sẻ, **không phải false positive** và cũng không làm file thành `PUBLIC`.

**Ví dụ khác:** DLP cảnh báo số thẻ giả trong một bài học. Nếu reviewer xác minh đó là mẫu tổng hợp, có thể sửa quyết định của bộ phát hiện; nhưng vẫn cần kiểm tra **phần còn lại của tài liệu**, metadata và quyền công bố trước khi hạ nhãn hoặc phát hành.

Nếu phần mềm dùng chung một giao diện “Override”, dữ liệu lưu và policy engine vẫn nên tách **`classification_change`**, **`access_exception`** và **`detector_verdict`**.

## 3. Vì sao cần phê duyệt ghi đè?

Phân loại dữ liệu được dùng để quyết định **ai được xem, trường nào được trả, có được export, ghi log, lưu giữ hoặc đưa vào môi trường test không**. Vì thế, ghi đè sai có thể gây:

| Rủi ro | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Hạ nhãn không có bằng chứng** | File chứa số định danh chuyển từ `RESTRICTED` thành `PUBLIC`. | Dữ liệu có thể bị công bố sai. |
| **Nâng nhãn sai hoặc quá rộng** | Mọi tài liệu giả lập bị khóa vì một regex. | Gián đoạn công việc, backlog review, người dùng tìm đường né kiểm soát. |
| **Ngoại lệ tồn tại quá lâu** | Cho phép export “tạm thời” nhưng không có hạn. | Phạm vi chia sẻ mở rộng âm thầm. |
| **Duyệt sai đối tượng** | Approve file v3 nhưng hệ thống xuất file v4 đã thêm attachment. | Nội dung chưa review bị chia sẻ. |
| **Không cập nhật bản sao** | Source đổi nhãn nhưng search preview vẫn công khai. | Quyền truy cập không nhất quán. |
| **Thiếu bằng chứng** | Người quản trị tự sửa cột, không có lý do hoặc người duyệt. | Không thể giải trình và điều tra sự cố. |
| **Override vượt pháp luật/mục đích** | Đổi nhãn để dùng dữ liệu giao hàng cho marketing. | Nhãn không thể tạo ra căn cứ xử lý mới. |
| **Mất tính toàn vẹn** | File chứng từ bị chỉnh sửa để gỡ dữ liệu rồi ghi đè bản gốc. | Không còn bằng chứng giao dịch chính xác. |

Quy trình tốt phải giảm **khả năng quyết định sai**, hạn chế **phạm vi hậu quả nếu sai** và giúp **khôi phục/thu hồi** quyết định nhanh khi phát hiện vấn đề.

## 4. Những tình huống cần mở yêu cầu override

| Sự kiện kích hoạt | Hướng xử lý | Có cần approve trước khi thay đổi hiệu lực? |
| --- | --- | --- |
| Classifier đánh nhầm dữ liệu giả là PII | Review căn cứ và sửa candidate/verdict. | Tùy rủi ro; hạ quyền bảo vệ cần approval theo chính sách. |
| Phát hiện tài liệu có attachment nhạy cảm | Nâng nhãn, hạn chế truy cập, review nội dung. | Có thể **áp dụng bảo vệ tăng cường ngay**, review sau theo quy trình. |
| Bản công bố đã được kiểm tra/redact | Đề nghị nhãn mới cho **bản dẫn xuất**. | Cần phê duyệt xuất bản và kết quả làm sạch. |
| Nhu cầu chia sẻ cho đối tác mới | Đánh giá mục đích, dữ liệu tối thiểu, nơi nhận. | Thường cần review chia sẻ; không nhất thiết đổi nhãn nguồn. |
| Taxonomy hoặc data policy thay đổi | Rà soát các override cũ theo version. | Cần tái phê duyệt nếu quyền/hành vi thay đổi đáng kể. |
| Có yêu cầu xóa/hạn chế xử lý | Kiểm tra retention, nghĩa vụ và tất cả bản sao. | Không dùng override để chặn quyền hợp lệ của chủ thể dữ liệu. |
| Đổi owner hoặc chuyển tenant | Kiểm tra trách nhiệm và phạm vi truy cập. | Override cũ có thể mất hiệu lực, phải review. |
| Cần truy cập khẩn cấp | Đánh giá **break-glass exception** theo rủi ro. | Có quy trình riêng, kiểm toán và review sau; không tự hạ nhãn. |

Không phải mọi yêu cầu dẫn đến **classification override**. Reviewer phải được phép kết luận: **“Không cần đổi nhãn; hãy tạo bản xuất tối thiểu”**, **“Cần đổi policy”**, **“Thiếu bằng chứng”**, hoặc **“Từ chối yêu cầu”**.

## 5. Phân tách trách nhiệm: ai yêu cầu, ai duyệt, ai thực thi?

Một mô hình **maker–checker / separation of duties** tránh để một cá nhân vừa tự đề xuất vừa tự duyệt quyết định làm giảm bảo vệ quan trọng.

| Vai trò minh họa | Trách nhiệm | Giới hạn cần xét |
| --- | --- | --- |
| **Requester** (người yêu cầu) | Xác định record, nhu cầu, nhãn hiện hành/đề xuất và bằng chứng. | Không tự áp dụng nhãn mới chỉ bằng request. |
| **Data owner** | Xác nhận mục đích, nội dung, nhu cầu nghiệp vụ, rủi ro và thời hạn. | Không mặc nhiên được bỏ qua yêu cầu bảo mật/pháp lý. |
| **Data steward/classification reviewer** | Đối chiếu taxonomy, nguồn, dữ liệu thực và các nhãn liên quan. | Cần quyền phù hợp, không suy đoán từ một tín hiệu. |
| **Security/privacy/compliance reviewer** | Xem tác động khi hạ bảo vệ, chia sẻ dữ liệu cá nhân/nhạy cảm, ngoại lệ và nghĩa vụ áp dụng. | Tham gia theo độ rủi ro và quy trình tổ chức. |
| **Approver được ủy quyền** | Quyết định approve/reject/request changes theo policy. | Không được duyệt ngoài phạm vi được giao. |
| **Policy/label service** | Kiểm tra điều kiện, cập nhật nhãn và thực thi. | Chỉ nhận quyết định đã xác thực, có version và trạng thái phù hợp. |
| **Auditor/operations** | Kiểm tra lịch sử, expiry, lỗi đồng bộ, drift và quyền đặc biệt. | Audit không tự cấp phép xử lý dữ liệu. |

**Không cứng nhắc đòi hai người cho mọi thay đổi nhỏ** nếu chính sách tổ chức cho phép auto-review với rủi ro thấp. Nhưng những quyết định **hạ nhãn, mở chia sẻ ra ngoài, áp dụng hàng loạt hoặc bỏ chặn dữ liệu nhạy cảm** nên có mức kiểm soát tương xứng, tránh self-approval và xung đột lợi ích.

### Phê duyệt theo cấp rủi ro

| Mức thay đổi | Ví dụ | Hướng phê duyệt |
| --- | --- | --- |
| **Tăng bảo vệ** | `INTERNAL → CONFIDENTIAL` khi phát hiện dữ liệu cá nhân. | Có thể bảo vệ tạm thời ngay, review nguồn/owner sau. |
| **Sửa metadata không đổi quyền** | Chỉnh `reason_code` hoặc lỗi hiển thị. | Reviewer có thẩm quyền, audit; không cần làm tê liệt vận hành. |
| **Hạ nhãn** | `RESTRICTED → INTERNAL`. | Có bằng chứng nội dung và review phân loại; approval tách khỏi requester. |
| **Hạ nhãn để công bố** | Bản PDF đã redaction được đề nghị `PUBLIC`. | Cần review nội dung thật và quyền công bố **của phiên bản đầu ra**. |
| **Ngoại lệ chia sẻ** | Export hợp đồng cho một đối tác đã duyệt. | Approval theo người nhận, trường, kênh và thời hạn. |
| **Override hàng loạt** | Hạ hàng nghìn record cùng một rule. | Kiểm thử mẫu, giới hạn phạm vi, duyệt cao hơn và khả năng rollback. |

## 6. Bằng chứng bắt buộc trước khi xét duyệt

Một request thiếu bằng chứng sẽ khiến approver phải dự đoán. Hồ sơ nên chứa **bằng chứng đủ để ra quyết định**, không trích thêm dữ liệu nhạy cảm ra nơi dễ truy cập.

| Thông tin | Câu hỏi | Ví dụ |
| --- | --- | --- |
| `request_id` | Yêu cầu có ID duy nhất? | `ovr_2026_0142` |
| `target_asset_id` | File/record/dataset nào? | `doc_8f21` |
| `target_version` | Nội dung phiên bản nào đang được review? | `record_version=17` |
| `request_kind` | Đổi nhãn, ngoại lệ hay sửa verdict? | `CLASSIFICATION_CHANGE` |
| `current_label` / `proposed_label` | Chuyển từ đâu sang đâu? | `RESTRICTED → CONFIDENTIAL` |
| `purpose` | Mục đích nghiệp vụ cụ thể? | Gửi hợp đồng đã giảm trường cho bên nhận. |
| `justification` | Vì sao nhãn hiện tại không phù hợp? | Phần chứa ID đã được loại trong bản xuất. |
| `evidence_refs` | Bằng chứng kiểm tra ở đâu? | ID kiểm tra bản PDF, ticket review. |
| `impacted_flows` | API/export/cache/warehouse nào bị ảnh hưởng? | `public_docs_endpoint` |
| `requester` / `owner` | Ai đề xuất, ai chịu trách nhiệm? | Vai trò đã xác thực. |
| `review_scope` | Cần duyệt toàn bộ file hay chỉ bản xuất? | `derived_asset_v2` |
| `expiry_or_recheck` | Khi nào phải xem lại? | Khi đổi nội dung hoặc sau thời hạn. |

### Chứng minh nội dung, không chỉ chứng minh chữ ký duyệt

Nếu xin hạ nhãn vì PDF “đã che dữ liệu”, cần chứng minh:

- **Redaction thực** đã loại dữ liệu ở bản đầu ra; không chỉ vẽ shape đen.
- Text layer, ảnh, form, annotation, attachment và metadata liên quan đã được kiểm tra.
- Bản gốc nhạy cảm được giữ đúng quyền, không đổi nhãn theo bản xuất.
- File **sắp xuất bản chính là file đã review** (version/ID/hash khi phù hợp).
- Quyền công bố và mục đích đã được xác nhận.

Với bảng dữ liệu, reviewer có thể yêu cầu **schema, tập field, phép biến đổi và rủi ro tái nhận diện**, thay vì xem toàn bộ hồ sơ từng cá nhân.

## 7. Phạm vi và hiệu lực của một override

Một quyết định được phê duyệt phải được giới hạn bằng **scope**. Càng rộng scope, càng cần thận trọng.

| Chiều phạm vi | Ví dụ giới hạn | Rủi ro nếu thiếu |
| --- | --- | --- |
| **Asset/record** | Chỉ `doc_8f21`. | Áp vào tài liệu khác. |
| **Content version** | `version=17`, hash artifact đã xét. | File đổi nội dung nhưng tiếp tục hưởng override cũ. |
| **Tenant/owner** | Chỉ tenant đã phê duyệt. | Rò sang khách hàng khác. |
| **Field/segment** | Chỉ các trường báo cáo đã chọn. | Consumer nhận nguyên file hoặc cột thừa. |
| **Purpose** | Chỉ đối soát giao dịch. | Dùng tiếp cho quảng cáo hoặc mục đích chưa duyệt. |
| **Action** | Chỉ xem bản rút gọn, không tải bản gốc. | Quyền xem bị dùng thành quyền export. |
| **Recipient/destination** | Một đối tác, endpoint hoặc kênh đã duyệt. | Phát tán sang nhóm khác. |
| **Environment/region** | Production hoặc vùng lưu đã xác minh. | Bản sao sang staging/vùng khác không được kiểm soát. |
| **Time** | Có ngày bắt đầu và hết hiệu lực khi cần. | Ngoại lệ tồn tại vô hạn. |
| **Policy version** | Điều kiện tại phiên bản policy đã xét. | Taxonomy thay đổi nhưng override không được kiểm tra lại. |

**Không phải mọi override đổi nhãn đều cần tự hết hạn đúng ngày**: một bản công bố ổn định có thể giữ nhãn hợp lệ lâu dài. Tuy vậy cần **trigger đánh giá lại** khi file, mục đích, người nhận, luật/policy hoặc quyền công bố đổi. **Ngoại lệ truy cập** thường nên có hạn rõ ràng và hết hiệu lực khi hết nhiệm vụ.

## 8. Vòng đời phê duyệt từ request đến revoke

Một workflow tham khảo:

```mermaid
flowchart TD
    A["Người dùng đề xuất override"] --> B["Kiểm tra nguồn, loại yêu cầu, quyền requester"]
    B --> C["Đóng băng ID/version và phạm vi xét duyệt"]
    C --> D["Kiểm tra lý do, bằng chứng và tác động"]
    D --> E{"Đủ điều kiện và đúng thẩm quyền?"}
    E -- "Chưa đủ" --> F["REQUEST_CHANGES / NEEDS_EVIDENCE"]
    F --> B
    E -- "Không hợp lệ" --> G["REJECTED + lý do"]
    E -- "Đủ" --> H["APPROVED theo cấp rủi ro"]
    H --> I{"Target/version/policy còn hợp lệ?"}
    I -- "Không" --> J["EXPIRED / STALE, cần review lại"]
    I -- "Có" --> K["Apply atomically và audit"]
    K --> L["Đồng bộ policy/cache/index/export"]
    L --> M["Verify kết quả và phạm vi"]
    M --> N["ACTIVE / VERIFIED"]
    N --> O{"Hết hạn, record đổi hoặc phát hiện vấn đề?"}
    O -- "Có" --> P["REVOKE / RECLASSIFY / RECHECK"]
    O -- "Không" --> N
```

Trạng thái nên mô tả **thực tế**, không nhầm:

- `REQUESTED`: người dùng đã đề xuất; chưa được duyệt.
- `NEEDS_EVIDENCE` hoặc `IN_REVIEW`: đang bổ sung hoặc xem xét.
- `APPROVED`: quyết định được ủy quyền; **chưa chắc đã áp dụng ở runtime**.
- `APPLYING`: hệ thống đang thực thi và cập nhật các thành phần liên quan.
- `ACTIVE`/`VERIFIED`: kiểm tra được trạng thái chính sách có hiệu lực.
- `REJECTED`, `STALE`, `EXPIRED`, `REVOKED`: không được sử dụng để hợp thức hóa hành động mới.

Chỉ xem UI báo “Approved” mà bỏ qua sự không nhất quán của DB, API và bản sao là chưa hoàn thành quy trình.

## 9. Kịch bản chuyên sâu: phê duyệt hạ nhãn một bản PDF

**Bối cảnh:** Một tổ chức có hợp đồng PDF `doc_720` ở mức `CONFIDENTIAL`. Đội sản phẩm muốn chia sẻ một phần nội dung làm **mẫu hợp đồng công khai**. Bản nguồn có tên người ký, địa chỉ, giá thương lượng và comment nội bộ.

### Phương án không phù hợp

Đổi nhãn `doc_720` trực tiếp thành `PUBLIC` rồi cho website tải file. Việc này đưa **toàn bộ nội dung nguồn** đến người dùng, kể cả text layer, metadata hoặc phụ lục chưa được xét.

### Phương án đúng phạm vi

1. Giữ `doc_720` với nhãn và retention của hồ sơ gốc.
2. Tạo bản dẫn xuất `doc_720_template_v1` chỉ chứa **điều khoản mẫu cần công bố**.
3. Thực hiện trích xuất hoặc redaction thật, xóa comment/revision/metadata/file nhúng không phù hợp.
4. Kiểm tra nội dung và quyền công bố, bao gồm khả năng liên kết/tái nhận diện.
5. Mở yêu cầu **override/classification review cho bản dẫn xuất** với version và bằng chứng.
6. Data owner và approver có thẩm quyền quyết định `PUBLIC` cho **bản dẫn xuất đã xác minh**.
7. Chỉ xuất bản file/artifact đã xét và kiểm tra API/CDN/cache không phục vụ bản nguồn.
8. Theo dõi review trigger khi bản mẫu đổi hoặc phát hiện dữ liệu còn sót.

| Đối tượng | Nhãn sau review | Mục đích |
| --- | --- | --- |
| Hợp đồng gốc `doc_720` | `CONFIDENTIAL` | Lưu hồ sơ giao dịch/đối soát. |
| Bản nháp redaction | `CONFIDENTIAL` hoặc đang chờ review | Tạo bản chia sẻ; chưa phát hành. |
| `doc_720_template_v1` | `PUBLIC` **sau approval/verification** | Mẫu hợp đồng cho công chúng. |
| Log xử lý và bằng chứng review | Nhãn và retention riêng theo nội dung | Chẩn đoán, accountability; không chứa raw PII mặc định. |

**Kết luận của tình huống:** Không hạ nhãn **record nguồn** chỉ vì một **record dẫn xuất** đã được loại dữ liệu. Approval phải ràng buộc đúng đối tượng và nội dung.

## 10. Kịch bản false positive: DLP gắn nhãn sai tài liệu đào tạo

**Bối cảnh:** DLP phát hiện một chuỗi số trong tài liệu kỹ thuật có mẫu thanh toán giả, đề xuất `RESTRICTED`. File không chứa dữ liệu giao dịch thật theo review và có nguồn test đã được kiểm soát.

Một quy trình hợp lý:

1. Lưu kết quả detector cùng `rule_version`, `target_class`, `record_version` và match reference.
2. Reviewer kiểm tra thông tin **đúng lớp đích**: chuỗi này có thật sự là dữ liệu thanh toán cần bảo vệ không?
3. Nếu đây là false positive, ghi `FALSE_POSITIVE` cho **tín hiệu/phiên bản tương ứng**, không mặc định kết luận toàn bộ file an toàn.
4. Xem có dữ liệu nhạy cảm khác trong file không, có phần ẩn/file nhúng không.
5. Nếu cần đổi effective label, thực hiện **classification review** độc lập theo phạm vi ảnh hưởng.
6. Cập nhật cảnh báo và hệ thống kiểm soát; **không tạo allowlist vĩnh viễn cho mọi file trong thư mục training**.
7. Đưa false positive vào dữ liệu đánh giá rule với metadata tối thiểu, không sao chép file production vào kho huấn luyện tùy ý.

**Phân biệt:** Một file chứa dữ liệu nhạy cảm **thật** nhưng được chia sẻ hợp lệ trong phạm vi phê duyệt là **true positive + policy exception** (nếu có), không phải false positive.

## 11. Mẫu yêu cầu override có thể kiểm tra được

Một request nên dùng schema rõ để ngăn thiếu trường hoặc tự tạo quyền:

```yaml
override_request_id: ovr_2026_0142
request_kind: CLASSIFICATION_CHANGE
target:
  asset_id: doc_720_template_v1
  asset_type: document
  content_version: 3
  tenant_id: tenant_shop
current_classification: CONFIDENTIAL
requested_classification: PUBLIC
purpose: "Công bố mẫu hợp đồng đã loại dữ liệu cá nhân"
reason_code: VERIFIED_PUBLIC_DERIVATIVE
evidence_refs:
  - review_document_structure_203
  - approval_to_publish_118
  - redaction_validation_912
impact:
  fields_removed: "Theo hồ sơ kiểm tra đầu ra"
  recipients: [public_website]
  related_source_asset: doc_720
  source_label_unchanged: true
requested_by: content_editor
data_owner: legal_document_owner
approval_policy: public_release_review
state: REQUESTED
review_triggers:
  - content_version_changed
  - publication_scope_changed
  - policy_version_changed
```

Đây là **mẫu metadata** trong tài liệu học tập. Các chuỗi `requested_by` và `data_owner` phải được giải quyết thành danh tính/vai trò đã xác thực trong thực tế. Không cho client tự điền `state: APPROVED` rồi khiến hệ thống tin rằng request hợp lệ.

### Mẫu quyết định approval

```json
{
  "decision_id": "dec_98aa",
  "override_request_id": "ovr_2026_0142",
  "decision": "APPROVED",
  "approved_target": {
    "asset_id": "doc_720_template_v1",
    "content_version": 3
  },
  "from_classification": "CONFIDENTIAL",
  "to_classification": "PUBLIC",
  "approver_role": "authorized_data_owner_reviewer",
  "policy_version": 7,
  "evidence_refs": [
    "review_document_structure_203",
    "approval_to_publish_118"
  ],
  "applied_state": "NOT_YET_APPLIED"
}
```

`applied_state` giúp tách **chấp thuận** khỏi **áp dụng xong**. Thực tế cần có định danh actor không giả mạo được, thời gian, cơ chế xác nhận thẩm quyền và audit phù hợp. Không nên cho phép chính người yêu cầu tự sửa trường quyết định qua API thông thường.

## 12. Chính sách phê duyệt phải theo rủi ro, không chỉ theo tên nhãn

Một matrix **gợi ý để thiết kế**, cần điều chỉnh theo policy nội bộ:

| Loại yêu cầu | Bằng chứng quan trọng | Thẩm quyền tối thiểu đề xuất | Kiểm soát sau quyết định |
| --- | --- | --- | --- |
| Tăng nhãn khi phát hiện PII | Dữ liệu/nguồn/loại thông tin, tác động. | Service có thể tăng bảo vệ ngay; reviewer xác minh. | Đồng bộ cache/index, cảnh báo nếu quyền cũ còn hiệu lực. |
| Hạ nhãn sau redaction | Bản đầu ra, danh sách thông tin đã loại, phép kiểm tra. | Data owner + review theo tác động bảo mật/quyền riêng tư. | Chỉ phát hành đúng version/artifact. |
| Sửa FP tại match-level | Detector evidence, dữ liệu mẫu và guideline. | Reviewer được ủy quyền. | Không tự hạ nhãn asset nếu còn cảnh báo khác. |
| Ngoại lệ export cho đối tác | Mục đích, contract, trường tối thiểu, bên nhận, hạn. | Data owner và bộ phận được ủy quyền theo rủi ro. | Giới hạn action/destination, audit, tự hết hạn. |
| Override trên hàng nghìn record | Predicate, số bản ghi, phân bố nhãn, mẫu QA, rollback. | Chủ tài sản + người duyệt có phạm vi hàng loạt. | Canary, giới hạn batch, xác minh hậu quả, reconcile. |
| Override khẩn cấp | Tình huống, lý do, người thực hiện, nhiệm vụ và hạn. | Cơ chế break-glass đã thiết kế sẵn, review sau. | Audit bắt buộc, cảnh báo, thu hồi sớm. |

**Thẩm quyền của người phê duyệt** phải được hệ thống kiểm tra dựa trên vai trò, tenant/owner, mức tác động và loại yêu cầu, không dựa vào một danh sách email ghi trong file mà ai cũng sửa được.

## 13. Kiến trúc kỹ thuật cho approval và enforcement

Một thiết kế có thể tách **kho nhãn**, **workflow approval** và **policy enforcement** để tránh phụ thuộc hoàn toàn vào giao diện.

```mermaid
flowchart LR
    U["Requester / Reviewer"] --> W["Approval Workflow API"]
    W --> Q[("Override request + decisions")]
    W --> A["Authorization / SoD checks"]
    A --> W
    W --> E["Label Policy Engine"]
    E --> D[("Record + effective label")]
    E --> O["Outbox / change events"]
    O --> C[("Cache / Search index")]
    O --> X["Export policy gateway"]
    O --> H[("Audit and reconciliation")]
    D --> R["Runtime API / field projection"]
    R --> A
    R --> X
```

### Ranh giới trách nhiệm

- **Workflow API** kiểm tra request hợp lệ, người duyệt, trạng thái, evidence và scope.
- **Authorization/SoD** xác minh ai được approve hay tự yêu cầu; kiểm tra quyền tại **thời điểm quyết định**, không chỉ khi mở màn hình.
- **Policy engine** xác minh điều kiện áp dụng và tính đúng phiên bản; không tin nhãn từ client.
- **Record store** lưu **effective label** có version/audit, đồng bộ nguyên tử với phần dữ liệu liên quan trong phạm vi DB có thể kiểm soát.
- **Outbox/stream** đưa sự kiện đổi nhãn ra downstream đáng tin; consumer phải xác minh nguồn và version.
- **Runtime API/export** tiếp tục kiểm tra action, tenant, purpose, người nhận và các điều kiện khác. **Không coi nhãn Public là bỏ tất cả authorization trong mọi ngữ cảnh**.
- **Reconciliation** phát hiện cache/index/warehouse còn quyết định cũ và theo dõi đến khi xử lý xong.

### Vì sao cần kiểm tra source version?

Giả sử người duyệt kiểm tra `record_version=17`, nhưng sau đó khách tải lên attachment mới làm record lên phiên bản 18 và chứa dữ liệu nhạy cảm. **Approval cho phiên bản 17 không còn đủ** để áp dụng hạ nhãn cho phiên bản 18.

Hệ thống cần so `target.content_version`, `label_policy_version`, `tenant` và **thực trạng nội dung** ngay trước khi áp dụng. Nếu không khớp, chuyển `STALE` và yêu cầu review lại; không tự điều chỉnh version trong request cũ cho khớp.

## 14. Cấu trúc dữ liệu SQL và kiểm tra cạnh tranh cập nhật

Ví dụ PostgreSQL sau mô tả **bảng quản lý yêu cầu**; chưa phải hệ thống phê duyệt đầy đủ và không bao gồm mọi luật kinh doanh.

```sql
CREATE TABLE classification_override_requests (
    id UUID PRIMARY KEY,
    asset_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    expected_content_version BIGINT NOT NULL,
    from_classification TEXT NOT NULL,
    to_classification TEXT NOT NULL,
    request_kind TEXT NOT NULL
        CHECK (request_kind IN (
            'CLASSIFICATION_CHANGE',
            'ACCESS_EXCEPTION',
            'DETECTOR_VERDICT'
        )),
    reason_code TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    requester_id UUID NOT NULL,
    approver_id UUID,
    policy_version INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'REQUESTED'
        CHECK (status IN (
            'REQUESTED', 'IN_REVIEW', 'NEEDS_EVIDENCE',
            'APPROVED', 'REJECTED', 'APPLYING',
            'ACTIVE', 'STALE', 'EXPIRED', 'REVOKED'
        )),
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at TIMESTAMPTZ
);

CREATE INDEX classification_override_target_idx
    ON classification_override_requests (tenant_id, asset_id, status);
```

Cột `evidence_ref` chỉ dẫn tới bằng chứng trong kho phù hợp, **không lưu trực tiếp ảnh giấy tờ, PAN hoặc nội dung PDF vào bảng request**. Với nhiều bằng chứng, có thể tách bảng con. `request_kind` phải dẫn tới **workflow và kiểm soát riêng**, không dùng một câu lệnh áp nhãn chung cho mọi loại.

### Pseudocode quyết định an toàn

```text
function approveClassificationOverride(requestId, reviewer):
    request = loadRequestForUpdate(requestId)

    require request.kind == CLASSIFICATION_CHANGE
    require request.status in {REQUESTED, IN_REVIEW}
    require reviewer.isAuthenticated
    require reviewer.canApprove(request.tenant, request.toLabel, request.scope)
    require reviewer.id != request.requesterId
    require evidenceIsSufficient(request)
    require changeIsAllowedByApprovedPolicy(request)

    asset = loadAssetForUpdate(request.assetId)
    require asset.tenant == request.tenant
    require asset.contentVersion == request.expectedContentVersion
    require asset.classification == request.fromClassification
    require currentPolicyVersionCompatible(request.policyVersion)

    decision = persistApprovedDecision(request, reviewer)
    applyEffectiveLabel(asset, request.toClassification)
    persistAuditMinimal(decision, asset.version)
    publishSignedChangeEventAfterCommit(decision)
    return APPROVED_AND_APPLYING
```

**Lưu ý:** `publishSignedChangeEventAfterCommit` là ký hiệu ý tưởng cho nguồn sự kiện xác thực; nên dùng **transactional outbox** hoặc cơ chế tương đương nếu cần tránh DB commit thành công nhưng event thất lạc. Một giao dịch DB cũng không thể bảo đảm mọi cache/warehouse cập nhật tức thời; phải có **reconciliation và chính sách bảo vệ khi downstream chưa đồng bộ**.

### Chống ghi đè nhãn mới bằng approval cũ

Một phép cập nhật có điều kiện:

```sql
UPDATE document_records
SET classification = :approved_to_label,
    label_policy_version = :approved_policy_version,
    record_version = record_version + 1,
    updated_at = now()
WHERE id = :asset_id
  AND tenant_id = :authorized_tenant_id
  AND record_version = :expected_record_version
  AND classification = :approved_from_label;
```

Nếu cập nhật **0 hàng**, không tự retry với version mới. Phải xác minh vì record đổi, quyền/nhãn đã đổi hoặc scope không còn hợp lệ; yêu cầu review lại nếu cần. Câu SQL chỉ là **một phần thao tác ghi**, không thay thế kiểm tra approval/authorization, transaction và logging phù hợp.

## 15. Approve không đồng nghĩa đã được phép truy cập

Tình huống: reviewer phê duyệt nhãn `INTERNAL` cho file. Một user trong tenant khác gọi API tải file. Dù nhãn mới là `INTERNAL`, yêu cầu vẫn có thể bị từ chối vì **sai tenant, sai owner hoặc thiếu mục đích**.

Quyết định runtime phải xét nhiều yếu tố:

```text
canAccess =
    authenticatedSubject
    AND authorizedTenant
    AND permittedAction
    AND approvedBusinessPurpose
    AND effectiveClassificationPolicyAllows
    AND objectSpecificPermissionAllows
    AND lifecycleStateAllows
    AND noBlockingLegalOrSecurityRestriction
```

Đây là mô hình logic, không phải một mệnh đề code đầy đủ. Điều kiện thực tế phụ thuộc hệ thống. **Override approval không làm thay đổi một cách mặc định tất cả các điều kiện**; nếu muốn đổi điều kiện nào, phải khai báo và kiểm tra riêng.

### Cấp phép cho mục đích cụ thể: dữ liệu vẫn nhạy cảm

Một ngoại lệ cho phép Finance Team tải **bảng đối soát đã giảm trường** không làm bảng giao dịch nguồn thành Public. Policy có thể cho phép `EXPORT_AGGREGATE` nhưng vẫn chặn `DOWNLOAD_RAW`.

Để đáp ứng minimization, API/export phải tạo **projection/DTO theo mục đích**; không gửi nguyên record rồi giấu cột bằng CSS hoặc thay trạng thái hiển thị ở client.

## 16. Override hàng loạt: cần ngăn tác động lan rộng

Một đề nghị đổi nhãn cho 10.000 tài liệu có thể xuất phát từ false positive của bộ phát hiện. Nhưng bulk override nguy hiểm vì một rule lỗi có thể hạ bảo vệ toàn bộ kho.

Quy trình đề xuất:

1. **Định nghĩa predicate tường minh:** asset type, tenant, source, policy version và khoảng bản ghi, không dùng `WHERE 1=1` tùy ý.
2. **Dry-run:** xuất **số lượng, phân bố nhãn, mục đích và mức rủi ro**, không dump raw PII.
3. **Lấy mẫu nhiều tầng:** kiểm tra record nhiều nguồn/định dạng và các nhóm có hậu quả cao.
4. **Approval theo batch:** người duyệt xem rõ phạm vi, điều kiện và khả năng rollback.
5. **Canary:** áp dụng trên một nhóm nhỏ có kiểm soát, theo dõi quyền và downstream.
6. **Idempotency/version checks:** tránh batch cũ ghi đè record đã thay đổi.
7. **Theo dõi kết quả:** tổng record dự kiến, áp dụng thành công, bị stale, bị từ chối, cần review.
8. **Rollback có kiểm soát:** phục hồi **quy tắc và trạng thái đúng**, không đơn giản gán nhãn cũ cho mọi record vì một số record đã thực sự thay đổi nội dung.

Một report batch có thể chứa:

```json
{
  "batch_id": "batch_6d20",
  "approved_scope_ref": "scope_review_17",
  "target_count": 10000,
  "applied_count": 9820,
  "stale_record_count": 140,
  "rejected_count": 40,
  "verification_state": "PARTIAL",
  "next_action": "REVIEW_STALE_AND_REJECTED"
}
```

Các con số minh họa. Không coi `PARTIAL` là thành công hoàn toàn và không bỏ qua những record bị stale.

## 17. Break-glass: ngoại lệ khẩn cấp không phải hạ nhãn

Khi xử lý sự cố nghiêm trọng, một nhân sự có thể cần truy cập dữ liệu ngoài quyền thông thường, ví dụ để phục hồi dịch vụ hoặc điều tra hành vi lạm dụng. Cơ chế **break-glass** phải được thiết kế riêng với classification override.

| Yếu tố | Yêu cầu đề xuất |
| --- | --- |
| **Trigger** | Sự cố thực sự, lý do và ticket/incident ID. |
| **Danh tính** | Xác thực mạnh, người thực hiện được xác định rõ. |
| **Action/scope** | Quyền tối thiểu cần cho hành động và tài sản cụ thể. |
| **Expiry** | Thời hạn ngắn, tự hết hiệu lực; gia hạn cần quyết định mới. |
| **Audit/alert** | Ghi nhận kịp thời và cảnh báo người phụ trách phù hợp. |
| **Post-review** | Người có thẩm quyền đánh giá sau sự cố, kiểm tra dữ liệu đã truy cập/export. |
| **Revocation** | Thu hồi quyền, session hoặc token có liên quan nếu cần. |
| **Data handling** | Không biến môi trường xử lý khẩn cấp thành nơi giữ bản sao PII vô hạn. |

Nếu không thể chờ approval trước theo quy trình đã định, có thể có cơ chế truy cập khẩn cấp **được thiết kế và ủy quyền từ trước**, kèm review sau. Không cho phép nhân viên tự sửa `classification='PUBLIC'` để vượt bảo vệ rồi “sẽ báo cáo sau”.

## 18. Propagation: quyết định phải đi tới data map và bản sao

Một record có thể xuất hiện ở database, API, cache, index, queue, warehouse, export, log, backup và nhà cung cấp. Khi nhãn hoặc quyền bị thay đổi, cần lập **impact map**:

```mermaid
sequenceDiagram
    participant Reviewer as Approver
    participant WF as Approval Workflow
    participant Store as Source Record Store
    participant Bus as Outbox/Event
    participant Search as Search/Cache
    participant Export as Export Gateway
    participant Audit as Audit/Reconciler
    Reviewer->>WF: Approve đúng asset/version/scope
    WF->>Store: Apply có kiểm tra version và quyền
    Store-->>WF: Commit + trạng thái mới
    WF->>Bus: Publish change event được quản lý
    Bus->>Search: Invalidate/relabel/reindex
    Bus->>Export: Cập nhật policy áp dụng
    Bus->>Audit: Đối soát downstream/receipt
    Audit-->>WF: VERIFIED hoặc DRIFT cần xử lý
```

Không phải mọi bản sao có thể cập nhật ngay:

- **Cache/search:** cần invalidate hoặc reindex; nếu chưa xong, endpoint phải có biện pháp kiểm soát quyền phù hợp.
- **Queue/DLQ:** thông điệp cũ có thể mang nhãn/version cũ; consumer cần xét trạng thái nguồn nếu quyết định phụ thuộc quyền hiện hành.
- **Warehouse/analytics:** dữ liệu dẫn xuất phải được đánh giá theo nội dung, khả năng kết hợp và mục đích; không mặc nhiên thừa hưởng bản hạ nhãn.
- **Export đã tải:** có thể nằm ngoài phạm vi kiểm soát; cần giới hạn thời hạn truy cập, hợp đồng, người nhận và quy trình thu hồi trong khả năng thực tế.
- **Backup/snapshot:** giữ dữ liệu và nhãn theo điểm sao lưu; khi restore phải áp dụng lại thay đổi nhãn, quyền và dữ liệu đã xóa sau snapshot.
- **Log/audit:** không sao chép toàn bộ payload vào log để “theo dõi override”, đồng thời không xóa bằng chứng cần giữ hợp lệ chỉ vì nhãn đổi.

### Quy tắc khi đồng bộ chưa xong

Nếu hạ nhãn được duyệt nhưng search index vẫn có quyền cũ, hậu quả có thể là trì hoãn công bố; nên ghi trạng thái chờ và xử lý. Nếu **nâng nhãn** mà cache vẫn cho tải công khai, hậu quả là lộ dữ liệu; cần ưu tiên **chặn ở điểm phục vụ** ngay và xử lý đồng bộ khẩn cấp.

Đây là lý do không nên coi việc đổi một cột trong database là toàn bộ override approval.

## 19. Thu hồi, hết hạn và phát hiện quyết định đã lỗi thời

Một override có thể hết giá trị do:

- Asset/record đổi nội dung hoặc phiên bản, thêm trường/attachment nhạy cảm.
- Mục đích hoặc người nhận khác với quyết định ban đầu.
- Nhân viên chuyển vai trò, nghỉ việc, hoặc người xét duyệt mất thẩm quyền.
- Taxonomy, policy engine hay nghĩa vụ luật/hợp đồng thay đổi.
- Phát hiện bằng chứng cũ không đúng hoặc scan trước bỏ sót dữ liệu.
- Thời hạn ngoại lệ đã kết thúc hoặc công việc đã hoàn tất.
- Dữ liệu cần được xóa/hạn chế sử dụng theo vòng đời.

**Thu hồi không chỉ là đổi `status=REVOKED`.** Cần vô hiệu hóa hiệu lực ở runtime, refresh session/quyền liên quan, cập nhật cache/index/export, kiểm tra các bản sao và ghi bằng chứng.

Một bảng trạng thái:

| Tình huống | Hành động thích hợp | Điều phải xác minh |
| --- | --- | --- |
| Ngoại lệ hết hạn | Ngừng cho hành động mới, chuyển `EXPIRED`. | API/download token không tiếp tục có hiệu lực. |
| Content version đổi | Đánh dấu `STALE`, yêu cầu review lại. | Không hạ nhãn version mới nhờ approval cũ. |
| Bằng chứng redaction sai | Dừng chia sẻ, đánh giá sự cố và tăng bảo vệ. | Bản đã public, cache và người nhận có được xử lý theo khả năng không? |
| Reviewer không còn quyền | Kiểm tra các quyết định liên quan theo policy. | Không mở rộng hiệu lực ngoài thẩm quyền cũ. |
| Policy đổi | Rà soát override theo mức rủi ro. | Không chấp nhận mọi quyết định cũ như mặc định. |
| Bulk override lỗi | Dừng batch, cách ly nhóm bị ảnh hưởng và review. | Không ghi đè thay đổi hợp lệ diễn ra sau đó. |

## 20. Audit và accountability: lưu đúng bằng chứng, không nhân bản dữ liệu

Để kiểm tra và điều tra quyết định, audit nên ghi:

```json
{
  "audit_event": "classification_override_applied",
  "request_ref": "ovr_2026_0142",
  "target_asset_ref": "doc_720_template_v1",
  "target_content_version": 3,
  "from_label": "CONFIDENTIAL",
  "to_label": "PUBLIC",
  "requester_ref": "user_ref_18",
  "approver_ref": "user_ref_27",
  "decision_ref": "dec_98aa",
  "reason_code": "VERIFIED_PUBLIC_DERIVATIVE",
  "policy_version": 7,
  "outcome": "APPLIED",
  "occurred_at": "2026-11-30T08:00:00Z"
}
```

Mẫu sử dụng ID giả và minh họa nội dung audit. **Không lưu bản hợp đồng, giấy tờ định danh, mật khẩu, token, dữ liệu tài chính thật trong event audit**. Nếu cần bằng chứng, dùng `evidence_ref` trỏ tới kho có phân quyền, thời hạn và chính sách xóa/hạn chế sử dụng riêng.

### Trách nhiệm giải trình gồm cả quyết định bị từ chối

Một approval không được duyệt cũng cần có **mã lý do và trạng thái** đủ để người yêu cầu biết bước tiếp theo, nhưng không gửi nội dung nhạy cảm ra thông báo email/chat. Ví dụ:

- `INSUFFICIENT_EVIDENCE`
- `UNAUTHORIZED_REQUESTER`
- `SCOPE_TOO_BROAD`
- `STALE_CONTENT_VERSION`
- `POLICY_CONFLICT`
- `NOT_A_CLASSIFICATION_CHANGE`

**Không dùng audit log làm hệ thống sao lưu đầy đủ nội dung nhạy cảm**. Tính toàn vẹn, quyền truy cập và retention của audit cũng cần được xác định.

## 21. Tích hợp minimization, lawful basis và retention

Override approval **không phải công cụ cấp lawful basis**, thay đổi nghĩa vụ pháp lý hoặc cho phép giữ dữ liệu vĩnh viễn.

### 21.1. Trước khi cho phép export

Thay vì “đổi nhãn để xuất nguyên tập dữ liệu”, hỏi:

1. Bên nhận cần **mục đích** gì và có điều kiện xử lý/chia sẻ hợp lệ không?
2. Có thể gửi **một số field/record**, báo cáo tổng hợp hoặc bản đã redaction thay thế không?
3. Có cần gửi định danh cá nhân, dữ liệu tài chính hoặc secret gốc không?
4. Có phải cấp thêm quyền truy cập bên thứ ba, tạo vùng lưu/bản sao mới không?
5. Retention và xóa tại người nhận được quản lý như thế nào?

Nếu mục đích chỉ cần **số giao dịch theo ngày**, override cho phép xuất **bảng tổng hợp** có thể phù hợp hơn một quyết định hạ nhãn toàn bộ bảng giao dịch.

### 21.2. Nhãn và thời hạn lưu là hai chiều khác nhau

`CONFIDENTIAL` không đồng nghĩa “giữ 7 năm” hay “xóa ngay”. Một record có thể có mục đích kế toán phải lưu theo nghĩa vụ áp dụng; log lỗi tạm hoặc file export của cùng record có thể có retention khác.

| Tình huống | Nhãn | Quyết định vòng đời |
| --- | --- | --- |
| Hợp đồng nguồn | Confidential theo chính sách | Giữ theo mục đích/nghĩa vụ hồ sơ gốc. |
| Bản mẫu hợp đồng đã làm sạch | Public sau review | Cập nhật/gỡ theo chính sách công bố. |
| File xuất cho đối tác | Theo nội dung và phạm vi nhận | Thời hạn chia sẻ và xử lý bên nhận. |
| Bằng chứng approval | Metadata/audit có phân loại riêng | Giữ đủ để giải trình, không sao chép payload. |
| Cache/CDN | Nội dung bản xuất, version và quyền | Invalidate/gỡ khi thu hồi hoặc thay đổi. |
| Backup | Snapshot theo chính sách | Áp dụng lại nhãn/quyền/xóa sau restore. |

### 21.3. Xử lý dữ liệu đã bị xóa hoặc hạn chế

Không cho phép một approval cũ **khôi phục quyền sử dụng** đối với dữ liệu đã hết căn cứ, đã bị xóa hoặc bị hạn chế. Khi restore backup hoặc replay event, phải kiểm tra trạng thái hiện hành và các điều kiện được áp dụng sau snapshot.

## 22. Kiểm thử quy trình override approval

Kiểm thử phải tập trung **cả chức năng lẫn trường hợp từ chối**. Chỉ kiểm thử “nhấn Approve và thấy nhãn đổi” là chưa đủ.

| Test case | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Requester tự duyệt | Cùng danh tính yêu cầu và approve ở loại rủi ro yêu cầu SoD. | Từ chối, ghi audit. |
| Người duyệt sai tenant | Approver của tenant A duyệt record tenant B. | Từ chối ngay phía server. |
| Client đổi `state=APPROVED` | Payload tự gán trạng thái. | Server không tin; giữ state theo workflow. |
| Content version đổi sau review | File v3 được duyệt nhưng v4 thêm dữ liệu mới. | `STALE`, không hạ nhãn v4. |
| Policy version không còn áp dụng | Taxonomy thay đổi trong thời gian chờ. | Review lại theo quy tắc hiệu lực. |
| Thiếu evidence | Yêu cầu Public không có kiểm tra redaction. | `NEEDS_EVIDENCE` hoặc `REJECTED`. |
| False positive match-level | Một match sai nhưng file có thông tin nhạy cảm khác. | Không tự gắn toàn bộ asset Public. |
| Exception hết hạn | File export vẫn có URL cũ. | Quyền truy cập mới bị chặn; token/cache xử lý. |
| Nâng nhãn khi cache còn cũ | Record đã lên Restricted nhưng preview cũ cho xem. | Không phục vụ trái quyền; có cảnh báo drift. |
| Bulk override gặp record stale | 5% record đã đổi nội dung. | Chỉ xử lý record đúng version, phần stale cần review. |
| Reviewer bị thu hồi quyền | Phê duyệt sau khi vai trò đã đổi. | Từ chối bằng quyền hiện hành. |
| Restore backup cũ | Snapshot còn nhãn thấp hơn và approval đã thu hồi. | Áp dụng lại trạng thái nhãn/quyền và kiểm tra trước mở dịch vụ. |
| Export giảm trường | Chỉ cho phép `SUMMARY_EXPORT`. | Không cho tải bản gốc hoặc các field ngoài danh sách. |
| Trùng lệnh approve/retry | Request bị gửi lại nhiều lần. | Idempotent; không tạo nhiều quyết định xung đột. |
| Evidence log có PII | Exception message chứa file nguồn. | Redact, giới hạn trường, không ghi raw data. |

Dữ liệu test nên dùng **synthetic records** thể hiện đủ nhãn, version và tình huống chồng lấn; không tải hợp đồng, giấy tờ hoặc dữ liệu tài chính thật sang staging theo mặc định.

## 23. KPI và dấu hiệu sai lệch của quy trình

| Chỉ số | Ý nghĩa | Lưu ý khi diễn giải |
| --- | --- | --- |
| **Số request theo loại** | Nhu cầu đổi nhãn, exception và sửa FP. | Không gộp mọi loại thành “false positive”. |
| **Approval/rejection rate** | Phân bố quyết định theo nguồn/đội. | Tỷ lệ approve cao không đồng nghĩa quy trình tốt. |
| **Time to decision** | Thời gian chờ review, ảnh hưởng tới nghiệp vụ. | Theo mức rủi ro và SLA phù hợp. |
| **Self-approval violations** | Phát hiện vi phạm separation of duties. | Cần kiểm tra quyền tại server, không chỉ UI. |
| **Override without evidence** | Độ đầy đủ hồ sơ quyết định. | Cần thống nhất loại bằng chứng bắt buộc theo risk tier. |
| **Expired exception still active** | Ngoại lệ quá hạn nhưng runtime còn cho phép. | Chỉ tiêu ưu tiên cao; cần rà soát tự động. |
| **Stale-version attempts** | Approval bị áp cho dữ liệu đã đổi. | Có thể là tín hiệu latency hoặc race condition. |
| **Downstream label drift** | Cache/index/warehouse khác trạng thái nguồn. | Cần xét hướng nguy hiểm: nhãn cao chưa được thực thi. |
| **Revocation propagation time** | Từ khi thu hồi tới khi các điểm kiểm soát phản ánh. | Quan trọng với export/public content. |
| **Bulk override rollback rate** | Số batch phải dừng/phục hồi. | Phân tích nguyên nhân, không che số liệu. |
| **Overdue review backlog** | Request và record bị giữ chờ quá lâu. | Không tăng quyền tạm thời chỉ để giảm backlog. |

Các metric nên có owner, nguồn dữ liệu, ngưỡng và quy trình phản hồi. **Đếm số request đã Approved** không chứng minh hệ thống đang áp đúng nhãn: phải đo **trạng thái thực thi và kiểm tra hậu quả**.

## 24. Sai lầm thường gặp

**“Data owner muốn Public thì đổi ngay.”** Người sở hữu dữ liệu xác nhận mục đích nhưng vẫn phải đáp ứng phân loại, quyền công bố, điều kiện pháp luật và kiểm tra nội dung thực.

**“Override nhãn cũng là quyền gửi cho đối tác.”** Phân loại và quyền chia sẻ là hai quyết định khác nhau; có thể giữ Confidential và cho một bên được ủy quyền xem đúng phần cần.

**“Chỉ cần approver click là hoàn tất.”** Hệ thống thực tế có thể chưa đồng bộ cache, search index và gateway; phải xác minh trạng thái áp dụng.

**“False positive một match thì cả file là Public.”** File có thể chứa dữ liệu nhạy cảm khác. Verdict phải gắn với lớp và phiên bản phù hợp.

**“Approved thì áp dụng cho mọi phiên bản tương lai.”** Tài liệu mới có thể thêm attachment hoặc trường mới; approval cũ không chứng minh nội dung mới an toàn.

**“Hạ nhãn bằng cách che đen chữ trong PDF.”** Shape đen không chắc loại text layer và metadata. Cần redaction thật và kiểm tra file đầu ra.

**“Mọi override đều phải tồn tại vĩnh viễn để đỡ phiền.”** Ngoại lệ truy cập cần giới hạn thời gian; nhãn lâu dài cũng phải được review khi nội dung/mục đích thay đổi.

**“Người quản trị hệ thống có thể tự duyệt mọi thứ.”** Quyền kỹ thuật không mặc nhiên là quyền quyết định pháp lý/kinh doanh; cần separation of duties và audit.

**“Rollback bằng cách gán lại nhãn cũ cho toàn bộ batch.”** Record có thể đã đổi chính đáng trong lúc batch chạy; rollback cần kiểm tra phiên bản và trạng thái.

**“Thêm PII vào ticket để reviewer tiện kiểm tra.”** Bằng chứng cần đủ nhưng phải tối thiểu; dùng tham chiếu tới kho phân quyền thay vì sao chép dữ liệu nhạy cảm.

## 25. Case study: yêu cầu gỡ chặn tài liệu và xuất dữ liệu đối tác

**Bối cảnh:** Một nền tảng bán hàng có hệ thống tài liệu gồm:

- `contract_original_17.pdf`: hợp đồng gốc có họ tên, địa chỉ và khoản thanh toán; gắn `CONFIDENTIAL`.
- `contract_summary_17.pdf`: bản xuất rút gọn, DLP vẫn cảnh báo vì mẫu số tài khoản giả.
- `invoice_records`: bảng hóa đơn có thể chứa thông tin tài chính, người nhận và chứng từ.
- `analytics_report`: báo cáo tổng doanh thu theo ngày, đã loại mã khách theo dự kiến nhưng chưa kiểm tra nhóm nhỏ.

Nhóm sản phẩm muốn **đổi cả bốn tài sản thành `PUBLIC`** để bộ phận hỗ trợ, đối tác và khách hàng “dễ truy cập”, đề nghị quản trị viên duyệt một batch duy nhất. Một nhà cung cấp còn yêu cầu tải nguyên bảng hóa đơn để đối soát, dù nghiệp vụ chỉ cần mã tham chiếu và số tiền.

### Nhiệm vụ của người học

1. Phân loại từng yêu cầu thành **classification override**, **policy/access exception**, **false-positive verdict** hoặc **thay đổi thiết kế dữ liệu**.
2. Đề xuất ai có quyền yêu cầu, review và approve, và yêu cầu separation of duties ở đâu.
3. Xác định bằng chứng cần thiết để xét `contract_summary_17.pdf` là bản công bố.
4. Thiết kế **scope, version, recipients, purposes và expiry** cho việc xuất dữ liệu đối soát.
5. Nêu các record/bản sao cần đánh giá: source, cache, index, queue, export, backup, test.
6. Nếu một hợp đồng mới xuất hiện khi batch đang chạy, phải làm gì để không áp nhãn cũ sai?
7. Thiết kế ít nhất năm negative tests và ba KPI theo dõi sau triển khai.

### Hướng giải tham khảo

| Tài sản hoặc yêu cầu | Quyết định phù hợp | Giải thích |
| --- | --- | --- |
| Hợp đồng gốc | **Không hạ nhãn** chỉ để thuận tiện. | Có dữ liệu cá nhân và điều khoản giao dịch cần bảo vệ. |
| Bản tóm tắt | Review **false-positive verdict** của mẫu số, rồi xét nhãn cho đúng **bản đầu ra**. | Một match giả không chứng minh toàn bộ PDF không có dữ liệu nhạy cảm. |
| `invoice_records` | Giữ phân loại theo dữ liệu thực; tạo projection và **exception chia sẻ** nếu cần. | Đối tác chỉ cần thông tin đối soát cần thiết, không phải full table. |
| Báo cáo tổng hợp | Review khả năng tái nhận diện, quyền công bố, nhãn dẫn xuất. | Loại `customer_id` chưa chứng minh mọi nhóm đều an toàn. |
| Batch Public cho cả bốn | **Từ chối scope quá rộng**. | Mỗi tài sản có dữ liệu, mục đích, nguồn và điều kiện riêng. |

- Reviewer và data owner thu bằng chứng redaction, kiểm tra text/metadata, xem quyền công bố và đưa approval **riêng cho version của summary**.
- Đối tác đối soát nhận `invoice_ref`, `amount`, `currency`, `status` theo đúng nghĩa vụ và mục đích; nếu export có hạn, cần quản lý người nhận, đường tải và thời hạn.
- Nếu có version mới, hệ thống đánh dấu approval **`STALE`** thay vì lặng lẽ áp dụng cho bản mới.
- Negative tests gồm self-approval, cross-tenant, stale content, thiếu bằng chứng, export vượt field, exception hết hạn, cache còn nhãn cũ.
- Theo dõi thời gian review, số override không có bằng chứng, drift trong cache/export và ngoại lệ hết hạn còn tác dụng.

**Câu hỏi mở rộng:** Nếu bản summary đã được phép công bố nhưng người dùng yêu cầu xóa dữ liệu cá nhân ở hợp đồng gốc, approval Public của summary có làm mất nhu cầu đánh giá request xóa không? **Không.** Phải xử lý yêu cầu theo dữ liệu, mục đích và bản sao thực tế; approval công bố một bản dẫn xuất không hủy nghĩa vụ xử lý đối với tài sản nguồn.

## 26. Checklist trước khi đưa quy trình override approval vào vận hành

- [ ] Đã phân biệt **classification override, policy exception và detector false positive** bằng request type rõ ràng.
- [ ] Có taxonomy nhãn và quy tắc **nâng/hạ nhãn**, không cho Public mặc định khi thiếu dữ liệu.
- [ ] Yêu cầu ghi đúng asset, tenant, version, trường/bản dẫn xuất, mục đích và người nhận.
- [ ] Có reason code và **bằng chứng phù hợp**, không gửi raw PII vào ticket, chat hoặc log.
- [ ] Người yêu cầu, người duyệt và người thực thi có quyền theo **mức rủi ro**; kiểm tra self-approval khi cần.
- [ ] Thẩm quyền được kiểm tra ở **backend**, không dựa vào nút bấm hoặc payload client.
- [ ] Đã đánh giá **mục đích và cơ sở/điều kiện xử lý**, không dùng override để hợp thức hóa chia sẻ mới.
- [ ] Hạ nhãn cho file đã redaction chỉ sau khi kiểm tra **nội dung đầu ra thực**, metadata và đối tượng nhúng.
- [ ] Decision ràng buộc **record/content version, policy version và phạm vi**, không áp bản cũ lên nội dung mới.
- [ ] State **`APPROVED` khác `ACTIVE/VERIFIED`**; có kiểm tra kết quả áp dụng.
- [ ] Có cơ chế transaction/optimistic concurrency và xử lý idempotency, retry, lỗi nửa chừng.
- [ ] Có đường **revoke, expiry, stale/re-review** và cảnh báo ngoại lệ quá hạn.
- [ ] Đã xem **cache, search, queue/DLQ, warehouse, export, đối tác, log, backup và restore** trong phạm vi ảnh hưởng.
- [ ] Có chính sách bảo vệ khi downstream còn nhãn cũ, nhất là lúc **nâng nhãn** hoặc thu hồi quyền.
- [ ] Override hàng loạt có dry-run, lấy mẫu, canary, phiên bản, rollback và người duyệt phù hợp.
- [ ] Ngoại lệ khẩn cấp dùng cơ chế **break-glass** riêng, có hạn và review sau.
- [ ] Quy trình kiểm thử có các trường hợp từ chối, sai tenant, sai scope, hết hạn và stale version.
- [ ] Audit lưu quyết định và metadata tối thiểu, có owner/retention và kiểm soát quyền riêng.
- [ ] Có KPI về thời gian review, thiếu bằng chứng, drift, revoke và hiệu lực ngoại lệ.
- [ ] Có trigger review khi policy, nguồn dữ liệu, người nhận, nội dung hoặc retention thay đổi.

## 27. Tổng kết

**Override approval** là một cơ chế quản trị và kỹ thuật để quyết định **khi nào được thay đổi một đánh giá phân loại đã có**, chứ không phải nút “bỏ chặn” chung cho mọi dữ liệu.

Một quyết định tốt phải xác định **đúng đối tượng, đúng phiên bản, đúng mục đích, đủ bằng chứng, đúng người phê duyệt và phạm vi hiệu lực**; đồng thời phân biệt **sửa nhãn** với **cho phép truy cập/chia sẻ** hay **sửa một cảnh báo false positive**. Sau approval, hệ thống còn phải **áp dụng, đồng bộ, kiểm tra, theo dõi và thu hồi** quyết định khi điều kiện thay đổi.

Kết hợp quy trình override thủ công với **data inventory, data map, record-level label, data minimization, retention, xóa dữ liệu và bảo vệ bản sao** giúp tổ chức vừa tránh làm gián đoạn hoạt động bởi nhãn sai, vừa không hạ thấp mức bảo vệ của dữ liệu nhạy cảm thật.

