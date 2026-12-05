# Hàm sàn, hàm trần và xử lý số phần tử không chia hết

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Định nghĩa hàm sàn (floor) và hàm trần (ceiling) bằng bất đẳng thức.
- Tính đúng phần nguyên của một thương, kể cả khi thương âm.
- Dùng phép chia có dư để xử lý số phần tử không chia hết cho kích thước nhóm.
- Tính số khối, kích thước khối cuối và cách phân phối công việc cân bằng.
- Phân tích số lần lặp khi bước nhảy không chia hết miền chỉ số.
- Dùng floor và ceil trong phân hoạch đệ quy, cây tìm kiếm và cận tiệm cận.
- Tránh lỗi do quy ước chia số nguyên, tràn số và làm tròn dấu phẩy động.

## 1. Vì sao cần hàm sàn và hàm trần?

Trong thuật toán, dữ liệu thường được chia thành nhóm có kích thước cố định. Ví dụ:

- Chia 23 bản ghi thành các trang, mỗi trang chứa tối đa 5 bản ghi.
- Phân phối 100 tác vụ cho 6 bộ xử lý.
- Duyệt một mảng theo từng khối 8 phần tử.
- Chia một bài toán có \(n\) phần tử thành hai bài toán con gần bằng nhau.
- Tính số vòng lặp khi mỗi bước tăng chỉ số thêm \(k\).

Khi số phần tử không chia hết cho kích thước nhóm, ta cần quyết định làm gì với phần dư. Nếu chỉ dùng phép chia nguyên mà không xác định quy ước làm tròn, chương trình có thể bỏ sót phần tử cuối hoặc tạo thiếu một nhóm.

Hai hàm toán học giải quyết việc này là **hàm sàn** và **hàm trần**:

- Hàm sàn lấy số nguyên lớn nhất không vượt quá một số thực.
- Hàm trần lấy số nguyên nhỏ nhất không nhỏ hơn một số thực.

Chúng xuất hiện thường xuyên trong phân tích thuật toán vì nhiều đại lượng đếm được phải là số nguyên, trong khi phép chia hai kích thước có thể cho kết quả không nguyên.

## 2. Định nghĩa hàm sàn và hàm trần

Với số thực \(x\), hàm sàn của \(x\), ký hiệu \(\lfloor x\rfloor\), là số nguyên lớn nhất không vượt quá \(x\):

\[
\lfloor x\rfloor \leq x < \lfloor x\rfloor+1.
\]

Hàm trần của \(x\), ký hiệu \(\lceil x\rceil\), là số nguyên nhỏ nhất không nhỏ hơn \(x\):

\[
\lceil x\rceil-1 < x \leq \lceil x\rceil.
\]

Nói cách khác:

- Floor làm tròn xuống theo trục số.
- Ceiling làm tròn lên theo trục số.

Nếu \(x\) đã là số nguyên thì hai hàm cho cùng kết quả:

\[
\lfloor x\rfloor=\lceil x\rceil=x.
\]

Nếu \(x\) không nguyên thì:

\[
\lfloor x\rfloor < x < \lceil x\rceil
\]

và

\[
\lceil x\rceil=\lfloor x\rfloor+1.
\]

### Ví dụ với số dương

\[
\lfloor 4.2\rfloor=4,\qquad
\lceil 4.2\rceil=5.
\]

\[
\lfloor 7\rfloor=7,\qquad
\lceil 7\rceil=7.
\]

### Ví dụ với số âm

\[
\lfloor -2.3\rfloor=-3,\qquad
\lceil -2.3\rceil=-2.
\]

\[
\lfloor -5\rfloor=-5,\qquad
\lceil -5\rceil=-5.
\]

Điểm cần nhớ là floor không có nghĩa là bỏ phần thập phân. Với số âm, bỏ phần thập phân thường làm tròn về 0, trong khi floor làm tròn về phía âm vô hạn. Chẳng hạn, \(-2.3\) có floor là \(-3\), không phải \(-2\).

## 3. Một số tính chất hữu ích

Với mọi số thực \(x\), ta có:

\[
\lfloor x\rfloor \leq x \leq \lceil x\rceil.
\]

Và hai phép toán liên hệ với nhau qua phép đổi dấu:

\[
\lfloor -x\rfloor=-\lceil x\rceil,
\qquad
\lceil -x\rceil=-\lfloor x\rfloor.
\]

Ví dụ:

\[
\lfloor -3.7\rfloor=-4
=-\lceil 3.7\rceil.
\]

Nếu \(m\) là số nguyên thì:

\[
\lfloor x+m\rfloor=\lfloor x\rfloor+m,
\]

\[
\lceil x+m\rceil=\lceil x\rceil+m.
\]

Nếu \(a\leq b\), cả hai hàm đều bảo toàn thứ tự:

\[
\lfloor a\rfloor\leq\lfloor b\rfloor,
\qquad
\lceil a\rceil\leq\lceil b\rceil.
\]

Với \(n\) không âm và \(k\) là số nguyên dương, ta có thể dùng các hàm này để chuyển thương thực thành số nhóm nguyên. Ví dụ, số nhóm tối thiểu có sức chứa \(k\) để chứa \(n\) phần tử là \(\lceil n/k\rceil\).

### Floor và ceiling không phân phối tùy ý qua phép cộng

Không có đẳng thức tổng quát cho phép bỏ dấu floor hoặc ceiling qua phép cộng:

\[
\lfloor a+b\rfloor
\ne
\lfloor a\rfloor+\lfloor b\rfloor
\]

và

\[
\lceil a+b\rceil
\ne
\lceil a\rceil+\lceil b\rceil.
\]

Chẳng hạn, với \(a=b=0.6\):

\[
\lfloor a+b\rfloor=1,
\quad
\lfloor a\rfloor+\lfloor b\rfloor=0.
\]

Ta có các bất đẳng thức hữu ích:

\[
\lfloor a\rfloor+\lfloor b\rfloor
\leq \lfloor a+b\rfloor
\]

và

\[
\lceil a+b\rceil
\leq \lceil a\rceil+\lceil b\rceil.
\]

Những quan hệ này thường giúp chặn số lượng phần tử hoặc số bước trong chứng minh.

## 4. Phép chia có dư và cách viết floor, ceiling bằng số nguyên

Với hai số nguyên \(n\geq 0\) và \(k>0\), phép chia Euclid cho ta hai số nguyên \(q,r\) sao cho:

\[
n=qk+r,\qquad 0\leq r<k.
\]

Trong đó:

\[
q=\left\lfloor\frac{n}{k}\right\rfloor,
\qquad
r=n\bmod k.
\]

- \(q\) là số nhóm đầy đủ có đúng \(k\) phần tử.
- \(r\) là số phần tử còn dư sau khi lấy các nhóm đầy đủ.

Số nhóm cần thiết nếu mỗi nhóm chứa tối đa \(k\) phần tử là:

\[
\left\lceil\frac{n}{k}\right\rceil
=
\begin{cases}
q, & r=0,\\
q+1, & r>0.
\end{cases}
\]

Có thể viết gọn:

\[
\left\lceil\frac{n}{k}\right\rceil
=
\left\lfloor\frac{n}{k}\right\rfloor
+
\begin{cases}
0,&n\bmod k=0,\\
1,&n\bmod k\ne 0.
\end{cases}
\]

Với số nguyên không âm, công thức lập trình phổ biến là:

~~~text
groups = n / k
if n % k != 0:
    groups = groups + 1
~~~

Ở đây phép chia nguyên \(n/k\) cho kết quả floor vì \(n\) không âm và \(k\) dương.

Một cách viết toán học quen thuộc khác là:

\[
\left\lceil\frac{n}{k}\right\rceil
=
\left\lfloor\frac{n+k-1}{k}\right\rfloor.
\]

Công thức này tiện để suy luận, nhưng trong chương trình có kiểu số nguyên giới hạn, phép cộng \(n+k-1\) có thể bị tràn. Cách chia rồi kiểm tra phần dư thường an toàn hơn khi \(n\) và \(k\) gần giới hạn kiểu dữ liệu.

### Ví dụ: 23 phần tử, mỗi nhóm tối đa 5 phần tử

Ta có:

\[
23=4\cdot 5+3.
\]

Vì vậy:

- Có 4 nhóm đầy đủ, mỗi nhóm 5 phần tử.
- Còn 3 phần tử.
- Cần thêm một nhóm cuối.

Tổng số nhóm là:

\[
\left\lceil\frac{23}{5}\right\rceil
=4+1=5.
\]

Nếu dùng floor, ta nhận được 4 nhóm và bỏ sót 3 phần tử. Floor chỉ đếm nhóm đầy đủ; ceiling đếm số nhóm cần để chứa tất cả phần tử.

### Trường hợp chia hết

Với \(n=25\), \(k=5\):

\[
25=5\cdot5+0,
\qquad
\left\lceil\frac{25}{5}\right\rceil=5.
\]

Không có nhóm dư, nên floor và ceiling bằng nhau.

### Trường hợp ít phần tử hơn sức chứa

Với \(n=3\), \(k=8\):

\[
\left\lceil\frac{3}{8}\right\rceil=1.
\]

Ta vẫn cần một nhóm để chứa ba phần tử. Không được dùng floor vì \(\lfloor 3/8\rfloor=0\).

Nếu \(n=0\), số nhóm cần thiết là 0. Công thức ceiling cũng cho kết quả này khi \(k>0\).

## 5. Kích thước nhóm cuối và cách chia đều công việc

Không phải lúc nào ta cũng chỉ cần biết số nhóm. Đôi khi cần xác định kích thước của từng nhóm.

Với \(n\) phần tử được chia thành các nhóm có sức chứa tối đa \(k\), số nhóm là:

\[
g=\left\lceil\frac{n}{k}\right\rceil.
\]

Nếu \(n>0\), kích thước nhóm cuối là:

\[
last=n-k(g-1).
\]

Một cách khác là dùng phần dư:

\[
last=
\begin{cases}
k,&n\bmod k=0,\\
n\bmod k,&n\bmod k\ne 0.
\end{cases}
\]

Ví dụ, chia 23 phần tử thành các nhóm có tối đa 5 phần tử:

| Nhóm | Phần tử | Kích thước |
|---|---|---:|
| 1 | 1–5 | 5 |
| 2 | 6–10 | 5 |
| 3 | 11–15 | 5 |
| 4 | 16–20 | 5 |
| 5 | 21–23 | 3 |

Nhóm cuối nhỏ hơn các nhóm trước nhưng không có phần tử nào bị bỏ sót.

### Chia đều cho đúng \(p\) bộ xử lý

Một bài toán khác là chia \(n\) công việc cho đúng \(p\) bộ xử lý sao cho tải công việc cân bằng nhất. Đặt:

\[
q=\left\lfloor\frac{n}{p}\right\rfloor,
\qquad
r=n\bmod p.
\]

Ta phân công:

- \(r\) bộ xử lý nhận \(q+1\) công việc.
- \(p-r\) bộ xử lý còn lại nhận \(q\) công việc.

Khi đó tổng số công việc là:

\[
r(q+1)+(p-r)q=pq+r=n.
\]

Số công việc giữa hai bộ xử lý bất kỳ chênh lệch nhiều nhất 1.

Ví dụ, chia 23 công việc cho 5 bộ xử lý:

\[
q=\lfloor 23/5\rfloor=4,\qquad r=3.
\]

Ba bộ xử lý nhận 5 công việc, hai bộ xử lý nhận 4 công việc. Tổng là \(3\cdot5+2\cdot4=23\).

Nếu \(n<p\), một số bộ xử lý nhận 0 công việc. Đây là kết quả hợp lệ khi ta có đúng \(p\) bộ xử lý nhưng ít công việc hơn số bộ xử lý.

## 6. Số khối và chỉ số khối trong mảng

Khi xử lý mảng theo từng khối có kích thước \(B\), ta thường cần ánh xạ một chỉ số phần tử sang khối chứa nó.

Giả sử mảng đánh chỉ số từ 0 và \(B>0\). Với phần tử ở chỉ số \(i\):

\[
block(i)=\left\lfloor\frac{i}{B}\right\rfloor,
\qquad
offset(i)=i\bmod B.
\]

Trong đó:

- \(block(i)\) là số hiệu khối.
- \(offset(i)\) là vị trí của phần tử bên trong khối.

Ví dụ với \(B=4\):

| Chỉ số phần tử \(i\) | Khối | Vị trí trong khối |
|---:|---:|---:|
| 0 | 0 | 0 |
| 1 | 0 | 1 |
| 2 | 0 | 2 |
| 3 | 0 | 3 |
| 4 | 1 | 0 |
| 5 | 1 | 1 |
| 8 | 2 | 0 |
| 9 | 2 | 1 |

Nếu mảng có \(n\) phần tử, số khối cần xử lý là:

\[
blocks=\left\lceil\frac{n}{B}\right\rceil.
\]

Ví dụ \(n=10\), \(B=4\), số khối là 3. Hai khối đầu có 4 phần tử, khối cuối có 2 phần tử.

Nếu dùng chỉ số bắt đầu từ 1, công thức ánh xạ thay đổi:

\[
block(i)=\left\lfloor\frac{i-1}{B}\right\rfloor,
\qquad
offset(i)=(i-1)\bmod B.
\]

Đây là lý do cần thống nhất quy ước chỉ số. Dùng công thức dành cho chỉ số bắt đầu từ 0 trên mảng bắt đầu từ 1 có thể tạo lỗi lệch khối.

## 7. Hàm sàn và hàm trần trong vòng lặp

Xét vòng lặp:

~~~text
for i = 0; i < n; i = i + k:
    process(i)
~~~

với \(n\geq0\), \(k>0\). Các giá trị của \(i\) là:

\[
0,k,2k,3k,\ldots
\]

Vòng lặp chạy khi \(jk<n\). Số nguyên \(j\) không âm thỏa điều kiện là:

\[
j=0,1,\ldots,\left\lceil\frac{n}{k}\right\rceil-1
\]

nếu \(n>0\). Do đó, số lần lặp là:

\[
iterations=\left\lceil\frac{n}{k}\right\rceil.
\]

Ví dụ \(n=17\), \(k=5\), các chỉ số được xử lý là 0, 5, 10, 15. Vòng lặp có 4 lần chạy, đúng bằng:

\[
\left\lceil\frac{17}{5}\right\rceil=4.
\]

Nếu dùng \(\lfloor n/k\rfloor=3\), ta sẽ đếm thiếu lần lặp cuối.

### Vòng lặp bắt đầu từ 1

Với vòng lặp:

~~~text
for i = 1; i <= n; i = i + k:
    process(i)
~~~

các giá trị được xử lý là \(1,1+k,1+2k,\ldots\), miễn là không vượt quá \(n\). Với \(n\geq1\), số lần lặp vẫn là:

\[
\left\lceil\frac{n}{k}\right\rceil.
\]

Nếu miền bắt đầu từ \(a\) và kết thúc tại \(b\), với \(a\leq b\), bước nhảy \(k>0\), số lần lặp là:

\[
\left\lfloor\frac{b-a}{k}\right\rfloor+1.
\]

Ta dùng floor vì chỉ đếm các bước nhảy hoàn chỉnh không vượt quá \(b-a\).

Ví dụ, từ 3 đến 20 với bước nhảy 6, các giá trị là 3, 9, 15. Số lần lặp:

\[
\left\lfloor\frac{20-3}{6}\right\rfloor+1
=\lfloor 17/6\rfloor+1
=2+1=3.
\]

### Cẩn thận với bước nhảy ở cuối miền

Một vòng lặp tăng chỉ số bằng cách cộng \(k\) có thể gặp tràn số nếu chỉ số gần giới hạn kiểu số nguyên. Trong chương trình cần xử lý kích thước rất lớn, có thể tính biên cuối của từng khối bằng phép lấy giá trị nhỏ hơn giữa giới hạn mảng và vị trí bắt đầu cộng kích thước khối, đồng thời tránh phép cộng vượt miền biểu diễn.

Một cách tổ chức an toàn hơn là tính số phần tử còn lại rồi lấy kích thước khối kế tiếp:

~~~text
start = 0
while start < n:
    count = min(k, n - start)
    process_range(start, start + count)
    start = start + count
~~~

Ở đây \(n-start\) không âm nếu bất biến \(0\leq start\leq n\) được duy trì. Cách viết này cũng làm rõ khối cuối có thể nhỏ hơn \(k\).

## 8. Floor và ceiling khi chia bài toán đệ quy

Trong thuật toán chia để trị, kích thước bài toán thường không chia hết cho số phần bằng nhau. Ta có thể chia thành các phần có kích thước floor và ceiling để bảo đảm không mất phần tử.

Ví dụ, chia một mảng \(n\) phần tử thành hai nửa:

\[
n_1=\left\lfloor\frac{n}{2}\right\rfloor,
\qquad
n_2=\left\lceil\frac{n}{2}\right\rceil.
\]

Ta luôn có:

\[
n_1+n_2=n
\]

và

\[
|n_1-n_2|\leq1.
\]

Nếu \(n=9\), hai nửa có kích thước 4 và 5. Nếu \(n=10\), hai nửa đều có kích thước 5.

### Ví dụ trong sắp xếp trộn

Sắp xếp trộn chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn kết quả. Với \(n\) không phải lũy thừa của 2, hai bài toán con có kích thước floor và ceiling:

\[
T(n)=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)
+\Theta(n).
\]

Số hạng \(\Theta(n)\) là chi phí trộn hai nửa. Dù hai kích thước con đôi khi khác nhau một phần tử, độ sâu cây đệ quy vẫn là \(O(\log n)\), và tổng chi phí vẫn là \(\Theta(n\log n)\).

Nếu chỉ viết \(T(n)=2T(n/2)+\Theta(n)\), ta đang dùng một dạng xấp xỉ tiện lợi. Dạng floor/ceil diễn tả chính xác hơn kích thước nguyên của các bài toán con.

### Chiều cao cây chia đôi

Nếu mỗi bước chia một tập có \(n\) phần tử thành hai phần gần bằng nhau cho đến khi mỗi phần còn một phần tử, số tầng chia tối đa là:

\[
h=\lceil\log_2 n\rceil
\]

với \(n\geq1\). Ví dụ, 9 phần tử cần tối đa 4 lần chia trên một đường từ gốc đến lá vì:

\[
\lceil\log_2 9\rceil=4.
\]

Khi \(n\) là lũy thừa của 2, logarit đã là số nguyên và không cần làm tròn. Khi \(n\) nằm giữa hai lũy thừa liên tiếp, ceiling bảo đảm ta có đủ tầng để giảm kích thước xuống 1.

## 9. Floor và ceiling trong phân tích tiệm cận

Floor và ceiling thường không làm thay đổi bậc tiệm cận khi đối số tăng đủ lớn. Từ định nghĩa:

\[
x-1<\lfloor x\rfloor\leq x
\]

và

\[
x\leq\lceil x\rceil<x+1.
\]

Do đó, hai hàm chỉ khác đối số của chúng ít hơn 1.

Với \(n\) tăng và \(k>0\) cố định:

\[
\left\lfloor\frac{n}{k}\right\rfloor
=\Theta(n),
\qquad
\left\lceil\frac{n}{k}\right\rceil
=\Theta(n).
\]

Nếu \(k\) cũng thay đổi theo \(n\), cần giữ \(k\) trong biểu thức. Với \(n\geq k>0\):

\[
\left\lceil\frac{n}{k}\right\rceil
=\Theta\left(\frac{n}{k}\right).
\]

Điều kiện \(n\geq k\) quan trọng. Nếu \(0<n<k\), ceiling bằng 1 trong khi \(n/k<1\), nên không thể kết luận hai đại lượng cùng bậc trên toàn bộ miền \(n,k>0\) mà không nêu điều kiện.

Trong nhiều phân tích, ta có thể thay \(\lceil n/2\rceil\) bằng \(n/2\) để áp dụng định lý hoặc rút gọn biểu thức. Nhưng khi chứng minh tính đúng đắn của chỉ số, phân hoạch hoặc số nhóm, cần giữ floor/ceil chính xác.

## 10. Chia số âm: floor khác phép cắt về 0

Trong toán học, floor luôn làm tròn về phía âm vô hạn. Nhưng nhiều ngôn ngữ lập trình định nghĩa phép chia số nguyên bằng cách cắt phần thập phân về 0.

Ví dụ, với phép chia cho số dương 5:

| Biểu thức | Floor division | Cắt về 0 |
|---|---:|---:|
| \(-17/5\) | \(-4\) | \(-3\) |
| \(-12/5\) | \(-3\) | \(-2\) |
| \(17/5\) | \(3\) | \(3\) |

Một số ngôn ngữ dùng phép chia làm tròn xuống cho toán tử chia nguyên; một số ngôn ngữ phổ biến như C, C++ và Java cắt thương về 0. Vì vậy, cùng biểu thức mã nguồn có thể cần xử lý khác nhau khi số âm xuất hiện.

### Ví dụ về chỉ số âm

Giả sử ta muốn ánh xạ tọa độ nguyên \(i\) vào khối kích thước \(B=5\), trong đó khối số 0 chứa các tọa độ 0 đến 4, khối số -1 chứa các tọa độ -5 đến -1.

Với \(i=-1\), phép chia theo floor cho:

\[
\left\lfloor-\frac{1}{5}\right\rfloor=-1.
\]

Đó là khối đúng. Nếu ngôn ngữ cắt về 0, kết quả chia nguyên là 0 và phần tử bị xếp nhầm vào khối 0.

Vì vậy, khi xử lý tọa độ âm, phân hoạch không gian, chỉ số dịch chuyển hoặc cửa sổ thời gian trước mốc 0, phải chọn đúng quy ước chia.

### Điều chỉnh thương cắt về 0 thành floor

Giả sử \(a\) là số nguyên, \(b>0\), và ngôn ngữ cung cấp thương cắt về 0 \(q_0\) cùng số dư \(r_0\):

\[
a=q_0b+r_0.
\]

Nếu \(a<0\) và \(r_0\ne0\), thương floor nhỏ hơn thương cắt về 0 một đơn vị:

\[
\lfloor a/b\rfloor=q_0-1.
\]

Trong các trường hợp còn lại, floor bằng \(q_0\).

Tương tự, ceiling có thể được tính từ thương cắt về 0:

- Nếu \(a>0\) và \(r_0\ne0\), cộng 1 vào thương.
- Nếu không, giữ nguyên thương.

Trong chương trình thực tế, nên ưu tiên hàm chia floor hoặc hàm ceiling đã được thư viện/ngôn ngữ cung cấp và hiểu rõ hợp đồng của chúng. Khi tự điều chỉnh, phải kiểm tra cả quy ước dấu của phép lấy dư.

## 11. Tránh lỗi tràn số và làm tròn dấu phẩy động

### Tràn trong công thức cộng trước khi chia

Công thức:

\[
\left\lceil\frac{n}{k}\right\rceil
=
\left\lfloor\frac{n+k-1}{k}\right\rfloor
\]

đúng trong toán học với \(n\geq0\), \(k>0\). Nhưng nếu \(n\) và \(k\) là số nguyên có giới hạn, phép tính \(n+k-1\) có thể vượt giá trị tối đa trước khi phép chia diễn ra.

Ví dụ, nếu kiểu số nguyên chỉ biểu diễn đến \(M\), và \(n\) gần \(M\), phép cộng \(k-1\) có thể tràn dù kết quả số nhóm vẫn nhỏ hơn hoặc bằng \(M\).

Cách tính:

~~~text
groups = n / k
if n % k != 0:
    groups = groups + 1
~~~

tránh phép cộng \(n+k-1\) và phù hợp cho \(n\geq0\), \(k>0\), nếu phép chia và phép lấy dư được định nghĩa theo quy ước tương ứng.

### Không nên dùng số thực cho phép chia nguyên chính xác

Có thể tính số nhóm bằng cách chuyển sang số thực rồi gọi hàm ceiling:

~~~text
groups = ceil(n / k)
~~~

Cách này có thể gặp vấn đề nếu phép chuyển đổi hoặc phép chia dấu phẩy động làm tròn sai gần một số nguyên. Với các số nguyên rất lớn, kiểu dấu phẩy động không biểu diễn chính xác mọi số nguyên.

Nếu chỉ cần số nhóm nguyên, dùng phép chia nguyên và phần dư thường chính xác hơn. Hàm ceil dấu phẩy động thích hợp khi đầu vào thực sự là số thực và sai số biểu diễn đã được xem xét.

### Kiểm tra mẫu số

Mọi phép chia trong các công thức trên đều yêu cầu \(k>0\). Nếu \(k=0\), số nhóm không được xác định. Trong chương trình, cần kiểm tra điều kiện này trước khi chia để tránh lỗi chia cho 0.

Với số lượng phần tử, \(n\) thường phải không âm. Nếu đầu vào âm, cần từ chối hoặc định nghĩa rõ ý nghĩa trước khi áp dụng công thức đếm nhóm.

## 12. Quy trình chọn floor hay ceiling

Khi gặp phép chia trong bài toán đếm, hãy hỏi:

1. **Ta đang đếm nhóm đầy đủ hay số nhóm cần có?** Nhóm đầy đủ thường dùng floor; số nhóm tối thiểu để chứa mọi phần tử thường dùng ceiling.
2. **Có cần giữ phần dư không?** Nếu có, dùng phép chia và phép lấy dư thay vì chỉ giữ thương.
3. **Có chấp nhận nhóm cuối nhỏ hơn không?** Nếu có, ceiling thường phù hợp để tính số nhóm.
4. **Miền giá trị có số âm không?** Nếu có, phải kiểm tra quy ước chia của ngôn ngữ.
5. **Kiểu số nguyên có thể tràn không?** Tránh công thức cộng trước khi chia nếu phép cộng có nguy cơ vượt giới hạn.
6. **Đối số là số nguyên hay số thực?** Dùng phép toán chính xác phù hợp với loại dữ liệu.
7. **Ta cần số đếm chính xác hay chỉ cần bậc tiệm cận?** Với cận tiệm cận có thể rút gọn floor/ceil khi điều kiện phù hợp, nhưng không được bỏ chúng trong phép tính biên.

Một cách diễn giải hữu ích là: floor thường đếm số lần hoàn tất trọn vẹn một khoảng; ceiling thường đếm số khoảng cần mở ra để bao phủ toàn bộ miền.

## 13. Các lỗi thường gặp

- **Dùng floor để tính số nhóm cần thiết.** Phần dư sẽ bị bỏ sót nếu không tạo nhóm cuối.
- **Dùng ceiling để đếm số nhóm đầy đủ.** Kết quả có thể thừa một nhóm khi còn phần dư.
- **Nhầm floor với cắt về 0.** Hai quy ước khác nhau với thương âm.
- **Dùng công thức \((n+k-1)/k\) mà không xét tràn số.** Phép cộng trung gian có thể vượt giới hạn kiểu dữ liệu.
- **Chia cho 0 hoặc dùng kích thước nhóm âm.** Các công thức đếm nhóm yêu cầu \(k>0\).
- **Quên trường hợp \(n=0\).** Không có phần tử thì số nhóm cần thiết là 0.
- **Nhầm chỉ số bắt đầu từ 0 với chỉ số bắt đầu từ 1.** Công thức tính khối và độ lệch phải thay đổi tương ứng.
- **Bỏ qua nhóm cuối nhỏ hơn.** Vòng lặp xử lý khối cần giới hạn số phần tử thực tế còn lại.
- **Thay floor/ceil bằng số thực thiếu chính xác.** Với số nguyên lớn, phép toán số nguyên thường đáng tin cậy hơn.
- **Rút gọn tiệm cận quá sớm.** Floor/ceil có thể không ảnh hưởng bậc tăng nhưng vẫn quyết định tính đúng đắn của số lượng và chỉ số.

## 14. Tự kiểm tra

### Câu 1

Có 41 phần tử, mỗi nhóm chứa tối đa 8 phần tử. Cần bao nhiêu nhóm và nhóm cuối có bao nhiêu phần tử?

**Đáp án:** \(41=5\cdot8+1\), nên cần \(\lceil41/8\rceil=6\) nhóm. Năm nhóm đầu có 8 phần tử, nhóm cuối có 1 phần tử.

### Câu 2

Chia 29 công việc cho 4 bộ xử lý sao cho số công việc giữa các bộ xử lý chênh lệch nhiều nhất 1. Mỗi bộ xử lý nhận bao nhiêu công việc?

**Đáp án:** \(q=\lfloor29/4\rfloor=7\), \(r=29\bmod4=1\). Một bộ xử lý nhận 8 công việc, ba bộ xử lý còn lại nhận 7 công việc.

### Câu 3

Vòng lặp bắt đầu từ 0, tăng 6 mỗi lần và chạy khi chỉ số nhỏ hơn 20. Có bao nhiêu lần lặp?

**Đáp án:** Các chỉ số là 0, 6, 12, 18. Số lần lặp là \(\lceil20/6\rceil=4\).

### Câu 4

Trong một ngôn ngữ có phép chia số nguyên cắt về 0, biểu thức chia \(-17/5\) cho kết quả \(-3\). Floor của thương này là bao nhiêu?

**Đáp án:** \(\lfloor-17/5\rfloor=-4\), vì \(-4\leq-3.4<-3\). Kết quả cắt về 0 không phải floor.

### Câu 5

Một mảng đánh chỉ số từ 0 có 18 phần tử, chia thành các khối kích thước 7. Phần tử ở chỉ số 16 thuộc khối nào và ở vị trí nào trong khối?

**Đáp án:** \(block=\lfloor16/7\rfloor=2\), \(offset=16\bmod7=2\). Đây là phần tử thứ ba nếu đếm vị trí trong khối từ 1.

## Kết luận

Hàm sàn và hàm trần chuyển các thương thành số nguyên theo hai mục đích khác nhau: floor đếm phần hoàn tất, còn ceiling thường đếm số nhóm hoặc số bước cần thiết để bao phủ toàn bộ dữ liệu. Khi xử lý số phần tử không chia hết, phép chia có dư cho biết số nhóm đầy đủ và phần còn lại; kết hợp với ceiling giúp tránh bỏ sót nhóm cuối. Trong phân tích thuật toán, các hàm này còn mô tả kích thước bài toán con, số vòng lặp và chiều cao cây đệ quy. Để triển khai chính xác, cần chú ý quy ước chia số âm, tràn số, chỉ số bắt đầu và sai số dấu phẩy động.
