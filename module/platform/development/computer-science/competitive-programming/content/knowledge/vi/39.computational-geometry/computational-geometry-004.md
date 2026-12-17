# Tính khoảng cách, hình chiếu và giao của các đối tượng cơ bản

Trong hình học tính toán, một công thức đúng cho **đường thẳng** chưa chắc đúng cho **tia** hay **đoạn thẳng**. Một giao điểm tính ra bằng số thực cũng chưa chắc nằm trên các đối tượng mà đề bài hỏi. Khi giải đề trong giới hạn thời gian và bộ nhớ, cần quyết định đúng loại đối tượng, xử lý trường hợp suy biến, rồi mới tối ưu việc cài đặt.

Bài này tập trung vào mặt phẳng hai chiều: điểm, đường thẳng, tia, đoạn thẳng và đường tròn. Các phép tính cơ bản đều có thời gian $O(1)$; khó khăn chủ yếu nằm ở điều kiện tồn tại, kiểu dữ liệu và các ca biên.

## 1. Mục tiêu và quy ước

Sau bài học, bạn cần làm được:

- Tìm hình chiếu và điểm gần nhất của một điểm lên đường thẳng, tia hoặc đoạn thẳng.
- Phân biệt không giao, giao một điểm và giao cả một đoạn.
- Tính giao đường thẳng với đường tròn, giao hai đường tròn.
- Tính khoảng cách giữa hai đoạn thẳng bằng một lời giải đầy đủ.
- Tự tạo ca kiểm thử cho điểm trùng nhau, tiếp xúc, chồng lấn và dữ liệu lớn.

Quy ước:

- $A=(A_x,A_y)$ là một điểm; $\overrightarrow{AB}=B-A$ là một vectơ.
- Đoạn $AB$ **bao gồm hai đầu mút**. Tia gốc $A$ qua $B$ bao gồm gốc $A$.
- Đường tròn là **đường biên** gồm các điểm cách tâm đúng bằng bán kính; không đồng nhất nó với hình tròn chứa cả phần bên trong.
- Đường thẳng và tia xác định bởi $A,B$ yêu cầu $A\ne B$. Đoạn thẳng được phép có $A=B$; khi đó nó chỉ là một điểm.
- Bán kính không âm. Bán kính bằng $0$ là trường hợp suy biến thành một điểm.

## 2. Ba công cụ vectơ dùng xuyên suốt

Với $u=(u_x,u_y)$ và $v=(v_x,v_y)$:

$$
u\cdot v=u_xv_x+u_yv_y,\qquad
u\times v=u_xv_y-u_yv_x,
$$

$$
\|u\|^2=u\cdot u,\qquad
\|u\|=\sqrt{u\cdot u}.
$$

Tích vô hướng giúp đo thành phần dọc theo một hướng. Tích có hướng trong hai chiều là một số, giúp kiểm tra hai hướng có song song và một điểm nằm về phía nào của đường thẳng.

Đặt:

$$
\operatorname{orient}(A,B,C)=(B-A)\times(C-A).
$$

- Dương: $C$ ở bên trái hướng $A\to B$.
- Âm: $C$ ở bên phải hướng $A\to B$.
- Bằng $0$: ba điểm thẳng hàng.

Không cần tính góc bằng `acos` hoặc hệ số góc để giải các bài trong bài học này. Công thức hệ số góc thường làm phát sinh nhánh riêng cho đường thẳng đứng, trong khi biểu diễn vectơ xử lý được ngay.

### Một biểu diễn, ba loại đối tượng

Đặt $d=B-A$. Các điểm trên đường mang hướng $d$ có dạng:

$$
X(t)=A+td.
$$

| Đối tượng | Miền tham số $t$ |
|---|---|
| Đường thẳng qua $A,B$ | $t\in\mathbb{R}$ |
| Tia gốc $A$ qua $B$ | $t\ge 0$ |
| Đoạn thẳng $AB$ | $0\le t\le 1$ |

Đây là khác biệt phải giữ lại sau mọi phép giải phương trình. Chẳng hạn, $t=1.4$ là một điểm hợp lệ trên đường thẳng và trên tia, nhưng không nằm trên đoạn $AB$.

## 3. Hình chiếu và khoảng cách từ điểm

### 3.1. Khoảng cách giữa hai điểm

$$
\operatorname{dist}(P,Q)=\|P-Q\|.
$$

Nếu chỉ so sánh hai khoảng cách, có thể so sánh bình phương để tránh căn bậc hai. Chỉ làm vậy khi các đại lượng đều không âm và kiểu dữ liệu chứa được bình phương.

### 3.2. Chiếu lên đường thẳng

Cho điểm $P$ và đường thẳng qua $A,B$, với $d=B-A\ne 0$. Gọi $H=A+t_0d$ là hình chiếu vuông góc của $P$.

Điều kiện vuông góc:

$$
(P-H)\cdot d=0.
$$

Thay $H$ vào và chuyển vế:

$$
t_0=\frac{(P-A)\cdot d}{d\cdot d},\qquad
H=A+t_0d.
$$

Khoảng cách từ điểm đến đường thẳng là:

$$
\operatorname{dist}(P,\ell)=\|P-H\|
=\frac{|d\times(P-A)|}{\|d\|}.
$$

Hai biểu thức tương đương trong số học chính xác. Biểu thức qua hình chiếu thuận tiện khi cần cả vị trí gần nhất; biểu thức tích có hướng thường ngắn hơn khi chỉ cần khoảng cách.

**Không thay đường thẳng bằng đoạn thẳng trong công thức trên.** Chân đường vuông góc có thể nằm ngoài đoạn.

### 3.3. Điểm gần nhất trên tia và đoạn thẳng

Xét bình phương khoảng cách từ $P$ đến $X(t)$:

$$
f(t)=\|P-A-td\|^2
=(d\cdot d)(t-t_0)^2+\text{hằng số}.
$$

Vì $d\cdot d>0$, giá trị nhỏ nhất không ràng buộc đạt tại $t_0$. Khi giới hạn miền tham số, chỉ cần đưa $t_0$ về giá trị hợp lệ gần nhất:

- Trên đường thẳng: $t=t_0$.
- Trên tia: $t=\max(0,t_0)$.
- Trên đoạn: $t=\min(1,\max(0,t_0))$.

Sau đó đặt $Q=A+td$ và trả về $\|P-Q\|$.

Với đoạn suy biến $A=B$, điểm gần nhất chính là $A$. Phải xử lý trường hợp này **trước phép chia**.

### Ví dụ: cùng một đường mang, ba vị trí chân chiếu

Cho $A=(0,0)$, $B=(4,0)$, nên $d=(4,0)$ và $d\cdot d=16$.

| Điểm $P$ | $t_0$ | Điểm gần nhất trên đoạn $AB$ | Khoảng cách đến đoạn |
|---|---:|---|---:|
| $(2,3)$ | $1/2$ | $(2,0)$ | $3$ |
| $(6,3)$ | $3/2$ | $(4,0)$ | $\sqrt{13}$ |
| $(-2,3)$ | $-1/2$ | $(0,0)$ | $\sqrt{13}$ |

Cả ba điểm đều cách **đường thẳng** $y=0$ một khoảng bằng $3$. Chỉ hàng đầu có chân chiếu nằm trong đoạn.

### Chọn đối tượng trước khi cài đặt

Một bài “khoảng cách từ vị trí robot đến thanh chắn” thường dùng đoạn thẳng. Một bài “khoảng cách đến đường biên kéo dài vô hạn” dùng đường thẳng. Đọc kỹ mô tả thay vì chọn công thức theo hình vẽ.

## 4. Giao hai đường thẳng

Cho hai đường thẳng hợp lệ:

$$
\ell_1:A+tr,\quad r=B-A\ne 0,
$$

$$
\ell_2:C+us,\quad s=D-C\ne 0.
$$

Đặt $w=C-A$. Giao điểm thỏa:

$$
tr-us=w.
$$

Lấy tích có hướng lần lượt với $s$ và $r$:

$$
t=\frac{w\times s}{r\times s},\qquad
u=\frac{w\times r}{r\times s}.
$$

Nếu $r\times s\ne 0$, hai đường thẳng có đúng một giao điểm:

$$
X=A+tr.
$$

Ví dụ: $A=(0,0)$, $B=(4,4)$, $C=(0,4)$, $D=(4,0)$.

$$
r\times s=-32,\quad w\times s=-16
\Rightarrow t=\frac12
\Rightarrow X=(2,2).
$$

### Khi mẫu số bằng 0

Nếu $r\times s=0$, không được tiếp tục phép chia:

- Nếu $w\times r\ne 0$: hai đường thẳng song song và phân biệt, không có giao điểm.
- Nếu $w\times r=0$: hai đường thẳng trùng nhau, có vô số điểm chung.

Hàm giao đường thẳng nên trả về trạng thái như `NONE`, `POINT`, `COINCIDENT`, thay vì dùng một tọa độ đặc biệt để báo lỗi. Điểm $(0,0)$ hoàn toàn có thể là giao điểm thật.

Nếu đầu vào cho $A=B$, đó không phải đường thẳng hợp lệ theo quy ước. Tùy đề, hãy loại dữ liệu này hoặc xử lý nó như một đối tượng điểm riêng; không âm thầm áp dụng công thức đường thẳng.

## 5. Từ giao đường thẳng sang giao tia và đoạn thẳng

### 5.1. Hai đường mang không song song

Tính $t,u$ như phần trên, sau đó kiểm tra miền tham số:

- Hai đoạn: cần $t,u\in[0,1]$.
- Tia thứ nhất và đoạn thứ hai: cần $t\ge 0$, $u\in[0,1]$.
- Hai tia: cần $t,u\ge 0$.

Nếu chỉ một tham số không hợp lệ, giao hai đối tượng là rỗng dù hai đường mang vẫn cắt nhau.

Ví dụ, đoạn $(0,0)$–$(1,0)$ và đoạn $(2,-1)$–$(2,1)$ có hai đường mang giao tại $(2,0)$. Với đoạn thứ nhất, $t=2$, nên hai đoạn **không giao**.

Nếu dùng số thực, phép kiểm tra miền có thể cho phép sai số rất nhỏ ở biên theo chính sách của đề. Không mở rộng miền bằng một hằng số lớn để “chữa” mọi trường hợp.

### 5.2. Hai đường mang trùng nhau

Khi cùng nằm trên một đường thẳng, bài toán trở thành giao các khoảng một chiều. Chọn hướng khác không $r$ và biểu diễn mỗi điểm $X$ bằng:

$$
\lambda(X)=\frac{(X-A)\cdot r}{r\cdot r}.
$$

- Đoạn $CD$ tương ứng với khoảng đóng giữa $\lambda(C)$ và $\lambda(D)$.
- Tia gốc $C$ hướng $s$ tương ứng với $[\lambda(C),+\infty)$ nếu $s$ cùng hướng $r$, hoặc $(-\infty,\lambda(C)]$ nếu ngược hướng.
- Đường thẳng tương ứng với cả trục số.

Lấy giao các khoảng rồi chuyển kết quả về điểm trong mặt phẳng:

- Khoảng rỗng: không giao.
- Khoảng chỉ có một giá trị: giao một điểm.
- Khoảng có độ dài dương: giao một đoạn.
- Khoảng không bị chặn: giao một tia hoặc cả đường thẳng, tùy đầu vào.

Với tọa độ nguyên và chỉ cần giao hai đoạn thẳng hàng, có thể so sánh theo tọa độ $x$, hoặc theo $y$ nếu đường thẳng đứng, để tránh phép chia.

## 6. Giao hai đoạn thẳng: kiểm tra chính xác và phân loại

### 6.1. Kiểm tra bằng định hướng

Với hai đoạn $AB$ và $CD$, đặt:

$$
o_1=\operatorname{orient}(A,B,C),\quad
o_2=\operatorname{orient}(A,B,D),
$$

$$
o_3=\operatorname{orient}(C,D,A),\quad
o_4=\operatorname{orient}(C,D,B).
$$

Nếu $o_1,o_2$ trái dấu và $o_3,o_4$ trái dấu, hai đoạn cắt nhau ở bên trong cả hai đoạn.

Tuy nhiên, đây chưa phải toàn bộ bài toán. Phải kiểm tra thêm các trường hợp định hướng bằng $0$: đầu mút của một đoạn nằm trên đoạn kia.

Điểm $P$ thuộc đoạn $AB$ khi và chỉ khi:

1. $\operatorname{orient}(A,B,P)=0$;
2. $P_x$ nằm giữa $A_x,B_x$ và $P_y$ nằm giữa $A_y,B_y$, kể cả dấu bằng.

Điều kiện thứ hai rất quan trọng: thẳng hàng không có nghĩa là nằm trên đoạn.

**Không nhân $o_1o_2$ để xét dấu** nếu giá trị tích có thể tràn. So sánh dấu của từng định hướng là đủ.

### 6.2. Kết quả có thể là cả một đoạn

Hai đoạn đóng có ba kiểu giao:

| Kiểu | Ví dụ |
|---|---|
| Rỗng | $[(0,0),(1,0)]$ với $[(2,0),(3,0)]$ |
| Một điểm | $[(0,0),(2,0)]$ với $[(2,0),(2,3)]$ |
| Một đoạn | $[(0,0),(4,0)]$ với $[(2,0),(6,0)]$ |

Ví dụ cuối giao nhau trên đoạn $[(2,0),(4,0)]$. Không có một “giao điểm duy nhất” để trả về.

Để dựng kết quả trong trường hợp thẳng hàng:

1. Sắp hai đầu mút của từng đoạn theo thứ tự từ điển $(x,y)$.
2. Gọi $L$ là đầu mút bắt đầu lớn hơn, $R$ là đầu mút kết thúc nhỏ hơn.
3. Nếu $L>R$, giao rỗng.
4. Nếu $L=R$, giao là điểm $L$.
5. Nếu $L<R$, giao là đoạn $LR$.

Thứ tự từ điển cũng dùng được cho đường thẳng đứng vì khi $x$ bằng nhau nó so sánh $y$. Hai đoạn suy biến cần được xét như điểm; kiểm tra thuộc đoạn ở trên đã bao quát được chúng.

Nếu hai đường mang không song song và đã xác nhận hai đoạn giao nhau, dùng công thức ở mục 4 để dựng tọa độ giao. Với đầu vào nguyên, giao điểm vẫn có thể là phân số, chẳng hạn $(1/2,1/2)$.

## 7. Khoảng cách giữa hai đoạn thẳng

Khoảng cách giữa hai tập điểm $S,T$ là giá trị nhỏ nhất của $\|P-Q\|$ với $P\in S$, $Q\in T$.

Với hai đoạn $AB,CD$:

1. Nếu hai đoạn giao nhau, khoảng cách bằng $0$.
2. Nếu không giao nhau, khoảng cách bằng:

$$
\min\big(
\operatorname{dist}(A,CD),
\operatorname{dist}(B,CD),
\operatorname{dist}(C,AB),
\operatorname{dist}(D,AB)
\big).
$$

Mỗi thành phần là khoảng cách **điểm–đoạn**, không phải điểm–đường thẳng.

### Vì sao chỉ cần bốn khoảng cách?

Hai đoạn đóng, hữu hạn nên luôn có một cặp điểm gần nhất.

Nếu một điểm trong cặp là đầu mút, nó đã được xét trong bốn khoảng cách. Nếu cả hai đều ở bên trong và khoảng cách dương, vectơ nối chúng phải vuông góc với cả hai hướng đoạn; nếu không, dịch một điểm rất ít dọc đoạn sẽ làm khoảng cách nhỏ đi.

Trong mặt phẳng, điều này buộc hai đoạn song song. Khi hai đoạn song song có phần hình chiếu chồng nhau, có thể chọn một cặp gần nhất mà ít nhất một điểm là đầu mút. Vì vậy bốn phép tính vẫn đủ.

Lập luận này dành cho **mặt phẳng hai chiều**. Không sao chép nguyên công thức sang hai đoạn chéo nhau trong không gian ba chiều.

### Bẫy thường gặp

Hai đoạn $[(0,0),(4,0)]$ và $[(2,-2),(2,2)]$ giao nhau tại $(2,0)$. Khoảng cách thật bằng $0$, nhưng khoảng cách từ mỗi đầu mút tới đoạn kia đều bằng $2$.

Do đó không được bỏ bước kiểm tra giao rồi chỉ lấy nhỏ nhất của bốn khoảng cách.

## 8. Đường thẳng, tia, đoạn thẳng giao đường tròn

Cho đường tròn tâm $O$, bán kính $R\ge 0$ và đường thẳng qua $A,B$, với $d=B-A\ne 0$.

### 8.1. Dùng hình chiếu để giảm bài toán

Tìm hình chiếu $H$ của tâm $O$ lên đường thẳng:

$$
t_0=\frac{(O-A)\cdot d}{d\cdot d},\qquad
H=A+t_0d.
$$

Đặt:

$$
\rho^2=\|O-H\|^2,\qquad
\Delta=R^2-\rho^2.
$$

Trong số học chính xác:

- $\Delta<0$: không giao.
- $\Delta=0$: tiếp xúc tại $H$.
- $\Delta>0$: có hai giao điểm.

Khi $\Delta>0$, theo định lý Pythagore, khoảng cách từ $H$ đến mỗi giao điểm bằng $\sqrt{\Delta}$. Vì vậy:

$$
X_\pm=H\pm \frac{d}{\|d\|}\sqrt{\Delta}.
$$

Hoặc dùng trực tiếp tham số:

$$
t_\pm=t_0\pm\sqrt{\frac{\Delta}{d\cdot d}},\qquad
X_\pm=A+t_\pm d.
$$

### 8.2. Lọc theo miền tham số

- Với đường thẳng: giữ mọi nghiệm.
- Với tia: chỉ giữ $t_\pm\ge 0$.
- Với đoạn: chỉ giữ $0\le t_\pm\le 1$.

Nghiệm kép khi tiếp xúc chỉ được trả về **một lần**. Đầu mút nằm trên đường tròn được tính là giao.

Ví dụ, đường tròn $O=(0,0)$, $R=5$ và đường thẳng $y=3$ có giao điểm $(-4,3)$, $(4,3)$. Nếu đối tượng là đoạn từ $(0,3)$ đến $(6,3)$, chỉ còn $(4,3)$.

Một đoạn nằm hoàn toàn bên trong hình tròn có thể không cắt **đường tròn**. “Có điểm nằm trong hình tròn” và “có giao với đường biên” là hai câu hỏi khác nhau.

Nếu đoạn suy biến thành một điểm $A$, chỉ cần kiểm tra $\|A-O\|=R$. Không sử dụng công thức chia cho $d\cdot d$.

### 8.3. Chú ý khi lấy căn

Trong số thực, một $\Delta$ rất gần $0$ có thể bị tính thành số âm rất nhỏ. Quy trình đúng là:

1. So sánh $\Delta$ với ngưỡng sai số đã chọn theo thang đo.
2. Nếu âm đáng kể, kết luận không giao.
3. Nếu nằm trong vùng tiếp xúc, xử lý là một nghiệm.
4. Chỉ sau khi đã xác nhận không âm theo chính sách đó mới dùng $\sqrt{\max(0,\Delta)}$.

Không dùng $\sqrt{\max(0,\Delta)}$ ngay từ đầu cho mọi giá trị âm. Cách đó sẽ biến cả trường hợp cách xa đường tròn thành tiếp xúc giả.

## 9. Giao hai đường tròn

Cho hai đường tròn $(O_1,R_1)$, $(O_2,R_2)$ và:

$$
D=\|O_2-O_1\|.
$$

### 9.1. Phân loại trước khi dựng điểm

Nếu $D=0$:

- $R_1\ne R_2$: đồng tâm, không có điểm chung.
- $R_1=R_2>0$: trùng nhau, vô số điểm chung.
- $R_1=R_2=0$: cả hai cùng là một điểm, giao là điểm đó.

Nếu $D>0$:

- $D>R_1+R_2$: hai đường tròn ở ngoài nhau, không giao.
- $D<|R_1-R_2|$: một đường tròn nằm bên trong đường kia và không tiếp xúc.
- $D=R_1+R_2$ hoặc $D=|R_1-R_2|$: có một điểm chung.
- $|R_1-R_2|<D<R_1+R_2$: có hai điểm chung.

Các dấu bằng trong triển khai số thực cần dùng cùng chính sách so sánh với phần dựng điểm.

### 9.2. Công thức dựng giao điểm

Với $D>0$ và đã xác định có giao, đặt:

$$
e=\frac{O_2-O_1}{D},\qquad
a=\frac{R_1^2-R_2^2+D^2}{2D},
$$

$$
M=O_1+ae,\qquad
h^2=R_1^2-a^2.
$$

Giải thích: nếu $X$ là giao điểm, trừ hai phương trình $\|X-O_1\|^2=R_1^2$ và $\|X-O_2\|^2=R_2^2$ sẽ xác định thành phần của $X-O_1$ theo hướng $e$ là $a$. Thành phần vuông góc còn lại có bình phương bằng $R_1^2-a^2$.

Đặt $e^\perp=(-e_y,e_x)$. Khi $h^2>0$:

$$
X_\pm=M\pm h e^\perp.
$$

Nếu tiếp xúc thì $h=0$ và chỉ có điểm $M$. Khi tính toán, chỉ kẹp $h^2$ âm rất nhỏ về $0$ sau khi phân loại có giao; không dùng phép kẹp để che đi kết luận không giao.

**$a$ không bắt buộc nằm trong $[0,D]$.** Trong các cấu hình bán kính chênh lệch lớn, điểm $M$ có thể nằm ngoài đoạn nối tâm; đó không tự động là lỗi.

Ví dụ: hai đường tròn có tâm $(0,0)$, $(6,0)$ và cùng bán kính $5$:

$$
D=6,\quad a=3,\quad h=4.
$$

Hai giao điểm là $(3,4)$ và $(3,-4)$.

## 10. Độ chính xác: tách quyết định cấu trúc khỏi tính tọa độ

Hai loại câu hỏi có nhu cầu khác nhau:

- **Quyết định cấu trúc:** hai đoạn có giao không, điểm có thẳng hàng không, có chồng lấn không?
- **Đo lường:** giao điểm ở đâu, khoảng cách là bao nhiêu?

Nếu tọa độ nguyên, thường nên dùng số nguyên đủ rộng cho quyết định cấu trúc, rồi dùng số thực cho hình chiếu, căn bậc hai và kết quả.

### 10.1. Kiểu số nguyên và phép ép kiểu

Với $|x|,|y|\le 10^9$, hiệu hai tọa độ có thể đạt $2\cdot10^9$. Mỗi tích trong định hướng có thể đạt cỡ $4\cdot10^{18}$ và phép trừ hai tích cần được xét theo giới hạn riêng.

Dùng `__int128` cho trung gian là lựa chọn đơn giản trong GNU C++17. Quan trọng hơn, phải ép kiểu **trước phép trừ và phép nhân**:

~~~cpp
__int128 dx = (__int128)b.x - a.x;
~~~

Ép kiểu sau khi một biểu thức đã tràn không sửa được kết quả. Nếu đề cho tọa độ lớn hơn, phải tính lại chặn trên; `__int128` cũng có giới hạn.

### 10.2. Không có một EPS phù hợp cho mọi biểu thức

Sai số tuyệt đối của tọa độ, tích có hướng và bình phương khoảng cách không có cùng đơn vị:

- Tọa độ và khoảng cách có đơn vị độ dài.
- Tích có hướng và bình phương khoảng cách có đơn vị độ dài bình phương.
- Tham số $t$ không có đơn vị.

Có thể bắt đầu bằng ý tưởng ngưỡng tuyệt đối kết hợp tương đối:

$$
|a-b|\le \varepsilon_{\text{abs}}+
\varepsilon_{\text{rel}}\max(|a|,|b|),
$$

nhưng hai hằng số phải được chọn theo đại lượng đang so sánh, kích thước đầu vào và yêu cầu chấm. Với phép kiểm tra hai vectơ gần song song, thang đo $\|r\|\|s\|$ có ý nghĩa hơn một ngưỡng cố định cho mọi tích có hướng.

Trong lời giải thực tế:

1. Đọc chặn tọa độ và sai số cho phép của đề.
2. Tránh số thực cho kiểm tra định hướng nếu có thể làm chính xác bằng số nguyên.
3. Dùng `long double` cho phép chia và căn khi môi trường hỗ trợ lợi ích độ chính xác.
4. Xử lý đối tượng suy biến trước.
5. Kiểm tra cấu hình gần song song, gần tiếp xúc và tọa độ lớn.
6. In đủ chữ số, nhưng nhớ rằng in nhiều chữ số không khôi phục độ chính xác đã mất.

Không dùng phép so sánh “gần bằng” tùy ý làm bộ so sánh của `sort`: nó có thể phá tính thứ tự bắc cầu. Với đầu mút nguyên, sắp theo thứ tự từ điển chính xác.

## 11. Bài mẫu hoàn chỉnh: khoảng cách giữa hai đoạn

### Đề bài

Cho $T$ truy vấn độc lập. Mỗi truy vấn gồm hai đoạn đóng $AB$ và $CD$ trên mặt phẳng. Tính khoảng cách nhỏ nhất giữa chúng.

- $1\le T\le 2\cdot10^5$.
- Tọa độ là số nguyên và có trị tuyệt đối không vượt quá $10^9$.
- Các đoạn có thể suy biến thành điểm.
- Chấp nhận sai số tuyệt đối hoặc tương đối không quá $10^{-6}$.

**Đầu vào**

- Dòng đầu: $T$.
- Mỗi dòng tiếp theo: tám số nguyên `Ax Ay Bx By Cx Cy Dx Dy`.

**Đầu ra**

Mỗi truy vấn in một khoảng cách.

### Ví dụ

~~~text
Input
5
0 0 4 0 2 -2 2 2
0 0 4 0 2 0 6 0
0 0 4 0 1 3 5 3
0 0 4 0 6 3 6 5
1 1 1 1 4 5 4 5

Output
0.0000000000
0.0000000000
3.0000000000
3.6055512755
5.0000000000
~~~

Ở truy vấn thứ tư, cặp gần nhất là $(4,0)$ và $(6,3)$, nên đáp án là $\sqrt{13}$. Ở truy vấn cuối, cả hai đoạn đều là điểm.

### Lời giải GNU C++17

Phần giao dùng số nguyên chính xác. Phần khoảng cách chuyển sang `long double`. Vì các đầu mút ban đầu là số nguyên, đoạn suy biến được nhận biết trực tiếp, không cần chọn EPS cho mẫu số bằng $0$.

~~~cpp
#include <bits/stdc++.h>
using namespace std;

using i64 = long long;
using i128 = __int128_t;
using Real = long double;

struct IPoint {
    i64 x, y;
};

struct Point {
    Real x, y;
};

Point operator+(Point a, Point b) {
    return {a.x + b.x, a.y + b.y};
}

Point operator-(Point a, Point b) {
    return {a.x - b.x, a.y - b.y};
}

Point operator*(Point a, Real k) {
    return {a.x * k, a.y * k};
}

Real dot(Point a, Point b) {
    return a.x * b.x + a.y * b.y;
}

Point toReal(IPoint p) {
    return {(Real)p.x, (Real)p.y};
}

i128 orient(IPoint a, IPoint b, IPoint c) {
    i128 ux = (i128)b.x - a.x;
    i128 uy = (i128)b.y - a.y;
    i128 vx = (i128)c.x - a.x;
    i128 vy = (i128)c.y - a.y;
    return ux * vy - uy * vx;
}

int sign(i128 x) {
    return (x > 0) - (x < 0);
}

bool onSegment(IPoint p, IPoint a, IPoint b) {
    return orient(a, b, p) == 0
        && min(a.x, b.x) <= p.x && p.x <= max(a.x, b.x)
        && min(a.y, b.y) <= p.y && p.y <= max(a.y, b.y);
}

bool intersects(IPoint a, IPoint b, IPoint c, IPoint d) {
    i128 o1 = orient(a, b, c);
    i128 o2 = orient(a, b, d);
    i128 o3 = orient(c, d, a);
    i128 o4 = orient(c, d, b);

    // Bao gom cham dau mut, chong lan va doan suy bien.
    if (o1 == 0 && onSegment(c, a, b)) return true;
    if (o2 == 0 && onSegment(d, a, b)) return true;
    if (o3 == 0 && onSegment(a, c, d)) return true;
    if (o4 == 0 && onSegment(b, c, d)) return true;

    // Giao trong: moi cap nam o hai phia nghiem ngat.
    bool opposite1 =
        (sign(o1) < 0 && sign(o2) > 0)
        || (sign(o1) > 0 && sign(o2) < 0);
    bool opposite2 =
        (sign(o3) < 0 && sign(o4) > 0)
        || (sign(o3) > 0 && sign(o4) < 0);
    return opposite1 && opposite2;
}

Point closestOnSegment(IPoint ip, IPoint ia, IPoint ib) {
    Point p = toReal(ip);
    Point a = toReal(ia);
    Point b = toReal(ib);

    if (ia.x == ib.x && ia.y == ib.y) return a;

    Point direction = b - a;
    Real t = dot(p - a, direction) / dot(direction, direction);
    t = max((Real)0, min((Real)1, t));
    return a + direction * t;
}

Real pointSegmentDistance(IPoint p, IPoint a, IPoint b) {
    Point q = closestOnSegment(p, a, b);
    Point delta = toReal(p) - q;
    return hypotl(delta.x, delta.y);
}

Real segmentDistance(IPoint a, IPoint b, IPoint c, IPoint d) {
    if (intersects(a, b, c, d)) return 0;

    return min({
        pointSegmentDistance(a, c, d),
        pointSegmentDistance(b, c, d),
        pointSegmentDistance(c, a, b),
        pointSegmentDistance(d, a, b)
    });
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int T;
    cin >> T;
    cout << fixed << setprecision(10);

    while (T--) {
        IPoint a, b, c, d;
        cin >> a.x >> a.y >> b.x >> b.y
            >> c.x >> c.y >> d.x >> d.y;
        cout << segmentDistance(a, b, c, d) << '\n';
    }
}
~~~

### Phân tích tính đúng đắn

- `intersects` kiểm tra các đầu mút thẳng hàng thuộc đoạn còn lại, rồi kiểm tra giao trong bằng hai cặp định hướng trái dấu. Vì vậy nó nhận đủ giao tại đầu mút, chồng lấn, giao trong và các đoạn suy biến.
- Nếu hai đoạn giao, khoảng cách là $0$.
- Nếu không giao, theo kết quả ở mục 7, một trong bốn khoảng cách điểm–đoạn là khoảng cách cần tìm.
- `closestOnSegment` lấy nghiệm hình chiếu rồi kẹp vào $[0,1]$, nên trả đúng điểm gần nhất trên đoạn, kể cả khi chân chiếu nằm ngoài.
- Chương trình lấy nhỏ nhất của đúng bốn giá trị đó, nên trả về khoảng cách yêu cầu.

Mỗi truy vấn dùng số lượng cố định các phép tính: thời gian $O(1)$, bộ nhớ phụ $O(1)$. Xử lý lần lượt $T$ truy vấn cho tổng thời gian $O(T)$, không cần lưu toàn bộ đầu vào.

## 12. Tự tạo bộ kiểm thử trước khi nộp

Không chỉ tạo các đoạn xiên “đẹp”. Những ca sau phân biệt lời giải đúng với nhiều lời giải gần đúng.

| Nhóm | Dữ liệu hoặc đặc điểm cần thử | Kết quả cần chú ý |
|---|---|---|
| Cắt trong | Hai đoạn tạo dấu cộng | Khoảng cách $0$ |
| Chạm đầu mút | $AB$ kết thúc đúng tại đầu $C$ | Vẫn là giao |
| Song song rời | Hai đoạn ngang cùng chiều dài, khác $y$ | Có thể có nhiều cặp gần nhất |
| Thẳng hàng rời | $[(0,0),(1,0)]$, $[(2,0),(3,0)]$ | Khoảng cách $1$, không giao |
| Chồng một phần | $[(0,0),(4,0)]$, $[(2,0),(6,0)]$ | Giao là một đoạn |
| Một đoạn chứa đoạn kia | Các đầu mút đoạn nhỏ đều thuộc đoạn lớn | Khoảng cách $0$ |
| Một đoạn là điểm | Điểm nằm trong, ngoài hoặc ở đầu đoạn còn lại | Không chia cho $0$ |
| Hai đoạn là điểm | Hai điểm trùng nhau và hai điểm khác nhau | Lần lượt $0$ và khoảng cách hai điểm |
| Đường thẳng đứng | Hai đầu mút có cùng $x$ | Không cần hệ số góc |
| Chân chiếu ngoài đoạn | Điểm $(6,3)$ đến đoạn $(0,0)$–$(4,0)$ | $\sqrt{13}$, không phải $3$ |
| Gần song song | Hướng $(10^9,1)$ và $(10^9-1,1)$ | Tích có hướng khác $0$ dù góc rất nhỏ |
| Tọa độ lớn | Kết hợp tọa độ gần $-10^9$ và $10^9$ | Trung gian không tràn |

Với các hàm đường tròn, bổ sung:

- Đường thẳng đi qua tâm, tiếp xúc, nằm ngoài và gần tiếp xúc.
- Đoạn có đúng một đầu mút trên đường tròn.
- Đoạn nằm hoàn toàn bên trong, không chạm đường biên.
- Hai đường tròn rời nhau, tiếp xúc ngoài, tiếp xúc trong và cắt tại hai điểm.
- Hai đường tròn đồng tâm khác bán kính, trùng nhau và bán kính bằng $0$.

### Các tính chất để đối chiếu tự động

Ngoài kết quả biết trước, có thể dùng các tính chất sau khi tự xây bộ kiểm thử:

- Đổi $A,B$ không làm thay đổi đoạn $AB$.
- Đổi thứ tự hai đoạn không làm thay đổi khoảng cách.
- Tịnh tiến tất cả điểm cùng một vectơ không đổi khoảng cách.
- Nhân mọi tọa độ với $k>0$ làm khoảng cách nhân với $k$.
- Nếu có giao thì khoảng cách phải bằng $0$.
- Điểm gần nhất trên đoạn có tham số thuộc $[0,1]$.
- Giao điểm dựng được phải thuộc cả hai đối tượng ban đầu.
- Giao điểm với đường tròn phải thỏa $\|X-O\|^2\approx R^2$ theo sai số đã chọn.

Các phép biến đổi kiểm thử cũng phải nằm trong chặn tọa độ để không tạo ra một bài toán khác với giới hạn kiểu dữ liệu.

### Đọc kết quả hệ thống chấm

- **Wrong Answer:** kiểm tra xem bạn có dùng đường thẳng thay cho đoạn, bỏ dấu bằng tại biên, hoặc bỏ trường hợp chồng lấn không.
- **Runtime Error hoặc kết quả NaN:** tìm phép chia cho đoạn dài $0$, đường tròn đồng tâm hoặc căn của số âm.
- **Sai chỉ ở ca lớn:** xem lại phép ép kiểu trước nhân/trừ và độ chính xác khi dựng điểm.
- **Time Limit Exceeded:** mỗi phép hình học ở đây là $O(1)$; kiểm tra vòng lặp bao ngoài, số cặp đối tượng và việc đọc/ghi, thay vì chỉ thay căn bậc hai bằng thủ thuật nhỏ.

Với $N$ đoạn, kiểm tra mọi cặp vẫn là $O(N^2)$ dù mỗi lần kiểm tra là $O(1)$. Tối ưu bài toán nhiều đối tượng cần dựa vào ràng buộc và cấu trúc bài, không chỉ tối ưu một công thức.

## 13. Bài tập tự luyện

### Phần đề

**Bài 1.** Cho $A=(1,1)$, $B=(5,1)$, $P=(-1,4)$. Tính hình chiếu của $P$ lên đường thẳng $AB$, điểm gần nhất trên tia $A\to B$ và điểm gần nhất trên đoạn $AB$.

**Bài 2.** Tìm giao của hai đoạn $[(0,0),(6,3)]$ và $[(2,1),(8,4)]$. Trả về loại kết quả và các đầu mút nếu giao là một đoạn.

**Bài 3.** Cho đường tròn tâm $(0,0)$ bán kính $5$ và đoạn từ $(0,3)$ đến $(6,3)$. Tính tham số của mọi nghiệm trên đường mang rồi chỉ ra nghiệm thuộc đoạn.

**Bài 4.** Hai đường tròn có tâm $(0,0)$, $(8,0)$ và bán kính lần lượt $5,3$. Xác định số giao điểm và tọa độ.

### Phần tự đối chiếu

1. $d=(4,0)$, $t_0=-1/2$. Hình chiếu lên đường thẳng là $(-1,1)$, khoảng cách $3$. Trên tia và đoạn, kẹp $t$ về $0$, được điểm $(1,1)$ và khoảng cách $\sqrt{13}$.
2. Hai đoạn thẳng hàng vì cùng nằm trên $y=x/2$. Giao là đoạn từ $(2,1)$ đến $(6,3)$.
3. Với $A=(0,3)$, $d=(6,0)$, ta có $t_0=0$, $\Delta=16$. Hai nghiệm là $t=\pm 2/3$, ứng với $(-4,3)$ và $(4,3)$. Chỉ $t=2/3$ nằm trong $[0,1]$.
4. Khoảng cách hai tâm là $8=5+3$, nên tiếp xúc ngoài tại $(5,0)$.

## 14. Bảng nhớ nhanh

| Việc cần làm | Công cụ chính | Điều kiện không được quên |
|---|---|---|
| Chiếu điểm lên đường thẳng | $t=((P-A)\cdot d)/(d\cdot d)$ | $d\ne 0$ |
| Điểm gần nhất trên tia | Kẹp $t$ về $[0,+\infty)$ | Hướng tia có ý nghĩa |
| Điểm gần nhất trên đoạn | Kẹp $t$ về $[0,1]$ | Đoạn dài $0$ là một điểm |
| Giao hai đường thẳng | Tích có hướng và tham số | Xét song song, trùng nhau trước chia |
| Giao hai đoạn | Định hướng và thuộc đoạn | Có thể giao cả một đoạn |
| Khoảng cách hai đoạn 2D | Kiểm tra giao, rồi bốn khoảng cách điểm–đoạn | Không bỏ bước kiểm tra giao |
| Giao đường tròn với đường mang | Hình chiếu tâm và Pythagore | Lọc miền nếu là tia hoặc đoạn |
| Giao hai đường tròn | Phân loại theo khoảng cách tâm, rồi dựng điểm | Đồng tâm và bán kính $0$ |

**Thói quen quan trọng:** trước mỗi phép chia, hỏi mẫu số có thể bằng $0$ không; trước mỗi căn, hỏi biểu thức có thể âm không; sau mỗi nghiệm tham số, hỏi nó có thực sự thuộc đối tượng đề bài yêu cầu không.
