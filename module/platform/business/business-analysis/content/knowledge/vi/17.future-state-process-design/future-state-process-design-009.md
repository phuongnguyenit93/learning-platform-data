# Kiểm chứng To-Be bằng walkthrough, prototype và kịch bản thực tế

Một sơ đồ To-Be có thể được cả phòng họp đồng ý nhưng vẫn thiếu đường xử lý quan trọng. Người dùng có thể bấm hết prototype mà chưa hiểu việc tiếp theo, còn một giao diện trông đúng chưa chứng minh hệ thống đã chặn phân công sai. BA cần chọn cách kiểm chứng phù hợp với câu hỏi và mức bằng chứng cần có.

Bài học hướng dẫn kết hợp walkthrough, prototype và kịch bản thực tế để tìm khoảng trống của thiết kế trước khi triển khai rộng. Tình huống chính là duyệt phiếu đề nghị chi. Một ca hoàn tiền độc lập minh họa việc kiểm tra yêu cầu gửi trùng. Các kết quả và dữ liệu được nêu là giả lập phục vụ học tập.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt mục tiêu của walkthrough, kiểm chứng prototype và quan sát vận hành.
- Chọn người tham gia, dữ liệu và kịch bản theo vấn đề cần xác minh.
- Lần theo vai trò, dữ liệu, điều kiện và điểm bàn giao trong To-Be.
- Ghi nhận kết quả mong đợi, thực tế quan sát và giới hạn bằng chứng.
- Nhận diện các trường hợp biên, bổ sung, sai cấp và dữ liệu thiếu.
- Chuyển phát hiện thành yêu cầu hoặc việc cần làm rõ có người phụ trách.
- Đo thời gian chờ và tỷ lệ sai cấp mà không dùng tốc độ bấm prototype thay cho thời gian nghiệp vụ.

## 2. Kiểm chứng điều gì, bằng cách nào?

| Câu hỏi | Cách phù hợp | Bằng chứng có thể thu được |
|---|---|---|
| Luồng có đủ bước, đúng thứ tự và rõ trách nhiệm không? | Walkthrough theo kịch bản | Chỗ thiếu đầu vào, nhánh, người nhận hoặc điều kiện |
| Người dùng có hiểu và thực hiện được công việc dự kiến không? | Prototype và quan sát thao tác | Cách tìm chức năng, hiểu phản hồi, lỗi sử dụng |
| Cơ chế đã triển khai có thực hiện đúng điều kiện và ghi dữ liệu không? | Kiểm tra hành vi thực thi, tích hợp hoặc nghiệm thu phù hợp | Kết quả xử lý, công việc được tạo, lịch sử và dữ liệu thực tế |
| To-Be có tạo kết quả vận hành mong đợi không? | Pilot và đo theo định nghĩa đã chốt | Thời gian chờ, sai cấp, hoàn thành, tồn đọng và phản hồi |

Một phương pháp có thể hỗ trợ nhiều câu hỏi nhưng không tự thay thế các phương pháp khác. Walkthrough cho thấy logic hợp lý chưa chứng minh phần mềm thực thi đúng. Prototype dùng dữ liệu giả có thể chứng minh cách hiểu màn hình, chưa chứng minh tích hợp hoặc năng lực xử lý thực tế.

Kết quả “người dùng thấy ổn” cần được làm rõ: họ đồng ý quy tắc, hiểu giao diện, hoàn thành nhiệm vụ hay chỉ thích cách trình bày?

## 3. Đặt phạm vi và tiêu chí trước buổi kiểm chứng

### 3.1. Bắt đầu từ các giả thuyết của thiết kế

Ví dụ, một To-Be có thể dựa trên các giả thuyết:

- Kiểm tra số tiền sớm giúp tránh phiếu không hợp lệ đi sâu.
- Phản hồi bổ sung rõ giúp người đề nghị biết phải làm gì.
- Chọn cấp tại điểm đủ điều kiện giảm chuyển sai.
- Trạng thái gắn vai trò giúp giảm việc không rõ nơi nhận.

Mỗi giả thuyết cần kịch bản và bằng chứng tương ứng. Không chỉ trình chiếu toàn bộ sơ đồ rồi hỏi “mọi người có ý kiến gì không”.

### 3.2. Phân biệt tiêu chí đã có với câu hỏi còn mở

| Loại nội dung | Cách xử lý trong buổi kiểm chứng |
|---|---|
| Quy tắc đã được xác nhận | Dùng làm kết quả mong đợi để đối chiếu |
| Giả định thiết kế | Ghi rõ và tìm bằng chứng hoặc xác nhận phù hợp |
| Chính sách chưa được cung cấp | Ghi câu hỏi, người cần xác nhận; không tự chọn đáp án |
| Lựa chọn giao diện | Quan sát người dùng và so sánh các cách hiểu |
| Giới hạn của prototype | Nêu rõ phần mô phỏng, chưa triển khai hoặc chưa tích hợp |

Không dùng biểu quyết của buổi workshop để thay đổi một quy tắc thẩm quyền mà người tham gia chưa có quyền xác nhận.

## 4. Căn cứ tình huống duyệt phiếu đề nghị chi

### 4.1. Quy tắc bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ; không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp chưa phải chấp thuận khoản chi. Bài chưa có danh mục chứng từ, SLA, chính sách tự duyệt hoặc ủy quyền.

### 4.2. Giả định cho walkthrough và prototype

Bài giả định:

- Người đề nghị lập, sửa và bổ sung phiếu.
- Kế toán tiếp nhận xác nhận điều kiện đầu vào và theo dõi việc cần làm rõ.
- Hệ thống hỗ trợ kiểm tra số tiền và chọn cấp sau khi đủ điều kiện.
- Cấp phù hợp thực tế xem xét và ra quyết định.
- Sau sửa hoặc bổ sung, kiểm tra lại dữ liệu hiện tại từ số tiền trước.
- Phạm vi kết thúc ở quyết định về phiếu, chưa bao gồm thanh toán.
- Kịch bản sửa dữ liệu trước phân công được cho phép trong mô hình thực hành.

Các giả định phải được giữ trong ghi chú buổi kiểm chứng. Nếu cần áp dụng thật, phải xác nhận với bên có thẩm quyền.

Kết quả “đủ/thiếu chứng từ” là dữ kiện đã cho của bài. Không tự tạo danh mục chứng từ bắt buộc để lấp chỗ trống.

## 5. Chuẩn bị một walkthrough có thể phát hiện vấn đề

Walkthrough là cùng người có liên quan đi từng bước qua một kịch bản cụ thể, sử dụng dữ liệu để xem quy trình sẽ vận hành ra sao.

### 5.1. Chọn người theo trách nhiệm

| Vai trò tham gia đề xuất | Góc nhìn cần đóng góp |
|---|---|
| Người đề nghị | Hiểu cách gửi, phản hồi sửa và theo dõi kết quả |
| Kế toán tiếp nhận | Điều kiện đầu vào, cách xác nhận, trả bổ sung và phân công |
| Đại diện cấp duyệt | Thông tin cần để nhận việc và quyết định |
| Người có thẩm quyền xác nhận nghiệp vụ | Giải quyết câu hỏi về quy tắc trong phạm vi quyền |
| Nhóm triển khai | Tính thực hiện được và dữ liệu cần ghi nhận |
| BA/người điều phối | Dẫn kịch bản, ghi bằng chứng, câu hỏi và quyết định |

Một người đóng vai giả lập giúp tìm khoảng trống nhưng không thay thế xác nhận từ người có thẩm quyền. Nếu thiếu đại diện quan trọng, ghi giới hạn, không coi sự im lặng là đồng ý.

### 5.2. Dùng thẻ kịch bản

Một thẻ kịch bản nên có:

- Mã, mục tiêu và giả thuyết cần kiểm chứng.
- Vai trò thực hiện.
- Trạng thái ban đầu và dữ liệu.
- Sự kiện kích hoạt.
- Kết quả mong đợi theo căn cứ.
- Điểm cần quan sát hoặc bằng chứng cần lấy.
- Phần chưa có quy tắc hoặc nằm ngoài phạm vi.

Ví dụ thẻ:

| Thành phần | Nội dung |
|---|---|
| Mã | SC-06 |
| Mục tiêu | Kiểm tra không chọn cấp trước khi bổ sung |
| Dữ liệu | Số tiền 20.000.000 đồng, chứng từ thiếu |
| Kết quả mong đợi | Số tiền qua kiểm tra; phiếu đi bổ sung; chưa có cấp duyệt |
| Điểm quan sát | Dữ liệu cấp, công việc được tạo, phản hồi và vai trò phải làm tiếp |
| Giới hạn | Chưa đánh giá danh mục chứng từ cụ thể |

### 5.3. Lần theo từng điểm bàn giao

Tại mỗi bước, hỏi:

1. Token/công việc đến đây từ đâu?
2. Vai trò nào làm việc tiếp?
3. Dữ liệu nào đã có, của phiên bản nào?
4. Điều kiện được đánh giá bằng kết quả nào?
5. Đầu ra là gì và ai nhận?
6. Nếu kết quả không như dự kiến, đường xử lý nào được dùng?
7. Dấu vết nào cho phép kiểm tra lại sau này?

Nếu mọi người trả lời “bên khác lo” nhưng không chỉ được bên nhận hoặc điều kiện nhận, đó là phát hiện của thiết kế. Không bỏ qua bằng cách ghi một task chung **Xử lý phát sinh**.

## 6. Chọn mức prototype theo câu hỏi

| Mức prototype | Hữu ích để kiểm tra | Giới hạn |
|---|---|---|
| Giấy hoặc màn hình tĩnh | Thuật ngữ, thông tin cần có, cách bố trí và trạng thái | Không chứng minh điều kiện thực thi |
| Bấm chuyển màn hình | Điều hướng, việc người dùng hiểu phải làm tiếp | Có thể chỉ là các liên kết đã dựng sẵn |
| Có trạng thái và dữ liệu giả lập | Nhánh theo dữ liệu, phản hồi và lịch sử trong phạm vi mô phỏng | Không chứng minh backend hoặc đối tác thực sự xử lý |
| Bản chạy có các thành phần thực thi trong phạm vi thử | Hành vi và ghi nhận trong môi trường đó | Chưa tự đại diện tải, dữ liệu và vận hành thực tế |

Không cần tăng độ giống sản phẩm nếu câu hỏi chỉ là người dùng có hiểu thông báo thiếu chứng từ hay không. Ngược lại, một bộ ảnh tĩnh không đủ để kiểm tra thay đổi số tiền có làm tính lại cấp hay không.

Trước buổi dùng prototype, nêu rõ phần nào là mô phỏng, dữ liệu nào giả lập và có tạo tác động thật hay không. Không để người tham gia tưởng việc bấm “gửi” đã đưa phiếu đến người duyệt thật.

### 6.1. Giao diện đúng chưa chứng minh dữ liệu đúng

Prototype có thể ẩn trường cấp duyệt khi chứng từ thiếu. Điều đó hữu ích để kiểm tra cách hiểu. Nhưng nếu cơ chế phía sau vẫn tạo phân công giám đốc, hành vi nghiệp vụ chưa đúng.

Cần chọn bằng chứng theo mức kiểm chứng:

- Ở thiết kế: nhánh và điều kiện thể hiện đúng.
- Ở prototype: trạng thái mô phỏng và phản hồi đúng.
- Ở thực thi: dữ liệu, công việc và lịch sử thực sự không tạo cấp sớm.
- Ở vận hành: theo dõi tỷ lệ sai lệch và thời gian trên dữ liệu thực tế.

Không gắn nhãn “đã kiểm chứng tích hợp” cho một kết quả chỉ quan sát trên dữ liệu giả.

### 6.2. Quan sát mà không dẫn người dùng đến đáp án

Giao nhiệm vụ theo mục tiêu, ví dụ: “Bạn cần gửi phiếu này và xử lý phản hồi nếu có.” Tránh hướng dẫn ngay vị trí nút hoặc nói trước “hãy chọn giám đốc”.

Ghi người dùng đã làm gì, nói gì và nơi họ dừng. Nếu phải giải thích để họ tiếp tục, ghi rõ có hỗ trợ. Một lần hoàn thành nhờ người điều phối chỉ đường khác với hoàn thành độc lập.

Câu “có hiểu không?” thường cho ít bằng chứng hơn việc yêu cầu người dùng giải thích họ sẽ làm gì tiếp và vì sao.

## 7. Bộ kịch bản cần bao phủ

| Mã | Dữ liệu/sự kiện | Kết quả mong đợi chính |
|---|---|---|
| SC-01 | Số tiền 0 | Không hợp lệ, chưa đi đến chọn cấp |
| SC-02 | Số tiền âm | Không hợp lệ, chưa đi đến chọn cấp |
| SC-03 | Số tiền 19.500.000,5 đồng | Không hợp lệ do thập phân, không làm tròn |
| SC-04 | 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| SC-05 | 20.000.000 đồng, đủ chứng từ | Giám đốc |
| SC-06 | 20.000.000 đồng, thiếu chứng từ | Bổ sung trước, chưa có cấp được chọn |
| SC-07 | Bản gửi lại đổi số tiền từ dưới ngưỡng lên đúng ngưỡng, đủ chứng từ | Kiểm tra bản hiện tại, không giữ cấp tính từ bản cũ |
| SC-08 | Phát hiện phân công sai rồi sửa | Sửa có lịch sử, giữ lần đầu để đối chiếu |
| SC-09 | Phiếu đủ điều kiện đã phân công nhưng chưa bắt đầu | Có trạng thái và tuổi hàng đợi; cơ chế nhắc cần quy tắc riêng |
| SC-10 | Đã bắt đầu nhưng thiếu dấu thời gian | Báo thiếu dữ liệu, không coi là chưa bắt đầu hoặc chờ bằng 0 |

SC-07 dựa trên giả định cho phép sửa trước phân công của bài. Không suy ra quyền sửa sau quyết định hoặc mọi cơ chế sửa ngoài phạm vi.

SC-08 là kịch bản đưa lỗi vào để kiểm tra xử lý và bằng chứng, không phải hành vi mong muốn của To-Be. SC-09 không tự tạo một thời hạn chuyển cấp. Chưa có SLA hoặc ủy quyền thì cần ghi câu hỏi mở.

Có thể bổ sung kịch bản theo rủi ro và dữ liệu khảo sát. Không chỉ chọn các trường hợp thuận lợi đã được dựng sẵn trên prototype.

## 8. Tổ chức buổi kiểm chứng

### 8.1. Trình tự đề xuất

1. Nêu phạm vi, mục tiêu, phần mô phỏng và quy tắc đã có.
2. Giao thẻ kịch bản, không đưa lời giải trước cho người thao tác.
3. Cho vai trò đi qua các bước, ghi dữ liệu và trách nhiệm tại từng điểm.
4. Ghi kết quả thực tế cùng chỗ phải giải thích hoặc dừng lại.
5. Đối chiếu với kết quả mong đợi và căn cứ.
6. Phân loại phát hiện, xác định người xử lý và phần cần xác nhận.
7. Chọn kịch bản cần kiểm chứng lại sau khi thay đổi.

Không biến buổi walkthrough thành chỉ đọc tên task. Cần dùng một phiếu cụ thể để kiểm tra kết quả mỗi nhánh.

### 8.2. Tách thời gian của buổi thử và thời gian nghiệp vụ

Người điều phối có thể nói “giả sử đã chờ 40 phút” sau một phút trò chuyện. Đây là thời gian mô phỏng để kiểm tra nhánh, không phải số đo năng lực xử lý.

Thời gian bấm prototype cũng không bằng thời gian xét duyệt thật. Người dùng trong buổi thử có thể không đọc đủ hồ sơ hoặc không chịu tải công việc bình thường.

Muốn đo chờ thực tế cần dấu phân công và bắt đầu xem xét trong phạm vi vận hành. Muốn ước lượng bằng mô phỏng cần tham số và giả định riêng.

## 9. Ghi phát hiện để có thể xử lý

Một bản ghi nên tách ba phần: kết quả mong đợi, thực tế quan sát và diễn giải.

| Trường | Ví dụ |
|---|---|
| Mã phát hiện | F-05 |
| Kịch bản | SC-05 |
| Mong đợi | Đúng 20 triệu và đủ chứng từ chọn giám đốc |
| Quan sát | Prototype chọn trưởng bộ phận |
| Bằng chứng | Dữ liệu nhập và trạng thái kết quả của lần thử |
| Loại vấn đề | Logic ngưỡng trong phần đang kiểm chứng |
| Tác động | Có thể dẫn sai cấp nếu hành vi này được triển khai |
| Người xử lý | Vai trò thiết kế/triển khai được giao |
| Kết luận sau xử lý | Cần chạy lại cùng ca và các ca liên quan |

Không viết “người dùng không hiểu” nếu bằng chứng chỉ là họ dừng ở một màn hình. Cần ghi cụ thể họ tìm gì, hiểu thông báo ra sao và có thông tin nào thiếu.

Có thể dùng các trạng thái:

- Đạt trong phạm vi đã kiểm chứng.
- Không đạt, có sai khác với tiêu chí.
- Chưa kết luận vì thiếu căn cứ hoặc thiếu phần thực hiện.
- Chưa chạy.

Một prototype chưa hỗ trợ lưu lịch sử không được đánh dấu đạt SC-08 chỉ vì không thấy lỗi. Có thể ghi chưa kiểm chứng phần lịch sử và chuyển yêu cầu đến mức thử phù hợp.

Các mức ưu tiên xử lý phải có căn cứ. Sai ngưỡng hoặc chọn cấp trước chứng từ cần được phân biệt với cách đặt tên nút, vì tác động đến quy tắc khác nhau. Không lấy nhiều góp ý nhỏ đã xử lý để coi một sai lệch quan trọng đã được bù trừ.

## 10. Ca độc lập: kiểm tra gửi trùng trong hoàn tiền

Tình huống này không nối với quy trình duyệt chi và không dùng ngưỡng cấp duyệt.

Dữ kiện:

- Đơn hàng 900.000 đồng.
- R1 hoàn 300.000 đồng.
- R2 hoàn 200.000 đồng.
- Yêu cầu thứ hai R2 được gửi trùng.
- Với phần tự đối chiếu của ca, giả sử đã có bằng chứng R1 và R2 thành công một lần mỗi yêu cầu.

Kịch bản cần làm rõ:

1. Prototype hoặc mô hình nhận biết một yêu cầu nghiệp vụ bằng mã nào?
2. Hai lần truyền R2 có được liên kết vào cùng yêu cầu không?
3. Tổng thành công được tính theo giao dịch/yêu cầu đã xác nhận hay theo số lần bấm?
4. Nếu chưa có phản hồi, giao diện và quy trình có giữ trạng thái chưa rõ không?
5. Bằng chứng nào cần từ phần thực thi hoặc đối tác để kết luận có xử lý lặp an toàn?

Kết quả mong đợi khi cả hai thành công một lần:

```text
Đã hoàn = 300.000 + 200.000 = 500.000 đồng
Còn lại = 900.000 − 500.000 = 400.000 đồng
```

Không tính 700.000 đồng đã hoàn vì đếm R2 hai lần. Không nhận biết trùng chỉ bằng số tiền; hai yêu cầu khác nhau có thể cùng số tiền.

Prototype có thể chứng minh người dùng hiểu trạng thái và luồng xử lý. Việc backend hoặc bên ngoài thực sự không tạo tác động trùng cần kiểm tra ở mức thực thi và tích hợp phù hợp. Một bộ đếm được dựng sẵn trả 500.000 đồng chưa chứng minh cơ chế đó đã tồn tại.

## 11. Đo sau kiểm chứng thiết kế

Khi chuyển sang pilot, bài sử dụng các quy ước:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện nghĩa là số tiền nguyên dương và đủ chứng từ tại lúc liên quan. Sửa cấp sau đó không xóa lỗi lần đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp này.

Mẫu số 0 thì tỷ lệ chưa xác định. Với phiếu chưa bắt đầu, báo số lượng và tuổi hàng đợi tại chốt; không đưa 0 vào trung bình khoảng chờ đã kết thúc. Với phiếu đã bắt đầu nhưng thiếu mốc, báo thiếu dữ liệu.

Không dùng thời điểm hoàn tất quyết định thay bắt đầu xem xét. Thời gian chuẩn bị/bổ sung nằm ngoài chờ duyệt theo công thức trên và cần phép đo riêng nếu muốn đánh giá.

Kết quả chức năng đạt trong một số kịch bản không tự chứng minh sai cấp vận hành bằng 0%. Cần quan sát dữ liệu thực tế, trong phạm vi và thời gian được xác định.

## 12. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Thiết kế buổi walkthrough

Chọn SC-05, SC-06 và SC-07.

Yêu cầu:

1. Viết điều kiện ban đầu, dữ liệu và kết quả mong đợi.
2. Nêu vai trò cần tham gia.
3. Liệt kê ít nhất ba điểm bàn giao hoặc dữ liệu cần kiểm tra.
4. Ghi rõ phần nào có thể kiểm chứng bằng sơ đồ, phần nào cần prototype có trạng thái, phần nào cần bằng chứng thực thi.
5. Nêu một câu hỏi chính sách còn mở và người/vai trò cần xác nhận, không tự thêm quy tắc.

### Bài 2. Phân loại quan sát

Trong một buổi dùng prototype có dữ liệu giả, ghi nhận:

| Mã | Quan sát |
|---|---|
| W01 | Số tiền 19.500.000,5 được làm tròn rồi cho đi tiếp |
| W02 | Phiếu 20 triệu đủ chứng từ chọn trưởng bộ phận |
| W03 | Phiếu 20 triệu thiếu chứng từ hiển thị giám đốc đã được chọn; nhóm giải thích “chưa bấm gửi nên không sao” |
| W04 | Sau sửa phân công, màn hình chỉ hiện cấp mới, prototype chưa hỗ trợ lịch sử |
| W05 | Người dùng hiểu rõ phải bổ sung gì nhưng không tìm được nơi gửi lại nếu không được chỉ |
| W06 | Mọi kịch bản bấm qua được, nhưng dữ liệu và phản hồi đều được dựng sẵn |

Yêu cầu:

1. Nêu kết luận trong phạm vi đã quan sát và căn cứ.
2. Phân biệt lỗi logic, khả năng sử dụng và phần chưa kiểm chứng.
3. Chọn dữ liệu/bằng chứng cần thêm.
4. Giải thích vì sao W06 chưa đủ kết luận To-Be sẽ chạy đúng trong vận hành.

### Bài 3. Đọc dữ liệu pilot

Dữ liệu sau là một mẫu độc lập với buổi prototype. Mọi thời điểm cùng ngày, theo giờ lịch. Chốt lúc 10:00. Số tiền và chứng từ là dữ liệu tại lần phân công đầu.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp lần đầu | Phân công | Bắt đầu xem xét |
|---|---:|---|---|---|---|
| P01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| P02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 |
| P03 | 25.000.000 | Đủ | Giám đốc | 09:20 | Chưa bắt đầu tại 10:00 |
| P04 | 20.000.000 | Thiếu | Giám đốc | 09:30 | Chưa bắt đầu tại 10:00 |
| P05 | 21.000.000 | Đủ | Giám đốc | 09:35 | Đã bắt đầu, thiếu thời điểm |

P02 được sửa sang giám đốc lúc 09:15; trước 09:25 chưa có người duyệt nào thực tế bắt đầu.

Yêu cầu:

1. Xác định mẫu số, số sai và tỷ lệ sai cấp.
2. Tính chờ đã quan sát đủ và trung bình trên đúng tập dữ liệu.
3. Báo riêng đang chờ, đầu vào bị phân công sớm và thiếu dấu thời gian.
4. Giải thích vì sao P05 vẫn thuộc mẫu số sai cấp dù không tính được chờ.
5. Nêu có đủ dữ liệu để tính tỷ lệ hoàn thành quyết định hay không.

### Bài 4. Kiểm tra ca hoàn tiền

Dùng ca ở mục 10:

1. Viết một thẻ kịch bản cho việc gửi lại R2.
2. Nêu kết quả mong đợi về số yêu cầu và tổng đã hoàn khi có xác nhận thành công.
3. Phân biệt bằng chứng prototype và bằng chứng thực thi cần có.
4. Nêu vì sao hai lần bấm không đồng nghĩa hai giao dịch nghiệp vụ.

## 13. Tự đối chiếu

### Đối chiếu Bài 1

SC-05 dùng số tiền nguyên dương đúng 20 triệu, đủ chứng từ, kết quả là giám đốc. SC-06 có cùng số tiền nhưng thiếu chứng từ, kết quả là bổ sung và chưa chọn cấp. SC-07 dùng bản gửi lại đổi số tiền từ dưới ngưỡng lên đúng 20 triệu và đủ chứng từ; phải kiểm tra bản hiện tại rồi chọn giám đốc, không giữ cấp cũ.

Người đề nghị, kế toán, đại diện cấp duyệt, BA và nhóm triển khai giúp kiểm tra các góc nhìn liên quan. Người có thẩm quyền cần xác nhận các chính sách ngoài dữ kiện.

Các điểm cần lần theo gồm bản phiếu được kiểm tra, kết quả chứng từ, điều kiện chọn cấp, dữ liệu bàn giao sang phân công và việc người dùng phải làm tiếp sau trả bổ sung.

Sơ đồ giúp kiểm tra thứ tự và vai trò. Prototype có trạng thái giúp kiểm tra bản gửi lại làm thay đổi kết quả như thế nào. Bằng chứng thực thi cần chứng minh công việc và dữ liệu thật tuân theo, đặc biệt việc không tạo cấp sớm.

Một câu hỏi còn mở có thể là tiêu chí chứng từ đầy đủ hoặc quyền sửa trong các trạng thái ngoài giả định. Không dùng walkthrough để tự đặt danh mục hoặc mở quyền sửa sau quyết định.

### Đối chiếu Bài 2

| Quan sát | Kết luận phù hợp |
|---|---|
| W01 | Không đạt logic số tiền trong phần mô phỏng; không được làm tròn để vượt kiểm tra |
| W02 | Không đạt ngưỡng; đúng 20 triệu phải đến giám đốc |
| W03 | Không đạt thứ tự chọn cấp trong prototype; việc chưa gửi không làm điều kiện chọn sớm trở thành đúng |
| W04 | Chưa kiểm chứng được lịch sử bằng prototype hiện có; cần yêu cầu và bằng chứng ở mức phù hợp |
| W05 | Có vấn đề khả năng sử dụng; hoàn thành nhờ chỉ dẫn phải được ghi là có hỗ trợ |
| W06 | Chỉ cho thấy các đường dựng sẵn có thể đi qua; chưa chứng minh điều kiện, ghi nhận hoặc tích hợp thực sự |

Với W04, chưa có đủ dữ liệu để khẳng định hệ thống tương lai chắc chắn xóa lịch sử. Cần ghi giới hạn prototype và bảo đảm yêu cầu giữ lần phân công đầu được kiểm tra ở bản thực thi.

Với W05, cần quan sát nơi người dùng tìm, nhãn họ hiểu và cách nhận biết bước tiếp theo, rồi thử lại sau sửa. Không chỉ quy kết người dùng thiếu kỹ năng.

W06 cần thêm thử dữ liệu thay đổi, nhánh không thuận lợi, kết quả trạng thái và bằng chứng backend/tích hợp khi có. Kết quả vận hành còn cần dữ liệu pilot về tải, chờ và chất lượng.

### Đối chiếu Bài 3

P01, P02, P03 và P05 đủ điều kiện đã phân công. P02 sai cấp lần đầu:

```text
Tỷ lệ sai cấp = 1 / 4 × 100% = 25%
```

P04 chưa đủ chứng từ mà đã phân công là lỗi kiểm soát đầu vào riêng, không vào mẫu số trên. Không coi P04 đúng chỉ vì giám đốc tương ứng ngưỡng tiền sau khi đủ điều kiện.

Khoảng chờ kết thúc có đủ dữ liệu:

- P01: 09:10 − 09:00 = 10 phút.
- P02: 09:25 − 09:05 = 20 phút.
- Trung bình trên hai phiếu: 15 phút.

Không chỉ đo P02 từ sau sửa cấp, vì sẽ bỏ đoạn 09:05–09:15. Sai cấp vẫn được ghi nhận dù đã sửa.

P03 đủ điều kiện đang chờ, tuổi hàng đợi 40 phút tại chốt. P04 được báo ở lỗi đầu vào, không gộp thành phiếu đủ điều kiện đang chờ. P05 đã bắt đầu nhưng thiếu thời điểm, nên không được coi là đang chờ hoặc gán chờ bằng 0.

Tính sai cấp cần trạng thái đủ điều kiện, cấp đầu và quy tắc; những thông tin đó có cho P05. Tính chờ cần mốc bắt đầu thực tế, hiện thiếu. Vì các chỉ số cần dữ liệu khác nhau, không loại P05 khỏi mọi chỉ số một cách máy móc.

Chưa có đủ dữ liệu hoàn tất quyết định để tính tỷ lệ hoàn thành. Trạng thái đã bắt đầu không đồng nghĩa đã có quyết định.

### Đối chiếu Bài 4

Một thẻ kịch bản có thể dùng mã RF-02, với R1 đã thành công 300.000 đồng, R2 200.000 đồng được gửi và gửi lại cùng định danh. Mục tiêu là kiểm tra bản gửi lại liên kết cùng yêu cầu, không tạo yêu cầu mới.

Khi R1 và R2 đã được xác nhận thành công một lần, có hai yêu cầu nghiệp vụ, tổng hoàn 500.000 đồng, phần còn lại 400.000 đồng.

Prototype có thể cho thấy trạng thái, thông báo và cách người dùng theo dõi R2. Phần thực thi cần bằng chứng định danh, các lần truyền, kết quả từ nguồn phù hợp và hành vi không tạo tác động lặp. Hai lần bấm là hai tương tác hoặc lần truyền; số giao dịch nghiệp vụ phụ thuộc định danh và kết quả thực tế, không đếm trực tiếp từ thao tác.

## 14. Khép vòng kiểm chứng và cập nhật thiết kế

Sau buổi kiểm chứng, tổng hợp phát hiện theo quy tắc, trách nhiệm, dữ liệu, giao diện, tích hợp và câu hỏi mở. Mỗi mục cần người xử lý, kết quả mong đợi và cách kiểm chứng lại.

Nếu sửa điều kiện ngưỡng, cần thử lại ngay dưới và đúng ngưỡng, cùng trường hợp thiếu chứng từ. Nếu sửa luồng gửi lại, cần kiểm tra phiên bản và việc xác định cấp từ dữ liệu hiện tại. Không chỉ chạy lại đường vừa sửa mà bỏ những hành vi liên quan trực tiếp.

Đồng ý thiết kế, nghiệm thu chức năng và chấp nhận kết quả kinh doanh là các kết luận khác nhau. Hồ sơ nên ghi rõ kết luận nào đã có, dựa trên bằng chứng nào và phần nào chưa được kiểm chứng.

Một To-Be được kiểm chứng tốt cho phép người đọc lần từ kịch bản đến kết quả mong đợi, thực tế quan sát, yêu cầu sửa và bằng chứng sau sửa. Nhờ đó, sự đồng thuận có căn cứ và những khoảng trống còn lại được nhìn thấy trước khi mở rộng triển khai.
