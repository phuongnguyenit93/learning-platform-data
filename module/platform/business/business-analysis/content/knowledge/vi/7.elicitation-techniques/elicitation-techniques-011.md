# Khảo sát tình huống ngoại lệ, công việc thủ công và giải pháp tạm thời

Quy trình chính thức thường mô tả điều kiện thuận lợi: đầu vào đầy đủ, hệ thống hoạt động, người xử lý có mặt và kết quả trả về rõ ràng. Khi điều kiện khác đi, người vận hành có thể gọi điện, giữ bảng riêng, chuyển qua kênh khác hoặc gửi lại yêu cầu. Những việc này giúp công việc tiếp tục, nhưng cũng có thể tạo dữ liệu trùng, bỏ kiểm soát hoặc để một việc chưa hoàn tất bị hiểu là đã xong.

BA cần tìm hiểu các tình huống này bằng thái độ trung lập và bằng chứng cụ thể. Không nên mặc định mọi thao tác thủ công đều kém hiệu quả, hoặc mọi giải pháp tạm đều được phép giữ lại. Cần biết nó giải quyết khó khăn gì, ai có quyền cho phép, quy tắc nào vẫn phải giữ và làm sao đối chiếu kết quả cuối.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt ngoại lệ nghiệp vụ, lỗi hệ thống, việc thủ công có kế hoạch và cách xử lý tạm.
- Khảo sát một ca ngoài luồng từ điều kiện kích hoạt đến kết quả cùng dấu vết.
- Nhận diện rủi ro về quyền hạn, dữ liệu, tiền, gửi lại và trạng thái không rõ.
- Đánh giá phần việc nên giữ, làm rõ, thay đổi hoặc chấm dứt.
- Chuyển phát hiện thành yêu cầu, tiêu chí kiểm tra và trách nhiệm đối soát có căn cứ.

## 1. Gọi đúng loại tình huống

| Loại | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Ngoại lệ nghiệp vụ | Trường hợp cần nhánh xử lý khác luồng thuận lợi nhưng vẫn phải tuân thủ quy tắc. | Phiếu thiếu chứng từ phải trả bổ sung trước khi phân cấp. |
| Đầu vào không hợp lệ | Dữ liệu chưa đáp ứng điều kiện được tiếp tục. | Số tiền bằng 0 trong luồng yêu cầu số nguyên dương. |
| Lỗi hoặc gián đoạn hệ thống | Công cụ không thực hiện hoặc không trả kết quả như dự kiến. | Màn hình không mở, API hết thời gian chờ. |
| Công việc thủ công có kế hoạch | Hoạt động do con người thực hiện, có vai trò và cách kiểm soát rõ. | Người nghiệp vụ xem xét nội dung chứng từ theo phân công. |
| Giải pháp tạm thời | Cách duy trì công việc trong một điều kiện giới hạn, cần quản lý phạm vi và kết thúc. | Ghi danh sách tiếp nhận khi công cụ gián đoạn theo phương án được cho phép. |
| Cách làm ngoài quy định | Hành vi khác với điều kiện bắt buộc chưa có căn cứ cho phép. | Tự đổi số tiền để vượt kiểm tra hoặc gửi thiếu chứng từ đến cấp duyệt. |

Các loại có thể liên quan. Một gián đoạn hệ thống dẫn đến thao tác thủ công; thao tác đó có thể nằm trong kế hoạch hợp lệ hoặc là cách tự xoay xở chưa được kiểm soát. Cần khảo sát từng ca, không chỉ gắn nhãn chung “ngoại lệ”.

### Ngoại lệ không có nghĩa được bỏ quy tắc

Nếu chính sách đã yêu cầu đủ chứng từ trước khi phân cấp, việc thiếu chứng từ là một nhánh trả lại, không tự trở thành quyền chuyển trước rồi bổ sung sau. Người vận hành gọi đó là “ca đặc biệt” chưa chứng minh có thẩm quyền hoặc một ngoại lệ được cho phép.

Trong bối cảnh thật có cơ chế ngoại lệ, BA cần tìm nguồn, phạm vi, người quyết định và bằng chứng áp dụng. Không tự sáng tạo cơ chế đó để hợp thức hóa một hành vi đã quan sát.

### Thủ công không đồng nghĩa với cần tự động hóa toàn bộ

Con người có thể cần đánh giá ngữ cảnh, xác minh hoặc quyết định trong thẩm quyền. Mục tiêu phân tích là làm rõ phần việc, giá trị, công sức và rủi ro. Tự động hóa thao tác lặp có thể hữu ích, nhưng không tự thay thế phán đoán hoặc quyền quyết định nghiệp vụ.

## 2. Vì sao luồng tạm thường bị bỏ sót?

- Người thực hiện quá quen nên không kể khi mô tả quy trình.
- Công việc diễn ra qua điện thoại, giấy, tin nhắn hoặc bảng riêng nên hệ thống chính không có dấu vết.
- Mỗi nhóm dùng tên khác cho cùng vấn đề, hoặc cùng tên cho các cách xử lý khác nhau.
- Người tham gia lo bị đánh giá nên chỉ mô tả quy trình được hướng dẫn.
- Cách làm hiếm chưa xuất hiện trong khung quan sát ngắn.
- Một cách xử lý được gọi “tạm” nhưng đã trở thành phụ thuộc thường xuyên.

BA cần giải thích mục đích tìm hiểu và phạm vi sử dụng thông tin. Hỏi về hành động cùng điều kiện, tránh mở đầu bằng “ai đang không tuân thủ?”. Không hứa bảo mật tuyệt đối vượt điều kiện có thể bảo đảm; không dùng cách khảo sát để che một sai lệch cần xử lý qua đúng cơ chế.

Sự trung lập giúp có thông tin tốt hơn, không có nghĩa chấp nhận mọi cách làm. Khi phát hiện quy tắc bị bỏ, cần ghi rõ khác biệt và đưa đến đúng người xử lý.

## 3. Khảo sát một ca từ đầu đến cuối

Bắt đầu bằng một trường hợp gần đây, sau đó đối chiếu ca bình thường. Cần biết điều kiện nào làm luồng thay đổi và kết quả thực tế được xác nhận thế nào.

### 3.1. Thẻ tình huống

```text
Mã ca và phạm vi, thời điểm:
Giao dịch gốc, mã liên kết và dữ liệu đầu vào:
Điều kiện kích hoạt nhánh khác:
Luồng bình thường lẽ ra diễn ra:
Các bước thực tế, người và công cụ:
Quy tắc, quyền hoặc căn cứ được viện dẫn:
Kết quả mong muốn, kết quả quan sát và phần chưa rõ:
Dấu vết dữ liệu, tiền hoặc trạng thái:
Cách đối soát, người xử lý sai lệch:
Tần suất, công sức và tác động có bằng chứng:
Giả thuyết nguyên nhân, nguồn cần kiểm chứng:
Phạm vi, điều kiện kết thúc nếu là cách tạm:
```

Không cần sao chép toàn bộ hồ sơ thật. Giữ mã và chi tiết đủ cho đối chiếu trong quyền được phép, giảm thông tin nhận diện ngoài mục đích.

### 3.2. Bộ câu hỏi mở và đào sâu

| Chủ đề | Câu hỏi gợi ý |
|---|---|
| Điều kiện phát sinh | “Lần gần nhất không thể làm theo luồng thường, điều gì xảy ra đầu tiên?” |
| Bước thực tế | “Sau đó anh/chị làm gì, ở công cụ nào, ai nhận phần tiếp theo?” |
| Mục đích | “Cách làm này giúp giữ phần công việc nào tiếp tục?” |
| Căn cứ | “Ai có quyền cho phép bước đó? Có hướng dẫn hoặc quyết định nào áp dụng không?” |
| Dữ liệu | “Thông tin nào phải nhập lại, giữ riêng hoặc gửi qua kênh khác?” |
| Kết quả | “Bằng chứng nào cho biết đã hoàn thành, chỉ mới tiếp nhận hay vẫn chưa rõ?” |
| Gửi lại | “Nếu không nhận phản hồi, anh/chị tra cứu hay thực hiện lại thế nào?” |
| Đối soát | “Làm sao biết không bỏ sót hoặc tạo thêm một giao dịch?” |
| Công sức | “Có dữ liệu hoặc cách ghi để biết số lần và thời gian trong một kỳ không?” |
| Kết thúc cách tạm | “Khi nào quay lại luồng chính, ai chuyển dữ liệu và kiểm tra đủ?” |

Nếu người tham gia không biết nguồn hoặc quyền, ghi câu hỏi cần chuyển. Không ép họ đoán hoặc xem lời kể là sự cho phép đã được xác nhận.

## 4. Dùng nhiều nguồn để tìm phần việc ẩn

| Nguồn | Có thể giúp biết | Cần kiểm tra thêm |
|---|---|---|
| Phỏng vấn theo ca | Điều kiện, mục đích, trải nghiệm và các bước ngoài hệ thống. | Ví dụ, nguồn quyết định, tần suất. |
| Quan sát/shadowing | Thao tác chuyển công cụ, hỏi lại, ghi riêng hoặc chờ. | Giới hạn thời gian, mức ảnh hưởng của người quan sát. |
| Nhật ký và bản ghi giao dịch | Các sự kiện, mã, lần gửi và trạng thái được ghi. | Ý nghĩa trường, dữ liệu thiếu, kênh không được ghi. |
| Hồ sơ hỗ trợ/sự cố | Ngoại lệ lặp lại và cách xử lý đã được ghi nhận. | Cách phân loại, việc chưa báo và nội dung nhạy cảm. |
| Bảng theo dõi hoặc biểu mẫu tạm | Dữ liệu cần giữ, việc nhập lại và đối soát. | Ai sở hữu, quyền xem, phiên bản, tình trạng cập nhật. |
| Hướng dẫn và quyết định | Cách tạm được cho phép hoặc quy tắc cần giữ. | Phiên bản, phạm vi, hiệu lực và người đúng quyền. |

Không coi vắng nhật ký là bằng chứng chắc chắn không có hoạt động. Một việc có thể diễn ra ngoài hệ thống hoặc nguồn thu thập chưa đủ. Ngược lại, một dòng được ghi “đã xong” chưa tự chứng minh giao dịch thực sự hoàn tất.

Khi phát hiện cách làm khác nhau giữa các đơn vị, ghi điều kiện và nguồn. Không chọn ngay cách phổ biến nhất làm quy tắc chung; có thể các đơn vị có quyền, dữ liệu hoặc phạm vi khác nhau.

## 5. Phân tích tác động và chọn phần cần xử lý

### 5.1. Rủi ro không chỉ là thời gian

| Mặt | Câu hỏi đánh giá |
|---|---|
| Quyền hạn | Có quyết định hoặc phân công vượt quyền, thiếu căn cứ hay sai cấp không? |
| Dữ liệu | Có nhập lại, sai định danh, mất lịch sử, nhiều bản không khớp không? |
| Tiền | Có nguy cơ thực hiện trùng, tính thiếu, vượt tổng hoặc không rõ kết quả không? |
| Trạng thái | Có nhầm “đã nhận”, “đã gửi”, “đã xem xét” và “đã thành công” không? |
| Bảo mật | Dữ liệu có được đưa vào kênh hoặc công cụ ngoài mục đích/quyền không? |
| Khả năng vận hành | Cách tạm có phụ thuộc một người, một tệp hoặc trí nhớ không? |
| Đối soát | Có biết danh sách kỳ vọng, thực tế, sai lệch và người xử lý không? |
| Giá trị/công sức | Nó giải quyết khó khăn nào, đồng thời chuyển thêm việc sang ai? |

Một ca ít gặp nhưng có thể hoàn tiền hai lần cần được cân nhắc theo tác động, không chỉ xếp thấp vì tần suất. Một việc thủ công lặp nhiều cũng không tự động đáng tự động hóa nếu công sức thấp và phần kiểm soát cần giữ chưa rõ.

### 5.2. Những hướng xử lý có thể lựa chọn

- Giữ việc thủ công có giá trị, làm rõ trách nhiệm và bằng chứng.
- Bổ sung hướng dẫn hoặc nhánh xử lý ngoại lệ đã được xác nhận.
- Sửa lỗi hoặc khoảng trống hệ thống gây ra cách xoay xở.
- Giảm nhập lại, giữ mã liên kết, hỗ trợ tra cứu và đối soát.
- Thiết lập hoặc điều chỉnh phương án dự phòng có kiểm soát trong phạm vi được phép.
- Kết thúc cách tạm khi nguyên nhân đã được xử lý, đồng thời chuyển và đối chiếu dữ liệu còn lại.

BA đưa phân tích cùng lựa chọn đến đúng người quyết định. Không giữ một cách sai vì nó đang giúp nhanh hơn, nhưng cũng không xóa một bảng tạm trước khi biết còn công việc chưa được chuyển về nguồn chính.

## 6. Quản lý giải pháp tạm như một phần thay đổi có giới hạn

Một cách tạm nên có:

```text
Mục đích và điều kiện được dùng:
Phạm vi giao dịch, đơn vị, thời gian:
Người có quyền cho phép, người thực hiện, người giám sát:
Quy tắc và giới hạn không được bỏ:
Dữ liệu phải giữ, định danh và nơi lưu được phép:
Cách tránh trùng, mất và nhầm trạng thái:
Đối soát trong khi dùng và khi quay lại luồng chính:
Người xử lý sai lệch, kênh báo sự cố:
Điều kiện/ngày xem lại, kết thúc hoặc gia hạn đúng thẩm quyền:
Cách chuyển giao và giữ lịch sử cần thiết:
```

Không phải cách tạm nào cũng cần một hồ sơ dài. Mức quản lý cần tương xứng tác động, nhưng các câu hỏi về quyền, dữ liệu, đối soát và kết thúc không nên bị bỏ trống chỉ vì tên gọi có chữ “tạm”.

Nếu chưa có căn cứ cho phép, ghi đó là cách làm quan sát được và điều cần xử lý, chưa gọi là phương án dự phòng được phê duyệt. Một người vận hành có thể mô tả điều đã làm, không tự xác nhận tính hợp lệ của mọi bước.

### Quay lại luồng chính không chỉ là nhập lại

Trước khi nhập hoặc gửi lại dữ liệu từ cách tạm, cần biết giao dịch nào đã thực hiện, mã nào tương ứng, kết quả nào chưa rõ và ai xác nhận. Nhập lại mọi dòng có thể tạo trùng; bỏ mọi dòng có thể làm thất lạc công việc.

Giữ danh sách đối chiếu, xử lý xung đột theo thẩm quyền và xác nhận phần còn mở. Sau đó mới kết thúc công cụ tạm theo cách lưu giữ áp dụng. Không xóa dấu vết lỗi để làm báo cáo sạch hơn.

## 7. Tình huống duyệt phiếu: linh hoạt cách hỗ trợ, giữ đúng quy tắc

Dữ kiện giả lập, số tiền tính bằng đồng Việt Nam:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Số tiền 0, âm hoặc có phần lẻ không hợp lệ. Không đổi thành 1 đồng hoặc tự làm tròn chỉ để vượt kiểm tra. Nếu dữ liệu gốc sai và cần sửa hợp lệ, phải xác minh đúng giá trị cùng quyền sửa, giữ dấu vết theo quy trình; không bịa giá trị.

Phiếu 25 triệu thiếu chứng từ phải trả bổ sung trước chọn cấp. Phiếu đúng 20 triệu đủ chứng từ thuộc giám đốc. Việc người có thẩm quyền bận không tự cấp quyền cho người khác; nếu bối cảnh thật có ủy quyền, phải xác nhận nguồn, phạm vi và điều kiện, không tự giả định trong bài.

### Đo kết quả mà không giấu luồng tạm

Có thể dùng:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu; sửa lại không xóa sai trước đó. Mẫu số bằng 0 thì tỷ lệ chưa xác định; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng cùng tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Nếu phiếu đã xử lý ngoài công cụ mà thiếu mốc, phải ghi giới hạn và tìm bằng chứng, không dùng thời điểm nhập lại làm mốc giao ban đầu một cách tùy ý.

Thời điểm có quyết định còn gồm xử lý, khác bắt đầu xem xét. Thời gian chuẩn bị/bổ sung cần đo riêng nếu muốn đánh giá toàn bộ trải nghiệm. Cách tạm có thể làm bảng chính trông nhanh hơn vì việc chậm biến mất khỏi nguồn; BA cần kiểm tra sự bao phủ của dữ liệu.

## 8. Hai ngoại lệ tích hợp cần hiểu đúng

### Hoàn tiền: không rõ kết quả khác với đã thất bại

Đơn hàng giả lập có giá trị **900.000 đồng**, hai yêu cầu hoàn **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai gửi trùng. Nếu hệ thống hết thời gian chờ phản hồi, chưa thể tự kết luận khoản hoàn chưa được thực hiện. Cần tra cứu và đối soát theo định danh nghiệp vụ trước khi xử lý tiếp theo cơ chế được xác nhận.

Trong dữ kiện dùng để đối chiếu, cả hai yêu cầu độc lập đã thành công, bản gửi trùng của yêu cầu 200.000 đồng không tạo khoản hoàn mới. Tổng hoàn đúng **500.000 đồng**, phần giá trị đơn hàng chưa hoàn **400.000 đồng**. Không cộng thành 700.000 đồng theo số lần gửi; cũng không khử trùng chỉ theo số tiền vì có thể có các yêu cầu độc lập cùng giá trị.

Cần khảo sát mã yêu cầu, lịch sử lần gửi, nguồn kết quả, cách xử lý đồng thời và trách nhiệm khi nguồn mâu thuẫn. Việc gửi lại có thể là hành vi kỹ thuật được thiết kế, nhưng phải bảo vệ ý nghĩa “một yêu cầu nghiệp vụ không tạo khoản hoàn trùng”.

### Giao hàng: sự kiện thiếu cần nguồn đối soát

Đối soát API giao hàng theo **mã vận đơn và mã sự kiện**. Sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Không cập nhật trạng thái chỉ theo thứ tự nhận, không đếm một sự kiện trùng thành hai hoạt động và không tự bịa sự kiện để lấp chuỗi.

Cần phân biệt thời điểm xảy ra và nhận, xác định nguồn tham chiếu, người xử lý thiếu/xung đột cùng cách tra cứu lại. Một khoảng chưa nhận thông báo chưa tự cho biết sự kiện nào đã xảy ra; phải có nguồn kỳ vọng hoặc bằng chứng phù hợp.

Hai bối cảnh này độc lập với duyệt phiếu; không cộng dữ liệu hoặc dùng chính sách tiền của một luồng làm quy tắc cho luồng khác.

## 9. Bài thực hành: cách tạm đang giải quyết hay che khuất điều gì?

### Đề bài và sáu ca giả lập

Dùng quy tắc duyệt phiếu mục 7 và dữ kiện tích hợp mục 8. Không có ủy quyền thay cấp duyệt, ngoại lệ chứng từ hoặc cơ chế đổi số tiền nào khác được cung cấp.

| Ca | Điều đã được ghi nhận |
|---|---|
| X1 | Phiếu có số tiền gốc 0 bị chặn. Người nhập đề nghị đổi thành 1 đồng để hệ thống cho qua, không có bằng chứng giá trị gốc sai. |
| X2 | Phiếu 25 triệu thiếu chứng từ được phân giám đốc qua kênh khác, dự định nhắc bổ sung sau. |
| X3 | Phiếu đúng 20 triệu, đủ chứng từ được chuyển trưởng bộ phận vì giám đốc đang bận. Chưa có bằng chứng ủy quyền áp dụng. |
| X4 | Khi giao diện không mở, người tiếp nhận ghi phiếu 19 triệu đủ chứng từ vào bảng tạm, cột trạng thái ghi “đã duyệt”. Chưa có bằng chứng cấp có thẩm quyền đã xem xét/chấp thuận hoặc bảng này được cho phép dùng theo cách đó. |
| X5 | Đơn 900.000 đồng: R01 hoàn 300.000 đồng; R02 hoàn 200.000 đồng, bị gửi lại một lần sau khi không thấy phản hồi. Nguồn đối soát sau đó xác nhận R01, R02 thành công một lần mỗi yêu cầu, bản gửi lại không tạo khoản hoàn thêm. |
| X6 | Vận đơn W01 nhận E03 “đã giao”, sau đó E02 “đang vận chuyển”, rồi nhận lại E03. Nguồn tham chiếu xác nhận E01 tồn tại nhưng chưa có ở kênh thông báo đến lúc chốt. Thứ tự xảy ra là E01 → E02 → E03. |

Thực hiện:

1. Phân loại từng ca: đầu vào/ngoại lệ, việc thủ công, cách tạm, sai lệch hoặc kết quả chưa rõ. Có thể có nhiều loại liên quan.
2. Nêu hành vi đúng và điều không được tự hợp thức hóa ở X1–X4.
3. Tính tổng hoàn thành công và phần giá trị chưa hoàn X5; tách yêu cầu nghiệp vụ khỏi lần gửi.
4. Với X6, chỉ ra trùng, sai thứ tự nhận và thiếu so với nguồn; đề xuất câu hỏi đối soát, không tự tạo sự kiện.
5. Viết năm câu hỏi khảo sát sâu X4 để hiểu mục đích, quyền, trạng thái, dữ liệu và cách quay lại hệ thống chính.
6. Lập một thẻ quản lý cách tạm cho X4 ở dạng đề xuất cần xác nhận; không biến đề xuất thành chính sách đã được duyệt.
7. Nêu dữ liệu còn thiếu để đo công sức, thời gian chờ và mức phổ biến của các cách làm.

Hãy tự phân tích trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Phân loại không che mất sai lệch**

X1 có đầu vào không hợp lệ và đề nghị làm sai dữ liệu để vượt kiểm tra. X2 có thiếu chứng từ, dùng kênh khác không làm biến mất lỗi kiểm soát. X3 là sai cấp trong dữ kiện, chưa có căn cứ ngoại lệ.

X4 có gián đoạn công cụ và công việc thủ công/cách tạm quan sát được; tính hợp lệ cùng ý nghĩa trạng thái chưa đủ căn cứ. X5 gồm kết quả ban đầu chưa rõ và hành vi gửi lại, sau đó có nguồn xác nhận hai yêu cầu thành công không trùng. X6 là ngoại lệ tích hợp về thứ tự, trùng và thông báo thiếu so với nguồn.

Không phải mọi ca đều là lỗi phần mềm. Cũng không phải mọi cách giúp công việc tiếp tục đều được phép giữ nguyên.

**2. Hành vi X1–X4**

X1 phải giữ kết quả số tiền không hợp lệ; chỉ sửa khi có căn cứ đúng giá trị cùng quyền phù hợp, không thay 0 bằng 1 để cho qua. X2 phải trả bổ sung trước chọn cấp, dù 25 triệu thuộc ngưỡng giám đốc khi đủ điều kiện. X3 đúng 20 triệu đủ chứng từ phải đến giám đốc; chưa có căn cứ cho trưởng bộ phận thay trong bài.

X4 chưa thể gọi “đã duyệt” theo nghĩa đã chấp thuận chỉ vì được ghi vào bảng. Cần xác minh bảng dùng để tiếp nhận, phân công hay ghi quyết định; ai thực hiện/xác nhận và có bằng chứng gì. Với 19 triệu đủ điều kiện, cấp xem xét theo quy tắc là trưởng bộ phận, nhưng bài chưa cho bằng chứng đã có quyết định. Không tự bổ sung quyết định hoặc nhập lại như đã hoàn tất.

**3. Đối soát hoàn tiền**

```text
Hai yêu cầu nghiệp vụ: R01 và R02
Ba lần gửi: một của R01, hai của R02
Tổng hoàn thành công = 300.000 + 200.000 = 500.000 đồng
Phần giá trị đơn hàng chưa hoàn = 900.000 − 500.000 = 400.000 đồng
```

Nguồn đối soát xác nhận kết quả sau thời điểm chưa rõ. Không dùng việc hết thời gian chờ làm bằng chứng phải tạo thêm yêu cầu độc lập hoặc hoàn thêm tiền. Kết quả đúng trong ca không tự chứng minh mọi cách gửi lại của hệ thống đều an toàn; cần khảo sát cơ chế và các tình huống khác.

**4. Đối soát giao hàng**

Cặp `(W01, E03)` nhận hai lần là bản gửi trùng của một sự kiện trong dữ kiện. E02 đến sau E03 dù xảy ra trước: thứ tự nhận khác thứ tự xảy ra. E01 có trong nguồn tham chiếu nhưng thiếu ở kênh thông báo đến thời điểm chốt.

Cần hỏi nguồn nào xác nhận và cách lấy lại E01, hệ thống giữ các lần nhận thế nào, trạng thái nào được dùng và ai xử lý nếu nội dung cùng mã xung đột. Không lùi về đang vận chuyển chỉ vì E02 đến sau; không tự viết E01 từ phỏng đoán luồng. Chưa có dữ liệu để kết luận nguyên nhân thất lạc hoặc lỗi cố ý của đối tác.

**5. Câu hỏi X4**

- “Bảng tạm giúp tiếp tục bước nào khi giao diện không mở?”
- “Ai cho phép dùng, trong phạm vi và thời gian nào; có hướng dẫn hoặc quyết định không?”
- “Cột ‘đã duyệt’ chỉ đã tiếp nhận, đã phân công hay đã có chấp thuận; bằng chứng ở đâu?”
- “Mã nào liên kết với phiếu gốc, ai được sửa/xem, làm sao biết có trùng hoặc thiếu?”
- “Khi hệ thống trở lại, ai kiểm tra giao dịch đã làm, nhập phần nào và xác nhận danh sách còn mở?”

Có thể hỏi thêm công sức, loại giao dịch và trách nhiệm sau kết thúc. Không hỏi theo cách ngầm cho rằng người tiếp nhận cố che dữ liệu.

**6. Thẻ quản lý ở trạng thái đề xuất**

```text
Mã: TEMP-RECEIVE-01 — đề xuất, chưa được xác nhận.
Mục đích: giữ thông tin tiếp nhận khi giao diện gián đoạn.
Phạm vi: cần chủ quy trình/cơ chế vận hành xác nhận đơn vị, loại phiếu, thời gian.
Giới hạn: không tự chấp thuận, không bỏ số tiền/chứng từ/ngưỡng duyệt.
Trạng thái: phân biệt đã tiếp nhận, chờ xác minh, đã phân công và quyết định có bằng chứng.
Dữ liệu: mã phiếu, đầu vào cần thiết, thời điểm, người ghi, liên kết nguồn.
Quyền/lưu: công cụ được phép, người xem/sửa cùng thời hạn theo quy định áp dụng.
Đối soát: kiểm tra từng mã với hệ thống trước khi nhập hoặc gửi lại; xử lý xung đột đúng quyền.
Trách nhiệm: cần giao người thực hiện, người xác nhận và người xử lý sai lệch.
Kết thúc: khi luồng chính sẵn, đối chiếu đủ, chuyển việc mở và xác nhận đóng cách tạm.
```

Thẻ là câu hỏi cùng phương án để xem xét, chưa cấp phép thực hiện hoặc làm X4 hợp lệ hồi tố. Nếu không được chấp thuận, cần lựa chọn khác theo đúng cơ chế vận hành.

**7. Dữ liệu còn thiếu và bước tiếp**

Cần kỳ đo, danh sách giao dịch đủ phạm vi, số lần theo loại, công sức người làm và công nhập lại/đối soát; hai mốc giao/bắt đầu xem xét đúng ý nghĩa; trạng thái chứng từ và cấp phân đầu; danh sách việc chưa hoàn tất cùng thời điểm chốt. Cần cả dấu vết ngoài hệ thống trong quyền được phép để không bỏ sót phần chậm.

Sáu ca được chọn để luyện nhận diện không cung cấp tỷ lệ toàn bộ hoạt động. Đánh giá tiếp nên kết hợp phỏng vấn, quan sát, nhật ký và nguồn quyết định, giữ dữ liệu tối thiểu đủ cho mục đích. Một phát hiện có ích phải dẫn đến trách nhiệm và hành động phù hợp, đồng thời không đánh mất nhu cầu mà người vận hành đang cố đáp ứng.