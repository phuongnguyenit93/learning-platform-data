# Giá trị rỗng, null, cực trị và các ranh giới kiểu dữ liệu

## Mục tiêu học tập

Dữ liệu kiểm thử không chỉ là một tập hợp giá trị hợp lệ để điền vào biểu mẫu. Nhiều defect xuất hiện khi dữ liệu không có giá trị, có giá trị rỗng, nằm ở giới hạn kiểu dữ liệu hoặc được chuyển đổi giữa các thành phần. Chuỗi rỗng có thể khác với trường không được gửi; null có thể mang nghĩa xóa dữ liệu; số 0 có thể là một giá trị hợp lệ; false có thể là lựa chọn có chủ ý. Nếu nhóm gộp những trường hợp này thành một khái niệm “không có dữ liệu”, kiểm thử sẽ bỏ sót các nhánh xử lý quan trọng.

Sau bài học, người học có thể:

- Phân biệt trường bị thiếu, null, chuỗi rỗng, chuỗi chỉ có khoảng trắng, số 0 và false.
- Xác định ý nghĩa của từng giá trị theo hợp đồng API, quy tắc nghiệp vụ và mô hình dữ liệu.
- Thiết kế dữ liệu kiểm thử cho biên kiểu số, chuỗi, ngày giờ, mảng và cấu trúc lồng nhau.
- Phát hiện lỗi ép kiểu, tràn số, mất độ chính xác, chuẩn hóa và tuần tự hóa dữ liệu.
- Kiểm tra khác biệt giữa dữ liệu đầu vào, dữ liệu được lưu và dữ liệu trả về.
- Chuẩn bị fixture an toàn, có thể tái lập và cô lập giữa các ca kiểm thử.
- Đánh giá bao phủ dữ liệu theo rủi ro thay vì chỉ đếm số lượng giá trị đã thử.

## 1. Vì sao các giá trị “không có gì” lại quan trọng?

Giả sử hồ sơ khách hàng có trường số điện thoại phụ. Người dùng có thể:

- Không gửi trường này khi cập nhật hồ sơ.
- Gửi trường với giá trị null.
- Gửi chuỗi rỗng.
- Gửi chuỗi chỉ gồm dấu cách.
- Gửi số 0 dưới dạng số hoặc chuỗi "0".

Các trường hợp này không nhất thiết có cùng ý nghĩa. Với một API cập nhật, trường bị thiếu có thể có nghĩa “giữ nguyên số hiện tại”, null có thể có nghĩa “xóa số phụ”, còn chuỗi rỗng có thể bị từ chối hoặc được chuẩn hóa thành null. Nếu hệ thống coi tất cả như nhau, có thể vô tình xóa dữ liệu hoặc giữ lại dữ liệu người dùng muốn xóa.

Một vấn đề tương tự xuất hiện với số lượng. Giá trị 0 có thể có nghĩa giỏ hàng rỗng, số lượng bằng không hoặc không có lượt sử dụng còn lại. Nhưng nếu mã xử lý dùng điều kiện kiểm tra tính đúng/sai thay vì kiểm tra sự hiện diện, số 0 có thể bị coi như thiếu dữ liệu. Giá trị false cũng có thể là một lựa chọn hợp lệ, chẳng hạn người dùng chủ động tắt nhận thông báo.

Vì vậy, thiết kế dữ liệu kiểm thử phải dựa trên ý nghĩa của dữ liệu trong hợp đồng và nghiệp vụ. Không có một quy tắc chung rằng null, rỗng, 0 và false có thể thay thế cho nhau.

## 2. Phân biệt các giá trị thường bị nhầm lẫn

| Trường hợp | Ý nghĩa thường gặp | Ví dụ |
| --- | --- | --- |
| Trường bị thiếu (missing / absent) | Không có khóa hoặc thuộc tính trong dữ liệu gửi | JSON không chứa trường phone |
| null | Có trường nhưng giá trị được khai báo là không có giá trị | phone: null |
| Chuỗi rỗng | Có chuỗi với độ dài bằng 0 | name: "" |
| Chuỗi chỉ có khoảng trắng | Có ký tự nhưng không có nội dung nhìn thấy | name: "   " |
| Số 0 | Giá trị số bằng không | quantity: 0 |
| Boolean false | Giá trị logic sai được gửi rõ ràng | enabled: false |
| Mảng rỗng | Có danh sách nhưng không có phần tử | items: [] |
| Đối tượng rỗng | Có cấu trúc nhưng không có thuộc tính | preferences: {} |
| undefined | Giá trị đặc thù của một số ngôn ngữ, biểu thị chưa được gán hoặc không tồn tại | Thuộc tính JavaScript chưa có giá trị |

Các ý nghĩa trên chỉ là cách phân biệt khái niệm. Hành vi thực tế phải theo hợp đồng của sản phẩm. Ví dụ, một API có thể quy định chuỗi rỗng được chấp nhận để xóa ghi chú, trong khi API khác yêu cầu bỏ trường hoặc gửi null.

### 2.1. Trường bị thiếu và null

Trường bị thiếu có nghĩa là thông tin không xuất hiện trong thông điệp. Null là một giá trị được gửi rõ ràng để biểu thị không có giá trị. Trong JSON, đây là hai cấu trúc khác nhau:

~~~json
{}
~~~

~~~json
{"middleName": null}
~~~

Một hợp đồng có thể:

- Yêu cầu trường phải xuất hiện và không chấp nhận null.
- Cho phép bỏ trường nhưng không cho phép null.
- Cho phép cả bỏ trường và null nhưng quy định ý nghĩa khác nhau.
- Cho phép null để xóa dữ liệu hoặc biểu thị trạng thái chưa xác định.

Đối với API cập nhật một phần, trường bị thiếu thường có thể có nghĩa không thay đổi thuộc tính; trường null có thể có nghĩa xóa thuộc tính. Đây chỉ là quy ước thường gặp, phải xác nhận theo hợp đồng cụ thể.

### 2.2. Null và chuỗi rỗng

Null không phải là một chuỗi. Chuỗi rỗng vẫn là một giá trị kiểu chuỗi, có độ dài bằng 0. Một số hệ thống lưu hai giá trị khác nhau; một số cơ sở dữ liệu hoặc tầng ứng dụng có thể chuẩn hóa chúng theo chính sách riêng.

Với trường ghi chú:

- null có thể có nghĩa chưa xác định ghi chú.
- chuỗi rỗng có thể có nghĩa người dùng chủ động xóa nội dung.
- trường bị thiếu trong yêu cầu cập nhật có thể có nghĩa giữ nguyên ghi chú cũ.

Nếu sản phẩm không phân biệt các trạng thái này, hãy ghi rõ quy tắc chuẩn hóa. Không để mỗi tầng tự quyết định.

### 2.3. Chuỗi khoảng trắng

Chuỗi chỉ có dấu cách, tab hoặc xuống dòng không giống chuỗi rỗng ở mức dữ liệu. Ứng dụng có thể trim trước khi kiểm tra, nhưng cũng có thể giữ nguyên nếu khoảng trắng có ý nghĩa.

Các trường hợp cần cân nhắc:

- Một dấu cách thường.
- Nhiều dấu cách liên tiếp.
- Tab.
- Xuống dòng.
- Khoảng trắng Unicode.
- Khoảng trắng ở đầu hoặc cuối chuỗi.
- Chuỗi có nội dung ở giữa nhưng có khoảng trắng bao quanh.

Expected result cần nói rõ hệ thống từ chối, trim, chuẩn hóa hay lưu nguyên trạng.

### 2.4. Số 0 và false

Số 0 có thể là dữ liệu hợp lệ: số dư bằng 0, số lượt còn lại bằng 0, mức giảm bằng 0 hoặc số trang bắt đầu từ 0. False cũng có thể là giá trị hợp lệ: người dùng tắt thông báo hoặc không đồng ý một tùy chọn.

Tránh kiểm tra “có giá trị” bằng cách chỉ xem giá trị có truthy hay không trong ngôn ngữ lập trình. Điều kiện như vậy có thể nhầm 0, false hoặc chuỗi rỗng với trường bị thiếu. Cần kiểm tra riêng sự hiện diện của thuộc tính và giá trị của nó.

## 3. Xác định hợp đồng dữ liệu trước khi tạo test data

Trước khi chọn dữ liệu, cần biết hệ thống mong đợi kiểu gì, miền nào được chấp nhận và cách diễn giải các giá trị đặc biệt.

### 3.1. Các câu hỏi cho mỗi trường

1. Trường có bắt buộc không?
2. Có cho phép null không?
3. Chuỗi rỗng có được chấp nhận không?
4. Chuỗi chỉ có khoảng trắng có được trim hoặc từ chối không?
5. Kiểu dữ liệu phải là số, chuỗi, boolean, mảng hay đối tượng?
6. Có chấp nhận ép kiểu từ chuỗi sang số hoặc từ số sang chuỗi không?
7. Giá trị tối thiểu và tối đa là bao nhiêu? Có bao gồm hai đầu mút không?
8. Độ chính xác hoặc đơn vị là gì?
9. Có quy tắc chuẩn hóa trước khi kiểm tra không?
10. Khi dữ liệu không hợp lệ, hệ thống trả lỗi nào và có giữ trạng thái cũ không?

### 3.2. Nguồn căn cứ

Hợp đồng dữ liệu có thể được mô tả trong:

- Đặc tả yêu cầu và quy tắc nghiệp vụ.
- Schema request/response hoặc JSON Schema.
- Định nghĩa API và tài liệu tích hợp.
- Kiểu dữ liệu của mã nguồn và mô hình miền.
- Ràng buộc cơ sở dữ liệu.
- Tài liệu import/export hoặc định dạng tệp.
- Chính sách xác thực và thông báo lỗi.

Nếu các nguồn mâu thuẫn, cần yêu cầu chủ sở hữu xác nhận. Không lấy hành vi tình cờ của một build hiện tại làm hợp đồng chính thức.

### 3.3. Tạo ma trận dữ liệu theo trường

Với mỗi trường, có thể lập ma trận:

| Nhóm dữ liệu | Giá trị ví dụ | Mục tiêu |
| --- | --- | --- |
| Thiếu trường | Không gửi khóa | Kiểm tra tính bắt buộc và mặc định |
| Null | Gửi null | Kiểm tra nullable và ý nghĩa xóa/chưa xác định |
| Rỗng | "" hoặc [] | Kiểm tra cấu trúc rỗng |
| Khoảng trắng | "   " | Kiểm tra trim và chuẩn hóa |
| Giá trị mặc định | 0 hoặc false | Kiểm tra không nhầm với missing |
| Kiểu sai | "12" thay cho số 12 | Kiểm tra strict typing hoặc coercion |
| Biên dưới | min - delta, min | Kiểm tra miền dưới |
| Biên trên | max, max + delta | Kiểm tra giới hạn |
| Cực trị | Giá trị rất lớn/nhỏ trong miền kiểu | Kiểm tra overflow, precision và giới hạn tài nguyên |

Không phải trường nào cũng cần mọi nhóm. Chọn nhóm phù hợp với kiểu dữ liệu và rủi ro.

## 4. Chuỗi rỗng, khoảng trắng và giới hạn chuỗi

### 4.1. Độ dài tối thiểu và tối đa

Giả sử tên hiển thị phải có từ 2 đến 30 ký tự. Một bộ dữ liệu có thể gồm:

| Dữ liệu | Độ dài theo quy tắc đã xác định | Kỳ vọng |
| --- | ---: | --- |
| Chuỗi rỗng | 0 | Từ chối |
| Một ký tự | 1 | Từ chối |
| Hai ký tự | 2 | Chấp nhận |
| Ba ký tự | 3 | Chấp nhận |
| 29 ký tự | 29 | Chấp nhận |
| 30 ký tự | 30 | Chấp nhận |
| 31 ký tự | 31 | Từ chối |

Đây là kiểm thử giá trị biên áp dụng cho chuỗi. Tuy nhiên, phải biết hệ thống đếm ký tự theo byte, code point Unicode hay grapheme cluster. Ba cách đếm có thể cho kết quả khác nhau.

### 4.2. Chuỗi rỗng và chuỗi chỉ có khoảng trắng

Với trường tên bắt buộc, cần kiểm tra:

- Không gửi trường.
- Gửi null.
- Gửi chuỗi rỗng.
- Gửi một dấu cách.
- Gửi nhiều dấu cách.
- Gửi tab hoặc xuống dòng.
- Gửi tên hợp lệ có khoảng trắng đầu/cuối.

Nếu chính sách trim, xác minh dữ liệu sau chuẩn hóa được lưu đúng. Nếu hệ thống từ chối, xác minh không tạo hoặc cập nhật bản ghi một phần.

### 4.3. Unicode và chuẩn hóa

Chuỗi nhìn giống nhau có thể được biểu diễn bằng các chuỗi code point khác nhau. Ví dụ một chữ có dấu có thể là ký tự dựng sẵn hoặc chữ cái kết hợp với dấu. Nếu so sánh, tìm kiếm hoặc đếm độ dài, hệ thống cần có quy tắc chuẩn hóa rõ ràng.

Nên cân nhắc:

- Chữ có dấu tiếng Việt.
- Ký tự tổ hợp.
- Emoji và chuỗi emoji ghép.
- Chữ Latin và chữ từ bảng chữ cái khác nếu được hỗ trợ.
- Ký tự điều khiển hoặc ký tự không in được.
- Chuỗi có dấu cách Unicode.

Không giả định một ký tự người dùng nhìn thấy luôn tương ứng một byte hoặc một code point.

### 4.4. Giới hạn lưu trữ khác giới hạn nghiệp vụ

Một trường có thể giới hạn 30 ký tự ở nghiệp vụ nhưng cơ sở dữ liệu giới hạn theo số byte. Một chuỗi Unicode có thể vượt giới hạn byte dù số ký tự nhìn thấy không vượt 30. Kiểm thử cần kiểm tra cả hợp đồng nghiệp vụ lẫn giới hạn lưu trữ, đồng thời bảo đảm lỗi được trả về có kiểm soát.

## 5. Null, giá trị thiếu và cập nhật một phần

Các thao tác tạo mới, cập nhật đầy đủ và cập nhật một phần có thể có quy tắc khác nhau.

### 5.1. Ví dụ cập nhật hồ sơ

Giả sử hồ sơ hiện tại có số điện thoại phụ là 0900000000. API cập nhật nhận một đối tượng dữ liệu:

| Payload | Ý nghĩa có thể có | Trạng thái mong đợi cần xác nhận |
| --- | --- | --- |
| Không có khóa secondaryPhone | Không yêu cầu thay đổi trường | Giữ số cũ |
| secondaryPhone = null | Yêu cầu xóa số phụ | Lưu null hoặc xóa liên kết |
| secondaryPhone = "" | Giá trị chuỗi rỗng | Từ chối hoặc chuẩn hóa theo hợp đồng |
| secondaryPhone = "   " | Chỉ có khoảng trắng | Trim, từ chối hoặc xử lý theo hợp đồng |
| secondaryPhone = "0911111111" | Số mới hợp lệ | Cập nhật số mới |

Đây là một ví dụ về PATCH-style update; API thực tế có thể quy định khác. Điều quan trọng là phân biệt rõ “không thay đổi”, “xóa” và “đặt thành rỗng”.

### 5.2. Tránh mất dữ liệu ngoài ý muốn

Khi cập nhật một trường, cần xác minh các trường không liên quan vẫn giữ nguyên. Một lỗi phổ biến là tầng ánh xạ dữ liệu chuyển trường bị thiếu thành null rồi ghi đè toàn bộ bản ghi. Ca kiểm thử cần kiểm tra cả trường mục tiêu và các trường lân cận.

### 5.3. Null trong truy vấn và cơ sở dữ liệu

Trong SQL, null biểu thị giá trị không xác định hoặc chưa có; phép so sánh thông thường với null không hoạt động như so sánh với một giá trị cụ thể. Điều kiện cần dùng phép kiểm tra null phù hợp, và biểu thức logic có thể có kết quả UNKNOWN.

Ví dụ, điều kiện “phone != null” và “phone = null” không phải là cách kiểm tra SQL tương đương với so sánh chuỗi. Cần dùng cú pháp IS NULL hoặc IS NOT NULL. Kiểm thử truy vấn và báo cáo nên có dữ liệu null để phát hiện việc lọc hoặc đếm sai.

Lưu ý thêm: COUNT(column) thường bỏ qua giá trị null, trong khi COUNT(*) đếm dòng. Nếu báo cáo cần đếm tất cả hồ sơ, việc chọn sai biểu thức có thể tạo kết quả thiếu.

## 6. Kiểu số và ranh giới biểu diễn

Một giá trị có thể hợp lệ về nghiệp vụ nhưng không thể biểu diễn trong kiểu dữ liệu hoặc tầng lưu trữ. Ngược lại, một giá trị có thể nằm trong miền kiểu nhưng vượt giới hạn nghiệp vụ.

### 6.1. Số nguyên có dấu và không dấu

Một số kiểu số nguyên phổ biến có miền:

| Kiểu ví dụ | Giá trị nhỏ nhất | Giá trị lớn nhất |
| --- | ---: | ---: |
| signed 8-bit | -128 | 127 |
| unsigned 8-bit | 0 | 255 |
| signed 16-bit | -32.768 | 32.767 |
| signed 32-bit | -2.147.483.648 | 2.147.483.647 |
| signed 64-bit | -9.223.372.036.854.775.808 | 9.223.372.036.854.775.807 |

Miền chính xác phụ thuộc kiểu và nền tảng. Với mỗi kiểu, có thể kiểm tra:

- Giá trị nhỏ nhất hợp lệ.
- Giá trị lớn nhất hợp lệ.
- Nhỏ hơn min một đơn vị.
- Lớn hơn max một đơn vị.
- Giá trị âm nếu miền không dấu hoặc nghiệp vụ không cho phép.
- Giá trị vượt miền kiểu.

Không mặc định hệ thống sẽ từ chối overflow. Một số ngôn ngữ hoặc phép toán có thể wrap-around, ném exception, làm mất độ chính xác hoặc chuyển sang kiểu rộng hơn. Hành vi cần được kiểm tra ở đúng tầng xử lý.

### 6.2. Số nguyên và số thực

Giá trị số nhận từ API có thể được biểu diễn dưới dạng chuỗi, số nguyên hoặc số dấu phẩy động. Ví dụ chuỗi "12", số 12 và số 12.0 có thể được chấp nhận hoặc từ chối khác nhau tùy schema.

Các trường hợp cần cân nhắc:

- Số nguyên đúng kiểu.
- Số thực khi chỉ chấp nhận số nguyên.
- Chuỗi chứa chữ số.
- Chuỗi có dấu phân cách hàng nghìn hoặc dấu thập phân.
- Giá trị âm.
- Số rất lớn hoặc rất nhỏ.
- NaN và Infinity nếu nền tảng có thể tạo ra chúng.
- Giá trị không hữu hạn được gửi qua giao thức không hỗ trợ chúng.

JSON tiêu chuẩn không có literal NaN hoặc Infinity. Nếu ứng dụng nội bộ dùng kiểu số có các giá trị này, cần kiểm tra bộ chuyển đổi và serializer không tạo payload không hợp lệ.

### 6.3. Số an toàn và độ chính xác

Một số môi trường dùng số dấu phẩy động nhị phân để biểu diễn số. Với JavaScript Number, mọi số nguyên chỉ được biểu diễn chính xác trong khoảng từ -(2^53 - 1) đến 2^53 - 1. Số nguyên lớn hơn có thể mất độ chính xác.

Nếu API nhận ID lớn, số tiền lớn hoặc bộ đếm có giá trị cao, không nên mặc định mọi tầng đều giữ nguyên giá trị số. Có thể cần truyền dưới dạng chuỗi theo hợp đồng hoặc dùng kiểu số nguyên lớn phù hợp.

Kiểm tra:

- Giá trị sát giới hạn an toàn.
- Giá trị bằng giới hạn.
- Giá trị vượt giới hạn.
- Chuyển qua JSON, client, server và cơ sở dữ liệu.
- So sánh, sắp xếp và tính toán sau khi chuyển đổi.

### 6.4. Số thập phân và tiền tệ

Số dấu phẩy động nhị phân không biểu diễn chính xác mọi phân số thập phân. Vì vậy, phép cộng hoặc nhân tiền tệ có thể tạo sai số nhỏ. Hệ thống tài chính thường cần kiểu decimal hoặc số nguyên theo đơn vị nhỏ nhất của tiền tệ, cùng quy tắc làm tròn đã xác định.

Ví dụ, nếu giá trị được lưu đến hai chữ số thập phân, kiểm tra:

- 0,00.
- 0,01.
- 0,02.
- Giá trị ở giữa hai mức làm tròn.
- Giá trị tối đa cho phép.
- Giá trị ngay trên mức tối đa.
- Giá trị âm nếu nghiệp vụ không cho phép.

Phải xác định làm tròn theo từng dòng hay sau khi cộng tổng, và quy tắc làm tròn nào được áp dụng. Không tự chọn quy tắc dựa trên kết quả quan sát của một build.

## 7. Kiểu boolean và ép kiểu

Boolean chỉ có hai giá trị logic true và false, nhưng dữ liệu đầu vào có thể chứa các biểu diễn khác như "true", "false", "0", "1", 0, 1 hoặc chuỗi rỗng.

Hợp đồng cần quy định có chấp nhận các biểu diễn này hay không. Không nên để mỗi client gửi một kiểu rồi dựa vào coercion ngầm của server.

Ví dụ trường receiveNotifications:

| Đầu vào | Câu hỏi cần xác minh |
| --- | --- |
| true | Bật thông báo |
| false | Tắt thông báo |
| Thiếu trường | Giữ mặc định hay giữ trạng thái cũ? |
| null | Không xác định, xóa lựa chọn hay bị từ chối? |
| "false" | Chuỗi có bị từ chối hay chuyển thành boolean false? |
| 0 | Có được chấp nhận như false không? |
| "" | Có bị từ chối không? |

Một lỗi thường gặp là kiểm tra truthiness: giá trị false bị xem như trường không được gửi, khiến hệ thống không thể tắt tùy chọn. Hãy kiểm tra sự hiện diện riêng với giá trị logic.

## 8. Ngày, giờ và giá trị thời gian cực trị

Ngày giờ có nhiều dạng dữ liệu và quy tắc:

- Ngày lịch không kèm thời gian.
- Thời điểm có múi giờ hoặc offset.
- Timestamp theo giây hoặc mili giây.
- Khoảng thời gian hoặc duration.
- Ngày không tồn tại trong lịch.
- Giá trị nằm ngoài miền thư viện hoặc cơ sở dữ liệu.

### 8.1. Ngày hợp lệ và không hợp lệ

Kiểm tra:

- Ngày cuối tháng 28, 29, 30 hoặc 31 tùy tháng.
- Ngày 29/02 trong năm nhuận và năm không nhuận.
- Ngày 31 trong tháng chỉ có 30 ngày.
- Tháng 0 hoặc 13.
- Ngày 0.
- Năm ở biên được hệ thống hỗ trợ.

Không chỉ kiểm tra định dạng chuỗi. Một chuỗi có dạng YYYY-MM-DD vẫn có thể biểu diễn ngày không tồn tại.

### 8.2. Múi giờ và timestamp

Giá trị thời gian cần có đơn vị và quy tắc múi giờ rõ ràng. Timestamp giây và mili giây khác nhau theo hệ số 1.000; truyền nhầm đơn vị có thể khiến ngày hiển thị sai rất xa.

Kiểm tra:

- Thời điểm trước, đúng và sau mốc hết hạn.
- Offset múi giờ khác nhau nhưng cùng một thời điểm.
- Thời điểm gần nửa đêm.
- Ngày chuyển tháng, chuyển năm và năm nhuận.
- Giá trị timestamp âm hoặc cực lớn nếu hệ thống có thể nhận.

Không giả định mọi môi trường đều dùng cùng múi giờ hoặc cùng cách phân tích chuỗi ngày.

## 9. Mảng, đối tượng và dữ liệu lồng nhau

Một trường dạng danh sách hoặc đối tượng cũng có các trạng thái riêng:

| Dữ liệu | Ý nghĩa cần xác minh |
| --- | --- |
| Trường bị thiếu | Không cung cấp danh sách hoặc đối tượng |
| null | Không có cấu trúc hoặc giá trị chưa xác định |
| [] | Danh sách tồn tại nhưng không có phần tử |
| {} | Đối tượng tồn tại nhưng không có thuộc tính |
| Một phần tử | Trường hợp tối thiểu có nội dung |
| Đúng giới hạn phần tử | Điểm biên được phép |
| Vượt giới hạn | Kiểm tra từ chối hoặc giới hạn theo hợp đồng |
| Phần tử null | Kiểm tra nullable ở cấp phần tử |
| Phần tử sai kiểu | Kiểm tra schema và xác thực lồng nhau |

Ví dụ API nhận danh sách người nhận thông báo. [] có thể có nghĩa không gửi cho ai; null có thể không xác định danh sách; trường bị thiếu có thể dùng danh sách mặc định. Những ý nghĩa này phải được quy định.

### 9.1. Độ sâu và kích thước cấu trúc

Với JSON lồng nhau, cần xem:

- Độ sâu tối đa.
- Số phần tử trong mảng.
- Số thuộc tính trong đối tượng.
- Chuỗi rất dài ở thuộc tính con.
- Phần tử lồng null hoặc sai kiểu.
- Cấu trúc đệ quy hoặc tham chiếu vòng trong mô hình nội bộ.

Không tạo payload cực lớn trên môi trường thật nếu có thể gây cạn tài nguyên. Dùng môi trường kiểm thử, giới hạn kích thước và dữ liệu được kiểm soát.

## 10. Kiểu dữ liệu giữa các tầng hệ thống

Dữ liệu thường đi qua nhiều tầng: giao diện, client, API gateway, service, message queue, cơ sở dữ liệu và báo cáo. Mỗi tầng có thể chuyển đổi hoặc chuẩn hóa dữ liệu.

### 10.1. Đầu vào và tuần tự hóa

Một giá trị có thể bị đổi kiểu khi chuyển thành JSON hoặc message. Cần kiểm tra:

- Số được gửi dưới dạng number hay string.
- Boolean có bị gửi thành chuỗi không.
- null có được giữ nguyên không.
- Trường không được gán có bị bỏ qua không.
- Ngày giờ có giữ offset và đơn vị không.
- Số lớn có bị làm tròn ở client không.

Một số ngôn ngữ có giá trị undefined nhưng JSON không có literal tương ứng. Khi tuần tự hóa, thuộc tính có giá trị undefined có thể bị bỏ khỏi object; hành vi với phần tử mảng có thể khác. Nếu ứng dụng dựa vào quy tắc serializer cụ thể, cần kiểm tra payload thực tế ở ranh giới API.

### 10.2. API và schema

Schema có thể quy định:

- Trường nào bắt buộc.
- Kiểu nào được chấp nhận.
- Trường nào nullable.
- Miền min/max.
- Độ dài chuỗi.
- Số phần tử tối thiểu/tối đa.
- Cấu trúc lồng nhau và trường bổ sung có được phép không.

Test nên xác minh cả trường hợp hợp lệ lẫn phản hồi lỗi. Khi payload sai kiểu, hệ thống nên trả lỗi có cấu trúc, không để exception nội bộ hoặc trạng thái cập nhật dở dang lộ ra.

### 10.3. Cơ sở dữ liệu

Ràng buộc cơ sở dữ liệu có thể khác với xác thực ở API. Ví dụ:

- Cột nullable hoặc NOT NULL.
- Kiểu integer có miền cụ thể.
- Decimal có precision và scale.
- Độ dài varchar.
- Unique constraint.
- Default value.
- Quan hệ khóa ngoại.

Một API có thể chấp nhận chuỗi rỗng nhưng cơ sở dữ liệu từ chối; hoặc API từ chối null nhưng migration đã đặt default khiến giá trị được lưu khác với dự kiến. Cần kiểm tra kết quả lưu trữ thông qua giao diện truy cập được phép hoặc API đọc, không chỉ dựa vào thông báo thành công.

### 10.4. Import, export và message queue

Tệp CSV, Excel hoặc message có thể chuyển đổi null, chuỗi rỗng, số 0 và ngày giờ theo quy ước riêng. Một ô trống trong tệp có thể được hiểu là null, empty string hoặc missing. Kiểm thử cần xác định quy tắc import/export và kiểm tra round-trip nếu yêu cầu giữ nguyên dữ liệu.

## 11. Ví dụ xuyên suốt: cập nhật hồ sơ người dùng

Giả sử API cập nhật hồ sơ có các trường:

- displayName: chuỗi bắt buộc, dài từ 2 đến 40 ký tự sau chuẩn hóa.
- age: số nguyên từ 18 đến 120.
- receiveNotifications: boolean.
- secondaryPhone: có thể bỏ qua khi không muốn thay đổi; null được dùng để xóa; nếu gửi chuỗi thì phải là số điện thoại hợp lệ.

Các ca cần phân biệt:

| Test ID | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| PROFILE-01 | displayName bị thiếu khi tạo mới | Từ chối vì trường bắt buộc |
| PROFILE-02 | displayName = null | Từ chối theo hợp đồng |
| PROFILE-03 | displayName = "" | Từ chối vì độ dài bằng 0 |
| PROFILE-04 | displayName chỉ có khoảng trắng | Từ chối sau khi trim |
| PROFILE-05 | displayName có đúng 2 ký tự hợp lệ | Chấp nhận |
| PROFILE-06 | displayName có 41 ký tự | Từ chối |
| PROFILE-07 | age = 0 | Từ chối vì ngoài miền nghiệp vụ |
| PROFILE-08 | age = 18 | Chấp nhận |
| PROFILE-09 | age = 120 | Chấp nhận |
| PROFILE-10 | age = 121 | Từ chối |
| PROFILE-11 | receiveNotifications = false | Lưu false, không tự chuyển thành mặc định true |
| PROFILE-12 | receiveNotifications bị thiếu trong PATCH | Giữ trạng thái hiện tại |
| PROFILE-13 | secondaryPhone = null | Xóa số phụ theo quy tắc |
| PROFILE-14 | secondaryPhone bị thiếu trong PATCH | Giữ số phụ hiện tại |
| PROFILE-15 | age = "18" dạng chuỗi | Chấp nhận hoặc từ chối theo schema đã công bố |

### 11.1. Kiểm tra cả trạng thái sau cập nhật

Với PROFILE-11, không chỉ kiểm tra response có chứa false. Hãy đọc lại hồ sơ qua API hoặc giao diện được phép để xác minh giá trị được lưu là false. Với PROFILE-13, xác minh số phụ đã được xóa. Với PROFILE-14, xác minh số cũ vẫn còn.

### 11.2. Kiểm tra cập nhật nguyên tử

Nếu request có displayName hợp lệ nhưng age không hợp lệ, cần xác định API có từ chối toàn bộ cập nhật hay cho phép cập nhật một phần. Nếu hợp đồng yêu cầu nguyên tử, kiểm tra rằng displayName không bị thay đổi khi age làm request thất bại.

## 12. Thiết kế bộ dữ liệu kiểm thử

### 12.1. Bắt đầu từ ý nghĩa, không chỉ từ kiểu

Hai trường cùng kiểu string có thể có quy tắc khác nhau. Tên người dùng có thể bắt buộc; ghi chú có thể tùy chọn; mã định danh có thể không cho khoảng trắng; nội dung mô tả có thể cho chuỗi rỗng. Không nên dùng một bộ dữ liệu chung cho mọi trường chỉ vì chúng cùng kiểu.

### 12.2. Kết hợp các lớp dữ liệu

Với mỗi trường quan trọng, xem xét:

1. Hiện diện: missing hoặc present.
2. Nullability: null hoặc non-null.
3. Rỗng: empty, whitespace-only hoặc có nội dung.
4. Kiểu: đúng kiểu hoặc sai kiểu.
5. Miền: trong miền, dưới min, tại min, tại max, trên max.
6. Cực trị: giá trị lớn/nhỏ gần giới hạn biểu diễn.
7. Quan hệ: tương thích với các trường khác.
8. Chuẩn hóa: trước và sau trim, parse, convert hoặc normalize.

Không cần tích Descartes mọi tổ hợp vì số ca có thể tăng rất nhanh. Chọn các tổ hợp có khả năng làm thay đổi hành vi hoặc hậu quả cao.

### 12.3. Dùng phân vùng và giá trị biên

Phân vùng tương đương giúp nhóm các giá trị có cách xử lý giống nhau. BVA chọn giá trị ở gần ranh giới giữa các nhóm. Ví dụ với số tuổi từ 18 đến 120:

- Phân vùng không hợp lệ dưới min: 17, 0, -1.
- Phân vùng hợp lệ: 18 đến 120.
- Phân vùng không hợp lệ trên max: 121 và lớn hơn.
- Giá trị biên: 17, 18, 19, 119, 120, 121.

Ngoài giá trị biên, cần có trường hợp null, missing, chuỗi "18" và giá trị thập phân 18.5 nếu schema có thể nhận các dạng này.

### 12.4. Ma trận dữ liệu

Có thể ghi dữ liệu trong bảng để review:

| Trường | Nhóm | Giá trị | Expected result | Rủi ro |
| --- | --- | --- | --- | --- |
| age | Biên dưới | 18 | Chấp nhận | Cao |
| age | Dưới biên | 17 | Từ chối | Cao |
| age | Sai kiểu | "18" | Theo schema | Trung bình |
| receiveNotifications | Boolean false | false | Lưu false | Cao |
| secondaryPhone | Null | null | Xóa số phụ | Cao |
| secondaryPhone | Missing | Không gửi khóa | Giữ số cũ | Cao |
| displayName | Whitespace-only | Ba dấu cách | Từ chối sau trim | Trung bình |

Mức rủi ro là đánh giá của nhóm theo tác động và khả năng xảy ra; cần có lý do, không chỉ gán nhãn tùy ý.

## 13. Expected result và oracle cho dữ liệu đặc biệt

Một test chỉ có giá trị khi biết kết quả đúng. Với dữ liệu đặc biệt, expected result cần nêu cả phản hồi và tác động.

### 13.1. Khi từ chối dữ liệu

Kiểm tra:

- Mã lỗi hoặc trạng thái phản hồi phù hợp.
- Thông báo không tiết lộ chi tiết nội bộ không cần thiết.
- Trường lỗi được chỉ rõ nếu hợp đồng hỗ trợ.
- Không tạo bản ghi hoặc cập nhật dở dang.
- Dữ liệu hiện có không bị mất ngoài ý muốn.
- Hệ thống vẫn xử lý được request tiếp theo.

### 13.2. Khi chấp nhận dữ liệu

Kiểm tra:

- Giá trị sau chuẩn hóa.
- Kiểu dữ liệu khi lưu.
- Giá trị trả về.
- Hành vi khi đọc lại.
- Tác động lên tính toán hoặc quy tắc phụ thuộc.

### 13.3. Tránh oracle tự tham chiếu

Không dùng chính hàm chuyển đổi đang kiểm tra để tạo expected result. Ví dụ, nếu kiểm tra parse số, expected result nên được tính từ giá trị chuẩn đã xác định hoặc công cụ tham chiếu độc lập. Nếu cả code và test cùng dùng một hàm lỗi, test có thể pass sai.

## 14. Chuẩn bị fixture và môi trường an toàn

### 14.1. Fixture có thể tái lập

Fixture nên mô tả:

- Dữ liệu ban đầu.
- Quan hệ giữa các bản ghi.
- Tài khoản và vai trò.
- Cấu hình và phiên bản.
- Giá trị null, missing hoặc mặc định cần có.
- Cách reset và dọn dẹp.

Với dữ liệu có trạng thái, tạo fixture mới cho từng ca hoặc có cơ chế reset rõ ràng. Tránh phụ thuộc vào thứ tự chạy.

### 14.2. Cô lập dữ liệu

Nếu các test chạy song song, không để chúng cùng cập nhật một tài khoản hoặc bản ghi nếu điều đó ảnh hưởng kết quả. Dùng ID riêng, transaction test, namespace hoặc cơ chế cô lập phù hợp.

### 14.3. Dữ liệu nhạy cảm

Không dùng mật khẩu, token, số giấy tờ, dữ liệu thanh toán hoặc thông tin cá nhân thật nếu không có cơ sở và quyền phù hợp. Ưu tiên dữ liệu giả lập hoặc đã ẩn danh. Log và ảnh bằng chứng cần che thông tin không cần thiết.

### 14.4. Môi trường gần với hợp đồng thực tế

Kiểu dữ liệu và giới hạn có thể khác giữa client, API gateway, service và database. Nên có kiểm thử tại ranh giới tích hợp để phát hiện dữ liệu bị ép kiểu, cắt ngắn hoặc chuyển đổi. Ghi lại phiên bản, cấu hình và schema để kết quả có thể giải thích.

## 15. Những lỗi thường gặp với giá trị đặc biệt và kiểu dữ liệu

| Lỗi | Biểu hiện | Cách kiểm thử phát hiện |
| --- | --- | --- |
| Null bị coi như chuỗi rỗng | API xóa hoặc giữ dữ liệu sai | Gửi missing, null và empty riêng biệt |
| False bị coi như thiếu | Không thể tắt tùy chọn | Gửi false và đọc lại trạng thái |
| Số 0 bị coi như không có | Bộ đếm hoặc số dư sai | Kiểm tra 0 cùng missing |
| Ép kiểu ngầm | "12" được xử lý như 12 dù hợp đồng cấm | Gửi đúng kiểu và sai kiểu |
| Tràn số | Giá trị wrap hoặc sai sau tính toán | Kiểm tra min/max kiểu và ngoài miền |
| Mất độ chính xác | ID hoặc số tiền thay đổi khi qua JSON | Kiểm tra số lớn và round-trip |
| Làm tròn sai | Tổng tiền lệch một đơn vị nhỏ | Kiểm tra các giá trị giữa điểm làm tròn |
| Chuỗi bị cắt | Dữ liệu lưu ngắn hơn đầu vào | Kiểm tra độ dài sát giới hạn và đọc lại |
| Đếm Unicode sai | Tên hợp lệ bị từ chối hoặc chuỗi quá dài được nhận | Dùng ký tự dựng sẵn, ký tự tổ hợp và emoji |
| Sai đơn vị thời gian | Ngày giờ lệch lớn | Kiểm tra giây/mili giây và offset |
| Null trong truy vấn SQL | Báo cáo thiếu hoặc lọc sai | Tạo dữ liệu null và đối chiếu truy vấn |
| Cập nhật một phần không nguyên tử | Một trường đã đổi dù request bị từ chối | Gửi một trường hợp lệ cùng một trường không hợp lệ và đọc lại |

## 16. Đánh giá bao phủ dữ liệu theo rủi ro

Không thể kết luận chất lượng chỉ bằng số lượng dữ liệu đã tạo. Cần xem những nhóm ngữ nghĩa và kiểu dữ liệu quan trọng nào đã có bằng chứng.

### 16.1. Bao phủ theo ngữ nghĩa

Với trường tùy chọn, kiểm tra missing, null, empty và giá trị hợp lệ. Với boolean, kiểm tra true và false. Với số, kiểm tra 0, miền nghiệp vụ, biên kiểu và sai kiểu nếu có thể nhận. Với danh sách, kiểm tra missing, null, rỗng, một phần tử, giới hạn và vượt giới hạn.

### 16.2. Bao phủ theo ranh giới kiểu

Theo dõi riêng:

- Min/max nghiệp vụ.
- Min/max kiểu dữ liệu.
- Precision/scale hoặc độ dài.
- Kích thước payload và cấu trúc.
- Độ phân giải thời gian.
- Quy tắc chuẩn hóa và chuyển đổi.

### 16.3. Ưu tiên rủi ro

Ưu tiên dữ liệu có thể gây:

- Mất hoặc ghi đè dữ liệu người dùng.
- Sai tiền, sai số dư hoặc sai giao dịch.
- Bỏ qua phân quyền hoặc trạng thái bảo mật.
- Tràn số, mất chính xác hoặc sai báo cáo.
- Hỏng dữ liệu qua tích hợp/import/export.
- Cạn tài nguyên do payload cực lớn hoặc cấu trúc bất thường.

Ghi rõ các nhóm chưa được kiểm tra và lý do. Nếu chỉ thử null ở một trường, không nên tuyên bố toàn bộ API đã xử lý null đúng ở mọi trường.

## 17. Checklist trước khi chốt bộ dữ liệu

1. **Hợp đồng:** Kiểu, tính bắt buộc và nullable đã được xác định chưa?
2. **Ngữ nghĩa:** Missing, null, empty, whitespace, zero và false có được phân biệt không?
3. **Kiểu:** Đã kiểm tra đúng kiểu và kiểu không hợp lệ chưa?
4. **Miền:** Có giá trị trong miền, ngoài miền và tại biên không?
5. **Cực trị:** Có giá trị sát giới hạn biểu diễn và giới hạn lưu trữ không?
6. **Độ chính xác:** Đơn vị, precision, scale và quy tắc làm tròn có rõ không?
7. **Chuỗi:** Đã xét Unicode, trim, độ dài và giới hạn byte chưa?
8. **Thời gian:** Múi giờ, độ phân giải và ngày không hợp lệ đã được xét chưa?
9. **Cấu trúc:** Mảng rỗng, object rỗng, phần tử null và kích thước lớn đã được xem xét chưa?
10. **Tích hợp:** Dữ liệu có giữ nguyên khi qua serialization, API và database không?
11. **Tác động:** Khi từ chối, hệ thống có giữ trạng thái nhất quán không?
12. **Tái lập:** Fixture có thể tạo lại, reset và cô lập không?
13. **An toàn:** Dữ liệu nhạy cảm đã được giả lập hoặc che phù hợp chưa?
14. **Rủi ro:** Các nhóm dữ liệu chưa chạy và giới hạn kết luận đã được ghi chưa?

## 18. Bài tập tự kiểm tra

Một API quản lý cấu hình thông báo có các quy tắc giả định:

- Trường enabled là boolean bắt buộc khi tạo mới.
- Khi cập nhật một phần, nếu enabled bị thiếu thì giữ nguyên trạng thái hiện tại.
- false có nghĩa người dùng tắt thông báo.
- Trường quietHours có thể null để xóa khoảng giờ yên lặng; nếu có giá trị, phải là đối tượng có start và end hợp lệ.
- Trường dailyLimit là số nguyên từ 0 đến 100.

Hãy thiết kế dữ liệu kiểm thử cho các tình huống:

**Tình huống A.** Tạo mới không gửi enabled.

**Tình huống B.** Cập nhật gửi enabled = false.

**Tình huống C.** Cập nhật không gửi enabled.

**Tình huống D.** quietHours là null, {}, và đối tượng có start/end hợp lệ.

**Tình huống E.** dailyLimit nhận -1, 0, 1, 100, 101, chuỗi "10" và số thực 10.5.

<details>
<summary>Gợi ý đáp án</summary>

- **A:** Từ chối vì trường bắt buộc khi tạo mới; không tự dùng mặc định nếu hợp đồng không quy định.
- **B:** Chấp nhận và lưu false. Đọc lại cấu hình để xác minh giá trị không bị coi là missing.
- **C:** Giữ trạng thái hiện tại trong cập nhật một phần. So sánh dữ liệu trước và sau.
- **D:** null phải xóa khoảng giờ; {} cần được xử lý theo quy tắc bắt buộc start/end; đối tượng hợp lệ phải được lưu đúng. Kiểm tra thêm trường thiếu riêng lẻ và start/end sai thứ tự nếu hợp đồng quy định.
- **E:** -1 và 101 bị từ chối; 0, 1 và 100 được chấp nhận; chuỗi "10" và số thực 10.5 được chấp nhận hoặc từ chối theo schema số nguyên đã công bố. Không tự ép kiểu nếu hợp đồng không cho phép.

</details>

## Ghi nhớ

Dữ liệu bị thiếu, null, chuỗi rỗng, khoảng trắng, số 0, false và cấu trúc rỗng là những trường hợp khác nhau, có thể dẫn đến hành vi nghiệp vụ khác nhau. Hãy xác định hợp đồng dữ liệu trước khi tạo test, kiểm tra cả miền nghiệp vụ lẫn giới hạn kiểu biểu diễn, và theo dõi dữ liệu qua các tầng serialization, API, service và database. Một bộ dữ liệu có giá trị cần có expected result độc lập, fixture tái lập, trạng thái sau thao tác và truy vết đến rủi ro. Đánh giá bao phủ theo ngữ nghĩa và hậu quả nếu sai, không chỉ theo số lượng giá trị đã thử.
