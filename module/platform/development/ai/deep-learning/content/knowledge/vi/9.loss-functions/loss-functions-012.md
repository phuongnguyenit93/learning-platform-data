# Kiểm tra reduction, mask, padding và độ ổn định khi tính loss

Hàm mất mát (*loss function*) không chỉ gồm công thức như cross-entropy hay mean squared error. Trong một hệ thống học sâu, kết quả huấn luyện còn phụ thuộc vào cách **gộp loss giữa các phần tử** (*reduction*), **loại những vị trí không hợp lệ** (*mask*), **xử lý padding** và **tránh tràn/thiếu độ chính xác số**. Chỉ một lỗi ở mẫu số hoặc chiều tensor cũng có thể khiến hai kiến trúc được so sánh trên thực tế đang tối ưu **hai mục tiêu khác nhau**.

Bài thuộc chương **Hàm mất mát** của module **AI_DEEP_LEARNING** — thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm.

Sau bài học, người học có thể:

- Phân biệt `reduction="none"`, `"sum"` và `"mean"`; giải thích ý nghĩa của mẫu số khi tính mean.
- Kết hợp loss với mask đúng shape, đúng kiểu dữ liệu và đúng đơn vị tổng hợp.
- Kiểm tra ảnh hưởng của padding, `ignore_index`, sequence length, horizon và trọng số mẫu/lớp.
- Chọn các API tính cross-entropy, binary cross-entropy và loss chuỗi một cách ổn định.
- Viết các phép thử bất biến trước padding và kiểm tra loss/gradient hữu hạn.
- Báo cáo rõ loss được tính **trên phần tử, trên chuỗi, trên truy vấn hay trên đồ thị** để so sánh thí nghiệm công bằng.

## 1. Xác định đơn vị tính loss trước khi viết công thức

Giả sử mỗi mẫu trong batch có một nhãn phân loại. Khi đó một quan sát có thể tạo một giá trị loss. Nhưng với các bài toán phức tạp:

| Bài toán | Đầu ra tiêu biểu | Đơn vị có loss | Đơn vị có thể cần mask |
|---|---|---|---|
| Phân loại ảnh | Logit `[B,C]` | Ảnh | Ảnh thiếu nhãn |
| Phân đoạn ảnh | Logit `[B,C,H,W]` | Pixel | Pixel vùng không gán nhãn hoặc vùng đệm |
| Dịch máy / language modeling | Logit `[B,T,C]` | Token đích | Token padding, token không được giám sát |
| Nhận dạng tiếng nói frame-level | Logit `[B,T,C]` | Frame/token | Frame đệm theo chiều dài bản ghi |
| Dự báo nhiều bước | Giá trị `[B,H,D]` | Horizon và biến dự báo | Thời điểm thiếu nhãn, biến không hợp lệ |
| Phân loại nút GNN | Logit `[N,C]` | Nút | Nút thuộc train split khi đang train |
| Xếp hạng | Điểm theo truy vấn và danh sách ứng viên | Cặp tài liệu/truy vấn/list | Ứng viên đệm; nhãn không quan sát |

Ở đây `B` là batch size; `T` số bước thời gian hoặc token; `C` số lớp; `H,W` kích thước ảnh (trong dự báo, `H` còn có thể ký hiệu **chân trời**); `D` số biến đầu ra; `N` số nút.

Một **mask của loss** trả lời “vị trí này có được tính vào mục tiêu huấn luyện không?”. Nó khác **attention mask**, thứ điều khiển những vị trí mà mô hình được phép chú ý; khác **mask của phép chia dữ liệu**, thứ quy định mẫu thuộc train, validation hay test.

## 2. Reduction: sum, mean và mẫu số thực sự

Cho `N` vị trí có loss riêng `\ell_1,\ldots,\ell_N`. Các cách gộp thông dụng là:

$$
L_{\mathrm{sum}}=\sum_{i=1}^{N}\ell_i,\qquad
L_{\mathrm{mean}}=\frac{1}{N}\sum_{i=1}^{N}\ell_i.
$$

Trong PyTorch:

- `reduction="none"`: trả loss chưa gộp, có các chiều tương ứng với những đơn vị được tính loss.
- `reduction="sum"`: cộng mọi phần tử loss của tập được đưa vào hàm.
- `reduction="mean"`: lấy trung bình theo quy tắc **cụ thể của từng API**, không mặc nhiên là chia cho batch size `B`.

**Ví dụ số.** Một batch có bốn loss thành phần `[0{,}2;\ 0{,}4;\ 0{,}8;\ 1{,}0]`:

$$
L_{\mathrm{sum}}=2{,}4,\qquad L_{\mathrm{mean}}=0{,}6.
$$

Trong một số hoàn cảnh, thay `mean` bằng `sum` sẽ nhân gradient theo một hệ số xấp xỉ bằng số phần tử được cộng. Vì vậy, giữ nguyên learning rate mà đổi reduction có thể làm tối ưu trở nên khác biệt đáng kể. Với optimizer thích ứng, thay đổi không nhất thiết tỷ lệ hoàn toàn với hệ số đó do trạng thái optimizer, weight decay và các chi tiết số học.

### 2.1. Mean trên phần tử hợp lệ

Đặt `m_i\in\{0,1\}` là mask nhị phân. Mean đúng trên vị trí hợp lệ là:

$$
L_{\mathrm{valid\ mean}}
=\frac{\sum_i m_i\ell_i}{\sum_i m_i},
\qquad \sum_i m_i>0.
$$

Không được lấy `\frac{1}{N}\sum_i m_i\ell_i` rồi gọi là “mean trên phần tử hợp lệ”: cách này chia cho **cả vị trí padding**, khiến giá trị loss và gradient co lại khi có nhiều padding.

Ví dụ, một chuỗi có ba vị trí hợp lệ với loss `[1,2,3]` và năm vị trí padding:

- Mean trên token hợp lệ: `(1+2+3)/3=2`.
- Mean trên cả tám ô sau khi nhân mask: `(1+2+3)/8=0{,}75`.

Hai công thức đang tối ưu các mục tiêu khác nhau. Việc thêm padding không được làm thay đổi loss nếu mô hình cho cùng dự đoán ở các vị trí hợp lệ và cách tổng hợp mong muốn là mean trên token thật.

### 2.2. Mean theo token hay mean theo chuỗi?

Giả sử batch có hai chuỗi:

- Chuỗi A gồm **2 token hợp lệ**, loss trung bình `1`.
- Chuỗi B gồm **8 token hợp lệ**, loss trung bình `3`.

**Token mean** cân mọi token như nhau:

$$
L_{\mathrm{token}}=\frac{2\cdot1+8\cdot3}{2+8}=2{,}6.
$$

**Sequence mean** cân hai chuỗi như nhau:

$$
L_{\mathrm{sequence}}=\frac{1+3}{2}=2.
$$

Không có một đáp án luôn đúng. Token mean phù hợp khi muốn mỗi token hợp lệ đóng góp ngang nhau; sequence mean phù hợp khi mỗi chuỗi hoặc mỗi người nói có trọng số ngang nhau. Phải chọn trước theo mục tiêu và áp dụng nhất quán khi so mô hình. Chuỗi có **0 token hợp lệ** cần được loại khỏi mẫu số sequence mean hoặc xử lý theo giao thức được quy định.

### 2.3. Weighted mean khác mean của loss nhân weight

Với trọng số `w_i\geq0` và mask `m_i`, một cách bình quân trọng số là:

$$
L_{\mathrm{weighted}}
=\frac{\sum_i m_iw_i\ell_i}
{\sum_i m_iw_i},
\qquad\sum_i m_iw_i>0.
$$

Nếu dùng `\frac1N\sum_i m_iw_i\ell_i`, trọng số vừa thay đổi **tầm quan trọng tương đối** vừa thay đổi **thang loss**. Điều đó có thể là chủ đích, nhưng cần nêu rõ. Một số API có định nghĩa riêng về `mean` khi nhận trọng số; hãy đọc đúng tài liệu của loss đang dùng.

Trong trường hợp `torch.nn.CrossEntropyLoss(weight=..., ignore_index=..., reduction="mean")` với **hard class-index targets** và không label smoothing, PyTorch chuẩn hóa tổng loss có trọng số bằng **tổng class weight của những target không bị ignore**, không phải chỉ số lượng target. Công thức này không nên suy rộng một cách máy móc cho soft targets, BCE hay các loss tùy biến.

## 3. Tạo mask đúng shape, dtype và ý nghĩa

### 3.1. Mask từ độ dài chuỗi

Cho độ dài thực của mỗi chuỗi là `\operatorname{lengths}=[3,1,4]` và `T_{\max}=4`. Một mask đúng có shape `[3,4]`:

```text
lengths = [3, 1, 4]
mask =
[[1, 1, 1, 0],
 [1, 0, 0, 0],
 [1, 1, 1, 1]]
```

Ví dụ PyTorch:

```python
import torch

lengths = torch.tensor([3, 1, 4])
T = 4
positions = torch.arange(T).unsqueeze(0)          # [1, T]
mask = positions < lengths.unsqueeze(1)           # [B, T], bool

print(mask)
assert mask.shape == (3, 4)
assert mask.sum().item() == 8
```

Mask dạng `bool` thuận tiện để biểu diễn hợp lệ/không hợp lệ; khi nhân loss dạng float, có thể ép `mask.to(loss.dtype)`. Chú ý thứ tự chiều: loss `[B,T,D]` muốn áp cùng mask cho mọi biến `D` có thể dùng `mask.unsqueeze(-1)` thành `[B,T,1]`.

**Cẩn thận broadcasting.** Nếu loss là `[B,T,D]` và mask là `[B,T,1]`, phép nhân được broadcast thành `[B,T,D]`. Nếu mong muốn mean trên **từng phần tử hợp lệ**, mẫu số phải tính cả `D` phần tử cho mỗi vị trí `[B,T]` (hoặc dùng mask đã broadcast thật sự). Chỉ chia cho `mask.sum()` khi mỗi vị trí thời gian được coi là **một đơn vị** có loss đã tổng hợp/trung bình theo `D` từ trước.

### 3.2. Tách mask và giá trị nhãn

Giá trị 0 có thể là nhãn hợp lệ: ví dụ doanh số bằng 0, pixel nền thuộc lớp 0, hoặc `negative` trong phân loại nhị phân. Vì vậy **không** tạo mask bằng `target != 0` trừ khi đặc tả dữ liệu nói rõ 0 thực sự là mã thiếu.

Thông thường nên có `target_mask` độc lập, hoặc dùng sentinel dành riêng như `ignore_index=-100` cho target class-index. Sentinel phải **nằm ngoài** miền nhãn hợp lệ và thống nhất trong toàn pipeline.

### 3.3. Mask trước hay sau khi tính loss?

Một sai lầm là nhân mask sau một phép toán có thể đã phát sinh `NaN`/`Inf`:

$$
0 \times \mathrm{NaN}=\mathrm{NaN}.
$$

Nếu ở vị trí không hợp lệ, biểu thức `\log(0)`, phép chia cho 0 hoặc toán tử không ổn định đã được thực thi, nhân 0 **không** loại được giá trị không hữu hạn. Cần loại bỏ/điền giá trị an toàn **trước phép toán nguy hiểm**, hoặc tính loss **chỉ tại chỉ số hợp lệ**, trong điều kiện phù hợp.

## 4. Padding trong phân loại token và language modeling

### 4.1. Cross-entropy và ignore_index

Ở bài toán dự đoán lớp trên từng token, logits có shape `[B,T,C]`. API `torch.nn.functional.cross_entropy` mong đợi chiều **lớp** đứng vị trí 1 trong tensor đầu vào `[N,C,\ldots]` hoặc logits đã trải phẳng thành `[B T,C]`. Target class-index phải có dạng số nguyên `long`, shape `[B,T]` hoặc `[B T]` tương ứng.

`ignore_index` khiến các vị trí target bằng sentinel không đóng góp vào tổng loss và không nhận gradient loss tại vị trí logit tương ứng. Với `reduction="mean"` và không có trọng số lớp, mẫu số là **số vị trí target không bị ignore**.

Ví dụ tự chứa:

```python
import torch
import torch.nn.functional as F

torch.manual_seed(12)
B, T, C = 2, 4, 5
pad_id = -100   # sentinel của target, KHÔNG phải lớp dự đoán

logits = torch.randn(B, T, C, requires_grad=True)
targets = torch.tensor([
    [1, 2, 0, pad_id],
    [3, pad_id, pad_id, pad_id],
], dtype=torch.long)

flat_logits = logits.reshape(-1, C)    # [B*T, C]
flat_targets = targets.reshape(-1)     # [B*T]

loss_builtin = F.cross_entropy(
    flat_logits, flat_targets,
    ignore_index=pad_id, reduction="mean"
)

# Đối chiếu với reduction=none và tổng hợp thủ công.
per_token_loss = F.cross_entropy(
    flat_logits, flat_targets,
    ignore_index=pad_id, reduction="none"
).reshape(B, T)

valid = (targets != pad_id)
loss_manual = per_token_loss[valid].mean()
torch.testing.assert_close(loss_builtin, loss_manual)

print("Valid token count:", valid.sum().item())  # 4
print("Mean loss:", loss_builtin.item())
loss_builtin.backward()
assert torch.all(logits.grad[~valid] == 0)
```

Ở đây có 4 vị trí hợp lệ, không phải 8. Nếu thay đổi logits ở 4 vị trí padding mà giữ logits token thật như cũ, loss không được thay đổi. Đây là phép kiểm tra quan trọng khi refactor pipeline dữ liệu văn bản.

**Lưu ý trọng số lớp:** nếu truyền `weight` vào `CrossEntropyLoss`, công thức bình quân có thể dùng tổng class weight của các nhãn còn hợp lệ như đã giải thích ở mục 2.3. Vì vậy `per_token_loss[valid].mean()` không nhất thiết bằng built-in weighted mean.

### 4.2. Dự đoán token tiếp theo: lệch một bước

Với một decoder tự hồi quy, loss thường được tính giữa logits tại vị trí `t` và **target tại vị trí `t+1`**. Nếu `input_ids` là chuỗi đã chuẩn bị sẵn và logits có cùng độ dài:

```python
# logits: [B, T, vocab_size]
# input_ids: [B, T], gồm token thật và PAD
# Chỉ áp dụng cho quy ước dữ liệu dùng dự đoán token tiếp theo.
shift_logits = logits[:, :-1, :].contiguous()
shift_targets = input_ids[:, 1:].contiguous()

shift_targets = shift_targets.masked_fill(
    shift_targets == pad_token_id, -100
)
loss = F.cross_entropy(
    shift_logits.reshape(-1, shift_logits.size(-1)),
    shift_targets.reshape(-1),
    ignore_index=-100,
)
```

Khối này minh họa **cách ghép tensor** chứ không chạy độc lập khi chưa khai báo `logits`, `input_ids` và `pad_token_id`. Trong từng thư viện, hãy kiểm tra mô hình có **tự shift labels nội bộ** hay không để tránh shift hai lần. Đồng thời, việc giữ hay bỏ loss trên các token như EOS, BOS, system prompt hoặc instruction prefix phải tuân theo mục tiêu huấn luyện, không chỉ dựa vào chúng có phải PAD hay không.

### 4.3. Attention mask không tự loại token padding khỏi loss

`attention_mask` ngăn bộ mã hóa/giải mã chú ý những vị trí bị cấm theo thiết kế. Nhưng nó **không tự bảo đảm** loss bỏ qua nhãn tại PAD. Một mô hình có thể nhận attention mask đúng nhưng vẫn tối ưu để dự đoán token PAD nếu target không được mask đúng.

Tương tự, loss bỏ PAD đúng chưa chắc forward xử lý PAD đúng: các phép pooling, convolution, positional encoding hoặc attention vẫn có thể bị ảnh hưởng bởi padding nếu model không che hoặc xử lý hợp lệ. Cần kiểm tra cả **đường forward** lẫn **đường tính loss**.

## 5. Masked regression: tránh mẫu số sai trong chuỗi thời gian

Đối với dự báo nhiều bước, `prediction` và `target` có thể có shape `[B,H,D]`. Không phải mọi vị trí đều có nhãn: một cảm biến ngắt kết nối, một horizon chưa đủ thời gian xác nhận hoặc một biến không được gán giá trị.

**Masked MSE** trên từng phần tử hợp lệ:

$$
L_{\mathrm{MSE}}
=
\frac{\sum_{b,h,d} m_{bhd}(\hat y_{bhd}-y_{bhd})^2}
{\sum_{b,h,d}m_{bhd}},\qquad \sum m_{bhd}>0.
$$

Với mục tiêu MAE, thay bình phương sai số bằng trị tuyệt đối. Với `HuberLoss(reduction="none")`, tính Huber từng vị trí rồi áp mask. **MSE, MAE và Huber có thang khác nhau**, không nên so trực tiếp số loss giữa chúng rồi kết luận mô hình nào dự đoán tốt hơn nếu không đánh giá cùng metric.

Ví dụ PyTorch kiểm tra mẫu số đã tính cả chiều `D`:

```python
import torch
import torch.nn.functional as F

torch.manual_seed(123)
B, H, D = 3, 4, 2
prediction = torch.randn(B, H, D, requires_grad=True)
target = torch.randn(B, H, D)

# 3 chuỗi với số horizon có nhãn lần lượt 4, 2 và 0.
lengths = torch.tensor([4, 2, 0])
valid_time = torch.arange(H)[None, :] < lengths[:, None]   # [B,H]
mask = valid_time.unsqueeze(-1).expand_as(target)          # [B,H,D]

unreduced = F.smooth_l1_loss(prediction, target, reduction="none")
masked = unreduced[mask]

if masked.numel() > 0:
    loss = masked.mean()
else:
    # Trả 0 có liên kết với prediction; tránh mean của tensor rỗng.
    loss = prediction.sum() * 0.0

print(mask.sum().item())       # 12 vị trí hợp lệ: (4+2)*2
print(loss.item())
loss.backward()
assert torch.isfinite(prediction.grad).all()
assert torch.all(prediction.grad[~mask] == 0)
```

Nếu một tensor `target` thật sự chứa `NaN` cho nhãn thiếu, phải **làm sạch/loại phần tử không hợp lệ trước khi tính loss**; ví dụ trên dùng target hữu hạn nên an toàn. Việc gán `target` thiếu thành 0 mà quên mask biến nhãn thiếu thành nhãn thực và làm méo mục tiêu.

### 5.1. Mean theo horizon hay theo series?

Với các series dài ngắn khác nhau, chọn rõ:

- Mean **mỗi điểm thời gian–biến hợp lệ**, ưu tiên series có nhiều nhãn hơn theo tổng số điểm.
- Mean **mỗi series**, lấy loss trung bình của từng series rồi trung bình các series có ít nhất một điểm hợp lệ.
- Mean **mỗi horizon**, muốn tất cả horizon có trọng số ngang nhau dù số nhãn sẵn có khác nhau.

Các mục tiêu này khác nhau khi dữ liệu thiếu không đồng đều. Nếu muốn hệ thống dự báo tốt ở horizon xa, có thể đặt trọng số riêng cho horizon, nhưng phải ghi cách chuẩn hóa trọng số. Một batch vô tình có nhiều padding không nên làm loss đổi thang nếu giao thức là mean trên phần tử hợp lệ.

## 6. Ảnh, âm thanh, đồ thị và xếp hạng: những mask dễ nhầm

### 6.1. Phân đoạn ảnh

Đối với semantic segmentation, logits thường có shape `[B,C,H,W]`, target class-index `[B,H,W]`. Nếu có những pixel không được gán nhãn, dùng `ignore_index` hợp lệ hoặc mask pixel tương ứng. **Lớp nền (background)** thường là một lớp thật và **không được tự động bỏ qua** chỉ vì nhãn bằng 0.

```python
import torch
import torch.nn.functional as F

logits = torch.randn(2, 3, 8, 8, requires_grad=True)  # 3 lớp
target = torch.randint(0, 3, (2, 8, 8))
target[:, :2, :] = 255  # vùng không có nhãn, sentinel ngoài [0, 2]

loss = F.cross_entropy(logits, target, ignore_index=255)
loss.backward()
print(float(loss))
```

Nếu kết hợp cross-entropy và Dice loss, cần định nghĩa cách **loại pixel invalid ở cả numerator và denominator của Dice**; `ignore_index` của CE không tự tác động tới hàm Dice tự viết. Với một ảnh không có pixel hợp lệ, tránh phép chia cho 0 và xác định cách bỏ ảnh khỏi thống kê.

### 6.2. Nhận dạng tiếng nói và CTC

Với mô hình frame-level, các frame đệm do batch chuỗi có độ dài không đều phải được loại khỏi loss nếu đó là bài toán có nhãn frame. Trong **Connectionist Temporal Classification (CTC)**, mục tiêu khác: CTC tổng hợp nhiều phép căn chỉnh từ frame sang chuỗi nhãn, sử dụng **độ dài đầu ra và độ dài nhãn**, chứ không phải áp cross-entropy từng frame.

Với `torch.nn.CTCLoss`:

- Đầu vào `log_probs` thông thường có shape `[T,B,C]` và phải ở dạng **log probability**, ví dụ tạo bằng `log_softmax(logits, dim=-1)`.
- `input_lengths` biểu thị số bước đầu ra hợp lệ của mỗi mẫu, **sau encoder hoặc phép giảm mẫu thời gian**, không phải độ dài âm thanh thô.
- `target_lengths` biểu thị số token nhãn thật cho mỗi chuỗi; token dùng làm `blank` của CTC không phải ký hiệu PAD tùy ý.
- `reduction="mean"` của CTC có quy tắc chuẩn hóa riêng (mức loss theo mẫu có liên quan đến độ dài target) rồi bình quân qua batch. Không mặc định bằng token mean của cross-entropy.
- `zero_infinity=True` giúp xử lý trường hợp loss vô cực/gradient liên quan do căn chỉnh bất khả thi, nhưng có thể **che lỗi độ dài hoặc nhãn** nếu dùng mà không kiểm tra.

Khi đánh giá WER/CER, nên tổng hợp số lỗi và số từ/ký tự tham chiếu theo giao thức, không suy ra rằng giảm CTC loss luôn làm WER giảm trên tập test.

### 6.3. Đồ thị

Với GNN phân loại nút, train mask xác định **những nút được dùng để tính supervised loss**:

```python
# logits: [num_nodes, num_classes]
# labels: [num_nodes] long
# train_mask: [num_nodes] bool; các biến do pipeline GNN cung cấp
if train_mask.any():
    loss = F.cross_entropy(logits[train_mask], labels[train_mask])
else:
    loss = logits.sum() * 0.0
```

Đây là khung minh họa; không chạy độc lập khi chưa có các tensor. Trong thiết lập *transductive*, mô hình có thể được phép dùng cấu trúc và đặc trưng nút test để truyền thông điệp; điều này **không** đồng nghĩa được dùng nhãn test trong loss. Với phân loại toàn đồ thị, đơn vị loss là đồ thị, không phải số nút.

### 6.4. Xếp hạng theo truy vấn

Một truy vấn có thể có 3 ứng viên, truy vấn khác có 30 ứng viên. Nếu padding các danh sách đến chiều dài chung rồi tính loss không mask, mô hình sẽ học từ những ứng viên giả. Với *listwise loss*, cần mask điểm logit của ứng viên PAD **trước phép softmax/logsumexp** theo định nghĩa loss, và bỏ các truy vấn không còn ứng viên hợp lệ.

Nếu đánh giá và tối ưu theo trung bình NDCG@K **trên truy vấn**, thì bình quân loss theo từng truy vấn thường là lựa chọn đáng xem xét, thay vì bình quân theo tổng số ứng viên toàn batch. Với *pairwise loss*, tập cặp hợp lệ có số lượng khác nhau theo truy vấn; chọn mean theo cặp hay mean theo truy vấn là hai mục tiêu khác nhau.

## 7. Ổn định số: từ logit đến cross-entropy

### 7.1. Tại sao softmax rồi log có thể gây lỗi?

Với vector logit `z\in\mathbb{R}^{C}`:

$$
p_k=\frac{e^{z_k}}{\sum_j e^{z_j}},\qquad
\operatorname{CE}(z,y)=-\log p_y.
$$

Nếu trực tiếp tính `e^{1000}` trong float32, số có thể tràn thành `Inf`. Nếu một xác suất rất nhỏ bị làm tròn thành 0 rồi mới tính log, ta có `\log(0)=-\infty`. Kết quả loss và gradient có thể trở thành `Inf` hoặc `NaN`.

Sử dụng **log-sum-exp** ổn định hơn:

$$
\log\sum_j e^{z_j}
=m+\log\sum_j e^{z_j-m},\qquad m=\max_j z_j.
$$

Do `z_j-m\le0`, các số mũ không tăng vô hạn do logit lớn. Cross-entropy có thể viết:

$$
\operatorname{CE}(z,y)=\log\sum_j e^{z_j}-z_y.
$$

Trong PyTorch, **truyền logits trực tiếp** cho `torch.nn.CrossEntropyLoss` hoặc `torch.nn.functional.cross_entropy`. Các hàm này sử dụng cách tính kết hợp ổn định (liên quan đến `log_softmax` và NLL), không cần `softmax` thủ công trước loss.

```python
import torch
import torch.nn.functional as F

logits = torch.tensor([[1000.0, 999.0, -1000.0]],
                      requires_grad=True)
label = torch.tensor([0])

loss = F.cross_entropy(logits, label)
loss.backward()
print("loss:", loss.item())           # giá trị hữu hạn, gần log(1 + e^-1)
print("finite loss:", torch.isfinite(loss).item())
print("finite grad:", torch.isfinite(logits.grad).all().item())
```

Nếu mô hình **đã trả về log-probabilities**, dùng `NLLLoss` theo chiều lớp thích hợp hoặc loss quy định rõ log-probs; không đẩy log-probabilities qua một bước xử lý xác suất tùy tiện vì dễ thay đổi mục tiêu.

### 7.2. Binary cross-entropy: dùng BCEWithLogitsLoss

Với nhãn nhị phân `y\in\{0,1\}` và logit `z`:

$$
\ell(z,y)=-y\log\sigma(z)-(1-y)\log(1-\sigma(z)).
$$

Công thức trực tiếp có thể mất ổn định khi `\sigma(z)` bị làm tròn về 0 hoặc 1. Dạng tính ổn định tương đương là:

$$
\ell(z,y)=\max(z,0)-zy+\log(1+e^{-|z|}).
$$

`BCEWithLogitsLoss` kết hợp sigmoid và BCE một cách ổn định. Dùng nó **với logits**, không truyền `sigmoid(logits)` vào vì như vậy sigmoid bị áp hai lần.

```python
import torch
import torch.nn.functional as F

logits = torch.tensor([1000.0, -1000.0, 0.0],
                      requires_grad=True)
targets = torch.tensor([1.0, 0.0, 1.0])

loss_parts = F.binary_cross_entropy_with_logits(
    logits, targets, reduction="none"
)
assert torch.isfinite(loss_parts).all()
loss = loss_parts.mean()
loss.backward()
assert torch.isfinite(logits.grad).all()
print(loss_parts.detach())
```

**Dạng bài toán phải khớp:**

- **Phân loại đa lớp loại trừ nhau:** `C` logit và target class-index, thường dùng cross-entropy.
- **Phân loại nhị phân với một logit:** BCE with logits là lựa chọn thông dụng.
- **Phân loại đa nhãn:** `C` logit độc lập với nhãn dạng `[B,C]`, thường dùng BCE with logits, có thể kèm mask nhãn thiếu.

`pos_weight` trong `BCEWithLogitsLoss` điều chỉnh mức đóng góp của phần nhãn dương theo công thức API, **không** tự động tính đúng weighted mean cho dữ liệu có PAD, và có thể ảnh hưởng đến calibration/điểm ngưỡng quyết định. Nếu vừa dùng `pos_weight` vừa mask nhãn thiếu, hãy kiểm tra chi tiết loss chưa gộp và mẫu số mong muốn.

### 7.3. Logarithm, division và epsilon

Trong các loss tự viết như Dice, KL divergence, contrastive loss hoặc hàm có `log`, phải biết miền xác định của toán tử:

- `log(p)` yêu cầu `p>0`; nếu có logit, ưu tiên biểu thức `log_softmax` hoặc `logsigmoid` thay vì ép xác suất rồi lấy log.
- Mẫu số bằng 0 có thể cần làm trơn bằng `\varepsilon` hoặc quy ước xử lý trường hợp tập hợp rỗng; lựa chọn `\varepsilon` ảnh hưởng loss và gradient.
- `clamp` quá mạnh có thể làm gradient bằng 0 ngoài miền giữ lại. Không dùng `clamp` như biện pháp che mọi `NaN` mà không hiểu nguyên nhân.
- Khi dùng mask với các giá trị thiếu, đừng nhân mask vào một loss đã chứa `NaN`; hãy lọc hay thay giá trị bằng biểu thức hợp lệ **trước** bước toán học không ổn định.

## 8. Các trường hợp biên: không có phần tử hợp lệ và loss đa thành phần

### 8.1. Batch toàn padding hoặc không có nhãn

Nếu `\sum_i m_i=0`, phép `\sum_i m_i\ell_i/\sum_i m_i` **không xác định**. Một số API với `mean` trên tập rỗng/toàn ignored có thể trả `NaN`; không nên giả định luôn nhận 0.

Các cách xử lý cần được quyết định theo mục tiêu:

1. **Bỏ batch** khi toàn bộ phần tử không có nhãn (và cân nhắc tính đồng bộ nếu huấn luyện phân tán).
2. **Trả loss bằng 0 có liên kết đồ thị**, chẳng hạn `logits.sum() * 0.0` nếu logits hữu hạn, để giữ giao diện autograd. Cách này không cung cấp tín hiệu học từ batch đó.
3. **Báo lỗi dữ liệu** nếu batch rỗng là điều không được phép theo đặc tả.

Không dùng `torch.tensor(0.0)` rời rạc như một thay thế mặc định cho loss trong vòng huấn luyện khi mã chờ `loss.backward()` liên kết với mô hình; tensor đó không có quan hệ với mô hình và có thể không hỗ trợ backward như kỳ vọng.

### 8.2. Multi-task loss: scale và mẫu số

Nếu mạng dự đoán đồng thời phân loại ảnh và hồi quy tọa độ, mục tiêu có thể là:

$$
L_{\mathrm{total}}
=\lambda_{\mathrm{cls}}L_{\mathrm{cls}}
+\lambda_{\mathrm{reg}}L_{\mathrm{reg}}.
$$

Trước khi chọn `\lambda`, mỗi loss phải có **mẫu số, mask và đơn vị thống nhất**. Nếu `L_{\mathrm{reg}}` đột ngột đổi từ mean theo điểm thành sum theo tất cả tọa độ, ý nghĩa của `\lambda_{\mathrm{reg}}` thay đổi.

Ghi riêng số phần tử hợp lệ của mỗi nhánh loss, số liệu chưa nhân trọng số và loss sau nhân trọng số. Nếu một task không có nhãn trong batch, không được tạo trung bình trên tensor rỗng rồi cộng kết quả `NaN` vào total loss.

## 9. Mixed precision, gradient accumulation và huấn luyện phân tán

### 9.1. Mixed precision

Khi train bằng `float16`/`bfloat16` với autocast, một số phép toán được thực hiện trong kiểu có độ chính xác khác. Loss lớn, logit cực trị hoặc phép chuẩn hóa thủ công có thể gây overflow/underflow. Nên:

- Ưu tiên các hàm loss có ổn định số được cung cấp bởi framework.
- Kiểm tra `torch.isfinite(logits)`, `torch.isfinite(loss)` và gradient sau backward khi debug; nếu không hữu hạn, tìm phép toán phát sinh đầu tiên.
- Với masked reductions tự viết nhạy số, có thể tính thành phần tổng hợp loss trong `float32` sau khi nhận giá trị đầu ra phù hợp, đồng thời xem xét hành vi của autocast.
- Nếu dùng gradient scaling cho `float16`, gradient được scale trong backward; khi clip hoặc đo norm thực cần unscale trước theo giao thức của scaler.

Không suy ra rằng `bfloat16` luôn an toàn hoặc gradient scaling luôn bắt buộc; các cấu hình phần cứng và phiên bản PyTorch có lựa chọn khác nhau. Phải kiểm tra số học thực tế và log điều kiện đo.

### 9.2. Gradient accumulation và mẫu số toàn bộ

Giả sử muốn một bước cập nhật tương đương **global mean trên tất cả token hợp lệ** của `K` microbatch:

$$
L_{\mathrm{global}}
=\frac{\sum_{k=1}^{K}S_k}{\sum_{k=1}^{K}N_k},
$$

trong đó `S_k` là **tổng loss hợp lệ** và `N_k` là số phần tử hợp lệ của microbatch `k`. Chỉ lấy `\frac1K\sum_k(S_k/N_k)` cho kết quả **mean của các microbatch mean**, không bằng global token mean nếu `N_k` khác nhau.

Để tích lũy gradient đúng theo global token mean, cần chia đóng góp từ mỗi microbatch theo **tổng `\sum_kN_k`** và bảo đảm việc chia loss/step của optimizer nhất quán. Trong trường hợp muốn mean mỗi chuỗi, bài toán mẫu số lại là số chuỗi đủ điều kiện, không phải tổng token.

### 9.3. Distributed data parallel

Trong DDP, mỗi worker/rank có thể có số token hợp lệ khác nhau vì sequence length khác nhau. Nếu mỗi rank tự tính `S_r/N_r` rồi gradient được bình quân giữa các rank, kết quả thường là **trung bình của các local token mean**, không phải global token mean:

$$
\underbrace{\frac1R\sum_{r=1}^{R}\frac{S_r}{N_r}}_
{\text{mean của local means}}
\quad\ne\quad
\underbrace{\frac{\sum_r S_r}{\sum_r N_r}}_
{\text{global token mean}}\quad\text{(nói chung)}.
$$

Muốn global mean cần tổng hợp đúng cả numerator và denominator (hoặc dùng phép chia/scaling tương đương), **có tính đến cơ chế DDP bình quân gradient**. Với DDP thông thường bình quân gradient qua `R` rank, có thể quy đổi local contribution trước backward cho phù hợp; không được vừa all-reduce tổng loss theo cách cắt graph vừa nhân thêm hệ số tùy tiện.

Nếu rank có batch toàn PAD, phải xử lý đồng bộ giữa các rank để tránh một rank bỏ backward trong khi rank khác chờ phép collective. Đây là một vấn đề thiết kế distributed training, không chỉ là lỗi `mean()`.

## 10. Bộ phép thử kiểm chứng loss trước thí nghiệm lớn

Thay vì tin rằng “loss giảm” là đủ, nên viết các **unit test trên tensor nhỏ**. Một loss đúng cần vượt qua các bất biến phù hợp với định nghĩa của nó.

### 10.1. Những điều kiện nên kiểm tra

| Phép thử | Cách thực hiện | Điều mong đợi |
|---|---|---|
| **Thêm padding không đổi loss** | Giữ logit/target ở token thật; thêm PAD được ignore | Token mean không đổi |
| **Logit ở PAD không ảnh hưởng loss** | Thay mạnh logit tại PAD rồi tính lại | Loss bằng nhau trong dung sai |
| **Gradient tại logit PAD bằng 0** | Backward trên logits đầu vào độc lập theo vị trí | Gradient tại vị trí ignored bằng 0 |
| **Reduction có mẫu số rõ** | So built-in mean với `sum/valid_count` ở tình huống phù hợp | Hai giá trị bằng nhau |
| **Weighted mean đúng định nghĩa** | Tạo 2–3 phần tử có weight khác nhau | Mẫu số phản ánh weighted mean dự định |
| **Batch toàn PAD** | Tất cả mask bằng 0 | Theo chính sách: bỏ batch, zero có đồ thị hoặc lỗi rõ ràng; không `NaN` âm thầm |
| **Ổn định trên logit cực trị** | Ví dụ logits `[1000,999,-1000]` | Loss và gradient hữu hạn |
| **Không học từ nhãn thiếu** | Đổi giá trị ở các vị trí thiếu mà vẫn giữ mask | Loss không đổi |
| **Phân loại và shape** | So shape target, logits, dtype | Không broadcast nhầm, không đổi loss do flatten sai |
| **Gradient hữu hạn** | Backward loss trên dữ liệu biên | Không có `NaN/Inf` ở tham số liên quan |

### 10.2. Kiểm thử bất biến trước padding bằng PyTorch

Đoạn mã sau kiểm tra rằng **thêm hai token padding** vào cuối một chuỗi không làm thay đổi `CrossEntropyLoss` với `ignore_index`; đây là kiểm thử đối với **loss trên logits được giữ nguyên**, chưa chứng minh forward của một Transformer không bị ảnh hưởng bởi padding.

```python
import torch
import torch.nn.functional as F

torch.manual_seed(2026)
C = 4
logits_original = torch.randn(1, 3, C)
target_original = torch.tensor([[1, 2, 0]])

logits_padded = torch.cat([
    logits_original,
    torch.tensor([[[100.0, -100.0, 50.0, 2.0],
                   [-800.0, 800.0, 0.0, 1.0]]])
], dim=1)
target_padded = torch.tensor([[1, 2, 0, -100, -100]])

def token_ce(logits, target):
    return F.cross_entropy(
        logits.reshape(-1, logits.size(-1)),
        target.reshape(-1),
        ignore_index=-100,
        reduction="mean",
    )

loss_a = token_ce(logits_original, target_original)
loss_b = token_ce(logits_padded, target_padded)
torch.testing.assert_close(loss_a, loss_b, atol=1e-7, rtol=1e-7)

# Kiểm tra gradient trên tensor logits đầu vào.
logits_padded = logits_padded.detach().requires_grad_(True)
token_ce(logits_padded, target_padded).backward()
assert torch.all(logits_padded.grad[:, 3:, :] == 0)
print("PASS padding invariance; loss:", loss_a.item())
```

Nếu không đặt `ignore_index`, hai token PAD được truyền dưới dạng `-100` sẽ không phải nhãn lớp hợp lệ của CE và gây lỗi, thay vì âm thầm tính đúng. Với một sentinel nằm trong `[0,C-1]`, kết quả thậm chí có thể tính được nhưng sai mục tiêu; đó là lý do cần kiểm tra mã PAD riêng.

### 10.3. Kiểm thử loss và gradient không hữu hạn

```python
import torch

def assert_finite_loss_and_grads(model, loss):
    assert torch.isfinite(loss).all(), "Loss có NaN hoặc Inf"
    loss.backward()
    for name, param in model.named_parameters():
        if param.grad is not None:
            assert torch.isfinite(param.grad).all(), (
                f"Gradient không hữu hạn ở tham số {name}"
            )

# Hàm là tiện ích để dùng trong vòng debug;
# model và loss phải được tạo trước khi gọi.
```

Việc gradient hữu hạn trên một batch **không** bảo đảm ổn định lâu dài. Nên theo dõi thêm loss, gradient norm, tỷ lệ clipping và validation metric qua nhiều bước với nhiều batch đại diện.

## 11. Quy trình debug khi loss sai hoặc huấn luyện bất ổn

Khi loss đột ngột nhỏ hơn kỳ vọng, bằng 0 thường xuyên, không giảm hoặc ra `NaN`:

1. **Xác nhận định nghĩa nhiệm vụ:** phân loại đa lớp/đa nhãn, hồi quy, dự báo, CTC, ranking hay tổ hợp nhiều loss. Xác nhận logits/probabilities/log-probabilities đầu vào đúng theo API.
2. **In shape và dtype:** logits, target, mask, class dimension, loss unreduced; kiểm tra flatten/permute không đảo nhầm thứ tự.
3. **Đếm vị trí hợp lệ:** tổng số token/pixel/node/truy vấn, tỷ lệ padding và từng mẫu có bao nhiêu nhãn.
4. **So các kiểu reduction:** tính `none`, tổng có mask, mẫu số dự định và so với built-in mean khi hợp lệ.
5. **Thử batch rất nhỏ tính tay:** 2–3 phần tử đủ để biết một nhãn ignored, một nhãn thật và một weight khác nhau ảnh hưởng gì.
6. **Kiểm tra ngẫu nhiên/không hữu hạn:** logit cực trị, loss trước mask, gradient trước clipping, dữ liệu có `NaN`, giá trị `-Inf` dùng làm attention mask.
7. **Kiểm tra invariance:** thêm padding, đổi logits ở padding, đổi nhãn thiếu, thay batch size/microbatch theo định nghĩa mục tiêu.
8. **Giữ nguyên giao thức validation/test:** không chọn reduction khác chỉ vì đường loss đẹp hơn; báo metric ngoài mẫu đúng đơn vị.

### 11.1. Một mẫu nhật ký loss cho mỗi bước

```text
step: 140
task: token-classification
logits_shape: [16, 128, 12]
target_shape: [16, 128]
target_dtype: torch.int64
ignore_index: -100
valid_token_count: ...     # tính thật sau mask
total_token_slots: 2048
reduction: mean over valid class targets
class_weight: none
sum_unreduced_loss: ...
mean_loss: ...
finite_logits: ...
finite_loss: ...
grad_norm_pre_clip: ...
```

Những dấu `...` là vị trí điền **số đo thật**, không phải kết quả từ một thí nghiệm đã thực hiện. Nếu đổi sang phân đoạn ảnh, đổi `valid_token_count` thành `valid_pixel_count` và ghi chuẩn hóa tương ứng. Với bài toán xếp hạng, ghi số truy vấn và số ứng viên/cặp hợp lệ.

## 12. Các lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Nhân mask rồi dùng `loss.mean()` | Padding vẫn nằm trong mẫu số | Chia cho số phần tử thực hợp lệ hoặc dùng indexing hợp lệ |
| Dùng `target != 0` làm mask | Bỏ cả nhãn 0 hợp lệ | Có mask riêng hoặc sentinel ngoài miền nhãn |
| Tin attention mask đã tự xử lý target PAD | CE vẫn có thể tính trên PAD | Cấu hình `ignore_index`/target mask cho loss |
| Truyền `[B,T,C]` trực tiếp vào CE mà không xét chiều lớp | CE xem `T` là số lớp theo quy ước `[N,C,*]` | Chuyển `[B,C,T]` hoặc flatten `[B*T,C]` |
| Dùng `reduction="mean"` nhưng không kiểm tra class weight | Mẫu số khác số token hợp lệ | Đọc định nghĩa API; kiểm tra tay trên batch nhỏ |
| Tính BCE trên `sigmoid(logits)` rồi lại dùng `BCEWithLogitsLoss` | Sigmoid hai lần, sai mục tiêu | Truyền logits trực tiếp |
| Tính `softmax` rồi `log` thủ công | Overflow/underflow, NaN | Dùng `CrossEntropyLoss`, `log_softmax`, `logsumexp` |
| Mask sau biểu thức đã tạo `NaN` | `0*NaN` vẫn là `NaN` | Lọc hoặc xử lý giá trị invalid trước phép toán |
| Cho mọi sample cùng weight sau khi gộp sum, nhưng báo là weighted mean | Thang gradient không như dự kiến | Ghi numerator, denominator và quy tắc weighting |
| Bỏ qua trường hợp all-masked | Mean trên tập rỗng thành NaN | Xác định chính sách và guard mẫu số |
| Trung bình local loss trong DDP dù số token mỗi rank khác nhau | Lệch khỏi global token mean | Tổng hợp đúng theo đơn vị mục tiêu, xét gradient averaging |
| Dùng nhiều microbatch rồi trung bình các mean | Trọng số microbatch bằng nhau thay vì token bằng nhau | Chia theo tổng valid count hoặc chủ ý chọn microbatch mean |
| Với segmentation, bỏ cả pixel background = 0 | Mất một lớp hợp lệ | Phân biệt background và unlabeled sentinel |
| CTC dùng độ dài input trước subsampling | Loss/định tuyến CTC sai | Tính lại input_lengths sau encoder |
| Xét loss train mà không báo metric ngoài mẫu | Không biết tác động thực của thay đổi | Ghi metric validation/test, cùng giao thức |

## 13. Bài luyện tập tự đối chiếu

Hãy nêu **đơn vị gộp**, **mẫu số** và **điều kiện để kết luận đúng**:

1. Một batch có hai chuỗi: A gồm 2 token thật với loss `[1,1]`; B gồm 3 token thật với loss `[2,3,4]`. Tính token mean và sequence mean.
2. Mảng loss đã được mask thành `[1,0,3,0]`, trong đó hai số 0 do PAD. Giá trị `loss.mean()` có đúng là masked mean không? Tính masked mean.
3. Với `B=2`, `T=3`, `D=4` và mask theo `[B,T]` có 4 thời điểm hợp lệ, nếu loss Huber tính từng phần tử `[B,T,D]` thì có bao nhiêu **phần tử** hợp lệ?
4. Khi target của segmentation là `[0,1,255]`, có ba lớp thật `0,1,2` và sentinel unlabeled `255`, những pixel nào phải được tính CE?
5. Hai GPU có lần lượt 100 và 20 token hợp lệ, local CE mean lần lượt 1 và 3. Mean của hai local mean và global token mean bằng bao nhiêu?
6. Vì sao `F.cross_entropy(F.softmax(logits, dim=-1), target)` không phải cách dùng thích hợp để tính cross-entropy từ logits?
7. Trong bài toán nhị phân, tại sao dùng `BCEWithLogitsLoss` trên logit `1000` ổn định hơn `-log(sigmoid(1000))`?
8. Một batch gồm toàn token `-100` được đưa vào CE với `ignore_index=-100`. Cần kiểm tra gì trước khi dùng loss để backward?
9. Thêm 10 vị trí PAD vào cuối câu làm loss token mean giảm đi một nửa, dù logit của các token thật giống hệt. Hãy nêu lỗi nhiều khả năng nhất.
10. Với GNN transductive, train mask chỉ giữ 30% nút có nhãn để tính loss, trong khi adjacency chứa cả nút test. Có chắc là rò rỉ không? Điều kiện nào phải được nêu rõ?

<details>
<summary>Gợi ý lời giải</summary>

1. Tổng loss bằng `1+1+2+3+4=11`, có 5 token: token mean `11/5=2{,}2`. Trung bình A = 1, B = 3; sequence mean `(1+3)/2=2`.
2. `loss.mean()=(1+0+3+0)/4=1` là mean cả ô padding đã được nhân 0. Masked mean thực = `(1+3)/2=2`.
3. Có `4\times4=16` phần tử hợp lệ, nếu mọi biến ở một thời điểm đều có nhãn. Nếu từng biến có mask riêng, phải đếm trực tiếp mask ở `[B,T,D]`.
4. Pixel có nhãn 0 và 1 phải đóng góp loss; chỉ pixel 255 bị ignore. Nền = 0 vẫn là lớp hợp lệ.
5. Mean local means `(1+3)/2=2`; global token mean `(100\cdot1+20\cdot3)/(100+20)=160/120=1{,}333\ldots`. Khác nhau vì số token mỗi rank khác.
6. `cross_entropy` của PyTorch mong **logits**, nội bộ xử lý log-softmax ổn định; truyền kết quả softmax biến giá trị đầu vào thành “logits mới” và thay đổi loss/gradient.
7. Với logit lớn, sigmoid tính riêng có thể làm tròn thành 1; phép `log(1-\sigma(z))` cho nhãn âm có thể dẫn tới `\log(0)`, còn công thức gộp BCE-with-logits ổn định. Với nhãn dương và logit `1000` loss gần 0 nhưng vẫn có cách tính hữu hạn.
8. Không có vị trí hợp lệ; phải theo chính sách bỏ batch/trả 0 có liên kết đồ thị/báo lỗi. Không lấy mean trên tập rỗng và không mặc định built-in luôn cho 0.
9. Mẫu số nhiều khả năng vẫn tính **toàn bộ số vị trí** sau khi nhân mask. Cần chia cho valid count hoặc dùng built-in ignore_index đúng cách.
10. Không chắc. Trong giao thức transductive có thể cho phép cấu trúc/feature nút test xuất hiện; **nhãn test** không được tham gia supervised train loss hay chọn mô hình. Nếu mục tiêu là suy luận trên đồ thị/nút chưa từng thấy, cần giao thức inductive khác.

</details>

**Ghi nhớ:** Muốn tin vào giá trị loss, phải biết chính xác **phần tử nào đóng góp**, **mẫu số được lấy từ đâu**, **vị trí PAD có bị loại khỏi cả loss lẫn phép gộp không**, và **phép tính có ổn định trước giá trị cực trị không**. Một hàm mất mát được kiểm thử kỹ giúp mọi thí nghiệm so sánh kiến trúc, cách học biểu diễn và tối ưu có cơ sở đáng tin cậy hơn.
