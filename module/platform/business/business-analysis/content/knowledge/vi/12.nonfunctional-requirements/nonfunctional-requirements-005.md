# Khảo sát quyền riêng tư, vòng đời và phạm vi sử dụng dữ liệu

Một chức năng có thể cần số tiền và chứng từ để xử lý phiếu, trong khi báo cáo sai cấp chỉ cần mã phiếu, điều kiện, cấp giao và mốc thời gian. Nếu xuất toàn bộ hồ sơ cho mọi mục đích, nhóm có thể mở rộng phạm vi sử dụng mà chưa biết ai cần dữ liệu nào, giữ đến bao giờ và có thể tiếp tục dùng cho việc khác hay không.

BA cần khảo sát **mục đích, loại dữ liệu, bên sử dụng, đường đi và vòng đời** để viết yêu cầu rõ. Trong module BUSINESS_ANALYSIS, việc này liên kết khảo sát, BPMN, đặc tả dữ liệu, quyền hành động, nghiệm thu, SQL đối soát và đánh giá giá trị. Bài hướng dẫn phân tích nghiệp vụ; các nghĩa vụ pháp lý hoặc chính sách cụ thể phải được xác nhận từ nguồn và vai trò có thẩm quyền trong nhiệm vụ thực tế, không suy ra từ ví dụ.

Sau bài học, bạn có thể:

- Phân biệt nhu cầu dùng dữ liệu cho vận hành, đo lường, hỗ trợ và thử nghiệm.
- Lập danh mục dữ liệu có mục đích, nguồn, bên nhận và phạm vi.
- Khảo sát vòng đời từ thu thập đến lưu giữ, chia sẻ, kết thúc sử dụng và bản sao liên quan.
- Nhận diện việc dùng lại vượt mục đích, quyền xem quá rộng và giả định sai về dữ liệu đã bỏ tên.
- Chuyển kết quả khảo sát thành yêu cầu, câu hỏi mở và ca kiểm chứng có căn cứ.

## 1. Quyền riêng tư cần được xem theo tình huống sử dụng

Không chỉ hỏi “dữ liệu có được bảo vệ không?”. Cần biết dữ liệu mô tả ai, có thể liên hệ với người đó bằng cách nào và được dùng vào việc gì.

| Góc nhìn | Câu hỏi |
|---|---|
| Đối tượng dữ liệu | Thông tin liên quan người đề nghị, người duyệt, khách hàng, nhân viên hay bên nào? |
| Mục đích | Dữ liệu giúp thực hiện quyết định/tác vụ cụ thể nào? |
| Mức cần thiết | Mỗi trường hoặc tệp đóng góp gì; có cách dùng ít hoặc khác dữ liệu hơn không? |
| Vai trò | Ai cần xem, sửa, tải, xuất, chia sẻ hoặc đối soát? |
| Phạm vi | Chỉ phiếu của mình, bộ phận, kỳ, loại hồ sơ hay toàn tập? |
| Thời gian | Khi nào bắt đầu sử dụng, thời hạn nào áp dụng và vì sao? |
| Bên ngoài | Dữ liệu có đi tới đối tác, công cụ hoặc hệ thống khác không? |
| Kết thúc | Xóa, chuyển lưu trữ, giữ vì căn cứ khác hoặc xử lý bản sao thế nào? |

Một số trường nhìn riêng không có tên vẫn có thể liên hệ lại người qua mã, quan hệ hoặc dữ liệu khác. Không mặc định bỏ cột họ tên là đã không còn thông tin có thể gắn với người.

### Phân biệt quyền riêng tư với bảo vệ kỹ thuật

Kiểm soát truy cập, ghi nhận thao tác hoặc bảo vệ đường truyền có thể hỗ trợ yêu cầu. Nhưng một người truy cập đúng quyền kỹ thuật vẫn có thể đang dùng dữ liệu cho mục đích chưa được xác nhận. Cần phân tích cả **có được dùng vào việc đó không** và **ai được thực hiện qua cơ chế nào**.

Ngược lại, một mục đích có nhu cầu rõ vẫn cần xác định phạm vi và cách cung cấp dữ liệu phù hợp. Nhu cầu xem báo cáo không tự tạo quyền tải mọi chứng từ gốc.

## 2. Bắt đầu bằng mục đích và người sử dụng

Tách mục đích đủ cụ thể để đánh giá từng nhu cầu:

| Mục đích | Câu hỏi giúp làm rõ |
|---|---|
| Tiếp nhận và xử lý hồ sơ | Trường/tệp nào cần để quyết định điều kiện và tiếp nối công việc? |
| Duyệt theo thẩm quyền | Người duyệt cần thông tin gì cho phiếu thuộc phạm vi? |
| Hỗ trợ người gửi | Cần mã, trạng thái và lý do gì để trả lời; có cần toàn bộ nội dung không? |
| Đối soát sai lệch | Cần định danh và dữ kiện nào để tái lập kết quả? |
| Đo hiệu quả quy trình | Có thể tính bằng dữ liệu sự kiện hoặc tổng hợp thay vì tệp gốc không? |
| Phát triển và kiểm thử | Cần kiểm tra cấu trúc/hành vi nào; dữ liệu giả lập có đáp ứng không? |
| Đào tạo hoặc chia sẻ ví dụ | Cần giữ nội dung nghiệp vụ nào và bỏ phần không phục vụ bài học? |
| Phân tích mới | Có phải mục đích đã được xác nhận hay cần quyết định riêng? |

“Dùng để phân tích” quá rộng nếu không biết câu hỏi và quyết định. “Có thể cần sau này” cũng chưa đủ giải thích việc thu thập và giữ mọi trường vô thời hạn.

### Hỏi mục đích trước khi chọn trường

Có thể viết:

> Vai trò **[ai]** cần **[thông tin]** để **[quyết định/tác vụ]**, đối với **[nhóm đối tượng/kỳ/phạm vi]**, theo **[nguồn xác nhận]**.

Nếu không giải thích được một trường phục vụ mục đích nào, xem lại nhu cầu hoặc ghi câu hỏi trước khi đưa vào cam kết. Không tự xóa dữ liệu đang cần vận hành chỉ vì chưa ai giải thích trong buổi đầu; phải tìm đúng chủ nội dung.

## 3. Lập danh mục dữ liệu có nguồn và phạm vi

### 3.1. Cấu trúc danh mục

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Đối tượng/trường/nhóm tệp | Khái niệm và ý nghĩa, không chỉ tên cột |
| Chủ thể liên quan | Người hoặc nhóm mà thông tin mô tả/có thể liên hệ |
| Nguồn | Ai cung cấp hoặc hệ thống nào tạo, theo thời điểm nào? |
| Mục đích | Tác vụ/quyết định cụ thể sử dụng dữ liệu |
| Mức chi tiết | Bản gốc, giá trị đã xử lý, mã tham chiếu hoặc tổng hợp |
| Bên sử dụng/nhận | Vai trò, hệ thống, đối tác và phạm vi |
| Hành động | Xem, sửa, tải, xuất, truyền, kết hợp hoặc xóa |
| Vòng đời | Điều kiện thu thập, lưu, chuyển, kết thúc và bản sao |
| Nguồn chính sách/quyết định | Căn cứ cần xác nhận, phiên bản và người có thẩm quyền |
| Trạng thái | Đã xác nhận, giả định, đề xuất hoặc câu hỏi mở |

Có thể nhóm trường có cùng ý nghĩa và vòng đời, nhưng không gộp quá rộng khiến dữ liệu nhạy theo bối cảnh bị che trong “thông tin hồ sơ”.

### 3.2. Đừng chỉ nhìn dữ liệu có cấu trúc

Chứng từ, ghi chú tự do, ảnh hoặc tệp đính kèm có thể chứa thông tin vượt các trường dự kiến. Cần khảo sát mẫu được phép dùng, loại thông tin và mức cần thiết theo mục đích.

Một báo cáo chỉ cần kết quả “đủ/thiếu” có thể không cần bản gốc chứng từ. Nếu cần tái kiểm tra nội dung, phải làm rõ vai trò, trường hợp và cách truy cập có căn cứ, thay vì sao chép toàn bộ vào tệp báo cáo.

### 3.3. Ghi quan hệ và định danh

Mã phiếu, mã nhân viên, mã khách hoặc mã giao dịch có thể giúp đối soát mà không phải mang mọi trường nhận diện. Nhưng chúng vẫn có thể liên hệ với dữ liệu khác. Phải biết ai giữ bảng ánh xạ, ai có thể nối lại và mục đích nối là gì.

Không làm mất định danh nghiệp vụ cần để tránh gộp nhầm đối tượng. Giảm dữ liệu không có nghĩa xóa khóa rồi đối soát bằng số tiền hoặc tên gần giống, vì điều đó có thể tạo kết quả sai.

## 4. Khảo sát vòng đời từ đầu đến cuối

### 4.1. Các giai đoạn cần xem xét

```text
Thu thập/tạo
  → Kiểm tra và sử dụng
  → Lưu giữ/cập nhật
  → Truyền hoặc chia sẻ theo mục đích
  → Lưu trữ hạn chế hoặc kết thúc sử dụng
  → Xử lý xóa/bản sao theo quyết định áp dụng
```

Đây là khung câu hỏi, không áp một thứ tự duy nhất cho mọi dữ liệu. Dữ liệu có thể được sử dụng nhiều lần và có nhiều bản sao; mỗi nơi cần được nhận diện.

| Giai đoạn | Câu hỏi |
|---|---|
| Thu thập | Dữ liệu bắt buộc theo điều kiện nào; ai biết mục đích; nguồn nào cung cấp? |
| Kiểm tra/sử dụng | Ai đánh giá, sửa hoặc quyết định từ dữ liệu; mục đích nào đang áp dụng? |
| Cập nhật | Khi người/vai trò/dữ kiện đổi, bản nào là hiện hành, lịch sử nào cần giữ? |
| Lưu giữ | Giữ trường/tệp nào, tại đâu, dựa trên sự kiện bắt đầu và thời hạn nào? |
| Chia sẻ | Bên nhận cần gì, dùng vào việc nào, có truyền tiếp hoặc kết hợp không? |
| Hỗ trợ/điều tra | Trường hợp nào cần tra dữ liệu gốc và ai có quyền? |
| Kết thúc | Điều kiện xóa/lưu hạn chế là gì, ai xác nhận, có căn cứ giữ khác không? |
| Bản sao | Tệp xuất, môi trường thử, bộ nhớ đệm, chỉ mục, nhật ký và sao lưu xử lý ra sao? |

### 4.2. Thời hạn cần sự kiện bắt đầu và nguồn xác nhận

“Giữ 30 ngày” chưa đủ nếu không biết tính từ lúc nộp, kết thúc hay lần cập nhật cuối. Bài không cung cấp thời hạn pháp lý hoặc chính sách cụ thể; phải khảo sát đúng nguồn trước khi đặt số.

Các nhóm dữ liệu có thể có thời hạn khác nhau vì mục đích khác nhau. Không tự gán một thời hạn cho toàn hồ sơ hoặc giữ mọi bản sao như dữ liệu chính mà không có lý do.

### 4.3. Xóa một bản không tự kết thúc mọi sử dụng

Nếu có tệp xuất, dữ liệu sao sang thử nghiệm, báo cáo chi tiết hoặc bản sao khác, phải hiểu chúng tồn tại và do ai quản lý. Khả năng xóa ở màn hình không tự chứng minh những nơi đó đã được xử lý.

Sao lưu và phục hồi cần được xem trong cùng vòng đời: điều gì xảy ra nếu dữ liệu đã xử lý kết thúc sử dụng lại xuất hiện sau phục hồi? Đây là câu hỏi cần chủ dữ liệu và nhóm vận hành xác nhận theo chính sách, không tự chọn một cơ chế hoặc hứa xóa ngay mọi bản sao.

## 5. Xác định phạm vi sử dụng theo vai trò và hành động

Một ma trận tốt không chỉ có “được truy cập”. Cần nêu dữ liệu, mục đích, đối tượng và hành động.

| Vai trò dự kiến | Nhu cầu cần khảo sát | Phạm vi không được tự suy ra |
|---|---|---|
| Người đề nghị | Xem/sửa dữ liệu liên quan phiếu theo trạng thái được phép | Có thể xem mọi phiếu hoặc sửa mọi lúc |
| Người kiểm tra | Đánh giá đủ chứng từ theo danh mục | Có quyền xuất toàn bộ hồ sơ cho mục đích khác |
| Người duyệt | Nhận thông tin để quyết định phiếu thuộc thẩm quyền | Được xem hoặc duyệt mọi cấp vì chức danh cao |
| Hỗ trợ | Tra trạng thái, lý do và thông tin cần giải thích | Cần bản gốc mọi chứng từ hoặc trường tài chính chi tiết |
| Dữ liệu/đối soát | Tính và tái lập chỉ số/sai lệch | Mặc định có quyền nhận toàn bộ dữ liệu gốc để tùy ý phân tích |
| Phát triển/kiểm thử | Kiểm tra hành vi và dữ liệu theo phạm vi | Mặc định được sao toàn bộ dữ liệu thật sang môi trường thử |
| Đối tác | Thực hiện phần dịch vụ/giao tiếp đã xác nhận | Được dùng tiếp, truyền tiếp hoặc giữ vô thời hạn |

Các vai trò là gợi ý khảo sát, không phải phân quyền đã có hiệu lực. Thẩm quyền xác nhận và cơ cấu thực tế phải được làm rõ.

### Quyền xem, tải và xuất có thể cần tách

Xem một hồ sơ khi xử lý khác với tải nhiều hồ sơ thành tệp. Tệp xuất có thể rời khỏi cơ chế kiểm soát của ứng dụng. Cần hiểu nhu cầu, phạm vi, bên nhận và vòng đời, không tự cho mọi hành động cùng mức chỉ vì nằm trên một màn hình.

Nhật ký truy cập cũng là dữ liệu cần mục đích, phạm vi và vòng đời. “Ghi hết mọi nội dung vào log” chưa phải một yêu cầu tốt nếu chưa xác định bằng chứng nào thực sự cần để đối soát.

## 6. Dữ liệu đã bỏ tên chưa chắc không liên hệ được người

Có thể dùng mã thay tên để giảm thông tin nhận diện trực tiếp trong một luồng. Nếu vẫn có bảng ánh xạ hoặc cách nối lại, cần quản lý như dữ liệu có khả năng liên hệ theo bối cảnh. Không gọi nó là hoàn toàn vô danh chỉ vì người xem một tệp không thấy tên.

Dữ liệu tổng hợp cũng cần xem mức chi tiết. Một nhóm chỉ có một người hoặc một trường hợp rất đặc trưng có thể khiến người nhận suy ra danh tính từ kiến thức khác. Không có một ngưỡng số lượng duy nhất phù hợp mọi bối cảnh để tự áp trong bài.

### Chọn cách đáp ứng theo mục đích

- Nếu cần tính thời gian chờ, có thể dùng khóa phiếu/lượt và mốc, không nhất thiết cần tên hoặc tệp gốc.
- Nếu cần xử lý một sai lệch cụ thể, có thể cần tra lại theo vai trò và phạm vi được xác nhận.
- Nếu cần kiểm tra quy tắc biên, dữ liệu giả lập có thể đủ khi giữ cấu trúc và tình huống cần thử.
- Nếu cần kiểm tra chất lượng dữ liệu thật, dữ liệu giả không tự thay bằng chứng đó; phải xác định phần dữ liệu thật cần dùng và cách tiếp cận phù hợp.

Không phá hỏng nghĩa dữ liệu để giảm rủi ro rồi dùng kết quả như vẫn đại diện hiện trạng. Nếu đổi giá trị, định danh hoặc thời điểm trong bộ thử, ghi rõ tác động tới điều gì có thể kiểm chứng.

## 7. Tình huống phiếu đề nghị chi

### 7.1. Dữ kiện bắt buộc

Dùng đúng quy tắc giả lập:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đủ chứng từ thuộc giám đốc. Phiếu 25 triệu thiếu chứng từ phải trả lại, chưa chọn cấp. Quyền riêng tư và giảm dữ liệu không cho phép bỏ điều kiện nghiệp vụ hoặc làm mất định danh cần chống gộp nhầm.

Bài chưa có danh mục chứng từ, nguồn người giữ vai trò, quyền xem/tải/xuất, căn cứ dùng dữ liệu, thời hạn lưu hoặc điều kiện chia sẻ. Cần xác nhận theo nguồn có thẩm quyền; không tự đặt một chính sách chung từ ví dụ.

### 7.2. Phân biệt mục đích vận hành và đo lường

| Mục đích | Dữ liệu có thể liên quan | Điều cần xác nhận |
|---|---|---|
| Kiểm tra hồ sơ | Số tiền, dữ kiện/tệp chứng từ theo danh mục | Ai đánh giá đủ, trường/tệp nào cần, thông tin không cần trong tệp là gì? |
| Xác định cấp | Số tiền hợp lệ và kết quả đủ chứng từ | Cần bản gốc hay chỉ kết quả kiểm tra có nguồn và hiệu lực? |
| Giao người nhận | Cấp, bộ phận/hiệu lực nếu quy tắc có, nguồn người giữ vai trò | Phạm vi và định danh cá nhân nào cần để giao đúng? |
| Đo chờ/sai cấp | Mã phiếu/lượt, dữ kiện cấp chuẩn, cấp giao đầu và mốc | Có cần họ tên, liên hệ hoặc mọi tệp không; nguồn/đơn vị đúng chưa? |
| Hỗ trợ/đối soát cụ thể | Mã, trạng thái, lý do, dấu vết và thông tin liên quan | Trường hợp nào cần mở rộng đến nội dung gốc, ai được làm? |

Bảng chưa kết luận chỉ cần hoặc luôn được phép dùng từng trường. Nó giúp đặt câu hỏi và chuẩn bị một phạm vi có căn cứ.

### 7.3. Giữ đúng định nghĩa phép đo

Định nghĩa làm việc:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Nếu mẫu số bằng 0, báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần cho chỉ số giao đầu; lịch sử giao lại/bản ghi trùng không tạo phiếu mới.

Có thể cần số tiền để xác định cấp chuẩn, hoặc một kết quả chuẩn có thể đối chiếu từ nguồn đã xác nhận. Lựa chọn phải giữ khả năng kiểm chứng; không bỏ số tiền rồi không còn biết cấp chuẩn được tính đúng không. SQL hỗ trợ sau khi định nghĩa, khóa, nguồn và quyền sử dụng được làm rõ.

Không gọi tổng hợp theo người để đánh giá năng lực cá nhân là cùng mục đích với đo điểm chờ quy trình nếu nội dung đó chưa được xác nhận. Dùng lại dữ liệu cần đánh giá theo mục đích mới và nguồn quyết định phù hợp.

## 8. Chuyển kết quả khảo sát thành yêu cầu

Một phát biểu có thể theo cấu trúc:

> Vai trò **[ai]** được cung cấp **[trường/nhóm dữ liệu và mức chi tiết]** để **[mục đích]**, cho **[phạm vi đối tượng/kỳ]**, bằng **[hành động/giao tiếp]**, theo **[nguồn quyết định]**; vòng đời và bằng chứng xử lý được xác định ở **[nguồn liên quan]**.

Các yêu cầu cụ thể có thể bao gồm phân quyền theo phạm vi, dữ liệu xuất theo mục đích, liên kết thay sao chép, ghi nhận thao tác cần đối soát hoặc xử lý kết thúc lưu giữ. Chỉ chọn khi có nhu cầu và quyết định, không tự thêm mọi biện pháp vào sản phẩm.

### Các điều chưa thể điền phải thành câu hỏi

| Khoảng thiếu | Câu hỏi và tác động |
|---|---|
| Chưa có thời hạn | Nguồn nào quy định theo từng nhóm dữ liệu, sự kiện bắt đầu và cách kết thúc? Chưa thể hoàn thiện quy tắc giữ/xóa |
| Chưa rõ bên nhận | Ai dùng dữ liệu, có truyền tiếp hoặc dùng mục đích khác không? Chưa đủ để chốt giao tiếp |
| Chưa có danh mục chứng từ | Dữ liệu nào thực sự cần và ai kiểm tra? Chưa thể đặc tả đủ hồ sơ |
| Chưa rõ nguồn khóa | Làm sao giữ liên kết không gộp nhầm người/phiếu khi giảm trường? Ảnh hưởng đối soát |
| Chưa rõ dữ liệu thử | Phần nào có thể giả lập, phần nào cần bằng chứng thật? Ảnh hưởng kết luận kiểm thử |

Một câu “tuân thủ quy định hiện hành” không thay các câu hỏi này. Trong nhiệm vụ thật, phải liên kết nguồn áp dụng, phạm vi, người xác nhận và hành vi cần thực hiện, đồng thời tránh tự diễn giải nghĩa vụ pháp lý không được cung cấp.

## 9. Thực hành: xác định dữ liệu cho báo cáo phiếu chi

### Đề bài

Dùng các quy tắc và chỉ số ở phần 7. Mục đích đã được chọn trong bài là **đánh giá chờ và giao sai cấp của quy trình**, chưa có mục đích xếp hạng cá nhân hoặc chia sẻ dữ liệu với nhà cung cấp để cải thiện sản phẩm của họ.

Nguồn giả lập có các nhóm thông tin, chỉ mô tả cấu trúc và **không chứa dữ liệu cá nhân thật**:

| Nhóm | Các trường/nội dung có thể có |
|---|---|
| A — Nhận diện hồ sơ | Mã phiếu, mã lượt giao, bộ phận nếu cần phân nhóm |
| B — Quy tắc | Số tiền, kết quả kiểm tra số tiền, kết quả đủ/thiếu chứng từ, cấp chuẩn và nguồn/phiên bản |
| C — Sự kiện | Cấp giao đầu, mã người nhận, thời điểm giao, bắt đầu xử lý, trạng thái còn chờ |
| D — Nhận diện/liên hệ | Họ tên người đề nghị, mã nhân viên, thông tin liên hệ |
| E — Nội dung gốc | Tệp chứng từ, ghi chú tự do, thông tin khác có thể nằm trong tệp |

Các đề nghị:

| Mã | Đề nghị |
|---|---|
| P1 | Xuất mọi nhóm A–E cho mọi người xem báo cáo vì dữ liệu đã có sẵn |
| P2 | Chỉ bỏ họ tên, giữ mã nhân viên và bảng nối kèm theo rồi gọi là dữ liệu hoàn toàn vô danh |
| P3 | Giữ mọi tệp xuất mãi để có thể dùng cho bất kỳ phân tích nào sau này |
| P4 | Xóa chứng từ ngay sau khi chọn cấp; chưa có nguồn về thời hạn hoặc nghĩa vụ lưu giữ |
| P5 | Dùng dữ liệu giả lập cho ca biên 0 đồng, đúng 20 triệu và thiếu chứng từ, giữ đúng logic |
| P6 | Chuyển toàn bộ hồ sơ sang môi trường thử của nhà cung cấp; bên nhận, mục đích, nơi lưu và thời hạn chưa rõ |
| P7 | Cung cấp tập đo có khóa phiếu/lượt và dữ kiện cần tính, làm rõ việc tra lại hồ sơ chỉ trong trường hợp/phạm vi được xác nhận |

Hãy thực hiện:

1. Phân tích từng đề nghị theo mục đích, mức dữ liệu, bên dùng và vòng đời; không tự kết luận nghĩa vụ pháp lý cụ thể.
2. Đề xuất một tập trường ứng viên cho báo cáo, nêu lý do từng nhóm và phần cần xác nhận.
3. Xác định ít nhất sáu câu hỏi về quyền xem/xuất, bên nhận, thời hạn, bản sao và dùng lại.
4. Viết hai yêu cầu dự thảo có trạng thái rõ, cùng cách kiểm chứng.
5. Nêu giới hạn của P5 khi muốn đánh giá dữ liệu hiện trạng thật.
6. Kiểm tra kết quả ca 0 đồng; 20.000.000 đồng đủ chứng từ; 25.000.000 đồng thiếu chứng từ.
7. Đề xuất cách ghi việc chưa biết để không gọi toàn bộ gói báo cáo sẵn sàng khi phạm vi dữ liệu còn chưa được xác nhận.

### Tự đối chiếu: đánh giá đề nghị

| Đề nghị | Đánh giá theo dữ kiện |
|---|---|
| P1 | Chưa có căn cứ mọi trường/tệp và mọi người đều cần cho mục đích; cần thu hẹp theo câu hỏi và xác nhận phạm vi |
| P2 | Mã và bảng nối vẫn cho phép liên hệ lại; bỏ tên chưa chứng minh hoàn toàn không nhận diện được |
| P3 | Mục đích và vòng đời mở không giới hạn, chưa có nguồn xác nhận; phải khảo sát từng nhu cầu giữ/dùng lại |
| P4 | Tự đặt quy tắc xóa chưa có căn cứ; cần nguồn, thời hạn, sự kiện và bản sao, không xóa theo suy đoán |
| P5 | Phù hợp để kiểm tra logic biên nếu dữ liệu mô phỏng đúng; chưa chứng minh chất lượng hoặc mức phổ biến của dữ liệu thật |
| P6 | Nhiều câu hỏi giao tiếp/vòng đời còn mở; chưa đủ để cam kết chia sẻ toàn bộ hoặc gọi điều kiện đã đáp ứng |
| P7 | Hướng có căn cứ để khảo sát tập đo và kiểm tra lại có giới hạn; vẫn cần đúng nguồn/quyền/định nghĩa và quyết định |

Không kết luận P1/P6 là hợp pháp hay trái một luật cụ thể từ thông tin bài. Kết luận nghiệp vụ là phạm vi và căn cứ chưa đủ để xác nhận; phải tìm đúng nguồn và vai trò theo nhiệm vụ.

### Tự đối chiếu: tập đo ứng viên

Có thể bắt đầu bằng mã phiếu, đơn vị lượt, dữ kiện xác định đủ điều kiện/cấp chuẩn, cấp giao đầu, mốc giao/bắt đầu và trạng thái còn chờ. Bộ phận có thể cần nếu quyết định phân nhóm được chọn. Nguồn/phiên bản quy tắc hỗ trợ tái lập khi có thay đổi.

Mã cá nhân nhận việc có thể cần để đối soát một sai lệch, nhưng việc dùng thường xuyên trong báo cáo tổng hợp phải được giải thích. Không tự đưa họ tên, liên hệ hoặc mọi tệp gốc vào tập đo chỉ vì nguồn có sẵn.

Nếu cần số tiền để tính lại chuẩn, giữ theo phạm vi có căn cứ; nếu dùng cấp chuẩn đã ghi từ nguồn được xác nhận, cần bảo đảm còn cách kiểm chứng. Không gộp mọi giá trị thành một nhãn làm mất ca đúng ngưỡng rồi coi kết quả vẫn đủ để đối chiếu.

### Tự đối chiếu: câu hỏi trọng yếu

- Ai xem báo cáo tổng hợp, ai được tra chi tiết từng phiếu và trong phạm vi nào?
- Ai được tải/xuất, tập trường nào phục vụ tác vụ nào và tệp đi đâu?
- Bên nhận ngoài có vai trò, mục đích, quyền dùng tiếp/truyền tiếp gì đã được xác nhận?
- Thời hạn của từng nhóm dữ liệu dựa trên nguồn nào, tính từ sự kiện nào?
- Bản xuất, môi trường thử, log, bộ nhớ đệm và sao lưu do ai quản lý khi kết thúc sử dụng?
- Dữ liệu sửa hoặc nguồn vai trò thay đổi được cập nhật/giữ lịch sử ra sao để vừa đúng hiện tại vừa đối soát được?
- Khi phục hồi từ bản sao, cách nhận diện dữ liệu đã cần xử lý kết thúc sử dụng là gì?
- Ai có quyền xác nhận mục đích mới như đánh giá cá nhân, và nó cần dữ liệu/bằng chứng gì khác?

Các câu hỏi cần người phụ trách và tác động tới phần việc. Chưa có trả lời không có nghĩa BA tự đặt thời hạn hay bên nhận thay tổ chức.

### Tự đối chiếu: yêu cầu dự thảo và ca

Yêu cầu dự thảo thứ nhất có thể là: “Tập dữ liệu đo chờ/sai cấp cung cấp các trường đã được xác nhận cho mục đích quy trình, theo phạm vi phiếu/kỳ và vai trò người nhận được thống nhất; không tự kèm tệp chứng từ gốc. Danh mục trường, vai trò và phạm vi còn chờ xác nhận nên chưa đủ để gọi là cấu hình hoàn tất.”

Cách kiểm chứng sau xác nhận là đối chiếu tệp/giao tiếp với danh mục trường, thử vai trò/phạm vi đúng và ngoài phạm vi, tính lại chỉ số trên dữ liệu mẫu cùng nguồn. Cần kết quả cụ thể, không chỉ có tài liệu tuyên bố đã kiểm soát.

Yêu cầu dự thảo thứ hai có thể là: “Mỗi nhóm dữ liệu/bản xuất được quản lý theo mục đích, chủ sở hữu, sự kiện bắt đầu lưu và cách xử lý kết thúc đã được nguồn có thẩm quyền xác nhận. Thời hạn, bản sao và điều kiện ngoại lệ còn là câu hỏi chặn phần đặc tả chi tiết.” Cách kiểm chứng phải dựa trên quy tắc được chốt, nguồn và mẫu xử lý thực tế; bài chưa có căn cứ điền một số ngày.

Ca 0 đồng chưa chuyển duyệt; ca 20 triệu đủ chứng từ thuộc giám đốc; ca 25 triệu thiếu chứng từ được trả lại trước chọn cấp. Dữ liệu giả lập kiểm tra được logic này, nhưng không cho tỷ lệ sai cấp hiện trạng hoặc chứng minh mọi hồ sơ thật không có thông tin ngoài dự kiến.

### Tự đối chiếu: trạng thái bàn giao

Có thể bàn giao định nghĩa chỉ số, danh sách trường ứng viên, ma trận vai trò/phạm vi dự thảo và câu hỏi vòng đời. Ghi nội dung nào đã được xác nhận, nguồn nào, phần còn thiếu và quyết định nào chưa thể đưa ra.

Không gọi toàn bộ báo cáo/chia sẻ dữ liệu đã sẵn sàng khi người nhận, mục đích hoặc thời hạn cốt lõi còn chưa rõ. Cũng không bỏ việc phân tích chỉ vì thiếu câu trả lời: tiếp tục phần định nghĩa, mô hình và dữ liệu giả lập đã đủ căn cứ trong phạm vi được giao.

## 10. Truy vết và duy trì khi mục đích thay đổi

Liên kết nhu cầu với mục đích, trường dữ liệu, nguồn, vai trò, giao tiếp, vòng đời và ca kiểm chứng. Khi thêm một báo cáo, đối tác hoặc tính năng, xem lại quan hệ đó thay vì chỉ thêm một cột vào tệp xuất.

Đối với dữ liệu sự kiện giao hàng, cần giữ mã vận đơn và mã sự kiện để nhận diện trùng/sai thứ tự/chưa tới; không thay bằng tên khách hoặc số dòng tổng. Quyền chia sẻ thông tin khách đi kèm phải được phân tích riêng theo mục đích giao tiếp, không tự gộp vì cùng bản tin.

Đối với hoàn tiền, phải phân biệt yêu cầu, lần nhận và giao dịch theo mã để không ghi tiền hai lần hoặc gộp nhầm khách/đơn. Một bộ dữ liệu giảm trường nhưng phá quan hệ đó không đáp ứng yêu cầu đúng nghiệp vụ. Cần tìm cách giữ khóa và bằng chứng trong phạm vi phù hợp.

### Kiểm tra trước khi chốt

- Mỗi nhóm dữ liệu có mục đích cụ thể và nguồn xác nhận không?
- Vai trò/hành động/phạm vi có được tách rõ, gồm tải/xuất và bên nhận ngoài không?
- Nội dung tệp tự do, log và bản sao có nằm trong bức tranh vòng đời không?
- Thời hạn có nguồn, sự kiện bắt đầu và cách xử lý kết thúc rõ không?
- Có giả định bỏ tên hoặc tổng hợp là đã không thể liên hệ người không?
- Giảm dữ liệu có giữ đúng khóa, nghĩa, quy tắc và khả năng kiểm chứng không?
- Dữ liệu giả lập và dữ liệu thật có được dùng đúng mục đích kết luận không?
- Dùng lại cho mục đích mới có được đánh giá và xác nhận thay vì mặc định không?
- Phần chưa có căn cứ có trạng thái, tác động và người cần trả lời không?

Khảo sát quyền riêng tư và vòng đời giúp BA mô tả dữ liệu như một phần của công việc, trách nhiệm và mục đích sử dụng. Kết quả dùng được là phạm vi có căn cứ, quan hệ rõ và yêu cầu kiểm chứng được, đồng thời giữ nguyên tính đúng của quy trình và phép đối soát.