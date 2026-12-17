# Thiết lập seed và hiểu giới hạn của kết quả hoàn toàn xác định

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của bộ sinh số ngẫu nhiên (RNG) và seed trong thực nghiệm học máy.
2. Phân biệt seed của Python, NumPy, framework, estimator, data split và data loader.
3. Thiết lập seed có chủ đích cho scikit-learn, PyTorch và TensorFlow.
4. Hiểu vì sao đặt một seed duy nhất không bảo đảm mọi phép tính đều xác định.
5. Phân biệt tính tái lập trong cùng môi trường với khả năng tái tạo kết quả trên môi trường khác.
6. Nhận diện nguồn không xác định từ GPU, CUDA, thuật toán song song, thứ tự dữ liệu và phép toán số thực.
7. Bật chế độ deterministic khi framework hỗ trợ và hiểu chi phí hoặc lỗi phát sinh.
8. Thiết kế thí nghiệm nhiều seed để đo độ nhạy với ngẫu nhiên.
9. Ghi lại dữ liệu, mã nguồn, cấu hình, phiên bản thư viện và phần cứng để người khác tái lập.
10. Truyền đạt giới hạn tái lập mà không tuyên bố chắc chắn tuyệt đối.

Bài thuộc chương **Tái lập thực nghiệm** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trọng tâm là thiết lập seed để kiểm soát những nguồn ngẫu nhiên có thể kiểm soát, đồng thời hiểu rằng kết quả hoàn toàn giống nhau đến từng bit không phải lúc nào cũng khả thi. Seed là một phần của quy trình tái lập, không phải lời bảo đảm cho toàn bộ môi trường tính toán.

## 1. Vì sao cần thiết lập seed?

Nhiều bước trong machine learning sử dụng ngẫu nhiên:

- Chia dữ liệu train/validation/test.
- Xáo trộn thứ tự quan sát trong mỗi epoch.
- Khởi tạo trọng số mạng nơ-ron.
- Chọn mini-batch và augment dữ liệu.
- Lấy mẫu bootstrap trong random forest.
- Chọn điểm bắt đầu trong K-means.
- Tìm kiếm siêu tham số bằng random search.
- Dropout và một số thuật toán tối ưu hóa.

Nếu mỗi lần chạy dùng một chuỗi số ngẫu nhiên khác nhau, mô hình có thể có score và tham số khác nhau. Đặt seed giúp khởi tạo bộ sinh số ngẫu nhiên theo một trạng thái có thể lặp lại trong điều kiện phù hợp.

Ví dụ, nếu train/test split không cố định, hai lần đánh giá có thể dùng hai tập test khác nhau. Khi đó chênh lệch metric có thể đến từ cả mô hình lẫn thành phần tập test. Cố định seed của splitter giúp tách bớt nguồn biến thiên này trong một thí nghiệm đối chứng.

## 2. RNG và seed hoạt động như thế nào?

Pseudo-random number generator (PRNG) tạo ra một chuỗi số có vẻ ngẫu nhiên bằng một thuật toán xác định. Trạng thái ban đầu của PRNG được gọi là seed.

Với cùng:

- Thuật toán RNG.
- Seed.
- Trạng thái ban đầu.
- Chuỗi lời gọi và thứ tự sử dụng RNG.

PRNG thường sinh cùng một chuỗi số.

Seed không làm cho số được tạo ra trở thành ngẫu nhiên thực sự. Nó giúp tái tạo cùng một chuỗi giả ngẫu nhiên trong cùng cách sử dụng. Nếu thứ tự gọi RNG thay đổi, kết quả về sau cũng có thể thay đổi dù seed ban đầu giống nhau.

### 2.1. Một chương trình có thể có nhiều RNG

Một pipeline có thể sử dụng đồng thời:

- `random` của Python.
- RNG toàn cục của NumPy.
- Các đối tượng `numpy.random.Generator` độc lập.
- RNG nội bộ của scikit-learn estimator/splitter.
- RNG của PyTorch hoặc TensorFlow.
- RNG trong data loader, worker process và thư viện augment.
- RNG của thư viện ngoài hoặc mã tự viết.

Đặt seed cho một RNG không tự động đặt seed cho các RNG khác.

## 3. Seed không phải là toàn bộ cấu hình tái lập

Hai lần chạy cùng seed vẫn có thể khác nếu:

- Dữ liệu đầu vào hoặc thứ tự file thay đổi.
- Phiên bản thư viện hoặc thuật toán RNG thay đổi.
- Số worker, batch size hoặc cách phân tán thay đổi.
- Phép toán song song cộng dồn số thực theo thứ tự khác.
- GPU/CUDA/cuDNN dùng kernel không xác định.
- Một thao tác không hỗ trợ deterministic mode.
- Có RNG riêng chưa được seed.
- Code có race condition hoặc phụ thuộc thời gian.

Do đó, seed phải đi cùng phiên bản dữ liệu, code, cấu hình, thư viện, phần cứng và quy trình chạy.

## 4. Các khái niệm về tái lập

Thuật ngữ có thể được dùng hơi khác nhau giữa các lĩnh vực. Trong bài này:

- **Repeatability (lặp lại):** cùng nhóm thực hiện, cùng code, dữ liệu và môi trường có thể chạy lại và thu được kết quả tương đương.
- **Reproducibility (tái lập):** người khác có đủ artifact và thông tin để chạy lại quy trình, thường trong môi trường được mô tả.
- **Replicability (tái tạo độc lập):** một nghiên cứu hoặc thực nghiệm độc lập kiểm tra xem kết luận có đứng vững trên dữ liệu/thiết lập khác hay không.

Tái lập bitwise đòi hỏi đầu ra giống hệt từng bit. Tái lập theo thống kê có thể chỉ yêu cầu kết quả nằm trong một mức biến thiên được xác định trước. Cần nêu rõ đang tuyên bố mức nào.

## 5. Chọn seed như thế nào?

Không có seed “tốt nhất” phổ quát. Các số như 0, 1, 42 hoặc 123 chỉ là quy ước tiện nhớ.

Thực hành tốt:

- Chọn seed trước khi xem kết quả.
- Ghi seed trong cấu hình thí nghiệm.
- Dùng cùng seed/split khi so sánh các mô hình cần đối chứng công bằng.
- Dùng nhiều seed khi muốn ước lượng độ nhạy của thuật toán.
- Không thử hàng trăm seed rồi chỉ báo seed cho score tốt nhất.
- Tách seed của split, model initialization và augmentation nếu cần phân tích từng nguồn.

Một seed cụ thể không làm kết quả đáng tin hơn seed khác. Nếu score phụ thuộc mạnh vào seed, đó là thông tin về độ ổn định cần được báo cáo.

## 6. Seed trong Python và NumPy

### 6.1. Python random

~~~python
import random

SEED = 42
random.seed(SEED)

sample = random.sample(range(100), 10)
print(sample)
~~~

`random.seed` điều khiển RNG của module `random` trong tiến trình hiện tại. Nó không điều khiển NumPy, PyTorch hoặc RNG của thư viện khác.

### 6.2. NumPy legacy RNG và Generator

~~~python
import numpy as np

SEED = 42

# API toàn cục kiểu cũ.
np.random.seed(SEED)
legacy_values = np.random.random(5)

# API Generator được khuyến nghị cho mã mới.
rng = np.random.default_rng(SEED)
new_values = rng.random(5)

print(legacy_values)
print(new_values)
~~~

`np.random.seed` không đặt seed cho các đối tượng `Generator` đã tạo độc lập. Cần truyền seed hoặc SeedSequence rõ ràng khi tạo từng generator.

### 6.3. Sinh các seed con

Khi cần nhiều RNG độc lập có thể tái tạo, dùng SeedSequence để sinh seed con thay vì tự cộng seed một cách tùy tiện.

~~~python
import numpy as np

root = np.random.SeedSequence(2026)
children = root.spawn(3)

split_rng = np.random.default_rng(children[0])
augmentation_rng = np.random.default_rng(children[1])
simulation_rng = np.random.default_rng(children[2])
~~~

Ghi lại root seed và quy tắc tạo seed con để có thể tái tạo cách phân luồng ngẫu nhiên.

## 7. Seed cho scikit-learn

Nhiều estimator và splitter của scikit-learn có tham số `random_state`. Hãy truyền seed một cách tường minh cho từng thành phần có sử dụng ngẫu nhiên.

~~~python
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, train_test_split

SEED = 42

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=SEED,
)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=SEED,
)

model = RandomForestClassifier(
    n_estimators=300,
    random_state=SEED,
    n_jobs=1,
)
~~~

Lưu ý:

- `shuffle=False` hoặc splitter không xáo trộn có thể không sử dụng random_state.
- Không phải estimator nào cũng có random_state.
- Một số tham số `random_state` nhận integer hoặc đối tượng RandomState/Generator tùy API và phiên bản.
- Chia sẻ cùng một đối tượng RNG giữa nhiều thành phần có thể làm kết quả phụ thuộc thứ tự gọi.
- Ghi rõ phiên bản scikit-learn vì chi tiết thuật toán hoặc RNG có thể thay đổi qua phiên bản.

## 8. Vì sao nên tách seed theo mục đích?

Nếu cùng một RNG object được dùng cho splitter, estimator và augmentation, một thay đổi trong số lần gọi RNG ở bước đầu có thể làm chuỗi số ở các bước sau thay đổi.

Tách seed theo mục đích giúp:

- Thay model seed mà không đổi split.
- Thay augmentation seed mà không đổi thứ tự chia fold.
- So sánh mô hình trên cùng dữ liệu đánh giá.
- Phân tích nguồn biến thiên độc lập hơn.

Ví dụ cấu hình:

~~~python
SEEDS = {
    "split": 101,
    "model": 202,
    "augmentation": 303,
    "search": 404,
}
~~~

Không bắt buộc mọi dự án phải dùng nhiều seed. Với thực nghiệm đơn giản, một seed thống nhất vẫn có thể đủ; điều quan trọng là ghi lại và hiểu nó đang điều khiển thành phần nào.

## 9. Seed trong PyTorch

PyTorch có RNG riêng cho CPU và CUDA. Một thiết lập cơ bản:

~~~python
import random
import numpy as np
import torch

SEED = 42

random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)
~~~

Đoạn mã này đặt seed cho các RNG thông dụng, nhưng chưa bảo đảm mọi phép toán GPU có kết quả bitwise giống nhau. Còn cần xem deterministic algorithms, cuDNN, CUDA, data loader và các thư viện ngoài.

## 10. PyTorch deterministic algorithms

PyTorch cung cấp cơ chế yêu cầu dùng thuật toán xác định khi có hỗ trợ:

~~~python
import torch

torch.backends.cudnn.benchmark = False
torch.backends.cudnn.deterministic = True
torch.use_deterministic_algorithms(True)
~~~

Ý nghĩa:

- `cudnn.benchmark=False` tắt việc benchmark chọn kernel theo đầu vào; lựa chọn kernel có thể khác giữa lần chạy hoặc môi trường.
- `cudnn.deterministic=True` yêu cầu các thuật toán cuDNN xác định trong những trường hợp được hỗ trợ.
- `use_deterministic_algorithms(True)` yêu cầu PyTorch dùng thuật toán xác định khi có thể; nếu một thao tác không có phiên bản deterministic phù hợp, PyTorch có thể phát sinh lỗi thay vì âm thầm tiếp tục.

Chế độ này có thể giảm hiệu năng, dùng nhiều bộ nhớ hơn hoặc không khả dụng cho một số phép toán. Cần kiểm tra warning/error và tài liệu theo phiên bản PyTorch đang dùng.

### 10.1. Cấu hình CUBLAS_WORKSPACE_CONFIG

Một số phép toán CUDA/cuBLAS cần cấu hình workspace để hỗ trợ deterministic behavior. Với các phiên bản PyTorch/CUDA liên quan, có thể cần đặt biến môi trường trước khi khởi tạo CUDA context:

~~~powershell
$env:CUBLAS_WORKSPACE_CONFIG = ":4096:8"
$env:PYTHONHASHSEED = "42"
python train.py
~~~

Giá trị được hỗ trợ phụ thuộc phiên bản CUDA/cuBLAS và PyTorch. Đặt biến môi trường trong shell trước khi khởi động Python đáng tin cậy hơn việc đặt sau khi runtime đã khởi tạo.

## 11. Seed cho PyTorch DataLoader

Khi `DataLoader` dùng nhiều worker, mỗi worker có thể có RNG state riêng. Cần khởi tạo seed cho Python và NumPy trong worker, đồng thời truyền generator cho DataLoader.

~~~python
import random
import numpy as np
import torch
from torch.utils.data import DataLoader

SEED = 42

def seed_worker(worker_id):
    worker_seed = torch.initial_seed() % (2**32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)

generator = torch.Generator()
generator.manual_seed(SEED)

loader = DataLoader(
    dataset,
    batch_size=64,
    shuffle=True,
    num_workers=4,
    worker_init_fn=seed_worker,
    generator=generator,
)
~~~

Đoạn mã này kiểm soát các RNG thông dụng trong worker. Nếu augmentation hoặc dataset tự quản lý RNG object riêng, cần seed chúng theo worker. Tính tái lập cũng có thể phụ thuộc số worker, hệ điều hành, multiprocessing start method và thứ tự hoàn thành công việc.

## 12. Seed trong TensorFlow/Keras

TensorFlow cung cấp tiện ích đặt seed cho các nguồn ngẫu nhiên phổ biến:

~~~python
import tensorflow as tf

SEED = 42
tf.keras.utils.set_random_seed(SEED)
tf.config.experimental.enable_op_determinism()
~~~

`set_random_seed` đặt seed cho Python, NumPy và TensorFlow theo cơ chế của phiên bản tương ứng. `enable_op_determinism` yêu cầu các phép toán xác định khi TensorFlow có hỗ trợ.

Chế độ deterministic có thể giảm tốc độ, đặc biệt với GPU. Một số phép toán hoặc cấu hình phân tán có thể chưa hỗ trợ; cần kiểm tra tài liệu TensorFlow và phần cứng cụ thể.

## 13. PYTHONHASHSEED và thứ tự dữ liệu

Python có thể dùng hash ngẫu nhiên hóa cho một số kiểu dữ liệu để tăng an toàn. Điều này có thể ảnh hưởng thứ tự duyệt trong các cấu trúc phụ thuộc hash giữa các tiến trình.

Đặt biến môi trường trước khi khởi động Python:

~~~powershell
$env:PYTHONHASHSEED = "42"
python train.py
~~~

Gán `os.environ["PYTHONHASHSEED"]` bên trong một tiến trình Python đang chạy không thay đổi hash seed đã được khởi tạo cho tiến trình đó.

Ngoài ra, cần:

- Sắp xếp danh sách file trước khi đọc nếu thứ tự file có ý nghĩa.
- Không dựa vào thứ tự duyệt filesystem không được bảo đảm.
- Ghi rõ thứ tự và quy tắc shuffle.
- Cố định seed cho sampler và augmentation.
- Ghi lại cách tạo train/validation/test split.

## 14. Số thực và phép toán song song

Số thực máy tính có độ chính xác hữu hạn. Phép cộng số thực không có tính kết hợp tuyệt đối:

\[
(a+b)+c \ne a+(b+c)
\]

trong một số trường hợp do làm tròn.

Khi tính song song, các thread hoặc GPU kernel có thể cộng dồn theo thứ tự khác nhau. Chênh lệch nhỏ ở một bước có thể tích lũy qua nhiều epoch hoặc làm thay đổi quyết định gần ngưỡng.

Điều này giải thích vì sao cùng seed nhưng khác số thread, GPU hoặc kernel vẫn có thể tạo kết quả khác. Không phải mọi sai khác nhỏ đều là lỗi logic của chương trình; cần so sánh theo tolerance phù hợp và theo mục tiêu thí nghiệm.

## 15. CPU, GPU, CUDA và thư viện hệ thống

Kết quả có thể phụ thuộc:

- CPU architecture và tập lệnh.
- GPU model và compute capability.
- Driver GPU.
- CUDA và cuDNN version.
- BLAS/OpenMP implementation.
- Số thread và lịch thực thi.
- Kernel được chọn bởi framework.

Một workflow deterministic trên một GPU không nhất thiết deterministic hoặc bitwise-identical trên GPU khác. Một số phép toán có thể có kernel khác nhau theo kích thước tensor, memory layout hoặc phiên bản thư viện.

Khi cần tái lập nghiêm ngặt, ghi lại phần cứng và phiên bản hệ thống. Nếu mục tiêu chỉ là kết luận thống kê, có thể định nghĩa tolerance và đánh giá kết quả qua nhiều seed/môi trường thay vì yêu cầu bitwise equality.

## 16. Distributed training và nhiều worker

Huấn luyện phân tán làm tăng độ phức tạp:

- Mỗi process/rank cần seed riêng theo quy tắc xác định.
- Thứ tự all-reduce và phép cộng dồn gradient có thể khác.
- Worker có thể xử lý batch theo lịch khác nhau.
- Sharding dataset và sampler phải nhất quán.
- Restart từ checkpoint cần lưu RNG state của từng process.

Chỉ gọi `manual_seed` ở process chính có thể chưa đủ. Cần xem hướng dẫn distributed của framework, seed theo rank, sampler epoch, worker seed và checkpoint state.

## 17. Deterministic không đồng nghĩa đúng hoặc tổng quát tốt

Một mô hình có thể cho kết quả giống hệt qua nhiều lần chạy nhưng vẫn:

- Overfit.
- Bị data leakage.
- Dùng nhãn sai.
- Không đại diện cho population triển khai.
- Có metric không phù hợp mục tiêu.
- Có bias hoặc hiệu năng kém ở một nhóm.

Determinism giúp kiểm soát biến thiên do ngẫu nhiên trong thực nghiệm. Nó không thay thế thiết kế dữ liệu, đánh giá độc lập, phân tích sai số hoặc kiểm tra fairness.

## 18. Một seed hay nhiều seed?

Một seed cố định hữu ích khi debug pipeline, tái tạo một lần chạy cụ thể, so sánh thay đổi code trên cùng split hoặc kiểm tra regression test của pipeline.

Nhiều seed hữu ích khi:

- Thuật toán nhạy với initialization hoặc sampling.
- Muốn ước lượng biến thiên do ngẫu nhiên.
- So sánh hai phương pháp có score gần nhau.
- Muốn tránh kết luận phụ thuộc vào một lần chạy may mắn.

Nếu chạy R seed và thu được score s1,...,sR, có thể báo mean, standard deviation, median và range. Các lần chạy với seed khác nhau trên cùng dataset không tự động là các mẫu độc lập từ population; không diễn giải SD giữa seed như confidence interval tổng quát nếu chưa có thiết kế thống kê phù hợp.

Không chỉ chọn seed cho score cao nhất. Đó là selection bias và làm hiệu năng được báo cáo lạc quan.

## 19. So sánh mô hình công bằng

Khi so sánh hai mô hình:

- Dùng cùng train/validation/test split nếu câu hỏi yêu cầu so sánh trên cùng mẫu.
- Giữ cùng quy tắc preprocessing và metric khi có thể.
- Dùng cùng các seed/split cho các cấu hình tương ứng.
- Ghi riêng seed của model initialization nếu muốn phân tích nguồn biến thiên đó.
- Báo paired differences trên cùng split khi phù hợp.
- Không chọn một seed khác nhau cho mỗi mô hình chỉ vì nó cho kết quả đẹp nhất.

Nếu một thuật toán cần nhiều ngẫu nhiên hơn thuật toán khác, có thể dùng nhiều lần chạy cho cả hai và báo phân phối, đồng thời nêu rõ cách ghép cặp.

## 20. Ghi lại trạng thái RNG trong checkpoint

Với thực nghiệm dài, chỉ lưu model weights có thể chưa đủ để tiếp tục đúng chuỗi tính toán. Có thể cần lưu:

- Python random state.
- NumPy global state và Generator state đang dùng.
- PyTorch CPU RNG state.
- PyTorch CUDA RNG state cho từng device.
- Optimizer/scheduler state.
- Sampler/DataLoader progress và epoch.
- Trạng thái gradient scaler nếu dùng mixed precision.

Checkpoint đầy đủ giúp resume gần với trạng thái trước khi dừng. Tuy vậy, việc khôi phục chính xác còn phụ thuộc worker, distributed state và thư viện.

## 21. Ví dụ Python: thiết lập seed cho một pipeline scikit-learn

~~~python
import random
import numpy as np

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_validate

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=SEED,
)

model = RandomForestClassifier(
    n_estimators=300,
    random_state=SEED,
    n_jobs=1,
)

scores = cross_validate(
    model,
    X,
    y,
    cv=cv,
    scoring=["accuracy", "f1_macro"],
)

print("Accuracy:", scores["test_accuracy"].mean())
print("Macro-F1:", scores["test_f1_macro"].mean())
~~~

Ví dụ này cố định splitter và estimator. Nếu pipeline có imputer, encoder, feature selection hoặc sampler, cần đặt chúng trong Pipeline để fit riêng ở từng fold. Nếu dùng estimator khác có random_state, phải cấu hình riêng.

## 22. Ví dụ Python: seed và deterministic setup cho PyTorch

~~~python
import os

# Đặt trước khi CUDA context được khởi tạo.
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import random
import numpy as np
import torch

SEED = 42
random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)

torch.backends.cudnn.benchmark = False
torch.backends.cudnn.deterministic = True
torch.use_deterministic_algorithms(True)

print("PyTorch:", torch.__version__)
print("CUDA available:", torch.cuda.is_available())
~~~

Biến môi trường CUDA nên được đặt trước khi runtime khởi tạo CUDA; với yêu cầu nghiêm ngặt, thiết lập từ shell trước khi chạy script. `use_deterministic_algorithms(True)` có thể làm chương trình báo lỗi nếu có phép toán không hỗ trợ deterministic. Hãy xử lý rõ lỗi đó, không tắt chế độ chỉ để làm warning biến mất mà không ghi lại.

## 23. Ví dụ Python: chạy nhiều seed và tổng hợp kết quả

~~~python
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score

seeds = [11, 23, 37, 42, 59]
records = []

for seed in seeds:
    cv = StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=seed,
    )
    model = RandomForestClassifier(
        n_estimators=300,
        random_state=seed,
        n_jobs=1,
    )
    fold_scores = cross_val_score(
        model,
        X,
        y,
        cv=cv,
        scoring="f1_macro",
    )
    records.append({
        "seed": seed,
        "mean_f1": fold_scores.mean(),
        "std_across_folds": fold_scores.std(ddof=1),
    })

results = pd.DataFrame(records)
print(results)
print("Mean across seeds:", results["mean_f1"].mean())
print("SD across seeds:", results["mean_f1"].std(ddof=1))
~~~

Đây là minh họa độ nhạy với seed của cả splitter và estimator cùng thay đổi. Nếu muốn tách riêng hai nguồn, giữ splitter cố định và chỉ thay model seed, hoặc giữ model seed cố định và thay split seed. Báo rõ thiết kế; không chọn seed có F1 cao nhất làm kết quả đại diện.

## 24. Ví dụ Python: lưu metadata thực nghiệm

~~~python
import json
import platform
import sys

import numpy as np
import sklearn

experiment = {
    "seed": 42,
    "splitter": "StratifiedKFold(n_splits=5, shuffle=True)",
    "model": "RandomForestClassifier(n_estimators=300)",
    "metric": ["accuracy", "f1_macro"],
    "python_version": sys.version,
    "platform": platform.platform(),
    "numpy_version": np.__version__,
    "sklearn_version": sklearn.__version__,
    "dataset_version": "replace-with-immutable-dataset-id",
    "code_revision": "replace-with-commit-hash",
}

with open("experiment_metadata.json", "w", encoding="utf-8") as file:
    json.dump(experiment, file, ensure_ascii=False, indent=2)
~~~

Trong thực nghiệm thật, thay các giá trị minh họa bằng dataset ID/version bất biến, commit hash, cấu hình đầy đủ và thông tin phần cứng/framework. Không ghi credential hoặc dữ liệu cá nhân nhạy cảm vào metadata.

## 25. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ seed NumPy | Python/framework/estimator vẫn ngẫu nhiên | Seed từng RNG có sử dụng |
| Nghĩ cùng seed bảo đảm mọi thứ giống nhau | Bỏ qua kernel, phần cứng và thứ tự phép toán | Ghi môi trường và deterministic settings |
| Đặt PYTHONHASHSEED trong script quá muộn | Hash seed tiến trình không đổi | Đặt trước khi khởi động Python |
| Bỏ random_state ở splitter/estimator | Split hoặc mô hình thay đổi | Cấu hình từng thành phần |
| Dùng chung RNG object không kiểm soát | Kết quả phụ thuộc thứ tự gọi | Tách seed theo mục đích |
| DataLoader nhiều worker không seed | Augmentation/batch order thay đổi | Seed worker và generator |
| Bật deterministic mà bỏ qua lỗi | Chạy với phép toán không xác định | Kiểm tra unsupported ops và log cấu hình |
| Chọn seed cho score cao nhất | Selection bias | Báo nhiều seed hoặc seed đã định trước |
| Chỉ lưu model weights | Không resume được trạng thái thực nghiệm | Lưu optimizer, RNG và sampler state |
| Không ghi phiên bản thư viện | Khó tái lập ở môi trường khác | Pin và lưu package versions |
| Đòi bitwise equality giữa GPU khác nhau | Kỳ vọng không thực tế | Định nghĩa tolerance và phạm vi tái lập |
| Đồng nhất determinism với generalization | Tin nhầm mô hình ổn định là mô hình tốt | Đánh giá độc lập và phân tích sai số |

## 26. Quy trình tái lập một thực nghiệm

1. Xác định mục tiêu: lặp lại cùng môi trường hay tái tạo trên môi trường khác.
2. Khóa phiên bản dữ liệu và quy tắc tạo dataset.
3. Chọn seed và tách seed theo split/model/augmentation nếu cần.
4. Cấu hình RNG của Python, NumPy, framework, estimator và worker.
5. Bật deterministic mode khi có thể và ghi rõ các hạn chế.
6. Ghi phần cứng, OS, driver, CUDA/cuDNN, BLAS và package versions.
7. Ghi code revision, config, preprocessing, split và metric.
8. Lưu checkpoint cùng optimizer, scheduler và RNG state khi cần resume.
9. Chạy lại trong môi trường được mô tả và so sánh theo tiêu chí đã định.
10. Dùng nhiều seed để đo độ nhạy khi kết luận phụ thuộc ngẫu nhiên.
11. Báo mean/SD hoặc tolerance phù hợp, không chỉ kết quả tốt nhất.
12. Lưu log, artifact và metadata để người khác kiểm tra.

## 27. Bài tập thực hành

### Bài tập 1 — Một seed nhưng kết quả vẫn khác

Hai lần chạy PyTorch có cùng torch.manual_seed(42) nhưng metric khác nhau. Một lần dùng GPU với DataLoader 4 worker, lần kia dùng CPU với 0 worker.

1. Nêu ít nhất bốn nguồn có thể gây khác biệt.
2. Cần ghi thêm cấu hình nào?
3. Có thể yêu cầu bitwise equality giữa hai môi trường này không?

### Bài tập 2 — Seed cho scikit-learn

Một nhóm đặt np.random.seed(42) nhưng quên random_state trong train_test_split và RandomForestClassifier.

1. Vì sao seed NumPy chưa chắc điều khiển các thành phần này?
2. Sửa cấu hình để split và estimator có thể tái lập.
3. Vì sao cần ghi phiên bản scikit-learn?

### Bài tập 3 — DataLoader nhiều worker

Một dataset dùng random crop và random color jitter trong worker. Cùng seed chính nhưng thứ tự augmentation khác nhau giữa các lần chạy.

1. Cần seed những RNG nào?
2. Vai trò của worker_init_fn và DataLoader generator là gì?
3. Nêu một yếu tố khác ngoài seed có thể ảnh hưởng thứ tự batch.

### Bài tập 4 — Deterministic algorithms

Khi bật torch.use_deterministic_algorithms(True), một phép toán phát sinh lỗi vì không có implementation xác định.

1. Lỗi này có ý nghĩa gì?
2. Nên xử lý và ghi nhận thế nào?
3. Vì sao không nên âm thầm tắt deterministic mode rồi tuyên bố kết quả hoàn toàn xác định?

### Bài tập 5 — Nhiều seed

Một mô hình có macro-F1 qua 5 seed lần lượt là 0,81; 0,83; 0,79; 0,84; 0,78.

1. Tính mean.
2. Tính range.
3. Vì sao không nên chỉ báo 0,84?
4. Cần thêm thông tin nào để hiểu nguồn biến thiên?

### Bài tập 6 — Tái lập hay tái tạo độc lập?

Một nhóm khác chạy lại notebook của bạn với cùng dataset version nhưng GPU và phiên bản CUDA khác. Kết quả gần nhau nhưng không giống từng bit.

1. Đây có nhất thiết là thất bại không?
2. Cần định nghĩa tiêu chí so sánh nào trước?
3. Artifact nào giúp nhóm khác kiểm tra kết quả?

## 28. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Nguồn khác biệt có thể gồm CPU/GPU kernel, CUDA/cuDNN, thuật toán không deterministic, thứ tự xử lý worker, augmentation RNG, số thread, floating-point reduction và phiên bản framework. Cần ghi hardware, driver, CUDA/cuDNN, PyTorch, DataLoader workers, multiprocessing method, batch size và deterministic settings. Không nên mặc định đòi bitwise equality giữa CPU và GPU khác nhau; có thể định nghĩa tolerance hoặc tiêu chí thống kê.

### Đáp án Bài tập 2

NumPy global RNG không nhất thiết điều khiển RNG riêng mà estimator hoặc splitter dùng khi nhận random_state=None. Truyền random_state=42 tường minh cho cả train_test_split và RandomForestClassifier. Phiên bản scikit-learn có thể thay đổi implementation, cách xử lý và phụ thuộc thư viện, nên cần pin/ghi lại.

### Đáp án Bài tập 3

Cần seed Python random, NumPy và bất kỳ RNG nào augmentation sử dụng; truyền generator vào DataLoader và dùng worker_init_fn để seed từng worker theo torch.initial_seed(). Generator điều khiển các lần lấy mẫu/shuffle của loader; worker_init_fn khởi tạo RNG trong worker. Số worker, multiprocessing start method, prefetching và lịch hoàn thành worker cũng có thể ảnh hưởng thứ tự xử lý.

### Đáp án Bài tập 4

Lỗi cho biết có phép toán không có implementation deterministic phù hợp trong cấu hình hiện tại. Kiểm tra toán tử và phiên bản, tìm implementation xác định hoặc thay đổi cấu hình có kiểm soát; ghi lại nếu phải dùng phép toán không deterministic và giới hạn tuyên bố. Âm thầm tắt chế độ sẽ che giấu nguồn không xác định và làm tuyên bố không trung thực.

### Đáp án Bài tập 5

Mean là (0,81+0,83+0,79+0,84+0,78)/5=0,81. Range là 0,84-0,78=0,06. Chỉ báo 0,84 chọn kết quả tốt nhất và tạo selection bias. Cần xem split seed/model seed, fold scores, dữ liệu, class distribution và có thể chạy thêm seed đã định trước để ước lượng độ nhạy.

### Đáp án Bài tập 6

Không nhất thiết thất bại nếu mục tiêu là tái lập theo tolerance thống kê và hai môi trường có khác biệt phần cứng/phần mềm. Cần định nghĩa trước tolerance metric, sai khác prediction hoặc kết luận cần giữ vững. Artifact gồm dataset version, code commit, config, seed, package lockfile/container, hardware/software metadata, log, checkpoint và quy tắc đánh giá.

## 29. Checklist trước khi công bố kết quả thực nghiệm

- [ ] Đã xác định mức tái lập cần đạt: cùng môi trường, khác môi trường hay tái tạo độc lập.
- [ ] Đã ghi seed gốc và seed cho từng RNG/khâu quan trọng.
- [ ] Đã seed Python, NumPy, framework và estimator có ngẫu nhiên.
- [ ] Đã cấu hình splitter, sampler, augmentation và DataLoader workers.
- [ ] Đã đặt biến môi trường cần thiết trước khi khởi động tiến trình.
- [ ] Đã bật/ghi deterministic settings và các phép toán không hỗ trợ.
- [ ] Đã ghi phiên bản code, dữ liệu, thư viện và hệ thống.
- [ ] Đã ghi phần cứng, driver, CUDA/cuDNN và số worker/thread.
- [ ] Đã lưu config, split, metric, log và checkpoint cần thiết.
- [ ] Đã kiểm tra quy trình resume nếu thực nghiệm dài.
- [ ] Đã dùng nhiều seed khi cần đánh giá độ nhạy.
- [ ] Đã báo mean/SD hoặc tolerance phù hợp, không chỉ seed tốt nhất.
- [ ] Đã tách determinism khỏi generalization và correctness.
- [ ] Đã nêu rõ giới hạn tái lập giữa môi trường khác nhau.
- [ ] Artifact đủ để người khác kiểm tra và chạy lại quy trình.

**Seed giúp tái tạo chuỗi giả ngẫu nhiên trong phạm vi các RNG và cách sử dụng đã kiểm soát.** Nó không tự khóa dữ liệu, thứ tự xử lý, kernel GPU, phép toán song song, phiên bản thư viện hoặc phần cứng. Một báo cáo tái lập tốt cần ghi đầy đủ môi trường và cấu hình, bật deterministic mode khi phù hợp, đồng thời đo độ nhạy qua nhiều seed khi cần. Hãy tuyên bố đúng mức: kết quả có thể lặp lại trong môi trường đã mô tả không đồng nghĩa mọi máy đều tạo cùng từng bit hoặc mô hình chắc chắn tổng quát hóa tốt.
