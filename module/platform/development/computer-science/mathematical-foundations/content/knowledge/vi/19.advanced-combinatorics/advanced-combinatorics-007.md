# Số Bell và số phân hoạch của một tập

Khi chia một tập hợp thành các nhóm, ta thường quan tâm đến số cách chia mà không đặt tên hoặc thứ tự cho từng nhóm. Ví dụ, chia một nhóm sinh viên thành các đội không phân biệt đội nào đứng trước, hoặc gom các đối tượng có cùng đặc điểm vào những cụm không rỗng. Cấu trúc toán học mô tả cách chia như vậy là **phân hoạch của một tập**.

Số cách phân hoạch một tập có \(n\) phần tử được gọi là **số Bell**, ký hiệu \(B_n\). Nếu cần đếm số phân hoạch thành đúng \(k\) nhóm, ta dùng **số Stirling loại hai**, ký hiệu \(S(n,k)\). Hai dãy số này liên hệ chặt chẽ và có nhiều ứng dụng trong tổ hợp, phân cụm, quan hệ tương đương và phân tích thuật toán.

## 1. Phân hoạch của một tập

Cho tập hữu hạn \(A\). Một **phân hoạch** của \(A\) là một họ các tập con không rỗng \(A_1,A_2,\ldots,A_k\) thỏa mãn:

1. Mỗi khối \(A_i\) không rỗng.
2. Hai khối khác nhau đôi một rời nhau:
   \[
   A_i\cap A_j=\varnothing\qquad(i\ne j).
   \]
3. Hợp của tất cả các khối bằng tập ban đầu:
   \[
   A_1\cup A_2\cup\cdots\cup A_k=A.
   \]

Các tập \(A_i\) được gọi là **khối** (block) của phân hoạch.

Điều quan trọng là các khối không có thứ tự. Hai cách viết:

\[
\{\{a,b\},\{c\}\}
\quad\text{và}\quad
\{\{c\},\{a,b\}\}
\]

là cùng một phân hoạch. Thứ tự các phần tử bên trong một khối cũng không có ý nghĩa:

\[
\{a,b\}=\{b,a\}.
\]

Vì vậy, ta đếm cách chia thành các nhóm không rỗng, không gắn nhãn và không sắp thứ tự.

## 2. Ví dụ liệt kê các phân hoạch

Xét tập:

\[
A=\{a,b,c\}.
\]

Tất cả các phân hoạch của \(A\) là:

1. Một khối:
   \[
   \{\{a,b,c\}\}.
   \]
2. Hai khối:
   \[
   \{\{a,b\},\{c\}\},
   \quad
   \{\{a,c\},\{b\}\},
   \quad
   \{\{b,c\},\{a\}\}.
   \]
3. Ba khối:
   \[
   \{\{a\},\{b\},\{c\}\}.
   \]

Có tất cả 5 phân hoạch. Không có phân hoạch nào khác vì số khối chỉ có thể là 1, 2 hoặc 3.

Ta có thể tóm tắt theo số khối:

| Số khối \(k\) | Các cách chia | Số cách |
|---:|---|---:|
| 1 | \(\{\{a,b,c\}\}\) | 1 |
| 2 | Chọn một cặp và một phần tử riêng | 3 |
| 3 | Mỗi phần tử là một khối riêng | 1 |
| **Tổng** | | **5** |

Ví dụ này cho thấy khi đếm phân hoạch, ta phải tránh đếm trùng do đổi thứ tự các khối.

## 3. Số Stirling loại hai

Số Stirling loại hai \(S(n,k)\) là số cách phân hoạch một tập có \(n\) phần tử thành đúng \(k\) khối không rỗng.

Các điều kiện biên:

\[
S(0,0)=1,
\]

\[
S(n,0)=0\quad(n>0),
\qquad
S(0,k)=0\quad(k>0).
\]

Ngoài ra:

\[
S(n,k)=0\quad\text{khi }k>n.
\]

Quy ước \(S(0,0)=1\) tương ứng với việc tập rỗng có đúng một phân hoạch: phân hoạch không có khối nào. Quy ước này giúp các công thức truy hồi và tổng quát hoạt động nhất quán.

Một số giá trị đầu:

| \(n\backslash k\) | 0 | 1 | 2 | 3 | 4 | 5 |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| 2 | 0 | 1 | 1 | 0 | 0 | 0 |
| 3 | 0 | 1 | 3 | 1 | 0 | 0 |
| 4 | 0 | 1 | 7 | 6 | 1 | 0 |
| 5 | 0 | 1 | 15 | 25 | 10 | 1 |

Chẳng hạn \(S(4,2)=7\): có 7 cách chia một tập 4 phần tử thành đúng hai khối không rỗng.

## 4. Truy hồi của số Stirling loại hai

Với \(n\ge1\) và \(1\le k\le n\), số Stirling loại hai thỏa mãn:

\[
\boxed{S(n,k)=kS(n-1,k)+S(n-1,k-1)}.
\]

### 4.1. Chứng minh bằng cách xét phần tử cuối

Chọn một phần tử đặc biệt \(x\) trong tập có \(n\) phần tử. Xét khối chứa \(x\). Có đúng hai trường hợp loại trừ nhau:

**Trường hợp 1: khối chứa \(x\) còn có phần tử khác.**

Xóa \(x\) khỏi khối đó. Ta còn một phân hoạch của \(n-1\) phần tử thành \(k\) khối không rỗng. Có \(S(n-1,k)\) cách tạo phân hoạch còn lại. Để khôi phục phân hoạch ban đầu, \(x\) có thể được thêm vào bất kỳ một trong \(k\) khối. Vì vậy số cách là:

\[
kS(n-1,k).
\]

**Trường hợp 2: \(x\) tạo thành một khối riêng.**

Khi bỏ khối \(\{x\}\), ta còn phân hoạch \(n-1\) phần tử thành \(k-1\) khối. Có:

\[
S(n-1,k-1)
\]

cách.

Hai trường hợp bao phủ mọi phân hoạch và không giao nhau, nên cộng số cách:

\[
S(n,k)=kS(n-1,k)+S(n-1,k-1).
\]

### 4.2. Tính ví dụ

Tính \(S(4,2)\):

\[
\begin{aligned}
S(4,2)
&=2S(3,2)+S(3,1)\\
&=2\cdot3+1\\
&=7.
\end{aligned}
\]

Tính \(S(5,3)\):

\[
\begin{aligned}
S(5,3)
&=3S(4,3)+S(4,2)\\
&=3\cdot6+7\\
&=25.
\end{aligned}
\]

## 5. Số Bell

Số Bell \(B_n\) là tổng số phân hoạch của một tập có \(n\) phần tử, không giới hạn số khối. Vì số khối có thể từ 0 đến \(n\):

\[
\boxed{B_n=\sum_{k=0}^{n}S(n,k)}.
\]

Với \(n>0\), các số hạng \(S(n,0)\) bằng 0; thành phần \(k=0\) chỉ đóng góp khi \(n=0\).

Các số Bell đầu tiên:

| \(n\) | \(B_n\) | Ý nghĩa |
|---:|---:|---|
| 0 | 1 | Tập rỗng có một phân hoạch rỗng |
| 1 | 1 | Một phần tử chỉ có một cách chia |
| 2 | 2 | Một khối hoặc hai khối đơn |
| 3 | 5 | Năm phân hoạch đã liệt kê |
| 4 | 15 | Mười lăm phân hoạch |
| 5 | 52 | Năm mươi hai phân hoạch |
| 6 | 203 | Hai trăm lẻ ba phân hoạch |
| 7 | 877 | Tám trăm bảy mươi bảy phân hoạch |
| 8 | 4.140 | Bốn nghìn một trăm bốn mươi phân hoạch |

Ví dụ với \(n=4\):

\[
\begin{aligned}
B_4
&=S(4,1)+S(4,2)+S(4,3)+S(4,4)\\
&=1+7+6+1\\
&=15.
\end{aligned}
\]

## 6. Truy hồi trực tiếp của số Bell

Ta có một truy hồi chỉ dùng các số Bell:

\[
\boxed{B_{n+1}=\sum_{k=0}^{n}\binom nk B_{n-k}}.
\]

Do tính đối xứng của hệ số nhị thức, công thức cũng có thể viết:

\[
B_{n+1}=\sum_{k=0}^{n}\binom nk B_k.
\]

### 6.1. Chứng minh truy hồi Bell

Xét một tập có \(n+1\) phần tử và chọn phần tử đặc biệt \(x\). Trong mọi phân hoạch, \(x\) nằm trong đúng một khối. Giả sử khối đó có thêm \(k\) phần tử ngoài \(x\):

1. Chọn \(k\) phần tử trong \(n\) phần tử còn lại để đưa vào khối của \(x\): có \(\binom nk\) cách.
2. Phân hoạch \(n-k\) phần tử còn lại tùy ý: có \(B_{n-k}\) cách.

Các giá trị \(k=0,1,\ldots,n\) tạo thành các trường hợp loại trừ nhau và bao phủ mọi phân hoạch. Vì vậy:

\[
B_{n+1}=\sum_{k=0}^{n}\binom nkB_{n-k}.
\]

### 6.2. Tính số Bell tiếp theo

Từ \(B_0=1,B_1=1,B_2=2,B_3=5,B_4=15\), ta tính:

\[
\begin{aligned}
B_5
&=\binom40B_4+\binom41B_3+\binom42B_2\\
&\quad+\binom43B_1+\binom44B_0\\
&=15+4\cdot5+6\cdot2+4\cdot1+1\\
&=52.
\end{aligned}
\]

## 7. Quan hệ giữa phân hoạch và quan hệ tương đương

Mỗi quan hệ tương đương trên một tập \(A\) tạo ra một phân hoạch của \(A\) thành các lớp tương đương:

\[
[a]=\{b\in A\mid b\sim a\}.
\]

Các lớp tương đương không rỗng, đôi một rời nhau hoặc bằng nhau, và hợp của chúng bằng \(A\). Khi chỉ giữ các lớp khác nhau, ta thu được một phân hoạch.

Ngược lại, từ một phân hoạch, ta định nghĩa quan hệ:

\[
a\sim b
\iff a,b\text{ nằm trong cùng một khối}.
\]

Quan hệ này phản xạ, đối xứng và bắc cầu, nên là quan hệ tương đương.

Hai phép xây dựng là nghịch đảo của nhau. Vì vậy:

\[
\boxed{B_n=\text{số quan hệ tương đương trên một tập có }n\text{ phần tử}.}
\]

Đây là một cách diễn giải quan trọng của số Bell.

## 8. Hàm sinh mũ của số Bell

Hàm sinh mũ (exponential generating function, EGF) của dãy số Bell là:

\[
\boxed{
\sum_{n=0}^{\infty}B_n\frac{x^n}{n!}
=\exp(e^x-1)
}.
\]

Có thể hiểu công thức từ cấu trúc tổ hợp:

- Một khối là một tập con không rỗng của các phần tử.
- Một phân hoạch là một tập không thứ tự gồm các khối không rỗng.
- EGF của một khối không rỗng là \(e^x-1\).
- EGF của một tập các khối là hàm mũ của EGF khối, tức \(\exp(e^x-1)\).

Đây là ứng dụng của quy tắc hàm sinh mũ cho cấu trúc “tập của các tập không rỗng”. Hàm sinh giúp suy ra các công thức truy hồi và nghiên cứu tốc độ tăng trưởng của số Bell.

### 8.1. Công thức Dobinski

Một biểu diễn khác của số Bell là công thức Dobinski:

\[
\boxed{
B_n=\frac1e\sum_{k=0}^{\infty}\frac{k^n}{k!}
}
\qquad(n\ge1).
\]

Đây là tổng vô hạn hội tụ, mặc dù mỗi số Bell là một số nguyên hữu hạn. Công thức hữu ích trong chứng minh và nghiên cứu giải tích, nhưng không phải cách tính trực tiếp hiệu quả nhất cho số Bell lớn vì cần xấp xỉ một chuỗi vô hạn.

## 9. Một công thức khác cho số Stirling loại hai

Số Stirling loại hai cũng có thể biểu diễn bằng nguyên lý bao hàm – loại trừ:

\[
\boxed{
S(n,k)=\frac1{k!}
\sum_{j=0}^{k}(-1)^{k-j}\binom kj j^n
}
\]

với \(1\le k\le n\).

Giải thích:

1. Xét các hàm từ tập \(n\) phần tử vào \(k\) nhãn, tương đương phân các phần tử vào \(k\) hộp có nhãn.
2. Muốn mỗi hộp đều không rỗng, cần đếm các ánh xạ toàn ánh.
3. Theo bao hàm – loại trừ, số toàn ánh là:
   \[
   \sum_{j=0}^{k}(-1)^{k-j}\binom kj j^n.
   \]
4. Mỗi phân hoạch thành \(k\) khối không nhãn có đúng \(k!\) cách gắn \(k\) nhãn khác nhau cho các khối.

Chia cho \(k!\) thu được \(S(n,k)\).

Ví dụ:

\[
\begin{aligned}
S(4,2)
&=\frac1{2!}\left(2^4-\binom21 1^4\right)\\
&=\frac{16-2}{2}\\
&=7.
\end{aligned}
\]

## 10. Thuật toán tính số Stirling và số Bell

Truy hồi của số Stirling cho phép tính bằng quy hoạch động. Ta xây dựng bảng theo thứ tự tăng dần của \(n\), vì mỗi ô chỉ phụ thuộc vào hàng trước:

~~~text
S[0][0] = 1

for n = 1 .. N:
    S[n][0] = 0
    for k = 1 .. n:
        S[n][k] = k * S[n-1][k] + S[n-1][k-1]

for n = 0 .. N:
    B[n] = sum(S[n][k] for k = 0 .. n)
~~~

Nếu tính toàn bộ bảng \(S(n,k)\) đến \(n=N\):

- Số ô cần tính là \(O(N^2)\).
- Thời gian theo mô hình phép toán số học là \(O(N^2)\).
- Bộ nhớ lưu toàn bảng là \(O(N^2)\).

Nếu chỉ cần một hàng Stirling tại mỗi bước, có thể cập nhật theo thứ tự \(k\) giảm dần để dùng bộ nhớ \(O(N)\), tránh ghi đè giá trị của hàng trước chưa dùng.

Một cách khác là dùng truy hồi Bell:

~~~text
B[0] = 1

for n = 0 .. N-1:
    B[n+1] = 0
    for k = 0 .. n:
        B[n+1] += choose(n, k) * B[n-k]
~~~

Phương pháp này cũng cần \(O(N^2)\) phép toán số học nếu tính lần lượt tất cả \(B_0,\ldots,B_N\). Trong triển khai thực tế, số Bell tăng rất nhanh nên cần số nguyên độ dài tùy ý; chi phí bit của phép cộng và nhân sẽ tăng theo kích thước các số, không còn là hằng số.

## 11. Ứng dụng trong khoa học máy tính

### 11.1. Phân cụm không gắn nhãn

Khi chia \(n\) đối tượng thành các cụm không rỗng mà không đặt tên cụm, số cách chia là \(B_n\). Nếu cần đúng \(k\) cụm, số cách là \(S(n,k)\).

Ví dụ, chia 4 tác vụ thành 2 nhóm không phân biệt nhóm 1 và nhóm 2 có:

\[
S(4,2)=7
\]

cách. Nếu hai nhóm có nhãn cố định, số cách gán khác đi: mỗi phân hoạch không nhãn có thể gắn hai nhãn theo \(2!\) cách khi cả hai nhóm đều không rỗng.

### 11.2. Quan hệ tương đương và gom lớp

Trong cơ sở dữ liệu hoặc xử lý dữ liệu, một quy tắc tương đương gom các bản ghi vào những lớp có cùng đặc điểm. Ví dụ, quan hệ “có cùng mã chuẩn hóa” chia tập bản ghi thành các lớp. Số Bell đếm số quan hệ tương đương có thể có trên một tập hữu hạn nếu không áp thêm ràng buộc.

### 11.3. Phân tích không gian trạng thái

Một thuật toán có thể nhóm các trạng thái thành các lớp tương đương để giảm số trường hợp cần xét. Phân hoạch mô tả cách chia trạng thái thành các nhóm; số Stirling đếm số cách tạo đúng \(k\) nhóm và số Bell đếm mọi số nhóm có thể.

### 11.4. Đếm cách nhóm dữ liệu

Khi chia các phần tử thành các nhóm không thứ tự, chẳng hạn nhóm công việc, nhóm thuộc tính hoặc nhóm đối tượng có cùng hành vi, số Bell là mô hình đếm tự nhiên. Nếu các nhóm phải thỏa điều kiện về kích thước hoặc loại phần tử, cần điều chỉnh bài toán và không thể áp dụng trực tiếp \(B_n\) mà không kiểm tra giả thiết.

## 12. Phân biệt các bài toán đếm gần nhau

Không phải mọi cách chia nhóm đều được đếm bằng số Bell. Cần xác định nhóm có rỗng không, có nhãn không và có thứ tự không.

| Bài toán | Đại lượng thường dùng |
|---|---|
| Chia \(n\) phần tử thành các khối không rỗng, không nhãn | \(B_n\) |
| Chia \(n\) phần tử thành đúng \(k\) khối không rỗng, không nhãn | \(S(n,k)\) |
| Gán \(n\) phần tử vào \(k\) hộp có nhãn, cho phép hộp rỗng | \(k^n\) |
| Gán \(n\) phần tử vào \(k\) hộp có nhãn, không hộp nào rỗng | \(k!S(n,k)\) |
| Sắp xếp \(n\) phần tử thành một thứ tự | \(n!\) |

Ví dụ với \(n=3,k=2\):

- Chia thành đúng hai khối không nhãn: \(S(3,2)=3\).
- Gán vào hai hộp có nhãn và không hộp nào rỗng: \(2!S(3,2)=6\).
- Gán vào hai hộp có nhãn, cho phép hộp rỗng: \(2^3=8\).

Hai cách gán có nhãn tương ứng với các lựa chọn độc lập cho từng phần tử; cách chia không nhãn chỉ ghi nhận cấu trúc các khối.

## 13. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Đếm hai thứ tự khối là hai phân hoạch khác nhau | Các khối không có thứ tự | Xem phân hoạch là một tập các khối |
| Cho phép khối rỗng | Định nghĩa phân hoạch yêu cầu mọi khối không rỗng | Loại các nhóm rỗng |
| Nhầm \(B_n\) với \(S(n,k)\) | Bell đếm mọi số khối, Stirling đếm đúng \(k\) khối | Xác định số khối có bị cố định không |
| Quên trường hợp \(S(0,0)=1\) | Làm sai các công thức biên và truy hồi | Dùng quy ước phân hoạch rỗng |
| Nhầm phân hoạch với ánh xạ vào hộp có nhãn | Hộp có nhãn tạo ra thứ tự/nhãn cho nhóm | Kiểm tra nhóm có nhãn hay không |
| Dùng \(k^n\) để đếm phân hoạch không nhãn | \(k^n\) đếm hàm vào \(k\) hộp có nhãn, cho phép hộp rỗng | Dùng \(S(n,k)\) hoặc \(B_n\) |
| Chia cho \(k!\) khi các khối có kích thước trùng nhau mà không lập luận | Không phải mọi bài toán gắn nhãn đều có cùng số cách hoán đổi nhãn trong mọi ràng buộc | Xác định đúng phép đếm và tính đối xứng |
| Coi số phép toán số học là toàn bộ chi phí thuật toán | Số Bell có số bit tăng nhanh | Xét cả chi phí số học chính xác và bộ nhớ |

## 14. Bài tập tự kiểm tra

**Câu 1.** Định nghĩa một phân hoạch của tập \(A\). Vì sao các khối không được rỗng?

**Câu 2.** Liệt kê tất cả phân hoạch của tập \(\{a,b,c\}\) và suy ra \(B_3\).

**Câu 3.** Tính \(S(4,2)\) bằng truy hồi Stirling.

**Câu 4.** Tính \(B_4\) từ các số Stirling loại hai.

**Câu 5.** Giải thích vì sao một quan hệ tương đương trên \(A\) xác định một phân hoạch của \(A\).

**Câu 6.** Có bao nhiêu cách gán 4 phần tử vào 2 hộp có nhãn sao cho cả hai hộp đều không rỗng?

**Câu 7.** Viết hàm sinh mũ của dãy số Bell.

**Câu 8.** Nêu truy hồi dùng để tính \(S(n,k)\) và ý nghĩa của hai trường hợp trong chứng minh.

### Gợi ý đáp án

1. Là họ các tập con không rỗng, đôi một rời nhau và có hợp bằng \(A\). Khối rỗng không chứa phần tử nào nên không tạo thành một nhóm trong phép chia.
2. Có một phân hoạch một khối, ba phân hoạch hai khối và một phân hoạch ba khối; tổng cộng \(B_3=5\).
3. \(S(4,2)=2S(3,2)+S(3,1)=2\cdot3+1=7\).
4. \(B_4=S(4,1)+S(4,2)+S(4,3)+S(4,4)=1+7+6+1=15\).
5. Các lớp tương đương phủ \(A\), không rỗng và đôi một rời nhau; mỗi phần tử thuộc lớp của chính nó.
6. \(2!S(4,2)=2\cdot7=14\) cách.
7. \(\sum_{n\ge0}B_nx^n/n!=\exp(e^x-1)\).
8. \(S(n,k)=kS(n-1,k)+S(n-1,k-1)\). Phần tử đặc biệt hoặc được thêm vào một trong \(k\) khối đã có, hoặc tạo thành khối đơn mới.

## Kết luận

Phân hoạch chia một tập thành các khối không rỗng, đôi một rời nhau và không có thứ tự. Số Stirling loại hai \(S(n,k)\) đếm phân hoạch thành đúng \(k\) khối; số Bell \(B_n=\sum_{k=0}^nS(n,k)\) đếm mọi phân hoạch của tập \(n\) phần tử. Các truy hồi của Stirling và Bell cho phép tính bằng quy hoạch động, còn hàm sinh mũ \(\exp(e^x-1)\) và công thức Dobinski cung cấp các biểu diễn giải tích. Số Bell cũng đếm số quan hệ tương đương trên một tập hữu hạn, nên xuất hiện tự nhiên trong phân cụm và gom lớp trạng thái.
