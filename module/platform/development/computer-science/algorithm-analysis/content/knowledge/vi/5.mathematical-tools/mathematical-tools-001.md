# Lũy thừa, logarit và các quy tắc biến đổi cần dùng

Lũy thừa và logarit xuất hiện thường xuyên khi phân tích thuật toán. Lũy thừa mô tả sự tăng trưởng theo cấp số nhân, chẳng hạn số phần tử tăng gấp đôi sau mỗi bước. Logarit trả lời câu hỏi ngược lại: cần bao nhiêu lần nhân đôi hoặc chia đôi để đạt một quy mô cho trước?

Hai phép toán này là phép toán ngược của nhau. Nắm vững các quy tắc biến đổi giúp ta rút gọn biểu thức, giải phương trình đơn giản và nhận diện độ phức tạp như \(O(\log n)\), \(O(n\log n)\) hay \(O(2^n)\). Bài học này hệ thống các quy tắc cần dùng, kèm điều kiện áp dụng và ví dụ gắn với vòng lặp, tìm kiếm và thuật toán đệ quy.

## 1. Lũy thừa và các quy tắc cơ bản

Với cơ số \(a\) và số mũ nguyên dương \(k\), lũy thừa \(a^k\) là tích của \(k\) thừa số bằng \(a\):

\[
a^k=\underbrace{a\cdot a\cdots a}_{k\text{ thừa số}}.
\]

Ví dụ, \(2^4=2\cdot2\cdot2\cdot2=16\). Trong phân tích thuật toán, \(2^k\) thường biểu diễn số trạng thái hoặc số phần tử tăng gấp đôi sau \(k\) bước.

Với \(a\ne0\), ta mở rộng số mũ về số nguyên bằng các quy tắc:

\[
a^0=1,\qquad a^{-k}=\frac{1}{a^k}.
\]

Với \(a>0\), lũy thừa còn được mở rộng cho số mũ thực. Trong phạm vi bài học, các quy tắc sau được sử dụng với những biểu thức có nghĩa; đặc biệt, khi cần biến đổi logarit thực, cơ số và đối số phải thỏa điều kiện xác định ở phần sau.

### Các quy tắc nhân, chia và lũy thừa của lũy thừa

Với \(a>0\) và \(m,n\) là số thực (hoặc với số mũ nguyên trên miền mà các lũy thừa đều xác định):

\[
a^m\cdot a^n=a^{m+n}.
\]

Khi chia hai lũy thừa cùng cơ số:

\[
\frac{a^m}{a^n}=a^{m-n},\qquad a\ne0.
\]

Khi nâng một lũy thừa lên lũy thừa khác:

\[
(a^m)^n=a^{mn}.
\]

Với \(a,b>0\) và cùng số mũ thực:

\[
a^n b^n=(ab)^n.
\]

Với \(a,b>0\), ta cũng có:

\[
\frac{a^n}{b^n}=\left(\frac{a}{b}\right)^n.
\]

Ví dụ:

\[
2^3\cdot2^5=2^{3+5}=2^8=256.
\]

Và:

\[
(3^2)^4=3^{2\cdot4}=3^8.
\]

Các quy tắc này cho phép rút gọn biểu thức tăng trưởng. Chẳng hạn, \(2^n\cdot2^n=2^{2n}=4^n\), còn \(8^n=(2^3)^n=2^{3n}\).

### Những phép biến đổi không được phép

Số mũ không phân phối qua phép cộng:

\[
(a+b)^n\ne a^n+b^n
\]

nói chung. Ví dụ, \((2+3)^2=25\), trong khi \(2^2+3^2=13\).

Tương tự, không thể gộp tổng hai lũy thừa cùng cơ số bằng cách cộng số mũ:

\[
a^m+a^n\ne a^{m+n}
\]

nói chung. Chẳng hạn, \(2^2+2^3=12\), còn \(2^{2+3}=32\).

Khi rút gọn biểu thức, chỉ áp dụng quy tắc cho đúng cấu trúc nhân, chia hoặc lũy thừa; không chuyển quy tắc của phép nhân sang phép cộng.

## 2. Căn và số mũ phân số

Căn bậc \(q\) của một số không âm \(a\), với \(q\) là số nguyên dương, là số không âm mà khi nâng lên lũy thừa \(q\) cho kết quả \(a\). Với \(a>0\):

\[
a^{1/q}=\sqrt[q]{a}.
\]

Từ đó, với \(a>0\) và số nguyên \(p,q\), \(q>0\):

\[
a^{p/q}=\sqrt[q]{a^p}.
\]

Ví dụ:

\[
16^{1/2}=\sqrt{16}=4,\qquad
8^{2/3}=(\sqrt[3]{8})^2=4.
\]

Trong phân tích thuật toán, căn bậc hai xuất hiện khi chia dữ liệu thành các nhóm cỡ \(\sqrt n\), khi phân tích thuật toán sàng hoặc khi so sánh các tốc độ tăng trưởng. Có thể viết:

\[
\sqrt n=n^{1/2}.
\]

Nhờ cách viết này, ta so sánh \(n^{1/2}\), \(n\) và \(n^2\) như các hàm lũy thừa của cùng biến.

## 3. Logarit là phép toán ngược của lũy thừa

Với cơ số \(b>0\), \(b\ne1\) và đối số \(x>0\), logarit cơ số \(b\) của \(x\) là số \(y\) thỏa mãn:

\[
\log_b x=y\quad\Longleftrightarrow\quad b^y=x.
\]

Nói cách khác, \(\log_b x\) cho biết cần nâng \(b\) lên số mũ nào để thu được \(x\).

Ví dụ:

\[
\log_2 8=3
\]

vì \(2^3=8\), và:

\[
\log_{10}1000=3
\]

vì \(10^3=1000\).

Hai trường hợp đặc biệt thường gặp:

- \(\log_2 n\): logarit cơ số 2, thường xuất hiện khi liên tục chia đôi dữ liệu.
- \(\ln n=\log_e n\): logarit tự nhiên, có cơ số \(e\approx2.71828\), thường xuất hiện trong giải tích và xác suất.

Trong nhiều tài liệu phân tích thuật toán, ký hiệu \(\log n\) được dùng mà không ghi cơ số. Khi so sánh độ phức tạp tiệm cận, cơ số thường được xem là hằng số lớn hơn 1 nên có thể bỏ qua, vì các logarit khác cơ số chỉ khác nhau một hệ số hằng số. Nếu cần tính số bước cụ thể, phải ghi rõ cơ số.

### Giá trị logarit cơ bản

Với \(b>0\), \(b\ne1\):

\[
\log_b 1=0,\qquad \log_b b=1.
\]

Vì \(b^0=1\) và \(b^1=b\).

Ngoài ra:

\[
\log_b(b^x)=x,\qquad b^{\log_b x}=x
\]

với các điều kiện xác định tương ứng. Đây là hai phép rút gọn trực tiếp từ định nghĩa.

Ví dụ, nếu \(2^k=64\), ta có \(k=\log_2 64=6\).

## 4. Các quy tắc biến đổi logarit

Với \(b>0\), \(b\ne1\), và \(x,y>0\), các quy tắc sau giúp biến đổi biểu thức logarit.

### Logarit của tích

\[
\log_b(xy)=\log_b x+\log_b y.
\]

Ví dụ:

\[
\log_2(8\cdot4)=\log_2 8+\log_2 4=3+2=5.
\]

### Logarit của thương

\[
\log_b\left(\frac{x}{y}\right)
=\log_b x-\log_b y.
\]

Ví dụ:

\[
\log_2\left(\frac{32}{4}\right)
=\log_2 32-\log_2 4=5-2=3.
\]

### Logarit của lũy thừa

Với số thực \(r\):

\[
\log_b(x^r)=r\log_b x,\qquad x>0.
\]

Ví dụ:

\[
\log_2(n^3)=3\log_2 n
\]

với \(n>0\).

Quy tắc này đặc biệt hữu ích khi rút gọn các biểu thức như \(\log(n^k)\) hoặc khi đưa số mũ xuống phía trước logarit.

### Đổi cơ số

Với \(b,c>0\), \(b\ne1\), \(c\ne1\) và \(x>0\):

\[
\log_b x=\frac{\log_c x}{\log_c b}.
\]

Một dạng thường dùng là:

\[
\log_b x=\frac{\ln x}{\ln b}
=\frac{\log_2 x}{\log_2 b}.
\]

Ví dụ:

\[
\log_4 64=\frac{\log_2 64}{\log_2 4}
=\frac{6}{2}=3.
\]

Đổi cơ số cho phép dùng máy tính có nút \(\ln\) hoặc \(\log_{10}\) để tính logarit với cơ số bất kỳ.

### Đảo cơ số và logarit lồng nhau

Với \(b>0\), \(b\ne1\), \(x>0\), \(x\ne1\):

\[
\log_b x=\frac{1}{\log_x b}
\]

khi các cơ số hợp lệ. Ngoài ra:

\[
\log_a(\log_b x)
\]

là logarit của giá trị \(\log_b x\), chỉ xác định trong số thực khi \(\log_b x>0\). Không thể tự ý bỏ dấu ngoặc hoặc gộp hai lớp logarit thành một logarit đơn.

## 5. Tính đơn điệu và so sánh lũy thừa, logarit

Tính đơn điệu cho phép so sánh hai biểu thức mà không cần tính giá trị chính xác.

- Nếu \(b>1\), hàm \(b^x\) tăng theo \(x\), và hàm \(\log_b x\) tăng theo \(x>0\).
- Nếu \(0<b<1\), hàm \(b^x\) giảm theo \(x\), và hàm \(\log_b x\) giảm theo \(x>0\).

Trong phân tích thuật toán, cơ số thường lớn hơn 1, nên các quy tắc tăng trưởng quen thuộc được áp dụng.

Ví dụ, với \(n>1\):

\[
\log_2 n < n < 2^n
\]

khi \(n\) đủ lớn (và bất đẳng thức này đúng với các số nguyên \(n\ge2\)). Điều này cho thấy logarit tăng chậm hơn hàm tuyến tính, còn hàm mũ tăng nhanh hơn hàm tuyến tính.

### Đưa hai lũy thừa về cùng cơ số

Để so sánh \(8^n\) và \(4^{n+1}\), viết chúng về cơ số 2:

\[
8^n=2^{3n},\qquad 4^{n+1}=2^{2n+2}.
\]

Vì cơ số 2 lớn hơn 1, so sánh hai lũy thừa tương đương so sánh số mũ \(3n\) và \(2n+2\). Với \(n>2\), \(8^n>4^{n+1}\).

### Giải phương trình mũ bằng logarit

Nếu \(b>0\), \(b\ne1\), phương trình:

\[
b^x=y,\qquad y>0
\]

có nghiệm:

\[
x=\log_b y.
\]

Ví dụ, một vòng lặp nhân đôi biến đếm cho đến khi đạt ít nhất \(n\):

~~~python
k = 1
steps = 0
while k < n:
    k *= 2
    steps += 1
~~~

Sau \(t\) lần lặp, \(k=2^t\). Vòng lặp dừng khi \(2^t\ge n\), nên:

\[
t\ge\log_2 n.
\]

Số vòng lặp là \(\lceil\log_2 n\rceil\) với \(n>1\), do đó thời gian là \(O(\log n)\).

## 6. Đổi cơ số và ký pháp tiệm cận

Công thức đổi cơ số cho thấy với hai cơ số cố định \(a,b>1\):

\[
\log_a n=\frac{1}{\log_a b}\log_b n.
\]

Hệ số \(1/\log_a b\) là hằng số dương, không phụ thuộc \(n\). Vì vậy:

\[
\log_a n=\Theta(\log_b n).
\]

Do đó, \(O(\log_2 n)\), \(O(\log_{10} n)\) và \(O(\ln n)\) biểu diễn cùng một lớp tăng trưởng tiệm cận.

Điều này không có nghĩa giá trị số của chúng giống nhau. Ví dụ:

\[
\log_2 1024=10,\qquad
\log_{10}1024\approx3.01.
\]

Chúng chỉ khác nhau bởi một hệ số cố định khi \(n\) thay đổi.

Lưu ý: kết luận cùng bậc này giả định cơ số là hằng số. Nếu cơ số cũng phụ thuộc \(n\), không thể tùy tiện bỏ qua sự khác biệt.

## 7. Nhận diện logarit trong thuật toán

Logarit thường xuất hiện khi mỗi bước làm giảm kích thước bài toán theo một tỷ lệ cố định.

### Chia đôi: tìm kiếm nhị phân

Tìm kiếm nhị phân trên dãy đã sắp xếp loại bỏ khoảng một nửa phần tử sau mỗi phép so sánh. Sau \(t\) bước, số phần tử còn lại không quá:

\[
\frac{n}{2^t}.
\]

Khi vùng tìm kiếm còn tối đa một phần tử:

\[
\frac{n}{2^t}\le1
\quad\Longleftrightarrow\quad
2^t\ge n
\quad\Longleftrightarrow\quad
t\ge\log_2 n.
\]

Vì vậy, số bước là \(O(\log n)\). Dấu hiệu cần nhận ra là kích thước giảm theo tỷ lệ cố định, ở đây là một nửa.

### Nhân đôi: vòng lặp tăng theo cấp số nhân

Xét vòng lặp:

~~~python
i = 1
while i < n:
    i *= 2
~~~

Giá trị của i lần lượt là \(1,2,4,8,\ldots\). Sau \(t\) lần lặp, i bằng \(2^t\). Vòng lặp dừng khi \(2^t\ge n\), do đó có \(\lceil\log_2 n\rceil\) lần lặp với \(n>1\).

Đây là một cách nhận diện \(O(\log n)\) rất phổ biến: biến điều khiển được nhân hoặc chia cho một hằng số lớn hơn 1 ở mỗi bước.

### Cây đệ quy cân bằng

Nếu một thuật toán chia bài toán thành hai phần có kích thước gần bằng nhau, số lần chia cho đến khi mỗi phần có kích thước 1 là khoảng \(\log_2 n\). Vì vậy, chiều cao cây đệ quy là \(\Theta(\log n)\).

Tuy nhiên, chiều cao cây không tự động bằng tổng thời gian chạy. Nếu mỗi nút thực hiện công việc khác nhau, phải cộng chi phí trên tất cả các mức. Chẳng hạn, Merge Sort có khoảng \(\log n\) mức và tổng công việc ở mỗi mức là \(\Theta(n)\), nên tổng thời gian là \(\Theta(n\log n)\).

## 8. Tổng cấp số nhân và quan hệ với lũy thừa

Một tổng thường gặp khi phân tích thuật toán là:

\[
1+r+r^2+\cdots+r^k.
\]

Với \(r\ne1\), tổng cấp số nhân là:

\[
1+r+r^2+\cdots+r^k
=\frac{r^{k+1}-1}{r-1}.
\]

Nếu \(r>1\), số hạng cuối chi phối tổng, nên:

\[
1+r+r^2+\cdots+r^k=\Theta(r^k).
\]

Nếu \(r=2\):

\[
1+2+4+\cdots+2^k=2^{k+1}-1.
\]

Ví dụ, một cây nhị phân đầy đủ có thể có tối đa \(1+2+\cdots+2^k=2^{k+1}-1\) nút nếu chiều cao tính từ mức 0 và mọi mức đều đầy đủ.

Ngược lại, tổng giảm hình học:

\[
1+\frac12+\frac14+\cdots+\frac{1}{2^k}
=2-\frac{1}{2^k}
<2.
\]

Do đó, tổng này bị chặn bởi hằng số. Kết quả rất hữu ích khi phân tích các thuật toán mà lượng công việc giảm một nửa sau mỗi mức.

## 9. Một số quan hệ tăng trưởng cần nhớ

Với \(c>1\) là hằng số và \(k>0\) cố định, khi \(n\) đủ lớn:

\[
\log n \ll n^k \ll c^n.
\]

Nghĩa là logarit tăng chậm hơn mọi lũy thừa dương cố định của \(n\), còn hàm mũ cơ số lớn hơn 1 tăng nhanh hơn mọi đa thức cố định.

Một số ví dụ thường dùng:

| Hàm | Dạng tăng trưởng | Ví dụ trong thuật toán |
|---|---|---|
| \(\log n\) | Logarit | Tìm kiếm nhị phân, vòng lặp nhân đôi |
| \(n\) | Tuyến tính | Duyệt một mảng |
| \(n\log n\) | Tuyến tính nhân logarit | Merge Sort, Heap Sort |
| \(n^2\) | Bậc hai | Hai vòng lặp lồng nhau trên \(n\) phần tử |
| \(2^n\) | Hàm mũ | Duyệt mọi tập con của \(n\) phần tử |
| \(n!\) | Giai thừa | Liệt kê mọi hoán vị |

Bảng này mô tả các dạng tăng trưởng điển hình. Để so sánh hai thuật toán cụ thể, còn cần xem đặc tả, trường hợp phân tích, hằng số, bộ nhớ và mô hình chi phí.

## 10. Những lỗi thường gặp khi biến đổi

| Lỗi | Vì sao sai? | Cách làm đúng |
|---|---|---|
| \(a^m+a^n=a^{m+n}\) | Quy tắc cộng số mũ chỉ áp dụng cho phép nhân cùng cơ số. | Giữ nguyên tổng hoặc đặt nhân tử chung nếu phù hợp. |
| \((a+b)^n=a^n+b^n\) | Lũy thừa không phân phối qua phép cộng. | Khai triển theo nhị thức Newton khi cần. |
| \(\log_b(x+y)=\log_b x+\log_b y\) | Quy tắc logarit của tích không áp dụng cho tổng. | Chỉ tách logarit khi đối số là tích hoặc thương hợp lệ. |
| \(\log_b(xy)=\log_b x\cdot\log_b y\) | Logarit của tích là tổng hai logarit. | Dùng \(\log_b x+\log_b y\). |
| \(\log_b x=\log_x b\) | Đổi cơ số không hoán đổi trực tiếp hai đối số. | Dùng \(\log_b x=1/\log_x b\) khi biểu thức xác định. |
| Bỏ cơ số logarit trong phép tính số bước cụ thể. | Giá trị logarit phụ thuộc cơ số. | Ghi cơ số khi tính số bước; chỉ bỏ cơ số khi xét bậc tiệm cận với cơ số hằng. |
| Dùng \(\log_b x\) khi \(x\le0\). | Logarit thực không xác định với đối số không dương. | Kiểm tra điều kiện \(x>0\), \(b>0\), \(b\ne1\). |

Khi biến đổi, hãy kiểm tra điều kiện xác định trước, áp dụng đúng quy tắc đại số và giữ rõ cơ số. Khi dùng kết quả trong phân tích thuật toán, cần xác định \(n\) là kích thước đầu vào, cơ số có phải hằng số hay không và biểu thức đang mô tả số bước, tổng công việc hay chiều cao cây đệ quy.

## 11. Cách áp dụng vào bài toán phân tích

Khi gặp một biểu thức có lũy thừa hoặc logarit, có thể làm theo trình tự:

1. Xác định đại lượng đang thay đổi, thường là kích thước đầu vào \(n\).
2. Đưa các lũy thừa về cùng cơ số nếu cần so sánh.
3. Dùng quy tắc logarit để đưa số mũ xuống hoặc đổi cơ số.
4. Nếu biểu thức đến từ vòng lặp, viết giá trị biến điều khiển sau \(t\) bước.
5. Giải bất đẳng thức dừng để tìm số vòng lặp.
6. Nếu biểu thức là tổng nhiều mức, kiểm tra đó là tổng cấp số nhân tăng hay giảm.
7. Cuối cùng, dùng ký pháp \(O\), \(\Omega\) hoặc \(\Theta\) để mô tả cận phù hợp với trường hợp đang xét.

Ví dụ tổng hợp: một thuật toán liên tục chia đôi dữ liệu cho đến khi kích thước không vượt quá 1. Sau \(t\) bước, kích thước còn nhiều nhất \(n/2^t\). Điều kiện dừng là:

\[
\frac{n}{2^t}\le1
\quad\Rightarrow\quad
t\ge\log_2 n.
\]

Vậy số lần chia đôi là \(\Theta(\log n)\). Nếu mỗi mức còn thực hiện thêm \(\Theta(n)\) công việc tổng cộng trên toàn bộ các bài toán con, tổng thời gian có thể là \(\Theta(n\log n)\), như trong Merge Sort. Phải phân biệt số mức với tổng công việc ở mỗi mức để tránh kết luận thiếu.

Lũy thừa giúp mô tả quá trình tăng hoặc giảm theo tỷ lệ; logarit giúp đảo ngược quá trình đó để tìm số bước. Các quy tắc biến đổi là công cụ rút gọn biểu thức, nhưng luôn phải đi cùng điều kiện xác định và mô hình chi phí của bài toán.
