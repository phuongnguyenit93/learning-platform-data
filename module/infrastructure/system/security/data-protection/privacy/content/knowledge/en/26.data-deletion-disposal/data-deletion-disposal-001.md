# Right to erasure và yêu cầu xóa

Một người học gửi yêu cầu: **“Tôi muốn xóa tài khoản và toàn bộ thông tin của mình trên nền tảng.”** Nhóm hỗ trợ bấm nút `Delete account`, bản ghi hồ sơ không còn xuất hiện trên giao diện. Nhưng lịch sử tiến độ vẫn nằm trong kho phân tích, file bài tập có phiên bản cũ trên object storage, log có địa chỉ email, bản sao lưu chứa snapshot tháng trước, hệ thống gửi email vẫn còn danh sách nhận, và nhà cung cấp AI từng xử lý nội dung bài tập có thể lưu prompt theo điều kiện dịch vụ.

Yêu cầu đã được giải quyết chưa? Câu trả lời **không thể dựa duy nhất vào việc một hàng trong database biến mất**. Đồng thời, cũng không thể mặc định người yêu cầu có quyền buộc tổ chức xóa **mọi dấu vết ở mọi nơi, ngay lập tức và bất kể nghĩa vụ khác**. Cần xác định quyền và điều kiện áp dụng, xác minh đúng người, phân loại từng hoạt động xử lý, nhận diện dữ liệu và bản sao, xử lý ngoại lệ hợp lệ, thực hiện/kiểm chứng các hành động cần thiết, rồi phản hồi trung thực về kết quả và phần còn được giữ.

**Right to erasure** thường được dịch là **quyền yêu cầu xóa dữ liệu cá nhân** hoặc **quyền được xóa dữ liệu** trong những khung pháp lý có quy định tương ứng. Một **yêu cầu xóa** là sự kiện vận hành cụ thể do cá nhân hoặc người đại diện phù hợp đưa ra. Hệ thống phải xử lý yêu cầu theo **luật, mục đích, căn cứ và vai trò của từng bên**, chứ không suy rằng sự tồn tại của nút “xóa tài khoản” đã đáp ứng trọn vẹn mọi quyền.

Bài thuộc chương **Xóa và hủy dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**, gắn với bảo vệ quyền riêng tư suốt vòng đời dữ liệu cá nhân: **xác định mục đích, tối thiểu hóa thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư**.

> **Lưu ý pháp lý:** Điều kiện phát sinh quyền xóa, giới hạn và ngoại lệ, việc thông báo cho bên nhận, trách nhiệm của controller/processor hoặc các vai trò tương ứng, thời hạn phản hồi và thủ tục giải quyết **khác nhau theo pháp luật và tình huống**. Ví dụ dưới đây mô tả một quy trình kỹ thuật/giáo dục, không là ý kiến pháp lý cho một yêu cầu cụ thể. Nếu nhắc tới các nguyên tắc quen thuộc của *right to erasure* (chẳng hạn trong GDPR), không tự áp dụng nguyên văn cho mọi quốc gia hay mọi hoạt động của nền tảng. Không dùng số ngày SLA minh họa làm thời hạn luật định.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **yêu cầu xóa, quyền xóa theo luật, đóng tài khoản, hủy dữ liệu theo hạn lưu và dừng một mục đích xử lý**.
2. Phân tích yêu cầu dựa trên **danh tính, dữ liệu của ai, hoạt động xử lý, căn cứ/điều kiện, ngoại lệ và vai trò các bên**.
3. Nhận diện các lý do có thể làm phát sinh quyền xóa và những trường hợp có thể cần **giữ dữ liệu có giới hạn**, tùy luật áp dụng.
4. Thiết kế quy trình **tiếp nhận → xác minh → phân loại → quyết định → thực thi → kiểm chứng → phản hồi → đóng/mở lại**.
5. Lập bản đồ dữ liệu người học qua database, file, logs, cache, queue, search index, warehouse, backups, vendor và dữ liệu AI.
6. Phân biệt **hard delete, soft delete, tombstone, cryptographic erasure, pseudonymization, anonymization và ngừng xử lý**.
7. Triển khai quy trình xóa phân tán có **idempotency, retry, trạng thái công việc, quan sát và chống phục hồi dữ liệu đã xóa**.
8. Kiểm soát quyền truy cập, bảo mật bằng chứng, giữ tối thiểu dữ liệu trong hồ sơ quyền và giảm rủi ro xóa nhầm.
9. Xử lý yêu cầu gồm **nhiều mục đích, người đại diện, dữ liệu bên thứ ba, quyền khác và bản sao do bên nhận giữ**.
10. Xây dựng ma trận kiểm thử và checklist giúp kết luận thực chất thay vì dựa vào một trạng thái `success` trên UI.

## 2. Phân biệt quyền yêu cầu xóa với thao tác xóa kỹ thuật

### 2.1. Yêu cầu của người có dữ liệu

Đây là tín hiệu một cá nhân muốn dữ liệu liên quan đến họ không còn được xử lý/lưu giữ trong một phạm vi nhất định. Họ có thể nói:

- “Xóa toàn bộ tài khoản của tôi.”
- “Xóa lịch sử tìm kiếm.”
- “Xóa bài tập tôi từng nộp.”
- “Đừng dùng email của tôi để gửi quảng cáo nữa.”
- “Tôi rút lại sự đồng ý cho gợi ý cá nhân hóa.”
- “Xóa thông tin không chính xác về tôi.”
- “Hãy xóa dữ liệu của con tôi.”
- “Tôi đã nghỉ việc, xóa dữ liệu đào tạo của tôi.”

**Không phải mọi câu trên có cùng ý nghĩa pháp lý hoặc cùng hành động kỹ thuật.** Yêu cầu ngừng marketing có thể là thay đổi một mục đích; việc xóa toàn bộ hồ sơ có thể ảnh hưởng cả nghĩa vụ hoặc mục đích khác; thông tin sai có thể thuộc quyền sửa hoặc quyền xóa tùy điều kiện.

### 2.2. Quyền xóa theo luật

Quyền này chỉ phát sinh và có phạm vi theo **khung luật đang áp dụng**. Nó có thể phụ thuộc lý do yêu cầu, mục đích/căn cứ xử lý, quyền phản đối, rút lại đồng ý, dữ liệu của trẻ em, nghĩa vụ xóa bắt buộc và ngoại lệ. Tổ chức không nên tự đặt một quy tắc “mọi yêu cầu xóa đều được chấp nhận toàn bộ” hoặc “tất cả đều bị từ chối vì có log”.

### 2.3. Xóa theo retention

Một dữ liệu có thể phải xóa hoặc hủy khi **mục đích kết thúc hoặc hết thời hạn lưu** ngay cả khi không ai gửi yêu cầu. Đây là phần quản trị vòng đời, liên quan chặt chẽ nhưng không phải tất cả đều là yêu cầu quyền chủ thể.

### 2.4. Đóng tài khoản

Đóng tài khoản có thể làm vô hiệu hóa đăng nhập và hiển thị, nhưng chưa chắc xóa hồ sơ, giao dịch, nội dung, dữ liệu dẫn xuất hay dữ liệu đã chuyển cho bên khác. Không dùng trạng thái `account_closed=true` làm bằng chứng mọi dữ liệu đã được xóa.

### 2.5. Hủy dữ liệu vật lý

Hủy ổ đĩa hoặc phương tiện lưu chứa dữ liệu khi thải bỏ thiết bị có quy trình riêng. Hủy vật lý một thiết bị **không thay việc xử lý bản sao trên cloud**, và ngược lại, xóa bản ghi logic không có nghĩa dữ liệu đã biến mất khỏi mọi phương tiện.

## 3. Khi nào phải xem xét xóa?

Không nên học thuộc một danh sách rồi áp máy móc. Các tình huống dưới đây là **những nhóm lý do thường gặp trong những chế độ bảo vệ dữ liệu có quyền xóa**, cần đối chiếu với luật và điều kiện thực tế.

| Nhóm tình huống | Ví dụ trong nền tảng học tập | Câu hỏi bắt buộc |
| --- | --- | --- |
| Mục đích không còn cần dữ liệu | Chương trình tùy chọn đã kết thúc, không cần lịch sử chi tiết. | Có mục đích hoặc nghĩa vụ giữ hợp lệ nào khác không? |
| Rút lại đồng ý khi hoạt động dựa trên đồng ý | Người học dừng gợi ý AI tùy chọn. | Hoạt động này thực sự dựa trên đồng ý? Có căn cứ khác cho phần dữ liệu nào? |
| Phản đối xử lý trong điều kiện luật cho phép | Người dùng phản đối việc tạo hồ sơ phục vụ một mục đích cụ thể. | Phạm vi quyền, điều kiện và ngoại lệ áp dụng là gì? |
| Xử lý không phù hợp pháp luật | Dữ liệu được thu hoặc dùng vượt điều kiện áp dụng. | Mức độ, nguồn, bên nhận và nghĩa vụ khắc phục nào? |
| Nghĩa vụ xóa theo luật/quyết định có thẩm quyền | Một nhóm dữ liệu buộc xóa trong điều kiện cụ thể. | Phạm vi, thời hạn, chứng cứ và ngoại lệ? |
| Dữ liệu trẻ em hoặc thu trực tuyến trong bối cảnh đặc thù | Người đại diện phù hợp yêu cầu xử lý dữ liệu của trẻ. | Quyền đại diện, luật, lợi ích của trẻ và nhóm dữ liệu? |
| Kết thúc retention | Bản ghi phiên kỹ thuật hết hạn và không còn mục đích. | Hạn lưu thực tế ở log, cache, backup, vendor? |

**Lý do hợp lệ không tự nói rằng phải xóa mọi loại dữ liệu có cùng email.** Một dữ liệu có thể được dùng đồng thời cho những mục đích khác nhau, với điều kiện và trách nhiệm riêng. Cần thực hiện **theo mục đích/nguồn**.

### 3.1. “Tôi rút đồng ý” không phải lệnh xóa mọi thứ

Nếu một hoạt động thực sự dựa trên sự đồng ý, việc rút lại có thể ảnh hưởng hoạt động đó theo luật áp dụng. Nhưng dữ liệu cần cho **vận hành tài khoản, nghĩa vụ lưu chứng từ hoặc bảo mật** có thể được đánh giá khác. Không tự xóa nhầm dữ liệu mà cá nhân vẫn cần hoặc tổ chức phải xử lý theo điều kiện khác.

### 3.2. “Tôi không dùng nữa” vẫn cần phản hồi

Một yêu cầu không nêu lý do có thể vẫn đủ để bắt đầu quy trình tiếp nhận, xác minh và đánh giá. Đừng từ chối tự động chỉ vì cá nhân chưa trích dẫn đúng điều luật hoặc mẫu biểu.

### 3.3. “Xóa khỏi màn hình” không phải tiêu chí đủ

Việc một bản ghi không còn trả về qua API của người dùng **không chứng minh** đã xóa khỏi kho khác, vendor, snapshot, queue hoặc bản sao tạm. Cần kết luận theo phạm vi và các bước đã kiểm chứng.

## 4. Những giới hạn, ngoại lệ và nghĩa vụ giữ có thể liên quan

Không phải yêu cầu nào cũng dẫn đến xóa toàn bộ. Tùy luật và vai trò, có thể tồn tại các lý do hợp lệ để giữ một số dữ liệu trong phạm vi hẹp, chẳng hạn:

- Thực hiện **nghĩa vụ pháp lý** hoặc lưu giữ bắt buộc theo tình huống.
- Thực hiện nhiệm vụ có căn cứ theo luật.
- Bảo vệ hoặc thực hiện **quyền yêu cầu pháp lý, chứng cứ, tranh chấp** trong điều kiện cho phép.
- Đảm bảo một lợi ích, quyền hoặc hoạt động được pháp luật bảo vệ (ví dụ tự do biểu đạt/thông tin, nếu áp dụng).
- Mục đích lưu trữ lợi ích công, nghiên cứu hay thống kê với **điều kiện và bảo đảm riêng**, nếu luật cho phép.
- Hoạt động sức khỏe cộng đồng hoặc các trường hợp đặc thù khác theo luật liên quan.
- Các nghĩa vụ và ngoại lệ khác mà luật/hợp đồng phù hợp cho phép hoặc yêu cầu.

Bảng dưới đây **không tự xác nhận** một hệ thống học tập có bất kỳ ngoại lệ nào:

| Dữ liệu | Lý do bên vận hành có thể nêu | Việc cần kiểm tra |
| --- | --- | --- |
| Bản ghi thanh toán | Nghĩa vụ lưu chứng từ. | Loại chứng từ, phạm vi dữ liệu phải giữ, thời hạn luật định. |
| Log an ninh | Điều tra sự cố, bảo vệ hệ thống. | Có căn cứ giữ, mức dữ liệu cần, hạn và quyền truy cập? |
| Kết quả chứng nhận | Nghĩa vụ cấp chứng nhận hoặc hồ sơ theo chương trình. | Vai trò tổ chức nào, hợp đồng/luật nào, có cần giữ tên hoặc điểm chi tiết? |
| Hồ sơ tranh chấp | Chứng cứ liên quan vụ việc cụ thể. | Phạm vi legal hold, owner, mốc rà soát và điều kiện kết thúc. |
| Dữ liệu nghiên cứu | Hoạt động được phép theo điều kiện riêng. | Căn cứ, bảo đảm giảm nhận diện, quyền và rủi ro tái nhận diện. |
| Bản sao backup | Khả năng phục hồi hệ thống. | Có cách hạn chế sử dụng, lịch hết hạn và tái áp quyết định sau restore không? |

### 4.1. “Legal hold” phải có phạm vi

Một nhãn `legal_hold=true` trên toàn bộ tài khoản có thể dẫn tới giữ thừa. Nên ghi **căn cứ, tập dữ liệu, vụ việc hoặc mục đích, người phê duyệt, mốc xem lại và điều kiện gỡ hold**. Không dùng legal hold chung để ngăn tất cả quyền một cách vô thời hạn.

### 4.2. Bảo mật không tự biện minh lưu mãi

Log cần thiết để bảo vệ hệ thống có thể được giữ theo chính sách phù hợp, nhưng điều đó không tự cho phép **ghi toàn bộ request body, email và bài làm vô thời hạn**. Hãy giảm dữ liệu, giới hạn truy cập, điều kiện sử dụng và thời hạn.

### 4.3. Lợi ích của bên thứ ba

Một file bài tập có thể chứa dữ liệu của người khác; một diễn đàn có bài viết liên quan nhiều người. Xóa toàn bộ nội dung có thể ảnh hưởng quyền hoặc dữ liệu của bên khác, tùy ngữ cảnh. Cần đánh giá **từng đối tượng, quyền, mục đích và phương án sửa/che/tách** thay vì xóa mù quáng.

### 4.4. Nếu không xóa toàn bộ

Phải quyết định **phần nào được xóa, phần nào giữ, vì sao, ai được xem và bao lâu**, đồng thời cân nhắc hạn chế xử lý hoặc tách dữ liệu lưu giữ khỏi hệ thống nghiệp vụ. Phản hồi không nên viết “đã xóa tất cả” nếu có phần giữ hợp lệ.

## 5. Một bản ghi, nhiều mục đích: quyết định theo phạm vi

### 5.1. Không gộp căn cứ xử lý

Một email có thể xuất hiện trong:

- Tài khoản học tập.
- Danh sách gửi thông báo vận hành.
- Danh sách marketing tùy chọn.
- Log đăng nhập.
- Chứng từ hoặc biên bản hỗ trợ.
- Hồ sơ quyền/xóa nhằm tránh tiếp tục gửi ngoài phạm vi.

Mỗi cách dùng có thể có điều kiện, chủ sở hữu và thời hạn khác nhau. **Xóa khỏi marketing** không tự đồng nghĩa xóa bản liên lạc đang cần cho thông báo dịch vụ; nhưng không thể dùng bản giữ cho thông báo dịch vụ **để lách việc người dùng dừng marketing**.

### 5.2. Ma trận mục đích và kết quả

| Nguồn/hoạt động | Mục đích | Hành động có thể cần xem | Điều kiện cần quyết định |
| --- | --- | --- | --- |
| Hồ sơ cá nhân | Quản lý tài khoản | Xóa hoặc khóa khi yêu cầu hợp lệ. | Có nghĩa vụ khác hoặc nhu cầu phục vụ người dùng? |
| Event học tập chi tiết | Hiển thị tiến độ/hỗ trợ học. | Xóa, giảm, hạn chế hoặc giữ một phần. | Mục đích còn và quyền áp dụng? |
| Danh sách marketing | Tiếp thị tùy chọn. | Ngừng sử dụng, xóa dữ liệu tương ứng khi cần. | Lựa chọn/quyền theo mục đích và cơ chế suppression. |
| Log an ninh | Phát hiện điều tra sự cố. | Hạn chế, giảm dữ liệu, xóa theo hạn hoặc trường hợp cụ thể. | Nghĩa vụ/căn cứ lưu riêng và retention. |
| Hồ sơ thanh toán | Nghĩa vụ tài chính/chứng từ. | Giữ phần bắt buộc với quyền hẹp; xóa phần thừa. | Luật, phạm vi dữ liệu và hạn giữ. |
| Kho phân tích | Báo cáo/đánh giá chức năng. | Xóa bản ghi hoặc tách liên kết; đánh giá kết quả tổng hợp. | Tính nhận diện và mục đích được phép. |
| Vendor AI | Tạo gợi ý/feedback. | Ngừng gửi, xử lý prompt/output theo điều kiện. | Vai trò vendor, hợp đồng, loại bản sao, quyền. |
| Hồ sơ chứng nhận | Xác nhận kết quả. | Xóa hoặc giữ đúng phần cần nếu có căn cứ. | Nghĩa vụ chứng nhận và loại dữ liệu. |

Không có ô nào là “xóa mặc định trong mọi quốc gia”. Ma trận giúp nhóm **tìm đúng câu hỏi** và ghi quyết định có bằng chứng.

### 5.3. Phạm vi có thể chỉ là một mục đích

Người dùng có thể yêu cầu “đừng dùng dữ liệu tôi để gợi ý AI”. Việc này trước tiên cần xác định quyền và ngừng **luồng gợi ý**, chứ không nên mặc định xóa chứng nhận học tập hoặc khóa tài khoản.

### 5.4. Cần giải thích khi yêu cầu quá rộng hoặc mơ hồ

Nếu người dùng nói “xóa hết” và có nhiều tài khoản/đơn vị, tổ chức có thể cần làm rõ phạm vi theo quy trình phù hợp. Nhưng không nên dùng việc làm rõ làm **cớ kéo dài vô hạn** một yêu cầu đã đủ thông tin, hoặc mặc định đồng hồ pháp lý dừng mà chưa có cơ sở.

## 6. Những kỹ thuật thường bị gọi chung là “xóa”

| Kỹ thuật | Mô tả | Có đáp ứng một yêu cầu xóa cụ thể không? |
| --- | --- | --- |
| **Hard delete (logical record)** | Loại bản ghi khỏi cấu trúc truy vấn/DB hiện hành. | Có thể là một bước; cần xem replica, backup, log, cache và downstream. |
| **Soft delete** | Đặt `deleted_at` hoặc trạng thái ẩn. | Chỉ ẩn/hạn chế, chưa phải xóa mọi dữ liệu. |
| **Tombstone** | Dấu tối thiểu cho biết bản ghi đã bị xóa, hỗ trợ đồng bộ. | Giúp tránh tái tạo; tombstone có thể vẫn là dữ liệu cá nhân. |
| **Anonymization** | Biến đổi làm không còn nhận diện theo chuẩn pháp lý/kỹ thuật áp dụng. | Chỉ khi thực sự đạt điều kiện; không mặc định từ việc bỏ tên. |
| **Pseudonymization** | Thay định danh bằng mã vẫn có thể liên kết lại. | Thường vẫn là dữ liệu cá nhân, không đồng nghĩa xóa. |
| **Mask/redaction** | Che hoặc loại các trường khi hiển thị/xuất. | Có thể giảm tiếp cận; bản gốc vẫn có thể tồn tại. |
| **Cryptographic erasure** | Vô hiệu hoặc hủy khả năng giải mã bằng quản lý khóa trong điều kiện phù hợp. | Chỉ có thể coi đáp ứng khi kiến trúc, khóa, bản sao và tiêu chuẩn liên quan được đánh giá. |
| **Physical media sanitization** | Hủy/làm sạch thiết bị theo phương pháp phù hợp. | Liên quan khi thải bỏ thiết bị; không xử lý bản sao khác. |
| **Suppression** | Duy trì cờ/chỉ dấu để không tiếp tục liên hệ hoặc xử lý một mục đích. | Có thể cần giữ một dấu tối thiểu phù hợp; không đồng nghĩa xóa mọi dữ liệu. |
| **Access revocation** | Thu hồi token, quyền xem hoặc ngừng dịch vụ. | Dừng truy cập nhưng chưa xóa dữ liệu tồn. |
| **Retention expiry** | Tự động loại dữ liệu hết hạn theo chính sách. | Giúp quản trị vòng đời, nhưng phải bao phủ đúng dữ liệu/nguồn. |

### 6.1. Soft delete phải được gọi đúng tên

Một hồ sơ `status = deleted` nhưng còn đầy đủ thông tin trong DB, báo cáo BI và vendor **không nên được báo cáo là “đã xóa toàn bộ”**. Nếu soft delete là bước tạm để thu hồi truy cập, cần có **công việc tiếp theo, hạn, owner và kiểm chứng**.

### 6.2. Ẩn danh hóa không đơn giản là xóa tên/email

Nếu tổ chức còn mapping ID ↔ người, hoặc có thể nhận diện lại từ tổ hợp ngày học, lớp nhỏ và điểm hiếm, dữ liệu có thể vẫn là dữ liệu cá nhân. Cần **phân tích nguy cơ liên kết và môi trường sử dụng**, không chỉ sửa tên cột.

### 6.3. Cryptographic erasure cần điều kiện kỹ thuật rõ

Vô hiệu hóa khóa chỉ có tác dụng tương ứng khi **dữ liệu phụ thuộc khóa đó**, không còn khóa/bản giải mã/copy khác và cơ chế sao lưu/quản trị khóa được thiết kế phù hợp. Không khẳng định “đã xóa hoàn toàn” chỉ vì disable một key trong console.

### 6.4. Quyền được xóa không chỉ là phương pháp xóa

Quyết định pháp lý cho biết **phạm vi cần xử lý**; kỹ thuật chọn cách đáp ứng thực chất. Một phương pháp có thể phù hợp với loại dữ liệu này nhưng không đủ với loại khác.

## 7. Quy trình xử lý yêu cầu xóa từ đầu đến cuối

~~~mermaid
flowchart TD
    A["Tiếp nhận yêu cầu xóa"] --> B["Ghi ngày nhận, phạm vi, kênh và owner"]
    B --> C["Xác minh danh tính/đại diện tương xứng"]
    C --> D["Phân loại quyền, mục đích, dữ liệu và luật áp dụng"]
    D --> E["Data discovery và kiểm tra retention/hold/bên nhận"]
    E --> F{"Phạm vi xử lý nào được chấp thuận?"}
    F -- "Cần làm rõ" --> G["Làm rõ đúng phần còn thiếu; quản lý hạn"]
    G --> D
    F -- "Xóa/hạn chế một phần hoặc toàn bộ" --> H["Lập kế hoạch tác vụ theo nguồn"]
    F -- "Không có cơ sở chấp thuận trong phạm vi" --> I["Quyết định có lý do, quyền và kênh phản hồi"]
    H --> J["Dừng luồng bị ảnh hưởng, xóa/hạn chế đúng scope"]
    J --> K["Phối hợp downstream, vendor, queue, backup"]
    K --> L["Kiểm chứng kết quả và xử lý lỗi/tồn đọng"]
    L --> M{"Đủ chứng cứ đóng?"}
    M -- "Chưa" --> N["Khắc phục, retry, escalations"]
    N --> J
    M -- "Đủ" --> O["Phản hồi rõ phần xóa/giữ/hạn chế và điều kiện"]
    I --> O
    O --> P["Đóng hồ sơ có audit tối thiểu và mốc review khi cần"]
~~~

### 7.1. Tiếp nhận

Ghi **yêu cầu gốc, thời điểm, kênh, phạm vi được diễn đạt và cách liên hệ phản hồi**. Không cần chép vào nhiều ticket hoặc log không được phân quyền.

### 7.2. Xác minh

Chọn cách phù hợp, tránh xóa nhầm và tiết lộ thông tin cho người không có quyền. Không mặc định yêu cầu giấy tờ nhạy cảm cho mọi người đã đăng nhập và được xác thực đủ.

### 7.3. Đánh giá

Tách quyết định về **quyền pháp lý**, **phạm vi dữ liệu**, **căn cứ/ngoại lệ** và **khả năng thực thi**. Không dùng việc kỹ thuật khó xóa để tự kết luận yêu cầu không có hiệu lực.

### 7.4. Thực thi

Tạo tác vụ cho những hệ thống và bên nhận liên quan, có người chịu trách nhiệm và điều kiện hoàn tất. Một API trả `202 Accepted` chỉ báo **đã nhận tác vụ**, chưa chứng minh dữ liệu bị xóa.

### 7.5. Kiểm chứng và phản hồi

Đối chiếu kết quả với yêu cầu đã được chấp thuận; phản hồi **đúng những gì đã thực hiện** và phần còn giữ theo lý do phù hợp, thay vì thông điệp chung “đã xóa thành công”.

## 8. Xác minh danh tính và quyền đại diện

### 8.1. Hai rủi ro đối nghịch

- **Xác minh quá yếu:** kẻ xấu yêu cầu xóa tài khoản người khác, phá dữ liệu hoặc biết một tài khoản có tồn tại.
- **Xác minh quá mức:** tổ chức thu thêm giấy tờ, sinh trắc học hoặc tài liệu cá nhân không cần để xử lý quyền xóa.

Mức xác minh nên **tương xứng với khả năng bị lạm dụng, mức nhạy cảm và kênh đã có**, theo yêu cầu áp dụng.

### 8.2. Khi người dùng đang đăng nhập

Một phiên đã xác thực có thể giúp xác minh, nhưng cần xem rủi ro chiếm đoạt tài khoản và tác động của thao tác. Có thể yêu cầu **xác nhận bổ sung phù hợp** cho xóa không thể đảo ngược, không nhất thiết thu giấy tờ mới.

### 8.3. Khi yêu cầu đến qua email

Email hiển thị trong thư không đủ cho mọi thao tác có tác động lớn. Có thể cần kênh xác nhận phù hợp và bảo vệ chống account enumeration. Không trả nội dung dữ liệu của tài khoản trước khi kiểm tra quyền.

### 8.4. Người đại diện, phụ huynh, người giám hộ

Cần xác định ai có thẩm quyền đại diện, phạm vi và bằng chứng tương xứng theo luật áp dụng. Đặc biệt với trẻ em, quyền của trẻ và điều kiện theo tuổi/ngữ cảnh có thể khác. Không tự giả định người tạo tài khoản hoặc người trả phí có toàn quyền xóa mọi dữ liệu của người học.

### 8.5. Tài khoản liên quan doanh nghiệp

Người quản trị tenant có thể yêu cầu xóa người học sau khi họ rời công ty. Cần phân biệt **quyền của doanh nghiệp theo hợp đồng/vai trò** và **quyền của cá nhân**; không để một quản trị viên xóa dữ liệu vượt phạm vi hoặc sử dụng yêu cầu xóa như biện pháp gây bất lợi trái quyền.

### 8.6. Dữ liệu xác minh cũng phải có vòng đời

Giấy tờ hoặc token xác minh có thể là dữ liệu cá nhân nhạy cảm. Chỉ giữ bằng chứng tối thiểu cần thiết, giới hạn người xem và thời hạn phù hợp; không chép ảnh giấy tờ vào log hoặc kênh chat nhóm.

## 9. Tiếp nhận, làm rõ và chuẩn hóa phạm vi

### 9.1. Nhiều kênh, một luồng quản lý

Yêu cầu có thể đến từ:

- Cổng tự phục vụ.
- Email hỗ trợ.
- Nhân viên chăm sóc khách hàng.
- Đại diện có thẩm quyền.
- Kênh chính thức hoặc cơ chế khác theo luật.

Nên gom về **một hệ thống theo dõi có mã yêu cầu** nhưng **không biến việc dùng mẫu nội bộ** thành điều kiện tùy tiện ngăn cá nhân thực hiện quyền khi pháp luật không cho phép.

### 9.2. Chuẩn hóa không được làm sai ý người yêu cầu

Ví dụ “xóa dữ liệu để AI không dùng nữa” không chỉ là `close_account`. Ghi cả lời yêu cầu gốc và cách nhóm hiểu, rồi **làm rõ đúng điểm mơ hồ**. Nếu có thể thực hiện ngay phần không tranh cãi, không cần dừng mọi việc vô thời hạn.

### 9.3. Một yêu cầu có thể gồm nhiều quyền

Người dùng có thể vừa muốn **được cung cấp bản sao**, **sửa dữ liệu không đúng**, **dừng marketing** và **xóa tài khoản**. Cần điều phối thứ tự phù hợp; ví dụ nếu có quyền lấy bản sao được chấp thuận, không vô ý xóa trước khi đáp ứng phần quyền đó khi luật/quy trình yêu cầu.

### 9.4. Tìm đúng các định danh liên quan

Một cá nhân có thể có email cũ, nhiều tài khoản, ID trong hệ thống học, ID của tenant khách hàng và ID vendor. Việc tìm phải theo **định danh được xác minh trong phạm vi được phép**, không tùy tiện nối hai người khác nhau vì trùng tên.

### 9.5. Duplicate requests

Hai ticket cùng người và cùng yêu cầu không nên tạo hai quy trình xóa mâu thuẫn. Dùng cơ chế nhận diện trùng, nhưng không tự bỏ qua **mục đích hoặc dữ liệu bổ sung** nếu yêu cầu mới mở rộng phạm vi.

## 10. Thời hạn, đồng hồ pháp lý và SLA vận hành

### 10.1. Không có một hạn phổ quát

Thời hạn phản hồi, cách tính từ ngày nhận, quyền gia hạn, yêu cầu thông báo và khả năng dừng/điều chỉnh đồng hồ **phụ thuộc pháp luật và bối cảnh**. Không lấy một con số trong tài liệu nước khác làm hạn mặc định cho toàn nền tảng.

### 10.2. Mốc cần quản lý riêng

| Mốc | Ý nghĩa |
| --- | --- |
| `received_at` | Thời điểm tổ chức nhận yêu cầu qua kênh hợp lệ. |
| `verification_started_at` | Bắt đầu bước kiểm tra danh tính/đại diện nếu cần. |
| `verification_completed_at` | Đủ mức xác minh cho phạm vi xử lý. |
| `scope_confirmed_at` | Kết luận dữ liệu/quyền liên quan, hoặc đang cần làm rõ. |
| `legal_due_at` | Hạn pháp lý được tính theo quy tắc áp dụng, nếu có. |
| `internal_target_at` | Mốc nội bộ để đủ thời gian xử lý và kiểm chứng. |
| `execution_started_at` | Bắt đầu tác vụ xóa/hạn chế. |
| `downstream_completed_at` | Tác vụ liên quan đã hoàn tất trong phạm vi. |
| `response_sent_at` | Thời điểm phản hồi cho người yêu cầu. |
| `closed_at` | Đóng hồ sơ sau xác minh và ghi phần còn tồn. |

### 10.3. Đừng mặc định xác minh hoặc yêu cầu làm rõ dừng đồng hồ

Việc cần xác minh hoặc hỏi thêm thông tin **không tự động** làm hết trách nhiệm về hạn. Chỉ áp dụng dừng/gia hạn khi có căn cứ theo luật và quy trình đúng. Ghi rõ lý do, mốc và thông báo cần thiết.

### 10.4. Ví dụ KPI nội bộ — không phải thời hạn luật

Một đội đặt **mục tiêu nội bộ giả định 10 ngày lịch** để hoàn tất các tác vụ thường gặp, còn hạn pháp lý thật được tính riêng từ hồ sơ theo luật áp dụng. KPI 10 ngày **không thể thay** hạn pháp lý và có thể phải điều chỉnh cho từng loại yêu cầu.

### 10.5. Thời hạn không kết thúc khi gửi job

Nếu nhóm gửi yêu cầu tới vendor nhưng chưa biết kết quả, cần xác định trách nhiệm và khả năng phản hồi theo pháp luật/hợp đồng. Không đóng tất cả trạng thái thành `completed` chỉ vì đã nhận ACK về việc tạo ticket.

## 11. Phân vai và quyết định trong xử lý yêu cầu xóa

| Bên liên quan | Trách nhiệm điển hình | Bằng chứng có thể cần |
| --- | --- | --- |
| DSR/Privacy operations | Tiếp nhận, xác minh phù hợp, quản lý hạn, phối hợp phản hồi. | Request register, decision history, thông báo. |
| Privacy/Legal | Đánh giá quyền, phạm vi, ngoại lệ, nghĩa vụ của các bên và điều kiện phản hồi. | Quyết định có căn cứ và phạm vi. |
| Product/Data owner | Xác định dữ liệu, mục đích, nguồn và hệ quả đối với chức năng học. | Data map, retention schedule, data contract. |
| Backend engineering | Thực thi xóa/hạn chế ở nguồn và API. | Job result, DB verification, idempotency. |
| Data/Analytics/AI | Xử lý warehouse, index, embedding, output và các luồng suy luận. | Task logs tối thiểu, data lineage, validation. |
| Infrastructure/SRE | Xử lý cache, queue, backup, restore, log và quyền hệ thống. | Runbook và bằng chứng trạng thái. |
| Vendor/Procurement | Phối hợp bên xử lý hoặc bên nhận liên quan theo vai trò/hợp đồng. | Vendor task/confirmation với phạm vi. |
| Security | Phòng chống xóa nhầm, phân quyền, kiểm soát log và sự cố. | IAM/audit, approval for high-impact operations. |
| QA/Compliance | Test đường xóa và kiểm chứng đóng finding. | Test matrix, sample report, CAPA. |

### 11.1. Chủ dữ liệu và người thực thi là hai vai trò khác

Một kỹ sư có quyền chạy SQL không tự có thẩm quyền kết luận một loại chứng từ phải xóa hay được giữ. Ngược lại, người phê duyệt quyền xóa không tự biết mọi cache/warehouse đã sạch. Cần **phối hợp quyết định và thực thi**.

### 11.2. Trách nhiệm bên gửi và bên nhận

Tùy luật, hợp đồng và vai trò, các bên có nghĩa vụ khác nhau khi nhận yêu cầu. Một nhà cung cấp làm theo chỉ dẫn không nên tự quyết định xóa dữ liệu ngoài chỉ dẫn, nhưng bên điều phối cũng không nên giả định **chỉ cần xóa local là xong**.

### 11.3. Tránh duyệt một mình cho thao tác phá hủy diện rộng

Xóa dữ liệu một tenant hoặc hàng triệu bản ghi có thể tác động lớn. Có thể cần kiểm tra hai người, simulation/dry-run, scope lock và rollback an toàn khi phù hợp. **Thêm lớp phê duyệt nội bộ không được làm trễ nghĩa vụ quyền quá hạn**.

## 12. Data discovery: biết dữ liệu ở đâu trước khi xóa

### 12.1. Nguồn dữ liệu thường gặp

- Bảng người dùng, hồ sơ, enrollment, progress, quiz, chứng nhận.
- Object storage chứa bài tập, ảnh, video, file đính kèm.
- Database replicas, archive, search và vector index.
- Cache, session, job queue, dead-letter.
- Event stream, analytics, data lake, warehouse, BI extract.
- Access/security logs, traces, error reporting, audit.
- Email/SMS/push provider và hệ thống CRM/marketing.
- Tài khoản hỗ trợ, ticket và công cụ helpdesk.
- Nhà cung cấp AI, embedding và dữ liệu suy luận.
- Backup/snapshot, restore environment, dev/test nếu có dữ liệu thật.
- Data export tải về bởi người dùng hoặc đối tác.
- Hệ thống khách hàng doanh nghiệp hoặc bên nhận độc lập.

### 12.2. Data map không chỉ là danh sách bảng

Với từng nguồn cần ghi:

1. Hệ thống, owner, loại dữ liệu và mục đích.
2. Định danh chủ thể và liên kết giữa các hệ thống.
3. Vai trò pháp lý và bên nhận.
4. API/hành động xóa, hạn chế, sửa và cách kiểm chứng.
5. Retention và ngoại lệ giữ theo từng hoạt động.
6. Backup/replication/restore và cách tránh tái tạo.
7. Job/pipeline có thể tạo lại dữ liệu sau xóa.
8. Trạng thái quyền và phiên bản quyết định.
9. Hạn/đầu mối tác vụ và khả năng không thực hiện.
10. Bằng chứng và rủi ro còn lại.

### 12.3. Một hệ thống có thể có nhiều data product

Một warehouse có thể chứa bảng cá nhân và số liệu tổng hợp. Cần xem **kết quả tổng hợp có còn liên kết cá nhân hay không**; không mặc định mọi phép tổng hợp đã ẩn danh, cũng không xóa bừa dữ liệu thống kê thật sự không còn nhận diện nếu không thuộc phạm vi xử lý cần xóa.

### 12.4. Dữ liệu phát sinh từ nội dung người dùng

File bài tập có thể chứa tên người thứ ba, thông tin lớp hoặc hội thoại. Một yêu cầu xóa của người nộp không nhất thiết đủ thẩm quyền đối với **mọi chủ thể trong tài liệu**. Cần đánh giá quyền khác, hợp đồng và nội dung thực tế.

## 13. Tìm dữ liệu đúng người trong hệ thống phân tán

### 13.1. Dùng khóa định danh theo phạm vi

Một account có thể có `user_id` của hệ thống học, `tenant_scoped_employee_id` của doanh nghiệp, `email_hash` trong marketing và vendor token. Dùng mapping **đã xác minh**, có hạn và quyền phù hợp, để xác định tập dữ liệu của đúng chủ thể.

### 13.2. Không tìm bằng tên tự do rồi xóa mọi kết quả

Hai người có thể trùng họ tên; email có thể được tái sử dụng; tài khoản có thể bị chuyển. Việc xóa sai người là **một sự cố dữ liệu**, không phải phương án chấp nhận được để “đảm bảo đã xóa hết”.

### 13.3. Liên kết giữa tenant

Một cá nhân có thể học ở nhiều tổ chức. Xóa dữ liệu ở tenant A theo yêu cầu cụ thể **không tự tạo thẩm quyền xóa dữ liệu khác** nếu phạm vi hoặc vai trò của các bên không cho phép. Cũng không nên bỏ qua tài khoản B khi yêu cầu có phạm vi hợp lệ và xác minh đủ.

### 13.4. Hệ thống không tìm bằng định danh trực tiếp

Một số log, analytics event hoặc embedding chỉ có ID giả danh. Cần đánh giá **khả năng lập chỉ mục hoặc cách giảm nhận diện ngay từ thiết kế**, không tạo pipeline tìm kiếm mới thu thập thêm quá nhiều dữ liệu cá nhân.

### 13.5. Xóa theo khóa liên kết, không theo heuristic nguy hiểm

Có thể dùng một `subject_ref` nội bộ đã xác minh và map các nguồn. Không chấp nhận quy tắc “cùng IP thì cùng người” hoặc “cùng tên file thì cùng chủ thể” để tự động hủy dữ liệu.

## 14. Yêu cầu xóa tự phục vụ và UX

### 14.1. Thiết kế trải nghiệm có thể hiểu

Giao diện nên giải thích **điều gì sẽ bị xóa, ảnh hưởng tới quyền truy cập và dịch vụ, điều gì có thể được giữ theo điều kiện, thời gian/xử lý tiếp theo**, trong mức thông tin phù hợp và không dùng dark pattern ngăn cản quyền.

### 14.2. Cảnh báo hậu quả thực

Nếu xóa làm mất chứng nhận hoặc tiến độ mà không thể phục hồi, cần mô tả rõ; nhưng không dùng cảnh báo phóng đại để gây áp lực cá nhân rút yêu cầu hợp lệ.

### 14.3. Quyền lấy bản sao hoặc sửa trước khi xóa

Nếu người dùng cũng đề nghị cung cấp dữ liệu, cần phối hợp trình tự theo quyền và điều kiện, không vội xóa rồi trả lời “không thể cấp vì đã mất” khi đáng ra có thể xử lý theo cách phù hợp.

### 14.4. Không hứa “xóa ngay lập tức” cho mọi hệ thống

Frontend có thể cập nhật trạng thái nhanh trong khi tác vụ downstream cần kiểm chứng. Thông báo tốt phân biệt:

- Tài khoản bị **ngừng truy cập**.
- Yêu cầu **đã được tiếp nhận**.
- Các bước xóa **đang thực hiện**.
- Phạm vi **đã được xác minh hoàn tất**.
- Dữ liệu nào còn giữ theo điều kiện hoặc đang cần xem xét.

### 14.5. Chống yêu cầu xóa giả mạo

Không cho một endpoint không xác thực xóa hồ sơ dựa trên email do người gọi nhập. Cần xác thực/ủy quyền tương xứng và bảo vệ khỏi abuse, đồng thời không đòi thu giấy tờ nhạy cảm không cần.

## 15. Database: từ quyết định đến thao tác xóa

### 15.1. Lập kế hoạch phụ thuộc

Dữ liệu người học có thể liên kết:

~~~text
learner_account
  -> enrollment
      -> course_progress
      -> quiz_attempt
      -> certificate
  -> uploaded_assignment
  -> activity_event
  -> support_case
~~~

Không nên chạy `DELETE FROM learner_account` rồi giả định mọi bảng, file và vendor sẽ tự sạch. Cần xác định **foreign key, cascade behavior, trigger, audit/replica, ngoại lệ dữ liệu được giữ và các job khác**.

### 15.2. Hard delete có thể cần chia theo purpose

Nếu một hồ sơ thanh toán phải giữ phần nhất định theo luật, không được để `ON DELETE CASCADE` xóa dữ liệu đó trước khi thẩm định. Có thể tách những trường cần giữ trong kho hạn chế, xóa các trường và liên kết không cần, theo quyết định phù hợp.

### 15.3. SQL minh họa có giới hạn

~~~sql
-- MINH HỌA: không chạy trực tiếp trong production.
-- Đã xác minh yêu cầu, subject và phạm vi trước bước này.
BEGIN;

-- Khóa đối tượng để tránh thay đổi tranh chấp khi xử lý trong DB này.
SELECT id
FROM learner_accounts
WHERE id = :verified_subject_id
  AND tenant_id = :verified_tenant_id
FOR UPDATE;

-- Chỉ xử lý nhóm bản ghi đã được quyết định xóa.
DELETE FROM learning_activity
WHERE learner_id = :verified_subject_id
  AND tenant_id = :verified_tenant_id
  AND purpose_code = 'optional_recommendation';

-- Không tự xóa chứng từ/chứng nhận đang thuộc ngoại lệ hợp lệ.
-- Trạng thái downstream được điều phối ngoài transaction DB.
COMMIT;
~~~

Lưu ý:

- `:verified_subject_id` và `:verified_tenant_id` phải đến từ nguồn đáng tin, không tin query string.
- SQL trên không mô tả đầy đủ cách xác định dữ liệu cần xóa, kiểm soát concurrency hoặc thực thi quyền.
- Transaction DB không bao gồm object storage, queue, vendor và backup.
- Cascade và trigger có thể ảnh hưởng dữ liệu khác; cần test và review schema thực.
- Nếu `SELECT ... FOR UPDATE` không tìm thấy dòng, ứng dụng phải xử lý phù hợp; không tự kết luận mọi nơi đều sạch.
- Không hiển thị/ghi nguyên dữ liệu cá nhân trong log khi chạy lệnh.

### 15.4. Tránh xóa mọi dữ liệu bằng một quyền admin chung

Chạy batch với credential `db_superuser` có thể cần trong trường hợp đặc biệt, nhưng nên hạn chế quyền, gắn scope/approval/audit và chia tách môi trường. Tốt hơn là các service có thao tác xóa **được quản trị theo mục đích** và chỉ truy cập dữ liệu của mình.

### 15.5. Delete khi có đồng thời ghi mới

Giả sử user đóng tài khoản lúc 09:00, worker analytics đang ghi event lúc 09:01. Nếu chỉ xóa một lần, dữ liệu có thể bị **tái tạo sau xóa**. Cần phối hợp dừng luồng viết, trạng thái account, version, tombstone hoặc quyền xử lý hiện hành.

## 16. Kiến trúc xóa phân tán với job và xác nhận

### 16.1. Vì sao không thể có một transaction chung?

Database, object storage, email vendor, vector database và log thường không tham gia cùng một transaction ACID. Quy trình xóa cần một **orchestrator hoặc cơ chế phối hợp** với tác vụ độc lập, trạng thái và kiểm chứng.

~~~mermaid
flowchart TD
    A["Yêu cầu đã xác minh + quyết định theo scope"] --> B["Deletion orchestration"]
    B --> C["Chặn ghi mới/luồng mục đích bị ảnh hưởng"]
    C --> D["Account/profile service"]
    C --> E["Learning progress service"]
    C --> F["Object storage + files"]
    C --> G["Analytics/BI/search/vector"]
    C --> H["Vendor/processor coordination"]
    C --> I["Cache/session/queue cleanup"]
    D --> J["Task receipt + verification"]
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K{"Tất cả tác vụ theo scope đã có kết luận?"}
    K -- "Chưa" --> L["Retry / escalation / review ngoại lệ"]
    L --> J
    K -- "Đủ" --> M["Xử lý backup/restore và retention caveats"]
    M --> N["QA chứng cứ và phản hồi minh bạch"]
~~~

### 16.2. Task lifecycle

Một tác vụ nên có:

- `task_id`, `request_id`, hệ thống và mục đích.
- `subject_ref` theo phạm vi tối thiểu.
- Loại thao tác: `erase`, `restrict`, `unlink`, `delete_artifact`, `notify_vendor`.
- Trạng thái: `planned`, `queued`, `running`, `acknowledged`, `verified`, `failed`, `exception_review`.
- Chính sách, phiên bản quyết định và hạn liên quan.
- Số lần thử, mã lỗi không tiết lộ dữ liệu, người phụ trách.
- Bằng chứng xác minh và phạm vi còn tồn.

### 16.3. ACK khác verified

Một API trả `202 Accepted` hoặc `{"jobId":"..." }` chỉ chứng minh bên nhận **đã nhận công việc**. Xóa được xác nhận khi có **kết quả thực thi** và cơ chế kiểm tra phù hợp, theo trách nhiệm của từng bên.

### 16.4. Idempotency

Retry cùng `request_id + system + scope + operation_version` không nên xóa nhầm dữ liệu của người khác hoặc tạo sự kiện trái quyền. Handler xóa có thể được thiết kế **idempotent**: lặp cùng thao tác vẫn dẫn đến trạng thái đúng.

### 16.5. Không coi “không tìm thấy” là bằng chứng toàn cục

Một service trả 404 sau xóa chỉ phản ánh **đường truy vấn đó**. File, snapshot, warehouse và vendor có thể còn. Verify theo **data map và danh sách tác vụ**.

### 16.6. Khi một hệ thống tạm ngừng hoạt động

Nên có retry có giới hạn, theo dõi deadline, escalation và phương án quản lý rủi ro. Không lặng lẽ đóng yêu cầu khi vendor hoặc một data product không phản hồi.

## 17. Tombstone, CDC, sự kiện cũ và chống tái tạo dữ liệu

### 17.1. Cần ngăn “hồi sinh” dữ liệu

Xóa nguồn rồi replay event cũ có thể tạo lại profile hoặc progress. Một tombstone/marker tối thiểu hoặc versioned deletion record có thể giúp downstream **không tái nhập dữ liệu thuộc phạm vi đã xóa**.

### 17.2. Tombstone cũng có thể là dữ liệu cá nhân

Nếu marker gắn với định danh có thể nhận diện, nó cần **mục đích, quyền truy cập, retention và điều kiện giữ**. Không coi “metadata để xóa” mặc nhiên được giữ mãi.

### 17.3. Version và ordering

Một nguồn có events:

~~~text
v12: progress.updated
v13: learner.erasure_requested
v14: erasure_scope_applied
v10: progress.updated (late retry)
~~~

Nếu consumer xử lý event v10 sau v14 mà không kiểm tra version/tombstone, dữ liệu có thể xuất hiện lại. Cần **quy tắc version, thứ tự, deduplication và quyền hiện hành** cho các luồng.

### 17.4. Outbox/transactional event

Có thể dùng cơ chế outbox hoặc thiết kế tương tự để liên kết thay đổi trong DB với sự kiện xóa, giảm nguy cơ commit ở một nơi mà event không được phát. Đây là **lựa chọn kiến trúc**, phải kiểm thử với hệ thống thực và các lỗi retry.

### 17.5. Downstream phải biết phạm vi

Sự kiện `user_deleted` quá mơ hồ có thể khiến consumer xóa cả dữ liệu được giữ hợp lệ hoặc không xóa được tập dữ liệu liên quan. Nên truyền **scope, version, purpose và hành động** dưới dạng tối thiểu, theo vai trò và quyền của recipient.

## 18. Cache, search index, session và kho phân tích

### 18.1. Cache và CDN

Một record xóa ở DB nhưng còn trong cache có thể tiếp tục xuất hiện trên API. Cần kiểm tra:

- Cache key và TTL.
- Invalidation hoặc sự kiện xóa.
- Object cache/CDN cho file có dữ liệu cá nhân.
- Edge log, session snapshot và bản sao tạm.
- Khả năng tạo lại cache từ dữ liệu nguồn đã xóa.
- Bản đã tải về ngoài quyền kiểm soát của hệ thống.

Hết hạn link tải **không xóa được bản copy đã tải**.

### 18.2. Session và token

Đóng tài khoản cần xem token, refresh token, session và liên kết SSO. Nếu token cũ còn gọi API, dữ liệu có thể tiếp tục bị xử lý. **Thu hồi truy cập** và **xóa dữ liệu** là hai lớp khác nhau, thường phải phối hợp.

### 18.3. Search index

Một index có thể chứa email, tên, bài làm hoặc nội dung trích xuất. Cần xóa/không cho truy cập theo đúng bản ghi và kiểm tra **index refresh, snapshot và caching**.

### 18.4. Data warehouse và BI

Một bản export tháng trước có thể còn dữ liệu cá nhân ngay cả khi bảng nguồn không còn. Cần xác định **data product, bảng dữ liệu gốc, bản xuất, scheduled report và dashboard**; không tự nói “chúng tôi chỉ giữ thống kê” khi vẫn có ID cá nhân.

### 18.5. Dữ liệu tổng hợp và suy ra danh tính

Nếu bảng tổng hợp đã thực sự không còn là dữ liệu cá nhân theo tiêu chuẩn áp dụng, phạm vi quyền có thể khác. Nhưng nhóm hai người hoặc các số liệu hiếm có thể tái nhận diện. Cần đánh giá thực chất, không chỉ bỏ cột tên.

### 18.6. Trạng thái quyền trong pipeline

Các worker, CDC consumer và job analytics cần biết dữ liệu nào **không được đưa trở lại** sau khi yêu cầu đã có quyết định. Một hệ thống không thể quản lý quyền xóa chỉ bằng thao tác DELETE một lần rồi mặc định mọi pipeline sẽ tôn trọng.

## 19. Backup, snapshot, archive và khôi phục

### 19.1. Vì sao backup là điểm khó?

Backup có thể là snapshot bất biến hoặc bản lưu định kỳ không hỗ trợ xóa chọn lọc từng người. Mặt khác, backup giúp phục hồi dịch vụ và có vòng đời riêng.

Điều này **không tự cho phép giữ dữ liệu cá nhân vô thời hạn**, cũng không có nghĩa mọi yêu cầu buộc phải sửa ngay mọi bit trong mọi snapshot mà không xét điều kiện pháp lý/kỹ thuật. Cần thiết kế và kết luận theo **quy định áp dụng, khả năng, mức rủi ro, hạn lưu và cách ngăn sử dụng lại**.

### 19.2. Các biện pháp có thể xem

- Giới hạn số lượng, vùng và thời gian lưu backup theo mục đích/nhu cầu.
- Giới hạn quyền truy cập backup và restore.
- Không dùng bản backup cho analytics hoặc marketing ngoài mục đích.
- Có deletion ledger/marker an toàn được áp lại sau restore.
- Giữ bảng mapping để xử lý dữ liệu đã xóa theo điều kiện, nhưng **tối thiểu hóa chính ledger**.
- Thiết kế phân tách khóa hoặc cơ chế xóa khác nếu phù hợp.
- Xác minh snapshot hết hạn được dọn theo lịch.
- Kiểm thử restore bằng dữ liệu giả, xem việc tái áp quyết định xóa và quyền.
- Phối hợp cloud/vendor về hạn/khả năng xử lý bản sao.

### 19.3. Đừng hứa xóa vật lý toàn bộ ngay khi chưa đủ căn cứ

Thông báo “chúng tôi đã xóa dữ liệu khỏi mọi backup ngay lập tức” chỉ được dùng nếu có bằng chứng. Cần nói rõ **phạm vi đã xóa, bản sao còn được giữ theo điều kiện, quy tắc hạn lưu và hạn chế sử dụng**, theo yêu cầu minh bạch áp dụng.

### 19.4. Restore là một thời điểm phải kiểm tra quyền

Giả sử backup ngày 1 chứa hồ sơ A, ngày 10 đã xử lý yêu cầu xóa A, ngày 15 xảy ra sự cố và restore backup ngày 1. Nếu hệ thống bắt đầu phục vụ ngay mà không **tái áp quyết định xóa đã có hiệu lực**, A có thể xuất hiện trở lại.

### 19.5. Mẫu restore gate

~~~mermaid
flowchart TD
    A["Restore từ snapshot"] --> B["Giới hạn truy cập; không phục vụ dữ liệu ngay"]
    B --> C["Tải các quyết định xóa/hạn chế còn hiệu lực từ nguồn tin cậy"]
    C --> D["Reconcile hồ sơ, bản sao, event và quyền"]
    D --> E["Kiểm chứng dữ liệu không được phép đã được xử lý"]
    E --> F{"Đạt điều kiện vận hành?"}
    F -- "Chưa" --> G["Khắc phục và kiểm tra lại"]
    G --> D
    F -- "Đạt" --> H["Mở dịch vụ có kiểm soát, audit tối thiểu"]
~~~

### 19.6. Backup ngoài vùng

Nếu backup ở một vùng hoặc nhà cung cấp khác, còn phải đánh giá **địa điểm/bên nhận và điều kiện chuyển dữ liệu**, không chỉ thời hạn xóa.


## 20. Logs, audit, hỗ trợ và bằng chứng xử lý

### 20.1. Log là một kho dữ liệu riêng

Nhiều hệ thống ghi:

- Địa chỉ IP, user ID và email.
- URL có tham số nhận diện.
- Nội dung request/response khi có lỗi.
- Thời gian và sự kiện đăng nhập.
- Bản ghi audit quyền và thao tác người dùng.
- Error stack, trace, session replay.
- Kết quả xử lý yêu cầu quyền và tên nhân viên phụ trách.

Không tự khẳng định log “không phải dữ liệu cá nhân” vì chủ yếu phục vụ an ninh. Ngược lại, **không tự xóa mọi log ngay khi có yêu cầu** nếu một phần đang có căn cứ giữ hợp lệ theo luật/hoạt động. Phải đánh giá từng loại, giảm dữ liệu và hạn chế dùng tiếp.

### 20.2. Tránh ghi dữ liệu cần xóa vào nhật ký xử lý xóa

Một lỗi thường gặp là endpoint `DELETE /users/{id}` ghi nguyên hồ sơ của người dùng vào log debug “before deletion”. Kết quả: vừa xóa dữ liệu chính lại tạo thêm bản sao ở APM.

Nên:

1. Ghi request ID và pseudonymous subject reference khi cần.
2. Không log full body, ảnh giấy tờ hoặc nội dung bài làm.
3. Mask secret/token và các thuộc tính không cần.
4. Giới hạn ai xem audit, thời hạn và mục đích.
5. Kiểm tra log của worker, webhook và vendor integration.

### 20.3. Hồ sơ quyền phải đủ để giải trình nhưng không tái tạo dữ liệu bị xóa

Một hồ sơ có thể cần biết **đã nhận yêu cầu nào, đánh giá theo phạm vi nào, quyết định gì, hành động ở hệ thống nào và kết quả nào**, nhưng không cần giữ lại toàn bộ dữ liệu người yêu cầu muốn xóa.

### 20.4. Bằng chứng “không còn tìm thấy” có giới hạn

Một query trả 0 hàng giúp kiểm tra nguồn đó, nhưng không chứng minh dữ liệu bị xóa khỏi mọi backup, bản xuất, cache hoặc vendor. Bằng chứng phải **gắn với hệ thống, phiên bản, phạm vi, thời điểm và cách kiểm tra**.

### 20.5. Audit về yêu cầu xóa cũng là dữ liệu cá nhân

Một record ghi rằng cá nhân đã yêu cầu xóa có thể liên quan đến họ. Nếu cần giữ để xử lý nghĩa vụ hoặc ngăn phát lại, tổ chức phải đánh giá **mục đích, căn cứ, thời hạn, quyền và bảo mật** của hồ sơ này.

## 21. Bên xử lý, bên thứ ba và dữ liệu đã chia sẻ

### 21.1. Danh sách bên nhận là điều kiện để phối hợp

Dữ liệu đã chia sẻ có thể nằm ở:

- Nhà cung cấp email, SMS hoặc push.
- Dịch vụ phân tích và quảng cáo khi có.
- CRM/helpdesk hoặc hỗ trợ kỹ thuật.
- AI/LLM và xử lý tài liệu.
- Hệ thống LMS/HR của khách hàng doanh nghiệp.
- Nhà cung cấp cloud, backup, data warehouse.
- Đối tác báo cáo hoặc đơn vị nghiên cứu theo điều kiện.
- Subprocessor của vendor chính.

Phải xác định **bên nào thực sự nhận loại dữ liệu nào và vai trò của họ**. Không gửi một yêu cầu chung “xóa hết của user này” cho mọi bên nếu không biết phạm vi/thẩm quyền.

### 21.2. Bên xử lý theo chỉ dẫn

Trong một số hệ thống pháp luật, bên xử lý dữ liệu theo chỉ dẫn có nghĩa vụ hỗ trợ bên quyết định mục đích xử lý. Quy trình cần chỉ rõ **ai gửi chỉ dẫn, xác thực yêu cầu, phạm vi xóa, cách phản hồi, hạn xử lý, subprocessor và bằng chứng**.

Nhưng tên gọi processor hoặc một bản DPA **không tự chứng minh** mọi hoạt động vendor đều thuộc một vai trò; cần phân tích theo thực tế.

### 21.3. Bên nhận độc lập

Một bên nhận có thể có căn cứ và nghĩa vụ riêng đối với dữ liệu. Khi cá nhân yêu cầu xóa ở nền tảng, không tự khẳng định tổ chức có quyền ép mọi bên nhận độc lập xóa trong mọi trường hợp, hoặc tổ chức không còn trách nhiệm gì. Cần xác định **nghĩa vụ thông báo/phối hợp, phạm vi và điều kiện luật áp dụng**.

### 21.4. Onward sharing

Nếu vendor chính dùng subprocessor, phải biết **quy trình chuyển tiếp yêu cầu xóa** theo vai trò/thỏa thuận. Một ACK của vendor chính chưa chắc chứng minh subprocessor đã xóa dữ liệu; cần bằng chứng hoặc cơ chế bảo đảm phù hợp.

### 21.5. Xuất dữ liệu cho người dùng hoặc đối tác

Một tệp đã được tải về có thể nằm ngoài khả năng thu hồi kỹ thuật của bên gửi. Cần mô tả ranh giới và nghĩa vụ thực tế, tránh hứa chắc “có thể xóa mọi bản đã tải”.

### 21.6. Giao thức xác nhận

| Mốc | Bản chất | Không được suy ra |
| --- | --- | --- |
| `accepted` | Bên nhận đã nhận yêu cầu/ticket. | Đã xóa dữ liệu. |
| `scheduled` | Có lịch xử lý. | Chắc chắn hoàn thành đúng hạn. |
| `executed` | Bên nhận báo tác vụ đã chạy. | Mọi bản sao đều đã xử lý. |
| `verified` | Có bằng chứng trong phạm vi đã định. | Không còn bất kỳ bản sao nào ngoài hiểu biết/kiểm soát. |
| `exception_confirmed` | Có phần giữ theo điều kiện đã đánh giá. | Được sử dụng dữ liệu giữ đó cho mọi mục đích. |
| `unable_to_verify` | Chưa đủ bằng chứng. | Tự ghi thành công chỉ vì không có phản hồi. |

## 22. AI, embeddings, hồ sơ suy luận và “machine unlearning”

### 22.1. AI làm tăng số nơi cần xem

Một tính năng AI có thể tạo:

- Prompt và context chứa bài làm.
- Bản sao file đính kèm.
- Log chống lạm dụng và debug.
- Embedding/vector gắn với người học.
- Kết quả gợi ý hoặc nhãn suy luận.
- Cache của RAG/retrieval.
- Feedback/training dataset khi được phép.
- Bản model hoặc checkpoint trong một số kiến trúc.
- Dữ liệu ở vendor và subprocessor.

Nếu người học yêu cầu xóa phần dữ liệu thuộc phạm vi quyền của họ, **chỉ xóa tài khoản ứng dụng chưa đủ để kết luận đã giải quyết hoạt động AI**.

### 22.2. Embedding không mặc nhiên phi cá nhân

Một embedding gắn với user ID, tài liệu cá nhân hoặc khóa truy xuất có thể vẫn là dữ liệu cá nhân và hỗ trợ tái nhận diện hoặc suy luận. Cần xem **cách liên kết, tìm kiếm, lưu, xóa và sao chép**.

### 22.3. Xóa vector index

Một quy trình có thể cần:

1. Xác định document/vector ID liên quan đúng chủ thể và mục đích.
2. Dừng ingestion mới.
3. Xóa hoặc loại index entries theo khả năng dịch vụ.
4. Kiểm tra snapshot, cache và rebuild.
5. Không để reindex từ bản nguồn đã xóa.
6. Kiểm chứng retrieval không trả nội dung thuộc phạm vi.

### 22.4. Xóa prompt và logs vendor

Kiểm tra hợp đồng, API, mục đích lưu, hạn, ngoại lệ và bên nhận liên quan. Không khẳng định “không train” đồng nghĩa “không có prompt trong logs”. Phải phân biệt những loại dữ liệu và khả năng xử lý.

### 22.5. Model weights và giới hạn kỹ thuật

Nếu dữ liệu cá nhân đã được sử dụng để huấn luyện hoặc fine-tune mô hình, việc xóa một file input **không tự chứng minh** ảnh hưởng của dữ liệu đã bị loại khỏi weights. Các kỹ thuật *machine unlearning*, huấn luyện lại, loại bỏ dữ liệu dẫn xuất hoặc biện pháp khác có **giới hạn thực nghiệm và kiến trúc riêng**.

Không hứa rằng đã “xóa hoàn toàn khỏi trí nhớ AI” chỉ vì xóa document, embedding hoặc một record trong dashboard. Cần đánh giá:

- Dữ liệu có thực sự được dùng vào huấn luyện không?
- Model, phiên bản và bên nhận nào liên quan?
- Nghĩa vụ thực tế và điều kiện theo luật/hợp đồng là gì?
- Những biện pháp kỹ thuật nào khả thi và được xác minh?
- Phần nào chưa thể chứng minh và cần giải pháp quản trị/đánh giá khác?

### 22.6. Ngừng một mục đích AI có thể là hành động ưu tiên

Nếu người dùng rút lại sự đồng ý cho gợi ý tùy chọn khi luật yêu cầu, cần **chặn request mới, ingestion, queue và sử dụng dữ liệu đúng phạm vi**. Đừng đợi hoàn tất mọi tác vụ dọn dữ liệu dẫn xuất mới chặn luồng dùng tiếp khi việc chặn có thể thực hiện phù hợp.

## 23. Retention schedule và legal hold phải gắn với nguồn

### 23.1. Bảng thời hạn theo mục đích

Một retention register có thể gồm:

| Thành phần | Ý nghĩa |
| --- | --- |
| `record_type` | Loại dữ liệu: progress, audit, invoice, assignment. |
| `purpose_ref` | Mục đích hiện hành. |
| `lawful_condition_ref` | Đánh giá điều kiện xử lý/giữ theo luật. |
| `retention_trigger` | Mốc bắt đầu tính hạn: hoàn thành khóa, kết thúc hợp đồng, sự cố đóng... |
| `retention_rule` | Thời hạn hoặc tiêu chí cụ thể được duyệt. |
| `exception_ref` | Hold và trường hợp giữ hợp lệ nếu có. |
| `deletion_action` | Xóa, ẩn danh, hạn chế, chuyển kho hạn chế. |
| `data_locations` | Nguồn, bản sao, vendor và vùng. |
| `verification_method` | Cách kiểm tra hoàn tất. |
| `owner` | Người chịu trách nhiệm. |

### 23.2. Xóa theo yêu cầu có thể sớm hơn retention mặc định

Retention policy nói “giữ tối đa N tháng cho mục đích X” không tự có nghĩa mọi trường hợp được giữ đủ N tháng **bất kể yêu cầu hợp lệ và mục đích đã kết thúc**. Cần xác định điều kiện thực tế của hoạt động và quyền.

### 23.3. Retention chưa đến hạn cũng không tự từ chối quyền

Nếu bộ phận nói “hệ thống thiết kế xóa sau 12 tháng”, cần xem **yêu cầu xóa phát sinh và những lý do được giữ**. Lịch kỹ thuật không thay được đánh giá pháp lý.

### 23.4. Legal hold phải hết hiệu lực

Hold cần thời điểm rà soát và quy trình gỡ. Sau khi lý do giữ không còn, tổ chức phải xét dữ liệu thuộc phạm vi nào còn cần giữ và xử lý tiếp **không để nằm vĩnh viễn trong kho cách ly**.

### 23.5. Giữ hạn chế không phải giữ để tiếp tục quảng cáo

Nếu phần dữ liệu còn giữ cho chứng cứ, phải tách **quyền truy cập và mục đích**. Không cho pipeline marketing/AI dùng dữ liệu đó chỉ vì chưa xóa vật lý.

## 24. Quyết định pháp lý, thực thi kỹ thuật và kiểm chứng phải tách lớp

### 24.1. Ba kết quả khác nhau

1. **Rights decision:** Hoạt động/dữ liệu nào thuộc quyền xóa, phần nào có ngoại lệ?
2. **Execution decision:** Xóa, tách liên kết, hạn chế, cách ly, thông báo vendor hay hành động gì?
3. **Verification status:** Bằng chứng thực tế nào cho thấy từng tác vụ đúng phạm vi?

Không thay bước 1 bằng `DELETE 1 row` hoặc thay bước 3 bằng chữ ký duyệt của người quản lý.

### 24.2. Phần được giữ cần cấu trúc

Thay vì “keep user data”, ghi:

- Dữ liệu cụ thể và lý do được giữ.
- Mục đích giữ và giới hạn sử dụng.
- Nguồn và quyền truy cập.
- Thời hạn hoặc tiêu chí kết thúc.
- Chủ sở hữu và kỳ rà soát.
- Có cần tách khỏi hệ thống nghiệp vụ thông thường không.
- Cách giải thích kết quả cho người yêu cầu khi phù hợp.

### 24.3. Phản hồi một phần là kết quả có thể có

Một yêu cầu có thể dẫn đến **xóa dữ liệu marketing và AI tùy chọn, giữ một số chứng từ có căn cứ và áp dụng giới hạn truy cập cho log an ninh**. Điều đó không tự là vi phạm hoặc đạt quyền; tính phù hợp phụ thuộc đánh giá đúng theo luật/bối cảnh.

### 24.4. Nếu yêu cầu không được chấp thuận toàn bộ hoặc một phần

Phải có **lý do, phạm vi, người chịu trách nhiệm, các kênh/quyền khiếu nại hay xem xét lại theo pháp luật áp dụng**, và thông báo đúng nội dung/đúng hạn. Không gửi câu trả lời máy móc “chúng tôi không hỗ trợ xóa vì lý do kỹ thuật” khi chưa đánh giá quyền.

## 25. Mẫu YAML cho một yêu cầu xóa

Đây là mô hình dữ liệu **minh họa**, dùng ID giả, không phải hồ sơ hợp pháp hoàn chỉnh hoặc cấu hình production.

~~~yaml
erasure_case_id: ERASURE-DEMO-001
case_status: in_assessment
service: SECURITY_DATA_PROTECTION_PRIVACY
request:
  received_at: "2026-11-30T09:00:00+07:00"
  channel: self_service
  subject_ref: demo-learner-101
  requested_scope:
    - close_learning_account
    - erase_optional_recommendation_data
    - review_uploaded_assignments
  original_request_secure_ref: secure-demo-record
verification:
  status: verified_for_scope
  method_ref: authenticated_session_with_step_up
  representative_authority_ref: not_applicable_with_reason
legal_assessment:
  applicable_law_ref: pending_context_specific_review
  legal_deadline_ref: pending_context_specific_rule
  grounds_by_processing_activity_ref: pending
  exceptions_and_holds_ref: pending
  decision_status: pending
data_map:
  - system_ref: learning-profile
    data_categories:
      - account_profile
    task_ref: TASK-DEMO-PROFILE
  - system_ref: learning-analytics
    data_categories:
      - optional_recommendation_events
    task_ref: TASK-DEMO-ANALYTICS
  - system_ref: assignment-storage
    data_categories:
      - uploaded_assignments
    task_ref: TASK-DEMO-FILES
  - system_ref: ai-recommendation-vendor
    data_categories:
      - prompts_and_outputs_in_scope
    task_ref: TASK-DEMO-VENDOR
tasks:
  - task_id: TASK-DEMO-PROFILE
    action: assess_then_erase_or_restrict
    status: not_started
  - task_id: TASK-DEMO-ANALYTICS
    action: assess_then_erase
    status: not_started
  - task_id: TASK-DEMO-FILES
    action: assess_third_party_and_retention
    status: review_required
  - task_id: TASK-DEMO-VENDOR
    action: coordinate_according_to_roles
    status: pending_scope
response:
  approved_wording_ref: null
  sent_at: null
audit:
  minimal_metadata_only: true
  retention_rule_ref: pending
example_only: true
~~~

### 25.1. Không nhầm `pending` với một quyền được duyệt

Những trường `pending` có nghĩa **chưa đủ thông tin**, không phải tín hiệu để chạy xóa hàng loạt. Trước khi quyết định, cần hoàn tất phạm vi quyền, danh tính, ngoại lệ và hệ thống theo tình huống.

### 25.2. Case data nên hạn chế thông tin nhạy cảm

Không cần chép full bài làm hoặc ảnh giấy tờ vào mọi task. Dùng **tham chiếu đến nguồn được phân quyền**, mã tác vụ và kết quả tối thiểu.

### 25.3. Hệ thống nguồn không cần biết toàn bộ yêu cầu

Một worker cache có thể chỉ cần `subject_ref`, action và version cho đúng scope, không cần biết toàn bộ lịch sử pháp lý hoặc nội dung cá nhân người yêu cầu.

## 26. Mẫu JSON sự kiện điều phối xóa

~~~json
{
  "event_id": "EVENT-ERASURE-DEMO-001",
  "event_type": "privacy.erasure_task_authorized",
  "event_version": 1,
  "case_ref": "ERASURE-DEMO-001",
  "subject_ref": "demo-learner-101",
  "system_ref": "optional-learning-recommendations",
  "purpose_ref": "optional-learning-recommendations",
  "action": "erase_scoped_records",
  "scope_version": 3,
  "issued_at": "2026-11-30T10:00:00+07:00",
  "idempotency_key": "ERASURE-DEMO-001:OPTIONAL-RECS:v3",
  "legal_analysis_ref": "secure-decision-record",
  "personal_data_payload_logged": false,
  "example_only": true
}
~~~

### 26.1. Sự kiện cần được xác thực và ủy quyền

Không để một client ngoài hệ thống gửi event `privacy.erasure_task_authorized` rồi yêu cầu xóa bất kỳ ID nào. Phải kiểm tra **nguồn phát, quyền, chữ ký/token khi phù hợp, scope, version, recipient và trạng thái quyết định hiện hành**.

### 26.2. Không đưa lý do nhạy cảm vào broadcast event

Một công cụ cache không cần biết người dùng phản đối hoạt động gì chi tiết hoặc có hồ sơ pháp lý nào. Event chỉ nên mang **thông tin tối thiểu để thực thi**.

### 26.3. Event không thay cho trạng thái hoàn tất

Cần có task result với `executed`, `verified`, `failed` hoặc `exception_review` và bằng chứng phù hợp; không coi việc publish event là đã xử lý quyền.

## 27. TypeScript: kiểm tra trước khi thực thi tác vụ xóa

Ví dụ cho thấy cách chặn yêu cầu không đúng danh tính, scope hoặc trạng thái. **Các Boolean trong input là kết quả của các bộ phận/ngữ cảnh đã được xác minh**, không phải do client gửi để tự phê duyệt.

~~~typescript
type DeletionAction =
  | "erase"
  | "restrict"
  | "unlink"
  | "notify_recipient";

type DeletionDecision =
  | { effect: "deny"; reason: string }
  | { effect: "review"; reason: string }
  | {
      effect: "execute";
      subjectRef: string;
      tenantRef: string;
      purposeRef: string;
      action: DeletionAction;
      decisionVersion: number;
    };

type TrustedDeletionTask = {
  authorizedByRightsWorkflow: boolean;
  verifiedSubjectRef: string;
  targetSubjectRef: string;
  verifiedTenantRef: string;
  targetTenantRef: string;
  purposeRef: string;
  action: DeletionAction;
  decisionVersion: number;
  latestDecisionVersion: number;
  taskWithinAuthorizedScope: boolean;
  exceptionOrHoldResolvedForTask: boolean;
  recipientRoleAndScopeVerified: boolean;
};

function authorizeDeletion(
  task: TrustedDeletionTask
): DeletionDecision {
  if (!task.authorizedByRightsWorkflow) {
    return { effect: "deny", reason: "untrusted_workflow" };
  }
  if (task.verifiedSubjectRef !== task.targetSubjectRef ||
      task.verifiedTenantRef !== task.targetTenantRef) {
    return { effect: "deny", reason: "subject_or_tenant_mismatch" };
  }
  if (task.decisionVersion !== task.latestDecisionVersion) {
    return { effect: "review", reason: "decision_changed" };
  }
  if (!task.taskWithinAuthorizedScope) {
    return { effect: "deny", reason: "out_of_scope_action" };
  }
  if (!task.exceptionOrHoldResolvedForTask) {
    return { effect: "review", reason: "exception_requires_assessment" };
  }
  if (!task.recipientRoleAndScopeVerified) {
    return { effect: "review", reason: "recipient_scope_unverified" };
  }

  return {
    effect: "execute",
    subjectRef: task.targetSubjectRef,
    tenantRef: task.targetTenantRef,
    purposeRef: task.purposeRef,
    action: task.action,
    decisionVersion: task.decisionVersion
  };
}
~~~

### 27.1. Điểm còn thiếu ở production

Hệ thống thật còn cần:

- Xác thực workload/service identity, bảo vệ message queue.
- Đồng bộ quyền/xóa với business invariants và database constraints.
- Idempotency, concurrency lock, retry và phiên bản.
- Cách kiểm tra kết quả của từng storage/vendor.
- Runbook xóa hàng loạt và ngăn xóa nhầm.
- Cơ chế xác định ngoại lệ legal hold.
- Quản lý hạn phản hồi theo luật áp dụng.
- Bảo vệ log, audit và dữ liệu trong chính hồ sơ quyền.

### 27.2. Không tự kết luận căn cứ pháp lý trong code

`authorizedByRightsWorkflow=true` **không tự khẳng định hợp pháp** nếu người/nguồn đưa ra quyết định sai hoặc đánh giá thiếu dữ liệu. Đây chỉ là gate kỹ thuật, phải được kết nối với quy trình quyền riêng tư có thẩm quyền.

### 27.3. Tách hành động theo purpose

Một job `erase` cho marketing không nên dùng quyền đó để xóa chứng từ hoặc bài làm đang thuộc phạm vi chưa được duyệt. **Purpose, data class và tenant** cần là thuộc tính bắt buộc trong đường thực thi.

## 28. API, bulk deletion và giới hạn quyền đặc quyền

### 28.1. API tự phục vụ cần giới hạn đối tượng

Một endpoint như:

~~~text
POST /api/privacy/erasure-requests
~~~

chỉ nên nhận yêu cầu trong phạm vi người gọi có thể khởi tạo. Đừng để body `target_user_id` tùy ý chọn bất kỳ người dùng nào mà không kiểm tra quyền đại diện và danh tính.

### 28.2. Admin endpoint và service endpoint

Một service nội bộ có thể cần khởi tạo công việc theo quyết định đã được duyệt; phải xác minh **principal, action, resource, tenant, purpose, decision version**. Đừng coi token có role `admin` là giấy phép xóa mọi hệ thống.

### 28.3. Bulk deletion

Khi xóa toàn bộ dữ liệu một chương trình hoặc tenant, cần xem:

- Đây là **yêu cầu của cá nhân** hay **chấm dứt hợp đồng/retention**?
- Tập bản ghi nào thật sự thuộc scope?
- Có dữ liệu người khác hoặc nghĩa vụ giữ không?
- Có plan/dry-run và giới hạn số lượng phù hợp?
- Có cơ chế xác nhận và phê duyệt bổ sung với thao tác tác động lớn?
- Có thể kiểm chứng dataflow và bản sao sau khi xóa không?

### 28.4. Tính không thể đảo ngược

Không phải mọi thao tác có thể rollback. Vì vậy, **quyết định và scope phải đúng trước**, test ở môi trường phù hợp, còn khôi phục khi sai phải tránh tái tạo dữ liệu cá nhân đã được xóa hợp lệ.

### 28.5. Hạn chế khả năng lộ thông tin khi phản hồi

Response từ API không nên trả danh sách hồ sơ khác hoặc xác nhận sự tồn tại của account cho người chưa xác minh. Báo cáo xử lý dành cho nhân viên cần có phân quyền và tối thiểu hóa tương ứng.

## 29. Phản hồi cho người yêu cầu: rõ phạm vi và trung thực

### 29.1. Một phản hồi tốt trả lời gì?

- Đã tiếp nhận và đánh giá yêu cầu nào.
- Các nhóm dữ liệu/hoạt động xử lý **đã thực hiện xóa hoặc ngừng** trong phạm vi.
- Phần nào **không xóa**, lý do và điều kiện giữ khi phù hợp.
- Các bước phối hợp bên nhận và tình trạng cần trình bày theo luật.
- Khi nào bước xử lý khác sẽ diễn ra hoặc khi nào cần làm rõ.
- Cách hỏi thêm, yêu cầu xem xét lại hoặc sử dụng quyền/kênh khác theo luật áp dụng.

### 29.2. Ví dụ phản hồi đã xử lý một phần

> Chúng tôi đã hoàn tất việc ngừng sử dụng dữ liệu của bạn cho chức năng gợi ý khóa học tùy chọn và đã xử lý những bản ghi liên quan tại các hệ thống thuộc phạm vi được xác minh. Một số hồ sơ [loại hồ sơ cụ thể] được giữ có giới hạn theo [căn cứ/điều kiện đã được đánh giá], chỉ phục vụ [mục đích giữ] trong [thời hạn/tiêu chí phù hợp]. Các phần còn chờ [nếu có] và cách liên hệ sẽ được nêu rõ theo hồ sơ thực tế.

Đây là **mẫu diễn đạt có placeholder**, không dùng nguyên văn để khẳng định đã hoàn tất khi chưa có bằng chứng.

### 29.3. Nếu từ chối một phần hoặc toàn bộ

Không chỉ gửi “Không thể xóa”. Nên giải thích **phạm vi, lý do và các kênh/quyền khiếu nại hoặc xem xét lại khi được yêu cầu** theo pháp luật áp dụng, đồng thời bảo đảm không tiết lộ thông tin người khác.

### 29.4. Không tuyên bố thành công chỉ từ status nội bộ

`case.status=closed` không phải bằng chứng dữ liệu đã xóa. Đóng hồ sơ có thể bao gồm quyết định không chấp thuận theo căn cứ phù hợp, hoàn tất một phần, hoặc tình trạng được xử lý theo quy trình pháp lý riêng. **Nội dung phản hồi phải phản ánh kết quả thực tế**.

## 30. Tình huống xuyên suốt: người học yêu cầu xóa tất cả

### 30.1. Bối cảnh

Một nền tảng học tập phục vụ cả cá nhân và doanh nghiệp. Người học A có:

- Tài khoản và địa chỉ email.
- Tiến độ của ba khóa học.
- Một chứng nhận hoàn thành.
- Bài nộp chứa thông tin của bạn học B.
- Lịch sử truy cập và log hỗ trợ.
- Đăng ký bản tin tùy chọn.
- Dữ liệu gợi ý khóa học ở vendor AI.
- Dữ liệu xuất sang hệ thống quản trị đào tạo của doanh nghiệp.
- Bản sao ở search index, cache, backup và warehouse.

A gửi: **“Tôi muốn xóa hết thông tin liên quan đến tôi, kể cả trong AI và dữ liệu công ty đang giữ.”**

### 30.2. Đừng bắt đầu bằng xóa tất cả bản ghi

Nhóm tiếp nhận cần xác minh A và **làm rõ phạm vi theo kênh phù hợp**, không yêu cầu A tự tìm mọi bảng dữ liệu hay trích điều luật. Đồng thời ghi nhận mốc yêu cầu và kiểm tra deadline theo luật liên quan.

### 30.3. Đánh giá mục đích

| Dữ liệu hoặc luồng | Câu hỏi cần quyết định | Hướng xử lý minh họa |
| --- | --- | --- |
| Tài khoản học | A muốn đóng và không sử dụng nữa? Có nghĩa vụ khác? | Khóa truy cập phù hợp, đánh giá xóa hồ sơ. |
| Tiến độ học | Mục đích còn cần? Có nghĩa vụ theo khóa/doanh nghiệp? | Xóa/hạn chế/giữ một phần nếu đủ điều kiện. |
| Chứng nhận | Ai cấp, ai cần chứng nhận, căn cứ/retention? | Quyết định riêng, không xóa theo cascade mù quáng. |
| Bài nộp có B | Quyền của A và B, nội dung của bên thứ ba. | Đánh giá xóa/che/tách file, không suy người nộp sở hữu mọi dữ liệu. |
| Log an ninh | Có căn cứ/giới hạn lưu? | Giảm/hạn chế hoặc giữ đúng phạm vi đã đánh giá. |
| Marketing | A có ngừng đăng ký/đồng ý liên quan? | Chặn gửi và xử lý danh sách theo mục đích. |
| AI prompts/embeddings | Vendor nhận gì, vai trò, hạn và xóa ra sao? | Dừng nguồn, yêu cầu xử lý theo trách nhiệm, kiểm chứng. |
| Báo cáo doanh nghiệp | Bên nhận độc lập hay xử lý theo chỉ dẫn? | Xem vai trò/luật/hợp đồng và phối hợp đúng phạm vi. |
| Backup | Bản sao nào, hạn giữ, khả năng restore? | Giới hạn sử dụng, retention và reapply quyết định khi phục hồi. |

### 30.4. Bước 1 — Tìm các định danh

A có `learner_id`, email cũ và mã nhân viên trong tenant. Không dùng **tên hiển thị** để xóa các tài khoản của người khác. Mapping các ID phải có nguồn và scope đáng tin cậy.

### 30.5. Bước 2 — Chặn các luồng phù hợp

Nếu một mục đích tùy chọn phải dừng theo quyết định hợp lệ, hệ thống không nên tiếp tục gửi event của A cho marketing/AI trong khi worker xóa chạy. Cần ngăn **job đang chờ, retried event và sync** tạo dữ liệu mới.

### 30.6. Bước 3 — Thực thi ở dữ liệu nguồn

Tạo task riêng cho profile, progress, assignment, search, analytics. Mỗi task thực hiện đúng **loại dữ liệu và quyết định**; không xóa dữ liệu chứng nhận hoặc người B trước khi có căn cứ và phạm vi thích hợp.

### 30.7. Bước 4 — Phối hợp bên nhận

Xác định vendor AI và hệ thống doanh nghiệp đang giữ phần nào. Nếu vai trò khác nhau, nghĩa vụ cũng có thể khác. Không giả định có thể ép mọi bên xóa ngay bằng một API, nhưng cũng không bỏ qua trách nhiệm thông báo/hỗ trợ khi luật áp dụng yêu cầu.

### 30.8. Bước 5 — Kiểm tra backup, log và dữ liệu dẫn xuất

Backup còn snapshot cũ; vector index có embedding; log lưu một số event. Ghi **chính xác tình trạng, nghĩa vụ, hạn và cơ chế không tái tạo** thay vì nói “không còn ở bất cứ đâu”.

### 30.9. Bước 6 — Kiểm chứng

QA đối chiếu:

- Profile không còn xuất hiện qua API hợp lệ theo scope.
- Session và token liên quan đã được xử lý.
- Search/index/cache không trả dữ liệu đã xóa.
- Worker/event không tái nhập dữ liệu.
- Vendor task có kết luận trong phạm vi.
- Dữ liệu giữ theo ngoại lệ được hạn chế và có owner.
- Restore gate có cách tái áp trạng thái.
- Không có trường hợp xóa nhầm B hoặc tenant khác.

### 30.10. Kết luận giả định

Kết quả có thể là **xóa nhiều nguồn, ngừng các mục đích tùy chọn, giữ hạn chế một số chứng từ hợp lệ và ghi phần vendor/backup xử lý theo điều kiện**. Đó là **kết quả học tập minh họa**, không phải kết luận quyền thực tế của A hoặc nghĩa vụ cụ thể ở một quốc gia.

## 31. Kịch bản nâng cao: yêu cầu từ trẻ em, nhân viên và người thứ ba

### 31.1. Trẻ em và người đại diện

Tổ chức cần xác định **phạm vi đại diện, tuổi, điều kiện luật, lợi ích của trẻ và nguồn dữ liệu**. Một yêu cầu của phụ huynh không tự cho phép xóa nội dung hoặc quyền của những người khác có trong lớp.

### 31.2. Nhân viên rời doanh nghiệp

Khi nhân viên rời tổ chức, một phần dữ liệu có thể nằm ở hệ thống của doanh nghiệp và một phần do nhà cung cấp LMS xử lý. Cần phân định **ai quyết định mục đích, ai lưu, ai nhận yêu cầu, hợp đồng và nghĩa vụ từng bên**. Không chỉ để tài khoản `inactive` rồi mặc định đã xóa, hoặc cho HR xóa bất kỳ nội dung cá nhân nào ngoài thẩm quyền.

### 31.3. Nội dung cộng tác nhiều tác giả

Một bài nộp nhóm có thể chứa đóng góp của A và B. Yêu cầu của A có thể cần xem **xóa phần đóng góp, tách định danh, hạn chế quyền xem hoặc giải pháp khác** tùy căn cứ và quyền bên thứ ba. Xóa toàn bộ nội dung có thể ảnh hưởng B và tính toàn vẹn của hoạt động.

### 31.4. Bên thứ ba xuất hiện tình cờ

Ảnh chụp màn hình, bản ghi video hoặc tệp PDF có thể chứa dữ liệu người khác. Hệ thống cần quy trình giảm dữ liệu và cân nhắc nguồn gián tiếp; **người upload không tự có quyền đại diện cho mọi cá nhân trong tệp**.

### 31.5. Tài khoản bị chiếm đoạt

Nếu có dấu hiệu kẻ xấu yêu cầu xóa dữ liệu nạn nhân, cần tăng mức xác minh và bảo vệ dữ liệu khỏi hủy trái phép. Nhưng quy trình chống gian lận **không được dùng như hàng rào tùy tiện ngăn người dùng hợp lệ**.

### 31.6. Đã có tranh chấp hoặc legal hold

Cần phân tích phần dữ liệu phải giữ, điều kiện ngoại lệ và hạn; có thể tách khỏi hệ thống nghiệp vụ thay vì để toàn bộ quyền truy cập mở. Sau khi hold kết thúc, phải xem **xử lý tồn đọng**.

## 32. Kiểm thử end-to-end cho quyền xóa

| Test case | Kết quả mong đợi |
| --- | --- |
| Người học xác thực gửi yêu cầu cho chính mình. | Tiếp nhận và ghi mốc đúng, không tự kết luận đã xóa. |
| Người chưa xác minh muốn xóa người khác qua ID. | Không xóa, không tiết lộ tài khoản. |
| Đại diện thiếu bằng chứng cần thiết theo điều kiện áp dụng. | Xác minh phù hợp, không tự thực thi phá hủy. |
| Hai người trùng tên. | Không xóa nhầm theo name match. |
| Một người có hai account được xác minh. | Đánh giá đúng phạm vi yêu cầu và từng account. |
| Một account có hai purpose khác nhau. | Quyết định, thực thi và giữ được phân tách. |
| Rút đồng ý cho tính năng tùy chọn. | Luồng phù hợp được dừng theo điều kiện; không tự hủy dữ liệu mục đích khác. |
| Dữ liệu có legal hold được chứng minh. | Chỉ giữ phần hợp lệ và giới hạn truy cập. |
| Legal hold hết hiệu lực. | Re-evaluate xóa và hạn tiếp tục. |
| API đóng account nhưng refresh token còn sống. | Phát hiện, khắc phục và kiểm chứng revocation. |
| DB xóa nhưng search trả bản ghi. | Task không được xác minh hoàn tất. |
| Cache lưu snapshot cũ. | Invalidation/TTL xử lý; không trả dữ liệu vượt scope. |
| Object storage có version cũ. | Đánh giá/xử lý các version và retention theo điều kiện. |
| BI export chứa dữ liệu đã xóa. | Có task downstream và kết luận phù hợp. |
| Log có email và body bài làm. | Đánh giá purpose/hạn, giảm thông tin và không tạo bản sao mới. |
| Vendor chỉ trả HTTP 202. | Ghi acknowledged, không ghi verified. |
| Vendor báo xóa input nhưng còn embedding. | Điều tra output/dẫn xuất theo scope. |
| User bị xóa nhưng job cũ replay. | Tombstone/version chặn tái tạo. |
| Queue có event trước quyết định quyền mới. | Recheck current state khi thực thi liên quan. |
| Một task timeout và tự retry. | Idempotency và scope không thay đổi ngoài ý muốn. |
| Restore snapshot trước yêu cầu xóa. | Reapply quyết định trước phục vụ. |
| Backup không hỗ trợ xóa record tức thời. | Có đánh giá điều kiện, hạn giữ và giới hạn phục hồi; không hứa sai. |
| Có file chứa thông tin người B. | Không xóa bừa quyền của B; đánh giá phạm vi. |
| Người dùng muốn bản sao trước khi xóa. | Phối hợp quyền và trình tự theo điều kiện. |
| Tài khoản đã đóng nhưng vendor marketing vẫn gửi. | Phát hiện và xử lý luồng chưa dừng. |
| Thay policy nhưng worker dùng version cũ. | Chặn/đánh giá lại trước thao tác. |
| Audit ghi nguyên dữ liệu trước khi xóa. | Test phát hiện lỗi privacy ở log. |
| Case closed nhưng task chưa có bằng chứng. | Báo tồn đọng, không tuyên bố hoàn tất vượt bằng chứng. |
| Dữ liệu không còn ở API nhưng nằm trong backup cũ. | Báo đúng phạm vi, áp retention/restore control theo nghĩa vụ. |
| Tác vụ xóa của tenant A được gửi nhầm tenant B. | Chặn bởi quyền và scope, không phá hủy dữ liệu B. |

### 32.1. Kiểm thử không chỉ trả mã HTTP

Một response `200 OK` có thể chỉ nghĩa là API nhận yêu cầu. Test cần nhìn **DB, cache, index, object storage, queue, vendor, audit và khả năng tái tạo**.

### 32.2. Dùng dữ liệu giả, tránh tạo thêm dữ liệu cá nhân thật

Test với tài khoản và tệp synthetic đủ mô phỏng quan hệ giữa nhiều tenant, người đại diện, ngoại lệ và sự kiện cũ. Không sao chép hồ sơ thật vào môi trường dev chỉ để thử quy trình xóa.

### 32.3. Test tác động phụ

Ngoài việc dữ liệu mục tiêu biến mất, phải xác minh **không xóa nhầm dữ liệu khác, không làm hỏng chứng từ cần giữ, không gây truy cập chéo tenant và không để lại quyền truy cập trái phép**.

## 33. KPI/KRI và bảng điều khiển điều phối

| Chỉ số | Ý nghĩa | Không được suy ra |
| --- | --- | --- |
| Số yêu cầu mới theo loại và phạm vi | Khối lượng công việc, nhu cầu của người dùng. | Nhiều yêu cầu nghĩa là sản phẩm vi phạm. |
| Yêu cầu gần hạn/đã quá hạn theo luật áp dụng | Rủi ro không phản hồi đúng thời gian. | SLA nội bộ thay deadline pháp lý. |
| Tỷ lệ yêu cầu đã xác minh | Chất lượng khâu nhận diện. | Xác minh thành công tức yêu cầu được chấp thuận. |
| Tỷ lệ quyết định có căn cứ/phạm vi rõ | Khả năng giải trình. | Một chữ ký giải quyết mọi vấn đề kỹ thuật. |
| Task execution vs verified | Phát hiện khoảng trống thực thi. | Task đã chạy tức toàn bộ dữ liệu xóa. |
| Số nguồn dữ liệu không có deletion owner | Lỗ hổng data inventory. | Không có owner tức dữ liệu không tồn tại. |
| Số vendor task chưa phản hồi/không xác minh | Khả năng phối hợp downstream. | Vendor im lặng là đã xóa. |
| Số bản ghi bị “hồi sinh” sau restore/replay | Rủi ro tái tạo. | Chỉ cần xử lý primary DB là đủ. |
| Số legal hold quá kỳ rà soát | Nguy cơ giữ dữ liệu quá lâu. | Mọi hold đều không hợp pháp. |
| Số yêu cầu xóa nhầm/tác vụ ngoài scope | Rủi ro phá hủy dữ liệu. | Xóa càng nhiều càng tốt. |
| Tỷ lệ audit log không chứa payload nhạy cảm | Minimization trong chính workflow. | Không lưu payload tức không có chứng cứ. |
| Số incident gây data reappearance | Chất lượng chống hồi sinh. | Một lần test pass bảo đảm tương lai. |
| Số tài sản AI không có quyền/xóa data lineage | Khoảng trống AI privacy. | AI output luôn vô danh. |

### 33.1. Không tối ưu “thời gian xóa nhanh nhất” bằng cách bỏ qua xác minh

Một hệ thống xóa rất nhanh nhưng xóa nhầm tài khoản khác hoặc không kiểm tra vendor là thất bại. Đo cả **độ đúng phạm vi, quyền, an toàn và bằng chứng**.

### 33.2. Không dùng dashboard để phơi bày người yêu cầu

Một dashboard rộng không nên liệt kê tên/email và lý do nhạy cảm của mọi người gửi yêu cầu. Có thể dùng **chỉ số tổng hợp và tham chiếu**, phân quyền xem chi tiết theo nhiệm vụ.

## 34. Những ngộ nhận phổ biến

| Ngộ nhận | Vì sao sai hoặc thiếu? | Cách sửa |
| --- | --- | --- |
| “Có nút Delete account là đáp ứng quyền xóa.” | Nút thường chỉ xử lý tài khoản chính. | Đánh giá toàn dataflow và quyền theo luật. |
| “Ai yêu cầu xóa thì phải xóa mọi thứ ngay.” | Có thể tồn tại điều kiện/ngoại lệ và dữ liệu người khác. | Phân tích scope, mục đích và lý do giữ. |
| “Hệ thống khó xóa nên được từ chối.” | Hạn chế kỹ thuật không tự xác định quyền. | Đánh giá nghĩa vụ, thiết kế khắc phục và phản hồi đúng. |
| “Soft delete = dữ liệu đã bị xóa.” | Bản gốc thường còn và có thể truy cập. | Gọi đúng trạng thái, có tác vụ hoàn tất. |
| “Bỏ email là ẩn danh.” | ID/thuộc tính hiếm còn liên kết. | Kiểm tra nhận diện lại và nguồn mapping. |
| “Xóa DB chính là xong.” | Cache, index, vendor, log, backup còn. | Data map và tác vụ theo nguồn. |
| “HTTP 202 là xóa thành công.” | Chỉ nhận job. | Chờ execution/verification theo phạm vi. |
| “Có DPA là vendor đã tự xóa.” | Hợp đồng không chứng minh tác vụ. | Phối hợp và bằng chứng phù hợp. |
| “AI không train thì không giữ dữ liệu.” | Prompt, log, embedding, output có thể còn. | Phân tích vòng đời dữ liệu AI. |
| “Xóa vector là xóa mọi dấu trong model.” | Model weights và bản sao khác có giới hạn. | Đánh giá kỹ thuật và nghĩa vụ cụ thể. |
| “Backup không thể sửa nên giữ mãi.” | Vòng đời backup vẫn cần điều kiện và giới hạn. | Retention, restore gating và review. |
| “Restore chỉ cần database chạy lại.” | Có thể hồi sinh dữ liệu đã xóa. | Reconcile deletion state trước phục vụ. |
| “Không cần xác minh vì chỉ xóa chứ không đọc.” | Kẻ xấu có thể phá dữ liệu của người khác. | Xác minh tương xứng và phân quyền. |
| “Đòi giấy tờ mới là xác minh tốt.” | Thu thêm dữ liệu nhạy cảm không cần. | Dựa vào kênh có sẵn và mức rủi ro. |
| “Người upload file được xóa dữ liệu của mọi người.” | File có thể chứa quyền/dữ liệu người khác. | Đánh giá bên thứ ba và phạm vi. |
| “Log an ninh thì không phải dữ liệu cá nhân.” | IP/ID/nội dung có thể nhận diện. | Phân loại, giảm dữ liệu và retention. |
| “Giữ legal hold mãi để an toàn.” | Ngoại lệ phải đúng căn cứ, phạm vi và hạn. | Review hold và gỡ khi lý do chấm dứt. |
| “Thời hạn xử lý luôn là X ngày ở mọi nơi.” | Luật và đồng hồ khác nhau. | Cấu hình deadline theo bối cảnh được xác minh. |
| “Đã xử lý marketing nên xóa luôn mọi chứng từ.” | Mục đích và nghĩa vụ giữ khác nhau. | Phân tách quyết định theo purpose. |
| “Cứ giữ full request trong audit để chứng minh.” | Tạo thêm bản sao nhạy cảm. | Metadata tối thiểu và bằng chứng có kiểm soát. |
| “Chỉ cần phản hồi ‘đã hoàn tất’.” | Có thể có phần giữ, pending hoặc giới hạn. | Phản hồi trung thực theo phạm vi đã kiểm chứng. |
| “Đã phê duyệt thì không cần test.” | Quyết định không chứng minh thực thi. | Kiểm chứng API, DB, downstream và restore. |

## 35. Câu hỏi tự kiểm tra

**Câu 1.** Quyền yêu cầu xóa có đồng nghĩa quyền xóa mọi loại dữ liệu ở mọi nơi ngay tức khắc không?

**Gợi ý:** Không tự suy như vậy; điều kiện, phạm vi, ngoại lệ và thời hạn phải theo luật áp dụng.

**Câu 2.** Vì sao một yêu cầu “đừng dùng email để quảng cáo” cần phân biệt với xóa tài khoản?

**Gợi ý:** Mục đích marketing và vận hành tài khoản có thể khác căn cứ/điều kiện.

**Câu 3.** Đặt `deleted_at` có đủ làm bằng chứng mọi dữ liệu đã bị xóa không?

**Gợi ý:** Không. Đây thường là soft delete; bản gốc, bản sao và vendor có thể còn.

**Câu 4.** Vì sao phải xác minh người yêu cầu trước thao tác xóa?

**Gợi ý:** Tránh xóa nhầm, lạm dụng và tiết lộ; mức xác minh nên tương xứng, không thu thừa.

**Câu 5.** Người học A gửi file chứa thông tin của B. A có tự được quyết định xóa mọi dữ liệu của B không?

**Gợi ý:** Không. Cần phân tích quyền và phạm vi, nguồn dữ liệu và bên thứ ba.

**Câu 6.** Một bản ghi phục vụ ba mục đích, trong đó một mục đích kết thúc. Nên làm gì?

**Gợi ý:** Đánh giá mỗi mục đích và nguồn, không tự xóa hoặc giữ tất cả.

**Câu 7.** Một vendor trả HTTP 202 khi nhận yêu cầu xóa. Có thể báo đã hoàn tất không?

**Gợi ý:** Không. 202 thường chỉ báo accepted; cần execution/verification theo trách nhiệm.

**Câu 8.** Tại sao tombstone có thể hữu ích?

**Gợi ý:** Giúp ngăn event replay/reindex tạo lại dữ liệu đã xóa, nhưng bản thân marker cũng phải được quản trị.

**Câu 9.** Vì sao xóa DB không đảm bảo search và CDN sạch?

**Gợi ý:** Mỗi hệ thống có bản sao và vòng đời cache/index độc lập.

**Câu 10.** Một backup không hỗ trợ xóa từng record thì phải làm gì?

**Gợi ý:** Đánh giá luật/điều kiện, retention, hạn chế sử dụng và cơ chế reapply sau restore, không giữ mãi hay hứa xóa tức thì vô căn cứ.

**Câu 11.** Xóa embedding có đồng nghĩa model đã quên mọi ảnh hưởng của dữ liệu không?

**Gợi ý:** Không. Model weights và nguồn training có vấn đề kỹ thuật/nghĩa vụ riêng.

**Câu 12.** Khi người dùng vừa yêu cầu bản sao dữ liệu vừa yêu cầu xóa, cần chú ý gì?

**Gợi ý:** Phối hợp các quyền và trình tự theo điều kiện, tránh xóa trước làm mất khả năng đáp ứng quyền khác.

**Câu 13.** Có thể dùng một email cũ để xóa mọi người có cùng tên không?

**Gợi ý:** Không. Phải tìm đúng subject ID và quan hệ theo nguồn tin cậy.

**Câu 14.** Vì sao một legal hold phải có owner và điều kiện kết thúc?

**Gợi ý:** Tránh giữ quá rộng hoặc vô thời hạn, có thể kiểm tra phần được giữ hợp lệ.

**Câu 15.** Xóa tài khoản nhưng worker cũ tiếp tục gửi marketing. Vấn đề là gì?

**Gợi ý:** Không ngừng dataflow/queue, nên dữ liệu hoặc hoạt động bị tái tạo/tiếp tục.

**Câu 16.** Khi nào phản hồi “đã xóa tất cả” là không đúng?

**Gợi ý:** Khi còn dữ liệu được giữ theo ngoại lệ, tác vụ chưa xác minh, backup/vendor chưa xử lý trong phạm vi phải báo.

**Câu 17.** Vì sao audit không nên lưu toàn bộ bài làm để chứng minh đã xóa?

**Gợi ý:** Tạo bản sao mới trái minimization; metadata và tham chiếu được bảo vệ thường phù hợp hơn.

**Câu 18.** Dữ liệu suy luận của AI có phải lúc nào cũng vô danh vì không do người dùng nhập không?

**Gợi ý:** Không. Nhãn gắn cá nhân có thể là dữ liệu cá nhân.

**Câu 19.** Một request được gửi từ đại diện. Điều gì phải kiểm tra?

**Gợi ý:** Danh tính, thẩm quyền và phạm vi theo luật, giảm dữ liệu dùng xác minh.

**Câu 20.** Có thể dùng SLA nội bộ 10 ngày để tự tuyên bố đúng hạn pháp lý ở mọi nước không?

**Gợi ý:** Không. Deadline pháp lý và cách tính theo luật/bối cảnh cần riêng.

**Câu 21.** Một bản full backup cũ được restore sau khi A đã xóa. Điều gì cần xảy ra trước khi phục vụ người dùng?

**Gợi ý:** Reconcile các quyết định xóa/hạn chế hiệu lực và ngăn hồi sinh dữ liệu.

**Câu 22.** Vì sao cần kiểm chứng xóa nhầm người khác bên cạnh kiểm chứng đã xóa đúng người?

**Gợi ý:** Xóa là thao tác có tính phá hủy, phải bảo vệ dữ liệu và quyền của chủ thể khác.

**Câu 23.** Nếu vendor không có khả năng xác minh xóa một loại dữ liệu, kết luận gì phù hợp?

**Gợi ý:** Ghi khoảng trống và đánh giá nghĩa vụ/biện pháp, không tự chuyển thành verified.

**Câu 24.** Trong trường hợp xóa không được chấp thuận một phần, cần giải thích điều gì?

**Gợi ý:** Phạm vi, lý do, điều kiện giữ và kênh/quyền xem xét lại theo luật.

## 36. Checklist thực hành xử lý yêu cầu xóa

### A. Tiếp nhận và xác minh

- [ ] Đã ghi mốc nhận yêu cầu, kênh, nội dung gốc và mã hồ sơ.
- [ ] Có xác minh danh tính/đại diện tương xứng với rủi ro.
- [ ] Không thu giấy tờ hoặc dữ liệu nhạy cảm không cần cho xác minh.
- [ ] Đã tìm đúng ID và quan hệ tenant, không match mù theo tên.
- [ ] Có xử lý yêu cầu trùng nhưng không bỏ sót phạm vi mới.
- [ ] Đã nhận diện các quyền khác đi cùng yêu cầu xóa.
- [ ] Có tính deadline pháp lý và mốc nội bộ theo luật/bối cảnh.
- [ ] Không tự coi làm rõ/xác minh là dừng đồng hồ nếu chưa có căn cứ.

### B. Quyền, căn cứ và phạm vi

- [ ] Đã xác định quyền/điều kiện xóa theo luật áp dụng.
- [ ] Đã phân loại hoạt động, mục đích và dữ liệu ở từng hệ thống.
- [ ] Đã phân biệt consent, objection, retention expiry và đóng tài khoản.
- [ ] Đã đánh giá căn cứ và nghĩa vụ giữ dữ liệu riêng cho từng mục đích.
- [ ] Legal hold có scope, owner, lý do, kỳ review và điều kiện kết thúc.
- [ ] Có xem quyền/lợi ích dữ liệu người thứ ba trong file hoặc nội dung nhóm.
- [ ] Có đánh giá dữ liệu của trẻ em, nhân viên, đại diện khi liên quan.
- [ ] Không dùng khó khăn kỹ thuật làm lý do tự từ chối quyền.
- [ ] Đã phân biệt dữ liệu cần xóa, cần hạn chế và được giữ hợp lệ.
- [ ] Có quyết định đúng scope và người có thẩm quyền.

### C. Inventory và thực thi

- [ ] Có data map/lineage cho DB, API, file, index, cache, queue và warehouse.
- [ ] Đã tìm bản sao trong backup/snapshot, dev/test và export khi liên quan.
- [ ] Đã xác định vendor, subprocessor hoặc bên nhận độc lập có liên quan.
- [ ] Mỗi tác vụ có owner, scope, action, status và evidence.
- [ ] Có chặn ghi mới/luồng dùng tiếp khi quyết định yêu cầu.
- [ ] Không xóa nhầm chứng từ hoặc dữ liệu của người khác qua cascade.
- [ ] Có idempotency, retry, version và cơ chế chống replay.
- [ ] Có thể phân biệt `accepted`, `executed` và `verified`.
- [ ] Đã kiểm tra dữ liệu dẫn xuất, embedding, AI output, prompt và vendor log.
- [ ] Có xử lý token, session, CDN, object versioning và index.
- [ ] Có đánh giá backup retention, restore gate và vùng/bên nhận liên quan.
- [ ] Không coi HTTP 200/202 là chứng nhận mọi bản sao đã bị xóa.
- [ ] Có negative tests cho tenant khác, người khác và scope ngoài quyết định.

### D. Bằng chứng và phản hồi

- [ ] Audit tối thiểu, không lưu nguyên hồ sơ người muốn xóa.
- [ ] Có kết quả kiểm chứng theo nguồn và trạng thái tồn đọng trung thực.
- [ ] Đã phân biệt phần hoàn tất, phần giữ có căn cứ và phần cần tiếp tục.
- [ ] Thông báo phù hợp về kết quả, ngoại lệ, hạn và kênh khi cần.
- [ ] Không tuyên bố xóa mọi nơi nếu không có bằng chứng.
- [ ] Có khả năng giải trình khi bị khiếu nại hoặc kiểm toán phù hợp.
- [ ] Có bảo vệ hồ sơ quyền, giới hạn người xem và retention riêng.
- [ ] Case chỉ đóng theo điều kiện quản trị rõ, không để che tác vụ chưa xong.
- [ ] Có quy trình mở lại/escalation khi phát hiện dữ liệu xuất hiện lại.
- [ ] Rủi ro hoặc sự cố xóa nhầm được điều tra và khắc phục.

### E. Privacy by Design và cải tiến hệ thống

- [ ] Data product mới có nguồn và tác vụ xóa/retention được thiết kế từ đầu.
- [ ] Schema mới không tự làm mở rộng dữ liệu giữ không hạn.
- [ ] Chỉ thu dữ liệu cần thiết để giảm độ phức tạp xóa về sau.
- [ ] Có thử nghiệm xóa bằng dữ liệu giả trên toàn tuyến trước phát hành.
- [ ] Vendor mới phải có cơ chế phối hợp quyền và lưu/xóa được đánh giá.
- [ ] Có review định kỳ với log, cache, backup và AI pipeline.
- [ ] Restore/failover không làm sống lại quyết định quyền đã xử lý.
- [ ] Mọi mục đích lưu giữ có owner, retention/hold rule và điều kiện kết thúc.
- [ ] Phát hiện nguồn dữ liệu “không biết cách xóa” tạo finding trước mở rộng.
- [ ] Không dùng ẩn danh hóa hoặc cryptographic erasure như nhãn tiếp thị khi chưa chứng minh điều kiện.

**Checklist là công cụ học tập và vận hành**, không phải chứng nhận quyền xóa đã được xử lý hợp pháp trong mọi quốc gia hoặc mọi trường hợp. Điều kiện cụ thể và các ngoại lệ phải dựa trên đánh giá đúng pháp luật áp dụng.

## 37. Kết luận

**Right to erasure** không chỉ là nút bấm xóa tài khoản; đó là quá trình đánh giá **quyền, mục đích, căn cứ, ngoại lệ, dữ liệu của ai và bên nào đang xử lý**. Một yêu cầu xóa có thể được chấp thuận toàn bộ, một phần, kết hợp với hạn chế xử lý hoặc không được chấp thuận ở một phạm vi có lý do hợp lệ — nhưng mọi kết quả đều cần **quyết định rõ, thực thi đúng và phản hồi trung thực**.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, xử lý yêu cầu xóa phải gắn với **giới hạn mục đích, giảm thu thập, minh bạch và quyền chủ thể, Privacy by Design, chia sẻ dữ liệu, vendor, thời hạn lưu, backup/restore, quản trị sự cố và đánh giá tác động**. Một kiến trúc đáng tin cậy ngăn dữ liệu bị dùng tiếp khi không còn điều kiện, không xóa nhầm dữ liệu người khác, theo dõi mọi nguồn cần xử lý, kiểm chứng kết quả và không cho bản sao hoặc job cũ hồi sinh dữ liệu đã được xử lý xóa hợp lệ.

**Trước khi xác nhận một yêu cầu xóa đã hoàn tất, hãy hỏi: “Quyền xóa áp dụng cho dữ liệu và mục đích nào, phần nào được giữ có căn cứ, những hệ thống và bên nhận nào đã thực hiện đúng phạm vi, bằng chứng nào cho thấy dữ liệu không bị tái tạo, và chúng ta đã giải thích kết quả thực tế cho người yêu cầu chưa?”**

