# Chi phí biểu diễn và sao chép giá trị trong mỗi ô

Trong quy hoạch động, ta thường tạo một bảng gồm nhiều trạng thái và lưu kết quả của từng trạng thái vào một ô. Khi phân tích thuật toán, cách đếm số ô mới chỉ cho biết một phần chi phí. Một ô có thể chứa một số nguyên nhỏ, một chuỗi dài, một tập hợp, một đường đi hoặc một đối tượng lớn. Việc lưu và sao chép các giá trị đó có thể tốn nhiều thời gian và bộ nhớ hơn chính phép tính chuyển trạng thái.

Hai thuật toán cùng điền \(n^2\) ô có thể có độ phức tạp rất khác nhau. Nếu mỗi ô lưu một số nguyên có kích thước cố định và mỗi phép chuyển chỉ làm vài phép toán, thời gian và bộ nhớ có thể là \(\Theta(n^2)\). Nếu mỗi ô lưu một chuỗi dài \(\Theta(n)\) và phải sao chép chuỗi đó khi tạo giá trị mới, chi phí có thể tăng lên \(\Theta(n^3)\).

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ phân tích kích thước biểu diễn của giá trị trong mỗi ô, phân biệt tham chiếu với bản sao, tính chi phí sao chép nông và sao chép sâu, rồi áp dụng vào LCS, edit distance, knapsack và các kỹ thuật tối ưu bộ nhớ của quy hoạch động.

Sau bài học, bạn có thể:

- Phân biệt số lượng ô DP với tổng kích thước dữ liệu được lưu trong các ô.
- Ước lượng kích thước biểu diễn của số, chuỗi, mảng, tập hợp và cấu trúc đường đi.
- Tính chi phí của phép gán tham chiếu, sao chép nông và sao chép sâu.
- Bổ sung chi phí tạo, cấp phát và sao chép giá trị vào công thức thời gian.
- Nhận ra khi lưu toàn bộ lời giải trong từng ô làm tăng độ phức tạp.
- Dùng chỉ số truy vết, con trỏ cha hoặc cấu trúc chia sẻ để giảm sao chép.
- Phân biệt bộ nhớ bảng DP, bộ nhớ của giá trị trong ô và bộ nhớ phụ để khôi phục lời giải.
- Nêu rõ giả thiết về ngôn ngữ, kiểu dữ liệu và mô hình biểu diễn khi phân tích.

## 1. Một ô DP không nhất thiết có kích thước hằng số

Xét một bảng quy hoạch động có \(S\) trạng thái. Nếu mỗi ô lưu một số nguyên máy có độ rộng cố định, ta thường xem kích thước mỗi ô là \(\Theta(1)\). Khi đó, bộ nhớ bảng là:

\[
M_{\mathrm{table}}(S)=\Theta(S).
\]

Nhưng nếu ô thứ \(i\) lưu một giá trị có kích thước \(s_i\), tổng bộ nhớ dữ liệu của bảng là:

\[
\boxed{
M_{\mathrm{values}}=\Theta\left(\sum_{i=1}^{S}s_i\right).
}
\]

Công thức này phản ánh kích thước thực của các giá trị. Nó chưa bao gồm phần quản lý ô, con trỏ, metadata của đối tượng, căn chỉnh bộ nhớ hoặc vùng đệm của runtime. Trong mô hình thuật toán cơ bản, các khoản quản lý thường được xem là hằng số trên mỗi ô; trong phân tích cài đặt, chúng có thể đáng kể.

Nếu mọi giá trị có kích thước không vượt quá \(L\), ta có cận:

\[
M_{\mathrm{values}}=O(SL).
\]

Nếu phần lớn giá trị thật sự có kích thước \(\Theta(L)\), tổng bộ nhớ là \(\Theta(SL)\). Nếu chỉ một số ít ô chứa giá trị lớn, dùng \(SL\) có thể là cận trên rộng; tổng \(\sum_i s_i\) mô tả chính xác hơn.

### Ví dụ: cùng số ô, khác bộ nhớ

Giả sử một bảng có \(n^2\) ô.

- Mỗi ô lưu một số nguyên máy: \(\Theta(n^2)\) từ máy.
- Mỗi ô lưu một chuỗi dài tối đa \(n\): tối đa \(O(n^3)\) ký tự nếu mỗi ô giữ một bản sao độc lập.
- Mỗi ô lưu một tham chiếu đến một đối tượng dùng chung: bảng tham chiếu có thể là \(\Theta(n^2)\), còn bộ nhớ đối tượng được tính riêng một lần theo số đối tượng thực sự được tạo.
- Mỗi ô lưu một danh sách có tối đa \(n\) phần tử và danh sách được sao chép độc lập: có thể cần \(O(n^3)\) phần tử lưu trữ.

Vì vậy, không thể suy ra bộ nhớ chỉ từ kích thước bảng. Cần xác định mỗi ô chứa gì và các ô có chia sẻ cùng dữ liệu hay không.

## 2. Mô hình chi phí cho giá trị trong một ô

Để phân tích một ô DP, hãy xem giá trị được lưu như một đối tượng có kích thước biểu diễn \(L\). Các thao tác có thể có chi phí khác nhau:

- Đọc một tham chiếu đến đối tượng.
- Tạo một giá trị mới.
- Sao chép nội dung.
- Kết hợp hai giá trị.
- So sánh hai giá trị.
- Cấp phát hoặc giải phóng bộ nhớ.
- Chuyển đổi giá trị sang dạng khác.

Nếu giá trị có kích thước \(L\), một phép sao chép toàn bộ nội dung thường cần:

\[
C_{\mathrm{copy}}(L)=\Theta(L).
\]

Một phép gán tham chiếu thường có chi phí \(\Theta(1)\) trong mô hình từ máy, vì chỉ sao chép địa chỉ hoặc handle. Tuy nhiên, phép gán tham chiếu không tạo ra một bản độc lập của dữ liệu; nhiều ô có thể cùng trỏ đến một đối tượng.

### Bảng chi phí biểu diễn thường gặp

| Loại giá trị trong ô | Kích thước biểu diễn | Chi phí sao chép điển hình |
|---|---:|---:|
| Số nguyên máy, số thực máy | \(\Theta(1)\) từ máy | \(\Theta(1)\) |
| Boolean hoặc mã lựa chọn | \(\Theta(1)\) | \(\Theta(1)\) |
| Số nguyên độ chính xác tùy ý có \(B\) bit | \(\Theta(B)\) bit | \(\Theta(B)\) bit |
| Chuỗi có \(L\) ký tự | \(\Theta(L)\) | \(\Theta(L)\) nếu sao chép nội dung |
| Mảng có \(L\) phần tử | \(\Theta(L)\) phần tử | \(\Theta(L)\) nếu sao chép mảng |
| Danh sách hoặc tập hợp có \(L\) phần tử | Thường \(\Theta(L)\) phần tử, cộng metadata | Thường \(\Theta(L)\) khi sao chép toàn bộ |
| Cây có \(L\) nút | \(\Theta(L)\) nút | \(\Theta(L)\) nếu sao chép sâu toàn cây |
| Tham chiếu hoặc con trỏ | \(\Theta(1)\) từ máy | \(\Theta(1)\) |

Các con số trên mô tả mô hình lưu trữ thông dụng. Ngôn ngữ và thư viện cụ thể có thể dùng chia sẻ dữ liệu, copy-on-write, đối tượng bất biến hoặc biểu diễn nén làm chi phí khác đi.

## 3. Số nguyên máy và số nguyên độ chính xác tùy ý

Trong mô hình RAM, số nguyên nằm trong một từ máy được xem là có kích thước cố định. Nếu một ô lưu một giá trị trong phạm vi biểu diễn của kiểu số nguyên máy, ta thường tính:

\[
S_{\mathrm{cell}}=\Theta(1),
\qquad
C_{\mathrm{copy}}=\Theta(1).
\]

Nhưng một số bài toán DP đếm số cách, số chuỗi hoặc số cấu hình. Kết quả có thể tăng rất nhanh và vượt phạm vi số nguyên máy. Khi đó, chương trình có thể dùng số nguyên độ chính xác tùy ý (big integer).

Nếu giá trị có \(B\) bit, chỉ riêng việc lưu giá trị cần \(\Theta(B)\) bit. Sao chép toàn bộ giá trị cũng cần \(\Theta(B)\) thời gian trong mô hình sao chép theo bit. Phép cộng hai số \(B\) bit có chi phí ít nhất tỷ lệ với số bit phải đọc/ghi, và các thuật toán số học lớn có thể có chi phí cao hơn tùy phép toán.

### Ví dụ: số cách tăng theo cấp số nhân

Giả sử một bài toán có số cách \(A_n=2^n\). Giá trị \(A_n\) không có kích thước hằng số: biểu diễn nhị phân của nó cần \(n+1\) bit.

Nếu một bảng có \(n+1\) ô và ô thứ \(i\) lưu số \(A_i=2^i\), tổng số bit lưu trữ là:

\[
\sum_{i=0}^{n}\Theta(i)=\Theta(n^2).
\]

Nếu ta chỉ đếm số ô, kết quả là \(\Theta(n)\), nhưng đó là số lượng phần tử số học, không phải tổng số bit cần lưu.

Trong nhiều bài phân tích thuật toán cơ bản, ta vẫn có thể dùng mô hình số nguyên máy và giả định giá trị không tràn. Khi bài toán đòi hỏi số chính xác lớn, cần chuyển sang mô hình độ phức tạp theo bit.

## 4. Chuỗi và danh sách đường đi trong ô DP

Một cách cài đặt trực quan là lưu trực tiếp lời giải tốt nhất tại mỗi trạng thái. Ví dụ, thay vì chỉ lưu độ dài dãy con chung dài nhất, mỗi ô có thể lưu luôn chuỗi dãy con đó.

Cách làm này dễ hiểu, nhưng mỗi ô có thể chứa một chuỗi dài. Nếu bảng có \(mn\) ô và mỗi chuỗi dài tối đa \(L\), bộ nhớ lưu nội dung độc lập có cận:

\[
O(mnL).
\]

Nếu mỗi lần tạo giá trị mới phải sao chép chuỗi từ ô trước rồi thêm một ký tự, chi phí sao chép cũng có thể lên đến \(O(L)\) cho mỗi ô. Tổng thời gian cho \(mn\) ô có thể là:

\[
O(mnL).
\]

Với \(L=O(\min(m,n))\), cận trên trở thành:

\[
O(mn\min(m,n)).
\]

Nếu \(m\) và \(n\) cùng bậc, đây có thể là \(O(n^3)\), dù số trạng thái chỉ là \(\Theta(n^2)\).

### Lưu danh sách phần tử được chọn

Một ô có thể lưu danh sách các lựa chọn, chẳng hạn các món hàng đã chọn trong bài toán ba lô. Nếu mỗi trạng thái giữ một danh sách riêng có tối đa \(n\) phần tử, \(S\) trạng thái có thể chiếm \(O(Sn)\) phần tử lưu trữ.

Nếu chỉ lưu một chỉ số quyết định hoặc tham chiếu đến trạng thái trước đó, mỗi ô có thể chỉ cần \(\Theta(1)\) dữ liệu bổ sung. Khi cần kết quả cuối cùng, ta đi ngược theo các quyết định để dựng lại danh sách.

Đây là sự đánh đổi quan trọng: lưu toàn bộ lời giải trong mọi ô giúp truy xuất trực tiếp, còn lưu thông tin truy vết thường tiết kiệm bộ nhớ nhưng cần thêm bước khôi phục.

## 5. Gán tham chiếu, sao chép nông và sao chép sâu

Ba thao tác sau có ngữ nghĩa khác nhau và chi phí khác nhau.

### 5.1. Gán tham chiếu

Một biến mới nhận tham chiếu đến cùng đối tượng:

~~~text
B = A
~~~

Trong nhiều ngôn ngữ có đối tượng tham chiếu, phép gán chỉ sao chép địa chỉ hoặc handle. Chi phí thường là \(\Theta(1)\), bất kể đối tượng có bao nhiêu phần tử.

Tuy nhiên, B và A cùng trỏ đến một dữ liệu. Nếu một bên sửa đối tượng, bên kia có thể nhìn thấy thay đổi. Đây là vấn đề aliasing (nhiều tên cùng tham chiếu một đối tượng).

Trong DP, chia sẻ tham chiếu có thể tiết kiệm bộ nhớ, nhưng chỉ an toàn nếu dữ liệu được dùng theo cách không làm hỏng trạng thái đã lưu.

### 5.2. Sao chép nông

Sao chép nông (shallow copy) tạo một container mới nhưng thường giữ nguyên các tham chiếu đến phần tử bên trong.

Ví dụ, sao chép một mảng gồm \(L\) tham chiếu thường cần tạo \(L\) ô chứa tham chiếu mới:

\[
C_{\mathrm{shallow}}(L)=\Theta(L).
\]

Hai mảng ngoài khác nhau, nhưng các đối tượng con vẫn có thể được chia sẻ.

### 5.3. Sao chép sâu

Sao chép sâu (deep copy) tạo bản sao độc lập của toàn bộ cấu trúc dữ liệu được bao gồm trong thao tác sao chép.

Nếu cấu trúc có tổng cộng \(L\) phần tử hoặc nút cần sao chép, chi phí thường là:

\[
C_{\mathrm{deep}}(L)=\Theta(L).
\]

Nếu cấu trúc có chu kỳ hoặc chia sẻ nhiều nhánh, cách triển khai sao chép sâu còn phải xử lý việc tránh sao chép lặp hoặc giữ đúng quan hệ tham chiếu. Vì vậy, chi phí cụ thể phụ thuộc cấu trúc và thư viện.

### So sánh

| Thao tác | Đối tượng ngoài | Đối tượng bên trong | Chi phí điển hình |
|---|---|---|---:|
| Gán tham chiếu | Dùng chung | Dùng chung | \(\Theta(1)\) |
| Sao chép nông | Tạo container mới | Thường dùng chung | \(\Theta(L)\) cho container \(L\) phần tử |
| Sao chép sâu | Tạo bản mới | Sao chép cả nội dung con | \(\Theta(L)\) theo tổng kích thước cấu trúc |

Không được suy ra chi phí từ cú pháp gán đơn thuần. Hãy kiểm tra ngữ nghĩa kiểu dữ liệu và ngôn ngữ đang dùng.

## 6. Chi phí tổng quát của một bảng DP

Giả sử thuật toán tính \(S\) trạng thái. Với trạng thái \(i\), gọi:

- \(C_{\mathrm{trans}}(i)\): chi phí tính giá trị mới từ các trạng thái trước.
- \(C_{\mathrm{copy}}(i)\): chi phí sao chép giá trị.
- \(C_{\mathrm{alloc}}(i)\): chi phí cấp phát hoặc tạo đối tượng.
- \(s_i\): kích thước giá trị được giữ lại trong ô.

Một mô hình tổng quát cho thời gian là:

\[
\boxed{
T=
\sum_{i=1}^{S}
\left(
C_{\mathrm{trans}}(i)
+
C_{\mathrm{copy}}(i)
+
C_{\mathrm{alloc}}(i)
\right).
}
\]

Bộ nhớ lưu giá trị trong các ô là:

\[
\boxed{
M_{\mathrm{values}}=
\Theta\left(\sum_{i=1}^{S}s_i\right).
}
\]

Nếu có \(S\) ô và mỗi ô lưu giá trị kích thước tối đa \(L\), ta có các cận đơn giản:

\[
T=O(S(C_{\mathrm{trans}}+L+C_{\mathrm{alloc}})),
\]

\[
M=O(SL),
\]

khi chi phí sao chép tỷ lệ với \(L\) và chi phí chuyển trạng thái được chặn đồng đều.

Nếu giá trị được chia sẻ, không được cộng kích thước đối tượng dùng chung nhiều lần. Khi đó cần đếm bộ nhớ của các ô hoặc tham chiếu, bộ nhớ của từng đối tượng thực sự được tạo, các bản sao độc lập và các vùng tạm.

### Không phải mọi thao tác với giá trị lớn đều cần sao chép

Một phép so sánh hai chuỗi có thể dừng ở ký tự khác nhau đầu tiên hoặc phải đọc toàn bộ chuỗi nếu chúng giống nhau. Một phép nối chuỗi có thể tạo chuỗi mới và sao chép cả hai phần, hoặc dùng rope/persistent string để chia sẻ các đoạn. Vì vậy, mô hình chi phí phải gắn với thao tác cụ thể, không chỉ kích thước dữ liệu.

## 7. Ví dụ: LCS lưu độ dài hay lưu cả chuỗi?

Bài toán dãy con chung dài nhất (Longest Common Subsequence — LCS) nhận hai chuỗi \(X\) và \(Y\), có độ dài lần lượt là \(m,n\). Ta cần tìm dãy con xuất hiện theo đúng thứ tự trong cả hai chuỗi, không nhất thiết liên tiếp.

Định nghĩa:

\[
DP[i][j]=\text{độ dài LCS của }X[1..i]\text{ và }Y[1..j].
\]

Công thức chuyển:

\[
DP[i][j]=
\begin{cases}
0, & i=0\text{ hoặc }j=0,\\
DP[i-1][j-1]+1, & X[i]=Y[j],\\
\max(DP[i-1][j],DP[i][j-1]), & X[i]\neq Y[j].
\end{cases}
\]

Có \((m+1)(n+1)=\Theta(mn)\) trạng thái. Nếu mỗi ô lưu một độ dài bằng số nguyên máy, mỗi ô có kích thước \(\Theta(1)\), và mỗi chuyển trạng thái làm số phép toán hằng số:

\[
T(m,n)=\Theta(mn),
\qquad
M(m,n)=\Theta(mn).
\]

### Cách lưu cả chuỗi LCS tại mỗi ô

Giả sử mỗi ô lưu chuỗi LCS tốt nhất của tiền tố tương ứng. Độ dài chuỗi ở một ô có thể lên đến:

\[
L=\min(m,n).
\]

Nếu mỗi ô giữ một bản sao độc lập và phép nối hoặc sao chép cần thời gian tỷ lệ với độ dài chuỗi, ta có cận:

\[
T(m,n)=O(mnL),
\]

\[
M(m,n)=O(mnL).
\]

Khi \(m\) và \(n\) cùng bậc \(N\), cận này là \(O(N^3)\), lớn hơn đáng kể so với cách lưu độ dài.

### Cách lưu độ dài và truy vết

Ta chỉ lưu độ dài trong bảng. Sau khi tính xong, bắt đầu tại \(DP[m][n]\):

- Nếu hai ký tự cuối bằng nhau, đưa ký tự đó vào kết quả và đi chéo lên trái.
- Nếu không, đi về ô có giá trị lớn hơn trong hai ô phía trên hoặc bên trái.
- Tiếp tục đến hàng hoặc cột \(0\).
- Đảo ngược các ký tự đã thu được.

Mỗi bước truy vết giảm ít nhất một chỉ số, nên có tối đa \(O(m+n)\) bước. Tổng thời gian vẫn là \(\Theta(mn)\), cộng \(O(m+n)\) để dựng kết quả. Bộ nhớ bảng là \(\Theta(mn)\), kết quả cuối cùng có tối đa \(O(\min(m,n))\) ký tự.

Nếu chỉ cần độ dài, có thể dùng hai hàng DP liên tiếp để giảm bộ nhớ xuống \(O(\min(m,n))\). Nhưng cách này không giữ đủ thông tin để truy vết trực tiếp; muốn dựng chuỗi cần lưu thêm quyết định, dùng chia để trị hoặc tính lại một phần bảng.

## 8. Ví dụ: edit distance và lưu đường chỉnh sửa

Khoảng cách chỉnh sửa giữa hai chuỗi có thể được tính bằng quy hoạch động. Gọi \(D[i][j]\) là chi phí nhỏ nhất để biến tiền tố dài \(i\) của chuỗi thứ nhất thành tiền tố dài \(j\) của chuỗi thứ hai.

Với chi phí chèn, xóa và thay thế bằng \(1\), công thức là:

\[
D[i][j]=
\min
\begin{cases}
D[i-1][j]+1,\\
D[i][j-1]+1,\\
D[i-1][j-1]+[X[i]\neq Y[j]].
\end{cases}
\]

Bảng có \(\Theta(mn)\) ô. Mỗi ô lưu một số nguyên trong phạm vi \(O(m+n)\), nên cần \(O(\log(m+n))\) bit theo mô hình bit; trong mô hình số nguyên máy với độ dài đầu vào phù hợp, có thể xem mỗi ô là \(\Theta(1)\) từ máy.

Nếu chỉ cần giá trị khoảng cách, thời gian là \(\Theta(mn)\), bộ nhớ bảng là \(\Theta(mn)\) từ máy.

### Lưu toàn bộ chuỗi thao tác tại mỗi ô

Giả sử mỗi ô lưu một danh sách các phép chèn, xóa, thay thế tạo ra lời giải cho tiền tố đó. Danh sách có thể dài \(O(m+n)\). Nếu mỗi ô tạo bản sao độc lập của danh sách cha rồi thêm một thao tác, tổng chi phí có thể lên đến:

\[
O(mn(m+n))
\]

cho cả thời gian sao chép và bộ nhớ lưu các danh sách.

### Lưu quyết định truy vết

Một lựa chọn tiết kiệm hơn là lưu một mã quyết định cho mỗi ô: đi từ ô trên, trái hay chéo. Mỗi ô chỉ cần một số bit hoặc một từ máy tùy cách cài đặt. Sau khi hoàn tất bảng, ta lần theo các quyết định từ \(D[m][n]\) để dựng chuỗi thao tác.

Cách này giữ bộ nhớ ở \(\Theta(mn)\) cho bảng và thông tin quyết định, cộng \(O(m+n)\) cho kết quả. Ta không cần sao chép toàn bộ lịch sử chỉnh sửa trong mỗi ô.

## 9. Ví dụ: knapsack và danh sách món hàng trong mỗi ô

Bài toán ba lô 0/1 có \(n\) món hàng. Món \(i\) có trọng lượng \(w_i\), giá trị \(v_i\), và sức chứa ba lô là \(W\). Mỗi món được chọn tối đa một lần.

Định nghĩa \(DP[i][c]\) là giá trị lớn nhất có thể đạt với \(i\) món đầu và sức chứa \(c\):

\[
DP[i][c]=
\max\left(
DP[i-1][c],
DP[i-1][c-w_i]+v_i
\right)
\]

nếu \(c\geq w_i\), và chỉ dùng phương án không chọn món \(i\) nếu \(c<w_i\).

Bảng có \((n+1)(W+1)=\Theta(nW)\) ô. Mỗi ô lưu một giá trị số, nên thời gian và bộ nhớ bảng chuẩn là:

\[
T(n,W)=\Theta(nW),
\qquad
M(n,W)=\Theta(nW).
\]

### Lưu danh sách món đã chọn trong mỗi ô

Nếu mỗi ô còn lưu một danh sách các món hàng tạo ra giá trị đó, danh sách có thể dài đến \(n\). Nếu mỗi lần cập nhật sao chép danh sách trước đó, một phép chuyển có thể tốn \(O(n)\). Khi có \(\Theta(nW)\) trạng thái:

\[
T(n,W)=O(n^2W),
\]

và nếu giữ danh sách độc lập trong mọi ô:

\[
M(n,W)=O(n^2W).
\]

Đây là cận trên trong mô hình sao chép danh sách; chi phí thực tế có thể thấp hơn nếu danh sách thường ngắn hoặc dữ liệu được chia sẻ.

### Lưu quyết định hoặc con trỏ cha

Thay vì lưu cả danh sách, ta có thể lưu một bit cho biết có chọn món hiện tại hay không, một con trỏ hoặc cặp chỉ số đến trạng thái trước, hoặc một mã quyết định nhỏ.

Sau khi tính xong, bắt đầu từ \(DP[n][W]\), lần ngược các quyết định để tìm tập món. Bảng quyết định cần \(O(nW)\) bit hoặc từ máy tùy biểu diễn; thời gian truy vết là \(O(n)\).

Nếu chỉ cần giá trị tối ưu, có thể dùng hai hàng hoặc một mảng một chiều để giảm bộ nhớ. Với mảng một chiều cho knapsack 0/1, cần duyệt sức chứa theo thứ tự giảm để không dùng lại cùng một món nhiều lần trong một lượt cập nhật.

## 10. Chia sẻ cấu trúc thay vì sao chép toàn bộ

Một kỹ thuật quan trọng là tạo giá trị mới bằng cách chia sẻ phần dữ liệu không thay đổi. Cách này thường được gọi là structural sharing và xuất hiện trong cấu trúc dữ liệu bất biến hoặc persistent data structure.

Ví dụ, một danh sách liên kết bất biến có thể tạo danh sách mới bằng cách thêm một nút ở đầu và trỏ đến phần đuôi cũ:

~~~text
new_list = Node(new_item, old_list)
~~~

Nếu chỉ tạo một nút mới và dùng chung phần đuôi, thao tác tạo danh sách mới có thể là \(\Theta(1)\). Nhiều trạng thái DP có thể chia sẻ các phần của lời giải trước đó.

Tuy nhiên:

- Dữ liệu được chia sẻ phải không bị sửa làm thay đổi trạng thái cũ.
- Bộ nhớ tổng phụ thuộc số nút mới được tạo, không phải tổng chiều dài logic của mọi danh sách.
- Truy cập phần tử hoặc dựng kết quả cuối cùng có thể tốn thêm thời gian.
- Nếu mỗi trạng thái tạo một cấu trúc mới có kích thước lớn mà không chia sẻ, lợi ích sẽ mất đi.

### Ví dụ: lưu đường đi bằng nút cha

Thay vì sao chép toàn bộ đường đi từ trạng thái trước rồi thêm lựa chọn mới, ta có thể lưu một nút chứa lựa chọn hiện tại và tham chiếu đến nút cha. Mỗi trạng thái chỉ tạo một nút mới và tham chiếu đến nút cha. Khi cần đường đi, ta đi ngược chuỗi nút rồi đảo thứ tự.

Nếu mỗi trạng thái tạo tối đa một nút và có \(S\) trạng thái, số nút mới là \(O(S)\). Bộ nhớ có thể giảm từ \(O(SL)\) xuống \(O(S)\), với điều kiện cấu trúc được chia sẻ và mỗi nút chỉ chứa thông tin hằng số.

## 11. Sao chép bảng hoặc hàng DP trong mỗi lượt

Không chỉ giá trị trong ô mới gây chi phí. Cách cập nhật toàn bộ hàng hoặc bảng cũng có thể tạo thêm bản sao lớn.

Xét thuật toán có \(n\) vòng lặp ngoài, mỗi lượt tạo một bản sao của mảng DP dài \(W+1\):

~~~text
current = initial_row

for i = 1 to n:
    next = copy(current)
    update(next, current, item[i])
    current = next
~~~

Mỗi lần sao chép cần \(\Theta(W)\) thao tác và bộ nhớ tạm \(\Theta(W)\). Qua \(n\) lượt, chi phí sao chép là:

\[
\Theta(nW).
\]

Nếu phần cập nhật cũng duyệt \(W\) ô, tổng thời gian vẫn là \(\Theta(nW)\), nhưng phép sao chép là một phần đáng kể của hệ số thực thi.

Nếu trong mỗi lượt ta sao chép một bảng hai chiều \(n\times W\), chi phí có thể tăng thêm một hệ số \(n\), dẫn đến \(O(n^2W)\). Hãy xác định chính xác đối tượng được sao chép và kích thước của nó.

### Cập nhật tại chỗ

Một số DP có thể cập nhật trực tiếp mảng hiện tại, giảm số lần cấp phát và sao chép. Nhưng thứ tự cập nhật phải bảo đảm công thức chuyển đọc đúng trạng thái của vòng trước.

Ví dụ, knapsack 0/1 duyệt sức chứa giảm dần để giá trị ở sức chứa nhỏ hơn chưa bị cập nhật bởi chính món hiện tại. Nếu duyệt tăng dần, thuật toán có thể biến thành bài toán cho phép lấy một món nhiều lần.

Tối ưu sao chép không được làm thay đổi ý nghĩa trạng thái hoặc phá vỡ tính đúng đắn của quy hoạch động.

## 12. Hai hàng DP và đánh đổi với truy vết

Nhiều công thức DP chỉ phụ thuộc vào một số hàng hoặc lớp trước đó. Khi đó, ta không cần giữ toàn bộ bảng để tính giá trị tối ưu.

Nếu trạng thái \(DP[i][j]\) chỉ phụ thuộc hàng \(i-1\) và một số ô cùng hàng, ta có thể giữ hai hàng:

- Hàng trước.
- Hàng đang tính.

Sau khi hoàn tất một hàng, hoán đổi hai tham chiếu và tái sử dụng vùng nhớ.

Nếu bảng đầy đủ có \(mn\) ô, bộ nhớ có thể giảm từ:

\[
\Theta(mn)
\]

xuống:

\[
\Theta(n)
\]

hoặc \(\Theta(\min(m,n))\) nếu đổi vai hai chiều để giữ hàng ngắn hơn.

### Điều phải đánh đổi

Nếu cần khôi phục đường đi hoặc lời giải cụ thể, hai hàng không còn lưu toàn bộ lịch sử trạng thái. Có một số lựa chọn:

- Lưu bảng quyết định nhỏ cho mỗi ô.
- Lưu điểm phân nhánh hoặc con trỏ cha.
- Tính lại một phần bảng khi truy vết.
- Dùng thuật toán chia để trị để dựng lời giải với bộ nhớ thấp hơn.
- Chấp nhận lưu toàn bảng nếu yêu cầu truy vết nhanh và bộ nhớ cho phép.

Không nên kết luận rằng giảm xuống hai hàng luôn giữ nguyên khả năng khôi phục lời giải. Cần nêu rõ đầu ra yêu cầu chỉ là giá trị tối ưu hay cả cấu trúc lời giải.

## 13. Cấp phát và thu hồi đối tượng trong các ô

Nếu mỗi ô tạo một đối tượng riêng, chi phí có thể gồm:

- Cấp phát vùng nhớ.
- Khởi tạo trường dữ liệu.
- Sao chép hoặc tham chiếu đến dữ liệu khác.
- Quản lý vòng đời.
- Thu hồi hoặc để bộ thu gom rác xử lý.

Trong mô hình RAM đơn giản, cấp phát một đối tượng kích thước hằng số thường được xem là \(\Theta(1)\). Nhưng nếu đối tượng chứa \(L\) phần tử cần khởi tạo, chi phí khởi tạo có thể là \(\Theta(L)\).

Một bảng có \(S\) ô, mỗi ô cấp phát một danh sách kích thước \(L_i\), có tổng chi phí khởi tạo:

\[
\Theta\left(\sum_{i=1}^{S}L_i\right)
\]

nếu mỗi phần tử cần được tạo hoặc khởi tạo riêng.

Trong triển khai thực tế, cấp phát nhiều đối tượng nhỏ có thể làm tăng overhead của allocator, áp lực bộ thu gom rác và phân mảnh bộ nhớ. Những yếu tố này ảnh hưởng thời gian đo được, dù phân tích tiệm cận vẫn dùng tổng số đối tượng và tổng kích thước dữ liệu để mô tả xu hướng.

## 14. Biểu diễn nén và bitset

Một số trạng thái DP chỉ cần lưu tập lựa chọn, tập khả thi hoặc các giá trị Boolean. Dùng một phần tử Boolean riêng cho mỗi trạng thái có thể tốn một byte hoặc một từ máy tùy biểu diễn. Dùng bitset có thể lưu nhiều trạng thái trong một từ.

Nếu có \(S\) trạng thái Boolean:

- Mảng Boolean thông thường có thể cần \(\Theta(S)\) byte hoặc từ máy.
- Bitset cần \(\Theta(S)\) bit, tương đương \(\Theta(S/w)\) từ máy với từ có \(w\) bit.

Các phép toán trên bitset có thể xử lý \(w\) trạng thái cùng lúc bằng một phép toán từ máy. Điều này có thể giảm hệ số thời gian và bộ nhớ, nhưng cần tính chi phí dịch bit, hợp và xử lý phần dư ở cuối.

### Ví dụ: tập tổng con

Trong bài toán subset sum, ta có thể biểu diễn các tổng đạt được từ \(0\) đến \(W\) bằng một bitset. Khi xử lý giá trị \(v\), cập nhật:

~~~text
reachable = reachable OR (reachable << v)
~~~

Nếu từ máy có \(w\) bit, một phép dịch và hợp trên bitset dài \(W+1\) bit cần khoảng \(O(W/w)\) thao tác từ máy trong mô hình phù hợp, thay vì cập nhật từng Boolean riêng lẻ.

Tuy nhiên, nếu cần truy vết tập phần tử tạo ra một tổng, chỉ giữ bitset cuối cùng có thể chưa đủ. Cần lưu thêm thông tin quyết định hoặc thiết kế lại cách dựng lời giải.

## 15. Mô hình bit và giá trị DP lớn

Khi giá trị trong ô là số nguyên lớn, mô hình số phép toán trên số nguyên máy có thể đánh giá thấp chi phí.

Gọi \(B_i\) là số bit của giá trị trong ô \(i\). Khi đó:

\[
M_{\mathrm{values}}
=
\Theta\left(\sum_i B_i\right)
\]

bit cho các số nguyên có độ chính xác tùy ý, chưa tính overhead.

Nếu mỗi chuyển trạng thái cộng hai số có tối đa \(B\) bit, phép cộng theo thuật toán thông thường cần \(O(B)\) thời gian. Nếu có \(S\) trạng thái, tổng thời gian số học có thể là:

\[
O(SB)
\]

thay vì \(O(S)\).

Nếu phép chuyển nhân số lớn, chi phí còn phụ thuộc thuật toán nhân và kích thước bit của các toán hạng. Vì vậy, khi DP đếm số cách hoặc lưu chi phí số học rất lớn, nên nêu rõ đang dùng mô hình RAM hay mô hình bit.

### Ví dụ: đếm số đường đi

Trong một lưới, số đường đi từ góc này đến góc kia có thể là một hệ số nhị thức. Với lưới kích thước \(n\times n\), số đường đi có thể tăng theo hàm mũ theo \(n\), nên số bit của kết quả là \(\Theta(n)\).

Bảng có \(\Theta(n^2)\) ô. Nếu lưu số nguyên chính xác ở từng ô, kích thước bit của các ô gần cuối có thể là \(\Theta(n)\), và tổng số bit có thể lên đến \(O(n^3)\). Nếu chỉ lưu kết quả theo modulo một hằng số, mỗi ô có thể trở về kích thước từ máy cố định, đổi lại bài toán chỉ giữ phần dư chứ không giữ số lượng chính xác.

## 16. Đánh giá bộ nhớ thực tế

Bộ nhớ tổng thể của một thuật toán DP có thể phân thành:

\[
M_{\mathrm{total}}
=
M_{\mathrm{table}}
+
M_{\mathrm{values}}
+
M_{\mathrm{copies}}
+
M_{\mathrm{temporary}}
+
M_{\mathrm{output}}.
\]

Trong đó:

- \(M_{\mathrm{table}}\): vùng chứa các ô, chỉ số và tham chiếu.
- \(M_{\mathrm{values}}\): nội dung các giá trị được giữ lại.
- \(M_{\mathrm{copies}}\): các bản sao độc lập được tạo trong quá trình tính.
- \(M_{\mathrm{temporary}}\): vùng tạm để nối chuỗi, trộn mảng hoặc cấp phát trung gian.
- \(M_{\mathrm{output}}\): kết quả cuối cùng nếu không tính nó vào bộ nhớ phụ theo quy ước.

Một số vùng có thể trùng nhau hoặc được chia sẻ; không được cộng cùng một đối tượng nhiều lần. Ngược lại, một phép nối chuỗi có thể tạm thời giữ cả chuỗi cũ, chuỗi mới và vùng đệm, khiến đỉnh bộ nhớ cao hơn kích thước kết quả cuối cùng.

### Bộ nhớ đỉnh khác tổng lượng cấp phát

Nếu thuật toán tạo một đối tượng rồi giải phóng trước khi tạo đối tượng tiếp theo, tổng lượng cấp phát trong suốt quá trình có thể lớn nhưng bộ nhớ đồng thời nhỏ. Ngược lại, nếu giữ mọi bản sao trong bảng, bộ nhớ đỉnh tăng theo tổng kích thước các đối tượng còn sống.

Vì vậy, cần phân biệt:

- Tổng số byte đã cấp phát trong toàn bộ lần chạy.
- Bộ nhớ đang còn sống tại một thời điểm.
- Bộ nhớ đỉnh (peak memory).
- Dung lượng bảng DP được giữ lại.
- Bộ nhớ phụ theo định nghĩa của bài toán.

## 17. Cách viết lại DP để giảm chi phí sao chép

Khi phát hiện mỗi ô lưu một giá trị lớn, có thể xem xét các cách sau.

### Chỉ lưu giá trị cần cho chuyển trạng thái

Nếu trạng thái sau chỉ cần độ dài, chi phí hoặc điểm số, hãy lưu đúng đại lượng đó thay vì lưu toàn bộ lời giải. Ví dụ, lưu độ dài LCS thay vì chuỗi LCS đầy đủ.

### Lưu quyết định thay cho lịch sử

Lưu mã lựa chọn, chỉ số cha hoặc hướng truy vết. Dựng lời giải một lần ở cuối thay vì sao chép lịch sử ở mọi ô.

### Dùng tham chiếu bất biến

Nếu giá trị không bị sửa sau khi lưu, nhiều trạng thái có thể tham chiếu đến cùng dữ liệu. Điều này tránh bản sao nội dung nhưng cần quản lý vòng đời và bảo đảm không có cập nhật làm thay đổi trạng thái cũ.

### Dùng cấu trúc chia sẻ

Danh sách liên kết bất biến, cây persistent hoặc cấu trúc nút cha có thể tạo phiên bản mới bằng cách chỉ cấp phát phần thay đổi. Phải tính cả chi phí truy cập và dựng kết quả cuối.

### Dùng rolling array

Nếu chỉ cần một vài lớp trạng thái trước đó, tái sử dụng mảng thay vì giữ toàn bộ bảng. Cần kiểm tra thứ tự cập nhật và yêu cầu truy vết.

### Dùng bitset hoặc biểu diễn nén

Khi trạng thái chỉ là Boolean hoặc tập hợp nhỏ, bitset có thể giảm dung lượng và tận dụng phép toán theo từ máy.

### Dùng modulo khi bài toán cho phép

Nếu đề bài chỉ cần số cách theo modulo \(M\), lưu phần dư giúp giới hạn kích thước số. Không được dùng modulo nếu cần kết quả chính xác hoặc phép so sánh tối ưu bị thay đổi bởi phép lấy dư.

## 18. Quy trình phân tích chi phí biểu diễn và sao chép

Khi đọc một thuật toán quy hoạch động, hãy làm theo các bước:

1. **Đếm số trạng thái:** xác định số ô \(S\) theo các tham số đầu vào.
2. **Xác định kiểu giá trị:** số máy, số lớn, chuỗi, danh sách, tập hợp, con trỏ hay cấu trúc khác.
3. **Ước lượng kích thước mỗi giá trị:** gọi \(L_i\) hoặc \(B_i\), không mặc định là hằng số.
4. **Đọc ngữ nghĩa gán:** phép gán tạo bản sao, sao chép nông hay chỉ truyền tham chiếu?
5. **Đếm số lần sao chép:** mỗi ô sao chép bao nhiêu giá trị, kích thước từng giá trị là bao nhiêu?
6. **Tính chi phí chuyển trạng thái:** cộng phép so sánh, nối, cộng số lớn, cấp phát và sao chép.
7. **Tính bộ nhớ được giữ đồng thời:** phân biệt đối tượng dùng chung, bản sao độc lập và vùng tạm.
8. **Xem xét truy vết:** thuật toán có lưu cả lời giải trong mỗi ô hay chỉ lưu quyết định?
9. **Tìm tối ưu phù hợp:** rolling array, con trỏ cha, structural sharing, bitset hoặc modulo nếu hợp lệ.
10. **Nêu mô hình:** RAM từ máy, độ phức tạp theo bit, hoặc chi phí thực thi phụ thuộc ngôn ngữ/runtime.

### Mẫu báo cáo

“Thuật toán có \(S(n)\) trạng thái. Mỗi ô lưu một giá trị kích thước tối đa \(L(n)\), và mỗi trạng thái sao chép toàn bộ giá trị đó một lần. Vì vậy, chi phí sao chép là \(O(S(n)L(n))\), còn bộ nhớ giá trị nếu giữ các bản sao độc lập là \(O(S(n)L(n))\). Nếu thay giá trị bằng tham chiếu đến cấu trúc bất biến và chỉ tạo một nút mới kích thước hằng số cho mỗi trạng thái, bộ nhớ có thể giảm xuống \(O(S(n))\), chưa tính dữ liệu dùng chung được giữ lại.”

## 19. Những lỗi thường gặp

**Đếm số ô rồi kết luận ngay bộ nhớ.** Số ô chỉ cho biết số trạng thái. Nếu mỗi ô chứa chuỗi hoặc danh sách dài, phải cộng kích thước nội dung.

**Coi mọi phép gán là sao chép toàn bộ.** Một phép gán có thể chỉ sao chép tham chiếu. Ngược lại, một thao tác copy hoặc phép nối có thể tạo bản sao lớn. Phải xác định ngữ nghĩa thực tế.

**Coi sao chép nông là sao chép sâu.** Container mới có thể vẫn chia sẻ các đối tượng con. Điều này ảnh hưởng cả bộ nhớ lẫn tính đúng đắn khi dữ liệu có thể thay đổi.

**Bỏ qua chi phí nối chuỗi.** Nối hai chuỗi thường phải tạo nội dung mới trong biểu diễn chuỗi phẳng. Nếu thực hiện ở mọi ô DP, chi phí có thể thêm một thừa số bằng độ dài chuỗi.

**Lưu toàn bộ lời giải trong từng trạng thái.** Cách này đơn giản nhưng có thể làm bộ nhớ và thời gian tăng mạnh. Hãy cân nhắc lưu quyết định hoặc con trỏ cha.

**Nhân kích thước lớn với số ô mà không xét chia sẻ.** Nếu nhiều ô cùng tham chiếu một đối tượng, không được tính toàn bộ nội dung đối tượng lặp lại cho mỗi tham chiếu. Hãy đếm số bản sao độc lập và đối tượng thực tế.

**Bỏ qua bộ nhớ tạm.** Phép nối, chuyển đổi hoặc sao chép có thể tạo vùng tạm tồn tại đồng thời với dữ liệu cũ. Bộ nhớ đỉnh có thể lớn hơn bảng sau khi hoàn tất.

**Dùng mô hình số nguyên máy cho số lớn.** Nếu kết quả có hàng nghìn hoặc hàng triệu bit, phép cộng và sao chép không còn là chi phí hằng số.

**Tối ưu bộ nhớ làm hỏng truy vết.** Hai hàng DP có thể đủ để tính giá trị nhưng không đủ để dựng đường đi. Cần nêu rõ đầu ra yêu cầu.

**Cập nhật tại chỗ sai thứ tự.** Trong knapsack 0/1, duyệt sức chứa sai chiều có thể dùng một món nhiều lần. Tối ưu sao chép phải giữ nguyên quan hệ phụ thuộc của trạng thái.

## 20. Bài tập tự kiểm tra

### Bài 1 — Số ô và kích thước giá trị

Một bảng có \(n^2\) ô. Mỗi ô lưu một chuỗi dài tối đa \(n\) ký tự và mỗi chuỗi là bản sao độc lập. Hãy cho cận trên bộ nhớ nội dung.

**Đáp án:** \(O(n^3)\) ký tự, vì có \(n^2\) chuỗi và mỗi chuỗi dài \(O(n)\).

### Bài 2 — Gán tham chiếu

Một bảng có \(S\) ô, mỗi ô giữ tham chiếu đến một trong \(K\) đối tượng chuỗi dùng chung. Mỗi tham chiếu có kích thước hằng số. Bộ nhớ tham chiếu và bộ nhớ chuỗi được tính thế nào?

**Đáp án:** Bảng tham chiếu cần \(\Theta(S)\) từ máy. Nội dung chuỗi được tính một lần theo các đối tượng thực sự tồn tại, không nhân kích thước chuỗi với \(S\) nếu chúng được chia sẻ.

### Bài 3 — Sao chép danh sách

Có \(nW\) trạng thái DP. Mỗi trạng thái sao chép một danh sách có tối đa \(n\) phần tử trước khi thêm lựa chọn mới. Hãy cho cận trên tổng thời gian sao chép nếu mỗi phần tử được sao chép trong thời gian hằng số.

**Đáp án:** \(O(n^2W)\).

### Bài 4 — LCS lưu độ dài

Với hai chuỗi độ dài \(m,n\), bảng LCS lưu một số nguyên máy tại mỗi ô. Hãy xác định thời gian và bộ nhớ bảng.

**Đáp án:** Có \(\Theta(mn)\) ô, mỗi chuyển trạng thái làm công việc hằng số, nên thời gian \(\Theta(mn)\) và bộ nhớ bảng \(\Theta(mn)\) từ máy.

### Bài 5 — LCS lưu chuỗi

Nếu mỗi ô LCS lưu một chuỗi dài tối đa \(L=\min(m,n)\), mỗi lần tạo ô mới sao chép toàn bộ chuỗi, hãy cho cận trên thời gian sao chép và bộ nhớ khi giữ mọi chuỗi độc lập.

**Đáp án:** \(O(mnL)\) cho cả thời gian sao chép và bộ nhớ nội dung.

### Bài 6 — Rolling array

Một DP có \(m\) hàng và \(n\) cột, mỗi hàng chỉ phụ thuộc hàng trước. Nếu chỉ cần giá trị cuối, có thể giảm bộ nhớ bảng xuống bao nhiêu?

**Đáp án:** Dùng hai hàng, cần \(O(n)\) bộ nhớ; có thể là \(O(\min(m,n))\) nếu đổi chiều để lưu hàng ngắn hơn.

### Bài 7 — Số nguyên lớn

Một bảng lưu các số nguyên có kích thước tối đa \(B(n)\) bit trong \(S(n)\) ô. Hãy cho cận bộ nhớ theo bit và chi phí sao chép toàn bộ bảng một lần.

**Đáp án:** Bộ nhớ nội dung \(O(S(n)B(n))\) bit; sao chép toàn bộ bảng cần \(O(S(n)B(n))\) thời gian trong mô hình sao chép theo bit.

### Bài 8 — Sao chép nông và sâu

Một danh sách có \(L\) phần tử, mỗi phần tử là tham chiếu đến một mảng con dài \(K\). So sánh chi phí sao chép nông và sao chép sâu trong mô hình không chia sẻ bản sao.

**Đáp án:** Sao chép nông tạo container và sao chép \(L\) tham chiếu, chi phí \(\Theta(L)\). Sao chép sâu còn sao chép \(L\) mảng con, chi phí \(\Theta(LK)\).

### Bài 9 — Knapsack và truy vết

Vì sao lưu một mã quyết định hoặc con trỏ cha trong mỗi ô thường tiết kiệm hơn lưu toàn bộ danh sách món hàng trong mỗi ô?

**Đáp án:** Mã quyết định hoặc con trỏ có kích thước hằng số, trong khi danh sách có thể dài \(\Theta(n)\). Truy vết chỉ dựng danh sách cuối cùng một lần.

### Bài 10 — Cập nhật tại chỗ

Trong knapsack 0/1 dùng mảng một chiều, vì sao phải duyệt sức chứa theo thứ tự giảm dần?

**Đáp án:** Để giá trị ở sức chứa nhỏ hơn vẫn thuộc trạng thái trước khi xét món hiện tại. Nếu duyệt tăng dần, một món có thể được dùng nhiều lần trong cùng lượt, làm thay đổi bài toán thành knapsack không giới hạn.

## 21. Tiêu chí hoàn thành bài học

Bạn đã nắm được chi phí biểu diễn và sao chép giá trị trong mỗi ô DP khi có thể:

- Phân biệt số lượng trạng thái với tổng kích thước dữ liệu được lưu.
- Tính bộ nhớ theo tổng kích thước giá trị của các ô.
- Phân biệt số nguyên máy với số nguyên độ chính xác tùy ý.
- Ước lượng chi phí sao chép chuỗi, mảng, danh sách và cấu trúc cây.
- Phân biệt gán tham chiếu, sao chép nông và sao chép sâu.
- Bổ sung chi phí sao chép và cấp phát vào thời gian của từng trạng thái.
- Giải thích vì sao lưu cả lời giải trong mọi ô có thể làm tăng độ phức tạp.
- Dùng truy vết, con trỏ cha hoặc structural sharing để giảm bản sao.
- Áp dụng rolling array khi trạng thái chỉ phụ thuộc một số hàng trước.
- Phân tích LCS, edit distance và knapsack theo cả thời gian lẫn bộ nhớ.
- Nhận biết ảnh hưởng của số nguyên lớn, bitset và mô hình độ phức tạp theo bit.
- Nêu rõ bộ nhớ bảng, đối tượng dùng chung, bản sao và vùng tạm.

Trong quy hoạch động, số ô chỉ mô tả số trạng thái; chi phí thực còn phụ thuộc cách biểu diễn giá trị và cách các giá trị được tạo, sao chép và giữ lại. Nếu mỗi ô lưu một đại lượng cố định, mô hình quen thuộc theo số trạng thái thường phù hợp. Nếu mỗi ô lưu chuỗi, danh sách hoặc số nguyên lớn, cần cộng kích thước và chi phí thao tác trên nội dung đó. Lưu giá trị gọn, dùng truy vết và chia sẻ cấu trúc có thể giảm đáng kể thời gian và bộ nhớ mà vẫn giữ nguyên kết quả của thuật toán.
