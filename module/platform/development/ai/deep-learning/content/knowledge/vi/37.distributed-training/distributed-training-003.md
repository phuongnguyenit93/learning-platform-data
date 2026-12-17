# Phân chia dữ liệu, distributed sampler và xử lý thứ tự shuffle

Huấn luyện phân tán cho phép nhiều tiến trình hoặc thiết bị cùng cập nhật một mô hình. Để quá trình này đúng, mỗi tiến trình cần xử lý phần dữ liệu phù hợp, các rank phải đồng bộ số bước và thứ tự mẫu phải được xáo trộn có kiểm soát qua từng epoch.

Trong PyTorch Distributed Data Parallel (DDP), mỗi rank thường chạy một bản sao mô hình. Với map-style dataset, `DistributedSampler` tạo một thứ tự chỉ số chung rồi chia các chỉ số cho từng rank. Những lỗi thường gặp là quên gọi `sampler.set_epoch(epoch)`, bật đồng thời `shuffle=True` trong `DataLoader`, hoặc nhầm `drop_last` của sampler với `drop_last` của DataLoader. Các lỗi này có thể làm các rank lặp lại thứ tự, bỏ mẫu ngoài dự kiến, tính metric sai hoặc treo do số bước không đồng đều.

Bài học thuộc chương **Huấn luyện phân tán** của mô-đun **AI_DEEP_LEARNING**. Nội dung đi từ rank/world size và cách phân hoạch dữ liệu, đến shuffle, padding, drop_last, seed cho worker, iterable dataset, validation/test và các ví dụ PyTorch DDP.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích rank, world size và vai trò của sampler trong DDP.
2. Phân biệt map-style dataset và iterable-style dataset.
3. Mô tả cách `DistributedSampler` phân chia chỉ số giữa các rank.
4. Giải thích padding và truncation khi kích thước dataset không chia hết cho số rank.
5. Phân biệt `DistributedSampler(drop_last=...)` với `DataLoader(drop_last=...)`.
6. Thiết lập shuffle đồng nhất giữa các rank và thay đổi thứ tự theo epoch.
7. Giải thích vì sao cần gọi `set_epoch` trước mỗi epoch.
8. Thiết lập random seed cho sampler, DataLoader worker và augmentation.
9. Tự phân shard dữ liệu cho `IterableDataset`.
10. Xử lý validation/test và tránh đếm trùng mẫu khi tính metric.
11. Nhận diện lỗi mất mẫu, lặp mẫu, lệch số batch và deadlock.
12. Triển khai vòng huấn luyện DDP có sampler bằng PyTorch.

## 2. Bức tranh tổng quan của phân chia dữ liệu

### 2.1. Data parallelism

Trong data parallelism, mỗi rank có một bản sao mô hình và xử lý mini-batch riêng. Sau backward, gradient được đồng bộ giữa các rank, thường bằng all-reduce. Các bản sao mô hình tiếp tục giữ cùng tham số nếu mọi rank thực hiện cùng lịch cập nhật.

~~~text
                 Global dataset
                       |
                       v
                Shared index order
                       |
             Distributed partition
             /          |          \
            v           v           v
         Rank 0       Rank 1      Rank 2
         shard 0      shard 1     shard 2
            |           |           |
         DataLoader  DataLoader  DataLoader
            |           |           |
         Model 0      Model 1     Model 2
            |           |           |
         Grad 0       Grad 1      Grad 2
             \          |          /
              \         v         /
                 All-reduce
                      |
                 Optimizer step
~~~

DDP đồng bộ gradient, không tự động chia dataset cho các rank. Việc phân chia thường do sampler và DataLoader đảm nhiệm.

### 2.2. Rank và world size

- **Rank:** ID của một tiến trình trong nhóm distributed, thường từ 0 đến world size trừ 1.
- **World size:** tổng số tiến trình tham gia nhóm.
- **Local rank:** ID thiết bị trong một node; không nhất thiết trùng global rank khi có nhiều node.
- **Global batch size:** số mẫu đóng góp cho một optimizer step trên toàn nhóm.

Nếu mỗi rank dùng local batch size B, có W rank và không gradient accumulation:

\[
B_{\mathrm{global}}=B\times W.
\]

Nếu tích lũy gradient A mini-batch trước optimizer step:

\[
B_{\mathrm{effective}}=B\times W\times A.
\]

Công thức giả định mỗi rank đóng góp cùng số mẫu ở mỗi micro-step và loss được scale phù hợp. Khi local batch cuối nhỏ hơn batch chuẩn, cần cân nhắc tác động của drop_last, loss reduction và gradient accumulation.

### 2.3. Vì sao cần phân chia dữ liệu đúng?

Nếu mọi rank đọc cùng thứ tự mẫu, hệ thống vẫn chạy nhưng không tận dụng đầy đủ dữ liệu song song. Nếu rank xử lý số batch khác nhau trong khi DDP đang chờ collective gradient, tiến trình có thể bị treo. Nếu sampler padding dữ liệu mà metric không loại bản sao, validation metric có thể bị lệch.

Mục tiêu phân chia dữ liệu là:

- Mỗi rank nhận một shard phù hợp.
- Số bước đồng bộ giữa các rank nhất quán.
- Shuffle thay đổi theo epoch nhưng tái lập được.
- Không vô tình lặp hoặc bỏ mẫu ngoài chính sách đã chọn.
- Evaluation phản ánh đúng tập mẫu cần đánh giá.

## 3. Dataset trong PyTorch

### 3.1. Map-style dataset

Map-style dataset cung cấp số lượng phần tử và cách truy cập bằng index:

~~~python
from torch.utils.data import Dataset


class ExampleDataset(Dataset):
    def __init__(self, features, labels):
        self.features = features
        self.labels = labels

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, index):
        return self.features[index], self.labels[index]
~~~

Vì dataset có các phương thức length và getitem, sampler có thể tạo thứ tự index trước rồi DataLoader tải mẫu theo thứ tự đó. `DistributedSampler` được thiết kế chủ yếu cho loại dataset này.

### 3.2. Iterable-style dataset

Iterable dataset cung cấp iterator thay vì truy cập theo index:

~~~python
from torch.utils.data import IterableDataset


class StreamDataset(IterableDataset):
    def __iter__(self):
        for record in read_stream():
            yield record
~~~

Kiểu này thường dùng cho stream, dữ liệu lớn đọc tuần tự, nguồn sự kiện hoặc shard file. Không thể áp dụng `DistributedSampler` như với map-style dataset vì không có index space chuẩn để sampler phân hoạch.

### 3.3. Chọn loại dataset

| Tiêu chí | Map-style | Iterable-style |
|---|---|---|
| Truy cập | Theo index | Theo iterator |
| Độ dài | Thường có | Có thể không biết |
| Random shuffle | Sampler có thể xáo index | Tự thiết kế buffer/shard shuffle |
| Distributed partition | `DistributedSampler` | Tự shard theo rank và worker |
| Phù hợp | Dataset đã lập chỉ mục | Stream, file shard, dữ liệu tuần tự lớn |

Nếu nguồn dữ liệu có thể chia thành file/shard trước, iterable dataset vẫn có thể shuffle ở cấp shard rồi shuffle trong buffer. Shuffle buffer hữu hạn không tương đương permutation toàn bộ dataset.

## 4. DistributedSampler hoạt động như thế nào?

### 4.1. Khởi tạo sampler

Một cấu hình phổ biến:

~~~python
from torch.utils.data.distributed import DistributedSampler


sampler = DistributedSampler(
    dataset,
    num_replicas=world_size,
    rank=rank,
    shuffle=True,
    seed=base_seed,
    drop_last=False,
)
~~~

Các tham số chính:

- `dataset`: map-style dataset cần phân chia.
- `num_replicas`: tổng số rank.
- `rank`: rank hiện tại.
- `shuffle`: có tạo permutation mới cho epoch hay không.
- `seed`: seed chung dùng tạo thứ tự toàn cục.
- `drop_last`: cách xử lý khi số mẫu không chia hết cho số rank.

Trong DDP, sampler có thể tự lấy world size và rank từ process group. Truyền tường minh giúp code và cấu hình dễ kiểm tra hơn.

### 4.2. Thứ tự index toàn cục

Khi shuffle được bật, sampler tạo permutation của các index dựa trên seed và epoch. Các rank phải dùng cùng seed và cùng epoch để tạo cùng thứ tự toàn cục trước khi phân chia.

Sau đó mỗi rank lấy phần index của mình theo rank. Về mặt khái niệm, nếu danh sách đã cân bằng có dạng:

\[
I=[i_0,i_1,\ldots,i_{L-1}],
\]

thì rank r nhận:

\[
I_r=I[r::W].
\]

Trong đó W là world size. Đây là cách diễn giải phân hoạch theo stride.

### 4.3. Ví dụ chia shard

Giả sử dataset có 12 index, world size bằng 3 và permutation hiện tại là:

\[
I=[8,2,10,1,6,0,11,4,9,3,7,5].
\]

Các rank nhận:

| Rank | Index |
|---:|---|
| 0 | 8, 1, 11, 3 |
| 1 | 2, 6, 4, 7 |
| 2 | 10, 0, 9, 5 |

Mỗi rank nhận 4 mẫu. Hợp của các shard chứa đủ 12 index, không trùng nhau trong ví dụ này.

### 4.4. Dataset size không chia hết world size

Nếu số mẫu N không chia hết cho world size W, sampler cần chính sách để số mẫu mỗi rank bằng nhau.

Với `drop_last=False`, `DistributedSampler` mặc định padding bằng cách lặp một số index để tổng số index chia hết cho world size.

Với `drop_last=True`, sampler bỏ bớt phần cuối danh sách để tổng số index chia hết cho world size.

Ví dụ N=10, W=3:

| Cấu hình sampler | Tổng index sau xử lý | Số index mỗi rank | Hệ quả |
|---|---:|---:|---|
| `drop_last=False` | 12 | 4 | Có 2 lượt index padding |
| `drop_last=True` | 9 | 3 | Bỏ 1 mẫu khỏi epoch |

Với padding, mỗi rank có cùng số mẫu và số batch dễ đồng bộ. Tuy nhiên, một số mẫu được tính nhiều lần trong epoch đó. Với drop, không có bản sao padding nhưng một phần dữ liệu không được dùng trong epoch.

### 4.5. Padding không có nghĩa là lỗi

Padding là chính sách có chủ đích để chia đều số phần tử. Trong training, bản sao có thể chấp nhận được nếu ta hiểu rằng một số mẫu có trọng số xuất hiện cao hơn đôi chút ở epoch đó. Qua các epoch với shuffle khác nhau, phần mẫu được padding có thể thay đổi.

Trong evaluation, bản sao có thể làm metric bị tính trùng nếu ta cộng số đúng và tổng số mẫu trực tiếp. Khi cần metric chính xác trên toàn bộ tập, phải xử lý bản sao hoặc dùng sampler không padding.

## 5. Hai tham số drop_last khác nhau

Đây là nguồn lỗi phổ biến vì drop_last xuất hiện ở cả sampler và DataLoader.

### 5.1. `DistributedSampler(drop_last=...)`

Tham số này quyết định cách sampler cân bằng số index giữa các rank:

- `False`: thêm index lặp để chia đều.
- `True`: bỏ phần index dư để chia đều.

Nó tác động đến tập index của mỗi rank trước khi DataLoader gom batch.

### 5.2. `DataLoader(drop_last=...)`

Tham số này quyết định cách DataLoader xử lý batch cuối cùng trên từng rank:

- `False`: giữ batch cuối dù có ít mẫu hơn batch size.
- `True`: bỏ batch cuối nếu batch đó không đủ kích thước.

Nó tác động đến batch cuối của mỗi rank, sau khi sampler đã tạo danh sách index.

### 5.3. Ví dụ kết hợp

Giả sử N=10, W=3, local batch size bằng 2.

| Sampler drop_last | Số mẫu mỗi rank sau sampler | DataLoader drop_last=False | DataLoader drop_last=True |
|---|---:|---|---|
| False | 4 | 2 batch × 2 mẫu | 2 batch × 2 mẫu |
| True | 3 | 1 batch × 2 + 1 batch × 1 | 1 batch × 2; bỏ 1 mẫu/rank |

Trong ví dụ này, sampler padding 10 thành 12 index, sau đó mỗi rank có 4 mẫu. Nếu sampler drop tail, 10 thành 9 index, mỗi rank có 3 mẫu. DataLoader có thể tiếp tục bỏ batch lẻ cuối cùng.

### 5.4. Chọn cấu hình nào?

Training thường ưu tiên số bước đồng bộ như nhau. Một cấu hình phổ biến là sampler `drop_last=False` và DataLoader `drop_last=True` khi muốn batch size cố định. Nhưng điều này có thể bỏ thêm mẫu ở batch cuối, nên phải tính ngân sách dữ liệu thực tế.

Với batch normalization hoặc mô hình phụ thuộc batch shape, batch cuối quá nhỏ có thể gây vấn đề; `DataLoader(drop_last=True)` có thể hữu ích. Nếu dữ liệu hiếm hoặc dataset nhỏ, việc bỏ mẫu có thể gây mất cân bằng đáng kể.

Không có cấu hình mặc định đúng cho mọi bài toán. Hãy ghi rõ số mẫu bị padding, số mẫu bị bỏ và số optimizer steps mỗi epoch.

## 6. Shuffle đúng cách giữa các epoch

### 6.1. Vì sao shuffle?

Shuffle giúp giảm sự phụ thuộc vào thứ tự dữ liệu gốc. Nếu dữ liệu được sắp theo lớp, thời gian hoặc nguồn, không shuffle có thể tạo các đoạn mini-batch lệch phân phối.

Trong distributed training, shuffle phải phối hợp giữa các rank. Nếu mỗi rank tự shuffle toàn bộ dataset độc lập rồi lấy dữ liệu, có thể tạo overlap hoặc bỏ sót mẫu.

### 6.2. `sampler.set_epoch(epoch)`

Khi dùng `DistributedSampler(shuffle=True)`, cần gọi:

~~~python
for epoch in range(num_epochs):
    sampler.set_epoch(epoch)

    for batch in train_loader:
        train_step(batch)
~~~

`set_epoch` cập nhật epoch mà sampler dùng khi tạo permutation. Nếu không gọi, sampler có thể tái sử dụng cùng một thứ tự qua các epoch.

Phải gọi `set_epoch` trước khi tạo iterator của DataLoader trong epoch đó. Gọi sau khi đã bắt đầu vòng lặp không thay đổi thứ tự đã được tạo.

### 6.3. Seed của sampler phải giống nhau trên mọi rank

Để mọi rank tạo cùng permutation toàn cục rồi lấy các lát khác nhau, sampler phải dùng cùng seed và cùng epoch. Không đặt seed bằng base seed cộng rank cho `DistributedSampler`: các rank sẽ tạo permutation khác nhau và có thể overlap hoặc bỏ sót dữ liệu.

Rank khác nhau được thể hiện qua tham số rank, không phải bằng cách đổi seed sampler.

### 6.4. Shuffle của DataLoader

Khi truyền sampler vào DataLoader, đặt `shuffle=False`:

~~~python
train_loader = DataLoader(
    dataset,
    batch_size=local_batch_size,
    sampler=sampler,
    shuffle=False,
)
~~~

Không truyền đồng thời sampler và shuffle bật. Sampler đã quyết định thứ tự index; DataLoader chỉ gom index thành batch và tải dữ liệu.

### 6.5. Shuffle theo cấp độ

Một pipeline có thể có nhiều tầng shuffle:

1. Shuffle thứ tự shard/file.
2. Shuffle thứ tự sample trong shard.
3. Shuffle index ở sampler.
4. Shuffle buffer trong iterable stream.

Không nên vô tình shuffle cùng dữ liệu ở nhiều tầng bằng các RNG độc lập không kiểm soát. Ghi lại seed và thứ tự áp dụng để có thể tái lập.

## 7. Random seed và reproducibility

### 7.1. Các nguồn ngẫu nhiên

Trong distributed training, kết quả có thể phụ thuộc vào:

- Seed tạo permutation của sampler.
- Seed của PyTorch trên mỗi rank.
- Seed của Python random.
- Seed của NumPy.
- Seed của từng DataLoader worker.
- Random augmentation.
- Dropout và các stochastic layers.
- CUDA kernels và collective operations.

Đặt một seed duy nhất ở đầu chương trình chưa chắc kiểm soát mọi nguồn ngẫu nhiên.

### 7.2. Seed chung và seed theo rank

Cần phân biệt hai mục tiêu:

**Thứ tự dữ liệu:** tất cả rank dùng cùng sampler seed và cùng epoch để tạo cùng global permutation trước khi chia shard.

**Random stream cục bộ:** các rank/worker có thể dùng seed khác nhau để augmentation và random transforms không tạo cùng chuỗi ngẫu nhiên.

Mỗi rank có thể dùng process seed riêng để các stochastic layers như dropout không nhất thiết tạo cùng random stream. Với DDP, tham số mô hình ban đầu được đồng bộ từ rank 0 theo cấu hình mặc định; sampler vẫn phải dùng seed chung để các rank tạo cùng permutation trước khi chia shard:

~~~python
import random
import numpy as np
import torch


def seed_process(base_seed, rank):
    rank_seed = base_seed + rank
    random.seed(rank_seed)
    np.random.seed(rank_seed % (2**32))
    torch.manual_seed(rank_seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed(rank_seed)
~~~

Ví dụ:

- `sampler_seed = base_seed` dùng chung mọi rank.
- `worker_generator_seed = base_seed + rank` để khởi tạo DataLoader workers của từng rank.
- Worker seed được PyTorch tạo từ generator; `worker_init_fn` dùng `torch.initial_seed()` để seed Python/NumPy.

### 7.3. Seed worker

~~~python
import random
import numpy as np
import torch


def seed_worker(worker_id):
    worker_seed = torch.initial_seed() % (2**32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)
~~~

DataLoader tạo seed riêng cho worker. Hàm trên đồng bộ seed đó sang Python và NumPy để các augmentation sử dụng những RNG này có thể tái lập.

### 7.4. Generator riêng cho DataLoader

~~~python
data_generator = torch.Generator()
data_generator.manual_seed(base_seed + rank)
~~~

Truyền generator vào DataLoader để kiểm soát quá trình tạo seed worker. Không dùng generator rank-specific này làm seed cho `DistributedSampler`.

### 7.5. Persistent workers

Khi `persistent_workers=True`, worker process sống qua nhiều epoch. `worker_init_fn` chỉ chạy khi worker được tạo, không chạy lại mỗi epoch.

Nếu augmentation cần random stream mới mỗi epoch, worker RNG liên tục tiến lên có thể đủ cho nhiều use case, nhưng reproducibility theo epoch và sample key sẽ khó kiểm soát hơn. Khi cần kết quả xác định theo sample/epoch, dùng stateless seed được suy ra từ base seed, epoch, rank và record key, hoặc truyền epoch qua cơ chế chia sẻ trạng thái an toàn cho worker.

### 7.6. Determinism có giới hạn

Có thể bật deterministic algorithms để tăng khả năng tái lập, nhưng một số operation không có deterministic implementation hoặc chậm hơn. Kết quả cũng có thể khác giữa phiên bản PyTorch, CUDA, driver và phần cứng. Vì vậy, cần ghi lại environment, phiên bản thư viện, seed và cấu hình distributed cùng checkpoint.

## 8. DataLoader cho DDP

### 8.1. Cấu hình cơ bản

~~~python
from torch.utils.data import DataLoader
from torch.utils.data.distributed import DistributedSampler


train_sampler = DistributedSampler(
    train_dataset,
    num_replicas=world_size,
    rank=rank,
    shuffle=True,
    seed=base_seed,
    drop_last=False,
)

train_loader = DataLoader(
    train_dataset,
    batch_size=local_batch_size,
    sampler=train_sampler,
    shuffle=False,
    num_workers=num_workers,
    pin_memory=True,
    drop_last=True,
    worker_init_fn=seed_worker,
    generator=data_generator,
    persistent_workers=(num_workers > 0),
)
~~~

Ở đây sampler padding để các rank có cùng số mẫu, còn DataLoader bỏ batch cuối không đủ kích thước. Đây là một cấu hình thường gặp khi muốn local batch cố định.

### 8.2. Vòng lặp training

~~~python
for epoch in range(num_epochs):
    train_sampler.set_epoch(epoch)
    model.train()

    for inputs, targets in train_loader:
        inputs = inputs.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)

        optimizer.zero_grad(set_to_none=True)
        logits = model(inputs)
        loss = criterion(logits, targets)
        loss.backward()
        optimizer.step()
~~~

Mỗi rank chạy vòng lặp tương ứng. DDP tự đồng bộ gradient trong backward. Không cần tự chia loss theo world size nếu dùng DDP thông thường với mean loss trên local batch cùng kích thước; nếu local batch size hoặc loss weighting khác nhau giữa rank, cần kiểm tra scaling cẩn thận.

### 8.3. Đồng bộ số batch

DDP thường giả định các rank tham gia cùng các collective theo thứ tự tương ứng. Nếu rank 0 có 100 batch còn rank 1 có 99 batch, rank 0 có thể chờ collective mà rank 1 không còn tham gia.

`DistributedSampler` giúp số index mỗi rank bằng nhau. `DataLoader(drop_last=True)` giúp số batch trên mỗi rank bằng nhau khi local sample count giống nhau.

Với iterable datasets, nguồn stream hoặc filtering khiến số mẫu khác nhau, cần thiết kế shard và termination đồng bộ. Có thể cân nhắc `DDP.join()` cho một số vòng lặp có số input không đều, nhưng phải hiểu semantics của join và các collective tùy chỉnh; nó không thay thế việc thiết kế data partition đúng.

### 8.4. Cập nhật scheduler theo step

Nếu learning rate scheduler được cập nhật mỗi optimizer step, mọi rank cần gọi cùng số lần và theo cùng lịch. Nếu scheduler theo epoch, mọi rank cần đồng bộ epoch. Không để một rank bỏ batch hoặc skip update theo điều kiện riêng mà không xử lý đồng bộ.

## 9. IterableDataset và sharding thủ công

### 9.1. Vì sao cần sharding kép?

Với `IterableDataset` trong DDP, có hai tầng song song:

- Nhiều rank/process.
- Nhiều DataLoader workers trong mỗi rank.

Nếu mỗi worker đọc toàn bộ stream, dữ liệu sẽ bị lặp theo số rank nhân số worker. Phải shard theo cả rank lẫn worker.

### 9.2. Công thức global worker ID

Giả sử mỗi rank có K DataLoader workers. Worker local ID trong rank là w, rank là r. Có thể định nghĩa:

\[
\operatorname{global\_worker\_id}=rK+w,
\]

\[
\operatorname{total\_workers}=WK,
\]

với W là world size.

Mỗi global worker nhận một phần riêng của stream. Nếu num_workers bằng 0, mỗi rank vẫn là một consumer; khi đó xem K=1 và local worker ID bằng 0.

### 9.3. Ví dụ iterable dataset có strided sharding

~~~python
from torch.utils.data import IterableDataset, get_worker_info


class ShardedRangeDataset(IterableDataset):
    def __init__(self, start, end, rank, world_size, num_workers_per_rank):
        self.start = start
        self.end = end
        self.rank = rank
        self.world_size = world_size
        self.num_workers_per_rank = max(1, num_workers_per_rank)

    def __iter__(self):
        worker = get_worker_info()

        if worker is None:
            local_worker_id = 0
        else:
            local_worker_id = worker.id

        global_worker_id = (
            self.rank * self.num_workers_per_rank + local_worker_id
        )
        total_workers = (
            self.world_size * self.num_workers_per_rank
        )

        for index in range(self.start + global_worker_id, self.end, total_workers):
            yield index
~~~

Ví dụ minh họa cách phân chia một range đã biết. Với stream thực, nguồn dữ liệu cần hỗ trợ partition hoặc mỗi worker cần lọc record theo shard key. Không nên để tất cả worker đọc và decode toàn bộ dữ liệu lớn rồi mới bỏ phần không thuộc shard, vì sẽ lãng phí I/O và CPU.

### 9.4. Sharding theo file hoặc partition key

Nếu dữ liệu nằm trong nhiều file, có thể:

1. Tạo danh sách file/shard toàn cục.
2. Shuffle danh sách shard bằng seed chung.
3. Chia shard theo global worker ID.
4. Mỗi worker đọc các shard được giao.
5. Shuffle record trong một buffer hữu hạn nếu cần.

Đây thường là cách hiệu quả hơn so với mỗi worker đọc cùng stream rồi lọc bằng modulo.

### 9.5. Tránh nhân đôi dữ liệu

Mỗi record nên có stable ID hoặc shard key. Trong debug, ghi log:

- Rank.
- Worker ID.
- Shard/file.
- Record key đầu và cuối.
- Số record đã đọc.

Sau đó kiểm tra giao giữa các shard. Với stream có retry hoặc at-least-once delivery, cần thêm cơ chế deduplicate hoặc checkpoint offset phù hợp.

## 10. Validation và test trong distributed training

### 10.1. Không nhất thiết shuffle validation

Validation/test thường đặt `shuffle=False` để thứ tự ổn định và dễ đối chiếu prediction với record key. Có thể dùng `DistributedSampler(shuffle=False)` để chia dữ liệu giữa rank.

### 10.2. Padding có thể làm metric bị đếm trùng

Nếu N không chia hết world size và sampler dùng `drop_last=False`, sampler có thể lặp index để cân bằng số mẫu mỗi rank. Nếu cộng local correct/total rồi all-reduce, bản sao sẽ được tính nhiều lần.

Ví dụ, 10 mẫu trên 3 rank có thể tạo 12 lượt xử lý. Nếu hai mẫu bị lặp đều đúng, accuracy tính từ 12 lượt có thể khác accuracy thực trên 10 mẫu.

### 10.3. Các cách xử lý evaluation

**Cách 1: rank 0 đánh giá toàn bộ dataset.** Dễ đảm bảo không trùng, nhưng không tận dụng compute của mọi rank. Có thể dùng module gốc thay cho DDP wrapper khi muốn tránh forward collectives trong khi các rank khác chờ.

**Cách 2: sampler không padding.** Chia index không trùng nhau, mỗi rank có thể có số mẫu khác nhau. Chạy evaluation bằng module đã đồng bộ mà không gọi collective trong forward, sau đó all-reduce tổng số đúng và tổng số mẫu một lần ở cuối. Cần bảo đảm không có BatchNorm cập nhật trạng thái và không có forward collective giữa các rank.

**Cách 3: giữ padding nhưng gắn validity mask hoặc record key.** Loại các lượt padding khỏi metric trước khi cộng tổng. Cần biết chính xác index nào là bản sao padding; không thể suy ra chỉ từ prediction.

### 10.4. Ví dụ sampler không padding cho evaluation

~~~python
from torch.utils.data import Sampler


class DistributedEvalSampler(Sampler):
    def __init__(self, dataset, rank, world_size):
        self.dataset = dataset
        self.rank = rank
        self.world_size = world_size

    def __iter__(self):
        return iter(range(self.rank, len(self.dataset), self.world_size))

    def __len__(self):
        remaining = len(self.dataset) - self.rank
        if remaining <= 0:
            return 0
        return (remaining + self.world_size - 1) // self.world_size
~~~

Sampler này không padding và không shuffle. Một số rank có thể có nhiều hơn rank khác tối đa một mẫu. Khi dùng nó, evaluation forward nên gọi module gốc (nếu đang bọc DDP) hoặc một module không phát sinh collective trong forward, rồi mới all-reduce metric sau khi mọi rank hoàn tất local loop.

### 10.5. All-reduce metric đúng cách

~~~python
import torch
import torch.distributed as dist


def reduce_accuracy_counts(local_correct, local_total, device):
    counts = torch.tensor(
        [local_correct, local_total],
        dtype=torch.float64,
        device=device,
    )

    dist.all_reduce(counts, op=dist.ReduceOp.SUM)

    global_correct = counts[0].item()
    global_total = counts[1].item()

    accuracy = (
        global_correct / global_total
        if global_total > 0
        else float("nan")
    )

    return accuracy, int(global_total)
~~~

Mỗi rank tính local counts từ các sample duy nhất được giao. Sau khi hoàn tất local evaluation, tất cả rank gọi all-reduce đúng một lần. Không lấy trung bình các local accuracies nếu số mẫu mỗi rank khác nhau; phải cộng numerator và denominator trước rồi mới chia.

## 11. Weighted sampling và class imbalance

### 11.1. Vì sao sampler mặc định chưa giải quyết imbalance?

`DistributedSampler` phân chia index và shuffle, nhưng không tự cân bằng số lượng class. Nếu dataset lệch lớp, mỗi rank có thể nhận shard có tỷ lệ class khác nhau trong một epoch, đặc biệt với dataset nhỏ.

### 11.2. WeightedRandomSampler

`WeightedRandomSampler` lấy mẫu theo trọng số và thường được dùng trong single-process training. Không thể truyền đồng thời `WeightedRandomSampler` và `DistributedSampler` vào DataLoader.

Trong distributed setting, cần một chiến lược rõ:

- Tạo global weighted index sequence rồi chia sequence cho rank.
- Xây dựng custom distributed weighted sampler.
- Dùng loss weighting thay vì oversampling.
- Tổ chức shard có stratification nếu dữ liệu cho phép.

### 11.3. Cẩn trọng với replacement

Oversampling có replacement có thể chọn cùng một sample nhiều lần. Nếu mỗi rank tự lấy mẫu weighted độc lập, overlap giữa rank có thể tăng. Cần xác định liệu lặp mẫu là mục tiêu có chủ đích hay lỗi partition.

### 11.4. Ghi nhận phân phối shard

Trong debug, nên log class histogram trên mỗi rank và trên toàn epoch. Nếu dùng weighted sampling, kiểm tra cả phân phối thực tế và effective sample weights. Đừng giả định mỗi rank có tỷ lệ lớp giống hệt nhau nếu không có stratified partition.

## 12. Các lỗi thường gặp và cách chẩn đoán

### 12.1. Quên `set_epoch`

**Triệu chứng:** các epoch lặp lại cùng thứ tự index.

**Nguyên nhân:** sampler dùng cùng seed và epoch mặc định.

**Cách xử lý:** gọi `sampler.set_epoch(epoch)` trước khi tạo iterator mỗi epoch.

### 12.2. Seed sampler khác nhau theo rank

**Triệu chứng:** rank overlap hoặc bỏ sót index ngoài dự kiến.

**Nguyên nhân:** mỗi rank tạo permutation toàn cục khác nhau.

**Cách xử lý:** dùng cùng sampler seed ở mọi rank; rank tự xác định shard.

### 12.3. Dùng cả sampler và `shuffle=True`

**Triệu chứng:** lỗi cấu hình DataLoader hoặc thứ tự dữ liệu không như mong đợi.

**Nguyên nhân:** hai cơ chế cùng cố điều khiển thứ tự index.

**Cách xử lý:** khi có sampler, đặt `shuffle=False`.

### 12.4. Nhầm hai `drop_last`

**Triệu chứng:** số mẫu thực tế mỗi epoch ít hơn dự kiến.

**Nguyên nhân:** sampler bỏ tail và DataLoader tiếp tục bỏ batch cuối.

**Cách xử lý:** tính riêng số mẫu sau sampler và số mẫu sau batching.

### 12.5. Validation metric bị đếm trùng

**Triệu chứng:** tổng số mẫu all-reduce lớn hơn độ dài dataset.

**Nguyên nhân:** DistributedSampler padding index khi `drop_last=False`.

**Cách xử lý:** dùng no-padding evaluation sampler hoặc loại bản sao bằng validity mask/record key.

### 12.6. DDP treo ở backward

**Triệu chứng:** một số rank chờ collective mãi.

**Nguyên nhân có thể:**

- Số batch khác nhau giữa rank.
- Một rank gặp exception hoặc hết dữ liệu sớm.
- Một nhánh code bỏ backward ở một rank.
- Custom collective được gọi khác thứ tự.
- DataLoader worker bị kẹt hoặc shard stream bị cạn sớm.

**Cách xử lý:** log số batch theo rank, kiểm tra sampler/loader lengths, đồng bộ điều kiện control flow và bật distributed debug logs khi cần.

### 12.7. Worker đọc trùng stream

**Triệu chứng:** số record thực tế lớn hơn kỳ vọng, record keys lặp.

**Nguyên nhân:** chỉ shard theo rank mà quên worker, hoặc không shard theo cả hai tầng.

**Cách xử lý:** tính global worker ID và phân partition ở nguồn dữ liệu.

### 12.8. Augmentation giống nhau ngoài ý muốn

**Triệu chứng:** các rank tạo cùng crop/noise cho các mẫu khác nhau hoặc bản sao mẫu có augmentation lặp.

**Nguyên nhân:** seed Python/NumPy/torch chưa được khởi tạo đúng cho worker, hoặc mọi worker dùng cùng seed.

**Cách xử lý:** dùng worker seed do DataLoader cấp và `worker_init_fn`; nếu cần reproducibility theo sample/epoch, dùng stateless seed.

## 13. Kiểm tra partition bằng sample ID

Một cách debug hữu ích là cho dataset trả cả record key cùng input/label:

~~~python
from torch.utils.data import Dataset


class IndexedDataset(Dataset):
    def __init__(self, base_dataset):
        self.base_dataset = base_dataset

    def __len__(self):
        return len(self.base_dataset)

    def __getitem__(self, index):
        inputs, targets = self.base_dataset[index]
        return index, inputs, targets
~~~

Trong mỗi rank, ghi record keys của vài batch đầu. Sau một epoch, kiểm tra:

- Có ID trùng giữa các rank không (ngoại trừ padding được dự kiến)?
- Có ID nào không xuất hiện khi sampler `drop_last=True`?
- Mỗi rank có cùng số batch không?
- Thứ tự có thay đổi giữa epoch không?
- Chạy lại cùng seed có tái lập được thứ tự không?

Không nên log toàn bộ ID của dataset lớn trong production; dùng sample nhỏ hoặc checksum/count summaries.

## 14. Ví dụ cấu hình DDP đầy đủ

Ví dụ sau tập trung vào phần phân chia dữ liệu. Phần model và optimizer được giữ tối giản để làm rõ thứ tự khởi tạo, sampler và vòng lặp epoch.

### 14.1. Khởi tạo process group

~~~python
import os
import torch
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel as DDP


def setup_distributed():
    backend = "nccl" if torch.cuda.is_available() else "gloo"
    dist.init_process_group(backend=backend)

    rank = dist.get_rank()
    world_size = dist.get_world_size()

    if backend == "nccl":
        local_rank = int(os.environ["LOCAL_RANK"])
        torch.cuda.set_device(local_rank)
        device = torch.device("cuda", local_rank)
    else:
        local_rank = int(os.environ.get("LOCAL_RANK", 0))
        device = torch.device("cpu")

    return rank, world_size, local_rank, device
~~~

Ví dụ chọn NCCL khi có CUDA và Gloo khi chạy CPU. Với multi-GPU, mỗi process lấy local rank từ environment do torchrun cung cấp.

### 14.2. Seed và DataLoader

~~~python
import random
import numpy as np
import torch
from torch.utils.data import DataLoader
from torch.utils.data.distributed import DistributedSampler


def seed_worker(worker_id):
    worker_seed = torch.initial_seed() % (2**32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)


def build_train_loader(
    dataset,
    rank,
    world_size,
    local_batch_size,
    num_workers,
    base_seed,
):
    sampler = DistributedSampler(
        dataset,
        num_replicas=world_size,
        rank=rank,
        shuffle=True,
        seed=base_seed,       # same seed on every rank
        drop_last=False,
    )

    generator = torch.Generator()
    generator.manual_seed(base_seed + rank)

    loader = DataLoader(
        dataset,
        batch_size=local_batch_size,
        sampler=sampler,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=True,
        drop_last=True,
        worker_init_fn=seed_worker,
        generator=generator,
        persistent_workers=(num_workers > 0),
    )

    return sampler, loader
~~~

Seed cho sampler giống nhau trên mọi rank. Generator của DataLoader có seed theo rank để worker RNG streams khác nhau. Hai seed phục vụ hai mục đích khác nhau.

### 14.3. Training loop và cleanup

~~~python
def train_distributed(
    model,
    train_dataset,
    criterion,
    num_epochs,
    rank,
    world_size,
    device,
    local_batch_size,
    num_workers,
    base_seed,
    learning_rate,
):
    sampler, loader = build_train_loader(
        dataset=train_dataset,
        rank=rank,
        world_size=world_size,
        local_batch_size=local_batch_size,
        num_workers=num_workers,
        base_seed=base_seed,
    )

    model = model.to(device)
    if device.type == "cuda":
        model = DDP(model, device_ids=[device.index])
    else:
        model = DDP(model)

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=learning_rate,
    )

    for epoch in range(num_epochs):
        sampler.set_epoch(epoch)
        model.train()

        for record_keys, inputs, targets in loader:
            inputs = inputs.to(device, non_blocking=True)
            targets = targets.to(device, non_blocking=True)

            optimizer.zero_grad(set_to_none=True)
            logits = model(inputs)
            loss = criterion(logits, targets)
            loss.backward()
            optimizer.step()

    return model
~~~

Đoạn loop giả định dataset đã được bọc bằng `IndexedDataset` và trả (record_key, inputs, targets). Gọi `seed_process(base_seed, rank)` trước khi tạo model; sau khi bọc DDP, tham số ban đầu được đồng bộ từ rank 0. Optimizer được tạo sau khi model đã chuyển device và bọc DDP để tham số optimizer khớp với module đang huấn luyện. Ví dụ minh họa sampler lifecycle; chương trình thực tế còn cần quản lý checkpoint, exception và teardown.

Khi kết thúc chương trình, gọi dist.destroy_process_group() trong khối cleanup sau khi mọi rank hoàn thành. Nếu có exception, cần đảm bảo tiến trình còn lại được kết thúc đúng cách thay vì để một rank chờ vô hạn.

## 15. Bài tập thực hành

### Bài 1. Chia shard

Dataset có 17 mẫu, world size bằng 4.

1. Với sampler `drop_last=False`, cần tổng cộng bao nhiêu index sau padding?
2. Mỗi rank nhận bao nhiêu index?
3. Có bao nhiêu lượt index padding?
4. Với `drop_last=True`, có bao nhiêu index được giữ lại?

### Bài 2. Hai tham số drop_last

Dataset có 23 mẫu, world size bằng 2, local batch size bằng 4.

1. Nếu sampler `drop_last=False`, mỗi rank nhận bao nhiêu mẫu?
2. Nếu DataLoader `drop_last=True`, mỗi rank chạy bao nhiêu batch?
3. Bao nhiêu lượt mẫu bị bỏ bởi DataLoader?
4. Giải thích vì sao đây là hai giai đoạn khác nhau.

### Bài 3. Shuffle theo epoch

Một nhóm DDP dùng `DistributedSampler(shuffle=True, seed=123)`.

1. Vì sao mọi rank phải dùng cùng sampler seed?
2. `set_epoch(0)` và `set_epoch(1)` có vai trò gì?
3. Điều gì có thể xảy ra nếu không gọi `set_epoch`?
4. Vì sao không nên cộng rank vào sampler seed?

### Bài 4. IterableDataset

Có 4 rank, mỗi rank có 3 DataLoader workers.

1. Tổng số consumer là bao nhiêu?
2. Với rank 2 và worker local ID 1, global worker ID là bao nhiêu?
3. Công thức global worker ID tổng quát là gì?
4. Vì sao chỉ shard theo rank là chưa đủ?

### Bài 5. Validation không padding

Dataset validation có 101 mẫu và world size bằng 4.

1. Nếu dùng DistributedSampler `drop_last=False`, tổng số lượt xử lý là bao nhiêu?
2. Có bao nhiêu lượt padding?
3. Vì sao cộng local correct/total trực tiếp có thể làm metric sai?
4. Nêu hai cách tránh đếm trùng.

### Bài 6. Chẩn đoán DDP hang

Training treo ở backward sau vài epoch. Rank 0 báo 100 batch, rank 1 báo 99 batch.

1. Vì sao DDP có thể treo?
2. Kiểm tra cấu hình sampler và DataLoader nào trước?
3. `DistributedSampler` và DataLoader `drop_last` nên được chọn thế nào để số batch cân bằng?
4. Nếu dùng IterableDataset, cần kiểm tra thêm điều gì?

### Gợi ý tự đối chiếu

**Bài 1.**

Với N=17, W=4, padding đưa tổng index lên \(4\lceil17/4\rceil=20\). Mỗi rank nhận 5 index; có 3 lượt index padding. Nếu sampler `drop_last=True`, giữ \(4\lfloor17/4\rfloor=16\) index.

**Bài 2.**

Với sampler `drop_last=False`, 23 mẫu được padding thành 24, mỗi rank nhận 12. DataLoader batch size 4 nên có 3 batch mỗi rank, không bỏ mẫu ở batch cuối. Nếu sampler `drop_last=True`, chỉ giữ 22 mẫu, mỗi rank 11; DataLoader `drop_last=True` giữ 8 mẫu/rank và bỏ 3 mẫu/rank ở batch cuối. Điều này cho thấy sampler xử lý chia rank, DataLoader xử lý batch local.

**Bài 3.**

Cùng seed giúp các rank tạo cùng global permutation rồi lấy shard khác nhau. `set_epoch` đưa epoch vào seed sequence để mỗi epoch có thứ tự mới. Không gọi set_epoch có thể lặp cùng thứ tự. Nếu cộng rank vào sampler seed, các rank tạo permutation khác nhau, gây overlap/omission.

**Bài 4.**

Tổng consumer = 4 × 3 = 12. Với rank 2 và worker 1: global worker ID = 2 × 3 + 1 = 7. Công thức là \(rK+w\). Chỉ shard theo rank khiến ba worker trong cùng rank đọc cùng shard và lặp dữ liệu.

**Bài 5.**

Sampler padding đưa 101 mẫu lên 104 lượt, có 3 lượt padding. Nếu all-reduce correct/total trực tiếp, các mẫu lặp được tính thêm. Có thể dùng no-padding sampler và all-reduce counts; hoặc dùng padding nhưng loại lượt duplicate bằng record key/validity mask.

**Bài 6.**

Một rank hết input sớm nên không tham gia collective gradient mà rank khác đang chờ. Kiểm tra sampler num_replicas, rank, drop_last, DataLoader drop_last, filtering và số batch từng rank. Với IterableDataset, kiểm tra sharding theo cả rank và worker, nguồn stream, điều kiện kết thúc và lỗi worker.

## 16. Checklist phân chia dữ liệu và shuffle

- **Xác định dataset type:** map-style hay iterable-style.
- **Xác định topology:** rank, world size, local rank và số worker mỗi rank.
- **Dùng sampler đúng:** `DistributedSampler` cho map-style dataset.
- **Đồng bộ sampler seed:** mọi rank dùng cùng seed và epoch.
- **Gọi `set_epoch`:** trước iterator của mỗi epoch.
- **Tắt DataLoader shuffle:** đặt `shuffle=False` khi truyền sampler.
- **Hiểu padding/drop:** ghi số index lặp hoặc bị bỏ.
- **Tách hai drop_last:** sampler xử lý shard, DataLoader xử lý batch.
- **Kiểm tra step count:** mọi rank có số backward/optimizer steps tương ứng.
- **Seed worker:** đồng bộ Python/NumPy với worker seed của PyTorch.
- **Iterable sharding:** phân chia cả rank và worker.
- **Evaluation:** tránh đếm trùng padding; cộng counts thay vì trung bình local metrics.
- **Weighted sampling:** thiết kế global partition hoặc custom distributed sampler.
- **Audit record keys:** kiểm tra overlap, omission và epoch order.
- **Tái lập:** lưu seed, sampler config, world size, batch size và phiên bản thư viện.

**Ghi nhớ:** `DistributedSampler` tạo một thứ tự index chung rồi chia thành shard theo rank. Cùng sampler seed và `set_epoch(epoch)` giúp các rank thống nhất permutation nhưng đổi thứ tự giữa các epoch. `DistributedSampler.drop_last` quyết định padding hay bỏ index để cân bằng rank; `DataLoader.drop_last` quyết định có giữ batch local cuối hay không. Map-style dataset có thể dùng sampler chuẩn, còn IterableDataset phải tự shard theo cả rank và worker. Khi đánh giá, cần xử lý index padding để metric không đếm mẫu lặp. Hãy kiểm tra record keys, số batch mỗi rank và seed lifecycle để tránh duplicate, omission và DDP hang.

