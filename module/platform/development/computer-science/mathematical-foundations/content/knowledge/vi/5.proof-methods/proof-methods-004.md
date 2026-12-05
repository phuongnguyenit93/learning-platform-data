# Chứng minh bằng phản chứng

Có những kết luận khó chứng minh trực tiếp vì ta chưa biết phải bắt đầu từ đâu. Trong trường hợp đó, ta có thể tạm giả sử kết luận cần chứng minh là sai, rồi dùng các giả thiết và định nghĩa đã biết để suy ra một điều không thể xảy ra. Khi giả thiết phủ định dẫn đến mâu thuẫn, ta kết luận giả thiết ấy sai và kết luận ban đầu phải đúng. Cách lập luận này được gọi là **chứng minh bằng phản chứng**.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, chứng minh bằng phản chứng rèn cách kiểm tra tính nhất quán của giả thiết, phát hiện điều kiện bất khả thi và lập luận về tính đúng đắn. Bài học thuộc chương **Phương pháp chứng minh**, tập trung vào cấu trúc của một chứng minh phản chứng, cách chọn giả định phủ định, các ví dụ số học và ứng dụng khi phân tích mô hình hoặc thuật toán.

Sau bài học, bạn có thể:

- Viết đúng phủ định của kết luận cần chứng minh.
- Dùng giả thiết phủ định cùng các định nghĩa và định lý đã biết để suy ra mâu thuẫn.
- Phân biệt chứng minh phản chứng với chứng minh trực tiếp và chứng minh phản đảo.
- Áp dụng phản chứng cho mệnh đề tồn tại, phổ quát, tính duy nhất và các bài toán số học.
- Nhận diện lập luận vòng quanh, giả định thiếu căn cứ và mâu thuẫn không liên quan.

## 1. Ý tưởng cốt lõi

Một chứng minh toán học bắt đầu từ những giả thiết được chấp nhận và phải đi đến kết luận bằng các bước suy luận hợp lệ. Với chứng minh phản chứng, ta thêm một giả thiết tạm thời: **phủ định của kết luận**. Nếu từ các giả thiết ban đầu và giả thiết tạm thời suy ra mâu thuẫn, thì không thể có trường hợp kết luận sai.

Ký hiệu `Γ` là tập giả thiết và `Q` là kết luận. Ta muốn chứng minh `Q` từ `Γ`. Chứng minh phản chứng có cấu trúc:

\[
\Gamma,\;\neg Q\;\vdash\;\bot
\qquad\Longrightarrow\qquad
\Gamma\;\vdash\;Q.
\]

Trong đó:

- `¬Q` là phủ định của kết luận Q.
- `⊥` là ký hiệu biểu diễn mâu thuẫn, tức một điều không thể đúng trong hệ tiên đề đang sử dụng.
- `⊢` biểu thị rằng kết luận ở bên phải được suy ra bằng một chuỗi lập luận hợp lệ từ các giả thiết ở bên trái.

Mâu thuẫn có thể xuất hiện dưới dạng `P ∧ ¬P`, hai kết quả trái ngược như `a < b` và `a ≥ b`, một số vừa chẵn vừa lẻ, hoặc một đẳng thức không thể đúng như `0 = 1` trong số học thông thường.

### Các bước thực hiện

1. **Nêu rõ điều cần chứng minh:** viết kết luận thành một mệnh đề Q.
2. **Phủ định kết luận:** xác định chính xác `¬Q`, chú ý đến lượng từ và điều kiện của mệnh đề.
3. **Giả sử phủ định đúng:** tạm thêm `¬Q` vào các giả thiết đã cho.
4. **Suy luận:** dùng định nghĩa, giả thiết, định lý đã biết và phép biến đổi hợp lệ để phát triển hệ quả.
5. **Chỉ ra mâu thuẫn:** nêu rõ hai điều không thể đồng thời đúng hoặc kết quả trái với giả thiết đã được chấp nhận.
6. **Kết luận:** giả thiết `¬Q` không thể đúng; do đó Q đúng.

Điểm quan trọng là phải chỉ ra được mâu thuẫn cụ thể. Cảm giác rằng giả thiết “có vẻ vô lý” chưa phải là một chứng minh.

## 2. Phủ định đúng mệnh đề cần chứng minh

Một lỗi thường gặp là phủ định sai kết luận. Trước khi bắt đầu phản chứng, hãy xác định cấu trúc logic của mệnh đề.

| Kết luận cần chứng minh | Phủ định cần giả sử |
|---|---|
| `Q` | `¬Q` |
| `P ⇒ Q` | `P ∧ ¬Q` (phủ định của kéo theo) |
| `∀x∈D, P(x)` | `∃x∈D, ¬P(x)` |
| `∃x∈D, P(x)` | `∀x∈D, ¬P(x)` |
| `¬∃x∈D, P(x)` | `∃x∈D, P(x)` |
| `∃!x∈D, P(x)` | Không tồn tại duy nhất: không có nghiệm hoặc có ít nhất hai nghiệm phân biệt |

Hai quy tắc phủ định lượng từ đặc biệt quan trọng:

\[
\neg\forall x\in D\;P(x)
\;\equiv\;
\exists x\in D\;\neg P(x),
\]

\[
\neg\exists x\in D\;P(x)
\;\equiv\;
\forall x\in D\;\neg P(x).
\]

Ví dụ, phủ định của câu “mọi số nguyên n đều có `n² ≥ 0`” là “tồn tại một số nguyên n sao cho `n² < 0`”. Không phải “mọi số nguyên n đều có `n² < 0`”.

Với kết luận “tồn tại duy nhất x thỏa P(x)”, phủ định có hai khả năng: không có đối tượng nào thỏa P, hoặc có ít nhất hai đối tượng phân biệt cùng thỏa P. Do đó:

\[
\neg\exists!x\;P(x)
\;\equiv\;
\big(\forall x\;\neg P(x)\big)
\;\lor\;
\exists x\exists y\;\big(P(x)\land P(y)\land x\ne y\big).
\]

Viết đúng phủ định giúp ta chọn được giả thiết tạm thời có ý nghĩa và tránh chứng minh một mệnh đề khác với đề bài.

## 3. Ví dụ đơn giản: không có số nguyên lớn nhất

Ta chứng minh không tồn tại số nguyên lớn nhất.

**Mệnh đề:** Với mọi số nguyên `n`, tồn tại một số nguyên lớn hơn n.

\[
\forall n\in\mathbb{Z}\;\exists m\in\mathbb{Z}\;(m>n).
\]

**Chứng minh bằng phản chứng:** Giả sử kết luận sai. Khi đó tồn tại một số nguyên `N` là số nguyên lớn nhất, nghĩa là:

\[
\forall m\in\mathbb{Z},\quad m\le N.
\]

Nhưng `N+1` cũng là số nguyên và `N+1>N`. Điều này trái với giả thiết rằng mọi số nguyên đều không lớn hơn N. Ta có mâu thuẫn. Vậy không có số nguyên lớn nhất. `□`

Ví dụ này cho thấy cách dùng phản chứng với mệnh đề phủ định một câu phổ quát: ta giả sử có một đối tượng vi phạm kết luận tổng quát, rồi tạo ra một đối tượng còn lớn hơn nó.

## 4. Ví dụ kinh điển: căn bậc hai của 2 là số vô tỉ

Ta chứng minh `√2` không phải số hữu tỉ. Một số hữu tỉ có thể viết dưới dạng phân số `p/q`, trong đó p, q là số nguyên, `q ≠ 0`. Ta luôn có thể rút gọn phân số để `p` và `q` nguyên tố cùng nhau.

**Mệnh đề:** `√2` là số vô tỉ.

**Chứng minh bằng phản chứng:** Giả sử ngược lại rằng `√2` là số hữu tỉ. Khi đó tồn tại hai số nguyên p, q sao cho:

\[
\sqrt{2}=\frac{p}{q},\qquad q\ne 0,
\]

và phân số đã được rút gọn, tức là `gcd(p,q)=1`. Bình phương hai vế:

\[
p^2=2q^2.
\]

Vì `p²` bằng hai lần một số nguyên nên `p²` chẵn. Nếu p lẻ thì có dạng `p=2k+1`; khi đó:

\[
p^2=(2k+1)^2=4k^2+4k+1=2(2k^2+2k)+1,
\]

đây là số lẻ. Vì vậy p phải chẵn. Đặt `p=2k`. Thay vào đẳng thức trên:

\[
4k^2=2q^2
\quad\Longrightarrow\quad
q^2=2k^2.
\]

Lập luận tương tự cho thấy `q²` chẵn nên q cũng chẵn. Như vậy cả p và q đều chia hết cho 2, trái với điều kiện `gcd(p,q)=1` rằng phân số đã rút gọn.

Giả thiết `√2` là số hữu tỉ dẫn đến mâu thuẫn. Do đó `√2` là số vô tỉ. `□`

Trong chứng minh này, mâu thuẫn không nằm ở riêng đẳng thức `p²=2q²`; đẳng thức đó hoàn toàn có thể đúng với một số nguyên p, q. Mâu thuẫn xuất hiện khi ta đồng thời yêu cầu phân số đã tối giản và chứng minh được cả tử lẫn mẫu đều chẵn.

## 5. Ví dụ: có vô hạn số nguyên tố

Phản chứng cũng hữu ích khi chứng minh một tập hợp không thể hữu hạn.

**Mệnh đề:** Có vô hạn số nguyên tố.

**Chứng minh bằng phản chứng:** Giả sử chỉ có hữu hạn số nguyên tố. Liệt kê tất cả chúng là:

\[
p_1,p_2,\ldots,p_n.
\]

Xét số nguyên:

\[
N=p_1p_2\cdots p_n+1.
\]

Vì `N>1`, N có ít nhất một ước nguyên tố, gọi là q. Theo giả thiết, q phải nằm trong danh sách `p_1,...,p_n`. Do đó q chia hết tích `p_1p_2...p_n`.

Mặt khác, q cũng chia N. Vì vậy q phải chia hiệu:

\[
N-p_1p_2\cdots p_n=1.
\]

Không có số nguyên tố nào chia hết 1. Mâu thuẫn này cho thấy giả thiết chỉ có hữu hạn số nguyên tố là sai. Vậy có vô hạn số nguyên tố. `□`

Điểm cần chú ý: số N được tạo ra không nhất thiết là số nguyên tố. Ta chỉ cần biết N lớn hơn 1 nên có một ước nguyên tố q; ước nguyên tố ấy không thể nằm trong danh sách đã giả sử là đầy đủ.

## 6. Phản chứng để chứng minh tính duy nhất

Muốn chứng minh một đối tượng thỏa điều kiện là duy nhất, ta cần chứng minh không thể có hai đối tượng khác nhau cùng thỏa điều kiện. Phản chứng thường được dùng bằng cách giả sử tồn tại hai nghiệm phân biệt rồi suy ra chúng thực ra bằng nhau.

Giả sử cần chứng minh phương trình:

\[
2x+3=7
\]

có nhiều nhất một nghiệm thực.

**Chứng minh:** Giả sử có hai nghiệm thực x và y khác nhau. Vì cả hai đều là nghiệm nên:

\[
2x+3=7,\qquad 2y+3=7.
\]

Lấy hai đẳng thức trừ nhau, ta được `2x-2y=0`, suy ra `x=y`. Điều này trái với giả thiết `x≠y`. Vậy phương trình có nhiều nhất một nghiệm.

Để kết luận phương trình có **đúng một** nghiệm, còn phải chứng minh tồn tại nghiệm. Thay `x=2` vào phương trình cho `2·2+3=7`, nên x=2 là nghiệm. Kết hợp tồn tại và duy nhất, phương trình có đúng một nghiệm thực.

Mẫu lập luận tổng quát để chứng minh tính duy nhất của nghiệm là:

1. Giả sử x và y đều thỏa mãn điều kiện P.
2. Giả sử thêm `x≠y` (phủ định của tính duy nhất).
3. Dùng P(x), P(y) và các giả thiết để suy ra `x=y`.
4. Mâu thuẫn với `x≠y`, nên không thể có hai nghiệm phân biệt.

## 7. Phản chứng và chứng minh phản đảo khác nhau thế nào?

Hai phương pháp này thường bị nhầm vì đều sử dụng phủ định của một mệnh đề. Tuy nhiên, mục tiêu và cấu trúc suy luận khác nhau.

Giả sử cần chứng minh `P ⇒ Q`:

| Phương pháp | Giả thiết bắt đầu | Việc cần suy ra |
|---|---|---|
| Trực tiếp | P | Q |
| Phản đảo | `¬Q` | `¬P` |
| Phản chứng | P và `¬Q` | Mâu thuẫn `⊥` |

**Chứng minh phản đảo** chứng minh mệnh đề tương đương về logic: `¬Q ⇒ ¬P`. Không cần giả sử đồng thời P. **Chứng minh phản chứng** giả sử cả P (điều kiện của kéo theo) và `¬Q` (phủ định kết luận), rồi chứng minh hai giả thiết đó không thể đồng thời đúng.

Ví dụ, mệnh đề “nếu n² chẵn thì n chẵn” có thể chứng minh bằng phản đảo:

- Giả sử n lẻ, tức `n=2k+1`.
- Khi đó `n²=4k²+4k+1` là số lẻ.
- Vậy nếu n² chẵn thì n không thể lẻ; do đó n chẵn.

Nếu dùng phản chứng, ta giả sử `n²` chẵn nhưng n lẻ, rồi khai triển n² để thấy nó vừa chẵn theo giả thiết vừa lẻ theo phép tính. Cả hai cách đều hợp lệ; hãy chọn cách làm cho lập luận rõ nhất.

## 8. Dùng phản chứng với các lượng từ

Phản chứng đặc biệt hữu ích khi phủ định của kết luận tạo ra một đối tượng cụ thể để ta phân tích.

### Chứng minh mệnh đề phổ quát

Để chứng minh `∀x∈D P(x)`, giả sử phủ định:

\[
\exists x\in D\;\neg P(x).
\]

Chọn một phần tử `x₀` thỏa `¬P(x₀)` và dùng giả thiết để suy ra mâu thuẫn. Khi không thể tồn tại phản ví dụ, mệnh đề P đúng với mọi x trong D.

### Chứng minh không tồn tại đối tượng

Để chứng minh `¬∃x∈D P(x)`, giả sử có một `x₀∈D` thỏa P(x₀). Từ đặc điểm của x₀ và các giả thiết, suy ra điều bất khả thi. Khi đó không có đối tượng nào thỏa P.

### Chứng minh tồn tại

Để chứng minh `∃x∈D P(x)` bằng phản chứng trong logic cổ điển, giả sử không có đối tượng nào thỏa P:

\[
\forall x\in D\;\neg P(x).
\]

Nếu giả thiết này dẫn đến mâu thuẫn, ta kết luận phải tồn tại ít nhất một đối tượng thỏa P. Cách chứng minh này có thể xác lập sự tồn tại mà không trực tiếp chỉ ra đối tượng cụ thể. Nếu bài toán yêu cầu xây dựng hoặc tính ra một nghiệm, nên cung cấp nghiệm tường minh khi có thể.

### Chứng minh tồn tại duy nhất

Để chứng minh `∃!x∈D P(x)`, thường tách thành hai phần:

- **Tồn tại:** tìm một đối tượng `x₀∈D` thỏa P(x₀), có thể dùng phản chứng nếu phù hợp.
- **Duy nhất:** giả sử có hai đối tượng x, y cùng thỏa P và `x≠y`; suy ra mâu thuẫn.

Không được chỉ chứng minh phần duy nhất rồi kết luận có đúng một đối tượng, vì “nhiều nhất một” vẫn cho phép không có đối tượng nào.

## 9. Ứng dụng trong khoa học máy tính

Trong khoa học máy tính, nhiều lập luận có dạng “không thể có trạng thái như vậy”, “không thể có hai kết quả khác nhau” hoặc “không tồn tại đầu vào vi phạm tính chất”. Đây là những tình huống tự nhiên để dùng phản chứng.

### Kiểm tra tính nhất quán của ràng buộc

Giả sử hệ thống yêu cầu một tài khoản vừa phải đang hoạt động (`Active(u)`) vừa không được hoạt động (`¬Active(u)`). Để chứng minh không có tài khoản nào thỏa đồng thời hai điều kiện, giả sử tồn tại u như vậy. Khi đó ta có `Active(u) ∧ ¬Active(u)`, là mâu thuẫn. Điều này cho thấy tập điều kiện không thể đồng thời thỏa mãn.

Trong mô hình hóa dữ liệu, cách làm tương tự giúp chứng minh một tập ràng buộc không có nghiệm. Cần phân biệt việc phát hiện mâu thuẫn trong mô hình với việc khẳng định toàn bộ phần mềm không thể chạy: kết luận chỉ áp dụng cho miền và các điều kiện đã đưa vào mô hình.

### Lập luận về tính đúng đắn của thuật toán

Để chứng minh một thuật toán luôn trả kết quả đúng, ta có thể giả sử tồn tại một đầu vào hợp lệ mà thuật toán trả kết quả sai. Sau đó dùng đặc tả, bất biến vòng lặp, cấu trúc dữ liệu và các bước thực thi để suy ra rằng đầu ra vừa phải thỏa điều kiện đúng theo chứng minh, vừa vi phạm điều kiện ấy theo giả thiết. Mâu thuẫn cho thấy không thể có đầu vào phản ví dụ như vậy.

Ví dụ về cấu trúc lập luận:

1. Giả sử có một đầu vào hợp lệ khiến thuật toán trả về phần tử không phải phần tử cần tìm.
2. Dùng bất biến để chứng minh phần tử được trả về phải nằm trong tập ứng viên hợp lệ.
3. Dùng điều kiện kết thúc để chứng minh mọi ứng viên khác đã bị loại trừ hoặc phần tử trả về thỏa đặc tả.
4. Kết quả này trái với giả thiết rằng thuật toán trả về phần tử sai.

Phản chứng không thay thế việc xây dựng bất biến hoặc chứng minh các bước của thuật toán. Nó là cách tổ chức lập luận: giả sử có phản ví dụ rồi loại trừ khả năng đó bằng các thuộc tính đã chứng minh.

### Phân biệt chứng minh không tồn tại với chưa tìm thấy

Một chương trình chạy thử không tìm thấy phản ví dụ chỉ cho thấy chưa phát hiện được trường hợp sai trong những đầu vào đã thử. Để chứng minh không có phản ví dụ, cần một lập luận bao phủ toàn bộ miền đầu vào hoặc một phương pháp xác minh có cơ sở toán học. Phản chứng cung cấp cấu trúc cho lập luận đó khi ta có thể suy ra mâu thuẫn từ giả thiết rằng phản ví dụ tồn tại.

## 10. Những lỗi thường gặp

- **Phủ định sai kết luận:** đặc biệt dễ xảy ra với mệnh đề chứa `∀`, `∃` hoặc kéo theo. Hãy viết phủ định thành công thức trước khi suy luận.
- **Quên giữ các giả thiết ban đầu:** trong phản chứng, chỉ phủ định kết luận là giả thiết tạm thời; các giả thiết của đề bài vẫn phải được sử dụng.
- **Không nêu rõ mâu thuẫn:** cần chỉ ra hai điều trái nhau hoặc một kết quả vi phạm định nghĩa/giả thiết cụ thể.
- **Dùng một kết quả không được chứng minh:** không thể gọi một bước là “hiển nhiên” nếu nó chính là điều cần chứng minh.
- **Lập luận vòng quanh:** không được dùng kết luận Q để suy ra mâu thuẫn sau khi giả sử `¬Q`, trừ khi Q đã được chứng minh độc lập.
- **Đưa thêm giả thiết không có trong đề:** ví dụ tự giả sử một phân số tối giản mà chưa giải thích rằng mọi số hữu tỉ đều có thể viết ở dạng tối giản.
- **Nhầm phản chứng với phản đảo:** kiểm tra xem ta đang giả sử `P ∧ ¬Q` hay chỉ `¬Q`.
- **Kết luận quá rộng:** nếu mâu thuẫn chỉ xuất hiện dưới các giả thiết cụ thể, kết luận chỉ áp dụng trong phạm vi đó.

Một chứng minh phản chứng tốt cho người đọc thấy rõ: giả sử điều gì, dùng kết quả nào, mâu thuẫn nằm ở đâu và vì sao mâu thuẫn đó buộc kết luận ban đầu phải đúng.

## 11. Quy trình viết một chứng minh phản chứng

Khi trình bày lời giải, có thể dùng mẫu sau:

```text
Ta cần chứng minh: [kết luận Q].

Giả sử ngược lại rằng [phủ định của Q].
Từ giả thiết ..., theo định nghĩa/định lý ..., suy ra ...
Mặt khác, từ ..., ta có ...
Hai kết quả này mâu thuẫn vì ...
Vậy giả sử ngược lại là sai. Do đó [kết luận Q] đúng.
```

Trước khi hoàn thành, hãy kiểm tra:

1. Phủ định đã đúng về mặt logic chưa?
2. Các biến và miền xét có được xác định rõ không?
3. Mỗi bước suy luận có căn cứ không?
4. Mâu thuẫn có thật sự trái với một giả thiết, định nghĩa hoặc định lý đã biết không?
5. Kết luận cuối cùng có đúng là mệnh đề ban đầu không?

## 12. Bài tập tự kiểm tra

**Bài 1 – Không có số nguyên lớn nhất.** Viết phủ định của mệnh đề “với mọi số nguyên n, tồn tại số nguyên m lớn hơn n”. Dùng phản chứng để chứng minh mệnh đề ban đầu.

**Bài 2 – Số vô tỉ.** Trong chứng minh `√2` là số vô tỉ, vì sao phải chọn phân số `p/q` ở dạng tối giản? Mâu thuẫn xuất hiện ở bước nào?

**Bài 3 – Số nguyên tố.** Trình bày lại chứng minh có vô hạn số nguyên tố. Giải thích vì sao số `N=p_1p_2...p_n+1` không nhất thiết phải là số nguyên tố để lập luận vẫn đúng.

**Bài 4 – Tính duy nhất.** Giả sử x và y đều là nghiệm của phương trình `5x-4=11`. Hãy dùng phản chứng để chứng minh phương trình có nhiều nhất một nghiệm, sau đó chứng minh có đúng một nghiệm.

**Bài 5 – Phủ định lượng từ.** Viết phủ định chính xác của các mệnh đề: “mọi người dùng đều có email”, “có một tài liệu được công khai”, và “mỗi sinh viên có đúng một cố vấn”.

**Bài 6 – Phản chứng hay phản đảo?** Với mệnh đề “nếu n² chia hết cho 3 thì n chia hết cho 3”, hãy nêu cách chứng minh bằng phản đảo và cách chứng minh bằng phản chứng. Chỉ ra giả thiết tạm thời của mỗi cách.

**Bài tập tổng hợp:** Một thuật toán nhận danh sách số nguyên không rỗng và được mô tả là luôn trả về một phần tử nhỏ nhất. Hãy phác thảo chứng minh phản chứng cho tính đúng đắn của kết quả: giả sử thuật toán trả về phần tử không nhỏ nhất, dùng đặc tả “phần tử nhỏ nhất” để xác định một phần tử khác nhỏ hơn, rồi chỉ ra mâu thuẫn với điều kiện mà thuật toán đã chứng minh khi kết thúc. Nêu rõ bất biến hoặc điều kiện kết thúc cần có để lập luận này hoàn chỉnh.

Chứng minh bằng phản chứng đặc biệt hữu ích khi kết luận nói rằng không có phản ví dụ, không có hai đối tượng khác nhau cùng thỏa điều kiện, hoặc một trạng thái không thể tồn tại. Hãy bắt đầu bằng phủ định chính xác, phát triển hệ quả từ các giả thiết và chỉ kết luận khi đã chỉ ra mâu thuẫn cụ thể.
