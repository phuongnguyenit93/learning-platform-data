# So sánh f(n) với n^(log_b a)

Với một thuật toán chia để trị có hệ thức truy hồi

\[
T(n)=aT(n/b)+f(n),
\]

ta cần so sánh chi phí ngoài lời gọi đệ quy \(f(n)\) với đại lượng \(n^{\log_b a}\). Đại lượng này biểu diễn tổng số lá của cây đệ quy, và vì vậy là thước đo tự nhiên cho lượng công việc ở mức sâu nhất. Nếu \(f(n)\) nhỏ hơn nó theo một lũy thừa đa thức, chi phí lá thường chi phối. Nếu hai đại lượng cùng bậc, nhiều mức của cây đóng góp tương đương. Nếu \(f(n)\) lớn hơn theo một lũy thừa đa thức, chi phí ở các mức trên có thể chi phối, với điều kiện mức công việc giảm đều khi đi xuống cây.

Phép so sánh này là trọng tâm của Định lý Master và các mở rộng. Nó giúp giải nhanh nhiều hệ thức truy hồi, nhưng phải kiểm tra đúng khoảng cách tiệm cận và điều kiện của từng trường hợp. Một hàm \(f(n)\) chỉ nhỏ hơn \(n^{\log_b a}\) bởi một thừa số logarit không thuộc trường hợp nhỏ hơn đa thức của định lý Master cơ bản. Khi đó cần dùng phiên bản mở rộng hoặc cộng trực tiếp chi phí các mức trong cây đệ quy.

Bài học thuộc chương **Master và mở rộng** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Xác định \(d=\log_b a\) và đại lượng chuẩn \(n^d\).
- So sánh \(f(n)\) với \(n^d\) bằng tỷ số hoặc chênh lệch số mũ.
- Áp dụng đúng ba trường hợp của Định lý Master cơ bản.
- Kiểm tra điều kiện đều đặn trong trường hợp \(f(n)\) lớn hơn.
- Giải thích các trường hợp bằng cây đệ quy.
- Xử lý các thừa số logarit trong phiên bản mở rộng.
- Nhận diện hệ thức truy hồi không được định lý Master chuẩn bao phủ.

## 1. Hệ thức truy hồi chia để trị

Xét hệ thức:

\[
\boxed{T(n)=aT(n/b)+f(n)}
\]

với các giả định thông dụng:

- \(a\geq1\) là số lời gọi con ở mỗi nút.
- \(b>1\) là hệ số giảm kích thước bài toán con.
- \(f(n)\geq0\) là chi phí tại một nút ngoài chi phí của các lời gọi con.
- Với \(n\) đủ nhỏ, \(T(n)=\Theta(1)\).
- Có thể xem \(n\) là lũy thừa của \(b\) để đơn giản hóa độ sâu; làm tròn kích thước bài toán con không đổi bậc trong các trường hợp thông thường.

Ví dụ, Merge Sort có hệ thức:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Mỗi lời gọi tạo hai bài toán con có kích thước một nửa và tốn thời gian tuyến tính để trộn kết quả.

## 2. Xác định số mũ chuẩn d

Đặt:

\[
\boxed{d=\log_b a}
\]

Khi đó:

\[
a=b^d
\]

và:

\[
a^{\log_b n}=n^{\log_b a}=n^d
\]

Đại lượng \(n^d\) là số lá của cây đệ quy khi cây được chia đều cho đến bài toán kích thước hằng số. Vì mỗi lá có chi phí cơ sở \(\Theta(1)\), tổng chi phí ở các lá là:

\[
\boxed{\Theta(n^d)}
\]

Do đó, \(n^d\) là đại lượng mốc để so sánh với \(f(n)\).

### 2.1. Tính d bằng logarit

Ví dụ:

| \(a\) | \(b\) | \(d=\log_b a\) | \(n^d\) |
|---:|---:|---:|---:|
| 2 | 2 | 1 | \(n\) |
| 4 | 2 | 2 | \(n^2\) |
| 8 | 2 | 3 | \(n^3\) |
| 3 | 2 | \(\log_2 3\approx1,585\) | \(n^{1,585}\) |
| 9 | 3 | 2 | \(n^2\) |
| 2 | 4 | \(1/2\) | \(n^{1/2}\) |

Không cần tính giá trị thập phân chính xác nếu chỉ cần so sánh số mũ. Có thể giữ \(d=\log_b a\) dưới dạng ký hiệu.

## 3. So sánh f(n) với n^d

Ta xét quan hệ tiệm cận giữa:

\[
f(n)\quad\text{và}\quad n^d.
\]

Có ba dạng chính:

1. \(f(n)\) nhỏ hơn \(n^d\) theo một thừa số đa thức.
2. \(f(n)\) cùng bậc với \(n^d\), có thể kèm thừa số logarit.
3. \(f(n)\) lớn hơn \(n^d\) theo một thừa số đa thức.

Điểm quan trọng là “nhỏ hơn” hoặc “lớn hơn” trong Định lý Master cơ bản cần có khoảng cách theo lũy thừa \(n^\varepsilon\), với \(\varepsilon>0\). Chỉ có \(f(n)/n^d\to0\) hoặc \(f(n)/n^d\to\infty\) vẫn chưa đủ để kết luận theo trường hợp 1 hoặc 3 của định lý cơ bản.

### 3.1. Dùng tỷ số

Đặt:

\[
R(n)=\frac{f(n)}{n^d}
\]

Khi đó:

- Nếu \(R(n)=O(n^{-\varepsilon})\) với một \(\varepsilon>0\), ta có khoảng cách đa thức theo hướng nhỏ hơn.
- Nếu \(R(n)=\Theta(1)\), hai đại lượng cùng bậc.
- Nếu \(R(n)=\Omega(n^\varepsilon)\) với một \(\varepsilon>0\), ta có khoảng cách đa thức theo hướng lớn hơn.

Tỷ số là công cụ kiểm tra nhanh, nhưng không thay thế điều kiện đều đặn ở trường hợp 3.

### 3.2. So sánh theo số mũ

Nếu:

\[
f(n)=\Theta(n^q)
\]

thì chỉ cần so sánh \(q\) với \(d\):

- \(q<d\): \(f(n)\) nhỏ hơn \(n^d\) theo một lũy thừa đa thức.
- \(q=d\): hai đại lượng cùng bậc.
- \(q>d\): \(f(n)\) lớn hơn \(n^d\) theo một lũy thừa đa thức.

Ví dụ, nếu \(d=2\):

\[
n^{3/2}=O(n^{2-1/2})
\]

nên \(n^{3/2}\) nhỏ hơn \(n^2\) theo khoảng cách đa thức.

Ngược lại:

\[
n^3=\Omega(n^{2+1})
\]

nên \(n^3\) lớn hơn \(n^2\) theo khoảng cách đa thức.

## 4. Định lý Master cơ bản

Với:

\[
T(n)=aT(n/b)+f(n),\qquad d=\log_b a,
\]

ba trường hợp chuẩn được phát biểu như sau.

### Trường hợp 1: f(n) nhỏ hơn n^d

Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=O(n^{d-\varepsilon}),
\]

thì:

\[
\boxed{T(n)=\Theta(n^d)}
\]

Chi phí ở các lá hoặc các mức sâu gần lá chi phối tổng. Chi phí \(f(n)\) tại mỗi nút tăng chậm hơn lượng công việc tích lũy ở mức sâu.

### Trường hợp 2: f(n) cùng bậc với n^d

Nếu:

\[
f(n)=\Theta(n^d),
\]

thì:

\[
\boxed{T(n)=\Theta(n^d\log n)}
\]

Mỗi mức của cây có tổng chi phí cùng bậc \(\Theta(n^d)\). Có \(\Theta(\log n)\) mức, nên tổng chi phí tăng thêm một thừa số logarit.

### Trường hợp 3: f(n) lớn hơn n^d

Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=\Omega(n^{d+\varepsilon})
\]

và có một hằng số \(c<1\) thỏa điều kiện đều đặn:

\[
\boxed{a f(n/b)\leq c f(n)}
\]

với mọi \(n\) đủ lớn, thì:

\[
\boxed{T(n)=\Theta(f(n))}
\]

Chi phí ở gốc và các mức trên chi phối tổng. Điều kiện đều đặn bảo đảm tổng chi phí của các mức kế tiếp giảm theo cấp số nhân so với mức trước.

## 5. Vì sao trường hợp 3 cần điều kiện đều đặn?

Chỉ biết \(f(n)\) lớn hơn \(n^d\) theo một lũy thừa chưa đủ để bảo đảm tổng chi phí ở các mức dưới giảm đều. Một hàm \(f(n)\) có thể dao động mạnh giữa các quy mô, khiến một số mức con có chi phí bất thường.

Điều kiện:

\[
a f(n/b)\leq c f(n),\qquad c<1
\]

so sánh tổng chi phí không đệ quy ở tất cả \(a\) nút con với chi phí không đệ quy ở nút cha.

Ở mức 0, chi phí là \(f(n)\). Ở mức 1, tổng chi phí là:

\[
a f(n/b)\leq c f(n)
\]

Ở mức 2:

\[
a^2 f(n/b^2)\leq c^2 f(n)
\]

Tiếp tục, mức \(i\) có tổng chi phí không vượt:

\[
c^i f(n)
\]

Do đó:

\[
\sum_{i=0}^{\infty}c^i f(n)
=\frac{f(n)}{1-c}
=\Theta(f(n))
\]

Vì \(f(n)=\Omega(n^{d+\varepsilon})\) cũng lớn hơn chi phí lá \(\Theta(n^d)\), tổng toàn cây là \(\Theta(f(n))\).

Điều kiện đều đặn là một giả định kỹ thuật quan trọng của trường hợp 3, không phải một chi tiết có thể bỏ qua.

## 6. Giải thích ba trường hợp bằng cây đệ quy

Ở mức \(i\):

- Có \(a^i\) nút.
- Mỗi nút xử lý bài toán kích thước \(n/b^i\).
- Chi phí không đệ quy tại một nút là \(f(n/b^i)\).

Vì vậy, tổng chi phí không đệ quy ở mức \(i\) là:

\[
\boxed{W_i=a^i f(n/b^i)}
\]

Độ sâu cây xấp xỉ:

\[
L=\log_b n
\]

Ở mức lá có:

\[
a^L=a^{\log_b n}=n^d
\]

lá. Với chi phí mỗi lá \(\Theta(1)\), tổng chi phí lá là \(\Theta(n^d)\).

Tổng quát, với \(n=b^L\), có thể viết:

\[
T(n)=
\Theta\left(
\sum_{i=0}^{L-1}a^i f(n/b^i)+n^d
\right)
\]

Biểu thức này cho thấy định lý Master thực chất là quy tắc xác định số hạng hoặc nhóm mức chi phối tổng.

### 6.1. Khi f(n) nhỏ

Nếu \(f(n)=O(n^{d-\varepsilon})\), tổng mức \(i\) có dạng:

\[
a^i O((n/b^i)^{d-\varepsilon})
=O(n^{d-\varepsilon}b^{\varepsilon i})
\]

Chi phí tăng dần khi đi xuống cây. Các mức gần lá và tổng chi phí lá có bậc \(\Theta(n^d)\), nên \(T(n)=\Theta(n^d)\).

### 6.2. Khi f(n) cùng bậc

Nếu \(f(n)=\Theta(n^d)\), thì:

\[
a^i f(n/b^i)
=\Theta(a^i(n/b^i)^d)
=\Theta(n^d)
\]

vì \(a=b^d\). Mỗi mức đóng góp \(\Theta(n^d)\), có \(\Theta(\log n)\) mức, nên:

\[
T(n)=\Theta(n^d\log n)
\]

### 6.3. Khi f(n) lớn và đều đặn

Nếu điều kiện đều đặn đúng, chi phí mức \(i\) không vượt \(c^i f(n)\). Tổng các mức trên là một cấp số nhân hội tụ về \(\Theta(f(n))\). Chi phí lá nhỏ hơn \(f(n)\) do \(f(n)=\Omega(n^{d+\varepsilon})\). Vì vậy:

\[
T(n)=\Theta(f(n))
\]

## 7. Ví dụ 1: chi phí nhỏ hơn n^d

Xét:

\[
T(n)=4T(n/2)+n
\]

Ta có:

\[
a=4,\quad b=2,\quad d=\log_2 4=2
\]

Do đó:

\[
n^d=n^2
\]

Với \(f(n)=n\):

\[
n=O(n^{2-1})
\]

Trường hợp 1 áp dụng với \(\varepsilon=1\):

\[
\boxed{T(n)=\Theta(n^2)}
\]

Không cần cộng riêng chi phí \(n\) ở mọi mức vì tổng chi phí được chi phối bởi số lá và các mức sâu.

## 8. Ví dụ 2: chi phí cùng bậc n^d

Xét:

\[
T(n)=2T(n/2)+n
\]

Ta có:

\[
d=\log_2 2=1,\qquad n^d=n
\]

Và:

\[
f(n)=n=\Theta(n^d)
\]

Trường hợp 2 cho:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

Đây là hệ thức của Merge Sort. Mỗi mức của cây đệ quy xử lý tổng cộng \(\Theta(n)\) phần tử và có \(\Theta(\log n)\) mức.

## 9. Ví dụ 3: chi phí lớn hơn n^d

Xét:

\[
T(n)=2T(n/2)+n^2
\]

Ta có \(d=1\), nên \(n^d=n\). Hàm \(f(n)=n^2\) thỏa:

\[
n^2=\Omega(n^{1+1})
\]

Kiểm tra điều kiện đều đặn:

\[
a f(n/b)
=2(n/2)^2
=\frac12n^2
\]

Do đó:

\[
2f(n/2)\leq c f(n)
\]

với \(c=1/2<1\). Trường hợp 3 áp dụng:

\[
\boxed{T(n)=\Theta(n^2)}
\]

Chi phí ở gốc có bậc lớn hơn tổng chi phí của các mức sau.

## 10. Ví dụ 4: số nhánh không phải lũy thừa của b

Xét:

\[
T(n)=3T(n/2)+n^2
\]

Ta có:

\[
d=\log_2 3\approx1,585
\]

Vì:

\[
n^2=\Omega(n^{d+\varepsilon})
\]

với một \(\varepsilon>0\) đủ nhỏ, chẳng hạn \(\varepsilon=0,4\), hàm \(f(n)=n^2\) lớn hơn \(n^d\) theo khoảng cách đa thức.

Kiểm tra điều kiện đều đặn:

\[
3f(n/2)=3(n/2)^2=\frac34n^2
\]

Ta chọn \(c=3/4<1\). Vì vậy:

\[
\boxed{T(n)=\Theta(n^2)}
\]

Ví dụ cho thấy không cần \(a\) là lũy thừa của \(b\). Ta chỉ cần tính đúng \(d=\log_b a\).

## 11. Ví dụ 5: thừa số logarit trong trường hợp biên

Xét:

\[
T(n)=2T(n/2)+n\log n
\]

Ta có \(d=1\), nên:

\[
f(n)=\Theta(n^d\log n)
\]

Mỗi mức có tổng chi phí:

\[
2^i\cdot\frac n{2^i}
\log(n/2^i)
=\Theta(n\log(n/2^i))
\]

Các mức lần lượt có chi phí xấp xỉ:

\[
n\log n,\quad
n\log(n/2),\quad
n\log(n/4),\ldots
\]

Tổng có bậc:

\[
n(1+2+\cdots+\log n)
=\Theta(n(\log n)^2)
\]

Do đó:

\[
\boxed{T(n)=\Theta(n\log^2 n)}
\]

Đây là phiên bản mở rộng của trường hợp 2: một thừa số \(\log n\) trong \(f(n)\) tạo thêm một bậc logarit khi cộng qua các mức.

## 12. Mở rộng cho f(n)=n^d log^k n

Xét hệ thức:

\[
T(n)=aT(n/b)+\Theta(n^d\log^k n)
\]

với \(d=\log_b a\) và \(k\) là hằng số thực. Trong miền \(n\geq2\), ta có thể dùng các phiên bản mở rộng dựa trên tổng chi phí các mức:

### Nếu k > -1

\[
\boxed{
T(n)=\Theta(n^d\log^{k+1}n)
}
\]

Tổng các mức tương ứng với tổng lũy thừa:

\[
\sum_{j=1}^{L}j^k=\Theta(L^{k+1})
\]

với \(L=\Theta(\log n)\).

### Nếu k = -1

\[
f(n)=\Theta\left(\frac{n^d}{\log n}\right)
\]

Tổng mức có dạng:

\[
n^d\sum_{j=1}^{L}\frac1j
=\Theta(n^d\log L)
\]

Vì \(L=\Theta(\log n)\):

\[
\boxed{
T(n)=\Theta(n^d\log\log n)
}
\]

### Nếu k < -1

Tổng:

\[
\sum_{j=1}^{L}j^k
\]

bị chặn bởi một hằng số khi \(L\) tăng. Chi phí lá vẫn là \(\Theta(n^d)\), nên:

\[
\boxed{T(n)=\Theta(n^d)}
\]

### 12.1. Bảng tóm tắt mở rộng

| Dạng của \(f(n)\) | Kết quả của \(T(n)\) |
|---|---|
| \(\Theta(n^d\log^k n),\ k>-1\) | \(\Theta(n^d\log^{k+1}n)\) |
| \(\Theta(n^d/\log n)\) | \(\Theta(n^d\log\log n)\) |
| \(\Theta(n^d\log^k n),\ k<-1\) | \(\Theta(n^d)\) |

Các kết quả này giả định hệ thức có dạng chia đều chuẩn, chi phí \(f(n)\) không âm và có thể áp dụng phân tích cây đệ quy. Với các hàm dao động hoặc hệ thức có kích thước bài toán con không đồng nhất, cần kiểm tra trực tiếp tổng mức thay vì áp dụng máy móc bảng.

## 13. Những trường hợp định lý Master cơ bản không kết luận được

Định lý Master cơ bản có thể không áp dụng khi:

- \(f(n)\) nhỏ hơn \(n^d\) nhưng không nhỏ hơn theo một lũy thừa đa thức.
- \(f(n)\) lớn hơn \(n^d\) nhưng không thỏa điều kiện đều đặn.
- \(f(n)\) dao động khiến không thể thiết lập một quan hệ tiệm cận ổn định.
- Số lượng hoặc kích thước các bài toán con không theo dạng \(aT(n/b)\).
- Chi phí ở các nhánh khác nhau không đồng nhất.

Ví dụ:

\[
T(n)=2T(n/2)+\frac n{\log n}
\]

Ở đây \(d=1\), và:

\[
\frac{f(n)}{n^d}=\frac1{\log n}\to0
\]

nhưng không tồn tại \(\varepsilon>0\) cố định sao cho:

\[
\frac n{\log n}=O(n^{1-\varepsilon})
\]

Trường hợp 1 của định lý Master cơ bản không áp dụng. Phiên bản mở rộng với \(k=-1\) cho:

\[
\boxed{T(n)=\Theta(n\log\log n)}
\]

Nếu định lý không áp dụng, điều đó không có nghĩa hệ thức không giải được. Ta có thể dùng cây đệ quy, phép thế, hoặc các định lý tổng quát hơn.

## 14. So sánh bằng logarit và giới hạn

Với các hàm có nhiều thừa số, có thể dùng tỷ số:

\[
R(n)=\frac{f(n)}{n^d}
\]

Ví dụ:

| \(f(n)\) | \(R(n)\) | Nhận xét |
|---|---|---|
| \(n^{d-1}\) | \(1/n\) | Nhỏ hơn đa thức |
| \(n^d\) | 1 | Cùng bậc |
| \(n^d\log n\) | \(\log n\) | Lớn hơn nhưng chỉ theo log |
| \(n^{d+1}\) | \(n\) | Lớn hơn đa thức |
| \(n^d/\log n\) | \(1/\log n\) | Nhỏ hơn nhưng không có khoảng cách đa thức |
| \(n^d/(\log n)^2\) | \(1/(\log n)^2\) | Trường hợp biên mở rộng với \(k=-2\) |

Nếu dùng logarit để so sánh số mũ:

\[
\log f(n)-d\log n
=\log\left(\frac{f(n)}{n^d}\right)
\]

Cách viết này hữu ích khi \(f(n)\) là tích của lũy thừa và logarit. Tuy nhiên, cần xét giới hạn hoặc quan hệ \(O,\Theta,\Omega\), không chỉ so sánh giá trị tại một \(n\) nhỏ.

## 15. Quy trình áp dụng Định lý Master

Với mỗi hệ thức truy hồi, thực hiện theo thứ tự:

1. Đưa hệ thức về dạng \(T(n)=aT(n/b)+f(n)\), nếu có thể.
2. Xác định \(a\), \(b\), điều kiện cơ sở và miền \(n\).
3. Tính \(d=\log_b a\).
4. Viết đại lượng chuẩn \(n^d\).
5. So sánh \(f(n)\) với \(n^d\).
6. Nếu \(f(n)=O(n^{d-\varepsilon})\), áp dụng trường hợp 1.
7. Nếu \(f(n)=\Theta(n^d)\), áp dụng trường hợp 2.
8. Nếu \(f(n)=\Omega(n^{d+\varepsilon})\), kiểm tra thêm điều kiện đều đặn trước khi áp dụng trường hợp 3.
9. Nếu có thừa số logarit ở biên, dùng phiên bản mở rộng hoặc cộng tổng mức.
10. Nếu không thỏa giả định, chuyển sang cây đệ quy, phép thế hoặc phương pháp khác.
11. Kiểm tra kết quả bằng cách thay bậc dự đoán vào hệ thức hoặc so sánh với tổng mức.

Không nên chọn trường hợp chỉ bằng cách nhìn số mũ mà bỏ qua điều kiện đều đặn hoặc khoảng cách đa thức.

## 16. Những lỗi thường gặp

- **Tính sai \(d\).** Cần dùng \(d=\log_b a\), không phải \(\log_a b\).
- **So sánh \(f(n)\) với \(n\) thay vì \(n^d\).** Số mũ chuẩn phụ thuộc số nhánh và tỷ lệ giảm kích thước.
- **Nhầm \(f(n)=o(n^d)\) với trường hợp 1.** Trường hợp 1 cần khoảng cách đa thức \(O(n^{d-\varepsilon})\).
- **Áp dụng trường hợp 3 mà bỏ điều kiện đều đặn.** Cần kiểm tra \(a f(n/b)\leq c f(n)\) với \(c<1\).
- **Coi \(f(n)=n^d\log n\) là trường hợp 2 cơ bản.** Đây là một mở rộng có thêm bậc logarit.
- **Bỏ qua các trường hợp logarit âm.** \(n^d/\log n\) không thuộc trường hợp 1 cơ bản dù tỷ số tiến về 0.
- **Quên chi phí ở lá.** Tổng chi phí lá là \(\Theta(n^d)\), có thể chi phối khi tổng các mức trên hội tụ.
- **Dùng công thức cho hệ thức không chia đều.** Nếu các nhánh có kích thước hoặc chi phí khác nhau, cần mô hình tổng quát hơn.
- **Kết luận định lý không áp dụng nghĩa là không có nghiệm.** Chỉ có nghĩa các giả định của phiên bản đó chưa đủ.
- **Không nêu điều kiện cơ sở.** Chi phí lá cần được xác định để tổng cây đệ quy chính xác.

## 17. Bài tập tự luyện

**Bài 1.** Giải hệ thức:

\[
T(n)=8T(n/2)+n^2
\]

**Gợi ý đáp án:** \(d=\log_2 8=3\), nên \(n^d=n^3\). Vì \(n^2=O(n^{3-1})\), trường hợp 1 cho:

\[
T(n)=\Theta(n^3)
\]

**Bài 2.** Giải hệ thức:

\[
T(n)=9T(n/3)+n^2
\]

**Gợi ý đáp án:** \(d=\log_3 9=2\), nên \(f(n)=\Theta(n^d)\). Trường hợp 2:

\[
T(n)=\Theta(n^2\log n)
\]

**Bài 3.** Giải hệ thức:

\[
T(n)=2T(n/2)+\frac n{\log n}
\]

**Gợi ý đáp án:** \(d=1\), và \(f(n)=\Theta(n^d\log^{-1}n)\). Đây là trường hợp mở rộng \(k=-1\):

\[
T(n)=\Theta(n\log\log n)
\]

**Bài 4.** Với:

\[
T(n)=3T(n/2)+n^2,
\]

hãy kiểm tra điều kiện đều đặn và kết luận.

**Gợi ý đáp án:** \(d=\log_2 3\approx1,585\). Chọn \(\varepsilon=0,4\), ta có \(n^2=\Omega(n^{d+0,4})\). Đồng thời:

\[
3f(n/2)=3(n/2)^2=\frac34n^2
\]

Điều kiện đều đặn đúng với \(c=3/4\), nên:

\[
T(n)=\Theta(n^2)
\]

## Kết luận

Với hệ thức \(T(n)=aT(n/b)+f(n)\), số mũ \(d=\log_b a\) xác định đại lượng chuẩn \(n^d\), tương ứng tổng chi phí ở các lá của cây đệ quy. Nếu \(f(n)\) nhỏ hơn theo một khoảng cách đa thức, kết quả là \(\Theta(n^d)\); nếu cùng bậc, kết quả là \(\Theta(n^d\log n)\); nếu lớn hơn theo một khoảng cách đa thức và thỏa điều kiện đều đặn, kết quả là \(\Theta(f(n))\). Các thừa số logarit ở biên cần phiên bản mở rộng hoặc phép cộng chi phí theo mức. Khi áp dụng, phải kiểm tra đúng \(a,b\), số mũ chuẩn, khoảng cách tiệm cận, điều kiện đều đặn và chi phí lá; nếu không thỏa, hãy quay lại cây đệ quy hoặc phương pháp giải khác.
