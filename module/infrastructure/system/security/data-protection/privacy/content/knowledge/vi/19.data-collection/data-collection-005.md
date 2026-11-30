# Không ghi nhận dữ liệu nhạy cảm ngoài ý muốn

Trong chương **Thu thập dữ liệu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, một nguyên tắc quan trọng của **Privacy by Design** là: hệ thống phải xác định rõ **dữ liệu nào cần thu cho mục đích đã được đánh giá** và có cách ngăn dữ liệu không cần thiết, đặc biệt là dữ liệu nhạy cảm, đi vào các luồng xử lý ngoài dự kiến.

Nhiều tổ chức tập trung vào biểu mẫu đăng ký nhưng bỏ sót các đường thu thập khác. Một học viên nhập thông tin sức khỏe vào ô “Ghi chú”, đính kèm ảnh chứa thông tin riêng, nhấp liên kết mang mã định danh trong URL, hoặc gửi câu hỏi đến chatbot AI. Dù thiết kế ban đầu chỉ muốn thu “nội dung hỗ trợ”, dữ liệu có thể tự động bị sao chép vào **event analytics, session replay, log API, công cụ giám sát lỗi, kho tìm kiếm, hàng đợi, bản sao lưu hoặc hệ thống của nhà cung cấp**.

Vấn đề không chỉ là dữ liệu **được người dùng tự nguyện nhập**. Một hệ thống có thể thu thêm thông tin mà người dùng không chủ động chọn gửi: metadata của ảnh, trường tự điền từ thiết bị, thông số trình duyệt, payload lỗi, vị trí, dữ liệu suy diễn từ hành vi, thẻ theo dõi và bản ghi của người khác bị đính kèm. Việc “vô tình nhận được” không làm dữ liệu đó tự trở thành cần thiết, được phép giữ lâu hoặc được tự do sử dụng cho mục đích khác.

**Bài học hướng dẫn cách phòng ngừa tại nguồn, kiểm soát theo tầng, kiểm thử đường đi không mong muốn, phát hiện và xử lý dữ liệu đã lọt vào hệ thống**, liên kết với giới hạn mục đích, tối thiểu hóa, thông báo minh bạch, quyền của chủ thể dữ liệu, lưu giữ/xóa, quản lý chia sẻ và đánh giá tác động quyền riêng tư.

> **Nguyên tắc cốt lõi:** Không nên hỏi “Làm sao bảo vệ mọi dữ liệu vô tình thu được?” trước khi hỏi “Làm sao để dữ liệu ấy **không đi vào hệ thống ngay từ đầu**?”. Khi việc nhận dữ liệu không cần thiết đã xảy ra, cần xác định phạm vi thực tế, hạn chế xử lý và xử lý vòng đời theo chính sách/pháp luật áp dụng, thay vì âm thầm giữ để “có thể dùng về sau”.

**Lưu ý về pháp lý:** Khái niệm và danh mục “dữ liệu nhạy cảm”, điều kiện xử lý, nghĩa vụ thông báo, thời hạn, quyền và PIA/DPIA có thể khác nhau theo luật áp dụng. Bài này không đưa ra một danh sách pháp lý thống nhất cho mọi quốc gia. Những ví dụ về trường dữ liệu là **đầu vào để đánh giá**, không tự xác định mọi trường luôn thuộc cùng loại dữ liệu trong mọi bối cảnh.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích “**ghi nhận dữ liệu nhạy cảm ngoài ý muốn**” và phân biệt với thu thập được thiết kế, có mục đích và được đánh giá.
2. Nhận diện dữ liệu nhạy cảm hoặc có nguy cơ cao trong **biểu mẫu, văn bản tự do, tệp, ảnh, URL, event, SDK, log, telemetry, AI và dữ liệu suy diễn**.
3. Mô tả vì sao thông tin người dùng tự nhập hoặc gửi đến endpoint **không tự cho phép tổ chức dùng lại cho mọi mục đích**.
4. Áp dụng **data minimization, purpose limitation, privacy by default** để hạn chế việc thu thập tại nguồn.
5. Thiết kế **schema allowlist, kiểm soát nội dung đầu vào, redaction, masking, phân quyền và data contract** theo mức bảo vệ phù hợp.
6. Phân biệt **lọc trước khi nhận**, **lọc trước khi lưu**, **lọc trước khi chuyển tiếp** và **xử lý dữ liệu đã lưu**, cùng giới hạn của từng lớp.
7. Xây dựng yêu cầu kỹ thuật cho log/tracing, analytics, session replay, upload, chatbot/AI và bên nhận dữ liệu.
8. Viết **acceptance criteria**, kiểm thử các trường hợp lỗi, retry, crash, dữ liệu giả lập và cấu hình nhà cung cấp.
9. Thiết kế quy trình **phát hiện, khoanh vùng, phân loại, xử lý xóa/hạn chế, đánh giá tác động và ngăn tái diễn** khi dữ liệu ngoài dự kiến đã được ghi.
10. Ghi nhận owner, decision record và bằng chứng đủ để đối chiếu hệ thống thực tế với thông báo quyền riêng tư và các nghĩa vụ áp dụng.

## 2. “Ngoài ý muốn” là gì?

Trong bối cảnh quản trị quyền riêng tư, có thể gọi là **dữ liệu được ghi nhận ngoài ý muốn** khi dữ liệu xuất hiện trong hoạt động xử lý mà tổ chức **không có nhu cầu được xác định hoặc không dự kiến, không chấp thuận hay không cấu hình để xử lý cho mục đích đang xét**.

Một số tình huống:

- Mẫu đăng ký chỉ cần email, nhưng công cụ phân tích ghi luôn **nội dung ô tìm kiếm** nơi người dùng gõ tình trạng sức khỏe.
- Ứng dụng hỗ trợ tải ảnh chứng chỉ, nhưng giữ nguyên **EXIF** gồm dữ liệu vị trí hoặc thời gian chụp khi những trường này không cần.
- Backend trả lỗi 400 và **log nguyên request body**, chứa câu trả lời tự do về đời sống cá nhân.
- Công cụ session replay ghi lại thao tác trong trang hỗ trợ, bao gồm **giá trị của trường nhạy cảm** chưa được che.
- Một bot nhận nội dung người dùng tự đưa vào, sau đó chuyển nguyên transcript đến nhiều hệ thống quan sát dù mục đích hỗ trợ không cần.
- Một báo cáo chỉ cần thống kê theo khóa, nhưng pipeline dùng **ID ổn định liên kết người học với nhiều dịch vụ**.
- Nhân viên thử lỗi với dữ liệu production và vô tình đưa **hồ sơ thật vào artifact CI**.

Một hoạt động có thể là **thu dữ liệu ngoài dự kiến dù không có yếu tố tấn công**. Lỗi cấu hình, đường đi phụ và chức năng tiện lợi là nguồn phổ biến của rủi ro.

### 2.1. Bốn tình huống dễ nhầm

| Trường hợp | Đặc điểm | Hướng xem xét |
| --- | --- | --- |
| **Thu có chủ đích, đúng mục đích** | Có nhu cầu, điều kiện, giới hạn và kiểm soát đã được đánh giá. | Thực thi đúng phạm vi và tiếp tục kiểm tra. |
| **Thu ngoài dự kiến do thiết kế/cấu hình** | Hệ thống tự thêm trường, SDK hoặc log. | Chặn tại nguồn, xử lý dữ liệu đã nhận và sửa pipeline. |
| **Người dùng tự cung cấp thông tin không được yêu cầu** | Nội dung tự do hoặc tệp chứa nhiều hơn mục đích. | Hạn chế mục đích sử dụng, giảm lưu/tiếp cận, cân nhắc triage an toàn. |
| **Thu thêm dữ liệu có chủ đích nhưng chưa được phê duyệt** | Nhóm đề xuất bật tracking mới để “nghiên cứu sau”. | Dừng xử lý mới, làm rõ mục đích và đánh giá điều kiện trước khi triển khai. |

**Không nên dùng nhãn “vô tình” để miễn trừ trách nhiệm**. Khi nhận ra luồng không phù hợp, phải xác minh dữ liệu, hệ thống và người nhận đã bị ảnh hưởng rồi xử lý theo chính sách và nghĩa vụ thực tế.

### 2.2. Phạm vi quan sát rộng hơn database chính

Trong bài này, “ghi nhận” bao gồm nhiều hành động: **thu, truyền, tiếp nhận, lưu, sao chép, lập chỉ mục, hiển thị, phân tích hoặc tạo dữ liệu suy diễn**. Không chỉ có câu lệnh INSERT vào bảng users mới là xử lý dữ liệu.

## 3. Thế nào là dữ liệu nhạy cảm?

Không có một danh sách dùng chung cho mọi khung pháp lý. Tùy luật áp dụng, những nhóm thông tin như **sức khỏe, sinh trắc, thông tin riêng tư sâu sắc, dữ liệu liên quan trẻ em, thông tin tài chính, quan điểm hay các nhóm dữ liệu được bảo vệ riêng** có thể phát sinh điều kiện xử lý đặc biệt. Cần xem định nghĩa cụ thể, mục đích, bối cảnh và chủ thể.

Trong đánh giá thiết kế, nên nhìn theo **cả tính chất pháp lý và nguy cơ tổn hại thực tế**.

### 3.1. Bảng nhóm dữ liệu để sàng lọc

| Dữ liệu hoặc dấu hiệu | Đường xuất hiện ngoài dự kiến | Câu hỏi cần xem |
| --- | --- | --- |
| Thông tin sức khỏe hoặc hỗ trợ đặc biệt | Ghi chú tư vấn, bài viết tự do, transcript hỗ trợ. | Có thật cần trong chức năng hiện tại? Ai được phép xem? |
| Thông tin trẻ em | Bài tập, ảnh lớp, email phụ huynh, danh sách trường. | Có điều kiện xử lý/đại diện riêng không? |
| Thông tin định danh chính thức | Ảnh giấy tờ, tệp PDF đính kèm, văn bản hỗ trợ. | Có thể xác minh bằng phương án ít dữ liệu hơn không? |
| Dữ liệu tài chính | Biểu mẫu hỏi phí học, hóa đơn, nội dung ticket. | Có cần lưu toàn thông tin thẻ hay chỉ kết quả thanh toán? |
| Vị trí chi tiết | EXIF ảnh, API thiết bị, log IP, SDK. | Có cần vị trí chính xác cho mục đích không? |
| Sinh trắc/đặc trưng nhận diện | Ảnh khuôn mặt, giọng nói, embedding. | Có tạo/xử lý dấu hiệu nhận diện và điều kiện bổ sung không? |
| Nội dung riêng tư trong văn bản tự do | Chat, tìm kiếm, câu trả lời bài tập. | Có thể giới hạn trường hoặc nội dung, cảnh báo trước không? |
| Bí mật xác thực | Mật khẩu, mã OTP, session token, khóa API. | Đây còn là vấn đề security nghiêm trọng; phải tránh lưu và phát tán. |
| Hồ sơ suy diễn nhạy cảm | Model dự đoán hoàn cảnh hoặc thuộc tính cá nhân. | Có cơ sở, mục đích và hạn chế sử dụng phù hợp không? |
| Dữ liệu về người thứ ba | Ảnh nhóm, tài liệu phụ huynh, danh sách lớp. | Người gửi có quyền cung cấp không? Có thể loại phần thừa không? |

**Không nên đánh đồng tất cả ví dụ trên thành một phân loại pháp lý duy nhất.** Có thông tin không thuộc danh mục nhạy cảm theo một quy định nhưng vẫn đáng bảo vệ nghiêm ngặt vì hậu quả khi lộ, liên kết hoặc sử dụng sai.

### 3.2. Độ nhạy cảm phụ thuộc bối cảnh

Một mã khóa học có thể chỉ là dữ liệu thông thường trong sản phẩm lớn, nhưng khi khóa có vài người và tên khóa tiết lộ một nhu cầu cá nhân đặc biệt, nó có thể tạo rủi ro suy luận. Một timestamp có thể kết hợp với lịch công khai để nhận diện. Một vector không có tên vẫn có thể cho phép liên kết đến người.

Vì vậy, chỉ dựa vào **tên cột** để gắn nhãn “không nhạy cảm” là thiếu.

## 4. Dữ liệu ngoài ý muốn thường đi vào đâu?

### 4.1. Phân loại theo điểm phát sinh

- **Thu trực tiếp:** biểu mẫu, ô tìm kiếm, trò chuyện, hỗ trợ, tải tệp.
- **Thu tự động:** trình duyệt, SDK, cookie, session replay, crash reporter, log mạng.
- **Thu gián tiếp:** đối tác, trường học, nhà cung cấp xác thực hoặc bản nhập CSV.
- **Dữ liệu tạo ra:** kết quả tính toán, phân nhóm hành vi, dự đoán AI hoặc embedding.
- **Dữ liệu vận hành:** log, trace, metric gắn định danh, hàng đợi lỗi, bản chụp debug.
- **Dữ liệu thứ cấp:** data mart, bản xuất, cache, staging, bản sao lưu và kết quả tìm kiếm.

### 4.2. Ma trận đường thu ngoài ý muốn

| Điểm | Dữ liệu dễ lọt | Tại sao nhóm thường bỏ qua? | Kiểm soát cần xem |
| --- | --- | --- | --- |
| Form có trường tự do | Thông tin sức khỏe, hoàn cảnh, người khác. | Chỉ schema cột form được review. | UX định hướng, giới hạn nội dung, kiểm soát lưu và quyền. |
| Upload | EXIF, tác giả file, hidden text, tài liệu phụ. | Nhóm chỉ xem tên file và định dạng. | Xử lý metadata, loại phần không cần, quyền và lifecycle. |
| URL/query string | Email, mã truy cập, từ khóa riêng tư. | URL mặc định bị log hoặc gửi qua công cụ bên ngoài. | Không đặt bí mật trong URL; giảm URL telemetry. |
| Analytics SDK | Text field, device ID, sự kiện tự thu. | SDK auto-track và default config. | Tắt auto-capture không cần; allowlist event. |
| Session replay | Nội dung form/chat, ảnh, thông tin trên DOM. | Replay trông như video UI. | Không bật cho trang nhạy cảm; mask và test thực tế. |
| Crash reporting | Stack context, request, local state. | Chỉ xem như phục vụ sửa lỗi. | Scrubbing trước gửi, field-level policy, sampling phù hợp. |
| Backend logging | Body, headers, session, token. | Logger dùng object toàn phần. | Structured allowlist, redaction và access control. |
| Queue/dead-letter | Payload lỗi đầy đủ. | Bị coi là kho kỹ thuật tạm thời. | Giới hạn payload, TTL, quyền và khắc phục. |
| AI/LLM | Prompt, transcript, kết quả suy diễn. | “Chỉ gửi để tạo câu trả lời”. | Giảm input, giới hạn output, kiểm soát vendor và retention. |
| BI/export | Các trường phụ, nhóm nhỏ. | Query SELECT * hoặc export mặc định. | View được duyệt, kiểm tra cột và người nhận. |
| CI/staging | Data production, ảnh màn hình, log. | Phục vụ test và debug. | Dữ liệu giả, permission, expiry và artifact hygiene. |

### 4.3. Đừng dừng tại điểm thu đầu tiên

Nếu ảnh không cần thiết đã được tải lên, câu hỏi không chỉ là “ảnh nằm trong bucket nào?”. Phải hỏi liệu ảnh, tên file, metadata và thumbnail có đi tới **antivirus scanner, object store, CDN, search index, vision API, log, bản sao lưu và công cụ hỗ trợ** hay không.

## 5. Xác định mục đích trước khi cho phép ghi nhận

Một trường dữ liệu hoặc một event nên tồn tại vì **mục đích cụ thể, đã được đánh giá**, không phải vì thư viện có khả năng thu.

Ví dụ, chức năng **xem tiến độ khóa học** có thể cần:

- Mã học viên nội bộ trong phạm vi phù hợp.
- Mã khóa, mã bài.
- Trạng thái hoàn thành.
- Mốc thời gian với độ chính xác cần thiết nếu phục vụ đối soát.

Chức năng này thường **không tự chứng minh cần** tọa độ GPS chính xác, nội dung mọi phím gõ, dữ liệu sức khỏe hoặc ảnh giấy tờ.

### 5.1. Bộ câu hỏi cho từng trường

1. Kết quả nghiệp vụ nào thực sự cần trường này?
2. Có phương án không dùng dữ liệu cá nhân không?
3. Có thể giảm độ chính xác, số lần ghi hoặc thời gian giữ không?
4. Nguồn nào đáng tin, có thể xuất hiện người thứ ba không?
5. Có dữ liệu nhạy cảm nằm trong giá trị, tên file hoặc metadata không?
6. Trường sẽ đi đến hệ thống/bên nhận nào?
7. Điều kiện/căn cứ xử lý và thông tin cho cá nhân đã được đánh giá chưa?
8. Khi người dùng yêu cầu sửa/xóa hoặc rút lựa chọn phù hợp, hệ thống có xử lý được không?
9. Nếu trường thay đổi hoặc SDK tự thu thêm, ai phát hiện?
10. Mã quyết định và bằng chứng thử nghiệm ở đâu?

### 5.2. Mục đích “debug” không có phạm vi vô hạn

Trong một số trường hợp, log kỹ thuật là cần thiết để vận hành hoặc bảo vệ hệ thống. Tuy nhiên, ghi nguyên request body vô thời hạn với lý do “sau này sẽ dễ sửa lỗi” là đề xuất cần đánh giá nghiêm túc. Có thể thay bằng **mã lỗi, correlation ID có phạm vi, thời điểm, tên endpoint và trạng thái đã rút gọn**, kèm cơ chế điều tra bổ sung được phê duyệt khi thật cần.

## 6. Tối thiểu hóa phải được thiết kế theo nhiều chiều

Một hệ thống có thể chỉ thu ít trường nhưng vẫn thu quá mức nếu ghi chúng **quá thường xuyên, quá chi tiết, cho quá nhiều người hoặc quá lâu**.

| Chiều | Câu hỏi | Ví dụ giảm |
| --- | --- | --- |
| **Loại dữ liệu** | Có cần trường này không? | Bỏ GPS khi chỉ cần hiển thị tiến độ. |
| **Độ chi tiết** | Cần chính xác đến mức nào? | Ngày hoàn thành thay vì từng mili giây. |
| **Tần suất** | Cần mỗi thao tác không? | Ghi event hoàn thành thay vì từng click. |
| **Số chủ thể** | Cần toàn bộ lớp hay chỉ người dùng tính năng? | Giới hạn theo người/khóa trong phạm vi. |
| **Người nhận** | Dịch vụ nào cần nhìn giá trị? | Chỉ truyền ID theo phạm vi thay vì email gốc. |
| **Số bản sao** | Có thể xử lý tại nguồn không? | Không nhân bản payload sang nhiều kho debug. |
| **Thời hạn** | Cần giữ thô tới khi nào? | Tổng hợp sớm, xử lý xóa theo lịch được duyệt. |
| **Dữ liệu suy diễn** | Có cần tạo và lưu nhãn mới không? | Tính gợi ý khi người dùng mở tính năng. |

**Privacy by default** phải xuất hiện cả trong **schema, cấu hình SDK, phân quyền và vòng đời dữ liệu**, không chỉ ở cài đặt giao diện.

## 7. Biểu mẫu: đừng hỏi nhiều hơn cần thiết

### 7.1. Trường bắt buộc và tùy chọn

Trước khi thêm một trường, nhóm Product/Engineering/Privacy nên xác định:

- Mục đích cụ thể và lý do trường bắt buộc hay tùy chọn.
- Định dạng và độ chi tiết tối thiểu.
- Thông tin được trình bày ở điểm thu.
- Điều gì xảy ra nếu người dùng không cung cấp.
- Quyền truy cập, bên nhận, thời hạn và cách đính chính/xóa.
- Cách dữ liệu có thể tự động bị đưa vào analytics hoặc log.

Ví dụ **“Vui lòng điền mọi thông tin bạn nghĩ có ích để chúng tôi hỗ trợ”** dễ khuyến khích người dùng tiết lộ ngoài phạm vi. Có thể hỏi một vấn đề cụ thể với lựa chọn danh mục và giải thích **không cần nêu các thông tin nhạy cảm không liên quan**.

### 7.2. Tránh thu sinh trắc/giấy tờ bằng mặc định

Nếu mục đích chỉ là đặt câu hỏi về thời hạn lưu giữ, không nên yêu cầu người hỏi tải ảnh giấy tờ tùy thân. Nếu một yêu cầu quyền thực sự cần xác minh danh tính, chọn phương pháp **tương xứng với rủi ro của dữ liệu sẽ tiết lộ**, tận dụng phiên xác thực tin cậy khi phù hợp và cân nhắc phương án thay thế.

### 7.3. Đừng để UX tạo sai kỳ vọng

Một trường nhãn “Ghi chú” nhưng lại âm thầm dùng cho huấn luyện model hoặc marketing gây khác biệt giữa kỳ vọng người dùng và hoạt động thật. Cần mô tả đúng mục đích, người nhận và điều kiện áp dụng; **không tự coi văn bản tự do là sự cho phép dùng mọi nội dung**.

### 7.4. Ví dụ về lựa chọn có giới hạn

Thay vì hỏi:

> “Hãy mô tả đầy đủ tình trạng cá nhân, gia đình, sức khỏe và các lý do khiến bạn khó học.”

Nếu việc hỗ trợ chỉ cần biết **loại vấn đề kỹ thuật** thì nên đề xuất:

> “Bạn đang gặp vấn đề nào? [Không vào được khóa / Không ghi nhận hoàn thành / Không xem được tài liệu / Khác]. Vui lòng không gửi thông tin cá nhân nhạy cảm không liên quan đến yêu cầu.”

Một cảnh báo **không đủ một mình** nếu hệ thống vẫn cần trường tự do và còn các luồng tự thu khác. Cần đánh giá thiết kế và biện pháp kỹ thuật kèm theo.

## 8. Trường văn bản tự do: rủi ro có cấu trúc khó đoán

Ô chat, tìm kiếm, nội dung bài tập, bình luận và ticket là các trường **có giá trị khó dự đoán**. Người dùng có thể nhập:

- Nội dung đời sống riêng tư hoặc hoàn cảnh sức khỏe.
- Thông tin của bạn bè, đồng nghiệp, học viên khác.
- Mật khẩu, mã OTP hoặc thông tin thanh toán do nhầm.
- Câu trích dẫn từ tài liệu nội bộ có định danh.
- Đường dẫn chứa token hoặc tệp với dữ liệu không dự định.

### 8.1. Kiểm soát theo nhiều lớp

**Lớp UX:** hướng dẫn nội dung cần gửi, giới hạn loại dữ liệu và kênh riêng nếu thật sự cần thông tin nhạy cảm.

**Lớp schema:** phân biệt trường có cấu trúc với nội dung tự do; không đưa nội dung tự do vào analytics mặc định.

**Lớp truyền tải:** chỉ gửi đến dịch vụ xử lý hợp lệ; không tự chuyển cho mọi công cụ đo lường.

**Lớp xử lý:** có phân quyền, retention, giới hạn mục đích, quyền và kiểm soát người nhận.

**Lớp phát hiện:** nhận diện mẫu rủi ro ở mức có kiểm soát để hỗ trợ triage, tránh tự tạo thêm bản sao nhạy cảm.

### 8.2. Không thể chặn hoàn toàn bằng regex

Các mẫu kỹ thuật có thể phát hiện một số chuỗi định dạng rõ như token hoặc số tài khoản, nhưng **không thể đáng tin phát hiện mọi thông tin sức khỏe, quan điểm, danh tính người khác hoặc ngữ cảnh nhạy cảm**. Một regex quá rộng còn có thể chặn nhầm nội dung hợp lệ và tạo rào cản cho người dùng cần hỗ trợ.

Vì thế, ưu tiên **không thu nếu không cần**, dùng cấu trúc biểu mẫu khi phù hợp, kết hợp lọc có kiểm soát, quyền truy cập và quy trình xử lý trường hợp đã nhận.

### 8.3. Dữ liệu cần thiết trong một số yêu cầu đặc biệt

Không phải mọi thông tin nhạy cảm do người dùng gửi đều phải “xóa tức thì”. Một số chức năng hỗ trợ hợp lệ có thể cần dữ liệu nhất định và có nghĩa vụ giữ hoặc bảo vệ chứng cứ. Phải phân loại **theo mục đích và luật áp dụng**, giới hạn người xem, tránh nhân bản, và xử lý theo quyết định hợp lệ thay vì rule xóa mù quáng.

## 9. Tải tệp: nhìn sâu hơn tên và phần mở rộng

Một tài liệu hoặc ảnh có thể chứa nhiều lớp dữ liệu hơn nội dung người dùng nhìn thấy.

### 9.1. Những đường dữ liệu ẩn hoặc phụ

- **EXIF và metadata ảnh:** thiết bị, ngày chụp, đôi khi vị trí.
- **Metadata tài liệu:** tác giả, tổ chức, lịch sử chỉnh sửa, bình luận.
- **Hidden sheets/layers:** trang tính ẩn, slide notes, lớp đồ họa.
- **Nội dung nền:** những người khác trong ảnh, tên trên bảng, màn hình máy tính.
- **Tên file:** họ tên, mã số, kết quả hoặc thông tin cá nhân.
- **OCR/preview/index:** hệ thống tự trích văn bản và lập chỉ mục.
- **Thumbnail/derivative:** bản sao ảnh được tạo để hiển thị.
- **Antivirus/DLP processing:** tệp có thể được gửi qua dịch vụ kiểm tra hoặc quarantine.
- **Backup và CDN:** dữ liệu được sao chép sang nơi khác.

### 9.2. Thiết kế quy trình upload

1. Xác định mục đích và loại file thật sự cần.
2. Giới hạn định dạng, dung lượng, quyền và số tệp theo nhu cầu.
3. Kiểm tra an toàn tệp, tránh tin extension do client khai.
4. Xử lý/loại metadata **không cần cho mục đích** khi kỹ thuật và quy định phù hợp; lưu ý chuyển đổi có thể không loại hết dấu vết.
5. Tạo preview/thumbnail chỉ nếu cần, xác định retention cho chúng.
6. Tránh đưa tên tệp hoặc nội dung vào log/URL/public index.
7. Giới hạn bên nhận và dịch vụ quét/AI theo mục đích đã được đánh giá.
8. Có quy trình xóa/hạn chế với file gốc và bản phái sinh.

### 9.3. Khi “strip metadata” không đủ

Loại EXIF không loại thông tin hiển thị trong ảnh, ví dụ biển số, giấy tờ trên bàn hoặc gương mặt người khác. Cần đánh giá liệu mục đích có thể thực hiện bằng **tài liệu rút gọn, ảnh đã cắt, xác minh thông tin tối thiểu hoặc một trạng thái xác nhận** thay vì giữ ảnh nguyên bản.

### 9.4. Không làm hỏng dữ liệu cần bảo toàn

Nếu metadata có ý nghĩa cần thiết cho một chức năng hoặc chứng cứ phải giữ hợp lệ, không xóa tự động thiếu đánh giá. Mục tiêu là **lựa chọn có căn cứ**, không áp dụng quy tắc kỹ thuật một cách mù quáng.

## 10. URL, query parameter và header: dữ liệu đi rất xa

URL có thể đi qua browser history, proxy, reverse proxy, analytics, CDN, APM, log lỗi, hệ thống giám sát và trong một số bối cảnh có thể xuất hiện ở **Referer** hoặc các nơi khác. Không nên đưa thông tin nhạy cảm, token phiên hoặc định danh không cần thiết vào URL chỉ vì dễ tạo link.

### 10.1. Ví dụ thiết kế không phù hợp

Một link minh họa có cấu trúc:

~~~text
GET /support?student_email=learner@example.test&note=medical_private_detail
~~~

Dù trang support có bảo mật, **query string** có thể bị ghi nhận tại nhiều lớp hạ tầng. Chỉ đổi sang phương thức POST cũng **không tự khắc phục** nếu hệ thống vẫn ghi nguyên body, trace hoặc crash.

### 10.2. Phương án thiết kế tốt hơn

- Dùng **mã tham chiếu có phạm vi** và kiểm tra quyền server-side thay vì dữ liệu riêng tư trong URL.
- Không đưa mật khẩu, OTP, token lâu dài hoặc thông tin nhạy cảm vào query.
- Giảm thông tin trong URL của công cụ đo lường/monitoring.
- Thiết lập chính sách referrer, caching và log phù hợp với rủi ro.
- Nếu cần liên kết tải dữ liệu, dùng cơ chế được đánh giá về **thời hạn, phạm vi và chống phát tán**; không coi token trong URL tự động an toàn.
- Kiểm thử URL trong lỗi 4xx/5xx, redirect, retry, mobile deep link và dịch vụ bên thứ ba.

### 10.3. Header và cookie cũng cần kiểm soát

Các giá trị Authorization, Cookie, Set-Cookie, tracing baggage hoặc metadata phiên có thể bị đưa vào log nếu code dump toàn bộ request. **Không ghi bí mật xác thực vào log**. Chỉ ghi các metadata tối thiểu phục vụ vận hành khi có mục đích và biện pháp phù hợp.

## 11. Web analytics, mobile analytics và auto-capture

SDK phân tích có thể thu dữ liệu ngay khi ứng dụng tải xong, kể cả trước khi người dùng thao tác rõ ràng với chức năng. Một số thư viện hỗ trợ **auto-capture** sự kiện click, màn hình, thuộc tính DOM hoặc metadata thiết bị.

### 11.1. Rủi ro phổ biến

- Event gắn nội dung nút, tiêu đề hoặc URL chứa thông tin riêng.
- Form tự thu giá trị đầu vào, trường ẩn hoặc dữ liệu đã render.
- Định danh quảng cáo/device ID được gửi dù mục đích không cần.
- SDK gửi sự kiện mặc định trước khi kiểm tra điều kiện xử lý.
- Bản cập nhật SDK thay đổi trường tự thu hoặc người nhận.
- Event debug chứa raw request bị chuyển ra hệ thống phân tích.
- Người dùng từ chối nhưng job/server-side tracking vẫn tiếp tục.

### 11.2. Yêu cầu nên đưa vào backlog

- Tắt hoặc giới hạn **auto-capture** khi không cần; không coi default của vendor là chính sách của tổ chức.
- Mỗi event có **purpose_id, owner, field allowlist và danh sách consumer được duyệt**.
- Không truyền text input, payload support hoặc dữ liệu cá nhân thừa.
- Phân biệt xử lý cốt lõi với mục đích tùy chọn và thực thi điều kiện theo luật áp dụng.
- Kiểm tra trên web, Android, iOS và các phiên bản ứng dụng đang hoạt động.
- Có quy trình rà soát bản cập nhật SDK hoặc tính năng auto-track mới.
- Kiểm tra packet/network thực tế thay vì chỉ đọc tài liệu nhà cung cấp.

### 11.3. Không đồng nhất “ẩn danh người dùng” với không nhận diện

Một sự kiện được thay email bằng ID ổn định vẫn có thể được liên kết với người qua bảng ánh xạ hoặc nguồn khác. Không dùng cờ **anonymous = true** như bằng chứng rằng không có dữ liệu cá nhân.

## 12. Session replay, heatmap và screen recording

Công cụ ghi lại phiên có thể tái dựng **nội dung mà người dùng thấy hoặc nhập**, gồm những phần không nằm trong schema phân tích có cấu trúc.

### 12.1. Ví dụ rủi ro

Trong trang trợ giúp khóa học, học viên nhập “Tôi cần hỗ trợ vì tình trạng sức khỏe…” vào textarea. Session replay có thể ghi giá trị trước khi học viên gửi; thậm chí dữ liệu bị người dùng xóa khỏi trường vẫn có thể được ghi trong phiên, tùy cơ chế công cụ.

### 12.2. Kiểm soát cần xem xét

- **Không bật replay trên các luồng nhạy cảm** nếu không có nhu cầu và điều kiện được đánh giá.
- Thiết kế **mask/block mặc định** ở những vùng dữ liệu tự do, thanh toán, tài khoản, hỗ trợ và DSAR.
- Không chỉ mask bằng tên class CSS nếu component đổi khiến cấu hình mất hiệu lực.
- Kiểm tra DOM thay đổi động, shadow DOM, iframe, mobile và nội dung tải muộn.
- Kiểm tra snapshot, screenshot, video, network capture và log của chính replay SDK.
- Giảm số người xem và thời hạn giữ replay; kiểm soát vendor và bản xuất.
- Kiểm thử xem có ghi dữ liệu **trước khi người dùng nhấn gửi** hay không.

### 12.3. Không dùng replay để né đánh giá data minimization

Nếu nhóm cần xác định nút nào lỗi, có thể dùng **mã thao tác, trạng thái UI và event đã lọc** thay vì quay mọi thao tác và văn bản của cá nhân. Hãy so sánh hiệu quả phương án ít dữ liệu.

## 13. Crash reporting, APM và tracing

Hệ thống observability cần thông tin để xác định lỗi, nhưng **dữ liệu gỡ lỗi có thể chứa thông tin riêng tư ngoài dự kiến**.

### 13.1. Những nơi dễ rò nội dung

- Exception message chứa chuỗi từ request body.
- Stack trace có tham số, đường dẫn hoặc secret.
- Log HTTP request/response toàn phần.
- APM span attributes chứa email, user ID, query hoặc session token.
- Breadcrumb ghi các màn hình hay thao tác nhạy cảm.
- Crash dump lưu bộ nhớ hoặc trạng thái ứng dụng.
- Dead-letter queue giữ payload lỗi và bị xem trên dashboard chung.
- Alert gửi ảnh màn hình hoặc log đến công cụ chat có phạm vi người nhận lớn.

### 13.2. Structured logging với allowlist

Một lựa chọn thường tốt hơn:

~~~text
request_id: scoped_correlation_reference
operation: course_progress_update
status: validation_error
error_code: INVALID_LESSON_STATE
duration_bucket: short
subject_personal_details: omitted
request_body: omitted
authorization_header: omitted
~~~

**Correlation ID** cũng cần phạm vi và retention phù hợp. Nếu nó liên kết mọi hoạt động của một cá nhân qua nhiều mục đích, bản thân mã này có thể làm tăng khả năng theo dõi.

### 13.3. Redaction ở đâu?

- **Trước khi logger nhận dữ liệu:** tránh ghi vào buffer, sink hoặc collector.
- **Trước khi gọi vendor APM:** ngăn chuyển payload thừa ra bên ngoài.
- **Trong pipeline log:** lớp phòng vệ bổ sung khi nguồn không kiểm soát được hoàn toàn.
- **Khi truy vấn/hiển thị:** hạn chế người xem, nhưng không sửa được việc đã thu.

**Redaction ở dashboard không có nghĩa dữ liệu đã bị loại khỏi hệ thống**. Có thể bản gốc vẫn tồn tại trong storage, index, debug output hoặc backup.

### 13.4. Tính đầy đủ và giới hạn của redaction

Không có một bộ lọc regex chung loại được mọi thông tin nhạy cảm. Nên dùng allowlist có cấu trúc trước; có thể bổ sung kiểm tra nội dung cho trường khó dự đoán. Khi cần điều tra chuyên sâu, thiết kế **cơ chế tạm thời, có thẩm quyền, kiểm soát phạm vi/thời gian và kiểm tra xóa**, thay vì mở logging toàn phần vô điều kiện.

## 14. API, backend và database: lỗi lan truyền theo bản sao

### 14.1. Mass assignment và over-posting

Nếu API nhận nguyên đối tượng do client gửi rồi ánh xạ trực tiếp vào database, các trường không mong muốn có thể được lưu. Ví dụ client gửi thêm **medical_note** trong đối tượng cập nhật tiến độ; dù giao diện chính không có trường này, backend có thể nhận nếu schema quá rộng.

Cần **xây đối tượng xử lý từ các trường cho phép**, không sao chép toàn bộ request.

### 14.2. Response quá rộng

Truy vấn **SELECT *** hoặc serialization mặc định có thể đưa trường nhạy cảm không cần vào response, cache và hệ thống frontend monitoring. Giới hạn dữ liệu **cả chiều vào và chiều ra**.

### 14.3. Queue và event sourcing

Một event ban đầu chỉ phục vụ tiến độ có thể được nhiều consumer đọc: phân tích, thông báo, BI, audit hoặc AI. Nếu payload chứa trường nhạy cảm ngoài dự kiến, rủi ro nhân rộng nhanh.

Cần:

- Data contract theo event.
- Consumer allowlist và mục đích được đánh giá.
- Giới hạn retention, DLQ và replay.
- Kiểm soát truy cập topic, partition, export và schema.
- Xác định xử lý khi có dữ liệu ngoài hợp đồng đã được phát.

### 14.4. Triggers, CDC và bản sao dữ liệu

Các cơ chế database trigger và Change Data Capture có thể nhân bản mọi trường sang downstream. **Một trường nhạy cảm mới ở bảng nguồn không nên mặc định được nhân rộng đến warehouse** chỉ vì CDC đang chọn tất cả cột.

### 14.5. Kho dữ liệu thô “raw zone”

Đề xuất “cứ giữ bản thô để sau lọc” phải xem đây là hoạt động lưu và xử lý dữ liệu cá nhân có mục đích riêng. Nếu chỉ cần một vài trường, khả năng lọc ở nguồn nên được ưu tiên khi kỹ thuật cho phép.

## 15. Dữ liệu gián tiếp: đối tác và import

Một tổ chức có thể nhận dữ liệu từ trường học, bên cung cấp xác thực, đối tác triển khai khóa hoặc hệ thống thanh toán. Cấu trúc tệp nhận có thể chứa nhiều hơn danh mục trường đã thỏa thuận.

### 15.1. Ví dụ import sai phạm vi

Trường liên kết gửi danh sách gồm mã học viên, khóa và email để mở tài khoản. Tệp CSV còn có **ghi chú hỗ trợ cá nhân, thông tin sức khỏe hoặc dữ liệu gia đình** từ hệ thống quản lý của trường. Nếu ứng dụng tự nhập toàn bộ cột vào staging và log, dữ liệu vượt phạm vi đã đi vào nhiều kho.

### 15.2. Kiểm soát ở điểm nhận

- Có **hợp đồng trường và mục đích** với nguồn cung cấp.
- Schema validation từ đầu; xác định cách phản hồi khi có cột dư.
- Ưu tiên **không lưu các cột ngoài phạm vi** và không đưa chúng vào lỗi nguyên văn.
- Với trường hợp phải quarantine, dùng kho tạm có quyền, retention và mục đích xử lý ngoại lệ rõ.
- Không gửi toàn file lỗi cho nhiều bên chỉ để nhờ sửa.
- Kiểm tra lịch sử import, batch, backup, pipeline CDC và những file gốc đã nhận.
- Khi thông tin phát sinh từ nguồn gián tiếp, đánh giá nghĩa vụ minh bạch và các quyền theo luật áp dụng.

### 15.3. Quan hệ và thẩm quyền

Việc đối tác có dữ liệu không tự chứng minh họ có thể chuyển toàn bộ dữ liệu cho mọi mục đích. Cần xác định vai trò, điều kiện và giới hạn, đồng thời không tự coi mọi cột “đã được đối tác đồng ý hộ”.

## 16. AI/LLM, prompt và dữ liệu suy diễn

AI là một đường thu thập đáng chú ý vì **người dùng có thể nhập ngữ cảnh dài, đính kèm tài liệu và hệ thống tạo thêm thông tin về họ**.

### 16.1. Prompt có thể chứa gì?

- Bài tập hoặc ghi chú về sức khỏe, hoàn cảnh gia đình.
- Dữ liệu của bạn học, giảng viên hoặc người được nhắc đến.
- Nội dung nội bộ được dán từ tài liệu.
- Mật khẩu, token hoặc mã riêng do nhầm.
- Metadata từ file được trích đọc.
- Lịch sử hội thoại nhiều phiên nếu hệ thống tự gắn context.

### 16.2. Các lớp cần kiểm soát

- **Mục đích:** AI thực hiện tác vụ nào, có cần toàn bộ văn bản không?
- **Dữ liệu đầu vào:** chỉ phần nội dung phù hợp và cần thiết, tách nguồn.
- **Phân quyền:** người dùng có quyền đưa tài liệu và nhận kết quả về chủ thể đó không?
- **Bên nhận:** model provider, gateway, tool, plugin, logging và evaluation.
- **Lưu giữ:** prompt, transcript, traces, embeddings, cache, dataset đánh giá.
- **Dữ liệu đầu ra:** kết quả có tạo suy luận nhạy cảm hoặc tiết lộ người thứ ba không?
- **Quyền:** nếu dữ liệu nguồn bị sửa/xóa, kết quả và hệ thống phụ thuộc có được xử lý không?
- **Đánh giá tác động:** đặc biệt khi trẻ em, dữ liệu nhạy cảm hoặc quyết định quan trọng.

### 16.3. Không coi embedding là “ẩn danh mặc định”

Biểu diễn vector hoặc nhãn suy diễn vẫn có thể liên quan đến một người, cho phép so khớp hoặc suy ra thuộc tính trong một số bối cảnh. Cần đánh giá liên kết, người nhận, mục đích và retention.

### 16.4. Ghi log AI có thể tạo bản sao lớn

Một request qua gateway, model service và hệ thống đánh giá chất lượng có thể tạo ba hoặc nhiều bản ghi prompt. Cần thiết kế **logging theo allowlist và sampling có đánh giá**, không tự giữ mọi transcript để thử nghiệm vô hạn.

### 16.5. Prompt injection và nội dung ngoài mong đợi

Nội dung từ tài liệu hoặc người dùng có thể chứa chỉ dẫn nhằm khiến hệ thống tiết lộ hoặc gửi dữ liệu ngoài phạm vi. Khi thiết kế AI, cần tách **nội dung dữ liệu** khỏi **chỉ dẫn được phép thực hiện**, kiểm soát quyền của tool và nguồn trả về. Dù đây cũng là vấn đề bảo mật AI, hậu quả có thể trực tiếp là xử lý dữ liệu cá nhân ngoài dự kiến.

## 17. Data flow map: đường đi của một ghi chú không cần thiết

Ví dụ minh họa: một học viên nhập thông tin sức khỏe không liên quan vào ô hỗ trợ “Không mở được bài học”. Sơ đồ cho thấy các đường có thể phát sinh; chúng **không mặc định tồn tại trong sản phẩm thật**.

~~~mermaid
flowchart LR
    U["Học viên nhập ghi chú tự do"] --> WEB["Trang hỗ trợ"]
    WEB --> FORM["API hỗ trợ và validation"]
    WEB -. "Auto-track nếu cấu hình sai" .-> SDK["Analytics/session replay"]
    FORM --> TICKET[("Kho ticket")]
    FORM -. "Raw body nếu cấu hình sai" .-> LOG["Log/APM/crash"]
    TICKET --> SEARCH[("Search index")]
    TICKET --> BACKUP[("Backup")]
    TICKET --> AGENT["Nhân viên hỗ trợ theo quyền"]
    TICKET -. "Tích hợp tùy chọn" .-> AI["Dịch vụ AI/vendor"]
    SDK --> VENDOR["Bên nhận analytics"]
    LOG --> OBS["Kho observability"]
~~~

**Câu hỏi bắt buộc:**

1. Ở điểm nào dữ liệu bắt đầu được ghi; có ghi trước khi người dùng nhấn gửi không?
2. Những trường nào thực sự cần để xử lý lỗi học tập?
3. Analytics/replay có thu nội dung ô input hay văn bản hiển thị không?
4. Log API có ghi body, headers hoặc exception chứa giá trị không?
5. Search, index, backup và bản xuất lưu nội dung trong bao lâu?
6. Những người và nhà cung cấp nào có thể xem dữ liệu?
7. Nếu dữ liệu không cần thiết đã lọt vào, xử lý ở đâu và ai chịu trách nhiệm?
8. Nếu có yêu cầu truy cập/xóa hoặc sự cố, có thể xác định phạm vi thực tế không?
9. Có thể thay bằng form danh mục lỗi và metadata chẩn đoán tối thiểu không?

**Không thể khẳng định đã dừng thu thập chỉ vì một ô input không còn xuất hiện trên màn hình.** Cần kiểm tra network, API, log và các hệ thống phụ.

## 18. Ba lớp phòng vệ: trước thu, trong xử lý và sau khi phát hiện

### 18.1. Phòng ngừa trước thu — ưu tiên cao nhất

- Bỏ trường/SDK không cần.
- Tắt auto-capture ở khu vực nhạy cảm.
- Không yêu cầu giấy tờ khi đã có phương án xác minh tương xứng.
- Dùng schema allowlist.
- Thiết kế form có cấu trúc và hướng dẫn không cung cấp thông tin ngoài mục đích.
- Không đưa nội dung tự do hoặc token vào URL/analytics.
- Chặn việc phát event khi điều kiện xử lý chưa đáp ứng.
- Rà soát contract với bên gửi dữ liệu.

### 18.2. Phòng vệ trong xử lý

- Redaction/scrubbing và kiểm tra trường tại ranh giới.
- Phân quyền, mã hóa, giới hạn truy vấn và người nhận.
- Quarantine có kiểm soát khi có dữ liệu vượt hợp đồng.
- Giới hạn log/tracing, timeout và retention.
- Kiểm tra các consumer, backup, exports và sao chép tự động.
- Không dùng dữ liệu ngoài phạm vi để “huấn luyện thử” trong lúc chờ quyết định.

### 18.3. Khắc phục sau phát hiện

- Ngăn tiếp tục thu hoặc phát tán nếu phù hợp.
- Xác định chính xác dữ liệu đã đến những đâu.
- Đánh giá tác động, điều kiện và nghĩa vụ xử lý.
- Giảm quyền truy cập, xóa/hạn chế hoặc thực hiện hành động theo quyết định được duyệt.
- Kiểm tra bản phái sinh, cache, log, backup và bên nhận.
- Ghi bằng chứng tối thiểu; cập nhật kiểm thử và quy trình.

**Lọc dữ liệu sau khi đã gửi cho bên thứ ba không đảo ngược việc chuyển trước đó**. Mỗi lớp bảo vệ có giá trị nhưng cần hiểu giới hạn.

## 19. Data contract và quy tắc allowlist

Một hợp đồng dữ liệu nên xác định **các trường được phép, nguồn, mục đích, người nhận và lịch giữ**. Trường không được liệt kê không tự được phép chỉ vì client gửi nó.

### 19.1. Hợp đồng minh họa cho sự kiện tiến độ

~~~yaml
data_contract:
  id: learning.lesson_completed.v1
  status: draft_requires_review
  purpose: display_course_progress
  subjects:
    - learner
  producer: learning_service
  allowed_fields:
    - learner_scoped_id
    - course_id
    - lesson_id
    - completion_status
    - completion_day
  explicitly_disallowed_for_this_purpose:
    - precise_location
    - raw_email
    - raw_text_input
    - health_note
    - advertising_identifier
    - authentication_secret
  consumers:
    - progress_service
    - approved_course_reporting
  retention:
    approved_policy_ref: pending_review
  privacy_controls:
    client_autocapture: disabled_for_this_event
    log_body: false
    unexpected_field_action: reject_or_drop_by_approved_policy
    notify_owner_for_contract_drift: true
  approval:
    business_owner: assigned_product_owner
    privacy_review: pending
    security_review: pending_if_applicable
~~~

**Đây là mẫu, không phải schema đã phê duyệt.** Những trường pending phải được đánh giá. Một data contract có chữ “approved” trong tên không tự chứng minh điều kiện xử lý dữ liệu đã đáp ứng.

### 19.2. Vì sao allowlist thường tốt hơn blacklist?

Blacklist chỉ nêu những trường đã biết là nguy hiểm; có thể bỏ sót **trường mới, tên lạ, nested object, metadata hoặc dữ liệu nhạy cảm không có nhãn rõ ràng**. Allowlist ràng buộc payload vào các trường có nhu cầu được xác định.

Dù vậy, allowlist **không đủ một mình** nếu trường được phép là văn bản tự do có thể chứa bất kỳ nội dung gì. Cần bổ sung thiết kế UX, kiểm soát nội dung và hạn chế mục đích/retention.

### 19.3. Không bỏ qua dữ liệu ở đường lỗi

Khi từ chối một field không hợp đồng, logger hoặc DLQ **không được tự lưu nguyên đối tượng bị từ chối** nếu điều đó làm xuất hiện dữ liệu ngoài mục đích. Thông tin chẩn đoán có thể là loại lỗi, tên trường đã được kiểm soát, request ID theo phạm vi và trạng thái, không nhất thiết phải chứa giá trị của trường.

## 20. Mô hình trách nhiệm: ai phải ngăn thu thập?

| Vai trò | Trách nhiệm thực hành |
| --- | --- |
| **Product/Business** | Xác định mục đích và loại dữ liệu cần; xem phương án ít xâm lấn; không yêu cầu “thu hết cho tương lai”. |
| **UX/Content** | Thiết kế trường, hướng dẫn, lựa chọn và thông báo dễ hiểu; tránh khuyến khích cung cấp dư. |
| **Frontend/Mobile developer** | Tắt auto-capture không cần, lọc event, không đưa nội dung nhạy cảm vào URL/SDK/replay. |
| **Backend developer** | Schema allowlist, validation, response filtering, log an toàn, phân quyền và xử lý dữ liệu phụ. |
| **Data/AI engineer** | Chỉ nhận nguồn/feature cần thiết, đánh giá suy diễn, giới hạn lineage, model logs và raw zones. |
| **Security** | Kiểm soát truy cập, bí mật, dữ liệu trong log, file scanning, phát hiện/ứng phó sự cố. |
| **Privacy/Legal** | Đánh giá điều kiện và mục đích xử lý, phân loại rủi ro, nghĩa vụ minh bạch/quyền, PIA/DPIA theo bối cảnh. |
| **Operations/SRE** | Quản lý retention, observability, backup, quyền vận hành và kiểm tra cấu hình thực tế. |
| **Vendor management** | Kiểm tra hợp đồng, cấu hình, bên nhận, vùng xử lý, lưu giữ và hỗ trợ xử lý dữ liệu. |
| **Data owner/Approver** | Chịu trách nhiệm phạm vi, quyết định xử lý trường hợp ngoại lệ và rủi ro còn lại trong thẩm quyền. |

Mỗi tổ chức có thể tổ chức vai trò khác nhau. Không nên để developer tự quyết căn cứ pháp lý cho dữ liệu nhạy cảm; cũng không nên để nhóm Privacy ký một tài liệu rồi bỏ qua việc **kiểm thử code và cấu hình thực tế**.


## 21. Mã giả phía client: chỉ phát sự kiện có trường được duyệt

Ví dụ: frontend theo dõi **sự kiện hoàn thành bài học**, không theo dõi toàn bộ nội dung màn hình hoặc những giá trị trong biểu mẫu.

~~~text
function publishLessonCompleted(uiState, currentSubject, policy):
    if policy is missing or not approvedForThisFeature:
        return HOLD_EVENT_AND_REPORT_CONFIGURATION_GAP

    if not subjectCanCompleteLesson(currentSubject, uiState.lesson):
        return FORBIDDEN

    event = {
        learner_scoped_id: verifiedScopedId(currentSubject),
        course_id: uiState.course.id,
        lesson_id: uiState.lesson.id,
        completion_status: "completed",
        completion_day: approvedDayPrecision(now())
    }

    if not isValidAgainstAllowlist(event, policy.eventContract):
        return REJECT_WITHOUT_LOGGING_PERSONAL_VALUES

    return sendToApprovedEventEndpoint(event)
~~~

### 21.1. Vì sao không sao chép đối tượng UI?

Đối tượng uiState có thể chứa **nội dung ô nhập, trạng thái modal, URL, metadata thiết bị hoặc dữ liệu của người khác**. Khi chỉ cần thông tin hoàn thành bài, nên xây payload mới từ những trường được duyệt. Không nên dùng thao tác gửi toàn bộ object rồi hy vọng downstream sẽ bỏ trường dư.

### 21.2. Kiểm soát trạng thái và kênh

Event phục vụ chức năng cốt lõi và event phục vụ một mục đích tùy chọn có thể có **điều kiện xử lý khác nhau**. Nếu hoạt động phụ thuộc vào consent/lựa chọn theo khung áp dụng, kiểm tra trạng thái tại **điểm phát sinh và chuyển dữ liệu**. Khi hệ thống chưa xác định được trạng thái, không tự mặc định “có thể gửi” cho mục đích đòi hỏi lựa chọn hợp lệ.

### 21.3. Những gì frontend không tự bảo đảm

- Client có thể bị chỉnh sửa, giả mạo hoặc chạy phiên bản cũ.
- Một SDK khác có thể tiếp tục thu dữ liệu.
- Server có thể ghi request rộng hơn event đã lọc.
- Job và data warehouse có thể sử dụng dữ liệu cũ ngoài mục đích.

Vì vậy **backend vẫn phải kiểm soát schema, chủ thể, quyền, mục đích và người nhận**.

## 22. Backend: xây đối tượng mới và hạn chế log lỗi

### 22.1. Mẫu xử lý có kiểm soát

~~~text
function acceptProgressEvent(request, authenticatedSubject):
    approvedPolicy = getApprovedPolicy("course_progress")
    if approvedPolicy is missing:
        return SAFE_CONFIGURATION_ERROR

    rawInput = request.parsedBody

    if not authenticatedSubject.hasCourseAccess(rawInput.course_id):
        return GENERIC_FORBIDDEN_RESPONSE

    if containsUnexpectedTopLevelOrNestedFields(
        rawInput,
        approvedPolicy.allowedRequestSchema
    ):
        emitDiagnostic({
            event_type: "schema_violation",
            request_reference: scopedRequestId(),
            contract_version: approvedPolicy.version
        })
        return SAFE_SCHEMA_ERROR

    storedEvent = {
        subject_reference: deriveScopedSubjectId(authenticatedSubject),
        course_id: validateCourse(rawInput.course_id),
        lesson_id: validateLesson(rawInput.lesson_id),
        status: validateCompletionStatus(rawInput.status)
    }

    persistWithApprovedRetention(storedEvent)
    publishToApprovedConsumersOnly(storedEvent)
    return MINIMAL_SUCCESS_RESPONSE
~~~

Mã là **pseudocode**; không phải thư viện có thể triển khai ngay. Cần bổ sung xác thực, CSRF/chống phát lại khi liên quan, transaction, retry, idempotency, kiểm soát tài nguyên và điều kiện xử lý đã được đánh giá.

### 22.2. Trước cả bước parse

Một số framework và proxy có thể tự động log **request body, query, headers hoặc exception** trước khi vào controller. Developer phải xác định **toàn bộ stack**, gồm WAF, reverse proxy, gateway, framework middleware và APM. Một endpoint lọc ở tầng application không làm mất dữ liệu đã được log trước đó.

### 22.3. Lỗi validation không được echo dữ liệu nhạy cảm

Ví dụ phản hồi:

> “Dữ liệu yêu cầu không phù hợp với biểu mẫu; vui lòng kiểm tra những trường được hỗ trợ.”

Tốt hơn việc trả lại **nguyên giá trị bị từ chối** hoặc câu “Trường medical_note với nội dung ... không được chấp nhận” khi điều đó có thể ghi dữ liệu thêm ở UI, browser console và công cụ hỗ trợ.

### 22.4. Không dùng kiểm soát kỹ thuật để xóa dữ liệu cần thiết một cách tùy tiện

Nếu hệ thống phục vụ chức năng chính đáng phải nhận một loại dữ liệu nhạy cảm trong một quy trình đã được đánh giá, backend cần xử lý **đúng mục đích, mức bảo vệ và điều kiện**, không dùng blacklist chung để âm thầm loại thông tin thiết yếu. Quyết định thu hay loại phải dựa trên bối cảnh, không phải mọi chuỗi “nhạy cảm” đều là lỗi.

## 23. Quản lý nhà cung cấp và SDK

Một bên thứ ba có thể nhận dữ liệu ngay cả khi tổ chức không lưu nó vào database chính. Vì vậy trách nhiệm không dừng tại API của mình.

### 23.1. Trước khi bật dịch vụ

Cần có thông tin:

- Dịch vụ nhận những **trường nào và từ hệ thống nào**?
- Có auto-capture, session replay, crash dump, prompt logging hoặc yêu cầu metadata nào?
- Nhận dữ liệu ở thời điểm nào: tải trang, mở ứng dụng hay sau điều kiện xử lý?
- Mục đích của từng hoạt động, vai trò và quyền sử dụng dữ liệu của bên nhận là gì?
- Có bên xử lý phụ, kênh chuyển tiếp, vùng xử lý và chính sách lưu giữ nào?
- Có thể tắt trường, mask dữ liệu, hạn chế retention hoặc xóa theo yêu cầu không?
- Có thể quan sát payload thật trên môi trường test mà không dùng dữ liệu thật không?
- Những nghĩa vụ hợp đồng, chuyển giao, thông báo và quyền theo luật áp dụng đã được đánh giá chưa?

### 23.2. Sau khi tích hợp

- Dùng **network inspection** và test tự động để kiểm tra payload phù hợp.
- Kiểm tra đường gửi **khi chưa đăng nhập, vừa đăng nhập, từ chối lựa chọn, lỗi mạng và retry**.
- Theo dõi phiên bản SDK; xem thay đổi của defaults và endpoint.
- Đánh giá lại khi vendor thêm tính năng AI, replay, thu metadata hoặc chuyển vùng.
- Có quy trình ngừng gửi và xử lý dữ liệu đã nhận khi phát hiện sai phạm vi.
- Không xem câu quảng cáo “privacy-first” hay hợp đồng chung là bằng chứng dữ liệu thực tế đã được kiểm soát.

### 23.3. Giới hạn cấu hình theo môi trường

Một cấu hình an toàn ở production không tự đồng nghĩa staging an toàn; staging có thể vô tình gửi dữ liệu thật tới workspace của vendor rộng quyền hơn. Kiểm tra **environment variables, access keys, org/workspace, TTL, export và log** của từng môi trường.

## 24. Dữ liệu nhạy cảm cần thiết so với dữ liệu ngoài dự kiến

Bảo vệ quyền riêng tư **không phải cấm tuyệt đối mọi loại dữ liệu nhạy cảm**. Trong một số hoạt động hợp lệ, tổ chức có thể cần xử lý thông tin nhất định, ví dụ xác minh yêu cầu, hỗ trợ khả năng tiếp cận hoặc giải quyết vấn đề đặc biệt.

Khi có nhu cầu như vậy, cần chuyển sang một quy trình riêng có:

1. Mục đích và các điều kiện xử lý được đánh giá.
2. Giới hạn rõ loại dữ liệu, thời điểm và người được thu.
3. Kênh nhập và lưu trữ có kiểm soát phù hợp mức rủi ro.
4. Phân quyền theo nhiệm vụ và người chịu trách nhiệm.
5. Thông báo minh bạch, lựa chọn hoặc quyền theo pháp luật áp dụng.
6. Hạn chế chia sẻ, sao chép, analytics, AI và log thừa.
7. Lịch giữ, xử lý xóa/hạn chế, ngoại lệ và cách kiểm chứng.
8. Đánh giá tác động khi phạm vi và rủi ro đòi hỏi.

**Dữ liệu nhạy cảm “được phép nhận trong quy trình A” không tự được phép xuất hiện trong analytics B hoặc dùng cho mô hình C**. Giới hạn mục đích phải được thực thi tại các điểm chuyển dữ liệu.

### 24.1. Ví dụ thực hành

Nếu nền tảng hỗ trợ yêu cầu điều chỉnh học tập cho một người học cần điều kiện tiếp cận đặc biệt, nhóm có thể cần biết **những điều chỉnh chức năng cần thực hiện**, không nhất thiết phải nhận hồ sơ y tế đầy đủ. Hãy hỏi liệu có thể xử lý yêu cầu bằng **mô tả nhu cầu hỗ trợ ở mức tối thiểu** và phân quyền theo người phụ trách thay vì phát hồ sơ nhạy cảm tới toàn bộ đội kỹ thuật.

### 24.2. Cơ chế hướng dẫn không đổ lỗi cho người dùng

Nếu người dùng đã nhập một thông tin nhạy cảm vào ô hỗ trợ chung, tổ chức nên giải thích rõ kênh phù hợp và xử lý dữ liệu theo quy trình. Không nên mặc định trách nhiệm hoàn toàn thuộc người nhập; **thiết kế giao diện và hệ thống thu tự động** cũng là yếu tố cần rà soát.

## 25. Phát hiện dữ liệu ngoài dự kiến: dùng kỹ thuật có trách nhiệm

Phòng ngừa không loại được mọi tình huống. Cần cơ chế phát hiện **không tự tạo thêm việc thu thập dữ liệu nhạy cảm**.

### 25.1. Dấu hiệu kỹ thuật có ích

- Schema phát hiện trường mới ngoài contract.
- Kiểm tra tập payload với **dữ liệu giả chứa chuỗi canary**.
- Cảnh báo khi SDK gửi event trước thời điểm được phép.
- Kiểm tra log/APM có dấu hiệu nguyên payload/authorization headers.
- Theo dõi loại trường và metadata của bản export mới.
- Kiểm tra bucket/ticket hoặc kho bất thường về retention.
- Giám sát quyền truy cập vào vùng lưu tài liệu nhạy cảm.
- Kiểm tra API trả thừa trường trong response hoặc lỗi.
- Phát hiện nguồn import thường xuyên xuất hiện cột ngoài danh sách.

### 25.2. DLP và content detection có giới hạn

Data Loss Prevention (DLP), pattern matching hoặc mô hình phân loại có thể giúp tìm **một số loại dữ liệu**, nhưng có rủi ro false positive và false negative. Một chuỗi giống số tài khoản có thể chỉ là bài tập; thông tin sức khỏe có thể được diễn đạt bằng câu không chứa từ khóa dễ nhận biết.

Thiết kế phát hiện phải:

- Có **mục đích và phạm vi** được xác định.
- Dùng cách kiểm tra ít dữ liệu nhất có thể.
- Phân quyền cho người xem kết quả nhạy cảm.
- Tránh sao chép nguyên nội dung vào cảnh báo hoặc hệ thống ticket.
- Có bước xác nhận bởi người có thẩm quyền khi hậu quả lớn.
- Có lịch xóa cho bằng chứng kiểm tra và kết quả phân loại.

### 25.3. Test bằng canary không phải dữ liệu thật

Ví dụ trong môi trường test, chèn chuỗi **SYNTHETIC_SENSITIVE_CANARY_001** vào một trường tự do rồi kiểm tra xem chuỗi xuất hiện ở những hệ thống nào được phép quan sát. Không cần dùng số giấy tờ, token hay dữ liệu sức khỏe thật để kiểm thử.

Nếu phép kiểm tra tìm thấy chuỗi trong APM hoặc analytics không thuộc phạm vi, đó là bằng chứng của **đường dữ liệu ngoài dự kiến** cần được điều tra. Không khẳng định mọi dữ liệu nhạy cảm đã bị chặn chỉ vì một canary không xuất hiện.

## 26. Khi phát hiện đã ghi nhận dữ liệu nhạy cảm: xử lý như thế nào?

Có thể áp dụng quy trình tám bước, tùy chính sách và nghĩa vụ thực tế.

### Bước 1 — Phát hiện và ghi nhận an toàn

Ghi mã vụ việc, điểm phát hiện, hệ thống và loại dữ liệu **ở mức mô tả tối thiểu**. Không copy nguyên giá trị nhạy cảm vào chat rộng quyền hoặc ticket chung để chứng minh sự cố.

### Bước 2 — Ngăn việc tiếp tục thu/phát tán

Khi phù hợp và trong thẩm quyền:

- Tắt auto-capture hoặc cấu hình không cần thiết.
- Chặn trường thừa tại API/event producer.
- Dừng job xuất dữ liệu hoặc consumer ngoài mục đích.
- Giới hạn truy cập hoặc nguồn chia sẻ.
- Cô lập bản xuất đang chờ gửi.

Không xóa chứng cứ cần thiết một cách tùy tiện trước khi nhóm có thẩm quyền đánh giá sự cố hoặc nghĩa vụ giữ.

### Bước 3 — Xác định phạm vi thực tế

Tìm hiểu:

- Dữ liệu cụ thể thuộc loại gì, của những chủ thể nào?
- Bị thu từ khi nào; có phải lặp lại liên tục không?
- Xuất hiện ở kho nguồn, log, index, backup, vendor, bản xuất nào?
- Ai có quyền và có dấu hiệu đã truy cập/chuyển tiếp không?
- Có dữ liệu người thứ ba, trẻ em hoặc thông tin gây tổn hại cao không?
- Có hoạt động xử lý thêm hoặc dữ liệu suy diễn nào phụ thuộc không?

Cần kiểm soát việc điều tra để **không nhân thêm bản sao**.

### Bước 4 — Phân loại và đánh giá tác động

Privacy/Legal/Security cùng owner xác định nghĩa vụ, rủi ro đối với cá nhân và liệu tình huống là **độ lệch thu thập, sai mục đích, sự cố bảo mật dữ liệu hoặc tổ hợp nhiều vấn đề**. Không phải mọi trường ngoài hợp đồng đều tự có nghĩa vụ thông báo giống nhau; phải đánh giá theo pháp luật áp dụng.

### Bước 5 — Quyết định xử lý dữ liệu đã có

Theo quyết định được phê duyệt:

- Loại, xóa hoặc hạn chế dữ liệu không cần ở nguồn và các kho phụ.
- Kiểm tra log, cache, search, batch, DLQ, artifact, vendor và backup.
- Nếu dữ liệu cần giữ hợp lệ để điều tra hoặc nghĩa vụ khác, giới hạn mục đích, quyền và thời hạn.
- Ngăn dữ liệu được tái nhập bởi replay, CDC, backfill hoặc restore.
- Xác định cách xử lý dữ liệu suy diễn đã tạo từ nguồn ngoài phạm vi.

### Bước 6 — Phản hồi và phối hợp với bên nhận

Nếu nhà cung cấp/đối tác đã nhận, cần xem trách nhiệm xử lý, khả năng xác nhận xóa/hạn chế, hợp đồng và các nghĩa vụ liên quan. **Không tự khẳng định bên nhận đã xóa** khi chưa có bằng chứng cần thiết.

### Bước 7 — Sửa nguyên nhân gốc và kiểm thử

Sửa form, schema, SDK, logger, middleware hoặc quyền dẫn đến thu ngoài phạm vi. Thêm negative-path tests, kiểm tra cấu hình triển khai và các bản client vẫn còn hoạt động.

### Bước 8 — Xác minh và đóng vụ việc

Xác minh không còn ghi nhận dữ liệu mới ngoài ý muốn, dữ liệu tồn tại đã được xử lý theo quyết định và người chịu trách nhiệm đã ký kết quả. Ghi bài học, lịch kiểm tra lại và điều kiện kích hoạt review khi hệ thống đổi.

~~~mermaid
flowchart TD
    A["Phát hiện dữ liệu ngoài phạm vi"] --> B["Ghi nhận tối thiểu, bảo vệ chứng cứ"]
    B --> C["Giới hạn thu/chuyển tiếp nếu cần"]
    C --> D["Lập bản đồ nguồn, bản sao, người nhận"]
    D --> E["Đánh giá loại dữ liệu, tác động, điều kiện"]
    E --> F{"Có thể xử lý theo quy trình thường lệ?"}
    F -- "Cần đánh giá chuyên môn/sự cố" --> G["Privacy, Security, Legal, Incident Response"]
    G --> H["Quyết định phạm vi xử lý và nghĩa vụ"]
    F -- "Có, đã có quy tắc duyệt" --> H
    H --> I["Xóa/hạn chế/giữ có điều kiện theo quyết định"]
    I --> J["Sửa nguyên nhân gốc và kiểm thử"]
    J --> K["Xác minh hệ thống phụ và bên nhận"]
    K --> L["Đóng hồ sơ, giám sát và cập nhật thiết kế"]
~~~

Sơ đồ là khung vận hành. Những vấn đề về báo cáo sự cố, bảo toàn chứng cứ, ngoại lệ và thời hạn cần căn cứ chính sách và luật áp dụng.

## 27. Đừng nhầm khắc phục kỹ thuật với xử lý đầy đủ

### 27.1. Xóa một dòng không xóa mọi bản sao

Nếu một trường nhạy cảm đã đi qua event bus, warehouse, log và backup, việc xóa cột ở database chính **không chứng minh** tất cả dữ liệu đã được xử lý.

### 27.2. Dừng gửi từ hôm nay không xử lý dữ liệu hôm qua

Tắt SDK giúp ngăn dữ liệu mới, nhưng cần xác định những bản ghi đã được chuyển trước đây, người nhận và thời hạn. Điều kiện xử lý đối với dữ liệu đã nhận phải được xem riêng.

### 27.3. Mask trong giao diện không xóa dữ liệu gốc

Một báo cáo có thể chỉ hiện "***" nhưng giá trị thật vẫn trong API, storage hoặc query cache. Cần biết việc mask được thực hiện ở **tầng nào**.

### 27.4. Thay nhãn “diagnostics” không thay đổi mục đích

Không thể xử lý trường nhạy cảm ngoài dự kiến bằng cách đổi tên cột từ health_note thành diagnostics_extra rồi coi là kỹ thuật. Vẫn phải hỏi vì sao cần, ai xem và giữ bao lâu.

### 27.5. Giữ để phân tích sự cố cũng là một mục đích

Đôi khi cần bảo toàn một số bằng chứng phù hợp trong điều tra. Việc này đòi hỏi **phạm vi, người chịu trách nhiệm, quyền truy cập, lịch giữ và phương án xóa/hạn chế sau khi hết mục đích**, không phải một thư mục “temporary” vô thời hạn.

## 28. Retention và xóa trong hệ thống nhiều lớp

### 28.1. Ma trận nơi cần xem

| Hệ thống | Rủi ro dữ liệu còn lại | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Database nghiệp vụ | Trường ngoài phạm vi đã được lưu. | Đã xóa/hạn chế đúng bản ghi và người chưa? |
| Object storage | File gốc, thumbnail, metadata. | Đã xử lý các phiên bản và bản sao không cần? |
| Search index | Văn bản được trích và tìm kiếm. | Có thể tìm ra nội dung sau khi đã xóa nguồn không? |
| Event bus | Payload trong retention hoặc replay. | Consumer mới có thể nhận lại trường sai không? |
| Dead-letter queue | Thông điệp lỗi còn payload. | Ai có quyền, TTL và cách xóa? |
| Data warehouse | Bản sao/feature tạo từ dữ liệu thừa. | Đã xác định lineage và xử lý bản phái sinh? |
| Log/APM | Giá trị nguyên bản, URL, headers. | Có raw sink, index hoặc vendor retention khác không? |
| Backup | Ảnh chụp hệ thống cũ. | Có cách áp dụng lại xóa/hạn chế sau restore? |
| Vendor | Bản đã chuyển cho bên ngoài. | Vai trò, thỏa thuận và xác minh thực hiện? |
| Dev/test/CI | Dump, screenshot, artifact. | Đã loại những bản sao mở rộng quyền chưa? |
| Mô hình/AI | Transcript, cache, embedding, dữ liệu huấn luyện. | Có dữ liệu cá nhân phụ thuộc cần đánh giá không? |

### 28.2. Không hứa xóa tức thì tất cả mọi nơi khi chưa có cơ sở

Cần phân biệt **xóa hoạt động**, **hạn chế truy cập**, **chặn tái xử lý**, **chu kỳ sao lưu**, **ngoại lệ giữ** và nghĩa vụ pháp lý. Kế hoạch phải có người chịu trách nhiệm và bằng chứng. Không tự đặt một mốc số ngày chung cho mọi hệ thống và quốc gia.

### 28.3. Kiểm tra phục hồi và replay

Sau restore/backfill/replay, dữ liệu đã xóa hoặc đã bị hạn chế không được tự xuất hiện lại theo cách trái với chính sách đã được duyệt. Hệ thống có thể cần cơ chế áp dụng lại danh sách trạng thái hoặc quy tắc xóa/hạn chế. Thiết kế chi tiết phụ thuộc kiến trúc và nghĩa vụ giữ hợp lệ.

## 29. Dữ liệu ngoài ý muốn và quyền của chủ thể dữ liệu

Dù dữ liệu không được chủ động dự kiến, nó **có thể vẫn liên quan đến một cá nhân** và ảnh hưởng phạm vi xử lý quyền theo luật áp dụng.

### 29.1. Quyền được biết

Thông báo phải phản ánh hoạt động thực tế. Nếu tổ chức phát hiện các log thu nội dung hỗ trợ trái với tài liệu, không nên chỉ chỉnh lời văn để che sự sai lệch. Cần đánh giá và sửa **việc xử lý**.

### 29.2. Quyền truy cập/nhận bản sao

Yêu cầu quyền có thể cần tra nhiều kho, nhưng không phải mọi bản ghi kỹ thuật luôn được cung cấp nguyên trạng. Cần xác định **phạm vi và ngoại lệ** theo luật áp dụng, kiểm tra đúng người và dữ liệu người thứ ba.

### 29.3. Đính chính

Nếu một thuộc tính nhạy cảm bị ghi nhầm hoặc suy diễn sai, cần đánh giá sửa ở nguồn, index, báo cáo và dữ liệu phái sinh; không chỉ thay UI.

### 29.4. Xóa hoặc hạn chế

Một yêu cầu hợp lệ có thể ảnh hưởng dữ liệu gốc và dữ liệu vô tình được nhân bản. Developer phải hỗ trợ tìm **đúng dữ liệu, đúng hệ thống, đúng người** và thực hiện quyết định có căn cứ.

### 29.5. Người đại diện, trẻ em và người thứ ba

Nếu người dùng gửi ảnh/tài liệu có thông tin của người khác, việc xử lý quyền có thể phức tạp hơn; cần xem thẩm quyền, bảo vệ dữ liệu người thứ ba và điều kiện liên quan. Không gửi toàn bộ bản ghi nhóm chỉ vì một cá nhân có quyền đối với phần của họ.

## 30. Minh bạch, lựa chọn và consent

### 30.1. Thông báo không phải phép thu mọi dữ liệu

Một câu “chúng tôi thu dữ liệu để cải thiện dịch vụ” không tự hợp thức hóa việc lấy vị trí chính xác, nội dung ghi chú sức khỏe hoặc toàn bộ phiên thao tác. Mục đích, sự cần thiết, nguồn và người nhận cần được đánh giá và mô tả thích hợp.

### 30.2. Consent không phải giải pháp cho việc thu thập sai phạm vi

Khi một hoạt động thực sự dựa vào consent, phải đáp ứng những điều kiện về phạm vi, thông tin, lựa chọn và rút lại theo luật áp dụng. Nhưng **một checkbox không thay thế tối thiểu hóa hoặc việc đánh giá tác động**. Nếu hệ thống đang tự thu nhiều dữ liệu thừa, “xin đồng ý cho tất cả” không phải cách thiết kế tốt.

### 30.3. Có thể thu dữ liệu không dựa trên consent mà vẫn phải minh bạch

Các hoạt động có thể có căn cứ hoặc điều kiện khác, tùy luật. Điều đó không có nghĩa được ẩn việc xử lý. Quyền được thông tin, mục đích, retention và các giới hạn khác vẫn cần được xem xét.

### 30.4. Mẫu thông báo ngữ cảnh

> “Hãy mô tả lỗi khi truy cập khóa học. Vui lòng không gửi mật khẩu, mã xác thực, giấy tờ hoặc thông tin sức khỏe không liên quan. Nội dung yêu cầu được sử dụng để hỗ trợ trong phạm vi [mục đích và bên nhận đã xác minh]. Xem [thông báo phù hợp] và liên hệ [kênh chính thức] để tìm hiểu các quyền có thể áp dụng.”

Đây là **mẫu minh họa**, không được công bố nguyên các placeholder. Nếu thực tế có nhà cung cấp AI hoặc APM nhận nội dung thì phải xem và diễn đạt đúng điều kiện; không che dữ liệu ngoài ý muốn bằng một đoạn cảnh báo cho người dùng.

## 31. Đánh giá rủi ro và PIA/DPIA

### 31.1. Kịch bản rủi ro nên mô tả cụ thể

Một câu “có thể thu dữ liệu nhạy cảm” chưa chỉ ra hậu quả. Nên ghi:

> “Trong ô hỗ trợ không có cấu trúc, học viên có thể gửi thông tin sức khỏe ngoài phạm vi. Do session replay được cấu hình ghi văn bản input, nội dung có thể đi tới nhà cung cấp replay và được nhân viên không phụ trách yêu cầu xem. Hậu quả có thể là tiết lộ thông tin riêng tư, tăng người nhận và lưu giữ ngoài mục đích hỗ trợ.”

### 31.2. Yếu tố đánh giá khả năng

- Trường tự do có phổ biến và có cảnh báo phù hợp không?
- SDK/auto-capture hiện hành có ghi nội dung không?
- Có cấu hình mask, nhưng mask có hoạt động ở trang động không?
- Payload đi tới bao nhiêu sink và bên nhận?
- Những lỗi hoặc thay đổi gần đây có mở lại log full body không?
- Có dữ liệu nhạy cảm thường xuất hiện theo tính chất dịch vụ không?
- Nhân viên và vendor có quyền truy cập rộng ở kho phụ không?

### 31.3. Yếu tố đánh giá tác động

- Dữ liệu thuộc loại nào, có trẻ em hoặc nhóm nhạy cảm không?
- Có liên kết trực tiếp với cá nhân không?
- Bị ghi một lần hay liên tục, ở một kho hay nhiều nơi?
- Có bên ngoài hoặc người không liên quan nhận được không?
- Có thể lộ bí mật xác thực, gian lận hoặc gây tác động danh tiếng không?
- Có thể xóa/khắc phục hay dữ liệu đã được công bố?
- Có được dùng để suy diễn hoặc ra quyết định ảnh hưởng quyền lợi không?

### 31.4. PIA/DPIA như công cụ thiết kế

Đánh giá tác động có thể dẫn đến:

- Thay trường tự do bằng lựa chọn có cấu trúc.
- Không dùng session replay trong hỗ trợ/DSAR.
- Giảm input gửi tới model hoặc vendor.
- Chỉ giữ metadata lỗi thay vì payload.
- Thiết kế quarantine có retention, quyền và người phụ trách.
- Bổ sung con đường quyền hoặc xử lý bản phái sinh.
- Hoãn tính năng cho tới khi hạn chế thu thập hoạt động đúng.

**Việc PIA/DPIA bắt buộc hay không phải theo luật và khung quản trị áp dụng.** Không tự suy mỗi trường tự do đều có cùng nghĩa vụ, hoặc mọi trường chưa phát hiện dữ liệu nhạy cảm đều miễn đánh giá.

## 32. Bộ kiểm thử kỹ thuật cần có

### 32.1. Kiểm thử trong điều kiện bình thường

- Form chỉ gửi những trường được duyệt.
- Event analytics chỉ chứa field allowlist.
- Không có dữ liệu từ ô tự do trong payload SDK ngoài mục đích.
- Upload xử lý metadata không cần theo quy trình.
- API không trả trường thừa.
- Mục đích tùy chọn được thực thi đúng theo trạng thái được phê duyệt.

### 32.2. Kiểm thử điều kiện lỗi

- Request bị validation lỗi không ghi nguyên body.
- Server lỗi 500 không đưa nội dung riêng vào error response/APM.
- Session replay không ghi input ở trang nhạy cảm, kể cả trước submit.
- SDK offline/retry không gửi dữ liệu đã bị chặn.
- Queue và DLQ không lưu payload ngoài phạm vi.
- Search index không giữ nội dung đã được xử lý xóa/hạn chế trái chính sách.
- Export không chứa cột ẩn hoặc dữ liệu người thứ ba.
- Khôi phục backup không làm tái xuất hiện dữ liệu trái trạng thái đã xử lý.

### 32.3. Kiểm thử thay đổi và tích hợp

- Nâng version SDK không bật trường/endpoint mới ngoài phê duyệt.
- Thay form, DOM, CSS hoặc thư viện UI không làm mất masking.
- Thêm consumer mới không mặc định nhận mọi event.
- Đổi vendor hoặc workspace không nhân rộng bản ghi nhạy cảm.
- Bật debug flag không chuyển full payload vào logs.
- Thay schema database không tự đưa cột mới vào CDC/warehouse.

### 32.4. Kiểm thử chủ thể đặc biệt

- Tài khoản trẻ em/đại diện được xử lý theo vai trò và phạm vi.
- Người không có tài khoản vẫn có thể hỏi thông tin công khai mà không phải gửi giấy tờ.
- Dữ liệu người thứ ba trong tệp không được xuất cho người không có quyền.
- Người dùng đổi tài khoản trên thiết bị không làm trộn lựa chọn hoặc nội dung.
- Chức năng hỗ trợ người yếu thế không buộc cung cấp hồ sơ quá mức khi có cách ít dữ liệu hơn.

## 33. Gherkin: acceptance criteria cho việc không thu ngoài ý muốn

~~~gherkin
Feature: Chặn dữ liệu nhạy cảm ngoài phạm vi khi học viên gửi yêu cầu hỗ trợ

  Scenario: Biểu mẫu hỗ trợ với dữ liệu giả
    Given trang hỗ trợ chỉ cần mã bài và mô tả lỗi được đánh giá
    And dữ liệu kiểm thử chứa chuỗi canary giả
    When học viên điền mô tả lỗi và gửi yêu cầu
    Then chỉ kênh hỗ trợ được phép nhận nội dung theo phạm vi
    And analytics không nhận giá trị trường mô tả
    And session replay không ghi nội dung ô nhập
    And log/API monitoring không ghi nguyên request body

  Scenario: Không gửi nhưng đã gõ vào trường tự do
    Given tính năng session replay đang hoạt động ở phần khác của sản phẩm
    When học viên nhập rồi xóa một chuỗi canary tại ô hỗ trợ
    Then replay không ghi giá trị trường trước hoặc sau khi xóa
    And telemetry không phát sự kiện chứa giá trị đó

  Scenario: Client gửi trường ngoài hợp đồng
    Given hợp đồng của event hoàn thành không có health_note
    When client gửi event kèm trường health_note giả lập
    Then hệ thống không lưu/chuyển trường ngoài hợp đồng
    And phản hồi lỗi không echo giá trị nhạy cảm
    And log chẩn đoán chỉ chứa metadata cần thiết

  Scenario: Crash trong quá trình xử lý
    Given một request thử nghiệm có nội dung canary giả
    When backend phát sinh lỗi xử lý có kiểm soát
    Then crash report không chứa raw body hoặc bí mật xác thực
    And hệ thống ghi mã lỗi và thông tin chẩn đoán tối thiểu

  Scenario: SDK được nâng phiên bản
    Given một bản SDK mới bổ sung trường tự thu theo mặc định
    When chạy kiểm thử mạng trên trang hỗ trợ
    Then payload được đối chiếu với contract của mục đích
    And các trường ngoài phạm vi phải được ngăn hoặc sửa trước release

  Scenario: Xử lý dữ liệu ngoài phạm vi đã được phát hiện
    Given một bản ghi thử nghiệm đã đi tới kho phụ không được phép
    When quy trình khắc phục được thực hiện theo chính sách
    Then những bản sao và consumer được xác định từ data flow
    And kết quả xử lý được kiểm tra theo phạm vi quyết định
    And test hồi quy ngăn cùng đường ghi phát sinh lại
~~~

Các kịch bản là **yêu cầu mẫu**. Trong triển khai thật, cần xác định chính xác nội dung được phép ở kênh hỗ trợ, quy tắc lưu giữ, phân quyền và đường xử lý dữ liệu đã nhận. Một bộ test đạt không tự xác nhận toàn bộ nghĩa vụ pháp lý.

## 34. Tình huống xuyên suốt: ô “Ghi chú cho giảng viên”

Giả sử nền tảng học tập có một ô ghi chú cho phép học viên mô tả vấn đề khi nộp bài. Product chỉ muốn **tên bài, loại lỗi và một đoạn mô tả** để giảng viên hỗ trợ.

### 34.1. Thực tế phát hiện

Kiểm thử thấy:

- Ô ghi chú có thể nhận thông tin sức khỏe hoặc nội dung về người khác.
- Session replay ghi nội dung ngay khi người dùng nhập.
- API gửi request body nguyên vẹn vào APM khi validation lỗi.
- Warehouse đang nhận nội dung ghi chú qua CDC dù chỉ cần thống kê số yêu cầu.
- Một chatbot đề xuất tự động được cấp toàn bộ nội dung ticket.
- Backup giữ bản sao ngay cả khi ticket đóng.

Như vậy rủi ro không nằm ở **một cột notes duy nhất**; nó nằm ở **nhiều đường ghi và chuyển tiếp**.

### 34.2. Phương án A: không cần văn bản tự do

Nếu đa số yêu cầu chỉ là “không mở được bài”, Product có thể dùng:

- Mã bài.
- Loại vấn đề từ danh mục được duyệt.
- Trạng thái lỗi kỹ thuật tối thiểu.
- Mã sự kiện hỗ trợ có phạm vi.

Đây thường là phương án nên **đánh giá đầu tiên** nếu đáp ứng nghiệp vụ mà giảm được nội dung không đoán trước.

### 34.3. Phương án B: cần văn bản tự do có giới hạn

Nếu vẫn cần mô tả:

- Hướng dẫn không đưa thông tin nhạy cảm không liên quan.
- Không gửi nội dung vào analytics/session replay.
- API có schema và logger không ghi raw body.
- Ticket giới hạn quyền theo nhân viên phụ trách.
- CDC/warehouse chỉ nhận metadata cần cho thống kê; không mặc định nhận full text.
- Chatbot chỉ nhận dữ liệu được phê duyệt và thật sự cần, với kiểm soát vendor.
- Retention và đường thực hiện quyền bao phủ kho ticket, search, backup, bản phái sinh và bên nhận.

### 34.4. Khi có nội dung đặc biệt thật sự cần

Nếu một yêu cầu thuộc nhóm cần thông tin cá nhân nhạy cảm được xử lý hợp lệ, chuyển qua **kênh có mục đích, điều kiện và quyền phù hợp**, thay vì để mọi nhân viên hoặc công cụ hỗ trợ chung nhận nội dung.

### 34.5. Phê duyệt triển khai

Chỉ đánh dấu hoàn thành khi:

1. Mục đích và loại dữ liệu đã được xác định.
2. Điểm thu và mọi consumer quan trọng đã được kiểm tra.
3. Analytics/replay/APM không nhận nội dung ngoài phạm vi.
4. Có chính sách và kiểm thử retention/xóa.
5. Các lựa chọn/notice/quyền phù hợp được cung cấp theo điều kiện áp dụng.
6. Có test dữ liệu giả cho trường hợp lỗi, phiên bản SDK và hệ thống phụ.

## 35. Chỉ số và giám sát để ngăn tái diễn

Các phép đo nên phản ánh **độ lệch giữa dữ liệu được duyệt và dữ liệu thực tế**, không khuyến khích thu thêm thông tin về người dùng.

| Chỉ số | Cách đo tham khảo | Giới hạn cần nhớ |
| --- | --- | --- |
| **Độ bao phủ data contract** | Event/API/luồng có schema và owner / tổng luồng đã kiểm kê. | Mẫu số phải gồm SDK, log, job và vendor. |
| **Số trường ngoài allowlist được phát hiện** | Theo loại luồng và bản phát hành. | Không ghi nguyên giá trị nhạy cảm vào báo cáo. |
| **Tỷ lệ test masking đạt** | Các trang/luồng đã kiểm tra / phạm vi cần test. | UI thay đổi có thể làm test cũ lỗi thời. |
| **Số sink log chưa được kiểm kê** | Kho log/APM/alert có khả năng nhận dữ liệu cá nhân. | Không có trong sơ đồ không có nghĩa không tồn tại. |
| **Số vendor thay đổi cần rà soát** | SDK, endpoint, workspace, vùng xử lý. | Đừng xem mọi version upgrade là vô hại. |
| **Tỷ lệ xử lý dữ liệu đã lọt** | Vụ việc có kết quả đối chiếu từng hệ thống / vụ việc cần xử lý. | Không đóng khi chỉ xóa nguồn. |
| **Tỷ lệ lưu giữ đúng chính sách** | Kho và bản sao có retention được kiểm tra. | Có ngoại lệ hợp lệ và chu kỳ backup cần xem. |
| **Thời gian phát hiện drift** | Từ thay đổi đến cảnh báo có căn cứ. | Không tối ưu bằng giám sát nội dung cá nhân quá mức. |
| **Độ bao phủ negative-path test** | Luồng có test lỗi, retry, crash và export. | Cần test đúng điểm rủi ro, không chỉ số lượng. |
| **Số sự cố/near miss** | Tình huống đã xác minh dữ liệu ngoài phạm vi. | Số tăng có thể phản ánh phát hiện tốt hơn. |

Nên có **owner và chu kỳ review** cho mỗi chỉ số. Không thể kết luận an toàn vì dashboard luôn hiển thị số 0 khi công cụ phát hiện chưa bao phủ đường đi thực.

## 36. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai hoặc thiếu? | Cách làm tốt hơn |
| --- | --- | --- |
| **“Người dùng tự nhập thì được dùng cho mọi mục đích.”** | Người dùng có thể không biết các đường truyền và bên nhận. | Giới hạn theo mục đích, dữ liệu cần và điều kiện áp dụng. |
| **“Đã xóa cột tên nên dữ liệu an toàn.”** | Có thể nhận diện qua mã, metadata, hành vi hoặc dữ liệu bổ trợ. | Đánh giá khả năng nhận diện và người nhận. |
| **“Chỉ database chính mới cần kiểm tra.”** | Log, SDK, file, cache và vendor có thể đã nhận dữ liệu. | Vẽ đầy đủ data flow, kiểm thử toàn đường đi. |
| **“Frontend không gửi nên backend sẽ không ghi.”** | Middleware, browser SDK và proxy có thể tự thu. | Kiểm tra từng tầng và network thực tế. |
| **“Chặn trường sai bằng validation là đủ.”** | Validation có thể log giá trị trước khi từ chối. | Ngăn thu/lưu/chuyển giá trị ở mọi sink. |
| **“Có regex nên phát hiện được mọi dữ liệu nhạy cảm.”** | Ngữ nghĩa đa dạng, false positive và false negative. | Kết hợp minimization, allowlist và triage. |
| **“Mask trong dashboard là xóa dữ liệu.”** | Giá trị gốc vẫn có thể ở storage/index/backup. | Kiểm tra nơi lưu và quyết định xử lý vòng đời. |
| **“Session replay chỉ ghi giao diện, không ghi dữ liệu.”** | Có thể ghi input, text hoặc trạng thái trước submit. | Giới hạn replay, masking và test UI thực tế. |
| **“SDK của vendor tự bảo đảm privacy.”** | Default config và payload có thể ngoài phạm vi. | Review, cấu hình, hợp đồng và test đường mạng. |
| **“Chỉ có form mới thu dữ liệu.”** | URL, APM, crash, queue, AI và import đều có thể thu. | Kiểm kê mọi điểm phát sinh và bản sao. |
| **“Thông tin vô tình có thể giữ vì biết đâu có ích.”** | Mục đích chưa được xác định, tăng rủi ro. | Xử lý theo quyết định hợp lệ, giảm giữ và chuyển tiếp. |
| **“Có consent là mọi dữ liệu được phép.”** | Consent có phạm vi/điều kiện; minimization và các nghĩa vụ khác vẫn áp dụng. | Đánh giá từng mục đích và kỹ thuật thực thi. |
| **“Xóa một bản log là xong.”** | Có thể còn index, archive, APM vendor, backup. | Xác định bản sao, người nhận và kết quả khắc phục. |
| **“Dữ liệu test không nguy hiểm.”** | Có thể chứa hồ sơ thật từ production. | Dữ liệu giả, quyền và retention cho CI/staging. |
| **“AI embedding không có tên nên không cá nhân.”** | Vector hoặc kết quả có thể liên kết/suy diễn. | Đánh giá nguồn, output, liên kết và lifecycle. |
| **“Đã có cảnh báo không gửi thông tin nhạy cảm thì hết trách nhiệm.”** | Hệ thống vẫn có thể tự thu hoặc lưu giá trị ngoài mục đích. | Phòng ngừa kỹ thuật và xử lý khi đã nhận. |

## 37. Tình huống thực hành

### Tình huống A — Search query được gửi cho analytics

Một học viên tìm “hỗ trợ tâm lý khi học” trong ô tìm kiếm. Hệ thống gửi toàn bộ chuỗi search query cùng ID ổn định tới dịch vụ analytics ngoài tổ chức.

**Câu hỏi:** Những điểm nào phải đánh giá?

**Gợi ý:** Mục đích dùng nội dung tìm kiếm, nhu cầu giữ nguyên chuỗi, điều kiện xử lý, người nhận, ID liên kết, retention và thông báo. Cân nhắc thống kê loại truy vấn hoặc chỉ số tổng hợp nếu đủ nhu cầu. Ngừng thu ngoài phạm vi và kiểm tra dữ liệu đã chuyển khi cần.

### Tình huống B — Ảnh chứng chỉ có EXIF vị trí

Học viên gửi ảnh chứng chỉ; backend tạo thumbnail nhưng giữ file gốc và metadata vị trí không phục vụ xác minh.

**Câu hỏi:** Cần đưa yêu cầu nào vào upload pipeline?

**Gợi ý:** Giới hạn mục đích, xử lý metadata không cần, quyền truy cập file gốc/thumbnail, kiểm soát công cụ scan, retention, log và điểm đến. Không cho rằng loại EXIF giải quyết toàn bộ thông tin người khác trong ảnh.

### Tình huống C — Lỗi API ghi cả body

Một API chỉ cần mã bài và trạng thái hoàn thành; khi client gửi thêm trường health_note, validation từ chối nhưng APM ghi nguyên JSON.

**Câu hỏi:** Điều gì vẫn chưa được kiểm soát?

**Gợi ý:** Dữ liệu ngoài hợp đồng đã được ghi vào observability. Cần xem middleware/APM, log pipeline, quyền, vendor, retention và xử lý dữ liệu đã nhận, cùng test lỗi.

### Tình huống D — Session replay trước submit

Trên trang hỗ trợ, học viên gõ thông tin riêng rồi xóa trước khi gửi. Replay vẫn ghi nội dung này.

**Câu hỏi:** Vì sao không thể dựa vào “người dùng chưa submit”?

**Gợi ý:** Replay thu trước submit. Cần mask/block đúng vùng, tắt replay khi cần, test DOM động và xem dữ liệu đã được vendor nhận.

### Tình huống E — Trường import dư

Trường liên kết gửi CSV đăng ký học viên. Ngoài mã lớp và email, tệp có ghi chú về tình trạng gia đình.

**Câu hỏi:** Tổ chức có thể cứ lưu vì nguồn đã gửi không?

**Gợi ý:** Không tự suy như vậy. Kiểm tra hợp đồng trường, mục đích, nghĩa vụ và nguồn; loại/quarantine dữ liệu dư theo chính sách, không ghi giá trị vào log và xử lý những bản sao đã tạo.

### Tình huống F — Chatbot lưu mọi cuộc hội thoại

Chatbot hỗ trợ bài học gửi full transcript và file đính kèm tới model vendor, đồng thời lưu vào kho huấn luyện nội bộ lâu dài.

**Câu hỏi:** Điều kiện nào cần xem trước khi thiết kế?

**Gợi ý:** Mục đích từng hoạt động, dữ liệu đầu vào và người thứ ba, quyền, vendor, lưu giữ, tái sử dụng để huấn luyện, dữ liệu suy diễn, thông báo, minimization, PIA/DPIA khi phù hợp.

### Tình huống G — URL chứa token

Một link tải bản sao dữ liệu có token dài hạn và email người dùng trong query string. Các URL được gửi vào log CDN.

**Câu hỏi:** Khắc phục ra sao?

**Gợi ý:** Không đặt email/bí mật không cần trong URL; kiểm soát token, scope, expiry, quyền, logging và điểm nhận. Nếu đã log, đánh giá rủi ro và xử lý dữ liệu đã ghi.

### Tình huống H — Phân tích tự động khi chưa có lựa chọn

Ứng dụng khởi động SDK tùy chọn trước khi truy xuất trạng thái consent trong bối cảnh mục đích đó đòi hỏi consent hợp lệ.

**Câu hỏi:** Sửa phần giao diện có đủ không?

**Gợi ý:** Không. Cần enforcement trước thu/chuyển ở client và server, xử lý trạng thái chưa biết, retry/job nền và test trên các phiên bản app.

### Tình huống I — Văn bản tự do trong bài tập

Giảng viên yêu cầu học viên kể chi tiết trải nghiệm cá nhân để đánh giá kỹ năng viết. Một số em cung cấp thông tin riêng tư hoặc về gia đình.

**Câu hỏi:** Có cách nào giảm rủi ro trước khi bài tập được thu?

**Gợi ý:** Xem mục đích sư phạm, phương án viết tình huống giả, hạn chế chủ đề nhạy cảm, thông tin cho người học, quyền truy cập/bên nhận, lưu giữ và bối cảnh trẻ em theo luật áp dụng.

### Tình huống J — Backup tái xuất hiện thông tin đã xử lý

Một bản ghi nhạy cảm ngoài phạm vi đã được xóa khỏi kho chính, nhưng sau phục hồi hệ thống lại đồng bộ bản ghi cũ sang warehouse.

**Câu hỏi:** Đường khắc phục còn thiếu gì?

**Gợi ý:** Replay/restore guard, trạng thái xóa/hạn chế, kiểm thử backup, lineage và kiểm tra consumer. Không chỉ xác nhận bản xóa ban đầu.

### Tình huống K — Nhà cung cấp APM bật capture body

Sau khi nâng version APM, cấu hình mới ghi nội dung request body ở một số endpoint hỗ trợ. Không có thay đổi code nghiệp vụ.

**Câu hỏi:** Có cần mở privacy review không?

**Gợi ý:** Có trigger thay đổi đường thu và người nhận. Kiểm tra cấu hình, payload, bản ghi đã tạo, bên nhận và risk response; không suy code sản phẩm không đổi thì dữ liệu không đổi.

### Tình huống L — Người dùng gửi giấy tờ vào hộp thư hỗ trợ chung

Một người muốn hỏi điều kiện cấp chứng chỉ, nhưng gửi ảnh giấy tờ đầy đủ tới mailbox hỗ trợ.

**Câu hỏi:** Đội hỗ trợ nên xử lý thế nào?

**Gợi ý:** Không phát tán ảnh để “nhờ tư vấn”, không tự dùng cho xác minh khác; phân loại mục đích, hướng dẫn kênh phù hợp và xử lý bản ghi/tệp đã nhận theo chính sách, lưu giữ hoặc nghĩa vụ áp dụng.

## 38. Câu hỏi tự kiểm tra

**Câu 1.** Xóa tên và email khỏi một sự kiện có chứng minh không còn dữ liệu cá nhân không?

*Gợi ý:* Không. Mã ổn định, thời gian, hành vi, metadata hoặc nguồn bổ trợ vẫn có thể giúp nhận diện/liên kết.

**Câu 2.** Người dùng chủ động nhập dữ liệu nhạy cảm vào ô hỗ trợ có làm tổ chức được tự do dùng nó để huấn luyện AI không?

*Gợi ý:* Không. Cần đánh giá mục đích, điều kiện, thông báo, người nhận, minimization và quyền riêng cho hoạt động đó.

**Câu 3.** Vì sao lọc dữ liệu trong warehouse chưa phải phòng ngừa tại nguồn?

*Gợi ý:* Dữ liệu có thể đã bị thu, truyền, log và nhận ở những hệ thống trước đó.

**Câu 4.** Một SDK session replay chỉ mask sau khi người dùng gửi form có đủ không?

*Gợi ý:* Chưa. Replay có thể ghi lúc người dùng gõ, sửa hoặc xóa trước submit.

**Câu 5.** Vì sao allowlist chưa đủ đối với một trường free text?

*Gợi ý:* Tên trường được phép nhưng giá trị có thể chứa thông tin ngoài mục đích và khó dự đoán.

**Câu 6.** Khi API validation từ chối một trường ngoài contract nhưng log nguyên giá trị, điều gì xảy ra?

*Gợi ý:* Dữ liệu vẫn được xử lý và lưu ở log. Phải kiểm tra cả error path/middleware.

**Câu 7.** Vì sao ảnh đã strip EXIF vẫn có thể nhạy cảm?

*Gợi ý:* Nội dung nhìn thấy, người khác trong ảnh, tên file hoặc thumbnail có thể tiết lộ thông tin.

**Câu 8.** Có phải mọi loại dữ liệu nhạy cảm được người dùng cung cấp đều phải xóa ngay lập tức?

*Gợi ý:* Không thể kết luận chung. Có thể có nhu cầu/điều kiện và nghĩa vụ giữ hợp lệ; cần phân loại, giới hạn và quyết định theo luật áp dụng.

**Câu 9.** Cần xét dữ liệu đã được chuyển tới vendor như thế nào khi phát hiện sai phạm vi?

*Gợi ý:* Xác định luồng, phạm vi và trách nhiệm, kiểm tra nghĩa vụ và kết quả xử lý với bên nhận; không suy rằng xóa local là đủ.

**Câu 10.** Vì sao phải test restore và retry?

*Gợi ý:* Dữ liệu đã xử lý xóa/hạn chế hoặc dữ liệu từng được gửi sai có thể xuất hiện lại khi replay/khôi phục.

**Câu 11.** Nếu mục đích phân tích tùy chọn cần consent, trạng thái chưa tải được có được mặc định là đồng ý không?

*Gợi ý:* Không tự suy đồng ý từ trạng thái không xác định. Cần quy tắc thực thi đã được đánh giá và kiểm thử.

**Câu 12.** Một bản PIA nói sẽ tắt log body. Có đủ để tuyên bố kiểm soát đã đạt chưa?

*Gợi ý:* Chưa. Cần cấu hình thật, kiểm thử đường bình thường/lỗi và bằng chứng sau triển khai.

## 39. Checklist kiểm soát trước phát hành

### 39.1. Thiết kế đầu vào và phạm vi dữ liệu

- [ ] Mục đích được mô tả rõ; mỗi trường, event và nguồn có lý do cần thiết.
- [ ] Đã xem dữ liệu nhạy cảm **theo bối cảnh và luật áp dụng**, không chỉ theo tên cột.
- [ ] Đã so sánh phương án không thu, thu ít hơn hoặc tính toán tại nguồn.
- [ ] Biểu mẫu không khuyến khích cung cấp thông tin riêng tư ngoài mục đích.
- [ ] Free text, tìm kiếm, chat và bài tập đã có kiểm soát thích hợp.
- [ ] Upload đã xem metadata, tên file, thumbnail, preview, index và bản sao.
- [ ] Không đặt bí mật xác thực hoặc thông tin nhạy cảm không cần vào URL.
- [ ] Nhóm trẻ em, dữ liệu người thứ ba và người đại diện được rà soát nếu liên quan.

### 39.2. Hệ thống, SDK và log

- [ ] API, event và schema có allowlist cùng owner/phạm vi mục đích.
- [ ] Trường ngoài hợp đồng không tự được lưu, phát event hoặc echo trong lỗi.
- [ ] Browser/mobile analytics không tự thu văn bản nhập ngoài mục đích.
- [ ] Session replay được giới hạn hoặc mask phù hợp cả trước submit.
- [ ] Crash reporter/APM/proxy không ghi body, header hoặc bí mật không cần.
- [ ] Queue, DLQ, CDC, warehouse, cache, index và backup được đưa vào data flow.
- [ ] AI/LLM chỉ nhận trường/tài liệu cần, hạn chế prompt logging, output và bên nhận.
- [ ] Vendor/SDK được kiểm tra payload, cấu hình, vùng xử lý, quyền và retention.
- [ ] Dev/staging/CI không nhận dữ liệu production ngoài điều kiện được đánh giá.
- [ ] Có cảnh báo khi schema, SDK hoặc consumer phát sinh trường/đường dữ liệu mới.

### 39.3. Quyền, minh bạch và vòng đời

- [ ] Notice và thông tin ngữ cảnh đúng với luồng xử lý thực tế.
- [ ] Consent/lựa chọn, khi áp dụng, được thực thi ở các điểm xử lý liên quan.
- [ ] Dữ liệu ngoài phạm vi không được giữ với lý do “dùng sau”.
- [ ] Có retention và cách xử lý dữ liệu nguồn, bản sao, log, file, vendor và dữ liệu suy diễn.
- [ ] Có khả năng xác định dữ liệu đúng chủ thể cho quyền tiếp cận, sửa, xóa hoặc hạn chế.
- [ ] Có xử lý riêng cho chứng cứ/ngoại lệ giữ theo quyết định phù hợp.
- [ ] Đã sàng lọc PIA/DPIA hoặc đánh giá rủi ro khi cần.
- [ ] Mọi điểm chờ phê duyệt được ghi đúng trạng thái, không coi là đã đạt.

### 39.4. Kiểm thử và vận hành

- [ ] Có kiểm thử canary **giả lập**, không dùng bí mật hoặc dữ liệu cá nhân thật.
- [ ] Test cả trước submit, lỗi validation, 5xx, crash, offline, retry và backfill.
- [ ] Test quyền truy cập chéo người dùng, export, cache và kết quả suy diễn.
- [ ] Đã thử thay đổi SDK, DOM/component hoặc cấu hình feature flag.
- [ ] Có phương án dừng thu/giảm tác động nếu phát hiện dữ liệu không mong muốn.
- [ ] Có runbook xác định nguồn, bản sao, bên nhận và đánh giá nghĩa vụ.
- [ ] Không copy giá trị nhạy cảm vào ticket/chat/alert trong quá trình điều tra.
- [ ] Có test xóa/hạn chế và restore không tái sinh dữ liệu ngoài phạm vi.
- [ ] Có owner, bằng chứng kiểm thử và lịch rà soát sau release.
- [ ] Việc đánh giá kết thúc dựa trên **hệ thống thực tế**, không chỉ trên checkbox tài liệu.

## 40. Tổng kết

**Không ghi nhận dữ liệu nhạy cảm ngoài ý muốn** là nguyên tắc thiết kế và vận hành: **chỉ thu, nhận, tạo, truyền và lưu những dữ liệu thực sự cần cho mục đích đã được đánh giá**, đồng thời ngăn các đường thu ngầm qua form tự do, URL, upload, SDK, session replay, crash/APM, log, queue, AI, bên thứ ba và môi trường thử nghiệm.

Khi dữ liệu không cần thiết đã đi vào hệ thống, cần **xác định phạm vi, hạn chế lan truyền, đánh giá tác động, xử lý theo quyết định và kiểm chứng trên mọi bản sao/bên nhận liên quan**. Một thao tác lọc ở warehouse, che giá trị ở giao diện hoặc xóa ở database chính không tự chứng minh đã khắc phục toàn bộ.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, đây là phần thực hành trực tiếp của **Privacy by Design và data minimization** trong suốt vòng đời dữ liệu cá nhân: **xác định mục đích trước khi thu, giảm thu trước khi bảo vệ, minh bạch với người dùng, giới hạn chia sẻ/lưu giữ, hỗ trợ quyền chủ thể và đánh giá rủi ro khi hệ thống thay đổi**.

**Kết luận:** Điều đáng tin cậy không phải tuyên bố “chúng tôi không thu dữ liệu nhạy cảm ngoài ý muốn”, mà là **thiết kế có thể giải thích, kiểm soát tại điểm thu, kiểm thử được các đường đi không mong muốn và có bằng chứng xử lý đúng khi sai sót xảy ra**.
