# Đổi chỉ số và biến đổi miền lấy tổng

Trong module **Computer Science Mathematical Foundations**, ký hiệu tổng giúp mô tả số lần lặp, tổng chi phí thuật toán, số cách lựa chọn và nhiều đại lượng rời rạc khác. Khi đổi chỉ số hoặc thay miền lấy tổng, ta đang viết lại cùng một tập hợp số hạng theo một cách khác. Muốn phép biến đổi đúng, cần theo dõi đồng thời ba yếu tố: **miền chỉ số**, **biểu thức của số hạng** và **cách mỗi phần tử của miền được ghép với số hạng tương ứng**. Với tổng hữu hạn, một song ánh giữa hai miền chỉ số là cơ sở an toàn để đổi biến; với chuỗi vô hạn, còn phải xét điều kiện hội tụ.

## 1. Ký hiệu tổng và chỉ số giả

Với dãy `(a_k)` và hai số nguyên `m ≤ n`, tổng hữu hạn được viết:

```text
Σ_{k=m}^{n} a_k = a_m + a_{m+1} + ... + a_n
```

`k` là **chỉ số lấy tổng**; nó chạy qua các giá trị nguyên từ `m` đến `n`, kể cả hai đầu mút. `a_k` là số hạng tương ứng với chỉ số `k`.

Chỉ số `k` là biến giả trong ký hiệu tổng: đổi tên nó thành một ký hiệu khác không làm thay đổi tổng, miễn là biểu thức và miền chỉ số được đổi nhất quán.

```text
Σ_{k=1}^{n} k² = Σ_{j=1}^{n} j²
```

Hai tổng trên bằng nhau vì `k` và `j` chỉ là tên gọi của biến chạy. Nhưng nếu đổi tên chỉ số mà không đổi một phần của biểu thức hoặc cận, ta có thể tạo ra một tổng khác.

Theo quy ước, tổng trên miền rỗng bằng `0`. Do đó nếu `m > n` thì:

```text
Σ_{k=m}^{n} a_k = 0
```

Quy ước này hữu ích khi chia miền chỉ số thành các đoạn và khi viết công thức có trường hợp biên.

## 2. Nguyên tắc đổi chỉ số bằng song ánh

Giả sử `I` và `J` là hai tập chỉ số hữu hạn, và `φ: J → I` là một **song ánh**. Với mỗi `j ∈ J`, số hạng mới được lấy từ số hạng cũ có chỉ số `φ(j)`. Khi đó:

```text
Σ_{i∈I} a_i = Σ_{j∈J} a_{φ(j)}
```

Song ánh bảo đảm hai điều:

- Mỗi số hạng cũ được đưa vào tổng mới đúng một lần.
- Không có số hạng mới nào được thêm vào ngoài miền ban đầu.

Đây là nguyên tắc tổng quát đứng sau các phép dịch chỉ số, đảo thứ tự, đổi từ chỉ số bắt đầu bằng `0` sang `1`, hoặc mô tả lại miền bằng một biến khác.

Ví dụ, với `I = {3,4,5,6,7}` và `J = {1,2,3,4,5}`, ánh xạ `φ(j)=j+2` là song ánh. Vì vậy:

```text
Σ_{k=3}^{7} a_k = Σ_{j=1}^{5} a_{j+2}
```

Ta đã dịch chỉ số mà vẫn giữ nguyên năm số hạng.

## 3. Dịch chỉ số (index shift)

### 3.1. Dịch chỉ số về phía trước

Đặt `j = k + c`, với `c` là hằng số nguyên. Khi `k` chạy từ `m` đến `n`, `j` chạy từ `m+c` đến `n+c`, và `k = j-c`. Do đó:

```text
Σ_{k=m}^{n} a_{k+c} = Σ_{j=m+c}^{n+c} a_j
```

Ví dụ:

```text
Σ_{k=0}^{n-1} a_{k+1} = Σ_{j=1}^{n} a_j
```

Vế trái lấy các số hạng `a₁, a₂, ..., aₙ`; vế phải liệt kê đúng các số hạng đó.

### 3.2. Dịch chỉ số về phía sau

Đặt `j = k - c`, nên `k = j + c`. Khi đó:

```text
Σ_{k=m}^{n} a_{k-c} = Σ_{j=m-c}^{n-c} a_j
```

Ví dụ:

```text
Σ_{k=3}^{7} (k-2)²
= Σ_{j=1}^{5} j²
```

Ở đây `j=k-2`; cận dưới đổi từ `3` thành `1`, cận trên đổi từ `7` thành `5`, còn biểu thức `(k-2)²` trở thành `j²`.

### 3.3. Dịch cả miền và số hạng

Cần phân biệt hai dạng:

```text
Σ_{k=m}^{n} a_{k+c} = Σ_{j=m+c}^{n+c} a_j
Σ_{k=m}^{n} a_k     = Σ_{j=m+c}^{n+c} a_{j-c}
```

Dòng đầu đổi chỉ số xuất hiện trong số hạng; dòng sau đổi tên chỉ số để miền được dịch. Hãy viết rõ phép đặt biến và biểu diễn ngược trước khi đổi cận để tránh sai lệch.

## 4. Đảo chiều chỉ số

Với tổng hữu hạn, ta có thể liệt kê cùng các số hạng theo thứ tự ngược lại mà không đổi giá trị tổng. Đặt:

```text
j = m + n - k
k = m + n - j
```

Khi `k=m`, `j=n`; khi `k=n`, `j=m`. Vì vậy:

```text
Σ_{k=m}^{n} a_k = Σ_{j=m}^{n} a_{m+n-j}
```

Ví dụ:

```text
Σ_{k=1}^{4} k · 2^k
= Σ_{j=1}^{4} (5-j) · 2^(5-j)
```

Hai tổng chứa đúng bốn số hạng tương ứng, chỉ khác thứ tự liệt kê.

Đảo chỉ số thường hữu ích khi số hạng phụ thuộc vào khoảng cách đến cận trên, ví dụ `a_{n-k}`, hoặc khi muốn biến một tổng bắt đầu từ `0` thành tổng bắt đầu từ `1`.

## 5. Đổi chỉ số theo bước nhảy

Không phải phép đổi chỉ số nào cũng đưa miền thành một đoạn gồm mọi số nguyên liên tiếp. Nếu đặt `j = ck + d` với `c > 1`, các giá trị `j` chỉ thuộc một cấp số cộng.

```text
Σ_{k=m}^{n} a_{ck+d}
= a_{cm+d} + a_{c(m+1)+d} + ... + a_{cn+d}
```

Ví dụ:

```text
Σ_{k=1}^{4} a_{2k} = a₂ + a₄ + a₆ + a₈
```

Không được viết thành `Σ_{j=2}^{8} a_j`, vì cách viết đó còn thêm `a₃, a₅, a₇`.

Một ứng dụng quen thuộc là tách tổng theo chỉ số chẵn và lẻ:

```text
Σ_{k=0}^{2n-1} a_k
= Σ_{j=0}^{n-1} a_{2j} + Σ_{j=0}^{n-1} a_{2j+1}
```

Hai tập chỉ số `{0,2,...,2n-2}` và `{1,3,...,2n-1}` rời nhau, hợp lại đúng bằng `{0,1,...,2n-1}`. Mỗi chỉ số xuất hiện đúng một lần.

## 6. Tách miền lấy tổng thành các phần rời nhau

Nếu miền chỉ số hữu hạn `I` được phân hoạch thành các tập con đôi một rời nhau `I₁, I₂, ..., I_r`, thì:

```text
I = I₁ ∪ I₂ ∪ ... ∪ I_r
I_p ∩ I_q = ∅ khi p ≠ q
```

và:

```text
Σ_{i∈I} a_i = Σ_{i∈I₁} a_i + Σ_{i∈I₂} a_i + ... + Σ_{i∈I_r} a_i
```

Điều kiện rời nhau bảo đảm không đếm lặp số hạng. Điều kiện hợp bằng `I` bảo đảm không bỏ sót số hạng.

### 6.1. Chia một đoạn thành hai đoạn liền nhau

Với `m ≤ r < n`:

```text
Σ_{k=m}^{n} a_k = Σ_{k=m}^{r} a_k + Σ_{k=r+1}^{n} a_k
```

Ví dụ:

```text
Σ_{k=1}^{10} k = Σ_{k=1}^{4} k + Σ_{k=5}^{10} k
```

Đây là phép chia miền thường dùng trong chứng minh quy nạp, phân tích thuật toán đệ quy và xử lý dữ liệu theo từng khối.

### 6.2. Tách theo tính chẵn lẻ hoặc điều kiện

Miền có thể được tách theo một thuộc tính thay vì một điểm cắt. Chẳng hạn, với `n ≥ 1`:

```text
Σ_{k=1}^{2n} a_k
= Σ_{j=1}^{n} a_{2j-1} + Σ_{j=1}^{n} a_{2j}
```

Ta cũng có thể tách theo điều kiện `P(k)` và phủ định của nó:

```text
Σ_{k∈I} a_k
= Σ_{k∈I, P(k)} a_k + Σ_{k∈I, not P(k)} a_k
```

Ví dụ, tổng chi phí các thao tác có thể tách thành thao tác đọc và thao tác ghi nếu hai nhóm này bao phủ mọi thao tác và mỗi thao tác thuộc đúng một nhóm.

## 7. Ghép các tổng trên những miền khác nhau

Nếu hai miền `A` và `B` rời nhau, có thể ghép hai tổng:

```text
Σ_{i∈A} a_i + Σ_{i∈B} a_i = Σ_{i∈A∪B} a_i
```

Nếu hai miền giao nhau, số hạng thuộc phần giao sẽ bị tính hai lần ở vế trái. Khi muốn ghép, phải trừ phần giao:

```text
Σ_{i∈A} a_i + Σ_{i∈B} a_i
= Σ_{i∈A∪B} a_i + Σ_{i∈A∩B} a_i
```

Do đó:

```text
Σ_{i∈A∪B} a_i
= Σ_{i∈A} a_i + Σ_{i∈B} a_i - Σ_{i∈A∩B} a_i
```

Đây là phiên bản có trọng số của nguyên lý bao hàm và loại trừ cho hai tập.

## 8. Biến đổi tổng lồng nhau

Tổng lồng nhau có nhiều chỉ số. Khi đổi thứ tự lấy tổng, cần giữ nguyên **miền các bộ chỉ số**.

### 8.1. Miền hình chữ nhật

Với miền chỉ số là tích Descartes `{1,...,m} × {1,...,n}`, ta có thể đổi thứ tự hai tổng hữu hạn:

```text
Σ_{i=1}^{m} Σ_{j=1}^{n} a_{i,j}
= Σ_{j=1}^{n} Σ_{i=1}^{m} a_{i,j}
```

Ví dụ, cộng mọi phần tử của ma trận `m × n` có thể thực hiện theo từng hàng hoặc từng cột. Cả hai cách đều lấy đúng mọi cặp `(i,j)` một lần.

### 8.2. Miền tam giác

Với miền `1 ≤ j ≤ i ≤ n`, ta có:

```text
Σ_{i=1}^{n} Σ_{j=1}^{i} a_{i,j}
= Σ_{j=1}^{n} Σ_{i=j}^{n} a_{i,j}
```

Vế trái cố định `i`, rồi cho `j` chạy từ `1` đến `i`. Vế phải cố định `j`, rồi cho `i` chạy từ `j` đến `n`. Cả hai mô tả cùng tập cặp chỉ số:

```text
D = {(i,j) ∈ ℤ² | 1 ≤ j ≤ i ≤ n}
```

Ví dụ với `n=3`, các cặp là:

```text
(1,1), (2,1), (2,2), (3,1), (3,2), (3,3)
```

Đổi thứ tự tổng không có nghĩa chỉ hoán đổi hai ký hiệu `Σ` mà giữ nguyên cận. Phải mô tả lại cận trong của tổng sau theo miền cặp chỉ số.

### 8.3. Ví dụ đếm số cặp

Số cặp số nguyên `(i,j)` thỏa `1 ≤ j ≤ i ≤ n` bằng:

```text
Σ_{i=1}^{n} i = Σ_{j=1}^{n} (n-j+1)
```

Vế trái đếm theo giá trị `i`: khi `i` cố định có `i` lựa chọn cho `j`. Vế phải đếm theo `j`: khi `j` cố định có `n-j+1` lựa chọn cho `i`.

Do đó:

```text
1 + 2 + ... + n = n + (n-1) + ... + 1
                   = n(n+1)/2
```

Đây là ví dụ đếm cùng một tập đối tượng theo hai cách khác nhau.

## 9. Tổng hiệu và tổng rút gọn dạng telescoping

Đổi chỉ số thường giúp các số hạng triệt tiêu. Xét:

```text
S = Σ_{k=1}^{n} (a_k - a_{k-1})
  = Σ_{k=1}^{n} a_k - Σ_{k=1}^{n} a_{k-1}
```

Ở tổng thứ hai, đặt `j=k-1`, nên `j` chạy từ `0` đến `n-1`:

```text
S = Σ_{k=1}^{n} a_k - Σ_{j=0}^{n-1} a_j
  = (a₁ + a₂ + ... + aₙ)
    - (a₀ + a₁ + ... + aₙ₋₁)
  = aₙ - a₀
```

Kiểu tổng này gọi là **tổng khử liên tiếp** (telescoping sum). Nó xuất hiện trong phân tích sai phân, chứng minh công thức tổng, phân tích thuật toán và các phương pháp tính gần đúng.

## 10. Tổng trên miền chỉ số tổng quát

Không phải miền lấy tổng luôn là một đoạn số nguyên. Ta có thể lấy tổng trên một tập hữu hạn bất kỳ:

```text
Σ_{x∈A} f(x)
```

Ví dụ, nếu `A` là tập các đỉnh của một đồ thị, tổng `Σ_{v∈A} degree(v)` là tổng bậc các đỉnh. Nếu thay tên đỉnh bằng một tập chỉ số `J` qua song ánh `φ:J→A`, ta có:

```text
Σ_{v∈A} degree(v) = Σ_{j∈J} degree(φ(j))
```

Nếu ánh xạ chỉ toàn ánh mà không đơn ánh, một phần tử của `A` có thể xuất hiện nhiều lần trong tổng mới. Khi đó phải tính số lần xuất hiện hoặc gom các chỉ số có cùng ảnh; không thể áp dụng công thức song ánh một cách máy móc.

## 11. Tổng vô hạn và điều kiện hội tụ

Với chuỗi vô hạn:

```text
Σ_{k=m}^{∞} a_k
```

ta hiểu là giới hạn của các tổng riêng phần:

```text
S_N = Σ_{k=m}^{N} a_k
Σ_{k=m}^{∞} a_k = lim_{N→∞} S_N
```

Phép đổi chỉ số trong chuỗi vô hạn cần cẩn trọng hơn tổng hữu hạn.

### 11.1. Dịch chỉ số có thể làm xuất hiện hoặc mất số hạng biên

Ví dụ:

```text
Σ_{k=1}^{∞} a_{k+1} = Σ_{j=2}^{∞} a_j
```

Đây không phải là `Σ_{j=1}^{∞} a_j`; số hạng `a₁` không xuất hiện ở vế trái. Nếu chuỗi hội tụ, ta có:

```text
Σ_{k=1}^{∞} a_{k+1} = Σ_{j=1}^{∞} a_j - a₁
```

Phải giữ đúng miền sau khi dịch, đặc biệt là cận đầu và những số hạng bị loại hoặc được thêm vào.

### 11.2. Đổi thứ tự một chuỗi

Với chuỗi hội tụ tuyệt đối, việc hoán vị các số hạng không làm thay đổi tổng. Với chuỗi hội tụ có điều kiện, việc đổi thứ tự có thể làm thay đổi tổng hoặc làm chuỗi phân kỳ. Vì vậy không được áp dụng tùy ý tính chất hoán vị của tổng hữu hạn cho chuỗi vô hạn.

Đối với chuỗi nhiều chỉ số, các định lý đổi thứ tự tổng thường yêu cầu điều kiện như mọi số hạng không âm hoặc tổng trị tuyệt đối hội tụ. Khi chưa chứng minh được điều kiện phù hợp, hãy giữ thứ tự tổng ban đầu.

## 12. Ứng dụng trong phân tích thuật toán

**Đổi chỉ số từ `0` sang `1`.** Một vòng lặp xử lý mảng có thể chạy `i=0,...,n-1`, trong khi công thức toán học thường viết `k=1,...,n`. Phép đặt `k=i+1` giúp so sánh hai cách mô tả mà không bỏ sót phần tử.

**Phân tích thuật toán chia để trị.** Tổng chi phí có thể được tách thành phần xử lý các nhóm con và phần kết hợp. Việc chia miền chỉ số thành các đoạn rời nhau giúp chứng minh tổng chi phí bằng tổng các thành phần.

**Đếm cặp và phép toán lồng nhau.** Đổi thứ tự tổng trên miền tam giác giúp đếm số cặp, số lần lặp hoặc số cạnh được duyệt theo một cách thuận tiện hơn.

**Tính tổng theo lớp tương đương.** Dữ liệu có thể được phân nhóm theo chẵn/lẻ, phần dư modulo `m`, hoặc loại đối tượng. Tách miền theo các lớp rời nhau giúp tính tổng từng nhóm rồi ghép lại.

**Tối ưu xử lý song song.** Khi miền tổng được phân hoạch thành các khối rời nhau và phép gộp kết hợp, có thể tính tổng từng khối độc lập rồi gộp các kết quả. Nếu phép gộp không giao hoán, vẫn phải chú ý thứ tự ghép.

## 13. Quy trình đổi chỉ số an toàn

Khi biến đổi một tổng, hãy thực hiện tuần tự:

1. Ghi miền chỉ số ban đầu, bao gồm cả cận và bước nhảy.
2. Đặt biến mới bằng một công thức rõ ràng, ví dụ `j=k-c`.
3. Giải ngược để biểu diễn chỉ số cũ theo chỉ số mới.
4. Tính lại cận dưới, cận trên và bước nhảy của miền mới.
5. Thay chỉ số cũ trong toàn bộ số hạng bằng biểu thức theo chỉ số mới.
6. Kiểm tra ánh xạ có một-một và phủ hết miền cần lấy tổng không.
7. Nếu tách miền, kiểm tra các phần rời nhau và hợp của chúng có bằng miền ban đầu không.
8. Nếu đổi thứ tự tổng lồng nhau, viết rõ tập các bộ chỉ số trước và sau.
9. Nếu là chuỗi vô hạn, kiểm tra hội tụ và các số hạng biên trước khi đổi chỉ số hoặc thứ tự.

## 14. Những lỗi thường gặp

1. **Chỉ đổi biến trong số hạng mà quên đổi cận:** điều này làm tổng mới lấy sai miền.
2. **Đổi cận nhưng không đổi biểu thức:** số hạng mới không còn tương ứng với số hạng cũ.
3. **Sai một đơn vị ở cận:** các tổng từ `1` đến `n` và từ `0` đến `n-1` có cùng số lượng phần tử nhưng không cùng chỉ số.
4. **Bỏ qua bước nhảy:** `a₂+a₄+a₆` không bằng tổng mọi `a_j` từ `j=2` đến `6`.
5. **Tách miền có phần giao:** phần tử ở giao bị tính hai lần.
6. **Tách miền nhưng bỏ sót phần tử:** hợp các miền con phải phủ hết miền ban đầu.
7. **Đổi thứ tự tổng lồng nhau mà giữ nguyên cận:** với miền tam giác, cận trong phụ thuộc chỉ số ngoài.
8. **Dùng ánh xạ nhiều-một như song ánh:** một số hạng có thể bị lặp hoặc bị đếm thiếu.
9. **Tùy ý đổi thứ tự chuỗi vô hạn:** chuỗi hội tụ có điều kiện không có tính bất biến tổng dưới mọi hoán vị.
10. **Quên số hạng biên khi dịch chuỗi:** dịch cận của chuỗi vô hạn có thể loại hoặc thêm một số hữu hạn số hạng.

## 15. Tự kiểm tra

1. Trong `Σ_{k=1}^{n} a_k`, chỉ số `k` có vai trò gì? Đáp án: biến giả chạy qua miền chỉ số từ `1` đến `n`.
2. Nếu đặt `j=k+2`, cận `k=3,...,7` trở thành gì? Đáp án: `j=5,...,9`, và phải thay `k=j-2` trong số hạng.
3. `Σ_{k=1}^{4} a_{2k}` gồm những số hạng nào? Đáp án: `a₂+a₄+a₆+a₈`.
4. Vì sao có thể tách tổng theo chỉ số chẵn và lẻ? Vì hai tập chỉ số rời nhau và hợp của chúng là toàn bộ miền ban đầu.
5. Khi nào có thể ghép hai tổng thành tổng trên hợp hai miền mà không hiệu chỉnh? Khi hai miền rời nhau.
6. Khi đổi thứ tự tổng trên miền `1≤j≤i≤n`, cận mới là gì? Đáp án: `j=1,...,n`, rồi `i=j,...,n`.
7. Tổng `Σ_{k=1}^{n}(a_k-a_{k-1})` rút gọn thành gì? Đáp án: `a_n-a_0`.
8. Vì sao không thể tùy ý hoán vị chuỗi hội tụ có điều kiện? Vì phép đổi thứ tự có thể làm thay đổi tổng hoặc tính hội tụ.
9. Đổi chỉ số bằng song ánh bảo đảm điều gì? Mỗi số hạng của miền cũ xuất hiện đúng một lần và không thêm số hạng ngoài miền.

Đổi chỉ số và biến đổi miền lấy tổng là thao tác bảo toàn tập hợp số hạng, không chỉ là thay tên biến. Hãy luôn xác định miền, ánh xạ giữa các chỉ số và biểu thức số hạng; với tổng hữu hạn, kiểm tra song ánh hoặc phân hoạch; với chuỗi vô hạn, kiểm tra thêm hội tụ và số hạng biên. Cách làm này giúp biến đổi công thức chính xác trong chứng minh và phân tích thuật toán.
