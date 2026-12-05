# Lập luận có miền rỗng và các trường hợp biên

Trong chương **Logic vị từ**, bài học này phân tích cách lượng từ phổ quát và lượng từ tồn tại hoạt động khi miền đang xét không có phần tử. Đây là trường hợp dễ gây nhầm lẫn vì một phát biểu “mọi phần tử đều có tính chất” có thể đúng ngay cả khi không có phần tử nào, trong khi phát biểu “tồn tại một phần tử” chắc chắn sai trên miền rỗng.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Xử lý đúng miền rỗng giúp tránh kết luận sai khi chứng minh tính chất của tập hợp, đặc tả cấu trúc dữ liệu, kiểm tra danh sách hoặc mô hình hóa một hệ thống chưa có đối tượng.

Sau bài học, người học có thể:

- Phân biệt miền diễn giải của logic vị từ với tập con được lượng hóa.
- Giải thích vì sao mệnh đề phổ quát trên miền rỗng đúng một cách hiển nhiên, còn mệnh đề tồn tại trên miền rỗng sai.
- Nhận diện những suy luận cần giả thiết miền không rỗng.
- Phủ định chính xác các phát biểu có lượng từ, kể cả khi miền rỗng.
- Phân biệt tính duy nhất với sự tồn tại và phát biểu “có duy nhất một”.
- Xử lý trường hợp danh sách, tập dữ liệu hoặc tập nghiệm rỗng trong đặc tả và chương trình.

## 1. Miền diễn giải và miền được lượng hóa

Trong logic vị từ, một **miền diễn giải** (domain of discourse) là tập hợp các đối tượng mà biến có thể nhận giá trị. Ta thường ký hiệu miền là `D`. Một vị từ `P(x)` mô tả tính chất của đối tượng `x` thuộc miền đó.

Hai lượng từ cơ bản:

\[
\forall x \in D,\; P(x)
\]

nghĩa là mọi phần tử của `D` đều có tính chất `P`, còn

\[
\exists x \in D:\; P(x)
\]

nghĩa là có ít nhất một phần tử của `D` có tính chất `P`.

Cần phân biệt hai tình huống:

1. **Miền diễn giải rỗng:** `D = ∅`, tức không có đối tượng nào trong toàn bộ miền.
2. **Tập con được xét rỗng:** miền diễn giải `D` vẫn có phần tử, nhưng tập con `S ⊆ D` dùng trong một lượng từ bị rỗng, `S = ∅`.

Ví dụ, miền `D` có tất cả người dùng của một hệ thống. Tại một thời điểm, tập `S` gồm những người dùng đang đăng nhập có thể rỗng dù `D` không rỗng. Phát biểu về “mọi người dùng đang đăng nhập” khi đó là phát biểu trên tập con rỗng.

Trong nhiều giáo trình logic vị từ cổ điển, miền diễn giải của một cấu trúc được quy ước **không rỗng**. Tuy vậy, ta vẫn thường lượng hóa trên tập con rỗng của miền đó. Một số hệ ngữ nghĩa cho phép toàn bộ miền diễn giải rỗng; đây là một lựa chọn quy ước riêng và cần được nêu rõ. Bài học sẽ phân tích cả trường hợp tập con rỗng trong miền không rỗng và lưu ý riêng về ngữ nghĩa miền diễn giải rỗng.

## 2. Lượng từ phổ quát trên miền rỗng

Phát biểu

\[
\forall x \in S,\; P(x)
\]

đúng khi không có phần tử nào của `S` làm cho `P(x)` sai. Nếu `S = ∅`, không tồn tại phần tử phản ví dụ như vậy. Vì thế, phát biểu phổ quát trên tập rỗng được xem là **đúng một cách hiển nhiên** (*vacuously true*).

Có thể hiểu qua định nghĩa lượng từ bị giới hạn:

\[
\forall x \in S,\; P(x)
\quad\equiv\quad
\forall x \in D,\; (x \in S \to P(x)).
\]

Với mọi `x ∈ D`, nếu `S` rỗng thì điều kiện `x ∈ S` luôn sai. Mệnh đề kéo theo có tiền đề sai là đúng, nên toàn bộ phát biểu phổ quát đúng.

**Ví dụ 1 — Tập rỗng là tập con của mọi tập.**

Ta muốn chứng minh `∅ ⊆ A`. Theo định nghĩa tập con:

\[
\forall x,\; (x \in \varnothing \to x \in A).
\]

Không có `x` nào thuộc `∅`, nên không thể có phản ví dụ thuộc `∅` mà không thuộc `A`. Do đó `∅ ⊆ A` với mọi tập `A`.

**Ví dụ 2 — Tất cả bản ghi trong danh sách rỗng đều hợp lệ.**

Nếu `records = []`, phát biểu “mọi bản ghi trong `records` đều hợp lệ” đúng theo nghĩa logic: không có bản ghi nào vi phạm điều kiện hợp lệ. Phát biểu này không cho biết danh sách có bản ghi hay không.

Điểm quan trọng: đúng một cách hiển nhiên không có nghĩa là đã tìm thấy hoặc kiểm tra được một đối tượng. Nó chỉ có nghĩa rằng không có đối tượng phản ví dụ trong miền đang xét.

## 3. Lượng từ tồn tại trên miền rỗng

Phát biểu

\[
\exists x \in S:\; P(x)
\]

đúng khi có ít nhất một phần tử của `S` làm cho `P(x)` đúng. Nếu `S = ∅`, không có phần tử nào để làm nhân chứng. Vì thế, phát biểu tồn tại trên tập rỗng luôn **sai**.

Với lượng từ bị giới hạn:

\[
\exists x \in S:\; P(x)
\quad\equiv\quad
\exists x \in D:\; (x \in S \land P(x)).
\]

Nếu `S` rỗng, không thể thỏa mãn đồng thời `x ∈ S` và `P(x)`.

**Ví dụ 1 — Có một phần tử của tập rỗng.**

Phát biểu `∃x ∈ ∅: x = x` sai. Dù `x = x` đúng với mọi đối tượng, không có đối tượng nào thuộc tập rỗng để làm nhân chứng.

**Ví dụ 2 — Có một người dùng đang đăng nhập.**

Nếu tập người dùng đang đăng nhập rỗng, phát biểu “tồn tại người dùng đang đăng nhập” sai. Không thể suy ra có người dùng chỉ từ một phát biểu phổ quát về tất cả người dùng đang đăng nhập.

Khi cần chứng minh mệnh đề tồn tại, phải chỉ ra một **nhân chứng** (witness) thuộc đúng miền và xác minh nhân chứng đó thỏa mãn vị từ.

## 4. Vì sao hai lượng từ có hành vi khác nhau?

Sự khác biệt đến từ điều kiện chân lý của chúng:

| Tình huống | `∀x ∈ S: P(x)` | `∃x ∈ S: P(x)` |
|---|---|---|
| `S` có ít nhất một phần tử và mọi phần tử thỏa `P` | Đúng | Đúng |
| `S` có ít nhất một phần tử nhưng có phần tử không thỏa `P` | Sai | Có thể đúng hoặc sai tùy các phần tử khác |
| `S` rỗng | Đúng | Sai |

Một cách ghi nhớ:

- Lượng từ phổ quát bị bác bỏ bởi **một phản ví dụ**. Khi miền rỗng, không thể tìm được phản ví dụ, nên phát biểu không bị bác bỏ.
- Lượng từ tồn tại cần **một nhân chứng**. Khi miền rỗng, không thể cung cấp nhân chứng, nên phát biểu sai.

Đây là hệ quả trực tiếp của định nghĩa lượng từ, không phải một ngoại lệ được thêm vào để xử lý riêng tập rỗng.

## 5. Suy luận nào cần miền không rỗng?

Một số quy tắc suy luận phổ biến vẫn đúng trên tập rỗng, nhưng có những kết luận cần giả thiết tồn tại ít nhất một phần tử.

### 5.1. Không thể suy từ “mọi” sang “tồn tại” nếu chưa biết miền không rỗng

Trong miền không rỗng, nếu mọi phần tử đều có tính chất `P`, thì có ít nhất một phần tử có tính chất `P`:

\[
D \ne \varnothing,\quad \forall x \in D\;P(x)
\quad\Rightarrow\quad
\exists x \in D\;P(x).
\]

Nhưng nếu không biết `D` không rỗng, suy luận này không hợp lệ. Với `D = ∅`, vế phổ quát đúng còn vế tồn tại sai.

**Phản ví dụ:** lấy `D = ∅` và `P(x)` là một vị từ bất kỳ. Khi đó `∀x ∈ D P(x)` đúng nhưng `∃x ∈ D P(x)` sai.

Để dùng kết luận tồn tại, cần bổ sung giả thiết miền không rỗng, chẳng hạn:

\[
\exists x \in D:\; \top.
\]

Phát biểu này chỉ khẳng định miền có ít nhất một phần tử, không yêu cầu phần tử có thêm tính chất nào.

### 5.2. Từ một nhân chứng có thể suy ra mệnh đề phổ quát trong một số điều kiện mạnh hơn

Biết `∃x P(x)` không cho phép kết luận `∀x P(x)`. Một nhân chứng thỏa mãn tính chất không đảm bảo các phần tử còn lại cũng thỏa mãn.

Ví dụ, trong tập số nguyên, tồn tại số chẵn là đúng, nhưng không phải mọi số nguyên đều chẵn.

### 5.3. Quy tắc chọn đối tượng tùy ý

Khi chứng minh `∀x ∈ D P(x)`, ta thường “lấy `x` tùy ý thuộc `D`” rồi chứng minh `P(x)`. Cách làm này không được hiểu là đã chọn một nhân chứng cụ thể có sẵn. Ta chứng minh cho một phần tử bất kỳ, không dựa vào tính chất đặc biệt nào của phần tử đó.

Nếu `D` rỗng, không có phần tử để chọn. Tuy nhiên, mệnh đề phổ quát vẫn đúng theo định nghĩa. Trong một chứng minh hình thức trên miền không rỗng, quy ước không rỗng bảo đảm thao tác chọn đối tượng tùy ý có thể được thực hiện. Với một tập con rỗng trong miền lớn hơn, có thể kết luận mệnh đề phổ quát mà không cần chọn phần tử nào.

### 5.4. Quy tắc dùng nhân chứng

Khi chứng minh `∃x ∈ D P(x)`, phải cung cấp một phần tử cụ thể `a ∈ D` và chứng minh `P(a)`. Không thể bắt đầu bằng “lấy một phần tử của tập rỗng” vì thao tác đó không thể thực hiện.

Trong chứng minh bằng phản chứng, nếu giả sử phủ định của một phát biểu tồn tại, ta phải xử lý đúng lượng từ sau khi phủ định. Không được âm thầm dùng một đối tượng chưa được chứng minh là tồn tại.

## 6. Phủ định lượng từ khi miền rỗng

Hai quy tắc De Morgan cho lượng từ là:

\[
\neg(\forall x \in S\;P(x))
\equiv \exists x \in S\;\neg P(x),
\]

\[
\neg(\exists x \in S\;P(x))
\equiv \forall x \in S\;\neg P(x).
\]

Các quy tắc này vẫn đúng khi `S` rỗng.

Nếu `S = ∅`:

- `∀x ∈ S P(x)` đúng, nên phủ định của nó sai. Phát biểu `∃x ∈ S ¬P(x)` cũng sai vì không có nhân chứng.
- `∃x ∈ S P(x)` sai, nên phủ định của nó đúng. Phát biểu `∀x ∈ S ¬P(x)` cũng đúng một cách hiển nhiên.

Ví dụ, phủ định của câu “mọi phần tử của danh sách đều hợp lệ” là “tồn tại ít nhất một phần tử trong danh sách không hợp lệ”. Nếu danh sách rỗng, cả câu phổ quát ban đầu đúng và câu phủ định sai.

Không được nhầm câu “không phải mọi phần tử đều hợp lệ” với câu “mọi phần tử đều không hợp lệ”. Hai câu có dạng:

\[
\neg\forall x\,P(x) \equiv \exists x\,\neg P(x),
\]

và

\[
\forall x\,\neg P(x),
\]

khác nhau. Câu thứ nhất chỉ cần một phần tử không hợp lệ; câu thứ hai yêu cầu tất cả phần tử đều không hợp lệ. Trên tập rỗng, câu thứ nhất sai còn câu thứ hai đúng.

## 7. Phát biểu có điều kiện và trường hợp tiền đề không có đối tượng

Một phát biểu phổ quát có điều kiện thường được viết:

\[
\forall x \in D,\; (P(x) \to Q(x)).
\]

Nó khẳng định rằng mọi đối tượng thỏa `P` đều phải thỏa `Q`. Nếu không có đối tượng nào thỏa `P`, phát biểu vẫn đúng vì không có trường hợp nào vi phạm điều kiện.

Ví dụ:

> Mọi số nguyên vừa lớn hơn 10 vừa nhỏ hơn 0 đều là số chẵn.

Không có số nguyên nào đồng thời lớn hơn 10 và nhỏ hơn 0. Vì vậy, phát biểu điều kiện này đúng một cách hiển nhiên. Nó không khẳng định có số nguyên nào thỏa tiền đề.

Khi viết dưới dạng tập hợp, đây chính là:

\[
\{x \in D : P(x)\} \subseteq \{x \in D : Q(x)\}.
\]

Nếu tập các đối tượng thỏa `P` rỗng, quan hệ tập con vẫn đúng.

Điều này đặc biệt quan trọng khi diễn giải các câu như “mọi người dùng quản trị đều bật xác thực”, “mọi giao dịch đã hoàn tất đều có mã xác nhận” hoặc “mọi phần tử trong hàng đợi đều có độ ưu tiên hợp lệ”. Những phát biểu đó không tự đảm bảo rằng có người dùng quản trị, giao dịch đã hoàn tất hoặc phần tử đang nằm trong hàng đợi.

Nếu yêu cầu vừa nói tất cả đối tượng thỏa điều kiện vừa yêu cầu có ít nhất một đối tượng như vậy, cần viết rõ hai phần:

\[
\exists x \in D\;P(x)
\quad\land\quad
\forall x \in D\;(P(x) \to Q(x)).
\]

Phần tồn tại bảo đảm có đối tượng thuộc nhóm đang nói đến; phần phổ quát bảo đảm tất cả đối tượng thuộc nhóm đó có tính chất `Q`.

## 8. Tồn tại và duy nhất: không được bỏ qua phần tồn tại

Phát biểu “có duy nhất một đối tượng thỏa `P`” gồm hai yêu cầu:

1. Có ít nhất một đối tượng thỏa `P`.
2. Không có hai đối tượng khác nhau cùng thỏa `P`.

Ký hiệu:

\[
\exists!x\;P(x)
\]

có thể khai triển thành:

\[
\exists x\left(P(x)\land
\forall y\,(P(y)\to y=x)\right).
\]

Trên miền rỗng, mệnh đề tồn tại này sai. Vì vậy, không có duy nhất một đối tượng thỏa `P` trong miền rỗng.

Đôi khi ta chỉ chứng minh tính **nhiều nhất một**:

\[
\forall x\forall y\,((P(x)\land P(y))\to x=y).
\]

Phát biểu này đúng khi không có đối tượng nào thỏa `P`, vì không có cặp đối tượng phản ví dụ. Nó chỉ nói rằng nếu có hai đối tượng thỏa `P` thì chúng phải bằng nhau; nó không chứng minh có đối tượng nào tồn tại.

| Yêu cầu | Công thức | Có đúng trên miền rỗng? |
|---|---|---|
| Không có hơn một đối tượng thỏa `P` | `∀x∀y((P(x) ∧ P(y)) → x = y)` | Đúng |
| Có ít nhất một đối tượng thỏa `P` | `∃x P(x)` | Sai |
| Có duy nhất một đối tượng thỏa `P` | `∃!x P(x)` | Sai |

**Ví dụ:** Một hệ thống có tối đa một tài khoản chủ sở hữu không có nghĩa là hệ thống đã có tài khoản chủ sở hữu. Nếu yêu cầu là “hệ thống có đúng một tài khoản chủ sở hữu”, cần chứng minh cả tồn tại lẫn duy nhất.

## 9. Miền diễn giải rỗng trong ngữ nghĩa logic vị từ

Nhiều hệ thống logic vị từ cổ điển định nghĩa cấu trúc diễn giải có miền không rỗng. Quy ước này giúp mọi biến có thể nhận ít nhất một giá trị và cho phép diễn giải các ký hiệu hằng như phần tử của miền.

Nếu một hệ ngữ nghĩa cho phép `D = ∅`, các lượng từ có hành vi:

\[
\forall x \in \varnothing\;P(x) = \text{đúng},
\qquad
\exists x \in \varnothing\;P(x) = \text{sai}.
\]

Tuy nhiên, cần chú ý ngôn ngữ có **ký hiệu hằng**. Một hằng `c` trong ngữ nghĩa thông thường phải được diễn giải thành một phần tử của `D`. Nếu `D` rỗng, không có phần tử nào để diễn giải `c`; vì thế không thể xây dựng một cấu trúc miền rỗng cho ngôn ngữ có hằng theo quy tắc đó. Tương tự, các giả thiết về hàm và ký hiệu hàm phải được kiểm tra theo định nghĩa cấu trúc đang dùng.

Do khác biệt quy ước giữa các giáo trình, khi đọc một định lý hoặc chứng minh, hãy xác định rõ:

- Miền diễn giải có được giả định không rỗng không?
- Lượng từ đang chạy trên toàn miền hay một tập con có thể rỗng?
- Ngôn ngữ có ký hiệu hằng hoặc điều kiện cấu trúc nào buộc miền phải có phần tử không?
- Kết luận có đang dùng một giả thiết tồn tại ngầm hay không?

Trong phần lớn bài tập nhập môn, có thể giữ miền diễn giải không rỗng theo quy ước chuẩn và vẫn phân tích đầy đủ các tập con rỗng xuất hiện trong lượng từ bị giới hạn.

## 10. Liên hệ với tập hợp, hàm và các cấu trúc dữ liệu

Các tính chất của tập rỗng thường là hệ quả của cách lượng hóa:

\[
\varnothing \subseteq A,
\qquad
\varnothing \cap A = \varnothing,
\qquad
\varnothing \cup A = A.
\]

Đẳng thức tập hợp có thể được chứng minh bằng cách lấy một phần tử tùy ý và phân tích điều kiện thuộc tập. Chẳng hạn, để chứng minh `A ∩ ∅ = ∅`, giả sử có `x ∈ A ∩ ∅`; khi đó phải có `x ∈ ∅`, điều không thể xảy ra. Do đó không có phần tử nào thuộc giao.

Một hàm `f: A → B` với `A = ∅` không có đầu vào nào. Theo định nghĩa hàm là một quan hệ gán cho mỗi phần tử miền xác định đúng một phần tử ở miền giá trị, hàm rỗng từ `∅` đến `B` tồn tại với mọi `B`. Nó không có cặp đầu vào/đầu ra nào và các điều kiện dạng “với mọi đầu vào, kết quả thỏa `P`” đúng một cách hiển nhiên.

Trong phần mềm, các cấu trúc dữ liệu rỗng xuất hiện thường xuyên:

- Danh sách chưa có phần tử.
- Hàng đợi chưa nhận yêu cầu.
- Tập kết quả truy vấn không có bản ghi.
- Đồ thị không có đỉnh hoặc một tập đỉnh con không có phần tử.
- Tập nghiệm của một bài toán không có nghiệm.

Khi đặc tả một cấu trúc, cần phân biệt “mọi phần tử đang có đều thỏa điều kiện” với “cấu trúc có ít nhất một phần tử”. Hai yêu cầu này phải được mô hình hóa riêng.

## 11. Ví dụ trong kiểm tra chương trình

### 11.1. Mọi phần tử đều hợp lệ

Giả sử `items` là một danh sách và `valid(x)` là vị từ cho biết phần tử `x` có hợp lệ không. Điều kiện:

\[
\forall x \in items,\; valid(x)
\]

đúng khi danh sách rỗng. Nếu nghiệp vụ yêu cầu danh sách phải có ít nhất một phần tử, cần thêm:

\[
items \ne \varnothing
\quad\land\quad
\forall x \in items,\; valid(x).
\]

Ví dụ mã giả:

```text
allValid(items) =
    for each item in items:
        if not valid(item):
            return false
    return true
```

Vòng lặp không chạy nếu danh sách rỗng, nên hàm trả về `true`. Đây là hành vi phù hợp với lượng từ phổ quát. Nếu nghiệp vụ cần từ chối danh sách rỗng, phải kiểm tra `items` không rỗng như một điều kiện riêng.

### 11.2. Có ít nhất một phần tử hợp lệ

Điều kiện tồn tại:

\[
\exists x \in items,\; valid(x)
\]

sai khi danh sách rỗng. Một phép tìm kiếm trả về “không tìm thấy” nếu không có nhân chứng là phù hợp với ngữ nghĩa lượng từ tồn tại.

### 11.3. Tập nghiệm rỗng

Giả sử một bộ kiểm thử tìm các cấu hình thỏa một tập ràng buộc. Nếu tập nghiệm `Solutions` rỗng, phát biểu “mọi nghiệm đều thỏa điều kiện an toàn” đúng một cách hiển nhiên, nhưng không có nghiệm nào để triển khai. Nếu yêu cầu là “có ít nhất một cấu hình an toàn”, phải chứng minh:

\[
\exists s \in Solutions,\; safe(s).
\]

Không được dùng tính đúng của một phát biểu phổ quát trên tập nghiệm rỗng để kết luận hệ thống đã tìm được nghiệm.

## 12. Những lỗi lập luận thường gặp

| Lỗi | Vì sao sai? | Cách sửa |
|---|---|---|
| Từ “mọi phần tử đều có `P`” suy ra “có phần tử có `P`” | Tập đang xét có thể rỗng | Thêm và chứng minh giả thiết miền không rỗng |
| Xem phát biểu phổ quát đúng là bằng chứng đã kiểm tra một đối tượng | Miền rỗng không có đối tượng để kiểm tra | Nêu riêng điều kiện tồn tại |
| Phủ định `∀` thành `∀¬` | Đổi sai lượng từ | Dùng `¬∀xP ≡ ∃x¬P` |
| Chứng minh “duy nhất” chỉ bằng cách so sánh hai đối tượng | Mới chứng minh nhiều nhất một, chưa chứng minh có đối tượng | Tách phần tồn tại và phần duy nhất |
| Lấy một phần tử tùy ý từ tập rỗng | Không có phần tử để chọn | Dùng trực tiếp định nghĩa phổ quát hoặc xử lý trường hợp rỗng |
| Bỏ qua trường hợp danh sách rỗng trong chương trình | Điều kiện `all` có thể trả về đúng dù không có phần tử | Quy định rõ có cho phép rỗng hay cần thêm điều kiện không rỗng |

Khi gặp một chứng minh đáng ngờ, hãy hỏi: miền đang xét có thể rỗng không? Kết luận đang cần một nhân chứng hay chỉ cần không có phản ví dụ? Có giả thiết không rỗng nào đã được nêu rõ chưa?

## 13. Quy trình xử lý bài toán có thể có miền rỗng

Khi mô hình hóa hoặc chứng minh một phát biểu có lượng từ, thực hiện các bước sau:

1. **Xác định miền:** nêu rõ biến chạy trên toàn miền diễn giải hay một tập con.
2. **Kiểm tra khả năng rỗng:** xem dữ kiện có bảo đảm miền chứa ít nhất một phần tử hay không.
3. **Nhận diện lượng từ:** phân biệt yêu cầu phổ quát, tồn tại, nhiều nhất một hay duy nhất một.
4. **Viết lại phát biểu:** khai triển lượng từ bị giới hạn thành điều kiện thành viên của tập và vị từ.
5. **Xử lý trường hợp rỗng:** với phổ quát, kiểm tra không có phản ví dụ; với tồn tại, kiểm tra có nhân chứng.
6. **Kiểm tra các bước suy luận:** bổ sung giả thiết không rỗng nếu kết luận cần một đối tượng.
7. **Đối chiếu yêu cầu thực tế:** xác định hệ thống có cho phép danh sách, tập nghiệm hoặc tập bản ghi rỗng không.

## 14. Ghi nhớ

- Phát biểu phổ quát trên tập rỗng đúng một cách hiển nhiên vì không có phản ví dụ.
- Phát biểu tồn tại trên tập rỗng sai vì không có nhân chứng.
- Từ `∀x P(x)` không thể suy ra `∃x P(x)` nếu chưa biết miền không rỗng.
- Phủ định lượng từ vẫn đổi `∀` thành `∃` và đổi `∃` thành `∀`, kể cả khi miền rỗng.
- “Nhiều nhất một” không đồng nghĩa với “duy nhất một”; phát biểu duy nhất phải bao gồm cả tồn tại.
- Logic vị từ cổ điển thường giả định miền diễn giải không rỗng, nhưng tập con được lượng hóa vẫn có thể rỗng.
- Trong phần mềm, phải quyết định rõ một danh sách rỗng có được xem là hợp lệ hay không; tính đúng của mệnh đề phổ quát không tự chứng minh dữ liệu đã tồn tại.
