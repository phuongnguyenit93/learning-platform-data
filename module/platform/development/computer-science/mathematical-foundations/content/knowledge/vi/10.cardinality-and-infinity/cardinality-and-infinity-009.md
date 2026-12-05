# Tính vô hạn và sự khác biệt giữa vô hạn với hữu hạn rất lớn

Trong module **Computer Science Mathematical Foundations**, lực lượng tập hợp giúp đo số phần tử của một miền dữ liệu, còn khái niệm vô hạn giúp mô tả những miền không thể đếm hết bằng bất kỳ số tự nhiên hữu hạn nào. Một tập có hàng tỷ tỷ phần tử vẫn là hữu hạn nếu số phần tử của nó là một số tự nhiên xác định. Ngược lại, tập số tự nhiên là vô hạn vì không tồn tại một số tự nhiên nào có thể đếm hết mọi phần tử của tập. Phân biệt này quan trọng khi mô hình hóa không gian trạng thái, miền đầu vào và giới hạn của thuật toán.

## 1. Lực lượng của tập hợp

**Lực lượng** (cardinality) của một tập hợp `A`, ký hiệu `|A|`, là số phần tử của tập đó khi tập hữu hạn. Ví dụ:

```text
A = {a, b, c}
|A| = 3
```

Hai tập hữu hạn có cùng lực lượng nếu có thể ghép từng phần tử của tập này với đúng một phần tử của tập kia và không bỏ sót phần tử nào. Cách ghép đó là một **song ánh** (bijection): một hàm vừa đơn ánh (không ghép hai phần tử khác nhau vào cùng một phần tử), vừa toàn ánh (mọi phần tử ở tập đích đều được ghép tới).

Ví dụ, `A = {a, b, c}` và `B = {10, 20, 30}` có cùng lực lượng vì có song ánh:

```text
a ↔ 10
b ↔ 20
c ↔ 30
```

Với tập hữu hạn, lực lượng luôn là một số nguyên không âm. Tập rỗng có lực lượng `0`; một tập có đúng `n` phần tử có lực lượng `n`.

## 2. Tập hữu hạn rất lớn vẫn là hữu hạn

Một tập là **hữu hạn** nếu tồn tại số tự nhiên `n` sao cho tập đó có thể được ghép một-một với `{0, 1, ..., n - 1}`. Nếu có thể đếm các phần tử và dừng sau đúng `n` bước với một `n` cố định, tập đó hữu hạn.

Ví dụ:

- Tập tất cả mã PIN gồm đúng 6 chữ số có `10^6` phần tử nếu cho phép số `0` ở đầu.
- Tập tất cả chuỗi nhị phân độ dài `100` có `2^100` phần tử.
- Tập tất cả cấu hình của một bảng có `100` ô, mỗi ô chỉ có hai trạng thái, có `2^100` cấu hình.

Các con số này cực kỳ lớn, nhưng mỗi số vẫn là một số tự nhiên hữu hạn. Có một giá trị cụ thể làm giới hạn số phần tử và về mặt toán học, ta có thể đánh số tất cả phần tử từ `0` đến `n - 1`.

Điểm cốt yếu không phải tập lớn đến mức nào hoặc máy tính có đủ thời gian để duyệt hết hay không. Câu hỏi là có tồn tại một số tự nhiên hữu hạn `n` đếm chính xác mọi phần tử của tập hay không.

### 2.1. Không có số tự nhiên lớn nhất

Với mọi số tự nhiên `n`, số `n + 1` vẫn là số tự nhiên và lớn hơn `n`. Vì vậy không có số tự nhiên lớn nhất:

```text
∀n ∈ ℕ, ∃m ∈ ℕ sao cho m > n
```

Điều này không có nghĩa một số cụ thể như `10^100` là vô hạn. Nó chỉ nói rằng dù chọn một số hữu hạn lớn đến đâu, ta vẫn có thể tìm một số tự nhiên hữu hạn lớn hơn nó.

## 3. Khi nào một tập là vô hạn?

Một tập là **vô hạn** nếu không hữu hạn. Nói cách khác, không tồn tại số tự nhiên hữu hạn `n` nào có thể đếm hết các phần tử của tập.

Ví dụ cơ bản là tập số tự nhiên:

```text
ℕ = {0, 1, 2, 3, ...}
```

Với bất kỳ `n` nào, tập `ℕ` vẫn có phần tử `n + 1` chưa được bao gồm trong danh sách `0` đến `n`. Không có điểm kết thúc cho việc đếm.

Các tập sau cũng vô hạn:

- `ℤ`: tập số nguyên âm, số `0` và số nguyên dương.
- `ℚ`: tập số hữu tỉ.
- `ℝ`: tập số thực.
- Tập mọi chuỗi hữu hạn trên một bảng chữ cái có ít nhất hai ký hiệu.

Ba tập `ℕ`, `ℤ`, `ℚ` đều vô hạn đếm được; tập `ℝ` là vô hạn không đếm được. Phần sau giải thích sự khác biệt giữa hai kiểu vô hạn này.

## 4. Cách nhận biết vô hạn bằng lập luận

Để chứng minh một tập vô hạn, ta thường giả sử tập đó hữu hạn rồi dẫn đến mâu thuẫn, hoặc xây dựng một cách cho thấy luôn còn phần tử mới.

### 4.1. Chứng minh tập số tự nhiên vô hạn

Giả sử `ℕ` hữu hạn. Khi đó phải tồn tại một số tự nhiên lớn nhất `m`. Nhưng `m + 1` cũng thuộc `ℕ` và lớn hơn `m`, mâu thuẫn với giả thiết `m` là lớn nhất. Do đó `ℕ` vô hạn.

### 4.2. Tập con vô hạn

Nếu `A` là tập vô hạn và `A ⊆ B`, thì `B` cũng vô hạn. Thật vậy, nếu `B` hữu hạn thì mọi tập con của `B` đều hữu hạn; khi đó `A` phải hữu hạn, trái với giả thiết.

Ví dụ, tập các số chẵn không âm là tập con của `ℕ` và có vô hạn phần tử, nên tập số tự nhiên cũng vô hạn.

### 4.3. Hợp hữu hạn của các tập hữu hạn

Hợp của hữu hạn tập hữu hạn luôn hữu hạn. Nếu `A` có `m` phần tử và `B` có `n` phần tử thì:

```text
|A ∪ B| ≤ m + n
```

Dấu bằng xảy ra khi `A` và `B` rời nhau. Nếu hai tập có phần tử chung, hợp có ít phần tử hơn tổng hai lực lượng. Mở rộng bằng quy nạp, hợp của `k` tập hữu hạn vẫn hữu hạn khi `k` hữu hạn.

Ngược lại, hợp của một họ vô hạn các tập hữu hạn có thể là vô hạn. Chẳng hạn:

```text
A_n = {n}, với n ∈ ℕ
⋃_{n∈ℕ} A_n = ℕ
```

Mỗi `A_n` chỉ có một phần tử, nhưng hợp của vô hạn tập đơn phần tử này là tập số tự nhiên vô hạn.

## 5. Vô hạn đếm được và vô hạn không đếm được

Không phải mọi tập vô hạn đều có cùng một lực lượng. Để so sánh lực lượng của các tập vô hạn, ta dùng song ánh.

**Vô hạn đếm được** (countably infinite): một tập có thể ghép song ánh với `ℕ`. Có thể hình dung các phần tử được liệt kê thành một danh sách:

```text
a₀, a₁, a₂, a₃, ...
```

Mỗi phần tử xuất hiện ở một vị trí hữu hạn nào đó trong danh sách.

**Không đếm được** (uncountable): không tồn tại song ánh giữa tập đó và `ℕ`; không thể liệt kê toàn bộ phần tử theo một danh sách đánh số tự nhiên mà không bỏ sót.

### 5.1. Số tự nhiên và số chẵn có cùng lực lượng

Tập số chẵn không âm:

```text
E = {0, 2, 4, 6, ...}
```

là tập con thực sự của `ℕ`, nhưng có song ánh với `ℕ` qua hàm:

```text
f: ℕ → E
f(n) = 2n
```

Hàm này đơn ánh vì `2a = 2b` kéo theo `a = b`; toàn ánh vì mọi số chẵn không âm đều có dạng `2n`. Do đó `ℕ` và `E` có cùng lực lượng, thường ký hiệu là `ℵ₀` (aleph-null).

Đây là một khác biệt quan trọng giữa tập hữu hạn và tập vô hạn. Với tập hữu hạn, một tập con thực sự luôn có ít phần tử hơn tập ban đầu. Với tập vô hạn, một tập con thực sự vẫn có thể có cùng lực lượng với tập ban đầu.

### 5.2. Số nguyên cũng đếm được

Có thể liệt kê số nguyên theo thứ tự:

```text
0, 1, -1, 2, -2, 3, -3, ...
```

Mỗi số nguyên xuất hiện ở một vị trí hữu hạn, nên `ℤ` đếm được. Dù `ℤ` chứa cả số âm lẫn số dương, nó vẫn có cùng lực lượng với `ℕ`.

### 5.3. Số thực không đếm được

Tập số thực `ℝ` không đếm được. Một cách chứng minh nổi tiếng là lập luận đường chéo Cantor trên các số thực trong khoảng `(0, 1)`.

Giả sử có thể liệt kê tất cả các số thực trong khoảng đó:

```text
r₁ = 0.a₁₁a₁₂a₁₃...
r₂ = 0.a₂₁a₂₂a₂₃...
r₃ = 0.a₃₁a₃₂a₃₃...
...
```

Ta xây dựng một số `r = 0.b₁b₂b₃...` sao cho chữ số `bₙ` khác chữ số thứ `n` của `rₙ` (chọn quy tắc tạo chữ số để tránh cách biểu diễn thập phân kép như `0.4999... = 0.5000...`). Khi đó `r` khác `r₁` ở chữ số đầu, khác `r₂` ở chữ số thứ hai, và tổng quát khác `rₙ` ở chữ số thứ `n`. Vì vậy `r` không có trong danh sách, mâu thuẫn với giả sử danh sách chứa mọi số thực trong `(0, 1)`. Do đó khoảng `(0, 1)`, và suy ra `ℝ`, không đếm được.

Như vậy có ít nhất hai mức lực lượng vô hạn khác nhau: vô hạn đếm được và vô hạn không đếm được.

## 6. Vô hạn tiềm năng và vô hạn thực tại

Trong một số bài toán, cần phân biệt hai cách nói về vô hạn:

- **Vô hạn tiềm năng (potential infinity):** một quá trình có thể tiếp tục mà không có bước cuối được xác định trước. Ví dụ, với mỗi số tự nhiên `n`, ta luôn có thể tạo `n + 1`.
- **Vô hạn thực tại (actual infinity):** xem toàn bộ một tập vô hạn như một đối tượng toán học hoàn chỉnh, chẳng hạn tập `ℕ` chứa tất cả số tự nhiên.

Trong toán học hiện đại, các tập như `ℕ`, `ℤ` và `ℝ` được nghiên cứu như những đối tượng hoàn chỉnh. Khi lập trình, ta thường chỉ tạo ra một số hữu hạn phần tử tại mỗi thời điểm, dù quy tắc sinh phần tử có thể tiếp tục không giới hạn.

Ví dụ, một vòng lặp `while` có điều kiện không bao giờ trở thành sai có thể chạy vô hạn. Mỗi thời điểm thực thi chỉ có một số hữu hạn bước đã diễn ra; “vô hạn” mô tả việc không tồn tại thời điểm kết thúc hữu hạn.

## 7. Vô hạn không phải là một số thực rất lớn

Ký hiệu `∞` thường dùng để biểu diễn ý niệm vô hạn hoặc hành vi tăng không bị chặn, nhưng `∞` không phải một số thực thông thường. Không thể thay `∞` bằng một số rất lớn rồi áp dụng mọi quy tắc đại số của số thực.

Ví dụ:

- Với mọi số thực hữu hạn `M`, vẫn có số thực `M + 1` lớn hơn `M`.
- Không có số thực hữu hạn nào bằng `∞`.
- Biểu thức `∞ - ∞` không được xác định như phép trừ số thực; trong giới hạn, dạng này là dạng vô định và cần phân tích thêm.

Trong giải tích, ký hiệu `x → ∞` thường có nghĩa `x` tăng vượt mọi ngưỡng hữu hạn, không có nghĩa `x` tiến đến một số thực tên là vô hạn.

Ví dụ:

```text
lim_{n→∞} 1/n = 0
```

Ý nghĩa là với mọi `ε > 0`, có thể chọn một số tự nhiên `N` sao cho `n ≥ N` thì `1/n < ε`. Mỗi `n` vẫn hữu hạn; giới hạn mô tả hành vi khi `n` tăng không bị chặn.

## 8. Hữu hạn rất lớn trong khoa học máy tính

Trong khoa học máy tính, nhiều không gian tìm kiếm có kích thước tăng rất nhanh theo đầu vào. Điều này dễ khiến ta gọi nhầm chúng là vô hạn, dù về mặt toán học chúng vẫn hữu hạn.

### 8.1. Không gian bit

Một chuỗi bit độ dài `n` có đúng:

```text
2^n
```

khả năng khác nhau, vì mỗi vị trí có hai lựa chọn độc lập. Với `n = 128`, không gian có `2^128` chuỗi. Đây là số hữu hạn nhưng cực lớn.

Với mỗi `n` hữu hạn, tập chuỗi bit độ dài `n` là hữu hạn. Tập tất cả chuỗi bit có độ dài hữu hạn lại là vô hạn đếm được:

```text
{ε} ∪ {0, 1} ∪ {00, 01, 10, 11} ∪ ...
```

`ε` là chuỗi rỗng. Ta có thể liệt kê các chuỗi theo độ dài tăng dần và thứ tự từ điển trong từng độ dài, nên toàn bộ tập chuỗi hữu hạn trên bảng chữ cái hữu hạn là đếm được.

Ngược lại, tập mọi chuỗi bit vô hạn là không đếm được; nó tương ứng với các dãy vô hạn gồm hai lựa chọn và có thể chứng minh bằng lập luận đường chéo.

### 8.2. Không gian trạng thái

Một hệ thống có `n` biến Boolean có tối đa `2^n` trạng thái. Với bất kỳ `n` hữu hạn nào, không gian trạng thái đó hữu hạn. Tuy nhiên, số trạng thái có thể lớn đến mức việc duyệt hết không khả thi.

Đây là hiện tượng **bùng nổ trạng thái** (state-space explosion): khó khăn đến từ tốc độ tăng rất nhanh của một không gian hữu hạn, không phải vì không gian đó vô hạn.

Ví dụ, thêm một biến Boolean độc lập sẽ nhân đôi số trạng thái. Nếu tăng từ `n` lên `n + 1` biến, số trạng thái tăng từ `2^n` lên `2^(n+1) = 2 × 2^n`.

### 8.3. Độ phức tạp thuật toán

Phân tích độ phức tạp thường xét một họ đầu vào có kích thước `n`. Mỗi đầu vào cụ thể có độ dài hữu hạn, nhưng `n` được phép tăng tùy ý trong mô hình toán học.

- `O(n)`: số thao tác tăng tuyến tính theo kích thước đầu vào.
- `O(2^n)`: số thao tác tăng theo hàm mũ; với `n` vừa phải đã có thể rất lớn.
- Một thuật toán có thể không kết thúc trên một số đầu vào; đó là vấn đề tính dừng, khác với việc một tập đầu vào có lực lượng vô hạn.

Không nên nói một thuật toán `O(2^n)` là “chạy vô hạn”. Với mỗi `n` hữu hạn, cận `2^n` vẫn hữu hạn; thuật toán chỉ có thể quá chậm để thực hiện trong giới hạn tài nguyên thực tế.

## 9. Giới hạn của máy tính và mô hình toán học

Máy tính vật lý có bộ nhớ, thời gian và kiểu số hữu hạn. Một kiểu số nguyên có độ rộng cố định chỉ biểu diễn một tập hữu hạn giá trị, dù giá trị lớn nhất có thể rất lớn.

Ví dụ, số nguyên có dấu 64 bit theo biểu diễn bù hai có miền:

```text
-2^63 đến 2^63 - 1
```

Miền này có đúng `2^64` giá trị và là hữu hạn. Nếu phép tính vượt miền, chương trình có thể tràn số, báo lỗi hoặc cho kết quả theo quy tắc của ngôn ngữ và kiểu dữ liệu.

Trong lý thuyết thuật toán, ta thường mô hình hóa số nguyên có độ lớn không giới hạn hoặc bộ nhớ có thể mở rộng để nghiên cứu hành vi tổng quát. Đây là mô hình trừu tượng hữu ích, không có nghĩa một máy tính vật lý thực sự có bộ nhớ vô hạn.

Cũng cần phân biệt:

- **Miền giá trị của kiểu dữ liệu:** có thể hữu hạn, như số nguyên 32 bit.
- **Miền toán học của biến:** có thể là `ℤ` hoặc `ℕ`, vô hạn.
- **Tập giá trị một lần chạy thực tế sử dụng:** luôn bị giới hạn bởi thời gian, bộ nhớ và môi trường thực thi.

## 10. So sánh hữu hạn rất lớn và vô hạn

| Tiêu chí | Hữu hạn rất lớn | Vô hạn |
|---|---|---|
| Lực lượng | Một số tự nhiên `n` xác định | Không bằng bất kỳ số tự nhiên hữu hạn nào |
| Có phần tử cuối trong một cách liệt kê phù hợp? | Có thể đánh số từ `0` đến `n - 1` | Không có phần tử cuối trong một liệt kê song ánh với `ℕ` |
| Có thể còn phần tử ngoài một danh sách hữu hạn bất kỳ? | Có thể nếu danh sách chưa liệt kê hết; sau khi liệt kê đủ thì không | Luôn còn phần tử ngoài mọi danh sách hữu hạn |
| Ví dụ | Mọi chuỗi bit độ dài 128 | Tập tất cả chuỗi bit hữu hạn |
| Khó khăn tính toán | Có thể không đủ tài nguyên để duyệt hết | Không thể duyệt hết bằng một quá trình hữu hạn |

Cần lưu ý: một tập vô hạn đếm được có thể được liệt kê theo `ℕ`, nhưng không thể hoàn tất danh sách đó trong một số hữu hạn bước. Một tập vô hạn không đếm được thậm chí không thể liệt kê đầy đủ theo cách đánh số tự nhiên.

## 11. Những lỗi thường gặp

1. **Gọi số rất lớn là vô hạn:** `10^100`, `2^1000` hay số nguyên lớn nhất của một kiểu máy đều hữu hạn.
2. **Nhầm không có giới hạn trên với một giá trị vô hạn:** việc với mọi `n` có `n + 1` không biến bất kỳ `n` cụ thể nào thành vô hạn.
3. **Cho rằng mọi tập vô hạn có cùng lực lượng:** `ℕ` đếm được, còn `ℝ` không đếm được.
4. **Cho rằng tập con thực sự luôn ít phần tử hơn:** điều này đúng với tập hữu hạn, nhưng không đúng với tập vô hạn; `2ℕ` là tập con thực sự của `ℕ` và có cùng lực lượng.
5. **Coi `∞` là số thực:** ký hiệu này biểu diễn hành vi hoặc khái niệm vô hạn, không phải phần tử của `ℝ`.
6. **Nhầm tăng trưởng nhanh với vô hạn:** `2^n` rất lớn khi `n` lớn, nhưng hữu hạn với mỗi `n` hữu hạn.
7. **Nhầm miền đầu vào vô hạn với một đầu vào vô hạn:** một thuật toán có thể nhận mọi chuỗi hữu hạn; tập tất cả đầu vào là vô hạn nhưng từng chuỗi cụ thể vẫn hữu hạn.
8. **Bỏ qua mô hình tính toán:** máy thực tế có tài nguyên hữu hạn, còn mô hình lý thuyết có thể giả định miền số hoặc bộ nhớ không bị chặn.

## 12. Tự kiểm tra

1. Một tập có `2^500` phần tử là hữu hạn hay vô hạn? Đáp án: hữu hạn, vì `2^500` là một số tự nhiên xác định.
2. Vì sao tập số tự nhiên vô hạn? Vì với mọi số tự nhiên `n`, số `n + 1` vẫn thuộc tập và lớn hơn `n`.
3. `ℕ` và tập số chẵn không âm có cùng lực lượng không? Có, qua song ánh `f(n) = 2n`.
4. Tập số thực trong `(0, 1)` đếm được không? Không; lập luận đường chéo Cantor chứng minh không thể liệt kê hết.
5. Không gian trạng thái của `n` biến Boolean có bao nhiêu trạng thái? `2^n`, hữu hạn khi `n` hữu hạn.
6. Vì sao `O(2^n)` không có nghĩa thuật toán chạy vô hạn? Vì với mỗi đầu vào có kích thước hữu hạn `n`, cận `2^n` vẫn hữu hạn.
7. `∞ - ∞` có phải phép trừ số thực hợp lệ không? Không; đây là dạng vô định trong ngữ cảnh giới hạn.
8. Kiểu số nguyên 64 bit có miền hữu hạn hay vô hạn? Hữu hạn, có đúng `2^64` giá trị theo biểu diễn 64 bit.

Phân biệt hữu hạn rất lớn với vô hạn bằng câu hỏi về lực lượng, không bằng cảm giác về độ lớn. Một con số hữu hạn có thể vượt xa khả năng xử lý thực tế, nhưng vẫn có một giá trị đếm chính xác. Tập vô hạn thì không thể được đếm hết bằng bất kỳ số tự nhiên hữu hạn nào; việc hiểu rõ khác biệt này giúp mô hình hóa miền dữ liệu, phân tích thuật toán và đọc các lập luận về lực lượng một cách chính xác.
