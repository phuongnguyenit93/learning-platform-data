# Độ nhạy của bài toán và số điều kiện

Trong module **Computer Science Mathematical Foundations**, tính toán số nghiên cứu cách biểu diễn và giải các bài toán toán học bằng số hữu hạn trên máy tính. Dữ liệu đầu vào thường chứa sai số đo, sai số mô hình hoặc sai số làm tròn; vì vậy một thay đổi rất nhỏ ở dữ liệu có thể làm kết quả thay đổi ít hoặc rất nhiều. **Độ nhạy của bài toán** mô tả mức khuếch đại sai lệch đầu vào vốn có của bài toán, còn **số điều kiện** (condition number) định lượng độ nhạy đó trong một mô hình chuẩn đã chọn. Khái niệm này giúp phân biệt bài toán vốn khó do dữ liệu nhạy với thuật toán tính toán chưa ổn định.

## 1. Bài toán tính toán và nhiễu đầu vào

Ta có thể xem một bài toán tính toán như một ánh xạ:

```text
y = F(x)
```

Trong đó `x` là dữ liệu đầu vào, `y` là kết quả cần tìm và `F` mô tả quan hệ toán học chính xác giữa chúng. Trên máy tính, dữ liệu thực tế thường là `x+δx` thay vì `x`. Thuật toán vì thế xử lý:

```text
ŷ = F(x+δx)
```

Sai lệch đầu ra là:

```text
δy = F(x+δx)-F(x)
```

Nếu một nhiễu nhỏ `δx` chỉ gây ra thay đổi nhỏ ở `y`, bài toán tương đối ít nhạy. Nếu nhiễu nhỏ có thể làm `y` thay đổi lớn, bài toán nhạy hoặc kém điều kiện.

Nguồn nhiễu có thể đến từ:

- Đo đạc vật lý có độ chính xác hữu hạn.
- Dữ liệu được lưu hoặc truyền qua định dạng số hữu hạn.
- Tham số mô hình chỉ được biết gần đúng.
- Sai số làm tròn khi chuyển số thực sang số dấu phẩy động.
- Xấp xỉ trong tiền xử lý hoặc trong một bước tính toán trước đó.

Độ nhạy là thuộc tính của bài toán cùng cách đo sai số đầu vào/đầu ra; nó không phụ thuộc trực tiếp vào chương trình cụ thể được dùng để tính.

## 2. Sai số tuyệt đối và sai số tương đối

Với giá trị đúng `x` và giá trị gần đúng `x̃`, **sai số tuyệt đối** là:

```text
E_abs = |x̃-x|
```

Nếu `x≠0`, **sai số tương đối** là:

```text
E_rel = |x̃-x|/|x|
```

Sai số tuyệt đối cho biết độ lệch theo đơn vị gốc. Sai số tương đối so sánh độ lệch với độ lớn của giá trị đúng, nên hữu ích khi so sánh các đại lượng có thang đo khác nhau.

Ví dụ, sai số `0.01` có thể rất nhỏ với một khoảng cách `1000 km`, nhưng rất lớn với một linh kiện có kích thước `0.02 mm`. Sai số tương đối làm rõ sự khác biệt về tỷ lệ.

Với vectơ và ma trận, ta thay trị tuyệt đối bằng một chuẩn (norm), chẳng hạn chuẩn Euclid `||·||₂`, chuẩn 1 hoặc chuẩn vô cùng. Phải nêu rõ chuẩn đang dùng khi phát biểu một số điều kiện.

## 3. Số điều kiện tuyệt đối và tương đối

Cho bài toán vô hướng `y=f(x)` và giả sử `f` khả vi tại `x`. Với nhiễu nhỏ `δx`, khai triển bậc nhất cho:

```text
δy ≈ f'(x) δx
```

Do đó độ nhạy tuyệt đối cục bộ được đo bởi:

```text
κ_abs(x) = |f'(x)|
```

Nó xấp xỉ mức thay đổi tuyệt đối của đầu ra trên một đơn vị thay đổi tuyệt đối của đầu vào.

Nếu `x≠0` và `f(x)≠0`, số điều kiện tương đối cục bộ là:

```text
κ_rel(x) = |x f'(x)/f(x)|
```

Ý nghĩa: với nhiễu tương đối nhỏ `δx/x`, ta có gần đúng:

```text
|δy|/|y| ≈ κ_rel(x) · |δx|/|x|
```

Số điều kiện tương đối không có đơn vị. Nó cho biết sai số tương đối đầu ra có thể lớn hơn sai số tương đối đầu vào khoảng bao nhiêu lần ở bậc nhất.

Nếu `f(x)=0`, số điều kiện tương đối theo công thức trên không xác định. Khi đầu ra gần `0`, sai số tương đối có thể trở nên không phù hợp; khi đó nên xét sai số tuyệt đối hoặc một thước đo đã chuẩn hóa theo thang đo ứng dụng.

## 4. Ví dụ: bình phương và căn bậc hai

Xét `f(x)=x²` với `x>0`. Ta có:

```text
f'(x)=2x
κ_abs(x)=2x
κ_rel(x)=|x·2x/x²|=2
```

Vì vậy sai số tương đối nhỏ của đầu vào được khuếch đại khoảng hai lần thành sai số tương đối đầu ra, bất kể `x` dương lớn hay nhỏ.

Với `g(x)=√x`, `x>0`:

```text
g'(x)=1/(2√x)
κ_abs(x)=1/(2√x)
κ_rel(x)=|x·(1/(2√x))/√x|=1/2
```

Phép lấy căn có số điều kiện tương đối `1/2`: sai số tương đối đầu vào nhỏ được giảm khoảng một nửa ở đầu ra theo xấp xỉ bậc nhất.

Ví dụ này cho thấy số điều kiện tuyệt đối phụ thuộc thang đo, còn số điều kiện tương đối đo mức khuếch đại theo tỷ lệ.

## 5. Ví dụ: phép trừ hai số gần nhau

Xét bài toán:

```text
f(a,b)=a-b
```

Giả sử sai số tương đối của hai đầu vào được chặn bởi cùng một mức `ε`:

```text
|δa|≤ε|a|
|δb|≤ε|b|
```

Thay đổi đầu ra là:

```text
δf = δa-δb
|δf| ≤ |δa|+|δb| ≤ ε(|a|+|b|)
```

Vì kết quả đúng là `a-b`, sai số tương đối đầu ra được chặn gần đúng bởi:

```text
|δf|/|a-b| ≤ ε (|a|+|b|)/|a-b|
```

Do đó số điều kiện tương đối theo nhiễu thành phần là:

```text
κ_rel(a,b) = (|a|+|b|)/|a-b|
```

Nếu `a` và `b` gần bằng nhau, mẫu số rất nhỏ trong khi tử số vẫn lớn; số điều kiện tăng mạnh. Đây là bài toán phép trừ nhạy: một sai lệch nhỏ ở từng đầu vào có thể làm thay đổi lớn kết quả tương đối.

Ví dụ `a=1.000001`, `b=1`: kết quả đúng là `10⁻⁶`, còn:

```text
κ_rel ≈ (2.000001)/(0.000001) ≈ 2,000,001
```

Đầu vào chỉ sai tương đối cỡ `10⁻⁸` có thể tạo ra sai số tương đối đầu ra ở mức phần trăm trong trường hợp nhiễu bất lợi.

Hiện tượng này thường liên quan đến **triệt tiêu số học** (cancellation). Tuy nhiên cần phân biệt hai vấn đề: bài toán lấy hiệu hai số gần nhau vốn nhạy với nhiễu đầu vào; một cách cài đặt cụ thể còn có thể làm sai số làm tròn tăng thêm hoặc giảm bớt.

## 6. Số điều kiện của ánh xạ nhiều biến

Với ánh xạ khả vi `F:ℝⁿ→ℝᵐ`, tại điểm `x`, Jacobian `J_F(x)` mô tả thay đổi bậc nhất:

```text
F(x+δx) ≈ F(x)+J_F(x)δx
```

Một số đo độ nhạy tuyệt đối cục bộ theo chuẩn được định nghĩa:

```text
κ_abs(x) = ||J_F(x)||
```

trong đó chuẩn ma trận là chuẩn toán tử tương thích với chuẩn vectơ đã chọn.

Khi `x` và `F(x)` khác vectơ không, một số điều kiện tương đối chuẩn hóa là:

```text
κ_rel(x) = ||J_F(x)|| · ||x|| / ||F(x)||
```

Đây là một số đo normwise; các bài toán có cấu trúc thành phần có thể dùng số điều kiện componentwise khác. Nếu đầu ra gần vectơ không, chuẩn hóa tương đối theo `||F(x)||` có thể rất lớn hoặc không hữu ích, nên cần cân nhắc thước đo tuyệt đối.

## 7. Số điều kiện của ma trận

Cho ma trận vuông khả nghịch `A`. Số điều kiện theo chuẩn toán tử `||·||` được định nghĩa:

```text
κ(A)=||A||·||A⁻¹||
```

Với chuẩn 2:

```text
κ₂(A)=σ_max(A)/σ_min(A)
```

Trong đó `σ_max` và `σ_min` là giá trị kỳ dị lớn nhất và nhỏ nhất của `A`. Số điều kiện luôn ít nhất bằng `1` với ma trận khả nghịch.

- `κ(A)` gần `1`: ma trận tương đối ít nhạy theo chuẩn đã chọn.
- `κ(A)` lớn: ma trận có thể khuếch đại nhiễu đầu vào đáng kể.
- `A` suy biến: không có nghịch đảo; số điều kiện được xem là vô hạn trong cách mở rộng thường dùng.

Số điều kiện phụ thuộc chuẩn. Khi so sánh các kết quả, phải dùng cùng chuẩn và cùng cách chuẩn hóa.

### 7.1. Ma trận đường chéo

Cho:

```text
A = [1       0]
    [0  0.0001]
```

Trong chuẩn 2, giá trị kỳ dị là `1` và `10⁻⁴`, do đó:

```text
κ₂(A)=1/10⁻⁴=10⁴
```

Ma trận co thành phần thứ hai mạnh hơn thành phần thứ nhất rất nhiều. Khi giải `Ax=b`, một nhiễu nhỏ ở thành phần thứ hai của `b` sẽ bị chia cho `10⁻⁴`, nên có thể tạo thay đổi lớn ở thành phần thứ hai của nghiệm.

## 8. Hình học của số điều kiện

Ma trận `A` biến một quả cầu đơn vị `||x||₂≤1` thành một ellipsoid. Các bán trục của ellipsoid có độ dài bằng các giá trị kỳ dị của `A`.

- `σ_max` là bán trục dài nhất.
- `σ_min` là bán trục ngắn nhất.
- Tỷ số `σ_max/σ_min` đo mức kéo giãn không đồng đều.

Nếu ellipsoid gần hình cầu, số điều kiện gần `1`. Nếu ellipsoid rất dẹt hoặc kéo dài, số điều kiện lớn. Khi giải hệ, những hướng bị co mạnh rất nhạy: một nhiễu nhỏ ở vế phải theo hướng đó có thể làm nghiệm thay đổi mạnh.

Đối với ma trận đối xứng xác định dương, các giá trị kỳ dị bằng trị tuyệt đối các trị riêng và:

```text
κ₂(A)=λ_max(A)/λ_min(A)
```

với `0<λ_min≤λ_max`. Đây là lý do tỷ số trị riêng thường được dùng để đánh giá điều kiện của hệ xuất phát từ ma trận xác định dương.

## 9. Độ nhạy của nghiệm hệ tuyến tính khi vế phải thay đổi

Xét hệ:

```text
A x = b
```

với `A` khả nghịch. Nếu chỉ vế phải bị nhiễu thành `b+δb`, nghiệm mới là:

```text
x+δx = A⁻¹(b+δb)
δx = A⁻¹δb
```

Suy ra:

```text
||δx|| ≤ ||A⁻¹||·||δb||
```

Vì `b=Ax`, nên `||b||≤||A||·||x||`. Kết hợp hai bất đẳng thức:

```text
||δx||/||x|| ≤ κ(A) · ||δb||/||b||
```

Do đó số điều kiện của `A` chặn mức khuếch đại sai số tương đối ở vế phải thành sai số tương đối của nghiệm, trong trường hợp nhiễu nhỏ và `A` cố định.

### 9.1. Ví dụ khuếch đại nhiễu

Cho:

```text
A = [1  0]
    [0  10⁻⁸]

x = [1]
    [1]

b = Ax = [1]
          [10⁻⁸]
```

Ta có `κ₂(A)=10⁸`. Thêm nhiễu:

```text
δb = [0]
     [10⁻⁸]
```

Khi đó:

```text
δx=A⁻¹δb=[0,1]ᵀ
```

Độ nhiễu tương đối của `b` xấp xỉ `10⁻⁸`, nhưng thay đổi tương đối của nghiệm có cỡ `1`. Đây là minh họa cho việc ma trận có số điều kiện lớn khuếch đại nhiễu mạnh theo một hướng.

## 10. Khi cả ma trận và vế phải đều bị nhiễu

Trong thực tế, cả `A` và `b` có thể bị thay đổi. Xét hệ nhiễu:

```text
(A+δA)(x+δx)=b+δb
```

Giả sử `A` khả nghịch và `||A⁻¹δA||<1`. Từ khai triển:

```text
Aδx + δA x + δA δx = δb
(I + A⁻¹δA)δx = A⁻¹δb - A⁻¹δA x
```

Dùng bất đẳng thức chuẩn và điều kiện `||A⁻¹δA||<1`, ta thu được cận:

```text
||δx||/||x|| ≤
  κ(A)/(1-κ(A)||δA||/||A||) ·
  (||δA||/||A|| + ||δb||/||b||)
```

Cận này áp dụng khi các mẫu số khác `0` và nhiễu đủ nhỏ để điều kiện nghịch đảo còn được bảo đảm. Nó cho thấy nhiễu ở ma trận cũng có thể ảnh hưởng nghiệm, và số điều kiện càng lớn thì miền nhiễu cho phép càng nhỏ.

Nếu `κ(A)||δA||/||A||` tiến gần `1`, mẫu số trong cận tiến về `0`; lúc đó không còn bảo đảm rằng ma trận nhiễu vẫn khả nghịch hoặc nghiệm vẫn gần nghiệm ban đầu.

## 11. Số điều kiện và độ chính xác có thể mất

Trong một ước lượng thô, nếu số điều kiện tương đối là `κ`, số chữ số thập phân có thể bị mất do khuếch đại sai số có quy mô:

```text
digits_lost ≈ log₁₀(κ)
```

Ví dụ, nếu `κ≈10⁶`, có thể mất khoảng sáu chữ số có nghĩa do độ nhạy. Đây chỉ là quy tắc kinh nghiệm để hình dung mức độ, không phải bảo đảm chính xác về số chữ số của mọi phép tính.

Nếu dữ liệu có sai số tương đối khoảng `10⁻ᵖ`, và `κ≈10ᵏ`, sai số tương đối đầu ra theo ước lượng bậc nhất có thể ở mức `10^{k-p}`. Khi `k` gần `p`, gần như toàn bộ chữ số có nghĩa của đầu vào có thể bị tiêu thụ bởi độ nhạy.

Không thể khắc phục hoàn toàn một bài toán cực kỳ kém điều kiện chỉ bằng cách tăng số chữ số trong chương trình; cần xem lại chất lượng dữ liệu, mô hình, cách đặt biến hoặc mục tiêu cần tính.

## 12. Bài toán có điều kiện kém và thuật toán không ổn định

Cần phân biệt hai khái niệm:

**Bài toán có điều kiện tốt hoặc kém (well-conditioned / ill-conditioned):** mô tả độ nhạy vốn có của quan hệ toán học `F`. Một bài toán kém điều kiện khuếch đại nhiễu dữ liệu ngay cả khi thuật toán được thiết kế tốt.

**Thuật toán ổn định hoặc không ổn định (stable / unstable):** mô tả cách thuật toán phản ứng với sai số làm tròn và các xấp xỉ nội bộ. Thuật toán ổn định không tạo ra sai lệch lớn hơn mức cần thiết so với bài toán đã bị nhiễu nhẹ.

Ta có bốn tình huống khái quát:

| Bài toán | Thuật toán | Hệ quả |
|---|---|---|
| Có điều kiện tốt | Ổn định | Thường cho kết quả đáng tin cậy |
| Kém điều kiện | Ổn định | Vẫn có thể sai nhiều vì dữ liệu nhạy |
| Có điều kiện tốt | Không ổn định | Thuật toán có thể làm hỏng một bài toán vốn dễ |
| Kém điều kiện | Không ổn định | Cả dữ liệu và cách tính đều gây rủi ro |

Đây là phân biệt cốt lõi của phân tích sai số số học: số điều kiện nói về bài toán; tính ổn định nói về thuật toán.

## 13. Sai số tiến, sai số lùi và tính ổn định lùi

Với bài toán có nghiệm đúng `x` và kết quả tính `x̃`, **sai số tiến** (forward error) đo khoảng cách từ kết quả tính tới nghiệm đúng:

```text
forward error = ||x̃-x||
```

**Sai số lùi** (backward error) hỏi: `x̃` là nghiệm chính xác của một bài toán đã bị thay đổi nhỏ đến mức nào? Với hệ tuyến tính, ta tìm nhiễu `δA,δb` nhỏ sao cho:

```text
(A+δA)x̃ = b+δb
```

Một thuật toán được gọi là ổn định lùi nếu kết quả tính là nghiệm chính xác của một bài toán gần với bài toán ban đầu, với nhiễu tương đối nhỏ theo mô hình thích hợp.

Ý tưởng quan trọng là:

```text
sai số tiến ≲ số điều kiện × sai số lùi
```

Đây là quan hệ định tính; các cận chính xác còn phụ thuộc chuẩn, mô hình nhiễu và giả thiết của bài toán. Một thuật toán ổn định lùi có thể cho sai số tiến lớn nếu bài toán kém điều kiện.

## 14. Phần dư của nghiệm tính gần đúng

Với nghiệm gần đúng `x̃` của `Ax=b`, **phần dư** (residual) là:

```text
r = b-Ax̃
```

Phần dư đo mức độ nghiệm tính gần đúng không thỏa hệ đã cho. Nếu `r=0`, `x̃` là nghiệm chính xác trong số học chính xác; trong số học dấu phẩy động, phần dư thường khác `0`.

Một thước đo sai số lùi normwise phổ biến là:

```text
η = ||b-Ax̃|| / (||A||·||x̃||+||b||)
```

Nếu `η` nhỏ, `x̃` là nghiệm chính xác của một hệ có nhiễu tương đối nhỏ theo mô hình normwise này.

Tuy nhiên, phần dư nhỏ không tự bảo đảm sai số tiến nhỏ. Nếu `A` có số điều kiện lớn, một nghiệm có thể thỏa hệ rất sát nhưng vẫn cách xa nghiệm chính xác tương ứng với dữ liệu ban đầu.

### 14.1. Cận sai số tiến từ phần dư

Với `A` khả nghịch và nghiệm đúng `x=A⁻¹b`, ta có:

```text
r=b-Ax̃=A(x-x̃)
x-x̃=A⁻¹r
```

Do đó:

```text
||x-x̃|| ≤ ||A⁻¹||·||r||
```

Vì `||b||=||Ax||≤||A||||x||`, suy ra:

```text
||x-x̃||/||x|| ≤ κ(A)·||r||/||b||
```

Cận này giải thích vì sao phải xét đồng thời phần dư và số điều kiện. Phần dư nhỏ là tín hiệu tốt về sai số lùi; số điều kiện cho biết sai số đó có thể được khuếch đại thành sai số tiến bao nhiêu.

## 15. Ví dụ: cùng phần dư, độ chính xác nghiệm khác nhau

Xét hai ma trận:

```text
A₁ = [1  0]       A₂ = [1  0]
     [0  1]            [0  10⁻⁸]
```

Ta có `κ₂(A₁)=1`, còn `κ₂(A₂)=10⁸`. Một phần dư nhỏ có cùng độ lớn có thể tạo sai số nghiệm lớn hơn nhiều khi dùng `A₂`, nếu phần dư nằm theo hướng bị co mạnh.

Vì vậy, chỉ báo cáo `||r||` mà không xem thang đo của `A`, `b` và `κ(A)` có thể gây hiểu lầm. Nên báo cáo phần dư tương đối hoặc sai số lùi cùng với ước lượng điều kiện.

## 16. Tính điều kiện của bài toán bình phương tối thiểu

Trong bài toán bình phương tối thiểu:

```text
minimize ||Ax-b||₂
```

nghiệm thường được tìm bằng QR hoặc SVD. Nếu dùng phương trình chuẩn:

```text
AᵀA x = Aᵀb
```

thì với ma trận `A` có hạng cột đầy đủ, số điều kiện chuẩn 2 thỏa:

```text
κ₂(AᵀA)=κ₂(A)²
```

Việc lập phương trình chuẩn bình phương số điều kiện, nên có thể làm mất thêm độ chính xác khi `A` vốn đã kém điều kiện. QR thường ổn định hơn cho việc giải bình phương tối thiểu; SVD còn giúp chẩn đoán hạng gần suy biến và các hướng gần phụ thuộc.

## 17. Chuẩn hóa và thay đổi thang đo

Số điều kiện normwise có thể bị ảnh hưởng bởi cách biểu diễn đơn vị và thang đo các biến. Ví dụ, một biến đo bằng mét có thể có giá trị cỡ `10⁻³`, trong khi biến khác đo bằng kilômét có giá trị cỡ `10⁴`. Sự chênh lệch thang đo có thể làm thuật toán số khó xử lý dù mô hình vật lý không thay đổi.

**Scaling** (chuẩn hóa thang đo) thay đổi đơn vị hoặc nhân các phương trình với hệ số thích hợp để cân bằng độ lớn các hàng, cột hay biến. Scaling hợp lý có thể cải thiện điều kiện theo chuẩn được xét và giảm sai số làm tròn.

Tuy nhiên, cần phân biệt cải thiện số điều kiện của biểu diễn với thay đổi độ nhạy vật lý thực sự. Việc đổi đơn vị không làm mất thông tin sai số đo; nó làm cho mô hình số được biểu diễn cân đối hơn. Với hệ tuyến tính, cần chuyển đổi nghiệm về đúng biến và đơn vị ban đầu.

## 18. Các kỹ thuật xử lý bài toán nhạy

Không phải lúc nào cũng có thể làm bài toán trở nên có điều kiện tốt, nhưng có thể giảm rủi ro:

- **Cải thiện dữ liệu:** đo chính xác hơn, loại bỏ nhiễu bất thường và dùng độ chính xác phù hợp.
- **Scaling:** cân bằng thang đo biến và phương trình trước khi giải.
- **Chọn mô hình phù hợp:** tránh biểu thức tạo ra phép trừ gần bằng nhau nếu có dạng tương đương ổn định hơn.
- **Dùng thuật toán ổn định:** ưu tiên phương pháp có sai số lùi nhỏ và đã được phân tích.
- **Dùng QR hoặc SVD:** đặc biệt khi ma trận gần suy biến hoặc bài toán bình phương tối thiểu nhạy.
- **Tăng độ chính xác số học:** có thể hữu ích khi sai số làm tròn chi phối, nhưng không khắc phục nhiễu dữ liệu vốn có.
- **Báo cáo độ tin cậy:** đưa ra ước lượng số điều kiện, phần dư và giả thiết của mô hình thay vì chỉ báo một kết quả duy nhất.

### 18.1. Ví dụ biểu thức tương đương ổn định hơn

Với `x>0`, biểu thức:

```text
√(x+1)-√x
```

có thể bị tính bằng phép trừ hai số gần nhau khi `x` rất lớn. Nhân cả tử và mẫu với biểu thức liên hợp:

```text
√(x+1)-√x
= [(x+1)-x]/[√(x+1)+√x]
= 1/[√(x+1)+√x]
```

Dạng thứ hai tránh phép trừ hai số gần bằng nhau và thường tính ổn định hơn trong số học dấu phẩy động. Đây là cải thiện của **công thức tính**, không phải thay đổi hàm toán học cần tính.

## 19. Số điều kiện trong số học dấu phẩy động

Máy tính thường biểu diễn số thực bằng một tập hữu hạn các số dấu phẩy động. Phép toán cơ bản có thể được mô hình hóa gần đúng:

```text
fl(a ∘ b) = (a ∘ b)(1+δ),  |δ|≤u
```

trong đó `∘` là một phép toán số học, `fl` là kết quả được làm tròn và `u` là đơn vị làm tròn (unit roundoff), trong điều kiện không xảy ra tràn hoặc hụt số bất thường.

Với kiểu IEEE 754 binary64 thông dụng, `u` xấp xỉ `2⁻⁵³`. Một số tài liệu gọi `2⁻⁵²` là machine epsilon, tức khoảng cách từ `1` tới số biểu diễn kế tiếp; hai quy ước khác nhau một hệ số `2` nên cần nêu rõ đang dùng quy ước nào.

Qua nhiều phép toán, sai số làm tròn có thể tích lũy. Nếu bài toán có số điều kiện lớn, sai số nhỏ ở các phép tính hoặc dữ liệu có thể được khuếch đại mạnh. Vì vậy độ chính xác phần cứng và số điều kiện phải được xem xét cùng nhau.

## 20. Quy trình đánh giá độ nhạy và số điều kiện

1. Xác định rõ bài toán dưới dạng ánh xạ `y=F(x)` hoặc hệ phương trình cụ thể.
2. Xác định đại lượng đầu vào nào có thể bị nhiễu và mô hình nhiễu là tuyệt đối, tương đối, normwise hay componentwise.
3. Chọn chuẩn hoặc thang đo phù hợp với đơn vị và mục tiêu ứng dụng.
4. Nếu là hàm vô hướng, tính đạo hàm và số điều kiện tuyệt đối/tương đối cục bộ.
5. Nếu là ánh xạ nhiều biến, lập Jacobian và ước lượng chuẩn toán tử của nó.
6. Nếu là hệ `Ax=b`, kiểm tra tính khả nghịch và ước lượng `κ(A)`.
7. Phân tích hướng nhạy nhất bằng giá trị kỳ dị hoặc vectơ kỳ dị nếu cần.
8. Ước lượng mức sai số đầu ra từ sai số đầu vào theo số điều kiện.
9. Phân biệt sai số tiến, sai số lùi và phần dư của nghiệm tính.
10. Đánh giá thuật toán có ổn định lùi hay không; không suy ra điều này chỉ từ số điều kiện.
11. Cân nhắc scaling, QR/SVD, công thức tương đương ổn định hơn hoặc độ chính xác cao hơn.
12. Báo cáo giả thiết, chuẩn, số điều kiện, phần dư và giới hạn diễn giải của kết quả.

## 21. Những lỗi thường gặp

1. **Nhầm độ nhạy với sai số tính toán:** độ nhạy là thuộc tính của bài toán; sai số thực tế còn phụ thuộc thuật toán và dữ liệu.
2. **Nhầm số điều kiện với sai số:** số điều kiện đo mức khuếch đại, không phải sai số hiện có của một lần chạy.
3. **Không nêu chuẩn:** số điều kiện ma trận phụ thuộc chuẩn được sử dụng.
4. **Dùng sai số tương đối khi giá trị đúng bằng `0`:** khi đó phải dùng sai số tuyệt đối hoặc thước đo khác.
5. **Cho rằng `κ` lớn đồng nghĩa thuật toán sai:** bài toán có thể nhạy dù thuật toán ổn định.
6. **Cho rằng `κ` nhỏ bảo đảm chương trình luôn chính xác:** thuật toán không ổn định vẫn có thể tạo sai số lớn.
7. **Chỉ nhìn phần dư:** phần dư nhỏ không bảo đảm sai số tiến nhỏ nếu ma trận kém điều kiện.
8. **Quên phân biệt forward error và backward error:** một đại lượng đo độ gần nghiệm đúng, đại lượng kia đo độ gần bài toán đã bị nhiễu.
9. **Lập phương trình chuẩn mà bỏ qua bình phương số điều kiện:** `κ₂(AᵀA)=κ₂(A)²` khi `A` có hạng cột đầy đủ.
10. **Coi scaling là phép chữa mọi vấn đề:** scaling có thể cải thiện biểu diễn số nhưng không xóa nhiễu dữ liệu hay tính nhạy nội tại.
11. **Đánh đồng machine epsilon với unit roundoff:** cần nêu quy ước của hệ dấu phẩy động.
12. **Dùng công thức có triệt tiêu số học mà không đánh giá:** biểu thức đại số tương đương có thể có độ ổn định tính toán khác nhau.

## 22. Tự kiểm tra

1. Độ nhạy của bài toán mô tả điều gì? Mức thay đổi của đầu ra khi đầu vào bị nhiễu.
2. Sai số tuyệt đối là gì? `|x̃-x|`.
3. Sai số tương đối là gì khi `x≠0`? `|x̃-x|/|x|`.
4. Số điều kiện tương đối của hàm khả vi vô hướng là gì? `|x f'(x)/f(x)|` khi các mẫu số khác `0`.
5. Số điều kiện ma trận khả nghịch theo chuẩn là gì? `κ(A)=||A||||A⁻¹||`.
6. Số điều kiện 2 của ma trận bằng tỷ số nào? `σ_max/σ_min`.
7. Ma trận suy biến có số điều kiện hữu hạn không? Không; số điều kiện được xem là vô hạn.
8. Vì sao phép trừ hai số gần nhau nhạy? Vì sai số đầu vào được chia cho kết quả hiệu rất nhỏ khi tính sai số tương đối.
9. Với `Ax=b` và chỉ nhiễu `b`, sai số nghiệm được chặn bởi đại lượng nào? `κ(A)||δb||/||b||` theo cận tương đối normwise.
10. Bài toán có điều kiện kém có thể được giải bằng thuật toán ổn định không? Có, nhưng sai số dữ liệu vẫn có thể làm nghiệm thay đổi lớn.
11. Thuật toán ổn định lùi có nghĩa gì? Kết quả là nghiệm chính xác của một bài toán gần với bài toán ban đầu.
12. Phần dư của nghiệm gần đúng là gì? `r=b-Ax̃`.
13. Phần dư nhỏ có luôn bảo đảm sai số tiến nhỏ không? Không; còn phụ thuộc số điều kiện.
14. Vì sao phương trình chuẩn có thể kém ổn định hơn QR? Vì nó bình phương số điều kiện 2 của ma trận thiết kế.
15. Scaling có tác dụng gì? Cân bằng thang đo và cải thiện biểu diễn số của bài toán.
16. Số điều kiện lớn có phải là sai số của thuật toán không? Không; nó đo độ nhạy của bài toán.

Độ nhạy mô tả phản ứng của kết quả toán học trước nhiễu dữ liệu; số điều kiện định lượng mức khuếch đại đó theo một chuẩn và cách chuẩn hóa đã chọn. Với hệ tuyến tính, `κ(A)` liên hệ sai số tương đối ở vế phải với sai số tương đối của nghiệm. Phần dư và sai số lùi giúp đánh giá chất lượng thuật toán, còn số điều kiện giải thích vì sao sai số nhỏ vẫn có thể tạo sai số tiến lớn. Khi phân tích kết quả số, hãy xem đồng thời mô hình nhiễu, số điều kiện, phần dư và độ ổn định của phương pháp tính.
