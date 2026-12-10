# Biên của độ dài, số phần tử, dung lượng và kích thước

Phân tích giá trị biên (boundary value analysis) tập trung vào những điểm mà cách xử lý của hệ thống có thể thay đổi. Các lỗi thường xuất hiện khi lập trình viên dùng sai toán tử so sánh, tính sai đơn vị, xử lý thiếu một phần tử hoặc kiểm tra giới hạn ở sai thời điểm. Vì vậy, khi kiểm thử trường có giới hạn, người kiểm thử cần xem xét giá trị ngay dưới biên, đúng tại biên và ngay trên biên.

Bài học này tập trung vào bốn nhóm giới hạn thường gặp trong ứng dụng:

- **Độ dài:** số ký tự, byte hoặc đơn vị đo độ dài của một giá trị.
- **Số phần tử:** số bản ghi, mục, lựa chọn hoặc phần tử trong một tập hợp.
- **Dung lượng:** sức chứa còn lại của một tài nguyên như lớp học, kho lưu trữ, hàng đợi hoặc hạn mức tài khoản.
- **Kích thước:** kích thước tệp, thông điệp, request, ảnh hoặc dữ liệu được truyền và lưu trữ.

Các nhóm này có thể dùng chung cách tiếp cận về giá trị biên, nhưng cần xác định đúng đơn vị, cách tính và thời điểm kiểm tra. Một giá trị “đúng bằng giới hạn” chỉ được kỳ vọng hợp lệ khi quy tắc nghiệp vụ cho phép bao gồm biên đó.

## 1. Vì sao cần kiểm thử tại biên?

Giả sử hệ thống quy định tên hiển thị dài từ 3 đến 30 ký tự. Điều kiện đúng phải là:

\[
3 \leq \text{độ dài} \leq 30
\]

Nếu mã nguồn vô tình dùng điều kiện lớn hơn 3 thay vì lớn hơn hoặc bằng 3, tên có đúng 3 ký tự sẽ bị từ chối. Nếu dùng nhỏ hơn 30 thay vì nhỏ hơn hoặc bằng 30, tên có đúng 30 ký tự sẽ bị từ chối. Những lỗi này có thể không xuất hiện khi chỉ thử một giá trị thông thường như 10 ký tự.

Với một biên \(B\), các giá trị quan trọng thường là:

- \(B-1\): ngay phía dưới biên, nếu miền dữ liệu có bước rời rạc phù hợp.
- \(B\): đúng tại biên.
- \(B+1\): ngay phía trên biên.

Với miền hợp lệ có cả giới hạn dưới \(L\) và giới hạn trên \(U\), cần xem xét cả hai phía:

| Vị trí | Giá trị | Mục đích |
|---|---:|---|
| Dưới giới hạn dưới | \(L-1\) | Kiểm tra từ chối |
| Tại giới hạn dưới | \(L\) | Kiểm tra cách xử lý giá trị nhỏ nhất |
| Ngay trên giới hạn dưới | \(L+1\) | Kiểm tra miền hợp lệ phía trong |
| Ngay dưới giới hạn trên | \(U-1\) | Kiểm tra miền hợp lệ phía trong |
| Tại giới hạn trên | \(U\) | Kiểm tra cách xử lý giá trị lớn nhất |
| Trên giới hạn trên | \(U+1\) | Kiểm tra từ chối |

Bảng trên minh họa cho miền số nguyên có bước tăng là 1. Với số thập phân, thời gian, kích thước tệp hoặc chuỗi, cần xác định đơn vị nhỏ nhất mà hệ thống thực sự chấp nhận trước khi tính giá trị liền kề.

Kiểm thử biên có giá trị vì nó nhắm vào các điểm dễ phát sinh lỗi:

- Dùng nhầm toán tử \(<\), \(\leq\), \(>\) hoặc \(\geq\).
- Làm tròn hoặc chuyển đổi đơn vị không đúng.
- Tính sai số lượng đã sử dụng hoặc còn lại.
- Cắt chuỗi hoặc tệp tại sai vị trí.
- Cho phép vượt giới hạn do kiểm tra trước khi dữ liệu thay đổi.
- Xử lý không nhất quán giữa giao diện, API và nơi lưu trữ.

## 2. Xác định chính xác biên trước khi tạo dữ liệu

Trước khi viết test case, hãy đọc quy tắc và trả lời các câu hỏi sau:

1. Giới hạn dưới và trên là bao nhiêu?
2. Biên có được tính là hợp lệ hay không?
3. Đơn vị đo là gì: ký tự, byte, phần tử, MB, MiB, pixel hay một đơn vị nghiệp vụ?
4. Giá trị được đo trước hay sau khi chuẩn hóa, mã hóa, nén hoặc chuyển đổi?
5. Hệ thống kiểm tra ở đâu: trình duyệt, API, dịch vụ nghiệp vụ hay nơi lưu trữ?
6. Nếu dữ liệu vượt giới hạn, hệ thống phải từ chối, cắt bớt, chia nhỏ hay xử lý theo cách khác?
7. Giới hạn áp dụng cho một trường, một request, một người dùng hay toàn hệ thống?
8. Điều gì xảy ra khi nhiều thao tác cùng sử dụng phần tài nguyên cuối cùng?

Không tự chọn giới hạn dựa trên cảm tính. Các giá trị phải xuất phát từ yêu cầu đã xác nhận, hợp đồng API, cấu hình được quản lý hoặc quy tắc vận hành có thẩm quyền.

### 2.1. Phân biệt giới hạn bao gồm và không bao gồm biên

Hai cách mô tả sau có kết quả khác nhau:

- “Không quá 30 phần tử”: cho phép đúng 30, tức \(n \leq 30\).
- “Ít hơn 30 phần tử”: chỉ cho phép tối đa 29 nếu số phần tử là số nguyên, tức \(n < 30\).

Tương tự:

- “Từ 1 MiB trở lên”: bao gồm đúng 1 MiB.
- “Lớn hơn 1 MiB”: không bao gồm đúng 1 MiB.
- “Trong khoảng từ 1 đến 10”: vẫn cần xác định hai đầu mút có được tính hay không nếu câu chữ hoặc đặc tả chưa rõ.

Nếu tài liệu chỉ nói “kích thước tối đa 10 MB” nhưng không xác định cách hiểu đơn vị và cách tính, hãy làm rõ trước khi chốt test oracle. Trong các ví dụ dưới đây, các giới hạn được giả định rõ ràng để minh họa phương pháp.

### 2.2. Xác định bước nhỏ nhất

Giá trị liền kề phụ thuộc vào độ phân giải của dữ liệu:

| Loại dữ liệu | Đơn vị liền kề có thể dùng |
|---|---|
| Số lượng phần tử nguyên | 1 phần tử |
| Số tiền lưu theo đồng nguyên | 1 VND |
| Điểm cho phép một chữ số thập phân | 0,1 điểm |
| Thời gian có độ chính xác mili giây | 1 mili giây |
| Kích thước tệp đo theo byte | 1 byte |
| Số ký tự | 1 đơn vị đếm ký tự theo quy tắc đã xác định |
| Kích thước ảnh | 1 pixel theo chiều rộng hoặc chiều cao |

Nếu hệ thống lưu số tiền theo đơn vị nhỏ hơn VND hoặc thời gian có độ chính xác khác, hãy dùng độ phân giải thực tế. Không tạo giá trị \(B+1\) theo số nguyên nếu hệ thống có thể nhận nhiều giá trị thập phân giữa \(B\) và \(B+1\).

## 3. Kiểm thử biên của độ dài

Độ dài thường áp dụng cho tên, tiêu đề, mật khẩu, mô tả, mã định danh, trường văn bản, tên tệp và nội dung thông điệp. Một trường có thể quy định độ dài tối thiểu, tối đa hoặc cả hai.

### 3.1. Ví dụ: tên hiển thị từ 3 đến 30 ký tự

Giả sử quy tắc xác nhận tên hiển thị phải có từ 3 đến 30 ký tự, bao gồm hai đầu mút. Các giá trị cần kiểm tra:

| Test case | Độ dài | Kết quả mong đợi |
|---|---:|---|
| TC-LEN-01 | 2 | Từ chối vì ngắn hơn mức tối thiểu |
| TC-LEN-02 | 3 | Chấp nhận |
| TC-LEN-03 | 4 | Chấp nhận |
| TC-LEN-04 | 29 | Chấp nhận |
| TC-LEN-05 | 30 | Chấp nhận |
| TC-LEN-06 | 31 | Từ chối vì vượt mức tối đa |

Các giá trị 4 và 29 đại diện cho vùng bên trong miền hợp lệ. Chúng giúp xác nhận hệ thống xử lý được dữ liệu bình thường giữa hai biên. Nếu lớp tương đương đã được kiểm tra bằng một giá trị đại diện khác, có thể chọn số test tối ưu theo rủi ro.

Cần kiểm tra thêm trường rỗng nếu quy tắc cho phép hoặc yêu cầu xử lý riêng. Chuỗi rỗng có thể khác với chuỗi chỉ chứa dấu cách; một chuỗi gồm dấu cách có thể bị loại bỏ trước khi tính độ dài. Hành vi này cần được xác định rõ trong yêu cầu.

### 3.2. Độ dài ký tự không phải lúc nào cũng là số byte

Một điểm dễ gây lỗi là cách hệ thống đếm độ dài. “30 ký tự” có thể được hiểu là:

- Số đơn vị mã UTF-16.
- Số Unicode code point.
- Số grapheme cluster mà người dùng nhìn thấy như một ký tự.
- Số byte sau khi mã hóa UTF-8 hoặc một bộ mã khác.

Ví dụ, một ký tự tiếng Việt có dấu có thể được biểu diễn bằng một ký tự dựng sẵn hoặc một chữ cái kết hợp dấu. Một emoji có thể gồm nhiều code point. Vì vậy, hai chuỗi hiển thị có số ký tự người dùng cảm nhận giống nhau có thể có số đơn vị mã hoặc byte khác nhau.

Khi yêu cầu dùng giới hạn theo ký tự, nhóm cần xác định cách đếm phù hợp với hành vi sản phẩm. Một bộ test có thể bao gồm:

- Chuỗi ASCII đơn giản.
- Chuỗi tiếng Việt có dấu.
- Chuỗi Unicode có dấu kết hợp.
- Emoji hoặc ký tự ngoài mặt phẳng cơ bản nếu sản phẩm hỗ trợ.
- Chuỗi có dấu cách ở đầu, cuối hoặc nhiều dấu cách liên tiếp.

Không nên giả định mọi ứng dụng đều phải đếm theo grapheme cluster. Hãy dùng quy tắc đã thống nhất. Nếu yêu cầu chỉ giới hạn byte lưu trữ, cần kiểm tra số byte sau khi mã hóa thay vì số ký tự hiển thị.

### 3.3. Chuẩn hóa trước hay sau khi kiểm tra độ dài?

Một trường có thể được chuẩn hóa bằng cách loại bỏ khoảng trắng đầu/cuối, chuyển chữ hoa/thường hoặc chuẩn hóa Unicode. Thứ tự các bước có thể ảnh hưởng đến kết quả.

Ví dụ, nếu tên được trim trước khi kiểm tra độ dài, chuỗi gồm 3 ký tự có thêm khoảng trắng ở hai đầu vẫn có thể được xem là hợp lệ. Nếu kiểm tra trước khi trim, kết quả có thể khác. Hãy làm rõ thứ tự xử lý và tạo test case cho:

- Độ dài trước chuẩn hóa nằm đúng biên.
- Độ dài sau chuẩn hóa nằm đúng biên.
- Chuỗi có khoảng trắng đầu/cuối làm thay đổi độ dài.
- Hai cách biểu diễn Unicode có cùng nội dung hiển thị.

### 3.4. Ví dụ test case đầy đủ cho độ dài

**TC-LEN-05 — Chấp nhận tên hiển thị có độ dài tối đa**

- **Yêu cầu liên quan:** Tên hiển thị có từ 3 đến 30 ký tự, bao gồm hai giới hạn.
- **Tiền điều kiện:** Người dùng đã đăng nhập và có quyền cập nhật tên.
- **Dữ liệu:** Một chuỗi hợp lệ có đúng 30 ký tự theo quy tắc đếm đã thống nhất.
- **Bước thực hiện:** Mở trang hồ sơ, nhập chuỗi 30 ký tự, lưu thay đổi và tải lại hồ sơ.
- **Kết quả mong đợi:** Hệ thống chấp nhận cập nhật; tên được lưu đầy đủ; khi tải lại, giá trị không bị cắt hoặc thay đổi ngoài quy tắc chuẩn hóa.

Để kiểm tra giới hạn trên, chỉ nhìn thấy thông báo “lưu thành công” là chưa đủ. Cần xác minh dữ liệu được lưu và hiển thị đúng, đặc biệt khi giao diện và cơ sở dữ liệu có giới hạn độ dài khác nhau.

## 4. Kiểm thử biên của số phần tử

Số phần tử thường xuất hiện trong giỏ hàng, danh sách người tham gia, lựa chọn biểu mẫu, kết quả tìm kiếm, bản ghi mỗi trang, tệp đính kèm hoặc mục trong một request.

Giả sử một đơn hàng cho phép từ 1 đến 5 sản phẩm khác nhau. Các trường hợp cơ bản:

| Test case | Số phần tử | Mục tiêu |
|---|---:|---|
| TC-COUNT-01 | 0 | Kiểm tra danh sách rỗng |
| TC-COUNT-02 | 1 | Kiểm tra số lượng tối thiểu |
| TC-COUNT-03 | 2 | Kiểm tra bên trong miền hợp lệ |
| TC-COUNT-04 | 4 | Kiểm tra gần giới hạn trên |
| TC-COUNT-05 | 5 | Kiểm tra số lượng tối đa |
| TC-COUNT-06 | 6 | Kiểm tra vượt giới hạn |

Kết quả mong đợi phải nêu rõ hệ thống từ chối toàn bộ thao tác, giữ lại các phần tử đã có hay cho phép một phần. Không được suy đoán hành vi khi request chứa nhiều phần tử hơn giới hạn.

### 4.1. Phân biệt số phần tử với giá trị của phần tử

Một danh sách có thể có số phần tử hợp lệ nhưng chứa một phần tử không hợp lệ. Ví dụ, đơn hàng có đúng 5 sản phẩm nhưng một mã sản phẩm không tồn tại. Đây là hai mục tiêu kiểm thử khác nhau:

- Số lượng phần tử trong danh sách.
- Tính hợp lệ của từng phần tử.

Cần thiết kế test riêng nếu quy tắc của hai khía cạnh khác nhau. Ngoài ra, hãy xác định hệ thống có cho phép phần tử trùng lặp hay không. Năm phần tử trong một mảng có thể chỉ đại diện cho ba sản phẩm khác nhau nếu có mã bị lặp; giới hạn có thể áp dụng cho tổng số dòng hoặc số sản phẩm duy nhất.

### 4.2. Biên của phân trang

Phân trang thường có giới hạn kích thước trang (page size), ví dụ từ 1 đến 100 bản ghi. Các giá trị cần xem xét:

- Page size bằng 0.
- Page size bằng 1.
- Page size bằng 2.
- Page size bằng 99.
- Page size bằng 100.
- Page size bằng 101.

Ngoài page size, cần kiểm tra số bản ghi thực tế ở trang cuối:

- Tổng số bản ghi ít hơn kích thước trang.
- Tổng số bản ghi bằng đúng kích thước trang.
- Tổng số bản ghi nhiều hơn kích thước trang một bản ghi.
- Trang cuối chỉ còn một bản ghi.
- Yêu cầu trang nằm sau trang cuối.

Ví dụ, nếu có 201 bản ghi và page size bằng 100, trang thứ ba chỉ có một bản ghi. Test case nên xác minh không có bản ghi bị lặp hoặc bỏ sót giữa các trang, và tổng số phần tử trả về không vượt page size.

### 4.3. Danh sách rỗng và danh sách tối đa

Danh sách rỗng cần được phân biệt với trường bị thiếu hoặc null. API có thể hiểu ba trạng thái này khác nhau:

- Không gửi thuộc tính danh sách.
- Gửi danh sách rỗng.
- Gửi thuộc tính có giá trị null.

Nếu danh sách là bắt buộc, ba trường hợp có thể đều bị từ chối nhưng thông báo và mã lỗi vẫn có thể khác nhau. Nếu API dùng cập nhật từng phần, trường bị thiếu có thể có nghĩa “không thay đổi”, còn danh sách rỗng có nghĩa “xóa tất cả”. Hãy kiểm tra theo hợp đồng API.

## 5. Kiểm thử biên của dung lượng

Dung lượng (capacity hoặc quota) mô tả lượng tài nguyên tối đa có thể sử dụng. Khác với số phần tử trong một request, dung lượng thường phụ thuộc vào trạng thái hiện tại của hệ thống và có thể thay đổi sau mỗi thao tác.

Ví dụ:

- Lớp học có tối đa 30 học viên.
- Tài khoản có 10 GiB lưu trữ.
- Hàng đợi chỉ nhận tối đa 1.000 thông điệp.
- Một người dùng được phép tạo tối đa 20 dự án.
- Kho hàng có 50 đơn vị sản phẩm.

### 5.1. Biên sức chứa lớp học

Giả sử lớp học có sức chứa 30 học viên và không có danh sách chờ. Trạng thái cần kiểm tra:

| Số học viên hiện có trước đăng ký | Thao tác | Kết quả mong đợi |
|---:|---|---|
| 28 | Đăng ký thêm 1 | Thành công, còn 1 chỗ |
| 29 | Đăng ký thêm 1 | Thành công, đạt sức chứa 30 |
| 30 | Đăng ký thêm 1 | Từ chối, không vượt sức chứa |
| 31 | Dữ liệu ban đầu vượt giới hạn | Xử lý theo quy tắc dữ liệu không hợp lệ |

Cần kiểm tra cả trạng thái sau thao tác: số lượng đăng ký, số chỗ còn lại, trạng thái lớp và thông báo cho học viên. Nếu một thao tác bị từ chối, dữ liệu hiện tại phải được giữ đúng theo quy tắc.

Một phép tính đơn giản có thể dùng:

\[
\text{Chỗ còn lại} = \text{Sức chứa tối đa} - \text{Số chỗ đã sử dụng}
\]

Tuy nhiên, trong hệ thống thực tế, “đã sử dụng” có thể gồm chỗ đã xác nhận, chỗ đang được giữ tạm thời hoặc chỗ chờ thanh toán. Phải xác định rõ loại trạng thái nào chiếm dung lượng và khi nào chỗ được giải phóng.

### 5.2. Kiểm thử quota lưu trữ

Giả sử tài khoản có quota 10 MiB. Nếu đã dùng 9 MiB và tải thêm tệp 1 MiB, tổng dung lượng đạt đúng 10 MiB. Nếu tải thêm 1 byte nữa, hệ thống phải xử lý theo quy tắc vượt quota.

| Dung lượng đã dùng | Dung lượng tải thêm | Tổng sau tải | Kết quả giả định |
|---:|---:|---:|---|
| 9 MiB | 1 MiB | 10 MiB | Chấp nhận |
| 9 MiB | 1 MiB + 1 byte | 10 MiB + 1 byte | Từ chối |
| 10 MiB | 0 byte | 10 MiB | Phụ thuộc quy tắc tệp rỗng |
| 10 MiB | 1 byte | 10 MiB + 1 byte | Từ chối |

Ví dụ này giả định quota bao gồm dữ liệu đã lưu và không có phần dung lượng dự phòng. Nếu hệ thống tính thêm metadata, bản sao, tệp tạm hoặc dữ liệu đã đánh dấu xóa nhưng chưa thu hồi, cần tính các thành phần đó trong test oracle.

### 5.3. Dung lượng thay đổi theo thời gian

Dung lượng không phải lúc nào cũng là một giá trị cố định. Người dùng khác có thể đăng ký chỗ, tạo bản ghi hoặc tải tệp trong khi test đang chạy. Do đó, test case cần nêu trạng thái ban đầu và kiểm soát dữ liệu để có thể tái hiện.

Đối với các thao tác đồng thời ở sát sức chứa, hãy kiểm tra thêm:

- Khi chỉ còn một đơn vị, hai yêu cầu cùng đến thì tối đa một yêu cầu được xác nhận.
- Hai request lặp lại từ cùng một người không làm tăng dung lượng hai lần nếu nghiệp vụ yêu cầu tính duy nhất.
- Request bị từ chối không làm giảm dung lượng còn lại.
- Hủy hoặc xóa tài nguyên giải phóng dung lượng đúng thời điểm.
- Thử lại sau lỗi không tạo bản ghi hoặc trừ quota trùng lặp.

Đây là các kiểm tra đồng thời và tính nhất quán bổ sung cho phân tích biên. Chỉ thử tuần tự từng giá trị không đủ để phát hiện việc vượt sức chứa do tranh chấp tài nguyên.

## 6. Kiểm thử biên của kích thước

Kích thước có thể áp dụng cho tệp, request, thông điệp, ảnh, bản ghi hoặc dữ liệu được lưu. Cần phân biệt kích thước logic với kích thước vật lý sau mã hóa, nén hoặc đóng gói.

### 6.1. Kích thước tệp tải lên

Giả sử hệ thống chấp nhận tệp có kích thước lớn hơn 0 byte và không vượt 10 MiB. Khi đó:

\[
1 \leq \text{fileSizeBytes} \leq 10 \times 1024 \times 1024
\]

Các giá trị kiểm thử:

| Test case | Kích thước | Kết quả mong đợi |
|---|---:|---|
| TC-SIZE-01 | 0 byte | Từ chối nếu tệp rỗng không được phép |
| TC-SIZE-02 | 1 byte | Chấp nhận nếu nội dung và định dạng hợp lệ |
| TC-SIZE-03 | 2 byte | Chấp nhận nếu nội dung và định dạng hợp lệ |
| TC-SIZE-04 | 10 MiB - 1 byte | Chấp nhận |
| TC-SIZE-05 | Đúng 10 MiB | Chấp nhận |
| TC-SIZE-06 | 10 MiB + 1 byte | Từ chối |

Đơn vị phải được viết rõ. MB thường biểu thị \(1.000.000\) byte, còn MiB biểu thị \(1.048.576\) byte. Nếu đặc tả ghi “10 MB” nhưng hệ thống dùng MiB hoặc ngược lại, giới hạn thực tế có thể khác nhau. Không nên dùng các từ MB, MiB và byte thay thế cho nhau.

### 6.2. Kích thước request và thông điệp

Một API có thể giới hạn tổng kích thước request body, trong khi từng trường trong body có giới hạn riêng. Cần kiểm tra cả hai cấp:

- Một trường có kích thước tối đa.
- Tổng body có kích thước tối đa.
- Header hoặc metadata có giới hạn riêng.
- Nội dung sau giải mã hoặc giải nén có thể lớn hơn dữ liệu truyền.
- Proxy, gateway và dịch vụ đích có thể có giới hạn khác nhau.

Ví dụ, mỗi mô tả sản phẩm được phép tối đa 2 KiB nhưng request có thể chứa 100 mô tả. Một request có thể vượt giới hạn tổng dù từng mô tả đều hợp lệ. Test case cần xác định thành phần nào chịu trách nhiệm từ chối và phản hồi nào được trả về.

### 6.3. Kích thước ảnh

Ảnh có ít nhất hai loại kích thước cần xem xét:

- Dung lượng tệp tính theo byte.
- Kích thước hình ảnh tính theo chiều rộng và chiều cao pixel.

Giả sử hệ thống cho phép ảnh rộng tối đa 4.000 pixel, cao tối đa 3.000 pixel và tổng số pixel không vượt 12 triệu. Các kiểm tra cần bao gồm:

| Trường hợp | Chiều rộng | Chiều cao | Tổng pixel | Mục tiêu |
|---|---:|---:|---:|---|
| Ảnh nhỏ hợp lệ | 100 | 100 | 10.000 | Kiểm tra dữ liệu thông thường |
| Đúng biên chiều rộng | 4.000 | 1.000 | 4.000.000 | Chấp nhận biên rộng |
| Vượt biên chiều rộng | 4.001 | 1.000 | 4.001.000 | Từ chối |
| Đúng biên chiều cao | 1.000 | 3.000 | 3.000.000 | Chấp nhận biên cao |
| Vượt biên chiều cao | 1.000 | 3.001 | 3.001.000 | Từ chối |
| Vượt tổng pixel | 4.000 | 3.001 | 12.004.000 | Từ chối vì tổng pixel |

Ví dụ này giả định các giới hạn đều bao gồm biên. Trong thực tế, cần kiểm tra cả trường hợp chiều rộng và chiều cao cùng ở sát giới hạn, cũng như tổng pixel vượt giới hạn dù từng chiều riêng lẻ vẫn hợp lệ. Điều này giúp phát hiện lỗi chỉ kiểm tra từng chiều mà quên điều kiện tổng.

### 6.4. Kích thước sau biến đổi

Tệp hoặc thông điệp có thể được nén, mã hóa Base64, chuyển đổi định dạng hoặc thêm metadata. Kích thước trước và sau biến đổi có thể khác nhau.

Cần xác định chính xác giới hạn áp dụng cho:

- Dữ liệu gốc do người dùng tải lên.
- Dữ liệu truyền qua mạng.
- Dữ liệu sau giải mã hoặc giải nén.
- Dữ liệu thực tế được lưu trữ.
- Dữ liệu tạm thời trong quá trình xử lý.

Nếu giới hạn được áp dụng sau giải nén, một tệp nén nhỏ có thể tạo ra dữ liệu rất lớn. Test case nên kiểm tra theo quy tắc đã thống nhất và bảo đảm hệ thống xử lý an toàn khi dữ liệu mở rộng vượt ngưỡng.

## 7. Kết hợp nhiều biên trong cùng một chức năng

Một request có thể có nhiều giới hạn cùng lúc. Ví dụ, API tạo dự án quy định:

- Tên dự án dài từ 3 đến 50 ký tự.
- Mỗi dự án có từ 1 đến 20 thành viên.
- Mỗi tệp đính kèm không vượt 5 MiB.
- Tổng dung lượng tệp đính kèm không vượt 20 MiB.

Nếu kiểm tra mọi tổ hợp biên, số lượng test case có thể tăng nhanh. Hãy xác định những giới hạn độc lập và những giới hạn có quan hệ với nhau.

Một tập test có chủ đích có thể gồm:

| Test case | Tên dự án | Số thành viên | Mỗi tệp | Tổng tệp | Mục tiêu |
|---|---:|---:|---:|---:|---|
| TC-PROJ-01 | 3 ký tự | 1 | Không có | 0 | Các biên dưới hợp lệ |
| TC-PROJ-02 | 2 ký tự | 1 | Không có | 0 | Vượt biên dưới của tên |
| TC-PROJ-03 | 50 ký tự | 20 | 5 MiB | 20 MiB | Các giới hạn trên hợp lệ |
| TC-PROJ-04 | 51 ký tự | 1 | Không có | 0 | Vượt biên trên của tên |
| TC-PROJ-05 | 10 ký tự | 21 | Không có | 0 | Vượt giới hạn thành viên |
| TC-PROJ-06 | 10 ký tự | 5 | 5 MiB + 1 byte | 5 MiB + 1 byte | Vượt giới hạn từng tệp |
| TC-PROJ-07 | 10 ký tự | 5 | Mỗi tệp hợp lệ | 20 MiB + 1 byte | Vượt giới hạn tổng |

TC-PROJ-03 chỉ là tổ hợp biên hợp lệ nếu quy tắc cho phép đồng thời tất cả giới hạn trên và các tệp có thể đạt tổng dung lượng đúng 20 MiB. Cần chuẩn bị dữ liệu thực tế đáp ứng điều kiện này. Nếu tổng dung lượng được tính theo cách khác, phải điều chỉnh dữ liệu và kỳ vọng.

Khi các điều kiện có thể tương tác, hãy dùng bảng quyết định để xác định tổ hợp cần kiểm tra. Khi có nhiều thuộc tính độc lập, kỹ thuật kết hợp cặp có thể giảm số lượng tổ hợp, nhưng không thay thế việc kiểm tra từng biên quan trọng và các tổ hợp có rủi ro cao.

## 8. Thiết kế test case cho giá trị biên

Một test case biên cần nêu đủ thông tin để người khác tạo đúng dữ liệu và xác minh chính xác kết quả.

Các trường nên có:

| Thành phần | Nội dung |
|---|---|
| Test case ID | Mã duy nhất |
| Requirement ID | Yêu cầu hoặc quy tắc giới hạn nguồn |
| Đối tượng kiểm tra | Trường, danh sách, quota, tệp hoặc tài nguyên |
| Biên được kiểm tra | Giới hạn dưới, giới hạn trên hoặc sức chứa |
| Đơn vị và độ phân giải | Ký tự, byte, phần tử, MiB, pixel, mili giây... |
| Giá trị đầu vào | Giá trị cụ thể ngay dưới, tại hoặc ngay trên biên |
| Tiền điều kiện | Dữ liệu hiện có, trạng thái và quyền cần thiết |
| Bước thực hiện | Thao tác để gửi hoặc tạo giá trị |
| Kết quả mong đợi | Chấp nhận, từ chối, trạng thái, dữ liệu và tác động |
| Bằng chứng | Phản hồi, bản ghi, log hoặc giá trị quan sát |
| Liên kết lớp | ID lớp tương đương liên quan nếu có |

Ví dụ:

**TC-UPLOAD-06 — Từ chối tệp lớn hơn giới hạn 10 MiB một byte**

- **Yêu cầu liên quan:** Tệp tải lên có kích thước tối đa 10 MiB, bao gồm đúng 10 MiB.
- **Tiền điều kiện:** Người dùng có quyền tải tệp; quota còn đủ; định dạng và nội dung tệp hợp lệ.
- **Dữ liệu:** Tệp có kích thước chính xác 10 MiB + 1 byte.
- **Bước thực hiện:** Mở chức năng tải tệp, chọn tệp kiểm thử và gửi yêu cầu.
- **Kết quả mong đợi:** Hệ thống từ chối do vượt giới hạn kích thước; không tạo tệp hoàn chỉnh; quota không bị trừ; phản hồi nêu đúng nguyên nhân theo hợp đồng giao diện hoặc API.
- **Bằng chứng:** Kích thước tệp nguồn, phản hồi API hoặc giao diện, và trạng thái dữ liệu sau thao tác.

Khi test case bị từ chối, cần xác minh không có tác động phụ không mong muốn. Ví dụ, một phần tệp có thể đã được ghi vào kho lưu trữ hoặc quota có thể đã bị trừ trước khi hệ thống phát hiện vượt giới hạn.

## 9. Quy trình thực hành kiểm thử biên

Có thể áp dụng quy trình sau:

1. **Đọc quy tắc nguồn:** xác định trường hoặc tài nguyên bị giới hạn và người sở hữu quy tắc.
2. **Xác nhận biên:** ghi rõ giới hạn dưới, giới hạn trên và việc có bao gồm biên hay không.
3. **Xác nhận đơn vị:** xác định cách đếm, cách chuyển đổi và độ phân giải.
4. **Xác định trạng thái ban đầu:** đặc biệt với quota, sức chứa, số phần tử hiện có hoặc dữ liệu đã lưu.
5. **Tạo dữ liệu sát biên:** chuẩn bị giá trị ngay dưới, đúng tại và ngay trên mỗi biên quan trọng.
6. **Kiểm tra các trường hợp bên trong:** chọn ít nhất một giá trị đại diện nằm trong miền hợp lệ.
7. **Kiểm tra tương tác:** xem xét nhiều giới hạn cùng áp dụng, xử lý đồng thời và các bước biến đổi dữ liệu.
8. **Thực thi và xác minh:** kiểm tra phản hồi, dữ liệu lưu, trạng thái tài nguyên và tác động phụ.
9. **Truy vết và cập nhật:** liên kết test case với yêu cầu, lớp tương đương và lỗi phát hiện; cập nhật khi giới hạn thay đổi.

### 9.1. Checklist trước khi chạy test

- Đã xác định chính xác giới hạn và quy tắc bao gồm biên chưa?
- Đơn vị đo và độ phân giải đã rõ chưa?
- Dữ liệu ngay dưới, tại và ngay trên biên có thể tạo được không?
- Trạng thái ban đầu có được kiểm soát và tái hiện không?
- Đã phân biệt giá trị rỗng, thiếu, null và giá trị bằng 0 khi cần chưa?
- Đã kiểm tra cả dữ liệu sau chuẩn hóa, mã hóa hoặc biến đổi chưa?
- Đã xác minh phản hồi và trạng thái dữ liệu sau khi từ chối chưa?
- Đã xem xét các giới hạn tổng hợp và thao tác đồng thời chưa?
- Test case có ID và liên kết đến yêu cầu nguồn chưa?

## 10. Những sai sót thường gặp

**Chỉ thử giá trị bên trong miền:** Một giá trị bình thường có thể được chấp nhận nhưng không phát hiện lỗi ở giới hạn. Hãy thêm giá trị ngay dưới, tại và ngay trên biên.

**Không xác định biên có bao gồm hay không:** Câu “tối đa 10” và “nhỏ hơn 10” có hành vi khác nhau tại đúng 10. Hãy làm rõ trước khi xác định Pass/Fail.

**Nhầm đơn vị:** 10 MB và 10 MiB không bằng nhau; số ký tự hiển thị và số byte cũng không giống nhau. Hãy ghi rõ đơn vị và phép chuyển đổi.

**Chỉ kiểm tra kích thước từng phần tử:** Một request có thể chứa nhiều phần tử hợp lệ nhưng tổng kích thước vượt giới hạn. Hãy kiểm tra cả giới hạn đơn lẻ và giới hạn tổng.

**Bỏ qua trạng thái tài nguyên ban đầu:** Kiểm tra quota mà không biết dung lượng đã sử dụng sẽ tạo ra kết quả không thể tái hiện. Hãy chuẩn bị dữ liệu và trạng thái ban đầu có kiểm soát.

**Không kiểm tra tác động khi bị từ chối:** Hệ thống có thể trả lỗi nhưng vẫn lưu một phần dữ liệu hoặc trừ quota. Hãy xác minh trạng thái sau thao tác.

**Bỏ qua thao tác đồng thời:** Hai request cùng sử dụng phần dung lượng cuối cùng có thể làm vượt sức chứa. Hãy bổ sung kiểm thử đồng thời khi tài nguyên được chia sẻ.

**Tạo quá nhiều tổ hợp không có mục tiêu:** Kiểm tra mọi kết hợp có thể tốn thời gian mà không tăng nhiều giá trị. Hãy chọn tổ hợp dựa trên tương tác nghiệp vụ và rủi ro, đồng thời bảo đảm mỗi biên quan trọng có bằng chứng kiểm tra.

**Không cập nhật test khi giới hạn thay đổi:** Một thay đổi nhỏ từ 10 MiB lên 15 MiB có thể làm dữ liệu kiểm thử, kết quả mong đợi và mức bao phủ cũ không còn đúng. Hãy rà soát các test case liên kết với quy tắc đó.

## Kết luận

Kiểm thử biên của độ dài, số phần tử, dung lượng và kích thước giúp phát hiện lỗi tại những điểm mà hệ thống chuyển từ chấp nhận sang từ chối hoặc thay đổi cách xử lý. Người kiểm thử cần xác định rõ giới hạn, đơn vị, độ phân giải, cách tính và trạng thái ban đầu; tạo dữ liệu ngay dưới, tại và ngay trên biên; kiểm tra cả tác động sau thao tác và các trường hợp nhiều giới hạn tương tác. Khi test case được liên kết với yêu cầu và có dữ liệu tái hiện được, nhóm có thể đánh giá chính xác hành vi của hệ thống ở những giới hạn quan trọng.
