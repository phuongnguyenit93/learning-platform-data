# Hợp thành hàm và điều kiện xác định

Một bài toán thường biến đổi dữ liệu qua nhiều bước: đầu vào được chuẩn hóa, kết quả chuẩn hóa được đưa vào phép tính, rồi kết quả tiếp tục được chuyển thành dạng đầu ra. Trong toán học, chuỗi biến đổi đó được mô tả bằng **hợp thành hàm**. Để hợp thành có nghĩa, đầu ra của bước trước phải thuộc miền mà bước sau chấp nhận. Vì vậy, xác định điều kiện xác định là một phần không thể tách rời khi xây dựng hợp thành hàm.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, hàm số mô tả phép gán đầu vào với đầu ra và là công cụ để mô hình hóa phép biến đổi trong thuật toán. Bài học thuộc chương **Hàm số**, tập trung vào ký hiệu hợp thành, miền xác định của hợp thành, điều kiện tương thích giữa các hàm và cách tìm miền xác định khi biểu thức có căn, mẫu số hoặc các phép toán bị giới hạn.

Sau bài học, bạn có thể:

- Đọc và viết hợp thành `g∘f` theo đúng thứ tự thực hiện.
- Xác định điều kiện để hai hàm có thể hợp thành.
- Tìm miền xác định của hợp thành bằng cách xét miền của hàm trong và điều kiện đầu ra được hàm ngoài chấp nhận.
- Phân biệt miền xác định, đối miền và tập giá trị của hàm.
- Xử lý các điều kiện căn thức, mẫu số, logarit và hàm từng phần khi hợp thành.
- Giải thích tính kết hợp, tính không giao hoán và vai trò của hàm đồng nhất.
- Áp dụng hợp thành hàm để mô hình hóa một chuỗi xử lý trong khoa học máy tính.

## 1. Ôn lại miền xác định và đối miền

Một hàm `f:A→B` gán cho mỗi phần tử `x∈A` đúng một phần tử `f(x)∈B`.

- **Miền xác định** (domain) A là tập đầu vào được phép đưa vào hàm.
- **Đối miền** (codomain) B là tập được công bố là nơi chứa các đầu ra.
- **Tập giá trị** (image/range) `f(A)={f(x) | x∈A}` là các đầu ra thực sự đạt được; tập này là tập con của B.

Không được nhầm đối miền với tập giá trị. Ví dụ, hàm:

\[
f:\mathbb{R}\to\mathbb{R},\qquad f(x)=x^2
\]

có miền xác định là `ℝ`, đối miền là `ℝ`, nhưng tập giá trị là `[0,∞)`. Đầu ra của f không bao giờ âm dù đối miền có chứa số âm.

### Hàm toàn phần và hàm từng phần

Trong định nghĩa hàm `f:A→B`, mọi phần tử của A đều phải có đúng một đầu ra trong B. Đây là hàm toàn phần trên A.

Trong tính toán biểu thức, ta cũng thường gặp quy tắc chỉ xác định trên một phần của tập đầu vào. Ví dụ:

\[
g(x)=\frac{1}{x-2}
\]

không xác định tại `x=2`. Có thể xem g là hàm:

\[
g:\mathbb{R}\setminus\{2\}\to\mathbb{R}.
\]

Hàm như vậy là toàn phần trên miền đã giới hạn `ℝ\{2}`. Khi nói hàm từng phần, ta thường nhấn mạnh rằng quy tắc ban đầu không nhận mọi giá trị trong một tập lớn hơn, chẳng hạn toàn bộ ℝ.

Miền xác định phải được ghi rõ hoặc suy ra từ điều kiện của biểu thức. Đây là bước đầu tiên trước khi hợp thành.

## 2. Hợp thành hàm là gì?

Cho hai hàm:

\[
f:A\to B,\qquad g:B\to C.
\]

**Hợp thành** của g với f, ký hiệu `g∘f`, là hàm từ A đến C được định nghĩa bởi:

\[
\boxed{(g\circ f)(x)=g(f(x)).}
\]

Ta thực hiện f trước, sau đó dùng kết quả `f(x)` làm đầu vào của g. Vì vậy, trong ký hiệu `g∘f`, hàm ở bên phải được thực hiện trước.

Sơ đồ:

```mermaid
flowchart LR
    A[Đầu vào x thuộc A] --> B[f: A → B]
    B --> C[Giá trị f(x) thuộc B]
    C --> D[g: B → C]
    D --> E[Đầu ra g(f(x)) thuộc C]
```

Ví dụ, cho:

\[
f(x)=2x+1,\qquad g(u)=u^2.
\]

Khi đó:

\[
(g\circ f)(x)=g(2x+1)=(2x+1)^2.
\]

Ta lấy x, tính `2x+1` trước, rồi bình phương kết quả.

### Phân biệt `g∘f` và `f∘g`

Nếu cả hai hợp thành đều xác định, ta có:

\[
(g\circ f)(x)=g(f(x)),\qquad
(f\circ g)(x)=f(g(x)).
\]

Hai biểu thức thường khác nhau. Với `f(x)=2x+1` và `g(x)=x²`:

\[
(g\circ f)(x)=(2x+1)^2,
\]

trong khi:

\[
(f\circ g)(x)=2x^2+1.
\]

Tại `x=1`, giá trị lần lượt là 9 và 3. Vì vậy hợp thành hàm nói chung **không có tính giao hoán**:

\[
g\circ f\ne f\circ g.
\]

## 3. Điều kiện để hợp thành xác định

Với hai hàm toàn phần:

\[
f:A\to B,\qquad g:C\to D,
\]

ta có thể định nghĩa `g∘f` trên toàn bộ A nếu mọi đầu ra của f đều là đầu vào hợp lệ của g:

\[
\boxed{f(A)\subseteq C.}
\]

Nếu đối miền của f trùng với miền của g (`B=C`), điều kiện này tự động được thỏa mãn. Đây là cách trình bày quen thuộc:

\[
A\xrightarrow{f}B\xrightarrow{g}D,
\qquad g\circ f:A\to D.
\]

Nếu `B` không bằng `C`, hợp thành vẫn có thể xác định trên toàn A khi tập giá trị thực tế `f(A)` nằm trong C. Điều cần thiết là đầu ra thực sự của f phải được g chấp nhận.

### Khi hàm ngoài chỉ xác định trên một phần miền

Giả sử f có miền xác định A, còn g chỉ xác định trên tập C. Khi đó hợp thành chỉ xác định với những x thỏa mãn cả hai điều kiện:

1. x thuộc miền xác định của f.
2. `f(x)` thuộc miền xác định của g.

Miền xác định chính xác của hợp thành là:

\[
\boxed{D_{g\circ f}=\{x\in D_f\mid f(x)\in D_g\}.}
\]

Trong đó `D_f` và `D_g` lần lượt là miền xác định của f và g. Có thể viết tập này bằng ảnh ngược:

\[
D_{g\circ f}=D_f\cap f^{-1}(D_g),
\]

với `f⁻¹(D_g)` ở đây là ảnh ngược của tập D_g qua f, không nhất thiết là hàm ngược của f.

Nếu f và g đều là hàm toàn phần trên các miền đã khai báo và `f(D_f)⊆D_g`, hợp thành là hàm toàn phần trên `D_f`. Nếu không, miền của hợp thành là phần con được xác định bởi công thức trên.

## 4. Cách tìm miền xác định của hợp thành

Để tìm miền xác định của `g(f(x))`, hãy làm theo thứ tự:

1. Tìm điều kiện để biểu thức `f(x)` xác định.
2. Tìm miền đầu vào hợp lệ của g.
3. Thay `f(x)` vào điều kiện đầu vào của g.
4. Kết hợp điều kiện của bước 1 và bước 3.
5. Giải hệ điều kiện và viết miền xác định bằng ký hiệu tập hợp hoặc khoảng.

Không chỉ kiểm tra biểu thức ngoài g. Nếu f không xác định tại một giá trị x, hợp thành cũng không xác định tại x ngay cả khi một phép biến đổi đại số sau đó làm biểu thức trông có vẻ hợp lệ.

### Ví dụ 1: hàm bình phương rồi lấy căn

Cho:

\[
f:\mathbb{R}\to\mathbb{R},\quad f(x)=x^2-1,
\]

và:

\[
g:[0,\infty)\to\mathbb{R},\quad g(u)=\sqrt{u}.
\]

Hợp thành là:

\[
(g\circ f)(x)=\sqrt{x^2-1}.
\]

Hàm f xác định với mọi số thực. Hàm g chỉ nhận đầu vào không âm, nên cần:

\[
x^2-1\ge0
\quad\Longleftrightarrow\quad
x^2\ge1
\quad\Longleftrightarrow\quad
x\le-1\;\text{ hoặc }\;x\ge1.
\]

Vậy miền xác định của hợp thành là:

\[
D_{g\circ f}=(-\infty,-1]\cup[1,\infty).
\]

Đầu ra của hợp thành là số thực không âm.

### Ví dụ 2: căn thức rồi chia cho một biểu thức

Cho:

\[
f(x)=\sqrt{x-1},\qquad
g(u)=\frac{1}{u-2}.
\]

Ta có:

\[
(g\circ f)(x)=\frac{1}{\sqrt{x-1}-2}.
\]

Điều kiện thứ nhất từ căn thức:

\[
x-1\ge0\quad\Longleftrightarrow\quad x\ge1.
\]

Điều kiện thứ hai từ mẫu số:

\[
\sqrt{x-1}-2\ne0
\quad\Longleftrightarrow\quad
\sqrt{x-1}\ne2
\quad\Longleftrightarrow\quad x\ne5.
\]

Kết hợp hai điều kiện, miền xác định là:

\[
\boxed{D_{g\circ f}=[1,\infty)\setminus\{5\}.}
\]

Điểm `x=5` phải bị loại dù căn thức vẫn xác định tại đó, vì đầu ra của f bằng 2 và g không nhận đầu vào 2.

### Ví dụ 3: bình phương rồi lấy logarit

Cho:

\[
f(x)=x^2-4,\qquad g(u)=\ln u.
\]

Logarit tự nhiên chỉ xác định với `u>0`, nên:

\[
x^2-4>0
\quad\Longleftrightarrow\quad
x<-2\;\text{ hoặc }\;x>2.
\]

Do đó:

\[
D_{g\circ f}=(-\infty,-2)\cup(2,\infty).
\]

Hai đầu mút không được lấy vì tại `x=−2` hoặc `x=2`, đối số của logarit bằng 0.

## 5. Điều kiện xác định của các phép toán thường gặp

Khi hợp thành, biểu thức bên trong có thể được đưa vào một phép toán có miền hạn chế. Các quy tắc cơ bản trên số thực:

| Biểu thức | Điều kiện xác định |
|---|---|
| `1/h(x)` | `h(x) ≠ 0` |
| `√h(x)` | `h(x) ≥ 0` |
| `ⁿ√h(x)` với n chẵn | `h(x) ≥ 0` |
| `ⁿ√h(x)` với n lẻ | Mọi giá trị thực của `h(x)` |
| `ln(h(x))` hoặc `log(h(x))` | `h(x) > 0` |
| `arcsin(h(x))`, `arccos(h(x))` | `−1 ≤ h(x) ≤ 1` |
| `tan(h(x))` | `cos(h(x)) ≠ 0` |

Các điều kiện phải được áp dụng cho đối số sau khi thay biểu thức của hàm trong. Nếu có nhiều phép toán hạn chế, phải kết hợp tất cả điều kiện.

### Ví dụ có nhiều điều kiện cùng lúc

Xét:

\[
h(x)=\frac{\sqrt{2x+1}}{x-3}.
\]

Ta cần:

\[
2x+1\ge0\quad\Longrightarrow\quad x\ge-\frac12,
\]

và:

\[
x-3\ne0\quad\Longrightarrow\quad x\ne3.
\]

Vậy:

\[
D_h=\left[-\frac12,\infty\right)\setminus\{3\}.
\]

Nếu h là hàm trong của một hàm ngoài, ta còn phải kiểm tra thêm đầu ra h(x) có thuộc miền của hàm ngoài hay không.

## 6. Hợp thành nhiều hàm

Cho các hàm:

\[
f:A\to B,\qquad g:B\to C,\qquad h:C\to D.
\]

Ta có thể hợp thành ba hàm:

\[
(h\circ g\circ f)(x)=h(g(f(x))).
\]

Thứ tự thực hiện là f trước, g tiếp theo, rồi h. Để hợp thành xác định trên toàn A, mỗi đầu ra phải thuộc miền của bước kế tiếp.

Ví dụ, cho:

\[
f(x)=x+1,\quad g(u)=u^2,\quad h(v)=\sqrt v.
\]

Khi đó:

\[
(h\circ g\circ f)(x)=\sqrt{(x+1)^2}.
\]

Vì `(x+1)²≥0` với mọi x thực, hợp thành xác định trên toàn `ℝ`. Giá trị có thể viết là `|x+1|`, nhưng cần nhớ đây là kết quả của toàn chuỗi biến đổi.

### Hợp thành có tính kết hợp

Khi các miền và đối miền tương thích, hợp thành có tính kết hợp:

\[
\boxed{h\circ(g\circ f)=(h\circ g)\circ f.}
\]

Thật vậy, với mọi x trong miền xác định chung:

\[
\begin{aligned}
\big(h\circ(g\circ f)\big)(x)
&=h\big((g\circ f)(x)\big)\\
&=h(g(f(x)))\\
&=\big((h\circ g)\circ f\big)(x).
\end{aligned}
\]

Hai cách đặt ngoặc cho cùng một chuỗi áp dụng hàm. Tính kết hợp cho phép nhóm các bước biến đổi theo cách thuận tiện mà không thay đổi kết quả.

Tuy nhiên, khi hàm là các biểu thức từng phần, cần bảo đảm hai vế đang được xét trên cùng miền hợp lệ. Một cách nhóm ngoặc không được tự ý làm xuất hiện đầu vào mà một bước không xác định.

### Hàm đồng nhất

Với tập A, **hàm đồng nhất** `id_A:A→A` được định nghĩa:

\[
id_A(x)=x.
\]

Hàm đồng nhất không thay đổi đầu vào. Với hàm `f:A→B`:

\[
f\circ id_A=f,\qquad id_B\circ f=f.
\]

Hàm đồng nhất đóng vai trò phần tử trung hòa của phép hợp thành khi miền và đối miền phù hợp.

## 7. Hợp thành không nhất thiết khả nghịch

Một hợp thành có thể làm mất thông tin. Ví dụ, hàm bình phương `f(x)=x²` đưa cả x và −x về cùng một giá trị:

\[
f(2)=4=f(-2).
\]

Do đó f không đơn ánh trên ℝ và không có hàm ngược hai phía trên toàn ℝ. Một chuỗi hàm có thể làm mất thông tin ở một bước, nên không thể khôi phục đầu vào chỉ từ đầu ra cuối cùng.

Nếu mỗi hàm trong chuỗi đều có hàm ngược trên các miền thích hợp, ta có thể đảo thứ tự các bước để xây dựng hàm ngược của hợp thành. Với các hàm song ánh `f:A→B` và `g:B→C`:

\[
(g\circ f)^{-1}=f^{-1}\circ g^{-1}.
\]

Thứ tự đảo ngược là cần thiết: muốn quay từ C về A, ta đảo g trước rồi mới đảo f.

## 8. Rút gọn biểu thức và miền xác định ban đầu

Một phép biến đổi đại số có thể làm biểu thức ngắn hơn nhưng không tự động khôi phục những điểm đã bị loại khỏi miền xác định ban đầu.

Xét:

\[
f(x)=\frac{x^2-1}{x-1}.
\]

Phân tích tử số:

\[
f(x)=\frac{(x-1)(x+1)}{x-1}=x+1,
\]

nhưng phép rút gọn chỉ hợp lệ khi `x≠1`. Vì vậy hàm ban đầu có miền:

\[
D_f=\mathbb{R}\setminus\{1\},
\]

không phải toàn bộ ℝ. Biểu thức rút gọn `x+1` có nghĩa tại 1, nhưng hàm ban đầu không có giá trị ở đó.

Điều này cũng quan trọng khi rút gọn một hợp thành. Ví dụ, nếu một hàm trong không xác định tại x=1, biểu thức sau khi thay và rút gọn vẫn phải giữ điều kiện `x≠1`.

Một nguyên tắc an toàn là ghi miền xác định trước khi biến đổi, sau đó mang toàn bộ điều kiện ấy theo đến kết quả cuối cùng.

## 9. Ứng dụng hợp thành trong khoa học máy tính

### Chuỗi xử lý dữ liệu

Một pipeline xử lý dữ liệu có thể được mô hình hóa bằng các hàm:

\[
raw\xrightarrow{clean}cleaned
\xrightarrow{validate}valid
\xrightarrow{transform}output.
\]

Nếu `clean` nhận dữ liệu thô và trả về dữ liệu đã làm sạch, `validate` chỉ nhận dữ liệu sạch hợp lệ, còn `transform` nhận dữ liệu đã qua kiểm tra, toàn bộ quy trình là:

\[
transform\circ validate\circ clean.
\]

Điều kiện hợp thành yêu cầu đầu ra của `clean` thuộc miền đầu vào của `validate`, và đầu ra của `validate` thuộc miền đầu vào của `transform`. Nếu một bước có thể từ chối dữ liệu, cần mô hình hóa rõ kết quả lỗi hoặc giới hạn miền đầu vào của bước kế tiếp.

### Kiểu dữ liệu và hợp thành

Có thể xem kiểu đầu ra của một hàm là miền mà bước tiếp theo cần nhận. Ví dụ:

```text
parse   : Text -> ParsedRecord
validate: ParsedRecord -> ValidRecord
score   : ValidRecord -> Number
```

Chuỗi xử lý `score ∘ validate ∘ parse` hợp lệ về kiểu vì đầu ra của mỗi bước khớp với đầu vào của bước kế tiếp. Nếu `parse` trả về một kiểu khác với kiểu `validate` nhận, ta cần một bước chuyển đổi hoặc một định nghĩa hàm phù hợp trước khi hợp thành.

### Hàm có thể thất bại

Trong phần mềm, một bước xử lý có thể thất bại do dữ liệu không hợp lệ, lỗi mạng hoặc thiếu quyền. Khi đó hàm có thể được mô hình hóa là:

\[
f:A\to B\cup\{Error\},
\]

hoặc trả về một kiểu kết quả như `Result<B, Error>`. Bước tiếp theo phải được định nghĩa cho cả trường hợp thành công và trường hợp lỗi, hoặc chỉ được áp dụng khi kết quả là thành công. Việc này tương ứng với điều kiện miền của hợp thành: không được đưa một giá trị lỗi vào hàm chỉ nhận giá trị B.

### Hàm chuyển đổi đơn vị

Giả sử `c(x)=x-32` đổi nhiệt độ Fahrenheit sang độ lệch so với 32, còn `k(u)=5u/9` đổi độ lệch đó sang Celsius. Khi đó:

\[
(k\circ c)(x)=\frac{5(x-32)}{9}.
\]

Hợp thành biểu diễn toàn bộ công thức đổi Fahrenheit sang Celsius. Các hàm ở đây xác định trên số thực nên hợp thành cũng xác định trên ℝ.

## 10. Quy trình giải bài toán hợp thành và miền xác định

Khi gặp bài toán `g∘f`, hãy giải theo trình tự:

1. **Ghi từng hàm:** nêu công thức, miền xác định và đối miền nếu đã biết.
2. **Xác định thứ tự:** trong `g∘f`, tính f trước rồi mới tính g.
3. **Kiểm tra tương thích:** đầu ra của f có thuộc miền của g không?
4. **Thay biểu thức:** viết `g(f(x))` với ngoặc rõ ràng.
5. **Lập điều kiện:** kết hợp miền của f với điều kiện để `f(x)` là đầu vào hợp lệ của g.
6. **Giải điều kiện:** xử lý bất đẳng thức, mẫu số khác 0, căn thức, logarit hoặc điều kiện khác.
7. **Kiểm tra biên:** thử các điểm tại đầu mút, điểm làm mẫu số bằng 0 và các điểm bị loại.
8. **Giữ miền gốc:** sau khi rút gọn, không thêm lại các điểm đã bị loại từ biểu thức ban đầu.
9. **Kết luận:** ghi rõ công thức hợp thành cùng miền xác định của nó.

| Câu hỏi | Điều cần kiểm tra |
|---|---|
| Hàm nào được thực hiện trước? | Hàm ở bên phải của ký hiệu hợp thành |
| Đầu ra của hàm trong thuộc tập nào? | Tập giá trị thực tế hoặc đối miền đã khai báo |
| Hàm ngoài nhận đầu vào nào? | Miền xác định của hàm ngoài |
| Có mẫu số không? | Mẫu phải khác 0 |
| Có căn bậc chẵn không? | Biểu thức dưới căn không âm trên ℝ |
| Có logarit không? | Đối số phải dương trên ℝ |
| Có rút gọn không? | Giữ nguyên điều kiện miền xác định ban đầu |

## 11. Bài tập tự kiểm tra

**Bài 1 – Tính hợp thành.** Cho `f(x)=3x-2` và `g(u)=u²+1`. Tìm `(g∘f)(x)` và `(f∘g)(x)`. Chứng minh hai biểu thức không bằng nhau bằng một giá trị x cụ thể.

**Bài 2 – Điều kiện tương thích.** Cho `f:ℝ→ℝ`, `f(x)=x²+1` và `g:[1,∞)→ℝ`, `g(u)=√(u-1)`. Hợp thành `g∘f` có xác định trên toàn ℝ không? Viết công thức và miền xác định.

**Bài 3 – Căn thức.** Cho `f(x)=2x-3` và `g(u)=√u`. Tìm công thức và miền xác định của `g∘f`.

**Bài 4 – Mẫu số.** Cho `f(x)=x²` và `g(u)=1/(u-4)`. Tìm miền xác định của `g∘f`; giải thích vì sao phải loại hai giá trị của x.

**Bài 5 – Logarit.** Cho `f(x)=5-x²` và `g(u)=ln u`. Tìm miền xác định của `g∘f` và giải thích vì sao các điểm biên không được lấy.

**Bài 6 – Tính kết hợp.** Với các hàm có miền và đối miền tương thích, chứng minh `h∘(g∘f)=(h∘g)∘f` bằng cách tính hai vế tại một đầu vào tùy ý.

**Bài 7 – Miền sau rút gọn.** Xét `f(x)=(x²-9)/(x-3)`. Rút gọn biểu thức và ghi miền xác định của hàm ban đầu. Vì sao không được thêm `x=3` vào miền sau khi rút gọn?

**Bài tập tổng hợp:** Một pipeline gồm ba hàm: `clean` loại khoảng trắng ở đầu và cuối chuỗi; `parse` chuyển chuỗi thành số thực nếu chuỗi có cú pháp số hợp lệ; `reciprocal` trả về nghịch đảo của số đầu vào. Hãy mô hình hóa kiểu đầu vào và đầu ra của từng bước, viết hợp thành theo đúng thứ tự, mô tả điều kiện để toàn pipeline trả về một số thực hợp lệ và chỉ ra hai loại đầu vào khiến pipeline không thể hoàn thành. Giải thích cách biểu diễn trường hợp lỗi để bước sau không nhận nhầm một giá trị không hợp lệ.

Hợp thành hàm mô tả một chuỗi phép biến đổi bằng một biểu thức duy nhất. Khi xác định miền của chuỗi đó, hãy kiểm tra từng bước theo đúng thứ tự: đầu vào phải hợp lệ với hàm trong, rồi kết quả của hàm trong phải được hàm ngoài chấp nhận. Giữ rõ các điều kiện này giúp công thức, mô hình dữ liệu và thuật toán không sử dụng những đầu vào nằm ngoài miền xác định.
