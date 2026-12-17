# Lưu mô hình tốt nhất theo metric và phân biệt với checkpoint gần nhất

Trong quá trình huấn luyện, chất lượng trên tập validation thường không tăng đều theo từng epoch. Training loss có thể tiếp tục giảm trong khi F1, recall, mAP hoặc một metric khác đã đạt đỉnh rồi suy giảm. Vì vậy, **mô hình tốt nhất theo tiêu chí đánh giá** thường không phải mô hình được lưu ở epoch cuối cùng.

Một quy trình huấn luyện đáng tin cậy cần phân biệt hai loại bản lưu:

- **Best checkpoint:** trạng thái được chọn vì đạt kết quả tốt nhất theo metric đã xác định trên validation.
- **Latest checkpoint:** trạng thái mới nhất đã lưu, thường dùng để tiếp tục huấn luyện sau khi bị gián đoạn.

Hai checkpoint phục vụ hai mục tiêu khác nhau. Best checkpoint phục vụ **chọn mô hình để đánh giá cuối hoặc triển khai**; latest checkpoint phục vụ **khôi phục tiến trình tối ưu**. Ghi đè lẫn nhau có thể làm mất mô hình tốt nhất hoặc khiến quá trình resume không còn đúng trạng thái.

Bài học thuộc chương **Quy trình huấn luyện** trong module **AI_DEEP_LEARNING**, nơi người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt best checkpoint, latest checkpoint, weights-only artifact và full training-state checkpoint.
2. Chọn metric validation, chiều tối ưu (min/max), ngưỡng cải thiện tối thiểu và quy tắc xử lý khi metric bằng nhau.
3. Lưu best model theo metric đúng với nhiệm vụ, không lựa chọn dựa trên test.
4. Lưu latest checkpoint đủ trạng thái để tiếp tục huấn luyện, gồm model, optimizer, scheduler, scaler, epoch/step và trạng thái ngẫu nhiên khi cần.
5. Dùng PyTorch để lưu checkpoint an toàn, có tính nguyên tử và khôi phục đúng thứ tự.
6. Dùng TensorFlow/Keras ModelCheckpoint và BackupAndRestore để lưu mô hình tốt nhất và phục hồi phiên huấn luyện.
7. Phân biệt checkpoint dùng cho suy luận với checkpoint dùng để resume; biết metadata nào cần lưu kèm.
8. Xử lý các tình huống metric nhiễu, nhiều metric, early stopping, batch nhỏ, huấn luyện phân tán và lỗi ghi file.
9. Thiết kế quy trình validation/test và báo cáo để kết quả cuối có thể tái lập.

## 2. Checkpoint là gì?

**Checkpoint** là bản chụp trạng thái của mô hình hoặc quá trình huấn luyện tại một thời điểm. Nội dung lưu phụ thuộc mục đích.

### 2.1. Model weights và full training state

| Nội dung | Best inference artifact | Latest resume checkpoint |
|---|---|---|
| Trọng số mô hình | Có | Có |
| Buffer của layer (ví dụ running mean/variance của BatchNorm) | Có, thường nằm trong state_dict | Có |
| Cấu hình kiến trúc | Nên lưu hoặc có định danh cấu hình | Cần có cách tái tạo model |
| Optimizer state (momentum, Adam moments...) | Không bắt buộc | **Cần** nếu muốn tiếp tục đúng trạng thái optimizer |
| Scheduler state | Không bắt buộc | Cần nếu lịch learning rate đã có trạng thái |
| AMP GradScaler state | Không bắt buộc | Cần nếu dùng mixed precision scaling |
| Epoch/global step đã hoàn tất | Nên lưu metadata | **Cần** để biết resume từ đâu |
| RNG/sampler state | Không bắt buộc cho suy luận | Nên lưu để tái lập thứ tự lấy mẫu và randomness |
| Metric dùng chọn checkpoint | **Cần ghi rõ** | Nên lưu metric tốt nhất hiện tại |
| Preprocessing, nhãn, threshold | Cần cho suy luận đúng | Cần khi tiếp tục cùng pipeline |
| Mục tiêu | Đánh giá/triển khai mô hình đã chọn | Khôi phục quá trình huấn luyện |

Trong PyTorch, **model.state_dict()** chứa các tham số và buffer được đăng ký của model; nó **không chứa optimizer state**. **optimizer.state_dict()** giữ trạng thái như momentum hoặc các moment ước lượng của Adam. Nếu chỉ lưu model weights, có thể khởi tạo lại optimizer và chạy tiếp, nhưng đó là một quá trình mới với trạng thái tối ưu khác.

Trong Keras, tệp **.keras** của một model đã compile có thể lưu kiến trúc, weights và trạng thái optimizer. Callback **BackupAndRestore** được thiết kế riêng để phục hồi trạng thái **fit()** khi quá trình bị gián đoạn. Cần kiểm tra custom layer, custom object và phiên bản thư viện khi lưu/đọc.

### 2.2. Best và latest không nhất thiết là cùng epoch

Giả sử sau 12 epoch, metric validation như sau:

| Epoch | Train loss | Validation loss | Validation macro-F1 |
|---:|---:|---:|---:|
| 1 | 0,62 | 0,58 | 0,61 |
| 2 | 0,49 | 0,49 | 0,68 |
| 3 | 0,40 | 0,42 | 0,72 |
| 4 | 0,34 | 0,38 | 0,75 |
| 5 | 0,29 | 0,34 | 0,78 |
| 6 | 0,25 | 0,32 | **0,81** |
| 7 | 0,22 | 0,30 | 0,80 |
| 8 | 0,19 | **0,29** | 0,805 |
| 9 | 0,17 | 0,31 | 0,79 |
| 10 | 0,15 | 0,33 | 0,78 |
| 11 | 0,13 | 0,35 | 0,775 |
| 12 | **0,12** | 0,37 | 0,77 |

Nếu metric chính đã chọn là **validation macro-F1**, best checkpoint ở epoch 6 (0,81); latest checkpoint ở epoch 12. Nếu tiêu chí chọn là **validation loss**, best checkpoint lại ở epoch 8 (0,29).

Bảng là dữ liệu minh họa, không phải kết quả một lần chạy thực. Nó cho thấy:

- Training loss thấp nhất ở epoch cuối không chứng minh model tổng quát tốt nhất.
- “Best” chỉ có nghĩa tốt nhất **theo metric, split, cách tính và protocol đã chọn**.
- Nếu thay metric chính, epoch được chọn có thể thay đổi.
- Latest không phải bản thay thế cho best; nên giữ hai bản riêng.

## 3. Chọn metric để lưu best checkpoint

### 3.1. Monitor phải phù hợp với mục tiêu

Một số lựa chọn:

| Nhiệm vụ | Metric có thể dùng chọn best | Chiều tối ưu |
|---|---|---|
| Phân loại cân bằng | val_accuracy | Max |
| Phân loại nhiều lớp lệch lớp | val_macro_f1, val_pr_auc | Max |
| Ước lượng xác suất | val_loss/NLL, Brier score | Min |
| Segmentation | val_miou, val_dice | Max |
| Object detection | val_map theo benchmark | Max |
| Nhận dạng tiếng nói | val_wer | Min |
| Dịch máy/tóm tắt | Metric nhiệm vụ như BLEU/ROUGE, cùng protocol | Thường max |
| Hồi quy | val_mae, val_rmse | Min |
| Dự báo phân vị | Validation pinball loss/coverage phù hợp | Theo định nghĩa metric |

Không chọn metric chỉ vì tên quen thuộc. Với lớp hiếm, accuracy có thể cao ngay cả khi recall của lớp dương bằng 0. Với dự báo nhiều horizon, một MAE trung bình có thể che lỗi ở horizon quan trọng. Với detection, mAP phụ thuộc IoU threshold, matching, NMS và giới hạn số dự đoán.

### 3.2. Định nghĩa monitor đầy đủ

Một tiêu chí chọn checkpoint nên được ghi dưới dạng:

- **Tên metric:** ví dụ val_macro_f1.
- **Tập dữ liệu:** validation manifest/version nào.
- **Chiều tối ưu:** max hoặc min.
- **Aggregation:** micro/macro/weighted; theo mẫu, token, pixel, frame hay nhóm.
- **Ngưỡng/decoding:** threshold, beam size, IoU protocol nếu có.
- **Quy tắc khi metric không xác định:** ví dụ lớp không có mẫu hoặc không có dự đoán dương.
- **Tie-breaker:** nếu bằng nhau, giữ epoch trước, hoặc chọn theo metric phụ đã quy định.
- **Min delta:** mức cải thiện nhỏ nhất được xem là có ý nghĩa cho việc cập nhật best.

Ví dụ: val_macro_f1, max, tính từ confusion matrix gộp trên toàn validation, threshold cố định 0,5, zero_division=0, chỉ cập nhật best khi tăng hơn 0,001. Nếu threshold được tối ưu trên validation, phải mô tả rõ quy trình đó và lưu threshold tương ứng với checkpoint.

### 3.3. Min delta và metric nhiễu

Metric validation không phải lúc nào cũng tăng đều. Với một tập validation nhỏ, thay đổi vài mẫu có thể khiến F1 hoặc recall nhảy mạnh.

Đặt:

- Với metric cần tối đa hóa: cải thiện khi \(M_t>M_{\mathrm{best}}+\delta\).
- Với metric cần tối thiểu hóa: cải thiện khi \(M_t<M_{\mathrm{best}}-\delta\).

Ở đây \(\delta\ge0\) là **min_delta**.

Nếu \(\delta=0\), mọi cải thiện số học đều có thể cập nhật best. Nếu \(\delta>0\), chỉ cải thiện đủ lớn mới thay checkpoint. Chọn \(\delta\) theo độ phân giải/biến động metric, không dùng để che một metric không ổn định. Khi kết quả gần nhau, nên báo độ biến thiên giữa seed hoặc khoảng bất định thay vì coi chênh lệch rất nhỏ là cải thiện chắc chắn.

### 3.4. Một metric chính và metric phụ

Không nên để nhiều metric cùng ghi vào một đường dẫn best mà không có quy tắc ưu tiên. Ví dụ:

- Metric chính: macro-F1.
- Guardrail: recall lớp nguy hiểm không thấp hơn 0,90.
- Tie-breaker: nếu macro-F1 chênh dưới 0,001, chọn checkpoint có validation loss thấp hơn.
- Metric chẩn đoán: precision, PR-AUC, calibration, latency.

Nếu mô hình đạt macro-F1 cao nhất nhưng vi phạm guardrail, có thể không đủ điều kiện được chọn. Quy tắc “đạt ràng buộc trước, sau đó tối đa metric chính” cần được viết rõ trước khi chạy thí nghiệm.

## 4. Validation, test và nguyên tắc không rò rỉ

### 4.1. Best checkpoint phải được chọn từ validation

Một quy trình chuẩn:

1. Train dùng gradient để cập nhật tham số.
2. Validation đo chất lượng ngoài các batch đã dùng cập nhật, chọn checkpoint, epoch và hyperparameter.
3. Sau khi đã chốt cấu hình, đánh giá best checkpoint trên test giữ riêng.
4. Báo kết quả test theo protocol đã đăng ký.

**Không chọn best theo test metric.** Nếu xem test sau mỗi epoch rồi lưu epoch có test F1 cao nhất, test đã tham gia quá trình chọn model và không còn là đánh giá độc lập.

### 4.2. Tập validation có thể được dùng để chọn threshold không?

Có thể, nếu threshold là một phần của quy trình lựa chọn và được xác định trên validation. Ví dụ:

- Chọn checkpoint theo val_loss.
- Trên validation, chọn threshold tối đa F1 hoặc đáp ứng recall tối thiểu.
- Lưu cặp (checkpoint, threshold) đã chọn.
- Đánh giá một lần trên test với threshold đã khóa.

Nếu chọn threshold lại trên test, kết quả test sẽ lạc quan. Khi validation rất nhỏ, threshold cũng có thể biến động; cân nhắc tách calibration/validation hoặc dùng cross-validation nếu quy mô dữ liệu cho phép.

### 4.3. Metric phải được tính trên toàn validation đúng cách

Một số metric không thể tính đúng bằng cách lấy trung bình metric từng batch:

- F1 cần cộng TP/FP/FN toàn tập rồi tính, hoặc dùng metric stateful đúng.
- ROC-AUC và PR-AUC phụ thuộc thứ hạng giữa nhiều mẫu; AUC của từng batch trung bình không bằng AUC toàn tập.
- mAP cần gom các dự đoán và thực hiện matching/ranking theo protocol.
- WER cần cộng tổng số lỗi từ/câu và số từ tham chiếu theo quy tắc đã chọn.
- Macro-F1 cần tính theo lớp rồi lấy trung bình, không thay bằng micro-F1.

Nếu metric dùng để chọn checkpoint bị tính sai, best checkpoint có thể không phải best theo tiêu chí thực sự mong muốn.

## 5. Quy tắc cập nhật best checkpoint

Giả sử metric đã được tổng hợp sau một epoch. Ta duy trì **best_metric** và **best_epoch**.

Với metric cần tối đa hóa:

\[
\mathrm{improved}
=(M_t>M_{\mathrm{best}}+\delta).
\]

Với metric cần tối thiểu hóa:

\[
\mathrm{improved}
=(M_t<M_{\mathrm{best}}-\delta).
\]

Khi cải thiện:

1. Cập nhật best metric và epoch.
2. Lưu trọng số/buffer model tại đúng epoch đó.
3. Lưu metadata monitor, mode, giá trị metric, threshold và phiên bản dữ liệu.
4. Ghi log sự kiện best checkpoint được cập nhật.

Nếu không cải thiện, giữ best checkpoint cũ. Không ghi đè best file bằng latest chỉ vì training vừa hoàn tất thêm một epoch.

### 5.1. Khởi tạo giá trị best

- Metric max: **best_metric = -inf**.
- Metric min: **best_metric = +inf**.

Không khởi tạo best_metric=0 một cách tùy tiện nếu metric có thể âm, hoặc best_metric=1 nếu metric tối thiểu hóa có thể lớn hơn 1. Khởi tạo theo cực trị phù hợp giúp epoch đầu tiên được lưu.

### 5.2. NaN và metric không hợp lệ

Nếu validation metric là NaN/Inf, không được coi đó là cải thiện. Ghi lại trạng thái lỗi và điều tra:

- Validation không có mẫu hợp lệ hoặc không có lớp cần thiết?
- Loss/metric có chia cho 0?
- Dữ liệu có NaN/Inf?
- Model output có overflow?
- Mask hoặc reduction có sai?
- Metric implementation có nhận nhầm logits/probabilities?

Có thể giữ best cũ và dừng thí nghiệm nếu metric chính không hợp lệ; không nên âm thầm lưu một checkpoint có score không xác định.

## 6. Best model artifact khác resume checkpoint như thế nào?

### 6.1. Best model để đánh giá và triển khai

Thông thường cần:

- Model weights và buffers của đúng epoch tốt nhất.
- Model architecture/config hoặc định danh code/version để dựng lại model.
- Tên và giá trị metric chọn best, epoch/global step.
- Preprocessing/tokenizer/label mapping/version.
- Threshold hoặc decoding configuration nếu được chọn trên validation.
- Thông tin dataset/split/version và môi trường thư viện.

Đối với inference, optimizer state thường không cần thiết. Artifact cần đủ thông tin để đưa input mới qua đúng preprocessing và tạo output có cùng ý nghĩa với lúc đánh giá.

### 6.2. Latest checkpoint để tiếp tục huấn luyện

Để resume gần như đúng tiến trình, nên lưu:

- Model state gồm weights và buffers.
- Optimizer state: momentum, Adam first/second moments, v.v.
- Scheduler state và learning rate hiện tại.
- GradScaler state nếu dùng AMP.
- Epoch đã hoàn thành, global step và gradient accumulation position nếu lưu giữa accumulation.
- RNG state: Python, NumPy, PyTorch CPU/CUDA khi cần.
- Sampler/DataLoader generator state hoặc thông tin để tái tạo thứ tự dữ liệu.
- Best metric và best epoch hiện tại để việc chọn best tiếp tục đúng.
- Cấu hình mô hình, optimizer, batch size, seed, preprocessing version và commit/version code.

Nếu chỉ lưu weights và khởi tạo lại optimizer, mô hình có thể tiếp tục học nhưng **không phải resume chính xác**. Với Adam, trạng thái moment bị mất; với scheduler, learning rate có thể quay về giá trị ban đầu; với AMP, scale factor có thể khác.

### 6.3. Lưu ở ranh giới nào?

Lưu ở cuối epoch là đơn giản và thường đủ cho các tác vụ vừa/nhỏ. Với huấn luyện dài hoặc chi phí cao, lưu theo mỗi K bước cập nhật cũng có thể phù hợp.

Nếu lưu giữa epoch, để resume chính xác cần thêm:

- Vị trí batch/sampler đã xử lý.
- Trạng thái gradient accumulation nếu chưa thực hiện optimizer step.
- Trạng thái RNG và worker nếu augmentation ngẫu nhiên.
- Trạng thái metric đang tích lũy nếu cần khôi phục log của epoch.

Nếu không lưu những trạng thái này, có thể resume từ **đầu epoch kế tiếp** hoặc chấp nhận việc một số batch được lặp lại. Phải mô tả rõ mức bảo đảm, không tuyên bố khôi phục chính xác khi chỉ lưu model và optimizer.

## 7. PyTorch: lưu best model và latest resume checkpoint

Ví dụ dưới đây giả định:

- model, optimizer đã được tạo.
- train_one_epoch(...) huấn luyện một epoch.
- evaluate(...) trả về {"val_loss": ..., "macro_f1": ...}; macro_f1 được tính trên toàn validation theo protocol đã chọn.
- scheduler và scaler có thể là None.
- Thiết bị và kiến trúc đã được cấu hình nhất quán.

### 7.1. Hàm lưu nguyên tử

Một lần ghi checkpoint có thể bị gián đoạn giữa chừng. Cách làm đơn giản là ghi vào file tạm trong cùng thư mục, rồi thay thế file đích sau khi ghi xong:

~~~python
from pathlib import Path
import os
import torch

def atomic_torch_save(payload, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(path.name + ".tmp")

    torch.save(payload, temporary_path)
    # os.replace thay thế file đích sau khi file tạm đã ghi xong.
    os.replace(temporary_path, path)
~~~

Cách này giảm nguy cơ để lại file đích bị ghi dở khi tiến trình bị dừng trong lúc ghi. Với hệ thống lưu trữ mạng/phân tán, cần kiểm tra bảo đảm atomicity của filesystem; os.replace không tự giải quyết mọi lỗi thiết bị hoặc đồng bộ nhiều tiến trình.

### 7.2. Hàm kiểm tra metric và tạo resume state

~~~python
import random
import numpy as np

def capture_rng_state():
    return {
        "python": random.getstate(),
        "numpy": np.random.get_state(),
        "torch_cpu": torch.get_rng_state(),
        "torch_cuda": (
            torch.cuda.get_rng_state_all()
            if torch.cuda.is_available()
            else None
        ),
    }

def restore_rng_state(state):
    random.setstate(state["python"])
    np.random.set_state(state["numpy"])
    torch.set_rng_state(state["torch_cpu"].cpu())

    if state["torch_cuda"] is not None and torch.cuda.is_available():
        torch.cuda.set_rng_state_all(state["torch_cuda"])

def make_resume_payload(
    model, optimizer, scheduler, scaler,
    epoch, global_step, best_metric, best_epoch,
):
    return {
        "model_state": model.state_dict(),
        "optimizer_state": optimizer.state_dict(),
        "scheduler_state": (
            scheduler.state_dict() if scheduler is not None else None
        ),
        "scaler_state": (
            scaler.state_dict() if scaler is not None else None
        ),
        "epoch": epoch,                 # chỉ số epoch vừa hoàn tất, bắt đầu từ 0
        "global_step": global_step,
        "best_metric": best_metric,
        "best_epoch": best_epoch,
        "rng_state": capture_rng_state(),
    }
~~~

RNG state trong ví dụ bao gồm Python, NumPy, PyTorch CPU và CUDA. Nếu dùng sampler có generator riêng, worker process, distributed sampler hoặc augmentation bên ngoài các RNG này, cần lưu/khôi phục trạng thái tương ứng. Vì payload có Python/NumPy RNG state, ví dụ tải dưới đây dùng weights_only=False; **chỉ tải checkpoint do chính mình tạo hoặc nguồn đáng tin cậy**, không tải file checkpoint không rõ nguồn.

### 7.3. Vòng train: best theo macro-F1, latest sau mỗi epoch

~~~python
from pathlib import Path
import math
import torch

best_path = Path("checkpoints/best_model.pt")
latest_path = Path("checkpoints/latest_resume.pt")

monitor = "macro_f1"
mode = "max"
min_delta = 0.001

best_metric = -math.inf
best_epoch = None
global_step = 0
start_epoch = 0

for epoch in range(start_epoch, num_epochs):
    model.train()
    train_stats = train_one_epoch(
        model, train_loader, optimizer, device
    )
    global_step += train_stats["optimizer_steps"]

    # evaluate phải dùng toàn bộ validation và trả metric đã tổng hợp đúng.
    val_stats = evaluate(model, val_loader, device)
    current_metric = float(val_stats[monitor])

    if not math.isfinite(current_metric):
        raise RuntimeError(
            f"Validation metric {monitor} is not finite: {current_metric}"
        )

    improved = current_metric > best_metric + min_delta

    if improved:
        best_metric = current_metric
        best_epoch = epoch

        best_payload = {
            "model_state": model.state_dict(),
            "epoch": epoch,
            "global_step": global_step,
            "monitor": monitor,
            "mode": mode,
            "best_metric": best_metric,
            "min_delta": min_delta,
            "val_stats": val_stats,
            "model_config": model_config,
            "preprocessing_version": preprocessing_version,
            "class_to_idx": class_to_idx,
            "decision_threshold": decision_threshold,
        }
        atomic_torch_save(best_payload, best_path)

    # Scheduler cần được cập nhật trước khi lưu latest nếu lịch của nó
    # được định nghĩa theo kết quả validation ở epoch này.
    if scheduler is not None:
        if isinstance(
            scheduler, torch.optim.lr_scheduler.ReduceLROnPlateau
        ):
            scheduler.step(val_stats["val_loss"])
        else:
            scheduler.step()

    latest_payload = make_resume_payload(
        model=model,
        optimizer=optimizer,
        scheduler=scheduler,
        scaler=scaler,
        epoch=epoch,
        global_step=global_step,
        best_metric=best_metric,
        best_epoch=best_epoch,
    )
    latest_payload["model_config"] = model_config
    latest_payload["monitor"] = monitor
    latest_payload["mode"] = mode
    latest_payload["preprocessing_version"] = preprocessing_version
    atomic_torch_save(latest_payload, latest_path)

    print(
        f"epoch={epoch + 1}, train_loss={train_stats['loss']:.4f}, "
        f"val_loss={val_stats['val_loss']:.4f}, "
        f"val_{monitor}={current_metric:.4f}, "
        f"best={best_metric:.4f} at epoch={best_epoch + 1 if best_epoch is not None else 'none'}"
    )
~~~

Đây là khung vòng train: train_one_epoch, evaluate, model_config, preprocessing_version, class_to_idx, decision_threshold, device, train_loader và các đối tượng optimizer/model phải được định nghĩa theo dự án. Nếu không dùng threshold cố định hoặc không có class mapping, hãy bỏ trường tương ứng hoặc thay bằng metadata phù hợp.

Các điểm cần giữ nhất quán:

1. best_path chỉ được ghi khi validation metric cải thiện đủ min_delta.
2. latest_path được ghi ở mọi epoch hoàn tất, kể cả khi metric validation không cải thiện.
3. best_metric/best_epoch cũng được lưu trong latest để tiếp tục theo dõi cùng một lịch sử.
4. Scheduler được cập nhật theo đúng giao thức trước khi lưu latest, để lần resume không lặp hoặc bỏ một lần cập nhật.
5. Best artifact có metadata phục vụ inference; latest có trạng thái optimizer và tiến trình.
6. Nếu dừng ngay giữa epoch trước khi latest được ghi, tiến trình có thể phải quay lại checkpoint trước đó.

**Quy ước epoch:** Trong ví dụ, epoch lưu chỉ số bắt đầu từ 0 của epoch vừa hoàn tất. Vì vậy khi resume, start_epoch = saved_epoch + 1.

Với scheduler cập nhật **mỗi optimizer step** (ví dụ một số cấu hình OneCycleLR), gọi scheduler.step() bên trong vòng batch theo đúng lịch, rồi lưu latest sau khi hoàn thành optimizer step/epoch. Đoạn trên minh họa scheduler theo epoch; không áp dụng nguyên xi cho scheduler theo batch.

### 7.4. Khôi phục latest checkpoint

~~~python
checkpoint = torch.load(
    latest_path,
    map_location=device,
    weights_only=False,  # chỉ với checkpoint đáng tin cậy do mình tạo
)

model.load_state_dict(checkpoint["model_state"])
optimizer.load_state_dict(checkpoint["optimizer_state"])

if scheduler is not None and checkpoint["scheduler_state"] is not None:
    scheduler.load_state_dict(checkpoint["scheduler_state"])

if scaler is not None and checkpoint["scaler_state"] is not None:
    scaler.load_state_dict(checkpoint["scaler_state"])

best_metric = checkpoint["best_metric"]
best_epoch = checkpoint["best_epoch"]
global_step = checkpoint["global_step"]
start_epoch = checkpoint["epoch"] + 1

# Khôi phục RNG sau khi đã dựng model/optimizer và trước khi lấy batch tiếp theo.
restore_rng_state(checkpoint["rng_state"])
~~~

Thứ tự tạo model/optimizer/scheduler/scaler trước khi load state phải tương thích với checkpoint. Trong một số cấu hình scheduler, cần khởi tạo scheduler theo đúng trình tự được phiên bản PyTorch khuyến nghị rồi mới load trạng thái; tránh gọi scheduler.step() thêm ngoài lịch. Nếu dùng DataLoader generator hoặc sampler tùy biến, khôi phục trạng thái sampler trước khi tạo iterator của epoch tiếp theo.

Khôi phục RNG giúp tái lập tốt hơn, nhưng **không bảo đảm bitwise-identical** trong mọi môi trường: kernel không xác định, thứ tự distributed reduction, worker scheduling và thay đổi phần cứng/thư viện vẫn có thể làm kết quả khác.

### 7.5. Tải best checkpoint để đánh giá hoặc triển khai

~~~python
best = torch.load(
    best_path,
    map_location=device,
    weights_only=False,
)

model.load_state_dict(best["model_state"])
model.eval()

with torch.inference_mode():
    test_stats = evaluate(model, test_loader, device)

print("selected epoch:", best["epoch"] + 1)
print("selection metric:", best["monitor"], best["best_metric"])
print("test metrics:", test_stats)
~~~

Sau khi chọn model và khóa toàn bộ quy trình, mới đánh giá test. evaluate ở đây phải trả các metric cuối theo protocol đã định; nếu threshold nằm trong best payload, phải sử dụng chính threshold đó khi tính metric dựa trên quyết định. Nếu test loader đã bị dùng nhiều lần để điều chỉnh model/threshold, không còn là đánh giá cuối độc lập.

## 8. Keras: ModelCheckpoint và BackupAndRestore

Keras có callback ModelCheckpoint để lưu model hoặc weights theo metric. BackupAndRestore hỗ trợ phục hồi tiến trình fit() khi bị gián đoạn.

### 8.1. Lưu best theo validation metric

~~~python
import tensorflow as tf

callbacks = [
    tf.keras.callbacks.ModelCheckpoint(
        filepath="checkpoints/best_model.keras",
        monitor="val_macro_f1",
        mode="max",
        save_best_only=True,
        save_weights_only=False,
        verbose=1,
    ),
    tf.keras.callbacks.ModelCheckpoint(
        filepath="checkpoints/latest_model.keras",
        save_best_only=False,
        save_weights_only=False,
        save_freq="epoch",
        verbose=0,
    ),
    tf.keras.callbacks.BackupAndRestore(
        backup_dir="checkpoints/training_backup",
        save_freq="epoch",
    ),
]

history = model.fit(
    train_dataset,
    validation_data=validation_dataset,
    epochs=50,
    callbacks=callbacks,
)
~~~

Giải thích:

- best_model.keras chỉ được cập nhật khi val_macro_f1 cải thiện theo mode=max.
- latest_model.keras được ghi sau mỗi epoch; do save_best_only=False, nó đại diện cho model ở epoch gần nhất đã lưu.
- BackupAndRestore giữ trạng thái phục vụ phục hồi quá trình fit theo cơ chế Keras hỗ trợ.
- ModelCheckpoint lưu toàn model khi save_weights_only=False; model đã compile có thể lưu cả trạng thái optimizer theo định dạng .keras.
- Với custom layer/model, cần cấu hình serialize/deserialize và custom objects tương thích để load lại.

Nếu metric trong compile(metrics=[...]) có tên khác, monitor phải khớp đúng tên Keras log, thường có tiền tố val_ trên validation. Hãy xem history.history.keys() hoặc log fit để xác nhận, không đoán tên.

### 8.2. Lưu weights hay full model?

| Cấu hình | File thường dùng | Nội dung | Khi phù hợp |
|---|---|---|---|
| save_weights_only=True | .weights.h5 | Trọng số/buffer theo cơ chế layer | Có sẵn code kiến trúc và chỉ cần weights |
| save_weights_only=False | .keras | Cấu hình/kiến trúc, weights và trạng thái compile/optimizer được hỗ trợ | Muốn tải model hoàn chỉnh |
| BackupAndRestore | Thư mục backup | Trạng thái phục vụ phục hồi fit() | Khôi phục khi job bị gián đoạn |

Weights-only không đủ để phục hồi optimizer state như một phiên huấn luyện liên tục. Nếu chỉ tải weights vào một model mới và compile lại, optimizer được khởi tạo mới; cần ghi rõ đây là fine-tune/tiếp tục với optimizer mới, không phải resume chính xác.

BackupAndRestore là cơ chế phục hồi quá trình fit, không thay thế việc giữ một best artifact riêng cho inference. Không xóa thư mục backup khi còn cần phục hồi job.

### 8.3. Khôi phục model đã lưu

~~~python
best_model = tf.keras.models.load_model(
    "checkpoints/best_model.keras"
)
test_result = best_model.evaluate(
    test_dataset,
    return_dict=True,
    verbose=0,
)
print(test_result)
~~~

Đây là ví dụ tải model đã lưu để đánh giá. Nếu dùng custom objects, cung cấp chúng qua cơ chế custom_objects hoặc đăng ký serialization thích hợp. Với threshold/decoder/preprocessing nằm ngoài model graph, phải lưu riêng và áp dụng nhất quán.

Nếu dùng latest_model.keras để tiếp tục thủ công, cần biết epoch đã hoàn tất và truyền initial_epoch tương ứng cho fit(). Nếu mục tiêu là phục hồi tự động sau gián đoạn, dùng BackupAndRestore theo đúng vòng đời callback và thư mục backup.

## 9. Early stopping không đồng nghĩa với lưu best

**Early stopping** quyết định khi nào dừng huấn luyện; **ModelCheckpoint** quyết định trạng thái nào được lưu. Hai cơ chế có thể dùng cùng metric nhưng có vai trò khác nhau.

Ví dụ Keras:

~~~python
callbacks = [
    tf.keras.callbacks.ModelCheckpoint(
        "best_model.keras",
        monitor="val_loss",
        mode="min",
        save_best_only=True,
    ),
    tf.keras.callbacks.EarlyStopping(
        monitor="val_loss",
        mode="min",
        patience=5,
        min_delta=0.001,
        restore_best_weights=True,
    ),
]
~~~

restore_best_weights=True khôi phục weights tốt nhất theo metric mà EarlyStopping theo dõi. Tuy nhiên:

- Nếu ModelCheckpoint monitor metric khác EarlyStopping, hai “best” có thể khác nhau.
- Khôi phục weights không nhất thiết khôi phục toàn bộ optimizer/scheduler state về thời điểm best.
- Nếu muốn resume huấn luyện từ best epoch, cần full state của chính epoch đó hoặc chấp nhận khởi tạo lại optimizer.
- Nếu muốn tiếp tục từ epoch cuối sau khi bị gián đoạn, dùng latest/BackupAndRestore.

Nên thống nhất monitor khi mục tiêu là chọn một best model duy nhất; nếu cố ý khác nhau, ghi rõ lý do.

## 10. Lưu checkpoint trong các tình huống đặc biệt

### 10.1. Mixed precision

Khi dùng AMP với GradScaler trong PyTorch, scaler có trạng thái động điều chỉnh scale của loss. Latest resume checkpoint nên lưu:

- Model weights/buffers.
- Optimizer state.
- scaler.state_dict().
- Scheduler, epoch và global step.

Nếu bỏ scaler state, tiếp tục vẫn có thể chạy nhưng scale có thể khác, làm thay đổi hành vi các bước đầu sau resume. Best inference artifact không cần scaler vì suy luận không dùng gradient scaling theo cách huấn luyện.

### 10.2. Gradient accumulation

Nếu lưu ở cuối epoch sau khi đã hoàn thành các optimizer step, thường không cần lưu gradient đang chờ. Nếu lưu giữa các micro-batch **trước optimizer.step**, cần lưu:

- .grad của từng tham số hoặc thiết kế lại để chỉ checkpoint tại ranh giới optimizer step;
- vị trí micro-batch trong accumulation cycle;
- mẫu đã xử lý và hệ số chuẩn hóa loss.

Lựa chọn đơn giản, dễ kiểm chứng là lưu latest sau khi hoàn thành một optimizer step hoặc cuối epoch.

### 10.3. Huấn luyện phân tán

Với DistributedDataParallel, thường chỉ một rank (ví dụ rank 0) thực hiện ghi file chung để tránh nhiều tiến trình ghi đè cùng đường dẫn. Trước khi lưu, đảm bảo các rank đã hoàn thành bước cần thiết và đồng bộ theo protocol của ứng dụng.

Với FSDP hoặc optimizer/model sharding, checkpoint có thể cần API distributed checkpoint chuyên biệt và cấu hình state dict tương ứng. Không mặc định model.state_dict() trên một rank chứa toàn bộ trạng thái của mô hình phân mảnh.

### 10.4. Exponential Moving Average (EMA) hoặc SWA

Nếu mô hình dùng EMA/SWA, phải quyết định metric validation được tính trên:

- Trọng số online hiện tại;
- Trọng số EMA;
- Trọng số SWA đã tổng hợp.

Nếu best metric được tính trên EMA, best artifact cần lưu EMA weights hoặc đủ trạng thái để tái tạo chúng. Lưu online weights rồi báo metric của EMA sẽ tạo ra một artifact không tái hiện được kết quả đã công bố.

### 10.5. Thay đổi kiến trúc hoặc optimizer giữa chừng

Một checkpoint không tự đảm bảo tương thích với code mới. Khi đổi shape layer, tên tham số, optimizer, tokenizer hoặc preprocessing:

- Xác định thành phần nào load được và thành phần nào phải khởi tạo lại.
- Không âm thầm bỏ qua keys không khớp rồi tuyên bố resume nguyên trạng.
- Ghi rõ checkpoint dùng warm-start, fine-tune hay resume.
- Nếu đổi mục tiêu chọn best, xác định cách so sánh các epoch cũ với metric mới; không trộn score từ hai protocol.

## 11. Đặt tên file, metadata và quản lý phiên bản

Một cấu trúc thư mục có thể dùng:

~~~text
run_2026_12_15/
├── config.yaml
├── dataset_manifest.json
├── best_model.pt
├── latest_resume.pt
├── metrics.csv
├── training.log
└── artifacts/
    ├── tokenizer/
    ├── label_mapping.json
    └── preprocessing.json
~~~

Tên file cần giúp nhận diện run và mục đích. Tránh tên chung như model_final.pt nếu không ghi rõ metric, epoch và phiên bản.

Metadata best artifact nên có tối thiểu:

~~~json
{
  "run_id": "experiment-001",
  "checkpoint_role": "best_for_inference",
  "epoch": 6,
  "global_step": 1200,
  "monitor": "val_macro_f1",
  "mode": "max",
  "metric_value": 0.81,
  "min_delta": 0.001,
  "dataset_version": "dataset-v1",
  "split_manifest": "split-v1",
  "preprocessing_version": "prep-v2",
  "code_revision": "commit-id",
  "decision_threshold": 0.5
}
~~~

Đây là ví dụ schema minh họa, không phải kết quả chạy thực. Giá trị 0,81 lấy từ bảng ví dụ ở phần 2.2; dự án thật phải ghi số đo thực tế. Với threshold/decoder được chọn trên validation, lưu chính xác cùng best model để inference và test dùng lại.

### 11.1. Không ghi đè run cũ khi cần tái lập

Mỗi run nên có định danh duy nhất hoặc thư mục riêng. Khi khởi động lại cùng một run:

- Kiểm tra checkpoint và config có khớp không.
- Nếu mục tiêu là resume, dùng đúng latest checkpoint.
- Nếu mục tiêu là chạy mới từ weights best, ghi đó là warm-start/fine-tune và tạo run ID mới.
- Lưu hash/manifest của dataset và phiên bản code để tránh đánh giá nhầm một model trên dữ liệu khác.

### 11.2. Kiểm tra tính toàn vẹn file

Sau khi ghi:

- Kiểm tra file tồn tại và kích thước khác 0.
- Có thể lưu checksum (SHA-256) để phát hiện file bị thay đổi.
- Thử load checkpoint trong môi trường dự kiến.
- Kiểm tra metric metadata khớp log epoch.
- Đảm bảo best và latest không trỏ nhầm cùng file hoặc cùng vai trò.
- Có chính sách lưu nhiều best candidate/top-k nếu chi phí và mục đích cần; không thay thế quy tắc best đã công bố.

Atomic save giảm rủi ro file dở dang nhưng không thay thế backup ở hệ thống lưu trữ bền vững.

## 12. Các lỗi thường gặp và cách chẩn đoán

| Lỗi | Hậu quả | Cách kiểm tra/khắc phục |
|---|---|---|
| Lưu best bằng train loss | Chọn epoch khớp train nhất, có thể overfit | Dùng validation metric đã xác định |
| Ghi đè best bằng latest mỗi epoch | Mất checkpoint tốt nhất trước đó | Dùng hai đường dẫn riêng |
| Chỉ lưu model weights rồi gọi là resume | Mất optimizer/scheduler/scaler state | Ghi rõ weights-only hoặc lưu full state |
| Chọn theo test metric | Test leakage, kết quả lạc quan | Chọn trên validation, test sau khi khóa |
| Monitor sai tên | Callback không theo dõi metric mong muốn hoặc báo lỗi | Kiểm tra log/history key chính xác |
| Đảo mode min/max | Lưu checkpoint tệ nhất | Xác minh chiều tối ưu và giá trị |
| Không xử lý NaN | Checkpoint có score không hợp lệ | Kiểm tra finite trước khi cập nhật |
| Metric từng batch rồi lấy trung bình | F1/AUC/mAP sai | Tích lũy đủ dự đoán hoặc stateful metric |
| Lưu latest trước scheduler.step | Resume lệch lịch learning rate | Xác định ranh giới lưu và lưu scheduler state đồng bộ |
| Không lưu best_metric trong latest | Resume có thể quên best trước đó | Ghi best score/epoch vào resume state |
| Lưu giữa gradient accumulation | Khôi phục sai gradient đang chờ | Lưu ở ranh giới optimizer step hoặc lưu đủ trạng thái |
| Nhiều rank ghi cùng file | File hỏng hoặc ghi đè | Chỉ một rank ghi, dùng protocol phân tán |
| Dùng best weights nhưng threshold của epoch khác | Inference không tái tạo validation metric | Lưu threshold/decoder cùng checkpoint |
| Load checkpoint từ nguồn không tin cậy | Rủi ro thực thi mã hoặc dữ liệu độc hại tùy cơ chế serialization | Chỉ load artifact đáng tin, kiểm tra nguồn và định dạng |

## 13. Bài tập thực hành

### Bài 1 — Chọn best và latest

Một run có 10 epoch. Metric validation macro_f1 lần lượt:

\[
[0{,}60,\ 0{,}64,\ 0{,}69,\ 0{,}72,\ 0{,}75,\
0{,}74,\ 0{,}76,\ 0{,}755,\ 0{,}73,\ 0{,}71].
\]

1. Nếu monitor val_macro_f1, mode=max và min_delta=0, best epoch là epoch nào?
2. Latest checkpoint sau khi hoàn thành đủ 10 epoch là epoch nào?
3. Nếu job bị ngắt sau epoch 8, file nào dùng để tiếp tục và file nào dùng cho inference theo metric đã chọn?

### Bài 2 — Min delta

Validation MAE theo epoch:

\[
[0{,}50,\ 0{,}48,\ 0{,}475,\ 0{,}472,\ 0{,}471].
\]

Dùng mode=min và min_delta=0,001, giả sử best ban đầu là \(+\infty\).

1. Epoch nào đầu tiên trở thành best?
2. Epoch 5 có cập nhật best không?
3. Nếu dùng min_delta=0,0005, kết quả có thay đổi thế nào?

### Bài 3 — Thiếu optimizer state

Một nhóm chỉ lưu model.state_dict() ở epoch 20, rồi tạo Adam mới để chạy tiếp epoch 21.

1. Trọng số model có được khôi phục không?
2. Các moment của Adam có được khôi phục không?
3. Đây là resume chính xác hay warm-start với optimizer mới? Vì sao?

### Bài 4 — Validation và test

Một người theo dõi test_f1 mỗi epoch và lưu checkpoint có test F1 cao nhất.

1. Sai ở đâu trong quy trình?
2. Nên dùng tập nào để chọn checkpoint?
3. Sau khi chọn xong, test được dùng như thế nào?

### Bài 5 — Metric không thể trung bình theo batch

Hai batch validation có:

- Batch A: TP=9, FP=1, FN=0.
- Batch B: TP=1, FP=9, FN=9.

1. Tính F1 từng batch rồi lấy trung bình.
2. Cộng TP/FP/FN rồi tính F1 toàn tập.
3. Vì sao hai kết quả khác nhau và checkpoint nên monitor giá trị nào nếu metric mục tiêu là macro/micro F1 toàn validation?

### Bài 6 — Best weights và threshold

Một model được chọn ở epoch 7 theo val_pr_auc. Threshold 0,35 được chọn trên validation ở epoch 7 để đáp ứng recall tối thiểu.

1. Những thông tin nào phải lưu cùng best artifact?
2. Có thể dùng threshold 0,5 khi báo test mà không giải thích không?
3. Nếu threshold được chọn lại trên test thì điều gì xảy ra?

### Bài 7 — Resume và randomness

Một mô hình dùng RandomSampler, augmentation ngẫu nhiên, AdamW và ReduceLROnPlateau. Hãy liệt kê trạng thái cần lưu để resume tốt ở cuối epoch; giải thích vì sao chỉ lưu weights và optimizer state vẫn chưa đủ để tái lập thứ tự batch và learning-rate schedule.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Best macro-F1 là 0,76 ở epoch 7. Latest sau 10 epoch là epoch 10. Nếu job đã hoàn tất, inference dùng best epoch 7; nếu bị ngắt sau epoch 8 và cần tiếp tục huấn luyện, dùng latest resume checkpoint epoch 8, đồng thời giữ best epoch 7 riêng.

**Bài 2.** Epoch 1 là best ban đầu 0,50; epoch 2 cải thiện 0,02; epoch 3 cải thiện 0,005; epoch 4 cải thiện 0,003; epoch 5 cải thiện 0,001. Với điều kiện cải thiện phải **nhỏ hơn best ít nhất min_delta** (strict current < best - min_delta), epoch 5 chênh đúng 0,001 nên không cập nhật. Với min_delta=0,0005, epoch 5 cải thiện 0,001 nên cập nhật. Cần ghi rõ quy ước so sánh ở biên bằng min_delta.

**Bài 3.** model.state_dict() khôi phục trọng số và buffer model. Nó không chứa moment của Adam. Tạo Adam mới là warm-start từ weights, không phải resume chính xác optimizer state.

**Bài 4.** Dùng test lặp đi lặp lại để chọn epoch làm rò rỉ thông tin test. Chọn checkpoint trên validation theo metric đã định; sau khi khóa model và threshold, dùng test một lần theo protocol cuối.

**Bài 5.** Batch A: \(F1=18/(18+1+0)=18/19\approx0{,}94737\). Batch B: \(F1=2/(2+9+9)=0{,}10\). Trung bình hai F1 batch \(\approx0{,}52368\). Gộp số đếm: TP=10, FP=10, FN=9, nên \(F1=20/(20+10+9)=20/39\approx0{,}51282\). Hai kết quả khác vì F1 là hàm phi tuyến của số đếm; nếu mục tiêu là F1 toàn validation, phải gộp confusion counts toàn tập rồi tính, không lấy trung bình batch F1.

**Bài 6.** Lưu model weights/buffers, epoch/global step, metric val_pr_auc và giá trị, threshold 0,35, protocol chọn threshold, preprocessing, label mapping, dataset/split version và code revision. Khi đánh giá test dùng threshold đã khóa; nếu dùng 0,5 thì đó là một protocol khác và phải nêu rõ. Chọn threshold trên test làm test trở thành dữ liệu lựa chọn và kết quả không còn độc lập.

**Bài 7.** Lưu model/buffers, optimizer state AdamW, scheduler state ReduceLROnPlateau (bao gồm best/bad epochs và LR), epoch/global step, Python/NumPy/PyTorch CPU/CUDA RNG, RandomSampler hoặc generator state và thông tin sampler phù hợp, cấu hình augmentation, scaler nếu dùng AMP, best metric/epoch và manifest dữ liệu. Cuối epoch có thể khôi phục tốt hơn nếu thứ tự sampler và RNG được khôi phục; worker prefetch/nondeterministic kernels vẫn có thể khiến không bitwise-identical.

</details>

## 14. Checklist trước khi kết thúc một run

- [ ] Đã định nghĩa metric chính, mode min/max, aggregation, threshold/decoder và min_delta.
- [ ] Metric được tính trên toàn validation theo đúng protocol.
- [ ] Best checkpoint chỉ cập nhật khi validation metric cải thiện hợp lệ.
- [ ] Latest checkpoint được lưu riêng theo chu kỳ đã quy định.
- [ ] Latest resume chứa model, optimizer, scheduler, scaler, epoch/global step và RNG/sampler state cần thiết.
- [ ] Best artifact chứa weights/buffers, metric/epoch, preprocessing, label mapping và threshold/decoder liên quan.
- [ ] Ghi file có cơ chế giảm rủi ro ghi dở; kiểm tra file tồn tại và có thể load.
- [ ] EarlyStopping và ModelCheckpoint theo dõi metric thống nhất hoặc khác biệt có giải thích.
- [ ] Không dùng test để chọn epoch, threshold hoặc hyperparameter.
- [ ] Đánh giá test bằng đúng best checkpoint và protocol đã khóa.
- [ ] Ghi phiên bản dữ liệu, split manifest, code revision, cấu hình và môi trường.
- [ ] Ghi rõ nếu resume là tiếp tục chính xác, warm-start hay fine-tune với optimizer mới.

## 15. Quy trình đề xuất từ huấn luyện đến đánh giá cuối

~~~mermaid
flowchart TD
    START["Khởi tạo model và optimizer"] --> TRAIN["Train một epoch / chu kỳ"]
    TRAIN --> VAL["Đánh giá toàn validation"]
    VAL --> CHECK{"Metric hợp lệ và cải thiện?"}
    CHECK -- "Có" --> BEST["Cập nhật best checkpoint"]
    CHECK -- "Không" --> LATEST
    BEST --> LATEST["Lưu latest resume state"]
    LATEST --> STOP{"Đạt điều kiện dừng?"}
    STOP -- "Chưa" --> TRAIN
    STOP -- "Rồi" --> LOAD["Tải best checkpoint"]
    LOAD --> LOCK["Khóa threshold/decoder và cấu hình"]
    LOCK --> TEST["Đánh giá test độc lập"]
    TEST --> REPORT["Lưu báo cáo và metadata"]
~~~

Ở sơ đồ, latest được lưu sau khi hoàn tất chu kỳ train/validation và cập nhật scheduler theo đúng lịch. Nếu checkpoint được ghi giữa epoch, cần bổ sung trạng thái sampler và bước tích lũy tương ứng.

Một run hoàn chỉnh nên tạo ra **hai sản phẩm có mục đích rõ ràng**: best artifact để tái tạo kết quả đánh giá và triển khai; latest resume checkpoint để khôi phục công việc. Lưu riêng hai trạng thái, chọn best bằng validation metric đúng với nhiệm vụ và giữ test độc lập sẽ giúp so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu trong **AI_DEEP_LEARNING** một cách minh bạch và có thể tái lập.

