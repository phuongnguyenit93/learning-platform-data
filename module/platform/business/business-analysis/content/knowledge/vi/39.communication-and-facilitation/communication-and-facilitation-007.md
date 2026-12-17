# Kể câu chuyện từ vấn đề, bằng chứng đến lựa chọn hành động

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Biến một tập ghi nhận rời rạc thành câu chuyện giúp các bên hiểu cần quyết định điều gì.
- Tách dữ kiện, diễn giải, giả thuyết và đề xuất để không kể quá mức bằng chứng.
- Trình bày các lựa chọn cùng đánh đổi, thay vì chỉ quảng bá phương án mình thích.
- Chốt một lời đề nghị có người quyết định, phạm vi, thời hạn và cách kiểm tra kết quả.

Trong phân tích nghiệp vụ (Business Analysis, BA), một sơ đồ quy trình đúng hoặc một bảng đối soát chính xác chưa tự tạo ra thay đổi. Người nghe còn phải hiểu vấn đề ảnh hưởng tới mục tiêu nào, bằng chứng đáng tin đến đâu và vì sao nên chọn hành động này thay vì hành động khác. Bài học tập trung vào cách xây dựng mạch trao đổi đó, không thay thế việc khảo sát, mô hình hóa BPMN, đặc tả quy tắc bằng DMN hay nghiệm thu yêu cầu.

## 1. Câu chuyện nghiệp vụ là lập luận để ra quyết định

“Kể chuyện” ở đây không phải thêm kịch tính hay tìm một cá nhân để đổ lỗi. Đó là sắp xếp thông tin theo chuỗi có thể kiểm tra:

> Mục tiêu → khoảng cách hiện tại → bằng chứng → điều có thể suy ra → lựa chọn → quyết định cần xin → cách học tiếp.

Một câu chuyện hữu ích trả lời được sáu câu hỏi:

| Câu hỏi của người nghe | Nội dung BA cần cung cấp |
| --- | --- |
| Ta đang cố đạt điều gì? | Mục tiêu và phạm vi nghiệp vụ |
| Điều gì chưa ổn? | Khoảng cách giữa hiện trạng với quy tắc hoặc mục tiêu |
| Làm sao biết? | Nguồn dữ liệu, cách đo, mẫu số và trường hợp cụ thể |
| Đã biết nguyên nhân chưa? | Điều đã xác nhận, giả thuyết còn mở, giới hạn dữ liệu |
| Có thể làm gì khác nhau? | Các phương án, kể cả giữ nguyên có kiểm soát |
| Hôm nay cần quyết định gì? | Lựa chọn, nguồn lực, người chịu trách nhiệm và mốc kiểm tra |

Ví dụ, “hệ thống duyệt chi rất bất tiện” là một nhận xét rộng. “Trong tám phiếu đủ điều kiện của mẫu kiểm tra, ba phiếu nhận cấp duyệt đầu tiên khác quy tắc; cần chọn cách ngăn sai tuyến trước khi mở rộng” là một vấn đề có phạm vi và có thể dẫn đến quyết định.

Một thông điệp có sức thuyết phục không nhất thiết dẫn tới phê duyệt ngay. Nó cũng có thể giúp mọi người thống nhất rằng bằng chứng chưa đủ và cần một phép kiểm tra nhỏ hơn.

## 2. Chọn quyết định trước khi chọn chi tiết

Trước khi làm slide hoặc viết bản tóm tắt, hãy hoàn thành câu:

> Sau cuộc trao đổi, tôi cần **ai** quyết định **việc gì**, trong **phạm vi nào**, dựa trên **những tiêu chí nào**?

Ví dụ:

> Cần chủ quy trình quyết định có cho phép thử kiểm tra điều kiện và định tuyến tự động ở một bộ phận hay không, dựa trên mức tuân thủ quy tắc, thời gian chờ và công sức triển khai.

Câu này ngăn ba kiểu trình bày lệch hướng:

- Kể toàn bộ quá trình phân tích nhưng không có đề nghị cụ thể.
- Trình bày rất nhiều biểu đồ nhưng thiếu tiêu chí chọn phương án.
- Xin triển khai toàn bộ khi dữ liệu mới đủ để xin một thử nghiệm.

### Điều chỉnh theo người nghe, không thay đổi sự thật

| Người nghe | Chi tiết nên nổi bật | Điều vẫn phải giữ |
| --- | --- | --- |
| Chủ quy trình | Rủi ro nghiệp vụ, lựa chọn, phạm vi quyền quyết định | Định nghĩa chỉ số và giới hạn bằng chứng |
| Người vận hành | Trường hợp thực tế, việc gì sẽ thay đổi, cách xử lý ngoại lệ | Quy tắc và trách nhiệm xử lý |
| Nhóm kỹ thuật | Thứ tự kiểm tra, đầu vào, đầu ra, trường hợp biên | Mục tiêu nghiệp vụ và cách nghiệm thu |
| Người bảo trợ | Lý do ưu tiên, nguồn lực, điều kiện tiếp tục hoặc dừng | Phạm vi kết luận, không phóng đại lợi ích |

Nếu nhóm kỹ thuật cần kiểm tra chi tiết bảng quyết định DMN, hãy chuẩn bị ở phần phụ trợ. Đừng buộc cả cuộc họp điều hành đi qua từng ô của bảng trước khi nói rõ cần quyết định gì.

## 3. Tách bốn lớp trong lập luận

Một nguyên nhân thường làm câu chuyện thiếu tin cậy là dùng cùng giọng khẳng định cho mọi lớp thông tin.

| Lớp | Cách nhận biết | Ví dụ |
| --- | --- | --- |
| Dữ kiện | Có thể lần về bản ghi hoặc quan sát cụ thể | “P03 có số tiền 20.000.000 đồng và được chuyển cho trưởng bộ phận.” |
| Diễn giải | Đối chiếu dữ kiện với quy tắc đã nêu | “P03 được chuyển sai cấp vì mức từ 20 triệu thuộc giám đốc.” |
| Giả thuyết | Cách giải thích cần kiểm tra thêm | “Người nhập có thể hiểu nhầm dấu bằng ở ngưỡng 20 triệu.” |
| Đề xuất | Hành động dựa trên mục tiêu và đánh đổi | “Thử kiểm tra và định tuyến theo quy tắc trước khi bàn giao phiếu.” |

Phát biểu “nhân viên không hiểu quy định nên gây chậm” trộn cả nguyên nhân và tác động vào một kết luận chưa được chứng minh. Có thể sai tuyến do cấu hình, dữ liệu, thao tác hoặc cách hiểu quy tắc. Thời gian chờ còn có thể liên quan đến lịch làm việc, khối lượng xử lý và mức ưu tiên.

Cách nói tốt hơn:

> Đã thấy ba trường hợp sai cấp trong mẫu. Mẫu hiện tại chưa cho biết lỗi nằm ở thao tác hay cấu hình, cũng chưa chứng minh sai cấp là nguyên nhân gây chờ. Tôi đề nghị kiểm tra nhật ký và quan sát thao tác trước khi chốt nguyên nhân.

Không cần làm yếu kết luận đã chắc. Hãy khẳng định phần đã biết và đặt ranh giới rõ cho phần chưa biết.

## 4. Chuẩn bị bằng chứng đủ để người khác kiểm tra

Trước khi đưa một con số vào thông điệp chính, hãy kiểm tra:

1. **Nguồn:** Dữ liệu đến từ đâu, là dữ liệu thật hay giả lập, được lấy theo cách nào?
2. **Đơn vị:** Đếm phiếu, lần gửi, lượt chuyển hay người dùng?
3. **Phạm vi:** Bộ phận nào, giai đoạn nào, có trường hợp bị loại không?
4. **Định nghĩa:** Thế nào là “sai cấp”, “thời gian chờ”, “đủ điều kiện”?
5. **Chất lượng:** Có trùng, thiếu mốc thời gian, thiếu trạng thái hay sai kiểu dữ liệu không?
6. **Giới hạn:** Kết luận nào được hỗ trợ, kết luận nào chưa?

### Định nghĩa trước, tính sau

Trong tình huống duyệt chi của bài này, thứ tự nghiệp vụ là:

1. Kiểm tra số tiền phải là số nguyên dương. Không đạt thì yêu cầu sửa dữ liệu, chưa chọn cấp duyệt.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung, chưa chọn cấp duyệt.
3. Chỉ với phiếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận.
   - Từ 20.000.000 đồng: giám đốc.

Không được kể câu chuyện như thể mọi phiếu dưới 20 triệu đều phải tới trưởng bộ phận: phiếu thiếu chứng từ chưa tới bước chọn cấp. Cũng không được gộp đúng 20 triệu vào nhóm dưới ngưỡng.

Trong bài, dùng các định nghĩa sau:

- **Phiếu đủ điều kiện:** số tiền nguyên dương và đủ chứng từ.
- **Tỷ lệ sai cấp:** số phiếu đủ điều kiện có cấp được giao lần đầu khác quy tắc, chia cho tổng số phiếu đủ điều kiện có ghi nhận cấp được giao lần đầu.
- **Thời gian chờ:** khoảng từ khi phiếu được xác nhận đủ điều kiện đến khi người duyệt bắt đầu xử lý lần đầu, không phải thời gian đến khi hoàn tất phê duyệt.
- **Thời gian chờ trung bình:** tổng thời gian chờ của các phiếu có đủ hai mốc, chia cho số phiếu đó. Luôn báo số phiếu có đủ mốc nếu dữ liệu bị thiếu.

Mẫu số cho tỷ lệ sai cấp và mẫu số cho thời gian chờ có thể khác nhau trong dữ liệu thật. Không tự điền thời gian bằng 0 cho phiếu thiếu mốc hoặc chưa đủ điều kiện.

Nếu cần đo cả việc trả bổ sung, hãy đặt thêm chỉ số riêng, chẳng hạn thời gian từ khi nộp đến khi đủ điều kiện. Đừng lặng lẽ đổi định nghĩa “chờ duyệt” giữa hai lần báo cáo.

## 5. Xây mạch kể: từ dấu hiệu đến đề nghị

Có thể dùng sáu đoạn ngắn sau cho một bản tóm tắt hoặc một phần trình bày.

### 5.1. Nêu mục tiêu và khoảng cách

Bắt đầu bằng vấn đề mà người nghe cần quan tâm, không bắt đầu bằng danh sách công cụ đã dùng.

- Yếu: “Tôi đã phỏng vấn, xuất Excel và vẽ BPMN.”
- Tốt hơn: “Ta cần chuyển phiếu tới đúng người có thẩm quyền; mẫu kiểm tra đang có phiếu đủ điều kiện nhận sai cấp ngay lần chuyển đầu.”

Nếu chưa có cam kết thời gian xử lý, đừng gọi thời gian chờ ba giờ là “vi phạm SLA”. Có thể nói đây là đường cơ sở cần theo dõi và xin thống nhất mục tiêu sau.

### 5.2. Đưa ít bằng chứng nhưng đủ kiểm tra

Chọn một con số quy mô, một trường hợp dễ hiểu và một giới hạn quan trọng. Ví dụ:

> Mẫu có tám phiếu đủ điều kiện; ba phiếu nhận sai cấp. P03 đúng 20 triệu đồng nhưng nhận trưởng bộ phận thay vì giám đốc. Đây là dữ liệu giả lập nhỏ, không đại diện cho tỷ lệ lỗi toàn doanh nghiệp.

Một ví dụ giúp hiểu quy tắc, không thay thế thống kê. Một con số tổng hợp giúp thấy mức độ, không thay thế việc kiểm tra từng bản ghi.

### 5.3. Nêu điều bằng chứng cho phép kết luận

Tách hai phát biểu:

- Có thể kết luận: trong mẫu có sai lệch so với quy tắc.
- Chưa thể kết luận: sửa định tuyến chắc chắn giảm bao nhiêu giờ chờ hay tiết kiệm bao nhiêu chi phí.

Nếu trình bày biểu đồ, đặt tên có đơn vị và mẫu số, chẳng hạn “3/8 phiếu đủ điều kiện sai cấp trong mẫu giả lập”, thay vì chỉ viết “Tỷ lệ lỗi 37,5%”. Đừng cắt trục hoặc chọn cách tô màu nhằm làm khác biệt trông lớn hơn.

### 5.4. So sánh các lựa chọn trên cùng tiêu chí

Phương án cần là những lựa chọn thực sự khác nhau. “Làm ngay” và “làm ngay thật tốt” không tạo ra đánh đổi.

Ví dụ có thể xem xét hướng dẫn lại thao tác, kiểm tra và định tuyến trên hệ thống, hoặc thêm một điểm kiểm tra thủ công. So sánh chúng theo mức ngăn lỗi, công sức, chi phí vận hành và khả năng kiểm chứng. Kèm lựa chọn giữ nguyên có theo dõi để thấy chi phí của việc chưa thay đổi, nhưng không dùng nó làm phương án giả để đẩy mọi người vào phương án mình thích.

Ước lượng chưa được xác nhận phải có nhãn “giả định” và người cần xác nhận. Không biến một ước lượng sơ bộ thành lời hứa giao hàng.

### 5.5. Đưa khuyến nghị có điều kiện

Khuyến nghị không phải quyết định đã được thông qua. Nói rõ:

- Vì sao ưu tiên phương án này theo tiêu chí đã thống nhất.
- Điều kiện cần xác nhận trước khi triển khai.
- Rủi ro còn lại và phạm vi không giải quyết.
- Điều gì sẽ khiến nhóm đổi hướng.

Ví dụ, định tuyến tự động có thể ngăn một lớp lỗi chọn cấp nếu kiểm tra đúng đầu vào, nhưng không tự giải quyết việc người duyệt ít thời gian xử lý.

### 5.6. Chốt một quyết định có thể ghi nhận

Thay vì “mọi người thấy sao?”, hãy hỏi:

> Anh/chị có đồng ý cho thử phương án B ở một bộ phận, sau khi kỹ thuật xác nhận tính khả thi, và giao chủ quy trình xác nhận tiêu chí trước ngày bắt đầu không?

Nếu chưa đủ dữ liệu để xin thử nghiệm, có thể xin một quyết định nhỏ hơn: cho phép lấy thêm nhật ký trong phạm vi được phép hoặc dành thời gian xác nhận quy tắc. Đừng xin một quyết định lớn hơn mức chắc chắn mà bằng chứng hỗ trợ.

## 6. Điều phối trao đổi mà không làm méo câu chuyện

Một người phản đối không đồng nghĩa họ chưa hiểu. Họ có thể đang tối ưu một mục tiêu khác.

| Tình huống | Cách xử lý có ích |
| --- | --- |
| “Tôi chưa từng gặp lỗi này.” | Mời kiểm tra trường hợp cụ thể và xác nhận phạm vi mẫu, không phủ nhận trải nghiệm của họ |
| “Chỉ cần nhắc nhân viên là được.” | Đưa hướng dẫn lại thành một phương án và so sánh với cùng tiêu chí |
| “Hệ thống làm được hết.” | Hỏi điều kiện đầu vào, ngoại lệ, kiểm thử và trách nhiệm duy trì quy tắc |
| “Thời gian chờ cao là do người duyệt.” | Tách kết quả đo khỏi quy kết nguyên nhân; ghi giả thuyết cần kiểm chứng |
| “Cứ triển khai cho tất cả.” | Nhắc giới hạn mẫu và đề nghị điều kiện mở rộng sau thử nghiệm |

Khi nghe ý kiến mới, BA có thể dùng vòng ba bước:

1. **Diễn đạt lại:** “Anh đang lo điểm kiểm tra mới làm chậm việc nộp phiếu, đúng không?”
2. **Chuyển thành tiêu chí hoặc câu hỏi:** “Ta cần đo thêm số lần nhập lại và thời gian xác nhận đủ điều kiện.”
3. **Chốt cách xử lý:** kiểm tra ngay bằng dữ liệu, giao người xác nhận, hoặc ghi vấn đề chưa giải quyết cùng hạn trả lời.

Tránh dùng “câu chuyện đã chuẩn bị” như một kịch bản không được sửa. Nếu phát hiện quy tắc hoặc dữ liệu sai, hãy dừng kết luận liên quan và cập nhật. Sự nhất quán với bằng chứng quan trọng hơn sự trơn tru của bài trình bày.

## 7. Thực hành: xây câu chuyện cho quyết định thử nghiệm duyệt chi

### 7.1. Bối cảnh và dữ liệu

Đây là dữ liệu giả lập, không phải số liệu vận hành thực. Chủ quy trình muốn chọn một bước cải thiện ban đầu để giảm sai cấp và theo dõi thời gian chờ. Chưa có SLA được phê duyệt.

Áp dụng đúng thứ tự kiểm tra và quy tắc ở mục 4. Các số tiền trong bảng là số nguyên, đơn vị đồng. Dấu “—” nghĩa là không phát sinh bước tương ứng, không phải giá trị 0.

Với tám phiếu đủ điều kiện, thời gian chờ đã được tính từ hai mốc xác nhận đủ điều kiện và bắt đầu xử lý lần đầu. Bảng không có phiếu trùng và không thiếu hai mốc này.

| Phiếu | Số tiền (đồng) | Chứng từ | Xử lý/cấp được giao lần đầu | Chờ (giờ) |
| --- | ---: | --- | --- | ---: |
| P01 | 8.000.000 | Đủ | Trưởng bộ phận | 1 |
| P02 | 19.999.999 | Đủ | Giám đốc | 6 |
| P03 | 20.000.000 | Đủ | Trưởng bộ phận | 3 |
| P04 | 35.000.000 | Đủ | Giám đốc | 2 |
| P05 | 12.000.000 | Đủ | Trưởng bộ phận | 1 |
| P06 | 25.000.000 | Đủ | Giám đốc | 5 |
| P07 | 5.000.000 | Đủ | Trưởng bộ phận | 2 |
| P08 | 18.000.000 | Đủ | Giám đốc | 4 |
| P09 | -1.000.000 | Đủ | Yêu cầu sửa số tiền, chưa giao cấp | — |
| P10 | 9.000.000 | Thiếu | Trả bổ sung chứng từ, chưa giao cấp | — |

Ba lựa chọn dưới đây là giả định cho bài tập, chưa phải cam kết của nhóm triển khai:

| Lựa chọn | Nội dung | Công sức khởi đầu giả định | Đánh đổi cần xét |
| --- | --- | --- | --- |
| A | Hướng dẫn lại thứ tự kiểm tra và bảng ngưỡng, giữ cách chọn cấp hiện tại | 1 ngày công | Triển khai nhanh; vẫn phụ thuộc thao tác chọn cấp |
| B | Kiểm tra số tiền, chứng từ rồi mới định tuyến theo ngưỡng trên hệ thống | 4 ngày công | Cần xác nhận tính khả thi và kiểm thử; người duyệt vẫn có thể chưa sẵn sàng xử lý |
| C | Thêm người kiểm tra phiếu trước khi chuyển cấp | 2 ngày công chuẩn bị, sau đó cần thời gian kiểm tra mỗi phiếu | Có điểm phát hiện sai; có nguy cơ tạo thêm hàng chờ và phụ thuộc nhân lực |

Chưa có dữ liệu xác định lựa chọn nào sẽ giảm chờ bao nhiêu. Chủ quy trình ưu tiên ngăn sai cấp một cách nhất quán hơn việc chỉ giảm công sức khởi đầu. Nhóm kỹ thuật chưa xác nhận ước lượng của B.

### 7.2. Nhiệm vụ

1. Tính số phiếu đủ điều kiện, tỷ lệ sai cấp và thời gian chờ trung bình. Giải thích vì sao không dùng cả mười phiếu cho hai chỉ số.
2. Viết một câu xác nhận vấn đề, một câu về giới hạn bằng chứng và một giả thuyết cần kiểm tra.
3. So sánh A, B, C theo cùng tiêu chí. Chọn một khuyến nghị, nêu điều kiện làm bạn đổi hướng.
4. Viết thông điệp 120–180 từ gửi chủ quy trình để xin quyết định. Phải có đề nghị cụ thể, không quy kết cá nhân.
5. Đề xuất cách thử nghiệm có chỉ số, người chịu trách nhiệm và điều kiện dừng hoặc mở rộng.

Hãy tự làm trước khi đọc phần đối chiếu. Một khuyến nghị khác vẫn có thể hợp lý nếu lập luận bám tiêu chí, không bịa lợi ích và nêu đúng giới hạn.

## 8. Gợi ý tự đối chiếu

### 8.1. Số liệu và cách diễn giải

- Phiếu đủ điều kiện: P01–P08, tổng cộng 8.
- Phiếu sai cấp: P02, P03, P08. Tỷ lệ sai cấp = 3/8 × 100% = **37,5%**.
- Tổng thời gian chờ = 1 + 6 + 3 + 2 + 1 + 5 + 2 + 4 = **24 giờ**.
- Chờ trung bình = 24/8 = **3 giờ/phiếu đủ điều kiện**.
- P09 dừng ở kiểm tra số tiền; P10 dừng ở kiểm tra chứng từ. Hai phiếu này không có cấp phải được chọn và không có thời gian chờ duyệt theo định nghĩa bài.

Nếu chia 3 cho 10, con số 30% sẽ làm sai ý nghĩa của tỷ lệ sai cấp. Nếu cộng hai dấu “—” như hai giá trị 0 rồi chia 24 cho 10, con số 2,4 giờ cũng không còn đo thời gian chờ của nhóm đủ điều kiện.

Thông điệp hợp lệ:

> Trong mẫu giả lập, có sai lệch ở bước giao cấp duyệt lần đầu: 3/8 phiếu đủ điều kiện nhận cấp khác quy tắc.

Giới hạn cần giữ:

> Chưa có căn cứ coi 37,5% là tỷ lệ lỗi dài hạn, hoặc coi ba giờ chờ là vi phạm một SLA đã thống nhất.

Một giả thuyết có thể kiểm tra:

> Cách chọn cấp hiện tại có thể cho phép bỏ qua hoặc hiểu sai ngưỡng; cần xem cấu hình và quan sát thao tác trên các trường hợp biên.

Không thể dùng riêng bảng này để kết luận nguyên nhân là hiểu nhầm ngưỡng: P02 và P08 còn cho thấy hướng sai khác với P03.

### 8.2. Lựa chọn và lý do

Theo ưu tiên của chủ quy trình, có thể khuyến nghị **B ở phạm vi thử nghiệm**, vì nó nhắm trực tiếp vào việc thực thi nhất quán thứ tự kiểm tra và quy tắc chọn cấp.

A có lợi thế nhanh nhưng không tự loại bỏ khả năng chọn sai. C tạo điểm kiểm tra bổ sung nhưng có chi phí vận hành lặp lại và nguy cơ thêm chờ. B có công sức khởi đầu cao hơn trong giả định, đồng thời phụ thuộc tính khả thi và chất lượng kiểm thử.

Điều kiện đổi hướng: nếu kỹ thuật xác nhận B không thể bảo đảm thứ tự kiểm tra trong phạm vi thử, cần đánh giá lại. Có thể chọn A như biện pháp tạm thời có đo lường, không tuyên bố A tương đương khả năng ngăn lỗi của B.

### 8.3. Một thông điệp mẫu

> Ta cần chuyển phiếu đủ điều kiện tới đúng cấp ngay lần đầu. Trong mẫu giả lập, 3/8 phiếu đủ điều kiện nhận sai cấp; chờ trung bình là 3 giờ. Phiếu đúng 20 triệu đồng vẫn được giao trưởng bộ phận thay vì giám đốc. Hai phiếu chưa đủ điều kiện đã dừng trước bước chọn cấp nên không thuộc mẫu số. Mẫu nhỏ chưa chứng minh nguyên nhân gây chờ hay tỷ lệ lỗi dài hạn. Tôi đề nghị ưu tiên thử phương án B tại một bộ phận: kiểm tra số tiền, trả thiếu chứng từ, rồi mới định tuyến. So với hướng dẫn lại, B phù hợp hơn mục tiêu thực thi quy tắc nhất quán, nhưng cần kỹ thuật xác nhận khả thi và ước lượng. Anh/chị có đồng ý giao chủ quy trình chốt tiêu chí thử nghiệm, nhóm kỹ thuật xác nhận điều kiện triển khai, rồi mới quyết định ngày bắt đầu không?

Thông điệp giữ đủ mạch: mục tiêu, dữ kiện, trường hợp cụ thể, giới hạn, so sánh, khuyến nghị và quyết định cần xin. Nó không hứa giảm chờ chỉ vì đã chọn B.

### 8.4. Cách kiểm tra sau quyết định

Một kế hoạch thử nghiệm minh họa, cần được chủ quy trình phê duyệt trước khi áp dụng:

| Thành phần | Đề xuất |
| --- | --- |
| Phạm vi | Một bộ phận, phiên bản quy tắc duyệt đã được xác nhận |
| Trước khi chạy | BA chuẩn bị trường hợp số tiền không hợp lệ, thiếu chứng từ, dưới ngưỡng, đúng ngưỡng và trên ngưỡng; chủ quy trình xác nhận kết quả mong đợi |
| Điều kiện bắt đầu | Nhóm kỹ thuật xác nhận khả thi; kiểm thử đạt; có cách ghi hai mốc đo chờ và cấp được giao lần đầu |
| Thu thập | Trong hai tuần; nếu chưa đủ 30 phiếu đủ điều kiện thì tiếp tục thu thập theo thỏa thuận, chưa kết luận đạt chỉ vì mẫu quá ít |
| Người phụ trách | Chủ quy trình chịu trách nhiệm kết quả nghiệp vụ; kỹ thuật chịu trách nhiệm triển khai; BA tổng hợp dữ liệu và đưa ra phân tích |
| Mục tiêu đề xuất | Không ghi nhận sai cấp trong mẫu thử; chờ trung bình không quá 2 giờ là giả thuyết cải thiện cần đánh giá, không phải kết quả đã hứa |
| Hàng rào | Phiếu có số tiền không hợp lệ hoặc thiếu chứng từ không được chuyển tới cấp duyệt; theo dõi riêng thời gian từ nộp đến đủ điều kiện để phát hiện việc đẩy chờ sang bước trước |
| Dừng để sửa | Phát hiện chuyển cấp khi chưa đủ điều kiện hoặc có cấp sai: chủ quy trình và kỹ thuật xem xét tạm dừng, xử lý ảnh hưởng, sửa và kiểm thử lại |
| Mở rộng | Chỉ xin quyết định mở rộng sau khi kiểm tra kết quả, chất lượng dữ liệu và tác động vận hành; không tự động mở rộng chỉ vì đủ ngày |

Mốc 30 phiếu là ngưỡng thu thập giả định cho bài tập, không bảo đảm độ tin cậy thống kê. Không quan sát lỗi trong mẫu không có nghĩa toàn bộ quy trình sẽ không bao giờ có lỗi. Ngoài ra, nếu không đổi cách đo giữa trước và sau, việc so sánh sẽ có ý nghĩa hơn; nếu thành phần phiếu hoặc điều kiện làm việc thay đổi, cần nêu rõ khi diễn giải.

## 9. Mẫu ghi quyết định sau cuộc trao đổi

Một câu chuyện tốt cần kết thúc bằng dấu vết quyết định, không chỉ bằng cảm giác “mọi người có vẻ đồng ý”.

```text
Quyết định cần xin:
Người có quyền quyết định:
Vấn đề và phạm vi:
Bằng chứng chính, nguồn và giới hạn:
Các lựa chọn đã xét:
Khuyến nghị và đánh đổi:
Kết quả: đồng ý / không đồng ý / cần thêm dữ liệu
Điều kiện trước khi thực hiện:
Người thực hiện và hạn hoàn thành:
Chỉ số, định nghĩa, đường cơ sở:
Mốc xem lại; điều kiện dừng hoặc mở rộng:
Vấn đề chưa thống nhất và người cần xác nhận:
```

Nếu cuộc họp chỉ đồng ý xác minh tính khả thi, hãy ghi đúng như vậy. Không chuyển “đồng ý tìm hiểu B” thành “đã duyệt triển khai B”. Khi có yêu cầu mới trong thảo luận, cần ghi nhận và đánh giá ảnh hưởng trước khi coi đó là phạm vi đã cam kết.

## 10. Checklist trước khi trình bày

- Tôi có biết cần ai quyết định điều gì không?
- Vấn đề có gắn với mục tiêu và phạm vi cụ thể không?
- Mỗi con số có đơn vị, mẫu số, nguồn và định nghĩa không?
- Tôi có tách trường hợp chưa đủ điều kiện khỏi trường hợp chọn sai cấp không?
- Dữ kiện, diễn giải, giả thuyết và đề xuất có được phân biệt không?
- Các phương án có được so sánh bằng cùng tiêu chí không?
- Tôi có nói rõ phương án được chọn không giải quyết điều gì không?
- Có hứa lợi ích hoặc quy kết nguyên nhân vượt bằng chứng không?
- Lời đề nghị có điều kiện, người chịu trách nhiệm và mốc kiểm tra không?
- Sau cuộc họp, có thể ghi lại chính xác quyết định và phần chưa thống nhất không?

Điểm cốt lõi: câu chuyện nghiệp vụ không làm bằng chứng “đẹp hơn”. Nó giúp người nghe hiểu bằng chứng dẫn tới lựa chọn nào, với mức chắc chắn nào, và cần làm gì tiếp để kiểm tra giá trị của thay đổi.
