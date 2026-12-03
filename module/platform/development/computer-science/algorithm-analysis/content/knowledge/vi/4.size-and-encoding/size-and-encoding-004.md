# Kích thước mảng, độ dài chuỗi và độ dài của mỗi phần tử

Khi phân tích một thuật toán, ký hiệu \(n\) thường được dùng để chỉ kích thước đầu vào. Tuy nhiên, “kích thước” có thể mang nhiều nghĩa. Với một mảng, \(n\) thường là số phần tử. Với một tập chuỗi, số chuỗi cũng có thể là \(n\), nhưng mỗi chuỗi lại có độ dài riêng. Một mảng gồm một nghìn số nguyên máy và một mảng gồm một nghìn tài liệu văn bản có cùng số phần tử, nhưng lượng dữ liệu cần đọc, lưu trữ và xử lý có thể chênh lệch rất lớn.

Để phân tích đúng, cần mô tả cả **số lượng phần tử** lẫn **kích thước của từng phần tử**. Bài học này dùng \(n\) cho số phần tử, \(L_i\) cho độ dài phần tử thứ \(i\), \(L_{\max}\) cho độ dài lớn nhất và \(N\) cho tổng độ dài dữ liệu. Những tham số này giúp diễn đạt chính xác chi phí của việc duyệt, so sánh, tìm kiếm, sao chép và lưu trữ dữ liệu có kích thước biến đổi.

## 1. Kích thước mảng: số phần tử, độ dài và sức chứa

Với một mảng một chiều, **độ dài logic** là số phần tử hiện đang thuộc dữ liệu. Ta ký hiệu số lượng này là \(n\). Trong một số cấu trúc, vùng nhớ đã cấp phát có thể chứa được nhiều phần tử hơn số phần tử hiện có. Sức chứa đó thường được gọi là capacity và ký hiệu là \(C\), với \(C\geq n\).

| Đại lượng | Ý nghĩa | Dùng để phân tích |
|---|---|---|
| \(n\) | Số phần tử đang có trong mảng | Số lần lặp khi duyệt các phần tử |
| \(C\) | Số vị trí có thể chứa trong vùng nhớ đã cấp phát | Dung lượng vùng nhớ được cấp phát |
| \(w\) | Kích thước một phần tử theo byte hoặc bit | Dung lượng dữ liệu phần tử cố định |

Nếu mỗi phần tử có kích thước cố định \(w\) byte và mảng lưu trực tiếp \(n\) phần tử, vùng dữ liệu chiếm:

\[
S(n)=n\cdot w
\]

Với \(w\) là hằng số, dung lượng này là \(\Theta(n)\). Nếu tính cả vùng nhớ đã cấp phát, dung lượng phần tử là \(Cw\), có thể lớn hơn \(nw\). Vì vậy, khi báo cáo bộ nhớ cần phân biệt dữ liệu đang dùng với dung lượng đã cấp phát.

Ví dụ, một mảng có 1.000 phần tử số nguyên 8 byte có 8.000 byte dữ liệu phần tử. Nếu cấu trúc đã cấp phát chỗ cho 2.048 phần tử, vùng chứa phần tử có dung lượng 16.384 byte, chưa kể metadata hoặc phần quản lý của môi trường chạy.

### Mảng có phần tử kích thước cố định

Với mảng số nguyên máy, mảng số thực có độ chính xác cố định hoặc mảng các bản ghi có kích thước cố định, có thể dùng \(n\) làm tham số chính. Duyệt toàn bộ mảng cần \(\Theta(n)\) lần xử lý phần tử. Truy cập phần tử theo chỉ số trong mô hình mảng truy cập ngẫu nhiên thường có chi phí \(O(1)\).

Kết luận này dựa trên giả định rằng mỗi phần tử chiếm số byte cố định và thao tác trên phần tử được tính theo mô hình đã chọn. Nếu một phần tử thực chất chứa một vùng dữ liệu lớn, chẳng hạn một chuỗi hoặc một mảng con, chỉ đếm số phần tử bên ngoài sẽ chưa mô tả hết chi phí.

### Mảng có cấu trúc lồng nhau

Một mảng có thể chứa các mảng con với độ dài khác nhau. Gọi \(n\) là số mảng con và \(L_i\) là số phần tử trong mảng con thứ \(i\). Tổng số phần tử ở tầng trong là:

\[
N=\sum_{i=1}^{n}L_i
\]

Nếu duyệt mọi phần tử ở cả hai tầng, thời gian là \(\Theta(n+N)\), hoặc \(\Theta(N)\) khi mỗi mảng con có ít nhất một phần tử và do đó \(N\geq n\). Nếu các mảng con có thể rỗng, biểu thức \(\Theta(n+N)\) thể hiện cả chi phí duyệt danh sách ngoài lẫn tổng số phần tử bên trong.

Ví dụ, một bảng dữ liệu có 100 hàng nhưng mỗi hàng có số cột khác nhau. Số hàng là 100; tổng số ô là tổng số cột của tất cả các hàng. Thuật toán xử lý từng ô cần được phân tích theo tổng số ô, không chỉ theo số hàng.

## 2. Độ dài của từng phần tử và tổng kích thước dữ liệu

Với một dãy gồm \(n\) phần tử có độ dài thay đổi, đặt:

- \(L_i\): độ dài của phần tử thứ \(i\).
- \(L_{\max}=\max_{1\leq i\leq n}L_i\): độ dài lớn nhất.
- \(L_{\min}=\min_{1\leq i\leq n}L_i\): độ dài nhỏ nhất.
- \(N=\sum_{i=1}^{n}L_i\): tổng độ dài của tất cả phần tử.
- \(\bar L=N/n\): độ dài trung bình nếu \(n>0\).

Tổng kích thước \(N\) thường là tham số quan trọng khi thuật toán phải đọc hoặc xử lý toàn bộ nội dung của mọi phần tử.

Ví dụ, có ba chuỗi:

    ["cat", "algorithm", "AI"]

Số chuỗi là \(n=3\). Nếu đo độ dài theo số ký tự ASCII, các độ dài lần lượt là 3, 9 và 2. Khi đó:

\[
L_{\max}=9,\qquad N=3+9+2=14
\]

Một vòng lặp chỉ xử lý từng chuỗi như một đối tượng có thể thực hiện 3 lần. Nhưng nếu thuật toán phải đọc mọi ký tự thì tổng số ký tự được xử lý là 14.

### Quan hệ giữa các tham số

Với \(n>0\), ta có:

\[
nL_{\min}\leq N\leq nL_{\max}
\]

Và:

\[
L_{\min}\leq\bar L\leq L_{\max}
\]

Các quan hệ này giúp chuyển đổi giữa cách biểu diễn theo độ dài tối đa và theo tổng độ dài. Nếu mọi phần tử có cùng độ dài \(L\), thì \(N=nL\). Nếu độ dài biến đổi lớn, dùng \(N\) thường phản ánh chính xác lượng dữ liệu cần xử lý hơn.

Không nên mặc định \(L_{\max}\) là hằng số. Với dữ liệu do người dùng cung cấp, một chuỗi có thể dài tùy ý theo kích thước đầu vào. Chỉ khi đặc tả hoặc định dạng dữ liệu đặt giới hạn cố định cho độ dài phần tử, ta mới có thể xem \(L_{\max}=O(1)\).

## 3. Độ dài chuỗi được đo như thế nào?

Từ “độ dài chuỗi” có thể chỉ số byte, số đơn vị mã hóa, số điểm mã Unicode hoặc số ký tự người dùng nhìn thấy. Các đại lượng này không phải lúc nào cũng bằng nhau.

### Byte, code unit, code point và grapheme cluster

- **Byte:** đơn vị lưu trữ dữ liệu. Một chuỗi UTF-8 có thể dùng từ 1 đến 4 byte cho mỗi điểm mã Unicode hợp lệ.
- **Code unit:** đơn vị cơ bản của một cách mã hóa. UTF-16 dùng code unit 16 bit; một số điểm mã cần một cặp surrogate gồm hai code unit.
- **Code point:** một giá trị mã Unicode. Một ký tự hiển thị có thể gồm nhiều điểm mã.
- **Grapheme cluster:** một nhóm điểm mã thường được hiển thị như một ký tự mà người dùng cảm nhận, ví dụ một chữ cái kết hợp với dấu.

Ví dụ, một chữ cái có dấu có thể được biểu diễn bằng một điểm mã dựng sẵn hoặc bằng chữ cái cơ sở cộng với dấu kết hợp. Hai chuỗi nhìn giống nhau có thể có số điểm mã và số byte khác nhau. Emoji cũng có thể gồm nhiều điểm mã kết hợp với nhau.

Do đó, trước khi dùng \(L_i\), cần ghi rõ đang đo:

1. Số byte trong biểu diễn lưu trữ.
2. Số code unit của môi trường lập trình.
3. Số điểm mã Unicode.
4. Số grapheme cluster theo cách người dùng cảm nhận.

Phân tích đọc tệp hoặc truyền dữ liệu thường dùng số byte. Thuật toán xử lý văn bản có thể dùng code point hoặc grapheme cluster tùy yêu cầu. Một hàm lấy độ dài chuỗi trong ngôn ngữ lập trình có thể trả về code unit thay vì số ký tự hiển thị; cần kiểm tra đúng ngữ nghĩa của hàm.

### Ví dụ về UTF-8

Giả sử một chuỗi có 10 điểm mã ASCII và 5 điểm mã thuộc nhóm cần 3 byte trong UTF-8. Chuỗi có 15 điểm mã nhưng kích thước mã hóa là:

\[
10\cdot1+5\cdot3=25\text{ byte}
\]

Nếu đọc tệp, sao chép chuỗi hoặc gửi qua mạng, chi phí dữ liệu phụ thuộc 25 byte. Nếu bài toán đếm số điểm mã, tham số độ dài tương ứng là 15. Hai phép đo đều đúng cho mục tiêu riêng.

## 4. Chi phí của các thao tác trên mảng và phần tử biến độ dài

Khi phần tử có kích thước cố định, nhiều thao tác thường được mô tả theo \(n\). Khi phần tử có kích thước thay đổi, chi phí cần tính thêm lượng dữ liệu được xử lý.

| Thao tác | Mảng phần tử cố định | Phần tử có độ dài thay đổi |
|---|---|---|
| Duyệt mọi phần tử | \(\Theta(n)\) | \(\Theta(n)\) nếu chỉ thăm mỗi phần tử; \(\Theta(n+N)\) nếu đọc toàn bộ nội dung |
| Tính tổng độ dài | Không cần nếu độ dài cố định | \(\Theta(n)\) nếu chỉ đọc metadata độ dài; \(\Theta(n+N)\) nếu phải quét nội dung để xác định độ dài |
| Sao chép toàn bộ dữ liệu | \(\Theta(n)\) phần tử | \(\Theta(n+N)\) nếu sao chép cả cấu trúc và nội dung |
| So sánh hai phần tử | \(O(1)\) với phần tử máy cố định | Phụ thuộc số byte hoặc ký tự cần kiểm tra |
| Tìm phần tử | Có thể là \(O(n)\) phép so sánh | Cộng thêm chi phí so sánh từng phần tử |

### Duyệt và xử lý toàn bộ nội dung

Nếu chỉ đếm số đối tượng trong mảng, vòng lặp có \(n\) lần. Nếu mỗi lần lặp đọc toàn bộ chuỗi ở vị trí đó, tổng số ký tự hoặc byte được đọc là \(N\). Cận thời gian theo lượng dữ liệu là \(O(n+N)\).

Ví dụ:

    total = 0
    for each text in texts:
        for each byte in text:
            total = total + 1

Vòng lặp ngoài chạy \(n\) lần; tổng số lần chạy của vòng lặp trong trên toàn bộ chương trình là \(N\). Tổng thời gian là \(\Theta(n+N)\). Nếu mỗi chuỗi không rỗng, \(N\geq n\), có thể rút gọn thành \(\Theta(N)\).

### Sao chép chuỗi và mảng chuỗi

Sao chép một chuỗi cần đọc và ghi lượng dữ liệu tỷ lệ với độ dài của nó, nên có chi phí \(\Theta(L_i)\) theo byte nếu sao chép toàn bộ biểu diễn. Sao chép một mảng gồm \(n\) chuỗi thường cần xử lý cả cấu trúc mảng lẫn nội dung:

\[
T_{\text{copy}}=\Theta(n+N)
\]

Biểu thức này giả định mỗi phần tử cần một thao tác cố định để xử lý tham chiếu hoặc metadata, đồng thời toàn bộ nội dung \(N\) byte được sao chép. Một môi trường có thể dùng chia sẻ dữ liệu hoặc copy-on-write, nên chi phí thực tế của phép gán tham chiếu có thể khác; cần phân biệt sao chép cấu trúc với sao chép sâu nội dung.

### So sánh hai chuỗi

So sánh từ điển hai chuỗi thường dừng tại vị trí đầu tiên khác nhau hoặc khi một chuỗi kết thúc. Với hai chuỗi có độ dài \(L_1,L_2\), số đơn vị cần kiểm tra trong trường hợp xấu nhất là:

\[
O(\min(L_1,L_2)+1)
\]

Số hạng cộng thêm biểu diễn thao tác xác định chuỗi ngắn hơn đã kết thúc khi phần tiền tố chung kéo dài đến hết chuỗi đó. Nếu hai chuỗi giống hệt nhau, thuật toán cần xác nhận toàn bộ phần nội dung và độ dài. Nếu chúng khác ngay ký tự đầu, phép so sánh có thể kết thúc rất sớm.

Với độ dài tối đa \(L_{\max}\), một cận đơn giản cho một phép so sánh là \(O(L_{\max})\). Khi phân tích trường hợp xấu nhất, không được giả định các chuỗi thường khác nhau ở đầu.

## 5. Ví dụ: tìm kiếm trong danh sách chuỗi

Cho danh sách \(n\) chuỗi, cần kiểm tra một chuỗi truy vấn \(q\) có xuất hiện hay không. Thuật toán tìm kiếm tuần tự so sánh \(q\) lần lượt với từng phần tử và dừng khi tìm thấy kết quả.

Gọi \(Q\) là độ dài chuỗi truy vấn, \(L_i\) là độ dài chuỗi thứ \(i\). Một phép so sánh ở vị trí \(i\) có thể cần \(O(\min(Q,L_i)+1)\) thao tác trong trường hợp xấu nhất. Nếu phải kiểm tra cả danh sách, tổng chi phí có cận:

\[
O\left(n+\sum_{i=1}^{n}\min(Q,L_i)\right)
\]

Số hạng \(n\) bao gồm chi phí xử lý từng phần tử và xác định điều kiện kết thúc. Nếu mọi chuỗi có độ dài không vượt quá \(L\), một cận đơn giản là:

\[
O(n(L+1))
\]

Khi \(L\geq1\), thường viết \(O(nL)\). Nếu mỗi chuỗi đều có độ dài \(L\) và dữ liệu truy vấn buộc phải so sánh hết từng chuỗi, trường hợp xấu nhất có thể đạt \(\Theta(nL)\).

Điều này giải thích vì sao hai danh sách có cùng \(n\) phần tử nhưng thời gian tìm kiếm khác nhau. Danh sách gồm mã ngắn có thể được xử lý nhanh hơn danh sách gồm tài liệu dài, dù số lần so sánh phần tử giống nhau.

## 6. Ví dụ: sắp xếp các chuỗi

Giả sử cần sắp xếp \(n\) chuỗi theo thứ tự từ điển. Một thuật toán sắp xếp dựa trên so sánh có thể thực hiện \(O(n\log n)\) phép so sánh trong trường hợp xấu nhất. Nhưng mỗi phép so sánh không nhất thiết là \(O(1)\).

Nếu mọi chuỗi có độ dài tối đa \(L_{\max}\), một cận trên đơn giản cho tổng thời gian là:

\[
O(n\log n\cdot L_{\max})
\]

Nếu gọi \(N=\sum_i L_i\), ta có \(L_{\max}\leq N\), nhưng thay \(L_{\max}\) bằng trung bình \(\bar L\) chỉ hợp lệ khi có giả định hoặc phân tích cụ thể về số ký tự thực sự được kiểm tra trong các lần so sánh. Không thể tự động kết luận thời gian là \(O(n\log n\cdot\bar L)\) trong trường hợp xấu nhất chỉ từ định nghĩa trung bình.

Trong một số thuật toán sắp xếp chuỗi chuyên biệt, việc dùng tiền tố chung hoặc xử lý theo ký tự có thể giảm số ký tự phải kiểm tra. Khi đó, cần phân tích số ký tự được đọc thực tế và cấu trúc dữ liệu, thay vì áp dụng máy móc cận của sắp xếp so sánh tổng quát.

## 7. Bộ nhớ của mảng chứa phần tử biến độ dài

Với mảng chứa \(n\) chuỗi, có thể tách dung lượng thành:

1. Vùng lưu cấu trúc mảng, chẳng hạn \(n\) tham chiếu hoặc vị trí mô tả phần tử.
2. Vùng lưu nội dung các chuỗi, tổng cộng \(N\) byte nếu độ dài được đo bằng byte.
3. Metadata, độ dài, căn chỉnh bộ nhớ và phần quản lý của môi trường chạy.

Trong mô hình trừu tượng bỏ qua metadata hoặc tính chúng là hằng số trên mỗi phần tử, dung lượng là:

\[
S(n,N)=\Theta(n+N)
\]

Nếu mỗi chuỗi được lưu trực tiếp trong một vùng cố định dài \(L_{\max}\), vùng dữ liệu có thể cần \(\Theta(nL_{\max})\) chỗ, kể cả khi nhiều chuỗi ngắn. Nếu lưu chuỗi với độ dài thực tế và vùng dữ liệu được đóng gói, tổng nội dung là \(\Theta(N)\), cộng thêm cấu trúc quản lý \(\Theta(n)\).

Đối với mảng hai chiều có \(r\) hàng và \(c\) cột, nếu mỗi ô có kích thước cố định \(w\), dung lượng dữ liệu là \(\Theta(rcw)\). Nếu mỗi ô chứa chuỗi độ dài \(L_{ij}\), tổng kích thước nội dung là:

\[
N=\sum_{i=1}^{r}\sum_{j=1}^{c}L_{ij}
\]

Khi đó, dung lượng mô hình hóa là \(\Theta(rc+N)\) nếu mỗi ô cần một vị trí hoặc tham chiếu. Đây là cách mô tả phù hợp hơn chỉ dùng \(r\cdot c\) khi chuỗi có độ dài thay đổi.

## 8. Độ dài phần tử và kích thước mã hóa đầu vào

Độ dài phần tử trong bộ nhớ và kích thước đầu vào theo lý thuyết tính toán có thể khác nhau. Khi phân tích thuật toán, cần tính kích thước biểu diễn mà thuật toán thực sự nhận.

### Số nguyên có độ dài bit khác nhau

Một số nguyên không âm \(x\) có độ dài biểu diễn nhị phân xấp xỉ:

\[
\ell(x)=\lfloor\log_2 x\rfloor+1
\quad (x>0)
\]

Số 0 cần một bit theo quy ước thông dụng. Nếu đầu vào là danh sách \(n\) số nguyên \(x_1,\ldots,x_n\), tổng số bit dữ liệu là:

\[
B_{\text{input}}=\sum_{i=1}^{n}\ell(x_i)
\]

Nếu mỗi số vừa trong một từ máy, ta có thể dùng \(n\) làm số lượng phần tử trong mô hình word-RAM. Nếu số nguyên có độ dài tùy ý, tổng số bit là tham số quan trọng. Chẳng hạn, thuật toán cộng tất cả số nguyên cần xử lý số bit của các toán hạng và có thể tạo ra kết quả dài hơn đầu vào lớn nhất khoảng \(\log_2 n\) bit.

### Mảng các chuỗi

Nếu mỗi chuỗi được mã hóa UTF-8, tổng số byte của phần nội dung là:

\[
N_{\text{bytes}}=\sum_{i=1}^{n}L_i^{(\text{bytes})}
\]

Kích thước tệp còn có thể gồm dấu phân cách, dấu xuống dòng, dấu ngoặc, tên trường, metadata và chi phí mã hóa cấu trúc. Vì vậy, tổng độ dài chuỗi chỉ là một phần của kích thước biểu diễn toàn bộ.

Khi phân tích thuật toán đọc JSON, CSV hoặc định dạng văn bản khác, nên phân biệt số bản ghi, số trường, tổng số byte nội dung và phần cú pháp. Nếu thuật toán phải đọc toàn bộ tệp, tham số byte của tệp thường là thước đo trực tiếp hơn số bản ghi.

## 9. Chọn tham số nào để viết độ phức tạp?

Không có một công thức duy nhất cho mọi dữ liệu. Hãy chọn tham số theo thao tác mà thuật toán thực hiện.

| Tình huống | Tham số phù hợp | Ví dụ chi phí |
|---|---|---|
| Duyệt mảng số nguyên máy | \(n\) | \(\Theta(n)\) |
| Đọc mọi byte của \(n\) chuỗi | \(N=\sum_iL_i\) và có thể thêm \(n\) | \(\Theta(n+N)\) |
| So sánh một chuỗi truy vấn với từng chuỗi | \(n,Q,L_i\) | \(O(n+\sum_i\min(Q,L_i))\) |
| Sắp xếp \(n\) chuỗi, dài tối đa \(L_{\max}\) | \(n,L_{\max}\) | Cận đơn giản \(O(nL_{\max}\log n)\) |
| Duyệt ma trận có chuỗi trong từng ô | \(r,c,N\) | \(\Theta(rc+N)\) nếu đọc toàn bộ nội dung |
| Xử lý danh sách số nguyên lớn | Số phần tử và tổng số bit | Phụ thuộc độ dài bit từng toán hạng |

Một số nguyên tắc hữu ích:

- Nếu mọi phần tử có kích thước cố định theo đặc tả, số phần tử \(n\) thường đủ.
- Nếu thuật toán đọc toàn bộ nội dung, tổng kích thước \(N\) thường là tham số chính.
- Nếu thuật toán chỉ xử lý một phần nội dung hoặc dừng sớm, chi phí phụ thuộc số byte hoặc ký tự thực sự được kiểm tra.
- Nếu cần cận xấu nhất, dùng độ dài lớn nhất hoặc tổng độ dài theo cách bảo đảm cận; không thay bằng độ dài trung bình nếu chưa có giả định.
- Nếu đầu vào được mã hóa thành byte hoặc bit, nêu rõ cách mã hóa đang dùng.

## 10. Những nhầm lẫn thường gặp

**Chỉ dùng số phần tử để mô tả mọi chi phí.** Một danh sách 10.000 chuỗi ngắn và 10.000 tệp dài có cùng số phần tử nhưng tổng dữ liệu khác nhau. Nếu thuật toán đọc nội dung, cần xét \(N\).

**Coi so sánh chuỗi là \(O(1)\).** So sánh có thể phải đi qua toàn bộ tiền tố chung hoặc toàn bộ chuỗi. Chỉ có thể dùng chi phí hằng số khi độ dài bị chặn bởi hằng số hoặc mô hình trừu tượng hóa phép so sánh như một thao tác đơn vị.

**Dùng độ dài trung bình để kết luận trường hợp xấu nhất.** \(\bar L\) mô tả trung bình của một tập dữ liệu. Trường hợp xấu nhất có thể chứa một phần tử dài \(L_{\max}\), hoặc nhiều phần tử cùng dài gần \(L_{\max}\).

**Nhầm số ký tự hiển thị với số byte.** UTF-8 có độ dài biến đổi; một ký tự nhìn thấy có thể cần nhiều byte hoặc nhiều điểm mã. Phải chọn đúng đơn vị cho tác vụ.

**Nhầm độ dài logic với sức chứa.** Mảng có capacity lớn hơn length không có nghĩa tất cả vị trí đều chứa dữ liệu hợp lệ. Khi phân tích bộ nhớ, hãy ghi rõ đang tính số phần tử hiện có hay vùng đã cấp phát.

**Bỏ qua chi phí sao chép và chuyển đổi.** Một thuật toán có thể duyệt danh sách một lần nhưng mỗi lần lại tạo bản sao toàn bộ chuỗi. Khi đó, tổng dữ liệu được sao chép có thể chi phối chi phí.

## 11. Quy trình phân tích dữ liệu có phần tử biến độ dài

Khi gặp một bài toán có mảng, chuỗi hoặc bản ghi có độ dài thay đổi, có thể làm theo các bước:

1. **Xác định cấu trúc:** đầu vào có bao nhiêu mảng, hàng, bản ghi hoặc chuỗi?
2. **Đặt tham số số lượng:** dùng \(n\), \(r\), \(c\) hoặc số đối tượng thích hợp.
3. **Đặt tham số độ dài:** dùng \(L_i\), \(L_{\max}\), \(L_{\min}\) hoặc độ dài truy vấn \(Q\).
4. **Tính tổng dữ liệu:** đặt \(N=\sum_iL_i\), ghi rõ đơn vị là byte, code unit hay điểm mã.
5. **Liệt kê thao tác:** thuật toán chỉ thăm phần tử, hay đọc, so sánh, sao chép toàn bộ nội dung?
6. **Cộng chi phí theo từng phần:** số lần xử lý đối tượng cộng với lượng dữ liệu phải đọc hoặc ghi.
7. **Nêu giả định:** độ dài có bị chặn không, phần tử có kích thước cố định không, và cách mã hóa nào được dùng?

Ví dụ, với thuật toán đọc \(n\) dòng văn bản và đếm số byte trong từng dòng, nếu các dòng có tổng cộng \(N\) byte thì thời gian là \(\Theta(n+N)\). Nếu đầu vào đảm bảo mỗi dòng không rỗng, \(N\geq n\), có thể viết \(\Theta(N)\). Ngay cả khi mục tiêu chỉ là đếm số dòng, thuật toán quét tuần tự vẫn phải đọc các byte để tìm dấu xuống dòng; vì vậy cần tính cả số byte đã quét.

Mô tả rõ \(n\), \(L_i\), \(L_{\max}\) và \(N\) giúp người đọc hiểu thuật toán đang tăng theo số lượng đối tượng hay theo lượng dữ liệu thực sự. Đây là nền tảng để phân tích chính xác thời gian, bộ nhớ và chi phí I/O cho các cấu trúc dữ liệu có kích thước phần tử biến đổi.
