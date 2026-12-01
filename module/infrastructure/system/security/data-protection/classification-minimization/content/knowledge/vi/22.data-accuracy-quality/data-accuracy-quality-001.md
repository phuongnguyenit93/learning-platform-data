# Data accuracy

## 1. Data accuracy là gì và vì sao liên quan đến bảo vệ dữ liệu?

**Data accuracy (độ chính xác dữ liệu)** là mức độ dữ liệu **phản ánh đúng sự thật, sự kiện hoặc trạng thái mà nó được dùng để đại diện**, trong một **ngữ cảnh và thời điểm xác định**. Độ chính xác không chỉ có nghĩa một chuỗi ký tự được nhập đúng định dạng. Một địa chỉ có đủ số nhà, đường và mã bưu chính vẫn có thể là **địa chỉ cũ**; số điện thoại hợp lệ về cú pháp vẫn có thể thuộc **người khác**; một nhãn “đã xác minh” vẫn có thể xuất phát từ phép đối chiếu sai đối tượng.

Bài **“Data accuracy”** thuộc chương **Accuracy và chất lượng** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến mục đích và phạm vi chia sẻ; thực hành masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử xuyên suốt vòng đời. Trong phạm vi đó, data accuracy là một yêu cầu **vừa về chất lượng nghiệp vụ, vừa về quyền riêng tư và tính toàn vẹn**: dữ liệu sai có thể dẫn tới giao nhầm đơn, tiết lộ hồ sơ cho sai người, từ chối dịch vụ, phân loại nhầm mức nhạy cảm, giữ quá hạn hoặc tạo suy luận bất lợi về cá nhân.

**Tình huống mở đầu:** khách hàng cập nhật số liên hệ trước giờ giao hàng. Database đã ghi số mới, nhưng event cũ trong queue, cache của nhân viên giao và file export của đối tác vẫn giữ số trước đó. Nếu người giao gọi số cũ rồi đọc thông tin đơn, đây không chỉ là “lỗi dữ liệu” mà có thể là **tiết lộ thông tin cho người không còn phù hợp**. Thiết kế data accuracy phải trả lời: nguồn nào đáng tin, sửa thế nào, nơi nào cần được cập nhật, quyền của từng bên ra sao và bằng chứng nào cho thấy sửa đổi có hiệu lực.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **accuracy** với validity, completeness, consistency, timeliness, uniqueness, precision và authenticity.
2. Định nghĩa **độ chính xác phù hợp mục đích** cho từng nhóm trường và quyết định, không áp một tiêu chí cho mọi dữ liệu.
3. Thiết kế cơ chế ghi nhận **nguồn, thời điểm, độ tin cậy, trạng thái xác minh và version** mà không thu thêm bằng chứng cá nhân quá mức.
4. Thiết kế quy trình **phát hiện sai lệch, xác minh, sửa, phản đối và lan truyền thay đổi** có phân quyền.
5. Xử lý tính chính xác của dữ liệu cá nhân, nhãn phân loại, dữ liệu suy luận, OCR, RAG/AI, log và bản sao.
6. Thiết kế data quality rules, chỉ số đo, test phủ định, kiểm soát retention và phục hồi backup.
7. Vận dụng một tình huống thực tế về giao nhận và hỗ trợ khách hàng.

## 2. Accuracy khác những chiều chất lượng dữ liệu nào?

Nói “data quality tốt” quá chung chung nếu không chỉ ra **dữ liệu tốt ở chiều nào**. Một giá trị có thể hợp lệ về định dạng nhưng sai về sự thật, hoặc đúng tại thời điểm trước nhưng đã lỗi thời.

| Chiều chất lượng | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Accuracy – chính xác** | Giá trị mô tả đúng đối tượng/trạng thái thực ở thời điểm phù hợp không? | Số liên hệ thực sự thuộc người nhận của đơn hiện tại |
| **Validity – hợp lệ** | Giá trị tuân theo schema/format/ràng buộc không? | Chuỗi số điện thoại đúng cấu trúc được chấp nhận |
| **Completeness – đầy đủ** | Có đủ thông tin cần cho mục đích không? | Đơn giao tận nhà có đủ chi tiết địa chỉ cần thiết |
| **Consistency – nhất quán** | Các bản ghi/nguồn có mâu thuẫn không? | CRM và hệ thống giao nhận cùng trạng thái địa chỉ hiện hành |
| **Timeliness/Freshness – cập nhật** | Giá trị có đủ mới để sử dụng không? | Trạng thái giao được cập nhật trước khi gọi hỗ trợ |
| **Uniqueness – duy nhất** | Có nhiều record cùng một thực thể không? | Không tạo hai khách hàng do khác cách viết tên |
| **Precision – độ chi tiết** | Giá trị có độ phân giải phù hợp không? | Tháng sinh thay vì ngày giờ sinh chính xác khi chỉ cần tuổi theo tháng |
| **Integrity – toàn vẹn** | Giá trị/quan hệ có bị sửa, mất hoặc sai cấu trúc trái phép không? | Transaction không bị đổi số tiền sau khi chốt |
| **Authenticity – tính xác thực nguồn** | Dữ liệu/nguồn có đúng người hoặc hệ thống được công nhận không? | Event do service được xác thực phát ra |
| **Lineage/Provenance – nguồn gốc** | Dữ liệu xuất phát, được biến đổi và kiểm tra từ đâu? | Trạng thái giao lấy từ event của carrier nào, version nào |

**Accuracy không thể được chứng minh chỉ bằng regex, NOT NULL, checksum hay chữ ký số.** Regex kiểm tra cấu trúc, NOT NULL kiểm tra sự hiện diện, checksum/chữ ký giúp phát hiện sai lệch hoặc xác thực nguồn/đường truyền theo cơ chế tương ứng; nhưng một giá trị **được cung cấp một cách xác thực vẫn có thể sai thực tế**.

### 2.1. Phân biệt “đúng trong hồ sơ” với “đúng ngoài đời”

Một sự kiện đã xảy ra có thể cần giữ **bản lịch sử bất biến** ngay cả khi dữ liệu hiện tại đã thay đổi. Ví dụ, địa chỉ trên hóa đơn đã phát hành có thể là **địa chỉ được ghi nhận tại thời điểm xuất hóa đơn**, không được âm thầm sửa thay thế mọi bản lịch sử. Trong khi đó, chức năng giao hàng ngày mai cần **địa chỉ giao hiện tại đã xác minh**. Hai giá trị khác nhau không nhất thiết mâu thuẫn nếu **ngữ cảnh và thời điểm** khác nhau.

### 2.2. Accuracy không đồng nghĩa “thu ở độ chính xác tối đa”

Nếu một tính năng chỉ cần xác định người dùng **đủ tuổi theo một ngưỡng**, việc thu và giữ toàn bộ ngày/tháng/năm sinh có thể không cần thiết nếu có phương án phù hợp để xác minh kết quả. **Data minimization giới hạn độ chi tiết**, trong khi **accuracy yêu cầu kết quả đúng ở độ chi tiết cần thiết**. Không biến nhu cầu độ chính xác thành lý do lưu thêm tọa độ GPS, ảnh giấy tờ hoặc lịch sử liên hệ vô thời hạn.

## 3. Accuracy phụ thuộc mục đích và hậu quả của sai số

Không tồn tại một “accuracy score” chuẩn phù hợp mọi trường hợp. Độ chính xác cần được quy định theo **mục đích xử lý và mức tác động của kết quả sai**.

| Use case | Trường/khẳng định quan trọng | Sai số gây hậu quả gì? | Yêu cầu kiểm soát ví dụ |
| --- | --- | --- | --- |
| **Giao hàng** | Địa chỉ, liên hệ, trạng thái phân công | Giao nhầm, gọi sai người, tiết lộ đơn | Xác nhận theo đơn, version, chống stale cache |
| **Thanh toán/đối soát** | Số tiền, tiền tệ, trạng thái quyết toán | Mất tiền, ghi sổ sai, tranh chấp | Nguồn giao dịch đáng tin, idempotency, reconcile |
| **Hỗ trợ khách hàng** | Liên kết ticket–khách hàng, lịch sử sự kiện | Trả lời nhầm hồ sơ, rò dữ liệu tenant | Object authorization, actor/record binding |
| **Quyền truy cập** | Tenant, role, assignment, trạng thái tài khoản | Cấp sai quyền hoặc từ chối sai | Nguồn IAM, kiểm tra tại thời điểm dùng |
| **Phân loại dữ liệu** | Label, category, nội dung nguồn | Bảo vệ thiếu/quá mức, vi phạm chia sẻ | Review, provenance, effective protection |
| **Retention/xóa** | Ngày bắt đầu giữ, mục đích, legal hold | Xóa nhầm hoặc giữ quá hạn | Version policy, kiểm tra ngoại lệ, audit |
| **BI/đo lường** | Chỉ số, kỳ, định nghĩa mẫu số | Quyết định kinh doanh sai | Metric definition, reconciliation, caveat |
| **AI/RAG** | Nguồn trích, câu trả lời, nhãn suy luận | Hallucination, gán sai sự thật về cá nhân | Grounding, authorization, output verification |
| **Thông tin liên hệ** | Người sở hữu kênh, thời điểm cập nhật | Gửi dữ liệu đến người khác | Reverification theo rủi ro, hạn dùng và quyền |

### 3.1. Đặt accuracy objective có thể kiểm chứng

Thay vì “địa chỉ phải đúng 100%”, yêu cầu tốt hơn là: “Địa chỉ giao phải được người đặt hoặc người nhận xác nhận cho **đơn đang xử lý**, có thời điểm xác nhận; khi thay đổi trước giao, mọi consumer cần sử dụng version hợp lệ; các bản cũ không được dùng để liên hệ.” Mục tiêu này mô tả được **sự kiện xác minh, phạm vi, trạng thái, điểm thực thi và cách kiểm thử**, không đưa ra hứa hẹn tuyệt đối thiếu căn cứ.

### 3.2. Phân loại dữ liệu theo rủi ro từ sai lệch

Một trường không mang tính bí mật cao vẫn có thể có **tác động toàn vẹn lớn**: số tiền trả, kết quả đánh giá hoặc trạng thái “đã xóa” là ví dụ. Vì vậy cần xét **confidentiality, integrity, availability, purpose và hậu quả đối với người liên quan**, thay vì chỉ dựa vào nhãn bí mật. Khi dữ liệu phục vụ quyết định quan trọng, sai lệch nhỏ cũng có thể đòi hỏi xác minh mạnh và cơ chế khiếu nại/sửa.

## 4. Nguồn gây sai lệch trong vòng đời dữ liệu

Lỗi accuracy có thể xuất hiện ở mọi điểm, không chỉ lúc nhập liệu.

| Điểm phát sinh | Tình huống sai thường gặp | Biện pháp ngăn/phát hiện |
| --- | --- | --- |
| **Thu thập trực tiếp** | Người nhập nhầm hoặc copy từ hồ sơ khác | UX rõ đối tượng, validate và xác nhận trường cần |
| **Thu thập gián tiếp** | Đối tác gửi bản cũ hoặc không rõ nguồn | Source contract, provenance, freshness và kiểm tra quyền |
| **Chuẩn hóa** | Biến đổi dấu, tên, đơn vị hoặc timezone sai | Canonical representation, test locale/timezone |
| **Mapping/ETL** | Join nhầm khóa, nhầm tenant, đổi cột | Schema contract, referential integrity, row-count reconciliation |
| **Dedup/merge** | Gộp hai người cùng tên thành một | ID có thẩm quyền, threshold, review khi mơ hồ |
| **Event/message** | Event đến muộn, trùng hoặc sai thứ tự | Version, idempotency, event time vs processing time |
| **Cache/search** | Bản cũ còn được phục vụ sau cập nhật | TTL, invalidation, authorization và propagation test |
| **OCR/ASR** | Nhận nhầm ký tự, đơn vị tiền hoặc tên người | Confidence với kiểm chứng nội dung, human review |
| **AI inference** | Sinh thông tin không có trong nguồn, trộn tenant | Grounding, scope check, structured output verification |
| **Thao tác thủ công** | User sửa sai hồ sơ khác hoặc quyền vượt phạm vi | Role/record checks, phê duyệt, change history |
| **Export/đối tác** | Người nhận tiếp tục dùng file cũ | Version/expiry, correction notice và hạn chia sẻ |
| **Backup/restore** | Phục hồi snapshot cũ ghi đè giá trị đã sửa | Reapply corrections, deletion/ACL, reconciliation |
| **Dữ liệu thử nghiệm** | Fixture mang số thật, lỗi mô phỏng được chép production | Synthetic data và policy riêng cho test |

### 4.1. “Sai” có thể nằm trong liên kết chứ không ở giá trị

Tên “Nguyễn A”, số “012...” hay địa chỉ đều có thể đúng riêng rẽ, nhưng **liên kết chúng với sai customer ID** làm toàn bộ record sai về đối tượng. Đây là một lý do phải kiểm tra **identity resolution, tenant, foreign key, join và quan hệ giữa record**, không chỉ chạy validation trên từng field.

## 5. Hình thành data accuracy policy từ inventory

Bước đầu là liệt kê dữ liệu theo **mục đích, nguồn, mức tác động, tính biến động và phương pháp xác minh**, thay vì kiểm tra mọi trường bằng một quy tắc giống nhau.

| Thuộc tính của field | Câu hỏi |
| --- | --- |
| Asset ID, field ID và data owner | Ai quyết định cách hiểu, mục đích và quy tắc accuracy? |
| Data category và label | Có PII, secret, dữ liệu đặc biệt hay nhãn nhạy cảm không? |
| Business purpose | Quyết định nào dựa vào trường này? |
| Source of record | Hệ thống nào có trách nhiệm cung cấp giá trị được dùng cho mục đích đó? |
| Verification source | Bằng chứng nào có thể xác minh giá trị mà không thu quá mức? |
| Valid time / observed time | Giá trị đúng cho thời điểm nào? Ghi nhận lúc nào? |
| Freshness requirement | Trước khi dùng cần kiểm tra lại sau bao lâu hoặc sự kiện nào? |
| Correction authority | Ai được đề nghị, xác minh và phê duyệt sửa? |
| Propagation scope | API, event, cache, index, AI, report, đối tác nào dùng bản này? |
| Retention và deletion | Bản hiện hành, lịch sử, evidence và backup giữ theo căn cứ gì? |

**Đừng tạo bản sao giấy tờ nhạy cảm trong data catalog** chỉ để chứng minh một trường đã được xác minh. Lưu **verification method, thời điểm, reviewer/processor reference và kết quả tối thiểu** khi phù hợp; bản chứng cứ gốc nếu thực sự cần phải nằm trong kho có quyền và retention riêng.

## 6. Source of truth, source of record và nguồn xác minh

Một hệ thống có thể được gọi là “source of truth” cho một miền nhưng **không phải nguồn đáng tin cho mọi khẳng định**. CRM có thể là nơi quản lý địa chỉ khách đã khai, carrier là nơi phát sinh trạng thái giao, còn cổng thanh toán là nguồn đối soát giao dịch. Điều quan trọng là **định nghĩa nguồn theo thuộc tính, mục đích, thời điểm và trạng thái**.

### 6.1. Ma trận quyền của nguồn

| Thuộc tính | Nguồn quản lý chính minh họa | Nguồn tham chiếu | Không được tự làm |
| --- | --- | --- | --- |
| Tên hiển thị người dùng | Profile service | Người dùng khai báo | Tự coi là tên pháp lý đã xác minh |
| Địa chỉ giao của một đơn | Order/shipment record có xác nhận | Người nhận hoặc đối tác theo quy trình | Ghi đè bằng địa chỉ profile chung |
| Trạng thái vận chuyển | Carrier event được xác thực | Order projection | Tin webhook giả mạo hay event cũ |
| Số tiền đã quyết toán | Ledger/settlement record | Payment gateway có kiểm tra | Lấy một UI display không version làm chứng cứ |
| Quyền Support | IAM + assignment system | Ticket service | Tin role do frontend gửi |
| Nhãn tài liệu | Catalog/policy + quyết định có thẩm quyền | Content scanner, data owner | Lấy nhãn tự khai của client để công khai file |

### 6.2. Không biến nguồn xác minh thành nơi thu quá mức

Chẳng hạn, xác nhận số điện thoại có thể dùng một cơ chế chứng minh **người đang kiểm soát kênh liên hệ** mà không cần thu giấy tờ tùy thân nếu tính năng không yêu cầu. Nhưng xác minh kênh **không chứng minh mọi khẳng định khác về danh tính**. Cần diễn đạt đúng assurance level: “đã xác nhận khả năng nhận mã tại thời điểm T” khác “số này thuộc về người đó vĩnh viễn”.

### 6.3. Chọn nguồn qua tiêu chí quản trị

Một nguồn đáng tin phải có **ownership, quy tắc cập nhật, cơ chế xác thực, quyền truy cập, định nghĩa thời điểm, provenance, cách sửa và xử lý xung đột**. Đừng ưu tiên chỉ vì “bảng này cập nhật cuối cùng” hoặc “AI confidence cao”.

## 7. Provenance: muốn biết đúng hay sai cần biết dữ liệu từ đâu

**Data provenance** ghi nhận nguồn và đường biến đổi. Nó giúp điều tra khi dữ liệu hiện hành bị nghi ngờ sai, nhưng bản thân provenance **không bảo đảm giá trị đúng**.

~~~mermaid
flowchart TD
    ENTRY[Nguồn khai báo hoặc sự kiện có quyền] --> VALIDATE[Kiểm tra schema và context]
    VALIDATE --> VERIFY[Đối chiếu theo purpose và rủi ro]
    VERIFY --> DECISION{Đủ căn cứ để dùng?}
    DECISION -->|Không| REVIEW[Chờ review / giới hạn xử lý]
    DECISION -->|Có| CANON[(Record có value, valid time, version, provenance)]
    CANON --> API[API projection có quyền]
    CANON --> EVENT[Event tối thiểu có version]
    CANON --> DERIVED[Index, search, report, AI context]
    API --> MONITOR[Phát hiện drift và khiếu nại]
    EVENT --> MONITOR
    DERIVED --> MONITOR
    MONITOR --> CORRECT[Xác minh sửa hoặc bác bỏ yêu cầu]
    CORRECT --> CANON
    CORRECT --> PROPAGATE[Đồng bộ/cảnh báo bản dẫn xuất và nơi nhận]
    PROPAGATE --> EVENT
    PROPAGATE --> DERIVED
~~~

### 7.1. Metadata theo trường, không phải chỉ theo toàn bảng

Một record có thể chứa email tự khai, địa chỉ đã xác nhận theo đơn và trạng thái thanh toán có bằng chứng đối soát. Một cờ `verified: true` ở cấp customer **không cho biết trường nào đã được xác minh cho khẳng định nào**. Nên cân nhắc **field-level verification state**, hoặc nhóm field theo phương pháp/nguồn xác minh, nhưng tránh tạo quá nhiều metadata có thể tái nhận dạng.

### 7.2. Event time khác processing time

- **Event/valid time:** khi sự việc xảy ra hoặc khoảng thời gian giá trị được coi là đúng.
- **Observed/received time:** khi một service nhận hoặc quan sát dữ liệu.
- **Recorded/transaction time:** khi hệ thống ghi thay đổi.
- **Effective time:** khi quyết định hoặc chính sách bắt đầu áp dụng.

Một carrier có thể gửi event giao hàng xảy ra lúc 10:00 nhưng broker nhận lúc 10:15; event đến sau bản “Đã hủy” ghi lúc 10:05. Nếu chỉ chọn bản có **received_at** mới nhất, trạng thái cuối có thể sai. Cần **quy tắc nghiệp vụ, version/ordering và xử lý xung đột**, không chỉ so timestamp.

## 8. Thu thập chính xác nhưng tối thiểu

**Privacy by design** đòi giảm dữ liệu thừa ngay tại điểm thu. Accuracy cũng có thể được tăng bằng UX tốt mà không cần thêm trường nhạy cảm.

| Vấn đề ở form | Cải tiến phù hợp |
| --- | --- |
| Địa chỉ được copy từ đơn cũ nhưng không chắc còn đúng | Hiển thị bản tóm tắt, yêu cầu xác nhận cho đơn hiện tại khi cần |
| Một trường “họ tên” được hiểu lẫn tên hiển thị và tên pháp lý | Đặt nhãn/mô tả rõ mục đích; chỉ thu tên pháp lý khi thực sự cần |
| Ngày tháng nhập tự do dẫn tới nhầm 01/02 | Định dạng địa phương rõ và lưu chuẩn nhất quán |
| Trường bắt buộc dù không dùng tính năng | Chỉ yêu cầu theo ngữ cảnh chức năng |
| Người dùng nhập ghi chú tự do có thông tin thứ ba | Hướng dẫn tránh nhập nội dung nhạy cảm không liên quan, giới hạn độ dài |
| Tự điền vị trí GPS chính xác khi chỉ cần tỉnh | Đưa lựa chọn nhập thủ công, chỉ dùng độ chính xác cần |
| Số liên hệ không được xác minh | Áp cơ chế xác nhận phù hợp với rủi ro và thông báo rõ trạng thái |
| OCR từ ảnh giấy tờ nhận nhầm ký tự | Hiển thị giá trị trích để kiểm tra, xác minh trường quan trọng |
| Dữ liệu lấy từ đối tác cũ | Hiển thị nguồn và thời điểm, refresh theo policy |

### 8.1. Validation không phải verification

**Validation** thường xác nhận dữ liệu đáp ứng format, khoảng, giá trị và quy tắc nội bộ. **Verification** xác nhận một khẳng định dựa trên nguồn hoặc bằng chứng phù hợp. Một trường có thể PASS validation nhưng **UNVERIFIED**. Quy trình tốt không gộp cả hai thành một boolean “valid”, vì consumer có thể hiểu sai mức bảo đảm.

### 8.2. Phát hiện dữ liệu sai không phải quyền thu tài liệu không giới hạn

Khi phát hiện tên hoặc địa chỉ có vẻ không nhất quán, hệ thống có thể cần hỏi lại người dùng hoặc xem nguồn nghiệp vụ liên quan. Không tự yêu cầu ảnh giấy tờ, vị trí GPS, số điện thoại người thân và dữ liệu lịch sử nếu chỉ cần xác nhận một địa chỉ giao. **Phương pháp xác minh phải tương xứng với hậu quả và sự cần thiết**, đồng thời bảo vệ thông tin chứng minh.

## 9. Kiểm tra accuracy: quy tắc cần có mức độ và lý do

Một bộ kiểm tra có thể chia thành:

1. **Syntactic validation:** kiểu dữ liệu, độ dài, format, dấu Unicode, đơn vị.
2. **Semantic validation:** giá trị hợp lý với nghiệp vụ, ví dụ số tiền không âm trong trường hợp quy định.
3. **Referential validation:** khóa liên kết đúng record/tenant, ID thuộc tài sản hợp lệ.
4. **Cross-source reconciliation:** đối chiếu nguồn được duyệt, có thời điểm và quy tắc giải quyết khác biệt.
5. **Temporal checks:** timestamp, version, expiry, valid_from/valid_to, freshness.
6. **Plausibility/anomaly:** tín hiệu bất thường cần review, **không tự kết luận sai**.
7. **Human attestation/review:** người có thẩm quyền xác minh khi không thể tự động, với bằng chứng vừa đủ.
8. **Outcome verification:** đối chiếu tác động thực của quy trình, ví dụ giao đúng địa chỉ được xác nhận.

### 9.1. Không biến “anomaly” thành sự thật

Một detector phát hiện hai người cùng số điện thoại có thể nêu **POSSIBLE_DUPLICATE**, không có quyền tự hợp nhất hồ sơ. Một mô hình dự đoán địa chỉ sai có thể chuyển **REVIEW_REQUIRED**, không tự thay địa chỉ từ nguồn khác. Cần cơ chế **false positive, false negative, phản đối và khôi phục sửa nhầm**.

### 9.2. Xác định tolerance khi tính toán

Với số tiền, đơn vị tiền, tỷ giá, làm tròn và thời điểm là phần của định nghĩa accuracy. Với các chỉ số đo lường, phải xác định **tolerance hoặc miền chấp nhận** theo yêu cầu ứng dụng. Không áp so sánh bằng nhau tuyệt đối cho dữ liệu đo có sai số tự nhiên; cũng không dùng tolerance tùy ý cho khoản tiền yêu cầu hạch toán chính xác theo quy tắc đơn vị.

## 10. Quy trình sửa dữ liệu có thể truy vết

Một correction workflow tốt không phải “mọi user có quyền edit mọi field”. Cần phân biệt **requester, subject, reviewer, nguồn điều chỉnh, hệ thống ghi chuẩn và downstream consumers**.

~~~mermaid
flowchart TD
    A[Phát hiện sai hoặc yêu cầu sửa] --> B[Xác thực requester, asset và phạm vi]
    B --> C[Đối chiếu nguồn, thời điểm và category]
    C --> D{Có đủ bằng chứng và thẩm quyền?}
    D -->|Chưa| E[Giới hạn sử dụng khi cần, yêu cầu bổ sung tối thiểu]
    E --> C
    D -->|Không phù hợp| F[Quyết định có lý do và kênh xem xét lại]
    D -->|Có| G[Chọn update, append correction hoặc version mới]
    G --> H[Kiểm tra ràng buộc, tính đúng và audit tối thiểu]
    H --> I[Commit qua source of record]
    I --> J[Phát correction event có version và scope]
    J --> K[API cache search message report AI và bên nhận]
    K --> L[Reconcile, kiểm tra không dùng bản stale]
    L --> M[Thông báo kết quả theo chính sách, lưu bằng chứng phù hợp]
~~~

### 10.1. Các trạng thái minh họa

| Status | Ý nghĩa | Điều không được tự suy |
| --- | --- | --- |
| **REPORTED** | Có người hoặc công cụ báo sai | Khẳng định sai đã được chứng minh |
| **UNDER_REVIEW** | Đang đối chiếu bằng chứng và quyền | Được phép tiếp tục mọi quyết định tự động |
| **DISPUTED** | Có tranh chấp/chưa có kết luận | Tự xóa nguồn hoặc khẳng định một bên đúng |
| **VERIFIED_CORRECT** | Có căn cứ giá trị hiện hành phù hợp mục đích | Đúng mãi mãi với mọi mục đích khác |
| **CORRECTION_APPROVED** | Đã quyết định sửa trong phạm vi được giao | Mọi bản sao downstream đã được sửa |
| **PROPAGATING** | Đang cập nhật downstream | Hệ thống có thể phục vụ bản cũ trong cửa sổ cần kiểm soát |
| **COMPLETED_VERIFIED** | Các điểm cần thiết đã có bằng chứng xử lý | Mọi bản đã tải bên ngoài đều thu hồi được |
| **REJECTED_WITH_REASON** | Đề nghị không có căn cứ/không đủ thẩm quyền | Cá nhân không còn quyền phản hồi, khiếu nại theo quy định áp dụng |

### 10.2. Phân biệt sửa giá trị và sửa câu chuyện lịch sử

Nếu một khoản thanh toán đã được ghi nhận sai, một nghiệp vụ có thể yêu cầu **entry điều chỉnh** thay vì sửa một cách không truy vết vào ledger lịch sử. Nếu người dùng thay địa chỉ cho đơn tương lai, cần **giá trị hiện hành** mới nhưng vẫn có thể có hồ sơ về địa chỉ được sử dụng tại thời điểm giao cũ khi có căn cứ giữ. Không được đồng nhất **bảo toàn lịch sử hợp lệ** với việc dùng bản cũ để ra quyết định hiện tại.

### 10.3. Correction audit không cần lưu mọi bản PII

Chỉ giữ **field ID, asset/version, loại thay đổi, actor/approver ref, nguồn xác minh, thời gian, reason code và bằng chứng cần thiết**. Nếu chính sách yêu cầu giữ old/new value, dữ liệu đó cần quyền và thời hạn riêng; không đẩy raw PII vào log chung hoặc ticket support để minh họa sai lệch.

## 11. Accuracy và quyền sửa dữ liệu cá nhân

Trong nhiều khung pháp luật về bảo vệ dữ liệu, **tính chính xác và khả năng yêu cầu sửa** là vấn đề quan trọng. Nhưng phạm vi quyền, thời hạn đáp ứng, ngoại lệ, yêu cầu xác minh và nghĩa vụ thông báo bên nhận **phụ thuộc luật áp dụng và vai trò tổ chức**. Không mặc định mọi tranh chấp có cùng quy trình, cũng không dùng một tuyên bố trên UI thay cho đánh giá của bộ phận có thẩm quyền.

Một workflow hợp lý cần:

- **Xác thực người yêu cầu** tương xứng với rủi ro mà không thu thêm định danh quá mức.
- **Xác định loại khẳng định**: sai thực tế, sai ngữ cảnh, thiếu thông tin, lỗi thời hay bất đồng ý kiến.
- **Xác định nguồn có thẩm quyền** và dữ liệu cần thiết để kiểm tra đề nghị.
- **Quyết định sửa/ghi bổ sung/hạn chế sử dụng/chuyển review** theo điều kiện thực tế.
- **Lan truyền sửa đổi** tới những nơi nhận cần điều chỉnh và ghi lại hạn chế khi không thể thu hồi.
- **Phản hồi trạng thái có lý do** qua kênh an toàn và xử lý khiếu nại khi phù hợp.
- **Đảm bảo hồ sơ yêu cầu và bằng chứng** có nhãn, quyền và retention riêng.

### 11.1. Accuracy không cho phép thay một nhận định bằng một nhận định khác thiếu căn cứ

Dữ liệu có thể là **khẳng định khách quan**, **quan sát có thời điểm**, hoặc **đánh giá/ý kiến chuyên môn**. Một bản ghi “nhân viên X đánh giá rủi ro cao tại thời điểm T” có thể đúng ở nghĩa đã có nhận định đó, nhưng **không chứng minh đối tượng thực sự có rủi ro cao**. Khi có tranh chấp, cần tách **fact, opinion, confidence và provenance**, đồng thời có cơ chế bổ sung phản hồi hoặc sửa đánh giá theo quy trình được ủy quyền.

### 11.2. Sửa lỗi cần tránh tạo bản sao lộ dữ liệu

Đừng yêu cầu người dùng gửi lại **toàn bộ hồ sơ giấy tờ** chỉ vì một ký tự trong địa chỉ nếu có phương án xác minh ít dữ liệu hơn. Đừng gửi old/new address trong email nhóm nội bộ hoặc toàn bộ payload correction qua event chung. Việc sửa cũng là **hoạt động xử lý dữ liệu**, phải áp minimization, label-based access và retention.

## 12. Sửa ở nguồn rồi làm gì với các bản sao?

Một giá trị mới đúng tại nguồn không tự làm các consumer dùng bản đúng. **Correction propagation** là một phần của accuracy governance.

| Điểm nhận | Rủi ro sau correction | Cách xử lý |
| --- | --- | --- |
| **API/cache** | TTL dài trả bản cũ sau sửa | Invalidate theo asset/version, kiểm tra đọc lại |
| **Mobile/offline client** | Ứng dụng vẫn lưu địa chỉ cũ | Sync với version, báo conflict, bảo vệ bản local |
| **Message broker** | Event cũ được retry hoặc replay sau sửa | Version/idempotency, consumer áp quy tắc thời gian đúng |
| **Search/preview/OCR** | Index/snippet hiển thị nội dung cũ | Reindex/invalidate, giữ ACL và lifecycle |
| **BI/warehouse** | Báo cáo tiếp tục tính dữ liệu sai | Recompute khi mục đích yêu cầu, version và note kỳ |
| **AI/RAG** | Chunk, embedding, prompt cache từ nguồn cũ | Update/delete dẫn xuất, output kiểm tra lại |
| **Export đã tạo** | File cũ vẫn được chia sẻ | Expiry, replacement version, thông báo bên nhận phù hợp |
| **Đối tác/SaaS** | Bản sao ngoài tổ chức không được sửa | Correction notice/contract, scope và bằng chứng |
| **Log/audit** | Log lịch sử chứa trạng thái cũ | Không rewrite sự kiện audit trái mục đích; hạn truy cập, chú thích correction |
| **Backup** | Restore làm mất correction | Replay nhật ký correction và reconciliation trước mở hệ thống |
| **Test/staging** | Fixture dựa vào bản production cũ | Synthetic/migration phù hợp, tránh tái dùng PII thật |

### 12.1. Không gửi correction event rộng hơn dữ liệu gốc

Một correction event nên chứa **asset ref, field/category cần sửa, version, loại hành động và dữ liệu tối thiểu phù hợp người nhận**. Consumer chỉ cần biết “làm mới” có thể nhận **invalidate event** thay vì new/old value. Nếu một consumer được phép cần giá trị mới, có thể gọi API nguồn kiểm tra quyền ở thời điểm sử dụng. Event trên broker có thể được sao chép tới DLQ, replay và backup; tránh đưa thông tin nhạy cảm không cần vào payload.

### 12.2. “Đồng bộ hoàn tất” cần được định nghĩa

Một hệ thống phân tán có thể có **eventual consistency**. Không nên hứa mọi bản copy cập nhật tức thì; hãy xác định **SLO propagation, người nhận bắt buộc, trạng thái chờ và cách tránh dùng bản stale cho tác vụ nhạy cảm**. Với quyết định rủi ro cao, có thể cần đọc trực tiếp nguồn hoặc từ chối quyết định cho tới khi version đạt ngưỡng cần thiết.

## 13. Temporal accuracy, versioning và reconciliation

Với những trường thay đổi theo thời gian, một bộ dữ liệu tốt nên nói rõ **giá trị này đúng lúc nào**.

### 13.1. Ví dụ ba phiên bản

| Version | Thời điểm có hiệu lực | Giá trị địa chỉ | Ý nghĩa |
| --- | --- | --- | --- |
| v12 | Trước 09:00 | Địa chỉ A | Địa chỉ đơn được ghi ban đầu |
| v13 | Từ 09:00 | Địa chỉ B | Người nhận đã đổi trước khi giao |
| v14 | Từ 09:30 | Địa chỉ B + hướng dẫn cổng | Bổ sung chỉ dẫn, không phải đổi nhà |

Nếu event v12 đến consumer **sau** v14 do retry, không được ghi đè địa chỉ hiện hành về A. Nhưng khi đối soát “bản nào đã được gửi cho shipper lúc 08:45?”, version v12 **vẫn có ý nghĩa lịch sử**. Không trộn **latest recorded, latest observed và valid-at-time**.

### 13.2. Các chiến lược ứng dụng

- **Optimistic concurrency/version check:** ngăn cập nhật cũ đè thay đổi mới.
- **Idempotency:** xử lý event trùng không tạo nhiều thay đổi.
- **Business ordering:** áp thứ tự trạng thái hợp lệ theo domain, không chỉ timestamp.
- **Reconciliation job:** đối chiếu bản chiếu và nguồn tin cậy theo lịch phù hợp.
- **Read-your-writes hoặc strong read khi cần:** người sửa thấy kết quả; quyết định nhạy cảm không đọc bản quá cũ.
- **Conflict queue:** trường hợp mâu thuẫn vượt quy tắc tự động được review.
- **Compensating event:** ghi điều chỉnh có dấu vết thay vì xóa lịch sử khi cần chứng cứ.

### 13.3. Không đặt accuracy của AI trên event stream cũ mà không kiểm tra

Một AI assistant trả lời “đơn đang giao” từ cache hôm qua trong khi shipment đã hủy là **sai về thời điểm**. Prompt cần nguồn dữ liệu có thời điểm, freshness và version; câu trả lời nên mô tả **“cập nhật lần cuối lúc...”** nếu phù hợp, và không bịa trạng thái hiện hành khi nguồn không truy cập được.

## 14. Metadata YAML cho một accuracy record

Mẫu dưới đây mô tả **địa chỉ giao của một shipment**. Tên bảng, policy và ID chỉ là **ví dụ phục vụ học**, không phải cấu hình hệ thống thật.

~~~yaml
asset_id: shipment.SHP-204.delivery_contact
asset_version: 14
data_owner: logistics-data-owner
data_steward: shipment-domain-steward
technical_owner: delivery-platform-team
purpose_id: deliver_assigned_shipment
classification:
  label: CONFIDENTIAL
  category_tags:
    - personal_contact
    - delivery_address
  source_label_ref: approved-shipment-data-catalog
fields:
  delivery_address:
    value_ref: encrypted-shipment-contact-record
    validation_status: PASSED
    verification_status: VERIFIED_FOR_CURRENT_SHIPMENT
    verification_method_ref: recipient-confirmation-channel
    verification_event_ref: verify-event-204
    source_system: shipment-service
    valid_from: "2026-11-30T09:00:00Z"
    observed_at: "2026-11-30T09:01:00Z"
    last_verified_at: "2026-11-30T09:02:00Z"
    source_version: 14
    uncertainty_flags: []
  contact_method:
    validation_status: PASSED
    verification_status: CHANNEL_CONTROL_VERIFIED
    last_verified_at: "2026-11-30T08:30:00Z"
    scope: current_shipment_contact_only
quality_policy:
  policy_id: shipment-contact-accuracy-v2
  freshness_rule_ref: approved-delivery-contact-freshness
  update_authorities:
    - authorized-shipment-contact-updater
  correction_workflow_ref: shipment-contact-correction-v2
  conflict_resolution: REVIEW_REQUIRED
access:
  tenant_scope: assigned_delivery_tenant
  record_scope: active_assigned_shipment_only
  allowed_purposes:
    - deliver_assigned_shipment
downstream:
  - authorized-delivery-api
  - shipment-status-cache
  - approved-carrier-notification
  - delivery-support-view
retention_rule_ref: approved-shipment-retention
deletion_workflow_ref: shipment-data-deletion
evidence_refs:
  - confirmation-status-record
  - version-propagation-check
review_triggers:
  - new_address_submitted
  - conflicting_carrier_update
  - delivery_assignment_changed
  - incorrect-recipient-report
  - restoration_from_backup
~~~

**Giải thích:** `value_ref` trỏ tới kho dữ liệu thật có quyền; record quản trị không giữ nguyên địa chỉ hoặc số liên hệ. `CHANNEL_CONTROL_VERIFIED` không chứng minh danh tính pháp lý, và `VERIFIED_FOR_CURRENT_SHIPMENT` không chứng minh địa chỉ đúng cho mọi đơn sau này. `source_version`, `valid_from` và `verification_method_ref` cho phép consumer hiểu **phạm vi của khẳng định**. Những tên có tiền tố `approved-` chỉ là **reference giả định**, không tự chứng minh phê duyệt thật.

## 15. Mã giả: kiểm tra phiên bản và sửa an toàn

Ví dụ Python-like pseudocode mô tả **quyền sửa, kiểm tra phiên bản, ghi provenance và lan truyền tối thiểu**. Nó không thay thế các kiểm soát xác minh danh tính, bảo vệ dữ liệu hoặc transaction cụ thể trong production.

~~~python
def request_address_correction(
    actor, shipment_ref, proposed_address, expected_version, services
):
    identity = services.identity.require_authenticated(actor)
    policy = services.policy.active_for("delivery_address_correction")
    if policy is None or not policy.processing_conditions_valid:
        return {"status": "REVIEW_REQUIRED", "reason": "policy_not_ready"}

    asset = services.catalog.resolve_shipment(shipment_ref)
    if asset is None or not services.authz.can_propose_correction(
        identity, asset, purpose=policy.purpose_id
    ):
        raise PermissionError("Correction not authorized")

    if not services.validation.address_format_valid(proposed_address):
        return {"status": "INVALID_INPUT"}

    # Format hợp lệ chưa chứng minh địa chỉ thật sự đúng.
    evidence = services.verification.verify_for_current_shipment(
        identity, asset, proposed_address,
        method=policy.approved_verification_method,
    )
    if not evidence.sufficient:
        return {
            "status": "UNDER_REVIEW",
            "reason": "verification_not_sufficient",
        }

    with services.store.transaction():
        current = services.store.get_for_update(asset.id)
        if current.version != expected_version:
            return {"status": "CONFLICT", "current_version": current.version}

        new_version = current.version + 1
        services.store.update_address(
            asset_id=asset.id,
            new_value=proposed_address,
            new_version=new_version,
            verification_ref=evidence.safe_reference,
            valid_from=services.clock.now(),
        )
        # Sự kiện outbox không đưa raw address lên topic rộng.
        services.outbox.add({
            "event_type": "ShipmentContactCorrected",
            "asset_ref": asset.safe_reference,
            "source_version": new_version,
            "changed_fields": ["delivery_address"],
            "action": "INVALIDATE_OR_REFRESH",
            "policy_ref": policy.id,
        })

    services.audit.metadata_only(
        action="address_correction_committed",
        asset_ref=asset.safe_reference,
        actor_ref=identity.safe_reference,
        source_version=new_version,
    )
    return {"status": "PROPAGATING", "source_version": new_version}


def apply_correction_event(event, consumer, services):
    if not services.messaging.authenticated_producer(event):
        return "DENY_SOURCE"
    if not services.policy.consumer_allowed(consumer, event):
        return "DENY_SCOPE"
    if services.version.current_for(event["asset_ref"]) > event["source_version"]:
        return "STALE_EVENT_IGNORED"

    services.cache.invalidate(event["asset_ref"])
    return services.refresh_authorized_projection(
        consumer, event["asset_ref"], event["source_version"]
    )
~~~

### 15.1. Điều mã giả chưa bảo đảm

- Không mô tả đầy đủ **tính nguyên tử giữa database và outbox**, retry, idempotency, thay quyền trong lúc sửa, deadlock hoặc xử lý job thất bại.
- Không chứng minh `verify_for_current_shipment` có độ tin cậy đủ với mọi địa chỉ; phương thức xác minh cần review theo rủi ro.
- Quy tắc dùng version phải xử lý **equal version, out-of-order, correction backdated, snapshot/replay và trạng thái xóa**.
- Consumer phải kiểm tra **tenant, record, purpose, category** từ nguồn tin cậy; không tin `policy_ref` do client tự viết.
- Khi dữ liệu đã rời hệ thống qua file tải hoặc bên nhận, invalidation không tự thu hồi mọi bản sao; cần workflow và nghĩa vụ riêng.

**Đặc biệt:** đừng đưa old/new address vào sự kiện broker có nhiều subscriber chỉ để giúp debug. Những consumer cần giá trị mới có thể gọi endpoint nguồn có quyền; còn consumer chỉ cần refresh thì event không cần chứa raw PII.

## 16. Accuracy trong phân loại nhãn và giới hạn truy cập

Một nhãn dữ liệu được gán nhầm ảnh hưởng tới cả bảo mật và tính sẵn có nghiệp vụ:

| Lỗi accuracy của classification | Hệ quả | Biện pháp |
| --- | --- | --- |
| File chứa secret nhưng nhãn INTERNAL | Chia sẻ/đưa vào log quá rộng | Effective protection tạm nghiêm hơn, review, incident khi cần |
| Tài liệu đã phát hành nhưng vẫn gắn RESTRICTED | Cản trở truy cập hợp lệ | Phê duyệt bản phát hành riêng, sửa nhãn có bằng chứng |
| Nhãn từ nguồn bị mất khi copy/ETL | Consumer áp default thấp hơn | Lineage và label propagation, kiểm tra tại ranh giới |
| Detector false positive | Review backlog và người dùng tìm đường vòng | Confidence, human review theo rủi ro, feedback |
| Detector false negative | Tài sản nhạy cảm có thể bị phát hành | Sample audit, negative test, nhãn tạm khi chưa rõ |
| AI tự suy ra “đã được duyệt” từ văn bản | Vượt authority | Approval registry có chữ ký/quyền, không tin output model |

**Accuracy của label không đồng nghĩa độ chính xác của toàn bộ dữ liệu bên trong.** Ví dụ document có nhãn CONFIDENTIAL đúng nhưng số tiền của hóa đơn bên trong sai. Hai loại review phải được phân biệt: **phân loại mức bảo vệ** và **xác minh sự thật nghiệp vụ**.

### 16.1. Hạn quyền không làm “sửa dữ liệu” bị vô hiệu

Một user có thể **đề nghị sửa** dữ liệu cá nhân của mình nhưng không có quyền chỉnh trực tiếp kho nghiệp vụ. Thiết kế một workflow xác thực và review thay vì mở toàn bộ quyền update. Ngược lại, việc dữ liệu bị gắn RESTRICTED không tự cho phép từ chối mọi yêu cầu có cơ sở hợp lệ; xử lý theo thẩm quyền và nghĩa vụ áp dụng.

## 17. Accuracy của dữ liệu phi cấu trúc và OCR

Các tệp PDF, ảnh, email, hợp đồng, ghi âm và hội thoại chứa **sự thật, nhận định, dữ liệu nhúng và biến thể văn bản**; rất khó đánh giá bằng một trường “is_accurate”.

### 17.1. Tách bản gốc, trích xuất và diễn giải

| Tầng | Ví dụ | Accuracy cần kiểm chứng |
| --- | --- | --- |
| **Bản gốc** | Ảnh hóa đơn hoặc audio cuộc gọi | Nguồn, thời điểm, toàn vẹn, có phải đúng file không? |
| **Extraction** | OCR đọc số tiền | Ký tự/số/đơn vị có đúng với file và trang không? |
| **Normalization** | Chuyển “1.250.000 đ” thành số | Dấu phân cách, currency, decimal/locale |
| **Interpretation** | “Khách hàng đã thanh toán đủ” | Có căn cứ từ giao dịch, hay model tự suy luận? |
| **Decision** | Đánh dấu đơn đã thanh toán | Dựa trên nguồn nghiệp vụ và policy, không chỉ OCR |
| **Derived summary** | Tóm tắt ticket | Có bỏ sót hoặc thêm sự thật không? |

### 17.2. Confidence không phải xác suất đúng đã hiệu chuẩn

Một model OCR trả `confidence=0.97` **không tự có nghĩa 97% mọi giá trị đều đúng**. Độ tin cậy cần được đánh giá trên dữ liệu đại diện và loại lỗi. Với số tiền, danh tính hoặc thông tin quan trọng, cân nhắc **cross-check với nguồn giao dịch, schema constraints và human review**. Khi thiếu căn cứ, trả **UNKNOWN/NEEDS_REVIEW** sẽ phù hợp hơn tự sửa bằng phỏng đoán.

### 17.3. Lưu cả nguồn khi thực sự cần chứng minh?

Giữ file gốc để đối soát có thể là cần thiết trong một quy trình hợp lệ, nhưng không được mặc định giữ mọi ảnh giấy tờ vĩnh viễn. Nếu chỉ cần kết quả OCR, cân nhắc xóa raw file theo lịch phù hợp; nếu cần bản chứng cứ, phải có **mục đích, nhãn, quyền, retention và deletion workflow riêng**. Không ghi raw file hoặc transcript vào log và staging để QA tùy tiện.

## 18. Accuracy của AI/RAG, embedding và dữ liệu suy luận

AI đặt ra ba câu hỏi tách biệt: **(1) input có đúng và được phép không? (2) kết quả có được chứng minh từ nguồn không? (3) kết quả có được dùng đúng quyền và hậu quả không?**

| Vấn đề | Cách có thể sai | Kiểm soát |
| --- | --- | --- |
| RAG retrieval stale | Chunk cũ trong index sau khi nguồn sửa | Invalidation, version, freshness, ACL |
| RAG cross-tenant | Lấy tài liệu tương tự nhưng không được phép | Authorization trước khi chunk vào model |
| Hallucination | Model tạo sự kiện không có trong nguồn | Output schema, citations và kiểm tra với record nguồn |
| Incorrect entity linking | Trộn hai khách hàng cùng tên | Record ID đáng tin, object-level authz |
| Biased or inaccurate inference | Gán nhãn thuộc tính cá nhân không đủ căn cứ | Eval, human review, cách phản đối và sửa |
| Tool overreach | Tool trả full profile khi chỉ cần trạng thái | Tool DTO theo purpose, field/record scope |
| Training data lỗi thời | Model học từ dữ liệu cũ hoặc đã bị sửa | Dataset provenance, version, review/retrain khi cần |
| Derived summary stale | Summary cũ vẫn được dùng sau sửa ticket | Version dependency, invalidation hoặc regeneration |
| Model output quoted as fact | Người dùng coi câu trả lời AI là chứng cứ xác minh | Phân biệt generated claim với verified source |

### 18.1. Mã tham chiếu nguồn quan trọng hơn câu trả lời có vẻ tự tin

Khi AI nói “khách hàng đã nhận hàng”, cần kiểm tra **event nào xác nhận**, thuộc đơn nào, ở thời điểm nào và actor có quyền xem không. Nếu nguồn đang mâu thuẫn, câu trả lời nên thể hiện **trạng thái chưa xác minh** hoặc chuyển review khi phù hợp, thay vì bịa một câu chắc chắn.

### 18.2. Sửa dữ liệu nguồn rồi phải rà soát bản dẫn xuất

Một ticket được sửa có thể đã sinh **embedding, chunk, summary, training/evaluation samples, cached response và feedback**. Không phải mọi trường hợp cần xây lại model; nhưng cần biết **bản nào còn chứa claim sai và mục đích nào dùng claim đó**. Không tuyên bố “AI đã quên” chỉ vì xóa văn bản trong một trang. Với fine-tuning, ảnh hưởng trong trọng số model có đặc tính khác dữ liệu nguồn; phải đánh giá kỹ thuật và nghĩa vụ thực tế.

### 18.3. Tránh thu quá mức để “sửa hallucination”

Mở rộng prompt từ một ticket sang toàn bộ dữ liệu khách hàng không phải giải pháp mặc định. Cách phù hợp là **bổ sung đúng nguồn đã xác minh và phần context thiếu**, kiểm tra tool result và output. Đo accuracy của câu trả lời song song với **sensitive fields sent** và quyền truy cập, không chỉ tăng top-k hoặc kích thước prompt.

## 19. Đo độ chính xác như thế nào?

Một metric accuracy phải định nghĩa **mẫu số**, **tiêu chí ground truth**, **cách lấy mẫu** và **những trường hợp không thể xác minh**. Nếu chỉ đếm các bản ghi đã được review dễ dàng, kết quả có thể quá lạc quan.

### 19.1. Các chỉ số minh họa

| Chỉ số | Cách đo gợi ý | Cần cẩn trọng |
| --- | --- | --- |
| **Verified accuracy rate** | Giá trị xác minh đúng / giá trị được kiểm tra theo mẫu | Sample bias, phương thức xác minh và scope |
| **Disputed-record rate** | Record đang tranh chấp / record thuộc miền theo kỳ | Ít khiếu nại không có nghĩa tất cả đều đúng |
| **Correction rate** | Record được sửa có căn cứ / record thuộc phạm vi | Rate cao có thể do UX hoặc khả năng phát hiện tốt hơn |
| **Time-to-correct** | Từ nhận yêu cầu hợp lệ đến quyết định/sửa | Tách trường rủi ro cao và dữ liệu cần xác minh phức tạp |
| **Propagation latency** | Từ commit nguồn đến consumer bắt đầu dùng version mới | Một consumer chậm có thể tạo lộ dữ liệu |
| **Stale-read rate** | Lần sử dụng version lỗi thời ngoài policy / lượt đọc cần freshness | Phải định nghĩa “lỗi thời” theo mục đích |
| **Reconciliation mismatch** | Bản ghi có sai khác với nguồn tham chiếu hợp lệ / tổng được đối chiếu | Khác thời điểm không luôn là lỗi |
| **False merge rate** | Thực thể bị gộp nhầm / các merge được kiểm chứng | Đo cả tác động tới người bị ảnh hưởng |
| **False correction rate** | Sửa nhầm phải rollback / các correction đã được duyệt | Không tăng rào cản quá mức khiến sửa đúng bị trì hoãn |
| **Unverified-critical-field rate** | Trường quan trọng chưa đủ trạng thái xác minh / trường cần kiểm | Không giả định mọi trường đều cần xác minh mạnh |
| **AI factuality on allowed set** | Claim AI đối chiếu đúng nguồn được phép / claim được kiểm | Khác với syntactic schema validity |
| **Data minimization adherence** | Trường đã có necessity / trường thực được thu, dùng, truyền | Đừng mở rộng thu thập để có metric accuracy |

### 19.2. Ví dụ tính tỷ lệ, không nhầm mẫu số

Giả sử kiểm tra **200** địa chỉ giao theo phương pháp được duyệt: **176** trường hợp đúng, **14** sai, **10** chưa đủ thông tin xác minh. Nếu tính tỷ lệ trên **các trường hợp có kết luận**, accuracy quan sát là **176 / 190 ≈ 92,6%**; nếu báo tỷ lệ đúng trên **toàn bộ mẫu**, kết quả là **176 / 200 = 88%**. Cần công bố rõ **10 trường hợp chưa thể xác minh**, không lặng lẽ loại chúng khỏi báo cáo và tuyên bố dữ liệu “92,6% đúng” cho toàn hệ thống.

Các con số chỉ là **ví dụ**, không phải KPI tiêu chuẩn hay mục tiêu chất lượng cho mọi tổ chức. Với quyết định có ảnh hưởng lớn, cần xem thêm **loại lỗi, mức độ nghiêm trọng, bias của mẫu và khả năng khắc phục**, không chỉ một tỷ lệ chung.

### 19.3. Đặt ngưỡng cảnh báo có lý do

Ngưỡng freshness, tolerance, mismatch hoặc SLA cần dựa trên **nghiệp vụ, rủi ro, tải hệ thống, nghĩa vụ và bằng chứng**. Trạng thái giao trong một chuyến giao đang diễn ra có thể cần cập nhật thường xuyên hơn một địa chỉ liên hệ phục vụ thông báo định kỳ. Không sao chép một con số “5 phút” cho mọi hệ thống mà không đánh giá ý nghĩa.

## 20. Kiểm thử accuracy và data minimization end-to-end

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Nhập số điện thoại đúng format nhưng không thuộc người nhận hiện tại | Không gán trạng thái identity verified chỉ từ regex |
| Người dùng đổi địa chỉ cho một đơn đang xử lý | Có quyền, valid time, version và propagation |
| Client giả `verification_status=VERIFIED` | Backend dùng trạng thái xác minh từ nguồn tin cậy |
| User tenant A sửa record của tenant B | DENY, không lộ metadata nhạy cảm |
| Hai khách có cùng tên | Dedup không tự merge nếu thiếu căn cứ |
| Event địa chỉ cũ đến sau event mới | Consumer không ghi đè version hiện hành sai |
| Event correction bị gửi lặp | Idempotent, không tạo nhiều hành động hoặc thông báo sai |
| Số tiền được chuyển đơn vị/locale | Không sai dấu thập phân, tiền tệ hoặc timezone |
| Carrier báo trạng thái mâu thuẫn | Có quy tắc xử lý hoặc REVIEW_REQUIRED, không chọn tùy tiện |
| Cache chưa invalidate sau correction | Đường đọc quan trọng không dùng bản stale trái policy |
| Search vẫn trả snippet cũ chứa PII | Có reindex/ACL và kiểm tra correction propagation |
| RAG dùng chunk của tài liệu đã sửa | Context không dùng claim stale và vẫn đúng quyền |
| AI trả sự kiện không có nguồn | Output không tự được nâng thành verified record |
| OCR đọc sai số tiền với confidence cao | Cross-check/human review khi policy yêu cầu |
| Nhân viên Support yêu cầu giấy tờ không cần để sửa địa chỉ | Workflow ưu tiên phương án xác minh ít dữ liệu |
| Sửa nhãn nhầm làm hạ quyền tài liệu | Chặn đường chia sẻ chưa được phê duyệt, audit theo scope |
| DLQ chứa old/new PII trong correction event | Lỗi contract bị phát hiện, không lưu raw vô cớ |
| Export CSV sau khi người dùng sửa dữ liệu | Bản export mới dùng version hợp lệ, field scope đúng |
| Đối tác vẫn dùng số điện thoại cũ | Có correction notice hoặc chặn/refetch theo hợp đồng |
| Backup restore trước correction | Reapply corrections, ACL, label và xóa trước mở truy cập |
| Data test dùng snapshot production | Ngăn hoặc xử lý ngoại lệ hợp lệ; synthetic mặc định |
| Log request correction chứa giá trị thô | Negative test thất bại, sửa logging |
| Yêu cầu sửa bị từ chối | Có reason và kênh xem xét lại theo nghĩa vụ áp dụng |
| Mở rộng kiểm tra accuracy bằng AI provider mới | Cần review purpose, data exposure và recipient trước khi bật |

### 20.1. Kiểm thử vận hành

Bên cạnh correctness, phải đo **latency, event backlog, retry, xác suất conflict, tải của nguồn xác minh, thời gian khôi phục, số ticket review quá hạn và tỷ lệ nghiệp vụ hoàn thành**. Một yêu cầu xác minh quá phức tạp có thể khiến người dùng bỏ cuộc hoặc chuyển sang kênh không được kiểm soát; cần cân bằng rủi ro và nhu cầu hợp lệ, không bỏ tính chính xác.

## 21. Governance: ai chịu trách nhiệm khi dữ liệu sai?

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business/Product owner** | Định nghĩa độ đúng phù hợp mục đích, tác động của sai số |
| **Data owner** | Chấp thuận quy tắc accuracy, nguồn và quyền sửa trong phạm vi |
| **Data steward** | Field definitions, inventory, provenance, DQ rules, reconciliation |
| **Data producer** | Gửi giá trị đúng theo contract và xác thực nguồn |
| **Data consumer** | Kiểm tra version, purpose, scope; không tự dùng bản stale |
| **Security** | Ngăn sửa trái phép, kiểm soát tính toàn vẹn và lộ dữ liệu khi correction |
| **Privacy/Legal/Compliance** | Nghĩa vụ accuracy, quyền sửa và thông báo bên nhận khi áp dụng |
| **Engineering/Data platform** | Schema, validation, concurrency, correction event, lineage |
| **AI/ML team** | Eval, nguồn trích, kiểm soát suy luận, phiên bản index/dataset |
| **SRE/Operations** | Metrics, DLQ, cache, backup restore, incident, propagation SLO |
| **Reviewer được ủy quyền** | Phân xử trường mơ hồ, có lý do và bằng chứng vừa đủ |
| **Đối tác/bên nhận** | Sử dụng phiên bản/thuộc tính đúng và phản hồi correction theo thỏa thuận |

### 21.1. Các trigger cần đánh giá lại

- Thay data source, biểu mẫu nhập, định nghĩa trường, locale hoặc đơn vị.
- Thêm partner/provider, consumer, SDK, API, CDC hoặc topic mới.
- Thêm AI inference, RAG, OCR, training hoặc score dẫn xuất.
- Đổi mục đích, label/category, rule xác minh, thời hạn lưu hoặc phạm vi quyền.
- Có nhiều yêu cầu sửa cùng loại, merge nhầm, mismatch, khiếu nại hoặc sự cố.
- Cập nhật schema, thay quy tắc version/order, cơ chế cache hoặc restore.
- Thay nghĩa vụ áp dụng, kênh hỗ trợ cá nhân hoặc quy trình xử lý dispute.

### 21.2. Dữ liệu không đủ tin cậy phải được dùng thế nào?

Không phải mọi dữ liệu chưa verified đều phải xóa hoặc cấm hoàn toàn. Có thể lưu **trạng thái, nguồn và giới hạn sử dụng**: dùng làm gợi ý UX nhưng **không đủ làm căn cứ cho quyết định rủi ro cao**, hoặc yêu cầu xác nhận trước khi gửi cho đối tác. Hãy ghi rõ chính sách theo purpose; đừng mặc định “UNVERIFIED = PUBLIC” hoặc “UNVERIFIED = FALSE”.

## 22. Case study: sai số liên hệ trong quy trình giao hàng

**Bối cảnh:** một nền tảng có CustomerProfile, OrderService, ShipmentService, Broker, carrier API và Support AI. Người nhận sửa số điện thoại trên **đơn SHP-204** vào lúc 09:00. UI lưu số mới ở CustomerProfile nhưng **ShipmentService vẫn giữ số cũ** vì hệ thống chỉ cập nhật hồ sơ chung. Event `ShipmentAssigned` chứa nguyên customer object đi tới carrier, DLQ và BI. Cache của Support giữ 24 giờ. Một agent AI dùng RAG index ticket cũ để trả lời. Số cũ giờ thuộc người khác; carrier đã gửi SMS tiết lộ chi tiết đơn. Đối tác chưa có cơ chế nhận correction; staging replay event production.

### 22.1. Tìm lỗi ở từng tầng

| Tầng | Lỗi | Thay đổi cần thiết |
| --- | --- | --- |
| **Khái niệm dữ liệu** | Lẫn liên hệ profile với liên hệ của đơn | Field definition và source of record theo use case |
| **Thu thập** | UI cho sửa nhưng không nói rõ đơn nào áp dụng | Giao diện hiển thị scope, xác nhận đúng đơn |
| **Ghi cập nhật** | Chỉ sửa CustomerProfile, không cập nhật Shipment | Correction transaction/workflow theo domain |
| **Event** | Gửi full object thay DTO tối thiểu | Gửi invalidate/version và field theo recipient được phép |
| **Consumer/Carrier** | Không kiểm tra version và quyền assignment | Revalidate khi liên hệ, xử lý correction và revoke |
| **Cache/Search** | Dữ liệu cũ không bị invalidate | Version-aware TTL/reindex |
| **Support AI** | Sử dụng ticket cũ như dữ liệu hiện hành | Grounding từ shipment status/contact đúng quyền |
| **BI** | Nhận số điện thoại không phục vụ báo cáo | Bỏ PII khỏi event và warehouse |
| **DLQ/backup** | Giữ payload cũ không rõ hạn | Retention, ACL, replay/restore control |
| **Staging** | Dùng PII production | Synthetic test data và loại đường copy mặc định |

### 22.2. Thiết kế đề xuất

1. Tách **contact cho profile** và **contact cho shipment cụ thể**, kèm định nghĩa ai được sửa và thời điểm hiệu lực.
2. Khi người nhận gửi đề nghị sửa, xác minh quyền đối với shipment và bằng chứng phù hợp; không tự yêu cầu giấy tờ nếu chỉ cần xác nhận kênh.
3. Commit thay đổi ở nguồn nghiệp vụ với **version tăng**; ghi verification method và time, không log raw số.
4. Gửi `ShipmentContactCorrected` **không chứa toàn bộ profile** tới consumer cần invalidate; carrier tra cứu liên hệ hợp lệ theo quyền hoặc nhận DTO tối thiểu qua kênh phù hợp.
5. Chặn consumer dùng event v12 khi nguồn đã v14; có idempotency và reconciliation.
6. Giảm TTL cache, invalidation search/index, xem xét summary AI cũ có cần tái sinh hoặc đánh dấu không còn hợp lệ.
7. Điều phối xử lý với bên nhận, đánh giá sự cố rò dữ liệu và nghĩa vụ thông báo khi áp dụng.
8. Kiểm tra retention/xóa của DLQ, BI, export, log, test và backup; không giả định xóa source đã xóa mọi bản.
9. Dùng negative tests cho sai tenant, client giả verified, event trễ, full profile trong log, replay cũ và backup restore.
10. Đo **time-to-correct, propagation lag, stale-use, leakage incidents và tỷ lệ giao thành công** để tránh bảo mật làm gián đoạn công việc hợp lệ.

### 22.3. Kết luận từ tình huống

Sai số liên hệ không phải lỗi riêng của một ô form. Nó có thể lan thành **lỗi định danh người nhận, sai sharing policy, sử dụng sai mục đích và bản sao khó thu hồi**. Data accuracy phải gắn với **nguồn có thẩm quyền, version, identity/tenant checks, correction workflow và data minimization** ở toàn bộ pipeline.

## 23. Bài tập thực hành

**Đề bài.** Một nền tảng quản lý nhân sự sử dụng email cá nhân và địa chỉ để gửi thông báo. Dữ liệu do người dùng tự nhập, đội HR chỉnh sửa bằng CSV import, một SaaS tính lương nhận bản export hàng tuần, search index cập nhật 24 giờ/lần và dashboard AI tạo tóm tắt hồ sơ. Có hai nhân viên trùng tên; một file CSV đã gộp nhầm ID và hai hồ sơ bị liên kết. Hệ thống có trường `verified=true` ở cấp record dù chưa xác minh email hiện hành, nhưng không có `valid_at`, provenance, correction history hoặc xử lý bên nhận. Một người yêu cầu sửa địa chỉ và giải thích lý do hai hồ sơ bị gộp.

### 23.1. Câu hỏi

1. Phân biệt lỗi **accuracy, validity, uniqueness, timeliness, integrity** trong bối cảnh này.
2. Xác định nguồn phù hợp cho **email liên hệ hiện hành, dữ liệu tính lương lịch sử và trạng thái tài khoản**.
3. Vì sao không thể sửa bằng cách gán cùng một `verified=true` cho toàn record?
4. Thiết kế correction workflow cho hồ sơ bị merge nhầm, gồm phân quyền và bằng chứng tối thiểu.
5. Liệt kê bản sao/consumer cần được cập nhật hoặc rà soát.
6. Thiết kế DTO/export tối thiểu cho SaaS tính lương theo mục đích thực tế.
7. Đề xuất quy tắc versioning và cách xử lý file CSV import lỗi hoặc event cũ đến muộn.
8. Nêu ít nhất tám negative tests và bộ metric thể hiện cả accuracy lẫn privacy.
9. Xác định trường hợp cần người có thẩm quyền hoặc privacy/legal đánh giá, thay vì AI tự hợp nhất/sửa.

### 23.2. Đáp án định hướng

**Các chiều chất lượng:** email đúng format không bảo đảm đúng người (validity ≠ accuracy); hai nhân viên cùng tên không là duplicate (uniqueness); search 24 giờ có thể stale (timeliness); một file CSV join nhầm ID làm hỏng quan hệ (integrity và accuracy). Trường `verified=true` không cho biết trường nào, nguồn nào, thời điểm nào được xác minh.

**Nguồn và thời gian:** email liên hệ hiện hành cần cơ chế cập nhật/xác nhận theo purpose; dữ liệu tính lương có thể cần giữ snapshot lịch sử được duyệt; trạng thái tài khoản nằm ở IAM/HR source có thẩm quyền. Không lấy file CSV mới nhất làm sự thật cho mọi trường.

**Correction:** xác định hai asset riêng và phạm vi ảnh hưởng, bảo vệ quyền của người yêu cầu, đối chiếu nguồn phù hợp, khôi phục các liên kết sai có version/provenance, không sửa bằng thao tác bulk thiếu review. Chỉ lưu bằng chứng cần thiết và có đường xem xét lại.

**Downstream:** payroll SaaS, HR API, notification service, search index, cache, báo cáo AI, event queue/DLQ, export, log, staging và backup. Không phải mọi nơi đều cần raw new value; một số chỉ cần invalidate hoặc refetch theo quyền.

**Minimization:** SaaS tính lương chỉ nhận trường cần theo hợp đồng và nghĩa vụ đã duyệt, trong phạm vi nhân viên và kỳ hợp lệ; không tự đưa hồ sơ sức khỏe, nội dung hỗ trợ hoặc địa chỉ cá nhân nếu không liên quan. Version và lịch giữ riêng cho file export.

**Test:** hai người trùng tên không merge; CSV sai tenant/ID bị chặn; client tự đặt verified; sửa old version gây conflict; event cũ không ghi đè; AI summary không khẳng định hồ sơ sai; cache stale có chặn đối với tác vụ nhạy cảm; export thêm field ngoài allowlist bị chặn; log không chứa full PII; restore không hồi sinh liên kết sai. Metric gồm mismatch, time-to-correct, propagation latency, false merge, stale-use, accuracy mẫu và số bản sao nhạy cảm.

**Review:** HR/data owner chịu trách nhiệm nghĩa nghiệp vụ; steward quản lý schema và nguồn; Security xem quyền/tính toàn vẹn; Privacy/Legal kiểm tra nghĩa vụ và quyền của người liên quan; người có thẩm quyền xác minh những trường mơ hồ, không để mô hình tự sửa hồ sơ quan trọng.

## 24. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Phương án phù hợp |
| --- | --- | --- |
| “Đúng regex là dữ liệu đúng” | Cú pháp không chứng minh đúng người/đúng sự thật | Tách validation với verification |
| “Có chữ ký số nghĩa là mọi giá trị đúng” | Chữ ký xác thực nguồn/toàn vẹn theo cơ chế, nguồn có thể nhập sai | Provenance + nghiệp vụ xác minh |
| “Bản mới nhất theo received_at là đúng” | Event có thể đến trễ hoặc backdated | Valid time, version và domain ordering |
| “Thu giấy tờ nhiều hơn làm accuracy cao hơn” | Tăng dữ liệu nhạy cảm mà chưa chắc cần | Xác minh tối thiểu theo hậu quả |
| “AI confidence cao nên không cần review” | Confidence không tự được hiệu chuẩn cho mọi ca | Eval, threshold có căn cứ, human review |
| “Một cờ verified cho mọi field là đủ” | Trường khác nguồn/thời điểm/assurance | Verification scope và provenance |
| “Xóa bản sai cũ là luôn đúng” | Có bản lịch sử hợp lệ cần giữ theo mục đích/nghĩa vụ | Version/correction record và retention |
| “Sửa ở database nghĩa là mọi người dùng bản mới” | Cache, event, export, đối tác, AI/BI còn stale | Propagation/reconciliation và evidence |
| “Một người được sửa hồ sơ mình thì được sửa mọi record” | Quyền theo subject/tenant/field/action | Workflow có xác thực và review |
| “Dữ liệu đã nén/mã hóa thì an toàn để gửi khi correction” | Consumer vẫn có thể nhận raw PII và bản sao | Event DTO tối thiểu, người nhận có quyền |
| “Accuracy tốt nghĩa là luôn thu tối đa độ chi tiết” | Độ chi tiết dư làm tăng rủi ro | Fit-for-purpose precision |
| “Không có khiếu nại nghĩa là accuracy 100%” | Người dùng có thể chưa biết sai hoặc khó phản hồi | Sampling, reconciliation, đường sửa rõ |
| “Xóa chatbot history là model đã quên” | Embedding, cache, train/eval, provider và backup có thể còn | Data map, deletion workflow, kiểm chứng |
| “Cứ tự động sửa mọi anomaly” | False positive có thể gây hại lớn | Review, rollback và audit khi cần |

## 25. Checklist triển khai Data accuracy

- [ ] Đã định nghĩa **accuracy theo use case và hậu quả**; không dùng một điểm chung cho mọi trường.
- [ ] Phân biệt accuracy, validity, completeness, consistency, timeliness, uniqueness và integrity.
- [ ] Có **field-purpose matrix**, xác định giá trị/độ chi tiết thực sự cần.
- [ ] Mỗi trường quan trọng có owner, định nghĩa, source of record và nguồn xác minh phù hợp.
- [ ] Có source version, valid/event time và observed/recorded time khi nghiệp vụ cần.
- [ ] Không coi một cờ verified chung là đủ cho mọi trường hoặc mọi mục đích.
- [ ] Validation, verification, dispute và correction có trạng thái khác nhau.
- [ ] Không lấy confidence của detector/AI làm sự thật mà không hiệu chuẩn và kiểm chứng.
- [ ] Identity resolution, join và dedup được kiểm thử trên trường hợp tên trùng, tenant khác và record mơ hồ.
- [ ] Correction workflow có quyền, mục đích, chứng cứ tối thiểu, lý do và cơ chế xem xét lại.
- [ ] Những sửa đổi quan trọng được version/transaction/append correction phù hợp với nghĩa vụ giữ.
- [ ] Correction event **không gửi raw PII rộng hơn mức người nhận cần**.
- [ ] Consumer xử lý idempotent, event trễ, race và stale version theo domain.
- [ ] API, cache, search, index, message, BI, AI/RAG, đối tác và export có cơ chế xử lý correction.
- [ ] Có SLO/kiểm tra propagation; dữ liệu stale không được dùng cho tác vụ rủi ro cao trái policy.
- [ ] Accuracy của nhãn phân loại được review riêng với accuracy của nội dung nghiệp vụ.
- [ ] Dữ liệu OCR/ASR/AI có phân biệt nguồn, trích xuất, suy luận và verified fact.
- [ ] Privacy notice, điều kiện xử lý, quyền sửa, chia sẻ và retention được review khi áp dụng.
- [ ] Không thu thêm ảnh giấy tờ/biometric/GPS chỉ để khắc phục lỗi form nếu có cách ít dữ liệu hơn.
- [ ] Log, tracing, DLQ và ticket review không lưu old/new PII thừa.
- [ ] Retention/xóa áp vào dữ liệu hiện hành, lịch sử, evidence, bản dẫn xuất và bên nhận theo chính sách.
- [ ] Backup/restore có bước áp lại correction, quyền, nhãn và xóa trước khi mở hệ thống.
- [ ] Staging/test dùng synthetic data; có test lỗi nhập, race, trễ event, sai tenant và phản đối.
- [ ] Metrics nêu rõ mẫu số, nguồn kiểm tra, trường hợp chưa xác minh và giới hạn của kết quả.
- [ ] Có owner, review trigger và xử lý sự cố khi độ chính xác sai gây hậu quả hoặc lộ dữ liệu.

**Ghi nhớ:** Data accuracy không phải chỉ là **cột đúng định dạng hoặc một cờ verified**. Nó là khả năng chứng minh một giá trị, quan hệ hoặc nhận định **đúng đối tượng, đúng mục đích và đúng thời điểm**, với nguồn gốc, mức xác minh và cơ chế xử lý sai lệch phù hợp. Trong hệ thống được thiết kế theo classification và minimization, giữ dữ liệu chính xác phải đi cùng **không thu thêm thông tin không cần, không sửa vượt quyền, không lan truyền bản sai, không giữ bản cũ vô hạn và không dùng kết quả AI chưa được xác minh như sự thật**. Thành công được đo bằng tính đúng của nghiệp vụ, khả năng sửa, mức dữ liệu phơi lộ và bằng chứng thực thi toàn vòng đời.
