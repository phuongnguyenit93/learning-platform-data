# Giai thừa, Fibonacci và độ dài của kết quả số học

Trong mô hình phân tích đơn giản, một phép cộng hoặc nhân số nguyên thường được xem là một thao tác thời gian hằng số. Giả định đó chỉ phù hợp khi số nguyên vừa trong một từ máy cố định. Với các số lớn như `n!` hoặc số Fibonacci `F_n`, số bit của toán hạng và kết quả tăng theo `n`, nên chi phí của phép toán cũng tăng.

Độ dài kết quả là một phần quan trọng của độ phức tạp. Chỉ riêng việc ghi ra một số có `L` bit đã cần ít nhất `Ω(L)` thao tác bit. Vì vậy, khi phân tích thuật toán số học chính xác, cần xác định độ dài biểu diễn của kết quả, chi phí cộng/nhân các số nhiều bit và cách thuật toán tổ chức các phép toán.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích bit complexity giúp đánh giá đúng chi phí khi dữ liệu số không còn vừa trong một từ máy. Bài này dùng giai thừa và Fibonacci để dẫn xuất độ dài kết quả, tính chi phí của thuật toán nhân tuần tự và cộng lặp, so sánh Fibonacci đệ quy với fast doubling, và chỉ ra vì sao độ dài đầu ra tạo ra cận dưới tự nhiên.

## 1. Mô hình bit và độ dài số nguyên

Trong mô hình bit, chi phí được tính theo số bit phải đọc, ghi hoặc xử lý. Với số nguyên dương `x`, độ dài biểu diễn nhị phân là:

`L(x) = floor(log2(x)) + 1`.

Với `x=0`, ta quy ước cần một bit để biểu diễn. Nếu `x` có `L` bit, các phép toán không nhất thiết tốn `O(1)`; chi phí phụ thuộc vào `L` và thuật toán số học được dùng.

Ví dụ, cộng hai số `L` bit bằng phép cộng từng bit cần `O(L)` thời gian. Nhân hai số `L` bit bằng thuật toán nhân phổ thông cần `O(L^2)` phép toán bit. Các thuật toán nhân nhanh có thể giảm số mũ hoặc đạt gần tuyến tính theo độ dài, nhưng phải nêu rõ mô hình và thuật toán nhân.

Đặt `M(L)` là chi phí nhân hai số có tối đa `L` bit. Khi cần phân tích tổng quát, dùng `M(L)` giúp tách thuật toán cấp cao khỏi lựa chọn thuật toán nhân.

## 2. Độ dài nhị phân của giai thừa

Giai thừa của `n` là:

`n! = 1 · 2 · 3 · ... · n`.

Độ dài bit của `n!` là:

`L(n!) = floor(log2(n!)) + 1`.

Dùng logarit biến tích thành tổng:

`log2(n!) = Σ(i=1..n) log2(i)`.

Theo công thức Stirling:

`n! ≈ sqrt(2πn) · (n/e)^n`.

Lấy log cơ số 2:

`log2(n!) = n log2(n) - n log2(e) + O(log n)`.

Vì vậy:

`L(n!) = Θ(n log n)`.

Điều này có nghĩa kết quả giai thừa có nhiều bit hơn tuyến tính theo `n`. Đầu vào chỉ cần biểu diễn số `n`, có `Θ(log n)` bit, nhưng đầu ra `n!` có `Θ(n log n)` bit.

## 3. Cận dưới do phải xuất kết quả

Nếu thuật toán phải xuất toàn bộ biểu diễn nhị phân của `n!`, nó phải ghi ít nhất `L(n!)` bit. Vì `L(n!)=Θ(n log n)`, mọi thuật toán xuất kết quả tường minh đều có cận dưới:

`Ω(n log n)` bit thao tác.

Cận này không phụ thuộc cách tính giai thừa. Dù thuật toán dùng công thức đóng, bảng tra hay phép nhân nhanh, nó vẫn phải tạo ra và xuất số bit của kết quả nếu đầu ra yêu cầu số nguyên đầy đủ.

Vì vậy, không thể mô tả thời gian bit của một thuật toán xuất `n!` là `O(1)` chỉ vì nó dùng một phép toán nhân ở mức trừu tượng. Độ dài kết quả đã buộc thuật toán thực hiện ít nhất công việc tuyến tính theo số bit đầu ra.

## 4. Chi phí thuật toán nhân tuần tự để tính giai thừa

Xét cách tính trực tiếp:

```python
result = 1
for i in range(2, n + 1):
    result *= i
```

Ở bước `i`, toán hạng tích hiện tại là `(i-1)!`, có độ dài `Θ(i log i)` bit; số `i` có `Θ(log i)` bit. Với phép nhân phổ thông hai toán hạng có độ dài lần lượt `a` và `b`, chi phí có thể chặn bởi `O(ab)` khi `a ≥ b`.

Do đó, bước nhân thứ `i` có chi phí:

`O(i log i · log i) = O(i (log i)^2)`.

Cộng qua các bước:

`T(n) = O(Σ(i=2..n) i (log i)^2) = O(n^2 (log n)^2)`.

Đây là cận trên cho cách nhân tuần tự dùng phép nhân phổ thông theo mô hình bit. Nó lớn hơn cận dưới `Ω(n log n)` do phải xuất kết quả; khoảng cách này phản ánh chi phí trung gian của cách tính, không phải chỉ độ dài đầu ra.

Nếu dùng thuật toán nhân nhanh hoặc tổ chức các tích theo cây cân bằng, có thể giảm chi phí. Khi đó cần phân tích tổng chi phí theo kích thước các toán hạng ở từng mức, thay vì chỉ đếm số phép nhân.

## 5. Độ dài số Fibonacci

Dãy Fibonacci được định nghĩa:

`F_0 = 0`, `F_1 = 1`, và `F_n = F_(n-1) + F_(n-2)` với `n ≥ 2`.

Công thức Binet cho biết:

`F_n = (φ^n - ψ^n) / sqrt(5)`.

Trong đó `φ=(1+sqrt(5))/2` và `ψ=(1-sqrt(5))/2`. Vì `|ψ|<1`, khi `n` lớn, `F_n` tăng xấp xỉ `φ^n/sqrt(5)`.

Lấy log cơ số 2:

`log2(F_n) = n log2(φ) - log2(sqrt(5)) + o(1)`.

Do đó độ dài bit của số Fibonacci là:

`L(F_n) = Θ(n)`.

## 6. Fibonacci bằng vòng lặp: chi phí bit

Thuật toán lặp chỉ giữ hai số Fibonacci gần nhất:

```python
def fib_iterative(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a
```

Ở vòng lặp thứ `i`, hai số đang giữ có độ dài `O(i)` bit. Phép cộng hai số `O(i)` bit cần `O(i)` thao tác bit. Tổng chi phí:

`T(n) = O(Σ(i=1..n) i) = O(n^2)` bit operations.

Thuật toán thực hiện `O(n)` phép cộng ở mô hình unit-cost, nhưng `O(n^2)` công việc trong mô hình bit vì các toán hạng ngày càng dài.

Về bộ nhớ, thuật toán chỉ giữ hai số Fibonacci liên tiếp. Mỗi số có tối đa `O(n)` bit, nên bộ nhớ làm việc là `O(n)` bit, không tính vùng lưu kết quả nếu đầu ra được giữ riêng.

## 7. Fibonacci đệ quy ngây thơ

Định nghĩa đệ quy trực tiếp:

```python
def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
```

Thuật toán gọi lặp lại cùng các bài toán con. Số lời gọi tăng theo `Θ(φ^n)`, với `φ` là số vàng. Đây là cận theo số lời gọi trong mô hình unit-cost.

Trong mô hình bit, mỗi phép cộng ở một nút có thể xử lý các số dài đến `O(n)` bit. Một cận trên đơn giản cho tổng chi phí là `O(n φ^n)` bit operations. Bộ nhớ ngăn xếp đệ quy sâu `O(n)` mức; mỗi khung có thể giữ một số giá trị, nhưng tổng số bit đang hoạt động cần được phân tích theo các lời gọi còn trên ngăn xếp.

Đệ quy ngây thơ vừa lặp lại bài toán con vừa thực hiện phép cộng trên số ngày càng dài. Memoization hoặc công thức fast doubling giảm đáng kể số phép tính.

## 8. Fast doubling cho Fibonacci

Fast doubling dùng các đẳng thức:

`F_(2k) = F_k · (2F_(k+1) - F_k)`.

`F_(2k+1) = F_k^2 + F_(k+1)^2`.

Ta có thể tính cặp `(F_n, F_(n+1))` bằng cách đệ quy trên `floor(n/2)`, rồi chọn công thức cho chỉ số chẵn hoặc lẻ. Mỗi bước giảm chỉ số gần một nửa, nên có `O(log n)` mức đệ quy.

```python
def fib_pair(n):
    if n == 0:
        return (0, 1)
    a, b = fib_pair(n // 2)
    c = a * (2 * b - a)
    d = a * a + b * b
    if n % 2 == 0:
        return (c, d)
    return (d, c + d)
```

Để phân tích bit, không thể chỉ nhân số mức `O(log n)` với chi phí của phép nhân cuối cùng mà bỏ qua độ dài ở từng mức. Ở mức trên cùng, các toán hạng có `O(n)` bit; khi đệ quy xuống, độ dài các số giảm gần một nửa theo chỉ số.

Nếu `M(L)` là chi phí nhân hai số `L` bit và `M(L)` tăng đủ đều theo `L`, tổng chi phí các mức có thể được chặn bởi `O(M(n))` cho cách fast doubling chuẩn. Với phép nhân phổ thông `M(L)=O(L^2)`, ta thu được cận `O(n^2)` bit operations; với thuật toán nhân nhanh, cận cải thiện theo hàm `M` tương ứng.

Fast doubling có `O(log n)` mức đệ quy và cần lưu các số có tổng độ dài `O(n)` bit ở các mức đang hoạt động theo cách cài đặt đệ quy thông thường; nếu lưu kết quả trung gian hoặc bảng memo, bộ nhớ có thể cao hơn.

## 9. So sánh ba cách tính Fibonacci

| Phương pháp | Số phép toán ở mô hình đơn giản | Chi phí bit điển hình | Bộ nhớ làm việc |
|---|---:|---:|---:|
| Đệ quy ngây thơ | `Θ(φ^n)` lời gọi | Cận trên đơn giản `O(n φ^n)` | Ngăn xếp `O(n)` mức |
| Vòng lặp | `O(n)` phép cộng | `O(n^2)` với cộng phổ thông | `O(n)` bit |
| Fast doubling | `O(log n)` mức | `O(M(n))` với phép nhân `M` phù hợp | Phụ thuộc lưu số trung gian; `O(n)` bit cho các giá trị chính |

Bảng cho thấy số phép toán ở mô hình đơn giản có thể khác đáng kể với số thao tác bit. Khi đầu ra có `Θ(n)` bit, mọi thuật toán xuất kết quả đầy đủ đều cần ít nhất `Ω(n)` bit operations.

## 10. So sánh độ dài kết quả của giai thừa và Fibonacci

| Đại lượng | Xấp xỉ log cơ số 2 | Độ dài bit |
|---|---|---|
| `n!` | `n log2 n - n log2(e) + O(log n)` | `Θ(n log n)` |
| `F_n` | `n log2(φ) - log2(sqrt(5)) + o(1)` | `Θ(n)` |

Độ dài kết quả quyết định cận dưới để ghi đầu ra. Nếu một thuật toán chỉ trả về số chữ số hoặc số bit của kết quả thay vì toàn bộ số nguyên, bài toán đầu ra đã thay đổi và cận dưới cũng thay đổi theo.

## 11. Những lỗi thường gặp

**Coi phép cộng và nhân số nguyên lớn là `O(1)`.** Cần xác định độ dài bit của toán hạng và thuật toán số học.

**Chỉ đếm số lần gọi phép toán.** Một phép cộng ở bước cuối có thể xử lý nhiều bit hơn phép cộng ở bước đầu.

**Bỏ qua độ dài đầu ra.** Xuất `n!` cần `Θ(n log n)` bit; xuất `F_n` cần `Θ(n)` bit.

**Nhầm số lời gọi đệ quy với chi phí bit.** Đệ quy Fibonacci ngây thơ có số lời gọi mũ và mỗi phép cộng còn có chi phí theo độ dài số.

**Dùng một cận nhân cho mọi kích thước toán hạng.** Trong phép nhân giai thừa tuần tự, một toán hạng là số nhỏ `i`, còn toán hạng kia là tích rất lớn; cần xét độ dài từng toán hạng.

**Nêu fast doubling là `O(log n)` mà không nói mô hình.** `O(log n)` là số mức đệ quy hoặc số phép nhân trừu tượng; bit complexity phụ thuộc `M(L)`.

**Không phân biệt lưu kết quả với bộ nhớ làm việc.** Số bit của đầu ra và số bit phụ trợ là hai đại lượng khác nhau.

## 12. Quy trình phân tích bit complexity cho kết quả số học

Khi phân tích một thuật toán tính số lớn, hãy thực hiện:

1. **Xác định đầu vào và đầu ra:** ghi rõ số nguyên được biểu diễn bằng nhị phân hay cơ số khác.
2. **Tính độ dài bit:** dùng logarit hoặc công thức tiệm cận cho từng toán hạng và kết quả.
3. **Chọn mô hình phép toán:** nêu chi phí cộng, nhân, chia và so sánh theo độ dài bit.
4. **Đếm phép toán theo từng bước:** không giả định mọi phép toán xử lý cùng số bit.
5. **Cộng chi phí:** tổng hợp chi phí qua vòng lặp hoặc các mức đệ quy.
6. **Tính cận dưới đầu ra:** nếu phải ghi toàn bộ kết quả, ít nhất phải trả chi phí tỷ lệ với số bit đầu ra.
7. **Tách bộ nhớ:** phân biệt vùng lưu kết quả, toán hạng trung gian, bảng memo và ngăn xếp.
8. **So sánh thuật toán:** đặt số phép toán, bit complexity và bộ nhớ cạnh nhau.
9. **Nêu giả định nhân nhanh:** nếu dùng `M(L)`, nói rõ cận nào được giả định cho phép nhân.

Độ dài đầu ra đặt ra cận dưới tự nhiên cho mọi thuật toán xuất số nguyên đầy đủ. Để so sánh hai cách tính, cần đặt cạnh nhau số phép toán trừu tượng, chi phí bit của từng phép toán, độ dài toán hạng trung gian và bộ nhớ làm việc.
