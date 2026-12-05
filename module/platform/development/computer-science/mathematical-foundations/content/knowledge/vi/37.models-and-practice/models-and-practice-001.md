# Từ bài toán thực tế đến biến, miền giá trị và giả thiết

Mô hình toán học là một cách mô tả có chọn lọc một tình huống thực tế bằng các đối tượng, biến, quan hệ và quy tắc. Mục tiêu của mô hình không phải sao chép toàn bộ thế giới, mà là giữ lại những yếu tố cần thiết để trả lời một câu hỏi cụ thể. Một mô hình tốt bắt đầu bằng việc xác định đúng câu hỏi, ranh giới và đơn vị phân tích; sau đó phân biệt biến cần tìm với dữ liệu đã biết, xác định miền giá trị của từng biến và công khai các giả thiết đang sử dụng.

Quá trình này đặc biệt quan trọng trong khoa học máy tính. Một bài toán lập lịch cần biến nhị phân để biểu diễn việc gán công việc; bài toán lưu trữ cần biến số nguyên để đếm phần tử hoặc khối; mô hình học máy có thể dùng biến liên tục cho tham số; mô hình mạng dùng tập đỉnh, tập cạnh và các biến luồng. Chọn sai loại biến hoặc bỏ sót giả thiết có thể khiến lời giải đại số đúng nhưng không còn ý nghĩa trong thực tế.

## 1. Mô hình hóa là gì?

### 1.1. Từ tình huống đến biểu diễn

Một tình huống thực tế thường chứa nhiều thông tin: con người, thiết bị, thời gian, chi phí, quy tắc, ngoại lệ và dữ liệu chưa chắc chắn. Mô hình hóa là quá trình chọn ra những yếu tố liên quan và biểu diễn chúng bằng một cấu trúc đủ rõ để suy luận.

Một mô hình thường gồm:

- **Đối tượng:** những thứ được xem xét, chẳng hạn người dùng, máy chủ, công việc, sản phẩm hoặc nút mạng.
- **Biến:** đại lượng có thể thay đổi hoặc cần xác định.
- **Tham số:** dữ liệu được xem là đã biết trong lần phân tích hiện tại.
- **Miền giá trị:** những giá trị mà biến được phép nhận.
- **Quan hệ và ràng buộc:** điều kiện liên kết các biến với nhau.
- **Giả thiết:** những điều được chấp nhận để mô hình có thể xử lý.
- **Đầu ra:** kết quả cần tính, dự đoán, giải thích hoặc lựa chọn.

Không phải mô hình nào cũng cần hàm mục tiêu. Mô hình mô tả có thể chỉ cần quan hệ và ràng buộc; mô hình tối ưu hóa mới cần một tiêu chí để so sánh các phương án.

### 1.2. Mô hình là sự trừu tượng hóa

Trừu tượng hóa (abstraction) là giữ lại đặc điểm quan trọng cho câu hỏi đang xét và tạm bỏ qua chi tiết ít ảnh hưởng.

Ví dụ, khi ước lượng thời gian chạy của một thuật toán sắp xếp, ta có thể tập trung vào số phần tử n và số phép so sánh. Màu sắc màn hình, tên người dùng hay vị trí vật lý của máy tính thường không cần xuất hiện trong mô hình độ phức tạp.

Ngược lại, khi lập kế hoạch triển khai phần mềm trên các máy chủ ở nhiều vùng, vị trí địa lý và độ trễ mạng có thể trở thành yếu tố quan trọng.

Một chi tiết không tự thân là quan trọng hay không quan trọng. Vai trò của nó phụ thuộc câu hỏi mà mô hình cần trả lời.

### 1.3. Chuỗi chuyển đổi

Quá trình mô hình hóa có thể hình dung như sau:

~~~text
Tình huống thực tế
       |
       v
Câu hỏi cần trả lời và ranh giới
       |
       v
Đối tượng, dữ liệu và biến
       |
       v
Miền giá trị và giả thiết
       |
       v
Quan hệ, ràng buộc và tiêu chí
       |
       v
Mô hình toán học
       |
       v
Phân tích hoặc tính toán
       |
       v
Diễn giải và kiểm chứng trong thực tế
~~~

Kết quả tính toán chỉ có ý nghĩa khi các bước đầu phản ánh đúng vấn đề.

## 2. Xác định câu hỏi và ranh giới mô hình

### 2.1. Bắt đầu bằng câu hỏi cụ thể

Trước khi đặt biến, hãy viết thành một câu hỏi có thể kiểm tra được.

Ví dụ:

- Cần dự đoán số yêu cầu mà một máy chủ xử lý trong một giây?
- Cần chọn số lượng sản phẩm mỗi loại để không vượt quá tài nguyên?
- Cần xác định thời điểm bắt đầu của từng công việc?
- Cần tìm đường đi có tổng chi phí nhỏ nhất giữa hai nút?
- Cần ước lượng xác suất một giao dịch bị lỗi?

Các câu hỏi này dẫn đến những mô hình khác nhau dù cùng nói về một hệ thống.

### 2.2. Xác định ranh giới

Ranh giới mô hình cho biết những gì nằm bên trong và bên ngoài phạm vi phân tích.

Ví dụ, mô hình thời gian xử lý một yêu cầu có thể:

- Chỉ tính thời gian CPU.
- Tính cả thời gian chờ I/O.
- Tính cả độ trễ mạng và thời gian xếp hàng.

Ba lựa chọn này có thể tạo ra kết quả rất khác nhau. Cần ghi rõ ranh giới để người đọc hiểu kết quả đang mô tả đại lượng nào.

### 2.3. Xác định thời gian và không gian

Nhiều đại lượng phụ thuộc thời gian. Cần xác định:

- Mô hình mô tả một thời điểm, một ca làm việc hay nhiều tháng?
- Dữ liệu là tức thời, trung bình hay tổng cộng?
- Các quyết định được đưa ra một lần hay được cập nhật theo từng bước?
- Không gian được chia theo phòng, vùng, máy chủ hay nút mạng?

Ví dụ, tổng lượng hàng trong kho cuối ngày khác với lượng hàng trung bình trong ngày. Không được dùng hai đại lượng này thay thế nhau.

### 2.4. Xác định đơn vị phân tích

Đơn vị phân tích là đối tượng mà mỗi biến hoặc mỗi quan sát đại diện:

- Một người dùng.
- Một giao dịch.
- Một gói tin.
- Một công việc.
- Một sản phẩm.
- Một khoảng thời gian.

Nếu biến x đếm số giao dịch nhưng dữ liệu đầu vào lại tính theo số người dùng, cần một quan hệ chuyển đổi rõ ràng trước khi kết hợp chúng.

### 2.5. Phân biệt mô tả và quyết định

Một mô hình mô tả trả lời điều gì đang xảy ra hoặc có thể xảy ra. Một mô hình quyết định trả lời nên chọn phương án nào.

Ví dụ:

- Mô tả: số yêu cầu đến máy chủ mỗi phút có phân phối nào?
- Dự đoán: tải máy chủ trong 10 phút tới có thể là bao nhiêu?
- Quyết định: cần phân bổ bao nhiêu máy chủ để đáp ứng mức dịch vụ?

Không nên đưa hàm mục tiêu tối ưu hóa vào một bài toán chỉ cần mô tả nếu chưa có tiêu chí lựa chọn.

## 3. Phân biệt biến, tham số, dữ liệu và hằng số

### 3.1. Biến quyết định

Biến quyết định (decision variable) biểu diễn đại lượng mà người giải hoặc thuật toán có quyền chọn.

Ví dụ:

- \(x\): số sản phẩm cần sản xuất.
- \(x_{ij}\): có gán công việc i cho máy j hay không.
- \(t_i\): thời điểm bắt đầu công việc i.
- \(f_e\): lượng luồng đi qua cạnh e.

Giá trị của biến quyết định là một phần của lời giải.

### 3.2. Tham số

Tham số (parameter) là dữ liệu được xem là đã biết trong mô hình hiện tại.

Ví dụ:

- \(c_i\): chi phí trên một đơn vị.
- \(a_{ij}\): lượng tài nguyên j cần cho một đơn vị hoạt động i.
- \(d_i\): thời hạn công việc i.
- \(C_j\): công suất của máy j.

Tham số có thể thay đổi giữa các kịch bản hoặc lần chạy mô hình, nhưng được cố định khi giải một phiên bản cụ thể.

### 3.3. Dữ liệu quan sát

Dữ liệu quan sát là giá trị thu thập từ hệ thống, thí nghiệm hoặc khảo sát. Dữ liệu có thể được dùng để:

- Ước lượng tham số.
- Kiểm tra giả thiết.
- Hiệu chỉnh mô hình.
- Đánh giá dự đoán.

Không phải mọi dữ liệu quan sát đều chính xác tuyệt đối. Cần xem xét nguồn, thời điểm, cách đo và sai số.

### 3.4. Biến trạng thái

Biến trạng thái (state variable) mô tả tình trạng của hệ thống tại một thời điểm.

Ví dụ:

- \(q_t\): số yêu cầu đang chờ ở thời điểm t.
- \(I_t\): lượng hàng tồn kho cuối kỳ t.
- \(B_t\): mức pin của thiết bị ở thời điểm t.

Biến trạng thái thường được liên kết qua quy tắc chuyển trạng thái:

\[
q_{t+1}=q_t+\text{yêu cầu đến}-\text{yêu cầu được xử lý}.
\]

Biến trạng thái khác biến quyết định: trạng thái mô tả hệ đang ở đâu; quyết định là hành động có thể chọn để ảnh hưởng đến trạng thái tiếp theo.

### 3.5. Biến đầu ra

Biến đầu ra (output variable) là đại lượng được tính từ biến, tham số và quan hệ của mô hình.

Ví dụ, nếu \(x\) là số sản phẩm và \(p\) là lợi nhuận mỗi sản phẩm, tổng lợi nhuận:

\[
P=px.
\]

P là đầu ra được tính, không nhất thiết là biến quyết định độc lập.

### 3.6. Bảng phân biệt

| Loại | Vai trò | Ví dụ |
|---|---|---|
| Biến quyết định | Đại lượng cần chọn | Số sản phẩm sản xuất |
| Tham số | Dữ liệu cố định trong lần giải | Lợi nhuận mỗi sản phẩm |
| Dữ liệu quan sát | Giá trị thu thập | Số đơn hàng thực tế |
| Biến trạng thái | Tình trạng của hệ thống | Hàng tồn kho cuối ngày |
| Biến đầu ra | Kết quả được tính | Tổng chi phí |

Một đại lượng có thể đóng vai trò khác nhau trong những mô hình khác nhau. Ví dụ, nhu cầu khách hàng là tham số nếu đã biết trước, nhưng có thể là biến ngẫu nhiên trong mô hình xác suất hoặc biến quyết định trong một mô hình kiểm soát nhu cầu.

## 4. Chọn miền giá trị và kiểu biến

### 4.1. Miền giá trị

Miền giá trị (domain) là tập các giá trị một biến được phép nhận. Với biến x, ta ký hiệu:

\[
x\in D_x.
\]

Ví dụ:

\[
x\in\mathbb R,\qquad
x\in\mathbb Z,\qquad
x\in\{0,1\}.
\]

Miền giá trị là một phần của định nghĩa biến, không phải chi tiết có thể bỏ qua.

### 4.2. Biến liên tục

Biến liên tục thường nhận giá trị thực trong một khoảng:

\[
x\in[0,100].
\]

Ví dụ:

- Thời gian xử lý theo giây.
- Nhiệt độ.
- Khối lượng nguyên liệu.
- Tỷ lệ sử dụng CPU.
- Lượng chất lỏng.

Biến liên tục phù hợp khi đại lượng có thể thay đổi mịn ở độ phân giải của mô hình.

### 4.3. Biến nguyên

Biến nguyên nhận giá trị trong tập số nguyên:

\[
x\in\mathbb Z.
\]

Nếu x đếm số người, số máy chủ, số gói hàng hoặc số công việc, nó thường phải là số nguyên.

Nếu số lượng không âm:

\[
x\in\mathbb Z_{\geq0}.
\]

Không nên dùng biến liên tục cho một số lượng rời rạc rồi làm tròn kết quả mà không kiểm tra lại các ràng buộc.

### 4.4. Biến nhị phân

Biến nhị phân nhận một trong hai giá trị:

\[
x\in\{0,1\}.
\]

Ta thường diễn giải:

- \(x=1\): một lựa chọn được bật, một sự kiện xảy ra hoặc một công việc được gán.
- \(x=0\): lựa chọn không được bật hoặc sự kiện không xảy ra.

Ví dụ:

\[
x_{ij}=
\begin{cases}
1,&\text{nếu công việc i được giao cho máy j},\\
0,&\text{nếu không}.
\end{cases}
\]

Biến nhị phân rất hữu ích trong lập lịch, phân công, chọn tính năng và mô hình hóa logic.

### 4.5. Biến phân loại

Một biến phân loại nhận một trong hữu hạn nhãn, chẳng hạn trạng thái đơn hàng thuộc:

\[
D=\{\text{mới},\text{đang xử lý},\text{hoàn tất},\text{hủy}\}.
\]

Không thể mặc nhiên xem các nhãn này là số có thứ tự hoặc khoảng cách số học. Nếu cần đưa vào mô hình đại số, phải mã hóa phù hợp, chẳng hạn one-hot encoding hoặc biến nhị phân chỉ báo.

### 4.6. Biến vector và biến ma trận

Khi có nhiều đại lượng cùng loại, ta có thể gom thành vector hoặc ma trận:

\[
x=(x_1,\ldots,x_n)^T.
\]

Ví dụ, \(x_i\) là số lượng phân bổ cho khu vực i. Với quyết định theo cặp người–nhiệm vụ, dùng ma trận \(x_{ij}\) giúp mô hình ngắn gọn hơn.

### 4.7. Miền rời rạc và miền liên tục

Miền rời rạc gồm các giá trị tách biệt, như số nguyên hoặc tập nhãn hữu hạn. Miền liên tục chứa các giá trị trong một khoảng hoặc miền thực.

Lựa chọn miền ảnh hưởng trực tiếp đến:

- Cấu trúc nghiệm.
- Khả năng dùng phép tính giải tích.
- Thuật toán giải.
- Độ phức tạp tính toán.
- Ý nghĩa của kết quả.

Một bài toán tuyến tính với biến thực có thể giải bằng LP; thêm điều kiện nguyên hoặc nhị phân có thể chuyển thành ILP/MILP và khó hơn đáng kể.

### 4.8. Cận dưới, cận trên và miền rỗng

Một biến có thể có cận:

\[
l\leq x\leq u.
\]

Trước khi giải, cần kiểm tra \(l\leq u\). Nếu \(l>u\), miền giá trị rỗng và không có giá trị nào hợp lệ.

Ví dụ, số lượng máy chủ cần ít nhất 2 và không quá 8:

\[
x\in\{2,3,4,5,6,7,8\}.
\]

Nếu x liên tục, miền sẽ là đoạn \([2,8]\); hai mô hình này có ý nghĩa khác nhau.

## 5. Giả thiết trong mô hình

### 5.1. Giả thiết là gì?

Giả thiết (assumption) là điều được chấp nhận đúng trong phạm vi mô hình mà không mô tả hoặc kiểm tra đầy đủ bên trong mô hình đó.

Ví dụ:

- Nhu cầu được biết trước.
- Công suất máy chủ không đổi trong một ca.
- Mọi sản phẩm cùng loại có chi phí giống nhau.
- Tốc độ xử lý trung bình có thể dùng để ước lượng tổng thời gian.
- Các công việc có thể chia nhỏ.

Giả thiết giúp đơn giản hóa mô hình, nhưng cũng tạo ra giới hạn cho cách diễn giải kết quả.

### 5.2. Giả thiết tất định

Mô hình tất định (deterministic model) xem các tham số đầu vào là đã biết và cố định.

Ví dụ:

\[
\text{thời gian xử lý}=5\text{ phút mỗi yêu cầu}.
\]

Nếu thời gian thực tế biến động mạnh, mô hình tất định có thể không đủ để mô tả rủi ro.

### 5.3. Giả thiết tuyến tính

Giả thiết tuyến tính thường nói rằng:

- Tổng mức sử dụng bằng tổng đóng góp của từng hoạt động.
- Chi phí mỗi đơn vị không đổi.
- Tăng gấp đôi quy mô làm tăng gấp đôi lượng tài nguyên.
- Không có tương tác phi tuyến giữa các quyết định.

Ví dụ:

\[
C(x,y)=5x+8y
\]

giả định chi phí của x và y cộng tuyến tính. Nếu có chiết khấu theo số lượng, phí thiết lập cố định hoặc hiệu ứng quy mô, mô hình này cần được mở rộng.

### 5.4. Giả thiết độc lập

Giả thiết độc lập có thể dùng trong mô hình xác suất hoặc thống kê. Ví dụ, mô hình đơn giản có thể giả định lỗi của hai thành phần xảy ra độc lập.

Nếu hai lỗi cùng phụ thuộc nguồn điện hoặc cùng phụ thuộc một dịch vụ ngoài, giả thiết độc lập có thể sai và đánh giá rủi ro bị thấp hơn thực tế.

### 5.5. Giả thiết đồng nhất

Giả thiết đồng nhất xem các đối tượng cùng loại có đặc tính giống nhau.

Ví dụ, một mô hình có thể coi mọi máy chủ trong cụm có cùng tốc độ xử lý. Nếu phần cứng khác nhau, cần phân nhóm hoặc dùng tham số riêng cho từng máy.

### 5.6. Giả thiết về khả năng chia nhỏ

Giả thiết chia nhỏ (divisibility) cho phép biến liên tục nhận giá trị phân số.

Ví dụ:

- 2,5 kg nguyên liệu có thể hợp lý.
- 2,5 máy chủ vật lý không có ý nghĩa trong một quyết định triển khai.
- 2,5 giờ công có thể hợp lý nếu tổng thời gian được phân bổ theo giờ.
- 2,5 người trong một ca có thể không hợp lý nếu đang đếm số người hiện diện.

Nếu đại lượng không thể chia nhỏ, cần dùng biến nguyên hoặc nhị phân.

### 5.7. Giả thiết về thời gian

Một mô hình tĩnh bỏ qua diễn biến theo thời gian hoặc gộp cả kỳ thành một giá trị tổng. Mô hình động biểu diễn trạng thái và quyết định theo từng thời điểm.

Ví dụ tồn kho:

\[
I_{t+1}=I_t+P_t-D_t,
\]

trong đó \(I_t\) là tồn kho đầu kỳ, \(P_t\) là lượng nhập hoặc sản xuất, \(D_t\) là nhu cầu.

Phương trình này còn cần giả thiết về hàng hỏng, hàng trả lại, thời gian giao và giới hạn kho nếu các yếu tố đó có liên quan.

### 5.8. Giả thiết không có ngoại lệ

Một mô hình ban đầu có thể giả định mọi yêu cầu đều hợp lệ, không có hủy đơn hoặc lỗi nhập liệu. Khi triển khai, ngoại lệ có thể chiếm tỷ lệ đáng kể.

Nên ghi rõ những trường hợp bị loại khỏi phạm vi, thay vì âm thầm coi chúng không tồn tại.

## 6. Phân biệt giả thiết, định nghĩa và ràng buộc

### 6.1. Định nghĩa

Định nghĩa xác định một ký hiệu hoặc khái niệm có nghĩa gì.

Ví dụ:

\[
x=\text{số máy chủ được bật}.
\]

Đây là định nghĩa biến, không phải giả thiết.

### 6.2. Miền giá trị

Miền giá trị xác định những giá trị được phép nhận:

\[
x\in\mathbb Z_{\geq0}.
\]

Nếu x đếm máy chủ, miền số nguyên không âm phản ánh bản chất đại lượng.

### 6.3. Ràng buộc

Ràng buộc (constraint) là điều kiện mà nghiệm của mô hình phải thỏa:

\[
4x+2y\leq100.
\]

Nó biểu diễn giới hạn tài nguyên, thời gian, công suất hoặc quan hệ bắt buộc.

### 6.4. Giả thiết

Giả thiết giải thích vì sao mô hình dùng một dạng quan hệ cụ thể hoặc bỏ qua một yếu tố.

Ví dụ: hệ số 4 và 2 được xem là cố định trong suốt kỳ kế hoạch. Đây là giả thiết; bất đẳng thức tài nguyên là ràng buộc.

### 6.5. Bảng so sánh

| Thành phần | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Định nghĩa | Ký hiệu nghĩa là gì? | x là số máy chủ |
| Miền giá trị | x được phép nhận gì? | \(x\in\mathbb Z_{\geq0}\) |
| Tham số | Dữ liệu đã biết nào được dùng? | Mỗi máy có 8 lõi |
| Giả thiết | Ta đang xem điều gì là đúng? | Máy chủ có cùng công suất |
| Ràng buộc | Nghiệm phải thỏa điều gì? | Tổng lõi không vượt 64 |
| Mục tiêu | Ta muốn tối ưu đại lượng nào? | Tối thiểu số máy bật |

Tách rõ các thành phần này giúp mô hình dễ đọc, kiểm tra và thay đổi.

## 7. Đơn vị và tính nhất quán thứ nguyên

### 7.1. Gắn đơn vị cho biến

Mỗi biến nên có đơn vị rõ ràng:

- \(t\): giây.
- \(v\): byte.
- \(n\): số yêu cầu.
- \(r\): yêu cầu trên giây.
- \(c\): đồng trên sản phẩm.

Khi đó các phép toán có thể được kiểm tra theo đơn vị, không chỉ theo ký hiệu.

### 7.2. Không cộng đại lượng khác đơn vị

Biểu thức:

\[
5\text{ giây}+3\text{ byte}
\]

không có ý nghĩa vật lý thông thường. Nếu mô hình cộng hai đại lượng, chúng phải cùng thứ nguyên hoặc được chuyển đổi bằng một quan hệ có ý nghĩa.

### 7.3. Kiểm tra ràng buộc

Nếu:

\[
3x+2y\leq60\text{ phút},
\]

thì hệ số 3 và 2 phải có đơn vị phút trên một đơn vị x và y tương ứng.

### 7.4. Kiểm tra hàm mục tiêu

Nếu mục tiêu là chi phí:

\[
C=5x+8y,
\]

thì hệ số 5 và 8 phải là chi phí trên một đơn vị của từng biến. Khi x,y là số sản phẩm, C có đơn vị tiền tệ.

### 7.5. Đổi đơn vị

Trước khi lập mô hình, thống nhất đơn vị:

- Giây hay mili giây.
- Byte hay megabyte.
- Giờ hay phút.
- Kilogram hay gram.

Nếu trộn đơn vị, cần chuyển đổi trước hoặc đưa hệ số chuyển đổi rõ ràng vào phương trình.

## 8. Từ ngôn ngữ tự nhiên đến quan hệ toán học

### 8.1. Các cụm từ thường gặp

| Cách diễn đạt | Biểu diễn |
|---|---|
| Không vượt quá b | \(x\leq b\) |
| Ít nhất b | \(x\geq b\) |
| Đúng bằng b | \(x=b\) |
| Nhiều hơn b | \(x>b\) |
| Không ít hơn b | \(x\geq b\) |
| Tối đa b | \(x\leq b\) |
| Tối thiểu b | \(x\geq b\) |
| Một trong hai lựa chọn | \(x\in\{0,1\}\), tùy ngữ cảnh |

Các từ “ít nhất”, “nhiều nhất” và “đúng” không thể thay thế cho nhau.

### 8.2. Quan hệ cộng

Nếu tổng số đối tượng là N:

\[
x_1+x_2+\cdots+x_k=N.
\]

Nếu một phần chưa được phân bổ:

\[
x_1+\cdots+x_k+s=N,\qquad s\geq0.
\]

### 8.3. Quan hệ tỷ lệ

Nếu lượng y tỷ lệ thuận với x theo hệ số k:

\[
y=kx.
\]

Nếu y tăng theo x nhưng có chi phí cố định:

\[
y=a+bx.
\]

Quan hệ thứ hai vẫn tuyến tính theo x nhưng không đi qua gốc.

### 8.4. Quan hệ logic

Một điều kiện “nếu A thì B” có thể biểu diễn bằng logic mệnh đề:

\[
A\Rightarrow B.
\]

Nếu A và B được mã hóa thành biến nhị phân a,b, điều kiện có thể được chuyển thành ràng buộc:

\[
a\leq b.
\]

Vì a,b thuộc \(\{0,1\}\), nếu a=1 thì b buộc bằng 1. Nếu a=0, b có thể bằng 0 hoặc 1.

### 8.5. Quan hệ phụ thuộc thời gian

Nếu trạng thái ở bước sau phụ thuộc trạng thái trước và quyết định hiện tại:

\[
s_{t+1}=g(s_t,u_t).
\]

Trong đó \(s_t\) là trạng thái và \(u_t\) là quyết định tại thời điểm t. Đây là dạng tổng quát của mô hình trạng thái rời rạc.

## 9. Ví dụ đầy đủ: lập mô hình phối trộn nguyên liệu

### 9.1. Tình huống

Một cơ sở cần phối trộn hai loại nguyên liệu A và B để tạo ra 20 kg hỗn hợp. Mỗi kg A cung cấp 3 đơn vị chất dinh dưỡng P và có giá 4 đơn vị tiền. Mỗi kg B cung cấp 5 đơn vị P và có giá 6 đơn vị tiền. Hỗn hợp phải có ít nhất 80 đơn vị P. Cần tìm cách phối trộn có chi phí thấp nhất.

### 9.2. Câu hỏi và ranh giới

Câu hỏi: cần dùng bao nhiêu kg mỗi loại để đủ 20 kg, đạt ít nhất 80 đơn vị P và có chi phí thấp nhất?

Phạm vi mô hình:

- Chỉ xét hai loại nguyên liệu A và B.
- Chỉ xét tổng khối lượng và chất P.
- Không xét hao hụt trong quá trình trộn.
- Không xét chi phí vận chuyển hoặc lưu kho.

### 9.3. Biến quyết định

Đặt:

\[
x=\text{khối lượng A dùng, tính bằng kg},
\]

\[
y=\text{khối lượng B dùng, tính bằng kg}.
\]

Vì nguyên liệu có thể cân theo phần lẻ của kg:

\[
x,y\in\mathbb R_{\geq0}.
\]

### 9.4. Tham số

| Tham số | Ý nghĩa | Giá trị |
|---|---|---:|
| \(M\) | Tổng khối lượng hỗn hợp | 20 kg |
| \(p_A\) | Chất P trong một kg A | 3 đơn vị/kg |
| \(p_B\) | Chất P trong một kg B | 5 đơn vị/kg |
| \(c_A\) | Giá một kg A | 4 đơn vị tiền/kg |
| \(c_B\) | Giá một kg B | 6 đơn vị tiền/kg |
| \(P_{\min}\) | Lượng P tối thiểu | 80 đơn vị |

### 9.5. Giả thiết

1. Thành phần P trong mỗi loại nguyên liệu không đổi.
2. Khối lượng và thành phần cộng tuyến tính khi trộn.
3. Có thể mua và cân nguyên liệu theo lượng liên tục.
4. Nguồn cung đủ cho mọi phương án xét đến.
5. Không có hao hụt, phí cố định hoặc chiết khấu theo lượng.

Các giả thiết này cần được xem lại nếu áp dụng cho quy trình thực tế có hao hụt hoặc giới hạn mua tối thiểu.

### 9.6. Ràng buộc

Tổng khối lượng đúng 20 kg:

\[
x+y=20.
\]

Lượng chất P ít nhất 80:

\[
3x+5y\geq80.
\]

Không dùng lượng âm:

\[
x,y\geq0.
\]

### 9.7. Hàm mục tiêu

Tổng chi phí:

\[
C=4x+6y.
\]

Cần tối thiểu hóa:

\[
\boxed{\min C=4x+6y.}
\]

### 9.8. Mô hình hoàn chỉnh

\[
\boxed{
\begin{aligned}
\min\quad&C=4x+6y\\
\text{subject to}\quad
&x+y=20,\\
&3x+5y\geq80,\\
&x,y\geq0.
\end{aligned}
}
\]

### 9.9. Phân tích nghiệm

Từ \(x+y=20\), ta có \(x=20-y\). Thay vào điều kiện dinh dưỡng:

\[
3(20-y)+5y\geq80
\]

\[
60+2y\geq80
\Longrightarrow y\geq10.
\]

Chi phí:

\[
\begin{aligned}
C
&=4(20-y)+6y\\
&=80+2y.
\end{aligned}
\]

Chi phí tăng theo y, nên giá trị nhỏ nhất đạt tại \(y=10\), \(x=10\).

Kết quả:

\[
\boxed{x^*=10\text{ kg},\qquad y^*=10\text{ kg},}
\]

\[
\boxed{C_{\min}=100\text{ đơn vị tiền}.}
\]

### 9.10. Kiểm tra

Khối lượng:

\[
10+10=20\text{ kg}.
\]

Chất P:

\[
3(10)+5(10)=80\text{ đơn vị}.
\]

Chi phí:

\[
4(10)+6(10)=100.
\]

Nghiệm thỏa các điều kiện của mô hình. Kết quả tối ưu dựa trên giả thiết chi phí và thành phần nguyên liệu không đổi.

## 10. Ví dụ đầy đủ: lập lịch công việc bằng biến nhị phân

### 10.1. Tình huống

Một nhóm có ba công việc A, B, C và hai khung thời gian T1, T2. Mỗi công việc phải được xếp vào đúng một khung. Mỗi khung chỉ chứa tối đa hai công việc. A và B không thể cùng thực hiện trong một khung vì dùng chung thiết bị.

### 10.2. Biến quyết định

Đặt:

\[
x_{it}=
\begin{cases}
1,&\text{nếu công việc i được xếp vào khung t},\\
0,&\text{nếu không}.
\end{cases}
\]

Với \(i\in\{A,B,C\}\), \(t\in\{1,2\}\).

Miền giá trị:

\[
x_{it}\in\{0,1\}.
\]

### 10.3. Mỗi công việc được xếp đúng một lần

Với mỗi i:

\[
x_{i1}+x_{i2}=1.
\]

### 10.4. Giới hạn sức chứa

Mỗi khung có tối đa hai công việc:

\[
x_{A1}+x_{B1}+x_{C1}\leq2,
\]

\[
x_{A2}+x_{B2}+x_{C2}\leq2.
\]

### 10.5. Xung đột tài nguyên

A và B không thể cùng khung:

\[
x_{At}+x_{Bt}\leq1,\qquad t\in\{1,2\}.
\]

### 10.6. Mô hình và nhận xét

Mô hình trên chỉ cần tìm một lịch khả thi. Nếu muốn tối ưu, cần thêm mục tiêu, chẳng hạn tối thiểu hóa chi phí đổi ca hoặc cân bằng tải giữa hai khung.

Điểm quan trọng là biến nhị phân diễn đạt quyết định có/không. Nếu dùng biến liên tục, nghiệm như \(x_{A1}=0.5\) có thể xuất hiện, nhưng không phải một lịch thực tế.

## 11. Ví dụ đầy đủ: mô hình mạng

### 11.1. Đồ thị

Một mạng có tập nút V và tập cạnh E. Mỗi cạnh e có chi phí \(c_e\). Cần tìm đường đi từ nút nguồn s đến nút đích t với tổng chi phí nhỏ nhất.

### 11.2. Biến

Với mỗi cạnh e:

\[
x_e=
\begin{cases}
1,&\text{nếu đường đi sử dụng cạnh e},\\
0,&\text{nếu không}.
\end{cases}
\]

### 11.3. Hàm mục tiêu

\[
\min\sum_{e\in E}c_ex_e.
\]

### 11.4. Bảo toàn luồng

Với mỗi nút v, đặt \(B_{ve}=1\) nếu cạnh e đi ra khỏi v, \(B_{ve}=-1\) nếu cạnh e đi vào v, và 0 nếu không liên thuộc.

Điều kiện:

\[
\sum_{e\in E}B_{ve}x_e=
\begin{cases}
1,&v=s,\\
-1,&v=t,\\
0,&v\notin\{s,t\}.
\end{cases}
\]

Đây là mô hình luồng đơn vị. Với đồ thị có chi phí không âm và các điều kiện thích hợp, nghiệm biểu diễn một đường đi chi phí nhỏ nhất. Nếu cần cấm chu trình hoặc xử lý nhiều luồng, có thể cần thêm cấu trúc và ràng buộc.

## 12. Biến và giả thiết trong mô hình thuật toán

### 12.1. Đếm thao tác

Khi phân tích thuật toán, biến n thường biểu diễn kích thước đầu vào. Ta có thể định nghĩa:

\[
T(n)=\text{số thao tác cơ bản khi xử lý đầu vào kích thước n}.
\]

Miền giá trị:

\[
n\in\mathbb Z_{\geq0}.
\]

### 12.2. Chọn thao tác cơ bản

Giả thiết mỗi phép so sánh hoặc phép gán có chi phí hằng số là một mô hình trừu tượng. Nó giúp phân tích số thao tác độc lập với phần cứng.

Nếu cần ước lượng thời gian thực, cần thêm tham số như tốc độ CPU, truy cập bộ nhớ, độ trễ I/O và chi phí đồng bộ.

### 12.3. Trường hợp tốt, trung bình và xấu

Một thuật toán có thể có số thao tác phụ thuộc cách dữ liệu được sắp xếp. Cần xác định mô hình đầu vào:

- Trường hợp tốt nhất.
- Trường hợp xấu nhất.
- Kỳ vọng theo một phân phối đầu vào.

Giả thiết phân phối xác suất phải được nêu rõ nếu dùng thời gian chạy trung bình.

### 12.4. Mô hình RAM

Mô hình RAM (Random Access Machine) thường giả định một số thao tác cơ bản trên từ máy có chi phí hằng số. Đây là mô hình thuận tiện cho phân tích thuật toán, nhưng có giới hạn khi kích thước số nguyên, cache, truy cập đĩa hoặc song song hóa trở nên quan trọng.

### 12.5. Khi giả thiết thay đổi

Nếu số nguyên có thể dài tùy ý, phép cộng và nhân không còn có chi phí hằng số theo số bit. Nếu dữ liệu không nằm trong bộ nhớ chính, chi phí I/O có thể chi phối. Mô hình cần được chọn theo câu hỏi thực tế.

## 13. Mô hình có dữ liệu không chắc chắn

### 13.1. Tham số không chắc chắn

Trong thực tế, nhu cầu, thời gian xử lý hoặc tỷ lệ lỗi có thể chưa biết chính xác. Có một số cách biểu diễn:

- Dùng giá trị dự báo trung bình.
- Dùng khoảng giá trị.
- Dùng biến ngẫu nhiên với phân phối xác suất.
- Dùng nhiều kịch bản.

Mỗi cách trả lời một loại câu hỏi khác nhau.

### 13.2. Mô hình khoảng

Nếu thời gian xử lý nằm trong khoảng:

\[
t\in[4,7]\text{ phút},
\]

ta có thể phân tích phương án trong các trường hợp nhanh nhất và chậm nhất.

### 13.3. Mô hình xác suất

Nếu X là thời gian xử lý ngẫu nhiên:

\[
X\sim\text{một phân phối đã chọn},
\]

ta có thể quan tâm đến:

\[
E[X],\qquad P(X\leq d),\qquad \operatorname{Var}(X).
\]

Phân phối cần được ước lượng từ dữ liệu hoặc biện minh từ cơ chế phát sinh.

### 13.4. Mô hình kịch bản

Ví dụ nhu cầu có ba kịch bản:

| Kịch bản | Nhu cầu | Xác suất |
|---|---:|---:|
| Thấp | 80 | 0,2 |
| Trung bình | 100 | 0,5 |
| Cao | 130 | 0,3 |

Giá trị kỳ vọng:

\[
E[D]=0.2(80)+0.5(100)+0.3(130)=105.
\]

Tuy nhiên, chọn kế hoạch theo nhu cầu kỳ vọng 105 không bảo đảm đáp ứng kịch bản cao. Nếu thiếu hàng gây thiệt hại lớn, cần xét thêm rủi ro hoặc mức phục vụ.

### 13.5. Phân biệt dự báo và giả thiết

Một dự báo là kết quả ước lượng từ dữ liệu hoặc mô hình. Một giả thiết là điều ta chấp nhận để tiến hành phân tích. Không nên trình bày một dự báo có độ bất định cao như một sự thật chắc chắn.

## 14. Chọn mức chi tiết phù hợp

### 14.1. Mô hình quá đơn giản

Mô hình quá đơn giản có thể bỏ qua yếu tố quyết định:

- Bỏ độ trễ mạng trong bài toán phân bổ máy chủ.
- Bỏ thời gian thiết lập trong bài toán lập lịch.
- Bỏ giới hạn nguyên trong bài toán đếm thiết bị.
- Bỏ xác suất lỗi trong bài toán độ tin cậy.

Kết quả có thể đẹp về toán học nhưng không áp dụng được.

### 14.2. Mô hình quá phức tạp

Mô hình quá chi tiết có thể:

- Cần dữ liệu không thể thu thập.
- Khó giải hoặc khó kiểm chứng.
- Tạo nhiều tham số không thể ước lượng.
- Che khuất yếu tố thực sự ảnh hưởng đến quyết định.

Độ phức tạp chỉ có ích nếu cải thiện câu trả lời đủ nhiều so với chi phí bổ sung.

### 14.3. Mô hình phân cấp

Có thể bắt đầu bằng mô hình đơn giản, sau đó thêm chi tiết khi phát hiện sai lệch:

1. Mô hình cơ sở với ít biến và giả thiết rõ.
2. Kiểm tra với dữ liệu và trường hợp thực tế.
3. Xác định yếu tố gây sai lệch.
4. Bổ sung biến, ràng buộc hoặc bất định cần thiết.
5. Đánh giá lại độ chính xác và chi phí tính toán.

Đây là cách phát triển mô hình theo từng vòng, tránh xây dựng một hệ thống phức tạp ngay từ đầu.

## 15. Kiểm chứng và xác nhận mô hình

### 15.1. Kiểm tra tính nhất quán nội bộ

Verification hỏi: mô hình hoặc chương trình giải mô hình có được xây dựng đúng theo đặc tả toán học không?

Các kiểm tra thường dùng:

- Kích thước vector và ma trận phù hợp.
- Đơn vị của các vế tương thích.
- Mọi biến có miền giá trị hợp lệ.
- Không có ràng buộc mâu thuẫn do lỗi ký hiệu.
- Các phương trình bảo toàn được thỏa.
- Kết quả tính toán đáp ứng dung sai số.

### 15.2. Xác nhận với thực tế

Validation hỏi: mô hình có phản ánh đủ tốt tình huống thực tế cho mục đích đã nêu không?

Có thể:

- So sánh dự đoán với dữ liệu chưa dùng để xây dựng mô hình.
- Nhờ chuyên gia kiểm tra giả thiết.
- So sánh với quy trình thực tế.
- Kiểm tra các trường hợp biên.
- Đánh giá sai số theo tiêu chí nghiệp vụ.

Một mô hình có thể được triển khai đúng về lập trình nhưng vẫn không phù hợp với thực tế.

### 15.3. Kiểm tra trường hợp biên

Thử những trường hợp:

- Không có đầu vào.
- Một đối tượng duy nhất.
- Tài nguyên bằng 0.
- Nhu cầu vượt công suất.
- Tất cả công việc có cùng thời hạn.
- Một tham số đạt cận trên hoặc cận dưới.

Các trường hợp này thường bộc lộ giả thiết ngầm hoặc lỗi miền giá trị.

### 15.4. Kiểm tra bằng ví dụ nhỏ

Với mô hình thuật toán hoặc mạng, có thể tạo một trường hợp nhỏ để tính bằng tay rồi so sánh kết quả của chương trình. Ví dụ nhỏ giúp phát hiện lỗi chỉ số, chiều cạnh hoặc dấu trong ràng buộc.

### 15.5. Kiểm tra bảo toàn

Nhiều mô hình có đại lượng cần được bảo toàn:

- Tổng khối lượng.
- Tổng luồng vào và ra.
- Số lượng công việc được gán.
- Tổng xác suất bằng 1.
- Tổng ngân sách được phân bổ và phần còn lại.

Các đẳng thức bảo toàn là phép kiểm tra mạnh đối với tính đúng đắn.

## 16. Phân tích độ nhạy và tính vững

### 16.1. Độ nhạy

Phân tích độ nhạy xem kết quả thay đổi thế nào khi tham số đầu vào thay đổi.

Ví dụ, nếu chi phí mỗi đơn vị tăng 10%, phương án tối ưu có còn giữ nguyên không? Nếu công suất máy chủ giảm, số yêu cầu tối đa thay đổi bao nhiêu?

### 16.2. Thay đổi một tham số

Có thể thay đổi lần lượt một tham số:

\[
p\leftarrow p+\Delta p
\]

và tính lại đầu ra. Cách này giúp hiểu tác động cục bộ nhưng không cho biết tác động kết hợp của nhiều tham số.

### 16.3. Kịch bản kết hợp

Một kịch bản có thể thay đổi đồng thời nhu cầu, chi phí và công suất. Cần ghi rõ tổ hợp tham số nào được xem là thấp, cơ sở hoặc cao.

### 16.4. Tính vững

Một quyết định vững (robust) là quyết định vẫn chấp nhận được trong nhiều tình huống hợp lý, thay vì chỉ tốt nhất ở một bộ tham số duy nhất.

Ví dụ, một lịch làm việc có thể không tối ưu tuyệt đối trong trường hợp bình thường nhưng vẫn đáp ứng được khi một công việc bị trễ.

### 16.5. Không nhầm tối ưu với vững

Tối ưu theo một mô hình xác định không đồng nghĩa với vững trước mọi biến động. Khi bất định quan trọng, có thể cần tối ưu hóa bền vững, tối ưu hóa ngẫu nhiên hoặc đánh giá nhiều kịch bản.

## 17. Từ mô hình toán học đến thuật toán

### 17.1. Đặc tả đầu vào và đầu ra

Sau khi có mô hình, cần xác định:

- Dữ liệu đầu vào nào cần cung cấp?
- Đơn vị và kiểu dữ liệu của mỗi trường?
- Đầu ra cần trả về là gì?
- Điều kiện nào phải được kiểm tra trước khi tính?
- Cần xử lý trường hợp không có nghiệm như thế nào?

### 17.2. Bất biến

Bất biến (invariant) là điều kiện phải luôn đúng trong quá trình thực thi hoặc sau mỗi bước cập nhật.

Ví dụ, khi phân bổ công việc:

\[
\sum_t x_{it}=1
\]

phải đúng sau khi hoàn tất lịch cho mỗi công việc i.

Trong thuật toán xử lý hàng đợi, số phần tử không thể âm:

\[
q_t\geq0.
\]

Các bất biến giúp chuyển giả thiết và ràng buộc toán học thành điều kiện kiểm thử phần mềm.

### 17.3. Kiểu dữ liệu phản ánh miền

Nếu biến chỉ nhận đúng/sai, dùng kiểu Boolean. Nếu biến đếm số lượng, dùng kiểu nguyên. Nếu biến biểu diễn tỷ lệ, dùng số thực hoặc kiểu số thập phân phù hợp.

Kiểu dữ liệu của chương trình cần phản ánh miền giá trị của mô hình. Tuy nhiên, kiểu dữ liệu máy tính còn có giới hạn biểu diễn như tràn số, độ chính xác và miền giá trị hữu hạn.

### 17.4. Kiểm tra đầu vào

Đầu vào cần được xác thực:

- Số lượng không âm.
- Tỷ lệ nằm trong khoảng cho phép.
- Mã đối tượng tồn tại.
- Thời điểm bắt đầu không sau thời điểm kết thúc.
- Tổng xác suất được chuẩn hóa.

Việc kiểm tra này ngăn dữ liệu ngoài miền làm mô hình mất ý nghĩa.

## 18. Những lỗi thường gặp khi mô hình hóa

- **Bắt đầu bằng công thức trước khi xác định câu hỏi:** dễ tạo mô hình không giải quyết đúng nhu cầu.
- **Không nêu ranh giới:** người đọc không biết những yếu tố nào đã bị bỏ qua.
- **Nhầm biến với tham số:** dữ liệu đã biết và quyết định cần tìm có vai trò khác nhau.
- **Không khai báo miền giá trị:** nghiệm phân số có thể xuất hiện cho đại lượng cần nguyên.
- **Dùng biến nhị phân cho đại lượng nhiều trạng thái:** cần nhiều biến hoặc cách mã hóa phù hợp.
- **Coi nhãn phân loại là số:** phép cộng và so sánh số học có thể không có ý nghĩa với nhãn.
- **Bỏ đơn vị:** mô hình có thể cộng hoặc so sánh đại lượng không tương thích.
- **Giả định tuyến tính không được kiểm tra:** chiết khấu, phí cố định hoặc tương tác có thể làm quan hệ phi tuyến.
- **Ẩn giả thiết về thời gian:** trung bình ngày không giống giá trị tại từng thời điểm.
- **Nhầm giả thiết với ràng buộc:** một điều được giả định đúng không phải lúc nào cũng là điều kiện quyết định phải thỏa.
- **Dùng dữ liệu dự báo như dữ liệu chắc chắn:** cần mô tả mức bất định.
- **Quên trường hợp không khả thi:** có thể không tồn tại phương án thỏa mọi ràng buộc.
- **Làm tròn nghiệm mà không kiểm tra:** làm tròn có thể phá tính khả thi.
- **Không kiểm tra mô hình với thực tế:** mô hình đúng nội bộ chưa chắc phản ánh đúng hệ thống.
- **Thêm quá nhiều chi tiết:** tăng số tham số mà không cải thiện câu trả lời có thể làm mô hình khó dùng.
- **Không ghi phiên bản giả thiết:** kết quả không thể tái lập nếu không biết bộ giả thiết đã dùng.

## 19. Quy trình thực hành tổng hợp

Khi nhận một bài toán thực tế, hãy làm theo trình tự:

1. **Viết câu hỏi:** nêu chính xác điều cần dự đoán, giải thích hoặc quyết định.
2. **Chọn ranh giới:** xác định đối tượng, thời gian và không gian được xét.
3. **Liệt kê dữ liệu:** tách dữ liệu quan sát, tham số đã biết và dữ liệu còn thiếu.
4. **Đặt biến:** ghi tên, ý nghĩa, đơn vị và vai trò của từng biến.
5. **Chọn miền giá trị:** liên tục, nguyên, nhị phân, phân loại hoặc vector.
6. **Nêu giả thiết:** ghi rõ điều được xem là cố định, độc lập, tuyến tính hoặc có thể chia nhỏ.
7. **Viết quan hệ:** chuyển các câu mô tả thành phương trình, bất đẳng thức, hàm hoặc cấu trúc đồ thị.
8. **Xác định tiêu chí:** nếu cần chọn phương án, nêu rõ hàm mục tiêu và lý do.
9. **Kiểm tra thứ nguyên:** bảo đảm đơn vị trong từng quan hệ tương thích.
10. **Kiểm tra khả thi:** tìm xem có phương án nào thỏa các điều kiện hay không.
11. **Giải hoặc mô phỏng:** chọn phương pháp phù hợp với cấu trúc mô hình.
12. **Kiểm chứng:** thử ví dụ nhỏ, trường hợp biên, bất biến và dữ liệu thực.
13. **Phân tích độ nhạy:** xem kết quả thay đổi khi tham số hoặc giả thiết thay đổi.
14. **Diễn giải giới hạn:** nêu rõ kết quả có thể và không thể kết luận điều gì.
15. **Cập nhật mô hình:** bổ sung chi tiết chỉ khi có bằng chứng hoặc nhu cầu cụ thể.

## 20. Tự kiểm tra

1. Mô hình toán học khác tình huống thực tế ở điểm nào?
2. Vì sao phải xác định câu hỏi và ranh giới trước khi đặt biến?
3. Phân biệt biến quyết định, tham số và biến trạng thái.
4. Miền giá trị của biến có vai trò gì?
5. Khi nào nên dùng biến liên tục, nguyên và nhị phân?
6. Vì sao nhãn phân loại không thể tự động dùng như số?
7. Giả thiết tuyến tính có ý nghĩa gì?
8. Phân biệt định nghĩa, miền giá trị, giả thiết và ràng buộc.
9. Vì sao cần kiểm tra đơn vị?
10. Mô hình tất định khác mô hình xác suất thế nào?
11. Verification và validation khác nhau ra sao?
12. Bất biến giúp ích gì khi chuyển mô hình thành thuật toán?
13. Vì sao làm tròn nghiệm có thể làm mất tính khả thi?
14. Phân tích độ nhạy trả lời câu hỏi gì?
15. Khi nào nên tăng mức chi tiết của mô hình?

**Gợi ý trả lời:**

1. Mô hình là biểu diễn có chọn lọc, chỉ giữ yếu tố liên quan đến câu hỏi.
2. Vì câu hỏi và ranh giới quyết định đối tượng, dữ liệu và mức chi tiết cần thiết.
3. Biến quyết định là lựa chọn cần tìm; tham số là dữ liệu cố định trong lần giải; biến trạng thái mô tả tình trạng hệ thống tại một thời điểm.
4. Nó giới hạn các giá trị hợp lệ và ảnh hưởng đến cấu trúc thuật toán giải.
5. Liên tục cho đại lượng chia nhỏ; nguyên cho số đếm; nhị phân cho quyết định có/không.
6. Nhãn không có khoảng cách số học tự nhiên; cần mã hóa có ý nghĩa.
7. Mức đóng góp của từng biến được xem là cộng tuyến tính và hệ số không đổi.
8. Định nghĩa nêu ý nghĩa ký hiệu; miền nêu giá trị được phép; giả thiết nêu điều chấp nhận; ràng buộc là điều nghiệm phải thỏa.
9. Để tránh cộng hoặc so sánh các đại lượng không cùng thứ nguyên.
10. Mô hình tất định dùng tham số cố định; mô hình xác suất biểu diễn biến động bằng biến ngẫu nhiên hoặc phân phối.
11. Verification kiểm tra mô hình/chương trình có được xây đúng theo đặc tả; validation kiểm tra mô hình có phù hợp thực tế cho mục đích sử dụng.
12. Bất biến chuyển điều kiện toán học thành điều kiện luôn phải giữ trong quá trình thực thi.
13. Vì giá trị sau làm tròn có thể vi phạm phương trình, bất đẳng thức hoặc miền nguyên.
14. Nó xem kết quả thay đổi thế nào khi dữ liệu hoặc giả thiết thay đổi.
15. Khi mô hình cơ sở không giải thích đủ sai lệch quan trọng hoặc nhu cầu quyết định yêu cầu thêm chi tiết.

## 21. Kết nối với các chủ đề tiếp theo

Mô hình hóa bắt đầu bằng câu hỏi và ranh giới, sau đó xác định đối tượng, biến, tham số, miền giá trị và giả thiết. Các quan hệ toán học biến mô tả tự nhiên thành cấu trúc có thể suy luận; đơn vị giúp kiểm tra tính nhất quán; xác nhận với dữ liệu và trường hợp biên giúp đánh giá mức phù hợp của mô hình.

Khi mô hình được chuyển thành thuật toán, miền giá trị trở thành kiểu dữ liệu và bất biến trở thành điều kiện kiểm tra. Khi dữ liệu không chắc chắn, cần dùng khoảng, kịch bản hoặc mô hình xác suất. Những kỹ năng này là nền tảng để tiếp tục học tối ưu hóa, mô hình đồ thị, xác suất, phân tích thuật toán, mô phỏng và thiết kế hệ thống phần mềm.
