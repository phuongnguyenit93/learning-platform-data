# Phân phối nhị thức âm và quy ước đếm

Trong module **Computer Science Mathematical Foundations**, phân phối nhị thức âm mô hình hóa số lần thất bại xuất hiện trước khi đạt đủ một số lần thành công cố định trong các phép thử Bernoulli độc lập. Phân phối này phù hợp với những câu hỏi như cần bao nhiêu yêu cầu lỗi trước khi có đủ `r` yêu cầu thành công, hoặc phải thực hiện bao nhiêu lần thử để đạt lần thành công thứ `r`. Có hai quy ước đếm phổ biến: đếm số lần thất bại và đếm tổng số phép thử. Hai biến ngẫu nhiên chỉ khác nhau một lượng `r`, nhưng PMF và miền giá trị được viết khác nhau.

## 1. Mô hình phép thử Bernoulli lặp lại

Xét một chuỗi phép thử độc lập, mỗi phép thử chỉ có hai kết quả:

- Thành công, với xác suất `p`.
- Thất bại, với xác suất `q = 1-p`.

Giả sử xác suất thành công `p` không đổi qua các lần thử và `0 < p ≤ 1`. Ta dừng khi quan sát đủ `r` lần thành công, trong đó `r` là số nguyên dương cố định.

Ví dụ:

- Gửi lại một yêu cầu cho đến khi máy chủ phản hồi thành công `r` lần.
- Kiểm thử các bản dựng độc lập cho đến khi có `r` bản dựng vượt qua.
- Thử một thao tác truyền dữ liệu cho đến khi nhận đủ `r` gói được xác nhận.
- Đếm số hồ sơ không đạt trước khi thu thập đủ `r` hồ sơ đạt yêu cầu.

Điều kiện độc lập và xác suất thành công không đổi là phần cốt lõi của mô hình. Nếu các lần thử phụ thuộc nhau hoặc xác suất thành công thay đổi theo thời gian, công thức nhị thức âm chuẩn có thể không còn phù hợp.

## 2. Hai quy ước đếm thường gặp

Đặt `r` là số lần thành công cần đạt. Có hai cách định nghĩa biến ngẫu nhiên.

### 2.1. Đếm số lần thất bại trước thành công thứ r

Đặt `X` là **tổng số lần thất bại xảy ra trước khi đạt thành công thứ `r`**. Khi đó:

- `X` có thể bằng `0` nếu `r` phép thử đầu tiên đều thành công.
- `X` có thể bằng `1, 2, 3, ...` tùy số lần thất bại xuất hiện trước thành công thứ `r`.
- Miền giá trị là `{0,1,2,...}`.

Đây là quy ước phổ biến trong nhiều tài liệu xác suất:

```text
X ~ NegativeBinomial(r, p)
X = số thất bại trước thành công thứ r
```

### 2.2. Đếm tổng số phép thử cho đến thành công thứ r

Đặt `Y` là **tổng số phép thử cần thực hiện để đạt thành công thứ `r`**, tính cả các lần thành công và thất bại.

Vì phải có ít nhất `r` lần thành công:

```text
Y ∈ {r, r+1, r+2, ...}
```

Mỗi khi kết thúc ở thành công thứ `r`, tổng số phép thử gồm đúng `r` lần thành công và `X` lần thất bại. Do đó:

```text
Y = X + r
X = Y - r
```

Đây là hai cách đếm cùng một quá trình. Khi đọc công thức hoặc dùng thư viện lập trình, luôn kiểm tra biến đang đếm thất bại hay tổng số phép thử.

## 3. Hàm khối xác suất khi đếm số thất bại

Với `X` là số lần thất bại trước thành công thứ `r`, để `X=k` xảy ra:

1. Tổng cộng phải có `k+r` phép thử.
2. Phép thử cuối cùng bắt buộc là thành công thứ `r`.
3. Trong `k+r-1` phép thử đầu, phải có đúng `r-1` lần thành công và `k` lần thất bại.

Ta chọn vị trí của `r-1` lần thành công trong `k+r-1` vị trí đầu. Số cách là:

```text
C(k+r-1, r-1)
```

Mỗi chuỗi như vậy có xác suất `p^r q^k`, vì chứa `r` lần thành công và `k` lần thất bại. Do đó PMF là:

```text
P(X=k) = C(k+r-1, r-1) p^r (1-p)^k
k = 0, 1, 2, ...
```

Trong đó `C(n,j)` là hệ số nhị thức, `p` là xác suất thành công và `q=1-p` là xác suất thất bại.

### 3.1. Kiểm tra các giá trị đầu

Với `k=0`, không có lần thất bại nào trước thành công thứ `r`; `r` phép thử đầu đều phải thành công:

```text
P(X=0) = C(r-1, r-1) p^r = p^r
```

Với `k=1`, có đúng một lần thất bại trước khi đạt đủ `r` lần thành công:

```text
P(X=1) = C(r, r-1) p^r q = r p^r q
```

Điều này hợp lý vì lần thất bại duy nhất có thể nằm ở một trong `r` vị trí trước thành công cuối cùng.

## 4. Hàm khối xác suất khi đếm tổng số phép thử

Với `Y=X+r`, đặt `n` là tổng số phép thử. Để thành công thứ `r` xuất hiện đúng ở phép thử `n`:

- Phép thử thứ `n` là thành công.
- Trong `n-1` phép thử trước, có đúng `r-1` lần thành công.
- Số lần thất bại trước đó là `n-r`.

Có `C(n-1,r-1)` cách chọn vị trí của `r-1` lần thành công trong `n-1` vị trí đầu. Mỗi chuỗi có xác suất `p^r q^(n-r)`. Vì vậy:

```text
P(Y=n) = C(n-1, r-1) p^r (1-p)^(n-r)
n = r, r+1, r+2, ...
```

Công thức này tương đương công thức của `X`: thay `k=n-r` ta có:

```text
P(Y=n) = P(X=n-r)
```

### 4.1. Vì sao hệ số tổ hợp khác nhau?

Trong quy ước `X=k`, ta chọn vị trí `r-1` thành công trong `k+r-1` phép thử đầu, vì phép thử cuối đã được cố định là thành công thứ `r`.

Trong quy ước `Y=n`, ta chọn vị trí `r-1` thành công trong `n-1` phép thử đầu, rồi phép thử thứ `n` là thành công cuối.

Do `n=k+r`, hai hệ số thực chất giống nhau:

```text
C(k+r-1, r-1) = C(n-1, r-1)
```

## 5. Ví dụ đầy đủ với r = 3

Một hệ thống xử lý từng yêu cầu độc lập. Mỗi yêu cầu có xác suất thành công `p=0.6`, xác suất thất bại `q=0.4`. Ta dừng khi nhận đủ `3` yêu cầu thành công.

Đặt `X` là số yêu cầu thất bại trước thành công thứ ba. Xác suất có đúng hai lần thất bại là:

```text
P(X=2) = C(2+3-1, 3-1) (0.6)^3 (0.4)^2
       = C(4,2) × 0.216 × 0.16
       = 6 × 0.03456
       = 0.20736
```

Trong quy ước đếm tổng số phép thử, sự kiện tương ứng là đạt thành công thứ ba đúng ở lần thử thứ `5`:

```text
P(Y=5) = C(5-1, 3-1) (0.6)^3 (0.4)^(5-3)
       = C(4,2) × 0.216 × 0.16
       = 0.20736
```

Hai kết quả bằng nhau vì `Y=X+3`; `X=2` tương ứng với `Y=5`.

## 6. Một ví dụ khác: thành công thứ hai

Giả sử mỗi lần kiểm thử có xác suất vượt qua `p=0.8`. Ta muốn biết xác suất cần đúng `4` lần thất bại trước khi có thành công thứ hai.

Với `r=2`, `k=4`, `q=0.2`:

```text
P(X=4) = C(4+2-1, 2-1) (0.8)^2 (0.2)^4
       = C(5,1) × 0.64 × 0.0016
       = 5 × 0.001024
       = 0.00512
```

Trong cách đếm tổng số phép thử, đây là xác suất thành công thứ hai xuất hiện ở lần thử thứ `6`.

## 7. Phân phối hình học là trường hợp đặc biệt

Phân phối hình học mô tả số lần thất bại trước thành công đầu tiên, hoặc tổng số phép thử cho đến thành công đầu tiên, tùy quy ước.

Khi `r=1`, công thức nhị thức âm cho số lần thất bại trở thành:

```text
P(X=k) = C(k,0) p(1-p)^k
       = p(1-p)^k, k=0,1,2,...
```

Đây là phân phối hình học theo quy ước đếm số thất bại.

Nếu `Y=X+1` là số thứ tự của phép thử thành công đầu tiên thì:

```text
P(Y=n) = p(1-p)^(n-1), n=1,2,3,...
```

Vì vậy, phân phối hình học là trường hợp `r=1` của phân phối nhị thức âm.

## 8. Quan hệ với phân phối nhị thức

Hai phân phối cùng dựa trên các phép thử Bernoulli độc lập với xác suất thành công `p`, nhưng điều kiện dừng khác nhau:

| Phân phối | Điều được cố định | Biến ngẫu nhiên đếm |
|---|---|---|
| Nhị thức `Binomial(n,p)` | Số phép thử `n` | Số lần thành công trong `n` phép thử |
| Nhị thức âm `NegativeBinomial(r,p)` | Số lần thành công mục tiêu `r` | Số lần thất bại trước thành công thứ `r` |

Với phân phối nhị thức, số phép thử cố định còn số lần thành công thay đổi. Với phân phối nhị thức âm, số lần thành công được cố định còn số lần thất bại và tổng số phép thử thay đổi.

Ví dụ:

- “Trong `10` yêu cầu, có bao nhiêu yêu cầu thành công?” là bài toán nhị thức.
- “Cần bao nhiêu yêu cầu thất bại trước khi có `10` yêu cầu thành công?” là bài toán nhị thức âm.

## 9. Kỳ vọng và phương sai

Giả sử `0<p≤1`, `r` là số nguyên dương và các phép thử độc lập. Ta có thể phân rã `X` thành tổng số lần thất bại giữa các lần thành công liên tiếp:

```text
X = G₁ + G₂ + ... + Gᵣ
```

Trong đó mỗi `Gᵢ` là số lần thất bại trước một lần thành công kế tiếp. Các `Gᵢ` độc lập và cùng có phân phối hình học theo quy ước đếm thất bại:

```text
P(Gᵢ=k) = p(1-p)^k, k=0,1,2,...
E[Gᵢ] = (1-p)/p
Var(Gᵢ) = (1-p)/p²
```

Do kỳ vọng cộng được và phương sai cộng với các biến độc lập:

```text
E[X] = r(1-p)/p
Var(X) = r(1-p)/p²
```

Với `Y=X+r` là tổng số phép thử:

```text
E[Y] = E[X] + r = r/p
Var(Y) = Var(X) = r(1-p)/p²
```

Thêm một hằng số làm thay đổi kỳ vọng nhưng không làm thay đổi phương sai.

### 9.1. Kiểm tra trực giác

- Khi `p` tăng, mỗi lần thử dễ thành công hơn, nên số lần thất bại kỳ vọng giảm.
- Khi `r` tăng, cần nhiều lần thành công hơn, nên số lần thất bại và tổng số phép thử kỳ vọng đều tăng.
- Khi `p=1`, mọi lần thử đều thành công: `X=0`, `Y=r`, phương sai bằng `0`.

## 10. Hàm sinh xác suất

Với quy ước `X` đếm số thất bại, hàm sinh xác suất (probability generating function, PGF) là:

```text
G_X(z) = E[z^X]
       = (p / (1-(1-p)z))^r
```

Biểu thức có hiệu lực khi `|(1-p)z|<1` và có thể được dùng để suy ra các moment bằng đạo hàm tại `z=1` khi các đạo hàm cần thiết tồn tại.

Vì `Y=X+r`, PGF của tổng số phép thử là:

```text
G_Y(z) = z^r G_X(z)
```

PGF cho thấy phân phối nhị thức âm là tổng của `r` biến hình học độc lập cùng tham số, đồng thời giúp tính phân phối của tổng các biến đếm độc lập có cùng `p`.

## 11. Quan hệ đệ quy giữa các xác suất

Đặt:

```text
p_k = P(X=k)
```

Với `0<p≤1`, từ PMF và tỷ số hai hệ số nhị thức liên tiếp:

```text
p₀ = p^r
pₖ₊₁ = pₖ × (1-p) × (k+r)/(k+1)
```

Quan hệ này cho phép tính PMF lần lượt mà không phải tính lại giai thừa và hệ số nhị thức ở mỗi giá trị.

Ví dụ giả mã:

```text
negative_binomial_pmf(r, p, K):
    q = 1 - p
    prob = p^r
    output[0] = prob

    for k = 0 .. K-1:
        prob = prob * q * (k+r)/(k+1)
        output[k+1] = prob

    return output
```

Thuật toán trên tính xác suất cho `k=0,...,K`. Tổng các xác suất được tính đến `K` thường nhỏ hơn `1` vì còn xác suất ở phần đuôi `X>K`; không nên chuẩn hóa lại nếu mục tiêu là giữ nguyên PMF lý thuyết.

## 12. Mô hình hóa số đếm có phương sai lớn hơn kỳ vọng

Với quy ước đếm thất bại:

```text
μ = E[X] = r(1-p)/p
Var(X) = r(1-p)/p²
```

Do đó:

```text
Var(X) = μ/p = μ + μ²/r
```

Với `0<p<1`, phương sai lớn hơn kỳ vọng. Đặc tính này được gọi là **quá phân tán** (overdispersion). Nó khiến phân phối nhị thức âm hữu ích khi dữ liệu đếm biến động nhiều hơn mức mà mô hình Poisson đơn giản thường mô tả.

Nếu biết kỳ vọng `μ` và chọn tham số hình dạng `r`, ta có thể viết:

```text
p = r/(r+μ)
1-p = μ/(r+μ)
Var(X) = μ + μ²/r
```

`r` càng lớn thì phần `μ²/r` càng nhỏ; khi `r` tăng trong khi giữ `μ` cố định, phân phối nhị thức âm tiến gần phân phối Poisson có kỳ vọng `μ`.

## 13. Điều kiện và giới hạn của mô hình

Phân phối nhị thức âm chuẩn dựa trên các giả thiết:

1. Mỗi phép thử có hai kết quả: thành công hoặc thất bại.
2. Các phép thử độc lập với nhau.
3. Xác suất thành công `p` giống nhau ở mọi phép thử.
4. Quá trình dừng ngay khi đạt đủ `r` lần thành công.
5. `r` là số nguyên dương cố định trong mô hình đếm cơ bản.

Nếu xác suất thành công thay đổi theo lần thử, hoặc kết quả lần trước ảnh hưởng đến lần sau, công thức PMF chuẩn có thể không mô tả đúng dữ liệu.

Nếu `p=0`, thành công không bao giờ xảy ra, nên thời điểm đạt thành công thứ `r` là vô hạn; không có phân phối xác suất chuẩn trên các số nguyên hữu hạn cho `X` hoặc `Y`. Nếu `p=1`, phân phối suy biến tại `X=0` và `Y=r`.

## 14. Không có tính không nhớ tổng quát khi r > 1

Phân phối hình học (`r=1`) có tính chất không nhớ: nếu đã thất bại một số lần mà chưa thành công, số lần thất bại còn lại có cùng phân phối như ban đầu.

Với phân phối nhị thức âm có `r>1`, số lần thất bại còn lại phụ thuộc vào số lần thành công đã đạt được. Nếu đã đạt `j` thành công, ta chỉ cần thêm `r-j` thành công nữa; số thất bại còn lại có phân phối nhị thức âm với tham số hình dạng `r-j`.

Do đó không nên áp dụng tính không nhớ của phân phối hình học cho toàn bộ phân phối nhị thức âm khi `r>1`.

## 15. Ứng dụng trong khoa học máy tính

**Thử lại yêu cầu mạng:** mỗi lần gửi có xác suất thành công `p`; biến ngẫu nhiên đếm số lần gửi thất bại trước khi nhận đủ `r` xác nhận thành công. Mô hình cần giả định các lần thử độc lập và xác suất thành công ổn định.

**Kiểm thử phần mềm:** một phép thử tự động có xác suất vượt qua `p`. Ta có thể mô hình hóa số lần thất bại trước khi thu được `r` lần vượt qua, chẳng hạn để ước lượng công sức kiểm thử khi tỷ lệ thành công thấp.

**Thu thập dữ liệu hợp lệ:** nếu mỗi bản ghi được chấp nhận độc lập với xác suất `p`, số bản ghi bị loại trước khi thu được `r` bản ghi hợp lệ có thể được mô tả bằng phân phối nhị thức âm.

**Đếm sự kiện hiếm:** khi dữ liệu đếm có phương sai lớn hơn kỳ vọng, phân phối nhị thức âm có thể mô hình hóa độ biến thiên tốt hơn Poisson, sau khi kiểm tra các giả thiết và cách sinh dữ liệu.

Không nên kết luận rằng mọi số lần thử trong hệ thống đều tuân theo phân phối nhị thức âm. Cần kiểm tra tính độc lập, tính ổn định của xác suất thành công và cơ chế dừng thực tế.

## 16. Quy trình chọn đúng quy ước và tính xác suất

1. Xác định phép thử Bernoulli và ý nghĩa của “thành công”.
2. Xác định xác suất thành công `p` và xác suất thất bại `q=1-p`.
3. Xác định số thành công mục tiêu `r`.
4. Đọc kỹ biến cần đếm: số thất bại `X` hay tổng số phép thử `Y`.
5. Nếu đếm thất bại, dùng `k=0,1,2,...` và PMF `C(k+r-1,r-1)p^r q^k`.
6. Nếu đếm tổng số phép thử, dùng `n=r,r+1,...` và PMF `C(n-1,r-1)p^r q^(n-r)`.
7. Kiểm tra sự kiện trong đề có đúng là thành công thứ `r` xuất hiện ở lần thử cuối hay không.
8. Với kỳ vọng và phương sai, dùng công thức đúng với quy ước đã chọn.
9. Kiểm tra các giả thiết độc lập, xác suất không đổi và điều kiện dừng.
10. Đối chiếu kết quả bằng một trường hợp nhỏ, chẳng hạn `k=0` hoặc `n=r`.

## 17. Những lỗi thường gặp

1. **Nhầm số thất bại với tổng số phép thử:** hai biến khác nhau đúng `r` đơn vị.
2. **Dùng sai miền giá trị:** số thất bại bắt đầu từ `0`, tổng số phép thử bắt đầu từ `r`.
3. **Dùng sai hệ số tổ hợp:** đếm thất bại dùng `C(k+r-1,r-1)`; đếm tổng phép thử dùng `C(n-1,r-1)`.
4. **Quên xác suất thành công cuối cùng:** sự kiện dừng ở thành công thứ `r`, nên phép thử cuối phải là thành công.
5. **Đổi vai trò `p` và `1-p`:** lũy thừa của `p` là số lần thành công `r`; lũy thừa của `q` là số lần thất bại.
6. **Nhầm với phân phối nhị thức:** nhị thức cố định số phép thử; nhị thức âm cố định số lần thành công.
7. **Quên trường hợp `r=1`:** đây là phân phối hình học theo quy ước tương ứng.
8. **Dùng giả thiết độc lập mà không kiểm tra:** các lần thử phụ thuộc nhau làm thay đổi phân phối.
9. **Coi `p=0` là phân phối hợp lệ trên số nguyên hữu hạn:** khi không có khả năng thành công, quá trình không đạt mục tiêu.
10. **Cho rằng mọi phân phối nhị thức âm đều không nhớ:** tính không nhớ chỉ thuộc trường hợp hình học `r=1`.
11. **Chuẩn hóa tổng PMF bị cắt cụt thành một:** nếu chỉ tính tới `K`, phần đuôi còn lại vẫn có xác suất dương.
12. **Dùng nhị thức âm cho dữ liệu chỉ vì phương sai lớn:** cần kiểm tra cơ chế sinh và các giả thiết, không chỉ so sánh hai thống kê.

## 18. Tự kiểm tra

1. Phân phối nhị thức âm mô hình hóa điều gì? Đáp án: số thất bại trước khi đạt một số thành công cố định, hoặc tổng số phép thử cho đến thành công mục tiêu theo quy ước tương ứng.
2. Với `X` đếm số thất bại trước thành công thứ `r`, support là gì? `{0,1,2,...}`.
3. PMF của `X` là gì? `P(X=k)=C(k+r-1,r-1)p^r(1-p)^k`.
4. Nếu `Y` đếm tổng số phép thử, quan hệ giữa `X` và `Y` là gì? `Y=X+r`.
5. Support của `Y` là gì? `{r,r+1,r+2,...}`.
6. Vì sao có hệ số `C(k+r-1,r-1)`? Vì chọn vị trí của `r−1` thành công trong `k+r−1` phép thử trước thành công cuối.
7. Khi `r=1`, phân phối nhị thức âm trở thành phân phối nào? Phân phối hình học.
8. Phân phối nhị thức và nhị thức âm khác nhau ở điều kiện nào? Nhị thức cố định số phép thử; nhị thức âm cố định số thành công mục tiêu.
9. Kỳ vọng số thất bại là gì? `r(1-p)/p`.
10. Phương sai số thất bại là gì? `r(1-p)/p²`.
11. Nếu `p=1`, `X` và `Y` bằng bao nhiêu? `X=0`, `Y=r` với xác suất `1`.
12. Khi `r>1`, phân phối nhị thức âm có tính không nhớ như phân phối hình học không? Không.

Phân phối nhị thức âm mô tả quá trình thử độc lập cho đến khi đạt đủ `r` lần thành công. Công thức có thể đếm số thất bại hoặc tổng số phép thử; hai quy ước liên hệ qua `Y=X+r`. Hãy xác định rõ biến đang đếm, dùng đúng support và hệ số tổ hợp, rồi kiểm tra giả thiết độc lập cùng xác suất thành công không đổi trước khi áp dụng mô hình.
