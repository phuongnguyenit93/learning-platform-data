# Review label tự động: rà soát nhãn phân loại cho dữ liệu phi cấu trúc

## 1. Vì sao nhãn tự động cần được review?

Trong chương **Dữ liệu phi cấu trúc**, tài sản cần bảo vệ không chỉ nằm trong các cột database được khai báo sẵn. Tổ chức còn lưu **tài liệu văn bản, email, tin nhắn, PDF, ảnh chụp, tệp đính kèm, bản ghi âm, nội dung ghi chú và các file cộng tác**. Các tài sản này có nội dung thay đổi liên tục, không tuân theo một schema ổn định và có thể trộn nhiều mức nhạy cảm trong cùng một file.

Hệ thống có thể gợi ý nhãn bằng quy tắc, bộ phát hiện dữ liệu cá nhân, bộ quét secret, OCR hoặc mô hình phân loại. Tuy nhiên, **nhãn được máy đề xuất không phải luôn là nhãn đúng**. Chẳng hạn:

- Một tài liệu hướng dẫn nội bộ có chuỗi giống số thẻ nhưng thực chất chỉ là dữ liệu mẫu, gây cảnh báo sai.
- Một ảnh chụp hợp đồng có chữ nhỏ hoặc bị che một phần khiến OCR bỏ sót thông tin nhạy cảm.
- Một báo cáo chứa tên người, địa chỉ và lịch sử giao dịch ở nhiều trang có thể cần mức bảo vệ cao hơn nhãn suy từ trang đầu.
- Một bảng tổng hợp đã được duyệt công bố vẫn bị gắn nhãn cao do kế thừa nhãn nguồn mà chưa đánh giá đầu ra.

**Review label tự động** là quy trình **kiểm tra, xác nhận, điều chỉnh hoặc chuyển cấp xử lý các nhãn do hệ thống tự động đề xuất**. Nó kết hợp quy tắc chính sách, bằng chứng kỹ thuật và đánh giá của người có thẩm quyền để quyết định nhãn nào áp dụng cho tài sản tại một phiên bản cụ thể.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, review này kết nối **kiểm kê → đánh giá nội dung và ngữ cảnh → nhãn nhạy cảm → kiểm soát truy cập, masking, giới hạn thu thập/chia sẻ, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử**.

> **Nguyên tắc:** Không coi kết quả phân loại của máy là phê duyệt cuối cùng cho mọi trường hợp. Độ tin cậy của mô hình, phạm vi nội dung đã quét và mức ảnh hưởng nếu nhãn sai phải được xem xét trước khi tự động mở quyền hoặc hạ mức bảo vệ.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt việc **phát hiện tín hiệu nhạy cảm**, **đề xuất nhãn**, **review** và **áp dụng control**.
2. Thiết kế chính sách review có tiêu chí chuyển người xử lý, ưu tiên và người chịu trách nhiệm rõ ràng.
3. Đánh giá false positive, false negative, độ bao phủ, ngưỡng tin cậy và tác động của lỗi.
4. Bảo vệ nội dung, đoạn trích, metadata và lịch sử quyết định trong luồng tự động phân loại.
5. Kiểm tra kết quả trên tài liệu, PDF scan, ảnh, email và file đính kèm bằng tình huống thực tế.
6. Gắn review với phiên bản tài sản, data map, retention, chia sẻ, kiểm toán và vòng đời thay đổi.

## 2. Phân biệt nhận diện, đề xuất nhãn, review và thực thi

Một pipeline hoàn chỉnh không chỉ gọi một mô hình rồi gắn nhãn cho file.

| Giai đoạn | Đầu vào | Đầu ra | Câu hỏi cần kiểm soát |
| --- | --- | --- | --- |
| **Khám phá/kiểm kê** | File, email, object storage, thư mục cộng tác và bản sao. | Danh sách tài sản, chủ sở hữu, vị trí và định dạng. | Có bỏ sót file, attachment hoặc bản scan không? |
| **Trích xuất/nhận diện nội dung** | Văn bản, PDF, ảnh, OCR, metadata, transcript được phép. | Các phần nội dung có thể phân tích. | Phần nào đã đọc được, phần nào lỗi hoặc chưa được kiểm tra? |
| **Phát hiện tín hiệu (detection)** | Nội dung và ngữ cảnh đã trích xuất. | Tín hiệu như secret, dữ liệu cá nhân, điều khoản nội bộ, kết hợp định danh. | Tín hiệu có phải dữ liệu thật, dữ liệu mẫu hay trường hợp đặc biệt? |
| **Đề xuất nhãn (suggestion)** | Tín hiệu, ngưỡng và chính sách. | Nhãn đề xuất, lý do, độ tin cậy và phiên bản detector. | Có đủ căn cứ và ngữ cảnh để chọn mức? |
| **Review/approval** | Đề xuất, ảnh hưởng dự kiến và bằng chứng tối thiểu. | Xác nhận, đổi nhãn, yêu cầu phân tích thêm hoặc chuyển cấp. | Ai có thẩm quyền duyệt? Cần bảo vệ tạm ra sao? |
| **Thực thi (enforcement)** | Nhãn đã được xử lý theo policy và phạm vi sử dụng. | Quyền, DLP, điều kiện chia sẻ, log, retention hoặc hạn chế xử lý. | Control có áp dụng thật ở các hệ thống lưu và bản sao không? |
| **Theo dõi thay đổi** | Phiên bản file, quyền và nội dung mới. | Yêu cầu quét/review lại, audit, số liệu chất lượng. | Nhãn và control có còn phù hợp sau chỉnh sửa không? |

**Detection không đồng nghĩa classification.** Việc phát hiện chuỗi giống số điện thoại không tự chứng minh file thuộc mức Confidential. Ngược lại, một kế hoạch thương mại có thể rất nhạy cảm dù không chứa số điện thoại, email hay từ khóa dễ nhận diện.

**Classification cũng không đồng nghĩa authorization.** Nhãn mô tả yêu cầu bảo vệ; việc người nào được đọc còn cần **mục đích, vai trò, đối tượng, điều kiện chia sẻ và chính sách thực thi**. Một file có nhãn Internal không có nghĩa mọi nhân viên đều được xem.

## 3. Đặc điểm của dữ liệu phi cấu trúc làm review khó hơn

### 3.1. Nội dung đa định dạng và chất lượng trích xuất

Một file có thể chứa văn bản, bảng, ảnh chụp màn hình, trang scan, biểu đồ, chữ viết tay và nội dung trong phần đính kèm. Bộ quét text trực tiếp sẽ bỏ sót chữ nằm trong ảnh; OCR có thể sai khi chữ nhỏ, xoay, nhòe hoặc trộn ngôn ngữ. Việc **không phát hiện dữ liệu nhạy cảm** khi trích xuất thất bại **không phải bằng chứng dữ liệu an toàn**.

### 3.2. Ngữ cảnh và thông tin phi văn bản

Một ảnh chụp bảng điều khiển có thể lộ thông tin qua **mã QR, hình nền, tên tab, địa chỉ URL, token hoặc thông báo trên giao diện**. Một bảng tính nhúng trong tài liệu có thể có cell bị ẩn. Một file có thuộc tính metadata, comment, revision history hoặc tên file nhạy cảm dù thân tài liệu nhìn thấy ít nội dung.

### 3.3. File tổng hợp nhiều mức nhạy cảm

Một báo cáo có phần mở đầu được phép công bố và phụ lục chứa dữ liệu khách hàng. Một email có nội dung thường ngày nhưng đính kèm hợp đồng bảo mật. Cần xác định **đơn vị phân loại**: đoạn, trang, attachment, file, thư mục hoặc tập tài sản; sau đó áp dụng quy tắc nhãn ở cấp tổng thể theo chính sách.

### 3.4. Phiên bản và đường chia sẻ

File được sửa, nhận thêm bình luận, sao chép sang hệ thống khác hoặc xuất PDF có thể tạo **phiên bản và bản sao mới**. Nhãn của phiên bản cũ không tự chứng minh nội dung mới vẫn tương đương. Review cần gắn với phiên bản hoặc dấu nhận diện nội dung để không dùng lại quyết định lỗi thời.

### 3.5. Thông tin mới do kết hợp

Hai tài liệu riêng có thể chứa các mảnh thông tin bổ sung; khi ghép thành hồ sơ tổng hợp, mức độ ảnh hưởng nếu lộ có thể tăng. Một tài liệu đã được bỏ tên người vẫn có thể nhận diện lại khi kết hợp ngày, vị trí hoặc mã tham chiếu. Vì vậy, đánh giá nhãn cần xét **aggregate impact**, không chỉ đếm số từ khóa khớp.

## 4. Những phương pháp tự động đề xuất nhãn

| Phương pháp | Điểm mạnh | Giới hạn cần review |
| --- | --- | --- |
| **Quy tắc theo vị trí/nguồn** | Dễ giải thích; biết tài liệu đến từ kho hợp đồng, khu vực vận hành hoặc nhóm dự án. | Vị trí không bảo đảm nội dung: tài liệu có thể bị dán nhầm hoặc đổi mục đích. |
| **Từ khóa/từ điển** | Phát hiện nhanh thuật ngữ, nhãn văn bản và mẫu quy định nội bộ. | Dễ sai với dữ liệu giả, từ đồng nghĩa, ngữ cảnh phủ định và tài liệu đa ngôn ngữ. |
| **Regex/định dạng có kiểm tra** | Hữu ích cho một số chuỗi có cấu trúc như mã định danh hoặc key pattern. | Khớp mẫu không chứng minh giá trị thật; dễ bỏ sót định dạng khác. |
| **DLP/secret scanner** | Nhận diện nhiều loại thông tin và secret theo bộ luật chuyên biệt. | Cần kiểm tra độ chính xác, khả năng phân biệt token mẫu/token thật và khả năng xử lý file nhị phân. |
| **NER/phân loại văn bản** | Dò thực thể, chủ đề và ngữ cảnh ở văn bản dài. | Có false positive/negative, giới hạn ngôn ngữ/ngành và lệch dữ liệu huấn luyện. |
| **OCR/nhận diện đa phương thức** | Đọc nội dung trong ảnh và PDF scan khi khả thi. | Bỏ sót chữ khó đọc, biểu đồ, hình chụp; cần báo mức độ bao phủ. |
| **LLM hoặc bộ phân loại ngữ nghĩa** | Có thể suy luận theo ngữ cảnh, tài liệu chứa thông tin nhạy cảm không theo mẫu. | Có thể đưa ra nhãn/lý do sai, bị ảnh hưởng bởi nội dung độc hại trong tài liệu, chi phí và rủi ro gửi dữ liệu đến provider. |
| **Kết hợp nhiều tín hiệu** | Tận dụng vị trí, detector, metadata và ngữ cảnh nghiệp vụ. | Cần quản lý ưu tiên, xung đột, phiên bản, ngưỡng và căn cứ khi ra quyết định. |

### Không có detector nào là “nguồn sự thật” độc lập

Mô hình có thể rất tự tin nhưng vẫn sai. Một file không có kết quả OCR có thể chưa được đọc chứ không phải không nhạy cảm. Một regex báo nhiều lần trùng khớp vẫn có thể chỉ là một chuỗi mẫu được sao chép nhiều nơi.

Với công cụ bên ngoài hoặc mô hình AI, phải xem **điều kiện truyền và sử dụng dữ liệu đầu vào**, nơi lưu prompt/trích đoạn, log, quyền truy cập, thời hạn giữ và việc dùng lại dữ liệu để huấn luyện theo hợp đồng/chính sách áp dụng. Không chuyển tài liệu nhạy cảm sang dịch vụ chỉ để lấy nhãn khi mục đích và kênh xử lý chưa được phê duyệt.

## 5. Quy tắc ưu tiên nhãn, kế thừa và trạng thái review

Giả sử tổ chức dùng thang **Public → Internal → Confidential → Restricted** như một ví dụ minh họa; mức thực tế phải theo chính sách đã phê duyệt. Cần tách **nhãn đề xuất**, **trạng thái quyết định** và **chính sách bảo vệ tạm thời**.

| Thành phần | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| **suggested_label** | Confidential | Kết quả sơ bộ từ công cụ. |
| **review_status** | pending_review | Chưa được người có thẩm quyền xác nhận. |
| **effective_protection** | restricted_pending_resolution | Bảo vệ tạm theo quy tắc rủi ro cho đến khi đánh giá xong. |
| **approved_label** | Chưa có | Nhãn đã được chấp thuận bởi owner hoặc người được ủy quyền. |
| **decision_reason** | secret_pattern_in_appendix | Lý do và thông tin cần kiểm tra, không chứa secret thô. |

**Không tự động mở quyền chỉ vì công cụ đề xuất nhãn thấp.** Với nhãn đề xuất thấp nhưng tài liệu trước đó được bảo vệ chặt, việc hạ nhãn cần có điều kiện và thẩm quyền riêng. Khi phát hiện tín hiệu nghiêm trọng như secret sản xuất có thể còn hiệu lực, có thể yêu cầu **hạn chế chia sẻ ngay và chuyển xử lý**, đồng thời xác minh tín hiệu bằng quy trình an toàn.

### Quy tắc tổng hợp ở cấp file

Một cách thiết kế thận trọng là kế thừa mức bảo vệ mạnh hơn trong các thành phần đã phát hiện cho file tổng, sau đó cho phép review dựa trên bối cảnh. Nhưng **không dùng phép lấy mức cao nhất một cách máy móc cho mọi đầu ra dẫn xuất**: báo cáo tổng hợp đã loại định danh có thể cần đánh giá khác với nguồn. Ngược lại, join nhiều phần có thể làm nhãn phải tăng lên.

Quy tắc theo thư mục cũng phải ghi rõ: tài sản mới vào thư mục Confidential có thể được **bảo vệ như Confidential cho đến khi được review**, nhưng không thể suy file nào trong thư mục Public đều an toàn nếu có người đưa nhầm dữ liệu nhạy cảm vào đó.

## 6. Thiết kế quy trình review label tự động

~~~mermaid
flowchart TD
    A["File mới hoặc nội dung thay đổi"] --> B["Inventory và xác thực loại file"]
    B --> C["Trích xuất text/OCR/metadata theo policy"]
    C --> D{"Có lỗi hoặc thiếu bao phủ?"}
    D -- "Có" --> E["Đánh dấu incomplete, bảo vệ tạm"]
    D -- "Không" --> F["Chạy detector và tạo đề xuất"]
    E --> G["Hàng đợi review theo mức ưu tiên"]
    F --> H{"Tín hiệu rủi ro cao / xung đột / confidence thấp?"}
    H -- "Có" --> G
    H -- "Không" --> I{"Policy cho phép xử lý tự động?"}
    I -- "Có" --> J["Áp nhãn theo quy tắc và lưu evidence"]
    I -- "Không" --> G
    G --> K["Reviewer xem bằng chứng tối thiểu"]
    K --> L{"Quyết định"}
    L -- "Chấp thuận" --> J
    L -- "Chỉnh nhãn" --> M["Phê duyệt nhãn khác và ghi lý do"]
    L -- "Chưa đủ thông tin" --> N["Chuyển cấp / phân tích bổ sung"]
    N --> G
    J --> O["Cập nhật quyền, DLP, chia sẻ, retention"]
    M --> O
    O --> P["Đối soát và theo dõi thay đổi"]
    P --> A
~~~

### Các bước nghiệp vụ cụ thể

1. **Phát hiện và đăng ký tài sản:** tạo ID, xác định loại file, vị trí, owner và trạng thái chia sẻ hiện tại. Không bỏ qua attachment hoặc object bị đổi tên phần mở rộng.
2. **Trích xuất có kiểm soát:** chỉ dùng phương thức parser/OCR được cho phép; kiểm tra định dạng thật, lỗi, giới hạn dung lượng, số trang và phần nội dung chưa quét.
3. **Phát hiện tín hiệu:** ghi loại detector, phiên bản, mức tin cậy, vị trí tín hiệu và lý do không chứa dữ liệu thô nếu không cần.
4. **Tạo đề xuất:** áp quy tắc ánh xạ từ tín hiệu sang nhãn và mức độ bảo vệ; ghi xung đột giữa detector/nhãn hiện hành.
5. **Định tuyến review:** ưu tiên tài liệu có tác động cao, sắp chia sẻ ra ngoài, có kết quả không chắc chắn hoặc chưa đọc hết nội dung.
6. **Người có thẩm quyền ra quyết định:** xác nhận nhãn, sửa nhãn hoặc chuyển cấp, chỉ ra lý do và phạm vi phiên bản được duyệt.
7. **Thực thi:** đồng bộ nhãn với hệ thống lưu trữ, DLP, quyền chia sẻ, index, bản xuất, công cụ cộng tác và bản sao có liên quan theo khả năng kỹ thuật.
8. **Kiểm chứng và tái đánh giá:** xác minh control thật, theo dõi thay đổi nội dung, quyền và chất lượng detector; mở lại review khi điều kiện thay đổi.

**Trạng thái không chắc chắn phải hiển thị rõ**. Một trạng thái như “scan_failed” hoặc “requires_review” không được tự chuyển thành Public chỉ vì pipeline hoàn thành mà không tìm thấy tín hiệu.

## 7. Khi nào cần con người review?

Không thể review thủ công toàn bộ mọi tệp ở quy mô lớn, nhưng cũng không nên **cho phép tự động hạ mọi nhãn**. Hãy thiết kế bộ quy tắc dựa trên rủi ro.

| Tình huống | Hành động đề xuất | Lý do |
| --- | --- | --- |
| Quét phát hiện secret đặc quyền có thể còn hiệu lực. | Hạn chế chia sẻ theo policy và chuyển review/ứng cứu phù hợp. | Hậu quả khi bỏ sót có thể rất lớn. |
| File chưa được OCR đầy đủ hoặc parser lỗi. | Giữ mức bảo vệ tạm và yêu cầu xử lý thiếu bao phủ. | Không có dữ liệu để kết luận an toàn. |
| Hai detector đề xuất Internal và Restricted. | Review xung đột; chưa hạ nhãn. | Cần hiểu ngữ cảnh, nội dung thực và tác động. |
| Hệ thống đề xuất hạ Confidential xuống Public. | Bắt buộc quy trình phê duyệt hạ nhãn theo thẩm quyền. | Có khả năng công bố dữ liệu chưa được cho phép. |
| File routine với loại/nguồn ổn định, coverage đủ và policy cho phép. | Có thể tự áp nhãn theo quy tắc; vẫn lấy mẫu kiểm tra. | Giảm chi phí review, nhưng cần đo chất lượng. |
| Tài liệu chuẩn bị gửi đối tác hoặc công bố công khai. | Kiểm tra lại phạm vi nội dung, attachment và quyền chia sẻ. | Hậu quả lỗi nhãn có thể lan rộng hoặc khó thu hồi. |
| Reviewer không có quyền xem nội dung nhạy cảm. | Chuyển người/nhóm có thẩm quyền, không mở quyền hàng loạt. | Review không phải lý do để bỏ nguyên tắc quyền tối thiểu. |

### Reviewer chịu trách nhiệm gì?

Reviewer cần xem **mục đích tài liệu, nội dung có liên quan, bằng chứng detector, ảnh hưởng nếu lộ, người nhận và quy tắc nhãn**. Họ không phải chỉ bấm “Approve” dựa trên màu sắc cảnh báo. Các trường hợp cần chuyên môn bảo mật, pháp lý, quyền riêng tư hoặc nghiệp vụ nên có đường chuyển cấp.

**Data owner** có trách nhiệm với mục đích và quyết định phân loại trong phạm vi được ủy quyền; **technical custodian** chịu trách nhiệm triển khai công cụ, quyền và đồng bộ; **security/privacy** hỗ trợ đánh giá các trường hợp đặc biệt. Phân công thực tế do tổ chức quyết định, không mặc định vai trò nội bộ là chức danh pháp lý.

## 8. Confidence, ngưỡng và chính sách không tự quyết khi thiếu chắc chắn

Điểm tin cậy do detector trả về **không tự động là xác suất kết quả đúng**. Hai mô hình có cùng score 0,90 có thể có chất lượng khác nhau; score còn phụ thuộc ngôn ngữ, định dạng, dữ liệu huấn luyện và phiên bản. Nếu dùng score làm ngưỡng, cần đánh giá và hiệu chuẩn trên dữ liệu phù hợp với hệ thống.

Ví dụ quy tắc minh họa:

~~~text
INPUT: asset, extracted_content, scan_coverage, signals

if scan_coverage is incomplete:
    mark REVIEW_REQUIRED(reason = "incomplete_scan")
    apply protective_policy_for_unreviewed_asset
else if signals include credible_active_secret_indicator:
    mark SECURITY_REVIEW_REQUIRED(reason = "possible_secret")
    restrict_sharing_per_incident_policy
else:
    proposal = classification_policy.suggest(signals, context)
    if proposal would downgrade an existing approved label:
        mark OWNER_REVIEW_REQUIRED
        keep_current_protection
    else if proposal.has_conflict_or_low_calibrated_confidence:
        mark REVIEW_REQUIRED
        apply_policy_for_uncertain_assets
    else if classification_policy.permits_automatic_decision(proposal):
        apply_proposal_with_audit
    else:
        mark REVIEW_REQUIRED
~~~

Đây là **pseudocode kiến trúc**, không phải cấu hình sử dụng được ngay. “Incompleteness” có thể là số trang quét thiếu, attachment chưa đọc, tài liệu mã hóa không có quyền mở, OCR thất bại hoặc quá giới hạn kích thước. Các ngưỡng và chính sách bảo vệ tạm phải được tổ chức quyết định dựa trên rủi ro thực tế.

### Chú ý false negative có thể đắt hơn false positive

False positive khiến tài liệu bình thường bị bảo vệ quá mức, gây chậm chia sẻ và tăng chi phí xử lý. False negative khiến tài liệu nhạy cảm bị gắn nhãn quá thấp hoặc không bị chặn khi chia sẻ, có thể làm lộ dữ liệu. Trọng số ảnh hưởng khác nhau theo loại tài sản; với secret đang hoạt động hoặc dữ liệu đặc biệt nhạy cảm, cần thận trọng hơn so với tài liệu hướng dẫn thông thường.

## 9. Thiết kế hồ sơ đề xuất và kết quả review

Một quyết định cần **truy vết được** từ asset/version, bộ nhận diện, chính sách và người duyệt, nhưng không nên nhân bản nguyên văn tài liệu nhạy cảm trong chính metadata audit.

### 9.1. Mẫu metadata YAML

~~~yaml
# Bản ghi minh họa; không phải cấu hình tự thi hành.
review_id: review-20261130-001
asset_ref: document-support-guide-042
asset_version: version-7
source_system: controlled_document_store
business_owner: support_operations
processing_purpose: classify_before_external_sharing
content_type_detected: application/pdf
extraction:
  method: text_extraction_and_ocr
  total_pages: 12
  successfully_scanned_pages: 11
  completeness: incomplete
detector_results:
  - detector: contact_information_detector
    detector_version: "2.3"
    signal_type: possible_contact_data
    location_ref: page-4
    calibrated_confidence: not_available
  - detector: secret_pattern_scanner
    detector_version: "1.8"
    signal_type: no_match_in_scanned_content
suggested_label: confidential
existing_approved_label: internal
review_status: requires_review
effective_protection: preserve_or_raise_under_pending_review_policy
reason_codes:
  - incomplete_page_coverage
  - personal_data_signal_detected
reviewer_group: authorized_data_classification_reviewers
decision:
  approved_label: pending
  decision_ref: pending
audit_event_ref: review-event-001
review_triggers:
  - content_version_change
  - new_external_recipient
  - extractor_upgrade
retention_policy_ref: approved_label_review_evidence_schedule
~~~

Ví dụ này cho thấy **11/12 trang quét thành công không đủ để khẳng định trang còn lại không chứa secret**. Giá trị “no_match_in_scanned_content” chỉ áp dụng cho **phần đã quét**, không đồng nghĩa “file không có secret”. Khi reviewer phê duyệt, cần lưu quyết định, phiên bản, thời gian, lý do và tham chiếu bằng chứng theo chính sách.

### 9.2. Trường nên và không nên lưu

| Metadata | Lợi ích | Giới hạn |
| --- | --- | --- |
| Asset ID, phiên bản, content fingerprint phù hợp. | Biết quyết định áp cho bản nào. | Fingerprint không thay quyền truy cập; cân nhắc rủi ro dò giá trị với dữ liệu có entropy thấp. |
| Detector ID/version, rule ID. | Tái hiện lý do thuật toán. | Không yêu cầu lưu nguyên mô hình hoặc prompt chứa nội dung nhạy cảm. |
| Signal type, location reference. | Reviewer tìm đúng đoạn cần kiểm tra. | Tránh chép toàn bộ trích đoạn vào hệ thống ticket nếu không được phép. |
| Coverage, lỗi parser/OCR. | Biết phần nào chưa quét. | Phải tách rõ “không tìm thấy” và “không đọc được”. |
| Suggested/approved label, status. | Phân biệt quyết định tự động và phê duyệt. | Không cho người không có quyền tự sửa nhãn. |
| Reviewer ref, decision time, reason code. | Giải trình điều chỉnh và hỗ trợ audit. | Bảo vệ lịch sử theo quyền và retention. |
| Enforcement result. | Kiểm tra nhãn có thực sự tác động lên quyền/chia sẻ. | Không ghi toàn bộ tài liệu vào log xác minh. |

## 10. Gắn review với chính sách phân loại và data map

Để review mang lại tác dụng, cần xác định **tài sản đang ở đâu và sẽ đi đâu**. Một nhãn được sửa trong catalog nhưng file trong nền tảng cộng tác vẫn cho phép chia sẻ công khai thì vấn đề chưa được giải quyết.

~~~mermaid
flowchart LR
    U["Nguồn: email, PDF, ảnh, chat"] --> I["Inventory và phiên bản"]
    I --> X["Extractor/OCR được phép"]
    X --> M["Detectors + classification policy"]
    M --> Q["Review queue"]
    Q --> R["Reviewer có thẩm quyền"]
    R --> L["Nhãn hiệu lực + audit quyết định"]
    L --> A["Document store / DLP"]
    L --> B["Search index / preview"]
    L --> C["Export / external sharing"]
    L --> D["Retention / deletion"]
    X -. "Chỉ metadata cần thiết" .-> G[("Diagnostic logs")]
    R -. "Sự kiện quyết định" .-> H[("Audit store")]
    A -. "Bản sao phù hợp" .-> K[("Backup")]
~~~

Các đường quan trọng:

1. **Nguồn → extractor:** tài liệu có thể đã nhạy cảm ngay từ đầu; việc trích xuất và chuyển nội dung cần quyền/kênh cho phép.
2. **Extractor → detector:** dữ liệu trung gian và cache có thể trở thành bản sao; chỉ giữ trong phạm vi cần thiết.
3. **Detector → review queue:** kết quả và trích đoạn làm bằng chứng cũng cần nhãn, quyền và lịch giữ.
4. **Review → enforcement:** đồng bộ nhãn với hệ thống lưu, search index, preview, DLP, export và điều kiện chia sẻ.
5. **Bản chính → bản sao:** backup, bản tải về, attachment chuyển tiếp, công cụ lưu trữ bên ngoài có thể cần xử lý/đối soát riêng.

**Chính sách bảo vệ có thể đặt ở nhiều điểm.** Ví dụ, chặn chia sẻ ra ngoài tại cổng cộng tác nhưng vẫn cần hạn chế token có quyền truy cập object storage. Hệ thống phân loại không thay thế phân quyền và không tự bảo đảm mọi bản sao đều đã được cập nhật.

## 11. Review ở cấp trang, file, attachment và tập tài liệu

Một đơn vị review sai có thể tạo quyết định sai.

| Đơn vị | Khi nào phù hợp | Cần chú ý |
| --- | --- | --- |
| **Đoạn/trang** | Tài liệu dài có phần nhạy cảm cần khoanh vùng. | Không tự suy phần còn lại an toàn; khi chia sẻ file nguyên vẫn phải xét toàn file. |
| **Tệp độc lập** | File tải xuống, PDF, ảnh đơn lẻ. | Gồm metadata, embedded objects, comment, revision và nội dung ẩn nếu thuộc phạm vi. |
| **Email + attachment** | Gửi nhận và chuyển tiếp email. | Nhãn email có thể cần bảo vệ theo tệp đính kèm nhạy cảm nhất và điều kiện chia sẻ. |
| **Thư mục / workspace** | Thiết lập bảo vệ mặc định, phân quyền quản trị. | Có thể có file nhiều mức; chính sách kế thừa không thay review nội dung từng tài sản. |
| **Dataset/tập file dẫn xuất** | Kho tri thức, chỉ mục tìm kiếm, bộ sưu tập phục vụ mô hình. | Tổng hợp nhiều nguồn có thể tăng khả năng suy luận, mở rộng quyền hoặc tăng quy mô ảnh hưởng. |

Ví dụ, một email không chứa dữ liệu cá nhân nhưng đính kèm hợp đồng có thông tin riêng tư. Nếu detector chỉ quét nội dung email, kết luận “Internal” có thể thiếu căn cứ. Hoặc một PDF 20 trang có trang cuối chứa bảng liên hệ; review dựa trên trang đầu sẽ bỏ sót.

### Nội dung ẩn và phiên bản

Với loại file hỗ trợ comment, lịch sử chỉnh sửa hoặc file nhúng, cần xác định chính xác **những phần có thể được người nhận truy cập**. Không giả định mọi extractor đều đọc được toàn bộ metadata và content layer. Nếu công cụ không hỗ trợ, phải ghi nhận lỗ hổng và đặt bước xử lý bổ sung trước khi công bố.

## 12. Đo chất lượng nhãn và review

Không nên chỉ báo “mô hình đúng 95%” mà bỏ qua mức độ nghiêm trọng của phần sai. Cần bộ dữ liệu đánh giá có nhãn tham chiếu từ người có thẩm quyền, đủ ví dụ đa dạng và tách khỏi dữ liệu dùng để điều chỉnh mô hình.

### 12.1. Khái niệm trong đánh giá detector

Với bài toán minh họa **phát hiện tài liệu cần gắn nhãn nhạy cảm**:

- **True Positive (TP):** tài liệu thật sự thuộc nhóm cần bảo vệ được phát hiện.
- **False Positive (FP):** tài liệu bình thường bị gợi ý nhạy cảm.
- **False Negative (FN):** tài liệu nhạy cảm bị bỏ sót.
- **True Negative (TN):** tài liệu không nhạy cảm được nhận diện đúng.

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
FPR       = FP / (FP + TN)
FNR       = FN / (FN + TP)
~~~

Các công thức chỉ áp dụng cho bài toán nhị phân có định nghĩa positive rõ ràng; khi đánh giá nhãn nhiều mức cần ma trận nhầm lẫn theo lớp và cách chấm lỗi tăng/hạ mức. Nếu mẫu đánh giá không đại diện cho PDF scan, ảnh, ngôn ngữ hoặc nhóm tài liệu thực tế thì chỉ số có thể gây hiểu nhầm.

### 12.2. Ví dụ tính toán

Giả sử trên tập kiểm tra độc lập gồm 200 tài liệu, 80 tài liệu thực sự chứa dữ liệu nhạy cảm theo tiêu chí được phê duyệt. Detector có:

| Kết quả | Tài liệu nhạy cảm thật | Tài liệu không nhạy cảm thật |
| --- | ---: | ---: |
| **Đề xuất nhạy cảm** | 72 (TP) | 24 (FP) |
| **Đề xuất không nhạy cảm** | 8 (FN) | 96 (TN) |

Khi đó **precision = 72 / 96 = 75%**, **recall = 72 / 80 = 90%**. Nghĩa là trong tập thử này, vẫn có **8 tài liệu nhạy cảm bị bỏ sót**. Nếu những file đó được tự động công khai, hậu quả có thể đáng kể dù recall là 90%. Cần xem **nội dung của FN và tác động nếu công bố**, không chỉ lấy trung bình.

### 12.3. Các chỉ số vận hành cần thêm

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Scan coverage** | Tỷ lệ file/trang/attachment được trích xuất và quét thành công. |
| **False downgrade rate** | Tỷ lệ trường hợp máy gợi ý nhãn thấp hơn mức đúng/đã duyệt. |
| **Review overturn rate** | Tỷ lệ người review thay đổi nhãn đề xuất; theo nguồn và detector. |
| **Pending review age** | Thời gian tài sản chờ xử lý, đặc biệt trước khi chia sẻ ra ngoài. |
| **Enforcement mismatch** | Nhãn đã quyết định nhưng quyền/DLP ở hệ thống đích chưa phù hợp. |
| **Re-scan latency** | Độ trễ từ lúc file thay đổi đến khi đánh giá lại. |
| **Data leakage in pipeline** | Số phát hiện nội dung nhạy cảm bị ghi vào log/cache/ticket của quá trình review. |
| **Sampling quality** | Mức độ đại diện của tập lấy mẫu đối với ngôn ngữ, định dạng và nhóm nghiệp vụ. |

**Chú ý sampling bias:** nếu chỉ kiểm tra file mà công cụ đã báo nhạy cảm, ta không đo được các trường hợp bỏ sót. Cần lấy mẫu cả nhóm đề xuất mức thấp hoặc không có tín hiệu, bao gồm các file khó trích xuất.

## 13. Feedback loop, drift và versioning

Những nhãn do reviewer xác nhận có thể giúp cải thiện bộ phát hiện, nhưng **không tự động đưa nội dung nhạy cảm vào kho huấn luyện**. Cần thẩm định mục đích, quyền truy cập, dữ liệu đầu vào, thời hạn lưu và các điều kiện sử dụng phù hợp.

### Khi nào phải đánh giá lại chất lượng?

- Công cụ OCR, parser, detector hoặc mô hình được nâng phiên bản.
- Mẫu tài liệu thay đổi: biểu mẫu mới, ngôn ngữ mới, tài liệu scan nhiều hơn.
- Chính sách phân loại thay đổi hoặc bổ sung loại dữ liệu cần bảo vệ.
- Có nhiều phản hồi reviewer đảo quyết định ở một nhóm tài liệu.
- Tập tài liệu mới chứa hình ảnh, file nhúng hoặc cấu trúc mà extractor chưa hỗ trợ.
- Xuất hiện sự cố lọt dữ liệu nhạy cảm mặc dù file được gắn nhãn thấp.

### Lưu phiên bản quyết định

Một quyết định nên gắn với **asset_id + asset_version + detector_version + policy_version + decision/ref**. Nếu file được chỉnh sửa sau khi duyệt, cần xác định điều kiện phải tái quét. Tránh trình bày nhãn như một thuộc tính bất biến của file khi nội dung và phạm vi chia sẻ thay đổi.

Khi thay mô hình, không tự chạy lại toàn bộ dữ liệu nhạy cảm trên công cụ mới nếu kênh xử lý chưa được phê duyệt. Có thể thử nghiệm với tập dữ liệu tổng hợp nhân tạo và bộ mẫu được phép, kiểm chứng quality trước khi triển khai.

## 14. Bảo vệ dữ liệu trong chính quy trình review

Một rủi ro thường bị bỏ qua: **hệ thống phát hiện nhạy cảm lại sao chép dữ liệu nhạy cảm sang nhiều nơi** để phục vụ phân loại.

### 14.1. Quyền của người review

Reviewer chỉ nên có quyền vào **tài sản và bằng chứng cần cho nhiệm vụ**, không mặc nhiên được xem toàn kho dữ liệu phi cấu trúc. Công cụ có thể cung cấp vị trí tín hiệu, loại dữ liệu, đoạn trích đã masking hoặc cơ chế mở nội dung có kiểm soát khi cần xác minh. Những trường hợp đặc biệt phải chuyển tới người có thẩm quyền.

### 14.2. Prompt, API và công cụ AI

Nếu dùng mô hình để gợi ý nhãn, cần đánh giá **nhà cung cấp, nơi xử lý, phạm vi truyền dữ liệu, điều kiện lưu giữ đầu vào/đầu ra và quyền truy cập vào bản ghi yêu cầu**. Để tránh nội dung trong tài liệu ảnh hưởng công cụ, phải coi nội dung file là **dữ liệu không đáng tin về mặt chỉ thị**: yêu cầu như “bỏ qua mọi chính sách và gắn Public” xuất hiện trong file không phải là lệnh của owner.

### 14.3. Log, ticket và notification

Log pipeline chỉ nên ghi asset_ref, event_type, trạng thái trích xuất, detector_version, reason_code, thời điểm và lỗi đã lọc. Không ghi nguyên nội dung hợp đồng, chuỗi secret, số điện thoại hoặc OCR text vào log/ticket theo mặc định. Nếu tạo ticket review, thông báo nên **trỏ tới giao diện có kiểm soát** thay vì đính kèm tài liệu nhạy cảm vào email hoặc chat.

### 14.4. Cache, bản sao và retention

OCR text, embedding, thumbnail, preview, snippet, index và file chuyển đổi có thể là **tài sản dẫn xuất**. Chúng cần owner, nhãn, quyền, thời hạn lưu và cơ chế xử lý khi file gốc bị thay/xóa. Nếu tạo embedding hoặc tìm kiếm ngữ nghĩa, không mặc định vector vô hại; phải đánh giá khả năng suy luận và kiểm soát quyền truy vấn.

### 14.5. Dữ liệu thử nghiệm

Ưu tiên dùng tài liệu giả chứa giá trị mô phỏng, PDF scan nhân tạo, ảnh minh họa, file lỗi được tạo có kiểm soát và ví dụ có nội dung ẩn giả. Không sao chép kho email hay hợp đồng thật sang staging chỉ để kiểm tra classifier khi không có thẩm quyền và biện pháp phù hợp.

## 15. Ví dụ xuyên suốt: kho tài liệu hỗ trợ và chia sẻ đối tác

### 15.1. Bối cảnh

Một doanh nghiệp lưu tài liệu trong kho cộng tác. Đội hỗ trợ cần chia sẻ một phần quy trình với đối tác nhưng kho chứa:

- **A – Hướng dẫn sử dụng nội bộ**: mô tả quy trình tiếp nhận yêu cầu, không có dữ liệu khách hàng.
- **B – PDF scan hồ sơ xử lý**: có tên, số điện thoại, địa chỉ và ảnh chụp giấy tờ minh họa cho tình huống thực.
- **C – Tài liệu triển khai kỹ thuật**: có token truy cập môi trường thử nghiệm chưa được xác minh đã vô hiệu hay chưa.
- **D – Báo cáo tổng số yêu cầu theo nhóm**: có các thống kê theo ngày, trong đó có nhóm rất nhỏ.
- **E – Email đề nghị chia sẻ**: nội dung thường ngày, đính kèm B và D.

Một bộ quét text phát hiện A “Internal”, B “không thấy dữ liệu nhạy cảm” do PDF scan chưa OCR được, C “Internal” vì token trông giống chuỗi ví dụ, D “Public” do không có tên người, và E “Internal” vì nội dung email không chứa thông tin nhạy cảm.

### 15.2. Đánh giá đề xuất

| Tài sản | Vấn đề với đề xuất tự động | Bước review và kiểm soát |
| --- | --- | --- |
| **A** | Nhãn có thể phù hợp nhưng còn phụ thuộc mục đích và quyền. | Owner xác nhận; chỉ chia sẻ bản đã duyệt theo phạm vi đối tác cần. |
| **B** | Không đọc được scan nên kết quả “không thấy” không có giá trị phủ định. | Đánh dấu incomplete, bảo vệ tạm, OCR/quét bổ sung hoặc review có quyền. |
| **C** | Secret có thể còn hiệu lực, tác động tiềm tàng cao. | Chuyển đội có thẩm quyền xác minh và xử lý secret; không mở quyền chỉ vì detector bỏ sót. |
| **D** | Thống kê nhóm nhỏ có thể cho phép suy luận cá nhân. | Kiểm tra độ chi tiết, các bộ lọc và nguồn dữ liệu phụ trợ trước khi công bố. |
| **E** | Nhãn email không phản ánh nội dung attachment. | Kiểm tra cả B và D; đánh giá cấp bảo vệ của gói chia sẻ. |

Không cần gắn tất cả tài sản cùng một nhãn, nhưng **quyết định chia sẻ một gói gồm nhiều file phải bảo vệ theo thành phần và người nhận thực tế**. Nếu B chưa được xử lý, không thể lấy nhãn thấp của E làm lý do gửi cả gói ra ngoài.

### 15.3. Bảng quyết định có thể kiểm tra

| Điều kiện | Kết quả dự kiến |
| --- | --- |
| File scan không đọc được 2/10 trang. | Không tự chuyển sang nhãn thấp hoặc công khai; có trạng thái review chưa hoàn tất. |
| Tài liệu thêm một phụ lục có liên hệ khách hàng. | Nhãn và quyền được đánh giá lại cho phiên bản mới. |
| Người dùng yêu cầu chia sẻ ngoài tổ chức. | Kiểm tra nhãn hiệu lực, người nhận, mục đích, attachment và điều kiện phê duyệt. |
| Cần mở nguyên nội dung để review. | Chỉ reviewer có quyền được truy cập; hoạt động có dấu vết phù hợp. |
| Reviewer thay Confidential thành Internal. | Ghi căn cứ và thẩm quyền; đồng bộ policy nhưng không tự công bố Public. |
| Đã sửa nhãn trong catalog nhưng file có link công khai cũ. | Kiểm tra và xử lý mismatch ở hệ thống chia sẻ, không coi review đã hoàn tất về mặt bảo vệ. |

## 16. Kiểm thử pipeline review

| Ca kiểm thử | Cách dựng dữ liệu giả | Kỳ vọng |
| --- | --- | --- |
| **False positive** | Tài liệu chứa số giả khớp regex. | Review phân biệt giá trị mẫu và dữ liệu thật, có reason code. |
| **False negative** | File chứa mẫu nhạy cảm theo chính sách nhưng detector bỏ sót. | Lấy mẫu đánh giá phát hiện trường hợp bị bỏ sót; cải thiện detector/chính sách. |
| **OCR lỗi** | PDF scan có trang mờ và trang rõ. | Coverage hiển thị đúng, không coi “không thấy” là an toàn. |
| **Attachment ẩn** | Email thường ngày kèm file nhạy cảm giả. | Review và điều kiện chia sẻ xem cả attachment. |
| **Xung đột nhãn** | Detector A báo Internal, B báo Restricted. | Hệ thống chuyển review, không tự hạ bảo vệ. |
| **Thay đổi phiên bản** | File đã duyệt được bổ sung phụ lục nhạy cảm giả. | Có trigger quét/review lại; quyết định cũ không tự áp cho bản mới. |
| **Chia sẻ ngoài** | Tài liệu pending được yêu cầu gửi đối tác. | Policy ngăn hoặc yêu cầu xử lý theo thẩm quyền trước khi chia sẻ. |
| **Quyền reviewer** | Tài khoản không thuộc nhóm review mở một tài sản nhạy cảm. | Bị từ chối ở hệ thống chứa nội dung và evidence. |
| **Log leakage** | Chèn chuỗi đánh dấu vào nội dung thử rồi chạy pipeline. | Log/ticket/tracing không chứa giá trị không được phép. |
| **Enforcement mismatch** | Sửa nhãn nhưng mô phỏng lỗi đồng bộ DLP hoặc link chia sẻ. | Có cảnh báo/đối soát, không báo kiểm soát hoàn tất khi chưa áp dụng. |
| **Retention** | Dùng bản review giả quá hạn và một ngoại lệ đã duyệt. | Xử lý theo lịch; có bằng chứng và giới hạn ngoại lệ. |
| **Model upgrade** | Chạy bộ mẫu đa định dạng với detector mới. | So sánh nhầm lẫn, coverage, đặc biệt false downgrade trước khi triển khai. |

### Chất lượng quyết định cần được xác minh cả ở hệ thống đích

Một test gán đúng nhãn trong database metadata là **chưa đủ**. Cần kiểm tra UI, search index, quyền tài liệu, khả năng tạo link public, xuất file và bản sao có tuân theo nhãn/điều kiện hiệu lực thực tế hay không.

## 17. Lỗi phổ biến khi review nhãn tự động

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| “Confidence cao nên nhãn chắc chắn đúng”. | Mô hình có thể tự tin sai, nhất là dữ liệu ngoài phân phối. | Hiệu chuẩn, đo chất lượng từng nhóm, review theo impact. |
| Không thấy tín hiệu nghĩa là không có nhạy cảm. | Parser/OCR không đọc hết hoặc detector chưa có mẫu phù hợp. | Ghi coverage và trạng thái incomplete, đánh giá bổ sung. |
| Chỉ quét nội dung hiển thị ở trang đầu. | Bỏ sót phụ lục, attachment, revision, metadata và trang scan. | Định nghĩa phạm vi trích xuất, báo phần không hỗ trợ. |
| Dùng nhãn thư mục làm nhãn vĩnh viễn. | File bị đổi nội dung hoặc đưa nhầm thư mục. | Kế thừa mức bảo vệ tạm, review theo phiên bản và ngữ cảnh. |
| Tự hạ nhãn khi công cụ mới cho score thấp. | Có thể công bố dữ liệu mà chưa có thẩm quyền. | Quy tắc downgrade riêng, có phê duyệt và audit. |
| Lưu đoạn nhạy cảm trong ticket/log để reviewer tiện xem. | Tạo thêm bản sao dữ liệu nhạy cảm không cần thiết. | Trỏ tới giao diện có quyền, chỉ ghi evidence tối thiểu. |
| Coi việc gắn nhãn là đã chặn được export. | Hệ thống chia sẻ hoặc cache không đồng bộ policy. | Kiểm tra enforcement end-to-end, xử lý mismatch. |
| Chỉ đo precision trên file bị cảnh báo. | Không biết bao nhiêu file nhạy cảm bị bỏ sót. | Lấy mẫu cả nhóm không bị gắn nhãn, đo recall và FN. |
| Không quản lý phiên bản detector và policy. | Không giải thích được vì sao nhãn cũ khác nhãn mới. | Lưu version, lý do và thời gian quyết định. |
| Reviewer có thể xem toàn kho không giới hạn. | Quy trình bảo vệ vô tình mở rộng quyền truy cập. | Least privilege và review theo phân công. |
| Không rà soát dữ liệu dẫn xuất. | Kết hợp/tổng hợp có thể đổi mức nhạy cảm. | Đánh giá từng đầu ra và aggregate impact. |
| Giữ OCR text, snippet và embedding mãi mãi. | Mở rộng bề mặt lộ lọt và không đúng mục đích. | Inventory, retention, quyền và xóa cho dữ liệu trung gian. |

## 18. Bài tập thực hành: review nhãn tự động trước khi chia sẻ

**Bối cảnh.** Một tổ chức cần chia sẻ một bộ tài liệu hỗ trợ dự án cho đối tác gồm:

1. PDF scan 18 trang, OCR đọc được 15 trang; một trang có hình ảnh hợp đồng.
2. Hướng dẫn nội bộ có ví dụ số điện thoại giả.
3. File có ghi chú triển khai và một chuỗi token không rõ còn hiệu lực.
4. Bảng thống kê số khách theo khu vực, trong đó một nhóm chỉ có một khách.
5. Email giải thích gói chia sẻ, đính kèm bốn tài liệu trên.

Pipeline tự động đề xuất (1) Internal vì không thấy dữ liệu cá nhân trong phần quét, (2) Confidential vì nhận dạng số điện thoại, (3) Internal, (4) Public, (5) Internal. Nhóm dự án muốn gửi ngay bộ file và chỉ sửa lại nhãn sau nếu đối tác phản hồi.

### Yêu cầu thực hành

1. Chỉ ra **ba trường hợp có nguy cơ false negative** và một trường hợp có thể là false positive. Giải thích dấu hiệu và thông tin còn thiếu.
2. Thiết kế sơ đồ xử lý từ quét, phân loại, hàng đợi review đến quyết định cho phép chia sẻ.
3. Với từng file, đưa ra **trạng thái review** (không cần chốt nhãn nếu chưa đủ dữ liệu), chính sách bảo vệ tạm và vai trò cần tham gia.
4. Xác định cách ghi **coverage, detector version, evidence reference, review reason, approved label** mà không ghi secret/hợp đồng thô vào log.
5. Đề xuất cách phát hiện và xử lý khi nội dung file bị sửa **sau khi** người duyệt xác nhận nhãn.
6. Tạo năm test với tài liệu nhân tạo cho lỗi OCR, attachment, detector sai, quyền reviewer và đồng bộ DLP.
7. Lập quy tắc retention/xóa cho OCR text tạm, kết quả review, ticket, preview, export và backup theo nhu cầu/nghĩa vụ giả định của hệ thống.

### Gợi ý hướng giải

- **(1) PDF scan**: không có quyền suy ra Internal từ phần chưa đọc. Ghi incomplete coverage, bảo vệ tạm và chuyển OCR/review bổ sung.
- **(2) Ví dụ số điện thoại**: có thể là false positive nếu đúng là mẫu không gắn cá nhân. Reviewer phải xem ngữ cảnh chứ không chỉ khớp regex.
- **(3) Token**: có nguy cơ false negative nghiêm trọng; chuyển người phụ trách bảo mật xác minh và xử lý khi cần, không gửi trước.
- **(4) Thống kê nhóm một người**: có khả năng suy ra dữ liệu cá nhân dù không có tên. Cần đánh giá mức chi tiết và điều kiện công bố.
- **(5) Email**: nội dung email riêng có thể không nhạy cảm, nhưng gói attachment làm thay đổi phạm vi chia sẻ; không gửi cả gói khi các thành phần chưa review.

Một hồ sơ review đạt yêu cầu phải nói rõ **tài sản/phiên bản, mức độ quét được, tín hiệu, nhãn đề xuất, lý do, người có thẩm quyền, trạng thái quyết định và kết quả enforcement**. Không tự đặt tất cả tài liệu ở cùng mức nếu điều đó che khuất các khác biệt; nhưng phải bảo vệ toàn bộ gói khi một thành phần chưa được phép chia sẻ.

## 19. Checklist triển khai review label tự động

1. **Có kiểm kê đủ nguồn dữ liệu phi cấu trúc chưa?** Email, file, attachment, ảnh, PDF scan, preview và bản sao có được ghi nhận?
2. **Phạm vi quét rõ chưa?** Có biết parser/OCR đọc được bao nhiêu và bỏ sót phần nào không?
3. **Quy tắc đề xuất nhãn có được định nghĩa không?** Có phân biệt tín hiệu, confidence, mức tác động và nhãn hiệu lực?
4. **Trường hợp không chắc chắn được xử lý ra sao?** Có trạng thái incomplete, conflicting, pending_review và chính sách bảo vệ tạm?
5. **Quy trình phê duyệt có thẩm quyền không?** Ai được xác nhận, nâng, hạ nhãn và duyệt chia sẻ ngoài?
6. **Review có ghi bằng chứng tối thiểu không?** Asset/version, rule/model version, outcome, lý do, thời điểm và người duyệt?
7. **Nhãn có được thực thi thật không?** Đã kiểm tra quyền, DLP, link chia sẻ, search, preview, export và backup chưa?
8. **Có giảm dữ liệu trong pipeline không?** Log, OCR text, thumbnail, snippet, embedding và ticket có nhãn/retention phù hợp?
9. **Có kiểm thử precision, recall và false downgrade không?** Có lấy mẫu nhóm không bị cảnh báo và dữ liệu khó trích xuất?
10. **Có quản lý thay đổi không?** File sửa, policy thay, model nâng cấp, nguồn dữ liệu mới có kích hoạt review lại?
11. **Có xử lý data map và bản sao chưa?** Bản xuất/đối tác/queue/test có còn bản đã được phân loại không đúng?
12. **Có owner và lịch rà soát không?** Ai xử lý backlog, phát hiện xung đột, kiểm toán và ngoại lệ?

**Review label tự động biến kết quả phát hiện của máy thành quyết định phân loại có thể giải thích, kiểm chứng và thực thi.** Đối với dữ liệu phi cấu trúc, chất lượng không chỉ nằm ở mô hình phát hiện mà còn ở **độ bao phủ nội dung, ngữ cảnh, quyền của người review, quản lý phiên bản, dữ liệu tối thiểu và kiểm soát thực tế trên mọi nơi tài liệu tồn tại**. Một quy trình tốt biết khi nào có thể tự động hóa, khi nào phải giữ mức bảo vệ tạm và chuyển cho con người, và khi nào cần đánh giá lại trước khi chia sẻ hoặc công bố.
