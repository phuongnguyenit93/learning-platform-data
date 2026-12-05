# Chứng minh hai tập bằng nhau bằng hai quan hệ bao hàm

Trong chương **Tập hợp**, bài học này trình bày phương pháp chứng minh hai tập hợp bằng nhau bằng cách chứng minh mỗi tập là tập con của tập còn lại. Đây là một kỹ thuật nền tảng của toán rời rạc: thay vì so sánh trực tiếp hai tập, ta lấy một phần tử tùy ý và chứng minh nó thuộc tập thứ hai, sau đó thực hiện chiều ngược lại.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Phương pháp hai chiều bao hàm được dùng để chứng minh các đẳng thức tập hợp, xác minh kết quả truy vấn, phân tích tập dữ liệu và kiểm tra các phép biến đổi trên cấu trúc toán học.

Sau bài học, người học có thể:

- Phát biểu định nghĩa tập con và đẳng thức hai tập hợp.
- Chuyển mục tiêu `A = B` thành hai mục tiêu `A ⊆ B` và `B ⊆ A`.
- Viết chứng minh bao hàm bằng cách lấy phần tử tùy ý và suy luận từ điều kiện thuộc tập.
- Chứng minh các đẳng thức tập hợp cơ bản bằng phương pháp phần tử.
- Phân biệt bao hàm với bao hàm thực sự và nhận diện những suy luận thiếu một chiều.
- Dùng phương pháp này để xác minh đặc tả và phép biến đổi dữ liệu trong khoa học máy tính.

## 1. Tập con và quan hệ bao hàm

Cho hai tập hợp `A` và `B`. Ta nói `A` là **tập con** của `B`, ký hiệu `A ⊆ B`, nếu mọi phần tử thuộc `A` cũng thuộc `B`:

\[
A\subseteq B
\quad\Longleftrightarrow\quad
\forall x\,(x\in A\Rightarrow x\in B).
\]

Để chứng minh `A ⊆ B`, ta không cần liệt kê tất cả phần tử của `A`. Ta lấy một phần tử `x` tùy ý, giả sử `x ∈ A`, rồi chứng minh `x ∈ B`. Vì `x` được chọn tùy ý, kết luận đúng với mọi phần tử của `A`.

Một số tính chất cơ bản:

- **Phản xạ:** `A ⊆ A` với mọi tập `A`.
- **Bắc cầu:** nếu `A ⊆ B` và `B ⊆ C` thì `A ⊆ C`.
- **Tập rỗng:** `∅ ⊆ A` với mọi tập `A`, vì không có phần tử nào của `∅` có thể làm phản ví dụ.

Nếu `A ⊆ B` nhưng `A ≠ B`, ta nói `A` là **tập con thực sự** của `B`, ký hiệu `A ⊊ B` (một số tài liệu dùng `A ⊂ B`; cần xem quy ước ký hiệu của tài liệu). Bao hàm thực sự đòi hỏi có ít nhất một phần tử thuộc `B` nhưng không thuộc `A`.

## 2. Đẳng thức hai tập hợp và nguyên lý ngoại diên

Hai tập hợp `A` và `B` bằng nhau khi chúng có chính xác cùng các phần tử. Nguyên lý này được gọi là **nguyên lý ngoại diên của tập hợp**:

\[
A=B
\quad\Longleftrightarrow\quad
\forall x\,(x\in A\Longleftrightarrow x\in B).
\]

Từ định nghĩa tập con, ta có tiêu chuẩn tương đương:

\[
\boxed{A=B\quad\Longleftrightarrow\quad
(A\subseteq B)\land(B\subseteq A).}
\]

Đây là phương pháp **chứng minh bằng hai quan hệ bao hàm** hay **chứng minh hai chiều**. Ta tách mục tiêu thành hai phần:

1. Chứng minh `A ⊆ B`: mọi phần tử của `A` đều thuộc `B`.
2. Chứng minh `B ⊆ A`: mọi phần tử của `B` đều thuộc `A`.

Khi cả hai chiều đúng, mỗi tập chứa tất cả phần tử của tập kia. Do đó chúng có cùng các phần tử và bằng nhau.

Điểm cần nhớ là chỉ một chiều bao hàm chưa đủ. `A ⊆ B` chỉ cho biết `A` nằm trong `B`; `B` vẫn có thể chứa thêm phần tử. Muốn kết luận bằng nhau, phải chứng minh cả chiều ngược lại.

## 3. Mẫu chứng minh bằng hai quan hệ bao hàm

Khi cần chứng minh `A = B`, có thể trình bày theo khuôn sau:

```text
Ta chứng minh A = B.

Chiều 1: A ⊆ B.
Lấy x tùy ý và giả sử x ∈ A.
Từ định nghĩa của A và các giả thiết, suy ra x ∈ B.
Vậy A ⊆ B.

Chiều 2: B ⊆ A.
Lấy x tùy ý và giả sử x ∈ B.
Từ định nghĩa của B và các giả thiết, suy ra x ∈ A.
Vậy B ⊆ A.

Từ hai chiều bao hàm, kết luận A = B.
```

Trong mỗi chiều, phần tử `x` phải được chọn **tùy ý**. Không nên chọn một giá trị cụ thể rồi xem đó là chứng minh cho mọi phần tử, trừ khi tập đang xét thực sự chỉ có một phần tử và điều này đã được xác lập.

Một cách viết ngắn gọn hơn là bắt đầu từ `x ∈ A` và chứng minh tương đương `x ∈ B`, nhưng cần bảo đảm các phép biến đổi đều có thể đảo chiều. Nếu chỉ suy ra một chiều kéo theo, ta mới chứng minh được một quan hệ bao hàm.

## 4. Ví dụ 1: hai cách mô tả tập số chẵn

Xét hai tập con của số nguyên:

\[
A=\{n\in\mathbb Z\mid n\text{ là số chẵn}\},
\]

\[
B=\{2k\mid k\in\mathbb Z\}.
\]

Ta chứng minh `A = B`.

**Chiều 1: chứng minh `A ⊆ B`.** Lấy `n` tùy ý thuộc `A`. Theo định nghĩa của `A`, `n` là số nguyên chẵn. Do đó tồn tại `k ∈ ℤ` sao cho `n=2k`. Theo định nghĩa của `B`, ta có `n ∈ B`. Vậy `A ⊆ B`.

**Chiều 2: chứng minh `B ⊆ A`.** Lấy `n` tùy ý thuộc `B`. Theo định nghĩa của `B`, tồn tại `k ∈ ℤ` sao cho `n=2k`. Vì `k` là số nguyên nên `n` là số nguyên chẵn. Do đó `n ∈ A`. Vậy `B ⊆ A`.

Từ hai chiều, suy ra:

\[
\boxed{A=B.}
\]

Ví dụ cho thấy hai tập có thể được mô tả bằng ngôn ngữ khác nhau: một tập dùng tính chất “số chẵn”, tập kia dùng dạng biểu diễn `2k`. Chứng minh hai chiều xác nhận hai cách mô tả tạo ra cùng một tập.

## 5. Ví dụ 2: chứng minh luật phân phối của giao đối với hợp

Với ba tập `A`, `B`, `C`, ta chứng minh:

\[
\boxed{A\cap(B\cup C)=(A\cap B)\cup(A\cap C).}
\]

Theo định nghĩa:

- `x ∈ A ∩ (B ∪ C)` khi và chỉ khi `x ∈ A` và (`x ∈ B` hoặc `x ∈ C`).
- `x ∈ (A ∩ B) ∪ (A ∩ C)` khi và chỉ khi (`x ∈ A` và `x ∈ B`) hoặc (`x ∈ A` và `x ∈ C`).

Ta trình bày theo hai chiều.

**Chiều 1:** giả sử `x ∈ A ∩ (B ∪ C)`. Khi đó `x ∈ A` và `x ∈ B ∪ C`. Vì `x ∈ B ∪ C`, ta có `x ∈ B` hoặc `x ∈ C`.

- Nếu `x ∈ B`, thì `x ∈ A ∩ B`, nên `x ∈ (A ∩ B) ∪ (A ∩ C)`.
- Nếu `x ∈ C`, thì `x ∈ A ∩ C`, nên `x ∈ (A ∩ B) ∪ (A ∩ C)`.

Trong cả hai trường hợp, kết luận đều đúng. Vậy:

\[
A\cap(B\cup C)\subseteq(A\cap B)\cup(A\cap C).
\]

**Chiều 2:** giả sử `x ∈ (A ∩ B) ∪ (A ∩ C)`. Khi đó xảy ra ít nhất một trong hai trường hợp:

- `x ∈ A ∩ B`, suy ra `x ∈ A` và `x ∈ B`. Do đó `x ∈ B ∪ C`, nên `x ∈ A ∩ (B ∪ C)`.
- `x ∈ A ∩ C`, suy ra `x ∈ A` và `x ∈ C`. Do đó `x ∈ B ∪ C`, nên `x ∈ A ∩ (B ∪ C)`.

Vậy:

\[
(A\cap B)\cup(A\cap C)\subseteq A\cap(B\cup C).
\]

Từ hai chiều bao hàm, ta có đẳng thức cần chứng minh.

## 6. Ví dụ 3: hiệu hai tập và giao với phần bù

Cho `U` là tập nền, `A,B ⊆ U` và `Bᶜ = U \ B` là phần bù của `B` trong `U`. Hiệu hai tập được định nghĩa:

\[
A\setminus B=\{x\in U\mid x\in A\land x\notin B\}.
\]

Ta chứng minh:

\[
\boxed{A\setminus B=A\cap B^c.}
\]

**Chiều 1:** lấy `x ∈ A \ B`. Theo định nghĩa, `x ∈ A` và `x ∉ B`. Vì `x ∈ U` và không thuộc `B`, nên `x ∈ Bᶜ`. Do đó `x ∈ A ∩ Bᶜ`. Suy ra `A \ B ⊆ A ∩ Bᶜ`.

**Chiều 2:** lấy `x ∈ A ∩ Bᶜ`. Khi đó `x ∈ A` và `x ∈ Bᶜ`. Theo định nghĩa phần bù, `x ∈ U` và `x ∉ B`. Vì thế `x ∈ A \ B`. Suy ra `A ∩ Bᶜ ⊆ A \ B`.

Vậy hai tập bằng nhau. Ví dụ này nhấn mạnh rằng khi dùng phần bù, phải xác định tập nền `U`; nếu không nêu tập nền, ký hiệu phần bù có thể không rõ nghĩa.

## 7. Ví dụ 4: ảnh của hợp qua một hàm

Cho hàm `f: X → Y` và hai tập con `A,B ⊆ X`. Ảnh của tập `A` là:

\[
f(A)=\{f(x)\mid x\in A\}.
\]

Ta chứng minh:

\[
\boxed{f(A\cup B)=f(A)\cup f(B).}
\]

**Chiều 1:** lấy `y ∈ f(A ∪ B)`. Theo định nghĩa ảnh, tồn tại `x ∈ A ∪ B` sao cho `y=f(x)`. Vì `x ∈ A ∪ B`, ta có `x ∈ A` hoặc `x ∈ B`.

- Nếu `x ∈ A`, thì `y=f(x) ∈ f(A)`.
- Nếu `x ∈ B`, thì `y=f(x) ∈ f(B)`.

Do đó `y ∈ f(A) ∪ f(B)`, suy ra `f(A ∪ B) ⊆ f(A) ∪ f(B)`.

**Chiều 2:** lấy `y ∈ f(A) ∪ f(B)`. Khi đó `y ∈ f(A)` hoặc `y ∈ f(B)`.

- Nếu `y ∈ f(A)`, tồn tại `x ∈ A` sao cho `y=f(x)`. Vì `A ⊆ A ∪ B`, ta có `x ∈ A ∪ B`, nên `y ∈ f(A ∪ B)`.
- Nếu `y ∈ f(B)`, tồn tại `x ∈ B` sao cho `y=f(x)`. Vì `B ⊆ A ∪ B`, ta cũng có `y ∈ f(A ∪ B)`.

Vậy `f(A) ∪ f(B) ⊆ f(A ∪ B)`. Kết hợp hai chiều, ta có đẳng thức.

Đẳng thức này đúng với mọi hàm `f`, không cần giả thiết đơn ánh hay toàn ánh. Khi làm việc với giao của hai tập, ảnh của giao chỉ luôn được bao hàm trong giao của các ảnh; chiều ngược lại nói chung cần điều kiện bổ sung như tính đơn ánh. Không nên áp dụng máy móc luật phân phối của ảnh đối với hợp cho phép giao.

## 8. Cách dùng tương đương logic để rút gọn chứng minh

Một chứng minh bằng phần tử có thể được viết thành chuỗi tương đương:

\[
x\in A
\Longleftrightarrow P(x)
\Longleftrightarrow Q(x)
\Longleftrightarrow x\in B.
\]

Nếu mọi dấu `⇔` đều được giải thích bằng định nghĩa hoặc luật logic hợp lệ, ta có thể kết luận `A=B` theo nguyên lý ngoại diên.

Ví dụ, với `A,B,C` là các tập:

\[
\begin{aligned}
x\in A\cap(B\cup C)
&\Longleftrightarrow x\in A\land(x\in B\lor x\in C)\\
&\Longleftrightarrow (x\in A\land x\in B)\lor
                    (x\in A\land x\in C)\\
&\Longleftrightarrow x\in(A\cap B)\cup(A\cap C).
\end{aligned}
\]

Chuỗi tương đương này cô đọng hai chiều bao hàm vào một dòng lập luận. Tuy nhiên, nếu một bước chỉ là kéo theo `⇒` chứ không phải tương đương `⇔`, không thể kết luận hai tập bằng nhau chỉ từ chuỗi đó.

## 9. Chứng minh bao hàm thực sự

Để chứng minh `A ⊊ B`, cần có cả:

\[
A\subseteq B
\quad\text{và}\quad
\exists x\,(x\in B\land x\notin A).
\]

Phần thứ nhất chứng minh mọi phần tử của `A` nằm trong `B`. Phần thứ hai cung cấp một nhân chứng thuộc `B` nhưng không thuộc `A`, qua đó chứng minh hai tập không bằng nhau.

Ví dụ, `2ℤ ⊊ ℤ`:

- Mọi số nguyên chẵn đều là số nguyên, nên `2ℤ ⊆ ℤ`.
- Số `1` thuộc `ℤ` nhưng không thuộc `2ℤ`, nên `ℤ` có phần tử không thuộc `2ℤ`.

Do đó `2ℤ` là tập con thực sự của `ℤ`.

## 10. Các lỗi thường gặp

| Lỗi | Vì sao chưa đủ hoặc sai? | Cách khắc phục |
|---|---|---|
| Chỉ chứng minh `A ⊆ B` rồi kết luận `A = B` | `B` có thể chứa phần tử không thuộc `A` | Chứng minh thêm `B ⊆ A` |
| Chọn một phần tử cụ thể để chứng minh bao hàm | Một ví dụ không đại diện cho mọi phần tử | Lấy phần tử tùy ý trong tập nguồn |
| Bắt đầu từ `x ∈ A` nhưng dùng điều cần chứng minh `x ∈ B` | Lập luận vòng tròn | Chỉ dùng định nghĩa, giả thiết và kết quả đã được chứng minh |
| Đảo chiều một suy luận không tương đương | Có thể làm mất một chiều bao hàm | Kiểm tra điều kiện đảo chiều hoặc chứng minh riêng |
| Bỏ qua miền của biến | Có thể dùng sai tập nền, đặc biệt với phần bù | Ghi rõ `x ∈ U` hoặc miền đang xét |
| Nhầm `⊆` với `⊊` | Bao hàm không nhất thiết là bao hàm thực sự | Muốn chứng minh thực sự phải tìm phần tử của tập lớn không thuộc tập nhỏ |
| Dựa vào hình vẽ Venn như một chứng minh | Hình chỉ minh họa một cách bố trí, không bao quát mọi tập | Viết lập luận cho phần tử tùy ý |

Một lỗi khác là dùng số phần tử để thay thế hoàn toàn chứng minh bao hàm. Với tập hữu hạn, nếu đã chứng minh `A ⊆ B` và `|A|=|B|`, ta có thể suy ra `A=B`. Nhưng điều kiện hữu hạn và đẳng thức lực lượng phải được xác lập. Chỉ biết hai tập có cùng số phần tử không đủ để kết luận chúng bằng nhau; chẳng hạn `{1,2}` và `{3,4}` có cùng lực lượng nhưng không bằng nhau.

## 11. Liên hệ với đặc tả và xử lý dữ liệu

Phương pháp hai chiều bao hàm hữu ích khi hai biểu thức mô tả cùng một tập dữ liệu theo hai cách khác nhau.

**Ví dụ về lọc dữ liệu.** Giả sử `A` là tập bản ghi có trạng thái `active`, còn `B` là tập bản ghi được truy vấn bằng điều kiện `status = ACTIVE`. Muốn chứng minh hai cách lọc cho cùng kết quả, ta cần:

- Mọi bản ghi được đưa vào `A` đều thỏa điều kiện truy vấn của `B`.
- Mọi bản ghi được truy vấn đưa vào `B` đều thỏa định nghĩa của `A`.

Nếu chỉ chứng minh chiều đầu, truy vấn có thể bỏ sót bản ghi hợp lệ. Nếu chỉ chứng minh chiều sau, truy vấn có thể trả về bản ghi thừa. Hai chiều bảo đảm hai tập kết quả trùng nhau.

**Ví dụ về quyền truy cập.** Gọi `A` là tập người dùng được phép truy cập theo chính sách và `B` là tập người dùng mà hàm kiểm tra quyền trả về `true`. Chứng minh `A=B` cần xác nhận hàm chấp nhận mọi người dùng hợp lệ và không chấp nhận người dùng nào nằm ngoài chính sách.

Trong cả hai trường hợp, phần tử `x` có thể là bản ghi, người dùng, mã định danh hoặc đối tượng bất kỳ. Cấu trúc chứng minh không thay đổi: lấy một phần tử tùy ý, khai triển định nghĩa, rồi chứng minh điều kiện thành viên tương ứng.

## 12. Quy trình thực hiện

Khi cần chứng minh hai tập `A` và `B` bằng nhau, hãy thực hiện:

1. **Viết định nghĩa của hai tập:** chuyển mô tả bằng lời thành điều kiện thành viên `P(x)` và `Q(x)`.
2. **Xác định miền:** nêu rõ phần tử `x` lấy từ tập nền hoặc miền nào.
3. **Chứng minh chiều thứ nhất:** giả sử `x ∈ A`, dùng định nghĩa để suy ra `x ∈ B`.
4. **Chứng minh chiều thứ hai:** giả sử `x ∈ B`, dùng định nghĩa để suy ra `x ∈ A`.
5. **Kết luận:** viện dẫn tiêu chuẩn ngoại diên hoặc tiêu chuẩn hai bao hàm để kết luận `A=B`.
6. **Kiểm tra trường hợp biên:** xem xét tập rỗng, tập toàn phần, phần tử biên và các điều kiện của phần bù nếu có.

Trước khi hoàn tất, tự hỏi:

- Mỗi chiều có bắt đầu từ đúng giả thiết thuộc tập nguồn không?
- Phần tử được chọn có tùy ý không?
- Có sử dụng định nghĩa của tập đích để chứng minh thành viên không?
- Mọi phép biến đổi có thể đảo chiều hay chỉ là kéo theo?
- Hai tập có cùng tập nền và cùng cách diễn giải phần tử không?
- Nếu kết luận là bao hàm thực sự, đã đưa ra nhân chứng chứng minh hai tập khác nhau chưa?

## 13. Ghi nhớ

- `A ⊆ B` nghĩa là mọi phần tử của `A` đều thuộc `B`.
- Hai tập bằng nhau khi và chỉ khi mỗi tập là tập con của tập còn lại.
- Để chứng minh một chiều bao hàm, lấy phần tử tùy ý của tập nguồn và chứng minh nó thuộc tập đích.
- Để chứng minh đẳng thức, phải hoàn thành cả hai chiều; một chiều chỉ chứng minh được bao hàm.
- Có thể dùng chuỗi tương đương logic về điều kiện thành viên để viết chứng minh ngắn gọn.
- Bao hàm thực sự cần thêm một phần tử thuộc tập lớn nhưng không thuộc tập nhỏ.
- Phương pháp hai chiều giúp xác minh hai cách định nghĩa, lọc hoặc biểu diễn cùng một tập dữ liệu.
