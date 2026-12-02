# Lộ trình từ đọc ký hiệu đến chứng minh và xây dựng mô hình

Học nền tảng toán cho khoa học máy tính không chỉ là ghi nhớ công thức. Bạn cần đọc đúng một phát biểu, biết các giả định của nó, phân biệt ví dụ với chứng minh và chuyển một yêu cầu thành mô hình có thể phân tích.

Những năng lực này phát triển theo một chuỗi: **đọc ký hiệu → diễn đạt ý nghĩa → kiểm tra bằng trường hợp nhỏ → lập luận → chứng minh → xây dựng và đánh giá mô hình**. Các bước hỗ trợ lẫn nhau. Khi mô hình hóa một yêu cầu, bạn có thể phát hiện mình chưa hiểu rõ một lượng từ; khi viết chứng minh, bạn có thể phải sửa lại giả định ban đầu.

Trong chương **Bản đồ nền tảng toán**, bài học này cung cấp lộ trình thực hành cho chuỗi năng lực đó. Một ví dụ xuyên suốt về kiểm tra mã định danh trùng sẽ nối ký hiệu tập hợp, hàm, logic, phép đếm, bất biến và phân tích thuật toán.

## 1. Đích đến: đọc được, giải thích được và bảo vệ được kết luận

Ba mức độ sau khác nhau:

1. **Nhận ra ký hiệu:** biết `∀` thường được đọc là “với mọi”.
2. **Hiểu phát biểu:** biết “với mọi phần tử” đang nói đến miền nào và điều kiện gì.
3. **Lập luận được:** giải thích vì sao phát biểu đúng, hoặc đưa ra phản ví dụ hợp lệ nếu nó sai.

Chẳng hạn, xét:

\[
\forall x\in\mathbb{Z},\quad x^2\ge0.
\]

Một người nhận ra ký hiệu có thể đọc thành lời. Một người hiểu phát biểu biết rằng biến `x` là số nguyên và kết luận áp dụng cho mọi số nguyên, kể cả số âm và `0`. Một người lập luận được sẽ dùng tính chất của phép nhân hoặc thứ tự để giải thích vì sao bình phương không âm, thay vì chỉ thử vài giá trị.

Khi chuyển sang phần mềm, mục tiêu tương tự là:

- Đọc được điều kiện hợp lệ của đầu vào.
- Diễn đạt chính xác kết quả mà chương trình cần tạo.
- Chứng minh hoặc kiểm tra có hệ thống rằng cách làm thỏa yêu cầu.
- Nêu được giả định và giới hạn của kết luận.

## 2. Bản đồ các năng lực

| Chặng | Câu hỏi bạn cần trả lời | Sản phẩm có thể tự kiểm tra |
|---|---|---|
| Đọc ký hiệu | Mỗi biến, phép toán và miền có nghĩa gì? | Một bản diễn giải bằng lời |
| Đọc cấu trúc logic | Điều gì được giả định? Điều gì phải kết luận? | Các mệnh đề và lượng từ được tách rõ |
| Khảo sát ví dụ | Trường hợp nào thỏa, không thỏa hoặc nằm ở biên? | Bảng ví dụ và phản ví dụ |
| Dùng định nghĩa | Từ ngữ quan trọng đã được định nghĩa thế nào? | Một phát biểu không dựa vào từ mơ hồ |
| Chứng minh | Mỗi kết luận suy ra từ đâu? | Chuỗi lập luận có căn cứ |
| Lập luận về thuật toán | Tính chất nào được giữ qua từng bước? | Bất biến, điều kiện dừng và hậu điều kiện |
| Xây dựng mô hình | Đã giữ lại và bỏ qua những yếu tố nào? | Biến, miền, ràng buộc và giới hạn áp dụng |

Đây là lộ trình theo năng lực, không phải lịch học cố định. Bạn có thể dành nhiều thời gian hơn ở một chặng, hoặc quay lại chặng trước khi gặp một khái niệm mới.

## 3. Chặng thứ nhất: đọc ký hiệu như đọc một ngôn ngữ

Đừng cố đọc cả công thức ngay từ đầu. Hãy xác định danh từ, miền, quan hệ và phép toán của nó.

### 3.1. Lập bảng ký hiệu theo ngữ cảnh

| Ký hiệu | Cách hiểu cơ bản | Điều cần kiểm tra |
|---|---|---|
| `x ∈ A` | `x` thuộc tập `A` | `x` là phần tử loại gì? |
| `A ⊆ B` | Mọi phần tử của `A` đều thuộc `B` | Có cho phép `A=B` không? Với ký hiệu này, có |
| `|A|` | Số phần tử của tập hữu hạn `A` | Đang đếm tập nào? |
| `f: A → B` | Hàm có miền xác định `A` và đối miền `B` | Mỗi đầu vào có đúng một đầu ra không? |
| `P ∧ Q` | `P` và `Q` cùng đúng | Hai vế là những mệnh đề nào? |
| `P ⇒ Q` | Nếu `P` thì `Q` | Đâu là giả định, đâu là kết luận? |
| `∀x ∈ A` | Với mọi `x` trong `A` | Phạm vi của lượng từ kéo dài đến đâu? |
| `∃x ∈ A` | Có ít nhất một `x` trong `A` | Cần tìm một ví dụ chứng minh tồn tại |
| `∑` | Tổng theo một chỉ số | Chỉ số bắt đầu, kết thúc và số hạng là gì? |

Bảng này là điểm khởi đầu. Ý nghĩa đầy đủ vẫn phụ thuộc ngữ cảnh. Chẳng hạn, dấu `|` cũng xuất hiện trong ký hiệu giá trị tuyệt đối; phải xem biểu thức bên trong là một số hay một tập hợp.

### 3.2. Phân biệt phần tử với tập hợp

Cho:

\[
A=\{1,2,3\}.
\]

Ta có:

\[
2\in A,\qquad\{2\}\subseteq A.
\]

Biểu thức thứ nhất nói về một phần tử. Biểu thức thứ hai nói về một tập con. Nhầm hai tầng này thường kéo theo lỗi khi đọc quan hệ, tập lũy thừa và kiểu dữ liệu chứa các bộ sưu tập.

Tương tự, cặp có thứ tự `(a,b)` khác với tập `{a,b}`. Với cặp, vị trí là một phần của thông tin.

### 3.3. Luôn ghi miền của biến

Biểu thức:

\[
x^2=2
\]

có nghiệm trên miền số thực nhưng không có nghiệm trên miền số nguyên. Không thể thảo luận tính tồn tại của nghiệm mà bỏ qua miền.

Trong khoa học máy tính, miền còn có thể là:

- Chỉ số hợp lệ của một mảng.
- Tập trạng thái của giao thức.
- Các chuỗi trên một bảng chữ cái.
- Tập người dùng của hệ thống.
- Những số nguyên có thể biểu diễn bằng một kiểu dữ liệu cụ thể.

Một kết luận đúng trên số nguyên toán học có thể không áp dụng nguyên vẹn cho phép tính số nguyên có giới hạn nếu có tràn số.

### 3.4. Thực hành dịch qua lại

Với mỗi công thức, hãy làm hai việc:

1. Viết lại bằng lời mà giữ nguyên ý nghĩa.
2. Từ lời diễn giải đó, viết lại công thức mà không nhìn bản gốc.

Ví dụ:

\[
\forall x\in A,\quad f(x)\in B.
\]

Diễn giải: “Với mỗi đầu vào `x` thuộc `A`, giá trị `f(x)` thuộc `B`”.

Nếu bản diễn giải trở thành “có một đầu vào cho kết quả trong `B`”, bạn đã đổi lượng từ và thay đổi phát biểu.

## 4. Chặng thứ hai: tách cấu trúc logic trước khi tính toán

Một phát biểu dài nên được tách thành miền, giả định và kết luận.

### 4.1. Không đảo chiều kéo theo

Từ:

\[
P\Rightarrow Q
\]

không được tự suy ra:

\[
Q\Rightarrow P.
\]

Ví dụ, “nếu số nguyên chia hết cho `4` thì nó chẵn” là đúng. “Nếu chẵn thì chia hết cho `4`” sai vì `2` là phản ví dụ.

Điều này giúp đọc đặc tả chương trình. “Đầu ra thành công thì dữ liệu hợp lệ” và “dữ liệu hợp lệ thì đầu ra thành công” là hai yêu cầu khác nhau.

### 4.2. Phân biệt lượng từ và thứ tự lượng từ

Hai phát biểu:

\[
\forall x\in\mathbb{Z},\ \exists y\in\mathbb{Z}: y>x
\]

và:

\[
\exists y\in\mathbb{Z},\ \forall x\in\mathbb{Z}: y>x
\]

không có cùng ý nghĩa.

Phát biểu thứ nhất nói: với mỗi `x`, có thể chọn một `y` lớn hơn nó; chọn `y=x+1` là được.

Phát biểu thứ hai đòi một số nguyên `y` duy nhất lớn hơn mọi số nguyên. Điều đó không thể xảy ra, vì có thể chọn `x=y` hoặc `x=y+1`.

Khi đọc yêu cầu “mỗi người dùng có thể truy cập một tài liệu”, cần hỏi tài liệu có thể khác nhau theo người dùng hay phải là cùng một tài liệu cho tất cả.

### 4.3. Phủ định đúng để tìm phản ví dụ

Phủ định của:

\[
\forall x\in A,\ P(x)
\]

là:

\[
\exists x\in A:\neg P(x).
\]

Muốn bác bỏ một phát biểu phổ quát, chỉ cần một phần tử trong đúng miền làm phát biểu sai.

Phủ định của “mọi mã đều khác nhau” là “có ít nhất hai vị trí khác nhau chứa cùng mã”. Nó không phải “mọi mã đều giống nhau”.

Cách phủ định đúng giúp thiết kế trường hợp kiểm thử lỗi và xác định chính xác loại bằng chứng mà thuật toán phải tìm.

## 5. Chặng thứ ba: dùng ví dụ để khám phá, dùng phản ví dụ để bác bỏ

Ví dụ giúp kiểm tra bạn có hiểu định nghĩa không. Nó chưa tự trở thành chứng minh cho một phát biểu áp dụng trên miền vô hạn hoặc một miền hữu hạn chưa được xét đầy đủ.

### 5.1. Dùng ba nhóm trường hợp

Khi gặp một điều kiện hoặc thuật toán, chuẩn bị:

- **Trường hợp thỏa:** minh họa điều kiện hoạt động như mong đợi.
- **Trường hợp không thỏa:** chỉ ra tình huống cần bị loại.
- **Trường hợp biên:** rỗng, một phần tử, giá trị nhỏ nhất, phần tử lặp hoặc ngưỡng chuyển trạng thái.

Ví dụ, với yêu cầu “dãy không có phần tử trùng”:

| Dãy | Kết quả mong đợi | Điều được kiểm tra |
|---|---|---|
| `[A,B,C]` | Đúng | Trường hợp thông thường không trùng |
| `[A,B,A]` | Sai | Trùng ở hai vị trí cách xa |
| `[A,A]` | Sai | Trùng ngay cạnh nhau |
| `[A]` | Đúng | Chỉ một phần tử |
| `[]` | Đúng theo đặc tả không trùng | Không có cặp vị trí vi phạm |

Nếu nghiệp vụ không cho phép dãy rỗng, đó là một điều kiện hợp lệ bổ sung. Không nên âm thầm trộn nó với điều kiện “không trùng”.

### 5.2. Một phản ví dụ phải thỏa giả định

Giả sử phát biểu chỉ áp dụng cho số nguyên dương. Dùng số âm để bác bỏ nó là không hợp lệ.

Tương tự, nếu thuật toán yêu cầu đầu vào đã sắp xếp, một ví dụ không sắp xếp có thể cho thấy điều gì xảy ra ngoài tiền điều kiện, nhưng chưa bác bỏ tính đúng đắn trên miền đầu vào đã cam kết.

Cần kiểm tra hai điều: ví dụ có nằm trong miền đang xét không, và nó có thật sự làm kết luận sai không?

### 5.3. Từ dữ liệu đến phỏng đoán

Một quy trình học hiệu quả là:

1. Thử vài trường hợp nhỏ.
2. Nhận ra một mẫu.
3. Viết mẫu đó thành một phát biểu.
4. Tìm phản ví dụ.
5. Nếu chưa tìm được, chọn phương pháp chứng minh phù hợp.

“Chưa tìm thấy phản ví dụ” là thông tin hữu ích, nhưng chưa đủ để kết luận phát biểu đúng.

## 6. Chặng thứ tư: dựa vào định nghĩa để bắt đầu chứng minh

Nhiều chứng minh trở nên dễ bắt đầu khi thay một thuật ngữ bằng định nghĩa của nó.

Ví dụ, để chứng minh một hàm `f` là đơn ánh, ta cần chứng minh:

\[
\forall x,y\in A,\quad f(x)=f(y)\Rightarrow x=y.
\]

Cách bắt đầu tự nhiên là chọn hai đầu vào tùy ý `x,y ∈ A`, giả sử `f(x)=f(y)`, rồi suy ra `x=y`.

### 6.1. Một ví dụ chứng minh trực tiếp

Cho:

\[
f:\mathbb{Z}\to\mathbb{Z},\qquad f(x)=2x+1.
\]

Muốn chứng minh `f` đơn ánh:

- Chọn `x,y ∈ ℤ` tùy ý.
- Giả sử `f(x)=f(y)`.
- Khi đó `2x+1=2y+1`.
- Trừ `1` rồi chia `2`, suy ra `x=y`.

Vì `x,y` tùy ý, điều kiện đơn ánh đúng trên toàn bộ miền.

Ta không chỉ kiểm tra rằng `f(1)`, `f(2)`, `f(3)` khác nhau. Chứng minh làm việc với hai đầu vào bất kỳ.

### 6.2. Nhận diện một số phương pháp cơ bản

| Phương pháp | Khi nào thường hữu ích? | Cách khởi đầu |
|---|---|---|
| Trực tiếp | Có định nghĩa hoặc phép biến đổi dẫn từ giả định đến kết luận | Giả sử tiền đề đúng rồi suy luận |
| Phản đảo | Mệnh đề “nếu không có kết luận thì không có giả định” dễ chứng minh hơn | Chứng minh `¬Q ⇒ ¬P` thay cho `P ⇒ Q` |
| Phản chứng | Giả sử kết luận sai dẫn đến mâu thuẫn rõ ràng | Nêu giả sử đối lập và chỉ ra mâu thuẫn |
| Chia trường hợp | Miền được tách thành các nhóm bao phủ đầy đủ | Chứng minh lần lượt cho từng nhóm |
| Quy nạp | Tính chất được đánh chỉ số theo số nguyên và có cấu trúc từng bước | Chứng minh cơ sở và bước chuyển |

Các phương pháp này không phải công thức điền chỗ trống. Mỗi bước vẫn cần một lý do hợp lệ.

### 6.3. Phân biệt giả định với điều đang cần chứng minh

Một lỗi thường gặp là dùng chính kết luận làm căn cứ. Chẳng hạn, khi cần chứng minh một vòng lặp giữ được các phần tử khác nhau, không thể viết “các phần tử khác nhau nên bước thêm là an toàn” mà không chứng minh điều kiện đó ở bước hiện tại.

Hãy đánh dấu mỗi dòng trong lập luận thuộc một trong các loại:

- Giả định của bài toán.
- Định nghĩa.
- Kết quả đã biết.
- Suy ra từ những dòng trước.

Nếu một dòng không thuộc loại nào rõ ràng, có thể đó là một khoảng trống cần giải thích.

## 7. Ví dụ xuyên suốt: kiểm tra danh sách mã định danh

Một hệ thống nhận danh sách mã của các bản ghi và cần biết có mã nào xuất hiện ở hai vị trí khác nhau hay không.

Câu hỏi nghe đơn giản, nhưng muốn xây dựng mô hình đúng, phải làm rõ “cùng mã” nghĩa là gì.

### 7.1. Chốt phạm vi và quan hệ bằng nhau

Giả sử bài toán đã quy định:

- Mỗi mã là một chuỗi thuộc tập `D`.
- Hai mã bằng nhau khi các chuỗi bằng nhau chính xác.
- Thứ tự đầu vào được giữ.
- Cho phép danh sách rỗng.
- Chỉ cần trả về đúng/sai, không cần liệt kê các bản ghi trùng.

Theo quy tắc này, `"ab"` và `"AB"` là hai mã khác nhau. Nếu nghiệp vụ không phân biệt hoa thường hoặc bỏ khoảng trắng ở hai đầu, cần định nghĩa một bước chuẩn hóa và dùng kết quả chuẩn hóa để so sánh.

Chứng minh thuật toán đúng theo quan hệ bằng nhau đã chọn chưa chứng minh quan hệ đó phản ánh đúng nghiệp vụ. Hai việc đều cần được kiểm tra.

### 7.2. Chuyển đầu vào thành đối tượng toán học

Gọi `n ≥ 0` là độ dài danh sách. Tập chỉ số hợp lệ là:

\[
I_n=\{i\in\mathbb{Z}\mid0\le i<n\}.
\]

Danh sách được xem như một hàm:

\[
a:I_n\to D,\qquad i\mapsto a_i.
\]

Dùng hàm giữ được thông tin vị trí. Nếu ngay từ đầu thay danh sách bằng tập các mã, ta đã loại bỏ số lần xuất hiện và không còn thấy trực tiếp các vị trí trùng.

Điều kiện cần kiểm tra là:

\[
\operatorname{Unique}(a)
\Leftrightarrow
\forall i,j\in I_n,\quad a_i=a_j\Rightarrow i=j.
\]

Nói cách khác, hàm gán vị trí cho mã phải là đơn ánh.

Một dạng tương đương là:

\[
\forall i,j\in I_n,\quad i<j\Rightarrow a_i\ne a_j.
\]

Phủ định của tính duy nhất là:

\[
\exists i,j\in I_n:\quad i<j\land a_i=a_j.
\]

Đây là một mô hình đủ rõ để dùng làm đặc tả cho thuật toán.

### 7.3. Xét thuật toán trực tiếp bằng cặp vị trí

Cách đầu tiên là so sánh mọi cặp `i<j`:

```text
isUnique(a):
    với i từ 0 đến n - 1:
        với j từ i + 1 đến n - 1:
            nếu a[i] bằng a[j]:
                trả về false
    trả về true
```

Nếu thuật toán trả về `false`, nó đã tìm được một cặp vị trí làm đặc tả sai. Nếu đi hết các cặp mà không thấy bằng nhau, mọi cặp cần xét đều khác nhau, nên danh sách là duy nhất.

Với trường hợp không có mã trùng, số phép so sánh là:

\[
\binom n2=\frac{n(n-1)}2.
\]

Công thức cũng cho `0` khi `n=0` hoặc `n=1`. Điều này khớp với thực tế không có cặp hai vị trí khác nhau để so sánh.

Đếm ở đây giúp thấy chi phí tăng bậc hai theo số phần tử, nếu coi mỗi phép so sánh mã có chi phí hằng. Khi độ dài chuỗi cũng thay đổi, cần bổ sung chi phí so sánh chuỗi.

## 8. Chặng thứ năm: dùng bất biến để chứng minh thuật toán từng bước

Ta muốn tránh so sánh một mã với mọi mã còn lại. Một cách khác là giữ tập những mã đã thấy.

```text
isUnique(a):
    seen = tập rỗng
    i = 0

    trong khi i < n:
        nếu a[i] thuộc seen:
            trả về false

        thêm a[i] vào seen
        i = i + 1

    trả về true
```

Để chứng minh, cần mô tả chính xác ý nghĩa của `seen` tại mỗi bước.

### 8.1. Phát biểu bất biến

Tại đầu mỗi vòng lặp mà thuật toán đi tới, với chỉ số `i`:

1. `0 ≤ i ≤ n`.
2. `seen` chứa đúng các giá trị ở những vị trí trước `i`.
3. Các giá trị ở những vị trí trước `i` đôi một khác nhau.

Phần thứ hai viết là:

\[
\operatorname{seen}=\{a_k\mid k\in I_n,\ 0\le k<i\}.
\]

Phần thứ ba viết là:

\[
\forall p,q\in I_n,\quad
(0\le p<q<i)\Rightarrow a_p\ne a_q.
\]

Không đủ nếu chỉ nói “`seen` là tập nên không có phần tử trùng”. Bản thân tập luôn không chứa phần tử lặp, kể cả khi đầu vào đã có phần tử trùng. Điều cần giữ là tính duy nhất của đoạn đầu vào đã xử lý.

### 8.2. Khởi tạo

Khi `i=0`, chưa có vị trí nào được xử lý và `seen=∅`.

- Giới hạn chỉ số đúng vì `n ≥ 0`.
- Tập giá trị ở đoạn rỗng đúng là tập rỗng.
- Không có cặp vị trí trước `0` để vi phạm tính khác nhau.

Vì vậy, bất biến đúng trước vòng lặp đầu tiên.

### 8.3. Bảo toàn hoặc phát hiện bằng chứng vi phạm

Giả sử bất biến đúng ở đầu một vòng có `i<n`.

**Trường hợp `a[i] ∈ seen`:** theo ý nghĩa của `seen`, tồn tại vị trí `k<i` với `a_k=a_i`. Hai vị trí khác nhau chứa cùng mã, nên trả về `false` là đúng.

**Trường hợp `a[i] ∉ seen`:** mã hiện tại khác mọi mã trước đó. Đoạn cũ đã đôi một khác nhau theo bất biến. Sau khi thêm `a[i]` và tăng `i`, đoạn mới vẫn đôi một khác nhau, và `seen` chứa đúng các giá trị của đoạn mới.

Bất biến được giữ cho vòng tiếp theo.

### 8.4. Kết luận khi kết thúc bình thường

Nếu vòng lặp kết thúc mà chưa trả về `false`, ta có `i=n`.

Theo bất biến, các giá trị ở mọi vị trí trước `n`, tức toàn bộ danh sách, đôi một khác nhau. Vì vậy, trả về `true` là đúng.

Hai dạng kết thúc đã được xét: phát hiện trùng và đi hết đầu vào.

### 8.5. Chứng minh dừng

Tính đúng của đầu ra chưa đủ nếu thuật toán có thể chạy mãi. Ở mỗi vòng tiếp tục, `i` tăng một đơn vị và không vượt `n`.

Đại lượng:

\[
n-i
\]

là số nguyên không âm và giảm đúng một sau mỗi bước tiếp tục. Nó không thể giảm mãi. Thuật toán sẽ kết thúc sau nhiều nhất `n` vòng, hoặc sớm hơn khi phát hiện mã trùng.

Lập luận về đầu ra kết hợp với lập luận dừng cho tính đúng đắn toàn phần trong mô hình đã nêu.

## 9. Chặng thứ sáu: nối chứng minh với phân tích chi phí

Hai thuật toán cùng thỏa đặc tả có thể có chi phí khác nhau.

- Thuật toán xét từng cặp có tối đa `n(n−1)/2` phép so sánh.
- Thuật toán dùng `seen` có tối đa `n` lần kiểm tra thuộc và `n` lần thêm.

Nhưng không thể chỉ đếm số dòng mã rồi kết luận thuật toán thứ hai luôn chạy thời gian tuyến tính. Cần nêu mô hình chi phí của tập `seen`.

Nếu phép kiểm tra thuộc và phép thêm có chi phí kỳ vọng hằng dưới các giả định của cấu trúc băm phù hợp, tổng chi phí kỳ vọng có thể là `O(n)`, khi coi chi phí băm và so sánh một mã là hằng. Nếu dùng cấu trúc mà kiểm tra thuộc phải quét tất cả phần tử hiện có, tổng chi phí có thể trở lại bậc hai.

Ngoài thời gian, thuật toán `seen` cần lưu tối đa `n` mã khác nhau. Cách xét cặp không cần tập phụ như vậy.

Một báo cáo phân tích cần nói rõ:

- Tham số kích thước là số mã, tổng độ dài mã hay cả hai.
- Chi phí nào được xem là hằng.
- Đang xét trường hợp xấu nhất, trung bình hay kỳ vọng.
- Bộ nhớ phụ nào được sử dụng.

Chứng minh tính đúng đắn trả lời “kết quả có thỏa đặc tả không?”. Phân tích chi phí trả lời “để có kết quả đó cần bao nhiêu tài nguyên?”. Hai câu hỏi cần những lập luận riêng.

## 10. Chặng thứ bảy: đánh giá mô hình trước khi áp dụng vào hệ thống thật

Mô hình kiểm tra mã trùng còn bỏ qua nhiều yếu tố có thể xuất hiện trong một hệ thống thực tế:

- Chuỗi mã có thể chứa giá trị thiếu hoặc sai định dạng.
- Các nguồn dữ liệu có thể dùng quy tắc chuẩn hóa khác nhau.
- Dữ liệu có thể đến theo luồng và không vừa bộ nhớ.
- Nhiều tiến trình có thể đồng thời thêm mã.
- Tính duy nhất có thể chỉ cần trong một nhóm hoặc trong một khoảng thời gian.

Không cần đưa mọi yếu tố vào bài toán đầu tiên. Tuy nhiên, phải biết phạm vi của kết luận.

Ví dụ, chứng minh `isUnique` đúng trên một danh sách cố định không tự chứng minh rằng “kiểm tra rồi ghi” là an toàn khi nhiều tiến trình cùng ghi vào cơ sở dữ liệu. Khi yêu cầu đổi sang môi trường đồng thời, trạng thái, thao tác và ràng buộc của mô hình phải được mở rộng.

### Một bản mô hình tối thiểu

Trước khi giải một bài toán mới, viết ngắn gọn:

| Thành phần | Câu cần trả lời |
|---|---|
| Mục tiêu | Cần tìm, kiểm tra, đếm hay tối ưu điều gì? |
| Đối tượng | Có những thực thể và miền giá trị nào? |
| Trạng thái | Thông tin nào thay đổi, thông tin nào cố định? |
| Quan hệ | Các đối tượng bằng nhau, phụ thuộc hoặc kết nối theo quy tắc nào? |
| Ràng buộc | Những cấu hình hoặc bước chuyển nào hợp lệ? |
| Đầu ra | Kết quả cần có ý nghĩa chính xác gì? |
| Giả định | Đang bỏ qua những yếu tố nào? |
| Tiêu chí đánh giá | Cần chứng minh đúng, đo sai số hay phân tích tài nguyên? |

Các khái niệm logic, tập hợp, quan hệ, hàm, đếm và đồ thị trở thành công cụ điền vào bản mô hình này.

## 11. Cách tự học mà không bỏ qua mắt xích

### 11.1. Tạo một trang ký hiệu có ví dụ

Với mỗi ký hiệu mới, ghi một định nghĩa ngắn, một ví dụ đúng và một ví dụ dễ nhầm. Ưu tiên cách dùng trong bài toán đang học thay vì chép một danh sách ký hiệu quá dài.

### 11.2. Viết lại định nghĩa trước khi dùng định lý

Nếu đang học đơn ánh, quan hệ tương đương hoặc đường đi, hãy viết định nghĩa trước khi giải bài tập. Nhiều lỗi xuất phát từ việc chỉ nhớ hình dung mà quên điều kiện chính xác.

### 11.3. Giữ sổ phản ví dụ

Ghi các lỗi như đảo kéo theo, đổi thứ tự lượng từ, quên trường hợp rỗng hoặc nhầm tập với dãy. Mỗi lỗi nên có một phản ví dụ nhỏ. Những ví dụ này giúp bạn kiểm tra mô hình mới nhanh hơn.

### 11.4. Viết chứng minh ngắn nhưng đủ cầu nối

Mỗi đoạn nên có mục tiêu rõ ràng: khởi tạo, bảo toàn, kết luận hoặc dừng. Không cần kéo dài những phép biến đổi hiển nhiên, nhưng phải giải thích bước mà kết luận phụ thuộc vào.

### 11.5. So sánh mô hình với yêu cầu ban đầu

Sau khi giải xong, đọc lại câu hỏi bằng lời. Kiểm tra xem mô hình có bỏ mất thứ tự, số lần xuất hiện, điều kiện hợp lệ hoặc phạm vi áp dụng nào không.

Một lời giải chặt chẽ cho mô hình sai vẫn chưa giải được yêu cầu ban đầu.

## 12. Bài tập tự kiểm tra

### Bài 1 — Đọc và phủ định

Cho:

\[
\forall x\in A,\quad f(x)\ne0.
\]

Hãy đọc bằng lời và viết phủ định.

**Gợi ý trả lời:** mọi phần tử của `A` đều được `f` ánh xạ đến giá trị khác `0`. Phủ định là tồn tại `x ∈ A` sao cho `f(x)=0`.

### Bài 2 — Kiểm tra chiều suy luận

Một hệ thống bảo đảm: “Nếu đơn hàng đã giao thì đơn hàng có mã vận chuyển”. Từ việc có mã vận chuyển, có thể kết luận đã giao không?

**Gợi ý trả lời:** chưa thể. Mã vận chuyển có thể được tạo trước lúc giao. Cần thêm quy tắc mới để có chiều suy luận ngược.

### Bài 3 — Trường hợp rỗng

Với `n=0`, phát biểu `Unique(a)` ở bài học đúng hay sai? Điều đó có bắt buộc nghiệp vụ phải chấp nhận danh sách rỗng không?

**Gợi ý trả lời:** tính không trùng đúng vì không có hai vị trí khác nhau chứa cùng mã. Nghiệp vụ vẫn có thể thêm yêu cầu `n≥1`; đó là một điều kiện riêng.

### Bài 4 — Chọn bất biến đủ mạnh

Một người chỉ viết bất biến: “`seen` không có phần tử trùng”. Vì sao chưa đủ để chứng minh thuật toán kiểm tra tính duy nhất?

**Gợi ý trả lời:** mọi tập hợp đều không chứa phần tử lặp, ngay cả nếu nó được tạo từ một danh sách có trùng. Cần liên hệ `seen` với đoạn đã xử lý và nêu rằng đoạn đó đôi một khác nhau.

### Bài 5 — Đếm phép so sánh

Với `n=5` mã khác nhau, thuật toán xét mọi cặp `i<j` thực hiện bao nhiêu phép so sánh?

**Gợi ý trả lời:** `5·4/2=10`. Không dùng `5²=25` vì không cần so sánh một vị trí với chính nó và không cần xét cả hai thứ tự của cùng một cặp.

### Bài 6 — Tìm giả định còn thiếu

Một báo cáo nói: “Thuật toán dùng tập nên thời gian chạy là `O(n)`”. Cần làm rõ điều gì?

**Gợi ý trả lời:** cách cài đặt tập, chi phí kiểm tra thuộc và thêm, độ dài mã, chi phí băm hoặc so sánh, cùng loại cận thời gian đang xét. Số lần gọi thao tác tập là tuyến tính chưa đủ để xác định tổng thời gian.

### Bài 7 — Mở rộng mô hình

Nếu `"abc"` và `" ABC "` phải được xem là cùng mã, mô hình so sánh chuỗi chính xác cần thay đổi ra sao?

**Gợi ý trả lời:** định nghĩa rõ một hàm chuẩn hóa phù hợp yêu cầu, rồi áp dụng tính duy nhất cho dãy giá trị đã chuẩn hóa. Cần bảo đảm hàm đó phản ánh đúng quy tắc nghiệp vụ; việc chuẩn hóa không nên được suy đoán ngầm.

## 13. Dấu hiệu sẵn sàng học phần tiếp theo

Bạn đã có nền tảng để đi tiếp khi có thể tự thực hiện một chuỗi công việc nhỏ: đọc một phát biểu có tập hợp và lượng từ, giải thích bằng lời, tìm trường hợp biên, nêu giả định, chọn phương pháp chứng minh và xác định một tính chất được giữ qua các bước.

Từ đó, các bài học sâu hơn về logic, quan hệ, hàm, quy nạp và toán rời rạc sẽ có điểm tựa cụ thể. Mỗi khái niệm mới cần được nối với một nhiệm vụ: phát biểu chính xác hơn, chứng minh chắc hơn, đếm rõ hơn hoặc mô hình hóa sát câu hỏi hơn.
