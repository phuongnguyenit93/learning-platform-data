# Nửa nhóm, monoid và phần tử đơn vị

Cộng nhiều số, nối nhiều chuỗi và hợp nhất nhiều tập dữ liệu đều có một điểm chung: ta liên tục kết hợp hai giá trị để tạo thành một giá trị cùng loại. Khi phép kết hợp có tính kết hợp, cách đặt ngoặc không làm thay đổi kết quả. Khi có thêm một phần tử đơn vị, ta còn có thể xử lý trường hợp không có dữ liệu bằng cùng một mô hình.

Nửa nhóm và monoid mô tả chính xác hai mức cấu trúc này. Chúng giúp giải thích vì sao một số phép gộp có thể chia thành nhiều khối, vì sao một phép gộp cần giá trị khởi đầu đặc biệt, và vì sao các tính chất ấy phải được chứng minh thay vì suy ra từ tên hàm.

## 1. Bắt đầu từ một phép toán hai ngôi

Cho một tập không rỗng $S$. Một phép toán hai ngôi trên $S$ là một hàm

$$
\star:S\times S\longrightarrow S.
$$

Với mọi $a,b\in S$, kết quả $a\star b$ phải được xác định và vẫn thuộc $S$. Đây là yêu cầu **đóng** của phép toán trên tập đang xét.

Ví dụ, phép cộng là một phép toán trên $\mathbb Z$ vì tổng hai số nguyên vẫn là số nguyên. Nhưng phép cộng thông thường không đóng trên tập $\{0,1,2\}$, vì $2+2=4$ không thuộc tập.

Một cấu trúc đại số phải được chỉ rõ bằng cả **tập** và **phép toán**. Chỉ biết tập $\mathbb Z$ chưa đủ: cộng và nhân trên cùng tập này có phần tử đơn vị khác nhau.

Trong bài, ta dùng quy ước nửa nhóm có tập nền không rỗng. Mỗi lần phát biểu một ví dụ, cần kiểm tra phép toán thực sự là một hàm từ $S\times S$ về $S$.

## 2. Tính kết hợp

Phép toán $\star$ có **tính kết hợp** nếu

$$
\forall a,b,c\in S,\qquad
(a\star b)\star c=a\star(b\star c).
$$

Hai vế kết hợp cùng ba phần tử theo cùng thứ tự. Chỉ vị trí ngoặc thay đổi.

### 2.1. Ví dụ có tính kết hợp

Phép cộng số nguyên:

$$
(a+b)+c=a+(b+c).
$$

Phép nối chuỗi:

$$
(\texttt{"ab"}\cdot\texttt{"c"})\cdot\texttt{"de"}
=\texttt{"ab"}\cdot(\texttt{"c"}\cdot\texttt{"de"})
=\texttt{"abcde"}.
$$

Ở đây dấu $\cdot$ biểu diễn nối chuỗi.

### 2.2. Ví dụ không có tính kết hợp

Phép trừ trên số nguyên là một phép toán đóng, nhưng

$$
(8-3)-2=3,\qquad8-(3-2)=7.
$$

Vậy đóng chưa đủ để có tính kết hợp.

Phép lấy trung bình của hai số hữu tỉ,

$$
a\star b=\frac{a+b}{2},
$$

cũng không kết hợp. Chẳng hạn:

$$
(2\star4)\star8=3\star8=5.5,
$$

trong khi

$$
2\star(4\star8)=2\star6=4.
$$

### 2.3. Kết hợp khác giao hoán

Tính giao hoán là

$$
a\star b=b\star a.
$$

Nó cho phép đổi thứ tự hai phần tử, còn tính kết hợp chỉ cho phép đổi ngoặc.

Nối chuỗi có tính kết hợp nhưng không giao hoán:

$$
\texttt{"ab"}\cdot\texttt{"cd"}=\texttt{"abcd"},
$$

$$
\texttt{"cd"}\cdot\texttt{"ab"}=\texttt{"cdab"}.
$$

Vì thế, khả năng chia phép gộp thành nhiều khối không tự cho phép xáo trộn các khối ấy.

## 3. Định nghĩa nửa nhóm

Một **nửa nhóm**, hay semigroup, là một cặp $(S,\star)$ gồm:

1. Tập không rỗng $S$.
2. Phép toán hai ngôi $\star:S\times S\to S$.
3. Tính kết hợp của $\star$.

Nửa nhóm không bắt buộc có phần tử đơn vị, không bắt buộc giao hoán và không bắt buộc có nghịch đảo.

### Ví dụ: số nguyên dương với phép cộng

Đặt

$$
\mathbb N_{>0}=\{1,2,3,\ldots\}.
$$

Phép cộng đóng trên tập này và có tính kết hợp, nên $(\mathbb N_{>0},+)$ là nửa nhóm.

Nó không có phần tử đơn vị cho phép cộng trong tập: số có thể giữ nguyên mọi phần tử khi cộng vào phải là $0$, nhưng $0\notin\mathbb N_{>0}$.

Đây là một ví dụ quan trọng cho thấy “có tính kết hợp” không đồng nghĩa với “có phần tử khởi đầu trung hòa trong cùng miền”.

## 4. Phần tử đơn vị phải hoạt động ở cả hai phía

Một phần tử $e\in S$ là **phần tử đơn vị** của phép toán $\star$ nếu

$$
\forall a\in S,\qquad e\star a=a\quad\text{và}\quad a\star e=a.
$$

Ta cũng gọi $e$ là phần tử trung hòa. Nó phải:

- Thuộc tập $S$.
- Giữ nguyên mọi phần tử của $S$.
- Làm được điều đó ở cả bên trái và bên phải.

Ví dụ:

- $0$ là đơn vị của phép cộng trên $\mathbb Z$.
- $1$ là đơn vị của phép nhân trên $\mathbb Z$.
- Chuỗi rỗng $\varepsilon$ là đơn vị của phép nối chuỗi.
- Tập rỗng là đơn vị của phép hợp tập hợp.

Đơn vị phụ thuộc vào phép toán. Không có quy tắc chung rằng nó luôn phải là số $0$ hay số $1$.

### 4.1. Phần tử đơn vị là duy nhất

Nếu $e$ và $f$ đều là đơn vị hai phía, ta có

$$
e=e\star f=f.
$$

Đẳng thức đầu dùng việc $f$ là đơn vị bên phải; đẳng thức sau dùng việc $e$ là đơn vị bên trái. Do đó $e=f$.

Chứng minh này thậm chí không cần tính kết hợp: một phép toán bất kỳ cũng có nhiều nhất một đơn vị hai phía.

### 4.2. Đơn vị một phía chưa đủ

Trên một tập $S$ có ít nhất hai phần tử, định nghĩa

$$
a\star b=b.
$$

Phép toán này có tính kết hợp vì cả $(a\star b)\star c$ và $a\star(b\star c)$ đều bằng $c$.

Với bất kỳ $e\in S$ nào, ta có $e\star a=a$, nên mọi phần tử đều là đơn vị bên trái. Nhưng

$$
a\star e=e
$$

không thể bằng $a$ với mọi $a$. Không có đơn vị bên phải, do đó không có đơn vị hai phía.

Ví dụ này cho thấy không được kiểm tra một phía rồi tự kết luận đã có phần tử đơn vị.

### 4.3. Đơn vị khác phần tử hấp thụ

Một phần tử $z$ là **hấp thụ** nếu

$$
z\star a=z=a\star z
$$

với mọi $a\in S$.

Đơn vị giữ nguyên phần tử còn lại; phần tử hấp thụ biến kết quả thành chính nó.

Trong phép nhân số nguyên:

- $1$ là đơn vị.
- $0$ là phần tử hấp thụ.

Với phép AND trên Boolean:

- `true` là đơn vị.
- `false` là phần tử hấp thụ.

Nhầm lẫn hai vai trò này sẽ dẫn đến lựa chọn sai giá trị khởi đầu cho phép gộp.

## 5. Định nghĩa monoid

Một **monoid** là một nửa nhóm có phần tử đơn vị hai phía. Ta có thể ghi

$$
(S,\star,e).
$$

Ba yêu cầu cần kiểm tra là:

$$
\begin{aligned}
&\star:S\times S\to S,\\
&(a\star b)\star c=a\star(b\star c),\\
&e\star a=a=a\star e.
\end{aligned}
$$

Mọi monoid là một nửa nhóm. Một nửa nhóm có thể chưa là monoid vì không có đơn vị trong tập nền.

Monoid cũng chưa bắt buộc có nghịch đảo. Chẳng hạn, với phép nối chuỗi, một chuỗi khác rỗng không thể nối với một chuỗi khác để trở về chuỗi rỗng.

### Bảng các ví dụ

| Tập $S$ | Phép toán | Đơn vị | Có giao hoán không? |
|---|---|---|---|
| $\mathbb Z$ | Cộng | $0$ | Có |
| $\mathbb Z$ | Nhân | $1$ | Có |
| $\mathbb N_0=\{0,1,2,\ldots\}$ | Lấy giá trị lớn hơn | $0$ | Có |
| Các chuỗi trên bảng chữ cái $\Sigma$ | Nối chuỗi | $\varepsilon$ | Nói chung không |
| $\mathcal P(U)$ | Hợp tập hợp | $\varnothing$ | Có |
| $\mathcal P(U)$ | Giao tập hợp | $U$ | Có |
| Boolean | AND | `true` | Có |
| Boolean | OR | `false` | Có |
| Các ma trận vuông $n\times n$ trên $\mathbb R$ | Nhân ma trận | $I_n$ | Nói chung không khi $n\ge2$ |
| Các hàm $X\to X$ | Hợp thành hàm | $\operatorname{id}_X$ | Nói chung không |

Ở ví dụ hàm, các hàm đều có cùng miền và đối miền $X$, nên phép hợp thành luôn được xác định và vẫn là một hàm $X\to X$.

Ở ví dụ tập hợp, đơn vị của phép giao là toàn bộ vũ trụ $U$, không phải tập rỗng. Cùng một tập nền có thể tạo ra nhiều monoid khác nhau khi thay phép toán.

## 6. Tập nền quyết định đơn vị có tồn tại hay không

Xét phép lấy giá trị lớn hơn, ký hiệu $\max$.

Trên $\mathbb N_0$, số $0$ là đơn vị vì

$$
\max(0,a)=a=\max(a,0).
$$

Trên $\mathbb R$, phép $\max$ vẫn đóng và kết hợp, nên là một nửa nhóm. Tuy nhiên, không có số thực $e$ thỏa $\max(e,a)=a$ với mọi $a\in\mathbb R$, vì điều đó đòi hỏi $e\le a$ với mọi số thực.

Do đó $(\mathbb R,\max)$ không là monoid.

Nếu mở rộng miền thành

$$
\mathbb R\cup\{-\infty\},
$$

thì $-\infty$ là đơn vị của phép $\max$ mở rộng. Tương tự, $+\infty$ có thể làm đơn vị cho phép $\min$ trên miền mở rộng phù hợp.

Một giá trị là đơn vị cho một phần dữ liệu cụ thể chưa chắc là đơn vị toàn cục. Chẳng hạn, số $4$ không làm thay đổi các giá trị thực lớn hơn $4$ khi lấy `max`, nhưng nó thay đổi kết quả với đầu vào $2$.

### Thêm một đơn vị mới cho nửa nhóm

Nếu $(S,\star)$ chưa có đơn vị, có thể thêm một phần tử mới $e\notin S$ và đặt

$$
e\star a=a\star e=a,\qquad e\star e=e.
$$

Giữ nguyên phép toán giữa các phần tử cũ. Phép mở rộng vẫn kết hợp: những phần tử $e$ có thể bỏ qua, còn các phần tử trong $S$ kết hợp theo luật cũ.

Đây là một cách xây dựng monoid từ nửa nhóm. Khi áp dụng vào chương trình, phần tử mới phải có một biểu diễn rõ ràng và phép toán phải được mở rộng theo đúng định nghĩa; không thể tùy ý coi một giá trị đặc biệt như `null` là đơn vị.

## 7. Kết hợp nhiều phần tử và trường hợp không có phần tử

Nhờ tính kết hợp, tích của một dãy không rỗng

$$
a_1\star a_2\star\cdots\star a_n
$$

không phụ thuộc cách đặt ngoặc, miễn là thứ tự các phần tử giữ nguyên.

Ví dụ, với bốn phần tử:

$$
((a\star b)\star c)\star d
=(a\star b)\star(c\star d)
=a\star(b\star(c\star d)).
$$

Một chứng minh tổng quát có thể thực hiện bằng quy nạp theo độ dài dãy, sử dụng tính kết hợp để ghép các đoạn.

Với monoid, ta còn định nghĩa kết quả gộp dãy rỗng bằng $e$:

$$
\operatorname{fold}([])=e.
$$

Khi thêm hoặc bỏ một khối rỗng, kết quả tổng không thay đổi vì $e$ trung hòa ở cả hai phía.

Với nửa nhóm chưa có đơn vị, vẫn có thể gộp dãy **không rỗng** bằng cách lấy phần tử đầu làm giá trị khởi đầu. Nhưng trường hợp dãy rỗng cần một cách xử lý riêng, chẳng hạn trả kết quả “không có giá trị” hoặc mở rộng cấu trúc.

## 8. Fold và giá trị khởi đầu

Mã giả gộp một dãy trong monoid:

```text
fold(values, combine, identity):
    result = identity
    for value in values:
        result = combine(result, value)
    return result
```

Sau khi xử lý $k$ phần tử, bất biến là

$$
\text{result}=e\star a_1\star\cdots\star a_k.
$$

Với $k=0$, nó bằng $e$. Mỗi vòng thêm một phần tử ở bên phải, và sau cùng nhận tích của toàn bộ dãy.

### Chọn sai giá trị khởi đầu làm thay đổi bài toán

Nếu gộp tổng nhưng bắt đầu từ $1$, kết quả là

$$
1+a_1+\cdots+a_n,
$$

không phải tổng của dãy. Nếu gộp tích nhưng bắt đầu từ $0$, kết quả luôn là $0$.

Một hàm `fold` cho phép một giá trị khởi đầu tùy ý vẫn là một hàm có ý nghĩa. Tuy nhiên, nếu muốn coi nó là phép gộp monoid chuẩn và muốn các quy tắc về khối rỗng hoạt động, giá trị khởi đầu phải là đơn vị của đúng phép toán.

## 9. Gộp theo khối và xử lý song song

Giả sử dãy được chia thành những đoạn liên tiếp

$$
A=A_1A_2\cdots A_k.
$$

Với một monoid, ta có

$$
\operatorname{fold}(A)
=\operatorname{fold}(A_1)\star\cdots\star\operatorname{fold}(A_k).
$$

Tính kết hợp cho phép thay đổi cây tính toán; đơn vị xử lý các khối rỗng.

Ví dụ nối chuỗi:

```text
["a", "bc", "d", "ef"]

Khối 1: "a" · "bc" = "abc"
Khối 2: "d" · "ef" = "def"

Gộp: "abc" · "def" = "abcdef"
```

Hai khối có thể được tính độc lập, nhưng khi gộp phải giữ thứ tự khối. Đổi thành `"def" · "abc"` làm thay đổi kết quả.

Nếu phép toán còn giao hoán, có thể đổi thứ tự các giá trị mà vẫn giữ kết quả. Do đó cần phân biệt hai quyền biến đổi:

- Kết hợp: đổi cách nhóm phép tính.
- Giao hoán: đổi thứ tự phần tử.

Ngoài luật đại số, một cài đặt song song còn phải kiểm soát việc chia sẻ đối tượng có thể sửa đổi và tác dụng phụ. Định nghĩa toán học đang nói về phép toán trên giá trị; nó không tự giải quyết các xung đột truy cập bộ nhớ.

## 10. Trung bình cộng: thay trạng thái để có phép gộp kết hợp

Phép lấy trung bình hai số không kết hợp. Vì vậy, lấy trung bình của các trung bình con mà không biết kích thước từng khối có thể cho kết quả sai.

Thay vì chỉ lưu một giá trị trung bình, hãy lưu cặp

$$
(s,n),
$$

trong đó $s$ là tổng và $n$ là số phần tử. Với dữ liệu nguyên và số nguyên toán học chính xác, định nghĩa

$$
(s_1,n_1)\star(s_2,n_2)=(s_1+s_2,n_1+n_2).
$$

Phép toán này đóng và kết hợp trên $\mathbb Z\times\mathbb N_0$. Đơn vị là

$$
(0,0).
$$

Sau khi gộp xong, nếu $n>0$, trung bình là $s/n$.

Ví dụ, khối thứ nhất chứa $2,4$, khối thứ hai chứa $8$:

$$
(6,2)\star(8,1)=(14,3).
$$

Trung bình toàn bộ là $14/3$, không phải trung bình không trọng số của $3$ và $8$ là $5.5$.

Với dãy rỗng, trạng thái gộp $(0,0)$ vẫn hợp lệ, nhưng trung bình chưa được xác định vì không được chia cho $0$. Đơn vị cho trạng thái tổng hợp không có nghĩa mọi phép trích kết quả cuối đều phải xác định trên trạng thái ấy.

Ví dụ này thể hiện một kỹ thuật thiết kế: nếu kết quả đơn lẻ không gộp kết hợp được, hãy tìm một trạng thái giàu thông tin hơn để phép gộp trở nên kết hợp.

## 11. Lũy thừa trong monoid

Trong monoid, ta có thể định nghĩa

$$
a^0=e,\qquad a^{n+1}=a^n\star a.
$$

Tính kết hợp cho quy tắc

$$
a^{m+n}=a^m\star a^n
$$

với mọi số nguyên không âm $m,n$.

Với chuỗi $a=\texttt{"ab"}$ và phép nối:

$$
a^0=\varepsilon,\quad a^1=\texttt{"ab"},\quad
 a^3=\texttt{"ababab"}.
$$

Với hàm $f:X\to X$ và phép hợp thành, $f^n$ là áp dụng $f$ lặp $n$ lần; $f^0$ là hàm đồng nhất.

### Bình phương và nhân

Có thể tính lũy thừa bằng $O(\log n)$ phép kết hợp:

```text
power(a, n, combine, identity):
    require n >= 0
    result = identity
    current = a

    while n > 0:
        if n is odd:
            result = combine(result, current)
        current = combine(current, current)
        n = n div 2

    return result
```

Thuật toán không đòi hỏi toàn bộ monoid giao hoán. Nó chỉ sử dụng tính kết hợp và việc các giá trị đang ghép là những lũy thừa của cùng một phần tử.

Tuy nhiên, trong một monoid không giao hoán, không được suy ra

$$
(a\star b)^n=a^n\star b^n.
$$

Ví dụ nối chuỗi, với $a=\texttt{"x"},b=\texttt{"y"},n=2$:

$$
(a\star b)^2=\texttt{"xyxy"},\qquad
 a^2\star b^2=\texttt{"xxyy"}.
$$

## 12. Mô hình toán học và phép toán máy

Tính kết hợp phải đúng cho phép toán thực sự đang sử dụng. Một công thức đúng trên số thực chính xác có thể không còn kết hợp khi mỗi bước đều làm tròn.

Với số dấu phẩy động nhị phân độ chính xác kép thông thường, xét

$$
a=10^{16},\qquad b=-10^{16},\qquad c=1.
$$

Cách tính $(a+b)+c$ cho $1$, trong khi $a+(b+c)$ có thể cho $0$, vì $b+c$ bị làm tròn trở lại thành $b$.

Do đó, tổng số dấu phẩy động trong một cài đặt không thể mặc nhiên được coi là phép cộng số thực kết hợp chính xác. Khi đổi cách chia khối hoặc cây tính toán, kết quả làm tròn có thể thay đổi.

Tương tự, nếu phép toán có thể ném lỗi do vượt miền hoặc chỉ được xác định với một số cặp đầu vào, cần xem lại yêu cầu $S\times S\to S$. Các luật của monoid phải được xét trên miền và ngữ nghĩa thực tế đã chọn.

Một giao diện lập trình có các phương thức `combine` và `identity` chỉ mô tả hình dạng thao tác. Trình biên dịch không tự chứng minh được tính kết hợp hay hai luật đơn vị; đó vẫn là trách nhiệm của mô hình, chứng minh và các kiểm tra phù hợp.

## 13. Quy trình nhận diện một monoid

Để kiểm tra một ví dụ, hãy đi theo thứ tự:

1. Ghi rõ tập $S$, bao gồm cả những giá trị đặc biệt được phép xuất hiện.
2. Kiểm tra phép toán được xác định với mọi cặp và có kết quả trong $S$.
3. Chứng minh tính kết hợp với ba phần tử tùy ý.
4. Đề xuất một ứng viên đơn vị $e\in S$.
5. Kiểm tra riêng $e\star a=a$ và $a\star e=a$ với mọi $a\in S$.

Nếu ba bước đầu đúng, ta có nửa nhóm. Nếu thêm hai bước về đơn vị đúng, ta có monoid.

Để bác bỏ một luật phổ quát, chỉ cần một phản ví dụ. Để chứng minh một luật phổ quát, kiểm tra một vài bộ số chưa đủ. Bảng toán tử hữu hạn có thể được kiểm tra toàn bộ, nhưng với miền vô hạn cần một lập luận tổng quát.

## 14. Bài tập tự kiểm tra

### Bài 1: Phân loại phép cộng

Phân loại $(\mathbb N_{>0},+)$ và $(\mathbb N_0,+)$ thành nửa nhóm hoặc monoid.

**Lời giải:** Cả hai đều có phép cộng đóng và kết hợp. Tập thứ nhất không chứa $0$ nên chưa có đơn vị, chỉ là nửa nhóm. Tập thứ hai chứa $0$ làm đơn vị, nên là monoid.

### Bài 2: Tìm đúng đơn vị

Tìm đơn vị của phép hợp và phép giao trên $\mathcal P(U)$.

**Lời giải:** Hợp có đơn vị $\varnothing$, vì $A\cup\varnothing=A$. Giao có đơn vị $U$, vì $A\cap U=A$. Cả hai đẳng thức đều đúng khi đổi hai phía.

### Bài 3: Một phía có đủ không?

Trên tập có ít nhất hai phần tử, đặt $a\star b=a$. Phép toán có kết hợp không? Có đơn vị hai phía không?

**Lời giải:** Có kết hợp, vì hai cách đặt ngoặc trên ba phần tử đều trả phần tử đầu tiên. Mọi $e$ đều là đơn vị bên phải do $a\star e=a$. Nhưng $e\star a=e$ không bằng mọi $a$, nên không có đơn vị bên trái và không là monoid.

### Bài 4: Tìm miền phù hợp

Phép $\max$ trên $\mathbb Z$ có đơn vị không? Nếu mở rộng bằng $-\infty$ thì sao?

**Lời giải:** Trên $\mathbb Z$ không có đơn vị vì không có số nguyên nhỏ hơn hoặc bằng mọi số nguyên. Trên $\mathbb Z\cup\{-\infty\}$ với phép $\max$ mở rộng, $-\infty$ là đơn vị.

### Bài 5: Phát hiện nhầm tính chất

Một người nói: “Nối chuỗi kết hợp, nên có thể đổi thứ tự các khối trước khi gộp.” Lập luận sai ở đâu?

**Lời giải:** Tính kết hợp chỉ cho phép đổi ngoặc, không cho đổi thứ tự. Cần tính giao hoán để đổi thứ tự tùy ý. `"ab" · "cd"` khác `"cd" · "ab"`.

### Bài 6: Gộp trung bình

Một khối có $3$ giá trị với tổng $12$, khối thứ hai có $1$ giá trị bằng $20$. Hãy dùng trạng thái monoid để tìm trung bình toàn bộ.

**Lời giải:**

$$
(12,3)\star(20,1)=(32,4).
$$

Trung bình bằng $32/4=8$. Trung bình không trọng số của hai trung bình khối, $(4+20)/2=12$, là sai vì hai khối có số phần tử khác nhau.

### Bài 7: Đơn vị và hấp thụ

Với phép OR trên Boolean, đâu là đơn vị và đâu là phần tử hấp thụ?

**Lời giải:** `false` là đơn vị vì `false OR x = x`; `true` là hấp thụ vì `true OR x = true`. Các luật tương ứng đúng ở cả hai phía.

## 15. Những điểm cần giữ khi áp dụng

Nửa nhóm cung cấp phép kết hợp đóng và có tính kết hợp. Monoid bổ sung đơn vị hai phía duy nhất, nhờ đó phép gộp dãy rỗng có ý nghĩa và các khối rỗng không làm thay đổi kết quả.

Khi thiết kế một phép gộp, hãy xác định miền giá trị, luật kết hợp và đơn vị trước khi suy ra khả năng chia khối, đổi cây tính toán hoặc xử lý lũy thừa. Tính giao hoán, nghịch đảo và các quy tắc số học trên máy là những điều kiện riêng cần kiểm tra theo yêu cầu cụ thể của bài toán.