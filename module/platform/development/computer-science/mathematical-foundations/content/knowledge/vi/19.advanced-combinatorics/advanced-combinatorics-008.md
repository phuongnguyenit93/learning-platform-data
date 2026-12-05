# Số Catalan và các cấu trúc được đếm

## 1. Số Catalan là gì?

Dãy số Catalan là một dãy số nguyên xuất hiện trong nhiều bài toán đếm cấu trúc có thứ tự và không tự cắt nhau. Số Catalan thứ \(n\), ký hiệu \(C_n\), được xác định bởi

\[
C_0=1,\qquad
C_{n+1}=\sum_{i=0}^{n}C_iC_{n-i}\quad(n\ge0).
\]

Một vài giá trị đầu tiên:

| \(n\) | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| \(C_n\) | 1 | 1 | 2 | 5 | 14 | 42 | 132 |

Công thức đóng của số Catalan là

\[
\boxed{C_n=\frac{1}{n+1}\binom{2n}{n}}.
\]

Số Catalan không chỉ là một công thức. Cùng một giá trị \(C_n\) đếm nhiều loại đối tượng khác nhau, miễn là có thể xây dựng một phép tương ứng một-một (song ánh) giữa chúng. Nhận ra các song ánh này giúp ta chuyển một bài toán khó sang một mô hình quen thuộc hơn.

## 2. Dãy ngoặc đúng và đường đi Dyck

Một dãy ngoặc gồm \(n\) cặp ngoặc là **đúng** nếu:

- Tổng số dấu mở bằng tổng số dấu đóng.
- Trong mọi tiền tố của dãy, số dấu mở không ít hơn số dấu đóng.

Ví dụ, với 3 cặp ngoặc, các dãy đúng là:

~~~text
((()))
(()())
(())()
()(())
()()()
~~~

Có 5 dãy, do đó \(C_3=5\).

Ta có thể chuyển dãy ngoặc thành một đường đi trên lưới:

- Mỗi dấu mở tương ứng với một bước lên \(U=(1,1)\).
- Mỗi dấu đóng tương ứng với một bước xuống \(D=(1,-1)\).

Một dãy ngoặc đúng tương ứng với một đường đi bắt đầu ở độ cao 0, kết thúc ở độ cao 0 sau \(2n\) bước và không bao giờ đi xuống dưới trục ngang. Đường đi như vậy được gọi là **đường đi Dyck** có bán độ dài \(n\).

Chẳng hạn, dãy ngoặc mở-đóng-mở-đóng-đóng-đóng được đổi thành các bước \(U,U,D,U,D,D\). Điều kiện mọi tiền tố có số dấu mở ít nhất bằng số dấu đóng chính là điều kiện đường đi không xuống dưới độ cao 0.

Vì phép đổi này có thể thực hiện ngược lại một cách duy nhất, số dãy ngoặc đúng có \(n\) cặp bằng số đường đi Dyck bán độ dài \(n\), tức là \(C_n\).

## 3. Suy ra công thức truy hồi bằng cấu trúc phân rã

Xét một dãy ngoặc đúng không rỗng. Ta có thể viết duy nhất dãy đó dưới dạng

\[
(\ A\ )\ B,
\]

trong đó \(A\) và \(B\) đều là dãy ngoặc đúng. Phần nằm trong cặp ngoặc ngoài cùng là \(A\); phần còn lại sau cặp ngoặc đó là \(B\).

Giả sử \(A\) có \(i\) cặp ngoặc. Vì toàn bộ dãy có \(n+1\) cặp nên \(B\) có \(n-i\) cặp. Có \(C_i\) cách chọn \(A\) và \(C_{n-i}\) cách chọn \(B\). Cộng theo mọi giá trị \(i\) từ 0 đến \(n\), ta được

\[
C_{n+1}=\sum_{i=0}^{n}C_iC_{n-i}.
\]

Đây là **phép chập Catalan**. Ý nghĩa của nó là một cấu trúc cỡ \(n+1\) được tạo bằng cách ghép hai cấu trúc con có kích thước cộng lại thành \(n\), với một cặp thành phần bao ngoài.

**Ví dụ tính \(C_4\):**

\[
\begin{aligned}
C_4
&=C_0C_3+C_1C_2+C_2C_1+C_3C_0\\
&=1\cdot5+1\cdot2+2\cdot1+5\cdot1\\
&=14.
\end{aligned}
\]

## 4. Chứng minh công thức đóng bằng nguyên lý phản xạ

Để đếm đường đi Dyck bán độ dài \(n\), trước tiên xét tất cả các đường đi gồm \(n\) bước lên và \(n\) bước xuống. Không yêu cầu chúng tránh phần dưới trục ngang. Số đường đi như vậy là

\[
\binom{2n}{n},
\]

vì ta chỉ cần chọn \(n\) trong \(2n\) vị trí để đặt bước lên.

Bây giờ loại các đường đi **xấu**, tức là có ít nhất một thời điểm đi xuống độ cao \(-1\). Với mỗi đường đi xấu, tìm lần đầu tiên đường đi chạm độ cao \(-1\), rồi phản xạ (đổi bước lên thành bước xuống và ngược lại) toàn bộ đoạn từ đầu đến thời điểm đó.

Phép phản xạ tạo ra một đường đi có \(n+1\) bước lên và \(n-1\) bước xuống. Ngược lại, mọi đường đi có \(n+1\) bước lên và \(n-1\) bước xuống đều có thể khôi phục duy nhất đường đi xấu ban đầu bằng cách phản xạ đến lần đầu tiên chạm độ cao \(1\). Vì vậy, số đường đi xấu là

\[
\binom{2n}{n-1}.
\]

Số đường đi Dyck bằng tổng số đường đi trừ số đường đi xấu:

\[
\begin{aligned}
C_n
&=\binom{2n}{n}-\binom{2n}{n-1}\\
&=\binom{2n}{n}\left(1-\frac{n}{n+1}\right)\\
&=\boxed{\frac{1}{n+1}\binom{2n}{n}}.
\end{aligned}
\]

Lập luận phản xạ cho thấy hệ số \(1/(n+1)\) xuất hiện vì ta loại chính xác những đường đi vi phạm điều kiện không âm, chứ không phải chỉ vì có một phép chia hình thức.

## 5. Các cấu trúc được đếm bởi số Catalan

### 5.1. Cây nhị phân đầy đủ có thứ tự

Cây nhị phân đầy đủ là cây mà mỗi nút trong có đúng hai con: con trái và con phải. Hai vị trí trái và phải được phân biệt, nên đây là cây có thứ tự.

Số cây nhị phân đầy đủ có \(n\) nút trong là \(C_n\). Quy ước cây chỉ có một lá và không có nút trong ứng với \(C_0=1\).

Để thấy truy hồi, xét nút gốc. Nếu cây con trái có \(i\) nút trong thì cây con phải có \(n-1-i\) nút trong. Có \(C_iC_{n-1-i}\) cách chọn hai cây con. Cộng theo mọi \(i\):

\[
C_n=\sum_{i=0}^{n-1}C_iC_{n-1-i}.
\]

Đổi chỉ số, ta thu được truy hồi Catalan đã nêu ở trên.

Ví dụ, với 3 nút trong có 5 hình dạng cây nhị phân đầy đủ có thứ tự. Đây cũng là số hình dạng cây nhị phân tìm kiếm có 3 khóa phân biệt đã được sắp thứ tự, nếu ta chỉ đếm hình dạng và không đếm thứ tự chèn.

### 5.2. Cách đặt ngoặc đầy đủ cho phép toán kết hợp

Với \(n+1\) toán hạng theo thứ tự cố định, có \(C_n\) cách đặt ngoặc đầy đủ cho một phép toán hai ngôi có tính kết hợp.

Ví dụ, với bốn toán hạng \(a,b,c,d\), có 5 cách:

\[
\begin{aligned}
&(((ab)c)d),\\
&((a(bc))d),\\
&(a((bc)d)),\\
&(a(b(cd))),\\
&((ab)(cd)).
\end{aligned}
\]

Mỗi cách đặt ngoặc tương ứng với một cây nhị phân đầy đủ có thứ tự: các toán hạng là lá, còn phép toán là nút trong. Do đó số cách đặt ngoặc cho \(n+1\) toán hạng là \(C_n\).

Điều kiện các toán hạng giữ nguyên thứ tự rất quan trọng. Nếu cho phép hoán vị toán hạng, đây là một bài toán đếm khác.

### 5.3. Phép tam giác hóa đa giác lồi

Một đa giác lồi có \(n+2\) đỉnh có đúng \(C_n\) cách chia thành các tam giác bằng các đường chéo không cắt nhau bên trong đa giác.

Để lập truy hồi, cố định một cạnh làm cạnh đáy. Trong mỗi phép tam giác hóa, cạnh đáy thuộc về đúng một tam giác. Chọn đỉnh thứ ba của tam giác đó sẽ chia phần còn lại thành hai đa giác nhỏ hơn ở hai phía. Nếu hai phần tương ứng với các chỉ số \(i\) và \(n-1-i\), số cách kết hợp là \(C_iC_{n-1-i}\). Cộng trên mọi lựa chọn đỉnh thứ ba thu được truy hồi Catalan.

Chẳng hạn, một ngũ giác lồi có \(C_3=5\) phép tam giác hóa.

### 5.4. Phân hoạch không giao cắt

Đặt \(n\) điểm theo thứ tự trên một đường tròn. Một phân hoạch chia các điểm thành những khối rời nhau. Phân hoạch được gọi là **không giao cắt** nếu không tồn tại hai khối chứa các điểm đan xen theo thứ tự vòng tròn, chẳng hạn hai khối có các điểm lần lượt xuất hiện theo thứ tự \(a,b,c,d\), trong đó \(a,c\) thuộc một khối và \(b,d\) thuộc khối kia.

Số phân hoạch không giao cắt của \(n\) điểm là \(C_n\). Khái niệm này xuất hiện trong tổ hợp, đại số và lý thuyết xác suất.

## 6. Bảng nhận diện các mô hình Catalan

| Đối tượng | Tham số ứng với \(C_n\) |
|---|---|
| Dãy ngoặc đúng | \(n\) cặp ngoặc |
| Đường đi Dyck | \(n\) bước lên và \(n\) bước xuống |
| Cây nhị phân đầy đủ có thứ tự | \(n\) nút trong |
| Cách đặt ngoặc đầy đủ | \(n+1\) toán hạng theo thứ tự cố định |
| Tam giác hóa đa giác lồi | Đa giác có \(n+2\) đỉnh |
| Phân hoạch không giao cắt | \(n\) điểm theo thứ tự vòng tròn |

Các mô hình trong bảng có cách mô tả khác nhau, nhưng số lượng bằng nhau nhờ tồn tại các song ánh. Khi gặp một bài toán mới, hãy tìm cách biểu diễn cấu trúc của nó thành một trong những mô hình trên hoặc chứng minh một truy hồi có cùng điều kiện đầu và cùng công thức phân rã.

## 7. Tính số Catalan bằng quy hoạch động

Từ truy hồi, ta có thể tính các số Catalan lần lượt từ nhỏ đến lớn. Mỗi giá trị chỉ phụ thuộc vào các giá trị đứng trước nó.

~~~text
Catalan(n):
    C[0] = 1
    for m = 1 to n:
        C[m] = 0
        for i = 0 to m - 1:
            C[m] = C[m] + C[i] * C[m - 1 - i]
    return C[n]
~~~

Vòng lặp ngoài thực hiện \(n\) lần. Với mỗi \(m\), vòng lặp trong thực hiện \(m\) lần. Tổng số phép nhân và cộng là

\[
\sum_{m=1}^{n}m=\frac{n(n+1)}{2},
\]

nên thời gian tính là \(O(n^2)\) phép toán số học và bộ nhớ là \(O(n)\) số nguyên.

Số Catalan tăng rất nhanh. Trong cài đặt thực tế, kiểu số nguyên cố định có thể tràn khi \(n\) lớn; cần dùng số nguyên độ dài tùy ý hoặc số học modulo nếu bài toán chỉ yêu cầu phần dư.

Nếu cần tính một giá trị đơn lẻ và có phép tính tổ hợp chính xác, có thể dùng công thức đóng

\[
C_n=\binom{2n}{n}/(n+1).
\]

Khi dùng số học modulo, không được mặc nhiên chia cho \(n+1\): phép chia modulo chỉ hợp lệ khi \(n+1\) có nghịch đảo modulo đang dùng. Truy hồi quy hoạch động với phép cộng và nhân modulo tránh được yêu cầu nghịch đảo này.

## 8. Tốc độ tăng trưởng

Dùng công thức Stirling cho giai thừa, ta có xấp xỉ

\[
\boxed{C_n\sim\frac{4^n}{\sqrt{\pi}\,n^{3/2}}}.
\]

Vì vậy, số Catalan tăng gần theo hàm mũ \(4^n\), có thêm thừa số giảm \(n^{3/2}\). Điều này giải thích vì sao số cấu trúc có thể rất lớn ngay cả khi số nút, số cặp ngoặc hoặc số đỉnh chỉ tăng vừa phải.

Trong phân tích thuật toán, cần phân biệt hai việc: tính giá trị \(C_n\) bằng quy hoạch động mất \(O(n^2)\) phép toán số học theo truy hồi ở trên, còn liệt kê toàn bộ \(C_n\) cấu trúc phải tốn ít nhất thời gian tỷ lệ với số cấu trúc được xuất ra. Một thuật toán liệt kê không thể chạy trong thời gian đa thức theo \(n\) nếu đầu ra có kích thước tăng theo hàm mũ.

## 9. Những nhầm lẫn thường gặp

- **Quên điều kiện tiền tố:** một dãy có \(n\) dấu mở và \(n\) dấu đóng chưa chắc là dãy ngoặc đúng. Ví dụ **)(()** có số dấu mở và đóng bằng nhau nhưng tiền tố đầu tiên đã vi phạm.
- **Đếm mọi đường đi cân bằng:** \(\binom{2n}{n}\) đếm cả đường đi đi xuống dưới trục ngang. Số Catalan chỉ đếm những đường đi không âm.
- **Nhầm chỉ số:** \(C_n\) đếm dãy ngoặc có \(n\) cặp, cây nhị phân đầy đủ có \(n\) nút trong, hoặc cách đặt ngoặc cho \(n+1\) toán hạng.
- **Bỏ qua thứ tự:** cây nhị phân có thứ tự phân biệt cây con trái và cây con phải. Nếu bỏ thứ tự, số cấu trúc không còn nhất thiết là số Catalan.
- **Nhầm hình dạng cây với thứ tự chèn:** \(C_n\) đếm số hình dạng cây nhị phân tìm kiếm với \(n\) khóa phân biệt đã cố định thứ tự. Nó không trực tiếp đếm số hoán vị chèn tạo ra từng hình dạng.

## 10. Bài tập tự kiểm tra

**Bài 1.** Có bao nhiêu dãy ngoặc đúng gồm 4 cặp ngoặc? Hãy tính bằng truy hồi Catalan và kiểm tra bằng công thức đóng.

**Bài 2.** Một đa giác lồi có 7 đỉnh. Có bao nhiêu cách tam giác hóa đa giác bằng các đường chéo không cắt nhau?

**Bài 3.** Có bao nhiêu cách đặt ngoặc đầy đủ cho phép nhân 5 ma trận theo thứ tự đã cho?

**Bài 4.** Giải thích vì sao số cây nhị phân đầy đủ có thứ tự với 3 nút trong bằng số dãy ngoặc đúng có 3 cặp.

**Đáp án kiểm tra:**

- Bài 1: \(C_4=14\).
- Bài 2: \(C_5=42\).
- Bài 3: \(C_4=14\).
- Bài 4: Mỗi nút trong của cây được biểu diễn bằng một cặp ngoặc bao quanh biểu diễn của cây con trái và cây con phải; lá ứng với cấu trúc rỗng. Phép phân rã tại nút gốc cho cùng truy hồi Catalan và tạo ra một tương ứng một-một.

Số Catalan là công cụ nhận diện và đếm các cấu trúc đệ quy có thứ tự. Khi xác định được cấu trúc con, cách ghép chúng và điều kiện hợp lệ, ta có thể thiết lập truy hồi, chứng minh công thức đóng và chọn thuật toán tính phù hợp với quy mô bài toán.
