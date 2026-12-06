# Đơn điệu, cực trị và phân tích đồ thị

Trong **Computer Science Mathematical Foundations**, giải tích một biến giúp mô tả cách một đại lượng thay đổi khi đầu vào thay đổi. Ta có thể dùng đạo hàm để xác định một hàm đang tăng hay giảm, tìm giá trị lớn nhất hoặc nhỏ nhất, và hiểu hình dạng tổng thể của đồ thị. Những kỹ thuật này xuất hiện khi tối ưu thời gian chạy, chi phí, mức sử dụng tài nguyên, ngưỡng tải và các mô hình hiệu năng.

Một hàm **đơn điệu** (monotonic function) giữ một chiều biến thiên trên một khoảng: luôn tăng hoặc luôn giảm theo nghĩa không nghiêm ngặt hay nghiêm ngặt. **Cực trị** (extrema) là các giá trị lớn nhất hoặc nhỏ nhất cục bộ hay trên toàn miền xét. **Phân tích đồ thị** (curve analysis) kết hợp dấu đạo hàm bậc nhất, đạo hàm bậc hai, giới hạn và các điểm đặc biệt để phác họa hành vi của hàm.

Bài học xây dựng các phép thử đơn điệu và cực trị, phân biệt cực trị địa phương với cực trị toàn cục, giải thích độ lõm và điểm uốn, rồi áp dụng quy trình khảo sát đồ thị vào các ví dụ đa thức và hàm hữu tỷ.

## 1. Tính đơn điệu của hàm số

Cho hàm số \(f\) xác định trên một khoảng \(I\).

- \(f\) **đồng biến** (nondecreasing) trên \(I\) nếu với mọi \(x_1<x_2\) trong \(I\):
  \[
  f(x_1)\leq f(x_2).
  \]
- \(f\) **nghịch biến** (nonincreasing) trên \(I\) nếu:
  \[
  f(x_1)\geq f(x_2).
  \]
- \(f\) **tăng nghiêm ngặt** (strictly increasing) nếu:
  \[
  x_1<x_2\implies f(x_1)<f(x_2).
  \]
- \(f\) **giảm nghiêm ngặt** (strictly decreasing) nếu:
  \[
  x_1<x_2\implies f(x_1)>f(x_2).
  \]

Đồng biến và nghịch biến cho phép hàm có đoạn phẳng; tăng nghiêm ngặt và giảm nghiêm ngặt thì không. Khi nói ngắn gọn “đơn điệu tăng” hoặc “đơn điệu giảm”, cần xác định đang dùng nghĩa không nghiêm ngặt hay nghiêm ngặt.

Một hàm có thể đơn điệu trên từng khoảng nhưng không đơn điệu trên toàn miền. Vì vậy, khi khảo sát, ta chia miền xác định tại các điểm mà dấu đạo hàm có thể thay đổi.

## 2. Đạo hàm và chiều biến thiên

Đạo hàm \(f'(x)\) biểu diễn tốc độ thay đổi tức thời của \(f\) theo \(x\). Dấu của đạo hàm cho biết chiều biến thiên:

- \(f'(x)>0\): đồ thị đi lên khi \(x\) tăng.
- \(f'(x)<0\): đồ thị đi xuống khi \(x\) tăng.
- \(f'(x)=0\): tiếp tuyến nằm ngang tại điểm đó, nếu đạo hàm tồn tại.

Định lý giá trị trung bình giải thích mối liên hệ này. Nếu \(f\) liên tục trên \([a,b]\) và khả vi trên \((a,b)\), tồn tại \(c\in(a,b)\) sao cho:

\[
f'(c)=\frac{f(b)-f(a)}{b-a}.
\]

Nếu \(f\) liên tục trên mọi đoạn con và khả vi bên trong các đoạn đó, \(f'(x)\geq0\) trên khoảng thì \(f\) không giảm trên khoảng. Nếu \(f'(x)>0\) tại mọi điểm trong khoảng, \(f\) tăng nghiêm ngặt. Tương tự, \(f'(x)\leq0\) cho hàm không tăng, còn \(f'(x)<0\) cho hàm giảm nghiêm ngặt.

Điều kiện \(f'(x)>0\) là một điều kiện đủ đơn giản để kết luận tăng nghiêm ngặt. Đạo hàm có thể bằng 0 tại một vài điểm mà hàm vẫn tăng nghiêm ngặt, ví dụ \(f(x)=x^3\).

## 3. Điểm tới hạn và điểm dừng

Một số \(c\) nằm bên trong miền xác định của \(f\) được gọi là **điểm tới hạn** (critical number) nếu:

\[
f'(c)=0
\]

hoặc đạo hàm \(f'(c)\) không tồn tại.

Nếu \(f'(c)=0\), \(c\) còn được gọi là **điểm dừng** (stationary point). Một điểm tới hạn có thể là cực đại, cực tiểu, điểm uốn có tiếp tuyến ngang hoặc không phải điểm cực trị.

Các điểm tới hạn là ứng viên cần kiểm tra khi tìm cực trị trong miền bên trong. Điểm mà hàm không xác định không phải điểm tới hạn của hàm; tuy nhiên, nó có thể chia miền xác định thành các khoảng cần khảo sát riêng.

Với bài toán trên đoạn đóng \([a,b]\), hai đầu mút \(a,b\) cũng phải được kiểm tra khi tìm giá trị lớn nhất và nhỏ nhất toàn cục, dù chúng không được gọi là điểm tới hạn theo định nghĩa nội điểm.

## 4. Cực trị địa phương và cực trị toàn cục

Một điểm \(c\) là **điểm cực đại địa phương** (local maximum point) nếu tồn tại một lân cận của \(c\) sao cho:

\[
f(x)\leq f(c)
\]

với mọi \(x\) trong miền xác định đủ gần \(c\).

Tương tự, \(c\) là **điểm cực tiểu địa phương** (local minimum point) nếu:

\[
f(x)\geq f(c)
\]

trong một lân cận của \(c\).

Nếu bất đẳng thức đúng với mọi \(x\) trong toàn bộ miền đang xét, ta có **cực đại toàn cục** (absolute/global maximum) hoặc **cực tiểu toàn cục** (absolute/global minimum).

Cần phân biệt điểm và giá trị:

- \(c\) là điểm đạt cực trị.
- \(f(c)\) là giá trị cực trị.

Một hàm có thể có nhiều điểm đạt cùng một giá trị cực đại hoặc cực tiểu toàn cục. Cực trị địa phương không nhất thiết là cực trị toàn cục.

## 5. Định lý Fermat về cực trị

Nếu \(f\) có cực trị địa phương tại một điểm bên trong miền xác định và \(f\) khả vi tại điểm đó, thì:

\[
\boxed{f'(c)=0}.
\]

Định lý này cho biết một cực trị địa phương khả vi phải là điểm dừng. Tuy nhiên, chiều ngược lại không đúng: \(f'(c)=0\) không bảo đảm có cực trị.

Ví dụ:

\[
f(x)=x^3,\qquad f'(x)=3x^2.
\]

Tại \(x=0\), đạo hàm bằng 0, nhưng hàm vẫn tăng qua điểm đó. Vì vậy \(0\) không phải cực đại hay cực tiểu.

Định lý Fermat cũng không loại bỏ các điểm mà đạo hàm không tồn tại. Hàm \(f(x)=|x|\) có cực tiểu tại \(x=0\), dù đạo hàm không tồn tại ở đó.

## 6. Tìm cực trị toàn cục trên đoạn đóng

Nếu \(f\) liên tục trên đoạn đóng \([a,b]\), định lý giá trị lớn nhất và nhỏ nhất bảo đảm \(f\) đạt cả cực đại toàn cục lẫn cực tiểu toàn cục trên đoạn đó.

Để tìm các giá trị này:

1. Tìm các điểm \(c\in(a,b)\) sao cho \(f'(c)=0\).
2. Tìm các điểm trong \((a,b)\) mà \(f'\) không tồn tại nhưng \(f\) vẫn xác định.
3. Tính \(f\) tại tất cả điểm ứng viên và tại hai đầu mút \(a,b\).
4. So sánh các giá trị: lớn nhất là cực đại toàn cục, nhỏ nhất là cực tiểu toàn cục.

Ví dụ, xét \(f(x)=x^2-2x\) trên \([0,3]\). Ta có:

\[
f'(x)=2x-2=0\implies x=1.
\]

Tính tại các ứng viên:

\[
f(0)=0,\qquad f(1)=-1,\qquad f(3)=3.
\]

Vậy giá trị nhỏ nhất toàn cục là \(-1\) tại \(x=1\), còn giá trị lớn nhất toàn cục là \(3\) tại \(x=3\).

Trên khoảng mở hoặc miền không bị chặn, hàm có thể không đạt giá trị lớn nhất hay nhỏ nhất. Chẳng hạn \(f(x)=x\) trên \((0,1)\) không đạt cực đại hoặc cực tiểu, dù cận trên và cận dưới lần lượt là 1 và 0.

## 7. Kiểm tra dấu đạo hàm bậc nhất

**Kiểm tra đạo hàm bậc nhất** (first derivative test) dùng dấu của \(f'\) ở hai phía điểm tới hạn \(c\). Với điểm mà đạo hàm không tồn tại, giả sử thêm \(f\) liên tục tại \(c\); nếu không, giá trị riêng của hàm tại \(c\) có thể tạo cực trị dù dấu đạo hàm hai phía giống nhau.

| Dấu của \(f'\) trước và sau \(c\) | Kết luận tại \(c\) |
|---|---|
| \(+\) rồi \(-\) | Cực đại địa phương |
| \(-\) rồi \(+\) | Cực tiểu địa phương |
| \(+\) rồi \(+\) | Không có cực trị theo phép thử dấu |
| \(-\) rồi \(-\) | Không có cực trị theo phép thử dấu |

Nếu dấu không đổi và hàm liên tục tại \(c\), điểm tới hạn không phải cực trị địa phương theo phép thử này. Điểm đó vẫn có thể là điểm uốn hoặc một điểm đặc biệt khác.

Ví dụ \(f(x)=x^3\) có \(f'(x)=3x^2\), dương ở cả hai phía của 0. Hàm không đổi chiều biến thiên, nên không có cực trị tại 0.

Phép thử dấu bậc nhất áp dụng được cả khi \(f'(c)\) không tồn tại, miễn là ta có thể xác định dấu đạo hàm ở hai phía của \(c\).

## 8. Kiểm tra đạo hàm bậc hai

Nếu \(f'(c)=0\) và \(f\) có đạo hàm bậc hai liên tục trong một lân cận của \(c\), **kiểm tra đạo hàm bậc hai** (second derivative test) cho kết luận:

- Nếu \(f''(c)>0\), đồ thị lõm lên quanh \(c\), nên \(c\) là cực tiểu địa phương.
- Nếu \(f''(c)<0\), đồ thị lõm xuống quanh \(c\), nên \(c\) là cực đại địa phương.
- Nếu \(f''(c)=0\), phép thử không kết luận được.

Ví dụ:

\[
f(x)=x^2,\quad f'(0)=0,\quad f''(0)=2>0.
\]

Vậy \(x=0\) là điểm cực tiểu địa phương.

Với:

\[
g(x)=-x^2,\quad g'(0)=0,\quad g''(0)=-2<0,
\]

điểm \(x=0\) là cực đại địa phương.

Nếu \(f''(c)=0\), cần quay lại kiểm tra dấu đạo hàm bậc nhất hoặc dùng cách khác. Chẳng hạn \(x^4\) có cực tiểu tại 0, còn \(x^3\) không có cực trị tại 0; cả hai đều có đạo hàm bậc nhất và bậc hai bằng 0 tại điểm đó.

## 9. Độ lõm của đồ thị

**Độ lõm** (concavity) mô tả cách độ dốc của đồ thị thay đổi.

- Nếu \(f''(x)>0\) trên một khoảng, \(f'\) tăng và đồ thị **lõm lên** (concave up).
- Nếu \(f''(x)<0\) trên một khoảng, \(f'\) giảm và đồ thị **lõm xuống** (concave down).

Có thể hình dung đồ thị lõm lên như một chiếc bát mở lên, còn đồ thị lõm xuống như một chiếc vòm mở xuống. Đây là mô tả về độ cong, không chỉ về việc hàm đang tăng hay giảm.

Một hàm có thể tăng nhưng lõm xuống, hoặc giảm nhưng lõm lên. Dấu \(f'\) quyết định chiều biến thiên; dấu \(f''\) quyết định sự thay đổi của độ dốc.

Nếu \(f''\) không tồn tại tại một điểm, ta vẫn có thể khảo sát độ lõm ở hai phía bằng dấu của \(f''\) trên các khoảng lân cận.

## 10. Điểm uốn

**Điểm uốn** (inflection point) là điểm trên đồ thị mà hàm đổi độ lõm khi đi qua điểm đó: từ lõm lên sang lõm xuống hoặc ngược lại. Thông thường, hàm cũng cần liên tục tại điểm uốn để hai nhánh của đồ thị nối qua điểm đó.

Để tìm ứng viên điểm uốn, ta thường giải:

\[
f''(x)=0
\]

và tìm các điểm trong miền xác định mà \(f''\) không tồn tại. Sau đó phải kiểm tra dấu \(f''\) ở hai phía để xác nhận độ lõm thực sự đổi.

Điều kiện \(f''(c)=0\) chỉ tạo ra ứng viên, không tự động chứng minh \(c\) là điểm uốn.

Ví dụ:

\[
f(x)=x^3,\qquad f''(x)=6x.
\]

Với \(x<0\), \(f''(x)<0\), nên đồ thị lõm xuống. Với \(x>0\), \(f''(x)>0\), nên đồ thị lõm lên. Do đó \((0,0)\) là điểm uốn.

Ngược lại, \(f(x)=x^4\) có \(f''(0)=0\), nhưng \(f''(x)=12x^2\) không đổi dấu khi qua 0. Vì vậy 0 không phải điểm uốn.

## 11. Các yếu tố khác khi phân tích đồ thị

Ngoài đơn điệu và độ lõm, một khảo sát đồ thị đầy đủ thường xem xét:

**Miền xác định:** các giá trị \(x\) mà hàm có nghĩa. Mẫu số không được bằng 0; biểu thức dưới căn bậc hai phải không âm trong số thực; đối số logarit phải dương.

**Giao điểm với trục tọa độ:** nghiệm của \(f(x)=0\) cho giao điểm với trục hoành; \(f(0)\) cho giao điểm với trục tung nếu 0 thuộc miền xác định.

**Đối xứng:** nếu \(f(-x)=f(x)\), hàm chẵn và đồ thị đối xứng qua trục tung. Nếu \(f(-x)=-f(x)\), hàm lẻ và đồ thị đối xứng qua gốc tọa độ.

**Giới hạn và tiệm cận:** giới hạn tại điểm biên hoặc vô cực mô tả hành vi gần các vùng mà đồ thị có thể tiến sát một đường.

- Tiệm cận đứng \(x=a\) có thể xuất hiện nếu \(f(x)\to+\infty\) hoặc \(-\infty\) khi \(x\to a\) từ ít nhất một phía phù hợp.
- Tiệm cận ngang \(y=L\) xuất hiện nếu:
  \[
  \lim_{x\to+\infty}f(x)=L
  \quad\text{hoặc}\quad
  \lim_{x\to-\infty}f(x)=L.
  \]
- Tiệm cận xiên \(y=mx+b\) có thể được xét khi \(f(x)-(mx+b)\to0\) ở một phía vô cực.

Một đồ thị có thể có tiệm cận khác nhau ở hai phía vô cực. Không phải mọi hàm đều có tiệm cận.

## 12. Quy trình phân tích đồ thị

Có thể khảo sát một hàm theo trình tự sau:

1. **Tìm miền xác định:** ghi rõ các điểm bị loại hoặc các khoảng hợp lệ.
2. **Tìm giao điểm và đối xứng:** giải \(f(x)=0\), tính \(f(0)\) nếu có, kiểm tra tính chẵn/lẻ.
3. **Tính đạo hàm bậc nhất:** rút gọn \(f'(x)\), tìm nghiệm và các điểm không khả vi thuộc miền xác định.
4. **Lập bảng dấu \(f'\):** chia miền thành các khoảng và xác định tăng/giảm.
5. **Xác định cực trị:** dùng đổi dấu của \(f'\), hoặc dùng kiểm tra đạo hàm bậc hai khi đủ điều kiện.
6. **Tính đạo hàm bậc hai:** tìm khoảng lõm lên/lõm xuống và ứng viên điểm uốn.
7. **Kiểm tra điểm uốn:** xác nhận dấu \(f''\) đổi qua điểm ứng viên.
8. **Xét giới hạn và tiệm cận:** khảo sát gần điểm loại khỏi miền và khi \(x\to\pm\infty\).
9. **Xét đầu mút:** nếu miền khảo sát là đoạn đóng, tính giá trị tại hai đầu mút khi tìm cực trị toàn cục.
10. **Tổng hợp:** kết hợp các thông tin thành mô tả nhất quán hoặc phác họa đồ thị.

Bảng dấu nên chia tại tất cả nghiệm của \(f'\), điểm \(f'\) không tồn tại và điểm cần xét về miền xác định. Không được bỏ qua một điểm chỉ vì đạo hàm không bằng 0 ở đó.

## 13. Ví dụ đầy đủ: hàm bậc ba

Xét:

\[
f(x)=x^3-3x.
\]

**Bước 1 — Miền xác định và giao điểm.**

Miền xác định là \(\mathbb R\). Ta phân tích:

\[
f(x)=x(x^2-3),
\]

nên các giao điểm với trục hoành là:

\[
x=-\sqrt3,\quad 0,\quad \sqrt3.
\]

**Bước 2 — Đạo hàm bậc nhất.**

\[
f'(x)=3x^2-3=3(x-1)(x+1).
\]

Các điểm tới hạn là \(x=-1\) và \(x=1\).

Bảng dấu:

| Khoảng | \((-\infty,-1)\) | \((-1,1)\) | \((1,+\infty)\) |
|---|---:|---:|---:|
| Dấu \(f'(x)\) | \(+\) | \(-\) | \(+\) |
| Biến thiên | Tăng | Giảm | Tăng |

Do \(f'\) đổi từ dương sang âm tại \(-1\), hàm đạt cực đại địa phương:

\[
f(-1)=(-1)^3-3(-1)=2.
\]

Do \(f'\) đổi từ âm sang dương tại \(1\), hàm đạt cực tiểu địa phương:

\[
f(1)=1-3=-2.
\]

**Bước 3 — Độ lõm và điểm uốn.**

\[
f''(x)=6x.
\]

- Với \(x<0\), \(f''(x)<0\): đồ thị lõm xuống.
- Với \(x>0\), \(f''(x)>0\): đồ thị lõm lên.

Độ lõm đổi khi qua \(x=0\), và \(f(0)=0\), nên \((0,0)\) là điểm uốn.

**Bước 4 — Hành vi ở vô cực.**

\[
\lim_{x\to-\infty}f(x)=-\infty,\qquad
\lim_{x\to+\infty}f(x)=+\infty.
\]

Hàm không có cực đại hoặc cực tiểu toàn cục trên \(\mathbb R\), dù có hai cực trị địa phương.

## 14. Ví dụ đầy đủ: hàm hữu tỷ và tiệm cận ngang

Xét:

\[
g(x)=\frac{x}{x^2+1}.
\]

**Miền xác định:** vì \(x^2+1>0\) với mọi \(x\), miền xác định là \(\mathbb R\).

**Đạo hàm:**

\[
g'(x)=\frac{(x^2+1)-2x^2}{(x^2+1)^2}
=\frac{1-x^2}{(x^2+1)^2}.
\]

Mẫu số luôn dương, nên dấu đạo hàm phụ thuộc vào \(1-x^2\):

- \(g'(x)<0\) khi \(x<-1\).
- \(g'(x)>0\) khi \(-1<x<1\).
- \(g'(x)<0\) khi \(x>1\).

Do đó \(x=-1\) là điểm cực tiểu địa phương và \(x=1\) là điểm cực đại địa phương:

\[
g(-1)=-\frac12,\qquad
g(1)=\frac12.
\]

**Tiệm cận ngang:**

\[
\lim_{x\to\pm\infty}\frac{x}{x^2+1}=0.
\]

Vì vậy \(y=0\) là tiệm cận ngang ở cả hai phía vô cực. Hàm có cực tiểu toàn cục \(-1/2\) và cực đại toàn cục \(1/2\), đạt lần lượt tại \(-1\) và \(1\).

Đạo hàm bậc hai là:

\[
g''(x)=\frac{2x(x^2-3)}{(x^2+1)^3}.
\]

Mẫu số dương. Dấu của \(g''\) thay đổi tại các nghiệm \(-\sqrt3,0,\sqrt3\), nên cả ba điểm đều là hoành độ điểm uốn. Các điểm trên đồ thị là:

\[
\left(-\sqrt3,-\frac{\sqrt3}{4}\right),\quad
(0,0),\quad
\left(\sqrt3,\frac{\sqrt3}{4}\right).
\]

Ví dụ này kết hợp đơn điệu, cực trị, độ lõm, điểm uốn và tiệm cận trong cùng một khảo sát.

## 15. Tối ưu hóa một hàm mục tiêu

Nhiều bài toán khoa học máy tính có thể được mô hình hóa bằng hàm mục tiêu một biến:

\[
C(x)=\text{chi phí khi chọn tham số }x.
\]

Ta muốn tìm \(x\) để \(C(x)\) nhỏ nhất hoặc lớn nhất trong miền cho phép. Đạo hàm giúp xác định điểm dừng, còn miền ràng buộc và các đầu mút giúp chọn nghiệm tối ưu toàn cục.

Ví dụ, một mô hình chi phí đơn giản là:

\[
C(x)=x^2-8x+20,\qquad 0\leq x\leq6.
\]

Ta có:

\[
C'(x)=2x-8.
\]

Điểm dừng \(x=4\) nằm trong miền. Vì:

\[
C''(x)=2>0,
\]

đây là cực tiểu địa phương. Kiểm tra cả hai đầu mút:

\[
C(0)=20,\quad C(4)=4,\quad C(6)=8.
\]

Vậy \(x=4\) cho chi phí nhỏ nhất toàn cục trên miền \([0,6]\).

Trong thực tế, hàm mục tiêu có thể không khả vi ở mọi điểm, có nhiều biến hoặc có ràng buộc phức tạp. Khi đó cần mở rộng sang tối ưu nhiều biến, tối ưu lồi hoặc các phương pháp số; kết quả của giải tích một biến vẫn là nền tảng để hiểu độ dốc và điều kiện cực trị.

## 16. Ứng dụng trong khoa học máy tính

### Phân tích chi phí và hiệu năng

Một mô hình \(T(n)\) liên tục có thể xấp xỉ thời gian chạy theo kích thước đầu vào. Đạo hàm dương cho biết thời gian tăng theo kích thước trong khoảng đang xét; đạo hàm âm có thể biểu thị vùng mà tăng tài nguyên đầu vào làm giảm chi phí trong mô hình.

### Chọn tham số cấu hình

Nếu \(C(x)\) biểu diễn chi phí theo một tham số như kích thước batch, số luồng hoặc mức cache, cực trị của \(C\) gợi ý cấu hình tốt. Cần kiểm tra miền khả thi và các đầu mút, vì cấu hình thực tế bị ràng buộc.

### Ngưỡng và độ nhạy

Đạo hàm cho biết mức thay đổi gần đúng của đầu ra khi đầu vào thay đổi nhỏ. Nếu \(|f'(x)|\) lớn, đầu ra nhạy với thay đổi của \(x\); nếu gần 0, đầu ra ít nhạy tại vùng đó. Đạo hàm bậc hai cho biết độ nhạy đang tăng hay giảm.

### Học máy

Hàm mất mát theo một tham số có thể được phân tích bằng đạo hàm để tìm điểm dừng và hiểu độ cong. Cực tiểu địa phương, cực tiểu toàn cục và độ lõm là các khái niệm quan trọng khi nghiên cứu tối ưu hóa.

### Độ tin cậy của mô hình

Một hàm mô tả xác suất thành công hoặc tỷ lệ lỗi theo tải có thể tăng, giảm hoặc đạt cực trị. Phân tích đồ thị giúp xác định vùng hoạt động ổn định và vùng mà chất lượng suy giảm.

## 17. Lưu ý khi dùng mô hình liên tục cho dữ liệu rời rạc

Trong thuật toán, kích thước đầu vào \(n\), số luồng hoặc số tác vụ thường là số nguyên. Đạo hàm được định nghĩa cho hàm biến thực, nên khi dùng giải tích ta thường xây dựng một mô hình liên tục hoặc một phép nội suy để xấp xỉ hành vi.

Kết quả đạo hàm cho biết xu hướng của mô hình liên tục. Nó không tự động chứng minh tính đơn điệu của dãy giá trị tại số nguyên, cũng không bảo đảm điểm tối ưu thực là một lựa chọn nguyên hợp lệ.

Nếu cần chọn \(n\) nguyên trong một miền hữu hạn, hãy kiểm tra các số nguyên gần nghiệm tối ưu liên tục cùng các đầu mút hợp lệ. Với dãy rời rạc, hiệu sai phân:

\[
\Delta f(n)=f(n+1)-f(n)
\]

là công cụ trực tiếp để kiểm tra tăng giảm giữa các chỉ số liên tiếp.

## 18. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Kết luận hàm tăng chỉ từ một vài giá trị mẫu | Cần chứng minh trên cả khoảng, thường bằng dấu đạo hàm hoặc định nghĩa. |
| Nghĩ \(f'(c)=0\) luôn là cực trị | Điểm dừng có thể là điểm uốn hoặc không phải cực trị. |
| Bỏ qua điểm đạo hàm không tồn tại | Nếu hàm xác định tại đó, điểm vẫn có thể là điểm tới hạn hoặc cực trị. |
| Nhầm cực trị địa phương với toàn cục | Cần so sánh trên toàn miền; trên đoạn đóng phải xét cả đầu mút. |
| Dùng kiểm tra đạo hàm bậc hai khi \(f''(c)=0\) rồi kết luận | Trường hợp này không kết luận được; dùng kiểm tra dấu bậc nhất hoặc phương pháp khác. |
| Cho rằng \(f''(c)=0\) chứng minh có điểm uốn | Phải xác nhận độ lõm đổi qua điểm. |
| Nhầm dấu \(f'\) với dấu \(f''\) | \(f'\) quyết định tăng/giảm; \(f''\) quyết định độ lõm. |
| Quên miền xác định khi lập bảng dấu | Chia khoảng tại cả điểm bị loại khỏi miền và điểm tới hạn phù hợp. |
| Cho rằng hàm trên khoảng mở luôn đạt cực trị toàn cục | Hàm có thể chỉ tiến tới cận mà không đạt được. |
| Bỏ qua đầu mút khi tối ưu trên đoạn | Cực trị toàn cục có thể đạt tại đầu mút. |
| Dùng nghiệm tối ưu thực trực tiếp cho biến nguyên | Cần kiểm tra các giá trị nguyên khả thi lân cận và biên. |
| Xem đồ thị phác họa là bằng chứng | Đồ thị hỗ trợ trực giác; kết luận cần dựa vào định nghĩa, đạo hàm và giới hạn. |

## 19. Tự kiểm tra

**Câu 1.** Nếu \(f'(x)>0\) trên một khoảng thì hàm có tính chất gì?

**Gợi ý:** Hàm tăng nghiêm ngặt trên khoảng đó.

**Câu 2.** Điểm tới hạn là gì?

**Gợi ý:** Điểm thuộc miền xác định tại đó đạo hàm bằng 0 hoặc không tồn tại.

**Câu 3.** Định lý Fermat nói gì về cực trị địa phương tại điểm khả vi bên trong miền?

**Gợi ý:** Đạo hàm tại điểm đó phải bằng 0.

**Câu 4.** Dấu đạo hàm đổi từ âm sang dương cho biết điều gì?

**Gợi ý:** Cực tiểu địa phương.

**Câu 5.** Nếu \(f'(c)=0\) và \(f''(c)<0\), kết luận gì khi phép thử đạo hàm bậc hai áp dụng được?

**Gợi ý:** \(c\) là điểm cực đại địa phương.

**Câu 6.** Vì sao \(f''(c)=0\) chưa đủ để kết luận \(c\) là điểm uốn?

**Gợi ý:** Cần kiểm tra độ lõm có đổi dấu qua \(c\) hay không.

**Câu 7.** Khi tìm cực trị toàn cục trên đoạn đóng, cần kiểm tra những điểm nào?

**Gợi ý:** Các điểm tới hạn bên trong và hai đầu mút của đoạn.

**Câu 8.** Khi mô hình chi phí liên tục nhưng tham số thực tế phải là số nguyên, vì sao không thể chọn ngay nghiệm tối ưu thực?

**Gợi ý:** Nghiệm thực có thể không hợp lệ trong miền nguyên; cần kiểm tra các số nguyên lân cận và các đầu mút khả thi.

**Câu 9.** Đạo hàm bậc nhất và bậc hai lần lượt cho biết điều gì?

**Gợi ý:** Bậc nhất cho chiều biến thiên; bậc hai cho độ lõm và sự thay đổi độ dốc.

## 20. Kết nối với các chủ đề tiếp theo

Đạo hàm biến câu hỏi “hàm thay đổi thế nào?” thành việc xét dấu và giải các phương trình. Từ đó ta xác định các khoảng đơn điệu, tìm điểm cực trị, phân tích độ lõm và phát hiện điểm uốn. Kết hợp với miền xác định, giới hạn, tiệm cận và đầu mút, ta có thể mô tả hình dạng tổng thể của đồ thị.

Trong khoa học máy tính, các công cụ này hỗ trợ tối ưu chi phí, phân tích hiệu năng, chọn tham số, nghiên cứu hàm mất mát và đánh giá độ nhạy. Khi giải một bài toán, hãy xác định miền trước, lập bảng dấu đạo hàm, phân biệt cực trị địa phương/toàn cục và xác nhận mọi kết luận bằng các giả định thích hợp.
