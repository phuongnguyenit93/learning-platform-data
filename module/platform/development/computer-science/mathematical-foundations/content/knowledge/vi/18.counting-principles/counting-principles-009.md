# Phân phối đồ vật phân biệt vào hộp phân biệt

## 1. Bài toán phân phối mô hình hóa điều gì?

Trong khoa học máy tính, nhiều bài toán có thể được diễn đạt bằng việc đưa các đối tượng vào những nơi nhận:

- Gán từng tác vụ có mã riêng cho một máy chủ có tên riêng.
- Chia các bản ghi có khóa khác nhau vào các phân vùng được đánh số.
- Gán từng biến cho một trong các giá trị được phép.
- Phân công các nhân viên cụ thể vào những nhóm có tên.

Đồ vật và hộp ở đây đều **phân biệt**. Nếu đổi chỗ hai đồ vật giữa hai hộp, ta thường nhận được một phương án khác. Nếu giữ đồ vật nhưng đổi nhãn hai hộp, ta cũng thường nhận được một phương án khác.

Bài học thuộc chương **Nguyên lý đếm**, xây dựng các công thức từ quy tắc nhân, tổ hợp, bao hàm–loại trừ và cách biểu diễn bằng hàm. Mục tiêu là xác định đúng không gian phương án trước khi chọn công thức, đồng thời thấy được ý nghĩa của các số đếm trong phân tích thuật toán và mô hình hóa dữ liệu.

### Phạm vi của mô hình

Giả sử có tập đồ vật

\[
D=\{d_1,d_2,\ldots,d_n\}
\]

và tập hộp

\[
H=\{h_1,h_2,\ldots,h_m\}.
\]

Mỗi đồ vật được đưa vào **đúng một hộp**. Một đồ vật không được sao chép sang nhiều hộp và cũng không được bỏ ngoài hệ thống. Nếu đề cho phép các hành vi đó, cần điều chỉnh mô hình.

Bên trong mỗi hộp, **không xét thứ tự** các đồ vật. Chẳng hạn, hộp chứa tập \(\{d_1,d_3\}\) không khác hộp chứa \(\{d_3,d_1\}\). Nếu phải đếm cả thứ tự trong hộp, công thức của bài này không còn áp dụng trực tiếp.

## 2. Mỗi cách phân phối là một hàm

Một phương án phân phối được biểu diễn bằng hàm

\[
f:D\longrightarrow H,
\]

trong đó \(f(d_i)=h_j\) có nghĩa là đồ vật \(d_i\) nằm trong hộp \(h_j\).

Cũng có thể ghi phương án thành bộ

\[
(f(d_1),f(d_2),\ldots,f(d_n)).
\]

Ví dụ, với ba đồ vật \(a,b,c\) và hai hộp \(X,Y\), bộ \((X,Y,X)\) cho biết \(a,c\) ở \(X\), còn \(b\) ở \(Y\). Bộ \((Y,X,X)\) là một phương án khác mặc dù cả hai đều có một hộp chứa hai đồ vật và một hộp chứa một đồ vật.

Các điều kiện thường gặp có ý nghĩa hàm như sau:

| Điều kiện phân phối | Điều kiện trên hàm |
|---|---|
| Hộp có thể rỗng, không giới hạn sức chứa | Hàm bất kỳ từ \(D\) đến \(H\) |
| Mỗi hộp có nhiều nhất một đồ vật | Hàm đơn ánh |
| Mỗi hộp có ít nhất một đồ vật | Hàm toàn ánh |
| Mỗi hộp có đúng một đồ vật | Hàm song ánh |

Cách nhìn này giúp chuyển một câu chuyện thực tế thành đối tượng toán học có định nghĩa rõ ràng.

## 3. Không giới hạn số đồ vật trong mỗi hộp

### 3.1. Công thức \(m^n\)

Nếu hộp có thể rỗng và có thể nhận bất kỳ số đồ vật nào, mỗi đồ vật có \(m\) lựa chọn độc lập. Theo quy tắc nhân:

\[
\boxed{N=m^n.}
\]

Lập luận theo từng bước:

1. Chọn hộp cho \(d_1\): có \(m\) cách.
2. Với mỗi lựa chọn đó, chọn hộp cho \(d_2\): vẫn có \(m\) cách.
3. Tiếp tục cho đến \(d_n\).

Việc đã đưa nhiều đồ vật vào một hộp không làm giảm số lựa chọn của đồ vật tiếp theo vì hộp không có giới hạn sức chứa.

### 3.2. Ví dụ: gán tác vụ cho máy chủ

Có năm tác vụ phân biệt và ba máy chủ được đánh số. Không yêu cầu máy chủ nào cũng phải nhận việc và chưa xét tải tối đa. Số cách gán là

\[
3^5=243.
\]

Phương án đưa cả năm tác vụ vào máy chủ 1 vẫn hợp lệ. Không cần nhân thêm \(5!\), vì mỗi tác vụ đã được định danh và đã được quyết định đích đến trong phép đếm.

### 3.3. Khi mỗi đồ vật có tập hộp được phép riêng

Nếu đồ vật \(d_i\) chỉ được đưa vào một tập \(A_i\subseteq H\), và không có ràng buộc liên kết giữa các đồ vật, thì

\[
\boxed{N=\prod_{i=1}^{n}|A_i|.}
\]

Ví dụ, ba tác vụ có lần lượt 2, 3 và 2 máy chủ tương thích. Khi không giới hạn tải, có \(2\cdot3\cdot2=12\) cách gán.

Điều kiện về sự độc lập rất quan trọng: nếu mỗi máy chỉ nhận tối đa một tác vụ, lựa chọn cho tác vụ trước có thể làm thay đổi lựa chọn cho tác vụ sau. Khi đó không thể lấy ngay tích kích thước các tập \(A_i\).

## 4. Mỗi hộp có nhiều nhất một đồ vật

Khi một hộp đã nhận đồ vật, hộp đó không còn được dùng cho đồ vật tiếp theo. Nếu \(n\le m\), số lựa chọn lần lượt là

\[
m,\ m-1,\ \ldots,\ m-n+1.
\]

Do đó:

\[
\boxed{N=m(m-1)\cdots(m-n+1)=\frac{m!}{(m-n)!}.}
\]

Một cách chứng minh khác là chọn \(n\) hộp sẽ được sử dụng rồi ghép \(n\) đồ vật với \(n\) hộp đó:

\[
\binom{m}{n}n!=\frac{m!}{(m-n)!}.
\]

Nếu \(n>m\), không thể thực hiện vì nguyên lý Dirichlet: ít nhất một hộp phải chứa từ hai đồ vật trở lên. Số cách lúc này bằng 0.

**Ví dụ.** Đặt ba tệp phân biệt vào năm vị trí lưu trữ phân biệt, mỗi vị trí nhận nhiều nhất một tệp:

\[
5\cdot4\cdot3=60.
\]

Riêng khi \(n=m\), yêu cầu mỗi hộp có nhiều nhất một đồ vật buộc mỗi hộp có đúng một đồ vật. Số cách là \(n!\).

## 5. Biết chính xác số đồ vật trong từng hộp

Giả sử hộp \(h_j\) phải nhận đúng \(n_j\) đồ vật, với

\[
n_j\ge0,\qquad n_1+n_2+\cdots+n_m=n.
\]

Ta chọn đồ vật cho hộp 1, rồi hộp 2 từ số đồ vật còn lại, và tiếp tục:

\[
N=\binom{n}{n_1}\binom{n-n_1}{n_2}\cdots
\binom{n-n_1-\cdots-n_{m-1}}{n_m}.
\]

Rút gọn các giai thừa cho kết quả **hệ số đa thức**:

\[
\boxed{N=\frac{n!}{n_1!n_2!\cdots n_m!}.}
\]

Có thể hiểu công thức bằng cách xếp \(n\) đồ vật thành một dãy rồi cắt thành các đoạn có độ dài \(n_1,\ldots,n_m\). Vì không xét thứ tự trong mỗi hộp, cần chia cho \(n_j!\) hoán vị nội bộ của từng đoạn.

### Ví dụ: phân tải đã định trước

Sáu tác vụ phân biệt được gán cho ba máy chủ \(A,B,C\), trong đó tải bắt buộc lần lượt là \(3,2,1\). Số cách gán:

\[
\frac{6!}{3!2!1!}=60.
\]

Con số này đã gắn tải với tên máy chủ. Nếu đề chỉ nói “có một máy nhận 3, một máy nhận 2, một máy nhận 1”, ta còn phải chọn máy nào ứng với tải nào. Ba tải khác nhau nên có \(3!=6\) cách chọn, cho tổng cộng

\[
6\cdot60=360.
\]

Nếu các tải có giá trị lặp lại, không được luôn nhân với \(m!\). Ví dụ, tải là \(2,2,1\) trên ba hộp: chỉ có ba cách chọn hộp mang tải 1, vì việc hoán đổi hai giá trị tải 2 không tạo ra một mẫu tải mới.

### Tổng theo tất cả các mẫu tải

Mọi cách phân phối đều có duy nhất một bộ số lượng \((n_1,\ldots,n_m)\). Vì thế:

\[
\boxed{
\sum_{\substack{n_1+\cdots+n_m=n\\n_j\ge0}}
\frac{n!}{n_1!\cdots n_m!}=m^n.
}
\]

Đây cũng là khai triển đa thức của \((1+\cdots+1)^n\). Đẳng thức thể hiện hai cách đếm cùng một tập: quyết định hộp cho từng đồ vật hoặc phân loại phương án theo tải của các hộp.

## 6. Mỗi hộp phải có ít nhất một đồ vật

Đây là bài toán đếm các hàm toàn ánh từ tập \(n\) phần tử sang tập \(m\) phần tử. Nếu \(n<m\), số cách bằng 0. Với \(m\ge1\), có thể dùng nguyên lý bao hàm–loại trừ.

### 6.1. Xây dựng công thức

Bắt đầu với \(m^n\) cách phân phối không hạn chế. Gọi \(E_j\) là tập các phương án khiến hộp \(h_j\) rỗng.

- Nếu một hộp cụ thể rỗng, mỗi đồ vật chỉ còn \(m-1\) lựa chọn: có \((m-1)^n\) phương án.
- Nếu hai hộp cụ thể cùng rỗng, có \((m-2)^n\) phương án.
- Nếu một tập gồm \(k\) hộp cụ thể đều rỗng, có \((m-k)^n\) phương án.
- Có \(\binom{m}{k}\) cách chọn tập \(k\) hộp đó.

Sau khi trừ các trường hợp có một hộp rỗng, những trường hợp có nhiều hộp rỗng bị trừ nhiều lần. Bao hàm–loại trừ điều chỉnh chính xác sự đếm lặp này:

\[
\boxed{
N_{\mathrm{không\ rỗng}}(n,m)=
\sum_{k=0}^{m}(-1)^k\binom{m}{k}(m-k)^n.
}
\]

### 6.2. Ví dụ: cả ba máy chủ đều có việc

Phân năm tác vụ phân biệt cho ba máy chủ, yêu cầu máy nào cũng nhận ít nhất một tác vụ:

\[
\begin{aligned}
N
&=3^5-\binom31 2^5+\binom32 1^5-\binom33 0^5\\
&=243-96+3\\
&=150.
\end{aligned}
\]

Không thể chỉ tính \(3^5-3\cdot2^5=147\): phương án dồn toàn bộ tác vụ vào một máy có hai máy rỗng, nên đã bị trừ hai lần và cần được cộng lại một lần.

### 6.3. Vì sao không “phát trước mỗi hộp một đồ vật” rồi tính tiếp?

Một cách làm dễ gây đếm lặp là chọn trước một đồ vật đại diện cho mỗi hộp, sau đó phân các đồ vật còn lại tùy ý. Cùng một phân phối cuối có thể được tạo ra bằng nhiều cách chọn đại diện. Số cách chọn đại diện của phương án có tải \((n_1,\ldots,n_m)\) là \(n_1\cdots n_m\), phụ thuộc vào phương án.

Vì hệ số đếm lặp không cố định, không có một số chung đơn giản để chia lại. Bao hàm–loại trừ hoặc phương pháp chia nhóm ở phần tiếp theo tránh được vấn đề này.

## 7. Đúng \(r\) hộp không rỗng

Giả sử có \(m\) hộp nhưng chỉ đúng \(r\) hộp được dùng, với \(1\le r\le\min(n,m)\).

1. Chọn \(r\) hộp sẽ dùng: \(\binom mr\) cách.
2. Phân \(n\) đồ vật vào \(r\) hộp đó sao cho không hộp nào rỗng.

Vì vậy:

\[
\boxed{
N_r=\binom mr
\sum_{k=0}^{r}(-1)^k\binom rk(r-k)^n.
}
\]

Một biểu diễn tương đương dùng **số Stirling loại hai** \(S(n,r)\), là số cách chia tập \(n\) phần tử phân biệt thành \(r\) nhóm không rỗng, chưa gắn nhãn nhóm:

\[
\boxed{N_r=\binom mr\,r!\,S(n,r).}
\]

Hai bước gắn nhãn có ý nghĩa rõ ràng: chọn các hộp được dùng rồi ghép \(r\) nhóm với \(r\) hộp bằng \(r!\) song ánh. Do đó:

\[
N_{\mathrm{không\ rỗng}}(n,m)=m!S(n,m).
\]

**Ví dụ.** Phân bốn đồ vật vào ba hộp, yêu cầu đúng hai hộp không rỗng:

\[
N_2=\binom32(2^4-2\cdot1^4)=3\cdot14=42.
\]

Có thể kiểm tra toàn bộ \(3^4=81\) phương án bằng cách chia theo số hộp được dùng:

| Số hộp không rỗng | Số phương án |
|---|---:|
| 1 | \(3\) |
| 2 | \(42\) |
| 3 | \(3^4-3\cdot2^4+3=36\) |
| Tổng | \(81\) |

## 8. Khi mỗi hộp có giới hạn sức chứa

Nếu hộp \(h_j\) phải chứa từ \(\ell_j\) đến \(u_j\) đồ vật, ta xét những bộ tải thỏa mãn

\[
n_1+\cdots+n_m=n,\qquad \ell_j\le n_j\le u_j.
\]

Mỗi bộ tải đóng góp một hệ số đa thức. Vì các bộ tải loại trừ nhau:

\[
\boxed{
N=
\sum_{\substack{n_1+\cdots+n_m=n\\\ell_j\le n_j\le u_j}}
\frac{n!}{n_1!\cdots n_m!}.
}
\]

Nếu \(n<\sum_j\ell_j\) hoặc \(n>\sum_j u_j\), số cách bằng 0. Các điều kiện này áp dụng khi mọi đồ vật đều được phép vào mọi hộp và \(0\le\ell_j\le u_j\).

### Ví dụ: ba hộp, mỗi hộp chứa tối đa hai đồ vật

Phân bốn đồ vật vào ba hộp phân biệt, cho phép hộp rỗng và giới hạn sức chứa là 2. Các dạng tải có thể là:

| Dạng tải | Số cách gắn tải cho ba hộp | Số phân phối cho mỗi bộ tải | Đóng góp |
|---|---:|---:|---:|
| \((2,2,0)\) | \(3\) | \(4!/(2!2!0!)=6\) | \(18\) |
| \((2,1,1)\) | \(3\) | \(4!/(2!1!1!)=12\) | \(36\) |

Tổng số cách là \(18+36=54\). Quy ước \(0!=1\) xử lý tự nhiên hộp rỗng.

### Cách tính bằng quy hoạch động

Với các giới hạn riêng cho từng hộp, đặt \(F(j,t)\) là số cách phân \(t\) đồ vật phân biệt đã cho vào \(j\) hộp đầu tiên, thỏa giới hạn của các hộp đó. Điều kiện đầu là

\[
F(0,0)=1,\qquad F(0,t)=0\quad(t>0).
\]

Nếu hộp thứ \(j\) nhận \(q\) đồ vật, ta chọn chúng bằng \(\binom tq\), rồi phân những đồ vật còn lại vào \(j-1\) hộp:

\[
\boxed{
F(j,t)=\sum_{q=\ell_j}^{\min(u_j,t)}
\binom tq F(j-1,t-q).
}
\]

Kết quả cần tìm là \(F(m,n)\). Công thức dùng tính đối xứng giữa các nhãn đồ vật; nếu từng đồ vật có tập hộp được phép khác nhau, trạng thái chỉ lưu số lượng \(t\) có thể không còn đủ.

## 9. Một cách tính số toàn ánh bằng truy hồi

Đặt \(T(n,m)\) là số cách phân \(n\) đồ vật phân biệt vào \(m\) hộp phân biệt và không để hộp rỗng. Xét đồ vật cuối cùng:

- Nếu hộp chứa nó còn có đồ vật khác, bỏ đồ vật cuối vẫn để lại một phân phối toàn ánh của \(n-1\) đồ vật. Có \(T(n-1,m)\) cách phân trước và \(m\) lựa chọn hộp để thêm đồ vật cuối.
- Nếu hộp chứa nó chỉ có mình nó, có \(m\) cách chọn hộp đó và \(T(n-1,m-1)\) cách phân những đồ vật còn lại vào các hộp còn lại.

Hai trường hợp không giao nhau, nên:

\[
\boxed{T(n,m)=m\bigl(T(n-1,m)+T(n-1,m-1)\bigr).}
\]

Điều kiện đầu:

\[
T(0,0)=1,\qquad T(n,0)=0\ (n>0),\qquad T(0,m)=0\ (m>0).
\]

Truy hồi cũng cho thấy \(T(n,m)=0\) khi \(m>n\). Thuật toán có thể lập bảng từ hàng \(n=0\) lên trên, dùng số nguyên lớn để tránh tràn khi giá trị tăng nhanh.

Ví dụ, \(T(3,2)=6\) và \(T(3,3)=6\), nên:

\[
T(4,3)=3\bigl(T(3,3)+T(3,2)\bigr)=36.
\]

Số phép toán số học của cách lập bảng đến \(T(n,m)\) là \(O(nm)\); bộ nhớ có thể giảm xuống \(O(m)\) khi chỉ giữ hai hàng liên tiếp. Chi phí thực tế của từng phép toán còn phụ thuộc vào số chữ số của các số nguyên đang xử lý.

## 10. Phân phối đồ vật khác với chỉ đếm các bộ tải

Một bộ tải \((n_1,\ldots,n_m)\) chỉ ghi mỗi hộp có bao nhiêu đồ vật, chưa ghi **những đồ vật nào** nằm trong hộp.

Nếu đồ vật giống nhau, mỗi bộ tải không âm có tổng \(n\) tương ứng một phân phối. Khi ấy phương pháp chia sao và vạch cho kết quả

\[
\binom{n+m-1}{m-1}\qquad(m\ge1).
\]

Nhưng với đồ vật phân biệt, bộ tải \((n_1,\ldots,n_m)\) tương ứng

\[
\frac{n!}{n_1!\cdots n_m!}
\]

phân phối khác nhau. Vì thế không được dùng công thức chia sao và vạch thay cho \(m^n\).

**Ví dụ nhỏ.** Hai đồ vật \(a,b\) vào hai hộp \(X,Y\) có bốn cách:

| \(X\) chứa | \(Y\) chứa | Bộ tải |
|---|---|---|
| \(a,b\) | Rỗng | \((2,0)\) |
| \(a\) | \(b\) | \((1,1)\) |
| \(b\) | \(a\) | \((1,1)\) |
| Rỗng | \(a,b\) | \((0,2)\) |

Chỉ có ba bộ tải, nhưng có bốn phân phối. Hai phương án mang cùng tải \((1,1)\) vẫn khác nhau.

## 11. Liên hệ với xác suất và phân tích thuật toán

Nếu mỗi đồ vật chọn độc lập và đều một trong \(m\ge1\) hộp, mỗi phân phối cụ thể có xác suất \(m^{-n}\). Vì vậy, xác suất một sự kiện bằng số phân phối thỏa sự kiện chia cho \(m^n\).

Chẳng hạn, trong mô hình phân năm tác vụ ngẫu nhiên độc lập cho ba máy chủ, xác suất cả ba máy đều nhận việc là

\[
\frac{150}{243}=\frac{50}{81}.
\]

Với một bộ tải cố định \((n_1,\ldots,n_m)\), xác suất là

\[
\Pr((n_1,\ldots,n_m))=
\frac{n!}{n_1!\cdots n_m!}\frac{1}{m^n}.
\]

Các bộ tải không đồng xác suất. Trong ví dụ hai đồ vật và hai hộp, tải \((1,1)\) có xác suất \(2/4\), còn tải \((2,0)\) có xác suất \(1/4\).

Trong lập trình, \(m^n\) cũng là kích thước không gian tìm kiếm khi thử tất cả phép gán \(n\) biến cho \(m\) giá trị. Nếu \(m=2\), số phương án là \(2^n\). Điều này giải thích vì sao duyệt mọi phép gán có thể trở nên tốn kém khi \(n\) tăng, ngay cả khi kiểm tra một phương án khá nhanh.

## 12. Các trường hợp biên cần thống nhất

- Không có đồ vật và có bất kỳ số hộp nào: có đúng một phân phối, là phân phối rỗng, nếu cho phép hộp rỗng.
- Có đồ vật nhưng không có hộp: có 0 phân phối.
- Không có đồ vật, không có hộp: có đúng một hàm rỗng. Trong công thức đếm này, quy ước \(0^0=1\) biểu diễn trường hợp đó.
- Yêu cầu mọi hộp không rỗng nhưng số đồ vật ít hơn số hộp: có 0 phân phối.
- Một hộp duy nhất: nếu không có giới hạn khác, mọi đồ vật đều phải vào hộp đó nên có đúng một phân phối.
- Đúng 0 hộp không rỗng: có một phương án khi \(n=0\), và không có phương án khi \(n>0\).

Quy ước về tập rỗng giúp các công thức truy hồi có điều kiện đầu nhất quán và tránh những ngoại lệ khó hiểu trong chương trình.

## 13. Quy trình chọn phương pháp

Trước khi tính, hãy viết rõ bốn thông tin:

1. Đồ vật và hộp có nhãn hay không?
2. Mỗi đồ vật có phải vào đúng một hộp không? Có xét thứ tự trong hộp không?
3. Hộp có thể rỗng không? Có giới hạn sức chứa hoặc số hộp được dùng không?
4. Đề cho số lượng chính xác theo từng hộp, hay chỉ cho điều kiện tổng quát?

Sau đó chọn công cụ tương ứng:

| Yêu cầu với \(n\) đồ vật, \(m\) hộp phân biệt | Phương pháp hoặc số cách |
|---|---|
| Không hạn chế, cho phép hộp rỗng | \(m^n\) |
| Tối đa một đồ vật mỗi hộp | \(m!/(m-n)!\) nếu \(n\le m\), ngược lại 0 |
| Đúng \(n_j\) đồ vật trong hộp \(j\) | \(n!/(n_1!\cdots n_m!)\) |
| Mỗi hộp không rỗng | Bao hàm–loại trừ hoặc \(m!S(n,m)\) |
| Đúng \(r\) hộp không rỗng | Chọn \(r\) hộp rồi đếm toàn ánh |
| Giới hạn số lượng riêng cho từng hộp | Tổng hệ số đa thức hoặc quy hoạch động |
| Tập hộp được phép riêng cho mỗi đồ vật, không có ràng buộc liên kết | \(\prod_i|A_i|\) |

Kiểm tra bằng một ví dụ nhỏ thường giúp phát hiện việc bỏ quên nhãn hộp, đếm lặp thứ tự trong hộp hoặc nhầm đồ vật phân biệt với đồ vật giống nhau.

## 14. Bài tập tự kiểm tra

### Bài 1 — Phân phối tự do

Có bảy tệp phân biệt và bốn thư mục có tên khác nhau. Mỗi tệp được đặt vào đúng một thư mục, cho phép thư mục rỗng. Có bao nhiêu cách?

**Lời giải.** Mỗi tệp có bốn lựa chọn độc lập:

\[
4^7=16384.
\]

### Bài 2 — Tải theo tên hộp

Có bảy tác vụ phân biệt. Máy \(A\) phải nhận 3 tác vụ, máy \(B\) nhận 2 và máy \(C\) nhận 2. Có bao nhiêu cách gán?

**Lời giải.** Tải đã gắn với từng máy:

\[
\frac{7!}{3!2!2!}=210.
\]

Không nhân thêm số hoán vị của ba máy, vì đề đã chỉ rõ máy nào nhận tải nào.

### Bài 3 — Không máy nào rảnh

Có bốn tác vụ phân biệt và hai máy phân biệt, mỗi máy phải nhận ít nhất một tác vụ. Có bao nhiêu cách?

**Lời giải.** Có \(2^4=16\) phân phối tự do. Loại hai trường hợp dồn mọi tác vụ vào một máy:

\[
16-2=14.
\]

### Bài 4 — Đúng ba hộp được dùng

Phân bốn đồ vật phân biệt vào bốn hộp phân biệt, đúng ba hộp không rỗng. Có bao nhiêu cách?

**Lời giải.** Chọn ba hộp được dùng rồi phân toàn ánh vào ba hộp đó:

\[
\binom43\left(3^4-3\cdot2^4+3\right)=4\cdot36=144.
\]

### Bài 5 — Giới hạn sức chứa

Phân năm đồ vật phân biệt vào ba hộp phân biệt, mỗi hộp chứa tối đa hai đồ vật. Có bao nhiêu cách?

**Lời giải.** Chỉ có dạng tải \((2,2,1)\). Có ba cách chọn hộp nhận một đồ vật, và với mỗi cách đó có

\[
\frac{5!}{2!2!1!}=30
\]

phân phối. Kết quả là \(3\cdot30=90\).

Nền tảng của mọi công thức trên là xác định đúng một phương án được nhận diện bởi điều gì: với đồ vật và hộp đều phân biệt, đó là đích đến của từng đồ vật. Các điều kiện về hộp rỗng, sức chứa và tải chỉ giới hạn tập hàm đang được đếm.