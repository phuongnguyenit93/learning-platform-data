# Họ tập hợp, hợp chỉ số và giao chỉ số

Trong module **Computer Science Mathematical Foundations**, tập hợp là công cụ mô hình hóa các nhóm đối tượng, miền dữ liệu và điều kiện của bài toán. Khi cần làm việc với nhiều tập hợp cùng lúc, ta thường gom chúng thành một **họ tập hợp có chỉ số**. Từ họ đó, **hợp chỉ số** chọn những phần tử xuất hiện trong ít nhất một tập, còn **giao chỉ số** chọn những phần tử xuất hiện trong tất cả các tập. Hai phép toán này liên hệ trực tiếp với lượng từ tồn tại và phổ quát trong logic.

## 1. Họ tập hợp có chỉ số

Cho `I` là một tập hợp gọi là **tập chỉ số**. Với mỗi chỉ số `i ∈ I`, ta gán một tập hợp `A_i`. Toàn bộ cách gán này được gọi là một họ tập hợp và thường ký hiệu:

```text
(A_i)_{i ∈ I}
```

`I` có thể hữu hạn hoặc vô hạn. Chỉ số dùng để phân biệt các tập trong họ; nó không nhất thiết là phần tử của tập `A_i`.

Ví dụ, lấy `I = {1, 2, 3}` và:

```text
A_1 = {1, 2}
A_2 = {2, 3}
A_3 = {2, 4}
```

Ta có một họ gồm ba tập hợp. Các chỉ số `1`, `2`, `3` cho biết đang xét tập nào. Hai chỉ số khác nhau vẫn có thể gán cùng một tập hợp; việc một tập xuất hiện nhiều lần theo các chỉ số khác nhau không làm thay đổi hợp hoặc giao của cả họ.

Họ tập hợp có chỉ số hữu ích khi số tập lớn, khi các tập được tạo theo quy tắc, hoặc khi số lượng tập có thể vô hạn. Thay vì liệt kê từng tập, ta mô tả chúng bằng một chỉ số và một công thức.

## 2. Hợp chỉ số

**Hợp chỉ số** của họ `(A_i)_{i ∈ I}` là tập gồm tất cả phần tử thuộc ít nhất một tập trong họ. Ký hiệu:

```text
⋃_{i ∈ I} A_i
```

Định nghĩa bằng điều kiện thuộc:

```text
x ∈ ⋃_{i ∈ I} A_i  ⇔  ∃i ∈ I sao cho x ∈ A_i
```

Đọc là: `x` thuộc hợp chỉ số khi và chỉ khi tồn tại ít nhất một chỉ số `i` để `x` thuộc `A_i`. Từ khóa logic tương ứng là **tồn tại** (`∃`).

Với ví dụ ở trên:

```text
A_1 = {1, 2}
A_2 = {2, 3}
A_3 = {2, 4}

⋃_{i ∈ {1,2,3}} A_i = {1, 2, 3, 4}
```

Phần tử `2` chỉ được ghi một lần trong hợp, dù nó xuất hiện ở cả ba tập. Hợp là một tập hợp nên không lưu số lần lặp.

### 2.1. Hợp của một họ hữu hạn

Nếu `I = {1, 2, ..., n}`, hợp chỉ số có thể viết:

```text
⋃_{i=1}^{n} A_i = A_1 ∪ A_2 ∪ ... ∪ A_n
```

Đây là cách viết gọn của phép hợp thông thường được áp dụng nhiều lần. Ví dụ:

```text
{a, b} ∪ {b, c} ∪ {c, d} = {a, b, c, d}
```

### 2.2. Hợp của một họ vô hạn

Chỉ số không cần là hữu hạn. Xét `I = ℕ⁺ = {1, 2, 3, ...}` và:

```text
A_n = [0, 1/n]  với n ∈ ℕ⁺
```

Khi `n` tăng, các khoảng này thu hẹp dần. Vì `A_1 = [0, 1]` đã chứa tất cả các tập còn lại, nên:

```text
⋃_{n ∈ ℕ⁺} A_n = [0, 1]
```

Một phần tử thuộc hợp nếu nó thuộc ít nhất một khoảng. Ở ví dụ này, mọi phần tử của `[0, 1]` đã thuộc `A_1`, còn số nằm ngoài `[0, 1]` không thuộc tập nào.

## 3. Giao chỉ số

**Giao chỉ số** của họ `(A_i)_{i ∈ I}` là tập gồm các phần tử đồng thời thuộc mọi tập trong họ. Ký hiệu:

```text
⋂_{i ∈ I} A_i
```

Định nghĩa bằng điều kiện thuộc:

```text
x ∈ ⋂_{i ∈ I} A_i  ⇔  ∀i ∈ I, x ∈ A_i
```

Đọc là: `x` thuộc giao chỉ số khi và chỉ khi với mọi chỉ số `i`, `x` thuộc `A_i`. Từ khóa logic tương ứng là **với mọi** (`∀`).

Với ba tập đã cho:

```text
A_1 = {1, 2}
A_2 = {2, 3}
A_3 = {2, 4}

⋂_{i ∈ {1,2,3}} A_i = {2}
```

Chỉ có phần tử `2` xuất hiện trong cả ba tập.

### 3.1. Giao của một họ hữu hạn

Nếu `I = {1, 2, ..., n}` thì:

```text
⋂_{i=1}^{n} A_i = A_1 ∩ A_2 ∩ ... ∩ A_n
```

Ví dụ:

```text
{1, 2, 3} ∩ {2, 3, 4} ∩ {0, 2, 5} = {2}
```

### 3.2. Giao của một họ vô hạn

Với họ `A_n = [0, 1/n]` ở phần trước, một phần tử thuộc giao phải nằm trong mọi khoảng, kể cả các khoảng ngày càng nhỏ:

```text
⋂_{n ∈ ℕ⁺} [0, 1/n] = {0}
```

Số `0` thuộc mọi khoảng. Nếu `x > 0`, ta có thể chọn một số nguyên dương `n` đủ lớn sao cho `1/n < x`; khi đó `x` không thuộc `[0, 1/n]`. Vì vậy không có số dương nào thuộc tất cả các khoảng, và giao chỉ còn `{0}`.

Ví dụ này cho thấy giao của vô hạn tập có thể nhỏ hơn từng tập riêng lẻ, thậm chí có thể rỗng.

## 4. Miền nền và họ tập hợp rỗng

Trong nhiều bài toán, ta cố định một **tập nền** `U` chứa mọi phần tử đang xét. Khi đó mỗi `A_i` thường là tập con của `U`.

Với một họ không có chỉ số, tức `I = ∅`, ta dùng hai quy ước chuẩn:

```text
⋃_{i ∈ ∅} A_i = ∅
⋂_{i ∈ ∅} A_i = U
```

Hợp của họ rỗng là tập rỗng vì không có tập nào cung cấp phần tử. Giao của họ rỗng là tập nền `U` vì mệnh đề “thuộc mọi tập trong họ” đúng một cách rỗng: không có tập nào để vi phạm điều kiện.

Quy ước giao rỗng phụ thuộc vào tập nền đang xét. Vì vậy khi dùng `⋂` cho họ rỗng, cần nêu rõ `U`. Trong một số ngữ cảnh, người ta chọn một tập nền mặc định và quy ước này được hiểu ngầm.

## 5. Quan hệ giữa hợp, giao và lượng từ

Hợp và giao chỉ số là cách viết tập hợp cho hai dạng lượng từ:

| Phép toán | Điều kiện để `x` thuộc | Cách đọc |
|---|---|---|
| Hợp `⋃_{i∈I} A_i` | `∃i∈I: x∈A_i` | Có ít nhất một tập chứa `x` |
| Giao `⋂_{i∈I} A_i` | `∀i∈I: x∈A_i` | Mọi tập trong họ đều chứa `x` |

Phân biệt hai câu:

- “`x` thuộc ít nhất một tập” là hợp.
- “`x` thuộc tất cả các tập” là giao.

Ví dụ, nếu `A_i` là tập người dùng được cấp quyền `i`, thì hợp của họ là những người có ít nhất một quyền được liệt kê; giao của họ là những người có tất cả các quyền được liệt kê.

## 6. Các tính chất cơ bản

### 6.1. Quan hệ bao hàm với từng tập

Với mỗi `i ∈ I`, ta có:

```text
A_i ⊆ ⋃_{j ∈ I} A_j
⋂_{j ∈ I} A_j ⊆ A_i
```

Mọi phần tử của một tập thành viên đều thuộc hợp. Ngược lại, một phần tử thuộc giao phải thuộc từng tập thành viên.

### 6.2. Tính đơn điệu theo tập chỉ số

Nếu `J ⊆ I`, thì:

```text
⋃_{j ∈ J} A_j ⊆ ⋃_{i ∈ I} A_i
⋂_{i ∈ I} A_i ⊆ ⋂_{j ∈ J} A_j
```

Khi thêm tập vào một họ, hợp chỉ có thể giữ nguyên hoặc lớn hơn vì có thêm nguồn phần tử. Giao chỉ có thể giữ nguyên hoặc nhỏ đi vì phải thỏa thêm điều kiện.

### 6.3. Tính đơn điệu theo từng tập thành viên

Giả sử hai họ `(A_i)_{i∈I}` và `(B_i)_{i∈I}` có cùng tập chỉ số, đồng thời `A_i ⊆ B_i` với mọi `i ∈ I`. Khi đó:

```text
⋃_{i ∈ I} A_i ⊆ ⋃_{i ∈ I} B_i
⋂_{i ∈ I} A_i ⊆ ⋂_{i ∈ I} B_i
```

Thay mỗi tập bằng một tập lớn hơn không thể làm hợp hoặc giao trở nên nhỏ hơn theo quan hệ bao hàm tương ứng.

### 6.4. Phân phối với một tập cố định

Với tập `B` và một họ `(A_i)_{i∈I}`, hai đẳng thức sau đúng:

```text
B ∩ (⋃_{i∈I} A_i) = ⋃_{i∈I} (B ∩ A_i)
B ∪ (⋂_{i∈I} A_i) = ⋂_{i∈I} (B ∪ A_i)
```

Đẳng thức thứ nhất nói rằng một phần tử vừa thuộc `B`, vừa thuộc ít nhất một `A_i`, tương đương với việc tồn tại một chỉ số sao cho phần tử đó thuộc `B ∩ A_i`. Đẳng thức thứ hai có thể chứng minh tương tự bằng cách xét các điều kiện thuộc.

### 6.5. Luật De Morgan cho họ tập hợp

Với tập nền `U`, ký hiệu `Aᶜ = U ∖ A` là phần bù của `A` trong `U`. Khi đó:

```text
U ∖ (⋃_{i∈I} A_i) = ⋂_{i∈I} (U ∖ A_i)
U ∖ (⋂_{i∈I} A_i) = ⋃_{i∈I} (U ∖ A_i)
```

Phần tử không thuộc hợp khi và chỉ khi nó không thuộc bất kỳ tập nào; tức nó thuộc phần bù của tất cả các tập. Phần tử không thuộc giao khi và chỉ khi có ít nhất một tập mà nó không thuộc.

Các luật này là phiên bản tập hợp của hai luật De Morgan trong logic: phủ định “tồn tại” thành “với mọi”, và phủ định “với mọi” thành “tồn tại”. Chúng vẫn đúng với họ rỗng khi sử dụng nhất quán tập nền `U` và hai quy ước ở phần 4.

## 7. Chứng minh đẳng thức hợp và giao bằng phần tử

Một cách đáng tin cậy để chứng minh hai tập hợp bằng nhau là lấy một phần tử tùy ý `x` và chứng minh:

```text
x ∈ X  ⇔  x ∈ Y
```

Với hợp, ta thường chuyển điều kiện thuộc thành một mệnh đề tồn tại. Với giao, ta chuyển thành một mệnh đề phổ quát.

Ví dụ, chứng minh luật De Morgan thứ nhất:

```text
x ∈ U ∖ (⋃_{i∈I} A_i)
⇔ x ∈ U và x ∉ ⋃_{i∈I} A_i
⇔ x ∈ U và không tồn tại i∈I sao cho x∈A_i
⇔ x ∈ U và với mọi i∈I, x∉A_i
⇔ x ∈ ⋂_{i∈I} (U ∖ A_i)
```

Vì chuỗi tương đương đúng với mọi `x`, hai tập ở hai vế bằng nhau.

## 8. Họ tập hợp và phân hoạch

Một họ tập hợp có thể được dùng để chia một tập nền `U` thành các nhóm. Họ `(A_i)_{i∈I}` là một **phân hoạch** của `U` nếu:

1. Mỗi tập `A_i` không rỗng.
2. Hợp của các tập bằng tập nền: `⋃_{i∈I} A_i = U`.
3. Hai tập mang chỉ số khác nhau đôi một rời nhau: nếu `i ≠ j` thì `A_i ∩ A_j = ∅`.

Điều này có nghĩa mỗi phần tử của `U` nằm trong đúng một nhóm.

Ví dụ, với `U = {1, 2, 3, 4, 5, 6}`:

```text
A_1 = {1, 3, 5}
A_2 = {2, 4, 6}
```

Hai tập không rỗng, hợp của chúng là `U`, và giao của chúng rỗng. Do đó chúng tạo thành một phân hoạch của `U` theo tính chẵn lẻ.

Trong khoa học máy tính, phân hoạch xuất hiện khi chia dữ liệu thành các nhóm không chồng lấn, chia người dùng theo một phân loại duy nhất, hoặc chia tập trạng thái thành các lớp tương đương.

## 9. Biểu diễn và tính toán trên họ tập hợp hữu hạn

Với một họ hữu hạn, có thể tính hợp bằng cách bắt đầu từ tập rỗng và lần lượt thêm phần tử; tính giao bằng cách bắt đầu từ tập nền và lần lượt loại phần tử không thỏa điều kiện.

```text
union = ∅
for each i in I:
    union = union ∪ A_i

intersection = U
for each i in I:
    intersection = intersection ∩ A_i
```

Khởi tạo giao bằng `U` giúp thuật toán phù hợp cả khi `I` rỗng: vòng lặp không chạy và kết quả vẫn là `U`. Nếu khởi tạo giao bằng tập rỗng, kết quả sẽ sai khi có ít nhất một tập thành viên không rỗng.

Trong triển khai thực tế, tập hợp có thể được biểu diễn bằng hash set, bitset hoặc cấu trúc dữ liệu khác. Chi phí tính hợp/giao phụ thuộc cách biểu diễn, số tập, số phần tử và thao tác hỗ trợ; định nghĩa toán học không phụ thuộc vào cách cài đặt đó.

## 10. Ứng dụng trong khoa học máy tính

**Gom nhóm quyền truy cập.** Với mỗi vai trò `r`, đặt `Users_r` là tập người dùng có vai trò đó. Hợp `⋃ Users_r` là những người có ít nhất một vai trò trong danh sách. Giao `⋂ Users_r` là những người đồng thời có tất cả các vai trò được xét.

**Kết hợp kết quả truy vấn.** Nếu `A_i` là tập bản ghi thỏa điều kiện thứ `i`, hợp chỉ số cho kết quả thỏa ít nhất một điều kiện (OR), còn giao chỉ số cho kết quả thỏa tất cả điều kiện (AND). Điều này giúp chuyển giữa mô tả logic và thao tác tập hợp.

**Phân tích đồ thị.** Với mỗi đỉnh `v`, có thể đặt `N(v)` là tập các đỉnh kề với `v`. Hợp các tập láng giềng của một nhóm đỉnh cho biết những đỉnh kề với ít nhất một đỉnh trong nhóm; giao cho biết những đỉnh kề với tất cả các đỉnh trong nhóm.

**Chia dữ liệu theo phân vùng.** Các tập dữ liệu theo shard hoặc nhóm có thể tạo thành phân hoạch nếu mỗi bản ghi thuộc đúng một shard. Hợp các shard phải khôi phục tập dữ liệu tổng; giao giữa hai shard khác nhau phải rỗng.

## 11. Những lỗi thường gặp

1. **Nhầm chỉ số với phần tử:** `i ∈ I` nói chỉ số thuộc tập chỉ số; `x ∈ A_i` nói phần tử thuộc tập thành viên.
2. **Nhầm “ít nhất một” với “tất cả”:** hợp dùng lượng từ tồn tại, giao dùng lượng từ phổ quát.
3. **Cho rằng chỉ số phải nằm trong tập thành viên:** không có yêu cầu như vậy; chỉ số và phần tử là hai vai trò khác nhau.
4. **Bỏ qua phần tử trùng:** hợp vẫn chỉ chứa mỗi phần tử một lần, dù nó xuất hiện trong nhiều tập thành viên.
5. **Quên tập nền khi giao rỗng:** giao của họ rỗng được quy ước là `U`, không thể xác định cụ thể nếu chưa biết tập nền.
6. **Đảo chiều tính đơn điệu:** thêm tập vào họ làm hợp lớn hơn hoặc bằng, nhưng làm giao nhỏ hơn hoặc bằng.
7. **Kết luận phân hoạch chỉ từ hợp bằng tập nền:** còn cần các tập thành viên không rỗng và đôi một rời nhau.
8. **Dùng ví dụ hữu hạn để suy ra luật cho mọi họ:** ví dụ giúp minh họa; muốn chứng minh tổng quát cần dựa vào điều kiện thuộc và lượng từ.

## 12. Tự kiểm tra

1. Điều kiện để `x` thuộc `⋃_{i∈I} A_i` là gì? Đáp án: tồn tại ít nhất một `i ∈ I` sao cho `x ∈ A_i`.
2. Điều kiện để `x` thuộc `⋂_{i∈I} A_i` là gì? Đáp án: với mọi `i ∈ I`, `x ∈ A_i`.
3. Nếu `I = ∅`, hợp chỉ số bằng gì? Đáp án: `∅`.
4. Nếu `I = ∅` và tập nền là `U`, giao chỉ số bằng gì? Đáp án: `U`.
5. Với `J ⊆ I`, quan hệ nào đúng giữa hai hợp? Đáp án: `⋃_{j∈J} A_j ⊆ ⋃_{i∈I} A_i`.
6. Với `J ⊆ I`, quan hệ nào đúng giữa hai giao? Đáp án: `⋂_{i∈I} A_i ⊆ ⋂_{j∈J} A_j`.
7. Điều kiện nào cùng với hợp bằng `U` tạo thành phân hoạch? Đáp án: các tập thành viên không rỗng và đôi một rời nhau.
8. Trong mô hình quyền truy cập, hợp và giao của các tập người dùng lần lượt biểu thị điều gì? Đáp án: có ít nhất một quyền được xét và có tất cả quyền được xét.

Họ tập hợp giúp mô tả đồng thời nhiều nhóm dữ liệu bằng một tập chỉ số. Hãy nhớ quy tắc cốt lõi: hợp tương ứng với “tồn tại ít nhất một”, giao tương ứng với “với mọi”. Khi kết hợp hai định nghĩa này với tập nền, tính đơn điệu và luật De Morgan, ta có thể mô hình hóa và chứng minh các thao tác tập hợp một cách chính xác.
