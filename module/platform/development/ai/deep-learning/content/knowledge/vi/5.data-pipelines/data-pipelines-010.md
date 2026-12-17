# Tối ưu nạp dữ liệu bằng cache, prefetch và xử lý song song

Một GPU mạnh không bảo đảm quá trình huấn luyện nhanh nếu mạng nơ-ron phải chờ dữ liệu. Một batch có thể mất thời gian để đọc từ ổ đĩa, giải mã ảnh hoặc âm thanh, phân đoạn văn bản, lấy mẫu hàng xóm đồ thị, áp dụng phép biến đổi, gom batch rồi sao chép sang GPU. Nếu những bước này chậm hơn khả năng xử lý của mô hình, GPU thường xuyên rơi vào trạng thái chờ. **Cache, prefetch và xử lý song song** là ba nhóm kỹ thuật chính để giảm thời gian chờ ấy.

Bài học thuộc chương **Dữ liệu và pipeline** của mô-đun **AI_DEEP_LEARNING**. Kiến thức ở đây giúp thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**; đồng thời bảo đảm việc so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu dựa trên kết quả thực nghiệm có đo lường rõ ràng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả các công đoạn từ nguồn dữ liệu đến tensor được mô hình xử lý và xác định nút nghẽn bằng số đo.
2. Phân biệt **cache** (tái sử dụng kết quả), **prefetch** (chuẩn bị sớm) và **xử lý song song** (thực hiện đồng thời nhiều việc).
3. Chọn tầng cache phù hợp, tính ngân sách bộ nhớ và tránh cache nhầm các phép augmentation ngẫu nhiên.
4. Điều chỉnh các tham số PyTorch `DataLoader` như `num_workers`, `prefetch_factor`, `persistent_workers` và `pin_memory`.
5. Đo thông lượng theo mẫu/giây, thời gian đến batch đầu tiên, thời gian chờ batch và hiệu quả huấn luyện đầu cuối.
6. Xử lý các vấn đề đặc thù của dữ liệu lớn, streaming, phân tán và các kiểu dữ liệu khác nhau.
7. Xây dựng thí nghiệm so sánh công bằng trước khi quyết định tối ưu pipeline.

## 2. Pipeline đưa dữ liệu đến mô hình

Một pipeline huấn luyện điển hình gồm:

```text
Nguồn dữ liệu
    │
    ├── HDD / SSD / object storage / database / stream
    ▼
Đọc dữ liệu, giải mã, giải nén
    │
    ▼
Tiền xử lý xác định (resize, tokenize, chuẩn hóa...)
    │
    ▼
Augmentation / lấy mẫu ngẫu nhiên (chỉ khi phù hợp)
    │
    ▼
Sampler ──> gom batch / pad / collate
    │
    ▼
Hàng đợi batch đã chuẩn bị (prefetch)
    │
    ▼
Bộ nhớ CPU ──> truyền CPU → GPU nếu có
    │
    ▼
Forward → loss → backward → optimizer
```

Các bước không bắt buộc thực hiện theo đúng một thứ tự duy nhất: chẳng hạn thao tác lấy chỉ số mẫu thường xảy ra **trước** khi đọc mẫu, và một số phép biến đổi có thể chạy trên GPU **sau** khi truyền dữ liệu. Sơ đồ mô tả những công đoạn cần quản lý, không phải hợp đồng thực thi cố định cho mọi framework.

### 2.1. Ba kỹ thuật giải quyết ba vấn đề khác nhau

| Kỹ thuật | Ý tưởng | Giảm chi phí nào? | Chi phí/đánh đổi |
|---|---|---|---|
| **Cache** | Giữ dữ liệu hoặc kết quả tiền xử lý đã tính để dùng lại | Đọc/giải mã/tính lại cùng nội dung | RAM/SSD, độ mới của dữ liệu, invalidation |
| **Prefetch** | Đọc và chuẩn bị batch tiếp theo khi batch hiện tại đang được xử lý | Thời gian mô hình phải chờ dữ liệu | Hàng đợi, bộ nhớ đệm, độ trễ khởi tạo |
| **Xử lý song song** | Chia việc đọc/giải mã/biến đổi cho nhiều worker | Thời gian xử lý trên đường tới batch | CPU, RAM, I/O, overhead điều phối |

Ba phương pháp có thể kết hợp, nhưng **không nên bật tối đa mọi tham số ngay từ đầu**. Nếu ổ đĩa đã đạt giới hạn băng thông, thêm worker có thể tăng tranh chấp I/O. Nếu tất cả dữ liệu đã nằm trong RAM và biến đổi rất nhẹ, multiprocessing có thể chậm hơn chạy trên tiến trình chính.

### 2.2. Mô hình thời gian đơn giản

Gọi:

- \(T_{\mathrm{read}}\): thời gian đọc/giải mã/tiền xử lý để tạo một batch.
- \(T_{\mathrm{copy}}\): thời gian truyền batch tới thiết bị tính toán.
- \(T_{\mathrm{compute}}\): thời gian forward, backward và cập nhật mô hình.

Nếu thực hiện tuần tự, mô hình gần đúng:

\[
T_{\mathrm{step,seq}}
\approx T_{\mathrm{read}}+T_{\mathrm{copy}}+T_{\mathrm{compute}}.
\]

Nếu các công đoạn có thể chồng lấp lý tưởng nhờ hàng đợi và phần cứng đủ khả năng:

\[
T_{\mathrm{step,ideal}}
\gtrsim
\max\{T_{\mathrm{read}},T_{\mathrm{copy}},T_{\mathrm{compute}}\}.
\]

Ví dụ giả định \(T_{\mathrm{read}}=50\) ms, \(T_{\mathrm{copy}}=10\) ms và \(T_{\mathrm{compute}}=80\) ms. Khi tuần tự mất xấp xỉ \(140\) ms/batch. Khi phần đọc và truyền đã được chuẩn bị/chồng lấp hoàn toàn với compute, giới hạn lý tưởng tiệm cận \(80\) ms/batch, tương ứng tối đa \(140/80=1{,}75\) lần so với trường hợp tuần tự. **Đây là giới hạn minh họa**, không phải dự báo tốc độ chắc chắn. Trên thực tế còn phụ thuộc thời gian khởi động, độ sâu hàng đợi, bus truyền dữ liệu và khả năng thực thi đồng thời của thiết bị.

**Nguyên tắc:** tăng tốc một công đoạn không làm toàn bộ quá trình nhanh hơn nếu công đoạn khác đã trở thành nút nghẽn.

## 3. Đo trước khi tối ưu

### 3.1. Ba loại số đo cần tách biệt

1. **Thông lượng đọc dữ liệu** (*loader throughput*): số mẫu hoặc batch được `DataLoader` tạo ra mỗi giây khi không tính huấn luyện. Nó phản ánh hiệu quả đọc/biến đổi/collate và overhead lấy batch.
2. **Thông lượng huấn luyện đầu cuối** (*end-to-end training throughput*): số mẫu được mạng xử lý mỗi giây, gồm đọc dữ liệu, truyền thiết bị, forward, backward và optimizer.
3. **Độ trễ batch**: thời gian đến batch đầu tiên (*time to first batch*) và thời gian chờ `next(iterator)` ở những batch tiếp theo.

Nếu chỉ đo loader throughput, một tối ưu có thể không cải thiện tốc độ huấn luyện vì GPU đã là nút nghẽn. Ngược lại, thời gian chạy cả epoch chứa nhiều chi phí khác khiến khó xác định nơi chậm.

Các số đo bổ sung nên ghi:

| Số đo | Giúp trả lời |
|---|---|
| CPU utilization theo core | Worker có thiếu CPU hay có quá nhiều luồng cạnh tranh? |
| RAM và shared memory | Queue/cache/worker có làm tăng bộ nhớ quá mức? |
| Throughput/latency ổ đĩa, network I/O | Tắc nghẽn do lưu trữ hay mạng? |
| GPU utilization, memory và thời gian kernel | GPU đang xử lý hay đang chờ? |
| Thời gian decode/transform/collate | Bước nào trên CPU chiếm phần lớn thời gian? |
| p50/p95 thời gian lấy batch | Có batch bất thường làm pipeline khựng lại? |
| Mẫu/giây và thời gian/epoch sau warm-up | Tối ưu có cải thiện tốc độ thực tế? |

**GPU utilization cao chưa đủ chứng minh pipeline tối ưu**: cần đo tốc độ mẫu/giây và thời gian hoàn thành toàn bộ công việc. Tương tự, GPU utilization thấp có thể do batch quá nhỏ, mô hình quá nhẹ, đồng bộ hóa hoặc đọc dữ liệu chậm.

### 3.2. Đo thời gian GPU đúng cách

Nhiều phép tính CUDA được khởi chạy **bất đồng bộ** từ CPU. Vì vậy, đo `time.perf_counter()` chỉ quanh một lệnh `model(x)` mà không đồng bộ hóa có thể chủ yếu đo thời gian **gửi lệnh**, không phải thời gian GPU thực hiện.

Để đo thời gian **tổng một epoch**:

```python
import time
import torch

if torch.cuda.is_available():
    torch.cuda.synchronize()

start = time.perf_counter()

# for batch in loader:
#     ... chuyển dữ liệu, forward, backward, optimizer ...

if torch.cuda.is_available():
    torch.cuda.synchronize()

elapsed_seconds = time.perf_counter() - start
```

Có thể dùng `torch.cuda.Event` để đo thời gian phần GPU và profiler để phân tích từng phép toán. Với bộ dữ liệu thực, nên đo **batch đầu tiên** riêng vì thời gian mở tệp, khởi động worker, kết nối lưu trữ, warm-up và khởi tạo kernel có thể rất khác trạng thái ổn định.

**Tránh nhiễu benchmark:** cố định tập dữ liệu, batch size, mô hình, precision, thiết bị và điều kiện chạy; thử nhiều lượt, ghi độ phân tán. Chạy từng cấu hình lần lượt trên máy rảnh, tránh các tác vụ nền cạnh tranh tài nguyên.

## 4. Cache: giữ lại phần xử lý đắt đỏ có thể dùng lại

### 4.1. Các tầng cache thường gặp

| Tầng | Nội dung có thể lưu | Ưu điểm | Giới hạn |
|---|---|---|---|
| OS page cache | Các trang tệp được đọc gần đây | Không cần thay đổi nhiều code | Do hệ điều hành quản lý; không đảm bảo luôn còn |
| RAM của tiến trình | Bản giải mã, tensor, token ID | Truy cập nhanh | Tốn RAM; mỗi worker có thể có bản riêng |
| Shared memory / memory mapping | Tensor hoặc tệp lớn chia sẻ giữa tiến trình | Có thể giảm bản sao dữ liệu | Phải quản lý đời sống tệp, truy cập và đồng bộ |
| SSD cục bộ | Bản sao dữ liệu từ mạng, tệp đã tiền xử lý | Giảm độ trễ truy cập từ xa | Tốn dung lượng, cần phiên bản và làm mới |
| Cache phân tán / storage layer | Artifact dùng chung giữa các máy | Giảm tải nguồn dữ liệu | Phụ thuộc network, quota và chính sách nhất quán |
| GPU memory | Batch/đặc trưng dùng lại nhiều lần | Hạn chế truyền CPU→GPU | VRAM hạn chế, cạnh tranh với model và optimizer |

Không phải mọi cache đều do người lập trình quản lý trực tiếp; hệ điều hành và tầng lưu trữ có thể đã cache dữ liệu. Phải đo **cold cache** (lần đọc đầu) và **warm cache** (các lần đọc sau) để tránh quy toàn bộ chênh lệch cho thay đổi code.

### 4.2. Cache ở đâu trong chuỗi biến đổi?

Giả sử ảnh gốc đi qua chuỗi:

```text
JPEG trên đĩa
    │ giải mã
    ▼
Ảnh RGB
    │ resize cố định
    ▼
Ảnh kích thước chuẩn    ◄── cache ứng viên
    │ random crop, random flip
    ▼
Ảnh đã augmentation
    │ chuyển tensor / chuẩn hóa
    ▼
Tensor đưa vào mô hình
```

Nên cache các bước **xác định và lặp lại** như giải mã hoặc resize cố định nếu chúng đắt và ngân sách bộ nhớ cho phép. **Không cache cố định sau random augmentation** nếu muốn mô hình nhận biến thể mới qua các epoch. Ngoại lệ là khi bài toán cố ý dùng tập augmentation đã định trước, trong trường hợp đó cần ghi rõ và phiên bản hóa các biến thể ấy.

Một mục cache nên có khóa đủ để phân biệt:

\[
\text{cache key}
=
(\text{sample ID},\ \text{data version},\ \text{preprocess version},\
\text{relevant parameters}).
\]

Ví dụ: thay kích thước ảnh từ \(224\times224\) sang \(384\times384\), thay tokenizer hoặc thay tần số lấy mẫu âm thanh thì **cache cũ không còn đúng**. Không dùng đơn thuần tên tệp nếu nội dung có thể thay đổi mà tên giữ nguyên.

### 4.3. Tính ngân sách bộ nhớ trước khi cache

Giả sử có **20.000 ảnh RGB** sau resize về \(224\times224\):

\[
20\,000\times224\times224\times3
=3\,010\,560\,000\text{ phần tử}.
\]

Nếu lưu mỗi kênh bằng `uint8` (1 byte/phần tử), bộ dữ liệu chiếm khoảng **3,01 GB** (xấp xỉ 2,80 GiB), chưa tính metadata và overhead. Nếu chuyển toàn bộ thành `float32` (4 byte/phần tử), khoảng **12,04 GB** (xấp xỉ 11,22 GiB). Với nhiều worker sở hữu bản sao riêng, dung lượng hiệu dụng có thể tăng đáng kể.

**Cần tính cả:** bộ nhớ của mô hình, optimizer, batch đang xử lý, batch trong queue, memory pin, cache của thư viện và số tiến trình worker. Cache “toàn bộ ảnh đã giải mã vào RAM” có thể nhanh trên máy nhiều bộ nhớ, nhưng gây swapping và chậm nghiêm trọng trên máy RAM hạn chế.

### 4.4. Ví dụ cache decode ảnh có giới hạn

Đoạn code dưới đây minh họa cách cache ảnh RGB bằng `functools.lru_cache`; các phép crop/flip ngẫu nhiên diễn ra **sau** bước cache:

```python
from functools import lru_cache
from pathlib import Path

from PIL import Image
from torch.utils.data import Dataset
from torchvision import transforms


@lru_cache(maxsize=128)
def read_rgb(path: str):
    # File được đóng ngay sau khi ảnh đã chuyển sang RGB.
    with Image.open(path) as source:
        return source.convert("RGB")


class LabeledImages(Dataset):
    def __init__(self, records):
        # records: list[tuple[path, class_index]]
        self.records = records
        self.augment = transforms.Compose([
            transforms.RandomResizedCrop((224, 224)),
            transforms.RandomHorizontalFlip(),
            transforms.ToTensor(),
        ])

    def __len__(self):
        return len(self.records)

    def __getitem__(self, index):
        path, label = self.records[index]
        # Bản copy tránh vô tình sửa ảnh đang được cache.
        image = read_rgb(str(Path(path))).copy()
        return self.augment(image), int(label)
```

**Đặc tính cần hiểu:** `lru_cache` trong ví dụ là **cache của từng tiến trình Python**, không phải một cache tự động chia sẻ giữa tất cả DataLoader worker. Nếu có 4 worker và mỗi worker dùng cache tối đa 128 ảnh, tổng số ảnh giữ trong RAM có thể cao hơn nhiều so với dự tính 128 ảnh. Dữ liệu cập nhật dưới cùng đường dẫn cũng không được tự nhận biết; cần đưa phiên bản vào khóa hoặc xóa cache khi thay nguồn dữ liệu.

Một dataset lớn hoặc phân tán nên cân nhắc cache SSD, tệp tiền xử lý được phiên bản hóa hoặc memory-mapped storage thay vì chỉ thêm `lru_cache`.

## 5. Prefetch: chuẩn bị batch trước khi mô hình cần

### 5.1. Ý tưởng hàng đợi sản xuất – tiêu thụ

Khi GPU đang xử lý batch \(B_t\), những worker có thể chuẩn bị \(B_{t+1}\), \(B_{t+2}\) trong hàng đợi:

```text
Worker 1 ── giải mã / transform ──┐
                                  │
Worker 2 ── giải mã / transform ───┼──► Queue [B(t+1), B(t+2), ...]
                                  │                 │
Worker 3 ── giải mã / transform ──┘                 ▼
                                                  Train B(t)
                                                  Train B(t+1)
```

Đây là cách **chồng lấp làm dữ liệu với tính toán**. Nếu hàng đợi thường xuyên trống, GPU có thể phải chờ. Nếu hàng đợi luôn đầy nhưng GPU vẫn chậm, thêm prefetch chưa chắc giúp ích vì nút nghẽn có thể nằm ở compute hoặc truyền dữ liệu.

### 5.2. `prefetch_factor` trong PyTorch DataLoader

Với dữ liệu map-style và chế độ batch thông thường, khi `num_workers > 0`, PyTorch DataLoader dùng `prefetch_factor` để kiểm soát **số batch được đặt trước vào hàng chờ theo mỗi worker**. Ví dụ:

```python
from torch.utils.data import DataLoader

loader = DataLoader(
    dataset,
    batch_size=64,
    shuffle=True,
    num_workers=4,
    prefetch_factor=2,
    persistent_workers=True,
)
```

Trong điều kiện đó, số công việc chuẩn bị trước tối đa thường **xấp xỉ**:

\[
N_{\mathrm{prefetched\ batches}}
\approx
\text{num\_workers}\times\text{prefetch\_factor}
=4\times2=8.
\]

Đây là ý nghĩa của độ sâu prefetch theo worker, **không phải cam kết rằng luôn có đúng 8 batch sẵn trong RAM**: số lượng thực phụ thuộc thời điểm, cách phân phối công việc và việc tiêu thụ batch. Nếu dùng batching tự động thông thường, mỗi đơn vị prefetch là batch; khi không dùng batching, các đơn vị có thể là mẫu.

- Với `num_workers=0`, không có worker con để dùng `prefetch_factor` theo cách trên; **không** đặt một số nguyên cho `prefetch_factor` khi chỉ có tiến trình chính.
- Tăng `prefetch_factor` dùng nhiều RAM/shared memory hơn; nếu queue đã đủ sâu, tăng tiếp có thể không cải thiện thông lượng.
- `persistent_workers=True` giữ worker sống qua các lần duyệt loader, giảm chi phí khởi tạo lại ở đầu mỗi epoch; tham số này chỉ hợp lệ khi `num_workers>0`.
- Giữ worker sống cũng giữ lại tài nguyên và trạng thái trong worker; các đối tượng dataset có trạng thái, RNG và cache cần được quản lý có chủ đích.

### 5.3. Từ RAM CPU sang GPU: pinned memory và truyền bất đồng bộ

Khi huấn luyện CUDA, một lựa chọn phổ biến:

```python
loader = DataLoader(
    dataset,
    batch_size=64,
    num_workers=4,
    pin_memory=True,
    prefetch_factor=2,
    persistent_workers=True,
)

for features, targets in loader:
    features = features.to("cuda", non_blocking=True)
    targets = targets.to("cuda", non_blocking=True)
    # ... forward, backward ...
```

**Pinned memory** (*page-locked host memory*) là vùng RAM mà hệ điều hành không di chuyển trang ra khỏi bộ nhớ vật lý; nó thường cho phép sao chép CPU→GPU hiệu quả hơn và hỗ trợ truyền bất đồng bộ trên CUDA. `non_blocking=True` cho phép việc sao chép không bắt CPU chờ đồng bộ ngay ở những điều kiện phù hợp.

**Không suy luận quá mức:** gọi `non_blocking=True` không tự bảo đảm sao chép và kernel GPU chồng lấp hoàn toàn. Muốn chồng lấp GPU copy với GPU compute thường còn cần điều kiện phần cứng, pinned memory, stream và cách đồng bộ hóa đúng. Truyền và tính trên cùng CUDA stream thường vẫn có thứ tự thực thi. Với CPU-only, `pin_memory=True` và `non_blocking=True` thường không đem lại lợi ích kiểu chuyển sang GPU.

**Lưu ý an toàn dữ liệu:** khi sao chép bất đồng bộ từ pinned memory, không sửa nội dung bộ đệm nguồn trước khi thao tác sao chép hoàn tất. Nếu xây pipeline nhiều stream, cần quản lý vòng đời tensor và đồng bộ rõ ràng.

## 6. Xử lý song song với DataLoader worker

### 6.1. `num_workers` có nghĩa gì?

Trong PyTorch, `DataLoader(num_workers=n)` dùng các **tiến trình con** để lấy dữ liệu và chuẩn bị batch khi \(n>0\), chứ không đơn thuần tạo \(n\) thread Python. Điều này giúp đưa việc đọc, giải mã và transform CPU ra khỏi tiến trình huấn luyện chính.

Ví dụ:

```python
from torch.utils.data import DataLoader

loader = DataLoader(
    dataset,
    batch_size=128,
    shuffle=True,
    num_workers=4,
    prefetch_factor=2,
    persistent_workers=True,
)
```

**Không có số worker tối ưu chung.** Với một hệ thống nhỏ, `num_workers=0` có thể nhanh hơn 4 vì chi phí khởi động và truyền batch giữa tiến trình. Trên CPU có nhiều lõi, decode ảnh hoặc xử lý token nặng có thể hưởng lợi từ 2, 4, 8 worker, nhưng sẽ chững lại khi đụng giới hạn RAM, băng thông ổ đĩa, CPU hay dung lượng shared memory.

### 6.2. Map-style và IterableDataset

**Map-style Dataset** hỗ trợ truy cập theo chỉ số qua `__getitem__(index)` và `__len__()`. Sampler trên tiến trình chính thường quyết định chỉ số nào được worker lấy. Phù hợp với tập ảnh có danh sách đường dẫn hoặc tập văn bản đã đánh chỉ số.

**IterableDataset** sinh dữ liệu tuần tự hoặc từ stream. Nếu dùng nhiều worker mà **không chia luồng**, mỗi worker có thể duyệt lại toàn bộ nguồn và tạo **mẫu trùng lặp**.

Ví dụ chia một khoảng chỉ số giữa các worker:

```python
from torch.utils.data import IterableDataset, get_worker_info


class ShardedRange(IterableDataset):
    def __init__(self, n):
        self.n = n

    def __iter__(self):
        info = get_worker_info()
        if info is None:
            return iter(range(self.n))
        return iter(range(info.id, self.n, info.num_workers))
```

Với dữ liệu từ server hoặc file lớn, nên phân chia **shard thực sự ở nguồn** để tránh mỗi worker phải đọc toàn bộ stream rồi bỏ qua phần lớn bản ghi. Nếu huấn luyện phân tán nhiều GPU, còn phải chia shard giữa **các rank** và worker trong từng rank.

### 6.3. Windows, Linux và khởi chạy worker

Trên nhiều hệ thống Linux, multiprocessing thường có thể dùng cơ chế `fork` (tùy phiên bản/framework và cấu hình); trên Windows, cơ chế `spawn` khởi chạy tiến trình Python mới và đòi hỏi các đối tượng truyền sang worker có thể tuần tự hóa (*picklable*).

Vì vậy nên:

- Đặt các lớp `Dataset`, hàm `collate_fn` và `worker_init_fn` ở **phạm vi module**, không định nghĩa sâu trong hàm chính bằng lambda.
- Đặt đoạn thực sự chạy chương trình dưới `if __name__ == "__main__":` để tránh worker khởi động lại toàn bộ quá trình.
- Không mở tài nguyên không thể chia sẻ/pickle trong `Dataset.__init__` nếu multiprocessing dùng `spawn`; mở kết nối hoặc file theo worker khi cần.
- Cân nhắc số luồng của thư viện như OpenCV, NumPy hoặc thư viện giải mã để tránh **quá nhiều luồng cho mỗi worker**.
- Kiểm tra quyền, giới hạn file descriptor, shared memory và RAM trên môi trường thật.

### 6.4. Khởi tạo ngẫu nhiên và tái lập

Khi dữ liệu có augmentation dùng `random` hoặc NumPy, mỗi worker cần nguồn ngẫu nhiên phù hợp để tránh các luồng sinh trùng nhau ngoài ý muốn. Một mẫu khởi tạo có thể là:

```python
import random
import numpy as np
import torch
from torch.utils.data import DataLoader


def seed_worker(worker_id):
    worker_seed = torch.initial_seed() % (2**32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)


g = torch.Generator().manual_seed(123)

loader = DataLoader(
    dataset,
    batch_size=64,
    shuffle=True,
    num_workers=4,
    worker_init_fn=seed_worker,
    generator=g,
)
```

`worker_init_fn` cần được định nghĩa ở cấp module để chạy được trên Windows. Cách đặt seed giúp kiểm soát một số nguồn ngẫu nhiên, nhưng **không đủ để cam kết bit-for-bit** khi phép tính GPU hoặc thư viện dữ liệu không xác định. Với `persistent_workers=True`, worker tồn tại giữa các epoch nên trạng thái RNG tiếp tục tiến triển; nếu cần augmentation lặp chính xác từng epoch, phải thiết kế chính sách seed/epoch phù hợp.

### 6.5. Huấn luyện đa GPU và DistributedSampler

Trong DDP (*DistributedDataParallel*), mỗi tiến trình GPU thường có DataLoader riêng. Với map-style dataset, `DistributedSampler` giúp phân phối chỉ số giữa các rank:

```python
from torch.utils.data import DataLoader, DistributedSampler

sampler = DistributedSampler(
    dataset,
    num_replicas=world_size,
    rank=rank,
    shuffle=True,
)

loader = DataLoader(
    dataset,
    batch_size=64,
    sampler=sampler,
    shuffle=False,  # Sampler quyết định thứ tự.
    num_workers=4,
)

for epoch in range(num_epochs):
    sampler.set_epoch(epoch)
    for batch in loader:
        # Huấn luyện của rank hiện tại.
        pass
```

`sampler.set_epoch(epoch)` giúp thay đổi thứ tự shuffle theo epoch đúng mục đích. Khi số mẫu không chia hết cho số rank, `DistributedSampler` có thể **thêm mẫu lặp** (hoặc bỏ mẫu khi `drop_last=True`) để tạo phần dữ liệu đều nhau; cần hiểu điều đó khi tính metric và đối chiếu số mẫu duy nhất.

Nếu dùng `IterableDataset`, `DistributedSampler` không tự giải quyết việc chia nguồn; hãy xác định cách chia theo **rank và worker** trong chính iterable hoặc hệ thống streaming.

## 7. Collate, padding và tính toán ở đúng nơi

### 7.1. Tránh tạo batch có quá nhiều dữ liệu thừa

Trong xử lý văn bản và chuỗi thời gian, các mẫu có độ dài khác nhau. Nếu pad mọi mẫu lên độ dài cố định quá lớn, CPU và GPU phải xử lý nhiều phần tử không chứa thông tin.

Các kỹ thuật:

- **Dynamic padding:** pad mỗi batch đến độ dài lớn nhất trong chính batch đó.
- **Bucketing:** gom các mẫu có độ dài gần nhau để giảm lượng padding.
- **Batch theo số token:** kiểm soát tổng token mỗi batch thay vì chỉ cố định số câu.
- **Mask:** phân biệt vị trí hợp lệ và vị trí padding, đảm bảo loss bỏ qua phần không cần tính.

Ví dụ `collate_fn` đơn giản cho chuỗi token đã được mã hóa:

```python
import torch
from torch.nn.utils.rnn import pad_sequence


def collate_tokens(samples):
    # samples là danh sách (tokens_1d, label_int).
    tokens, labels = zip(*samples)
    tokens = [torch.as_tensor(t, dtype=torch.long) for t in tokens]
    lengths = torch.tensor([len(t) for t in tokens], dtype=torch.long)
    padded = pad_sequence(tokens, batch_first=True, padding_value=0)
    labels = torch.tensor(labels, dtype=torch.long)
    return padded, lengths, labels
```

Phải đảm bảo **token ID 0 thực sự là PAD** trong hệ thống tokenizer của bài toán; nếu không, hãy thay `padding_value` và mask tương ứng. Nếu batch được trả về bằng cấu trúc tùy chỉnh, cơ chế pin memory mặc định có thể không biết cách pin các trường bên trong; cần thiết kế kiểu batch phù hợp hoặc cài `pin_memory()`.

### 7.2. Nên đặt transform trên CPU hay GPU?

| Công đoạn | Thường ưu tiên | Lý do và ngoại lệ |
|---|---|---|
| Đọc file, giải mã JPEG/MP3, parse JSON | CPU/storage worker | I/O và thư viện giải mã có thể chạy song song |
| Tokenization, ghép ví dụ, mask dữ liệu | CPU hoặc công cụ chuyên dụng | Dễ chuẩn bị trước; có thể cache tokenization xác định |
| Crop, flip, resize ảnh | CPU worker hoặc GPU theo batch | Phụ thuộc pipeline, độ phân giải, băng thông truyền |
| Chuẩn hóa tensor đơn giản | CPU hoặc GPU | Nếu CPU là nút nghẽn, chuyển phép biến đổi sang GPU |
| Augmentation dùng nhiều phép tensor | Có thể trên GPU nếu thư viện/thiết bị phù hợp | Kiểm tra chi phí copy và tranh tài nguyên GPU với mô hình |
| Gộp cấu trúc đồ thị/lấy mẫu hàng xóm | CPU, GPU hoặc dịch vụ sampling | Phụ thuộc kích thước đồ thị, phân vùng và chi phí truy cập |

Không có quy tắc “mọi transform trên GPU đều nhanh hơn”: nếu GPU đang là nút nghẽn tính toán hoặc dữ liệu gốc cần sao chép quá nhiều, chuyển transform sang GPU có thể làm huấn luyện chậm thêm.

## 8. Thí nghiệm PyTorch tự chứa: đo tác động số worker

Ví dụ dưới đây dùng **tập véc-tơ tổng hợp**, tránh phụ thuộc mạng hoặc tệp tải xuống. Dataset thực hiện một phép biến đổi CPU trên từng mẫu, còn mô hình MLP nhỏ được huấn luyện trên CPU hoặc CUDA. Mục đích là **đo một cách nhất quán** khi thay `num_workers`, không phải chứng minh cấu hình có nhiều worker chắc chắn nhanh hơn.

Để chạy, cài bản PyTorch phù hợp với môi trường. Lưu script minh họa vào tệp riêng trong **môi trường học của người học** nếu muốn thực hành; nội dung bài học này không tự tạo các tệp thực nghiệm.

### 8.1. Mã chạy benchmark

```python
import statistics
import time

import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader, Dataset


class SyntheticVectors(Dataset):
    """Dữ liệu CPU cố định; chi phí transform là minh họa."""
    def __init__(self, n=6000, d=128):
        generator = torch.Generator().manual_seed(2026)
        self.x = torch.randn(n, d, generator=generator)
        self.y = (self.x[:, :8].sum(dim=1) > 0).long()

    def __len__(self):
        return len(self.y)

    def __getitem__(self, index):
        # Biến đổi không thay đổi nhãn; tạo chi phí CPU nhỏ.
        x = self.x[index].clone()
        x = x + 0.05 * torch.sin(3.0 * x)
        return x, self.y[index]


def sync_cuda(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


def train_one_epoch(loader, model, optimizer, device):
    model.train()
    sync_cuda(device)
    start = time.perf_counter()
    data_wait_seconds = 0.0
    first_batch_seconds = None
    seen = 0

    iterator = iter(loader)
    while True:
        before_next = time.perf_counter()
        try:
            features, labels = next(iterator)
        except StopIteration:
            break

        data_wait_seconds += time.perf_counter() - before_next
        if first_batch_seconds is None:
            # Bao gồm tạo iterator và nhận batch đầu.
            first_batch_seconds = time.perf_counter() - start

        features = features.to(
            device, non_blocking=(device.type == "cuda")
        )
        labels = labels.to(
            device, non_blocking=(device.type == "cuda")
        )

        optimizer.zero_grad(set_to_none=True)
        logits = model(features)
        loss = F.cross_entropy(logits, labels)
        loss.backward()
        optimizer.step()
        seen += labels.shape[0]

    # Tính cả thời gian GPU xử lý lệnh bất đồng bộ.
    sync_cuda(device)
    elapsed = time.perf_counter() - start
    return {
        "samples": seen,
        "elapsed_s": elapsed,
        "samples_per_s": seen / elapsed,
        "first_batch_s": first_batch_seconds,
        "data_next_wait_s": data_wait_seconds,
    }


def run_config(dataset, num_workers, device):
    torch.manual_seed(7)  # Mỗi cấu hình bắt đầu từ cùng trọng số.
    model = nn.Sequential(
        nn.Linear(128, 64),
        nn.ReLU(),
        nn.Linear(64, 2),
    ).to(device)
    optimizer = torch.optim.SGD(model.parameters(), lr=0.01)

    use_cuda = device.type == "cuda"
    generator = torch.Generator().manual_seed(42)
    loader_kwargs = {
        "dataset": dataset,
        "batch_size": 128,
        "shuffle": True,
        "num_workers": num_workers,
        "generator": generator,
        "pin_memory": use_cuda,
    }

    # Hai tùy chọn này yêu cầu num_workers > 0.
    if num_workers > 0:
        loader_kwargs["prefetch_factor"] = 2
        loader_kwargs["persistent_workers"] = True

    loader = DataLoader(**loader_kwargs)
    epochs = [
        train_one_epoch(loader, model, optimizer, device)
        for _ in range(3)
    ]
    return {
        "num_workers": num_workers,
        "first_epoch_first_batch_s": epochs[0]["first_batch_s"],
        "steady_epoch_s": statistics.mean(
            entry["elapsed_s"] for entry in epochs[1:]
        ),
        "steady_samples_per_s": statistics.mean(
            entry["samples_per_s"] for entry in epochs[1:]
        ),
        "steady_next_wait_s": statistics.mean(
            entry["data_next_wait_s"] for entry in epochs[1:]
        ),
    }


def main():
    dataset = SyntheticVectors()
    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )
    print("Device:", device)
    for workers in (0, 2, 4):
        report = run_config(dataset, workers, device)
        print(report)


if __name__ == "__main__":
    # Cần cho multiprocessing trên Windows.
    main()
```

**Cách đọc đầu ra:**

- `first_epoch_first_batch_s` đo độ trễ khởi đầu, có thể tăng khi phải khởi tạo nhiều worker.
- `steady_epoch_s` là thời gian trung bình của epoch thứ hai và ba; chế độ `persistent_workers=True` có thể giảm phần chi phí khởi tạo lại.
- `steady_samples_per_s` đo hiệu năng huấn luyện đầu cuối; giá trị **cao hơn** nghĩa là nhiều mẫu được xử lý mỗi giây hơn trong điều kiện kiểm tra.
- `steady_next_wait_s` là tổng thời gian CPU chờ lời gọi `next(iterator)`; đây chỉ là **dấu hiệu** thời gian chờ dữ liệu, không phải thước đo chính xác tất cả chi phí I/O, truyền thiết bị hoặc thời gian GPU chờ.

**Giới hạn:** dataset tổng hợp ở RAM không có chi phí đọc file/giải mã thực tế; transform rất nhỏ, nên multiprocessing có thể **chậm hơn**. Muốn kết luận cho dự án ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị, hãy thay `SyntheticVectors` bằng dataset thật, giữ giao thức đo và ghi lại phần cứng/môi trường. Không công bố một tốc độ tăng giả định nếu chưa chạy benchmark.

### 8.2. So sánh từng tham số một

Sau khi đo baseline, lập bảng thử nghiệm theo nguyên tắc kiểm soát biến:

| Run | `num_workers` | `prefetch_factor` | `persistent_workers` | `pin_memory` | Câu hỏi |
|---|---:|---:|---|---|---|
| A | 0 | Không áp dụng | False | False | Mức cơ sở khi tải trên tiến trình chính |
| B | 2 | 2 | False | False | Có lợi khi thêm hai tiến trình đọc? |
| C | 4 | 2 | False | False | 4 worker có vượt qua 2 worker? |
| D | 4 | 4 | False | False | Queue sâu hơn có bớt hụt dữ liệu? |
| E | 4 | 4 | True | False | Giữ worker qua epoch có giảm startup? |
| F | 4 | 4 | True | True (CUDA) | Pin memory có cải thiện thời gian chuyển/throughput? |
| G | 4 | 4 | True | True nếu CUDA | Cache decode có cải thiện khi dữ liệu thực được đọc lặp lại? |

Đây là **ma trận đề xuất để thử**, không phải số đo thực tế. Không áp dụng `prefetch_factor` và `persistent_workers=True` cho run A khi `num_workers=0`. Trên CPU-only, không nên kỳ vọng cải thiện từ cột `pin_memory`.

Để cô lập hiệu ứng `persistent_workers`, so sánh thêm cấu hình giữ nguyên `num_workers` và `prefetch_factor` nhưng chỉ đổi trạng thái worker. Để cô lập hiệu ứng cache, nên so sánh cache bật/tắt ở **cùng** số worker, batch size và trạng thái warm/cold rõ ràng. Với phép kiểm tra pin memory, cần quan sát cả tốc độ end-to-end và mức chiếm RAM pinned.

### 8.3. Thước đo và điều kiện kết luận

Chọn ít nhất:

\[
\text{throughput}=
\frac{\text{số mẫu thực sự được mô hình xử lý}}
{\text{thời gian huấn luyện đo được}},
\]

và:

\[
\text{speedup}=
\frac{T_{\mathrm{baseline}}}
{T_{\mathrm{candidate}}}.
\]

Chẳng hạn, nếu baseline **được đo** là 120 giây và ứng viên 100 giây cho cùng khối lượng công việc, speedup bằng \(120/100=1{,}2\) lần, tương đương giảm thời gian khoảng \(16{,}7\%\). Đây là phép tính minh họa, không phải kết quả đo của script.

Trong báo cáo thực nghiệm, nên ghi cả **median** và mức biến thiên qua nhiều lượt chạy khi môi trường có nhiễu. Lần chạy với cache lạnh nên được báo riêng, không trộn tùy tiện với lần chạy đã cache nóng. Nếu một tối ưu chỉ nhanh hơn 1–2% trong khi dao động giữa các lượt lớn hơn mức ấy, chưa đủ cơ sở khẳng định nó hiệu quả.

## 9. Cân bằng bộ nhớ, số worker và độ sâu queue

Giả sử mỗi batch đã collate chiếm \(M_B\) byte và có \(W\) worker, hệ số prefetch \(F\). Ngân sách bộ nhớ dùng cho hàng đợi có thể tăng theo:

\[
M_{\mathrm{queue}}\propto W\times F\times M_B.
\]

Biểu thức này là **ước lượng về xu hướng**, vì thực tế còn có bộ nhớ mẫu đang xử lý, batch ở phía consumer, cache của worker, vùng chia sẻ, copy pin và chi phí tuần tự hóa.

Ví dụ một batch ảnh `float32` với kích thước \((64,3,224,224)\) cần:

\[
64\times3\times224\times224\times4
=38\,535\,168\text{ byte}
\approx36{,}75\text{ MiB}.
\]

Nếu \(W=4\), \(F=2\), tám batch tương đương khoảng **294 MiB dữ liệu tensor thuần** có thể đang được chuẩn bị/chờ; đây chưa tính overhead và các bản sao tạm thời. Với ảnh độ phân giải cao hoặc batch lớn, chỉ tăng `prefetch_factor` cũng có thể gây hết RAM hoặc shared memory.

Khi thấy worker bị kill, tiến trình chậm đột ngột hoặc lỗi thiếu shared memory:

1. Giảm `num_workers`, `prefetch_factor` hoặc batch size.
2. Kiểm tra RAM tổng, shared memory và bộ nhớ pinned.
3. Tránh giữ cả tập ảnh `float32` đã giải mã trong từng worker nếu không cần.
4. Xem lại cơ chế cache có bị nhân bản khi dùng multiprocessing hay không.
5. Điều tra rò rỉ tài nguyên như file handle chưa đóng hoặc cache không giới hạn.

## 10. Đặc thù từng miền dữ liệu

| Miền | Nút nghẽn thường gặp | Gợi ý tối ưu có điều kiện |
|---|---|---|
| **Ảnh** | Đọc nhiều tệp nhỏ, giải mã JPEG/PNG, resize/augmentation | SSD cục bộ, cache decode/resize xác định, nhiều CPU worker nếu có lợi |
| **Âm thanh** | Giải mã file, resample, cắt đoạn, tạo spectrogram | Cache phép biến đổi xác định; tách crop ngẫu nhiên khỏi cache; batch theo độ dài |
| **Văn bản** | Tokenization, đọc nhiều bản ghi, padding lớn | Cache token ID theo phiên bản tokenizer, dynamic padding, bucketing |
| **Chuỗi thời gian** | Tạo cửa sổ chồng lặp, truy xuất ngẫu nhiên, thiếu RAM | Dùng index cửa sổ, đọc theo chunk, memory mapping, cache thống kê đúng tập train |
| **Đồ thị** | Neighbor sampling, đọc đặc trưng nút, truy cập bộ nhớ ngẫu nhiên | Partition/shard, cache đặc trưng nóng, tiền lấy mẫu có kiểm soát và đo chi phí sampler |

### 10.1. Cẩn trọng với cache đặc trưng và dữ liệu đã tiền xử lý

- **Ảnh/âm thanh:** cache trước augmentation ngẫu nhiên, trừ khi cần dùng một tập biến thể cố định có phiên bản.
- **Văn bản:** khi thay tokenizer, vocab, max sequence length hoặc quy tắc làm sạch, phải làm mới cache tokenized.
- **Chuỗi thời gian:** chuẩn hóa dựa trên thống kê train, không fit trên cả train+test rồi cache kết quả; tạo cửa sổ phải giữ đúng ranh giới thời gian.
- **Đồ thị:** cache embedding hoặc đặc trưng nút có thể **cũ** sau khi tham số encoder thay đổi. Đặc trưng tĩnh có thể cache lâu hơn, còn embedding phụ thuộc mô hình phải có chính sách cập nhật.
- **Dữ liệu phân tán:** một chính sách cache tại từng rank có thể dẫn đến nhiều bản sao, gây áp lực RAM/SSD; cần cân nhắc mức chia sẻ cache và quyền truy cập.

### 10.2. Prefetch và stream dữ liệu online

Với dữ liệu streaming (ví dụ hàng đợi sự kiện), prefetch quá sâu có thể tăng **độ cũ của dữ liệu** và gây khó cho việc phản hồi nhanh với nguồn thay đổi. Khi đó, ngoài throughput còn phải đo **end-to-end latency**, *lag* của stream và số mẫu bị bỏ lỡ/trùng lặp. Pipeline huấn luyện offline ưu tiên throughput có thể sử dụng cấu hình khác pipeline suy luận online ưu tiên độ trễ.

## 11. Các lỗi hay gặp và cách chẩn đoán

**“Cứ tăng `num_workers` thì nhanh hơn.”** Sai. Multiprocessing có chi phí khởi động, cấp phát/nhân bản dataset và truyền dữ liệu; ổ đĩa hoặc CPU có thể đã bão hòa. Phải tìm điểm tối ưu theo workload.

**“Cache cả augmentation để khỏi phải chạy lại.”** Có thể vô tình cố định phép crop/flip, làm giảm đa dạng dữ liệu và ảnh hưởng khả năng khái quát. Hãy cache các bước xác định và áp dụng augmentation sau cache.

**“Prefetch làm GPU chạy nhanh hơn về mặt tính toán.”** Prefetch chủ yếu giảm thời gian chờ; nó không làm kernel forward/backward tự chạy nhanh hơn.

**“`pin_memory=True` luôn giúp ích.”** Không. Trên CPU-only, với batch nhỏ hoặc đường truyền không là nút nghẽn, lợi ích có thể bằng không trong khi bộ nhớ/overhead tăng.

**“Đặt `num_workers>0` trong `IterableDataset` là tự được chia dữ liệu.”** Không. Nếu không shard theo worker/rank, mỗi worker có thể tạo toàn bộ luồng và gây lặp mẫu.

**“Ghi một lần benchmark là đủ.”** Không. Cache nóng/lạnh, startup, các tiến trình nền và CPU scheduling có thể tạo nhiễu; hãy lặp lại và báo độ phân tán.

**“Tốc độ đọc dữ liệu cao hơn nghĩa là huấn luyện hiệu quả hơn.”** Không nhất thiết. Nếu dữ liệu chờ ít hơn nhưng GPU đã bị giới hạn compute, throughput đầu cuối có thể không đổi; hoặc cache/worker ngốn RAM làm toàn bộ hệ thống chậm hơn.

**“Đặt seed là hết mọi khác biệt.”** Không. Seed không tự khắc phục thay đổi thư viện, thuật toán bất định, lịch worker hoặc dữ liệu chưa được phiên bản hóa.

## 12. Bài tập tự kiểm tra

### Bài 1. Nhận diện nút nghẽn

Một vòng huấn luyện có GPU compute 70 ms/batch; đọc và xử lý dữ liệu nếu tuần tự mất 90 ms/batch; truyền CPU→GPU mất 10 ms/batch. Hãy tính thời gian tuần tự và giới hạn lý tưởng nếu ba công đoạn có thể overlap hoàn toàn. Theo bạn, khi đã đạt giới hạn lý tưởng, tăng tốc GPU compute từ 70 ms xuống 50 ms còn giúp ích bao nhiêu nếu tốc độ đọc không đổi?

### Bài 2. Chọn tầng cache

Bộ dữ liệu gồm nhiều ảnh JPEG. Pipeline: decode → resize cố định → random crop → random flip → normalize. Hãy chọn vị trí cache để vẫn có crop/flip mới giữa các epoch. Nêu tối thiểu hai thông tin cần có trong khóa cache.

### Bài 3. Bộ nhớ prefetch

Mỗi batch sau collate chiếm 24 MiB. Dùng `num_workers=6`, `prefetch_factor=2`. Ước lượng dung lượng tensor thuần cho tối đa 12 batch chuẩn bị trước theo mô hình đơn giản. Vì sao bộ nhớ thực có thể cao hơn?

### Bài 4. Streaming bị lặp mẫu

Một `IterableDataset` đọc 10.000 sự kiện. Khi tăng `num_workers` từ 0 lên 4, số sự kiện mà người huấn luyện đếm được tăng đến gần 40.000. Nguyên nhân hợp lý nhất là gì? Hãy đề xuất hướng xử lý.

### Bài 5. Thiết kế thí nghiệm tối ưu

Bạn đo được throughput 800 mẫu/giây với 2 worker và 820 mẫu/giây với 4 worker, nhưng giữa các lượt chạy throughput dao động khoảng ±40 mẫu/giây. Có đủ bằng chứng 4 worker tốt hơn không? Bạn sẽ đo thêm gì trước khi thay mặc định?

### Gợi ý tự đối chiếu

1. Tuần tự \(90+10+70=170\) ms/batch. Giới hạn overlap lý tưởng \(\max(90,10,70)=90\) ms/batch. Khi đọc vẫn 90 ms, giảm compute từ 70 xuống 50 ms **không đổi giới hạn lý tưởng**: nút nghẽn vẫn là công đoạn đọc.
2. Cache kết quả **decode+resize cố định**, rồi thực hiện crop/flip sau cache. Khóa nên chứa sample ID, phiên bản dữ liệu và tham số/phiên bản resize.
3. \(6\times2\times24=288\) MiB tensor thuần. RAM thực còn có bản sao tạm thời, batch đang train, cache, shared memory và bộ nhớ pinned.
4. Các worker của `IterableDataset` đang duyệt lại cùng stream. Cần **shard theo worker**, thêm phân vùng theo rank nếu phân tán, và xác minh không trùng/thiếu ID.
5. Chưa đủ: chênh 20 mẫu/giây nhỏ hơn mức dao động đã nêu. Cần lặp nhiều lượt có cùng điều kiện, phân biệt cold/warm cache, đo thời gian đầu epoch, RSS/shared memory, CPU/I/O, và so throughput huấn luyện đầu cuối.

## 13. Ghi nhớ khi tối ưu pipeline

- **Cache** loại bỏ công việc lặp lại; cần đúng tầng, đúng khóa phiên bản và ngân sách bộ nhớ.
- **Prefetch** giúp chuẩn bị batch sớm; tăng queue chỉ có ích khi thực sự giảm thời gian chờ của mô hình.
- **Parallel workers** tăng năng lực xử lý dữ liệu cho đến khi gặp giới hạn CPU, storage, RAM hoặc chi phí điều phối.
- **Pinned memory và truyền bất đồng bộ** có thể hỗ trợ đường CPU→GPU; việc overlap thật sự phụ thuộc phần cứng, stream và đồng bộ.
- **Một kết quả tối ưu phải được đo** bằng throughput đầu cuối và độ biến thiên, với cấu hình và dữ liệu có thể tái lập.

Khi tối ưu một pipeline học sâu, hãy lần lượt hỏi: **công đoạn nào đang làm mô hình chờ, dữ liệu có thể tái sử dụng ở đâu, công việc nào có thể chuẩn bị sớm, có thể chia cho bao nhiêu worker mà không vượt tài nguyên, và kết quả đo đã đủ tin cậy chưa?**. Trả lời bằng số đo trên bài toán thực tế là cách tối ưu bền vững hơn việc tăng các tham số theo cảm tính.

