# Cấp số cộng và tổng cấp số cộng

Trong nhiều bài toán, một đại lượng thay đổi đều qua từng bước: mỗi ngày tăng thêm cùng một số sản phẩm, mỗi hàng ghế có nhiều hơn hàng trước một số ghế cố định, hoặc một vòng lặp tăng chỉ số theo bước không đổi. Những dãy như vậy được mô hình hóa bằng **cấp số cộng**. Khi cần tính tổng các giá trị trong dãy, ta dùng công thức **tổng cấp số cộng**.

Chủ đề này kết nối dãy số, ký hiệu tổng, quy nạp và phân tích thuật toán. Nắm được công thức không chỉ giúp tính nhanh tổng, mà còn giúp xác định số hạng ở một vị trí, suy ra công sai và phân tích số phép lặp có bước tăng đều.

## 1. Định nghĩa cấp số cộng

Một dãy \((a_1,a_2,\ldots)\) là **cấp số cộng** nếu hiệu giữa hai số hạng liên tiếp luôn bằng một hằng số. Hằng số đó được gọi là **công sai**, ký hiệu \(d\):

\[
a_{k+1}-a_k=d
\]

hay tương đương:

\[
a_{k+1}=a_k+d.
\]

Với số hạng đầu tiên \(a_1\), ta có:

\[
a_1,\quad a_1+d,\quad a_1+2d,\quad a_1+3d,\ldots
\]

Ví dụ:

- \(3,7,11,15,\ldots\) có công sai \(d=4\).
- \(20,17,14,11,\ldots\) có công sai \(d=-3\).
- \(5,5,5,5,\ldots\) có công sai \(d=0\).

Công sai có thể dương, âm hoặc bằng 0. Cấp số cộng không nhất thiết phải tăng.

## 2. Công thức số hạng tổng quát

Mỗi lần tăng chỉ số thêm 1, giá trị tăng thêm \(d\). Từ số hạng đầu đến số hạng thứ \(n\), ta cộng công sai đúng \(n-1\) lần:

\[
\boxed{a_n=a_1+(n-1)d}
\]

Đây là công thức số hạng tổng quát của cấp số cộng bắt đầu từ chỉ số 1.

**Ví dụ 1.** Cho cấp số cộng có \(a_1=6\), \(d=3\). Số hạng thứ 8 là:

\[
a_8=6+(8-1)\cdot3=27.
\]

**Ví dụ 2.** Cho \(a_1=25\), \(d=-4\). Khi đó:

\[
a_6=25+5(-4)=5.
\]

Dãy giảm dần nhưng vẫn là cấp số cộng.

### 2.1. Dạng truy hồi và dạng tường minh

Có hai cách mô tả cùng một dãy:

- **Dạng truy hồi:** cho số hạng đầu và quy tắc tạo số hạng kế tiếp, \(a_{k+1}=a_k+d\).
- **Dạng tường minh:** tính trực tiếp số hạng bất kỳ bằng \(a_n=a_1+(n-1)d\).

Dạng truy hồi mô tả quá trình sinh dãy; dạng tường minh thuận tiện khi cần tính một số hạng xa mà không phải tạo tất cả số hạng trước đó.

### 2.2. Cấp số cộng bắt đầu từ chỉ số 0

Trong lập trình, chỉ số thường bắt đầu từ 0. Nếu số hạng đầu là \(a_0\), công thức tương ứng là:

\[
a_k=a_0+kd.
\]

Không được dùng lẫn \(a_1+(n-1)d\) với \(a_0+nd\) nếu chưa xác định rõ quy ước chỉ số.

## 3. Xác định công sai và số hạng đầu

Nếu biết hai số hạng ở các vị trí khác nhau, có thể tìm công sai:

\[
a_j-a_i=(j-i)d
\]

nên:

\[
\boxed{d=\frac{a_j-a_i}{j-i}}\qquad(i\ne j).
\]

Sau khi tìm được \(d\), thay vào công thức số hạng tổng quát để tìm \(a_1\) hoặc số hạng đầu theo chỉ số đang dùng.

**Ví dụ.** Một cấp số cộng có \(a_3=12\) và \(a_8=32\). Khi đó:

\[
d=\frac{32-12}{8-3}=4.
\]

Suy ra:

\[
a_1=a_3-2d=12-8=4.
\]

Vậy \(a_n=4+4(n-1)\).

## 4. Tổng hữu hạn của cấp số cộng

Tổng \(n\) số hạng đầu tiên được ký hiệu:

\[
S_n=a_1+a_2+\cdots+a_n.
\]

Vì \(a_n=a_1+(n-1)d\), công thức tổng là:

\[
\boxed{S_n=\frac n2(a_1+a_n)}
\]

Thay số hạng cuối bằng công thức tường minh:

\[
\boxed{S_n=\frac n2\left(2a_1+(n-1)d\right)}
\]

Hai công thức tương đương. Công thức thứ nhất tiện khi biết số hạng đầu và cuối; công thức thứ hai tiện khi biết số hạng đầu, công sai và số lượng số hạng.

### 4.1. Vì sao công thức tổng đúng?

Viết tổng theo thứ tự xuôi:

\[
S_n=a_1+a_2+\cdots+a_{n-1}+a_n.
\]

Viết lại theo thứ tự ngược:

\[
S_n=a_n+a_{n-1}+\cdots+a_2+a_1.
\]

Cộng hai dòng theo từng vị trí, mỗi cặp đều có tổng \(a_1+a_n\):

\[
2S_n=(a_1+a_n)+(a_2+a_{n-1})+\cdots.
\]

Có \(n\) cặp vị trí nếu tính theo hai dòng, nên:

\[
2S_n=n(a_1+a_n).
\]

Suy ra:

\[
S_n=\frac n2(a_1+a_n).
\]

Cách ghép cặp vẫn đúng khi \(n\) lẻ: số hạng ở giữa được ghép với chính nó trong hai dòng, tạo thành hai lần số hạng giữa.

### 4.2. Ví dụ tính tổng

Tính tổng 10 số hạng đầu của cấp số cộng:

\[
2,5,8,11,\ldots
\]

Ta có \(a_1=2\), \(d=3\), \(n=10\). Số hạng thứ 10:

\[
a_{10}=2+9\cdot3=29.
\]

Do đó:

\[
S_{10}=\frac{10}{2}(2+29)=5\cdot31=155.
\]

## 5. Tổng theo chỉ số bất kỳ

Không phải lúc nào bài toán cũng yêu cầu tổng từ số hạng đầu. Với cấp số cộng \((a_k)\), tổng từ vị trí \(m\) đến \(n\), trong đó \(m\le n\), là:

\[
S_{m,n}=a_m+a_{m+1}+\cdots+a_n.
\]

Số lượng số hạng là \(n-m+1\), nên:

\[
\boxed{S_{m,n}=\frac{n-m+1}{2}(a_m+a_n)}
\]

Nếu dãy có dạng \(a_k=a_0+kd\), ta thay trực tiếp:

\[
S_{m,n}
=\frac{n-m+1}{2}\left((a_0+md)+(a_0+nd)\right).
\]

**Ví dụ.** Cho \(a_k=5+2k\), tính tổng từ \(k=3\) đến \(k=8\). Ta có:

\[
a_3=11,\qquad a_8=21.
\]

Có \(8-3+1=6\) số hạng, vì vậy:

\[
S_{3,8}=\frac62(11+21)=96.
\]

## 6. Liên hệ với trung bình cộng

Tổng cấp số cộng bằng số lượng số hạng nhân với trung bình cộng của số hạng đầu và cuối:

\[
S_n=n\cdot\frac{a_1+a_n}{2}.
\]

Điều này đúng vì các số hạng cách đều nhau. Giá trị trung bình của dãy bằng trung bình cộng của hai đầu mút.

Ví dụ, trung bình cộng của các số:

\[
4,7,10,13,16
\]

là:

\[
\frac{4+16}{2}=10.
\]

Vì có 5 số hạng, tổng bằng \(5\cdot10=50\).

## 7. Chứng minh công thức tổng bằng quy nạp

Ta có thể chứng minh:

\[
S_n=\frac n2\left(2a_1+(n-1)d\right)
\]

bằng quy nạp theo \(n\).

**Cơ sở:** Với \(n=1\):

\[
S_1=a_1
=\frac12(2a_1+0).
\]

Mệnh đề đúng.

**Bước quy nạp:** Giả sử công thức đúng với \(n\), tức:

\[
S_n=\frac n2(2a_1+(n-1)d).
\]

Ta có:

\[
\begin{aligned}
S_{n+1}
&=S_n+a_{n+1}\\
&=\frac n2(2a_1+(n-1)d)+(a_1+nd)\\
&=\frac{n+1}{2}(2a_1+nd).
\end{aligned}
\]

Đây chính là công thức tại \(n+1\). Theo nguyên lý quy nạp, công thức đúng với mọi \(n\ge1\).

## 8. Một số tổng quen thuộc là cấp số cộng

### 8.1. Tổng các số tự nhiên đầu tiên

Dãy:

\[
1,2,3,\ldots,n
\]

là cấp số cộng với \(a_1=1\), \(d=1\). Do đó:

\[
\boxed{1+2+\cdots+n=\frac{n(n+1)}2}.
\]

### 8.2. Tổng các số lẻ đầu tiên

Dãy số lẻ dương:

\[
1,3,5,\ldots,2n-1
\]

có \(a_1=1\), \(d=2\), số hạng cuối \(2n-1\). Tổng là:

\[
\boxed{1+3+\cdots+(2n-1)=n^2}.
\]

### 8.3. Tổng các số chẵn đầu tiên

Dãy:

\[
2,4,6,\ldots,2n
\]

có số hạng đầu 2, công sai 2 và số hạng cuối \(2n\). Tổng là:

\[
\boxed{2+4+\cdots+2n=n(n+1)}.
\]

### 8.4. Tổng vô hạn của một cấp số cộng

Với dãy vô hạn, tổng được xét thông qua giới hạn của các tổng riêng phần \(S_n\). Muốn chuỗi \(\sum_{k=1}^{\infty}a_k\) hội tụ, điều kiện cần là \(a_n\rightarrow0\).

Một cấp số cộng có \(a_n=a_1+(n-1)d\). Dãy này tiến về 0 chỉ trong trường hợp \(d=0\) và \(a_1=0\). Vì vậy, chuỗi cấp số cộng vô hạn chỉ hội tụ khi mọi số hạng đều bằng 0; khi đó tổng bằng 0. Mọi cấp số cộng vô hạn khác đều không có tổng hữu hạn.

## 9. Phân biệt cấp số cộng với cấp số nhân

Trong cấp số cộng, hiệu hai số hạng liên tiếp không đổi:

\[
a_{k+1}-a_k=d.
\]

Trong cấp số nhân, tỷ số hai số hạng liên tiếp không đổi (khi mẫu khác 0):

\[
\frac{a_{k+1}}{a_k}=r.
\]

Ví dụ:

| Dãy | Loại | Quy luật |
|---|---|---|
| \(2,5,8,11,\ldots\) | Cấp số cộng | Cộng 3 |
| \(2,6,18,54,\ldots\) | Cấp số nhân | Nhân 3 |
| \(10,7,4,1,\ldots\) | Cấp số cộng | Cộng \(-3\) |
| \(64,32,16,8,\ldots\) | Cấp số nhân | Nhân \(1/2\) |

Không nên suy ra một dãy là cấp số cộng chỉ vì vài số hạng đầu có vẻ tăng đều; cần kiểm tra hiệu liên tiếp trên toàn bộ quy luật được mô tả.

## 10. Ứng dụng trong khoa học máy tính

### 10.1. Phân tích vòng lặp có bước tăng cố định

Xét vòng lặp:

~~~text
for (i = 2; i <= 20; i += 3):
    process(i)
~~~

Các giá trị của \(i\) là:

\[
2,5,8,11,14,17,20.
\]

Đây là cấp số cộng có \(a_1=2\), \(d=3\). Số lần lặp \(n\) thỏa:

\[
2+3(n-1)\le20.
\]

Suy ra \(n\le7\), nên vòng lặp thực hiện 7 lần. Tổng các giá trị chỉ số được xử lý là:

\[
S_7=\frac72(2+20)=77.
\]

Với vòng lặp tổng quát bắt đầu tại \(a\), tăng bước \(d>0\), và dừng khi giá trị vượt \(b\), số lần lặp nếu \(a\le b\) là:

\[
n=\left\lfloor\frac{b-a}{d}\right\rfloor+1.
\]

### 10.2. Tổng chi phí tăng đều

Giả sử chi phí của tác vụ ở bước \(k\) là:

\[
c_k=c_1+(k-1)d.
\]

Tổng chi phí của \(n\) bước là:

\[
C_n=\frac n2(2c_1+(n-1)d).
\]

Nếu \(d>0\), tổng tăng theo bậc hai theo \(n\), tức \(C_n=\Theta(n^2)\) khi \(c_1,d\) là hằng số và chi phí dương. Điều này hữu ích khi phân tích chương trình mà mỗi vòng lặp sau thực hiện nhiều thao tác hơn vòng trước một lượng cố định.

### 10.3. Mô hình bố trí tuần tự

Nếu các hàng dữ liệu có số phần tử tăng đều, tổng số phần tử qua nhiều hàng có thể tính bằng công thức cấp số cộng. Chẳng hạn hàng đầu có 10 phần tử, mỗi hàng sau thêm 2 phần tử, và có 20 hàng:

\[
S_{20}=\frac{20}{2}(10+48)=580.
\]

Ta đã dùng \(a_{20}=10+19\cdot2=48\).

## 11. Quy trình giải bài toán cấp số cộng

Khi gặp một bài toán về cấp số cộng và tổng, có thể thực hiện:

1. Xác định số hạng đầu và quy ước chỉ số.
2. Tìm công sai bằng hiệu hai số hạng liên tiếp hoặc từ hai số hạng đã biết.
3. Xác định số lượng số hạng cần tính.
4. Tìm số hạng cuối bằng công thức tường minh nếu cần.
5. Áp dụng \(S_n=\frac n2(a_1+a_n)\) hoặc \(S_n=\frac n2(2a_1+(n-1)d)\).
6. Kiểm tra dấu của công sai, số lượng số hạng và kết quả bằng cách ước lượng.

Với tổng từ chỉ số \(m\) đến \(n\), hãy dùng số lượng \(n-m+1\), tránh nhầm thành \(n-m\).

## 12. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Dùng \(a_n=a_1+nd\) khi chỉ số bắt đầu từ 1 | Đã cộng công sai thừa một lần | Dùng \(a_n=a_1+(n-1)d\) |
| Nhầm công sai với tỷ số | Cấp số cộng dùng hiệu không đổi | Tính hiệu hai số hạng liên tiếp |
| Dùng số lượng số hạng bằng \(n-m\) | Khoảng chỉ số hai đầu đều được tính | Dùng \(n-m+1\) |
| Quên tính số hạng cuối | Công thức tổng cần đúng hai đầu mút | Tìm \(a_n\) trước khi thay số |
| Cho rằng công sai phải dương | Công sai có thể âm hoặc bằng 0 | Kiểm tra hiệu, không giả định chiều tăng |
| Nhầm tổng cấp số cộng với tổng cấp số nhân | Hai loại dãy có công thức khác nhau | Kiểm tra hiệu hoặc tỷ số liên tiếp |
| Bỏ qua tràn số trong chương trình | Giá trị trung gian có thể vượt miền kiểu dữ liệu | Dùng kiểu đủ rộng hoặc kiểm tra giới hạn |
| Áp dụng công thức tổng vô hạn cho cấp số cộng | Tổng riêng phần thường không hội tụ khi dãy không tiến về 0 | Xét điều kiện hội tụ trước khi nói đến tổng vô hạn |

## 13. Bài tập tự kiểm tra

**Câu 1.** Một cấp số cộng có \(a_1=7\), \(d=5\). Tìm \(a_{12}\).

**Câu 2.** Một cấp số cộng có \(a_4=14\) và \(a_9=34\). Tìm công sai và số hạng đầu.

**Câu 3.** Tính tổng 25 số hạng đầu của dãy \(3,7,11,\ldots\).

**Câu 4.** Tính tổng các số hạng từ \(a_5\) đến \(a_{12}\) của cấp số cộng \(a_k=2+3(k-1)\).

**Câu 5.** Một vòng lặp bắt đầu tại \(i=1\), tăng mỗi lần 4 và chạy khi \(i\le30\). Vòng lặp thực hiện bao nhiêu lần? Tổng các giá trị \(i\) được xử lý là bao nhiêu?

**Câu 6.** Vì sao công thức tổng cấp số cộng vẫn đúng khi số lượng số hạng là số lẻ?

**Câu 7.** Nêu điểm khác nhau giữa cấp số cộng và cấp số nhân.

### Gợi ý đáp án

1. \(a_{12}=7+11\cdot5=62\).
2. \(d=(34-14)/(9-4)=4\); \(a_1=a_4-3d=14-12=2\).
3. \(a_{25}=3+24\cdot4=99\); \(S_{25}=25(3+99)/2=1275\).
4. \(a_5=14\), \(a_{12}=35\), có 8 số hạng; tổng là \(8(14+35)/2=196\).
5. Các giá trị là \(1,5,9,13,17,21,25,29\), có 8 lần; tổng là \(8(1+29)/2=120\).
6. Khi ghép tổng xuôi và ngược, số hạng giữa được cộng với chính nó; hai dòng vẫn tạo đúng \(n\) cặp có tổng \(a_1+a_n\).
7. Cấp số cộng có hiệu liên tiếp không đổi; cấp số nhân có tỷ số liên tiếp không đổi.

## Kết luận

Cấp số cộng là dãy có hiệu giữa hai số hạng liên tiếp không đổi \(d\). Với chỉ số bắt đầu từ 1, số hạng tổng quát là \(a_n=a_1+(n-1)d\), còn tổng \(n\) số hạng đầu là \(S_n=\frac n2(a_1+a_n)=\frac n2(2a_1+(n-1)d)\). Công thức tổng có thể được giải thích bằng cách ghép các số hạng từ hai đầu hoặc chứng minh bằng quy nạp. Trong khoa học máy tính, cấp số cộng giúp mô hình hóa chỉ số vòng lặp, số lượng dữ liệu tăng đều và tổng chi phí qua nhiều bước.
