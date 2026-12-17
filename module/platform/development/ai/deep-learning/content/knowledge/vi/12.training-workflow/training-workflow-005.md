# Thiết lập epoch, số bước, checkpoint và tiêu chí dừng

Huấn luyện một mạng nơ-ron không chỉ là chọn kiến trúc, loss và optimizer. Nhóm còn phải quyết định **đi qua dữ liệu bao nhiêu lần, cập nhật tham số bao nhiêu bước, đánh giá vào thời điểm nào, lưu trạng thái nào để có thể tiếp tục, và dừng dựa trên tiêu chí gì**. Những quyết định này tác động đến chất lượng mô hình, chi phí GPU, khả năng phục hồi khi gián đoạn và độ tin cậy của kết quả thực nghiệm.

Bài học thuộc chương **Quy trình huấn luyện** của mô-đun **AI_DEEP_LEARNING**. Mô-đun hướng tới thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm. Một quy trình được định nghĩa rõ giúp các nhóm so sánh mô hình trên cùng ngân sách và giải thích được vì sao một thí nghiệm dừng ở checkpoint cụ thể.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **epoch**, **batch**, **microbatch**, **iteration** và **optimizer step**.
2. Tính số batch và số lần cập nhật tham số từ kích thước tập dữ liệu, batch size và gradient accumulation.
3. Chọn giới hạn epoch/step, lịch validation và cách theo dõi learning-rate scheduler phù hợp.
4. Phân biệt checkpoint **latest**, **best** và checkpoint định kỳ; xác định trạng thái cần lưu để resume.
5. Thiết kế tiêu chí dừng dựa trên validation, patience, min_delta, ngân sách tính toán và giới hạn bước.
6. Viết vòng huấn luyện PyTorch có lưu/khôi phục trạng thái và tránh những lỗi thường gặp.

## 2. Các đơn vị trong một quy trình huấn luyện

### Epoch là gì?

Một **epoch** thường được hiểu là một lượt mô hình xử lý hết tập huấn luyện theo quy tắc lấy mẫu đã chọn. Nếu tập có $N$ mẫu và DataLoader tạo batch có kích thước tối đa $B$, số batch trong một epoch là:

$$
S_{\mathrm{epoch}}=
\begin{cases}
\left\lceil N/B\right\rceil,&\text{nếu giữ batch cuối không đầy},\\
\left\lfloor N/B\right\rfloor,&\text{nếu dùng drop\_last=True}.
\end{cases}
$$

Định nghĩa “một epoch” phụ thuộc sampler. Nếu sampler lấy mẫu có hoàn lại, dùng dữ liệu vô hạn, lấy một phần dữ liệu hoặc phân phối mẫu theo trọng số, epoch có thể là **một số lượt lấy mẫu được quy ước**, không nhất thiết mỗi mẫu xuất hiện đúng một lần. Vì vậy, trong báo cáo nên ghi rõ số mẫu/lượt lấy mẫu và sampler thay vì chỉ ghi số epoch.

### Batch, microbatch và iteration

- **Batch:** nhóm mẫu được đưa vào một lần forward để tính loss.
- **Microbatch:** một phần nhỏ của batch hiệu dụng, thường dùng khi GPU RAM không đủ chứa toàn bộ batch.
- **Iteration:** từ này đôi khi được dùng cho một lần xử lý batch, đôi khi cho một lần cập nhật optimizer. Vì cách dùng không thống nhất, báo cáo nên nêu rõ iteration đang chỉ **forward/backward** hay **optimizer update**.
- **Optimizer step:** lần gọi cập nhật tham số, thường là `optimizer.step()` sau khi gradient được tính và có thể được tích lũy.

Trong trường hợp đơn giản không tích lũy gradient, mỗi batch thường tạo một optimizer step. Với gradient accumulation, nhiều microbatch đóng góp vào gradient rồi mới thực hiện một optimizer step.

### Global batch size và gradient accumulation

Nếu mỗi GPU xử lý $B_{\mathrm{device}}$ mẫu, có $W$ tiến trình/GPU đồng bộ gradient, và tích lũy $A$ microbatch trước một lần cập nhật, batch hiệu dụng gần đúng là:

$$
B_{\mathrm{effective}}=B_{\mathrm{device}}\times W\times A.
$$

Công thức này giả định mỗi tiến trình có cùng batch size và gradient được đồng bộ đúng cách. Với batch cuối nhỏ, sampler không đều hoặc loss được chuẩn hóa khác nhau, số mẫu thực tế trong một lần cập nhật có thể khác.

**Ví dụ:** mỗi GPU dùng batch 8, có 4 GPU và tích lũy 2 microbatch:

$$
B_{\mathrm{effective}}=8\times4\times2=64.
$$

Tuy vậy, BatchNorm vẫn thường tính thống kê trên **microbatch tại mỗi tiến trình** nếu không dùng cơ chế đồng bộ phù hợp; gradient accumulation không biến thống kê BatchNorm thành thống kê của batch 64.

## 3. Tính số bước từ tập dữ liệu

Giả sử:

- Tập train có $N=10\,000$ mẫu.
- Batch size trên một tiến trình là $B=64$.
- DataLoader giữ batch cuối chưa đầy (`drop_last=False`).
- Chưa dùng gradient accumulation và chưa phân tán nhiều GPU.

Số batch mỗi epoch:

$$
S_{\mathrm{epoch}}=\left\lceil\frac{10\,000}{64}\right\rceil
=157.
$$

Nếu huấn luyện 20 epoch:

$$
S_{\mathrm{total}}=20\times157=3\,140
$$

lần cập nhật optimizer (trong cấu hình đơn giản này).

Nếu dùng `drop_last=True`, mỗi epoch chỉ có:

$$
\left\lfloor\frac{10\,000}{64}\right\rfloor=156
$$

batch; còn 16 mẫu không được sử dụng trong epoch đó. Khi sampler xáo trộn lại mỗi epoch, nhóm mẫu bị bỏ có thể thay đổi. `drop_last` có thể hữu ích để tránh batch cuối quá nhỏ trong một số mô hình, nhưng không nên bật mà không ghi nhận ảnh hưởng tới dữ liệu được nhìn thấy.

### Khi có gradient accumulation

Giả sử mỗi epoch có 157 microbatch và tích lũy $A=4$ microbatch cho một cập nhật:

- Nếu bỏ nhóm cuối chưa đủ 4 microbatch: $\lfloor157/4\rfloor=39$ optimizer steps.
- Nếu vẫn cập nhật nhóm cuối gồm 1 microbatch: có $\lceil157/4\rceil=40$ optimizer steps.

Nếu nhóm cuối có ít microbatch hơn, cần chuẩn hóa loss/gradient theo **số mẫu thực tế của nhóm**. Cách đơn giản chia mọi loss cho 4 rồi cập nhật nhóm cuối chỉ có 1 microbatch sẽ làm gradient nhóm cuối nhỏ hơn dự kiến. Có thể bỏ nhóm cuối chưa đầy, hoặc tính hệ số chia theo số microbatch/mẫu thực tế của nhóm cuối. Nếu kích thước microbatch không bằng nhau, nên chuẩn hóa theo số mẫu chứ không chỉ số microbatch.

### Khi huấn luyện phân tán

Với DistributedDataParallel (DDP), mỗi tiến trình thường nhìn thấy một phần dữ liệu qua `DistributedSampler`. `len(train_loader)` thường là số batch **trên mỗi tiến trình**, không phải tổng batch của tất cả GPU. Một lần optimizer update đồng bộ trên DDP là một cập nhật toàn cục, không nhân `global_step` lên theo số GPU.

Nếu sampler yêu cầu xáo trộn theo epoch, cần gọi `sampler.set_epoch(epoch)` để các tiến trình có thứ tự lấy mẫu mới theo quy tắc của sampler. Ghi lại world size, batch size mỗi GPU, accumulation steps, sampler và `drop_last` để người khác có thể hiểu chính xác ngân sách huấn luyện.

## 4. Chọn số epoch hay số optimizer steps?

Không có một con số epoch phù hợp cho mọi mô hình. Cùng 30 epoch có thể tương đương lượng cập nhật rất khác nhau nếu dataset, batch size, sampler hoặc accumulation thay đổi.

| Cách đặt giới hạn | Khi hữu ích | Điểm cần ghi |
| --- | --- | --- |
| **Max epochs** | Dataset hữu hạn, muốn mỗi epoch tương ứng một lượt dữ liệu rõ ràng | Kích thước dataset, sampler, batch size và số batch/epoch. |
| **Max optimizer steps** | So sánh cấu hình với batch size khác nhau hoặc huấn luyện trên stream dữ liệu | Định nghĩa một step là lần cập nhật tham số; ghi effective batch size. |
| **Max wall-clock time** | GPU có ngân sách thời gian cố định hoặc job bị preempt | Thời gian bắt đầu/kết thúc, thời gian validation và checkpoint. |
| **Early stopping** | Muốn dừng khi validation không cải thiện đủ lâu | Metric, chiều tốt hơn, min_delta, patience và lịch validation. |
| **Kết hợp giới hạn** | Cần một chặn an toàn cho job có tiêu chí chất lượng | Dừng khi chạm bất kỳ giới hạn cứng nào hoặc đạt điều kiện dừng đã định. |

Một cấu hình thực tế thường có `max_epochs` hoặc `max_steps` làm giới hạn cứng, kèm early stopping dựa trên validation. Giới hạn cứng bảo đảm job không chạy vô hạn nếu metric không ổn định hoặc validation bị lỗi.

### Chọn batch size trước khi chốt số bước

Batch size ảnh hưởng đến:

- **Số cập nhật trong một epoch:** batch càng lớn, thường càng ít optimizer steps cho cùng số mẫu.
- **Nhiễu gradient:** batch nhỏ thường tạo gradient nhiễu hơn; điều này có thể ảnh hưởng tổng quát hóa và độ ổn định.
- **Bộ nhớ và throughput:** batch lớn có thể tận dụng phần cứng tốt hơn tới một giới hạn, nhưng cũng có thể gây thiếu RAM/VRAM.
- **Batch-dependent layers:** BatchNorm và một số phép tính khác phụ thuộc nhóm mẫu trong forward.
- **Learning rate:** khi đổi batch size, lịch learning rate và số bước warmup có thể cần được đánh giá lại.

Không nên giữ nguyên `max_steps` trong khi tăng batch size rồi kết luận mô hình mới đã nhìn thấy lượng dữ liệu tương đương. Số mẫu xử lý và số lần cập nhật là hai đại lượng khác nhau; cả hai đều cần theo dõi.

## 5. Lịch validation và cách chọn checkpoint

Validation dùng để theo dõi khả năng tổng quát hóa và lựa chọn cấu hình/checkpoint. Validation **không phải** tập để cập nhật trọng số theo gradient thông thường.

### Chọn tần suất validation

Có thể đánh giá:

- **Mỗi epoch:** dễ giải thích khi epoch là một lượt dữ liệu hữu hạn và validation không quá tốn kém.
- **Mỗi $K$ optimizer steps:** phù hợp khi epoch dài, dữ liệu stream hoặc muốn dừng theo step.
- **Theo thời gian:** hữu ích khi job chạy liên tục hoặc có giới hạn wall-clock, nhưng phải ghi rõ thời điểm đánh giá.

Validation quá thường xuyên làm tốn thời gian và tạo nhiều cơ hội vô tình chọn theo nhiễu. Validation quá thưa có thể bỏ lỡ thời điểm tốt hoặc khiến early stopping phản ứng muộn. Nên xác định lịch trước và giữ nhất quán giữa các cấu hình so sánh.

### Chọn metric chính

Metric phải gắn với mục tiêu:

| Nhiệm vụ | Metric có thể dùng để chọn checkpoint | Ví dụ chiều tốt hơn |
| --- | --- | --- |
| Phân loại cân bằng | Accuracy, macro-F1 | Lớn hơn |
| Phân loại lệch lớp | Macro-F1, PR-AUC lớp dương, recall tại precision yêu cầu | Lớn hơn |
| Hồi quy | MAE, RMSE | Nhỏ hơn |
| Segmentation | Mean IoU, Dice theo lớp, metric vùng nhỏ | Lớn hơn |
| Mô hình ngôn ngữ | Validation loss hoặc perplexity | Loss/perplexity nhỏ hơn |
| Dự báo chuỗi thời gian | MAE/RMSE theo horizon, MASE nếu phù hợp | Thường nhỏ hơn |

Không chọn metric chỉ vì framework dễ tính. Nếu bài toán quan trọng lớp hiếm, accuracy có thể che giấu việc mô hình bỏ qua lớp đó. Với segmentation, phải thống nhất cách tính foreground/background, ảnh rỗng và macro/micro trước khi so sánh.

### Best checkpoint và latest checkpoint

Nên phân biệt ít nhất:

- **Latest/last:** trạng thái mới nhất đã lưu, dùng để tiếp tục huấn luyện sau gián đoạn.
- **Best:** trạng thái có metric validation tốt nhất theo tiêu chí đã chọn, dùng làm ứng viên phát hành hoặc đánh giá cuối.
- **Periodic checkpoints:** các trạng thái lưu theo khoảng step/epoch để giảm lượng công việc mất khi job bị dừng đột ngột.

Checkpoint mới nhất không nhất thiết là checkpoint tốt nhất. Sau khi validation đạt đỉnh, mô hình có thể tiếp tục overfit và metric giảm. Vì thế không nên luôn dùng checkpoint ở epoch cuối làm mô hình cuối cùng.

## 6. Checkpoint lưu những gì?

**Checkpoint huấn luyện** cần đủ thông tin để khôi phục quá trình gần với trạng thái trước khi dừng. Chỉ lưu `model.state_dict()` thường đủ để nạp trọng số cho inference, nhưng **không đủ để resume chính xác optimizer và lịch học**.

| Thành phần | Vì sao cần |
| --- | --- |
| `model_state_dict` | Trọng số và buffer của mô hình; gồm cả running statistics của BatchNorm. |
| `optimizer_state_dict` | Momentum, moving averages của Adam/AdamW, bộ đếm step và trạng thái optimizer khác. |
| `scheduler_state_dict` | Trạng thái lịch learning rate, số epoch/step đã qua và các bộ đếm liên quan. |
| `scaler_state_dict` | Trạng thái GradScaler nếu dùng mixed precision FP16. |
| `epoch` và `global_step` | Biết vị trí đã hoàn thành và số lần cập nhật optimizer. |
| `best_metric` và `patience_counter` | Tiếp tục chọn best checkpoint và early stopping không bị reset ngoài ý muốn. |
| Cấu hình thí nghiệm | Batch size, accumulation, learning rate, loss, dataset/version, seed, scheduler, kiến trúc. |
| Trạng thái RNG | Hỗ trợ tái lập thứ tự ngẫu nhiên, augmentation, dropout và các phép lấy mẫu. |
| Trạng thái sampler/data cursor (nếu cần) | Hỗ trợ tiếp tục đúng vị trí trong epoch hoặc thứ tự mẫu. |

Với mô hình phân tán, còn phải xác định cách lưu checkpoint đồng bộ, rank nào ghi, và trạng thái sampler/tiến trình có cần khôi phục. Thường chỉ **rank 0** ghi file chung để tránh nhiều tiến trình ghi đè cùng một đường dẫn.

### Lưu checkpoint ở thời điểm nào?

- **Cuối epoch:** đơn giản, dễ resume từ đầu epoch tiếp theo; có thể mất phần công việc của epoch đang chạy nếu job bị dừng.
- **Mỗi $K$ optimizer steps:** giảm lượng công việc có thể mất; cần lưu `global_step` và nếu muốn resume giữa epoch thì còn phải lưu trạng thái sampler/data cursor.
- **Trước/sau một thay đổi quan trọng:** ví dụ trước fine-tuning, trước thay scheduler, hoặc sau giai đoạn warmup.
- **Khi metric validation cải thiện:** lưu riêng best checkpoint.

Nếu checkpoint ở giữa một nhóm gradient accumulation, chỉ lưu model/optimizer là chưa đủ để khôi phục đúng gradient đang tích lũy. Cách đơn giản là checkpoint **sau optimizer step**, khi đã xử lý gradient của nhóm và ở trạng thái nhất quán; nếu buộc phải lưu giữa nhóm, cần lưu thêm gradient buffers và trạng thái accumulation.

### Lưu an toàn và không ghi đè file tốt

Đối với checkpoint quan trọng, có thể ghi ra file tạm rồi đổi tên khi ghi hoàn tất. Điều này giảm nguy cơ để lại file đích bị ghi dở nếu tiến trình bị gián đoạn giữa lúc lưu. Nên giữ ít nhất một checkpoint trước đó hoặc dùng cơ chế versioned storage nếu hệ thống yêu cầu khả năng phục hồi cao hơn.

## 7. Early stopping và tiêu chí dừng

**Early stopping** dừng huấn luyện khi metric validation không cải thiện đủ lâu theo một quy tắc đã định. Nó là một tiêu chí chọn thời điểm dừng, không thay thế giới hạn cứng về epoch/step/time.

### Minimize và maximize

Ví dụ:

- Validation loss, MAE, RMSE: **càng nhỏ càng tốt**.
- Accuracy, F1, IoU, Dice: **càng lớn càng tốt**.

Không nên viết một đoạn early stopping giả định metric luôn phải giảm. Cần khai báo rõ `mode="min"` hoặc `mode="max"`.

### Patience và min_delta

- **Patience:** số lần validation liên tiếp không có cải thiện đủ mức trước khi dừng.
- **Min delta:** mức cải thiện tối thiểu được coi là có ý nghĩa theo quy ước.
- **Warmup/start epoch:** số epoch/step đầu tiên chưa áp dụng early stopping, nếu mô hình cần thời gian khởi động.

Giả sử validation loss được đo mỗi epoch, `mode="min"`, `min_delta=0.002`, `patience=4`. Nếu loss tốt nhất hiện tại là 0.500, một giá trị 0.499 không được coi là cải thiện đủ mức; 0.497 có thể được coi là cải thiện. Sau bốn lần validation liên tiếp không có cải thiện đủ mức, dừng theo quy tắc.

**Patience đếm số lần kiểm tra validation**, không nhất thiết là số epoch. Nếu validation chạy mỗi 500 optimizer steps, `patience=4` tương ứng bốn lần kiểm tra như vậy. Khi đổi lịch validation, ý nghĩa thời gian của patience cũng đổi.

### Early stopping không nên chỉ dựa vào một con số

Nên kết hợp:

- Metric chính phù hợp với mục tiêu nghiệp vụ.
- Giới hạn `max_epochs` hoặc `max_steps`.
- Ngưỡng thời gian/tài nguyên nếu có.
- Theo dõi train loss và validation loss để nhận diện overfitting hoặc underfitting.
- Kiểm tra metric theo lớp/nhóm dữ liệu, nhất là khi dữ liệu lệch lớp.
- Chọn best checkpoint, sau đó khôi phục best trước khi đánh giá test cuối.

Nếu validation metric dao động mạnh, có thể tăng kích thước validation, đánh giá theo lịch hợp lý, xem xét smoothing chỉ để **theo dõi** hoặc tăng số seed. Không nên làm mượt số liệu rồi che đi metric gốc; phải lưu cả giá trị thô và quy tắc quyết định.

### Dừng vì đạt ngưỡng so với dừng vì hết patience

Hai điều kiện này khác nhau:

- **Threshold stopping:** dừng khi metric đạt mức tối thiểu đã xác định trước, ví dụ recall foreground vượt ngưỡng và false-positive rate dưới giới hạn.
- **Patience stopping:** dừng khi không có cải thiện đủ mức trong nhiều lần kiểm tra.

Có thể kết hợp: dừng khi đạt ngưỡng chất lượng; nếu không đạt, dừng khi patience hết hoặc chạm max steps/time. Khi đó báo cáo rõ mô hình dừng vì **đạt mục tiêu** hay vì **hết ngân sách/không cải thiện**.

## 8. Ví dụ PyTorch: training loop, validation, best và latest

Ví dụ sau minh họa một mô hình phân loại có thể chạy với DataLoader thật. Phần tạo `train_loader` và `valid_loader` phụ thuộc dataset của dự án nên được ký hiệu là bước chuẩn bị trước. Validation dùng `eval()` và `inference_mode()` để BN/Dropout hoạt động theo chế độ đánh giá và không lưu đồ thị gradient.

```python
import math
import os
from pathlib import Path

import torch
from torch import nn


def run_validation(model, loader, criterion, device):
    model.eval()
    total_loss = 0.0
    total_correct = 0
    total_examples = 0

    with torch.inference_mode():
        for x, y in loader:
            x = x.to(device)
            y = y.to(device)
            logits = model(x)
            loss = criterion(logits, y)

            batch_size = y.size(0)
            total_loss += loss.item() * batch_size
            total_correct += (logits.argmax(dim=1) == y).sum().item()
            total_examples += batch_size

    if total_examples == 0:
        raise ValueError("Validation loader không có mẫu")

    return {
        "loss": total_loss / total_examples,
        "accuracy": total_correct / total_examples,
    }


def save_checkpoint(path, model, optimizer, scheduler,
                    epoch, global_step, best_loss, bad_checks):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    state = {
        "epoch": epoch,  # epoch vừa hoàn tất
        "global_step": global_step,  # số optimizer updates
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "scheduler_state_dict": (
            scheduler.state_dict() if scheduler is not None else None
        ),
        "best_loss": best_loss,
        "bad_checks": bad_checks,
    }

    temporary_path = path.with_suffix(path.suffix + ".tmp")
    torch.save(state, temporary_path)
    os.replace(temporary_path, path)  # đổi tên sau khi ghi hoàn tất


# Giả định train_loader và valid_loader đã được tạo.
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = nn.Sequential(
    nn.Flatten(),
    nn.Linear(28 * 28, 128),
    nn.ReLU(),
    nn.Linear(128, 10),
).to(device)

criterion = nn.CrossEntropyLoss()
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
scheduler = torch.optim.lr_scheduler.StepLR(
    optimizer, step_size=5, gamma=0.5
)

max_epochs = 30
patience = 5
min_delta = 1e-3
best_loss = math.inf
bad_checks = 0
global_step = 0

for epoch in range(max_epochs):
    model.train()
    running_loss = 0.0
    seen = 0

    for x, y in train_loader:
        x = x.to(device)
        y = y.to(device)

        optimizer.zero_grad(set_to_none=True)
        logits = model(x)
        loss = criterion(logits, y)
        loss.backward()
        optimizer.step()

        global_step += 1
        running_loss += loss.item() * y.size(0)
        seen += y.size(0)

    if seen == 0:
        raise ValueError("Train loader không có mẫu")
    train_loss = running_loss / seen

    # Validation không cập nhật optimizer hoặc BN running statistics.
    metrics = run_validation(model, valid_loader, criterion, device)
    valid_loss = metrics["loss"]

    # StepLR ở ví dụ này được gọi một lần sau mỗi epoch.
    scheduler.step()

    improved = valid_loss < best_loss - min_delta
    if improved:
        best_loss = valid_loss
        bad_checks = 0
        save_checkpoint(
            "checkpoints/best.pt", model, optimizer, scheduler,
            epoch, global_step, best_loss, bad_checks
        )
    else:
        bad_checks += 1

    # Latest được lưu dù có cải thiện hay không, để resume.
    save_checkpoint(
        "checkpoints/latest.pt", model, optimizer, scheduler,
        epoch, global_step, best_loss, bad_checks
    )

    print(
        f"epoch={epoch + 1} step={global_step} "
        f"train_loss={train_loss:.4f} "
        f"valid_loss={valid_loss:.4f} "
        f"valid_acc={metrics['accuracy']:.4f}"
    )

    if bad_checks >= patience:
        print("Early stopping: validation loss không cải thiện đủ lâu.")
        break
```

Ví dụ trên giả định bài toán phân loại chỉ số lớp và validation loss được tính trung bình theo số mẫu. Trong dự án thật:

- Thêm `max_steps` nếu cần giới hạn số optimizer update độc lập với epoch.
- Thêm cấu hình, RNG states, AMP scaler và sampler state vào checkpoint nếu cần resume chi tiết hơn.
- Nếu dùng `ReduceLROnPlateau`, gọi `scheduler.step(valid_loss)` **sau validation** thay cho `StepLR` ở ví dụ. Không gọi đồng thời hai scheduler trừ khi thiết kế rõ.
- Với metric cần maximize như F1/IoU, đổi điều kiện cải thiện và giá trị khởi tạo best tương ứng.
- Chỉ ghi file từ rank được chọn trong huấn luyện phân tán, thường là rank 0.

## 9. Resume training từ checkpoint

Để tiếp tục huấn luyện, cần khởi tạo **cùng kiến trúc**, optimizer và scheduler tương ứng trước khi load trạng thái. Sau đó khôi phục state dict, bộ đếm và vị trí epoch.

```python
import torch

checkpoint = torch.load(
    "checkpoints/latest.pt",
    map_location=device,
    weights_only=False,  # chỉ tải checkpoint đáng tin cậy do mình tạo
)

model.load_state_dict(checkpoint["model_state_dict"])
optimizer.load_state_dict(checkpoint["optimizer_state_dict"])

if scheduler is not None and checkpoint["scheduler_state_dict"] is not None:
    scheduler.load_state_dict(checkpoint["scheduler_state_dict"])

start_epoch = checkpoint["epoch"] + 1
global_step = checkpoint["global_step"]
best_loss = checkpoint["best_loss"]
bad_checks = checkpoint["bad_checks"]

print("Resume từ epoch:", start_epoch)
print("Optimizer steps đã hoàn tất:", global_step)
```

`weights_only=False` cho phép nạp checkpoint chứa các đối tượng/trạng thái Python ngoài tensor trong các phiên bản PyTorch hỗ trợ tham số này; chỉ dùng với file **đáng tin cậy** vì cơ chế pickle có thể thực thi nội dung không an toàn. Nếu chỉ cần trọng số inference, ưu tiên định dạng/tải state dict tensor phù hợp và không mở rộng quyền giải tuần tự hóa không cần thiết. API mặc định `torch.load` có thể thay đổi theo phiên bản; cần kiểm tra tài liệu của phiên bản triển khai.

### Vì sao load model thôi chưa phải resume?

Với Adam/AdamW, optimizer lưu các moving averages của gradient và bộ đếm cập nhật. Nếu chỉ load trọng số mô hình nhưng tạo optimizer mới:

- Trạng thái momentum/ước lượng moment bị mất.
- Learning-rate scheduler có thể chạy lại từ đầu hoặc lệch vị trí.
- Early stopping có thể bị reset best metric và patience.
- Thứ tự dữ liệu/augmentation có thể khác.

Đó là **fine-tune/restart từ trọng số đã học**, không phải resume chính xác cùng một quá trình.

### Tái lập chính xác đến đâu?

Để resume gần như liên tục, có thể lưu thêm trạng thái RNG:

```python
import random
import torch


def capture_rng_state():
    return {
        "python": random.getstate(),
        "torch_cpu": torch.get_rng_state(),
        "torch_cuda": (
            torch.cuda.get_rng_state_all()
            if torch.cuda.is_available() else None
        ),
    }


def restore_rng_state(state):
    random.setstate(state["python"])
    torch.set_rng_state(state["torch_cpu"])
    if torch.cuda.is_available() and state["torch_cuda"] is not None:
        torch.cuda.set_rng_state_all(state["torch_cuda"])
```

Thêm kết quả `capture_rng_state()` vào checkpoint và gọi `restore_rng_state()` khi resume **trước khi tạo iterator tiếp theo của DataLoader**. Nếu pipeline dùng NumPy, lưu cả NumPy RNG; nếu DataLoader có generator riêng, lưu/khôi phục trạng thái generator đó.

Ngay cả khi lưu RNG, tái lập bit-for-bit còn phụ thuộc:

- Thứ tự mẫu và vị trí hiện tại trong sampler/DataLoader.
- RNG bên trong worker, augmentation và transform ngẫu nhiên.
- Thuật toán CUDA/cuDNN có tính xác định hay không.
- Phiên bản framework, driver, phần cứng và cấu hình phân tán.
- Checkpoint được lưu ở ranh giới optimizer step hay giữa một nhóm accumulation.

Vì vậy, resume ở **cuối epoch** thường đơn giản hơn resume giữa epoch. Nếu yêu cầu tiếp tục chính xác giữa epoch, cần lưu data cursor/sampler state và trạng thái worker phù hợp; chỉ lưu `epoch` và `global_step` không đủ.

## 10. Lịch learning rate gắn với epoch hay step?

Scheduler có thể được thiết kế theo epoch, optimizer step hoặc metric validation:

| Scheduler/kiểu lịch | Thời điểm gọi thường gặp | Điều cần lưu ý |
| --- | --- | --- |
| StepLR/MultiStepLR theo epoch | Sau epoch, theo quy ước cấu hình | `step_size` thường được hiểu là số lần gọi scheduler; phải thống nhất đơn vị. |
| Linear warmup/cosine theo step | Sau mỗi optimizer update | Tổng số bước cần tính đúng từ loader, accumulation và giới hạn step. |
| OneCycleLR | Thường sau mỗi optimizer update | `total_steps` hoặc `epochs × steps_per_epoch` phải khớp kế hoạch thực tế. |
| ReduceLROnPlateau | Sau validation khi có metric | Truyền đúng metric và đúng chiều minimize/maximize. |

**Không gọi scheduler theo microbatch nếu lịch được định nghĩa theo optimizer update.** Khi dùng accumulation, số lần gọi scheduler thường phải theo số lần cập nhật thực sự. Nếu AMP bỏ qua optimizer step do gradient không hữu hạn, cách đồng bộ scheduler với số update thành công cần được xử lý theo thiết kế/framework.

Khi thay batch size, số optimizer steps mỗi epoch thay đổi; nếu scheduler chạy theo step, lịch học có thể kết thúc ở thời điểm dữ liệu khác. Ghi rõ:

- `scheduler_unit`: epoch hay optimizer step.
- `warmup_steps` hoặc `warmup_epochs`.
- `total_steps`/`total_epochs`.
- Thứ tự gọi scheduler so với optimizer.
- Cách xử lý khi resume và khi job dừng sớm.

## 11. Chọn tiêu chí dừng theo mục tiêu nhiệm vụ

Tiêu chí dừng phải phản ánh chất lượng cần đạt và rủi ro của bài toán, không chỉ sự tiện lợi của một metric:

| Nhiệm vụ | Metric/điều kiện theo dõi | Ví dụ chiều tốt hơn |
| --- | --- | --- |
| Phân loại lỗi hiếm | Recall tại precision tối thiểu, PR-AUC, macro-F1 | Lớn hơn |
| Segmentation vùng nhỏ | Dice/IoU theo lớp, recall vùng, FP trên ảnh rỗng | Lớn hơn |
| Dự báo chuỗi thời gian | MAE/RMSE theo horizon, metric theo miền/thời điểm | Thường nhỏ hơn |
| Mô hình ngôn ngữ | Validation loss/perplexity, chất lượng task downstream | Loss/perplexity nhỏ hơn |
| GNN trên đồ thị | Macro-F1/AUC hoặc metric link prediction | Theo metric đã định nghĩa |
| Huấn luyện có ngân sách cứng | Max steps/wall-clock | Chạm giới hạn thì dừng an toàn |

Một mô hình có thể tiếp tục giảm train loss nhưng validation loss tăng. Đây là dấu hiệu overfitting có thể có, nhưng cũng cần kiểm tra validation có đại diện, metric có nhiễu, split có đúng và learning rate có phù hợp. Early stopping không thể thay thế việc phát hiện lỗi dữ liệu hoặc leakage.

### Dừng vì đạt ngưỡng so với dừng vì hết patience

Hai điều kiện này khác nhau:

- **Threshold stopping:** dừng khi metric đạt mức tối thiểu đã xác định trước, ví dụ recall foreground vượt ngưỡng và false-positive rate dưới giới hạn.
- **Patience stopping:** dừng khi không có cải thiện đủ mức trong nhiều lần kiểm tra.

Có thể kết hợp: dừng khi đạt ngưỡng chất lượng; nếu không đạt, dừng khi patience hết hoặc chạm max steps/time. Khi đó báo cáo rõ mô hình dừng vì **đạt mục tiêu** hay vì **hết ngân sách/không cải thiện**.

## 12. Ví dụ tính ngân sách huấn luyện

Giả sử dataset có 48.000 mẫu, batch size mỗi GPU là 32, dùng 2 GPU đồng bộ, accumulation 2 microbatch, `drop_last=True`, huấn luyện dự kiến 12 epoch.

Số mẫu mỗi rank (giả sử sampler chia đều) khoảng:

$$
N_{\mathrm{rank}}=48\,000/2=24\,000.
$$

Số microbatch mỗi rank trong một epoch:

$$
S_{\mathrm{micro}}=24\,000/32=750.
$$

Với accumulation 2, optimizer steps mỗi epoch:

$$
S_{\mathrm{epoch}}=750/2=375.
$$

Batch hiệu dụng:

$$
B_{\mathrm{effective}}=32\times2\times2=128.
$$

Sau 12 epoch:

$$
S_{\mathrm{total}}=12\times375=4\,500
$$

optimizer updates, tương đương xử lý khoảng $4\,500\times128=576\,000$ lượt mẫu trên toàn bộ các rank, tức $12\times48\,000$. Nếu scheduler warmup 5% tổng số update:

$$
S_{\mathrm{warmup}}=0.05\times4\,500=225
$$

optimizer steps (cần làm tròn theo quy tắc của scheduler).

Các phép tính trên giả định sampler chia đều, batch đầy đủ và mỗi nhóm accumulation đủ 2 microbatch. Nếu dataset không chia hết, dùng padding/repeated indices trong distributed sampler, hoặc bỏ nhóm accumulation cuối, cần tính theo số mẫu thực tế và quy tắc sampler. Không nên chỉ nhân số GPU với số batch trong loader mà không xác định loader trả về số batch **mỗi rank** hay toàn cục.

## 13. Các lỗi thường gặp

1. **Nhầm epoch với optimizer step:** một epoch có thể có hàng trăm hoặc hàng nghìn cập nhật; số epoch không nói hết ngân sách tối ưu.
2. **Đếm microbatch là optimizer step khi có accumulation:** scheduler, log và `global_step` bị lệch.
3. **Quên batch cuối chưa đầy:** công thức dùng ceil nhưng DataLoader lại `drop_last=True`, khiến số step tính trước không khớp.
4. **Tính số step DDP sai:** nhân `len(loader)` với số GPU dù mỗi rank đã có một loader riêng.
5. **Chuẩn hóa sai nhóm accumulation cuối:** chia loss cho số microbatch tối đa dù nhóm cuối chỉ có một phần.
6. **Validation khi model vẫn ở train:** BatchNorm có thể cập nhật running stats bằng validation và Dropout vẫn hoạt động.
7. **Dùng test để early stop hoặc chọn checkpoint:** test không còn độc lập với quá trình chọn mô hình.
8. **Chỉ lưu model weights rồi gọi đó là resume:** optimizer, scheduler, scaler, RNG và sampler state có thể bị mất.
9. **Lưu checkpoint giữa accumulation mà không lưu gradient:** không khôi phục đúng trạng thái cập nhật đang dang dở.
10. **Chỉ giữ best, không giữ latest:** nếu job bị preempt sau best checkpoint, có thể mất nhiều công việc huấn luyện gần đây.
11. **Patience đếm nhầm epoch:** khi validation chạy theo step, patience là số lần kiểm tra, không phải số epoch.
12. **Không định nghĩa chiều metric:** early stopping có thể dừng ngay vì so sánh ngược dấu.
13. **Dừng theo train loss:** có thể tiếp tục overfit dù train loss giảm đều.
14. **Gọi scheduler sai đơn vị:** lịch theo step lại được gọi theo epoch hoặc ngược lại.
15. **Không khôi phục best checkpoint trước test:** báo cáo metric của epoch cuối thay vì checkpoint đã chọn.
16. **Ghi đè checkpoint trực tiếp:** gián đoạn trong lúc ghi có thể làm file đích hỏng; cân nhắc ghi tạm rồi thay thế.
17. **Không lưu cấu hình và phiên bản dữ liệu:** checkpoint có trọng số nhưng không biết đã được train với dữ liệu, loss, batch và lịch học nào.

## 14. Bài tập tự luyện

### Bài A — Tính số batch và optimizer steps

Dataset train có 5.003 mẫu, batch size 32, `drop_last=False`, không dùng accumulation. Hãy tính số batch mỗi epoch và số optimizer steps sau 8 epoch nếu mỗi batch có đúng một lần cập nhật.

### Bài B — Gradient accumulation

Một loader tạo 101 microbatch mỗi epoch. Nhóm tích lũy 4 microbatch trước khi cập nhật:

1. Nếu bỏ nhóm cuối chưa đủ, có bao nhiêu optimizer steps mỗi epoch?
2. Nếu cập nhật cả nhóm cuối 1 microbatch, có bao nhiêu steps?
3. Nếu loss của mọi microbatch đều chia cho 4, nhóm cuối 1 microbatch có gradient trung bình đúng theo nhóm của nó không? Cần điều chỉnh thế nào?

### Bài C — DDP và batch hiệu dụng

Mỗi GPU xử lý 16 mẫu, có 8 GPU đồng bộ gradient và accumulation 2. Tính batch hiệu dụng cho một optimizer update. Nếu `len(train_loader)=500` trên **mỗi rank** và các nhóm accumulation đều đầy đủ, tính optimizer steps mỗi epoch.

### Bài D — Patience và min_delta

Early stopping theo validation loss, `mode="min"`, `min_delta=0.01`, `patience=3`. Best loss hiện tại là 0.50. Bốn lần validation tiếp theo cho kết quả: 0.495, 0.488, 0.489, 0.491. Xác định lần nào được coi là cải thiện đủ mức, bộ đếm patience diễn biến ra sao và khi nào dừng.

### Bài E — Latest và best

Một mô hình có validation F1 tốt nhất ở epoch 12. Sau đó train tiếp tới epoch 20, F1 thấp hơn nhưng checkpoint latest được lưu ở epoch 20. Khi báo cáo kết quả test, checkpoint nào nên được dùng? File nào dùng để resume nếu muốn tiếp tục từ epoch 20? Vì sao nên giữ cả hai?

### Bài F — Nội dung checkpoint

Một nhóm chỉ lưu `model.state_dict()` rồi dừng máy. Khi khởi động lại, nhóm tạo AdamW mới và scheduler cosine mới từ đầu. Hãy nêu những trạng thái đã mất và vì sao kết quả không tương đương resume.

### Bài G — Chọn lịch dừng

Một bài toán phát hiện lỗi hiếm có validation mỗi 400 optimizer steps. Nhóm dùng `patience=5` và dừng ở `max_steps=20.000`. Hãy giải thích patience tương ứng bao nhiêu lần kiểm tra, khi nào max steps có hiệu lực và metric nào có thể phù hợp hơn accuracy.

### Đáp án để tự đối chiếu

**A.** Số batch $=\lceil5\,003/32\rceil=\lceil156.34375\rceil=157$. Không accumulation nên 157 optimizer steps/epoch; 8 epoch có $157\times8=1\,256$ steps.

**B.** Bỏ nhóm cuối: $\lfloor101/4\rfloor=25$ steps. Giữ nhóm cuối: $\lceil101/4\rceil=26$ steps. Nếu mọi microbatch đều chia loss cho 4, nhóm cuối chỉ có một microbatch sẽ có gradient nhỏ bằng một phần tư mức trung bình nhóm thực tế; cần chia cho số microbatch thực tế của nhóm cuối (ở ví dụ là 1) hoặc chuẩn hóa theo tổng số mẫu thực tế, tùy cách giảm loss.

**C.** Batch hiệu dụng $=16\times8\times2=256$. Với 500 microbatch mỗi rank, có $500/2=250$ optimizer steps mỗi epoch. `global_step` tăng 250 lần, không phải 2.000 lần.

**D.** Min loss cần giảm ít nhất 0.01 so với best 0.50, tức phải thấp hơn 0.49 (theo quy ước cải thiện `best - min_delta`). 0.495 chưa đủ: bad_checks=1. 0.488 đủ: cập nhật best=0.488, reset về 0. 0.489 không đủ cải thiện so với 0.488: 1. 0.491 không đủ: 2. Chưa dừng vì patience=3; cần thêm một lần validation liên tiếp không cải thiện đủ mức để dừng. Lưu ý nếu triển khai dùng điều kiện `<=` thay vì `<`, phải ghi rõ quy ước ở đúng biên.

**E.** Dùng **best epoch 12** để đánh giá test cuối vì đây là checkpoint được chọn theo validation F1. Dùng **latest epoch 20** để resume nếu muốn tiếp tục đúng trạng thái mới nhất. Giữ cả hai vì mục tiêu của chúng khác nhau: chọn mô hình tốt nhất và phục hồi quá trình.

**F.** Mất trạng thái moment và bộ đếm step của AdamW, trạng thái scheduler, vị trí epoch/global step, best metric/patience, scaler nếu có AMP, RNG và sampler/data order. Tạo optimizer/scheduler mới sẽ bắt đầu dynamics cập nhật và lịch learning rate mới; đó là khởi động lại từ weights, không phải resume.

**G.** Patience=5 là 5 **lần kiểm tra validation**, tương ứng khoảng $5\times400=2\,000$ optimizer steps không cải thiện đủ mức (tùy lần kiểm tra đầu và cách reset). Max steps là giới hạn cứng; nếu chưa early-stop thì dừng khi hoàn tất 20.000 updates. Với lớp lỗi hiếm, PR-AUC, recall tại precision tối thiểu, macro-F1 hoặc recall theo lớp thường hữu ích hơn accuracy đơn thuần; metric cuối phải khớp chi phí bỏ sót/báo động giả.

## 15. Checklist trước khi chạy một thí nghiệm dài

- [ ] Định nghĩa rõ một **epoch**, một **microbatch**, một **optimizer step** và một `global_step`.
- [ ] Tính số batch/epoch từ `len(train_loader)` và ghi `drop_last`, sampler, batch size.
- [ ] Nếu dùng DDP, ghi world size và xác nhận loader length là trên mỗi rank.
- [ ] Nếu dùng accumulation, tính batch hiệu dụng và quy tắc chuẩn hóa nhóm cuối.
- [ ] Chọn `max_epochs`, `max_steps` hoặc giới hạn wall-clock; ghi rõ điều kiện dừng cứng.
- [ ] Xác định metric validation chính, chiều minimize/maximize và lịch kiểm tra.
- [ ] Định nghĩa `patience`, `min_delta`, warmup và cách xử lý metric NaN.
- [ ] Lưu riêng checkpoint latest, best và checkpoint định kỳ khi cần.
- [ ] Checkpoint resume gồm model, optimizer, scheduler, scaler, epoch, global step và early-stopping state.
- [ ] Lưu cấu hình, phiên bản dữ liệu, seed và RNG/sampler state theo mức tái lập cần thiết.
- [ ] Lưu checkpoint tại ranh giới cập nhật nhất quán; nếu lưu giữa epoch, ghi data cursor/accumulation state.
- [ ] Validation/test chạy ở `model.eval()` và không cập nhật optimizer; test không tham gia chọn checkpoint.
- [ ] Sau khi dừng, khôi phục best checkpoint và đánh giá test theo giao thức đã định.
- [ ] Báo cáo số mẫu đã xử lý, optimizer steps, thời gian, metric, độ phân tán giữa seed và lý do dừng.

**Kết luận:** Epoch mô tả lượng dữ liệu đi qua, optimizer step mô tả số lần tham số được cập nhật, checkpoint giúp bảo toàn trạng thái và early stopping quyết định khi nào nên dừng dựa trên bằng chứng validation. Khi huấn luyện các mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị trong **AI_DEEP_LEARNING**, phải ghi rõ cả bốn thành phần cùng batch/sampler/scheduler để thí nghiệm có thể phục hồi, tái lập và so sánh công bằng.
