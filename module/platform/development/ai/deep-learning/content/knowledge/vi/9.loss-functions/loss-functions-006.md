# Loss cho segmentation với Dice, IoU và cross-entropy

Trong **segmentation** (phân đoạn), mô hình không chỉ dự đoán một nhãn cho toàn bộ ảnh mà phải dự đoán nhãn cho từng **pixel** hoặc từng phần tử không gian. Hai mô hình có cùng accuracy theo pixel vẫn có thể khác nhau đáng kể về khả năng nhận diện vật thể nhỏ, bảo toàn đường biên hoặc tránh bỏ sót vùng hiếm. Vì vậy, lựa chọn **hàm mất mát (loss)** có ảnh hưởng trực tiếp đến việc mô hình học điều gì, còn lựa chọn **metric** quyết định chúng ta đánh giá chất lượng đầu ra ra sao.

Bài thuộc chương **Hàm mất mát** của mô-đun **AI_DEEP_LEARNING**, trong đó người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm. Segmentation ảnh là ví dụ chính; cùng nguyên tắc loss trên phần tử có thể mở rộng sang phân đoạn theo thời gian âm thanh, gán nhãn token hoặc gán nhãn vùng/nút nếu **cấu trúc nhãn** tương ứng.

> **Điểm cần phân biệt:** *Dice* và *IoU* thường được báo cáo dưới dạng **metric trên mask rời rạc**. Muốn dùng chúng làm loss khả vi, cần thay quyết định rời rạc bằng **xác suất mềm (soft probabilities)**. Cross-entropy/BCE thì tính trực tiếp từ logits theo từng phần tử và có gradient mượt trong thiết lập thông thường.

## 1. Mục tiêu học tập và ba dạng segmentation

Sau bài, người học có thể:

1. Tính bằng tay Dice và IoU từ TP, FP, FN; giải thích mối quan hệ giữa hai metric.
2. Chọn đúng số kênh đầu ra, dạng target và loss cho **binary**, **multiclass** hoặc **multilabel segmentation**.
3. Xây dựng **soft Dice loss**, **soft IoU/Jaccard loss** và kết hợp chúng với cross-entropy/BCE một cách có chủ đích.
4. Xử lý vấn đề lớp nền chiếm đa số, vùng nhỏ, mask rỗng, pixel cần bỏ qua và trọng số lớp.
5. Triển khai, kiểm tra tensor shape, gradient và phép giảm chiều loss bằng PyTorch; thiết kế phép so sánh thí nghiệm công bằng.

Trước hết, xác định **mỗi pixel có thể thuộc bao nhiêu nhãn đúng?**

| Tác vụ | Ví dụ | Logits | Target thông dụng | Loss phân loại theo pixel |
| --- | --- | --- | --- | --- |
| **Nhị phân (binary)** | Tổn thương / nền; lỗi bề mặt / nền | `[B,1,H,W]` | Float `[B,1,H,W]`, giá trị 0/1 | `BCEWithLogitsLoss` |
| **Đa lớp loại trừ (multiclass)** | Nền, đường, xe, người; mỗi pixel đúng một lớp | `[B,C,H,W]` | Long `[B,H,W]`, giá trị từ 0 đến `C-1` | `CrossEntropyLoss` |
| **Đa nhãn (multilabel)** | Cùng vị trí có thể gắn nhiều nhãn sự kiện | `[B,C,H,W]` | Float `[B,C,H,W]`, mỗi nhãn 0/1 | `BCEWithLogitsLoss` |

Trong đó $B$ là batch size, $C$ là số lớp/nhãn, $H,W$ là chiều cao và chiều rộng mask. Với ảnh 3D, thay các chiều không gian theo dữ liệu, chẳng hạn `[B,C,D,H,W]`. Với chuỗi được gán nhãn theo từng bước, có thể dùng dạng `[B,T,C]` hoặc `[B,C,T]` tùy API.

**Ví dụ phân biệt:** Nếu một pixel chỉ có thể là “nền”, “cây” **hoặc** “đường”, đó là multiclass. Nếu mỗi pixel có thể đồng thời có thuộc tính “có bóng đổ” và “đường ướt”, hai thuộc tính có thể là multilabel. Không chọn softmax hay sigmoid dựa vào số lượng nhãn trong dataset; phải xem **quan hệ giữa các nhãn tại cùng một pixel**.

## 2. Dice và IoU trên mask nhị phân

Với mask dự đoán $\hat y_i\in\{0,1\}$ và nhãn thật $y_i\in\{0,1\}$ tại từng pixel $i$:

- **TP** (*true positives*): dự đoán foreground và nhãn thật cũng foreground.
- **FP** (*false positives*): dự đoán foreground nhưng thực tế là nền.
- **FN** (*false negatives*): dự đoán nền nhưng thực tế là foreground.
- **TN**: dự đoán nền và thực tế nền; TN không xuất hiện trực tiếp trong công thức Dice/IoU cho foreground.

Đặt $A$ là tập pixel dự đoán foreground và $G$ là tập pixel foreground trong ground truth:

$$
\operatorname{Dice}(A,G)
=\frac{2|A\cap G|}{|A|+|G|}
=\frac{2TP}{2TP+FP+FN},
$$

$$
\operatorname{IoU}(A,G)
=\frac{|A\cap G|}{|A\cup G|}
=\frac{TP}{TP+FP+FN}.
$$

Dice còn được gọi là **Sørensen–Dice coefficient**; với mask nhị phân và một lớp foreground, biểu thức Dice trùng với **F1-score của lớp dương**. IoU thường gọi là **Jaccard index**. Giá trị đều trong $[0,1]$ nếu mẫu số xác định: 1 là trùng khớp hoàn toàn, 0 là không có giao nhau.

### Ví dụ tính tay với bốn pixel

Giả sử ground truth và dự đoán sau ngưỡng:

$$
y=[1,1,0,0],\qquad \hat y=[1,0,1,0].
$$

Ta có $TP=1$, $FP=1$, $FN=1$, $TN=1$. Do đó:

$$
\operatorname{Dice}=\frac{2}{2+1+1}=0.5,
\qquad
\operatorname{IoU}=\frac{1}{1+1+1}=\frac13\approx0.3333.
$$

Khi cùng tính từ những TP, FP, FN và mẫu số khác 0:

$$
\operatorname{Dice}
=\frac{2\,\operatorname{IoU}}{1+\operatorname{IoU}},
\qquad
\operatorname{IoU}
=\frac{\operatorname{Dice}}{2-\operatorname{Dice}}.
$$

Vì thế cùng một cặp mask có **Dice thường lớn hơn IoU** (trừ các trường hợp bằng 0 hoặc 1). Điều này không có nghĩa Dice tốt hơn; đó là hai thang đo khác nhau cho cùng giao/hợp. Khi macro-average qua nhiều lớp hoặc nhiều ảnh, **không** chuyển đổi trung bình Dice thành trung bình IoU bằng công thức trên: quan hệ phi tuyến chỉ đúng **trước bước lấy trung bình** cho mỗi trường hợp có giá trị xác định.

### Mask rỗng: quy ước phải được công bố

Nếu cả ground truth và prediction đều **không có foreground**, $TP=FP=FN=0$ và công thức cơ bản nhận dạng $0/0$. Phải chọn rõ quy ước:

- **Bỏ qua mẫu/lớp vắng mặt** khi tính trung bình, và công bố số lượng mẫu hợp lệ.
- **Tính điểm 1** cho hai mask đều rỗng, nhưng điểm trung bình có thể tăng nhiều trong dataset đa số là ảnh không có vật thể.
- **Dùng quy ước riêng của benchmark**, nếu bộ đánh giá chính thức đã chỉ định.

Nếu ground truth rỗng nhưng dự đoán có pixel foreground, IoU/Dice thông thường bằng 0 vì có FP. Nếu ground truth có foreground nhưng dự đoán rỗng, điểm cũng bằng 0 vì có FN. Không coi mọi trường hợp “ground truth rỗng” đều là dự đoán đúng.

## 3. Vì sao cross-entropy vẫn quan trọng?

Dice/IoU nhấn mạnh **độ chồng lấp vùng**. Cross-entropy/BCE cho tín hiệu học theo **từng pixel**, thường giúp tối ưu ổn định và học xác suất cho từng vị trí.

### 3.1. Binary cross-entropy (BCE)

Với mỗi pixel có logit $z_i\in\mathbb R$, xác suất $p_i=\sigma(z_i)$ và target $y_i\in\{0,1\}$:

$$
\ell_{\mathrm{BCE}}(p_i,y_i)
=-y_i\log p_i-(1-y_i)\log(1-p_i).
$$

Với $N$ pixel hợp lệ trong minibatch, dạng trung bình đơn giản:

$$
L_{\mathrm{BCE}}=\frac1N\sum_{i=1}^{N}\ell_{\mathrm{BCE}}(p_i,y_i).
$$

Trong PyTorch, **`BCEWithLogitsLoss` nhận logits** và kết hợp sigmoid với BCE ổn định số học; không thêm `torch.sigmoid` trước loss. Sigmoid chỉ dùng khi cần xác suất để tính soft Dice/soft IoU hoặc suy luận.

Khi background chiếm phần lớn diện tích, BCE trung bình có thể chịu ảnh hưởng lớn của các pixel nền; model có thể tối ưu BCE mà vẫn bỏ sót đối tượng rất nhỏ. Có thể cân bằng với Dice/IoU hoặc weighting thích hợp, nhưng không mặc định thay toàn bộ BCE bằng một overlap loss.

### 3.2. Cross-entropy đa lớp (CE)

Với $C$ lớp loại trừ, logits $z_{i,c}$, softmax:

$$
p_{i,c}=\frac{\exp(z_{i,c})}{\sum_{k=1}^{C}\exp(z_{i,k})},
\qquad
\sum_{c=1}^{C}p_{i,c}=1.
$$

Nếu nhãn thật pixel $i$ có chỉ số $y_i\in\{0,\ldots,C-1\}$:

$$
\ell_{\mathrm{CE}}(z_i,y_i)=-\log p_{i,y_i}
=-\;z_{i,y_i}+\log\left(\sum_{c=1}^{C}e^{z_{i,c}}\right).
$$

PyTorch `nn.CrossEntropyLoss` nhận trực tiếp logits `[B,C,H,W]` và target `[B,H,W]` dạng `torch.long` (trong trường hợp nhãn chỉ số lớp). Không áp `softmax` cho logits trước CE. Nếu target chứa các pixel chưa được gán nhãn, có thể dùng `ignore_index` với một ID sentinel nằm ngoài tập lớp, ví dụ `255`, và đảm bảo các metric/overlap loss cũng loại đúng các vị trí ấy.

### 3.3. Loss và metric không phải cùng phép đo

Hai mask có thể có cùng Dice rời rạc nhưng các xác suất khác nhau: mô hình dự đoán đúng pixel foreground với xác suất 0.51 hay 0.99 đều thành giá trị 1 khi dùng ngưỡng 0.5, nhưng BCE sẽ phân biệt mức tự tin. Ngược lại, một lỗi nhỏ trên vật thể rất hiếm có thể tác động mạnh tới Dice/IoU mà ảnh hưởng ít tới BCE trung bình trên toàn ảnh.

Do đó, thiết kế loss và bộ metric nên được xem là **hai quyết định phối hợp nhưng riêng biệt**. Loss cần khả vi để tối ưu; metric phản ánh yêu cầu nghiệp vụ, quy tắc ngưỡng và chuẩn đánh giá.

## 4. Soft Dice loss: thay mask cứng bằng xác suất

Nếu áp ngưỡng `p > 0.5` rồi tính Dice trong training, phép tạo mask nhị phân làm mất thông tin gradient cho phần lớn cách dùng autodiff. Cần tính **soft Dice** trực tiếp từ $p_i\in[0,1]$:

$$
I=\sum_i p_i y_i,\qquad
P=\sum_i p_i,\qquad
Y=\sum_i y_i.
$$

Một công thức thông dụng có số làm trơn $\varepsilon>0$:

$$
D_{\mathrm{soft}}
=\frac{2I+\varepsilon}{P+Y+\varepsilon},
\qquad
L_{\mathrm{Dice}}=1-D_{\mathrm{soft}}.
$$

Với target nhị phân, $I$ là lượng foreground dự đoán chồng lên vùng thật theo xác suất. $P$ và $Y$ phản ánh tổng “khối lượng” foreground dự đoán và foreground thật. Công thức có thể lấy tổng trên pixel của **từng mẫu và từng lớp**, rồi mới lấy trung bình; hoặc lấy tổng trên toàn batch trước khi chia. **Hai cách giảm chiều không giống nhau**.

### Soft Dice có gradient như thế nào?

Với $A=2I+\varepsilon$ và $B=P+Y+\varepsilon$:

$$
\frac{\partial D_{\mathrm{soft}}}{\partial p_j}
=\frac{2y_j B-A}{B^2}.
$$

Đạo hàm của loss là số đối của đạo hàm trên; nó phụ thuộc cả mask, không chỉ pixel $j$. Đây là đặc điểm overlap loss: thay đổi một pixel có tác động dựa trên tổng vùng foreground ở mẫu/lớp.

**Lưu ý:** gradient này là theo **xác suất $p_j$**, còn gradient theo logit nhận thêm nhân tử $\sigma'(z_j)=p_j(1-p_j)$ đối với binary hoặc Jacobian softmax với multiclass. Nếu sigmoid bão hòa ở logit rất lớn về trị tuyệt đối, gradient theo logit vẫn có thể nhỏ. Số làm trơn **không loại bỏ hoàn toàn** hiện tượng bão hòa.

### Cách giảm chiều ảnh hưởng đến vùng nhỏ

Giả sử một minibatch chứa một ảnh có tổn thương chiếm 10 pixel và một ảnh có vùng tổn thương chiếm 10.000 pixel:

- **Global/batch Dice:** cộng $I,P,Y$ trên cả batch rồi mới chia. Vùng lớn thường chi phối giá trị loss và gradient.
- **Per-image Dice:** tính Dice cho từng ảnh rồi lấy trung bình. Mỗi ảnh có trọng số tương đương ở mức mẫu, thích hợp khi cần đối xử cân bằng hơn giữa ảnh có kích thước vùng khác nhau.
- **Per-class Dice:** trong multiclass, tính riêng cho từng lớp rồi lấy trung bình macro, hoặc gán trọng số ưu tiên lớp hiếm khi có lý do.

Không có cách giảm chiều đúng cho mọi bài toán. Cần chọn theo mục tiêu và quy tắc đánh giá; nhất quán khi báo cáo và so sánh.

### Soft Dice và mask rỗng

Khi target của một ảnh hoàn toàn rỗng ($Y=0$), ta có $I=0$:

$$
D_{\mathrm{soft}}=\frac{\varepsilon}{P+\varepsilon}.
$$

Nếu mô hình dự đoán gần như không có foreground, loss nhỏ; nếu dự đoán nhiều foreground, loss lớn. Tuy nhiên, khi $P$ rất lớn so với $\varepsilon$, gradient riêng của Dice trên ảnh rỗng có thể rất nhỏ. BCE thường cung cấp thêm tín hiệu hữu ích để ngăn false positive nền. Một phương án khác là **bỏ qua class/sample vắng mặt trong Dice** nhưng vẫn tính BCE/CE; nếu chọn như vậy, phải ghi rõ tác động đến lớp hiếm và tỷ lệ mẫu rỗng.

## 5. Soft IoU/Jaccard loss

Trên mask cứng, $|A\cup G|=|A|+|G|-|A\cap G|$. Một mở rộng mềm thường dùng:

$$
U=P+Y-I,\qquad
J_{\mathrm{soft}}=\frac{I+\varepsilon}{U+\varepsilon},
\qquad
L_{\mathrm{IoU}}=1-J_{\mathrm{soft}}.
$$

Soft IoU khuyến khích phần giao lớn và phần hợp nhỏ; giống soft Dice, đây là **surrogate khả vi**, không bằng chính xác hard IoU sau khi lấy ngưỡng trong mọi trường hợp.

Với $A=I+\varepsilon$, $B=U+\varepsilon$:

$$
\frac{\partial J_{\mathrm{soft}}}{\partial p_j}
=\frac{y_j B-A(1-y_j)}{B^2}.
$$

Ở đây $\partial I/\partial p_j=y_j$, còn $\partial U/\partial p_j=1-y_j$. Với target nhị phân và xác suất $p\in[0,1]$, $U\ge0$; hằng số $\varepsilon$ giúp tránh chia cho 0 nhưng cũng ảnh hưởng giá trị loss, đặc biệt ở vùng nhỏ.

**Quan hệ giữa soft Dice và soft IoU:** nếu **không làm trơn** và dùng đúng cùng $I,P,Y$:

$$
D_{\mathrm{soft}}=\frac{2I}{P+Y},
\qquad
J_{\mathrm{soft}}=\frac{I}{P+Y-I}
\quad\Rightarrow\quad
D_{\mathrm{soft}}=\frac{2J_{\mathrm{soft}}}{1+J_{\mathrm{soft}}}.
$$

Khi dùng các công thức làm trơn có hằng số ở tử/mẫu như trên hoặc các biến thể “squared Dice”, quan hệ biến đổi này **không nhất thiết còn chính xác**. Ngoài ra, trung bình theo ảnh/lớp khác với tính global overlap. Không dùng hệ thức Dice–IoU để suy ra một metric trung bình từ metric trung bình kia.

### Dice loss hay IoU loss?

| Tiêu chí | Soft Dice loss | Soft IoU loss |
| --- | --- | --- |
| Mục tiêu trực tiếp | Hệ số chồng lấp kiểu Dice/F1 | Hệ số giao trên hợp kiểu Jaccard |
| Công thức thường dùng | `1 - (2I+eps)/(P+Y+eps)` | `1 - (I+eps)/(P+Y-I+eps)` |
| Ảnh hưởng vùng nhỏ | Có thể hữu ích khi đánh giá thiên về foreground | Cũng phù hợp khi metric chính là IoU |
| Mask rỗng | Cần quy ước/làm trơn và thường kết hợp BCE | Cần quy ước/làm trơn; dễ nhạy với mẫu số nhỏ |
| Điểm khác nhau | Thang Dice thường cao hơn trên cùng mask cứng | IoU thường nghiêm hơn về thang đo |
| Điều cần kiểm chứng | Cách gộp ảnh/lớp, hệ số smoothing | Cách gộp ảnh/lớp, hệ số smoothing |

Không nên cho rằng loss tối ưu Dice **luôn** cho Dice test tốt nhất hoặc tối ưu IoU **luôn** cho IoU test tốt nhất. Quá trình huấn luyện còn chịu ảnh hưởng khởi tạo, optimizer, nhiễu nhãn, mất cân bằng, learning rate và surrogate được chọn.

## 6. Kết hợp cross-entropy với overlap loss

Một hướng thực dụng là dùng loss kết hợp:

$$
L_{\mathrm{total}}
=\lambda_{\mathrm{CE}}L_{\mathrm{CE/BCE}}
+\lambda_D L_{\mathrm{Dice}}
+\lambda_J L_{\mathrm{IoU}},
\qquad \lambda_{\mathrm{CE}},\lambda_D,\lambda_J\ge0.
$$

Trong đó có thể chọn $\lambda_J=0$ nếu chỉ muốn **CE + Dice**, hoặc $\lambda_D=0$ nếu chỉ muốn **CE + IoU**. Không cần mặc định dùng cả ba vì Dice và IoU nhấn mạnh nhiều thông tin tương tự.

Một baseline để bắt đầu, với từng loss đã được giảm chiều tương thích, là:

$$
L=L_{\mathrm{CE/BCE}}+L_{\mathrm{Dice}}.
$$

Hệ số 1:1 **không được bảo đảm tối ưu**: CE và Dice có thang giá trị/gradient khác nhau, và việc tăng trọng số Dice có thể làm giảm khả năng hiệu chuẩn xác suất dù cải thiện overlap. Nên so sánh các hệ số trên validation và kiểm tra cả Dice/IoU lẫn false positive/false negative theo trường hợp.

### BCE/CE cung cấp gì mà Dice/IoU không cung cấp?

- Cross-entropy/BCE cho tín hiệu học phân loại **từng pixel**, kể cả những ảnh không chứa foreground.
- Dice/IoU nhấn mạnh tỷ lệ **vùng chồng lấp** và có thể giảm tác động của nền quá lớn.
- CE/BCE có thể phù hợp hơn nếu cần **xác suất được hiệu chuẩn**, nhưng việc dùng CE/BCE cũng không tự bảo đảm calibration.
- Loss kết hợp tận dụng hai đặc điểm, đổi lại phải định nghĩa rõ cách giảm chiều và các hệ số.

### Tversky và Focal Tversky khi FP/FN có chi phí khác nhau

Nếu bỏ sót một vùng nhỏ nghiêm trọng hơn tạo cảnh báo giả, có thể xét biến thể **Tversky**:

$$
T=\frac{TP+\varepsilon}{TP+\alpha FP+\beta FN+\varepsilon},
\qquad
L_T=1-T.
$$

Với mask mềm, thay $TP=\sum p y$, $FP=\sum p(1-y)$, $FN=\sum (1-p)y$. Khi $\alpha=\beta=0.5$ và bỏ qua smoothing, $T$ có thang Dice. Một biến thể **Focal Tversky** áp dụng $(1-T)^\gamma$ với $\gamma$ được chọn theo mục tiêu. Những biến thể này hữu ích để **thử nghiệm có kiểm chứng**, không thay thế việc đo trade-off precision/recall và không phải nội dung cốt lõi buộc phải dùng.

## 7. Triển khai Dice + BCE cho binary segmentation bằng PyTorch

Giả sử U-Net hoặc một decoder CNN xuất **một logit cho mỗi pixel**. Target là mask float có cùng shape. Đoạn dưới tính BCE trên các pixel hợp lệ và soft Dice **theo từng ảnh**, sau đó lấy trung bình qua những ảnh còn pixel hợp lệ.

```python
import torch
import torch.nn.functional as F


def binary_bce_dice_loss(
    logits: torch.Tensor,
    target: torch.Tensor,
    valid_mask: torch.Tensor | None = None,
    dice_weight: float = 1.0,
    eps: float = 1e-6,
) -> torch.Tensor:
    """
    logits, target: [B, 1, H, W].
    target: float 0/1 tại những pixel đã gán nhãn.
    valid_mask: bool cùng shape; True nếu pixel được phép tính loss.
    """
    if logits.shape != target.shape or logits.ndim != 4:
        raise ValueError("logits/target phải có cùng shape [B,1,H,W]")
    if logits.shape[1] != 1:
        raise ValueError("Binary segmentation phải có một kênh logit")
    if valid_mask is None:
        valid_mask = torch.ones_like(target, dtype=torch.bool)
    if valid_mask.shape != target.shape:
        raise ValueError("valid_mask phải cùng shape với target")
    if not bool(valid_mask.any()):
        raise ValueError("Batch không có pixel hợp lệ")

    target = target.to(dtype=logits.dtype)
    mask = valid_mask.to(dtype=logits.dtype)

    # BCE trên các pixel hợp lệ: loss nhận logits, không nhận sigmoid trước.
    per_pixel = F.binary_cross_entropy_with_logits(
        logits, target, reduction="none"
    )
    bce = (per_pixel * mask).sum() / mask.sum()

    # Soft Dice theo mẫu; bỏ qua mẫu không có pixel hợp lệ.
    p = (torch.sigmoid(logits) * mask).flatten(start_dim=1)
    t = (target * mask).flatten(start_dim=1)
    intersection = (p * t).sum(dim=1)
    denominator = p.sum(dim=1) + t.sum(dim=1)
    dice_per_image = (2 * intersection + eps) / (denominator + eps)
    has_valid = valid_mask.flatten(start_dim=1).any(dim=1)
    dice_loss = 1 - dice_per_image[has_valid].mean()

    return bce + dice_weight * dice_loss


torch.manual_seed(7)
logits = torch.randn(2, 1, 4, 4, requires_grad=True)
target = torch.zeros(2, 1, 4, 4)
target[0, 0, 1:3, 1:3] = 1.0
# Ảnh thứ hai không có foreground: đó vẫn là mask hợp lệ.
valid_mask = torch.ones_like(target, dtype=torch.bool)
valid_mask[0, 0, 0, 0] = False  # pixel không hợp lệ

loss = binary_bce_dice_loss(logits, target, valid_mask)
loss.backward()
assert logits.grad is not None
assert torch.isfinite(logits.grad).all()
print("loss:", float(loss.detach()))
```

Đọc kỹ các lựa chọn trong đoạn mã:

- `binary_cross_entropy_with_logits` **không** nhận xác suất đã qua sigmoid; Dice lại cần xác suất, nên tính sigmoid **chỉ cho nhánh Dice**.
- BCE trung bình theo **mọi pixel hợp lệ** trong batch, còn Dice trung bình **theo ảnh**. Hai thành phần này có quy tắc trọng số mẫu khác nhau; cần ghi rõ khi so sánh kết quả.
- Ảnh không có foreground nhưng có pixel hợp lệ **vẫn tham gia** Dice. Chỉ bỏ qua ảnh không có bất kỳ pixel hợp lệ nào; toàn batch không hợp lệ được chặn bằng lỗi.
- Với pixel không hợp lệ, target nên là một **giá trị đệm hữu hạn**, ví dụ 0. Đừng đưa NaN vào target rồi cho rằng nhân với mask 0 sẽ luôn an toàn.

## 8. Triển khai CE + multiclass Dice và `ignore_index`

Với segmentation đa lớp, softmax chạy theo **chiều lớp**. Dice theo lớp cần target dạng **one-hot**, còn CE của PyTorch thường nhận **chỉ số lớp**:

- CE nhận target long `[B,H,W]`.
- Dice chuyển target index thành one-hot `[B,C,H,W]` rồi so với softmax của logits.
- Pixel có ID `ignore_index=255` cần bỏ khỏi **cả CE và Dice**. Không truyền 255 trực tiếp vào `one_hot(num_classes=C)`.

```python
import torch
import torch.nn.functional as F


def multiclass_ce_dice_loss(
    logits: torch.Tensor,
    target: torch.Tensor,
    ignore_index: int = 255,
    include_background: bool = False,
    dice_weight: float = 1.0,
    eps: float = 1e-6,
) -> torch.Tensor:
    """
    logits: [B, C, H, W], C >= 2.
    target: [B, H, W], int64; 0..C-1 hoặc ignore_index.
    Dice macro theo mẫu/lớp; lớp vắng mặt vẫn tham gia loss.
    """
    if logits.ndim != 4 or target.ndim != 3:
        raise ValueError("Yêu cầu logits [B,C,H,W], target [B,H,W]")
    B, C, H, W = logits.shape
    if C < 2 or target.shape != (B, H, W):
        raise ValueError("Số lớp hoặc shape target không hợp lệ")
    if target.dtype != torch.long:
        raise TypeError("Target multiclass cần torch.long")

    valid = target != ignore_index
    if not bool(valid.any()):
        raise ValueError("Batch không có pixel hợp lệ")

    ce = F.cross_entropy(logits, target, ignore_index=ignore_index)

    # Chuyển pixel ignore thành chỉ số hợp lệ tạm thời rồi mask đi.
    safe_target = target.masked_fill(~valid, 0)
    one_hot = F.one_hot(safe_target, num_classes=C)
    one_hot = one_hot.permute(0, 3, 1, 2).to(dtype=logits.dtype)
    mask = valid.unsqueeze(1).to(dtype=logits.dtype)
    probabilities = torch.softmax(logits, dim=1) * mask
    one_hot = one_hot * mask

    intersection = (probabilities * one_hot).sum(dim=(2, 3))  # [B,C]
    denominator = probabilities.sum(dim=(2, 3)) + one_hot.sum(dim=(2, 3))
    dice = (2 * intersection + eps) / (denominator + eps)

    if not include_background:
        dice = dice[:, 1:]  # giả định lớp 0 là background

    has_valid_image = valid.flatten(start_dim=1).any(dim=1)
    dice_loss = 1 - dice[has_valid_image].mean()
    return ce + dice_weight * dice_loss


torch.manual_seed(11)
logits = torch.randn(2, 3, 4, 4, requires_grad=True)  # 3 lớp
target = torch.randint(0, 3, (2, 4, 4), dtype=torch.long)
target[0, 0, 0] = 255  # pixel chưa có nhãn hợp lệ
loss = multiclass_ce_dice_loss(
    logits, target, ignore_index=255, include_background=False
)
loss.backward()
assert torch.isfinite(loss)
assert logits.grad is not None
assert torch.isfinite(logits.grad).all()
print("loss:", float(loss.detach()))
```

**Quy ước của ví dụ:** lớp 0 là background; Dice tính theo **ảnh và lớp foreground**, sau đó macro-average. Mã **giữ cả các lớp không xuất hiện trong ground truth**: nếu mô hình dự đoán xác suất foreground tại lớp vắng mặt, Dice của lớp đó có thể thấp, phản ánh false positive. Một thiết kế khác bỏ qua lớp vắng mặt khi tính Dice cũng có thể được dùng, nhưng phải ghi rõ vì loss và gradient thay đổi. CE ở đây vẫn tính cả background tại pixel hợp lệ.

Nếu toàn bộ một ảnh bị ignore, ảnh đó bị bỏ khỏi thành phần Dice; nếu **cả batch** bị ignore, hàm chủ động báo lỗi để tránh tạo một giá trị loss không có ý nghĩa. Trong trường hợp target mềm như label smoothing, hàm trên **chưa hỗ trợ** target xác suất: không âm thầm lấy argmax nhãn mềm hay ép thành long rồi cho rằng đang huấn luyện với soft labels.

## 9. Segmentation đa nhãn và vị trí thiếu nhãn

Với multilabel segmentation, mỗi kênh là một sự kiện có/không, nên sigmoid/BCE tính độc lập theo **vị trí và nhãn**; không softmax giữa các kênh. Target là float `[B,C,H,W]`. Quan trọng là phân biệt **nhãn âm đã được xác nhận** với **chưa có thông tin gán nhãn**.

```python
import torch
import torch.nn.functional as F


def multilabel_bce_dice_loss(
    logits: torch.Tensor,
    target: torch.Tensor,
    known: torch.Tensor | None = None,
    eps: float = 1e-6,
) -> torch.Tensor:
    """
    logits, target, known: [B,C,H,W].
    known=True ở vị trí có nhãn tin cậy.
    """
    if logits.ndim != 4 or logits.shape != target.shape:
        raise ValueError("Multilabel yêu cầu logits/target [B,C,H,W]")
    if known is None:
        known = torch.ones_like(target, dtype=torch.bool)
    if known.shape != target.shape or not bool(known.any()):
        raise ValueError("known không hợp lệ hoặc không có nhãn")

    target = target.to(dtype=logits.dtype)
    mask = known.to(dtype=logits.dtype)
    per_pixel = F.binary_cross_entropy_with_logits(
        logits, target, reduction="none"
    )
    bce = (per_pixel * mask).sum() / mask.sum()

    probs = torch.sigmoid(logits) * mask
    label = target * mask
    intersection = (probs * label).sum(dim=(2, 3))
    denominator = probs.sum(dim=(2, 3)) + label.sum(dim=(2, 3))
    dice = (2 * intersection + eps) / (denominator + eps)  # [B,C]

    observed_pairs = known.any(dim=(2, 3))
    dice_loss = 1 - dice[observed_pairs].mean()
    return bce + dice_loss


torch.manual_seed(17)
logits = torch.randn(2, 3, 4, 4, requires_grad=True)
target = torch.randint(0, 2, (2, 3, 4, 4)).float()
known = torch.ones_like(target, dtype=torch.bool)
known[0, 2, :, :] = False  # nhãn thứ ba chưa được gán trên ảnh đầu
target[0, 2, :, :] = 0.0    # giá trị đệm, không phải nhãn âm

loss = multilabel_bce_dice_loss(logits, target, known)
loss.backward()
assert torch.isfinite(logits.grad).all()
```

Khi nhãn foreground **được xác minh không có mặt**, target toàn 0 là hợp lệ và Dice có thể phạt false positive. Khi nhãn **chưa biết**, mask loại vị trí đó khỏi cả BCE lẫn Dice. Kỹ thuật masking không tự xử lý hết *bias* nếu cơ chế thiếu nhãn có tính hệ thống; cần xem xét thêm quy trình lấy mẫu và đánh giá.

## 10. Mất cân bằng lớp, vùng nhỏ và đường biên

Trong segmentation, foreground có thể chiếm dưới 1% pixel, chẳng hạn tổn thương nhỏ, khuyết tật bề mặt hoặc vật thể ở xa. Một mô hình dự đoán toàn background có thể đạt **pixel accuracy** rất cao mà thất bại hoàn toàn khi phát hiện đối tượng.

| Vấn đề | Biện pháp nên thử | Điều cần đánh giá |
| --- | --- | --- |
| Background áp đảo | CE/BCE có trọng số; Dice/IoU; lấy patch có foreground | Không được tăng recall bằng cách làm false positive tăng mất kiểm soát. |
| Lớp foreground hiếm | `weight` trong `CrossEntropyLoss`; per-class Dice; sampling | Tính thống kê từ **train**, không dùng tập test để quyết định trọng số. |
| Positive hiếm trong binary/multilabel | `pos_weight` của `BCEWithLogitsLoss` | Hệ số tăng **thành phần positive**; không giống nhân toàn bộ BCE của một lớp. |
| Vật thể rất nhỏ | Per-image Dice; đánh giá theo lesion/object | Global Dice có thể bị vật thể lớn chi phối. |
| Biên khó phân định | Boundary-aware loss và metric đường biên khi phù hợp | Overlap Dice/IoU không trực tiếp bảo đảm biên chính xác. |
| Nhiều mask foreground rỗng | BCE/CE đi kèm overlap và quy ước empty-mask | Báo cáo false positive trên ảnh rỗng, tránh điểm số tăng giả tạo. |
| Nhãn nhiễu hoặc bất đồng | Kiểm tra nhãn, cập nhật hướng dẫn và vùng ignore | Không loss nào tự sửa được ground truth mâu thuẫn. |

Ví dụ dùng trọng số:

```python
import torch
from torch import nn

# Multiclass: 3 lớp, lớp 0 là nền.
# Những trọng số này chỉ minh họa, cần chọn từ dữ liệu TRAIN.
class_weights = torch.tensor([0.3, 1.0, 3.0])
ce = nn.CrossEntropyLoss(weight=class_weights, ignore_index=255)

# Binary: tăng trọng số cho pixel foreground dương.
bce = nn.BCEWithLogitsLoss(pos_weight=torch.tensor([4.0]))
```

Một heuristic cho binary/multilabel là đặt $w_k^{(+)}=N_{\mathrm{neg},k}/N_{\mathrm{pos},k}$ từ nhãn train, nhưng công thức không xác định nếu **không có mẫu dương**. Cần xử lý riêng trường hợp thiếu class, tránh trọng số vô hạn hoặc quá lớn. Khi đổi loss weighting, xác suất của mô hình và ngưỡng quyết định tối ưu cũng có thể thay đổi, nên phải chọn ngưỡng lại trên validation.

### Smoothing và độ chính xác số

Hằng số $\varepsilon$ không phải một chi tiết hoàn toàn vô hại:

- Quá nhỏ so với giới hạn số học có thể không bảo vệ được mẫu số gần 0 trong mọi chế độ tính.
- Quá lớn so với diện tích foreground của patch nhỏ có thể **làm đổi giá trị và gradient** của Dice/IoU đáng kể.
- Smoothing ở tử và mẫu phải được công bố cùng cách giảm chiều, không tự suy từ tên gọi “Dice”.
- Với mixed precision (FP16/BF16), có thể cân nhắc cộng tích overlap ở **float32** và kiểm tra NaN/Inf, gradient, vì các phép cộng trên rất nhiều pixel cần độ chính xác.

## 11. Tiền xử lý ground truth và leakage

Một loss được cài đúng vẫn có thể huấn luyện mô hình sai nếu pipeline tạo nhãn không đúng. Các bước kiểm tra quan trọng:

1. **Resize mask dạng index bằng nearest-neighbor.** Mask lớp `0,1,2` không được nội suy tuyến tính rồi tạo lớp “1.4”. Ảnh RGB có thể dùng phép nội suy khác; mask phân loại cần bảo toàn ID lớp. Soft mask có mục đích riêng có thể áp dụng nội suy theo thiết kế.
2. **Biến đổi hình học đồng bộ:** crop, rotate, flip trên ảnh và mask phải giữ cùng tọa độ; ignore sentinel phải được bảo toàn nếu dùng.
3. **Chuyển nhãn về đúng miền:** mask ảnh có mã `0` và `255` đôi khi biểu diễn binary; phải chuyển foreground thành **1.0** nếu dùng BCE/soft Dice, không đưa trực tiếp giá trị 255.
4. **Không trộn nhãn âm với vùng không biết:** ngoài lớp background còn có thể có vùng bị che khuất hoặc chưa gán nhãn. Dùng valid mask/ignore index khi thực sự cần.
5. **Không để patch gần trùng rơi vào hai split:** chia theo ảnh gốc/đối tượng/ca ghi trước khi tạo crop hoặc augmentation; fit preprocessing chỉ trên train.
6. **Kiểm tra tương quan theo thời gian/nguồn:** video frame gần nhau, slice 3D cùng bệnh nhân hoặc ảnh cùng thiết bị có thể làm test dễ hơn dự kiến nếu chia ngẫu nhiên theo frame/slice.
7. **Ghi phiên bản nhãn:** thay đổi mask, vùng ignore hoặc ontology ảnh hưởng loss và metric; phải phiên bản hóa để so sánh thực nghiệm công bằng.

## 12. Tính metric hard Dice/IoU để đánh giá

**Trong train:** dùng soft probabilities và loss khả vi. **Trong eval:** với binary/multilabel, cần chỉ rõ ngưỡng; với multiclass, thường dùng argmax theo chiều lớp. Sau khi thành mask cứng, đếm TP/FP/FN và áp đúng quy ước mask rỗng.

Ví dụ metric binary **bỏ qua những ảnh mà cả prediction lẫn ground truth đều rỗng**, thay vì chấm điểm 1 cho chúng:

```python
import torch


@torch.no_grad()
def binary_hard_overlap(
    logits: torch.Tensor,
    target: torch.Tensor,
    threshold: float = 0.5,
    valid: torch.Tensor | None = None,
):
    """Trả về mean Dice/IoU của ảnh có union foreground > 0."""
    if logits.shape != target.shape or logits.ndim != 4:
        raise ValueError("Đầu vào phải có cùng shape [B,1,H,W]")
    if valid is None:
        valid = torch.ones_like(target, dtype=torch.bool)
    if valid.shape != target.shape:
        raise ValueError("valid mask khác shape")

    predicted = (torch.sigmoid(logits) >= threshold) & valid
    truth = (target >= 0.5) & valid
    dims = (1, 2, 3)
    tp = (predicted & truth).sum(dim=dims).float()
    fp = (predicted & ~truth & valid).sum(dim=dims).float()
    fn = (~predicted & truth & valid).sum(dim=dims).float()

    union = tp + fp + fn
    defined = union > 0
    if not bool(defined.any()):
        return None, None  # không có ảnh đủ điều kiện theo quy ước

    dice = 2 * tp[defined] / (2 * tp[defined] + fp[defined] + fn[defined])
    iou = tp[defined] / union[defined]
    return dice.mean().item(), iou.mean().item()


truth = torch.tensor([[[[1., 1., 0., 0.]]]])
pred_mask = torch.tensor([[[[1., 0., 1., 0.]]]])
# Logits +10 cho nhãn dự đoán 1, -10 cho dự đoán 0.
logits = torch.where(
    pred_mask.bool(),
    torch.tensor(10.0),
    torch.tensor(-10.0),
)
print(binary_hard_overlap(logits, truth))
# (0.5, 0.3333333432674408) xấp xỉ (0.5, 1/3)
```

Trong thực tế, muốn đánh giá **global/micro overlap**, phải **cộng TP,FP,FN toàn bộ các ảnh trước khi chia**. Hàm trên lấy **trung bình metric theo ảnh**; với những ảnh có diện tích khác nhau, hai kiểu tính có thể cho kết quả rất khác. Nếu benchmark yêu cầu tính cả ảnh rỗng hoặc loại background theo quy ước khác, cần sửa phần đánh giá tương ứng.

### Tính metric trong multiclass

Cho dự đoán hard $\hat y_i=\arg\max_c z_{i,c}$, với mỗi lớp $c$:

$$
TP_c=\sum_{i\in\mathcal V}\mathbf 1[\hat y_i=c\ \land\ y_i=c],
$$

$$
FP_c=\sum_{i\in\mathcal V}\mathbf 1[\hat y_i=c\ \land\ y_i\ne c],
\qquad
FN_c=\sum_{i\in\mathcal V}\mathbf 1[\hat y_i\ne c\ \land\ y_i=c],
$$

với $\mathcal V$ là tập pixel **không bị ignore**. Từ đó tính Dice/IoU cho từng lớp rồi lấy macro, frequency-weighted hoặc micro theo yêu cầu. Công bố việc có tính **background** hay không và cách xử lý lớp không hiện diện ở test.

### Các metric bổ sung ngoài overlap

| Metric | Khi hữu ích | Cần lưu ý |
| --- | --- | --- |
| Pixel accuracy | Kiểm tra tổng thể khi các lớp tương đối cân bằng | Có thể rất cao chỉ nhờ dự đoán background. |
| Dice / F1 foreground | Nhấn mạnh độ chồng lấp vùng foreground | Nhạy với quy ước average và mask rỗng. |
| IoU / mean IoU | Benchmark semantic segmentation thường dùng | Cần báo theo lớp, quy tắc background và ignore. |
| Precision / recall | Khi FP và FN có chi phí khác nhau | Phải đặt ngưỡng trên validation cho binary/multilabel. |
| Boundary F1 / khoảng cách bề mặt | Khi đường biên của vật thể quan trọng | Phụ thuộc độ phân giải và dung sai/đơn vị đo. |
| Object/lesion recall | Khi cần phát hiện từng vật thể nhỏ | Phải định nghĩa cách ghép đối tượng và ngưỡng TP. |
| Calibration / Brier / log loss | Khi xác suất theo pixel được dùng để quyết định | Overlap tốt không đồng nghĩa xác suất được hiệu chuẩn. |

## 13. Thiết kế thí nghiệm so sánh loss

Để biết CE, Dice, IoU hay loss kết hợp tốt hơn, cần một **ablation** được kiểm soát:

1. **Cố định bài toán và nhãn:** binary/multiclass/multilabel, danh sách lớp, quy tắc empty-mask, ignore và loại pixel hợp lệ.
2. **Cố định dataset và split:** ưu tiên chia theo bệnh nhân, phiên ghi, ảnh nguồn, thiết bị hoặc thời gian khi có tương quan; không tinh chỉnh trên test.
3. **Dùng cùng backbone/decoder:** ví dụ cùng U-Net/CNN segmentation head, cùng output logits, kích thước patch và augmentations.
4. **So sánh ít nhất ba baseline:** CE/BCE; soft Dice/soft IoU; CE/BCE + overlap. Ghi rõ **weights, epsilon, reduction, background**.
5. **Giữ ngân sách tối ưu:** optimizer, batch size, số bước, scheduler và seed; nếu tune riêng mỗi loss, cho ngân sách tuning tương đương.
6. **Đo cả trong train và validation:** training loss, hard Dice/IoU, precision/recall, FP ở ảnh rỗng, hiệu quả trên vùng nhỏ và độ ổn định gradient.
7. **Chạy nhiều seed:** so sánh trung bình, độ phân tán; một lần chạy tốt hơn không đủ để kết luận chung.
8. **Ghi tài nguyên:** thời gian bước train, bộ nhớ, convergence theo số bước/thời gian, độ ổn định mixed precision nếu có.
9. **Chốt ngưỡng trước test:** với binary/multilabel, chọn ngưỡng và hậu xử lý trên validation, sau đó đánh giá test một lần theo thiết kế.

Ví dụ bảng theo dõi (ô kết quả để điền **sau khi thực nghiệm**, không phải điểm số đã đo):

| Cấu hình | Weight/epsilon | Valid Dice | Valid IoU | Recall foreground | FP ảnh rỗng | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- |
| BCE/CE only | Loss mặc định, cùng reduction | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Baseline theo pixel |
| Dice only | `eps=1e-6`, per-image macro | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Nhấn mạnh overlap |
| IoU only | `eps=1e-6`, per-image macro | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Jaccard surrogate |
| CE + Dice | Hệ số 1:1, per-image Dice | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Kết hợp pixel và vùng |
| CE + IoU | Hệ số 1:1, per-image IoU | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Kết hợp pixel và vùng |

Khi phát hiện cải thiện, hãy kiểm tra xem nó đến từ **hàm loss**, **cách gán trọng số lớp**, **cách chọn patch**, **ngưỡng suy luận**, hay **cách tính metric**. Nếu thay đồng thời nhiều thành phần, không thể quy kết cải thiện chỉ cho Dice hoặc IoU.

## 14. Các lỗi thường gặp khi cài đặt loss segmentation

1. **Áp sigmoid/softmax hai lần:** truyền xác suất vào `BCEWithLogitsLoss` hoặc `CrossEntropyLoss` thay vì raw logits.
2. **Tính Dice trực tiếp trên argmax trong training:** argmax/threshold tạo quyết định rời rạc, không cung cấp gradient phù hợp cho overlap loss thông thường.
3. **Nhầm multiclass với multilabel:** dùng softmax cho nhãn có thể cùng đúng tại một pixel, hoặc dùng BCE độc lập khi mỗi pixel phải chọn đúng một lớp.
4. **Giảm chiều sai:** tính trên chiều batch/lớp không chủ ý; trộn per-image Dice với global Dice mà không ghi rõ.
5. **Bỏ background ở một loss nhưng tính nó trong metric mà không ghi chú:** so sánh các giá trị không cùng định nghĩa.
6. **Quên ignore trong Dice:** CE loại pixel `255` nhưng Dice lại dùng chúng qua one-hot hoặc dùng target 255 làm foreground.
7. **Một batch toàn pixel bị ignore:** bỏ qua việc kiểm tra có pixel hợp lệ làm loss bị NaN hoặc vô nghĩa.
8. **Không xác định quy ước ảnh rỗng:** chấm 1 cho ảnh không có foreground có thể thổi phồng overlap trung bình khi nhiều ảnh trống.
9. **Nhầm thiếu nhãn với negative:** đưa toàn bộ vị trí chưa gán thành 0 ở multilabel, khiến mô hình bị phạt vì dự đoán nhãn có thật.
10. **Nội suy nhãn chỉ số bằng bilinear:** tạo ID lớp không hợp lệ hoặc ranh giới giả.
11. **Lấy trọng số từ toàn bộ dataset:** đưa thông tin validation/test vào cấu hình train; nên tính từ train.
12. **Chỉ tối ưu Dice mà không theo dõi FP/FN, calibration:** mô hình có thể phù hợp overlap nhưng chưa phù hợp quyết định nghiệp vụ.
13. **Cho rằng loss gần 0 đồng nghĩa metric test tốt:** train loss thấp không bảo đảm tổng quát hóa, đặc biệt khi split bị rò rỉ.

## 15. Bài tập tự luyện

### Bài A — Tính Dice và IoU từ TP, FP, FN

Một mô hình segment tổn thương trên một ảnh có $TP=6$, $FP=3$, $FN=2$. Tính Dice, IoU và kiểm tra quan hệ $\operatorname{Dice}=2\operatorname{IoU}/(1+\operatorname{IoU})$. Nếu chỉ dự đoán background cho ảnh này, điểm foreground Dice và IoU bằng bao nhiêu?

### Bài B — Chọn loss và tensor shape

Một mô hình dự đoán nhãn cho từng pixel thuộc đúng một trong **4 lớp**: nền, cây, đường, xe. Batch có 8 ảnh, mỗi ảnh $128\times128$ pixel. Hãy nêu shape logits, shape/dtype target, loss theo pixel và cách tạo xác suất cho soft Dice. Nếu một số pixel có nhãn `255` nghĩa là chưa gán, cần xử lý ra sao?

### Bài C — Xác suất mềm và hard metric

Hai pixel có xác suất foreground $p=[0.8,0.2]$ và ground truth $y=[1,0]$. Bỏ qua smoothing:

1. Tính soft Dice, soft IoU và BCE trung bình.
2. Áp ngưỡng 0.5, tính hard Dice và hard IoU.
3. Giải thích vì sao soft loss khác hard metric dù hard prediction đúng hoàn toàn.

### Bài D — Quy ước mask rỗng

Một tập validation có 95 ảnh **không chứa foreground** và 5 ảnh có tổn thương nhỏ. Mô hình dự đoán mọi pixel là background. Nếu quy ước gán Dice bằng 1 cho hai mask rỗng, báo cáo trung bình Dice sẽ là bao nhiêu? Vì sao báo cáo đó có thể gây hiểu lầm?

### Bài E — Chọn per-image hay global Dice

Hai ảnh cùng kích thước: ảnh A có foreground 10 pixel, ảnh B có foreground 1.000 pixel. Nhóm muốn mỗi ảnh có trọng số ngang nhau trong thành phần overlap loss. Nên tính Dice theo mỗi ảnh rồi lấy trung bình, hay cộng $I,P,Y$ của cả batch trước khi chia? Điều gì xảy ra nếu dùng cách còn lại?

### Bài F — Đọc và sửa lỗi mã

Một người viết code multiclass segmentation như sau:

```python
# logits [B, 3, H, W], target [B, H, W] long, có pixel 255.
probabilities = logits.softmax(dim=0)
ce = torch.nn.CrossEntropyLoss()(probabilities, target)
one_hot = torch.nn.functional.one_hot(target, num_classes=3)
```

Hãy nêu ít nhất **ba lỗi** và đề xuất cách sửa để dùng CE + soft Dice.

### Bài G — Thiết kế ablation

Một nhóm thấy CE + Dice cho IoU validation tốt hơn CE đơn thuần sau một lần train. Tuy nhiên, CE + Dice dùng learning rate khác, nhiều patch chứa foreground hơn và ngưỡng suy luận thấp hơn. Có thể kết luận do Dice cải thiện không? Bạn sẽ chỉnh lại phép so sánh như thế nào?

### Đáp án tự đối chiếu

**A.** Dice $=2\times6/(2\times6+3+2)=12/17\approx0.7059$. IoU $=6/(6+3+2)=6/11\approx0.5455$. Từ IoU: $2(6/11)/(1+6/11)=12/17$, đúng. Dự đoán toàn background khi có foreground thật cho $TP=0$, $FN>0$, nên Dice và IoU đều bằng 0.

**B.** Logits `[8,4,128,128]`, target `[8,128,128]` long với lớp `0..3` và có thể có `255` sentinel. Dùng `CrossEntropyLoss(ignore_index=255)` trên logits **thô**; soft Dice dùng `softmax(logits, dim=1)` và target chuyển one-hot theo chiều lớp. Phải thay tạm 255 thành một ID hợp lệ trước `one_hot`, rồi mask các pixel 255 ra khỏi **cả** hai vế Dice và CE.

**C.** $I=0.8$, $P=0.8+0.2=1$, $Y=1$. Soft Dice $=2(0.8)/(1+1)=0.8$; soft IoU $=0.8/(1+1-0.8)=2/3\approx0.6667$. BCE $=\big(-\ln0.8-\ln(1-0.2)\big)/2=-\ln0.8\approx0.2231$. Sau ngưỡng 0.5, prediction $[1,0]$ đúng toàn bộ, nên hard Dice=hard IoU=1. Soft loss phân biệt mức tự tin trong khi hard metric dùng nhãn rời rạc.

**D.** Theo quy ước chấm 1 cho cặp mask đều rỗng, 95 ảnh rỗng đạt 1, 5 ảnh có foreground nhưng dự đoán rỗng đạt 0; trung bình $95/100=0.95$. Điểm 0.95 che khuất **recall foreground bằng 0** trên các ảnh có tổn thương. Cần báo Dice riêng trên ảnh có foreground, recall/FP và số lượng ảnh rỗng theo quy ước benchmark.

**E.** Chọn **per-image Dice** rồi trung bình để mỗi ảnh đóng góp một giá trị overlap. Global/batch Dice cộng $I,P,Y$ trước khi chia sẽ thường bị vùng foreground lớn chi phối. Tuy nhiên, per-image Dice với ảnh rỗng cần quy ước riêng để tránh trung bình bị thiên lệch.

**F.** (1) `softmax(dim=0)` chuẩn hóa qua **batch**, sai; phải dùng `dim=1` theo chiều lớp. (2) `CrossEntropyLoss` phải nhận **raw logits**, không nhận `probabilities` đã qua softmax. (3) CE chưa có `ignore_index=255`. (4) `one_hot(target, num_classes=3)` lỗi vì 255 ngoài miền lớp; cần thay sentinel tạm, tạo one-hot, permute sang `[B,3,H,W]` và dùng valid mask để loại pixel ignore. (5) Cần giảm soft Dice theo ảnh/lớp có quy tắc rõ ràng.

**G.** Chưa thể kết luận do thay cùng lúc loss, learning rate, dữ liệu patch và ngưỡng. Cần cùng dataset/split, sampling, backbone, optimizer, ngân sách train, ngưỡng được chọn bằng cùng quy trình validation; chỉ đổi loss trong thí nghiệm kiểm soát. Chạy nhiều seed, báo Dice/IoU theo vùng và thời gian/chi phí, sau đó mới đánh giá ảnh hưởng độc lập của Dice.

## 16. Checklist trước khi huấn luyện segmentation

- [ ] Đã xác định binary, multiclass hay multilabel **tại mỗi pixel**; số kênh logit tương ứng.
- [ ] Target có đúng shape, dtype, miền giá trị và quy ước background/ignore.
- [ ] Dùng BCE/CE **trực tiếp từ logits**; chỉ dùng sigmoid/softmax trên nhánh overlap loss hoặc khi suy luận.
- [ ] Soft Dice/soft IoU dùng xác suất **không qua argmax/threshold** để gradient truyền được.
- [ ] Đã ghi rõ $\varepsilon$, cách giảm chiều per-image/per-class/global và có/không có background.
- [ ] Có quy ước rõ với mask foreground rỗng, lớp vắng mặt và các pixel chưa gán nhãn.
- [ ] Đã kiểm tra số pixel hợp lệ; không để batch toàn pixel ignore sinh loss vô nghĩa.
- [ ] Đã kiểm soát cân bằng lớp, vùng nhỏ, nhãn nhiễu và độ chính xác đường biên nếu cần.
- [ ] Resize/augmentation giữ nguyên ID lớp và căn chỉnh mask với ảnh gốc.
- [ ] Chia train/validation/test tránh leakage theo ảnh gốc, bệnh nhân, thiết bị hoặc thời gian.
- [ ] Ngưỡng và hậu xử lý được chọn trên validation, không điều chỉnh bằng test cuối.
- [ ] Đã theo dõi cả Dice/IoU, precision/recall, FP trên ảnh rỗng và các lát cắt lớp hiếm.
- [ ] Lưu cấu hình loss, trọng số, seed, optimizer và kết quả nhiều lần chạy để so sánh thực nghiệm.

**Kết luận:** Cross-entropy/BCE giúp học phân loại ở từng pixel; Dice và IoU nhấn mạnh độ chồng lấp của vùng được dự đoán. Soft Dice/soft IoU cung cấp surrogate khả vi để tối ưu overlap nhưng đòi hỏi chọn cẩn thận cách gộp lớp, ảnh, smoothing và xử lý mask rỗng. Trong **AI_DEEP_LEARNING**, một thiết kế loss đáng tin cậy phải nhất quán với cấu trúc nhãn, pipeline dữ liệu và quy tắc đánh giá, đồng thời được kiểm chứng bằng thí nghiệm kiểm soát trên ảnh hoặc các tác vụ phân đoạn tương ứng của âm thanh, văn bản, chuỗi thời gian và đồ thị.


