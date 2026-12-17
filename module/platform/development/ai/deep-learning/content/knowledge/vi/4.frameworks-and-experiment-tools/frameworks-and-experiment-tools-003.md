# Tổ chức dự án học sâu với mã nguồn, cấu hình và dữ liệu tách biệt

> **Chương:** Công cụ thực hành  
> **Mô-đun:** AI_DEEP_LEARNING

Trong một dự án học sâu, kết quả thực nghiệm phụ thuộc không chỉ vào kiến trúc mạng nơ-ron mà còn vào dữ liệu, cách tiền xử lý, bộ tham số huấn luyện, phiên bản thư viện và quy trình đánh giá. Nếu tất cả được viết trong một notebook hoặc một tệp `train.py` với đường dẫn và siêu tham số cố định, nhóm rất khó biết *mô hình nào đã dùng bộ dữ liệu nào, vì sao một lần chạy tốt hơn, và có thể tái tạo kết quả hay không*.

Vì vậy, một nguyên tắc nền tảng của **AI_DEEP_LEARNING** là **tách mã nguồn, cấu hình, dữ liệu và kết quả thực nghiệm thành các thành phần có trách nhiệm rõ ràng**. Cấu trúc này phục vụ cả quá trình thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời giúp so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu một cách công bằng.

Bài học trình bày cách tổ chức một dự án PyTorch nhỏ rồi mở rộng thành quy trình có thể theo dõi và tái lập. Các tên thư mục, mô hình và tham số dưới đây là **ví dụ minh họa**, cần điều chỉnh theo dữ liệu và hệ thống thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vai trò của **source code**, **configuration**, **dataset**, **artifact** và **metadata**.
2. Thiết kế cấu trúc dự án có thể chạy trên nhiều máy mà không phụ thuộc vào đường dẫn cá nhân.
3. Đưa các siêu tham số, cách chia dữ liệu và lựa chọn mô hình ra khỏi mã huấn luyện.
4. Ghi lại đủ thông tin để tái tạo, so sánh và kiểm toán các lần chạy thực nghiệm.
5. Xây dựng quy tắc ngăn rò rỉ dữ liệu, ghi đè checkpoint, lưu bí mật vào Git và nhầm lẫn giữa validation với test.

## 1. Vì sao phải tách các thành phần?

Hãy tưởng tượng nhóm thử nghiệm hai mô hình phân loại ảnh sản phẩm:

- **Thử nghiệm A:** CNN nhỏ, ảnh 128 × 128, learning rate 0,001.
- **Thử nghiệm B:** CNN lớn hơn, ảnh 224 × 224, learning rate 0,0001.

Nếu đồng thời thay đổi cấu trúc dữ liệu, cách gán nhãn và cách chia train/test, điểm số của hai lần chạy sẽ không còn là phép so sánh riêng về kiến trúc hay bộ tối ưu. Khi kết quả kém đi, nhóm cũng không xác định được nguyên nhân.

Một dự án có tổ chức phải trả lời được bốn câu hỏi:

| Thành phần | Chứa gì? | Cần trả lời |
| --- | --- | --- |
| **Mã nguồn (code)** | Định nghĩa model, dataset, hàm mất mát, vòng train, metric, CLI | Thuật toán nào đã chạy? |
| **Cấu hình (config)** | Kiến trúc được chọn, seed, batch size, learning rate, đường dẫn, số epoch | Thuật toán được chạy với tham số nào? |
| **Dữ liệu (data)** | Dữ liệu gốc, bản đã xử lý, nhãn, split, phiên bản dataset | Mô hình đã học và được đánh giá trên những mẫu nào? |
| **Kết quả (artifacts)** | Checkpoint, log, biểu đồ, dự đoán, báo cáo metric | Lần chạy tạo ra bằng chứng gì? |
| **Metadata** | Mã commit, phiên bản dataset, config hiệu lực, môi trường, thời điểm, run ID | Có thể truy nguyên và tái lập lần chạy không? |

**Tách biệt** không nhất thiết có nghĩa mỗi loại phải nằm trên một ổ đĩa khác nhau. Điều cốt lõi là mỗi loại có vòng đời và quy tắc quản lý riêng: Git theo dõi mã nguồn và cấu hình; dữ liệu lớn có cơ chế phiên bản/phân quyền phù hợp; artifact được đặt tên theo lần chạy; metadata liên kết mọi thành phần.

```mermaid
flowchart TD
    S[Mã nguồn có phiên bản] --> R[Chạy thực nghiệm]
    C[Cấu hình đã chốt] --> R
    D[Dataset và split có phiên bản] --> R
    E[Môi trường và seed] --> R
    R --> A[Checkpoint và metric]
    R --> L[Log và báo cáo lỗi]
    R --> M[Metadata lần chạy]
    M --> A
    M --> L
```

## 2. Cấu trúc thư mục đề xuất

Với một dự án PyTorch nhỏ, có thể bắt đầu như sau:

```text
deep-learning-project/
├── README.md                  # Cách chuẩn bị dữ liệu và chạy thí nghiệm
├── pyproject.toml             # Package, dependency và công cụ phát triển
├── .gitignore                 # Loại dữ liệu lớn, bí mật và artifact khỏi Git
├── configs/
│   ├── image_baseline.yaml
│   ├── image_large.yaml
│   └── audio_baseline.yaml
├── src/
│   └── ai_dl/
│       ├── __init__.py
│       ├── config.py         # Đọc và kiểm tra cấu hình
│       ├── data.py           # Dataset, biến đổi, DataLoader
│       ├── models.py         # Định nghĩa/khởi tạo mạng nơ-ron
│       ├── train.py          # Entrypoint điều phối huấn luyện
│       ├── engine.py         # Vòng train và validation
│       ├── tracking.py       # Lưu metadata, log, checkpoint theo run
│       ├── evaluate.py       # Đánh giá trên split được chỉ định
│       └── metrics.py        # Hàm đo lường
├── data/
│   ├── raw/                  # Bản gốc, thường không đưa lên Git
│   ├── processed/            # Bản chuẩn hóa hoặc đặc trưng đã xử lý
│   └── splits/               # Danh sách ID train/val/test có phiên bản
├── tests/                    # Kiểm tra hợp đồng dữ liệu và phép biến đổi
├── notebooks/                # Khám phá, trực quan hóa và phân tích lỗi
└── runs/                     # Output từng lần chạy, không đưa checkpoint lớn lên Git
```

Đây là **sơ đồ thiết kế**, không phải yêu cầu phải tạo đủ mọi tệp ngay từ đầu. Một dự án rất nhỏ có thể ít thư mục hơn; dự án lớn có thể tách thêm `transforms.py`, `losses.py`, `callbacks.py`, `pipelines/` hoặc cấu hình triển khai.

Những nguyên tắc quan trọng:

1. Mã trong `src/` chứa logic có thể gọi lại; notebook dùng để khám phá và giải thích kết quả, không nên là nơi duy nhất tồn tại logic huấn luyện.
2. `configs/` lưu thông số và lựa chọn của từng thí nghiệm; thay cấu hình không đòi sửa mã thuật toán.
3. `data/raw/` được xem là nguồn bất biến khi có thể. Tiền xử lý sinh phiên bản mới trong `data/processed/`, kèm thông tin truy nguyên.
4. `data/splits/` ghi **ID mẫu** hoặc điều kiện chia tập; không tạo lại tập chia ngẫu nhiên mỗi lần đánh giá.
5. `runs/` chứa output riêng theo run ID; không dùng tên chung như `best.pt` ở thư mục gốc vì dễ ghi đè.
6. Mọi đường dẫn trong cấu hình phải được hiểu theo một quy ước nhất quán, ví dụ tương đối với **project root** hoặc trỏ tới dataset snapshot định danh rõ ràng.

### 2.1. Thư mục nào nên được Git theo dõi?

| Nên quản lý bằng Git | Thường không commit trực tiếp |
| --- | --- |
| `src/`, `configs/`, `tests/`, README, lockfile | Ảnh, âm thanh, video gốc lớn; dữ liệu nhạy cảm |
| Kịch bản tạo tập chia, schema dữ liệu, mô tả nguồn dữ liệu | Tensor cache, thư mục tải về, file tạm |
| Manifest có kích thước hợp lý và **không chứa thông tin nhạy cảm** | Checkpoint lớn, log thô, artifact phát sinh sau train |
| Các tệp mô tả cách tái tạo pipeline | Token, mật khẩu, khóa API, thông tin đăng nhập |

Ví dụ quy tắc `.gitignore` được mô tả trong tài liệu dự án:

```gitignore
data/raw/
data/processed/
runs/
checkpoints/
*.pyc
__pycache__/
.env
```

**Cảnh báo:** `.gitignore` chỉ ngăn Git thêm tệp chưa được theo dõi theo cách thông thường; nó không xóa dữ liệu đã commit trước đó và không phải biện pháp bảo mật đầy đủ. Với dữ liệu lớn, cân nhắc object storage hoặc công cụ theo dõi phiên bản dữ liệu như DVC, kết hợp kiểm soát quyền truy cập và vòng đời dữ liệu.

## 3. Cấu hình là đầu vào của thí nghiệm

### 3.1. Đưa siêu tham số ra khỏi mã nguồn

Tránh hard-code nhiều lựa chọn trong `train.py`:

```python
# Khó so sánh giữa các lần chạy:
learning_rate = 0.001
batch_size = 32
data_path = "C:/Users/example/Desktop/dataset-v1"
```

Thay vào đó, định nghĩa một cấu hình duy nhất cho từng lần chạy. Ví dụ `configs/image_baseline.yaml`:

```yaml
experiment:
  name: defect_cnn_baseline
  seed: 42
data:
  root: data/processed/defect-v1
  train_split: train
  val_split: val
  test_split: test
  image_size: 128
  num_classes: 2
model:
  name: small_cnn
  width: 32
training:
  epochs: 12
  batch_size: 32
  learning_rate: 0.001
  weight_decay: 0.0001
  num_workers: 0
output:
  root: runs
```

Ví dụ này dùng dữ liệu ảnh phân loại hai lớp. Các trường `data.root` và `output.root` đều là **đường dẫn tương đối với project root**. Cấu hình không nên chứa mật khẩu hoặc token; nên nhận bí mật từ cơ chế quản lý secrets hoặc biến môi trường phù hợp.

Một cấu hình cho mô hình khác có thể chỉ đổi `model.name`, `model.width`, `training.learning_rate` và `data.image_size`. Nếu có cấu hình nền và cơ chế override, cần công bố **thứ tự ưu tiên** và lưu lại **cấu hình hiệu lực sau khi gộp**, vì tệp YAML ban đầu có thể không phản ánh toàn bộ giá trị đã chạy.

### 3.2. Đọc cấu hình theo đường dẫn xác định

Ví dụ dưới đây minh họa phần mã trong `src/ai_dl/config.py`. Project root được truyền rõ ràng, tránh phụ thuộc vào thư mục hiện hành ngẫu nhiên của notebook hoặc IDE.

```python
from pathlib import Path
import yaml


def load_config(project_root: Path, config_file: str):
    root = project_root.resolve()
    path = (root / config_file).resolve()

    with path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    if not isinstance(cfg, dict):
        raise ValueError("Cấu hình phải là một YAML mapping")

    required = ("experiment", "data", "model", "training", "output")
    missing = [key for key in required if key not in cfg]
    if missing:
        raise ValueError(f"Thiếu nhóm cấu hình: {missing}")

    if cfg["training"]["batch_size"] <= 0:
        raise ValueError("training.batch_size phải > 0")
    if cfg["training"]["epochs"] <= 0:
        raise ValueError("training.epochs phải > 0")

    data_root = (root / cfg["data"]["root"]).resolve()
    output_root = (root / cfg["output"]["root"]).resolve()
    return cfg, data_root, output_root
```

Đây là **kiểm tra cấu hình tối thiểu**, chưa thay thế schema validation đầy đủ. Trong dự án thực tế, cần kiểm tra kiểu dữ liệu, khoảng giá trị, tên model/dataset hợp lệ, khả năng đọc dữ liệu, tính tương thích giữa `num_classes` và nhãn, cũng như chính sách đường dẫn được phép truy cập. Có thể dùng `dataclasses` kết hợp tự kiểm tra, Pydantic, hoặc framework cấu hình thích hợp.

Giữ một quy ước cụ thể: **giá trị trong YAML là dữ liệu đầu vào; mã nguồn chịu trách nhiệm giải thích và xác thực chúng**. Không dùng `eval()` hoặc thực thi biểu thức tùy ý đến từ cấu hình.

### 3.3. Một entrypoint ổn định cho nhiều cấu hình

Mỗi thí nghiệm nên được gọi qua cùng một giao diện dòng lệnh, ví dụ:

```bash
python -m ai_dl.train --project-root . --config configs/image_baseline.yaml
python -m ai_dl.train --project-root . --config configs/image_large.yaml
```

Các lệnh giả định package `ai_dl` đã được cài vào môi trường (chẳng hạn cài chế độ editable từ `pyproject.toml`). `train.py` đọc tham số, tải cấu hình, gọi các hàm chung từ `data.py` và `models.py`, rồi lưu output theo run ID. Giao diện rõ giúp chạy lại, viết script so sánh và chuyển giữa máy cá nhân, máy chủ hoặc CI.

Nếu dùng Hydra, OmegaConf hoặc một công cụ quản lý config khác, hãy kiểm tra cách nó thay đổi working directory và cách resolve path. **Không gắn logic dữ liệu với vị trí ngẫu nhiên của process**.

## 4. Tách dữ liệu gốc, dữ liệu xử lý và tập chia

### 4.1. Data pipeline cần có nguồn gốc truy nguyên được

Một pipeline điển hình:

```mermaid
flowchart LR
    A[Raw dataset v1] --> B[Tiền xử lý có phiên bản]
    B --> C[Processed dataset v1]
    C --> D[Manifest và split cố định]
    D --> E[Dataset / DataLoader]
    E --> F[Huấn luyện và đánh giá]
```

**Dữ liệu gốc** nên giữ nguyên để kiểm tra lại quy trình. **Dữ liệu đã xử lý** có thể gồm ảnh resize, audio spectrogram, token hóa văn bản, cửa sổ chuỗi thời gian, hay cấu trúc đồ thị chuẩn hóa. Cần ghi rõ code/config tiền xử lý tạo ra chúng.

Không phải tất cả biến đổi đều cần xuất thành file mới. Một số biến đổi có thể thực hiện **on-the-fly** trong `Dataset`. Khi đó cần lưu lại định nghĩa biến đổi và seed nếu có ngẫu nhiên; tránh để tập validation/test bị ảnh hưởng bởi augmentation dành riêng cho train.

### 4.2. Định danh mẫu và tách tập

Một manifest cho ảnh có thể có các trường:

| sample_id | relative_path | label | group_id | split |
| --- | --- | ---: | --- | --- |
| S001 | images/001.png | 0 | product_A | train |
| S002 | images/002.png | 0 | product_A | train |
| S003 | images/003.png | 1 | product_B | val |
| S004 | images/004.png | 0 | product_C | test |

Đây là dữ liệu minh họa, không phải một dataset hoàn chỉnh để ước lượng hiệu năng. `relative_path` được resolve từ **dataset root**, `sample_id` là định danh ổn định, còn `group_id` giúp ngăn các ảnh cùng sản phẩm bị chia qua nhiều tập.

Để chống rò rỉ:

- **Ảnh/video:** chia theo sản phẩm, bệnh nhân, camera, video gốc hoặc địa điểm khi các mẫu trong cùng nhóm có tương quan mạnh.
- **Âm thanh:** cân nhắc chia theo người nói, phiên ghi âm, thiết bị hoặc môi trường.
- **Văn bản:** kiểm tra câu/tài liệu trùng lặp hoặc gần trùng, cùng nguồn hay cùng chuỗi hội thoại.
- **Chuỗi thời gian:** khi dự báo tương lai, ưu tiên chia theo thời gian, có khoảng cách phù hợp nếu cửa sổ giao nhau; không dùng thông tin tương lai để chuẩn hóa mẫu quá khứ.
- **Đồ thị:** chọn split theo bài toán (node/edge/graph, transductive hoặc inductive), tránh để liên kết hoặc đặc trưng không có ở thời điểm suy luận tiết lộ mục tiêu.

Một khi tập test đã được xác định, **không tối ưu siêu tham số hoặc chọn epoch dựa trên test**. Dùng validation cho lựa chọn mô hình; test cuối dùng để báo cáo khả năng tổng quát hóa trên tập độc lập theo giao thức đã chốt.

### 4.3. Kiểm tra hợp đồng dữ liệu trước khi train

Mã trong `src/ai_dl/data.py` nên phát hiện vấn đề sớm:

```python
def validate_manifest(rows):
    ids = [row["sample_id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Trùng sample_id")

    valid_splits = {"train", "val", "test"}
    if any(row["split"] not in valid_splits for row in rows):
        raise ValueError("Có split không hợp lệ")

    # Với bài toán yêu cầu group-disjoint:
    groups = {}
    for row in rows:
        group = row["group_id"]
        groups.setdefault(group, set()).add(row["split"])
    leaked = [group for group, splits in groups.items() if len(splits) > 1]
    if leaked:
        raise ValueError(f"Group nằm ở nhiều split: {leaked[:5]}")
```

Đây là ví dụ kiểm tra cho **bài toán cần tách nhóm**; ở một số bài toán chuỗi thời gian hoặc đồ thị, định nghĩa độc lập và rò rỉ phức tạp hơn nên cần quy tắc riêng. Ngoài ra, phải kiểm tra tệp thực sự tồn tại, nhãn đúng tập giá trị, kích thước/kiểu dữ liệu hợp lệ, tỷ lệ lớp và tính nhất quán của ánh xạ nhãn.

**Không nên chỉ tin rằng `train_test_split(random_state=42)` là đủ:** seed cố định giúp lặp lại phép chia, nhưng không tự ngăn trùng lặp, rò rỉ nhóm hoặc rò rỉ thời gian.

## 5. Mã nguồn nên chia theo trách nhiệm

### 5.1. Dataset, model, vòng train và đánh giá có giao diện riêng

Một phân chia dễ bảo trì:

| Module | Trách nhiệm | Không nên chứa |
| --- | --- | --- |
| `data.py` | Đọc manifest, tạo dataset, transform, DataLoader | Mã cập nhật optimizer, lựa chọn checkpoint |
| `models.py` | Xây kiến trúc từ cấu hình, khởi tạo model | Đường dẫn tuyệt đối đến dữ liệu, logic báo cáo |
| `train.py` | Đọc cấu hình, kết nối các thành phần và điều phối thí nghiệm | Toàn bộ code đọc ảnh hoặc gán nhãn thủ công |
| `engine.py` | Vòng train/validation, loss, optimizer step và chế độ autograd | Logic phân tích, thay đổi bộ dữ liệu gốc |
| `tracking.py` | Ghi run ID, metadata, checkpoint và lịch sử metric | Tùy tiện chọn checkpoint dựa trên test |
| `metrics.py` | Tính metric dựa trên dự đoán và nhãn | Quyết định ghi đè model |
| `evaluate.py` | Nạp checkpoint và đánh giá trên split được chỉ định | Huấn luyện hoặc thay đổi test để tăng điểm |
| `config.py` | Parse, validate và resolve cấu hình | Thực hiện train hoặc sửa dữ liệu gốc |

Ví dụ khởi tạo mạng nhỏ từ cấu hình:

```python
# src/ai_dl/models.py
import torch.nn as nn


class SmallCNN(nn.Module):
    def __init__(self, width: int, num_classes: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(3, width, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.AdaptiveAvgPool2d((1, 1)),
            nn.Flatten(),
            nn.Linear(width, num_classes),
        )

    def forward(self, x):
        return self.net(x)


def build_model(cfg):
    if cfg["model"]["name"] == "small_cnn":
        return SmallCNN(
            width=cfg["model"]["width"],
            num_classes=cfg["data"]["num_classes"],
        )
    raise ValueError(f"Model chưa hỗ trợ: {cfg['model']['name']}")
```

Định nghĩa model không biết dữ liệu nằm ở ổ đĩa nào và cũng không tự đọc YAML. Việc đó giúp dùng cùng kiến trúc cho nhiều nguồn dữ liệu hoặc thay `SmallCNN` bằng kiến trúc khác mà không viết lại toàn bộ pipeline.

### 5.2. Entrypoint chỉ điều phối

Đây là **trích đoạn luồng xử lý**, các hàm `make_loaders`, `run_train_epoch`, `run_validation` và `save_run` là điểm nối được triển khai trong các module tương ứng:

```python
# src/ai_dl/train.py - minh họa kiến trúc
import argparse
from pathlib import Path
import torch

from ai_dl.config import load_config
from ai_dl.data import make_loaders
from ai_dl.models import build_model
from ai_dl.engine import run_train_epoch, run_validation
from ai_dl.tracking import save_run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--config", required=True)
    args = parser.parse_args()

    cfg, data_root, output_root = load_config(
        Path(args.project_root), args.config
    )
    torch.manual_seed(cfg["experiment"]["seed"])

    train_loader, val_loader = make_loaders(cfg, data_root)
    model = build_model(cfg)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=cfg["training"]["learning_rate"],
        weight_decay=cfg["training"]["weight_decay"],
    )

    history = []
    for epoch in range(cfg["training"]["epochs"]):
        train_stats = run_train_epoch(model, train_loader, optimizer)
        val_stats = run_validation(model, val_loader)
        history.append({"epoch": epoch + 1, **train_stats, **val_stats})

    save_run(cfg, model, history, output_root)


if __name__ == "__main__":
    main()
```

Trích đoạn này mô tả cách tổ chức code, **chưa phải bộ train pipeline đầy đủ có thể chạy độc lập**, vì các hàm xử lý dữ liệu, loss, thiết bị, checkpoint và tracking cần được triển khai. Trong ứng dụng thực tế, còn cần chế độ `model.train()` / `model.eval()`, `torch.no_grad()` hoặc `torch.inference_mode()` khi đánh giá, xử lý thiết bị CPU/GPU, metric chính xác theo số mẫu và checkpoint tốt nhất trên validation.

Không đưa `test_loader` vào vòng chọn epoch. Sau khi chốt mô hình, `evaluate.py` mới nạp checkpoint được chọn và chạy test theo giao thức đánh giá.

### 5.3. Tách riêng augmentation train và transform đánh giá

Trong bài toán ảnh:

```python
from torchvision import transforms

train_transform = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.ToTensor(),
])

eval_transform = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.ToTensor(),
])
```

`RandomHorizontalFlip` chỉ hợp lệ khi lật ảnh **không đổi nhãn** (ví dụ một số dạng lỗi bề mặt). Với ảnh y tế, chữ viết hoặc các lớp phụ thuộc hướng, thao tác này có thể không phù hợp. Bộ tiền xử lý khi suy luận thực tế cũng phải nhất quán với quy trình đánh giá.

## 6. Mỗi lần chạy phải có danh tính và bằng chứng

### 6.1. Run ID và thư mục kết quả độc lập

Một cách tổ chức artifact:

```text
runs/
└── defect_cnn_baseline/
    └── 2026-12-15T110000Z_a1b2c3/
        ├── resolved_config.yaml
        ├── run_metadata.json
        ├── metrics.json
        ├── history.csv
        ├── best_model.pt
        └── error_analysis.csv
```

Run ID ở đây chỉ là ví dụ định dạng, không phải kết quả của một lần chạy thật. Có thể ghép timestamp UTC với mã ngẫu nhiên hoặc mã nhận dạng duy nhất để giảm trùng; khi tạo output, dùng chế độ **không ghi đè thư mục đã tồn tại**. Khi chạy song song, cần thêm cơ chế bảo đảm duy nhất và ghi artifact an toàn.

Checkpoint `best_model.pt` phải nằm **bên trong** thư mục run riêng, kèm thông tin checkpoint được chọn từ epoch nào và theo metric validation nào. Để nạp lại mô hình, phải biết kiến trúc, kích thước đầu vào, ánh xạ nhãn và phiên bản tiền xử lý tương ứng.

### 6.2. Metadata cần lưu

Một lần chạy nên có tối thiểu:

| Nhóm | Trường thông tin gợi ý |
| --- | --- |
| Định danh | `run_id`, `experiment_name`, thời điểm bắt đầu/kết thúc, trạng thái |
| Mã nguồn | Git commit, trạng thái thay đổi chưa commit, phiên bản pipeline |
| Cấu hình | Bản config hiệu lực, tham số override, seed, tên kiến trúc |
| Dữ liệu | Dataset ID/version, danh sách split hoặc checksum manifest, quy tắc preprocessing |
| Môi trường | Phiên bản Python, PyTorch, CUDA/driver nếu dùng, GPU/CPU, dependency lockfile |
| Đánh giá | Metric, ngưỡng phân lớp, số mẫu mỗi split, định nghĩa nhóm, phương pháp tính |
| Artifact | Đường dẫn checkpoint, lịch sử loss/metric, báo cáo lỗi, checksum nếu cần |

Ví dụ metadata rút gọn:

```json
{
  "run_id": "2026-12-15T110000Z_a1b2c3",
  "experiment_name": "defect_cnn_baseline",
  "git_commit": "example-commit-id",
  "dataset_version": "defect-v1",
  "split_manifest": "splits/defect-v1.csv",
  "seed": 42,
  "selection_metric": "val_recall",
  "selected_epoch": 8,
  "notes": "Ví dụ cấu trúc; không phải kết quả thực nghiệm"
}
```

Đừng đưa token, thông tin đăng nhập hoặc dữ liệu cá nhân không cần thiết vào log/metadata. Với bộ dữ liệu nhạy cảm, ngay cả danh sách ID mẫu hoặc đường dẫn cũng có thể cần phân quyền, mã hóa hoặc hạn chế ghi.

### 6.3. Metric và điều kiện so sánh

Khi so sánh hai kiến trúc, phải cố định hoặc ghi rõ những yếu tố ảnh hưởng kết luận:

1. Dataset version, split và quy tắc loại trừ trùng lặp.
2. Tiền xử lý, augmentation và kích thước đầu vào.
3. Ngân sách huấn luyện: số epoch/step, batch size, lịch learning rate, thiết bị.
4. Seed; khi kết quả nhạy với ngẫu nhiên, chạy nhiều seed và báo cáo độ biến thiên.
5. Cách chọn checkpoint và ngưỡng phân loại trên validation.
6. Metric đánh giá (ví dụ accuracy, F1, AUROC, PR-AUC, WER, MAE) và kích thước từng tập.
7. Độ trễ, bộ nhớ và throughput đo trên phần cứng/điều kiện nhất quán nếu chi phí là mục tiêu.

Sự khác biệt điểm số chỉ nên được quy cho **biến đang khảo sát** khi các yếu tố khác được kiểm soát đủ tốt. Nếu đổi đồng thời dữ liệu, optimizer và kiến trúc, hãy mô tả đó là **so sánh hai cấu hình hệ thống**, không phải kiểm định riêng hiệu quả của một thành phần.

## 7. Tái lập thí nghiệm: seed chỉ là bước đầu

Ví dụ cố định các nguồn ngẫu nhiên phổ biến:

```python
import random
import numpy as np
import torch


def set_seed(seed: int):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
```

Việc đặt seed giúp tăng khả năng lặp lại, nhưng **không bảo đảm kết quả hoàn toàn giống nhau trên mọi phần cứng, phiên bản thư viện, kernel và cách chạy song song**. Nếu bài toán đòi hỏi tính xác định mạnh, cần tham khảo thiết lập deterministic algorithms của phiên bản framework đang dùng, kiểm soát môi trường và DataLoader worker, đồng thời chấp nhận đánh đổi hiệu năng hoặc khả năng hỗ trợ một số phép toán.

Cần lưu đồng thời:

- **Dependency:** phiên bản thư viện (tốt nhất có lockfile hoặc ảnh container), Python, môi trường CUDA/driver nếu liên quan.
- **Code:** commit và thông tin thay đổi chưa commit.
- **Data:** snapshot/manifest/checksum hoặc ID của dữ liệu, cùng quy trình preprocessing.
- **Config:** bản đã resolve sau mọi override.
- **Randomness:** seed, cơ chế chia split, trạng thái ngẫu nhiên/checkpoint nếu cần khôi phục train chính xác.
- **Hardware/protocol:** thiết bị, precision, batch, chế độ huấn luyện và tiêu chí dừng.

Việc **resume training** còn cần lưu optimizer state, scheduler state, epoch/step và trạng thái AMP scaler nếu có. Lưu riêng `model.state_dict()` đủ cho nhiều trường hợp **suy luận**, nhưng không đủ để khôi phục động lực học huấn luyện đúng trạng thái trước đó.

### 7.1. Checkpoint cần kèm ngữ cảnh

Ví dụ lưu trạng thái huấn luyện:

```python
import torch

torch.save(
    {
        "epoch": epoch,
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "validation_metric": val_metric,
        "config": cfg,
    },
    checkpoint_path,
)
```

Đoạn mã giả định các biến `epoch`, `model`, `optimizer`, `val_metric`, `cfg` và `checkpoint_path` đã tồn tại trong vòng train. Trong hệ thống thật, nên ghi tệp tạm rồi thay thế theo cơ chế phù hợp để giảm rủi ro checkpoint dở dang, và chỉ nạp checkpoint từ nguồn đáng tin cậy vì các định dạng serialization có thể chứa cấu trúc không an toàn nếu tệp bị thay thế.

## 8. Mở rộng tổ chức dự án cho nhiều miền dữ liệu

Cùng một giao diện `train(config)` có thể tổ chức nhiều miền, trong khi thành phần đọc dữ liệu và kiến trúc được chọn theo cấu hình:

| Miền | Dữ liệu và preprocessing | Nhóm cấu hình quan trọng | Lỗi tổ chức thường gặp |
| --- | --- | --- | --- |
| **Ảnh** | Ảnh, crop, resize, normalization, augmentation | `image_size`, `channels`, `backbone` | Train/test trùng ảnh gần giống; quên lưu normalization |
| **Âm thanh** | Waveform, sample rate, spectrogram, cắt đoạn | `sample_rate`, `window`, `hop_length` | Trộn sample rate hoặc người nói giữa các split |
| **Văn bản** | Corpus, tokenizer, vocabulary, truncation | `tokenizer_id`, `max_length`, `model_name` | Thay tokenizer khi suy luận; trùng tài liệu |
| **Chuỗi thời gian** | Mốc thời gian, cửa sổ, chuẩn hóa, horizon | `window_size`, `forecast_horizon`, `split_time` | Chuẩn hóa trên cả tương lai; cửa sổ train/test chồng lấn |
| **Đồ thị** | Nodes, edges, features, cách chia đỉnh/cạnh/đồ thị | `num_layers`, `sampling`, `split_type` | Rò rỉ liên kết hoặc sai giao thức transductive/inductive |

Ví dụ, cùng mã nguồn huấn luyện có thể chọn `data.type: audio` và `model.name: audio_cnn` để dùng nhà máy xử lý dữ liệu âm thanh; nhưng **model factory**, **dataset factory** và **metric** phải xác nhận tổ hợp đó tương thích. Không nên cho phép cấu hình không hợp lệ đi sâu vào vòng train rồi mới vỡ do mismatch shape.

## 9. Quy trình làm việc cho một thí nghiệm mới

Một nhóm có thể áp dụng quy trình sau:

1. **Định nghĩa câu hỏi:** ví dụ “CNN có thêm một tầng có cải thiện recall lỗi hiếm với cùng độ trễ cho phép không?”.
2. **Chốt dữ liệu:** chọn dataset version và manifest train/val/test, kiểm tra rò rỉ, tính đại diện và quyền sử dụng.
3. **Tạo cấu hình mới:** lưu config của baseline và biến thể; xác định duy nhất các thành phần sẽ thay đổi.
4. **Chạy preflight:** kiểm tra schema, đường dẫn, số lớp, shape, vài batch và tính hữu hạn của loss; kiểm tra lỗi trước khi chạy lâu.
5. **Chạy huấn luyện:** tạo run ID; lưu metadata, config hiệu lực, checkpoint và lịch sử metric theo bước/epoch.
6. **Chọn trên validation:** so sánh checkpoint và siêu tham số theo cùng metric; không dùng test để quyết định.
7. **Đánh giá cuối:** đo trên tập test độc lập, phân tích lỗi và các lát cắt dữ liệu, báo cáo mức độ bất định nếu cần.
8. **Báo cáo và bàn giao:** ghi rõ dataset, code, config, môi trường, artifact, giới hạn và cách nạp lại mô hình.

Một báo cáo tốt có thể mở bằng bảng nhỏ:

| Run | Thay đổi có chủ đích | Dataset/Split | Validation metric | Chi phí |
| --- | --- | --- | --- | --- |
| baseline_01 | CNN cơ sở | defect-v1 / split-v1 | Đo từ lần chạy thực | Đo trên thiết bị đích |
| wider_01 | Tăng chiều rộng CNN | defect-v1 / split-v1 | Đo từ lần chạy thực | Đo trên thiết bị đích |

Bảng trên chỉ là **khuôn báo cáo**, cố ý không điền số liệu giả làm kết quả. Mỗi điểm số thực phải dẫn về run ID và artifact tương ứng.

## 10. Những lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách phòng tránh |
| --- | --- | --- |
| Chạy ở máy khác báo không tìm thấy dữ liệu | Đường dẫn tuyệt đối trong source/config | Resolve từ project root hoặc data registry có định danh |
| Hai người cùng tên `best.pt` làm mất mô hình cũ | Output dùng chung, ghi đè không kiểm tra | Thư mục riêng theo run ID; từ chối overwrite |
| Kết quả tốt bất thường nhưng triển khai kém | Trùng lặp, rò rỉ nhóm/thời gian, metric lệch bối cảnh | Split manifest cố định và kiểm tra độc lập |
| Không biết mô hình dùng preprocessing nào | Tiền xử lý chỉ có trong notebook | Đặt logic tại `src/`; lưu config/phiên bản transform |
| Có checkpoint nhưng không khôi phục train được | Thiếu optimizer/scheduler/epoch | Lưu training state cần thiết cho resume |
| Thí nghiệm không tái lập | Chỉ lưu seed, thiếu dataset/config/version | Run metadata đầy đủ, dependency pinning |
| Model mới làm metric nhóm hiếm suy giảm | Chỉ so điểm trung bình | Lưu metric theo nhóm và phân tích lỗi |
| File dữ liệu lớn hoặc khóa API lọt vào Git | Không có quy tắc quản lý dữ liệu/bí mật | Ignore, phân quyền, kiểm tra commit; xử lý sự cố khi đã lộ |
| Override cấu hình làm thay đổi nhiều trường không rõ | Thứ tự gộp config không minh bạch | Validate, ghi bản resolved config và nguồn override |

## 11. Bài tập áp dụng

**Bài 1 — Phân loại thành phần.** Một dự án có `train.py`, `run_a.yaml`, `images.zip`, `split.csv`, `best_model.pt` và `metrics.json`. Hãy phân loại vai trò của từng tệp, quyết định tệp nào đưa vào Git trực tiếp và giải thích lý do.

**Bài 2 — Thiết kế hai thử nghiệm.** Cần so CNN rộng 32 kênh với CNN rộng 64 kênh trên cùng bộ ảnh. Hãy đề xuất cấu hình cho hai lần chạy sao cho khác biệt chính chỉ là độ rộng mô hình. Bạn sẽ lưu tối thiểu metadata nào để tái hiện kết quả?

**Bài 3 — Phát hiện rò rỉ.** Một tập nhận dạng âm thanh chia ngẫu nhiên từng đoạn ghi âm, nên đoạn từ cùng một người nói xuất hiện cả train và test. Hãy chỉ ra vì sao điểm số có thể lạc quan và đề xuất lại giao thức chia dữ liệu.

**Bài 4 — Phục hồi huấn luyện.** Người học chỉ lưu `model.state_dict()` ở epoch 8. Hãy giải thích thông tin còn thiếu nếu muốn tiếp tục train tại epoch 9 với AdamW và scheduler.

**Bài 5 — Kiểm tra khác biệt giữa hai run.** Hai run dùng cùng mã nguồn nhưng run B có metric tốt hơn. Hãy liệt kê ít nhất năm nguồn khác biệt cần đối chiếu trước khi quy kết cải thiện cho kiến trúc.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `train.py` là mã nguồn; `run_a.yaml` là config; `images.zip` là dữ liệu; `split.csv` là manifest (có thể quản lý bằng Git nếu an toàn và nhỏ); `best_model.pt` và `metrics.json` là artifact. Cần xét riêng quyền truy cập và kích thước trước khi commit.
2. Giữ cùng dataset version, split, preprocessing, epoch, batch size, optimizer, seed và metric; chỉ đổi `model.width`. Lưu config hiệu lực, commit, dataset/split ID, phiên bản thư viện, phần cứng, checkpoint và metric.
3. Đoạn ghi của cùng người nói chia giữa train/test tạo phụ thuộc giữa các tập, khiến khó đánh giá khả năng hoạt động với người nói chưa từng thấy. Chia theo speaker hoặc session tùy câu hỏi triển khai, kiểm tra trùng lặp và độ phủ nhóm.
4. Cần optimizer state, scheduler state, epoch/global step, seed/RNG state nếu cần khôi phục sát nhất; có thể cần AMP GradScaler state, data sampler state và môi trường.
5. Kiểm tra dataset version, split, augmentation, preprocessing, seed, learning rate/scheduler, batch size, checkpoint selection, phiên bản framework, precision, metric và điều kiện đo.

</details>

## Tổng kết

Một dự án học sâu đáng tin cậy không chỉ có mã huấn luyện hoạt động. Dự án còn phải cho phép xác định **mã nào**, **cấu hình nào**, **dữ liệu và tập chia nào**, **môi trường nào** đã tạo ra **checkpoint và điểm đánh giá nào**. Khi tách source, config, data và artifact, nhóm giảm lỗi đường dẫn, giảm ghi đè kết quả, hạn chế rò rỉ dữ liệu và dễ so sánh các kiến trúc trên cùng điều kiện.

Nguyên tắc thực hành là: **giữ dữ liệu có nguồn gốc rõ, biến thể thí nghiệm nằm trong config, thuật toán nằm trong source, kết quả nằm trong thư mục run riêng và metadata liên kết tất cả**. Đây là nền tảng để mở rộng từ một notebook cá nhân thành quy trình thiết kế, huấn luyện, đánh giá và vận hành mạng nơ-ron có thể kiểm chứng.
