# Phép tương đương và phát biểu hai chiều

Các câu “nếu điều kiện này đúng thì điều kiện kia đúng” và “hai điều kiện đúng trong cùng những trường hợp” có mức khẳng định khác nhau. Câu thứ nhất chỉ có một chiều. Câu thứ hai yêu cầu cả hai chiều và được diễn đạt bằng phép tương đương, hay song điều kiện.

Trong khoa học máy tính, sự khác biệt này xuất hiện khi đặc tả bộ kiểm tra dữ liệu, viết điều kiện cho phép thao tác hoặc chứng minh hai cách biểu diễn cho cùng kết quả. Một bộ kiểm tra chỉ chấp nhận dữ liệu hợp lệ chưa chắc đã chấp nhận mọi dữ liệu hợp lệ. Muốn khẳng định bộ kiểm tra nhận diện chính xác điều kiện, phải có đủ hai chiều.

Bài học thuộc chương **Logic mệnh đề** này làm rõ phép tương đương, cách đọc “khi và chỉ khi”, sự khác biệt giữa một song điều kiện và tương đương logic, cùng phương pháp chứng minh và ứng dụng.

## 1. Từ kéo theo một chiều đến hai chiều

Với hai mệnh đề `P` và `Q`:

\[
P\Rightarrow Q
\]

nói rằng không có trường hợp `P` đúng mà `Q` sai.

Ví dụ:

> Nếu một số nguyên chia hết cho `4` thì số đó chẵn.

Chiều này đúng. Nhưng chiều ngược lại sai vì `2` là số chẵn không chia hết cho `4`.

Muốn nói hai điều kiện mô tả cùng các trường hợp, cần cả:

\[
P\Rightarrow Q
\quad\text{và}\quad
Q\Rightarrow P.
\]

Ta viết:

\[
P\Leftrightarrow Q.
\]

Trong bài học, `⇔` và cách viết `↔` đều được hiểu là phép song điều kiện. Khi cần phân biệt với quan hệ tương đương logic giữa hai công thức, bài sẽ dùng ký hiệu `≡` cho quan hệ đó.

## 2. Phép tương đương và bảng chân trị

Song điều kiện `P ⇔ Q` đúng khi hai vế có cùng giá trị đúng sai.

| `P` | `Q` | `P ⇒ Q` | `Q ⇒ P` | `P ⇔ Q` |
|---|---|---|---|---|
| Đúng | Đúng | Đúng | Đúng | Đúng |
| Đúng | Sai | Sai | Đúng | Sai |
| Sai | Đúng | Đúng | Sai | Sai |
| Sai | Sai | Đúng | Đúng | Đúng |

Do đó:

\[
P\Leftrightarrow Q
\equiv
(P\Rightarrow Q)\land(Q\Rightarrow P).
\]

Một dạng khác là:

\[
P\Leftrightarrow Q
\equiv
(P\land Q)\lor(\neg P\land\neg Q).
\]

Hai vế hoặc cùng đúng, hoặc cùng sai.

### 2.1. Vì sao hai vế cùng sai thì song điều kiện đúng?

Song điều kiện không khẳng định rằng `P` và `Q` đều đúng. Nó khẳng định hai vế phù hợp về giá trị chân trị.

Nếu `P` sai và `Q` sai, không có trường hợp một vế đúng mà vế còn lại sai. Vì vậy, hai chiều kéo theo đều đúng trong phép gán đó.

Ví dụ, với `n=3):

- “`n` là số chẵn” sai.
- “`n=2k` với một số nguyên `k`” sai.

Hai cách diễn đạt vẫn khớp nhau tại `n=3`.

Đừng đọc `P ⇔ Q` thành `P ∧ Q`. Hội yêu cầu cả hai đúng; song điều kiện cho phép cả hai cùng sai.

### 2.2. Phủ định của song điều kiện

Phủ định đúng khi hai vế khác giá trị:

\[
\neg(P\Leftrightarrow Q)
\equiv
(P\land\neg Q)\lor(\neg P\land Q).
\]

Đó chính là tuyển loại trừ:

\[
\neg(P\Leftrightarrow Q)\equiv P\oplus Q.
\]

Vì vậy, muốn bác bỏ một phát biểu hai chiều, cần tìm trường hợp một vế đúng và vế kia sai.

## 3. Đọc đúng “khi và chỉ khi”

Các cách nói sau diễn đạt `P ⇔ Q`:

- `P` khi và chỉ khi `Q`.
- `P` nếu và chỉ nếu `Q`.
- `P` là điều kiện cần và đủ của `Q`.
- `P` và `Q` tương đương trong phạm vi đang xét.

Có thể tách câu “`P` khi và chỉ khi `Q`” thành hai phần:

| Phần | Chiều logic |
|---|---|
| `P` nếu `Q` | `Q ⇒ P` |
| `P` chỉ khi `Q` | `P ⇒ Q` |

Từ “chỉ” thường là nguồn nhầm lẫn. “Được vào phòng chỉ khi có thẻ” nghĩa là có thẻ là điều kiện cần để được vào. Nó chưa nói mọi người có thẻ đều được vào.

### 3.1. Điều kiện cần và đủ

Với `P ⇒ Q`:

- `P` là điều kiện đủ để có `Q`.
- `Q` là điều kiện cần để có `P`.

Nếu có thêm `Q ⇒ P`, mỗi điều kiện vừa cần vừa đủ đối với điều kiện còn lại.

Ví dụ:

> Một số nguyên là số chẵn khi và chỉ khi nó có dạng `2k` với một số nguyên `k`.

“Có dạng `2k`” là điều kiện cần và đủ để một số nguyên là số chẵn.

### 3.2. Không suy ra quan hệ nhân quả

Hai phát biểu tương đương về logic không nhất thiết có quan hệ nguyên nhân và kết quả.

Chẳng hạn, “số nguyên `n` chẵn” và “`n` chia hết cho `2`” là hai cách mô tả cùng tính chất. Không cần hiểu rằng một tính chất xảy ra trước rồi gây ra tính chất kia.

Trong đặc tả, song điều kiện nói về những trường hợp đúng sai. Nếu cần mô tả thời gian, nguyên nhân hoặc thứ tự thực thi, phải bổ sung mô hình phù hợp.

## 4. Phân biệt song điều kiện với tương đương logic

Đây là điểm quan trọng nhất của bài.

### 4.1. Song điều kiện là một công thức có thể đúng hoặc sai

Biểu thức:

\[
P\Leftrightarrow Q
\]

là một công thức. Nếu biết giá trị `P,Q` trong một trường hợp, ta tính được giá trị của nó.

Ví dụ, khi `P` và `Q` cùng đúng, công thức đúng. Khi `P` đúng và `Q` sai, công thức sai.

Chỉ thấy hai vế cùng đúng ở một ví dụ chưa cho biết chúng có khớp nhau trong mọi trường hợp khác hay không.

### 4.2. Tương đương logic so sánh hai công thức trên mọi phép gán

Hai công thức `A` và `B` tương đương logic, viết:

\[
A\equiv B,
\]

khi chúng có cùng giá trị đúng sai với mọi cách gán cho các biến mệnh đề liên quan.

Nói cách khác:

\[
A\equiv B
\quad\text{khi và chỉ khi}\quad
(A\Leftrightarrow B)
\text{ luôn đúng}.
\]

Công thức luôn đúng với mọi phép gán được gọi là **hằng đúng**.

Ví dụ:

\[
\neg(P\land Q)
\equiv
\neg P\lor\neg Q.
\]

Đây là một luật De Morgan. Hai vế trùng giá trị ở cả bốn cách gán cho `P,Q`, không chỉ ở một hàng.

### 4.3. Ví dụ cùng đúng nhưng không tương đương logic

Xét:

\[
A=P\land Q,
\qquad
B=P\lor Q.
\]

Nếu `P,Q` đều đúng, cả `A,B` đúng. Nếu `P,Q` đều sai, cả `A,B` sai.

Tuy nhiên, khi `P` đúng và `Q` sai:

- `A` sai.
- `B` đúng.

Vì vậy, `A` và `B` không tương đương logic, dù chúng khớp nhau trong một số trường hợp.

### 4.4. Tương đương có thể phụ thuộc giả định

Nếu giả sử `Q` đúng, thì `P ∧ Q` có cùng giá trị với `P`. Nhưng không có giả định ấy, điều này không đúng với mọi cách gán.

Một phát biểu như “hai điều kiện tương đương khi hệ thống ở trạng thái hoạt động” là tương đương trong phạm vi có thêm giả định. Cần ghi giả định đó, không biến nó thành một luật logic vô điều kiện.

Trong các bài toán có biến số, cũng cần nêu miền. Hai bất đẳng thức có thể tương đương trên số nguyên nhưng không tương đương trên số thực.

## 5. Chứng minh tương đương bằng bảng chân trị

Muốn kiểm tra hai công thức `A,B`, có thể:

1. Liệt kê mọi phép gán cho các biến.
2. Tính giá trị của `A`.
3. Tính giá trị của `B`.
4. So sánh hai cột.

Ví dụ, kiểm tra:

\[
P\Rightarrow Q
\equiv
\neg P\lor Q.
\]

| `P` | `Q` | `P ⇒ Q` | `¬P` | `¬P ∨ Q` |
|---|---|---|---|---|
| Đúng | Đúng | Đúng | Sai | Đúng |
| Đúng | Sai | Sai | Sai | Sai |
| Sai | Đúng | Đúng | Đúng | Đúng |
| Sai | Sai | Đúng | Đúng | Đúng |

Hai cột cần so sánh giống nhau ở mọi hàng, nên hai công thức tương đương logic.

### 5.1. Bảng đầy đủ khác một bộ ví dụ

Với `k` biến mệnh đề không bị ràng buộc, có `2ᵏ` cách gán. Xét đầy đủ các cách gán là một kiểm tra toàn bộ miền chân trị của công thức đó.

Chỉ chọn vài hàng thuận tiện chưa đủ chứng minh tương đương. Một hàng khác nhau đã đủ bác bỏ, nhưng các hàng giống nhau chưa đủ khẳng định nếu vẫn còn hàng chưa xét.

### 5.2. Cùng sai ở một hàng vẫn là khớp

Khi so sánh hai cột, cả hai sai cũng được tính là giống nhau. Mục tiêu là cùng giá trị chân trị, không phải chỉ cùng đúng.

Đây là lý do cần phân biệt “hai công thức tương đương” với “cả hai công thức đều là hằng đúng”.

## 6. Chứng minh phát biểu hai chiều bằng hai phần riêng

Không phải mọi tương đương trong toán học đều được trình bày thuận tiện bằng bảng chân trị. Với phát biểu chứa số, tập hợp hoặc cấu trúc, phương pháp thường dùng là chứng minh hai chiều.

Muốn chứng minh:

\[
P\Leftrightarrow Q,
\]

hãy thực hiện:

- Chiều thứ nhất: giả sử `P`, chứng minh `Q`.
- Chiều thứ hai: giả sử `Q`, chứng minh `P`.

Hai chiều có thể dùng những phương pháp khác nhau.

### 6.1. Ví dụ: một số nguyên chẵn khi và chỉ khi bình phương của nó chẵn

Cho `n ∈ ℤ`. Cần chứng minh:

\[
n\text{ chẵn}
\Leftrightarrow
n^2\text{ chẵn}.
\]

**Chiều thuận:** giả sử `n` chẵn. Theo định nghĩa, tồn tại `k ∈ ℤ` sao cho `n=2k`. Khi đó:

\[
n^2=4k^2=2(2k^2).
\]

Vì `2k²` là số nguyên, `n²` chẵn.

**Chiều ngược:** cần chứng minh nếu `n²` chẵn thì `n` chẵn. Ta dùng phản đảo: nếu `n` không chẵn, tức `n` lẻ, thì `n²` lẻ.

Viết `n=2k+1` với `k ∈ ℤ`. Khi đó:

\[
n^2=(2k+1)^2
=4k^2+4k+1
=2(2k^2+2k)+1.
\]

Do đó `n²` lẻ. Chiều ngược được chứng minh bằng phản đảo.

Có đủ hai chiều, nên phát biểu hai chiều đúng với mọi số nguyên `n`.

### 6.2. Không lấy chiều đã chứng minh làm chiều ngược

Sau khi chứng minh “`n` chẵn thì `n²` chẵn”, không thể viết “vậy `n²` chẵn thì `n` chẵn” mà không có lập luận bổ sung.

Đảo một mệnh đề đúng có thể tạo ra mệnh đề sai. Phần chứng minh riêng cho chiều ngược không phải hình thức thừa; nó là một yêu cầu logic độc lập.

### 6.3. Cách bác bỏ phát biểu hai chiều

Muốn bác bỏ `P ⇔ Q`, tìm một trong hai loại:

- `P` đúng nhưng `Q` sai.
- `Q` đúng nhưng `P` sai.

Ví dụ, phát biểu:

> Số nguyên `n` chẵn khi và chỉ khi `n` chia hết cho `4`.

bị bác bỏ bởi `n=2`: vế chẵn đúng, vế chia hết cho `4` sai.

Không cần tìm phản ví dụ cho cả hai chiều. Một chiều thất bại đã làm toàn bộ song điều kiện thất bại.

## 7. Biến đổi tương đương: mỗi bước phải đảo ngược được

Trong giải toán và viết điều kiện, ta thường tạo chuỗi:

\[
A\equiv B\equiv C.
\]

Chuỗi này nói các công thức có cùng giá trị chân trị trong phạm vi đã nêu. Mỗi bước phải được bảo đảm là tương đương, không chỉ kéo theo một chiều.

### 7.1. Ví dụ khai triển song điều kiện

\[
\begin{aligned}
P\Leftrightarrow Q
&\equiv (P\Rightarrow Q)\land(Q\Rightarrow P)\\
&\equiv (\neg P\lor Q)\land(\neg Q\lor P).
\end{aligned}
\]

Bước đầu dùng định nghĩa song điều kiện. Bước sau thay mỗi phép kéo theo bằng một công thức tương đương.

Nhờ đó, ta có thể biểu diễn song điều kiện chỉ bằng phủ định, tuyển và hội.

### 7.2. Bình phương có thể chỉ giữ một chiều

Trên số thực:

\[
x=1\Rightarrow x^2=1.
\]

Nhưng chiều ngược sai vì `x=−1` cũng thỏa `x²=1`.

Vì vậy, không được viết:

\[
x=1\Leftrightarrow x^2=1
\]

trên toàn bộ miền số thực.

Có thể bổ sung điều kiện để có tương đương đúng:

\[
x=1
\Leftrightarrow
(x^2=1)\land(x\ge0),
\qquad x\in\mathbb{R}.
\]

Việc thêm điều kiện không chỉ để sửa ký hiệu; nó loại nghiệm được tạo thêm khi bình phương.

### 7.3. Chia cho biểu thức có thể làm mất trường hợp

Từ:

\[
x(x-1)=0,
\]

không được chia hai vế cho `x` nếu chưa biết `x≠0`.

Phương trình ban đầu có `x=0` và `x=1`. Sau khi chia không có điều kiện, ta chỉ còn `x=1`, làm mất nghiệm `x=0`.

Trên số thực, biến đổi đúng là:

\[
x(x-1)=0
\Leftrightarrow
(x=0)\lor(x=1).
\]

Khi dùng dấu hai chiều trong biến đổi, hãy kiểm tra miền xác định và các trường hợp mà phép biến đổi có thể loại bỏ hoặc tạo thêm.

### 7.4. Chiều suy luận là thông tin quan trọng

Dùng `⇒` khi chỉ có một chiều không làm lời giải yếu đi một cách hình thức. Nó ghi đúng điều đã được bảo đảm. Nếu muốn dùng kết quả theo chiều ngược, cần chứng minh thêm hoặc kiểm tra các trường hợp còn lại.

Một chuỗi suy luận rõ ràng giúp phát hiện chính xác bước có thể phát sinh nghiệm ngoại lai hoặc bỏ mất nghiệm.

## 8. Không hiểu chuỗi song điều kiện như một danh sách cùng giá trị

Cần phân biệt:

\[
(P\Leftrightarrow Q)\land(Q\Leftrightarrow R)
\]

với:

\[
(P\Leftrightarrow Q)\Leftrightarrow R.
\]

Công thức đầu yêu cầu `P,Q,R` đều có cùng giá trị chân trị.

Công thức sau trước hết tính `P ⇔ Q`, rồi so kết quả đó với `R`.

Ví dụ, nếu `P,Q,R` đều sai:

- `P ⇔ Q` đúng và `Q ⇔ R` đúng, nên công thức đầu đúng.
- `P ⇔ Q` đúng, nhưng `R` sai, nên công thức sau sai.

Vì vậy, khi muốn nói ba phát biểu cùng đúng hoặc cùng sai, hãy viết các song điều kiện cần thiết bằng hội, hoặc diễn đạt rõ bằng lời.

Trong một chuỗi biến đổi dùng ký hiệu tương đương logic `A ≡ B ≡ C`, ta đang nói cả ba công thức tương đương theo quan hệ giữa các công thức. Không nên nhầm cách trình bày đó với việc lồng các phép song điều kiện thành một công thức mới.

## 9. Ứng dụng: đặc tả một bộ kiểm tra chính xác

Gọi:

- `V(x)`: đầu vào `x` hợp lệ.
- `A(x)`: bộ kiểm tra chấp nhận `x`.
- `D`: miền đầu vào đang được đặc tả.

Bộ kiểm tra nhận diện chính xác điều kiện khi:

\[
\forall x\in D,\quad A(x)\Leftrightarrow V(x).
\]

Hai chiều có vai trò khác nhau.

### 9.1. Chiều “chấp nhận thì hợp lệ”

\[
A(x)\Rightarrow V(x).
\]

Chiều này ngăn chấp nhận nhầm dữ liệu không hợp lệ.

Tuy nhiên, bộ kiểm tra luôn từ chối có thể vẫn thỏa chiều này: không có đầu vào nào được chấp nhận, nên không có trường hợp chấp nhận sai. Điều đó chưa làm nó trở thành bộ kiểm tra hữu ích hoặc đầy đủ.

### 9.2. Chiều “hợp lệ thì chấp nhận”

\[
V(x)\Rightarrow A(x).
\]

Chiều này ngăn từ chối nhầm dữ liệu hợp lệ.

Nhưng bộ kiểm tra luôn chấp nhận có thể thỏa chiều này mà vẫn cho qua mọi dữ liệu sai.

Cần cả hai chiều để tránh cả hai loại sai lệch.

| Dữ liệu thực tế | Kết quả bộ kiểm tra | Đánh giá |
|---|---|---|
| Hợp lệ | Chấp nhận | Đúng |
| Hợp lệ | Từ chối | Vi phạm chiều `V ⇒ A` |
| Không hợp lệ | Chấp nhận | Vi phạm chiều `A ⇒ V` |
| Không hợp lệ | Từ chối | Đúng |

### 9.3. Miền quyết định tương đương

Giả sử dữ liệu là một số nguyên `x`, và hợp lệ khi:

\[
0\le x\le9.
\]

Bộ kiểm tra dùng:

\[
0\le x<10.
\]

Hai điều kiện tương đương trên số nguyên, vì số nguyên nhỏ hơn `10` thì không vượt quá `9`.

Nhưng trên số thực, chúng không tương đương. Giá trị `x=9.5` thỏa điều kiện của bộ kiểm tra mà không thỏa điều kiện hợp lệ ban đầu.

Một kết luận đúng khi dữ liệu là số nguyên có thể sai sau khi kiểu hoặc miền đầu vào thay đổi. Miền là một phần của đặc tả hai chiều.

## 10. Dùng tương đương để thay thế biểu thức

Nếu `A ≡ B`, có thể thay `A` bằng `B` trong một công thức lớn hơn mà giữ giá trị chân trị.

Ví dụ:

\[
\neg(P\lor Q)\equiv\neg P\land\neg Q.
\]

Do đó:

\[
R\land\neg(P\lor Q)
\equiv
R\land\neg P\land\neg Q.
\]

Đây là nền tảng để rút gọn điều kiện và chuyển đổi cách biểu diễn.

### 10.1. Một số tương đương liên quan song điều kiện

| Công thức | Tương đương |
|---|---|
| `P ⇔ Q` | `Q ⇔ P` |
| `¬P ⇔ ¬Q` | `P ⇔ Q` |
| `P ⇔ ⊤` | `P` |
| `P ⇔ ⊥` | `¬P` |
| `P ⇔ P` | `⊤` |
| `P ⇔ ¬P` | `⊥` |
| `¬(P ⇔ Q)` | `P ⊕ Q` |

Có thể tự kiểm tra từng dòng bằng hai hoặc bốn hàng chân trị.

### 10.2. Tách tương đương logic khỏi hành vi thực thi

Một phép thay biểu thức trong đặc tả Boolean giữ giá trị đúng sai theo các giả định logic. Trong chương trình, còn có tác dụng phụ, thứ tự đánh giá và khả năng phát sinh lỗi.

Nếu thay một điều kiện chứa lời gọi hàm, cần kiểm tra hành vi thực thi ngoài giá trị Boolean. Hai công thức cùng bảng chân trị không tự chứng minh hai đoạn mã gọi hàm theo cùng thứ tự hoặc gọi cùng số lần.

Việc vận dụng luật logic hiệu quả nhất khi đã xác định rõ những biểu thức nào chỉ biểu thị giá trị, những biểu thức nào còn thực hiện thao tác.

## 11. Quy trình đọc và chứng minh một phát biểu hai chiều

1. **Xác định miền.** Các biến thuộc số nguyên, số thực, tập trạng thái hay một loại dữ liệu nào?
2. **Tách hai điều kiện.** Gọi chúng là `P` và `Q`, viết bằng lời rõ ràng.
3. **Viết hai nghĩa vụ.** `P ⇒ Q` và `Q ⇒ P`.
4. **Tìm trường hợp phân biệt.** Có thể có `P` đúng, `Q` sai hoặc ngược lại không?
5. **Chọn phương pháp cho từng chiều.** Bảng chân trị, chứng minh trực tiếp, phản đảo hoặc chia trường hợp.
6. **Kiểm tra phép biến đổi.** Có chia cho không, đổi miền hoặc thêm nghiệm không?
7. **Nêu kết luận đúng phạm vi.** Tương đương vô điều kiện hay chỉ dưới giả định đã cho?

Nếu một chiều không đúng, có thể sửa yêu cầu thành kéo theo một chiều, hoặc điều chỉnh giả định để có phát biểu hai chiều đúng. Không nên giữ dấu tương đương chỉ vì nó làm công thức trông cân đối.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Hai vế tương đương nghĩa là cả hai luôn đúng | Chúng có thể cùng sai; cần cùng giá trị chân trị |
| Chứng minh một chiều là đủ | Tách và chứng minh chiều còn lại |
| Hai vế cùng đúng ở vài ví dụ nên tương đương | Xét mọi phép gán hoặc chứng minh trên toàn miền |
| Đảo một phép kéo theo vẫn đúng | Tìm phản ví dụ cho chiều ngược |
| Biến đổi đại số nào cũng dùng dấu hai chiều | Kiểm tra tính đảo ngược và miền xác định |
| Tương đương trong một miền thì đúng trong mọi miền | Giữ miền như một phần của phát biểu |
| Bộ kiểm tra không chấp nhận sai thì đã hoàn toàn đúng | Cần kiểm tra cả việc có từ chối nhầm dữ liệu hợp lệ không |
| Chuỗi lồng song điều kiện buộc mọi vế có cùng giá trị | Viết rõ hội của các song điều kiện cần có |
| Tương đương logic đồng nghĩa cùng tác dụng khi chạy mã | Xét thêm quy tắc đánh giá và tác dụng phụ |

## 13. Bài tập tự kiểm tra

### Bài 1 — Hai vế cùng sai

Nếu `P` và `Q` đều sai, `P ⇔ Q` đúng hay sai? `P ∧ Q` thì sao?

**Gợi ý trả lời:** song điều kiện đúng, hội sai. Hai công thức có ý nghĩa khác nhau.

### Bài 2 — Tách hai chiều

Viết “`P` khi và chỉ khi `Q`” chỉ bằng hội và hai phép kéo theo.

**Gợi ý trả lời:** `(P ⇒ Q) ∧ (Q ⇒ P)`.

### Bài 3 — Tìm phản ví dụ

Với số nguyên `n`, phát biểu “`n` chia hết cho `8` khi và chỉ khi `n` chia hết cho `4`” có đúng không?

**Gợi ý trả lời:** sai với `n=4`. Chiều chia hết cho `8` kéo theo chia hết cho `4` đúng, nhưng chiều ngược không đúng.

### Bài 4 — Cùng đúng chưa đủ

Vì `P∧Q` và `P∨Q` đều đúng khi `P,Q` đúng, có thể kết luận chúng tương đương logic không?

**Gợi ý trả lời:** không. Với `P` đúng, `Q` sai, hội sai còn tuyển đúng.

### Bài 5 — Chiều nào bị vi phạm?

Bộ kiểm tra từ chối một đầu vào hợp lệ. Nó đã vi phạm `A ⇒ V` hay `V ⇒ A`?

**Gợi ý trả lời:** vi phạm `V ⇒ A`, vì có trường hợp dữ liệu hợp lệ nhưng không được chấp nhận.

### Bài 6 — Phép bình phương

Trên số thực, `x=3 ⇔ x²=9` có đúng không? Cần bổ sung điều kiện gì cho vế phải để có tương đương đúng?

**Gợi ý trả lời:** chưa đúng vì `x=−3` thỏa `x²=9`. Có thể dùng `x²=9 ∧ x≥0`.

### Bài 7 — Miền đầu vào

Điều kiện `x<5` và `x≤4` có tương đương trên số nguyên không? Trên số thực thì sao?

**Gợi ý trả lời:** có trên số nguyên. Không trên số thực, vì `x=4.5` phân biệt hai điều kiện.

### Bài 8 — Song điều kiện lồng nhau

Với `P,Q,R` đều sai, tính `(P ⇔ Q) ⇔ R`. So sánh với `(P ⇔ Q) ∧ (Q ⇔ R)`.

**Gợi ý trả lời:** công thức lồng nhau sai; hội của hai song điều kiện đúng.

### Bài 9 — Một chiều chưa đủ cho bộ kiểm tra

Vì sao bộ kiểm tra luôn trả về “từ chối” có thể thỏa “chấp nhận thì hợp lệ” nhưng vẫn không thỏa đặc tả hai chiều, nếu miền có đầu vào hợp lệ?

**Gợi ý trả lời:** nó không chấp nhận sai, nhưng cũng không chấp nhận đầu vào hợp lệ nào. Vì vậy, chiều “hợp lệ thì chấp nhận” thất bại.

## 14. Giữ đủ hai chiều trong lập luận

Phát biểu hai chiều là một cam kết mạnh: mỗi điều kiện xác định đúng những trường hợp của điều kiện còn lại. Một hàng chân trị khác nhau hoặc một phản ví dụ hợp lệ đủ làm cam kết đó sai.

Khi đọc đặc tả, hãy hỏi cả “điều này đủ chưa?” và “điều này có bắt buộc không?”. Khi chứng minh, chia rõ hai chiều. Khi biến đổi, giữ đúng miền và điều kiện để mỗi bước đảo ngược được. Những thói quen này giúp nối logic mệnh đề với chứng minh toán học và tính đúng đắn của thuật toán.
