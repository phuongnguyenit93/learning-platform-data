# Các dạng học có giám sát, không giám sát, tự giám sát và tăng cường

Trong **AI_DEEP_LEARNING**, mục tiêu là **thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm**. Trước khi chọn CNN, Transformer, mạng hồi tiếp hay mạng nơ-ron đồ thị (GNN), cần trả lời câu hỏi quan trọng hơn: **mô hình nhận được tín hiệu nào để biết mình đang học đúng?**

Bốn dạng học được dùng nhiều nhất là **học có giám sát** (*supervised learning*), **học không giám sát** (*unsupervised learning*), **học tự giám sát** (*self-supervised learning*) và **học tăng cường** (*reinforcement learning*, RL). Sự phân biệt chủ yếu nằm ở **nguồn tín hiệu huấn luyện và mục tiêu tối ưu**, không nằm ở tên kiến trúc. Cùng một Transformer có thể được tiền huấn luyện bằng mục tiêu tự giám sát, tinh chỉnh trên dữ liệu có nhãn, rồi tiếp tục tối ưu theo tín hiệu thưởng khi giải quyết một bài toán ra quyết định.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định dữ liệu, tín hiệu phản hồi, hàm mất mát hoặc mục tiêu tối ưu của từng dạng học.
2. Phân biệt rõ học không giám sát, tự giám sát, bán giám sát và học tăng cường trong những trường hợp dễ nhầm lẫn.
3. Đề xuất cách dùng mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị theo nguồn dữ liệu thực có.
4. Thiết kế thí nghiệm có cách chia dữ liệu, baseline và chỉ số đánh giá phù hợp, tránh rò rỉ dữ liệu và so sánh khập khiễng.

## 1. Bản đồ các nguồn tín hiệu học

Ký hiệu \(x\) là đầu vào (ảnh, tín hiệu âm thanh, câu văn, dãy giá trị cảm biến hoặc đồ thị), \(y\) là nhãn đích do con người hoặc quy trình bên ngoài cung cấp, \(f_\theta\) là mô hình có tham số \(\theta\). Khi học có giám sát, ta thường có tập \(D_L=\{(x_i,y_i)\}_{i=1}^{n}\); khi không có nhãn, ta có \(D_U=\{x_i\}_{i=1}^{m}\). Trong học tăng cường, dữ liệu xuất hiện dưới dạng chuỗi tương tác, ví dụ \((s_t,a_t,r_{t+1},s_{t+1})\), với trạng thái \(s_t\), hành động \(a_t\) và phần thưởng \(r_{t+1}\).

| Dạng học | Tín hiệu dùng để cập nhật mô hình | Câu hỏi mô hình giải quyết | Ví dụ | Cách kiểm chứng tiêu biểu |
|---|---|---|---|---|
| **Có giám sát** | Nhãn đích \(y\) ứng với từng mẫu \(x\) | Dự đoán đúng nhãn/giá trị đã định nghĩa? | Phân loại ảnh lỗi sản phẩm từ ảnh đã gán nhãn | Accuracy, macro-F1, MAE, IoU tùy bài toán |
| **Không giám sát** | Cấu trúc và quy luật trong \(x\), không cần nhãn đích bên ngoài | Dữ liệu có nhóm, cấu trúc ẩn hoặc mẫu bất thường nào? | Gom cụm biểu diễn âm thanh, phát hiện bất thường cảm biến | Chất lượng cụm, lỗi tái tạo, đánh giá tác vụ ứng dụng |
| **Tự giám sát** | Mục tiêu được tạo **từ chính dữ liệu đầu vào** | Học biểu diễn hữu ích bằng cách dự đoán phần bị che, phần tiếp theo hoặc quan hệ giữa các biến thể? | Dự đoán token bị che; đối chiếu hai phiên bản biến đổi của cùng ảnh | Chất lượng tác vụ tiền huấn luyện **và** linear probe/fine-tuning |
| **Tăng cường** | Phần thưởng từ tương tác với môi trường qua nhiều bước | Chọn chuỗi hành động nào mang lại lợi ích dài hạn? | Robot chọn đường đi, nhận thưởng khi hoàn thành và bị phạt khi va chạm | Return theo episode, tỷ lệ thành công, an toàn, hiệu quả mẫu |

```mermaid
flowchart TD
    A["Xác định bài toán và dữ liệu"] --> B{"Nguồn phản hồi chính?"}
    B -->|"Nhãn đích bên ngoài"| C["Có giám sát: học ánh xạ x → y"]
    B -->|"Dữ liệu không gắn nhãn"| D{"Định nghĩa mục tiêu thế nào?"}
    D -->|"Khám phá cấu trúc, nhóm, tái tạo"| E["Không giám sát"]
    D -->|"Tự tạo nhiệm vụ dự đoán từ x"| F["Tự giám sát"]
    B -->|"Hành động và phần thưởng"| G["Tăng cường: học chính sách hành động"]
```

Sơ đồ là cách **định hướng thực hành**, không phải cách chia tuyệt đối. Nhiều tài liệu xem tự giám sát là một nhánh rộng của học không cần nhãn; việc tách riêng giúp làm rõ **nhiệm vụ dự đoán do dữ liệu tự cung cấp**. Một hệ thống thực tế cũng có thể kết hợp nhiều dạng học theo các giai đoạn.

## 2. Học có giám sát: học từ cặp đầu vào và nhãn

### 2.1. Cơ chế

Với dữ liệu \(D_L=\{(x_i,y_i)\}\), mạng \(f_\theta(x)\) đưa ra dự đoán \(\hat y\). Thuật toán cập nhật tham số để giảm sai khác giữa dự đoán và nhãn đã biết:

\[
\theta^*=\arg\min_\theta \frac{1}{n}\sum_{i=1}^{n} \mathcal L\big(f_\theta(x_i),y_i\big).
\]

- **Phân loại**: dự đoán nhãn rời rạc như loại thiết bị lỗi, chủ đề văn bản. Thường dùng *cross-entropy* cho logits của các lớp loại trừ nhau.
- **Hồi quy**: dự đoán số thực như nhiệt độ tương lai hay mức tiêu thụ điện; thường dùng MAE, MSE hoặc Huber loss.
- **Dự đoán có cấu trúc**: phân đoạn ảnh theo pixel, nhận dạng chuỗi âm thanh thành văn bản, gán nhãn thực thể trong câu, phân loại nút/cạnh trong đồ thị. Cần thiết kế nhãn và loss theo cấu trúc đầu ra.

Với phân loại nhiều lớp, *cross-entropy* trung bình có thể viết:

\[
\mathcal L_{CE}=-\frac1n\sum_{i=1}^{n}\log p_\theta(y_i\mid x_i).
\]

Nhãn chính xác, đầy đủ và nhất quán rất quan trọng. Mô hình có thể học rất tốt trên tập huấn luyện nhưng thất bại khi dữ liệu thực khác phân phối, khi lớp hiếm không được đại diện hoặc khi nhãn được gán thiếu chính xác.

### 2.2. Ví dụ PyTorch: huấn luyện bộ phân loại ảnh

Giả sử `x` là một batch 32 ảnh xám kích thước `28 × 28` đã được chuẩn hóa, còn `y` là 32 chỉ số lớp nguyên từ 0 đến 9. Đây là một bước huấn luyện minh họa; dữ liệu thực được lấy từ `DataLoader`.

```python
import torch
from torch import nn
from torch.nn import functional as F

model = nn.Sequential(
    nn.Flatten(),
    nn.Linear(28 * 28, 128),
    nn.ReLU(),
    nn.Linear(128, 10),
)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

# x.shape == (32, 1, 28, 28), y.shape == (32,)
# y.dtype == torch.long; y chứa nhãn lớp, không phải one-hot.
model.train()
logits = model(x)                    # (32, 10)
loss = F.cross_entropy(logits, y)   # Nhận trực tiếp logits
optimizer.zero_grad()
loss.backward()
optimizer.step()
```

Trong bài toán ảnh thực, CNN hoặc Vision Transformer thường phù hợp hơn MLP đơn giản này vì khai thác cấu trúc không gian. Tuy nhiên, **quy trình giám sát vẫn là dự đoán — so với nhãn — lan truyền ngược — cập nhật tham số**. Không áp dụng `softmax` trước `F.cross_entropy`: hàm này đã xử lý logits theo cách ổn định số.

### 2.3. Đánh giá đúng

Tách **train / validation / test** trước khi chuẩn hóa dựa trên thống kê dữ liệu; chỉ *fit* các tham số chuẩn hóa trên train. Dùng validation để chọn siêu tham số và checkpoint, dùng test để ước lượng chất lượng sau cùng. Nếu nhiều ảnh/cửa sổ thời gian thuộc cùng một người, máy hoặc phiên ghi, phải cân nhắc chia theo **nhóm** hoặc **thời điểm** để các mẫu gần như trùng nhau không xuất hiện ở cả train lẫn test.

Chọn metric dựa trên chi phí sai lầm: `accuracy` có thể che giấu lỗi ở lớp hiếm; `macro-F1` cho mỗi lớp trọng số ngang nhau; `precision` và `recall` cần xem riêng khi nhầm lẫn có hậu quả khác nhau. Với hồi quy, xét thêm MAE/RMSE và sai số ở các khoảng giá trị quan trọng.

## 3. Học không giám sát: khám phá cấu trúc của dữ liệu

### 3.1. Cơ chế và các họ bài toán

Trong học không giám sát, tập huấn luyện không cung cấp nhãn đích bên ngoài \(y_i\). Ta tìm cách mô tả phân phối hoặc cấu trúc của \(x\):

- **Gom cụm**: nhóm các mẫu tương tự nhau; ví dụ nhóm đoạn âm thanh theo đặc trưng hoặc nhóm văn bản theo chủ đề. K-means là thuật toán không giám sát, **không tự nó là mạng nơ-ron sâu**. Có thể dùng embedding do mạng sâu tạo ra rồi mới gom cụm.
- **Giảm chiều/học biểu diễn**: dùng encoder ánh xạ đầu vào sang vector \(z=f_\theta(x)\) gọn hơn, giữ các thuộc tính hữu ích.
- **Tái tạo và mô hình hóa phân phối**: autoencoder, variational autoencoder (VAE) hoặc mô hình sinh nhằm học phân phối dữ liệu. Autoencoder cơ bản học tái tạo đầu vào qua nút thắt biểu diễn.
- **Phát hiện bất thường**: ước lượng mức độ khác biệt so với hoạt động quen thuộc; ví dụ các đợt rung bất thường của máy, với điều kiện dữ liệu huấn luyện phản ánh hành vi thông thường.

Với autoencoder gồm encoder \(f_\theta\) và decoder \(g_\phi\), ta có \(z=f_\theta(x)\), \(\hat x=g_\phi(z)\), và một loss đơn giản cho đặc trưng số đã đưa về thang phù hợp:

\[
\mathcal L_{recon}=\frac1n\sum_{i=1}^{n}\left\|x_i-g_\phi(f_\theta(x_i))\right\|_2^2.
\]

```python
# x là tensor chứa dữ liệu số đã chuẩn hóa, ví dụ các cửa sổ cảm biến.
z = encoder(x)
x_reconstructed = decoder(z)
loss = F.mse_loss(x_reconstructed, x)
```

Không phải cứ tái tạo tốt là biểu diễn có ý nghĩa: một autoencoder có năng lực quá lớn có thể học phép sao chép gần như đồng nhất. Ta thường cần bottleneck, regularization, hạn chế nhiễu hoặc đánh giá biểu diễn trên tác vụ thực. Khi phát hiện bất thường bằng lỗi tái tạo, **lỗi lớn chỉ là dấu hiệu để xem xét**, không mặc nhiên chứng minh một sự cố cụ thể; dữ liệu bình thường mới cũng có thể gây lỗi lớn.

### 3.2. Đánh giá khi không có nhãn

Không thể tính `accuracy` phân loại nếu bài toán không định nghĩa lớp đích. Chỉ số phân cụm nội tại như *silhouette score* đo sự tách biệt theo một khoảng cách được chọn, nhưng chưa bảo đảm các cụm có ý nghĩa nghiệp vụ. Với mô hình sinh, cần xem metric phù hợp loại dữ liệu và đánh giá chất lượng mẫu. Với embedding, có thể đánh giá bằng nhiệm vụ truy hồi, gom nhóm hoặc một bộ nhãn nhỏ **chỉ dùng cho đánh giá bên ngoài**.

Nếu lấy nhãn ngoài để điều chỉnh quá trình huấn luyện hoặc chọn embedding theo chính bộ nhãn đó, quy trình đã bổ sung giám sát ở mức nào đó; cần mô tả trung thực khi báo cáo thực nghiệm.

## 4. Học tự giám sát: tạo nhiệm vụ học từ dữ liệu chưa gán nhãn

### 4.1. Tại sao cần tự giám sát?

Gán nhãn thủ công cho hàng triệu ảnh, giờ âm thanh, đoạn văn hoặc đồ thị thường tốn kém. Học tự giám sát (**SSL**) lấy tín hiệu có sẵn trong dữ liệu để dựng một **nhiệm vụ tiền huấn luyện** (*pretext task*). Mạng phải dự đoán phần bị ẩn, phần tiếp theo hoặc quan hệ giữa các phiên bản của cùng mẫu; nhờ vậy, nó học biểu diễn \(z=f_\theta(x)\) trước khi có nhiều nhãn cho nhiệm vụ cuối.

Ví dụ các mục tiêu phổ biến:

1. **Dự đoán phần bị che (*masked modeling*)**: che một số token văn bản, patch ảnh, đoạn phổ âm hoặc bước thời gian rồi yêu cầu mô hình khôi phục phần đã che.
2. **Dự đoán phần tiếp theo (*autoregressive prediction*)**: dự đoán token kế tiếp từ ngữ cảnh trước; mục tiêu lấy từ chính chuỗi văn bản.
3. **Học tương phản (*contrastive learning*)**: tạo hai phép biến đổi phù hợp của cùng mẫu làm cặp dương, đồng thời học cách phân biệt chúng với các mẫu khác (khi phương pháp có sử dụng cặp âm).
4. **Tiên đoán quan hệ trong đồ thị**: dự đoán đặc trưng nút bị che, hoặc cấu trúc cạnh được giữ lại làm mục tiêu. Khi đánh giá dự đoán cạnh, phải tách cạnh đánh giá khỏi thông tin đầu vào để tránh rò rỉ.

Một mục tiêu tự giám sát có thể viết khái quát là:

\[
\mathcal L_{SSL}=\mathbb E_{x\sim D_U,\,t\sim\mathcal T}
\left[\ell\big(h_\theta(t(x)),\;q(x,t)\big)\right],
\]

trong đó \(t\) là phép tạo đầu vào cho nhiệm vụ, \(q(x,t)\) là đích tự suy ra từ dữ liệu và \(h_\theta\) là mô hình dự đoán. **Đích huấn luyện được sinh tự động** không có nghĩa là độ chính xác của nó tương đương nhãn con người: chất lượng biểu diễn còn phụ thuộc mạnh vào nhiệm vụ tiền huấn luyện và các phép biến đổi dữ liệu.

### 4.2. Ví dụ: học biểu diễn bằng che đoạn chuỗi thời gian

Giả sử `x` có kích thước `(batch, time_steps, channels)` và đã được chuẩn hóa. Mạng nhận chuỗi đã che rồi dự đoán giá trị gốc tại các vị trí bị che:

```python
# Pseudocode gần với PyTorch; model trả về tensor cùng shape với x.
mask = torch.rand(x.shape[:2], device=x.device) < 0.15
mask = mask.unsqueeze(-1).expand_as(x)
x_masked = x.masked_fill(mask, 0.0)
prediction = model(x_masked)

if mask.any():
    loss = F.mse_loss(prediction[mask], x[mask])
    # loss.backward(); optimizer.step() ở bước huấn luyện thực.
```

Ở đây, **giá trị chuỗi gốc** chính là đích học; ta không cần nhãn “máy lỗi” hay “máy bình thường”. Mặt nạ và cách thay giá trị bị che phải được thiết kế để mô hình không nhìn thấy đáp án qua đường vòng. Cần bảo đảm các phép biến đổi phù hợp ngữ nghĩa: đảo thời gian tùy tiện có thể phá quan hệ nhân quả; lật ảnh chữ số có thể làm đổi nhãn ngầm; cắt subgraph có thể xóa liên kết thiết yếu.

### 4.3. Ví dụ mục tiêu tương phản và cách chuyển sang tác vụ cuối

Với hai góc nhìn \(v_i=t_1(x_i)\) và \(v_i^+=t_2(x_i)\) của cùng mẫu, encoder tạo embedding \(z_i,z_i^+\). Một dạng *InfoNCE* cho một anchor là:

\[
\ell_i=-\log
\frac{\exp(\operatorname{sim}(z_i,z_i^+)/\tau)}
{\exp(\operatorname{sim}(z_i,z_i^+)/\tau)+
\sum_{k=1}^{K}\exp(\operatorname{sim}(z_i,z_k^-)/\tau)},
\]

trong đó \(z_k^-\) là embedding mẫu được xem là âm và \(\tau>0\) là hệ số nhiệt độ. Đây là **một** họ phương pháp SSL, không phải định nghĩa duy nhất: có các phương pháp không dùng cặp âm. Cặp âm cũng có thể vô tình thuộc cùng lớp ngữ nghĩa (*false negatives*), nên chất lượng lấy mẫu và tăng cường dữ liệu ảnh hưởng lớn đến kết quả.

Quy trình sử dụng phổ biến:

```text
Dữ liệu train chưa gán nhãn
       │
       ▼
Tiền huấn luyện encoder bằng mục tiêu tự giám sát
       │
       ├── Linear probe: đóng băng encoder, chỉ học đầu phân loại
       │
       └── Fine-tuning: cập nhật một phần hoặc toàn bộ encoder
                           bằng nhãn của tác vụ đích
       ▼
Đánh giá trên test độc lập theo metric tác vụ cuối
```

**Linear probe** cho biết mức độ dễ tách của các đặc trưng đã học; **fine-tuning** đo khả năng thích nghi khi được cập nhật có nhãn. Không nên chỉ báo cáo loss tiền huấn luyện rồi kết luận biểu diễn tốt cho phân loại, truy hồi hay phát hiện bất thường. Phải so với baseline huấn luyện từ đầu và theo dõi chi phí tiền huấn luyện.

## 5. Học tăng cường: học cách hành động qua phản hồi của môi trường

### 5.1. Vòng lặp tương tác và lợi ích dài hạn

Học tăng cường dùng một **tác tử (*agent*)** quan sát trạng thái \(s_t\), chọn hành động \(a_t\), rồi nhận phần thưởng \(r_{t+1}\) và trạng thái tiếp theo \(s_{t+1}\) từ môi trường. Agent học **chính sách** \(\pi_\theta(a\mid s)\) để tối đa hóa kỳ vọng tổng phần thưởng có chiết khấu:

\[
J(\theta)=\mathbb E_{\pi_\theta}
\left[\sum_{t=0}^{T}\gamma^t r_{t+1}\right],
\qquad 0\leq\gamma\leq 1.
\]

- **Trạng thái**: những gì agent quan sát được hoặc biểu diễn tóm tắt lịch sử; thực tế có thể chỉ quan sát một phần môi trường.
- **Hành động**: thao tác có thể thực hiện, như di chuyển, phân bổ tài nguyên hoặc chọn bước tiếp theo của quy trình.
- **Phần thưởng**: thước đo phản hồi do môi trường/tác vụ cung cấp. Phần thưởng có thể thưa thớt hoặc xuất hiện chậm.
- **Chính sách và giá trị**: chính sách quyết định hành động; hàm giá trị ước lượng lợi ích tương lai từ trạng thái hoặc cặp trạng thái–hành động.

Sự khác biệt then chốt với học có giám sát là **không có sẵn nhãn “hành động tối ưu” cho mỗi trạng thái**. Hành động hôm nay còn làm thay đổi dữ liệu và phần thưởng mà agent nhìn thấy ngày mai. Vì vậy, agent cần cân bằng **khám phá** hành động chưa thử và **khai thác** những gì đã học.

```mermaid
flowchart LR
    E["Môi trường"] -->|"Trạng thái sₜ"| A["Agent: chính sách πθ"]
    A -->|"Hành động aₜ"| E
    E -->|"Thưởng rₜ₊₁, trạng thái sₜ₊₁"| U["Cập nhật chính sách hoặc hàm giá trị"]
    U --> A
```

### 5.2. Học tăng cường sâu (*deep RL*)

Mạng nơ-ron có thể xấp xỉ chính sách \(\pi_\theta\), hàm giá trị \(V_\theta\) hoặc hàm giá trị hành động \(Q_\theta(s,a)\). Các lựa chọn điển hình gồm:

- **DQN và các biến thể**: học giá trị cho **không gian hành động rời rạc**; chọn hành động dựa trên ước lượng giá trị. DQN cổ điển dùng bộ nhớ phát lại và mạng mục tiêu.
- **Policy gradient / actor–critic**: tối ưu trực tiếp tham số chính sách, thường cùng một mạng ước lượng giá trị. PPO là một thuật toán actor–critic phổ biến.
- **Offline RL**: học từ lịch sử chuyển trạng thái có sẵn, giảm nhu cầu thử hành động trực tiếp; cần đặc biệt chú ý thiên lệch do dữ liệu chỉ bao phủ các hành động đã được thực hiện.

Ví dụ với DQN, một target Bellman một bước là:

\[
y=r+\gamma(1-d)\max_{a'}Q_{\theta^-}(s',a'),
\qquad
\mathcal L_{DQN}=\mathbb E[(Q_\theta(s,a)-y)^2],
\]

với \(d=1\) khi chuyển trạng thái kết thúc episode, còn \(\theta^-\) là tham số của mạng mục tiêu. Đây là **target tự suy ra qua phương trình Bellman**, không phải nhãn đúng độc lập như trong bài toán phân loại ảnh. Việc cắt episode do giới hạn thời gian có thể cần cách xử lý riêng so với trạng thái kết thúc thực sự.

### 5.3. Ví dụ và những điểm cần thận trọng

Một robot trong môi trường mô phỏng nhận ảnh camera và trạng thái vận tốc; hành động là rẽ/trượt/tiến; thưởng cộng khi đến đích, phạt khi va chạm hoặc đi đường dài. CNN/Transformer có thể mã hóa quan sát, còn mạng chính sách quyết định hành động. Chất lượng cần đánh giá theo **tỷ lệ hoàn thành, tổng thưởng, số va chạm và khả năng tổng quát trên bản đồ chưa gặp**; độ chính xác phân loại ảnh không đo được hiệu quả của chính sách.

Học RL thường khó vì chi phí lấy mẫu, phần thưởng được thiết kế thiếu chính xác, tương tác không an toàn và khác biệt mô phỏng–thực tế (*sim-to-real gap*). Với tác vụ có rủi ro, cần bắt đầu từ mô phỏng, giới hạn hành động, đánh giá an toàn và dùng chính sách dự phòng trước khi triển khai trực tiếp. **Một tập dữ liệu tĩnh gồm đầu vào và nhãn không tự biến thành môi trường RL**; phải xác định rõ hành động, chuyển trạng thái và cách nhận thưởng.

## 6. Các ranh giới dễ nhầm lẫn và cách kết hợp

### 6.1. Không giám sát so với tự giám sát

Cả hai có thể huấn luyện mà không cần nhãn con người. Khác biệt thường nằm ở **mục tiêu cụ thể**: không giám sát nhấn mạnh khám phá cấu trúc/phân phối, còn tự giám sát chủ động dựng bài toán dự đoán từ phần dữ liệu có sẵn. Chẳng hạn, một autoencoder tái tạo toàn bộ tín hiệu thường được trình bày như phương pháp không giám sát; một mô hình che 15% thời điểm rồi dự đoán phần bị che thường được gọi là tự giám sát. Ranh giới không tuyệt đối, và một số công trình xếp tái tạo cũng là nhiệm vụ tự giám sát. Khi mô tả nghiên cứu, hãy nêu **loss, cách tạo target và dữ liệu đã sử dụng** thay vì dựa hoàn toàn vào nhãn gọi tên.

### 6.2. Tự giám sát so với bán giám sát

**Học bán giám sát (*semi-supervised learning*)** dùng đồng thời dữ liệu **có nhãn** và **không có nhãn** nhằm cải thiện trực tiếp một tác vụ có nhãn. Ví dụ, kết hợp loss phân loại trên 2.000 ảnh có nhãn với ràng buộc nhất quán hoặc nhãn giả trên 50.000 ảnh chưa có nhãn:

\[
\mathcal L=\mathcal L_{supervised}+\lambda\mathcal L_{unlabeled}.
\]

Trong đó nhãn giả (*pseudo-label*) do mô hình dự đoán cần được lọc hoặc cân trọng số để hạn chế khuếch đại sai lầm. Ngược lại, SSL có thể tiền huấn luyện encoder mà **chưa hề dùng nhãn tác vụ cuối**; giai đoạn fine-tuning có nhãn diễn ra sau. Hệ thống có thể vừa tiền huấn luyện SSL vừa áp dụng bán giám sát khi tinh chỉnh.

### 6.3. Bắt chước hành vi so với tăng cường

Nếu huấn luyện một mô hình dự đoán hành động của chuyên gia từ các cặp `(trạng thái, hành động chuyên gia)`, đó là **imitation learning / behavior cloning**, xét về loss thường là học có giám sát. Nếu agent tiếp tục tương tác với môi trường và tối ưu lợi ích dài hạn bằng phần thưởng, giai đoạn sau là RL. Tương tự, sở thích của con người có thể tạo tín hiệu xây mô hình thưởng cho RL, nhưng bản thân việc dự đoán sở thích từ cặp ví dụ có nhãn là một công đoạn giám sát.

## 7. Áp dụng cho năm loại dữ liệu trong AI_DEEP_LEARNING

Một kiến trúc như CNN, Transformer, mô hình chuỗi hay GNN chỉ quy định **cách xử lý đầu vào và cách biểu diễn**. Cơ chế học vẫn phải chọn theo dữ liệu và mục tiêu.

| Dữ liệu | Có giám sát | Không giám sát | Tự giám sát | Tăng cường khi có môi trường tương tác |
|---|---|---|---|---|
| **Ảnh** | Phân loại sản phẩm lỗi, phân đoạn vật thể | Gom cụm embedding ảnh, phát hiện vùng lạ | Dự đoán patch bị che; học hai góc nhìn của cùng ảnh | Điều khiển camera/robot quan sát và thao tác |
| **Âm thanh** | Nhận dạng lệnh nói, nhận diện sự kiện âm thanh | Gom nhóm embedding âm thanh, tìm mẫu bất thường | Dự đoán đoạn phổ âm bị che | Agent đối thoại bằng giọng nói chọn lượt/phản hồi dựa trên thưởng |
| **Văn bản** | Phân loại ý định, gán nhãn thực thể | Nhóm tài liệu theo embedding, khám phá chủ đề | Dự đoán token bị che hoặc token tiếp theo | Tối ưu chuỗi quyết định của agent xử lý tác vụ có phản hồi |
| **Chuỗi thời gian** | Dự báo tải, phân loại sự cố theo nhãn | Phát hiện vận hành khác thường, gom mẫu vận hành | Dự đoán khoảng thời gian bị che hoặc quan hệ giữa hai đoạn | Điều khiển tốc độ máy hoặc phân bổ năng lượng theo thưởng |
| **Đồ thị** | Phân loại nút, dự đoán nhãn cạnh | Gom cộng đồng bằng embedding nút | Che đặc trưng nút, dự đoán liên kết bị giữ lại | Chọn tuyến đường hoặc thao tác trên một mạng thay đổi theo thời gian |

Một ứng dụng cụ thể không nhất thiết phù hợp cả bốn dạng học. Ví dụ, văn bản phân loại ý định có nhãn rõ ràng thường bắt đầu bằng supervised baseline; chuyển sang RL chỉ có ý nghĩa nếu tồn tại **quyết định theo chuỗi**, **môi trường phản hồi** và **mục tiêu lợi ích dài hạn**.

## 8. Ví dụ xuyên suốt: theo dõi rung động máy công nghiệp

Giả sử nhà máy có **120.000 cửa sổ tín hiệu rung trong tập huấn luyện**; trong đó **6.000 cửa sổ đã được chuyên gia gán nhãn loại hoạt động hoặc lỗi**, còn **114.000 cửa sổ chưa có nhãn**. Tập test thu từ **giai đoạn thời gian muộn hơn**, được giữ riêng và không dùng để tiền huấn luyện. Các con số chỉ nhằm minh họa cách chọn phương pháp, không phải số liệu từ một bộ dữ liệu thực tế.

| Phương án | Đầu vào và tín hiệu học | Đầu ra mong muốn | Đánh giá hợp lý |
|---|---|---|---|
| **Có giám sát** | 6.000 chuỗi có nhãn, dùng cross-entropy | Dự đoán loại hoạt động/lỗi đã biết | Macro-F1, recall từng loại lỗi trên giai đoạn test |
| **Không giám sát** | Các chuỗi huấn luyện không dùng nhãn; autoencoder hoặc clustering embedding | Điểm bất thường hoặc các nhóm hành vi | Xem top cảnh báo với chuyên gia; nếu có nhãn test thì đánh giá precision-recall trên test |
| **Tự giám sát → tinh chỉnh** | Tiền huấn luyện encoder bằng che đoạn trên 120.000 chuỗi train, sau đó fine-tune bằng 6.000 nhãn | Bộ phân loại tận dụng biểu diễn đã học | So macro-F1 với supervised baseline cùng kiến trúc, cùng 6.000 nhãn |
| **Tăng cường** | Cần thêm môi trường có trạng thái máy, hành động điều chỉnh/bảo trì, chuyển trạng thái và thưởng/chi phí | Chính sách quyết định khi nào điều chỉnh hoặc bảo trì | Tổng chi phí, hỏng hóc, an toàn và mức thành công qua nhiều episode |

**Điểm quyết định:** chỉ có lịch sử rung động thì **chưa đủ** để huấn luyện RL đúng nghĩa. Cần bổ sung dữ liệu hành động và hậu quả hoặc mô phỏng có căn cứ. Ngược lại, muốn phát hiện loại lỗi đã định nghĩa thì supervised learning có một mục tiêu trực tiếp; khi nhãn ít, SSL có thể hỗ trợ học đặc trưng từ dữ liệu chưa gán nhãn.

Ví dụ một kế hoạch so sánh công bằng:

1. Giữ nguyên các khoảng thời gian train/validation/test và một danh sách máy được đánh giá ngoài mẫu. Chỉ dùng dữ liệu train cho thống kê chuẩn hóa, xây bộ từ điển hoặc tiền huấn luyện, trừ khi nghiên cứu **chủ động** đặt bài toán transductive và công bố điều đó.
2. Huấn luyện một encoder chuỗi thời gian từ đầu với 6.000 nhãn; ghi lại số tham số, số epoch, thời gian và macro-F1.
3. Tiền huấn luyện **cùng họ encoder** bằng SSL trên các cửa sổ train, rồi fine-tune với đúng 6.000 nhãn. Báo cáo chi phí **cả hai giai đoạn**, mức tăng macro-F1 và độ lệch giữa nhiều lần chạy.
4. Dùng autoencoder/embedding clustering cho mục tiêu bất thường như một thí nghiệm **riêng**; không đối chiếu trực tiếp reconstruction MSE với macro-F1 vì hai metric đo hai việc khác nhau.
5. Chỉ lập thí nghiệm RL khi đã định nghĩa hành động, thưởng, giới hạn an toàn và môi trường đánh giá có thể kiểm chứng.

## 9. Quy trình chọn phương pháp và thiết kế thực nghiệm

### 9.1. Chọn theo mục tiêu thực tế

| Câu hỏi đầu tiên | Nếu câu trả lời là… | Hướng khởi đầu |
|---|---|---|
| Có đầu ra đúng và nhiều ví dụ đã gán nhãn? | Có; cần dự đoán nhãn/giá trị | **Có giám sát** và baseline đơn giản trước |
| Chưa có nhãn; muốn tìm nhóm hay bất thường? | Có; chưa xác định lớp cần dự đoán | **Không giám sát** với embedding, clustering hoặc mô hình hóa dữ liệu |
| Có rất nhiều dữ liệu chưa gán nhãn và ít nhãn tác vụ cuối? | Có; cần chuyển biểu diễn sang tác vụ khác | **Tự giám sát** để tiền huấn luyện, rồi linear probe/fine-tuning; cân nhắc bán giám sát |
| Có chuỗi hành động làm thay đổi kết quả tương lai? | Có; xác định được môi trường và thưởng | **Tăng cường** nếu tương tác/mô phỏng và kiểm soát rủi ro khả thi |

### 9.2. Các điều kiện làm kết quả đáng tin

1. **Đặt đúng câu hỏi và baseline.** Một bài phân loại cần ít nhất baseline dự đoán theo lớp thường gặp hoặc mô hình đơn giản; một bài SSL cần baseline huấn luyện từ đầu. Một chính sách RL cần so với chính sách quy tắc hoặc chính sách hiện có trong cùng môi trường.
2. **Chia dữ liệu theo đơn vị độc lập.** Chia ngẫu nhiên từng frame video hoặc từng cửa sổ từ cùng ca máy có thể khiến cùng một sự kiện xuất hiện ở train và test. Với chuỗi thời gian, chia theo thời gian; với đồ thị, xác định rõ giao thức transductive/inductive và cách ẩn cạnh, nút hay nhãn.
3. **Kiểm soát mọi đường rò rỉ.** Không fit bộ chuẩn hóa hoặc tokenizer dựa trên test; không dùng thông tin tương lai trong tác vụ dự báo; không để cạnh cần dự đoán xuất hiện ở input graph. Khi sử dụng dữ liệu test không gán nhãn trong tiền huấn luyện theo giao thức đặc biệt, phải công bố rõ vì đó là giả định khác.
4. **Giữ ngân sách so sánh minh bạch.** Báo cáo số nhãn, lượng dữ liệu chưa nhãn, số tham số, epochs/steps, phần cứng, thời gian, chi phí tiền huấn luyện. Nếu một phương pháp dùng nhiều tính toán hơn, đừng quy toàn bộ cải thiện cho loại tín hiệu học.
5. **Dùng metric phản ánh mục tiêu.** Supervised: F1/AUROC/MAE/IoU phù hợp; unsupervised: metric cấu trúc cộng đánh giá ứng dụng; SSL: linear probe, fine-tuning, truy hồi; RL: return, thành công, an toàn, hiệu quả mẫu. Trong phát hiện bất thường lớp hiếm, precision-recall và tỷ lệ cảnh báo sai thường hữu ích hơn accuracy.
6. **Đo độ ổn định.** Ghi seed, tập chia, cách tăng cường, lịch learning rate và tiêu chí dừng; chạy nhiều seed khi có thể và trình bày trung bình cùng độ phân tán. Chọn cấu hình trên validation, khóa test tới cuối.

Không có dạng học nào luôn thắng. Khi có nhiều nhãn chất lượng cao, supervised learning có thể hiệu quả và dễ đánh giá. Khi nhãn hiếm nhưng dữ liệu thô phong phú, tự giám sát có thể giảm nhu cầu gán nhãn. Khi bài toán cần khám phá dạng hành vi chưa biết, không giám sát phù hợp hơn phân loại cố định. Khi mục tiêu nằm ở quyết định nối tiếp và phần thưởng dài hạn, mới cân nhắc RL.

## 10. Tự kiểm tra

**Câu 1.** Có 20.000 ảnh cây, mỗi ảnh được chuyên gia gán nhãn một trong bốn bệnh. Mô hình dự đoán tên bệnh, tính cross-entropy. Đây là dạng học nào?

**Câu 2.** Có hàng triệu đoạn văn chưa gán nhãn. Mỗi lần huấn luyện, một số token được ẩn và mô hình dự đoán token gốc. Vì sao không gọi đây là học có giám sát theo nghĩa nhãn ngoài?

**Câu 3.** Từ chuỗi rung động chưa gán nhãn, nhóm nghiên cứu gom cụm embedding để tìm các chế độ vận hành. Tại sao `accuracy` phân loại không phải metric mặc định?

**Câu 4.** Robot chọn hành động di chuyển, bị phạt khi va chạm và được thưởng khi đến đích sau nhiều bước. Đầu ra nào phù hợp để đánh giá: loss tái tạo, accuracy hay tổng phần thưởng cùng tỷ lệ thành công?

**Câu 5.** Chỉ có 500 ảnh được gán nhãn và 100.000 ảnh chưa gán nhãn. Nhóm nghiên cứu dùng SSL để học encoder, rồi tinh chỉnh để phân loại với 500 nhãn. Cần baseline và kiểm soát nào để kết luận SSL có ích?

### Gợi ý đối chiếu

1. **Có giám sát**: nhãn bệnh do chuyên gia cung cấp; cross-entropy đo sai lệch với nhãn bên ngoài.
2. **Tự giám sát**: token gốc được lấy tự động từ chính văn bản; không có người gắn nhãn tác vụ “token bị che”. Về mặt toán học vẫn có target, nhưng nguồn target khác học có giám sát cổ điển.
3. **Không giám sát**: chưa xác định nhãn lớp đúng cho từng mẫu. Cần xem mức tách biệt của cụm và ý nghĩa thực tế; chỉ tính accuracy nếu có bộ nhãn đánh giá độc lập và ánh xạ cụm–lớp thích hợp.
4. **Tăng cường**: đánh giá tổng phần thưởng, tỷ lệ tới đích, số va chạm và khả năng hoạt động ở môi trường mới. Phần thưởng có thể đến muộn và phụ thuộc cả chuỗi hành động.
5. So với mô hình **cùng họ kiến trúc** huấn luyện từ đầu trên đúng 500 nhãn; dùng **cùng test độc lập**, báo cáo chi phí tiền huấn luyện, nhiều seed và chất lượng theo từng lớp. Không cho dữ liệu test lọt vào tiền huấn luyện theo giao thức inductive.

## Ghi nhớ

- **Giám sát:** học từ nhãn đích bên ngoài, tối ưu chất lượng dự đoán trên mẫu chưa gặp.
- **Không giám sát:** học cấu trúc hoặc phân phối khi chưa có nhãn đích.
- **Tự giám sát:** tự tạo nhiệm vụ dự đoán từ dữ liệu để học biểu diễn có thể tái sử dụng.
- **Tăng cường:** học chính sách hành động bằng thưởng và hậu quả của nhiều bước tương tác.

Trong học sâu, **kiến trúc mô hình**, **cơ chế tạo tín hiệu học** và **quy trình đánh giá** là ba lựa chọn liên quan nhưng khác nhau. Thí nghiệm đáng tin phải mô tả đủ cả ba.
