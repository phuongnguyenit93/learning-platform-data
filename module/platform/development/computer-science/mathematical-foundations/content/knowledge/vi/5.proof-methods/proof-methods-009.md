# Chứng minh tính duy nhất

Trong chương **Phương pháp chứng minh**, bài học này trình bày cách chứng minh một đối tượng thỏa mãn điều kiện là duy nhất. Trọng tâm là phân biệt sự tồn tại với tính duy nhất, phát biểu đúng lượng từ và xây dựng lập luận cho thấy hai đối tượng bất kỳ cùng thỏa mãn điều kiện phải là một đối tượng.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Chứng minh tính duy nhất giúp xác lập rằng một đặc tả xác định đúng một kết quả, một cấu trúc có đúng một phần tử đặc biệt hoặc một bài toán có một nghiệm duy nhất.

Sau bài học, người học có thể:

- Phân biệt “có ít nhất một”, “có nhiều nhất một” và “có đúng một” đối tượng.
- Viết phát biểu tồn tại duy nhất bằng lượng từ và vị từ.
- Tách chứng minh duy nhất thành phần tồn tại và phần nhiều nhất một.
- Chứng minh hai đối tượng tùy ý cùng thỏa một tính chất phải bằng nhau.
- Chọn cách lập luận trực tiếp, phản chứng hoặc sử dụng tính đơn ánh và các tính chất cấu trúc.
- Phân biệt duy nhất theo nghĩa bằng nhau với duy nhất đến một quan hệ tương đương.
- Áp dụng tư duy duy nhất khi chứng minh tính đúng đắn của đặc tả và thuật toán.

## 1. Ba yêu cầu khác nhau: tồn tại, nhiều nhất một và duy nhất

Cho miền đối tượng `D` và vị từ `P(x)`, biểu thị rằng `x` có tính chất cần xét. Có ba phát biểu cần phân biệt:

| Phát biểu | Ý nghĩa | Ký hiệu |
|---|---|---|
| Tồn tại | Có ít nhất một đối tượng thỏa `P` | `∃x ∈ D: P(x)` |
| Nhiều nhất một | Không có hai đối tượng khác nhau cùng thỏa `P` | `∀x,y ∈ D: (P(x) ∧ P(y)) → x = y` |
| Tồn tại duy nhất | Có ít nhất một đối tượng thỏa `P` và mọi đối tượng thỏa `P` đều bằng nó | `∃!x ∈ D: P(x)` |

“Nhiều nhất một” cho phép không có đối tượng nào. “Tồn tại duy nhất” yêu cầu có một đối tượng và không có đối tượng thứ hai khác nó.

Ví dụ, trong một tập rỗng, phát biểu “có nhiều nhất một phần tử thỏa `P`” đúng một cách hiển nhiên, nhưng phát biểu “có duy nhất một phần tử thỏa `P`” sai vì không có phần tử nào. Vì vậy, chỉ chứng minh rằng hai đối tượng cùng thỏa điều kiện thì bằng nhau chưa đủ để kết luận đối tượng tồn tại duy nhất.

## 2. Định nghĩa hình thức của tồn tại duy nhất

Ký hiệu `∃!x ∈ D: P(x)` được khai triển thành:

\[
\exists x \in D\;\left(
P(x) \land \forall y \in D\,(P(y) \to y=x)
\right).
\]

Đọc theo lời:

> Có một đối tượng `x` thuộc `D` thỏa mãn `P`, và mọi đối tượng `y` thuộc `D` nếu cũng thỏa mãn `P` thì phải bằng `x`.

Một cách viết tương đương, tách rõ hai phần, là:

\[
\underbrace{\exists x \in D\;P(x)}_{\text{tồn tại}}
\quad\land\quad
\underbrace{\forall x,y \in D\,
((P(x)\land P(y))\to x=y)}_{\text{nhiều nhất một}}.
\]

Do đó, quy trình chứng minh một đối tượng tồn tại duy nhất luôn gồm hai nhiệm vụ:

1. **Chứng minh tồn tại:** tìm hoặc xây dựng một đối tượng cụ thể và xác minh nó thỏa điều kiện.
2. **Chứng minh tính duy nhất:** giả sử có hai đối tượng bất kỳ cùng thỏa điều kiện rồi suy ra chúng bằng nhau.

Hai nhiệm vụ có thể được trình bày trong cùng một chứng minh, nhưng cần bảo đảm cả hai đều có căn cứ.

## 3. Cách chứng minh phần tồn tại

Phần tồn tại thường được chứng minh bằng cách đưa ra một nhân chứng cụ thể. Gọi đối tượng được chọn là `a`; ta cần xác nhận:

\[
a \in D \quad\text{và}\quad P(a).
\]

Ví dụ, để chứng minh phương trình `3x + 5 = 20` có nghiệm thực, chọn `x = 5`. Ta có `3·5 + 5 = 20`, nên `5` là một nghiệm thuộc `ℝ`.

Trong các bài toán phức tạp, nhân chứng có thể được tạo ra bằng một phép dựng, một thuật toán hoặc một định lý tồn tại đã biết. Dù dùng cách nào, cần nêu rõ đối tượng thuộc miền nào và vì sao nó thỏa điều kiện.

Nếu đề bài đã cho sẵn một đối tượng và yêu cầu chứng minh nó là duy nhất, không cần chứng minh lại sự tồn tại của đối tượng đó nếu sự tồn tại đã được giả thiết. Tuy nhiên, khi kết luận “tồn tại duy nhất”, phải xác định rõ phần tồn tại dựa trên giả thiết hay đã được chứng minh trong bài.

## 4. Cách chứng minh tính nhiều nhất một

Đây là phần cốt lõi của chứng minh duy nhất. Ta lấy hai đối tượng tùy ý `x` và `y` trong miền `D`, giả sử cả hai đều thỏa `P`, rồi chứng minh `x = y`:

\[
\text{Lấy tùy ý }x,y\in D.\quad
P(x),P(y)\quad\Rightarrow\quad x=y.
\]

Vì `x` và `y` được chọn tùy ý, kết luận đúng với mọi cặp đối tượng thỏa điều kiện. Không được chọn hai đối tượng có thêm tính chất đặc biệt mà đề bài không bảo đảm.

Một khung chứng minh thường dùng:

```text
Giả sử x và y đều thuộc miền D và cùng thỏa mãn P.
Từ P(x), suy ra các hệ thức hoặc tính chất cần thiết.
Từ P(y), suy ra các hệ thức hoặc tính chất tương ứng.
Kết hợp các hệ thức để chứng minh x = y.
Vậy có nhiều nhất một đối tượng thỏa mãn P.
```

Điểm kết thúc phải là **bằng nhau** theo đúng khái niệm bằng nhau trong bài toán. Nếu chỉ chứng minh hai đối tượng có cùng một tính chất phụ, chưa chắc đã đủ để kết luận chúng bằng nhau.

## 5. Ví dụ 1: phương trình có nghiệm duy nhất

Xét phương trình trên tập số thực:

\[
3x+5=20.
\]

Ta chứng minh phương trình có đúng một nghiệm.

**Bước 1 — Tồn tại.** Chọn `x = 5`. Thay vào phương trình:

\[
3\cdot 5+5=20.
\]

Vậy `5` là một nghiệm thực.

**Bước 2 — Duy nhất.** Giả sử `x` và `y` đều là nghiệm thực. Khi đó:

\[
3x+5=20,\qquad 3y+5=20.
\]

Trừ hai đẳng thức cho nhau:

\[
3x-3y=0
\quad\Rightarrow\quad
3(x-y)=0.
\]

Vì `3 ≠ 0`, suy ra `x-y=0`, tức `x=y`.

Hai phần trên chứng minh có nghiệm và mọi nghiệm đều bằng `5`. Do đó phương trình có duy nhất một nghiệm thực là `x=5`.

**Nhận xét:** Trong phần duy nhất, ta không chỉ thay `x=5` rồi kết luận. Việc thay giá trị chứng minh một nghiệm tồn tại; phép so sánh hai nghiệm bất kỳ mới chứng minh không có nghiệm khác.

## 6. Ví dụ 2: phần tử đơn vị của một phép toán là duy nhất

Một **monoid** là một tập `M` cùng phép toán hai ngôi `⋆` thỏa tính kết hợp và có phần tử đơn vị hai phía. Phần tử `e` là đơn vị nếu với mọi `a ∈ M`:

\[
e\star a=a\quad\text{và}\quad a\star e=a.
\]

Ta chứng minh phần tử đơn vị là duy nhất.

Giả sử `e` và `e'` đều là phần tử đơn vị của cùng monoid. Vì `e` là đơn vị, áp dụng tính chất với `a=e'`:

\[
e\star e'=e'.
\]

Vì `e'` cũng là đơn vị, áp dụng tính chất với `a=e`:

\[
e\star e'=e.
\]

Hai vế trái là cùng một biểu thức, nên:

\[
e=e\star e'=e'.
\]

Vậy bất kỳ hai phần tử đơn vị nào cũng bằng nhau; monoid có nhiều nhất một phần tử đơn vị. Theo định nghĩa monoid, phần tử đơn vị tồn tại, nên phần tử đơn vị là duy nhất.

Ví dụ này minh họa một kỹ thuật quan trọng: **đưa hai đối tượng đặc biệt vào cùng một biểu thức**. Từ định nghĩa của từng đối tượng, ta chứng minh biểu thức ấy bằng cả đối tượng thứ nhất lẫn đối tượng thứ hai.

## 7. Ví dụ 3: phần tử lớn nhất trong một thứ tự bộ phận là duy nhất

Cho tập có quan hệ thứ tự bộ phận `≤`. Phần tử `m` được gọi là **phần tử lớn nhất** nếu:

\[
\forall x\in D,\quad x\le m.
\]

Giả sử `m` và `n` đều là phần tử lớn nhất. Vì `m` lớn nhất và `n ∈ D`, ta có `n ≤ m`. Vì `n` lớn nhất và `m ∈ D`, ta có `m ≤ n`. Tính phản đối xứng của quan hệ thứ tự bộ phận cho:

\[
m\le n\land n\le m\quad\Rightarrow\quad m=n.
\]

Vậy một tập có nhiều nhất một phần tử lớn nhất. Kết luận này không khẳng định tập nào cũng có phần tử lớn nhất; sự tồn tại phải được chứng minh riêng.

**Phân biệt phần tử lớn nhất và phần tử tối đại:** phần tử lớn nhất phải lớn hơn hoặc bằng mọi phần tử. Phần tử tối đại chỉ không có phần tử nào lớn hơn nó một cách nghiêm ngặt. Một tập có thể có nhiều phần tử tối đại, nên không thể áp dụng chứng minh duy nhất của phần tử lớn nhất cho mọi phần tử tối đại.

## 8. Các chiến lược chứng minh tính duy nhất

Không có một kỹ thuật duy nhất phù hợp cho mọi bài toán. Ta chọn chiến lược dựa trên định nghĩa của đối tượng và thông tin mà giả thiết cung cấp.

### 8.1. Chứng minh trực tiếp bằng đẳng thức

Đây là cách phổ biến nhất:

1. Giả sử `x` và `y` cùng thỏa điều kiện.
2. Viết các hệ thức suy ra từ điều kiện của `x` và `y`.
3. Biến đổi để thu được `x=y`.

Cách này phù hợp với phương trình, nghiệm của hệ phương trình, phần tử đơn vị và các đối tượng được xác định bằng đẳng thức.

### 8.2. Chứng minh bằng phản chứng

Ta giả sử tồn tại hai đối tượng khác nhau cùng thỏa `P`, tức:

\[
P(x)\land P(y)\land x\ne y.
\]

Sau đó suy ra mâu thuẫn với giả thiết, định nghĩa hoặc một định lý đã biết. Vì không thể có hai đối tượng khác nhau cùng thỏa điều kiện, tính nhiều nhất một được xác lập.

Phản chứng hữu ích khi giả thiết `x ≠ y` tạo ra một cấu trúc dễ khai thác, chẳng hạn hai nghiệm khác nhau dẫn đến hai giá trị mâu thuẫn hoặc hai phần tử cực trị vi phạm tính phản đối xứng.

### 8.3. Quy về tính đơn ánh

Một hàm `f: A → B` là đơn ánh nếu:

\[
\forall x,y\in A,\quad f(x)=f(y)\Rightarrow x=y.
\]

Nếu điều kiện cần chứng minh có thể được biểu diễn thành `f(x)=c`, ta có thể dùng tính đơn ánh để chứng minh có nhiều nhất một nghiệm: nếu `f(x)=c` và `f(y)=c` thì `f(x)=f(y)`, do đó `x=y`.

Ví dụ, hàm `f(x)=3x+5` trên `ℝ` là đơn ánh vì:

\[
3x+5=3y+5\Rightarrow 3x=3y\Rightarrow x=y.
\]

Vì vậy, phương trình `f(x)=20` có nhiều nhất một nghiệm. Kết hợp với nhân chứng `x=5`, ta có nghiệm duy nhất.

### 8.4. Dùng tính phản đối xứng hoặc tính duy nhất của cấu trúc

Trong tập có thứ tự bộ phận, nếu hai phần tử cùng lớn nhất thì mỗi phần tử phải nhỏ hơn hoặc bằng phần tử kia; tính phản đối xứng cho chúng bằng nhau. Trong các cấu trúc đại số, có thể dùng tính kết hợp, phần tử đơn vị hoặc nghịch đảo để đưa hai ứng viên về cùng biểu thức.

Khi dùng một tính chất cấu trúc, cần nêu đúng tiên đề hoặc định lý cho phép kết luận bằng nhau. Chẳng hạn, tính phản xạ và bắc cầu không đủ để suy ra hai phần tử bằng nhau; cần tính phản đối xứng.

## 9. Chứng minh duy nhất của giá trị hàm và kết quả thuật toán

Một hàm toán học gán cho mỗi đầu vào đúng một đầu ra. Tính duy nhất của đầu ra được thể hiện bởi:

\[
\forall x\in A,\;\exists!y\in B:\;R(x,y),
\]

trong đó `R(x,y)` mô tả quan hệ giữa đầu vào và đầu ra. Phát biểu này gồm:

- Với mỗi `x ∈ A`, có ít nhất một `y ∈ B` sao cho `R(x,y)`.
- Với mỗi `x ∈ A`, nếu `y₁` và `y₂` đều liên hệ với `x`, thì `y₁=y₂`.

Hai phần bảo đảm quan hệ xác định một hàm toàn phần từ `A` đến `B`. Nếu chỉ chứng minh nhiều nhất một đầu ra mà không chứng minh có đầu ra, quan hệ có thể là hàm từng phần hoặc không xác định tại một số đầu vào.

Trong kiểm chứng thuật toán, có thể phát biểu:

> Với mỗi đầu vào hợp lệ `x`, tồn tại duy nhất kết quả `y` thỏa đặc tả `Spec(x,y)`.

Để chứng minh, cần chứng minh thuật toán luôn tạo ra một kết quả hợp lệ và không thể có hai kết quả khác nhau cùng thỏa đặc tả. Phần tồn tại thường gắn với tính kết thúc và tính đúng đắn của thuật toán; phần duy nhất gắn với mức độ xác định của đặc tả.

Nếu đặc tả cho phép nhiều kết quả hợp lệ, thuật toán vẫn có thể đúng khi trả về một trong số đó. Khi ấy, yêu cầu là tồn tại một kết quả hợp lệ, không phải tồn tại duy nhất một kết quả.

## 10. Duy nhất theo nghĩa bằng nhau và duy nhất đến tương đương

Không phải bài toán nào cũng yêu cầu hai biểu diễn phải bằng nhau từng ký hiệu. Đôi khi điều cần chứng minh là hai đối tượng tương đương theo một quan hệ `~` đã xác định.

Ví dụ, hai phân số `1/2` và `2/4` có cách viết khác nhau nhưng biểu diễn cùng một số hữu tỉ. Nếu đối tượng được xét là cặp số nguyên dùng để biểu diễn phân số, có thể có nhiều cặp khác nhau. Nếu đối tượng được xét là lớp tương đương của các cặp theo quan hệ đồng giá trị, chúng biểu diễn cùng một phần tử của tập số hữu tỉ.

Khi đề bài yêu cầu **duy nhất đến tương đương**, điều cần chứng minh là:

\[
P(x)\land P(y)\Rightarrow x\sim y,
\]

chứ không nhất thiết `x=y` theo biểu diễn thô. Cần xác định quan hệ tương đương trước khi chứng minh và kiểm tra nó thực sự là quan hệ tương đương (phản xạ, đối xứng, bắc cầu) nếu lập luận dựa trên lớp tương đương.

Một ví dụ khác là cấu trúc chỉ được xác định duy nhất đến đẳng cấu. Hai đồ thị có thể có tên đỉnh hoặc cách biểu diễn khác nhau nhưng đẳng cấu. Khi nói “đồ thị được xác định duy nhất đến đẳng cấu”, ta chứng minh mọi hai cấu trúc thỏa điều kiện đều đẳng cấu, không nhất thiết bằng nhau như các tập có nhãn.

Vì vậy, trước khi bắt đầu chứng minh, cần hỏi “duy nhất theo quan hệ nào?”: bằng nhau, cùng giá trị, cùng lớp tương đương hay đẳng cấu.

## 11. Phạm vi của tính duy nhất và vai trò của giả thiết

Tính duy nhất luôn phụ thuộc vào miền và các điều kiện của bài toán. Một đối tượng có thể duy nhất trong một miền nhưng không duy nhất trong miền lớn hơn.

Ví dụ, phương trình `x²=1` có hai nghiệm trong `ℝ`, là `1` và `-1`. Nếu thêm điều kiện `x>0`, phương trình chỉ còn nghiệm `1`. Kết luận duy nhất chỉ đúng khi miền và điều kiện đã được nêu rõ.

Khi phát biểu một kết quả duy nhất, hãy ghi rõ:

- Miền của các đối tượng đang xét.
- Các giả thiết mà đối tượng phải thỏa mãn.
- Khái niệm bằng nhau hoặc tương đương được dùng.
- Kết luận là tồn tại duy nhất, nhiều nhất một hay duy nhất đến một quan hệ tương đương.

Không được loại một ứng viên bằng cách dùng giả thiết mạnh hơn những gì đề bài cung cấp. Cũng không được mở rộng kết luận ra ngoài miền đã chứng minh.

## 12. Những lỗi thường gặp

| Lỗi | Vì sao chưa đủ hoặc sai? | Cách khắc phục |
|---|---|---|
| Chỉ tìm được một đối tượng thỏa điều kiện | Chứng minh tồn tại, chưa loại trừ đối tượng khác | So sánh hai đối tượng tùy ý cùng thỏa điều kiện |
| Chỉ chứng minh hai ứng viên phải bằng nhau | Chứng minh nhiều nhất một; có thể không có ứng viên nào | Bổ sung phần tồn tại |
| Chọn một ứng viên đặc biệt khi chứng minh duy nhất | Không đại diện cho mọi đối tượng thỏa điều kiện | Lấy hai ứng viên tùy ý và chỉ dùng giả thiết chung |
| Chứng minh hai đối tượng có cùng một tính chất phụ rồi kết luận bằng nhau | Tính chất phụ có thể không xác định duy nhất đối tượng | Dùng định nghĩa hoặc tính chất đủ để suy ra đẳng thức |
| Quên miền xét | Tính duy nhất có thể thay đổi theo miền | Ghi miền và điều kiện ngay trong phát biểu |
| Nhầm duy nhất với duy nhất đến tương đương | Đòi hỏi kết luận mạnh hơn hoặc yếu hơn đề bài | Xác định quan hệ so sánh trước khi chứng minh |
| Dùng tính phản xạ thay cho phản đối xứng | `x≤y` và `y≤x` chưa đủ nếu quan hệ không phản đối xứng | Nêu rõ tính phản đối xứng của quan hệ thứ tự |

## 13. Quy trình viết chứng minh tính duy nhất

Khi gặp yêu cầu “chứng minh đối tượng thỏa điều kiện là duy nhất”, có thể dùng quy trình sau:

1. **Xác định vị từ:** viết điều kiện của đối tượng thành `P(x)` và ghi miền `D`.
2. **Tách mục tiêu:** xác định đề bài cần tồn tại duy nhất hay chỉ cần nhiều nhất một.
3. **Chứng minh tồn tại nếu cần:** đưa ra nhân chứng `a ∈ D` và kiểm tra `P(a)`.
4. **Lấy hai ứng viên tùy ý:** giả sử `x,y ∈ D` và `P(x), P(y)` cùng đúng.
5. **So sánh hai ứng viên:** khai thác định nghĩa, phương trình, tính đơn ánh hoặc tính chất cấu trúc để suy ra `x=y` (hoặc `x~y` nếu đề bài yêu cầu duy nhất đến tương đương).
6. **Kết luận đúng phạm vi:** nêu rõ đã chứng minh tồn tại, nhiều nhất một hay tồn tại duy nhất trong miền nào.

Trước khi hoàn tất, tự kiểm tra:

- Đã chứng minh có đối tượng hay mới chỉ chứng minh không thể có hai đối tượng khác nhau?
- Hai ứng viên được chọn có thật sự tùy ý không?
- Mọi bước biến đổi có sử dụng đúng giả thiết và định nghĩa không?
- Kết luận bằng nhau có đúng với loại đối tượng đang xét không?
- Nếu chỉ duy nhất đến tương đương, quan hệ tương đương đã được xác định rõ chưa?

## 14. Ghi nhớ

- “Tồn tại duy nhất” gồm hai phần: có ít nhất một đối tượng và có nhiều nhất một đối tượng thỏa điều kiện.
- Để chứng minh nhiều nhất một, lấy hai đối tượng tùy ý cùng thỏa điều kiện và suy ra chúng bằng nhau.
- Chứng minh trực tiếp, phản chứng, tính đơn ánh và các tính chất cấu trúc là những chiến lược thường dùng.
- Tính duy nhất phụ thuộc vào miền, giả thiết và khái niệm bằng nhau được chọn.
- “Duy nhất đến tương đương” chỉ yêu cầu hai ứng viên tương đương theo quan hệ đã nêu, không nhất thiết bằng nhau trong cách biểu diễn.
- Trong đặc tả phần mềm, cần chứng minh cả việc kết quả tồn tại và việc không có hai kết quả khác nhau cùng thỏa đặc tả nếu yêu cầu là kết quả duy nhất.
