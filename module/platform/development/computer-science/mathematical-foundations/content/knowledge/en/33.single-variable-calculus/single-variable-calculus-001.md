# Hàm số thực, miền xác định và đồ thị

Một công thức như \(x^2\), \(1/x\) hoặc \(\sqrt{x-1}\) chưa nói hết về một hàm số. Cần biết đầu vào được phép thuộc tập nào, mỗi đầu vào được gán đầu ra gì và đầu ra thuộc tập đích nào.

Trong giải tích một biến, ta dùng hàm số thực để mô tả quan hệ giữa một đại lượng đầu vào và một đại lượng đầu ra. Miền xác định quyết định những phép tính nào có ý nghĩa; đồ thị giúp nhìn sự biến thiên, nghiệm và các giới hạn của mô hình.

Bài học này xây dựng cách đọc một hàm số thực, tìm miền xác định từ công thức, phân biệt tập đích với tập giá trị và diễn giải đồ thị. Các khái niệm đó cũng là nền tảng để phân tích một mô hình tính toán trước khi áp dụng giới hạn, đạo hàm hoặc tích phân.

## 1. Hàm số thực là một quy tắc gán giá trị duy nhất

Một hàm số thực của một biến thực có thể được viết:

\[
\boxed{f:D\longrightarrow\mathbb R,\qquad x\longmapsto f(x),}
\]

trong đó \(D\subseteq\mathbb R\) là miền xác định. Với **mỗi** \(x\in D\), hàm phải gán **đúng một** số thực \(f(x)\).

Hai yêu cầu này khác nhau:

- Mọi đầu vào thuộc \(D\) đều phải có đầu ra.
- Một đầu vào không được có hai đầu ra khác nhau.

Nhiều đầu vào có thể cho cùng một đầu ra. Chẳng hạn \(f(x)=x^2\) thỏa \(f(2)=f(-2)=4\), nhưng vẫn là một hàm số.

### 1.1. Biến số, giá trị và ký hiệu

Trong \(f(x)=x^2+1\):

| Ký hiệu | Ý nghĩa |
|---|---|
| \(f\) | Hàm số, tức quy tắc cùng thông tin về miền |
| \(x\) | Một đầu vào tổng quát |
| \(f(x)\) | Giá trị đầu ra tại đầu vào đó |
| \(f(3)=10\) | Kết quả thay một đầu vào cụ thể |

Chữ dùng làm biến có thể thay đổi. Các cách viết \(f(x)=x^2+1\) và \(f(t)=t^2+1\) mô tả cùng một quy tắc nếu cùng miền xác định và tập đích.

Không đồng nhất \(f\) với một giá trị cụ thể \(f(x)\). Trong lập trình, có thể liên tưởng \(f\) là một phép tính có hợp đồng đầu vào, còn \(f(3)\) là kết quả của một lần áp dụng phép tính đó.

### 1.2. Khi một quan hệ không phải một hàm y theo x

Quan hệ:

\[
x^2+y^2=1
\]

mô tả một đường tròn. Với \(-1<x<1\), thường có hai giá trị:

\[
y=\sqrt{1-x^2},
\qquad y=-\sqrt{1-x^2}.
\]

Vì vậy toàn bộ đường tròn không là đồ thị của một hàm \(y=f(x)\). Mỗi nửa trên hoặc nửa dưới, được xác định bằng một công thức và miền \([-1,1]\), lại là đồ thị của một hàm.

## 2. Miền xác định, tập đích và tập giá trị

Có thể viết tổng quát hơn:

\[
f:D\longrightarrow C,
\qquad D,C\subseteq\mathbb R.
\]

Ba tập cần phân biệt là:

| Tập | Ký hiệu | Vai trò |
|---|---|---|
| Miền xác định | \(D\) | Các đầu vào được phép dùng |
| Tập đích | \(C\) | Tập được công bố chứa các đầu ra |
| Tập giá trị | \(f(D)\) | Các đầu ra thực sự đạt được |

Theo định nghĩa:

\[
\boxed{f(D)=\{f(x):x\in D\}\subseteq C.}
\]

Trong bài này, thuật ngữ “tập giá trị” luôn chỉ \(f(D)\), để tránh nhầm với tập đích.

### Ví dụ bình phương

Với:

\[
f:\mathbb R\to\mathbb R,
\qquad f(x)=x^2,
\]

miền xác định và tập đích đều là \(\mathbb R\), nhưng tập giá trị là \([0,+\infty)\). Không có đầu vào thực nào cho đầu ra âm.

Nếu viết cùng quy tắc thành:

\[
g:\mathbb R\to[0,+\infty),\qquad g(x)=x^2,
\]

tập đích đã được chọn nhỏ hơn và trùng tập giá trị. Hai cách khai báo có cùng các cặp đầu vào–đầu ra, nhưng khác thông tin tập đích.

Nếu hạn chế đầu vào:

\[
h:[0,2]\to\mathbb R,\qquad h(x)=x^2,
\]

thì tập giá trị là \([0,4]\). Cùng một biểu thức đại số không buộc miền xác định hay tập giá trị phải giống nhau.

### 2.1. Miền tự nhiên và miền do bài toán quy định

**Miền xác định tự nhiên** của một biểu thức là tập các số thực tại đó mọi phép tính trong biểu thức có nghĩa trên số thực.

Tuy nhiên, bài toán có thể quy định một miền nhỏ hơn. Nếu \(s(t)=t^2\) mô tả một đại lượng theo thời gian kể từ lúc bắt đầu, mô hình có thể chỉ xét \(t\ge0\), dù công thức tính được với mọi số thực.

Khi đề bài đã nêu miền, dùng miền đã nêu. Khi chỉ cho công thức và yêu cầu tìm miền xác định, thông thường cần tìm miền tự nhiên, đồng thời đọc các ràng buộc ngữ cảnh nếu có.

## 3. Ký hiệu các tập số thường dùng

Các miền thường được viết bằng khoảng hoặc hợp các khoảng:

| Ký hiệu | Điều kiện tương ứng |
|---|---|
| \((a,b)\) | \(a<x<b\) |
| \([a,b]\) | \(a\le x\le b\) |
| \([a,b)\) | \(a\le x<b\) |
| \((a,b]\) | \(a<x\le b\) |
| \((a,+\infty)\) | \(x>a\) |
| \((-\infty,b]\) | \(x\le b\) |

Dấu ngoặc vuông cho biết đầu mút được lấy, dấu ngoặc tròn cho biết không lấy. Các ký hiệu \(+\infty,-\infty\) không là số thực và luôn đi với ngoặc tròn.

Ví dụ:

\[
\mathbb R\setminus\{2\}
=(-\infty,2)\cup(2,+\infty).
\]

Phép giao \(D_1\cap D_2\) biểu diễn việc phải thỏa đồng thời hai điều kiện. Phép hợp \(D_1\cup D_2\) dùng khi đầu vào được phép thuộc một trong hai tập.

Phân biệt ký hiệu \((a,b)\) khi là khoảng số thực với \((a,b)\) khi là một điểm có hai tọa độ; ngữ cảnh sẽ cho biết cách đọc.

## 4. Các điều kiện xác định cơ bản

Miền xác định được tìm bằng cách kiểm tra từng phép tính, rồi kết hợp các điều kiện.

| Biểu thức | Điều kiện trên số thực |
|---|---|
| Đa thức | Mọi \(x\in\mathbb R\) |
| \(u(x)/v(x)\) | Các phần có nghĩa và \(v(x)\ne0\) |
| \(\sqrt{u(x)}\) | \(u(x)\ge0\) |
| Căn bậc chẵn của \(u(x)\) | \(u(x)\ge0\) |
| Căn bậc lẻ của \(u(x)\) | Mọi giá trị thực của \(u(x)\) |
| \(\ln u(x)\) | \(u(x)>0\) |
| \(\log_a u(x)\) | \(a>0\), \(a\ne1\), \(u(x)>0\) |
| \(\sin x,\cos x\) | Mọi \(x\in\mathbb R\) |
| \(\tan x\) | \(\cos x\ne0\) |

Nếu căn hoặc log xuất hiện ở mẫu, còn phải thêm điều kiện mẫu khác 0. Ví dụ \(1/\sqrt{x}\) yêu cầu \(x>0\), còn \(1/\ln x\) yêu cầu \(x>0\) và \(x\ne1\).

Với lũy thừa \(x^\alpha\), miền phụ thuộc loại số mũ và quy ước sử dụng. Chẳng hạn \(x^2\) xác định trên mọi số thực, \(x^{-1}\) loại 0, còn \(x^{1/2}\) theo căn bậc hai thực cần \(x\ge0\). Không dùng một điều kiện chung thiếu ngữ cảnh cho mọi số mũ.

### 4.1. Quy trình tìm miền

1. Liệt kê những phép toán có ràng buộc: mẫu số, căn chẵn, log và các hàm có miền riêng.
2. Viết điều kiện cho từng phần.
3. Giải các phương trình hoặc bất phương trình cần thiết.
4. Lấy giao của mọi điều kiện phải thỏa đồng thời.
5. Kiểm tra các điểm biên có được lấy hay không.

Việc thế một số giá trị thử có thể giúp kiểm tra, nhưng không thay cho việc xác định toàn bộ miền.

## 5. Ví dụ tìm miền xác định

### 5.1. Căn ở tử và phân thức

Cho:

\[
f(x)=\frac{\sqrt{x-1}}{x-3}.
\]

Điều kiện là:

\[
x-1\ge0,
\qquad x-3\ne0.
\]

Suy ra:

\[
\boxed{D_f=[1,3)\cup(3,+\infty).}
\]

Điểm 1 được lấy vì căn bằng 0 vẫn có nghĩa và mẫu khác 0. Điểm 3 bị loại vì mẫu bằng 0.

### 5.2. Kết hợp căn và log ở mẫu

Cho:

\[
g(x)=\frac{\sqrt{2x-1}}{\ln(4-x)}.
\]

Cần đồng thời:

\[
2x-1\ge0,
\qquad4-x>0,
\qquad\ln(4-x)\ne0.
\]

Hai điều kiện đầu cho \(x\ge1/2\), \(x<4\). Điều kiện cuối tương đương \(4-x\ne1\), tức \(x\ne3\). Do đó:

\[
\boxed{D_g=[1/2,3)\cup(3,4).}
\]

Điểm 4 không được lấy vì log của 0 không xác định trên số thực, chứ không chỉ vì vấn đề chia cho 0.

### 5.3. Một phân thức nằm dưới căn

Cho:

\[
h(x)=\sqrt{\frac{x-1}{x+2}}.
\]

Điều kiện:

\[
x\ne-2,
\qquad\frac{x-1}{x+2}\ge0.
\]

Các mốc cần xét là \(-2\) và 1. Phân thức dương khi cả tử và mẫu cùng dấu, bằng 0 khi tử bằng 0 và mẫu khác 0:

| Khoảng hoặc điểm | Dấu của phân thức | Được lấy? |
|---|---|---|
| \(x<-2\) | Dương | Có |
| \(x=-2\) | Không xác định | Không |
| \(-2<x<1\) | Âm | Không |
| \(x=1\) | Bằng 0 | Có |
| \(x>1\) | Dương | Có |

Vì vậy:

\[
\boxed{D_h=(-\infty,-2)\cup[1,+\infty).}
\]

Không bắt tử và mẫu đều không âm: trường hợp cả hai âm cũng làm thương dương.

## 6. Rút gọn công thức không tự khôi phục điểm bị loại

Xét:

\[
f(x)=\frac{x^2-1}{x-1}.
\]

Miền tự nhiên là \(\mathbb R\setminus\{1\}\). Khi \(x\ne1\), có thể rút gọn:

\[
f(x)=\frac{(x-1)(x+1)}{x-1}=x+1.
\]

Nhưng phép chia chỉ hợp lệ khi \(x-1\ne0\). Do đó biểu thức rút gọn mô tả:

\[
f(x)=x+1\quad\text{trên }\mathbb R\setminus\{1\}.
\]

Nếu đặt một hàm mới \(g:\mathbb R\to\mathbb R\), \(g(x)=x+1\), thì \(g(1)=2\), còn \(f(1)\) không được định nghĩa. Hai hàm có miền khác nhau.

Đồ thị của \(f\) là đường thẳng \(y=x+1\) bỏ điểm \((1,2)\). Tập giá trị là \(\mathbb R\setminus\{2\}\), vì đầu vào duy nhất có thể cho giá trị 2 đã bị loại.

Có thể chủ động định nghĩa thêm giá trị tại 1 để tạo một hàm mở rộng, nhưng đó là một thao tác định nghĩa mới. Việc rút gọn đại số không tự làm thao tác ấy.

## 7. Tổng, tích, thương và hàm hợp

### 7.1. Các phép toán giữa hai hàm

Nếu \(f,g\) có các miền \(D_f,D_g\), thì các quy tắc tự nhiên là:

\[
D_{f+g}=D_f\cap D_g,
\qquad D_{fg}=D_f\cap D_g,
\]

\[
\boxed{D_{f/g}=\{x\in D_f\cap D_g:g(x)\ne0\}.}
\]

Các công thức này xét việc thực hiện các phép toán trên những hàm đã cho. Sau khi rút gọn, phải giữ các ràng buộc miền đã có.

### 7.2. Miền của hàm hợp

Với:

\[
(f\circ g)(x)=f(g(x)),
\]

đầu tiên \(g(x)\) phải tính được, sau đó kết quả phải là đầu vào hợp lệ của \(f\). Vì vậy:

\[
\boxed{D_{f\circ g}
=\{x\in D_g:g(x)\in D_f\}.}
\]

### Ví dụ đổi thứ tự làm đổi miền

Đặt:

\[
f(t)=\sqrt t,\qquad D_f=[0,+\infty),
\]

\[
g(x)=x^2-4,\qquad D_g=\mathbb R.
\]

Khi đó:

\[
(f\circ g)(x)=\sqrt{x^2-4}
\]

có miền \(( -\infty,-2]\cup[2,+\infty)\), vì \(x^2-4\ge0\).

Ngược lại:

\[
(g\circ f)(x)=(\sqrt x)^2-4=x-4
\]

chỉ có miền \([0,+\infty)\), do phải thực hiện \(\sqrt x\) trước. Viết kết quả thành \(x-4\) không mở rộng miền của phép hợp đã cho sang các số âm.

## 8. Hàm cho bởi nhiều công thức

Một hàm từng phần có thể dùng các công thức khác nhau trên những phần khác nhau của miền:

\[
f(x)=
\begin{cases}
x+1,&x<0,\\
x^2,&0\le x\le2.
\end{cases}
\]

Miền xác định là:

\[
D_f=(-\infty,0)\cup[0,2]=(-\infty,2].
\]

Ví dụ:

\[
f(-2)=-1,\qquad f(0)=0,\qquad f(2)=4.
\]

Giá trị tại 0 phải dùng nhánh thứ hai vì điều kiện của nhánh đầu là \(x<0\), không gồm 0. Hàm không có giá trị tại \(x=3\) vì không nhánh nào áp dụng.

Khi đọc hàm từng phần, cần kiểm tra:

- Các điều kiện có bao phủ miền được khai báo không?
- Công thức trên mỗi nhánh có xác định trên phần miền đó không?
- Nếu hai nhánh cùng áp dụng tại một điểm, chúng có cho cùng giá trị không?

Nếu hai nhánh áp dụng đồng thời mà cho hai đầu ra khác nhau, quy tắc chưa xác định một hàm hợp lệ tại điểm đó. Nếu một điểm thuộc miền đã khai báo nhưng không có nhánh áp dụng, định nghĩa còn thiếu.

## 9. Đồ thị là tập các cặp đầu vào–đầu ra

Đồ thị của \(f:D\to\mathbb R\) là:

\[
\boxed{\operatorname{Graph}(f)
=\{(x,f(x)):x\in D\}\subseteq\mathbb R^2.}
\]

Trục ngang thường biểu diễn đầu vào \(x\); trục đứng biểu diễn đầu ra \(y=f(x)\).

Từ đồ thị đầy đủ:

- Chiếu các điểm xuống trục ngang để thu miền xác định.
- Chiếu các điểm sang trục đứng để thu tập giá trị.
- Tại một đầu vào thuộc miền, đọc độ cao của điểm đồ thị để thu giá trị hàm.

Tập đích không thể luôn suy ra chỉ từ hình vẽ. Chẳng hạn đồ thị \(y=x^2\) không cho biết người định nghĩa chọn tập đích là \(\mathbb R\) hay \([0,+\infty)\).

### 9.1. Kiểm tra đường thẳng đứng

Một tập điểm là đồ thị của một hàm theo \(x\) nếu mỗi đường thẳng đứng cắt tập đó tại nhiều nhất một điểm. Khi đã khai báo miền \(D\), đường thẳng đứng qua mỗi \(x\in D\) phải cắt đúng một điểm.

Đường tròn không vượt qua phép kiểm tra này. Đường thẳng đứng \(x=0\) cắt đường tròn đơn vị tại \((0,1)\) và \((0,-1)\).

### 9.2. Điểm đặc, điểm rỗng và giới hạn cửa sổ vẽ

Một điểm đặc thường biểu thị điểm được lấy; một vòng tròn rỗng biểu thị điểm không được lấy. Chẳng hạn đồ thị phân thức đã rút gọn ở phần trước cần một điểm rỗng tại \((1,2)\).

Nếu hình chỉ vẽ trong cửa sổ \(-5\le x\le5\), không được kết luận miền xác định chỉ là \([-5,5]\). Phần bị cắt khỏi cửa sổ có thể vẫn tồn tại. Phải kết hợp hình với công thức, chú thích và miền được khai báo.

## 10. Ví dụ đọc đồ thị của một hàm có miền bị hạn chế

Xét:

\[
f:[-2,2]\to\mathbb R,\qquad f(x)=x^2.
\]

Một số giá trị:

| \(x\) | \(-2\) | \(-1\) | 0 | 1 | 2 |
|---|---:|---:|---:|---:|---:|
| \(f(x)\) | 4 | 1 | 0 | 1 | 4 |

Hình dưới vẽ đúng phần đồ thị theo miền đã khai báo; hai đầu mút được lấy.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 300" role="img" aria-labelledby="parabola-title parabola-desc">
  <title id="parabola-title">Đồ thị y bằng x bình phương trên đoạn từ âm hai đến hai</title>
  <desc id="parabola-desc">Một cung parabol có đỉnh tại gốc tọa độ, hai đầu mút đặc tại âm hai, bốn và hai, bốn. Miền xác định là đoạn âm hai đến hai, tập giá trị là đoạn không đến bốn.</desc>
  <rect width="360" height="300" fill="#ffffff"/>
  <g stroke="#dbe2ea" stroke-width="1">
    <path d="M80 50V250M130 50V250M230 50V250M280 50V250M80 50H280M80 100H280M80 150H280M80 200H280"/>
  </g>
  <g stroke="#334155" stroke-width="1.5" fill="none">
    <path d="M45 250H325M180 275V25M320 246L325 250L320 254M176 30L180 25L184 30"/>
  </g>
  <path d="M80 50Q180 450 280 50" fill="none" stroke="#2563eb" stroke-width="3"/>
  <g fill="#2563eb">
    <circle cx="80" cy="50" r="4"/><circle cx="280" cy="50" r="4"/><circle cx="180" cy="250" r="3"/>
  </g>
  <g fill="#334155" font-family="sans-serif" font-size="13" text-anchor="middle">
    <text x="80" y="270">−2</text><text x="130" y="270">−1</text><text x="169" y="270">0</text><text x="230" y="270">1</text><text x="280" y="270">2</text>
    <text x="165" y="204">1</text><text x="165" y="154">2</text><text x="165" y="104">3</text><text x="165" y="54">4</text>
    <text x="337" y="254">x</text><text x="195" y="24">y</text>
    <text x="268" y="24" fill="#2563eb">y = x², x ∈ [−2,2]</text>
  </g>
</svg>

Ta đọc được:

\[
D_f=[-2,2],\qquad f(D_f)=[0,4].
\]

Giá trị nhỏ nhất bằng 0, đạt tại \(x=0\). Giá trị lớn nhất bằng 4, đạt tại cả \(x=-2\) và \(x=2\).

Nếu đổi miền thành \((-2,2)\), tập giá trị trở thành \([0,4)\): giá trị 4 không còn đạt được. Nếu dùng toàn bộ \(\mathbb R\), tập giá trị là \([0,+\infty)\). Cùng hình dạng công thức nhưng thay miền có thể làm thay đổi cực trị và đầu mút tập giá trị.

## 11. Những thông tin thường đọc từ đồ thị

### 11.1. Giao với trục và nghiệm

Giao điểm với trục hoành là các điểm \((x,0)\) có \(x\in D\) và \(f(x)=0\). Nghiệm phải thuộc miền xác định.

Giao điểm với trục tung chỉ tồn tại nếu \(0\in D\); khi đó là \((0,f(0))\). Hàm \(f(x)=1/x\) không có giao điểm với trục tung vì 0 không thuộc miền.

Khi giải một phương trình sau biến đổi đại số, cần loại các ứng viên không thuộc miền ban đầu. Việc làm mất mẫu hoặc bình phương có thể tạo điều kiện hoặc nghiệm cần kiểm tra lại.

### 11.2. Dấu của hàm

Đồ thị nằm trên trục hoành khi \(f(x)>0\), nằm dưới khi \(f(x)<0\), nằm trên trục khi \(f(x)=0\).

Ví dụ \(f(x)=x^2-1\) dương khi \(x<-1\) hoặc \(x>1\), âm khi \(-1<x<1\), bằng 0 tại \(x=\pm1\).

Một điểm đồ thị không được lấy vẫn phải được tôn trọng khi viết tập nghiệm của bất phương trình. Không tô kín một lỗ chỉ vì đường vẽ xung quanh có cùng dấu.

### 11.3. Tăng và giảm

Trên một khoảng \(I\subseteq D\), hàm **tăng nghiêm ngặt** nếu:

\[
x_1<x_2\implies f(x_1)<f(x_2)
\qquad\text{với mọi }x_1,x_2\in I.
\]

Hàm **giảm nghiêm ngặt** nếu bất đẳng thức đầu ra đảo chiều. Nếu dùng \(\le\) thay cho \(<\), ta nói không giảm; nếu dùng \(\ge\), ta nói không tăng.

Hàm \(x^2\) giảm nghiêm ngặt trên \((-\infty,0]\), tăng nghiêm ngặt trên \([0,+\infty)\), nhưng không tăng hay giảm nghiêm ngặt trên toàn \(\mathbb R\).

Một vài điểm mẫu có vẻ đi lên chưa là chứng minh hàm tăng trên toàn khoảng. Định nghĩa đòi hỏi so sánh mọi cặp đầu vào theo thứ tự; các công cụ giải tích sau này giúp kiểm tra điều đó hiệu quả hơn.

### 11.4. Bị chặn và đạt giá trị biên

Hàm bị chặn trên nếu có một số \(M\) sao cho \(f(x)\le M\) với mọi \(x\in D\). Có cận trên không nhất thiết có một đầu vào đạt cận đó.

Ví dụ \(f(x)=x\) trên \((0,1)\) có mọi giá trị nhỏ hơn 1, nhưng không có giá trị lớn nhất. Trên \([0,1]\), hàm đạt giá trị lớn nhất 1 tại đầu vào 1.

Điểm mở hoặc đóng ở biên miền vì thế có thể làm thay đổi kết luận về giá trị lớn nhất, nhỏ nhất.

## 12. Các họ hàm và biến đổi đồ thị cơ bản

Một số họ hàm thường gặp trong giải tích và mô hình hóa:

| Họ hàm | Ví dụ | Đặc điểm miền điển hình |
|---|---|---|
| Tuyến tính theo nghĩa đồ thị đường thẳng | \(ax+b\) | Mọi số thực |
| Đa thức | \(x^3-2x+1\) | Mọi số thực |
| Phân thức | \(1/(x-2)\) | Loại các nghiệm của mẫu |
| Căn | \(\sqrt x\) | \([0,+\infty)\) |
| Giá trị tuyệt đối | \(|x|\) | Mọi số thực |
| Mũ | \(e^x\) | Mọi số thực; đầu ra dương |
| Logarit | \(\ln x\) | \((0,+\infty)\) |
| Lượng giác | \(\sin x,\cos x\) | Mọi số thực; đầu ra trong \([-1,1]\) |

Trong đại số tuyến tính, tên “ánh xạ tuyến tính” yêu cầu thêm \(b=0\) đối với biểu thức \(ax+b\). Cách gọi đường thẳng trong khảo sát đồ thị không nên làm mờ khác biệt đó.

### 12.1. Dịch chuyển và phản xạ

Nếu biết đồ thị \(y=f(x)\), có thể suy ra:

| Hàm mới | Biến đổi hình học |
|---|---|
| \(f(x)+k\) | Dịch lên \(k\) nếu \(k>0\) |
| \(f(x-h)\) | Dịch sang phải \(h\) nếu \(h>0\) |
| \(-f(x)\) | Đối xứng qua trục hoành |
| \(f(-x)\) | Đối xứng qua trục tung |
| \(a f(x)\), \(a>0\) | Nhân độ cao với \(a\) |
| \(f(bx)\), \(b>0\) | Nhân khoảng cách ngang với \(1/b\) |

Miền cũng phải biến đổi. Nếu \(f\) có miền \(D\), hàm \(f(x-h)\) có miền \(\{x:x-h\in D\}\), không nhất thiết vẫn là \(D\).

Ví dụ:

\[
g(x)=\sqrt{x-2}+1
\]

là đồ thị căn bậc hai dịch sang phải 2 và lên 1. Miền là \([2,+\infty)\), tập giá trị là \([1,+\infty)\).

Hàm:

\[
h(x)=-2(x-1)^2+3
\]

có đỉnh \((1,3)\), mở xuống, miền \(\mathbb R\), tập giá trị \((-\infty,3]\).

### 12.2. Đối xứng cần xét cả miền

Hàm chẵn cần miền đối xứng qua 0 và thỏa \(f(-x)=f(x)\). Đồ thị đối xứng qua trục tung. Hàm lẻ cần miền đối xứng qua 0 và thỏa \(f(-x)=-f(x)\); đồ thị đối xứng qua gốc.

Các ví dụ quen thuộc trên toàn \(\mathbb R\) là \(x^2\) chẵn, \(x^3\) lẻ. Nhưng hàm \(x^2\) với miền chỉ \([0,+\infty)\) không được gọi là hàm chẵn trên miền đó: miền không đối xứng qua 0.

## 13. Tìm tập giá trị và nhận biết hàm ngược

Miền xác định hỏi “được đưa gì vào”, còn tập giá trị hỏi “có thể nhận được gì ra”. Việc tìm hai tập thường đòi hỏi lập luận khác nhau.

### 13.1. Dùng bất đẳng thức và khả năng đạt được

Với:

\[
f(x)=(x-1)^2+2,\qquad D=\mathbb R,
\]

ta có \(f(x)\ge2\). Để kết luận tập giá trị là \([2,+\infty)\), còn cần biết mọi \(y\ge2\) đều đạt được. Thật vậy, chọn:

\[
x=1+\sqrt{y-2}
\]

thì \(f(x)=y\). Do đó:

\[
f(\mathbb R)=[2,+\infty).
\]

Chỉ tìm một cận dưới chưa đủ chứng minh toàn bộ các giá trị phía trên cận đều xuất hiện, nhất là khi miền bị hạn chế hoặc không liền khoảng.

### 13.2. Hạn chế miền để có hàm ngược

Hàm \(f:\mathbb R\to[0,+\infty)\), \(f(x)=x^2\), không có hàm ngược trên toàn miền vì đầu ra 4 đến từ cả 2 và \(-2\).

Nếu hạn chế thành \(g:[0,+\infty)\to[0,+\infty)\), \(g(x)=x^2\), mỗi đầu ra có đúng một đầu vào tương ứng. Hàm ngược là:

\[
g^{-1}(y)=\sqrt y.
\]

Ký hiệu hàm ngược \(g^{-1}\) không có nghĩa là nghịch đảo số học \(1/g\). Hai biểu thức \(\sqrt x\) và \(1/x^2\) có ý nghĩa và miền khác nhau.

Về đồ thị, hàm một–một có mỗi đường thẳng ngang cắt nhiều nhất một điểm. Khi hàm ngược tồn tại trên tập giá trị, đổi vai trò đầu vào và đầu ra tương ứng phản xạ đồ thị qua đường \(y=x\).

## 14. Liên hệ với mô hình tính toán

### 14.1. Miền của mô hình có thể là rời rạc

Một mô hình chi phí \(T(n)=n^2\) có thể chỉ nhận kích thước đầu vào \(n\in\mathbb N\). Đồ thị của mô hình gốc là các điểm rời rạc, không phải toàn bộ parabol trên số thực.

Đôi khi mở rộng công thức sang biến thực giúp phân tích tăng trưởng hoặc dùng giải tích. Cần nói rõ đó là một hàm mở rộng phục vụ phân tích, không làm kích thước dữ liệu trở thành mọi số thực.

Tương tự, mô hình có \(\log n\) phải quy định \(n>0\); nếu cần giá trị tại \(n=0\), phải có một định nghĩa riêng thích hợp, không thế trực tiếp vào log.

### 14.2. Hàm toán học và hàm số trong chương trình

Một chương trình dùng số dấu phẩy động có tập giá trị biểu diễn hữu hạn và quy tắc xử lý lỗi riêng. Phép chia cho 0, căn của số âm hoặc log ngoài miền có thể trả mã lỗi hay một giá trị đặc biệt, tùy môi trường.

Các ký hiệu như giá trị không phải số hoặc vô cực của một hệ thống số học máy tính không tự trở thành phần tử của \(\mathbb R\) trong định nghĩa hàm đang xét. Cần phân biệt hợp đồng toán học với hành vi triển khai.

Ví dụ với \(f(x)=\sqrt{x-1}/(x-3)\), một hợp đồng tính toán có thể được viết:

```text
input: x thuộc miền số thực được mô hình hóa
kiểm tra x >= 1
kiểm tra x khác 3
return sqrt(x - 1) / (x - 3)
```

Trong tính toán gần đúng, còn cần quan tâm giá trị rất gần 3 có thể làm đầu ra lớn hoặc nhạy. Điều đó là một vấn đề số học khác với việc xác định miền chính xác: miền chỉ loại đúng điểm 3.

### 14.3. Bảng mẫu và hình vẽ không thay thế định nghĩa

Một công cụ vẽ lấy hữu hạn điểm rồi nối chúng có thể bỏ sót lỗ, điểm gián đoạn hoặc hành vi trên khoảng rất nhỏ. Chẳng hạn biểu thức rút gọn \((x^2-1)/(x-1)\) có thể trông giống đường thẳng kín nếu điểm bị loại không được chú thích.

Vì vậy nên dùng công thức và miền để xác định hàm, dùng bảng và đồ thị để quan sát, rồi dùng lập luận toán học để kết luận. Đồ thị có giá trị trực quan nhưng không tự chứng minh các mệnh đề về mọi đầu vào.

## 15. Những lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Chỉ đưa công thức là đã mô tả hết hàm | Cần đọc miền xác định và tập đích đã cho. |
| Một hàm không được có hai đầu vào cùng đầu ra | Điều bị cấm là một đầu vào có hai đầu ra khác nhau. |
| Tập đích luôn bằng tập giá trị | Tập giá trị chỉ cần là tập con của tập đích. |
| Căn bậc hai yêu cầu biểu thức dưới căn > 0 | Tại căn ở tử hoặc đứng riêng, giá trị bằng 0 vẫn được phép. |
| Log cho phép đối số bằng 0 | Đối số phải dương nghiêm ngặt. |
| Rút gọn mẫu làm điểm bị loại xuất hiện trở lại | Phải giữ miền của biểu thức hoặc phép toán ban đầu. |
| Miền hàm hợp là giao hai miền | Phải kiểm tra đầu ra hàm trong thuộc miền của hàm ngoài. |
| Cửa sổ đồ thị chính là miền xác định | Hình có thể chỉ hiển thị một phần của đồ thị. |
| Một cận trên luôn là giá trị lớn nhất | Cận có thể không đạt được. |
| Công thức chẵn tự động tạo hàm chẵn trên mọi miền | Miền cũng phải đối xứng qua 0. |
| Hàm ngược là 1/f | Hàm ngược đảo vai trò đầu vào và đầu ra. |
| Các điểm mẫu xác nhận tính tăng trên toàn miền | Định nghĩa yêu cầu mọi cặp đầu vào thích hợp. |

## 16. Bài tập tự kiểm tra

### Bài 1: Phân biệt ba tập

Cho \(f:[-1,2]\to\mathbb R\), \(f(x)=x^2\). Xác định miền, tập đích và tập giá trị.

**Đối chiếu:** Miền là \([-1,2]\), tập đích là \(\mathbb R\), tập giá trị là \([0,4]\). Điểm \(x=0\) cho giá trị nhỏ nhất, còn \(x=2\) cho giá trị lớn nhất.

### Bài 2: Căn và mẫu

Tìm miền tự nhiên của \(f(x)=\sqrt{5-x}/(x+1)\).

**Đối chiếu:** Cần \(x\le5\), \(x\ne-1\). Miền là \((-\infty,-1)\cup(-1,5]\).

### Bài 3: Log ở mẫu

Tìm miền của \(g(x)=1/\ln(x+2)\).

**Đối chiếu:** Cần \(x+2>0\) và \(x+2\ne1\), nên \(D_g=(-2,-1)\cup(-1,+\infty)\).

### Bài 4: Điểm bị loại sau rút gọn

Với \(h(x)=(x^2-4)/(x-2)\), tìm miền và tập giá trị. Điểm nào bị bỏ khỏi đường thẳng rút gọn?

**Đối chiếu:** Trên \(x\ne2\), \(h(x)=x+2\). Miền là \(\mathbb R\setminus\{2\}\), tập giá trị là \(\mathbb R\setminus\{4\}\). Điểm bị bỏ là \((2,4)\).

### Bài 5: Một cung tròn

Tìm miền và tập giá trị của \(f(x)=\sqrt{9-x^2}\) theo miền tự nhiên.

**Đối chiếu:** Điều kiện \(9-x^2\ge0\) cho miền \([-3,3]\). Đầu ra không âm, lớn nhất bằng 3 tại 0, nhỏ nhất bằng 0 tại \(\pm3\); tập giá trị là \([0,3]\).

### Bài 6: Đọc nhánh tại biên

Với hàm từng phần \(f(x)=x+1\) khi \(x<0\), \(f(x)=x^2\) khi \(0\le x\le2\), hãy tính \(f(0)\), \(f(-1)\) và cho biết \(f(3)\) có được định nghĩa không.

**Đối chiếu:** \(f(0)=0\), \(f(-1)=0\); \(f(3)\) không được định nghĩa trong hàm đã cho.

### Bài 7: Đổi thứ tự hàm hợp

Cho \(f(x)=\sqrt x\), \(g(x)=x^2-1\), với các miền tự nhiên. Tìm miền của \(f\circ g\) và \(g\circ f\).

**Đối chiếu:** \(f\circ g=\sqrt{x^2-1}\) có miền \((-\infty,-1]\cup[1,+\infty)\). Còn \(g\circ f=x-1\) theo phép hợp đã cho chỉ có miền \([0,+\infty)\).

### Bài 8: Đọc kết luận từ hình vẽ

Một phần mềm vẽ đường \(y=x^2\) trong cửa sổ \(-2\le x\le2\). Chỉ từ cửa sổ đó, có thể kết luận miền xác định là \([-2,2]\) không?

**Đối chiếu:** Không. Phải biết miền đã được khai báo hay hình chỉ bị cắt để hiển thị. Nếu hàm được định nghĩa trên \(\mathbb R\), cửa sổ không thay đổi miền đó.

## 17. Những điều cần nắm vững

Một hàm số gán đúng một đầu ra cho mỗi đầu vào trong miền xác định. Tập đích là tập được công bố chứa đầu ra; tập giá trị là những đầu ra thực sự đạt được. Công thức, miền và ngữ cảnh phải được đọc cùng nhau.

Tìm miền xác định là kiểm tra mọi phép toán có nghĩa và lấy giao các điều kiện cần thiết. Khi rút gọn hoặc ghép hàm, phải giữ các điều kiện đầu vào đã có; công thức đơn giản hơn không tự bổ sung những điểm từng bị loại.

Đồ thị là tập các cặp \((x,f(x))\), giúp đọc giá trị, nghiệm, dấu và sự biến thiên. Một hình hữu hạn hay một bảng mẫu chỉ thể hiện một phần thông tin. Cách dùng đáng tin cậy là xác định hàm và miền trước, quan sát đồ thị sau, rồi lập luận để xác nhận các kết luận về toàn bộ miền.