# Lưu mô hình, optimizer state, scheduler state và checkpoint

Một lần huấn luyện mạng nơ-ron có thể kéo dài từ vài phút đến nhiều ngày. Khi tiến trình bị dừng, máy hết bộ nhớ, phiên chạy trên đám mây hết thời hạn hoặc ta muốn so sánh nhiều cấu hình, cần lưu được trạng thái đủ để tiếp tục đúng chỗ. Khi đưa mô hình vào sử dụng, lại cần một gói tài sản gọn, có thể nạp để suy luận. Hai nhu cầu này liên quan nhưng không giống nhau.

Trong bài này, **trọng số mô hình** là các tham số và bộ đệm mà mạng dùng để tính đầu ra; **optimizer state** là lịch sử mà thuật toán tối ưu tích lũy; **scheduler state** là tiến trình điều chỉnh tốc độ học; còn **checkpoint** là ảnh chụp trạng thái huấn luyện tại một thời điểm. Ta sẽ thực hành với PyTorch và Keras/TensorFlow, đồng thời xây dựng quy trình lưu, khôi phục và kiểm chứng có thể áp dụng cho bài toán ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

Sau bài này, người học có thể:

- Phân biệt file trọng số dùng cho suy luận với checkpoint dùng để tiếp tục huấn luyện.
- Xác định thành phần cần lưu để khôi phục mô hình, optimizer, scheduler, AMP và tiến trình thực nghiệm.
- Lưu và nạp `state_dict` trong PyTorch; dùng định dạng `.keras`, `ModelCheckpoint`, `BackupAndRestore` và `tf.train.Checkpoint` trong hệ sinh thái Keras/TensorFlow.
- Tổ chức checkpoint an toàn, có tính nguyên tử, có chính sách giữ phiên bản và có đủ thông tin để tái lập thực nghiệm.
- Kiểm tra việc khôi phục bằng cách đối chiếu tham số, learning rate, global step, dự đoán và bước huấn luyện tiếp theo.

## 1. Phân biệt trọng số, trạng thái huấn luyện và checkpoint

### 1.1. Trọng số mô hình

Mô hình có thể được biểu diễn bằng hàm:

\[
\hat{\boldsymbol{y}}=f_{\boldsymbol{\theta}}(\boldsymbol{x}),
\]

trong đó \(\boldsymbol{\theta}\) là tập tham số học được. Một số kiến trúc còn có **bộ đệm không phải tham số học** nhưng vẫn cần để tính đầu ra, chẳng hạn running mean và running variance của Batch Normalization. Vì vậy, khi lưu để suy luận, ta cần lưu toàn bộ trạng thái cần thiết cho phép tính của mô hình, chứ không chỉ những tensor được tối ưu bằng gradient.

File trọng số thường phục vụ các mục tiêu:

- Nạp vào một kiến trúc đã được định nghĩa để dự đoán.
- So sánh hoặc chuyển đổi trọng số giữa các lần thực nghiệm.
- Đóng gói một mô hình đã huấn luyện để triển khai.

Trọng số không tự mô tả đầy đủ kiến trúc, tiền xử lý, từ vựng, nhãn, cấu hình đầu vào hay cách giải mã đầu ra. Những thông tin đó phải được lưu cùng hoặc tham chiếu bằng một phiên bản rõ ràng.

### 1.2. Optimizer state

Optimizer không phải lúc nào cũng chỉ cần gradient hiện tại. Các thuật toán thích nghi và có động lượng tích lũy thông tin qua nhiều bước. Ví dụ:

- SGD có momentum lưu vector vận tốc hoặc bộ đệm gradient.
- Adam lưu moment bậc nhất và moment bậc hai cho từng tham số, cùng bộ đếm bước.
- Một số optimizer còn lưu hệ số phụ, trạng thái theo nhóm tham số hoặc thông tin cho thuật toán phân tán.

Nếu chỉ nạp trọng số rồi tạo một optimizer mới, mô hình vẫn có thể suy luận đúng tại thời điểm lưu, nhưng quá trình huấn luyện tiếp theo sẽ khởi động với lịch sử optimizer mới. Điều này làm thay đổi các bước cập nhật và không phải là tiếp tục chính xác phiên huấn luyện cũ.

### 1.3. Scheduler state

Learning rate scheduler điều chỉnh tốc độ học theo epoch, theo số bước cập nhật, theo metric trên tập validation hoặc theo một quy tắc khác. Ví dụ, scheduler có thể lưu:

- Số epoch hoặc số bước đã đi qua.
- Learning rate gần nhất và bộ đếm của lịch giảm.
- Best metric, số lần không cải thiện và bộ đếm patience.
- Trạng thái warm-up, restart hoặc chu kỳ hiện tại.

Một hàm learning rate thuần túy tính từ `global_step` có thể không có lịch sử riêng. Nhưng nếu scheduler có bộ đếm hoặc quyết định dựa trên validation metric, phải lưu trạng thái đó để lần chạy tiếp theo không bắt đầu lại lịch.

### 1.4. Checkpoint là ảnh chụp của cả phiên huấn luyện

Checkpoint phục vụ khôi phục tiến trình. Một checkpoint ở ranh giới epoch thường có các thành phần sau:

| Thành phần | Vì sao cần lưu |
| --- | --- |
| Model state | Khôi phục tham số và bộ đệm của mô hình. |
| Optimizer state | Giữ momentum, moment của Adam, bộ đếm và trạng thái nhóm tham số. |
| Scheduler state | Tiếp tục đúng lịch learning rate. |
| Epoch và global step | Biết tiến trình đã hoàn thành đến đâu. |
| AMP GradScaler state | Giữ scale và trạng thái điều chỉnh khi huấn luyện mixed precision. |
| Best metric và thông tin early stopping | Tiếp tục lựa chọn checkpoint tốt nhất và quyết định dừng. |
| RNG state | Giữ trạng thái sinh số ngẫu nhiên của Python, NumPy, CPU và GPU khi cần tái lập. |
| Cấu hình và thông tin dữ liệu | Biết kiến trúc, optimizer, tiền xử lý, phiên bản dữ liệu và môi trường đã dùng. |
| EMA hoặc trạng thái phụ | Khôi phục moving average, gradient accumulation hay thành phần đặc thù nếu quy trình có sử dụng. |

Không phải mọi tác vụ đều cần mọi trường. Hãy chọn theo điểm khôi phục mong muốn và ghi rõ giới hạn. Checkpoint ở cuối epoch thường dễ tái lập hơn checkpoint giữa một epoch; khôi phục chính xác giữa epoch còn cần vị trí batch, trạng thái sampler và trạng thái worker nạp dữ liệu.

## 2. Chọn loại file theo mục đích

| Mục đích | Nên lưu | Khi nạp |
| --- | --- | --- |
| Chỉ suy luận bằng mô hình đã huấn luyện | Trọng số hoặc định dạng xuất mô hình phục vụ suy luận, kèm kiến trúc và tiền xử lý | Tạo mô hình tương thích, nạp trọng số, chuyển sang chế độ suy luận. |
| Tiếp tục huấn luyện từ cuối epoch | Model, optimizer, scheduler, epoch, global step và các trạng thái liên quan | Tạo lại các đối tượng, nạp đầy đủ trạng thái rồi tiếp tục vòng lặp. |
| Phục hồi sau sự cố giữa epoch | Toàn bộ trạng thái trên, cộng vị trí batch, sampler, RNG và trạng thái tích lũy gradient nếu có | Khôi phục cả tiến trình nạp dữ liệu và trạng thái vòng lặp. |
| Chọn mô hình tốt nhất | Checkpoint có metric validation và tiêu chí chọn rõ ràng | Nạp phiên bản tốt nhất để đánh giá hoặc triển khai. |
| Chia sẻ trọng số | Tệp trọng số cùng metadata về kiến trúc, dữ liệu và phiên bản | Kiểm tra nguồn gốc, cấu trúc và tính tương thích trước khi nạp. |

Nên phân biệt hai tên thường dùng:

- `last`: trạng thái mới nhất, ưu tiên khả năng tiếp tục huấn luyện.
- `best`: trạng thái đạt tiêu chí tốt nhất trên tập validation, ưu tiên đánh giá hoặc triển khai.

Hai file có thể trỏ đến cùng một epoch nhưng không nên giả định như vậy. Mô hình có validation loss tốt nhất có thể xuất hiện sớm hơn checkpoint mới nhất. Chỉ dùng tập validation để chọn `best`; giữ tập test độc lập cho đánh giá cuối cùng để tránh rò rỉ thông tin.

## 3. Lưu và khôi phục trong PyTorch

### 3.1. Dùng `state_dict` thay vì lưu nguyên đối tượng model

Trong PyTorch, `model.state_dict()` trả về mapping giữa tên tensor và trạng thái tương ứng. Mapping này bao gồm tham số học và các persistent buffer của module. Cách lưu phổ biến:

~~~python
import torch

torch.save(model.state_dict(), "model_weights.pt")
~~~

Để nạp, tạo lại kiến trúc tương thích rồi nạp state:

~~~python
model = MyModel(model_config)
state = torch.load(
    "model_weights.pt",
    map_location="cpu",
    weights_only=True,
)
model.load_state_dict(state)
model.eval()
~~~

`model.eval()` chuyển các lớp như Dropout và BatchNorm sang hành vi suy luận; nó không tự tắt tính toán gradient. Khi dự đoán, thường kết hợp với `torch.inference_mode()` hoặc `torch.no_grad()`.

`state_dict` chỉ lưu trạng thái tensor. Cần có định nghĩa kiến trúc và cấu hình tương thích để dựng lại `MyModel`. Khi nạp với `strict=True` (mặc định), PyTorch báo lỗi nếu tên hoặc kích thước tham số không khớp. Chỉ dùng `strict=False` khi chủ động chuyển một phần trọng số, và phải xem rõ danh sách key bị thiếu hoặc thừa.

### 3.2. Lưu checkpoint đầy đủ

Ví dụ dưới đây lưu trạng thái model, optimizer, scheduler, bộ đếm và scaler dùng cho mixed precision. Hàm nhận `config` ở dạng dictionary gồm các giá trị đơn giản như chuỗi, số, boolean, list và dictionary lồng nhau; tránh đưa đối tượng Python tùy ý vào checkpoint.

~~~python
from pathlib import Path
import os
import torch


def save_checkpoint(
    path,
    model,
    optimizer,
    scheduler,
    epoch_completed,
    global_step,
    best_val_loss,
    config,
    scaler=None,
):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    checkpoint = {
        "format_version": 1,
        "epoch_completed": int(epoch_completed),
        "global_step": int(global_step),
        "best_val_loss": float(best_val_loss),
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "scheduler_state_dict": (
            scheduler.state_dict() if scheduler is not None else None
        ),
        "scaler_state_dict": (
            scaler.state_dict() if scaler is not None else None
        ),
        "config": config,
    }

    # Ghi file tạm trước; chỉ thay file đích khi ghi xong.
    temporary_path = path.with_name(path.name + ".tmp")
    torch.save(checkpoint, temporary_path)
    os.replace(temporary_path, path)
~~~

`os.replace` giúp tránh để file đích ở trạng thái ghi dở nếu tiến trình bị gián đoạn trong lúc ghi file tạm. File tạm và file đích nên nằm trên cùng filesystem để thao tác thay thế có tính nguyên tử theo hỗ trợ của filesystem đó. Với object storage hoặc hệ thống file mạng, cần dùng cơ chế commit/versioning phù hợp của nền tảng.

Một checkpoint có thể được ghi sau khi kết thúc epoch, sau khi cập nhật scheduler và cập nhật best metric. Hãy thống nhất thời điểm lưu. Nếu ghi sau `scheduler.step()`, checkpoint chứa cả learning rate và bộ đếm scheduler sau lần điều chỉnh đó. Nếu ghi trước, vòng lặp khôi phục phải biết còn một lần scheduler step đang chờ.

### 3.3. Khôi phục trạng thái

Tạo mô hình, optimizer và scheduler theo đúng cấu hình trước khi nạp. Trong PyTorch, cần khởi tạo scheduler trước khi gọi `optimizer.load_state_dict()`, vì nạp optimizer state trước khi tạo scheduler có thể khiến learning rate vừa nạp bị scheduler ghi đè.

~~~python
checkpoint = torch.load(
    "checkpoints/last.pt",
    map_location="cpu",
    weights_only=True,
)

model = MyModel(checkpoint["config"]["model"])
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=checkpoint["config"]["learning_rate"],
)
scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
    optimizer,
    T_max=checkpoint["config"]["scheduler_t_max"],
)

# Đối tượng scheduler đã được tạo trước khi nạp optimizer state.
model.load_state_dict(checkpoint["model_state_dict"])
optimizer.load_state_dict(checkpoint["optimizer_state_dict"])

if scheduler is not None and checkpoint["scheduler_state_dict"] is not None:
    scheduler.load_state_dict(checkpoint["scheduler_state_dict"])

start_epoch = checkpoint["epoch_completed"] + 1
global_step = checkpoint["global_step"]
best_val_loss = checkpoint["best_val_loss"]
~~~

Ví dụ trên giả định checkpoint được lưu ở cuối epoch và `epoch_completed` là số thứ tự epoch đã hoàn tất, bắt đầu từ 0. Vì vậy epoch tiếp theo bằng `epoch_completed + 1`. Nếu dự án đánh số epoch từ 1, hãy thay quy ước tương ứng và ghi rõ trong metadata.

Khi dùng AMP với `torch.amp.GradScaler`, cũng cần nạp `scaler_state_dict` vào scaler mới tạo:

~~~python
if scaler is not None and checkpoint["scaler_state_dict"] is not None:
    scaler.load_state_dict(checkpoint["scaler_state_dict"])
~~~

Không bỏ qua trạng thái scaler nếu muốn tiếp tục đúng quy trình mixed precision. Với checkpoint chỉ dùng để suy luận, không cần tạo optimizer, scheduler hay scaler.

### 3.4. Lưu RNG state để tái lập

Seed chỉ là điểm khởi đầu. Trong quá trình huấn luyện, bộ sinh số ngẫu nhiên liên tục thay đổi trạng thái khi xáo trộn dữ liệu, dropout, augmentation và lấy mẫu. Muốn tiếp tục gần sát quỹ đạo cũ, cần lưu trạng thái hiện tại của các bộ sinh đó.

Để checkpoint có thể nạp ở chế độ `weights_only=True`, ví dụ sau chuyển trạng thái NumPy thành tensor và chỉ giữ các kiểu dữ liệu cơ bản:

~~~python
import random
import numpy as np
import torch


def capture_rng_state():
    np_name, np_keys, np_pos, np_has_gauss, np_cached = np.random.get_state()
    return {
        "python": random.getstate(),
        "numpy": {
            "algorithm": np_name,
            "keys": torch.from_numpy(np_keys.copy()),
            "position": int(np_pos),
            "has_gauss": int(np_has_gauss),
            "cached_gaussian": float(np_cached),
        },
        "torch_cpu": torch.get_rng_state(),
        "torch_cuda": (
            torch.cuda.get_rng_state_all()
            if torch.cuda.is_available() and torch.cuda.is_initialized()
            else []
        ),
    }


def restore_rng_state(state):
    random.setstate(state["python"])

    np_state = state["numpy"]
    np.random.set_state((
        np_state["algorithm"],
        np_state["keys"].cpu().numpy().astype(np.uint32, copy=False),
        int(np_state["position"]),
        int(np_state["has_gauss"]),
        float(np_state["cached_gaussian"]),
    ))

    torch.set_rng_state(state["torch_cpu"].cpu())
    cuda_states = state["torch_cuda"]
    if cuda_states and torch.cuda.is_available():
        if len(cuda_states) != torch.cuda.device_count():
            raise RuntimeError("Số GPU hiện tại khác checkpoint; không thể khôi phục RNG CUDA chính xác.")
        torch.cuda.set_rng_state_all([value.cpu() for value in cuda_states])
~~~

Thêm `"rng_state": capture_rng_state()` vào dictionary checkpoint và gọi `restore_rng_state(checkpoint["rng_state"])` khi khôi phục. Thời điểm gọi cũng quan trọng: hãy tạo lại các đối tượng và cấu trúc dữ liệu cần thiết trước, sau đó khôi phục RNG ngay trước khi tạo iterator hoặc thực hiện thao tác ngẫu nhiên tiếp theo. Nếu tạo iterator DataLoader sau khi khôi phục, chính thao tác đó có thể tiêu thụ RNG và làm thay đổi chuỗi lấy mẫu.

RNG state chưa đủ để đảm bảo kết quả bit-for-bit trên mọi phần cứng. Một số phép toán CUDA không xác định, khác biệt thư viện, số worker, thứ tự nạp dữ liệu và thay đổi phiên bản framework có thể làm kết quả khác. Khôi phục chính xác giữa epoch còn đòi hỏi trạng thái sampler, vị trí batch, RNG của worker và gradient đang tích lũy nếu checkpoint được tạo giữa các micro-batch.

### 3.5. Vòng lặp lưu `last` và `best`

Một cách tổ chức thông dụng là luôn cập nhật checkpoint mới nhất và chỉ ghi checkpoint tốt nhất khi metric validation cải thiện:

~~~python
# Lần chạy mới dùng vô cực; khi resume, lấy best metric từ checkpoint.
best_val_loss = (
    checkpoint["best_val_loss"] if checkpoint is not None else float("inf")
)

for epoch in range(start_epoch, num_epochs):
    train_one_epoch(...)
    val_loss = validate(...)

    # Với scheduler theo epoch, gọi step đúng thời điểm đã quy định.
    scheduler.step()
    improved = val_loss < best_val_loss
    if improved:
        best_val_loss = val_loss

    save_checkpoint(
        "checkpoints/last.pt",
        model, optimizer, scheduler,
        epoch_completed=epoch,
        global_step=global_step,
        best_val_loss=best_val_loss,
        config=config,
        scaler=scaler,
    )

    if improved:
        save_checkpoint(
            "checkpoints/best.pt",
            model, optimizer, scheduler,
            epoch_completed=epoch,
            global_step=global_step,
            best_val_loss=best_val_loss,
            config=config,
            scaler=scaler,
        )
~~~

Đây là mẫu tổ chức, cần điều chỉnh nếu scheduler được gọi theo batch, theo validation metric hoặc theo quy tắc khác. Ví dụ `ReduceLROnPlateau` nhận metric validation qua `scheduler.step(val_loss)`; không gọi nó như scheduler chỉ đếm epoch. Tương tự, `global_step` phải tăng tại đúng điểm optimizer thực sự cập nhật tham số, đặc biệt khi dùng gradient accumulation hoặc AMP.

## 4. Keras và TensorFlow: lưu mô hình và khôi phục tiến trình

### 4.1. Định dạng `.keras` cho toàn bộ mô hình

Với API Keras 3, khi model đã được biên dịch bằng `compile`, định dạng `.keras` có thể lưu cấu trúc, trọng số và trạng thái optimizer cùng cấu hình huấn luyện. Ví dụ:

~~~python
model.save("artifacts/model.keras")

restored_model = keras.saving.load_model(
    "artifacts/model.keras",
    safe_mode=True,
)
~~~

Đây là lựa chọn thuận tiện khi muốn nạp lại mô hình để đánh giá hoặc tiếp tục huấn luyện trong Keras. Nếu mô hình dùng custom layer, custom loss hoặc custom metric, hãy đăng ký đối tượng tùy chỉnh hoặc cung cấp `custom_objects` khi nạp. Cần kiểm tra lại optimizer và trạng thái compile sau khi khôi phục.

### 4.2. Chỉ lưu trọng số

Nếu kiến trúc được quản lý trong mã nguồn và mục tiêu chỉ là nạp tham số:

~~~python
model.save_weights("artifacts/model.weights.h5")
model.load_weights("artifacts/model.weights.h5")
~~~

Với định dạng weights-only, kiến trúc phải được tạo lại tương thích trước khi nạp. Tệp trọng số không phải checkpoint hoàn chỉnh cho lần tiếp tục huấn luyện vì nó không đại diện đầy đủ lịch sử optimizer, scheduler, epoch, RNG hay trạng thái vòng lặp tùy chỉnh.

### 4.3. `ModelCheckpoint` và `BackupAndRestore`

Keras cung cấp callback để tự động lưu trong `fit()`:

~~~python
callbacks = [
    keras.callbacks.ModelCheckpoint(
        filepath="artifacts/best.keras",
        monitor="val_loss",
        mode="min",
        save_best_only=True,
    ),
    keras.callbacks.BackupAndRestore(
        backup_dir="artifacts/training_backup",
    ),
]

history = model.fit(
    train_dataset,
    validation_data=validation_dataset,
    epochs=epochs,
    callbacks=callbacks,
)
~~~

`ModelCheckpoint` lưu mô hình hoặc trọng số theo lịch và tiêu chí metric. Khi `save_best_only=True`, nó giữ phiên bản tốt nhất theo `monitor` và `mode`. Nếu dùng `save_weights_only=True`, đường dẫn cần tuân theo định dạng weights của Keras, thường có hậu tố `.weights.h5`.

`BackupAndRestore` phục vụ khôi phục một lần huấn luyện `fit()` khi tiến trình bị gián đoạn. Callback quản lý bản sao lưu phục hồi trong thư mục được chỉ định; cần bảo đảm thư mục này có quyền ghi và dung lượng phù hợp. Nó không thay thế chiến lược lưu artifact triển khai, quản lý metadata thực nghiệm hoặc lưu trạng thái của một vòng lặp huấn luyện tùy chỉnh nằm ngoài `fit()`.

### 4.4. `tf.train.Checkpoint` cho vòng lặp tùy chỉnh

Với custom training loop, có thể dùng `tf.train.Checkpoint` để theo dõi các đối tượng có trạng thái như model, optimizer và biến đếm:

~~~python
import tensorflow as tf

epoch = tf.Variable(0, trainable=False, dtype=tf.int64, name="epoch")
global_step = tf.Variable(
    0, trainable=False, dtype=tf.int64, name="global_step"
)

checkpoint = tf.train.Checkpoint(
    model=model,
    optimizer=optimizer,
    epoch=epoch,
    global_step=global_step,
)
manager = tf.train.CheckpointManager(
    checkpoint,
    directory="artifacts/tf_checkpoints",
    max_to_keep=5,
)

# Lưu tại một ranh giới đã xác định trong vòng lặp.
manager.save(checkpoint_number=int(global_step.numpy()))
~~~

Khôi phục checkpoint mới nhất:

~~~python
latest = manager.latest_checkpoint
if latest:
    status = checkpoint.restore(latest)
    status.assert_existing_objects_matched()
    print("Khôi phục từ:", latest)
else:
    print("Chưa có checkpoint; bắt đầu huấn luyện mới.")
~~~

Nên tạo model và các biến cần thiết trước khi kiểm tra trạng thái khôi phục. Cơ chế deferred restoration của TensorFlow có thể ghép trạng thái với biến được tạo sau đó, nhưng kiểm tra sau khi các biến đã tồn tại sẽ giúp phát hiện thiếu hoặc thừa đối tượng. Dùng `assert_consumed()` khi muốn yêu cầu tất cả đối tượng trong checkpoint đều được ghép; nếu chỉ khôi phục một phần có chủ đích, hãy ghi rõ phần nào được bỏ qua và vì sao.

Nếu learning rate dùng `LearningRateSchedule` phụ thuộc `optimizer.iterations`, việc khôi phục optimizer sẽ khôi phục bộ đếm bước liên quan. Nếu tự xây dựng scheduler có trạng thái riêng như patience, best metric hoặc chu kỳ, hãy biểu diễn các giá trị đó bằng biến có thể theo dõi và đưa chúng vào `tf.train.Checkpoint`. Một hàm learning rate thuần túy không tự lưu được trạng thái Python bên ngoài.

### 4.5. Artifact huấn luyện và artifact suy luận

Định dạng checkpoint phục vụ tiếp tục huấn luyện có thể chứa nhiều trạng thái không cần thiết khi triển khai. Khi chuẩn bị artifact suy luận, hãy đóng gói riêng:

- Trọng số hoặc mô hình đã xuất.
- Kiến trúc và phiên bản framework tương thích.
- Tiền xử lý đầu vào, chuẩn hóa, vocabulary/tokenizer, nhãn và cách giải mã.
- Kích thước đầu vào, thứ tự đặc trưng, đơn vị và các giả định về dữ liệu.
- Metric đánh giá, mã phiên bản thực nghiệm và checksum của artifact.

Trong Keras 3, `model.export(...)` có thể tạo artifact phục vụ triển khai suy luận. Trong TensorFlow, `tf.saved_model` cũng có thể đóng gói mô hình theo giao diện phục vụ. Các artifact này cần được kiểm tra theo môi trường đích; không nên mặc định rằng một artifact phục vụ suy luận có thể khôi phục đầy đủ optimizer, scheduler và vòng lặp huấn luyện.

## 5. Lưu scheduler và xác định điểm khôi phục

### 5.1. Scheduler theo epoch, batch và metric

Lịch học có thể được kích hoạt ở các thời điểm khác nhau:

| Loại lịch | Thời điểm cập nhật thường gặp | Trạng thái cần khôi phục |
| --- | --- | --- |
| Step theo epoch | Sau mỗi epoch | Epoch hiện tại, bộ đếm và learning rate. |
| Step theo batch | Sau mỗi lần optimizer cập nhật | Global step và bộ đếm scheduler. |
| Warm-up rồi decay | Theo số bước hoặc epoch | Vị trí trong warm-up và pha decay. |
| Reduce on plateau | Sau khi có metric validation | Best metric, patience, cooldown và learning rate. |
| Cosine restart | Theo chu kỳ bước hoặc epoch | Vị trí trong chu kỳ, số chu kỳ và bước hiện tại. |

Một lỗi thường gặp là khôi phục optimizer nhưng bỏ quên scheduler. Khi đó learning rate có thể quay về mức khởi tạo hoặc scheduler bắt đầu lại chu kỳ, làm cho các bước cập nhật sau checkpoint khác với dự định.

Một lỗi khác là gọi `scheduler.step()` sai thứ tự. Với nhiều scheduler của PyTorch, quy trình thường là cập nhật optimizer rồi mới cập nhật scheduler; scheduler theo metric như `ReduceLROnPlateau` cần được gọi với metric validation. Hãy theo tài liệu của scheduler cụ thể và giữ cùng thứ tự giữa lần chạy ban đầu và lần khôi phục.

### 5.2. Checkpoint ở cuối epoch và giữa epoch

**Cuối epoch** là điểm khôi phục đơn giản:

1. Hoàn thành toàn bộ batch huấn luyện của epoch.
2. Đánh giá validation.
3. Cập nhật scheduler và early stopping theo quy ước đã chọn.
4. Ghi `last`, và ghi `best` nếu metric cải thiện.
5. Bắt đầu epoch kế tiếp.

**Giữa epoch** cần thêm trạng thái:

- Epoch hiện tại và chỉ số batch tiếp theo.
- Trạng thái sampler hoặc permutation của dữ liệu.
- Trạng thái generator dùng để tạo batch và augmentation.
- Gradient đang tích lũy nếu dùng gradient accumulation mà chưa gọi optimizer step.
- Trạng thái scaler và mọi bộ đệm liên quan.
- Vị trí của pipeline dữ liệu nếu có prefetch hoặc streaming.

Nếu không lưu đủ các thành phần này, vẫn có thể khôi phục gần đúng bằng cách bắt đầu lại epoch, nhưng sẽ có mẫu được đọc lại hoặc thứ tự dữ liệu thay đổi. Hãy ghi rõ chính sách này trong báo cáo thực nghiệm.

### 5.3. Distributed training

Với huấn luyện phân tán, không phải mọi worker đều được phép ghi cùng một file checkpoint. Cần chỉ định tiến trình chịu trách nhiệm ghi và đồng bộ các worker tại ranh giới thích hợp. Với FSDP, DeepSpeed hoặc các cơ chế sharding, trạng thái có thể được phân mảnh theo rank; hãy sử dụng API lưu/khôi phục do framework phân tán cung cấp và tuân thủ quy trình gom hoặc nạp shard.

Chỉ lưu model state từ một rank là chưa chắc đủ để khôi phục toàn bộ optimizer state phân tán. Cần phân biệt checkpoint đầy đủ có thể tiếp tục huấn luyện với một bản trọng số đã được gom để suy luận. Tên thư mục, số rank, world size và định dạng shard nên được ghi vào metadata.

## 6. Tính an toàn, độ tin cậy và quản lý phiên bản

### 6.1. Không nạp checkpoint không rõ nguồn gốc một cách tùy tiện

Một số định dạng serialization có thể lưu đối tượng Python và thực thi hành vi khi giải tuần tự. Vì vậy:

- Chỉ nạp checkpoint từ nguồn tin cậy, có kiểm tra quyền truy cập và nguồn gốc.
- Với PyTorch, ưu tiên `state_dict` và dictionary chứa tensor cùng kiểu dữ liệu cơ bản; dùng `torch.load(..., weights_only=True)` khi tương thích.
- Không tắt `weights_only` để nạp một file không rõ nguồn gốc. Chế độ nạp đầy đủ pickle có thể thực thi mã tùy ý.
- Nếu cần chia sẻ riêng trọng số, có thể cân nhắc định dạng tensor an toàn như Safetensors; nhưng phải lưu metadata kiến trúc và trạng thái optimizer riêng nếu muốn tiếp tục huấn luyện.
- Kiểm tra checksum, kích thước file, tên key và kích thước tensor trước khi sử dụng artifact.

Checkpoint có thể chứa thông tin nhạy cảm gián tiếp như đường dẫn dữ liệu, cấu hình hệ thống hoặc metadata nội bộ. Không đưa token truy cập, mật khẩu hay dữ liệu cá nhân không cần thiết vào dictionary checkpoint. Kiểm soát quyền đọc và thời hạn lưu file theo chính sách của dự án.

### 6.2. Ghi file có tính nguyên tử

Không nên ghi đè trực tiếp checkpoint đang được dùng nếu có nguy cơ tiến trình bị dừng giữa lúc ghi. Một mẫu chung:

1. Ghi vào file tạm trong cùng thư mục.
2. Đợi thao tác ghi hoàn tất và đóng file.
3. Đổi tên hoặc thay thế file đích bằng thao tác nguyên tử mà filesystem hỗ trợ.
4. Chỉ xóa bản cũ sau khi bản mới đã được xác minh.

Với object storage, dùng cơ chế upload hoàn tất rồi mới cập nhật manifest hoặc pointer tới phiên bản mới. Không giả định `rename` trên mọi dịch vụ đám mây đều có cùng ngữ nghĩa với filesystem cục bộ.

### 6.3. Chính sách giữ checkpoint

Lưu mọi epoch sẽ nhanh chóng tốn dung lượng. Một chính sách thực tế có thể là:

- Giữ checkpoint `last` mới nhất để phục hồi.
- Giữ checkpoint `best` theo metric validation.
- Giữ thêm một số checkpoint định kỳ để quay lại khi phát hiện lỗi dữ liệu hoặc cấu hình.
- Xóa phiên bản cũ theo quy tắc rõ ràng sau khi xác nhận file mới đọc được.

Với mô hình lớn, có thể lưu checkpoint ít thường xuyên hơn nhưng phải cân bằng giữa chi phí ghi và lượng công việc có thể mất khi sự cố xảy ra. Ghi lại tần suất và chính sách retention để người khác hiểu tại sao một số mốc huấn luyện không còn tồn tại.

## 7. Metadata để tái lập thực nghiệm

Một file checkpoint tự thân không đủ để mô tả toàn bộ thực nghiệm. Nên đi kèm manifest hoặc cấu hình đã chuẩn hóa:

| Nhóm | Trường nên ghi |
| --- | --- |
| Định danh | Experiment ID, tên mô hình, phiên bản mã nguồn hoặc Git commit. |
| Dữ liệu | Dataset version/fingerprint, cách chia train/validation/test, tiền xử lý và augmentation. |
| Kiến trúc | Cấu hình layer, kích thước đầu vào, số lớp, vocabulary hoặc schema đặc trưng. |
| Huấn luyện | Loss, optimizer, scheduler, learning rate, batch size, số epoch và gradient accumulation. |
| Môi trường | Phiên bản Python/framework, CUDA/cuDNN, loại thiết bị và số worker. |
| Kết quả | Metric validation, best epoch, global step và tiêu chí chọn checkpoint. |
| Artifact | Đường dẫn, checksum, định dạng, ngày tạo và chính sách lưu trữ. |

Không cần chép toàn bộ dữ liệu vào checkpoint. Hãy ghi một định danh phiên bản dữ liệu có thể truy xuất, cùng fingerprint hoặc checksum phù hợp. Với dữ liệu lớn hoặc thay đổi theo thời gian, chỉ ghi tên dataset chung là chưa đủ để tái lập.

Đối với mô hình văn bản, phải ghi tokenizer và phiên bản vocabulary; đối với ảnh, ghi kích thước, thứ tự kênh và quy tắc chuẩn hóa; đối với âm thanh, ghi sample rate và cách tạo đặc trưng; đối với chuỗi thời gian, ghi tần suất, cửa sổ và quy tắc căn chỉnh; đối với đồ thị, ghi schema node/edge và quy tắc tạo subgraph. Các chi tiết này có thể quyết định đầu ra dù trọng số không đổi.

## 8. Quy trình kiểm tra sau khi khôi phục

Không nên kết luận khôi phục thành công chỉ vì lệnh nạp file không báo lỗi. Hãy kiểm tra theo từng lớp:

1. **Tính toàn vẹn file:** file tồn tại, dung lượng hợp lý, checksum khớp nếu có.
2. **Tính tương thích kiến trúc:** các key và kích thước tensor khớp; không bỏ qua missing/unexpected keys ngoài dự kiến.
3. **Optimizer:** số nhóm tham số, learning rate, moment và bộ đếm được nạp.
4. **Scheduler:** epoch/step, best metric, patience và learning rate tiếp theo đúng với mốc lưu.
5. **Tiến trình:** epoch tiếp theo và global step không bị đặt lại.
6. **Đầu ra:** với một batch cố định ở chế độ đánh giá, dự đoán trước và sau khôi phục phải khớp trong dung sai đã định.
7. **Bước tiếp theo:** chạy một batch huấn luyện và xác minh loss hữu hạn, gradient hợp lệ, optimizer step tăng đúng và learning rate được điều chỉnh đúng.

Nếu cần tái lập nghiêm ngặt, hãy lưu một batch kiểm chứng nhỏ hoặc fingerprint của batch, cùng metric và dự đoán tham chiếu. Không lưu dữ liệu nhạy cảm chỉ để tạo kiểm thử; có thể tạo dữ liệu tổng hợp có cấu trúc tương đương.

## 9. Ví dụ kiểm chứng checkpoint PyTorch

Đoạn mã dưới đây minh họa kiểm tra tính nhất quán của trọng số và trạng thái optimizer sau khi nạp. Nó giả định `model`, `optimizer`, `scheduler` và `checkpoint` đã được tạo theo các phần trước:

~~~python
import torch

# Tạo mô hình mới cùng kiến trúc và nạp trạng thái.
restored_model = MyModel(config["model"])
restored_optimizer = torch.optim.AdamW(
    restored_model.parameters(),
    lr=config["learning_rate"],
)
restored_scheduler = make_scheduler(restored_optimizer, config)

restored_model.load_state_dict(checkpoint["model_state_dict"])
restored_optimizer.load_state_dict(checkpoint["optimizer_state_dict"])
if checkpoint["scheduler_state_dict"] is not None:
    restored_scheduler.load_state_dict(checkpoint["scheduler_state_dict"])

# Đối chiếu dự đoán trên một batch kiểm chứng cố định.
model.eval()
restored_model.eval()
with torch.inference_mode():
    expected = model(validation_probe)
    actual = restored_model(validation_probe)

torch.testing.assert_close(actual, expected, rtol=1e-5, atol=1e-6)

# Đối chiếu một số thông tin huấn luyện quan trọng.
assert restored_optimizer.param_groups[0]["lr"] == optimizer.param_groups[0]["lr"]
assert restored_scheduler.state_dict() == scheduler.state_dict()
assert checkpoint["global_step"] >= 0
~~~

Trong dự án thực tế, phép so sánh dictionary scheduler có thể cần chuẩn hóa nếu state chứa tensor hoặc cấu trúc phức tạp. Hãy so sánh từng trường có ý nghĩa như `last_epoch`, bộ đếm, learning rate và metric. Khi chạy trên thiết bị hoặc phiên bản thư viện khác, có thể cần dung sai phù hợp thay vì so sánh bit tuyệt đối.

Sau khi kiểm tra suy luận, nên chạy thêm một bước huấn luyện từ bản sao đã khôi phục và xác nhận:

- Loss là số hữu hạn.
- Gradient không chứa NaN hoặc Inf.
- Optimizer state được cập nhật.
- Global step tăng đúng một lần cho mỗi lần cập nhật tham số.
- Scheduler chỉ thay đổi learning rate ở thời điểm quy định.

Đây là kiểm tra quan trọng vì model weights có thể nạp đúng trong khi optimizer hoặc scheduler vẫn bị đặt lại.

## 10. Lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ lưu model weights rồi kỳ vọng tiếp tục Adam như cũ | Moment và bộ đếm Adam bị mất | Lưu và nạp optimizer state. |
| Quên scheduler state | Learning rate quay lại pha đầu hoặc sai chu kỳ | Lưu scheduler state hoặc trạng thái điều khiển lịch. |
| Khôi phục optimizer trước khi khởi tạo scheduler trong PyTorch | Learning rate vừa nạp có thể bị ghi đè | Khởi tạo scheduler trước, sau đó nạp optimizer state. |
| Lưu sai mốc epoch/global step | Lặp lại hoặc bỏ qua batch/epoch | Định nghĩa rõ `epoch_completed` và `next_epoch`. |
| Chọn `best` theo test set | Rò rỉ thông tin đánh giá | Chọn bằng validation; chỉ dùng test cho đánh giá cuối. |
| Nạp model nhưng quên `eval()` khi suy luận | Dropout/BatchNorm có hành vi không phù hợp | Chuyển sang chế độ đánh giá và dùng inference mode. |
| Khôi phục giữa epoch mà không lưu sampler | Thứ tự mẫu và augmentation thay đổi | Lưu sampler/RNG/position hoặc bắt đầu lại epoch và ghi rõ giới hạn. |
| Ghi đè checkpoint trực tiếp | File có thể hỏng khi tiến trình bị ngắt | Ghi file tạm, xác minh rồi thay thế. |
| Dùng `strict=False` mà không kiểm tra key | Một phần mô hình có thể chưa được nạp | In và rà soát missing/unexpected keys. |
| Nạp file pickle không tin cậy | Nguy cơ thực thi mã khi giải tuần tự | Chỉ nạp nguồn tin cậy, ưu tiên định dạng và chế độ an toàn. |
| Lưu mô hình mà thiếu tiền xử lý | Đầu ra triển khai khác lúc đánh giá | Phiên bản hóa tokenizer, chuẩn hóa và schema đầu vào. |

## 11. Bài tập thực hành và tự đối chiếu

Hãy tự giải từng bài trước khi mở phần đáp án. Mỗi bài mô tả một tình huống độc lập.

### Bài 1 — Chọn thành phần cần lưu

Một mô hình ảnh đang huấn luyện bằng AdamW, cosine scheduler và mixed precision. Nhóm cần tiếp tục từ cuối epoch sau khi máy chủ khởi động lại, đồng thời giữ mô hình validation tốt nhất để triển khai. Hãy liệt kê các trạng thái cần lưu trong `last` và các thành phần cần có trong artifact `best` phục vụ suy luận.

### Bài 2 — Phát hiện lỗi thứ tự khôi phục

Một đoạn mã tạo model, nạp optimizer state rồi mới tạo `StepLR`. Sau khi khôi phục, learning rate quay về giá trị khởi tạo. Giải thích nguyên nhân và sắp xếp lại thứ tự khởi tạo/nạp các đối tượng.

### Bài 3 — Tiếp tục giữa epoch

Một pipeline chuỗi thời gian dùng `shuffle`, augmentation ngẫu nhiên và gradient accumulation 4 micro-batch cho mỗi optimizer step. Hãy giải thích vì sao chỉ lưu model, optimizer và epoch chưa đủ nếu checkpoint được ghi sau micro-batch thứ hai. Nêu các trạng thái bổ sung cần lưu hoặc đề xuất điểm lưu an toàn hơn.

### Bài 4 — Kiểm tra artifact triển khai

Một mô hình văn bản nạp được trọng số và chạy không lỗi nhưng dự đoán khác với kết quả thực nghiệm. Liệt kê ít nhất năm thông tin ngoài trọng số cần kiểm tra. Giải thích cách thiết kế một phép kiểm chứng trước khi phát hành.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** `last` nên có model state, AdamW state, cosine scheduler state, GradScaler state, epoch hoàn thành, global step, best validation metric, cấu hình, RNG state và metadata dữ liệu. Nếu chỉ khôi phục ở cuối epoch thì có thể không cần vị trí batch; vẫn cần xác định quy ước gọi scheduler. `best` cần trọng số/buffer của mô hình, kiến trúc, tiền xử lý ảnh, nhãn, metric và phiên bản mã nguồn/framework. Không cần optimizer state cho suy luận thông thường.

**Bài 2.** Scheduler được tạo sau khi nạp optimizer có thể khởi tạo lại learning rate trong các parameter group. Hãy tạo model, optimizer và scheduler trước; sau đó nạp model state, optimizer state và scheduler state. Kiểm tra learning rate và bộ đếm scheduler ngay sau khôi phục.

**Bài 3.** Sau micro-batch thứ hai, gradient đã tích lũy nhưng chưa được optimizer áp dụng. Cần lưu gradient hiện tại của từng tham số, vị trí micro-batch trong chu kỳ accumulation, scaler state, RNG của Python/NumPy/CPU/GPU, trạng thái sampler và vị trí dữ liệu/augmentation. Nếu pipeline khó khôi phục chính xác, chọn lưu sau optimizer step ở cuối accumulation cycle hoặc cuối epoch, rồi ghi rõ phần dữ liệu có thể phải chạy lại.

**Bài 4.** Kiểm tra tokenizer và vocabulary, thứ tự token/special token, quy tắc padding/truncation, max sequence length, chuẩn hóa đầu vào, kiến trúc/config, mapping nhãn, hậu xử lý, phiên bản dataset và framework. Dùng một batch kiểm chứng cố định với đầu ra tham chiếu, nạp artifact vào môi trường đích, so sánh logits/xác suất và metric trong dung sai quy định trước khi phát hành.

</details>

## 12. Ghi nhớ

- **Model weights** cho biết mô hình tính đầu ra như thế nào tại thời điểm lưu.
- **Optimizer state** giữ lịch sử cập nhật để tiếp tục đúng thuật toán tối ưu.
- **Scheduler state** giữ vị trí trong lịch learning rate.
- **Checkpoint** kết hợp các trạng thái cần thiết để khôi phục tiến trình huấn luyện.
- **Inference artifact** cần thêm kiến trúc, tiền xử lý và metadata triển khai; nó không mặc nhiên là checkpoint huấn luyện.

Hãy xác định mục tiêu lưu trước khi chọn định dạng. Nếu muốn tiếp tục huấn luyện, lưu mọi trạng thái ảnh hưởng đến bước cập nhật tiếp theo. Nếu muốn triển khai, đóng gói mô hình cùng toàn bộ quy ước đầu vào/đầu ra. Cuối cùng, luôn thử nạp checkpoint trong một tiến trình mới và kiểm tra ít nhất một dự đoán cùng một bước cập nhật trước khi coi bản lưu là đáng tin cậy.
