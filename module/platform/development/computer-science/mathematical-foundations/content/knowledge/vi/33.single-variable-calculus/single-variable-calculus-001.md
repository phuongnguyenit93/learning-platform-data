# Hàm số thực, miền xác định và đồ thị

Trong khoa học máy tính, ta thường mô tả một đại lượng phụ thuộc vào một đại lượng khác: dung lượng bộ nhớ phụ thuộc vào kích thước đầu vào, chi phí chạy phụ thuộc vào số phần tử, hoặc vị trí của một vật phụ thuộc vào thời gian. **Hàm số** là mô hình toán học diễn tả sự phụ thuộc đó. Với giải tích một biến, ta tập trung vào hàm số có đầu vào và đầu ra là số thực.

Để làm việc chính xác với một hàm, cần phân biệt ba khái niệm: miền xác định gồm những đầu vào được phép, tập đích là tập chứa các đầu ra theo cách ta định nghĩa ánh xạ, và tập giá trị (ảnh) gồm những đầu ra thực sự đạt được. Đồ thị biểu diễn trực quan các cặp đầu vào–đầu ra, giúp nhận biết miền xác định, nghiệm, tính đối xứng và hành vi của hàm.

## 1. Hàm số thực một biến

Một **hàm số thực một biến** là một ánh xạ:

\[
\boxed{f:D\to\mathbb R}
\]

trong đó \(D\subseteq\mathbb R\) là miền xác định. Với mỗi \(x\in D\), hàm gán đúng một số thực \(f(x)\).

- \(x\): biến độc lập hoặc đầu vào.
- \(f(x)\): giá trị hàm tại \(x\), hay đầu ra tương ứng.
- \(D\): miền xác định (domain).
- \(\mathbb R\): tập đích trong cách định nghĩa trên (codomain).

Ví dụ:

\[
f(x)=2x+3,\qquad D=\mathbb R.
\]

Với đầu vào \(x=4\):

\[
f(4)=2\cdot4+3=11.
\]

Điểm quan trọng trong định nghĩa hàm là mỗi đầu vào hợp lệ chỉ có một đầu ra. Nhiều đầu vào khác nhau có thể cho cùng một đầu ra.

### 1.1. Hàm và biểu thức

Biểu thức \(2x+3\) là một công thức. Hàm số còn bao gồm miền xác định và quy tắc gán giá trị. Hai công thức có thể biểu diễn cùng một hàm nếu chúng có cùng miền xác định và cho cùng giá trị tại mọi đầu vào trong miền đó.

Ví dụ:

\[
f(x)=\frac{x^2-1}{x-1}
\]

với miền xác định \(D=\mathbb R\setminus\{1\}\). Với mọi \(x\ne1\), ta rút gọn được:

\[
f(x)=x+1.
\]

Nhưng hàm \(g(x)=x+1\) với miền xác định \(\mathbb R\) không hoàn toàn là cùng hàm với \(f\), vì \(g\) còn được xác định tại \(x=1\), còn \(f\) thì không.

## 2. Miền xác định, tập đích và tập giá trị

Ba tập hợp này cần được phân biệt:

1. **Miền xác định** \(D\): tập các đầu vào mà hàm nhận.
2. **Tập đích** \(C\): tập mà ta quy định các giá trị đầu ra thuộc về.
3. **Tập giá trị** \(f(D)\): các đầu ra thực sự được hàm đạt tới.

Với ánh xạ:

\[
f:D\to C,
\]

tập giá trị là:

\[
\boxed{f(D)=\{f(x)\mid x\in D\}\subseteq C.}
\]

Ví dụ:

\[
f:\mathbb R\to\mathbb R,\qquad f(x)=x^2.
\]

Miền xác định là \(\mathbb R\), tập đích là \(\mathbb R\), nhưng tập giá trị là:

\[
f(\mathbb R)=[0,\infty).
\]

Hàm không tạo ra số âm, dù tập đích có chứa các số âm.

### 2.1. Vì sao tập đích quan trọng?

Một quy tắc gán giá trị có thể được xem là các ánh xạ khác nhau nếu ta chọn tập đích khác nhau. Chẳng hạn \(f(x)=x^2\) có thể được định nghĩa:

\[
f:\mathbb R\to\mathbb R
\]

hoặc:

\[
f:\mathbb R\to[0,\infty).
\]

Quy tắc và miền xác định giống nhau, nhưng tập đích khác nhau. Trong định nghĩa thứ hai, hàm là toàn ánh; trong định nghĩa thứ nhất, hàm không toàn ánh.

## 3. Cách xác định miền xác định từ công thức

Nếu đề bài chỉ cho công thức mà không chỉ rõ miền, ta thường chọn miền xác định tự nhiên: tất cả số thực làm cho biểu thức có nghĩa trong hệ số thực.

### 3.1. Đa thức

Mọi đa thức đều xác định với mọi số thực:

\[
f(x)=x^3-2x+5
\quad\Rightarrow\quad D=\mathbb R.
\]

### 3.2. Phân thức

Mẫu số phải khác 0:

\[
f(x)=\frac{x+1}{x-3}
\quad\Rightarrow\quad D=\mathbb R\setminus\{3\}.
\]

Ví dụ khác:

\[
g(x)=\frac{1}{x^2-4}.
\]

Điều kiện:

\[
x^2-4\ne0
\iff x\ne-2,\ x\ne2.
\]

Vậy:

\[
D=\mathbb R\setminus\{-2,2\}.
\]

### 3.3. Căn bậc chẵn

Biểu thức dưới căn bậc chẵn phải không âm:

\[
f(x)=\sqrt{x-2}
\quad\Rightarrow\quad x-2\ge0.
\]

Do đó:

\[
D=[2,\infty).
\]

Với căn bậc lẻ, chẳng hạn \(\sqrt[3]{x}\), mọi số thực đều được chấp nhận.

### 3.4. Logarit

Đối số của logarit phải dương:

\[
f(x)=\ln(x+4)
\quad\Rightarrow\quad x+4>0.
\]

Vậy:

\[
D=(-4,\infty).
\]

Với:

\[
g(x)=\ln(5-x^2),
\]

ta cần:

\[
5-x^2>0
\iff -\sqrt5<x<\sqrt5.
\]

### 3.5. Hàm lượng giác

Một số điều kiện thường gặp:

- \(\sin x\) và \(\cos x\) xác định với mọi \(x\in\mathbb R\).
- \(\tan x=\sin x/\cos x\) yêu cầu \(\cos x\ne0\), nên loại \(x=\pi/2+k\pi\), với \(k\in\mathbb Z\).
- \(\cot x=\cos x/\sin x\) yêu cầu \(\sin x\ne0\), nên loại \(x=k\pi\), với \(k\in\mathbb Z\).

### 3.6. Kết hợp nhiều điều kiện

Xét:

\[
f(x)=\frac{\sqrt{x-1}}{x-3}.
\]

Ta cần đồng thời:

\[
x-1\ge0,\qquad x-3\ne0.
\]

Suy ra:

\[
\boxed{D=[1,3)\cup(3,\infty).}
\]

Miền xác định là giao của tất cả các điều kiện cần thiết.

### 3.7. Ví dụ dùng bảng xét dấu

Xét:

\[
g(x)=\sqrt{\frac{x-1}{x+2}}.
\]

Điều kiện:

\[
\frac{x-1}{x+2}\ge0,\qquad x\ne-2.
\]

Hai điểm tới hạn là \(-2\) và \(1\). Xét dấu trên các khoảng:

| Khoảng | \(x-1\) | \(x+2\) | Phân thức |
|---|---:|---:|---:|
| \((-\infty,-2)\) | âm | âm | dương |
| \((-2,1)\) | âm | dương | âm |
| \((1,\infty)\) | dương | dương | dương |

Tại \(x=1\), phân thức bằng 0 nên nhận được; tại \(x=-2\), mẫu bằng 0 nên loại. Vì vậy:

\[
\boxed{D=(-\infty,-2)\cup[1,\infty).}
\]

## 4. Đồ thị của hàm số

Đồ thị của hàm \(f:D\to\mathbb R\) là tập hợp tất cả các điểm có tọa độ \((x,f(x))\):

\[
\boxed{
G_f=\{(x,y)\in\mathbb R^2\mid x\in D,\ y=f(x)\}.
}
\]

Trục hoành biểu diễn đầu vào \(x\); trục tung biểu diễn đầu ra \(y=f(x)\).

Ví dụ, với:

\[
f(x)=x^2,
\]

đồ thị là một parabol mở lên, có đỉnh tại \((0,0)\).

### 4.1. Phép thử đường thẳng đứng

Một đường cong trong mặt phẳng là đồ thị của một hàm số \(y=f(x)\) khi mỗi đường thẳng đứng \(x=c\) cắt đường cong tại nhiều nhất một điểm.

Nếu có một đường thẳng đứng cắt đường cong tại hai điểm khác nhau, thì cùng một đầu vào \(x\) tương ứng với hai giá trị \(y\), nên đường cong đó không biểu diễn một hàm số thực một biến theo dạng \(y=f(x)\).

Ví dụ, đường tròn:

\[
x^2+y^2=1
\]

không phải đồ thị của một hàm \(y=f(x)\) trên toàn bộ hình tròn vì với nhiều giá trị \(x\in(-1,1)\), có hai giá trị \(y\):

\[
y=\pm\sqrt{1-x^2}.
\]

Ta có thể tách đường tròn thành hai nửa, mỗi nửa là đồ thị của một hàm.

## 5. Đọc thông tin từ đồ thị

Đồ thị cho phép nhận biết nhiều đặc trưng quan trọng.

### 5.1. Giao điểm với trục

- Giao điểm với trục tung (nếu \(0\in D\)) là \((0,f(0))\).
- Giao điểm với trục hoành là các điểm \((x,0)\) thỏa:
  \[
  f(x)=0.
  \]

Nghiệm của phương trình \(f(x)=0\) còn gọi là nghiệm hoặc điểm không của hàm.

Ví dụ:

\[
f(x)=x^2-4=(x-2)(x+2).
\]

Đồ thị cắt trục hoành tại:

\[
(-2,0),\qquad(2,0).
\]

Giao với trục tung là:

\[
(0,-4).
\]

### 5.2. Tính chẵn và tính lẻ

Miền xác định phải đối xứng qua 0 để xét tính chẵn/lẻ theo định nghĩa thông thường.

- Hàm **chẵn** nếu:
  \[
  f(-x)=f(x)
  \]
  với mọi \(x\) trong miền. Đồ thị đối xứng qua trục tung.
- Hàm **lẻ** nếu:
  \[
  f(-x)=-f(x).
  \]
  Đồ thị đối xứng qua gốc tọa độ.

Ví dụ:

\[
f(x)=x^2
\]

là hàm chẵn, còn:

\[
g(x)=x^3
\]

là hàm lẻ.

### 5.3. Tăng và giảm

Hàm \(f\) tăng trên một khoảng \(I\) nếu với mọi \(x_1,x_2\in I\):

\[
x_1<x_2\Rightarrow f(x_1)\le f(x_2).
\]

Hàm tăng nghiêm ngặt nếu dấu \(\le\) được thay bằng \(<\). Hàm giảm được định nghĩa tương tự với chiều bất đẳng thức đảo lại.

Ví dụ, \(f(x)=2x+1\) tăng nghiêm ngặt trên \(\mathbb R\), còn \(g(x)=-3x+2\) giảm nghiêm ngặt trên \(\mathbb R\).

### 5.4. Cực đại và cực tiểu trực quan

Một điểm trên đồ thị có thể là đỉnh cao nhất hoặc thấp nhất trong một vùng lân cận. Những điểm đó gợi ý cực đại hoặc cực tiểu địa phương. Để xác định và chứng minh cực trị một cách hệ thống, ta sẽ dùng đạo hàm ở các bài tiếp theo.

## 6. Một số đồ thị cơ bản

Các hàm cơ bản là những mẫu hình thường dùng để xây dựng và nhận dạng hàm phức tạp hơn.

| Hàm | Miền xác định | Tập giá trị |
|---|---|---|
| \(f(x)=c\) | \(\mathbb R\) | \(\{c\}\) |
| \(f(x)=x\) | \(\mathbb R\) | \(\mathbb R\) |
| \(f(x)=x^2\) | \(\mathbb R\) | \([0,\infty)\) |
| \(f(x)=x^3\) | \(\mathbb R\) | \(\mathbb R\) |
| \(f(x)=|x|\) | \(\mathbb R\) | \([0,\infty)\) |
| \(f(x)=\sqrt{x}\) | \([0,\infty)\) | \([0,\infty)\) |
| \(f(x)=1/x\) | \(\mathbb R\setminus\{0\}\) | \(\mathbb R\setminus\{0\}\) |
| \(f(x)=e^x\) | \(\mathbb R\) | \((0,\infty)\) |
| \(f(x)=\ln x\) | \((0,\infty)\) | \(\mathbb R\) |
| \(f(x)=\sin x\) | \(\mathbb R\) | \([-1,1]\) |
| \(f(x)=\cos x\) | \(\mathbb R\) | \([-1,1]\) |

### 6.1. Hàm giá trị tuyệt đối

\[
f(x)=|x|=
\begin{cases}
x,&x\ge0,\\
-x,&x<0.
\end{cases}
\]

Đồ thị có dạng chữ V, đỉnh tại gốc tọa độ, đối xứng qua trục tung. Hàm không âm và đạt giá trị nhỏ nhất bằng 0.

### 6.2. Hàm nghịch đảo

\[
f(x)=\frac1x.
\]

Miền xác định và tập giá trị đều là:

\[
\mathbb R\setminus\{0\}.
\]

Đồ thị gồm hai nhánh ở góc phần tư thứ nhất và thứ ba. Trục tọa độ là các tiệm cận của đồ thị.

### 6.3. Hàm mũ và logarit

Hàm mũ:

\[
f(x)=a^x,\qquad a>0,\ a\ne1.
\]

Hàm có miền xác định \(\mathbb R\) và tập giá trị \((0,\infty)\). Nếu \(a>1\), hàm tăng; nếu \(0<a<1\), hàm giảm.

Logarit:

\[
g(x)=\log_a x
\]

là hàm ngược của \(a^x\), có miền xác định \((0,\infty)\) và tập giá trị \(\mathbb R\).

## 7. Phép biến đổi đồ thị

Từ đồ thị \(y=f(x)\), ta có thể suy ra đồ thị của các hàm liên quan mà không cần dựng lại từ đầu.

### 7.1. Tịnh tiến theo phương đứng

\[
g(x)=f(x)+b.
\]

Đồ thị dịch lên \(b\) đơn vị nếu \(b>0\), hoặc dịch xuống \(|b|\) đơn vị nếu \(b<0\).

### 7.2. Tịnh tiến theo phương ngang

\[
g(x)=f(x-a).
\]

Đồ thị dịch sang phải \(a\) đơn vị nếu \(a>0\); dịch sang trái nếu \(a<0\).

### 7.3. Đối xứng qua trục

- \(g(x)=-f(x)\): đối xứng đồ thị qua trục hoành.
- \(g(x)=f(-x)\): đối xứng đồ thị qua trục tung.

### 7.4. Co giãn

- \(g(x)=cf(x)\): nhân tung độ với \(c\). Nếu \(|c|>1\), kéo giãn theo phương đứng; nếu \(0<|c|<1\), nén theo phương đứng. Nếu \(c<0\), còn có phép đối xứng qua trục hoành.
- \(g(x)=f(cx)\), với \(c\ne0\): biến đổi theo phương ngang với hệ số tỉ lệ \(1/|c|\); nếu \(c<0\), đồng thời có đối xứng qua trục tung.

Ví dụ, từ \(f(x)=x^2\), đồ thị của:

\[
g(x)=(x-2)^2+3
\]

là parabol dịch sang phải 2 đơn vị và lên 3 đơn vị, có đỉnh \((2,3)\).

## 8. Hàm từng đoạn

Một hàm có thể được định nghĩa bằng các công thức khác nhau trên các phần khác nhau của miền:

\[
f(x)=
\begin{cases}
x+2,&x<0,\\
x^2,&x\ge0.
\end{cases}
\]

Miền xác định là \(\mathbb R\). Khi tính giá trị, phải chọn đúng công thức theo điều kiện:

\[
f(-1)=1,\qquad f(2)=4.
\]

Tại \(x=0\), nhánh thứ hai được áp dụng và \(f(0)=0\). Trên đồ thị, điểm \((0,0)\) được lấy; nhánh thứ nhất tiến đến giá trị 2 khi \(x\) tiến đến 0 từ bên trái nhưng không chứa điểm \(x=0\).

Hàm từng đoạn hữu ích khi mô hình hóa các quy tắc có ngưỡng, chẳng hạn biểu phí theo mức sử dụng, thuế theo bậc hoặc chi phí có mức tối thiểu.

## 9. Hợp hàm và miền xác định

Cho hai hàm:

\[
f:A\to\mathbb R,\qquad g:B\to\mathbb R.
\]

Hợp hàm \(g\circ f\) được định nghĩa bởi:

\[
(g\circ f)(x)=g(f(x)).
\]

Để hợp hàm có nghĩa, \(x\) phải thuộc miền xác định của \(f\), đồng thời \(f(x)\) phải thuộc miền xác định của \(g\):

\[
\boxed{
D_{g\circ f}
=\{x\in D_f\mid f(x)\in D_g\}.
}
\]

Ví dụ:

\[
f(x)=x^2,\qquad g(u)=\sqrt{u-1}.
\]

Khi đó:

\[
(g\circ f)(x)=\sqrt{x^2-1}.
\]

Điều kiện:

\[
x^2-1\ge0
\iff x\le-1\text{ hoặc }x\ge1.
\]

Vậy:

\[
D_{g\circ f}=(-\infty,-1]\cup[1,\infty).
\]

Hợp hàm không có tính giao hoán nói chung:

\[
g\circ f\ne f\circ g.
\]

## 10. Hàm một-một, toàn ánh và hàm ngược

Các tính chất này liên hệ cách hàm ánh xạ miền xác định sang tập đích.

### 10.1. Hàm một-một

Hàm \(f:D\to C\) là **một-một** (injective) nếu:

\[
f(x_1)=f(x_2)\Rightarrow x_1=x_2.
\]

Nói cách khác, hai đầu vào khác nhau không thể cho cùng đầu ra.

Ví dụ \(f(x)=2x+1\) trên \(\mathbb R\) là một-một. Hàm \(g(x)=x^2\) trên \(\mathbb R\) không một-một vì:

\[
g(2)=g(-2)=4.
\]

### 10.2. Hàm toàn ánh

Hàm \(f:D\to C\) là **toàn ánh** (surjective) nếu mọi phần tử \(y\in C\) đều có ít nhất một \(x\in D\) sao cho:

\[
f(x)=y.
\]

Tương đương:

\[
f(D)=C.
\]

Ví dụ \(f(x)=x^3\) từ \(\mathbb R\) đến \(\mathbb R\) là toàn ánh; \(g(x)=x^2\) từ \(\mathbb R\) đến \(\mathbb R\) không toàn ánh vì không nhận giá trị âm.

### 10.3. Hàm song ánh và hàm ngược

Hàm vừa một-một vừa toàn ánh được gọi là **song ánh** (bijective). Khi đó tồn tại hàm ngược:

\[
f^{-1}:C\to D
\]

thỏa:

\[
f^{-1}(f(x))=x,\qquad
f(f^{-1}(y))=y.
\]

Ví dụ:

\[
f(x)=2x+3,\qquad f:\mathbb R\to\mathbb R.
\]

Đặt \(y=2x+3\), giải theo \(x\):

\[
x=\frac{y-3}{2}.
\]

Vậy:

\[
f^{-1}(y)=\frac{y-3}{2}.
\]

Đồ thị của \(f^{-1}\) là ảnh đối xứng của đồ thị \(f\) qua đường thẳng \(y=x\).

## 11. Ví dụ ứng dụng trong khoa học máy tính

### 11.1. Chi phí theo kích thước đầu vào

Giả sử một thuật toán xử lý \(n\) phần tử có mô hình chi phí:

\[
T(n)=3n^2+2n+10.
\]

Trong bối cảnh số phần tử, miền có ý nghĩa thường là:

\[
n\in\mathbb Z_{\ge0},
\]

thay vì mọi số thực. Công thức có thể được xem là hàm trên \(\mathbb R\), nhưng mô hình đầu vào thực tế chỉ dùng các số nguyên không âm.

Giá trị:

\[
T(10)=3\cdot100+20+10=330.
\]

Phân biệt miền toán học và miền đầu vào thực tế giúp tránh áp dụng mô hình ngoài phạm vi hợp lệ.

### 11.2. Bộ nhớ theo kích thước dữ liệu

Giả sử một cấu trúc cần:

\[
M(n)=64n+128
\]

byte để lưu \(n\) bản ghi. Hàm mô tả quan hệ tuyến tính giữa số bản ghi và dung lượng. Miền đầu vào tự nhiên là các số nguyên không âm.

### 11.3. Chuẩn hóa giá trị

Một phép biến đổi tuyến tính:

\[
f(x)=\frac{x-a}{b-a},\qquad b\ne a
\]

có thể đưa giá trị trong khoảng \([a,b]\) về \([0,1]\). Nếu \(a\le x\le b\), ta có:

\[
0\le f(x)\le1.
\]

Miền đầu vào và điều kiện \(b\ne a\) cần được nêu rõ. Nếu \(a=b\), công thức không xác định do mẫu bằng 0.

### 11.4. Hàm băm và mô hình số học

Một hàm băm có thể được mô hình hóa như ánh xạ từ tập khóa vào tập chỉ số:

\[
h:K\to\{0,1,\ldots,m-1\}.
\]

Đây là hàm trên tập rời rạc, không phải hàm thực một biến theo nghĩa giải tích. Tuy vậy, ngôn ngữ miền xác định, tập đích và ảnh vẫn giúp mô tả chính xác miền khóa, số ô có thể nhận và những chỉ số thực sự được dùng.

## 12. Quy trình phân tích một hàm

Khi gặp một hàm mới, có thể làm theo trình tự:

1. **Ghi định nghĩa:** công thức, quy tắc từng đoạn hoặc ánh xạ.
2. **Xác định miền:** tìm điều kiện mẫu khác 0, căn bậc chẵn không âm, logarit có đối số dương và các điều kiện khác.
3. **Xác định tập đích:** nêu rõ đầu ra được xem thuộc tập nào.
4. **Tìm tập giá trị:** xét các giá trị mà hàm thực sự đạt được.
5. **Tính một số giá trị:** chọn đầu vào đại diện để kiểm tra quy tắc.
6. **Tìm giao điểm:** giải \(f(x)=0\) và tính \(f(0)\) nếu có.
7. **Xét đối xứng và biến thiên:** kiểm tra chẵn/lẻ, tăng/giảm và các đặc trưng đồ thị.
8. **Vẽ hoặc đọc đồ thị:** dùng bảng giá trị, điểm đặc biệt và các phép biến đổi.
9. **Kiểm tra ngữ cảnh:** miền toán học có khớp với đầu vào thực tế của bài toán không?

## 13. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Nhầm miền xác định với tập giá trị | Một tập chứa đầu vào, tập kia chứa đầu ra đạt được | Ghi rõ \(D\) và \(f(D)\) |
| Cho rằng tập đích luôn bằng tập giá trị | Hàm không nhất thiết toàn ánh | Phân biệt codomain và image |
| Quên loại điểm làm mẫu bằng 0 | Phép chia không xác định tại điểm đó | Giải điều kiện mẫu khác 0 |
| Cho căn bậc chẵn nhận số âm | Không có giá trị thực tương ứng | Yêu cầu biểu thức dưới căn không âm |
| Cho logarit có đối số bằng 0 | Logarit chỉ xác định với đối số dương | Dùng điều kiện nghiêm ngặt \(>0\) |
| Rút gọn biểu thức rồi tự thêm điểm bị loại | Rút gọn không khôi phục điểm ban đầu không xác định | Giữ miền xác định của biểu thức gốc |
| Cho rằng mọi đường cong đều là đồ thị hàm \(y=f(x)\) | Một đầu vào có thể có nhiều đầu ra | Dùng phép thử đường thẳng đứng |
| Nhầm \(f(x-a)\) với dịch trái \(a\) | Dấu trong đối số có chiều ngược với hướng dịch | Kiểm tra bằng điểm đặc trưng |
| Dùng \(f^{-1}(x)\) như \(1/f(x)\) | Hàm ngược và nghịch đảo giá trị là hai khái niệm khác nhau | Phân biệt \(f^{-1}\) và \(1/f\) |
| Xem hàm chi phí trên số thực mà quên đầu vào nguyên | Mô hình có thể nhận các giá trị không có ý nghĩa thực tế | Ghi miền đầu vào của bài toán |

## 14. Bài tập tự kiểm tra

**Câu 1.** Định nghĩa hàm số thực một biến. Vì sao một đầu vào không thể có hai đầu ra?

**Câu 2.** Phân biệt miền xác định, tập đích và tập giá trị của hàm.

**Câu 3.** Tìm miền xác định của:

\[
f(x)=\frac{\sqrt{x+2}}{x-1}.
\]

**Câu 4.** Tìm miền xác định của:

\[
g(x)=\ln(9-x^2).
\]

**Câu 5.** Hàm \(f(x)=x^2\), \(f:\mathbb R\to\mathbb R\) có tập giá trị là gì? Có toàn ánh không?

**Câu 6.** Dùng phép thử đường thẳng đứng để giải thích vì sao đường tròn \(x^2+y^2=4\) không phải đồ thị của một hàm \(y=f(x)\) trên toàn bộ đường tròn.

**Câu 7.** Hàm \(f(x)=x^3\) là chẵn, lẻ hay không thuộc loại nào?

**Câu 8.** Đồ thị \(y=(x+1)^2-2\) thu được từ \(y=x^2\) bằng phép biến đổi nào?

**Câu 9.** Tìm miền xác định của hợp hàm \(h(x)=\sqrt{x^2-4}\).

**Câu 10.** Tìm hàm ngược của \(f(x)=5x-2\), với miền và tập đích đều là \(\mathbb R\).

### Gợi ý đáp án

1. Hàm là ánh xạ gán đúng một giá trị đầu ra cho mỗi đầu vào trong miền xác định.
2. Miền xác định là tập đầu vào; tập đích là tập chứa đầu ra theo định nghĩa ánh xạ; tập giá trị là các đầu ra thực sự đạt được.
3. Điều kiện \(x+2\ge0\) và \(x-1\ne0\). Miền là \([-2,1)\cup(1,\infty)\).
4. \(9-x^2>0\), nên \(-3<x<3\).
5. Tập giá trị \([0,\infty)\); không toàn ánh lên \(\mathbb R\).
6. Với \(x=0\), đường tròn có \(y=2\) và \(y=-2\), nên một đường thẳng đứng cắt tại hai điểm.
7. Hàm lẻ vì \(f(-x)=(-x)^3=-x^3=-f(x)\).
8. Dịch đồ thị \(y=x^2\) sang trái 1 đơn vị và xuống 2 đơn vị.
9. \(x^2-4\ge0\), nên \(D=(-\infty,-2]\cup[2,\infty)\).
10. \(y=5x-2\Rightarrow x=(y+2)/5\), nên \(f^{-1}(x)=(x+2)/5\).

## Kết luận

Hàm số thực một biến gán đúng một đầu ra thực cho mỗi đầu vào trong miền xác định. Miền xác định, tập đích và tập giá trị là ba thành phần khác nhau và cần được nêu rõ khi mô hình hóa. Đồ thị là tập các điểm \((x,f(x))\), giúp đọc giao điểm, đối xứng, biến thiên và các đặc trưng khác. Việc xác định miền từ điều kiện của phân thức, căn, logarit và hàm lượng giác là bước đầu tiên trước khi tính toán hoặc vẽ đồ thị. Các khái niệm này cung cấp ngôn ngữ nền tảng để học giới hạn, liên tục và đạo hàm, đồng thời giúp mô tả chính xác các quan hệ đầu vào–đầu ra trong khoa học máy tính.
