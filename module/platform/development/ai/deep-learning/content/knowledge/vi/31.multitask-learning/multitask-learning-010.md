# Continual learning và các hướng giảm quên khi học tác vụ mới

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Học đa nhiệm  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào học liên tục qua chuỗi tác vụ và các phương pháp hạn chế mất kiến thức đã học.

Trong nhiều hệ thống thực tế, dữ liệu không đến cùng một lúc. Một mô hình có thể được huấn luyện trước trên dữ liệu của tác vụ A, sau đó nhận dữ liệu tác vụ B, rồi tiếp tục học tác vụ C. Cách học theo trình tự này được gọi là **continual learning**. Thách thức là khi cập nhật tham số để học tác vụ mới, mô hình có thể làm giảm hiệu năng trên những tác vụ cũ. Hiện tượng đó gọi là **catastrophic forgetting**.

Nếu chỉ fine-tune tuần tự trên từng tập dữ liệu, gradient của tác vụ mới có thể thay đổi những tham số từng lưu giữ thông tin hữu ích cho tác vụ trước. Continual learning nghiên cứu cách cân bằng giữa plasticity (khả năng tiếp thu kiến thức mới) và stability (khả năng giữ kiến thức cũ).

Các hướng chính gồm replay dữ liệu cũ, regularization để bảo vệ tham số quan trọng, distillation để giữ hành vi của mô hình trước, tách tham số theo tác vụ và ràng buộc gradient. Không có phương pháp nào tốt nhất cho mọi thiết lập. Lựa chọn phụ thuộc việc task identity có sẵn hay không, có được lưu dữ liệu cũ không, bộ nhớ cho phép bao nhiêu và mục tiêu đánh giá là gì.

Sau bài này, người học có thể:

1. Giải thích continual learning và catastrophic forgetting.
2. Phân biệt task-incremental, domain-incremental và class-incremental learning.
3. Phân tích trade-off giữa stability và plasticity.
4. So sánh replay, regularization, distillation và parameter isolation.
5. Giải thích EWC, Synaptic Intelligence, Learning without Forgetting và gradient constraints.
6. Triển khai replay buffer và EWC cơ bản bằng PyTorch.
7. Đánh giá bằng accuracy matrix, forgetting, backward transfer và forward transfer.
8. Thiết kế thí nghiệm tuần tự công bằng, có kiểm soát bộ nhớ và thứ tự tác vụ.

## 1. Continual learning là gì?

### 1.1. Học qua một chuỗi tác vụ

Giả sử mô hình nhận lần lượt các tập dữ liệu:

\[
D_1,D_2,\ldots,D_T,
\]

trong đó \(D_t\) chứa dữ liệu của tác vụ thứ \(t\). Sau khi học \(D_t\), mô hình có tham số \(\theta_t\). Mục tiêu không chỉ là tối ưu hiệu năng trên tác vụ mới mà còn giữ hiệu năng trên các tác vụ đã gặp:

\[
\theta_t=\operatorname{Update}(\theta_{t-1},D_t).
\]

Trong setting chuẩn, khi đang học tác vụ \(t\), mô hình không được truy cập toàn bộ dữ liệu của mọi tác vụ trước. Có thể chỉ được giữ một bộ nhớ nhỏ, một số thống kê hoặc một mô hình teacher.

### 1.2. Khác với multi-task learning

Multi-task learning thường huấn luyện trên nhiều tác vụ cùng lúc hoặc có thể lấy batch từ tất cả tác vụ trong quá trình tối ưu. Continual learning học theo trình tự và thường có giới hạn về quyền truy cập dữ liệu cũ.

| Đặc điểm | Multi-task learning | Continual learning |
|---|---|---|
| Dữ liệu tác vụ | Thường có thể truy cập đồng thời | Đến theo trình tự |
| Tối ưu | Nhiều tác vụ cùng tham gia | Cập nhật qua các giai đoạn |
| Dữ liệu cũ | Thường vẫn sẵn có | Có thể bị giới hạn hoặc không được lưu |
| Thách thức | Cân bằng loss giữa tác vụ | Forgetting và stability-plasticity |
| Mốc tham chiếu | Joint training | Joint training có thể dùng làm oracle/reference |

Joint training trên hợp của mọi tác vụ là mốc tham chiếu hữu ích, nhưng thường không phải một baseline có cùng điều kiện truy cập dữ liệu với continual learning.

### 1.3. Catastrophic forgetting

Catastrophic forgetting xảy ra khi hiệu năng trên tác vụ cũ giảm đáng kể sau khi mô hình tiếp tục học tác vụ mới. Ví dụ:

- Mô hình học phân loại mèo và chó.
- Sau đó được fine-tune trên dữ liệu xe hơi và xe máy.
- Nếu cập nhật toàn bộ backbone chỉ bằng dữ liệu phương tiện, feature hữu ích cho mèo/chó có thể bị thay đổi.

Mức độ quên phụ thuộc vào độ chồng lấp giữa tác vụ, capacity của mạng, learning rate, dữ liệu mới và cách cập nhật tham số. Forgetting không nhất thiết xảy ra với mọi cặp tác vụ.

### 1.4. Stability và plasticity

- **Plasticity:** mô hình có thể học nhanh kiến thức hoặc phân phối mới.
- **Stability:** mô hình giữ được kiến thức đã học.

Nếu bảo vệ tham số quá mạnh, mô hình có thể không học được tác vụ mới. Nếu cập nhật quá tự do, mô hình có thể quên tác vụ cũ. Thiết kế continual learning là tìm cân bằng phù hợp với mục tiêu sử dụng.

## 2. Ba thiết lập continual learning

### 2.1. Task-incremental learning

Mô hình nhận biết task identity ở cả train và inference. Có thể dùng task-specific head hoặc routing theo task:

\[
\hat y=f_{\theta,k}(x),\qquad k=\text{task ID}.
\]

Đây thường là thiết lập dễ hơn vì mô hình biết cần dùng head hoặc nhánh nào. Khi báo kết quả, phải nói rõ task ID có được cung cấp lúc inference hay không.

### 2.2. Domain-incremental learning

Các tác vụ có cùng không gian nhãn nhưng phân phối đầu vào thay đổi. Ví dụ cùng phân loại các lớp phương tiện nhưng ảnh đến từ camera, thời tiết hoặc địa điểm khác nhau. Task identity có thể không được cung cấp khi inference.

Mục tiêu là giữ khả năng dự đoán cùng tác vụ dưới domain shift liên tục.

### 2.3. Class-incremental learning

Các lớp mới được thêm dần. Khi inference, mô hình phải phân loại trên tất cả lớp đã gặp mà không biết mẫu thuộc task nào:

\[
\hat y=\arg\max_{c\in\mathcal C_{\mathrm{seen}}}
f_\theta(x)_c.
\]

Đây là setting khó vì mô hình phải vừa phân biệt lớp mới vừa giữ khả năng nhận diện lớp cũ. Classifier head và label mapping thường được mở rộng theo từng giai đoạn.

### 2.4. So sánh ba setting

| Setting | Task ID khi inference? | Output space | Thách thức nổi bật |
|---|---|---|---|
| Task-incremental | Có | Có thể dùng head riêng | Giữ năng lực từng task |
| Domain-incremental | Thường không | Cùng các lớp | Thích nghi domain mà không quên |
| Class-incremental | Không | Tăng dần các lớp | Cân bằng lớp cũ và lớp mới |

Không nên so sánh trực tiếp điểm giữa các setting nếu protocol khác nhau.

## 3. Vì sao mô hình quên?

### 3.1. Gradient interference

Gọi \(L_A(\theta)\) là loss của tác vụ cũ và \(L_B(\theta)\) là loss tác vụ mới. Một cập nhật gradient trên B:

\[
\theta'=\theta-\eta\nabla_\theta L_B(\theta)
\]

có thể làm tăng loss trên A nếu hai hướng gradient xung đột:

\[
\nabla L_A(\theta)^\top\nabla L_B(\theta)<0.
\]

Khi đó, bước đi giúp giảm loss B có thể làm tăng loss A.

### 3.2. Dùng chung tham số

Neural network thường chia sẻ backbone giữa các tác vụ. Một tham số có thể tham gia vào nhiều biểu diễn. Cập nhật cho tác vụ mới làm thay đổi đường truyền thông tin mà tác vụ cũ dựa vào.

### 3.3. Phân phối dữ liệu thay đổi

Khi dữ liệu mới khác dữ liệu cũ, mô hình có thể dịch chuyển representation về domain mới. Nếu không có replay hoặc ràng buộc, vùng biểu diễn cũ có thể không còn được bảo toàn.

### 3.4. Mất dữ liệu cũ

Nếu chỉ giữ dữ liệu tác vụ hiện tại, mô hình không có ví dụ trực tiếp để kiểm tra và sửa lỗi trên tác vụ trước. Đây là lý do replay buffer nhỏ có thể hữu ích.

### 3.5. Capacity và thứ tự tác vụ

Mạng có capacity hạn chế có thể khó lưu nhiều tác vụ. Thứ tự tác vụ cũng ảnh hưởng kết quả: tác vụ dễ có thể tạo feature dùng chung, trong khi tác vụ khác biệt mạnh có thể gây interference. Vì vậy cần thử nhiều task orders hoặc nhiều seeds.

## 4. Tổng quan các nhóm phương pháp giảm forgetting

| Nhóm | Ý tưởng | Ví dụ | Chi phí/chú ý |
|---|---|---|---|
| Replay | Ôn lại một phần dữ liệu cũ | Experience replay, reservoir sampling | Bộ nhớ dữ liệu và yêu cầu quyền lưu |
| Generative replay | Sinh mẫu cũ để ôn | Generator + learner | Cần mô hình sinh và kiểm soát lỗi tích lũy |
| Regularization | Bảo vệ tham số quan trọng | EWC, SI, MAS | Ước lượng importance và chọn hệ số |
| Distillation | Giữ output/representation của model cũ | LwF | Teacher có thể thiếu thông tin về domain mới |
| Parameter isolation | Dành tham số riêng cho tác vụ | Adapters, masks, progressive networks | Tăng bộ nhớ hoặc cần task ID |
| Gradient constraints | Tránh update gây hại cho tác vụ cũ | GEM, A-GEM | Cần episodic memory và phép chiếu gradient |
| Architecture expansion | Thêm capacity khi có tác vụ mới | Progressive expansion | Mô hình lớn dần theo số tác vụ |

Các nhóm có thể kết hợp. Ví dụ replay cùng EWC hoặc replay cùng distillation.

## 5. Replay: ôn lại dữ liệu cũ

### 5.1. Experience replay

Replay giữ một bộ nhớ nhỏ \(M\) gồm ví dụ từ các tác vụ trước. Khi học tác vụ mới, batch huấn luyện kết hợp dữ liệu hiện tại và mẫu lấy từ bộ nhớ:

\[
B=B_{\mathrm{current}}\cup B_{\mathrm{memory}}.
\]

Objective:

\[
L=L_{\mathrm{current}}+\lambda_{\mathrm{replay}}L_{\mathrm{memory}}.
\]

Nếu hai phần được gộp thành một batch và dùng cùng loss, tỷ lệ mẫu trong batch đã quyết định trọng số tương đối. Nếu dùng hai loss riêng, cần ghi rõ hệ số.

### 5.2. Chọn mẫu vào buffer

Các cách chọn phổ biến:

- Reservoir sampling: mỗi mẫu có xác suất được giữ tương đương khi luồng dữ liệu đến tuần tự.
- Class-balanced buffer: cố gắng giữ số mẫu tương đương giữa các lớp.
- Herding: chọn exemplar gần với mean representation của lớp.
- Diversity sampling: giữ mẫu đa dạng trong embedding space.
- Uncertainty sampling: ưu tiên mẫu mô hình khó dự đoán, nếu quy trình cho phép.

Reservoir sampling không tự bảo đảm cân bằng lớp. Khi phân phối lớp lệch, class-balanced memory có thể phù hợp hơn nhưng cần biết hoặc ước lượng class IDs.

### 5.3. Reservoir sampling

Với buffer có capacity \(K\), mẫu thứ \(n\):

- Nếu buffer chưa đầy, thêm mẫu.
- Nếu đã đầy, lấy ngẫu nhiên \(j\) trong \([0,n-1]\).
- Nếu \(j<K\), thay phần tử thứ \(j\); nếu không, bỏ mẫu mới.

Cách này giữ mỗi mẫu trong luồng với xác suất xấp xỉ \(K/n\) sau khi đã thấy \(n\) mẫu.

### 5.4. Ưu điểm và giới hạn

Ưu điểm:

- Có ví dụ trực tiếp từ tác vụ cũ.
- Đơn giản, thường hiệu quả.
- Có thể kết hợp với nhiều optimizer và kiến trúc.

Giới hạn:

- Tốn bộ nhớ và thời gian huấn luyện.
- Có thể không được phép lưu dữ liệu nhạy cảm hoặc dữ liệu có license hạn chế.
- Buffer nhỏ có thể bỏ sót lớp hiếm.
- Cần xác định sampling ratio và policy cập nhật buffer.

## 6. PyTorch: replay buffer với reservoir sampling

### 6.1. Cài đặt buffer tối giản

Ví dụ lưu tensor input và label trên CPU. Trong hệ thống thật, có thể lưu sample IDs hoặc dữ liệu đã mã hóa theo chính sách quản trị dữ liệu:

~~~python
import random
import torch

class ReservoirBuffer:
    def __init__(self, capacity):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self.capacity = capacity
        self.seen = 0
        self.items = []

    def add_batch(self, inputs, labels):
        for x, y in zip(inputs, labels):
            item = (
                x.detach().cpu().clone(),
                y.detach().cpu().clone(),
            )
            self.seen += 1

            if len(self.items) < self.capacity:
                self.items.append(item)
                continue

            index = random.randrange(self.seen)
            if index < self.capacity:
                self.items[index] = item

    def sample(self, batch_size):
        count = min(batch_size, len(self.items))
        if count == 0:
            return None
        selected = random.sample(self.items, count)
        inputs = torch.stack([item[0] for item in selected])
        labels = torch.stack([item[1] for item in selected])
        return inputs, labels

    def __len__(self):
        return len(self.items)
~~~

Buffer lưu số mẫu đã quan sát để thực hiện reservoir sampling đúng. Nếu dữ liệu lớn, cần tính dung lượng thực tế của tensor, không chỉ đếm số phần tử.

### 6.2. Ghép batch hiện tại và replay

~~~python
def combine_with_replay(
    current_x,
    current_y,
    buffer,
    replay_batch_size,
    device,
):
    memory_batch = buffer.sample(replay_batch_size)
    if memory_batch is None:
        return current_x.to(device), current_y.to(device)

    memory_x, memory_y = memory_batch
    mixed_x = torch.cat(
        [current_x.cpu(), memory_x], dim=0
    ).to(device)
    mixed_y = torch.cat(
        [current_y.cpu(), memory_y], dim=0
    ).to(device)
    return mixed_x, mixed_y
~~~

Ví dụ giả định current inputs và memory inputs có cùng shape, preprocessing và label space. Trong class-incremental learning, label IDs phải dùng một mapping toàn cục nhất quán. Với task-specific heads, cần lưu task ID và route từng mẫu tới đúng head.

### 6.3. Training step có replay

~~~python
import torch.nn.functional as F

def train_step_with_replay(
    model,
    optimizer,
    current_x,
    current_y,
    buffer,
    replay_batch_size,
    device,
):
    model.train()
    inputs, labels = combine_with_replay(
        current_x,
        current_y,
        buffer,
        replay_batch_size,
        device,
    )

    logits = model(inputs)
    loss = F.cross_entropy(logits, labels.long())

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()

    # Chỉ thêm mẫu current vào buffer sau khi dùng batch hiện tại.
    buffer.add_batch(current_x, current_y)
    return loss.detach()
~~~

Trong thực nghiệm class-incremental, model output phải có logits cho toàn bộ lớp đã học. Nếu lớp mới được thêm theo từng task, cần mở rộng classifier và giữ nguyên mapping các lớp cũ. Không thể nối nhãn task-local tùy ý rồi dùng chung cross-entropy.

## 7. Generative replay

### 7.1. Ý tưởng

Thay vì lưu dữ liệu cũ, một generator học mô phỏng phân phối các tác vụ đã gặp. Khi học tác vụ mới, hệ thống sinh pseudo-examples cũ rồi trộn với dữ liệu hiện tại.

\[
\tilde x_{\mathrm{old}}\sim G_{\psi}(z,c).
\]

Learner được huấn luyện trên cả dữ liệu mới và dữ liệu tổng hợp:

\[
L=L_{\mathrm{new}}+\lambda L_{\mathrm{generated-old}}.
\]

Generator có thể là GAN, VAE, autoregressive model hoặc diffusion model tùy modality.

### 7.2. Ưu điểm

- Không cần giữ nguyên raw data cũ.
- Có thể tạo nhiều mẫu hơn buffer vật lý.
- Có thể phù hợp khi dữ liệu gốc không được phép lưu lâu dài, nếu chính sách cho phép giữ generator và output.

### 7.3. Hạn chế

- Generator cũng có thể quên các tác vụ cũ.
- Sai số sinh mẫu tích lũy qua nhiều task.
- Pseudo-label có thể sai.
- Tốn compute và bộ nhớ cho generator.
- Generated samples vẫn có thể mang rủi ro privacy hoặc memorization.

Generative replay không tự động giải quyết quyền riêng tư. Cần kiểm tra khả năng ghi nhớ dữ liệu và chính sách lưu/truyền model.

## 8. Regularization: bảo vệ tham số quan trọng

### 8.1. Ý tưởng chung

Một số tham số ảnh hưởng mạnh đến tác vụ cũ. Khi học tác vụ mới, ta thêm penalty để hạn chế thay đổi các tham số quan trọng:

\[
L_{\mathrm{total}}
=L_{\mathrm{new}}+\lambda\Omega(\theta).
\]

Khác với replay, regularization có thể giữ kiến thức cũ mà không cần lưu toàn bộ ví dụ. Tuy nhiên, nó thường chỉ giữ một phần thông tin và phụ thuộc cách ước lượng parameter importance.

### 8.2. Elastic Weight Consolidation (EWC)

EWC ước lượng độ quan trọng của tham số bằng diagonal Fisher Information Matrix. Sau khi học tác vụ cũ, lưu tham số \(\theta_i^*\) và importance \(F_i\). Khi học tác vụ mới, dùng penalty:

\[
\boxed{
L_{\mathrm{EWC}}=
L_{\mathrm{new}}+
\frac{\lambda}{2}
\sum_i F_i(\theta_i-\theta_i^*)^2
}
\]

Nếu \(F_i\) lớn, thay đổi \(\theta_i\) bị phạt mạnh hơn. Nếu \(F_i\) nhỏ, tham số có thể thích nghi tự do hơn.

### 8.3. Fisher diagonal

Với log-likelihood \(\log p_\theta(y\mid x)\), empirical diagonal Fisher có thể ước lượng:

\[
F_i\approx
\frac{1}{N}\sum_{n=1}^{N}
\left(
\frac{\partial \log p_\theta(y_n\mid x_n)}
{\partial\theta_i}
\right)^2.
\]

Đây là xấp xỉ diagonal, bỏ qua tương quan giữa các tham số. Có thể dùng nhãn thật để tính empirical Fisher hoặc lấy kỳ vọng theo dự đoán model theo một biến thể khác; cần ghi rõ cách ước lượng.

### 8.4. PyTorch: ước lượng empirical Fisher

Ví dụ sau tính gradient theo từng mẫu để tránh bình phương gradient đã trung bình cả batch. Nó giả định classification với labels đúng:

~~~python
import torch
import torch.nn.functional as F

def estimate_diagonal_fisher(
    model,
    dataloader,
    device,
    max_samples=None,
):
    was_training = model.training
    model.eval()

    params = {
        name: parameter
        for name, parameter in model.named_parameters()
        if parameter.requires_grad
    }
    fisher = {
        name: torch.zeros_like(parameter, device=device)
        for name, parameter in params.items()
    }

    seen = 0
    for inputs, labels in dataloader:
        inputs = inputs.to(device)
        labels = labels.to(device).long()

        for index in range(inputs.shape[0]):
            if max_samples is not None and seen >= max_samples:
                break

            logits = model(inputs[index:index + 1])
            log_probs = F.log_softmax(logits, dim=1)
            log_likelihood = log_probs[0, labels[index]]

            gradients = torch.autograd.grad(
                log_likelihood,
                tuple(params.values()),
                allow_unused=True,
            )

            for (name, _), gradient in zip(params.items(), gradients):
                if gradient is not None:
                    fisher[name] += gradient.detach().pow(2)
            seen += 1

        if max_samples is not None and seen >= max_samples:
            break

    if seen == 0:
        raise ValueError("Fisher estimation received no samples")

    for name in fisher:
        fisher[name] /= seen

    if was_training:
        model.train()

    return fisher
~~~

Đây là empirical Fisher diagonal trên các mẫu được cung cấp. Ước lượng cần được thực hiện sau khi mô hình đã học tác vụ cũ và dùng dữ liệu đại diện cho tác vụ đó. Số mẫu, preprocessing và cách tính Fisher ảnh hưởng đến kết quả.

### 8.5. Lưu tham số neo và tính EWC penalty

~~~python
def snapshot_parameters(model):
    return {
        name: parameter.detach().clone()
        for name, parameter in model.named_parameters()
        if parameter.requires_grad
    }

def ewc_penalty(model, fisher, anchor):
    penalty = torch.zeros((), device=next(model.parameters()).device)
    for name, parameter in model.named_parameters():
        if name in fisher and name in anchor:
            penalty = penalty + (
                fisher[name]
                * (parameter - anchor[name]).pow(2)
            ).sum()
    return 0.5 * penalty
~~~

Sau tác vụ cũ, lưu anchor và Fisher. Khi học task mới:

~~~python
classification_loss = F.cross_entropy(logits, labels)
loss = classification_loss + ewc_lambda * ewc_penalty(
    model, fisher, anchor
)
~~~

Hệ số ewc_lambda điều khiển mức bảo vệ. Nếu quá lớn, mô hình có thể không học được task mới; nếu quá nhỏ, forgetting vẫn mạnh.

### 8.6. EWC qua nhiều tác vụ

EWC cơ bản lưu một anchor/Fisher cho tác vụ trước. Với nhiều tác vụ, có thể:

- Giữ một penalty riêng cho từng tác vụ đã học, tốn bộ nhớ theo số task.
- Dùng online EWC, gộp importance qua các tác vụ và cập nhật anchor gần nhất.

Online EWC thường dùng hệ số decay để kiểm soát mức đóng góp của Fisher cũ. Các biến thể khác nhau ở cách cộng dồn; cần mô tả chính xác implementation thay vì chỉ ghi tên EWC.

## 9. Các phương pháp regularization khác

### 9.1. Synaptic Intelligence (SI)

SI ước lượng mức đóng góp của từng tham số vào việc giảm loss trong suốt quỹ đạo tối ưu của một tác vụ. Sau task, importance được chuẩn hóa bằng bình phương thay đổi tham số và lưu như một ràng buộc cho task tiếp theo.

Khác với EWC thường ước lượng Fisher tại một điểm, SI tích lũy thông tin trong quá trình huấn luyện. SI cũng có các hệ số ổn định số để tránh chia cho giá trị quá nhỏ.

### 9.2. Memory Aware Synapses (MAS)

MAS ước lượng importance dựa trên độ nhạy của output function đối với tham số, không nhất thiết cần labels. Nó có thể phù hợp khi dữ liệu mới không có nhãn nhưng vẫn có thể tính output của model.

### 9.3. L2 regularization quanh tham số cũ

Một baseline đơn giản:

\[
\Omega(\theta)=\|\theta-\theta^*\|_2^2.
\]

Penalty này xem mọi tham số quan trọng như nhau. EWC/SI/MAS cố gắng gán importance khác nhau cho từng tham số.

### 9.4. Hạn chế chung

Regularization dựa trên tham số có thể không giữ được mọi hành vi của model. Khi task mới rất khác, nhiều tham số cần thay đổi để thích nghi. Diagonal approximation cũng bỏ qua tương quan giữa tham số. Cần đánh giá cả task mới lẫn task cũ.

## 10. Distillation: Learning without Forgetting

### 10.1. Ý tưởng

Learning without Forgetting (LwF) giữ một bản teacher của mô hình trước khi học task mới. Trên dữ liệu hiện tại, teacher tạo soft targets. Student mới được huấn luyện vừa theo nhãn task mới vừa giữ output gần teacher:

\[
L=L_{\mathrm{new}}+\lambda_{\mathrm{KD}}L_{\mathrm{distill}}.
\]

Với logits teacher \(z^{(T)}\), student \(z^{(S)}\) và temperature \(\tau\):

\[
L_{\mathrm{KD}}=
\tau^2 D_{\mathrm{KL}}\left(
\operatorname{softmax}(z^{(T)}/\tau)
\;\|\;
\operatorname{softmax}(z^{(S)}/\tau)
\right).
\]

Temperature làm phân phối mềm hơn và thể hiện quan hệ giữa các lớp. Hệ số \(\tau^2\) thường được dùng để điều chỉnh scale gradient.

### 10.2. LwF không cần lưu raw data cũ

Teacher được áp dụng lên dữ liệu task mới; không cần truy cập dữ liệu gốc của task trước trong bước distillation. Điều này hữu ích khi dữ liệu cũ không thể lưu.

### 10.3. Hạn chế của LwF

- Nếu dữ liệu task mới không kích hoạt feature liên quan đến task cũ, teacher targets có thể không đủ để bảo toàn hành vi trên toàn miền cũ.
- Teacher cũng có thể có sai số hoặc bias.
- Với class-incremental, output dimensions và cách giữ logits lớp cũ phải được thiết kế cẩn thận.
- Cần lưu teacher hoặc output targets; teacher tốn bộ nhớ.

### 10.4. PyTorch: distillation loss

Ví dụ giả định teacher trả logits cho các lớp cũ; student có logits cho lớp cũ ở các cột đầu và lớp mới ở các cột sau:

~~~python
import torch.nn.functional as F

def distillation_loss(
    student_old_logits,
    teacher_logits,
    temperature=2.0,
):
    student_log_probs = F.log_softmax(
        student_old_logits / temperature,
        dim=1,
    )
    teacher_probs = F.softmax(
        teacher_logits / temperature,
        dim=1,
    )
    return F.kl_div(
        student_log_probs,
        teacher_probs,
        reduction="batchmean",
    ) * (temperature ** 2)
~~~

Kết hợp với loss của lớp mới:

~~~python
with torch.no_grad():
    old_logits = teacher(inputs)

new_logits = student(inputs)
new_class_loss = F.cross_entropy(
    new_logits[:, old_class_count:],
    new_labels_local,
)
old_class_loss = distillation_loss(
    new_logits[:, :old_class_count],
    old_logits,
)
loss = new_class_loss + kd_weight * old_class_loss
~~~

Ví dụ trên giả định new_labels_local được đánh chỉ số từ 0 trong phần lớp mới và output student được sắp xếp theo thứ tự cũ trước, mới sau. Nếu label IDs toàn cục, cần ánh xạ lại chỉ số cho cross-entropy. Trong task-incremental hoặc domain-incremental, cấu trúc logits có thể khác.

## 11. Parameter isolation và mở rộng kiến trúc

### 11.1. Ý tưởng

Thay vì buộc mọi tác vụ dùng cùng tham số, ta dành một phần tham số riêng cho từng task hoặc từng nhóm task. Khi học task mới, các tham số cũ có thể được giữ cố định.

Ví dụ:

- Task-specific heads.
- Adapter riêng cho từng task.
- Mask chọn subset neuron/weight.
- Progressive neural networks thêm cột mới.
- Expert routing trong mixture-of-experts.

### 11.2. Ưu điểm

- Giảm interference trực tiếp lên tham số cũ.
- Dễ giữ hiệu năng task cũ nếu route đúng.
- Có thể phù hợp task-incremental khi task ID có sẵn.

### 11.3. Hạn chế

- Số tham số hoặc bộ nhớ tăng theo số tác vụ.
- Cần task ID hoặc router đáng tin cậy.
- Feature sharing giữa tác vụ giảm.
- Với class-incremental, không có task ID nên routing phức tạp hơn.

### 11.4. Adapter

Adapter là module nhỏ được chèn vào backbone pretrained. Có thể giữ backbone cố định và học adapter riêng theo task. Cách này giảm số tham số cần cập nhật, nhưng nếu mỗi task có adapter riêng thì cần lưu và chọn adapter khi inference.

## 12. Gradient constraints: GEM và A-GEM

### 12.1. Gradient Episodic Memory (GEM)

GEM giữ một episodic memory nhỏ từ các tác vụ trước. Khi tính gradient của task mới \(g\), phương pháp kiểm tra xem cập nhật đó có làm tăng loss trên memory cũ không. Nếu vi phạm ràng buộc, gradient được chiếu sang vector gần nhất thỏa:

\[
g^\top g_k\geq 0
\]

với \(g_k\) là gradient loss của memory task \(k\), theo quy ước dấu của gradient descent.

### 12.2. A-GEM

A-GEM dùng một gradient tham chiếu trung bình từ memory thay vì một ràng buộc cho từng task. Nếu gradient hiện tại xung đột với reference gradient, nó được chiếu lên nửa không gian không làm tăng loss tham chiếu.

### 12.3. Đánh đổi

- Cần lưu episodic memory.
- Cần tính thêm gradient trên memory.
- Projection có thể tốn chi phí khi số ràng buộc lớn.
- Kết quả phụ thuộc memory sampling.

GEM/A-GEM phù hợp khi muốn điều khiển trực tiếp hướng cập nhật thay vì chỉ phạt tham số.

## 13. Chọn phương pháp theo ràng buộc

| Điều kiện | Hướng nên thử | Lý do |
|---|---|---|
| Có thể lưu ít dữ liệu cũ | Replay | Ôn trực tiếp ví dụ cũ |
| Không thể lưu raw data nhưng có thể giữ model cũ | LwF/distillation | Giữ hành vi teacher trên input hiện tại |
| Muốn hạn chế thay đổi tham số quan trọng | EWC/SI/MAS | Regularize parameter updates |
| Có task ID và bộ nhớ tăng được | Adapters/task-specific heads | Cô lập tham số |
| Muốn hạn chế gradient làm hại task cũ | GEM/A-GEM | Ràng buộc hướng gradient |
| Có generator đủ tốt | Generative replay | Tạo pseudo-examples cũ |
| Class-incremental không có task ID | Replay kết hợp distillation thường đáng thử | Cần giữ cả phân bố lớp cũ và mới |

Đây là gợi ý chọn baseline, không phải cam kết phương pháp sẽ thắng. Nên bắt đầu từ baseline fine-tuning tuần tự và joint training reference, sau đó thêm phương pháp theo ràng buộc thực tế.

## 14. Đánh giá continual learning

### 14.1. Accuracy matrix

Gọi \(A_{i,j}\) là accuracy trên task \(j\) sau khi mô hình đã học xong task \(i\). Ma trận có dạng tam giác:

| Model sau task | Task 1 | Task 2 | Task 3 | Task 4 |
|---|---:|---:|---:|---:|
| Sau task 1 | \(A_{1,1}\) | — | — | — |
| Sau task 2 | \(A_{2,1}\) | \(A_{2,2}\) | — | — |
| Sau task 3 | \(A_{3,1}\) | \(A_{3,2}\) | \(A_{3,3}\) | — |
| Sau task 4 | \(A_{4,1}\) | \(A_{4,2}\) | \(A_{4,3}\) | \(A_{4,4}\) |

Các ô dưới đường chéo đo khả năng giữ kiến thức cũ sau khi học thêm tác vụ.

### 14.2. Average accuracy cuối chuỗi

Với \(T\) tác vụ:

\[
\operatorname{ACC}=
\frac{1}{T}\sum_{j=1}^{T}A_{T,j}.
\]

Đây là trung bình hiệu năng trên mọi tác vụ đã học sau khi hoàn thành chuỗi. Với class-incremental, cũng cần báo accuracy trên toàn bộ lớp đã thấy theo protocol single-head; không thay thế bằng trung bình task-specific accuracy nếu setting khác.

### 14.3. Forgetting measure

Một định nghĩa phổ biến cho task \(j\):

\[
F_j=
\max_{i\in\{j,\ldots,T-1\}}A_{i,j}
-A_{T,j}.
\]

Average forgetting:

\[
\operatorname{F}=
\frac{1}{T-1}\sum_{j=1}^{T-1}F_j.
\]

Chỉ số đo mức giảm từ hiệu năng tốt nhất đã đạt trên task \(j\) đến cuối chuỗi. Có biến thể định nghĩa khác nhau; báo công thức cụ thể khi công bố.

### 14.4. Backward transfer (BWT)

\[
\operatorname{BWT}=
\frac{1}{T-1}
\sum_{j=1}^{T-1}
(A_{T,j}-A_{j,j}).
\]

BWT âm thường cho thấy mô hình giảm hiệu năng trên tác vụ cũ; BWT dương có thể biểu thị học tác vụ mới giúp cải thiện tác vụ trước. BWT và forgetting có quan hệ nhưng không giống nhau vì forgetting dùng best historical accuracy còn BWT so với accuracy ngay sau khi học task.

### 14.5. Forward transfer (FWT)

Forward transfer đo việc học tác vụ trước có giúp mô hình làm tốt tác vụ tương lai trước khi được huấn luyện trên tác vụ đó hay không. Một cách viết:

\[
\operatorname{FWT}=
\frac{1}{T-1}\sum_{j=2}^{T}
(A_{j-1,j}-b_j),
\]

trong đó \(b_j\) là baseline performance trên task \(j\) trước khi học task đó, ví dụ model khởi tạo hoặc baseline random phù hợp. Cần xác định rõ baseline và cách đo vì FWT có nhiều quy ước trong tài liệu.

### 14.6. Các chỉ số bổ sung

- Learning accuracy theo thời điểm và theo task.
- Average incremental accuracy sau mỗi task.
- Per-class accuracy trong class-incremental.
- Calibration và confusion matrix.
- Memory footprint và số mẫu replay.
- Training time, inference latency và số tham số.
- Compute và mức tiêu thụ năng lượng nếu liên quan.

Không chỉ báo một chỉ số tổng hợp; accuracy matrix giúp nhìn ra task nào bị quên.

## 15. Thiết kế thí nghiệm công bằng

### 15.1. Task order

Thứ tự tác vụ ảnh hưởng kết quả. Nên:

- Báo task order.
- Thử nhiều order nếu khả thi.
- Lặp nhiều random seeds.
- Dùng cùng task orders giữa các phương pháp.

Không chọn task order thuận lợi cho một phương pháp rồi so với phương pháp khác trên order bất lợi.

### 15.2. Memory budget

Replay, GEM và generative replay dùng bộ nhớ khác nhau. Báo:

- Số mẫu hoặc bytes trong replay buffer.
- Số tham số teacher/generator.
- Bộ nhớ lưu Fisher/anchor của EWC.
- Bộ nhớ adapter hoặc task-specific heads.
- Peak GPU/CPU memory.

So sánh theo cùng số mẫu không nhất thiết là cùng bytes nếu modality hoặc tensor shape khác nhau. Nên báo cả số mẫu và dung lượng.

### 15.3. Compute budget

Replay thêm forward/backward cho memory samples; GEM thêm gradient và projection; EWC thêm penalty; generative replay thêm generator training/sampling. Báo thời gian và số optimizer updates, không chỉ accuracy.

### 15.4. Joint training và sequential fine-tuning

Hai baseline quan trọng:

- Sequential fine-tuning không có cơ chế chống forgetting.
- Joint training trên dữ liệu hợp nhất của mọi task, dùng làm reference nếu có thể.

Joint training có quyền truy cập dữ liệu nhiều hơn, do đó không phải so sánh cùng điều kiện lưu trữ. Nó cho biết khoảng cách tới một mô hình được học đồng thời khi mọi dữ liệu đều có sẵn.

### 15.5. Không rò rỉ dữ liệu tương lai

Khi mô phỏng continual stream, không dùng dữ liệu hoặc nhãn task tương lai để chọn checkpoint, hyperparameters hoặc cập nhật buffer trước khi task đó đến. Nếu dùng validation stream riêng, ghi rõ thời điểm và quyền truy cập.

## 16. Ví dụ tình huống: hệ thống phân loại camera thay đổi theo thời gian

Một hệ thống phân loại phương tiện triển khai ở nhiều địa điểm:

- Giai đoạn 1: camera ban ngày tại bãi đỗ.
- Giai đoạn 2: camera ban đêm tại cổng.
- Giai đoạn 3: camera ngoài trời khi trời mưa.

Các lớp đầu ra vẫn là ô tô, xe máy, xe buýt và xe tải. Đây gần với domain-incremental learning vì label space giữ nguyên nhưng domain thay đổi.

### 16.1. Baseline

Fine-tune tuần tự trên từng domain, chỉ dùng dữ liệu domain hiện tại. Sau mỗi giai đoạn, đánh giá trên validation/test cố định của cả ba domain.

### 16.2. Replay

Giữ buffer nhỏ gồm ảnh đại diện từ các domain trước. Khi học domain ban đêm, batch có ảnh ban đêm cùng ảnh ban ngày trong buffer. Cần kiểm soát class balance để buffer không chỉ giữ ô tô phổ biến.

### 16.3. EWC

Sau giai đoạn ban ngày, ước lượng Fisher trên dữ liệu đại diện và lưu anchor. Khi học ban đêm, thêm EWC penalty để hạn chế thay đổi tham số quan trọng cho domain cũ.

### 16.4. Đánh giá

Ghi accuracy matrix sau mỗi domain. Nếu sau giai đoạn mưa, accuracy ban ngày giảm mạnh, mô hình đang quên domain cũ. So sánh replay, EWC và sequential baseline dưới cùng memory/compute budget.

## 17. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Task mới tốt, task cũ giảm mạnh | Catastrophic forgetting | Xem accuracy matrix |
| Replay không cải thiện | Buffer không đại diện hoặc replay ratio thấp | Kiểm tra per-class/domain counts |
| Buffer thiên về lớp phổ biến | Reservoir giữ phân phối stream tự nhiên | So sánh với class-balanced memory |
| EWC không học được task mới | Lambda quá lớn hoặc Fisher scale cao | Theo dõi new-task loss và penalty riêng |
| EWC vẫn quên mạnh | Fisher không đại diện hoặc lambda thấp | Kiểm tra Fisher và anchor |
| LwF giữ output kém | Teacher không thấy input phù hợp | Kiểm tra domain của dữ liệu hiện tại |
| Class-incremental bias về lớp mới | Classifier/logit imbalance | Đánh giá per-class và hiệu chỉnh logits |
| Adapter tăng bộ nhớ nhanh | Mỗi task thêm nhiều tham số | Đo parameter/memory footprint |
| GEM chậm | Nhiều gradient constraints | Đo memory batches và projection cost |
| Kết quả phụ thuộc task order | Interference không đối xứng | Thử nhiều task orders |
| Joint training vượt xa continual | Giới hạn dữ liệu/bộ nhớ | Báo rõ khác biệt quyền truy cập dữ liệu |
| Forgetting metric không nhất quán | Công thức/đơn vị đánh giá khác | Công bố định nghĩa và accuracy matrix |

## 18. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Phân biệt setting

Một mô hình học phân loại 10 lớp đầu, sau đó thêm 5 lớp mới. Khi inference, nó phải chọn trong 15 lớp mà không được cung cấp task ID. Đây là setting nào?

### Bài 2 — Catastrophic forgetting

Sau khi học task A, accuracy trên A là 0,90. Sau khi học task B, accuracy trên A còn 0,68. Tính mức giảm accuracy tuyệt đối và giải thích.

### Bài 3 — Replay buffer

Luồng dữ liệu có 10.000 mẫu, buffer capacity 200. Theo reservoir sampling, xác suất một mẫu cụ thể trong luồng được giữ sau khi đã quan sát toàn bộ là bao nhiêu?

### Bài 4 — EWC penalty

Một tham số có Fisher importance \(F_i=4\), tham số cũ \(\theta_i^*=1\), tham số hiện tại \(\theta_i=1.5\), \(\lambda=2\). Tính thành phần penalty EWC của tham số đó theo công thức có hệ số một nửa.

### Bài 5 — Stability và plasticity

EWC lambda rất lớn làm accuracy task cũ giữ tốt nhưng task mới học rất kém. Đây là trade-off nào? Nên điều chỉnh gì?

### Bài 6 — Distillation

Vì sao LwF có thể gặp khó khi dữ liệu task mới không chứa những input patterns từng xuất hiện ở task cũ?

### Bài 7 — BWT

Một mô hình có \(A_{2,1}=0.85\), \(A_{3,1}=0.75\), \(A_{3,2}=0.80\), \(A_{1,1}=0.90\), \(A_{2,2}=0.82\). Với 3 task, tính BWT sau task 3 theo công thức trong bài.

### Bài 8 — Chọn phương pháp

Một tổ chức không được phép giữ raw data cũ nhưng được phép lưu model weights. Hãy nêu một phương pháp có thể thử và một hạn chế quan trọng.

### Bài 9 — Thiết kế đánh giá

Bạn chỉ báo accuracy trên task mới nhất sau mỗi giai đoạn. Vì sao chưa đủ để đánh giá continual learning? Cần lưu thêm dữ liệu đo nào?

### Lời giải tự đối chiếu

**Bài 1.** Class-incremental learning: số lớp tăng dần và inference không có task ID.

**Bài 2.** Mức giảm tuyệt đối là \(0.90-0.68=0.22\), tức 22 điểm phần trăm. Đây là dấu hiệu forgetting trên task A sau khi học task B.

**Bài 3.** Xác suất giữ một mẫu là \(K/N=200/10.000=0.02\), tức 2%, theo giả định reservoir sampling chuẩn.

**Bài 4.** Penalty \(=\frac{\lambda}{2}F_i(\theta_i-\theta_i^*)^2=1\times4\times0.5^2=1\).

**Bài 5.** Stability quá mạnh làm giảm plasticity. Có thể giảm lambda, kiểm tra scale Fisher, dùng replay hoặc tăng khả năng thích nghi ở một số layer.

**Bài 6.** Teacher chỉ tạo soft targets trên input được đưa vào. Nếu input mới không kích hoạt các vùng biểu diễn liên quan đến task cũ, student không nhận đủ tín hiệu để bảo toàn hành vi trên toàn phân phối cũ.

**Bài 7.** BWT \(=[(A_{3,1}-A_{1,1})+(A_{3,2}-A_{2,2})]/2=[(0.75-0.90)+(0.80-0.82)]/2=(-0.15-0.02)/2=-0.085\).

**Bài 8.** Có thể thử LwF/distillation vì chỉ cần teacher và dữ liệu task mới trong bước học. Hạn chế: teacher có thể không cung cấp đủ thông tin về task cũ nếu dữ liệu mới khác domain hoặc không chứa patterns cũ.

**Bài 9.** Accuracy task mới nhất không cho biết mô hình còn nhớ task trước hay không. Cần accuracy matrix sau mỗi task, final average accuracy, forgetting, BWT và nếu phù hợp FWT; đồng thời giữ validation/test cố định cho từng task.

## 19. Checklist thiết kế continual learning

- [ ] Xác định rõ task-incremental, domain-incremental hay class-incremental.
- [ ] Xác định task ID có sẵn ở train và inference hay không.
- [ ] Định nghĩa task order và cách tạo stream.
- [ ] Có sequential fine-tuning baseline.
- [ ] Có joint-training reference nếu điều kiện cho phép.
- [ ] Định nghĩa memory budget theo mẫu, bytes và tham số.
- [ ] Kiểm tra quyền lưu raw data và chính sách privacy.
- [ ] Chọn replay, regularization, distillation, isolation hoặc gradient constraints theo ràng buộc.
- [ ] Nếu dùng replay, ghi buffer policy và sampling ratio.
- [ ] Nếu dùng EWC, ghi cách ước lượng Fisher, số mẫu và lambda.
- [ ] Nếu dùng LwF, ghi teacher, temperature và output mapping.
- [ ] Kiểm soát class mapping khi thêm lớp.
- [ ] Đánh giá tất cả task đã học sau mỗi giai đoạn.
- [ ] Lưu accuracy matrix và công thức forgetting/BWT/FWT.
- [ ] Dùng cùng task order và seeds giữa phương pháp.
- [ ] Báo training time, memory, parameters và inference cost.
- [ ] Không dùng dữ liệu/nhãn tương lai trước thời điểm task đến.
- [ ] Phân tích stability-plasticity và negative transfer.
- [ ] Báo mean/std hoặc confidence interval qua nhiều seeds.
- [ ] Lưu model, buffer policy, task order và evaluation protocol để tái lập.

**Ghi nhớ:** Continual learning học theo chuỗi tác vụ trong điều kiện dữ liệu cũ có thể bị giới hạn. Catastrophic forgetting xảy ra khi cập nhật cho task mới làm giảm hiệu năng task cũ. Replay ôn lại ví dụ; EWC/SI/MAS bảo vệ tham số quan trọng; LwF giữ hành vi teacher; parameter isolation dành vùng tham số riêng; GEM/A-GEM ràng buộc gradient. Đánh giá cần lưu accuracy matrix sau từng task và báo average accuracy, forgetting, BWT/FWT cùng memory và compute budget. Không chỉ nhìn task mới nhất: mục tiêu là **học được điều mới mà vẫn giữ được kiến thức cần thiết đã học trước đó**.
