# Cộng và nhân hàm sinh để kết hợp phép đếm

Trong tổ hợp, một bài toán thường được xây dựng từ những lựa chọn nhỏ hơn. Một đối tượng có thể được tạo theo một trong nhiều trường hợp loại trừ nhau, hoặc được ghép từ nhiều thành phần độc lập. **Phép cộng hàm sinh** mô tả việc chọn một trong các nhóm đối tượng; **phép nhân hàm sinh** mô tả việc kết hợp các thành phần sao cho kích thước tổng bằng tổng kích thước từng phần.

Hai phép toán này biến cách phân rã bài toán đếm thành phép biến đổi đại số trên chuỗi lũy thừa. Chúng đặc biệt hữu ích khi đếm tập con, chuỗi ký tự, cách phân phối vật, nghiệm nguyên không âm của phương trình và các cấu trúc được ghép từ nhiều bộ phận.

## 1. Hàm sinh thường

Cho dãy số \(a_0,a_1,a_2,\ldots\). **Hàm sinh thường** (ordinary generating function, viết tắt OGF) của dãy là chuỗi lũy thừa hình thức:

\[
A(x)=\sum_{n=0}^{\infty}a_nx^n
=a_0+a_1x+a_2x^2+\cdots.
\]

Hệ số \(a_n\) được đặt cạnh \(x^n\). Trong bài toán tổ hợp, thường hiểu \(a_n\) là số đối tượng có kích thước \(n\). Biến \(x\) đánh dấu kích thước:

- \(x^0\): đối tượng có kích thước 0.
- \(x^1\): đối tượng có kích thước 1.
- \(x^2\): đối tượng có kích thước 2.
- Tổng quát, \(a_nx^n\) biểu diễn \(a_n\) đối tượng có kích thước \(n\).

Ví dụ, nếu có 1 cách tạo đối tượng kích thước 0, 3 cách tạo đối tượng kích thước 1 và 2 cách tạo đối tượng kích thước 2, hàm sinh bắt đầu:

\[
A(x)=1+3x+2x^2+\cdots.
\]

Trong tổ hợp, ta thường làm việc với chuỗi lũy thừa hình thức. Khi đó, không cần giả sử \(x\) là một số thực hay chuỗi hội tụ; ta so sánh và biến đổi các hệ số theo từng lũy thừa.

## 2. Phép cộng hàm sinh

Cho hai dãy \(a_n\) và \(b_n\), có hàm sinh:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n.
\]

Khi cộng hai hàm sinh:

\[
\begin{aligned}
A(x)+B(x)
&=(a_0+b_0)+(a_1+b_1)x\\
&\quad +(a_2+b_2)x^2+\cdots\\
&=\sum_{n\ge0}(a_n+b_n)x^n.
\end{aligned}
\]

Vì vậy, hệ số của \(x^n\) trong \(A(x)+B(x)\) là \(a_n+b_n\).

### 2.1. Ý nghĩa tổ hợp: chọn một trong hai trường hợp

Giả sử:

- Có \(a_n\) đối tượng loại A kích thước \(n\).
- Có \(b_n\) đối tượng loại B kích thước \(n\).
- Hai loại được phân biệt, không có đối tượng nào bị đếm ở cả hai loại.

Khi chọn một đối tượng thuộc loại A hoặc loại B, số đối tượng kích thước \(n\) là:

\[
a_n+b_n.
\]

Do đó hàm sinh của hợp rời nhau hai lớp đối tượng là:

\[
\boxed{C(x)=A(x)+B(x)}.
\]

Phép cộng tương ứng với **hợp rời nhau** (disjoint union): mỗi đối tượng được xác định là thuộc đúng một trong các trường hợp.

### 2.2. Ví dụ: chuỗi nhị phân không rỗng

Xét các chuỗi nhị phân có độ dài \(n\). Với \(n\ge1\), chia chúng thành hai lớp:

- Chuỗi kết thúc bằng 0.
- Chuỗi kết thúc bằng 1.

Hai lớp không giao nhau và mỗi lớp có \(2^{n-1}\) chuỗi, vì \(n-1\) vị trí đầu có thể chọn tự do.

Hàm sinh của mỗi lớp, tính từ độ dài 1, là:

\[
A(x)=B(x)=\sum_{n\ge1}2^{n-1}x^n
=\frac{x}{1-2x}.
\]

Hàm sinh của tất cả chuỗi nhị phân không rỗng:

\[
\begin{aligned}
C(x)&=A(x)+B(x)\\
&=\frac{x}{1-2x}+\frac{x}{1-2x}\\
&=\frac{2x}{1-2x}.
\end{aligned}
\]

Nếu tính cả chuỗi rỗng, ta cộng thêm 1:

\[
1+C(x)=1+\frac{2x}{1-2x}
=\frac1{1-2x}.
\]

Khai triển:

\[
\frac1{1-2x}=1+2x+4x^2+8x^3+\cdots,
\]

đúng với việc có \(2^n\) chuỗi nhị phân độ dài \(n\), kể cả một chuỗi rỗng khi \(n=0\).

## 3. Khi nào không được cộng trực tiếp?

Phép cộng đếm đúng khi các trường hợp rời nhau hoặc khi ta đã gắn nhãn loại để phân biệt chúng. Nếu một đối tượng có thể thuộc đồng thời cả hai lớp, cộng \(a_n+b_n\) sẽ đếm đối tượng giao nhau hai lần.

Nếu hai lớp \(A_n,B_n\) có giao, số phần tử của hợp là:

\[
|A_n\cup B_n|
=|A_n|+|B_n|-|A_n\cap B_n|.
\]

Ở mức hàm sinh, nếu \(I(x)\) là hàm sinh của phần giao, ta có:

\[
\boxed{C(x)=A(x)+B(x)-I(x)}.
\]

Ví dụ, khi đếm các số nguyên từ 1 đến 20 chia hết cho 2 hoặc chia hết cho 3:

- Có 10 số chia hết cho 2.
- Có 6 số chia hết cho 3.
- Có 3 số chia hết cho cả 2 và 3.

Vì vậy số số chia hết cho 2 hoặc 3 là \(10+6-3=13\), không phải 16.

Trong bài toán hàm sinh, trước khi dùng phép cộng, hãy kiểm tra các lớp đối tượng có thật sự rời nhau hay chưa.

## 4. Phép nhân hai hàm sinh

Cho:

\[
A(x)=\sum_{i\ge0}a_ix^i,\qquad
B(x)=\sum_{j\ge0}b_jx^j.
\]

Nhân hai chuỗi:

\[
A(x)B(x)
=\left(\sum_{i\ge0}a_ix^i\right)
\left(\sum_{j\ge0}b_jx^j\right).
\]

Để tạo ra lũy thừa \(x^n\), ta phải chọn hai số mũ \(i,j\) sao cho:

\[
i+j=n.
\]

Do đó:

\[
\begin{aligned}
A(x)B(x)
&=\sum_{n\ge0}
\left(\sum_{i=0}^{n}a_i b_{n-i}\right)x^n.
\end{aligned}
\]

Vậy hệ số của \(x^n\) trong tích là:

\[
\boxed{c_n=\sum_{i=0}^{n}a_i b_{n-i}}.
\]

Phép tính này được gọi là **tích chập** (convolution) của hai dãy hệ số.

## 5. Ý nghĩa tổ hợp của phép nhân

Giả sử một đối tượng được tạo từ một cặp có thứ tự \((u,v)\), trong đó:

- \(u\) thuộc lớp A, có kích thước \(i\).
- \(v\) thuộc lớp B, có kích thước \(j\).
- Kích thước của cặp là \(i+j\).

Có \(a_i\) cách chọn \(u\) và \(b_j\) cách chọn \(v\), nên có:

\[
a_i b_j
\]

cặp như vậy. Để tổng kích thước bằng \(n\), cộng qua mọi cách phân chia \(n=i+j\):

\[
c_n=\sum_{i=0}^{n}a_i b_{n-i}.
\]

Do đó:

\[
\boxed{C(x)=A(x)B(x)}
\]

là hàm sinh của lớp các cặp thành phần độc lập có kích thước cộng được.

Điểm quan trọng: phép nhân ở đây đếm **cặp có thứ tự**. Nếu đổi vị trí hai thành phần tạo ra cùng một đối tượng, cần mô hình hóa riêng để tránh đếm trùng.

### 5.1. Ví dụ nhỏ về tích chập

Cho:

\[
A(x)=1+2x+x^2,\qquad B(x)=1+x.
\]

Nhân:

\[
\begin{aligned}
C(x)&=(1+2x+x^2)(1+x)\\
&=1+3x+3x^2+x^3.
\end{aligned}
\]

Hệ số có thể được hiểu theo kích thước:

| Kích thước \(n\) | Các cách phân chia \(i+j=n\) | Hệ số \(c_n\) |
|---:|---|---:|
| 0 | \(1\cdot1\) | 1 |
| 1 | \(2\cdot1+1\cdot1\) | 3 |
| 2 | \(1\cdot1+2\cdot1\) | 3 |
| 3 | \(1\cdot1\) | 1 |

Hệ số \(3\) tại \(x^2\) gồm một cách chọn thành phần A kích thước 2 và B kích thước 0, cùng hai cách chọn A kích thước 1 và B kích thước 1.

## 6. Kết hợp nhiều thành phần

Nếu một đối tượng gồm ba thành phần độc lập, có hàm sinh lần lượt là \(A(x),B(x),C(x)\), hàm sinh của đối tượng ghép là:

\[
D(x)=A(x)B(x)C(x).
\]

Phép nhân có tính kết hợp:

\[
(A(x)B(x))C(x)=A(x)(B(x)C(x)).
\]

Vì vậy, ta có thể ghép các thành phần theo từng cặp mà không làm thay đổi kết quả.

Nếu một cấu trúc có \(m\) thành phần độc lập và mỗi thành phần có hàm sinh \(A_i(x)\), hàm sinh chung là:

\[
\boxed{A_1(x)A_2(x)\cdots A_m(x)}.
\]

Nếu tất cả thành phần có cùng hàm sinh \(A(x)\), tích trở thành \(A(x)^m\).

## 7. Ví dụ: đếm tập con của một tập hữu hạn

Cho tập \(U=\{u_1,u_2,\ldots,u_m\}\). Với mỗi phần tử \(u_i\), khi xây dựng một tập con, có hai lựa chọn:

- Không chọn \(u_i\), đóng góp kích thước 0, có hàm sinh \(1\).
- Chọn \(u_i\), đóng góp kích thước 1, có hàm sinh \(x\).

Hàm sinh của lựa chọn cho một phần tử là:

\[
1+x.
\]

Các phần tử được xét độc lập, nên hàm sinh của mọi tập con là:

\[
\boxed{(1+x)^m}.
\]

Theo khai triển nhị thức Newton:

\[
(1+x)^m=\sum_{k=0}^{m}\binom mkx^k.
\]

Hệ số của \(x^k\) là \(\binom mk\), đúng bằng số tập con có \(k\) phần tử. Thay \(x=1\), tổng số tập con là:

\[
2^m.
\]

### 7.1. Ví dụ với ba phần tử

Với \(U=\{a,b,c\}\):

\[
(1+x)^3=1+3x+3x^2+x^3.
\]

Có:

- 1 tập con kích thước 0.
- 3 tập con kích thước 1.
- 3 tập con kích thước 2.
- 1 tập con kích thước 3.

Tổng cộng \(1+3+3+1=8\) tập con.

## 8. Ví dụ: chọn số lượng vật từ nhiều loại

Giả sử có hai loại vật:

- Loại A có kích thước 1 và được chọn không giới hạn số lượng.
- Loại B có kích thước 2 và được chọn không giới hạn số lượng.

Số cách chọn \(i\) vật loại A có hàm sinh:

\[
1+x+x^2+\cdots=\frac1{1-x}.
\]

Số cách chọn \(j\) vật loại B, mỗi vật đóng góp kích thước 2, có hàm sinh:

\[
1+x^2+x^4+\cdots=\frac1{1-x^2}.
\]

Hai lựa chọn độc lập, nên hàm sinh tổng:

\[
\boxed{F(x)=\frac1{(1-x)(1-x^2)}}.
\]

Hệ số của \(x^n\) đếm số nghiệm nguyên không âm của:

\[
a+2b=n.
\]

Ví dụ với \(n=4\), các nghiệm là:

\[
(a,b)=(4,0),(2,1),(0,2).
\]

Vì vậy hệ số của \(x^4\) bằng 3.

## 9. Ví dụ: tổng các phần tử có kích thước 1 hoặc 2

Xét các dãy có thứ tự gồm các phần tử, mỗi phần tử có kích thước 1 hoặc 2. Kích thước của cả dãy là tổng kích thước các phần tử.

Hàm sinh của một phần tử là:

\[
P(x)=x+x^2.
\]

Một dãy có thể gồm 0, 1, 2, ... phần tử. Vì vậy hàm sinh của mọi dãy là:

\[
\begin{aligned}
F(x)&=1+P(x)+P(x)^2+P(x)^3+\cdots\\
&=\frac1{1-P(x)}\\
&=\boxed{\frac1{1-x-x^2}}.
\end{aligned}
\]

Gọi \(f_n\) là số dãy có tổng kích thước \(n\). Từ:

\[
(1-x-x^2)F(x)=1
\]

ta suy ra:

\[
f_0=1,\quad f_1=1,\quad
f_n=f_{n-1}+f_{n-2}\quad(n\ge2).
\]

Đây là truy hồi Fibonacci. Ví dụ:

| \(n\) | Các cách phân tích thành 1 và 2 | \(f_n\) |
|---:|---|---:|
| 0 | Dãy rỗng | 1 |
| 1 | 1 | 1 |
| 2 | 1+1; 2 | 2 |
| 3 | 1+1+1; 1+2; 2+1 | 3 |
| 4 | 1+1+1+1; 1+1+2; 1+2+1; 2+1+1; 2+2 | 5 |

Thứ tự các phần tử được giữ lại. Chẳng hạn \(1+2\) và \(2+1\) là hai dãy khác nhau.

## 10. Phép cộng và phép nhân trong một mô hình tổ hợp

Một cấu trúc phức hợp thường được mô tả bằng hai thao tác:

- **Chọn một nhánh:** đối tượng thuộc loại A hoặc loại B. Nếu hai loại rời nhau, cộng hàm sinh \(A(x)+B(x)\).
- **Ghép các thành phần:** đối tượng gồm thành phần A và thành phần B. Nếu kích thước cộng được và lựa chọn độc lập, nhân hàm sinh \(A(x)B(x)\).

Ví dụ, một mã gồm:

1. Một tiền tố thuộc loại A hoặc loại B.
2. Tiếp theo là một hậu tố thuộc lớp C.

Nếu tiền tố có hàm sinh \(A(x)+B(x)\), còn hậu tố có hàm sinh \(C(x)\), hàm sinh của mã là:

\[
(A(x)+B(x))C(x).
\]

Theo tính phân phối:

\[
(A(x)+B(x))C(x)=A(x)C(x)+B(x)C(x).
\]

Hai vế diễn tả hai cách phân loại cùng một cấu trúc: chọn tiền tố trước rồi ghép hậu tố, hoặc tách thành hai loại mã theo tiền tố.

## 11. Hệ số tích và thuật toán tích chập

Nếu:

\[
C(x)=A(x)B(x),
\]

thì:

\[
c_n=\sum_{i=0}^{n}a_i b_{n-i}.
\]

Đây là phép tích chập rời rạc. Với hai dãy hữu hạn có \(N+1\) hệ số, cách tính trực tiếp mọi hệ số tích dùng các tổng:

~~~text
for n = 0 .. 2*N:
    c[n] = 0
    for i = 0 .. n:
        if i <= N and n-i <= N:
            c[n] += a[i] * b[n-i]
~~~

Với hai đa thức có bậc không quá \(N\), cách nhân trực tiếp cần \(O(N^2)\) phép nhân và cộng hệ số. Các thuật toán nhân nhanh như FFT có thể giảm thời gian khi dãy đủ dài và điều kiện số học phù hợp.

Trong bài toán tổ hợp, tích chập cũng là cách tính số cách chia tổng kích thước \(n\) giữa hai thành phần. Vì vậy, cùng một công thức vừa có ý nghĩa đếm, vừa có cách triển khai thuật toán.

## 12. Hàm sinh thường và hàm sinh mũ

Các quy tắc cộng và nhân ở trên được phát biểu cho **hàm sinh thường**:

\[
A(x)=\sum_{n\ge0}a_nx^n.
\]

Với **hàm sinh mũ** (exponential generating function, EGF):

\[
\widehat A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!},
\]

quy tắc cộng vẫn cộng các hệ số đếm theo cùng cách, nhưng quy tắc nhân có dạng hệ số nhị thức:

\[
\widehat A(x)\widehat B(x)
=\sum_{n\ge0}
\left(
\sum_{k=0}^{n}\binom nk a_kb_{n-k}
\right)\frac{x^n}{n!}.
\]

Hệ số \(\binom nk\) xuất hiện vì khi ghép hai cấu trúc có nhãn trên tổng cộng \(n\) nhãn, cần chọn \(k\) nhãn cho thành phần thứ nhất. Vì vậy, không được dùng lẫn công thức tích chập OGF và EGF.

## 13. Quy trình chọn phép cộng hay phép nhân

Khi chuyển một bài toán đếm thành hàm sinh, hãy làm theo các bước:

1. Xác định kích thước của đối tượng và ý nghĩa của hệ số \(a_n\).
2. Chia đối tượng thành các trường hợp hoặc thành phần nhỏ.
3. Nếu đối tượng thuộc đúng một trong nhiều lớp rời nhau, dùng phép cộng.
4. Nếu đối tượng được tạo bằng cách chọn độc lập một thành phần từ mỗi lớp và kích thước cộng được, dùng phép nhân.
5. Kiểm tra thứ tự có quan trọng không; tích thông thường đếm cặp có thứ tự.
6. Kiểm tra các trường hợp có giao nhau hoặc có thể tạo cùng một đối tượng theo nhiều cách không.
7. Khai triển hoặc tính hệ số cần thiết, rồi đối chiếu với vài trường hợp nhỏ.

Một phép toán đại số chỉ mô tả đúng bài toán nếu phép phân rã tổ hợp phía sau nó đúng.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Cộng hàm sinh của hai lớp có giao | Đối tượng giao nhau bị đếm hai lần | Phân rã rời nhau hoặc dùng bao hàm – loại trừ |
| Nhân hàm sinh nhưng kích thước không cộng được | Số mũ của tích biểu diễn tổng số mũ | Định nghĩa lại kích thước hoặc dùng biến đánh dấu phù hợp |
| Quên tích đếm cặp có thứ tự | Đổi chỗ hai thành phần có thể bị đếm như cấu trúc mới | Xác định rõ đối tượng có thứ tự hay không |
| Dùng \(a_nb_n\) làm hệ số tích | Không xét mọi cách phân chia \(n=i+j\) | Dùng tích chập \(\sum_{i=0}^{n}a_i b_{n-i}\) |
| Bỏ hệ số \(x^0\) | Có thể mất trường hợp thành phần rỗng hoặc kích thước 0 | Xác định rõ có cho phép thành phần rỗng không |
| Nhầm OGF với EGF | Tích EGF có hệ số nhị thức | Ghi rõ loại hàm sinh trước khi nhân |
| Dùng phép cộng cho các trường hợp không loại trừ nhau | Một đối tượng có thể bị tính nhiều lần | Tạo nhãn trường hợp hoặc trừ phần giao |
| Coi chuỗi lũy thừa hình thức luôn cần hội tụ | Đếm hệ số không nhất thiết cần giá trị số của \(x\) | Phân biệt chuỗi hình thức với chuỗi hàm giải tích |

## 15. Bài tập tự kiểm tra

**Câu 1.** Nếu \(A(x)=1+2x+x^2\) và \(B(x)=1+x\), hãy tính \(A(x)+B(x)\).

**Câu 2.** Với cùng hai hàm sinh ở câu 1, hãy tính \(A(x)B(x)\) và giải thích hệ số của \(x^2\).

**Câu 3.** Có \(m\) phần tử phân biệt. Dùng hàm sinh để chứng minh số tập con có đúng \(k\) phần tử là \(\binom mk\).

**Câu 4.** Một loại vật có kích thước 1 và một loại vật có kích thước 2, mỗi loại được chọn không giới hạn. Viết hàm sinh đếm các cách chọn có tổng kích thước \(n\), rồi tìm số cách khi \(n=6\).

**Câu 5.** Vì sao hàm sinh \(\frac1{1-x-x^2}\) đếm các dãy có thứ tự gồm các phần tử kích thước 1 hoặc 2?

**Câu 6.** Hai lớp đối tượng A và B có giao. Có thể cộng trực tiếp hàm sinh của chúng không? Giải thích.

**Câu 7.** Viết công thức hệ số của tích hai OGF và của tích hai EGF, nêu điểm khác nhau.

### Gợi ý đáp án

1. \(A(x)+B(x)=2+3x+x^2\).
2. \(A(x)B(x)=1+3x+3x^2+x^3\). Hệ số \(x^2\) là \(1\cdot1+2\cdot1=3\), tương ứng hai cách chia kích thước \(2=2+0=1+1\).
3. Mỗi phần tử có hai lựa chọn không lấy hoặc lấy, nên hàm sinh là \((1+x)^m\). Theo nhị thức Newton, hệ số \(x^k\) là \(\binom mk\).
4. Hàm sinh là \(1/((1-x)(1-x^2))\). Với \(n=6\), giải \(a+2b=6\) có \(b=0,1,2,3\), nên có 4 cách.
5. Một phần tử có hàm sinh \(x+x^2\); một dãy là chuỗi gồm 0 hoặc nhiều phần tử, nên hàm sinh là \(1+(x+x^2)+(x+x^2)^2+\cdots=1/(1-x-x^2)\). Phép nhân giữ thứ tự các phần tử.
6. Không. Cần trừ hàm sinh của phần giao hoặc phân rã thành các trường hợp rời nhau trước khi cộng.
7. OGF: \(c_n=\sum_{k=0}^na_kb_{n-k}\). EGF: \(c_n=\sum_{k=0}^n\binom nk a_kb_{n-k}\). Hệ số nhị thức trong EGF phản ánh việc phân phối nhãn.

## Kết luận

Với hàm sinh thường, phép cộng \(A(x)+B(x)\) cộng số đối tượng cùng kích thước từ hai lớp rời nhau; phép nhân \(A(x)B(x)\) ghép các cặp thành phần độc lập có kích thước cộng được. Hệ số của tích là tích chập \(\sum_{i=0}^na_i b_{n-i}\). Các quy tắc này dẫn đến những mô hình đếm quen thuộc như tập con, cách chọn vật theo kích thước và dãy ghép từ các phần tử nhỏ. Muốn dùng đúng, cần kiểm tra tính rời nhau khi cộng, tính độc lập và thứ tự khi nhân, đồng thời phân biệt hàm sinh thường với hàm sinh mũ.
