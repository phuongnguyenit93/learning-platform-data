# Hạn chế miền, mở rộng hàm và đổi miền giá trị

Trong chương **Hàm số**, bài học này trình bày ba thao tác thường gặp với một hàm: hạn chế miền xác định, mở rộng hàm sang miền lớn hơn và thay đổi miền giá trị (codomain). Các thao tác này có thể giữ nguyên quy tắc gán giá trị nhưng làm thay đổi tập đầu vào được phép, tập đầu ra được công bố hoặc những tính chất như đơn ánh, toàn ánh và song ánh.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Hiểu rõ miền xác định và miền giá trị giúp mô tả API, kiểu dữ liệu, phép biến đổi và các hàm trong chương trình một cách chính xác, đồng thời tránh kết luận sai về khả năng đảo ngược hoặc phạm vi kết quả.

Sau bài học, người học có thể:

- Phân biệt miền xác định, miền giá trị (codomain) và ảnh của hàm (range/image).
- Định nghĩa phép hạn chế hàm lên một tập con của miền xác định.
- Giải thích khi nào một hàm có thể được mở rộng sang miền xác định lớn hơn.
- Phân biệt mở rộng miền xác định với việc mở rộng hoặc thu hẹp miền giá trị.
- Xác định tác động của các thao tác này đến tính đơn ánh, toàn ánh và song ánh.
- Nhận biết điều kiện để hàm ngược tồn tại và cách thay đổi miền để có thể tạo ra hàm ngược.
- Áp dụng các khái niệm vào đặc tả hàm, API và phép biến đổi dữ liệu.

## 1. Miền xác định, miền giá trị và ảnh của hàm

Một hàm `f:A→B` gán cho mỗi phần tử `x` thuộc tập `A` đúng một phần tử `f(x)` thuộc tập `B`.

Ba tập hợp cần phân biệt:

- **Miền xác định** (*domain*) `A`: tập các đầu vào được phép đưa vào hàm.
- **Miền giá trị** (*codomain*) `B`: tập đích được công bố trong định nghĩa hàm; mọi giá trị đầu ra phải thuộc tập này.
- **Ảnh của hàm** (*image* hoặc *range*) `f(A)`: tập các giá trị thực sự được hàm tạo ra.

Ảnh được định nghĩa:

\[
f(A)=\{f(x)\mid x\in A\}\subseteq B.
\]

Ảnh luôn là tập con của miền giá trị, nhưng không nhất thiết bằng miền giá trị. Hàm được gọi là **toàn ánh** nếu `f(A)=B`.

Ví dụ, xét:

\[
f:\mathbb R\to\mathbb R,\qquad f(x)=x^2.
\]

Miền xác định là `ℝ`, miền giá trị được công bố là `ℝ`, nhưng ảnh chỉ là:

\[
f(\mathbb R)=[0,+\infty).
\]

Do đó hàm này không toàn ánh từ `ℝ` đến `ℝ`, vì không có số thực âm nào là bình phương của một số thực.

Nếu định nghĩa cùng quy tắc bằng:

\[
g:\mathbb R\to[0,+\infty),\qquad g(x)=x^2,
\]

thì ảnh vẫn là `[0,+∞)`, nhưng lúc này ảnh bằng miền giá trị. Vì vậy `g` là toàn ánh. Hai định nghĩa có cùng miền xác định và quy tắc gán, nhưng khác miền giá trị nên khác nhau về tính toàn ánh.

## 2. Hạn chế hàm trên một tập con của miền xác định

Cho hàm `f:A→B` và tập con `S⊆A`. **Hạn chế của `f` lên `S`** là hàm có cùng quy tắc gán nhưng chỉ nhận đầu vào trong `S`:

\[
f|_S:S\to B,
\qquad
f|_S(x)=f(x)\quad(x\in S).
\]

Ký hiệu `f|S` được đọc là “f hạn chế trên S”. Đồ thị của hàm hạn chế là phần đồ thị ban đầu chỉ gồm những cặp có thành phần đầu thuộc `S`:

\[
Graph(f|_S)=\{(x,f(x))\in Graph(f)\mid x\in S\}.
\]

Ảnh của hàm hạn chế là:

\[
(f|_S)(S)=f(S)=\{f(x)\mid x\in S\}.
\]

Vì `S⊆A`, ta có `f(S)⊆f(A)⊆B`. Khi thu hẹp miền xác định, số đầu vào được phép giảm hoặc giữ nguyên; ảnh có thể giảm hoặc giữ nguyên, nhưng không thể chứa giá trị nằm ngoài ảnh ban đầu.

### Ví dụ: hạn chế hàm bình phương

Với `f:ℝ→ℝ`, `f(x)=x²`, xét tập con `S=[0,+∞)`. Hàm hạn chế là:

\[
f|_S:[0,+\infty)\to\mathbb R,
\qquad f|_S(x)=x^2.
\]

Quy tắc gán không thay đổi; chỉ miền đầu vào được thu hẹp. Trên miền mới, hàm trở thành đơn ánh: nếu `x,y≥0` và `x²=y²`, thì `(x-y)(x+y)=0`. Vì `x+y≥0`, từ đẳng thức suy ra `x=y` (nếu `x+y=0` thì `x=y=0`; nếu không thì `x-y=0`).

Nếu đổi cả miền giá trị thành `[0,+∞)`, ta được:

\[
h:[0,+\infty)\to[0,+\infty),\qquad h(x)=x^2.
\]

Hàm `h` vừa đơn ánh vừa toàn ánh, nên là song ánh. Phần thay đổi miền giá trị sẽ được phân tích riêng ở các mục sau.

## 3. Ảnh hưởng của hạn chế miền đến các tính chất của hàm

Giả sử `f:A→B` và `S⊆A`.

### 3.1. Tính đơn ánh

Nếu `f` đơn ánh trên `A`, thì hàm hạn chế `f|S` cũng đơn ánh trên `S`. Thật vậy, nếu `x,y∈S` và `f|S(x)=f|S(y)`, thì `f(x)=f(y)`. Vì `f` đơn ánh trên `A`, suy ra `x=y`.

Chiều ngược lại không luôn đúng: một hàm không đơn ánh trên toàn miền có thể trở thành đơn ánh khi hạn chế miền để loại bỏ các đầu vào gây trùng đầu ra.

Ví dụ `x²` trên `ℝ` không đơn ánh vì `f(1)=f(-1)=1`. Khi hạn chế miền thành `[0,+∞)`, hàm trở thành đơn ánh.

### 3.2. Tính toàn ánh

Nếu `f:A→B` toàn ánh, hàm hạn chế `f|S:S→B` không nhất thiết còn toàn ánh. Nó chỉ toàn ánh khi:

\[
f(S)=B.
\]

Ví dụ, hàm `f:ℝ→[0,+∞)`, `f(x)=x²` là toàn ánh. Nếu hạn chế miền thành `S=[1,+∞)`, ảnh mới là `[1,+∞)`, nên hàm hạn chế không còn toàn ánh lên `[0,+∞)` vì các giá trị trong `[0,1)` không được tạo ra.

Nếu đồng thời thay miền giá trị thành ảnh `f(S)`, hàm hạn chế:

\[
f|_S:S\to f(S)
\]

luôn toàn ánh theo định nghĩa của ảnh. Hàm này vẫn có thể không đơn ánh.

### 3.3. Tính song ánh

Hạn chế miền bảo toàn tính đơn ánh nếu hàm ban đầu đơn ánh, nhưng có thể làm mất tính toàn ánh lên miền giá trị cũ. Vì vậy, hàm song ánh sau khi hạn chế miền không tự động còn song ánh nếu vẫn giữ nguyên codomain.

Tuy nhiên, nếu chọn miền giá trị mới bằng ảnh `f(S)`, thì `f|S:S→f(S)` toàn ánh. Khi hàm ban đầu đơn ánh, hàm hạn chế cũng đơn ánh; do đó:

\[
f\text{ đơn ánh trên }A
\quad\Rightarrow\quad
f|_S:S\to f(S)\text{ là song ánh}.
\]

Đây là cách thường dùng để biến một hàm đơn ánh thành song ánh giữa miền con và ảnh tương ứng.

## 4. Mở rộng hàm sang miền xác định lớn hơn

Cho `f:A→B` và một tập `C` chứa `A`, tức `A⊆C`. Một hàm `F:C→B` được gọi là **mở rộng** của `f` nếu nó giữ nguyên mọi giá trị của `f` trên miền ban đầu:

\[
F|_A=f,
\]

tương đương:

\[
\forall x\in A,\quad F(x)=f(x).
\]

Nói cách khác, `F` được định nghĩa trên tất cả đầu vào cũ và thêm các đầu vào mới thuộc `C\A`. Với các đầu vào cũ, kết quả không được thay đổi.

Một cách nhìn qua đồ thị:

\[
Graph(f)\subseteq Graph(F).
\]

Mở rộng hàm khác với hạn chế hàm:

- Hạn chế: giảm miền xác định và giữ các giá trị cũ trên miền còn lại.
- Mở rộng: tăng miền xác định và giữ các giá trị cũ trên miền ban đầu.

### Ví dụ: nhiều cách mở rộng cùng một hàm

Cho:

\[
f:[0,1]\to\mathbb R,\qquad f(x)=x.
\]

Ta có thể mở rộng `f` lên toàn bộ `ℝ` bằng:

\[
F_1:\mathbb R\to\mathbb R,\qquad F_1(x)=x.
\]

Một mở rộng khác là:

\[
F_2(x)=
\begin{cases}
0,&x<0,\\
x,&0\le x\le1,\\
1,&x>1.
\end{cases}
\]

Cả `F₁` và `F₂` đều trùng với `f` trên `[0,1]`, nên đều là mở rộng của `f`. Chúng khác nhau ở các đầu vào ngoài miền ban đầu. Cả hai còn liên tục trên `ℝ`, nhưng nói chung không có lý do để một hàm chỉ có một mở rộng duy nhất.

Nếu không đặt thêm điều kiện nào, ta có thể chọn giá trị tùy ý trong `B` cho từng phần tử mới của `C\A`. Khi `B` không rỗng, ít nhất một mở rộng luôn có thể được tạo bằng cách chọn một giá trị cố định `b₀∈B` cho mọi đầu vào mới. Nếu yêu cầu mở rộng phải liên tục, khả vi, tuyến tính hoặc bảo toàn một cấu trúc nào đó, sự tồn tại và tính duy nhất sẽ phụ thuộc vào điều kiện bổ sung.

## 5. Mở rộng có thể không duy nhất

Một hàm ban đầu không nhất thiết xác định các giá trị ngoài miền của nó. Vì vậy, có thể có nhiều hàm khác nhau cùng mở rộng một hàm đã cho.

Ví dụ ở phần trước cho thấy `F₁` và `F₂` là hai mở rộng liên tục khác nhau của cùng hàm trên `[0,1]`. Điều này cho thấy ngay cả điều kiện liên tục cũng chưa đủ để bảo đảm tính duy nhất trong ví dụ đó.

Khi đề bài yêu cầu chứng minh mở rộng duy nhất, cần chứng minh hai phần:

1. Có ít nhất một hàm `F` trên miền lớn hơn thỏa điều kiện mở rộng.
2. Nếu `F` và `G` đều là các mở rộng thỏa điều kiện bổ sung, thì `F=G` trên toàn miền mới.

Điều kiện bổ sung có thể là một phương trình hàm, tính tuyến tính, tính liên tục cùng các giá trị biên, hoặc một quy tắc đệ quy. Không được suy ra tính duy nhất chỉ từ điều kiện `F|A=f`, vì điều kiện này chỉ cố định giá trị trên `A`.

## 6. Ghép các hàm thành một mở rộng chung

Có thể kết hợp hai hàm được định nghĩa trên các miền khác nhau. Cho `f:A→B` và `g:C→B`. Nếu chúng đồng ý trên phần giao:

\[
\forall x\in A\cap C,\quad f(x)=g(x),
\]

thì có thể định nghĩa hàm `h:A∪C→B` bằng:

\[
h(x)=
\begin{cases}
f(x),&x\in A,\\
g(x),&x\in C.
\end{cases}
\]

Điều kiện đồng ý trên `A∩C` bảo đảm một đầu vào thuộc cả hai miền không bị gán hai kết quả khác nhau. Hàm `h` khi đó mở rộng cả `f` lẫn `g`.

Nếu tồn tại `x∈A∩C` sao cho `f(x)≠g(x)`, công thức ghép trên không xác định một hàm vì cùng đầu vào có hai giá trị được yêu cầu. Đây là phép kiểm tra quan trọng khi hợp nhất các bảng ánh xạ, cấu hình hoặc các hàm từng phần.

## 7. Thay đổi miền giá trị mà không đổi quy tắc gán

Giả sử `f:A→B` và đặt:

\[
I=f(A)=\{f(x)\mid x\in A\}.
\]

Vì `I⊆B`, ta có thể xem cùng quy tắc gán như một hàm:

\[
f':A\to I,\qquad f'(x)=f(x).
\]

Hàm mới có cùng miền xác định và cùng giá trị cho từng đầu vào, nhưng miền giá trị được thu hẹp từ `B` xuống đúng ảnh `I`. Theo định nghĩa, `f'` luôn toàn ánh lên `I`.

Thao tác này thường được gọi là **thu hẹp miền giá trị** (*corestriction*). Nó khác với hạn chế miền xác định: corestriction giữ nguyên đầu vào và giá trị thực tế, chỉ thay tập đích được công bố.

### Ví dụ: bình phương với codomain là ảnh

Với:

\[
f:\mathbb R\to\mathbb R,\qquad f(x)=x^2,
\]

ảnh là `[0,+∞)`. Ta có thể corestrict thành:

\[
f':\mathbb R\to[0,+\infty),\qquad f'(x)=x^2.
\]

Quy tắc và mọi kết quả số đều giống nhau. Khác biệt là miền giá trị mới chỉ gồm những giá trị có thể xuất hiện; vì vậy hàm mới toàn ánh.

## 8. Mở rộng miền giá trị

Nếu `f:A→B` và `C` là tập chứa `B`, ta có thể xem `f` như một hàm:

\[
\widetilde f:A\to C,\qquad \widetilde f(x)=f(x).
\]

Vì `f(A)⊆B⊆C`, mọi giá trị đầu ra vẫn thuộc miền giá trị mới. Đây là **mở rộng miền giá trị** (*enlargement of codomain*). Quy tắc gán và ảnh không thay đổi, nhưng miền giá trị mới có thể chứa thêm những giá trị không bao giờ được hàm tạo ra.

Ví dụ, hàm đồng nhất:

\[
id:\{1,2\}\to\{1,2\},\qquad id(x)=x
\]

là song ánh. Nếu xem cùng quy tắc đó như hàm:

\[
g:\{1,2\}\to\{1,2,3\},\qquad g(x)=x,
\]

thì `g` vẫn đơn ánh nhưng không toàn ánh vì `3` không thuộc ảnh. Do đó `g` không song ánh.

Nói tổng quát, nếu chỉ mở rộng codomain và giữ nguyên miền xác định cùng quy tắc gán:

- Tính đơn ánh không thay đổi.
- Ảnh không thay đổi.
- Tính toàn ánh có thể mất đi vì codomain mới có thêm phần tử ngoài ảnh.
- Tính song ánh có thể mất đi nếu tính toàn ánh không còn đúng.

## 9. Thu hẹp codomain: điều kiện hợp lệ và tác động

Không thể tùy ý thay `B` bằng một tập nhỏ hơn. Để cùng quy tắc gán xác định một hàm `f':A→C`, điều kiện bắt buộc là:

\[
f(A)\subseteq C.
\]

Nếu có một đầu vào `x∈A` sao cho `f(x)∉C`, thì đầu ra của đầu vào đó không thuộc tập đích mới; định nghĩa `A→C` không hợp lệ.

Khi điều kiện được thỏa:

- Tính đơn ánh không thay đổi vì miền đầu vào và giá trị của từng đầu vào không đổi.
- Tính toàn ánh đúng khi và chỉ khi `f(A)=C`.
- Nếu `C=f(A)`, hàm mới toàn ánh theo định nghĩa.

Ví dụ, với `f:ℝ→ℝ`, `f(x)=x²`, ta không thể đổi codomain thành `(-∞,0]` vì `f(1)=1` không thuộc tập đích mới. Nhưng có thể đổi thành `[0,+∞)` vì mọi bình phương thực đều thuộc tập đó.

Lưu ý rằng `C` không nhất thiết phải là tập con của `B` theo nghĩa tập hợp trong mọi tình huống; điều kiện cốt lõi là `f(A)⊆C` và các giá trị đầu ra được xem là phần tử của tập `C`. Trong cách trình bày thường gặp, ta chọn `C⊆B` để thu hẹp codomain bên trong tập đích ban đầu.

## 10. Tác động tổng hợp đến đơn ánh, toàn ánh và song ánh

Bảng sau tóm tắt tác động của từng thao tác. “Có thể thay đổi” nghĩa là tính chất không được bảo đảm giữ nguyên trong mọi trường hợp.

| Thao tác | Đơn ánh | Toàn ánh | Ảnh |
|---|---|---|---|
| Hạn chế miền `A` xuống `S⊆A`, giữ codomain `B` | Nếu ban đầu đơn ánh thì vẫn đơn ánh; có thể trở thành đơn ánh | Có thể mất; đúng khi `f(S)=B` | Thành `f(S)`, là tập con của `f(A)` |
| Mở rộng miền xác định từ `A` lên `C⊇A` | Nếu ban đầu đơn ánh thì có thể mất nếu đầu vào mới tạo va chạm | Nếu ban đầu toàn ánh thì vẫn toàn ánh; nếu chưa, có thể trở thành toàn ánh | Chứa ảnh cũ và có thể lớn hơn |
| Thu hẹp codomain thành `C` với `f(A)⊆C` | Không đổi | Đúng khi `f(A)=C` | Không đổi |
| Mở rộng codomain thành `C` chứa codomain cũ | Không đổi | Có thể mất nếu `C` lớn hơn ảnh | Không đổi |

Mở rộng miền xác định có thể làm mất tính đơn ánh. Ví dụ, hàm `f:[0,+∞)→[0,+∞)`, `f(x)=x²` là đơn ánh. Nếu mở rộng miền thành `ℝ` mà vẫn dùng codomain `[0,+∞)`, hai đầu vào `1` và `-1` cùng cho kết quả `1`, nên hàm mới không còn đơn ánh.

Mở rộng miền xác định có thể làm tăng ảnh và có thể khiến hàm trở thành toàn ánh lên codomain đã chọn, nhưng không được giả định điều đó luôn xảy ra. Cần tính ảnh mới hoặc chứng minh trực tiếp.

## 11. Hàm ngược và việc lựa chọn miền phù hợp

Hàm `f:A→B` có hàm ngược hai phía `f⁻¹:B→A` khi và chỉ khi `f` là song ánh. Nếu hàm không đơn ánh, một đầu ra có thể ứng với nhiều đầu vào nên không thể xác định một giá trị ngược duy nhất. Nếu hàm không toàn ánh, có phần tử trong codomain không phải đầu ra của bất kỳ đầu vào nào, nên hàm ngược không thể được định nghĩa trên toàn bộ `B`.

Đôi khi ta có thể hạn chế miền xác định và thay đổi codomain để tạo một hàm song ánh.

Ví dụ:

\[
f:\mathbb R\to[0,+\infty),\qquad f(x)=x^2
\]

không đơn ánh. Hạn chế miền về `[0,+∞)`:

\[
h:[0,+\infty)\to[0,+\infty),\qquad h(x)=x^2.
\]

Hàm `h` song ánh. Hàm ngược là căn bậc hai chính:

\[
h^{-1}(y)=\sqrt y,\qquad y\ge0.
\]

Việc lựa chọn miền mới phản ánh quyết định rằng ta chỉ xét nghiệm không âm. Nếu bài toán cần cả nghiệm âm và dương, không thể dùng hàm ngược đơn trị này để đại diện cho tất cả nghiệm của phép bình phương.

## 12. Ví dụ trong khoa học máy tính

### 12.1. Hạn chế miền của hàm xử lý dữ liệu

Giả sử một hàm `parse` được mô tả trên tập tất cả chuỗi:

```text
parse : String -> Result
```

Nhưng một thành phần chỉ chấp nhận chuỗi đã được kiểm tra theo một định dạng cụ thể. Gọi `ValidInput ⊆ String` là tập chuỗi hợp lệ. Khi đó có thể hạn chế hàm lên `ValidInput`:

```text
parseValid : ValidInput -> Result
parseValid(x) = parse(x)
```

Hạn chế miền làm rõ hợp đồng rằng thành phần chỉ nhận đầu vào hợp lệ. Điều này không tự chứng minh hàm xử lý đúng; nó chỉ thay đổi miền được phép gọi và có thể loại bỏ các trường hợp đầu vào không cần xử lý trong thành phần đó.

### 12.2. Thay đổi codomain trong API

Một API có thể khai báo:

```text
getStatus : Request -> Status
```

Nếu tập `Status` chứa nhiều trạng thái lý thuyết nhưng hàm chỉ trả về ba trạng thái cụ thể, có thể mô hình hóa ảnh thực tế là `ReturnedStatus ⊆ Status`. Khi thu hẹp codomain thành `ReturnedStatus`, hàm trở thành toàn ánh theo định nghĩa nếu cả ba trạng thái đều thực sự có thể được trả về.

Ngược lại, nếu mở rộng codomain để thêm một trạng thái mới nhưng hàm chưa bao giờ trả về trạng thái đó, hàm sẽ không toàn ánh. Điều này có thể quan trọng khi một client giả định mọi giá trị trong codomain đều có thể xuất hiện.

### 12.3. Mở rộng hàm theo phiên bản

Một phiên bản đầu của bộ chuyển đổi có thể nhận một tập định dạng đầu vào `A`. Phiên bản sau hỗ trợ thêm định dạng mới, tạo miền `C` với `A⊆C`. Để phiên bản sau là mở rộng tương thích của phiên bản cũ, nó phải giữ nguyên kết quả trên mọi đầu vào cũ:

\[
\forall x\in A,\quad F_{new}(x)=F_{old}(x).
\]

Nếu đầu ra cũ bị thay đổi, phiên bản mới không còn là mở rộng theo định nghĩa này, dù có thể vẫn đáp ứng một đặc tả mới. Điều kiện giữ nguyên hành vi trên miền cũ là một cách hình thức để diễn đạt tương thích ngược.

## 13. Các lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Nhầm codomain với ảnh | Codomain có thể chứa giá trị không bao giờ xuất hiện | Viết riêng `B` và `f(A)` |
| Hạn chế miền nhưng quên cập nhật miền trong ký hiệu hàm | Có thể làm người đọc hiểu sai tập đầu vào được phép | Viết `f|S:S→B` |
| Mở rộng miền nhưng thay đổi giá trị trên miền cũ | Không còn thỏa định nghĩa mở rộng | Kiểm tra `F|A=f` |
| Cho rằng mở rộng hàm luôn duy nhất | Các giá trị ngoài miền cũ có thể được chọn theo nhiều cách | Nêu điều kiện bổ sung và chứng minh duy nhất nếu cần |
| Thu hẹp codomain mà không kiểm tra ảnh | Có thể có đầu ra nằm ngoài tập đích mới | Chứng minh `f(A)⊆C` trước |
| Cho rằng đổi codomain không ảnh hưởng tính toàn ánh | Toàn ánh phụ thuộc vào codomain | Kiểm tra `f(A)=B` với codomain mới |
| Cho rằng hạn chế miền luôn bảo toàn toàn ánh | Ảnh có thể mất một số giá trị | Tính ảnh `f(S)` |
| Tạo hàm ngược khi hàm chưa song ánh | Có thể không có đầu vào duy nhất hoặc không phủ hết codomain | Kiểm tra đơn ánh và toàn ánh, hoặc điều chỉnh miền hợp lý |

## 14. Quy trình phân tích một thao tác trên hàm

Khi đề bài yêu cầu hạn chế, mở rộng hoặc đổi miền giá trị, hãy thực hiện:

1. **Viết định nghĩa ban đầu:** ghi đầy đủ `f:A→B` và quy tắc `f(x)`.
2. **Xác định thao tác:** tập đầu vào thay đổi, miền giá trị thay đổi hay cả hai?
3. **Kiểm tra điều kiện hợp lệ:** với codomain mới `C`, phải có `f(A)⊆C`; với mở rộng miền `A⊆D`, phải gán đúng một giá trị thuộc codomain cho mọi phần tử mới.
4. **Viết hàm mới:** ghi miền, codomain và quy tắc gán rõ ràng.
5. **Tính ảnh:** xác định tập kết quả thực tế của hàm mới.
6. **Kiểm tra tính chất:** đánh giá lại đơn ánh, toàn ánh, song ánh và khả năng có hàm ngược.
7. **Kiểm tra hành vi trên miền cũ:** nếu gọi là mở rộng, xác nhận mọi giá trị cũ được giữ nguyên.

Trước khi kết luận, tự hỏi:

- Đầu vào nào được phép đưa vào hàm sau thao tác?
- Mọi giá trị đầu ra có thuộc codomain mới không?
- Ảnh có thay đổi không, và nếu không thì vì sao?
- Tính chất đơn ánh phụ thuộc vào miền nào?
- Tính toàn ánh đang được xét đối với codomain nào?
- Nếu có yêu cầu mở rộng duy nhất, điều kiện nào xác định các giá trị mới?

## 15. Ghi nhớ

- Miền xác định là tập đầu vào; codomain là tập đích được khai báo; ảnh là tập các giá trị thực sự được tạo ra.
- Hạn chế hàm `f:A→B` lên `S⊆A` tạo hàm `f|S:S→B` với cùng giá trị trên các đầu vào còn lại.
- Mở rộng hàm sang miền lớn hơn phải giữ nguyên giá trị trên miền cũ; phần giá trị mới có thể không duy nhất.
- Đổi codomain thành `C` hợp lệ khi ảnh nằm trong `C`; chọn `C=f(A)` làm hàm toàn ánh.
- Mở rộng codomain không đổi ảnh hoặc tính đơn ánh, nhưng có thể làm mất tính toàn ánh.
- Hạn chế miền có thể biến hàm không đơn ánh thành đơn ánh, nhưng có thể làm mất tính toàn ánh lên codomain cũ.
- Hàm có nghịch đảo hai phía khi và chỉ khi song ánh; đôi khi có thể tạo song ánh bằng cách chọn miền và codomain phù hợp.
