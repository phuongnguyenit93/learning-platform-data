# Biến đổi tuyến tính và thay đổi thang đo

Một biến ngẫu nhiên có thể được đổi đơn vị, dịch gốc đo hoặc thay đổi độ lớn bằng cách áp dụng phép biến đổi dạng `Y=aX+b`. Hệ số `a` làm co giãn hoặc đảo chiều giá trị; hằng số `b` dịch toàn bộ giá trị lên hoặc xuống. Đây là phép biến đổi affine của biến ngẫu nhiên, thường được gọi gọn là biến đổi tuyến tính trong thống kê.

Phép biến đổi này xuất hiện khi đổi nhiệt độ từ Celsius sang Fahrenheit, chuyển điểm số sang thang điểm khác, chuẩn hóa dữ liệu hoặc đổi đơn vị đo. Ta cần biết không chỉ các giá trị mới mà cả phân phối xác suất, kỳ vọng, phương sai và độ lệch chuẩn thay đổi thế nào. Bài học thuộc chương **Biến ngẫu nhiên** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, nơi các mô hình xác suất được dùng để mô tả dữ liệu và hệ thống.

## 1. Biến ngẫu nhiên và phép biến đổi affine

Một biến ngẫu nhiên thực `X` là một hàm ánh xạ mỗi kết quả của phép thử ngẫu nhiên vào một số thực. Khi đã có biến ngẫu nhiên `X`, ta có thể tạo biến ngẫu nhiên mới bằng cách biến đổi giá trị của `X`.

Cho hai hằng số thực `a` và `b`. Định nghĩa:

\[
\boxed{Y=aX+b.}
\]

Trong đó:

- `a` là hệ số co giãn (*scale factor*). Nếu `|a|>1`, khoảng cách giữa các giá trị được phóng đại; nếu `0<|a|<1`, khoảng cách bị thu nhỏ.
- Dấu của `a` quyết định chiều: `a>0` giữ thứ tự; `a<0` đảo thứ tự.
- `b` là độ dịch (*shift* hoặc offset), cộng cùng một lượng vào mọi giá trị.

Trong đại số tuyến tính, ánh xạ `x↦ax` là tuyến tính; ánh xạ `x↦ax+b` với `b` khác 0 là affine. Trong thống kê, cụm “biến đổi tuyến tính” thường được dùng cho cả dạng `aX+b`; bài này dùng công thức đầy đủ để tránh nhầm lẫn.

Ví dụ, nếu `X` là nhiệt độ Celsius thì nhiệt độ Fahrenheit được tính bởi:

\[
F=\frac95X+32.
\]

Hệ số `9/5` đổi độ lớn của đơn vị, còn `32` dịch gốc đo. Mỗi giá trị Celsius tương ứng với đúng một giá trị Fahrenheit.

## 2. Ba trường hợp của hệ số a

### Trường hợp `a>0`: co giãn và giữ thứ tự

Nếu `a>0`, hàm `x↦ax+b` tăng. Với hai giá trị `x₁<x₂`:

\[
ax_1+b<ax_2+b.
\]

Thứ tự các giá trị không đổi. Giá trị lớn hơn của `X` vẫn cho giá trị lớn hơn của `Y`.

Ví dụ `Y=2X+3`: các giá trị `1,2,3` được chuyển thành `5,7,9`.

### Trường hợp `a<0`: đảo chiều

Nếu `a<0`, hàm `x↦ax+b` giảm. Với `x₁<x₂`:

\[
ax_1+b>ax_2+b.
\]

Thứ tự bị đảo. Giá trị nhỏ của `X` trở thành giá trị lớn của `Y` và ngược lại.

Ví dụ `Y=10-2X`: các giá trị `1,2,3` được chuyển thành `8,6,4`.

### Trường hợp `a=0`: biến ngẫu nhiên hằng

Nếu `a=0`, thì:

\[
Y=b
\]

với xác suất 1. Biến ngẫu nhiên mới không còn biến thiên; nó luôn nhận giá trị `b`.

Trường hợp này không thể xử lý bằng công thức nghịch đảo `(y-b)/a` vì không thể chia cho 0. Nó cũng không có mật độ xác suất thông thường theo độ dài trên trục số; phân phối của nó là một khối xác suất tập trung tại `b`.

## 3. Biến đổi các giá trị và miền giá trị

Nếu `X` nhận giá trị trong tập `S`, thì `Y=aX+b` nhận giá trị trong ảnh của tập đó qua ánh xạ `x↦ax+b`:

\[
S_Y=\{ax+b:x\in S\}.
\]

Với `a≠0`, mỗi giá trị `x` cho một giá trị `y` khác nhau, nên ánh xạ là một-một và có hàm ngược:

\[
\boxed{x=\frac{y-b}{a}.}
\]

Với `a=0`, mọi giá trị của `X` đều được đưa về một điểm `b`.

Ví dụ, nếu `X` chỉ nhận các giá trị `{0,1,2,3}` và `Y=3X-1`, thì:

\[
S_Y=\{-1,2,5,8\}.
\]

Nếu `Y=5-2X`, miền giá trị trở thành `{5,3,1,-1}`; có thể viết theo thứ tự tăng dần là `{-1,1,3,5}`.

Với miền liên tục `X∈[u,v]`:

- Nếu `a>0`, `Y∈[au+b,av+b]`.
- Nếu `a<0`, `Y∈[av+b,au+b]`.

Có thể viết gọn hai đầu mút là `min(au+b,av+b)` và `max(au+b,av+b)`.

## 4. Phân phối rời rạc sau biến đổi

Giả sử `X` là biến ngẫu nhiên rời rạc có hàm khối xác suất:

\[
p_X(x)=P(X=x).
\]

Đặt `Y=aX+b`.

### Khi `a≠0`

Do ánh xạ một-một, để `Y=y` thì nhất thiết:

\[
X=\frac{y-b}{a}.
\]

Vì vậy:

\[
\boxed{
p_Y(y)=P(Y=y)
=p_X\left(\frac{y-b}{a}\right),
}
\]

trong đó xác suất bằng 0 nếu `(y-b)/a` không thuộc miền giá trị của `X`.

Các khối xác suất giữ nguyên độ lớn; chỉ vị trí của chúng trên trục số thay đổi. Nếu `a<0`, thứ tự các khối bị đảo.

### Khi `a=0`

`Y=b` chắc chắn, nên:

\[
P(Y=b)=1,
\qquad P(Y=y)=0\quad(y\ne b).
\]

### Ví dụ: biến đổi kết quả xúc xắc

Gieo một xúc xắc cân đối và đặt `X` là số chấm xuất hiện. Khi đó:

\[
P(X=x)=\frac16,\qquad x\in\{1,2,3,4,5,6\}.
\]

Đặt `Y=2X+3`. Bảng phân phối mới là:

| `x` | `P(X=x)` | `y=2x+3` | `P(Y=y)` |
|---:|---:|---:|---:|
| 1 | `1/6` | 5 | `1/6` |
| 2 | `1/6` | 7 | `1/6` |
| 3 | `1/6` | 9 | `1/6` |
| 4 | `1/6` | 11 | `1/6` |
| 5 | `1/6` | 13 | `1/6` |
| 6 | `1/6` | 15 | `1/6` |

Các xác suất không đổi vì mỗi kết quả cũ ánh xạ tới đúng một kết quả mới.

## 5. Hàm phân phối tích lũy khi a dương

Hàm phân phối tích lũy (CDF) của `X` được định nghĩa:

\[
F_X(x)=P(X\le x).
\]

Với `Y=aX+b` và `a>0`:

\[
\begin{aligned}
F_Y(y)
&=P(Y\le y)\\
&=P(aX+b\le y)\\
&=P\left(X\le\frac{y-b}{a}\right).
\end{aligned}
\]

Do đó:

\[
\boxed{F_Y(y)=F_X\left(\frac{y-b}{a}\right),\quad a>0.}
\]

Vì `a` dương nên khi chia bất đẳng thức, chiều không đổi. CDF được dịch và co giãn theo cùng phép biến đổi.

## 6. Hàm phân phối tích lũy khi a âm

Khi `a<0`, chia bất đẳng thức cho `a` làm **đảo chiều**:

\[
\begin{aligned}
F_Y(y)
&=P(aX+b\le y)\\
&=P\left(X\ge\frac{y-b}{a}\right).
\end{aligned}
\]

Đặt `t=(y-b)/a`. Với một biến ngẫu nhiên bất kỳ:

\[
P(X\ge t)=1-P(X<t)=1-F_X(t^-),
\]

trong đó:

\[
F_X(t^-)=\lim_{u\uparrow t}F_X(u)=P(X<t)
\]

là giới hạn trái của CDF tại `t`. Vì vậy:

\[
\boxed{
F_Y(y)=1-F_X\left(\left(\frac{y-b}{a}\right)^-\right),
\quad a<0.
}
\]

Phải dùng giới hạn trái để công thức đúng cả với phân phối rời rạc có khối xác suất tại `t`. Nếu `X` liên tục và không có điểm khối tại `t`, ta có thể viết đơn giản:

\[
F_Y(y)=1-F_X\left(\frac{y-b}{a}\right).
\]

### Ví dụ: đảo chiều một xúc xắc

Với `X` là kết quả xúc xắc, đặt `Y=10-2X`. Khi đó `Y` nhận các giá trị `8,6,4,2,0,-2`, mỗi giá trị có xác suất `1/6`.

Tính `P(Y≤5)`:

\[
\begin{aligned}
P(Y\le5)
&=P(10-2X\le5)\\
&=P(X\ge2.5)\\
&=P(X\in\{3,4,5,6\})\\
&=\frac46=\frac23.
\end{aligned}
\]

Kết quả cho thấy không thể giữ nguyên chiều bất đẳng thức khi hệ số nhân âm.

## 7. Mật độ xác suất khi X liên tục

Giả sử `X` là biến ngẫu nhiên liên tục có mật độ `f_X(x)`. Với `Y=aX+b` và `a≠0`, mật độ mới là:

\[
\boxed{
f_Y(y)=\frac1{|a|}
f_X\left(\frac{y-b}{a}\right).
}
\]

Hệ số `1/|a|` là hệ số hiệu chỉnh độ dài. Khi `|a|` lớn, phân phối trải rộng trên trục số nên mật độ giảm; khi `|a|` nhỏ, phân phối bị nén nên mật độ tăng.

### Giải thích bằng CDF và đạo hàm

Nếu `a>0`, từ công thức CDF:

\[
F_Y(y)=F_X\left(\frac{y-b}{a}\right).
\]

Lấy đạo hàm theo `y`:

\[
f_Y(y)=f_X\left(\frac{y-b}{a}\right)\frac1a.
\]

Nếu `a<0`, CDF là `1-F_X((y-b)/a)` trong trường hợp liên tục. Đạo hàm cho:

\[
f_Y(y)=-f_X\left(\frac{y-b}{a}\right)\frac1a
=\frac1{|a|}f_X\left(\frac{y-b}{a}\right).
\]

Hai trường hợp được gộp bằng trị tuyệt đối `|a|`.

### Ví dụ: biến đổi phân phối đều

Giả sử `X~Uniform(0,1)`, nên:

\[
f_X(x)=\begin{cases}
1,&0\le x\le1,\\
0,&\text{ngược lại}.
\end{cases}
\]

Đặt `Y=3X+2`. Miền giá trị chuyển thành `[2,5]`. Với `2≤y≤5`:

\[
f_Y(y)=\frac13f_X\left(\frac{y-2}{3}\right)=\frac13.
\]

Vì vậy `Y~Uniform(2,5)`. Diện tích dưới mật độ vẫn bằng 1:

\[
\int_2^5\frac13\,dy=1.
\]

Hệ số `1/3` bảo toàn tổng xác suất sau khi khoảng hỗ trợ được kéo dài từ độ rộng 1 thành độ rộng 3.

## 8. Trường hợp a bằng 0 và phân phối suy biến

Nếu `Y=b` chắc chắn, CDF là hàm bậc thang:

\[
F_Y(y)=\begin{cases}
0,&y<b,\\
1,&y\ge b.
\end{cases}
\]

Đây là phân phối suy biến tại `b`. Nó có một khối xác suất bằng 1 tại một điểm. Không thể biểu diễn phân phối này bằng một mật độ thông thường `f_Y(y)` theo độ dài sao cho tích phân trên mọi khoảng cho đúng xác suất; có thể mô tả bằng một khối Dirac nếu dùng lý thuyết phân phối tổng quát.

Vì vậy, công thức mật độ có hệ số `1/|a|` chỉ áp dụng khi `a≠0`.

## 9. Kỳ vọng của biến đổi tuyến tính

Nếu `E[X]` tồn tại hữu hạn và `Y=aX+b`, tính tuyến tính của kỳ vọng cho:

\[
\boxed{E[Y]=E[aX+b]=aE[X]+b.}
\]

Hệ số `a` nhân kỳ vọng, còn `b` được cộng trực tiếp.

### Chứng minh với biến rời rạc

Với phân phối rời rạc:

\[
\begin{aligned}
E[Y]
&=\sum_x(ax+b)p_X(x)\\
&=a\sum_xxp_X(x)+b\sum_xp_X(x)\\
&=aE[X]+b,
\end{aligned}
\]

vì tổng các xác suất bằng 1.

### Ví dụ xúc xắc

Với `X` là số chấm của xúc xắc cân đối:

\[
E[X]=\frac{1+2+3+4+5+6}{6}=3.5.
\]

Đặt `Y=2X+3`, ta có:

\[
E[Y]=2(3.5)+3=10.
\]

Điều này cũng bằng trung bình của các giá trị `5,7,9,11,13,15`.

## 10. Phương sai và độ lệch chuẩn

Phương sai đo mức độ phân tán quanh kỳ vọng:

\[
\operatorname{Var}(X)=E[(X-E[X])^2].
\]

Với `Y=aX+b` và `Var(X)` hữu hạn:

\[
\begin{aligned}
\operatorname{Var}(Y)
&=E[(Y-E[Y])^2]\\
&=E[(aX+b-(aE[X]+b))^2]\\
&=E[a^2(X-E[X])^2]\\
&=a^2\operatorname{Var}(X).
\end{aligned}
\]

Do đó:

\[
\boxed{\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X).}
\]

Hằng số `b` không ảnh hưởng phương sai vì dịch toàn bộ phân phối không thay đổi khoảng cách giữa các giá trị và kỳ vọng. Hệ số `a` làm mọi độ lệch nhân với `a`, nên bình phương độ lệch nhân với `a²`.

Độ lệch chuẩn là căn bậc hai không âm của phương sai:

\[
\sigma_X=\sqrt{\operatorname{Var}(X)}.
\]

Vì vậy:

\[
\boxed{\sigma_{aX+b}=|a|\sigma_X.}
\]

Phải dùng `|a|`, không phải `a`, vì độ lệch chuẩn luôn không âm.

### Ví dụ xúc xắc

Phương sai của xúc xắc cân đối là:

\[
\operatorname{Var}(X)=\frac{35}{12}.
\]

Với `Y=2X+3`:

\[
\operatorname{Var}(Y)=4\cdot\frac{35}{12}=\frac{35}{3},
\]

và:

\[
\sigma_Y=2\sqrt{\frac{35}{12}}=\sqrt{\frac{35}{3}}.
\]

Nếu thay `Y` bằng `10-2X`, phương sai vẫn bằng `35/3` và độ lệch chuẩn vẫn bằng `√(35/3)`, dù thứ tự các kết quả đã đảo.

## 11. Moment bậc hai và công thức E[X²]

Một cách tính phương sai thường dùng là:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2.}
\]

Với `Y=aX+b`:

\[
E[Y^2]=E[(aX+b)^2]
=a^2E[X^2]+2abE[X]+b^2.
\]

Kết hợp với `E[Y]=aE[X]+b`, ta thu lại:

\[
\operatorname{Var}(Y)=a^2(E[X^2]-(E[X])^2).
\]

Công thức này hữu ích khi phân phối được cho dưới dạng bảng xác suất và ta đã tính được `E[X]`, `E[X²]`.

## 12. Chuẩn hóa và điểm z

Nếu `X` có kỳ vọng `μ` và độ lệch chuẩn `σ>0`, biến chuẩn hóa được định nghĩa:

\[
\boxed{Z=\frac{X-\mu}{\sigma}.}
\]

Đây là phép biến đổi affine với `a=1/σ` và `b=-μ/σ`. Kỳ vọng và phương sai của `Z` là:

\[
E[Z]=\frac{E[X]-\mu}{\sigma}=0,
\]

\[
\operatorname{Var}(Z)=\frac1{\sigma^2}\operatorname{Var}(X)=1.
\]

Do đó:

\[
\boxed{E[Z]=0,\qquad \operatorname{Var}(Z)=1.}
\]

Giá trị `z` cho biết một quan sát cách kỳ vọng bao nhiêu độ lệch chuẩn:

- `z=0`: quan sát bằng kỳ vọng.
- `z=1`: cao hơn kỳ vọng một độ lệch chuẩn.
- `z=-2`: thấp hơn kỳ vọng hai độ lệch chuẩn.

Chuẩn hóa giúp so sánh dữ liệu có đơn vị hoặc thang đo khác nhau. Tuy nhiên, chuẩn hóa không làm cho phân phối bất kỳ trở thành phân phối chuẩn; nó chỉ đặt lại kỳ vọng về 0 và phương sai về 1.

Nếu `σ=0`, biến ngẫu nhiên đã là hằng gần chắc chắn và không thể chuẩn hóa bằng phép chia cho `σ`.

## 13. Biến đổi phân phối chuẩn

Nếu:

\[
X\sim N(\mu,\sigma^2),\qquad \sigma>0,
\]

thì với `Y=aX+b`:

\[
\boxed{Y\sim N(a\mu+b,a^2\sigma^2).}
\]

Với `a≠0`, biến đổi affine của một biến ngẫu nhiên chuẩn vẫn có phân phối chuẩn. Nếu `a<0`, phân phối bị phản chiếu nhưng vẫn chuẩn; trung bình chuyển sang `aμ+b`, phương sai nhân với `a²`.

Nếu `a=0`, `Y=b` là phân phối suy biến, không phải phân phối chuẩn không suy biến.

### Ví dụ

Giả sử thời gian xử lý một yêu cầu có phân phối:

\[
X\sim N(120,15^2)\text{ mili giây}.
\]

Một hệ thống mới làm thời gian đo được bằng `Y=0.8X+10`. Khi đó:

\[
E[Y]=0.8(120)+10=106,
\]

\[
\operatorname{Var}(Y)=0.8^2(15^2)=144,
\]

nên độ lệch chuẩn là 12 mili giây. Do đó:

\[
Y\sim N(106,12^2).
\]

## 14. Hiệp phương sai và tương quan khi chỉ biến đổi một biến

Khi `X` và `W` có phương sai hữu hạn, hiệp phương sai được định nghĩa:

\[
\operatorname{Cov}(X,W)
=E[(X-E[X])(W-E[W])].
\]

Nếu biến đổi `Y=aX+b`, thì:

\[
\boxed{\operatorname{Cov}(Y,W)=a\operatorname{Cov}(X,W).}
\]

Hằng số `b` không ảnh hưởng hiệp phương sai; hệ số `a` nhân hiệp phương sai.

Nếu cả hai độ lệch chuẩn đều dương, hệ số tương quan Pearson là:

\[
\rho_{X,W}=\frac{\operatorname{Cov}(X,W)}{\sigma_X\sigma_W}.
\]

Với `a≠0`:

\[
\boxed{\rho_{Y,W}=\operatorname{sgn}(a)\rho_{X,W}.}
\]

Vì độ lệch chuẩn của `Y` là `|a|σ_X`, nên:

- Nếu `a>0`, tương quan không đổi.
- Nếu `a<0`, dấu tương quan bị đảo.
- Nếu `a=0`, `Y` có phương sai 0 nên hệ số tương quan với `W` không được định nghĩa.

Nếu biến đổi cả hai biến `Y=aX+b`, `Z=cW+d` với `a,c≠0`, thì:

\[
\rho_{Y,Z}=\operatorname{sgn}(ac)\rho_{X,W}.
\]

Điều này giải thích vì sao thay đổi đơn vị đo dương không làm thay đổi tương quan, còn đảo chiều một thang đo sẽ đảo dấu tương quan.

## 15. Thay đổi đơn vị đo và cách diễn giải

Phép biến đổi `Y=aX+b` thường xuất hiện khi chuyển đơn vị.

### Celsius sang Fahrenheit

\[
F=\frac95C+32.
\]

Nếu nhiệt độ Celsius có kỳ vọng `μ_C` và độ lệch chuẩn `σ_C`, thì:

\[
\mu_F=\frac95\mu_C+32,
\qquad
\sigma_F=\frac95\sigma_C.
\]

Độ lệch chuẩn không cộng 32 vì dịch gốc không làm thay đổi độ phân tán.

### Đổi mét sang centimet

\[
L_{cm}=100L_m.
\]

Kỳ vọng và độ lệch chuẩn đều nhân 100; phương sai nhân `100²=10000`.

### Dịch thời điểm gốc

Nếu `X` là số phút tính từ 8 giờ sáng và `Y=X+120` là số phút tính từ 10 giờ sáng, kỳ vọng tăng 120 nhưng phương sai không đổi. Dịch gốc thời gian không làm thay đổi mức phân tán của thời lượng.

## 16. Xác suất của khoảng sau biến đổi

Để tính xác suất `c<Y≤d`, thay `Y=aX+b` và giải bất đẳng thức theo `X`.

Nếu `a>0`:

\[
c< aX+b\le d
\quad\Longleftrightarrow\quad
\frac{c-b}{a}<X\le\frac{d-b}{a}.
\]

Nếu `a<0`, chiều hai bất đẳng thức đổi:

\[
c< aX+b\le d
\quad\Longleftrightarrow\quad
\frac{d-b}{a}\le X<\frac{c-b}{a}.
\]

Với phân phối liên tục, xác suất tại một điểm bằng 0 nên khác biệt mở/đóng ở hai đầu mút không làm đổi xác suất. Với phân phối rời rạc, phải giữ chính xác dấu `<` và `≤`.

Ví dụ, nếu `Y=10-2X`, xác suất `2<Y≤8` tương đương:

\[
1\le X<4.
\]

Nếu `X` là kết quả xúc xắc cân đối, các giá trị phù hợp là `1,2,3`, nên xác suất bằng `3/6=1/2`.

## 17. Ví dụ tổng hợp từ bảng phân phối

Cho biến ngẫu nhiên rời rạc `X` có phân phối:

| `x` | -1 | 0 | 2 |
|---:|---:|---:|---:|
| `P(X=x)` | 0.2 | 0.5 | 0.3 |

Ta tính kỳ vọng:

\[
E[X]=(-1)(0.2)+0(0.5)+2(0.3)=0.4.
\]

Moment bậc hai:

\[
E[X^2]=1(0.2)+0+4(0.3)=1.4.
\]

Phương sai:

\[
\operatorname{Var}(X)=1.4-0.4^2=1.24.
\]

Đặt `Y=-3X+2`. Các giá trị mới và xác suất là:

| `x` | `P(X=x)` | `y=-3x+2` | `P(Y=y)` |
|---:|---:|---:|---:|
| -1 | 0.2 | 5 | 0.2 |
| 0 | 0.5 | 2 | 0.5 |
| 2 | 0.3 | -4 | 0.3 |

Kỳ vọng mới:

\[
E[Y]=-3(0.4)+2=0.8.
\]

Phương sai mới:

\[
\operatorname{Var}(Y)=(-3)^2(1.24)=11.16.
\]

Độ lệch chuẩn mới:

\[
\sigma_Y=3\sqrt{1.24}.
\]

Xác suất từng giá trị không đổi nhưng thứ tự các giá trị bị đảo do `a=-3`.

## 18. Mã Python minh họa phép biến đổi

Với một bảng phân phối rời rạc, ta có thể tạo bảng mới bằng cách áp dụng `a*x+b` cho từng giá trị và giữ nguyên xác suất nếu `a≠0`:

```python
def affine_transform(distribution, a, b):
    """distribution: dict {value: probability}; supports any real a and b."""
    if a == 0:
        return {b: 1.0}

    transformed = {}
    for x, probability in distribution.items():
        y = a * x + b
        transformed[y] = transformed.get(y, 0.0) + probability
    return transformed

dist_x = {-1: 0.2, 0: 0.5, 2: 0.3}
dist_y = affine_transform(dist_x, a=-3, b=2)

print(dist_y)  # {5: 0.2, 2: 0.5, -4: 0.3}
```

Việc cộng dồn xác suất tại cùng một `y` thể hiện quy tắc chung: nếu nhiều giá trị đầu vào có cùng ảnh, phải cộng xác suất của chúng. Trong phép biến đổi affine này, điều đó chỉ xảy ra khi `a=0`, lúc mọi xác suất được gom về `b`; khi `a≠0`, ánh xạ là một-một.

Ta có thể kiểm tra kỳ vọng và phương sai bằng bảng:

```python
def moments(distribution):
    mean = sum(x * p for x, p in distribution.items())
    second_moment = sum(x * x * p for x, p in distribution.items())
    variance = second_moment - mean * mean
    return mean, variance

mu_x, var_x = moments(dist_x)
mu_y, var_y = moments(dist_y)

assert abs(mu_y - (-3 * mu_x + 2)) < 1e-12
assert abs(var_y - 9 * var_x) < 1e-12
```

Đoạn mã dùng số thực dấu phẩy động nên phép so sánh kết quả sử dụng sai số dung sai. Với tính toán cần chính xác tuyệt đối, có thể dùng phân số hoặc kiểu số thập phân thích hợp.

## 19. Những lỗi thường gặp

**Cộng `b` vào phương sai.** Dịch toàn bộ giá trị không làm thay đổi độ phân tán. Công thức đúng là `Var(aX+b)=a²Var(X)`.

**Nhân phương sai với `a` thay vì `a²`.** Phương sai dựa trên bình phương độ lệch, nên hệ số phải được bình phương.

**Dùng `a` cho độ lệch chuẩn khi `a<0`.** Độ lệch chuẩn luôn không âm; công thức là `|a|σ_X`.

**Quên đảo chiều bất đẳng thức khi `a<0`.** Khi chia một bất đẳng thức cho số âm, phải đổi chiều. Điều này ảnh hưởng trực tiếp đến CDF và xác suất khoảng.

**Bỏ hệ số `1/|a|` trong mật độ.** Mật độ phải thay đổi để tổng xác suất vẫn bằng 1 khi trục số co giãn.

**Dùng công thức mật độ khi `a=0`.** Khi đó biến mới là hằng và phân phối có khối xác suất tại một điểm, không có mật độ thông thường.

**Dùng công thức nghịch đảo khi `a=0`.** Biểu thức `(y-b)/a` không xác định. Phải xét riêng trường hợp biến mới bằng hằng `b`.

**Cho rằng chuẩn hóa tạo ra phân phối chuẩn.** Chuẩn hóa chỉ làm kỳ vọng bằng 0 và phương sai bằng 1; hình dạng phân phối không tự thay đổi thành Gaussian.

**Quên đổi đơn vị cho độ lệch chuẩn.** Độ lệch chuẩn có cùng đơn vị với biến gốc và nhân với `|a|`; phương sai có đơn vị bình phương và nhân với `a²`.

## 20. Quy trình giải bài toán biến đổi tuyến tính

1. **Xác định phép biến đổi:** viết rõ `Y=aX+b`, nêu đơn vị của `X`, `Y`, `a` và `b` nếu có.
2. **Kiểm tra hệ số:** phân loại `a>0`, `a<0` hoặc `a=0`.
3. **Tìm miền giá trị:** biến đổi từng giá trị hoặc hai đầu mút của miền hỗ trợ; đảo thứ tự nếu `a<0`.
4. **Biến đổi phân phối:** với biến rời rạc, ánh xạ từng khối xác suất; với biến liên tục, dùng công thức CDF hoặc hệ số mật độ `1/|a|`.
5. **Tính kỳ vọng:** dùng `E[Y]=aE[X]+b` khi kỳ vọng tồn tại.
6. **Tính phương sai và độ lệch chuẩn:** dùng `Var(Y)=a²Var(X)` và `σ_Y=|a|σ_X`.
7. **Xử lý bất đẳng thức:** nếu `a<0`, đảo chiều khi giải theo `X`.
8. **Kiểm tra kết quả:** tổng xác suất phải bằng 1; phương sai không âm; độ lệch chuẩn không âm; đơn vị phải nhất quán.

## 21. Tự kiểm tra

1. Cho `Y=3X+2`. Nếu `X=4`, giá trị `Y` là bao nhiêu?
2. Nếu `X` có kỳ vọng 5 và `Y=2X-3`, hãy tính `E[Y]`.
3. Nếu `Var(X)=4` và `Y=3X+7`, hãy tính phương sai và độ lệch chuẩn của `Y`.
4. Nếu `Y=8-2X`, thứ tự các giá trị có được giữ nguyên không?
5. Cho `X` nhận các giá trị `{1,2,3}` với xác suất đều nhau. Tìm phân phối của `Y=2X+1`.
6. Nếu `X` liên tục có mật độ `f_X`, viết mật độ của `Y=-4X+5`.
7. Nếu `X~Uniform(0,1)`, xác định phân phối của `Y=3X+2`.
8. Nếu `X~N(10,4)`, xác định phân phối của `Y=-2X+1`.
9. Vì sao `Var(X+100)=Var(X)`?
10. Nếu `Z=(X-μ)/σ` với `σ>0`, hãy tính kỳ vọng và phương sai của `Z`.
11. Với `a<0`, biểu thức `P(aX+b≤y)` chuyển thành bất đẳng thức nào theo `X`?
12. Nếu `a=0`, phân phối của `Y=aX+b` có đặc điểm gì?

**Gợi ý trả lời:**

1. `Y=3·4+2=14`.
2. `E[Y]=2·5-3=7`.
3. `Var(Y)=3²·4=36`; độ lệch chuẩn `σ_Y=6`.
4. Không. Vì hệ số `-2` âm nên thứ tự bị đảo.
5. `Y` nhận `3,5,7`, mỗi giá trị có xác suất `1/3`.
6. `f_Y(y)=1/4·f_X((5-y)/4)`.
7. `Y~Uniform(2,5)` với mật độ `1/3` trên `[2,5]`.
8. `Y~N(-19,16)` vì kỳ vọng là `-2·10+1=-19`, phương sai là `(-2)²·4=16`.
9. Cộng hằng số chỉ dịch mọi giá trị và kỳ vọng cùng một lượng, không thay đổi độ lệch khỏi kỳ vọng.
10. `E[Z]=0`, `Var(Z)=1`.
11. `X≥(y-b)/a`; chiều bất đẳng thức đảo vì chia cho số âm.
12. `Y=b` với xác suất 1, là phân phối suy biến tại `b`.

## Kết luận

Biến đổi `Y=aX+b` thay đổi vị trí và thang đo của biến ngẫu nhiên. Khi `a>0`, thứ tự được giữ; khi `a<0`, thứ tự bị đảo; khi `a=0`, biến mới trở thành hằng. Với `a≠0`, phân phối rời rạc giữ nguyên khối xác suất tại các giá trị được ánh xạ, CDF phải xét chiều của `a`, còn mật độ liên tục nhận hệ số `1/|a|`. Kỳ vọng biến đổi thành `aE[X]+b`, phương sai thành `a²Var(X)` và độ lệch chuẩn thành `|a|σ_X`. Chuẩn hóa là một trường hợp đặc biệt đưa kỳ vọng về 0 và phương sai về 1. Khi giải bài toán, cần kiểm tra dấu của hệ số, điều kiện `a=0`, miền giá trị, chiều bất đẳng thức và đơn vị đo.
