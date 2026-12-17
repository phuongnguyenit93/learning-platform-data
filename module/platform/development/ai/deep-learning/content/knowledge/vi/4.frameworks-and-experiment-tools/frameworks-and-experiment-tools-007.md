# Sử dụng notebook cho khám phá và script cho thực nghiệm có thể lặp lại

> **Học phần:** **AI_DEEP_LEARNING** — chương **Công cụ thực hành**. Trong quá trình thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, nhà nghiên cứu cần vừa khám phá dữ liệu linh hoạt, vừa chứng minh rằng kết quả so sánh kiến trúc, biểu diễn và tối ưu hóa có thể kiểm tra lại. Bài học xây dựng quy trình sử dụng **notebook để khám phá** và **script để thực thi thí nghiệm có thể lặp lại**, với ví dụ PyTorch có đủ cấu hình, seed, kiểm tra validation, lưu kết quả và checkpoint.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chọn notebook hoặc script theo mục đích công việc, nhận diện nguy cơ trạng thái ẩn khi chạy notebook không theo thứ tự.
2. Chuyển một ý tưởng thử nhanh trong notebook thành thí nghiệm có **đầu vào, cấu hình, quy trình và đầu ra rõ ràng**.
3. Tổ chức dữ liệu, mã, cấu hình, checkpoint, log và báo cáo để có thể chạy lại và so sánh công bằng.
4. Kiểm soát nguồn ngẫu nhiên; phân biệt **chạy lặp lại được**, **tái lập kết quả có sai số chấp nhận được** và **đúng hoàn toàn từng bit**.
5. Phân chia train/validation/test đúng vai trò và tránh rò rỉ dữ liệu trong nghiên cứu học sâu.
6. Thực hành chạy một script huấn luyện PyTorch, lưu metric từng epoch, chọn mô hình bằng validation và chỉ đánh giá test sau khi chốt mô hình.

## 2. Notebook và script giải quyết hai nhu cầu khác nhau

### 2.1. Notebook: vòng lặp khám phá ngắn

Notebook như Jupyter cho phép kết hợp code, công thức, bảng, hình và diễn giải trong cùng tài liệu. Khi bắt đầu với một bộ dữ liệu, các câu hỏi thường thay đổi liên tục:

- Phân bố nhãn có lệch giữa các lớp không? Có giá trị thiếu, ảnh hỏng, âm thanh quá ngắn, văn bản rỗng hoặc chuỗi thời gian có khoảng trống không?
- Biến đổi đầu vào (resize, tokenization, spectrogram, chuẩn hóa) có làm mất tín hiệu quan trọng?
- Một batch sau DataLoader có đúng shape, dtype, khoảng giá trị và thiết bị tính toán không?
- Đường cong loss, histogram gradient hoặc ví dụ dự đoán sai tiết lộ giả thuyết gì về mô hình?

Notebook đặc biệt thích hợp cho việc **quan sát và đặt giả thuyết**. Tuy nhiên, kernel giữ biến, object, model và trạng thái RNG trong bộ nhớ. Vì thế, kết quả của một ô có thể phụ thuộc vào ô khác đã chạy từ lâu nhưng không còn được nhìn thấy.

### 2.2. Script: quy trình có thể gọi lại

Script nhận tham số đầu vào, chạy theo một luồng xác định và ghi kết quả có cấu trúc. Nó thích hợp để:

- Lặp lại huấn luyện với các seed, learning rate, kích thước batch hoặc kiến trúc khác nhau.
- Chạy trên máy chủ, GPU, scheduler hoặc môi trường CI.
- So sánh nhiều mô hình trên cùng split và cùng giao thức đánh giá.
- Lưu cấu hình, phiên bản môi trường, checkpoint, metric và thông tin dữ liệu cho mỗi lần chạy.
- Thực thi lại từ đầu mà không cần thao tác bấm từng ô.

| Tiêu chí | Notebook khám phá | Script thực nghiệm |
| --- | --- | --- |
| Mục đích chính | Hiểu dữ liệu, kiểm tra trực quan, thử giả thuyết | Huấn luyện, đánh giá, so sánh và lưu kết quả |
| Thứ tự thực thi | Có thể chạy ô bất kỳ; dễ tạo phụ thuộc ẩn | Có điểm vào và thứ tự thực thi rõ |
| Cấu hình | Thường thay nhanh trong ô | Truyền qua CLI hoặc tệp cấu hình |
| Kết quả | Biểu đồ, ghi chú, bảng tạm | Log có cấu trúc, checkpoint, tóm tắt |
| Tự động chạy nhiều lượt | Khó kiểm soát khi cần trạng thái sạch | Thích hợp cho nhiều seed/hyperparameter |
| Rủi ro thường gặp | Kernel cũ, ô chạy lệch thứ tự, dữ liệu bí mật trong output | Cấu hình thiếu, ghi đè kết quả, đường dẫn phụ thuộc máy |

Không phải mọi notebook đều không thể lặp lại; một notebook **chạy sạch từ đầu đến cuối**, có dữ liệu và môi trường được quản lý cũng có thể dùng cho báo cáo khoa học. Ngược lại, script không tự động bảo đảm tái lập: nó vẫn có thể không cố định dữ liệu, seed hoặc phiên bản thư viện. Điều quyết định là **quy trình và bằng chứng đi kèm**.

## 3. Từ khám phá tới thí nghiệm có thể kiểm chứng

Một chu trình thực hành điển hình:

~~~mermaid
flowchart TD
    A["Định nghĩa nhiệm vụ và metric"] --> B["Notebook: khám phá dữ liệu và một batch"]
    B --> C["Đóng băng split và tiền xử lý"]
    C --> D["Script: cấu hình, seed, huấn luyện"]
    D --> E["Validation: chọn checkpoint và siêu tham số"]
    E --> F["Lặp nhiều seed, phân tích metric"]
    F --> G["Test: đánh giá sau khi chốt"]
    G --> H["Báo cáo kết quả, môi trường và hạn chế"]
    F --> I{"Có giả thuyết mới?"}
    I -->|"Có"| B
~~~

**Một lần chạy (run)** cần được mô tả như một hàm:

\[
\text{Artifacts}
=F(\text{code version},\text{environment},\text{dataset/split},
\text{config},\text{seed},\text{hardware}).
\]

Artifacts có thể gồm checkpoint, metric, log và biểu đồ. Bên cạnh seed, cả các nhân không được kiểm soát như thứ tự dữ liệu, CUDA kernel không tất định, thư viện thay đổi hoặc lỗi đọc dữ liệu cũng có thể làm đầu ra biến động.

Khi thực nghiệm có thể lặp lại, điều quan trọng không chỉ là câu lệnh chạy được, mà còn là khả năng trả lời: **“Với đúng dữ liệu, cấu hình và phiên bản đã báo cáo, người khác có thể tính lại kết luận này như thế nào?”**

## 4. Thiết kế một workspace học sâu gọn và rõ

Một cấu trúc tối thiểu cho dự án huấn luyện và so sánh mô hình:

~~~text
deep-learning-study/
├── train.py                   # script huấn luyện/đánh giá
├── notebooks/
│   └── 01_explore.ipynb       # câu hỏi, trực quan, thử giả thuyết
├── data/
│   └── README.md              # nguồn, giấy phép, split, checksum
├── runs/                      # kết quả tự sinh cho từng run
│   ├── seed11/
│   └── seed12/
├── requirements.txt           # phụ thuộc có phiên bản xác định
└── README.md                  # lệnh tạo môi trường, chạy và đọc kết quả
~~~

Đây là **ví dụ tổ chức**, không bắt buộc dùng đúng tên thư mục. Với dự án lớn, nên tách code thành module, ví dụ data loader, preprocessing, model, loss, train loop, evaluation, tracking. Cả notebook và script cần **gọi chung** các hàm đã kiểm chứng đó, tránh sao chép hai phiên bản tiền xử lý khác nhau.

Các nguyên tắc quản lý:

- Chỉ lưu dữ liệu gốc hoặc bản dẫn tới dữ liệu và checksum đúng phạm vi được phép chia sẻ; với dữ liệu hạn chế quyền truy cập, ghi cách lấy dữ liệu hợp lệ thay vì đính kèm dữ liệu riêng tư.
- Dùng đường dẫn tương đối với project hoặc đối số dòng lệnh; tránh gắn cứng ổ đĩa và username.
- Không commit file checkpoint lớn, dữ liệu nhạy cảm, token dịch vụ hoặc output notebook chứa dữ liệu bí mật.
- Đặt tên run khác nhau, tránh ghi đè kết quả trước đó. Ghi thông số vào tệp cấu hình bên trong từng run; tên thư mục chỉ là nhãn tham khảo.
- Với các thư viện Python, ghi phiên bản cụ thể và môi trường cài đặt; môi trường không khóa phiên bản có thể thay đổi hành vi giữa hai lần chạy.

## 5. Khám phá bằng notebook: đặt câu hỏi trước khi thử mô hình

Ví dụ minh họa trong bài sử dụng **dữ liệu tổng hợp**: mỗi mẫu có 3 đặc trưng số thực và nhãn nhị phân được tính từ một quy tắc tuyến tính. Dữ liệu này giúp quan sát quy trình mà không cần tải ảnh hoặc truy cập mạng. Các con số chỉ phục vụ giảng dạy, **không phải kết quả nghiên cứu thực tế**.

Notebook có thể kiểm tra:

1. Tổng số mẫu và số đặc trưng.
2. Phân bố nhãn 0/1 và các thống kê mô tả.
3. Sự nhất quán giữa input và target, shape của batch.
4. Sự khác biệt giữa train và validation (sai khác quá lớn có thể cho thấy dịch chuyển phân phối hoặc lỗi chia dữ liệu).
5. Liệu phép biến đổi tiền xử lý cần fit (ví dụ mean/std, tokenizer vocabulary) có được fit **chỉ trên train** hay không.

Để tránh có hai phiên bản sinh dữ liệu, notebook sẽ sử dụng hàm **make_split** định nghĩa trong script ở mục 6. Ví dụ dưới đây giả định kernel có thể import được tệp **train.py** từ thư mục gốc dự án (chẳng hạn đã cấu hình đường dẫn module đúng cách).

~~~python
import torch
from train import make_split

train_ds = make_split(n=1000, seed=11)
x, y = train_ds.tensors

print("features:", tuple(x.shape))             # (1000, 3)
print("labels:", tuple(y.shape))               # (1000,)
print("finite:", bool(torch.isfinite(x).all())) # True
print("class counts:", torch.bincount(y))       # phụ thuộc dữ liệu ngẫu nhiên cố định
print("feature means:", x.mean(dim=0))
print("feature std:", x.std(dim=0))

assert x.ndim == 2 and x.shape[1] == 3
assert y.ndim == 1 and y.shape[0] == x.shape[0]
assert torch.isfinite(x).all()
assert set(y.unique().tolist()).issubset({0, 1})
~~~

Với dữ liệu ảnh, thay thống kê cơ bản bằng một lưới ảnh và nhãn; với âm thanh, xem phổ tần số và độ dài; với văn bản, xem độ dài token và tỷ lệ token lạ; với chuỗi thời gian, kiểm tra thứ tự thời gian và lỗ hổng dữ liệu; với đồ thị, kiểm tra số nút/cạnh và quy tắc tạo split. Mỗi thao tác khám phá cần hướng tới một câu hỏi về dữ liệu hoặc giả thuyết mô hình.

**Quy tắc notebook:** trước khi chia sẻ kết luận, hãy **restart kernel rồi run all**, kiểm tra các ô chạy từ đầu đến cuối trong môi trường sạch và ghi lại nguồn dữ liệu. Nếu một ô chỉ chạy thành công vì biến còn sót từ lần thử trước, notebook chưa thể xem là một bản thực nghiệm đáng tin cậy.

## 6. Chuyển thí nghiệm sang script có cấu hình và artifact

### 6.1. Xác định hợp đồng thực nghiệm

Mỗi run trong ví dụ sẽ:

- Dùng **cố định** ba split của dữ liệu tổng hợp: 1.000 mẫu train (seed sinh dữ liệu 11), 200 validation (12), 200 test (13). Các seed sinh dữ liệu này **không đổi** khi so sánh seed huấn luyện.
- Khởi tạo MLP với 3 chiều đầu vào, một tầng ẩn 16 chiều và 2 logit đầu ra; sử dụng cross-entropy và AdamW.
- Nhận **seed huấn luyện, learning rate, số epoch và thư mục đầu ra** qua CLI.
- Lưu **config.json**, **metrics.csv**, **best.pt** và **summary.json** trong một thư mục mới.
- Chọn checkpoint đạt validation accuracy tốt nhất, sau đó tính **test accuracy đúng một lần sau khi huấn luyện hoàn tất**.
- Chạy trên **CPU** để ví dụ gọn, không phụ thuộc GPU hay tải dữ liệu; các giá trị metric sẽ do người học tự chạy, không được giả định trước.

Với nhiệm vụ thực tế, cần thay dữ liệu tổng hợp bằng dữ liệu thực và lưu phiên bản dataset/split; thiết kế script vẫn tương tự.

### 6.2. Script hoàn chỉnh: train.py

~~~python
import argparse
import csv
import json
import platform
import random
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset


def make_split(n: int, seed: int) -> TensorDataset:
    # Mỗi split tạo bằng RNG riêng để không phụ thuộc lần gọi trước.
    generator = torch.Generator().manual_seed(seed)
    x = torch.randn(n, 3, generator=generator)
    teacher = torch.tensor([1.2, -0.7, 0.3])
    y = (x @ teacher > 0).long()
    return TensorDataset(x, y)


@torch.no_grad()
def accuracy(model: nn.Module, loader: DataLoader) -> float:
    model.eval()
    correct = 0
    count = 0
    for x, y in loader:
        prediction = model(x).argmax(dim=1)
        correct += (prediction == y).sum().item()
        count += y.numel()
    return correct / count


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--lr", type=float, default=0.001)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()

    if args.epochs < 1 or args.lr <= 0:
        parser.error("epochs phải >= 1 và lr phải > 0")

    # Chặn ghi đè: mỗi thư mục run là một bản ghi độc lập.
    args.run_dir.mkdir(parents=True, exist_ok=False)

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    # Trên CPU, các phép toán ví dụ này hỗ trợ chế độ tất định.
    torch.use_deterministic_algorithms(True)

    # Cùng dataset/split cho mọi seed huấn luyện được so sánh.
    train_data = make_split(1000, seed=11)
    val_data = make_split(200, seed=12)
    test_data = make_split(200, seed=13)

    train_loader = DataLoader(
        train_data,
        batch_size=64,
        shuffle=True,
        generator=torch.Generator().manual_seed(args.seed),
        num_workers=0,
    )
    val_loader = DataLoader(val_data, batch_size=128)
    test_loader = DataLoader(test_data, batch_size=128)

    model = nn.Sequential(
        nn.Linear(3, 16),
        nn.ReLU(),
        nn.Linear(16, 2),
    )
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr)
    criterion = nn.CrossEntropyLoss()

    config = {
        "seed": args.seed,
        "epochs": args.epochs,
        "learning_rate": args.lr,
        "batch_size": 64,
        "optimizer": "AdamW",
        "model": "Linear(3,16)-ReLU-Linear(16,2)",
        "device": "cpu",
        "data": {
            "kind": "synthetic",
            "train": {"n": 1000, "seed": 11},
            "validation": {"n": 200, "seed": 12},
            "test": {"n": 200, "seed": 13},
        },
        "torch_version": torch.__version__,
        "python_version": platform.python_version(),
        "checkpoint_selection": "max_validation_accuracy",
    }
    (args.run_dir / "config.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    best_val = -1.0
    best_epoch = None
    with (args.run_dir / "metrics.csv").open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.writer(file)
        writer.writerow(["epoch", "train_loss", "val_accuracy"])

        for epoch in range(1, args.epochs + 1):
            model.train()
            loss_total = 0.0
            count = 0

            for x, y in train_loader:
                optimizer.zero_grad(set_to_none=True)
                logits = model(x)
                loss = criterion(logits, y)
                loss.backward()
                optimizer.step()

                loss_total += loss.item() * y.numel()
                count += y.numel()

            train_loss = loss_total / count
            val_acc = accuracy(model, val_loader)
            writer.writerow([epoch, train_loss, val_acc])

            if val_acc > best_val:
                best_val = val_acc
                best_epoch = epoch
                torch.save(model.state_dict(), args.run_dir / "best.pt")

    # Khôi phục checkpoint được chọn bằng validation.
    # weights_only yêu cầu phiên bản PyTorch hỗ trợ đối số này.
    best_weights = torch.load(
        args.run_dir / "best.pt",
        map_location="cpu",
        weights_only=True,
    )
    model.load_state_dict(best_weights)
    test_acc = accuracy(model, test_loader)

    summary = {
        "best_epoch": best_epoch,
        "best_val_accuracy": best_val,
        "test_accuracy": test_acc,
    }
    (args.run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
~~~

**Lưu ý kỹ thuật:** đoạn ví dụ sử dụng tính năng **weights_only** của các phiên bản PyTorch hỗ trợ đối số này. Khi chọn phiên bản thư viện cho lớp học hoặc dự án, cần kiểm tra phiên bản tương ứng và cố định nó trong môi trường. Một số phép toán trên GPU hoặc backend khác có thể không hỗ trợ chế độ tất định và phát sinh lỗi khi bật **torch.use_deterministic_algorithms(True)**; điều này cần được xử lý và ghi rõ, không nên âm thầm vô hiệu hóa để đạt con số mong muốn.

Hàm **make_split** dùng seed riêng cho từng tập để mọi run dùng cùng dữ liệu. Lệnh **torch.manual_seed(args.seed)** điều khiển khởi tạo trọng số; generator của DataLoader điều khiển thứ tự xáo trộn train. Vì không có worker phụ (**num_workers=0**) và ví dụ chạy CPU, nguồn ngẫu nhiên dễ kiểm soát hơn. Trong dự án lớn hơn, còn có thể cần seed Python/NumPy, seed worker, cấu hình CUDA/cuDNN và trạng thái RNG khi khôi phục checkpoint.

### 6.3. Chạy, kiểm tra và đọc artifact

Từ thư mục gốc dự án, sau khi cài đúng phiên bản Python và PyTorch:

~~~bash
python train.py --seed 11 --epochs 8 --lr 0.001 --run-dir runs/seed11
python train.py --seed 12 --epochs 8 --lr 0.001 --run-dir runs/seed12
~~~

Hai run dùng **cùng tập dữ liệu**, cùng mô hình và siêu tham số, nhưng khác seed khởi tạo và thứ tự batch. Vì script chặn ghi đè, muốn chạy lại cùng seed hãy dùng một thư mục đầu ra mới, chẳng hạn **runs/seed11_repeat**. So sánh **config.json**, **metrics.csv** và **summary.json** để kiểm tra các đại lượng có khớp nhau trong cùng môi trường hay không.

Trong mỗi run:

| Artifact | Nội dung | Mục đích |
| --- | --- | --- |
| **config.json** | Cấu hình, mô hình, dữ liệu và phiên bản Python/PyTorch | Ghi đầu vào và điều kiện thí nghiệm |
| **metrics.csv** | Epoch, train loss, validation accuracy | Vẽ đường học và kiểm tra lựa chọn checkpoint |
| **best.pt** | Trọng số mô hình ở epoch có validation accuracy tốt nhất | Đánh giá lại checkpoint hoặc dùng cho suy luận |
| **summary.json** | Epoch tốt nhất, validation accuracy và test accuracy | Tổng hợp kết quả được báo cáo |

Script ví dụ lưu **trọng số mô hình để đánh giá**. Nếu cần **tiếp tục huấn luyện chính xác từ giữa một run**, checkpoint phải lưu thêm trạng thái optimizer, scheduler (nếu có), epoch/bước, RNG của Python/PyTorch/CUDA, trạng thái sampler và mọi thông tin cần thiết khác; chỉ khôi phục model weights không bảo toàn quỹ đạo huấn luyện.

## 7. Những điều kiện để có kết quả có thể lặp lại

### 7.1. Cố định dữ liệu và quá trình chia tập

Dữ liệu dùng để so sánh cần có danh tính rõ: nguồn, phiên bản, tiêu chí lọc, thứ tự mẫu, split ID và các biến đổi. Nếu dữ liệu thực được cập nhật theo thời gian, ghi ngày snapshot hoặc hash checksum của tệp. Dùng cùng **validation/test** giữa các baseline; thay đổi dữ liệu có thể làm chênh lệch metric không còn phản ánh thay đổi kiến trúc.

**Tránh rò rỉ dữ liệu:** không fit chuẩn hóa trên toàn bộ train+validation+test; không sử dụng nhãn test trong feature engineering; không để cùng bệnh nhân/sản phẩm hoặc đoạn âm thanh gần trùng giữa train và test nếu nhiệm vụ yêu cầu tách theo đối tượng; với chuỗi thời gian, phải tách theo thời điểm và ngăn đưa đặc trưng tương lai vào đầu vào. Với đồ thị, quy tắc tách nút, cạnh và nhãn phụ thuộc vào bài toán transductive/inductive, cần ghi rõ mức thông tin được phép sử dụng.

### 7.2. Seed là điều kiện cần nhưng chưa đủ

Ba mức thường được nhắc tới:

| Mức độ | Kỳ vọng thực tế |
| --- | --- |
| **Chạy lại quy trình** | Có thể gọi lại một lệnh với dữ liệu, cấu hình và code đã ghi |
| **Tái lập kết quả khoa học** | Metric và kết luận tương đương trong dung sai rõ ràng, kể cả khi khác máy |
| **Tất định từng bit** | Cùng đầu vào và môi trường được kiểm soát tạo đúng các bit đầu ra |

Cùng seed không bảo đảm tất định từng bit giữa GPU khác loại, phiên bản driver, kernel CUDA, phiên bản thư viện hoặc các phép toán song song. Để tăng khả năng tái lập, nên ghi thiết bị, phiên bản hệ điều hành, driver/CUDA (nếu dùng), số worker, hỗ trợ deterministic algorithms và phiên bản thư viện; khóa môi trường và kiểm chứng trên hệ thống mục tiêu.

Với GPU, một số phép toán yêu cầu cấu hình bổ sung như biến môi trường **CUBLAS_WORKSPACE_CONFIG** trước khi dùng CUDA. Các cơ chế fallback và tính không tất định phụ thuộc phiên bản PyTorch/CUDA, nên kiểm tra hướng dẫn của phiên bản đang dùng. Nếu bật chế độ tất định khiến phép toán không hỗ trợ bị lỗi, kết quả đó là tín hiệu để điều chỉnh phép toán hoặc mô tả giới hạn, không phải lý do để báo cáo độ lặp lại đã được bảo đảm.

### 7.3. Validation dùng chọn mô hình; test dùng đánh giá cuối

Giả sử thử 20 learning rate rồi chọn learning rate theo **test accuracy**: kết quả test đã bị dùng để tối ưu gián tiếp, nên ước lượng tổng quát hóa có thể bị thiên lệch. Trình tự đúng là:

1. Dùng train để cập nhật trọng số.
2. Dùng validation để chọn learning rate, epoch tốt nhất, kiến trúc và ngưỡng dự đoán.
3. Khi quyết định hoàn tất, chạy test theo giao thức đã định và báo cáo kết quả.

Nếu tiếp tục điều chỉnh kiến trúc sau khi đã xem test, thực tế test không còn là bộ đánh giá độc lập tuyệt đối; khi cần đánh giá mới, nên có tập test độc lập khác hoặc quy trình đánh giá có kiểm soát phù hợp.

### 7.4. Báo cáo nhiều seed và độ biến thiên

Accuracy của một lần chạy phụ thuộc một khởi tạo và một thứ tự minibatch. Khi so sánh kiến trúc hoặc optimizer, chạy nhiều seed độc lập trong **cùng giao thức** để ước lượng trung bình và độ biến thiên:

\[
\bar{m}=\frac{1}{R}\sum_{r=1}^R m_r,\qquad
s=\sqrt{\frac{1}{R-1}\sum_{r=1}^R(m_r-\bar m)^2},
\]

trong đó \(m_r\) là metric của run \(r\), \(R\ge 2\), \(s\) là độ lệch chuẩn mẫu. Ký hiệu **mean ± SD** không tự động có nghĩa là khoảng tin cậy 95%. Khi khẳng định cải thiện có ý nghĩa, cần cân nhắc cỡ mẫu, phương pháp so sánh ghép cặp và khoảng bất định phù hợp.

Với các thí nghiệm tối ưu hóa, ngoài metric cuối, so sánh cả **số bước**, **thời gian huấn luyện**, **độ trễ suy luận**, **bộ nhớ đỉnh**, **số tham số** và phần cứng đo. Một mô hình accuracy cao hơn nhưng tiêu tốn gấp đôi tài nguyên có thể không phù hợp với mục tiêu triển khai.

## 8. Từ notebook của một người sang thực nghiệm nhóm

Để người khác chạy lại kết quả, mỗi lần thí nghiệm cần có:

| Nhóm thông tin | Nội dung tối thiểu |
| --- | --- |
| Mã nguồn | Commit hoặc phiên bản mã, tên script và lệnh CLI chính xác |
| Môi trường | Python, PyTorch, package và phiên bản, thiết bị và driver cần thiết |
| Dữ liệu | Nguồn/phiên bản, cách tạo split, xử lý dữ liệu, checksum nếu phù hợp |
| Mô hình | Kiến trúc, khởi tạo, pretrained weights (nếu có), loss |
| Huấn luyện | Optimizer, LR/schedule, batch, epoch/step, precision, seed, augmentation |
| Đánh giá | Metric, cách chọn checkpoint, validation/test, cách xử lý nhãn thiếu |
| Đầu ra | Checkpoint, log, bảng kết quả, giá trị thống kê và hạn chế |

Có thể ghi metric vào CSV/JSON như ví dụ, hoặc dùng **TensorBoard, MLflow, Weights & Biases** hay công cụ tracking nội bộ nếu dự án đã có. Công cụ tracking hỗ trợ so sánh và tìm lại run, nhưng không thay thế việc ghi đúng dữ liệu, code và cấu hình. Khi dùng dịch vụ bên ngoài, cần kiểm soát quyền truy cập và nội dung được phép gửi.

Đối với notebook được chia sẻ: làm sạch output không cần thiết hoặc chứa dữ liệu nhạy cảm; ghi phần mô tả giả thuyết; tách các đoạn code dùng lại thành hàm/module; kiểm tra một lượt chạy từ kernel sạch. Đối với script: có thể kiểm tra nhanh bằng tập dữ liệu nhỏ (smoke test), xác minh loss/metric hữu hạn, lưu log lỗi và kiểm soát tên run, trước khi chiếm GPU cho nhiều giờ huấn luyện.

## 9. Các lỗi thường gặp trong quy trình

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Notebook chạy được nhưng chạy từ đầu bị lỗi | Biến hoặc import nằm trong kernel cũ | Restart & run all; chuyển hàm chung ra module |
| Notebook và script cho kết quả khác | Tiền xử lý, split, chế độ train/eval khác nhau | Dùng chung pipeline; đối chiếu batch và checkpoint |
| Cùng seed vẫn lệch metric | GPU kernel không tất định, phiên bản thư viện, DataLoader worker | Ghi môi trường; kiểm tra RNG, kernel và mức dung sai |
| Hai lần chạy ghi vào một thư mục | Đường dẫn output bị dùng lại | Chặn ghi đè và đặt run ID duy nhất |
| Test accuracy cao bất thường | Rò rỉ nhãn, trùng mẫu, dùng test chọn cấu hình | Rà soát split và quy trình chọn mô hình |
| Validation loss/accuracy khó hiểu | Quên **model.eval()**, dropout/batch norm còn ở train mode | Đổi mode trước evaluation; không cập nhật trọng số |
| Không thể tiếp tục huấn luyện chính xác | Chỉ lưu trọng số, mất optimizer/RNG/scheduler | Lưu checkpoint huấn luyện đầy đủ |
| Báo cáo “nhanh hơn” không rõ nghĩa | Không ghi GPU, batch size, precision, cách đo | Đo cùng điều kiện, nêu đơn vị và quy trình benchmark |

Trong PyTorch, **model.train()** và **model.eval()** thay đổi hành vi các layer như Dropout, BatchNorm. **torch.no_grad()** tắt lưu đồ thị gradient trong đánh giá; hai cơ chế có mục đích khác nhau và thường cần kết hợp ở validation/test.

## 10. Bài thực hành và tự đối chiếu

**Bối cảnh:** dùng script minh họa ở mục 6. Mọi người đều có cùng cách sinh dữ liệu: train (1.000, seed 11), validation (200, seed 12), test (200, seed 13). Nhiệm vụ là đánh giá tác động của seed hoặc learning rate mà không làm thay đổi split.

### Câu hỏi thực hành

1. Chạy hai run có cùng **seed=11**, **lr=0.001**, **epochs=8** nhưng thư mục đầu ra khác. Những tệp nào cần so sánh? Kết quả có được đảm bảo giống từng bit trên mọi máy không?
2. Chạy hai run với seed huấn luyện 11 và 12 như ví dụ. Dữ liệu train/validation/test có thay đổi theo seed huấn luyện không? Nếu có, cách so sánh đang gặp vấn đề gì?
3. Thử **lr=0.0005** và **lr=0.005**, giữ cùng seed và số epoch. Nên dùng metric nào để chọn learning rate? Vì sao không được xem test trước mỗi lần quyết định?
4. Tại epoch 4, validation accuracy cao nhất; đến epoch 8, train loss tiếp tục giảm nhưng validation accuracy kém hơn. Script sẽ đánh giá test bằng trọng số epoch nào? Phân biệt **best.pt** và trọng số ở epoch cuối.
5. Muốn tiếp tục huấn luyện từ epoch 4 mà vẫn theo đúng đường đi tối ưu hóa cũ, cần bổ sung gì vào checkpoint?
6. Trong một bài toán chuỗi thời gian, notebook tính giá trị chuẩn hóa từ toàn bộ chuỗi, rồi script tách train/test theo thời gian. Vì sao đây có thể là rò rỉ dữ liệu và cách sửa?

### Tự đối chiếu

1. So sánh **config.json**, **metrics.csv**, **summary.json** và có thể kiểm tra checksum **best.pt**. Trong môi trường giống nhau với các phép toán tất định, kết quả kỳ vọng nhất quán; không thể mặc định giống từng bit trên mọi phiên bản/hardware.
2. Dữ liệu **không đổi** vì được sinh từ các seed cố định riêng trong **make_split**. Seed huấn luyện chỉ tác động đến khởi tạo và thứ tự train batch. Nếu thay đổi cả split giữa hai run thì chênh lệch metric sẽ trộn ảnh hưởng của dữ liệu với seed/optimizer, khó quy trách nhiệm.
3. Chọn theo **validation accuracy** (hoặc metric đã định trước phù hợp nhiệm vụ); test chỉ dùng để đánh giá cuối sau khi chốt hyperparameter. Ghi lại cả cấu hình và số epoch được chọn.
4. Script lưu checkpoint ngay khi validation accuracy **cải thiện**; nếu đỉnh ở epoch 4 thì **best.pt** chứa trọng số epoch 4. Test được tính từ checkpoint đã khôi phục, không lấy mặc định trọng số epoch 8.
5. Cần ít nhất trạng thái **model, optimizer, scheduler nếu có, epoch/bước và RNG**; với pipeline phức tạp còn cần trạng thái DataLoader/sampler và các bộ điều khiển khác. Lưu mỗi model weights là chưa đủ để tiếp tục y hệt.
6. Tham số chuẩn hóa tính trên cả phần test có thể dùng thống kê tương lai trong giai đoạn huấn luyện. Hãy **fit trên train**, lưu thống kê đó và **transform** validation/test bằng đúng thống kê đã fit; đối với dự báo, cần bảo đảm đặc trưng đầu vào chỉ sử dụng thông tin sẵn có tới thời điểm dự đoán.

## 11. Checklist trước khi công bố kết quả

- [ ] Notebook đã chạy từ kernel sạch theo thứ tự; hình, bảng và chú thích đúng với code được lưu.
- [ ] Script có entry point, tham số đầu vào, phiên bản code và tạo kết quả ở thư mục run riêng.
- [ ] Dữ liệu và split có nguồn/version rõ ràng; tiền xử lý được áp dụng đúng, không có leakage.
- [ ] Seed, môi trường, phần cứng và các giới hạn về tính tất định được ghi lại.
- [ ] Có log từng epoch, tiêu chí chọn checkpoint và artifact đủ để kiểm tra lại.
- [ ] Hyperparameter/kiến trúc được chọn bằng validation; test chỉ được dùng theo giao thức đánh giá cuối.
- [ ] Kết quả so sánh nhiều seed báo cáo **đơn vị**, **độ biến thiên**, **chi phí** và **điều kiện đo**.
- [ ] Mọi kết luận về kiến trúc, học biểu diễn hoặc tối ưu hóa chỉ vượt ra ngoài benchmark đã thử khi có bằng chứng bổ sung phù hợp.

Sử dụng notebook để **đặt câu hỏi và khám phá**, rồi đưa quy trình đã ổn định vào script có dữ liệu, cấu hình, seed, checkpoint và log rõ ràng giúp biến quan sát nhất thời thành bằng chứng thực nghiệm có thể kiểm tra. Đây là thói quen nền tảng khi so sánh kiến trúc và phương pháp tối ưu trong học sâu.
