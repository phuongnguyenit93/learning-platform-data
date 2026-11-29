# Tập giá trị Boolean và các tiên đề đại số

Các điều kiện trong chương trình thường nhận hai giá trị: đúng hoặc sai. Đại số Boolean mô tả những phép toán trên các giá trị ấy bằng các luật đại số, cho phép chứng minh hai điều kiện tương đương mà không cần thử từng tình huống cụ thể.

Tuy nhiên, đại số Boolean tổng quát không chỉ có đúng hai phần tử. Tập các tập con của một vũ trụ và tập các vectơ bit cố định độ dài cũng là các mô hình quan trọng. Mục tiêu của bài là phân biệt mô hình hai giá trị quen thuộc với cấu trúc đại số tổng quát, đồng thời xác định rõ các tiên đề mà phép biến đổi Boolean dựa vào.

## 1. Mô hình hai giá trị

Tập giá trị Boolean cơ bản là

$$
\mathbb B_2=\{0,1\},
$$

trong đó $0$ biểu diễn sai và $1$ biểu diễn đúng.

Ba phép toán nền tảng là:

- $\neg x$: phủ định, hay NOT.
- $x\wedge y$: hội, hay AND.
- $x\vee y$: tuyển, hay OR bao hàm.

OR bao hàm có kết quả đúng nếu ít nhất một đầu vào đúng, bao gồm trường hợp cả hai cùng đúng.

### 1.1. Bảng giá trị

| $x$ | $y$ | $x\wedge y$ | $x\vee y$ |
|---|---|---|---|
| $0$ | $0$ | $0$ | $0$ |
| $0$ | $1$ | $0$ | $1$ |
| $1$ | $0$ | $0$ | $1$ |
| $1$ | $1$ | $1$ | $1$ |

| $x$ | $\neg x$ |
|---|---|
| $0$ | $1$ |
| $1$ | $0$ |

Các bảng này định nghĩa đầy đủ phép toán trên mô hình hai phần tử.

### 1.2. Ký hiệu $0,1$ không biến phép toán thành số học thông thường

Trong đại số Boolean hai giá trị:

$$
1\vee1=1,
$$

không phải $2$. Phủ định của $1$ là $0$, không phải số nguyên $-1$.

Một số tài liệu dùng $+$ cho OR và phép nhân cho AND. Khi đó $1+1=1$ phải được đọc theo phép toán Boolean đã định nghĩa. Trong bài, ta dùng $\vee,\wedge$ để tránh nhầm với cộng và nhân số nguyên.

OR cũng khác XOR: XOR cho $1\mathbin{\oplus}1=0$, còn OR cho $1\vee1=1$.

## 2. Từ mô hình cụ thể đến đại số Boolean tổng quát

Một đại số Boolean được mô tả bởi

$$
(B,\vee,\wedge,\neg,0,1),
$$

trong đó:

- $B$ là một tập không rỗng.
- $\vee,\wedge:B\times B\to B$ là hai phép toán hai ngôi.
- $\neg:B\to B$ là phép toán một ngôi.
- $0,1\in B$ là hai phần tử phân biệt.
- Các phép toán thỏa những luật được nêu ở phần tiếp theo.

Ta dùng quy ước $0\ne1$, tức chỉ xét đại số Boolean không suy biến. Một số cách trình bày cho phép cấu trúc một phần tử có $0=1$; trường hợp ấy không thuộc phạm vi quy ước ở đây.

Các ký hiệu $0$ và $1$ trong mô hình tổng quát có thể là một tập rỗng và một tập vũ trụ, chứ không phải hai số nguyên. Chúng được xác định bằng vai trò đại số.

Một cách định nghĩa gọn là: đại số Boolean là một **dàn phân phối có đáy, có đỉnh và mỗi phần tử có phần bù**. Ta sẽ viết đầy đủ các luật để có thể làm việc mà không cần giả sử đã nhớ định nghĩa dàn.

## 3. Một hệ tiên đề thuận tiện

Trong các luật dưới đây, $x,y,z$ là những phần tử tùy ý của $B$. Các đẳng thức phải đúng với **mọi** cách chọn chúng.

Hệ luật được viết theo dạng thuận tiện cho học và chứng minh; không đặt mục tiêu tìm một danh sách tiên đề độc lập ngắn nhất.

### 3.1. Giao hoán

$$
x\vee y=y\vee x,
$$

$$
x\wedge y=y\wedge x.
$$

Ta có thể đổi thứ tự hai đối số của từng phép toán.

### 3.2. Kết hợp

$$
(x\vee y)\vee z=x\vee(y\vee z),
$$

$$
(x\wedge y)\wedge z=x\wedge(y\wedge z).
$$

Ta có thể đổi cách đặt ngoặc khi chỉ dùng cùng một phép toán. Điều này cho phép viết $x\vee y\vee z$ hoặc $x\wedge y\wedge z$ mà không chỉ rõ ngoặc.

### 3.3. Hấp thụ

$$
x\vee(x\wedge y)=x,
$$

$$
x\wedge(x\vee y)=x.
$$

Hai phép toán không hoạt động độc lập hoàn toàn: luật hấp thụ liên kết chúng với nhau.

### 3.4. Luật của đáy và đỉnh

$$
x\vee0=x,\qquad x\wedge1=x,
$$

$$
x\wedge0=0,\qquad x\vee1=1.
$$

Theo giao hoán, các luật tương ứng cũng đúng khi $0$ hoặc $1$ nằm ở phía trái.

- $0$ là đơn vị của OR và là phần tử hấp thụ của AND.
- $1$ là đơn vị của AND và là phần tử hấp thụ của OR.

### 3.5. Phân phối

$$
x\wedge(y\vee z)
=(x\wedge y)\vee(x\wedge z),
$$

$$
x\vee(y\wedge z)
=(x\vee y)\wedge(x\vee z).
$$

Cả hai hướng phân phối đều đúng trong đại số Boolean. Không nên chỉ mang theo trực giác từ số học, nơi phép cộng không phân phối đối với phép nhân theo cùng hình thức này.

### 3.6. Phần bù

$$
x\vee\neg x=1,
$$

$$
x\wedge\neg x=0.
$$

Trong mô hình hai giá trị, đây lần lượt là luật một mệnh đề hoặc phủ định của nó luôn đúng, và một mệnh đề đồng thời với phủ định của nó luôn sai.

Trong mô hình tổng quát, $\neg x$ được gọi là phần bù của $x$ đối với đáy $0$ và đỉnh $1$.

## 4. Kiểm tra mô hình hai giá trị thỏa các luật

Các bảng giá trị cho thấy phép toán đóng trên $\mathbb B_2$, có tính giao hoán và có các đơn vị, phần tử hấp thụ, phần bù đúng như yêu cầu.

Tính kết hợp có thể hiểu trực tiếp:

- AND của ba đầu vào bằng $1$ đúng khi cả ba đều bằng $1$, không phụ thuộc ngoặc.
- OR của ba đầu vào bằng $1$ đúng khi ít nhất một đầu vào bằng $1$, không phụ thuộc ngoặc.

Luật hấp thụ thứ hai có thể kiểm tra bằng bảng:

| $x$ | $y$ | $x\vee y$ | $x\wedge(x\vee y)$ |
|---|---|---|---|
| $0$ | $0$ | $0$ | $0$ |
| $0$ | $1$ | $1$ | $0$ |
| $1$ | $0$ | $1$ | $1$ |
| $1$ | $1$ | $1$ | $1$ |

Cột cuối luôn bằng $x$.

Với luật phân phối

$$
x\wedge(y\vee z)=(x\wedge y)\vee(x\wedge z),
$$

chỉ cần xét hai trường hợp của $x$:

- Nếu $x=0$, hai vế đều bằng $0$.
- Nếu $x=1$, hai vế đều bằng $y\vee z$.

Luật phân phối còn lại được kiểm tra tương tự. Như vậy $\mathbb B_2$ thật sự là một mô hình của hệ tiên đề, chứ không chỉ là một tập được gắn ba tên phép toán.

## 5. Suy ra các luật mới từ tiên đề

Tiên đề là điểm xuất phát cho chứng minh. Khi một luật đã được suy ra, có thể dùng nó trong các biến đổi tiếp theo.

### 5.1. Lũy đẳng

Ta có

$$
x\vee x=x,\qquad x\wedge x=x.
$$

Chứng minh luật OR bằng hấp thụ với $y=1$:

$$
x\vee x=x\vee(x\wedge1)=x.
$$

Chứng minh luật AND bằng hấp thụ với $y=0$:

$$
x\wedge x=x\wedge(x\vee0)=x.
$$

Do đó lặp lại cùng một điều kiện trong OR hoặc AND không làm thay đổi giá trị.

### 5.2. Phần bù là duy nhất

Giả sử $y,z$ cùng là phần bù của $x$, nghĩa là

$$
x\vee y=1,\quad x\wedge y=0,
$$

$$
x\vee z=1,\quad x\wedge z=0.
$$

Dùng phân phối:

$$
\begin{aligned}
y&=y\wedge1\\
 &=y\wedge(x\vee z)\\
 &=(y\wedge x)\vee(y\wedge z)\\
 &=0\vee(y\wedge z)\\
 &=y\wedge z.
\end{aligned}
$$

Tương tự $z=y\wedge z$, nên $y=z$.

Vì vậy ký hiệu $\neg x$ không phải một lựa chọn mơ hồ giữa nhiều phần bù. Tính phân phối là một thành phần quan trọng của chứng minh duy nhất này.

### 5.3. Phủ định kép và phủ định các hằng

Vì $x$ là phần bù của $\neg x$, tính duy nhất cho

$$
\neg\neg x=x.
$$

Ngoài ra:

$$
\neg0=1,\qquad\neg1=0.
$$

Chẳng hạn, $1$ là phần bù của $0$ vì $0\vee1=1$ và $0\wedge1=0$.

### 5.4. Hai luật De Morgan

$$
\neg(x\vee y)=\neg x\wedge\neg y,
$$

$$
\neg(x\wedge y)=\neg x\vee\neg y.
$$

Để thấy luật thứ nhất, đặt $c=\neg x\wedge\neg y$. Ta kiểm tra $c$ là phần bù của $x\vee y$.

Một mặt, phân phối cho

$$
(x\vee y)\wedge c
=(x\wedge\neg x\wedge\neg y)
\vee(y\wedge\neg x\wedge\neg y)=0.
$$

Mặt khác:

$$
\begin{aligned}
(x\vee y)\vee c
&=((x\vee y)\vee\neg x)
\wedge((x\vee y)\vee\neg y)\\
&=1\wedge1=1.
\end{aligned}
$$

Do phần bù duy nhất, $c=\neg(x\vee y)$. Luật thứ hai có chứng minh đối ngẫu.

Những luật này cho phép đưa phủ định qua một biểu thức, đồng thời đổi AND thành OR hoặc OR thành AND.

## 6. Thứ tự được xác định bởi phép toán

Đại số Boolean còn mang một thứ tự bộ phận tự nhiên:

$$
\boxed{x\preceq y\quad\Longleftrightarrow\quad x\wedge y=x.}
$$

Một mô tả tương đương là

$$
x\preceq y\quad\Longleftrightarrow\quad x\vee y=y.
$$

Sự tương đương có thể suy ra bằng hấp thụ. Ví dụ, nếu $x\wedge y=x$ thì

$$
x\vee y=(x\wedge y)\vee y=y.
$$

### 6.1. Vì sao đây là thứ tự bộ phận?

- Phản xạ: $x\wedge x=x$ nhờ lũy đẳng.
- Phản đối xứng: nếu $x\wedge y=x$ và $y\wedge x=y$, giao hoán cho $x=y$.
- Bắc cầu: nếu $x\wedge y=x$ và $y\wedge z=y$, thì
  $$
  x\wedge z=(x\wedge y)\wedge z
  =x\wedge(y\wedge z)=x\wedge y=x.
  $$

Theo thứ tự này, $0$ là đáy và $1$ là đỉnh. Hai phép $\wedge,\vee$ chính là cận dưới lớn nhất và cận trên nhỏ nhất của một cặp.

Trên $\mathbb B_2$, thứ tự là $0\preceq1$. Nhưng trong đại số Boolean lớn hơn, hai phần tử có thể không so sánh được. Việc gán một mã số cho phần tử không có nghĩa thứ tự Boolean là thứ tự số học của các mã.

## 7. Mô hình tập hợp: một đại số Boolean có nhiều hơn hai phần tử

Cho một vũ trụ $U\ne\varnothing$. Tập các tập con $\mathcal P(U)$ trở thành một đại số Boolean với:

$$
A\vee B=A\cup B,
$$

$$
A\wedge B=A\cap B,
$$

$$
\neg A=U\setminus A,
$$

$$
0=\varnothing,\qquad1=U.
$$

Các luật Boolean trở thành các luật quen thuộc về tập hợp. Ví dụ:

$$
A\cap(B\cup C)=(A\cap B)\cup(A\cap C),
$$

$$
A\cup(U\setminus A)=U,
$$

$$
A\cap(U\setminus A)=\varnothing.
$$

Với $U=\{r,w\}$, đại số có bốn phần tử:

$$
\varnothing,\quad\{r\},\quad\{w\},\quad\{r,w\}.
$$

Phần tử $\{r\}$ không bằng đáy hoặc đỉnh. Vì vậy một phần tử trong đại số Boolean tổng quát không bắt buộc chỉ là “sai” hoặc “đúng” theo cách diễn giải của mô hình hai giá trị.

Thứ tự được suy ra ở phần trước chính là quan hệ bao hàm:

$$
A\preceq B\quad\Longleftrightarrow\quad A\subseteq B.
$$

Hai tập $\{r\}$ và $\{w\}$ không so sánh được.

### Phần bù luôn phụ thuộc vũ trụ

Nếu đổi $U$, phần bù của cùng một tập $A$ có thể đổi. Với $A=\{r\}$:

- Trong vũ trụ $\{r,w\}$, phần bù là $\{w\}$.
- Trong vũ trụ $\{r,w,x\}$, phần bù là $\{w,x\}$.

Do đó cần biết phần tử đỉnh của cấu trúc khi nói đến phép bù.

## 8. Mô hình vectơ bit

Với độ dài cố định $n\ge1$, tập

$$
\mathbb B_2^n
$$

có $2^n$ phần tử. Định nghĩa AND, OR và NOT theo từng tọa độ.

Ví dụ với ba bit:

```text
101 AND 110 = 100
101 OR  110 = 111
NOT 101     = 010
```

Đáy là chuỗi toàn $0$, đỉnh là chuỗi toàn $1$:

$$
0=(0,\ldots,0),\qquad1=(1,\ldots,1).
$$

Các tiên đề đúng vì chúng đúng ở từng tọa độ trong $\mathbb B_2$. Đây là một ví dụ về việc kết hợp nhiều mô hình Boolean hai giá trị thành một mô hình tích.

Nếu đánh số các phần tử của một vũ trụ hữu hạn, mỗi tập con có thể được biểu diễn bằng vectơ bit đặc trưng. Bit tại vị trí $i$ bằng $1$ đúng khi phần tử thứ $i$ thuộc tập. Khi ấy:

- Hợp tập hợp tương ứng OR.
- Giao tập hợp tương ứng AND.
- Phần bù tương ứng NOT trong đúng độ dài đã chọn.

### Mặt nạ xác định phạm vi phần bù

Giả sử chỉ có ba cờ hợp lệ, nên mặt nạ vũ trụ là `111`. Với số nguyên trong chương trình, phép đảo bit có thể đảo cả những bit nằm ngoài ba cờ ấy.

Trong Java, nếu `flags` là mặt nạ của ba cờ, phần bù trong vũ trụ ba bit có thể viết:

```java
int universeMask = 0b111;
int complement = (~flags) & universeMask;
```

Mặt nạ cuối giữ kết quả trong đúng mô hình $\mathbb B_2^3$. Bỏ thông tin về độ rộng hoặc vũ trụ có thể khiến “phần bù” trong mã khác với phần bù của mô hình mong muốn.

## 9. Vì sao từng nhóm tiên đề có ý nghĩa?

Một cấu trúc có vài luật giống Boolean chưa chắc là đại số Boolean.

### 9.1. Có đáy, đỉnh và phân phối nhưng thiếu phần bù

Xét chuỗi ba phần tử

$$
0\prec u\prec1,
$$

với $\wedge=\min$ và $\vee=\max$. Đây là một dàn có đáy, đỉnh và phân phối.

Nhưng $u$ không có phần bù. Điều kiện $u\wedge v=0$ buộc $v=0$, còn khi ấy $u\vee v=u\ne1$.

Vì vậy cấu trúc này không là đại số Boolean.

### 9.2. Có phần bù nhưng thiếu phân phối

Xét dàn có đáy $0$, đỉnh $1$ và ba phần tử trung gian $a,b,c$ đôi một không so sánh được. Với hai phần tử trung gian khác nhau, meet bằng $0$ và join bằng $1$.

Mỗi phần tử trung gian có phần bù, nhưng:

$$
a\wedge(b\vee c)=a\wedge1=a,
$$

trong khi

$$
(a\wedge b)\vee(a\wedge c)=0\vee0=0.
$$

Luật phân phối sai, nên đây cũng không là đại số Boolean.

Hai ví dụ cho thấy không thể chỉ kiểm tra có hai hằng và có một phép phủ định rồi bỏ qua các luật liên kết phép toán.

## 10. Biểu thức, phép gán và đồng nhất thức

Một biểu thức Boolean được tạo từ biến, hằng $0,1$ và các phép toán. Ví dụ:

$$
E(p,q,r)=(p\wedge q)\vee(p\wedge r).
$$

Trong mô hình hai giá trị, một phép gán chọn giá trị $0$ hoặc $1$ cho từng biến. Sau đó các bảng phép toán xác định giá trị của biểu thức.

Một **đồng nhất thức** là đẳng thức đúng với mọi cách chọn giá trị của các biến trong cấu trúc đang xét. Ví dụ:

$$
(p\wedge q)\vee(p\wedge r)=p\wedge(q\vee r)
$$

là luật phân phối được dùng theo chiều ngược lại.

Đẳng thức của hai biểu thức phải được phân biệt với phép gán trong chương trình. Trong ký hiệu toán học, dấu $=$ nói hai biểu thức có cùng giá trị; nó không yêu cầu thay đổi trạng thái của một biến.

### Hai cách kiểm tra thường dùng

Với $n$ biến trên $\mathbb B_2$, có $2^n$ phép gán. Có thể lập bảng chân trị để so sánh hai biểu thức ở mọi hàng.

Một cách khác là biến đổi bằng các tiên đề và các luật đã chứng minh. Cách này cho một lập luận theo cấu trúc và có thể áp dụng trong các mô hình đại số Boolean tổng quát như tập hợp hoặc vectơ bit.

Khi kiểm tra một cấu trúc mới có phải đại số Boolean không, cần xác định toàn bộ tập, phép toán, hằng và chứng minh các tiên đề trên chính cấu trúc ấy.

## 11. Một ví dụ biến đổi có giải thích

Xét

$$
E=(p\wedge q)\vee(p\wedge\neg q).
$$

Dùng phân phối theo chiều gom nhân tử chung:

$$
E=p\wedge(q\vee\neg q).
$$

Dùng luật phần bù:

$$
E=p\wedge1.
$$

Dùng luật đơn vị của AND:

$$
E=p.
$$

Mỗi bước có một lý do đại số. Trực giác trên mô hình hai giá trị cũng phù hợp: nếu $p$ sai thì cả hai nhánh sai; nếu $p$ đúng thì trong hai trường hợp $q$ và $\neg q$, luôn có một nhánh đúng.

Trong mô hình tập hợp, cùng một phép chứng minh trở thành

$$
(P\cap Q)\cup(P\cap(U\setminus Q))=P.
$$

Một chuỗi biến đổi có thể phục vụ nhiều mô hình vì nó chỉ sử dụng các luật chung của cấu trúc.

## 12. Khi chuyển từ đại số sang điều kiện trong mã

Trong Java, với các biến Boolean đã có giá trị:

- `!p` biểu diễn NOT.
- `p && q` có giá trị của AND.
- `p || q` có giá trị của OR.

Có thể dùng các luật Boolean để chứng minh giá trị của những biểu thức thuần túy. Nhưng các luật đại số chỉ nói về giá trị, còn việc thực thi biểu thức có thể chứa thứ tự đánh giá và tác dụng phụ.

Ví dụ, `f() || g()` và `g() || f()` có thể gọi những hàm khác nhau do đánh giá ngắn mạch, dù OR trên hai giá trị có tính giao hoán. Nếu các hàm thay đổi trạng thái hoặc có thể phát sinh lỗi, đổi biểu thức cần xét thêm ngữ nghĩa thực thi.

Cũng cần xác nhận miền chân trị. Một hệ thống có giá trị “không biết” hoặc `NULL` không tự là mô hình hai giá trị của bài. Chẳng hạn, nếu phủ định của “không biết” vẫn là “không biết”, biểu thức $p\vee\neg p$ có thể không nhận giá trị đúng như trong $\mathbb B_2$.

Khi áp dụng đại số Boolean, hãy xác định rõ các biến đang đại diện cho giá trị Boolean ổn định, các bit hay các tập hợp nào, và các phép toán của hệ thống có đúng với mô hình đã chọn hay không.

## 13. Các lỗi nhận thức thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Đại số Boolean luôn chỉ có hai phần tử.” | Mô hình hai giá trị có hai phần tử; tập các tập con và vectơ bit cũng là các đại số Boolean. |
| “$0,1$ phải là hai số nguyên.” | Trong mô hình tổng quát, chúng là đáy và đỉnh, chẳng hạn $\varnothing,U$. |
| “OR chính là cộng số nguyên hoặc XOR.” | OR có $1\vee1=1$, khác hai phép cộng được nhắc đến. |
| “Đơn vị của OR và AND giống nhau.” | OR có đơn vị $0$; AND có đơn vị $1$. |
| “Có phần bù thì tự động là Boolean.” | Cần cả các luật dàn và tính phân phối. |
| “NOT không phụ thuộc phạm vi dữ liệu.” | Trong mô hình tập hợp hoặc mặt nạ bit, phần bù phụ thuộc vũ trụ hoặc độ rộng. |
| “Một vài phép gán đúng chứng minh được đồng nhất thức.” | Cần mọi phép gán hoặc một chứng minh từ luật tổng quát. |
| “Giao hoán cho phép đổi mọi lệnh gọi hàm trong mã.” | Luật nói về giá trị; tác dụng phụ và thứ tự đánh giá cần được xét riêng. |

## 14. Bài tập tự kiểm tra

### Bài 1: Tính giá trị

Với $p=1,q=0,r=1$, tính

$$
(p\wedge\neg q)\vee(q\wedge r).
$$

**Lời giải:** $\neg q=1$, nên nhánh đầu bằng $1\wedge1=1$, nhánh sau bằng $0\wedge1=0$. Kết quả là $1$.

### Bài 2: Xác định đơn vị và phần tử hấp thụ

Điền đơn vị và phần tử hấp thụ của OR, AND.

**Lời giải:** OR có đơn vị $0$ và hấp thụ $1$. AND có đơn vị $1$ và hấp thụ $0$.

### Bài 3: Rút gọn bằng luật

Rút gọn

$$
(p\vee0)\wedge(p\vee\neg p).
$$

**Lời giải:** Dùng đơn vị OR cho $p\vee0=p$, dùng phần bù cho $p\vee\neg p=1$, rồi $p\wedge1=p$.

### Bài 4: Mô hình tập hợp

Cho $U=\{a,b,c\}$, $A=\{a,c\}$ và $B=\{b,c\}$. Tính $A\wedge B$, $A\vee B$, $\neg A$ trong đại số $\mathcal P(U)$.

**Lời giải:** Các kết quả là $\{c\}$, $U$, $\{b\}$.

### Bài 5: Tính trên vectơ bit

Trong đại số bốn bit, tính NOT của `1010` và OR của `1010` với `0110`.

**Lời giải:** NOT cho `0101`; OR cho `1110`. Độ rộng bốn bit là một phần của mô hình.

### Bài 6: Nhận diện thiếu tiên đề

Một cấu trúc có ba phần tử $0\prec u\prec1$, với AND là min và OR là max. Vì sao không thể chọn một giá trị cho $\neg u$ để biến nó thành đại số Boolean?

**Lời giải:** Muốn $u\wedge\neg u=0$ phải chọn $\neg u=0$. Nhưng khi đó $u\vee\neg u=u\ne1$. Không phần tử nào đồng thời thỏa cả hai luật phần bù.

### Bài 7: Phủ định một biểu thức

Viết $\neg(p\vee q)$ chỉ bằng phủ định từng biến và một phép AND hoặc OR.

**Lời giải:** Theo De Morgan,

$$
\neg(p\vee q)=\neg p\wedge\neg q.
$$

Không được giữ nguyên OR khi đưa phủ định vào trong.

## 15. Cách sử dụng hệ tiên đề

Khi làm việc với Boolean, trước hết xác định mô hình: hai giá trị, tập hợp hay vectơ bit. Sau đó ghi rõ hai hằng, các phép toán và phạm vi phần bù. Các tiên đề cung cấp cơ sở để biến đổi biểu thức, suy ra thứ tự và chứng minh những luật như lũy đẳng, phủ định kép và De Morgan.

Điểm chung giữa các mô hình là cấu trúc phép toán. Nhờ vậy, một chứng minh đại số có thể diễn đạt đồng thời một quy tắc logic, một đẳng thức tập hợp hoặc một phép xử lý mặt nạ bit, miễn là các thành phần đều được hiểu theo đúng mô hình đã chọn.