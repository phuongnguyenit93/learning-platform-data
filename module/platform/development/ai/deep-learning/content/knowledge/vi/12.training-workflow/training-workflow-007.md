# Tiếp tục huấn luyện sau gián đoạn với trạng thái được khôi phục đầy đủ

Huấn luyện một mạng nơ-ron có thể kéo dài hàng giờ hoặc nhiều ngày. Quá trình có thể bị dừng do hết thời gian chạy, mất kết nối, lỗi phần cứng hoặc cần chuyển sang máy khác. Nếu chỉ lưu **trọng số mô hình**, lần chạy tiếp theo có thể nạp được tham số nhưng chưa chắc tiếp tục đúng trạng thái tối ưu trước khi dừng.

Muốn **resume training** đáng tin cậy, cần lưu và khôi phục đồng bộ trạng thái của mô hình, optimizer, scheduler, bộ tăng cường độ chính xác, bộ lấy mẫu dữ liệu, bộ sinh số ngẫu nhiên và tiến độ huấn luyện. Bài này thuộc chương **Quy trình huấn luyện** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm.

Sau bài học, người học có thể:

- Phân biệt **resume** một phiên huấn luyện với **warm start** từ trọng số đã có.
- Xác định các trạng thái cần lưu ngoài **model.state_dict()**.
- Tạo checkpoint an toàn, có phiên bản và có thể thay thế nguyên tử.
- Khôi phục đúng thứ tự model, optimizer, scheduler, AMP scaler, sampler và RNG.
- Thiết kế checkpoint theo ranh giới optimizer step, epoch hoặc giữa epoch.
- Kiểm tra tính liên tục bằng cách so sánh một lần chạy liền mạch với một lần bị ngắt rồi tiếp tục.

## 1. Resume khác gì nạp lại trọng số?

Một mạng có tham số \( \theta_t \) được cập nhật theo:

\[
\theta_{t+1}=\operatorname{OptimizerStep}
(\theta_t,\nabla_\theta L_t,\text{optimizer state}_t).
\]

Với SGD có momentum, trạng thái optimizer còn chứa vector vận tốc. Với Adam/AdamW, nó còn chứa các moment bậc một và bậc hai, bộ đếm bước và thông tin nhóm tham số. Vì vậy, cùng một trọng số \( \theta_t \) nhưng khác trạng thái optimizer có thể tạo ra bước cập nhật tiếp theo khác nhau.

**Nạp trọng số** chỉ khôi phục tham số mô hình. **Resume đầy đủ** khôi phục cả các trạng thái quyết định bước học tiếp theo và thứ tự dữ liệu tiếp theo.

| Cách bắt đầu | Thứ được khôi phục | Mục đích |
|---|---|---|
| Huấn luyện mới (*from scratch*) | Khởi tạo mô hình, optimizer và tiến độ từ đầu | Thử nghiệm mới |
| Warm start / fine-tuning | Trọng số pretrained hoặc trọng số một mô hình khác; optimizer thường khởi tạo mới | Chuyển miền, thay head hoặc tiếp tục học với mục tiêu mới |
| Resume từ checkpoint đầy đủ | Trọng số, optimizer, scheduler, RNG, dữ liệu và tiến độ đã lưu | Tiếp tục cùng một thí nghiệm sau gián đoạn |
| Chỉ nạp best model | Trọng số tại epoch có metric validation tốt nhất | Suy luận hoặc bắt đầu một lần fine-tuning mới |

Không nên gọi một lần chạy là “resume chính xác” nếu chỉ nạp trọng số rồi tạo AdamW mới. Đó là một lần **khởi động lại tối ưu hóa từ trọng số cũ**; cách này có thể hợp lệ nếu chủ đích thay đổi learning rate, optimizer hoặc mục tiêu, nhưng phải ghi rõ.

## 2. Một checkpoint đầy đủ cần chứa những gì?

Checkpoint nên mô tả đủ trạng thái để tái tạo bước tiếp theo, đồng thời có metadata giúp phát hiện việc nạp nhầm dữ liệu hoặc cấu hình.

| Thành phần | Ví dụ trạng thái cần lưu | Vì sao cần? |
|---|---|---|
| Mô hình | **model.state_dict()** | Khôi phục tham số và buffer như running statistics của BatchNorm |
| Optimizer | **optimizer.state_dict()** | Khôi phục momentum, Adam moments, step counter và parameter groups |
| Scheduler | **scheduler.state_dict()** | Khôi phục vị trí trong lịch learning rate và trạng thái lịch |
| AMP scaler | **GradScaler.state_dict()** nếu dùng | Khôi phục scale và lịch phát hiện overflow |
| EMA/SWA | Trạng thái mô hình trung bình và bộ đếm nếu dùng | Tiếp tục đúng cơ chế cập nhật trọng số trung bình |
| Tiến độ | Epoch, batch/microstep, global step, optimizer step | Biết chính xác phần công việc đã hoàn tất |
| Bộ lấy mẫu | Thứ tự mẫu, cursor, generator state hoặc sampler state | Không lặp/bỏ mẫu khi tiếp tục giữa epoch |
| RNG | Python, NumPy, PyTorch CPU và từng CUDA device | Tái tạo augmentation, dropout, sampling và các phép ngẫu nhiên |
| Gradient tích lũy | Gradient của tham số và microstep nếu lưu giữa accumulation | Gradient chưa được optimizer cập nhật không nằm trong model state |
| Early stopping | Best metric, patience/bad epochs, epoch tốt nhất | Tiếp tục đúng quyết định dừng sớm |
| Cấu hình | Kiến trúc, optimizer, scheduler, batch size, precision, seed | Khởi tạo đúng đối tượng trước khi nạp state |
| Dữ liệu | Phiên bản dataset, split, manifest, preprocessing và sampler config | Bảo đảm cùng nguồn dữ liệu và thứ tự xử lý |
| Thông tin phần mềm | Phiên bản code, PyTorch, CUDA và môi trường liên quan | Giải thích khác biệt khi chạy trên môi trường khác |

**Không phải mọi thí nghiệm đều cần mọi trường.** Ví dụ không dùng AMP thì không có scaler; không dùng EMA thì không có trạng thái EMA. Nhưng trường nào có ảnh hưởng tới bước học tiếp theo thì phải được lưu hoặc được tái tạo có chủ đích.

### 2.1. Trọng số và buffer của mô hình

State dictionary thường chứa cả tham số học được và các buffer đã đăng ký, ví dụ running mean và running variance của BatchNorm. Lưu riêng từng tensor trọng số bằng cách tự duyệt danh sách parameters có thể bỏ sót buffer hoặc trạng thái của module.

Thông thường nên lưu **model.state_dict()** thay vì pickle toàn bộ object model. Khi khôi phục, tạo đúng kiến trúc từ cấu hình đã lưu rồi gọi **load_state_dict()**. Cách này giảm phụ thuộc vào đường dẫn lớp Python và cấu trúc object tại thời điểm lưu.

### 2.2. Optimizer state quan trọng như thế nào?

Với Adam, ngoài trọng số, mỗi tham số thường có các trạng thái:

\[
m_t=\beta_1m_{t-1}+(1-\beta_1)g_t,\qquad
v_t=\beta_2v_{t-1}+(1-\beta_2)g_t^2.
\]

Optimizer dùng \(m_t\), \(v_t\) và bộ đếm bước để hiệu chỉnh bias và cập nhật tham số. Nếu chỉ khôi phục trọng số mà bỏ hai moment, trạng thái của Adam sẽ quay về mới, dù trọng số đang ở giữa một phiên huấn luyện.

**optimizer.state_dict()** còn giữ cấu hình parameter groups, ví dụ learning rate, weight decay và nhóm tham số có mức học khác nhau. Khi nạp, thứ tự và cấu trúc tham số của optimizer mới phải tương ứng với optimizer lúc lưu.

### 2.3. Scheduler, AMP, EMA và tiến độ

- **Scheduler:** cần khôi phục bộ đếm epoch/bước và trạng thái nội bộ khác. Nếu scheduler chạy theo batch, phải lưu sau đúng batch đã gọi scheduler step; nếu chạy theo epoch, phải lưu sau đúng epoch đã gọi.
- **AMP GradScaler:** scale loss để hạn chế underflow khi dùng float16; trạng thái scale và lịch overflow ảnh hưởng những bước sau.
- **EMA/SWA:** nếu dùng trọng số trung bình, chỉ lưu model gốc là chưa đủ. Cần lưu model trung bình, số bước cập nhật và trạng thái liên quan.
- **Early stopping:** cần lưu metric tốt nhất, số epoch không cải thiện và tiêu chí so sánh. Nếu không, khi resume có thể dừng quá sớm hoặc tiếp tục lâu hơn dự định.
- **Gradient accumulation:** gradient đang tích lũy không thuộc model state dictionary. Cách đơn giản là chỉ checkpoint ngay sau optimizer step, khi gradient đã được xử lý và reset; nếu phải lưu giữa các microbatch, cần lưu gradient cùng bộ đếm accumulation.

## 3. Chọn thời điểm checkpoint

Checkpoint càng thường xuyên thì mất ít công việc khi sự cố xảy ra, nhưng ghi file lớn có thể tốn thời gian và I/O. Điểm quan trọng là **checkpoint phải nằm tại một trạng thái nhất quán**.

### 3.1. Lưu sau optimizer step

Đây là ranh giới dễ quản lý:

1. Forward và tính loss.
2. Backward tạo gradient.
3. Unscale/clipping nếu có.
4. Optimizer cập nhật tham số.
5. Scheduler hoặc scaler được cập nhật theo đúng lịch đã chọn.
6. Xóa gradient cũ khi chuẩn bị batch tiếp theo.
7. Ghi checkpoint.

Ở ranh giới này, không còn một phần gradient tích lũy dang dở cần lưu. Nếu sự cố xảy ra trước lần checkpoint kế tiếp, lần resume sẽ quay về checkpoint trước và chạy lại một số batch đã hoàn tất sau mốc đó. Đó là **replay có kiểm soát**, tốt hơn việc khôi phục một nửa trạng thái không đồng bộ.

### 3.2. Lưu cuối epoch hay giữa epoch?

| Vị trí lưu | Ưu điểm | Giới hạn |
|---|---|---|
| Cuối epoch | Dễ khôi phục sampler và thống kê epoch; thường ít trạng thái phụ | Có thể mất cả epoch nếu epoch dài |
| Sau mỗi vài optimizer step | Giảm công việc phải chạy lại | Phải khôi phục đúng thứ tự mẫu, cursor và RNG giữa epoch |
| Giữa gradient accumulation | Giảm lượng công việc phải chạy lại đến mức microbatch | Phải lưu gradient, số microbatch đã tích lũy, scaler và mọi trạng thái liên quan |
| Theo thời gian thực (ví dụ mỗi 10 phút) | Giới hạn thời gian tính toán có thể mất | Cần chọn điểm an toàn gần mốc thời gian; ghi quá thường xuyên gây nghẽn I/O |

Nếu dữ liệu được xáo trộn và cần resume **giữa epoch**, lưu riêng epoch là chưa đủ. Phải lưu **permutation hiện tại và vị trí cursor** hoặc một trạng thái sampler có thể tái tạo chính xác thứ tự phần còn lại.

### 3.3. Phân biệt epoch đang chạy và epoch đã hoàn tất

Metadata epoch cần có quy ước rõ ràng. Ví dụ:

- Checkpoint giữa epoch 4 ghi epoch bằng 4, nghĩa là resume tiếp tục phần còn lại của epoch 4.
- Sau khi hoàn tất epoch 4, chạy validation, cập nhật scheduler theo epoch và lưu checkpoint, ghi epoch bằng 5, nghĩa là epoch kế tiếp cần chạy là epoch 5.

Quy ước này giúp tránh chạy lại epoch đã hoàn tất hoặc bỏ qua bước validation/scheduler ở cuối epoch. Không trộn current epoch, next epoch và chỉ số bắt đầu từ 0/1 mà không giải thích.

## 4. Lưu checkpoint an toàn và nguyên tử

Nếu chương trình ghi đè trực tiếp lên file checkpoint chính rồi bị dừng giữa lúc ghi, file có thể bị thiếu dữ liệu. Một cách phổ biến là:

1. Ghi toàn bộ checkpoint vào file tạm trong **cùng thư mục/cùng filesystem**.
2. Flush và đóng file.
3. Dùng os.replace để đổi file tạm thành file đích.

Việc thay tên nguyên tử trên cùng filesystem giúp người đọc thấy file cũ hoặc file mới hoàn chỉnh, thay vì một file đích đang ghi dở. Ví dụ:

~~~python
import os
import tempfile
import torch

def atomic_save_checkpoint(state, path):
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)

    fd, temp_path = tempfile.mkstemp(
        prefix=os.path.basename(path) + ".",
        suffix=".tmp",
        dir=directory,
    )
    try:
        with os.fdopen(fd, "wb") as file_obj:
            torch.save(state, file_obj)
            file_obj.flush()
            os.fsync(file_obj.fileno())

        # File tạm và file đích cùng filesystem.
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
~~~

Đoạn mã giả định một tiến trình ghi vào một đường dẫn tại một thời điểm. Nếu nhiều worker/rank cùng ghi, phải chọn một writer hoặc dùng tên file riêng cho từng rank. Với filesystem mạng hoặc object storage, tính nguyên tử và độ bền có thể khác; cần tuân theo cơ chế lưu trữ của môi trường đó.

### 4.1. Không chỉ lưu state, hãy lưu phiên bản và metadata

Một cấu trúc checkpoint có thể như sau:

~~~python
checkpoint = {
    "format_version": 1,
    "model_state": model.state_dict(),
    "optimizer_state": optimizer.state_dict(),
    "scheduler_state": (
        scheduler.state_dict() if scheduler is not None else None
    ),
    "scaler_state": (
        scaler.state_dict() if scaler is not None else None
    ),
    "ema_state": (
        ema_model.state_dict() if ema_model is not None else None
    ),
    "epoch": next_epoch_to_run,
    "global_step": global_step,
    "best_metric": best_metric,
    "bad_epochs": bad_epochs,
    "sampler_state": sampler.state_dict(),
    "rng_state": capture_rng_state(),
    "model_config": model_config,
    "train_config": train_config,
    "dataset_fingerprint": dataset_fingerprint,
    "code_revision": code_revision,
}
~~~

Các hàm và biến trong ví dụ được định nghĩa ở những phần sau. Giá trị metadata nên là các kiểu dữ liệu đơn giản, có thể kiểm tra và lưu ổn định; không cần nhúng toàn bộ object dataset hoặc model vào checkpoint.

Trường format version cho phép thay đổi schema trong tương lai. Khi load, kiểm tra phiên bản trước khi truy cập trường. Nếu cấu trúc checkpoint cũ khác cấu trúc hiện tại, cần viết bước chuyển đổi tường minh hoặc báo lỗi, không tự đoán.

### 4.2. Lưu checkpoint gần nhất và checkpoint tốt nhất riêng

Hai file có mục tiêu khác nhau:

- **latest.pt:** trạng thái đầy đủ mới nhất để resume.
- **best.pt:** trạng thái mô hình đạt metric validation tốt nhất để đánh giá cuối hoặc triển khai.

Không mặc nhiên resume từ best checkpoint. Nếu mô hình đang ở epoch 30 nhưng best checkpoint ở epoch 17, nạp best rồi tiếp tục sẽ quay lui trọng số và trạng thái tối ưu về epoch 17. Điều đó có thể là chủ ý fine-tuning, nhưng không còn là tiếp tục từ trạng thái mới nhất.

Nếu chỉ cần deploy, best checkpoint có thể chỉ chứa model weights cùng metadata. Nếu cần tiếp tục từ chính checkpoint tốt nhất, phải lưu đầy đủ optimizer, scheduler, RNG và dữ liệu tương ứng tại epoch đó.

## 5. Lưu và khôi phục trạng thái bộ sinh số ngẫu nhiên

Một seed ban đầu không đủ để resume chính xác. Sau hàng nghìn lần gọi ngẫu nhiên, trạng thái generator đã tiến xa khỏi seed gốc. Khi khởi động lại, gọi lại manual seed sẽ đưa generator về **đầu chuỗi**, không phải vị trí trước khi gián đoạn.

Những nguồn ngẫu nhiên thường gặp:

- Python random.
- NumPy random.
- PyTorch CPU generator.
- CUDA generator trên từng GPU.
- Generator riêng của sampler hoặc DataLoader.
- Generator/đối tượng RNG cục bộ trong augmentation, dataset hoặc thư viện bên ngoài.

Ví dụ:

~~~python
import random
import numpy as np
import torch

def capture_rng_state():
    return {
        "python": random.getstate(),
        "numpy": np.random.get_state(),
        "torch_cpu": torch.get_rng_state(),
        "torch_cuda": (
            torch.cuda.get_rng_state_all()
            if torch.cuda.is_available() else None
        ),
    }

def restore_rng_state(state):
    random.setstate(state["python"])
    np.random.set_state(state["numpy"])
    torch.set_rng_state(state["torch_cpu"])

    cuda_states = state.get("torch_cuda")
    if cuda_states is not None and torch.cuda.is_available():
        if len(cuda_states) != torch.cuda.device_count():
            raise RuntimeError(
                "Số CUDA device khác checkpoint; "
                "không thể khôi phục RNG theo cùng cấu hình."
            )
        torch.cuda.set_rng_state_all(cuda_states)
~~~

Nên gọi hàm capture RNG tại **đúng điểm checkpoint**, sau các thao tác đã hoàn thành ở bước đó. Khi resume, gọi hàm restore RNG **sau khi đã tạo model, optimizer, scheduler, scaler, sampler và DataLoader**, ngay trước khi tiếp tục lấy batch/forward. Việc khởi tạo các object có thể tiêu thụ RNG; khôi phục quá sớm sẽ khiến những lần khởi tạo đó làm lệch trạng thái vừa nạp.

Nếu dùng generator tách biệt, ví dụ generator riêng của sampler, phải lưu trạng thái của nó riêng. Hàm trên không tự lưu mọi generator do ứng dụng tạo.

## 6. Khôi phục thứ tự dữ liệu khi dừng giữa epoch

### 6.1. Vì sao chỉ lưu epoch và seed chưa đủ?

Một RandomSampler có thể tạo permutation cho toàn bộ epoch ngay khi bắt đầu iterator. Khi đã đọc 400 batch, generator có thể đã được dùng để tạo permutation từ đầu epoch; chỉ lưu seed không nói được batch nào đã được xử lý. Khi khởi động lại và tạo iterator mới, chương trình có thể:

- Xáo trộn lại toàn bộ dữ liệu và lặp nhiều mẫu.
- Bỏ sót phần dữ liệu chưa chạy.
- Thay đổi augmentation nếu RNG worker không được khôi phục.
- Tạo batch khác, làm thay đổi gradient và trạng thái optimizer về sau.

Với checkpoint cuối epoch, có thể tạo permutation mới ở epoch kế tiếp bằng sampler có seed/epoch rõ ràng. Với checkpoint giữa epoch, cần lưu **permutation hiện tại và cursor**.

### 6.2. Sampler có thể lưu và nạp state

Ví dụ dưới đây minh họa một BatchSampler có trạng thái. Nó lưu thứ tự chỉ số đã tạo, vị trí tiếp theo và generator dùng để tạo permutation của epoch kế tiếp:

~~~python
import math
import torch
from torch.utils.data import Sampler

class ResumableBatchSampler(Sampler):
    def __init__(
        self,
        dataset_size,
        batch_size,
        shuffle=True,
        drop_last=False,
        seed=1234,
    ):
        self.dataset_size = int(dataset_size)
        self.batch_size = int(batch_size)
        self.shuffle = bool(shuffle)
        self.drop_last = bool(drop_last)

        self.generator = torch.Generator()
        self.generator.manual_seed(seed)
        self.epoch = None
        self.order = None
        self.cursor = 0

    def set_epoch(self, epoch):
        self.epoch = int(epoch)
        if self.shuffle:
            self.order = torch.randperm(
                self.dataset_size, generator=self.generator
            )
        else:
            self.order = torch.arange(self.dataset_size)
        self.cursor = 0

    def __iter__(self):
        if self.order is None:
            raise RuntimeError("Gọi set_epoch(epoch) trước khi lặp.")

        while self.cursor < self.dataset_size:
            end = min(
                self.cursor + self.batch_size,
                self.dataset_size,
            )
            batch = self.order[self.cursor:end]
            self.cursor = end

            if self.drop_last and len(batch) < self.batch_size:
                break

            # Cursor được cập nhật trước khi batch được trả về.
            yield batch.tolist()

    def __len__(self):
        if self.drop_last:
            return self.dataset_size // self.batch_size
        return math.ceil(self.dataset_size / self.batch_size)

    def state_dict(self):
        return {
            "dataset_size": self.dataset_size,
            "batch_size": self.batch_size,
            "shuffle": self.shuffle,
            "drop_last": self.drop_last,
            "epoch": self.epoch,
            "order": (
                self.order.clone() if self.order is not None else None
            ),
            "cursor": self.cursor,
            "generator_state": self.generator.get_state(),
        }

    def load_state_dict(self, state):
        expected = (
            self.dataset_size,
            self.batch_size,
            self.shuffle,
            self.drop_last,
        )
        found = (
            state["dataset_size"],
            state["batch_size"],
            state["shuffle"],
            state["drop_last"],
        )
        if found != expected:
            raise ValueError("Sampler configuration mismatch.")

        order = state["order"]
        self.epoch = state["epoch"]
        self.order = order.clone() if order is not None else None
        self.cursor = int(state["cursor"])
        self.generator.set_state(state["generator_state"])

        if not 0 <= self.cursor <= self.dataset_size:
            raise ValueError("Sampler cursor nằm ngoài phạm vi dataset.")
~~~

Sampler này phù hợp để minh họa **resume giữa epoch với num_workers=0**. Trong iterator, cursor tăng trước khi trả batch; do đó checkpoint phải được ghi sau khi batch đó đã hoàn thành optimizer step. Nếu tiến trình dừng trước optimizer step nhưng sampler đã phát chỉ số, checkpoint cũ vẫn phải được dùng để batch được chạy lại cùng với trạng thái model/optimizer cũ.

### 6.3. Dùng sampler với DataLoader

~~~python
from torch.utils.data import DataLoader

# train_dataset phải có kích thước ổn định và cùng thứ tự bản ghi.
sampler = ResumableBatchSampler(
    dataset_size=len(train_dataset),
    batch_size=64,
    shuffle=True,
    drop_last=False,
    seed=2026,
)

train_loader = DataLoader(
    train_dataset,
    batch_sampler=sampler,
    num_workers=0,  # để ví dụ resume giữa epoch có cursor chính xác
)
~~~

Khi khôi phục, gọi hàm load state của sampler **trước khi tạo iterator tiếp theo**. Nếu checkpoint được lưu giữa epoch, không gọi set epoch lần nữa; thao tác đó sẽ tạo permutation mới và reset cursor.

Trong vòng lặp, chỉ gọi set epoch khi sampler chưa ở đúng epoch cần chạy. Khi checkpoint đã ghi epoch kế tiếp, sampler vẫn có thể còn state của epoch trước; ở vòng tiếp theo, điều kiện khác epoch sẽ tạo permutation mới.

**Giới hạn quan trọng:** với DataLoader nhiều worker, DataLoader có thể prefetch chỉ số trước khi batch được xử lý xong. Cursor của sampler khi đó có thể đi trước batch thực sự đã hoàn thành. Muốn resume giữa epoch chính xác phải theo dõi **batch đã được tiêu thụ/acknowledged**, trạng thái RNG của worker và hàng đợi prefetch, hoặc dùng một data pipeline có cơ chế checkpoint riêng. Cách đơn giản là checkpoint cuối epoch, hoặc thiết kế augmentation xác định theo sample ID và epoch, rồi lưu tiến độ đã tiêu thụ.

## 7. Khôi phục theo đúng thứ tự

Một trình tự khôi phục dễ kiểm soát:

1. Đọc checkpoint trên CPU và kiểm tra format version, dataset fingerprint cùng cấu hình.
2. Khởi tạo đúng kiến trúc, chuyển model sang device.
3. Tạo optimizer tham chiếu đúng các tham số của model.
4. Tạo scheduler gắn với optimizer; nếu dùng AMP/EMA, tạo scaler và model EMA tương ứng.
5. Nạp model state.
6. Nạp optimizer state.
7. Nạp scheduler, scaler, EMA và trạng thái sampler.
8. Khôi phục epoch, global step, best metric, early stopping và các biến tiến độ khác.
9. **Cuối cùng** khôi phục RNG, rồi tiếp tục tạo iterator/forward.

Với PyTorch scheduler, nên **khởi tạo scheduler trước khi gọi optimizer load state**. Sau đó nạp optimizer state rồi scheduler state đã lưu. Cách sắp xếp này tránh scheduler khởi tạo lại learning rate ghi đè learning rate đã được khôi phục.

### 7.1. Ví dụ khung khôi phục

~~~python
import torch

def restore_training_state(
    checkpoint_path,
    model,
    optimizer,
    scheduler=None,
    scaler=None,
    ema_model=None,
    sampler=None,
    expected_dataset_fingerprint=None,
):
    # Checkpoint chứa Python/NumPy RNG và metadata:
    # chỉ load weights_only=False với file đáng tin cậy.
    checkpoint = torch.load(
        checkpoint_path,
        map_location="cpu",
        weights_only=False,
    )

    if checkpoint.get("format_version") != 1:
        raise RuntimeError("Checkpoint version không được hỗ trợ.")

    if (
        expected_dataset_fingerprint is not None
        and checkpoint["dataset_fingerprint"]
            != expected_dataset_fingerprint
    ):
        raise RuntimeError("Dataset/split không khớp checkpoint.")

    model.load_state_dict(checkpoint["model_state"], strict=True)
    optimizer.load_state_dict(checkpoint["optimizer_state"])

    if scheduler is not None:
        state = checkpoint["scheduler_state"]
        if state is None:
            raise RuntimeError("Checkpoint thiếu scheduler state.")
        scheduler.load_state_dict(state)

    if scaler is not None:
        state = checkpoint["scaler_state"]
        if state is None:
            raise RuntimeError("Checkpoint thiếu AMP scaler state.")
        scaler.load_state_dict(state)

    if ema_model is not None:
        state = checkpoint["ema_state"]
        if state is None:
            raise RuntimeError("Checkpoint thiếu EMA state.")
        ema_model.load_state_dict(state, strict=True)

    if sampler is not None:
        sampler.load_state_dict(checkpoint["sampler_state"])

    # Khôi phục RNG sau khi mọi object đã được khởi tạo và nạp state.
    restore_rng_state(checkpoint["rng_state"])

    progress = {
        "epoch": checkpoint["epoch"],
        "global_step": checkpoint["global_step"],
        "best_metric": checkpoint["best_metric"],
        "bad_epochs": checkpoint["bad_epochs"],
    }
    return progress, checkpoint
~~~

Hàm trên giả định các object model, optimizer, scheduler, scaler, EMA model và sampler đã được tạo từ **đúng cấu hình** trước khi gọi. Ví dụ, hãy tạo model rồi chuyển sang device, tạo optimizer từ model parameters, tạo scheduler gắn với optimizer, rồi mới nạp checkpoint. Nếu không dùng một thành phần, truyền None và thống nhất schema checkpoint cho trường đó.

Đọc checkpoint về CPU trước khi nạp vào model trên thiết bị đích giúp tránh đưa tensor RNG CPU vào CUDA chỉ vì dùng map location là device. Optimizer state thường được chuyển theo tham số tương ứng trong quá trình load state.

Checkpoint trong ví dụ chứa trạng thái RNG của Python và NumPy, nên phần khôi phục dùng tham số **weights_only=False** ở các phiên bản PyTorch có hỗ trợ. Chỉ dùng chế độ này với file checkpoint từ nguồn đáng tin cậy: cơ chế pickle có thể thực thi mã khi giải tuần tự. Với file chỉ chứa tensor trọng số, ưu tiên chế độ tải giới hạn an toàn hơn nếu phiên bản PyTorch hỗ trợ.

## 8. Ví dụ tích hợp: lưu và resume một MLP

Ví dụ này minh họa một vòng huấn luyện phân loại đơn giản với:

- MLP có cấu hình cố định.
- AdamW và scheduler chạy **một lần sau mỗi epoch**.
- Stateful batch sampler với num_workers bằng 0 để resume giữa epoch.
- Checkpoint lưu sau optimizer step hoặc cuối epoch.
- RNG Python, NumPy, PyTorch CPU và CUDA.

Các biến train dataset, model config, train config và dataset fingerprint phải được tạo từ cùng dữ liệu và cấu hình của lần chạy ban đầu. Không đổi dataset/split giữa chừng.

### 8.1. Hàm lưu RNG và tạo checkpoint

~~~python
import random
import numpy as np
import torch
import os
import tempfile

def capture_rng_state():
    return {
        "python": random.getstate(),
        "numpy": np.random.get_state(),
        "torch_cpu": torch.get_rng_state(),
        "torch_cuda": (
            torch.cuda.get_rng_state_all()
            if torch.cuda.is_available() else None
        ),
    }

def restore_rng_state(state):
    random.setstate(state["python"])
    np.random.set_state(state["numpy"])
    torch.set_rng_state(state["torch_cpu"])
    if state["torch_cuda"] is not None:
        if not torch.cuda.is_available():
            raise RuntimeError("Checkpoint có CUDA RNG nhưng hiện không có CUDA.")
        if len(state["torch_cuda"]) != torch.cuda.device_count():
            raise RuntimeError("Số CUDA device không khớp.")
        torch.cuda.set_rng_state_all(state["torch_cuda"])

def atomic_save_checkpoint(state, path):
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(
        prefix=os.path.basename(path) + ".",
        suffix=".tmp",
        dir=folder,
    )
    try:
        with os.fdopen(fd, "wb") as f:
            torch.save(state, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

def build_checkpoint(
    model, optimizer, scheduler, sampler,
    epoch, global_step, best_metric, bad_epochs,
    model_config, train_config, dataset_fingerprint,
):
    return {
        "format_version": 1,
        "model_state": model.state_dict(),
        "optimizer_state": optimizer.state_dict(),
        "scheduler_state": scheduler.state_dict(),
        "scaler_state": None,
        "ema_state": None,
        "epoch": epoch,  # epoch cần tiếp tục khi nạp
        "global_step": global_step,
        "best_metric": best_metric,
        "bad_epochs": bad_epochs,
        "sampler_state": sampler.state_dict(),
        "rng_state": capture_rng_state(),
        "model_config": model_config,
        "train_config": train_config,
        "dataset_fingerprint": dataset_fingerprint,
    }
~~~

Trong hàm trên, epoch là **epoch tiếp theo cần chạy**, nhưng khi lưu giữa epoch thì vẫn ghi epoch hiện tại. Sau khi đã hoàn tất epoch, validation và scheduler step theo lịch, mới ghi epoch cộng một.

### 8.2. Tạo đối tượng cho lần chạy mới hoặc lần resume

~~~python
import torch
from torch import nn
from torch.utils.data import DataLoader

class MLP(nn.Module):
    def __init__(self, input_dim, width, num_classes):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, width),
            nn.ReLU(),
            nn.Linear(width, num_classes),
        )

    def forward(self, x):
        return self.net(x)

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

model_config = {
    "input_dim": 20,
    "width": 64,
    "num_classes": 3,
}
train_config = {
    "batch_size": 64,
    "learning_rate": 1e-3,
    "weight_decay": 1e-2,
    "num_epochs": 20,
    "seed": 2026,
}

model = MLP(**model_config).to(device)
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=train_config["learning_rate"],
    weight_decay=train_config["weight_decay"],
)
# Scheduler được tạo trước khi nạp optimizer state.
scheduler = torch.optim.lr_scheduler.StepLR(
    optimizer, step_size=5, gamma=0.5
)

sampler = ResumableBatchSampler(
    dataset_size=len(train_dataset),
    batch_size=train_config["batch_size"],
    shuffle=True,
    drop_last=False,
    seed=train_config["seed"],
)
train_loader = DataLoader(
    train_dataset,
    batch_sampler=sampler,
    num_workers=0,
)

start_epoch = 0
global_step = 0
best_metric = float("-inf")
bad_epochs = 0
checkpoint_path = "checkpoints/latest.pt"
~~~

Đoạn mã trên là phần khởi tạo. Khi bắt đầu **một run mới**, đặt seed và gọi sampler set epoch bằng 0 trước vòng lặp. Khi **resume**, không gọi seed lại để thay thế RNG state đã lưu; nạp checkpoint theo thứ tự ở mục 7.

Khôi phục sau khi đã tạo đủ object:

~~~python
checkpoint = torch.load(
    checkpoint_path,
    map_location="cpu",
    weights_only=False,
)

if checkpoint["model_config"] != model_config:
    raise RuntimeError("Model config không khớp.")
if checkpoint["train_config"] != train_config:
    raise RuntimeError("Training config không khớp.")

model.load_state_dict(checkpoint["model_state"], strict=True)
optimizer.load_state_dict(checkpoint["optimizer_state"])
scheduler.load_state_dict(checkpoint["scheduler_state"])
sampler.load_state_dict(checkpoint["sampler_state"])

start_epoch = checkpoint["epoch"]
global_step = checkpoint["global_step"]
best_metric = checkpoint["best_metric"]
bad_epochs = checkpoint["bad_epochs"]

# Phải đặt sau các bước khởi tạo/nạp state.
restore_rng_state(checkpoint["rng_state"])
~~~

Khối khôi phục giả định file checkpoint đã tồn tại. Trong ứng dụng thực, chỉ chạy khối này khi người vận hành chọn resume; nếu không có checkpoint, khởi tạo một run mới và không đọc file cũ một cách tự động.

### 8.3. Vòng huấn luyện và các mốc lưu

~~~python
import torch.nn.functional as F

def validate(model, val_loader, device):
    model.eval()
    total_loss = 0.0
    total_count = 0
    correct = 0
    with torch.no_grad():
        for x, y in val_loader:
            x, y = x.to(device), y.to(device)
            logits = model(x)
            loss = F.cross_entropy(logits, y, reduction="sum")
            total_loss += loss.item()
            total_count += y.numel()
            correct += (logits.argmax(dim=1) == y).sum().item()
    return {
        "loss": total_loss / max(total_count, 1),
        "accuracy": correct / max(total_count, 1),
    }

save_every_steps = 200
num_epochs = train_config["num_epochs"]

for epoch in range(start_epoch, num_epochs):
    if bad_epochs >= 5:
        break

    # Nếu sampler đã được nạp và thuộc đúng epoch, giữ cursor/permutation.
    # Nếu là epoch mới, tạo permutation mới.
    if sampler.epoch != epoch:
        sampler.set_epoch(epoch)

    model.train()
    for x, y in train_loader:
        x, y = x.to(device), y.to(device)
        optimizer.zero_grad(set_to_none=True)
        logits = model(x)
        loss = F.cross_entropy(logits, y)
        loss.backward()
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
        global_step += 1

        # Checkpoint giữa epoch: lưu epoch hiện tại và sampler cursor.
        if global_step % save_every_steps == 0:
            state = build_checkpoint(
                model, optimizer, scheduler, sampler,
                epoch, global_step, best_metric, bad_epochs,
                model_config, train_config, dataset_fingerprint,
            )
            atomic_save_checkpoint(state, checkpoint_path)

    # Cuối epoch: validation và scheduler step theo lịch epoch.
    metrics = validate(model, val_loader, device)
    scheduler.step()

    if metrics["accuracy"] > best_metric:
        best_metric = metrics["accuracy"]
        bad_epochs = 0
        best_state = {
            "model_state": model.state_dict(),
            "epoch": epoch,
            "best_metric": best_metric,
        }
        atomic_save_checkpoint(
            best_state, "checkpoints/best_model.pt"
        )
    else:
        bad_epochs += 1

    # Đã hoàn tất epoch và scheduler step; lần tiếp theo là epoch+1.
    state = build_checkpoint(
        model, optimizer, scheduler, sampler,
        epoch + 1, global_step, best_metric, bad_epochs,
        model_config, train_config, dataset_fingerprint,
    )
    atomic_save_checkpoint(state, checkpoint_path)

    if bad_epochs >= 5:
        break
~~~

Đây là **khung minh họa**; train dataset, validation loader, dataset fingerprint, ResumableBatchSampler, các hàm checkpoint và các object đã khởi tạo ở phần trước phải tồn tại. Best model là file phục vụ chọn mô hình, còn latest checkpoint là file đầy đủ để tiếp tục.

Trong ví dụ, scheduler chạy **sau validation mỗi epoch**. Vì vậy checkpoint giữa epoch ghi state scheduler chưa bước; nếu resume từ checkpoint đó, vòng lặp hoàn tất phần còn lại của epoch, validation và gọi scheduler đúng một lần. Checkpoint cuối epoch lưu state scheduler sau khi đã step và epoch kế tiếp.

Nếu scheduler chạy **mỗi optimizer step**, hãy gọi scheduler step đúng vị trí sau update theo loại scheduler và lưu checkpoint sau lần step đó. Không dùng cùng một quy tắc lưu mà quên mất scheduler được cập nhật theo batch hay theo epoch.

### 8.4. Một chi tiết về best checkpoint

Trong ví dụ, best model chỉ chứa model weights và metadata epoch/metric, không chứa optimizer/scheduler. Đây là lựa chọn phù hợp nếu chỉ dùng nó để suy luận hoặc đánh giá. Nếu muốn **resume từ best epoch**, hãy lưu checkpoint đầy đủ tại thời điểm best được ghi, bao gồm optimizer, scheduler, RNG và sampler state tương ứng.

## 9. AMP, gradient accumulation và EMA khi resume

### 9.1. Mixed precision và GradScaler

Nếu huấn luyện float16 bằng autocast và GradScaler, checkpoint phải chứa:

~~~python
scaler_state = scaler.state_dict()
~~~

Khi resume, tạo scaler với cùng chính sách, sau đó:

~~~python
scaler.load_state_dict(checkpoint["scaler_state"])
~~~

Ví dụ vòng lặp có AMP:

~~~python
optimizer.zero_grad(set_to_none=True)
with torch.autocast(
    device_type="cuda", dtype=torch.float16, enabled=True
):
    logits = model(inputs)
    loss = criterion(logits, targets)

scaler.scale(loss).backward()
scaler.step(optimizer)
scaler.update()
~~~

API khởi tạo GradScaler có thể khác nhẹ theo phiên bản PyTorch; dùng API phù hợp môi trường hiện tại. Checkpoint nên ghi rõ dtype, autocast settings và scaler configuration. Khi kiểm tra gradient norm, gọi unscale trên scaler trước khi clipping hoặc đo gradient theo đơn vị chưa scale.

Nếu scaler phát hiện overflow và bỏ qua optimizer step, bộ đếm batch và bộ đếm **optimizer update thực tế** có thể khác nhau. Nếu lịch learning rate chạy theo optimizer update thay vì batch, phải theo dõi đúng bộ đếm đó.

### 9.2. Gradient accumulation

Giả sử cần tích lũy gradient qua \(K\) microbatch trước khi cập nhật:

\[
g_{\mathrm{acc}}=\frac1K\sum_{k=1}^{K}\nabla_\theta L_k.
\]

Nếu checkpoint sau microbatch thứ \(j<K\), trạng thái cần lưu thêm:

- Gradient của mọi tham số đang tích lũy.
- Microstep hoặc số microbatch đã tích lũy.
- Vị trí sampler sau đúng microbatch đã xử lý.
- GradScaler state nếu dùng AMP.
- Các trạng thái RNG/dữ liệu tại cùng mốc.

Cách đơn giản và ít lỗi hơn là **chỉ checkpoint sau optimizer step**, khi accumulation đã hoàn tất và gradient đã được reset. Khi đó nếu sự cố xảy ra giữa accumulation, resume từ checkpoint trước và chạy lại các microbatch của chu kỳ đó.

### 9.3. Exponential moving average (EMA)

Nếu dùng EMA:

\[
\theta^{\mathrm{EMA}}_t
=\beta\theta^{\mathrm{EMA}}_{t-1}
+(1-\beta)\theta_t,\qquad 0\le\beta<1,
\]

thì model EMA có trạng thái riêng và phải được lưu. Nếu chỉ khôi phục model gốc rồi tạo EMA mới, quá trình trung bình sẽ mất lịch sử và có thể cho kết quả khác đáng kể trong giai đoạn đầu sau resume.

Lưu cả bộ đếm EMA và mọi buffer nếu implementation có sử dụng. Nếu EMA chỉ cập nhật sau optimizer step, hãy checkpoint sau khi cập nhật EMA để model, optimizer và EMA cùng biểu diễn một mốc huấn luyện.

## 10. DataLoader nhiều worker, dữ liệu streaming và huấn luyện phân tán

### 10.1. DataLoader có nhiều worker

Với nhiều worker, DataLoader có thể:

- Tạo worker process và seed riêng cho từng worker.
- Prefetch batch trước khi vòng huấn luyện tiêu thụ.
- Duy trì RNG riêng trong augmentation/dataset ở worker.
- Có dữ liệu đã lấy khỏi sampler nhưng chưa được trainer hoàn tất.

Chỉ lưu trạng thái generator của main process không khôi phục đầy đủ trạng thái worker đang chạy. Một số lựa chọn:

1. Checkpoint ở **ranh giới epoch** và tái tạo worker cho epoch tiếp theo.
2. Thiết kế augmentation xác định từ sample ID, epoch và seed gốc để mỗi mẫu có biến đổi tái tạo được.
3. Dùng sampler/data pipeline hỗ trợ stateful iteration và ghi nhận batch đã được tiêu thụ, không phải chỉ batch đã prefetch.
4. Nếu yêu cầu chính xác giữa epoch rất nghiêm ngặt, lưu trạng thái worker, cursor và hàng đợi theo khả năng framework; kiểm thử bằng một lần chạy gián đoạn thật.

Worker initialization function cùng generator giúp seed worker nhất quán lúc khởi tạo, nhưng không tự động lưu mọi trạng thái RNG nội bộ của worker giữa epoch.

### 10.2. IterableDataset và nguồn dữ liệu streaming

Với Kafka, log sự kiện, object storage hoặc một IterableDataset, dữ liệu có thể không có chỉ số ngẫu nhiên. Khi đó cần lưu:

- Offset/partition hoặc cursor nguồn dữ liệu.
- Vị trí đã xác nhận xử lý (acknowledged), tránh chỉ lưu vị trí đã đọc/prefetch.
- Trạng thái buffer, window và phép ghép chuỗi nếu dữ liệu được gom theo thời gian.
- Worker/rank sở hữu partition và tiến độ riêng.

Nếu nguồn dữ liệu tiếp tục thay đổi, cần một **snapshot/version** hoặc quy tắc tái tạo tập dữ liệu; nếu không, cùng offset có thể trỏ đến dữ liệu khác khi resume.

### 10.3. DistributedDataParallel (DDP)

Trong DDP, mỗi rank có thể có RNG và sampler state riêng. Một checkpoint phân tán cần thống nhất:

- Tất cả rank dừng tại cùng optimizer step và đồng bộ cần thiết.
- Model/optimizer state được ghi theo chiến lược phù hợp (thường rank 0 ghi trạng thái chung trong cấu hình DDP đơn giản).
- RNG và sampler state **theo từng rank** được lưu riêng hoặc gom vào checkpoint chung.
- Khi resume, khôi phục đúng world size, rank mapping và shard dữ liệu; gọi DistributedSampler set epoch theo đúng giao thức.

DistributedSampler chuẩn thường hỗ trợ đổi epoch nhưng không tự cung cấp cursor giữa epoch. Vì thế checkpoint cuối epoch dễ tái lập hơn; resume giữa epoch cần sampler có state/cursor theo rank và xử lý prefetch. Với FSDP, DeepSpeed hoặc optimizer sharded, nên dùng API distributed checkpoint tương ứng thay vì gom state thủ công vào một file duy nhất.

## 11. Tái lập kết quả: resume đầy đủ không đồng nghĩa giống bit-for-bit

Khôi phục mọi state giúp tiến trình tiếp tục gần nhất với trạng thái trước gián đoạn, nhưng không bảo đảm mọi lần chạy luôn giống từng bit. Khác biệt có thể đến từ:

- Kernel CUDA/cuDNN không xác định hoặc thứ tự phép cộng floating point khác nhau.
- Khác phiên bản PyTorch, CUDA, driver, thư viện toán học hoặc phần cứng.
- Thay số GPU, world size, thứ tự rank hoặc cách chia batch.
- DataLoader worker, prefetch, augmentation và nguồn dữ liệu bên ngoài.
- Thay đổi mã, preprocessing, tokenizer, vocabulary hoặc dataset manifest.
- Các phép toán phân tán có thứ tự reduction khác.

Để tăng tính tái lập, có thể cấu hình seed cho Python/NumPy/PyTorch, chọn deterministic algorithms nếu được hỗ trợ, ghi phiên bản môi trường và giữ cố định split/dữ liệu. Tuy nhiên, deterministic mode có thể giảm hiệu năng hoặc báo lỗi với phép toán chưa có kernel xác định. Phải xem đây là một **điều kiện của thí nghiệm**, không phải cam kết tuyệt đối xuyên mọi nền tảng.

## 12. Kiểm thử khả năng resume trước khi chạy dài

Một checkpoint có thể lưu thành công nhưng khôi phục sai thứ tự hoặc bỏ sót trạng thái. Cách kiểm tra đáng tin là tạo một bài thử nhỏ có thể chạy nhanh:

1. Cố định dữ liệu nhỏ, model, optimizer, scheduler, seed và sampler.
2. Chạy liên tục \(N\) optimizer step; ghi model state, optimizer state, learning rate, batch IDs và loss.
3. Chạy một tiến trình khác \(K\) bước, lưu checkpoint, khởi tạo object mới và resume đến \(N\) bước.
4. So sánh batch IDs từ bước \(K+1\) trở đi, số bước, learning rate, trạng thái optimizer và tham số cuối.
5. Nếu dùng augmentation, dropout hoặc sampler ngẫu nhiên, so sánh cả chuỗi ngẫu nhiên/đầu ra trong điều kiện deterministic.

Khi môi trường hỗ trợ phép toán xác định và cùng cấu hình, kết quả có thể khớp rất sát; nếu có kernel không xác định, dùng dung sai hợp lý và báo rõ giới hạn.

### 12.1. Các bất biến nên kiểm tra

| Kiểm tra | Điều mong đợi |
|---|---|
| Model state loading | Không thiếu/thừa key ngoài chủ đích |
| Optimizer parameter groups | Số nhóm, thứ tự tham số và hyperparameter khớp |
| Scheduler | Learning rate sau resume giống lịch tại mốc đã lưu |
| Sampler | Batch ID tiếp theo đúng phần chưa xử lý |
| RNG | Mask dropout/augmentation có thể tái tạo trong môi trường deterministic |
| AMP scaler | Scale và trạng thái overflow được tiếp tục |
| Tiến độ | Epoch/global step/microstep không bị cộng thiếu hoặc hai lần |
| Validation | Cùng checkpoint và cùng validation data cho metric tương ứng |
| File | Checkpoint hoàn chỉnh, metadata/schema đúng, có thể đọc lại |

Một bài kiểm thử quan trọng là **interrupt-and-resume test**: cố ý dừng ở giữa epoch, khởi tạo tiến trình mới và xác minh phần batch còn lại không bị lặp/bỏ. Chỉ thử lưu rồi nạp trọng số một lần chưa kiểm chứng được khả năng resume thực tế.

## 13. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu model weights nhưng gọi là resume đầy đủ | Adam/momentum mất lịch sử, bước cập nhật thay đổi | Lưu optimizer state và các state liên quan |
| Khởi tạo scheduler mới rồi không nạp state | Learning rate quay về lịch mới | Nạp scheduler state và giữ đúng thứ tự khởi tạo |
| Gọi manual seed lại sau khi nạp RNG | RNG quay về đầu chuỗi, dropout/augmentation thay đổi | Khôi phục RNG cuối cùng trước khi tiếp tục |
| Chỉ lưu epoch, không lưu sampler cursor/permutation | Batch bị lặp hoặc bỏ khi resume giữa epoch | Lưu sampler state hoặc chỉ checkpoint ở cuối epoch |
| Lưu checkpoint khi gradient đang tích lũy nhưng không lưu gradient | Mất phần gradient chưa update | Chỉ lưu sau optimizer step hoặc lưu toàn bộ gradient và microstep |
| Không lưu GradScaler | Scale/overflow history khác sau resume | Lưu và nạp scaler state |
| Không lưu EMA/SWA | Trọng số trung bình bắt đầu lại | Lưu state model trung bình và bộ đếm |
| Resume từ best checkpoint thay vì latest checkpoint | Quay lui trạng thái huấn luyện | Tách rõ checkpoint phục vụ deploy và checkpoint phục vụ resume |
| Lưu trực tiếp đè file đang dùng | Sự cố khi ghi có thể làm hỏng checkpoint | Ghi file tạm rồi thay thế nguyên tử |
| Nhiều worker nhưng chỉ lưu main RNG | Worker/prefetch tiếp tục khác | Dùng checkpoint cuối epoch hoặc stateful data pipeline |
| Dataset/split thay đổi nhưng vẫn nạp checkpoint | Trọng số được tiếp tục trên dữ liệu khác ngoài ý muốn | So dataset fingerprint, split và preprocessing |
| Thay cấu trúc model nhưng nạp optimizer state cũ | Parameter group không còn tương ứng | Dùng warm start có chủ đích hoặc viết migration rõ ràng |
| Không ghi phiên bản môi trường | Khó giải thích khác biệt sau chuyển máy | Ghi code revision, PyTorch/CUDA và cấu hình |
| Nhiều rank cùng ghi một file | Ghi đè/race condition | Chỉ định writer, đồng bộ hoặc lưu shard riêng |

## 14. Bài tập tự kiểm tra

Hãy giải thích **state nào cần lưu**, **resume sẽ tiếp tục ở đâu** và **phép kiểm tra nào xác nhận khôi phục đúng**:

1. Một mạng dùng AdamW đã chạy 30.000 bước. Người vận hành chỉ lưu model weights rồi tạo AdamW mới với cùng learning rate. Vì sao đây là warm start chứ chưa phải resume đầy đủ?
2. Checkpoint được lưu sau batch thứ 200 của epoch 3. Metadata ghi epoch bằng 4, nhưng sampler cursor vẫn ở giữa epoch 3. Có gì mâu thuẫn và nên định nghĩa lại metadata thế nào?
3. Mô hình dùng cosine learning-rate scheduler theo từng optimizer step. Những state nào phải lưu để learning rate sau resume không quay lại đầu lịch?
4. Một lần huấn luyện dùng dropout, random crop và DataLoader có 8 workers. Vì sao lưu mỗi PyTorch CPU RNG của main process chưa đủ để tái tạo chính xác batch tiếp theo?
5. Chương trình bị dừng sau 2 trong 4 microbatch của gradient accumulation. Nếu muốn resume ngay tại đó, cần lưu những gì? Phương án đơn giản hơn là gì?
6. Checkpoint best được tạo ở epoch 12, còn checkpoint latest ở epoch 20. Nếu mục tiêu là tiếp tục phiên huấn luyện từ nơi vừa dừng, nên nạp file nào?
7. Sau resume, loss ban đầu giống nhưng sau vài bước khác nhau. Hãy liệt kê ít nhất bốn nguồn sai lệch cần kiểm tra.
8. Một DataLoader dùng prefetch nhiều batch. Sampler cursor đã tăng đến batch 105 nhưng trainer mới hoàn tất batch 100. Nếu lưu cursor 105 cùng model state sau batch 100, điều gì có thể xảy ra?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. AdamW còn các moment bậc một/bậc hai và bộ đếm bước. Tạo optimizer mới xóa các state đó; cần lưu và nạp optimizer state cùng scheduler, RNG, dữ liệu và tiến độ.
2. Nếu epoch được định nghĩa là **epoch tiếp theo cần chạy**, sau batch 200 của epoch 3 thì phải ghi epoch bằng 3, cùng sampler state/cursor. Chỉ ghi epoch bằng 4 sau khi epoch 3, validation và scheduler step theo lịch đã hoàn tất.
3. Lưu scheduler state, optimizer state, global optimizer step, lịch cấu hình và vị trí batch/accumulation. Khôi phục scheduler sau khi đã tạo scheduler và nạp optimizer theo thứ tự thích hợp.
4. Main RNG không chứa trạng thái RNG riêng của từng worker, augmentation trong worker hoặc batch đã prefetch nhưng chưa được tiêu thụ. Cần stateful loader/worker hoặc checkpoint ở ranh giới epoch và augmentation xác định.
5. Cần lưu gradient của từng tham số, microstep, scaler state nếu AMP, sampler cursor, RNG và mọi trạng thái dữ liệu. Cách đơn giản hơn là chỉ checkpoint sau optimizer step, rồi nếu sự cố thì chạy lại các microbatch từ checkpoint trước.
6. **Checkpoint latest**, vì mục tiêu là tiếp tục từ epoch 20. Checkpoint best phục vụ đánh giá/triển khai hoặc một lần fine-tuning mới từ epoch 12.
7. Kiểm tra sampler order/cursor, Python/NumPy/CPU/CUDA RNG, worker RNG/prefetch, scheduler step, optimizer state, GradScaler, dataset/preprocessing version, số GPU/rank và kernel không xác định.
8. Các batch 101–105 có thể đã được sampler phát nhưng chưa được trainer cập nhật. Nếu cursor 105 được nạp, những batch này bị bỏ qua dù model state chưa học chúng. Cần lưu vị trí **đã tiêu thụ** hoặc tránh resume giữa epoch với prefetch không có state.

</details>

**Ghi nhớ:** Một lần resume đáng tin cậy phải khôi phục **đồng thời mô hình, optimizer, scheduler, RNG, tiến độ và nguồn dữ liệu** tại cùng một mốc nhất quán. Lưu sau optimizer step, ghi checkpoint nguyên tử, xác định rõ quy ước epoch/cursor và thử interrupt-and-resume trước khi chạy dài. Checkpoint latest dùng để tiếp tục huấn luyện; checkpoint best dùng để đánh giá hoặc triển khai theo mục tiêu đã chọn.
