# Kiểm tra khả năng tiếp cận với nhóm người chơi đa dạng

> **Trọng tâm bài học:** Tìm rào cản của trò chơi trong những điều kiện sử dụng có thật, không kiểm tra “năng lực” của người tham gia. Một bảng điều khiển chạy đúng hoặc vài lượt hoàn thành không chứng minh trò chơi phù hợp với tất cả mọi người.
>
> **Nguyên tắc cốt lõi:** Người tham gia được chọn cách tương tác, được nghỉ, bỏ nhiệm vụ hoặc dừng phiên. Kết luận chỉ đi xa bằng chứng đã thu được và phạm vi mà họ đồng ý cho sử dụng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển một giả định về khả năng tiếp cận thành câu hỏi, nhiệm vụ và điều kiện kiểm tra có thể quan sát.
2. Lập ma trận nhu cầu tương tác, kinh nghiệm, thiết bị và bối cảnh mà không xem một người là đại diện cho cả cộng đồng.
3. Chuẩn bị một phiên thử có đồng ý tham gia rõ ràng, phương án nghỉ/dừng và cách thu thập dữ liệu tối thiểu.
4. Phân biệt hoàn thành độc lập, hoàn thành có gợi ý, rào cản, dừng tự nguyện và sự cố kỹ thuật.
5. Đọc một báo cáo mẫu mà không loại bỏ các kết quả chưa xác định, gộp phiên bản khác nhau hoặc suy luận “đạt chuẩn” từ dữ liệu tổng hợp.
6. Viết một lỗi có bằng chứng, thiết kế lượt kiểm tra lại và giới hạn tuyên bố khi đóng lỗi.

## 1. Bối cảnh và kiến thức đầu vào

Kiến thức cần có: vòng lặp cập nhật trò chơi, trạng thái giao diện, sự khác nhau giữa lệnh của người chơi và kết quả đã được game xác nhận. Ví dụ phân tích dùng JavaScript chạy trên Node.js hiện đại, không cần engine. Phần kỹ thuật là mô hình kiểm tra sổ kết quả, không phải nền tảng quản lý nghiên cứu.

**Phạm vi:** Thiết kế và xây dựng nguyên mẫu game, thử nghiệm trải nghiệm và cải tiến tính tiếp cận. Bài không hướng dẫn chẩn đoán tình trạng sức khỏe, không yêu cầu người chơi chứng minh khuyết tật, không tổ chức tuyển người thật và không khẳng định đã thực hiện nghiên cứu. Tất cả mã người tham gia và kết quả số bên dưới đều được tạo giả lập.

## 2. Ba loại bằng chứng phải đi cùng nhau nhưng không thay thế nhau

Một nhóm có thể kiểm tra được rằng menu nhận phím Tab, vẫn chưa biết người dùng tìm thấy nút bắt đầu hay không. Một người có thể đi hết menu bằng cách đã quen, trong khi một lối điều hướng khác vẫn bị kẹt. Một lượt thử hữu ích cần đặt cạnh việc đọc yêu cầu và kiểm tra kỹ thuật.

| Lớp | Câu hỏi chính | Ví dụ trong game vườn | Chưa chứng minh được |
|---|---|---|---|
| Kiểm tra cấu trúc và quy tắc | Các bất biến kỹ thuật có đúng? | Focus không trôi vào panel ẩn; tùy chọn đã lưu được đọc lại | Nhãn có được hiểu; thiết bị thật có vận hành được |
| Đánh giá theo hướng dẫn áp dụng | Các hạng mục đã chọn được rà soát đủ bằng cách phù hợp chưa? | Tính được tương phản trên ảnh đã xuất, kiểm tra điều hướng và phụ đề trên nền tảng mục tiêu | Mọi tình huống chơi và nhu cầu của mọi người |
| Đánh giá với người chơi | Rào cản nào xuất hiện khi làm nhiệm vụ trong bối cảnh xác định? | Người dùng switch có tự mở, đổi tùy chọn và quay lại vườn được không? | Một chứng nhận rộng cho game hoặc một nhóm dân số |

W3C phân biệt đánh giá với người dùng và đánh giá theo tiêu chí; kết quả của một nhóm nhỏ không thể đại diện cho toàn bộ người có nhu cầu tương tự. Đây là nguyên tắc phương pháp được tham khảo từ tài liệu web, không phải tuyên bố WCAG tự động áp dụng cho mọi giao diện game. [W3C WAI: Involving Users in Evaluating Web Accessibility](https://www.w3.org/WAI/test-evaluate/involving-users/).

Trong một dự án game, cần lập danh sách nền tảng và các yêu cầu/hướng dẫn cụ thể thực sự áp dụng. Đánh giá một bản web nhúng, giao diện console và giao diện cảm ứng có những môi trường khác nhau. Mã của bài không thực thi bộ tiêu chí nền tảng nào.

### 2.1 Đơn vị phân tích là một tình huống, không phải nhãn con người

Một **lượt thử** trong bài là một nhiệm vụ, ở một build và một cấu hình đã ghi. Một người có thể tạo nhiều lượt thử. Vì vậy, bảy lượt thử không có nghĩa là bảy người, và ba lần thử lại một nhiệm vụ không phải ba bằng chứng độc lập.

Câu báo cáo tốt: “Trong build r1, lượt mở menu bằng cấu hình keyboard có một lượt hoàn thành không gợi ý và một lượt hoàn thành sau gợi ý.”

Câu vượt quá dữ kiện: “Người dùng bàn phím đạt 100% khả năng tiếp cận.”

Hãy tách điều mà hệ thống ghi nhận, điều mà người quan sát nhìn thấy và điều mà người tham gia tự thuật. Nút phát thông báo đã chạy không có nghĩa thông báo đã đến tai; frame đã vẽ không có nghĩa câu chữ đã được đọc hiểu.

### 2.2 Trách nhiệm trong một nhóm nhỏ

- Người điều phối giữ quyền dừng phiên, nhắc lại lựa chọn và không cố bảo vệ thiết kế.
- Người ghi chép chỉ ghi những gì đã được đồng ý; không đoán động cơ hay tình trạng của người tham gia.
- Kỹ sư chuẩn bị build, cấu hình, tài khoản giả, đường thoát và khả năng khôi phục.
- Người phụ trách nghiên cứu/quyền riêng tư xác định tài liệu đồng ý, giới hạn lưu giữ, quyền truy cập và quy trình xử lý yêu cầu về dữ liệu.
- Người ra quyết định sản phẩm nhận cả kết quả thuận lợi lẫn rào cản và phần chưa kiểm tra.

Một người trong nhóm có thể làm nhiều vai, nhưng không nên vừa hướng dẫn thao tác liên tục vừa ghi “hoàn thành độc lập”.

## 3. Lập ma trận người chơi, thiết bị và bối cảnh

### 3.1 Bắt đầu từ cách tương tác mà game đòi hỏi

Hỏi game yêu cầu những gì, rồi tìm những cách sử dụng có thể bị loại trừ:

- Cần phân biệt hai màu để chọn hạt giống?
- Cần đọc đoạn chữ nhanh trước khi nó biến mất?
- Cần giữ hai nút và di chuyển cần cùng lúc?
- Có thông tin thiết yếu chỉ bằng âm thanh?
- Có thể mở phần hỗ trợ trước khi vượt qua màn hướng dẫn?
- Chế độ tạm dừng có thực sự dừng đồng hồ nhiệm vụ?
- Có thể thoát một hộp xác nhận mà không cần chuột?
- Các lựa chọn đã lưu còn có hiệu lực sau khi tải lại cảnh?

Các câu hỏi này dẫn đến thuộc tính tương tác cần khảo sát. Không biến chúng thành danh sách chẩn đoán. “Muốn giảm thao tác giữ lâu” và “thường dùng một switch qua bộ ánh xạ phím” hữu ích cho thiết kế phiên hơn việc yêu cầu một hồ sơ bệnh lý.

GADPEG của Xbox là một nguồn để khám phá các nhóm rào cản và công nghệ hỗ trợ khi lập kế hoạch, không phải bảng suy ra mọi nhu cầu từ một nhãn khuyết tật. [Xbox: Gaming and Disability Player Experience Guide](https://docs.xbox.com/build/game-principles/accessibility/gadpeg).

### 3.2 Một ma trận lựa chọn có chủ đích

Ví dụ kế hoạch cho nguyên mẫu **Vườn Nhỏ**:

| Trục khảo sát | Các tình huống cần xem xét | Lý do thiết kế |
|---|---|---|
| Đầu vào | Bàn phím; tay cầm; switch được ánh xạ thành đầu vào số | Phát hiện yêu cầu đồng thời, khả năng quay lại, focus và thao tác giữ |
| Tiếp nhận thông tin | Chữ lớn; chỉ dẫn bằng chữ/hình; phương án âm thanh nếu sản phẩm hỗ trợ | Xem thông tin còn đủ sau thay đổi cỡ chữ hoặc kênh nhận tin |
| Kinh nghiệm | Người mới thể loại; người đã quen game; mức quen thiết bị hỗ trợ | Không nhầm kỹ năng học game với rào cản công cụ |
| Không gian chơi | Màn hình hẹp; khoảng cách xem theo mục tiêu sản phẩm; âm thanh tắt do lựa chọn | Xem bố cục, phụ đề và tín hiệu thay thế |
| Nhiệm vụ | Khởi chạy; đổi cài đặt; chơi vòng ngắn; tạm dừng; quay lại; xem kết quả | Bao phủ hành trình, không chỉ khoảnh khắc đang chơi |
| Thời điểm | Khởi động sạch; khôi phục tùy chọn; đổi cảnh; kết nối lại đầu vào | Phát hiện lỗi vòng đời và trạng thái bị mất |

Đây không phải yêu cầu tạo mọi tổ hợp tích Descartes. Nếu có 4 trục với 5 giá trị, kiểm tra 625 tổ hợp không phải mục tiêu tự thân. Chọn các ô có rủi ro đáng kể, ghi rõ ô chưa kiểm tra và bổ sung qua nhiều vòng.

Đừng coi bảng này là một phép lấy mẫu đại diện dân số. Mục đích vòng nhỏ là tìm và hiểu rào cản. Nếu cần ước lượng tỷ lệ cho quần thể hoặc so sánh có độ tin cậy thống kê, phải có thiết kế nghiên cứu, cách lấy mẫu và phân tích thích hợp riêng.

### 3.3 Người tham gia là chuyên gia về trải nghiệm của họ

Cho người tham gia mô tả cách dùng quen thuộc, lựa chọn thiết bị và cách giao tiếp. Hỏi trước khi chạm hoặc thay đổi thiết lập. Người hỗ trợ do họ chọn có thể tham gia theo thỏa thuận; cần ghi rõ ai thực hiện phần nào, không giả định mọi hỗ trợ làm dữ liệu “kém giá trị”.

Không bắt người không dùng công nghệ hỗ trợ phải dùng thử vài phút rồi coi đó là mô phỏng trải nghiệm của người đã sử dụng lâu năm. Không bịt mắt, tắt phương tiện hỗ trợ thiết yếu hoặc đưa ra kích thích khó chịu để “thử giới hạn”. Chế độ grayscale hay muted là một phép kiểm tra tín hiệu cụ thể của sản phẩm, không thay thế sự tham gia của cộng đồng.

W3C khuyến khích đưa người có nhu cầu tiếp cận vào quá trình thiết kế sớm và liên tục, đồng thời lưu ý tính đa dạng trong kinh nghiệm, công cụ và cách thích nghi. Bài áp dụng tư tưởng đó vào vòng lặp nguyên mẫu game, không sao chép một quy trình web sang engine. [W3C WAI: Involving Users in Web Projects](https://www.w3.org/WAI/planning/involving-users/).

## 4. Biến câu hỏi thành nhiệm vụ và dấu hiệu có thể kiểm tra

### 4.1 Nhiệm vụ nói về mục tiêu, không tiết lộ lời giải

Không nên ghi: “Nhấn Escape, xuống hai dòng, chọn nút tăng cỡ chữ rồi bấm Apply.”

Một đề bài tốt hơn: “Hãy điều chỉnh phần chữ để bạn muốn tiếp tục chơi, rồi quay lại khu vườn. Bạn có thể dùng cách điều khiển quen thuộc và có thể bỏ qua nếu không muốn.”

Lời giải từng bước che mất câu hỏi “có tìm và sử dụng được cài đặt không?”. Mặt khác, giải thích luật chơi cơ bản đã nằm trong phạm vi chuẩn bị thì không phải gian lận. Ghi trước đâu là hướng dẫn nền tảng, đâu là gợi ý trong nhiệm vụ.

### 4.2 Hồ sơ nhiệm vụ tối thiểu

| Thuộc tính | Ví dụ |
|---|---|
| taskId | menu |
| Câu hỏi | Người chơi có tự tìm tùy chọn và quay lại không? |
| Điểm bắt đầu | Màn chính, không còn hộp thoại, profile cài đặt đã xác định |
| Trạng thái mong đợi | Đã áp dụng lựa chọn của người chơi và trở về đúng màn |
| Cách xác nhận | State đã commit cộng với xác nhận của người tham gia theo cách họ chọn |
| Kênh đầu vào | keyboard theo cấu hình thử, không dùng chuột như đường tắt của người điều phối |
| Tiện nghi đã chuẩn bị | Cỡ chữ ban đầu theo lựa chọn; điều chỉnh vị trí; thời gian làm quen |
| Trợ giúp trong nhiệm vụ | Gợi ý quy trình hoặc chỉ lời giải phải ghi loại, thời điểm và tác động |
| Kết thúc khác | Rào cản; dừng tự nguyện; lỗi thiết bị; chưa bắt đầu |
| Điều kiện dừng | Bất cứ lúc nào người tham gia muốn dừng; ngoài ra dừng khi có lỗi hoặc rủi ro bất ngờ |
| Cấu hình bằng chứng | build, preset, device/adapter, ngôn ngữ và phương thức thử đã khóa |

Một preset chữ lớn trong bài chỉ là mã điều kiện. Phiên thật phải ghi đủ thuộc tính tái hiện cần thiết: độ phân giải, scaling của game/hệ điều hành, font, phiên bản và thiết lập liên quan. Không lưu cả định danh máy cá nhân chỉ để có thể ghi “laptop Windows”.

### 4.3 Kết quả không phải một bit pass/fail

- **COMPLETE + NONE:** Đạt mục tiêu theo tiêu chí, không có gợi ý trong nhiệm vụ.
- **COMPLETE + PROCEDURE:** Hoàn thành sau một lời nhắc quy trình đã quy định.
- **COMPLETE + SOLUTION:** Hoàn thành sau khi được chỉ lời giải hoặc đường thao tác.
- **BARRIER:** Có bằng chứng mục tiêu bị chặn trong điều kiện này, ghi mã vấn đề có thể tái hiện.
- **STOP:** Người tham gia chọn dừng; không suy ra nguyên nhân nếu chưa có bằng chứng và quyền sử dụng.
- **TECHNICAL:** Môi trường thử không cho quan sát hợp lệ, chẳng hạn adapter không nhận đầu vào.
- **NOT_STARTED:** Nhiệm vụ chưa được bắt đầu; không thay bằng thời gian 0 hay coi là thành công.

Dùng thiết bị hỗ trợ, người phiên dịch hoặc điều chỉnh chỗ ngồi đã thống nhất không tự động biến một lượt thành “có gợi ý”. Trường help chỉ nói về can thiệp của người điều phối vào cách giải nhiệm vụ trong mô hình của bài. Mỗi nghiên cứu phải định nghĩa điều này trước.

Không bắt người tham gia phải thất bại nhiều lần để “xác nhận” một rào cản. Khi một lỗi rõ đã xuất hiện, dừng và tái hiện trên bản nội bộ nếu phù hợp. Một dòng STOP vẫn có thể đi cùng ghi nhận rào cản riêng đã được cho phép; không đổi STOP thành BARRIER chỉ để thuận thống kê.

## 5. Đồng ý tham gia, tiện nghi và dữ liệu tối thiểu

### 5.1 Chuẩn bị trước khi có dữ liệu

Thông tin mời và đồng ý cần dùng ngôn ngữ, phương thức mà người tham gia tiếp cận được. Tài liệu phải nói rõ mục tiêu, hoạt động dự kiến, ai quan sát, những dữ liệu nào được lưu, ai có quyền xem, khi nào xóa và liên hệ thế nào nếu muốn dừng hoặc hỏi về dữ liệu.

Tách việc đồng ý tham gia, đồng ý dùng dữ liệu cho phân tích và đồng ý ghi âm/ghi hình. Không ghi hình mặc định rồi xin phép sau. Từ chối ghi hình không có nghĩa từ chối phiên nếu đã có phương án ghi chép phù hợp. Đừng dùng thù lao để ép người tham gia phải hoàn thành mọi nhiệm vụ; giải thích thỏa thuận trước và tôn trọng thời gian họ dành ra.

Tài liệu GOV.UK về đồng ý có thông tin hữu ích cho việc chuẩn bị nghiên cứu, nhưng các nghĩa vụ cụ thể của dự án phải được tổ chức phụ trách quyền riêng tư/pháp lý kiểm tra theo bối cảnh. Bài không đưa tư vấn pháp lý và không biến một biểu mẫu mẫu thành sự tuân thủ tự động. [GOV.UK: Getting informed consent for user research](https://www.gov.uk/service-manual/user-research/getting-users-consent-for-research).

### 5.2 Một đoạn mở đầu có thể điều chỉnh

“Chúng tôi đang xem thiết kế trò chơi có tạo rào cản nào không, không đánh giá bạn. Bạn có thể chọn cách giao tiếp, xin nghỉ, bỏ một nhiệm vụ hoặc dừng mà không cần nêu lý do. Trước khi bắt đầu, chúng tôi sẽ cùng xác nhận dữ liệu nào được giữ lại. Nếu có điều gì không muốn được ghi chép, hãy báo theo cách thuận tiện cho bạn.”

Đây là nội dung chuẩn bị cho người học, không phải tin nhắn đã được gửi cho bất kỳ ai. Thông tin về thù lao, người quan sát và lưu giữ phải bổ sung theo kế hoạch thực tế trước khi dùng.

### 5.3 Phân biệt dừng phiên và rút quyền dùng dữ liệu

Hai yêu cầu khác nhau:

1. “Tôi muốn dừng ở đây nhưng các ghi nhận vừa rồi vẫn có thể dùng theo thỏa thuận.”
2. “Tôi không muốn dùng dữ liệu của mình nữa.”

Không diễn giải yêu cầu thứ nhất thành bắt buộc xóa, cũng không giữ dữ liệu sau yêu cầu thứ hai mà không xử lý theo quy trình đã thông báo. Hỏi một câu rõ, không ép giải thích, và chuyển yêu cầu cho người có trách nhiệm. Trong mô hình học tập, withdraw xóa toàn bộ các lượt trong bộ nhớ của mã người tham gia và chặn thêm dữ liệu bằng mã đó.

Mô hình không xóa được recording, bản sao, backup hoặc tài liệu ngoài chương trình. Thực tế cần một danh mục nơi dữ liệu tồn tại và quy trình xử lý có người phụ trách. Không hứa “đã xóa hoàn toàn” chỉ vì một mảng JavaScript không còn phần tử.

### 5.4 Thu ít hơn, nhưng đủ để sửa lỗi

Tách dữ liệu liên hệ/đặt lịch khỏi kết quả kỹ thuật. Dùng mã giả không liên quan gamer tag thật; giữ bảng nối ở nơi được kiểm soát nếu thực sự cần. Chỉ giữ những thuộc tính cấu hình phục vụ tái hiện. Không đưa tên, email, chẩn đoán hay lời kể riêng tư vào log engine.

Khi chia sẻ trong nhóm, một ô chỉ có một người cùng một cấu hình hiếm vẫn có thể nhận diện được dù đã bỏ tên. Mã giả không đồng nghĩa ẩn danh. Báo cáo của mã bên dưới loại pid khỏi đầu ra nhưng **không tự chứng minh dữ liệu đã ẩn danh**. Cần rà soát đối tượng nhận và nội dung kết hợp trước khi chia sẻ.

Hướng dẫn GOV.UK phân biệt dữ liệu phiên, thông tin người tham gia, quyền truy cập và việc chia sẻ trích xuất. Bài dùng đó làm điểm kiểm tra quản trị, không áp đặt thời hạn lưu giữ của một cơ quan lên mọi dự án game. [GOV.UK: Managing user research data and participant privacy](https://www.gov.uk/service-manual/user-research/managing-user-research-data-participant-privacy).

## 6. Điều phối một phiên mà không che rào cản

### 6.1 Chạy pilot nội bộ trước

Trước khi mời ai, thử build, tài khoản giả, đường thoát và cách khôi phục. Sửa lỗi nghiêm trọng đã biết trước thay vì bắt người tham gia đi qua nó để có video. Kiểm tra cả buổi từ thông tin mời, vào phòng/cuộc gọi, đọc nội dung đồng ý, cấu hình máy đến rời phiên.

Pilot với đồng nghiệp kiểm tra quy trình và công cụ, không thay thế bằng chứng trải nghiệm của những người dùng có nhu cầu khác. Ghi tách pilot khỏi kết quả chính. Với thử từ xa, thông báo phần mềm/phần cứng cần có nhưng đừng tự cài hay đổi quyền trên máy cá nhân của người tham gia.

### 6.2 Trình tự khuyến nghị

1. **Xác nhận lựa chọn:** cách giao tiếp, phương thức nghỉ/dừng và phạm vi dữ liệu.
2. **Làm quen:** cho xem môi trường không tính điểm, giữ thiết lập hỗ trợ đã chọn.
3. **Nhận nhiệm vụ:** đọc mục tiêu theo cách tiếp cận được, xác nhận hiểu mục tiêu mà không tiết lộ lời giải.
4. **Quan sát:** ghi sự kiện, can thiệp và điều kiện; không suy diễn “thiếu cố gắng”.
5. **Nếu có khó khăn:** hỏi muốn tiếp tục, nghỉ, bỏ qua hay dừng; không yêu cầu chứng minh giới hạn.
6. **Kết thúc lượt:** xác nhận trạng thái, nhận xét theo cách người tham gia muốn và hỏi điều gì nên thay đổi.
7. **Kết thúc phiên:** giải thích bước tiếp theo và nhắc cách liên hệ/xử lý dữ liệu theo thỏa thuận.

Không buộc vừa chơi vừa nói nếu việc đó làm tăng gánh nặng. Có thể quan sát yên lặng rồi hỏi lại, dùng câu hỏi viết hoặc một cách khác được chọn. Nếu thay phương thức điều phối, ghi vào mô tả nghiên cứu thay vì giả vờ mọi lượt có điều kiện y hệt.

Xbox có tài nguyên đào tạo thái độ giao tiếp trong cộng đồng chơi game và người khuyết tật; đó là tài liệu giúp nhóm chuẩn bị tương tác tôn trọng, không phải kịch bản chuẩn duy nhất cho mọi người. [Xbox: Disability Etiquette](https://docs.xbox.com/build/game-principles/accessibility/etiquette).

### 6.3 Các nhánh xử lý cần viết sẵn

- Không có sự đồng ý rõ: không bắt đầu thu dữ liệu.
- Không thể truy cập trang đồng ý: sửa cách cung cấp thông tin, không bấm thay để “qua bước”.
- Thiết bị hỗ trợ không tương thích với thiết lập thử: hỏi lựa chọn, ghi sự cố thiết lập nếu được phép; không ghi là người chơi không làm được.
- Người tham gia chọn dừng: dừng ngay tương tác thử, không tiếp tục đồng hồ như một bài thất bại.
- Build hỏng hoặc không thấy trạng thái nhiệm vụ: đánh dấu TECHNICAL, giữ lỗi riêng nếu cần, không bù số liệu.
- Một người tìm ra cách vòng qua rào cản: ghi cả cách vòng qua và chi phí, không tự đóng lỗi cho tất cả.
- Người điều phối đã gợi ý: giữ thông tin đó và tách kết quả, không sửa lịch sử cho bảng đẹp hơn.

```mermaid
flowchart TD
    A["Câu hỏi và phạm vi build"] --> B["Rà soát kỹ thuật, sửa rào cản đã biết"]
    B --> C["Chọn nhiệm vụ và ma trận nhu cầu, thiết bị"]
    C --> D["Chuẩn bị thông tin, tiện nghi và pilot"]
    D --> E{"Có đồng ý và phương án tham gia phù hợp?"}
    E -->|"Không"| F["Không thu dữ liệu; sửa quy trình hoặc kết thúc"]
    E -->|"Có"| G["Nhiệm vụ tự nguyện, cấu hình đã ghi"]
    G --> H{"Tiếp tục, nghỉ hay dừng?"}
    H -->|"Nghỉ"| I["Dừng thời gian hoạt động; xác nhận trước khi tiếp tục"]
    I --> H
    H -->|"Dừng"| J["Kết thúc lượt; hỏi riêng phạm vi sử dụng dữ liệu"]
    H -->|"Tiếp tục"| K["Ghi kết quả, can thiệp và bằng chứng tối thiểu"]
    J --> L{"Còn quyền phân tích dữ liệu?"}
    K --> L
    L -->|"Không"| M["Loại dữ liệu theo quy trình; không tự công bố"]
    L -->|"Có"| N["Tổng hợp theo build, nhiệm vụ và cấu hình"]
    N --> O["Sửa lỗi; kiểm tra lại đúng điều kiện và hồi quy"]
    O --> A
```

## 7. Ví dụ hoàn chỉnh: kế hoạch Vườn Nhỏ và dữ liệu giả lập

### 7.1 Đầu vào của ca

Vườn Nhỏ có ba nhiệm vụ:

- **menu:** mở phần tùy chọn, áp dụng lựa chọn chữ và quay lại đúng màn.
- **water:** dùng thao tác đã chọn để tưới một cây ảo và xem xác nhận.
- **confirm:** nhận biết cây đã được tưới, đọc hoặc nhận tín hiệu xác nhận rồi tiếp tục.

Ba mã cấu hình trong ca là keyboard, switch và large_text. Chúng là preset đã chuẩn bị, không phải nhóm chẩn đoán. Build r1 là bản đầu; r2 là bản sửa. Lượt r2 được tách ra để không gộp dữ liệu trước/sau. Dữ liệu này chỉ là một bài toán phân tích, không phải báo cáo về người thật.

| Lượt | Mã giả lập | Build | Nhiệm vụ / cấu hình | Kết quả | Gợi ý | Thời gian hoạt động |
|---|---|---|---|---|---|---|
| a1 | P01 | r1 | menu / keyboard | COMPLETE | NONE | 12.000 ms |
| a2 | P02 | r1 | menu / keyboard | COMPLETE | SOLUTION | 25.000 ms |
| a3 | P03 | r1 | water / switch | BARRIER, FOCUS_LOST | NONE | 30.000 ms |
| a4 | P04 | r1 | confirm / large_text | STOP | NONE | 7.000 ms |
| a5 | P05 | r1 | menu / large_text | TECHNICAL | NONE | Không có số hợp lệ |
| a6 | P03 | r2 | water / switch | COMPLETE | NONE | 24.000 ms |
| a7 | P04 | r2 | confirm / large_text | COMPLETE | NONE | 9.000 ms |

Kế hoạch còn có ô **r2 / menu / large_text**, nhưng chưa có lượt nào. Ô thiếu này phải hiện trong báo cáo.

Trước khi rút dữ liệu của ai, có 7 lượt, 5 mã người tham gia giả lập và 7 ô kế hoạch. Đừng gọi 7 lượt là 7 người. P03 và P04 xuất hiện ở hai build; điều đó cũng có thể mang hiệu ứng đã làm quen nhiệm vụ.

### 7.2 Đầu ra cần tạo

Một bảng theo **build + task + config** với số lượt quan sát, số mã người tham gia, số lượt hoàn thành không/có gợi ý, rào cản, dừng, sự cố và trung vị thời gian của lượt hoàn thành không gợi ý.

Sản phẩm hoàn chỉnh của ca gồm ma trận và bảy lượt đầu vào ở mục này, hợp đồng dữ liệu ở mục 8, chương trình tự chứa cùng JSON đối chiếu ở mục 9 và quyết định sửa/kiểm tra lại ở mục 10–11. Khi chạy fixture nguyên bản, phải giữ 7 lượt từ 5 mã giả, một ô hoàn toàn chưa có dữ liệu và ba ô chưa có kết quả evaluated; sau khi rút P02 còn 6 lượt, chứ không sửa kết quả cũ thành thành công.

Bảng không tự có cột “game đạt khả năng tiếp cận”. Ô có dữ liệu rỗng giữ null cho trung vị, không đổi thành 0. Chỉ sau khi đọc bằng chứng và giới hạn phạm vi, nhóm mới viết kết luận sản phẩm.

### 7.3 Vì sao chọn thiết kế này?

1. **Khóa ô kế hoạch:** lỗi chính tả cấu hình bị từ chối, không âm thầm tạo một nhóm phân tích mới.
2. **Giữ kết quả dừng/sự cố:** không biến việc thiếu quan sát thành một chiến thắng hoặc loại bỏ để tỷ lệ đẹp hơn.
3. **Tách gợi ý:** người điều phối chỉ lời giải không được tính là cùng loại bằng chứng với tự tìm cách làm.
4. **Tách phiên bản:** một bản sửa không “làm sạch” rào cản đã quan sát ở bản trước.
5. **Không xuất pid trong bảng:** giảm dữ liệu tiết lộ trong báo cáo, nhưng vẫn phải rà soát rủi ro nhận diện ô nhỏ.
6. **Kiểm tra trước khi ghi:** một payload sai không để lại nửa lượt trong sổ.
7. **Rút quyền có hiệu lực trên mô hình:** xóa dữ liệu của mã đó và ngăn vô tình thêm lại bằng cùng mã.

### 7.4 Những điều ca này cố tình không làm

Không định danh người thật, không kết nối bảng đặt lịch, không lưu tệp, không ghi âm/hình và không đăng báo cáo. Nó không biết một hành động đã được nhìn thấy hay hiểu. Nhãn BARRIER là kết quả do người đánh giá có bằng chứng đưa vào, không do chương trình tự chẩn đoán.

Thời gian activeMs phải đến từ quy trình quan sát đã định nghĩa. Với nghỉ, có thể tổng thời gian của các đoạn hoạt động được tính trên cùng đồng hồ đơn điệu; ghi rõ cách trừ nghỉ, hướng dẫn và tải máy. Không lấy chênh lệch giữa đồng hồ máy người điều phối và thiết bị người chơi. Các số trong bảng đã là đầu vào giả lập, không phải đo thực tế.

## 8. Hợp đồng dữ liệu và quyền hạn của công cụ

### 8.1 Phân biệt đồng ý và dữ liệu thử

Mô hình có ba cờ: participate, analysis và recording. Nó chỉ nhận kết quả vào sổ phân tích khi participate và analysis đang true. recording có thể false mà không chặn một dòng tổng hợp hợp lệ.

**Quan trọng:** Chương trình không có trình ghi hình. Một cờ false trong đây không thể ngăn phần mềm họp, hệ điều hành hoặc người quan sát chụp màn hình. Quy trình thật phải điều khiển các nơi thu dữ liệu khác; không được coi biến này là một hệ thống bảo vệ quyền riêng tư hoàn chỉnh.

Thay đổi phạm vi đồng ý không được xử lý bằng cách ghi đè một cờ tùy tiện giữa phiên. Ví dụ đơn giản chỉ hỗ trợ cấp một lần hoặc rút; muốn tham gia lại cần một kế hoạch/phiên mới với thỏa thuận rõ. Không tạo mã mới để lách yêu cầu đã rút dữ liệu.

### 8.2 Mỗi trường đều phải có mục đích

| Trường | Mục đích | Kiểm tra trong ví dụ |
|---|---|---|
| id | Mã lượt, chống nhập hai lần | Duy nhất trong sổ |
| pid | Nối quyền phân tích với các lượt của một mã giả | Có quyền hiện hành; không xuất trong report |
| build, task, config | Khóa ô đánh giá | Phải có trong kế hoạch |
| outcome | Giữ loại bằng chứng | Một trong năm trạng thái |
| help | Can thiệp giải nhiệm vụ | NONE, PROCEDURE hoặc SOLUTION |
| activeMs | Thời gian theo hợp đồng | Số nguyên không âm hoặc null đúng loại |
| barrier | Mã vấn đề đã xác minh | Chỉ có cho BARRIER |
| Trường lạ | Không có mục đích trong mô hình | Từ chối, kể cả realName |

Danh sách trường chặt giảm việc vô tình chuyển ghi chú nhạy cảm vào API. Nhưng một chuỗi “mã” vẫn có thể bị lạm dụng để nhét tên người. Kiểm tra định dạng không đọc được ý nghĩa và không thay đào tạo/nghiệp vụ.

### 8.3 Bất biến và giới hạn bộ nhớ

- Không có quyền phân tích: không giữ dòng.
- Dòng không hợp lệ: không đổi sổ.
- Mã lượt đã có: không ghi đè, không cộng đôi.
- Hai lượt của cùng pid trong một ô: hai lượt, một người; không độc lập.
- Lượt không quan sát được: không có median bằng 0.
- Rút pid: các lượt trong sổ bị xóa; gọi lại không làm lỗi.
- maxRows là ngân sách nhỏ cho fixture. Tập consent và tombstone không phải dịch vụ lưu vô hạn; phiên thật cần chính sách vòng đời cho toàn bộ trạng thái.

Tombstone trong ví dụ là tập mã đã rút để chặn nhập lại. Nó vẫn là dữ liệu liên quan tới mã giả và không được tuyên bố đã xóa mọi dấu vết. Cần quy định mục đích, quyền truy cập và thời hạn thích hợp riêng cho thông tin tối thiểu giữ để tôn trọng lựa chọn.

## 9. Thực hành chạy được: kiểm tra một sổ kết quả giả lập

Dán toàn bộ mã vào một tệp JavaScript riêng do bạn tự tạo, chẳng hạn study-demo.cjs, rồi chạy bằng Node.js có hỗ trợ private fields và structuredClone. Mã chỉ chạy trong bộ nhớ, không gửi mạng, không truy cập thiết bị và không thu dữ liệu người thật. Lệnh ví dụ: node study-demo.cjs.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(v) { checks++; assert.ok(v); }
function eq(a, b) { checks++; assert.deepEqual(a, b); }
function rejects(fn) { checks++; assert.throws(fn); }
const OUTCOMES = ["COMPLETE", "BARRIER", "STOP", "TECHNICAL", "NOT_STARTED"];
const HELP = ["NONE", "PROCEDURE", "SOLUTION"];
const FIELDS = ["id", "pid", "build", "task", "config", "outcome",
  "help", "activeMs", "barrier"];
function requireKeys(o, keys) {
  if (!o || Object.getPrototypeOf(o) !== Object.prototype ||
      Object.keys(o).sort().join(",") !== [...keys].sort().join(",")) {
    throw Error("Invalid fields");
  }
}
function id(v) {
  if (typeof v !== "string" || !/^[A-Za-z0-9_-]{1,32}$/.test(v)) {
    throw Error("Invalid ID");
  }
}
function cellKey(v) { return [v.build, v.task, v.config].join("/"); }
function median(values) {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a,b) => a-b);
  const i = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[i] : sorted[i-1] + (sorted[i] - sorted[i-1]) / 2;
}
class Study {
  #consents = new Map();
  #withdrawn = new Set();
  #rows = new Map();
  #cells;
  #maxRows;
  constructor(cells, maxRows = 100) {
    if (!Array.isArray(cells) || cells.length === 0 ||
        !Number.isSafeInteger(maxRows) || maxRows < 1) throw Error("Invalid plan");
    const mapped = cells.map(c => {
      requireKeys(c, ["build", "task", "config"]);
      Object.values(c).forEach(id);
      return [cellKey(c), Object.freeze({...c})];
    });
    if (new Set(mapped.map(x => x[0])).size !== mapped.length) {
      throw Error("Duplicate plan cell");
    }
    this.#cells = new Map(mapped);
    this.#maxRows = maxRows;
  }
  consent(pid, scopes) {
    id(pid);
    requireKeys(scopes, ["participate", "analysis", "recording"]);
    if (Object.values(scopes).some(v => typeof v !== "boolean")) {
      throw Error("Consent is not boolean");
    }
    if (this.#withdrawn.has(pid) || this.#consents.has(pid)) {
      throw Error("Consent already closed or granted");
    }
    if (!scopes.participate) return false;
    this.#consents.set(pid, Object.freeze({...scopes}));
    return true;
  }
  append(row) {
    requireKeys(row, FIELDS);
    [row.id, row.pid, row.build, row.task, row.config].forEach(id);
    const scopes = this.#consents.get(row.pid);
    if (!scopes?.participate || !scopes.analysis) {
      throw Error("No current permission for analysis");
    }
    if (!this.#cells.has(cellKey(row))) throw Error("Unplanned cell");
    if (!OUTCOMES.includes(row.outcome) || !HELP.includes(row.help)) {
      throw Error("Invalid outcome/help");
    }
    if (row.activeMs !== null &&
        (!Number.isSafeInteger(row.activeMs) || row.activeMs < 0)) {
      throw Error("Invalid active duration");
    }
    if (["COMPLETE", "BARRIER"].includes(row.outcome) && row.activeMs === null) {
      throw Error("Evaluated attempt needs a duration");
    }
    if (["TECHNICAL", "NOT_STARTED"].includes(row.outcome) &&
        (row.activeMs !== null || row.help !== "NONE")) {
      throw Error("No valid task timing/help for unobserved attempt");
    }
    if (row.outcome === "BARRIER") {
      id(row.barrier);
    } else if (row.barrier !== null) {
      throw Error("Barrier code requires BARRIER outcome");
    }
    if (this.#rows.has(row.id)) throw Error("Duplicate attempt ID");
    if (this.#rows.size >= this.#maxRows) throw Error("Row budget reached");
    // Validate every field before mutating the ledger.
    this.#rows.set(row.id, Object.freeze({...row}));
  }
  withdraw(pid) {
    id(pid);
    let removed = 0;
    for (const [key, row] of this.#rows) {
      if (row.pid === pid) { this.#rows.delete(key); removed++; }
    }
    this.#consents.delete(pid);
    this.#withdrawn.add(pid);
    return removed;
  }
  report() {
    const rows = [...this.#rows.values()];
    const cells = [...this.#cells.entries()].map(([key, plan]) => {
      const rs = rows.filter(r => cellKey(r) === key);
      const count = o => rs.filter(r => r.outcome === o).length;
      const unassisted = rs.filter(r =>
        r.outcome === "COMPLETE" && r.help === "NONE");
      const assisted = rs.filter(r =>
        r.outcome === "COMPLETE" && r.help !== "NONE");
      return {
        ...plan,
        observed: rs.length,
        participants: new Set(rs.map(r => r.pid)).size,
        evaluated: count("COMPLETE") + count("BARRIER"),
        unassisted: unassisted.length,
        assisted: assisted.length,
        barriers: count("BARRIER"),
        stopped: count("STOP"),
        technical: count("TECHNICAL"),
        notStarted: count("NOT_STARTED"),
        unassistedMedianMs: median(unassisted.map(r => r.activeMs))
      };
    });
    return {
      evidence: "SYNTHETIC_FIXTURE_ONLY",
      retainedTrials: rows.length,
      distinctParticipants: new Set(rows.map(r => r.pid)).size,
      cells
    };
  }
}
const plan = [
  {build:"r1", task:"menu", config:"keyboard"},
  {build:"r1", task:"water", config:"switch"},
  {build:"r1", task:"confirm", config:"large_text"},
  {build:"r1", task:"menu", config:"large_text"},
  {build:"r2", task:"water", config:"switch"},
  {build:"r2", task:"confirm", config:"large_text"},
  {build:"r2", task:"menu", config:"large_text"}
];
const fixture = [
  {id:"a1", pid:"P01", build:"r1", task:"menu", config:"keyboard",
   outcome:"COMPLETE", help:"NONE", activeMs:12000, barrier:null},
  {id:"a2", pid:"P02", build:"r1", task:"menu", config:"keyboard",
   outcome:"COMPLETE", help:"SOLUTION", activeMs:25000, barrier:null},
  {id:"a3", pid:"P03", build:"r1", task:"water", config:"switch",
   outcome:"BARRIER", help:"NONE", activeMs:30000, barrier:"FOCUS_LOST"},
  {id:"a4", pid:"P04", build:"r1", task:"confirm", config:"large_text",
   outcome:"STOP", help:"NONE", activeMs:7000, barrier:null},
  {id:"a5", pid:"P05", build:"r1", task:"menu", config:"large_text",
   outcome:"TECHNICAL", help:"NONE", activeMs:null, barrier:null},
  {id:"a6", pid:"P03", build:"r2", task:"water", config:"switch",
   outcome:"COMPLETE", help:"NONE", activeMs:24000, barrier:null},
  {id:"a7", pid:"P04", build:"r2", task:"confirm", config:"large_text",
   outcome:"COMPLETE", help:"NONE", activeMs:9000, barrier:null}
];
function makeStudy(order = fixture, max = 100) {
  const s = new Study(plan, max);
  for (const pid of ["P01", "P02", "P03", "P04", "P05"]) {
    s.consent(pid, {participate:true, analysis:true, recording:false});
  }
  for (const row of order) s.append(row);
  return s;
}
const study = makeStudy();
const base = study.report();
eq(base.retainedTrials, 7);
eq(base.distinctParticipants, 5);
eq(base.cells[0].unassisted, 1);
eq(base.cells[0].assisted, 1);
eq(base.cells[0].unassistedMedianMs, 12000);
eq(base.cells[1].barriers, 1);
eq(base.cells[2].evaluated, 0); // STOP is not a completed or barrier result.
eq(base.cells[2].stopped, 1);
eq(base.cells[3].technical, 1);
eq(base.cells[3].unassistedMedianMs, null);
eq(base.cells[6].observed, 0); // No data is not zero barriers established.
eq(base.cells[6].unassistedMedianMs, null);
ok(!JSON.stringify(base).includes("P01")); // IDs omitted, not anonymity proved.
eq(median([]), null);
eq(median([10, 30]), 20);
eq(median([40, 10, 30]), 30);
eq(study.withdraw("P02"), 1);
eq(study.withdraw("P02"), 0);
eq(study.report().retainedTrials, 6);
eq(study.report().cells[0].assisted, 0);
rejects(() => study.append({...fixture[1], id:"retry"}));
rejects(() => study.consent("P02",
  {participate:true, analysis:true, recording:false}));
const before = study.report();
for (const bad of [
  {...fixture[0], id:"bad1", realName:"DO_NOT_COLLECT"},
  {...fixture[0], id:"bad2", activeMs:-1},
  {...fixture[0], id:"bad3", activeMs:NaN},
  {...fixture[0], id:"bad4", activeMs:null},
  {...fixture[0], id:"bad5", outcome:"UNKNOWN"},
  {...fixture[0], id:"bad6", config:"unplanned"},
  {...fixture[0], id:"bad7", outcome:"BARRIER", barrier:null},
  {...fixture[0], id:"bad8", barrier:"FOCUS_LOST"},
  {...fixture[0], id:"bad9", pid:"P99"},
  {...fixture[0], id:"bad10", outcome:"TECHNICAL"},
  {...fixture[0], id:"bad11", outcome:"NOT_STARTED", activeMs:null,
    help:"PROCEDURE"},
  {...fixture[0], id:"bad12", activeMs:1.5}
]) {
  rejects(() => study.append(bad));
  eq(study.report(), before);
}
rejects(() => study.append(fixture[0]));
eq(study.report(), before);
const denied = new Study(plan);
eq(denied.consent("D1",
  {participate:false, analysis:false, recording:false}), false);
rejects(() => denied.append({...fixture[0], pid:"D1"}));
eq(denied.report().retainedTrials, 0);
const privateOnly = new Study(plan);
ok(privateOnly.consent("D2",
  {participate:true, analysis:false, recording:false}));
rejects(() => privateOnly.append({...fixture[0], pid:"D2"}));
eq(privateOnly.report().retainedTrials, 0);
const limited = new Study(plan, 1);
limited.consent("P01", {participate:true, analysis:true, recording:false});
limited.append(fixture[0]);
rejects(() => limited.append({...fixture[0], id:"overflow"}));
eq(limited.report().retainedTrials, 1);
rejects(() => new Study([...plan, plan[0]]));
rejects(() => new Study(plan, 0));
const input = structuredClone(fixture[0]);
const isolated = makeStudy([]);
isolated.append(input);
input.activeMs = 999999;
eq(isolated.report().cells[0].unassistedMedianMs, 12000);
const reportCopy = isolated.report();
reportCopy.cells[0].unassisted = 900;
eq(isolated.report().cells[0].unassisted, 1);
for (let shift = 0; shift < fixture.length; shift++) {
  const rotated = [...fixture.slice(shift), ...fixture.slice(0, shift)];
  eq(makeStudy(rotated).report(), base);
}
for (let ms = 0; ms <= 1000; ms += 10) {
  const s = makeStudy([]);
  s.append({...fixture[0], activeMs:ms});
  eq(s.report().cells[0].unassistedMedianMs, ms);
  eq(s.withdraw("P01"), 1);
  eq(s.report().retainedTrials, 0);
}
console.log(JSON.stringify({
  evidence:base.evidence, checks,
  trialsBeforeWithdrawal:base.retainedTrials,
  distinctSyntheticParticipants:base.distinctParticipants,
  emptyCells:base.cells.filter(c => c.observed === 0).length,
  unevaluatedCells:base.cells.filter(c => c.evaluated === 0).length,
  trialsAfterWithdrawal:study.report().retainedTrials
}, null, 2));

```

Kết quả mong đợi:

```json
{
  "evidence": "SYNTHETIC_FIXTURE_ONLY",
  "checks": 370,
  "trialsBeforeWithdrawal": 7,
  "distinctSyntheticParticipants": 5,
  "emptyCells": 1,
  "unevaluatedCells": 3,
  "trialsAfterWithdrawal": 6
}
```

### 9.1 Đọc đúng ba ô chưa có đánh giá nhiệm vụ

Trước khi rút P02:

- r1 / confirm / large_text có STOP: đã có một lượt được ghi, nhưng không có kết quả hoàn thành/rào cản theo định nghĩa evaluated.
- r1 / menu / large_text có TECHNICAL: môi trường chưa cung cấp quan sát nhiệm vụ hợp lệ.
- r2 / menu / large_text chưa có dữ liệu: observed bằng 0.

Cả ba có evaluated bằng 0 nhưng lý do khác nhau. Không đặt cả ba vào một cột “không có vấn đề”. Cũng không ghi tất cả thành “người chơi thất bại”.

### 9.2 “370 checks” thật sự kiểm tra gì?

Các assertions kiểm tra việc phân loại, trung vị, phép rút dữ liệu trong RAM, từ chối trường lạ, ngân sách hàng, chống dữ liệu sửa từ bên ngoài và bất biến khi đổi thứ tự nhập. Vòng kiểm tra thời gian từ 0 đến 1.000 ms chỉ xác minh công thức trung vị và xóa lượt.

Chúng **không** kiểm tra 370 người, 370 cấu hình hỗ trợ, độ rõ của chữ hay tính hiệu quả của thiết bị. Đầu ra SYNTHETIC_FIXTURE_ONLY là dấu nhắc về nguồn dữ liệu, không phải tính năng phát hiện mọi dữ liệu giả trong sản phẩm.

### 9.3 Chọn mẫu số trước khi kể câu chuyện

Trong ô r1/menu/keyboard, có hai lượt hoàn thành: một không gợi ý và một cần lời giải. Có thể báo “1/2 lượt hoàn thành không gợi ý trong ô này”. Đừng viết “50% người dùng bàn phím dùng được game”: hai mã giả không phải mẫu đại diện, và nhiệm vụ chỉ là menu.

Một báo cáo tốt thường giữ số đếm rõ thay vì một tỷ lệ lớn duy nhất. Với các ô rất nhỏ, tỷ lệ cho cảm giác chính xác giả. Khi so thời gian, cùng nhiệm vụ, tiêu chí, phương thức điều phối và cấu hình vẫn chưa đủ để loại tác động luyện tập, thứ tự hay khác biệt giữa người.

## 10. Từ quan sát thành lỗi có thể sửa

### 10.1 Mẫu lỗi không đổ trách nhiệm cho người tham gia

**Tiêu đề:** Focus của menu tưới mất sau khi đóng hộp thông tin bằng switch.

**Môi trường:** Build r1, preset switch được mô tả trong hồ sơ phiên, ngôn ngữ vi, cảnh thử đã khóa. Chỉ thêm thông tin thiết bị/adapter cần tái hiện.

**Tiền điều kiện:** Focus đang ở nút “Tưới”, người chơi đã mở và đóng hộp trợ giúp.

**Quan sát:** Focus không trở lại một phần tử có thể thao tác. Nút xác nhận tiếp theo không có tác dụng trong tình huống đã quan sát.

**Kỳ vọng:** Người chơi có thể xác định và thao tác phần tử đang có focus, tiếp tục hoặc thoát mà không đổi sang chuột.

**Bằng chứng:** Mã lượt, các state transition cần thiết, bản dựng và ghi chú đã được phép lưu. Không đính kèm đoạn quay mặt hay hồ sơ cá nhân nếu không cần.

**Tác động:** Chặn nhiệm vụ tưới theo cấu hình đó; cách vòng qua bằng chuột không đáp ứng điều kiện thử.

**Phạm vi chưa biết:** Chưa biết tình trạng trên tay cầm hoặc các adapter khác.

**Cách kiểm tra lại:** Đóng cùng hộp theo nhiều đường, kiểm tra focus hiển thị và tác dụng thực; sau đó thử hồi quy các điều khiển khác.

XAG 113 mô tả focus luôn được thể hiện và không trôi tới phần tử ẩn/ngoài màn; dùng làm một căn cứ cho kỳ vọng UI này, không dùng để tuyên bố toàn game đạt mọi XAG. [Xbox: UI focus handling](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling).

### 10.2 Tách tác động, mức chắc chắn và độ phổ biến

Một rào cản chặn nhiệm vụ thiết yếu có thể cần sửa ngay dù mới gặp một lần. “Chỉ một người báo” không làm mất giá trị tái hiện. Ngược lại, chỉ một quan sát không cho phép dự đoán bao nhiêu phần trăm cộng đồng sẽ gặp.

Có thể dùng ba trường riêng:

- **Tác động:** chặn; có cách vòng qua tốn công; hoặc làm tăng gánh nặng/thất lạc thông tin.
- **Mức bằng chứng:** tái hiện nội bộ; mới quan sát một lần; nghi do môi trường; chưa rõ nguyên nhân.
- **Phạm vi đã thấy:** ô build/task/config nào, không phải suy diễn theo chẩn đoán.

Đừng gộp chúng thành một “điểm khuyết tật” hay chấm người tham gia. Ưu tiên sửa căn cứ vào hành trình thiết yếu, hậu quả và dữ liệu sản phẩm, không dựa trên việc một nhóm có ít người trong phiên.

### 10.3 Không sửa chỉ bằng thêm một tùy chọn ẩn

Nếu thêm chữ lớn nhưng nút Apply bị ra ngoài màn, vẫn còn rào cản. Nếu thêm hỗ trợ toggle nhưng vào được nó chỉ bằng giữ hai nút, hỗ trợ chưa đến được người cần. Thử từ khởi chạy sạch, phần hướng dẫn ban đầu, đường tới cài đặt, lưu/khôi phục và quay lại chơi.

XAG 101 hữu ích khi xác định hạng mục chữ cần kiểm tra trong build: cỡ chữ thực, lựa chọn hiển thị và sự dễ đọc. Tuy nhiên, đơn vị font danh nghĩa không tự thay cho quan sát chữ đã dựng và trải nghiệm của người chơi. [Xbox: Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display).

## 11. Kiểm tra lại và kết luận có giới hạn

### 11.1 Đóng một lỗi bằng bằng chứng mới, không xóa dữ liệu cũ

Quy trình r1 → sửa → r2 cần:

1. Có lỗi và kỳ vọng cụ thể.
2. Kiểm tra kỹ thuật cho nguyên nhân gốc và đường lỗi liên quan.
3. Chạy lại nhiệm vụ/cấu hình từng bị chặn trên r2.
4. Nếu có người tham gia lại, xin phạm vi phù hợp và ghi nhận tác động đã quen.
5. Kiểm tra cấu hình/hành trình lân cận để phát hiện hồi quy.
6. Lưu quyết định đóng/mở lại với build và bằng chứng, không sửa kết quả r1 thành COMPLETE.

P03 hoàn thành water/switch trên r2 là một tín hiệu sửa đúng trường hợp đã thử. Không có đủ dữ kiện để nói “nhanh hơn 20%”: lượt r1 là rào cản chứ không phải một phép hoàn thành cùng tiêu chí. Cũng không chứng minh mọi người dùng switch sẽ thành công.

### 11.2 Tránh so sánh lệch vì thứ tự

Nếu một người luôn thử A rồi B, B có lợi thế đã biết đường. Có thể đổi thứ tự khi phù hợp, dùng nhiệm vụ tương đương, bổ sung người chưa xem trước hoặc tập trung mô tả rào cản thay vì tối ưu một chỉ số tốc độ.

Không phải mọi lỗi đều cần thí nghiệm A/B. Lỗi focus mất có thể kiểm tra bằng tái hiện trạng thái và một lần thử lại trong phạm vi chấp thuận. Nhưng nếu muốn nói B cải thiện hiệu suất bao nhiêu cho một nhóm người, cần thiết kế mạnh hơn một trace và hai số.

### 11.3 Một đoạn kết luận trung thực cho ca giả lập

“Bộ dữ liệu học tập gồm 7 lượt từ 5 mã người tham gia giả lập. Ở r1, hai lượt menu/keyboard đều hoàn thành nhưng một lượt cần chỉ lời giải; water/switch ghi nhận một rào cản. Một lượt dừng tự nguyện, một sự cố kỹ thuật và một ô r2/menu/large_text chưa có quan sát được giữ riêng. Hai lượt r2 hoàn thành không gợi ý không cho phép suy rộng về toàn game. Sau khi rút P02, sổ mô hình còn 6 lượt; cần tạo lại báo cáo từ dữ liệu còn được sử dụng.”

Đây là cách trình bày bài toán, không phải kết quả nghiên cứu thật. Quyết định phát hành thực tế phải dựa trên nhiều bằng chứng và người có trách nhiệm, không dựa vào hàm report.


## 12. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân hay bị bỏ qua | Cách sửa có thể kiểm tra |
|---|---|---|
| “Game đạt tiếp cận vì không có lỗi tự động” | Nhầm cấu trúc với trải nghiệm | Liệt kê phần máy kiểm tra và phần cần thiết bị/người thật; không gộp kết luận |
| Mời một người rồi gọi là đại diện cả nhóm | Gắn một nhãn với mọi hành vi | Lập ma trận tương tác/kinh nghiệm/bối cảnh và ghi phạm vi mẫu |
| Người điều phối phải cầm chuột giúp | Hỗ trợ ngoài cấu hình thử che lỗi focus | Ghi can thiệp và mở lỗi; không tính cùng loại với tự hoàn thành |
| Dùng AT quen thuộc bị tính là SOLUTION | Nhầm công cụ tiếp cận với chỉ lời giải | Định nghĩa help theo can thiệp giải nhiệm vụ, không theo cơ thể/thiết bị |
| Dừng phiên được ghi là thất bại | Không có trạng thái cho quyền dừng | Giữ STOP riêng, không suy nguyên nhân; hỏi phạm vi sử dụng dữ liệu |
| Adapter hỏng trở thành thời gian rất dài | Chưa xác định sẵn sàng và hợp lệ | Tách TECHNICAL, sửa thiết lập rồi mới có lượt mới |
| Báo cáo chỉ có median của lượt tốt | Bỏ dữ liệu không thuận lợi | Báo số barrier/stop/technical/not-started cùng số mẫu của median |
| Cùng người thử 10 lần thành n=10 người | Nhầm lượt với người độc lập | Báo cả observed và participants, ghi cấu trúc lặp |
| Bản sửa xóa lỗi r1 trong bảng | Cập nhật đè lịch sử | Giữ build riêng, thêm retest và liên kết vấn đề |
| Có tên/email trong log game | Thu tràn trường mà không có mục đích | Tách liên hệ khỏi kết quả, whitelist payload, kiểm tra quyền truy cập |
| Bỏ pid rồi công khai clip | Nhầm mã giả với ẩn danh | Kiểm tra hình/giọng/ô hiếm và phạm vi đồng ý trước chia sẻ |
| Rút dữ liệu chỉ xóa một mảng | Không có bản đồ nơi dữ liệu tồn tại | Theo dõi các hệ thống thu và bản sao, có chủ sở hữu xử lý yêu cầu |
| Buộc nói liên tục khi chơi | Áp một phương thức điều phối cho mọi người | Thỏa thuận cách phản hồi thay thế, ghi vào thiết kế nghiên cứu |
| “Chữ lớn” chỉ là số size trong config | Chưa kiểm tra font đã dựng và reflow | Kiểm tra build thật ở cấu hình đích, dấu tiếng Việt, cắt chữ và điều hướng |
| Thử gây khó chịu để kiểm tra giới hạn | Hiểu sai mục tiêu đánh giá | Không tạo thử thách sức chịu đựng; giữ lựa chọn và dừng khi người tham gia muốn |
| Rào cản chỉ xuất hiện một người bị bỏ | Nhầm độ phổ biến với tác động | Ghi tái hiện và tác động nhiệm vụ trước khi quyết định ưu tiên |

## 13. Bài thực hành

Mỗi bài là một ca độc lập. Các mã người tham gia đều giả lập; không cần thu thập dữ liệu thật. Nếu viết mã, dùng lớp Study phía trên nhưng tạo đối tượng mới cho mỗi bài, trừ nơi yêu cầu dùng fixture.

### Bài 1 — Đọc một báo cáo mà không lấp ô trống

Dùng plan và fixture gốc, chưa gọi withdraw.

1. Xác định ô hoàn toàn chưa có dữ liệu và hai ô đã có lượt nhưng evaluated bằng 0.
2. Ghi observed, participants, unassisted, assisted và median của r1/menu/keyboard.
3. Viết hai câu kết luận hợp lệ, một câu không được phép suy ra.
4. Không tính một tỷ lệ chung “game dùng được” bằng cách loại các ô chưa đánh giá.

Đầu ra: bảng ba ô chưa đánh giá và đoạn kết luận ngắn.

### Bài 2 — Quyền phân tích và quyền ghi hình là hai thứ khác

Tạo Study từ plan, cấp P01 và P02 quyền tham gia/phân tích, recording false. Thêm a1, a2 rồi gọi withdraw("P02") hai lần.

1. Tính số lượt trước/sau từng lần rút, assisted còn lại và median của ô.
2. Thử thêm lại a2 dưới id khác nhưng giữ pid P02.
3. Giải thích vì sao recording false không tự khóa được phần mềm họp và vì sao không được tuyên bố đã xóa mọi dữ liệu ngoài chương trình.

Đầu ra: assertions cho sổ RAM và danh sách ba đầu việc quy trình ngoài mã.

### Bài 3 — Mẫu số, gợi ý và thời gian

Kế hoạch mới chỉ có ô r3/menu/keyboard. Năm mã P11…P15 đã đồng ý phân tích, recording false. Nhập năm lượt độc lập:

- P11: COMPLETE, NONE, 20.000 ms.
- P12: COMPLETE, PROCEDURE, 15.000 ms.
- P13: STOP, NONE, 6.000 ms.
- P14: TECHNICAL, NONE, activeMs null.
- P15: NOT_STARTED, NONE, activeMs null.

barrier bằng null ở cả năm dòng.

Tính observed, participants, evaluated, unassisted, assisted, stopped, technical, notStarted và median. Giải thích vì sao không lấy 13.666,67 ms làm “thời gian trung bình để hoàn thành” từ ba số đầu.

Đầu ra: một đối tượng kết quả và giải thích phạm vi bằng chứng.

### Bài 4 — Dữ liệu sai không được thay sổ

Tạo Study mới từ plan, cấp P01 quyền phân tích và thêm a1. Lưu report ban đầu.

Thử thêm hai payload:

1. Bản sao a1 với id bad_name và thêm trường realName.
2. Bản sao a1 với id bad_cell, config là unknown_config.

Sau mỗi lần, kiểm tra lỗi được ném và report không thay đổi. Sau đó tạo lại từ a1 gốc, chỉ đổi id thành valid2, không thêm trường, giữ ô hợp lệ và nhập lại; giải thích số lượt/người của ô lúc này.

Đầu ra: bốn kiểm tra chính cho hai nhánh lỗi, một kiểm tra nhận lượt hợp lệ và một giới hạn của whitelist.

### Bài 5 — Đừng lấy rào cản làm đường cơ sở về tốc độ

Dùng riêng hai dòng a3 và a6 của fixture: cùng mã P03, water/switch, r1 là BARRIER sau 30.000 ms, r2 COMPLETE không gợi ý sau 24.000 ms. Không có dữ liệu khác.

Viết một báo cáo lỗi/kiểm tra lại gồm:

- điều đã quan sát được;
- điều cần tái hiện trên r2;
- một giới hạn do cùng người làm lại;
- vì sao “nhanh hơn 20%” không được hỗ trợ;
- điều kiện nào có thể đóng lỗi hẹp và điều gì vẫn phải ghi “chưa biết”.

Đầu ra: một đoạn tối đa tám câu, không có tuyên bố “toàn bộ người dùng switch”.

### Bài 6 — Quyết định kiểm tra lại khi có sự cố

Một lỗi được báo ở hai cấu hình keyboard và switch. Trên r4:

- r4/water/keyboard: P21 COMPLETE, NONE, 10.000 ms.
- r4/water/switch: P22 TECHNICAL, NONE, null.

Hai mã đều có participate:true, analysis:true và recording:false. Tạo đúng hai ô kế hoạch; dùng id b1 và b2 cho hai lượt, build r4, task water, help NONE và barrier:null.

1. Tính evaluated cho từng ô và số ô chưa đánh giá.
2. Lỗi đã đủ bằng chứng đóng cho cả hai cấu hình chưa?
3. Viết kế hoạch tiếp theo không ép P22 phải tiếp tục và không đổi TECHNICAL thành BARRIER.

Đầu ra: kiểm tra số và một quyết định nêu phạm vi.

<details>
<summary>Gợi ý đáp án và cách đối chiếu</summary>

**Bài 1.** r2/menu/large_text chưa có dữ liệu. r1/confirm/large_text có một STOP; r1/menu/large_text có một TECHNICAL; cả hai có observed 1, evaluated 0. r1/menu/keyboard có observed 2, participants 2, unassisted 1, assisted 1, median 12.000 ms cho nhóm không gợi ý. Hai kết luận hợp lệ là: “Trong ô r1/menu/keyboard có một lượt hoàn thành không gợi ý và một lượt sau chỉ lời giải”; “r1/water/switch ghi nhận một rào cản, còn r2/water/switch ghi nhận một lượt hoàn thành không gợi ý.” Hai câu chỉ mô tả dữ liệu từng ô; không thể suy ra game phù hợp mọi người dùng bàn phím hoặc r2 giúp mọi người nhanh hơn.

**Bài 2.** Sau hai dòng: 2 lượt; lần rút đầu xóa 1, còn 1; lần thứ hai xóa 0, vẫn 1. assisted về 0, median của lượt không gợi ý vẫn 12.000. Thêm lại pid P02 bị từ chối dù đổi id. Ba đầu việc ngoài mã có thể là dừng nguồn ghi khác, tìm dữ liệu/bản sao trong hệ thống đã dùng và xử lý/xác nhận theo quy trình phụ trách. Đừng hứa phạm vi xóa vượt điều đã kiểm chứng.

**Bài 3.** observed 5, participants 5, evaluated 2, unassisted 1, assisted 1, stopped 1, technical 1, notStarted 1; median không gợi ý 20.000. Ba số đầu gồm một lượt dừng chưa hoàn thành, nên trộn chúng không tạo thời gian hoàn thành hợp lệ. Một gợi ý trong nhiệm vụ cũng khác với việc người chơi sử dụng thiết bị hỗ trợ của họ.

**Bài 4.** Hai payload sai đều bị từ chối trước khi ghi. Sổ vẫn có một lượt sau mỗi lần. Dòng valid2 được nhận: hai lượt, vẫn một pid, nên observed 2 và participants 1. Không được kể đây là hai người độc lập. Whitelist không phát hiện ý nghĩa dữ liệu cố ý đặt vào trường mã hợp định dạng; vẫn cần quản trị và rà soát.

**Bài 5.** Ghi rào cản r1 và hoàn thành được quan sát ở r2, không xóa lịch sử. Đối chiếu focus thật, đường thoát và state commit ở r2 cùng cấu hình; thử hồi quy các đường đóng hộp. Cùng mã đã quen nhiệm vụ là yếu tố nhiễu. r1 không có thời gian hoàn thành nên phép giảm 6.000/30.000 không chứng minh cải thiện tốc độ hoàn thành. Có thể đóng lỗi kỹ thuật hẹp khi tái hiện nguyên nhân cũ không còn và kỳ vọng được xác nhận theo kế hoạch; các thiết bị/người/hành trình chưa thử vẫn chưa biết.

**Bài 6.** evaluated của keyboard là 1; switch là 0; có một ô chưa đánh giá. Không đủ bằng chứng đóng cả hai. Sửa/xác minh môi trường switch bằng pilot rồi đề xuất một lượt khác nếu có người tự nguyện và phạm vi đồng ý phù hợp; có thể người khác hoặc thời điểm khác theo kế hoạch. Dữ liệu cũ giữ TECHNICAL, không thành thất bại của người chơi.

</details>

## 14. Câu hỏi tự kiểm tra

1. Ba lớp bằng chứng ở mục 2 khác nhau như thế nào?
2. Vì sao một người dùng cùng thiết bị ở hai build không tạo hai quan sát độc lập về cộng đồng?
3. Khi nào thiết bị hỗ trợ không nên bị tính là một gợi ý SOLUTION?
4. Sự khác nhau giữa STOP, TECHNICAL, NOT_STARTED và dữ liệu đã rút là gì?
5. Báo cáo đã bỏ pid còn có thể làm lộ người tham gia như thế nào?
6. Gọi withdraw trong mô hình chứng minh phạm vi xóa nào, không chứng minh phạm vi nào?
7. Nếu một rào cản chỉ gặp một lần nhưng chặn bước khởi chạy, vì sao không chỉ nhìn tần suất?
8. Một lượt r2 hoàn thành không gợi ý cho phép viết kết luận hẹp nào và không cho phép quảng bá điều gì?

<details>
<summary>Hướng tự đối chiếu</summary>

1. Kiểm tra kỹ thuật kiểm tra bất biến; hướng dẫn áp dụng xác định hạng mục cần đánh giá; trải nghiệm người chơi cho biết cách thiết kế hoạt động trong tình huống thật. Không lớp nào tự đại diện toàn bộ.
2. Lượt lặp chia sẻ kinh nghiệm và đặc điểm; còn hiệu ứng thứ tự/luyện tập. Báo riêng người và lượt, không suy tỷ lệ quần thể.
3. Khi đó là phương tiện/cách thích nghi đã thống nhất để người tham gia tự thực hiện, không phải chỉ dẫn lời giải của người điều phối. Định nghĩa can thiệp trước phiên.
4. STOP là chọn dừng, chưa suy nguyên nhân; TECHNICAL là không có quan sát hợp lệ do môi trường; NOT_STARTED chưa bắt đầu. Dữ liệu rút khỏi phạm vi phân tích không được giữ trong bảng như một kết quả khác.
5. Cấu hình hiếm, ô có một người, giọng/hình, thời điểm hoặc dữ liệu ghép có thể nhận diện. Mã giả không tự thành ẩn danh.
6. Xóa các row của pid trong đối tượng RAM và chặn nhập lại bằng mã đó. Không xóa recording, bản sao, log hay backup ngoài mô hình; tombstone còn giữ mã tối thiểu.
7. Tác động chặn hành trình và mức tái hiện khác độ phổ biến. Một bằng chứng rõ vẫn có thể chỉ ra lỗi thiết kế cần sửa.
8. “Lượt này ở điều kiện này đạt mục tiêu theo tiêu chí.” Không phải “game đã đạt mọi tiêu chí”, “an toàn cho mọi người” hoặc “mọi người trong nhóm đều chơi được”.

</details>

## 15. Checklist nghiệm thu

- [ ] Câu hỏi nghiên cứu gắn với một hành trình và build cụ thể.
- [ ] Các ô ưu tiên cùng ô chưa kiểm tra được ghi rõ.
- [ ] Vật liệu, thiết bị và buổi tham gia có phương án tiếp cận phù hợp.
- [ ] Đồng ý tham gia, phân tích và recording được xử lý đúng phạm vi.
- [ ] Có cách xin nghỉ, bỏ nhiệm vụ, dừng hoặc yêu cầu xử lý dữ liệu.
- [ ] Pilot đã kiểm tra đường thoát và các lỗi nghiêm trọng đã biết.
- [ ] Gợi ý trong nhiệm vụ được phân biệt với tiện nghi/thiết bị đã thống nhất.
- [ ] STOP, TECHNICAL và NOT_STARTED không biến thành thời gian 0 hoặc thành công.
- [ ] Báo cáo giữ build/task/config, số lượt và số người riêng biệt.
- [ ] Chia sẻ dữ liệu đã qua rà soát đối tượng nhận, ô nhỏ và dữ liệu kết hợp.
- [ ] Lỗi đã sửa có lượt kiểm tra lại cùng hồi quy, không viết lại lịch sử r1.
- [ ] Kết luận nêu dữ liệu giả/thật, phạm vi, giới hạn và điều chưa biết.

## 16. Tài liệu tham khảo

Các nguồn dưới đây được mở kiểm tra khi soạn bài. Chúng hỗ trợ phương pháp và hạng mục cần xem xét; ma trận Vườn Nhỏ, mã JavaScript, dữ liệu, ngưỡng ngân sách và bài tập là ví dụ học tập tự xây dựng. Tài liệu web/Service Manual không tự xác định phạm vi tuân thủ của game; tổ chức phải chọn yêu cầu thực sự áp dụng và kiểm tra bản dựng/nền tảng mục tiêu.

1. [W3C WAI — Involving Users in Evaluating Web Accessibility](https://www.w3.org/WAI/test-evaluate/involving-users/): kết hợp đánh giá với người dùng và đánh giá theo tiêu chí, cẩn trọng khi suy rộng từ mẫu nhỏ.
2. [W3C WAI — Involving Users in Web Projects for Better, Easier Accessibility](https://www.w3.org/WAI/planning/involving-users/): tham gia sớm, đặc điểm/cách tương tác đa dạng và tôn trọng người tham gia.
3. [GOV.UK — Getting informed consent for user research](https://www.gov.uk/service-manual/user-research/getting-users-consent-for-research): nội dung cần giải thích trước phiên, đồng ý và quyền dừng/rút theo quy trình nghiên cứu.
4. [GOV.UK — Managing user research data and participant privacy](https://www.gov.uk/service-manual/user-research/managing-user-research-data-participant-privacy): tối thiểu hóa dữ liệu, quyền truy cập, mục đích sử dụng và chia sẻ đầu ra.
5. [Xbox — Gaming and Disability Player Experience Guide](https://docs.xbox.com/build/game-principles/accessibility/gadpeg): tài nguyên định hướng nhóm rào cản trong trải nghiệm game; bài không thay thế nội dung hướng dẫn tải xuống.
6. [Xbox — Disability Etiquette](https://docs.xbox.com/build/game-principles/accessibility/etiquette): tài nguyên đào tạo tương tác tôn trọng cho nhóm làm game; không giả định đã xem hoặc áp dụng toàn bộ video đào tạo.
7. [Xbox Accessibility Guideline 113 — UI focus handling](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling): căn cứ cho kỳ vọng focus trong ví dụ lỗi hẹp.
8. [Xbox Accessibility Guideline 101 — Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display): hạng mục hiển thị chữ cần đối chiếu trên sản phẩm và nền tảng thật.
