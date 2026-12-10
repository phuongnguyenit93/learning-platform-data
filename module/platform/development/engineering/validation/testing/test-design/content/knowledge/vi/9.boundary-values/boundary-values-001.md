# Vì sao lỗi thường xuất hiện gần giới hạn miền dữ liệu

Lỗi phần mềm thường tập trung ở những điểm mà cách xử lý của hệ thống thay đổi: giá trị nhỏ nhất hoặc lớn nhất được phép, ngưỡng kích hoạt một quy tắc, thời điểm hết hạn, giới hạn số phần tử hay điểm chuyển từ một lớp dữ liệu sang lớp khác. Những điểm này được gọi chung là **giá trị biên** hoặc ranh giới của miền dữ liệu.

Ở phần lớn miền dữ liệu, hệ thống có thể áp dụng cùng một quy tắc. Khi đầu vào tiến đến ranh giới, một điều kiện so sánh, phép chuyển đổi, phép tính chỉ số hoặc quyết định chấp nhận/từ chối phải phân biệt hai phía. Chỉ một sai khác nhỏ như dùng `>` thay cho `>=`, tính thừa một phần tử hoặc làm tròn trước khi so sánh cũng có thể tạo ra kết quả sai.

Phân tích giá trị biên là kỹ thuật thiết kế kiểm thử tập trung vào những điểm chuyển tiếp đó. Kỹ thuật này giúp tìm lỗi với số lượng test hợp lý, nhưng không bảo đảm mọi lỗi đều nằm ở biên. Người kiểm thử vẫn cần kết hợp phân lớp tương đương, bảng quyết định, mô hình trạng thái và đánh giá rủi ro để bao phủ các hành vi quan trọng.

Sau bài học, người học có thể:

- Giải thích vì sao giới hạn và điểm chuyển tiếp thường dễ phát sinh lỗi.
- Nhận diện biên dưới, biên trên, biên nội bộ và biên của các miền không phải số.
- Chọn giá trị ngay dưới, tại và ngay trên biên theo độ chính xác của dữ liệu.
- Phân biệt lỗi lệch một đơn vị, sai dấu so sánh, sai chỉ số và sai số biểu diễn.
- Thiết kế test case có tiền điều kiện, dữ liệu, kết quả mong đợi và bằng chứng rõ ràng.
- Kết hợp kiểm thử biên với các kỹ thuật khác khi có nhiều điều kiện hoặc nhiều chiều dữ liệu.

## 1. Miền dữ liệu và giá trị biên

Miền dữ liệu là tập giá trị mà một trường, tham số hoặc trạng thái có thể nhận. Miền này có thể được xác định bởi kiểu dữ liệu, yêu cầu nghiệp vụ, hợp đồng API, cấu hình hoặc giới hạn của nền tảng.

Ví dụ:

- Tuổi được chấp nhận từ 18 đến 65.
- Số lượng sản phẩm trong một đơn từ 1 đến 99.
- Tệp tải lên không vượt quá 10 MB.
- Mã xác thực chỉ có hiệu lực trong 5 phút.
- Một trang hiển thị tối đa 50 bản ghi.
- API cho phép 100 yêu cầu trong một cửa sổ thời gian.

**Giá trị biên** là giá trị nằm tại hoặc gần nơi quy tắc xử lý thay đổi. Với miền số nguyên từ 1 đến 10, hai biên ngoài là 1 và 10. Các giá trị lân cận cần quan tâm gồm 0, 1, 2, 9, 10 và 11.

### 1.1. Biên của miền và ngưỡng của quy tắc

Không phải mọi biên đều là giới hạn hợp lệ của trường dữ liệu. Một hệ thống có thể chấp nhận số tiền từ 0 đến 10.000.000 đồng, nhưng áp dụng giảm giá khi số tiền đạt 1.000.000 đồng. Khi đó:

- 0 và 10.000.000 là biên miền dữ liệu.
- 1.000.000 là ngưỡng nội bộ làm thay đổi hành vi nghiệp vụ.

Cả hai loại đều cần kiểm thử. Nếu chỉ kiểm tra giới hạn kiểu dữ liệu mà bỏ qua ngưỡng nghiệp vụ, nhóm có thể bỏ sót lỗi áp dụng chính sách.

### 1.2. Biên bao gồm và không bao gồm

Một khoảng giá trị có thể bao gồm hoặc loại trừ điểm biên:

| Quy tắc | Cách viết toán học | Ý nghĩa tại biên |
|---|---|---|
| Từ 1 đến 10, bao gồm cả hai đầu | \([1,10]\) | 1 và 10 hợp lệ |
| Lớn hơn 1 và nhỏ hơn 10 | \((1,10)\) | 1 và 10 không hợp lệ |
| Từ 1 đến dưới 10 | \([1,10)\) | 1 hợp lệ, 10 không hợp lệ |
| Lớn hơn 1 đến 10 | \((1,10]\) | 1 không hợp lệ, 10 hợp lệ |

Ký hiệu chỉ hữu ích khi yêu cầu đã xác định rõ dấu bao gồm. Nếu câu chữ chỉ nói “trên 18 tuổi” hoặc “tối đa 10 lần”, cần làm rõ liệu giá trị bằng ngưỡng có được chấp nhận hay không trước khi chốt kết quả mong đợi.

### 1.3. Biên dưới, biên trên và biên nội bộ

- **Biên dưới:** giá trị nhỏ nhất được chấp nhận, chẳng hạn số lượng tối thiểu là 1.
- **Biên trên:** giá trị lớn nhất được chấp nhận, chẳng hạn số bản ghi tối đa là 50.
- **Biên nội bộ:** ngưỡng nằm giữa miền hợp lệ, nơi hành vi đổi nhánh, chẳng hạn giảm giá bắt đầu từ 1.000.000 đồng.
- **Biên chuyển trạng thái:** điểm thời gian hoặc sự kiện làm một đối tượng chuyển từ trạng thái này sang trạng thái khác, chẳng hạn thời điểm mã xác thực hết hạn.
- **Biên năng lực:** điểm hệ thống không còn đủ tài nguyên hoặc không nhận thêm công việc, chẳng hạn số kết nối tối đa.

Một trường có thể có nhiều biên. Ví dụ, số lượng sản phẩm có giới hạn tối thiểu, tối đa, ngưỡng giá sỉ và ngưỡng yêu cầu vận chuyển đặc biệt.

## 2. Vì sao lỗi thường xuất hiện gần biên?

Biên là nơi hệ thống phải phân biệt những trường hợp gần giống nhau nhưng có thể có kết quả khác nhau. Đây là điểm tập trung của nhiều quyết định và phép tính dễ sai.

### 2.1. Điều kiện rẽ nhánh dễ dùng sai dấu so sánh

Giả sử quy tắc là “đơn hàng từ 1.000.000 đồng được giảm giá”. Điều kiện đúng phải chấp nhận cả giá trị bằng ngưỡng, ví dụ `total >= 1000000`.

Nếu lập trình viên dùng `total > 1000000`, đơn hàng đúng 1.000.000 đồng bị xử lý sai. Các giá trị thấp hơn hoặc cao hơn đáng kể vẫn có thể cho kết quả đúng, nên test chỉ dùng dữ liệu thông thường dễ bỏ qua lỗi.

Các lỗi phổ biến gồm:

- Dùng `>` thay cho `>=` hoặc `<` thay cho `<=`.
- Đảo dấu so sánh ở một nhánh xử lý.
- Kiểm tra một biến trước khi làm tròn, trong khi quy tắc yêu cầu kiểm tra sau làm tròn, hoặc ngược lại.
- Dùng ngưỡng cũ ở một trong nhiều nhánh.

### 2.2. Lỗi lệch một đơn vị (off-by-one)

Lỗi lệch một đơn vị xuất hiện khi đếm, cắt chuỗi, duyệt danh sách hoặc tính khoảng. Ví dụ, danh sách có 10 phần tử được đánh chỉ số từ 0 đến 9. Vòng lặp chạy đến `i <= 10` có thể truy cập ngoài phạm vi; vòng lặp chạy `i < 9` lại bỏ sót phần tử cuối.

Lỗi tương tự xảy ra với:

- Độ dài chuỗi tối đa.
- Số trang và kích thước trang.
- Số lần thử lại.
- Khoảng ngày tính cả ngày đầu hoặc ngày cuối.
- Số lượng bản ghi cần lấy từ cơ sở dữ liệu.

Test ở giữa miền có thể không kích hoạt nhánh gây lỗi. Test tại số phần tử tối thiểu, tối đa và ngay cạnh giới hạn thường có khả năng phát hiện tốt hơn.

### 2.3. Ranh giới làm thay đổi lớp xử lý

Một giá trị có thể được xử lý theo quy tắc A ở phía dưới ngưỡng và quy tắc B ở phía trên. Nếu ranh giới bị xác định sai, một lớp dữ liệu bị đưa vào nhánh không phù hợp.

Ví dụ, phí vận chuyển có thể thay đổi khi khối lượng đạt 2 kg. Kiểm tra 1 kg và 5 kg có thể đều đạt, nhưng không cho biết hệ thống xử lý đúng 1,99 kg, 2 kg và 2,01 kg hay không.

### 2.4. Biểu diễn và độ chính xác có thể làm thay đổi kết quả

Giá trị người dùng nhìn thấy có thể khác giá trị chương trình thực sự lưu hoặc so sánh. Số thực có sai số biểu diễn; thời gian có độ chính xác theo giây hoặc mili giây; số tiền có quy tắc làm tròn; dữ liệu văn bản có nhiều cách biểu diễn Unicode.

Nếu hệ thống làm tròn trước khi kiểm tra ngưỡng trong khi quy tắc yêu cầu kiểm tra giá trị gốc, kết quả có thể đổi ở biên. Nếu một trường lưu số tiền bằng kiểu số thực nhị phân, giá trị thập phân tưởng như chính xác có thể được biểu diễn gần đúng.

Kiểu số nguyên cũng có giới hạn biểu diễn. Nếu một bộ đếm đã ở giá trị lớn nhất của kiểu số mà vẫn tăng thêm, kết quả có thể tràn số, quay về giá trị âm hoặc phát sinh lỗi tùy ngôn ngữ và cách triển khai. Với bộ đếm, ID hoặc phép nhân kích thước, hãy kiểm tra giới hạn của kiểu dữ liệu và giới hạn nghiệp vụ; hai giới hạn này có thể khác nhau.

### 2.5. Các lớp kiểm tra có thể không thống nhất

Giao diện có thể cho phép một giá trị, API lại từ chối; API chấp nhận nhưng cơ sở dữ liệu không lưu được; một dịch vụ kiểm tra giới hạn theo byte trong khi dịch vụ khác kiểm tra theo ký tự. Những khác biệt này thường chỉ lộ ra tại giá trị sát giới hạn.

Ví dụ, giao diện cho phép tên dài 50 ký tự nhưng dịch vụ phía sau giới hạn 50 byte UTF-8. Một tên chứa ký tự có nhiều byte có thể qua giao diện rồi thất bại khi lưu.

### 2.6. Tài nguyên và năng lực có điểm bão hòa

Hệ thống có thể hoạt động bình thường khi số kết nối, yêu cầu, tệp hoặc bản ghi thấp hơn giới hạn. Khi chạm giới hạn, hệ thống phải từ chối, xếp hàng, phân trang hoặc áp dụng cơ chế dự phòng. Nếu logic tại điểm bão hòa sai, có thể phát sinh mất dữ liệu, treo hoặc vượt giới hạn.

Vì vậy, kiểm thử năng lực cần quan sát cả hành vi tại ngưỡng và ngay sau khi đạt ngưỡng, bao gồm khả năng phục hồi khi tài nguyên được giải phóng.

## 3. Các dạng biên cần nhận diện

| Dạng biên | Ví dụ | Lỗi có thể gặp |
|---|---|---|
| Số nguyên | Số lượng từ 1 đến 99 | Lệch một đơn vị, sai điều kiện tối thiểu/tối đa |
| Số thập phân | Điểm từ 0 đến 10, chính xác 2 chữ số | Làm tròn sai, so sánh số thực không ổn định |
| Tiền tệ | Miễn phí giao hàng từ 500.000 đồng | Sai đơn vị, sai thứ tự giảm giá và làm tròn |
| Độ dài văn bản | Tên tối đa 50 ký tự | Đếm byte thay vì ký tự, cắt mất ký tự cuối |
| Kích thước tệp | Tối đa 10 MiB | Nhầm MB với MiB, tính sai phần overhead |
| Ngày giờ | Mã hết hạn tại thời điểm T | Sai múi giờ, sai dấu so sánh, đồng hồ lệch |
| Số phần tử | Tối đa 100 bản ghi mỗi trang | Thiếu hoặc trùng phần tử cuối trang |
| Tần suất | 100 yêu cầu trong 60 giây | Đếm sai cửa sổ, reset bộ đếm sai thời điểm |
| Dung lượng tài nguyên | Tối đa 20 kết nối đồng thời | Vượt giới hạn, không giải phóng tài nguyên |
| Trạng thái | Chỉ hủy trước thời điểm bắt đầu | Cho phép thao tác sai ngay tại mốc chuyển trạng thái |

Trước khi tạo test, cần xác định chính xác đơn vị và cách đo. “50 ký tự”, “10 MB” hoặc “trong 5 phút” chưa đủ cụ thể nếu hợp đồng không nói rõ cách tính.

## 4. Chọn giá trị để kiểm thử biên

### 4.1. Kỹ thuật ba giá trị

Với một biên số nguyên `B`, bộ giá trị thường dùng là:

- `B - 1`: ngay dưới biên.
- `B`: đúng tại biên.
- `B + 1`: ngay trên biên.

Ví dụ, số lượng hợp lệ từ 1 đến 10:

| Biên | Giá trị | Kỳ vọng |
|---|---:|---|
| Dưới biên dưới | 0 | Từ chối |
| Biên dưới | 1 | Chấp nhận |
| Trên biên dưới | 2 | Chấp nhận |
| Dưới biên trên | 9 | Chấp nhận |
| Biên trên | 10 | Chấp nhận |
| Trên biên trên | 11 | Từ chối |

Đây là cách tiếp cận ba giá trị cho từng biên. Nó giúp kiểm tra cả hai phía và chính điểm chuyển tiếp. Với một số bài toán, test hai giá trị chỉ kiểm tra ngay trong và ngay ngoài biên có thể được dùng để giảm số trường hợp, nhưng dễ bỏ sót lỗi chỉ xuất hiện ở phía lân cận còn lại.

### 4.2. Giá trị biên cho số thực và miền liên tục

Với số thực, không phải lúc nào cũng có một giá trị “kế tiếp” đơn giản. Hãy dùng độ chính xác mà hệ thống thực sự nhận hoặc lưu. Ví dụ, nếu đầu vào tiền tệ được làm tròn đến 1 đồng, có thể kiểm tra `B - 1`, `B`, `B + 1` đồng. Nếu đầu vào được nhận đến 2 chữ số thập phân, dùng `B - 0,01`, `B`, `B + 0,01`.

Không chọn một epsilon tùy ý quá nhỏ so với độ chính xác đầu vào. Giá trị đó có thể bị làm tròn thành đúng `B` trước khi hệ thống xử lý và khiến test không kiểm tra được phía dự kiến.

### 4.3. Kiểm thử biên ngoài miền (robustness)

Ngoài các giá trị hợp lệ sát biên, hãy kiểm tra giá trị không hợp lệ ngay bên ngoài miền để xác minh hệ thống từ chối an toàn.

Với khoảng hợp lệ từ 1 đến 10, các giá trị 0 và 11 cần bị từ chối. Kết quả mong đợi nên bao gồm:

- Phản hồi hoặc thông báo lỗi phù hợp.
- Không lưu dữ liệu không hợp lệ.
- Không tạo tác động phụ ngoài dự kiến.
- Trạng thái trước đó được giữ nguyên nếu thao tác bị từ chối.

Kiểm tra từ chối an toàn quan trọng không kém kiểm tra chấp nhận đúng biên. Một API trả lỗi nhưng vẫn ghi dữ liệu vượt giới hạn vẫn là lỗi.

### 4.4. Biên ở nhiều ngưỡng trong cùng một miền

Một miền có thể chứa nhiều ngưỡng. Ví dụ, điểm đánh giá từ 0 đến 100 có các mức:

- Dưới 50: không đạt.
- Từ 50 đến dưới 80: đạt.
- Từ 80 trở lên: xuất sắc.

Hãy kiểm tra quanh từng ngưỡng nội bộ: 49, 50, 51 và 79, 80, 81; đồng thời kiểm tra biên miền 0 và 100 cùng các giá trị ngoài miền. Đừng chỉ kiểm tra 0 và 100 vì các chuyển tiếp phân loại nằm ở giữa.

## 5. Ví dụ thiết kế test theo từng loại dữ liệu

### 5.1. Ngưỡng số tiền

Quy tắc minh họa: đơn hàng có giá trị đủ điều kiện từ 500.000 đồng được miễn phí giao hàng; thấp hơn ngưỡng phải trả 30.000 đồng.

| ID | Giá trị đủ điều kiện | Kết quả mong đợi | Lý do chọn |
|---|---:|---|---|
| TC-SHIP-001 | 499.999 đồng | Phí giao hàng 30.000 đồng | Ngay dưới ngưỡng |
| TC-SHIP-002 | 500.000 đồng | Phí giao hàng 0 đồng | Đúng ngưỡng bao gồm |
| TC-SHIP-003 | 500.001 đồng | Phí giao hàng 0 đồng | Ngay trên ngưỡng |

Nếu hệ thống có giảm giá, thuế hoặc phí khác, cần ghi rõ giá trị nào được dùng để xét ngưỡng. Không dùng “tổng hóa đơn” làm dữ liệu đầu vào nếu yêu cầu chỉ nói đến tiền hàng đủ điều kiện.

### 5.2. Độ dài chuỗi

Quy tắc minh họa: tên hiển thị dài từ 1 đến 50 ký tự theo cách đếm ký tự mà sản phẩm đã xác định.

| ID | Độ dài theo quy tắc | Kết quả mong đợi |
|---|---:|---|
| TC-NAME-001 | 0 | Từ chối vì rỗng |
| TC-NAME-002 | 1 | Chấp nhận |
| TC-NAME-003 | 2 | Chấp nhận |
| TC-NAME-004 | 49 | Chấp nhận |
| TC-NAME-005 | 50 | Chấp nhận |
| TC-NAME-006 | 51 | Từ chối hoặc thông báo vượt giới hạn |

Với văn bản Unicode, cần xác định “ký tự” được tính theo byte, code point hay grapheme cluster (ký tự hiển thị). Một chữ có dấu có thể được biểu diễn bằng một ký tự dựng sẵn hoặc một ký tự cơ sở kết hợp dấu. Emoji cũng có thể gồm nhiều code point. Test cần dùng dữ liệu đại diện cho cách người dùng nhập thực tế và hợp đồng lưu trữ.

### 5.3. Thời hạn và ngày giờ

Quy tắc minh họa: mã xác thực có hiệu lực khi thời điểm hiện tại nhỏ hơn `expiresAt`; tại hoặc sau `expiresAt`, mã hết hạn.

| ID | Thời điểm xác minh | Kết quả mong đợi |
|---|---|---|
| TC-OTP-001 | `expiresAt - 1 giây` | Mã còn hiệu lực |
| TC-OTP-002 | `expiresAt` | Mã hết hạn |
| TC-OTP-003 | `expiresAt + 1 giây` | Mã hết hạn |

Nếu hệ thống lưu thời gian đến mili giây, dùng `T - 1 ms`, `T` và `T + 1 ms`. Cần cố định đồng hồ trong test, xác định múi giờ và tránh phụ thuộc vào thời gian chạy thực. Cũng cần kiểm tra ngày chuyển đổi múi giờ hoặc thời điểm đổi giờ mùa hè nếu hệ thống hoạt động ở những khu vực áp dụng quy tắc đó.

### 5.4. Kích thước tệp

Quy tắc minh họa: API nhận tệp tối đa 10 MiB, trong đó giới hạn áp dụng cho kích thước nội dung tệp, không phải toàn bộ yêu cầu multipart.

| ID | Kích thước nội dung | Kết quả mong đợi |
|---|---:|---|
| TC-FILE-001 | 10 MiB − 1 byte | Chấp nhận |
| TC-FILE-002 | 10 MiB | Chấp nhận |
| TC-FILE-003 | 10 MiB + 1 byte | Từ chối với lỗi vượt giới hạn |

Phải xác định rõ MB (1.000.000 byte) hay MiB (1.048.576 byte), giới hạn áp dụng cho nội dung hay toàn bộ request, và hệ thống có giải nén tệp trước khi kiểm tra không. Nếu nhiều lớp có giới hạn khác nhau, cần test đường đi qua toàn bộ các lớp.

### 5.5. Phân trang và chỉ số phần tử

Quy tắc minh họa: mỗi trang trả tối đa 50 bản ghi; số trang bắt đầu từ 1.

Các trường hợp nên kiểm tra:

- Trang đầu tiên với đúng 1 bản ghi.
- Trang có đúng 50 bản ghi.
- Tập dữ liệu có 49, 50, 51 và 100 bản ghi.
- Trang cuối có ít hơn 50 bản ghi.
- Trang cuối có đúng 50 bản ghi.
- Yêu cầu trang 0, trang âm hoặc trang vượt quá trang cuối.
- Kích thước trang bằng 0, bằng 1, bằng 50 và bằng 51 nếu API cho phép tham số này.

Kiểm tra không trùng hoặc mất bản ghi giữa các trang. Nếu dữ liệu thay đổi trong lúc phân trang, cần xác định hợp đồng có yêu cầu snapshot nhất quán hay không trước khi đánh giá kết quả.

### 5.6. Giới hạn tần suất yêu cầu

Quy tắc minh họa: một người dùng được phép gửi tối đa 100 yêu cầu trong cửa sổ 60 giây.

- Yêu cầu thứ 99: được chấp nhận.
- Yêu cầu thứ 100: được chấp nhận.
- Yêu cầu thứ 101 trong cùng cửa sổ: bị giới hạn theo hợp đồng.
- Sau khi cửa sổ được làm mới: số lượt được tính lại theo chính sách.

Cần xác định cửa sổ trượt hay cửa sổ cố định, thời điểm bắt đầu, múi giờ hoặc đồng hồ dùng để tính và cách xử lý nhiều yêu cầu đến đồng thời. Một test gửi 101 yêu cầu rải trong nhiều phút không chứng minh được giới hạn 100 yêu cầu trong 60 giây.

### 5.7. Số kết nối hoặc tác vụ đồng thời

Quy tắc minh họa: dịch vụ chấp nhận tối đa 20 tác vụ đang chạy cùng lúc.

| Số tác vụ đang chạy | Hành động mới | Kết quả mong đợi |
|---:|---|---|
| 19 | Gửi thêm 1 tác vụ | Chấp nhận; tổng số tác vụ đang chạy là 20 |
| 20 | Gửi thêm 1 tác vụ | Từ chối hoặc xếp hàng theo hợp đồng; không vượt giới hạn |
| 21 | Kiểm tra trạng thái sau khi đã có lỗi vượt giới hạn | Không có 21 tác vụ cùng chạy nếu giới hạn là 20 |

Ngoài kiểm tra tuần tự, hãy thử hai yêu cầu đến gần như đồng thời khi chỉ còn một vị trí trống. Kết quả mong đợi là tối đa một yêu cầu chiếm được vị trí cuối cùng. Sau khi một tác vụ kết thúc, kiểm tra vị trí được giải phóng và một yêu cầu mới có thể được chấp nhận. Cần quan sát số tác vụ thực sự đang chạy, không chỉ mã phản hồi, vì hai yêu cầu có thể cùng nhận phản hồi thành công trong khi hệ thống đã vượt giới hạn.

## 6. Kết hợp giá trị biên với phân lớp tương đương

Phân lớp tương đương chia miền thành các nhóm được xử lý giống nhau. Phân tích giá trị biên tập trung vào các điểm chuyển giữa những nhóm đó. Hai kỹ thuật bổ sung cho nhau.

Ví dụ, hệ thống phân loại tuổi:

| Lớp | Miền | Hành vi |
|---|---|---|
| Không hợp lệ dưới miền | Tuổi nhỏ hơn 0 | Từ chối |
| Chưa đủ tuổi | 0 đến 17 | Không cho đăng ký |
| Đủ tuổi | 18 đến 65 | Cho phép đăng ký |
| Ngoài giới hạn trên | Lớn hơn 65 | Từ chối theo chính sách minh họa |

Phân lớp cho biết cần chọn ít nhất một giá trị đại diện ở mỗi lớp. Phân tích biên bổ sung các giá trị 17, 18, 19 và 64, 65, 66 để kiểm tra chuyển tiếp. Có thể thêm -1, 0 và 1 nếu cần xác minh miền dữ liệu đầu vào.

Không cần kiểm tra mọi giá trị trong một lớp nếu quy tắc xử lý giống nhau và không có rủi ro đặc biệt. Tuy nhiên, khi có nhiều điều kiện hoặc dữ liệu phụ thuộc nhau, cần xem xét bảng quyết định hoặc kỹ thuật tổ hợp.

## 7. Khi nhiều biến cùng có biên

Một chức năng có thể có nhiều trường đầu vào, mỗi trường đều có biên. Nếu kiểm tra mọi tổ hợp, số test tăng rất nhanh.

Ví dụ, chức năng đặt vé có ba biến:

- Tuổi: dưới 18, đúng 18, trên 18.
- Số lượng vé: dưới 1, đúng 1, tối đa, vượt tối đa.
- Thời gian đặt: trước hạn, đúng hạn, sau hạn.

Không nhất thiết phải chạy toàn bộ tích Descartes của các giá trị. Có thể:

1. Kiểm tra từng biên độc lập khi các biến khác ở giá trị danh định.
2. Dùng bảng quyết định nếu các điều kiện phối hợp để quyết định hành động.
3. Dùng pairwise khi nhiều yếu tố kết hợp và lỗi tương tác hai chiều có khả năng xảy ra.
4. Thêm tổ hợp bậc cao cho các trường hợp có hậu quả nghiêm trọng hoặc lịch sử lỗi.
5. Kiểm tra các ràng buộc khiến một số tổ hợp không thể xảy ra.

Nếu hai biên có thể tương tác trực tiếp, cần test kết hợp. Ví dụ, giá trị đơn hàng ngay dưới ngưỡng và mã giảm giá tối đa có thể làm phát sinh lỗi tính toán khác với từng biên riêng lẻ.

## 8. Thiết kế test case biên có thể kết luận

Một test case biên cần nêu rõ giá trị được đặt cạnh biên nào, vì sao giá trị đó được chọn và kết quả nào chứng minh hành vi đúng.

Các thành phần nên có:

- **ID và mục tiêu:** mô tả quy tắc hoặc lỗi có thể phát hiện.
- **Biên được kiểm tra:** tên giới hạn, giá trị và đơn vị.
- **Tiền điều kiện:** trạng thái, dữ liệu liên quan và cấu hình.
- **Đầu vào:** giá trị cụ thể, bao gồm độ chính xác.
- **Bước thực hiện:** hành động tạo ra điều kiện kiểm thử.
- **Kết quả mong đợi:** phản hồi, trạng thái, dữ liệu lưu và tác động phụ.
- **Bằng chứng:** phản hồi API, bản ghi, log hoặc trạng thái có thể quan sát.

Ví dụ:

| Thuộc tính | Nội dung |
|---|---|
| ID | TC-SHIP-002 |
| Mục tiêu | Xác minh đơn hàng đúng ngưỡng được miễn phí giao hàng |
| Biên | Ngưỡng 500.000 đồng, bao gồm giá trị bằng |
| Tiền điều kiện | Đơn hàng hợp lệ, không có thuế hoặc phí khác trong ví dụ |
| Đầu vào | Giá trị đủ điều kiện đúng 500.000 đồng |
| Bước thực hiện | Gửi yêu cầu tính phí giao hàng |
| Kết quả mong đợi | Phí giao hàng bằng 0 đồng; giá trị đủ điều kiện được ghi nhận là 500.000 đồng |
| Bằng chứng | Phản hồi tính phí và bản ghi đơn hàng sau xử lý |

Nếu thao tác bị từ chối, hãy xác minh hệ thống không lưu giá trị sai hoặc thực hiện tác động phụ. Nếu thao tác được chấp nhận, xác minh kết quả thực tế khớp với quy tắc chứ không chỉ dựa vào mã HTTP thành công.

## 9. Những sai lầm thường gặp khi kiểm thử biên

**Chỉ kiểm tra giá trị lớn nhất và nhỏ nhất.** Ngưỡng nội bộ cũng có thể làm thay đổi hành vi. Hãy tìm mọi điểm chuyển quy tắc, không chỉ biên kiểu dữ liệu.

**Chỉ kiểm tra đúng tại biên.** Lỗi có thể nằm ở phía ngay trước hoặc ngay sau. Dùng các giá trị lân cận phù hợp với độ chính xác.

**Không xác định đơn vị.** MB và MiB, giây và mili giây, ký tự và byte là những đơn vị khác nhau. Ghi rõ cách đo trong yêu cầu và test.

**Dùng epsilon tùy ý.** Giá trị quá nhỏ có thể bị làm tròn hoặc chuẩn hóa trước khi kiểm tra. Chọn bước lân cận theo độ chính xác đầu vào và lưu trữ.

**Chỉ kiểm tra thông báo lỗi.** Một yêu cầu bị từ chối vẫn có thể ghi dữ liệu hoặc trừ tiền. Kiểm tra cả trạng thái và tác động phụ.

**Bỏ qua biên thời gian.** Dùng đồng hồ thực có thể khiến test chập chờn. Cố định thời gian và xác định độ chính xác, múi giờ.

**Cho rằng mọi lỗi đều ở biên.** Biên là vùng rủi ro cao, không phải toàn bộ không gian lỗi. Vẫn cần test logic, tích hợp, bảo mật, trạng thái và các lớp tương đương khác.

**Không cập nhật test khi quy tắc đổi.** Giá trị biên phụ thuộc vào quy tắc có hiệu lực. Khi ngưỡng hoặc cách tính thay đổi, cần phân tích tác động và cập nhật expected result có xác nhận.

## 10. Checklist rà soát giá trị biên

Trước khi hoàn tất thiết kế test, hãy kiểm tra:

- Đã xác định miền hợp lệ và nguồn quy tắc chưa?
- Đã phân biệt biên dưới, biên trên và ngưỡng nội bộ chưa?
- Đã biết biên bao gồm hay loại trừ giá trị bằng chưa?
- Đã chọn giá trị ngay dưới, tại và ngay trên biên chưa?
- Đã xác định đơn vị và độ chính xác của dữ liệu chưa?
- Đã kiểm tra giá trị ngoài miền và hành vi từ chối an toàn chưa?
- Đã xem xét nhiều lớp xử lý như giao diện, API, dịch vụ và cơ sở dữ liệu chưa?
- Đã xem xét biên thời gian, trạng thái và đồng thời khi có liên quan chưa?
- Đã kết hợp với phân lớp tương đương hoặc bảng quyết định khi cần chưa?
- Kết quả mong đợi và bằng chứng có đủ để kết luận không?
- Các giả định chưa được xác nhận đã được ghi lại chưa?

## 11. Tự kiểm tra kiến thức

1. Một trường số nguyên cho phép giá trị từ 1 đến 20, bao gồm hai đầu. Hãy chọn bộ giá trị kiểm thử ba điểm cho cả hai biên.
2. Quy tắc giảm giá áp dụng khi đơn hàng đạt từ 1.000.000 đồng. Vì sao chỉ kiểm tra 900.000 và 1.100.000 đồng chưa đủ?
3. API giới hạn tệp ở 10 MiB. Cần xác định những thông tin nào trước khi tạo test sát giới hạn?
4. Một mã hết hạn tại `expiresAt`. Nếu quy tắc quy định tại thời điểm đó mã đã hết hạn, điều kiện so sánh nào phù hợp và cần kiểm tra những mốc nào?
5. Vì sao kiểm tra giao diện chấp nhận chuỗi 50 ký tự chưa đủ để chứng minh dữ liệu sẽ được lưu thành công?
6. Khi có nhiều trường cùng có biên, làm thế nào giảm số test mà vẫn giữ các trường hợp rủi ro cao?

**Gợi ý trả lời:**

1. Với biên dưới 1, kiểm tra 0, 1, 2; với biên trên 20, kiểm tra 19, 20, 21.
2. Hai giá trị đó chỉ kiểm tra hai lớp cách xa ngưỡng; chưa kiểm tra dấu so sánh và hành vi tại đúng 1.000.000 đồng. Cần kiểm tra 999.999, 1.000.000 và 1.000.001 đồng nếu đơn vị là đồng.
3. Cần xác định MiB hay MB, giới hạn áp dụng cho nội dung tệp hay toàn bộ request, cách đo sau giải nén và giới hạn ở các lớp trung gian.
4. Điều kiện hết hạn phù hợp là `now >= expiresAt`; kiểm tra ngay trước, đúng tại và ngay sau mốc theo độ chính xác đồng hồ.
5. Giao diện và dịch vụ lưu có thể dùng cách đếm khác nhau, chẳng hạn ký tự so với byte UTF-8; cần kiểm tra cùng dữ liệu qua toàn bộ đường đi.
6. Kiểm tra từng biên độc lập, dùng bảng quyết định hoặc pairwise cho tương tác, rồi bổ sung tổ hợp bậc cao theo rủi ro.

## 12. Ghi nhớ về giá trị biên

- Lỗi dễ xuất hiện tại nơi quy tắc, lớp dữ liệu hoặc trạng thái chuyển tiếp.
- Biên có thể là giới hạn miền, ngưỡng nghiệp vụ, thời điểm, số lượng hoặc năng lực tài nguyên.
- Với biên số, kiểm tra ngay dưới, đúng tại và ngay trên theo độ chính xác thực tế.
- Lỗi thường gặp gồm sai dấu so sánh, lệch một đơn vị, sai đơn vị, làm tròn và không thống nhất giữa các lớp.
- Kiểm tra cả chấp nhận đúng biên và từ chối an toàn ngoài biên.
- Kết hợp phân tích giá trị biên với phân lớp tương đương, bảng quyết định và kiểm thử rủi ro để tăng độ bao phủ có ý nghĩa.
