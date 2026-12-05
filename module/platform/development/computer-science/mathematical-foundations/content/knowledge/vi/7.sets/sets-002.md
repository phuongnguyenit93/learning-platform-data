# Tập rỗng, tập vũ trụ, tập con và tập con thực sự

Khi mô hình hóa dữ liệu bằng tập hợp, ta cần diễn đạt không chỉ những phần tử đang có mà cả những phần tử có thể được xét, những nhóm dữ liệu nằm trọn trong nhóm khác và trường hợp một nhóm không chứa phần tử nào. Bốn khái niệm **tập rỗng**, **tập vũ trụ**, **tập con** và **tập con thực sự** giúp mô tả các tình huống đó một cách chính xác.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, tập hợp là cấu trúc nền tảng để mô hình hóa miền dữ liệu, điều kiện lọc, quan hệ và các tập trạng thái của thuật toán. Bài học thuộc chương **Tập hợp**, tập trung vào ý nghĩa của `∅`, `U`, `⊆` và `⊊`, cách chứng minh quan hệ bao hàm và cách dùng chúng trong bài toán máy tính.

Sau bài học, bạn có thể:

- Phân biệt tập rỗng với tập chỉ chứa tập rỗng hoặc một phần tử đặc biệt.
- Hiểu tập vũ trụ luôn gắn với miền đang xét và xác định phần bù theo miền đó.
- Kiểm tra và chứng minh một tập là tập con của tập khác.
- Phân biệt tập con với tập con thực sự, kể cả các trường hợp biên.
- Dùng quan hệ bao hàm để suy luận về dữ liệu, điều kiện lọc và trạng thái thuật toán.

## 1. Ôn lại cách hiểu tập hợp

**Tập hợp** là một nhóm các đối tượng được xem như một đơn vị. Các đối tượng trong tập gọi là phần tử. Ký hiệu `x ∈ A` có nghĩa x là phần tử của A; `x ∉ A` có nghĩa x không thuộc A.

Ví dụ:

\[
A=\{1,2,3\},\qquad 2\in A,\qquad 5\notin A.
\]

Trong cách hiểu thông thường, tập hợp không quan tâm thứ tự liệt kê và không đếm số lần một phần tử được viết lặp lại:

\[
\{1,2,3\}=\{3,2,1\}=\{1,1,2,3\}.
\]

Hai tập hợp bằng nhau khi chúng có đúng cùng các phần tử. Để chứng minh `A=B`, có thể chứng minh hai chiều bao hàm: mọi phần tử của A thuộc B và mọi phần tử của B thuộc A.

Một tập có thể được mô tả bằng cách liệt kê phần tử hoặc bằng điều kiện:

\[
B=\{x\in\mathbb{Z}\mid x\text{ là số chẵn và }0\le x<8\}
 =\{0,2,4,6\}.
\]

Ký hiệu `|A|` biểu diễn số phần tử của A khi A hữu hạn. Với ví dụ trên, `|B|=4`.

## 2. Tập rỗng

**Tập rỗng** là tập hợp không có phần tử nào. Ký hiệu là `∅` (đôi khi viết `{}`). Theo định nghĩa:

\[
\forall x,\quad x\notin\varnothing.
\]

Tập rỗng là một tập hợp hợp lệ. Nó mô tả một kết quả lọc không có bản ghi nào, một tập nghiệm không có nghiệm hoặc một nhóm đối tượng chưa có thành viên.

### Ví dụ

Trong tập số nguyên `ℤ`, tập các số nguyên vừa lớn hơn 5 vừa nhỏ hơn 3 là tập rỗng:

\[
\{x\in\mathbb{Z}\mid x>5\land x<3\}=\varnothing.
\]

Không có số nguyên nào thỏa đồng thời hai điều kiện. Tương tự, nếu `A={1,2}` và `B={3,4}`, thì:

\[
A\cap B=\varnothing,
\]

vì hai tập không có phần tử chung.

### Tập rỗng khác với tập chỉ chứa tập rỗng

Hai biểu thức sau không giống nhau:

\[
\varnothing\qquad\text{và}\qquad\{\varnothing\}.
\]

- `∅` không có phần tử, nên `|∅|=0`.
- `{∅}` có một phần tử là chính tập rỗng, nên `|{∅}|=1`.

Tương tự, `{0}` là tập có một phần tử mang giá trị 0, còn `∅` không có phần tử nào. Không nên nhầm “không có dữ liệu” với “có một giá trị đặc biệt biểu diễn rỗng”.

### Tập rỗng là tập con của mọi tập hợp

Với mọi tập A:

\[
\boxed{\varnothing\subseteq A}.
\]

Theo định nghĩa tập con, điều cần chứng minh là mọi phần tử của `∅` đều thuộc A. Nhưng `∅` không có phần tử nào, nên không thể tìm thấy phần tử nào vi phạm điều kiện. Mệnh đề “mọi phần tử của tập rỗng đều thuộc A” đúng một cách rỗng (vacuously true).

Điều này không có nghĩa `∅` chứa mọi tập hợp. Nó có nghĩa tập rỗng là tập con của mọi tập hợp. Hai quan hệ “là phần tử” và “là tập con” có ý nghĩa khác nhau.

Nếu A không rỗng thì `∅⊊A`, tức tập rỗng là tập con thực sự của A. Nếu A cũng rỗng thì `∅=A`, nên không phải tập con thực sự.

## 3. Tập vũ trụ

**Tập vũ trụ** (universal set), thường ký hiệu `U`, là tập chứa tất cả các phần tử thuộc phạm vi đang xét trong một bài toán hoặc mô hình. Mọi tập con đang được xét đều nằm trong U:

\[
A\subseteq U.
\]

Tập vũ trụ phụ thuộc vào ngữ cảnh. Nếu đang xét các sinh viên của một lớp, U có thể là tập sinh viên của lớp đó. Nếu đang xét mã trạng thái HTTP trong một mô hình cụ thể, U có thể là tập các mã trạng thái được hệ thống hỗ trợ. Không có một tập vũ trụ duy nhất phù hợp cho mọi bài toán.

### Ví dụ theo miền dữ liệu

Giả sử một hệ thống quản lý khóa học có tập vũ trụ:

\[
U=\{\text{tất cả người học đã đăng ký trong hệ thống}\}.
\]

Đặt:

- `A`: tập người học đang hoạt động.
- `B`: tập người học đã hoàn thành khóa học.
- `C`: tập người học đang bị tạm khóa.

Khi đó `A⊆U`, `B⊆U` và `C⊆U`. Nếu đổi phạm vi sang một khóa học cụ thể, tập vũ trụ có thể được giới hạn thành những người đăng ký khóa học đó. Mọi phép tính tập hợp sau đó phải dùng cùng miền đã chọn.

### Phần bù phụ thuộc vào tập vũ trụ

Với `A⊆U`, **phần bù của A trong U** là tập các phần tử thuộc U nhưng không thuộc A:

\[
A^c=U\setminus A=\{x\in U\mid x\notin A\}.
\]

Ví dụ, nếu `U={1,2,3,4,5}` và `A={1,3,5}`, thì:

\[
A^c=\{2,4\}.
\]

Nếu thay tập vũ trụ thành `V={1,2,3,4,5,6,7}`, phần bù của A trong V sẽ là `{2,4,6,7}`. Vì vậy phải nêu rõ miền vũ trụ khi nói đến phần bù.

Một số đẳng thức cơ bản với `A⊆U`:

\[
A\cup A^c=U,\qquad A\cap A^c=\varnothing,
\]

\[
\varnothing^c=U,\qquad U^c=\varnothing.
\]

Trong toán học nền tảng, không nên hiểu “tập vũ trụ” là một tập hợp chứa tuyệt đối mọi tập hợp có thể nghĩ ra. Ở đây U là miền đối tượng được quy định cho một bài toán hoặc một mô hình cụ thể.

## 4. Tập con

Tập A là **tập con** của tập B nếu mọi phần tử của A đều thuộc B. Ký hiệu:

\[
A\subseteq B.
\]

Định nghĩa bằng logic vị từ:

\[
\boxed{A\subseteq B\;\Longleftrightarrow\;\forall x\,(x\in A\Rightarrow x\in B)}.
\]

Ký hiệu `⊆` không yêu cầu A phải có ít phần tử hơn B. A có thể bằng B. Ví dụ:

\[
\{1,2\}\subseteq\{1,2,3\},
\qquad
\{1,2,3\}\subseteq\{1,2,3\}.
\]

Trong trường hợp thứ hai, hai tập bằng nhau nhưng quan hệ tập con vẫn đúng.

### Cách chứng minh A là tập con của B

Để chứng minh `A⊆B`, ta thường dùng phương pháp lấy phần tử tùy ý:

1. Lấy một phần tử tùy ý `x∈A`.
2. Dùng định nghĩa của A và các giả thiết để suy ra `x∈B`.
3. Vì x được chọn tùy ý, mọi phần tử của A đều thuộc B.
4. Kết luận `A⊆B`.

Ví dụ, đặt:

\[
A=\{n\in\mathbb{Z}\mid n\text{ chia hết cho }4\},
\]

\[
B=\{n\in\mathbb{Z}\mid n\text{ là số chẵn}\}.
\]

Lấy một số nguyên tùy ý `x∈A`. Vì x chia hết cho 4 nên tồn tại `k∈ℤ` sao cho `x=4k=2(2k)`. Do `2k` là số nguyên, x chia hết cho 2 và là số chẵn. Vậy `x∈B`. Suy ra `A⊆B`.

### Cách bác bỏ quan hệ tập con

Muốn chứng minh `A⊄B`, chỉ cần tìm một **phản ví dụ** `x` sao cho:

\[
x\in A\qquad\text{và}\qquad x\notin B.
\]

Ví dụ, `A={1,2,3}` và `B={1,2}`. Phần tử 3 thuộc A nhưng không thuộc B, do đó `A⊄B`.

### Tính chất cơ bản của quan hệ tập con

Với mọi tập A, B, C trong cùng miền xét:

- **Phản xạ:** `A⊆A`.
- **Bắc cầu:** nếu `A⊆B` và `B⊆C` thì `A⊆C`.
- **Chống đối xứng:** nếu `A⊆B` và `B⊆A` thì `A=B`.
- **Tập rỗng:** `∅⊆A`.
- **Tập vũ trụ:** nếu các tập đang xét đều là tập con của U thì `A⊆U`.

Các tính chất này giúp xây dựng chứng minh nhiều bước. Chẳng hạn, nếu biết mọi số chia hết cho 8 đều chia hết cho 4, và mọi số chia hết cho 4 đều chẵn, ta có thể kết luận tập số chia hết cho 8 là tập con của tập số chẵn nhờ tính bắc cầu.

## 5. Tập con thực sự

Tập A là **tập con thực sự** (proper subset) của B nếu A là tập con của B nhưng A không bằng B. Ký hiệu thường dùng:

\[
A\subsetneq B\qquad\text{hoặc}\qquad A\subset B.
\]

Để tránh nhầm lẫn, bài học này dùng `⊊` cho tập con thực sự và `⊆` cho tập con có thể bằng nhau. Trong một số tài liệu, `⊂` được dùng cho một trong hai ý nghĩa; hãy kiểm tra quy ước của tài liệu trước khi diễn giải.

Định nghĩa hình thức:

\[
\boxed{A\subsetneq B\;\Longleftrightarrow\;(A\subseteq B)\land(A\ne B)}.
\]

Một cách viết tương đương là:

\[
A\subsetneq B
\;\Longleftrightarrow\;
\left(\forall x\,(x\in A\Rightarrow x\in B)\right)
\land\left(\exists y\,(y\in B\land y\notin A)\right).
\]

Nghĩa là mọi phần tử của A đều thuộc B, đồng thời B có ít nhất một phần tử không thuộc A.

### Ví dụ

\[
\{1,2\}\subsetneq\{1,2,3\},
\qquad
\varnothing\subsetneq\{a\}.
\]

Trong ví dụ thứ hai, `{a}` có phần tử a nhưng tập rỗng không có phần tử nào. Ngược lại:

\[
\{1,2,3\}\not\subsetneq\{1,2,3\},
\]

vì hai tập bằng nhau. Một tập không bao giờ là tập con thực sự của chính nó.

### Các trường hợp biên cần nhớ

| Quan hệ | Kết luận |
|---|---|
| `∅⊆A` | Luôn đúng với mọi A |
| `∅⊊A` | Đúng khi và chỉ khi A không rỗng |
| `A⊆∅` | Đúng khi và chỉ khi A rỗng |
| `A⊊∅` | Không bao giờ đúng |
| `A⊆A` | Luôn đúng |
| `A⊊A` | Luôn sai |

Nếu `A⊊B`, A phải có ít phần tử hơn B khi cả hai đều hữu hạn. Với tập vô hạn, không thể dựa vào số phần tử theo cách trực giác này: một tập vô hạn có thể có cùng lực lượng với tập con thực sự của nó, chẳng hạn `ℕ` và tập các số chẵn không âm.

## 6. Phân biệt phần tử, tập con và tập chứa

Một nguồn lỗi phổ biến là dùng lẫn ký hiệu `∈` và `⊆`.

- `x∈A`: x là một phần tử của A.
- `A⊆B`: A là một tập con của B.
- `A⊊B`: A là tập con thực sự của B.

Ví dụ, đặt `A={1,2}` và `B={{1,2},3}`. Khi đó:

\[
A\in B,
\]

vì A (với tư cách một tập hợp) là một phần tử của B. Nhưng:

\[
A\not\subseteq B,
\]

vì các phần tử 1 và 2 của A không thuộc B. Một tập hợp có thể là phần tử của một tập khác mà không phải là tập con của nó.

Xét thêm `C={1,2,{1,2}}`. Khi đó:

\[
1\in C,\qquad A\subseteq C,\qquad A\in C.
\]

Ở đây A vừa là phần tử của C, vừa là tập con của C; hai quan hệ đúng vì C được định nghĩa có chứa cả phần tử tập hợp A và hai phần tử 1, 2. Không nên suy ra quan hệ `∈` từ quan hệ `⊆` hoặc ngược lại nếu chưa kiểm tra định nghĩa cụ thể.

## 7. Quan hệ giữa các tập hợp và phép toán tập hợp

Tập con thường được dùng cùng phép hợp, giao, hiệu và phần bù.

Với hai tập A, B:

\[
A\cup B=\{x\mid x\in A\lor x\in B\},
\]

\[
A\cap B=\{x\mid x\in A\land x\in B\},
\]

\[
A\setminus B=\{x\mid x\in A\land x\notin B\}.
\]

Một số quan hệ bao hàm quan trọng:

\[
A\cap B\subseteq A\subseteq A\cup B,
\]

\[
A\setminus B\subseteq A,
\qquad A\cap B\subseteq B.
\]

Nếu `A⊆B`, thì:

\[
A\cup B=B,\qquad A\cap B=A.
\]

Nếu `A⊆U`, phần bù `A^c` luôn được hiểu tương đối với U. Ta có:

\[
A\cap A^c=\varnothing,\qquad A\cup A^c=U.
\]

### Ví dụ với điều kiện lọc

Giả sử U là tập tất cả đơn hàng trong một cửa hàng trực tuyến, A là tập đơn hàng đã thanh toán và B là tập đơn hàng đã giao. Khi đó:

- `A∩B` là đơn hàng vừa đã thanh toán vừa đã giao.
- `A\B` là đơn hàng đã thanh toán nhưng chưa được giao.
- `U\A` là đơn hàng chưa thanh toán.
- `B⊆U` và `A⊆U` vì cả hai tập đều lấy phần tử từ miền đơn hàng.

Nếu một bộ lọc trả về không có đơn hàng nào, kết quả của nó là `∅`. Kết quả rỗng vẫn là một tập hợp và có thể tham gia các phép toán tiếp theo.

## 8. Tập con và tập lũy thừa

Với tập A, **tập lũy thừa** (power set) `𝒫(A)` là tập gồm tất cả các tập con của A:

\[
\mathcal{P}(A)=\{X\mid X\subseteq A\}.
\]

Tập lũy thừa luôn chứa tập rỗng và chính A:

\[
\varnothing\in\mathcal{P}(A),\qquad A\in\mathcal{P}(A).
\]

Lưu ý ở đây dùng `∈`: các phần tử của tập lũy thừa là những tập con của A.

Ví dụ, nếu `A={a,b}`, thì:

\[
\mathcal{P}(A)=\{\varnothing,\{a\},\{b\},\{a,b\}\}.
\]

Nếu A có n phần tử hữu hạn, tập lũy thừa có `2^n` phần tử:

\[
|\mathcal{P}(A)|=2^{|A|}.
\]

Mỗi phần tử của A có hai lựa chọn độc lập khi tạo một tập con: được chọn hoặc không được chọn. Do đó có `2×2×...×2=2^n` tập con. Với tập rỗng, `𝒫(∅)={∅}` có đúng một phần tử.

## 9. Ứng dụng trong khoa học máy tính

Các khái niệm tập rỗng, tập vũ trụ và quan hệ tập con xuất hiện trong mô hình dữ liệu, tìm kiếm, kiểm tra quyền và phân tích trạng thái thuật toán.

### Kết quả truy vấn và bộ lọc

Một truy vấn lọc bản ghi theo điều kiện có thể được mô hình hóa thành tập con của tập dữ liệu ban đầu. Nếu D là tập tất cả bản ghi và P là điều kiện lọc, kết quả:

\[
R=\{x\in D\mid P(x)\}
\]

luôn thỏa `R⊆D`. Nếu không có bản ghi nào thỏa P, `R=∅`. Nếu mọi bản ghi đều thỏa P, `R=D`.

Ví dụ SQL:

```sql
SELECT *
FROM orders
WHERE status = 'SHIPPED';
```

Kết quả truy vấn là tập con của các hàng trong bảng `orders` theo điều kiện đã chọn. Khi không có hàng nào có trạng thái `SHIPPED`, kết quả có không phần tử; đó là trường hợp tương ứng với tập rỗng.

### Phân quyền và bao hàm

Giả sử U là tập tất cả hành động trong hệ thống, R là tập hành động mà vai trò đọc được phép thực hiện và E là tập hành động mà vai trò biên tập được phép thực hiện. Nếu mọi hành động của vai trò đọc cũng được phép với vai trò biên tập, ta có:

\[
R\subseteq E\subseteq U.
\]

Quan hệ bao hàm biểu diễn rằng quyền biên tập bao gồm toàn bộ quyền đọc cùng một số quyền bổ sung. Nếu `R⊊E`, tồn tại ít nhất một hành động được phép với vai trò biên tập nhưng không được phép với vai trò đọc.

Khi so sánh hai vai trò, cần dùng cùng tập vũ trụ U và cùng cách định nghĩa “hành động”. Nếu mỗi vai trò được đánh giá trên các miền khác nhau, kết luận bao hàm có thể không còn ý nghĩa.

### Bất biến trong thuật toán

Giả sử một thuật toán duy trì tập các ứng viên C trong quá trình tìm kiếm trên miền U. Một bất biến có thể phát biểu:

\[
C\subseteq U.
\]

Nghĩa là mọi ứng viên đang lưu đều thuộc miền hợp lệ. Khi thuật toán lọc ứng viên, tập mới `C'` có thể là tập con của C, nên vẫn là tập con của U theo tính bắc cầu. Nếu không còn ứng viên nào, `C'=∅`; thuật toán phải xử lý trường hợp này một cách tường minh thay vì giả định luôn tồn tại kết quả.

### Kiểm tra miền trạng thái

Trong một hệ thống, U có thể là tập mọi trạng thái hợp lệ, còn S là tập trạng thái mà một thành phần cụ thể có thể đạt tới. Mệnh đề `S⊆U` diễn đạt rằng thành phần không tạo ra trạng thái ngoài miền đã đặc tả. Nếu tìm được một trạng thái `s∈S` nhưng `s∉U`, đó là phản ví dụ cho tính bao hàm và có thể chỉ ra lỗi trong mô hình hoặc thuật toán.

## 10. Quy trình kiểm tra một quan hệ tập hợp

Khi được yêu cầu xác định hoặc chứng minh quan hệ giữa hai tập A và B, hãy thực hiện:

1. **Xác định miền:** tập vũ trụ U là gì? A và B có lấy phần tử từ cùng miền không?
2. **Viết định nghĩa:** `A⊆B` tương đương `∀x(x∈A⇒x∈B)`.
3. **Nếu cần chứng minh bao hàm:** lấy x tùy ý thuộc A và chứng minh x thuộc B.
4. **Nếu cần bác bỏ bao hàm:** tìm một phần tử thuộc A nhưng không thuộc B.
5. **Nếu cần tập con thực sự:** ngoài bao hàm, tìm ít nhất một phần tử thuộc B nhưng không thuộc A.
6. **Kiểm tra trường hợp biên:** A hoặc B có thể rỗng không? Hai tập có thể bằng nhau không?
7. **Đối chiếu ký hiệu:** dùng `∈` cho phần tử, `⊆` cho tập con và `⊊` cho tập con thực sự.

## 11. Bài tập tự kiểm tra

**Bài 1 – Phân biệt tập rỗng.** So sánh `∅`, `{∅}`, `{0}` và `{{0}}`. Tập nào không có phần tử? Tập nào có đúng một phần tử? Phần tử đó là gì?

**Bài 2 – Tập con của tập rỗng.** Chứng minh rằng `A⊆∅` khi và chỉ khi `A=∅`. Vì sao không tồn tại tập A thỏa `A⊊∅`?

**Bài 3 – Tập vũ trụ và phần bù.** Cho `U={1,2,3,4,5,6}` và `A={2,4,6}`. Tìm `A^c`. Nếu đổi tập vũ trụ thành `V={1,2,3,4,5,6,7,8}`, phần bù thay đổi thế nào?

**Bài 4 – Chứng minh bao hàm.** Cho A là tập số nguyên chia hết cho 6 và B là tập số nguyên chia hết cho 3. Chứng minh `A⊆B` bằng phương pháp lấy phần tử tùy ý.

**Bài 5 – Phản ví dụ.** Cho `A={1,2,4}` và `B={1,2,3}`. Hãy chứng minh `A⊄B` và `B⊄A` bằng cách tìm phần tử phản ví dụ cho từng chiều.

**Bài 6 – Tập con thực sự.** Cho `A={a,b}` và `B={a,b,c}`. Chứng minh `A⊊B`. Sau đó giải thích vì sao `A⊆A` đúng nhưng `A⊊A` sai.

**Bài 7 – Tập lũy thừa.** Với `A={1,2,3}`, hãy liệt kê `𝒫(A)`, đếm số phần tử và chỉ ra tập rỗng xuất hiện ở vị trí nào trong tập lũy thừa.

**Bài tập tổng hợp:** Một ứng dụng có tập vũ trụ U gồm tất cả quyền thao tác. Tập R là quyền của vai trò người đọc, tập E là quyền của vai trò biên tập và tập A là quyền của vai trò quản trị. Đặc tả yêu cầu `R⊆E⊆A⊆U`, đồng thời vai trò biên tập phải có ít nhất một quyền mà người đọc không có. Hãy diễn giải từng quan hệ, viết điều kiện để `R⊊E`, và nêu cách phát hiện một quyền vi phạm đặc tả bằng phản ví dụ.

Khi làm việc với tập hợp, hãy luôn xác định miền đang xét và đọc đúng loại quan hệ. `∅` là một tập không có phần tử; `U` là miền của bài toán; `A⊆B` nói mọi phần tử của A thuộc B; còn `A⊊B` yêu cầu thêm một phần tử của B nằm ngoài A. Những phân biệt này giúp mô hình dữ liệu và lập luận toán học nhất quán.
