# Trường hợp chi phí ở lá chiếm ưu thế

Khi phân tích một thuật toán đệ quy, ta thường tách công việc thành các lời gọi con nhỏ hơn và phần công việc thực hiện tại mỗi lời gọi. Cây đệ quy cho thấy tổng thời gian không chỉ phụ thuộc chi phí ở nút gốc: số lượng lời gọi tăng dần có thể khiến các mức gần đáy và các trường hợp cơ sở quyết định độ phức tạp.

Với truy hồi chia đều:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó \(a\ge1\) là số lời gọi con, \(b>1\) là hệ số thu nhỏ kích thước và \(f(n)\) là công việc tại một nút ngoài các lời gọi con. Nếu \(f(n)\) nhỏ hơn một lũy thừa của \(n\) so với tổng công việc ở lá, tổng chi phí bị chi phối bởi các lá. Đây là trường hợp thứ nhất của định lý Master.

Bài học này giải thích vì sao số lá có dạng \(n^{\log_b a}\), cách tính công việc theo từng mức, điều kiện để chi phí ở lá chiếm ưu thế, cách chứng minh bằng cây đệ quy và phép thế, cùng các ví dụ giúp nhận diện những trường hợp không thể áp dụng kết luận này.

## 1. Mô hình truy hồi và ý nghĩa của từng thành phần

Xét truy hồi:

\[
T(n)=aT(n/b)+f(n)
\]

với điều kiện cơ sở \(T(n)=\Theta(1)\) khi \(n\le n_0\), trong đó \(n_0\) là một ngưỡng hằng số.

Các thành phần có ý nghĩa:

- \(T(n)\): tổng thời gian hoặc tổng số phép toán khi xử lý đầu vào kích thước \(n\).
- \(a\): số bài toán con được tạo ra ở mỗi lời gọi.
- \(n/b\): kích thước mỗi bài toán con trong mô hình chia đều.
- \(f(n)\): công việc tại nút hiện tại, chẳng hạn chia dữ liệu, tạo chỉ số, kiểm tra hoặc kết hợp kết quả.
- \(T(n/b)\): chi phí giải một bài toán con.

Phải phân biệt \(f(n)\) với \(T(n)\). \(f(n)\) chỉ là phần việc tại một nút; \(T(n)\) bao gồm toàn bộ cây lời gọi bên dưới nút đó.

### 1.1. Vì sao phải xét điều kiện cơ sở?

Quá trình đệ quy dừng khi kích thước bài toán đủ nhỏ. Nếu mỗi lá có chi phí \(\Theta(1)\), tổng chi phí ở lá tỷ lệ với số lá. Nếu chi phí tại mỗi lá không hằng số, phải nhân số lá với chi phí cơ sở tương ứng.

Ví dụ, nếu một lời gọi dừng khi \(n\le n_0\), việc sắp xếp trực tiếp một đoạn có tối đa \(n_0\) phần tử tốn thời gian hằng số vì \(n_0\) cố định. Do đó, mô hình \(T(n)=\Theta(1)\) tại lá là hợp lý.

## 2. Hình dạng cây đệ quy

Ở mức 0, cây chỉ có lời gọi gốc kích thước \(n\).

Ở mức 1, có \(a\) lời gọi con, mỗi lời gọi xử lý kích thước \(n/b\).

Ở mức 2, có \(a^2\) lời gọi, mỗi lời gọi xử lý kích thước \(n/b^2\).

Tiếp tục như vậy, ở mức \(i\):

\[
\boxed{\text{số nút}=a^i,\qquad
\text{kích thước mỗi nút}=\frac{n}{b^i}.}
\]

Đây là hệ quả của hai quy tắc: mỗi nút sinh \(a\) nút con và kích thước mỗi bài toán con giảm đi \(b\) lần.

### 2.1. Chiều cao cây

Giả sử \(n=b^h\) để các mức có kích thước nguyên và cây cân bằng. Sau \(h\) lần chia:

\[
\frac{n}{b^h}=1.
\]

Suy ra:

\[
h=\log_b n.
\]

Nếu điều kiện cơ sở là \(n\le n_0\), chiều cao chính xác có thể lệch một hằng số:

\[
h=\left\lceil\log_b\frac{n}{n_0}\right\rceil.
\]

Vì \(n_0\) là hằng số, chiều cao vẫn là \(\Theta(\log n)\).

### 2.2. Số lá

Nếu mỗi nút không phải lá sinh đúng \(a\) nút con và cây có chiều cao \(h\), số lá là:

\[
L=a^h.
\]

Thay \(h=\log_b n\):

\[
L=a^{\log_b n}.
\]

Dùng đồng nhất thức \(x^{\log_y z}=z^{\log_y x}\), ta được:

\[
\boxed{L=n^{\log_b a}.}
\]

Đặt:

\[
p=\log_b a.
\]

Khi đó số lá là \(\Theta(n^p)\). Nếu mỗi lá có chi phí \(\Theta(1)\), tổng chi phí ở lá cũng là:

\[
\boxed{W_{\mathrm{leaf}}(n)=\Theta(n^p).}
\]

Đại lượng \(n^p\) là mốc quan trọng để so sánh với công việc \(f(n)\) tại các nút trong.

## 3. Công việc tại một mức

Ở mức \(i\), có \(a^i\) nút. Mỗi nút xử lý bài toán kích thước \(n/b^i\), nên công việc tại một nút là \(f(n/b^i)\).

Tổng công việc của mức \(i\):

\[
\boxed{W_i(n)=a^i f(n/b^i).}
\]

Tổng thời gian của thuật toán gồm công việc ở tất cả các nút trong và các lá:

\[
T(n)=\sum_{i=0}^{h-1}a^i f(n/b^i)+W_{\mathrm{leaf}}(n).
\]

Trong mô hình mỗi lá có chi phí hằng số:

\[
T(n)=\sum_{i=0}^{h-1}a^i f(n/b^i)+\Theta(a^h).
\]

Muốn biết lá có chi phối hay không, ta cần so sánh tổng các \(W_i\) với \(a^h\), chứ không chỉ so sánh \(f(n)\) ở nút gốc với chi phí của một lá.

## 4. Điều kiện để chi phí ở lá chiếm ưu thế

Đặt:

\[
p=\log_b a.
\]

Trường hợp lá chiếm ưu thế xảy ra khi có một hằng số \(\varepsilon>0\) sao cho:

\[
\boxed{f(n)=O(n^{p-\varepsilon}).}
\]

Nói cách khác, công việc tại mỗi nút tăng chậm hơn \(n^p\) ít nhất một lũy thừa đa thức.

Khi đó:

\[
\boxed{T(n)=\Theta(n^p)=\Theta(n^{\log_b a}).}
\]

Kết quả này giả định:

- \(a\ge1\) và \(b>1\) là các hằng số.
- Các bài toán con có kích thước xấp xỉ \(n/b\).
- Có \(a\) lời gọi con ở mỗi nút trong.
- Chi phí tại nút là không âm và được chặn như điều kiện trên.
- Chi phí mỗi lá là \(\Theta(1)\).

### 4.1. Trực giác về cấp số nhân

Giả sử:

\[
f(n)=O(n^d),\qquad d=p-\varepsilon.
\]

Chi phí ở mức \(i\) bị chặn bởi:

\[
\begin{aligned}
W_i(n)
&=a^i O((n/b^i)^d)\\
&=O(n^d(a/b^d)^i).
\end{aligned}
\]

Vì \(p=\log_b a\), ta có \(a=b^p\). Do đó:

\[
\frac{a}{b^d}
=b^{p-d}
=b^\varepsilon>1.
\]

Chi phí các mức tăng theo cấp số nhân khi tiến về phía đáy. Các mức gần lá có tổng công việc lớn nhất, và tổng của chúng cùng bậc với chi phí ở lá.

### 4.2. Cần điều kiện chênh lệch đa thức

Điều kiện \(f(n)=O(n^{p-\varepsilon})\) mạnh hơn việc chỉ nói \(f(n)=o(n^p)\).

Ví dụ \(f(n)=n^p/\log n\) nhỏ hơn \(n^p\), nhưng không nhỏ hơn \(n^p\) một lũy thừa cố định. Trường hợp này không thuộc trực tiếp Case 1 của định lý Master.

Sự khác biệt này quan trọng: các mức gần gốc có thể đóng góp tổng cộng nhiều hơn một mức lá nếu chi phí giảm quá chậm.

## 5. Trường hợp thứ nhất của định lý Master

Với truy hồi chuẩn:

\[
T(n)=aT(n/b)+f(n),
\]

đặt \(p=\log_b a\). Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=O(n^{p-\varepsilon}),
\]

thì:

\[
\boxed{T(n)=\Theta(n^p).}
\]

Đây là trường hợp thứ nhất của định lý Master. Kết luận nói rằng tổng chi phí có cùng bậc với số lá nhân chi phí cơ sở, bởi phần việc ở các nút trong không đủ lớn để thay đổi bậc tăng trưởng đó.

### 5.1. Cách nhận diện nhanh

1. Xác định \(a\), \(b\) và \(f(n)\) từ truy hồi.
2. Tính \(p=\log_b a\).
3. Viết \(n^p\), là mốc tăng trưởng của số lá.
4. So sánh \(f(n)\) với \(n^p\).
5. Kiểm tra có một \(\varepsilon>0\) cố định để \(f(n)=O(n^{p-\varepsilon})\) hay không.
6. Kiểm tra điều kiện cơ sở có chi phí hằng số và cây có cấu trúc phù hợp không.
7. Nếu tất cả điều kiện thỏa mãn, kết luận \(T(n)=\Theta(n^p)\).

Không được thay điều kiện ở bước 5 bằng nhận xét mơ hồ rằng \(f(n)\) “nhỏ hơn một chút”.

## 6. Ví dụ 1: tám bài toán con, mỗi bài toán bằng một nửa

Xét:

\[
T(n)=8T(n/2)+n^2,\qquad T(1)=\Theta(1).
\]

Ta có:

\[
a=8,\qquad b=2,\qquad f(n)=n^2.
\]

Số mũ của số lá:

\[
p=\log_2 8=3.
\]

Do đó:

\[
n^p=n^3.
\]

Ta có thể chọn \(\varepsilon=1\), vì:

\[
f(n)=n^2=O(n^{3-1}).
\]

Điều kiện Case 1 được thỏa mãn. Vì vậy:

\[
\boxed{T(n)=\Theta(n^3).}
\]

### 6.1. Kiểm tra bằng cây đệ quy

Ở mức \(i\):

- Có \(8^i\) nút.
- Mỗi nút có kích thước \(n/2^i\).
- Công việc tại mỗi nút là \((n/2^i)^2\).

Tổng công việc của mức:

\[
W_i=8^i(n/2^i)^2
=n^2\cdot2^i.
\]

Chiều cao là \(\log_2 n\). Ở mức cuối cùng trước lá:

\[
W_{h-1}
=\Theta(n^2\cdot n)
=\Theta(n^3).
\]

Tổng công việc các nút trong là một cấp số nhân tăng dần, có tổng \(\Theta(n^3)\). Số lá là:

\[
8^{\log_2 n}=n^3,
\]

nên chi phí ở lá cũng là \(\Theta(n^3)\). Hai cách tính khớp nhau.

## 7. Ví dụ 2: ba bài toán con, mỗi bài toán bằng một nửa

Xét:

\[
T(n)=3T(n/2)+n.
\]

Ta có:

\[
p=\log_2 3\approx1.585.
\]

Chọn \(\varepsilon=p-1>0\). Khi đó:

\[
n=O(n^{p-\varepsilon}).
\]

Vì vậy:

\[
\boxed{T(n)=\Theta(n^{\log_2 3}).}
\]

### 7.1. Phân tích từng mức

Ở mức \(i\):

\[
W_i=3^i\frac{n}{2^i}
=n(3/2)^i.
\]

Tỷ số giữa hai mức liên tiếp là \(3/2>1\). Công việc tăng dần về phía đáy.

Tại độ sâu \(h=\log_2 n\):

\[
W_h=n(3/2)^{\log_2 n}
=n^{\log_2 3}.
\]

Do đó, các mức gần đáy và các lá quyết định tổng thời gian.

## 8. Ví dụ 3: bốn bài toán con, mỗi bài toán bằng một nửa

Xét:

\[
T(n)=4T(n/2)+n.
\]

Ta có:

\[
p=\log_2 4=2.
\]

Vì \(f(n)=n=O(n^{2-1})\), chọn \(\varepsilon=1\). Suy ra:

\[
\boxed{T(n)=\Theta(n^2).}
\]

Ở mức \(i\), công việc là:

\[
W_i=4^i\frac{n}{2^i}=n2^i.
\]

Chi phí tăng gấp đôi qua mỗi mức. Ở đáy, tổng công việc đạt bậc \(n^2\), cùng bậc với số lá.

## 9. Ví dụ 4: chi phí tại nút là hằng số

Xét:

\[
T(n)=2T(n/2)+1.
\]

Ta có \(p=\log_2 2=1\) và \(f(n)=1=O(n^{1-\varepsilon})\), chẳng hạn \(\varepsilon=1/2\).

Vì vậy:

\[
\boxed{T(n)=\Theta(n).}
\]

Mỗi mức có \(2^i\) nút, mỗi nút tốn một đơn vị. Tổng chi phí ở mức cuối là \(\Theta(n)\), còn số lá cũng là \(n\). Tổng chi phí toàn cây là \(\Theta(n)\).

Đây là ví dụ cho thấy dù mỗi nút trong chỉ làm một lượng việc hằng số, số lượng nút tăng nhanh vẫn khiến tổng công việc ở các mức gần đáy lớn.

## 10. Ví dụ 5: số lời gọi con bằng một

Xét:

\[
T(n)=T(n/2)+n^{-1}.
\]

Ở đây \(a=1\), \(b=2\), nên:

\[
p=\log_2 1=0.
\]

Chi phí mỗi nút trong là \(f(n)=n^{-1}\). Chọn \(\varepsilon=1\), ta có:

\[
f(n)=O(n^{-\varepsilon}).
\]

Nếu chi phí cơ sở là \(\Theta(1)\), Case 1 cho:

\[
T(n)=\Theta(1).
\]

Có đúng một lá. Tổng chi phí ở các nút trong là:

\[
\frac1n+\frac2n+\frac4n+\cdots+\Theta(1),
\]

được hiểu theo các kích thước \(n,n/2,n/4,\ldots\). Đây là cấp số nhân tăng về phía đáy nhưng tổng vẫn bị chặn bởi một hằng số.

Lưu ý: nếu thay \(f(n)=n^{-1}\) bằng \(f(n)=1\), điều kiện Case 1 không còn đúng. Khi đó mỗi mức tốn một đơn vị và có \(\Theta(\log n)\) mức, nên \(T(n)=\Theta(\log n)\). Không được áp dụng Case 1 chỉ vì \(a=1\).

## 11. Chứng minh bằng tổng cấp số nhân

Ta chứng minh kết quả Case 1 bằng cây đệ quy.

Đặt:

\[
p=\log_b a,\qquad h=\lfloor\log_b n\rfloor.
\]

Giả sử:

\[
f(n)=O(n^{p-\varepsilon})
\]

với một \(\varepsilon>0\).

Ở mức \(i\), tổng công việc tại các nút trong:

\[
\begin{aligned}
W_i
&=a^i f(n/b^i)\\
&=O\left(a^i(n/b^i)^{p-\varepsilon}\right)\\
&=O\left(n^{p-\varepsilon}
\left(\frac{a}{b^{p-\varepsilon}}\right)^i\right).
\end{aligned}
\]

Do \(a=b^p\):

\[
\frac{a}{b^{p-\varepsilon}}
=\frac{b^p}{b^{p-\varepsilon}}
=b^\varepsilon>1.
\]

Vì vậy:

\[
W_i=O(n^{p-\varepsilon}b^{\varepsilon i}).
\]

Tổng công việc của các nút trong:

\[
\begin{aligned}
W_{\mathrm{internal}}
&=O\left(n^{p-\varepsilon}
\sum_{i=0}^{h-1}b^{\varepsilon i}\right)\\
&=O\left(n^{p-\varepsilon}b^{\varepsilon h}\right).
\end{aligned}
\]

Vì \(h=\Theta(\log_b n)\) và \(b^h=\Theta(n)\), ta có:

\[
b^{\varepsilon h}=\Theta(n^\varepsilon).
\]

Suy ra:

\[
W_{\mathrm{internal}}=O(n^p).
\]

Mặt khác, số lá là \(\Theta(n^p)\) và mỗi lá tốn \(\Theta(1)\), nên:

\[
W_{\mathrm{leaf}}=\Theta(n^p).
\]

Do tổng chi phí không âm:

\[
T(n)=W_{\mathrm{internal}}+W_{\mathrm{leaf}}
=O(n^p)+\Theta(n^p).
\]

Suy ra cận trên và cận dưới cùng bậc:

\[
\boxed{T(n)=\Theta(n^p).}
\]

Đây là lý do toán học cho kết luận “chi phí ở lá chiếm ưu thế”.

## 12. Chứng minh bằng phép thế và quy nạp

Cây đệ quy cho trực giác rõ ràng, còn phép thế giúp kiểm tra kết quả bằng quy nạp.

Xét truy hồi:

\[
T(n)=aT(n/b)+O(n^{p-\varepsilon}),
\qquad p=\log_b a.
\]

Giả sử với \(n\) đủ lớn:

\[
f(n)\le d n^{p-\varepsilon}
\]

với một hằng số \(d>0\). Để phép quy nạp khép kín, ta dùng giả thiết mạnh hơn:

\[
T(n)\le Cn^p-Dn^{p-\varepsilon},
\]

trong đó \(C,D>0\) sẽ được chọn phù hợp. Giả sử bất đẳng thức đúng cho bài toán con. Khi thay vào truy hồi:

\[
\begin{aligned}
T(n)
&\le a\left(C(n/b)^p-D(n/b)^{p-\varepsilon}\right)
+dn^{p-\varepsilon}\\
&=Cn^p-D b^\varepsilon n^{p-\varepsilon}
+dn^{p-\varepsilon}.
\end{aligned}
\]

Ở đây dùng \(a=b^p\). Nếu chọn:

\[
D(b^\varepsilon-1)\ge d,
\]

thì:

\[
T(n)\le Cn^p-Dn^{p-\varepsilon}.
\]

Chọn tiếp \(C\) đủ lớn để bất đẳng thức đúng tại các trường hợp cơ sở. Như vậy, quy nạp cho \(T(n)=O(n^p)\). Cùng với cận dưới từ số lá ở đoạn tiếp theo, ta có \(T(n)=\Theta(n^p)\).

Để có cận dưới, dùng số lá: có \(\Theta(n^p)\) lá, mỗi lá tốn ít nhất một hằng số dương, nên:

\[
T(n)=\Omega(n^p).
\]

Kết hợp hai cận cho \(T(n)=\Theta(n^p)\).

## 13. Vì sao so sánh tại gốc là chưa đủ?

Một lỗi thường gặp là nhìn \(f(n)\) tại nút gốc rồi kết luận nó nhỏ hơn chi phí ở lá. Nhưng một mức có thể có rất nhiều nút.

Ví dụ, nếu mỗi nút làm \(n\) phép toán, ở mức sâu \(i\) mỗi nút chỉ làm \(n/b^i\) phép toán. Tuy vậy, số nút lại là \(a^i\). Tổng mức là tích của hai đại lượng:

\[
W_i=a^i f(n/b^i).
\]

Vì vậy, công việc tại một nút giảm chưa có nghĩa tổng công việc của cả mức giảm. Số lượng nút có thể tăng nhanh hơn mức giảm chi phí mỗi nút.

Điều kiện Case 1 được thiết kế để xét đồng thời hai hiệu ứng này.

## 14. Ranh giới với trường hợp chi phí cân bằng

Nếu:

\[
f(n)=\Theta(n^p),
\]

chi phí ở mỗi mức có cùng bậc:

\[
W_i=\Theta(n^p).
\]

Có \(\Theta(\log n)\) mức, nên:

\[
\boxed{T(n)=\Theta(n^p\log n).}
\]

Đây là trường hợp cân bằng của định lý Master, không phải trường hợp lá chiếm ưu thế.

Ví dụ:

\[
T(n)=2T(n/2)+n.
\]

Ở đây \(p=1\), \(f(n)=n^p=n\), do đó:

\[
T(n)=\Theta(n\log n).
\]

Nếu nhầm đây là Case 1 và kết luận \(\Theta(n)\), ta đã bỏ qua đóng góp của tất cả các mức.

## 15. Ranh giới khi chi phí nút lớn hơn chi phí lá

Nếu:

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

với \(\varepsilon>0\), chi phí tại các nút gần gốc có thể chi phối. Trong định lý Master chuẩn, cần thêm điều kiện đều đặn:

\[
af(n/b)\le c f(n)
\]

cho một hằng số \(c<1\) và các \(n\) đủ lớn. Khi các điều kiện phù hợp, tổng chi phí có bậc:

\[
T(n)=\Theta(f(n)).
\]

Đây là trường hợp thứ ba. Điều kiện đều đặn bảo đảm chi phí giảm đủ nhanh khi đi xuống cây, để tổng không bị tích lũy quá lớn ở các mức sâu.

Ví dụ:

\[
T(n)=2T(n/2)+n^2.
\]

Ta có \(p=1\), còn \(f(n)=n^2\) lớn hơn \(n^{1+\varepsilon}\) với \(\varepsilon=1\). Chi phí ở gốc và các mức trên chi phối, cho:

\[
T(n)=\Theta(n^2).
\]

## 16. Trường hợp không có chênh lệch đa thức

Xét:

\[
T(n)=2T(n/2)+\frac{n}{\log n}.
\]

Ở đây \(p=1\), vì \(a=b=2\). Ta có:

\[
f(n)=\frac{n}{\log n}=o(n),
\]

nhưng không tồn tại \(\varepsilon>0\) cố định sao cho:

\[
\frac{n}{\log n}=O(n^{1-\varepsilon}).
\]

Ở mức \(i\), kích thước mỗi bài toán là \(n/2^i\), số nút là \(2^i\). Bỏ qua các mức có kích thước hằng số, công việc mức:

\[
W_i
=2^i\frac{n/2^i}{\log(n/2^i)}
=\frac{n}{\log(n/2^i)}.
\]

Đặt \(j\) là số mức còn lại đến lá. Tổng các mức có dạng tương đương:

\[
n\sum_{j=1}^{\Theta(\log n)}\frac1j
=\Theta(n\log\log n).
\]

Chi phí lá là \(\Theta(n)\), nhưng tổng các mức trong là \(\Theta(n\log\log n)\), lớn hơn một hệ số \(\log\log n\). Vì vậy:

\[
T(n)=\Theta(n\log\log n),
\]

không phải \(\Theta(n)\).

Ví dụ này cho thấy \(f(n)=o(n^p)\) vẫn chưa đủ để kết luận lá chi phối.

## 17. Chi phí lá không phải lúc nào cũng hằng số

Kết luận \(T(n)=\Theta(n^p)\) phụ thuộc vào giả định mỗi lá có chi phí \(\Theta(1)\).

Nếu mỗi lá xử lý trực tiếp một bài toán kích thước tối đa \(n_0\), trong đó \(n_0\) là hằng số, giả định này thường đúng.

Nhưng nếu điều kiện dừng là một kích thước \(m(n)\) tăng theo \(n\), hoặc mỗi lá phải ghi một đối tượng lớn, chi phí lá có thể không hằng số.

Giả sử:

- Có \(\Theta(n^p)\) lá.
- Mỗi lá có chi phí \(\Theta(g(n))\).

Khi đó:

\[
W_{\mathrm{leaf}}(n)=\Theta(n^p g(n)).
\]

Phải so sánh công việc các nút trong với đại lượng mới này. Không thể áp dụng nguyên văn kết luận Case 1 nếu điều kiện cơ sở không còn là chi phí hằng số.

## 18. Kích thước không phải lũy thừa chính xác

Phân tích cây thường giả sử \(n=b^h\) để biểu thức gọn. Trong thuật toán thật, \(n\) có thể không phải lũy thừa của \(b\), và kích thước bài toán con thường là:

\[
\lfloor n/b\rfloor
\quad\text{hoặc}\quad
\lceil n/b\rceil.
\]

Nếu các kích thước con vẫn giảm theo một tỷ lệ hằng số và sai khác do làm tròn chỉ ảnh hưởng hằng số, chiều cao cây vẫn là \(\Theta(\log n)\) và số lá vẫn có bậc \(\Theta(n^p)\) trong mô hình chuẩn.

Khi chứng minh chặt chẽ, có thể:

- Giả sử \(n\) là lũy thừa của \(b\) để tìm bậc tăng trưởng.
- Sau đó lập luận làm tròn không thay đổi kết quả tiệm cận.
- Hoặc dùng truy hồi với \(\lfloor n/b\rfloor\), \(\lceil n/b\rceil\) và chứng minh bằng quy nạp.

Không nên coi phép làm tròn là không đáng kể nếu nó làm thay đổi số nhánh, kích thước nhánh hoặc điều kiện dừng theo cách không bị chặn bởi hằng số.

## 19. Cây không cân bằng và giới hạn của Master theorem cơ bản

Định lý Master cơ bản giả định mọi nút sinh cùng số lời gọi con và các bài toán con có kích thước bằng nhau. Một số thuật toán tạo ra các nhánh khác nhau, chẳng hạn:

\[
T(n)=T(n/3)+T(2n/3)+f(n).
\]

Không thể chỉ thay \(a=2\), \(b=3/2\) rồi áp dụng công thức \(n^{\log_b a}\), vì hai nhánh không có cùng kích thước.

Trong trường hợp chia không đều, cần dùng cây đệ quy với kích thước từng nhánh hoặc một công cụ tổng quát hơn như định lý Akra–Bazzi khi các giả định của định lý được thỏa mãn.

Điểm cốt lõi vẫn là so sánh tổng công việc theo mức và chi phí ở các lá, nhưng số nút và kích thước nút phải được tính theo cấu trúc thật của cây.

## 20. Khi nào dùng Akra–Bazzi?

Một dạng truy hồi tổng quát hơn là:

\[
T(x)=\sum_{i=1}^{k}a_iT(b_i x+h_i(x))+g(x),
\]

trong đó \(0<b_i<1\), \(a_i>0\), và các hàm nhiễu thỏa điều kiện tăng trưởng thích hợp, thường được phát biểu dưới dạng \(h_i(x)=O(x/\log^2 x)\). Hàm \(g(x)\) cũng phải thỏa các điều kiện chính quy và bị chặn đa thức của định lý.

Trong các điều kiện chuẩn của định lý Akra–Bazzi, tìm \(p\) là nghiệm của:

\[
\sum_{i=1}^{k}a_i b_i^p=1.
\]

Khi đó một dạng kết quả là:

\[
T(x)=\Theta\left(
x^p\left(1+\int_1^x\frac{g(u)}{u^{p+1}}\,du\right)
\right).
\]

Nếu tích phân bị chặn bởi một hằng số, kết quả là \(\Theta(x^p)\), tương ứng với tình huống công việc ở các nhánh cơ sở chi phối theo nghĩa tăng trưởng. Nếu tích phân tăng, công việc ở các nút trong cũng góp phần vào bậc cuối.

Akra–Bazzi có phạm vi áp dụng rộng hơn Master theorem chia đều, nhưng vẫn cần kiểm tra điều kiện của truy hồi. Không được dùng công thức này chỉ vì một truy hồi có nhiều nhánh.

## 21. Tách công việc ở lá khỏi số lượng lá

Khi đọc một cây đệ quy, hãy hỏi hai câu riêng:

1. Có bao nhiêu lá?
2. Mỗi lá tốn bao nhiêu?

Nếu có \(L(n)\) lá và chi phí mỗi lá gần như nhau là \(c_{\mathrm{leaf}}(n)\), tổng chi phí lá là:

\[
W_{\mathrm{leaf}}(n)
=L(n)c_{\mathrm{leaf}}(n).
\]

Nếu chi phí các lá khác nhau:

\[
W_{\mathrm{leaf}}(n)
=\sum_{\ell\in\mathrm{Leaves}}c_\ell.
\]

Đếm lá mà không xét chi phí mỗi lá có thể dẫn đến kết luận sai. Ví dụ, một cây có nhiều lá nhưng mỗi lá chỉ trả về một giá trị; cây khác có cùng số lá nhưng mỗi lá còn phải xử lý một khối dữ liệu lớn.

## 22. Liên hệ với thuật toán thực tế

### 22.1. Chia thành nhiều bài toán con nhỏ

Một thuật toán có thể chia đầu vào thành \(a\) phần, xử lý đệ quy từng phần rồi làm một lượng việc \(f(n)\) để kết hợp kết quả. Nếu công việc kết hợp đủ nhỏ so với tổng công việc cơ sở, số lượng bài toán con cuối cùng quyết định tổng thời gian.

Ví dụ, một thuật toán có thể tạo nhiều nhánh con và ở mỗi nút chỉ kiểm tra một lượng thông tin nhỏ. Dù mỗi lần kiểm tra rẻ, số nút ở gần đáy có thể rất lớn.

### 22.2. Phân tích số phép toán thay vì chỉ thời gian tường

Trong phân tích lý thuyết, \(T(n)\) thường đếm số phép toán cơ bản. Trên hệ thống thật, các lá có thể truy cập dữ liệu khác nhau, gây cache miss hoặc I/O. Khi đó:

- Số lá vẫn mô tả số tác vụ cơ sở.
- Chi phí mỗi lá có thể khác nhau tùy vị trí dữ liệu.
- Chi phí truyền dữ liệu và đồng bộ có thể không nằm trong \(f(n)\) ban đầu.

Nếu mục tiêu là thời gian chạy thực tế, cần đưa các chi phí đó vào mô hình hoặc đo riêng.

## 23. Bảng nhận diện ba trường hợp Master

Đặt \(p=\log_b a\). Bảng sau tóm tắt ba trường hợp chuẩn:

| So sánh \(f(n)\) với \(n^p\) | Điều kiện | Kết quả |
|---|---|---|
| Nhỏ hơn một lũy thừa | \(f(n)=O(n^{p-\varepsilon})\) với \(\varepsilon>0\) | \(\Theta(n^p)\) |
| Cùng bậc, có thể nhân log | \(f(n)=\Theta(n^p\log^k n)\), \(k\ge0\) | \(\Theta(n^p\log^{k+1}n)\) trong dạng chuẩn |
| Lớn hơn một lũy thừa | \(f(n)=\Omega(n^{p+\varepsilon})\), kèm điều kiện đều đặn | \(\Theta(f(n))\) |

Đối với bài học này, trường hợp đầu tiên là trọng tâm. Hai trường hợp còn lại được nêu để tránh áp dụng sai điều kiện.

## 24. Các lỗi thường gặp

- **Chỉ nhìn chi phí ở nút gốc.** Cần nhân chi phí mỗi nút với số nút ở cùng mức.
- **Quên số lá.** Chi phí cơ sở phải được nhân với số lá, không chỉ lấy chi phí của một lời gọi cơ sở.
- **Nhầm \(a\) với \(b\).** \(a\) quyết định số nhánh; \(b\) quyết định kích thước mỗi nhánh.
- **Tính sai số mũ.** Số lá là \(n^{\log_b a}\), không phải \(n^{\log_a b}\).
- **Dùng \(f(n)=o(n^p)\) thay cho điều kiện Case 1.** Cần chênh lệch đa thức \(n^{p-\varepsilon}\) với \(\varepsilon>0\) cố định.
- **Bỏ qua chi phí cơ sở.** Kết luận phụ thuộc vào chi phí ở lá.
- **Áp dụng Master cho nhánh không đều.** Truy hồi có các kích thước con khác nhau cần phân tích khác.
- **Bỏ qua điều kiện đều đặn ở Case 3.** Một cận dưới cho \(f(n)\) chưa đủ.
- **Nhầm tổng chi phí với chi phí lớn nhất của một mức.** Phải cộng công việc của tất cả mức.
- **Bỏ qua phép làm tròn và điều kiện dừng.** Cần xác định chúng có ảnh hưởng tiệm cận hay không.
- **Đồng nhất số phép toán với thời gian thực tế.** I/O, cache và đồng bộ có thể thay đổi chi phí.
- **Dùng số lá làm kết luận khi chi phí lá không hằng số.** Phải tính tổng chi phí thực của các lá.

## 25. Quy trình giải một truy hồi thuộc trường hợp lá chi phối

Khi gặp truy hồi chia đều, hãy thực hiện:

1. Viết rõ điều kiện cơ sở và miền \(n\).
2. Xác định số lời gọi con \(a\), hệ số chia \(b\) và chi phí tại nút \(f(n)\).
3. Tính \(p=\log_b a\).
4. Tính chiều cao cây \(h=\Theta(\log_b n)\).
5. Tính số lá \(a^h=\Theta(n^p)\).
6. Xác định chi phí mỗi lá; nếu là \(\Theta(1)\), tổng chi phí lá là \(\Theta(n^p)\).
7. Kiểm tra có \(\varepsilon>0\) sao cho \(f(n)=O(n^{p-\varepsilon})\).
8. Nếu điều kiện đúng, dùng Case 1 để kết luận \(T(n)=\Theta(n^p)\).
9. Nếu điều kiện không đúng, tính \(W_i=a^if(n/b^i)\) và cộng theo mức hoặc dùng định lý phù hợp.
10. Kiểm tra lại kết quả bằng một ví dụ nhỏ hoặc phép thế.

## 26. Bài tập tự kiểm tra

**Câu 1.** Trong truy hồi \(T(n)=aT(n/b)+f(n)\), số nút ở mức \(i\) là bao nhiêu?

**Đáp án:** \(a^i\).

**Câu 2.** Nếu chiều cao cây là \(\log_b n\), số lá có bậc nào?

**Đáp án:** \(a^{\log_b n}=n^{\log_b a}\).

**Câu 3.** Điều kiện chính của Case 1 trong Master theorem là gì?

**Đáp án:** Tồn tại \(\varepsilon>0\) sao cho \(f(n)=O(n^{\log_b a-\varepsilon})\), cùng các giả định chuẩn về truy hồi và chi phí cơ sở.

**Câu 4.** Giải \(T(n)=8T(n/2)+n^2\).

**Đáp án:** \(p=\log_2 8=3\), \(n^2=O(n^{3-1})\), nên \(T(n)=\Theta(n^3)\).

**Câu 5.** Giải \(T(n)=3T(n/2)+n\).

**Đáp án:** \(p=\log_2 3>1\), chi phí nút nhỏ hơn \(n^p\) một lũy thừa, nên \(T(n)=\Theta(n^{\log_2 3})\).

**Câu 6.** Vì sao \(f(n)=n/\log n\) không thỏa trực tiếp điều kiện Case 1 khi \(p=1\)?

**Đáp án:** Vì không tồn tại \(\varepsilon>0\) cố định sao cho \(n/\log n=O(n^{1-\varepsilon})\).

**Câu 7.** Nếu có \(\Theta(n^p)\) lá và mỗi lá tốn \(\Theta(g(n))\), tổng chi phí ở lá là gì?

**Đáp án:** \(\Theta(n^p g(n))\).

**Câu 8.** Vì sao truy hồi \(T(n)=T(n/2)+1\) không thuộc Case 1 với \(p=0\)?

**Đáp án:** \(f(n)=1\) không bị chặn bởi \(O(n^{-\varepsilon})\) với bất kỳ \(\varepsilon>0\); tổng chi phí là \(\Theta(\log n)\).

---

Trong trường hợp chi phí ở lá chiếm ưu thế, số lời gọi con tăng đủ nhanh để công việc tại các mức gần đáy quyết định tổng thời gian. Với truy hồi chuẩn \(T(n)=aT(n/b)+f(n)\), số lá có bậc \(n^{\log_b a}\). Nếu chi phí tại mỗi lá là hằng số và \(f(n)=O(n^{\log_b a-\varepsilon})\) với một \(\varepsilon>0\), tổng công việc các nút trong không vượt quá cùng bậc với chi phí lá. Do đó \(T(n)=\Theta(n^{\log_b a})\). Điều kiện chênh lệch đa thức, cấu trúc chia đều và chi phí cơ sở phải được kiểm tra trước khi áp dụng kết luận.
