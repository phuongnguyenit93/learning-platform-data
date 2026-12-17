# Ghi nhận đề nghị chuyển cơ sở mà không thay thế quyết định chuyên môn

> **Trọng tâm bài học:** Thiết kế bản ghi đề nghị phản ánh đúng mức độ xác minh nguồn, người có quyền và trách nhiệm theo dõi tại từng phiên bản. **Nguyên tắc cốt lõi:** Sự kiện ghi nhận hoặc nhận tác vụ hành chính chỉ chứng minh công việc tương ứng; phê duyệt, chấp nhận và bàn giao cần chủ thể cùng bằng chứng riêng, không được suy ra từ đề nghị.

> **Phạm vi bài học:** Phân tích cách ghi nhận, kiểm tra nguồn, phân công và theo dõi một **đề nghị chuyển cơ sở** ở góc độ vận hành. Quyết định chuyên môn là đầu vào do người có thẩm quyền cung cấp; bài học không diễn giải căn cứ, không xây dựng điều kiện chỉ định chuyển, không đề xuất cơ sở phù hợp theo tình trạng người bệnh và không hướng dẫn chuyển người bệnh thực tế. Tất cả mã, tổ chức, dữ liệu và diễn biến dưới đây đều giả lập.

## Mục tiêu học tập

- Phân biệt đề nghị, quyết định đầu vào, phê duyệt, chấp nhận và bàn giao bằng chủ thể cùng bằng chứng của từng mốc.
- Thiết kế bản ghi tối thiểu tách người đề nghị khỏi người nhập thay, gắn đúng hồ sơ, lượt phục vụ và phiên bản nguồn.
- Lập bảng sự kiện cho một đề nghị từ lúc nguồn chưa rõ đến lúc tác vụ hành chính được nhận, không làm mất người theo dõi.
- Viết điều kiện nghiệm thu cho phản hồi cũ, thao tác lặp, cập nhật đồng thời và rút đề nghị có lưu vết.
- Kiểm chứng quyền xem/chia sẻ độc lập với quyền ghi nhận, đồng thời chứng minh lịch hẹn, dịch vụ, kết quả và phân bổ viện phí không tự thay đổi.

## 1. Bài toán nghiệp vụ: ghi nhận đúng điều đã được đề nghị

Trong hệ thống vận hành y tế, thông tin “có đề nghị chuyển cơ sở” có thể xuất hiện qua nhiều kênh nội bộ: một tài liệu đã xác nhận nguồn, một yêu cầu cần bổ sung, hoặc lời nhắn chưa được xác minh. Nếu nhân viên điều phối nhập tất cả vào cùng một trạng thái “đã chuyển”, hệ thống sẽ tạo cảm giác sai rằng việc phê duyệt, chấp nhận của bên nhận và bàn giao đều đã hoàn tất.

Mục tiêu của chức năng ghi nhận là trả lời được các câu hỏi:

- Đề nghị này liên quan đến hồ sơ người bệnh và lượt phục vụ nào?
- Ai đề nghị, ai ghi nhận thay, căn cứ vào tài liệu hoặc thông điệp phiên bản nào?
- Thông tin nào đã xác minh nguồn, thông tin nào còn chờ làm rõ?
- Ai đang theo dõi công việc hành chính và lần kiểm tra tiếp theo là khi nào?
- Bên nào được xem phần dữ liệu nào, phục vụ mục đích cụ thể gì?
- Hệ thống đã ghi nhận đến mốc nào và chưa có bằng chứng cho mốc nào?

BA không dùng chức năng này để đưa ra quyết định chuyên môn. BA cần đặc tả để thông tin không bị biến nghĩa qua các bước và để công việc chờ xử lý không bị bỏ quên.

Sau bài học, người học cần phân biệt được các đối tượng liên quan, thiết kế bản ghi tối thiểu có nguồn gốc, tách trạng thái của đề nghị khỏi các quyết định tiếp theo và chỉ ra trách nhiệm vận hành trong thời gian chờ.

## 2. Tách năm khái niệm thường bị gộp sai

| Khái niệm | Điều bản ghi có thể chứng minh | Điều chưa thể kết luận từ riêng bản ghi đó |
|---|---|---|
| Ghi nhận đề nghị | Có một nội dung đề nghị, nguồn ghi nhận, thời điểm và ngữ cảnh cụ thể | Đề nghị đã được phê duyệt hoặc đã được gửi ra ngoài |
| Quyết định chuyên môn đầu vào | Có tài liệu hoặc thông điệp của người có thẩm quyền, xác định được tác giả và phiên bản | Phần mềm điều phối được quyền đánh giá lại nội dung chuyên môn |
| Phê duyệt theo quy trình | Có hành động duyệt của đúng chủ thể, đúng phạm vi và đúng phiên bản theo quy trình của cơ sở | Cơ sở được đề nghị đã chấp nhận |
| Cơ sở đích chấp nhận | Có phản hồi có thể kiểm chứng của đầu mối được xác thực, gắn với yêu cầu và phiên bản tương ứng | Đã bàn giao trách nhiệm hoặc đã phát sinh lượt phục vụ ở cơ sở đích |
| Bàn giao được xác nhận | Có bằng chứng bàn giao của các bên theo quy trình riêng | Mọi nghĩa vụ dịch vụ, tài chính và dữ liệu cũ đã được tất toán |

Trong bài này, quy trình dừng ở việc ghi nhận và chuyển công việc hành chính tới đúng hàng đợi. Các mốc phê duyệt, chấp nhận và bàn giao chỉ được nêu để **ngăn suy diễn**; không triển khai quy trình chuyển thực tế.

### 2.1. Quyết định chuyên môn là “hộp đen” đối với chức năng điều phối

Chức năng điều phối tiếp nhận **tham chiếu** tới đầu vào chuyên môn, kèm tác giả, thời điểm, phiên bản và trạng thái xác minh nguồn. Nó không tính toán tính phù hợp, không đọc dữ liệu chuyên môn để suy ra phải chuyển hay chuyển đi đâu, không tự tạo lý do chuyên môn còn thiếu.

Cần phân biệt hai tình huống:

1. **Đầu vào có nguồn xác định:** Nhân viên kiểm tra các thuộc tính hành chính như tài liệu tồn tại, khớp người bệnh/lượt phục vụ, đúng người phát hành và quyền thao tác. Việc này không phải tái thẩm định nội dung chuyên môn.
2. **Đầu vào chưa rõ hoặc chỉ được thuật lại:** Ghi đúng là “thông tin đề nghị cần xác nhận”, nêu nguồn thuật lại và phần còn thiếu. Không trình bày nó như một quyết định đã có hiệu lực. Công việc yêu cầu làm rõ được giao cho đầu mối phù hợp theo quy trình đã được cơ sở xác lập.

Nếu đầu vào có một nhãn ưu tiên do chủ thể có thẩm quyền cung cấp, hệ thống chỉ lưu nhãn cùng nguồn và phiên bản theo cấu hình được phê duyệt. Hệ thống không tự suy ra mức ưu tiên từ thông tin người bệnh, không coi nhãn còn thiếu là lý do tự chọn một mức chuyên môn.

### 2.2. Đề nghị không thay thế các đối tượng đang có

- **Hồ sơ người bệnh** là danh tính và các liên kết dữ liệu của người bệnh trong hệ thống nguồn.
- **Lịch hẹn** là một cam kết thời gian phục vụ. Ghi nhận đề nghị chuyển không tự hủy lịch cũ hoặc đặt lịch mới.
- **Lượt khám/lượt phục vụ** ghi nhận tương tác ở cơ sở nguồn. Đề nghị không tự đóng lượt này và không tạo lượt đã diễn ra tại cơ sở khác.
- **Chỉ định dịch vụ** là yêu cầu thực hiện dịch vụ riêng. Chưa thể kết luận hủy hoặc hoàn tất chỉ định vì có đề nghị chuyển.
- **Kết quả** là một đầu ra có định danh và phiên bản. Đề nghị chỉ tham chiếu đúng phiên bản khi được phép, không sao chép rồi sửa thành một kết quả mới.
- **Đề nghị chuyển cơ sở** là đối tượng điều phối có vòng đời riêng, liên kết đến các đối tượng trên bằng mã tham chiếu.

## 3. Bản ghi tối thiểu: đủ để xử lý công việc, không gom toàn bộ hồ sơ

“Mọi thông tin có thể hữu ích” không phải là danh sách trường tối thiểu. BA cần hỏi với từng trường: **ai cần, để làm công việc nào, ở bước nào, có quyền truy cập nào và lưu bằng chứng gì?**

### 3.1. Nhóm dữ liệu đề xuất

Bảng dưới là thiết kế học tập, không phải biểu mẫu pháp lý hay bộ trường bắt buộc áp dụng cho mọi cơ sở.

| Nhóm dữ liệu | Trường minh họa | Ý nghĩa và kiểm soát |
|---|---|---|
| Định danh đề nghị | `proposal_id`, `proposal_version` | Mã ổn định, phiên bản tăng khi nội dung thay đổi; không dùng mã người bệnh làm mã đề nghị |
| Liên kết danh tính | `patient_ref`, `identity_check_state` | Tham chiếu hồ sơ nguồn và trạng thái kiểm tra khớp; không kết luận trùng danh tính chỉ dựa trên tên |
| Ngữ cảnh phát sinh | `source_org_ref`, `encounter_ref` | Xác định đơn vị và lượt phục vụ liên quan; không thay bằng mã lịch hẹn |
| Tác giả và người nhập | `proposed_by`, `recorded_by`, `recorded_at` | Tách người đưa ra đề nghị khỏi người nhập giúp; thời gian gồm múi giờ |
| Nguồn đầu vào | `source_artifact_ref`, `source_version`, `source_verification_state` | Liên kết tài liệu/thông điệp nguồn có kiểm soát; không chép diễn giải chuyên môn vào ô điều phối chung |
| Nội dung điều phối | `coordination_note`, `missing_items` | Chỉ mô tả công việc như “chờ xác nhận đầu mối”; không tự viết căn cứ chuyên môn |
| Bên được đề nghị | `proposed_destination_ref`, `destination_confirmation_state` | Có thể chưa xác định; cơ sở được nêu trong đề nghị chưa phải bên đã chấp nhận |
| Theo dõi công việc | `coordination_owner`, `queue_ref`, `next_review_at`, `blocker_code` | Có chủ sở hữu hành chính, hàng đợi và mốc xem lại kể cả khi đang chờ |
| Phạm vi truy cập | `purpose_ref`, `access_scope_ref`, `authorization_evidence_ref` | Dẫn tới quy tắc và bằng chứng cho việc xem/chia sẻ, theo chính sách áp dụng; không coi một ô chọn là đủ cho mọi mục đích |
| Liên kết mốc tiếp theo | `approval_ref`, `acceptance_ref`, `handoff_ref` | Có thể để trống với nghĩa “chưa có bằng chứng”; tuyệt đối không tự điền từ trạng thái ghi nhận |
| Lưu vết | `event_id`, `actor_ref`, `before_version`, `after_version` | Truy lại người, hành động, thời điểm, đối tượng và kết quả thao tác |

Một trường còn thiếu phải có ý nghĩa rõ: `chưa xác định`, `đang yêu cầu bổ sung` hoặc `không áp dụng theo quy tắc cụ thể`. Không dùng chuỗi “không” cho cả ba tình huống. Bản nháp có thể tồn tại với dữ liệu thiếu; việc đưa vào hàng đợi xử lý nào phụ thuộc các ràng buộc hành chính đã đặc tả, không dựa vào phán đoán chuyên môn của phần mềm.

### 3.2. Dữ liệu đúng bên

| Chủ thể | Phần dữ liệu phục vụ công việc giả lập | Không mặc nhiên được nhận |
|---|---|---|
| Người ghi nhận được phân quyền | Mã hồ sơ/lượt phục vụ, thông tin kiểm tra danh tính được cho phép, nguồn đề nghị, dữ liệu điều phối cần nhập | Toàn bộ nội dung chuyên môn chỉ vì có quyền tạo đề nghị |
| Đầu mối điều phối | Mã đề nghị, đơn vị, phiên bản, trạng thái xác minh, việc thiếu, người chịu trách nhiệm và thời hạn | Toàn bộ kết quả, ảnh hoặc tài liệu chuyên môn trong danh sách hàng đợi |
| Chủ thể có thẩm quyền xác nhận đầu vào | Tài liệu nguồn và ngữ cảnh thuộc phạm vi được giao | Dữ liệu ngoài phạm vi hoặc quyền truy cập không giới hạn thời gian |
| Nhóm viện phí/đối chiếu quyền lợi | Liên kết công việc, các dịch vụ và giao dịch tài chính cần đối chiếu theo quyền | Nội dung chuyên môn không cần cho nhiệm vụ đối chiếu |
| Đầu mối ngoài cơ sở nguồn | Chỉ gói thông tin của mục đích đã được cho phép, đúng người nhận được xác thực | Bất cứ dữ liệu nào chỉ vì tên cơ sở đó đã được chọn trong đề nghị |
| Nhóm kiểm tra truy cập | Nhật ký và dấu vết theo nhiệm vụ được giao | Quyền sửa quyết định, xác nhận chấp nhận hoặc bàn giao |

Tham chiếu hoặc đường dẫn tới tài liệu cũng là dữ liệu cần bảo vệ. Có mã tài liệu không có nghĩa người nhận được phép mở; cơ chế kiểm tra quyền phải áp dụng cả khi truy cập từ liên kết, tìm kiếm, thông báo và xuất tệp. Nội dung thông báo tác vụ chỉ cần mã công việc và hành động cần làm, không cần đưa chi tiết nhạy cảm vào tiêu đề.

Chưa xác định được bên nhận hoặc cơ sở cho phép chia sẻ thì không tạo gói chia sẻ ra ngoài trong ca giả lập. Quyền xem nội bộ, căn cứ chia sẻ, bằng chứng đồng ý nếu áp dụng và quyền thực hiện hành động nghiệp vụ là các kiểm soát khác nhau; không dùng thay cho nhau.

## 4. Mô hình trạng thái không làm “nhảy cóc” quyết định

### 4.1. Vòng đời của riêng việc ghi nhận

```mermaid
flowchart TD
    A["Nháp đề nghị"] --> B["Đã ghi nhận"]
    B --> C{"Nguồn và liên kết hành chính đã rõ?"}
    C -->|Chưa| D["Chờ xác minh hoặc bổ sung"]
    D -->|Có thông tin mới có nguồn| E["Tạo phiên bản cập nhật"]
    E --> C
    C -->|Đã rõ| F["Sẵn sàng trình xử lý nghiệp vụ"]
    F --> G["Đã giao hàng đợi có chủ sở hữu"]
    B --> H["Rút đề nghị có lưu vết"]
    D --> H
    F --> H
    G --> I["Theo dõi xử lý trong quy trình riêng"]
```

“Sẵn sàng trình” chỉ xác nhận bộ dữ liệu hành chính đủ cho bước được cấu hình. “Đã giao hàng đợi” chỉ xác nhận công việc đã được gán và có bằng chứng tiếp nhận tác vụ. Hai nhãn này không biểu thị phê duyệt chuyên môn, chấp nhận của cơ sở đích hay bàn giao.

Không tự đưa đề nghị hết thời gian chờ sang “đã duyệt”. Hết mốc xem lại chỉ phát sinh nhắc việc hoặc chuyển cấp theo quy trình vận hành. Thời hạn trong mô hình là thời hạn xử lý công việc hành chính, không phải tiêu chí thời gian cho quyết định chuyên môn hay hướng dẫn xử lý người bệnh.

### 4.2. Tách các trục trạng thái

Thay vì một trường `transfer_status`, có thể dùng các trục độc lập trong mô hình nghiệp vụ:

| Trục | Ví dụ giá trị | Chủ thể/bằng chứng quyết định trục |
|---|---|---|
| Ghi nhận đề nghị | Nháp, đã ghi nhận, chờ bổ sung, đã giao hàng đợi, đã rút | Người được phân quyền tạo/cập nhật và sự kiện tác vụ |
| Xác minh nguồn | Chưa xác minh, cần làm rõ, đã xác minh nguồn | Kiểm tra tác giả, phiên bản và liên kết hành chính theo quy trình |
| Phê duyệt | Chưa có bằng chứng, đang chờ, có quyết định được tham chiếu | Quy trình phê duyệt riêng và quyết định có thẩm quyền |
| Chấp nhận của bên được đề nghị | Chưa có bằng chứng, có phản hồi cần xác thực, có xác nhận được tham chiếu | Phản hồi đúng bên, đúng yêu cầu, đúng phiên bản |
| Bàn giao | Chưa có bằng chứng, có biên bản được tham chiếu | Quy trình bàn giao riêng |

Các giá trị này là từ vựng minh họa. BA phải thống nhất ý nghĩa với cơ sở triển khai và không trình bày chúng như danh mục mã chuẩn có sẵn.

Một sự kiện “tạo đề nghị thành công” chỉ được thay đổi trục ghi nhận. Một biên nhận kỹ thuật “hệ thống ngoài đã nhận thông điệp” không cập nhật trục chấp nhận. Một tác vụ điều phối hoàn tất không được tự điền bằng chứng bàn giao.

### 4.3. Phiên bản và phản hồi đến muộn

Mỗi bằng chứng cần gắn với đúng `proposal_id` và `proposal_version`. Nếu phiên bản 2 thay đổi bên được đề nghị nhưng phản hồi đến sau lại nói về phiên bản 1, hệ thống lưu phản hồi vào phiên bản 1 và tạo việc đối chiếu, không dùng nó để xác nhận phiên bản 2.

Người cập nhật phải thấy phiên bản hiện tại. Khi hai người cùng sửa phiên bản 1, lần lưu thứ hai phải phát hiện xung đột và yêu cầu đối chiếu, thay vì âm thầm ghi đè phiên bản đã đổi. Gửi lại cùng một lệnh do lỗi giao diện không được tạo thêm đề nghị hoặc tác vụ giống hệt; khóa chống lặp cần gắn với thao tác và ngữ cảnh đã xác định, không khóa toàn bộ mọi đề nghị của cùng người bệnh.

## 5. Trách nhiệm trong lúc chờ

“Chờ xác nhận” vẫn là một trạng thái có người theo dõi. Bản ghi cần thể hiện hai loại trách nhiệm riêng:

1. **Trách nhiệm điều phối hành chính:** Ai theo dõi việc thiếu, nhắc đúng đầu mối, cập nhật thông tin phản hồi và kiểm tra lại vào mốc nào?
2. **Trách nhiệm phục vụ/chuyên môn hiện hữu:** Do phân công và quy trình của cơ sở xác lập. Chức năng ghi nhận đề nghị không tự dịch chuyển hoặc kết thúc trách nhiệm này.

Đổi người phụ trách tác vụ hành chính không tương đương bàn giao người bệnh. Việc bàn giao thực tế, nếu có, thuộc quy trình khác và cần bằng chứng riêng.

| Tình huống chờ | Người giữ công việc hành chính | Bằng chứng phải còn thấy được | Điều hệ thống không tự làm |
|---|---|---|---|
| Chưa rõ nguồn quyết định | Đầu mối điều phối được phân công | Nguồn thuật lại, mục thiếu, yêu cầu làm rõ, mốc xem lại | Tạo hoặc hợp thức hóa một quyết định chuyên môn |
| Chưa có phản hồi của hàng đợi nội bộ | Chủ sở hữu hiện tại đến khi tác vụ được nhận hợp lệ | Người giao, người/nhóm nhận, thời điểm, trạng thái nhận việc | Xóa chủ sở hữu vì đã bấm “giao” |
| Người phụ trách nghỉ ca | Người đang giữ tác vụ cho đến khi có nhận bàn giao tác vụ theo quy trình | Danh sách việc mở, người nhận, thời điểm nhận, mục đang chờ | Coi đổi ca là bàn giao người bệnh |
| Cần xác minh người nhận dữ liệu | Đầu mối được giao kiểm tra quyền chia sẻ | Kết quả xác minh danh tính tổ chức/đầu mối, mục đích, phạm vi | Gửi toàn bộ hồ sơ để “hỏi thử” |
| Đề nghị đã được rút | Chủ thể đóng việc điều phối được phân quyền | Người rút, lý do hành chính, phiên bản, tác vụ liên quan đã được rà soát | Xóa lịch sử hoặc tự đảo mọi giao dịch dịch vụ |

Nếu cần đổi đầu mối, phải bảo đảm không tạo khoảng trống: hoặc người nhận đã xác nhận nhận tác vụ, hoặc hàng đợi có người trực chịu trách nhiệm theo quy tắc được xác lập. Bảng điều khiển cần hiển thị rõ “chờ ai”, “ai theo dõi” và “lần xem lại”, thay vì chỉ một nhãn chung “pending”.

Một đề nghị chờ lâu là tín hiệu kiểm tra quy trình và phân công. Hệ thống không lấy thời gian chờ để tự đưa ra quyết định chuyên môn hoặc tự hành động thay quy trình đó.

## 6. Bằng chứng và các ràng buộc nghiệp vụ

### 6.1. Bốn lớp bằng chứng cần phân biệt

- **Nguồn của nội dung:** Tài liệu/thông điệp nào làm phát sinh đề nghị, ai phát hành, phiên bản nào được dùng?
- **Dấu vết cập nhật:** Ai tạo hoặc sửa bản ghi điều phối, thay đổi trường nào, từ phiên bản nào sang phiên bản nào?
- **Bằng chứng xử lý công việc:** Tác vụ nào được giao, ai nhận, còn thiếu gì, đã kết thúc riêng tác vụ đó hay chưa?
- **Bằng chứng truy cập/chia sẻ:** Ai xem, xuất hoặc gửi dữ liệu, cho bên nào, theo mục đích và phạm vi nào, kết quả thao tác ra sao?

Một ô ghi chú “đã báo bên kia” không chứng minh bên kia đã chấp nhận. Một mã băm giúp phát hiện nội dung thay đổi không tự chứng minh tác giả có thẩm quyền. Một nhật ký truy cập không thay thế tài liệu quyết định nguồn. Các bằng chứng có vai trò bổ trợ, không hoán đổi.

Khi sửa sai, lưu bản mới có lý do, liên kết bản trước và thông báo tới đúng người đang xử lý phiên bản cũ nếu cần. Không sửa lùi thời gian, không xóa thông tin để tạo ấn tượng rằng phiên bản đúng đã tồn tại ngay từ đầu. Quy tắc bảo quản và thời hạn lưu tuân theo chính sách được cơ sở phê duyệt; bài học không đặt ra thời hạn pháp lý chung.

### 6.2. Các quy tắc có thể chuyển thành điều kiện kiểm thử

| Mã | Quy tắc vận hành | Kết quả quan sát được |
|---|---|---|
| R01 | Phân biệt người đề nghị và người ghi nhận | Tài khoản nhập giúp không tự trở thành tác giả đầu vào chuyên môn |
| R02 | Đầu vào chưa rõ phải hiện rõ phần chưa xác minh | Bản ghi tồn tại ở trạng thái chờ, không hiển thị “đã có quyết định” |
| R03 | Kiểm tra khớp hồ sơ và lượt phục vụ theo định danh được phép | Khi có xung đột, đề nghị không tự liên kết sang hồ sơ khác |
| R04 | Ghi nhận không cập nhật các mốc tiếp theo | Tạo đề nghị không tạo phê duyệt, chấp nhận, bàn giao hoặc lượt đích |
| R05 | Mọi việc đang mở có chủ sở hữu điều phối và mốc xem lại | Hệ thống chặn giao việc làm mất chủ sở hữu hoặc đưa vào hàng đợi có người chịu trách nhiệm rõ |
| R06 | Truy cập tài liệu nguồn được kiểm tra độc lập | Người chỉ được xem hàng đợi không mở được tài liệu vượt quyền |
| R07 | Mỗi phản hồi gắn đúng phiên bản | Phản hồi cho bản cũ không được áp lên bản đang hiệu lực |
| R08 | Ghi nhận và gửi ra ngoài là hai hành động khác nhau | Chọn cơ sở đích không phát sinh chia sẻ dữ liệu |
| R09 | Rút đề nghị không xóa lịch sử | Còn xem được nguồn, phiên bản, người rút và các tác vụ đã xử lý |
| R10 | Tạo đề nghị không tự động xử lý tài chính/dịch vụ | Sổ giao dịch, lịch hẹn, chỉ định và kết quả không bị đổi ngoài quy trình riêng |

### 6.3. Ranh giới tài chính

Bản ghi đề nghị không phải cam kết chi trả, xác nhận quyền lợi bảo hiểm hoặc chứng từ hoàn tiền. Nếu cần mở việc đối chiếu tài chính, đó là một tác vụ có quyền truy cập riêng, liên kết tới giao dịch nguồn và các bên chịu trách nhiệm theo dữ kiện đã xác nhận.

Ví dụ giả lập: sổ nguồn đang có dịch vụ `DV-G41` với phân bổ đã ghi nhận là người bệnh 300.000 đồng, bên chi trả `PAYER-G4` 600.000 đồng, tổng 900.000 đồng. Hai dòng này mô tả dữ liệu đầu vào của sổ, không phải kết luận bảo hiểm do bài học đưa ra. Khi tạo đề nghị `DNC-G004`, cả hai dòng vẫn giữ nguyên. Chưa có quy trình hủy dịch vụ và quyết định tài chính riêng thì không tự sinh hoàn tiền, đổi bên chịu tiền hoặc chuyển khoản phải thu sang cơ sở được đề nghị.

Nếu sau đó có yêu cầu hủy một dịch vụ đã thu, hệ thống mở quy trình riêng với kiểm tra trạng thái thực hiện, giao dịch gốc và thẩm quyền xử lý. Bài này chỉ đặt ranh giới và liên kết công việc, không giả định kết quả hủy hay số tiền được hoàn.

## 7. Sản phẩm mẫu: một lời nhắn chưa rõ nguồn

### 7.1. Dữ kiện

Cơ sở giả lập `ORG-GA` có hồ sơ `NB-G104`, lịch hẹn `LH-G122` và lượt phục vụ `LK-G204`. Đây là ba đối tượng riêng. Không có hồ sơ người bệnh thật hoặc thông tin lâm sàng trong ca.

Vào 09:00 ngày 08/06/2030, múi giờ UTC+07:00, nhân viên `NV-G07` nhận một lời nhắn nội bộ được thuật lại: “có đề nghị chuyển cơ sở”. Lời nhắn chưa kèm tài liệu nguồn được xác minh và chưa xác định cơ sở được đề nghị. `NV-G07` có quyền ghi nhận, không có quyền tạo quyết định chuyên môn. Đầu mối điều phối hành chính `DP-G02` đang phụ trách hàng đợi `Q-G04`.

Quy ước học tập của ca: tác vụ thiếu nguồn được xem lại vào 09:30 cùng ngày. Đây chỉ là mốc quản lý công việc hành chính trong mô phỏng, không phải mốc chuyên môn.

### 7.2. Ghi nhận lần đầu

Bản ghi `DNC-G004/v1` cần thể hiện:

```text
Đề nghị: DNC-G004, phiên bản 1
Hồ sơ: NB-G104 | Lượt liên quan: LK-G204
Nguồn: lời nhắn được thuật lại, tham chiếu MSG-G18
Người nhập: NV-G07 | Tác giả quyết định nguồn: chưa xác minh
Tình trạng nguồn: cần làm rõ
Cơ sở được đề nghị: chưa xác định
Việc thiếu: tài liệu nguồn xác định được tác giả/phiên bản; xác định cơ sở được nêu trong nguồn
Người theo dõi hành chính: DP-G02 | Hàng đợi: Q-G04
Mốc xem lại: 08/06/2030 09:30 UTC+07:00
Phê duyệt: chưa có bằng chứng
Chấp nhận của bên được đề nghị: chưa có bằng chứng
Bàn giao: chưa có bằng chứng
Chia sẻ ra ngoài: chưa thực hiện
```

Không ghi `NV-G07` là người quyết định chuyển. Không suy ra cơ sở đích từ một lịch sử phục vụ trước đây. Không đổi lịch `LH-G122`, không đóng `LK-G204` và không tạo lượt ở nơi khác.

### 7.3. Nguồn được làm rõ

Lúc 09:20, đầu mối được phân quyền bổ sung tham chiếu `QD-G88/v1` từ kho tài liệu kiểm soát. Tài liệu có tác giả được xác minh trong phạm vi hành chính, liên kết đúng `NB-G104` và `LK-G204`, đồng thời nêu `ORG-GB` là cơ sở được đề nghị. Nội dung chuyên môn không được đưa vào ca và không được phần mềm điều phối đánh giá.

Hệ thống tạo `DNC-G004/v2`, ghi người bổ sung và lý do thay đổi, giữ nguyên `v1`. Nếu các trường hành chính của hàng đợi đã đủ theo cấu hình, bản ghi được đưa sang “sẵn sàng trình xử lý nghiệp vụ”. Trục phê duyệt, chấp nhận và bàn giao vẫn là “chưa có bằng chứng”. Không có dữ liệu nào được gửi cho `ORG-GB` chỉ từ thao tác cập nhật này.

### 7.4. Giao việc nhưng không làm mất trách nhiệm

Lúc 09:25, `DP-G02` giao tác vụ kiểm tra hồ sơ hành chính `TASK-G64` tới đầu mối có quyền. Cho tới khi có bằng chứng nhận tác vụ hoặc hàng đợi có người chịu trách nhiệm theo quy tắc đã xác lập, `DP-G02` vẫn là đầu mối theo dõi.

Khi tác vụ được nhận lúc 09:27, hệ thống ghi nhận giao việc thành công. Việc này chỉ chuyển trách nhiệm theo dõi tác vụ đã mô tả. Nó không phải bằng chứng cơ sở `ORG-GB` chấp nhận và không thay đổi trách nhiệm phục vụ/chuyên môn đang có tại `ORG-GA`.

Ca kết thúc ở mốc này. Không thực hiện chuyển cơ sở, không mô tả phương tiện, điều kiện thực hiện hay tiêu chí lâm sàng.

### 7.5. Các nhánh ngoại lệ cần đặc tả

| Nhánh giả lập | Cách ghi nhận phù hợp | Bẫy phải ngăn |
|---|---|---|
| `QD-G88/v1` thực ra tham chiếu hồ sơ khác | Ghi xung đột liên kết, giao việc xác minh đúng đầu mối; chưa dùng tài liệu làm nguồn cho `DNC-G004` | Tự gộp hai hồ sơ hoặc đổi mã người bệnh để làm cho khớp |
| Có thể đã tồn tại một đề nghị cho cùng nguồn | Hiển thị ứng viên trùng để người có quyền đối chiếu; lệnh gửi lại cùng khóa thao tác không tạo bản mới | Gộp mọi đề nghị có cùng người bệnh, làm mất các ngữ cảnh độc lập |
| Tài liệu nguồn có phiên bản mới | Tạo phiên bản đề nghị mới hoặc việc đối chiếu theo quy trình; giữ tham chiếu cũ | Thay tệp nguồn tại chỗ khiến không biết trước đây đã đọc bản nào |
| Có phản hồi kỹ thuật từ cổng liên thông | Ghi nhận đúng là biên nhận kỹ thuật và gắn phiên bản thông điệp | Đánh dấu cơ sở đích đã chấp nhận |
| Người phụ trách đề nghị rút vì nhập nhầm ngữ cảnh | Ghi lý do, chủ thể và liên kết đề nghị thay thế nếu có; rà soát các tác vụ liên quan | Xóa đề nghị, tự hủy dịch vụ hoặc hoàn tiền |
| Không truy cập được tài liệu do quyền hạn | Ghi rõ cần kiểm tra quyền/nguồn, giao đúng đầu mối | Sao chép tài liệu sang chỗ công khai để “xử lý nhanh” |

### 7.6. Bộ đầu ra nghiệm thu từ đầu đến cuối

Bảng dưới là sổ sự kiện hành chính của ca, bổ sung cho bản ghi ở mục 7.2. Mã `EV-G01` đến `EV-G04` là định danh minh họa mới cho các sự kiện đã mô tả, không phải quyết định hoặc phản hồi phát sinh thêm. Cả bốn mốc cùng ngày 08/06/2030, UTC+07:00.

| Sự kiện | Phiên bản được tham chiếu | Tác nhân và bằng chứng | Kết quả được phép ghi nhận | Bất biến cần kiểm tra |
|---|---|---|---|---|
| `EV-G01`, 09:00, ghi nhận | Tạo `DNC-G004/v1` | `NV-G07`; lời nhắn `MSG-G18` chưa xác minh | Đã ghi nhận, chờ làm rõ nguồn và bên được đề nghị; `DP-G02` theo dõi, xem lại 09:30 | Không gán người nhập thành tác giả quyết định; phê duyệt/chấp nhận/bàn giao đều chưa có bằng chứng |
| `EV-G02`, 09:20, bổ sung nguồn | Tạo `v2`, giữ `v1` | Đầu mối bổ sung có quyền, tài khoản thực tế phải được nhật ký lưu; `QD-G88/v1` | Tham chiếu nguồn được xác minh hành chính, bên được đề nghị `ORG-GB`; sẵn sàng trình nếu đủ trường theo cấu hình | Không gửi ra ngoài; ba trục phê duyệt/chấp nhận/bàn giao vẫn chưa có bằng chứng |
| `EV-G03`, 09:25, đề xuất giao tác vụ | `TASK-G64` gắn `DNC-G004/v2` | `DP-G02`; sự kiện giao và đầu mối được giao có quyền | Tác vụ chờ nhận; `DP-G02` tiếp tục theo dõi | Bấm giao không xóa chủ sở hữu; trạng thái đề nghị chưa được ghi là giao thành công nếu thiếu bằng chứng nhận |
| `EV-G04`, 09:27, nhận tác vụ | `TASK-G64` gắn `DNC-G004/v2` | Đầu mối nhận có quyền; nhật ký bắt buộc lưu tài khoản nhận và bằng chứng nhận | Đã giao hàng đợi có chủ sở hữu; đầu mối nhận giữ trách nhiệm của đúng tác vụ | Không coi nhận tác vụ là chấp nhận của `ORG-GB` hoặc bàn giao người bệnh |

Ca không cung cấp mã tài khoản cụ thể của người bổ sung và người nhận; sản phẩm đặc tả giữ yêu cầu bắt buộc ghi đúng danh tính khi thao tác, không tự bịa tên người đã làm. Sự kiện tác vụ có lịch sử riêng, không cần tăng phiên bản nội dung đề nghị nếu nội dung không đổi. Người nhận phải tiếp nhận cả việc mở và mốc xem lại 09:30, hoặc lưu một thay đổi mốc được phép cùng lý do; không để mốc biến mất khi đổi đầu mối.

**Điều kiện nghiệm thu Given–When–Then:**

| Mã | Given: dữ kiện đã có | When: hành động được thử | Then: kết quả quan sát được |
|---|---|---|---|
| AC01 | `MSG-G18` chưa rõ nguồn, `NV-G07` chỉ có quyền ghi nhận | Lưu đề nghị lúc 09:00 | Tạo `v1` với nguồn cần làm rõ, tác giả quyết định chưa xác minh, chủ sở hữu `DP-G02`; không tạo quyết định chuyên môn |
| AC02 | `v1` đang tồn tại, đầu mối có quyền đã đối chiếu các thuộc tính hành chính của `QD-G88/v1` | Bổ sung nguồn và `ORG-GB` lúc 09:20 | Tạo `v2` liên kết `v1` và lý do sửa; không thay tệp nguồn cũ tại chỗ, không tự điền `approval_ref`, `acceptance_ref`, `handoff_ref` |
| AC03 | `TASK-G64` được giao lúc 09:25 nhưng chưa được nhận | Đọc hàng đợi | Vẫn thấy `DP-G02` theo dõi, trạng thái chờ nhận và mốc xem lại; không hiển thị đã bàn giao |
| AC04 | Đầu mối có quyền nhận đúng `TASK-G64` của `v2` lúc 09:27 | Xác nhận nhận tác vụ | Lưu người nhận, thời điểm và bằng chứng; đổi đúng chủ sở hữu tác vụ, giữ nguyên các trách nhiệm ngoài tác vụ |
| AC05 | Một tài liệu ứng viên cùng mã nhưng liên kết tới hồ sơ khác `NB-G104` | Thử dùng làm nguồn cho đề nghị | Ghi xung đột và tạo việc xác minh có chủ sở hữu; chưa coi nguồn đó đã hợp lệ, không gộp hồ sơ hoặc đổi liên kết cho khớp |
| AC06 | Chỉ mới chọn `ORG-GB`, chưa có hành động chia sẻ được cho phép | Lưu `v2` | Không có gói dữ liệu ra ngoài; người xem hàng đợi không mở được tài liệu vượt quyền qua liên kết trực tiếp |
| AC07 | Sổ nguồn có `DV-G41`: 300.000 đồng người bệnh, 600.000 đồng `PAYER-G4` | Tạo, cập nhật hoặc rút đề nghị | Tổng phân bổ vẫn 900.000 đồng; không phát sinh hoàn tiền hay đổi bên chịu tiền, không tự đổi lịch/chỉ định/kết quả |

Đầu ra cuối ca gồm bản ghi `v1`, `v2`, sổ sự kiện, tác vụ có người nhận, ma trận quyền ở mục 3.2 và bộ AC trên. Không có kết luận “đã chuyển”, không phát sinh lượt ở `ORG-GB`; nghiệp vụ ngoài ranh giới vẫn thuộc quy trình riêng.

### 7.7. Vì sao chọn thiết kế này?

1. **Lưu nguồn chưa rõ thay vì hợp thức hóa:** Cho phép ghi nhận thiếu nguồn cùng việc cần làm rõ để công việc không biến mất, nhưng không cấp cho lời nhắn giá trị của quyết định. Các trục độc lập giúp báo cáo không đếm nhầm một đề nghị thành một ca đã được chấp nhận.
2. **Phiên bản hóa nội dung, theo dõi tác vụ riêng:** `v1` giải thích điều từng được biết, `v2` thể hiện bổ sung có nguồn; lịch sử `TASK-G64` chứng minh ai nhận việc. Gộp chúng thành một trạng thái khiến phản hồi cũ dễ bị áp nhầm và mất dấu trách nhiệm.
3. **Giữ chủ sở hữu đến khi có nhận việc:** Sự kiện gửi giao có thể thành công về kỹ thuật trong khi chưa ai nhận; cơ chế này tránh khoảng trống từ 09:25 đến 09:27. Mốc xem lại là cam kết quản lý tác vụ, không là tiêu chí chuyên môn.
4. **Tách quyền truy cập và tác động liên phân hệ:** Xem hàng đợi không cấp quyền đọc nguồn hoặc gửi hồ sơ; tạo đề nghị không phải chứng từ dịch vụ hay tài chính. Nhờ vậy có thể kiểm thử không phát sinh chia sẻ, không tự hoàn tiền và không sửa đối tượng ngoài phạm vi.

## 8. Những quyết định BA cần làm rõ với cơ sở

Đây là các câu hỏi thiết kế vận hành, không phải câu hỏi xác định khi nào người bệnh cần chuyển:

- Ai được nhập thay? Cách xác minh tác giả nguồn và người được phép sửa bản ghi là gì?
- Khi chỉ có thông tin thuật lại, bản ghi được giữ ở hàng đợi nào, ai theo dõi và cần xác nhận những thuộc tính hành chính nào?
- Những mốc nào phải có tài liệu hoặc phản hồi riêng? Bằng chứng nào đủ cho từng mốc theo quy trình được phê duyệt?
- Khi sửa bên được đề nghị hoặc nguồn đầu vào, phiên bản nào bị thay thế và các tác vụ đang mở được thông báo ra sao?
- Nhóm điều phối, nhóm viện phí và chủ thể ngoài cơ sở cần từng nhóm dữ liệu gì? Ai phê duyệt phạm vi truy cập/chia sẻ đó?
- Khi đổi ca, mất kết nối hoặc quá mốc xem lại, ai vẫn nhận trách nhiệm theo dõi tác vụ?
- Quy trình nào chịu trách nhiệm xử lý lịch hẹn trùng, hồ sơ trùng, dịch vụ cần hủy, hoàn tiền và kết quả được điều chỉnh? Liên kết giữa chúng và đề nghị được giữ thế nào?

BA nên ghi quyết định thiết kế kèm chủ thể chấp thuận và phiên bản chính sách. Những điểm chưa thống nhất phải xuất hiện như vấn đề mở; không lấp bằng giả định chuyên môn của người viết yêu cầu.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy tài khoản nhập giúp làm người quyết định | Một trường “người lập” gộp nhiều vai trò, khiến lời nhắn chưa rõ nguồn có vẻ đã có thẩm quyền | Tách `recorded_by` khỏi tác giả nguồn; chưa xác minh thì hiển thị đúng nhãn và giao việc làm rõ, không tự điền người nhập |
| Dùng một nhãn “đã chuyển” cho cả ghi nhận, duyệt và nhận việc | Báo cáo tổng hợp sai mốc, người đọc tưởng cơ sở đích đã chấp nhận | Tách trục trạng thái; từng phép đổi phải kiểm tra bằng chứng và phiên bản. Nhận `TASK-G64` chỉ cập nhật tác vụ |
| Xóa `DP-G02` ngay sau bấm giao | Giao lệnh bị nhầm với nhận trách nhiệm, công việc có thể không ai theo dõi | Giữ người cũ đến khi nhận hợp lệ hoặc vào hàng đợi có người chịu trách nhiệm; ghi người nhận, thời điểm và mốc xem lại |
| Dùng phản hồi của `v1` để xác nhận `v2` | Chỉ đối chiếu mã đề nghị, bỏ qua phiên bản và bên được đề nghị, dẫn tới xác nhận nhầm phiên bản hoặc nhầm bên | Gắn phản hồi vào đúng bản; tạo việc đối chiếu có chủ sở hữu, không sửa trạng thái bản hiện hành từ bằng chứng cũ |
| Đưa toàn bộ hồ sơ vào hàng đợi hoặc gửi ngay khi chọn cơ sở đích | Đồng nhất quyền ghi nhận với quyền đọc và chia sẻ, làm lộ dữ liệu ngoài mục đích | Hiển thị tối thiểu; kiểm tra quyền khi mở từng tài liệu; chia sẻ là hành động riêng có người nhận xác thực và phạm vi được cho phép |
| Tạo đề nghị tự hủy dịch vụ và hoàn 900.000 đồng | Dùng sự kiện điều phối làm lệnh tài chính khi chưa biết giao dịch thu và thẩm quyền hủy, có thể hoàn sai số tiền hoặc sai bên nhận | Giữ phân bổ 300.000/600.000 đồng; nếu có yêu cầu hủy thì mở việc riêng, kiểm tra giao dịch nguồn và quyết định tài chính trước xử lý |
| Sửa đè nguồn hoặc tạo đề nghị mới mỗi lần gửi lại | Thiếu quản lý phiên bản và khóa chống lặp, mất lịch sử hoặc sinh tác vụ trùng | Sửa nội dung tạo bản mới có lý do; kiểm tra phiên bản khi lưu; cùng khóa/cùng nội dung trả lại kết quả cũ, cùng khóa/khác nội dung báo xung đột |

## Bài thực hành

Bốn bài là bốn ca độc lập, dùng dữ liệu giả lập, không cộng gộp tài chính hoặc sự kiện giữa các ca. Chỉ thiết kế việc ghi nhận và theo dõi hành chính; không bổ sung nội dung lâm sàng hay suy đoán quyết định tiếp theo.

### Bài 1. Từ lời nhắn đến bản ghi tối thiểu

**Đầu vào:** `NV-B11` có quyền ghi nhận tại `ORG-B1`, nhận lời nhắn `MSG-B11`: “có đề nghị chuyển cơ sở”, chưa xác minh tác giả và chưa nêu bên được đề nghị. Hồ sơ `NB-B11` và lượt `LK-B11` đã được đối chiếu khớp theo quyền. `DP-B11` phụ trách hàng đợi `Q-B11`; mốc xem lại giả lập là 10:30 ngày 09/06/2030 UTC+07:00. Không có bằng chứng phê duyệt, chấp nhận hoặc bàn giao.

**Đầu ra:** Lập bản ghi `DNC-B101/v1` với ít nhất 10 trường có giá trị hoặc nhãn thiếu rõ ràng. Tách danh sách trường hàng đợi khỏi nhóm tài liệu cần quyền riêng và giải thích mỗi nhóm; không gán `NV-B11` làm tác giả quyết định.

### Bài 2. Bảng sự kiện và nhận tác vụ

**Đầu vào:** Ca `DNC-B202` liên quan `NB-B22`, `LK-B22`. Lúc 11:00 ngày 10/06/2030 UTC+07:00, `NV-B22` ghi `v1` từ `MSG-B22` chưa rõ nguồn; `DP-B22` theo dõi, mốc xem lại 11:30. Lúc 11:10, `XM-B22` có quyền bổ sung nguồn `QD-B22/v1`, đã xác minh các thuộc tính hành chính và đúng liên kết; tài liệu nêu bên được đề nghị `ORG-B23`. Lúc 11:15, `DP-B22` giao `TASK-B22` cho `TN-B22` có quyền. Lúc 11:17, `TN-B22` xác nhận nhận việc cùng mốc xem lại 11:30. Không có hành động chia sẻ hoặc bằng chứng cho các mốc tiếp theo.

**Đầu ra:** Lập bảng bốn sự kiện, gồm phiên bản đề nghị, tác nhân, bằng chứng, chủ sở hữu và trục được đổi. Nêu ba trạng thái không được tự đổi sau lúc 11:17 và lý do.

### Bài 3. Ngoại lệ phiên bản, lệnh lặp và rút đề nghị

**Đầu vào:** `DNC-B303/v1` nêu `ORG-B31`; `v2` hiện hành đã thay bằng `ORG-B32`, giữ bản cũ. Phản hồi `REP-B31` đã được xác thực nhưng chỉ tham chiếu `v1` và `ORG-B31`. Lệnh tạo tác vụ của `v2` có khóa `KEY-B30` đã thành công; giao diện gửi lại đúng khóa và nội dung. Người có quyền sau đó yêu cầu rút `v2` do nhập nhầm ngữ cảnh, ghi rõ lý do. Sổ dịch vụ `DV-B30` chỉ cho biết phân bổ người bệnh 300.000 đồng và bên chi trả 600.000 đồng; không có giao dịch thu hoặc quyết định tài chính được cung cấp. Một người dùng khác còn mở biểu mẫu sửa `v1`.

**Đầu ra:** Viết bốn điều kiện Given–When–Then kiểm tra phản hồi cũ, lệnh gửi lại, lưu biểu mẫu cũ và rút đề nghị. Tính tổng phân bổ, nêu số tiền hoàn có thể xác định được hay chưa, và chỉ rõ lịch sử/tác vụ cần rà soát khi rút.

### Bài 4. Thiết kế nghiệm thu quyền và ranh giới đối tượng

**Đầu vào:** `DNC-B404/v1` đã ghi nhận tại `ORG-B4`. `DP-B44` chỉ được xem hàng đợi và cập nhật điều phối, không mở tài liệu nguồn hoặc chia sẻ ngoài. `XM-B44` có quyền đọc nguồn để xác minh hành chính, không có quyền gửi ngoài hoặc tạo quyết định chuyên môn. Bên được đề nghị chưa xác thực đầu mối nhận. Có một hồ sơ ứng viên trùng tên, hai lịch hẹn có thời gian giao nhau, một yêu cầu hủy dịch vụ đã thu và thông báo kết quả `KQ-B44/v2` thay `v1`; mỗi việc thuộc quy trình riêng, chưa có quyết định xử lý trong ca.

**Đầu ra:** Lập ma trận quyền cho hai vai trò, gồm xem hàng đợi, đọc nguồn, cập nhật điều phối, chia sẻ ngoài và tạo quyết định. Viết bốn điều kiện nghiệm thu giữ ranh giới hồ sơ/lịch hẹn/dịch vụ/kết quả, đồng thời nêu phản ứng khi `DP-B44` mở liên kết nguồn trực tiếp và khi thử gửi dữ liệu ra ngoài.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

| Trường | Giá trị gợi ý |
|---|---|
| Mã và phiên bản | `DNC-B101`, `1` |
| Đơn vị nguồn | `ORG-B1` |
| Hồ sơ và lượt | `NB-B11`, `LK-B11`, đã đối chiếu khớp theo quyền |
| Tham chiếu lời nhắn | `MSG-B11`; chưa có tài liệu quyết định được xác minh |
| Người nhập / tác giả quyết định nguồn | `NV-B11` / chưa xác minh |
| Trạng thái nguồn | Cần làm rõ |
| Bên được đề nghị | Chưa xác định |
| Việc thiếu | Xác minh tác giả/phiên bản nguồn và xác định bên được đề nghị |
| Người theo dõi / hàng đợi | `DP-B11` / `Q-B11` |
| Mốc xem lại | 09/06/2030 10:30 UTC+07:00 |
| Phê duyệt / chấp nhận / bàn giao | Từng trục đều chưa có bằng chứng |
| Chia sẻ ngoài | Chưa thực hiện |

Thời điểm tạo thực tế phải được hệ thống ghi khi lưu, không lấy mốc 10:30 làm thời điểm tạo. Hàng đợi chỉ cần mã đề nghị, liên kết hồ sơ/lượt theo quyền, phiên bản, nhãn thiếu, chủ sở hữu và mốc xem lại để theo dõi việc. Tài liệu nguồn cùng nội dung chuyên môn không hiển thị toàn văn; mở liên kết cũng cần kiểm tra quyền riêng. Cách tách này giữ đúng vai trò người nhập và không mở rộng quyền chỉ vì cần điều phối.

### Đáp án bài 2

| Mốc | Phiên bản / tác nhân / bằng chứng | Chủ sở hữu và trục được đổi |
|---|---|---|
| 11:00 | Tạo `v1`; `NV-B22`, `MSG-B22` chưa rõ nguồn | `DP-B22`; ghi nhận chờ bổ sung, nguồn cần làm rõ, mốc 11:30 |
| 11:10 | Tạo `v2` giữ `v1`; `XM-B22`, `QD-B22/v1` và dấu vết xác minh | `DP-B22` vẫn theo dõi; cập nhật nguồn và `ORG-B23`; sẵn sàng trình khi đủ trường cấu hình |
| 11:15 | `TASK-B22` liên kết `v2`; `DP-B22` giao cho `TN-B22` | `DP-B22` chưa được xóa; tác vụ chờ nhận |
| 11:17 | `TN-B22` nhận đúng tác vụ của `v2`, có bằng chứng nhận | `TN-B22` giữ việc hành chính cùng mốc 11:30; tác vụ đã nhận, đề nghị đã giao có chủ sở hữu |

Phê duyệt, chấp nhận của bên được đề nghị và bàn giao vẫn “chưa có bằng chứng”, vì không sự kiện nào trong bốn mốc cung cấp quyết định hoặc xác nhận tương ứng. Không tạo `v3` chỉ vì nhận tác vụ nếu nội dung đề nghị không đổi; lịch sử tác vụ vẫn phải đủ. Không gửi dữ liệu chỉ vì `ORG-B23` đã được điền.

### Đáp án bài 3

1. **Phản hồi cũ:** Given `REP-B31` chỉ gắn `v1`/`ORG-B31`, When ghi nhận phản hồi, Then lưu vào `v1`, giữ trạng thái chấp nhận của `v2` chưa có bằng chứng và tạo việc đối chiếu có chủ sở hữu. Xác thực người phản hồi không làm phản hồi trở thành bằng chứng cho một phiên bản khác.
2. **Lệnh lặp:** Given khóa `KEY-B30` với cùng nội dung đã thành công, When gửi lại, Then trả về cùng kết quả và cùng mã tác vụ, không tạo tác vụ thứ hai. Nhật ký có thể ghi lần thử lại nhưng chỉ có một tác động nghiệp vụ.
3. **Biểu mẫu cũ:** Given `v2` hiện hành trong khi biểu mẫu đang dựa trên `v1`, When người dùng lưu, Then báo xung đột phiên bản, giữ `v2` và yêu cầu đối chiếu trước lưu mới; không âm thầm ghi đè dữ liệu mới.
4. **Rút có lưu vết:** Given người có quyền cung cấp lý do nhập nhầm ngữ cảnh, When rút `v2`, Then ghi người, thời điểm, lý do và phiên bản; giữ `v1`, `v2`, nguồn và `REP-B31`, rà soát các tác vụ đang mở để đóng/đổi việc theo quyền. Không tự đảo dịch vụ, tài chính hoặc xóa lịch sử.

Tổng phân bổ là 300.000 + 600.000 = **900.000 đồng**. Chưa thể xác định tiền hoàn vì phân bổ không chứng minh đã thu bao nhiêu và chưa có quyết định hủy/tài chính. Kết quả kiểm thử là **không phát sinh giao dịch hoàn tự động**, không phải kết luận quyền được hoàn bằng 0.

### Đáp án bài 4

| Hành động | `DP-B44` | `XM-B44` |
|---|---|---|
| Xem hàng đợi | Có, tối thiểu theo phạm vi | Chỉ nếu chính sách giao nhiệm vụ cũng cấp quyền; đề chưa xác nhận |
| Đọc nguồn | Không | Có trong phạm vi xác minh hành chính |
| Cập nhật điều phối | Có theo phân quyền đã nêu | Chưa được cấp trong đề; không suy ra từ quyền đọc nguồn |
| Chia sẻ ngoài | Không | Không |
| Tạo quyết định chuyên môn | Không | Không |

Bốn điều kiện nghiệm thu gợi ý: (1) thấy ứng viên trùng tên chỉ tạo việc đối chiếu có người phụ trách, không tự gộp hồ sơ; (2) phát hiện lịch giao nhau chỉ liên kết việc kiểm tra lịch, không tự hủy/đặt lại; (3) tiếp nhận yêu cầu hủy dịch vụ đã thu chỉ mở tác vụ riêng liên kết giao dịch nguồn, chưa hủy hay hoàn tiền; (4) có thông báo `KQ-B44/v2` thì tạo việc đối chiếu tham chiếu kết quả theo quyền, giữ lineage `v1`–`v2`, không sửa nội dung hoặc âm thầm thay bản từng được dùng. Các tác vụ phải có chủ sở hữu và bằng chứng xử lý riêng.

Khi `DP-B44` mở liên kết nguồn trực tiếp, từ chối truy cập và ghi sự kiện kiểm tra quyền phù hợp, không trả nội dung tài liệu. Khi thử chia sẻ ngoài, ngăn gửi vì không có quyền và đầu mối chưa được xác thực; ghi kết quả từ chối và giao việc kiểm tra quyền nếu quy trình yêu cầu. Không đưa tài liệu vào nhật ký hay thông báo rộng để bù cho việc bị chặn. Cách xử lý này giữ nguyên quyền riêng của từng đối tượng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng biết mã tài liệu nguồn nhưng hai người ở hàng đợi có thể nhận kết quả truy cập khác nhau?
2. “Chưa có bằng chứng chấp nhận” có đồng nghĩa cơ sở được đề nghị đã từ chối không? Cần thể hiện khác nhau thế nào?
3. Phân biệt biên nhận kỹ thuật, xác nhận nhận tác vụ và xác nhận chấp nhận của bên được đề nghị.
4. Một tài liệu có dấu vết nguồn gốc tốt có tự chứng minh người phát hành có quyền phê duyệt mọi mốc không?
5. Nếu vượt mốc xem lại hành chính, điều gì được phép phát sinh và điều gì không được tự suy ra?
6. Vì sao tổng phân bổ 900.000 đồng không đủ để suy ra số tiền được hoàn khi rút đề nghị?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã chỉ giúp định danh tài liệu; quyền mở còn phụ thuộc vai trò, mục đích và phạm vi được giao. Kiểm tra phải chạy tại điểm truy cập, kể cả liên kết trực tiếp, không chỉ ẩn nút trên giao diện.
2. Không. Chưa có bằng chứng là chưa xác lập được mốc; từ chối là một phản hồi cần đúng chủ thể, yêu cầu và phiên bản. Tách hai nhãn để không báo cáo thiếu phản hồi thành quyết định từ chối.
3. Biên nhận kỹ thuật chứng minh thông điệp đến thành phần kỹ thuật; nhận tác vụ chứng minh đầu mối nhận một công việc xác định; chấp nhận của bên được đề nghị cần phản hồi nghiệp vụ được xác thực cho đúng yêu cầu/phiên bản. Không loại nào thay thế loại kia.
4. Không. Nguồn gốc giúp truy ai tạo/sửa và dựa trên phiên bản nào; thẩm quyền phê duyệt còn do phân quyền và quy trình quy định. Cần kiểm tra đúng vai trò và phạm vi của hành động riêng, không dựa vào mã băm hoặc lịch sử để tự cấp quyền.
5. Có thể nhắc việc hoặc chuyển cấp theo chính sách, giữ người theo dõi và lưu bằng chứng. Không tự phê duyệt, chấp nhận, bàn giao hoặc suy ra quyết định chuyên môn chỉ từ thời gian chờ.
6. Phân bổ cho biết phần trách nhiệm được ghi nhận, không cho biết dòng tiền thực thu, trạng thái dịch vụ hoặc quyết định xử lý. Rút đề nghị chỉ thay đổi công việc điều phối; hoàn tiền phải qua quy trình tài chính riêng với giao dịch nguồn và thẩm quyền phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Bản ghi tách người nhập thay, người đề nghị và tác giả quyết định nguồn; chưa xác minh được hiển thị đúng là chưa xác minh.
- [ ] Hồ sơ, lịch hẹn, lượt phục vụ, chỉ định và kết quả có định danh riêng; đề nghị chỉ liên kết, không tự sửa vòng đời của chúng.
- [ ] Mỗi lần sửa nội dung giữ phiên bản trước, nguồn/phiên bản nguồn, người sửa, thời điểm và lý do; lưu biểu mẫu cũ bị kiểm tra xung đột.
- [ ] Các trục ghi nhận, xác minh, phê duyệt, chấp nhận và bàn giao không tự cập nhật thay nhau; từng mốc có bằng chứng đúng phiên bản.
- [ ] Mọi việc mở có chủ sở hữu, hàng đợi và mốc xem lại; bấm giao chưa có nhận hợp lệ không xóa người theo dõi.
- [ ] Phản hồi của bản cũ được lưu đúng bản, không xác nhận bản hiện hành và có việc đối chiếu được phân công.
- [ ] Gửi lại cùng khóa/cùng nội dung không tạo thêm đề nghị hoặc tác vụ; cùng khóa/khác nội dung không bị chấp nhận như lệnh cũ.
- [ ] Quyền mở tài liệu được kiểm tra qua giao diện, liên kết trực tiếp, tìm kiếm, thông báo và xuất tệp; hàng đợi không lộ toàn bộ hồ sơ.
- [ ] Chọn bên được đề nghị không phát sinh chia sẻ; chia sẻ riêng cần đúng quyền, mục đích, phạm vi và người nhận xác thực.
- [ ] Rút đề nghị giữ lịch sử và rà soát tác vụ liên quan; không tự gộp hồ sơ, hủy lịch/dịch vụ, sửa kết quả hay chuyển trách nhiệm phục vụ.
- [ ] Sổ nguồn giữ phân bổ đúng từng bên; không suy ra tiền đã thu hoặc tiền hoàn từ phân bổ, không sinh giao dịch tài chính do riêng đề nghị.
- [ ] Tất cả ca và thời hạn trong bài là giả lập, chỉ phục vụ quản lý hành chính; không chứa tiêu chí lâm sàng, lựa chọn cơ sở theo tình trạng hoặc hướng dẫn chuyển thực tế.

## Ghi nhớ

**Điểm cần giữ lại:** Ghi nhận đề nghị phải trung thực với nguồn, đúng ngữ cảnh và có người theo dõi. Mỗi bước phê duyệt, chấp nhận hoặc bàn giao cần thẩm quyền và bằng chứng riêng; không bước nào được suy ra chỉ vì đề nghị đã xuất hiện trên hệ thống.

## Tài liệu tham khảo

Các tài liệu dưới đây được dùng để đối chiếu ranh giới khái niệm, không phải để suy ra rằng mô hình học tập đã đáp ứng một hồ sơ tích hợp hoặc yêu cầu pháp lý cụ thể. Tên trường và trạng thái trong bài là thiết kế minh họa; khi tích hợp phải xác định phiên bản tiêu chuẩn, hồ sơ áp dụng và quy tắc của các bên.

- [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html) phân biệt ý định của yêu cầu và mô tả việc dùng tài nguyên cho trao đổi yêu cầu giới thiệu/chuyển tiếp. Không ánh xạ bản ghi chỉ mới được thuật lại thành một yêu cầu có thẩm quyền nếu chưa xác định đúng ý định và nguồn.
- [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html) mô tả công việc và trạng thái thực hiện, có thể theo dõi song song với tài nguyên được yêu cầu xử lý. Điều này hỗ trợ tư duy tách tác vụ điều phối khỏi nội dung quyết định nguồn.
- [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html) mô tả nguồn gốc và các tác nhân/hoạt động ảnh hưởng tới phiên bản dữ liệu. Bài học vận dụng ý tưởng truy nguyên phiên bản, không coi nguồn gốc dữ liệu tự động là phê duyệt nghiệp vụ.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html) phục vụ ghi nhận sự kiện kiểm tra, nhất là bảo mật và truy cập. Dấu vết ai đã đọc hoặc xuất thông tin có mục đích khác với tài liệu nguồn của đề nghị.

