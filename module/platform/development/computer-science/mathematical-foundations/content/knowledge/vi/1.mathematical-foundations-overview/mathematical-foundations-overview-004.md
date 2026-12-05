# Mệnh đề, định nghĩa, giả thiết, định lý và chứng minh

Trong chương **Bản đồ nền tảng toán**, bài học này thiết lập cách đọc và xây dựng một lập luận toán học: nhận diện điều đang được khẳng định, hiểu chính xác các thuật ngữ, xác định điều kiện được phép sử dụng, rồi chứng minh kết luận bằng những bước suy luận hợp lệ.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Năng lực cần rèn là lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Những năng lực đó đều dựa trên việc phát biểu mệnh đề rõ ràng và chứng minh được điều mình khẳng định.

Sau bài học, người học có thể:

- Phân biệt mệnh đề, vị từ, định nghĩa, giả thiết và kết luận.
- Đọc một phát biểu có lượng từ và xác định đúng miền giá trị.
- Viết một định lý dưới dạng điều kiện và kết luận, đồng thời phân biệt chiều thuận, chiều đảo và mệnh đề tương đương.
- Chọn cách chứng minh phù hợp, biết dùng phản ví dụ để bác bỏ phát biểu tổng quát.
- Trình bày một chứng minh đủ căn cứ để người khác kiểm tra từng bước.

## 1. Các thành phần của một lập luận toán học

Một lập luận thường bắt đầu bằng các khái niệm đã được định nghĩa và những mệnh đề được chấp nhận hoặc đã chứng minh. Từ đó, ta nêu giả thiết, suy luận và đi đến kết luận.

| Thành phần | Vai trò | Câu hỏi cần trả lời |
|---|---|---|
| Mệnh đề | Phát biểu có giá trị đúng hoặc sai xác định | Ta đang khẳng định điều gì? |
| Định nghĩa | Quy định chính xác ý nghĩa của một thuật ngữ | Thuật ngữ này có nghĩa là gì? |
| Giả thiết | Điều kiện được cho hoặc tạm chấp nhận trong phạm vi lập luận | Ta được phép sử dụng điều gì? |
| Kết luận | Điều cần suy ra từ giả thiết | Ta phải chứng minh điều gì? |
| Định lý | Mệnh đề toán học được xác lập bằng chứng minh | Kết luận nào đã được chứng minh dưới những điều kiện nào? |
| Chứng minh | Chuỗi suy luận hợp lệ từ căn cứ đến kết luận | Vì sao kết luận nhất thiết đúng? |

Các thành phần này có liên hệ nhưng không thay thế cho nhau. Một định nghĩa làm rõ ý nghĩa của khái niệm; nó không tự động chứng minh mọi tính chất của khái niệm đó. Một giả thiết cho phép ta bắt đầu suy luận; nó không phải kết luận cần chứng minh. Một ví dụ minh họa cách phát biểu hoạt động; nó không thay thế chứng minh cho mọi trường hợp.

## 2. Mệnh đề và vị từ

### 2.1. Mệnh đề là gì?

**Mệnh đề** là một câu khẳng định mà trong một cách diễn giải và miền xét đã xác định, ta có thể xác định nó đúng hoặc sai. Theo logic cổ điển, mỗi mệnh đề có đúng một trong hai giá trị chân lý: đúng hoặc sai.

Ví dụ:

- “Số 8 là số chẵn” là mệnh đề đúng.
- “Số 9 chia hết cho 2” là mệnh đề sai.
- “Mọi số nguyên tố lớn hơn 2 đều là số lẻ” là mệnh đề đúng.

Các câu hỏi, câu mệnh lệnh hoặc câu cảm thán không phải mệnh đề vì chúng không khẳng định một điều có giá trị đúng hoặc sai. Chẳng hạn, “Hãy tính tổng hai số” là một yêu cầu, không phải mệnh đề.

Một câu có vẻ là câu khẳng định vẫn có thể chưa xác định được giá trị chân lý nếu thiếu ngữ cảnh. Chẳng hạn, “Số này rất lớn” chưa rõ “số này” là số nào và “rất lớn” được hiểu theo tiêu chí nào. Muốn dùng nó trong chứng minh, cần xác định đối tượng và tiêu chuẩn cụ thể.

### 2.2. Vị từ và mệnh đề mở

Biểu thức chứa biến, chẳng hạn `P(x): x > 5`, thường được gọi là **vị từ** hoặc mệnh đề mở. Khi chưa biết `x` là gì và chưa lượng hóa biến, ta chưa thể kết luận biểu thức đúng hay sai.

Có hai cách thường dùng để biến vị từ thành mệnh đề:

1. Thay biến bằng một giá trị cụ thể. `P(8)` là mệnh đề đúng, còn `P(3)` là mệnh đề sai.
2. Dùng lượng từ để nói về các giá trị trong một miền xác định.

Hai lượng từ cơ bản là:

- `∀x ∈ S, P(x)`: với mọi phần tử `x` thuộc tập `S`, `P(x)` đúng.
- `∃x ∈ S, P(x)`: tồn tại ít nhất một phần tử `x` thuộc tập `S` sao cho `P(x)` đúng.

Ví dụ, `∀n ∈ ℤ, n² ≥ 0` là mệnh đề đúng. Mệnh đề `∃n ∈ ℤ, n² = 2` là sai vì không có số nguyên nào bình phương bằng 2.

**Miền giá trị là một phần của phát biểu.** Câu “mọi số đều có căn bậc hai” có thể đúng nếu “số” chỉ các số thực không âm và nói về căn bậc hai chính; nó sai nếu miền là toàn bộ số thực. Khi phát biểu định lý, phải ghi rõ miền đang xét hoặc xác định miền đó bằng ngữ cảnh không gây nhầm lẫn.

### 2.3. Thứ tự lượng từ làm thay đổi ý nghĩa

Không thể tùy ý đổi vị trí các lượng từ. Xét hai phát biểu:

\[
\forall x \in \mathbb{Z},\; \exists y \in \mathbb{Z}: y > x
\]

Phát biểu này đúng: với mỗi số nguyên `x`, ta chọn được `y = x + 1`.

Trong khi đó,

\[
\exists y \in \mathbb{Z},\; \forall x \in \mathbb{Z}: y > x
\]

là sai: không có một số nguyên cố định nào lớn hơn tất cả số nguyên.

Khi đọc đặc tả trong khoa học máy tính, thứ tự lượng từ có thể quyết định yêu cầu đang nói về một giá trị dùng chung cho mọi đầu vào hay một giá trị có thể thay đổi theo từng đầu vào.

## 3. Định nghĩa: cố định ý nghĩa của thuật ngữ

**Định nghĩa** quy định một thuật ngữ toán học được hiểu chính xác như thế nào trong phạm vi đang xét. Định nghĩa giúp loại bỏ cách hiểu mơ hồ và cho phép thay một khái niệm bằng điều kiện hình thức tương ứng khi lập luận.

Ví dụ, với `n ∈ ℤ`:

- `n` là **số chẵn** khi và chỉ khi tồn tại `k ∈ ℤ` sao cho `n = 2k`.
- `n` là **số lẻ** khi và chỉ khi tồn tại `k ∈ ℤ` sao cho `n = 2k + 1`.

Từ định nghĩa số chẵn, khi biết `n` chẵn, ta được phép viết `n = 2k` với một số nguyên `k`. Đây là bước chuyển từ ngôn ngữ thông thường sang biểu thức có thể thao tác trong chứng minh.

Một định nghĩa tốt cần:

- Nêu rõ đối tượng đang được định nghĩa và miền xét.
- Đưa ra điều kiện đủ chính xác để kiểm tra một đối tượng có thuộc khái niệm hay không.
- Tránh dùng chính thuật ngữ đang định nghĩa theo cách khiến lập luận vòng quanh.
- Dùng ký hiệu nhất quán và giải thích các biến, tập hợp xuất hiện trong định nghĩa.

Ví dụ về hàm đơn ánh: hàm `f: A → B` là **đơn ánh** nếu

\[
\forall x_1, x_2 \in A,\quad f(x_1) = f(x_2) \Rightarrow x_1 = x_2.
\]

Định nghĩa này nói rằng hai đầu vào có cùng đầu ra thì phải là cùng một đầu vào. Khi chứng minh một hàm đơn ánh, ta cần bắt đầu từ điều kiện `f(x₁) = f(x₂)` và suy ra `x₁ = x₂`.

Định nghĩa thường không được chứng minh như một định lý; nó thiết lập cách dùng thuật ngữ. Tuy vậy, các tính chất được suy ra từ định nghĩa vẫn cần lập luận. Ví dụ, sau khi định nghĩa số chẵn, mệnh đề “tổng hai số chẵn là số chẵn” vẫn cần được chứng minh.

## 4. Giả thiết và kết luận

**Giả thiết** là điều kiện được cho hoặc được tạm chấp nhận trong một lập luận. **Kết luận** là điều cần suy ra. Với một phát biểu dạng “nếu `P` thì `Q`”, ta viết:

\[
P \Rightarrow Q.
\]

Ở đây `P` là giả thiết và `Q` là kết luận. Một định lý có thể có nhiều giả thiết:

\[
(P_1 \land P_2 \land \cdots \land P_k) \Rightarrow Q.
\]

Điều này có nghĩa là nếu tất cả điều kiện `P₁, P₂, ..., Pₖ` cùng đúng thì `Q` phải đúng.

Ví dụ:

> Nếu `n` là số nguyên chẵn thì `n²` là số nguyên chẵn.

Giả thiết là `n ∈ ℤ` và `n` chẵn. Kết luận là `n²` chẵn. Điều kiện `n ∈ ℤ` rất quan trọng vì khái niệm chẵn/lẻ trong phát biểu này được định nghĩa cho số nguyên.

Khi phát biểu một định lý, hãy kiểm tra:

1. Đối tượng thuộc miền nào: số nguyên, số thực, tập hợp, đồ thị hay cấu trúc khác?
2. Những điều kiện nào phải đúng trước khi áp dụng định lý?
3. Kết luận chính xác là gì? Có đang khẳng định mạnh hơn điều đã được giả thiết cho phép không?
4. Có điều kiện ngầm nào như mẫu số khác 0, tập không rỗng hoặc đồ thị hữu hạn cần được nêu ra không?

Không được bỏ qua giả thiết khi áp dụng định lý. Nếu một định lý chỉ đúng cho số nguyên dương, ta không thể tự động dùng nó cho mọi số thực.

## 5. Định lý và các dạng phát biểu logic

**Định lý** là một mệnh đề toán học đã được chứng minh từ các định nghĩa, tiên đề, giả thiết và kết quả đã được xác lập trước đó. Một phát biểu chưa có chứng minh có thể là phỏng đoán, nhưng chưa nên trình bày như một định lý đã được thiết lập.

Trong tài liệu toán học, một số tên gọi thường gặp là:

- **Bổ đề (lemma):** kết quả trung gian được chứng minh để hỗ trợ chứng minh kết quả khác.
- **Định lý (theorem):** kết quả được xem là quan trọng hoặc cần sử dụng độc lập.
- **Hệ quả (corollary):** kết quả suy ra tương đối trực tiếp từ một định lý đã có.
- **Mệnh đề (proposition):** một kết quả có chứng minh, thường có phạm vi hoặc vai trò nhỏ hơn định lý chính trong tài liệu.

Các tên gọi này mô tả vai trò trình bày; tất cả kết quả được khẳng định là đúng đều cần có căn cứ hợp lệ.

### 5.1. Mệnh đề kéo theo

Mệnh đề `P ⇒ Q` chỉ sai trong trường hợp `P` đúng nhưng `Q` sai. Khi `P` sai, phát biểu kéo theo vẫn được xem là đúng trong logic cổ điển. Vì vậy, một định lý có điều kiện không khẳng định `Q` đúng trong mọi hoàn cảnh; nó chỉ đảm bảo `Q` khi các giả thiết `P` được thỏa mãn.

Ví dụ:

> Nếu một số nguyên chia hết cho 4 thì số đó chẵn.

Phát biểu đúng. Tuy nhiên, chiều đảo “nếu một số nguyên chẵn thì số đó chia hết cho 4” sai, vì số `2` là số chẵn nhưng không chia hết cho `4`.

Do đó, từ `P ⇒ Q` không được tự động suy ra `Q ⇒ P`.

### 5.2. Mệnh đề tương đương

Ký hiệu `P ⇔ Q` có nghĩa là cả hai chiều đều đúng:

\[
P \Leftrightarrow Q
\quad\text{tương đương với}\quad
(P \Rightarrow Q) \land (Q \Rightarrow P).
\]

Ta nói `P` là điều kiện đủ của `Q` và `Q` là điều kiện cần của `P` khi `P ⇒ Q`. Nếu `P ⇔ Q`, mỗi điều kiện vừa cần vừa đủ cho điều kiện còn lại.

Ví dụ, với số nguyên `n`, phát biểu “`n` chẵn khi và chỉ khi `n²` chẵn” cần được chứng minh theo hai chiều:

- Nếu `n` chẵn thì `n²` chẵn.
- Nếu `n²` chẵn thì `n` chẵn.

Chứng minh một chiều chưa đủ để kết luận hai mệnh đề tương đương.

### 5.3. Phủ định của mệnh đề có lượng từ

Phủ định của lượng từ phổ quát và tồn tại được xác định như sau:

\[
\neg(\forall x \in S, P(x)) \equiv \exists x \in S: \neg P(x),
\]

\[
\neg(\exists x \in S: P(x)) \equiv \forall x \in S, \neg P(x).
\]

Vì thế, để bác bỏ phát biểu “mọi phần tử của `S` đều có tính chất `P`”, chỉ cần tìm một phần tử thuộc `S` không có tính chất đó. Phần tử ấy được gọi là **phản ví dụ**.

## 6. Chứng minh là gì?

**Chứng minh** là một chuỗi hữu hạn các bước suy luận hợp lệ, trong đó mỗi bước dựa trên giả thiết, định nghĩa, tiên đề, quy tắc logic hoặc kết quả đã được chứng minh. Chuỗi suy luận phải đủ để người đọc thấy kết luận không thể sai nếu các căn cứ ban đầu đúng.

Một chứng minh không chỉ là lời giải thích trực giác. Hình vẽ, dữ liệu thực nghiệm hoặc nhiều ví dụ có thể giúp hình thành phỏng đoán, nhưng tự chúng không chứng minh một phát biểu đúng với mọi đối tượng trong miền xét.

### 6.1. Chứng minh trực tiếp

Để chứng minh `P ⇒ Q` trực tiếp, ta giả sử `P` đúng rồi dùng định nghĩa và các kết quả đã biết để suy ra `Q`.

**Ví dụ: Tổng hai số nguyên chẵn là số chẵn.**

Giả sử `a` và `b` là hai số nguyên chẵn. Theo định nghĩa, tồn tại `k, m ∈ ℤ` sao cho `a = 2k` và `b = 2m`. Khi đó:

\[
a + b = 2k + 2m = 2(k + m).
\]

Vì `k + m ∈ ℤ`, tổng `a + b` có dạng `2t` với `t ∈ ℤ`. Theo định nghĩa, `a + b` là số chẵn. Vậy tổng hai số nguyên chẵn luôn là số chẵn.

Điểm quan trọng của chứng minh là sử dụng đúng định nghĩa số chẵn và xác nhận `k + m` vẫn thuộc miền số nguyên.

### 6.2. Chứng minh phản đảo

Để chứng minh `P ⇒ Q`, ta có thể chứng minh mệnh đề phản đảo `¬Q ⇒ ¬P`. Hai mệnh đề này tương đương về mặt logic.

**Ví dụ: Nếu `n²` là số nguyên lẻ thì `n` là số nguyên lẻ.**

Ta chứng minh phản đảo: nếu `n` chẵn thì `n²` chẵn. Giả sử `n = 2k` với `k ∈ ℤ`. Khi đó:

\[
n^2 = (2k)^2 = 4k^2 = 2(2k^2).
\]

Vì `2k²` là số nguyên nên `n²` chẵn. Do đó, theo tính tương đương giữa mệnh đề và phản đảo, nếu `n²` lẻ thì `n` không chẵn. Mọi số nguyên đều chẵn hoặc lẻ, nên `n` lẻ.

### 6.3. Chứng minh phản chứng

Trong chứng minh phản chứng, ta giả sử điều cần chứng minh là sai, rồi suy ra một mâu thuẫn với giả thiết, định nghĩa hoặc kết quả đã biết. Vì giả sử phủ định dẫn đến mâu thuẫn, kết luận ban đầu phải đúng.

Khi cần chứng minh `P ⇒ Q`, ta có thể giả sử `P` đúng và `Q` sai, sau đó tìm mâu thuẫn. Cần chỉ rõ mâu thuẫn nằm ở đâu; chỉ nói “điều này vô lý” mà không giải thích thì chưa phải một chứng minh hoàn chỉnh.

### 6.4. Chứng minh theo trường hợp

Nếu miền xét được chia thành các trường hợp bao phủ mọi khả năng, ta có thể chứng minh kết luận trong từng trường hợp. Cần xác nhận hai điều:

- Các trường hợp đã nêu bao phủ toàn bộ miền đang xét.
- Kết luận được chứng minh trong từng trường hợp.

Ví dụ, khi xét một số nguyên `n`, ta có thể chia thành hai trường hợp `n` chẵn và `n` lẻ. Cách chia này đầy đủ vì theo phép chia có dư cho 2, mọi số nguyên có số dư 0 hoặc 1.

### 6.5. Chứng minh sự tồn tại

Để chứng minh `∃x ∈ S: P(x)`, cách trực tiếp nhất là đưa ra một đối tượng cụ thể `x₀ ∈ S` và kiểm tra `P(x₀)` đúng.

Ví dụ, phát biểu “với mọi số nguyên `n`, tồn tại số nguyên lớn hơn `n`” được chứng minh bằng cách chọn `m = n + 1`. Ta có `m ∈ ℤ` và `m > n`, nên đối tượng cần tìm tồn tại.

Một chứng minh tồn tại cũng có thể không chỉ ra trực tiếp đối tượng, nhưng khi đó phải có lập luận hợp lệ đủ để xác lập sự tồn tại. Trong khoa học máy tính, nếu mục tiêu là xây dựng thuật toán, việc chỉ chứng minh có một đối tượng mà không cung cấp cách tìm đối tượng có thể chưa đáp ứng yêu cầu thực thi.

### 6.6. Chứng minh tính duy nhất

Để chứng minh một đối tượng thỏa mãn điều kiện là duy nhất, thường thực hiện hai phần:

1. Chứng minh có ít nhất một đối tượng thỏa mãn điều kiện.
2. Giả sử có hai đối tượng bất kỳ cùng thỏa mãn điều kiện và chứng minh chúng bằng nhau.

Phần thứ nhất xác lập sự tồn tại; phần thứ hai loại trừ khả năng có hai nghiệm khác nhau. Chỉ chứng minh tồn tại không đủ để kết luận duy nhất.

### 6.7. Chứng minh bằng quy nạp toán học

Quy nạp toán học thường dùng để chứng minh một mệnh đề `P(n)` đúng với mọi số tự nhiên từ một giá trị bắt đầu `n₀` trở đi. Một chứng minh quy nạp chuẩn có hai bước:

1. **Cơ sở quy nạp:** chứng minh `P(n₀)` đúng.
2. **Bước quy nạp:** lấy `k ≥ n₀` tùy ý, giả sử `P(k)` đúng và chứng minh `P(k + 1)` đúng.

Khi cả hai bước hợp lệ, ta kết luận `P(n)` đúng với mọi `n ≥ n₀` trong miền số tự nhiên đang xét.

Ví dụ, chứng minh tổng `1 + 2 + ... + n = n(n + 1)/2` với mọi `n ≥ 1`:

- Cơ sở `n = 1`: hai vế đều bằng 1.
- Giả sử công thức đúng với `n = k`, tức `1 + 2 + ... + k = k(k + 1)/2`.
- Khi đó:

  \[
  \begin{aligned}
  1 + 2 + \cdots + k + (k+1)
  &= \frac{k(k+1)}{2} + (k+1) \\
  &= \frac{(k+1)(k+2)}{2}.
  \end{aligned}
  \]

  Đây chính là công thức tại `n = k + 1`.

Vậy công thức đúng với mọi số nguyên `n ≥ 1`. Không được bỏ qua cơ sở quy nạp hoặc chỉ kiểm tra một vài giá trị đầu; giả thiết quy nạp phải được dùng để chứng minh bước kế tiếp.

## 7. Phản ví dụ: cách bác bỏ một khẳng định tổng quát

Một phát biểu dạng `∀x ∈ S, P(x)` chỉ cần một phản ví dụ để chứng minh là sai. Phản ví dụ phải thuộc đúng miền `S` và làm cho `P(x)` sai.

Ví dụ, khẳng định sau là sai:

> Với mọi số nguyên `n`, nếu `n² > 4` thì `n > 2`.

Chọn `n = -3`. Ta có `n² = 9 > 4`, nhưng `-3` không lớn hơn `2`. Vì vậy `n = -3` là phản ví dụ và khẳng định đã cho sai.

Khi tìm phản ví dụ, nên thử các giá trị ở biên, giá trị âm, số 0, giá trị nhỏ nhất trong miền và những trường hợp có cấu trúc đặc biệt. Tuy nhiên, phản ví dụ chỉ bác bỏ phát biểu; nó không tự cho biết phát biểu sửa lại nào sẽ đúng.

## 8. Ví dụ tổng hợp: chứng minh một hàm là đơn ánh

Xét hàm:

\[
f: \mathbb{Z} \to \mathbb{Z},\qquad f(n) = 2n + 1.
\]

Ta muốn chứng minh `f` là đơn ánh. Theo định nghĩa, cần chứng minh với mọi `a, b ∈ ℤ`, nếu `f(a) = f(b)` thì `a = b`.

**Chứng minh.** Lấy tùy ý `a, b ∈ ℤ` và giả sử `f(a) = f(b)`. Theo công thức của hàm:

\[
2a + 1 = 2b + 1.
\]

Trừ 1 ở hai vế rồi chia cho 2, ta được `a = b`. Vì `a` và `b` được chọn tùy ý, điều kiện trong định nghĩa đơn ánh được thỏa mãn. Do đó `f` là đơn ánh.

Ví dụ này thể hiện một quy trình thường dùng: đọc định nghĩa của tính chất cần chứng minh, chuyển định nghĩa thành mục tiêu logic, lấy các đối tượng tùy ý trong đúng miền và suy luận từ giả thiết đến mục tiêu.

## 9. Ví dụ gắn với phân tích tăng trưởng thuật toán

Các phát biểu về độ phức tạp cũng là mệnh đề toán học và phải nêu rõ điều kiện. Chẳng hạn, để chứng minh `T(n) = 3n + 2` thuộc `O(n)` với `n` là số nguyên dương, ta dùng định nghĩa:

\[
T(n) \in O(n)
\quad\text{nếu tồn tại } c > 0, n_0 \text{ sao cho}
\quad 0 \le T(n) \le cn
\]

với mọi `n ≥ n₀`.

Chọn `c = 5` và `n₀ = 1`. Với mọi `n ≥ 1`:

\[
0 \le 3n + 2 \le 5n,
\]

vì `2 ≤ 2n`. Ta đã chỉ ra các hằng số thỏa mãn định nghĩa, nên `3n + 2 ∈ O(n)`.

Điều cần ghi nhớ là một nhận xét như “thuật toán này chạy tuyến tính” cần được chuyển thành phát biểu có miền đầu vào, đại lượng đo, mô hình tính toán và điều kiện rõ ràng. Sau đó mới có thể chứng minh bằng bất đẳng thức hoặc lập luận phù hợp.

## 10. Cách viết một chứng minh dễ kiểm tra

Một chứng minh tốt không nhất thiết dài. Nó cần có đủ căn cứ, đúng miền và không bỏ qua bước suy luận quan trọng. Có thể thực hiện theo quy trình sau:

1. **Viết lại mục tiêu:** xác định chính xác mệnh đề cần chứng minh, gồm miền giá trị và lượng từ.
2. **Liệt kê giả thiết:** ghi rõ dữ kiện được cho và các điều kiện áp dụng.
3. **Mở định nghĩa liên quan:** thay thuật ngữ bằng điều kiện hình thức khi điều đó giúp suy luận.
4. **Chọn chiến lược:** chứng minh trực tiếp, phản đảo, phản chứng, chia trường hợp, chứng minh tồn tại/duy nhất hoặc quy nạp.
5. **Trình bày từng bước:** với mỗi phép biến đổi, bảo đảm bước đó theo sau từ giả thiết, định nghĩa, quy tắc logic hoặc kết quả đã biết.
6. **Đối chiếu kết luận:** xác nhận điều vừa chứng minh đúng là mục tiêu ban đầu, không phải một mệnh đề gần giống hoặc chỉ một chiều của phát biểu.

Trước khi hoàn tất, hãy tự kiểm tra:

- Miền của mọi biến đã rõ chưa?
- Có dùng đủ các giả thiết và có vô tình thêm giả thiết mới không?
- Các lượng từ có đúng thứ tự và đúng phạm vi không?
- Nếu phát biểu có dạng “khi và chỉ khi”, cả hai chiều đã được chứng minh chưa?
- Mỗi phép chia, rút gọn hoặc biến đổi có hợp lệ trong trường hợp đang xét không?
- Nếu dùng quy nạp, cơ sở và bước quy nạp có đầy đủ không?
- Kết luận có theo đúng logic từ các bước trước không?

## 11. Những lỗi lập luận thường gặp

| Lỗi | Vì sao không hợp lệ? | Cách khắc phục |
|---|---|---|
| Dùng vài ví dụ để chứng minh mệnh đề “mọi” | Một số trường hợp đúng không đảm bảo mọi trường hợp đều đúng | Dùng chứng minh tổng quát; dùng phản ví dụ nếu muốn bác bỏ |
| Đảo chiều kéo theo | `P ⇒ Q` không tự động cho phép suy ra `Q ⇒ P` | Chứng minh riêng chiều đảo hoặc chỉ kết luận chiều đã chứng minh |
| Bỏ quên miền giá trị | Một biểu thức có thể đúng trên miền này nhưng sai trên miền khác | Nêu miền của từng biến và kiểm tra mọi phép toán |
| Dùng chính điều cần chứng minh làm căn cứ | Lập luận vòng tròn không cung cấp căn cứ độc lập | Truy về định nghĩa, tiên đề hoặc kết quả đã chứng minh trước đó |
| Chia cho một biểu thức có thể bằng 0 | Phép biến đổi không tương đương trong trường hợp mẫu bằng 0 | Chứng minh mẫu khác 0 hoặc tách riêng trường hợp mẫu bằng 0 |
| Chỉ chứng minh tồn tại khi yêu cầu duy nhất | Có thể có nhiều đối tượng cùng thỏa mãn điều kiện | Chứng minh thêm rằng hai đối tượng bất kỳ thỏa mãn đều bằng nhau |
| Bỏ qua cơ sở quy nạp | Không có điểm bắt đầu để áp dụng bước quy nạp | Chứng minh mệnh đề tại giá trị khởi đầu trước |

Khi phát hiện lỗi, hãy xác định bước đầu tiên không còn được bảo đảm bởi các căn cứ trước đó. Việc sửa đúng bước này thường rõ ràng hơn việc viết lại toàn bộ chứng minh mà không biết lập luận đã sai ở đâu.

## 12. Kết nối với tư duy khoa học máy tính

Trong khoa học máy tính, mệnh đề và chứng minh xuất hiện khi đặc tả dữ liệu, xác minh hàm, phân tích thuật toán và lập luận về trạng thái chương trình.

- **Đặc tả:** điều kiện đầu vào và đầu ra có thể được viết thành các mệnh đề. Một hàm chỉ được bảo đảm kết quả khi tiền điều kiện của nó được thỏa mãn.
- **Tính đúng đắn:** chứng minh thuật toán trả về kết quả thỏa mãn hậu điều kiện cho mọi đầu vào hợp lệ. Với vòng lặp, một bất biến vòng lặp là mệnh đề cần được chứng minh đúng khi khởi tạo, được bảo toàn sau mỗi vòng và đủ mạnh để suy ra kết quả khi kết thúc.
- **Cấu trúc dữ liệu:** các tính chất như thứ tự của cây tìm kiếm hoặc tính duy nhất của khóa cần được phát biểu chính xác và duy trì qua các thao tác cập nhật.
- **Độ phức tạp:** các khẳng định về `O`, `Ω` hoặc `Θ` phải được chứng minh từ định nghĩa bằng các cận và hằng số phù hợp.
- **Mô hình hóa:** lượng từ, quan hệ kéo theo và định nghĩa giúp chuyển yêu cầu bằng ngôn ngữ tự nhiên thành điều kiện có thể phân tích hoặc kiểm tra.

Khi một yêu cầu phần mềm được diễn đạt bằng câu như “mọi phần tử đều duy nhất” hoặc “kết quả luôn được sắp xếp”, hãy chuyển nó thành mệnh đề có miền, điều kiện và lượng từ rõ ràng. Sau đó xác định bằng chứng nào cần có để bảo đảm tính chất ấy. Đây là nền tảng để đi từ một chương trình có vẻ chạy đúng trên vài ví dụ đến một lập luận có cơ sở về tính đúng đắn.

## 13. Ghi nhớ

- Mệnh đề là câu khẳng định có giá trị đúng hoặc sai xác định trong một miền và cách diễn giải đã rõ.
- Định nghĩa cố định ý nghĩa của thuật ngữ; giả thiết cung cấp điều kiện để suy luận; kết luận là điều cần suy ra.
- Định lý là kết quả được xác lập bằng chứng minh. Mệnh đề kéo theo chỉ bảo đảm kết luận khi giả thiết đúng; tương đương cần chứng minh cả hai chiều.
- Chứng minh phải dựa trên các căn cứ hợp lệ. Ví dụ giúp minh họa, còn một phản ví dụ đủ để bác bỏ một khẳng định phổ quát.
- Chọn phương pháp chứng minh theo cấu trúc bài toán và luôn kiểm tra miền giá trị, lượng từ, giả thiết cùng từng bước suy luận.
