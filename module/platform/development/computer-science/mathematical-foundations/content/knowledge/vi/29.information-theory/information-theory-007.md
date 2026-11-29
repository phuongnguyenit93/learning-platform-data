# Mã nhị phân, độ dài từ mã và tính giải mã duy nhất

Một chuỗi bit chỉ mang ý nghĩa khi người nhận biết cách chia nó thành những phần tương ứng với dữ liệu gốc. Nếu `A` được mã hóa thành `0`, `B` thành `01` và `C` thành `10`, thì chuỗi `010` có thể được đọc là `AC` hoặc `BA`. Mỗi ký hiệu có một từ mã riêng, nhưng toàn bộ thông điệp vẫn có thể nhập nhằng.

Bài học này xây dựng mô hình toán học của mã nhị phân, giải thích vai trò của độ dài từ mã và phân biệt ba yêu cầu: các từ mã khác nhau, toàn bộ thông điệp giải mã duy nhất, và khả năng nhận ra ngay điểm kết thúc mỗi từ mã. Bất đẳng thức Kraft–McMillan nối các yêu cầu đó với độ dài; entropy nối độ dài với giới hạn nén không mất dữ liệu.

## 1. Từ ký hiệu nguồn đến chuỗi bit

Xét bảng chữ cái nguồn hữu hạn, không rỗng:

\[
\mathcal A=\{a_1,a_2,\ldots,a_s\}.
\]

Một mã nhị phân gán cho mỗi ký hiệu một chuỗi bit hữu hạn:

\[
c:\mathcal A\longrightarrow\{0,1\}^{+}.
\]

Ký hiệu \(\{0,1\}^{+}\) là tập các chuỗi bit có độ dài ít nhất một. Từ mã của \(a_i\) là \(c(a_i)\), độ dài của nó là:

\[
\ell_i=|c(a_i)|.
\]

Ví dụ:

| Ký hiệu | Từ mã | Độ dài |
|---|---|---:|
| A | `0` | 1 |
| B | `10` | 2 |
| C | `110` | 3 |
| D | `111` | 3 |

Với thông điệp nguồn \(a_{i_1}a_{i_2}\cdots a_{i_m}\), bộ mã hóa nối các từ mã:

\[
c^*(a_{i_1}\cdots a_{i_m})
=c(a_{i_1})\cdots c(a_{i_m}).
\]

Chẳng hạn `ABDC` trở thành:

```text
A | B  | D   | C
0 | 10 | 111 | 110

Chuỗi truyền đi: 010111110
```

Các dấu `|` chỉ phục vụ giải thích; chúng không tự tồn tại trong chuỗi bit truyền đi. Một thiết kế mã phải cho phép khôi phục ranh giới từ mã bằng quy tắc đã thống nhất, hoặc tính thêm thông tin phân khung được gửi kèm.

Ở đây, thông điệp nguồn có thể là bất kỳ dãy hữu hạn nào. Độ dài thông điệp không được mặc nhiên biết trước. Nếu hệ thống giới hạn độ dài hoặc cung cấp dấu phân cách, mô hình giải mã phải nêu riêng những điều kiện đó.

## 2. Vì sao không dùng từ mã rỗng trong mô hình này?

Chuỗi rỗng được ký hiệu \(\varepsilon\), có độ dài bằng 0. Nếu một ký hiệu được gán từ mã rỗng, việc thêm ký hiệu đó vào thông điệp không tạo thêm bit. Hai thông điệp khác nhau có thể có cùng bản mã.

Chẳng hạn \(c(A)=\varepsilon\), \(c(B)=0\), thì `B`, `AB` và `AAB` đều cho chuỗi `0`. Vì vậy, với thông điệp có số ký hiệu bất kỳ, từ mã rỗng không phù hợp với yêu cầu giải mã duy nhất.

Một nguồn chỉ có một ký hiệu là trường hợp cần nói rõ quy ước. Nếu người nhận biết trước số ký hiệu, thông tin về giá trị ký hiệu không cần bit; tuy nhiên số lượng hoặc ranh giới thông điệp vẫn phải được xác định. Trong mô hình từ mã không rỗng đang dùng, ký hiệu duy nhất vẫn nhận từ mã dài ít nhất một bit.

## 3. Ba mức yêu cầu khác nhau

### 3.1. Mã phân biệt trên từng ký hiệu

Điều kiện đầu tiên là:

\[
a_i\ne a_j\Rightarrow c(a_i)\ne c(a_j).
\]

Nói cách khác, \(c\) là một hàm đơn ánh. Nếu hai ký hiệu cùng mang từ mã `01`, ngay cả thông điệp một ký hiệu cũng không giải mã được duy nhất.

Tuy nhiên, đơn ánh của \(c\) chưa đủ để \(c^*\) đơn ánh. Việc nối chuỗi có thể tạo ra những cách phân đoạn khác nhau.

### 3.2. Mã giải mã duy nhất

Một mã là **giải mã duy nhất**, hay uniquely decodable, nếu:

\[
c^*(u)=c^*(v)\Rightarrow u=v
\]

với mọi thông điệp nguồn hữu hạn \(u,v\).

Điều kiện áp dụng cho cả những thông điệp có số ký hiệu khác nhau. Nó đảm bảo chuỗi bit hoàn chỉnh tương ứng với nhiều nhất một thông điệp nguồn.

Ví dụ bộ mã:

```text
A → 0
B → 01
C → 10
```

không giải mã duy nhất vì:

```text
AC → 0 | 10 → 010
BA → 01 | 0 → 010
```

### 3.3. Mã tiền tố

Một chuỗi \(x\) là tiền tố của \(y\) nếu tồn tại chuỗi \(z\) sao cho \(y=xz\). Nếu \(z\ne\varepsilon\), đó là tiền tố thực sự.

Một mã là **mã tiền tố**, hay prefix-free code, nếu không có từ mã nào là tiền tố thực sự của từ mã khác; đồng thời các ký hiệu phải nhận các từ mã khác nhau.

Bộ \(\{0,10,110,111\}\) là mã tiền tố. Bộ \(\{0,01\}\) không phải mã tiền tố vì `0` đứng đầu `01`.

Với mã tiền tố, ngay khi đã đọc đủ một từ mã hợp lệ, bộ giải mã có thể xuất ký hiệu mà không phải chờ bit tiếp theo. Vì thế nó còn được gọi là mã tức thời trong mô hình đọc từ trái sang phải.

## 4. Quan hệ giữa các lớp mã

Các điều kiện có thứ tự mạnh dần:

\[
\text{mã tiền tố}
\Longrightarrow
\text{mã giải mã duy nhất}
\Longrightarrow
\text{mã phân biệt}.
\]

Hai chiều đảo đều không đúng nói chung.

| Bộ từ mã | Phân biệt | Giải mã duy nhất | Tiền tố |
|---|---|---|---|
| `0`, `10`, `11` | Có | Có | Có |
| `0`, `01` | Có | Có | Không |
| `0`, `01`, `10` | Có | Không | Không |
| Hai ký hiệu cùng nhận `0` | Không | Không | Không |

Để thấy mã tiền tố giải mã duy nhất, xét hai cách phân đoạn cùng một chuỗi bit. Hai từ mã đầu tiên đều bắt đầu tại bit thứ nhất. Từ ngắn hơn phải là tiền tố của từ dài hơn. Tính tiền tố buộc chúng bằng nhau. Bỏ từ đầu rồi lặp lại lập luận, ta thu được cùng toàn bộ dãy ký hiệu.

Đây là một chứng minh bằng cấu trúc: tính chất cục bộ của từng cặp từ mã kiểm soát tính duy nhất của toàn bộ phép nối.

## 5. Một mã không tiền tố vẫn giải mã duy nhất

Xét:

```text
A → 0
B → 01
```

Khi gặp `0`, bộ giải mã chưa thể xuất ngay `A`, vì bit tiếp theo có thể là `1`, tạo thành từ mã của `B`. Tuy vậy, sau khi biết bit kế tiếp hoặc biết thông điệp đã kết thúc, lựa chọn là duy nhất:

- Nếu `0` được theo sau bởi `1`, hai bit đó phải là `01`, tức `B`.
- Nếu `0` được theo sau bởi `0`, từ mã đầu tiên phải là `0`, tức `A`.
- Nếu `0` ở cuối thông điệp, nó cũng là `A`.

Không từ mã nào bắt đầu bằng `1`, nên một bit `1` đứng riêng không thể mở đầu ký hiệu tiếp theo. Quy tắc này chứng minh mã giải mã duy nhất trên các chuỗi hoàn chỉnh hợp lệ.

Ví dụ:

```text
00101 → 0 | 01 | 01 → ABB
```

Điểm khác biệt nằm ở độ trễ: mã tiền tố nhận ra kết thúc từ mã ngay khi đọc xong từ đó; bộ mã trên có thể cần nhìn thêm một bit hoặc nhận thông báo kết thúc thông điệp. Giải mã duy nhất không tự đảm bảo mọi yêu cầu về độ trễ của một luồng đang chạy.

## 6. Mã độ dài cố định và mã độ dài biến đổi

Với mã độ dài cố định, mọi từ mã có cùng độ dài \(L\). Có đúng \(2^L\) chuỗi bit dài \(L\), nên để mã hóa \(s\) ký hiệu phân biệt cần:

\[
s\le 2^L.
\]

Nếu \(s\ge2\), độ dài nhỏ nhất là:

\[
L=\lceil\log_2 s\rceil.
\]

Mọi bộ từ mã phân biệt có cùng độ dài đều là mã tiền tố. Bộ giải mã chỉ việc chia luồng thành các khối \(L\) bit, với điều kiện biết điểm bắt đầu khối.

Mã độ dài biến đổi cho phép ký hiệu thường gặp nhận từ mã ngắn hơn. Ví dụ bốn ký hiệu có thể dùng độ dài \(1,2,3,3\), thay vì tất cả đều dài 2. Điều đó có lợi nếu ký hiệu dài 1 bit xuất hiện đủ thường xuyên.

Nhưng không thể gán tùy ý tất cả các ký hiệu từ mã rất ngắn. Một từ mã ngắn chiếm một nhánh lớn trong cây nhị phân, làm giảm chỗ cho những từ mã khác. Bất đẳng thức Kraft diễn đạt chính xác sự đánh đổi này.

## 7. Biểu diễn mã tiền tố bằng cây nhị phân

Trong cây nhị phân, cạnh trái mang nhãn `0`, cạnh phải mang nhãn `1`. Đường từ gốc đến một nút tạo ra chuỗi bit tương ứng. Độ sâu của nút chính là độ dài chuỗi.

Với bộ mã \(\{0,10,110,111\}\):

```text
Gốc
├─ 0 : A
└─ 1
   ├─ 0 : B        đường đi 10
   └─ 1
      ├─ 0 : C     đường đi 110
      └─ 1 : D     đường đi 111
```

Các nút chứa ký hiệu đều là lá của cây mã. Nếu gán một ký hiệu cho nút `1` rồi tiếp tục gán ký hiệu cho `10`, từ mã `1` sẽ là tiền tố của `10`; đó không còn là mã tiền tố.

Một bộ giải mã dùng cây đi theo từng bit. Gặp lá, nó xuất ký hiệu và quay về gốc. Nếu luồng kết thúc tại một nút trong chưa phải lá, từ mã cuối chưa đầy đủ. Nếu luồng đi vào nhánh không tồn tại, dữ liệu không hợp lệ theo bộ mã đang dùng.

Tính tiền tố giúp xác định ranh giới trên một luồng không lỗi. Nó không tự cung cấp khả năng sửa bit sai, phát hiện mọi lỗi hay khôi phục đồng bộ sau khi một bit bị mất.

## 8. Bất đẳng thức Kraft cho mã tiền tố

Nếu một mã tiền tố nhị phân có các độ dài \(\ell_1,\ldots,\ell_s\), thì:

\[
\boxed{\sum_{i=1}^{s}2^{-\ell_i}\le1.}
\]

Đại lượng:

\[
K=\sum_i2^{-\ell_i}
\]

được gọi là tổng Kraft trong bài này.

### Chứng minh bằng số nút ở cùng độ sâu

Đặt \(L=\max_i\ell_i\). Tại độ sâu \(L\), cây nhị phân đầy đủ có \(2^L\) nút. Một từ mã dài \(\ell_i\) là tổ tiên của đúng:

\[
2^{L-\ell_i}
\]

nút ở độ sâu \(L\).

Vì không có từ mã nào là tiền tố của từ mã khác, các tập hậu duệ này không giao nhau. Do đó:

\[
\sum_i2^{L-\ell_i}\le2^L.
\]

Chia hai vế cho \(2^L\) thu được bất đẳng thức Kraft.

Có thể hiểu \(2^{-\ell_i}\) là phần dung lượng cây bị từ mã thứ \(i\) chiếm. Từ mã ngắn hơn chiếm phần lớn hơn: độ dài 1 chiếm một nửa, độ dài 2 chiếm một phần tư, độ dài 3 chiếm một phần tám.

## 9. Chiều tồn tại: độ dài hợp lệ có thể tạo mã tiền tố

Với một danh sách hữu hạn các số nguyên dương \(\ell_1,\ldots,\ell_s\), nếu:

\[
\sum_i2^{-\ell_i}\le1,
\]

thì tồn tại một mã tiền tố nhị phân có đúng các độ dài đó.

Một cách nhìn xây dựng là sắp các độ dài tăng dần rồi chọn các nút còn trống trong cây theo độ sâu tương ứng. Khi chuẩn bị chọn nút ở độ sâu \(\ell\), mỗi từ mã đã chọn dài \(d\le\ell\) loại bỏ \(2^{\ell-d}\) nút tại độ sâu đó. Điều kiện Kraft bảo đảm tổng phần đã dùng cùng phần đang cần không vượt quá số nút có sẵn.

Ví dụ các độ dài \(1,2,3,3\) cho:

\[
K=\frac12+\frac14+\frac18+\frac18=1.
\]

Một cách gán là:

```text
0, 10, 110, 111
```

Với \(2,2,3\):

\[
K=\frac14+\frac14+\frac18=\frac58<1.
\]

Có thể chọn `00`, `01`, `100`; một phần cây còn trống.

Với \(1,1,2\):

\[
K=\frac12+\frac12+\frac14=\frac54>1.
\]

Không tồn tại mã tiền tố có các độ dài này. Hai từ mã dài 1 đã chiếm cả `0` và `1`, nên mọi chuỗi dài 2 đều bắt đầu bằng một từ mã đã có.

## 10. Bất đẳng thức McMillan cho mã giải mã duy nhất

Một kết quả mạnh hơn nói rằng mọi mã nhị phân giải mã duy nhất đều thỏa:

\[
\boxed{\sum_i2^{-\ell_i}\le1.}
\]

Mã không cần là mã tiền tố để bất đẳng thức đúng. Đây là phần McMillan của định lý Kraft–McMillan.

Có thể chứng minh với mã hữu hạn bằng một lập luận đếm. Đặt \(K=\sum_i2^{-\ell_i}\). Với một số nguyên \(m\ge1\), khai triển:

\[
K^m
=\sum_{(i_1,\ldots,i_m)}
 2^{-(\ell_{i_1}+\cdots+\ell_{i_m})}.
\]

Gọi \(A_t\) là số dãy gồm đúng \(m\) ký hiệu có tổng độ dài mã bằng \(t\). Khi gom các hạng theo \(t\):

\[
K^m=\sum_t A_t2^{-t}.
\]

Tính giải mã duy nhất bảo đảm các dãy ký hiệu khác nhau cho các chuỗi bit khác nhau. Vì chỉ có \(2^t\) chuỗi bit dài \(t\):

\[
A_t\le2^t.
\]

Nếu \(\ell_{\min}\) và \(\ell_{\max}\) là độ dài nhỏ nhất và lớn nhất, thì \(t\) nằm từ \(m\ell_{\min}\) đến \(m\ell_{\max}\). Suy ra:

\[
K^m\le m(\ell_{\max}-\ell_{\min})+1.
\]

Lấy căn bậc \(m\), rồi cho \(m\to\infty\), vế phải tiến đến 1, nên \(K\le1\). Nếu \(K>1\), vế trái tăng theo hàm mũ, không thể bị chặn bởi một biểu thức tăng tuyến tính theo \(m\).

Chứng minh này liên kết phép đếm chuỗi, phép nối mã và so sánh tốc độ tăng trưởng — những công cụ quen thuộc của toán rời rạc và phân tích thuật toán.

## 11. Tổng Kraft kiểm tra độ dài, không xác nhận một bộ từ mã cụ thể

Cần phân biệt hai phát biểu:

1. Nếu một mã cụ thể giải mã duy nhất, các độ dài của nó thỏa \(K\le1\).
2. Nếu một danh sách độ dài thỏa \(K\le1\), có thể xây dựng một mã tiền tố với danh sách độ dài ấy.

Không thể suy ra: một bộ từ mã cụ thể có \(K\le1\) thì bộ đó giải mã duy nhất.

Bộ `0`, `01`, `10` có các độ dài \(1,2,2\), nên:

\[
K=\frac12+\frac14+\frac14=1.
\]

Nhưng `010` vẫn có hai phân đoạn `0|10` và `01|0`. Danh sách độ dài hợp lệ; cách gán từ mã bị nhập nhằng.

Cũng với các độ dài \(1,2,2\), bộ `0`, `10`, `11` là mã tiền tố. Vì thế, câu hỏi về khả năng tồn tại của mã và câu hỏi về tính chất của bộ từ mã đã chọn là hai bài toán khác nhau.

Nếu \(K>1\), McMillan loại bỏ khả năng giải mã duy nhất ngay lập tức. Nếu \(K\le1\), cần kiểm tra cấu trúc từ mã hoặc dùng một thuật toán quyết định phù hợp.

## 12. Tìm nhập nhằng bằng phần dư

Khi so sánh hai cách phân đoạn một chuỗi bit, các từ mã đầu tiên phải trùng phần đầu. Nếu chúng khác nhau, từ ngắn hơn là tiền tố của từ dài hơn. Phần bit còn lại sau khi bỏ tiền tố là một **phần dư**.

Với bộ `0`, `01`, `10`, so sánh `0` với `01` tạo phần dư `1`:

```text
01 = 0 · 1
```

Phần dư `1` là tiền tố của từ mã `10`, nên so sánh tiếp tạo phần dư `0`:

```text
10 = 1 · 0
```

Đến đây, phần dư `0` trùng một từ mã. Hai phía có thể cân bằng hoàn toàn, tương ứng với nhập nhằng `0|10 = 01|0`.

Ý tưởng quan trọng là không cần liệt kê mọi thông điệp nguồn. Ta chỉ theo dõi phần dư giữa hai cách phân đoạn đang cạnh tranh.

## 13. Thuật toán Sardinas–Patterson

Giả sử mỗi ký hiệu nhận một từ mã khác nhau, không rỗng; gọi tập từ mã là \(C\).

Với hai tập chuỗi \(A,B\), định nghĩa phép lấy phần dư:

\[
A^{-1}B
=\{u:\text{ tồn tại }a\in A,b\in B\text{ sao cho }au=b\}.
\]

Đây là phép bỏ một tiền tố thuộc \(A\) khỏi một chuỗi thuộc \(B\), khi có thể thực hiện.

Khởi tạo:

\[
U_1=(C^{-1}C)\setminus\{\varepsilon\}.
\]

Sau đó lặp:

\[
U_{n+1}=C^{-1}U_n\;\cup\;U_n^{-1}C.
\]

Quy tắc kết luận:

- Nếu có \(U_n\) chứa \(\varepsilon\), mã không giải mã duy nhất.
- Nếu xuất hiện tập rỗng, mã giải mã duy nhất.
- Nếu một tập phần dư lặp lại trước khi gặp \(\varepsilon\), mã giải mã duy nhất.

Trường hợp lặp lại cho phép dừng vì phép chuyển từ \(U_n\) sang \(U_{n+1}\) là xác định. Một khi quay về cùng tập trạng thái, tương lai sẽ lặp lại; không có phần dư mới dẫn đến \(\varepsilon\).

Với bộ mã hữu hạn, mọi phần dư khác rỗng sinh ra đều là một hậu tố thực sự của một từ mã. Chỉ có hữu hạn hậu tố như vậy, nên chỉ có hữu hạn tập phần dư; thuật toán luôn dừng theo một trong các quy tắc trên.

### Ví dụ giải mã duy nhất

Với \(C=\{0,01\}\):

\[
U_1=\{1\},\qquad U_2=\varnothing.
\]

`1` không là tiền tố của từ mã nào, và không từ mã nào là tiền tố của `1`. Kết luận: mã giải mã duy nhất, dù không tiền tố.

### Ví dụ không giải mã duy nhất

Với \(C=\{0,01,10\}\):

\[
U_1=\{1\},\qquad U_2=\{0\}.
\]

Từ `0` ở \(U_2\) và từ mã `0`, bước tiếp theo sinh \(\varepsilon\). Kết luận: mã không giải mã duy nhất.

Nếu bộ mã là mã tiền tố, ngay từ đầu \(U_1=\varnothing\); trường hợp này được nhận ra trực tiếp.

## 14. Mã minh họa việc kiểm tra giải mã duy nhất

Hàm Python sau nhận danh sách từ mã cho các ký hiệu. Nó kiểm tra điều kiện đầu vào trước khi dùng các tập phần dư:

```python
from collections.abc import Sequence


def is_uniquely_decodable(words: Sequence[str]) -> bool:
    if not words:
        raise ValueError("Can it nhat mot tu ma")
    if any(not word or set(word) - {"0", "1"} for word in words):
        raise ValueError("Tu ma phai la chuoi nhi phan khong rong")
    if len(set(words)) != len(words):
        # Hai ky hieu khac nhau cung nhan mot tu ma.
        return False

    code = set(words)
    residuals = {
        right[len(left):]
        for left in code
        for right in code
        if left != right and right.startswith(left)
    }
    seen: set[frozenset[str]] = set()

    while residuals:
        if "" in residuals:
            return False

        state = frozenset(residuals)
        if state in seen:
            return True
        seen.add(state)

        next_residuals = set()
        for suffix in residuals:
            for word in code:
                if suffix.startswith(word):
                    next_residuals.add(suffix[len(word):])
                if word.startswith(suffix):
                    next_residuals.add(word[len(suffix):])
        residuals = next_residuals

    return True


print(is_uniquely_decodable(["0", "10", "11"]))  # True
print(is_uniquely_decodable(["0", "01"]))        # True
print(is_uniquely_decodable(["0", "01", "10"]))  # False
```

Việc lưu `frozenset` giúp phát hiện một tập phần dư đã gặp. Không nên chỉ dừng sau một số vòng tùy chọn rồi kết luận mã giải mã duy nhất: nhập nhằng có thể xuất hiện muộn hơn ngưỡng đã chọn.

Đây là cách cài đặt minh họa bằng phép so sánh chuỗi. Với bộ mã lớn, cần phân tích số hậu tố, số trạng thái đã thăm và chi phí so sánh tiền tố; không thể suy ra độ phức tạp chỉ từ số ký hiệu mà bỏ qua độ dài từ mã.

## 15. Độ dài trung bình và xác suất ký hiệu

Giả sử nguồn phát ký hiệu \(a_i\) với xác suất \(p_i>0\), trong đó:

\[
\sum_i p_i=1.
\]

Độ dài từ mã là một biến ngẫu nhiên \(L\), với \(L=\ell_i\) khi ký hiệu được phát là \(a_i\). Độ dài trung bình mỗi ký hiệu là:

\[
\bar\ell=E[L]=\sum_i p_i\ell_i.
\]

Xét:

| Ký hiệu | Xác suất | Từ mã | Độ dài | Đóng góp \(p_i\ell_i\) |
|---|---:|---|---:|---:|
| A | \(1/2\) | `0` | 1 | \(1/2\) |
| B | \(1/4\) | `10` | 2 | \(1/2\) |
| C | \(1/8\) | `110` | 3 | \(3/8\) |
| D | \(1/8\) | `111` | 3 | \(3/8\) |

Khi đó:

\[
\bar\ell=\frac12+\frac12+\frac38+\frac38
=\frac74=1{,}75\text{ bit/ký hiệu}.
\]

Mã cố định cho bốn ký hiệu cần 2 bit/ký hiệu. Mã biến đổi trên tiết kiệm trung bình 0,25 bit/ký hiệu theo phân phối đã nêu.

Đây là kỳ vọng dưới mô hình xác suất, không phải độ dài bảo đảm cho mọi thông điệp. Một thông điệp chứa toàn `C` vẫn dùng 3 bit/ký hiệu. Nếu tần suất thực tế khác mô hình, mức tiết kiệm cũng thay đổi.

## 16. Entropy là cận dưới cho độ dài trung bình

Entropy nhị phân của nguồn là:

\[
H(X)=-\sum_i p_i\log_2 p_i.
\]

Với mã nhị phân giải mã duy nhất trong mô hình hữu hạn trên:

\[
\boxed{\bar\ell\ge H(X).}
\]

Có thể thấy điều này bằng Kraft–McMillan. Đặt:

\[
K=\sum_i2^{-\ell_i}\le1,
\qquad
q_i=\frac{2^{-\ell_i}}K.
\]

Các \(q_i\) tạo thành một phân phối xác suất. Độ phân kỳ KL theo cơ số 2 là:

\[
D(p\|q)=\sum_i p_i\log_2\frac{p_i}{q_i}\ge0.
\]

Thay biểu thức của \(q_i\):

\[
D(p\|q)
=-H(X)+\bar\ell+\log_2 K.
\]

Do đó:

\[
\bar\ell
=H(X)+D(p\|q)-\log_2 K
\ge H(X).
\]

Hai phần tăng thêm đều không âm. Để đạt bằng entropy, cần đồng thời \(K=1\) và \(p_i=2^{-\ell_i}\). Điều này phù hợp với các xác suất dạng lũy thừa âm của 2 trong bảng ví dụ:

\[
H(X)
=\frac12\cdot1+\frac14\cdot2
 +\frac18\cdot3+\frac18\cdot3
=1{,}75.
\]

Không được đọc bất đẳng thức này thành “mỗi từ mã phải dài ít nhất entropy”. Một số từ mã có thể rất ngắn; cận dưới ràng buộc trung bình có trọng số của cả bộ mã.

## 17. Có thể tiến gần entropy đến mức nào?

Với ít nhất hai ký hiệu có xác suất dương, chọn độ dài Shannon:

\[
\ell_i=\left\lceil-\log_2p_i\right\rceil.
\]

Khi đó \(\ell_i\ge1\) và:

\[
2^{-\ell_i}\le p_i.
\]

Cộng lại cho thấy tổng Kraft không vượt quá 1, nên tồn tại mã tiền tố với những độ dài này. Đồng thời:

\[
-\log_2p_i\le\ell_i<-\log_2p_i+1.
\]

Lấy trung bình:

\[
H(X)\le\bar\ell<H(X)+1.
\]

Đây là một bảo đảm tồn tại. Thuật toán Huffman tìm mã tiền tố có độ dài trung bình nhỏ nhất cho các xác suất và bảng chữ cái hữu hạn đã cho; mã Shannon cung cấp một cách xây dựng và một cận dễ chứng minh.

Độ dài nguyên gây ra một phần khoảng cách so với entropy. Có thể giảm chi phí làm tròn tính theo mỗi ký hiệu bằng cách mã hóa cả khối gồm \(n\) ký hiệu như một ký hiệu lớn. Với nguồn độc lập, cùng phân phối:

\[
H(X_1,\ldots,X_n)=nH(X).
\]

Áp dụng cận Shannon cho khối rồi chia cho \(n\):

\[
H(X)\le\frac{\bar\ell_{\text{khối}}}{n}
<H(X)+\frac1n.
\]

Đổi lại, bảng mã khối có thể tăng rất nhanh theo \(n\), đồng thời tăng độ trễ và nhu cầu lưu trữ. Nếu nguồn có phụ thuộc, phải dùng entropy của phân phối khối thực tế; không tự thay nó bằng \(nH(X)\).

## 18. Phân khung và chi phí của một định dạng thực tế

Một bộ mã chỉ mô tả ánh xạ từ ký hiệu sang bit. Một tệp hay giao thức còn phải xác định nhiều thông tin khác:

- Bảng mã nào đang được dùng, hoặc cách dựng lại bảng mã.
- Điểm bắt đầu và kết thúc phần dữ liệu.
- Số ký hiệu hoặc số bit hợp lệ khi byte cuối có bit đệm.
- Cách xử lý chuỗi bit không hợp lệ hay dữ liệu bị cắt ngắn.

Ví dụ, nếu `0` là một từ mã hợp lệ, các bit `0` đệm cuối tệp có thể bị hiểu thành ký hiệu thật nếu người nhận không biết số bit hợp lệ hoặc số ký hiệu cần đọc.

Một bộ mã tiền tố không cần dấu phân cách giữa mọi cặp từ mã, nhưng vẫn cần quy ước về thông điệp và bảng mã. Khi đánh giá nén cho tệp ngắn, chi phí lưu bảng mã có thể lớn hơn phần tiết kiệm ở dữ liệu.

Nếu thêm dấu phân cách để khắc phục một bộ từ mã nhập nhằng, phải tính cả dấu phân cách vào biểu diễn truyền đi. Không thể lấy độ dài của bộ từ mã cũ, bỏ qua phần bổ sung, rồi tuyên bố nó vượt qua cận entropy cho mã giải mã duy nhất.

Ngoài ra, mã nguồn và mã sửa lỗi phục vụ hai mục tiêu khác nhau. Tính giải mã duy nhất xét chuỗi bit nhận được đúng như đã mã hóa; khả năng chống nhiễu cần các điều kiện bổ sung về khoảng cách, phát hiện lỗi hoặc cấu trúc đồng bộ.

## 19. Quy trình phân tích một bộ mã

Khi được cho một bảng ánh xạ từ ký hiệu sang chuỗi bit, có thể đi theo trình tự:

1. Xác nhận bảng chữ cái nguồn, điều kiện kết thúc thông điệp và những thông tin người nhận biết trước.
2. Kiểm tra từ mã không rỗng, hợp lệ trên bảng chữ cái bit và không bị gán trùng.
3. Tính từng độ dài \(\ell_i\) và tổng Kraft \(K\).
4. Nếu \(K>1\), kết luận mã không giải mã duy nhất trong mô hình đang xét.
5. Nếu \(K\le1\), kiểm tra tính tiền tố; nếu đúng thì đã đủ kết luận giải mã duy nhất.
6. Nếu không tiền tố, tìm một nhập nhằng cụ thể hoặc dùng Sardinas–Patterson.
7. Nếu có xác suất nguồn, tính \(\bar\ell\), entropy và chi phí thực tế của bảng mã, phân khung, bit đệm.

Trình tự này tránh hai nhầm lẫn thường gặp: dùng tính khác nhau của từng từ mã để thay cho tính duy nhất của phép nối; dùng bất đẳng thức về độ dài để thay cho kiểm tra cấu trúc của bộ mã.

## 20. Bài tập tự kiểm tra

### Bài 1: phân loại bộ mã

Xét ba bộ mã, mỗi phần tử ứng với một ký hiệu khác nhau:

```text
C1 = {0, 10, 110, 111}
C2 = {0, 01}
C3 = {0, 01, 10}
```

Bộ nào tiền tố? Bộ nào giải mã duy nhất?

**Gợi ý lời giải:** \(C_1\) tiền tố và giải mã duy nhất. \(C_2\) không tiền tố nhưng giải mã duy nhất. \(C_3\) không giải mã duy nhất vì `010` có hai phân đoạn `0|10` và `01|0`.

### Bài 2: kiểm tra danh sách độ dài

Có thể tồn tại mã nhị phân giải mã duy nhất với mỗi danh sách sau không?

\[
(1,2,2),\qquad(1,1,2),\qquad(2,2,2,3).
\]

**Gợi ý lời giải:** Tổng Kraft lần lượt là \(1\), \(5/4\), \(7/8\). Danh sách thứ nhất và thứ ba có thể tạo mã tiền tố; danh sách thứ hai không thể tạo mã giải mã duy nhất. Ví dụ cho danh sách thứ ba là `00`, `01`, `10`, `110`.

### Bài 3: tính độ dài trung bình

Nguồn có xác suất \((1/2,1/4,1/8,1/8)\), dùng các độ dài \((1,2,3,3)\). Hãy tính độ dài trung bình và so sánh với mã cố định dài 2 bit.

**Gợi ý lời giải:** \(\bar\ell=7/4=1{,}75\) bit/ký hiệu; tiết kiệm trung bình 0,25 bit/ký hiệu theo mô hình nguồn. Độ dài này bằng entropy vì \(p_i=2^{-\ell_i}\).

### Bài 4: áp dụng phép lấy phần dư

Với \(C=\{0,01,10\}\), tính các tập phần dư cho đến khi xác định được tính giải mã duy nhất.

**Gợi ý lời giải:** \(U_1=\{1\}\), \(U_2=\{0\}\), \(U_3\) chứa \(\varepsilon\). Vì vậy mã không giải mã duy nhất. Hãy đối chiếu với nhập nhằng cụ thể để hiểu ý nghĩa của từng phần dư.

### Bài 5: vì sao tổng Kraft bằng 1 chưa đủ?

Hai bộ mã `0`, `01`, `10` và `0`, `10`, `11` có cùng tổng Kraft. Hãy giải thích tại sao tính giải mã của chúng khác nhau.

**Gợi ý lời giải:** Tổng Kraft chỉ thấy các độ dài \(1,2,2\). Bộ đầu có nhập nhằng; bộ sau tiền tố. Định lý về chiều tồn tại bảo đảm có một cách gán tốt cho danh sách độ dài, không bảo đảm mọi cách gán đều tốt.

### Bài 6: đọc dữ liệu có bit đệm

Một định dạng dùng mã tiền tố có từ mã `0`. Tệp lưu theo byte và thêm các bit `0` ở cuối cho đủ byte. Vì sao tính tiền tố chưa đủ để xác định dữ liệu gốc?

**Gợi ý lời giải:** Bộ giải mã có thể đọc bit đệm thành ký hiệu thật. Định dạng cần số bit hợp lệ, số ký hiệu nguồn hoặc một quy ước kết thúc thích hợp, và phải tính chi phí đó vào biểu diễn.

## 21. Những điểm cần ghi nhớ

Một bảng gán từ mã phân biệt chưa đủ để giải mã duy nhất khi nối các từ mã. Mã tiền tố cung cấp một điều kiện cấu trúc mạnh, cho phép nhận ra ngay ranh giới từ mã và bảo đảm giải mã duy nhất.

Kraft–McMillan ràng buộc các độ dài bằng \(\sum_i2^{-\ell_i}\le1\). Điều kiện này là cần cho mọi mã giải mã duy nhất và đủ để tồn tại một mã tiền tố có các độ dài đã cho. Nó không tự chứng nhận một bộ từ mã cụ thể; Sardinas–Patterson giải quyết bài toán đó bằng các phần dư hữu hạn.

Khi đưa xác suất nguồn vào mô hình, độ dài trung bình là kỳ vọng của độ dài từ mã. Entropy là cận dưới cho các mã nhị phân giải mã duy nhất, còn hiệu quả của một định dạng thực tế phải xét thêm bảng mã, phân khung, bit đệm và các yêu cầu của hệ thống.
