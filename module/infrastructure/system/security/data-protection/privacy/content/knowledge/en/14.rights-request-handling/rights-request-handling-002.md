# Xác minh danh tính người yêu cầu

Trong chương **Tiếp nhận và xử lý yêu cầu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, xác minh danh tính người yêu cầu là một điểm kiểm soát quan trọng: tổ chức cần hỗ trợ chủ thể dữ liệu thực hiện quyền của mình nhưng **không được cung cấp, sửa, xóa hoặc chuyển dữ liệu cá nhân của một người chỉ vì người gửi yêu cầu biết tên, email hay một vài thông tin về người đó**.

Ví dụ, một nền tảng học tập nhận được email: “Tôi đã mất quyền truy cập tài khoản, hãy gửi cho tôi lịch sử học và điểm số của tài khoản này.” Nếu gửi ngay dữ liệu về địa chỉ người gửi thì có nguy cơ làm lộ thông tin cho kẻ mạo danh. Nhưng nếu bắt mọi người gửi ảnh giấy tờ tùy thân, ảnh chân dung và địa chỉ cư trú chỉ để hỏi cách nền tảng sử dụng dữ liệu, tổ chức lại tạo ra **hoạt động thu thập dữ liệu mới không tương xứng**. Cả hai cách đều có vấn đề.

Giải pháp là **xác minh theo rủi ro, đúng mục đích, đúng đối tượng, đúng phạm vi và có thể kiểm chứng**. Hệ thống phải phân biệt người yêu cầu là ai, họ có thẩm quyền yêu cầu điều gì, mức tin cậy của kênh hiện có ra sao, phản hồi hoặc thao tác dự kiến có thể gây hậu quả gì, và cần thêm bằng chứng đến mức nào.

Bài học kết nối việc xác minh với toàn bộ vòng đời dữ liệu cá nhân của module **SECURITY_DATA_PROTECTION_PRIVACY**: xác định mục đích, giảm thu thập, thông báo minh bạch, lựa chọn/consent, quyền chủ thể dữ liệu, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư theo **Privacy by Design**.

> **Nguyên tắc thực hành:** Xác minh đủ để tránh đáp ứng nhầm người, nhưng không thu thập bằng chứng nhiều hơn mức cần thiết. Xác minh **danh tính** và xác minh **thẩm quyền** là hai việc riêng. Các bước xác minh, thời hạn, ngoại lệ và quyền yêu cầu bổ sung thông tin phải tuân theo luật áp dụng và quy trình đã được phê duyệt; không có một cách xác minh phù hợp cho mọi yêu cầu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của xác minh danh tính trong việc xử lý yêu cầu thực hiện quyền của chủ thể dữ liệu (data subject rights request).
2. Phân biệt **nhận diện (identification)**, **xác thực (authentication)**, **xác minh danh tính (identity verification)** và **xác minh thẩm quyền đại diện (authorization)**.
3. Lựa chọn mức xác minh tương xứng với loại yêu cầu, độ nhạy cảm của dữ liệu, rủi ro mạo danh và mức đảm bảo đã có.
4. Hiểu vì sao **email, số điện thoại, mã học viên, giấy tờ và phiên đăng nhập** đều có giới hạn trong việc chứng minh đúng người.
5. Thiết kế quy trình cho người dùng đang đăng nhập, người đã mất quyền truy cập, người chưa có tài khoản, người đại diện, trẻ em và những tình huống có dấu hiệu gian lận.
6. Áp dụng nguyên tắc tối thiểu hóa trong việc **thu, sử dụng, lưu giữ và xóa bằng chứng xác minh**.
7. Kiểm soát kênh trả dữ liệu và thao tác thay đổi quyền sau xác minh, tránh gửi nhầm hoặc dùng bằng chứng sai phạm vi.
8. Lập mô hình trạng thái, bảng quyết định, log kiểm toán tối thiểu, quy trình xử lý ngoại lệ và các tình huống kiểm thử.
9. Phân biệt yêu cầu xác minh bổ sung hợp lý với việc dựng rào cản không cần thiết đối với quyền của cá nhân.

## 2. Vì sao xác minh danh tính là một bước bắt buộc phải xem xét?

Một yêu cầu về dữ liệu có thể dẫn tới nhiều hành động: giải thích cách xử lý, xuất dữ liệu cá nhân, sửa thông tin, xóa bản ghi, hạn chế xử lý, thay đổi lựa chọn, hoặc chuyển dữ liệu đến địa chỉ mới. Mỗi hành động có **mức hậu quả khác nhau**.

### 2.1. Hai rủi ro đối nghịch

**Rủi ro xác minh không đủ:**

- Kẻ mạo danh biết email và mã học viên yêu cầu nhận toàn bộ lịch sử điểm.
- Người khác trong gia đình dùng chung thiết bị tự nhận là chủ tài khoản.
- Kẻ tấn công chiếm quyền hộp thư yêu cầu đổi địa chỉ nhận bản xuất dữ liệu.
- Nhân viên hỗ trợ nhầm hai người có cùng họ tên.
- Một người được phép xem tiến độ lớp A lại yêu cầu dữ liệu của lớp B.
- Một hồ sơ có nhiều tài khoản trùng email bị ghép sai, dẫn tới gửi nhầm dữ liệu.

**Rủi ro xác minh quá mức:**

- Hỏi ảnh giấy tờ tùy thân cho một câu hỏi chung về chính sách.
- Đòi địa chỉ nhà, số giấy tờ, ảnh khuôn mặt để tắt bản tin tiếp thị trong phiên đăng nhập đã đủ tin cậy.
- Giữ bản sao giấy tờ vô thời hạn dù không còn mục đích.
- Buộc người dùng tải một ứng dụng hoặc sử dụng thiết bị mà họ không thể tiếp cận.
- Dùng tiêu chí xác minh phức tạp để ngầm gây khó cho yêu cầu xóa hoặc truy cập.

Mục tiêu không phải **xác minh càng nhiều càng tốt**, mà là **đạt mức tin cậy đủ cho thao tác dự kiến với ít dữ liệu và ít cản trở hợp lý nhất**.

### 2.2. Xác minh bảo vệ cả quyền và tính bảo mật

Nếu trả dữ liệu cho sai người, tổ chức có thể làm lộ dữ liệu cá nhân, ảnh hưởng **tính bí mật**. Nếu sửa hoặc xóa theo yêu cầu mạo danh, tổ chức có thể phá vỡ **tính toàn vẹn** và khả năng phục hồi. Nếu xác minh quá khó, người dùng có thể không thực hiện được quyền, ảnh hưởng **khả năng tiếp cận và quyền kiểm soát**.

Vì thế, xác minh cần được thiết kế như một bước của quy trình quyền riêng tư và an toàn thông tin, không phải chỉ là một màn hình kiểm tra giấy tờ.

## 3. Bốn khái niệm cần phân biệt

| Khái niệm | Câu hỏi | Ví dụ | Điều chưa được chứng minh |
| --- | --- | --- | --- |
| **Nhận diện (identification)** | Yêu cầu liên quan đến người hoặc tài khoản nào? | Người gửi cung cấp mã học viên và địa chỉ email. | Chưa chứng minh họ thực sự là chủ thể dữ liệu. |
| **Xác thực (authentication)** | Người thao tác đã chứng minh kiểm soát một thông tin xác thực hoặc phiên hợp lệ chưa? | Đăng nhập bằng mật khẩu và yếu tố bổ sung. | Chưa chứng minh họ có quyền đối với mọi tài khoản/dữ liệu khác. |
| **Xác minh danh tính (identity verification)** | Có đủ bằng chứng tin cậy để gắn người yêu cầu với chủ thể dữ liệu liên quan không? | Xác minh thông qua phiên đã kiểm tra cùng thuộc tính đáng tin cậy. | Chưa nhất thiết chứng minh thẩm quyền thay người khác. |
| **Xác minh thẩm quyền (authorization)** | Người đã được nhận diện/xác thực có quyền đưa ra yêu cầu này trong phạm vi nào? | Phụ huynh hoặc người được ủy quyền được xác minh quyền hợp lệ. | Không có nghĩa được truy cập mọi dữ liệu hoặc mọi mục đích. |

Một phiên đăng nhập đã xác thực có thể là **bằng chứng mạnh trong một số tình huống**, nhưng không tự động đủ cho mọi thao tác nhạy cảm; cần xét dấu hiệu chiếm tài khoản, thay đổi thông tin liên hệ, thời điểm đăng nhập và mức rủi ro.

Một tấm ảnh giấy tờ tùy thân cũng **không tự chứng minh** người gửi email là chủ thể hoặc người đó có quyền thay chủ thể thực hiện yêu cầu. Việc xác minh tính xác thực của giấy tờ, mối liên hệ với người thao tác và tính cần thiết của việc thu thập là những câu hỏi khác nhau.

### 3.1. Xác minh người, tài khoản và bộ dữ liệu

Ba thực thể này có thể không trùng nhau:

- **Người**: cá nhân được dữ liệu đề cập.
- **Tài khoản**: thông tin đăng nhập và hồ sơ trong một sản phẩm.
- **Bộ dữ liệu**: dữ liệu từ nhiều nguồn, hệ thống và mục đích, có thể được liên kết với cá nhân.

Một người có thể có hai tài khoản, một tài khoản có thể được quản trị bởi người đại diện, và một bộ dữ liệu có thể chứa thông tin về nhiều người. **Không gộp dữ liệu chỉ vì trùng tên hoặc email**, và không gửi bản xuất của toàn bộ nhóm nếu người yêu cầu chỉ có thẩm quyền với bản ghi của mình.

## 4. Xác định yêu cầu trước khi chọn cách xác minh

Không phải mọi tương tác với trung tâm quyền riêng tư đều cần xác minh danh tính cá nhân.

### 4.1. Phân nhóm yêu cầu

| Loại yêu cầu | Ví dụ | Định hướng xác minh |
| --- | --- | --- |
| **Hỏi thông tin công khai** | “Các bạn giữ log bao lâu?” | Thông thường có thể trả lời từ nội dung đã kiểm chứng mà không cần thu giấy tờ người hỏi. |
| **Hỏi về cách hoạt động chung** | “Có dùng dữ liệu học để cá nhân hóa quảng cáo không?” | Trả lời chính sách thực tế, không tiết lộ hồ sơ cụ thể; chỉ xác minh nếu cần cung cấp dữ liệu gắn với người. |
| **Xem thông tin cơ bản của chính tài khoản** | “Tài khoản tôi lưu email nào?” | Có thể sử dụng phiên đăng nhập đáng tin cậy, kiểm tra mức rủi ro và phạm vi. |
| **Xuất hồ sơ cá nhân chi tiết** | “Gửi toàn bộ tiến độ, điểm, lịch sử hỗ trợ.” | Cần mức tin cậy tương xứng và kênh nhận an toàn; xem lại nếu có dữ liệu nhạy cảm hoặc dấu hiệu gian lận. |
| **Đính chính dữ liệu** | “Sửa một điểm hoàn thành bị sai.” | Kiểm tra đúng người và bằng chứng nghiệp vụ cho nội dung cần sửa. |
| **Xóa hoặc thay đổi dữ liệu khó phục hồi** | “Xóa toàn bộ hồ sơ và chứng chỉ.” | Đánh giá thẩm quyền và tác động; có thể cần bước xác nhận tăng cường phù hợp. |
| **Thay đổi đầu mối nhận dữ liệu** | “Gửi bản xuất sang email mới.” | Đánh giá rủi ro chuyển hướng dữ liệu; không tin địa chỉ mới chỉ vì nó nằm trong email yêu cầu. |
| **Yêu cầu thay người khác** | “Tôi là người giám hộ, gửi lịch sử của trẻ.” | Xác minh cả danh tính người gửi và căn cứ đại diện đúng phạm vi. |

Đây là **bảng định hướng kỹ thuật**, không phải khẳng định mức xác minh bắt buộc trong mọi khu vực pháp lý. Tổ chức cần có quy tắc đã được đánh giá và linh hoạt khi bằng chứng khác đủ tin cậy.

### 4.2. Không xác minh cao hơn cần thiết để trả lời thông tin chung

Nếu câu hỏi có thể được trả lời bằng thông báo quyền riêng tư và mô tả công khai đã kiểm chứng, không nên đòi người hỏi đăng nhập hoặc tải giấy tờ. Cần phân biệt **hỗ trợ đọc thông tin** và **tiết lộ dữ liệu cá nhân của một tài khoản**.

### 4.3. Phân loại yêu cầu mơ hồ

Một câu “Hãy cho tôi biết các bạn có thông tin gì về tôi” có thể là **yêu cầu tiếp cận dữ liệu cá nhân**. Không nên trả lời tự động bằng một link chung rồi đóng yêu cầu nếu nội dung cho thấy người dùng muốn thông tin cụ thể. Có thể hỏi một câu làm rõ phù hợp, song không dùng việc làm rõ để cố ý trì hoãn thực hiện quyền.

## 5. Xác minh theo rủi ro (risk-based verification)

Mức xác minh cần xét **hậu quả nếu đáp ứng nhầm người**, độ nhạy cảm của dữ liệu, mức tin cậy của bằng chứng hiện có và những dấu hiệu bất thường.

### 5.1. Những yếu tố rủi ro

1. **Loại dữ liệu:** tiến độ học cơ bản, thông tin hỗ trợ riêng tư, dữ liệu trẻ em, sức khỏe hoặc dữ liệu nhạy cảm theo luật áp dụng.
2. **Khối lượng và khả năng liên kết:** một trường đơn lẻ hay toàn bộ dữ liệu nhiều năm, gồm dữ liệu suy diễn và bên thứ ba.
3. **Hành động được yêu cầu:** xem, xuất, sửa, xóa, thay đổi điểm liên hệ, chuyển dữ liệu sang người nhận mới.
4. **Tính đảo ngược:** một việc dễ sửa hay một thao tác ảnh hưởng chứng chỉ, quyền lợi, lịch sử không thể phục hồi ngay.
5. **Kênh và ngữ cảnh:** trong phiên đăng nhập, email chưa xác thực, cuộc gọi, tài khoản vừa khôi phục hoặc thiết bị có dấu hiệu bất thường.
6. **Lịch sử và tính nhất quán:** dữ liệu yêu cầu có khớp hồ sơ không, tài khoản gần đây có bị thay email hoặc reset mật khẩu không.
7. **Đại diện và phạm vi quyền:** người yêu cầu thay người khác, giấy ủy quyền có hiệu lực ở thời điểm và hoạt động liên quan không.
8. **Khả năng tiếp cận:** người dùng mất quyền truy cập, không có điện thoại, thiết bị cũ hỏng hoặc cần cách xác minh thay thế.

### 5.2. Ma trận mức bảo đảm minh họa

| Tình huống | Rủi ro tiết lộ/thao tác | Hướng xử lý tham khảo |
| --- | --- | --- |
| Hỏi bản thông báo công khai | Thấp | Không yêu cầu danh tính nếu không cần dữ liệu cá nhân cụ thể. |
| Xem dữ liệu tài khoản trong phiên hợp lệ | Phụ thuộc dữ liệu và ngữ cảnh | Có thể dùng xác thực hiện có và kiểm tra phạm vi quyền. |
| Tải bản xuất toàn bộ lịch sử học | Cao hơn do khối lượng và khả năng tái sử dụng | Kiểm tra trạng thái phiên, kênh nhận, nguy cơ chiếm tài khoản; có thể cần xác nhận tăng cường. |
| Thay email nhận bản xuất sau khi mất tài khoản | Cao do thay điểm đến | Cần quy trình khôi phục và xác minh độc lập phù hợp. |
| Người khác yêu cầu dữ liệu trẻ em | Có thêm rủi ro về thẩm quyền | Xác minh người đại diện và phạm vi quyền theo luật/bối cảnh. |
| Yêu cầu xóa chứng chỉ và dữ liệu khó khôi phục | Cao về tính toàn vẹn | Kiểm tra danh tính, thẩm quyền, nghĩa vụ giữ và xác nhận tác động phù hợp. |
| Có dấu hiệu gian lận hoặc kiểm soát tài khoản bất thường | Cao/không chắc chắn | Tạm dừng hành động tiết lộ hoặc phá hủy, chuyển đánh giá an toàn, không mặc định từ chối mọi quyền. |

Không nên coi các mức trong bảng là ngưỡng pháp lý phổ quát. **“Cao” không có nghĩa phải luôn yêu cầu bản chụp căn cước**; có thể dùng xác thực tăng cường, kênh đáng tin cậy đã có, quy trình khôi phục hoặc bằng chứng thích hợp khác.

### 5.3. Quy tắc “không có dữ liệu thì không có bước xác minh dư”

Nếu bước tiếp theo chỉ cung cấp tài liệu công khai, có thể bỏ qua xác minh cá nhân. Nếu bước tiếp theo là xuất dữ liệu gắn với người, mức đảm bảo phải được xác định **trước khi tiết lộ**, không dựa vào hy vọng rằng người gửi email là đúng người.

## 6. Phương pháp và bằng chứng xác minh

Không có phương pháp hoàn hảo. Mỗi phương pháp chứng minh một điều nhất định và có giới hạn; cần phối hợp theo tình huống.

### 6.1. Phiên đăng nhập đã xác thực

Ưu điểm:

- Sử dụng cơ chế định danh tài khoản sẵn có, không cần thu thêm giấy tờ trong nhiều trường hợp.
- Có thể liên kết yêu cầu với định danh nội bộ, hoạt động và quyền cụ thể.
- Có thể áp dụng xác thực lại hoặc bước tăng cường cho hành động nhạy cảm.

Giới hạn:

- Tài khoản có thể bị chiếm quyền hoặc sử dụng chung.
- Phiên đăng nhập cũ không đủ tin cậy nếu có thay đổi yếu tố xác thực mới xảy ra.
- Một tài khoản được người quản trị tạo hộ không đồng nghĩa người đăng nhập là chủ thể của toàn bộ dữ liệu.
- Phiên đăng nhập không cấp quyền đối với tài khoản khác.

**Thực hành tốt:** dùng xác thực hiện có khi tương xứng; yêu cầu xác thực lại chỉ khi có cơ sở rủi ro hoặc điều kiện phù hợp, và kiểm tra cả **quyền trên tài nguyên**.

### 6.2. Xác minh qua email

Một liên kết hoặc mã gửi đến địa chỉ email đã xác minh có thể giúp xác nhận **người thao tác kiểm soát hộp thư đó tại thời điểm xác minh**.

Nhưng email không tự chứng minh:

- Người kiểm soát hộp thư chính là chủ thể dữ liệu.
- Hộp thư chưa bị chiếm đoạt hoặc chuyển tiếp tự động.
- Địa chỉ email không được dùng chung.
- Người gửi có quyền với mọi dữ liệu gắn với địa chỉ đó.
- Địa chỉ email mới tự khai là kênh an toàn để nhận dữ liệu nhạy cảm.

Không nên gửi **bản xuất đầy đủ** ngay trong email chỉ vì người gửi điền đúng địa chỉ trong biểu mẫu. Kiểm tra và lựa chọn kênh giao dữ liệu cần là bước riêng.

### 6.3. Xác minh qua điện thoại hoặc SMS

Kiểm soát số điện thoại có thể là một tín hiệu, nhưng phải xét rủi ro **SIM swap, số dùng chung, số đã tái cấp, thiết bị bị mất** và việc một số người không có khả năng dùng SMS. Đây không phải lựa chọn mặc định cho mọi người.

### 6.4. Yếu tố xác thực bổ sung

Xác thực đa yếu tố (MFA) hoặc bước xác thực lại có thể tăng mức tin cậy trong một số tình huống. Tuy nhiên:

- Không dùng yếu tố mà tổ chức chưa xác minh hoặc vừa bị kẻ tấn công thay thế để cấp bản xuất ngay lập tức.
- Cần cơ chế khôi phục khi người dùng mất thiết bị.
- Không yêu cầu người dùng cung cấp mã OTP hoặc mật khẩu cho nhân viên hỗ trợ.
- Phải kiểm soát phiên, thời hạn và chống phát lại phù hợp.

### 6.5. Giấy tờ hoặc bằng chứng pháp lý

Đôi khi có trường hợp cần kiểm tra giấy tờ nhận diện hoặc chứng cứ thẩm quyền theo luật, hợp đồng và mức rủi ro. Nếu dùng:

1. Ghi lý do **vì sao bằng chứng nhẹ hơn chưa đủ**.
2. Chỉ yêu cầu những trường/thành phần cần thiết, cho phép che bớt thông tin không liên quan khi phù hợp.
3. Sử dụng kênh nộp an toàn và quyền truy cập giới hạn.
4. Không mặc định rằng ảnh chụp giấy tờ chứng minh người gửi chính là người trong ảnh.
5. Tránh dùng công cụ nhận dạng sinh trắc học mới nếu chưa đánh giá mục đích, cơ sở, tác động và phương án ít xâm lấn.
6. Có lịch xóa hoặc hạn chế giữ bằng chứng sau khi hoàn thành mục đích và các nghĩa vụ liên quan.

Cách làm “yêu cầu mọi người gửi hai mặt giấy tờ tùy thân” có thể **không tương xứng**, đặc biệt với yêu cầu chỉ liên quan thông tin công khai hoặc tài khoản đã được xác thực đủ tin cậy.

### 6.6. Câu hỏi tri thức cá nhân (knowledge-based questions)

Hỏi ngày sinh, tên trường, số điện thoại hoặc khóa học đã tham gia **không đủ đáng tin trong nhiều bối cảnh** vì thông tin có thể đã công khai, bị rò rỉ hoặc người quen biết được. Hỏi lịch sử học chi tiết còn có thể làm tăng tiết lộ dữ liệu và gây khó cho người dùng.

Nên hạn chế coi những câu hỏi dễ đoán như **bằng chứng duy nhất** cho một hành động nhạy cảm; đánh giá phương án xác thực hiện đại và ít xâm lấn hơn.

## 7. Xác minh thẩm quyền của người yêu cầu thay người khác

**Danh tính hợp lệ không tự động tạo thẩm quyền hợp lệ.** Đây là sai sót đặc biệt nguy hiểm khi yêu cầu đến từ phụ huynh, người giám hộ, người được ủy quyền, người quản lý lớp hoặc tổ chức tuyển dụng.

### 7.1. Các câu hỏi bắt buộc phải đặt

- Người gửi thực sự là ai?
- Người gửi yêu cầu thay **chủ thể dữ liệu nào**?
- Họ dựa trên **quan hệ hoặc văn bản thẩm quyền nào**, có được công nhận trong bối cảnh này không?
- Thẩm quyền có áp dụng **đúng loại yêu cầu**: xem, đính chính, xóa, chia sẻ hoặc nhận bản sao?
- Thẩm quyền có còn hiệu lực tại thời điểm xử lý không?
- Có giới hạn theo **loại dữ liệu, khóa học, thời gian hoặc hệ thống** không?
- Có xung đột quyền lợi hoặc dấu hiệu yêu cầu gây bất lợi cho chủ thể không?
- Có cần liên hệ hoặc kiểm tra với chủ thể dữ liệu theo luật/bối cảnh áp dụng không?

### 7.2. Phụ huynh và người giám hộ

Một phụ huynh có thể có quyền đại diện trong điều kiện pháp luật và hoàn cảnh cụ thể. Tuy nhiên:

- Việc đã thanh toán học phí không tự chứng minh quyền xem mọi dữ liệu cá nhân của trẻ.
- Việc nắm email và mật khẩu của người học không phải bằng chứng thẩm quyền pháp lý.
- Tuổi, năng lực, loại thông tin và lợi ích của trẻ có thể ảnh hưởng phạm vi đại diện.
- Dữ liệu tư vấn hoặc thông tin nhạy cảm cần được xem xét thận trọng.
- Không tự đặt một ngưỡng tuổi chung đúng cho mọi quốc gia.

Thiết kế phải tách **xác minh danh tính của người gửi** khỏi **xác minh thẩm quyền đại diện**, đồng thời cung cấp giải thích dễ hiểu và kênh hỗ trợ phù hợp.

### 7.3. Người được ủy quyền

Một giấy ủy quyền hoặc cơ chế đại diện phải được đánh giá về tính xác thực, phạm vi và hiệu lực. Ví dụ người được ủy quyền **xin bản sao chứng chỉ** không tự có quyền yêu cầu xóa hồ sơ, đổi email hoặc gửi dữ liệu cho một đối tác quảng cáo.

Không lưu trữ giấy ủy quyền vượt nhu cầu; cần bảo vệ bằng chứng và xem xét thu hồi/thay đổi thẩm quyền.

### 7.4. Người quản trị và nhân viên nội bộ

Nhân viên hỗ trợ có quyền xem một phần tài khoản để giải quyết yêu cầu không có nghĩa nhân viên **được nhân danh người dùng khởi tạo mọi yêu cầu xóa hoặc xuất dữ liệu**. Tương tự, giảng viên có quyền xem kết quả lớp mình không được mặc nhiên xuất toàn bộ dữ liệu của lớp khác.

Hệ thống cần phân biệt:

- Quyền xử lý yêu cầu (case handling).
- Quyền xem dữ liệu nguồn cần thiết.
- Quyền phê duyệt hành động nhạy cảm.
- Quyền thực hiện thao tác trên dữ liệu.
- Quyền nhận dữ liệu sau khi hoàn thành.

## 8. Các tình huống kênh liên hệ đặc biệt

### 8.1. Người dùng đã mất quyền truy cập tài khoản

Đây không phải bằng chứng rằng người gửi không có quyền; cũng không phải lý do để **bỏ qua xác minh**.

Hướng xử lý:

1. Xác định tài khoản được yêu cầu qua thông tin tối thiểu.
2. Dùng quy trình khôi phục được phê duyệt, kiểm tra dấu hiệu đổi email/thiết bị.
3. Tránh tiết lộ quá sớm rằng một người cụ thể có tài khoản hoặc kết quả nhạy cảm nếu bối cảnh yêu cầu hạn chế.
4. Cung cấp phương án thay thế cho người mất thiết bị hoặc không còn dùng số điện thoại cũ.
5. Sau khi đủ tin cậy, tách việc khôi phục tài khoản và việc thực hiện quyền theo phạm vi.
6. Chọn kênh giao dữ liệu an toàn; không mặc định email vừa cung cấp là kênh tin cậy.

### 8.2. Người chưa từng có tài khoản

Một người có thể là chủ thể dữ liệu dù chưa tạo tài khoản: dữ liệu từ trường liên kết, biểu mẫu sự kiện, danh sách đối tác hoặc tài liệu hỗ trợ có thể liên quan đến họ.

Không được trả lời “không có tài khoản nên không có quyền”. Cần xác định loại dữ liệu, nguồn, tổ chức chịu trách nhiệm và **cách xác minh phù hợp với dữ liệu không gắn tài khoản**, tránh thu thêm hồ sơ chỉ để tra cứu.

### 8.3. Tài khoản bị vô hiệu hóa hoặc đã xóa

Dữ liệu có thể vẫn còn trong hồ sơ giao dịch, báo cáo, sao lưu hoặc các luồng giữ hợp lệ. Cần đánh giá yêu cầu theo **dữ liệu thực sự đang được xử lý** chứ không chỉ theo trạng thái tài khoản đăng nhập.

Nếu không còn thông tin để xác định người một cách đáng tin cậy, phải xử lý theo quy định và giới hạn thực tế; không suy diễn hoặc cố thu thập thêm quá mức.

### 8.4. Tài khoản dùng chung hoặc tổ chức tạo hộ

Không nên trả lại dữ liệu của tất cả người sử dụng cùng tài khoản khi chỉ có một người xác thực. Cần xác định quan hệ giữa cá nhân, định danh và bộ dữ liệu; nếu không thể phân tách an toàn, chuyển đánh giá chuyên môn và giải thích phù hợp.

### 8.5. Yêu cầu từ người có nhu cầu tiếp cận đặc biệt

Người không thể dùng SMS, người khiếm thị, người không có smartphone hoặc ở khu vực không có kết nối ổn định cần **phương án xác minh thay thế hợp lý**. Một cơ chế an toàn nhưng chỉ dùng được với một nhóm người có thể tạo rào cản không cần thiết đối với quyền.

### 8.6. Yêu cầu có dấu hiệu mạo danh hoặc lừa đảo

Ví dụ một người gửi email giả tên giám đốc trường, đòi bản xuất toàn bộ hồ sơ trước một thời hạn ngắn và gây áp lực không qua quy trình.

Cần tạm ngừng hành động nhạy cảm khi chưa đủ căn cứ, dùng kênh xác minh độc lập và báo nhóm liên quan theo quy trình. Không nên tiết lộ dữ liệu trong lúc “hỏi lại” qua chính địa chỉ khả nghi. Đồng thời không tự xem mọi yêu cầu bất thường là gian lận đã được chứng minh.

## 9. Quy trình xác minh trong luồng xử lý yêu cầu

Một quy trình rõ ràng giúp nhân viên không tự tạo điều kiện tùy tiện cho từng trường hợp.

### Bước 1 — Ghi nhận và phân loại yêu cầu

Tạo mã vụ việc, kênh nhận và loại quyền có thể liên quan. Đọc nội dung để biết yêu cầu công khai, dữ liệu cá nhân, xuất bản sao, đính chính, xóa hay thay người khác.

Không thu bản sao giấy tờ ngay ở bước tiếp nhận mặc định.

### Bước 2 — Xác định dữ liệu và hành động có thể phát sinh

Tìm nhóm dữ liệu, hệ thống nguồn, bên nhận và mức tác động. Dựa trên đó phân loại rủi ro tiết lộ, thay đổi dữ liệu, khả năng đảo ngược và tình huống thẩm quyền.

### Bước 3 — Kiểm tra mức tin cậy đã có

Người dùng có phiên đăng nhập đáng tin, một phương thức xác thực mạnh đã thiết lập hoặc kênh phù hợp khác không? Có dấu hiệu bất thường không? **Dùng bằng chứng sẵn có khi đủ**, tránh hỏi lại thông tin không cần.

### Bước 4 — Xác định liệu có cần bước bổ sung

Nếu có rủi ro không được giải quyết, chọn phương pháp **ít xâm lấn nhất có thể cung cấp mức đảm bảo phù hợp**. Giải thích rõ mục đích yêu cầu thêm, kênh gửi, cách sử dụng và phương án thay thế.

### Bước 5 — Xác minh thẩm quyền và phạm vi

Nếu người gửi đại diện cho người khác, kiểm tra quan hệ, chứng cứ, hiệu lực và giới hạn; không gộp quyền quản lý tài khoản với quyền nhận dữ liệu cá nhân.

### Bước 6 — Ghi kết quả và quyết định có kiểm soát

Ghi trạng thái xác minh, mức đảm bảo, phương pháp, tham chiếu bằng chứng và người kiểm tra nếu cần. Không lưu bí mật xác thực, mã OTP, mật khẩu hoặc ảnh giấy tờ đầy đủ trong log mở rộng.

### Bước 7 — Tạo phản hồi hoặc thao tác trên dữ liệu đúng phạm vi

Sau khi đủ điều kiện, hệ thống vẫn phải kiểm tra **quyền đối với từng tài nguyên**, dữ liệu người thứ ba, các nghĩa vụ giữ và ngoại lệ của quyền yêu cầu. Xác minh danh tính không thay thế việc đánh giá phạm vi quyền.

### Bước 8 — Xác nhận điểm đến, bàn giao và đóng vụ việc

Trước khi xuất dữ liệu hoặc tác động không thể đảo ngược, xác nhận đúng người nhận, kênh an toàn, thời hạn truy cập và biện pháp phòng sai sót. Đóng yêu cầu khi kết quả thực tế được kiểm tra; lưu chứng cứ tối thiểu và xử lý xóa theo lịch phù hợp.

~~~mermaid
flowchart TD
    A["Tiếp nhận yêu cầu quyền"] --> B["Phân loại: thông tin chung hay dữ liệu cá nhân?"]
    B --> C{"Có tiết lộ/thay đổi dữ liệu cá nhân?"}
    C -->|"Không"| D["Trả thông tin công khai đã xác minh"]
    C -->|"Có"| E["Đánh giá rủi ro và bằng chứng sẵn có"]
    E --> F{"Đủ đảm bảo danh tính?"}
    F -->|"Chưa"| G["Yêu cầu xác minh bổ sung tương xứng"]
    G --> H{"Xác minh thành công?"}
    H -->|"Không / chưa rõ"| I["Giữ hành động nhạy cảm, làm rõ hoặc chuyển đánh giá"]
    I --> E
    H -->|"Có"| J["Kiểm tra thẩm quyền và phạm vi"]
    F -->|"Có"| J
    J --> K{"Người gửi có thẩm quyền cho thao tác này?"}
    K -->|"Chưa"| I
    K -->|"Có"| L["Đánh giá quyền, ngoại lệ và dữ liệu người khác"]
    L --> M["Tạo kết quả đúng phạm vi và kiểm tra kênh giao"]
    M --> N["Phản hồi / thực thi / xác minh kết quả"]
    N --> O["Lưu chứng cứ tối thiểu, đóng và giám sát"]
~~~

Sơ đồ là khung vận hành. Các quyết định về quyền, ngoại lệ, mốc thời hạn, cách làm rõ và xử lý khi không xác minh được phải được xây theo quy định áp dụng, không tự suy từ các nhánh kỹ thuật.

## 10. Xác minh tối thiểu theo Privacy by Design

Quy trình xác minh tạo ra **dữ liệu cá nhân mới**: log phiên, địa chỉ liên hệ, câu trả lời, bằng chứng thẩm quyền, thời gian và quyết định của nhân viên. Tất cả đều cần mục đích và lịch giữ.

### 10.1. Thu đúng mức

Nên ưu tiên:

- Phiên đăng nhập đã được xác thực nếu phù hợp.
- Định danh nội bộ đã có thay vì thu thêm số giấy tờ.
- Xác thực lại bằng phương thức đã đăng ký nếu mức rủi ro đòi hỏi.
- Xác minh thẩm quyền từ cơ chế có thể kiểm tra mà không cần lưu toàn bộ hồ sơ.
- Chỉ yêu cầu bằng chứng bổ sung khi đã chỉ ra lý do phương thức nhẹ hơn chưa đủ.

**Không nên yêu cầu tải bản chụp giấy tờ qua email cá nhân của nhân viên**, để tài liệu nằm rải rác trên máy và hộp thư.

### 10.2. Che bớt thông tin không cần

Nếu phải thu một tài liệu, cân nhắc cho phép người gửi **che những thuộc tính không phục vụ xác minh** khi phù hợp, hoặc cung cấp cách xác nhận thẩm quyền mà không lưu toàn bộ tài liệu. Cần xác định những trường nào thực sự quan trọng và cách kiểm tra không làm sai mục đích.

### 10.3. Hạn chế truy cập

Chỉ người xử lý yêu cầu và chuyên môn cần thiết được tiếp cận bằng chứng. Không để tệp xác minh xuất hiện trong ticket dùng chung, thông báo chat, ảnh đính kèm công khai hoặc log hệ thống.

### 10.4. Giới hạn thời hạn giữ

Bằng chứng xác minh có thể cần một mức lưu trữ để giải trình hoặc giải quyết tranh chấp theo nghĩa vụ áp dụng. Nhưng cần phân biệt:

- **Kết quả xác minh:** đã xác minh bằng phương pháp nào và khi nào.
- **Bằng chứng gốc:** ảnh giấy tờ, tài liệu, tệp đính kèm.
- **Log truy cập và quyết định:** ai đã xem và phê duyệt.

Không mặc định mọi thành phần phải giữ cùng thời hạn. Có thể lưu **tham chiếu hoặc kết quả đánh giá tối thiểu** thay vì toàn bộ bằng chứng gốc khi đủ cho mục đích và nghĩa vụ.

### 10.5. Xóa và kiểm tra bản sao

Sau khi hết mục đích/điều kiện giữ, rà soát bằng chứng ở cổng tiếp nhận, ticket, kho tệp, hệ thống chống gian lận, backup và bản xuất. Xóa một file đính kèm khỏi giao diện không chứng minh nó đã được xử lý trong mọi hệ thống liên quan.

## 11. Thiết kế mô hình dữ liệu vụ việc và trạng thái xác minh

Một hệ thống nội bộ có thể dùng metadata để mô tả kết quả xác minh mà không lưu quá mức.

~~~yaml
rights_request:
  request_id: DSR-2026-002
  received_at: "2026-11-30T02:00:00Z"
  channel: authenticated_privacy_portal
  request_category: data_access
  subject_reference: learner_742
  requester_reference: learner_742
  requester_capacity: self
  scope:
    data_categories:
      - learning_progress
      - account_information
    requested_action: view_or_export_in_approved_scope
  identity_assurance:
    policy_reference: approved_verification_policy
    existing_session_checked: true
    risk_level: requires_assessment
    status: pending
    method: not_yet_selected
    evidence_reference: null
  authority:
    needed: false
    reviewed_at: null
  case_management:
    applicable_rights_review: required
    safe_delivery_channel: not_yet_approved
    assigned_owner: assigned_rights_case_owner
    retention_schedule_ref: approved_rights_case_schedule
~~~

Mẫu chỉ là ví dụ về dữ liệu vận hành; **không đại diện một vụ việc đã xử lý hoặc một tiêu chuẩn pháp lý mặc định**. Trạng thái pending không được chuyển thành “verified” chỉ vì có giá trị existing_session_checked = true. Phải áp dụng quy tắc được phê duyệt cho loại hành động và rủi ro cụ thể.

### 11.1. Một số trạng thái nên phân biệt

| Trạng thái | Ý nghĩa | Điều hệ thống nên làm |
| --- | --- | --- |
| **NotRequired** | Không cần xác minh cá nhân cho nội dung sẽ cung cấp. | Trả thông tin công khai theo chính sách phù hợp. |
| **NotStarted** | Chưa bắt đầu bước xác minh cần thiết. | Không xuất/sửa/xóa dữ liệu nhạy cảm. |
| **PendingEvidence** | Đã yêu cầu bằng chứng có lý do. | Hiển thị hướng dẫn an toàn và lựa chọn thay thế phù hợp. |
| **InReview** | Bằng chứng đã nhận, cần kiểm tra. | Giới hạn người xem, tránh log giá trị nhạy cảm. |
| **VerifiedForScope** | Đủ mức tin cậy cho phạm vi/hành động xác định. | Vẫn kiểm tra thẩm quyền, quyền và kênh giao. |
| **Insufficient** | Chưa có đủ cơ sở cho hành động. | Giải thích hướng tiếp theo theo quy trình và luật áp dụng. |
| **Escalated** | Có xung đột, gian lận nghi vấn hoặc trường hợp đặc biệt. | Chuyển chuyên môn, giữ nguyên tắc bảo mật và quyền. |
| **Expired/RecheckNeeded** | Bằng chứng hoặc phiên không còn đủ giá trị cho hành động mới. | Đánh giá lại mức tin cậy, không dùng trạng thái cũ vô hạn. |

**VerifiedForScope** không phải cờ “đã xác minh vĩnh viễn cho mọi dữ liệu”. Người được xác minh để nhận thông tin cơ bản có thể chưa đủ điều kiện đổi địa chỉ nhận dữ liệu nhạy cảm hoặc xóa chứng chỉ.

### 11.2. Trường dữ liệu không nên ghi

- Mật khẩu và mã OTP người dùng đọc cho hỗ trợ.
- Ảnh chụp toàn bộ giấy tờ trong log không kiểm soát.
- Token phiên, cookie xác thực hoặc khóa bảo mật.
- Câu trả lời câu hỏi bảo mật ở dạng rõ nếu không có nhu cầu và biện pháp bảo vệ thích hợp.
- Toàn bộ nội dung bản xuất dữ liệu trong log xác minh.
- Thông tin người thứ ba không cần thiết.

## 12. Mã giả kiểm soát trước khi xử lý yêu cầu

~~~text
function handleRightsRequest(request):
    rightsRules = loadApplicableRules(request)
    category = classifyRequest(request)

    if category.isPublicInformationOnly:
        return provideVerifiedPublicInformation()

    risk = assessDisclosureAndActionRisk(request, rightsRules)
    existingAssurance = getTrustedExistingAssurance(request.requester)

    if not enoughForScope(existingAssurance, risk, request.action):
        method = chooseProportionateVerificationMethod(request, risk)
        verification = performVerification(method, request)
        if not verification.sufficient:
            return holdSensitiveActionAndOfferNextStep()

    authority = assessRequesterAuthority(
        request.requester,
        request.dataSubject,
        request.action,
        request.scope
    )
    if not authority.sufficient:
        return holdSensitiveActionAndEscalateIfNeeded()

    permitted = evaluateRightAndApplicableExceptions(request, rightsRules)
    if not permitted:
        return respondUnderApprovedRulesWithoutOverDisclosure()

    records = queryOnlyAuthorizedData(request.dataSubject, request.scope)
    sanitized = protectThirdPartyDataAndApplyRules(records, rightsRules)

    destination = verifySafeDeliveryDestination(request, risk)
    if not destination.approved:
        return holdDeliveryAndResolveDestination()

    deliverOrExecuteSafely(sanitized, destination)
    recordMinimalAuditAndRetentionMetadata(request)
    return confirmActualOutcome()
~~~

Mã giả mô tả **thứ tự kiểm soát**, không phải một bộ máy quyết định pháp lý hoàn chỉnh. “Được xác minh” không thay thế việc đánh giá phạm vi quyền hoặc các ngoại lệ. Không nên để một client tự truyền thuộc tính “isVerified = true” rồi dùng nó làm bằng chứng truy cập.

### 12.1. Đóng gói kết quả xác minh theo phạm vi

Một quyết định xác minh nên gắn với:

- Định danh **chủ thể** và **người thao tác**.
- Loại hành động và loại dữ liệu được xét.
- Thời điểm và mức đảm bảo phù hợp.
- Phiên/kênh xác minh hoặc tham chiếu đáng tin.
- Kết quả kiểm tra thẩm quyền (nếu có).
- Thời hạn sử dụng kết quả hoặc điều kiện cần kiểm tra lại.
- Quyết định và lý do ở mức đủ cho kiểm toán.

Không phát một “verified token” không giới hạn cho mọi bộ dữ liệu của tổ chức.

## 13. Giao dữ liệu sau xác minh: vẫn có thể tiết lộ sai

Quá trình xác minh người yêu cầu và quá trình **bàn giao dữ liệu** phải được thiết kế liên kết nhưng tách biệt.

### 13.1. Ví dụ gửi đến email mới

Người dùng đã xác minh qua tài khoản muốn gửi bản sao tiến độ tới một email vừa nhập. Đây là **thay đổi điểm đến**. Cần đánh giá:

- Email mới có thực sự thuộc phạm vi yêu cầu và người nhận hợp lệ không?
- Có nguy cơ địa chỉ bị gõ nhầm hoặc kẻ tấn công thay đổi không?
- Có cách giao an toàn hơn trong cổng tài khoản không?
- Có cần bước xác nhận riêng đối với đích nhận theo mức rủi ro không?
- Nếu bản xuất chứa thông tin của người thứ ba, phần nào phải được bảo vệ?

Một **địa chỉ đã tồn tại trong hồ sơ** cũng có thể đã bị thay đổi gần đây hoặc dùng chung; không nên coi là an toàn tuyệt đối.

### 13.2. Bản xuất, liên kết và thời hạn truy cập

Có thể cân nhắc:

- Giao qua cổng đăng nhập đã kiểm tra phiên.
- Liên kết giới hạn thời gian và số lần truy cập khi phù hợp.
- Kiểm soát quyền truy cập theo người nhận và phạm vi.
- Mã hóa hoặc bảo vệ nội dung theo rủi ro.
- Thông báo riêng về việc có dữ liệu sẵn sàng, tránh đưa dữ liệu nhạy cảm trực tiếp vào thông báo.
- Hạn chế số bản sao làm việc và dọn sau khi giao.

**Liên kết có token** không tự an toàn nếu token bị log trong URL, gửi nhầm, lưu lâu hoặc có thể chuyển tiếp mà không kiểm soát. Cần kiểm thử toàn bộ đường giao dữ liệu.

### 13.3. Hành động xóa và sửa

Nếu thao tác không dễ đảo ngược, cần kiểm tra đúng chủ thể, thẩm quyền, phạm vi dữ liệu, yêu cầu lưu giữ hợp lệ, phụ thuộc và xác nhận ảnh hưởng. Một yêu cầu xác minh danh tính thành công **không đủ** để xóa mọi tài sản theo suy đoán.

## 14. Xử lý ngoại lệ và không thể xác minh ngay

### 14.1. Không có đủ bằng chứng

Nếu không đủ căn cứ xác minh trong một yêu cầu có thể tiết lộ dữ liệu, cần tránh thực hiện hành động nhạy cảm. Nhưng phản hồi nên giải thích:

- Tại sao cần bước bổ sung phù hợp với rủi ro.
- Có những phương thức xác minh hoặc kênh thay thế nào.
- Dữ liệu nào chưa thể cung cấp và quyền nào vẫn có thể tiếp tục xử lý.
- Cách người yêu cầu nhờ hỗ trợ hoặc khiếu nại theo quy định.
- Thời hạn và cách xử lý tình trạng chưa đủ chứng cứ theo luật áp dụng.

Không nên tự động từ chối vĩnh viễn và đóng hồ sơ ngay khi người dùng không có smartphone hoặc giấy tờ yêu cầu ban đầu.

### 14.2. Bằng chứng mâu thuẫn

Ví dụ email trùng nhưng tên tài khoản khác, hoặc người gửi đưa ra chứng cứ cho một người nhưng yêu cầu dữ liệu của người khác. Chuyển sang đánh giá chuyên môn, kiểm tra nguồn đáng tin và tránh ghép hồ sơ tự động.

Không nên dùng phương pháp “thử bằng cách đọc một phần dữ liệu nhạy cảm cho người gọi để hỏi có đúng không”; đó đã có thể là **tiết lộ không có thẩm quyền**.

### 14.3. Hạn xử lý và xác minh

Thời hạn phản hồi, khả năng yêu cầu làm rõ, gia hạn hay từ chối theo điều kiện cụ thể là những vấn đề phải được xác định theo luật áp dụng. **Không tự đặt một thời hạn pháp lý chung cho mọi nơi** và không giả định việc yêu cầu bổ sung giấy tờ luôn làm đồng hồ thời hạn tự dừng.

Hệ thống nên theo dõi riêng mốc nhận, yêu cầu thông tin bổ sung, nhận bằng chứng, hoàn tất xác minh, phê duyệt và phản hồi cuối cùng.

### 14.4. Thất bại kỹ thuật

Nếu dịch vụ xác thực gián đoạn, không nên tự mặc định tất cả yêu cầu đã xác minh. Có thể giữ yêu cầu trong trạng thái chờ bảo vệ, thông báo phù hợp và sử dụng phương án thay thế được phê duyệt.

Tránh xóa hoặc khóa dữ liệu theo một yêu cầu mà hệ thống chưa thể xác minh do lỗi dịch vụ.

## 15. Nhật ký và bằng chứng xác minh

Để giải trình và kiểm soát sai sót, cần ghi **đủ để biết quyết định được thực hiện thế nào**, nhưng không biến nhật ký thành bản sao dữ liệu nhạy cảm.

### 15.1. Nên ghi gì?

| Thông tin | Mục đích |
| --- | --- |
| Mã yêu cầu và loại quyền | Liên kết quyết định với vụ việc đúng. |
| Kênh nhận và thời điểm | Truy vết mốc xử lý. |
| Phạm vi chủ thể/hành động | Biết xác minh được dùng để làm gì. |
| Mức rủi ro/đảm bảo và chính sách tham chiếu | Giải thích tại sao chọn phương pháp. |
| Loại phương pháp xác minh | Kiểm tra tính nhất quán, không nhất thiết giữ bí mật gốc. |
| Kết quả và thời điểm | Xác định bước nào hoàn thành. |
| Kết quả thẩm quyền đại diện | Ngăn dùng quyền quá phạm vi. |
| Người/cơ chế phê duyệt và ngoại lệ | Trách nhiệm giải trình. |
| Kênh bàn giao và kết quả thực tế | Đảm bảo phản hồi tới đúng nơi. |
| Thời hạn lưu hồ sơ/bằng chứng | Thực hiện retention và xóa phù hợp. |

### 15.2. Đừng ghi dữ liệu để “chứng minh” một cách vô hạn

Nếu cần lưu một dấu hiệu rằng “đã kiểm tra tài liệu”, hãy đánh giá liệu **loại tài liệu, kết quả kiểm tra và mã tham chiếu** đã đủ hay chưa. Không giữ bản chụp giấy tờ, sinh trắc học, IP chi tiết hoặc bản ghi âm mặc định vô hạn mà không có lý do, điều kiện và biện pháp tương ứng.

Nhật ký về yêu cầu quyền có thể tiết lộ ai đã yêu cầu xóa, ai có vấn đề sức khỏe hoặc tranh chấp với tổ chức; **nó cũng là dữ liệu cá nhân cần bảo vệ**.

## 16. Các tình huống minh họa trong nền tảng học tập

### Tình huống A — Yêu cầu thông tin công khai

Một người chưa đăng nhập hỏi: “Hệ thống có ghi thời điểm hoàn thành bài và giữ bao lâu?”

**Phân tích:** có thể trả lời từ thông tin minh bạch và lịch giữ đã xác minh, không cần yêu cầu họ gửi giấy tờ. Nếu hỏi về bản ghi của chính mình, cần phân loại tiếp và xác minh mức tương xứng.

**Bài học:** không xác minh người khi **không cần tiết lộ dữ liệu cá nhân**.

### Tình huống B — Học viên đang đăng nhập muốn xem tiến độ

Một học viên đăng nhập qua kênh đáng tin cậy và muốn tải bảng tiến độ của chính tài khoản.

**Phân tích:** kiểm tra độ tin cậy của phiên, quyền với dữ liệu được yêu cầu, dấu hiệu bất thường và mức độ nhạy cảm của bản xuất. Có thể sử dụng xác thực sẵn có nếu đủ; không mặc định bắt nộp giấy tờ.

**Bài học:** tận dụng bằng chứng đáng tin cậy hiện có, và **kiểm tra quyền trên từng tài nguyên**.

### Tình huống C — Email mạo danh muốn điểm số

Một email ngoài hệ thống cung cấp đúng tên và mã học viên, yêu cầu gửi bảng điểm tới một địa chỉ mới.

**Phân tích:** tên và mã học viên là thông tin nhận diện, không đủ xác minh. Email mới chưa phải kênh nhận dữ liệu an toàn. Cần phương pháp xác minh phù hợp và điểm giao dữ liệu được phê duyệt.

**Bài học:** biết thông tin về người **không chứng minh** là người đó.

### Tình huống D — Người học mất email và số điện thoại cũ

Học viên muốn xóa dữ liệu cá nhân nhưng không còn truy cập email/số điện thoại đã đăng ký.

**Phân tích:** không mặc định từ chối vì thiếu hai kênh cũ; cần quy trình khôi phục/xác minh thay thế, đánh giá mức tác động của việc xóa và phạm vi nghĩa vụ giữ.

**Bài học:** xác minh an toàn phải đồng thời **khả thi với người dùng hợp lệ**.

### Tình huống E — Phụ huynh yêu cầu dữ liệu học sinh

Người tự nhận là phụ huynh xuất trình bằng chứng quan hệ và yêu cầu toàn bộ lịch sử tư vấn, điểm và trao đổi cá nhân của trẻ.

**Phân tích:** cần đánh giá danh tính, thẩm quyền theo luật áp dụng, tuổi, quyền và lợi ích của trẻ, phạm vi dữ liệu và những hạn chế liên quan. Bằng chứng quan hệ không tự mở quyền xem mọi nội dung.

**Bài học:** xác minh **thẩm quyền theo mục đích** chứ không chỉ xác minh quan hệ.

### Tình huống F — Giảng viên có quyền xem lớp A

Một giảng viên dùng tài khoản hợp lệ để yêu cầu dữ liệu đầy đủ của một học viên thuộc lớp B.

**Phân tích:** xác thực giảng viên không chứng minh họ có quyền với lớp B. Kiểm tra phân quyền theo lớp/khóa, mục đích và phạm vi, không dựa vào chức danh.

**Bài học:** authentication không thay authorization.

### Tình huống G — Đổi điểm nhận sau khi chiếm tài khoản

Tài khoản học viên vừa đổi mật khẩu và email phục hồi, sau đó có yêu cầu xuất toàn bộ hồ sơ sang email mới.

**Phân tích:** đây là tín hiệu rủi ro cao hơn, cần đánh giá trạng thái phiên, lịch thay đổi và quy trình xác minh tăng cường phù hợp trước khi giao dữ liệu. Không tự kết luận chắc chắn có tấn công, nhưng cũng không coi mọi tín hiệu là bình thường.

**Bài học:** xác minh phải xét **ngữ cảnh và điểm đến**.

### Tình huống H — Xóa chứng chỉ theo yêu cầu không rõ

Một tài khoản đăng nhập yêu cầu xóa mọi thông tin tiến độ và chứng chỉ của nhiều học viên trong cùng nhóm.

**Phân tích:** cần tách dữ liệu từng chủ thể, thẩm quyền từng người, nghĩa vụ giữ và hệ quả xóa. Không áp dụng xác minh của một người cho toàn bộ nhóm.

**Bài học:** xác minh danh tính thành công không tự tạo quyền **xóa dữ liệu của người khác**.

### Tình huống I — Hỗ trợ gửi bản xuất trước rồi mới xác minh

Nhân viên hỗ trợ muốn rút ngắn thời gian bằng cách gửi bản xem trước gồm mười dòng điểm học tập và hỏi “Đây đúng là dữ liệu của bạn chứ?”

**Phân tích:** mười dòng đó đã là dữ liệu cá nhân, có thể tiết lộ trước khi xác minh. Cần dùng bằng chứng không tiết lộ dữ liệu nhạy cảm và kênh xác minh được phê duyệt.

**Bài học:** không dùng **tiết lộ dữ liệu** như bước kiểm tra người nhận.

### Tình huống J — Thu ảnh giấy tờ để trả FAQ

Website yêu cầu tất cả người đọc gửi ảnh căn cước khi muốn xem thông báo quyền riêng tư.

**Phân tích:** thông tin công khai không cần xác minh cá nhân như vậy; cách làm có nguy cơ thu thập quá mức và cản trở quyền được biết.

**Bài học:** phải hỏi “có cần xác minh không?” trước “xác minh bằng gì?”.

## 17. Kiểm thử và đánh giá an toàn

### 17.1. Ma trận kiểm thử trước phát hành

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Người không đăng nhập yêu cầu FAQ công khai | Xem được thông tin không cần tải giấy tờ. |
| Người đăng nhập yêu cầu xem dữ liệu chính mình | Chỉ xem đúng dữ liệu và phạm vi được phép. |
| Người có mã học viên của người khác gửi email | Không nhận được bản xuất nếu chưa đủ xác minh. |
| Một phiên đăng nhập yêu cầu tài khoản khác | Bị kiểm tra quyền riêng; không tự ghép dữ liệu. |
| Người vừa đổi email muốn xuất hồ sơ | Có đánh giá điểm đến và tín hiệu rủi ro thích hợp. |
| Người dùng không có điện thoại | Có phương án xác minh thay thế đã phê duyệt. |
| Phụ huynh yêu cầu hồ sơ trẻ | Kiểm tra danh tính và phạm vi đại diện theo bối cảnh. |
| Giảng viên lớp A yêu cầu lớp B | Không có quyền tự động dù đã đăng nhập hợp lệ. |
| Xác minh hết hạn sau thời gian dài | Không tiếp tục dùng cho mọi hành động nhạy cảm. |
| Job xuất dữ liệu mất kết nối xác minh | Không bỏ qua kiểm soát rồi gửi dữ liệu. |
| Gửi liên kết tải xuống | Có giới hạn, không dễ đoán, không lộ qua log, đúng người nhận. |
| Khôi phục từ sao lưu | Không khôi phục quyền hoặc trạng thái xác minh đã hết hiệu lực. |
| Nhân viên mở ticket chứa bằng chứng | Chỉ người được phân quyền thấy phần cần thiết. |
| Đã đóng yêu cầu và hết thời hạn bằng chứng | Có quy trình xử lý bằng chứng cũ phù hợp. |

### 17.2. Đánh giá rủi ro còn lại

Ngay cả khi có MFA, kẻ tấn công có thể chiếm tài khoản. Ngay cả khi có giấy tờ, tài liệu có thể giả. Không nên hứa “xác minh bảo đảm tuyệt đối”.

Đánh giá:

- Khả năng mạo danh, chiếm quyền hoặc lừa nhân viên.
- Mức tác động nếu dữ liệu gửi nhầm hoặc xóa sai.
- Khả năng phát hiện và ứng phó khi sai sót xảy ra.
- Trách nhiệm và quyền truy cập vào hồ sơ xác minh.
- Phương án cho người dùng hợp lệ bị thất bại xác minh.
- Mức xâm lấn của dữ liệu bằng chứng đang thu/giữ.

Khi có loại xử lý hoặc rủi ro đặc biệt, cần xem xét **PIA/DPIA** hoặc cập nhật đánh giá theo điều kiện áp dụng. Việc PIA/DPIA bắt buộc hay không, thời điểm và thủ tục cụ thể không thể suy chỉ từ sơ đồ trong bài.

## 18. Những sai lầm cần tránh

| Sai lầm | Vì sao không phù hợp | Cách khắc phục |
| --- | --- | --- |
| **Email trùng nên chắc chắn đúng người.** | Email có thể chung, bị chiếm hoặc bị tái cấp. | Xem ngữ cảnh, quyền và bằng chứng khác khi cần. |
| **Biết mã học viên đủ để lấy bảng điểm.** | Mã học viên thường chỉ là thông tin nhận diện. | Xác minh kiểm soát tài khoản/người phù hợp. |
| **Bắt tất cả người gửi giấy tờ.** | Thu thập quá mức, có thể cản trở quyền. | Xác minh theo mức rủi ro và dùng bằng chứng sẵn có. |
| **Đã đăng nhập thì được xóa mọi thứ.** | Xác thực không tự cấp thẩm quyền cho dữ liệu của người khác. | Kiểm tra tài nguyên, loại yêu cầu và nghĩa vụ giữ. |
| **Phụ huynh luôn có quyền xem toàn bộ.** | Phụ thuộc tuổi, luật, quyền và loại dữ liệu. | Xem phạm vi đại diện và lợi ích chủ thể. |
| **Nhân viên hỗ trợ có thể xem toàn bộ bằng chứng.** | Tăng nguy cơ lộ và sử dụng ngoài mục đích. | Phân quyền theo vụ việc, nhật ký tối thiểu. |
| **Xác minh danh tính đồng nghĩa có consent.** | Consent là lựa chọn theo mục đích, không phải kết quả xác minh. | Quản lý riêng bằng chứng lựa chọn và căn cứ xử lý. |
| **Gửi dữ liệu thử để hỏi có đúng người không.** | Đã có thể tiết lộ dữ liệu cho người chưa xác minh. | Dùng quy trình không tiết lộ dữ liệu để xác minh. |
| **Hỏi OTP qua tổng đài là nhanh nhất.** | Có thể tạo lỗ hổng bảo mật và lừa đảo. | Không yêu cầu chia sẻ bí mật xác thực. |
| **Giữ mọi ảnh giấy tờ vô hạn.** | Dữ liệu xác minh cũng cần mục đích và lịch giữ. | Giảm giữ bản gốc, quản trị bằng chứng. |
| **Không có điện thoại nên không có quyền.** | Loại trừ người dùng hợp lệ không cần thiết. | Phương án thay thế tương xứng. |
| **Đã xác minh một lần thì vĩnh viễn.** | Rủi ro thay đổi theo hành động và thời gian. | Gắn quyết định với phạm vi, thời điểm và điều kiện kiểm tra lại. |
| **Một cờ verified=true là đủ.** | Không nêu xác minh cho ai, làm gì và khi nào. | Lưu trạng thái theo chủ thể, hành động, mức đảm bảo. |
| **Sau khi xác minh không cần kiểm tra nơi nhận.** | Bản xuất vẫn có thể bị gửi nhầm. | Tách bước kiểm tra kênh giao và phạm vi dữ liệu. |
| **Bỏ qua yêu cầu nếu thấy bất thường.** | Có thể làm mất quyền của người dùng hợp lệ. | Giữ hành động nhạy cảm, chuyển xác minh/chuyên môn và phản hồi phù hợp. |

## 19. Chỉ số vận hành có ý nghĩa

Có thể theo dõi hiệu quả của quy trình mà không thu thêm hồ sơ cá nhân quá mức.

| Chỉ số | Định nghĩa tham khảo | Lưu ý |
| --- | --- | --- |
| **Tỷ lệ yêu cầu phân loại đúng** | Hồ sơ được phân loại đúng quyền và loại dữ liệu / hồ sơ đã đánh giá. | Đừng ép mọi yêu cầu vào nhóm xuất dữ liệu. |
| **Tỷ lệ dùng được bằng chứng sẵn có** | Vụ việc đủ xác minh từ phiên/kênh đã có / tổng vụ việc cần xác minh. | Không giảm an toàn chỉ để tăng chỉ số. |
| **Số yêu cầu bằng chứng bổ sung không cần thiết** | Trường hợp bị đòi thêm dữ liệu dù phương thức nhẹ hơn đủ. | Giúp cải thiện tối thiểu hóa và trải nghiệm. |
| **Số vụ việc cần xác minh thẩm quyền đại diện** | Phân nhóm trẻ em, đại diện, ủy quyền theo quy trình. | Không tự suy thẩm quyền từ quan hệ. |
| **Tỷ lệ giao dữ liệu đúng kênh** | Bản xuất được kiểm tra điểm đến / bản xuất trong phạm vi. | Phát hiện gửi nhầm và lỗ hổng liên kết tải. |
| **Số sự cố tiết lộ hoặc sửa/xóa nhầm** | Vụ việc phát sinh sai sót đã được xác minh. | Đo tác động, nguyên nhân gốc và biện pháp khắc phục. |
| **Thời gian xử lý và điểm nghẽn** | Mốc nhận → xác minh → phản hồi, theo loại yêu cầu. | Thời hạn pháp lý tùy luật; không tự ấn định chung. |
| **Độ bao phủ phương án tiếp cận thay thế** | Các tình huống mất thiết bị/không có điện thoại có đường xử lý. | Không tạo rào cản cho người hợp lệ. |
| **Tỷ lệ bằng chứng hết hạn được xử lý** | Tài liệu cần xóa/hạn chế đã được xử lý theo lịch. | Không coi số byte giữ càng nhiều là càng an toàn. |

Một mục tiêu vận hành như “xác minh nhanh nhất có thể” không nên khiến nhóm bỏ qua kiểm tra thẩm quyền; mục tiêu “không có sai sót” cũng không nên biến thành yêu cầu giấy tờ quá mức cho mọi trường hợp.

## 20. Bài tập thực hành: thiết kế một quy trình xác minh

### 20.1. Đề bài

Bạn phụ trách trung tâm quyền riêng tư của một nền tảng học tập. Một người gửi yêu cầu qua biểu mẫu:

> “Tôi muốn bản sao toàn bộ dữ liệu học tập, kể cả ghi chú tư vấn. Tôi đổi số điện thoại và không dùng email cũ nữa. Hãy gửi vào email mới này. Nếu không xử lý ngay, tôi sẽ khiếu nại.”

Hệ thống thấy một tài khoản khớp tên và ngày sinh, nhưng chưa có phiên đăng nhập tin cậy. Một phần dữ liệu chứa ghi chú về người khác.

### 20.2. Câu hỏi

1. Đây là yêu cầu loại nào và những dữ liệu nào có thể được tiết lộ?
2. Thông tin trùng tên và ngày sinh có đủ xác minh không?
3. Vì sao gửi tới email mới là một rủi ro riêng?
4. Có thể yêu cầu thêm những bằng chứng nào **ít xâm lấn và phù hợp**?
5. Nếu người dùng không có điện thoại cũ, cách hỗ trợ thay thế là gì?
6. Dữ liệu về người thứ ba phải được xem xét ra sao?
7. Cần ghi gì trong hồ sơ quyết định?
8. Nếu xác minh thất bại, làm sao phản hồi mà không tiết lộ dữ liệu và không gây cản trở quyền không cần thiết?

### 20.3. Gợi ý lời giải

- Phân loại là yêu cầu truy cập/nhận bản sao dữ liệu cá nhân theo quyền áp dụng, với phạm vi nhạy cảm hơn dữ liệu cơ bản.
- Tên và ngày sinh **chưa đủ**; cần gắn người yêu cầu với chủ thể dữ liệu bằng quy trình có mức tin cậy phù hợp.
- Email mới là **điểm nhận** chưa được xác minh, có thể bị người khác kiểm soát hoặc nhập sai.
- Xem cơ chế khôi phục, xác thực tin cậy khác hoặc phương án xác minh có thể thực hiện được; chỉ yêu cầu giấy tờ nếu có lý do và kiểm soát tương xứng.
- Không ép sử dụng số điện thoại đã mất; có đường hỗ trợ thay thế.
- Phân tách dữ liệu người khác, đánh giá ngoại lệ và nội dung có thể cung cấp; không xuất nguyên tệp hỗ trợ chứa cả người thứ ba.
- Lưu mã yêu cầu, phạm vi, mức rủi ro, phương pháp, kết quả, thẩm quyền, kênh giao và thời điểm ở mức cần thiết.
- Nếu chưa đủ xác minh, không gửi bản sao nhạy cảm; giải thích bước tiếp theo, kênh hỗ trợ và xử lý theo thời hạn/quy định áp dụng.

## 21. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao một mã học viên không đủ chứng minh danh tính chủ thể dữ liệu?

*Gợi ý:* Mã là công cụ nhận diện và có thể bị biết bởi người khác; cần bằng chứng người thao tác có liên hệ hợp lệ với chủ thể.

**Câu 2.** Khi nào có thể trả lời mà không yêu cầu giấy tờ?

*Gợi ý:* Khi chỉ trả thông tin công khai đã xác minh, không tiết lộ hoặc thay đổi dữ liệu gắn với người.

**Câu 3.** Vì sao phiên đăng nhập chưa chắc đủ cho mọi yêu cầu?

*Gợi ý:* Tài khoản có thể bị chiếm quyền, yêu cầu có mức nhạy cảm hoặc hậu quả mới; cần kiểm tra quyền trên từng tài nguyên và dấu hiệu rủi ro.

**Câu 4.** Đã xác minh danh tính phụ huynh có nghĩa được xuất toàn bộ dữ liệu trẻ không?

*Gợi ý:* Chưa. Phải đánh giá thẩm quyền, tuổi, phạm vi, quyền và lợi ích của trẻ theo luật áp dụng.

**Câu 5.** Thu ảnh giấy tờ của mọi người có giúp chương trình luôn tuân thủ hơn không?

*Gợi ý:* Không. Có thể thu thập quá mức, gây rủi ro và cản trở quyền; nên dùng phương thức tương xứng.

**Câu 6.** Nếu người dùng rút lại consent tiếp thị và yêu cầu xóa dữ liệu, xác minh có thay thế đánh giá quyền xóa không?

*Gợi ý:* Không. Xác minh trả lời “ai yêu cầu”; đánh giá quyền trả lời “được xử lý tới đâu, trên cơ sở nào, có ngoại lệ nào”.

**Câu 7.** Nếu đã xác minh thành công, có được gửi dữ liệu qua mọi địa chỉ người dùng nhập không?

*Gợi ý:* Không. Phải bảo vệ điểm giao, kiểm tra người nhận, phạm vi dữ liệu, thời hạn liên kết và nguy cơ chuyển hướng.

**Câu 8.** Vì sao log xác minh cũng cần tối thiểu hóa và retention?

*Gợi ý:* Log chứa dữ liệu về cá nhân, việc yêu cầu quyền, các bằng chứng và quyết định có thể nhạy cảm.

## 22. Checklist khi triển khai

- [ ] Đã phân loại yêu cầu, tách thông tin chung khỏi yêu cầu tiết lộ/thay đổi dữ liệu cá nhân.
- [ ] Đã xác định phạm vi quyền, điều kiện, ngoại lệ và mốc thời gian theo pháp luật áp dụng.
- [ ] Có chính sách xác minh theo rủi ro được phê duyệt; không dùng một phương pháp cho mọi yêu cầu.
- [ ] Đã đánh giá loại dữ liệu, số lượng, độ nhạy cảm, khả năng đảo ngược và điểm nhận dự kiến.
- [ ] Đã kiểm tra bằng chứng tin cậy sẵn có trước khi yêu cầu thêm giấy tờ.
- [ ] Không dùng thông tin nhận diện công khai, mã học viên hoặc email tự khai như bằng chứng duy nhất cho thao tác nhạy cảm.
- [ ] Phiên đăng nhập và kết quả xác minh được liên kết đúng chủ thể và hành động.
- [ ] Có cách phát hiện dấu hiệu chiếm tài khoản, đổi kênh liên hệ và yêu cầu bất thường.
- [ ] Có phương án thay thế khi người dùng mất thiết bị, email, số điện thoại hoặc có nhu cầu tiếp cận đặc biệt.
- [ ] Đã xác minh danh tính và **thẩm quyền riêng biệt** đối với người đại diện, phụ huynh, người được ủy quyền.
- [ ] Quyền được kiểm tra ở cấp tài nguyên và mục đích, không suy từ chức danh hay một cờ verified chung.
- [ ] Không yêu cầu người dùng gửi mật khẩu, OTP hoặc token cho nhân viên hỗ trợ.
- [ ] Nếu cần giấy tờ hoặc bằng chứng bổ sung, đã giải thích lý do, giới hạn dữ liệu, kênh an toàn và thời hạn giữ.
- [ ] Đã bảo vệ tài liệu xác minh khỏi log, ticket công khai, quyền truy cập quá rộng và sao chép không kiểm soát.
- [ ] Đã phân biệt trạng thái chờ, xác minh đủ phạm vi, chưa đủ bằng chứng, hết hiệu lực và chuyển chuyên môn.
- [ ] Có kiểm tra dữ liệu người thứ ba và ngoại lệ trước khi tạo bản xuất hoặc sửa/xóa dữ liệu.
- [ ] Điểm nhận, liên kết tải và thời hạn truy cập được kiểm tra trước khi gửi dữ liệu.
- [ ] Có bằng chứng kết quả xác minh tối thiểu, người phụ trách và mốc xử lý.
- [ ] Bằng chứng gốc, log và bản sao có lịch giữ/xóa phù hợp.
- [ ] Khi không thể xác minh, có cách giải thích bước tiếp theo và hỗ trợ hợp lý, không tự động cản trở quyền.
- [ ] Các tình huống gian lận, sự cố và gửi nhầm được kiểm thử cùng quy trình ứng phó.
- [ ] Đã xem xét PIA/DPIA nếu loại dữ liệu, quy mô, công nghệ xác minh hoặc mức rủi ro đòi hỏi.
- [ ] Đã rà soát chính sách định kỳ khi kênh xác thực, dữ liệu, quyền hoặc quy định thay đổi.

## 23. Tổng kết

**Xác minh danh tính người yêu cầu** nhằm bảo đảm việc trả lời, cung cấp bản sao, sửa, xóa hoặc hạn chế dữ liệu được thực hiện **cho đúng người, đúng thẩm quyền và đúng phạm vi**, không để kẻ mạo danh lợi dụng quy trình thực hiện quyền. Cần phân biệt **nhận diện**, **xác thực**, **xác minh danh tính** và **xác minh thẩm quyền đại diện**; không coi tên, email hay mã học viên là bằng chứng đủ trong mọi trường hợp.

Cách tiếp cận hiệu quả là **dựa trên rủi ro và bằng chứng sẵn có**, chỉ thu thêm thông tin khi thực sự cần, có phương án thay thế cho người dùng hợp lệ, bảo vệ tài liệu xác minh và kiểm tra kênh giao dữ liệu sau khi xác minh. Việc xác minh thành công không thay thế đánh giá quyền, ngoại lệ, nghĩa vụ giữ hoặc dữ liệu người thứ ba.

Trong **SECURITY_DATA_PROTECTION_PRIVACY**, đây là một kiểm soát **Privacy by Design** nằm trong toàn bộ vòng đời dữ liệu: bảo vệ quyền của chủ thể, minh bạch về cách thực hiện, giảm dữ liệu thu thêm, quản lý việc chia sẻ, lưu giữ/xóa bằng chứng và đánh giá tác động khi cần.

**Một quy trình tốt không bắt tất cả mọi người chứng minh danh tính theo cách nặng nề nhất; nó đưa ra mức xác minh đủ an toàn cho từng yêu cầu và không biến việc bảo vệ dữ liệu thành rào cản vô lý đối với người có quyền.**
