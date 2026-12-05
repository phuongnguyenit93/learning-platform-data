# Quan hệ tương thích với phép toán

Trong chương **Quan hệ**, bài học này trình bày cách một quan hệ trên một tập hợp có thể được bảo toàn khi áp dụng các phép toán. Ta gọi đó là **tính tương thích với phép toán**. Khái niệm này kết nối lý thuyết quan hệ với cấu trúc đại số, đặc biệt là quan hệ tương đương tương thích (đồng dư), phép toán trên lớp tương đương và việc xây dựng cấu trúc thương.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Quan hệ tương thích giúp xác định khi nào có thể thay một đối tượng bằng một đối tượng tương đương trong một phép tính mà kết quả vẫn giữ cùng quan hệ; đây là nền tảng để định nghĩa phép toán trên lớp tương đương, số học modulo và các phép biến đổi bảo toàn cấu trúc.

Sau bài học, người học có thể:

- Định nghĩa quan hệ tương thích với một phép toán một ngôi hoặc nhiều ngôi.
- Kiểm tra một quan hệ có được bảo toàn bởi phép cộng, phép nhân hoặc phép toán khác hay không.
- Phân biệt quan hệ tương thích với quan hệ tương đương và quan hệ đồng dư.
- Giải thích vì sao một quan hệ tương đương tương thích cho phép định nghĩa phép toán trên các lớp tương đương.
- Chứng minh tính tương thích của đồng dư modulo với các phép toán số học.
- Phát hiện phép toán trên lớp tương đương không xác định tốt khi thiếu tính tương thích.
- Liên hệ tính tương thích với phép biến đổi đại số và mô hình hóa cấu trúc trong khoa học máy tính.

## 1. Quan hệ và phép toán trên một tập hợp

Cho tập hợp `A`. Một quan hệ hai ngôi `R` trên `A` là một tập con của `A × A`. Nếu `(a,b) ∈ R`, ta viết `a R b`.

Một **phép toán `k` ngôi** trên `A` là một hàm:

\[
f:A^k\to A.
\]

Phép toán một ngôi nhận một đối số, chẳng hạn phép lấy số đối `neg(a)=-a`. Phép toán hai ngôi nhận hai đối số, chẳng hạn phép cộng `+(a,b)=a+b` hoặc phép nhân `×(a,b)=ab`. Phép toán ba ngôi nhận ba đối số, và cứ tiếp tục như vậy.

Một quan hệ và một phép toán có thể tồn tại độc lập. Câu hỏi của bài học là: nếu các đầu vào có quan hệ `R` theo từng vị trí, thì đầu ra sau khi áp dụng phép toán có còn quan hệ `R` hay không?

## 2. Định nghĩa quan hệ tương thích với phép toán

Cho quan hệ `R` trên `A` và phép toán `k` ngôi `f:A^k → A`. Ta nói `R` **tương thích với `f`** nếu:

\[
\forall a_1,\ldots,a_k,b_1,\ldots,b_k\in A,
\]

\[
\left(\bigwedge_{i=1}^{k} a_i R b_i\right)
\Rightarrow
f(a_1,\ldots,a_k)\;R\;f(b_1,\ldots,b_k).
\]

Nói bằng lời: nếu từng cặp đối số tương ứng có quan hệ `R`, thì hai kết quả thu được khi áp dụng cùng phép toán cũng phải có quan hệ `R`.

Với phép toán hai ngôi `⋆`, điều kiện trở thành:

\[
a R b\land c R d
\quad\Rightarrow\quad
a\star c\;R\;b\star d.
\]

Với phép toán một ngôi `g`, điều kiện là:

\[
a R b\quad\Rightarrow\quad g(a)\;R\;g(b).
\]

Định nghĩa này đòi hỏi tính chất đúng với **mọi** đối số thuộc miền, không chỉ một vài trường hợp thử. Nếu một cấu trúc có nhiều phép toán, ta nói `R` tương thích với cấu trúc khi nó tương thích với từng phép toán được chỉ định trong cấu trúc đó.

## 3. Tương thích khác với quan hệ tương đương

Hai khái niệm thường xuất hiện cùng nhau nhưng trả lời hai câu hỏi khác nhau:

| Khái niệm | Điều kiện | Ý nghĩa |
|---|---|---|
| Quan hệ tương đương | Phản xạ, đối xứng, bắc cầu | Chia tập thành các lớp đối tượng được xem là tương đương |
| Quan hệ tương thích với phép toán | Các đầu vào có quan hệ thì đầu ra cũng có quan hệ | Phép toán bảo toàn quan hệ |
| Quan hệ đồng dư (congruence) | Vừa là quan hệ tương đương, vừa tương thích với các phép toán đang xét | Có thể xây dựng phép toán nhất quán trên các lớp tương đương |

Một quan hệ tương thích không nhất thiết là quan hệ tương đương. Ngược lại, một quan hệ tương đương không tự động tương thích với mọi phép toán.

Ví dụ, quan hệ `≤` trên `ℤ` tương thích với phép cộng theo nghĩa:

\[
a\le b\land c\le d
\quad\Rightarrow\quad
a+c\le b+d.
\]

Nhưng `≤` không đối xứng, nên không phải quan hệ tương đương và không phải quan hệ đồng dư.

Một quan hệ tương đương có thể không tương thích với một phép toán. Ta sẽ thấy điều đó qua quan hệ “có cùng giá trị tuyệt đối” ở phần ví dụ phản chứng.

## 4. Ví dụ 1: đồng dư modulo tương thích với phép cộng

Cho số nguyên dương `n`. Trên tập số nguyên `ℤ`, định nghĩa:

\[
a\equiv b\pmod n
\quad\Longleftrightarrow\quad
n\mid(a-b).
\]

Nghĩa là hiệu `a-b` chia hết cho `n`. Quan hệ đồng dư modulo `n` là quan hệ tương đương trên `ℤ`.

Ta chứng minh quan hệ này tương thích với phép cộng. Giả sử:

\[
a\equiv b\pmod n,
\qquad c\equiv d\pmod n.
\]

Theo định nghĩa, tồn tại các số nguyên `r,s` sao cho:

\[
a-b=nr,\qquad c-d=ns.
\]

Khi đó:

\[
(a+c)-(b+d)
=(a-b)+(c-d)
=nr+ns
=n(r+s).
\]

Vì `r+s ∈ ℤ`, hiệu `(a+c)-(b+d)` chia hết cho `n`. Do đó:

\[
\boxed{a+c\equiv b+d\pmod n.}
\]

Vậy đồng dư modulo `n` tương thích với phép cộng.

**Ví dụ số:** với modulo 5, ta có `7 ≡ 2 (mod 5)` và `8 ≡ 3 (mod 5)`. Cộng hai vế tương ứng:

\[
7+8=15\equiv 2+3=5\equiv0\pmod5.
\]

Hai cách chọn đại diện cho cùng hai lớp dư cho kết quả thuộc cùng lớp dư.

## 5. Ví dụ 2: đồng dư modulo tương thích với phép nhân

Tiếp tục giả sử:

\[
a\equiv b\pmod n,
\qquad c\equiv d\pmod n.
\]

Ta có thể viết:

\[
ac-bd=a(c-d)+d(a-b).
\]

Vì `n` chia hết cho `c-d` và `a-b`, nên `n` cũng chia hết cho `a(c-d)` và `d(a-b)`. Tổng của hai số chia hết cho `n` vẫn chia hết cho `n`. Do đó:

\[
n\mid(ac-bd),
\]

hay:

\[
\boxed{ac\equiv bd\pmod n.}
\]

Vậy đồng dư modulo `n` tương thích với phép nhân.

Với modulo 5 ở ví dụ trước:

\[
7\cdot8=56\equiv1\pmod5,
\qquad
2\cdot3=6\equiv1\pmod5.
\]

Kết quả vẫn cùng lớp dư. Kết hợp với phép cộng, ta có thể thực hiện các phép tính đa thức trên các lớp dư modulo `n` mà không phụ thuộc vào đại diện được chọn.

## 6. Ví dụ 3: đồng dư modulo tương thích với phép lấy số đối

Giả sử `a ≡ b (mod n)`. Khi đó `n | (a-b)`. Ta có:

\[
(-a)-(-b)=-(a-b).
\]

Nếu `n` chia hết cho `a-b`, nó cũng chia hết cho số đối của hiệu đó. Vì vậy:

\[
\boxed{-a\equiv-b\pmod n.}
\]

Quan hệ đồng dư tương thích với phép toán một ngôi lấy số đối.

Các kết quả trên cho phép kết luận rằng nếu thay một số nguyên bằng một số đồng dư với nó modulo `n`, giá trị của biểu thức được tạo từ phép cộng, phép nhân và phép lấy số đối vẫn giữ nguyên lớp dư. Ta không cần chứng minh lại từ đầu cho từng biểu thức cụ thể; có thể dùng tính tương thích của các phép toán thành phần.

## 7. Ví dụ 4: quan hệ cùng tính chẵn lẻ

Trên `ℤ`, định nghĩa `a R b` nếu `a` và `b` cùng tính chẵn lẻ, tức:

\[
a R b\quad\Longleftrightarrow\quad 2\mid(a-b).
\]

Đây chính là đồng dư modulo 2. Theo các chứng minh ở trên, `R` là quan hệ tương đương và tương thích với phép cộng, phép nhân và phép lấy số đối.

Có thể kiểm tra bằng bảng:

| `a` | `b` | Quan hệ | `a+1` | `b+1` | Quan hệ sau khi cộng 1 |
|---:|---:|---|---:|---:|---|
| 2 | 8 | Cùng chẵn | 3 | 9 | Cùng lẻ |
| 3 | 7 | Cùng lẻ | 4 | 8 | Cùng chẵn |
| -2 | 4 | Cùng chẵn | -1 | 5 | Cùng lẻ |

Phép cộng cùng một số vào hai số cùng tính chẵn lẻ sẽ bảo toàn quan hệ. Ví dụ này cũng cho thấy quan hệ không yêu cầu hai số bằng nhau; chúng chỉ cần thuộc cùng lớp tương đương.

## 8. Ví dụ phản chứng: quan hệ tương đương không tương thích với phép cộng

Trên `ℤ`, định nghĩa:

\[
a R b\quad\Longleftrightarrow\quad |a|=|b|.
\]

Đây là quan hệ tương đương:

- Phản xạ vì `|a|=|a|`.
- Đối xứng vì nếu `|a|=|b|` thì `|b|=|a|`.
- Bắc cầu vì nếu `|a|=|b|` và `|b|=|c|` thì `|a|=|c|`.

Tuy nhiên, `R` không tương thích với phép cộng. Ta có:

\[
1 R (-1),\qquad 1 R 1.
\]

Nếu tương thích với phép cộng, phải có:

\[
1+1\;R\;(-1)+1.
\]

Điều này yêu cầu `2 R 0`, tức `|2|=|0|`, nhưng `2 ≠ 0`. Vậy điều kiện tương thích bị vi phạm.

Ví dụ này chứng minh rằng tính tương đương không đủ để bảo đảm phép toán trên lớp tương đương được xác định tốt. Ta cần thêm điều kiện tương thích.

## 9. Quan hệ tương thích với một phép toán chưa chắc tương thích với phép toán khác

Tính tương thích luôn được xét đối với một phép toán cụ thể. Một quan hệ có thể tương thích với phép cộng nhưng không tương thích với phép nhân, hoặc ngược lại.

Ví dụ, quan hệ `≤` trên `ℤ` tương thích với phép cộng như đã nêu. Nhưng nó không tương thích với phép nhân trên toàn bộ số nguyên. Chọn:

\[
0\le1,\qquad -1\le-1.
\]

Nếu tương thích với phép nhân, ta phải có:

\[
0\cdot(-1)\le1\cdot(-1),
\]

tức `0 ≤ -1`, sai. Vậy `≤` không tương thích với phép nhân trên `ℤ`. Nguyên nhân là nhân một bất đẳng thức với một số âm có thể đảo chiều thứ tự.

Trên tập số nguyên không âm, thứ tự `≤` tương thích với cả phép cộng và phép nhân: nếu `0≤a≤b` và `0≤c≤d`, thì `ac≤bc≤bd`. Miền và điều kiện của phép toán có thể làm thay đổi kết luận.

Khi phát biểu tính tương thích, luôn ghi rõ:

- Tập nền `A`.
- Quan hệ `R`.
- Phép toán đang xét và số lượng đối số.
- Miền giá trị mà các đối số được phép nhận.

## 10. Quan hệ đồng dư và phép toán trên lớp tương đương

Cho `~` là một quan hệ tương đương trên tập `A`. Lớp tương đương của `a` được ký hiệu:

\[
[a]=\{x\in A\mid x\sim a\}.
\]

Tập tất cả các lớp tương đương được ký hiệu `A/~` và gọi là **tập thương**.

Giả sử `⋆` là phép toán hai ngôi trên `A`. Ta muốn định nghĩa phép toán trên các lớp tương đương bằng:

\[
[a]\;\widehat{\star}\;[b]=[a\star b].
\]

Để định nghĩa này có ý nghĩa, kết quả không được phụ thuộc vào đại diện đã chọn cho mỗi lớp. Nếu `a~a'` và `b~b'`, ta cần:

\[
[a\star b]=[a'\star b'].
\]

Điều này tương đương với:

\[
a\star b\sim a'\star b'.
\]

Đó chính là điều kiện tương thích của `~` với phép toán `⋆`. Vì thế, khi `~` là quan hệ tương đương và tương thích với `⋆`, ta có thể định nghĩa phép toán trên tập thương một cách nhất quán.

Một quan hệ tương đương tương thích với tất cả phép toán của cấu trúc đại số được gọi là **quan hệ đồng dư** (*congruence relation*) trên cấu trúc đó.

## 11. Vì sao cần tính tương thích: phép toán phải xác định tốt

Một phép định nghĩa trên lớp tương đương phải cho cùng kết quả dù ta chọn đại diện nào trong lớp.

Với quan hệ `R` “có cùng giá trị tuyệt đối” ở phần trước, ta có:

\[
[1]=[-1].
\]

Nếu cố định nghĩa phép cộng lớp bằng cách cộng đại diện, ta có thể nhận được:

- Chọn đại diện `1` cho cả hai lớp: `1+1=2`, cho lớp `[2]`.
- Chọn đại diện `-1` cho lớp thứ nhất và `1` cho lớp thứ hai: `-1+1=0`, cho lớp `[0]`.

Nhưng `[2] ≠ [0]` vì `|2| ≠ |0|`. Cùng một cặp lớp đầu vào lại cho hai lớp kết quả khác nhau. Do đó phép cộng trên tập thương không được xác định tốt.

Ngược lại, với đồng dư modulo `n`, tính tương thích đã được chứng minh bảo đảm phép cộng và phép nhân lớp không phụ thuộc vào đại diện. Ta có thể viết:

\[
\mathbb Z/n\mathbb Z
\]

cho tập các lớp dư modulo `n`, và định nghĩa cộng, nhân các lớp bằng cách lấy lớp của tổng hoặc tích đại diện.

## 12. Ví dụ: số học modulo 5 trên các lớp dư

Với modulo 5, tập thương có năm lớp:

\[
\mathbb Z/5\mathbb Z=\{[0],[1],[2],[3],[4]\}.
\]

Mỗi số nguyên thuộc đúng một trong năm lớp này. Ví dụ:

\[
[7]=[2],\qquad[-3]=[2],\qquad[12]=[2].
\]

Phép cộng lớp được định nghĩa:

\[
[a]+[b]=[a+b].
\]

Chẳng hạn:

\[
[7]+[8]=[15]=[0],
\]

và nếu dùng đại diện `2` cùng `3`:

\[
[2]+[3]=[5]=[0].
\]

Hai cách chọn đại diện cho cùng hai lớp đều cho lớp kết quả `[0]`.

Tương tự, phép nhân lớp:

\[
[a]\cdot[b]=[ab]
\]

được xác định tốt. Ví dụ:

\[
[7]\cdot[8]=[56]=[1],
\qquad
[2]\cdot[3]=[6]=[1].
\]

Đây là lý do số học modulo có thể thực hiện trực tiếp trên các lớp dư thay vì phải chọn một số nguyên cụ thể làm đại diện ở mọi bước.

## 13. Tương thích với nhiều phép toán và cấu trúc đại số

Một cấu trúc đại số có thể gồm một tập nền cùng nhiều phép toán, chẳng hạn:

- Nhóm: một phép toán hai ngôi, phần tử đơn vị và phép lấy nghịch đảo.
- Vành: hai phép toán hai ngôi thường được ký hiệu cộng và nhân, cùng các tính chất tương ứng.
- Trường: các phép toán cộng và nhân, với phép nghịch đảo nhân trên phần tử khác không.

Để một quan hệ tương đương là quan hệ đồng dư của cấu trúc, nó phải tương thích với tất cả phép toán thuộc cấu trúc. Với một vành, chỉ chứng minh tương thích với phép cộng chưa đủ; cần kiểm tra cả phép nhân và phép lấy số đối (hoặc các phép toán cơ bản tương ứng trong định nghĩa cấu trúc).

Với phép toán `k` ngôi `f`, điều kiện luôn được kiểm tra theo từng vị trí:

\[
a_1\sim b_1,\ldots,a_k\sim b_k
\quad\Rightarrow\quad
f(a_1,\ldots,a_k)\sim f(b_1,\ldots,b_k).
\]

Nếu cấu trúc có nhiều phép toán, ta áp dụng điều kiện cho từng phép toán. Không thể suy ra tương thích với một phép toán mới chỉ vì quan hệ đã tương thích với một phép toán khác, trừ khi có định lý hoặc lập luận bổ sung.

## 14. Tương thích và biểu thức được xây dựng từ phép toán

Nếu quan hệ tương đương `~` tương thích với các phép toán cơ bản, nó cũng bảo toàn các biểu thức được xây dựng hữu hạn từ những phép toán đó.

Ví dụ, nếu `~` tương thích với phép cộng và phép nhân, từ:

\[
a\sim a',\qquad b\sim b'
\]

ta suy ra:

\[
a+b\sim a'+b',
\qquad
ab\sim a'b'.
\]

Áp dụng lặp lại, với biểu thức đa thức `p(x₁,...,xₖ)` có hệ số và phép toán phù hợp, nếu từng biến đầu vào được thay bằng một phần tử tương đương thì giá trị biểu thức vẫn thuộc cùng lớp tương đương.

Đây là nguyên tắc hữu ích khi rút gọn phép tính modulo: ta có thể thay một số bằng số dư của nó sau mỗi bước mà không thay đổi kết quả cuối cùng trong tập thương.

Tuy nhiên, không được áp dụng tự động cho phép chia. Phép chia không phải lúc nào cũng là phép toán toàn phần trên tập nền; trong `ℤ`, thương của hai số nguyên không nhất thiết là số nguyên, còn trong `ℤ/nℤ`, không phải mọi lớp khác không đều có nghịch đảo khi `n` là hợp số. Muốn sử dụng một phép toán, phải xác định miền mà phép toán được định nghĩa và kiểm tra tính tương thích trên miền đó.

## 15. Quy trình kiểm tra tính tương thích

Khi được hỏi quan hệ `R` có tương thích với phép toán `f` hay không, hãy làm theo các bước:

1. **Ghi rõ tập nền và miền:** xác định `A`, quan hệ `R` và kiểu đối số của `f`.
2. **Viết đúng điều kiện:** với phép toán `k` ngôi, giả sử `aᵢ R bᵢ` cho mọi vị trí `i`.
3. **Tính hai kết quả:** so sánh `f(a₁,...,aₖ)` với `f(b₁,...,bₖ)`.
4. **Dùng định nghĩa quan hệ:** chứng minh hai kết quả có quan hệ `R`.
5. **Nếu muốn bác bỏ:** tìm một bộ đối số thỏa tất cả tiền đề nhưng đầu ra không có quan hệ `R`.
6. **Nếu xây dựng tập thương:** kiểm tra thêm `R` là quan hệ tương đương và tương thích với mọi phép toán cần đưa lên tập thương.

Một chứng minh tổng quát phải dùng các đối số tùy ý. Một ví dụ cụ thể có thể bác bỏ tính tương thích, nhưng không thể tự chứng minh tính tương thích cho mọi trường hợp.

## 16. Những lỗi thường gặp

| Lỗi | Vì sao chưa đúng? | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra một cặp giá trị | Không chứng minh được điều kiện với mọi đối số | Viết chứng minh tổng quát với các phần tử tùy ý |
| Cho rằng quan hệ tương đương luôn tương thích | Ba tính chất tương đương không ràng buộc phép toán | Kiểm tra điều kiện bảo toàn riêng cho từng phép toán |
| Cho rằng tương thích đồng nghĩa với tương đương | Quan hệ `≤` tương thích với cộng nhưng không đối xứng | Phân biệt tính chất quan hệ và tính chất bảo toàn phép toán |
| Chỉ kiểm tra phép cộng trong cấu trúc có cả cộng và nhân | Có thể quan hệ không tương thích với phép nhân | Kiểm tra mọi phép toán thuộc cấu trúc |
| Định nghĩa phép toán trên lớp tương đương bằng một đại diện tùy ý | Kết quả có thể phụ thuộc đại diện | Chứng minh tính tương thích trước khi định nghĩa phép toán thương |
| Bỏ qua miền xác định của phép toán | Có thể dùng phép toán không toàn phần như thể nó luôn tồn tại | Nêu miền và điều kiện xác định trước khi kiểm tra |
| Dùng ví dụ đúng để kết luận tổng quát | Ví dụ chỉ xác nhận một trường hợp | Dùng định nghĩa cho chứng minh tổng quát; dùng phản ví dụ để bác bỏ |

## 17. Ghi nhớ

- Quan hệ `R` tương thích với phép toán `k` ngôi nếu các đầu vào tương ứng có quan hệ thì hai kết quả cũng có quan hệ.
- Tính tương thích được xét riêng cho từng phép toán và miền xác định.
- Quan hệ tương thích chưa chắc là quan hệ tương đương; quan hệ tương đương chưa chắc tương thích với một phép toán.
- Quan hệ đồng dư là quan hệ tương đương tương thích với các phép toán của cấu trúc đang xét.
- Tính tương thích bảo đảm phép toán trên lớp tương đương không phụ thuộc vào đại diện được chọn.
- Đồng dư modulo tương thích với phép cộng, phép nhân và phép lấy số đối, nên cho phép xây dựng số học trên các lớp dư.
- Trước khi định nghĩa phép toán trên tập thương, phải chứng minh quan hệ là tương đương và tương thích với phép toán đó.
