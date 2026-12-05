# Hàm số, miền xác định, đối miền và tập ảnh

Hàm số là một quy tắc gán mỗi đầu vào trong một tập xác định đúng một đầu ra thuộc một tập đích. Để mô tả một hàm đầy đủ, ta cần nêu **miền xác định**, **đối miền** và quy tắc ánh xạ. Tập các giá trị đầu ra thực sự nhận được gọi là **tập ảnh**. Đối miền và tập ảnh có liên quan nhưng không nhất thiết bằng nhau.

Những khái niệm này là nền tảng để mô hình hóa phép tính, dữ liệu và quan hệ trong khoa học máy tính. Chúng giúp xác định đầu vào hợp lệ, giới hạn kết quả có thể xuất hiện, phân tích tính đơn ánh/toàn ánh và hiểu vì sao một kiểu dữ liệu đầu ra có thể cho phép nhiều giá trị hơn những giá trị chương trình thực sự tạo ra.

## 1. Hàm số là một ánh xạ đơn trị

Cho hai tập hợp `A` và `B`. Một hàm `f` từ `A` đến `B` là một quan hệ thỏa mãn điều kiện: với mỗi phần tử `x ∈ A`, tồn tại **đúng một** phần tử `y ∈ B` sao cho `y = f(x)`.

Ta ký hiệu:

\[
f:A\rightarrow B.
\]

Trong ký hiệu này:

- `A` là miền xác định (*domain*).
- `B` là đối miền (*codomain*).
- `f` là quy tắc ánh xạ.
- `f(x)` là giá trị của hàm tại đầu vào `x`.

Điều kiện “đúng một” bao gồm hai yêu cầu:

1. **Tồn tại:** mọi `x ∈ A` đều phải có một đầu ra trong `B`.
2. **Duy nhất:** một đầu vào không được gán đồng thời hai đầu ra khác nhau.

Nhiều đầu vào khác nhau có thể cùng cho một đầu ra. Ví dụ, `f(x)=x²` có `f(2)=4` và `f(-2)=4`. Điều này không vi phạm định nghĩa hàm, vì mỗi đầu vào riêng lẻ vẫn có đúng một kết quả.

Một quan hệ như `R = {(1,a),(1,b),(2,c)}` không phải là hàm từ `{1,2}` đến `{a,b,c}` vì đầu vào `1` được ghép với hai đầu ra khác nhau. Quan hệ `{(1,a),(2,a)}` lại là một hàm trên miền `{1,2}`: hai đầu vào cùng ánh xạ tới `a` là hoàn toàn hợp lệ.

## 2. Miền xác định (domain)

Miền xác định của hàm là tập hợp tất cả đầu vào mà hàm được định nghĩa. Trong ký hiệu `f:A→B`, miền xác định là `A`.

Ví dụ:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=x^2.
\]

Ở đây miền xác định là toàn bộ số thực `ℝ`, vì bình phương được xác định với mọi số thực.

Với biểu thức:

\[
g(x)=\frac{1}{x-2},
\]

nếu xét trên số thực thì mẫu số không được bằng 0. Miền xác định tự nhiên của biểu thức là:

\[
D_g=\mathbb{R}\setminus\{2\}.
\]

Ta có thể định nghĩa:

\[
g:\mathbb{R}\setminus\{2\}\rightarrow\mathbb{R},
\qquad g(x)=\frac{1}{x-2}.
\]

Nếu đề bài quy định miền xác định nhỏ hơn miền tự nhiên, ta phải dùng miền đã quy định. Chẳng hạn, cùng công thức `x²` nhưng hàm có miền `[0,+∞)` là một hàm khác với hàm có miền `ℝ`, dù công thức tính giống nhau.

Miền xác định không chỉ là những giá trị mà ta tình cờ thử trong chương trình. Nó là tập đầu vào mà đặc tả yêu cầu hàm xử lý. Khi thiết kế thuật toán, cần phân biệt đầu vào hợp lệ với dữ liệu ngoài miền.

## 3. Đối miền (codomain)

Đối miền là tập đích được công bố trong định nghĩa hàm. Nếu:

\[
f:A\rightarrow B,
\]

thì `B` là đối miền. Theo định nghĩa, mọi giá trị `f(x)` phải thuộc `B`, nhưng không bắt buộc mọi phần tử của `B` đều được hàm tạo ra.

Ví dụ:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=x^2.
\]

Đối miền là `ℝ`. Tuy nhiên, `f(x)` không bao giờ âm, nên các số âm thuộc đối miền nhưng không phải giá trị đầu ra của hàm.

Đối miền là một phần của đặc tả hàm, không thể suy ra chỉ từ công thức. Nếu đổi đối miền từ `ℝ` thành `[0,+∞)`, ta có một ánh xạ được mô tả khác:

\[
f_1:\mathbb{R}\rightarrow\mathbb{R},\quad f_1(x)=x^2,
\]

\[
f_2:\mathbb{R}\rightarrow[0,+\infty),\quad f_2(x)=x^2.
\]

Hai hàm có cùng miền và cùng quy tắc tính, nhưng đối miền khác nhau. Sự khác biệt này ảnh hưởng đến tính toàn ánh, như sẽ thấy ở phần sau.

## 4. Tập ảnh (image/range)

Tập ảnh của hàm `f:A→B` là tập gồm tất cả các giá trị mà hàm thực sự nhận được khi đầu vào chạy qua miền `A`:

\[
\boxed{f(A)=\operatorname{Im}(f)=\{f(x)\mid x\in A\}}.
\]

Theo định nghĩa:

\[
f(A)\subseteq B.
\]

Tập ảnh luôn là tập con của đối miền. Nó bằng đối miền khi và chỉ khi hàm là toàn ánh.

Với hàm bình phương:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=x^2,
\]

ta có:

\[
\operatorname{Im}(f)=[0,+\infty).
\]

Mọi số thực không âm đều là bình phương của căn bậc hai của nó, còn không có số thực âm nào là bình phương của một số thực. Vì vậy, tập ảnh là `[0,+∞)`, nhỏ hơn đối miền `ℝ`.

### Ví dụ với tập hữu hạn

Cho:

\[
A=\{1,2,3,4\},\qquad B=\{a,b,c,d\}
\]

và hàm `f:A→B` được định nghĩa bởi:

\[
f(1)=a,\quad f(2)=a,\quad f(3)=c,\quad f(4)=c.
\]

Khi đó:

- Miền xác định: `A = {1,2,3,4}`.
- Đối miền: `B = {a,b,c,d}`.
- Tập ảnh: `f(A) = {a,c}`.

Hai phần tử `b` và `d` thuộc đối miền nhưng không thuộc tập ảnh. Hai đầu vào `1` và `2` cùng ánh xạ tới `a`; hai đầu vào `3` và `4` cùng ánh xạ tới `c`.

| Đầu vào `x` | `f(x)` |
|---:|---|
| 1 | a |
| 2 | a |
| 3 | c |
| 4 | c |

## 5. Phân biệt miền xác định, đối miền và tập ảnh

Ba khái niệm trả lời ba câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ký hiệu trong `f:A→B` |
|---|---|---|
| Miền xác định | Những đầu vào nào được phép? | `A` |
| Đối miền | Đầu ra được quy định thuộc tập nào? | `B` |
| Tập ảnh | Những đầu ra nào thực sự xuất hiện? | `f(A) ⊆ B` |

Có thể ghi nhớ bằng ví dụ hàm bình phương trên số thực:

\[
\underbrace{\mathbb{R}}_{\text{miền xác định}}
\xrightarrow{\quad x\mapsto x^2\quad}
\underbrace{\mathbb{R}}_{\text{đối miền}},
\qquad
\underbrace{[0,+\infty)}_{\text{tập ảnh}}.
\]

Một cách hiểu sai thường gặp là gọi toàn bộ đối miền là tập ảnh. Điều này chỉ đúng khi hàm toàn ánh. Cũng không nên gọi miền xác định là “tập các kết quả”; đó là tập đầu vào.

## 6. Ảnh của một tập con và tiền ảnh

Ngoài tập ảnh của toàn bộ miền, ta còn có thể xét ảnh của một tập con `S ⊆ A`:

\[
f(S)=\{f(x)\mid x\in S\}.
\]

Ví dụ, với `f(x)=x²` và `S=[-2,1]`, ta có:

\[
f(S)=[0,4].
\]

Tiền ảnh của một tập con `T ⊆ B` là tập các đầu vào được ánh xạ vào `T`:

\[
f^{-1}(T)=\{x\in A\mid f(x)\in T\}.
\]

Ví dụ, với `f(x)=x²`, miền `ℝ` và `T=[1,4]`:

\[
f^{-1}([1,4])=[-2,-1]\cup[1,2].
\]

Ký hiệu `f⁻¹(T)` ở đây là **tiền ảnh của tập `T`**. Tiền ảnh luôn được xác định với mọi tập con `T` của đối miền, ngay cả khi `f` không có hàm ngược. Không được nhầm tiền ảnh với hàm ngược `f⁻¹:B→A`, vốn chỉ tồn tại như một hàm khi `f` là song ánh.

## 7. Tập ảnh và tính đơn ánh, toàn ánh

Hai tính chất thường dùng để mô tả quan hệ giữa đầu vào, đầu ra và tập ảnh là đơn ánh và toàn ánh.

### Đơn ánh (injective)

Hàm `f:A→B` là đơn ánh nếu hai đầu vào khác nhau không thể có cùng đầu ra. Dạng logic tương đương là:

\[
\forall x_1,x_2\in A,\quad
f(x_1)=f(x_2)\Rightarrow x_1=x_2.
\]

Ví dụ, `f(x)=2x` từ `ℝ` đến `ℝ` là đơn ánh. Hàm `f(x)=x²` từ `ℝ` đến `ℝ` không đơn ánh vì `f(2)=f(-2)` nhưng `2≠-2`.

### Toàn ánh (surjective)

Hàm `f:A→B` là toàn ánh nếu mọi phần tử của đối miền đều được ít nhất một đầu vào ánh xạ tới:

\[
\forall y\in B,\quad\exists x\in A,\quad f(x)=y.
\]

Điều này tương đương với:

\[
f(A)=B.
\]

Hàm bình phương `f:ℝ→ℝ` không toàn ánh vì không có đầu vào thực nào tạo ra một số âm. Nhưng hàm:

\[
g:\mathbb{R}\rightarrow[0,+\infty),\qquad g(x)=x^2
\]

là toàn ánh vì mọi số thực không âm đều có căn bậc hai thực.

### Song ánh (bijective)

Hàm vừa đơn ánh vừa toàn ánh là song ánh. Khi đó mỗi phần tử của đối miền có đúng một tiền ảnh. Hàm song ánh có hàm ngược từ đối miền về miền xác định.

Ví dụ:

\[
h:[0,+\infty)\rightarrow[0,+\infty),\qquad h(x)=x^2
\]

là song ánh. Hàm ngược là `h⁻¹(y)=√y`.

## 8. Vì sao đối miền là một phần của định nghĩa hàm?

Đối miền không chỉ là một tập ghi thêm cho đủ ký hiệu. Nó ảnh hưởng đến câu hỏi hàm có toàn ánh hay không và hàm ngược có thể có miền đích nào.

Xét cùng công thức `x²`:

| Hàm | Miền xác định | Đối miền | Tập ảnh | Toàn ánh? |
|---|---|---|---|---|
| `f(x)=x²` | `ℝ` | `ℝ` | `[0,+∞)` | Không |
| `g(x)=x²` | `ℝ` | `[0,+∞)` | `[0,+∞)` | Có |
| `h(x)=x²` | `[0,+∞)` | `[0,+∞)` | `[0,+∞)` | Có |

`g` và `h` đều toàn ánh, nhưng chỉ `h` đơn ánh. Vì thế `h` song ánh và có hàm ngược; `g` không có hàm ngược là một hàm từ `[0,+∞)` về `ℝ` vì một đầu ra dương có hai tiền ảnh đối nhau.

Khi đặc tả một API hoặc phép biến đổi dữ liệu, việc nêu kiểu đầu ra rộng hơn tập giá trị thực tế có thể là chủ ý. Chẳng hạn một hàm có thể trả về kiểu `Number` nhưng trong điều kiện hiện tại chỉ tạo ra số không âm. Đối miền biểu diễn những giá trị được phép theo hợp đồng; tập ảnh mô tả những giá trị thực sự có thể xuất hiện từ quy tắc và miền đầu vào.

## 9. Biểu diễn hàm trong khoa học máy tính

Hàm toán học là một ánh xạ trừu tượng. Trong chương trình, ta có thể biểu diễn nó bằng phương thức, lambda, bảng ánh xạ hoặc cấu trúc dữ liệu, nhưng phải kiểm tra cách biểu diễn có giữ đúng điều kiện của hàm hay không.

### Bảng ánh xạ trên miền hữu hạn

Với miền hữu hạn, có thể lưu một hàm bằng bảng cặp đầu vào–đầu ra. Ví dụ:

```java
Map<Integer, String> names = Map.of(
    1, "An",
    2, "An",
    3, "Bình",
    4, "Bình"
);
```

Nếu miền xác định được công bố là `{1,2,3,4}`, bảng trên biểu diễn hàm có tập ảnh `{"An", "Bình"}`. Đối miền có thể là một tập tên rộng hơn, chẳng hạn `String`, nên không phải mọi chuỗi đều thuộc tập ảnh.

Một `Map<K,V>` thường bảo đảm mỗi khóa có tối đa một giá trị tại một thời điểm. Để biểu diễn một hàm toàn phần từ tập `A`, còn phải bảo đảm mọi khóa thuộc `A` đều có ánh xạ. Nếu thiếu khóa, cấu trúc đang biểu diễn một hàm từng phần trên các khóa đã có, hoặc cần một quy ước xử lý giá trị thiếu.

### Hàm thuần và kiểu dữ liệu

Một hàm thuần trong lập trình thường được hiểu là hàm trả kết quả xác định theo đầu vào và không gây tác động phụ quan sát được. Ý tưởng này gần với việc mô tả một ánh xạ toán học, nhưng chữ ký kiểu chưa đủ chứng minh hàm thực sự toàn phần hoặc không có tác động phụ.

Ví dụ với Java:

```java
import java.util.function.Function;

Function<Integer, Integer> square = x -> x * x;
```

Chữ ký `Function<Integer, Integer>` cho biết đầu vào và đầu ra đều có kiểu `Integer`. Nó chưa nói miền xác định toán học là tất cả số nguyên, cũng chưa bảo đảm mọi giá trị đầu vào đều được xử lý bình thường: phép toán có thể tràn số theo ngữ nghĩa `int` khi dùng kiểu nguyên thủy, hoặc hàm có thể ném ngoại lệ tùy cách triển khai. Muốn mô hình hóa chính xác, cần nêu miền hợp lệ và hành vi với giá trị ngoài miền.

### Hàm từng phần và hàm toàn phần

Hàm toán học `f:A→B` theo định nghĩa là toàn phần trên `A`: mọi phần tử trong miền đều có đầu ra. Một quy tắc chỉ được định nghĩa trên một phần miền là hàm từng phần nếu xét trên miền rộng hơn.

Ví dụ `1/x` không được xác định tại `x=0`. Ta có hai cách mô tả rõ ràng:

- Định nghĩa hàm toàn phần trên `ℝ\{0}` với đối miền `ℝ\{0}`.
- Giữ miền ứng dụng rộng hơn nhưng mô hình hóa kết quả bằng kiểu có thể biểu thị thất bại, chẳng hạn `Optional<Double>` trong Java.

Điều quan trọng là không âm thầm xem một quy tắc không có kết quả ở một đầu vào là hàm toàn phần trên miền chứa đầu vào đó.

## 10. Cách xác định miền, đối miền và tập ảnh

Khi gặp một hàm, có thể làm theo trình tự:

1. **Xác định đầu vào:** biến đại diện cho đối tượng nào và những giá trị nào được phép?
2. **Kiểm tra quy tắc:** với mỗi đầu vào hợp lệ, quy tắc có tạo ra đúng một kết quả không?
3. **Chọn đối miền:** kết quả được quy định thuộc tập nào theo đặc tả?
4. **Tìm tập ảnh:** xác định tất cả kết quả có thể nhận được khi đầu vào chạy trên toàn miền.
5. **So sánh ảnh và đối miền:** nếu bằng nhau, hàm toàn ánh; nếu ảnh là tập con thực sự, hàm không toàn ánh.
6. **Kiểm tra tính đơn ánh:** xem hai đầu vào khác nhau có thể tạo cùng đầu ra không.
7. **Kiểm tra hàm ngược:** chỉ kết luận có hàm ngược trên toàn đối miền khi hàm song ánh.

Với hàm số thực, việc tìm tập ảnh có thể cần giải phương trình `y=f(x)` hoặc phân tích miền giá trị của biểu thức. Với miền hữu hạn, có thể liệt kê các đầu vào và gom các kết quả phân biệt.

## 11. Những nhầm lẫn thường gặp

**Nhầm đối miền với tập ảnh.** Đối miền là tập đích được chỉ định; tập ảnh chỉ gồm giá trị thực sự đạt được. Tập ảnh luôn là tập con của đối miền, và chỉ bằng đối miền khi hàm toàn ánh.

**Cho rằng mỗi đầu ra chỉ có một đầu vào.** Định nghĩa hàm yêu cầu mỗi đầu vào có đúng một đầu ra. Nhiều đầu vào có thể cùng ánh xạ tới một đầu ra; điều ngược lại chỉ đúng với hàm đơn ánh.

**Chỉ nêu công thức mà không nêu miền.** Công thức `1/(x-2)` cần loại `x=2` khỏi miền thực. Công thức giống nhau trên các miền khác nhau có thể định nghĩa các hàm khác nhau.

**Cho rằng kiểu trả về xác định chính xác tập ảnh.** Kiểu dữ liệu thường chỉ mô tả một tập giá trị cho phép rộng hơn các giá trị hàm thực sự tạo ra. Tập ảnh cần được xác định từ miền và quy tắc.

**Nhầm tiền ảnh với hàm ngược.** Tiền ảnh của một tập con luôn có thể định nghĩa; hàm ngược đòi hỏi ánh xạ song ánh nếu muốn là hàm từ toàn bộ đối miền về miền xác định.

**Bỏ qua đầu vào không hợp lệ hoặc thất bại.** Một hàm toàn phần phải có đầu ra cho mọi đầu vào thuộc miền. Nếu chương trình có thể ném ngoại lệ hoặc không trả kết quả, cần mô hình hóa miền và hành vi đó rõ ràng.

## 12. Tự kiểm tra

1. Cho `f:A→B`. Ba tập miền xác định, đối miền và tập ảnh khác nhau ở điểm nào?
2. Với `f:ℝ→ℝ`, `f(x)=x²`, hãy xác định tập ảnh và cho biết hàm có toàn ánh không.
3. Cho `A={1,2,3}`, `B={a,b,c,d}` và `f(1)=a`, `f(2)=a`, `f(3)=c`. Tập ảnh là gì? Hàm có toàn ánh không?
4. Một đầu vào có thể ánh xạ tới hai đầu ra khác nhau không? Vì sao?
5. Hai đầu vào khác nhau có thể có cùng đầu ra không? Tính chất nào bị mất nếu điều đó xảy ra?
6. Tiền ảnh `f⁻¹(T)` có cần hàm `f` phải song ánh không?
7. Vì sao `Map<K,V>` có thể chưa biểu diễn một hàm toàn phần trên miền `A`?
8. Cùng quy tắc `x²` nhưng đổi đối miền từ `ℝ` thành `[0,+∞)` ảnh hưởng thế nào đến tính toàn ánh?

**Gợi ý trả lời:**

1. Miền xác định chứa đầu vào hợp lệ; đối miền là tập đích được quy định; tập ảnh gồm các giá trị đầu ra thực sự đạt được và luôn nằm trong đối miền.
2. Tập ảnh là `[0,+∞)`. Hàm không toàn ánh lên `ℝ` vì không tạo ra số âm.
3. Tập ảnh là `{a,c}`; hàm không toàn ánh vì `b` và `d` không có tiền ảnh. Nếu miền là `{1,2,3}` như đã cho, mỗi đầu vào đều có đúng một giá trị.
4. Không. Nếu một đầu vào có hai đầu ra khác nhau, quan hệ đó không thỏa định nghĩa hàm.
5. Có. Khi đó hàm không đơn ánh.
6. Không. Tiền ảnh của `T` được định nghĩa bằng tập các đầu vào có ảnh thuộc `T`, không cần hàm ngược.
7. `Map` có thể thiếu khóa trong `A`; khi đó không có giá trị cho mọi đầu vào của miền.
8. Tập ảnh vẫn là `[0,+∞)`. Với đối miền `ℝ`, hàm không toàn ánh; với đối miền `[0,+∞)`, hàm toàn ánh.

## Kết luận

Một hàm `f:A→B` gán đúng một đầu ra thuộc `B` cho mỗi đầu vào thuộc `A`. Miền xác định cho biết đầu vào hợp lệ; đối miền là tập đích được công bố; tập ảnh gồm các đầu ra thực sự xuất hiện và luôn là tập con của đối miền. Sự phân biệt này quyết định cách đánh giá tính toàn ánh, đơn ánh, hàm ngược và cách mô hình hóa API hoặc cấu trúc dữ liệu. Khi phân tích một hàm, hãy nêu rõ miền, đối miền, quy tắc ánh xạ và tập ảnh thay vì chỉ dựa vào công thức hoặc kiểu trả về.
