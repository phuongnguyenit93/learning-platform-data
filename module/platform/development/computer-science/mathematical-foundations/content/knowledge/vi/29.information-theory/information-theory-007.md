# Mã nhị phân, độ dài từ mã và tính giải mã duy nhất

Máy tính lưu trữ và truyền dữ liệu dưới dạng các bit 0 và 1. Khi muốn biểu diễn một tập ký hiệu như chữ cái, lệnh, trạng thái hoặc kết quả đo, ta gán cho mỗi ký hiệu một chuỗi bit. Chuỗi bit được gán cho một ký hiệu gọi là **từ mã**; tập các từ mã tạo thành một **mã nhị phân**.

Một mã có thể dùng các từ mã cùng độ dài hoặc độ dài khác nhau. Mã độ dài cố định dễ chia luồng bit thành từng khối. Mã độ dài biến đổi có thể dùng từ ngắn cho ký hiệu thường gặp và từ dài cho ký hiệu hiếm, nhưng cần bảo đảm người nhận phân chia luồng bit thành các từ mã một cách duy nhất. Nếu một chuỗi bit có hai cách phân tích thành các từ mã hợp lệ, thông điệp không thể được khôi phục chắc chắn.

Bài học thuộc chương **Lý thuyết thông tin** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Nội dung kết nối cách biểu diễn dữ liệu trong máy tính với độ dài mã và tính giải mã duy nhất. Ta sẽ xây dựng định nghĩa, kiểm tra các ví dụ, tìm hiểu mã tiền tố và dùng bất đẳng thức Kraft để đánh giá khả năng tồn tại của mã nhị phân.

Sau bài học, bạn có thể:

- Mô tả một mã nhị phân như ánh xạ từ bảng ký hiệu nguồn sang các chuỗi bit.
- Tính độ dài của từ mã và độ dài trung bình theo phân phối ký hiệu.
- Phân biệt mã độ dài cố định và mã độ dài biến đổi.
- Giải thích vì sao mã độ dài cố định có thể giải mã bằng cách chia khối.
- Kiểm tra tính giải mã duy nhất bằng cách tìm các cách phân tích chuỗi bit.
- Nhận biết mã tiền tố và giải thích vì sao mã tiền tố luôn giải mã duy nhất.
- Dùng cây mã để biểu diễn và giải mã từ mã tiền tố.
- Phát biểu bất đẳng thức Kraft cho mã nhị phân và hiểu đúng phạm vi của nó.

## 1. Ký hiệu nguồn và từ mã

Gọi `S` là bảng ký hiệu nguồn hữu hạn, chẳng hạn:

\[
S=\{A,B,C,D\}.
\]

Một **mã nhị phân** gán cho mỗi ký hiệu `s∈S` một chuỗi hữu hạn gồm các bit 0 và 1. Ta ký hiệu ánh xạ mã hóa là:

\[
\boxed{c:S\to\{0,1\}^{+}.}
\]

Ở đây `\{0,1\}^{+}` là tập các chuỗi bit có độ dài dương. Chuỗi `c(s)` gọi là từ mã của ký hiệu s. Độ dài từ mã được ký hiệu:

\[
\boxed{\ell(s)=|c(s)|.}
\]

Ví dụ:

| Ký hiệu nguồn | Từ mã | Độ dài |
|---|---|---:|
| A | `00` | 2 bit |
| B | `01` | 2 bit |
| C | `10` | 2 bit |
| D | `11` | 2 bit |

Mỗi ký hiệu được gán một từ mã khác nhau. Khi mã hóa một dãy ký hiệu `s₁s₂...sₙ`, ta nối các từ mã theo thứ tự:

\[
c(s_1)c(s_2)\cdots c(s_n).
\]

Ví dụ, thông điệp `CAB` được mã hóa thành:

\[
c(C)c(A)c(B)=10\,00\,01=100001.
\]

Người nhận cần biết quy tắc chia chuỗi `100001` thành các từ mã để khôi phục đúng `CAB`.

## 2. Mã độ dài cố định

Mã có độ dài cố định là mã trong đó mọi ký hiệu nguồn được biểu diễn bằng từ mã có cùng số bit `r`:

\[
\ell(s)=r\quad\text{với mọi }s\in S.
\]

Nếu bảng nguồn có q ký hiệu, số chuỗi bit độ dài r là `2ʳ`. Vì vậy, để gán một từ mã riêng cho mỗi ký hiệu, cần:

\[
2^r\ge q.
\]

Độ dài nguyên nhỏ nhất thỏa điều kiện là:

\[
\boxed{r=\lceil\log_2q\rceil.}
\]

### Ví dụ

Nếu nguồn có 5 ký hiệu, 2 bit chỉ tạo được 4 từ mã (`00`, `01`, `10`, `11`), nên không đủ. Cần ít nhất 3 bit vì `2³=8`.

Với mã độ dài cố định, người nhận chỉ cần biết r rồi chia luồng bit thành từng khối r bit. Ví dụ, nếu r=3:

```text
Luồng bit:  010 111 001 000
Chia khối:  010 | 111 | 001 | 000
```

Nếu mọi khối đều tương ứng với một ký hiệu nguồn hợp lệ, quá trình giải mã là trực tiếp. Một khối không được gán cho ký hiệu nào có thể báo hiệu dữ liệu lỗi hoặc mã không hợp lệ.

### Ưu điểm và giới hạn

- Dễ mã hóa, giải mã và xác định ranh giới từ mã.
- Không cần quan sát các bit tiếp theo để biết một từ mã đã kết thúc.
- Độ dài không tận dụng được sự khác nhau về tần suất xuất hiện của các ký hiệu.
- Nếu q không phải lũy thừa của 2, một số chuỗi bit có độ dài r không được sử dụng.

## 3. Mã độ dài biến đổi

Trong mã độ dài biến đổi, các ký hiệu có thể được gán từ mã với độ dài khác nhau. Cách thiết kế thường gặp là dùng từ ngắn cho ký hiệu xuất hiện thường xuyên và từ dài cho ký hiệu hiếm.

Ví dụ:

| Ký hiệu | Từ mã | Độ dài |
|---|---|---:|
| A | `0` | 1 |
| B | `10` | 2 |
| C | `110` | 3 |
| D | `111` | 3 |

Nếu xác suất các ký hiệu là:

\[
P(A)=\frac12,\quad P(B)=\frac14,
\quad P(C)=\frac18,\quad P(D)=\frac18,
\]

thì độ dài trung bình của mã là:

\[
\begin{aligned}
L&=\sum_{s\in S}P(s)\ell(s)\\
&=\frac12\cdot1+\frac14\cdot2
+\frac18\cdot3+\frac18\cdot3\\
&=\frac74=1,75\text{ bit/ký hiệu}.
\end{aligned}
\]

Mã này dùng trung bình 1,75 bit cho mỗi ký hiệu, trong khi mã cố định cho bốn ký hiệu cần 2 bit mỗi ký hiệu. Kết quả có ý nghĩa vì ký hiệu A thường xuất hiện hơn các ký hiệu khác.

Tuy nhiên, mã biến đổi cần một quy tắc phân chia luồng bit rõ ràng. Nếu không, người nhận có thể không biết một từ mã kết thúc ở đâu.

## 4. Tính giải mã duy nhất

Một mã được gọi là **giải mã duy nhất** (uniquely decodable, UD) nếu mọi chuỗi hữu hạn các ký hiệu nguồn tạo ra một chuỗi bit khác nhau. Nói cách khác, không có hai dãy ký hiệu nguồn khác nhau nào có cùng chuỗi bit sau khi mã hóa.

Với mã `c`, điều kiện là phép mở rộng mã hóa lên các dãy ký hiệu phải là đơn ánh:

\[
c(s_1)c(s_2)\cdots c(s_m)
=c(t_1)c(t_2)\cdots c(t_n)
\]

chỉ khi hai dãy nguồn `s₁...sₘ` và `t₁...tₙ` giống nhau.

Điều này không chỉ yêu cầu các từ mã riêng lẻ khác nhau. Các cách ghép nhiều từ mã cũng phải không nhập nhằng.

### Ví dụ mã không giải mã duy nhất

Xét mã có ba từ mã:

\[
C=\{0,01,10\}.
\]

Chuỗi bit `010` có hai cách phân tích:

\[
010=0\mid10,
\]

và:

\[
010=01\mid0.
\]

Hai cách phân tích tương ứng với hai dãy ký hiệu nguồn khác nhau. Vì vậy mã này không giải mã duy nhất.

Khi một mã không UD, người nhận không thể xác định chắc chắn thông điệp nguồn chỉ từ luồng bit, ngay cả khi không có lỗi truyền dữ liệu.

### Ví dụ mã giải mã duy nhất

Xét:

\[
C=\{0,10,11\}.
\]

Mọi từ mã bắt đầu bằng 0 hoặc 1. Nếu bit đầu là 0, từ mã phải kết thúc ngay tại đó vì không có từ mã nào bắt đầu bằng `00` hoặc `01`. Nếu bit đầu là 1, cần đọc thêm một bit để xác định `10` hay `11`. Sau khi nhận diện từ mã đầu tiên, ta lặp lại trên phần còn lại.

Quy tắc này xác định duy nhất từng ranh giới, nên mã UD. Đây cũng là một mã tiền tố.

## 5. Mã tiền tố

Một từ mã u là **tiền tố** của từ mã v nếu v bắt đầu bằng toàn bộ chuỗi u. Ví dụ, `10` là tiền tố của `1011`; `1` là tiền tố của `10`.

Một mã được gọi là **mã tiền tố** (prefix code) nếu không có từ mã nào là tiền tố thực sự của một từ mã khác trong cùng mã.

Ví dụ `C={0,10,11}` là mã tiền tố:

- `0` không là tiền tố của `10` hay `11` vì hai chuỗi đó bắt đầu bằng 1.
- `10` và `11` có cùng độ dài nên không là tiền tố thực sự của nhau.

Ngược lại, trong mã `{0,01,10}`, từ `0` là tiền tố của `01`, nên mã không tiền tố.

### Vì sao mã tiền tố giải mã duy nhất?

Giả sử có hai cách phân tích cùng một chuỗi bit thành các từ mã. Xét từ mã đầu tiên của hai cách phân tích.

- Nếu hai từ mã đầu tiên khác nhau, một từ mã phải là tiền tố của từ mã kia vì cả hai đều là phần đầu của cùng chuỗi bit.
- Điều đó trái với tính chất tiền tố.
- Vì vậy hai từ mã đầu tiên phải giống nhau.

Xóa từ mã đầu tiên giống nhau khỏi hai cách phân tích và lặp lại lập luận trên phần chuỗi còn lại. Cuối cùng, hai cách phân tích phải có cùng số từ mã và từng từ mã tương ứng bằng nhau.

Do đó:

\[
\boxed{\text{Mọi mã tiền tố đều giải mã duy nhất.}}
\]

Chiều ngược lại không đúng: có những mã UD nhưng không phải mã tiền tố. Vì thế, mã tiền tố là điều kiện đủ thuận tiện để giải mã duy nhất, không phải điều kiện cần.

### Mã UD nhưng không tiền tố

Xét:

\[
C=\{0,01\}.
\]

Từ mã `0` là tiền tố của `01`, nên mã không tiền tố. Tuy vậy, mã vẫn UD: sau khi đọc bit 0, nếu bit tiếp theo là 1 thì chuỗi phải bắt đầu bằng từ `01`, vì không từ mã nào bắt đầu bằng 1; nếu bit tiếp theo là 0 hoặc đã hết chuỗi thì từ đầu tiên là `0`. Quy tắc này xác định duy nhất cách phân tích.

Ví dụ này cho thấy không nên đồng nhất hai khái niệm UD và tiền tố.

## 6. Giải mã tức thời và cây mã

Mã tiền tố còn có tính chất **giải mã tức thời** (instantaneous): ngay khi đọc đến cuối một từ mã, người nhận biết chắc ký hiệu tương ứng và không cần nhìn các bit tiếp theo.

Một cách biểu diễn mã tiền tố là cây nhị phân:

- Mỗi cạnh đi xuống trái mang bit 0.
- Mỗi cạnh đi xuống phải mang bit 1.
- Mỗi từ mã tương ứng với đường đi từ gốc đến một nút.
- Các nút lá chứa ký hiệu nguồn.

Ví dụ mã `A→0`, `B→10`, `C→110`, `D→111` có cây:

```text
                 (gốc)
                /     \
              0         1
             [A]       / \
                     0     1
                    [B]   / \
                         0   1
                        [C] [D]
```

Không có nút lá nào nằm trên đường đi tới một nút lá khác. Điều đó chính là tính chất tiền tố: một từ mã không thể là phần đầu của từ mã khác.

### Thuật toán giải mã bằng cây

```text
decodePrefixCode(bitstream, root):
    node = root
    output = []

    for bit in bitstream:
        if bit == 0:
            node = node.left
        else:
            node = node.right

        if node does not exist:
            báo chuỗi bit không hợp lệ

        if node is a leaf:
            thêm ký hiệu tại node vào output
            node = root

    if node != root:
        báo luồng bit kết thúc giữa một từ mã

    return output
```

Thuật toán bắt đầu từ gốc, đi theo từng bit. Khi tới lá, nó phát ra ký hiệu và quay lại gốc để giải mã từ tiếp theo. Nếu luồng bit kết thúc khi chưa quay lại gốc, phần cuối chưa tạo thành một từ mã hoàn chỉnh.

## 7. Bất đẳng thức Kraft cho mã nhị phân

Độ dài từ mã không thể được chọn tùy ý. Với một mã tiền tố nhị phân có các độ dài:

\[
\ell_1,\ell_2,\ldots,\ell_q,
\]

ta có **bất đẳng thức Kraft**:

\[
\boxed{\sum_{i=1}^{q}2^{-\ell_i}\le1.}
\]

Điều kiện này là cần thiết cho mọi mã tiền tố nhị phân. Định lý Kraft còn nói chiều ngược lại: nếu một dãy độ dài nguyên dương thỏa bất đẳng thức trên, thì tồn tại ít nhất một mã tiền tố nhị phân có đúng các độ dài đó.

### Trực giác từ cây nhị phân

Một từ mã độ dài `ℓ` tương ứng với một nút ở độ sâu ℓ trong cây nhị phân. Nút đó chiếm một phần `2⁻ℓ` trong không gian các đường đi đủ dài.

Nếu mã tiền tố, không có từ mã nào là tiền tố của từ mã khác, nên các vùng đường đi tương ứng với các từ mã không chồng lấp. Tổng phần không gian được chiếm không thể vượt quá 1:

\[
\sum_i2^{-\ell_i}\le1.
\]

### Ví dụ kiểm tra

Với các độ dài `1,2,2`:

\[
2^{-1}+2^{-2}+2^{-2}
=\frac12+\frac14+\frac14=1.
\]

Ta có thể xây dựng mã tiền tố `{0,10,11}`.

Với các độ dài `1,1,2`:

\[
2^{-1}+2^{-1}+2^{-2}=1,25>1.
\]

Không tồn tại mã tiền tố nhị phân có cả ba độ dài này.

### Không dùng Kraft để kết luận một bộ từ mã cụ thể là UD

Bất đẳng thức Kraft nói về khả năng tồn tại mã tiền tố với một bộ độ dài, và là điều kiện cần đối với độ dài của mã UD theo định lý McMillan. Nó không khẳng định mọi cách gán chuỗi bit có các độ dài đó đều là UD.

Chẳng hạn, mã `{0,01,10}` có độ dài `1,2,2`, tổng Kraft bằng 1 nhưng mã không UD vì chuỗi `010` có hai cách phân tích. Cùng bộ độ dài đó, mã `{0,10,11}` lại là mã tiền tố và UD.

## 8. Độ dài trung bình và hiệu quả mã

Nếu ký hiệu nguồn s có xác suất `p(s)` và từ mã có độ dài `ℓ(s)`, độ dài trung bình trên mỗi ký hiệu nguồn là:

\[
\boxed{L=\sum_{s\in S}p(s)\ell(s).}
\]

Trong đó:

\[
p(s)\ge0,\qquad \sum_{s\in S}p(s)=1.
\]

Đơn vị của L là bit trên mỗi ký hiệu nguồn. Với thông điệp dài N ký hiệu, số bit kỳ vọng xấp xỉ `NL` nếu các ký hiệu được sinh theo phân phối đã cho.

### Ví dụ so sánh mã cố định và biến đổi

Nguồn có bốn ký hiệu với phân phối:

\[
p(A)=0,7,\quad p(B)=0,1,\quad
p(C)=0,1,\quad p(D)=0,1.
\]

Mã cố định 2 bit cho mọi ký hiệu có:

\[
L_{fixed}=2\text{ bit/ký hiệu}.
\]

Mã tiền tố `A→0`, `B→10`, `C→110`, `D→111` có:

\[
\begin{aligned}
L_{variable}
&=0,7\cdot1+0,1\cdot2
+0,1\cdot3+0,1\cdot3\\
&=1,5\text{ bit/ký hiệu}.
\end{aligned}
\]

Theo phân phối giả định, mã biến đổi giảm độ dài trung bình từ 2 xuống 1,5 bit mỗi ký hiệu. Nếu phân phối nguồn thay đổi, hiệu quả trung bình cũng có thể thay đổi.

## 9. Điều kiện độ dài cố định và bất đẳng thức Kraft

Với q ký hiệu nguồn, mã cố định độ dài r có q từ mã khác nhau. Điều kiện là:

\[
q\le2^r.
\]

Đây cũng phù hợp với bất đẳng thức Kraft: nếu tất cả q từ mã có độ dài r thì:

\[
q\cdot2^{-r}\le1.
\]

Suy ra `q≤2ʳ`. Do đó:

\[
r\ge\lceil\log_2q\rceil.
\]

Với mã biến đổi, các độ dài khác nhau có thể thỏa Kraft dù một số từ mã ngắn hơn `ceil(log₂q)`. Đổi lại, cần phân phối ký hiệu và một cấu trúc giải mã phù hợp.

## 10. Kiểm tra tính giải mã duy nhất bằng cách phân tích

Với một mã nhỏ, có thể kiểm tra tính UD bằng cách tìm chuỗi bit có hai cách phân tích. Nếu tìm được một chuỗi như vậy, mã chắc chắn không UD.

Ví dụ với:

\[
C=\{0,01,10\},
\]

ta có:

```text
010
├── 0 | 10
└── 01 | 0
```

Hai cách phân tích khác nhau chứng minh mã không UD.

Nếu không tìm thấy nhập nhằng trong một số chuỗi ngắn, điều đó chưa đủ để chứng minh mã UD nói chung. Với mã lớn hơn hoặc mã không tiền tố, cần một phương pháp kiểm tra có tính hệ thống. Một phương pháp lý thuyết là thuật toán Sardinas–Patterson, dựa trên các hậu tố còn lại khi một từ mã là tiền tố của từ mã khác.

### Ý tưởng của Sardinas–Patterson

Giả sử C là tập từ mã. Bắt đầu với tập `S₁` gồm các hậu tố khác rỗng còn lại khi một từ mã là tiền tố thực sự của từ mã khác. Sau đó lặp việc so sánh các hậu tố với các từ mã:

- Nếu một hậu tố bằng một từ mã, ta phát hiện được nhập nhằng và mã không UD.
- Nếu một từ mã là tiền tố của hậu tố, thêm phần còn lại của hậu tố vào tập kế tiếp.
- Nếu hậu tố là tiền tố thực sự của một từ mã, thêm phần còn lại của từ mã vào tập kế tiếp.
- Nếu các tập hậu tố trở nên rỗng mà không phát hiện trường hợp nhập nhằng, mã là UD.
- Vì tập từ mã hữu hạn và chỉ có hữu hạn hậu tố của các từ mã, quá trình có thể được kiểm tra bằng một số hữu hạn trạng thái.

Ở mức nhập môn, điều quan trọng là hiểu mục tiêu: theo dõi phần bit còn dư giữa hai cách phân tích tiềm năng, thay vì chỉ thử một vài thông điệp tùy ý.

## 11. Những lỗi thường gặp

- **Nhầm từ mã với thông điệp:** từ mã biểu diễn một ký hiệu nguồn; thông điệp là chuỗi nhiều ký hiệu và được mã hóa bằng cách nối từ mã.
- **Cho rằng các từ mã khác nhau thì mã UD:** các từ mã riêng lẻ khác nhau vẫn có thể ghép thành một chuỗi nhập nhằng.
- **Cho rằng mã độ dài biến đổi luôn không giải mã được:** mã biến đổi vẫn có thể UD, đặc biệt nếu là mã tiền tố.
- **Cho rằng mọi mã UD đều là mã tiền tố:** mã tiền tố là điều kiện đủ, không phải điều kiện cần.
- **Nhầm mã tiền tố với tiền tố của một chuỗi thông điệp:** điều kiện tiền tố áp dụng giữa các từ mã trong cùng mã.
- **Quên kiểm tra ranh giới cuối:** luồng bit có thể kết thúc giữa một từ mã, báo hiệu dữ liệu chưa đầy đủ hoặc lỗi.
- **Dùng `ceil(log₂q)` làm độ dài tối ưu cho mọi mã:** đây là độ dài cố định tối thiểu; mã biến đổi có thể có độ dài trung bình nhỏ hơn.
- **Dùng bất đẳng thức Kraft như phép kiểm tra UD cho một tập từ mã cụ thể:** Kraft ràng buộc độ dài và khả năng tồn tại mã tiền tố; không chứng minh bộ từ mã đã cho là UD.
- **Bỏ qua phân phối nguồn khi so sánh hiệu quả:** độ dài trung bình phụ thuộc xác suất xuất hiện của ký hiệu.
- **Coi bit dư ở cuối là luôn hợp lệ:** cần quy định cách đệm hoặc xác định độ dài thông điệp để phân biệt dữ liệu hoàn chỉnh với dữ liệu bị cắt.
- **Dùng mã tiền tố nhưng không có bảng mã thống nhất:** bên gửi và bên nhận phải dùng cùng ánh xạ ký hiệu–từ mã.

## 12. Quy trình thiết kế và kiểm tra mã nhị phân

Khi thiết kế mã cho một bảng ký hiệu nguồn, hãy làm theo các bước:

1. **Xác định bảng nguồn:** liệt kê các ký hiệu cần biểu diễn và xác định chúng có phân biệt hay không.
2. **Xác định phân phối:** nếu tối ưu độ dài trung bình, ước lượng hoặc quy định xác suất của từng ký hiệu.
3. **Chọn loại mã:** mã cố định hay biến đổi; xác định yêu cầu giải mã tức thời hay chỉ UD.
4. **Gán từ mã:** bảo đảm mỗi ký hiệu có một từ mã riêng, không dùng từ mã rỗng.
5. **Kiểm tra tính giải mã:** thử phân tích chuỗi, kiểm tra tiền tố hoặc dùng phương pháp UD phù hợp.
6. **Kiểm tra độ dài:** tính các `ℓᵢ` và tổng Kraft `Σ2⁻ˡⁱ`.
7. **Tính hiệu quả:** nếu biết phân phối nguồn, tính `L=Σpᵢℓᵢ`.
8. **Kiểm tra luồng bit:** xác định cách xử lý phần cuối, lỗi truyền và ranh giới thông điệp.
9. **Kiểm tra hai phía:** bảo đảm bộ mã hóa và giải mã sử dụng cùng bảng mã và cùng quy ước.

| Câu hỏi | Điều cần kiểm tra |
|---|---|
| Có đủ từ mã cho q ký hiệu không? | Với mã cố định độ dài r: `q≤2ʳ` |
| Mã có giải mã duy nhất không? | Không có hai dãy ký hiệu khác nhau cho cùng chuỗi bit |
| Có giải mã tức thời không? | Mã tiền tố: không từ mã nào là tiền tố của từ khác |
| Bộ độ dài có thể tạo mã tiền tố không? | `Σ2⁻ˡⁱ≤1` |
| Mã có tiết kiệm trung bình không? | Tính `L=Σpᵢℓᵢ` và so với phương án khác |

## 13. Bài tập tự kiểm tra

**Bài 1 – Độ dài cố định.** Một bảng nguồn có 9 ký hiệu. Cần ít nhất bao nhiêu bit cho mỗi ký hiệu nếu dùng mã cố định? Giải thích bằng số chuỗi bit có thể tạo ra.

**Bài 2 – Mã hóa thông điệp.** Cho `A→00`, `B→01`, `C→10`, `D→11`. Mã hóa thông điệp `CADB` và giải thích cách chia luồng bit để giải mã.

**Bài 3 – Mã biến đổi.** Với mã `A→0`, `B→10`, `C→110`, `D→111`, giải mã chuỗi `01101110`.

**Bài 4 – Nhập nhằng.** Với mã `{0,01,10}`, tìm một chuỗi bit có hai cách phân tích và kết luận về tính UD.

**Bài 5 – Tiền tố.** Kiểm tra mã `{0,10,110,111}` có phải mã tiền tố không. Dùng tính chất tiền tố để giải thích vì sao mã UD.

**Bài 6 – UD nhưng không tiền tố.** Xét mã `{0,01}`. Giải thích vì sao mã không tiền tố nhưng vẫn giải mã duy nhất.

**Bài 7 – Kraft.** Kiểm tra các bộ độ dài `(1,2,2)`, `(1,1,2)` và `(2,2,2,2)` có thể là độ dài của một mã tiền tố nhị phân hay không. Với mỗi bộ, tính tổng Kraft và nêu kết luận.

**Bài 8 – Độ dài trung bình.** Một nguồn có bốn ký hiệu với xác suất `0,5; 0,25; 0,125; 0,125`. Dùng mã độ dài `1;2;3;3` để tính độ dài trung bình. So sánh với mã cố định 2 bit.

**Bài 9 – Cây mã.** Vẽ cây nhị phân cho mã `A→00`, `B→01`, `C→10`, `D→11`. Chỉ ra các nút lá và giải thích vì sao đây là mã tiền tố.

**Bài tập tổng hợp:** Một bộ mã hóa cần biểu diễn 6 loại sự kiện. Xác suất lần lượt là `0,4; 0,25; 0,15; 0,1; 0,06; 0,04`. Hãy (a) xác định độ dài cố định tối thiểu; (b) đề xuất một bộ độ dài biến đổi thỏa bất đẳng thức Kraft; (c) dựng một mã tiền tố có các độ dài đó hoặc mô tả cách dựng trên cây; (d) tính độ dài trung bình; (e) giải thích vì sao chỉ biết tổng Kraft không đủ để khẳng định một tập từ mã cụ thể là UD; (f) nêu cách phát hiện nếu một chuỗi bit có hai cách giải mã.

Mã nhị phân gán một chuỗi bit cho mỗi ký hiệu nguồn; độ dài từ mã quyết định số bit dùng cho ký hiệu đó. Mã cố định dễ chia khối, còn mã biến đổi có thể giảm độ dài trung bình nhưng cần quy tắc phân chia rõ ràng. Tính giải mã duy nhất bảo đảm thông điệp có thể khôi phục, mã tiền tố cung cấp cách giải mã tức thời, và bất đẳng thức Kraft ràng buộc những bộ độ dài có thể dùng để xây dựng mã tiền tố.
