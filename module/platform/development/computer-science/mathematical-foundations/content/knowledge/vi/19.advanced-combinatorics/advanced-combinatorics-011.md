# Xây dựng truy hồi từ cấu trúc của đối tượng tổ hợp

Trong module **Computer Science Mathematical Foundations**, truy hồi không chỉ là công thức mô tả một dãy số. Ta có thể xây dựng truy hồi bằng cách phân tích cấu trúc của những đối tượng đang đếm: chuỗi, tập con, cách lát bảng, đường đi, biểu thức hoặc cấu hình đồ thị. Khi một đối tượng kích thước `n` được tạo từ những đối tượng nhỏ hơn theo các trường hợp rời nhau, số lượng đối tượng kích thước `n` sẽ được biểu diễn bằng tổng hoặc tích các số lượng ở kích thước nhỏ hơn. Cách làm này giúp chứng minh công thức đếm, thiết kế thuật toán quy hoạch động và hiểu vì sao một truy hồi đúng.

## 1. Từ đối tượng tổ hợp đến dãy đếm

Giả sử `Aₙ` là tập tất cả đối tượng có kích thước `n`, và đặt:

```text
aₙ = |Aₙ|
```

Mục tiêu là tìm một công thức cho `aₙ` bằng cách mô tả cách tạo ra hoặc phân rã một đối tượng thuộc `Aₙ`.

Ví dụ:

- `Aₙ` là tập các chuỗi nhị phân độ dài `n`.
- `Aₙ` là tập các cách lát một bảng `1 × n` bằng viên gạch dài `1` và `2`.
- `Aₙ` là tập các chuỗi nhị phân độ dài `n` không chứa hai bit `1` liên tiếp.
- `Aₙ` là tập các đường Dyck bán độ dài `n`, tức đường đi lên/xuống không đi xuống dưới mức `0` và kết thúc tại mức `0`.

Mỗi lựa chọn về đối tượng, kích thước và điều kiện hợp lệ dẫn đến một dãy đếm khác nhau. Vì vậy, trước khi lập truy hồi, cần định nghĩa chính xác đối tượng nào đang được đếm.

## 2. Nguyên tắc phân rã: hợp rời nhau và tích Descartes

Hai quy tắc đếm là nền tảng để chuyển cấu trúc đối tượng thành truy hồi.

### 2.1. Chia thành các trường hợp rời nhau

Nếu mọi đối tượng trong `Aₙ` thuộc đúng một trong các trường hợp `B₁, B₂, ..., Bᵣ`, thì:

```text
Aₙ = B₁ ⊔ B₂ ⊔ ... ⊔ Bᵣ
```

Ký hiệu `⊔` nhấn mạnh các tập con đôi một rời nhau. Khi đó:

```text
|Aₙ| = |B₁| + |B₂| + ... + |Bᵣ|
```

Nếu số đối tượng trong mỗi trường hợp được mô tả bằng các số hạng trước đó, ta thu được truy hồi dạng tổng.

### 2.2. Ghép các thành phần độc lập

Nếu mỗi đối tượng thuộc `Aₙ` tương ứng duy nhất với một cặp `(x,y)` trong `B × C`, và mọi cặp như vậy đều tạo ra một đối tượng hợp lệ, thì:

```text
Aₙ ↔ B × C
|Aₙ| = |B| · |C|
```

Đây là nguồn gốc của các tích trong truy hồi. Chẳng hạn, nếu một cấu trúc gồm một phần bên trái có `p` cách và một phần bên phải có `q` cách, đồng thời hai phần được chọn độc lập, số cấu trúc kết hợp là `pq`.

### 2.3. Công thức tổng quát theo phân rã

Nếu cấu trúc kích thước `n` phân rã thành các trường hợp rời nhau, trong đó trường hợp `i` được tạo từ một đối tượng thuộc `Bᵢ` và một đối tượng thuộc `Cᵢ`, ta có dạng:

```text
aₙ = Σᵢ |Bᵢ| · |Cᵢ|
```

Nếu `Bᵢ`, `Cᵢ` là những lớp đối tượng kích thước nhỏ hơn, công thức này trở thành truy hồi theo các số đếm ở kích thước nhỏ. Phần quan trọng của chứng minh là chỉ ra phép phân rã là đầy đủ và duy nhất.

## 3. Ví dụ cơ bản: đếm chuỗi nhị phân

Xét `Aₙ` là tập các chuỗi nhị phân độ dài `n`. Mỗi chuỗi có thể được phân loại theo bit cuối cùng:

- Nếu bit cuối là `0`, bỏ bit cuối sẽ còn một chuỗi nhị phân độ dài `n−1`.
- Nếu bit cuối là `1`, bỏ bit cuối cũng còn một chuỗi nhị phân độ dài `n−1`.

Hai trường hợp rời nhau và mọi chuỗi đều thuộc một trong hai trường hợp. Mỗi trường hợp có `aₙ₋₁` phần tử, nên:

```text
aₙ = aₙ₋₁ + aₙ₋₁ = 2aₙ₋₁
a₀ = 1
```

`a₀=1` vì có đúng một chuỗi độ dài `0`, đó là chuỗi rỗng. Do đó `aₙ=2ⁿ`.

Điểm đáng chú ý là truy hồi được suy ra từ cách phân loại đối tượng, không phải đoán từ vài giá trị đầu.

## 4. Đếm tập con: truy hồi từ việc thêm phần tử cuối

Cho tập nền `[n]={1,2,...,n}` và gọi `Sₙ` là tập tất cả tập con của `[n]`. Đặt `sₙ=|Sₙ|`.

Phân loại một tập con theo việc nó có chứa phần tử `n` hay không:

- **Không chứa `n`:** đó là một tập con tùy ý của `[n−1]`, có `sₙ₋₁` cách.
- **Có chứa `n`:** bỏ `n` đi, ta nhận được một tập con tùy ý của `[n−1]`; ngược lại, thêm `n` vào mỗi tập con như vậy tạo ra đúng một tập con chứa `n`. Có `sₙ₋₁` cách.

Hai trường hợp rời nhau, nên:

```text
sₙ = sₙ₋₁ + sₙ₋₁ = 2sₙ₋₁
s₀ = 1
```

Suy ra `sₙ=2ⁿ`.

### 4.1. Tập con có đúng k phần tử

Gọi `c(n,k)` là số tập con có đúng `k` phần tử của `[n]`. Vẫn xét phần tử `n`:

- Nếu không chứa `n`, chọn `k` phần tử từ `[n−1]`: có `c(n−1,k)` cách.
- Nếu chứa `n`, chọn thêm `k−1` phần tử từ `[n−1]`: có `c(n−1,k−1)` cách.

Vì hai trường hợp rời nhau:

```text
c(n,k) = c(n−1,k) + c(n−1,k−1)
```

Đây chính là truy hồi Pascal cho hệ số nhị thức. Các điều kiện biên là:

```text
c(n,0) = 1
c(n,n) = 1
c(n,k) = 0 nếu k < 0 hoặc k > n
```

Truy hồi được suy ra từ cấu trúc của tập con và đồng thời cung cấp cách xây dựng tam giác Pascal.

## 5. Chuỗi không có hai bit 1 liên tiếp

Gọi `aₙ` là số chuỗi nhị phân độ dài `n` không chứa hai bit `1` liên tiếp. Xét bit cuối của chuỗi hợp lệ:

**Trường hợp 1: kết thúc bằng `0`.** Bỏ bit `0` cuối cùng, phần còn lại là chuỗi hợp lệ độ dài `n−1`. Có `aₙ₋₁` cách.

**Trường hợp 2: kết thúc bằng `1`.** Vì không được có hai bit `1` liên tiếp, bit ngay trước nó phải là `0`. Chuỗi có dạng `u01`, trong đó `u` là chuỗi hợp lệ độ dài `n−2`. Có `aₙ₋₂` cách.

Hai trường hợp rời nhau và bao phủ mọi chuỗi hợp lệ. Do đó:

```text
aₙ = aₙ₋₁ + aₙ₋₂, n ≥ 2
a₀ = 1, a₁ = 2
```

Ta nhận được các giá trị:

| `n` | `aₙ` | Các chuỗi hợp lệ (với `n` nhỏ) |
|---:|---:|---|
| 0 | 1 | Chuỗi rỗng |
| 1 | 2 | `0`, `1` |
| 2 | 3 | `00`, `01`, `10` |
| 3 | 5 | `000`, `001`, `010`, `100`, `101` |
| 4 | 8 | Có 8 chuỗi |

Dãy này liên hệ với Fibonacci. Với cách đánh số Fibonacci `F₀=0`, `F₁=1`, ta có `aₙ=Fₙ₊₂`.

## 6. Lát bảng bằng viên gạch dài 1 và 2

Gọi `tₙ` là số cách lát một bảng `1 × n` bằng các viên gạch `1 × 1` và `1 × 2`, trong đó các viên gạch không chồng lấn và phủ kín bảng.

Xét viên gạch ở vị trí ngoài cùng bên trái:

- Nếu viên đầu là gạch `1 × 1`, phần còn lại là bảng `1 × (n−1)`, có `tₙ₋₁` cách lát.
- Nếu hai ô đầu được phủ bởi một viên `1 × 2`, phần còn lại là bảng `1 × (n−2)`, có `tₙ₋₂` cách lát.

Đây là hai trường hợp rời nhau và mọi cách lát đều bắt đầu bằng đúng một trong hai loại viên gạch. Vì vậy:

```text
tₙ = tₙ₋₁ + tₙ₋₂, n ≥ 2
t₀ = 1, t₁ = 1
```

`t₀=1` vì bảng rỗng có một cách lát rỗng; `t₁=1` vì chỉ có một viên gạch đơn.

Truy hồi giống trường hợp chuỗi không có hai bit `1` liên tiếp, nhưng hai bài toán có tập đối tượng khác nhau. Một song ánh trực tiếp là ghép mỗi cách lát với composition của `n` có các phần `1` hoặc `2`: đọc độ dài các viên gạch từ trái sang phải. Ngược lại, mỗi composition như vậy xác định duy nhất một cách lát. Vì thế hai bài toán có cùng số lượng, dù cách diễn giải đối tượng khác nhau.

## 7. Phân rã theo thành phần đầu tiên: compositions của n

Một **composition** của số nguyên dương `n` là một cách viết `n` thành tổng các số nguyên dương có thứ tự. Ví dụ, các composition của `3` là:

```text
3
1 + 2
2 + 1
1 + 1 + 1
```

Gọi `pₙ` là số composition của `n` chỉ dùng các phần `1` và `2`. Phân loại theo phần đầu tiên:

- Nếu phần đầu là `1`, phần còn lại là một composition của `n−1`.
- Nếu phần đầu là `2`, phần còn lại là một composition của `n−2`.

Vì phần đầu chỉ có thể là `1` hoặc `2`, hai trường hợp rời nhau và:

```text
pₙ = pₙ₋₁ + pₙ₋₂, n ≥ 2
p₀ = 1, p₁ = 1
```

Với `n=3`, truy hồi cho `p₃=p₂+p₁=2+1=3`. Ba composition tương ứng là `1+1+1`, `1+2` và `2+1`.

Phân rã theo thành phần đầu tiên là kỹ thuật phổ biến khi đối tượng là một dãy có thứ tự: xét lựa chọn đầu tiên, rồi đếm phần còn lại.

## 8. Đường Dyck và truy hồi Catalan

Đường Dyck bán độ dài `n` là một đường đi gồm `n` bước lên `U` và `n` bước xuống `D`, không bao giờ đi xuống dưới độ cao `0` và kết thúc ở độ cao `0`.

Gọi `Cₙ` là số đường Dyck bán độ dài `n`. Ta có `C₀=1` vì đường rỗng là đường Dyck duy nhất bán độ dài `0`.

Với `n≥1`, mọi đường Dyck không rỗng bắt đầu bằng bước lên `U`. Xét bước xuống đầu tiên đưa đường trở lại độ cao `0`. Đường có cấu trúc duy nhất:

```text
U P D Q
```

Trong đó:

- `P` là một đường Dyck nằm giữa bước lên đầu tiên và bước xuống đầu tiên trở về độ cao `0`.
- `Q` là phần đường Dyck còn lại sau lần trở về đầu tiên.

Nếu `P` có bán độ dài `k`, thì `Q` có bán độ dài `n−1−k`. Có `Cₖ` cách chọn `P` và `Cₙ₋₁₋ₖ` cách chọn `Q`. Hai phần được chọn độc lập, nên với `k` cố định có `CₖCₙ₋₁₋ₖ` đường.

Các giá trị `k=0,...,n−1` tạo thành những trường hợp rời nhau vì vị trí bước xuống đầu tiên xác định duy nhất `k`. Do đó:

```text
Cₙ = Σ_{k=0}^{n-1} Cₖ Cₙ₋₁₋ₖ, n ≥ 1
C₀ = 1
```

Đây là truy hồi Catalan. Các số đầu tiên là:

| `n` | `Cₙ` |
|---:|---:|
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 5 |
| 4 | 14 |
| 5 | 42 |

Truy hồi có tổng các tích vì đối tượng được ghép từ hai cấu trúc con độc lập, và kích thước phần bên trong `P` có thể thay đổi.

## 9. Đếm cây nhị phân đầy đủ bằng phân rã gốc

Một cây nhị phân có thứ tự là cây mà mỗi nút có thể có cây con trái và cây con phải; hai vị trí trái/phải được phân biệt. Xét cây nhị phân đầy đủ, trong đó mỗi nút trong có đúng hai con, và đếm theo số nút trong.

Gọi `bₙ` là số cây như vậy có `n` nút trong. Với `n=0`, chỉ có cây rỗng, nên `b₀=1`.

Nếu `n≥1`, gốc là một nút trong và phần còn lại gồm cây con trái có `i` nút trong, cây con phải có `n−1−i` nút trong. Với `i` cố định, có `bᵢbₙ₋₁₋ᵢ` cách chọn cặp cây con. Cộng theo mọi kích thước cây con trái:

```text
bₙ = Σ_{i=0}^{n-1} bᵢ bₙ₋₁₋ᵢ
```

Đây cũng là truy hồi Catalan. Sự tương đồng không phải ngẫu nhiên: đường Dyck và cây nhị phân có thứ tự có thể được ghép song ánh bằng cách mã hóa cấu trúc phân nhánh thành đường đi lên/xuống.

## 10. Truy hồi với nhiều trạng thái

Đôi khi chỉ biết kích thước `n` là chưa đủ để mô tả phần còn lại sau khi phân rã. Ta cần thêm trạng thái, chẳng hạn ký hiệu `aₙ⁽⁰⁾`, `aₙ⁽¹⁾` để ghi nhớ điều kiện ở biên.

Ví dụ, đếm chuỗi nhị phân không có hai bit `1` liên tiếp, ta có thể đặt:

- `zₙ`: số chuỗi hợp lệ độ dài `n` kết thúc bằng `0`.
- `oₙ`: số chuỗi hợp lệ độ dài `n` kết thúc bằng `1`.

Để tạo chuỗi kết thúc bằng `0`, có thể nối `0` vào bất kỳ chuỗi hợp lệ độ dài `n−1`; để kết thúc bằng `1`, chuỗi trước đó phải kết thúc bằng `0`. Vì vậy:

```text
zₙ = zₙ₋₁ + oₙ₋₁
oₙ = zₙ₋₁
aₙ = zₙ + oₙ
```

Với `z₀=1`, `o₀=0`, ta khôi phục được `aₙ=aₙ₋₁+aₙ₋₂`. Cách dùng trạng thái giúp mô tả các điều kiện cục bộ và dễ mở rộng khi cấm nhiều mẫu con hơn.

Ví dụ, nếu không cho phép xuất hiện ba bit `1` liên tiếp, ta có thể dùng ba trạng thái theo số bit `1` liên tiếp ở cuối: `0`, `1`, hoặc `2`. Trạng thái phải ghi đủ thông tin để quyết định những lựa chọn nào còn hợp lệ ở bước tiếp theo.

## 11. Tính đúng đắn của truy hồi: ba điều phải chứng minh

Một truy hồi đếm chỉ đúng khi phép phân rã đối tượng đáp ứng ba điều kiện:

1. **Đầy đủ:** mọi đối tượng hợp lệ đều thuộc ít nhất một trường hợp được liệt kê.
2. **Rời nhau:** một đối tượng không thuộc hai trường hợp khác nhau cùng lúc, trừ khi ta có quy tắc loại trừ phần giao.
3. **Tương ứng chính xác:** mỗi trường hợp được ghép một-một với các cấu trúc con đã nêu, hoặc có số cách tạo đúng bằng tích/tổng đang dùng.

Ví dụ với chuỗi không có hai bit `1` liên tiếp, phân loại theo bit cuối là đầy đủ vì bit cuối luôn là `0` hoặc `1`; hai trường hợp rời nhau vì một chuỗi không thể đồng thời kết thúc bằng cả hai bit. Trong trường hợp kết thúc bằng `1`, điều kiện bit trước phải là `0` cho phép bỏ hậu tố `01` và thu được duy nhất chuỗi hợp lệ độ dài `n−2`.

Nếu chỉ viết truy hồi mà không giải thích phép phân rã, ta chưa chứng minh được công thức đếm.

## 12. Điều kiện đầu và quy ước đối tượng rỗng

Truy hồi thường chỉ áp dụng từ một kích thước nhất định, vì vậy cần xác định giá trị ban đầu.

Ví dụ:

- `a₀=1` khi đối tượng kích thước `0` là cấu trúc rỗng duy nhất.
- `a₀=0` nếu bài toán yêu cầu một đối tượng không thể tồn tại ở kích thước `0`.
- Với truy hồi bậc `k`, thường cần ít nhất `k` giá trị đầu.

Quy ước đếm một đối tượng rỗng là `1` rất phổ biến vì nó là cách duy nhất để ghép một cấu trúc mà không thêm thành phần nào. Tuy nhiên, không được áp dụng máy móc: phải xem đối tượng rỗng có thuộc định nghĩa bài toán hay không.

Trong truy hồi Catalan, `C₀=1` vì đường Dyck rỗng và cây không có nút trong đều là cấu trúc hợp lệ duy nhất. Trong bài toán đếm tập con, tập rỗng là một tập con nên `s₀=1`.

## 13. Từ truy hồi đến thuật toán quy hoạch động

Khi truy hồi biểu diễn số lượng cấu trúc nhỏ hơn, ta có thể tính các giá trị theo thứ tự tăng dần kích thước. Đây là nền tảng của quy hoạch động:

```python
def count_no_adjacent_ones(n):
    if n == 0:
        return 1
    if n == 1:
        return 2

    a0, a1 = 1, 2
    for _ in range(2, n + 1):
        a0, a1 = a1, a0 + a1
    return a1
```

Thuật toán dùng `O(n)` phép cộng số nguyên và `O(1)` biến lưu trữ phụ trợ. Nếu số đếm rất lớn, chi phí bit của phép cộng cũng cần được tính khi phân tích chính xác.

Với truy hồi Catalan:

```python
def catalan(n):
    c = [0] * (n + 1)
    c[0] = 1
    for size in range(1, n + 1):
        c[size] = sum(
            c[k] * c[size - 1 - k]
            for k in range(size)
        )
    return c[n]
```

Thuật toán trực tiếp này cần `O(n²)` phép toán số học để tính tất cả `C₀,...,Cₙ`, chưa kể chi phí biểu diễn các số nguyên tăng theo `n`.

Điều quan trọng là truy hồi cho biết quan hệ phụ thuộc giữa các giá trị; thứ tự tính toán và cách lưu kết quả quyết định hiệu quả của thuật toán.

## 14. Khi cấu trúc có trọng số hoặc nhiều loại thành phần

Ta có thể đếm không chỉ số đối tượng mà cả tổng trọng số của chúng. Nếu mỗi đối tượng `x` có trọng số `w(x)`, đặt:

```text
Wₙ = Σ_{x∈Cₙ} w(x)
```

Nếu phân rã `Cₙ` thành các trường hợp rời nhau, tổng trọng số cũng được phân rã thành tổng trên các trường hợp. Nếu trọng số của một đối tượng ghép là tích trọng số các thành phần, phép ghép độc lập tạo ra tích của các tổng.

Ví dụ, nếu mỗi bit `1` có trọng số `u` và mỗi bit `0` có trọng số `v`, tổng trọng số của mọi chuỗi nhị phân độ dài `n` thỏa truy hồi:

```text
Wₙ = (u + v)Wₙ₋₁
W₀ = 1
```

vì bit cuối có hai lựa chọn rời nhau: thêm `0` với trọng số `v`, hoặc thêm `1` với trọng số `u`. Suy ra `Wₙ=(u+v)ⁿ`.

Với điều kiện cấm mẫu con, có thể xây dựng truy hồi có trạng thái và gắn trọng số cho từng chuyển trạng thái. Cách này xuất hiện trong đếm chuỗi, phân tích xác suất và mô hình hóa tự động hữu hạn.

## 15. Truy hồi không nhất thiết tuyến tính hoặc bậc thấp

Không phải mọi phân rã tổ hợp đều tạo truy hồi tuyến tính với một vài số hạng trước.

- Truy hồi Fibonacci `aₙ=aₙ₋₁+aₙ₋₂` là tuyến tính và có bậc `2`.
- Truy hồi Catalan `Cₙ=Σ CₖCₙ₋₁₋ₖ` là phi tuyến theo các số hạng vì có tích và tổng trên nhiều chỉ số.
- Truy hồi có trạng thái có thể là một hệ nhiều phương trình liên kết.
- Nếu đối tượng con có kích thước khác nhau tùy lựa chọn, cận tổng phải chạy trên mọi kích thước hợp lệ.

Chọn dạng truy hồi dựa trên cấu trúc thực tế. Ép một cấu trúc có nhiều cách phân rã vào công thức một bước đơn giản có thể làm mất trường hợp hoặc đếm trùng.

## 16. Những lỗi thường gặp

1. **Không xác định rõ đối tượng được đếm:** thiếu định nghĩa kích thước hoặc điều kiện hợp lệ khiến truy hồi mơ hồ.
2. **Phân loại không đầy đủ:** bỏ sót một cách bắt đầu hoặc một trường hợp biên.
3. **Các trường hợp không rời nhau:** cùng một đối tượng bị đếm nhiều lần.
4. **Dùng phép nhân khi hai thành phần không độc lập:** tích `|B||C|` chỉ đúng khi mỗi cặp thành phần tạo đúng một đối tượng hợp lệ.
5. **Bỏ quên thứ tự:** composition `1+2` và `2+1` là hai đối tượng khác nhau.
6. **Bỏ quên điều kiện biên:** truy hồi không xác định duy nhất dãy nếu thiếu giá trị đầu cần thiết.
7. **Xử lý sai cấu trúc rỗng:** giá trị `a₀` phụ thuộc định nghĩa đối tượng, không phải lúc nào cũng tự động bằng `1`.
8. **Dùng trạng thái chưa đủ:** nếu điều kiện hợp lệ phụ thuộc vào hậu tố, cần ghi nhớ đủ thông tin về hậu tố đó.
9. **Nhầm truy hồi đếm với truy hồi thời gian:** số cấu trúc và số phép toán để tính số cấu trúc là hai đại lượng khác nhau.
10. **Chỉ kiểm tra vài giá trị đầu:** ví dụ số giúp phát hiện lỗi nhưng không thay thế chứng minh phân rã.

## 17. Quy trình xây dựng truy hồi từ cấu trúc

1. Xác định tập `Aₙ` và chính xác kích thước `n` có nghĩa gì.
2. Chọn một đặc điểm có thể phân loại mọi đối tượng, chẳng hạn phần tử đầu/cuối, vị trí đặc biệt hoặc thành phần gốc.
3. Chia thành các trường hợp rời nhau và bao phủ toàn bộ đối tượng.
4. Mô tả phép biến đổi từ mỗi trường hợp về một hoặc nhiều đối tượng nhỏ hơn.
5. Kiểm tra phép biến đổi có thể đảo ngược để bảo đảm không mất thông tin và không đếm trùng.
6. Dùng quy tắc cộng cho các trường hợp rời nhau và quy tắc nhân cho các lựa chọn độc lập.
7. Viết truy hồi với miền chỉ số rõ ràng.
8. Xác định điều kiện đầu và quy ước cho cấu trúc rỗng.
9. Kiểm tra các giá trị nhỏ bằng liệt kê trực tiếp.
10. Chọn cách tính: đệ quy có ghi nhớ, quy hoạch động, ma trận hoặc hàm sinh tùy cấu trúc truy hồi.

## 18. Tự kiểm tra

1. Nếu `Aₙ` được phân hoạch thành hai trường hợp rời nhau `Bₙ` và `Cₙ`, công thức đếm là gì? Đáp án: `|Aₙ|=|Bₙ|+|Cₙ|`.
2. Khi nào số cách ghép hai thành phần là tích `|B||C|`? Khi mỗi cặp `(b,c)` tạo đúng một đối tượng hợp lệ và mọi đối tượng được tạo theo cách đó.
3. Vì sao số chuỗi nhị phân độ dài `n` thỏa `aₙ=2aₙ₋₁`? Vì phân loại theo bit cuối `0` hoặc `1`, hai trường hợp có cùng số chuỗi độ dài `n−1`.
4. Truy hồi số tập con có đúng `k` phần tử là gì? Đáp án: `c(n,k)=c(n−1,k)+c(n−1,k−1)`.
5. Vì sao chuỗi không có hai bit `1` liên tiếp thỏa `aₙ=aₙ₋₁+aₙ₋₂`? Kết thúc bằng `0` cho phần trước dài `n−1`; kết thúc bằng `1` buộc có hậu tố `01` và phần trước dài `n−2`.
6. Truy hồi Catalan xuất hiện từ phân rã nào? Đáp án: đường Dyck không rỗng có dạng `U P D Q`, với `P`, `Q` là hai đường Dyck nhỏ hơn.
7. Vì sao phải chứng minh các trường hợp rời nhau? Để mỗi đối tượng được tính đúng một lần.
8. Khi nào cần nhiều trạng thái? Khi kích thước hiện tại chưa đủ để xác định những lựa chọn hợp lệ tiếp theo; cần ghi nhớ thêm thông tin như hậu tố hoặc trạng thái biên.
9. Truy hồi Catalan có tuyến tính không? Không theo dạng tuyến tính thông thường, vì công thức chứa tích `CₖCₙ₋₁₋ₖ`.
10. Điều kiện đầu có vai trò gì? Chúng xác định giá trị cho các cấu trúc nhỏ nhất và làm cho truy hồi xác định duy nhất dãy đếm.

Xây dựng truy hồi từ cấu trúc tổ hợp là quá trình mô tả cách một đối tượng được tạo từ những thành phần nhỏ hơn. Hãy định nghĩa đối tượng, phân rã thành các trường hợp rời nhau, kiểm tra phép ghép có một-một và xác định điều kiện đầu. Khi các bước đó rõ ràng, truy hồi không còn là công thức đoán trước mà trở thành hệ quả trực tiếp của cấu trúc đang đếm.
