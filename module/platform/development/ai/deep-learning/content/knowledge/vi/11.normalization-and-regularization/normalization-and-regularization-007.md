# Mixup, CutMix và các giả định khi phối hợp nhãn

Trong module **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, sau đó so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm. **Mixup** và **CutMix** là hai kỹ thuật tăng cường dữ liệu (data augmentation) thường được sử dụng như những dạng **điều chuẩn (regularization)**: thay vì chỉ huấn luyện trên từng cặp đầu vào–nhãn có sẵn, ta tạo mẫu mới bằng cách phối hợp các mẫu train và xây dựng một target tương ứng.

Điểm khó nhất không nằm ở phép nhân tensor hay việc cắt–dán ảnh. Câu hỏi quyết định chất lượng phương pháp là: **Khi hai đầu vào được phối hợp, tại sao nhãn mới nên là tổ hợp tuyến tính của hai nhãn cũ?** Giả định này tương đối hữu ích cho một số nhiệm vụ phân loại ảnh, nhưng có thể không hợp lý với vùng đối tượng nhỏ, câu văn, tín hiệu âm thanh có nhiều nguồn, chuỗi thời gian cần bảo toàn sự kiện hoặc dữ liệu đồ thị có cấu trúc. Bài học tập trung vào **toán học của phép phối hợp, điều kiện hợp lệ của nhãn, cách cài đặt an toàn và thiết kế thí nghiệm để kiểm chứng**, thay vì xem Mixup/CutMix như thủ thuật bắt buộc phải bật.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tăng cường dữ liệu, chuẩn hóa đầu vào và điều chuẩn; giải thích vì sao Mixup/CutMix tác động tới quá trình học.
2. Viết công thức Mixup với hệ số `\lambda\sim\operatorname{Beta}(\alpha,\alpha)` và target mềm (soft target).
3. Mô tả CutMix bằng mặt nạ không gian và **tính lại hệ số trộn nhãn từ diện tích vùng dán thực tế**.
4. Giải thích giả định nhãn có thể nội suy và các trường hợp giả định ấy không đúng với ý nghĩa thực của bài toán.
5. Dùng logits và hàm loss phù hợp cho phân loại đa lớp, nhị phân, đa nhãn, phân đoạn ảnh và hồi quy khi trộn mẫu.
6. Cài đặt Mixup/CutMix ở mức mini-batch bằng PyTorch, kiểm tra shape, dtype, device, vùng cắt và target.
7. Thiết kế thí nghiệm đối chiếu baseline–Mixup–CutMix mà không làm thay đổi validation/test và không chọn phương án dựa vào test.
8. Chẩn đoán tình trạng underfitting, loss khó diễn giải, calibration lệch, nhiễu nhãn và sai khác do độ lớn vùng chứa thông tin.
9. Lựa chọn hoặc loại bỏ kỹ thuật phối hợp dựa vào mục tiêu học biểu diễn và metric thực tế của từng loại dữ liệu.

## 2. Mixup và CutMix nằm ở đâu trong pipeline?

Một pipeline huấn luyện giám sát thông thường có dạng:

```mermaid
flowchart LR
    D["Train Dataset"] --> L["DataLoader: batch"]
    L --> A["Augmentation: Mixup hoặc CutMix"]
    A --> M["Mô hình: logits"]
    M --> E["Loss với nhãn đã phối hợp"]
    E --> B["Backward"]
    B --> O["Optimizer step"]
    V["Validation/Test gốc"] --> Q["Mô hình ở chế độ eval"]
```

Các khái niệm dễ bị nhầm:

| Khái niệm | Thay đổi trực tiếp | Ví dụ | Có tạo target phối hợp không? |
|---|---|---|---|
| Chuẩn hóa dữ liệu | Thang đo/phân phối đại lượng đầu vào | `(x-\mu)/\sigma`, chuẩn hóa ảnh | Không bắt buộc |
| Augmentation thông thường | Biểu diễn đầu vào nhưng giữ ý nghĩa nhãn | Crop, flip, thay đổi độ sáng hợp lệ | Thường không |
| Mixup | Tổ hợp số học hai đầu vào | `\tilde x=\lambda x_i+(1-\lambda)x_j` | Có |
| CutMix | Ghép hai nguồn theo vùng không gian | Dán một ô từ ảnh B lên ảnh A | Thường có, theo diện tích |
| Điều chuẩn tham số | Phạt tham số hoặc sửa đường cập nhật | Weight decay | Không |
| Dropout | Ngẫu nhiên hóa phép tính trong mạng lúc train | Bỏ một phần activation | Không |

Mixup/CutMix thuộc nhóm **data augmentation** nhưng cũng có thể làm mô hình bớt ghi nhớ ví dụ train và học ánh xạ mềm hơn trong một số vùng của không gian dữ liệu. Đó là lý do chúng thường được mô tả là **regularization dựa trên dữ liệu**.

Không nên hiểu chữ “regularization” ở đây là luôn giảm norm trọng số như L2. Hai kỹ thuật tạo ra **các quan sát và target huấn luyện bổ sung theo một giả định**, nên có thể thay đổi ranh giới quyết định, độ chắc chắn, phân bố gradient và chất lượng tổng quát hóa.

### 2.1. Khi nào tạo augmentation?

Theo quy tắc thông thường:

- Chia **train/validation/test trước**; chỉ tạo Mixup/CutMix trong vòng train hoặc từ dữ liệu train.
- Không lưu sẵn bản Mixup/CutMix rồi chia ngẫu nhiên các bản tạo ra, vì hai tập có thể dùng cùng ảnh gốc và gây **rò rỉ dữ liệu**.
- Validation/test dùng transform đánh giá đã định nghĩa (ví dụ resize và normalize), **không dùng Mixup/CutMix ngẫu nhiên** để thay đổi target chuẩn khi đo accuracy/F1.
- Nếu dữ liệu có người, thiết bị, phiên âm thanh, thời gian hoặc thực thể đồ thị dùng chung, phải **chia theo nhóm hoặc thời gian** trước khi lấy cặp phối hợp.

## 3. Mixup: công thức và ý nghĩa nhãn mềm

### 3.1. Định nghĩa

Cho hai mẫu train `(x_i,y_i)` và `(x_j,y_j)`. Với `0\le\lambda\le1`:

\[
\boxed{\tilde x=\lambda x_i+(1-\lambda)x_j},
\]

\[
\boxed{\tilde y=\lambda y_i+(1-\lambda)y_j}.
\]

Đầu vào `x_i,x_j` phải có shape tương thích và cùng ý nghĩa các trục. Nếu là ảnh đã resize, thường cùng shape `(C,H,W)`; nếu là embedding, phải bảo đảm chúng biểu diễn cùng không gian; nếu là chuỗi thời gian, nội suy hai tensor chỉ có ý nghĩa khi các thời điểm và kênh được căn chỉnh theo cùng cách.

Với **phân loại đa lớp một nhãn**, `y_i,y_j` trong công thức là **vector one-hot hoặc phân phối nhãn**, không phải số nguyên ID lớp. Nếu `y_i=0` và `y_j=2`, việc tính `0.3\cdot0+0.7\cdot2=1.4` **không** tạo ra nhãn lớp hợp lệ.

Ví dụ có ba lớp A, B, C:

\[
y_A=(1,0,0),\qquad y_C=(0,0,1).
\]

Với `\lambda=0.3`:

\[
\tilde y=0.3y_A+0.7y_C=(0.3,0,0.7).
\]

Target mới gán 30% khối lượng nhãn cho A, 70% cho C. Đây là **mục tiêu học do augmentation quy định**, không phải chứng minh rằng bất kỳ quan sát trộn nào cũng có xác suất A đúng bằng 30%.

### 3.2. Lấy `\lambda` từ phân phối Beta

Mixup thường chọn:

\[
\lambda\sim\operatorname{Beta}(\alpha,\alpha),\quad \alpha>0,
\]

với hàm mật độ:

\[
f(\lambda)=
\frac{\Gamma(2\alpha)}{\Gamma(\alpha)^2}
\lambda^{\alpha-1}(1-\lambda)^{\alpha-1},
\qquad 0<\lambda<1.
\]

Phân phối đối xứng có:

\[
\mathbb E[\lambda]=\frac12,\qquad
\mathrm{Var}(\lambda)=\frac{1}{4(2\alpha+1)}.
\]

| `\alpha` | Hành vi điển hình của `\lambda` | Hệ quả thường gặp |
|---|---|---|
| `\alpha` nhỏ hơn 1 | Khối lượng tập trung gần 0 và 1 | Phần lớn mẫu trộn gần giống một đầu vào gốc |
| `\alpha=1` | Phân phối đều trên `(0,1)` | Mọi tỷ lệ có mật độ bằng nhau |
| `\alpha>1` | Tập trung gần `0.5` | Nhiều mẫu kết hợp hai nguồn với tỷ lệ gần ngang nhau |

Không suy luận rằng `\alpha` lớn luôn tốt hơn. Nếu làm mờ đặc trưng quá mạnh, mô hình có thể underfit hoặc bỏ qua dấu hiệu hiếm. Nếu `\alpha` rất nhỏ, tác động augmentation có thể ít đáng kể. Trong thực hành, xem `\alpha` là **hyperparameter chọn bằng validation**.

Khi muốn baseline **không mix**, hãy thực hiện một nhánh riêng chứ không gọi `Beta(0,0)`: phân phối Beta với tham số 0 không hợp lệ. Trong mã, ta có thể quy ước `alpha<=0` là tắt augmentation.

### 3.3. Tại sao người ta kỳ vọng Mixup giúp tổng quát hóa?

Trên các mẫu gốc, cross-entropy khuyến khích mô hình dự đoán rất chắc chắn lớp thật nếu điều đó giảm loss. Mixup cung cấp thêm mục tiêu ở các điểm nằm **giữa những mẫu train**:

\[
f_\theta\bigl(\lambda x_i+(1-\lambda)x_j\bigr)
\longrightarrow \lambda y_i+(1-\lambda)y_j.
\]

Điều này có thể khuyến khích mạng biểu diễn **thay đổi mềm hơn** dọc các đoạn nối trong không gian đầu vào hoặc biểu diễn; đây là một hình thức **vicinal risk minimization**: tối ưu loss trên những mẫu lân cận được tạo theo quy tắc thay vì chỉ trên các điểm train gốc.

Tuy nhiên, phép nội suy pixel không đồng nghĩa với nội suy **ý nghĩa ngữ nghĩa**. Ảnh con mèo trộn tuyến tính với ảnh một chiếc xe tạo hình ảnh “bóng mờ”, không nhất thiết đại diện một đối tượng thực có nhãn “30% mèo, 70% xe”. Lợi ích của Mixup là **giả thuyết điều chuẩn cần được kiểm chứng**, không phải sự thật về phân phối dữ liệu.

## 4. Loss đúng cho Mixup: target mềm và gradient

### 4.1. Cross-entropy với phân phối target

Cho logits `z\in\mathbb R^C`, `p=\operatorname{softmax}(z)` và target mềm `q\in[0,1]^C` thỏa `\sum_cq_c=1`:

\[
H(q,p)=-\sum_{c=1}^{C}q_c\log p_c.
\]

Với `q=\lambda e_{y_i}+(1-\lambda)e_{y_j}`, tính tuyến tính theo target cho:

\[
\boxed{
H(q,p)
=\lambda[-\log p_{y_i}]
 +(1-\lambda)[-\log p_{y_j}].
}
\]

Do đó có **hai cách tương đương về mặt toán học** trong trường hợp CE **không trọng số** và cùng reduction:

1. Tạo target phân phối `q` rồi dùng soft-target cross-entropy.
2. Không cần tạo one-hot: tính `\lambda\,\mathrm{CE}(z,y_i)+(1-\lambda)\,\mathrm{CE}(z,y_j)`.

Cách thứ hai rất tiện khi nhãn là `torch.long` dạng class indices. PyTorch:

```python
import torch
import torch.nn.functional as F

def mixup_cross_entropy(logits, label_a, label_b, lam):
    # logits: (B,C), label_a/label_b: (B,) kiểu long
    return (
        lam * F.cross_entropy(logits, label_a)
        + (1.0 - lam) * F.cross_entropy(logits, label_b)
    )
```

Ở đây `lam` là một scalar chung cho batch, `F.cross_entropy` dùng `reduction="mean"` không trọng số; với Mixup mỗi mẫu có `\lambda_i` riêng, cần tính **per-sample CE** qua `reduction="none"` rồi tổng hợp.

**Lưu ý về class weighting:** Khi `CrossEntropyLoss` có `weight` và target class-index, PyTorch có quy tắc chuẩn hóa theo tổng trọng số target của batch. Vì vậy tổ hợp **hai giá trị loss đã lấy trung bình với mẫu số khác nhau** không mặc nhiên đúng bằng CE với target mềm được phối hợp. Nếu có weighting, cần định nghĩa objective ở mức **từng mẫu** và tự đặt quy tắc chuẩn hóa nhất quán.

### 4.2. Gradient qua logits

Với một mẫu:

\[
\nabla_z H(q,\operatorname{softmax}(z))=p-q.
\]

Với `B` mẫu và mean reduction không trọng số:

\[
\nabla_ZL=\frac{P-Q}{B}.
\]

Điểm khác biệt so với one-hot là `Q` mang các giá trị mềm. Ví dụ `q=(0.7,0.3)`, mô hình dự đoán `p=(0.9,0.1)` thì gradient theo logits bằng `(0.2,-0.2)`: hướng cập nhật không còn chỉ cố đẩy xác suất lớp 0 lên 1.

Do đó training accuracy trên **ảnh đã mix** có thể không có nghĩa như accuracy trên ảnh nguyên gốc. Training loss giữa baseline và Mixup cũng có thể khác thang/độ khó của target, nên khi so sánh phải đo **cùng metric trên dữ liệu validation sạch**.

### 4.3. Mixup khác label smoothing thế nào?

Label smoothing của phân loại một nhãn thường trộn one-hot `e_y` với phân phối nền `u`:

\[
q_{\mathrm{smooth}}=(1-\varepsilon)e_y+\varepsilon u.
\]

Mixup trộn **hai nhãn của hai mẫu đã được phối hợp ở đầu vào**. Hai cách có tác động khác:

- Label smoothing không nhất thiết thay đổi input.
- Mixup tạo input mới và phân phối target phụ thuộc **mẫu thứ hai**.
- Nếu dùng cả hai, target có thể được làm mềm hai lần; tác dụng và cách hiệu chỉnh xác suất cần được đo trên validation.

Không nên cộng Mixup, label smoothing, focal loss và class weighting cùng lúc mà chưa có baseline để biết thành phần nào gây cải thiện hoặc suy giảm.

## 5. CutMix: ghép theo vùng không gian

### 5.1. Tạo ảnh mới bằng mặt nạ

Với hai ảnh `x_A,x_B\in\mathbb R^{C\times H\times W}` và mặt nạ nhị phân `M\in\{0,1\}^{H\times W}`, quy ước `M=1` tại vùng lấy từ ảnh **B**:

\[
\boxed{
\tilde x=(1-M)\odot x_A+M\odot x_B.
}
\]

Ở đây `M` được broadcast qua các kênh màu. Trong CutMix hình chữ nhật, `M` bằng 1 ở một ô được chọn ngẫu nhiên; không phải cả hai ảnh bị làm trong suốt như Mixup.

Nếu `A_{\mathrm{patch}}=\sum_{u,v}M_{uv}` là số pixel vùng được thay, ta thường đặt hệ số nhãn ảnh A:

\[
\boxed{
\lambda_{\mathrm{eff}}
=1-\frac{A_{\mathrm{patch}}}{H W}
}
\]

và:

\[
\boxed{
\tilde y
=\lambda_{\mathrm{eff}}y_A
+(1-\lambda_{\mathrm{eff}})y_B.
}
\]

**Đừng nhầm quy ước:** Trong phần này `\lambda_{\mathrm{eff}}` là tỷ lệ **diện tích còn lại từ A**. Một số mã dùng lambda để chỉ tỷ lệ vùng dán từ B; cần thống nhất dấu và công thức nhãn.

### 5.2. Chọn kích thước ô từ `\lambda`

Với `\lambda\sim\operatorname{Beta}(\alpha,\alpha)`, một cách chọn chiều rộng/chiều cao cho ô thay là:

\[
w_{\mathrm{cut}}=W\sqrt{1-\lambda},\qquad
h_{\mathrm{cut}}=H\sqrt{1-\lambda}.
\]

Nếu ô nằm trọn ảnh và chưa làm tròn pixel, diện tích tương đối:

\[
\frac{w_{\mathrm{cut}}h_{\mathrm{cut}}}{WH}
=1-\lambda.
\]

Trong mã thực tế, chiều dài phải làm tròn thành số pixel nguyên và ô có thể bị cắt ở rìa ảnh. Vì vậy **không nên dùng lambda ban đầu làm trọng số nhãn cuối cùng** mà phải tính `\lambda_{\mathrm{eff}}` từ diện tích ô sau khi clip.

### 5.3. Ví dụ số học cho CutMix

Giả sử ảnh `32\times32` gồm `1024` pixel. Chọn `\lambda=0.75`, nên kích thước ô lý tưởng là:

\[
32\sqrt{1-0.75}=16
\]

theo cả hai chiều. Nếu ô `16\times16` nằm trọn trong ảnh, diện tích thay là `256` và:

\[
\lambda_{\mathrm{eff}}=1-\frac{256}{1024}=0.75.
\]

Nhưng nếu ô bị clip và diện tích thật chỉ còn `12\times16=192` pixel, thì:

\[
\lambda_{\mathrm{eff}}
=1-\frac{192}{1024}
=\boxed{0.8125}.
\]

Vì vậy target của ảnh A phải nhận 81,25% trọng số theo **quy tắc diện tích**, không phải 75% như lambda vừa lấy mẫu.

### 5.4. “Diện tích bằng tỷ lệ nhãn” là một giả định

CutMix không chứng minh rằng tầm quan trọng ngữ nghĩa của một đối tượng tỷ lệ với diện tích ảnh:

- Nếu một con chim nhỏ chỉ chiếm 3% ảnh A và ô CutMix che đúng con chim, 97% pixel còn lại **không bảo đảm chứa thông tin về lớp chim**.
- Nếu lớp được nhận biết bởi chữ nhỏ trên biển báo, cắt bỏ vùng chữ có thể làm nhãn gốc sai hoàn toàn.
- Nếu hai ảnh có đối tượng cùng lớp, target mềm theo diện tích vẫn là lớp đó; không có vấn đề “hai lớp” nhưng hình ảnh vẫn có thể không tự nhiên.
- Nếu dataset có background tương quan mạnh với nhãn, CutMix có thể khiến mô hình học nhiều hơn hoặc ít hơn sự phụ thuộc vào background, tùy loại cặp ảnh.

Do đó hệ số diện tích là **heuristic dành cho nhãn toàn ảnh**, không phải tỷ lệ “sự thật” được bảo đảm. Với đối tượng được chú giải bằng **mask/hộp**, có thể tạo target phù hợp hơn bằng cách chuyển các chú giải theo vùng thực tế, thay vì gán trọng số nhãn toàn ảnh theo diện tích đơn thuần.

## 6. Mixup và CutMix khác nhau ở điều gì?

| Tiêu chí | Mixup | CutMix |
|---|---|---|
| Phép biến đổi input | Tổ hợp tuyến tính toàn bộ input | Thay một vùng từ mẫu khác |
| Hai nguồn có cùng tồn tại ở mọi pixel? | Thường có | Không; mỗi pixel thuộc một nguồn |
| Hệ số target | `\lambda` được lấy từ phân phối Beta | `\lambda_{\mathrm{eff}}` từ diện tích còn lại của ảnh A |
| Cấu trúc không gian của một nguồn | Bị chồng trong suốt | Giữ nguyên các vùng ngoài/ trong ô cắt |
| Vấn đề thường gặp | Tạo input nằm xa phân phối tự nhiên; làm mờ đặc trưng | Có thể xóa đúng đối tượng; diện tích không phản ánh bằng chứng |
| Tác động có thể có | Làm mềm dự đoán và ranh giới theo các đoạn nội suy | Khuyến khích sử dụng thông tin từ nhiều vùng, giảm phụ thuộc một mảng ảnh |
| Điều kiện cần kiểm tra | Phép nội suy đầu vào có hợp nghĩa không? | Cơ chế trộn ảnh có giữ đúng chú giải không? |

Không có cơ sở khẳng định kỹ thuật nào tốt hơn trong mọi bài toán. Tác động còn phụ thuộc kiến trúc, mức độ cục bộ của đối tượng, độ phân giải, augmentation khác, hàm loss, batch size và cách tuning `\alpha`.

## 7. Những giả định bắt buộc phải suy xét khi phối hợp nhãn

### 7.1. Giả định thứ nhất: target có thể biểu diễn bằng tổ hợp lồi

Mixup dùng:

\[
\tilde y=\lambda y_A+(1-\lambda)y_B,\quad0\le\lambda\le1.
\]

Công thức hợp lý về **định dạng số học** khi `y_A,y_B` được mã hóa vào cùng không gian vector: one-hot, multi-hot, phân phối xác suất hoặc một số target hồi quy. Nhưng **định dạng số học đúng không có nghĩa mục tiêu thống kê đúng**.

Ví dụ hai nhãn lớp ID 0 và 2 không thể trộn thành nhãn 1.4; hai nhãn thứ bậc “nhẹ” và “nguy kịch” không nhất thiết có ngữ nghĩa trung bình tương ứng giữa hai ảnh.

### 7.2. Giả định thứ hai: phép trộn input giữ quan hệ với target

Một trường hợp lý tưởng: nếu `y=ax+b` trong hồi quy tuyến tính và `\lambda\in[0,1]`, thì:

\[
y(\lambda x_A+(1-\lambda)x_B)
=\lambda y(x_A)+(1-\lambda)y(x_B).
\]

Đây là quan hệ đúng khi target thực sự là hàm **affine** của input, còn dữ liệu không có các thay đổi ngữ nghĩa không quan sát được.

Trong phân loại phi tuyến, văn bản hoặc ảnh, ánh xạ nhãn thường **không tuyến tính**. Mixup áp một ưu tiên điều chuẩn về hành vi dự đoán, chứ không bảo đảm đầu vào trộn được gắn nhãn xác suất chính xác.

### 7.3. Giả định thứ ba: hai mẫu có thể ghép mà không phá vỡ ngữ cảnh

Những ví dụ cần dè chừng:

- **Âm thanh:** phối hợp hai bản ghi có thể tạo thực tế hai nguồn phát đồng thời. Nếu bài toán nhãn **âm thanh có sự kiện hay không**, target “0.3 tiếng còi” không nhất thiết đúng. Với nguồn trộn, target multi-label có thể chuyển sang phép OR theo sự hiện diện hoặc target tỉ lệ năng lượng theo mô hình khác.
- **Văn bản:** token ID là mã danh mục, nội suy `0.5\cdot12+0.5\cdot36=24` không tạo token có nghĩa. Nội suy **embedding** có thể được thử nhưng target ngữ nghĩa vẫn là giả định và ngữ cảnh cú pháp có thể không được bảo toàn.
- **Chuỗi thời gian:** hai sensor ở các thời điểm khác nhau có thể không căn chỉnh; trộn chúng có thể tạo diễn biến vật lý không khả thi hoặc làm biến mất sự kiện hiếm.
- **Đồ thị:** trộn trực tiếp adjacency hoặc chỉ số node của hai đồ thị có thể không tương ứng nút–cạnh và phá ràng buộc cấu trúc. Phải xác định rõ trộn đặc trưng nút, embedding, đồ thị con hay thống kê đồ thị.
- **Ảnh y tế:** cấu trúc giải phẫu hoặc dấu hiệu bệnh cục bộ có thể bị che/biến dạng. Trộn ảnh khác bệnh nhân hoặc khác thiết bị không mặc nhiên mang ý nghĩa nhãn xác suất.

### 7.4. Giả định thứ tư: nhãn của hai nguồn đủ đáng tin cậy

Nếu một nhãn ban đầu sai, Mixup còn có thể **lan truyền thông tin nhãn sai vào nhiều mẫu trộn**. CutMix có thể giữ sai lầm ở cả hai nguồn và thêm khó khăn về vùng chứa chứng cứ. Một số mức trộn có thể làm mô hình bớt quá tự tin trước nhiễu nhãn, nhưng không phải bảo đảm sửa được nhãn nhiễu.

Trong bài toán dữ liệu hiếm, đặc biệt lớp positive rất ít, còn cần xem việc ghép ngẫu nhiên có làm mô hình học ít được các mẫu dương rõ ràng hay không.

### 7.5. Giả định thứ năm: target phối hợp phù hợp với metric cuối

Tối thiểu hóa CE trên nhãn trộn là một **objective huấn luyện**. Metric ngoài đời có thể là recall bệnh hiếm, AUROC, mIoU, event-based F1, perplexity, MAE hoặc recall@k. Một phương pháp giảm train loss hoặc làm dự đoán mềm hơn chưa chắc tăng metric cần quan tâm.

Vì vậy mọi kết luận “Mixup tốt hơn” hay “CutMix tốt hơn” phải kèm **tác vụ, tập dữ liệu, metric, ngân sách và hyperparameter**.

## 8. PyTorch: cài đặt Mixup và CutMix cho ảnh phân loại

Các hàm sau giả định batch ảnh có shape `(B,C,H,W)`, target là **class index `long` shape `(B,)`**, mọi ảnh đã cùng kích thước, và mục tiêu là **phân loại một nhãn trên toàn ảnh**.

### 8.1. Hàm Mixup

```python
import torch

def sample_lambda(alpha):
    if alpha <= 0:
        return 1.0
    distribution = torch.distributions.Beta(alpha, alpha)
    return float(distribution.sample().item())


def mixup_batch(images, labels, alpha=0.4):
    if images.ndim != 4 or labels.ndim != 1:
        raise ValueError("Cần images (B,C,H,W), labels (B,)")
    if images.size(0) != labels.size(0):
        raise ValueError("Kích thước batch không khớp")

    lam = sample_lambda(alpha)
    permutation = torch.randperm(
        images.size(0), device=images.device
    )

    mixed_images = (
        lam * images
        + (1.0 - lam) * images[permutation]
    )
    return mixed_images, labels, labels[permutation], lam
```

**Lưu ý:** `randperm` tạo hoán vị nhưng có thể xuất hiện **cặp tự trộn** (`permutation[i] == i`) và có thể hai ảnh khác nhau thuộc cùng lớp. Điều đó không phải lỗi logic. Với batch size 1, hoán vị chỉ có một phần tử và Mixup sẽ cho lại chính mẫu gốc; vì vậy phương pháp ít ý nghĩa khi batch quá nhỏ.

Nếu `alpha<=0`, hàm trên chọn `lam=1`, nghĩa là ảnh không thay đổi dù vẫn sinh hoán vị. Trong chương trình đầy đủ bên dưới, baseline được giữ thành nhánh riêng để số bước và logic dễ quan sát.

### 8.2. Hàm CutMix với diện tích đã điều chỉnh

```python
import math
import torch

def cutmix_batch(images, labels, alpha=1.0):
    if images.ndim != 4 or labels.ndim != 1:
        raise ValueError("Cần images (B,C,H,W), labels (B,)")
    if images.size(0) != labels.size(0):
        raise ValueError("Kích thước batch không khớp")

    batch_size, channels, height, width = images.shape
    lam = sample_lambda(alpha)
    permutation = torch.randperm(
        batch_size, device=images.device
    )

    cut_ratio = math.sqrt(1.0 - lam)
    cut_width = int(width * cut_ratio)
    cut_height = int(height * cut_ratio)

    center_x = int(torch.randint(
        0, width, (1,), device=images.device
    ).item())
    center_y = int(torch.randint(
        0, height, (1,), device=images.device
    ).item())

    x1 = max(0, center_x - cut_width // 2)
    x2 = min(width, center_x + (cut_width - cut_width // 2))
    y1 = max(0, center_y - cut_height // 2)
    y2 = min(height, center_y + (cut_height - cut_height // 2))

    mixed_images = images.clone()
    mixed_images[:, :, y1:y2, x1:x2] = (
        images[permutation, :, y1:y2, x1:x2]
    )

    actual_area = (x2 - x1) * (y2 - y1)
    effective_lambda = 1.0 - actual_area / (height * width)

    return (
        mixed_images, labels, labels[permutation],
        effective_lambda
    )
```

Các chi tiết quan trọng:

- `images.clone()` ngăn phép gán vùng làm thay đổi **tensor nguồn** dùng để tạo target khác trong cùng batch.
- Chỉ số vùng `[y1:y2, x1:x2]` theo thứ tự **chiều cao rồi chiều rộng**, khác cách viết tọa độ hình học `(x,y)`.
- Nếu ô bị cắt ở rìa, `effective_lambda` tính từ **diện tích sau clip**. Khi ô rỗng do làm tròn, `effective_lambda=1` và ảnh không thay đổi.
- Mã dùng **một hình chữ nhật chung cho cả batch** và một lambda chung. Đây là một biến thể hợp lệ, nhưng không giống mọi thư viện CutMix triển khai **một ô riêng cho từng mẫu**.
- Nếu `height=0` hoặc `width=0` thì dữ liệu ảnh không hợp lệ; cần kiểm tra dữ liệu đầu vào trước khi train.
- Cách tính target theo diện tích chỉ dành cho **nhãn toàn ảnh** trong ví dụ này; không dùng nguyên xi cho mask phân đoạn hoặc detection.

### 8.3. Loss cho hai nhãn sau phối hợp

```python
import torch.nn.functional as F

def mixed_ce_loss(logits, label_a, label_b, lam):
    # logits: (B,C); nhãn index a,b: (B,) kiểu long
    loss_a = F.cross_entropy(logits, label_a)
    loss_b = F.cross_entropy(logits, label_b)
    return lam * loss_a + (1.0 - lam) * loss_b
```

Cách này không cần chuyển class index thành one-hot. Hai label vẫn tương ứng đúng các ảnh gốc và ảnh được hoán vị. **Không** tính CE với target dạng số thực `lam*labels+(1-lam)*labels[permutation]`: đó là trộn **ID lớp**, sai về ngữ nghĩa và định dạng.

### 8.4. Kiểm tra trực tiếp một batch

```python
images = torch.randn(8, 3, 32, 32)
labels = torch.tensor([0, 1, 2, 0, 1, 2, 0, 1])

mixed_x, label_a, label_b, lam = mixup_batch(
    images, labels, alpha=0.4
)

assert mixed_x.shape == images.shape
assert label_a.shape == label_b.shape == (8,)
assert 0.0 <= lam <= 1.0

cut_x, cut_a, cut_b, cut_lam = cutmix_batch(
    images, labels, alpha=1.0
)

assert cut_x.shape == images.shape
assert cut_a.shape == cut_b.shape == (8,)
assert 0.0 <= cut_lam <= 1.0

# Cả hai vẫn trả tensor ảnh float (B,C,H,W).
# Phần nhãn sẽ được trộn bằng mixed_ce_loss sau forward.
```

## 9. Ví dụ thực nghiệm PyTorch tự chứa

Ta tạo dữ liệu ảnh tổng hợp **16×16, một kênh** với hai lớp: ảnh lớp 0 có các đường sọc dọc; ảnh lớp 1 có các đường sọc ngang, cùng thêm nhiễu Gaussian. Những mẫu này không đại diện đầy đủ cho ảnh thực, nhưng cho phép thử pipeline Mixup/CutMix **không cần tải dataset**, đồng thời dễ quan sát vì chứng cứ lớp được phân bố trên nhiều vùng ảnh.

Thí nghiệm có ba nhánh: **baseline**, **Mixup** và **CutMix**. Cả ba dùng cùng kiến trúc CNN, cùng dữ liệu train, cùng cách chia validation/test và cùng số epoch. Chọn **phương pháp và checkpoint** dựa vào validation cross-entropy trên ảnh gốc, **chỉ sau đó** tính test accuracy/loss của phương án được chọn.

### 9.1. Chương trình chạy độc lập

Mã dưới đây cần `torch`. Nó khai báo lại hai hàm augmentation cần thiết trong cùng chương trình để người học có thể sao chép toàn bộ mà không cần dựa vào các snippet ở mục 8.

```python
import copy
import math

import torch
from torch import nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, TensorDataset


def make_images(n_samples, seed, size=16):
    rng = torch.Generator().manual_seed(seed)
    images = torch.empty(n_samples, 1, size, size)
    labels = (torch.arange(n_samples) % 2).long()

    for i in range(n_samples):
        image = 0.12 * torch.randn(
            1, size, size, generator=rng
        )
        if labels[i].item() == 0:
            image[0, :, 2::4] += 0.8  # Các sọc dọc
        else:
            image[0, 2::4, :] += 0.8  # Các sọc ngang
        images[i] = image.clamp(0.0, 1.0)

    return TensorDataset(images, labels)


def draw_lambda(alpha):
    if alpha <= 0:
        return 1.0
    return float(
        torch.distributions.Beta(alpha, alpha).sample().item()
    )


def mix_batch(images, labels, mode, alpha):
    batch_size, _, height, width = images.shape
    perm = torch.randperm(batch_size, device=images.device)
    lam = draw_lambda(alpha)

    if mode == "mixup":
        result = lam * images + (1.0 - lam) * images[perm]

    elif mode == "cutmix":
        ratio = math.sqrt(1.0 - lam)
        box_w, box_h = int(width * ratio), int(height * ratio)
        cx = int(torch.randint(0, width, (1,)).item())
        cy = int(torch.randint(0, height, (1,)).item())

        x1 = max(0, cx - box_w // 2)
        x2 = min(width, cx + (box_w - box_w // 2))
        y1 = max(0, cy - box_h // 2)
        y2 = min(height, cy + (box_h - box_h // 2))

        result = images.clone()
        result[:, :, y1:y2, x1:x2] = (
            images[perm, :, y1:y2, x1:x2]
        )
        area = (x2 - x1) * (y2 - y1)
        lam = 1.0 - area / (width * height)
    else:
        raise ValueError("mode không hợp lệ")

    return result, labels, labels[perm], lam


class TinyCNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(1, 12, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(12, 24, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.AdaptiveAvgPool2d(1),
        )
        self.classifier = nn.Linear(24, 2)

    def forward(self, x):
        x = self.features(x)
        x = x.flatten(start_dim=1)
        return self.classifier(x)  # logits (B,2)


def evaluate(model, loader, device):
    model.eval()
    total_loss, correct, count = 0.0, 0, 0
    with torch.inference_mode():
        for x, y in loader:
            x, y = x.to(device), y.to(device)
            logits = model(x)
            loss = F.cross_entropy(logits, y)
            size = y.size(0)
            total_loss += loss.item() * size
            correct += (logits.argmax(1) == y).sum().item()
            count += size
    return total_loss / count, correct / count


def run_variant(name, initial_state, train_ds, valid_ds,
                device, epochs=18, alpha=0.4):
    model = TinyCNN().to(device)
    model.load_state_dict(copy.deepcopy(initial_state))
    optimizer = torch.optim.Adam(model.parameters(), lr=0.003)
    train_loader = DataLoader(
        train_ds, batch_size=32, shuffle=True, num_workers=0,
        generator=torch.Generator().manual_seed(202),
    )
    valid_loader = DataLoader(
        valid_ds, batch_size=64, shuffle=False, num_workers=0
    )

    # Kiểm soát RNG augmentation giữa các nhánh.
    torch.manual_seed(303)

    best_val = float("inf")
    best_state = None
    best_epoch = None

    for epoch in range(1, epochs + 1):
        model.train()

        for x, y in train_loader:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad(set_to_none=True)

            if name == "baseline":
                logits = model(x)
                loss = F.cross_entropy(logits, y)
            else:
                x_m, y_a, y_b, lam = mix_batch(
                    x, y, mode=name, alpha=alpha
                )
                logits = model(x_m)
                loss = (
                    lam * F.cross_entropy(logits, y_a)
                    + (1.0 - lam) * F.cross_entropy(logits, y_b)
                )

            loss.backward()
            optimizer.step()

        val_loss, val_acc = evaluate(model, valid_loader, device)

        if val_loss < best_val:
            best_val = val_loss
            best_epoch = epoch
            best_state = {
                k: v.detach().clone()
                for k, v in model.state_dict().items()
            }

        if epoch == 1 or epoch % 6 == 0:
            print(
                f"{name:8s} epoch={epoch:2d} "
                f"val_CE={val_loss:.4f} val_acc={val_acc:.3f}"
            )

    model.load_state_dict(best_state)
    return model, best_val, best_epoch


def main():
    train_ds = make_images(n_samples=640, seed=11)
    valid_ds = make_images(n_samples=160, seed=12)
    test_ds = make_images(n_samples=160, seed=13)

    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    torch.manual_seed(101)
    initial_state = copy.deepcopy(TinyCNN().state_dict())

    candidates = []
    for name in ("baseline", "mixup", "cutmix"):
        model, val_loss, epoch = run_variant(
            name, initial_state, train_ds, valid_ds, device
        )
        candidates.append((val_loss, name, epoch, model))
        print(
            f"{name:8s}: best_epoch={epoch:2d}, "
            f"best_val_CE={val_loss:.4f}"
        )

    # Chọn phương pháp bằng validation, không xem test khi chọn.
    best_val, best_name, best_epoch, best_model = min(
        candidates, key=lambda row: row[0]
    )

    test_loader = DataLoader(
        test_ds, batch_size=64, shuffle=False, num_workers=0
    )
    test_loss, test_accuracy = evaluate(
        best_model, test_loader, device
    )
    print(
        f"Selected={best_name}, checkpoint_epoch={best_epoch}, "
        f"validation_CE={best_val:.4f}, "
        f"test_CE={test_loss:.4f}, test_acc={test_accuracy:.3f}"
    )


if __name__ == "__main__":
    main()
```

**Cách diễn giải và giới hạn:**

- Tập train có 640 ảnh, validation 160 ảnh, test 160 ảnh, các tập được tạo bằng seed khác nhau. Mỗi tập có số lượng lớp cân bằng theo quy tắc sinh dữ liệu.
- Các mẫu Mixup/CutMix chỉ được sinh trong vòng huấn luyện. Loss/accuracy validation/test được tính trên ảnh **không phối hợp**, cùng công thức CE và cùng cách tính accuracy.
- Trong vòng `run_variant`, phương pháp và checkpoint được chọn qua validation. Chỉ **mô hình được chọn cuối cùng** được chạy trên test.
- Sọc ngang/dọc phân bố dày trên ảnh, khiến giả định diện tích của CutMix có vẻ dễ chấp nhận hơn một ảnh chỉ chứa đối tượng nhỏ. **Không được suy từ thí nghiệm tổng hợp này rằng CutMix luôn hiệu quả trên ảnh thật.**
- Có thể một phương pháp cho validation CE tốt hơn trong khi các phương pháp đều đạt accuracy gần 100% trên bộ dữ liệu dễ; khi đó cần dùng dữ liệu khó hơn hoặc metric phù hợp để đánh giá lợi ích điều chuẩn.
- Muốn benchmark nghiêm túc phải lặp nhiều seed, thay `\alpha`, số bước và kiểm tra cả calibration và chi phí tính toán. Cùng một `alpha=0.4` cho Mixup/CutMix chỉ là **ablation khởi đầu**, không phải cách tuning tối ưu cho từng phương pháp.

### 9.2. Vì sao trong thí nghiệm không so sánh train CE trực tiếp?

Baseline tính CE với nhãn one-hot; Mixup/CutMix tính CE với target trộn. Hai objective huấn luyện đo những nhiệm vụ **khác nhau**. Ví dụ target `(0.5,0.5)` có entropy dương, trong khi one-hot có entropy bằng 0; CE tối thiểu tại target mềm có thể lớn hơn 0 dù mô hình dự đoán đúng phân phối target.

Vì vậy “train loss của Mixup cao hơn” không tự động là thất bại. Khi so sánh cần nhìn validation CE trên ảnh nguyên gốc, accuracy, macro-F1 hoặc các metric tác vụ, và lựa chọn checkpoint theo quy tắc đã định.

## 10. Biến thể theo loại nhãn

### 10.1. Nhị phân một logit

Với binary classifier xuất **một logit** `z`, target float 0/1 và `BCEWithLogitsLoss`, có thể trộn nhãn thành scalar:

\[
\tilde y=\lambda y_A+(1-\lambda)y_B\in[0,1].
\]

Với logits `(B,)` và target mềm `(B,)`:

```python
import torch.nn.functional as F

# logits: (B,), float; y_a/y_b: (B,), float
soft_target = lam * y_a + (1.0 - lam) * y_b
loss = F.binary_cross_entropy_with_logits(
    logits, soft_target
)
```

BCE trên nhãn mềm là phép tính hợp lệ, với diễn giải là **cross-entropy theo mức positive do augmentation đặt ra**. Nhưng nếu xác suất thật của mẫu trộn không tuyến tính theo hai nguồn, soft target chỉ là giả định điều chuẩn.

### 10.2. Đa nhãn đồng thời

Với `C` nhãn độc lập, target mỗi mẫu là vector `y\in\{0,1\}^C`. Mixup tạo `\tilde y\in[0,1]^C`, và BCEWithLogitsLoss hỗ trợ target mềm cùng shape:

```python
# logits: (B,C); targets: (B,C) float 0/1
target_mixed = lam * targets + (1-lam) * targets[perm]
loss = torch.nn.functional.binary_cross_entropy_with_logits(
    logits, target_mixed
)
```

**Điểm dễ sai về ý nghĩa:** Nếu nhãn thể hiện **có/không có sự kiện** trong một đoạn âm thanh trộn thật, có cả nguồn A và B nghĩa là cả hai sự kiện có thể **cùng tồn tại**, chứ không phải “sự kiện A xuất hiện với xác suất 30%”. Một số tác vụ phù hợp với phép **OR** theo nhãn, một số phù hợp với soft target theo âm lượng/sự hiện diện, và một số cần nhãn cường độ. Phải xác định mục tiêu định lượng trước khi chọn cách ghép target.

### 10.3. Hồi quy

Với target liên tục `y\in\mathbb R^D`, Mixup có thể dùng:

\[
\tilde y=\lambda y_A+(1-\lambda)y_B.
\]

Điều này có thể hợp lý nếu đại lượng dự đoán thay đổi gần affine theo phép trộn input. Ví dụ trộn hai **đồ thị ảnh** không có nghĩa mục tiêu “tuổi” hoặc “độ nguy hiểm” phải bằng trung bình tuổi/độ nguy hiểm của hai chủ thể.

Với CutMix ảnh và nhãn hồi quy toàn ảnh, dùng `\lambda_{\mathrm{eff}}` theo diện tích còn đòi hỏi giả định mạnh hơn: target toàn ảnh phụ thuộc xấp xỉ **cộng gộp theo vùng**. Nếu hồi quy tuổi một người, dán một phần khuôn mặt khác vào ảnh có thể tạo target vô nghĩa. Nên tắt CutMix hoặc thiết kế nhãn tương ứng về mặt vật lý, thay vì tự động trộn target.

### 10.4. Phân đoạn ảnh

Với segmentation, target là **mask theo pixel**, không chỉ một ID lớp toàn ảnh. Nếu CutMix dán vùng từ ảnh B vào ảnh A, target mask cần **dán cùng vùng**:

\[
\tilde M(u,v)=
\begin{cases}
M_B(u,v),&(u,v)\text{ trong vùng dán},\\
M_A(u,v),&\text{ngoài vùng dán}.
\end{cases}
\]

Không thay mask phân đoạn bằng trung bình hai ID lớp toàn ảnh. Với segmentation đa lớp có target dạng class index `(B,H,W)`, có thể dùng mask ghép từ hai nguồn và pixel CE:

```python
# masks: (B,H,W) long, images: (B,C,H,W)
# perm và y1:y2, x1:x2 dùng giống CutMix images.
new_masks = masks.clone()
new_masks[:, y1:y2, x1:x2] = (
    masks[perm, y1:y2, x1:x2]
)

# model(new_images): (B,C_classes,H,W)
loss = torch.nn.functional.cross_entropy(
    logits, new_masks, ignore_index=255
)
```

Đây là ví dụ cho trường hợp hai ảnh đã được căn cùng kích thước và mask mang ID lớp tương ứng, với quy ước `255` là pixel ignore nếu dataset sử dụng. Khi ảnh có instance-level ID, thứ tự ID giữa hai ảnh không tự động cùng ý nghĩa; cần xử lý ID instance, phần bị cắt, vùng rỗng và mục tiêu của mô hình một cách riêng.

### 10.5. Detection và keypoint

Dán một vùng ảnh B có thể mang theo **một phần hộp đối tượng** và làm mất một phần hộp ở ảnh A. Đối với detection, cần cập nhật bounding boxes, nhãn lớp, độ hiển thị (visibility), vùng bị che và quy tắc bỏ đối tượng theo kích thước hiển thị. Với keypoints/pose estimation, cần thay đổi tọa độ và cờ visibility tương ứng. Không chỉ ghép ảnh rồi tính target `\lambda y_A+(1-\lambda)y_B` theo diện tích.

## 11. Dữ liệu âm thanh, văn bản, chuỗi thời gian và đồ thị

### 11.1. Âm thanh: trộn waveform hay spectrogram?

Nếu hai waveform có cùng sample rate, cùng độ dài và được căn thời gian, trộn tuyến tính:

\[
\tilde s(t)=\lambda s_A(t)+(1-\lambda)s_B(t)
\]

là phép superposition có thể mô phỏng hai nguồn cùng phát theo mức biên độ được điều chỉnh. Tuy nhiên năng lượng/cường độ âm thanh thường **không tuyến tính theo biên độ**; tỷ lệ lambda trong waveform không tương đương với 70% “mức nghe” hay 70% xác suất sự kiện.

Hơn nữa:

\[
\log|\mathrm{STFT}(\lambda s_A+(1-\lambda)s_B)|
\ne
\lambda\log|\mathrm{STFT}(s_A)|
+(1-\lambda)\log|\mathrm{STFT}(s_B)|
\]

nói chung. Vì vậy Mixup trực tiếp trên **log-mel spectrogram** không giống trộn waveform rồi trích đặc trưng. Mỗi cách là một dạng augmentation khác nhau và cần được đánh giá riêng.

Với nhiệm vụ nhận diện **người nói duy nhất**, pha hai người nói có thể tạo dữ liệu không còn thuộc một nhãn người nói đơn nhất. Với **phát hiện đa sự kiện**, có thể cần nhãn multi-hot phản ánh cả hai sự kiện thay vì nội suy xác suất theo lambda. Với ASR, pha hai lời nói có thể phá giả định “một transcript duy nhất”, làm token CE/CTC không phù hợp nếu không đổi mô hình mục tiêu.

### 11.2. Văn bản: không nội suy token ID

Token ID là chỉ số danh mục, không phải tọa độ trong không gian ngữ nghĩa:

\[
\tilde{\mathrm{id}}
=\lambda\,\mathrm{id}_A+(1-\lambda)\,\mathrm{id}_B
\]

**không** định nghĩa một token có nghĩa. Nếu thử Mixup cho văn bản, các hướng hợp lý hơn là nội suy **embedding hoặc hidden representation** của hai mẫu đã được căn cùng shape, hoặc dùng augmentation ngôn ngữ giữ nhãn hợp lệ.

Nhưng phép nội suy embedding cũng không bảo đảm tạo câu đúng cú pháp hay đúng ngữ nghĩa. Với bài toán sentiment, ghép biểu diễn của “rất tốt” và “rất tệ” không chứng minh nhãn phải trung tính, nhất là khi biểu diễn đã mã hóa nhiều chiều ngữ cảnh khác. Phải kiểm tra bằng validation metric và phân tích lỗi.

### 11.3. Chuỗi thời gian và tín hiệu cảm biến

Một tensor chuỗi thời gian thường có shape `(T,D)`; nội suy theo từng thời điểm chỉ có ý nghĩa nếu hai chuỗi đã **căn thời gian, đơn vị đo và kênh**. Nếu trộn tín hiệu của hai thiết bị có hiệu chuẩn khác nhau, hoặc hai phiên cùng sự kiện nhưng lệch pha, mẫu tạo ra có thể bất khả thi.

Các rủi ro khác:

- Nhãn sự kiện hiếm có thể bị làm mờ đến mức không còn quan sát được, trong khi target phối hợp vẫn dương.
- Trộn hai quỹ đạo vật lý có thể vi phạm ràng buộc bảo toàn hoặc trạng thái hệ thống.
- Cửa sổ thời gian kế cận từ cùng đối tượng có tương quan mạnh; lấy cặp xuyên tập hoặc chuẩn hóa từ cả test sẽ rò rỉ thông tin.
- Với dự báo tương lai, việc trộn hai lịch sử rồi lấy trung bình hai **tương lai** chỉ hợp lý khi quan hệ đầu vào–đầu ra gần tuyến tính theo phép trộn đã chọn.

### 11.4. Dữ liệu đồ thị

Đồ thị có tập nút, tập cạnh, thuộc tính nút và đôi khi thuộc tính cạnh. Hai đồ thị có thể không cùng số nút, không có ghép đôi nút tương ứng. Vì vậy không thể mặc nhiên viết:

\[
\tilde A=\lambda A_A+(1-\lambda)A_B
\]

rồi coi `\tilde A` là một adjacency matrix hợp lệ cho mô hình đồ thị rời rạc. Giá trị liên tục giữa 0 và 1 có thể diễn giải là trọng số cạnh trong một số bài toán, nhưng không phải lúc nào cũng được phép.

Với GNN, một số hướng augmentation khả thi hơn là **mixup ở embedding đồ thị** sau bước pooling, trộn biểu diễn nút có ghép tương ứng, hoặc thiết kế phép trộn subgraph được kiểm tra về cấu trúc. Nhãn trộn vẫn là giả định riêng: graph classification một nhãn, node classification và link prediction có mục tiêu rất khác nhau.

## 12. Mất cân bằng lớp, chọn cặp và trọng số loss

### 12.1. Phân phối cặp train ảnh hưởng nhãn trộn

Nếu dữ liệu có 95% negative và 5% positive, bắt cặp **ngẫu nhiên** phần lớn sẽ tạo negative–negative hoặc negative–positive. Các mẫu positive–positive rất hiếm. Vì vậy Mixup **không tự động cân bằng lớp**.

Với hai mẫu được rút độc lập theo phân phối `P(y=1)=p`, xác suất cặp có hai positive là `p^2`; có đúng một positive là `2p(1-p)`. Với `p=0.05`:

\[
P(1,1)=0.0025,\quad
P(\text{một positive})=0.095,\quad
P(0,0)=0.9025.
\]

Nghĩa là hơn 90% cặp vẫn gồm hai negative. Nếu ưu tiên lớp hiếm, cần thiết kế sampling/pairing và metric có căn cứ; không giả định mixup tự thay thế cho class weighting hoặc oversampling.

### 12.2. Class weighting có tương tác với target mềm

Giả sử `w_c` là trọng số lớp. Với target mềm `q`, một weighted CE có dạng:

\[
\ell_w(q,p)=-\sum_c w_cq_c\log p_c.
\]

Nếu `q=\lambda e_A+(1-\lambda)e_B`, tử số loss theo mẫu vẫn có thể phân tách:

\[
\ell_w(q,p)
=\lambda w_A(-\log p_A)
+(1-\lambda)w_B(-\log p_B).
\]

Nhưng **cách giảm loss** có thể thay đổi khi framework tính mean dựa trên trọng số nhãn và khi target là soft labels. Do đó không tự mặc định:

```python
# Không bảo đảm tương đương với soft-target weighted CE
# trong mọi quy tắc reduction của API:
loss = lam * weighted_ce(logits, y_a) \
     + (1 - lam) * weighted_ce(logits, y_b)
```

Một cách minh bạch là tính per-sample CE không giảm, nhân `w_{y_i}` và `w_{y_j}` đúng từng nhãn, sau đó chọn mẫu số phù hợp với objective đã công bố. Kiểm tra độ lớn gradient khi thêm class weights, vì weight có thể làm thay đổi cả **hướng gradient và tỷ lệ loss**.

### 12.3. Pairing theo lớp

Có thể thử ghép cùng lớp, ghép khác lớp, ghép theo đặc trưng hoặc ghép ngẫu nhiên:

- **Cùng lớp:** target one-hot không thay đổi (với phân loại một nhãn), nhưng hình ảnh trộn vẫn có thể không tự nhiên.
- **Khác lớp:** soft target rõ ràng hơn, nhưng có thể tạo nhiều mẫu khó/không hợp ngữ nghĩa hơn.
- **Theo embedding:** có thể tạo mẫu gần phân phối cục bộ hơn, nhưng cách tính embedding/pairing cần tránh dựa vào validation/test.
- **Theo mức độ hiếm:** có thể tăng sự hiện diện lớp hiếm, đồng thời làm thay đổi phân phối nhãn và làm ảnh hưởng calibration.

Không có quy tắc phối cặp đúng cho mọi trường hợp. Tác động của pairing phải được báo trong cấu hình thí nghiệm.

## 13. Tương tác với chuẩn hóa, label smoothing và kỹ thuật điều chuẩn khác

### 13.1. Normalization và augmentation order

Với một phép chuẩn hóa affine dùng **cùng** mean `\mu` và std `\sigma` cho hai ảnh:

\[
N(x)=\frac{x-\mu}{\sigma},
\]

ta có:

\[
N(\lambda x_A+(1-\lambda)x_B)
=\lambda N(x_A)+(1-\lambda)N(x_B)
\]

khi `\lambda+(1-\lambda)=1` và hai mẫu dùng cùng hệ số chuẩn hóa. Vì thế Mixup tuyến tính có thể giao hoán với **chuẩn hóa affine cố định**. Nhưng điều này không áp dụng tùy tiện cho tiền xử lý phi tuyến như log, clipping, lượng tử hóa, thay đổi histogram hay augmentation khác.

Với CutMix, phép chuẩn hóa affine theo kênh giống nhau trên mọi pixel cũng tương thích với thao tác cắt–dán, nhưng nếu từng ảnh được chuẩn hóa **bằng thống kê riêng** thì không còn một phép affine chung. Khi chọn thứ tự biến đổi, hãy xem ý nghĩa vật lý/định dạng dữ liệu và yêu cầu của mô hình.

### 13.2. Mixup kết hợp label smoothing

Nếu baseline đã dùng label smoothing `\varepsilon`, thêm Mixup làm target còn mềm hơn. Với phân phối nền `u`:

\[
q_A=(1-\varepsilon)e_A+\varepsilon u,\quad
q_B=(1-\varepsilon)e_B+\varepsilon u.
\]

Mixup tạo:

\[
\tilde q
=\lambda q_A+(1-\lambda)q_B
=(1-\varepsilon)
[\lambda e_A+(1-\lambda)e_B]+\varepsilon u.
\]

Công thức này cho thấy hai cơ chế có thể kết hợp mà **không** chỉ đơn giản là cộng hai mức smoothing; tuy nhiên cần tránh điều chuẩn quá mạnh gây giảm khả năng phân biệt lớp. Khi đo calibration và confidence, phải phân biệt “mềm hơn” với “đúng xác suất hơn”.

### 13.3. Dropout, weight decay và Cutout

- **Dropout:** ngẫu nhiên hóa hidden activation trong train, không tạo target mới.
- **Weight decay:** tác động đến tham số/optimizer, không trộn nhãn.
- **Cutout/Random Erasing:** xóa hoặc thay một vùng ảnh, thông thường **giữ nguyên nhãn**. Điều này khác **CutMix**, vốn lấy vùng từ ảnh khác và thường **phối hợp target toàn ảnh**.
- **Mixup/CutMix:** tác động ở cấp dữ liệu và có thể cộng với các cơ chế khác, nhưng phải kiểm tra khả năng underfitting và chồng chéo tác động.

Với mạng nhỏ hoặc dữ liệu rất ít, thêm mọi kỹ thuật điều chuẩn cùng lúc có thể khiến mô hình không học đủ tín hiệu. Nên dùng **ablation**: bật từng cơ chế rồi kiểm tra validation.

## 14. Cách đánh giá và chọn hyperparameter

### 14.1. Metric trên mẫu gốc mới so sánh được

Khi train dùng soft target, train CE không cùng bài toán với baseline dùng hard target. Vì vậy metric chính cần tính trên **validation không trộn**:

| Mục tiêu | Metric nên theo dõi | Điểm cần lưu ý |
|---|---|---|
| Phân loại ảnh nhiều lớp | Accuracy, macro-F1, CE, per-class recall | Lớp hiếm có thể bị ảnh hưởng khác lớp phổ biến |
| Nhị phân hiếm | PR-AUC/AP, precision–recall, confusion matrix | Chọn threshold trên validation, không trên test |
| Ước lượng xác suất | NLL, Brier score, reliability diagram/ECE | Soft target không bảo đảm calibration tốt |
| Phân đoạn | mIoU, Dice theo lớp/ảnh | Kiểm tra vùng nhỏ và mask ignore |
| Âm thanh nhiều sự kiện | Event-based F1, mAP, recall | Nhãn trộn có thể khác phép OR sự kiện |
| Chuỗi thời gian | MAE/RMSE theo horizon, sự kiện bỏ sót | Bảo toàn ý nghĩa thời gian và đơn vị |
| Học embedding | Recall@k, mAP retrieval, downstream metric | Loss contrastive không trực tiếp bằng metric |

Nếu làm calibration, cần chú ý **prevalence và phân phối đánh giá**, vì cách phối mẫu train có thể thay đổi confidence. Calibration đo bằng những nhãn thật trên mẫu validation/test đại diện, không chỉ trên target trộn.

### 14.2. Tuning `\alpha` và xác suất áp dụng

Các hyperparameter thường gặp:

- `\alpha_{\mathrm{mixup}}` và `\alpha_{\mathrm{cutmix}}`: ảnh hưởng phân phối mức phối hợp.
- `p_{\mathrm{apply}}`: tỷ lệ batch/mẫu được áp dụng augmentation; có thể giữ một số batch không trộn.
- `p_{\mathrm{cutmix}}` hoặc xác suất chọn Mixup so với CutMix khi dùng phối hợp hai kỹ thuật.
- Cách pairing, cách tạo mask/hình chữ nhật, số vùng được dán.
- Batch size, learning rate và lịch học; augmentation có thể làm thay đổi độ khó và đường hội tụ.
- Augmentation khác như crop, flip, color jitter và RandAugment.

Khi so sánh **cơ chế**, có thể giữ `\alpha` và các biến khác giống nhau để quan sát hiệu ứng sơ bộ. Khi so sánh **hiệu năng tối ưu**, nên cho phép mỗi phương pháp tuning hyperparameter với **ngân sách tương đương**, chọn kết quả bằng validation và báo cả chi phí.

### 14.3. Thiết kế ablation để tránh kết luận sai

Một quy trình đề xuất:

1. Chia train/validation/test đúng đơn vị độc lập, cố định preprocessing và metric.
2. Huấn luyện **baseline không phối mẫu**.
3. Thêm **chỉ Mixup**, đo validation và phân tích những ví dụ lớp hiếm.
4. Thêm **chỉ CutMix**, kiểm tra cả ảnh trộn, tỷ lệ vùng bị che và target.
5. Nếu cần, thử kết hợp Mixup/CutMix hoặc thêm các augmentation khác, nhưng vẫn dùng cùng giao thức.
6. Lặp seed, ghi train steps, hiệu năng validation, thời gian, bộ nhớ và hành vi gradient.
7. Chọn phương án + checkpoint + threshold (nếu có) bằng validation.
8. Đánh giá test sau khi chốt; không quay lại thay đổi lựa chọn dựa trên test.

Bài toán liên quan người dùng/bệnh nhân hoặc đồ thị có thể yêu cầu **group split/temporal split**, và đôi khi cross-validation theo nhóm thay vì chia ngẫu nhiên từng bản ghi.

## 15. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra/sửa |
|---|---|---|
| Loss báo target sai dtype | Lấy trung bình ID lớp tạo float không hợp lệ cho CE class-index | Giữ hai nhãn nguyên `long`, trộn hai CE hoặc tạo phân phối one-hot đúng |
| CutMix cho target không khớp ảnh | Dùng lambda ban đầu dù ô bị clip | Tính lại từ **diện tích thay thực tế** |
| CutMix che hết vùng chứa nhãn thật | Đối tượng nhỏ, evidence cục bộ | Kiểm tra ảnh trực quan, bbox/mask; giảm mức cut hoặc đổi phương pháp |
| Accuracy train giảm khi bật Mixup | Target mềm làm nhiệm vụ train khác baseline | Đánh giá trên validation gốc; không đòi accuracy train mix giống hard labels |
| Mixup gây underfitting | `\alpha` hoặc tần suất mix quá lớn; kết hợp điều chuẩn mạnh | Tuning `\alpha`, `p_{\mathrm{apply}}`, kiểm tra train/valid learning curves |
| Kết quả phụ thuộc seed | Pairing, Beta, cut box, batch order ngẫu nhiên | Cố định seed cho ablation và lặp nhiều seed |
| Nhãn segmentation sai ở ô cắt | Chỉ trộn label ảnh, không ghép pixel mask | Dán mask tương ứng vùng ảnh |
| Âm thanh trộn bị nhãn sai | Mục tiêu là hiện diện hai sự kiện, nhưng target nội suy như xác suất | Định nghĩa multi-label/event target phù hợp |
| Văn bản trộn ra token lạ | Nội suy token ID | Không nội suy ID; cân nhắc embedding mix hoặc augmentation ngữ nghĩa |
| Class weighting làm loss bất thường | Kết hợp reduction có mẫu số khác nhau | Viết rõ per-sample objective và denominator |
| Validation/test quá tốt | Augment trước chia tập hoặc dùng chung ảnh gốc giữa các tập | Chia dataset gốc trước và kiểm tra trùng theo nhóm |
| Model quá tự tin hoặc thiếu tự tin | Soft targets, domain shift, sampling | Kiểm tra NLL/calibration trên validation đại diện |
| Batch size 1 không có tác dụng | Hoán vị mẫu với chính nó | Dùng batch hợp lý hoặc pairing từ bộ nhớ được kiểm soát |
| Cuối epoch có số mẫu khác kỳ vọng | `drop_last`/sampler/batch size | Kiểm tra số batch, indices và số mẫu unique |

Một quy trình debug hiệu quả là lấy **một batch trước và sau augmentation**, đối chiếu cặp chỉ số, vẽ ảnh trộn nếu dữ liệu là ảnh, in `lambda`, shape, dtype và nhãn. Sau đó kiểm tra loss scalar hữu hạn, gradient hữu hạn và kết quả trên một vài batch train trước khi chạy thí nghiệm dài.

## 16. Bài tập thực hành và đáp án tự đối chiếu

### Bài 1 — Nhãn mềm ba lớp

Mẫu A có class ID 0, mẫu B có class ID 2. Với `\lambda=0.3` và ba lớp, hãy viết `\tilde y` dạng vector. Vì sao phép tính `0.3\cdot0+0.7\cdot2` không hợp lệ cho CrossEntropyLoss class-index?

<details>
<summary>Đáp án bài 1</summary>

One-hot A là `(1,0,0)`, one-hot B là `(0,0,1)` nên `\tilde y=(0.3,0,0.7)`. Giá trị 1.4 không phải class ID nguyên hợp lệ và không biểu diễn phân phối xác suất ba lớp. Dùng soft-target CE hoặc `0.3\,CE(z,0)+0.7\,CE(z,2)` theo định nghĩa reduction phù hợp.

</details>

### Bài 2 — Cross-entropy với Mixup

Cho xác suất dự đoán `p=(0.6,0.3,0.1)` và target mềm `q=(0.7,0.3,0)`. Viết biểu thức CE và gradient theo logits. Không cần làm tròn logarit nếu không có máy tính.

<details>
<summary>Đáp án bài 2</summary>

`H(q,p)=-0.7\log0.6-0.3\log0.3`. Gradient theo logits của một mẫu là `p-q=(-0.1,0,0.1)`. Nếu loss là mean trên `B` mẫu, thành phần gradient của mẫu này được chia cho `B`.

</details>

### Bài 3 — Hệ số CutMix thực tế

Ảnh `32\times32` có một ô được yêu cầu `16\times16` nhưng ô nằm sát biên nên vùng thật được dán chỉ `12\times16`. Tính `\lambda_{\mathrm{eff}}` cho ảnh A và phần nhãn ảnh B.

<details>
<summary>Đáp án bài 3</summary>

Diện tích ảnh là `1024`, diện tích dán `192`. Tỷ lệ còn lại A là `1-192/1024=0.8125`; phần B là `192/1024=0.1875`. Không dùng `0.75` từ tỷ lệ ô lý tưởng.

</details>

### Bài 4 — Phân phối Beta

Giải thích ý nghĩa của `\alpha=0.2`, `\alpha=1` và `\alpha=4` trong `\operatorname{Beta}(\alpha,\alpha)`. Kỳ vọng lambda có thay đổi không?

<details>
<summary>Đáp án bài 4</summary>

`\alpha=0.2` đặt nhiều xác suất gần 0 và 1, thường mix gần một mẫu gốc. `\alpha=1` cho phân phối đều. `\alpha=4` tập trung gần 0.5, tạo nhiều tỷ lệ trộn gần ngang nhau. Cả ba đều có `\mathbb E[\lambda]=0.5` do tính đối xứng; khác nhau ở độ phân tán và cách tập trung xác suất.

</details>

### Bài 5 — CutMix với đối tượng nhỏ

Một ảnh lớp “chim” có con chim chỉ chiếm 3% pixel, vùng còn lại là trời. CutMix thay vùng đúng chứa con chim bằng vùng từ ảnh “máy bay”, nhưng chỉ thay 5% toàn ảnh. Theo nhãn diện tích, lớp “chim” được giữ 95%. Vì sao target ấy có thể sai về ngữ nghĩa? Nêu hai phương án xử lý.

<details>
<summary>Gợi ý đáp án bài 5</summary>

Chứng cứ cho lớp “chim” đã biến mất gần hết dù còn 95% pixel nền, nên tỷ lệ diện tích không phản ánh mức chứng cứ. Có thể giới hạn CutMix để không xóa hoàn toàn đối tượng theo bbox/mask (nếu có), dùng target vùng/instance phù hợp hoặc tắt CutMix đối với tác vụ có dấu hiệu cục bộ đặc biệt quan trọng. Kiểm chứng bằng validation per-class metrics.

</details>

### Bài 6 — Mixup âm thanh đa sự kiện

Hai clip có nhãn A = “tiếng còi” và B = “tiếng chó sủa”. Clip mới là waveform phát đồng thời hai nguồn. Bài toán cần phát hiện **sự hiện diện** của từng sự kiện. Có nên gán nhãn soft `(0.3,0.7)` chỉ vì biên độ trộn là 30:70? Giải thích.

<details>
<summary>Gợi ý đáp án bài 6</summary>

Không thể mặc nhiên. Nếu cả hai sự kiện vẫn hiện diện và còn nghe được, target hiện diện có thể là multi-hot `(1,1)`; ngưỡng audibility và độ tin cậy của chú giải cần quy định rõ. Tỷ lệ waveform không tương ứng trực tiếp với xác suất hiện diện hay cảm nhận âm lượng. Soft target chỉ hợp lý nếu objective được định nghĩa theo cường độ/tỷ lệ hoặc một mô hình nhãn cụ thể và được kiểm chứng.

</details>

### Bài 7 — Phân đoạn ảnh với CutMix

Hai ảnh cùng shape `(3,64,64)` có mask phân đoạn class-index `(64,64)`. Khi dán vùng `[y_1:y_2,x_1:x_2]` từ ảnh B lên ảnh A, cần làm gì với mask? Có được dùng chỉ một vector nhãn trộn theo diện tích không?

<details>
<summary>Đáp án bài 7</summary>

Cần copy đúng vùng mask từ B sang A, giữ mask A ở ngoài vùng. Kết quả có shape `(64,64)` chứa class index hợp lệ theo từng pixel. Không thay mask bằng một vector nhãn toàn ảnh nếu mục tiêu là dự đoán từng pixel. Cần thêm xử lý các instance, ignore regions hoặc ảnh bị che tùy tác vụ.

</details>

### Bài 8 — Mất cân bằng lớp

Nếu xác suất rút positive từ train là `0.05` và chọn hai mẫu độc lập ngẫu nhiên, tính xác suất cặp positive–positive, chỉ một positive và negative–negative. Vì sao Mixup không tự cân bằng lớp?

<details>
<summary>Đáp án bài 8</summary>

`P(+,+)=0.05^2=0.0025`, `P(\text{đúng một }+)=2\cdot0.05\cdot0.95=0.095`, `P(-,-)=0.95^2=0.9025`. Hơn 90% cặp là negative–negative. Khi cần ưu tiên positive phải thiết kế sampling/pairing/trọng số riêng và đánh giá ảnh hưởng precision–recall.

</details>

### Bài 9 — Kiểm tra pipeline PyTorch

Một người học viết:

```python
lam = 0.3
mixed_x = lam * images + (1-lam) * images[perm]
mixed_y = lam * labels + (1-lam) * labels[perm]
loss = torch.nn.CrossEntropyLoss()(model(mixed_x), mixed_y)
```

Trong đó `labels` là class ID kiểu `long`. Hãy nêu ít nhất hai vấn đề và viết lại loss đúng khi class weights bằng 1.

<details>
<summary>Đáp án bài 9</summary>

`mixed_y` là tensor số thực do trộn ID lớp, không phải class index hợp lệ hoặc phân phối xác suất shape `(B,C)`. Ngoài ra nội suy ID không có ý nghĩa ngữ nghĩa. Có thể dùng `loss = lam*F.cross_entropy(model(mixed_x),labels) + (1-lam)*F.cross_entropy(model(mixed_x),labels[perm])`, nhưng nên **chỉ forward một lần**: lưu `logits=model(mixed_x)` rồi tính hai CE trên cùng logits. Hoặc tạo one-hot/distribution `(B,C)` chuẩn và dùng soft-label CE.

</details>

### Bài 10 — Thiết kế thí nghiệm có kiểm soát

Một CNN có train accuracy 99% nhưng validation accuracy 83%. Người học bật đồng thời Mixup, CutMix, dropout và label smoothing, rồi thấy validation accuracy 85%, kết luận CutMix cải thiện 2 điểm phần trăm. Nhận định có hợp lệ không? Hãy đề xuất phép đối chiếu tốt hơn.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Chưa hợp lệ vì nhiều cơ chế được thay đổi cùng lúc, không biết thành phần nào gây cải thiện. Cần baseline cố định; thử riêng Mixup, riêng CutMix, riêng dropout và label smoothing hoặc một thiết kế ablation có kiểm soát, dùng cùng split, seed, kiến trúc, số bước và ngân sách tuning. Chọn hyperparameter/checkpoint trên validation, đánh giá test sau khi chốt; lặp nhiều seed để báo biến thiên. Đồng thời kiểm tra train/validation learning curves xem mô hình giảm overfit hay bắt đầu underfit.

</details>

## 17. Checklist áp dụng vào dự án AI_DEEP_LEARNING

- [ ] Đã xác định **đơn vị nhãn**: toàn ảnh, pixel, hộp đối tượng, token, sự kiện âm thanh, chuỗi hay đồ thị.
- [ ] Hai mẫu được phối hợp có shape/đơn vị/kênh/căn chỉnh phù hợp; phép trộn đầu vào không gây mâu thuẫn vật lý nghiêm trọng.
- [ ] Với Mixup, `\lambda\in[0,1]` và target được trộn dưới dạng **phân phối hoặc tensor mục tiêu thích hợp**, không phải trung bình ID lớp.
- [ ] Với CutMix, ảnh và vùng chú giải được xử lý đồng bộ; `\lambda_{\mathrm{eff}}` dùng diện tích thay **sau khi cắt biên** nếu đang dùng nhãn toàn ảnh theo diện tích.
- [ ] Hàm loss nhận đúng logits, target, dtype, shape, device, class weights và reduction.
- [ ] Mixup/CutMix được áp dụng **chỉ trên train**, sau khi đã tách nhóm/đối tượng/thời gian phù hợp.
- [ ] Ảnh trộn được kiểm tra trực quan, nhất là các lớp có đối tượng nhỏ hoặc chứng cứ cục bộ.
- [ ] Đã có baseline và có thể tách tác động Mixup/CutMix khỏi dropout, weight decay, label smoothing.
- [ ] Tuning `\alpha`, tần suất augmentation và pairing bằng validation; không dùng test để chọn.
- [ ] So sánh trên validation/test **không phối mẫu**, ghi accuracy/F1/PR/mIoU/MAE hoặc metric đúng mục tiêu và xem calibration nếu cần dự đoán xác suất.
- [ ] Kiểm soát số bước, batch size, learning rate, seed, ngân sách tuning và chi phí tính toán.
- [ ] Có cơ sở giữ lại hoặc loại bỏ phương pháp dựa trên **kết quả ngoài mẫu và giả định nhãn**, không chỉ dựa vào sự phổ biến của kỹ thuật.

## 18. Tổng kết

**Mixup** tạo đầu vào bằng **nội suy tuyến tính** và điều chuẩn mô hình thông qua **soft target**. **CutMix** dán một vùng từ mẫu thứ hai và thường phối hợp nhãn toàn ảnh theo **tỷ lệ diện tích thực tế**. Cả hai có thể giúp mô hình học biểu diễn ít phụ thuộc vào từng ví dụ gốc và tăng khả năng tổng quát hóa, nhưng **không bảo đảm** cải thiện mọi mạng hay mọi bộ dữ liệu.

Bài học cốt lõi của chương **Chuẩn hóa và điều chuẩn** là: phối hợp input chỉ đúng về mặt tính toán khi shape khớp; phối hợp **nhãn** còn đòi hỏi giả định ngữ nghĩa, cấu trúc và thống kê phù hợp. Với ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị của **AI_DEEP_LEARNING**, hãy xác định target thật, kiểm tra trường hợp vi phạm giả định, rồi quyết định Mixup hay CutMix bằng **thí nghiệm có kiểm soát trên validation và đánh giá test độc lập**.
