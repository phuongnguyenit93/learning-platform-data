# Biến ngẫu nhiên rời rạc và hàm khối xác suất

Trong module **Computer Science Mathematical Foundations**, biến ngẫu nhiên giúp chuyển kết quả của một phép thử thành giá trị số để mô hình hóa số lỗi, số yêu cầu đến hệ thống, số lần thử, thời gian chờ theo đơn vị rời rạc và nhiều đại lượng không chắc chắn khác. Một **biến ngẫu nhiên rời rạc** chỉ nhận các giá trị thuộc một tập hữu hạn hoặc đếm được. **Hàm khối xác suất** (probability mass function, PMF) cho biết xác suất biến ngẫu nhiên nhận từng giá trị; từ PMF ta có thể tính xác suất của mọi tập giá trị bằng phép cộng.

## 1. Từ phép thử ngẫu nhiên đến biến ngẫu nhiên

Một mô hình xác suất gồm không gian mẫu `Ω`, họ biến cố và hàm xác suất `P`. Kết quả sơ cấp `ω∈Ω` có thể là một cấu hình, một chuỗi hoặc một trạng thái. Biến ngẫu nhiên `X` là một hàm gán cho mỗi kết quả một số thực:

```text
X: Ω → ℝ
```

Khi phép thử cho kết quả `ω`, giá trị quan sát của biến ngẫu nhiên là `X(ω)`. Tên gọi “ngẫu nhiên” xuất phát từ việc trước khi phép thử diễn ra, ta chưa biết kết quả `ω`, nên cũng chưa biết giá trị `X(ω)`.

Ví dụ tung ba đồng xu. Không gian mẫu gồm tám chuỗi:

```text
Ω = {HHH, HHT, HTH, THH, HTT, THT, TTH, TTT}
```

Đặt `X(ω)` là số lần xuất hiện mặt ngửa `H`. Khi đó `X` nhận các giá trị `0,1,2,3`. Chẳng hạn:

```text
X(HHH) = 3
X(HHT) = 2
X(TTT) = 0
```

Biến ngẫu nhiên không phải là một kết quả cụ thể; nó là quy tắc biến mỗi kết quả thành một giá trị số.

## 2. Biến ngẫu nhiên rời rạc

Biến ngẫu nhiên `X` được gọi là **rời rạc** nếu tập các giá trị mà nó có thể nhận là hữu hạn hoặc đếm được. Ký hiệu tập giá trị có xác suất dương là:

```text
S_X = {x ∈ ℝ | P(X=x) > 0}
```

`S_X` được gọi là miền giá trị có xác suất dương (support) của `X`. Tập này có thể hữu hạn, như `{1,2,3,4,5,6}`, hoặc vô hạn đếm được, như `{0,1,2,...}`.

Ví dụ:

- Số mặt ngửa trong ba lần tung đồng xu: `S_X={0,1,2,3}`.
- Số yêu cầu đến một máy chủ trong một khoảng thời gian: thường được mô hình hóa bằng các số nguyên không âm `{0,1,2,...}`.
- Số lần thử cho đến khi một kiểm thử thành công: có thể nhận `1,2,3,...`.
- Số lỗi phát hiện trong một lô gồm `n` bản ghi: nhận các giá trị `0,1,...,n`.

Không gian mẫu có thể rất lớn hoặc thậm chí không đếm được, nhưng biến ngẫu nhiên vẫn có thể rời rạc nếu nó chỉ gom các kết quả thành hữu hạn hoặc đếm được giá trị. Ví dụ, thời điểm một sự kiện xảy ra có thể là số thực liên tục, nhưng số sự kiện xảy ra trước một thời điểm cố định là số nguyên không âm.

## 3. Biến cố `X=x` và xác suất của một giá trị

Với mỗi số thực `x`, ký hiệu:

```text
{X = x} = {ω ∈ Ω | X(ω)=x}
```

Đây là biến cố gồm mọi kết quả sơ cấp mà biến ngẫu nhiên nhận giá trị `x`. Xác suất `P(X=x)` chính là xác suất của biến cố đó.

Với ví dụ ba đồng xu, biến cố `{X=2}` gồm ba kết quả `HHT`, `HTH`, `THH`. Nếu đồng xu công bằng và các lần tung độc lập:

```text
P(X=2) = 3/8
```

Tương tự:

```text
P(X=0) = 1/8
P(X=1) = 3/8
P(X=3) = 1/8
```

Ta thấy nhiều kết quả sơ cấp khác nhau có thể được ánh xạ tới cùng một giá trị của `X`. Khi tính `P(X=x)`, phải cộng xác suất của tất cả kết quả thuộc biến cố `{X=x}`.

## 4. Hàm khối xác suất (PMF)

Với biến ngẫu nhiên rời rạc `X`, **hàm khối xác suất** được định nghĩa bởi:

```text
p_X(x) = P(X = x)
```

PMF gán cho mỗi giá trị có thể một xác suất. Nếu `x` không thuộc support thì `p_X(x)=0`.

PMF phải thỏa hai điều kiện:

1. **Không âm:**

```text
p_X(x) ≥ 0 với mọi x
```

2. **Tổng xác suất bằng một:**

```text
Σ_{x∈S_X} p_X(x) = 1
```

Nếu liệt kê trên toàn bộ số thực, chỉ có hữu hạn hoặc đếm được giá trị trong support đóng góp xác suất khác `0`; do đó có thể viết:

```text
Σ_{x∈ℝ} p_X(x) = 1
```

PMF không phải mật độ xác suất. Với biến ngẫu nhiên rời rạc, xác suất tại một giá trị cụ thể có thể dương. Với biến ngẫu nhiên liên tục có hàm mật độ, xác suất tại đúng một điểm bằng `0`; xác suất được tính trên khoảng bằng tích phân mật độ.

## 5. Cách tính xác suất từ PMF

Với một tập giá trị `A⊆ℝ`, ta có:

```text
P(X ∈ A) = Σ_{x∈A∩S_X} p_X(x)
```

Vì các biến cố `{X=x}` với các giá trị `x` khác nhau đôi một rời nhau, xác suất của hợp bằng tổng xác suất từng giá trị.

Ví dụ nếu `X` là số mặt ngửa trong ba lần tung đồng xu công bằng, ta có bảng PMF:

| `x` | `p_X(x)=P(X=x)` |
|---:|---:|
| 0 | `1/8` |
| 1 | `3/8` |
| 2 | `3/8` |
| 3 | `1/8` |

Kiểm tra tổng:

```text
1/8 + 3/8 + 3/8 + 1/8 = 1
```

Xác suất có ít nhất hai mặt ngửa:

```text
P(X ≥ 2) = p_X(2) + p_X(3)
         = 3/8 + 1/8
         = 1/2
```

Xác suất có nhiều nhất một mặt ngửa:

```text
P(X ≤ 1) = p_X(0) + p_X(1)
         = 1/8 + 3/8
         = 1/2
```

## 6. Xây dựng PMF bằng cách đếm kết quả sơ cấp

Nếu không gian mẫu hữu hạn và mọi kết quả sơ cấp đồng khả năng, có thể tính:

```text
p_X(x) = |{ω∈Ω : X(ω)=x}| / |Ω|
```

Đây là cách đếm số kết quả tạo ra giá trị `x`, chia cho tổng số kết quả.

### 6.1. Ví dụ: tổng điểm của hai xúc xắc

Gieo hai xúc xắc cân đối, phân biệt được xúc xắc thứ nhất và thứ hai. Không gian mẫu gồm `6×6=36` cặp có thứ tự `(i,j)`. Đặt:

```text
X(i,j) = i + j
```

`X` nhận các giá trị từ `2` đến `12`. Số cặp tạo mỗi tổng lần lượt là:

| Tổng `x` | Số cặp | `p_X(x)` |
|---:|---:|---:|
| 2 | 1 | `1/36` |
| 3 | 2 | `2/36` |
| 4 | 3 | `3/36` |
| 5 | 4 | `4/36` |
| 6 | 5 | `5/36` |
| 7 | 6 | `6/36` |
| 8 | 5 | `5/36` |
| 9 | 4 | `4/36` |
| 10 | 3 | `3/36` |
| 11 | 2 | `2/36` |
| 12 | 1 | `1/36` |

PMF tăng từ tổng `2` tới `7`, rồi giảm đối xứng. Tổng số cặp là:

```text
1+2+3+4+5+6+5+4+3+2+1 = 36
```

Vì vậy tổng xác suất bằng `1`. Đặc biệt, `P(X=7)=6/36=1/6`, lớn hơn xác suất nhận tổng `2` hoặc `12`.

### 6.2. Vì sao phải phân biệt cặp có thứ tự?

Kết quả `(1,6)` và `(6,1)` là hai kết quả sơ cấp khác nhau vì xúc xắc thứ nhất và thứ hai được phân biệt. Cả hai đều tạo tổng `7`, nên cùng đóng góp vào `P(X=7)`. Nếu chỉ liệt kê các cặp không thứ tự mà quên trọng số tương ứng, PMF sẽ sai.

## 7. Các phân phối rời rạc thường gặp

PMF của nhiều mô hình quen thuộc có dạng chuẩn. Nhận diện được mô hình giúp viết công thức nhanh và kiểm tra giả thiết.

### 7.1. Phân phối Bernoulli

Biến ngẫu nhiên `X` có phân phối Bernoulli với tham số `p` nếu biểu diễn một phép thử có hai kết quả, thường mã hóa thành thành công `1` và thất bại `0`:

```text
P(X=1)=p
P(X=0)=1-p
0 ≤ p ≤ 1
```

Với `0 < p < 1`, có thể viết gọn PMF:

```text
p_X(x) = p^x (1-p)^(1-x), x∈{0,1}
```

Ở hai trường hợp biên `p=0` hoặc `p=1`, dùng trực tiếp `P(X=1)=p` và `P(X=0)=1-p` để tránh quy ước về lũy thừa `0⁰`.

Ví dụ, `X=1` nếu một yêu cầu API thành công và `X=0` nếu thất bại. Tham số `p` là xác suất thành công của một yêu cầu trong mô hình.

### 7.2. Phân phối nhị thức

Thực hiện `n` phép thử Bernoulli độc lập, mỗi phép thử có xác suất thành công `p`. Đặt `X` là tổng số lần thành công. Khi đó `X` có phân phối nhị thức:

```text
X ~ Binomial(n,p)
P(X=k) = C(n,k) p^k (1-p)^(n-k)
k = 0,1,...,n
```

`C(n,k)` là số cách chọn `k` phép thử thành công trong `n` vị trí. Mỗi mẫu có đúng `k` lần thành công có xác suất `p^k(1-p)^(n-k)`; nhân với số mẫu cho ta PMF.

Ví dụ, kiểm tra `5` gói tin độc lập, mỗi gói có xác suất lỗi `p=0.1`. Xác suất có đúng hai gói lỗi là:

```text
P(X=2) = C(5,2)(0.1)²(0.9)³
       = 10 × 0.01 × 0.729
       = 0.0729
```

### 7.3. Phân phối hình học

Thực hiện các phép thử Bernoulli độc lập với xác suất thành công `p`, và đặt `X` là số thứ tự của phép thử đầu tiên thành công. Khi đó `X` có support `{1,2,3,...}` và:

```text
P(X=k) = (1-p)^(k-1) p, k=1,2,...
```

Để lần đầu thành công ở phép thử thứ `k`, cần `k−1` lần đầu thất bại rồi phép thử thứ `k` thành công.

Nếu định nghĩa biến ngẫu nhiên là **số lần thất bại trước thành công đầu tiên**, support bắt đầu từ `0` và PMF trở thành:

```text
P(Y=k) = (1-p)^k p, k=0,1,2,...
```

Hai quy ước chỉ khác nhau một đơn vị: `X=Y+1`. Khi dùng phân phối hình học, phải nêu rõ biến đếm số phép thử hay số lần thất bại.

### 7.4. Phân phối Poisson

Biến ngẫu nhiên `X` có phân phối Poisson tham số `λ>0` nếu:

```text
P(X=k) = e^(-λ) λ^k / k!, k=0,1,2,...
```

Phân phối này thường mô hình hóa số sự kiện xảy ra trong một khoảng thời gian hoặc vùng quan sát khi các sự kiện xuất hiện độc lập với tốc độ trung bình ổn định trong mô hình phù hợp.

Ví dụ, nếu số yêu cầu đến một hàng đợi trong một phút được mô hình hóa Poisson với `λ=3`, xác suất không có yêu cầu nào trong phút đó là:

```text
P(X=0) = e^(-3) 3^0 / 0! = e^(-3)
```

Poisson là một mô hình giả định; dữ liệu thực tế cần được kiểm tra xem có phù hợp với giả thiết về tốc độ và tính độc lập hay không.

## 8. Hàm phân phối tích lũy (CDF)

Bên cạnh PMF, ta thường dùng **hàm phân phối tích lũy** (cumulative distribution function, CDF):

```text
F_X(x) = P(X ≤ x)
```

Với biến ngẫu nhiên rời rạc:

```text
F_X(x) = Σ_{t∈S_X, t≤x} p_X(t)
```

CDF cộng dồn xác suất từ các giá trị nhỏ nhất tới `x`. Nó có các tính chất:

- Không giảm: nếu `x₁≤x₂` thì `F_X(x₁)≤F_X(x₂)`.
- Bị chặn: `0≤F_X(x)≤1`.
- Liên tục phải: `lim_{t↓x}F_X(t)=F_X(x)`.
- `lim_{x→−∞}F_X(x)=0` và `lim_{x→∞}F_X(x)=1`.

Với biến rời rạc, CDF là hàm bậc thang; độ nhảy tại `x` bằng `P(X=x)`:

```text
p_X(x) = F_X(x) - lim_{t↑x} F_X(t)
```

Ví dụ với số mặt ngửa trong ba lần tung đồng xu, `F_X(1)=P(X≤1)=1/8+3/8=1/2`.

## 9. Biến cố biểu diễn qua biến ngẫu nhiên

PMF giúp chuyển các câu hỏi về biến ngẫu nhiên thành tổng xác suất trên support:

```text
P(X=x) = p_X(x)
P(X≤a) = Σ_{x≤a} p_X(x)
P(X>a) = 1 - F_X(a)
P(a<X≤b) = F_X(b) - F_X(a)
```

Với ngưỡng thực `a`, cần nhớ `X` có thể chỉ nhận giá trị nguyên hoặc một tập rời rạc khác. Ví dụ `P(X<2.5)` với `X` nguyên không âm bằng `P(X≤2)`.

Đối với một hàm `g`, biến cố `{g(X)∈B}` cũng có thể tính bằng cách cộng PMF của mọi giá trị `x` sao cho `g(x)∈B`:

```text
P(g(X)∈B) = Σ_{x∈S_X, g(x)∈B} p_X(x)
```

## 10. Phân phối của hàm biến ngẫu nhiên

Nếu `Y=g(X)`, `Y` cũng là biến ngẫu nhiên rời rạc khi `X` rời rạc. PMF của `Y` được tính bằng cách cộng xác suất của mọi giá trị `x` ánh xạ tới cùng một giá trị `y`:

```text
p_Y(y) = P(Y=y)
       = Σ_{x∈S_X : g(x)=y} p_X(x)
```

Không được chỉ thay `x` bằng `g(x)` trong PMF nếu nhiều giá trị `x` có cùng ảnh `y`.

Ví dụ, `X` là kết quả gieo xúc xắc cân đối và `Y=1` nếu `X` chẵn, `Y=0` nếu `X` lẻ. Khi đó:

```text
P(Y=1) = P(X∈{2,4,6}) = 3/6 = 1/2
P(Y=0) = P(X∈{1,3,5}) = 3/6 = 1/2
```

`Y` là biến Bernoulli với `p=1/2`. Ba giá trị đầu vào khác nhau cùng được gom thành một giá trị đầu ra, nên phải cộng xác suất của chúng.

## 11. Kỳ vọng của biến ngẫu nhiên rời rạc

Kỳ vọng là giá trị trung bình có trọng số theo xác suất. Với support hữu hạn, hoặc chuỗi hội tụ tuyệt đối thích hợp:

```text
E[X] = Σ_{x∈S_X} x p_X(x)
```

Với biến không âm, tổng có thể được mở rộng theo nghĩa giới hạn của các tổng riêng phần; kỳ vọng có thể vô hạn. Công thức kỳ vọng là một đại lượng suy ra từ PMF, không phải một giá trị mà `X` nhất thiết phải nhận.

Ví dụ với xúc xắc cân đối:

```text
E[X] = 1·(1/6) + 2·(1/6) + ... + 6·(1/6)
     = 21/6 = 3.5
```

Xúc xắc không có mặt `3.5`; kỳ vọng là trung bình dài hạn của kết quả qua nhiều lần thử độc lập trong cùng mô hình.

## 12. Cách kiểm tra một bảng PMF

Giả sử một bảng đề xuất các giá trị `p_X(x)`. Để xác nhận đó là PMF hợp lệ, hãy kiểm tra:

1. Mọi xác suất đều không âm.
2. Tổng xác suất trên tất cả giá trị có thể nhận bằng `1`.
3. Các giá trị ngoài support có xác suất `0`.
4. Mô hình sinh ra các xác suất phù hợp với giả thiết của phép thử.

Ví dụ bảng sau không phải PMF hợp lệ:

| `x` | `p_X(x)` |
|---:|---:|
| 0 | 0.2 |
| 1 | 0.5 |
| 2 | 0.4 |

Tất cả xác suất không âm, nhưng tổng là `1.1`, vượt quá `1`. Bảng này không thể mô tả một phân phối xác suất.

Một bảng có tổng bằng `1` nhưng chứa xác suất âm cũng không hợp lệ. Cả hai điều kiện đều bắt buộc.

## 13. Ứng dụng trong khoa học máy tính

**Số lỗi trong một lô xử lý:** biến ngẫu nhiên `X` đếm số bản ghi lỗi trong `n` bản ghi. Nếu mỗi bản ghi lỗi độc lập với xác suất `p`, mô hình nhị thức có thể mô tả PMF.

**Số yêu cầu đến hệ thống:** biến ngẫu nhiên `N` đếm số yêu cầu trong một khoảng thời gian. Phân phối Poisson có thể là mô hình gần đúng khi các giả thiết về quá trình đến phù hợp.

**Số lần thử để thành công:** biến ngẫu nhiên hình học mô tả số lần thử cho tới khi một yêu cầu được xử lý thành công, với các lần thử độc lập và xác suất thành công ổn định.

**Đầu ra thuật toán ngẫu nhiên:** `X` có thể đếm số lần thuật toán chọn một nhánh, số phép băm va chạm hoặc số vòng lặp. PMF mô tả xác suất từng mức chi phí hoặc kết quả.

**Mô phỏng Monte Carlo:** mỗi lần chạy tạo một giá trị của biến ngẫu nhiên. PMF lý thuyết giúp so sánh tần suất mô phỏng với mô hình xác suất dự kiến.

## 14. Những lỗi thường gặp

1. **Nhầm kết quả sơ cấp với biến ngẫu nhiên:** kết quả là `ω`; biến ngẫu nhiên là hàm `X(ω)`.
2. **Nghĩ biến ngẫu nhiên phải nhận mọi số thực:** biến rời rạc chỉ nhận hữu hạn hoặc đếm được giá trị.
3. **Chỉ đếm một kết quả khi nhiều kết quả cho cùng giá trị:** phải cộng xác suất của toàn bộ biến cố `{X=x}`.
4. **Quên tổng PMF bằng một:** tổng nhỏ hơn hoặc lớn hơn `1` là dấu hiệu bảng sai hoặc thiếu giá trị.
5. **Cho phép xác suất âm:** PMF luôn không âm.
6. **Dùng `|A|/|Ω|` khi kết quả không đồng khả năng:** phải cộng xác suất thực của các kết quả.
7. **Nhầm PMF với PDF:** PMF cho xác suất tại từng giá trị rời rạc; PDF là mật độ của biến liên tục.
8. **Nhầm số lần thử với số lần thất bại trong phân phối hình học:** hai quy ước có support bắt đầu từ `1` và `0`.
9. **Giả định các phép thử độc lập khi dùng phân phối nhị thức:** công thức nhị thức yêu cầu các phép thử độc lập và cùng xác suất thành công.
10. **Biến đổi PMF bằng phép thay thế trực tiếp:** nếu nhiều `x` cho cùng `g(x)`, phải cộng các xác suất tương ứng.
11. **Coi kỳ vọng là giá trị chắc chắn sẽ xuất hiện:** kỳ vọng có thể không thuộc support.
12. **Dùng mô hình Poisson mà không kiểm tra giả thiết:** phân phối là mô hình toán học, không tự động phù hợp với mọi dữ liệu đếm.

## 15. Quy trình xây dựng PMF

1. Xác định phép thử, không gian mẫu `Ω` và xác suất của kết quả sơ cấp.
2. Định nghĩa biến ngẫu nhiên `X:Ω→ℝ` bằng lời và bằng công thức.
3. Xác định tập giá trị có thể nhận `S_X`.
4. Với mỗi `x∈S_X`, mô tả biến cố `{X=x}`.
5. Tính `p_X(x)=P(X=x)` bằng đếm hoặc cộng xác suất các kết quả sơ cấp.
6. Kiểm tra `p_X(x)≥0` và tổng PMF bằng `1`.
7. Tính các xác suất cần hỏi bằng cách cộng PMF trên tập giá trị phù hợp.
8. Nếu cần phân phối của `g(X)`, gom tất cả giá trị đầu vào có cùng ảnh rồi cộng xác suất.
9. Ghi rõ các giả thiết như đồng khả năng, độc lập và xác suất thành công không đổi.

## 16. Tự kiểm tra

1. Biến ngẫu nhiên là gì? Đáp án: một hàm từ không gian mẫu đến tập số thực.
2. Khi nào biến ngẫu nhiên là rời rạc? Khi tập giá trị nó có thể nhận là hữu hạn hoặc đếm được.
3. PMF được định nghĩa thế nào? `p_X(x)=P(X=x)`.
4. Hai điều kiện cơ bản của PMF là gì? Không âm và tổng trên support bằng `1`.
5. Nếu nhiều kết quả sơ cấp cho cùng giá trị `x`, tính `P(X=x)` thế nào? Cộng xác suất của tất cả kết quả đó.
6. Với số mặt ngửa trong ba lần tung đồng xu công bằng, `P(X=2)` bằng bao nhiêu? `3/8`.
7. Tổng hai xúc xắc có xác suất nhận `7` bằng bao nhiêu? `6/36=1/6`.
8. Phân phối Bernoulli nhận những giá trị nào? `0` và `1`.
9. Phân phối nhị thức đếm đại lượng gì? Số lần thành công trong một số phép thử Bernoulli độc lập cùng xác suất.
10. CDF của `X` là gì? `F_X(x)=P(X≤x)`.
11. Nếu `Y=g(X)` và nhiều giá trị `x` cho cùng `y`, PMF của `Y` được tính thế nào? Cộng PMF của tất cả `x` thỏa `g(x)=y`.
12. Kỳ vọng có nhất thiết thuộc support không? Không; kỳ vọng là trung bình có trọng số theo xác suất.

Biến ngẫu nhiên rời rạc biến kết quả của phép thử thành một đại lượng số có thể phân tích. PMF mô tả đầy đủ xác suất của từng giá trị và cho phép tính xác suất của mọi tập giá trị bằng phép cộng. Khi xây dựng PMF, hãy xác định rõ ánh xạ từ kết quả sang giá trị, gom đủ các kết quả cùng ảnh, rồi kiểm tra không âm và tổng bằng một trước khi dùng phân phối để phân tích hệ thống hoặc thuật toán.
