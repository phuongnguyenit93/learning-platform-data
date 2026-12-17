# Quản lý cấu hình, seed và đầu ra của thực nghiệm

## Mục tiêu học tập

Trong chương **Công cụ thực hành** của module **AI_MACHINE_LEARNING**, một thực nghiệm học máy cần trả lời được hai câu hỏi: **kết quả đến từ những lựa chọn nào?** và **người khác có thể kiểm chứng kết quả đó bằng cách nào?**

Sau bài học, bạn có thể:

1. Tách **cấu hình thực nghiệm** khỏi mã nguồn, ghi lại đầy đủ các lựa chọn ảnh hưởng đến kết quả.
2. Quản lý **seed** cho tạo dữ liệu, chia tập, mô hình và quá trình tìm kiếm siêu tham số; hiểu giới hạn của tính tái lập.
3. Thiết kế thư mục **đầu ra riêng cho từng lần chạy** với cấu hình đã chốt, chỉ số đánh giá, mô hình và thông tin nguồn gốc.
4. Xây dựng một thực nghiệm phân loại bằng Python và scikit-learn có thể chạy lại, đọc kết quả và so sánh có căn cứ.
5. Nhận diện những lỗi thường gặp: thay đổi cấu hình âm thầm, rò rỉ tập kiểm thử, ghi đè artifact, thiếu phiên bản dữ liệu và nhầm seed với bảo đảm tuyệt đối.

Bài này phục vụ chuỗi công việc biến bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy: **chuẩn bị dữ liệu → xây dựng đặc trưng → huấn luyện → so sánh mô hình cổ điển → phân tích sai số → đánh giá khả năng khái quát hóa**. Quản lý thực nghiệm tạo ra dấu vết để đối chiếu các bước đó; nó không thay thế việc chọn thước đo và thiết kế đánh giá đúng.

## 1. Thực nghiệm ML gồm những gì?

Giả sử một nhóm muốn phân loại yêu cầu hỗ trợ thành hai nhóm: **có nguy cơ quá hạn** và **không có nguy cơ quá hạn**. Họ thử hồi quy logistic, cây quyết định và random forest. Nếu chỉ ghi lại một dòng «F1 = 0,81», kết quả chưa đủ kiểm chứng.

Một bản ghi thực nghiệm hữu ích cần nêu:

| Thành phần | Cần ghi lại | Vì sao quan trọng? |
| --- | --- | --- |
| **Bài toán** | Đơn vị dự đoán, nhãn, thời điểm dự đoán, mục tiêu đánh giá | Tránh so những mô hình thực chất giải bài toán khác nhau. |
| **Dữ liệu** | Nguồn, phiên bản, thời điểm trích xuất, checksum/hash nếu khả thi | Dữ liệu cập nhật có thể đổi toàn bộ kết quả. |
| **Chia tập** | Quy tắc train/validation/test, tỷ lệ, nhóm/thời gian, seed | Tránh nhầm chênh lệch do chia mẫu với cải thiện mô hình. |
| **Đặc trưng và tiền xử lý** | Cột dùng, bước xử lý thiếu, mã hóa, chuẩn hóa, chọn đặc trưng | Bước này là một phần của mô hình và có thể gây rò rỉ. |
| **Thuật toán** | Loại mô hình, siêu tham số, seed cho từng thành phần ngẫu nhiên | Cần tái dựng cấu hình đã huấn luyện. |
| **Môi trường** | Phiên bản Python, thư viện, hệ điều hành và khi cần phần cứng | Phiên bản và cách tính toán có thể làm kết quả khác. |
| **Mã nguồn** | Commit Git, trạng thái thay đổi chưa commit hoặc hash mã | Hai lần chạy cùng config nhưng khác code chưa chắc tương đương. |
| **Kết quả** | Chỉ số, số mẫu, confusion matrix hoặc phân tích sai số theo nhóm | Con số trung bình có thể che giấu lỗi quan trọng. |
| **Artifact** | File mô hình, biểu đồ, báo cáo, log và đường dẫn tương ứng | Cần đối chiếu số liệu với sản phẩm được tạo ra. |
| **Trạng thái** | Thành công, lỗi hoặc bị ngắt; thời gian chạy và ghi chú | Không nên xem đầu ra dở dang là thực nghiệm hoàn tất. |

Một **run** là **một lần thực thi cụ thể** với cấu hình, dữ liệu, mã nguồn và môi trường xác định. **Experiment** có thể gồm nhiều run cùng thử một giả thuyết, chẳng hạn so sánh $C=0{,}1$, $1$ và $10$ cho hồi quy logistic. Từ ngữ có thể khác giữa các công cụ, nhưng cần thống nhất định nghĩa trong nhóm.

## 2. Quản lý cấu hình: một nguồn sự thật cho mỗi lần chạy

### 2.1. Cấu hình là gì?

**Cấu hình** là tập giá trị điều khiển thực nghiệm mà người chạy có thể thay đổi mà không cần sửa thuật toán. Ví dụ:

- Nguồn hoặc phiên bản dữ liệu, cột đầu vào, cách xác định nhãn.
- Tỷ lệ chia train/validation/test và phương pháp chia.
- Loại mô hình, siêu tham số, seed.
- Phương pháp chuẩn hóa và đánh giá.
- Đường dẫn đầu ra, chế độ chạy và những tùy chọn vận hành.

Tránh đặt các lựa chọn đó rải rác trong mã:

```python
# Khó kiểm tra: các lựa chọn bị hard-code ở nhiều nơi.
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)
model = LogisticRegression(C=1.0, max_iter=500)
```

Một file cấu hình giúp người khác xác định **đã chọn gì**, tạo run mới khi muốn thay đổi và lưu lại bản sao chính xác của các lựa chọn.

### 2.2. Ví dụ cấu hình JSON

Với một bài minh họa có **dữ liệu tổng hợp**, có thể lưu ở `config/experiment.json`:

```json
{
  "experiment_name": "logistic-baseline",
  "seed": 42,
  "dataset": {
    "n_samples": 1000,
    "n_features": 10,
    "n_informative": 5,
    "n_redundant": 2,
    "flip_y": 0.03
  },
  "split": {
    "test_size": 0.20,
    "validation_fraction_of_trainval": 0.25
  },
  "model": {
    "name": "logistic_regression",
    "C": 1.0,
    "max_iter": 500
  }
}
```

Cấu hình trên **chỉ dành cho ví dụ**: 1.000 mẫu được tạo tổng hợp; chưa có dữ liệu hỗ trợ khách hàng thật. Sau khi chia 20% cho test, phần còn lại là 800 mẫu; lấy tiếp 25% của 800 làm validation thì, trước các sai số làm tròn ở dữ liệu khác, số mẫu lần lượt là **600 train, 200 validation, 200 test**.

Đừng nhầm `validation_fraction_of_trainval = 0.25` với «25% của toàn bộ tập ban đầu». Tên khóa cần thể hiện đúng mẫu số.

**Vì sao chọn JSON?** Python có sẵn thư viện `json`, nên ví dụ thực hành sau không cần thư viện đọc cấu hình khác. YAML cũng phổ biến và dễ viết chú thích, nhưng cần thư viện phân tích phù hợp (ví dụ PyYAML với `safe_load`), kiểm tra kiểu dữ liệu và tránh các cách diễn giải ngầm về kiểu boolean/số. TOML là lựa chọn khác. Dù dùng định dạng nào, nhóm cần thống nhất một quy tắc đọc và kiểm tra cấu hình.

### 2.3. Đặt tên, kiểu và giá trị mặc định rõ ràng

Một hệ thống cấu hình đáng tin cần có **schema** hoặc lớp kiểm tra đầu vào. Ít nhất cần xác minh:

- `seed` là số nguyên trong miền mà các thư viện liên quan chấp nhận.
- `test_size` và `validation_fraction_of_trainval` nằm trong khoảng $(0,1)$.
- `C > 0` đối với hồi quy logistic có tham số chính quy hóa $C$.
- `max_iter` là số nguyên dương.
- `n_informative + n_redundant \le n_features` với dữ liệu tổng hợp.
- Không có khóa không nhận diện bị bỏ qua âm thầm; tên thuật toán thuộc danh sách hỗ trợ.

Các giá trị mặc định có thể giúp thao tác nhanh, nhưng khi lưu kết quả phải lưu **cấu hình thực tế đã giải quyết đầy đủ** (*resolved configuration*), tức đã áp dụng mọi giá trị mặc định và ghi đè hợp lệ. Nếu người dùng truyền `--seed 123` qua dòng lệnh mà file gốc vẫn ghi `42`, bản lưu của run phải thể hiện **123**.

Một quy tắc thứ tự ưu tiên có thể là: **mặc định trong chương trình → file cấu hình → tham số dòng lệnh**. Trường môi trường chỉ nên tham gia khi đã định nghĩa rõ ý nghĩa và mức ưu tiên; không nên ngầm thay số seed hoặc siêu tham số theo máy.

### 2.4. Cấu hình, bí mật và dữ liệu không nên trộn lẫn

File cấu hình có thể được lưu trong Git nếu chứa những tham số thông thường. **Không đưa mật khẩu, token API, khóa truy cập hoặc thông tin cá nhân vào file config hay manifest của run.**

Nếu thực nghiệm cần truy cập nguồn dữ liệu bên ngoài, mã nguồn có thể nhận thông tin xác thực qua cơ chế quản lý bí mật phù hợp. Chỉ lưu **tham chiếu không nhạy cảm** đến nguồn, phiên bản và checksum dữ liệu. Đường dẫn tuyệt đối có chứa tên người dùng, tên máy hoặc địa chỉ lưu trữ nội bộ cũng nên cân nhắc trước khi xuất báo cáo chia sẻ.

## 3. Seed giúp tái lập phần ngẫu nhiên như thế nào?

### 3.1. PRNG và tính tái lập

Nhiều thư viện dùng **bộ sinh số giả ngẫu nhiên** (*pseudo-random number generator*, PRNG). Với **cùng thuật toán PRNG, cùng trạng thái khởi tạo và cùng chuỗi lời gọi**, chuỗi số tạo ra thường lặp lại.

Seed không có nghĩa là dữ liệu «thật sự ngẫu nhiên» hay mô hình sẽ tốt hơn. Seed chỉ giúp kiểm soát **một nguồn biến thiên** khi thực nghiệm có thao tác ngẫu nhiên, ví dụ:

- Trộn hàng dữ liệu.
- Chia tập train/validation/test.
- Khởi tạo hệ số hoặc cấu trúc trong một số mô hình.
- Lấy mẫu bootstrap của random forest.
- Chọn tập con hay thứ tự thử trong tìm kiếm siêu tham số.
- Sinh dữ liệu thử nghiệm tổng hợp.

Minh họa với NumPy hiện đại:

```python
import numpy as np

a = np.random.default_rng(42).integers(0, 100, size=5)
b = np.random.default_rng(42).integers(0, 100, size=5)

assert np.array_equal(a, b)
print(a)
```

Hai generator được khởi tạo cùng seed, rồi được gọi cùng cách nên sinh cùng dãy **trong cùng điều kiện triển khai**. Đối với mã mới dùng NumPy, cách `default_rng(seed)` tạo generator độc lập thường dễ quản lý hơn việc phụ thuộc hoàn toàn vào trạng thái ngẫu nhiên toàn cục.

### 3.2. Seed cho các phần khác nhau

Không phải mọi thư viện đều sử dụng chung một bộ sinh số. Các seed quan trọng phải được truyền tường minh:

```python
base_seed = 42

seed_data = base_seed
seed_test_split = base_seed + 1
seed_validation_split = base_seed + 2
seed_model = base_seed + 3
```

Trong scikit-learn, nhiều API nhận `random_state`, ví dụ `train_test_split`, random forest hoặc một số solver của hồi quy logistic. **Không phải thuật toán nào cũng có tham số random_state**: k-NN dự báo theo tập huấn luyện và phép đo đã cho, không tự khởi tạo trọng số ngẫu nhiên như mạng nơ-ron.

Với những pipeline phức tạp hoặc nhiều tiến trình, có thể tạo **các dòng seed con độc lập** thông qua `numpy.random.SeedSequence` và ghi lại cách cấp seed. Không nên dựa vào `hash()` của Python để tạo seed ổn định giữa các tiến trình: kết quả băm của một số kiểu đối tượng có thể thay đổi theo quá trình khởi tạo.

### 3.3. Khi cần seed toàn cục

Một số thành phần cũ sử dụng trạng thái ngẫu nhiên toàn cục:

```python
import random
import numpy as np

seed = 42
random.seed(seed)
np.random.seed(seed)  # Phục vụ API NumPy cũ dùng trạng thái toàn cục
```

Cách làm này có thể cần thiết với thư viện hoặc mã phụ thuộc vào API cũ, nhưng không thay thế việc truyền generator hoặc `random_state` một cách tường minh nếu API hỗ trợ. Trạng thái toàn cục có thể bị thay đổi bởi những lời gọi ngẫu nhiên ở nơi khác; chỉ thêm một bước trộn dữ liệu trước đó cũng có thể làm kết quả tiếp theo đổi.

### 3.4. Seed không bảo đảm tái lập tuyệt đối

Đặt mọi seed vẫn **không bảo đảm hai lần chạy trên hai máy tạo file mô hình giống từng byte**. Các nguồn khác biệt thường gặp:

| Nguồn biến thiên | Ví dụ | Cách kiểm soát/ghi nhận |
| --- | --- | --- |
| **Phiên bản phần mềm** | Thuật toán thay đổi qua bản scikit-learn/NumPy | Ghim phiên bản trong lockfile hoặc môi trường quản lý; ghi phiên bản thực tế. |
| **Dữ liệu** | File đầu vào thay đổi nhưng tên giữ nguyên | Lưu phiên bản, thời gian và SHA-256/checksum phù hợp. |
| **Mã nguồn** | Thay bước chuẩn hóa hoặc cách tính nhãn | Ghi commit/hash và tình trạng thay đổi chưa commit. |
| **Phép tính song song** | Thứ tự tổng hợp số thực khác giữa các luồng/thiết bị | Ghi cấu hình luồng, phần cứng; dùng chế độ xác định nếu thư viện hỗ trợ. |
| **GPU và thư viện tính toán** | Một số phép toán không xác định hoặc khác phiên bản | Kiểm tra tài liệu của framework, cấu hình deterministic khi phù hợp. |
| **Số thực** | Cùng biểu thức nhưng thứ tự cộng khác có thể khác vài chữ số | Đặt dung sai so sánh hợp lý; phân biệt kiểm tra gần đúng và bằng từng byte. |
| **Nguồn bên ngoài** | API, cơ sở dữ liệu, dữ liệu thời gian thực thay đổi | Chụp phiên bản dữ liệu hoặc ghi truy vấn và mốc thời gian. |
| **Mã sử dụng giờ hiện tại** | Lấy khoảng thời gian «30 ngày gần nhất» khi chạy | Ghi lại thời điểm cắt dữ liệu, không phụ thuộc ngầm vào đồng hồ khi lặp lại. |

Có ba mức kiểm chứng khác nhau:

1. **Tái chạy được:** người khác có đủ lệnh, config, dữ liệu và môi trường để chạy lại quy trình.
2. **Kết quả số tương đương:** chỉ số/model nằm trong dung sai đã định nghĩa trên điều kiện thích hợp.
3. **Giống từng byte:** file hoặc mảng đầu ra trùng hoàn toàn; yêu cầu kiểm soát chặt hơn và không phải mục tiêu bắt buộc của mọi thí nghiệm ML.

Ngoài việc lặp lại cùng seed, nên **đánh giá độ ổn định qua nhiều seed** khi biến thiên do chia mẫu/huấn luyện ảnh hưởng đáng kể đến kết luận. Ví dụ: chọn một tập seed đã công bố trước, giữ nguyên quy trình chia và báo cáo trung bình, độ lệch chuẩn, giá trị thấp/cao hoặc khoảng tin cậy phù hợp. Đừng chỉ chọn seed cho kết quả đẹp nhất rồi tuyên bố đó là hiệu năng đại diện.

## 4. Tổ chức đầu ra và đặt tên run

Một run cần có thư mục riêng để tránh ghi đè. Ví dụ cấu trúc đầu ra:

```text
project/
├── config/
│   └── experiment.json
├── run_experiment.py
└── runs/
    └── 20261215T112000123456Z-a1b2c3d4e5/
        ├── config.resolved.json
        ├── manifest.json
        ├── metrics.json
        ├── model.joblib
        └── COMPLETE
```

**Thư mục trên là ví dụ về đầu ra của chương trình học**, không phải thư mục mà bài Markdown này tự tạo trong repository.

| Đầu ra | Vai trò |
| --- | --- |
| `config.resolved.json` | Cấu hình thực tế được dùng sau khi áp dụng mặc định/ghi đè. |
| `manifest.json` | Thời gian UTC, seed, số mẫu, hash dữ liệu/mã, phiên bản môi trường, liên kết artifact. |
| `metrics.json` | Chỉ số validation/test, confusion matrix, quy tắc đánh giá đã sử dụng. |
| `model.joblib` | Mô hình đã huấn luyện, bao gồm các bước tiền xử lý trong pipeline. |
| `COMPLETE` | Dấu hiệu được ghi **cuối cùng** sau khi các đầu ra bắt buộc đã tạo thành công. |

Tên run gồm **thời điểm UTC có độ phân giải nhỏ** và một phần hash cấu hình, giúp dễ quan sát và giảm nguy cơ trùng. Vì nhiều run có thể dùng cùng config, chỉ dùng hash config làm tên sẽ gây xung đột. Vì các máy khác nhau có thể cùng thời điểm và cùng hash, chương trình vẫn cần **từ chối ghi đè** khi thư mục đã tồn tại; hệ thống nhiều worker có thể dùng UUID hoặc ID cấp từ dịch vụ lưu trữ.

Không nên dùng tên chung như `latest.json` để lưu kết quả chính của mọi lần chạy. Nếu cần alias `latest` cho giao diện, nó chỉ nên là **tham chiếu** đến một run bất biến, không phải nơi chứa bản duy nhất của dữ liệu.

### 4.1. Manifest và dấu vết nguồn gốc

Một manifest tiêu biểu:

```json
{
  "run_id": "20261215T112000123456Z-a1b2c3d4e5",
  "created_at_utc": "2026-12-15T11:20:00.123456+00:00",
  "config_sha256": "<sha256-of-canonical-config>",
  "data_sha256": "<sha256-of-the-dataset-snapshot>",
  "source_code_sha256": "<sha256-of-run_experiment.py>",
  "seeds": {
    "data": 42,
    "test_split": 43,
    "validation_split": 44,
    "model": 45
  },
  "versions": {
    "python": "<actual-version>",
    "numpy": "<actual-version>",
    "scikit_learn": "<actual-version>"
  },
  "model_file": "model.joblib",
  "status": "completed"
}
```

Những chuỗi trong dấu `<...>` ở ví dụ trên là **giá trị minh họa dạng chỗ trống**, không phải checksum thật. Khi tạo run, chương trình phải tính các giá trị thực tế. Với dữ liệu thật, nên ghi thêm phiên bản nhãn, phiên bản tập đặc trưng, công thức lựa chọn bản ghi, chính sách loại trừ và mốc thời gian.

### 4.2. Ghi file an toàn và xử lý run bị lỗi

Khi chạy song song, ghi cùng một tệp đầu ra có thể gây kết quả xen lẫn hoặc mất thông tin. Cách làm cơ bản:

1. Tạo **thư mục mới** và từ chối nếu đã tồn tại.
2. Lưu cấu hình đã giải quyết và metadata của run.
3. Ghi mô hình, metric, log và hash artifact; với file JSON có thể ghi vào file tạm rồi **đổi tên/replace nguyên tử trên cùng hệ thống file**.
4. Chỉ ghi marker `COMPLETE` sau khi các thành phần bắt buộc hoàn tất.
5. Nếu lỗi giữa chừng, **giữ run dở dang có trạng thái rõ ràng**, không đưa vào báo cáo kết quả hoàn thành.

Một dấu marker không chứng minh kết quả khoa học đúng; nó chỉ cho biết quy trình ghi kỹ thuật đã hoàn tất theo điều kiện do chương trình định nghĩa. Với hệ thống chịu lỗi cao, còn cần quản lý transaction, retry, lock/ID duy nhất, checksum và chính sách đồng bộ kho từ xa.

## 5. Ví dụ Python: một run có cấu hình, seed và artifact

Phần này minh họa **một thực nghiệm phân loại độc lập**, dùng dữ liệu tổng hợp của scikit-learn. Ví dụ có thể thử mà không cần dữ liệu riêng hoặc kết nối mạng. Nó **không thay thế** đánh giá trên dữ liệu thực tế.

### 5.1. Chuẩn bị tối thiểu

Cần một môi trường Python có **NumPy**, **scikit-learn** và **joblib**, cùng file cấu hình JSON trong mục 2. Với một dự án thực, hãy ghim phiên bản các thư viện này và lưu cách tái tạo môi trường thay vì luôn cài phiên bản mới nhất. Thực thi từ thư mục có `run_experiment.py`:

```bash
python run_experiment.py config/experiment.json
```

Đoạn mã dưới đây có các bước:

- Đọc và kiểm tra cấu hình.
- Sinh dữ liệu tổng hợp bằng seed ghi trong config.
- Tách riêng test trước, rồi tách validation từ phần train/validation.
- Fit `StandardScaler` bên trong `Pipeline` chỉ trên dữ liệu huấn luyện.
- Đánh giá validation, sau đó fit lại trên toàn bộ train+validation với cấu hình **đã chốt** rồi đánh giá test **một lần**.
- Tạo thư mục run mới và lưu config, metric, manifest, mô hình, marker hoàn tất.

### 5.2. Mã thực nghiệm

Lưu chương trình ở `run_experiment.py`:

```python
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


PROJECT_DIR = Path(__file__).resolve().parent
RUNS_DIR = PROJECT_DIR / "runs"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    return sha256_bytes(path.read_bytes())


def write_json(path, value):
    # File tam va file dich nam tren cung filesystem.
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True,
            indent=2, allow_nan=False
        ) + "\n",
        encoding="utf-8",
    )
    temp.replace(path)


def check_config(cfg):
    if set(cfg) != {"experiment_name", "seed", "dataset", "split", "model"}:
        raise ValueError("Unexpected or missing top-level config keys")

    seed = cfg["seed"]
    if type(seed) is not int or not (0 <= seed <= 2**31 - 5):
        raise ValueError("seed must be an integer in a supported range")

    ds = cfg["dataset"]
    if not (
        type(ds["n_samples"]) is int and ds["n_samples"] >= 100
        and type(ds["n_features"]) is int and ds["n_features"] >= 2
        and type(ds["n_informative"]) is int and ds["n_informative"] >= 2
        and type(ds["n_redundant"]) is int and ds["n_redundant"] >= 0
        and ds["n_informative"] + ds["n_redundant"] <= ds["n_features"]
        and 0 <= ds["flip_y"] < 1
    ):
        raise ValueError("Invalid synthetic-dataset parameters")

    split = cfg["split"]
    if not (
        0 < split["test_size"] < 1
        and 0 < split["validation_fraction_of_trainval"] < 1
    ):
        raise ValueError("Invalid split fractions")

    model = cfg["model"]
    if model["name"] != "logistic_regression":
        raise ValueError("This example only supports logistic_regression")
    if not (
        model["C"] > 0
        and type(model["max_iter"]) is int
        and model["max_iter"] > 0
    ):
        raise ValueError("Invalid model hyperparameters")


def dataset_hash(X, y):
    h = hashlib.sha256()
    for array in (X, y):
        array = np.ascontiguousarray(array)
        h.update(str(array.shape).encode("ascii"))
        h.update(str(array.dtype).encode("ascii"))
        h.update(array.tobytes())
    return h.hexdigest()


def evaluate(y_true, predicted):
    return {
        "accuracy": float(accuracy_score(y_true, predicted)),
        "f1_positive": float(
            f1_score(y_true, predicted, pos_label=1, zero_division=0)
        ),
        "confusion_matrix_labels_0_1": confusion_matrix(
            y_true, predicted, labels=[0, 1]
        ).tolist(),
        "n_samples": int(len(y_true)),
    }


def create_model(cfg, seed):
    return make_pipeline(
        StandardScaler(),
        LogisticRegression(
            C=cfg["model"]["C"],
            max_iter=cfg["model"]["max_iter"],
            solver="liblinear",
            random_state=seed,
        ),
    )


def main():
    if len(sys.argv) != 2:
        raise SystemExit(
            "Usage: python run_experiment.py config/experiment.json"
        )

    config_path = Path(sys.argv[1]).resolve()
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    check_config(cfg)

    # Canonical JSON: key order does not change config hash.
    config_bytes = json.dumps(
        cfg, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    config_sha256 = sha256_bytes(config_bytes)

    seed = cfg["seed"]
    seeds = {
        "data": seed,
        "test_split": seed + 1,
        "validation_split": seed + 2,
        "model": seed + 3,
    }

    ds = cfg["dataset"]
    X, y = make_classification(
        n_samples=ds["n_samples"],
        n_features=ds["n_features"],
        n_informative=ds["n_informative"],
        n_redundant=ds["n_redundant"],
        flip_y=ds["flip_y"],
        random_state=seeds["data"],
    )
    data_sha256 = dataset_hash(X, y)

    # Test duoc tach truoc va khong duoc dung de chon mo hinh.
    X_trainval, X_test, y_trainval, y_test = train_test_split(
        X, y,
        test_size=cfg["split"]["test_size"],
        stratify=y,
        random_state=seeds["test_split"],
    )
    X_train, X_valid, y_train, y_valid = train_test_split(
        X_trainval, y_trainval,
        test_size=cfg["split"]["validation_fraction_of_trainval"],
        stratify=y_trainval,
        random_state=seeds["validation_split"],
    )

    # Buoc tien xu ly chi fit tren training split.
    validation_model = create_model(cfg, seeds["model"])
    validation_model.fit(X_train, y_train)
    validation_metrics = evaluate(
        y_valid, validation_model.predict(X_valid)
    )

    # Chi sau khi da chot cau hinh: fit tren train + validation.
    # Test duoc dung mot lan de bao cao chat luong cuoi.
    final_model = create_model(cfg, seeds["model"])
    final_model.fit(X_trainval, y_trainval)
    test_metrics = evaluate(y_test, final_model.predict(X_test))

    now = datetime.now(timezone.utc)
    run_id = (
        now.strftime("%Y%m%dT%H%M%S%fZ")
        + "-" + config_sha256[:10]
    )
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(exist_ok=False)  # Trung ten: bao loi, khong ghi de.

    write_json(run_dir / "config.resolved.json", cfg)
    write_json(
        run_dir / "metrics.json",
        {
            "validation_before_refit": validation_metrics,
            "test_after_refit": test_metrics,
            "primary_metric": "f1_positive",
            "positive_label": 1,
        },
    )

    model_path = run_dir / "model.joblib"
    joblib.dump(final_model, model_path)
    manifest = {
        "run_id": run_id,
        "created_at_utc": now.isoformat(),
        "experiment_name": cfg["experiment_name"],
        "config_sha256": config_sha256,
        "data_sha256": data_sha256,
        "source_code_sha256": sha256_file(Path(__file__)),
        "model_sha256": sha256_file(model_path),
        "seeds": seeds,
        "split_counts": {
            "train": int(len(y_train)),
            "validation": int(len(y_valid)),
            "trainval_refit": int(len(y_trainval)),
            "test": int(len(y_test)),
        },
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__,
        },
        "platform": platform.platform(),
        "model_file": model_path.name,
        "status": "completed",
    }
    write_json(run_dir / "manifest.json", manifest)

    # Ghi cuoi cung: run bi ngat khong co marker COMPLETE.
    (run_dir / "COMPLETE").write_text("ok\n", encoding="utf-8")
    print("Completed run:", run_dir)
    print("Validation F1:", validation_metrics["f1_positive"])
    print("Test F1:", test_metrics["f1_positive"])


if __name__ == "__main__":
    main()
```

**Những điều chương trình này chủ động làm rõ:**

- **Hai giai đoạn fit:** điểm validation được tính trên mô hình fit bằng train; điểm test được tính trên mô hình **fit lại bằng train+validation** sau khi cấu hình đã chốt. Vì dữ liệu huấn luyện khác nhau, hai điểm số không phải đo trên đúng cùng một đối tượng mô hình.
- **Bước chuẩn hóa nằm trong pipeline:** thống kê chuẩn hóa được học lại đúng phần dữ liệu của mỗi giai đoạn fit. Không lấy trung bình/độ lệch chuẩn từ toàn bộ $X$.
- **Hash dữ liệu** trong ví dụ tính trên mảng đặc trưng và nhãn đã sinh; với dữ liệu thực, cần hash hoặc phiên bản hóa cả bản chụp dữ liệu gốc cùng quy tắc xây dựng đặc trưng và nhãn.
- **Source-code hash** của ví dụ chỉ bao phủ một file Python; dự án nhiều file cần ghi commit hoặc hash của toàn bộ mã và dependency liên quan.
- **Kiểm tra cấu hình** tập trung vào các điều kiện chính và định dạng JSON ví dụ. Ứng dụng sản xuất cần schema đầy đủ, kiểm tra kiểu cả mọi trường lồng nhau, xử lý lỗi rõ ràng và bảo vệ tài nguyên khi cấu hình bất thường.
- **Kết quả thực tế** phụ thuộc thư viện/môi trường; chương trình không cố định sẵn F1. Chạy lại trong cùng điều kiện để so, không sao chép một số điểm được đo từ máy khác.
- **Một lần chạy cuối** là minh họa quy trình. Khi khảo sát nhiều cấu hình, hãy chọn bằng validation/CV rồi chỉ sử dụng test cuối cùng cho cấu hình đã chốt. Việc lặp đi lặp lại trên cùng test và chọn kết quả đẹp nhất sẽ gây lạc quan sai lệch.

### 5.3. Cách đọc kết quả

Giả sử đầu ra đã có thư mục `runs/<run_id>/`. Một người đánh giá cần đọc theo trình tự:

1. Kiểm tra có marker `COMPLETE` và đủ file bắt buộc.
2. Đọc `config.resolved.json` để biết cấu hình thực thi.
3. Đọc `manifest.json`: kiểm tra seed, phiên bản thư viện, hash dữ liệu, hash mã và số mẫu.
4. Đọc `metrics.json`: xác định nhãn dương là 1, F1 tính trên tập nào, confusion matrix và số lượng quan sát.
5. So hai run chỉ khi **bài toán, dữ liệu, nhãn, phép chia và cách tính metric tương thích**, hoặc mô tả rõ khác biệt được cố ý thử nghiệm.
6. Nếu cần dùng mô hình, xác thực nguồn artifact, sự tương thích môi trường và chính sách an toàn trước khi tải.

File `model.joblib` là dạng tuần tự hóa dựa trên cơ chế pickle. **Chỉ tải mô hình từ nguồn tin cậy**: tải file không đáng tin có thể thực thi mã tùy ý. Ngoài ra, không thể mặc định dùng được mô hình đã lưu với một phiên bản scikit-learn khác; cần kiểm tra tương thích.

### 5.4. Những gì cần bổ sung khi dùng dữ liệu thật

Ví dụ trên bỏ qua nhiều vấn đề đặc thù dữ liệu thực, nên cần mở rộng trước khi dùng cho bài toán tổ chức:

- **Nguồn dữ liệu:** đường dẫn/ID snapshot có kiểm soát, schema, hash, thời điểm trích xuất, múi giờ, quyền sử dụng.
- **Nhãn:** thời điểm dự báo, thời điểm nhãn có thể xác nhận, xử lý sự kiện chưa đủ thời gian quan sát.
- **Chia dữ liệu:** với dữ liệu theo thời gian hoặc nhóm, cần chiến lược chia theo thời gian/nhóm; chia ngẫu nhiên có phân tầng không luôn phù hợp.
- **Tiền xử lý:** xử lý giá trị thiếu, mã danh mục, cột văn bản, đặc trưng chỉ có sau thời điểm dự báo, chống rò rỉ.
- **Đánh giá:** precision/recall, chi phí sai, độ hiệu chỉnh xác suất, phân tích theo nhóm và tính ổn định qua nhiều seed.
- **Vận hành:** logging, xử lý exception, kiểm soát dung lượng artifact, quyền truy cập, lưu trữ lâu dài và cơ chế triển khai/rollback.

Điều quan trọng là **khai báo rõ giới hạn**: một ví dụ tổng hợp có thể chứng minh cách quản lý run, không chứng minh mô hình giải tốt bài toán thực tế.

## 6. Quản lý vòng đời: từ giả thuyết đến so sánh run

Có thể áp dụng quy trình sau cho k-NN, hồi quy logistic, cây quyết định, random forest hay thuật toán ML cổ điển khác.

```mermaid
flowchart TD
    A["Đặt giả thuyết, mục tiêu và metric"] --> B["Chốt snapshot dữ liệu và cách chia"]
    B --> C["Xác thực config và ghi seed"]
    C --> D["Tạo run ID, thư mục đầu ra riêng"]
    D --> E["Fit tiền xử lý + mô hình trên train"]
    E --> F["Đánh giá validation / CV"]
    F --> G{"Cần thử cấu hình khác?"}
    G -- "Có" --> C
    G -- "Không" --> H["Chốt cấu hình trước test"]
    H --> I["Fit lại phù hợp, đánh giá test cuối"]
    I --> J["Ghi metric, model, manifest và COMPLETE"]
    J --> K["Phân tích sai số, so baseline, báo cáo"]
```

### 6.1. Một biến thay đổi có chủ đích

Nếu muốn biết tăng `C` ảnh hưởng ra sao với hồi quy logistic, hãy giữ cố định dataset, cách chia, tiền xử lý và seed (trừ khi **độ ổn định qua seed** cũng là đối tượng nghiên cứu). Ví dụ:

| Run | Mô hình | `C` | Seed chia | Dữ liệu | Mục đích |
| --- | --- | ---: | ---: | --- | --- |
| R1 | Logistic regression | 0,1 | 43/44 | Snapshot A | Baseline regularization mạnh hơn |
| R2 | Logistic regression | 1,0 | 43/44 | Snapshot A | So ảnh hưởng của `C` |
| R3 | Logistic regression | 10,0 | 43/44 | Snapshot A | So ảnh hưởng của `C` |

Đây là **thiết kế so sánh**, không phải bảng kết quả: chưa có số liệu đánh giá nên không suy ra run nào tốt hơn. Với scikit-learn logistic regression, `C` là **nghịch đảo cường độ chính quy hóa**: `C` nhỏ tương ứng chính quy hóa mạnh hơn, khi các yếu tố khác cố định.

Nếu đổi cùng lúc thuật toán, cách chia, chuẩn hóa và tập dữ liệu, chênh lệch metric không còn cho biết rõ nguyên nhân. Đối với nghiên cứu nhiều yếu tố, có thể thiết kế thí nghiệm đa yếu tố có hệ thống và ghi lại tất cả cấu hình.

### 6.2. Khi cần đánh giá nhiều seed

Một run với seed 42 là một quan sát có điều kiện. Khi thuật toán hoặc phép chia có tính ngẫu nhiên, so sánh bằng nhiều seed đã chọn trước:

- Dùng cùng danh sách seed cho từng ứng viên khi điều đó hợp lý.
- Giữ độc lập **test cuối** so với quá trình chọn cấu hình; nếu chia lại test ở mỗi seed, cần mô tả giao thức và mục tiêu ước lượng thật rõ.
- Báo cáo số seed, trung bình và độ phân tán; đừng chỉ công bố lần chạy tốt nhất.
- Nếu có sự khác nhau lớn giữa các seed, phân tích vì sao: tập dữ liệu nhỏ, lớp hiếm, mô hình nhạy khởi tạo, cách lấy mẫu hay đường tối ưu.

Một thay đổi điểm số vài phần nghìn không đủ chứng minh mô hình mới tốt hơn nếu độ biến động giữa các lần chạy còn lớn. Ý nghĩa thống kê và chi phí sai cần được xem trong bối cảnh dữ liệu.

### 6.3. Sắp xếp, lưu trữ và đối soát

Với ít run, có thể dùng thư mục bất biến cùng JSON/CSV để lập bảng. Với nhiều run, hệ thống experiment tracking chuyên dụng như **MLflow** có thể hỗ trợ ghi tham số, metric, artifact và truy vấn. Dù dùng công cụ nào, bản ghi vẫn phải phản ánh đúng phiên bản dữ liệu, cấu hình đã giải quyết, môi trường, cách đánh giá và quyền truy cập.

Chính sách lưu trữ nên trả lời:

- Run nào là baseline, run nào được chọn làm ứng viên triển khai?
- Có cần giữ model binary của mọi run hay chỉ của những run quan trọng?
- Sau bao lâu được xóa log hoặc artifact không cần thiết?
- Ai được quyền đọc dữ liệu, mô hình và thống kê có thể chứa thông tin nhạy cảm?
- Một báo cáo, mô hình triển khai hoặc quyết định nghiệp vụ đang tham chiếu tới **run ID** nào?

Cần phân biệt **lưu dấu vết thực nghiệm** với **đưa mô hình vào sản xuất**: một run hoàn tất không mặc nhiên đủ điều kiện triển khai.

## 7. Kiểm tra tính tái lập một cách có căn cứ

Để xác nhận quy trình có thể được kiểm chứng, hãy thử ít nhất hai lần chạy với **cùng input, code và môi trường** và đối chiếu:

| Kiểm tra | Kết quả kỳ vọng | Lưu ý |
| --- | --- | --- |
| Cấu hình đã giải quyết | Nội dung tham số chính giống nhau | Run ID/timestamp khác là bình thường. |
| Hash dữ liệu | Giống nhau nếu snapshot và cách biểu diễn không đổi | Nếu khác, điều tra trước khi so model. |
| Seed | Giống nhau theo từng bước | Seed chỉ kiểm soát phần ngẫu nhiên được gắn với nó. |
| Số mẫu train/validation/test | Giống nhau | Cần kiểm tra cả danh tính đối tượng nếu chia theo nhóm/thời gian. |
| Metric | Giống hoặc rất gần trong dung sai định nghĩa trước | Không mặc định bằng từng byte giữa các môi trường khác nhau. |
| File model | Có thể giống hoặc khác về checksum tùy framework và cách tuần tự hóa | Không dùng hash file làm thước đo duy nhất của chất lượng mô hình. |
| Manifest | Khác run ID/thời gian; thông tin đầu vào phải đối chiếu được | Có thể lưu thêm Git commit, lockfile và cấu hình phần cứng. |

Nếu chạy lại ra số khác, đừng chỉ đặt lại seed một lần nữa. Hãy **đối chiếu lần lượt** dữ liệu, thứ tự hàng, ranh giới chia tập, pipeline, phiên bản, thuật toán ngẫu nhiên, số luồng, độ chính xác số thực và nguồn bên ngoài.

### Cân bằng giữa tái lập và khả năng khái quát hóa

- **Tái lập** kiểm tra rằng một quy trình có thể được thực hiện/kiểm chứng nhất quán.
- **Khả năng khái quát hóa** kiểm tra mô hình hoạt động ra sao với dữ liệu mới từ bối cảnh áp dụng.

Một mô hình có thể **tái lập hoàn hảo việc dự đoán sai** nếu quá khớp, nhãn sai hoặc dữ liệu không đại diện. Do đó phải kết hợp quản lý run với kiểm tra dữ liệu, baseline, đánh giá độc lập và phân tích sai số.

## 8. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| «Cùng seed» nhưng metric khác | Dữ liệu/phiên bản khác, trạng thái ngẫu nhiên phát sinh ở bước khác, chạy song song | Ghi hash dữ liệu, seed từng bước, phiên bản và cấu hình luồng; kiểm tra pipeline. |
| Không biết run nào tạo file mô hình | Mô hình nằm trong thư mục chung, thiếu manifest | Mỗi run một thư mục, lưu model hash, run ID và config. |
| Run mới ghi đè metric cũ | Ghi vào `result.json` cố định | Tạo run ID mới, từ chối ghi đè, chỉ tạo alias tham chiếu nếu cần. |
| Tăng điểm validation sau nhiều lần thử nhưng test giảm | Quá khớp validation hoặc chọn config dựa trên test | Giữ test độc lập, chốt cấu hình trước khi kiểm tra cuối. |
| Kết quả khác sau khi cập nhật dependencies | Không khóa phiên bản và thiếu metadata môi trường | Dùng lockfile/môi trường được ghi lại, so phiên bản thực tế. |
| Pipeline chạy lại được nhưng kết quả không dùng được | Bài toán, nhãn hoặc cách chia không phù hợp thực tế | Kiểm tra thời điểm dự báo, dữ liệu đại diện và thước đo nghiệp vụ. |
| File run có metric nhưng thiếu model | Run bị ngắt hoặc lưu lỗi | Phân biệt run incomplete; marker `COMPLETE` chỉ ghi sau khi đủ artifact. |
| «Sao chép file model» rồi nạp gặp lỗi | Khác phiên bản, thiếu bước chuẩn hóa, artifact không tin cậy | Lưu cả pipeline, khóa môi trường và chỉ tải từ nguồn tin cậy. |
| Đội ngũ không tái tạo được run cũ | Dữ liệu bị thay thế, code thay đổi chưa commit, config bị sửa | Chụp snapshot/ghi hash, lưu commit và config resolved theo run. |
| Báo cáo chỉ ghi «accuracy 95%» | Thiếu dataset, lớp mục tiêu và số lượng mẫu | Ghi rõ metric, tập đánh giá, confusion matrix, tỷ lệ lớp và giới hạn. |

## 9. Bài tập tự kiểm tra

### Bài tập 1: Xác định cấu hình đã dùng

Một chương trình có mặc định `seed=7`, file JSON đặt `seed=42` và người chạy truyền tham số dòng lệnh `--seed 99`. Quy tắc ưu tiên được công bố là **mặc định → file → dòng lệnh**.

**Câu hỏi:** Seed thực tế bằng bao nhiêu? File `config.resolved.json` phải lưu gì?

**Tự đối chiếu:** Seed thực tế là **99**. Bản config resolved phải phản ánh **99**, đồng thời ghi nguồn ghi đè nếu hệ thống có chức năng truy vết nguồn tham số. Nếu chỉ chép nguyên file JSON với `42` vào thư mục run thì không tái dựng chính xác được thực nghiệm.

### Bài tập 2: Tính số mẫu

Dữ liệu gồm **1.000 hàng**. Test dùng 20% toàn bộ; validation lấy 25% phần còn lại.

**Câu hỏi:** Train, validation, test có bao nhiêu hàng?

**Tự đối chiếu:** Test có $1000\times0{,}20=200$ hàng. Phần còn lại $800$; validation có $800\times0{,}25=200$; train có $800-200=600$ hàng. Đây là phép tính cho trường hợp tỷ lệ chia cho ra số nguyên và không có điều kiện chia theo nhóm làm thay đổi cỡ mẫu.

### Bài tập 3: Nhận diện rò rỉ

Nhóm thử nhiều giá trị `C` bằng kết quả trực tiếp trên tập test; cuối cùng báo cáo điểm test cao nhất.

**Câu hỏi:** Đã sai ở đâu dù seed và config đều được lưu đầy đủ?

**Tự đối chiếu:** **Test bị dùng để lựa chọn cấu hình**, nên không còn độc lập. Seed và manifest không sửa được lỗi thiết kế đánh giá. Cần chọn `C` trên validation/cross-validation phù hợp rồi đánh giá test của cấu hình chốt; nếu test đã bị «xem» quá nhiều lần, cần dữ liệu kiểm thử độc lập mới để đánh giá cuối.

### Bài tập 4: Thiết kế manifest tối thiểu

Hai người chạy cùng config nhưng tại hai thời điểm khác nhau và có kết quả khác.

**Câu hỏi:** Cần thêm những trường nào để khoanh vùng nguyên nhân?

**Tự đối chiếu:** Ít nhất là hash/phiên bản dữ liệu, cách chia và seed, hash hoặc commit mã nguồn, phiên bản Python/NumPy/scikit-learn, pipeline tiền xử lý, môi trường/phần cứng có liên quan, số mẫu và metric theo tập đánh giá. Sau đó kiểm tra các trường khác nhau thay vì mặc định thuật toán có lỗi.

### Bài tập 5: Kiểm soát lỗi khi lưu

Một run đã ghi `metrics.json` và `model.joblib` nhưng chương trình bị ngắt trước khi ghi `manifest.json`.

**Câu hỏi:** Có nên đưa run đó vào bảng báo cáo «hoàn tất»?

**Tự đối chiếu:** Không. Nếu quy trình yêu cầu đủ config, metrics, model, manifest và marker `COMPLETE` thì run còn **incomplete**. Có thể giữ lại để điều tra nguyên nhân rồi chạy lại với run ID mới; không tự ghi marker hoàn tất khi chưa xác minh tính nhất quán.

### Bài tập 6: Tính tái lập và chất lượng

Một mô hình luôn cho F1 bằng 0,50 trên cùng tập test khi chạy lại với seed 42.

**Câu hỏi:** Có thể kết luận mô hình tốt và đủ khái quát không?

**Tự đối chiếu:** Chưa. Kết quả có dấu hiệu tái lập, nhưng cần so baseline, phân tích precision/recall, tính đại diện của test, thay đổi theo thời gian, nhóm quan trọng và độ ổn định qua seed hoặc phép chia khi thích hợp. «Cùng kết quả» không đồng nghĩa «kết quả hữu ích».

## 10. Checklist trước khi công bố kết quả

- [ ] Mô tả bài toán, nhãn, tập đánh giá và thước đo chính trước khi xem kết quả cuối.
- [ ] Ghi nguồn và phiên bản dữ liệu; lưu phương pháp xây dựng đặc trưng và cách chia tập.
- [ ] Có cấu hình đầy đủ, hợp lệ và **resolved**; biết rõ giá trị mặc định và thứ tự ghi đè.
- [ ] Ghi seed cho các thành phần ngẫu nhiên và phiên bản môi trường; thử độ ổn định khi cần.
- [ ] Đưa các bước fit tiền xử lý vào pipeline để tránh sử dụng thông tin validation/test.
- [ ] Chọn mô hình trên validation/CV phù hợp; giữ test độc lập cho đánh giá cuối.
- [ ] Lưu run ID riêng, metrics, mô hình, manifest, hash và trạng thái hoàn tất.
- [ ] So với baseline và báo cáo cả giới hạn dữ liệu, sai số, biến thiên giữa các lần chạy.
- [ ] Kiểm soát quyền truy cập artifact, không ghi bí mật hoặc dữ liệu nhạy cảm vào log công khai.
- [ ] Có hướng dẫn tái chạy và biết cách đối chiếu các run khi kết quả khác.

## Ghi nhớ

**Cấu hình** trả lời «đã chạy với lựa chọn nào»; **seed** giúp kiểm soát những nguồn ngẫu nhiên xác định; **đầu ra và manifest** trả lời «đã tạo kết quả gì, từ dữ liệu và môi trường nào». Cả ba tạo nền tảng cho một thực nghiệm có thể kiểm chứng, nhưng **chưa tự bảo đảm mô hình đúng hoặc khái quát tốt**.

Khi so sánh thuật toán học máy cổ điển, hãy khóa những điều kiện cần giữ nguyên, thay đổi tham số có chủ đích, lưu mỗi lần chạy riêng, chọn mô hình bằng validation và kiểm tra cuối trên test độc lập. Khi phát hiện kết quả khác nhau, chính dấu vết cấu hình, seed, dữ liệu, mã và artifact giúp tìm nguyên nhân thay vì phải phỏng đoán.

