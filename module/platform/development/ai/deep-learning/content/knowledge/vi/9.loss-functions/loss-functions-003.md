# So sánh MSE, MAE, Huber và quantile loss cho hồi quy

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm. Với **hồi quy** (*regression*), mạng nơ-ron dự đoán một hoặc nhiều đại lượng liên tục: giá nhà, thời gian giao hàng, độ rung máy, nhiệt độ tương lai, tọa độ đối tượng, lượng mưa hay tuổi thọ thiết bị.

Chọn **hàm mất mát (loss function)** là chọn cách đánh giá một sai số trong quá trình tối ưu. Sai lệch 10 đơn vị có thể bị phạt gấp 100 lần sai lệch 1 đơn vị với MSE, chỉ gấp 10 lần với MAE, hoặc theo một mức chi phí không đối xứng với quantile loss. Vì vậy, bốn loss **MSE, MAE, Huber và quantile** không chỉ là bốn biểu thức thay thế tùy ý: chúng có thể hướng mô hình đến **những đại lượng thống kê khác nhau**.

**Thông điệp chính:** Trước khi chọn loss, hãy xác định **cần dự đoán trung bình, trung vị hay một phân vị**, mức nhạy cảm mong muốn trước điểm ngoại lệ (*outlier*), đơn vị/độ lớn của nhãn và **metric đánh giá** thực sự có ý nghĩa nghiệp vụ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Viết công thức, giải thích đặc tính gradient và nêu giới hạn của **MSE, MAE, Huber, quantile loss**.
2. Phân biệt **ước lượng trung bình có điều kiện**, **trung vị có điều kiện** và **phân vị có điều kiện**.
3. Lý giải tác động của outlier, đơn vị đo, lựa chọn ngưỡng \(\delta\) và phân vị \(\tau\).
4. Dùng PyTorch tính đúng loss cho hồi quy một giá trị, nhiều bước thời gian và tensor có **mask**.
5. Thiết kế thí nghiệm so sánh công bằng: cùng split, cùng ngân sách, chọn mô hình bằng validation và báo cáo metric thích hợp trên test.
6. Kiểm tra ý nghĩa của khoảng dự đoán tạo từ nhiều quantile thay vì nhầm nó với một cam kết chắc chắn về xác suất.

## 1. Ký hiệu và bài toán hồi quy

Xét dữ liệu \(N\) mẫu. Đầu vào mẫu \(i\) là \(x_i\), nhãn thực là \(y_i\), mô hình với tham số \(\theta\) trả về \(\hat y_i=f_\theta(x_i)\). Ta định nghĩa **residual có dấu**:

\[
r_i=y_i-\hat y_i.
\]

Theo quy ước này:

- \(r_i>0\): mô hình **dự đoán thấp hơn** giá trị thực (*underprediction*).
- \(r_i<0\): mô hình **dự đoán cao hơn** giá trị thực (*overprediction*).
- \(r_i=0\): dự đoán đúng.

Thông thường, hàm mục tiêu lấy trung bình loss theo một đơn vị được định nghĩa rõ:

\[
L(\theta)=\frac{1}{N}\sum_{i=1}^{N}\ell(y_i,f_\theta(x_i)).
\]

Trong bài toán chuỗi hoặc dự báo nhiều biến, một mẫu có thể có nhiều **phần tử dự đoán**. Khi đó phải quyết định lấy trung bình theo **mẫu, bước thời gian, đặc trưng hay điểm quan sát hợp lệ**. Cách chọn mẫu số ảnh hưởng gradient và ý nghĩa metric.

```mermaid
flowchart LR
    X["Input: ảnh / âm thanh / văn bản / chuỗi / đồ thị"] --> M["Encoder + regression head"]
    M --> P["Dự đoán ŷ"]
    Y["Nhãn thực y"] --> E["Residual r = y − ŷ"]
    P --> E
    E --> L["MSE / MAE / Huber / Quantile"]
    L --> B["Backward → gradient"]
    B --> U["Optimizer cập nhật tham số"]
```

## 2. So sánh nhanh bốn loss

| Loss | Công thức cho một residual \(r=y-\hat y\) | Mức phạt với \(\lvert r\rvert\) lớn | Đại lượng thường hướng đến |
|---|---|---|---|
| **MSE** | \(\ell_{\mathrm{MSE}}=r^2\) | **Bậc hai**, outlier ảnh hưởng mạnh | Trung bình có điều kiện |
| **MAE / L1** | \(\ell_{\mathrm{MAE}}=\lvert r\rvert\) | **Tuyến tính**, ít nhạy với outlier hơn MSE | Trung vị có điều kiện |
| **Huber** | Bậc hai nếu \(\lvert r\rvert\leq\delta\), tuyến tính nếu lớn hơn | Hạn chế tăng gradient của residual lớn | Thỏa hiệp phụ thuộc \(\delta\); không có một phân vị cố định |
| **Quantile / pinball** | \(\ell_\tau=\max(\tau r,(\tau-1)r)\) | Tuyến tính nhưng **không đối xứng** nếu \(\tau\ne0{,}5\) | Phân vị có điều kiện mức \(\tau\) |

Ở trên, \(0<\tau<1\), \(\delta>0\). MSE, MAE và Huber là các loss **đối xứng** giữa việc dự đoán quá cao và quá thấp cùng độ lớn sai số. Quantile loss cho phép chỉ định hai mức phạt khác nhau cho hai chiều sai số.

**Không so sánh trực tiếp trị số MSE với trị số MAE hoặc Huber để kết luận loss nào “tốt hơn”.** Các loss có thang đo và đơn vị khác nhau: nếu nhãn có đơn vị là độ C, MSE có đơn vị \({}^\circ\mathrm C^2\), MAE và quantile loss có đơn vị \({}^\circ\mathrm C\); Huber theo quy ước PyTorch dưới đây có đơn vị bình phương của nhãn nếu \(\delta\) giữ đơn vị nhãn. Cần so **metric đánh giá chung trên cùng dữ liệu**, thay vì so con số training loss khác công thức.

## 3. MSE — Mean Squared Error

MSE bình phương residual rồi lấy trung bình:

\[
\boxed{L_{\mathrm{MSE}}=\frac{1}{N}\sum_{i=1}^{N}(y_i-\hat y_i)^2.}
\]

Đạo hàm đối với **một dự đoán** (chưa tính hệ số trung bình):

\[
\frac{\partial\ell_{\mathrm{MSE}}}{\partial\hat y}
=2(\hat y-y)=-2r.
\]

Như vậy, độ lớn gradient **tăng tuyến tính theo residual**. Sai số lớn có thể chi phối bước cập nhật; đây vừa là ưu điểm khi lỗi lớn thực sự quan trọng, vừa là nhược điểm khi outlier đến từ cảm biến hỏng, nhãn sai hoặc sự kiện bất thường không đại diện.

### 3.1. MSE hướng đến trung bình có điều kiện

Khi tối ưu rủi ro bình phương kỳ vọng, nếu kỳ vọng tồn tại:

\[
\arg\min_a \mathbb E[(Y-a)^2\mid X=x]
=\mathbb E[Y\mid X=x].
\]

Vì vậy, với năng lực mô hình và điều kiện tối ưu phù hợp, MSE hướng dự đoán tới **conditional mean**. Không cần giả định \(Y\mid X\) có phân phối chuẩn để kết luận này đúng; giả định nhiễu Gaussian thường được dùng khi diễn giải MSE dưới góc nhìn **negative log-likelihood** với phương sai cố định.

### 3.2. Nên dùng khi nào?

- Cần dự đoán **kỳ vọng** của đại lượng, chẳng hạn tổng chi phí trung bình hoặc nhu cầu trung bình.
- Sai số lớn có hậu quả cần tăng nhanh theo độ lớn.
- Nhãn tương đối tin cậy, outlier là sự kiện thật cần học thay vì lỗi dữ liệu.
- Muốn một loss trơn, dễ tối ưu bằng gradient descent.

**Cần lưu ý:** Một vài residual rất lớn có thể chi phối MSE. MSE cũng có thể thay đổi nhiều khi đo lường đổi đơn vị: chuyển từ mét sang milimét làm MSE nhân \(10^6\) nếu dự đoán được chuyển tương ứng.

```python
import torch
from torch.nn import functional as F

pred = torch.tensor([0., 0., 0.])
target = torch.tensor([0., 1., 3.])

mse = F.mse_loss(pred, target)     # (0 + 1 + 9) / 3
print(mse.item())                  # xấp xỉ 3.333333
```

## 4. MAE — Mean Absolute Error

MAE lấy giá trị tuyệt đối residual:

\[
\boxed{L_{\mathrm{MAE}}=\frac{1}{N}\sum_{i=1}^{N}\lvert y_i-\hat y_i\rvert.}
\]

Với \(r\ne0\), đạo hàm của **một phần tử** theo dự đoán là:

\[
\frac{\partial\ell_{\mathrm{MAE}}}{\partial\hat y}
=\begin{cases}
-1,&\hat y<y,\\
\phantom{-}1,&\hat y>y.
\end{cases}
\]

Tại \(\hat y=y\), trị tuyệt đối không khả vi theo nghĩa cổ điển; có **tập đạo hàm dưới** (*subgradient*) từ \(-1\) đến \(1\). Thư viện autodiff dùng một quy ước đạo hàm dưới cụ thể tại điểm gấp khúc này.

Do độ lớn gradient của một residual khác 0 không tăng theo độ lớn sai số, MAE **ít bị outlier chi phối hơn MSE** nếu các mẫu có trọng số ngang nhau. Tuy nhiên, điều đó không đồng nghĩa MAE miễn nhiễm với nhãn sai, và một loss không trơn có thể tối ưu khó hơn trong một số cấu hình.

### 4.1. MAE hướng đến trung vị có điều kiện

\[
\arg\min_a \mathbb E[\lvert Y-a\rvert\mid X=x]
\quad\text{là một trung vị của }Y\mid X=x.
\]

Trung vị không nhất thiết bằng trung bình. Với phân phối lệch hoặc có đuôi dài, chúng có thể khác nhiều. Khi có nhiều trung vị hợp lệ, nghiệm tối ưu MAE không nhất thiết duy nhất.

### 4.2. Nên dùng khi nào?

- Mục tiêu nghiệp vụ ưu tiên **sai lệch tuyệt đối điển hình** hơn lỗi bình phương.
- Nhãn có một số outlier mạnh, và không muốn vài mẫu quyết định phần lớn gradient.
- Muốn dự đoán **trung vị** của phân phối có điều kiện.
- Đánh giá chính bằng **MAE**, **median absolute error** hoặc chỉ số chống outlier tương tự.

```python
mae = F.l1_loss(pred, target)
print(mae.item())             # (0 + 1 + 3) / 3 = 1.333333...
```

**Điểm cần tránh:** “MAE tốt hơn MSE vì robust” không đúng với mọi nhiệm vụ. Nếu chi phí quyết định thực sự tỷ lệ với bình phương sai số hoặc nếu cần giá trị kỳ vọng, MSE có thể phù hợp hơn.

## 5. Huber loss — trơn gần 0, tuyến tính khi sai số lớn

Huber kết hợp một vùng **bậc hai** ở quanh 0 với một vùng **tuyến tính** ngoài ngưỡng \(\delta>0\). Theo định nghĩa của `torch.nn.HuberLoss`:

\[
\boxed{
\ell_{\delta}(r)=
\begin{cases}
\dfrac{1}{2}r^2,&|r|\leq\delta,\\[4pt]
\delta\left(|r|-\dfrac{1}{2}\delta\right),&|r|>\delta.
\end{cases}
}
\]

Với \(\delta=1\), residual \(r=0{,}5\) có loss \(0{,}125\), còn \(r=3\) có loss \(1\times(3-0{,}5)=2{,}5\), thay vì \(9\) như MSE. Huber vẫn **phạt sai số lớn**, nhưng không để mức phạt tăng theo bình phương mãi.

Đạo hàm theo dự đoán:

\[
\frac{\partial\ell_\delta}{\partial\hat y}
=\begin{cases}
-r,&|r|\leq\delta,\\
-\delta\,\operatorname{sign}(r),&|r|>\delta.
\end{cases}
\]

Gradient nối liên tục tại hai điểm \(\pm\delta\), với độ lớn bị chặn bởi \(\delta\). Huber **khả vi liên tục** và thường thuận tiện hơn MAE trong tối ưu, nhưng kết quả phụ thuộc đáng kể vào ngưỡng \(\delta\).

### 5.1. Chọn \(\delta\) thế nào?

- **\(\delta\) lớn so với residual điển hình:** nhiều điểm nằm trong vùng bậc hai; loss hành xử gần dạng \(0{,}5r^2\) trên các điểm đó.
- **\(\delta\) nhỏ:** nhiều residual nằm trong vùng tuyến tính; loss giảm tác động của sai số lớn, nhưng độ lớn gradient ngoài vùng cũng nhỏ theo \(\delta\).
- **Đơn vị và chuẩn hóa nhãn quan trọng:** \(\delta=1\) mang ý nghĩa khác khi \(y\) là nhiệt độ theo độ C, giá tính theo đồng hoặc giá đã được chuẩn hóa.

Không có một \(\delta\) tối ưu chung. Hãy xác định các giá trị ứng viên theo **độ lớn nhiễu/residual của train**, rồi chọn bằng **validation**; không chọn ngưỡng bằng kết quả test.

```python
huber = F.huber_loss(pred, target, delta=1.0)
# residual tuyệt đối là [0, 1, 3]
# loss từng phần tử là [0, 0.5, 2.5]
print(huber.item())            # 1.0
```

### 5.2. HuberLoss khác SmoothL1Loss ra sao?

PyTorch có cả `nn.HuberLoss(delta=...)` và `nn.SmoothL1Loss(beta=...)`. Với **\(\beta=\delta>0\)** và cùng reduction:

\[
\ell_{\mathrm{Huber},\delta}(r)
=\delta\,\ell_{\mathrm{SmoothL1},\beta=\delta}(r).
\]

Do đó, chúng có cùng hình dạng vùng chuyển nhưng **khác thang loss/gradient** nếu \(\delta\ne1\). `SmoothL1Loss(beta=0)` có hành vi đặc biệt tương ứng L1; `HuberLoss` cần \(\delta>0\). Không đổi tên hai loss rồi giữ nguyên learning rate và cho rằng tối ưu sẽ y hệt.

### 5.3. Huber tối ưu đại lượng gì?

MSE hướng đến mean, MAE hướng đến median, nhưng Huber không luôn dự đoán một “mean có điều kiện” hay “median có điều kiện” cố định. Nghiệm tối ưu thỏa điều kiện cân bằng các residual đã được **cắt biên ảnh hưởng** bởi \(\delta\). Với phân phối bất đối xứng hoặc có outlier, giá trị đó thường nằm ở vùng thỏa hiệp giữa mean và median; không được coi là một định lý rằng nó luôn nằm giữa hai giá trị này trong mọi tình huống.

## 6. Quantile loss — tối ưu một phân vị, không chỉ “chống outlier”

Đối với nhiều ứng dụng, dự đoán một con số “điển hình” là chưa đủ. Ví dụ trong lập kế hoạch kho hàng, **dự báo thấp hơn nhu cầu thực** có thể tốn kém hơn dự báo cao. Trong bảo trì, việc bỏ sót thời gian downtime lớn có thể nguy hiểm hơn ước lượng dư một chút. **Quantile loss** (*pinball loss*, *check loss*) cho phép phạt hai chiều khác nhau.

Với \(r=y-\hat y\) và \(0<\tau<1\):

\[
\boxed{
\rho_{\tau}(r)=
\begin{cases}
\tau r,&r\geq0,\\
(\tau-1)r,&r<0.
\end{cases}
=\max(\tau r,(\tau-1)r).
}
\]

- **\(r>0\)**: mô hình dự đoán **thấp hơn** thực tế; mức phạt là \(\tau r\).
- **\(r<0\)**: mô hình dự đoán **cao hơn** thực tế; mức phạt là \((1-\tau)|r|\).
- **\(\tau=0{,}5\)**: phạt đối xứng, \(\rho_{0.5}(r)=0{,}5|r|\), nên có **cùng nghiệm tối ưu với MAE** nếu không đổi các thành phần khác.
- **\(\tau=0{,}9\)**: underprediction bị phạt gấp **9 lần** overprediction có cùng độ lớn.
- **\(\tau=0{,}1\)**: overprediction bị phạt gấp **9 lần** underprediction có cùng độ lớn.

Ví dụ residual có độ lớn 2:

| \(\tau\) | \(r=+2\): dự đoán thấp | \(r=-2\): dự đoán cao |
|---|---:|---:|
| 0,1 | 0,2 | 1,8 |
| 0,5 | 1,0 | 1,0 |
| 0,9 | 1,8 | 0,2 |

Gradient theo \(\hat y\), ở các điểm \(r\ne0\):

\[
\frac{\partial \rho_\tau}{\partial\hat y}
=\begin{cases}
-\tau,&\hat y<y,\\
1-\tau,&\hat y>y.
\end{cases}
\]

Tại điểm bằng nhau, loss không khả vi theo nghĩa cổ điển, nhưng tồn tại tập subgradient \([-\tau,1-\tau]\).

### 6.1. Quantile loss hướng đến phân vị có điều kiện

Với \(Q_\tau(Y\mid X=x)\) là phân vị mức \(\tau\) của \(Y\) có điều kiện theo \(X=x\):

\[
\arg\min_a\mathbb E[\rho_\tau(Y-a)\mid X=x]
\quad\text{là một phân vị có điều kiện mức }\tau.
\]

Nói cách khác, một mô hình được tối ưu tốt bằng pinball loss ở \(\tau=0{,}9\) hướng đến **phân vị 90%**, không phải xác suất “chắc chắn đúng 90% cho từng dự đoán”. Dưới điều kiện phân phối phù hợp và đủ dữ liệu, trong tập đánh giá đại diện có khoảng 90% giá trị thực **không vượt** dự đoán \(q_{0.9}(x)\). Việc đạt đúng độ bao phủ không được bảo đảm khi có distribution shift, mô hình sai dạng hoặc mẫu nhỏ.

### 6.2. PyTorch: định nghĩa pinball loss

```python
import torch

def pinball_loss(pred, target, tau=0.9, reduction="mean"):
    if not 0.0 < tau < 1.0:
        raise ValueError("tau phải nằm trong khoảng (0, 1)")
    if pred.shape != target.shape:
        raise ValueError(f"Shape không khớp: {pred.shape} vs {target.shape}")

    residual = target - pred   # Quan trọng: y - y_hat
    per_element = torch.maximum(
        tau * residual,
        (tau - 1.0) * residual,
    )
    if reduction == "none":
        return per_element
    if reduction == "sum":
        return per_element.sum()
    if reduction == "mean":
        return per_element.mean()
    raise ValueError(f"reduction không hỗ trợ: {reduction}")

pred = torch.tensor([0., 0., 0.])
target = torch.tensor([0., 1., 3.])
print(pinball_loss(pred, target, tau=0.9).item())  # 1.2
```

**Cần nhất quán dấu residual.** Nếu viết \(e=\hat y-y\) thay cho \(r=y-\hat y\), công thức hai nhánh phải đổi tương ứng. Đảo dấu nhưng giữ nguyên công thức sẽ khiến mô hình học nhầm quantile trên thành quantile dưới.

## 7. Ví dụ số so sánh bốn loss trên cùng dự đoán

Với \(\hat y=[0,0,0]\), \(y=[0,1,3]\) và \(r=y-\hat y=[0,1,3]\):

| Loss | Từng phần tử | Trung bình |
|---|---|---:|
| MSE | \(0,\ 1,\ 9\) | \(10/3\approx3{,}3333\) |
| MAE | \(0,\ 1,\ 3\) | \(4/3\approx1{,}3333\) |
| Huber, \(\delta=1\) | \(0,\ 0{,}5,\ 2{,}5\) | **1,0** |
| Quantile, \(\tau=0{,}9\) | \(0,\ 0{,}9,\ 2{,}7\) | **1,2** |

Từ bảng này **không thể kết luận** Huber là mô hình tốt nhất chỉ vì số 1,0 nhỏ hơn 1,2 hoặc 3,3333. Chúng là **bốn tiêu chuẩn đo sai số khác nhau** trên cùng một dự đoán. Thứ cần so sánh trong thực nghiệm là **các dự đoán tạo bởi mô hình đã huấn luyện** trên một hoặc nhiều metric đánh giá được chọn trước.

### 7.1. Một outlier có thể đổi nghiệm hồi quy thế nào?

Giả sử mô hình đơn giản chỉ dự đoán **một hằng số** \(a\) cho năm nhãn:

\[
y=[0,\ 0,\ 0,\ 0,\ 10].
\]

| Hàm tối ưu trên năm mẫu | Nghiệm hằng số \(a\) | Giải thích |
|---|---:|---|
| MSE | \(a=2\) | Mean của năm giá trị |
| MAE | \(a=0\) | Median |
| Huber \(\delta=1\) | \(a=0{,}25\) | Bốn sai số nhỏ có gradient tổng cân bằng với outlier bị chặn gradient |
| Quantile \(\tau=0{,}5\) | \(a=0\) | Median |
| Quantile \(\tau=0{,}9\) | \(a=10\) | Phân vị trên của mẫu nhỏ này theo định nghĩa tối thiểu pinball |

Với Huber tại \(a=0{,}25\), bốn residual của các mẫu 0 nằm trong vùng bậc hai; outlier 10 nằm ngoài ngưỡng. Điều kiện đạo hàm theo \(a\) là \(4a-1=0\), suy ra \(a=0{,}25\).

Đây là ví dụ **ước lượng hằng số** để minh họa lực kéo của outlier. Với mạng nơ-ron thực tế, kết quả phụ thuộc nhiều yếu tố khác: dữ liệu đầu vào, số tham số, regularization, độ lệch nhãn và quá trình tối ưu.

## 8. Chọn loss theo yêu cầu nghiệp vụ và cấu trúc dữ liệu

| Mục tiêu dự đoán | Loss nên cân nhắc | Metric kiểm chứng |
|---|---|---|
| Dự đoán **giá trị kỳ vọng** của một đại lượng | MSE | RMSE, MSE và MAE bổ trợ |
| Dự đoán **trung vị** / sai lệch tuyệt đối điển hình | MAE; Huber khi muốn gradient trơn quanh 0 | MAE, median absolute error |
| Hồi quy có nhiễu/outlier nhưng vẫn muốn ưu tiên độ chính xác gần mục tiêu | Huber với \(\delta\) được chọn từ validation | MAE, RMSE, sai số theo nhóm và outlier |
| Chi phí **thiếu dự báo** cao hơn **dư dự báo** | Quantile \(\tau>0{,}5\) hoặc loss quyết định khác đã xác định | Pinball loss cùng \(\tau\), coverage và chi phí nghiệp vụ |
| Chi phí **dư dự báo** cao hơn **thiếu dự báo** | Quantile \(\tau<0{,}5\) | Pinball loss, coverage, chi phí |
| Cần dải dự đoán về độ bất định | Huấn luyện nhiều quantile, ví dụ 0,1 và 0,9 | Coverage, độ rộng khoảng, pinball score, kiểm tra theo nhóm |
| Dự đoán nhiều horizon/biến mục tiêu | Bất kỳ loss nào nhưng **chuẩn hóa và trọng số** cần rõ | Metric theo horizon, biến và tổng hợp có trọng số |

**Không có công thức chọn loss chỉ dựa trên tên ngành.** Ví dụ với dự báo lượng điện tiêu thụ, công ty vận hành có thể cần **mean** để lên kế hoạch tổng tài nguyên, **median** để đưa ra dự báo điển hình, hoặc **quantile 0,95** để dự phòng công suất. Mục tiêu quyết định tối ưu phải được nêu trước khi chọn loss.

### 8.1. Ảnh, âm thanh và văn bản cũng có hồi quy

- **Ảnh:** tọa độ bounding box, độ sâu, điểm mốc (*landmark*), đo kích thước sản phẩm. Outlier có thể do nhãn tọa độ sai; nhiều mô hình dùng thêm IoU hoặc loss hình học vì MSE tọa độ không phản ánh đầy đủ chất lượng hộp.
- **Âm thanh:** dự đoán mức âm lượng, thông số tín hiệu hoặc độ trễ. Độ dài clip và số frame hợp lệ có thể khác nhau.
- **Văn bản:** ước lượng thời gian xử lý, mức độ liên tục hoặc một điểm số thực. Cần kiểm tra nhãn là số liên tục thực sự hay nhãn thứ bậc (*ordinal*) cần mô hình khác.
- **Chuỗi thời gian:** dự báo nhiệt độ, nhu cầu, tải điện, sự cố. Các phân vị giúp mô tả bất định dự báo theo từng mốc thời gian.
- **Đồ thị:** dự đoán năng lượng phân tử, giá trị nút/cạnh hoặc một số đo toàn graph. Nếu mỗi graph có số nút khác nhau, phải quyết định loss lấy trung bình **theo graph hay theo nút**.

Ở cả năm loại dữ liệu, chia **train/validation/test** phải tương ứng với mục tiêu tổng quát hóa: bệnh nhân mới, speaker mới, tài liệu mới, thời điểm tương lai, thiết bị mới hoặc graph mới. Chọn loss đúng không khắc phục được rò rỉ thông tin giữa các tập.

## 9. Shape, reduction, masking và trọng số: tránh học sai mục tiêu

Trong PyTorch, `F.mse_loss`, `F.l1_loss` và `F.huber_loss` có tùy chọn `reduction`:

- `"none"`: giữ loss theo từng phần tử.
- `"sum"`: cộng loss của các phần tử.
- `"mean"`: lấy trung bình trên **các phần tử của tensor loss**.

Với tensor dự đoán và nhãn shape \((B,T,D)\), reduction `"mean"` thường chia cho \(B\times T\times D\), **không tự động loại padding hoặc thời điểm không có nhãn**.

### 9.1. Luôn kiểm tra shape của pred và target

```python
import torch
from torch.nn import functional as F

prediction = torch.randn(8, 1)
target_bad = torch.randn(8)

# Hai shape (8, 1) và (8,) có thể broadcast thành (8, 8).
# Đây thường là lỗi logic của hồi quy 1 đầu ra/mẫu.
assert prediction.shape != target_bad.shape

target = target_bad.unsqueeze(-1)
assert prediction.shape == target.shape == (8, 1)
loss = F.mse_loss(prediction, target)
```

**Broadcasting** trong loss có thể tạo phép so sánh sai giữa các mẫu hoặc làm tăng bậc tensor ngoài ý muốn. Không chữa lỗi bằng `reshape` tùy tiện; phải xác định trục nào là batch, horizon, feature và target.

### 9.2. Masked loss khi có padding hoặc nhãn thiếu

Giả sử mô hình dự báo \((B,T,1)\), nhưng một số bước không có nhãn hợp lệ. Ta nên tính loss chỉ trên các vị trí có mask bằng True:

```python
pred = torch.tensor([
    [[1.0], [2.0], [3.0]],
    [[4.0], [5.0], [6.0]],
])
target = torch.tensor([
    [[1.0], [4.0], [0.0]],
    [[2.0], [0.0], [6.0]],
])
valid = torch.tensor([
    [[True], [True], [False]],
    [[True], [False], [True]],
])
assert pred.shape == target.shape == valid.shape

per_element = F.huber_loss(pred, target, delta=1.0, reduction="none")
valid_weight = valid.to(per_element.dtype)
valid_count = valid_weight.sum()
if valid_count == 0:
    raise ValueError("Không có vị trí hợp lệ để tính loss")
masked_loss = (per_element * valid_weight).sum() / valid_count
print(masked_loss.item())  # (0 + 1.5 + 1.5 + 0) / 4 = 0.75
```

Đặt giá trị đích bị thiếu thành 0 rồi dùng loss mặc định **không tương đương masking**: mô hình sẽ bị phạt vì không dự đoán 0 ở các vị trí vốn không có nhãn. Với dữ liệu đa chuỗi hoặc đồ thị, cách lấy trung bình theo **mọi phần tử hợp lệ** gán trọng số cho chuỗi/graph dài hơn; nếu muốn **mỗi chuỗi/graph có trọng số bằng nhau**, phải tính trung bình trong từng đơn vị trước rồi mới lấy trung bình theo đơn vị.

### 9.3. Loss có trọng số theo chiều hoặc đối tượng

Với dự báo nhiều horizon \(h=1,\ldots,H\), một mục tiêu có trọng số là:

\[
L=\frac{\sum_{i,h}m_{i,h}w_h\,\ell(y_{i,h},\hat y_{i,h})}
{\sum_{i,h}m_{i,h}w_h},
\]

trong đó \(m_{i,h}\in\{0,1\}\) là mask và \(w_h\geq0\) là hệ số theo horizon. Mẫu số giữ thang loss tương đối nhất quán khi số vị trí hợp lệ thay đổi, nhưng nếu tất cả trọng số bằng 0 phải xử lý riêng. Nếu mục tiêu đòi **tổng chi phí** thay vì trung bình có trọng số, có thể chọn cách chuẩn hóa khác và phải công bố.

```python
pred = torch.randn(16, 6)        # (batch, horizon)
target = torch.randn(16, 6)
mask = torch.ones_like(target, dtype=torch.bool)
weights = torch.tensor([1., 1., 1.5, 2., 2.5, 3.])

per_element = F.mse_loss(pred, target, reduction="none")
weighted_mask = mask.to(pred.dtype) * weights.unsqueeze(0)
loss = (per_element * weighted_mask).sum() / weighted_mask.sum()
```

### 9.4. Nhãn ở nhiều thang đo

Một mạng dự đoán đồng thời **nhiệt độ** (hàng chục độ), **công suất** (hàng nghìn đơn vị) và **tỷ lệ lỗi** (0–1). Dùng MSE trực tiếp trên ba đầu ra có thể để biến có thang lớn chi phối tổng loss. Có thể:

- Chuẩn hóa target bằng thống kê **chỉ học từ train** rồi diễn giải dự đoán về đơn vị gốc.
- Chia loss theo từng đầu ra và đặt trọng số theo mục tiêu nghiệp vụ.
- Đánh giá **mỗi đại lượng bằng metric trên đơn vị gốc**, không chỉ một loss chuẩn hóa.

Khi chuẩn hóa \(y'=(y-\mu)/s\), ngưỡng Huber \(\delta\) được đo trên **thang đã chuẩn hóa**. Nếu muốn giữ cùng vị trí chuyển vùng ở đơn vị gốc, phải biến đổi ngưỡng tương ứng, chẳng hạn \(\delta'=\delta/s\) với \(s>0\). Với quantile, phép biến đổi đơn điệu tăng như chuẩn hóa tuyến tính với \(s>0\) vẫn bảo toàn thứ tự quantile, nhưng phải chuyển dự đoán về đơn vị gốc trước khi báo cáo.

## 10. Dự báo nhiều quantile và khoảng dự đoán

Thay vì chỉ dự đoán \(\hat y\), mô hình có thể trả ba giá trị:

\[
\hat q_{0.1}(x),\quad \hat q_{0.5}(x),\quad \hat q_{0.9}(x).
\]

- \(q_{0.1}\): phân vị thấp, thường nhạy với chi phí **dự báo dư**.
- \(q_{0.5}\): trung vị.
- \(q_{0.9}\): phân vị cao, thường nhạy với chi phí **dự báo thiếu**.

Khoảng \([\hat q_{0.1},\hat q_{0.9}]\) hướng đến **80% central prediction interval** nếu các quantile được ước lượng đúng và phân phối đánh giá tương ứng. Đây là **prediction interval của giá trị quan sát**, không tự động là **confidence interval của một tham số** và **không đảm bảo coverage trong mọi phân nhóm**.

### 10.1. Một head xuất nhiều quantile

```python
import torch
from torch import nn

quantiles = torch.tensor([0.1, 0.5, 0.9], dtype=torch.float32)
head = nn.Linear(32, 3)  # 3 quantile cho một target/mẫu

features = torch.randn(8, 32)
targets = torch.randn(8, 1)
q_pred = head(features)               # (B, 3)
residual = targets - q_pred           # (B, 3), broadcasting có chủ đích
tau = quantiles.view(1, -1)           # (1, 3)
q_loss = torch.maximum(
    tau * residual,
    (tau - 1) * residual
).mean()

assert q_pred.shape == (8, 3)
print(float(q_loss))
```

Ở đoạn này, broadcasting giữa `targets` shape `(B,1)` và `q_pred` shape `(B,3)` là **cố ý**: cùng một target được so với ba quantile. Nhưng nếu đầu ra là \((B,H,Q)\) cho nhiều horizon, cần đặt trục quantile ở vị trí cuối và bảo đảm nhãn có shape \((B,H,1)\), không vô tình so các horizon khác nhau.

### 10.2. Quantile crossing

Huấn luyện nhiều quantile độc lập **không bảo đảm** \(\hat q_{0.1}\leq\hat q_{0.5}\leq\hat q_{0.9}\) cho mọi đầu vào. Nếu \(\hat q_{0.9}<\hat q_{0.1}\), các đường quantile bị **crossing**, dẫn đến khoảng dự đoán vô nghĩa.

Cách xử lý gồm: thiết kế head bảo đảm thứ tự tăng, dùng regularizer phạt crossing, hoặc sắp xếp quantile sau dự đoán để báo cáo (cần đánh giá tác động; sắp xếp không phải luôn là giải pháp tối ưu khi huấn luyện). Một cách **đảm bảo thứ tự** là mô hình hóa các khoảng tăng dương:

```python
from torch.nn import functional as F

raw = torch.randn(8, 3)
q10 = raw[:, :1]
q50 = q10 + F.softplus(raw[:, 1:2])
q90 = q50 + F.softplus(raw[:, 2:3])
quantile_prediction = torch.cat([q10, q50, q90], dim=-1)

assert torch.all(quantile_prediction[:, 0] <= quantile_prediction[:, 1])
assert torch.all(quantile_prediction[:, 1] <= quantile_prediction[:, 2])
```

### 10.3. Đánh giá chất lượng quantile

Với \(\tau=0.9\), tỷ lệ bao phủ thực nghiệm được tính:

\[
\widehat{\mathrm{coverage}}_{0.9}
=\frac{1}{N}\sum_{i=1}^{N}\mathbf{1}(y_i\leq\hat q_{0.9}(x_i)).
\]

Một mô hình tốt theo pinball loss thường hướng đến coverage phù hợp; tuy nhiên **coverage tổng thể gần 90% không đủ** để kết luận hiệu chỉnh tốt trên mọi miền. Nên báo thêm coverage theo độ dài chuỗi, vùng hoạt động, loại thiết bị, mùa, phân khúc người dùng hoặc các nhóm quan trọng được xác định trước.

Với khoảng \([q_{0.1},q_{0.9}]\), đo cả:

- **Interval coverage:** tỷ lệ \(q_{0.1}(x_i)\leq y_i\leq q_{0.9}(x_i)\).
- **Mean interval width:** trung bình \(q_{0.9}(x_i)-q_{0.1}(x_i)\) khi thứ tự hợp lệ.
- **Pinball loss** theo từng quantile và tổng hợp với trọng số rõ ràng.

Mô hình tạo khoảng rất rộng có thể đạt coverage cao nhưng ít hữu ích; mô hình tạo khoảng rất hẹp có thể thiếu coverage. Cần xét **độ bao phủ cùng độ sắc nét của khoảng**.

## 11. Thực nghiệm PyTorch: cùng dữ liệu, nhiều hàm mất mát

Ví dụ sau tạo dữ liệu hồi quy **giả lập** một biến:

\[
y=1{,}5x+\varepsilon,
\]

với nhiễu thường ở nhiều mẫu và một tỷ lệ nhỏ nhãn bị cộng thêm nhiễu rất lớn nhằm mô phỏng outlier. Dữ liệu giả lập **không thể kết luận loss nào tốt nhất ngoài đời**; mục tiêu là minh họa quy trình so sánh được kiểm soát.

Ta cố định dữ liệu và split, khởi tạo **cùng trọng số ban đầu** cho các model, huấn luyện bằng từng loss, dùng **validation MAE** để chọn mô hình điểm điển hình trong nhóm MSE/MAE/Huber và đánh giá mô hình đã chọn trên test. Mô hình quantile 0,9 được đánh giá riêng vì nó **nhắm đến phân vị khác**, không nên loại chỉ vì MAE cao hơn.

```python
import copy
import torch
from torch import nn
from torch.nn import functional as F

torch.manual_seed(2026)
N = 400
x = torch.linspace(-2.0, 2.0, N).unsqueeze(1)
y = 1.5 * x + 0.4 * torch.randn_like(x)

# Thêm ngoại lệ vào 20 nhãn một cách tái lập.
outlier_idx = torch.randperm(N)[:20]
y[outlier_idx] += 8.0 * torch.randn(20, 1)

# Đối với bộ dữ liệu giả lập i.i.d. này, chia ngẫu nhiên theo mẫu.
perm = torch.randperm(N)
train_idx, val_idx, test_idx = perm[:320], perm[320:360], perm[360:]
assert len(set(train_idx.tolist()) & set(test_idx.tolist())) == 0
assert len(set(val_idx.tolist()) & set(test_idx.tolist())) == 0

base = nn.Linear(1, 1)  # Cùng khởi tạo cho mọi cấu hình.
initial = copy.deepcopy(base.state_dict())

def loss_for(name, prediction, truth):
    assert prediction.shape == truth.shape
    if name == "mse":
        return F.mse_loss(prediction, truth)
    if name == "mae":
        return F.l1_loss(prediction, truth)
    if name == "huber":
        return F.huber_loss(prediction, truth, delta=1.0)
    if name == "q90":
        r = truth - prediction
        return torch.maximum(0.9 * r, -0.1 * r).mean()
    raise ValueError(name)

models = {}
for name in ("mse", "mae", "huber", "q90"):
    net = nn.Linear(1, 1)
    net.load_state_dict(copy.deepcopy(initial))
    optimizer = torch.optim.Adam(net.parameters(), lr=0.05)
    net.train()
    for _ in range(220):
        optimizer.zero_grad()
        output = net(x[train_idx])
        loss = loss_for(name, output, y[train_idx])
        loss.backward()
        optimizer.step()
    net.eval()
    models[name] = net

def evaluate(model, index):
    with torch.inference_mode():
        p = model(x[index])
        t = y[index]
        return {
            "MAE": F.l1_loss(p, t).item(),
            "RMSE": F.mse_loss(p, t).sqrt().item(),
            "Pinball_90": loss_for("q90", p, t).item(),
            "Coverage_90": (t <= p).float().mean().item(),
        }

# Lựa chọn mục tiêu điểm bằng MAE, chỉ trên validation.
validation = {name: evaluate(models[name], val_idx)
              for name in ("mse", "mae", "huber")}
chosen = min(validation, key=lambda name: validation[name]["MAE"])

# Bước đánh giá sau lựa chọn (test chưa dùng khi chọn model).
test_point = evaluate(models[chosen], test_idx)
# Quantile q90 là một mục tiêu khác; tau=0.9 đã định trước.
test_q90 = evaluate(models["q90"], test_idx)

print("Validation MAE:", validation)
print("Mô hình điểm được chọn:", chosen, "Test:", test_point)
print("Q90 test:", test_q90)
```

### 11.1. Đọc kết quả cho đúng

- **Không mặc định** MSE, MAE hay Huber sẽ thắng ở mọi seed. Kết quả phụ thuộc độ nhiễu, tỷ lệ và độ lớn outlier, năng lực model, optimizer và ngân sách huấn luyện.
- Với mô hình **điểm điển hình** nếu mục tiêu đã chọn là MAE, so **MAE validation** để chọn, sau đó báo **MAE test** và **RMSE test** cho mô hình được khóa.
- Với mô hình **quantile 0,9**, xem **pinball test** và **coverage test** cùng phân tích theo nhóm, không so thẳng MAE với mô hình trung vị để nói quantile kém.
- Kích thước validation/test ở ví dụ này chỉ **40 mẫu/tập**, nên coverage hoặc metric có thể biến động mạnh; ở bài toán thật cần tập đủ lớn theo đơn vị độc lập và có thể thêm nhiều seed hoặc khoảng tin cậy phù hợp.
- Mô hình ở ví dụ là tuyến tính một đặc trưng, nhằm tách riêng ảnh hưởng của loss. Với mạng nơ-ron lớn, nên giữ cùng kiến trúc, split và quy trình chọn hyperparameter khi thử các loss.

## 12. Các bẫy tối ưu và đánh giá hay gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Đưa logits phân loại vào MSE chỉ vì mạng có một output | Có thể sai bản chất tác vụ và mục tiêu xác suất | Với phân loại dùng loss phân loại phù hợp; hồi quy mới xem các loss này |
| Dùng `target (B,)` với `pred (B,1)` | Broadcasting có thể tạo \((B,B)\) | Kiểm tra cùng shape trước loss |
| So MSE train của model A với MAE train của model B | Hai thang đo khác nhau, không chỉ ra model nào tốt hơn | Đánh giá bằng **cùng metric** ngoài training loss |
| Dùng Huber \(\delta=1\) cho mọi đơn vị target | Vùng chuyển bậc hai/tuyến tính không phù hợp | Chọn delta trên thang target và validation |
| Tính quantile bằng residual \(\hat y-y\) nhưng dùng công thức \(y-\hat y\) | Đảo chiều chi phí và phân vị | Ghi rõ quy ước residual và unit test hai chiều |
| Tính loss trên vùng padding hoặc missing labels | Mô hình học từ giá trị giả hoặc bị thiên lệch | Dùng `reduction="none"` và mask đúng mẫu số |
| Chọn loss, delta, tau hoặc threshold bằng điểm test | Test không còn độc lập | Chọn từ yêu cầu nghiệp vụ/train/validation; khóa trước test |
| Báo coverage 90% như một bảo đảm cá thể | Hiểu sai dự báo phân vị | Báo coverage thực nghiệm, độ lệch theo nhóm và distribution shift |
| Huấn luyện nhiều quantile độc lập, không xem crossing | \(q_{0.1}>q_{0.9}\) có thể xuất hiện | Kiểm tra và cân nhắc ràng buộc thứ tự |
| Dùng mixed precision nhưng loss/gradient thành NaN | Overflow, underflow, thang target lớn | Kiểm tra target scale, precision, GradScaler khi phù hợp, gradient clipping |
| MSE tốt trên train nhưng xấu ở đối tượng mới | Outlier, overfitting hoặc data leakage/domain shift | Chia theo người/máy/thời gian/graph và phân tích sai số trên test |

### 12.1. Huber và MAE không tự giải quyết dữ liệu bẩn

Với một số lượng nhỏ nhãn sai cực lớn, MAE/Huber có thể giảm ảnh hưởng của chúng trong cập nhật. Nhưng nếu nhãn bị sai **có hệ thống** (ví dụ cảm biến luôn lệch 5 đơn vị hoặc nhãn của một nhóm bị đảo dấu), thay loss không chữa được nguồn sai. Cần kiểm toán nhãn, xem phân phối residual và kiểm tra lỗi theo thời gian/thiết bị/nguồn.

### 12.2. Loss không cho biết toàn bộ chất lượng

Đối với dự báo điện, MAE trung bình có thể che lỗi ở ngày nhu cầu đỉnh; RMSE nhạy với đỉnh nhưng có thể bị vài outlier kéo lên; coverage quantile có thể tốt tổng thể nhưng rất thấp trong mùa nóng. Nên báo cáo nhiều metric **có mục đích**, cùng với phân tích theo phân khúc, và không chỉ chọn con số thuận lợi nhất sau khi xem test.

### 12.3. Chọn quantile theo chi phí bất đối xứng

Nếu chi phí dự báo thiếu 1 đơn vị là \(c_{\mathrm{under}}>0\), còn dự báo dư là \(c_{\mathrm{over}}>0\), và chi phí tuyến tính theo độ lệch, có thể đặt:

\[
\tau=\frac{c_{\mathrm{under}}}
{c_{\mathrm{under}}+c_{\mathrm{over}}}.
\]

Ví dụ thiếu hàng tốn 9 đơn vị chi phí, tồn kho dư tốn 1 đơn vị chi phí trên cùng lượng sai lệch thì \(\tau=9/(9+1)=0{,}9\). Đây là lập luận cho **loss tuyến tính bất đối xứng**; nếu có ràng buộc vận hành, chi phí phi tuyến hoặc dự báo tương tác nhiều thời điểm, có thể cần tối ưu một mục tiêu quyết định cụ thể hơn thay vì chỉ pinball loss.

## 13. Bài tập tự luyện

**Bài 1 — Tính loss.** Có \(y=[1,4]\), \(\hat y=[2,1]\). Hãy tính MSE, MAE, Huber với \(\delta=1\), và quantile loss với \(\tau=0{,}8\), đều lấy trung bình trên hai phần tử.

**Bài 2 — Outlier và nghiệm tối ưu.** Với tập nhãn \([1,1,1,9]\) và mô hình dự đoán hằng số, nghiệm tối ưu MSE là gì? Nghiệm tối ưu MAE là gì? Vì sao chúng khác nhau?

**Bài 3 — Dấu residual.** Một đơn vị dự báo thấp hơn thực tế 5 đơn vị, một đơn vị dự báo cao hơn thực tế 5 đơn vị. Với quantile \(\tau=0{,}9\), hai loss bằng bao nhiêu? Điều này thể hiện chính sách chi phí nào?

**Bài 4 — Huber \(\delta\).** Với residual có độ lớn 0,2; 2; 20, hãy giải thích tác dụng của \(\delta=1\) so với \(\delta=10\). Nếu target được chia 100 để chuẩn hóa, giữ nguyên \(\delta=1\) có duy trì cùng ngưỡng ở đơn vị gốc không?

**Bài 5 — Shape và mask.** Một mạng dự báo 24 bước cho 16 mẫu, trả `pred` shape `(16,24,1)`. `target` cũng shape như vậy, nhưng 20% bước bị missing. Dùng `F.mse_loss(pred,target)` có phù hợp không? Hãy mô tả hoặc viết công thức masked MSE.

**Bài 6 — Quantile interval.** Mô hình đưa ra \(q_{0.1}=10\) và \(q_{0.9}=20\), diễn giải khoảng đó như thế nào? Nếu trên test chỉ 60% nhãn nằm trong khoảng, nên kết luận gì và kiểm tra thêm những gì?

**Bài 7 — Thang loss.** Cùng dữ liệu hồi quy, model A huấn luyện với MSE có train loss 25, model B với MAE có train loss 4. Có thể nói B tốt hơn A không? Để so sánh cần làm gì?

**Bài 8 — Dự báo chi phí.** Thiếu dự báo một đơn vị gây thiệt hại 4 lần so với dự báo dư một đơn vị; giả sử chi phí tuyến tính, độc lập theo đơn vị. Chọn \(\tau\) bao nhiêu? Vì sao không mặc định dùng MSE?

### Đáp án tự đối chiếu

1. Residual \(r=y-\hat y=[-1,3]\). **MSE** \((1+9)/2=5\). **MAE** \((1+3)/2=2\). **Huber \(\delta=1\)**: \((0{,}5+2{,}5)/2=1{,}5\). **Quantile \(\tau=0{,}8\)**: overprediction 1 đơn vị bị phạt \(0{,}2\), underprediction 3 đơn vị bị phạt \(2{,}4\), trung bình \((0{,}2+2{,}4)/2=1{,}3\).
2. **MSE** tối ưu tại mean \((1+1+1+9)/4=3\). **MAE** tối ưu tại median \(1\). Outlier 9 kéo mean lên nhưng không kéo median khỏi 1.
3. Residual underprediction \(r=+5\) có loss \(0{,}9\times5=4{,}5\); overprediction \(r=-5\) có loss \(0{,}1\times5=0{,}5\). Thiếu dự báo bị phạt gấp 9 lần so với dư cùng độ lớn.
4. Với \(\delta=1\), residual 0,2 ở vùng bậc hai, còn 2 và 20 ở vùng tuyến tính. Với \(\delta=10\), 0,2 và 2 ở vùng bậc hai, 20 ở vùng tuyến tính. Nếu target chia 100, muốn giữ ngưỡng 1 đơn vị **gốc** thì \(\delta'=0{,}01\), không phải 1.
5. Không phù hợp nếu giá trị missing được điền giả và vẫn tham gia loss. Dùng \(\sum m_{i,t}(\hat y_{i,t}-y_{i,t})^2/\sum m_{i,t}\), với \(m\) bằng 1 ở vị trí hợp lệ và 0 ở vị trí thiếu; kiểm tra mẫu số khác 0.
6. Nếu mô hình đã hiệu chỉnh và phân phối phù hợp, đây là khoảng dự đoán trung tâm **hướng đến coverage 80%**, không phải bảo đảm từng quan sát. Coverage test 60% là thấp hơn mục tiêu, có thể do mô hình sai, drift, tập nhỏ hoặc cách tính metric; kiểm tra số lượng mẫu, phân nhóm, crossing, độ rộng khoảng và quy trình đánh giá.
7. **Không thể**, vì 25 là bình phương đơn vị còn 4 là đơn vị gốc. Đánh giá hai mô hình trên **cùng validation/test** bằng MAE, RMSE và chỉ số nghiệp vụ đã định trước; không lấy training loss khác loại làm tiêu chuẩn chung.
8. \(\tau=4/(4+1)=0{,}8\). Quantile loss phản ánh chi phí thiếu/dư bất đối xứng tuyến tính, trong khi MSE đối xứng và bình phương sai lệch.

## Ghi nhớ

- **MSE:** bậc hai, gradient lớn khi residual lớn, phù hợp mục tiêu **mean** và chi phí bình phương.
- **MAE:** tuyến tính, ít nhạy hơn với outlier, hướng đến **median**.
- **Huber:** bậc hai gần 0, tuyến tính khi sai số vượt \(\delta\); chọn ngưỡng theo **thang target và validation**.
- **Quantile loss:** không đối xứng; \(\tau>0{,}5\) phạt dự báo thiếu mạnh hơn, \(\tau<0{,}5\) phạt dự báo dư mạnh hơn; hướng đến **conditional quantile**.
- **Shape/reduction/mask:** phải thống nhất đơn vị lấy trung bình (mẫu, token, bước, nút hay graph); không để padding hoặc broadcasting sai làm đổi loss.
- **Đánh giá:** so mô hình theo cùng dữ liệu và các **metric có ý nghĩa nghiệp vụ**, kiểm tra độ ổn định, outlier, coverage và chi phí, không so trị số của các loss khác đơn vị.

Khi thiết kế hồi quy bằng mạng nơ-ron, hãy chọn hàm mất mát theo **đại lượng cần dự đoán và hậu quả của sai số**, không chỉ theo thói quen sử dụng MSE. Một thí nghiệm được kiểm soát — cùng dữ liệu, cùng kiến trúc phù hợp, cùng giao thức chọn mô hình và các metric đánh giá đúng — mới cho phép kết luận đáng tin cậy về sự khác biệt giữa các loss trong **AI_DEEP_LEARNING**.
