# Truy hồi tuyến tính thuần nhất với hệ số hằng

Trong module **Computer Science Mathematical Foundations**, truy hồi mô tả một dãy bằng cách liên hệ mỗi số hạng với một số hạng trước đó. Khi mối liên hệ là tuyến tính và các hệ số không thay đổi theo chỉ số, ta có thể dùng đa thức đặc trưng để tìm công thức tường minh cho dãy. Phương pháp này giúp phân tích số lần gọi đệ quy, chi phí của thuật toán, dãy Fibonacci, các mô hình tăng trưởng và nhiều quá trình rời rạc khác.

## 1. Dãy truy hồi là gì?

Một dãy truy hồi được xác định bằng:

- Một quy tắc mô tả số hạng hiện tại từ một hoặc nhiều số hạng trước đó.
- Một hoặc nhiều **điều kiện đầu** để xác định dãy cụ thể.

Ví dụ dãy Fibonacci:

```text
F₀ = 0
F₁ = 1
Fₙ = Fₙ₋₁ + Fₙ₋₂, với n ≥ 2
```

Quy tắc truy hồi cho biết cách tính số hạng tiếp theo, còn hai điều kiện đầu xác định dãy bắt đầu từ `0, 1`. Nếu thiếu điều kiện đầu, cùng một quy tắc có thể tạo ra nhiều dãy khác nhau.

## 2. Truy hồi tuyến tính thuần nhất với hệ số hằng

Một truy hồi tuyến tính thuần nhất bậc `k` với hệ số hằng có dạng:

```text
aₙ + c₁aₙ₋₁ + c₂aₙ₋₂ + ... + cₖaₙ₋ₖ = 0
```

với `n ≥ k`, trong đó `c₁, ..., cₖ` là các hằng số không phụ thuộc vào `n`. Ta giả sử `cₖ ≠ 0` để bậc truy hồi thực sự là `k`.

Có thể viết tương đương:

```text
aₙ = -c₁aₙ₋₁ - c₂aₙ₋₂ - ... - cₖaₙ₋ₖ
```

Ý nghĩa của các từ trong tên gọi:

- **Tuyến tính:** mỗi số hạng xuất hiện ở lũy thừa bậc một; không có tích như `aₙ₋₁aₙ₋₂` hoặc lũy thừa như `aₙ₋₁²`.
- **Thuần nhất:** vế phải không có số hạng cộng thêm độc lập với dãy. Dạng `aₙ = 2aₙ₋₁ + 3` là không thuần nhất.
- **Hệ số hằng:** các hệ số `cᵢ` cố định, không phụ thuộc vào `n`. Dạng `aₙ = n aₙ₋₁ + aₙ₋₂` không có hệ số hằng.
- **Bậc `k`:** số hạng trước xa nhất được dùng là `aₙ₋ₖ`; thông thường cần `k` điều kiện đầu `a₀, ..., aₖ₋₁`.

Ví dụ:

```text
aₙ = 5aₙ₋₁ - 6aₙ₋₂
```

là truy hồi tuyến tính thuần nhất bậc `2` với hệ số hằng. Viết về dạng chuẩn:

```text
aₙ - 5aₙ₋₁ + 6aₙ₋₂ = 0
```

## 3. Vì sao dùng nghiệm thử dạng lũy thừa?

Ta thử tìm nghiệm có dạng:

```text
aₙ = rⁿ
```

với `r` là một hằng số. Thay vào truy hồi bậc `k`:

```text
rⁿ + c₁rⁿ⁻¹ + c₂rⁿ⁻² + ... + cₖrⁿ⁻ᵏ = 0
```

Nếu `r ≠ 0`, chia hai vế cho `rⁿ⁻ᵏ` được:

```text
rᵏ + c₁rᵏ⁻¹ + c₂rᵏ⁻² + ... + cₖ = 0
```

Phương trình này được gọi là **phương trình đặc trưng**. Đa thức tương ứng là:

```text
p(r) = rᵏ + c₁rᵏ⁻¹ + c₂rᵏ⁻² + ... + cₖ
```

Mỗi nghiệm của phương trình đặc trưng cung cấp một thành phần nghiệm cho dãy. Vì `p` có bậc `k`, tính cả bội số, nó có `k` nghiệm phức. Với điều kiện `cₖ ≠ 0`, không nghiệm nào bằng `0`.

## 4. Các nghiệm đặc trưng phân biệt

Nếu phương trình đặc trưng có `k` nghiệm phân biệt `r₁, r₂, ..., rₖ`, nghiệm tổng quát của truy hồi là:

```text
aₙ = A₁r₁ⁿ + A₂r₂ⁿ + ... + Aₖrₖⁿ
```

Các hằng số `A₁, ..., Aₖ` được xác định bằng `k` điều kiện đầu.

### 4.1. Ví dụ bậc hai

Xét:

```text
aₙ = 5aₙ₋₁ - 6aₙ₋₂
a₀ = 2, a₁ = 5
```

Phương trình đặc trưng:

```text
r² - 5r + 6 = 0
(r - 2)(r - 3) = 0
```

Hai nghiệm phân biệt là `r₁=2`, `r₂=3`. Do đó:

```text
aₙ = A·2ⁿ + B·3ⁿ
```

Dùng điều kiện đầu:

```text
a₀ = A + B = 2
a₁ = 2A + 3B = 5
```

Giải hệ được `A=1`, `B=1`. Vậy:

```text
aₙ = 2ⁿ + 3ⁿ
```

Kiểm tra: `a₀=1+1=2`, `a₁=2+3=5`; công thức cũng thỏa truy hồi vì cả `2ⁿ` và `3ⁿ` đều là nghiệm cơ bản.

## 5. Nghiệm đặc trưng lặp

Nếu một nghiệm `r` xuất hiện với bội số `m`, ta không thể chỉ viết `m` bản sao của `rⁿ`. Các nghiệm độc lập tương ứng là:

```text
rⁿ, nrⁿ, n²rⁿ, ..., nᵐ⁻¹rⁿ
```

Vì vậy, phần nghiệm do một nghiệm `r` có bội số `m` tạo ra có dạng:

```text
(A₀ + A₁n + A₂n² + ... + Aₘ₋₁nᵐ⁻¹)rⁿ
```

### 5.1. Ví dụ nghiệm kép

Xét:

```text
aₙ - 4aₙ₋₁ + 4aₙ₋₂ = 0
```

Phương trình đặc trưng:

```text
r² - 4r + 4 = (r - 2)² = 0
```

Nghiệm `r=2` có bội số `2`, nên nghiệm tổng quát là:

```text
aₙ = (A + Bn)2ⁿ
```

Nếu `a₀=1`, `a₁=4`, thì:

```text
a₀ = A = 1
a₁ = (A+B)2 = 4
```

Suy ra `B=1`, do đó:

```text
aₙ = (1+n)2ⁿ
```

### 5.2. Bậc cao hơn

Ví dụ, nếu đa thức đặc trưng là:

```text
p(r) = (r - 1)³(r + 2)²
```

thì nghiệm tổng quát có dạng:

```text
aₙ = A₀ + A₁n + A₂n²
    + (B₀ + B₁n)(-2)ⁿ
```

Ba hệ số đầu ứng với nghiệm `1` có bội số `3`; hai hệ số sau ứng với nghiệm `−2` có bội số `2`. Tổng cộng có `3+2=5` hằng số, bằng bậc của truy hồi.

## 6. Nghiệm phức và nghiệm thực

Một truy hồi có hệ số thực có thể có nghiệm đặc trưng phức. Nếu `r = ρe^{iθ}` là nghiệm thì nghiệm liên hợp `r̄ = ρe^{-iθ}` cũng là nghiệm với cùng bội số.

Với một cặp nghiệm phức liên hợp phân biệt, hai thành phần thực tương ứng có thể viết:

```text
ρⁿ cos(nθ)
ρⁿ sin(nθ)
```

Do đó phần nghiệm thực của cặp này có dạng:

```text
ρⁿ(A cos(nθ) + B sin(nθ))
```

Nếu nghiệm phức có bội số `m`, các thành phần còn nhân thêm `1, n, ..., nᵐ⁻¹`.

### 6.1. Ví dụ với nghiệm trên đường tròn đơn vị

Xét truy hồi:

```text
aₙ - 2cos(θ)aₙ₋₁ + aₙ₋₂ = 0
```

Phương trình đặc trưng:

```text
r² - 2cos(θ)r + 1 = 0
```

Hai nghiệm là `e^{iθ}` và `e^{-iθ}`. Vì vậy nghiệm thực tổng quát:

```text
aₙ = A cos(nθ) + B sin(nθ)
```

Với các điều kiện đầu thực, ta có thể tìm `A` và `B` bằng cách thế `n=0` và `n=1`.

## 7. Tìm các hằng số từ điều kiện đầu

Với truy hồi bậc `k`, phương trình đặc trưng cho biết dạng nghiệm tổng quát có `k` hằng số độc lập, tính cả bội số của nghiệm. Các điều kiện đầu `a₀, a₁, ..., aₖ₋₁` tạo thành hệ phương trình để tìm các hằng số đó.

Quy trình:

1. Viết truy hồi về dạng thuần nhất với vế phải bằng `0`.
2. Lập đa thức đặc trưng.
3. Tìm tất cả nghiệm và bội số.
4. Viết nghiệm tổng quát theo từng nghiệm phân biệt hoặc lặp.
5. Thế điều kiện đầu để lập hệ phương trình tuyến tính.
6. Giải hệ và thay các hằng số vào công thức.
7. Kiểm tra công thức với điều kiện đầu và truy hồi.

Với hệ số thực, nếu xuất hiện nghiệm phức liên hợp thì có thể chuyển về dạng sin/cos để các hằng số và kết quả đều thực.

## 8. Ví dụ kinh điển: dãy Fibonacci

Dãy Fibonacci được xác định bởi:

```text
F₀ = 0, F₁ = 1
Fₙ = Fₙ₋₁ + Fₙ₋₂, n ≥ 2
```

Đưa về dạng chuẩn:

```text
Fₙ - Fₙ₋₁ - Fₙ₋₂ = 0
```

Phương trình đặc trưng:

```text
r² - r - 1 = 0
```

Hai nghiệm:

```text
φ = (1 + √5)/2
ψ = (1 - √5)/2
```

Vì hai nghiệm phân biệt, nghiệm tổng quát là:

```text
Fₙ = Aφⁿ + Bψⁿ
```

Dùng `F₀=0`:

```text
A + B = 0  ⇒  B = -A
```

Dùng `F₁=1`:

```text
Aφ + Bψ = 1
A(φ - ψ) = 1
```

Do `φ - ψ = √5`, suy ra `A=1/√5` và `B=-1/√5`. Ta thu được công thức Binet:

```text
Fₙ = (φⁿ - ψⁿ)/√5
```

Vì `|ψ| < 1 < φ`, thành phần `ψⁿ` tiến về `0` khi `n` tăng, còn `φⁿ` chi phối tăng trưởng. Do đó:

```text
Fₙ = Θ(φⁿ)
```

ở đây `Fₙ` dương với `n ≥ 1`. Công thức đóng giúp hiểu tốc độ tăng, dù khi tính chính xác số Fibonacci lớn, thuật toán lặp hoặc lũy thừa ma trận thường phù hợp hơn việc tính trực tiếp lũy thừa căn thức.

## 9. Vì sao nghiệm tổng quát có dạng đó?

Phương pháp nghiệm đặc trưng không chỉ là mẹo đoán. Có thể hiểu ý tưởng qua các điểm sau:

- Nếu `r` là nghiệm của đa thức đặc trưng thì dãy `rⁿ` thỏa truy hồi, do phép thay trực tiếp đã biến truy hồi thành `p(r)=0`.
- Do truy hồi tuyến tính, mọi tổ hợp tuyến tính của các nghiệm cũng là nghiệm.
- Khi nghiệm lặp, các dãy `nrⁿ`, `n²rⁿ`, ... cung cấp những nghiệm độc lập bổ sung tương ứng với bội số.
- Với đa thức đặc trưng bậc `k`, tổng số nghiệm tính theo bội số là `k`, tạo ra `k` nghiệm cơ bản độc lập.
- `k` điều kiện đầu xác định duy nhất dãy, nên tổ hợp tuyến tính của `k` nghiệm cơ bản cho nghiệm tổng quát.

Đây là lập luận về số chiều của không gian nghiệm: tập các dãy thỏa một truy hồi tuyến tính thuần nhất bậc `k` tạo thành một không gian vector có số chiều `k` khi hệ số đầu và cuối xác định đúng bậc.

## 10. Tăng trưởng của nghiệm từ nghiệm đặc trưng

Nghiệm có mô-đun lớn nhất thường quyết định tốc độ tăng trưởng của dãy.

Giả sử các nghiệm đặc trưng là `r₁, ..., r_s` với bội số tương ứng `m₁, ..., m_s`. Công thức nghiệm gồm các thành phần có dạng:

```text
nʲ rᵢⁿ, với 0 ≤ j < mᵢ
```

Đặt `R = max |rᵢ|`. Ta có thể suy ra một cận trên tổng quát:

```text
|aₙ| = O(nᵈ Rⁿ)
```

trong đó có thể chọn `d = max{mᵢ−1 | |rᵢ| = R}`. Nếu hệ số của các thành phần bậc cao tương ứng bằng `0`, cận tốt hơn có thể tồn tại.

Nếu có một nghiệm thực trội duy nhất `r` với `|r|=R`, bội số `m`, và hệ số của thành phần bậc cao nhất `nᵐ⁻¹rⁿ` khác `0`, thì:

```text
|aₙ| = Θ(nᵐ⁻¹ |r|ⁿ)
```

Khi có nhiều nghiệm cùng mô-đun lớn nhất, đặc biệt là cặp phức liên hợp, các thành phần có thể dao động và triệt tiêu ở một số chỉ số. Khi đó không nên kết luận cận dưới `Θ` chỉ từ mô-đun nghiệm; cần phân tích thêm hệ số và sự triệt tiêu.

Ví dụ Fibonacci có một nghiệm trội duy nhất `φ > 1`, nên `Fₙ = Θ(φⁿ)`. Với truy hồi có nghiệm kép `2`, nghiệm dạng `(A+Bn)2ⁿ`; nếu `B ≠ 0`, tăng trưởng có cấp `Θ(n2ⁿ)`.

## 11. Tính tuyến tính và nguyên lý chồng chất

Nếu `uₙ` và `vₙ` cùng thỏa một truy hồi tuyến tính thuần nhất với hệ số hằng, thì với mọi hằng số `α`, `β`, dãy:

```text
wₙ = αuₙ + βvₙ
```

cũng thỏa truy hồi đó.

Đây là **nguyên lý chồng chất**. Nó giải thích vì sao nghiệm tổng quát được viết thành tổ hợp tuyến tính của các nghiệm cơ bản.

Ví dụ, nếu `2ⁿ` và `3ⁿ` cùng là nghiệm của một truy hồi, thì `7·2ⁿ - 4·3ⁿ` cũng là nghiệm của truy hồi đó.

## 12. Liên hệ với truy hồi trong phân tích thuật toán

Truy hồi thường xuất hiện khi thời gian chạy của một thuật toán phụ thuộc vào các lời gọi nhỏ hơn. Tuy nhiên, không phải mọi truy hồi thời gian đều thuộc dạng tuyến tính thuần nhất với hệ số hằng.

Ví dụ thuộc dạng đang học:

```text
T(n) = 3T(n-1) - 2T(n-2)
```

Đây là truy hồi tuyến tính thuần nhất với hệ số hằng theo `n`, có thể giải bằng phương trình đặc trưng.

Ví dụ không thuộc dạng này:

```text
T(n) = 2T(n/2) + n
T(n) = nT(n-1) + 1
T(n) = 2T(n-1) + 3
```

Trường hợp đầu có kích thước bài toán con `n/2` và số hạng cộng thêm `n`; trường hợp thứ hai có hệ số phụ thuộc `n`; trường hợp thứ ba có số hạng ngoài khác `0`. Chúng cần các kỹ thuật khác như định lý Master, cây đệ quy, phương pháp thế hoặc giải truy hồi không thuần nhất.

Khi mô hình hóa thuật toán, cần viết rõ điều kiện đầu và chi phí ở mỗi bước. Chỉ sau khi xác nhận truy hồi đúng dạng mới áp dụng đa thức đặc trưng.

## 13. Cài đặt tính dãy bằng lặp và truy hồi

Với dãy Fibonacci, cách đệ quy trực tiếp:

```python
def fib_recursive(n):
    if n < 2:
        return n
    return fib_recursive(n - 1) + fib_recursive(n - 2)
```

tính lặp lại nhiều giá trị và có thời gian tăng theo hàm mũ.

Cách lặp:

```python
def fib_iterative(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a
```

chỉ dùng số phép cộng tuyến tính theo `n` và bộ nhớ phụ trợ hằng số (không tính kích thước biểu diễn của số nguyên lớn).

Công thức đặc trưng cho biết tăng trưởng của giá trị `Fₙ`; nó không tự động cho biết thời gian chạy của mọi cách cài đặt. Cần phân biệt tốc độ tăng của số hạng với chi phí thuật toán dùng để tính số hạng đó.

## 14. Những lỗi thường gặp

1. **Quên điều kiện đầu:** truy hồi chưa xác định một dãy duy nhất nếu thiếu đủ số hạng ban đầu.
2. **Sai dấu khi lập đa thức đặc trưng:** phải chuyển truy hồi về dạng `aₙ + c₁aₙ₋₁ + ... + cₖaₙ₋ₖ = 0` trước khi viết đa thức.
3. **Bỏ qua bội số nghiệm:** nghiệm kép `r` tạo các thành phần `rⁿ` và `nrⁿ`, không phải hai hằng số nhân cùng `rⁿ`.
4. **Không dùng đủ điều kiện đầu:** truy hồi bậc `k` cần `k` điều kiện đầu để xác định các hằng số.
5. **Nhầm nghiệm phức với kết quả không thực:** cặp nghiệm liên hợp có thể kết hợp thành biểu thức thực dùng sin và cos.
6. **Áp dụng công thức nghiệm cho truy hồi không thuần nhất:** cần xử lý riêng số hạng ngoài hoặc dùng phương pháp phù hợp.
7. **Nhầm hệ số hằng với hệ số phụ thuộc chỉ số:** `n aₙ₋₁` không phải hệ số hằng.
8. **Suy ra cận dưới tăng trưởng chỉ từ mô-đun lớn nhất:** nhiều nghiệm trội có thể tạo dao động và triệt tiêu; cần xét hệ số.
9. **Đồng nhất tăng trưởng dãy với thời gian chạy:** công thức `aₙ` không thay thế phân tích chi phí của cách tính `aₙ`.

## 15. Quy trình giải truy hồi tuyến tính thuần nhất

1. Xác định bậc `k`, các hệ số hằng và điều kiện đầu.
2. Kiểm tra truy hồi có tuyến tính, thuần nhất và có hệ số hằng hay không.
3. Viết đa thức đặc trưng `p(r)`.
4. Phân tích `p(r)` để tìm nghiệm và bội số.
5. Viết nghiệm tổng quát: mỗi nghiệm đơn cho `Arⁿ`; nghiệm bội `m` cho đa thức bậc tối đa `m−1` nhân `rⁿ`.
6. Ghép cặp nghiệm phức liên hợp nếu cần biểu diễn nghiệm thực.
7. Thế điều kiện đầu và giải hệ tìm các hằng số.
8. Kiểm tra công thức bằng điều kiện đầu và thay vào truy hồi.
9. Nếu cần phân tích tăng trưởng, tìm nghiệm có mô-đun lớn nhất và kiểm tra khả năng triệt tiêu.

## 16. Tự kiểm tra

1. Truy hồi tuyến tính thuần nhất bậc `k` với hệ số hằng có dạng tổng quát nào? Đáp án: `aₙ+c₁aₙ₋₁+...+cₖaₙ₋ₖ=0` với các `cᵢ` cố định.
2. Phương trình đặc trưng của `aₙ=5aₙ₋₁−6aₙ₋₂` là gì? Đáp án: `r²−5r+6=0`.
3. Nếu các nghiệm đặc trưng phân biệt là `r₁,r₂`, nghiệm tổng quát là gì? Đáp án: `aₙ=A r₁ⁿ+B r₂ⁿ`.
4. Nếu `r=2` là nghiệm kép, phần nghiệm tương ứng có dạng nào? Đáp án: `(A+Bn)2ⁿ`.
5. Vì sao cần điều kiện đầu? Để xác định các hằng số trong nghiệm tổng quát và chọn ra một dãy duy nhất.
6. Khi hệ số truy hồi là số thực và có nghiệm phức `ρe^{iθ}`, nghiệm liên hợp nào cũng xuất hiện? `ρe^{-iθ}`.
7. Truy hồi `T(n)=2T(n/2)+n` có thuộc dạng tuyến tính hệ số hằng đang học không? Không; chỉ số của bài toán con thay đổi theo `n` và có số hạng ngoài.
8. Nếu một nghiệm thực trội duy nhất `r` có bội số `m` và hệ số bậc cao nhất khác `0`, cấp độ lớn của trị tuyệt đối dãy là gì? `Θ(n^{m−1}|r|ⁿ)`.
9. Công thức Binet của Fibonacci là gì? `Fₙ=(φⁿ−ψⁿ)/√5`, với `φ=(1+√5)/2`, `ψ=(1−√5)/2`.

Truy hồi tuyến tính thuần nhất với hệ số hằng có thể giải bằng cách tìm nghiệm của đa thức đặc trưng, xét đúng bội số của từng nghiệm rồi dùng điều kiện đầu để xác định hằng số. Hãy kiểm tra dạng truy hồi trước khi áp dụng phương pháp; khi phân tích tăng trưởng, chú ý nghiệm trội, nghiệm lặp và khả năng triệt tiêu giữa các thành phần.
