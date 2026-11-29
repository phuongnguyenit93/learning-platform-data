# Tự thông tin và độ bất ngờ của một kết quả

Một hệ thống báo “yêu cầu thành công” khi gần như mọi yêu cầu đều thành công. Một hệ thống khác báo một kết quả rất hiếm theo mô hình dự đoán. Hai thông báo đều có thể chỉ chứa một nhãn, nhưng mức độ bất ngờ không giống nhau.

**Tự thông tin**, hay surprisal, đo độ bất ngờ của một kết quả bằng âm logarit xác suất của nó. Kết quả càng ít có khả năng xảy ra theo mô hình, tự thông tin càng lớn.

Đây là một đại lượng toán học phụ thuộc phân phối xác suất, không trực tiếp đo giá trị thực tế, độ quan trọng hoặc ý nghĩa của nội dung. Bài học xây dựng công thức, giải thích vì sao logarit xuất hiện và kết nối nó với mã hóa, xác suất có điều kiện và việc xử lý các kết quả hiếm trong phần mềm.

## 1. Xác định kết quả và mô hình xác suất trước khi đo

Cho biến ngẫu nhiên rời rạc \(X\) với hàm khối xác suất:

\[
p_X(x)=P(X=x).
\]

Với một giá trị \(x\) có \(p_X(x)>0\), ta muốn gán một con số cho mức bất ngờ khi quan sát \(X=x\).

Phải xác định rõ ba thành phần:

- Kết quả đang nói tới là gì?
- Xác suất được tính theo mô hình nào?
- Có điều kiện hoặc thông tin đã biết nào đang được dùng không?

Ví dụ, xác suất một ký tự là “a” có thể khác nhau theo ngôn ngữ, loại văn bản và các ký tự đứng trước. Cùng một ký tự nhận mức tự thông tin khác nhau trong các mô hình khác nhau.

### 1.1. Một kết quả cụ thể khác một biến cố gồm nhiều kết quả

Gieo xúc xắc công bằng:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Thông báo “ra 6” có xác suất \(1/6\). Thông báo “ra số chẵn” có xác suất \(1/2\). Hai thông báo đều có thể đúng trong cùng một lần gieo, nhưng thông báo thứ nhất cụ thể hơn và ít có khả năng xảy ra hơn.

Muốn so sánh tự thông tin, phải dùng xác suất của đúng thông báo hoặc biến cố được mô tả. Không lấy xác suất của một kết quả đơn lẻ thay cho xác suất của một nhóm kết quả.

## 2. Định nghĩa tự thông tin

Với cơ số logarit \(b>1\), tự thông tin của kết quả \(x\) là:

\[
\boxed{I_X(x)=-\log_b p_X(x)
=\log_b\frac1{p_X(x)}.}
\]

Nếu chỉ quan tâm một biến cố \(A\), với \(P(A)>0\), có thể tương tự viết:

\[
I(A)=-\log_bP(A).
\]

Trong bài, mặc định dùng cơ số 2:

\[
\boxed{I_X(x)=-\log_2P(X=x).}
\]

Đơn vị tương ứng là **bit**.

### 2.1. Các tính chất trực tiếp

Với \(0<p\le1\):

\[
I(p)\ge0.
\]

Nếu \(p=1\):

\[
I(1)=0.
\]

Một kết quả chắc chắn theo mô hình không tạo bất ngờ về việc kết quả nào sẽ xuất hiện.

Nếu \(p_1<p_2\), thì:

\[
I(p_1)>I(p_2).
\]

Một kết quả hiếm hơn có độ bất ngờ lớn hơn.

Khi \(p\to0^+\):

\[
I(p)\to+\infty.
\]

Độ bất ngờ tăng không bị chặn khi xác suất tiến sát 0.

### 2.2. Một bit bất ngờ có nghĩa gì?

Một kết quả có xác suất \(1/2\) mang:

\[
-\log_2(1/2)=1\text{ bit}.
\]

Nếu xác suất bằng \(2^{-k}\), tự thông tin bằng \(k\) bit.

Mỗi lần xác suất giảm một nửa, tự thông tin tăng một bit:

\[
I(p/2)=I(p)+1.
\]

Đây là quan hệ theo tỷ lệ xác suất, không phải mức tăng tuyến tính theo chênh lệch xác suất tuyệt đối.

## 3. Vì sao dùng logarit thay vì một thước đo hiếm tùy ý?

Có thể dùng \(1/p\) để cho kết quả hiếm một số lớn. Nhưng thước đo đó không biến xác suất của các kết quả độc lập thành tổng thông tin.

Giả sử hai biến cố độc lập có xác suất \(p\) và \(q\). Xác suất cả hai cùng xảy ra bằng \(pq\). Ta muốn thông tin của hai kết quả độc lập cộng lại:

\[
I(pq)=I(p)+I(q).
\]

Logarit có đúng tính chất:

\[
-\log_b(pq)=-\log_bp-\log_bq.
\]

Các yêu cầu thường dùng để dẫn tới dạng tự thông tin là:

1. Chỉ phụ thuộc xác suất của kết quả.
2. Thay đổi liên tục theo xác suất.
3. Giảm khi xác suất tăng.
4. Cộng được khi xác suất nhân theo các kết quả độc lập.

Đặt \(h(t)=I(e^{-t})\), với \(t\ge0\). Tính cộng cho:

\[
h(s+t)=h(s)+h(t).
\]

Dưới điều kiện liên tục, dạng hàm tương ứng là \(h(t)=ct\), nên:

\[
I(p)=-c\ln p,
\qquad c>0.
\]

Chọn đơn vị để một kết quả xác suất \(1/2\) có thông tin 1 sẽ cho \(c=1/\ln2\), tức \(-\log_2p\).

Logarit vì thế gắn một quy tắc cộng thông tin với quy tắc nhân xác suất, thay vì chỉ là một lựa chọn làm cho số nhỏ dễ hiển thị hơn.

## 4. Cơ số logarit quyết định đơn vị

| Cơ số | Công thức | Đơn vị |
|---|---|---|
| 2 | \(-\log_2p\) | bit |
| \(e\) | \(-\ln p\) | nat |
| 10 | \(-\log_{10}p\) | hartley, cũng gọi là đơn vị thập phân |

Đổi cơ số:

\[
\log_bp=\frac{\ln p}{\ln b}.
\]

Do đó:

\[
I_{\mathrm{bit}}=rac{I_{\mathrm{nat}}}{\ln2},
\qquad
I_{\mathrm{nat}}=I_{\mathrm{bit}}\ln2.
\]

Cơ số thay đổi đơn vị và giá trị số, nhưng không đổi thứ tự kết quả nào bất ngờ hơn.

Không cộng trực tiếp một giá trị tính bằng bit với một giá trị tính bằng nat nếu chưa đổi về cùng đơn vị. Khi đọc một công thức dùng “log” mà không ghi cơ số, phải xác định quy ước của tài liệu hoặc chương trình.

## 5. Ví dụ: đồng xu công bằng và đồng xu lệch

### 5.1. Đồng xu công bằng

Hai kết quả ngửa và sấp đều có xác suất \(1/2\). Mỗi kết quả mang:

\[
I(N)=I(S)=1\text{ bit}.
\]

Không kết quả nào bất ngờ hơn kết quả kia theo mô hình này.

### 5.2. Đồng xu có xác suất ngửa 0,9

Giả sử:

\[
P(N)=0{,}9,
\qquad
P(S)=0{,}1.
\]

Khi đó:

\[
I(N)=-\log_2(0{,}9)\approx0{,}1520\text{ bit},
\]

\[
I(S)=-\log_2(0{,}1)\approx3{,}3219\text{ bit}.
\]

Cùng một đồng xu có hai kết quả, nhưng tự thông tin của mỗi kết quả không bắt buộc bằng 1 bit. Kết quả sấp hiếm hơn nên bất ngờ hơn.

| Xác suất kết quả | Tự thông tin theo bit |
|---:|---:|
| 1 | 0 |
| 1/2 | 1 |
| 1/4 | 2 |
| 1/8 | 3 |
| 0,1 | Khoảng 3,3219 |
| 0,01 | Khoảng 6,6439 |

Nếu một nguồn có \(m\) kết quả đồng khả năng, mỗi kết quả mang \(\log_2m\) bit. Số này có thể không nguyên, chẳng hạn xúc xắc công bằng cho \(\log_26\approx2{,}5850\) bit mỗi mặt.

## 6. Tính cộng cho những kết quả độc lập

Cho hai biến rời rạc \(X,Y\) độc lập và một cặp \((x,y)\) có xác suất dương. Ta có:

\[
P(X=x,Y=y)=p_X(x)p_Y(y).
\]

Tự thông tin của cặp:

\[
\begin{aligned}
I_{X,Y}(x,y)
&=-\log_2P(X=x,Y=y)\\
&=-\log_2p_X(x)-\log_2p_Y(y).
\end{aligned}
\]

Vậy:

\[
\boxed{I_{X,Y}(x,y)=I_X(x)+I_Y(y).}
\]

Gieo độc lập ba đồng xu công bằng. Một chuỗi cụ thể như \(NNS\) có xác suất \(1/8\), nên mang 3 bit, đúng bằng tổng một bit từ mỗi kết quả.

### 6.1. Một chuỗi cụ thể khác một tập chuỗi

Biến cố “đúng hai mặt ngửa trong ba lượt” gồm:

\[
\{NNS,NSN,SNN\}.
\]

Xác suất của nó là \(3/8\), nên tự thông tin là:

\[
-\log_2(3/8)\approx1{,}4150\text{ bit}.
\]

Nó ít thông tin hơn việc biết chính xác chuỗi \(NNS\), vì thông báo không cho biết vị trí mặt sấp.

Không cộng thông tin của các chuỗi thay thế nhau để tìm thông tin của hợp. Phải cộng xác suất của các trường hợp rời nhau trước, rồi mới lấy âm logarit.

\[
I(A\cup B)=-\log_2(P(A)+P(B))
\]

khi \(A,B\) rời nhau và hợp có xác suất dương, chứ không phải \(I(A)+I(B)\).

## 7. Khi phụ thuộc: dùng thông tin có điều kiện

Nếu \(p_X(x)>0\) và xác suất chung dương, quy tắc nhân tổng quát là:

\[
P(X=x,Y=y)=p_X(x)P(Y=y\mid X=x).
\]

Định nghĩa tự thông tin có điều kiện:

\[
I_{Y\mid X}(y\mid x)
=-\log_2P(Y=y\mid X=x).
\]

Suy ra quy tắc chuỗi:

\[
\boxed{
I_{X,Y}(x,y)=I_X(x)+I_{Y\mid X}(y\mid x).
}
\]

Không cần độc lập cho công thức này. Độc lập chỉ cho phép thay xác suất có điều kiện bằng xác suất biên, từ đó rút gọn về tổng hai tự thông tin riêng.

### 7.1. Ví dụ lặp lại cùng một bit

Cho \(X\) là bit công bằng và \(Y=X\). Cặp \((1,1)\) có xác suất \(1/2\), không phải \(1/4\). Vì thế:

\[
I_{X,Y}(1,1)=1\text{ bit}.
\]

Mỗi biến riêng đều có \(I_X(1)=I_Y(1)=1\) bit. Nhưng sau khi biết \(X=1\), \(Y=1\) chắc chắn:

\[
I_{Y\mid X}(1\mid1)=-\log_21=0.
\]

Bản sao thứ hai không tạo thêm bất ngờ về cặp kết quả. Cộng hai thông tin biên thành 2 bit sẽ sai vì bỏ qua phụ thuộc.

### 7.2. Thông tin đã biết có thể làm một kết quả dễ hoặc khó dự đoán hơn

Trong một lần gieo xúc xắc công bằng, xác suất ra 6 là \(1/6\). Nếu biết kết quả chẵn, xác suất ra 6 tăng thành \(1/3\), nên tự thông tin có điều kiện giảm từ \(\log_26\) xuống \(\log_23\).

Với một thông tin khác, xác suất của một kết quả cụ thể có thể giảm và tự thông tin có điều kiện của kết quả đó tăng. Không có quy tắc rằng mọi thông báo điều kiện đều làm giảm tự thông tin của từng kết quả riêng lẻ. Những định lý giảm bất định trung bình cần dùng các đại lượng kỳ vọng tương ứng.

## 8. Nhiều bước: tổng các log xác suất có điều kiện

Với một chuỗi kết quả có xác suất dương:

\[
P(x_1,\ldots,x_n)
=P(x_1)\prod_{i=2}^{n}P(x_i\mid x_1,\ldots,x_{i-1}).
\]

Do đó:

\[
\boxed{
I(x_1,\ldots,x_n)
=-\log_2P(x_1)
-\sum_{i=2}^{n}\log_2P(x_i\mid x_1,\ldots,x_{i-1}).
}
\]

Mỗi số hạng đo độ bất ngờ của kết quả tiếp theo theo thông tin đã có về tiền tố.

Nếu các lượt độc lập cùng phân phối, công thức rút gọn thành:

\[
I(x_1,\ldots,x_n)=\sum_{i=1}^{n}-\log_2p(x_i).
\]

Trong mô hình dự đoán chuỗi, tổng âm log xác suất có điều kiện thường được dùng để đánh giá mức mô hình gán khả năng cho chuỗi quan sát. Cơ sở log quyết định tổng được đo bằng bit hay nat.

Không thay các xác suất có điều kiện bằng xác suất biên chỉ vì dữ liệu được lưu dưới dạng một danh sách. Phụ thuộc theo thời gian hoặc ngữ cảnh có thể là phần quan trọng của mô hình.

## 9. Gộp đầu ra làm mất độ cụ thể của thông báo

Giả sử \(Y=g(X)\) là một hàm xác định của biến rời rạc \(X\). Khi quan sát \(X=x\), ta biết \(Y=g(x)\). Xác suất của đầu ra gộp là:

\[
P(Y=g(x))
=\sum_{u:g(u)=g(x)}P(X=u).
\]

Tổng chứa số hạng \(P(X=x)\), nên:

\[
P(Y=g(x))\ge P(X=x).
\]

Vì âm logarit giảm theo xác suất:

\[
\boxed{I_Y(g(x))\le I_X(x),}
\]

với \(p_X(x)>0\).

Ví dụ, biết chính xác mặt xúc xắc mang \(\log_26\) bit. Chỉ biết tính chẵn lẻ mang 1 bit. Phép gộp sáu mặt thành hai nhãn đã bỏ thông tin về mặt cụ thể.

Điều này không có nghĩa một nhãn phân loại ít bit hơn là ít hữu ích hơn cho mọi mục tiêu. Nếu chương trình chỉ cần biết chẵn hay lẻ, thông báo 1 bit có thể chứa đúng điều nó cần.

Độ cụ thể xác suất và mức hữu dụng với một tác vụ là hai câu hỏi khác nhau.

## 10. Kết nối với độ dài mã nhị phân

Nếu một kết quả có xác suất \(p\), số:

\[
\ell_{\mathrm{ideal}}=-\log_2p
\]

có thể được xem là độ dài mã lý tưởng theo mô hình. Kết quả thường gặp có thể được gán mã ngắn; kết quả hiếm được gán mã dài.

### 10.1. Ví dụ các xác suất là lũy thừa của 1/2

Cho một nguồn gồm bốn ký hiệu:

| Ký hiệu | Xác suất | Tự thông tin | Một mã tiền tố |
|---|---:|---:|---|
| A | 1/2 | 1 bit | `0` |
| B | 1/4 | 2 bit | `10` |
| C | 1/8 | 3 bit | `110` |
| D | 1/8 | 3 bit | `111` |

Không mã nào là tiền tố của một mã khác, nên có thể đọc nối các mã mà vẫn tách được ký hiệu.

Trong ví dụ, độ dài mỗi mã đúng bằng tự thông tin. Độ dài trung bình là:

\[
\frac12\times1+\frac14\times2
+\frac18\times3+\frac18\times3
=1{,}75\text{ bit mỗi ký hiệu}.
\]

Mã cố định cho bốn ký hiệu cần 2 bit mỗi ký hiệu. Việc tận dụng phân phối cho phép giảm độ dài trung bình trong ví dụ này.

### 10.2. Tự thông tin có thể không nguyên

Một mã nhị phân cụ thể cho một ký hiệu có độ dài nguyên. Nhưng \(-\log_2p\) thường không nguyên, chẳng hạn \(\log_26\) cho mặt xúc xắc.

Vì vậy tự thông tin không phải lời khẳng định rằng có thể lưu riêng từng kết quả bằng đúng một số bit phân số trong một chuỗi bit hữu hạn. Các kết quả về mã hóa quan tâm tới độ dài trung bình, mã khối hoặc những cơ chế phân bổ bit qua nhiều ký hiệu.

Một thông báo có tự thông tin lớn hơn 1 bit vẫn có thể được biểu diễn bằng một nhãn Boolean trong một cấu trúc dữ liệu. Độ dài biểu diễn của một nhãn trong chương trình và độ dài mã tối ưu theo một nguồn xác suất không phải cùng một đại lượng.

## 11. Tự thông tin của một kết quả và entropy của nguồn

Tự thông tin \(I_X(x)\) gắn với một kết quả cụ thể. Trước khi quan sát, \(I_X(X)\) là biến ngẫu nhiên phụ thuộc kết quả sắp xuất hiện.

Trung bình của nó là entropy Shannon:

\[
\boxed{
H(X)=\mathbb E[I_X(X)]
=-\sum_{x:p_X(x)>0}p_X(x)\log_2p_X(x).
}
\]

Không cộng các tự thông tin mà bỏ trọng số xác suất. Một kết quả rất hiếm có tự thông tin lớn nhưng chỉ đóng góp với xác suất nhỏ vào trung bình.

Trong ví dụ mã bốn ký hiệu, entropy bằng 1,75 bit. Mỗi ký hiệu riêng có thể mang 1, 2 hoặc 3 bit theo tự thông tin, còn nguồn có giá trị trung bình 1,75 bit.

Với đồng xu lệch \(P(N)=0{,}9\), \(P(S)=0{,}1\):

\[
H(X)
=-0{,}9\log_2(0{,}9)-0{,}1\log_2(0{,}1)
\approx0{,}4690\text{ bit}.
\]

Kết quả hiếm sấp có tự thông tin khoảng 3,32 bit, nhưng entropy của cả nguồn chỉ khoảng 0,469 bit. Một lần bất ngờ và bất định trung bình cần được phân biệt.

## 12. Kết quả xác suất bằng 0 và sai khác mô hình

Về quy ước mở rộng:

\[
I(p=0)=+\infty.
\]

Ý nghĩa là mô hình không dành khối xác suất cho kết quả đó. Không được tính logarit của 0 như một số thực hữu hạn.

Trong mô hình rời rạc, nếu một kết quả được quan sát mà mô hình gán xác suất 0, cần kiểm tra mô hình, miền giá trị hoặc cách ước lượng xác suất.

### 12.1. Không quan sát trong mẫu không chứng minh xác suất thật bằng 0

Nếu một nhãn chưa xuất hiện trong dữ liệu huấn luyện, tần suất thực nghiệm có thể gán xác suất 0 cho nó. Điều đó không chứng minh nguồn thật không bao giờ tạo nhãn ấy.

Khi gặp nhãn đó ở dữ liệu mới, độ bất ngờ vô hạn là hệ quả của mô hình thực nghiệm có xác suất 0. Nó không phải một phép đo khách quan khẳng định sự kiện thật đã vi phạm xác suất.

Có thể dùng một mô hình xác suất khác hoặc kỹ thuật làm trơn có căn cứ để dành xác suất cho những kết quả chưa gặp. Nhưng việc cộng một lượng nhỏ hoặc chặn dưới xác suất làm thay đổi mô hình; cần giữ chuẩn hóa và ghi rõ quy tắc, không chỉ tránh vô hạn bằng một hằng số tùy ý rồi coi mọi giá trị vẫn có ý nghĩa cũ.

### 12.2. Một kết quả chắc chắn vẫn có thể quan trọng

Nếu biết chắc một thao tác sẽ xóa một mục dữ liệu, thông báo thao tác đó xảy ra có thể có tự thông tin 0 theo mô hình. Nó vẫn có thể rất quan trọng với người dùng.

Tự thông tin đo bất ngờ của kết quả, không đo mức thiệt hại, giá trị kinh tế hoặc ý nghĩa của nội dung.

## 13. Không thay xác suất bằng mật độ trong mô hình liên tục

Nếu \(T\) có mật độ liên tục, mọi giá trị điểm cố định có:

\[
P(T=t)=0.
\]

Áp dụng trực tiếp \(-\log_2P(T=t)\) cho từng điểm sẽ cho vô hạn và không phải công cụ hữu ích để so sánh các số đo liên tục chính xác theo cách của biến rời rạc.

Một câu hỏi có nghĩa hơn là xác suất của một khoảng đo:

\[
P(t\le T<t+\Delta)
=\int_t^{t+\Delta}f_T(u)\,du.
\]

Tự thông tin của biến cố khoảng đó là:

\[
-\log_2P(t\le T<t+\Delta).
\]

Nếu mật độ liên tục tại \(t\) và khoảng đủ hẹp:

\[
P(t\le T<t+\Delta)\approx f_T(t)\Delta.
\]

Độ phân giải \(\Delta\) là một phần của biến cố được đo. Khoảng hẹp hơn thường ít xác suất hơn và mang tự thông tin lớn hơn.

Biểu thức \(-\log f_T(t)\) có thể xuất hiện trong các bài toán mật độ, nhưng không phải tự thông tin của xác suất điểm theo định nghĩa rời rạc. Mật độ có thể lớn hơn 1, biểu thức âm log mật độ có thể âm và giá trị phụ thuộc đơn vị đo.

Khi đổi giây sang mili giây, mật độ đổi theo hệ số thang đo. Xác suất của cùng một khoảng thời gian thực tế vẫn giữ nguyên nếu đổi cả cận và độ rộng khoảng đúng cách.

## 14. Ví dụ đánh giá một chuỗi thành công và lỗi

Giả sử các yêu cầu độc lập, mỗi yêu cầu lỗi với xác suất \(q=0{,}01\), thành công với xác suất \(1-q=0{,}99\).

Tự thông tin của một lỗi tại một yêu cầu được chỉ định trước:

\[
I(\text{lỗi})=-\log_2(0{,}01)\approx6{,}6439\text{ bit}.
\]

Tự thông tin của một thành công:

\[
I(\text{thành công})=-\log_2(0{,}99)\approx0{,}0145\text{ bit}.
\]

Một chuỗi cụ thể gồm \(n\) yêu cầu, có đúng \(k\) vị trí lỗi đã chỉ rõ, có xác suất:

\[
q^k(1-q)^{n-k}.
\]

Tự thông tin của chuỗi đó là:

\[
\boxed{I=k(-\log_2q)+(n-k)(-\log_2(1-q)).}
\]

### 14.1. Biết số lỗi khác biết vị trí lỗi

Nếu chỉ biết có đúng \(k\) lỗi, không biết vị trí, biến cố gồm \(\binom nk\) chuỗi. Theo mô hình độc lập cùng xác suất:

\[
P(K=k)=\binom nkq^k(1-q)^{n-k}.
\]

Do đó thông tin của số đếm là:

\[
I(K=k)
=-\log_2\binom nk
-k\log_2q-(n-k)\log_2(1-q).
\]

Nó không vượt thông tin của một chuỗi cụ thể có cùng số lỗi. Phần chênh lệch thể hiện độ cụ thể về vị trí đã bị bỏ đi.

### 14.2. Lỗi hiếm ở một lượt có thể phổ biến trong nhiều lượt

Với 100 yêu cầu:

\[
P(\text{ít nhất một lỗi})
=1-(0{,}99)^{100}
\approx0{,}634.
\]

Thông báo “có ít nhất một lỗi trong 100 lượt” không có xác suất 1%. Không được gán cho nó tự thông tin của một lỗi ở một lượt cố định.

Nếu các yêu cầu có phụ thuộc chung do cùng một sự cố, công thức tích cũng phải được thay bằng mô hình phù hợp. Số lượng lượt và cấu trúc phụ thuộc đều ảnh hưởng độ hiếm của thông báo.

## 15. Tính trong miền log để tránh tích quá nhỏ

Một chuỗi dài có thể có xác suất là tích của nhiều số nhỏ. Trong số học dấu phẩy động, tích có thể bị làm tròn xuống 0 dù xác suất toán học vẫn dương.

Thay vì tính tích rồi mới lấy log, có thể tính tổng âm log từng thừa số:

\[
-\log_2\left(\prod_i p_i\right)
=\sum_i-\log_2p_i.
\]

Ví dụ minh họa Python:

```python
import math


def self_information_bits(probability):
    if not math.isfinite(probability) or not 0 <= probability <= 1:
        raise ValueError("Xác suất phải là số hữu hạn trong [0, 1]")
    if probability == 0:
        return math.inf
    return -math.log2(probability)


def sequence_information_bits(probabilities):
    # Các giá trị phải là những thừa số xác suất của cùng mô hình chung:
    # xác suất có điều kiện theo chuỗi, hoặc xác suất riêng khi độc lập.
    return math.fsum(self_information_bits(p) for p in probabilities)


print(self_information_bits(0.125))
# 3.0

print(sequence_information_bits([0.5, 0.25, 0.125]))
# 6.0
```

Hàm tổng không tự xác minh các thừa số có tạo đúng xác suất chung hay không. Trách nhiệm mô hình hóa vẫn nằm ở cách xây chúng.

Nếu đã có log xác suất từ một thuật toán, có thể đổi cơ số trực tiếp thay vì lấy hàm mũ để khôi phục xác suất rồi lại lấy log.

Với một xác suất lỗi \(q\) rất nhỏ, tính \(\ln(1-q)\) có thể dùng dạng `log1p(-q)` trong triển khai số để giảm mất chính xác khi trừ gần 1. Kỹ thuật số không thay đổi định nghĩa tự thông tin; nó giúp tính cùng đại lượng ổn định hơn.

## 16. Độ bất ngờ không tự là một kết luận về bất thường hay ý nghĩa

Một kết quả ít xác suất có tự thông tin cao theo mô hình. Để dùng nó trong một quy tắc phát hiện, còn phải xác định:

- Mô hình có khớp phạm vi dữ liệu không?
- Kết quả đang xét là một điểm, một khoảng hay một tập kết quả?
- Đã xét bao nhiêu cơ hội để gặp một kết quả hiếm?
- Mức tự thông tin cao có liên quan điều cần phát hiện không?

Trong một nguồn đều trên một triệu nhãn, mỗi nhãn riêng đều hiếm và đều có cùng tự thông tin \(\log_2(10^6)\). Quan sát một nhãn bất kỳ không tự chứng minh hệ thống có sự cố: một trong các nhãn bắt buộc phải xuất hiện.

Tương tự, một thông báo rất bất ngờ nhưng độc lập với một đại lượng mục tiêu có thể không giúp suy luận về đại lượng đó. Tự thông tin của thông báo khác với lượng thông tin nó cung cấp về một đối tượng khác; quan hệ thứ hai cần phân phối chung và các khái niệm bổ sung.

Khi một mô hình liên tục gán xác suất quá thấp cho nhiều kết quả thực tế, có thể chính mô hình đã sai phạm vi hoặc cần được cập nhật, thay vì mọi kết quả đều là một ngoại lệ có ý nghĩa riêng.

## 17. Quy trình sử dụng tự thông tin

1. Xác định đúng kết quả hoặc biến cố cần mô tả.
2. Chọn phân phối xác suất và thông tin điều kiện đang được dùng.
3. Tính xác suất của đúng tập kết quả, gộp những khả năng thay thế trước khi lấy log.
4. Chọn cơ số và ghi đơn vị rõ ràng.
5. Với chuỗi, dùng quy tắc chuỗi; chỉ rút gọn thành xác suất biên khi có độc lập phù hợp.
6. Xử lý riêng xác suất 0, 1 và phân biệt xác suất với mật độ.
7. Nếu tính số trên chuỗi dài, làm việc trong miền log khi có thể.
8. Diễn giải kết quả là bất ngờ theo mô hình, không tự đổi thành giá trị nội dung hoặc kết luận về nguyên nhân.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Kết quả càng có xác suất cao càng nhiều tự thông tin | Công thức âm log cho kết quả hiếm nhiều bất ngờ hơn |
| Có hai nhãn thì mỗi nhãn luôn mang 1 bit | Chỉ đúng khi mỗi nhãn có xác suất 1/2 |
| Tự thông tin luôn là số nguyên | Nó là một đại lượng logarit và có thể là số thực |
| Cộng tự thông tin biên của mọi kết quả trong chuỗi | Giữ xác suất có điều kiện nếu các kết quả phụ thuộc |
| Cộng thông tin của các trường hợp rời nhau để tính thông tin của hợp | Cộng xác suất trước, rồi lấy âm log |
| Một ký tự hiếm trong mẫu có xác suất thật bằng 0 nếu chưa xuất hiện | Tần suất mẫu không chứng minh biến cố không thể xảy ra |
| Thay xác suất bằng mật độ mà giữ nguyên diễn giải | Mật độ khác xác suất điểm và phụ thuộc đơn vị |
| Tự thông tin cao nghĩa là nội dung có ích hoặc tác động lớn | Nó chỉ đo độ hiếm theo mô hình đang dùng |
| Một lỗi hiếm ở một lượt vẫn hiếm tương tự trong hàng triệu lượt | Phải tính biến cố qua toàn bộ số cơ hội được xét |
| Entropy là tự thông tin của kết quả đang quan sát | Entropy là kỳ vọng có trọng số của tự thông tin trước khi biết kết quả |

## 19. Bài tập tự kiểm tra

### Bài 1: xác suất lũy thừa của 1/2

Một kết quả có xác suất \(1/32\). Tự thông tin tính bằng bit là bao nhiêu? Nếu xác suất giảm còn \(1/64\), thay đổi ra sao?

**Gợi ý lời giải:** Từ 5 bit lên 6 bit. Giảm xác suất một nửa làm thông tin tăng một bit.

### Bài 2: hợp khác chuỗi đồng thời

Hai biến cố rời nhau có xác suất \(1/8\) mỗi biến cố. Tự thông tin của hợp bằng bao nhiêu? Có bằng tổng hai tự thông tin riêng không?

**Gợi ý lời giải:** Hợp có xác suất \(1/4\), nên thông tin bằng 2 bit. Tổng thông tin riêng bằng 6 bit, không phải thông tin của hợp.

### Bài 3: độc lập

Hai kết quả độc lập có xác suất lần lượt \(1/4\) và \(1/16\). Tính tự thông tin của cặp kết quả.

**Gợi ý lời giải:** Xác suất chung bằng \(1/64\), thông tin bằng 6 bit, đúng bằng \(2+4\).

### Bài 4: phụ thuộc hoàn toàn

Một bit công bằng được sao chép thành hai bit giống nhau. Tự thông tin của cặp \((0,0)\) bằng 1 hay 2 bit?

**Gợi ý lời giải:** Bằng 1 bit, vì xác suất cặp bằng \(1/2\). Bit thứ hai có tự thông tin có điều kiện bằng 0 sau khi biết bit thứ nhất.

### Bài 5: thông báo cụ thể và thông báo gộp

Gieo xúc xắc công bằng. So sánh thông tin của “ra 2” với “ra số nguyên tố”.

**Gợi ý lời giải:** “Ra 2” có thông tin \(\log_26\) bit. “Ra số nguyên tố” gồm \(\{2,3,5\}\), xác suất \(1/2\), nên có thông tin 1 bit.

### Bài 6: kiểm tra ngữ nghĩa

Một sự kiện chắc chắn theo mô hình có ảnh hưởng vận hành rất lớn. Tự thông tin bằng 0 có nghĩa sự kiện không quan trọng không?

**Gợi ý lời giải:** Không. Giá trị 0 chỉ nói không có bất ngờ về việc nó xảy ra theo mô hình, không đo hậu quả hoặc giá trị thực tế.

## 20. Những điều cần nắm vững

Tự thông tin của một kết quả rời rạc có xác suất dương là \(-\log_b p\). Cơ số 2 cho đơn vị bit; xác suất càng nhỏ thì bất ngờ càng lớn. Logarit biến phép nhân xác suất thành phép cộng thông tin.

Muốn áp dụng đúng, phải xác định kết quả, phân phối và điều kiện đã biết. Các khả năng thay thế được gộp ở mức xác suất, còn chuỗi kết quả dùng xác suất có điều kiện. Độ bất ngờ luôn là một kết luận theo mô hình, khác với ý nghĩa nội dung, độ dài lưu trữ cụ thể và mức hữu dụng đối với một tác vụ.
