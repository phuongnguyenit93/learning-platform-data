# Cộng và nhân hàm sinh để kết hợp phép đếm

## 1. Từ cách tạo đối tượng đến phép toán trên hàm sinh

Nhiều bài toán đếm xây dựng đối tượng theo một trong hai cách:

- Chọn một đối tượng thuộc loại A **hoặc** thuộc loại B.
- Chọn một thành phần thuộc loại A **và** một thành phần thuộc loại B, rồi ghép chúng lại.

Khi các điều kiện của mô hình được xác định đúng, hai cách xây dựng này tương ứng với phép cộng và phép nhân hàm sinh.

Trong chương **Hàm sinh**, điều cần học không chỉ là nhân các biểu thức đại số mà còn là giải thích mỗi hệ số đang đếm gì. Đối với nền tảng toán học của khoa học máy tính, cách tiếp cận này giúp chuyển một quy tắc kết hợp dữ liệu, một giới hạn tài nguyên hoặc một cách phân rã cấu trúc thành công thức có thể tính toán và chứng minh.

Bài này dùng **hàm sinh thông thường**, viết tắt OGF. Nếu \(a_n\) là số đối tượng loại A có kích thước \(n\), ta đặt:

\[
A(x)=\sum_{n\ge0}a_nx^n.
\]

Ký hiệu \([x^n]A(x)=a_n\) lấy hệ số của \(x^n\). Biến \(x\) dùng để đánh dấu kích thước; ta không cần thay số vào \(x\) khi lập luận về hệ số.

## 2. Điều kiện nền tảng của mô hình đếm

Để sử dụng các quy tắc sau, giả sử:

1. Kích thước của đối tượng là một số nguyên không âm.
2. Ở mỗi kích thước cố định, số đối tượng hữu hạn.
3. Khi ghép hai thành phần, kích thước tổng bằng tổng kích thước của chúng.
4. Thông tin xác định một đối tượng, chẳng hạn nhãn, thứ tự hay loại thành phần, được quy định rõ.

Các phép cộng và nhân OGF được hiểu theo chuỗi lũy thừa hình thức. Hệ số bậc \(n\) của một tích chỉ cần tổng hữu hạn, nên không cần bàn đến hội tụ để dùng quy tắc hệ số.

Nếu đối tượng có nhãn cần được chia nhãn giữa các thành phần, phép nhân OGF đơn giản có thể thiếu thừa số chọn nhãn. Ta sẽ phân biệt tình huống này ở phần sau.

## 3. Phép cộng: chọn một trong các loại rời nhau

Cho hai tập đối tượng \(\mathcal A,\mathcal B\), với \(a_n,b_n\) đối tượng kích thước \(n\). Nếu chúng rời nhau, loại mới là:

\[
\mathcal C=\mathcal A\cup\mathcal B.
\]

Theo quy tắc cộng:

\[
c_n=a_n+b_n.
\]

Do đó:

\[
\boxed{C(x)=A(x)+B(x).}
\]

Đối tượng mới phải thuộc đúng một nhánh lựa chọn, hoặc bản thân nó phải lưu nhãn nhánh đã chọn.

### Ví dụ: hai loại mảnh ghép

Giả sử có:

- Hai mẫu mảnh đỏ khác nhau, mỗi mẫu có độ dài 1.
- Một mẫu mảnh xanh có độ dài 2.

Hàm sinh của loại mảnh đỏ là \(R(x)=2x\), còn loại mảnh xanh là \(B(x)=x^2\). Một mảnh thuộc một trong hai loại có OGF:

\[
\boxed{T(x)=2x+x^2.}
\]

Hệ số 2 trước \(x\) thể hiện có hai lựa chọn khác nhau ở kích thước 1. Nó không làm thay đổi kích thước từ 1 thành 2.

### Hợp có gắn nhãn lựa chọn

Nếu hai loại cùng chứa một đối tượng có hình thức giống nhau, nhưng kết quả lưu thêm nhãn “đến từ A” hoặc “đến từ B”, thì hai lựa chọn vẫn khác nhau. Ta đang đếm hợp rời có gắn nhãn:

\[
(\{A\}\times\mathcal A)\cup(\{B\}\times\mathcal B).
\]

Khi ấy phép cộng vẫn đúng. Điều quan trọng là nhãn lựa chọn có thực sự là một phần của đối tượng cần đếm hay không.

## 4. Nếu hai loại có phần giao

Nếu kết quả chỉ là đối tượng thông thường và không lưu nhãn nhánh, một đối tượng thuộc cả A lẫn B không được đếm hai lần.

Gọi \(I(x)\) là OGF của phần giao, dùng cùng cách đo kích thước. Khi đó:

\[
\boxed{C(x)=A(x)+B(x)-I(x).}
\]

Đây là nguyên lý bao hàm–loại trừ áp dụng ở từng hệ số.

### Ví dụ: số lượng chia hết cho 2 hoặc 3

Mỗi số nguyên không âm được xem là một lựa chọn có kích thước bằng chính nó. Ta cho phép kích thước chia hết cho 2 hoặc chia hết cho 3:

\[
A(x)=1+x^2+x^4+\cdots=\frac1{1-x^2},
\]

\[
B(x)=1+x^3+x^6+\cdots=\frac1{1-x^3}.
\]

Các kích thước thuộc cả hai loại là bội của 6, kể cả 0:

\[
I(x)=\frac1{1-x^6}.
\]

Vậy:

\[
C(x)=\frac1{1-x^2}+\frac1{1-x^3}-\frac1{1-x^6}.
\]

Hệ số của \(x^6\) là \(1+1-1=1\), đúng vì kích thước 6 là một lựa chọn, không phải hai. Hệ số hằng cũng bằng 1.

## 5. Phép nhân: ghép hai thành phần có vai trò xác định

Giả sử một đối tượng loại C là một cặp:

\[
(a,b),\qquad a\in\mathcal A,\quad b\in\mathcal B,
\]

với kích thước:

\[
|(a,b)|=|a|+|b|.
\]

Các thành phần được phân biệt bằng vai trò, chẳng hạn “phần đầu” và “phần cuối”, hoặc “nội dung” và “siêu dữ liệu”. Mỗi cặp phải cho đúng một đối tượng và mỗi đối tượng được đếm phải có đúng một cách tách thành cặp ấy.

Muốn tổng kích thước bằng \(n\), nếu thành phần A có kích thước \(k\), thành phần B phải có kích thước \(n-k\). Số cặp cho trường hợp đó là:

\[
a_kb_{n-k}.
\]

Các giá trị \(k\) khác nhau tạo những trường hợp không giao nhau. Do đó:

\[
\boxed{c_n=\sum_{k=0}^{n}a_kb_{n-k}.}
\]

Đây là **phép chập** của hai dãy. Tương ứng:

\[
\boxed{C(x)=A(x)B(x).}
\]

Phép nhân OGF không tạo dãy \(a_nb_n\). Nó cộng tất cả cách chia tổng kích thước \(n\) thành hai phần.

## 6. Ví dụ nhân đa thức và đọc ý nghĩa hệ số

Loại A có hai đối tượng kích thước 1 và một đối tượng kích thước 2:

\[
A(x)=2x+x^2.
\]

Loại B có một đối tượng rỗng kích thước 0 và ba đối tượng kích thước 2:

\[
B(x)=1+3x^2.
\]

Một cặp có một thành phần A và một thành phần B có OGF:

\[
\begin{aligned}
C(x)&=(2x+x^2)(1+3x^2)\\
&=2x+x^2+6x^3+3x^4.
\end{aligned}
\]

Ý nghĩa từng hệ số:

| Tổng kích thước | Cách chia kích thước A và B | Số cặp |
|---:|---|---:|
| 1 | \(1+0\) | \(2\cdot1=2\) |
| 2 | \(2+0\) | \(1\cdot1=1\) |
| 3 | \(1+2\) | \(2\cdot3=6\) |
| 4 | \(2+2\) | \(1\cdot3=3\) |

Đối tượng rỗng ở B là một lựa chọn thực sự, nên đóng góp hệ số hằng 1. Nếu không có thành phần B hợp lệ kích thước 0 thì hệ số hằng phải bằng 0.

## 7. Sự phân rã duy nhất quan trọng như thế nào?

Nếu phép ghép xóa mất ranh giới giữa các thành phần, nhiều cặp khác nhau có thể tạo cùng một kết quả.

Ví dụ, cả A và B đều là các chuỗi ký tự `a` có độ dài không âm. Khi giữ cặp thành phần, kết quả \((\text{`a'},\text{`aa'})\) khác \((\text{`aa'},\text{`a'})\). OGF tích đếm chúng riêng.

Nếu chỉ nối hai chuỗi rồi bỏ ranh giới, cả hai đều thành `aaa`. Với tổng độ dài \(n\), tích:

\[
\frac1{1-x}\frac1{1-x}=\frac1{(1-x)^2}
\]

đếm \(n+1\) cặp phân đoạn, nhưng chỉ có một chuỗi `a` dài \(n\).

Phép nhân đúng khi đối tượng cần đếm bao gồm ranh giới hoặc có một quy tắc khác bảo đảm tách lại được duy nhất. Nếu không, cần điều chỉnh mô hình hoặc xử lý số tiền ảnh của phép ghép.

Tính giao hoán \(A(x)B(x)=B(x)A(x)\) chỉ khẳng định hai tập cặp có cùng số lượng theo từng kích thước nhờ phép đổi vai trò. Nó không có nghĩa rằng thứ tự thành phần đã bị xóa khỏi từng đối tượng.

## 8. Nhiều thừa số và số thành phần cố định

Nếu đối tượng gồm \(r\) thành phần có vai trò riêng, với OGF lần lượt \(A_1(x),\ldots,A_r(x)\), thì:

\[
\boxed{C(x)=\prod_{i=1}^{r}A_i(x).}
\]

Hệ số được tính bằng:

\[
[x^n]C(x)=
\sum_{\substack{n_1+\cdots+n_r=n\\n_i\ge0}}
\prod_{i=1}^{r}a_{i,n_i}.
\]

Nếu mọi thành phần cùng thuộc một loại A nhưng vẫn phân biệt vị trí, OGF là:

\[
\boxed{A(x)^r.}
\]

### Ví dụ: các biến không âm

Đếm nghiệm nguyên không âm của:

\[
u_1+\cdots+u_r=n.
\]

Mỗi biến có OGF \(1+x+x^2+\cdots=1/(1-x)\). Vì các biến có chỉ số riêng:

\[
C(x)=\frac1{(1-x)^r}.
\]

Với \(r\ge1\), hệ số của \(x^n\) là:

\[
\boxed{\binom{n+r-1}{r-1}.}
\]

Đây là công thức chia sao và vạch được biểu diễn bằng tích hàm sinh.

## 9. Ràng buộc riêng được đưa vào từng thừa số

Giả sử cần đếm nghiệm:

\[
u+v+w=n,
\]

với:

\[
0\le u\le2,\qquad v\ge1,\qquad w\text{ chẵn và không âm}.
\]

Ba biến có hàm sinh:

\[
U(x)=1+x+x^2,
\]

\[
V(x)=x+x^2+\cdots=\frac{x}{1-x},
\]

\[
W(x)=1+x^2+x^4+\cdots=\frac1{1-x^2}.
\]

Do đó:

\[
\boxed{C(x)=(1+x+x^2)\frac{x}{1-x}\frac1{1-x^2}.}
\]

Để tìm số nghiệm khi \(n=4\), xét \(w=0\) hoặc \(w=2\):

- Nếu \(w=0\), có ba lựa chọn \(u=0,1,2\), và \(v=4-u\).
- Nếu \(w=2\), có hai lựa chọn \(u=0,1\), và \(v=2-u\).
- \(w=4\) không được vì sẽ buộc \(u=v=0\), trái với \(v\ge1\).

Vì vậy \([x^4]C(x)=5\).

Mỗi thừa số thể hiện điều kiện cục bộ của một biến. Phép lấy hệ số của tổng bậc \(n\) áp đặt điều kiện liên kết về tổng của các biến.

## 10. Không xét thứ tự khác với xét thứ tự

### 10.1. Chọn số lượng từng loại

Với hai mệnh giá xu 1 và 2, mỗi loại dùng không giới hạn, không xét thứ tự, mỗi phương án được xác định bởi hai số lượng \((u,v)\). OGF là:

\[
\boxed{C(x)=\frac1{(1-x)(1-x^2)}.}
\]

Với tổng bằng 4, có ba cách:

\[
1+1+1+1,\quad1+1+2,\quad2+2.
\]

Mỗi thừa số dành riêng cho một loại xu, nên đổi thứ tự các đồng xu không được tính thêm.

### 10.2. Dãy các phần tử có thứ tự

Nếu thứ tự các đồng xu trong dãy có ý nghĩa, một đồng xu có OGF:

\[
T(x)=x+x^2.
\]

Dãy gồm đúng \(r\) đồng xu có OGF \(T(x)^r\). Cho phép mọi độ dài dãy, kể cả dãy rỗng:

\[
\begin{aligned}
D(x)&=1+T(x)+T(x)^2+\cdots\\
&=\boxed{\frac1{1-x-x^2}}.
\end{aligned}
\]

Với tổng 4, có năm dãy: `1111`, `112`, `121`, `211`, `22`.

| Tổng kích thước \(n\) | Không xét thứ tự | Có xét thứ tự |
|---:|---:|---:|
| 0 | 1 | 1 |
| 1 | 1 | 1 |
| 2 | 2 | 2 |
| 3 | 2 | 3 |
| 4 | 3 | 5 |

Hai hàm sinh khác nhau vì đối tượng được nhận diện theo hai cách khác nhau.

### Điều kiện của tổng vô hạn các lũy thừa

Đẳng thức hình thức:

\[
\sum_{r\ge0}T(x)^r=\frac1{1-T(x)}
\]

dùng cho mô hình dãy tùy độ dài khi \(T(0)=0\): mỗi thành phần có kích thước dương. Khi tìm hệ số bậc \(n\), chỉ có \(r\le n\) có thể đóng góp.

Nếu có một thành phần kích thước 0 và cho phép lặp tùy ý, việc chèn thêm nó có thể tạo vô hạn dãy cùng kích thước. Khi ấy điều kiện hữu hạn theo kích thước thất bại và không thể áp dụng máy móc mô hình trên.

## 11. Các thành phần không có thứ tự: không chia tùy tiện cho giai thừa

Giả sử A gồm một đối tượng kích thước 1 và một đối tượng kích thước 2:

\[
A(x)=x+x^2.
\]

Hai thành phần có thứ tự, cho phép lặp, có OGF:

\[
A(x)^2=x^2+2x^3+x^4.
\]

Nếu thứ tự của hai thành phần không có ý nghĩa, chỉ có ba đối tượng: cặp kích thước \(\{1,1\}\), \(\{1,2\}\), \(\{2,2\}\). OGF đúng là:

\[
x^2+x^3+x^4.
\]

Không thể lấy \(A(x)^2/2\), vì cặp hai thành phần giống nhau chỉ có một cách viết có thứ tự, còn cặp hai thành phần khác nhau có hai cách.

Với việc chọn một đa tập gồm đúng hai đối tượng từ A, cho phép hai đối tượng giống nhau, công thức sửa là:

\[
\boxed{\frac{A(x)^2+A(x^2)}2.}
\]

Thừa số \(A(x^2)\) đếm các cặp đường chéo \((a,a)\), với kích thước \(2|a|\). Cộng phần này rồi chia 2 khiến mỗi cặp không thứ tự được tính đúng một lần.

Ví dụ:

\[
\frac{(x+x^2)^2+(x^2+x^4)}2=x^2+x^3+x^4.
\]

Điều kiện “cho phép lặp” là một phần của mô hình này; nếu cấm chọn cùng một đối tượng hai lần thì công thức sẽ khác.

## 12. Khi nhãn cần được phân phối giữa các thành phần

Giả sử A và B không chỉ có kích thước, mà các phần tử bên trong được gắn các nhãn từ một tập \(n\) nhãn cho trước. Muốn ghép thành phần kích thước \(k\) và \(n-k\), còn cần chọn \(k\) nhãn dành cho A.

Trong mô hình có nhãn phù hợp, số lượng là:

\[
c_n=\sum_{k=0}^{n}\binom nk a_kb_{n-k}.
\]

Tổng này có thêm \(\binom nk\), khác phép chập OGF thông thường. Hàm sinh mũ:

\[
\widehat A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}
\]

được thiết kế để biểu diễn loại tích có chọn nhãn như vậy.

Trước khi nhân hai OGF, hãy kiểm tra xem các thành phần đã mang các nhãn cố định độc lập hay còn cần chọn cách phân chia một tập nhãn chung. Không phải mọi câu “chọn A rồi chọn B” đều dẫn đến cùng một loại tích hệ số.

## 13. Tính hệ số bằng phép chập hữu hạn

Nếu chỉ cần kết quả đến bậc \(N\), ta có thể lưu các hệ số trong mảng và bỏ mọi số hạng bậc lớn hơn \(N\).

```text
convolve(a, b, N):
    c[0..N] = 0
    for i from 0 to N:
        for j from 0 to N - i:
            c[i + j] = c[i + j] + a[i] * b[j]
    return c
```

Trong mã giả, mảng đầu vào được hiểu có hệ số 0 ngoài các vị trí đã lưu. Mỗi tích \(a_i b_j\) đóng góp vào đúng hệ số có tổng bậc \(i+j\).

Một phép chập trực tiếp như trên dùng \(O(N^2)\) phép toán số học và \(O(N)\) ô cho mảng kết quả. Với nhiều thừa số, có thể nhân lần lượt, mỗi lần chỉ giữ các hệ số đến \(N\).

Việc cắt bậc là an toàn khi mọi số mũ không âm: một số hạng có bậc lớn hơn \(N\) không thể trở về bậc nhỏ hơn hoặc bằng \(N\) khi nhân thêm các chuỗi có số mũ không âm.

Nếu các hệ số là số lượng lớn, phải dùng kiểu số đủ lớn. Chi phí nhân và cộng số nguyên lớn còn phụ thuộc số chữ số, nên số phép toán số học chưa phải toàn bộ chi phí theo bit.

## 14. Một ví dụ chọn tập con theo tổng trọng lượng

Có ba đồ vật phân biệt với trọng lượng lần lượt 1, 2 và 2. Mỗi đồ vật được chọn tối đa một lần. Với đồ vật trọng lượng \(w\), hai lựa chọn là không chọn hoặc chọn, tương ứng:

\[
1+x^w.
\]

Hàm sinh của các tập con là:

\[
P(x)=(1+x)(1+x^2)(1+x^2).
\]

Hai thừa số trọng lượng 2 vẫn được giữ riêng vì hai đồ vật phân biệt. Hệ số của \(x^2\) là 2: chọn đồ vật trọng lượng 2 thứ nhất hoặc thứ hai.

Nếu hai đồ vật đó được xem là các bản sao không phân biệt và chỉ quan tâm số lượng được chọn từ 0 đến 2, thừa số của loại trọng lượng 2 phải là:

\[
1+x^2+x^4,
\]

thay vì \((1+x^2)^2\). Cùng một trọng lượng không đồng nghĩa cùng một đối tượng; ý nghĩa nhãn quyết định hệ số.

## 15. Kiểm tra trước khi kết luận một mô hình

| Câu hỏi | Điều cần xác nhận |
|---|---|
| Đối tượng được đếm là gì? | Có giữ nhãn loại, thứ tự và ranh giới thành phần không? |
| Phép cộng có đếm lặp không? | Hai nhánh rời nhau hoặc có xử lý phần giao |
| Phép nhân có đúng đối tượng không? | Mỗi kết quả có đúng một cách phân rã thành các thành phần |
| Kích thước có cộng được không? | Số mũ của tích bằng tổng kích thước các thành phần |
| Có thành phần kích thước 0 không? | Hệ số hằng có đúng và có gây vô hạn khi lặp tùy ý không? |
| Có phải phân phối nhãn chung không? | Nếu có, phép chập có thể cần hệ số nhị thức |
| Chỉ cần hệ số nào? | Có thể cắt bậc và tránh khai triển không cần thiết |

Một vài hệ số đầu nên khớp với phép đếm trực tiếp. Đây là kiểm tra giúp phát hiện mô hình sai; chứng minh vẫn cần dựa vào quy tắc tạo đối tượng và sự phân rã duy nhất.

## 16. Bài tập tự kiểm tra

### Bài 1 — Hợp rời

Loại A có OGF \(1+2x\), loại B có OGF \(3x+x^2\). Hai loại được phân biệt bằng nhãn. Tìm OGF của việc chọn một đối tượng thuộc một trong hai loại.

**Lời giải.** Dùng phép cộng:

\[
C(x)=1+5x+x^2.
\]

### Bài 2 — Cặp thành phần

Với \(A(x)=1+x\), \(B(x)=1+x+x^2\), tìm số cặp có tổng kích thước 2.

**Lời giải.**

\[
A(x)B(x)=1+2x+2x^2+x^3.
\]

Hệ số cần tìm là 2, từ hai cách chia kích thước \((0,2)\) và \((1,1)\).

### Bài 3 — Mỗi biến có giới hạn

Viết OGF đếm nghiệm \(u+v=n\), với \(u\in\{0,1,2\}\), \(v\in\{0,2,4\}\). Có bao nhiêu nghiệm khi \(n=4\)?

**Lời giải.**

\[
C(x)=(1+x+x^2)(1+x^2+x^4).
\]

Hai nghiệm tổng bằng 4 là \((0,4)\), \((2,2)\), nên hệ số \(x^4\) bằng 2.

### Bài 4 — Phát hiện mất ranh giới

Một người nhân hai OGF của mọi chuỗi nhị phân rồi nói tích đó đếm mọi chuỗi nhị phân sau phép nối. Cần bổ sung thông tin gì để tích biểu diễn đúng đối tượng?

**Lời giải.** Cần giữ vị trí cắt giữa hai chuỗi, hoặc áp dụng một điều kiện khác bảo đảm cách tách duy nhất. Nếu không, cùng một chuỗi có thể được tạo bởi nhiều cặp thành phần.

### Bài 5 — Kiểm tra thứ tự

Một loại mảnh có hai kích thước 1 và 2, mỗi kích thước chỉ có một mẫu. Viết OGF của dãy gồm đúng ba mảnh, trong đó thứ tự có ý nghĩa. Tìm số dãy có tổng kích thước 4.

**Lời giải.** OGF là \((x+x^2)^3\). Muốn tổng 4 phải có một mảnh độ dài 2 và hai mảnh độ dài 1. Có ba vị trí đặt mảnh độ dài 2, nên hệ số \(x^4\) bằng 3.

Phép cộng thể hiện lựa chọn giữa các nhánh, còn phép nhân thể hiện việc ghép các thành phần có tổng kích thước. Khi gắn mỗi phép toán với một quy tắc tạo đối tượng rõ ràng, hàm sinh trở thành một bản mô tả có thể kiểm tra của toàn bộ phép đếm.