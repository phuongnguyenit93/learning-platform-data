# Thiết lập seed khi phân tích có lấy mẫu hoặc thuật toán ngẫu nhiên

> **Chương:** Tái lập và tự động hóa  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao cần thiết lập seed?

Nhiều quy trình phân tích sử dụng yếu tố ngẫu nhiên:

- Lấy mẫu một tập con để kiểm tra dữ liệu hoặc khảo sát khách hàng.
- Chia dữ liệu thành tập huấn luyện, validation và test.
- Bootstrap để ước lượng khoảng tin cậy.
- Permutation test để kiểm định giả thuyết.
- Mô phỏng Monte Carlo để tính rủi ro hoặc dự báo.
- Thuật toán học máy có khởi tạo ngẫu nhiên, subsampling hoặc stochastic optimization.
- Chọn ngẫu nhiên một tập đối tượng cho pilot hoặc kiểm tra thủ công.

Nếu mỗi lần chạy tạo ra một mẫu hoặc kết quả khác nhau, người phân tích khó xác định thay đổi đến từ **dữ liệu, mã, tham số hay một lần rút ngẫu nhiên khác**. Người khác cũng khó tái lập con số trong báo cáo để kiểm tra.

**Seed** (hạt giống) là giá trị khởi tạo trạng thái của bộ sinh số giả ngẫu nhiên. Khi dùng cùng thuật toán sinh số, cùng seed và cùng chuỗi thao tác, chương trình thường tạo lại cùng chuỗi số giả ngẫu nhiên. Điều đó giúp kiểm tra, debug, đối chiếu và tái chạy phân tích.

\[
\boxed{
\text{Cùng seed}
+\text{cùng bộ sinh}
+\text{cùng dữ liệu}
+\text{cùng quy trình}
\Rightarrow \text{kết quả có thể tái lập}.
}
\]

Cụm “có thể tái lập” có điều kiện. **Seed không tự bảo đảm toàn bộ pipeline tái lập**: phiên bản thư viện, thứ tự dòng, môi trường, thuật toán, phần cứng và cách chạy song song cũng có thể ảnh hưởng kết quả.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích seed và bộ sinh số giả ngẫu nhiên (PRNG).
2. Phân biệt tái lập chuỗi ngẫu nhiên với tái lập toàn bộ phân tích.
3. Chọn và ghi lại seed cho lấy mẫu, chia tập dữ liệu, bootstrap, permutation và mô hình ngẫu nhiên.
4. Dùng Python random, NumPy Generator, pandas và scikit-learn đúng cách.
5. Dùng set.seed() và các cơ chế RNG song song trong R.
6. Tạo các luồng ngẫu nhiên độc lập cho nhiều bước và nhiều worker.
7. Tránh lỗi đặt lại cùng seed trong vòng lặp khiến các lần lặp dùng cùng mẫu.
8. Hiểu vì sao cùng một số seed ở Python và R không tạo cùng một mẫu.
9. Ghi data snapshot, thứ tự dữ liệu, phiên bản phần mềm và cấu hình cần thiết.
10. Kiểm tra tính tái lập bằng cách chạy lại từ môi trường sạch.
11. Lưu sample IDs khi cần một tập đối tượng giống hệt giữa nhiều công cụ.
12. Không dùng seed để chọn kết quả đẹp hoặc thay thế thiết kế thống kê.
13. Phân biệt seed phân tích với khóa bảo mật và nguồn ngẫu nhiên mật mã.
14. Thiết kế workflow có log, manifest, kiểm tra và lưu dấu vết.
15. Tự giải bài tập và đối chiếu kết quả bằng đáp án.

## 3. Ngẫu nhiên trong máy tính thực chất là gì?

Máy tính thông thường không tự tạo ra “ngẫu nhiên toán học tuyệt đối” khi gọi hàm lấy số ngẫu nhiên trong thư viện phân tích. Một **pseudo-random number generator (PRNG)** tạo ra dãy số có vẻ ngẫu nhiên bằng một thuật toán xác định.

Có thể hình dung PRNG như một máy trạng thái:

\[
S_{t+1}=f(S_t),\qquad X_t=g(S_t),
\]

trong đó:

- \(S_t\) là trạng thái bộ sinh tại bước \(t\).
- \(f\) là quy tắc cập nhật trạng thái.
- \(g\) biến trạng thái thành giá trị ngẫu nhiên đầu ra.
- **Seed** khởi tạo trạng thái ban đầu \(S_0\).

Nếu thuật toán và trạng thái ban đầu giống nhau, dãy đầu ra thường giống nhau. Một số PRNG hiện đại có trạng thái lớn và cách sinh phức tạp, nhưng nguyên tắc tái lập vẫn dựa vào trạng thái khởi tạo và quy trình tiêu thụ số ngẫu nhiên.

Seed **không phải** một lệnh “làm dữ liệu ngẫu nhiên hơn”. Nó quyết định điểm bắt đầu của một chuỗi giả ngẫu nhiên có thể tái tạo.

## 4. Seed, PRNG, sampling và random_state khác nhau thế nào?

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Seed** | Giá trị khởi tạo trạng thái PRNG | 20270115 |
| **PRNG** | Thuật toán tạo chuỗi số giả ngẫu nhiên | NumPy PCG64, R Mersenne-Twister |
| **RNG object** | Đối tượng giữ trạng thái PRNG trong chương trình | NumPy Generator |
| **Sampling** | Quy trình chọn một phần tử/tập phần tử từ population | Chọn 500 booking từ bảng |
| **Random state** | Tham số hoặc trạng thái ngẫu nhiên mà thư viện sử dụng | random_state=42 |
| **Reproducibility manifest** | Hồ sơ đầy đủ để tái lập một lần chạy | Seed + code commit + data version + environment |

Trong scikit-learn, random_state là tên tham số thường gặp để truyền seed hoặc RNG object cho thành phần có ngẫu nhiên. Trong NumPy, Generator là đối tượng dùng để sinh số. Trong R, set.seed() khởi tạo trạng thái của RNG hiện tại.

Không phải mọi hàm có chữ random đều nhận cùng loại tham số. Cần đọc hợp đồng API của thư viện đang dùng.

## 5. Đặt seed giải quyết được điều gì và không giải quyết được điều gì?

| Có thể hỗ trợ | Không tự giải quyết |
| --- | --- |
| Lặp lại một chuỗi số giả ngẫu nhiên trong cùng điều kiện | Dữ liệu nguồn bị thay đổi |
| Tạo lại sample/split khi input và thuật toán ổn định | Thứ tự input không xác định |
| Debug một mô hình có thành phần ngẫu nhiên | Khác phiên bản thư viện/thuật toán |
| Đối chiếu kết quả giữa hai lần chạy cùng môi trường | Nondeterminism do GPU/parallel execution |
| Ghi lại assignment ngẫu nhiên để audit | Sai metric, selection bias hoặc leakage |
| Giúp kiểm tra thay đổi do code | Chứng minh kết quả đúng về mặt thống kê |

Một lần chạy có cùng seed nhưng dữ liệu được cập nhật thêm booking vẫn có thể tạo ra sample khác. Một mô hình cùng seed nhưng đổi phiên bản thư viện có thể dùng thuật toán khởi tạo hoặc quy tắc tie-breaking khác.

**Seed là một thành phần của reproducibility, không phải toàn bộ reproducibility.**

## 6. Ba mức tái lập cần phân biệt

### 6.1. Tái lập chính xác (bitwise/exact)

Kết quả đầu ra giống từng bit hoặc từng giá trị đã quy định. Mức này hữu ích cho kiểm tra pipeline deterministic, nhưng có thể khó bảo đảm khi thay phần cứng, BLAS, GPU kernel, thứ tự phép cộng song song hoặc phiên bản thư viện.

### 6.2. Tái lập theo thống kê (statistical)

Một lần chạy mới có thể cho mẫu hoặc estimate khác, nhưng phân phối và tính chất thống kê nằm trong mức kỳ vọng. Ví dụ hai bootstrap runs có quantile hơi khác nhau nhưng sai số Monte Carlo phù hợp với số lần lặp.

### 6.3. Tái lập theo quy trình (procedural)

Người khác có thể khôi phục dữ liệu, môi trường, code, tham số, seed, bước chạy và cách diễn giải để kiểm tra kết luận. Kết quả không nhất thiết bitwise giống nhau nếu có thành phần nondeterministic đã được ghi rõ.

Một báo cáo phân tích nên nói rõ mức nào được yêu cầu. Đừng hứa “chạy ở máy nào cũng ra đúng từng chữ số” nếu pipeline dùng thư viện hoặc phần cứng không deterministic.

## 7. Seed có phải là số bí mật hoặc bằng chứng về độ tin cậy không?

Không.

- Seed trong phân tích thường được lưu để tái lập; nó không phải password hay API key.
- Seed lớn hơn không đồng nghĩa kết quả tốt hơn.
- Seed 42 không có ý nghĩa thống kê đặc biệt.
- Đặt seed không làm tăng sample size, power, tính đại diện hay độ chính xác.
- Chọn một seed vì nó tạo p-value đẹp là một dạng **seed shopping** và có thể làm sai lệch kết luận.
- Seed không thay thế randomization protocol, allocation concealment hay kiểm soát bias.

Nếu cần tạo token, khóa hoặc dữ liệu bảo mật, phải dùng nguồn ngẫu nhiên mật mã phù hợp (CSPRNG), không dùng PRNG phân tích thông thường. Ngược lại, nếu đang làm phân tích, việc dùng CSPRNG không tự giúp quy trình dễ tái lập.

## 8. Ca thực hành xuyên suốt: lấy mẫu booking để kiểm tra chất lượng dữ liệu

Một nhóm Analytics cần lấy mẫu booking hoàn tất để rà soát các trường thời gian thuê, giá trị giao dịch và trạng thái hoàn tiền.

**Dữ liệu dưới đây hoàn toàn giả định, dùng cho học tập.**

| Tham số | Giá trị |
| --- | --- |
| Population | 50.000 booking hoàn tất đến hết 31/01/2027 |
| Khóa duy nhất | booking_id |
| Snapshot | completed_bookings_20270131_v1 |
| Data as of | 05/02/2027 09:00, Asia/Ho_Chi_Minh |
| Sample size | 500 booking |
| Sampling method | Simple random sample, không hoàn lại |
| Master seed | 20270115 |
| Mục đích | Kiểm tra chất lượng dữ liệu, không ước lượng hiệu quả treatment |
| Người phụ trách | Analytics QA owner |

Nhóm cần một mẫu 500 booking mà analyst khác có thể tạo lại từ đúng snapshot. Nếu sau này bảng có thêm booking tháng 2, mẫu cũ vẫn phải truy xuất được; không chạy lại trên bảng live rồi gọi đó là cùng sample.

## 9. Workflow thiết lập seed đúng cách

Một quy trình thực hành có thể theo thứ tự:

1. **Đóng băng population:** xác định snapshot, cutoff, filter, timezone và khóa duy nhất.
2. **Chuẩn hóa thứ tự:** sắp xếp theo khóa ổn định, có tie-breaker nếu khóa không unique.
3. **Chọn PRNG và seed:** ghi cả hai, không chỉ một con số.
4. **Tạo RNG object:** ưu tiên trạng thái cục bộ thay vì thay đổi global RNG không cần thiết.
5. **Lấy mẫu/chạy thuật toán:** ghi tham số và thứ tự các bước tiêu thụ RNG.
6. **Lưu sample IDs hoặc artifact:** để có thể audit đúng các dòng đã được chọn.
7. **Lưu manifest:** code commit, data snapshot, versions, environment, seed và output reference.
8. **Tái chạy:** dùng một process/môi trường sạch, xác minh số lượng và ID trùng khớp.
9. **Ghi sai khác:** nếu không giống, tìm nguyên nhân thay vì đổi seed cho tới khi kết quả trông hợp lý.

\[
\text{Snapshot}
\rightarrow \text{Stable ordering}
\rightarrow \text{PRNG + seed}
\rightarrow \text{Sample}
\rightarrow \text{Manifest}
\rightarrow \text{Replay check}.
\]

## 10. Vì sao thứ tự dữ liệu phải ổn định trước khi lấy mẫu?

PRNG tạo ra chỉ số hoặc vị trí chọn. Nếu hai lần chạy có cùng seed nhưng các booking được xếp theo thứ tự khác nhau, cùng chỉ số có thể trỏ tới **booking khác**.

Ví dụ:

| Lần chạy | Vị trí 1 | Vị trí 2 | Vị trí 3 | Vị trí 4 |
| --- | --- | --- | --- | --- |
| A | BK-001 | BK-002 | BK-003 | BK-004 |
| B | BK-003 | BK-001 | BK-004 | BK-002 |

Nếu PRNG chọn vị trí 1 và 4, lần A chọn BK-001/BK-004; lần B chọn BK-003/BK-002.

Do đó:
- Sắp xếp theo khóa ổn định trước khi lấy mẫu.
- Khóa phải unique hoặc có tie-breaker.
- Không dựa vào thứ tự vật lý của database, file hoặc partition.
- Ghi điều kiện lọc và thứ tự sort vào manifest.
- Khi snapshot thay đổi, tạo snapshot/version mới.

**Cùng seed + khác thứ tự dòng không đảm bảo cùng sample IDs.**

## 11. Ví dụ Python: lấy mẫu với NumPy Generator

~~~python
import numpy as np
import pandas as pd

MASTER_SEED = 20270115
SAMPLE_SIZE = 500

# df phải được đọc từ snapshot đã đóng băng,
# với booking_id không null và duy nhất.
assert df["booking_id"].notna().all()
assert df["booking_id"].is_unique
assert len(df) == 50_000

# Thứ tự ổn định trước khi tạo các chỉ số ngẫu nhiên.
df = (
    df.sort_values("booking_id", kind="mergesort")
      .reset_index(drop=True)
)

rng = np.random.default_rng(MASTER_SEED)
chosen_positions = rng.choice(
    len(df),
    size=SAMPLE_SIZE,
    replace=False
)

sample = df.iloc[chosen_positions].copy()
sample_ids = sample["booking_id"].sort_values().tolist()

assert len(sample) == SAMPLE_SIZE
assert sample["booking_id"].is_unique
print(sample_ids[:10])
~~~

default_rng() tạo một Generator cục bộ. Dùng rng.choice() làm rõ RNG nào tạo mẫu và tránh phụ thuộc trạng thái random toàn cục của NumPy.

Trong ví dụ này, danh sách ID được sắp xếp khi lưu để so sánh dễ hơn. Việc sắp xếp ID sau sampling **không thay đổi thành phần mẫu**. Nếu thứ tự ngẫu nhiên của mẫu có ý nghĩa cho một bước tiếp theo, cần lưu cả thứ tự được chọn hoặc tạo artifact riêng.

## 12. Ví dụ Python: pandas và scikit-learn

### Lấy mẫu bằng pandas

~~~python
MASTER_SEED = 20270115

pandas_sample = (
    df.sort_values("booking_id", kind="mergesort")
      .sample(n=500, replace=False, random_state=MASTER_SEED)
)
~~~

DataFrame.sample() nhận random_state. Cùng seed, cùng DataFrame đã sắp xếp và cùng phiên bản pandas/NumPy hỗ trợ tái tạo kết quả trong cùng điều kiện.

### Chia train/test

~~~python
from sklearn.model_selection import train_test_split

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=20270115,
    stratify=y
)
~~~

stratify=y giữ tỷ lệ lớp gần với dữ liệu gốc trong từng tập. Nó không thay cho split theo thời gian hoặc theo khách hàng nếu bài toán có leakage theo thời gian/nhóm.

### Mô hình có khởi tạo ngẫu nhiên

~~~python
from sklearn.ensemble import RandomForestClassifier

model = RandomForestClassifier(
    n_estimators=300,
    max_depth=12,
    random_state=20270115,
    n_jobs=1
)
model.fit(X_train, y_train)
~~~

Cần truyền seed cho **từng thành phần có random behavior**. Đặt seed một lần ở đầu notebook không đảm bảo mọi thư viện tự dùng cùng global state. Trong scikit-learn, truyền một integer seed cho từng estimator/splitter thường dễ kiểm soát hơn chia sẻ một RandomState object có trạng thái bị tiêu thụ; thứ tự gọi các estimator có thể ảnh hưởng object dùng chung. n_jobs=1 làm ví dụ đơn giản hơn; với thuật toán parallel hoặc backend khác, còn phải kiểm tra tính deterministic theo phiên bản và môi trường.

## 13. Python: dùng RNG object cục bộ cho từng bước

Có thể tạo một RNG object riêng cho mỗi nhiệm vụ. Cách này giúp bước bootstrap không tiêu thụ mất trạng thái ngẫu nhiên mà bước lấy mẫu đang dùng.

~~~python
MASTER_SEED = 20270115

sample_rng = np.random.default_rng(MASTER_SEED)
bootstrap_rng = np.random.default_rng(MASTER_SEED + 1)
permutation_rng = np.random.default_rng(MASTER_SEED + 2)

sample_positions = sample_rng.choice(
    len(df), size=500, replace=False
)

values = df["rental_duration_days"].dropna().to_numpy()
bootstrap_means = np.empty(10_000)

for b in range(len(bootstrap_means)):
    draw = bootstrap_rng.choice(
        values, size=len(values), replace=True
    )
    bootstrap_means[b] = draw.mean()

print(np.quantile(bootstrap_means, [0.025, 0.5, 0.975]))
~~~

Đoạn mã minh họa ba stream tách biệt. Trong dự án lớn, không nên tùy tiện cộng 1, cộng 2 vào seed rồi dùng ở khắp nơi. Hãy lưu mapping tên stream và seed/child state trong manifest để người khác biết seed nào thuộc bước nào.

## 14. Python: tạo seed con bằng SeedSequence

NumPy hỗ trợ tạo các luồng con từ một master seed. Đây là cách phù hợp hơn khi một pipeline có nhiều tác vụ độc lập hoặc nhiều worker.

~~~python
MASTER_SEED = 20270115

root = np.random.SeedSequence(MASTER_SEED)
sample_ss, bootstrap_ss, permutation_ss = root.spawn(3)

rng_sample = np.random.default_rng(sample_ss)
rng_bootstrap = np.random.default_rng(bootstrap_ss)
rng_permutation = np.random.default_rng(permutation_ss)

sample_positions = rng_sample.choice(
    len(df), size=500, replace=False
)

bootstrap_draw = rng_bootstrap.choice(
    values, size=len(values), replace=True
)

shuffled_labels = rng_permutation.permutation(labels)
~~~

Cần ghi lại thứ tự spawn và tên nhiệm vụ tương ứng. Nếu lần chạy sau đổi thứ tự các lời gọi spawn, child stream được gán cho từng bước có thể đổi. Đối với workflow cần tên stream ổn định qua các lần refactor, có thể dùng một hàm sinh seed theo nhãn cố định (mục tiếp theo), hoặc lưu seed con trong manifest.

## 15. Python: tạo seed theo tên bước một cách ổn định

Không nên dùng hàm built-in hash() của Python để tạo seed lưu lâu dài. Hash của string có thể được randomize giữa các process theo cấu hình hash seed, nên cùng nhãn có thể cho kết quả khác khi chạy ở process mới.

Một cách đơn giản là dùng SHA-256 để ánh xạ master seed và tên bước thành seed 32-bit:

~~~python
import hashlib

def seed_for(label: str, master_seed: int) -> int:
    payload = f"{master_seed}:{label}".encode("utf-8")
    digest = hashlib.sha256(payload).digest()
    return int.from_bytes(digest[:4], byteorder="big")

MASTER_SEED = 20270115

SEEDS = {
    "sample": seed_for("sample", MASTER_SEED),
    "bootstrap": seed_for("bootstrap", MASTER_SEED),
    "permutation": seed_for("permutation", MASTER_SEED),
    "model": seed_for("model", MASTER_SEED),
}

rng_sample = np.random.default_rng(SEEDS["sample"])
rng_bootstrap = np.random.default_rng(SEEDS["bootstrap"])
~~~

Cùng master seed và cùng label sẽ cho cùng seed con trong các process. Ghi mapping này vào manifest. Seed 32-bit có thể có collision nếu tạo rất nhiều stream; nếu số stream lớn, cần kiểm collision hoặc dùng SeedSequence với quản lý stream phù hợp.

SHA-256 ở đây chỉ tạo nhãn seed ổn định, **không biến PRNG phân tích thành CSPRNG** và không dùng thay khóa bảo mật.

## 16. Đừng đặt lại cùng seed bên trong vòng lặp

Một lỗi thường gặp:

~~~python
samples = []

for run in range(5):
    np.random.seed(20270115)
    samples.append(
        np.random.choice(values, size=100, replace=True)
    )
~~~

Mỗi vòng lặp khởi động lại cùng trạng thái, nên các lần rút có thể lặp lại cùng một mẫu. Nếu mục tiêu là thực hiện 5 bootstrap replicates khác nhau, hãy tạo RNG một lần ở ngoài vòng lặp:

~~~python
rng = np.random.default_rng(20270115)
samples = []

for run in range(5):
    samples.append(
        rng.choice(values, size=100, replace=True)
    )
~~~

Khi một stream được dùng liên tục, mỗi lần gọi sẽ tiêu thụ trạng thái tiếp theo. Không đặt lại seed giữa các lần lặp trừ khi **cố ý** muốn tái tạo đúng cùng một phép rút.

Cũng không nên nhầm “5 lần chạy của pipeline” với “5 replicate trong một lần chạy”. Nếu muốn 5 pipeline độc lập có thể tái lập, hãy gán 5 seed con riêng và ghi mapping.

## 17. Python random và NumPy là hai bộ sinh khác nhau

Thư viện chuẩn Python có module random; NumPy có hệ thống Generator riêng. Đặt seed cho một thư viện **không tự đặt seed cho thư viện còn lại**.

~~~python
import random
import numpy as np

MASTER_SEED = 20270115

python_rng = random.Random(MASTER_SEED)
numpy_rng = np.random.default_rng(MASTER_SEED)

python_sample = python_rng.sample(range(10_000), 20)
numpy_sample = numpy_rng.choice(
    10_000, size=20, replace=False
)

assert len(python_sample) == 20
assert len(numpy_sample) == 20
~~~

Dùng object cục bộ như Random và Generator giúp kiểm soát trạng thái tốt hơn việc sửa global state bằng random.seed() hoặc np.random.seed(). Nếu thư viện chỉ nhận seed integer, hãy truyền seed đã ghi rõ cho chính thành phần đó.

**Cùng integer seed không có nghĩa Python random và NumPy sẽ tạo cùng chuỗi số.** Mỗi bộ sinh có thuật toán và cách chuyển trạng thái thành đầu ra riêng.

## 18. Seed cho bootstrap: tái lập phép xấp xỉ Monte Carlo

Bootstrap lấy mẫu có hoàn lại từ dữ liệu quan sát để xấp xỉ phân phối của một statistic. Seed giúp tạo lại cùng các lần rút bootstrap trong cùng môi trường.

~~~python
import numpy as np

values = df["rental_duration_days"].dropna().to_numpy()
B = 10_000
rng = np.random.default_rng(20270115)

boot_means = np.empty(B)

for b in range(B):
    draw = rng.choice(values, size=len(values), replace=True)
    boot_means[b] = draw.mean()

ci = np.quantile(boot_means, [0.025, 0.975])
print("Bootstrap percentile interval:", ci)
~~~

Cần phân biệt:

- **Seed** làm lần chạy có thể tái lập.
- **B**, số lần bootstrap, quyết định độ nhiễu Monte Carlo của xấp xỉ.
- **Dữ liệu và cách lấy mẫu** quyết định bootstrap đang phản ánh population/estimand nào.
- Seed không sửa được sampling bias, dependence hoặc cách resample sai.

Nếu hai lần chạy có seed khác nhau, percentile có thể chênh nhẹ. Tăng B thường giảm Monte Carlo error, nhưng không làm dữ liệu gốc đại diện hơn. Nếu dữ liệu có cluster theo đối tác hoặc khách hàng, cần resample theo cluster phù hợp thay vì coi từng booking độc lập.

## 19. Seed cho permutation test

Permutation test tạo phân phối null bằng cách hoán đổi nhãn/assignment theo quy tắc hợp lệ của thiết kế. Seed giúp tái tạo các permutation đã lấy.

Trong ví dụ dưới đây, group_control và group_treatment là hai vector outcome số đã được tạo từ đúng hai nhóm theo thiết kế cần kiểm định.

~~~python
import numpy as np

rng = np.random.default_rng(20270115)
B = 20_000

observed = abs(group_treatment.mean() - group_control.mean())
combined = np.concatenate([group_control, group_treatment])
n_control = len(group_control)

extreme = 0
for _ in range(B):
    permuted = rng.permutation(combined)
    perm_control = permuted[:n_control]
    perm_treatment = permuted[n_control:]
    statistic = abs(perm_treatment.mean() - perm_control.mean())
    extreme += statistic >= observed

p_value_mc = (extreme + 1) / (B + 1)
print(p_value_mc)
~~~

Ví dụ này chỉ phù hợp với thiết kế mà phép hoán vị giữa các quan sát là hợp lệ dưới null. Với randomized experiment theo partner, cluster hoặc stratified assignment, phải hoán vị theo đúng đơn vị và cấu trúc phân tầng của thiết kế. Không được shuffle từng dòng booking nếu assignment thực tế ở cấp partner.

Công thức cộng 1 ở tử và mẫu tránh báo p-value Monte Carlo bằng 0 chỉ vì số lần mô phỏng hữu hạn. Nó không làm phép kiểm định hợp lệ nếu permutation scheme sai.

## 20. Seed khi tìm kiếm siêu tham số và so sánh mô hình

Một thuật toán như random search chọn ngẫu nhiên các cấu hình hyperparameter. Nếu mỗi lần chạy dùng seed khác, danh sách cấu hình được thử cũng khác.

Để so sánh công bằng:

- Lưu seed của search procedure.
- Lưu không gian tìm kiếm và số cấu hình.
- Dùng cùng split/fold assignments khi so mô hình, nếu mục tiêu là so trên cùng điều kiện.
- Ghi seed riêng cho model initialization nếu thuật toán có random behavior.
- Không chỉ báo cấu hình tốt nhất; lưu cả search history.
- Đánh giá cuối trên test set chưa dùng để chọn hyperparameter.

Seed cố định không loại bỏ variance của mô hình. Nên chạy nhiều seed độc lập khi mục tiêu là đánh giá độ nhạy của thuật toán với random initialization; báo mean, spread và số lần chạy thay vì chỉ chọn lần tốt nhất.

## 21. Train/test split: seed không sửa được leakage

Ví dụ split ngẫu nhiên:

~~~python
from sklearn.model_selection import train_test_split

X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.20,
    random_state=20270115,
    stratify=y
)
~~~

Cùng seed tái tạo split khi thứ tự dòng và input giữ nguyên. Nhưng nếu một khách có nhiều booking, các booking cùng khách có thể rơi vào cả train và test. Khi đó model có thể học đặc điểm riêng của khách và đánh giá quá lạc quan.

Chọn chiến lược split theo câu hỏi:

| Mục tiêu dự báo | Cách chia thường cần cân nhắc |
| --- | --- |
| Dự báo booking tương lai | Time-based split |
| Tổng quát hóa sang khách mới | Group split theo customer |
| Tổng quát hóa sang đối tác mới | Group split theo partner |
| Phân loại có mất cân bằng | Stratified split, nếu không vi phạm cấu trúc thời gian/nhóm |
| Dữ liệu panel theo nhiều kỳ | Split theo entity/time phù hợp |

**Đúng seed nhưng sai split vẫn là phân tích sai.** Seed chỉ giúp tái lập lựa chọn đã định nghĩa.

## 22. Seed cho cross-validation

Nếu dùng K-fold, thứ tự phân fold có thể được shuffle. Cần cố định random_state của splitter và lưu số fold, shuffle, stratification hoặc group/time rules.

~~~python
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.ensemble import RandomForestClassifier

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=20270115
)

model = RandomForestClassifier(
    n_estimators=300,
    random_state=20270116,
    n_jobs=1
)

scores = cross_val_score(
    model, X, y,
    cv=cv,
    scoring="roc_auc"
)
print(scores.mean(), scores.std())
~~~

Ở đây splitter và estimator dùng hai seed khác nhau để tách nhiệm vụ. Đây là một quy ước minh họa, không có yêu cầu phải dùng hai số liên tiếp. Nếu dùng GroupKFold hoặc time-series split không có shuffle, có thể không có seed cần đặt cho chính splitter đó.

Khi so nhiều mô hình, cố định fold assignments giúp giảm biến thiên do split khác nhau. Nhưng nếu cần đo độ nhạy theo fold/seed, hãy thực hiện thêm một protocol riêng, không thay đổi seed giữa các model mà không ghi.

## 23. R: đặt seed và ghi loại RNG

Trong R, set.seed() khởi tạo trạng thái của bộ sinh số ngẫu nhiên hiện hành.

~~~r
MASTER_SEED <- 20270115

set.seed(MASTER_SEED)

stopifnot(
  !anyNA(df$booking_id),
  !anyDuplicated(df$booking_id),
  nrow(df) == 50000
)

df <- df[order(df$booking_id, method = "radix"), ]

sample_index <- sample.int(
  n = nrow(df),
  size = 500,
  replace = FALSE
)

sample_data <- df[sample_index, ]
sample_ids <- sort(sample_data$booking_id)

stopifnot(
  nrow(sample_data) == 500,
  length(unique(sample_ids)) == 500
)

print(head(sample_ids, 10))
~~~

Ghi lại:

~~~r
R.version.string
RNGkind()
~~~

Loại RNG, normal generator và sample generator ảnh hưởng chuỗi được sinh. Hành vi của sample() trong R từng có thay đổi giữa phiên bản, vì vậy khi tái lập một phân tích cũ, cần ghi phiên bản R và RNGkind tại thời điểm chạy.

RNGversion() có thể giúp khôi phục quy tắc RNG mặc định của một phiên bản R cũ khi cần tái lập lịch sử. Chỉ dùng khi biết phiên bản đích và ghi rõ lý do; không tùy tiện gọi nó trong mọi dự án.

## 24. R: bootstrap và permutation với set.seed

~~~r
set.seed(20270115)

values <- na.omit(df$rental_duration_days)
B <- 10000

boot_means <- replicate(
  B,
  mean(sample(values, size = length(values), replace = TRUE))
)

quantile(boot_means, c(0.025, 0.5, 0.975))
~~~

Đoạn mã gọi sample() liên tục trong cùng một stream nên các bootstrap draws khác nhau. Không đặt set.seed() bên trong replicate vì sẽ khởi động lại chuỗi mỗi lần.

Nếu chạy lại toàn bộ đoạn mã với cùng dữ liệu, cùng R version và cùng RNG configuration, bootstrap draws có thể tái lập. Khi đổi B, seed hoặc thứ tự gọi các hàm random trước đó, kết quả Monte Carlo có thể đổi.

## 25. R: chạy song song với các luồng độc lập

Khi dùng nhiều worker, không nên khởi tạo tất cả worker bằng cùng một seed rồi để chúng chạy cùng tác vụ. Các worker có thể sinh các chuỗi giống nhau hoặc tương quan ngoài ý muốn.

Với package parallel trong R, có thể dùng L'Ecuyer-CMRG để tạo các stream/substream phù hợp cho tính toán song song:

~~~r
cl <- parallel::makeCluster(4)

parallel::clusterSetRNGStream(
  cl,
  iseed = 20270115
)

results <- parallel::parLapply(
  cl,
  X = seq_len(4),
  fun = function(worker_id) {
    mean(rnorm(1000))
  }
)

parallel::stopCluster(cl)
print(results)
~~~

Cần:
- Ghi số worker và cách chia task.
- Dùng cơ chế parallel RNG đã được thư viện hỗ trợ.
- Không gán cùng seed thủ công cho từng worker.
- Giữ mapping worker/stream ổn định nếu cần tái tạo từng task.
- Kiểm tra phiên bản R, package và backend.

Với hệ sinh thái future, future.apply, tùy chọn future.seed=TRUE có thể cấp stream an toàn cho tác vụ song song; vẫn cần ghi phiên bản và cấu hình backend.

## 26. Python: tạo stream con cho nhiều worker

NumPy SeedSequence được thiết kế để sinh các child sequence phù hợp cho nhiều luồng ngẫu nhiên độc lập.

~~~python
import numpy as np

MASTER_SEED = 20270115
N_WORKERS = 4

root = np.random.SeedSequence(MASTER_SEED)
child_sequences = root.spawn(N_WORKERS)

def simulate_worker(child_seed_sequence):
    rng = np.random.default_rng(child_seed_sequence)
    draws = rng.normal(size=10_000)
    return float(draws.mean())

worker_results = [
    simulate_worker(child_sequences[i])
    for i in range(N_WORKERS)
]

print(worker_results)
~~~

Ví dụ chạy tuần tự để minh họa mỗi worker có một child stream riêng. Khi chạy thật bằng process pool hoặc distributed engine, hãy truyền child SeedSequence/seed con rõ ràng cho từng task, ghi mapping task-to-stream và bảo đảm mỗi task chỉ dùng stream của nó.

Nếu task được phân phối theo thứ tự hoàn thành thay vì task ID cố định, không nên gán stream theo “worker nào rảnh trước”. Hãy gán stream theo **task identity** để kết quả không phụ thuộc lịch chạy.

## 27. SQL: lấy mẫu ngẫu nhiên có seed trong PostgreSQL

PostgreSQL có hàm setseed() để khởi tạo PRNG của session. Có thể dùng trong cùng một connection:

~~~sql
BEGIN;

SELECT setseed(0.314159);

SELECT booking_id
FROM completed_bookings_snapshot
ORDER BY random(), booking_id
LIMIT 500;

COMMIT;
~~~

Các điều kiện phải được giữ:
- Chạy setseed và query trong **cùng session/connection**.
- Dùng cùng snapshot, filter và schema.
- Ghi phiên bản PostgreSQL, query và thời điểm.
- Không dựa vào thứ tự vật lý của bảng.
- Kiểm tra kế hoạch chạy nếu hệ thống dùng parallel execution.

ORDER BY random() có thể tốn kém trên bảng lớn vì phải sinh và sắp xếp giá trị ngẫu nhiên cho nhiều dòng. Đây là ví dụ minh họa tính năng của PostgreSQL, không phải khuyến nghị mặc định cho sampling ở quy mô lớn.

SQL dialect khác có hàm và hành vi khác nhau. Không giả định setseed() của PostgreSQL tồn tại hoặc hoạt động giống trong BigQuery, Snowflake, SQL Server hay Spark SQL.

## 28. Cùng seed ở Python và R không tạo cùng sample

Ví dụ cùng seed integer:

- NumPy default_rng dùng PRNG mặc định của NumPy (hiện nay là PCG64 trong cấu hình mặc định).
- R mặc định thường dùng Mersenne-Twister với các quy tắc sample riêng theo phiên bản.
- Python random dùng Mersenne Twister nhưng cách ánh xạ trạng thái thành các thao tác sample khác R.

Vì vậy, không thể lấy seed 20270115 ở cả Python và R rồi giả định sample IDs sẽ giống nhau. **Seed chỉ có ý nghĩa cùng với thuật toán, implementation, version và thứ tự thao tác.**

Nếu cần cùng một danh sách booking giữa hai công cụ:
1. Tạo sample một lần ở bước chuẩn hóa được kiểm soát.
2. Lưu danh sách booking_id thành artifact có version và checksum.
3. Cho Python, R và SQL đọc cùng artifact.
4. Ghi source snapshot và rule sinh danh sách.
5. Không tái sinh độc lập ở mỗi ngôn ngữ rồi giả định kết quả trùng nhau.

Khi cần tạo assignment chung qua nhiều ngôn ngữ, hãy định nghĩa một thuật toán portable rõ ràng (ví dụ xếp hạng stable hash trên ID đã chuẩn hóa và salt được quản lý), ghi byte encoding, salt, tie-breaker và phiên bản; sau đó kiểm tra bằng test vector chung. Với thử nghiệm thật, cần bảo vệ allocation khỏi bị dự đoán hoặc can thiệp trước khi enrollment hoàn tất.


## 29. Ghi phiên bản môi trường cùng với seed

Một lần chạy chỉ tái lập được khi biết môi trường đã tạo ra nó. Manifest nên ghi:

| Thành phần | Ví dụ cần ghi |
| --- | --- |
| Ngôn ngữ | Python 3.x hoặc R x.y.z |
| PRNG | NumPy PCG64, Python random, R RNGkind |
| Seed | Master seed và seed con theo bước |
| Thư viện | NumPy, pandas, scikit-learn hoặc package R |
| Dependency lock | requirements lock, conda lock hoặc renv.lock |
| Code | Git commit/tag, dirty working tree hay không |
| Data | Snapshot ID, query/filter version, checksum |
| Runtime | OS, architecture, CPU/GPU, BLAS nếu liên quan |
| Parallelism | Số worker, backend, thread settings |
| Pipeline | Parameters, task order, run ID, start time |

NumPy Generator hiện dùng PCG64 làm bit generator mặc định trong cấu hình thông thường, nhưng không nên giả định chuỗi bit sẽ được bảo đảm giống qua mọi phiên bản tương lai. Ghi NumPy version và bit generator cụ thể. Tương tự, ghi R version và RNGkind.

Nếu một thư viện thay đổi thuật toán hoặc cách tiêu thụ random draws, cùng seed có thể không tạo cùng output. Lockfile và environment container giúp thu hẹp khác biệt, nhưng vẫn cần kiểm tra thực tế.

## 30. Python hash seed không phải NumPy random seed

Python có cơ chế hash randomization cho một số kiểu dữ liệu như string. Biến môi trường PYTHONHASHSEED điều khiển hành vi hash của process; nó không thay thế seed cho random hoặc NumPy.

Không dùng built-in hash() để tạo seed bền vững giữa các process. Cách dùng SHA-256 theo nhãn ở mục 15 tạo ánh xạ ổn định hơn. Nếu cấu trúc dữ liệu dựa vào thứ tự iteration của set hoặc các nguồn thứ tự không được bảo đảm, hãy sắp xếp rõ ràng thay vì dựa vào incidental ordering.

Với pipeline tái lập, cần phân biệt:
- Hash seed: ảnh hưởng hash randomization của Python.
- PRNG seed: khởi tạo chuỗi số giả ngẫu nhiên cho phân tích.
- Data hash/checksum: dấu vân tay của artifact/dataset.
- Git commit hash: định danh phiên bản mã.

Bốn loại hash/seed này có mục đích khác nhau.

## 31. GPU và parallel execution có thể làm kết quả khác dù seed giống nhau

Một số phép tính song song dùng thứ tự cộng/ghép kết quả khác nhau giữa lần chạy. Vì phép cộng số thực không luôn kết hợp chính xác:

\[
(a+b)+c \ne a+(b+c)
\]

do sai số floating-point, việc thay đổi thứ tự reduction có thể làm kết quả khác vài chữ số. GPU kernel, thread scheduling, atomic operations và thuật toán nondeterministic có thể tạo sai khác tương tự.

Khi cần exact reproducibility:
- Kiểm tra thư viện có chế độ deterministic hay không.
- Ghi phiên bản driver, CUDA/cuDNN, thiết bị và backend.
- Ghi số thread/worker và cấu hình BLAS/OpenMP.
- Tắt hoặc khóa các tối ưu nondeterministic nếu framework hỗ trợ và chi phí chấp nhận được.
- Dùng tolerance hợp lý khi so sánh floating-point thay vì đòi hỏi bằng nhau tuyệt đối.
- Lưu model artifact và prediction output khi cần audit đúng kết quả đã phát hành.

Đừng tuyên bố bitwise reproducibility chỉ vì đã truyền random_state vào model.

## 32. Seed trong randomized experiment: tái lập và bảo vệ allocation

Trong một thử nghiệm thực tế, seed có thể tham gia vào quá trình phân nhóm treatment/control. Cần cân bằng hai yêu cầu:

- **Auditability:** người được phép kiểm tra có thể xác minh assignment được sinh theo protocol đã định.
- **Allocation concealment:** người tuyển mẫu hoặc người vận hành không thể dự đoán nhóm sắp được gán để thay đổi cách tuyển hoặc xử lý đối tượng.

Do đó:
1. Pre-register thuật toán, đơn vị randomization, stratification/blocking và rule xử lý duplicate.
2. Tạo seed/assignment bằng một quy trình được kiểm soát.
3. Lưu seed hoặc trạng thái sinh assignment trong vùng có quyền truy cập phù hợp.
4. Lưu assignment snapshot và audit metadata.
5. Chỉ công bố seed khi việc tiết lộ không còn làm ảnh hưởng enrollment hoặc integrity.
6. Không cho phép analyst thay seed sau khi nhìn kết quả.

Seed cố định không thay thế randomization audit. Phải kiểm balance, sample ratio mismatch, assignment duplicates, contamination và việc treatment được triển khai đúng.

## 33. Seed shopping và p-hacking

Giả sử analyst thử 100 seed khác nhau cho cùng một phân tích, sau đó chỉ báo seed cho p-value nhỏ nhất. Kết quả này không còn phản ánh một phép phân tích đã được xác định trước; việc tìm kiếm seed đã tạo thêm cơ hội chọn kết quả thuận lợi.

Các dấu hiệu cần tránh:
- Chạy lại nhiều seed và chỉ lưu lần cho hiệu ứng lớn.
- Chọn seed sau khi xem CI/p-value.
- Dùng seed khác nhau cho các metric rồi chỉ báo metric đẹp.
- Giấu số lần thử hoặc số run đã thực hiện.
- Chọn seed cho model sao cho test performance cao nhất rồi báo như estimate không selection.

Cách làm phù hợp:
- Chọn seed trước khi xem outcome, ghi trong protocol.
- Nếu đánh giá sensitivity, định nghĩa trước số seed và summary (mean, SD, quantiles).
- Báo tất cả runs hoặc quy tắc tổng hợp đã đăng ký.
- Giữ test set cuối cùng ngoài quá trình chọn model/seed.
- Lưu run registry, kể cả các run lỗi hoặc không đạt.

**Seed cố định không làm phân tích tự động hết p-hacking.** Tính minh bạch về toàn bộ quy trình lựa chọn mới quan trọng.

## 34. Chọn seed theo mục đích: không có một quy tắc cho mọi workflow

| Tình huống | Chính sách seed phù hợp | Hồ sơ cần lưu |
| --- | --- | --- |
| Bài học/tutorial | Seed cố định, dễ ghi nhớ | Code và version |
| Data QA sample cần tái lập | Master seed cố định theo snapshot | Snapshot ID, filter, sort, sample IDs |
| Bootstrap/permutation báo cáo | Seed cố định theo analysis version; số lần lặp được định trước | PRNG, seed, B, statistic, code |
| Sensitivity across seeds | Danh sách seed con định trước | Toàn bộ run results và summary rule |
| Random search/model fitting | Seed cho splitter, search và model riêng | Search space, folds, seeds, model version |
| Randomized experiment | Seed do quy trình allocation kiểm soát | Protocol, assignment audit, access control |
| Security/token | CSPRNG và secret management | Không dùng seed phân tích |

Seed có thể được tạo một lần bằng nguồn phù hợp rồi lưu lại. Với một lần phân tích cần tái lập, giá trị seed nên cố định trong manifest. Với một thử nghiệm mới, không tái sử dụng assignment seed cũ nếu điều đó làm lộ hoặc tạo phụ thuộc giữa các đợt phân nhóm.

## 35. Reproducibility manifest: mẫu ghi nhận một lần chạy

~~~yaml
run_id: ANALYTICS-QA-2027-02-05-001
purpose: reproducible_booking_sample
created_at: "2027-02-05T09:00:00+07:00"
data:
  snapshot_id: completed_bookings_20270131_v1
  as_of: "2027-02-05T09:00:00+07:00"
  population_filter: completed_through_2027_01_31
  unique_key: booking_id
  row_count: 50000
  checksum: "replace_with_actual_sha256"
sampling:
  method: simple_random_without_replacement
  sample_size: 500
  master_seed: 20270115
  bit_generator: NumPy_PCG64
  stream_name: booking_sample
  sort_keys:
    - booking_id
code:
  repository: learning-platform-data
  commit: "replace_with_git_commit"
  entrypoint: analysis/sample_bookings.py
environment:
  python: "record_exact_version"
  numpy: "record_exact_version"
  pandas: "record_exact_version"
  operating_system: "record_os_and_architecture"
outputs:
  sample_ids: artifacts/sample_booking_ids.csv
  sample_ids_sha256: "replace_with_actual_sha256"
  report: artifacts/sample_quality_review.html
validation:
  expected_rows: 500
  unique_ids: true
  replay_verified: false
~~~

Manifest là **mẫu**, không phải kết quả chạy thật. Thay các placeholder bằng giá trị được thu tự động; không điền checksum giả. Lưu manifest cạnh output hoặc trong hệ thống artifact registry có version.

## 36. Ghi sample IDs và checksum để audit đúng tập đã chọn

Seed cho biết cách tái tạo sample, nhưng khi cần chứng minh chính xác booking nào đã được review, nên lưu danh sách ID đã chọn.

~~~python
import numpy as np
import pandas as pd
import hashlib
from pathlib import Path

ordered_df = (
    df.sort_values("booking_id", kind="mergesort")
      .reset_index(drop=True)
)
rng = np.random.default_rng(20270115)
positions = rng.choice(len(ordered_df), size=500, replace=False)
sample = ordered_df.iloc[positions].copy()
sample_ids = sorted(sample["booking_id"].astype(str).tolist())

payload = ("\n".join(sample_ids) + "\n").encode("utf-8")
sample_ids_sha256 = hashlib.sha256(payload).hexdigest()

Path("artifacts").mkdir(exist_ok=True)
pd.Series(sample_ids, name="booking_id").to_csv(
    "artifacts/sample_booking_ids.csv",
    index=False
)

print("rows:", len(sample_ids))
print("sha256:", sample_ids_sha256)
~~~

Checksum ở đây là dấu vân tay của **danh sách ID đã sắp xếp theo encoding đã định**, không phải bằng chứng rằng dữ liệu gốc không bị thay đổi. Muốn xác minh cả record, cần checksum hoặc snapshot reference của dataset, schema, query và version.

Nếu ID có Unicode hoặc khoảng trắng, cần thống nhất normalization và encoding trước khi hash. Một newline hoặc cách chuẩn hóa khác cũng tạo checksum khác.

## 37. Replay check: xác minh sample tái tạo trùng nhau

~~~python
import numpy as np

ordered_df = (
    df.sort_values("booking_id", kind="mergesort")
      .reset_index(drop=True)
)
rng = np.random.default_rng(20270115)
positions = rng.choice(len(ordered_df), size=500, replace=False)
replayed = ordered_df.iloc[positions].copy()
replayed_ids = sorted(replayed["booking_id"].astype(str).tolist())

assert replayed_ids == sample_ids
assert len(replayed_ids) == 500
assert len(set(replayed_ids)) == 500
~~~

Ví dụ replay này dùng cùng NumPy Generator path như mục 11 và mục 36. Mục 12 chỉ trình bày một lựa chọn thay thế bằng pandas; không thay phương pháp sampling rồi kỳ vọng ID giống nhau.

Nếu assertion thất bại, kiểm tra theo thứ tự:
1. Snapshot ID và checksum.
2. Filter/population row count.
3. Null/duplicate keys.
4. Stable sort/tie-breaker.
5. PRNG và seed.
6. Thư viện/version và sampling API.
7. Thứ tự các bước đã tiêu thụ RNG.
8. Khác biệt môi trường hoặc parallel execution.

Không đổi seed chỉ để assertion pass.


## 38. Seed cho mỗi lần chạy: cố định hay sinh mới?

Không có một chính sách duy nhất cho mọi mục tiêu.

### Khi cần tái chạy cùng một phân tích

Dùng seed đã được ghi trong manifest và giữ nguyên snapshot, code, môi trường, tham số. Đây là trường hợp phù hợp cho audit, debug, báo cáo đã phát hành và tái lập một sample đã chọn.

### Khi cần đánh giá độ nhạy

Định nghĩa trước một danh sách seed độc lập, ví dụ 10 hoặc 20 seed. Chạy toàn bộ danh sách, báo mean, standard deviation, quantiles và từng lần chạy. Không chọn seed cho kết quả thuận lợi.

### Khi cần một run mới với ngẫu nhiên mới

Có thể sinh seed một lần bằng nguồn entropy của hệ điều hành, ghi vào manifest của run và sau đó dùng chính seed đó để replay.

~~~python
import secrets
import numpy as np

run_seed = secrets.randbits(32)
rng = np.random.default_rng(run_seed)

run_manifest = {
    "run_seed": run_seed,
    "purpose": "new_monte_carlo_run",
    "bit_generator": type(rng.bit_generator).__name__,
}
print(run_manifest)
~~~

Nếu seed tham gia phân nhóm experiment đang hoạt động, giới hạn quyền truy cập seed/assignment theo protocol. Việc sinh mới không có nghĩa được phép thay seed giữa chừng sau khi đã quan sát kết quả.

## 39. Seed trong pipeline tự động: một config, một nguồn sự thật

Không rải các con số seed tùy ý trong nhiều notebook hoặc script. Đưa chúng vào cấu hình có version và tên rõ ràng:

~~~yaml
analysis_run:
  master_seed: 20270115
  data_snapshot: completed_bookings_20270131_v1

random_streams:
  strategy: numpy_seed_sequence_spawn
  spawn_order:
    - booking_sample
    - bootstrap_ci
    - permutation_test
    - model_split
    - model_fit
  child_stream_manifest: artifacts/random_streams.json

sampling:
  method: simple_random_without_replacement
  size: 500
  sort_keys:
    - booking_id

replay:
  expected_sample_ids_artifact: artifacts/sample_booking_ids.csv
  compare_ids: true
~~~

Trong dự án lớn, có thể thay các seed con cố định bằng SeedSequence hoặc hàm sinh seed theo label ở mục 14–15. Điều quan trọng là mapping giữa nhiệm vụ và stream được lưu, không bị đổi âm thầm khi thêm một bước mới.

Khi config đổi, tăng version và ghi lý do. Không ghi đè manifest của lần chạy cũ.

## 40. Tự động hóa replay check trong CI

Một job kiểm tra tái lập có thể:
1. Tạo môi trường từ lockfile.
2. Nạp snapshot fixture hoặc data snapshot đã version.
3. Chạy pipeline với seed đã ghi.
4. So số dòng, khóa unique, sample IDs và checksum.
5. So kết quả số học trong tolerance đã định.
6. Lưu log, manifest và artifacts của run.

Ví dụ kiểm tra đơn giản:

~~~python
def validate_sample(sample, expected_size):
    assert len(sample) == expected_size
    assert sample["booking_id"].notna().all()
    assert sample["booking_id"].is_unique

def validate_replay(first_ids, second_ids):
    assert first_ids == second_ids

validate_sample(sample, expected_size=500)
validate_replay(sample_ids, replayed_ids)
~~~

Không phải mọi pipeline cần output bitwise giống nhau. Với floating-point hoặc thuật toán parallel, có thể dùng tolerance:

~~~python
import numpy as np

np.testing.assert_allclose(
    actual_metrics,
    expected_metrics,
    rtol=1e-7,
    atol=1e-9
)
~~~

Tolerance phải được chọn theo đơn vị và tác động kinh doanh. Không nới tolerance chỉ để che một thay đổi có ý nghĩa.

## 41. Unit test cho seed và sample: kiểm điều gì?

Một bộ test nên kiểm:

- Cùng input, cùng version, cùng seed và cùng API tạo lại cùng sample IDs.
- Sample có đúng số dòng.
- ID không null và không trùng.
- Sample chỉ chứa ID thuộc population.
- Filter, cutoff và sort keys đúng.
- Manifest ghi đúng PRNG, seed, data snapshot và code version.
- Artifact có thể đọc lại và checksum khớp.
- Pipeline fail rõ ràng khi thiếu seed hoặc snapshot.
- Nếu dùng nhiều worker, mỗi task có stream được gán riêng.

Không nên viết test khẳng định “hai seed khác nhau luôn tạo hai sample khác nhau” cho mọi dữ liệu và mọi lần chạy; xác suất trùng sample có thể khác 0. Nên kiểm tính hợp lệ, không kiểm một giả định xác suất tuyệt đối.

## 42. Khi nào seed không đủ để tái lập?

| Nguyên nhân | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Snapshot thay đổi | Cùng seed, sample IDs khác | Version và checksum dữ liệu |
| Sort không ổn định | Tie rows đổi thứ tự | Stable sort và tie-breaker unique |
| Thư viện đổi thuật toán | Cùng seed nhưng output khác | Pin version, ghi PRNG/API |
| Global RNG bị tiêu thụ thêm | Thêm một bước random làm bước sau đổi | RNG object riêng/seed theo task |
| Parallel scheduling | Worker nhận task/stream khác | Stream theo task identity |
| GPU/kernel nondeterminism | Model metric lệch nhỏ | Deterministic mode hoặc tolerance |
| Missing/late data | Population row count đổi | Data maturity và snapshot |
| SQL execution plan | Row order/parallel path thay đổi | Explicit ordering, lưu sample IDs |
| Code/config thay đổi | Cùng seed nhưng tham số khác | Git commit và config version |
| Environment drift | Python/R/BLAS khác | Lockfile/container/manifest |

Một lần chạy không tái lập là **tín hiệu cần điều tra**, không phải lý do để chọn seed mới rồi bỏ qua sai khác.

## 43. Kiểm tra tính đại diện: seed cố định không làm sample đại diện

Simple random sampling có thể tạo ra một mẫu khác ở mỗi seed. Cố định seed chỉ giúp chọn lại đúng mẫu, không đảm bảo mẫu đó cân bằng theo mọi phân khúc.

Ví dụ mẫu 500 booking có thể tình cờ có ít booking từ một khu vực nhỏ. Nếu cần đảm bảo coverage, có thể thiết kế stratified sampling theo vùng/loại tài sản hoặc lấy mẫu theo cluster phù hợp. Khi đó phải ghi:
- Population và strata.
- Sample size mỗi strata.
- Cách phân bổ sample.
- Seed/stream cho từng tầng nếu có.
- Weight dùng khi ước lượng population metric.
- Nonresponse và thay thế mẫu.

Không đổi sang stratified sampling sau khi thấy sample ngẫu nhiên “không đẹp” mà không ghi lý do và version. Đây là thay đổi thiết kế, không chỉ là thay seed.

## 44. Không tái sử dụng seed để thay thế randomization protocol

Một random seed có thể giúp tái tạo assignment, nhưng experiment còn cần:
- Eligibility và thời điểm enrollment.
- Đơn vị randomization.
- Allocation ratio.
- Stratification/blocking.
- Cách xử lý duplicate, retry và cross-over.
- Concealment và quyền truy cập.
- Assignment log bất biến.
- Sample ratio mismatch checks.
- Interference và spillover review.

Nếu randomize theo partner, phải gán một partner vào một arm theo protocol. Không randomize từng booking nếu cùng partner có thể nhận nhiều treatment khác nhau và gây contamination.

Với một thử nghiệm nhiều đợt, không nên tái sử dụng cùng assignment seed nếu nó tạo phụ thuộc hoặc lặp lại cùng pattern. Mỗi wave cần protocol và seed/stream riêng, có audit trail.

## 45. Bảo vệ thông tin và quản trị seed

Seed phân tích không phải secret mặc định, nhưng có trường hợp phải kiểm soát:
- Seed có thể cho phép dự đoán allocation chưa công bố.
- Assignment list có thể tiết lộ đối tác thuộc treatment/control.
- Một manifest có thể chứa đường dẫn dữ liệu nội bộ hoặc thông tin hệ thống.
- Sample IDs có thể là dữ liệu nhạy cảm hoặc liên kết ngược tới cá nhân/đối tác.

Áp dụng least privilege:
- Lưu seed và assignment artifact ở vùng có quyền truy cập theo vai trò.
- Không đưa PII hoặc dữ liệu thanh toán vào manifest.
- Không commit token, password hoặc secret vào Git.
- Công bố seed sau khi việc tiết lộ không thể ảnh hưởng assignment, nếu policy cho phép.
- Ghi ai đã tạo, đọc, thay đổi và phê duyệt assignment.
- Áp dụng retention và deletion policy cho sample IDs.

Nếu mục tiêu là bảo mật, dùng secret manager và CSPRNG; không dựa vào việc giữ kín một seed PRNG phân tích như cơ chế bảo vệ.

## 46. Bảng lỗi thường gặp khi thiết lập seed

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Không đặt seed cho bước random | Mỗi lần chạy có thể khác | Seed/RNG explicit và ghi manifest |
| Chỉ đặt NumPy seed nhưng dùng Python random | Hai thư viện có RNG riêng | Tạo seed cho từng RNG |
| Dùng cùng seed nhưng không sort input | Cùng vị trí có thể là dòng khác | Stable ordering |
| Đặt lại seed trong vòng lặp | Mỗi lần lặp lặp lại cùng chuỗi | Tạo RNG một lần ngoài loop |
| Dùng built-in hash() làm seed lâu dài | Hash string có thể đổi giữa process | SHA-256 label hoặc seed mapping |
| Cùng seed cho mọi worker | Có thể trùng chuỗi random | Child streams/task-specific seeds |
| Dùng cùng seed Python và R kỳ vọng sample trùng | PRNG/API khác nhau | Chia sẻ sample ID artifact |
| Thay seed cho đến khi p-value đẹp | Seed shopping/p-hacking | Pre-register và lưu mọi run |
| Cố định seed nhưng đổi snapshot | Population đã khác | Snapshot ID và checksum |
| Chỉ lưu seed, không lưu version | Không biết PRNG/API nào | Lockfile, language/library version |
| Dùng random split cho dữ liệu thời gian | Leakage tương lai về quá khứ | Time-based split |
| Dùng seed như bảo mật | PRNG phân tích không phải CSPRNG | CSPRNG/secret manager |
| Cho rằng seed tăng độ chính xác | Seed không tăng information | Tăng sample/B theo thiết kế phù hợp |
| Không lưu sample IDs | Khó chứng minh dòng nào đã review | Lưu artifact có checksum |
| Bỏ qua nondeterministic GPU | Kết quả có thể lệch dù seed cố định | Deterministic backend/tolerance |
| Dùng một global RNG cho cả notebook | Thêm bước trước làm đổi các bước sau | RNG cục bộ/seed theo nhiệm vụ |


## 47. Worked example: từ yêu cầu QA đến sample có thể tái lập

Quay lại ca học tập ở mục 8. Yêu cầu không chỉ là “lấy ngẫu nhiên 500 booking”, mà là tạo một sample có thể kiểm tra lại sau khi báo cáo đã phát hành.

### Bước 1: xác định population

- Snapshot: completed_bookings_20270131_v1.
- Cutoff: đến hết 31/01/2027 theo timezone đã chốt.
- Filter: trạng thái hoàn tất theo định nghĩa metric version 1.
- Unique key: booking_id.
- Expected row count: 50.000.
- Data as-of: 05/02/2027 09:00.

### Bước 2: chốt phương pháp

- Simple random sampling without replacement.
- Sample size: 500.
- Master seed: 20270115.
- PRNG: NumPy Generator với bit generator PCG64 trong môi trường đã ghi.
- Sort: booking_id tăng dần trước khi tạo vị trí chọn.

### Bước 3: lưu output và manifest

Lưu danh sách 500 booking_id, checksum của danh sách, snapshot reference, code commit, version NumPy/pandas và run ID. Không lưu dữ liệu cá nhân không cần thiết trong manifest.

### Bước 4: replay

Một analyst khác tạo môi trường từ lockfile, đọc đúng snapshot, chạy đúng code và seed. Hệ thống so sánh 500 ID mới với artifact cũ. Nếu khác, run chưa đạt replay verification và phải mở điều tra.

### Bước 5: báo cáo

Báo cáo cần ghi:
- Sample được rút từ population nào và ngày nào.
- Cách chọn và seed.
- Sample ID artifact/version.
- Replay status.
- Hạn chế về đại diện và nonresponse.

Không được viết “mẫu ngẫu nhiên đại diện cho mọi booking” chỉ vì đã đặt seed. Đại diện còn phụ thuộc sampling frame, coverage, xác suất chọn và response.

## 48. Chẩn đoán khi cùng seed nhưng kết quả vẫn khác

Dùng thứ tự kiểm tra sau để tránh thay seed một cách tùy tiện:

| Thứ tự | Câu hỏi | Bằng chứng cần kiểm |
| --- | --- | --- |
| 1 | Có cùng snapshot không? | Snapshot ID, row count, checksum |
| 2 | Population filter có giống không? | Query, cutoff, timezone, status definition |
| 3 | Thứ tự input có ổn định không? | Sort keys, tie-breaker, null handling |
| 4 | Có đúng PRNG/API không? | Generator type, sample method, library |
| 5 | Seed có giống và gắn đúng stream không? | Master/child seed mapping |
| 6 | Có bước random nào chạy trước đó không? | Call order, global state, loop resets |
| 7 | Worker/task có nhận đúng stream không? | Task-to-stream registry |
| 8 | Environment có giống không? | Runtime, dependency lock, hardware/backend |
| 9 | So sánh output có đúng không? | IDs, checksum, numeric tolerance |
| 10 | Có chủ ý thay đổi thiết kế không? | Code diff, config version, decision log |

Nếu chỉ một phần kết quả khác:
- **Sample IDs khác:** ưu tiên kiểm snapshot, ordering, PRNG và sampling API.
- **Sample giống nhưng statistic khác:** kiểm transform, missingness, precision, metric definition.
- **Model metric khác nhưng split giống:** kiểm model RNG, dependency version, parallelism và GPU.
- **Kết quả Monte Carlo khác:** kiểm seed stream, số lần lặp B và thứ tự tiêu thụ RNG.

Ghi rõ nguyên nhân đã xác minh, phần chưa xác định và hành động tiếp theo. Không sửa manifest cũ để che khác biệt.

## 49. Bài tập thực hành: thiết lập và kiểm tra seed

Dùng ca booking 50.000 dòng, sample 500 dòng, snapshot 31/01/2027 và master seed 20270115 ở mục 8. Mọi dữ kiện là giả định cho bài học.

### A. Khái niệm và thiết kế

1. Giải thích seed và PRNG bằng lời của bạn. Vì sao cùng seed có thể tạo cùng chuỗi số?
2. Nêu bốn điều kiện ngoài seed cần giữ để tái tạo đúng sample IDs.
3. Phân biệt seed, RNG algorithm, RNG object và data checksum.
4. Tại sao seed không làm tăng tính đại diện hoặc sample size?
5. Nêu ba ví dụ phân tích dùng random behavior.
6. Vì sao cần xác định snapshot và cutoff trước khi lấy mẫu?
7. Nếu booking_id không unique, cần làm gì trước khi sort?
8. Giải thích vì sao cùng seed nhưng khác thứ tự dòng có thể cho sample IDs khác.

### B. Python và R

9. Viết NumPy code tạo Generator với seed 20270115.
10. Viết pandas code lấy 500 dòng không hoàn lại với random_state cố định.
11. Vì sao đặt np.random.seed() bên trong mỗi vòng bootstrap là lỗi?
12. Dùng SeedSequence để tạo ba child streams cho sample, bootstrap và permutation.
13. Vì sao không dùng Python built-in hash() để tạo seed lâu dài?
14. Viết R code dùng set.seed() và sample.int() lấy 500 dòng.
15. Những thông tin RNG nào cần ghi từ R ngoài giá trị seed?
16. Vì sao seed 20270115 trong NumPy và R không tạo cùng danh sách booking?
17. Viết cách chia train/test có seed; nêu một trường hợp random split gây leakage.
18. Khi nào cần GroupKFold hoặc time-based split thay vì stratified random split?

### C. Bootstrap, permutation và parallel

19. Seed và số lần bootstrap B giải quyết hai vấn đề gì khác nhau?
20. Vì sao permutation phải tuân theo đơn vị randomization của experiment?
21. Nêu cách cấp stream độc lập cho bốn worker trong NumPy.
22. Nêu cách đặt RNG stream cho cluster trong R.
23. Vì sao gán cùng seed cho tất cả worker có thể gây vấn đề?
24. PostgreSQL setseed() cần chạy trong điều kiện session nào để replay query?
25. Vì sao ORDER BY random() có thể không phù hợp với bảng rất lớn?

### D. Audit, governance và lỗi thường gặp

26. Liệt kê ít nhất tám trường trong reproducibility manifest.
27. Phân biệt PRNG seed, PYTHONHASHSEED và data checksum.
28. Nêu hai tình huống không nên công khai seed ngay.
29. Vì sao thử nhiều seed rồi chỉ báo lần có p-value nhỏ nhất là không phù hợp?
30. Khi cùng seed mà sample IDs khác, hãy nêu trình tự điều tra ít nhất sáu bước.

## 50. Đáp án và hướng giải cho 30 bài tập

1. Seed khởi tạo trạng thái PRNG; PRNG là thuật toán xác định tạo chuỗi số giả ngẫu nhiên. Cùng trạng thái ban đầu và cùng thuật toán/thao tác tạo lại cùng chuỗi trong cùng điều kiện.
2. Snapshot/data version, population filter/cutoff, stable ordering, PRNG/API/version, thứ tự thao tác và môi trường.
3. Seed là giá trị khởi tạo; algorithm là quy tắc sinh số; RNG object giữ trạng thái đang chạy; checksum là dấu vân tay của artifact.
4. Seed chỉ điều khiển chuỗi rút. Đại diện phụ thuộc sampling frame, thiết kế, coverage, response và trọng số; sample size không đổi khi chỉ đổi seed.
5. Lấy mẫu QA, train/test split, bootstrap, permutation, Monte Carlo, random search hoặc model initialization.
6. Vì population thay đổi sẽ làm thay đổi tập phần tử có thể chọn; cần biết chính xác frame và thời điểm của sample.
7. Tạo tie-breaker ổn định để sort toàn phần, ví dụ booking_id cộng một khóa duy nhất khác; hoặc sửa/định nghĩa khóa duy nhất trước.
8. PRNG chọn vị trí/index; vị trí đó ánh xạ sang booking khác nếu thứ tự input khác.
9. Ví dụ: rng = np.random.default_rng(20270115).
10. Ví dụ: df.sort_values("booking_id").sample(n=500, replace=False, random_state=20270115), với snapshot và khóa ổn định.
11. Mỗi vòng lặp khởi động lại cùng trạng thái, khiến các draws lặp lại thay vì tiêu thụ chuỗi tiếp theo.
12. root = np.random.SeedSequence(20270115); children = root.spawn(3); tạo ba Generator từ children theo mapping tên stream cố định.
13. Hash string có thể được randomize giữa process; dùng SHA-256 label hoặc seed mapping được ghi trong manifest.
14. Ví dụ: set.seed(20270115); idx <- sample.int(nrow(df), 500, replace=FALSE); sample_data <- df[idx,].
15. R.version.string và RNGkind(); nếu tái lập dự án cũ, ghi sample.kind và quy tắc/version RNG liên quan.
16. Vì PRNG, thuật toán sampling, implementation và version khác nhau; cùng số nguyên không có nghĩa cùng chuỗi hay cùng sample.
17. Dùng train_test_split với random_state; nếu cùng khách có nhiều booking, random row split có thể để cùng khách xuất hiện cả train/test.
18. Khi cần tách entity để tổng quát hóa sang khách/đối tác mới, hoặc dự báo tương lai và phải tránh dùng dữ liệu tương lai trong train.
19. Seed giúp tái tạo draws; B quyết định độ nhiễu Monte Carlo của xấp xỉ. Tăng B không sửa bias của dữ liệu.
20. Hoán vị sai đơn vị làm null distribution không phù hợp thiết kế; cluster/partner randomization cần hoán vị ở cấp cluster hoặc giữ cấu trúc stratification.
21. Tạo root SeedSequence từ master seed, gọi spawn(4), gán mỗi child cho task ID cố định và ghi mapping.
22. Dùng parallel::clusterSetRNGStream với iseed, cơ chế này sử dụng L'Ecuyer-CMRG để cấp streams cho cluster workers.
23. Có thể tạo chuỗi trùng nhau hoặc phụ thuộc; mỗi worker cần stream độc lập được quản lý.
24. setseed() và query phải chạy cùng session/connection PostgreSQL; cùng snapshot, query và môi trường.
25. Cần sinh random value và sắp xếp trên nhiều dòng, có thể tốn CPU/memory và không scale tốt.
26. Run ID, timestamp, data snapshot/as-of, row count/checksum, code commit, language/library versions, PRNG/seed, parameters, environment, parallelism, output artifact.
27. PRNG seed khởi tạo random stream; PYTHONHASHSEED điều khiển hash randomization của process; data checksum xác minh nội dung artifact.
28. Khi seed có thể dự đoán assignment đang diễn ra; khi manifest/sample IDs chứa thông tin nhạy cảm hoặc có thể tiết lộ treatment group.
29. Đó là seed shopping, tạo selection bias và làm p-value không còn ý nghĩa như phép phân tích đã định trước.
30. Kiểm snapshot/checksum, filter/cutoff, row count, stable sort/tie-breaker, PRNG/API/version, seed stream mapping, call order/global state, environment/parallelism và output comparison.


## 51. Checklist trước khi công bố kết quả có random behavior

~~~text
A. POPULATION VÀ DATA
[ ] Snapshot ID, as-of, timezone và cutoff được ghi.
[ ] Filter, eligibility, exclusion và denominator được version.
[ ] Unique key được kiểm; null/duplicate được xử lý.
[ ] Input được sort theo khóa ổn định và tie-breaker.
[ ] Row count, schema và checksum có thể kiểm lại.

B. RANDOMNESS
[ ] Seed được đặt explicit cho từng thành phần cần random.
[ ] PRNG/bit generator và API sampling được ghi.
[ ] RNG object cục bộ được ưu tiên khi phù hợp.
[ ] Không reset seed bên trong loop nếu muốn draws khác nhau.
[ ] Seed con có mapping tên task/worker rõ ràng.
[ ] Không dùng cùng stream cho các worker độc lập.
[ ] Không chọn seed sau khi nhìn p-value hoặc metric.
[ ] Số lần Monte Carlo/bootstrap và quy tắc tổng hợp đã ghi.

C. MODEL / INFERENCE
[ ] Split phù hợp với thời gian, entity và mục tiêu tổng quát hóa.
[ ] Leakage theo khách, đối tác, booking và thời gian được kiểm.
[ ] CV folds, stratification, group và shuffle được ghi.
[ ] Permutation scheme đúng đơn vị randomization.
[ ] Bootstrap resample đúng đơn vị độc lập/cluster.
[ ] Random initialization của model/search được ghi.
[ ] Kết quả sensitivity qua nhiều seed được báo đầy đủ.

D. ENVIRONMENT / AUTOMATION
[ ] Language, PRNG, library versions và lockfile được lưu.
[ ] Git commit/config version được lưu.
[ ] OS, architecture, CPU/GPU và parallel settings được ghi nếu liên quan.
[ ] Seed không bị nhầm với PYTHONHASHSEED hoặc data checksum.
[ ] CI replay chạy trong môi trường sạch hoặc container đã khóa.
[ ] Test kiểm sample size, unique IDs, membership và checksum.
[ ] Numeric tolerance được định nghĩa theo ý nghĩa nghiệp vụ.

E. ARTIFACT / GOVERNANCE
[ ] Manifest lưu cạnh output hoặc artifact registry.
[ ] Sample IDs/model artifact cần thiết được version.
[ ] Seed/assignment nhạy cảm có access control phù hợp.
[ ] Không đưa PII, payment token hoặc secret vào manifest.
[ ] Không dùng PRNG phân tích cho security/token generation.
[ ] Sai khác giữa replay và original được điều tra và ghi nhận.
[ ] Báo cáo nói rõ mức reproducibility đạt được.
~~~

### Tự kiểm trước khi kết luận “đã tái lập”

- Cùng sample IDs hay chỉ cùng sample size?
- Cùng dữ liệu hay chỉ cùng tên bảng?
- Cùng PRNG/API/version hay chỉ cùng số seed?
- Cùng thuật toán và call order hay có bước random mới được thêm?
- Cùng kết quả chính xác hay chỉ nằm trong tolerance đã quy định?

Nếu chỉ cùng seed mà chưa kiểm các yếu tố còn lại, hãy ghi **“đã cố định seed”**, chưa ghi **“đã tái lập hoàn toàn”**.

## 52. Kết luận: seed là điểm bắt đầu của một quy trình có thể kiểm tra

Seed giúp tái tạo chuỗi giả ngẫu nhiên khi thuật toán, dữ liệu và trình tự thao tác giữ nguyên. Nó đặc biệt hữu ích khi lấy mẫu booking, chia train/test, bootstrap, permutation, Monte Carlo và huấn luyện mô hình có thành phần ngẫu nhiên.

Trong ca học tập, nhóm lấy 500 booking từ snapshot 50.000 booking bằng simple random sampling without replacement với master seed 20270115. Để analyst khác tạo lại đúng sample, cần giữ **snapshot, filter, khóa duy nhất, thứ tự sort, PRNG, seed, sampling API, phiên bản thư viện và artifact danh sách booking_id**. Nếu dùng Python và R, cùng số seed không bảo đảm cùng sample; chia sẻ danh sách ID đã tạo và checksum là cách rõ ràng hơn.

Với pipeline nhiều bước hoặc chạy song song, dùng RNG object cục bộ, seed con có tên hoặc stream được quản lý theo task. Ghi manifest, khóa môi trường, tự động replay check và điều tra mọi sai khác. Đừng đặt lại seed trong vòng lặp, đừng chọn seed theo kết quả, và đừng nhầm seed phân tích với cơ chế bảo mật.

**Thông điệp cuối:** *Thiết lập seed giúp tái tạo yếu tố ngẫu nhiên; tái lập phân tích đòi hỏi dữ liệu có version, thứ tự xác định, môi trường được ghi, code và tham số được lưu, cùng một quy trình kiểm chứng. Seed là một dòng trong manifest, không phải toàn bộ bằng chứng rằng kết quả đã được tái lập.*

