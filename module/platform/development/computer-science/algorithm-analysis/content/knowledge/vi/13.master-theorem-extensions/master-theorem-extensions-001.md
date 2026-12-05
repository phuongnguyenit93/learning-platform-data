# Dạng \(T(n)=aT(n/b)+f(n)\) và các giả định của định lý Master

Định lý Master là công cụ nhanh để giải nhiều hệ thức truy hồi của thuật toán chia để trị. Khi một bài toán kích thước \(n\) được chia thành \(a\) bài toán con, mỗi bài toán có kích thước gần \(n/b\), và phần công việc còn lại là \(f(n)\), ta thường có dạng:

\[
T(n)=aT(n/b)+f(n).
\]

Tuy nhiên, không phải mọi truy hồi có hình thức giống công thức trên đều thỏa điều kiện của định lý. Các tham số \(a,b\) phải cố định, kích thước các bài toán con phải giảm theo cùng một tỷ lệ, chi phí \(f(n)\) phải so sánh được với một hàm mốc, và ở trường hợp cận trên chi phối còn cần một điều kiện đều đặn. Nếu bỏ qua các giả định này, việc áp dụng định lý có thể cho kết luận sai.

Bài học này giải thích ý nghĩa từng thành phần của truy hồi, xác định các giả định của phiên bản Master cổ điển, trình bày ba trường hợp bằng cây đệ quy và hướng dẫn cách kiểm tra trước khi áp dụng. Các ví dụ cũng cho thấy những truy hồi mà định lý không kết luận được và cách tiếp tục bằng phân tích cây đệ quy.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của \(a\), \(b\), \(f(n)\) và điều kiện cơ sở trong truy hồi chia để trị.
- Nêu các giả định cần thiết của định lý Master cổ điển.
- Tính số mũ tới hạn \(d=\log_b a\).
- Phân biệt ba trường hợp theo quan hệ giữa \(f(n)\) và \(n^d\).
- Kiểm tra điều kiện đều đặn trong trường hợp \(f(n)\) lớn hơn đa thức tới hạn.
- Dùng cây đệ quy để hiểu vì sao mỗi trường hợp có kết quả tương ứng.
- Nhận biết các truy hồi không thuộc dạng Master hoặc nằm ngoài cả ba trường hợp.
- Xử lý dấu sàn, dấu trần và điều kiện cơ sở một cách có kiểm soát.
- Trình bày kết luận cùng các giả định và đại lượng tài nguyên đang được phân tích.

## 2. Đọc cấu trúc truy hồi

Xét hệ thức:

\[
T(n)=aT(n/b)+f(n).
\]

Mỗi thành phần có ý nghĩa riêng:

| Thành phần | Ý nghĩa | Điều cần kiểm tra |
|---|---|---|
| \(T(n)\) | Chi phí của thuật toán trên đầu vào kích thước \(n\) | Đang đo thời gian, số phép toán hay tài nguyên nào? |
| \(a\) | Số bài toán con được gọi ở mỗi nút | Có phải hằng số nguyên dương không? |
| \(n/b\) | Kích thước mỗi bài toán con | Có cùng tỷ lệ giảm ở mọi nhánh không? |
| \(b\) | Hệ số giảm kích thước | Có phải hằng số lớn hơn 1 không? |
| \(f(n)\) | Công việc không đệ quy tại một lời gọi | Có không âm và so sánh được tiệm cận không? |

Ví dụ, thuật toán sắp xếp trộn chia mảng thành hai nửa, sắp xếp đệ quy mỗi nửa rồi trộn hai nửa đã sắp xếp. Ta mô hình hóa:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Ở đây:

- Có hai lời gọi đệ quy nên \(a=2\).
- Mỗi lời gọi xử lý một nửa dữ liệu nên \(b=2\).
- Trộn hai nửa cần thời gian tuyến tính nên \(f(n)=\Theta(n)\).

### 2.1. Ý nghĩa của \(f(n)\)

\(f(n)\) là tổng chi phí tại một nút, không tính chi phí của các lời gọi đệ quy con. Nó có thể bao gồm:

- Chia dữ liệu thành các phần.
- Sao chép hoặc phân phối dữ liệu.
- Kết hợp kết quả của các bài toán con.
- Khởi tạo cấu trúc phụ.
- Các phép toán khác thực hiện trực tiếp tại lời gọi hiện tại.

Không được tính trùng chi phí. Nếu một phép trộn nằm trong \(f(n)\), không cộng lại phép trộn đó vào chi phí của từng bài toán con.

### 2.2. Điều kiện cơ sở

Truy hồi chỉ mô tả các đầu vào đủ lớn. Khi kích thước nhỏ hơn một ngưỡng cố định \(n_0\), thuật toán dừng đệ quy và giải trực tiếp.

Trong phiên bản cổ điển, ta thường giả sử:

\[
T(n)=\Theta(1)
\qquad\text{khi }n\le n_0.
\]

Ngưỡng \(n_0\) là hằng số độc lập với \(n\). Chi phí cơ sở hằng số giúp số lá của cây đệ quy phản ánh tổng chi phí ở mức cuối.

Nếu thuật toán có chi phí cơ sở khác, cần đưa chi phí đó vào phân tích thay vì tự động giả định là hằng số.

## 3. Các giả định của định lý Master cổ điển

Một dạng tiêu chuẩn của định lý xét:

\[
T(n)=aT(n/b)+f(n)
\]

với các điều kiện sau.

### 3.1. Số nhánh \(a\) là hằng số

\[
a\in\mathbb Z,\qquad a\ge1.
\]

Mỗi lời gọi tạo cùng một số lượng bài toán con. \(a\) không tăng theo \(n\).

Nếu số nhánh là \(a(n)\), chẳng hạn mỗi lời gọi tạo \(n\) bài toán con, truy hồi không còn thuộc dạng cổ điển này. Cần phân tích trực tiếp số nút của cây hoặc dùng một công cụ phù hợp hơn.

### 3.2. Hệ số giảm \(b\) là hằng số lớn hơn 1

\[
b>1.
\]

Mỗi bài toán con có kích thước gần \(n/b\), nên kích thước giảm theo cấp số nhân qua các mức. Nếu \(b=1\), kích thước không giảm và đệ quy có thể không kết thúc. Nếu \(b\) thay đổi theo \(n\), độ sâu và kích thước các mức cần được phân tích riêng.

### 3.3. Các bài toán con có cùng kích thước tiệm cận

Phiên bản cơ bản giả định có \(a\) bài toán con, mỗi bài toán có kích thước \(n/b\).

Trong mã thực tế, kích thước có thể là:

\[
\left\lfloor\frac nb\right\rfloor
\quad\text{hoặc}\quad
\left\lceil\frac nb\right\rceil.
\]

Các phép làm tròn thường không làm thay đổi bậc tiệm cận khi số nhánh và tỷ lệ giảm vẫn cố định, điều kiện cơ sở hợp lý và chi phí thay đổi đều theo kích thước. Tuy nhiên, phải kiểm tra các kích thước thực tế để bảo đảm mọi lời gọi đều tiến tới cơ sở.

Nếu các nhánh có tỷ lệ giảm khác nhau, ví dụ một nhánh kích thước \(n/2\) và nhánh khác kích thước \(n/3\), không thể áp dụng trực tiếp công thức Master cổ điển với một \(b\) duy nhất.

### 3.4. Chi phí \(f(n)\) không âm về mặt tiệm cận

Vì \(f(n)\) biểu diễn chi phí thực hiện, ta thường yêu cầu \(f(n)\) không âm từ một ngưỡng đủ lớn. Các trường hợp của định lý so sánh tốc độ tăng của \(f(n)\) với một hàm mốc.

Nếu \(f(n)\) dao động mạnh hoặc có dấu không phù hợp, không thể dùng các điều kiện so sánh thông thường mà không chứng minh lại.

### 3.5. Điều kiện cơ sở có chi phí bị chặn

Các lời gọi dừng ở kích thước không vượt quá một ngưỡng hằng số, và mỗi lá có chi phí \(\Theta(1)\). Điều này cho phép tính số lá và tổng chi phí tại mức cuối.

### 3.6. Điều kiện đều đặn ở trường hợp thứ ba

Khi \(f(n)\) lớn hơn \(n^{\log_b a}\) theo một lũy thừa đa thức, chỉ điều kiện đó chưa đủ cho trường hợp thứ ba. Cần thêm một điều kiện đều đặn:

\[
a f(n/b)\le c f(n)
\]

với một hằng số \(c<1\), từ một ngưỡng đủ lớn trở đi.

Điều kiện này bảo đảm tổng chi phí ở các mức dưới giảm theo cấp số nhân khi đi sâu vào cây. Phần 7 sẽ giải thích chi tiết.

## 4. Số mũ tới hạn \(d=\log_b a\)

Đặt:

\[
d=\log_b a.
\]

Đây là số mũ tới hạn của truy hồi. Nó xác định quy mô tổng số bài toán con ở mức lá.

Giả sử để đơn giản rằng \(n\) là lũy thừa của \(b\). Sau \(k\) mức:

- Số nút ở mức \(k\) là \(a^k\).
- Kích thước mỗi nút là \(n/b^k\).

Cây dừng khi:

\[
\frac{n}{b^h}=1.
\]

Suy ra độ sâu:

\[
h=\log_b n.
\]

Số lá là:

\[
a^h=a^{\log_b n}.
\]

Dùng đồng nhất thức đổi cơ số:

\[
a^{\log_b n}=n^{\log_b a}=n^d.
\]

Do đó, nếu mỗi lá có chi phí hằng số, tổng chi phí ở lá là:

\[
\Theta(n^d).
\]

Đây là lý do \(n^d\) là hàm mốc để so sánh với \(f(n)\).

### 4.1. Cách hiểu qua cây đệ quy

Ở mỗi mức, số bài toán con tăng theo hệ số \(a\), còn kích thước mỗi bài toán giảm theo hệ số \(b\).

~~~text
Mức 0:              1 nút, kích thước n
                    |
Mức 1:              a nút, kích thước n/b
                    |
Mức 2:              a^2 nút, kích thước n/b^2
                    |
                    ...
                    |
Mức h:              a^h nút, kích thước 1
                    h = log_b(n)
~~~

Số lượng nút tăng theo \(a^k\), nhưng chi phí tại mỗi nút giảm theo kích thước bài toán con. Cần nhân hai yếu tố để có tổng công việc của một mức.

### 4.2. Chi phí tại mức \(k\)

Ở mức \(k\), mỗi nút có chi phí không đệ quy:

\[
f\left(\frac{n}{b^k}\right).
\]

Có \(a^k\) nút, nên tổng chi phí mức đó là:

\[
W_k=a^k f\left(\frac{n}{b^k}\right).
\]

Tổng thời gian gồm chi phí ở mọi nút trong cây và chi phí các lá:

\[
T(n)=
\sum_{k=0}^{h-1}
a^k f\left(\frac{n}{b^k}\right)
+\Theta(n^d).
\]

Ba trường hợp của định lý Master chính là ba cách so sánh các số hạng \(W_k\) với nhau và với chi phí lá.

## 5. Trường hợp 1: Công việc ngoài đệ quy nhỏ hơn hàm mốc

Điều kiện:

\[
f(n)=O(n^{d-\varepsilon})
\]

với một hằng số \(\varepsilon>0\).

Kết luận:

\[
\boxed{T(n)=\Theta(n^d)}.
\]

### 5.1. Trực giác từ cây đệ quy

Nếu \(f(n)\) nhỏ hơn \(n^d\) một lũy thừa đa thức, công việc tại các nút trong không đủ lớn để vượt tổng chi phí ở lá.

Ở mức \(k\):

\[
W_k
=
a^k O\left(
\left(\frac{n}{b^k}\right)^{d-\varepsilon}
\right).
\]

Vì \(a=b^d\), ta có:

\[
W_k
=
O\left(
n^{d-\varepsilon}
\left(\frac{a}{b^{d-\varepsilon}}\right)^k
\right).
\]

Mà:

\[
\frac{a}{b^{d-\varepsilon}}
=
\frac{b^d}{b^{d-\varepsilon}}
=b^\varepsilon>1.
\]

Do đó chi phí các mức tăng dần khi đi xuống cây, nhưng tổng vẫn bị chặn bởi một hằng số nhân với chi phí lá \(\Theta(n^d)\). Chi phí lá cũng cung cấp cận dưới.

### 5.2. Ví dụ

Xét:

\[
T(n)=4T(n/2)+n.
\]

Ta có:

\[
a=4,\qquad b=2.
\]

Số mũ tới hạn:

\[
d=\log_2 4=2.
\]

Do đó:

\[
n^d=n^2.
\]

Chi phí ngoài đệ quy là:

\[
f(n)=n.
\]

Ta có:

\[
n=O(n^{2-1}),
\]

nên chọn \(\varepsilon=1\). Trường hợp 1 áp dụng:

\[
\boxed{T(n)=\Theta(n^2)}.
\]

### 5.3. Một ví dụ khác

Xét:

\[
T(n)=8T(n/2)+n^2.
\]

Ta có:

\[
d=\log_2 8=3.
\]

Vì:

\[
n^2=O(n^{3-1}),
\]

trường hợp 1 áp dụng với \(\varepsilon=1\). Kết luận:

\[
T(n)=\Theta(n^3).
\]

## 6. Trường hợp 2: Công việc ngoài đệ quy cùng bậc hàm mốc

Điều kiện cổ điển:

\[
f(n)=\Theta(n^d\log^k n)
\]

với một hằng số \(k\ge0\).

Kết luận:

\[
\boxed{
T(n)=\Theta(n^d\log^{k+1}n)
}.
\]

### 6.1. Trực giác từ cây đệ quy

Ở mức \(i\), chi phí là:

\[
W_i
=
a^i
\Theta\left(
\left(\frac{n}{b^i}\right)^d
\log^k\left(\frac{n}{b^i}\right)
\right).
\]

Vì \(a=b^d\), phần lũy thừa triệt tiêu:

\[
\frac{a^i}{b^{di}}=1.
\]

Do đó:

\[
W_i
=
\Theta\left(
n^d(\log n-i\log b)^k
\right).
\]

Mỗi mức có chi phí cỡ \(n^d\) nhân với một lũy thừa log giảm dần. Có \(\Theta(\log n)\) mức. Tổng các mức tạo thêm một thừa số log:

\[
T(n)
=
\Theta(n^d\log^{k+1}n).
\]

### 6.2. Ví dụ: sắp xếp trộn

Xét:

\[
T(n)=2T(n/2)+n.
\]

Ta có:

\[
d=\log_2 2=1.
\]

Vì \(f(n)=n=\Theta(n^1\log^0 n)\), ta có \(k=0\), thuộc trường hợp 2.

Kết luận:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

### 6.3. Ví dụ: thêm một thừa số log

Xét:

\[
T(n)=2T(n/2)+n\log n.
\]

Vẫn có \(d=1\), nhưng:

\[
f(n)=\Theta(n\log^1 n).
\]

Ta chọn \(k=1\). Do đó:

\[
\boxed{T(n)=\Theta(n\log^2 n)}.
\]

### 6.4. Ví dụ: một nhánh đệ quy

Xét:

\[
T(n)=T(n/2)+1.
\]

Ta có \(a=1\), \(b=2\), nên:

\[
d=\log_2 1=0.
\]

Vì \(f(n)=\Theta(1)=\Theta(n^0\log^0 n)\), trường hợp 2 áp dụng với \(k=0\):

\[
\boxed{T(n)=\Theta(\log n)}.
\]

Đây là số mức của một chuỗi lời gọi giảm một nửa, mỗi mức làm công việc hằng số.

## 7. Trường hợp 3: Công việc ngoài đệ quy lớn hơn hàm mốc

Điều kiện thứ nhất:

\[
f(n)=\Omega(n^{d+\varepsilon})
\]

với một hằng số \(\varepsilon>0\).

Ngoài ra phải thỏa điều kiện đều đặn: tồn tại \(c<1\) sao cho:

\[
a f(n/b)\le c f(n)
\]

với mọi \(n\) đủ lớn.

Khi cả hai điều kiện đúng, kết luận:

\[
\boxed{T(n)=\Theta(f(n))}.
\]

### 7.1. Vì sao cần điều kiện đều đặn?

Nếu \(f(n)\) lớn hơn hàm mốc theo một lũy thừa đa thức, ta kỳ vọng công việc tại gốc chi phối. Nhưng chỉ so sánh \(f(n)\) với \(n^d\) chưa đảm bảo tổng công việc ở các mức sâu hơn không tích lũy thành một lượng lớn.

Điều kiện:

\[
a f(n/b)\le c f(n),\qquad c<1
\]

cho biết tổng chi phí ở mức kế tiếp không vượt quá một tỷ lệ cố định của chi phí mức hiện tại.

Áp dụng lặp lại:

\[
a^2f(n/b^2)\le c^2f(n),
\]

và tổng quát:

\[
a^k f(n/b^k)\le c^k f(n).
\]

Vì \(0<c<1\), tổng chi phí các nút trong bị chặn bởi cấp số nhân:

\[
f(n)(1+c+c^2+\cdots)=O(f(n)).
\]

Chi phí lá là \(\Theta(n^d)\), và điều kiện \(f(n)=\Omega(n^{d+\varepsilon})\) bảo đảm nó không vượt quá \(O(f(n))\). Chi phí tại gốc đã là \(f(n)\), nên tổng cũng có cận dưới \(\Omega(f(n))\). Kết hợp hai phía:

\[
T(n)=\Theta(f(n)).
\]

### 7.2. Ví dụ: công việc bình phương

Xét:

\[
T(n)=2T(n/2)+n^2.
\]

Ta có:

\[
d=\log_2 2=1.
\]

Và:

\[
f(n)=n^2=\Omega(n^{1+1}).
\]

Điều kiện đều đặn:

\[
2f(n/2)
=
2\left(\frac n2\right)^2
=
\frac{n^2}{2}
\le\frac12 f(n).
\]

Chọn \(c=1/2<1\). Trường hợp 3 áp dụng:

\[
\boxed{T(n)=\Theta(n^2)}.
\]

### 7.3. Ví dụ: ba bài toán con

Xét:

\[
T(n)=3T(n/2)+n^2.
\]

Ta có:

\[
d=\log_2 3\approx1.585.
\]

Chọn \(\varepsilon=2-\log_2 3>0\), ta có:

\[
f(n)=n^2=\Omega(n^{d+\varepsilon}).
\]

Kiểm tra điều kiện đều đặn:

\[
3f(n/2)
=
3\frac{n^2}{4}
=
\frac34n^2.
\]

Chọn \(c=3/4\). Do đó:

\[
\boxed{T(n)=\Theta(n^2)}.
\]

## 8. Bảng tổng hợp ba trường hợp

Đặt:

\[
d=\log_b a.
\]

| Trường hợp | Điều kiện cho \(f(n)\) | Điều kiện bổ sung | Kết quả |
|---|---|---|---|
| 1 | \(O(n^{d-\varepsilon})\) | \(\varepsilon>0\) | \(\Theta(n^d)\) |
| 2 | \(\Theta(n^d\log^k n)\) | \(k\ge0\) cố định | \(\Theta(n^d\log^{k+1}n)\) |
| 3 | \(\Omega(n^{d+\varepsilon})\) | \(a f(n/b)\le c f(n)\), \(c<1\) | \(\Theta(f(n))\) |

Ba trường hợp dựa trên việc \(f(n)\) nhỏ hơn, cùng bậc hoặc lớn hơn hàm mốc \(n^d\).

Không được chọn trường hợp chỉ bằng cách nhìn số mũ rồi bỏ qua các điều kiện còn lại. Đặc biệt, trường hợp 3 cần kiểm tra điều kiện đều đặn.

## 9. Cách áp dụng định lý theo từng bước

Khi gặp một truy hồi, hãy làm theo trình tự:

1. **Đưa truy hồi về dạng chuẩn.** Xác định số bài toán con, kích thước mỗi bài toán con và chi phí không đệ quy.
2. **Kiểm tra giả định.** \(a\) và \(b\) có phải hằng số không? Có đúng \(a\) nhánh cùng kích thước tiệm cận \(n/b\) không?
3. **Kiểm tra điều kiện cơ sở.** Các lời gọi có dừng ở kích thước hằng số không?
4. **Tính số mũ tới hạn.** Tính \(d=\log_b a\).
5. **So sánh \(f(n)\) với \(n^d\).** Tìm một \(\varepsilon>0\) nếu cần.
6. **Chọn trường hợp phù hợp.** Kiểm tra đầy đủ điều kiện của trường hợp đó.
7. **Kiểm tra điều kiện đều đặn nếu dùng trường hợp 3.**
8. **Viết kết luận.** Nêu rõ kết quả và các giả định đã dùng.
9. **Nếu không có trường hợp nào phù hợp, dừng áp dụng Master.** Chuyển sang cây đệ quy, khai triển, quy nạp hoặc một định lý tổng quát hơn.

### 9.1. Ví dụ kiểm tra nhanh

Cho:

\[
T(n)=9T(n/3)+n^2.
\]

Ta có:

\[
d=\log_3 9=2.
\]

Vì \(f(n)=\Theta(n^2)\), trường hợp 2 áp dụng với \(k=0\). Kết quả:

\[
T(n)=\Theta(n^2\log n).
\]

Cho:

\[
T(n)=9T(n/3)+n^3.
\]

Vẫn có \(d=2\), nhưng \(f(n)=n^3\) lớn hơn đa thức tới hạn. Kiểm tra:

\[
9f(n/3)
=9\frac{n^3}{27}
=\frac13n^3.
\]

Điều kiện đều đặn đúng với \(c=1/3\), nên:

\[
T(n)=\Theta(n^3).
\]

Hai truy hồi chỉ khác \(f(n)\), nhưng kết quả khác nhau vì chi phí ở mỗi nút thay đổi tương quan với tổng số lá.

## 10. Khi định lý Master không kết luận được

Định lý Master cổ điển có ba trường hợp, nhưng không phải mọi \(f(n)\) đều nằm trong một trong ba lớp đó.

### 10.1. Khoảng cách chỉ là một thừa số log nghịch đảo

Xét:

\[
T(n)=2T(n/2)+\frac{n}{\log n}.
\]

Ta có:

\[
d=\log_2 2=1.
\]

Nhưng:

\[
f(n)=\frac{n}{\log n}.
\]

Hàm này không phải \(O(n^{1-\varepsilon})\) với bất kỳ \(\varepsilon>0\) cố định, vì \(n^\varepsilon/\log n\) tăng không bị chặn.

Nó cũng không phải \(\Theta(n\log^k n)\) với \(k\ge0\), và không lớn hơn \(n^{1+\varepsilon}\). Vì vậy ba trường hợp cổ điển đều không áp dụng.

Ta có thể giải bằng cây đệ quy. Giả sử \(n=2^L\). Ở mức \(i\), có \(2^i\) nút, mỗi nút có chi phí:

\[
\frac{n/2^i}{\log(n/2^i)}.
\]

Tổng chi phí mức:

\[
W_i
=
2^i\frac{n/2^i}{\log(n/2^i)}
=
\frac{n}{\log n-i\log2}.
\]

Đổi chỉ số từ mức gần gốc đến mức gần lá, tổng có dạng:

\[
n\left(
1+\frac12+\frac13+\cdots+\frac1L
\right)
\]

sai khác một hệ số hằng theo cơ số log. Vì \(H_L=\Theta(\log L)\), ta thu được:

\[
\boxed{T(n)=\Theta(n\log\log n)}.
\]

Ví dụ này cho thấy “không áp dụng được Master” không có nghĩa truy hồi không giải được. Nó chỉ có nghĩa cần một phương pháp khác hoặc một phiên bản mở rộng.

### 10.2. Kích thước các bài toán con không đồng đều

Xét:

\[
T(n)=T(n/2)+T(n/3)+n.
\]

Có hai nhánh, nhưng kích thước lần lượt là \(n/2\) và \(n/3\). Không tồn tại một hệ số \(b\) chung sao cho cả hai nhánh đều có kích thước \(n/b\).

Không thể đặt \(a=2\) và chọn một \(b\) tùy ý để dùng Master cổ điển. Có thể phân tích bằng cây đệ quy không cân bằng hoặc dùng định lý Akra–Bazzi với các giả định thích hợp.

### 10.3. Kích thước giảm một đơn vị

Xét:

\[
T(n)=T(n-1)+n.
\]

Kích thước bài toán con là \(n-1\), không phải \(n/b\) với \(b>1\) cố định. Khai triển trực tiếp:

\[
T(n)=T(1)+2+3+\cdots+n
=\Theta(n^2).
\]

Truy hồi này dễ giải, nhưng không thuộc dạng Master cổ điển.

### 10.4. Số nhánh phụ thuộc kích thước

Nếu:

\[
T(n)=nT(n/2)+f(n),
\]

số nhánh \(a=n\) không phải hằng số. Cây đệ quy có số nút tăng theo một quy luật khác; cần phân tích trực tiếp.

## 11. Phân biệt điều kiện đa thức và điều kiện đều đặn

Một lỗi phổ biến là cho rằng:

\[
f(n)=\Omega(n^{d+\varepsilon})
\]

đã đủ để kết luận \(T(n)=\Theta(f(n))\).

Điều kiện này nói rằng chi phí tại gốc lớn hơn hàm mốc theo một lũy thừa đa thức. Nhưng để tổng công việc các mức sau không vượt quá một hằng số nhân với chi phí gốc, ta còn cần:

\[
a f(n/b)\le c f(n)
\]

với \(c<1\).

### 11.1. Cách kiểm tra thực tế

Với một hàm \(f(n)\), hãy tính:

\[
R(n)=\frac{a f(n/b)}{f(n)}.
\]

Nếu có thể chứng minh:

\[
R(n)\le c<1
\]

từ một ngưỡng đủ lớn, điều kiện đều đặn được thỏa.

Ví dụ với \(f(n)=n^p\):

\[
R(n)
=
\frac{a(n/b)^p}{n^p}
=
\frac{a}{b^p}.
\]

Vì vậy điều kiện đều đặn đúng khi:

\[
a<b^p.
\]

Điều này tương ứng với \(p>\log_b a=d\), tức hàm \(f(n)=n^p\) lớn hơn hàm mốc một lũy thừa đa thức.

### 11.2. Không phải mọi hàm lớn đều đều đặn

Một hàm có thể tăng nhanh ở một số vùng rồi giảm tương đối mạnh ở các vùng khác. Khi đó, chỉ so sánh bậc tổng quát có thể không đủ để khống chế tỷ lệ giữa hai mức liên tiếp.

Nếu không chứng minh được điều kiện đều đặn, không được tự động dùng trường hợp 3. Hãy tính tổng chi phí theo mức hoặc dùng một định lý có điều kiện phù hợp hơn.

## 12. Xử lý dấu sàn, dấu trần và kích thước không phải lũy thừa

Trong mô hình lý tưởng, thường giả sử \(n\) là lũy thừa của \(b\) để cây có các mức bằng nhau. Mã thực tế thường xử lý mọi số nguyên dương.

Ví dụ:

\[
T(n)=2T(\lfloor n/2\rfloor)+\Theta(n).
\]

Khi \(n\) lẻ, hai nửa có thể khác nhau một đơn vị. Tuy nhiên, cả hai kích thước vẫn có bậc \(\Theta(n)\), và sau một số mức logarit, chúng đạt ngưỡng cơ sở.

Với các phép chia cân bằng, chi phí đều và điều kiện định lý được bảo đảm, việc làm tròn thường không thay đổi kết quả tiệm cận. Dù vậy, cần kiểm tra:

- Kích thước mỗi nhánh thực sự nhỏ hơn \(n\).
- Số nhánh không thay đổi theo \(n\).
- Độ sâu vẫn là \(\Theta(\log n)\).
- Chi phí \(f(n)\) và các phiên bản làm tròn có cùng bậc.
- Các trường hợp cơ sở bao phủ mọi kích thước nhỏ.

Không nên bỏ qua phép làm tròn nếu một nhánh có thể giữ nguyên kích thước hoặc nếu việc chia không còn cân bằng.

## 13. Định lý Master chỉ phân tích đại lượng trong truy hồi

Nếu \(T(n)\) là thời gian chạy, kết quả của định lý là cận thời gian. Nó không tự động cho biết:

- Bộ nhớ phụ trợ cực đại.
- Độ sâu ngăn xếp đệ quy.
- Tổng số byte cấp phát.
- Số lần đọc/ghi I/O.
- Thời gian hoàn thành trên nhiều bộ xử lý.

Ví dụ, với:

\[
T(n)=2T(n/2)+\Theta(n),
\]

thời gian là \(\Theta(n\log n)\). Nhưng độ sâu đệ quy là \(\Theta(\log n)\). Nếu mỗi mức chỉ giữ một lượng dữ liệu tuyến tính hoặc tái sử dụng bộ đệm, bộ nhớ có thể khác đáng kể so với thời gian.

Muốn phân tích bộ nhớ, cần lập một truy hồi hoặc mô hình sống của dữ liệu riêng. Muốn phân tích I/O, cần mô hình kích thước khối và bộ nhớ trong. Muốn phân tích song song, cần tách tổng công việc và độ dài đường găng.

## 14. Các ví dụ tổng hợp

### Ví dụ 1: \(T(n)=2T(n/2)+n\)

\[
d=\log_2 2=1.
\]

\(f(n)=\Theta(n^1)\), trường hợp 2 với \(k=0\):

\[
T(n)=\Theta(n\log n).
\]

### Ví dụ 2: \(T(n)=4T(n/2)+n\)

\[
d=\log_2 4=2.
\]

\(f(n)=O(n^{2-1})\), trường hợp 1:

\[
T(n)=\Theta(n^2).
\]

### Ví dụ 3: \(T(n)=2T(n/2)+n^2\)

\[
d=1,\qquad f(n)=\Omega(n^{1+1}).
\]

Điều kiện đều đặn đúng vì:

\[
2f(n/2)=\frac12f(n).
\]

Do đó:

\[
T(n)=\Theta(n^2).
\]

### Ví dụ 4: \(T(n)=3T(n/2)+n^2\)

\[
d=\log_2 3<2.
\]

\(f(n)\) lớn hơn \(n^d\) theo một lũy thừa đa thức. Điều kiện đều đặn có tỷ lệ \(3/4\), nên:

\[
T(n)=\Theta(n^2).
\]

### Ví dụ 5: \(T(n)=T(n/2)+1\)

\[
d=\log_2 1=0.
\]

\(f(n)=\Theta(1)\), trường hợp 2:

\[
T(n)=\Theta(\log n).
\]

## 15. Quy trình kiểm tra trước khi kết luận

Một lời giải áp dụng Master nên trình bày đủ các bước:

1. Ghi truy hồi và điều kiện cơ sở.
2. Xác nhận \(a\) là hằng số nguyên dương.
3. Xác nhận \(b>1\) là hằng số.
4. Kiểm tra các bài toán con có cùng kích thước \(n/b\), hoặc sai khác do làm tròn không ảnh hưởng bậc.
5. Xác định rõ \(f(n)\) là chi phí không đệ quy.
6. Tính \(d=\log_b a\).
7. So sánh \(f(n)\) với \(n^d\).
8. Nếu \(f(n)\) nhỏ hơn theo một lũy thừa đa thức, áp dụng trường hợp 1.
9. Nếu \(f(n)\) cùng bậc \(n^d\log^k n\), với \(k\ge0\), áp dụng trường hợp 2.
10. Nếu \(f(n)\) lớn hơn theo một lũy thừa đa thức, kiểm tra điều kiện đều đặn trước khi áp dụng trường hợp 3.
11. Nếu không trường hợp nào khớp, dùng cây đệ quy, khai triển hoặc một định lý mở rộng.
12. Ghi rõ kết luận áp dụng cho thời gian, bộ nhớ hay tài nguyên đang được mô hình hóa.

## 16. Những lỗi thường gặp

- **Chỉ nhìn hình thức truy hồi.** Có \(aT(n/b)\) trong biểu thức chưa đủ; phải kiểm tra các giả định.
- **Coi \(a,b\) là hằng số dù chúng phụ thuộc \(n\).** Khi đó công thức Master cổ điển không áp dụng trực tiếp.
- **Gộp các nhánh có kích thước khác nhau.** \(T(n/2)+T(n/3)\) không phải \(2T(n/b)\) với một \(b\) chung.
- **Tính sai số mũ tới hạn.** Phải dùng \(d=\log_b a\), không phải \(\log_a b\).
- **Nhầm \(f(n)\) với tổng công việc toàn cây.** \(f(n)\) chỉ là chi phí không đệ quy tại một nút.
- **Quên điều kiện cơ sở.** Cây phải dừng ở một ngưỡng cố định và chi phí lá phải được tính.
- **Áp dụng trường hợp 3 mà không kiểm tra đều đặn.** Điều kiện đa thức lớn hơn chưa đủ.
- **Cho rằng mọi hàm đều thuộc một trong ba trường hợp.** Có các hàm nằm giữa những lớp điều kiện, chẳng hạn \(n/\log n\).
- **Bỏ qua dấu sàn và dấu trần.** Cần chắc chắn kích thước thực tế giảm và điều kiện cơ sở bao phủ các trường hợp nhỏ.
- **Dùng kết quả thời gian để kết luận bộ nhớ.** Hai tài nguyên cần mô hình riêng.
- **Kết luận quá mạnh từ một giả thiết chưa nêu.** Nếu kích thước con chỉ gần \(n/b\) trong một số miền, phải ghi rõ điều kiện.

## 17. Bài tập tự kiểm tra

### Bài 1: Tính số mũ tới hạn

Cho:

\[
T(n)=9T(n/3)+n.
\]

Tính \(d\) và xác định trường hợp Master.

**Lời giải.**

\[
d=\log_3 9=2.
\]

Vì \(f(n)=n=O(n^{2-1})\), trường hợp 1 áp dụng:

\[
T(n)=\Theta(n^2).
\]

### Bài 2: Truy hồi sắp xếp trộn

Cho:

\[
T(n)=2T(n/2)+n.
\]

Xác định \(a,b,d,k\) và kết quả.

**Lời giải.** \(a=2\), \(b=2\), \(d=1\). Ta có \(f(n)=\Theta(n^1\log^0 n)\), nên \(k=0\), thuộc trường hợp 2:

\[
T(n)=\Theta(n\log n).
\]

### Bài 3: Kiểm tra đều đặn

Cho:

\[
T(n)=3T(n/2)+n^2.
\]

Chứng minh điều kiện đều đặn.

**Lời giải.** Ta có:

\[
3f(n/2)
=3(n/2)^2
=\frac34n^2
=\frac34f(n).
\]

Chọn \(c=3/4<1\). Vì \(d=\log_2 3<2\), \(f(n)\) lớn hơn hàm mốc theo một lũy thừa đa thức. Trường hợp 3 áp dụng:

\[
T(n)=\Theta(n^2).
\]

### Bài 4: Nhận diện truy hồi không thuộc dạng chuẩn

Có thể áp dụng Master cổ điển trực tiếp cho:

\[
T(n)=T(n/2)+T(n/3)+n
\]

không?

**Lời giải.** Không. Hai bài toán con có tỷ lệ giảm khác nhau, lần lượt là \(1/2\) và \(1/3\). Không có một hệ số \(b\) chung cho cả hai nhánh. Có thể dùng cây đệ quy hoặc định lý tổng quát hơn.

### Bài 5: Hàm nằm giữa các trường hợp

Cho:

\[
T(n)=2T(n/2)+\frac{n}{\log n}.
\]

Vì sao ba trường hợp cổ điển không áp dụng?

**Lời giải.** \(d=1\). Hàm \(n/\log n\) không nhỏ hơn \(n\) một lũy thừa đa thức cố định, không phải \(\Theta(n\log^k n)\) với \(k\ge0\), và cũng không lớn hơn \(n\) một lũy thừa đa thức. Vì vậy không khớp trường hợp nào. Cần dùng cây đệ quy; kết quả là \(\Theta(n\log\log n)\) với mô hình chia đôi chuẩn.

### Bài 6: Phân biệt thời gian và độ sâu

Với:

\[
T(n)=2T(n/2)+n,
\]

độ sâu đệ quy và thời gian chạy lần lượt là bao nhiêu?

**Lời giải.** Độ sâu là \(\Theta(\log n)\), vì kích thước giảm một nửa mỗi mức. Tổng thời gian là \(\Theta(n\log n)\), vì tổng công việc ở mỗi mức là \(\Theta(n)\) và có \(\Theta(\log n)\) mức.

### Bài 7: Kiểm tra giả định cơ sở

Nếu các lời gọi dừng khi \(n\le16\), thay vì chỉ khi \(n=1\), điều đó có làm thay đổi bậc tiệm cận không?

**Lời giải.** Không, miễn 16 là hằng số độc lập với \(n\), chi phí xử lý mọi đầu vào cơ sở bị chặn bởi hằng số, và các lời gọi tiếp tục giảm theo hệ số \(b>1\). Số mức vẫn là \(\Theta(\log n)\), còn số lá vẫn cùng bậc \(n^d\).

## 18. Kết luận

Định lý Master giải các truy hồi chia để trị có dạng \(T(n)=aT(n/b)+f(n)\) khi số nhánh và hệ số giảm là các hằng số, các bài toán con có cùng kích thước tiệm cận, chi phí cơ sở được kiểm soát và \(f(n)\) thỏa một trong ba nhóm điều kiện. Số mũ tới hạn \(d=\log_b a\) xác định quy mô công việc ở lá và là mốc để so sánh chi phí tại các nút trong.

Nếu \(f(n)\) nhỏ hơn \(n^d\) theo một lũy thừa đa thức, lá chi phối và thời gian là \(\Theta(n^d)\). Nếu \(f(n)\) cùng bậc \(n^d\log^k n\), mỗi mức đóng góp tương đương và tổng tạo thêm một thừa số log. Nếu \(f(n)\) lớn hơn theo một lũy thừa đa thức, cần kiểm tra điều kiện đều đặn để kết luận chi phí gốc chi phối.

Khi truy hồi có kích thước con không đồng đều, số nhánh thay đổi, hoặc \(f(n)\) nằm giữa các trường hợp, không nên ép công thức vào định lý. Hãy chuyển sang cây đệ quy, khai triển hoặc công cụ tổng quát hơn. Một kết luận tốt luôn nêu rõ giả định, điều kiện cơ sở và tài nguyên đang được phân tích.
