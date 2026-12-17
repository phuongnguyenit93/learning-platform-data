# Viết quy tắc rõ nghĩa, độc lập và có thể kiểm chứng

Một quy tắc như “phiếu nhỏ thì trưởng bộ phận duyệt, hồ sơ có vấn đề thì xử lý phù hợp” có thể nghe quen thuộc nhưng chưa đủ để triển khai hoặc nghiệm thu. Người đọc chưa biết nhỏ là bao nhiêu, vấn đề nào, ai xử lý và kết quả nào được xem là đúng.

BA cần chuyển cách nói đó thành những phát biểu có phạm vi, thuật ngữ, điều kiện và kết quả rõ ràng. Bài học hướng dẫn viết quy tắc độc lập về ý nghĩa, đồng thời có ví dụ và phản ví dụ để kiểm chứng. Tình huống xuyên suốt là duyệt phiếu đề nghị chi; các mã quy tắc và trường dữ liệu là quy ước thực hành.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Nhận diện từ mơ hồ, điều kiện thiếu và kết luận bị suy diễn.
- Viết quy tắc có một mục đích chính, rõ phạm vi và kết quả.
- Phân biệt độc lập về ý nghĩa với không có phụ thuộc logic.
- Dùng định nghĩa chung mà không làm quy tắc mất tính tự chứa.
- Xác định ví dụ, phản ví dụ và giá trị biên.
- Kiểm tra điều kiện áp dụng và thời điểm đánh giá, không chỉ trạng thái cuối.
- Gắn quy tắc với dữ liệu, nguồn và tiêu chí đối chiếu.

## 2. Ba phẩm chất cần đạt cùng nhau

| Phẩm chất | Câu hỏi kiểm tra | Ví dụ chưa đạt |
|---|---|---|
| Rõ nghĩa | Hai người đọc có hiểu cùng điều kiện và kết quả không? | “Số tiền lớn”, “hồ sơ ổn”, “duyệt nhanh” |
| Độc lập | Có thể đọc, tham chiếu và thay đổi phát biểu mà vẫn biết nó đang quy định điều gì không? | “Trường hợp còn lại làm như bước trên” |
| Có thể kiểm chứng | Có dữ liệu và kết quả để xác định đáp ứng hay không không? | “Xử lý hợp lý theo tình hình” |

Một câu rất rõ vẫn có thể không đúng căn cứ nghiệp vụ. Ví dụ, “mọi phiếu đều tự động được chấp thuận” rõ về mặt ngôn ngữ nhưng không được dữ kiện bài cho phép. Vì vậy, nguồn và thẩm quyền xác nhận vẫn cần được quản lý.

Kiểm chứng cũng không chỉ là viết mã kiểm thử. Có thể đối chiếu bằng dữ liệu, hồ sơ, quan sát thao tác hoặc kết quả thực hiện phù hợp với loại quy tắc.

## 3. Căn cứ của bài thực hành

### 3.1. Dữ kiện bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn hoặc phân công cấp chưa phải chấp thuận khoản chi. Bài chưa có danh mục chứng từ, SLA, cơ chế ủy quyền hoặc chính sách tự duyệt.

### 3.2. Giả định phục vụ mô tả

Bài giả định người đề nghị sửa/bổ sung, kế toán tiếp nhận xác nhận điều kiện đầu vào, hệ thống có thể hỗ trợ kiểm tra và chọn cấp. Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước. Phạm vi kết thúc ở quyết định về phiếu, chưa gồm thanh toán.

Các giả định giúp tổ chức ví dụ, không bổ sung quyền thay thế người duyệt hoặc tiêu chí chấp thuận nội dung.

Kết quả chứng từ đủ/thiếu được dùng như dữ kiện thực hành. Không tự đặt danh mục tài liệu bắt buộc rồi coi đó là nguồn quy tắc đã xác nhận.

## 4. Chốt thuật ngữ và miền giá trị

Một từ điển nhỏ giúp nhiều quy tắc dùng cùng nghĩa.

| Thuật ngữ | Định nghĩa trong bài |
|---|---|
| Phiếu | Một đề nghị có mã nhận biết; gửi lại vẫn gắn với cùng phiếu |
| Lần gửi hiện tại | Phiên bản dữ liệu đang được kiểm tra và dùng để xác định kết quả |
| Số tiền hợp lệ | Giá trị số nguyên lớn hơn 0, đơn vị đồng Việt Nam |
| Chứng từ đủ | Kết quả đã được xác nhận theo tiêu chí nghiệp vụ; trong đề là dữ kiện đã cho |
| Chưa kiểm tra/chưa xác nhận chứng từ | Chưa có kết quả đủ để kết luận đủ hoặc thiếu |
| Phiếu đủ điều kiện chọn cấp | Số tiền đã được xác nhận hợp lệ và chứng từ đã được xác nhận đủ cho lần gửi liên quan |
| Cấp theo quy tắc | Trưởng bộ phận hoặc giám đốc theo ngưỡng, khi đủ điều kiện |
| Phân công lần đầu | Lần đầu phiếu được đưa đến một cấp nhận để xem xét |
| Bắt đầu xem xét | Thời điểm thực tế bắt đầu công đoạn xem xét, khác lúc phân công và hoàn tất |

Không dùng “hợp lệ” lúc chỉ nói số tiền, rồi ở chỗ khác dùng để ngầm bao gồm chứng từ mà không giải thích. Có thể dùng tên cụ thể như **số tiền hợp lệ** và **phiếu đủ điều kiện** để giảm lẫn nghĩa.

### 4.1. Giá trị chưa biết không phải mặc nhiên đạt

“Không có kết quả thiếu” chưa chứng minh “đủ”. Một dữ liệu có thể chưa được kiểm tra hoặc chưa được ghi nhận.

Nếu số tiền hợp lệ nhưng chứng từ chưa được xác nhận, chưa có căn cứ chọn cấp. Nếu số tiền không hợp lệ, việc đầu tiên vẫn là xử lý kết quả số tiền; không đi trước sang đánh giá chứng từ.

### 4.2. Định dạng hiển thị khác ý nghĩa dữ liệu

Trong ví dụ tiếng Việt, 20.000.000 là hai mươi triệu đồng, còn 19.500.000,5 có phần thập phân. Khi thiết kế nhận dữ liệu thực tế, hợp đồng định dạng và cách phân tích giá trị cần được xác nhận.

Không tự suy mọi chuỗi nhập vào có thể chuyển thành số bằng một cách duy nhất. Cũng không đổi đơn vị hoặc làm tròn để khớp một kết quả mong muốn.

## 5. Viết một quy tắc với cấu trúc rõ

Một cấu trúc thường hữu ích:

```text
Trong phạm vi [đối tượng/phiên bản],
khi [điều kiện],
[kết quả hoặc ràng buộc] phải áp dụng.
```

Ví dụ:

> Với phiếu đủ điều kiện chọn cấp, nếu số tiền của lần gửi hiện tại từ 20.000.000 đồng thì cấp theo quy tắc phải là giám đốc.

Quy tắc có đối tượng, điều kiện áp dụng, ngưỡng, đơn vị và kết quả. Không cần đưa tên màn hình hoặc nút bấm vào để câu có nghĩa.

Không phải quy tắc nào cũng phải viết dạng nếu–thì. Một ràng buộc có thể là “Số tiền hợp lệ phải là số nguyên dương”. Một điều kiện tiên quyết có thể là “Chỉ được chọn cấp khi phiếu đã đủ điều kiện”.

Điều quan trọng là người đọc biết phải đối chiếu điều gì.

## 6. Độc lập không có nghĩa không có quan hệ

### 6.1. Một mục đích chính cho một phát biểu

Câu dài như:

> Kiểm tra số tiền, nếu thiếu hồ sơ thì trả lại, dưới 20 triệu trưởng bộ phận, còn lại giám đốc và hệ thống gửi thông báo ngay.

đang trộn:

- Điều kiện số tiền.
- Điều kiện chứng từ.
- Quy tắc ngưỡng.
- Luồng trả bổ sung.
- Cách thông báo và thời điểm chưa rõ.

Nên tách để từng phần có nguồn, ví dụ và tiêu chí riêng. Một phát biểu có thể có nhiều điều kiện cần thiết cho cùng một kết luận; không cần tách mỗi từ “và” thành quy tắc mới.

Ví dụ, “số tiền hợp lệ và chứng từ đủ” là hai điều kiện cùng xác định một kết quả đủ điều kiện. Giữ chúng cùng nhau có thể làm nghĩa rõ hơn.

### 6.2. Có thể tham chiếu định nghĩa chung

BR-05 có thể dùng thuật ngữ “phiếu đủ điều kiện” nếu định nghĩa của nó được cung cấp và quản lý. Không phải chép mọi định nghĩa vào từng dòng.

Độc lập về ý nghĩa yêu cầu người đọc truy được phạm vi, thuật ngữ và kết quả. Nó không cấm một quy tắc dùng kết quả của quy tắc khác.

Ngược lại, câu “các phiếu còn lại chuyển bên đó” không độc lập vì không biết tập đang xét và “bên đó” là ai.

### 6.3. Tách quy tắc khỏi thao tác giao diện

“Nhấn nút X để chọn giám đốc” mô tả thao tác hỗ trợ. Quy tắc nghiệp vụ là trường hợp nào phải có cấp giám đốc.

Có thể thay giao diện hoặc chuyển thao tác cho hệ thống mà giữ nguyên quy tắc. Tuy vậy, cách thực hiện vẫn phải tuân thủ điều kiện và thứ tự; không được gọi quy tắc trước khi phiếu đủ điều kiện chỉ vì muốn tính sẵn kết quả.

## 7. Bộ quy tắc mẫu

| Mã | Phát biểu rõ nghĩa |
|---|---|
| BR-01 | Số tiền hợp lệ của lần gửi hiện tại phải là số nguyên dương, đơn vị đồng Việt Nam |
| BR-02 | Việc kiểm tra chứng từ của lần gửi chỉ được bắt đầu sau khi số tiền của lần gửi đó được xác nhận hợp lệ |
| BR-03 | Cấp duyệt chỉ được chọn khi số tiền hợp lệ và chứng từ được xác nhận đủ cho lần gửi liên quan |
| BR-04 | Khi số tiền hợp lệ nhưng chứng từ thiếu, phiếu phải được yêu cầu bổ sung trước khi chọn cấp duyệt |
| BR-05 | Với phiếu đủ điều kiện, nếu số tiền dưới 20.000.000 đồng thì cấp theo quy tắc là trưởng bộ phận |
| BR-06 | Với phiếu đủ điều kiện, nếu số tiền từ 20.000.000 đồng thì cấp theo quy tắc là giám đốc |

BR-02 và BR-03 là ràng buộc về điều kiện/thời điểm được thực hiện. Quy trình phải thể hiện chúng; không chỉ kiểm tra rằng sau cùng phiếu đã đủ chứng từ.

BR-03 nêu điều kiện cho phép, BR-04 nêu xử lý khi có kết quả thiếu. Có thể quản lý riêng vì chúng có câu hỏi kiểm chứng khác nhau, nhưng cần giữ liên kết để không cập nhật lệch.

### 7.1. Vì sao không dùng “còn lại thì giám đốc” một cách trống phạm vi?

Nếu “còn lại” gồm cả số tiền 0, thập phân hoặc chứng từ chưa đủ, kết quả sẽ sai.

Trong phạm vi đã bảo đảm đủ điều kiện, hai miền < 20 triệu và >= 20 triệu bao phủ số tiền hợp lệ, không giao nhau. Người đọc vẫn phải biết điều kiện trước đó; không thể bỏ chỉ vì biểu thức ngưỡng ngắn hơn.

### 7.2. Vì sao không dùng “trên 20 triệu”?

“Trên 20 triệu” không chứa bằng đúng 20 triệu. Dữ kiện yêu cầu “từ 20 triệu”, nên phải ghi bằng ngôn ngữ hoặc biểu thức có bao gồm bằng.

Tương tự, không ghi hai nhánh cùng gồm 20 triệu nếu một phiếu chỉ được chọn một cấp.

## 8. Chuyển câu mơ hồ thành quy tắc hoặc câu hỏi

| Câu ban đầu | Vấn đề | Cách xử lý phù hợp |
|---|---|---|
| “Phiếu nhỏ trưởng bộ phận duyệt” | “Nhỏ” chưa có nghĩa và thiếu điều kiện đầu vào | Dùng BR-05 với thuật ngữ đủ điều kiện và ngưỡng rõ |
| “Tiền lớn thì sếp xử lý” | Không rõ tiền, cấp, công việc | Dùng BR-06 cho xác định cấp; phần xem xét là hoạt động riêng |
| “Hồ sơ không có vấn đề thì cho qua” | Không rõ tiêu chí, “không có vấn đề” có thể là chưa biết | Yêu cầu kết quả xác nhận đủ theo tiêu chí, không mặc định |
| “Thiếu thì trả lại như trên” | Không rõ thiếu gì và thời điểm | Nêu số tiền hợp lệ, chứng từ thiếu và bổ sung trước chọn cấp |
| “Dưới 20 triệu thì tự duyệt ngay” | Trộn chọn cấp và chấp thuận | Chỉ xác nhận cấp theo BR-05; chấp thuận nội dung chưa có căn cứ |
| “Có trường hợp đặc biệt thì bỏ qua” | Chưa có phạm vi hoặc thẩm quyền | Ghi câu hỏi về ngoại lệ, không tự tạo một đường bỏ kiểm tra |
| “Chờ lâu thì người khác duyệt” | Thiếu thời hạn và quyền thay thế | Ghi nội dung cần xác nhận; bài chưa có quy tắc này |
| “Tính sẵn cấp rồi bổ sung sau” | Không giữ thứ tự đã cho | Chỉ chọn cấp sau đủ điều kiện |

Không phải mọi câu mơ hồ đều có thể được BA tự viết thành quy tắc hoàn chỉnh. Nếu thiếu căn cứ nghiệp vụ, kết quả đúng của phân tích có thể là một câu hỏi rõ và người cần xác nhận.

## 9. Thiết kế khả năng kiểm chứng

Một quy tắc kiểm chứng được cần ít nhất:

1. Biết điều kiện áp dụng.
2. Có dữ liệu để tạo một trường hợp.
3. Có kết quả mong đợi từ căn cứ, không chỉ sao lại kết quả hệ thống.
4. Có cách quan sát kết quả hoặc ràng buộc.
5. Biết giới hạn của bằng chứng.

### 9.1. Ví dụ và phản ví dụ

Với BR-06:

- Ví dụ áp dụng: 20.000.000 đồng, số tiền hợp lệ, chứng từ đủ → giám đốc.
- Ví dụ cùng nhánh: 20.000.001 đồng, đủ điều kiện → giám đốc.
- Ngoài nhánh do ngưỡng: 19.999.999 đồng, đủ điều kiện → trưởng bộ phận.
- Chưa được đánh giá cấp: 20.000.000 đồng, chứng từ thiếu → bổ sung, chưa có cấp.

Phản ví dụ không có nghĩa quy tắc sai; nó giúp xác định ranh giới hoặc điều kiện khiến quy tắc chưa được áp dụng.

### 9.2. Kiểm tra cả giá trị và thời điểm

Với BR-03, kết quả cuối là giám đốc chưa đủ. Cần quan sát việc chọn cấp xảy ra sau kết quả đủ chứng từ hay trước.

Nếu giám đốc được chọn lúc 09:00 nhưng hồ sơ chỉ đủ lúc 09:20, việc đợi đến 09:25 mới tạo phân công không tự sửa hành vi đã chọn sớm.

Với BR-02, phải biết kiểm tra số tiền hợp lệ trước khi kiểm tra chứng từ. Một bảng đầu ra tĩnh chưa chứng minh thứ tự thực hiện.

### 9.3. Chọn bằng chứng đúng mức

| Mức kiểm chứng | Điều có thể kết luận |
|---|---|
| Đọc quy tắc và bảng ví dụ | Nội dung có rõ và các ví dụ có khớp căn cứ không |
| Walkthrough/prototype | Thiết kế hoặc mô phỏng xử lý trường hợp ra sao |
| Hành vi thực thi | Thành phần đang chạy có chặn, chọn và ghi nhận đúng không |
| Dữ liệu vận hành | Trong phạm vi quan sát, quy tắc được áp dụng và để lại kết quả gì |

Prototype ẩn trường cấp khi thiếu chứng từ chưa chứng minh backend không tạo cấp. Một mẫu vận hành không có lỗi chưa chứng minh lỗi không thể xảy ra. Cần nêu phạm vi kết luận.

## 10. Bộ trường hợp biên minh họa

| Ca | Số tiền, đồng | Chứng từ đầu vào | Kết quả mong đợi |
|---|---:|---|---|
| TC-01 | -1 | Thiếu | Số tiền không hợp lệ; chưa đi tiếp kiểm tra chứng từ/chọn cấp |
| TC-02 | 0 | Đủ | Số tiền không hợp lệ; chưa chọn cấp |
| TC-03 | 19.500.000,5 | Đủ | Không hợp lệ do thập phân, không làm tròn |
| TC-04 | 1 | Đủ | Đủ điều kiện, trưởng bộ phận; bài không có một mức tối thiểu khác |
| TC-05 | 19.999.999 | Đủ | Trưởng bộ phận |
| TC-06 | 20.000.000 | Đủ | Giám đốc |
| TC-07 | 20.000.001 | Đủ | Giám đốc |
| TC-08 | 20.000.000 | Thiếu | Bổ sung trước, chưa chọn cấp |
| TC-09 | 20.000.000 | Chưa xác nhận | Chưa đủ căn cứ coi là đủ điều kiện, chưa chọn cấp |

Bảng dùng dữ liệu số để minh họa. Nếu nhận chuỗi hoặc định dạng khác, cần hợp đồng dữ liệu riêng trước khi kết luận về việc phân tích giá trị.

TC-01 có chứng từ thiếu trong dữ liệu đầu vào, nhưng theo thứ tự bắt buộc phải xử lý số tiền trước. Không gộp thành một phản hồi chứng từ thay cho kiểm tra số tiền.

TC-04 có số tiền nhỏ nhưng vẫn nguyên dương. Không tự thêm quy tắc “ít nhất 1.000 đồng” khi đề chưa có.

## 11. Lưu quy tắc để người khác có thể dùng lại

Một hồ sơ gọn có thể gồm:

| Trường | Nội dung cần có |
|---|---|
| Mã và tên | Nhận biết ổn định |
| Phát biểu | Một mục đích chính, đúng thuật ngữ |
| Phạm vi | Đối tượng, phiên bản/lần gửi, điều kiện áp dụng |
| Đầu vào/đầu ra | Trường dữ liệu, đơn vị, ý nghĩa kết quả |
| Nguồn | Căn cứ đã xác nhận hoặc tình trạng còn đề xuất |
| Chủ thể xác nhận | Vai trò có thẩm quyền trong thực tế |
| Phiên bản/hiệu lực | Khi có dữ liệu quản lý tương ứng |
| Quan hệ | Định nghĩa, quy tắc và hoạt động có liên quan |
| Ví dụ/phản ví dụ | Các ca có thể đối chiếu |
| Phần chưa rõ | Câu hỏi và nơi cần xác nhận |

Không tự ghi tên người, ngày hiệu lực hoặc thời hạn lưu khi chưa có dữ liệu. Một phát biểu chính xác vẫn cần nguồn đúng.

Khi nhiều tài liệu dùng cùng một quy tắc, nên tham chiếu mã để nhận biết các nơi bị ảnh hưởng khi thay đổi. Nếu chép toàn bộ ở nhiều chỗ, cần cơ chế giữ nhất quán.

## 12. Viết quy ước đo cũng phải rõ phạm vi

Dữ kiện yêu cầu đo thời gian chờ và sai cấp. Bài dùng:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Các công thức cần đi kèm định nghĩa:

- Đủ điều kiện là số tiền nguyên dương và đủ chứng từ tại lúc liên quan.
- Sửa cấp không xóa lỗi đầu.
- Phiếu chưa đủ điều kiện bị phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số sai cấp.
- Mẫu số 0 thì tỷ lệ chưa xác định.
- Chưa bắt đầu tại chốt thì báo tuổi hàng đợi, không dùng 0 làm khoảng chờ kết thúc.
- Đã bắt đầu nhưng thiếu mốc thì báo thiếu dữ liệu.
- Hoàn tất quyết định không thay mốc bắt đầu xem xét.
- Chuẩn bị hoặc bổ sung trước hàng đợi được đo riêng nếu cần.

Một ví dụ kiểm chứng phép đo:

| Dữ kiện | Kết quả đúng |
|---|---|
| 5 phiếu đủ điều kiện đã phân công, 1 sai lần đầu rồi được sửa | Tỷ lệ sai cấp 1/5 = 20%, không đổi thành 0 vì đã sửa |
| 3 phiếu có chờ 10, 20, 30 phút | Trung bình trên đúng 3 phiếu là 20 phút |
| Một phiếu khác chưa bắt đầu, vào hàng đợi 09:20, chốt 10:00 | Tuổi hàng đợi 40 phút, chưa có chờ kết thúc |
| Một phiếu đã bắt đầu nhưng thiếu thời điểm | Báo thiếu dữ liệu, không gán bằng 0 |

Không suy một SLA hoặc quyền chuyển cấp từ công thức đo. Nó mô tả thời lượng, không tự quyết định ai được duyệt.

## 13. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Viết lại câu mơ hồ

Với mỗi câu, viết phần có thể xác nhận theo dữ kiện và ghi câu hỏi cho phần chưa có:

1. “Phiếu nhỏ thì trưởng bộ phận xử lý.”
2. “Phiếu lớn đủ hồ sơ chuyển sếp.”
3. “Thiếu dữ liệu thì xử lý như lần trước.”
4. “Đúng 20 triệu cũng như trên 20 triệu, còn dưới thì trưởng bộ phận.”
5. “Khoản chi dưới 20 triệu được tự chấp thuận.”
6. “Nếu người duyệt vắng thì cho người khác duyệt thay.”

Yêu cầu không gắn quy tắc vào tên nút hoặc vị trí màn hình, không bổ sung quyền chưa được cung cấp.

### Bài 2. Tách quy tắc

Mô tả hỗn hợp:

> “Nhận phiếu thì hệ thống làm tròn số tiền, chọn cấp theo ngưỡng, người đề nghị bổ sung nếu thiếu, rồi người duyệt xem xét; sai cấp sửa lại là được.”

Yêu cầu:

1. Nêu các điểm trái hoặc thiếu căn cứ.
2. Viết các phát biểu riêng về số tiền, chứng từ, cấp và lịch sử.
3. Chỉ ra thuật ngữ cần định nghĩa.
4. Nêu một trường hợp chứng minh chỉ nhìn trạng thái cuối chưa đủ.

### Bài 3. Xây ca kiểm chứng

Với BR-01, BR-03 và BR-06:

1. Viết ít nhất một ca áp dụng và một ca không được chọn cấp.
2. Chọn giá trị ngay dưới, đúng và ngay trên ngưỡng.
3. Nêu bằng chứng cần để kiểm tra thời điểm chọn cấp.
4. Thêm một ca dữ liệu chưa có kết quả xác nhận.
5. Phân biệt điều có thể thấy trên prototype với điều cần bằng chứng thực thi.

### Bài 4. Kiểm chứng quy ước đo

Dữ kiện giả lập:

- Có 5 phiếu đủ điều kiện đã phân công, trong đó 1 phiếu sai lần đầu rồi được sửa.
- 3 phiếu đã có hai mốc với chờ 10, 20, 30 phút.
- 1 phiếu chưa bắt đầu, tuổi hàng đợi 40 phút tại chốt.
- 1 phiếu đã bắt đầu nhưng thiếu thời điểm.
- Ngoài nhóm 5 có thêm 1 phiếu thiếu chứng từ bị phân công giám đốc.

Yêu cầu:

1. Tính tỷ lệ sai cấp theo định nghĩa.
2. Tính chờ trung bình trên nhóm đủ dữ liệu.
3. Nêu cách báo hai phiếu chưa có khoảng chờ tính được.
4. Phân loại phiếu thiếu chứng từ bị phân công.
5. Giải thích vì sao không lấy tổng 6 phiếu làm mẫu số sai cấp và không gán hai khoảng chờ còn lại bằng 0.

## 14. Tự đối chiếu

### Đối chiếu Bài 1

1. Với phiếu đủ điều kiện, số tiền dưới 20.000.000 đồng có cấp theo quy tắc là trưởng bộ phận. “Xử lý” nên được tách khỏi chọn cấp nếu còn nhiều hoạt động.
2. Với phiếu đủ điều kiện từ 20.000.000 đồng, cấp là giám đốc. Không dùng “lớn” hoặc “sếp” khi đã có tên vai trò và ngưỡng.
3. Cần chỉ rõ dữ liệu nào, trạng thái gì và cách làm rõ. Không tham chiếu “lần trước” như một quy tắc độc lập. Chưa có kết quả đủ thì chưa chọn cấp.
4. Nội dung ngưỡng có thể viết rõ thành hai quy tắc dưới và từ 20 triệu, đều giới hạn phiếu đủ điều kiện.
5. Chỉ xác nhận được cấp trưởng bộ phận theo điều kiện, không suy tự chấp thuận.
6. Ghi câu hỏi về ủy quyền/thay thế; chưa có quy tắc đó trong bài.

Các câu viết lại cần giữ nguồn. Không làm một đề xuất chưa xác nhận trở thành quy tắc chỉ nhờ đổi câu cho rõ hơn.

### Đối chiếu Bài 2

Không được làm tròn để vượt kiểm tra. Không chọn cấp trước khi xử lý thiếu chứng từ. Việc sửa cấp không xóa sai lệch lần đầu.

Có thể tách:

- Số tiền hợp lệ là số nguyên dương.
- Kiểm tra số tiền trước bước chứng từ.
- Chỉ chọn cấp khi số tiền hợp lệ và chứng từ đủ.
- Thiếu chứng từ thì bổ sung trước chọn cấp.
- Đủ điều kiện dưới 20 triệu chọn trưởng bộ phận.
- Đủ điều kiện từ 20 triệu chọn giám đốc.
- Lịch sử lần phân công đầu phải còn để đối chiếu sai cấp theo định nghĩa phép đo.

Các thuật ngữ cần định nghĩa gồm đủ điều kiện, lần gửi hiện tại, cấp theo quy tắc và phân công đầu.

Một phiếu được chọn giám đốc trước lúc đủ chứng từ, rồi đến cuối có hồ sơ đủ, vẫn không đáp ứng thời điểm bắt buộc. Một phiếu đúng ngưỡng từng đến trưởng bộ phận rồi sửa giám đốc vẫn có sai cấp đầu.

### Đối chiếu Bài 3

BR-01 có ca 1 đồng hợp lệ và các ca 0, -1, 19.500.000,5 không hợp lệ theo miền đã cho. Không tự thêm mức tiền tối thiểu khác.

BR-03 có ca 20 triệu đủ chứng từ được chọn cấp và ca 20 triệu thiếu hoặc chưa xác nhận chứng từ chưa được chọn. Muốn kiểm tra thời điểm, cần kết quả chứng từ theo phiên bản và sự kiện chọn cấp có dấu thời gian phù hợp.

BR-06 có các ca đủ điều kiện: 19.999.999 thuộc trưởng bộ phận, 20.000.000 và 20.000.001 thuộc giám đốc. Chứng từ thiếu ở đúng ngưỡng là ca chưa được đánh giá cấp, không phải một nhánh chấp thuận khác.

Prototype có thể cho thấy trạng thái mô phỏng và cách người dùng hiểu phản hồi. Bằng chứng thực thi cần xác nhận dữ liệu/công việc thực sự không tạo cấp trước điều kiện và dùng đúng bản hiện tại.

### Đối chiếu Bài 4

Trong nhóm đủ điều kiện đã phân công:

```text
Tỷ lệ sai cấp = 1 / 5 × 100% = 20%
```

Sửa về sau không xóa lỗi đầu. Phiếu thiếu chứng từ bị phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số 5.

Chờ trung bình có đủ dữ liệu:

```text
(10 + 20 + 30) / 3 = 20 phút
```

Phiếu chưa bắt đầu được báo tuổi hàng đợi 40 phút. Phiếu đã bắt đầu nhưng thiếu mốc được báo thiếu dữ liệu. Không gán cả hai bằng 0, vì một khoảng chưa kết thúc còn một khoảng không biết giá trị.

Các chỉ số có tập áp dụng khác nhau. Không dùng tổng số bản ghi có trong bảng làm mẫu số cho mọi phép tính.

## 15. Hoàn thiện quy tắc trước khi chuyển giao

Một quy tắc có thể dùng được khi người đọc biết phạm vi, thuật ngữ, đầu vào, điều kiện, kết quả và nguồn. Các ví dụ cho thấy ranh giới; bằng chứng thực hiện cho thấy nó được áp dụng ra sao.

Khi thay đổi, kiểm tra định nghĩa và các quy tắc liên quan, luồng dùng kết quả, dữ liệu và tiêu chí đối chiếu. Trong bài, ngưỡng vẫn giữ 20 triệu và điều kiện bổ sung trước chọn cấp vẫn bắt buộc.

Viết rõ giúp giảm cách hiểu khác nhau. Viết độc lập giúp tham chiếu và quản lý thay đổi. Viết có thể kiểm chứng giúp nhóm nghiệp vụ, triển khai và nghiệm thu cùng đối chiếu một hành vi cụ thể, thay vì chỉ đồng ý với một câu nghe hợp lý.
