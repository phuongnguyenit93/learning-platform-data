# Quản lý seed và nhiễu kết quả trong quá trình tìm kiếm

## 1. Vì sao cùng một cấu hình có thể cho điểm số khác nhau?

Trong quá trình tìm siêu tham số, ta thường huấn luyện một mô hình nhiều lần trên các cách chia dữ liệu hoặc trạng thái khởi tạo khác nhau. Cùng một cấu hình có thể đạt điểm validation khác nhau vì kết quả chịu ảnh hưởng của nhiều nguồn ngẫu nhiên:

- Cách chia train/validation hoặc các fold của cross-validation.
- Khởi tạo trọng số, thứ tự mini-batch và quá trình tối ưu ngẫu nhiên.
- Lấy mẫu dữ liệu, bootstrap, subsampling hoặc tăng cường dữ liệu.
- Việc lấy ngẫu nhiên các ứng viên trong Random Search hoặc bước khởi tạo của Bayesian Optimization.
- Tính toán song song, phép toán số thực và một số kernel trên GPU.

**Seed** là giá trị khởi tạo cho bộ sinh số giả ngẫu nhiên (pseudo-random number generator, PRNG). Đặt seed giúp tạo lại một chuỗi số giả ngẫu nhiên trong cùng môi trường và cùng cách sử dụng bộ sinh. Quản lý seed tốt giúp tái lập thí nghiệm, so sánh các cấu hình công bằng hơn và đo được mức độ nhạy của kết quả với ngẫu nhiên.

Trong mô-đun **AI_MACHINE_LEARNING**, tìm kiếm siêu tham số cần phân biệt hai mục tiêu: kiểm soát ngẫu nhiên để so sánh có ý nghĩa, và thay đổi ngẫu nhiên có chủ đích để đánh giá độ ổn định. Dùng một seed cố định cho mọi báo cáo không chứng minh mô hình ổn định; chọn seed đem lại điểm cao nhất cũng không phải cách đánh giá đáng tin cậy.

Sau bài học, bạn có thể:

- Nhận diện các nguồn nhiễu trong tìm kiếm siêu tham số.
- Phân biệt seed của bộ chia dữ liệu, thuật toán học và thuật toán tìm kiếm.
- Dùng seed cố định để so sánh cấu hình trên cùng các fold.
- Lặp lại thí nghiệm với nhiều seed độc lập để đo độ nhạy.
- Tổng hợp điểm số và chênh lệch theo lần lặp đúng cách.
- Tránh chọn cấu hình hoặc seed chỉ vì kết quả ngẫu nhiên cao.
- Thiết kế quy trình lưu seed, cấu hình và môi trường để tái lập.
- Hiểu vì sao nhiều lần chạy trên cùng dữ liệu không tương đương nhiều tập dữ liệu độc lập.

## 2. Seed và bộ sinh số giả ngẫu nhiên

Máy tính thường tạo số ngẫu nhiên bằng một thuật toán xác định. Bộ sinh số giả ngẫu nhiên bắt đầu từ trạng thái ban đầu; seed được dùng để khởi tạo trạng thái đó. Nếu thuật toán, seed và thứ tự gọi bộ sinh giống nhau, chuỗi số tạo ra thường giống nhau.

Ví dụ với NumPy:

~~~python
import numpy as np

rng_a = np.random.default_rng(42)
rng_b = np.random.default_rng(42)

print(rng_a.integers(0, 100, size=5))
print(rng_b.integers(0, 100, size=5))  # Cùng chuỗi với rng_a
~~~

Seed không làm cho thuật toán trở nên không ngẫu nhiên về mặt thiết kế. Nó cố định một lần thực hiện cụ thể của quá trình giả ngẫu nhiên. Khi đổi seed, ta tạo một chuỗi khác và có thể quan sát kết quả thay đổi ra sao.

### 2.1. Tái lập không đồng nghĩa với ổn định

Nếu một mô hình đạt điểm 0,91 với seed 42, chạy lại seed 42 trong cùng môi trường có thể cho kết quả giống hệt. Điều này chỉ cho thấy lần chạy có thể tái lập. Nếu seed 7 cho 0,82 và seed 99 cho 0,88, kết quả vẫn nhạy với seed.

Vì vậy cần phân biệt:

- **Reproducibility:** có thể tái tạo cùng kết quả khi dùng lại dữ liệu, mã, cấu hình, seed và môi trường tương ứng.
- **Stability / robustness:** kết quả không thay đổi quá nhiều khi thay đổi các yếu tố ngẫu nhiên hợp lý hoặc khi dữ liệu đánh giá thay đổi trong phạm vi mục tiêu.

Một báo cáo tốt thường cần cả hai: có seed và cấu hình để tái lập, đồng thời có nhiều lần chạy để mô tả độ nhạy khi ngẫu nhiên thay đổi.

### 2.2. Giới hạn của seed cố định

Seed cố định không bảo đảm kết quả bit-for-bit giống nhau trên mọi phiên bản thư viện, hệ điều hành, CPU, GPU hoặc số luồng tính toán. Một số phép toán song song dùng thứ tự cộng số thực khác nhau; một số kernel GPU không hoàn toàn xác định. Khi cần tái lập nghiêm ngặt, phải ghi cả môi trường và bật các chế độ deterministic mà thư viện hỗ trợ, đồng thời chấp nhận khả năng giảm tốc độ.

## 3. Những nguồn nhiễu trong hyperparameter search

### 3.1. Nhiễu do chia dữ liệu

Nếu mỗi cấu hình được đánh giá trên một cách chia dữ liệu khác nhau, chênh lệch điểm số có thể đến từ độ khó của fold thay vì chất lượng cấu hình. Một cấu hình tình cờ nhận được các fold dễ có thể trông tốt hơn.

Giải pháp là tạo trước danh sách fold và dùng chính danh sách đó cho mọi ứng viên trong một lượt so sánh. Với phân loại, có thể dùng `StratifiedKFold`; với nhóm hoặc thời gian, phải dùng splitter phù hợp với cấu trúc dữ liệu.

### 3.2. Nhiễu do thuật toán học

Các thuật toán như mạng nơ-ron, SGD, Random Forest hoặc một số solver có thể dùng ngẫu nhiên trong khởi tạo, lấy mini-batch, chọn đặc trưng hoặc xây dựng cây. Cùng một siêu tham số nhưng seed khác nhau có thể tạo mô hình và điểm số khác nhau.

Giải pháp là đặt seed của estimator rõ ràng trong thí nghiệm kiểm soát, sau đó lặp lại với nhiều seed khi đo độ ổn định.

### 3.3. Nhiễu do thuật toán tìm kiếm

Random Search lấy mẫu ngẫu nhiên các cấu hình từ không gian tìm kiếm. Bayesian Optimization có thể dùng ngẫu nhiên ở giai đoạn khởi tạo hoặc trong hàm chọn ứng viên. Nếu seed tìm kiếm thay đổi, danh sách cấu hình được thử có thể thay đổi.

Giải pháp là ghi riêng seed tìm kiếm, phân phối lấy mẫu, ngân sách số lần thử và toàn bộ lịch sử ứng viên. Khi so sánh hai chiến lược tìm kiếm, cần dùng ngân sách và điều kiện đánh giá tương đương.

### 3.4. Nhiễu do dữ liệu và tiền xử lý

Một số quy trình lấy mẫu lại lớp, tăng cường dữ liệu, chọn đặc trưng hoặc tạo batch có yếu tố ngẫu nhiên. Nếu các bước này nằm ngoài pipeline hoặc dùng seed không được quản lý, kết quả có thể khó tái lập và có nguy cơ rò rỉ dữ liệu.

Đặt các bước học từ dữ liệu trong pipeline để chúng được fit riêng trên từng fold. Seed của sampler hoặc augmentation cần được ghi lại và quản lý riêng.

### 3.5. Nhiễu số học và phần cứng

Phép tính dấu phẩy động có độ chính xác hữu hạn. Khi tính song song, thứ tự phép cộng có thể khác nhau và tạo sai khác nhỏ. Một số thuật toán GPU có thao tác không xác định thứ tự thực thi.

Nếu kết quả chỉ lệch ở chữ số rất nhỏ, có thể đó là sai khác số học. Nếu kết quả thay đổi đáng kể, cần kiểm tra thêm seed, dữ liệu, thứ tự batch, phiên bản thư viện và tính ổn định của thuật toán.

## 4. Phân biệt các loại seed

Không nên dùng một giá trị seed duy nhất rồi mặc định nó kiểm soát toàn bộ quy trình. Các thành phần khác nhau có thể có bộ sinh số độc lập.

| Loại seed | Kiểm soát thành phần nào? | Ví dụ |
| --- | --- | --- |
| Split seed | Cách chia train/validation hoặc CV | `StratifiedKFold(random_state=...)` |
| Estimator seed | Khởi tạo và ngẫu nhiên bên trong mô hình | `RandomForestClassifier(random_state=...)` |
| Search seed | Cách lấy mẫu ứng viên trong tìm kiếm ngẫu nhiên | `RandomizedSearchCV(random_state=...)` |
| Sampler seed | Lấy mẫu lại dữ liệu hoặc augmentation | `SMOTE(random_state=...)` |
| Bootstrap seed | Các mẫu bootstrap khi ước lượng độ bất định | `np.random.default_rng(...)` |
| Evaluation seed | Các lần lặp đánh giá hoặc mô phỏng | Một danh sách seed được định trước |

Các seed nên được ghi riêng. Nếu đổi seed của bộ chia dữ liệu nhưng giữ seed estimator, ta chủ yếu khảo sát ảnh hưởng của cách chia. Nếu giữ split nhưng đổi seed estimator, ta khảo sát độ nhạy với quá trình học. Đổi cả hai cùng lúc sẽ trộn các nguồn biến thiên.

### 4.1. Seed của RandomizedSearchCV và seed của estimator

`RandomizedSearchCV(random_state=...)` kiểm soát việc lấy mẫu ứng viên từ `param_distributions`. Nó không tự động đặt seed bên trong mô hình.

Ví dụ:

~~~python
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold
from sklearn.ensemble import RandomForestClassifier

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=101)
model = RandomForestClassifier(random_state=202, n_jobs=1)

search = RandomizedSearchCV(
    estimator=model,
    param_distributions={
        "n_estimators": [100, 200, 400],
        "max_depth": [None, 5, 10, 20],
        "min_samples_leaf": [1, 2, 4],
    },
    n_iter=20,
    scoring="f1_macro",
    cv=cv,
    random_state=303,
    n_jobs=-1,
)

search.fit(X_train, y_train)
print("Cấu hình được chọn:", search.best_params_)
print("Điểm CV tốt nhất:", search.best_score_)
~~~

Trong ví dụ, ba giá trị seed có ba vai trò khác nhau: chia fold, huấn luyện rừng cây và lấy mẫu cấu hình. Ghi một giá trị duy nhất vào báo cáo mà không nói nó điều khiển thành phần nào sẽ làm giảm khả năng tái lập.
`best_score_` phục vụ lựa chọn trong quá trình tìm kiếm; do đã chọn giá trị lớn nhất trong nhiều ứng viên, không xem nó là ước lượng cuối không thiên lệch. Cần đánh giá cấu hình đã chốt trên test độc lập hoặc outer fold của nested cross-validation.

## 5. Dùng cùng fold để so sánh cấu hình

Khi khảo sát nhiều cấu hình, nên giữ nguyên các fold trong một lượt so sánh. Đây là cách dùng các điều kiện đánh giá ghép cặp để giảm nhiễu do cách chia.

Giả sử cấu hình A và B được đánh giá trên cùng fold \(k\). Ta có:

\[
d_k=s_{A,k}-s_{B,k}.
\]

Chênh lệch \(d_k\) loại bớt ảnh hưởng chung của độ khó fold so với việc mỗi cấu hình dùng một bộ fold khác nhau. Điều này giúp so sánh công bằng hơn, nhưng không có nghĩa các fold trở thành độc lập; tập train giữa các fold vẫn chồng lấp.

### 5.1. Cố định splitter

Ví dụ với phân loại:

~~~python
from sklearn.model_selection import StratifiedKFold

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)
splits = list(cv.split(X, y))

# Dùng cùng `splits` cho tất cả cấu hình.
for candidate in candidates:
    for train_index, valid_index in splits:
        # Fit candidate trên train_index và chấm trên valid_index.
        pass
~~~

Tạo danh sách `splits` một lần giúp tránh vô tình tạo bộ fold mới cho từng ứng viên. Với dữ liệu nhóm hoặc chuỗi thời gian, thay `StratifiedKFold` bằng splitter phù hợp và vẫn tạo trước danh sách split.

### 5.2. Khi nào dùng cùng estimator seed giữa các cấu hình?

Trong một thí nghiệm so sánh, có thể dùng cùng seed estimator cho cùng một fold ở mọi cấu hình. Đây là một dạng kiểm soát ngẫu nhiên chung (common random numbers), giúp giảm một phần nhiễu khi so sánh.

Tuy nhiên, cùng seed không bảo đảm hai cấu hình nhận đúng cùng chuỗi phép toán ngẫu nhiên. Nếu thay đổi số cây, kích thước mạng hoặc cấu trúc mô hình, cách tiêu thụ số ngẫu nhiên có thể khác. Vì vậy, cùng seed giúp chuẩn hóa điều kiện khởi đầu ở mức có thể, chứ không tạo ra hai lần chạy giống hệt nhau.

Sau khi tìm được cấu hình tốt, cần kiểm tra nó trên nhiều seed estimator để biết kết quả có phụ thuộc vào một lần khởi tạo may mắn hay không.

## 6. Lặp lại với nhiều seed để đo độ ổn định

### 6.1. Quy trình lặp

Giả sử có \(R\) seed đánh giá. Với mỗi cấu hình \(h\), chạy lại quy trình trên các seed đã định trước và thu điểm \(s_{h,1},\ldots,s_{h,R}\). Tính trung bình:

\[
\bar s_h=\frac{1}{R}\sum_{r=1}^{R}s_{h,r},
\]

và độ lệch chuẩn mẫu:

\[
SD_h=\sqrt{\frac{1}{R-1}\sum_{r=1}^{R}(s_{h,r}-\bar s_h)^2}.
\]

Mean cho biết hiệu năng trung bình qua các lần chạy; SD cho biết độ nhạy của kết quả với các seed đã thử.

### 6.2. So sánh theo cặp seed

Nếu A và B dùng cùng danh sách split seed và cùng quy tắc estimator seed, tính chênh lệch theo lần lặp:

\[
d_r=s_{A,r}-s_{B,r}.
\]

Sau đó báo cáo trung bình và độ lệch chuẩn của \(d_r\). So sánh theo cặp giúp tránh việc A và B được đánh giá trên những lần chia có độ khó rất khác nhau.

Không nên chỉ so sánh hai trung bình riêng rồi bỏ qua việc hai cấu hình đã dùng cùng seed hay chưa. Bảng kết quả có thể ghi mean ± SD và mean paired delta ± SD của delta.

### 6.3. Bao nhiêu seed là đủ?

Không có một con số phù hợp cho mọi bài toán. Số lần lặp phụ thuộc:

- Chi phí huấn luyện mỗi lần.
- Mức dao động quan sát được ở các lần chạy thử.
- Mức chênh lệch nhỏ nhất có ý nghĩa thực tế.
- Số cấu hình cần so sánh.
- Nguồn biến thiên cần đo: split, estimator, search hoặc tất cả.

Có thể bắt đầu bằng một số lần lặp thăm dò, xem độ phân tán rồi quyết định ngân sách tiếp theo. Nếu chênh lệch giữa cấu hình rất nhỏ so với SD, cần thêm lần chạy hoặc dữ liệu trước khi đưa ra kết luận mạnh.

## 7. Seed và lựa chọn cấu hình tốt nhất

### 7.1. Không chọn seed tốt nhất

Giả sử cùng một cấu hình có điểm validation 0,91 với seed 11, 0,86 với seed 22 và 0,88 với seed 33. Chọn seed 11 để báo cáo như hiệu năng đại diện sẽ tạo thiên lệch lựa chọn. Seed là nguồn ngẫu nhiên của quy trình, không phải siêu tham số để tối ưu theo điểm validation.

Nên báo cáo phân phối qua các seed, hoặc dùng một seed đã định trước cho tái lập và nhiều seed độc lập để phân tích độ ổn định.

### 7.2. Winner's curse khi thử nhiều cấu hình

Khi thử rất nhiều cấu hình, một số cấu hình có thể đạt điểm cao do may mắn của fold hoặc seed. Nếu chọn giá trị cao nhất trong tất cả kết quả, điểm validation của cấu hình thắng thường lạc quan so với hiệu năng thật của quy trình lựa chọn.

Ví dụ, nếu 100 cấu hình có hiệu năng thật gần nhau nhưng mỗi điểm đo có nhiễu, cấu hình đứng đầu có thể chỉ là cấu hình nhận nhiễu dương lớn nhất. Đây là một dạng selection bias, thường được gọi là winner's curse.

Các biện pháp giảm rủi ro:

- Dùng validation để tìm cấu hình, nhưng giữ test độc lập cho đánh giá cuối.
- Dùng nested cross-validation nếu cần ước lượng hiệu năng của toàn bộ quy trình chọn siêu tham số.
- Xác nhận các cấu hình dẫn đầu trên nhiều seed hoặc split khác.
- Không thử thêm cấu hình trên test sau khi xem kết quả.
- Báo cáo số cấu hình đã thử và ngân sách tìm kiếm.

### 7.3. Phân biệt seed với siêu tham số

Siêu tham số như `max_depth`, `C` hoặc `learning_rate` là cấu hình điều khiển mô hình. Seed kiểm soát một lần thực hiện ngẫu nhiên của quy trình. Nếu chọn seed có điểm cao nhất, ta đang chọn may mắn ngẫu nhiên chứ không tìm được cấu hình có hiệu năng kỳ vọng tốt hơn.

## 8. Quản lý seed theo cấu trúc phân cấp

Trong thí nghiệm lớn, một seed gốc có thể sinh ra các seed con riêng cho split, estimator, sampler và bootstrap. Cách này giúp tránh trùng lặp tùy tiện và tạo lại toàn bộ lịch seed.

Với NumPy, có thể dùng `SeedSequence`:

~~~python
import numpy as np


def derive_seed(base_seed, *coordinates):
    """Tạo seed con xác định từ seed gốc và tọa độ thí nghiệm."""
    sequence = np.random.SeedSequence([base_seed, *coordinates])
    return int(sequence.generate_state(1, dtype=np.uint32)[0])


BASE_SEED = 2026

split_seed = derive_seed(BASE_SEED, 1)          # Nhánh 1: chia dữ liệu
estimator_seed = derive_seed(BASE_SEED, 2)     # Nhánh 2: mô hình
search_seed = derive_seed(BASE_SEED, 3)        # Nhánh 3: tìm kiếm
bootstrap_seed = derive_seed(BASE_SEED, 4)     # Nhánh 4: bootstrap

print(split_seed, estimator_seed, search_seed, bootstrap_seed)
~~~

Các tọa độ số là mã nhánh do nhóm quy ước. Có thể thêm chỉ số repeat và fold để tạo seed riêng cho từng lần chạy:

~~~python
repeat_id = 2
fold_id = 3
model_seed = derive_seed(BASE_SEED, 20, repeat_id, fold_id)
~~~

Ưu điểm là seed con được xác định từ seed gốc và vị trí thí nghiệm, không phụ thuộc thứ tự vòng lặp hoặc thứ tự tác vụ hoàn thành. Điều này hữu ích khi chạy song song.

Không chia sẻ một đối tượng PRNG có trạng thái thay đổi giữa nhiều worker song song. Mỗi tác vụ nên nhận seed riêng hoặc một stream con riêng để tránh kết quả phụ thuộc lịch thực thi.

## 9. Những lưu ý với random_state trong scikit-learn

Nhiều estimator và splitter của scikit-learn nhận tham số `random_state`.

- Dùng số nguyên cố định để tạo một cấu hình thí nghiệm có thể tái lập.
- Dùng các số nguyên khác nhau có chủ đích khi cần lặp lại với nhiều seed.
- Tránh truyền cùng một đối tượng `RandomState` có trạng thái thay đổi cho nhiều thành phần vì thứ tự gọi có thể làm thay đổi trạng thái của bộ sinh.
- `random_state=None` thường dùng trạng thái ngẫu nhiên toàn cục, khiến kết quả phụ thuộc những lần gọi trước đó.
- `clone` estimator trong cross-validation không có nghĩa là tự sinh một seed mới có kiểm soát; hãy kiểm tra cách estimator dùng `random_state`.

Một seed nguyên cố định cho estimator thường làm các lần fit của estimator đó bắt đầu từ cùng trạng thái giả ngẫu nhiên. Đây là hành vi hữu ích khi muốn so sánh cấu hình trên cùng điều kiện. Muốn đo độ nhạy, cần chủ động thay seed giữa các lần lặp.

Lưu ý API có thể khác giữa các phiên bản thư viện. Với NumPy, ưu tiên `default_rng` cho mã mới; với các API scikit-learn yêu cầu `random_state`, kiểm tra kiểu dữ liệu được phiên bản đang dùng hỗ trợ.

## 10. Ví dụ Python: so sánh cấu hình trên cùng split và nhiều seed

Ví dụ dưới đây khảo sát `max_depth` của Random Forest. Mỗi lần lặp tạo một bộ 5 fold từ split seed riêng. Mọi cấu hình dùng cùng fold trong cùng lần lặp; seed estimator cũng được suy ra từ repeat và fold, nên cùng fold dùng cùng seed giữa các cấu hình.

~~~python
import numpy as np

from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold


def take_rows(data, indices):
    # Hỗ trợ pandas DataFrame/Series và mảng NumPy.
    return data.iloc[indices] if hasattr(data, "iloc") else data[indices]


def derive_seed(base_seed, *coordinates):
    sequence = np.random.SeedSequence([base_seed, *coordinates])
    return int(sequence.generate_state(1, dtype=np.uint32)[0])


BASE_SEED = 2026
DEPTHS = [3, 6, 12, None]
N_REPEATS = 5
N_SPLITS = 5

# Tạo trước splits để mọi cấu hình dùng cùng fold trong một repeat.
splits_by_repeat = []
for repeat_id in range(N_REPEATS):
    split_seed = derive_seed(BASE_SEED, 1, repeat_id)
    splitter = StratifiedKFold(
        n_splits=N_SPLITS,
        shuffle=True,
        random_state=split_seed,
    )
    splits_by_repeat.append(list(splitter.split(X, y)))

scores_by_depth = {depth: [] for depth in DEPTHS}

for depth in DEPTHS:
    for repeat_id, splits in enumerate(splits_by_repeat):
        fold_scores = []

        for fold_id, (train_idx, valid_idx) in enumerate(splits):
            model_seed = derive_seed(BASE_SEED, 2, repeat_id, fold_id)
            model = RandomForestClassifier(
                n_estimators=200,
                max_depth=depth,
                min_samples_leaf=2,
                random_state=model_seed,
                n_jobs=1,
            )

            X_fold_train = take_rows(X, train_idx)
            X_fold_valid = take_rows(X, valid_idx)
            y_fold_train = take_rows(y, train_idx)
            y_fold_valid = take_rows(y, valid_idx)

            model.fit(X_fold_train, y_fold_train)
            prediction = model.predict(X_fold_valid)
            fold_scores.append(
                f1_score(y_fold_valid, prediction, average="macro")
            )

        # Một điểm trung bình fold cho mỗi repeat và cấu hình.
        scores_by_depth[depth].append(float(np.mean(fold_scores)))

for depth, repeat_scores in scores_by_depth.items():
    values = np.asarray(repeat_scores)
    print(
        f"max_depth={depth}: "
        f"mean={values.mean():.4f}, "
        f"SD_across_repeats={values.std(ddof=1):.4f}"
    )
~~~

### 10.1. Đọc kết quả

- `splits_by_repeat` được tạo trước, vì vậy mọi độ sâu dùng cùng fold trong một repeat.
- `model_seed` không phụ thuộc vào `depth`, nên cùng fold và repeat nhận cùng seed ở mọi cấu hình.
- Mỗi repeat tạo một điểm trung bình qua 5 fold; SD cuối cùng được tính qua 5 repeat.
- `n_jobs=1` giúp ví dụ dễ tái lập và tránh thêm biến thiên do thực thi song song. Có thể tăng song song sau khi đã xác nhận tính tái lập trên môi trường cụ thể.
- `None` trong `max_depth` cho phép cây phát triển đến khi các điều kiện dừng khác được đáp ứng.

Mean ± SD ở đây mô tả biến thiên qua các lần chia được tạo trên cùng bộ dữ liệu. Nó không phải khoảng tin cậy tổng quát hóa độc lập và không nên diễn giải như thể đã lấy mẫu 5 bộ dữ liệu mới.

### 10.2. Chọn cấu hình và xác nhận

Sau khi chọn một hoặc vài cấu hình dẫn đầu bằng validation, hãy xác nhận độ ổn định của chúng bằng một ngân sách seed đã định trước. Khi đã chốt cấu hình, huấn luyện lại theo quy trình đã định và đánh giá test độc lập một lần. Nếu cần ước lượng hiệu năng của cả quy trình tìm kiếm, dùng nested cross-validation thay vì báo cáo điểm tốt nhất của vòng tìm kiếm như một ước lượng không thiên lệch.

## 11. Nhiễu và chiến lược tìm kiếm

### 11.1. Grid Search

Grid Search thường xác định trước lưới ứng viên. Nếu dùng cùng fold và estimator seed giữa các cấu hình, chênh lệch giữa các điểm số dễ diễn giải hơn. Tuy vậy, thử nhiều cấu hình vẫn tạo selection bias: điểm cao nhất có thể nhận nhiễu dương.

### 11.2. Random Search

Random Search có thêm seed để điều khiển việc lấy mẫu ứng viên. Hai lần tìm kiếm với seed khác nhau có thể khám phá những vùng khác nhau trong không gian siêu tham số.

Khi đánh giá độ ổn định của Random Search, nên lặp lại toàn bộ quy trình tìm kiếm với nhiều search seed và cùng ngân sách `n_iter`. Sau mỗi lần tìm kiếm, ghi cấu hình được chọn và điểm validation; không chỉ báo cáo lần chạy tốt nhất.

### 11.3. Bayesian Optimization

Bayesian Optimization thường có ngẫu nhiên ở khởi tạo, mô hình surrogate hoặc cách chọn ứng viên. Một lần tìm kiếm có thể đi theo đường khác khi seed thay đổi.

Để so sánh công bằng với Random Search hoặc Grid Search, cần cố định:

- Không gian tìm kiếm và miền giá trị hợp lệ.
- Ngân sách đánh giá (số lần fit hoặc chi phí tính toán).
- Dữ liệu và quy tắc cross-validation.
- Metric và quy tắc chọn cấu hình.
- Số lần lặp toàn bộ search và cách tổng hợp kết quả.

Không so sánh một lần Bayesian Optimization với nhiều lần Random Search rồi chỉ chọn kết quả tốt nhất của một bên. Phải so sánh các phân phối kết quả theo ngân sách tương đương.

## 12. Báo cáo kết quả khi có nhiễu

Một báo cáo có thể gồm ba lớp thông tin:

1. **Cấu hình được chọn:** siêu tham số, seed của quy trình lựa chọn và tiêu chí chọn.
2. **Độ ổn định:** mean, SD hoặc phân phối điểm qua các seed/split đã định trước.
3. **Đánh giá cuối:** metric trên test độc lập hoặc kết quả outer fold của nested CV, cùng khoảng tin cậy phù hợp.

Ví dụ bảng tổng hợp:

| Cấu hình | Số lần lặp | Mean macro-F1 | SD giữa lần lặp | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| A | 5 | ... | ... | Cùng fold theo từng repeat |
| B | 5 | ... | ... | Cùng fold theo từng repeat |
| C | 5 | ... | ... | Cùng fold theo từng repeat |

Nếu so sánh A và B theo cặp, thêm bảng chênh lệch:

| So sánh | Mean delta (A − B) | SD delta | Cách diễn giải |
| --- | ---: | ---: | --- |
| A − B | ... | ... | Delta dương nghiêng về A nếu metric càng cao càng tốt |

Luôn ghi rõ SD đang tính qua fold, qua repeat, qua seed estimator hay qua toàn bộ quy trình tìm kiếm. Các loại SD này mô tả nguồn biến thiên khác nhau.

### 12.1. Standard error qua nhiều lần chạy

Nếu có \(R\) lần chạy độc lập theo một thiết kế đã xác định, sai số chuẩn của trung bình qua lần chạy là:

\[
SE=\frac{SD}{\sqrt R}.
\]

Có thể xây dựng khoảng t cho trung bình của các lần chạy nếu giả định độc lập và phân phối phù hợp được chấp nhận. Nhưng khoảng này phản ánh độ bất định của trung bình qua các lần chạy theo thiết kế đó; nó không tự động là khoảng tin cậy cho hiệu năng trên quần thể mẫu mới.

Nếu mỗi lần chạy tái sử dụng cùng dữ liệu, các kết quả có thể phụ thuộc. Không nên dùng công thức trên mà bỏ qua cấu trúc này hoặc diễn giải nó như CI tổng quát hóa.

## 13. Nhật ký thí nghiệm để tái lập

Mỗi lần chạy tìm kiếm nên lưu tối thiểu:

- Mã thí nghiệm và thời điểm chạy.
- Phiên bản dữ liệu, checksum hoặc định danh snapshot dữ liệu.
- Danh sách split seed và estimator seed.
- Search seed và sampler/augmentation seed nếu có.
- Không gian tìm kiếm, danh sách ứng viên và thứ tự thử.
- Metric, splitter, số fold, số repeat và cách chia nhóm/thời gian.
- Phiên bản mã nguồn, Python, NumPy, scikit-learn và thư viện liên quan.
- Phần cứng, hệ điều hành, số luồng và cấu hình deterministic nếu có.
- Kết quả từng fold, từng repeat và cấu hình được chọn.

Không chỉ lưu cấu hình tốt nhất. Lịch sử các ứng viên và điểm số giúp phát hiện selection bias, lỗi thực thi và khác biệt giữa các lần tìm kiếm.

## 14. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng một seed rồi kết luận mô hình ổn định | Không đo được độ nhạy với ngẫu nhiên | Lặp lại với nhiều seed đã định trước |
| Chọn seed có điểm validation cao nhất | Thiên lệch do chọn kết quả may mắn | Tổng hợp qua seed, không tối ưu seed |
| Mỗi cấu hình dùng một bộ fold khác nhau | Chênh lệch bị lẫn với độ khó của fold | Dùng cùng danh sách split trong một lượt so sánh |
| Đổi cả split seed và estimator seed cùng lúc | Không biết nguồn biến thiên đến từ đâu | Tách seed theo vai trò và thay từng nguồn có chủ đích |
| Nhầm search seed với estimator seed | Không kiểm soát đúng thành phần ngẫu nhiên | Ghi seed riêng cho từng thành phần |
| Dùng `random_state=None` trong thí nghiệm cần tái lập | Kết quả phụ thuộc trạng thái toàn cục | Đặt seed rõ ràng và lưu cấu hình |
| Chia sẻ một PRNG mutable giữa các tác vụ song song | Kết quả phụ thuộc thứ tự gọi | Tạo seed hoặc stream con riêng cho mỗi tác vụ |
| Coi fold × repeat là các quan sát độc lập | Đánh giá thấp phụ thuộc dữ liệu | Mô tả đúng đơn vị lặp và thiết kế suy luận |
| Chọn cấu hình có điểm CV lớn nhất trong rất nhiều ứng viên rồi báo cáo như điểm cuối | Winner's curse và selection bias | Dùng test độc lập hoặc nested CV |
| Chỉ lưu seed mà không lưu phiên bản môi trường | Không tái lập được khi thư viện hoặc phần cứng đổi | Lưu phiên bản, phần cứng và cấu hình thực thi |
| Coi seed cố định bảo đảm kết quả giống trên mọi GPU | Bỏ qua kernel không xác định và sai khác số học | Dùng chế độ deterministic phù hợp và nêu giới hạn |

## 15. Bài tập tự luyện

### Bài 1 — Phân biệt các nguồn seed

Một thí nghiệm dùng `StratifiedKFold(random_state=10)`, `RandomForestClassifier(random_state=20)` và `RandomizedSearchCV(random_state=30)`.

1. Mỗi seed kiểm soát thành phần nào?
2. Nếu chỉ đổi seed 30, điều gì có thể thay đổi?
3. Nếu chỉ đổi seed 20, điều gì có thể thay đổi?
4. Vì sao nên lưu cả ba giá trị?

### Bài 2 — So sánh hai cấu hình

Hai cấu hình A và B được chạy trên cùng 5 fold. Chênh lệch macro-F1 theo fold của A trừ B là:

\[
[0.02,\;0.01,\;-0.01,\;0.03,\;0.00].
\]

1. Tính chênh lệch trung bình.
2. Có thể kết luận A luôn tốt hơn B không?
3. Vì sao việc dùng cùng fold có ích?
4. Vì sao không nên mặc định dùng paired t-test trên 5 chênh lệch này?

### Bài 3 — Độ ổn định qua seed

Một cấu hình đạt macro-F1 qua 5 seed là 0,81; 0,82; 0,80; 0,83; 0,79.

1. Tính mean.
2. Tính hoặc ước lượng SD mẫu.
3. Kết quả này cho biết điều gì về độ nhạy với seed?
4. Vì sao mean ± SD này chưa phải CI tổng quát hóa trên quần thể dữ liệu?

### Bài 4 — Winner's curse

Một nhóm thử 100 cấu hình và chọn cấu hình có điểm validation cao nhất. Sau đó nhóm báo cáo chính điểm cao nhất này như hiệu năng kỳ vọng của mô hình.

1. Vì sao điểm cao nhất có thể lạc quan?
2. Seed có nên được xem là một siêu tham số để tối ưu không?
3. Đề xuất hai cách xác nhận cấu hình được chọn.

### Bài 5 — Thiết kế quản lý seed

Bạn cần so sánh Random Forest và Logistic Regression trên dữ liệu phân loại. Muốn tách ảnh hưởng của cách chia dữ liệu và ảnh hưởng của quá trình học.

1. Đặt những loại seed nào?
2. Khi khảo sát siêu tham số, nên cố định yếu tố nào giữa các cấu hình?
3. Khi đo độ ổn định, nên thay đổi yếu tố nào và báo cáo ra sao?
4. Cần lưu những thông tin môi trường nào để tái lập?

### Đáp án tự đối chiếu

**Bài 1:** Seed 10 kiểm soát cách chia fold; seed 20 kiểm soát ngẫu nhiên bên trong Random Forest; seed 30 kiểm soát việc lấy mẫu cấu hình của RandomizedSearchCV. Đổi seed 30 có thể tạo danh sách ứng viên khác; đổi seed 20 có thể tạo rừng cây khác. Lưu cả ba giúp tái lập và xác định nguồn biến thiên.

**Bài 2:** Chênh lệch trung bình là \((0,02+0,01-0,01+0,03+0)/5=0,01\). A không tốt hơn ở mọi fold vì có một fold delta âm và một fold bằng 0. Cùng fold giúp giảm nhiễu do độ khó khác nhau giữa các fold. Năm fold không mặc nhiên độc lập vì tập train chồng lấp, nên paired t-test thông thường có thể đánh giá thấp sai số chuẩn.

**Bài 3:** Mean bằng 0,81. SD mẫu xấp xỉ 0,0158. Các điểm số dao động quanh 0,81 với mức biến thiên quan sát được khoảng 0,016, cho thấy cấu hình có độ nhạy nhất định với seed. Các lần chạy dùng cùng bộ dữ liệu và có thể dùng các fold phụ thuộc, nên mean ± SD mô tả độ ổn định theo thiết kế chạy chứ không phải CI cho hiệu năng quần thể.

**Bài 4:** Khi thử nhiều cấu hình, một cấu hình có thể đứng đầu do nhiễu dương ngẫu nhiên; chọn cực đại làm điểm ước lượng lạc quan. Seed là nguồn ngẫu nhiên cần lấy trung bình hoặc mô tả độ ổn định, không nên chọn seed tốt nhất. Có thể xác nhận bằng nhiều seed/split định trước và đánh giá trên test độc lập; nếu cần ước lượng toàn bộ quy trình tìm kiếm, dùng nested CV.

**Bài 5:** Tách split seed, estimator seed và có thể cả seed của sampler/search. Trong một lượt so sánh, giữ cùng fold và quy tắc seed giữa các cấu hình; thay estimator seed có kiểm soát khi đo độ nhạy. Báo cáo mean, SD và chênh lệch theo cặp seed. Lưu phiên bản dữ liệu, mã, thư viện, Python, phần cứng, số luồng, cấu hình deterministic và toàn bộ lịch sử tìm kiếm.

## 16. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Seed | Giá trị khởi tạo trạng thái PRNG để tái tạo chuỗi giả ngẫu nhiên |
| Reproducibility | Khả năng tạo lại kết quả trong điều kiện môi trường và cấu hình tương ứng |
| Stability | Mức độ ít biến động khi thay đổi seed hoặc cách chia hợp lý |
| Split seed | Kiểm soát cách chia dữ liệu |
| Estimator seed | Kiểm soát ngẫu nhiên bên trong thuật toán học |
| Search seed | Kiểm soát cách lấy mẫu ứng viên của thuật toán tìm kiếm |
| Common random numbers | Dùng điều kiện ngẫu nhiên chung để giảm nhiễu khi so sánh |
| Repeated runs | Lặp lại thí nghiệm để đo độ nhạy và độ ổn định |
| Winner's curse | Điểm cao nhất trong nhiều phép thử có thể cao do may mắn |
| Nested CV | Đánh giá toàn bộ quy trình chọn siêu tham số bằng vòng ngoài |
| Seed hierarchy | Sinh seed con theo nhánh và chỉ số thí nghiệm từ seed gốc |
| Experiment log | Nhật ký dữ liệu, seed, cấu hình, môi trường và kết quả |

**Kết luận:** Seed giúp kiểm soát và tái lập các nguồn giả ngẫu nhiên, còn nhiều lần chạy với seed khác nhau giúp đánh giá độ nhạy của kết quả. Khi tìm siêu tham số, hãy tách seed của bộ chia dữ liệu, estimator và thuật toán tìm kiếm; dùng cùng fold để so sánh cấu hình trong một lượt; sau đó xác nhận cấu hình dẫn đầu qua nhiều lần chạy đã định trước. Không chọn seed may mắn, không xem fold hoặc repeat trên cùng dữ liệu là các bộ dữ liệu độc lập, và luôn giữ test hoặc outer fold cho đánh giá cuối của quy trình lựa chọn.
