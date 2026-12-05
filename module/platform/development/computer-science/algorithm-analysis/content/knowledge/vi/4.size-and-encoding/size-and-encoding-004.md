# Kích thước mảng, độ dài chuỗi và độ dài của mỗi phần tử

Khi phân tích thuật toán, ký hiệu \(n\) thường được dùng để chỉ kích thước đầu vào. Cách ký hiệu này thuận tiện với mảng số nguyên có độ rộng cố định: mảng có \(n\) phần tử thì dung lượng dữ liệu thường tỷ lệ với \(n\). Nhưng với mảng chứa chuỗi, bản ghi hoặc các cấu trúc có độ dài biến đổi, chỉ biết số phần tử là chưa đủ. Hai mảng cùng có \(n\) phần tử có thể khác nhau rất nhiều về số ký tự, số byte, dung lượng bộ nhớ và lượng công việc cần thực hiện.

Bài học thuộc chương **Quy mô và mã hóa** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Nội dung tập trung vào cách mô tả kích thước mảng, độ dài chuỗi và độ dài từng phần tử để xây dựng mô hình chi phí chính xác hơn.

Sau bài học, người học có thể:

- Phân biệt số lượng phần tử với tổng kích thước dữ liệu mà các phần tử chiếm.
- Dùng các tham số \(n\), \(L_i\), \(L_{\max}\), \(S\) và số byte để mô tả mảng có phần tử độ dài biến đổi.
- Giải thích sự khác nhau giữa độ dài theo byte, đơn vị mã, điểm mã Unicode và ký tự hiển thị.
- Xác định khi nào truy cập phần tử mảng có chi phí hằng số và khi nào phải tính thêm chi phí xử lý nội dung.
- Phân tích chi phí so sánh, tìm kiếm, duyệt và sắp xếp chuỗi theo độ dài của từng chuỗi.
- Mô tả kích thước bộ nhớ và hàm thời gian bằng đủ các tham số cần thiết.

## 1. Vì sao số phần tử chưa mô tả đủ kích thước?

Xét hai mảng đều có 1.000 phần tử:

- Mảng thứ nhất chứa 1.000 số nguyên 32 bit.
- Mảng thứ hai chứa 1.000 chuỗi, mỗi chuỗi có thể dài từ 1 đến 100.000 ký tự.

Nếu chỉ dùng \(n=1.000\), hai đầu vào có cùng kích thước theo số phần tử. Tuy nhiên, mảng số nguyên có lượng dữ liệu gần như cố định, còn mảng chuỗi có thể chứa từ vài nghìn đến hàng trăm triệu ký tự. Một thuật toán chỉ đếm số phần tử được duyệt có thể có thời gian \(O(n)\), nhưng nếu nó đọc hoặc so sánh toàn bộ ký tự thì chi phí còn phụ thuộc tổng độ dài chuỗi.

Vì vậy, cần phân biệt:

- **Số lượng phần tử:** có bao nhiêu phần tử hoặc bản ghi.
- **Độ dài của một phần tử:** một chuỗi, số nguyên lớn hoặc bản ghi có bao nhiêu đơn vị dữ liệu.
- **Tổng độ dài:** toàn bộ nội dung của tất cả phần tử cộng lại.
- **Kích thước biểu diễn:** số byte hoặc số từ máy thực sự được dùng để lưu trữ hay truyền dữ liệu.

Một mô hình phân tích tốt chọn tham số theo công việc thuật toán thực hiện. Nếu thuật toán chỉ đếm số chuỗi, \(n\) có thể đủ. Nếu nó duyệt tất cả ký tự, tổng độ dài là tham số quan trọng. Nếu nó tìm chuỗi dài nhất, độ dài lớn nhất cũng có thể cần được giữ riêng.

## 2. Mảng có phần tử kích thước cố định

Với mảng gồm \(n\) phần tử, mỗi phần tử có kích thước cố định \(w\) byte, lượng dữ liệu phần tử là:

\[
M(n)=n\cdot w
\]

Ví dụ, một mảng gồm \(n\) số nguyên 32 bit có \(w=4\) byte, nên dữ liệu phần tử chiếm \(4n\) byte. Nếu bỏ qua phần tiêu đề và phần quản lý của cấu trúc mảng, bộ nhớ tăng tuyến tính theo \(n\), tức \(\Theta(n)\).

Trong mảng lưu liên tục, địa chỉ phần tử thứ \(i\) có thể được tính bằng:

\[
\operatorname{addr}(A[i])=
\operatorname{base}(A)+i\cdot w
\]

Do \(w\) cố định và phép tính địa chỉ được xem là hằng số trong mô hình RAM, truy cập một phần tử theo chỉ số có chi phí \(O(1)\). Điều này không có nghĩa mọi thao tác trên phần tử đều có chi phí \(O(1)\). Nếu phần tử là một chuỗi hoặc một số nguyên lớn được tham chiếu qua địa chỉ, việc đọc toàn bộ nội dung của nó vẫn phụ thuộc độ dài.

Khi duyệt toàn bộ mảng số nguyên có kích thước cố định, mỗi phần tử được xử lý trong thời gian hằng số, tổng thời gian thường là \(\Theta(n)\). Nếu mỗi lần xử lý phần tử còn gọi một thủ tục có chi phí phụ thuộc dữ liệu, cần cộng thêm chi phí của thủ tục đó.

## 3. Độ dài của chuỗi là gì?

Từ “ký tự” có thể chỉ những đơn vị khác nhau. Khi phân tích thuật toán trên văn bản, phải nêu rõ đang đếm đơn vị nào.

### 3.1. Byte

Byte là đơn vị lưu trữ và truyền dữ liệu. Một chuỗi được mã hóa UTF-8 có thể dùng số byte khác nhau cho các ký tự khác nhau. Ký tự ASCII thường chiếm một byte, còn nhiều ký tự ngoài ASCII chiếm từ hai đến bốn byte. Vì vậy, số byte không nhất thiết bằng số ký tự mà người đọc nhìn thấy.

Nếu mục tiêu là ước lượng dung lượng tệp, bộ nhớ đệm hoặc lượng dữ liệu truyền qua mạng, số byte thường là đơn vị trực tiếp nhất.

### 3.2. Đơn vị mã và điểm mã Unicode

Một hệ mã hóa biểu diễn văn bản bằng các đơn vị mã. UTF-16 dùng các đơn vị mã 16 bit; một điểm mã Unicode ngoài mặt phẳng cơ bản có thể cần một cặp đơn vị mã. UTF-8 dùng các chuỗi byte có độ dài biến đổi.

**Điểm mã Unicode** là một giá trị trong không gian mã Unicode. Số điểm mã có thể gần với điều người học gọi là số ký tự, nhưng vẫn không luôn bằng số ký tự hiển thị.

### 3.3. Cụm tự vị và ký tự hiển thị

Một ký tự người dùng cảm nhận được có thể gồm nhiều điểm mã, chẳng hạn chữ cái kết hợp với dấu phụ hoặc một biểu tượng được tạo từ nhiều thành phần. Các thành phần này có thể được hiển thị như một cụm tự vị duy nhất.

Ví dụ, chữ có dấu có thể được biểu diễn bằng một điểm mã dựng sẵn hoặc bằng chữ cái và dấu kết hợp. Hai biểu diễn có thể trông giống nhau nhưng có số điểm mã và số byte khác nhau. Nếu bài toán yêu cầu đếm ký tự hiển thị, cần dùng quy tắc phân đoạn cụm tự vị; đếm byte hay điểm mã không trả lời chính xác câu hỏi đó.

| Đơn vị đo | Trả lời câu hỏi nào? | Ứng dụng thường gặp |
|---|---|---|
| Byte | Dữ liệu chiếm hoặc truyền bao nhiêu byte? | Tệp, mạng, bộ nhớ |
| Đơn vị mã | Chuỗi dùng bao nhiêu đơn vị trong cách mã hóa? | Cài đặt chuỗi theo UTF-8, UTF-16 hoặc mã hóa khác |
| Điểm mã Unicode | Chuỗi có bao nhiêu điểm mã? | Xử lý văn bản theo điểm mã |
| Cụm tự vị | Người dùng nhìn thấy bao nhiêu ký tự hiển thị? | Giao diện, giới hạn ký tự hiển thị |

Không có một cách đếm độ dài phù hợp cho mọi mục tiêu. Trước khi phân tích, hãy xác định thuật toán thao tác trên byte, đơn vị mã, điểm mã hay cụm tự vị. Cùng một chuỗi có thể có độ dài khác nhau theo các cách đo này.

## 4. Mô tả mảng chuỗi bằng nhiều tham số

Giả sử mảng \(A\) có \(n\) chuỗi. Gọi:

- \(L_i\): độ dài chuỗi thứ \(i\), theo đơn vị đã chọn.
- \(L_{\max}=\max_{1\leq i\leq n}L_i\): độ dài lớn nhất.
- \(S=\sum_{i=1}^{n}L_i\): tổng độ dài của tất cả chuỗi.
- \(L_{\text{avg}}=S/n\): độ dài trung bình khi \(n>0\).

Khi đó:

\[
S=nL_{\text{avg}}
\qquad\text{và}\qquad
S\leq nL_{\max}
\]

Ví dụ, mảng có bốn chuỗi với độ dài lần lượt là 2, 5, 5 và 8. Ta có:

\[
n=4,\quad L_{\max}=8,\quad S=2+5+5+8=20
\]

Một thuật toán duyệt bốn phần tử có thể thực hiện \(O(n)\) thao tác kiểm tra phần tử. Nhưng nếu nó đọc mọi ký tự thì công việc là \(O(S)\), tức \(O(20)\) trong ví dụ. Với đầu vào tổng quát, phải giữ \(S\) như một tham số thay vì thay bằng \(n\).

Trong nhiều phân tích, có thể dùng \(n\) và \(L_{\max}\) để tạo một cận đơn giản:

\[
S\leq nL_{\max}
\]

Do đó, thuật toán xử lý mọi ký tự có thời gian \(O(nL_{\max})\). Đây là cận trên theo độ dài lớn nhất; nó có thể lỏng nếu chỉ một vài chuỗi dài còn phần lớn chuỗi rất ngắn. Dùng \(S\) thường mô tả chính xác hơn tổng công việc thực sự.

Khi \(n=0\), mảng rỗng và không có \(L_{\text{avg}}\) theo định nghĩa phép chia trên. Có thể đặt \(S=0\), còn độ dài lớn nhất không cần xác định hoặc quy ước riêng. Cần tránh chia cho \(n\) nếu chưa xử lý trường hợp mảng rỗng.

## 5. Mảng chứa bản ghi hoặc phần tử có độ dài biến đổi

Mảng không nhất thiết chứa chuỗi thuần túy. Một phần tử có thể là bản ghi gồm tên, địa chỉ, mô tả và danh sách nhãn. Gọi \(L_i\) là tổng kích thước nội dung biến đổi của bản ghi thứ \(i\). Khi duyệt mọi trường văn bản của mọi bản ghi, tổng lượng nội dung cần đọc có thể tỷ lệ với:

\[
S=\sum_{i=1}^{n}L_i
\]

Nếu mỗi bản ghi còn có một phần cấu trúc cố định \(h\) byte, kích thước dữ liệu có dạng gần:

\[
M(n)=nh+\sum_{i=1}^{n}L_i
\]

Biểu thức này chưa tính tiêu đề tệp, con trỏ, bảng chỉ mục, căn chỉnh bộ nhớ và chi phí quản lý đối tượng. Khi phân tích tiệm cận, các phần cố định trên mỗi bản ghi thường tạo thành số hạng \(O(n)\); phần nội dung biến đổi tạo thành số hạng \(O(S)\).

Với mảng hai chiều thông thường có \(r\) hàng và \(c\) cột, số phần tử là \(rc\). Nhưng một mảng răng cưa có độ dài từng hàng \(c_i\) có tổng số phần tử:

\[
E=\sum_{i=1}^{r}c_i
\]

Nếu duyệt tất cả phần tử, thời gian là \(\Theta(r+E)\), bao gồm công việc đi qua các hàng. Không nên thay \(E\) bằng \(rc\) nếu các hàng không có cùng độ dài.

## 6. Kích thước bộ nhớ của mảng chuỗi

Một mảng chuỗi thường có ít nhất hai lớp dữ liệu:

1. Vùng lưu các phần tử mảng, chẳng hạn các tham chiếu hoặc con trỏ đến chuỗi.
2. Vùng lưu nội dung của từng chuỗi.

Nếu mỗi tham chiếu chiếm \(p\) byte và tổng nội dung chuỗi chiếm \(S_b\) byte, dung lượng gần đúng có dạng:

\[
M(n)=np+S_b+M_{\text{phụ}}
\]

Trong đó \(M_{\text{phụ}}\) gồm phần quản lý đối tượng, độ dài chuỗi, căn chỉnh, bảng băm hoặc thông tin khác. Nếu chuỗi có ký tự kết thúc, độ dài lưu trữ có thể còn thêm byte hoặc đơn vị mã cho ký tự đó.

Với biểu diễn đóng gói liên tục, nội dung chuỗi có thể được đặt nối tiếp nhau cùng một bảng độ lệch. Khi đó bảng độ lệch thường cần \(O(n)\) mục, còn vùng nội dung cần \(O(S_b)\) byte. Tổng dung lượng vẫn có dạng \(O(n+S_b)\), bỏ qua hằng số theo kích thước tham chiếu và độ lệch.

Truy cập phần tử mảng chuỗi theo chỉ số có thể là \(O(1)\) nếu mảng lưu tham chiếu cố định hoặc có bảng độ lệch cho phép xác định vị trí bắt đầu. Tuy nhiên, đọc toàn bộ chuỗi vẫn tốn thời gian tỷ lệ với độ dài của chuỗi. Nếu biểu diễn đóng gói không có bảng độ lệch, tìm điểm bắt đầu chuỗi thứ \(i\) có thể phải cộng độ dài các chuỗi trước đó, dẫn đến chi phí phụ thuộc số phần tử đã đi qua.

Điều này cho thấy phải phân biệt **chi phí định vị phần tử** với **chi phí đọc và xử lý nội dung phần tử**. Mô hình RAM thường xem phép truy cập tham chiếu hoặc một từ là hằng số; nó không làm cho việc sao chép một chuỗi dài trở thành thao tác hằng số.

## 7. Chi phí của các thao tác trên chuỗi

Độ dài phần tử ảnh hưởng trực tiếp đến nhiều phép toán thường gặp.

### 7.1. Duyệt mọi ký tự

Một vòng lặp xử lý từng ký tự của chuỗi \(i\) cần \(\Theta(L_i)\) thời gian nếu mỗi ký tự được xử lý trong thời gian hằng số. Duyệt toàn bộ mảng chuỗi cần:

\[
T(n,S)=\Theta(n+S)
\]

Số hạng \(n\) tính chi phí đi qua các phần tử; số hạng \(S\) tính công việc xử lý ký tự. Nếu mỗi chuỗi luôn có ít nhất một ký tự thì \(S\geq n\) và có thể rút gọn thành \(\Theta(S)\). Với chuỗi rỗng, giữ cả hai số hạng sẽ an toàn hơn.

### 7.2. So sánh hai chuỗi

So sánh từ điển thường kiểm tra từng cặp ký tự cho đến khi gặp cặp khác nhau hoặc một chuỗi kết thúc. Với hai chuỗi có độ dài \(a\) và \(b\), số ký tự được kiểm tra không vượt quá \(\min(a,b)+1\), nếu tính cả bước xác định một chuỗi là tiền tố của chuỗi kia. Vì thế, cận thời gian là:

\[
O(\min(a,b)+1)
\]

Trường hợp xấu nhất xảy ra khi hai chuỗi có đoạn đầu rất dài giống nhau hoặc một chuỗi là tiền tố của chuỗi còn lại. Nếu cả hai có độ dài tối đa \(L_{\max}\), có thể dùng cận đơn giản \(O(L_{\max})\) cho một phép so sánh.

### 7.3. Sao chép và nối chuỗi

Sao chép một chuỗi dài \(L\) thường cần \(\Theta(L)\) thời gian và thêm \(\Theta(L)\) bộ nhớ cho bản sao, nếu tạo vùng chứa mới. Nối hai chuỗi dài \(a\) và \(b\) theo cách tạo chuỗi mới thường cần sao chép \(a+b\) đơn vị nội dung, nên chi phí là \(\Theta(a+b)\).

Nếu lặp đi lặp lại thao tác nối vào một chuỗi bất biến mà mỗi lần tạo bản sao mới, tổng số ký tự được sao chép có thể tăng nhanh. Ví dụ, nối lần lượt \(n\) ký tự đơn vào chuỗi mới ở mỗi bước có thể sao chép:

\[
1+2+\cdots+n=\frac{n(n+1)}{2}=\Theta(n^2)
\]

Một bộ đệm có khả năng mở rộng hoặc cấu trúc nối chuỗi chuyên dụng có thể giảm chi phí tổng thể, nhưng phải phân tích theo cách cài đặt thực tế.

### 7.4. Tính mã băm

Nếu hàm băm phải đọc toàn bộ nội dung chuỗi và chưa có mã băm được lưu sẵn, chi phí tính mã băm thường là \(O(L)\). Nếu mã băm được lưu đệm sau lần tính đầu tiên, các lần truy vấn sau có thể lấy giá trị đã lưu với chi phí hằng số trong mô hình RAM, nhưng cần tính bộ nhớ và chi phí tạo hoặc vô hiệu hóa bộ đệm khi nội dung thay đổi.

## 8. Ví dụ phân tích thuật toán trên mảng chuỗi

Giả sử \(A\) chứa \(n\) chuỗi có độ dài \(L_1,\ldots,L_n\), tổng độ dài là \(S\).

### 8.1. Đếm tổng số ký tự

~~~text
CountCharacters(A):
    total = 0
    for each string in A:
        total = total + length(string)
    return total
~~~

Nếu hàm lấy độ dài chuỗi trả về độ dài đã lưu sẵn trong siêu dữ liệu, mỗi lần lấy độ dài có thể là \(O(1)\). Khi ấy, vòng lặp có thời gian \(O(n)\). Nếu hàm phải quét nội dung để đếm ký tự theo một quy tắc cụ thể, tổng thời gian có thể là \(\Theta(n+S)\).

Kết quả này minh họa vì sao cần biết cách biểu diễn chuỗi và định nghĩa hàm độ dài. Không thể kết luận chi phí chỉ từ tên thao tác.

### 8.2. Tìm một chuỗi bằng so sánh tuần tự

Giả sử cần tìm chuỗi truy vấn \(q\) có độ dài \(L_q\) trong mảng. Với phép so sánh từ điển, chi phí cho phần tử thứ \(i\) tối đa là \(O(\min(L_i,L_q)+1)\). Nếu phải kiểm tra cả \(n\) chuỗi, tổng thời gian có cận:

\[
O\left(n+\sum_{i=1}^{n}\min(L_i,L_q)\right)
\]

Một cận đơn giản hơn là \(O(n\cdot \min(L_{\max},L_q)+n)\). Nếu mọi chuỗi và truy vấn có độ dài không quá \(L\), ta có thể viết \(O(n(L+1))\), hoặc rút gọn thành \(O(nL)\) khi \(L\geq1\).

Trong trường hợp tốt nhất, chuỗi cần tìm nằm ở đầu mảng và khác ngay ký tự đầu tiên, nên thuật toán có thể chỉ cần \(O(1)\) thao tác ký tự. Trong trường hợp xấu nhất, nó kiểm tra tất cả phần tử và so sánh các tiền tố dài.

### 8.3. Sắp xếp mảng chuỗi

Với các thuật toán như merge sort hoặc heapsort, số phép so sánh có cận \(O(n\log n)\) trong trường hợp xấu nhất; một số thuật toán khác đạt cận này trong kỳ vọng hoặc trung bình dưới các giả định phù hợp. Nhưng một phép so sánh chuỗi không nhất thiết là \(O(1)\). Nếu mỗi chuỗi có độ dài tối đa \(L_{\max}\), cận trên đơn giản cho thời gian so sánh là:

\[
O(n\log n\cdot L_{\max})
\]

Nếu muốn mô tả chặt hơn, có thể cộng chi phí độ dài tiền tố thực sự được kiểm tra trong từng phép so sánh. Với nhiều chuỗi có tiền tố chung dài, chi phí ký tự có thể lớn dù số phép so sánh không đổi.

Khi sắp xếp chỉ di chuyển tham chiếu đến chuỗi, chi phí di chuyển phần tử có thể là \(O(1)\) cho mỗi lần hoán đổi tham chiếu. Nếu cài đặt sao chép toàn bộ nội dung chuỗi mỗi lần di chuyển, chi phí có thể phụ thuộc thêm vào \(L_i\). Cần phân biệt việc di chuyển tham chiếu với việc sao chép dữ liệu chuỗi.

## 9. Chọn tham số cho hàm thời gian và bộ nhớ

Khi đầu vào gồm các phần tử có độ dài biến đổi, một hàm thời gian thường cần nhiều hơn một tham số:

| Công việc | Mô hình chi phí thường dùng |
|---|---|
| Duyệt danh sách phần tử, không đọc nội dung | \(O(n)\) |
| Đọc mọi ký tự trong mọi chuỗi | \(\Theta(n+S)\) |
| Cận trên khi mỗi chuỗi dài không quá \(L_{\max}\) | \(O(nL_{\max})\) |
| So sánh từng cặp chuỗi trong một số lượng cặp đã cho | Số cặp nhân với chi phí so sánh theo độ dài tiền tố |
| Lưu mảng tham chiếu và toàn bộ nội dung chuỗi | \(O(n+S_b)\) byte theo mô hình biểu diễn phù hợp |
| Duyệt mảng răng cưa | \(\Theta(r+E)\), với \(E\) là tổng số phần tử của các hàng |

Ví dụ, nếu một thuật toán đọc mọi ký tự rồi sắp xếp \(n\) chuỗi, có thể mô tả riêng hai phần: quét nội dung có chi phí \(\Theta(n+S)\), còn sắp xếp có cận trên đơn giản \(O(n\log n\cdot L_{\max})\) khi so sánh chuỗi. Không nên gộp hai số hạng thành \(O(n\log n)\) nếu độ dài chuỗi có thể tăng độc lập với \(n\).

Đối với bộ nhớ, nếu giữ toàn bộ mảng chuỗi trong RAM thì dung lượng phụ thuộc số tham chiếu và tổng số byte nội dung. Nếu xử lý theo luồng và chỉ giữ một chuỗi hiện tại cùng một bộ đệm cố định, bộ nhớ phụ có thể chỉ phụ thuộc độ dài lớn nhất của phần tử đang xử lý. Cần nêu rõ dữ liệu đầu vào có được tính vào độ phức tạp không gian hay chỉ tính bộ nhớ phụ.

## 10. Từ độ dài logic đến kích thước mã hóa

Để phân tích chi phí truyền hoặc lưu, hãy chuyển độ dài logic thành số byte theo cách mã hóa. Gọi \(b_i\) là số byte dùng để mã hóa phần tử thứ \(i\). Tổng kích thước nội dung là:

\[
N_{\text{payload}}=\sum_{i=1}^{n}b_i
\]

Với UTF-8, \(b_i\) phụ thuộc các điểm mã trong chuỗi; do đó không thể suy ra chính xác số byte chỉ từ số điểm mã nếu chưa biết nội dung. Nếu dùng một mã hóa có độ dài cố định \(w\) byte cho mỗi đơn vị mã, số byte có thể tính từ số đơn vị mã nhân \(w\), nhưng vẫn cần xác định cách xử lý ký tự ngoài phạm vi cơ bản.

Kích thước tệp hoặc gói dữ liệu còn có thể bao gồm:

- Thông tin tiêu đề và phiên bản định dạng.
- Số phần tử hoặc số bản ghi.
- Độ dài từng phần tử hoặc dấu phân cách.
- Bảng độ lệch để tìm nhanh phần tử.
- Siêu dữ liệu, checksum hoặc thông tin nén.

Do đó, kích thước biểu diễn thường có dạng:

\[
N_{\text{total}}=
N_{\text{header}}+
N_{\text{index}}+
N_{\text{payload}}+
N_{\text{metadata}}
\]

Các thành phần này có thể ảnh hưởng đến cả bộ nhớ lẫn số khối I/O phải truyền. Nếu phần tử rất ngắn, chi phí tiêu đề và chỉ mục có thể chiếm tỷ lệ đáng kể; nếu phần tử rất dài, nội dung thường chi phối.

## 11. Những sai lầm thường gặp

- **Chỉ dùng \(n\) cho mảng có phần tử độ dài biến đổi.** Số phần tử không phản ánh tổng lượng ký tự hoặc byte phải đọc.
- **Đồng nhất byte với ký tự.** UTF-8 và UTF-16 có cách mã hóa khác nhau; một ký tự hiển thị có thể gồm nhiều điểm mã.
- **Dùng \(L_{\max}\) thay cho tổng độ dài mà không nêu đây là cận.** \(nL_{\max}\) là cận trên của \(S\), không phải luôn bằng \(S\).
- **Giả định lấy độ dài chuỗi luôn là \(O(1)\).** Điều này phụ thuộc độ dài có được lưu sẵn trong siêu dữ liệu hay phải tính bằng cách quét.
- **Xem so sánh chuỗi là một phép toán hằng số.** So sánh có thể phải đọc một tiền tố dài.
- **Nhầm truy cập phần tử với xử lý nội dung.** Lấy tham chiếu đến chuỗi có thể là \(O(1)\), nhưng sao chép hoặc duyệt chuỗi dài tốn thời gian theo độ dài.
- **Bỏ qua kích thước đầu ra.** Sao chép hoặc in mọi chuỗi có thể cần thời gian tỷ lệ với tổng độ dài đầu ra.
- **Phân tích mảng răng cưa như ma trận chữ nhật.** Phải dùng tổng số phần tử thực tế nếu độ dài các hàng khác nhau.
- **Không công bố đơn vị đo.** Một kết quả theo số điểm mã không thể được dùng trực tiếp để suy ra số byte truyền.

## 12. Quy trình xác định kích thước dữ liệu

Trước khi lập hàm thời gian hoặc bộ nhớ cho mảng có phần tử biến đổi, hãy kiểm tra:

- [ ] Đã xác định số phần tử \(n\) và các chiều của cấu trúc dữ liệu.
- [ ] Đã xác định phần tử có kích thước cố định hay biến đổi.
- [ ] Nếu phần tử biến đổi, đã định nghĩa độ dài \(L_i\) theo một đơn vị rõ ràng.
- [ ] Đã tính tổng độ dài \(S\), độ dài lớn nhất \(L_{\max}\) hoặc các tham số cần thiết.
- [ ] Đã phân biệt số byte với số đơn vị mã, điểm mã và cụm tự vị khi xử lý văn bản.
- [ ] Đã tách chi phí định vị phần tử khỏi chi phí đọc hoặc xử lý nội dung.
- [ ] Đã tính cả kích thước đầu ra nếu thuật toán sao chép, tạo hoặc in các phần tử.
- [ ] Đã nêu mô hình bộ nhớ và quy ước tính bộ nhớ phụ.

## 13. Bài tập tự luyện

**Bài 1.** Một mảng có năm chuỗi với độ dài lần lượt là 3, 0, 4, 10 và 3 điểm mã. Hãy xác định \(n\), \(S\), \(L_{\max}\) và \(L_{\text{avg}}\).

**Gợi ý đáp án:** Có \(n=5\) chuỗi; tổng độ dài \(S=3+0+4+10+3=20\); độ dài lớn nhất \(L_{\max}=10\); độ dài trung bình \(L_{\text{avg}}=20/5=4\) điểm mã. Nếu cần tính dung lượng tệp, phải biết số byte mã hóa thực tế của từng chuỗi.

**Bài 2.** Một thuật toán duyệt \(n\) chuỗi và kiểm tra mọi ký tự của từng chuỗi đúng một lần. Hãy viết thời gian theo tổng độ dài \(S\), rồi đưa ra cận trên theo \(L_{\max}\).

**Gợi ý đáp án:** Chi phí đi qua các phần tử và xử lý ký tự là \(\Theta(n+S)\). Do \(S\leq nL_{\max}\), cận trên là \(O(n+nL_{\max})\), thường viết \(O(nL_{\max})\) khi \(L_{\max}\geq1\). Nếu có chuỗi rỗng hoặc toàn bộ chuỗi rỗng, giữ biểu thức \(O(n+S)\) để mô tả chính xác hơn.

**Bài 3.** Một chương trình lấy tham chiếu đến chuỗi thứ \(i\) trong mảng, sau đó in toàn bộ chuỗi. Vì sao không thể kết luận toàn bộ thao tác có chi phí \(O(1)\)?

**Gợi ý đáp án:** Lấy tham chiếu theo chỉ số có thể là \(O(1)\) trong mô hình RAM, nhưng in chuỗi phải đọc và truyền toàn bộ nội dung. Nếu chuỗi có \(L_i\) đơn vị nội dung hoặc \(b_i\) byte mã hóa, chi phí xuất ít nhất tỷ lệ với lượng dữ liệu đó, chẳng hạn \(\Omega(b_i)\) byte truyền.

## Kết luận

Với mảng có phần tử kích thước cố định, số phần tử \(n\) thường đủ để mô tả quy mô dữ liệu. Với mảng chuỗi, bản ghi hoặc cấu trúc có độ dài biến đổi, cần bổ sung độ dài từng phần tử, tổng độ dài và có thể cả độ dài lớn nhất. Đối với văn bản, phải nói rõ đang đếm byte, đơn vị mã, điểm mã hay cụm tự vị. Các tham số này giúp phân biệt chi phí truy cập phần tử với chi phí xử lý nội dung, đồng thời mô tả đúng bộ nhớ, thời gian và lượng dữ liệu cần truyền khi kích thước đầu vào tăng.
