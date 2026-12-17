# Thiết kế batch, sampler và xử lý dữ liệu có kích thước thay đổi

> **Chương:** Dữ liệu và pipeline  
> **Mô-đun:** AI_DEEP_LEARNING

Một mô hình học sâu thường không xử lý từng mẫu riêng lẻ mà học từ **mini-batch**. Nhưng dữ liệu thực tế không phải lúc nào cũng có cùng kích thước: một câu có 12 token, câu khác có 150 token; đoạn ghi âm dài vài giây hoặc nhiều phút; ảnh có độ phân giải khác nhau; đồ thị có số nút và cạnh khác nhau. Ghép các mẫu này không đúng cách có thể gây lỗi shape, lãng phí bộ nhớ GPU, tính loss trên vùng đệm hoặc làm sai kết luận thực nghiệm.

Trong **AI_DEEP_LEARNING**, người học cần thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Bài này tập trung vào ba quyết định phối hợp với nhau: **chọn mẫu bằng sampler**, **nhóm mẫu thành batch**, và **biến danh sách mẫu thành tensor mà mô hình hiểu được**. Ví dụ sử dụng PyTorch với map-style `Dataset`; những nơi cần quy trình khác cho streaming hay huấn luyện phân tán sẽ được nêu rõ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò của `Dataset`, `Sampler`, `BatchSampler`, `DataLoader` và `collate_fn`.
2. Thiết kế batch có padding, độ dài gốc và mask nhất quán cho dữ liệu chuỗi.
3. Giải thích các đánh đổi giữa fixed-size batch, bucket theo độ dài và batch theo ngân sách token.
4. Nhận diện các lỗi như mặc định stack tensor khác shape, tính loss trên padding, làm mất thứ tự nhãn, thiên lệch lấy mẫu và rò rỉ giữa train/validation/test.
5. Đánh giá pipeline qua throughput, bộ nhớ, chi phí padding, tính lặp lại và chất lượng mô hình, kể cả trong môi trường nhiều GPU.

## 1. Vì sao batch cần được thiết kế?

Một **mẫu** là đơn vị dữ liệu mà ta muốn mô hình học hoặc dự đoán, ví dụ một ảnh và nhãn, một câu và nhãn cảm xúc, hoặc một chuỗi tín hiệu cảm biến và giá trị cần dự báo. Một **mini-batch** gồm nhiều mẫu để xử lý cùng lúc, tận dụng phép toán vector hóa và hiệu quả thiết bị.

Ví dụ ba chuỗi token có độ dài 3, 1 và 4:

```text
Mẫu A: [2, 3, 4]       độ dài 3
Mẫu B: [5]             độ dài 1
Mẫu C: [6, 7, 8, 9]    độ dài 4
```

Không thể trực tiếp `torch.stack` ba tensor 1D có kích thước khác nhau. Một cách phổ biến là **pad tới độ dài lớn nhất trong batch**:

```text
tokens:
[[2, 3, 4, 0],
 [5, 0, 0, 0],
 [6, 7, 8, 9]]

valid_mask (True là token thật, False là vùng đệm):
[[True, True, True, False],
 [True, False, False, False],
 [True, True, True, True]]

lengths: [3, 1, 4]
```

Ở đây **8 token thật**, nhưng tensor được cấp chỗ cho **12 vị trí**. Có **4/12 = 33,3% vị trí là padding** và số vị trí lưu/đọc lớn hơn **12/8 = 1,5 lần** số token thật. Đây mới là mức lãng phí về số vị trí; chi phí tính toán thực còn tùy kiến trúc, kernel, mask và cách triển khai.

Vì vậy, thiết kế batch cần đồng thời bảo đảm:

| Yêu cầu | Câu hỏi kiểm tra |
| --- | --- |
| **Đúng ngữ nghĩa** | Có giữ nguyên thứ tự token, khung âm thanh, thời điểm hoặc phần tử đồ thị? |
| **Đúng mục tiêu học** | Loss và metric có loại bỏ vùng padding hoặc nhãn không hợp lệ? |
| **Hiệu quả** | Có quá nhiều padding, bản sao dữ liệu, độ trễ nạp dữ liệu hoặc phân bổ bộ nhớ không? |
| **Đúng phân phối** | Sampler có vô tình tạo thiên lệch, lặp mẫu hoặc phá giao thức chia tập không? |
| **Tái lập** | Có lưu seed, thứ tự mẫu, cách bucket và quy tắc batch để lặp lại thí nghiệm? |

## 2. Các thành phần của pipeline dữ liệu trong PyTorch

```mermaid
flowchart LR
    A[Dataset: định nghĩa cách lấy mẫu] --> D[DataLoader: đọc Dataset theo index]
    B[Sampler: chọn index] --> C[BatchSampler: nhóm chỉ số]
    C --> D
    D --> E[collate_fn: ghép/pad/mask]
    E --> F[Batch tensor]
    F --> G[Mô hình và loss]
```

Sơ đồ mô tả luồng khái niệm. Với `DataLoader(dataset, batch_size=..., shuffle=...)`, PyTorch có thể tự dùng sampler/batch sampler thích hợp; không bắt buộc tự định nghĩa cả hai.

| Thành phần | Chịu trách nhiệm | Đầu vào → đầu ra |
| --- | --- | --- |
| `Dataset` | Lấy một mẫu theo index; đọc file, giải mã, transform theo mẫu | Index → mẫu, ví dụ `{"tokens": tensor, "label": 1}` |
| `Sampler` | Quyết định **mẫu nào**, **thứ tự nào** sẽ được lấy | Một chuỗi các index đơn |
| `BatchSampler` | Quyết định **những index nào nằm cùng batch** | Một chuỗi các danh sách index |
| `collate_fn` | Ghép các mẫu thành tensor/batch; tạo padding, mask, độ dài | Danh sách mẫu → batch đã xử lý |
| `DataLoader` | Điều phối lấy mẫu, batching, worker và prefetch | Iterable các batch |

**Phân biệt quan trọng:** Sampler thao tác trên **chỉ số mẫu**, còn `collate_fn` thao tác trên **nội dung những mẫu đã được chọn**. Sampler không nên tự mã hóa văn bản hay pad âm thanh; collate không nên âm thầm thay đổi tập train/test.

### 2.1. Hai kiểu Dataset cần biết

- **Map-style `Dataset`:** hỗ trợ `__len__` và `__getitem__(index)`. Phù hợp khi có danh sách mẫu định danh được, cần shuffle, bucket hoặc split cố định.
- **`IterableDataset`:** sinh dữ liệu qua `__iter__`, thường dùng cho stream hoặc tập rất lớn. Không thể mặc định áp dụng một `BatchSampler` dựa trên index nếu dataset không có cơ chế truy cập ngẫu nhiên; khi dùng nhiều worker phải chủ động chia nguồn để tránh đọc lặp.

Trong phần code thực hành tiếp theo, ta dùng map-style `Dataset` để dễ quan sát thứ tự mẫu và kiểm chứng batch.

### 2.2. Các tham số `DataLoader` thường gây nhầm

```python
from torch.utils.data import DataLoader

loader = DataLoader(
    dataset,
    batch_size=16,
    shuffle=True,
    collate_fn=collate_fn,
    num_workers=0,
    drop_last=False,
)
```

- `batch_size=16`: số mẫu dự kiến trong mỗi batch; batch cuối có thể nhỏ hơn khi `drop_last=False`.
- `shuffle=True`: xáo trộn thứ tự index cho tập train thông thường; **không thay thế** quy trình chia dữ liệu thành train/validation/test.
- `collate_fn`: quyết định cách ghép các mẫu; mặc định thường cố stack tensor cùng shape nên sẽ lỗi khi độ dài khác nhau.
- `num_workers=0`: nạp dữ liệu trong tiến trình chính, dễ gỡ lỗi; giá trị lớn hơn dùng các worker subprocess và cần đo thực tế.
- `drop_last=True`: bỏ batch cuối không đủ kích thước; hữu ích trong một số thiết lập nhưng có thể làm mất mẫu hiếm, đặc biệt nếu không xáo trộn đúng.

Khi cung cấp **`batch_sampler` tùy biến**, không truyền đồng thời `batch_size`, `shuffle`, `sampler` hoặc `drop_last` vào `DataLoader`. Nếu dùng **`sampler`**, không dùng thêm `shuffle`. Đây là hợp đồng API cần tuân thủ, không chỉ là quy ước phong cách.

## 3. Ví dụ hoàn chỉnh: padding và mask cho văn bản

### 3.1. Dataset lưu mỗi chuỗi với độ dài thật

Giả sử bài toán phân loại chuỗi thành 2 lớp. Token ID **0** được dành riêng cho padding; các token thật có ID từ 1 trở lên. Ví dụ tự chứa dưới đây chạy trên CPU và không yêu cầu tải dữ liệu ngoài.

```python
import torch
from torch.utils.data import Dataset, DataLoader
from torch.nn.utils.rnn import pad_sequence

PAD_ID = 0


class TokenDataset(Dataset):
    def __init__(self, examples):
        if not examples:
            raise ValueError("Dataset không được rỗng")
        self.examples = examples
        self.lengths = []
        for example in examples:
            n = len(example["tokens"])
            if n <= 0:
                raise ValueError("Ví dụ này yêu cầu mỗi chuỗi có >= 1 token")
            self.lengths.append(n)

    def __len__(self):
        return len(self.examples)

    def __getitem__(self, index):
        example = self.examples[index]
        return {
            "sample_id": example["sample_id"],
            "tokens": torch.tensor(example["tokens"], dtype=torch.long),
            "length": self.lengths[index],
            "label": int(example["label"]),
        }


def collate_tokens(samples):
    token_list = [sample["tokens"] for sample in samples]
    tokens = pad_sequence(
        token_list, batch_first=True, padding_value=PAD_ID
    )  # [B, L_max]

    lengths = torch.tensor(
        [sample["length"] for sample in samples], dtype=torch.long
    )  # [B]
    valid_mask = (
        torch.arange(tokens.size(1)).unsqueeze(0) < lengths.unsqueeze(1)
    )  # [B, L_max], bool
    labels = torch.tensor(
        [sample["label"] for sample in samples], dtype=torch.long
    )  # [B] cho tác vụ phân loại cả chuỗi

    return {
        "sample_ids": [sample["sample_id"] for sample in samples],
        "tokens": tokens,
        "lengths": lengths,
        "valid_mask": valid_mask,
        "labels": labels,
    }


examples = [
    {"sample_id": "A", "tokens": [2, 3, 4], "label": 1},
    {"sample_id": "B", "tokens": [5], "label": 0},
    {"sample_id": "C", "tokens": [6, 7, 8, 9], "label": 1},
]
dataset = TokenDataset(examples)
loader = DataLoader(
    dataset,
    batch_size=3,
    shuffle=False,  # Để hiển thị kết quả theo thứ tự A, B, C
    collate_fn=collate_tokens,
    num_workers=0,
)

batch = next(iter(loader))
print(batch["tokens"].tolist())
# [[2, 3, 4, 0], [5, 0, 0, 0], [6, 7, 8, 9]]
print(batch["lengths"].tolist())  # [3, 1, 4]
print(batch["valid_mask"].tolist())
# [[True, True, True, False],
#  [True, False, False, False],
#  [True, True, True, True]]
print(batch["labels"].tolist())   # [1, 0, 1]
```

**Vì sao cần cả `lengths` lẫn `valid_mask`?** Độ dài gốc đủ để tạo mask và phù hợp với nhiều API xử lý chuỗi; mask đã tính sẵn giúp model dùng trực tiếp và tránh đoán số token thật bằng một điều kiện không được bảo đảm. Cả hai phải thống nhất với quy tắc pad.

Trong ví dụ này, `PAD_ID=0` và mọi token thật đều khác 0. Với âm thanh hoặc chuỗi thời gian, **giá trị 0 có thể là tín hiệu thật**, nên không được suy ra mask đơn giản từ phép so sánh `x != 0`; cần dùng độ dài/metadata gốc hoặc mask thiếu dữ liệu riêng.

### 3.2. Dùng mask trong phép tính mô hình

Xét một baseline phân loại chuỗi bằng trung bình embedding trên token hợp lệ:

```python
import torch.nn as nn
import torch.nn.functional as F


class MeanPoolClassifier(nn.Module):
    def __init__(self, vocab_size=16, embedding_dim=8, num_classes=2):
        super().__init__()
        self.embedding = nn.Embedding(
            vocab_size, embedding_dim, padding_idx=PAD_ID
        )
        self.head = nn.Linear(embedding_dim, num_classes)

    def forward(self, tokens, valid_mask):
        x = self.embedding(tokens)         # [B, L, D]
        m = valid_mask.unsqueeze(-1)       # [B, L, 1]
        summed = (x * m).sum(dim=1)        # [B, D]
        counts = m.sum(dim=1).clamp_min(1) # [B, 1]
        pooled = summed / counts
        return self.head(pooled)           # [B, num_classes]


model = MeanPoolClassifier()
logits = model(batch["tokens"], batch["valid_mask"])
loss = F.cross_entropy(logits, batch["labels"])
loss.backward()

print(logits.shape)  # torch.Size([3, 2])
```

Ở tác vụ **phân loại cả chuỗi**, `labels` có shape `[B]` nên loss tính trên một nhãn của mỗi mẫu; mask dùng để không lấy trung bình trên padding. Với tác vụ **gán nhãn từng token**, target thường có shape `[B, L]` và chính loss phải bỏ qua các vị trí được pad.

Ví dụ nguyên tắc loss mức token:

```python
# Giả sử:
# token_logits: [B, L, C] - điểm dự đoán cho mỗi token
# token_targets: [B, L] - nhãn thật, vị trí pad = -100

criterion = nn.CrossEntropyLoss(ignore_index=-100)
token_loss = criterion(
    token_logits.transpose(1, 2),  # [B, C, L]
    token_targets,                 # [B, L]
)
```

Đây là **đoạn minh họa cho tác vụ khác**: `token_logits` và `token_targets` phải được tạo từ mô hình và collate tương ứng; chúng không phải các biến có sẵn của ví dụ phân loại chuỗi ở trên. Nếu mọi target trong batch đều bị ignore, một số cách tính trung bình loss có thể không có mẫu hợp lệ và cần xử lý trước.

### 3.3. Mask không có cùng quy ước ở mọi API

Trong bài, `valid_mask=True` nghĩa là **vị trí thật**. Tuy nhiên, một số API attention (ví dụ `key_padding_mask` của các module nhất định) sử dụng `True` để biểu thị **vị trí phải bỏ qua**. Khi đó phải chuyển theo đúng hợp đồng API:

```python
key_padding_mask = ~batch["valid_mask"]
# True tại vị trí padding theo quy ước key_padding_mask
```

Hãy đọc ý nghĩa và shape mask của **API cụ thể đang gọi**. Đảo mask sai có thể làm mô hình tập trung vào padding hoặc nhận toàn bộ logits không hợp lệ mà vẫn không báo lỗi cú pháp.

## 4. Các chiến lược tạo batch

### 4.1. Fixed batch size

`DataLoader(..., batch_size=32, shuffle=True)` cố định tối đa 32 mẫu/batch. Ưu điểm là đơn giản và số mẫu tương đối ổn định, phù hợp ảnh kích thước chuẩn hoặc chuỗi có độ dài tương tự. Nhược điểm: một chuỗi dài bất thường buộc cả batch pad theo độ dài đó, dễ tràn bộ nhớ.

### 4.2. Bucket theo độ dài

**Bucketing** đưa các mẫu có độ dài gần nhau vào cùng nhóm trước khi lập batch. Mục tiêu giảm padding và ổn định chi phí mỗi bước.

Ví dụ tám chuỗi có độ dài:

```text
[4, 45, 6, 48, 5, 50, 7, 52]
```

Nếu dùng batch size 4 và ghép theo thứ tự trên, hai batch có độ dài đệm lớn nhất gần 48 và 52. Nếu nhóm `[4, 5, 6, 7]` và `[45, 48, 50, 52]`, số vị trí đệm giảm đáng kể.

Tuy nhiên **sort toàn bộ dữ liệu theo độ dài rồi giữ nguyên thứ tự trong mọi epoch** có thể gây thiên lệch trình tự tối ưu và làm các batch không đủ đa dạng. Cách thực hành thường là shuffle, chia thành **bucket cỡ vừa**, sort trong mỗi bucket và xáo thứ tự các batch theo epoch.

### 4.3. Batch theo ngân sách token

Đối với chuỗi dài ngắn chênh lệch, cố định số **mẫu** trong batch có thể kém hiệu quả. Một cách khác là đặt giới hạn cho số vị trí sau padding:

$$
\operatorname{padded\_positions}
= B \times L_{\max} \le M,
$$

trong đó:

- `B` là số mẫu hiện có trong batch;
- `L_{\max}` là độ dài lớn nhất của các mẫu trong batch;
- `M` là ngân sách số vị trí sau padding.

Ví dụ với `M = 64`, có thể ghép 8 chuỗi dài 8 hoặc 2 chuỗi dài 32. Chi phí thực tế vẫn tùy kiến trúc và lớp mô hình. Với self-attention đầy đủ triển khai theo ma trận, có thành phần chi phí liên quan `B \times L_{\max}^2`; **giới hạn `B×L` không phải bảo đảm sẽ không hết bộ nhớ**. Cần đo peak memory, kể cả các tensor trung gian và activation khi backward.

| Chiến lược | Quy tắc | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| Fixed sample count | Tối đa `B` mẫu | Dễ theo dõi, cấu hình đơn giản | Pad nhiều khi độ dài biến động lớn |
| Length bucket + fixed count | Mỗi batch nhiều mẫu gần chiều dài | Ít padding hơn | Batch dài vẫn có thể quá lớn |
| Length bucket + token budget | Giới hạn `B × L_max` hoặc tiêu chí chi phí | Ổn định hơn về số vị trí đã pad | Số mẫu/batch thay đổi; scheduler và chuẩn hóa loss cần xem xét |
| Bucket theo hình dạng ảnh | Ghép ảnh tỷ lệ khung hình gần nhau | Giảm pad không gian | Cần đồng bộ nhãn/box/mask |
| Graph batching | Gộp các đồ thị không liên thông hoặc dùng sampling | Tránh pad nút/cạnh toàn cục khi phù hợp | Cần kiểm soát số nút, cạnh, hàng xóm và tài nguyên |

## 5. Xây dựng `BatchSampler` theo ngân sách token

Ví dụ sau minh họa sampler cho **map-style dataset**. Sampler:

1. Xáo trộn index theo seed và epoch.
2. Chia index thành các bucket hữu hạn.
3. Sắp theo độ dài **trong từng bucket** để giảm padding.
4. Gom index tới khi thêm mẫu nữa sẽ vượt ngân sách vị trí đã pad hoặc giới hạn số mẫu.
5. Xáo trộn thứ tự các batch trước khi trả cho `DataLoader`.

```python
import random
from torch.utils.data import Sampler, DataLoader


class LengthBucketBatchSampler(Sampler[list[int]]):
    def __init__(
        self,
        lengths,
        max_tokens: int,
        max_batch_size: int = 32,
        bucket_size: int = 128,
        seed: int = 42,
    ):
        self.lengths = list(lengths)
        if not self.lengths:
            raise ValueError("lengths không được rỗng")
        if min(max_tokens, max_batch_size, bucket_size) <= 0:
            raise ValueError("Các giới hạn phải dương")
        if any(n <= 0 or n > max_tokens for n in self.lengths):
            raise ValueError(
                "Mỗi chuỗi phải dài từ 1 đến max_tokens; "
                "hãy cắt/chia mẫu quá dài trước khi lập batch"
            )

        self.max_tokens = max_tokens
        self.max_batch_size = max_batch_size
        self.bucket_size = bucket_size
        self.seed = seed
        self.epoch = 0

    def set_epoch(self, epoch: int):
        self.epoch = epoch

    def _build_batches(self):
        rng = random.Random(self.seed + self.epoch)
        indices = list(range(len(self.lengths)))
        rng.shuffle(indices)
        batches = []

        for start in range(0, len(indices), self.bucket_size):
            group = indices[start:start + self.bucket_size]
            group.sort(key=lambda idx: self.lengths[idx])
            current = []
            current_max_len = 0

            for idx in group:
                proposed_max = max(current_max_len, self.lengths[idx])
                would_exceed = (
                    proposed_max * (len(current) + 1) > self.max_tokens
                    or len(current) + 1 > self.max_batch_size
                )
                if current and would_exceed:
                    batches.append(current)
                    current = []
                    current_max_len = 0

                current.append(idx)
                current_max_len = max(current_max_len, self.lengths[idx])

            if current:
                batches.append(current)

        rng.shuffle(batches)
        return batches

    def __iter__(self):
        yield from self._build_batches()

    def __len__(self):
        # Đơn giản, chính xác theo epoch; trên dataset lớn nên cache.
        return len(self._build_batches())


batch_sampler = LengthBucketBatchSampler(
    lengths=dataset.lengths,
    max_tokens=8,
    max_batch_size=3,
    bucket_size=6,
    seed=42,
)
train_loader = DataLoader(
    dataset,
    batch_sampler=batch_sampler,  # Không truyền batch_size/shuffle/drop_last
    collate_fn=collate_tokens,
    num_workers=0,
)

for epoch in range(2):
    batch_sampler.set_epoch(epoch)
    for b in train_loader:
        padded_positions = b["tokens"].numel()
        assert padded_positions <= 8
        print(epoch, b["sample_ids"], tuple(b["tokens"].shape))
```

Trong ví dụ này, `dataset` và `collate_tokens` là các đối tượng đã định nghĩa ở mục 3. Sampler bảo đảm mọi mẫu có mặt đúng **một lần mỗi epoch** khi chạy một tiến trình, không loại bỏ mẫu nào, và mọi batch thỏa mãn ngân sách tính theo `B × L_max`. Quy tắc **không cho mẫu dài hơn `max_tokens`** khiến lỗi xuất hiện sớm thay vì âm thầm tạo batch vượt ngân sách.

**Các giới hạn có chủ đích của ví dụ:**

- Đây là sampler minh họa, chưa có cơ chế chia index theo GPU/rank trong huấn luyện phân tán.
- `__len__` phải dựng danh sách batch để tính số lượng, nên có chi phí trên tập rất lớn; có thể cache theo epoch khi triển khai.
- Bucket cỡ nhỏ, batch gần độ dài và shuffle vẫn có thể thay đổi thành phần batch, ảnh hưởng variance gradient; cần đo cả chất lượng, không chỉ throughput.
- Nếu phân phối độ dài quá lệch, giới hạn bằng số vị trí pad chưa phản ánh đầy đủ lượng bộ nhớ của attention, ảnh nhiều chiều hoặc đồ thị.
- Các mẫu dài hơn giới hạn cần chính sách **cắt có kiểm soát, chia cửa sổ, sampling hoặc tách riêng**, kèm kiểm tra xem nhãn/ý nghĩa có bị thay đổi không.

## 6. Padding, masking và xử lý loss theo từng tác vụ

### 6.1. Phân loại chuỗi và gán nhãn token khác nhau

| Tác vụ | Đầu vào sau collate | Target | Xử lý vùng pad |
| --- | --- | --- | --- |
| Phân loại câu / âm thanh | `[B,L]` token hoặc `[B,T,F]` đặc trưng | `[B]` | Model dùng mask/pooling, loss mức mẫu |
| Gán nhãn token (NER, POS) | `[B,L]` | `[B,L]` | Pad nhãn bằng `ignore_index` và bỏ pad khi tính metric |
| Dự báo chuỗi thời gian | `[B,T,F]` | `[B,H,C]` hoặc dạng phù hợp | Mask thời điểm thiếu/không quan sát; không nhầm padding với giá trị 0 |
| Phân đoạn ảnh | `[B,C,H,W]` | `[B,H,W]` | Pad ảnh và mask mục tiêu; nhãn pad phải bị loại khỏi loss |
| Dự báo trên đồ thị | Batch node/edge với chỉ số đồ thị | Nhãn node, edge hoặc graph | Duy trì ánh xạ node→graph; chỉ số phải được offset đúng |

Với loss tính theo token, có thể tính tổng loss trên token hợp lệ rồi chia cho **tổng token hợp lệ** trong batch. Với loss tính theo mẫu, thường cần chia theo **số mẫu**. Hai chiến lược có trọng số khác nhau: một chuỗi dài sẽ đóng góp nhiều hơn nếu loss trung bình theo token. Hãy quyết định theo đơn vị mục tiêu thật sự và giữ nhất quán giữa các lần thử nghiệm.

Ví dụ masked regression cho chuỗi có số quan sát khác nhau:

```python
# predictions, targets: [B, T, F]
# observed_mask: [B, T, F], True ở giá trị thật cần tính loss
# Thay giá trị tại vị trí thiếu trước khi tính toán để tránh NaN * 0.
safe_predictions = torch.where(
    observed_mask, predictions, torch.zeros_like(predictions)
)
safe_targets = torch.where(
    observed_mask, targets, torch.zeros_like(targets)
)
per_value_error = (safe_predictions - safe_targets).square()
valid = observed_mask.to(per_value_error.dtype)
denom = valid.sum()

if denom.item() == 0:
    raise ValueError("Batch không có giá trị quan sát hợp lệ")

masked_mse = (per_value_error * valid).sum() / denom
```

Đoạn này giả định `predictions`, `targets` và `observed_mask` đã được tạo cùng shape, với mask kiểu boolean. Dùng `torch.where` để thay giá trị trước khi trừ còn tránh lỗi `NaN × 0` khi dữ liệu thiếu được biểu diễn bằng NaN. Trong một hệ thống dự báo, mask của **vùng thiếu dữ liệu thật** và mask của **vùng padding do batch** có thể là hai khái niệm khác nhau; chỉ lấy giao của các vùng được phép chấm điểm.

### 6.2. Packed sequence cho mạng hồi quy

Với một số RNN/GRU/LSTM, có thể sử dụng `pack_padded_sequence` để mô tả các độ dài thật thay vì cho mạng chạy trên toàn bộ phần pad:

```python
from torch.nn.utils.rnn import (
    pack_padded_sequence,
    pad_packed_sequence,
)
import torch.nn as nn

# features: [B, T, D], lengths: [B], tất cả lengths > 0
packed = pack_padded_sequence(
    features,
    lengths.cpu(),  # lengths Tensor phải ở CPU
    batch_first=True,
    enforce_sorted=False,
)

gru = nn.GRU(input_size=features.size(-1), hidden_size=16, batch_first=True)
packed_output, hidden = gru(packed)
unpacked, restored_lengths = pad_packed_sequence(
    packed_output, batch_first=True
)
```

Đây là trích đoạn cần có sẵn `features` và `lengths` hợp lệ. `enforce_sorted=False` cho phép đầu vào chưa sắp theo độ dài giảm dần. Không nên áp dụng packed sequence máy móc vào Transformer hoặc CNN; với các mô hình đó, masking và kernel thích hợp thường quan trọng hơn.

### 6.3. Giá trị pad và mask ở ảnh, âm thanh, chuỗi thời gian

- **Ảnh kích thước khác nhau:** chọn resize/crop nếu giữ được nhãn; nếu pad theo chiều cao/rộng, tạo **spatial validity mask**. Với detection, phải cập nhật tọa độ box khi resize/letterbox và giữ nguyên liên hệ box–ảnh. Với segmentation, pad nhãn bằng giá trị `ignore_index` tương ứng.
- **Âm thanh:** pad waveform theo số sample hoặc pad mel-spectrogram theo số frame. Cần thống nhất sample rate, hop length, cách chuẩn hóa và cách chuyển từ độ dài waveform sang số frame; không suy ra số frame chỉ bằng phép chia không kiểm chứng.
- **Văn bản:** pad token ID, giữ attention mask và có thể cần position ID tùy model. Khi dùng tokenizer có `pad_token_id` khác 0 hoặc pad bên trái, phải tôn trọng quy ước tokenizer/model.
- **Chuỗi thời gian:** phân biệt padding với missing value; lưu timestamp và độ dài quan sát. Chuẩn hóa phải fit trên train, không dùng thông tin của validation/test hoặc tương lai.
- **Đồ thị:** nhiều thư viện graph hỗ trợ **disjoint union batching**, tức ghép các đồ thị bằng cách offset index nút và giữ mảng chỉ ra mỗi nút thuộc graph nào. Với graph batching dạng này, thường không cần pad mọi đồ thị lên cùng số nút. Cần kiểm tra tổng số nút/cạnh và độ tăng lân cận.

## 7. Sampler và tính đại diện của dữ liệu

### 7.1. Random, sequential và weighted sampling

| Sampler | Khi hữu ích | Điều cần thận trọng |
| --- | --- | --- |
| `SequentialSampler` | Đánh giá lặp lại, giữ thứ tự dữ liệu gốc | Không tạo ngẫu nhiên cho train |
| `RandomSampler` | Train thông thường cần xáo mẫu | Không khắc phục nhãn sai hay dữ liệu lệch nguồn |
| `WeightedRandomSampler` | Lấy mẫu xác suất khác nhau, ví dụ tăng cơ hội lớp hiếm | Trọng số áp dụng **theo mẫu**, có thể lặp/thiếu mẫu, làm thay phân phối huấn luyện |
| `BatchSampler` theo bucket | Giảm padding trên dữ liệu biến độ dài | Có thể thay đổi độ đa dạng của batch |
| Sampler theo nhóm | Tôn trọng nhóm sản phẩm, người nói hoặc bệnh nhân | Không thay thế nguyên tắc tách train/test |
| Sampler phân tán | Chia công việc giữa nhiều rank/GPU | Có thể thêm/lặp hoặc bỏ index tùy cấu hình |

Với tập dữ liệu mất cân bằng, một lựa chọn là tăng xác suất lấy mẫu của lớp hiếm. Nhưng điều này không tự động sửa chất lượng nhãn hoặc bổ sung các tình huống hiếm chưa được thu thập. Khi sampler lấy mẫu **có hoàn lại**, một mẫu có thể xuất hiện nhiều lần và mẫu khác có thể không xuất hiện trong một epoch.

Nếu muốn đánh giá trên phân phối triển khai, **không áp dụng oversampling của train lên tập validation/test**. Nếu validation/test được lấy mẫu không đại diện vì lý do nghiên cứu, phải khai báo rõ giao thức và cách ước lượng lại metric, tránh coi chỉ số là hiệu năng trên phân phối thực tế.

### 7.2. Giữ thứ tự nhãn khi sắp theo độ dài

Một lỗi nguy hiểm: sắp xếp `tokens` theo độ dài nhưng không sắp xếp đồng thời `labels`, `sample_id`, các metadata hoặc target khác. Khi đó model vẫn train mà **dữ liệu và nhãn đã lệch nhau**.

Cách an toàn là biểu diễn mỗi ví dụ như một **đối tượng mẫu hoàn chỉnh**, để sampler trả **index** và `collate_fn` nhận nguyên danh sách đối tượng đã được chọn. Khi cần sort bên trong collate, hãy sort cả đối tượng mẫu trước khi tách trường:

```python
def sort_samples_together(samples):
    ordered = sorted(
        samples,
        key=lambda sample: sample["length"],
        reverse=True,
    )
    return ordered  # Giữ tokens, label, ID và metadata cùng một mẫu
```

Nếu dự đoán được trả theo thứ tự sau sort nhưng báo cáo phải theo thứ tự trước sort, cần giữ ID hoặc ánh xạ để khôi phục đúng tương ứng.

## 8. Batch động ảnh hưởng tối ưu hóa như thế nào?

Đổi từ 32 mẫu/batch cố định sang ngân sách token khiến số mẫu trên mỗi bước thay đổi. Điều đó có thể ảnh hưởng:

1. **Tỷ trọng mẫu:** Nếu loss mặc định `mean` trên các token, mỗi bước với ít token có thể mang trọng số giống bước nhiều token khi optimizer cập nhật. Cần xác định đơn vị mục tiêu là token, mẫu hay chuỗi.
2. **Gradient noise:** Mức biến động gradient phụ thuộc số mẫu và độ tương quan của chúng. Batch có số mẫu khác nhau không bảo đảm độ nhiễu tối ưu hóa không đổi.
3. **Gradient accumulation:** Gộp nhiều bước vi mô để đạt ngân sách hiệu dụng mong muốn phải cân nhắc chuẩn hóa theo số token/mẫu thực tế; chia đều loss cho số micro-batch có kích thước khác nhau không hoàn toàn tương đương lấy trung bình trên tất cả token/mẫu.
4. **Lịch learning rate:** Số optimizer step/epoch có thể thay đổi khi thay sampler; scheduler theo bước cần được cấu hình/ghi log theo số bước thực.
5. **BatchNorm:** Thống kê theo batch có thể bất ổn khi batch vật lý quá nhỏ hoặc độ dài biến đổi; một số kiến trúc dùng LayerNorm/GroupNorm vì tính chất khác.
6. **Đánh giá:** Không trung bình mù quáng `accuracy` của các batch nếu batch có kích thước khác nhau; dùng tổng số dự đoán đúng chia tổng số mẫu, hoặc tổng loss hợp lệ chia tổng đơn vị được đo.

Ví dụ accuracy:

```python
total_correct = 0
total_examples = 0

for batch in validation_loader:
    # preds, labels có shape [B] và đã cùng thứ tự mẫu.
    preds = predict(batch)
    labels = batch["labels"]
    total_correct += (preds == labels).sum().item()
    total_examples += labels.numel()

accuracy = total_correct / total_examples
```

Đây là mã minh họa về **cách tổng hợp metric**, cần có các đối tượng `validation_loader` và `predict` của ứng dụng. Trong hệ thống phân tán, phải tổng hợp tử số và mẫu số trên các rank và xét các mẫu có thể bị lặp do sharding.

## 9. Nạp dữ liệu hiệu quả mà vẫn đúng

### 9.1. Xác định điểm nghẽn

Độ trễ một bước huấn luyện có thể bị chi phối bởi đọc file/giải mã, transform CPU, collation, truyền CPU→GPU hoặc chính phép tính trên GPU. Không nên mặc định rằng tăng `num_workers` luôn nhanh hơn.

Các chỉ số nên đo:

| Chỉ số | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| Batch/giây, mẫu/giây | Thông lượng nạp và xử lý | So ở cùng phần cứng/khối lượng công việc |
| Token/giây hoặc vị trí/giây | Thông lượng theo đơn vị dữ liệu | Phân biệt token thật với token pad |
| Padding ratio | `1 - \frac{\sum_i L_i}{B L_{\max}}` | Càng cao càng lãng phí vị trí trong tensor |
| Peak CPU/GPU memory | Đỉnh tài nguyên | Kiểm tra nguy cơ OOM và copy bất ngờ |
| Data wait time | Thời gian optimizer chờ batch | Gợi ý bottleneck phía nạp/transform |
| p50/p95 độ trễ batch | Biến thiên giữa các batch | Phát hiện batch dài bất thường hoặc I/O chậm |
| Metric theo tập kiểm thử | Chất lượng sau thay pipeline | Tối ưu tốc độ không được làm sai dữ liệu |

Một cách đo padding ratio trên batch token:

```python
valid_positions = int(batch["valid_mask"].sum().item())
all_positions = batch["tokens"].numel()
padding_ratio = 1.0 - valid_positions / all_positions
print(f"Padding ratio: {padding_ratio:.1%}")
```

Trên dữ liệu đã pad theo chiều không gian hoặc trên graph batching, cần điều chỉnh định nghĩa “vị trí hợp lệ” theo đơn vị tiêu thụ tài nguyên.

### 9.2. Cấu hình `DataLoader` theo môi trường

```python
loader = DataLoader(
    dataset,
    batch_size=16,
    shuffle=True,
    collate_fn=collate_tokens,
    num_workers=4,
    pin_memory=True,
    persistent_workers=True,
)
```

Đây là **cấu hình để thử nghiệm khi thiết bị và hệ thống hỗ trợ**, không phải khuyến nghị mặc định cho mọi máy:

- `num_workers` là số tiến trình nạp dữ liệu; giá trị tốt nhất phụ thuộc CPU, ổ đĩa, RAM, chi phí giải mã và cơ chế tạo subprocess.
- `pin_memory=True` thường hữu ích khi chuyển tensor CPU sang CUDA; muốn tận dụng chuyển không đồng bộ có thể dùng `tensor.to("cuda", non_blocking=True)` với điều kiện phù hợp. Không mặc định sẽ tăng tốc cho CPU-only.
- `persistent_workers=True` giữ worker sống qua nhiều epoch khi `num_workers>0`, giảm chi phí khởi tạo nhưng duy trì tài nguyên và trạng thái trong worker.
- `prefetch_factor` có thể điều chỉnh khi `num_workers>0`; prefetch quá nhiều batch lớn cũng làm tăng sử dụng RAM.
- Trên nền tảng khởi tạo worker bằng `spawn` (thường gặp trên Windows), nên định nghĩa `Dataset` và `collate_fn` ở cấp module, dùng bảo vệ `if __name__ == "__main__":` ở entrypoint; tránh lambda hoặc closure không pickle được.

Khi benchmark GPU, thao tác CUDA thường bất đồng bộ. Dùng công cụ profiler hoặc đồng bộ thích hợp khi đo thời gian, đo sau giai đoạn warm-up và phân biệt thời gian DataLoader với thời gian tính toán.

### 9.3. Seed và augmentation theo worker

Để so sánh thí nghiệm, cần ghi seed của sampler, seed chia dữ liệu, cách đặt seed cho các thư viện dùng trong augmentation và phiên bản framework. PyTorch cấp seed cho worker; nếu dùng NumPy hoặc thư viện ngẫu nhiên khác trong worker, cần kiểm soát chúng phù hợp với cách worker được khởi tạo.

**Reproducibility** không bảo đảm tuyệt đối: thứ tự nạp dữ liệu, backend, thuật toán CUDA, phần cứng và phiên bản phần mềm có thể ảnh hưởng tính xác định. Nhưng lưu rõ `sampler.set_epoch(epoch)`, config và dataset manifest giúp kiểm tra vì sao hai lần chạy không giống nhau.

## 10. Huấn luyện phân tán và sampler

Với `DistributedDataParallel` (DDP), mỗi rank chạy trên một tiến trình và thường xử lý **một phần dữ liệu**. Nếu mỗi rank dùng cùng `RandomSampler` toàn bộ dataset mà không sharding, các GPU có thể liên tục học cùng mẫu, lãng phí công và làm sai cách đếm epoch.

Ví dụ nền tảng cho fixed batch size:

```python
from torch.utils.data import DataLoader
from torch.utils.data.distributed import DistributedSampler

# Giả định process group đã khởi tạo, train_dataset là map-style Dataset.
sampler = DistributedSampler(train_dataset, shuffle=True, seed=42)
train_loader = DataLoader(
    train_dataset,
    batch_size=16,
    sampler=sampler,  # Không thêm shuffle=True
    collate_fn=collate_tokens,
)

for epoch in range(num_epochs):
    sampler.set_epoch(epoch)
    train_one_epoch(train_loader)
```

Các biến `train_dataset`, `num_epochs` và `train_one_epoch` do ứng dụng cung cấp; đoạn này chỉ minh họa **phần sampler của DDP**, chưa bao gồm khởi tạo process group và đồng bộ model.

**Lưu ý quan trọng:**

- `DistributedSampler` có thể **lặp thêm một số index** khi cần chia đều số mẫu cho các rank nếu không dùng `drop_last`; hoặc bỏ phần dư nếu dùng `drop_last=True`. Báo cáo số mẫu cần xử lý đúng, đặc biệt ở tập đánh giá.
- `set_epoch(epoch)` cần gọi trước khi tạo iterator cho epoch mới để thứ tự shuffle thay đổi theo epoch.
- **Không gắn trực tiếp** `DistributedSampler` vào cùng `DataLoader` với `batch_sampler` tùy biến ở mục 5: hai cách cấu hình này xung đột.
- Nếu muốn cả **DDP và token-budget batching**, cần sampler thiết kế **sharding theo rank trước khi bucket**, đồng bộ chính sách số batch/step giữa các rank và xử lý chênh lệch batch để tránh rank chạy lệch bước. Đó là phần mở rộng riêng; sampler ví dụ mục 5 chỉ dùng cho một tiến trình.
- Khi báo cáo metric DDP, tổng hợp số đếm/tổng loss với mẫu số đúng và xử lý các index đánh giá bị lặp nếu có; không lấy trung bình không trọng số các metric của từng GPU.

## 11. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân điển hình | Cách xử lý |
| --- | --- | --- |
| `stack expects each tensor to be equal size` | `default_collate` gặp tensor khác độ dài | Viết `collate_fn` pad/pack hoặc dùng batching thích hợp |
| GPU OOM chỉ ở một số batch | Chuỗi/ảnh/đồ thị dài hoặc lớn bất thường | Kiểm tra phân phối kích thước, bucket, token budget, giới hạn tối đa |
| Loss giảm nhưng mô hình dự đoán kém | Padding đi vào pooling/loss hoặc mask bị đảo | Kiểm tra `valid_mask`, target pad và số đơn vị hợp lệ |
| Shape đúng mà nhãn sai | Sort dữ liệu nhưng không sort label/ID theo | Giữ các trường trong cùng đối tượng mẫu khi sort |
| Metric validation khác thường | Oversampling hoặc augmentation train áp dụng vào val | Tách sampler và transform theo split |
| Epoch có số bước thay đổi bất ngờ | Dynamic batching, `drop_last` hoặc sampler không xác định | Log số batch, số mẫu, token, seed và chính sách bucket |
| Huấn luyện nhiều GPU không tăng hiệu quả | Mỗi rank đọc cùng mẫu hoặc chờ nhau do số step lệch | Shard đúng theo rank, đồng bộ chính sách batch |
| Dữ liệu stream bị lặp với nhiều worker | `IterableDataset` không shard giữa worker | Dùng `get_worker_info()` và chia stream theo worker |
| Tăng `num_workers` nhưng chậm hơn | Chi phí spawn/pickle/I/O, tranh chấp CPU/RAM | Benchmark các mức worker, cache hợp lý, profiler |
| Tính độ dài bằng `(x != 0).sum()` sai | Số 0 có thể là giá trị thật | Mang độ dài/validity mask từ metadata ban đầu |
| Accuracy được tính trung bình theo batch | Batch có kích thước biến đổi | Tổng hợp theo số mẫu/token hợp lệ |
| `len(loader)` không đúng số cập nhật dự kiến | Custom sampler/`IterableDataset` hoặc batch cuối | Đo trực tiếp steps mỗi epoch, kiểm tra `__len__` và quy tắc drop |

Một **checklist** ngắn trước huấn luyện:

```python
# Kiểm tra trên một batch từ DataLoader phân loại chuỗi.
b = next(iter(loader))
B, L = b["tokens"].shape

assert B == len(b["sample_ids"])
assert b["labels"].shape == (B,)
assert b["lengths"].shape == (B,)
assert b["valid_mask"].shape == (B, L)
assert b["valid_mask"].dtype == torch.bool
assert torch.equal(
    b["valid_mask"].sum(dim=1),
    b["lengths"],
)
assert not bool((b["lengths"] <= 0).any())
```

Phần kiểm tra này dựa trên `loader` và `torch` ở mục 3. Trong dự án thực tế, nên bổ sung kiểm tra nhãn hợp lệ, dải giá trị token, số lớp, ID mẫu, việc không có mẫu chung giữa các split và tính tương thích với input của model.

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tính mức lãng phí padding

Một batch có độ dài `[4, 8, 12, 16]`. Nếu pad bên phải tới độ dài lớn nhất:

1. Tensor có bao nhiêu vị trí?
2. Có bao nhiêu token thật, bao nhiêu token pad?
3. Padding ratio là bao nhiêu?
4. Nếu nhóm lại thành hai batch `[4,8]` và `[12,16]`, tổng vị trí pad giảm còn bao nhiêu? Nêu giả định khi so sánh.

### Bài 2 — Lỗi khi ghép chuỗi

Người học viết:

```python
samples = [torch.tensor([1, 2]), torch.tensor([3, 4, 5])]
batch = torch.stack(samples)
```

Hãy giải thích lỗi, đưa ra cách thay bằng `pad_sequence` và tạo một boolean mask cho hai độ dài tương ứng.

### Bài 3 — Lựa chọn sampler

Tập train có 90% mẫu thuộc lớp A và 10% thuộc lớp B; validation/test được thu theo tỷ lệ triển khai thực tế. Hãy đề xuất khi nào nên thử weighted sampling, những giới hạn của nó và vì sao không thể thay sampler của validation/test bằng cùng cơ chế oversampling rồi công bố accuracy như trên phân phối thực.

### Bài 4 — Token budget

Cho bốn độ dài `[5, 6, 20, 21]` và giới hạn `M=42` vị trí pad mỗi batch. Nếu có thể reorder, hãy đề xuất cách nhóm batch hợp lệ để giảm padding. Tính `B×L_max` cho từng batch. Thảo luận vì sao một giới hạn token không đủ bảo đảm an toàn bộ nhớ cho self-attention đầy đủ.

### Bài 5 — Kiểm tra huấn luyện phân tán

Một dataset có 101 mẫu được chia cho 2 GPU. Hãy giải thích vì sao `DistributedSampler(drop_last=False)` có thể lặp một index; điều gì cần làm khi tính metric cuối và vì sao cần `set_epoch`.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Batch ban đầu có `4×16=64` vị trí, `4+8+12+16=40` token thật, `24` vị trí pad, padding ratio `24/64 = 37,5%`. Sau khi nhóm: `2×8 + 2×16 = 48` vị trí, `8` pad. Hai cách có thể khác số bước cập nhật optimizer, nên chỉ kết luận về số vị trí được cấp phát khi dữ liệu/model không đổi.

**Bài 2:** `torch.stack` đòi các tensor có cùng shape. `pad_sequence(samples, batch_first=True, padding_value=0)` tạo `[[1,2,0],[3,4,5]]`. Mask hợp lệ là `[[True,True,False],[True,True,True]]`.

**Bài 3:** Weighted sampling có thể tăng cơ hội lớp B được học nhưng có thể lặp mẫu, gây quá khớp mẫu hiếm, và làm thay phân phối train. Đánh giá giữ giao thức độc lập phù hợp bối cảnh; có thể xem thêm recall/precision/F1 theo lớp và PR-AUC.

**Bài 4:** Ghép `[5,6]` tạo `2×6=12≤42`; ghép `[20,21]` tạo `2×21=42≤42`, tổng 54 vị trí pad cho 52 token thật. Attention đầy đủ có thành phần bậc hai theo độ dài; còn activation, optimizer và bộ nhớ thiết bị.

**Bài 5:** Để chia đều, sampler có thể bổ sung index lên tổng 102 mẫu, khiến một mẫu được xử lý lặp trong toàn bộ các rank. Cần loại trùng/đánh giá theo ID hoặc dùng chiến lược không lặp khi báo cáo metric; gọi `set_epoch` để shuffle thay đổi giữa các epoch.

</details>

## 13. Tài liệu tham khảo và bước tiếp theo

- [PyTorch — `torch.utils.data`](https://docs.pytorch.org/docs/stable/data.html): `Dataset`, `Sampler`, `BatchSampler`, `DataLoader`, worker và `DistributedSampler`.
- [PyTorch — `pad_sequence`](https://docs.pytorch.org/docs/stable/generated/torch.nn.utils.rnn.pad_sequence.html): cách pad tensor chuỗi khác độ dài.
- [PyTorch — `pack_padded_sequence`](https://docs.pytorch.org/docs/stable/generated/torch.nn.utils.rnn.pack_padded_sequence.html): biểu diễn sequence length trong RNN.

Các đường dẫn tham khảo là tài liệu API; khi triển khai cần đối chiếu với **phiên bản PyTorch đang dùng** vì giao diện và mặc định có thể thay đổi.

## Tổng kết

**Batch** là kết quả của nhiều quyết định liên tiếp: chọn đúng mẫu, nhóm mẫu hợp lý, pad hoặc pack có kiểm soát, giữ lại độ dài và mask, rồi tính loss/metric trên đúng đơn vị. **Sampler** quyết định phân phối và thứ tự index, **BatchSampler** quyết định thành phần mỗi batch, còn **`collate_fn`** quyết định cách biểu diễn batch cho mô hình.

Với dữ liệu biến kích thước, hãy bắt đầu bằng pipeline đúng và có thể kiểm tra bằng ví dụ nhỏ. Sau đó đo padding ratio, throughput, peak memory và chất lượng mô hình để chọn giữa fixed batching, bucketing hoặc token budget. Kết quả thực nghiệm chỉ đáng tin khi quy trình chia tập, sampling, mask, định nghĩa metric và điều kiện phần cứng được ghi rõ ràng và nhất quán.
