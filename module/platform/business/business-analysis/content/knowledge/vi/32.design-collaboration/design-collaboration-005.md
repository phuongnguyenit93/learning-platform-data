# Đặc tả trường nhập, thông báo lỗi và quyền thao tác trên màn hình

Một bản thiết kế có ô số tiền, vùng chứng từ và nút “Duyệt” chưa cho người phát triển biết ô nhận giá trị nào, khi nào báo lỗi hoặc ai được thực hiện hành động. Nếu các chi tiết này được suy đoán riêng ở giao diện, API và kiểm thử, hệ thống có thể hiển thị hợp lý nhưng xử lý sai nghiệp vụ.

BA cần nối ba lớp: **dữ liệu được phép nhập, phản hồi khi chưa thể tiếp tục và điều kiện được thực hiện thao tác**. Đặc tả màn hình không chỉ mô tả hình thức. Nó cần giúp thiết kế trải nghiệm, thực thi nghiệp vụ và kiểm chứng sử dụng cùng một nghĩa.

Bài dùng các trường, thông điệp và ma trận giả lập. Câu chữ thông báo là phương án để trao đổi, chưa phải nội dung giao diện đã được chấp thuận. Những quyền hoặc chính sách chưa có căn cứ sẽ được ghi là cần xác nhận.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Tách giá trị nghiệp vụ, định dạng người dùng nhập và cách hiển thị.
- Mô tả trường dữ liệu theo nghĩa, nguồn, điều kiện và trạng thái.
- Giữ đúng thứ tự kiểm tra và phân biệt lỗi nhập, kết quả nghiệp vụ, lỗi quyền, lỗi kỹ thuật.
- Viết thông điệp cho biết điều gì chưa đạt và hành động tiếp theo phù hợp.
- Đặc tả quyền theo hành động, đối tượng, phạm vi và điều kiện trạng thái.
- Phân biệt ẩn, vô hiệu hóa, chỉ đọc với việc thực thi quyền ở phía xử lý.
- Liên kết màn hình với quy tắc, API, dữ liệu, tiêu chí nghiệm thu và phép đo.

## 2. Từ nhu cầu đến đặc tả màn hình

### 2.1. Xác định màn hình phục vụ công việc nào

Trước khi liệt kê trường, làm rõ:

- Ai dùng màn hình và để hoàn thành việc gì?
- Đối tượng nào được tạo, xem hoặc thay đổi?
- Điểm bắt đầu và kết quả của tác vụ là gì?
- Quy tắc và dữ kiện nào là căn cứ?
- Hành động nào chỉ tính kết quả, hành động nào thay đổi dữ liệu hoặc luồng?
- Những câu hỏi về quyền, trạng thái và trách nhiệm còn thiếu?

Một trang “phiếu chi phí” có thể dùng cho tạo phiếu, bổ sung, xem tiến độ hoặc xử lý phê duyệt. Không được suy mọi vai trò có quyền giống nhau chỉ vì mở cùng một màn hình.

### 2.2. Phân biệt bốn loại thông tin

| Loại | Ví dụ giả lập | Cách đặc tả |
|---|---|---|
| Người dùng nhập | Số tiền | Miền giá trị, định dạng, điều kiện nhập/sửa |
| Chọn từ dữ liệu nguồn | Một lựa chọn nếu nghiệp vụ thực tế có yêu cầu | Nguồn, phạm vi, cách xử lý khi không có dữ liệu |
| Hệ thống tính | Cấp phù hợp theo quy tắc | Điều kiện tính, đầu vào, nghĩa kết quả |
| Thông tin quan sát | Cấp giao thực tế, tình trạng xử lý | Nguồn bằng chứng và thời điểm |

Bài không mặc định người nộp được tự chọn cấp duyệt hay tự xác nhận đầy đủ chứng từ. Đây là các câu hỏi cần nguồn nếu thiết kế muốn cho phép.

### 2.3. Một bản mẫu không thay đặc tả

Hình chụp hoặc prototype có thể cho biết vị trí và cách tương tác dự kiến. Nó chưa đủ mô tả:

- Miền dữ liệu và trường hợp biên.
- Quy tắc giữa các trường.
- Trạng thái chưa xác minh hoặc dữ liệu đến muộn.
- Quyền ở mức đối tượng và hành động.
- Phản hồi khi API không nhận hoặc kết quả chưa chắc chắn.
- Sự khác nhau giữa đã chọn cấp, đã giao và đã duyệt.

Đặc tả nên liên kết với bản mẫu và các mã quy tắc thay vì chép logic nhiều lần rồi sửa độc lập.

## 3. Đặc tả một trường nhập

### 3.1. Bộ thông tin thực hành

| Nhóm | Nội dung cần xác định |
|---|---|
| Nhận diện | Mã trường, nhãn hiển thị, mục đích |
| Nghĩa nghiệp vụ | Dữ kiện biểu thị điều gì và dùng cho quyết định nào |
| Nguồn | Người nhập, hệ thống tính hay lấy từ nguồn khác |
| Miền giá trị | Kiểu, đơn vị, giá trị hợp lệ và ranh giới đã có căn cứ |
| Nhập/hiển thị | Định dạng được nhận, cách phân tích, cách trình bày |
| Bắt buộc | Bắt buộc khi nào và cho hành động nào |
| Giá trị ban đầu | Có hay không, nguồn và ý nghĩa |
| Phụ thuộc | Điều kiện giữa trường này với trường/trạng thái khác |
| Quyền | Ai được xem, nhập hoặc sửa trong điều kiện nào |
| Kiểm tra | Thời điểm, thứ tự, phản hồi và nơi xử lý |
| Sau lỗi | Giữ dữ liệu, vị trí phản hồi và khả năng sửa theo quyền |
| Liên kết | Quy tắc, dữ liệu/API và ca kiểm chứng |

Không phải mọi mục đã có câu trả lời. Ghi rõ phần chưa xác nhận và tác động. Một cột được điền bằng suy đoán không làm đặc tả đầy đủ hơn.

### 3.2. Giá trị, chuỗi nhập và cách hiển thị là ba thứ

Với số tiền:

- **Giá trị nghiệp vụ:** số tiền VND dùng để kiểm tra và chọn cấp.
- **Chuỗi người dùng nhập:** có thể chứa ký tự phân cách, khoảng trắng hoặc ký hiệu tùy định dạng được chọn.
- **Cách hiển thị:** có thể trình bày để dễ đọc sau khi đã có giá trị.

Dữ kiện “số nguyên dương” không tự quyết định chấp nhận những chuỗi nào. Ví dụ một chuỗi có dấu chấm có thể bị đọc khác nhau giữa định dạng. Nhóm phải thống nhất cách nhập, phân tích và hiển thị; không để trình duyệt và API tự hiểu theo hai cách.

Khi dùng ví dụ số thập phân trong bài, đang nói **giá trị số sau khi đã được xác định**, không khẳng định một chuỗi dấu phẩy/dấu chấm cụ thể luôn được nhận.

### 3.3. Không tự sửa giá trị nghiệp vụ âm thầm

Nếu tiền phải là số nguyên dương, không tự làm tròn một giá trị không nguyên hoặc đổi 0 thành 1 để cho qua. Đó là thay đổi dữ kiện, không chỉ định dạng.

Nếu thiết kế hỗ trợ chuẩn hóa chuỗi, cần phân biệt thao tác giữ nguyên nghĩa với thao tác đổi giá trị. Cách phản hồi và xác nhận phải theo yêu cầu đã được làm rõ; bài không cho chính sách tự điều chỉnh.

### 3.4. Bắt buộc theo hành động

Một trường có thể được phép chưa nhập khi đang soạn, nhưng phải có khi gửi hoặc khi đưa quyết định. Dữ kiện bài học chỉ xác định điều kiện số tiền và chứng từ cho xử lý nghiệp vụ, không cung cấp chính sách lưu nháp.

Vì thế không tự kết luận “có thể lưu nháp mọi dữ liệu” hay “mọi trường phải bắt buộc ngay khi mở”. Cần xác định hành động đang xét và điều kiện tương ứng.

### 3.5. Giá trị mặc định phải có nghĩa

Mặc định 0 cho trường chưa nhập có thể làm mất phân biệt giữa thiếu dữ liệu và giá trị người dùng thực sự nhập. Mặc định “đầy đủ” cho chứng từ chưa được kiểm tra còn có thể khiến chọn cấp sai điều kiện.

Nếu có mặc định, cần nguồn và lý do. Không điền mặc định chỉ để giảm trường trống hoặc giúp bản mẫu đi qua luồng thuận lợi.

## 4. Kiểm tra dữ liệu theo thứ tự có ý nghĩa

### 4.1. Phân biệt kiểm tra nhập với quyết định nghiệp vụ

| Lớp | Ví dụ | Kết quả |
|---|---|---|
| Đọc định dạng | Có phân tích được chuỗi thành số tiền theo định dạng đã thống nhất không? | Giá trị xác định hoặc lỗi định dạng |
| Miền giá trị | Giá trị có là số nguyên dương không? | Đạt/chưa đạt điều kiện tiền |
| Điều kiện liên trường | Tiền đạt nhưng chứng từ thiếu | Trả bổ sung trước chọn cấp |
| Quyết định | Phiếu đủ điều kiện thuộc ngưỡng nào? | Cấp phù hợp |
| Thực hiện hành động | Tạo phân công hoặc phê duyệt theo quyền | Kết quả thực tế, cần bằng chứng |

Kiểm tra quyền truy cập/hành động cũng phải được thực thi phù hợp. Câu “kiểm tra tiền trước tiên” trong dữ kiện nghiệp vụ nói về thứ tự xét tiền, chứng từ và cấp; nó không có nghĩa bỏ qua kiểm soát quyền của người yêu cầu.

### 4.2. Giao diện và phía xử lý phải cùng nghĩa

Giao diện có thể hỗ trợ sớm để người dùng sửa dễ hơn. Phía xử lý vẫn phải kiểm tra điều kiện áp dụng, vì dữ liệu có thể đến qua kênh khác hoặc trạng thái đã thay đổi sau khi màn hình mở.

Không nên định nghĩa hai bộ quy tắc độc lập: một bộ “cho UI” và một bộ “cho backend” với ranh giới khác nhau. Các bên cần chung nguồn và mã quy tắc, cùng ca biên, đồng thời có trách nhiệm thực thi phù hợp.

### 4.3. Thời điểm hiển thị phản hồi

Có thể phản hồi khi rời trường, khi gửi hoặc khi nhận kết quả xử lý, tùy mục đích. Đặc tả phải nói rõ để tránh:

- Báo lỗi khi người dùng mới bắt đầu nhập.
- Chỉ đổi màu mà không có nội dung.
- Hiển thị lỗi cũ sau khi điều kiện đã được sửa.
- Thông báo thành công trước khi có bằng chứng thực hiện.
- Tiếp tục chọn cấp vì một kiểm tra trước đó đã qua trong khi dữ kiện hiện tại đã đổi.

Cách chọn cần được thẩm định với công việc người dùng. Bài không đặt một cách duy nhất cho mọi biểu mẫu.

## 5. Đặc tả thông báo lỗi và phản hồi nghiệp vụ

### 5.1. Không phải mọi phản hồi đều là lỗi nhập

| Nhóm phản hồi | Tình huống giả lập | Điều người dùng cần biết |
|---|---|---|
| Thiếu hoặc sai đầu vào | Tiền chưa có hoặc không đạt miền giá trị cho hành động đang xét | Trường nào chưa đạt và cách sửa trong phạm vi đã biết |
| Kết quả nghiệp vụ | Tiền hợp lệ nhưng thiếu chứng từ | Phiếu cần bổ sung, chưa chọn cấp |
| Không được thực hiện | Người yêu cầu không đủ quyền hoặc điều kiện thao tác | Hành động không được thực hiện và bước tiếp theo phù hợp |
| Dữ liệu/trạng thái đã đổi | Phiếu được cập nhật sau khi màn hình mở | Cần xem trạng thái hiện tại trước khi tiếp tục |
| Lỗi kỹ thuật hoặc kết quả chưa chắc | Gửi yêu cầu nhưng chưa xác minh được kết quả | Không khẳng định thành công hoặc thất bại nghiệp vụ khi chưa có bằng chứng |
| Thành công đã xác minh | Hành động thực tế đã hoàn tất theo phạm vi | Điều gì đã xảy ra và trạng thái nào hiện có |

“Phiếu cần bổ sung” là kết quả có thể đúng theo quy trình, không nên tự diễn giải thành hệ thống hỏng. Ngược lại, lỗi kết nối không có nghĩa hồ sơ đã bị từ chối.

### 5.2. Một bản ghi thông báo cần những gì?

- Điều kiện kích hoạt và mã quy tắc liên quan.
- Hành động đang được xét.
- Nội dung người dùng nhìn thấy.
- Trường hoặc vùng liên quan.
- Cách tiếp tục trong phạm vi quyền.
- Dữ liệu/trạng thái nào đã hoặc chưa thay đổi.
- Cách xử lý thông báo cũ sau khi sửa.
- Phân biệt nội dung cho người dùng với dữ kiện chẩn đoán kỹ thuật.

Không cần đưa tên bảng cơ sở dữ liệu, stack trace hoặc mã nội bộ khó hiểu vào thông báo sản phẩm. Nếu cần mã tham chiếu hỗ trợ, phải có mục đích và cơ chế sử dụng thực tế.

### 5.3. Câu chữ cần chỉ đúng vấn đề

| Câu chưa đủ rõ | Phương án câu chữ để thẩm định |
|---|---|
| “Không hợp lệ” | “Số tiền phải là số nguyên dương.” |
| “Sai dữ liệu” | Nêu trường và điều kiện cụ thể đã được xác định |
| “Duyệt lỗi” | Phân biệt chưa đủ dữ kiện, không đủ quyền hay lỗi xử lý |
| “Đã xử lý” | Nêu rõ đã chọn cấp, đã giao hay đã phê duyệt |
| “Có lỗi, thử lại” khi chưa biết kết quả | Nêu chưa xác minh kết quả và hướng kiểm tra được thiết kế phù hợp |

Các câu bên phải là đề xuất giảng dạy. Cách hiển thị, ngôn ngữ và bước tiếp theo thực tế cần được xác nhận; không phải cứ sao chép một câu là đủ đặc tả.

### 5.4. Lỗi phải được nhận biết bằng nội dung

W3C giải thích rằng lỗi đầu vào được phát hiện tự động cần xác định mục bị lỗi và mô tả lỗi bằng văn bản. Chỉ tô đỏ một ô hoặc hiện lại biểu mẫu mà không nói vấn đề chưa giúp người dùng biết điều gì cần sửa. [W3C — Understanding Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html)

Đặc tả nên thể hiện quan hệ giữa phản hồi và trường/tác vụ, đồng thời được kiểm chứng với cách điều hướng và công nghệ hỗ trợ phù hợp. Một thông báo chung cuối trang có thể không đủ ngữ cảnh nếu người dùng không biết nó thuộc trường nào.

W3C cũng nhấn mạnh nhãn hoặc hướng dẫn giúp người dùng biết loại thông tin cần nhập. Vì vậy, hướng dẫn “số nguyên dương, đơn vị đồng” nên được xem xét trước khi xảy ra lỗi, thay vì chỉ xuất hiện sau khi gửi. [W3C — Understanding Labels or Instructions](https://www.w3.org/WAI/WCAG22/Understanding/labels-or-instructions.html)

Các nguồn này hướng dẫn thiết kế; bài không kết luận một màn hình cụ thể đã đáp ứng toàn bộ WCAG chỉ từ hai nội dung trên.

### 5.5. Sau lỗi, người dùng còn làm được gì?

Cần làm rõ:

- Có giữ các giá trị hợp lệ khác không?
- Trường có thể sửa bởi người dùng hiện tại không?
- Nếu không có quyền sửa, họ nhận hướng dẫn nào?
- Có cần làm mới dữ kiện hoặc nguồn lựa chọn không?
- Hành động vừa yêu cầu có để lại thay đổi nào không?
- Khi mất phản hồi, làm sao kiểm tra kết quả trước khi gửi lại?

Không mặc định luôn xóa toàn bộ dữ liệu hoặc luôn giữ mọi dữ liệu. Cần xét mục đích, quyền và cơ chế thực tế. Một thông báo “sửa số tiền” sẽ vô ích nếu màn hình hiện tại chỉ đọc mà không có đường xử lý phù hợp.

## 6. Quyền thao tác: từ vai trò đến hành động thực tế

### 6.1. Đăng nhập không đồng nghĩa được làm mọi việc

Quyền cần được diễn đạt theo một tổ hợp:

**Chủ thể → hành động → đối tượng → phạm vi → điều kiện → kết quả cho phép hoặc không cho phép.**

Ví dụ câu hỏi:

- Ai được xem phiếu nào?
- Ai được sửa số tiền, trong trạng thái nào?
- Ai được bổ sung hoặc xác nhận chứng từ?
- Ai được chọn/chuyển cấp, ai được phê duyệt nghiệp vụ?
- Ai được xem dữ liệu hoặc lịch sử cụ thể?
- Khi dữ kiện thay đổi, quyền hoặc điều kiện thao tác có đổi không?

Không đủ để ghi “người dùng: có quyền” nếu chưa biết hành động và phạm vi bản ghi.

### 6.2. Quy tắc phân cấp không phải toàn bộ chính sách truy cập

Dữ kiện cho trưởng bộ phận duyệt dưới 20 triệu và giám đốc từ 20 triệu đối với phiếu đủ điều kiện. Nó chưa xác định:

- Từng người thuộc đơn vị nào và được xem những phiếu nào.
- Có quyền sửa tiền hoặc chứng từ hay không.
- Cơ chế phân công người nhận cụ thể.
- Đại diện, ủy quyền hoặc xử lý vắng mặt.
- Quyền của quản trị hệ thống với quyết định nghiệp vụ.
- Cách xử lý sau khi một phiếu đã hoàn tất.

Không tự gán mọi trưởng bộ phận được xem/duyệt mọi phiếu dưới ngưỡng, hoặc mọi quản trị viên được bỏ qua quy tắc. Những nội dung này cần nguồn xác nhận.

### 6.3. Hợp lệ dữ liệu khác được phép thao tác

Một phiếu đủ chứng từ và tiền hợp lệ có thể vẫn không thuộc phạm vi người đang mở. Một người có vai trò đúng có thể chưa được phép thực hiện hành động trong trạng thái hiện tại.

Cần kiểm tra hai loại điều kiện:

- **Điều kiện nghiệp vụ của hồ sơ:** tiền, chứng từ, luồng và kết quả.
- **Điều kiện quyền của yêu cầu thao tác:** người, hành động, đối tượng, phạm vi và trạng thái.

Kết quả phải đúng cả hai. Không suy dữ liệu hợp lệ là mọi người đều được gửi, sửa hoặc phê duyệt.

### 6.4. Ma trận quyền phải có nguồn

Mẫu để thu thập, chưa phải chính sách:

| Hành động | Chủ thể/phạm vi cần xác nhận | Điều kiện trạng thái/dữ liệu | Nguồn quyết định |
|---|---|---|---|
| Xem phiếu | Chưa có trong dữ kiện | Cần làm rõ phạm vi và dữ liệu được xem | Cần xác nhận |
| Sửa số tiền | Chưa có | Cần làm rõ khi nào được sửa và tác động định tuyến | Cần xác nhận |
| Bổ sung chứng từ | Chưa có chi tiết | Cần xác nhận ai bổ sung và nguồn đầy đủ | Cần xác nhận |
| Xác nhận chứng từ đầy đủ | Chưa có | Không được suy từ có một tệp | Cần xác nhận |
| Chọn cấp | Nơi thực hiện cần làm rõ | Chỉ sau tiền hợp lệ và chứng từ đủ | Bộ quy tắc được cho |
| Phê duyệt theo cấp | Trưởng bộ phận/giám đốc theo ngưỡng, phạm vi cá nhân còn mở | Phiếu hợp lệ, đủ chứng từ và điều kiện quyền khác cần xác nhận | Bộ quy tắc được cho và nguồn bổ sung |
| Xem lịch sử | Chưa có | Cần làm rõ trường nào, đối tượng nào | Cần xác nhận |

Một bảng chứa “chưa có” có ích nếu nó giúp nhìn thấy khoảng trống. Không dùng nó như cấu hình cấp quyền hoàn chỉnh.

## 7. Thể hiện quyền trên màn hình và thực thi quyền

### 7.1. Các trạng thái giao diện khác nhau

| Trạng thái | Ý nghĩa giao diện cần làm rõ | Chưa tự chứng minh |
|---|---|---|
| Ẩn | Không trình bày một vùng/hành động cho bối cảnh đó | Phía xử lý đã chặn thao tác |
| Vô hiệu hóa | Có thể thấy hành động nhưng hiện chưa dùng được | Người dùng hiểu lý do |
| Chỉ đọc | Có thể xem một giá trị nhưng không sửa qua điều khiển này | API không cho sửa hoặc người dùng được xem mọi dữ liệu |
| Có thể thao tác | Giao diện cho phép gửi yêu cầu | Yêu cầu chắc chắn được chấp nhận tại thời điểm xử lý |
| Đang xử lý | Hệ thống đang nhận/thực hiện tác vụ | Hành động đã thành công nghiệp vụ |

Ẩn hay vô hiệu hóa là lựa chọn trải nghiệm dựa trên nhu cầu và quyền đã xác nhận. Không có một lựa chọn duy nhất cho mọi hành động.

### 7.2. Không dùng trạng thái nút làm kiểm soát cuối

OWASP khuyến nghị kiểm tra quyền đối với mỗi yêu cầu và không dựa vào kiểm soát phía người dùng để cấp/từ chối truy cập. Ẩn nút hoặc đặt trường chỉ đọc hỗ trợ trải nghiệm; phía xử lý vẫn cần xác minh quyền cho đúng hành động và đối tượng. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

Đặc tả BA không nhất thiết chọn công nghệ kiểm tra, nhưng phải mô tả chính sách và kết quả đủ để các bên thực thi, kiểm chứng nhất quán. Không để công cụ hoặc giao diện vô tình quyết định ai có quyền.

### 7.3. Quyền và trạng thái có thể đổi khi màn hình đang mở

Một phiếu có thể đã được người khác cập nhật hoặc quyền người dùng thay đổi trước khi họ bấm nút. Hành động cần được kiểm tra theo dữ kiện hiện tại ở nơi xử lý.

Đặc tả cần làm rõ cách phản hồi và giữ dữ liệu đang nhập khi có xung đột, theo cơ chế được chọn. Bài không đặt mặc định “người lưu sau thắng”, tự ghi đè hoặc tự hợp nhất dữ liệu.

### 7.4. Chỉ dẫn phải phù hợp quyền và thông tin được xem

Nếu không được phép thao tác, phản hồi nên nêu điều người dùng cần biết để tiếp tục trong phạm vi phù hợp. Không trả chi tiết dữ liệu mà họ không được xem chỉ để giải thích vì sao bị chặn.

Đây là yêu cầu liên quan trực tiếp đến quyền màn hình, không thay thế việc xác nhận chính sách hiển thị lỗi của tổ chức.

## 8. Ví dụ chính: đặc tả phiếu chi phí

### 8.1. Dữ kiện nghiệp vụ được cho

Tình huống giả lập:

1. Trước tiên, số tiền phải là **số nguyên dương**.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ:
   - **Dưới 20.000.000 đồng:** trưởng bộ phận duyệt.
   - **Từ 20.000.000 đồng**, bao gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có dữ kiện về danh mục chứng từ, quyền sửa/xem, SLA, mục tiêu, lịch áp dụng hay người có quyền thay quy tắc. Không tự bổ sung các nội dung này như chính sách đã xác nhận.

### 8.2. Phạm vi màn hình minh họa

Phạm vi luyện tập: biểu diễn dữ kiện và kết quả kiểm tra trước khi hoặc khi chọn cấp. Chưa mô tả trọn vòng đời phê duyệt cuối.

Các mã EXP-Fxx/EXP-Exx bên dưới chỉ giúp dẫn chiếu trong bài. Tên trường, nút và thông báo là phương án giảng dạy.

| Thành phần | Đặc tả ở mức dữ kiện đã có | Phần cần làm rõ |
|---|---|---|
| EXP-F01 — Số tiền | Dữ kiện VND phải nguyên dương trước xử lý tiếp | Định dạng nhập, nguồn, quyền sửa, giới hạn kỹ thuật có căn cứ |
| EXP-F02 — Tình trạng chứng từ | Dùng phân biệt thiếu/đầy đủ đã xác nhận | Nguồn, ai được xác nhận, trạng thái chưa xác minh |
| EXP-F03 — Cấp được chọn | Kết quả theo ngưỡng, chỉ khi đủ điều kiện | Cách hiển thị, phân công thực tế và ánh xạ người nhận |
| EXP-F04 — Tình trạng xử lý | Phải có nghĩa riêng, không gộp chọn cấp với duyệt xong | Bộ trạng thái và sự kiện thực tế |
| Vùng phản hồi | Nêu vấn đề/kết quả và bước tiếp theo phù hợp | Câu chữ, vị trí, điều hướng và quyền |
| Hành động gửi kiểm tra/chuyển bước | Chỉ là tên minh họa cho nhiệm vụ | Hành động thật, quyền và thay đổi dữ liệu cần xác nhận |

Nếu có vùng đính kèm, còn cần đặc tả loại tệp, kích thước, số lượng, quyền và quan hệ với danh mục chứng từ dựa trên dữ kiện thực tế. Bài không tự đặt giới hạn hoặc coi có tệp là đủ chứng từ.

### 8.3. Hồ sơ rút gọn cho trường số tiền

**EXP-F01 — giả lập để trao đổi:**

- Nhãn đề xuất: “Số tiền (đồng)”.
- Nghĩa: số tiền VND của phiếu dùng cho kiểm tra và phân cấp.
- Điều kiện nghiệp vụ đã cho: là số nguyên dương.
- Thứ tự: kiểm tra trước chứng từ và chọn cấp.
- Phạm vi dùng: phải có giá trị đạt điều kiện khi xử lý quy tắc tương ứng.
- Khi không đạt: chưa chuyển sang chọn cấp; phản hồi gắn với trường.
- Không tự làm tròn, đổi dấu hoặc thêm giá trị mặc định để cho qua.
- Định dạng nhập/hiển thị: cần chốt, tránh diễn giải dấu phân cách khác nhau.
- Quyền nhập/sửa và chính sách lưu nháp: chưa có dữ kiện.
- Giới hạn số lớn và cách xử lý ngoài khả năng biểu diễn kỹ thuật: cần làm rõ; không tự biến giới hạn kỹ thuật thành hạn mức phê duyệt.

Một ô số hoặc bàn phím số chỉ hỗ trợ nhập. Nó không thay đặc tả miền và kiểm tra phía xử lý.

### 8.4. Hồ sơ rút gọn cho tình trạng chứng từ

EXP-F02 là dữ kiện phục vụ điều kiện, không mặc định là hộp chọn cho người nộp tự đánh dấu.

Cần xác nhận:

- Nguồn nào kết luận đầy đủ.
- Ai hoặc thành phần nào được cập nhật kết luận.
- Danh mục/quy tắc đầy đủ nằm ở đâu.
- Chưa xác minh khác thiếu thế nào.
- Khi chứng từ thay đổi, kết luận cũ còn dùng không.
- Giao diện được phép hiển thị chi tiết nào cho từng người.

Theo nguồn bài học, **tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước chọn cấp**. Nếu chưa biết tình trạng, không tự đặt đầy đủ để đi tiếp. Cách xử lý trường hợp chưa xác minh cần làm rõ nếu thuộc phạm vi.

### 8.5. Ma trận phản hồi theo điều kiện

| Mã minh họa | Điều kiện | Kết quả nghiệp vụ | Câu chữ đề xuất để thẩm định |
|---|---|---|---|
| EXP-E01 | Chưa có giá trị tiền cho hành động cần tiền | Chưa đủ đầu vào để kiểm tra tiếp | “Nhập số tiền là số nguyên dương.” |
| EXP-E02 | Giá trị tiền là 0, âm hoặc không nguyên | Không đạt điều kiện tiền; chưa chọn cấp | “Số tiền phải là số nguyên dương.” |
| EXP-E03 | Tiền đạt, chứng từ thiếu | Trả bổ sung trước chọn cấp | “Phiếu cần bổ sung chứng từ trước khi chọn cấp duyệt.” |
| EXP-R01 | Đủ điều kiện, dưới 20 triệu | Chọn trưởng bộ phận | Hiển thị kết quả với nhãn đúng nghĩa |
| EXP-R02 | Đủ điều kiện, từ 20 triệu | Chọn giám đốc | Hiển thị kết quả với nhãn đúng nghĩa |
| EXP-Q01 | Chưa xác minh được tình trạng chứng từ | Chưa đủ dữ kiện kết luận nhánh trong bài | Cần xác nhận cách xử lý, không tự tạo kết quả |
| EXP-Q02 | Người yêu cầu không đủ quyền theo chính sách thực tế | Không thực hiện hành động bị cấm | Câu chữ cần theo quyền và dữ liệu được phép xem |

EXP-E01 áp dụng cho hành động cần số tiền, không tự cấm mọi hình thức lưu nháp. EXP-Q01/02 là câu hỏi thiết kế, không phải quy tắc mới đã được cung cấp.

### 8.6. Bản mẫu dạng chữ

**Bản mẫu giả lập, chưa phải thiết kế được chấp thuận:**

```text
PHIẾU CHI PHÍ — DỮ KIỆN MÔ PHỎNG

Số tiền (đồng): 20.000.000

Kết quả kiểm tra:
Tiền là số nguyên dương.
Chứng từ: thiếu theo dữ kiện ví dụ.

Bước tiếp theo:
Trả lại để bổ sung.

Cấp duyệt:
Chưa chọn.
```

Dòng “chứng từ” thể hiện dữ kiện của ví dụ, không hàm ý người đang mở được sửa nó. Bản mẫu cần được thẩm định: người dùng có biết việc tiếp theo không, có nhầm “chưa chọn” là lỗi kỹ thuật không, còn cần thông tin gì từ nguồn danh mục?

Khi đổi dữ kiện sang đủ chứng từ, kết quả chọn cấp cho đúng 20 triệu là giám đốc. Nhãn phải cho biết đó là **cấp được chọn**, chưa khẳng định đã giao, đã bắt đầu hoặc đã phê duyệt.

### 8.7. Các ca kiểm chứng có ý nghĩa

| Giá trị/dữ kiện giả lập | Mong đợi ở mức nguồn | Điểm kiểm tra |
|---|---|---|
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận | Ngay dưới ngưỡng |
| 20.000.000 đồng, đủ chứng từ | Giám đốc | Bằng ngưỡng |
| 20.000.001 đồng, đủ chứng từ | Giám đốc | Ngay trên ngưỡng |
| 20 triệu, thiếu chứng từ | Trả bổ sung trước chọn cấp | Không chọn cấp sớm |
| Giá trị số 0 | Không đạt tiền | Không dương |
| Giá trị số −1 | Không đạt tiền | Âm |
| Giá trị số không nguyên 1,5 | Không đạt tiền | Phân biệt dương với nguyên dương |
| Chuỗi chưa phân tích được theo định dạng được chốt | Chưa có giá trị hợp lệ cho quy tắc | Đồng nhất cách đọc UI và xử lý |
| Người không có quyền thao tác | Không thực hiện hành động bị cấm theo chính sách xác nhận | Không chỉ dựa vào nút |

Dòng về định dạng và quyền cần bổ sung dữ kiện thực tế trước khi biến thành ca triển khai đầy đủ. Không dùng bảng này để tự chọn định dạng hoặc cấp quyền.

## 9. Kết nối màn hình với dữ liệu và API

### 9.1. Một hành động có đầu vào và hậu quả

Đặc tả nút nên cho biết:

- Mục đích nghiệp vụ và tên hiển thị.
- Ai được yêu cầu trên đối tượng nào.
- Điều kiện cho phép gửi.
- Dữ liệu được gửi và nghĩa của từng phần.
- Kiểm tra tại nơi xử lý.
- Thành công nghĩa là điều gì đã thay đổi.
- Thất bại/chưa xác định nghĩa là điều gì chưa biết.
- Trạng thái màn hình sau phản hồi.
- Cách xử lý nếu người dùng gửi lại.

Không cần khóa thiết kế vào một HTTP status hoặc công nghệ khi chưa có hợp đồng. Nhưng các bên cần thống nhất kết quả và nghĩa nghiệp vụ để ánh xạ phản hồi đúng.

### 9.2. Tác vụ đang chạy và gửi lặp

Vô hiệu hóa nút khi đang xử lý có thể tránh thao tác vô ý lặp ở màn hình. Nó không tự bảo đảm hệ thống chỉ xử lý nghiệp vụ một lần.

Nếu phản hồi mất, người dùng có thể không biết kết quả. Đặc tả cần câu hỏi về cách kiểm tra, nhận diện yêu cầu và xử lý thử lại; không tự khẳng định “gửi lỗi” đồng nghĩa chưa có giao dịch.

Ca hoàn tiền ở phần sau minh họa rõ khác biệt giữa lần truyền và khoản nghiệp vụ.

### 9.3. Đổi dữ kiện sau khi đã có kết quả

Nếu sửa tiền sau khi đã hiển thị cấp, cần xác định kết quả cũ còn hợp lệ không, việc phân công đã diễn ra chưa và hành động được phép là gì. Không để màn hình giữ kết quả cũ cạnh giá trị mới mà không giải thích.

Cách tính lại, thu hồi hoặc chuyển hồ sơ là quy tắc cần nguồn. Bài không tự cho người dùng quyền sửa sau gửi hay tự định tuyến lại mọi phiếu.

### 9.4. Không lấy thao tác màn hình thay sự kiện nghiệp vụ

Bấm nút có thể chỉ gửi yêu cầu. Mở trang có thể chỉ xem. Thành công kỹ thuật có thể chưa là kết quả cuối của tác vụ.

Để báo cáo đúng, cần ghi nhận sự kiện đúng nghĩa và kết quả thực tế. Không lấy thời điểm nhấn nút làm bắt đầu xử lý của người nhận nếu chưa có căn cứ xác nhận.

## 10. Dữ liệu cần cho thời gian chờ và sai cấp

### 10.1. Tỷ lệ sai cấp lần đầu

Trong bài:

- **Mẫu số:** phiếu tiền nguyên dương, chứng từ đã xác nhận đầy đủ và cấp thực tế giao lần đầu đã xác minh.
- **Tử số:** các phiếu trong mẫu số có cấp giao lần đầu khác cấp đúng theo quy tắc.
- Lỗi đầu vẫn được giữ dù sau đó chuyển đúng.
- Tiền không hợp lệ hoặc thiếu chứng từ nhưng đã chọn cấp là vi phạm điều kiện định tuyến, báo riêng.
- Mẫu số 0 không phải 0% sai.

Giao diện cần phân biệt cấp được tính và cấp giao thực tế; dữ liệu cần đủ để đối soát. Không chỉ lưu tên đang hiển thị rồi coi đó là lịch sử giao đầu.

### 10.2. Thời gian chờ

**Chờ hoàn tất = thời điểm người nhận lần đầu bắt đầu xử lý − thời điểm phân công lần đầu.**

- Có đủ hai mốc xác minh: tính chờ hoàn tất.
- Xác nhận chưa bắt đầu tại mốc chốt, có mốc giao: tuổi chờ đang mở.
- Chưa xác minh tình trạng bắt đầu: chưa xác định; không gán 0, không tự coi đang mở.
- Người nhận sai cấp bắt đầu vẫn là mốc của người nhận đầu tiên, khác với đúng cấp bắt đầu sau chuyển lại.

Ví dụ giả lập: giao đầu 09:00, sai cấp bắt đầu 09:04, giao lại 09:10, đúng cấp bắt đầu 09:18. Chờ người nhận đầu là **4 phút**. Từ giao đầu tới đúng cấp bắt đầu là **18 phút**; từ giao lại tới đúng cấp bắt đầu là **8 phút**. Cần tên và định nghĩa riêng nếu sử dụng các phép đo khác.

Bài chưa có SLA, mục tiêu hoặc kết quả phê duyệt cuối; không suy đạt SLA hay đã duyệt xong.

## 11. Các ca độc lập để kiểm tra đặc tả màn hình

### 11.1. Hoàn tiền: thông báo phải phản ánh khoản nghiệp vụ

Dữ kiện giả lập riêng:

- Đơn hàng **900.000 đồng**.
- Hai khoản hoàn **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai được gửi trùng.

Tổng hoàn duy nhất là **500.000 đồng**, còn **400.000 đồng**. Lần gửi lại không tạo khoản hoàn thứ ba.

Thông báo “thành công” của lần truyền lại cần được hiểu theo kết quả xử lý thực tế, không mặc nhiên hiển thị thêm một khoản hoàn 200.000. Cần đặc tả cách phân biệt yêu cầu mới và truyền lại, nguồn kết quả và cách người dùng kiểm tra khi phản hồi chưa chắc chắn.

Dữ kiện không cho cơ chế nhận diện trùng hoặc tên khóa kỹ thuật. Không tự đặt hoặc lấy khóa vận đơn/sự kiện của ca giao hàng để điền. Chặn bấm đôi trên giao diện chỉ là một phần hỗ trợ thao tác, không thay xử lý truyền lặp của nghiệp vụ.

### 11.2. Giao hàng: thiếu dữ liệu không phải một trạng thái đã xác nhận

Dữ kiện giả lập riêng: sự kiện API có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát bằng **mã vận đơn + mã sự kiện**.

Màn hình cần phân biệt:

- Dữ kiện đã nhận và có thể đối soát theo cặp mã.
- Thứ tự tiếp nhận.
- Kết luận trạng thái nghiệp vụ dựa trên quy tắc cần xác nhận.
- Thông tin còn thiếu hoặc chưa xác minh.

Không nên hiển thị “chưa xảy ra” chỉ vì chưa nhận sự kiện, hoặc lấy bản tin nhận cuối thành trạng thái cuối mà không có quy tắc. Cặp mã không tự chứng minh chuỗi đầy đủ hay khôi phục sự kiện thất lạc.

Bài chưa cho thứ tự trạng thái, nguồn xác minh thiếu hoặc SLA. Đặc tả cần ghi câu hỏi thay vì tự tạo nhãn chắc chắn.

### 11.3. Các màn hình đánh giá có điều kiện trước điểm

Hai bài độc lập:

- Fit-Gap so sánh **hai phương án CRM**.
- Lựa chọn nhà cung cấp dùng **ba hồ sơ riêng**, loại bên **chưa chứng minh đủ điều kiện trước chấm điểm**.

Trong bài nhà cung cấp, nếu hồ sơ chưa qua điều kiện, việc ẩn/vô hiệu hóa thao tác chấm chỉ là biểu diễn. Xử lý vẫn phải bảo toàn không đưa hồ sơ đó vào điểm của vòng hiện tại theo quy tắc được cho.

Một giá trị “chưa có bằng chứng” không nên tự được hiển thị thành “đạt”. Bài không cung cấp nội dung điều kiện, chức năng CRM thật hoặc chính sách quyền của người đánh giá; cần làm rõ riêng.

Không trộn ba hồ sơ nhà cung cấp thành ba phương án CRM hoặc dùng quy tắc tiền của ca phê duyệt để đặt quyền cho bài lựa chọn.

## 12. Phối hợp để hoàn thiện đặc tả

### 12.1. Người nào giúp xác nhận loại thông tin nào?

| Loại nội dung | Bên cần tham gia theo bối cảnh |
|---|---|
| Nghĩa dữ liệu và quy tắc | Chủ nhu cầu/quy tắc, người thực hiện nghiệp vụ |
| Nhãn, hướng dẫn, phản hồi | Thiết kế trải nghiệm, nội dung và người dùng liên quan |
| Quyền theo đối tượng/trạng thái | Bên quản lý quyền, chủ nghiệp vụ và kỹ thuật thực thi |
| Hợp đồng xử lý và sự kiện | Đại diện hệ thống/tích hợp, dữ liệu |
| Khả năng nhận biết lỗi | Thiết kế, kiểm thử và người dùng với cách sử dụng liên quan |
| Nghiệm thu | Bên được giao trách nhiệm xác nhận và kiểm chứng |
| Chỉ số vận hành | Vận hành, phân tích dữ liệu và nguồn sự kiện |

Tên vai trò và thẩm quyền thật phải được xác định theo tổ chức. Bảng không gán BA quyền quyết định thay các bên.

### 12.2. Dùng cùng tình huống để đối chiếu

Với phiếu đúng 20 triệu thiếu chứng từ, lần theo:

1. Màn hình đọc số tiền theo định dạng nào.
2. Kiểm tra giá trị nguyên dương.
3. Nguồn nào xác định chứng từ thiếu.
4. Phản hồi nào xuất hiện và có rõ bước tiếp theo không.
5. Có vô tình chọn/tạo phân công cấp duyệt không.
6. Người hiện tại có được sửa/bổ sung hay chỉ xem.
7. Kết quả xử lý và dữ liệu ghi lại có cùng nghĩa không.
8. Báo cáo xếp tình huống vào nhóm nào.

Nếu nguồn quyền hoặc chứng từ chưa có, kết luận là còn thiếu căn cứ ở phần đó. Không tự để mọi vai trò có thể sửa cho thuận tiện kiểm thử.

### 12.3. Bản bàn giao cần nối được các lớp

Một gói đủ dùng có thể gồm:

- Mã và phiên bản màn hình/bản mẫu.
- Danh mục trường với nghĩa, nguồn và điều kiện.
- Quy tắc và thứ tự kiểm tra.
- Danh mục thông báo, kết quả và cách phục hồi.
- Ma trận hành động/quyền/trạng thái có nguồn.
- Hợp đồng xử lý, sự kiện và các câu hỏi phụ thuộc.
- Tình huống nghiệm thu và giới hạn còn mở.

Không nhất thiết bảy tệp riêng. Quan trọng là người nhận tìm được, hiểu được và không phải tự đoán phần cốt lõi.

### 12.4. Thay đổi sau bàn giao

Nếu đổi định dạng nhập tiền, nội dung lỗi hoặc quyền sửa, cần xem ảnh hưởng tới dữ liệu/API, hướng dẫn, kiểm thử và hành vi hiện có. Một thay đổi nhãn nhỏ có thể đổi cách hiểu; một thay đổi quyền có thể đổi luồng công việc.

Giữ phiên bản và ghi phần thay đổi có ý nghĩa. Không chỉ cập nhật ảnh màn hình rồi để bảng quyền hoặc quy tắc giữ nội dung cũ.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Mô tả ô nhập mà không có nghĩa dữ liệu | Các thành phần hiểu khác giá trị | Ghi đơn vị, miền và nguồn |
| Dùng placeholder thay toàn bộ hướng dẫn | Khó biết mục đích/điều kiện khi nhập | Có nhãn và hướng dẫn phù hợp |
| Tự làm tròn tiền không nguyên | Dữ kiện nghiệp vụ bị đổi | Báo điều kiện chưa đạt, làm rõ chính sách |
| Lấy có tệp là đủ chứng từ | Bỏ nguồn xác nhận nghiệp vụ | Dẫn tiêu chí và trách nhiệm thực tế |
| Kiểm tra chứng từ sau chọn cấp | Trái thứ tự đã cho | Giữ điểm kiểm soát trước quyết định |
| Chỉ tô đỏ | Người dùng không biết vấn đề | Mô tả lỗi bằng văn bản gắn với trường/tác vụ |
| Dùng “duyệt lỗi” cho mọi kết quả | Lẫn thiếu dữ liệu, quyền và kỹ thuật | Phân loại phản hồi |
| Nút ẩn được xem là đã chặn quyền | Kênh khác có thể vẫn thực hiện | Thực thi quyền ở phía xử lý |
| Chức danh đúng là coi đủ mọi quyền | Áp ngoài phạm vi hồ sơ/trạng thái | Đặc tả đối tượng, phạm vi và điều kiện |
| Chỉ đọc trên UI nhưng cho API sửa | Thực thi không nhất quán | Đối chiếu chính sách và kênh xử lý |
| Mất phản hồi bị coi chắc chắn chưa xử lý | Thử lại có thể tạo trùng | Phân biệt chưa xác minh và kết quả thực tế |
| Chọn cấp được ghi “đã duyệt” | Người dùng/báo cáo hiểu sai tiến độ | Nhãn đúng nghĩa và sự kiện riêng |
| Mốc thiếu tự gán 0 | Báo cáo chờ giảm giả | Tách nhóm chưa xác định |
| Tự đặt chính sách lưu nháp/quyền | Phạm vi đặc tả chứa quy tắc không có nguồn | Ghi câu hỏi và nguồn cần xác nhận |

## 14. Bài tập tự thực hành

Dữ liệu dưới đây là giả lập. Không tự thêm danh mục chứng từ, SLA, giới hạn tệp, thẩm quyền hoặc chính sách ủy quyền.

### Bài 1. Đặc tả trường tiền

Một bản nháp ghi:

> Số tiền: ô số, mặc định 0, cho nhập số dương, nếu có phần lẻ tự làm tròn. Bấm gửi sẽ chọn cấp.

Dữ kiện nguồn yêu cầu tiền là số nguyên dương và kiểm tra trước; thiếu chứng từ phải trả bổ sung trước chọn cấp; phiếu đủ điều kiện dưới 20 triệu tới trưởng bộ phận, từ 20 triệu tới giám đốc.

Yêu cầu:

1. Nêu ít nhất bốn điểm chưa đúng hoặc chưa có căn cứ.
2. Viết đặc tả rút gọn của trường tiền.
3. Nêu hai câu hỏi về định dạng/quyền mà nguồn chưa trả lời.
4. Nêu vì sao điều khiển ô số chưa bảo đảm quy tắc.

### Bài 2. Thông báo và bước tiếp theo

Có ba tình huống:

- Giá trị tiền 0.
- Tiền 20 triệu hợp lệ nhưng chứng từ thiếu.
- Người yêu cầu không có quyền thực hiện một hành động theo chính sách đã được xác nhận trong bối cảnh thật.

Hãy phân loại phản hồi, viết câu chữ đề xuất cho hai tình huống có đủ quy tắc trong bài và nêu thông tin cần xác nhận cho tình huống quyền. Không viết như thể bài đã có chính sách quyền chi tiết.

### Bài 3. Ma trận quyền chưa đầy đủ

Bản nháp ghi:

> Trưởng bộ phận được sửa và duyệt mọi phiếu dưới 20 triệu. Giám đốc được sửa và duyệt mọi phiếu còn lại. Quản trị viên được bỏ qua kiểm tra. Nút bị ẩn nếu không có quyền.

Yêu cầu:

- Chỉ ra phần nào không suy được từ nguồn.
- Nêu các chiều cần có của quyền.
- Phân biệt cấp được chọn và quyền của một người cụ thể.
- Nêu điều kiện thực thi ngoài giao diện.
- Viết hai câu hỏi cần làm rõ.

### Bài 4. Mẫu trạng thái gây hiểu sai

Bản mẫu giả lập hiển thị:

```text
Số tiền: 20.000.000 đồng
Chứng từ: thiếu
Đã duyệt bởi: Giám đốc
Thông báo: Thành công
```

Hãy nêu sai lệch về thứ tự và nghĩa trạng thái. Viết lại phần kết quả ở mức dữ kiện đã cho, rồi nêu phần nào vẫn chưa thể khẳng định về quyền, phân công và phê duyệt cuối.

### Bài 5. Đối chiếu sự kiện cho phép đo

Dữ liệu giả lập:

- Có 4 phiếu tiền nguyên dương, đủ chứng từ đã xác nhận và cấp giao đầu thực tế đã xác minh.
- Một phiếu trong nhóm sai cấp đầu rồi chuyển đúng.
- Một phiếu khác thiếu chứng từ nhưng đã chọn cấp.
- Trong nhóm 4 phiếu, hai phiếu có chờ hoàn tất 4 và 10 phút; một phiếu xác nhận chưa bắt đầu có tuổi chờ 30 phút tại mốc chốt; một phiếu chưa xác minh tình trạng bắt đầu.

Tính tỷ lệ sai cấp lần đầu, trung bình chờ nhóm hoàn tất và các nhóm cần báo riêng. Giải thích vì sao lấy thời điểm bấm nút hoặc cấp cuối có thể không đúng định nghĩa.

### Bài 6. Các ca độc lập

**A. Hoàn tiền:** đơn 900.000 đồng; hai khoản hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. UI đã chặn bấm đôi, nhưng không có bằng chứng về xử lý truyền lại.

**B. Giao hàng:** sự kiện sai thứ tự, trùng hoặc thiếu; đối soát theo mã vận đơn + mã sự kiện. Màn hình lấy sự kiện nhận cuối làm trạng thái cuối.

**C. Lựa chọn:** Fit-Gap có hai CRM; nhà cung cấp có ba hồ sơ riêng. Hồ sơ chưa chứng minh đủ điều kiện có nút chấm điểm bị ẩn, nhưng xử lý vẫn nhận điểm.

Nêu lỗi hoặc giới hạn đặc tả và kết quả/quy tắc cần giữ. Không áp dữ kiện của ca này cho ca khác.

## 15. Gợi ý tự đối chiếu

### Bài 1

Các vấn đề gồm:

- Mặc định 0 chưa có căn cứ và không đạt điều kiện tiền.
- “Số dương” bỏ điều kiện nguyên.
- Tự làm tròn đổi dữ kiện mà không có nguồn.
- Bấm gửi chọn cấp ngay bỏ điều kiện chứng từ.
- Chưa thống nhất định dạng đọc/hiển thị.
- Chưa có quyền nhập/sửa hoặc chính sách lưu nháp.

Đặc tả rút gọn cần giữ số tiền VND nguyên dương, kiểm tra trước điều kiện tiếp, không tự sửa giá trị cho qua, chưa chọn cấp nếu chưa đủ điều kiện và phản hồi gắn trường. Định dạng và quyền cần được xác nhận.

Ô số có thể hỗ trợ nhập nhưng vẫn cần miền, cách phân tích, kiểm tra phía xử lý và ca biên; một điều khiển không thay chính sách nghiệp vụ.

### Bài 2

- Tiền 0: không đạt miền giá trị; câu đề xuất “Số tiền phải là số nguyên dương.”
- Tiền 20 triệu thiếu chứng từ: kết quả nghiệp vụ trả bổ sung trước chọn cấp; câu đề xuất “Phiếu cần bổ sung chứng từ trước khi chọn cấp duyệt.”
- Không đủ quyền: phản hồi về hành động không được thực hiện; cần xác nhận mức thông tin được hiển thị, bước tiếp theo và quyền theo đối tượng/trạng thái.

Hai câu đầu là phương án nội dung để thẩm định, chưa là thông báo đã ban hành. Bài không cho danh sách chứng từ hoặc nơi cụ thể để yêu cầu cấp quyền.

### Bài 3

Nguồn chỉ cho ngưỡng với phiếu hợp lệ, đủ chứng từ. Không suy được quyền sửa, “mọi phiếu”, giám đốc duyệt mọi trường hợp còn lại, quyền bỏ kiểm tra của quản trị viên hoặc cơ chế ủy quyền.

Quyền cần chủ thể, hành động, đối tượng, phạm vi và điều kiện/trạng thái. Cấp trong quy tắc là vai trò nghiệp vụ; một cá nhân cần quan hệ/phạm vi cụ thể được xác nhận.

Phía xử lý phải kiểm tra quyền theo yêu cầu, không chỉ ẩn nút. Câu hỏi có thể là: ai được sửa tiền sau khi gửi; ai xác nhận chứng từ; người nhận thực tế được chọn từ nguồn nào; quyền xem phiếu theo đơn vị được xác định ra sao?

### Bài 4

Phiếu thiếu chứng từ không được chọn cấp. “Đã duyệt bởi” còn làm rộng nghĩa từ kết luận cấp sang phê duyệt cuối, trong khi không có bằng chứng.

Có thể viết:

```text
Tiền: số nguyên dương.
Chứng từ: thiếu theo dữ kiện ví dụ.
Kết quả: trả bổ sung trước khi chọn cấp.
Cấp duyệt: chưa chọn.
```

Chưa biết quyền của người đang mở, cách tạo phân công hoặc hành vi phê duyệt cuối. Không tự gán một người vào kết quả chỉ vì ngưỡng tiền thuộc giám đốc khi đủ điều kiện.

### Bài 5

- Sai cấp lần đầu: **1/4 × 100% = 25%**.
- Chuyển đúng sau đó không xóa lỗi đầu.
- Phiếu thiếu chứng từ đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Trung bình chờ hoàn tất: **(4 + 10)/2 = 7 phút**.
- Báo riêng một phiếu đang mở tuổi chờ 30 phút và một phiếu chưa xác định.
- Không gán 0 cho chưa biết hoặc gộp tuổi chờ mở vào trung bình hoàn tất.

Bấm nút có thể chỉ gửi yêu cầu; chưa chứng minh người nhận bắt đầu. Cấp cuối làm mất lịch sử cấp đầu. Cần sự kiện đúng nghĩa và nguồn dữ liệu tương ứng.

Không có SLA, mục tiêu hoặc bằng chứng duyệt cuối để kết luận các nội dung đó.

### Bài 6

**A:** chặn bấm đôi không chứng minh xử lý được truyền lặp từ kênh khác hoặc sau mất phản hồi. Tổng hoàn duy nhất phải 500.000 đồng, còn 400.000 đồng; chưa có khóa/cơ chế kỹ thuật trong dữ kiện để tự điền.

**B:** thứ tự nhận không tự là thứ tự nghiệp vụ. Giữ cặp mã đối soát; làm rõ quy tắc trạng thái và nguồn xác minh thiếu. Không tự kết luận chuỗi đầy đủ, trạng thái cuối hoặc thời hạn.

**C:** ẩn nút không bảo toàn điều kiện ở phía xử lý. Hồ sơ chưa chứng minh đủ phải bị loại trước chấm. Giữ hai CRM và ba hồ sơ nhà cung cấp riêng, không trộn phạm vi.

## 16. Bảng kiểm trước khi bàn giao màn hình

- Màn hình có người dùng, nhiệm vụ và phạm vi rõ.
- Trường có nghĩa, nguồn, đơn vị và miền giá trị.
- Định dạng nhập, giá trị và cách hiển thị được phân biệt.
- Bắt buộc và mặc định có căn cứ theo hành động.
- Điều kiện liên trường và thứ tự kiểm tra đã rõ.
- Phản hồi phân biệt lỗi nhập, nghiệp vụ, quyền, trạng thái và kỹ thuật.
- Thông báo xác định vấn đề bằng văn bản, gắn với trường/tác vụ.
- Hướng sửa phù hợp quyền và không tiết lộ dữ liệu ngoài phạm vi.
- Ma trận quyền có hành động, đối tượng, phạm vi, trạng thái và nguồn.
- Ẩn/vô hiệu hóa/chỉ đọc không bị xem là kiểm soát cuối.
- Phía xử lý kiểm tra điều kiện hiện tại của yêu cầu.
- Gửi lặp, mất phản hồi và dữ liệu đã đổi có câu hỏi/cách xử lý rõ.
- Chọn cấp, phân công, bắt đầu và duyệt cuối có nghĩa riêng.
- Ca nghiệm thu bao phủ ranh giới, thiếu, sai và quyền.
- Phép đo dùng sự kiện đúng nghĩa, tách đang mở và chưa xác định.
- Phần chưa có căn cứ được ghi, không tự tạo chính sách để lấp chỗ trống.

Đặc tả tốt giúp người dùng biết cần nhập gì và vì sao chưa thể tiếp tục, đồng thời giúp các bên thực thi đúng hành vi và quyền. Một màn hình rõ ràng phải nối được với dữ liệu, quy tắc và kết quả thật ở phía sau.

## Tài liệu tham khảo

- [W3C — Understanding Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html): giải thích nhận diện mục lỗi và mô tả lỗi đầu vào bằng văn bản.
- [W3C — Understanding Labels or Instructions](https://www.w3.org/WAI/WCAG22/Understanding/labels-or-instructions.html): giải thích nhãn/hướng dẫn cho thông tin người dùng cần nhập.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): tham chiếu việc kiểm tra quyền theo yêu cầu và thực thi ở nơi xử lý.

Các đặc tả rút gọn, câu thông báo và bản mẫu trong bài là giả lập. Trước khi triển khai, cần điền bằng nguồn nghiệp vụ, chính sách quyền, hợp đồng dữ liệu và quyết định thiết kế thực tế.
