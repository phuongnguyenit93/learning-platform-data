# Quản lý seed và lặp lại thực nghiệm với nhiều lần chạy

Một kết quả Deep Learning có thể thay đổi dù giữ nguyên kiến trúc, dữ liệu và siêu tham số. Nguyên nhân thường đến từ **khởi tạo trọng số, thứ tự minibatch, augmentation ngẫu nhiên, dropout, thuật toán trên GPU và cách chia dữ liệu**. Vì vậy, một lần chạy duy nhất chưa đủ để kết luận mô hình A tốt hơn mô hình B. Quản lý seed và lặp lại thực nghiệm giúp đo mức biến thiên do ngẫu nhiên, phát hiện kết quả may rủi và làm cho quy trình có thể tái lập.

Bài học thuộc chương **Thiết kế thực nghiệm** của mô-đun **AI_DEEP_LEARNING**. Mô-đun hướng tới thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm. Các nguyên tắc về seed dưới đây áp dụng cho mọi modality, nhưng cách chia dữ liệu và tạo mẫu phải tôn trọng cấu trúc của từng loại.

> **Nguyên tắc:** Seed cố định giúp tái tạo một phần các lựa chọn ngẫu nhiên trong cùng môi trường; nó **không bảo đảm** mọi phép tính luôn bit-for-bit giống nhau trên mọi GPU, phiên bản thư viện hoặc hệ điều hành. Nhiều seed cho biết độ nhạy của kết quả với ngẫu nhiên; chúng không tự thay thế kiểm soát dữ liệu, thiết kế split và quy trình đánh giá.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện các nguồn ngẫu nhiên trong pipeline Deep Learning và giải thích vì sao chỉ gọi `torch.manual_seed()` có thể chưa đủ.
2. Thiết lập seed cho Python, NumPy, PyTorch CPU/CUDA, DataLoader và sampler.
3. Phân biệt **reproducibility của một run**, **biến thiên giữa các seed** và **biến thiên do cách chia dataset**.
4. Thiết kế nhiều lần chạy có kiểm soát, so sánh theo cặp và báo cáo trung bình, độ lệch chuẩn hoặc khoảng tin cậy phù hợp.
5. Lưu/khôi phục RNG state trong checkpoint, xử lý worker và DDP.
6. Ghi metadata để người khác có thể hiểu, lặp lại và kiểm toán kết quả thực nghiệm.

## 2. Những nguồn ngẫu nhiên trong một thí nghiệm

Một lần chạy có thể chịu ảnh hưởng của nhiều nguồn ngẫu nhiên:

| Nguồn | Ví dụ | Cách kiểm soát thường dùng |
| --- | --- | --- |
| Khởi tạo tham số | Xavier, Kaiming, embedding ngẫu nhiên | Seed framework trước khi khởi tạo model |
| Thứ tự dữ liệu | Shuffle minibatch mỗi epoch | Generator và sampler có seed; ghi quy tắc set_epoch |
| Augmentation | Crop, flip, màu sắc, noise, time masking | Seed của worker hoặc RNG theo mẫu/epoch |
| Dropout/stochastic depth | Mask ngẫu nhiên trong forward train | RNG của PyTorch CPU/CUDA |
| Sampling âm/dương | Negative sampling cho graph hoặc retrieval | RNG và thuật toán sampling được ghi rõ |
| Khởi tạo môi trường | Hash order, thread scheduling | PYTHONHASHSEED và cấu hình runtime |
| Kernel GPU | Một số reduction/atomic operation | Deterministic algorithms nếu có hỗ trợ |
| Chia dữ liệu | Train/validation/test split, fold | Seed split riêng và quy tắc chia theo nhóm/thời gian |
| Tối ưu hóa tìm kiếm | Random search, Bayesian search | Seed và ngân sách của bộ tìm kiếm |
| Đánh giá | Sampling khi generation, bootstrap | Seed, số lần lấy mẫu và cách tổng hợp metric |

Không phải mọi nguồn ngẫu nhiên đều nên dùng chung một seed. Một thiết kế dễ kiểm soát là tách **seed của split**, **seed của lần huấn luyện**, **seed của DataLoader/augmentation** và **seed đánh giá** thành các trường riêng. Khi thay đổi một nguồn, các nguồn khác có thể giữ nguyên để tạo phép so sánh có chủ đích.

### Seed là gì?

Một bộ sinh số giả ngẫu nhiên (*pseudo-random number generator*, PRNG) dùng trạng thái nội bộ để sinh chuỗi số. Seed xác định trạng thái khởi đầu của chuỗi đó. Với cùng thuật toán, cùng seed và cùng thứ tự gọi, chuỗi số có thể được tái tạo.

Ví dụ, hai lần chạy cùng seed có thể tạo cùng trọng số ban đầu nếu dùng cùng phiên bản thuật toán khởi tạo, cùng cấu trúc model và các thao tác tiêu thụ RNG diễn ra theo cùng thứ tự. Nếu thêm một thao tác ngẫu nhiên ở đầu chương trình, trạng thái RNG tiến lên trước và các phép lấy mẫu tiếp theo có thể khác, dù seed ban đầu không đổi. Do đó, **seed giống nhau không đủ nếu trình tự tiêu thụ RNG khác nhau**.

## 3. Phân biệt ba loại biến thiên

Khi đọc kết quả nhiều lần chạy, cần biết đang đo loại biến thiên nào:

1. **Biến thiên ngẫu nhiên trong huấn luyện:** thay đổi khởi tạo, thứ tự batch, dropout, augmentation, negative sampling hoặc kernel.
2. **Biến thiên do split:** một nhóm mẫu khác rơi vào train/validation/test hoặc fold. Đây là nguồn biến thiên của cách lấy mẫu đánh giá, không chỉ của optimizer.
3. **Biến thiên môi trường:** GPU, driver, phiên bản framework, precision, thuật toán kernel, số luồng và phần cứng khác nhau.

Nếu muốn đo độ nhạy của optimizer và khởi tạo, thường giữ nguyên split rồi chạy nhiều **training seeds**. Nếu muốn ước lượng thêm độ nhạy với mẫu dữ liệu được chọn, cần thiết kế **nhiều split hoặc cross-validation** phù hợp. Không nên gộp cả hai loại biến thiên vào một con số mà không mô tả.

### Vì sao cần nhiều lần chạy?

Giả sử cùng một cấu hình có năm kết quả validation macro-F1:

$$
[0.812,\;0.826,\;0.805,\;0.831,\;0.816].
$$

Nếu chỉ báo cáo lần tốt nhất là 0.831, người đọc không biết mô hình có ổn định hay không. Trung bình và độ phân tán cho thấy bức tranh khác:

$$
\bar x=\frac{1}{n}\sum_{i=1}^{n}x_i,
\qquad
s=\sqrt{\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar x)^2}.
$$

Ở ví dụ này, trung bình xấp xỉ 0.818 và độ lệch chuẩn mẫu xấp xỉ 0.011. Đây là **ví dụ số minh họa**, không phải kết quả của một mô hình thực tế. Cần báo cáo số lần chạy và các kết quả riêng hoặc tóm tắt đủ để người đọc đánh giá mức biến thiên.

### Nhiều seed không chữa được split sai

Nếu tất cả lần chạy đều dùng cùng một split bị leakage, trung bình qua 20 seed vẫn có thể là một ước lượng sai lệch. Nếu dữ liệu ảnh có nhiều crop của cùng bệnh nhân, âm thanh có nhiều đoạn từ cùng người nói, chuỗi thời gian có các cửa sổ chồng lấn, hoặc graph có các cạnh liên quan giữa train/test, phải thiết kế split đúng **trước** khi lặp lại seed.

## 4. Thiết lập seed cho Python, NumPy và PyTorch

Một hàm seed cơ bản có thể đặt trạng thái cho các RNG phổ biến:

```python
import random
import numpy as np
import torch


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


seed_everything(1234)
```

Ý nghĩa:

- `random.seed` điều khiển module `random` của Python.
- `np.random.seed` điều khiển RNG toàn cục kiểu legacy của NumPy.
- `torch.manual_seed` đặt seed cho RNG PyTorch; gọi `torch.cuda.manual_seed_all` tường minh giúp thể hiện ý định đặt seed cho mọi GPU.

### NumPy Generator riêng

Code mới thường nên tạo `numpy.random.Generator` riêng thay vì phụ thuộc trạng thái global:

```python
import numpy as np

seed = 1234
rng = np.random.default_rng(seed)

indices = rng.permutation(100)
noise = rng.normal(loc=0.0, scale=0.1, size=(8, 16))
```

Mỗi đối tượng `Generator` có trạng thái riêng. Nếu pipeline có nhiều thành phần ngẫu nhiên, có thể tạo generator độc lập cho sampling, augmentation và phân tích để một thay đổi ở thành phần này không làm dịch chuỗi số của thành phần khác.

### Tách seed theo vai trò

Ví dụ quy ước:

| Vai trò | Seed minh họa | Giữ cố định khi nào? |
| --- | ---: | --- |
| Split dữ liệu | 100 | Giữ cố định khi đo biến thiên do training |
| Model initialization/run 1 | 1001 | Khác nhau giữa các run |
| DataLoader/run 1 | 2001 | Có thể gắn với run hoặc tách độc lập |
| Augmentation/run 1 | 3001 | Ghi rõ nếu dùng RNG riêng |
| Evaluation sampling/run 1 | 4001 | Cố định khi muốn so sánh cùng giao thức |

Các con số chỉ là ví dụ. Không có yêu cầu seed của mọi thành phần phải khác nhau; quan trọng là **quy tắc gán seed có chủ đích, được lưu và tái tạo được**.

## 5. DataLoader, shuffle và worker randomness

Trong PyTorch, `DataLoader` có thể dùng nhiều worker. Nếu augmentation trong `Dataset.__getitem__` sử dụng Python random, NumPy hoặc PyTorch RNG, cần thiết lập seed cho worker để tránh các worker bắt đầu với trạng thái giống nhau ngoài ý muốn hoặc không thể tái tạo thứ tự ngẫu nhiên.

### Generator và worker_init_fn

```python
import random
import numpy as np
import torch
from torch.utils.data import DataLoader


def seed_worker(worker_id: int) -> None:
    worker_seed = torch.initial_seed() % (2**32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)


loader_generator = torch.Generator()
loader_generator.manual_seed(2025)

# dataset là Dataset đã định nghĩa cho dự án.
loader = DataLoader(
    dataset,
    batch_size=32,
    shuffle=True,
    num_workers=4,
    worker_init_fn=seed_worker,
    generator=loader_generator,
    pin_memory=True,
)
```

Ở ví dụ trên, `generator` điều khiển RNG mà DataLoader dùng cho việc lấy mẫu và tạo seed worker trong cấu hình tương ứng; `worker_init_fn` đồng bộ seed của Python và NumPy trong từng worker theo seed PyTorch đã cấp. Khi đổi `num_workers`, thứ tự thực thi augmentation hoặc thời điểm prefetch có thể đổi. Muốn kiểm soát sâu hơn, có thể làm augmentation **stateless**, suy ra RNG từ run seed, epoch, sample identifier và augmentation identifier thay vì phụ thuộc lịch worker.

### Lưu ý với persistent_workers

Khi `persistent_workers=True`, worker được giữ lại qua các epoch; `worker_init_fn` thường chỉ chạy khi worker được khởi tạo, không tự chạy lại ở mỗi epoch. Nếu augmentation cần seed thay đổi theo epoch nhưng vẫn tái tạo được, phải truyền epoch vào dataset/worker một cách đồng bộ hoặc dùng generator/stateless transform có seed dựa trên epoch. Không giả định tạo iterator mới là mọi worker đều được khởi tạo lại.

### Shuffle không giống split

`shuffle=True` thay đổi thứ tự mẫu **trong tập đã được chọn**; nó không thay đổi việc mẫu thuộc train hay validation. Seed của DataLoader không nên bị nhầm với seed dùng để chia train/validation/test. Nếu thay seed split, tập validation khác đi và metric không còn là phép so sánh trên cùng tập.

## 6. Tính xác định trên GPU và giới hạn tái lập

Các phép tính trên GPU có thể dùng thuật toán song song, reduction hoặc atomic operation mà thứ tự cộng không cố định. Do phép cộng số thực không kết hợp tuyệt đối:

$$
(a+b)+c \ne a+(b+c)
$$

trong số học dấu phẩy động ở một số trường hợp, thứ tự thực hiện khác nhau có thể tạo sai khác nhỏ. Qua nhiều bước tối ưu, sai khác nhỏ đôi khi dẫn đến quỹ đạo huấn luyện khác.

### Cấu hình determinism thường gặp trong PyTorch

```python
import torch


def configure_determinism() -> None:
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.use_deterministic_algorithms(True)


configure_determinism()
```

Đây là cấu hình **yêu cầu** tính xác định, không phải bảo đảm mọi pipeline sẽ chạy được hoặc cho kết quả giống bit-for-bit giữa mọi môi trường:

- Một số toán tử không có implementation deterministic cho thiết bị/shape/version đang dùng; PyTorch có thể báo lỗi khi `use_deterministic_algorithms(True)`.
- Một số thao tác có thể cần cấu hình biến môi trường trước khi khởi tạo CUDA context, chẳng hạn `CUBLAS_WORKSPACE_CONFIG` theo hướng dẫn của phiên bản CUDA/PyTorch.
- Cần đặt `PYTHONHASHSEED` trước khi tiến trình Python khởi động nếu muốn cố định thứ tự hash của một số cấu trúc; gán biến này bên trong chương trình sau khi interpreter đã chạy không thay đổi hash seed hiện tại.
- Một số thư viện ngoài PyTorch có RNG riêng hoặc kernel riêng; phải đọc cách đặt seed và deterministic mode của chúng.
- Deterministic mode có thể giảm tốc độ, tăng bộ nhớ hoặc hạn chế toán tử.

Nếu cần kiểm soát từ PowerShell, biến môi trường phải được đặt **trước khi khởi chạy tiến trình Python**, ví dụ:

```powershell
$env:PYTHONHASHSEED = "1234"
$env:CUBLAS_WORKSPACE_CONFIG = ":4096:8"
python train.py --seed 1234
```

Giá trị biến môi trường và yêu cầu cụ thể phụ thuộc phiên bản CUDA/PyTorch, nên phải ghi lại và đối chiếu tài liệu môi trường đang sử dụng. Không đặt biến sau khi CUDA đã khởi tạo rồi giả định các kernel đã đọc lại cấu hình.

### Deterministic và reproducible không hoàn toàn đồng nghĩa

- **Deterministic execution:** cùng input và trạng thái trong cùng môi trường tạo cùng kết quả theo yêu cầu của thuật toán deterministic.
- **Reproducible experiment:** có thể tái dựng toàn bộ quy trình gồm dữ liệu, split, code, cấu hình, môi trường, seed, checkpoint và giao thức đánh giá.
- **Replicable finding:** nhóm khác có thể kiểm tra kết luận bằng cách triển khai/thu thập dữ liệu khác nhưng vẫn thu được kết quả tương thích trong sai số hợp lý.

Một chương trình có deterministic kernels nhưng không lưu phiên bản dataset hoặc cấu hình vẫn khó tái lập. Ngược lại, hai máy khác GPU có thể tạo kết quả rất gần nhau nhưng không bit-for-bit giống hệt.

## 7. Lặp lại nhiều run có thiết kế

### Chọn danh sách seed trước khi chạy

Không chọn seed sau khi đã xem kết quả. Nên xác định trước danh sách, ví dụ:

$$
\mathcal S=\{11,22,33,44,55\}.
$$

Mỗi seed tạo một run độc lập với trạng thái khởi tạo model tương ứng, optimizer mới, RNG/DataLoader/augmentation theo quy tắc đã định, cùng dataset version/split/preprocessing/ngân sách và cùng tiêu chí chọn checkpoint.

Nếu một run lỗi kỹ thuật, ghi trạng thái `failed` và lý do. Không âm thầm thay seed cho tới khi có kết quả đẹp. Nếu cần chạy lại một seed bị lỗi, giữ nguyên run ID/seed và lưu lịch sử lần thử để phân biệt lỗi hạ tầng với kết quả mô hình.

### Cùng seed giữa các mô hình hay seed độc lập?

Khi so sánh hai cấu hình A và B, có thể dùng **paired seeds**: chạy A và B trên cùng danh sách seed và cùng split. Sau đó tính chênh lệch theo từng seed:

$$
d_i=m_{A,i}-m_{B,i}.
$$

So sánh trung bình của $d_i$ giúp loại bớt một phần biến thiên chung do seed. Tuy nhiên, cùng một số seed không bảo đảm hai kiến trúc có cùng trọng số khởi tạo tương ứng: cấu trúc khác nhau tiêu thụ số ngẫu nhiên khác nhau. Đây là **thiết kế so sánh theo cặp ở cấp run**, không phải bảo đảm ghép từng tham số.

Nếu mục tiêu là đánh giá độ ổn định tuyệt đối của từng cấu hình, mỗi cấu hình vẫn cần đủ số run. Nếu A và B có pipeline stochastic khác nhau, ghi rõ seed được dùng ở những thành phần nào và không diễn giải quá mức tính paired.

### Cố định split khi đo biến thiên training

| Câu hỏi nghiên cứu | Split | Training seed | Cách lặp |
| --- | --- | --- | --- |
| Mô hình có nhạy với khởi tạo/optimizer không? | Cố định | Thay đổi | Nhiều run trên cùng split |
| Kết quả có nhạy với cách chia dữ liệu không? | Thay đổi có kiểm soát | Có thể cố định hoặc lặp theo từng split | Nhiều split/fold; báo cáo cả biến thiên split và seed |
| A tốt hơn B không? | Cùng split | Cùng danh sách seed theo cặp | Tính chênh lệch metric theo từng cặp |
| Hệ thống có ổn định khi đổi miền không? | Theo miền/nhóm được định nghĩa | Lặp đủ run | Báo cáo theo miền và tổng thể |

Với dữ liệu có nhóm, thời gian hoặc quan hệ, split phải phù hợp:

- Ảnh y tế: chia theo bệnh nhân, không chia crop ngẫu nhiên nếu crop cùng bệnh nhân.
- Âm thanh: cân nhắc chia theo người nói, phiên ghi, thiết bị hoặc địa điểm.
- Văn bản: tránh trùng tài liệu/đoạn gần trùng giữa split; cân nhắc thời điểm xuất bản nếu dự báo tương lai.
- Chuỗi thời gian: dùng split theo thời gian, tránh cửa sổ chồng lấn làm lộ tương lai.
- Đồ thị: kiểm soát cạnh/nút và thông tin cấu trúc có thể rò rỉ giữa train/test theo đúng tác vụ node/edge prediction.

## 8. Thống kê kết quả qua nhiều lần chạy

### Trung bình và độ lệch chuẩn mẫu

Với metric $x_1,\ldots,x_n$:

$$
\bar x=\frac{1}{n}\sum_{i=1}^{n}x_i,
\qquad
s=\sqrt{\frac{\sum_{i=1}^{n}(x_i-\bar x)^2}{n-1}}.
$$

Thông thường có thể báo cáo **mean ± sample std** cùng số run $n$. Dùng độ lệch chuẩn mẫu (mẫu số $n-1$) để mô tả độ phân tán quan sát của các run. Không gọi độ lệch chuẩn là sai số chuẩn; standard error của mean là:

$$
SE(\bar x)=\frac{s}{\sqrt n}.
$$

Độ lệch chuẩn mô tả độ phân tán giữa các lần chạy; sai số chuẩn mô tả độ không chắc chắn của trung bình theo giả định lấy mẫu phù hợp. Hai đại lượng trả lời câu hỏi khác nhau.

### Khoảng tin cậy

Nếu các run có thể xem như mẫu độc lập từ một quá trình ngẫu nhiên ổn định, khoảng tin cậy t hai phía cho trung bình có dạng:

$$
\bar x\pm t_{1-\alpha/2,n-1}\frac{s}{\sqrt n}.
$$

Với số run nhỏ, phân phối t thường phù hợp hơn việc mặc định dùng hệ số 1.96. Tuy vậy, khoảng tin cậy này vẫn dựa trên các giả định về lấy mẫu và phân phối; nếu số run rất ít hoặc metric lệch mạnh, có thể báo median/IQR hoặc bootstrap với mô tả rõ đơn vị resampling. Bootstrap trên **các run** khác bootstrap trên **các mẫu test**; không trộn hai nguồn bất định thành một khoảng tin cậy mà không giải thích.

### Báo cáo mean ± std không phải toàn bộ câu chuyện

Nên lưu hoặc trình bày số run đã lên kế hoạch, số run thành công và lý do run thất bại; metric từng run, mean, sample std và nếu phù hợp khoảng tin cậy; checkpoint được chọn theo validation; metric theo lớp/nhóm/horizon; thời gian train, số optimizer steps, chi phí GPU và mức bộ nhớ; cấu hình nào được giữ cố định và cấu hình nào thay đổi giữa các run.

**Không chỉ báo cáo run tốt nhất** khi mục tiêu là ước lượng hiệu năng điển hình. Nếu có lý do nghiệp vụ phải chọn một checkpoint triển khai, có thể chọn theo validation từ quy trình đã định và vẫn báo cáo biến thiên giữa các run.

## 9. So sánh hai mô hình bằng paired runs

Giả sử A và B được chạy với cùng 5 training seeds và cùng split:

| Seed | A: macro-F1 | B: macro-F1 | Chênh lệch A − B |
| ---: | ---: | ---: | ---: |
| 11 | 0.820 | 0.814 | +0.006 |
| 22 | 0.831 | 0.823 | +0.008 |
| 33 | 0.812 | 0.811 | +0.001 |
| 44 | 0.825 | 0.819 | +0.006 |
| 55 | 0.817 | 0.813 | +0.004 |

Đây là **bảng giả định để minh họa cách phân tích**, không phải benchmark thực tế. Chênh lệch theo cặp:

$$
d=[0.006,0.008,0.001,0.006,0.004],
\qquad
\bar d=0.005.
$$

Ta nên xem cả độ phân tán của $d_i$, không chỉ so sánh hai mean riêng. Nếu chênh lệch nhỏ so với biến thiên giữa các run, bằng chứng A tốt hơn B có thể chưa đủ mạnh. Có thể dùng paired t-test khi các giả định hợp lý, hoặc phương pháp phi tham số/bootstrap phù hợp với thiết kế; phải nêu rõ phương pháp và không coi một p-value là thước đo độ lớn hay ý nghĩa thực tiễn.

### Vì sao paired comparison hữu ích?

Nếu seed/split gây ra biến thiên chung cho cả A và B, so sánh từng cặp có thể giảm nhiễu so với xem hai tập kết quả hoàn toàn độc lập. Nhưng paired design chỉ hợp lệ khi hai run được ghép theo **một yếu tố chung có ý nghĩa** (chẳng hạn cùng split, cùng ngân sách và seed quy ước). Nếu một run A thất bại và bị bỏ nhưng B vẫn giữ, việc ghép cặp có thể mất cân bằng; cần ghi nhận và xử lý theo kế hoạch phân tích.

### Ý nghĩa thống kê và ý nghĩa thực tế

Một chênh lệch rất nhỏ có thể có ý nghĩa thống kê khi số quan sát lớn nhưng không đáng kể về mặt ứng dụng. Ngược lại, chênh lệch có ý nghĩa nghiệp vụ có thể khó xác nhận khi số run ít. Cần xét độ lớn chênh lệch, khoảng tin cậy/độ phân tán, chi phí tính toán, độ trễ, bộ nhớ, năng lượng và hiệu năng trên lớp hiếm.

## 10. Tái lập một run từ checkpoint

Để tiếp tục đúng một run sau khi bị gián đoạn, chỉ lưu `model.state_dict()` là chưa đủ. Cần lưu cả trạng thái RNG liên quan:

```python
import random
import numpy as np
import torch


def capture_rng_state():
    return {
        "python": random.getstate(),
        "numpy_global": np.random.get_state(),
        "torch_cpu": torch.get_rng_state(),
        "torch_cuda_all": (
            torch.cuda.get_rng_state_all()
            if torch.cuda.is_available() else None
        ),
    }


def restore_rng_state(state):
    random.setstate(state["python"])
    np.random.set_state(state["numpy_global"])
    torch.set_rng_state(state["torch_cpu"])
    if torch.cuda.is_available() and state["torch_cuda_all"] is not None:
        torch.cuda.set_rng_state_all(state["torch_cuda_all"])
```

Khi lưu checkpoint, có thể gắn RNG state với trạng thái model/optimizer:

```python
checkpoint = {
    "run_id": "exp_cnn_seed_22",
    "seed": 22,
    "epoch": epoch,
    "global_step": global_step,
    "model_state_dict": model.state_dict(),
    "optimizer_state_dict": optimizer.state_dict(),
    "scheduler_state_dict": scheduler.state_dict(),
    "rng_state": capture_rng_state(),
    "config": config,
}
torch.save(checkpoint, checkpoint_path)
```

Khi resume, khôi phục model, optimizer, scheduler và các bộ đếm, rồi khôi phục RNG **sau khi đã tạo/khởi tạo những đối tượng cần thiết nhưng trước khi tiếp tục các thao tác ngẫu nhiên**:

```python
checkpoint = torch.load(
    checkpoint_path,
    map_location=device,
    weights_only=False,  # chỉ với checkpoint đáng tin cậy
)

model.load_state_dict(checkpoint["model_state_dict"])
optimizer.load_state_dict(checkpoint["optimizer_state_dict"])
scheduler.load_state_dict(checkpoint["scheduler_state_dict"])

epoch = checkpoint["epoch"]
global_step = checkpoint["global_step"]
restore_rng_state(checkpoint["rng_state"])
```

`weights_only=False` chỉ nên dùng với file do nguồn đáng tin cậy tạo, vì cơ chế pickle có thể thực thi nội dung không an toàn. Nếu dùng checkpoint cho mục đích inference và không cần các đối tượng Python khác, ưu tiên cách lưu/tải state tensor phù hợp với phiên bản PyTorch.

### Những gì vẫn cần lưu thêm

RNG state ở trên chưa bao gồm mọi thứ:

- Trạng thái `torch.Generator` riêng được truyền vào DataLoader hoặc sampler.
- Trạng thái `numpy.random.Generator` được tạo từ `default_rng`.
- Trạng thái sampler và vị trí mẫu hiện tại nếu resume giữa epoch.
- RNG bên trong worker, augmentation và các thư viện bên ngoài.
- GradScaler khi dùng AMP; gradient buffers nếu checkpoint giữa accumulation.
- Trạng thái scheduler, early stopping, best metric và patience counter.

Để đơn giản hóa, nên checkpoint tại **ranh giới optimizer step** và thường là cuối epoch. Resume giữa epoch chính xác khó hơn vì DataLoader có thể đã prefetch các batch, worker RNG đã tiến lên và sampler có cursor riêng. Nếu không lưu đầy đủ những trạng thái này, hãy mô tả kết quả là **resume gần đúng từ checkpoint**, không khẳng định bit-for-bit.

## 11. Nhiều seed trong DataLoader và DistributedDataParallel

### DistributedSampler

Trong DDP, các rank phải dùng cùng seed cho `DistributedSampler` để tạo cùng một hoán vị toàn cục rồi phân chia các phần khác nhau cho từng rank. Mỗi epoch cần gọi `set_epoch(epoch)` để hoán vị thay đổi theo epoch một cách nhất quán:

```python
from torch.utils.data import DataLoader, DistributedSampler

base_seed = 2026
sampler = DistributedSampler(
    dataset,
    num_replicas=world_size,
    rank=rank,
    shuffle=True,
    seed=base_seed,  # cùng giá trị trên mọi rank
    drop_last=True,
)

loader = DataLoader(
    dataset,
    batch_size=16,
    sampler=sampler,
    num_workers=4,
)

for epoch in range(num_epochs):
    sampler.set_epoch(epoch)
    for batch in loader:
        train_step(batch)
```

Nếu không gọi `set_epoch`, sampler có thể lặp lại cùng thứ tự phân phối ở các epoch, làm giảm mức xáo trộn dự kiến.

### Seed model và seed theo rank

DDP thường cần các tiến trình bắt đầu từ cùng tham số mô hình. Một quy trình phổ biến:

1. Đặt cùng seed trước khi tạo model ở mọi rank để khởi tạo tham số nhất quán.
2. Khởi tạo/wrap DDP theo quy trình của framework.
3. Dùng seed riêng theo rank cho các luồng ngẫu nhiên cần độc lập, chẳng hạn augmentation hoặc sampling cục bộ, nếu thiết kế yêu cầu.
4. Dùng cùng seed base cho `DistributedSampler`; sampler tự chia dữ liệu theo rank.

Không đặt `base_seed + rank` **trước khi khởi tạo model** một cách máy móc nếu muốn mọi rank có cùng trọng số ban đầu. Ngược lại, cũng không nên bắt mọi rank dùng cùng RNG stream cho tất cả augmentation/dropout nếu cần các luồng stochastic độc lập. Ghi rõ seed nào dùng cho model, sampler và worker.

### Ví dụ seed theo rank

```python
import random
import numpy as np
import torch


def seed_rank_rng(base_seed: int, rank: int) -> None:
    rank_seed = base_seed + rank
    random.seed(rank_seed)
    np.random.seed(rank_seed % (2**32))
    torch.manual_seed(rank_seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(rank_seed)


# Mẫu thứ tự:
# seed_everything(base_seed)  # giống nhau trước khi tạo model trên các rank
# model = build_model().to(device)
# model = DistributedDataParallel(model, device_ids=[local_rank])
# seed_rank_rng(base_seed, rank)  # stream stochastic riêng theo rank
```

Đây là **mẫu quy ước**, không phải đoạn khởi tạo DDP hoàn chỉnh. Trong hệ thống thật cần tuân theo cách thiết lập process group, device, broadcast và DataLoader của ứng dụng. Nếu các rank dùng dropout với stream riêng, forward stochastic khác nhau giữa rank là bình thường; gradient được đồng bộ theo cơ chế DDP.

## 12. Thiết kế run ID và lưu metadata

Tên file kiểu `final.pt`, `best2.pt` hoặc `new_model.pt` không đủ để biết run được tạo từ cấu hình nào. Nên có ID và manifest có cấu trúc:

```yaml
experiment_id: cnn_image_classification_v3
run_id: cnn_image_classification_v3_seed_22
service: AI_DEEP_LEARNING
task: image_multiclass_classification
dataset:
  name: product_images
  version: snapshot_2026_04
  split_id: split_100
  split_seed: 100
model:
  architecture: resnet_variant
  config_hash: "a13f..."
training:
  seed: 22
  dataloader_seed: 2022
  augmentation_seed: 3022
  batch_size_per_device: 32
  world_size: 1
  accumulation_steps: 1
  max_epochs: 50
  optimizer: AdamW
  learning_rate: 0.0003
  scheduler: cosine
  precision: bf16
reproducibility:
  deterministic_algorithms: true
  cudnn_benchmark: false
  cudnn_deterministic: true
  python_version: "3.x"
  pytorch_version: "record exact version"
  cuda_version: "record exact version"
  gpu: "record exact model"
result:
  status: completed
  best_checkpoint: checkpoints/best.pt
  metric_name: macro_f1
  metric_value: null
```

Các giá trị trong manifest là ví dụ về **schema**, không phải dữ liệu thực của dự án. Không điền kết quả giả định vào `metric_value`; chỉ cập nhật sau khi run hoàn tất. Có thể lưu thêm Git commit, hash config, mã pipeline, phiên bản thư viện augmentation, driver, hệ điều hành và đường dẫn log.

### Cấu trúc thư mục gợi ý

```text
experiments/
  cnn_image_classification_v3/
    split_100/
      seed_11/
        config.yaml
        metrics.json
        train.log
        checkpoints/
          latest.pt
          best.pt
      seed_22/
        config.yaml
        metrics.json
        train.log
        checkpoints/
          latest.pt
          best.pt
    aggregate/
      summary.csv
      comparison.md
```

Mỗi run nên ghi `seed`, `split_id`, `run_id`, trạng thái và checkpoint. Thư mục aggregate chỉ tổng hợp những run có trạng thái được định nghĩa rõ; không bỏ run lỗi khỏi mẫu số mà không ghi lý do.

## 13. Quy trình thực hành: lặp lại một mô hình với nhiều seed

Một quy trình dễ kiểm toán:

1. **Chốt câu hỏi:** muốn đo biến thiên do khởi tạo/training hay muốn đo cả biến thiên do split?
2. **Chốt dữ liệu và split:** lưu version, hash manifest và quy tắc chia theo nhóm/thời gian.
3. **Chọn trước danh sách seed:** ví dụ 5–10 seed theo ngân sách; không chọn sau khi xem metric.
4. **Tách trạng thái mỗi run:** tạo model, optimizer, scheduler, scaler và RNG mới; không dùng lại optimizer từ run trước.
5. **Cố định giao thức:** cùng số steps/epochs, validation frequency, metric, early stopping và cách chọn checkpoint.
6. **Lưu log/checkpoint:** lưu latest/best, cấu hình, RNG state và metric theo từng run.
7. **Xác nhận run hoàn tất:** phân biệt completed, failed, interrupted và resumed.
8. **Tổng hợp:** báo mean/std hoặc median/IQR, chênh lệch theo cặp nếu so sánh mô hình, chi phí và kết quả theo nhóm.
9. **Đánh giá test:** chỉ dùng giao thức test sau khi đã chốt cấu hình/threshold/checkpoint theo validation; không chọn seed thắng theo test.
10. **Lưu báo cáo:** bảng từng run và script tổng hợp để người khác có thể kiểm tra lại.

### Ví dụ vòng chạy nhiều seed

Đoạn mã dưới đây minh họa cách khởi tạo độc lập mỗi run. `build_model`, `train_one_run` và `evaluate` là các hàm do dự án định nghĩa; ví dụ không giả định một kiến trúc hoặc dataset cụ thể.

```python
import random
import numpy as np
import torch


def seed_run(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


seeds = [11, 22, 33, 44, 55]
results = []

for run_index, seed in enumerate(seeds):
    seed_run(seed)
    model = build_model()
    optimizer = build_optimizer(model.parameters())
    scheduler = build_scheduler(optimizer)

    result = train_one_run(
        model=model,
        optimizer=optimizer,
        scheduler=scheduler,
        seed=seed,
        run_id=f"experiment_seed_{seed}",
    )
    metrics = evaluate(
        model=result["best_model"],
        validation_loader=valid_loader,
    )

    results.append({
        "run_index": run_index,
        "seed": seed,
        "metric": metrics["macro_f1"],
        "checkpoint": result["best_checkpoint"],
    })

print(results)
```

Trong pipeline thật, DataLoader generator cũng phải được khởi tạo theo quy tắc đã định cho từng run. Nếu `train_one_run` tự tạo loader, hãy truyền seed/generator vào hàm thay vì phụ thuộc RNG global một cách ẩn. Khi so sánh hai cấu hình A/B, dùng cùng danh sách seed và cùng split theo kế hoạch paired design.

## 14. Các lỗi thường gặp

1. **Chỉ đặt `torch.manual_seed`:** bỏ sót Python, NumPy, worker RNG, thư viện augmentation hoặc CUDA state.
2. **Đặt seed sau khi tạo model:** seed không thể quay ngược các phép khởi tạo đã xảy ra; đặt seed trước các thao tác cần tái tạo.
3. **Tái sử dụng model/optimizer giữa các run:** trạng thái tham số hoặc moment của optimizer rò sang lần chạy tiếp theo.
4. **Dùng một seed cho mọi thứ mà không ghi vai trò:** khó xác định thay đổi nào làm dịch RNG stream.
5. **Quên DataLoader worker seed:** augmentation trong worker có thể không được tái tạo theo mong muốn.
6. **Quên `sampler.set_epoch(epoch)` trong DDP:** thứ tự lấy mẫu có thể lặp lại qua các epoch.
7. **Dùng seed khác nhau cho model trên mỗi rank mà không chủ ý:** các rank có thể bắt đầu từ tham số khác nhau trước đồng bộ.
8. **Nghĩ deterministic mode bảo đảm giống mọi máy:** khác GPU, driver, framework hoặc kernel vẫn có thể tạo sai khác.
9. **Chọn seed có điểm test tốt nhất:** tạo selection bias và báo cáo quá lạc quan.
10. **Báo cáo chỉ mean hoặc chỉ best:** che khuất độ phân tán và số run.
11. **Gộp biến thiên split với biến thiên seed:** không biết metric thay đổi do dữ liệu hay do tối ưu.
12. **Thay split trong khi so sánh kiến trúc:** hai mô hình không còn được đánh giá trên cùng dữ liệu.
13. **Loại run thất bại không giải thích:** có thể tạo thiên lệch sống sót nếu run khó hội tụ bị bỏ.
14. **Resume mà không khôi phục RNG/optimizer/scheduler:** quá trình sau resume không tương đương run liên tục.
15. **Không ghi môi trường:** thiếu phiên bản PyTorch, CUDA, driver, GPU và precision khiến kết quả khó tái lập.
16. **Coi cùng seed nghĩa là cùng initialization giữa hai kiến trúc:** khác shape và thứ tự gọi RNG khiến tensor khởi tạo khác.
17. **Dùng test để chọn threshold/checkpoint:** làm test mất vai trò đánh giá cuối độc lập.

## 15. Bài tập tự luyện

### Bài A — Xác định nguồn ngẫu nhiên

Một pipeline phân loại ảnh dùng Python `random` để crop, NumPy để thêm noise, PyTorch để khởi tạo CNN và Dropout, cùng DataLoader có 8 worker và shuffle. Hãy liệt kê các RNG cần quản lý và đề xuất cách tách seed cho split, training, worker và augmentation.

### Bài B — Tính mean và sample standard deviation

Ba lần chạy cho macro-F1 lần lượt là 0.80, 0.82 và 0.84. Tính mean, sample standard deviation và standard error. Vì sao không nên báo cáo 0.84 là kết quả đại diện duy nhất?

### Bài C — Paired comparison

Hai mô hình A/B chạy trên cùng ba seed:

| Seed | A | B |
| ---: | ---: | ---: |
| 1 | 0.81 | 0.80 |
| 2 | 0.84 | 0.82 |
| 3 | 0.83 | 0.82 |

Tính chênh lệch A−B theo từng seed và trung bình chênh lệch. Nêu vì sao cách này có thể hữu ích hơn chỉ so hai mean độc lập.

### Bài D — Seed hay split?

Nhóm chạy 20 seed nhưng luôn dùng một split train/test duy nhất. Họ kết luận kết quả đại diện cho mọi cách chia dữ liệu. Kết luận đó có hợp lý không? Cần thêm thiết kế nào nếu muốn đo biến thiên do split?

### Bài E — DDP và sampler

Một job DDP có 4 rank. Nhóm đặt seed model bằng `base_seed + rank`, sau đó dùng `DistributedSampler(seed=base_seed)` nhưng quên gọi `set_epoch`. Nêu hai vấn đề cần xem xét và cách sửa theo mục tiêu khởi tạo đồng nhất và xáo trộn dữ liệu qua epoch.

### Bài F — Determinism

Một run có cùng seed nhưng kết quả cuối khác đôi chút khi chạy trên hai GPU khác dòng và hai phiên bản CUDA khác nhau. Có thể kết luận seed không hoạt động không? Cần lưu và kiểm tra thông tin gì?

### Bài G — Resume

Một checkpoint lưu model weights, optimizer và epoch nhưng không lưu RNG, scheduler hay sampler state. Sau khi resume, loss tiếp tục giảm. Có thể gọi đây là tiếp tục chính xác run cũ không? Những trạng thái nào cần bổ sung?

### Đáp án tự đối chiếu

**A.** Quản lý Python `random`, NumPy RNG, PyTorch CPU/CUDA, DataLoader generator, seed từng worker và sampler. Dùng split seed riêng; training seed cho khởi tạo/dropout; DataLoader/augmentation seed riêng hoặc stateless theo run, epoch, sample identifier và augmentation identifier. Lưu danh sách seed và cách gán vào manifest.

**B.** Mean $=(0.80+0.82+0.84)/3=0.82$. Độ lệch chuẩn mẫu:

$$
s=\sqrt{\frac{(-0.02)^2+0^2+(0.02)^2}{2}}
=\sqrt{0.0004}=0.02.
$$

Standard error $=0.02/\sqrt3\approx0.01155$. Báo 0.84 chỉ là báo run tốt nhất và che mất biến thiên; kết quả điển hình theo ba run có mean 0.82 và sample std 0.02.

**C.** Chênh lệch là $[0.01,0.02,0.01]$, mean difference $=0.04/3\approx0.0133$. Paired comparison tập trung vào chênh lệch trên cùng seed/split, giúp loại bớt biến thiên chung nếu ghép cặp có ý nghĩa. Với chỉ ba cặp, bằng chứng thống kê còn hạn chế; không kết luận chắc chắn chỉ từ mean.

**D.** Không. 20 seed trên một split chỉ đo biến thiên do training randomness trong điều kiện split cố định. Muốn đo biến thiên split, cần nhiều split/fold độc lập phù hợp cấu trúc dữ liệu; với chuỗi thời gian dùng split theo thời gian, ảnh/audio có nhóm thì chia theo nhóm, không random theo từng mẫu một cách tùy tiện.

**E.** Nếu mục tiêu là tham số ban đầu đồng nhất, không dùng `base_seed + rank` trước khởi tạo model; đặt cùng base seed trên mọi rank khi tạo model, sau đó dùng RNG stream riêng theo rank cho stochastic operations khi phù hợp. Dùng cùng `seed=base_seed` trong DistributedSampler trên mọi rank và gọi `sampler.set_epoch(epoch)` mỗi epoch để thứ tự được thay đổi nhất quán.

**F.** Không thể kết luận seed không hoạt động. Seed kiểm soát chuỗi ngẫu nhiên trong giới hạn môi trường; kernel, thứ tự phép tính dấu phẩy động, phiên bản thư viện, driver, precision và phần cứng có thể gây sai khác. Cần lưu GPU, driver, CUDA, PyTorch, cuDNN, deterministic flags, precision, config, dataset hash và seed.

**G.** Không thể khẳng định resume chính xác. Cần thêm scheduler state, Python/NumPy/PyTorch CPU/CUDA RNG, DataLoader generator, sampler/data cursor, scaler AMP, best metric/early-stopping state và gradient accumulation state nếu checkpoint giữa nhóm. Cũng cần giữ phiên bản dữ liệu, config và môi trường.

## 16. Checklist trước khi công bố kết quả nhiều lần chạy

- [ ] Câu hỏi thực nghiệm phân biệt rõ biến thiên do seed, split hay môi trường.
- [ ] Danh sách seed được xác định trước khi xem kết quả.
- [ ] Seed cho Python, NumPy, PyTorch CPU/CUDA và các thư viện khác được thiết lập.
- [ ] DataLoader generator, worker initialization, sampler và augmentation có quy tắc seed rõ.
- [ ] Với DDP, khởi tạo model, seed theo rank, DistributedSampler và `set_epoch` được quản lý nhất quán.
- [ ] Deterministic flags và giới hạn toán tử được ghi; không tuyên bố bit-for-bit ngoài phạm vi đã kiểm tra.
- [ ] Split tuân thủ nhóm, thời gian và cấu trúc modality; tránh leakage.
- [ ] Mỗi run có ID, seed, split ID, config/version, log, metric và checkpoint riêng.
- [ ] Resume lưu model, optimizer, scheduler, scaler, RNG, sampler và trạng thái cần thiết.
- [ ] Run lỗi/gián đoạn được giữ trong lịch sử và giải thích, không âm thầm loại bỏ.
- [ ] Báo cáo số run, kết quả từng run hoặc tóm tắt, mean/std và CI/median-IQR nếu phù hợp.
- [ ] Khi so sánh A/B, paired seeds/splits được thiết kế có chủ đích và phân tích chênh lệch theo cặp.
- [ ] Best checkpoint/threshold được chọn từ validation; test không dùng để chọn seed hoặc cấu hình.
- [ ] Báo cáo môi trường: phiên bản code/framework, CUDA/driver, GPU, precision và deterministic settings.

**Kết luận:** Seed giúp kiểm soát trạng thái ngẫu nhiên; deterministic settings giúp giảm hoặc phát hiện những phép tính không xác định; nhiều lần chạy cho thấy mức biến thiên của kết quả. Để so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu trong **AI_DEEP_LEARNING**, cần giữ đúng split và giao thức, tách seed theo vai trò, lưu trạng thái đầy đủ, chạy nhiều lần theo kế hoạch và báo cáo cả độ lớn lẫn độ ổn định của metric. Một kết luận đáng tin cậy phải dựa trên toàn bộ thiết kế thực nghiệm, không dựa vào một seed may mắn.
