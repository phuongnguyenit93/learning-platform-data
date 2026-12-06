# Ước lượng điểm, độ chệch và tính nhất quán

Trong module **Computer Science Mathematical Foundations**, thống kê suy luận dùng dữ liệu mẫu để đưa ra kết luận về một tổng thể hoặc một quá trình ngẫu nhiên. **Ước lượng điểm** thay một tham số chưa biết bằng một thống kê tính từ mẫu. Để đánh giá một ước lượng, ta thường xem xét độ chệch, phương sai, sai số bình phương trung bình và tính nhất quán khi cỡ mẫu tăng. Các khái niệm này giúp phân biệt một công thức cho kết quả hợp lý trên một mẫu với một phương pháp có tính chất tốt trong dài hạn.

## 1. Tổng thể, tham số và mẫu

Giả sử dữ liệu được sinh từ một phân phối thuộc họ mô hình `P_θ`, trong đó `θ` là tham số chưa biết. Ví dụ:

- `θ=μ`: kỳ vọng của thời gian phản hồi.
- `θ=p`: xác suất một gói tin bị lỗi.
- `θ=σ²`: phương sai của số phép toán.
- `θ=(μ,σ²)`: một vector tham số gồm cả trung bình và phương sai.

Ta quan sát mẫu ngẫu nhiên `X₁,...,Xₙ`. Trong mô hình lấy mẫu độc lập cùng phân phối (i.i.d.), các `Xᵢ` độc lập và có cùng phân phối `P_θ`.

Mục tiêu là dùng dữ liệu mẫu để suy ra giá trị của `θ`. Vì mẫu thay đổi giữa các lần thu thập, kết quả tính từ mẫu cũng thay đổi. Do đó, trước khi quan sát dữ liệu, một ước lượng là một biến ngẫu nhiên.

## 2. Thống kê và ước lượng điểm

Một **thống kê** là hàm của dữ liệu mẫu, không phụ thuộc vào tham số chưa biết. Một **ước lượng điểm** của `θ` là thống kê:

```text
Tₙ = T(X₁, X₂, ..., Xₙ)
```

được dùng để ước lượng tham số `θ`.

Sau khi quan sát mẫu cụ thể `x₁,...,xₙ`, ta thay dữ liệu vào công thức và nhận được một con số `tₙ`. Cần phân biệt:

- **Ước lượng (estimator):** công thức hoặc biến ngẫu nhiên `Tₙ` trước khi quan sát mẫu.
- **Giá trị ước lượng (estimate):** con số `tₙ` thu được từ một mẫu đã quan sát.

Ví dụ, trung bình mẫu là:

```text
X̄ₙ = (X₁ + X₂ + ... + Xₙ) / n
```

`X̄ₙ` là ước lượng của trung bình tổng thể `μ`. Nếu dữ liệu quan sát là `8, 10, 12, 10`, giá trị ước lượng là `10`.

Ước lượng điểm đưa ra một con số duy nhất. Khoảng tin cậy là một dạng suy luận khác, nhằm biểu diễn cả độ bất định của ước lượng; bài này tập trung vào các tính chất của ước lượng điểm.

## 3. Độ chệch (bias)

Độ chệch của ước lượng `Tₙ` đối với tham số `θ` được định nghĩa:

```text
Bias_θ(Tₙ) = E_θ[Tₙ] - θ
```

Kỳ vọng `E_θ` được tính theo phân phối mẫu khi tham số thật là `θ`.

- Nếu `Bias_θ(Tₙ)=0` với mọi `θ` trong không gian tham số, ước lượng được gọi là **không chệch** (unbiased).
- Nếu `Bias_θ(Tₙ)>0`, ước lượng chệch lên theo nghĩa kỳ vọng lớn hơn tham số.
- Nếu `Bias_θ(Tₙ)<0`, ước lượng chệch xuống theo nghĩa kỳ vọng nhỏ hơn tham số.

Độ chệch là thuộc tính của phương pháp lấy mẫu và công thức ước lượng trong mô hình, không phải chỉ là chênh lệch giữa một giá trị ước lượng quan sát được và giá trị thật.

### 3.1. Ví dụ: trung bình mẫu không chệch

Giả sử `X₁,...,Xₙ` i.i.d., có kỳ vọng hữu hạn `μ`. Khi đó:

```text
E[X̄ₙ]
= E[(1/n) Σᵢ Xᵢ]
= (1/n) Σᵢ E[Xᵢ]
= (1/n) · nμ
= μ
```

Vì vậy `X̄ₙ` là ước lượng không chệch của `μ`. Chứng minh chỉ dùng tính tuyến tính của kỳ vọng và giả thiết các quan sát có cùng kỳ vọng; để tính phương sai ở phần sau, ta sẽ cần thêm giả thiết độc lập và phương sai hữu hạn.

### 3.2. Ví dụ: ước lượng phương sai với mẫu số n

Giả sử `X₁,...,Xₙ` i.i.d. với kỳ vọng `μ` và phương sai hữu hạn `σ²`. Xét:

```text
Vₙ = (1/n) Σᵢ₌₁ⁿ (Xᵢ - X̄ₙ)²
```

Ta có đẳng thức:

```text
Σᵢ (Xᵢ-X̄ₙ)²
= Σᵢ (Xᵢ-μ)² - n(X̄ₙ-μ)²
```

Lấy kỳ vọng hai vế:

```text
E[Σᵢ (Xᵢ-X̄ₙ)²]
= nσ² - n Var(X̄ₙ)
= nσ² - n(σ²/n)
= (n-1)σ²
```

Do đó:

```text
E[Vₙ] = ((n-1)/n) σ²
Bias(Vₙ) = -σ²/n
```

`Vₙ` chệch xuống khi ước lượng `σ²` với cỡ mẫu hữu hạn. Độ chệch giảm về `0` khi `n` tăng.

### 3.3. Hiệu chỉnh Bessel

Để có ước lượng không chệch của phương sai tổng thể, ta dùng mẫu số `n−1`:

```text
S² = (1/(n-1)) Σᵢ₌₁ⁿ (Xᵢ-X̄ₙ)², n≥2
```

Từ kết quả ở trên:

```text
E[S²] = (1/(n-1)) (n-1)σ² = σ²
```

Việc dùng `n−1` thay cho `n` được gọi là **hiệu chỉnh Bessel**. Nó bù lại việc trung bình mẫu `X̄ₙ` đã được ước lượng từ chính dữ liệu, khiến các độ lệch quanh trung bình mẫu có tổng bình phương kỳ vọng nhỏ hơn tổng bình phương quanh trung bình thật.

## 4. Phương sai của ước lượng

Độ chệch đo sai lệch có hệ thống của kỳ vọng ước lượng; phương sai đo mức dao động của ước lượng giữa các mẫu:

```text
Var_θ(Tₙ) = E_θ[(Tₙ - E_θ[Tₙ])²]
```

Phương sai nhỏ nghĩa là các giá trị ước lượng thường tập trung gần kỳ vọng của chính ước lượng. Tuy nhiên, nếu kỳ vọng đó xa tham số thật, một ước lượng có phương sai nhỏ vẫn có thể sai lệch đáng kể.

### 4.1. Phương sai của trung bình mẫu

Giả sử `X₁,...,Xₙ` độc lập, cùng kỳ vọng `μ` và cùng phương sai hữu hạn `σ²`. Khi đó:

```text
Var(X̄ₙ)
= Var((1/n) Σᵢ Xᵢ)
= (1/n²) Σᵢ Var(Xᵢ)
= (1/n²) · nσ²
= σ²/n
```

Độ lệch chuẩn của ước lượng trung bình mẫu, thường gọi là **sai số chuẩn** (standard error), là:

```text
SE(X̄ₙ) = σ/√n
```

Nếu `σ` chưa biết, ta thường ước lượng nó bằng độ lệch chuẩn mẫu `S`, tạo ra sai số chuẩn ước lượng `S/√n`.

Phương sai giảm theo `1/n`, còn sai số chuẩn giảm theo `1/√n`. Muốn giảm sai số chuẩn một nửa, trong điều kiện mô hình giữ nguyên, cần tăng cỡ mẫu lên khoảng bốn lần.

### 4.2. Phương sai của trung bình khi các quan sát phụ thuộc

Nếu các quan sát không độc lập, không thể bỏ qua các hiệp phương sai:

```text
Var(X̄ₙ)
= (1/n²) [Σᵢ Var(Xᵢ) + 2Σᵢ<ⱼ Cov(Xᵢ,Xⱼ)]
```

Tương quan dương giữa các quan sát có thể làm phương sai trung bình lớn hơn trường hợp độc lập. Vì vậy, thu thập nhiều bản ghi có phụ thuộc mạnh không nhất thiết cung cấp lượng thông tin tương đương cùng số quan sát độc lập.

## 5. Sai số bình phương trung bình (MSE)

Một ước lượng có thể vừa chệch vừa dao động. Để kết hợp hai nguồn sai số, ta dùng **sai số bình phương trung bình** (mean squared error, MSE):

```text
MSE_θ(Tₙ) = E_θ[(Tₙ-θ)²]
```

Phân rã bias–variance:

```text
MSE_θ(Tₙ) = Var_θ(Tₙ) + Bias_θ(Tₙ)²
```

Chứng minh bằng cách cộng trừ kỳ vọng của ước lượng:

```text
Tₙ-θ = (Tₙ-E[Tₙ]) + (E[Tₙ]-θ)
```

Khi bình phương và lấy kỳ vọng, số hạng chéo bằng `0` vì `E[Tₙ-E[Tₙ]]=0`. Hai số hạng còn lại lần lượt là phương sai và bình phương độ chệch.

MSE nhỏ cho biết sai số bình phương trung bình nhỏ theo mô hình. Khi so sánh hai ước lượng, không nên chỉ nhìn vào tính không chệch; một ước lượng chệch nhẹ nhưng phương sai nhỏ hơn đủ nhiều có thể có MSE thấp hơn.

## 6. Ví dụ so sánh hai ước lượng

Giả sử `T₁` là ước lượng không chệch của `θ`, có phương sai `4`. Một ước lượng khác `T₂` có độ chệch `1` và phương sai `1`.

```text
MSE(T₁) = 4 + 0² = 4
MSE(T₂) = 1 + 1² = 2
```

`T₂` chệch lên một đơn vị, nhưng MSE nhỏ hơn. Nếu mục tiêu là tối thiểu hóa sai số bình phương trung bình, `T₂` tốt hơn theo tiêu chí này.

Không có ước lượng tốt nhất trong mọi tiêu chí. Có thể quan tâm đến không chệch, MSE, độ bền với ngoại lệ, chi phí tính toán hoặc khả năng tổng quát hóa; lựa chọn phụ thuộc mục tiêu và mô hình.

## 7. Tính nhất quán (consistency)

Một dãy ước lượng `Tₙ` của tham số `θ` được gọi là **nhất quán theo xác suất** nếu khi cỡ mẫu tăng, xác suất sai khác khỏi tham số thật một lượng cố định tiến về `0`:

```text
∀ ε>0: P_θ(|Tₙ-θ|>ε) → 0 khi n→∞
```

Ký hiệu:

```text
Tₙ →ᵖ θ
```

Ý nghĩa: với cỡ mẫu đủ lớn, ước lượng có xác suất ngày càng cao nằm trong một lân cận nhỏ tùy ý quanh tham số thật.

Tính nhất quán là thuộc tính tiệm cận, nói về hành vi của cả dãy ước lượng khi có thêm dữ liệu. Nó không bảo đảm rằng mọi mẫu hữu hạn đều cho kết quả gần tham số thật.

### 7.1. Hội tụ gần chắc chắn

Một điều kiện mạnh hơn là hội tụ gần chắc chắn:

```text
P(limₙ→∞ Tₙ = θ) = 1
```

Hội tụ gần chắc chắn kéo theo hội tụ theo xác suất. Trong thống kê nhập môn, tính nhất quán thường được phát biểu theo xác suất; khi chứng minh được hội tụ gần chắc chắn thì ta có kết quả mạnh hơn.

## 8. Trung bình mẫu là ước lượng nhất quán

Giả sử `X₁,...,Xₙ` i.i.d., `E[Xᵢ]=μ` và `Var(Xᵢ)=σ²<∞`. Trung bình mẫu:

```text
X̄ₙ = (1/n) Σᵢ Xᵢ
```

có:

```text
E[X̄ₙ]=μ
Var(X̄ₙ)=σ²/n
```

Theo bất đẳng thức Chebyshev, với mọi `ε>0`:

```text
P(|X̄ₙ-μ|≥ε)
≤ Var(X̄ₙ)/ε²
= σ²/(nε²)
```

Khi `n→∞`, vế phải tiến về `0`. Vì xác suất luôn không âm, ta có:

```text
P(|X̄ₙ-μ|≥ε) → 0
```

Vậy `X̄ₙ` nhất quán theo xác suất đối với `μ`. Kết quả này cũng là hệ quả của luật số lớn yếu.

## 9. Ước lượng tỷ lệ thành công

Giả sử `Xᵢ` là biến chỉ báo cho lần thử thứ `i` thành công:

```text
Xᵢ = 1 nếu lần thử i thành công
Xᵢ = 0 nếu lần thử i thất bại
P(Xᵢ=1)=p
```

Nếu các lần thử Bernoulli độc lập cùng xác suất `p`, tỷ lệ thành công mẫu là:

```text
p̂ₙ = (1/n) Σᵢ Xᵢ
```

Vì `E[Xᵢ]=p` và `Var(Xᵢ)=p(1-p)`, ta có:

```text
E[p̂ₙ] = p
Var(p̂ₙ) = p(1-p)/n
```

Do đó `p̂ₙ` không chệch và nhất quán theo xác suất. Đây là ước lượng tự nhiên cho tỷ lệ lỗi, tỷ lệ thành công của yêu cầu hoặc tỷ lệ kiểm thử vượt qua.

Ví dụ, trong `200` yêu cầu độc lập có `12` yêu cầu lỗi, ước lượng tỷ lệ lỗi là:

```text
p̂ = 12/200 = 0.06 = 6%
```

Con số `6%` là giá trị ước lượng trên mẫu; tỷ lệ thật của tổng thể vẫn chưa được biết chính xác.

## 10. Không chệch không đồng nghĩa với nhất quán

Một ước lượng không chệch có kỳ vọng bằng tham số thật ở mọi cỡ mẫu, nhưng nó vẫn có thể dao động không giảm khi `n` tăng.

Ví dụ, nếu `X₁,...,Xₙ` i.i.d. có kỳ vọng `μ` và phương sai hữu hạn, đặt:

```text
Tₙ = X₁
```

Với mọi `n`, ta có `E[Tₙ]=μ`, nên `Tₙ` không chệch. Tuy nhiên, phân phối của `Tₙ` không thay đổi khi thêm quan sát mới; phương sai vẫn bằng `σ²` thay vì tiến về `0`. Nếu `σ²>0`, xác suất `P(|X₁-μ|>ε)` nói chung không tiến về `0`. Vì vậy `Tₙ` không nhất quán.

Ví dụ này cho thấy chỉ tăng kích thước dữ liệu không giúp một ước lượng nếu công thức vẫn chỉ dùng một quan sát cố định.

## 11. Nhất quán không đòi hỏi không chệch ở mọi cỡ mẫu

Một ước lượng có thể chệch với mỗi cỡ mẫu hữu hạn nhưng vẫn nhất quán nếu độ chệch và độ dao động cùng biến mất khi `n` tăng.

Quay lại ước lượng phương sai với mẫu số `n`:

```text
Vₙ = (1/n) Σᵢ (Xᵢ-X̄ₙ)²
E[Vₙ] = ((n-1)/n)σ²
Bias(Vₙ) = -σ²/n
```

Độ chệch tiến về `0`. Nếu mẫu i.i.d. có phương sai hữu hạn và điều kiện moment phù hợp, định luật số lớn áp dụng cho trung bình mẫu và trung bình bình phương; từ đó `Vₙ` hội tụ về `σ²` theo xác suất (và dưới điều kiện chuẩn tương ứng, gần chắc chắn). Vì thế `Vₙ` là ước lượng nhất quán dù không chệch ở cỡ mẫu hữu hạn.

## 12. Điều kiện đủ thường dùng để chứng minh nhất quán

Một tiêu chuẩn đơn giản là dùng MSE. Nếu:

```text
MSE_θ(Tₙ) = E_θ[(Tₙ-θ)²] → 0
```

thì với mọi `ε>0`, theo bất đẳng thức Markov áp dụng cho `(Tₙ-θ)²`:

```text
P_θ(|Tₙ-θ|≥ε)
= P_θ((Tₙ-θ)²≥ε²)
≤ MSE_θ(Tₙ)/ε²
→ 0
```

Do đó `Tₙ` nhất quán theo xác suất.

Vì `MSE=Var+Bias²`, một cách chứng minh phổ biến là chỉ ra:

```text
Bias_θ(Tₙ) → 0
Var_θ(Tₙ) → 0
```

Đây là điều kiện đủ thuận tiện, không phải điều kiện cần trong mọi trường hợp. Một dãy ước lượng vẫn có thể hội tụ theo xác suất dù MSE không hữu hạn hoặc không tiến về `0`.

## 13. Ước lượng hợp lý cực đại và ví dụ phương sai

Phương pháp **hợp lý cực đại** (maximum likelihood estimation, MLE) chọn tham số làm cho dữ liệu quan sát có hàm hợp lý lớn nhất:

```text
L(θ; x₁,...,xₙ) = ∏ᵢ f_θ(xᵢ)
θ̂_MLE = argmax_θ L(θ; x₁,...,xₙ)
```

Trong thực hành, thường tối đa hóa log-hợp-lý vì tổng log dễ tính và ổn định số hơn tích nhiều xác suất nhỏ.

MLE có thể có độ chệch ở cỡ mẫu hữu hạn. Ví dụ, với mẫu i.i.d. từ phân phối chuẩn `N(μ,σ²)` và cả `μ,σ²` đều chưa biết, MLE của phương sai là:

```text
σ̂²_MLE = (1/n) Σᵢ (Xᵢ-X̄ₙ)²
```

Đây chính là `Vₙ`, có kỳ vọng:

```text
E[σ̂²_MLE] = ((n-1)/n)σ²
```

Vì vậy MLE phương sai chệch xuống ở cỡ mẫu hữu hạn. Nhân với `n/(n−1)` cho ta ước lượng không chệch `S²`.

Trong nhiều mô hình chính quy, MLE có tính nhất quán và các tính chất tiệm cận tốt, nhưng không được mặc định điều đó đúng với mọi mô hình. Cần kiểm tra điều kiện nhận dạng tham số, tính đúng của mô hình và các giả thiết chính quy.

## 14. Độ chệch, phương sai và cỡ mẫu

Khi tăng cỡ mẫu, phương sai của nhiều ước lượng giảm, nhưng tốc độ giảm phụ thuộc cấu trúc dữ liệu và phương pháp.

- Với trung bình mẫu i.i.d. có phương sai hữu hạn, `Var(X̄ₙ)=σ²/n`.
- Sai số chuẩn giảm theo `1/√n`.
- Một ước lượng có thể có độ chệch hữu hạn nhưng độ chệch tiến về `0`.
- Một ước lượng không chệch vẫn có thể có phương sai lớn.
- Tăng số lượng quan sát không sửa được sai lệch do chọn mẫu không đại diện, đo lường sai có hệ thống hoặc mô hình bị đặc tả sai.

Vì vậy, cần phân biệt sai số lấy mẫu với sai số do thiết kế nghiên cứu và giả thiết mô hình. Tính nhất quán dưới mô hình không tự động bảo đảm dữ liệu thu thập trong thực tế không có thiên lệch.

## 15. So sánh các tính chất

| Tính chất | Câu hỏi được trả lời | Định nghĩa hoặc tiêu chuẩn |
|---|---|---|
| Không chệch | Trung bình của ước lượng có bằng tham số thật không? | `E[Tₙ]=θ` |
| Độ chệch | Kỳ vọng lệch khỏi tham số bao nhiêu? | `E[Tₙ]-θ` |
| Phương sai | Ước lượng dao động quanh kỳ vọng mạnh đến đâu? | `Var(Tₙ)` |
| MSE | Sai số bình phương trung bình so với tham số thật là bao nhiêu? | `Var(Tₙ)+Bias(Tₙ)²` |
| Nhất quán | Khi có thêm dữ liệu, ước lượng có tiến gần tham số thật không? | `Tₙ→ᵖθ` |

Không có một tính chất đơn lẻ nào mô tả đầy đủ chất lượng của mọi ước lượng. Cần chọn tiêu chí phù hợp với mục tiêu suy luận.

## 16. Ví dụ tổng hợp: theo dõi tỷ lệ lỗi của dịch vụ

Một nhóm vận hành lấy mẫu `n` yêu cầu độc lập từ một dịch vụ. Đặt `Xᵢ=1` nếu yêu cầu thứ `i` thất bại, và `0` nếu thành công. Giả sử tỷ lệ lỗi thật là `p` không đổi trong thời gian lấy mẫu.

Ước lượng tỷ lệ lỗi:

```text
p̂ₙ = (1/n) Σᵢ Xᵢ
```

Các tính chất:

```text
E[p̂ₙ] = p
Bias(p̂ₙ) = 0
Var(p̂ₙ) = p(1-p)/n
MSE(p̂ₙ) = p(1-p)/n
```

Vì phương sai tiến về `0`, theo Chebyshev:

```text
P(|p̂ₙ-p|≥ε) ≤ p(1-p)/(nε²) → 0
```

Do đó tỷ lệ lỗi mẫu là ước lượng không chệch và nhất quán trong mô hình này.

Nếu hệ thống thay đổi cấu hình giữa thời gian lấy mẫu, xác suất lỗi có thể không còn cố định. Khi đó, mẫu có thể trộn nhiều chế độ khác nhau và một tỷ lệ trung bình duy nhất không còn mô tả đúng trạng thái hiện tại. Cần xác định lại tổng thể mục tiêu hoặc xây dựng mô hình theo thời gian.

## 17. Những lỗi thường gặp

1. **Nhầm ước lượng với giá trị ước lượng:** công thức là biến ngẫu nhiên; con số tính từ mẫu là một kết quả cụ thể.
2. **Gọi một ước lượng là không chệch chỉ vì một mẫu gần tham số:** không chệch là đẳng thức kỳ vọng trên phân phối mẫu.
3. **Cho rằng không chệch đồng nghĩa với chính xác ở mọi mẫu:** ước lượng không chệch vẫn có thể dao động mạnh.
4. **Cho rằng không chệch kéo theo nhất quán:** ví dụ `Tₙ=X₁` không chệch nhưng không hội tụ về `μ` nếu phương sai dương.
5. **Cho rằng nhất quán đòi hỏi không chệch:** ước lượng phương sai dùng mẫu số `n` chệch hữu hạn nhưng nhất quán dưới điều kiện phù hợp.
6. **Nhầm phương sai với sai số chuẩn:** sai số chuẩn là căn bậc hai của phương sai ước lượng.
7. **Quên số hạng bình phương độ chệch trong MSE:** MSE gồm cả phương sai và bình phương bias.
8. **Dùng công thức `Var(X̄ₙ)=σ²/n` khi dữ liệu phụ thuộc:** khi có phụ thuộc phải tính thêm hiệp phương sai.
9. **Coi MSE tiến về `0` là điều kiện cần:** đây là điều kiện đủ thuận tiện để suy ra nhất quán.
10. **Mặc định MLE luôn không chệch:** MLE có thể chệch ở cỡ mẫu hữu hạn.
11. **Cho rằng MLE luôn nhất quán:** tính nhất quán của MLE cần các điều kiện mô hình phù hợp.
12. **Nhầm tăng cỡ mẫu với loại bỏ mọi sai lệch:** dữ liệu không đại diện hoặc đo lường sai hệ thống vẫn gây sai lệch.
13. **Không nêu tham số và mô hình:** độ chệch và tính nhất quán luôn được đánh giá tương đối với tham số cùng phân phối giả định.

## 18. Quy trình đánh giá một ước lượng

1. Xác định tham số cần ước lượng `θ` và mô hình sinh dữ liệu.
2. Nêu rõ mẫu `X₁,...,Xₙ` và các giả thiết như i.i.d., moment hữu hạn hoặc cấu trúc phụ thuộc.
3. Viết công thức ước lượng `Tₙ` và xác định nó là biến ngẫu nhiên nào.
4. Tính `E_θ[Tₙ]` để xác định độ chệch.
5. Tính `Var_θ(Tₙ)` để đánh giá độ dao động.
6. Kết hợp thành `MSE=Var+Bias²` nếu tiêu chí là sai số bình phương trung bình.
7. Xét giới hạn khi `n→∞` để kiểm tra tính nhất quán.
8. Nếu dùng điều kiện đủ MSE tiến về `0`, chứng minh bằng Markov hoặc Chebyshev.
9. Kiểm tra các điều kiện mô hình trong ứng dụng có hợp lý không.
10. Diễn giải kết quả theo mục tiêu thực tế, không suy rộng vượt quá giả thiết.

## 19. Tự kiểm tra

1. Ước lượng điểm là gì? Đáp án: thống kê tính từ mẫu dùng để ước lượng một tham số chưa biết.
2. Độ chệch được định nghĩa thế nào? `Bias(Tₙ)=E[Tₙ]-θ`.
3. Khi nào ước lượng không chệch? Khi kỳ vọng của nó bằng tham số thật với mọi giá trị tham số trong mô hình.
4. Phương sai đo điều gì? Mức dao động của ước lượng quanh kỳ vọng của chính nó.
5. MSE phân rã thành những thành phần nào? `Var(Tₙ)+Bias(Tₙ)²`.
6. Trung bình mẫu có kỳ vọng bằng gì? `μ` nếu các quan sát có cùng kỳ vọng hữu hạn `μ`.
7. Phương sai trung bình mẫu i.i.d. là gì? `σ²/n` nếu phương sai hữu hạn.
8. Tính nhất quán theo xác suất có nghĩa gì? Với mọi `ε>0`, xác suất sai khác ít nhất `ε` tiến về `0` khi `n` tăng.
9. Một ước lượng không chệch có nhất thiết nhất quán không? Không.
10. Một ước lượng chệch hữu hạn có thể nhất quán không? Có; ví dụ ước lượng phương sai dùng mẫu số `n`.
11. Vì sao mẫu số `n−1` được dùng trong phương sai mẫu không chệch? Vì tổng bình phương độ lệch quanh trung bình mẫu có kỳ vọng `(n−1)σ²`.
12. MSE tiến về `0` có kéo theo nhất quán không? Có, theo bất đẳng thức Markov áp dụng cho sai số bình phương.
13. MLE phương sai của mẫu chuẩn với trung bình chưa biết dùng mẫu số nào? Mẫu số `n`; vì vậy nó chệch xuống ở cỡ mẫu hữu hạn.
14. Tăng cỡ mẫu có loại bỏ sai lệch chọn mẫu không? Không; cần thiết kế lấy mẫu phù hợp và kiểm soát sai lệch hệ thống.

Ước lượng điểm là một thống kê được dùng để suy ra tham số chưa biết. Độ chệch mô tả sai lệch có hệ thống của kỳ vọng, phương sai mô tả độ dao động, MSE kết hợp hai nguồn sai số, còn tính nhất quán mô tả khả năng tiến gần tham số thật khi cỡ mẫu tăng. Khi đánh giá một phương pháp, hãy nêu rõ mô hình và giả thiết, tính các đại lượng ở cỡ mẫu hữu hạn, rồi kiểm tra giới hạn tiệm cận.
