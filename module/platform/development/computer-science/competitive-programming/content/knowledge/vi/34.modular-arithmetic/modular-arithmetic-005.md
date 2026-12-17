# Giải phương trình đồng dư và phương trình Diophantine tuyến tính

## 1. Từ phép chia modulo đến một phương trình nguyên

Hai dạng bài thường gặp trong lập trình thi đấu là:

\[
ax\equiv c\pmod m
\]

và:

\[
ax+by=c,\qquad x,y\in\mathbb Z.
\]

Một dạng hỏi số nguyên theo modulo, dạng kia hỏi các cặp số nguyên. Chúng liên hệ trực tiếp:

\[
ax\equiv c\pmod m
\iff
m\mid(ax-c)
\iff
\exists y\in\mathbb Z:\ ax+my=c.
\]

Vì vậy, bài đồng dư tuyến tính một ẩn có thể giải bằng cùng công cụ với phương trình Diophantine tuyến tính hai ẩn:

- Ước chung lớn nhất.
- Thuật toán Euclid mở rộng.
- Một nghiệm riêng.
- Công thức mô tả mọi nghiệm.
- Giao các điều kiện biên thành một khoảng tham số nguyên.

Ví dụ, muốn giải:

\[
6x\equiv8\pmod{14},
\]

không thể chia hai vế cho 6 bằng một phép chia số nguyên thông thường. Nhưng có thể dùng gcd(6,14) = 2 để xác định nghiệm tồn tại, rồi đưa về một phương trình mà hệ số của x khả nghịch.

Trong các bài phân chia tài nguyên, mua số lượng hai loại vật phẩm hoặc cân bằng hai tổng, phương trình ax+by=c còn có thêm điều kiện x,y không âm hoặc nằm trong khoảng. Tìm một cặp nghiệm bất kỳ chưa đủ; cần khôi phục và giới hạn toàn bộ họ nghiệm.

## 2. Hợp đồng và những đại lượng cần phân biệt

Trong phần toán học:

- a, b, c là số nguyên, có thể âm hoặc bằng 0.
- Modulus m là số nguyên dương.
- gcd(a,b) được hiểu là gcd(|a|,|b|), không âm.
- Mọi biến nghiệm và tham số đều là số nguyên.
- Đoạn giá trị \([L,R]\) lấy cả hai đầu và giả sử L ≤ R.

Với modulo m, một đại diện chuẩn nằm trong:

\[
0\le r<m.
\]

Modulus 0 không hợp lệ. Không thực hiện phép % hoặc phép chia với mẫu số 0.

### 2.1. Ba loại yêu cầu đầu ra

Đề có thể yêu cầu:

1. Một nghiệm nguyên bất kỳ.
2. Mọi lớp nghiệm theo một chu kỳ.
3. Số nghiệm và một nghiệm trong một hình chữ nhật giới hạn.

Các câu hỏi này dùng chung nền tảng nhưng đầu ra khác nhau.

Ví dụ ax+by=c có thể có vô hạn nghiệm nguyên, nhưng chỉ có hai nghiệm trong miền x,y từ 0 đến 10. Ngược lại, tìm được một nghiệm riêng ngoài miền không chứng minh trong miền không có nghiệm.

### 2.2. “Không có nghiệm” ở cấp nào?

Cần phân biệt:

- Phương trình không có nghiệm nguyên ở đâu cả.
- Phương trình có nghiệm nguyên nhưng không có nghiệm trong các biên của đề.
- Phương trình có nghiệm, nhưng phép chia modulo đang thử không hợp lệ.

Một nghịch đảo không tồn tại không có nghĩa mọi phương trình đồng dư với hệ số đó đều vô nghiệm.

Ví dụ 6 không có nghịch đảo modulo 14, nhưng \(6x\equiv8\pmod{14}\) vẫn có nghiệm.

## 3. Điều kiện tồn tại của ax+by=c

Giả sử a, b không đồng thời bằng 0. Đặt:

\[
g=\gcd(|a|,|b|)>0.
\]

Khi đó:

\[
\boxed{
ax+by=c\text{ có nghiệm nguyên}
\iff
g\mid c
}.
\]

### 3.1. Điều kiện cần

Vì g chia hết a và b, với mọi x,y nguyên:

\[
g\mid ax,\qquad g\mid by.
\]

Do đó:

\[
g\mid(ax+by).
\]

Nếu ax+by=c thì g phải chia c.

Ví dụ:

\[
6x+9y=5
\]

không có nghiệm nguyên vì gcd(6,9) = 3 không chia 5.

Đây là bất khả thi của bài toán, không phải do thuật toán chọn sai một nghiệm.

### 3.2. Điều kiện đủ từ Bézout

Định lý Bézout cho tồn tại u,v nguyên sao cho:

\[
au+bv=g.
\]

Nếu \(c=gk\), nhân hai vế với k:

\[
a(uk)+b(vk)=c.
\]

Vậy một nghiệm riêng là:

\[
\boxed{
x_0=u\frac cg,\qquad
y_0=v\frac cg
}.
\]

Thuật toán Euclid mở rộng tìm u,v mà không cần vét cạn x hoặc y.

### 3.3. Dấu của c không làm đổi điều kiện

Điều kiện g | c dùng được cả với c âm và c = 0.

Nếu c = 0, luôn có nghiệm x = y = 0 khi phương trình được xác định. Các nghiệm khác được mô tả bởi họ nghiệm ở mục 5.

Không thay c bằng trị tuyệt đối rồi giữ nguyên nghiệm, vì việc đó đổi dấu vế phải.

## 4. Euclid mở rộng và một nghiệm riêng

### 4.1. Công thức truy hồi trên số không âm

Với A ≥ 0, B ≥ 0 và A,B không đồng thời 0:

- Nếu B = 0:

\[
A\cdot1+0\cdot0=A.
\]

- Nếu B > 0, dùng phép chia:

\[
A=qB+r,\qquad r=A\bmod B.
\]

Giả sử lời gọi con tìm được:

\[
Bx_1+ry_1=g.
\]

Thay r = A-qB:

\[
Bx_1+(A-qB)y_1=g,
\]

\[
Ay_1+B(x_1-qy_1)=g.
\]

Vì vậy:

\[
x=y_1,\qquad y=x_1-qy_1.
\]

### 4.2. Mã Euclid mở rộng

~~~cpp
long long extendedGcd(
    long long a,
    long long b,
    long long& x,
    long long& y
) {
    if (b == 0) {
        x = 1;
        y = 0;
        return a;
    }

    long long x1, y1;
    long long g = extendedGcd(b, a % b, x1, y1);

    x = y1;
    y = x1 - (a / b) * y1;

    return g;
}
~~~

Hàm này nhận a,b không âm. Miền số của chương trình đầy đủ được chặn để các hệ số và phép nhân trung gian vừa long long.

Không chỉ nhìn giá trị gcd nhỏ rồi cho rằng mọi phép nhân trong Euclid mở rộng cũng nhỏ.

### 4.3. Đưa dấu của hệ số về đúng chỗ

Để giải với a,b có thể âm:

1. Gọi Euclid mở rộng với A = |a|, B = |b|.
2. Nhận:

\[
Au+Bv=g.
\]

3. Nếu a < 0, đổi u thành -u.
4. Nếu b < 0, đổi v thành -v.

Sau đó:

\[
au+bv=g.
\]

Cuối cùng nhân cả hai hệ số với c/g.

Không dùng trị tuyệt đối để “làm sạch” a,b rồi quên sửa dấu của nghiệm.

### 4.4. Ví dụ 6x+9y=30

Euclid mở rộng cho:

\[
6(-1)+9(1)=3.
\]

Vì c/g = 10:

\[
x_0=-10,\qquad y_0=10.
\]

Kiểm tra:

\[
6(-10)+9(10)=30.
\]

Nghiệm này có x âm, nhưng vẫn là một nghiệm nguyên hợp lệ để từ đó sinh mọi nghiệm.

Muốn tìm x,y không âm, cần bước giới hạn tham số, không kết luận vô nghiệm chỉ vì nghiệm riêng có dấu âm.

### 4.5. Bảo đảm về trị tuyệt đối

Nếu một kiểu số có dấu chứa giá trị âm nhỏ nhất, trị tuyệt đối của giá trị đó có thể không biểu diễn được trong cùng kiểu.

Chương trình minh họa chặn |a|, |b|, |c| ở \(10^9\), nên phép đổi dấu và lấy trị tuyệt đối không gặp vấn đề này.

Nếu đề cho toàn miền 64 bit, cần thiết kế kiểu và phép trị tuyệt đối cẩn thận hơn, đồng thời xem lại cả phép nhân hệ số với c/g.

## 5. Mọi nghiệm của phương trình Diophantine

Giả sử a,b không đồng thời 0, g | c và đã có một nghiệm riêng \((x_0,y_0)\).

Mọi nghiệm nguyên có dạng:

\[
\boxed{
x=x_0+\frac bg\,t,
}
\]

\[
\boxed{
y=y_0-\frac ag\,t,
\qquad t\in\mathbb Z.
}
\]

Đặt:

\[
d_x=\frac bg,\qquad d_y=-\frac ag.
\]

Khi đó nghiệm là:

\[
(x,y)=(x_0+d_xt,\ y_0+d_yt).
\]

### 5.1. Mọi giá trị t đều sinh nghiệm

Thay vào:

\[
a\left(x_0+\frac bg t\right)
+
b\left(y_0-\frac ag t\right)
=
ax_0+by_0
+
\frac{ab}{g}t-\frac{ab}{g}t
=
c.
\]

Hai phần thay đổi triệt tiêu nhau.

### 5.2. Không bỏ sót nghiệm

Lấy một nghiệm khác \((x,y)\). Trừ phương trình của nghiệm riêng:

\[
a(x-x_0)+b(y-y_0)=0.
\]

Chia g:

\[
\frac ag(x-x_0)
=
-\frac bg(y-y_0).
\]

Hai số a/g và b/g nguyên tố cùng nhau. Khi cả a,b khác 0, suy ra:

\[
\frac bg\mid(x-x_0).
\]

Vậy tồn tại t nguyên sao cho:

\[
x-x_0=\frac bg t.
\]

Thay lại cho công thức của y.

Nếu một hệ số bằng 0, công thức vẫn đúng và được kiểm tra trực tiếp ở mục 6.

### 5.3. Một tham số cho một đường nghiệm

Bộ \((d_x,d_y)\) không phải \((0,0)\). Hai giá trị t khác nhau vì thế cho hai cặp nghiệm khác nhau.

Điều này rất quan trọng khi đếm nghiệm trong một khoảng t: không cần khử trùng các cặp.

Đổi nghiệm riêng hoặc đổi chiều t có thể cho biểu thức khác, nhưng tập nghiệm cuối không đổi.

### 5.4. Tiếp tục ví dụ

Với:

\[
6x+9y=30,\qquad g=3,
\]

nghiệm riêng \((-10,10)\), ta có:

\[
x=-10+3t,
\]

\[
y=10-2t.
\]

Ví dụ:

| t | x | y |
|---:|---:|---:|
| 3 | -1 | 4 |
| 4 | 2 | 2 |
| 5 | 5 | 0 |
| 6 | 8 | -2 |

Tất cả đều thỏa phương trình. Các điều kiện miền nghiệm sẽ quyết định t nào được giữ.

## 6. Những trường hợp hệ số bằng 0

### 6.1. a = 0, b khác 0

Phương trình là:

\[
by=c.
\]

Có nghiệm khi b chia c. Khi đó y = c/b cố định, x tùy ý.

Công thức tổng quát vẫn cho d_y = 0 và d_x = b/|b|, nên t đi qua mọi giá trị x nguyên theo một chiều.

### 6.2. b = 0, a khác 0

Tương tự:

\[
ax=c.
\]

Nếu a chia c, x cố định và y tùy ý.

Trong công thức, d_x = 0, còn d_y = -a/|a|, nên mọi y nguyên vẫn được biểu diễn.

### 6.3. a = b = 0

Không có g dương để chia. Phải tách riêng:

\[
0=c.
\]

- Nếu c khác 0: vô nghiệm.
- Nếu c = 0: mọi cặp \((x,y)\in\mathbb Z^2\) là nghiệm.

Không gọi công thức c/g với gcd(0,0) = 0.

Trong hình chữ nhật \([L_x,R_x]\times[L_y,R_y]\), trường hợp c = 0 có:

\[
\boxed{
(R_x-L_x+1)(R_y-L_y+1)
}
\]

nghiệm, với điều kiện các khoảng hợp lệ và kiểu số đủ chứa tích.

Đây là một miền hai chiều, không phải một đường nghiệm một tham số như trường hợp không suy biến.


## 7. Giới hạn nghiệm trong một hình chữ nhật

Giả sử đã có:

\[
x=x_0+d_xt,\qquad
y=y_0+d_yt.
\]

Cần thêm:

\[
L_x\le x\le R_x,
\]

\[
L_y\le y\le R_y.
\]

Mỗi bất đẳng thức tuyến tính theo t biến thành một khoảng hoặc vô nghiệm.

### 7.1. Hàm giao một bất đẳng thức

Để xử lý thống nhất, có thể dùng phép chia sàn và trần với số âm.

#### Trường hợp d > 0

\[
L\le x_0+dt\le R
\]

suy ra:

\[
\left\lceil\frac{L-x_0}{d}\right\rceil
\le t\le
\left\lfloor\frac{R-x_0}{d}\right\rfloor.
\]

#### Trường hợp d < 0

Chia cho số âm đảo chiều:

\[
\left\lceil\frac{R-x_0}{d}\right\rceil
\le t\le
\left\lfloor\frac{L-x_0}{d}\right\rfloor.
\]

#### Trường hợp d = 0

Cần:

\[
L\le x_0\le R.
\]

Nếu đúng, không giới hạn thêm t; nếu sai, giao rỗng.

Không dùng phép chia nguyên C++ trực tiếp như floor/ceil cho số âm mà không kiểm tra quy tắc. C++ cắt về 0, không phải luôn là floor.

### 7.2. Công thức floorDiv và ceilDiv

Với q khác 0, cần các hàm trả:

\[
\operatorname{floorDiv}(p,q)
=
\left\lfloor\frac pq\right\rfloor,
\]

\[
\operatorname{ceilDiv}(p,q)
=
\left\lceil\frac pq\right\rceil.
\]

Có thể đưa mẫu số về dương:

- Nếu q < 0, đổi p thành -p và q thành -q.
- Với q > 0, viết p = q\cdot t+r theo phép chia C++ rồi điều chỉnh khi r khác 0 và p < 0.

Một cài đặt an toàn cho miền |p|,q ≤ \(10^{18}\) cần tránh tính -p khi p là giá trị âm nhỏ nhất của long long. Chương trình minh họa chặn số nhỏ hơn để có thể đổi dấu an toàn; miền lớn hơn cần kiểu rộng hoặc quy tắc riêng.

Mã ý tưởng:

~~~cpp
long long floorDiv(long long p, long long q) {
    assert(q != 0);

    if (q < 0) {
        p = -p;
        q = -q;
    }

    long long quotient = p / q;
    long long remainder = p % q;

    if (remainder < 0) {
        --quotient;
    }

    return quotient;
}

long long ceilDiv(long long p, long long q) {
    assert(q != 0);
    return -floorDiv(-p, q);
}
~~~

Trong cài đặt thật cần chặn trường hợp -p tràn; không chép nguyên hàm này vào bài có toàn miền long long mà chưa xử lý.

Một cách tránh phủ định ở ceilDiv là dùng quan hệ:

\[
\left\lceil\frac pq\right\rceil
=
-\left\lfloor\frac{-p}{q}\right\rfloor
\]

trên một kiểu rộng hơn hoặc một hàm floor không cần đổi dấu nguy hiểm.

### 7.3. Ví dụ miền không âm

Với:

\[
6x+9y=30,
\]

\[
x=-10+3t,\qquad y=10-2t,
\]

điều kiện x,y ≥ 0:

Từ x:

\[
-10+3t\ge0
\implies t\ge\left\lceil\frac{10}{3}\right\rceil=4.
\]

Từ y:

\[
10-2t\ge0
\implies t\le5.
\]

Vậy:

\[
4\le t\le5.
\]

Hai nghiệm không âm:

\[
(t,x,y)=(4,2,2),\quad(5,5,0).
\]

### 7.4. Số nghiệm trong hình chữ nhật

Sau khi giao mọi điều kiện, có:

\[
T_{\min}\le t\le T_{\max}.
\]

Số nghiệm là:

\[
\boxed{
\max(0,T_{\max}-T_{\min}+1)
}.
\]

Nếu cần lấy nghiệm thứ nhất, dùng t = T_min.

Tích hoặc hiệu khi tính số lượng phải dùng kiểu đủ lớn. T_min, T_max có thể vượt miền ban đầu của x,y dù cặp nghiệm cuối cùng được giới hạn; chọn kiểu cho toàn bộ phép chia và giao khoảng.

### 7.5. Tối ưu một hàm tuyến tính trên nghiệm

Nếu cần tối ưu:

\[
f(x,y)=px+qy,
\]

thay họ nghiệm:

\[
f(t)
=
p(x_0+d_xt)+q(y_0+d_yt)
=
C+Dt.
\]

Trên khoảng t nguyên, f đạt cực trị ở một đầu:

- D > 0: min tại T_min, max tại T_max.
- D < 0: min tại T_max, max tại T_min.
- D = 0: mọi nghiệm có cùng giá trị.

Không cần thử từng t. Cần xác định t còn là số nguyên, vì nghiệm của phương trình nguyên được tham số hóa bằng t nguyên.

## 8. Đồng dư tuyến tính ax ≡ c (mod m)

Ta có tương đương:

\[
ax\equiv c\pmod m
\iff
ax+my=c
\]

với y nguyên.

Đặt:

\[
g=\gcd(|a|,m).
\]

### 8.1. Điều kiện có nghiệm

\[
\boxed{
ax\equiv c\pmod m
\text{ có nghiệm}
\iff
g\mid c
}.
\]

Nếu không chia, trả vô nghiệm.

Ví dụ:

\[
6x\equiv8\pmod{14}
\]

có g = 2, và 2 | 8, nên có nghiệm.

Ngược lại:

\[
6x\equiv7\pmod{14}
\]

vô nghiệm vì 2 không chia 7.

### 8.2. Đưa về nghịch đảo sau khi chia gcd

Nếu g | c, đặt:

\[
a'=\frac ag,\qquad
c'=\frac cg,\qquad
m'=\frac mg.
\]

Khi đó:

\[
a'x\equiv c'\pmod{m'},
\]

và:

\[
\gcd(a',m')=1.
\]

Tìm nghịch đảo u của a' modulo m':

\[
a'u\equiv1\pmod{m'}.
\]

Một nghiệm:

\[
\boxed{
x_0\equiv uc'\pmod{m'}
}.
\]

Tất cả nghiệm theo modulo m ban đầu là:

\[
\boxed{
x=x_0+km',
\qquad k\in\mathbb Z
}.
\]

Có đúng g lớp nghiệm khác nhau modulo m, vì m = g m'.

Không được lấy nghịch đảo của a modulo m trước khi chia g. a có thể không khả nghịch modulo m dù phương trình vẫn có nghiệm.

### 8.3. Ví dụ 6x ≡ 8 (mod 14)

\[
g=2,\qquad
a'=3,\quad c'=4,\quad m'=7.
\]

Nghịch đảo của 3 modulo 7 là 5:

\[
3\cdot5=15\equiv1\pmod7.
\]

Vậy:

\[
x_0\equiv5\cdot4=20\equiv6\pmod7.
\]

Các nghiệm modulo 14:

\[
x=6+7k.
\]

Trong một hệ đầy đủ modulo 14, có hai đại diện:

\[
x\equiv6,\quad13\pmod{14}.
\]

Kiểm tra:

\[
6\cdot6=36\equiv8\pmod{14},
\]

\[
6\cdot13=78\equiv8\pmod{14}.
\]

### 8.4. Trường hợp modulus 1

Mọi số nguyên đều đồng dư 0 modulo 1. Phương trình:

\[
ax\equiv c\pmod1
\]

luôn đúng, vì cả hai vế có phần dư 0.

Công thức chia đưa m' = 1 và nghịch đảo modulo 1 không có ý nghĩa theo cách thông thường. Tách m = 1 trả kết quả theo hợp đồng:

- Nếu chỉ cần một lớp modulo 1, chọn x = 0.
- Nếu đếm x trong đoạn, mọi x trong đoạn đều thỏa.

Không gọi hàm nghịch đảo với modulus 1 rồi coi kết quả là một nghịch đảo duy nhất.

### 8.5. Mọi nghiệm trong một đoạn x

Với:

\[
x=x_0+m'k,
\]

giao điều kiện:

\[
L\le x\le R
\]

bằng:

\[
\left\lceil\frac{L-x_0}{m'}\right\rceil
\le k\le
\left\lfloor\frac{R-x_0}{m'}\right\rfloor.
\]

Số đại diện trong đoạn là độ dài khoảng k sau khi giao.

Nếu đề yêu cầu liệt kê các nghiệm modulo m, chỉ cần lấy k trong một hệ đại diện, chẳng hạn k = 0,...,g-1 rồi chuẩn hóa x theo m. Với một đoạn lớn, dùng công thức đếm thay vì lặp mọi số nguyên.

## 9. Liên hệ nghịch đảo modulo và Euclid mở rộng

Khi gcd(a,m) = 1, Euclid mở rộng cho:

\[
au+mv=1.
\]

Lấy modulo m:

\[
au\equiv1\pmod m.
\]

Vậy:

\[
a^{-1}\equiv u\pmod m.
\]

Nếu gcd khác 1, hệ số u không phải nghịch đảo modulo m. Đừng lấy hệ số Bézout bất kỳ rồi nhân c' trước khi kiểm điều kiện.

### 9.1. Chuẩn hóa nghịch đảo

u có thể âm. Chuẩn hóa:

\[
u\leftarrow((u\bmod m)+m)\bmod m.
\]

Trong C++:

~~~cpp
long long inverse = normalize(coefficient, mod);
~~~

sau đó nhân với c' và chuẩn hóa kết quả.

### 9.2. Số mũ âm và phương trình đồng dư

Muốn xử lý \(a^{-k}\) modulo m:

1. Kiểm tra gcd(a,m)=1.
2. Tìm inverse.
3. Tính inverse^k bằng lũy thừa nhanh.

Không áp nghịch đảo khi gcd không phải 1. Đồng thời, nếu bài chỉ hỏi ax ≡ c, không cần biến nó thành số mũ âm hay chia modulo không có điều kiện.


## 10. Chia gcd có thể đưa modulus về 1

Ngay cả khi modulus m ban đầu lớn hơn 1, modulus rút gọn:

\[
m'=\frac mg
\]

vẫn có thể bằng 1.

Ví dụ:

\[
0x\equiv12\pmod6.
\]

Mọi x nguyên đều thỏa. Có:

\[
g=\gcd(0,6)=6,\qquad m'=1.
\]

Một ví dụ khác:

\[
6x\equiv12\pmod6.
\]

Cũng có g = 6 và m' = 1.

Sau khi xác nhận g | c:

- Nếu m' = 1, mọi x nguyên là nghiệm; biểu diễn bằng x0 = 0, chu kỳ 1.
- Nếu m' > 1, mới cần nghịch đảo modulo m' như cách trình bày ở mục 8.

Nhánh này bao gồm modulus ban đầu m = 1, nhưng không chỉ có trường hợp đó.

### 10.1. Dùng trực tiếp hệ số Bézout để lấy nghiệm đồng dư

Có thể gọi Euclid mở rộng một lần cho |a| và m, rồi sửa dấu hệ số của a:

\[
au+mv=g.
\]

Nếu g | c:

\[
a\left(u\frac cg\right)
+
m\left(v\frac cg\right)=c.
\]

Do đó:

\[
x_0=
\operatorname{normalize}
\left(
u\frac cg,\ \frac mg
\right)
\]

là một đại diện theo chu kỳ m/g.

Cách này không cần một lời gọi Euclid thứ hai để tính nghịch đảo sau rút gọn. Nếu chu kỳ bằng 1, chuẩn hóa trả 0; không cần gọi đó là một phép lấy nghịch đảo modulo 1.

### 10.2. Vì sao có đúng g nghiệm modulo m?

Giả sử x0 nằm trong [0,m') và m = gm'. Các số:

\[
x_0,\ x_0+m',\ldots,x_0+(g-1)m'
\]

đều nằm trong [0,m), đều thỏa phương trình và đôi một khác nhau.

Mọi nghiệm nguyên có dạng x0+m't, nên khi lấy modulo m, t chỉ còn cần xét modulo g. Không có lớp nghiệm nào khác.

Có thể trả g và công thức sinh mà không liệt kê toàn bộ g số. Nếu m lớn và a chia hết cho m, g có thể bằng m; việc liệt kê có chi phí ít nhất O(g).

## 11. Chương trình C++17: đếm nghiệm trong các biên

### 11.1. Đề bài minh họa

Có Q truy vấn thuộc hai dạng:

~~~text
DIO a b c Lx Rx Ly Ry
CONG a c m L R
~~~

DIO yêu cầu đếm các cặp số nguyên thỏa:

\[
ax+by=c,
\]

\[
L_x\le x\le R_x,\qquad L_y\le y\le R_y.
\]

CONG yêu cầu đếm các số nguyên x thỏa:

\[
ax\equiv c\pmod m,
\]

\[
L\le x\le R.
\]

Giới hạn:

\[
|a|,|b|,|c|\le10^9,
\]

mọi đầu biên có trị tuyệt đối không vượt \(10^9\), các khoảng có đầu trái không lớn hơn đầu phải, và:

\[
1\le m\le10^9,\qquad0\le Q\le100\,000.
\]

Đầu ra mỗi truy vấn:

- DIO không có nghiệm trong miền: `0`.
- DIO có nghiệm: `count x y`, trong đó (x,y) là một cặp hợp lệ.
- CONG không có nghiệm trong đoạn: `0`.
- CONG có nghiệm: `count x`, trong đó x là nghiệm nhỏ nhất trong đoạn.

DIO không bắt buộc trả nghiệm có x nhỏ nhất; chỉ cần một nghiệm trong hình chữ nhật.

### 11.2. Lựa chọn kiểu số

Chương trình dùng phần mở rộng `__int128` của môi trường GNU C++ cho:

- Hệ số Euclid và phép nhân c/g.
- Tử số của phép chia sàn/trần.
- Tham số t và phép khôi phục nghiệm.
- Số lượng nghiệm và phép tính kích thước hình chữ nhật.

Đây không phải kiểu được mọi trình biên dịch C++17 bảo đảm. Chọn môi trường GNU C++17 hỗ trợ nó, hoặc thay bằng kiểu số rộng/thư viện phù hợp khi môi trường khác yêu cầu.

Dữ liệu đầu vào trong giới hạn được đọc bằng long long rồi chuyển sang Wide. Việc chuyển trước các phép tính tránh để một tích bị tràn trong kiểu nhỏ rồi mới gán.

Với các cận của đề minh họa, số trung gian còn cách xa miền 128 bit. Code không tuyên bố hỗ trợ các đầu vào tùy ý dài hoặc toàn miền 128 bit.

### 11.3. Mã nguồn

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <string>

using namespace std;

using Wide = __int128;

Wide absolute(Wide value) {
    return value < 0 ? -value : value;
}

Wide normalize(Wide value, Wide mod) {
    assert(mod > 0);

    value %= mod;

    if (value < 0) {
        value += mod;
    }

    return value;
}

// a, b >= 0 và không đồng thời bằng 0.
Wide extendedGcd(Wide a, Wide b, Wide& x, Wide& y) {
    if (b == 0) {
        x = 1;
        y = 0;
        return a;
    }

    Wide x1, y1;
    Wide g = extendedGcd(b, a % b, x1, y1);

    x = y1;
    y = x1 - (a / b) * y1;

    return g;
}

Wide floorDiv(Wide numerator, Wide denominator) {
    assert(denominator != 0);

    Wide quotient = numerator / denominator;
    Wide remainder = numerator % denominator;

    if (
        remainder != 0
        && ((remainder < 0) != (denominator < 0))
    ) {
        --quotient;
    }

    return quotient;
}

Wide ceilDiv(Wide numerator, Wide denominator) {
    assert(denominator != 0);

    Wide quotient = numerator / denominator;
    Wide remainder = numerator % denominator;

    if (
        remainder != 0
        && ((remainder < 0) == (denominator < 0))
    ) {
        ++quotient;
    }

    return quotient;
}

void printWide(Wide value) {
    if (value == 0) {
        cout << '0';
        return;
    }

    if (value < 0) {
        cout << '-';
        value = -value;
    }

    string digits;

    while (value > 0) {
        int digit = static_cast<int>(value % 10);
        digits.push_back(static_cast<char>('0' + digit));
        value /= 10;
    }

    reverse(digits.begin(), digits.end());
    cout << digits;
}

bool restrictParameter(
    Wide origin,
    Wide step,
    Wide lower,
    Wide upper,
    Wide& parameterLower,
    Wide& parameterUpper
) {
    if (step == 0) {
        return lower <= origin && origin <= upper;
    }

    Wide candidateLower;
    Wide candidateUpper;

    if (step > 0) {
        candidateLower = ceilDiv(lower - origin, step);
        candidateUpper = floorDiv(upper - origin, step);
    } else {
        candidateLower = ceilDiv(upper - origin, step);
        candidateUpper = floorDiv(lower - origin, step);
    }

    parameterLower = max(parameterLower, candidateLower);
    parameterUpper = min(parameterUpper, candidateUpper);

    return parameterLower <= parameterUpper;
}

void solveDiophantine(
    Wide a, Wide b, Wide c,
    Wide lowerX, Wide upperX,
    Wide lowerY, Wide upperY
) {
    if (a == 0 && b == 0) {
        if (c != 0) {
            cout << "0\n";
            return;
        }

        Wide count =
            (upperX - lowerX + 1)
            * (upperY - lowerY + 1);

        printWide(count);
        cout << ' ';
        printWide(lowerX);
        cout << ' ';
        printWide(lowerY);
        cout << '\n';
        return;
    }

    Wide u, v;
    Wide g = extendedGcd(absolute(a), absolute(b), u, v);

    if (c % g != 0) {
        cout << "0\n";
        return;
    }

    if (a < 0) {
        u = -u;
    }

    if (b < 0) {
        v = -v;
    }

    Wide scale = c / g;
    Wide originX = u * scale;
    Wide originY = v * scale;
    Wide stepX = b / g;
    Wide stepY = -a / g;

    // Cận kỹ thuật vượt mọi tham số cần thiết trong đề minh họa.
    const Wide LIMIT = Wide(1) << 100;
    Wide parameterLower = -LIMIT;
    Wide parameterUpper = LIMIT;

    bool possible = restrictParameter(
        originX, stepX, lowerX, upperX,
        parameterLower, parameterUpper
    );

    if (possible) {
        possible = restrictParameter(
            originY, stepY, lowerY, upperY,
            parameterLower, parameterUpper
        );
    }

    if (!possible) {
        cout << "0\n";
        return;
    }

    Wide count = parameterUpper - parameterLower + 1;
    Wide chosen = parameterLower;
    Wide x = originX + stepX * chosen;
    Wide y = originY + stepY * chosen;

    printWide(count);
    cout << ' ';
    printWide(x);
    cout << ' ';
    printWide(y);
    cout << '\n';
}

void solveCongruence(
    Wide a, Wide c, Wide mod,
    Wide lower, Wide upper
) {
    Wide u, v;
    Wide g = extendedGcd(absolute(a), mod, u, v);

    if (c % g != 0) {
        cout << "0\n";
        return;
    }

    if (a < 0) {
        u = -u;
    }

    Wide period = mod / g;
    Wide residue = normalize(u * (c / g), period);

    Wide firstParameter = ceilDiv(lower - residue, period);
    Wide lastParameter = floorDiv(upper - residue, period);

    if (firstParameter > lastParameter) {
        cout << "0\n";
        return;
    }

    Wide count = lastParameter - firstParameter + 1;
    Wide smallest = residue + period * firstParameter;

    printWide(count);
    cout << ' ';
    printWide(smallest);
    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;

    if (!(cin >> queryCount)) {
        return 0;
    }

    for (int query = 0; query < queryCount; ++query) {
        string operation;
        cin >> operation;

        if (operation == "DIO") {
            long long a, b, c;
            long long lowerX, upperX, lowerY, upperY;

            cin >> a >> b >> c
                >> lowerX >> upperX
                >> lowerY >> upperY;

            solveDiophantine(
                Wide(a), Wide(b), Wide(c),
                Wide(lowerX), Wide(upperX),
                Wide(lowerY), Wide(upperY)
            );
        } else if (operation == "CONG") {
            long long a, c, mod, lower, upper;
            cin >> a >> c >> mod >> lower >> upper;

            solveCongruence(
                Wide(a), Wide(c), Wide(mod),
                Wide(lower), Wide(upper)
            );
        }
    }

    return 0;
}
~~~

### 11.4. Vì sao phép chia sàn/trần trong mã không cần đổi dấu?

C++ cho:

\[
p=q\cdot(p/q)+(p\bmod q)
\]

với phép chia nguyên cắt về 0. Nếu phần dư khác 0:

- Khi p/q thật âm, cắt về 0 lớn hơn floor một đơn vị.
- Khi p/q thật dương, cắt về 0 nhỏ hơn ceil một đơn vị.

Dấu của phần dư theo dấu tử số. So dấu remainder với denominator cho biết thương thật dương hay âm, nên có thể điều chỉnh mà không phủ định tử số hoặc mẫu số.

Miền dữ liệu của chương trình cũng tránh trường hợp đặc biệt “số âm nhỏ nhất chia -1”, vốn có thương không biểu diễn được trong cùng kiểu.

Ví dụ:

| Phân số | Chia cắt về 0 | floor | ceil |
|---|---:|---:|---:|
| 7/3 | 2 | 2 | 3 |
| -7/3 | -2 | -3 | -2 |
| 7/(-3) | -2 | -3 | -2 |
| -7/(-3) | 2 | 2 | 3 |
| -6/3 | -2 | -2 | -2 |

### 11.5. Cận LIMIT không phải một vô cùng toán học

Trong nhánh không suy biến, ít nhất một step khác 0. Điều kiện biên trên tọa độ đó sẽ chặn cả hai phía của t.

Với hệ số không quá \(10^9\), hệ số Bézout có thể chọn ở cỡ các hệ số đã chia gcd; sau nhân c/g, các tọa độ nghiệm riêng có cỡ không quá \(10^{18}\), với các trường hợp hệ số 0 được xử lý đúng.

Vì một bước khác 0 có trị tuyệt đối ít nhất 1, biên tham số cần thiết chỉ ở cỡ \(10^{18}+10^9\). LIMIT = \(2^{100}\) lớn hơn nhiều cận đó và vẫn nằm an toàn trong kiểu Wide.

Không dùng một số “rất lớn” cố định mà không đối chiếu ràng buộc. Nếu mở rộng đầu vào, phải chứng minh lại cận hoặc biểu diễn giao khoảng không cần một sentinel hữu hạn.

### 11.6. Ví dụ đầu vào

~~~text
8
DIO 6 9 30 0 10 0 10
DIO 6 9 5 -10 10 -10 10
DIO 0 5 10 -2 2 0 4
DIO 0 0 0 -1 1 2 3
CONG 6 8 14 0 30
CONG 6 7 14 0 30
CONG 0 12 6 -2 2
CONG 9 5 1 -3 3
~~~

Đầu ra phù hợp với mã:

~~~text
2 2 2
0
5 -2 2
6 -1 2
4 6
0
5 -2
7 -3
~~~

Giải thích:

- DIO đầu có (2,2), (5,0).
- Phương trình 6x+9y=5 vô nghiệm nguyên.
- Với 5y=10, y=2, có năm giá trị x từ -2 tới 2.
- 0x+0y=0 đúng với mọi điểm trong hình chữ nhật 3×2.
- Đồng dư đầu có x=6,13,20,27 trong [0,30].
- 6x ≡ 7 modulo 14 vô nghiệm.
- 0x ≡ 12 modulo 6 đúng với mọi x trong [-2,2].
- Mọi x trong [-3,3] thỏa bất kỳ đồng dư modulo 1.

### 11.7. Một nghiệm riêng đúng nhưng không có nghiệm trong miền

Đầu vào:

~~~text
1
DIO 2 4 6 0 0 0 0
~~~

Đầu ra:

~~~text
0
~~~

gcd(2,4) = 2 chia 6, nên phương trình có nghiệm nguyên. Nhưng miền chỉ cho điểm (0,0), không thỏa vế phải 6.

Chương trình phải qua bước giao biên, không trả “có nghiệm” chỉ từ phép kiểm gcd.

## 12. Phân tích chi phí

Euclid mở rộng có số bước logarit theo độ lớn hệ số, không phụ thuộc kích thước miền x,y.

Mỗi truy vấn chỉ thêm:

- Một số phép chia sàn/trần.
- Giao hai khoảng.
- Vài phép nhân để khôi phục.
- Xuất một số lượng hằng định giá trị.

Với cận \(10^9\) của đề minh họa, có thể xem chi phí các phép toán Wide là hằng số.

Nếu B là cận độ lớn các hệ số, thời gian số học của một truy vấn là:

\[
O(1+\log(B+1)).
\]

Bộ nhớ phụ của Euclid đệ quy là:

\[
O(1+\log(B+1)).
\]

Không duyệt theo độ rộng miền và không liệt kê toàn bộ nghiệm.

Nếu đầu ra yêu cầu in mọi nghiệm, phải cộng số nghiệm được in vào thời gian. Một biểu thức tham số ngắn có thể mô tả hàng tỷ cặp; nó không làm việc in hàng tỷ dòng trở thành logarit.


## 13. Mô hình số lượng nguyên và chi phí

Một bài toán mua hai loại vật phẩm có thể cho:

- Loại A có giá a đơn vị.
- Loại B có giá b đơn vị.
- Cần chi đúng c đơn vị.

Nếu x,y là số lượng:

\[
ax+by=c,
\qquad x,y\ge0.
\]

Điều kiện số nguyên không âm là phần của mô hình. Không lấy nghiệm hữu tỉ rồi làm tròn, vì làm tròn thường phá đẳng thức tổng.

### 13.1. Hai loại có giá 6 và 9, tổng đúng 30

Ta đã có:

\[
x=-10+3t,\qquad y=10-2t.
\]

Không âm cho t ∈ [4,5], nên chỉ có:

\[
(x,y)=(2,2),\quad(5,0).
\]

Nếu mỗi loại có giới hạn kho:

\[
0\le x\le X_{\max},
\qquad
0\le y\le Y_{\max},
\]

giao thêm các cận vào cùng khoảng t. Không cần dựng một thuật toán khác.

Ví dụ \(X_{\max}=4,Y_{\max}=3\), chỉ giữ (2,2).

### 13.2. Tối thiểu tổng số vật phẩm

Mục tiêu:

\[
x+y
=
(-10+3t)+(10-2t)
=
t.
\]

Trên t ∈ [4,5], nhỏ nhất tại t=4:

\[
x+y=4.
\]

Đáp án là hai vật loại A và hai vật loại B.

Không chọn “nhiều loại có giá cao hơn trước” như một quy tắc tham lam chưa chứng minh. Tính tuyến tính theo t cho một chứng minh cụ thể.

### 13.3. Tối thiểu chi phí phụ

Giả sử khi đã thỏa tổng 30, một chi phí khác là:

\[
4x+7y.
\]

Thay họ nghiệm:

\[
4(-10+3t)+7(10-2t)
=
30-2t.
\]

Chi phí giảm khi t tăng, nên chọn t=5:

\[
(x,y)=(5,0),
\qquad \text{chi phí}=20.
\]

Mục tiêu khác nhau có thể chọn hai nghiệm khác nhau trên cùng đường nghiệm.

Các hệ số chi phí cũng cần kiểu đủ rộng khi nhân với x,y và cộng. Nghiệm vừa int không có nghĩa chi phí tổng vừa int.

### 13.4. Khi miền chỉ có điều kiện không âm

Nếu a,b đều dương và c ≥ 0, mọi nghiệm không âm còn có cận tự nhiên:

\[
x\le\left\lfloor\frac ca\right\rfloor,
\qquad
y\le\left\lfloor\frac cb\right\rfloor.
\]

Có thể dùng các cận này để đưa về hình chữ nhật.

Nhưng nếu hệ số có dấu khác nhau, miền không âm có thể chứa vô hạn nghiệm.

Ví dụ:

\[
x-y=0,\qquad x,y\ge0
\]

có mọi cặp (t,t) với t ≥ 0.

Không áp cận c/a từ trường hợp hệ số dương sang hệ số âm hoặc bằng 0. Nếu đề chỉ cho các bất đẳng thức một phía, khoảng t có thể vô hạn; khi tối ưu cần xét mục tiêu có bị không chặn hay không.

### 13.5. Có thêm tổng số vật phẩm

Nếu đề còn cho:

\[
x+y=N,
\]

thay y=N-x vào phương trình:

\[
(a-b)x=c-bN.
\]

Đây là một phương trình một ẩn:

- Nếu a=b, cần c=bN; khi đúng, phương trình tổng tiền không thêm ràng buộc.
- Nếu a khác b, cần (a-b) chia c-bN.
- Sau khi tìm x, lấy y=N-x và kiểm miền.

Sử dụng ràng buộc đặc biệt có thể đơn giản hơn áp dụng toàn bộ công thức tổng quát. Tuy vậy, phép nhân bN cũng phải được tính bằng kiểu đủ lớn.

## 14. Rút gọn và khử hệ số trong đồng dư

Trong số nguyên, từ:

\[
dx=dy
\]

với d khác 0, có thể suy x=y.

Trong modulo m, từ:

\[
dx\equiv dy\pmod m
\]

không luôn suy:

\[
x\equiv y\pmod m.
\]

Đặt g = gcd(|d|,m). Điều đúng là:

\[
\boxed{
dx\equiv dy\pmod m
\iff
x\equiv y\pmod{m/g}
}.
\]

### 14.1. Ví dụ khử 2 modulo 6

\[
2x\equiv2\pmod6
\]

tương đương:

\[
x\equiv1\pmod3.
\]

Modulo 6 có hai lớp:

\[
x\equiv1,\quad4\pmod6.
\]

Nếu chia hai vế cho 2 rồi giữ nguyên modulus 6, chỉ giữ x ≡ 1 modulo 6 và bỏ mất lớp 4.

Khi gcd(d,m)=1, m/g = m, lúc đó mới khử d mà giữ nguyên modulus được.

### 14.2. Chia đồng thời hệ số và modulus

Nếu g chia a,c,m:

\[
ax\equiv c\pmod m
\iff
\frac ag x\equiv\frac cg\pmod{m/g}.
\]

Lý do là tồn tại y:

\[
ax-c=my.
\]

Chia toàn bộ đẳng thức cho g cho chính xác quan hệ rút gọn.

Không chỉ chia a và c, để nguyên m, vì đó không còn là một phép biến đổi tương đương nói chung.

### 14.3. Số lượng nghiệm sau rút gọn

Sau chia gcd lớn nhất, phương trình theo modulo m' có đúng một lớp nghiệm. Khi nhìn lại modulo m=gm', lớp đó tách thành g đại diện.

Một lời giải chỉ trả x0 vẫn có thể đúng nếu đề hỏi **một** nghiệm. Nó chưa đáp ứng đề yêu cầu:

- Liệt kê mọi nghiệm modulo m.
- Đếm nghiệm trên [0,m).
- Tìm số nhỏ nhất trong một khoảng khác.
- Ghép với điều kiện khác có thể chọn một đại diện còn lại.

Định dạng đầu ra quyết định phải giữ chu kỳ và số lớp, không chỉ một giá trị.

## 15. Ghép hai điều kiện đồng dư bằng một phương trình tuyến tính

Giả sử cần:

\[
x\equiv r_1\pmod{m_1},
\]

\[
x\equiv r_2\pmod{m_2},
\]

với m1,m2 dương.

Viết nghiệm của điều kiện đầu:

\[
x=r_1+m_1t.
\]

Thay vào điều kiện thứ hai:

\[
\boxed{
m_1t\equiv r_2-r_1\pmod{m_2}
}.
\]

Đó là đúng dạng đồng dư tuyến tính đã học.

### 15.1. Điều kiện tương thích

Đặt:

\[
g=\gcd(m_1,m_2).
\]

Có thể ghép khi và chỉ khi:

\[
g\mid(r_2-r_1).
\]

Không cần m1,m2 nguyên tố cùng nhau để hệ có nghiệm. Khi không nguyên tố cùng nhau, chỉ cần các số dư tương thích theo gcd.

### 15.2. Chu kỳ của hệ ghép

Nếu t có một nghiệm:

\[
t=t_0+\frac{m_2}{g}k,
\]

thì:

\[
x=r_1+m_1t_0
+
\frac{m_1m_2}{g}k.
\]

Chu kỳ mới là:

\[
\boxed{
\operatorname{lcm}(m_1,m_2)
=
\frac{m_1}{g}m_2
}.
\]

Chuẩn hóa nghiệm riêng x0 theo chu kỳ đó để có một đại diện chuẩn.

Chia trước khi nhân giúp giảm số trung gian, nhưng tích cuối vẫn có thể vượt kiểu. Nếu liên tục ghép nhiều modulus, lcm có thể tăng rất nhanh dù mỗi modulus ban đầu nhỏ.

### 15.3. Ví dụ hai lịch tương thích

Cần:

\[
x\equiv2\pmod6,
\]

\[
x\equiv5\pmod9.
\]

Thay x=2+6t:

\[
6t\equiv3\pmod9.
\]

Chia g=3:

\[
2t\equiv1\pmod3.
\]

Suy ra:

\[
t\equiv2\pmod3.
\]

Chọn t0=2:

\[
x_0=2+6\cdot2=14.
\]

Chu kỳ:

\[
\operatorname{lcm}(6,9)=18.
\]

Mọi nghiệm:

\[
x=14+18k.
\]

Trong đoạn [0,50], có 14,32,50.

### 15.4. Ví dụ không tương thích

Cần:

\[
x\equiv2\pmod6,
\qquad
x\equiv4\pmod9.
\]

Hiệu số dư là 2, nhưng gcd(6,9)=3 không chia 2. Hệ vô nghiệm.

Không cần chạy mô phỏng thời gian tới một ngưỡng rồi kết luận. Phép kiểm gcd chứng minh không có thời điểm nguyên nào thỏa, dù tìm xa tới đâu.

### 15.5. Hệ số x không phải 1 ở các điều kiện ban đầu

Nếu mỗi điều kiện có dạng:

\[
a_ix\equiv c_i\pmod{m_i},
\]

trước hết giải từng đồng dư:

- Nếu một điều kiện vô nghiệm, cả hệ vô nghiệm.
- Nếu có nghiệm, viết:

\[
x\equiv r_i\pmod{m_i/\gcd(a_i,m_i)}.
\]

- Ghép các điều kiện đã rút gọn theo cách trên.

Một điều kiện có chu kỳ rút gọn bằng 1 không giới hạn thêm x.

Đây là phép nối tự nhiên từ đồng dư tuyến tính sang hệ đồng dư. Không dùng công thức ghép cho modulus đôi một nguyên tố cùng nhau nếu bài không bảo đảm giả thiết đó.

## 16. Từ mô tả bài toán tới phương trình

### 16.1. Chuyển đơn vị trước khi giải

Nếu một loại có giá theo đồng và loại khác theo nghìn đồng, cần đổi về cùng đơn vị trước khi viết a,b,c.

Ví dụ 6 nghìn và 9 nghìn, tổng 30 nghìn có thể viết 6x+9y=30. Nếu tổng 30 500 đồng, không được làm tròn thành 30 nghìn rồi giải.

Khi dữ liệu là số thập phân hữu hạn có số chữ số cố định, có thể nhân cùng một hệ số để biểu diễn chính xác bằng số nguyên, nếu đề cho phép và kiểu số đủ.

Không dùng sai số số thực để kiểm “chia hết” trong một bài nghiệm nguyên.

### 16.2. Chỉ số và biến đếm phải đúng miền

Một biến biểu diễn số lượng thường cần không âm. Một biến biểu diễn độ lệch có thể âm.

Ví dụ:

\[
ax-by=c
\]

với x,y là hai số lượng không âm vẫn là một phương trình có hệ số b âm khi đưa về ax+(-b)y=c.

Không đổi dấu biến mà quên đổi miền của nó. Nếu đặt z=-y, điều kiện y≥0 trở thành z≤0.

### 16.3. Bước thời gian và vị trí

Nếu vị trí sau x bước là:

\[
p_0+vx
\]

và cần đồng vị trí với q modulo m:

\[
p_0+vx\equiv q\pmod m,
\]

thì:

\[
vx\equiv q-p_0\pmod m.
\]

Nếu x là thời gian, thường cần x≥0 hoặc x trong một khoảng. Một đại diện chuẩn x0 theo chu kỳ là nghiệm không âm nhỏ nhất của toàn lớp, nhưng nếu cần thời điểm sau L thì phải lấy đại diện nhỏ nhất không nhỏ hơn L bằng ceilDiv.

Không coi mọi nghiệm nguyên âm là thời điểm hợp lệ chỉ vì đồng dư đúng.

### 16.4. Xác minh nghiệm trong đơn vị gốc

Sau khi tìm (x,y):

- Kiểm lại đẳng thức nguyên ban đầu.
- Kiểm dấu và các giới hạn lượng.
- Nếu có biến đổi đơn vị hoặc thay biến, đổi về đúng đối tượng đầu ra.
- Kiểm mục tiêu tối ưu nếu có.

Một nghiệm của phương trình đã biến đổi chỉ là đáp án của đề khi mọi phép biến đổi và miền biến đều tương đương.


## 17. Những lỗi thường gặp

### 17.1. Chia c cho a rồi coi đó là nghiệm

Từ ax+by=c không thể suy x=c/a khi y chưa biết.

Từ ax ≡ c modulo m cũng không thể suy x=c/a bằng phép chia nguyên. Phép chia modulo cần một nghịch đảo khi tồn tại, hoặc phải chia gcd cả hệ số, vế phải và modulus.

Một thương bị cắt về 0 không mô tả điều kiện chia hết của phương trình.

### 17.2. Chỉ kiểm tra gcd mà không giao biên

g | c chứng minh có một nghiệm nguyên, không chứng minh có nghiệm x,y không âm hoặc trong kho cho phép.

Phải đưa họ nghiệm vào đúng miền. Ví dụ 2x+4y=6 có nghiệm, nhưng không có nghiệm trong hình chữ nhật chỉ gồm (0,0).

### 17.3. Dùng phép chia C++ thay cho floor/ceil

\[
-7/3
\]

trong chia nguyên C++ cho -2, còn floor là -3.

Biên t sai một đơn vị có thể:

- Thêm một nghiệm ngoài miền.
- Bỏ một nghiệm đúng ở sát biên.
- Báo khoảng rỗng dù còn một nghiệm.

Thử các tử âm không chia hết và mẫu âm, không chỉ thử số dương.

### 17.4. Quên đảo chiều khi bước tham số âm

Với:

\[
L\le x_0+dt\le R,
\]

nếu d âm, đầu dưới của t được tính từ R-x0, đầu trên từ L-x0.

Không chỉ thay d bằng |d| rồi giữ hai tử số. Làm vậy đổi hướng chuyển động của nghiệm.

### 17.5. Chia cho bước bằng 0

Nếu một tọa độ cố định, điều kiện của nó là một phép kiểm thuộc khoảng, không phải một khoảng có mẫu d=0.

Đây là tình huống bình thường khi a hoặc b bằng 0, không phải một lỗi đầu vào.

### 17.6. Áp công thức c/g khi a=b=0

gcd(0,0)=0. Trường hợp này phải được xử lý trước Euclid mở rộng và trước mọi phép chia c/g.

Nếu c=0, toàn hình chữ nhật là nghiệm; nếu c khác 0 thì không có điểm nào.

### 17.7. Không sửa dấu của hệ số Bézout

Hàm gọi trên |a|,|b| trả hệ số cho hai trị tuyệt đối.

Nếu a âm hoặc b âm, cần đổi dấu hệ số tương ứng trước khi tạo nghiệm riêng.

Kiểm lại:

\[
ax_0+by_0=c
\]

là cách đối chiếu trực tiếp, không chỉ tin rằng “Euclid đã trả một cặp số”.

### 17.8. Dùng sai dấu của bước y

Với:

\[
x=x_0+\frac bg t,
\]

bước của y là:

\[
-\frac ag,
\]

không phải a/g.

Nếu cả hai bước cùng dấu như hai hệ số ban đầu, phần thay đổi không triệt tiêu trong ax+by và các giá trị t khác 0 thường không còn là nghiệm.

### 17.9. Đếm số bước thay cho số giá trị t

Khoảng nguyên [Tmin,Tmax] có:

\[
T_{\max}-T_{\min}+1
\]

giá trị khi không rỗng.

Khoảng chỉ có Tmin=Tmax vẫn có một nghiệm. Quên +1 làm mất đúng các ca có một nghiệm ở biên.

Phải kiểm Tmin≤Tmax trước khi diễn giải hiệu như số lượng.

### 17.10. Mất chu kỳ của nghiệm đồng dư

Một nghiệm x0 chưa mô tả hết mọi nghiệm.

Chu kỳ là:

\[
m/\gcd(a,m),
\]

không nhất thiết là m. Dùng m để nhảy trong ví dụ 6x ≡ 8 modulo 14 sẽ bỏ một nửa lớp nghiệm.

### 17.11. Lấy nghịch đảo khi modulus rút gọn bằng 1

Nếu m/g=1, mọi x thỏa sau khi đã kiểm gcd chia c.

Không cần một nghịch đảo modulo 1. Chọn residue 0, period 1 rồi đếm trong đoạn.

### 17.12. Cho số trung gian cùng kiểu với hệ số đầu vào

Hệ số a,b,c vừa int không bảo đảm:

\[
u(c/g),\quad x_0+d_xt,\quad
(R_x-L_x+1)(R_y-L_y+1)
\]

vừa int.

Nâng kiểu trước phép nhân, tính biên trong kiểu rộng, rồi chỉ ép xuống nếu đã chứng minh kết quả thuộc miền kiểu đích.

Một phép nhân bị tràn trước khi gán sang kiểu rộng vẫn sai.

## 18. Bộ ca kiểm thử tập trung

### 18.1. Phương trình nguyên và các biên

| Phương trình và miền | Số nghiệm | Mục đích |
|---|---:|---|
| 6x+9y=30, x,y ∈ [0,10] | 2 | Giao hai biên và nhiều nghiệm |
| 6x+9y=5, x,y ∈ [-10,10] | 0 | gcd không chia c |
| 2x+4y=6, x=y=0 | 0 | Có nghiệm nguyên nhưng không trong miền |
| 0x+5y=10, x ∈ [-2,2], y ∈ [0,4] | 5 | Một tọa độ tự do |
| 7x+0y=21, x ∈ [0,5], y ∈ [-1,1] | 3 | Bước x bằng 0 |
| 0x+0y=0, x ∈ [-1,1], y ∈ [-2,2] | 15 | Cả hình chữ nhật là nghiệm |
| 0x+0y=1, cùng miền trên | 0 | Phương trình suy biến vô nghiệm |
| -4x+6y=8, x,y ∈ [0,5] | 2 | Hệ số âm |
| 2x-3y=1, x,y ∈ [-5,5] | 4 | Biên và bước có dấu khác nhau |
| 4x+6y=0, x,y ∈ [-2,2] | 1 | Nghiệm duy nhất tại 0 |

Các nghiệm của ca -4x+6y=8 là:

\[
(1,2),\quad(4,4).
\]

Ca 2x-3y=1 có:

\[
(-4,-3),\quad(-1,-1),\quad(2,1),\quad(5,3).
\]

Chúng giúp kiểm cả số lượng và cặp được khôi phục, không chỉ một phép kiểm có/không.

### 18.2. Nghiệm nằm đúng biên

Dùng miền chỉ chứa một điểm đã biết là nghiệm, ví dụ:

\[
6x+9y=30,\qquad x=2,\quad y=2.
\]

Kết quả phải là một nghiệm.

Sau đó dịch một biên để điểm đó bị loại và không còn điểm khác, ví dụ x=3,y=2. Kết quả phải 0.

Các ca này kiểm dấu bằng trong điều kiện biên và phép +1 của số lượng.

### 18.3. Đồng dư và chu kỳ

| Đồng dư và đoạn | Các nghiệm trong đoạn | Số lượng |
|---|---|---:|
| 6x ≡ 8 (mod 14), [0,30] | 6,13,20,27 | 4 |
| 6x ≡ 8 (mod 14), [-10,10] | -8,-1,6 | 3 |
| 6x ≡ 7 (mod 14), [0,30] | Không có | 0 |
| -4x ≡ 2 (mod 6), [0,5] | 1,4 | 2 |
| 0x ≡ 12 (mod 6), [-2,2] | -2,-1,0,1,2 | 5 |
| 0x ≡ 5 (mod 6), [-2,2] | Không có | 0 |
| 12x ≡ 18 (mod 6), [-1,1] | -1,0,1 | 3 |
| 9x ≡ 5 (mod 1), [-3,3] | Mọi số trong đoạn | 7 |

Ca có đầu trái âm kiểm tra ceilDiv. Một residue chuẩn không âm vẫn có thể sinh nghiệm nhỏ nhất âm khi đoạn cho phép.

### 18.4. Kiểm độc lập phép chia sàn và trần

Thử:

- Tử dương, mẫu dương.
- Tử âm, mẫu dương.
- Tử dương, mẫu âm.
- Cả hai âm.
- Chia hết.
- Tử bằng 0.
- Giá trị sát một bội của mẫu.

Ví dụ:

\[
\left\lfloor-\frac13\right\rfloor=-1,
\qquad
\left\lceil-\frac13\right\rceil=0,
\]

\[
\left\lfloor\frac1{-3}\right\rfloor=-1,
\qquad
\left\lceil\frac1{-3}\right\rceil=0.
\]

Không dùng số thực rồi ép kiểu làm đáp án tham chiếu cho các tử số lớn sát bội; sai số có thể làm chính bộ kiểm tra lệch một đơn vị.

### 18.5. Gần giới hạn số học

Nên có:

- a,b có gcd=1 và trị tuyệt đối gần cận, để hệ số Bézout không tầm thường.
- c lớn, tạo nghiệm riêng có độ lớn vượt miền biên.
- Hai biên x,y trải từ \(-10^9\) tới \(10^9\) trong trường hợp 0x+0y=0.
- Modulus 1 và modulus gần \(10^9\).
- a chia hết cho m, tạo period=1.
- Hệ số hoặc c âm, đặc biệt khi nghiệm riêng nằm rất xa miền cần đếm.

Ca suy biến rộng nhất có:

\[
(2\cdot10^9+1)^2
=
4\,000\,000\,004\,000\,000\,001
\]

nghiệm. Nó đã vượt int 32 bit rất xa, dù vẫn vừa long long có dấu 64 bit. Chương trình dùng Wide cho cả biểu thức tích, tránh phụ thuộc vào kiểu nhỏ của các đầu biên.

## 19. Đối chứng bằng vét cạn trên miền nhỏ

### 19.1. Đếm DIO trực tiếp

Với các biên nhỏ, duyệt mọi x trong [Lx,Rx] và mọi y trong [Ly,Ry]:

\[
\text{nếu }ax+by=c,\text{ tăng đếm}.
\]

Lưu một cặp nghiệm nếu có. So với kết quả tham số:

- Số lượng phải bằng nhau.
- Nếu trả count=0, bộ duyệt không có điểm.
- Nếu trả một cặp, cặp đó phải nằm trong miền và thỏa phương trình.
- Không yêu cầu cặp đó giống cặp đầu của phép duyệt nếu đầu ra chỉ cần một nghiệm bất kỳ.

Phép nhân trong bộ duyệt cũng cần kiểu đủ lớn theo dữ liệu kiểm. Một bộ đối chứng bị tràn có thể xác nhận nhầm một chương trình sai.

### 19.2. Đếm CONG trực tiếp

Duyệt x trong [L,R], kiểm:

\[
m\mid(ax-c).
\]

Có thể kiểm:

~~~cpp
(a * x - c) % mod == 0
~~~

khi kiểu trung gian đủ lớn. Phần dư âm không ảnh hưởng phép kiểm bằng 0.

Đếm các x đúng và lấy giá trị nhỏ nhất. So cả hai đầu ra với chương trình.

Nếu dùng phép so hai phần dư:

~~~text
a*x modulo m bằng c modulo m
~~~

phải chuẩn hóa hai phần dư về cùng miền; không so một phần dư âm với một phần dư đã cộng m.

### 19.3. Miền dữ liệu nhỏ có nhiều trường hợp đặc biệt

Có thể tự tạo:

- a,b từ -5 tới 5, gồm 0.
- c từ -10 tới 10.
- m từ 1 tới 10.
- Các biên nhỏ, có cả âm và khoảng một điểm.

Các giá trị nhỏ không chỉ để kiểm chạy nhanh. Chúng bao phủ nhiều mẫu dấu, gcd và bước bằng 0 mà vài ca ngẫu nhiên hệ số lớn ít khi gặp.

Trước khi mở rộng ca lớn, so riêng floorDiv/ceilDiv và nghiệm Bézout trên những dữ liệu ngắn có thể tính tay.

### 19.4. Kiểm tra họ nghiệm

Với một phương trình có nghiệm và không suy biến:

1. Kiểm \(ax_0+by_0=c\).
2. Kiểm \(a\,d_x+b\,d_y=0\).
3. Chọn vài t âm, 0 và dương, thay vào phương trình.
4. Trong miền nhỏ, so mọi cặp từ vét cạn có thuộc cùng họ tham số không.
5. Kiểm một bước tham số không làm lặp lại cùng cặp.

Hai kiểm tra đầu không đủ để chứng minh họ sinh **mọi** nghiệm: dùng bước gấp đôi của bước đúng vẫn thỏa chúng nhưng bỏ một nửa cặp. Việc chia hệ số cho đúng gcd bảo đảm bước nguyên là nguyên thủy.

### 19.5. Các quan hệ khi biến đổi đầu vào

- Đổi \((a,b,c)\) thành \((-a,-b,-c)\) giữ nguyên tập nghiệm DIO.
- Đổi chỗ a,b và đổi chỗ hai miền x,y giữ số nghiệm, đồng thời đổi chỗ tọa độ đáp án.
- Mở rộng hình chữ nhật không làm giảm số nghiệm.
- Thu hẹp đoạn CONG không làm tăng số nghiệm.
- Thay c bằng c+qm trong một đồng dư giữ tập nghiệm, khi phép tính không tràn.
- Thay a bằng a+qm cũng giữ tập nghiệm đồng dư.
- Nhân cả a,b,c với cùng một số nguyên khác 0 giữ tập nghiệm DIO.

Đối với đồng dư, nhân cả hai vế với một số mà giữ nguyên modulus có thể **thêm** nghiệm nếu hệ số nhân không khả nghịch. Không mang quan hệ cuối của phương trình nguyên sang đồng dư một cách máy móc.

## 20. Đọc phản hồi của hệ thống chấm

### 20.1. Wrong Answer do dấu và biên

Nếu sai khi có số âm, kiểm:

- Dấu của hệ số Bézout.
- Phép floor/ceil có cắt về 0 không.
- Biên t khi step âm.
- Phần dư chuẩn của nghiệm đồng dư.
- Cách hiểu miền x,y sau phép thay biến.

Nếu chỉ sai đúng một nghiệm, thử miền một điểm và trường hợp nghiệm nằm sát đầu đoạn.

### 20.2. Wrong Answer khi có hệ số 0

Kiểm:

- Nhánh a=b=0.
- Biến có step=0 được kiểm thuộc khoảng, không bị chia.
- a=0 trong CONG có g=m và period=1 nếu có nghiệm.
- Modulus 1 trả mọi x trong đoạn.
- Số đếm toàn hình chữ nhật không bị tính như một khoảng tham số một chiều.

### 20.3. Wrong Answer về số lớp nghiệm

Nếu một nghiệm trả đúng nhưng số lượng sai, kiểm:

- Chu kỳ m/g của CONG.
- Giao cả hai tọa độ của DIO.
- +1 ở số lượng tham số.
- Sự khác nhau giữa vô nghiệm nguyên và không có nghiệm trong miền.
- Việc liệt kê theo k=0,...,g-1 khi đề hỏi mọi lớp modulo m.

Không chỉ kiểm một nghiệm thay vào phương trình rồi kết luận phần đếm đã đúng.

### 20.4. Runtime Error hoặc kết quả thất thường

Kiểm các phép chia cho:

- g khi a=b=0.
- step bằng 0.
- modulus không dương ngoài hợp đồng.
- Một kiểu có số âm nhỏ nhất khi đổi dấu hoặc lấy trị tuyệt đối.

Kiểm phép nhân khi nhân hệ số Bézout với c/g và khi khôi phục từ t. Tràn kiểu có dấu có thể gây hành vi không hợp lệ, không chỉ một số âm “dễ nhận ra”.

### 20.5. Time Limit Exceeded

Nếu miền x,y rất rộng, không vét cạn từng điểm hoặc từng giá trị của một biến chỉ để đếm.

Nếu đoạn CONG dài hàng tỷ, không thử mọi x khi đã có một lớp x0+period*t.

Euclid mở rộng và giao khoảng không phụ thuộc độ rộng miền. Nếu đề thật sự yêu cầu liệt kê mọi nghiệm, lượng đầu ra mới là phần chi phí cần cộng; khi chỉ cần đếm, giữ kết quả dưới dạng khoảng tham số.

Nếu giải nhiều truy vấn cùng a,b hoặc cùng a,m, có thể tái sử dụng gcd và hệ số Bézout, nhưng phải xác định đúng những đại lượng nào thay đổi theo c và theo biên.


## 21. Bài tập tự thực hành

### 21.1. Đề bài

**Bài 1 — Họ nghiệm và không âm.**

Cho:

\[
14x+21y=140.
\]

1. Tính gcd và kiểm điều kiện có nghiệm nguyên.
2. Dùng \(14(-1)+21(1)=7\) để tìm một nghiệm riêng.
3. Viết mọi nghiệm theo t.
4. Tìm mọi nghiệm x,y không âm.
5. Trong các nghiệm đó, tìm cặp có x+y nhỏ nhất.

**Bài 2 — Đồng dư có nhiều lớp.**

Giải:

\[
18x\equiv12\pmod{30}.
\]

1. Tính gcd và modulus rút gọn.
2. Tìm một residue chuẩn theo chu kỳ nhỏ nhất.
3. Liệt kê mọi nghiệm trong [0,29].
4. Tìm số nghiệm và nghiệm nhỏ nhất trong [-7,17].
5. Vì sao lấy chu kỳ 30 ngay sau khi tìm một nghiệm có thể bỏ sót?

**Bài 3 — Bước âm và giao khoảng.**

Cho họ nghiệm:

\[
x=7+4t,\qquad y=-3-5t.
\]

Cần:

\[
-5\le x\le10,
\]

\[
-8\le y\le12.
\]

1. Tìm khoảng t từ biên x.
2. Tìm khoảng t từ biên y.
3. Giao hai khoảng và đếm số cặp.
4. Liệt kê các cặp để kiểm tra.
5. Chọn cặp có x nhỏ nhất.

**Bài 4 — Hệ số 0.**

Tìm số nghiệm trong các miền sau:

1. \(0x-4y=8\), x ∈ [-1,1], y ∈ [-3,-1].
2. \(0x+0y=0\), x ∈ [2,4], y ∈ [-2,2].
3. \(0x+0y=7\), cùng miền câu 2.
4. \(0x\equiv12\pmod6\), x ∈ [-3,3].
5. \(0x\equiv5\pmod6\), x ∈ [-3,3].
6. \(7x\equiv3\pmod1\), x ∈ [5,8].

**Bài 5 — Ghép hai lịch.**

Cần tìm thời điểm nguyên x thỏa:

\[
x\equiv3\pmod8,
\]

\[
x\equiv7\pmod{12}.
\]

1. Kiểm điều kiện tương thích.
2. Thay x=3+8t rồi giải đồng dư của t.
3. Viết lớp nghiệm x theo chu kỳ mới.
4. Tìm thời điểm đầu tiên không nhỏ hơn 50.
5. Nếu số dư thứ hai đổi thành 8, hệ còn nghiệm không?

**Bài 6 — Phép chia nguyên có dấu.**

Tính floor và ceil cho:

\[
-\frac{11}{4},\quad
\frac{11}{-4},\quad
-\frac{12}{4},\quad
\frac{0}{-4}.
\]

Sau đó tìm t nguyên thỏa:

\[
-10\le3-4t\le6.
\]

Không dùng số thực trong phép tính biên.

**Bài 7 — Giải thích hoặc bác bỏ.**

1. Nếu gcd(a,b) chia c thì luôn có x,y không âm thỏa ax+by=c.
2. Từ 2x ≡ 2 modulo 6 suy ra x ≡ 1 modulo 6.
3. Khi a,b không đồng thời 0 và g chia c, mọi nghiệm có bước \((b/g,-a/g)\).
4. Một nghiệm Bézout âm làm phương trình vô nghiệm.
5. Modulus rút gọn bằng 1 chỉ xảy ra khi modulus ban đầu bằng 1.
6. Đếm trong đoạn có thể làm bằng khoảng tham số mà không duyệt từng nghiệm.
7. Nhân cả hai vế một đồng dư với một số nguyên khác 0 luôn giữ nguyên tập nghiệm theo modulus cũ.

### 21.2. Gợi ý

- Bài 1: nhân nghiệm Bézout với 20, rồi giao hai điều kiện không âm.
- Bài 2: sau chia 6, hệ số của x là 3 modulo 5.
- Bài 3: chia cho -5 phải đảo chiều.
- Bài 4: tách phương trình hằng và đồng dư có period=1.
- Bài 5: gcd(8,12)=4; so hiệu số dư với 4.
- Bài 6: phép chia cắt về 0 không phải floor ở thương âm không nguyên.
- Bài 7: dùng những ví dụ số nhỏ, giữ rõ miền nghiệm và modulus.

### 21.3. Lời giải đối chiếu

**Bài 1.**

\[
g=\gcd(14,21)=7,\qquad7\mid140.
\]

Nhân nghiệm Bézout với 20:

\[
x_0=-20,\qquad y_0=20.
\]

Mọi nghiệm:

\[
x=-20+3t,
\]

\[
y=20-2t.
\]

Không âm cho:

\[
t\ge\left\lceil\frac{20}{3}\right\rceil=7,
\qquad
t\le10.
\]

Các cặp:

\[
(1,6),\quad(4,4),\quad(7,2),\quad(10,0).
\]

Tổng:

\[
x+y=t.
\]

Nhỏ nhất tại t=7, đạt x+y=7 với (1,6).

**Bài 2.**

\[
g=6,\qquad m'=30/6=5.
\]

Rút gọn:

\[
3x\equiv2\pmod5.
\]

Nghịch đảo của 3 modulo 5 là 2:

\[
x\equiv4\pmod5.
\]

Mọi nghiệm:

\[
x=4+5t.
\]

Trong [0,29]:

\[
4,9,14,19,24,29.
\]

Có 6 lớp modulo 30, bằng gcd ban đầu.

Trong [-7,17]:

\[
-6,-1,4,9,14.
\]

Có 5 nghiệm, nhỏ nhất -6.

Lấy chu kỳ 30 từ một residue duy nhất sẽ chỉ sinh một trong sáu lớp cần giữ. Chu kỳ nhỏ nhất của toàn bộ tập nghiệm nguyên là 5.

**Bài 3.**

Từ x:

\[
-5\le7+4t\le10
\]

suy ra:

\[
-3\le t\le0.
\]

Từ y:

\[
-8\le-3-5t\le12
\]

suy ra:

\[
-3\le t\le1.
\]

Giao:

\[
t\in[-3,0].
\]

Có bốn nghiệm:

| t | x | y |
|---:|---:|---:|
| -3 | -5 | 12 |
| -2 | -1 | 7 |
| -1 | 3 | 2 |
| 0 | 7 | -3 |

Bước x là 4 dương nên x nhỏ nhất tại t=-3, đạt (-5,12).

**Bài 4.**

1. y=-2 thuộc miền; x có ba giá trị -1,0,1. Có 3 nghiệm.
2. Mọi điểm đều thỏa, số lượng \(3\cdot5=15\).
3. Không có nghiệm vì 0 không bằng 7.
4. 12 chia hết cho 6, mọi x trong đoạn thỏa: 7 nghiệm.
5. 5 không chia hết cho 6: 0 nghiệm.
6. Modulo 1 luôn đúng: có 4 nghiệm 5,6,7,8.

**Bài 5.**

\[
g=\gcd(8,12)=4,
\]

\[
7-3=4
\]

chia hết cho g, nên hệ tương thích.

Thay x=3+8t:

\[
8t\equiv4\pmod{12}.
\]

Chia 4:

\[
2t\equiv1\pmod3,
\]

\[
t\equiv2\pmod3.
\]

Chọn t=2:

\[
x_0=19.
\]

Chu kỳ mới:

\[
\operatorname{lcm}(8,12)=24.
\]

Mọi nghiệm:

\[
x=19+24k.
\]

Muốn x≥50:

\[
k\ge\left\lceil\frac{50-19}{24}\right\rceil=2.
\]

Thời điểm đầu là:

\[
x=19+48=67.
\]

Nếu số dư thứ hai là 8, hiệu 8-3=5 không chia hết cho 4, nên hệ vô nghiệm.

**Bài 6.**

| Phân số | floor | ceil |
|---|---:|---:|
| -11/4 | -3 | -2 |
| 11/(-4) | -3 | -2 |
| -12/4 | -3 | -3 |
| 0/(-4) | 0 | 0 |

Với:

\[
-10\le3-4t\le6,
\]

bước -4 âm:

\[
\left\lceil\frac{6-3}{-4}\right\rceil
\le t\le
\left\lfloor\frac{-10-3}{-4}\right\rfloor.
\]

Suy ra:

\[
0\le t\le3.
\]

Có bốn giá trị t, cho tọa độ 3,-1,-5,-9, đều thuộc [-10,6].

**Bài 7.**

1. **Sai.** Ví dụ 6x+9y=3 có nghiệm nguyên vì gcd=3 chia 3, nhưng không có nghiệm không âm: mỗi hệ số dương đã lớn hơn 3.
2. **Sai.** Cần x ≡ 1 modulo 3. x=4 là nghiệm của đồng dư đầu nhưng không thuộc lớp 1 modulo 6.
3. **Đúng.** Đây là bước nguyên thủy của toàn bộ họ nghiệm một tham số.
4. **Sai.** Dấu của một nghiệm riêng không quyết định tính khả thi trong miền; có thể dịch t.
5. **Sai.** Ví dụ 0x ≡ 12 modulo 6 có m'=1 dù m=6.
6. **Đúng.** Số lượng là độ dài một khoảng tham số sau khi giao biên.
7. **Sai.** Từ x ≡ 0 modulo 6, nhân hai vế với 2 cho 2x ≡ 0 modulo 6, phương trình sau nhận thêm x=3. Hệ số nhân 2 không khả nghịch modulo 6.

## 22. Quy trình giải trong bài thi

1. Chuyển dữ liệu về số nguyên và đơn vị nhất quán.
2. Ghi đúng phương trình, miền biến và modulus dương.
3. Tách trường hợp hệ số đồng thời bằng 0 trước mọi phép chia gcd.
4. Kiểm gcd chia vế phải để quyết định có nghiệm nguyên không.
5. Dùng Euclid mở rộng, sửa dấu và nhân hệ số để lấy nghiệm riêng.
6. Giữ bước nghiệm đúng: \((b/g,-a/g)\) hoặc chu kỳ m/g.
7. Dùng floor/ceil có dấu để giao các điều kiện miền.
8. Đếm bằng số tham số nguyên, khôi phục một nghiệm từ một đầu khoảng.
9. Nếu có mục tiêu tuyến tính, xét dấu hệ số theo t để chọn đầu tối ưu.
10. Kiểm kiểu số và đối chiếu trên các miền nhỏ có hệ số 0, dấu âm và biên sát nghiệm.

Ba quan hệ cốt lõi là:

\[
\boxed{
ax+by=c\text{ có nghiệm nguyên}
\iff
\gcd(|a|,|b|)\mid c
}
\]

khi a,b không đồng thời bằng 0;

\[
\boxed{
(x,y)
=
\left(
x_0+\frac bg t,\
y_0-\frac ag t
\right),
\quad t\in\mathbb Z
}
\]

và:

\[
\boxed{
ax\equiv c\pmod m
\iff
ax+my=c
\text{ với một }y\in\mathbb Z
}.
\]

Gcd quyết định tính tồn tại. Euclid mở rộng tạo một điểm bắt đầu. Tham số nguyên và phép chia có dấu biến các biên của đề thành một phép đếm hoặc tối ưu trên khoảng, thay cho vét cạn các giá trị x,y.
