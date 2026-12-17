# Kiểm soát split dữ liệu, tiền xử lý và thông tin mô hình được phép sử dụng

> **Chương:** Thiết kế thực nghiệm  
> **Mô-đun:** AI_DEEP_LEARNING

Một mô hình học sâu có thể đạt điểm rất cao trên tập kiểm thử nhưng hoạt động kém khi triển khai nếu dữ liệu bị chia sai, bước tiền xử lý đã nhìn thấy thông tin của tập kiểm thử, hoặc mô hình vô tình sử dụng một đặc trưng chỉ xuất hiện sau thời điểm cần dự đoán. Những vấn đề này thường được gọi chung là **data leakage (rò rỉ dữ liệu/thông tin)**. Chúng làm kết quả thực nghiệm lạc quan hơn thực tế và khiến việc so sánh kiến trúc, cách học biểu diễn hoặc phương pháp tối ưu mất ý nghĩa.

Trong mô-đun **AI_DEEP_LEARNING**, ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Vì vậy, trước khi chọn CNN, Transformer, RNN hay GNN, cần xác định rõ **một mẫu là gì, mẫu nào thuộc mỗi split, phép biến đổi nào được học từ dữ liệu nào, và thông tin nào thực sự có sẵn tại thời điểm suy luận**.

Bài học xây dựng một quy trình kiểm soát có thể áp dụng cho nhiều miền dữ liệu. Các ví dụ mã dùng Python và scikit-learn/PyTorch để minh họa; khi triển khai cần điều chỉnh theo đơn vị độc lập và giao thức sử dụng của bài toán.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn đơn vị chia dữ liệu phù hợp: mẫu, thực thể, nhóm, phiên thu thập hoặc thời gian.
2. Phân biệt train, validation và test; giải thích thông tin nào được phép dùng trong từng giai đoạn.
3. Nhận diện rò rỉ từ trùng lặp, nhóm liên quan, tương lai, nhãn, tiền xử lý, feature selection và model selection.
4. Thiết kế pipeline sao cho các thống kê và biến đổi được **fit trên train** rồi áp dụng lên validation/test.
5. Phân biệt giao thức **inductive** và **transductive**, đặc biệt trong học trên đồ thị và dữ liệu chưa gán nhãn.
6. Kiểm soát việc sử dụng mô hình pretrained, tokenizer, dữ liệu ngoài và metadata.
7. Xây dựng checklist audit và thực nghiệm so sánh có thể tái lập.

## 1. Xác định bài toán trước khi chia dữ liệu

Không có một cách chia train/validation/test phù hợp cho mọi bài toán. Quy tắc chia phải mô phỏng **cách hệ thống sẽ được sử dụng sau này**.

Trước khi chia, hãy trả lời:

- **Đơn vị dự đoán:** một ảnh, một đoạn âm thanh, một tài liệu, một cửa sổ thời gian, một nút hay cả đồ thị?
- **Đơn vị độc lập:** các mẫu có cùng người, thiết bị, sản phẩm, video, phiên ghi âm hoặc nguồn gốc không?
- **Thời điểm dự đoán:** hệ thống dự đoán trước, trong hay sau khi sự kiện xảy ra?
- **Thông tin có sẵn:** những trường dữ liệu nào thực sự tồn tại tại thời điểm đó?
- **Phạm vi tổng quát hóa:** dự đoán mẫu mới từ cùng thực thể, thực thể chưa từng thấy, thời gian tương lai, thiết bị mới hay địa điểm mới?
- **Cách thu thập:** dữ liệu được lấy ngẫu nhiên, theo lô, theo phiên hay theo dòng thời gian?

Ví dụ, 20 ảnh chụp cùng một sản phẩm từ nhiều góc không nhất thiết là 20 quan sát độc lập. Nếu mục tiêu là dự đoán lỗi trên **sản phẩm chưa từng xuất hiện**, tất cả ảnh của cùng sản phẩm phải nằm trong một split. Nếu chia ngẫu nhiên từng ảnh, mô hình có thể nhận diện nền, vết xước đặc trưng hoặc điều kiện chụp của chính sản phẩm đó và đạt điểm cao giả tạo.

### 1.1. Chọn đơn vị chia theo miền dữ liệu

| Miền | Các mẫu có thể phụ thuộc nhau | Đơn vị chia nên cân nhắc |
| --- | --- | --- |
| Ảnh/video | Nhiều crop hoặc frame từ cùng ảnh gốc, video, sản phẩm, bệnh nhân, camera | Ảnh gốc, video, sản phẩm, bệnh nhân, camera hoặc địa điểm tùy mục tiêu |
| Âm thanh | Nhiều đoạn cắt từ cùng bản ghi, cùng người nói hoặc phiên thu | Người nói, phiên thu, thiết bị, môi trường hoặc bản ghi gốc |
| Văn bản | Bản sao, phiên bản gần trùng, các đoạn cùng tài liệu hoặc hội thoại | Tài liệu gốc, người dùng, hội thoại, nguồn hoặc khoảng thời gian |
| Chuỗi thời gian | Các cửa sổ chồng lấn, nhiều cảm biến cùng máy, chuỗi của cùng đối tượng | Thực thể/cảm biến và mốc thời gian; có thể cần cả hai |
| Đồ thị | Nút liên kết, cạnh chung, nhiều subgraph trích từ cùng đồ thị | Graph, node, edge hoặc vùng đồ thị theo giao thức inductive/transductive |

Không nhất thiết mọi bài toán phải tách theo nhóm. Nếu hệ thống thực tế dự đoán mẫu mới độc lập từ cùng phân phối và các mẫu thật sự độc lập, random split có thể phù hợp. Điểm quan trọng là **lý do chọn split phải khớp câu hỏi nghiên cứu**.

## 2. Vai trò và ranh giới của train, validation, test

Ba tập có nhiệm vụ khác nhau:

| Tập | Được phép dùng để làm gì? | Không được dùng để làm gì? |
| --- | --- | --- |
| **Train** | Học trọng số; fit scaler, imputer, vocabulary tự học, feature selector; ước lượng thống kê tiền xử lý; chọn augmentation train | Không được đưa thông tin tương lai hoặc nhãn không hợp lệ vào feature |
| **Validation** | Chọn kiến trúc, siêu tham số, epoch/checkpoint, threshold, calibration và quyết định thiết kế | Không dùng nhãn validation như nhãn train trong giao thức inductive chuẩn; không fit preprocessing toàn cục rồi giả vờ chỉ học từ train |
| **Test** | Đánh giá cuối theo giao thức đã chốt, báo cáo metric và độ bất định | Không dùng để chọn mô hình, chỉnh threshold, chọn epoch, chọn feature hay sửa pipeline lặp đi lặp lại |

Quy tắc thực hành: **mọi quyết định có thể thay đổi mô hình hoặc quy trình dựa trên hiệu năng phải được thực hiện trước khi mở kết quả test cuối**. Nếu đã nhìn test và điều chỉnh thiết kế dựa trên kết quả đó, test không còn là một phép đánh giá độc lập; cần một test mới hoặc mô tả trung thực việc test đã tham gia quá trình phát triển.

### 2.1. Tách ngẫu nhiên, phân tầng, theo nhóm và theo thời gian

- **Random split:** chia mẫu ngẫu nhiên. Dùng khi các mẫu gần độc lập và mục tiêu là tổng quát hóa trong cùng phân phối.
- **Stratified split:** giữ tỷ lệ lớp gần giống giữa các tập. Hữu ích cho phân loại mất cân bằng, nhưng không giải quyết phụ thuộc theo người/sản phẩm/thời gian.
- **Group split:** bảo đảm các mẫu có cùng group ID không đi qua nhiều split. Dùng khi có nhiều mẫu liên quan từ một thực thể hoặc nguồn.
- **Time split:** dùng dữ liệu quá khứ cho train và khoảng thời gian sau cho validation/test. Phù hợp dự báo hoặc đánh giá trên tương lai.
- **Spatial/site split:** giữ riêng địa điểm, vùng hoặc thiết bị để kiểm tra khả năng chuyển miền.

Một bộ dữ liệu có thể cần **kết hợp nhiều điều kiện**, ví dụ chia theo nhóm sản phẩm rồi sắp theo thời gian, hoặc giữ riêng bệnh nhân đồng thời đánh giá trên giai đoạn tương lai. Không chọn phương pháp chỉ vì API thuận tiện.

### 2.2. Ví dụ chia theo nhóm sản phẩm

Giả sử có các ảnh từ nhiều sản phẩm; `group_id` là mã sản phẩm. Dùng `GroupShuffleSplit` để giữ mỗi sản phẩm trong một split:

```python
import numpy as np
from sklearn.model_selection import GroupShuffleSplit

# X: đặc trưng/đường dẫn của từng ảnh; y: nhãn; groups: mã sản phẩm.
groups = np.asarray(product_ids)
y = np.asarray(labels)
X = np.asarray(image_paths)

# Tách test trước: 20% nhóm sản phẩm.
outer_split = GroupShuffleSplit(
    n_splits=1, test_size=0.20, random_state=42
)
train_val_idx, test_idx = next(
    outer_split.split(X, y, groups=groups)
)

# Tách validation từ phần train_val còn lại.
# 25% số nhóm còn lại; không bảo đảm 20% tổng số mẫu.
inner_split = GroupShuffleSplit(
    n_splits=1, test_size=0.25, random_state=43
)
train_rel, val_rel = next(
    inner_split.split(
        X[train_val_idx],
        y[train_val_idx],
        groups=groups[train_val_idx],
    )
)
train_idx = train_val_idx[train_rel]
val_idx = train_val_idx[val_rel]

# Kiểm tra không có group chung.
assert set(groups[train_idx]).isdisjoint(groups[val_idx])
assert set(groups[train_idx]).isdisjoint(groups[test_idx])
assert set(groups[val_idx]).isdisjoint(groups[test_idx])
```

`GroupShuffleSplit` chia theo nhóm nên tỷ lệ số **mẫu** thực tế có thể lệch so với `test_size`; nhóm có kích thước khác nhau sẽ khiến số mẫu mỗi tập không chính xác bằng 80/20/20. Cách này cũng **không bảo đảm phân tầng lớp**. Với dữ liệu vừa cần giữ nhóm vừa cần cân bằng lớp, cân nhắc `StratifiedGroupKFold` hoặc thiết kế split có kiểm tra thủ công. Sau khi chia, phải báo cáo số nhóm, số mẫu và tỷ lệ lớp của từng tập.

## 3. Rò rỉ dữ liệu thường xuất hiện ở đâu?

### 3.1. Rò rỉ do trùng lặp hoặc các mẫu có liên quan

Ví dụ:

- Các frame liền kề từ cùng video nằm ở cả train và test.
- Ảnh gốc nằm trong train, crop/resize của ảnh đó nằm trong test.
- Nhiều đoạn âm thanh cắt từ cùng một bản ghi bị chia ngẫu nhiên.
- Một tài liệu được chia thành các đoạn, một số đoạn train và phần còn lại test.
- Cửa sổ thời gian chồng lấn phần lớn dữ liệu đầu vào và target giữa hai tập.

Mô hình có thể ghi nhớ đặc trưng của nguồn gốc hoặc nội dung gần trùng thay vì học quy luật tổng quát. Cần lưu ID nguồn, group ID và dùng kiểm tra trùng lặp chính xác/gần đúng khi phù hợp.

### 3.2. Rò rỉ nhãn (target leakage)

Rò rỉ nhãn xảy ra khi feature chứa thông tin chỉ được tạo ra **sau khi kết quả mục tiêu đã xảy ra** hoặc trực tiếp tiết lộ nhãn.

Ví dụ dự đoán sản phẩm có lỗi trước khi kiểm tra:

| Feature | Có được phép dùng? | Lý do |
| --- | --- | --- |
| Nhiệt độ máy trước khi sản xuất | Có thể | Có sẵn tại thời điểm dự đoán nếu hệ thống lưu được |
| Ảnh sản phẩm trước bước kiểm định | Có thể | Phù hợp mục tiêu dự đoán trước kiểm định |
| Mã kết quả sửa chữa sau kiểm định | Không | Chỉ tồn tại sau khi biết lỗi |
| Trường `final_disposition` do nhân viên nhập sau khi xem kết quả | Không | Có thể tiết lộ trực tiếp nhãn |
| ID lô sản xuất | Tùy mục tiêu | Có sẵn nhưng có thể tạo shortcut nếu một số lô chỉ chứa một nhãn |

Một feature không nhất thiết bị rò rỉ chỉ vì nó tương quan mạnh với nhãn. Hãy hỏi: **feature này có thực sự sẵn có tại thời điểm hệ thống cần dự đoán không, và nó có được tạo độc lập với kết quả cần dự đoán không?**

### 3.3. Rò rỉ qua tiền xử lý và thống kê toàn bộ dữ liệu

Các thao tác sau có thể học thông tin từ dữ liệu:

- Chuẩn hóa bằng mean/std.
- Điền giá trị thiếu bằng mean/median/mode.
- PCA hoặc giảm chiều.
- Chọn feature dựa trên tương quan với nhãn.
- Chọn vocabulary, tokenizer hoặc ngưỡng tần suất từ dữ liệu.
- Chọn ngưỡng clipping/outlier hoặc histogram bins.
- Target encoding, feature selection, cân bằng lớp hoặc chọn mẫu.

Nếu fit các bước này trên **train + validation + test**, thông tin phân phối của tập đánh giá đã đi vào pipeline. Dù không dùng nhãn test, đây vẫn là dạng rò rỉ trong giao thức inductive chuẩn. Cách đúng là **fit trên train, chỉ transform validation/test**.

Một số phép biến đổi cố định theo kiến thức bên ngoài (ví dụ quy đổi đơn vị, phép biến đổi hình học xác định trước hoặc mean/std được công bố từ bộ pretraining hợp lệ) không nhất thiết cần fit lại trên train. Tuy nhiên, phải ghi rõ nguồn và xác nhận nó phù hợp với bối cảnh triển khai.

### 3.4. Rò rỉ theo thời gian

Với bài toán dự báo, cần phân biệt:

- **Feature time:** thời điểm sớm nhất thông tin đầu vào có thể được biết.
- **Prediction time:** thời điểm hệ thống đưa dự đoán.
- **Target horizon:** khoảng tương lai mà nhãn mô tả.
- **Label availability time:** thời điểm nhãn thực sự được xác nhận.

Ví dụ dự báo nhu cầu ngày mai từ dữ liệu đến hết hôm nay. Nếu feature chứa tổng doanh số ngày mai, đây là thông tin tương lai. Nếu cửa sổ đầu vào của train và validation chồng lấn cùng các timestamp, mô hình có thể nhìn thấy gần như cùng chuỗi ở cả hai tập.

Khi chia chuỗi thời gian, cần tạo split theo **dữ liệu gốc** rồi sinh cửa sổ trong từng khoảng, hoặc kiểm tra mọi cửa sổ để bảo đảm đầu vào/target không vi phạm ranh giới. Có thể dùng khoảng cách purge/embargo giữa các split nếu cửa sổ chồng lấn hoặc nhãn có độ trễ.

### 3.5. Rò rỉ do model selection

Nếu thử 100 cấu hình rồi chọn cấu hình có điểm test cao nhất, test đã trở thành một phần của quá trình chọn mô hình. Điểm test cuối sẽ bị lạc quan vì ta chọn cả những cấu hình hưởng lợi từ nhiễu lấy mẫu.

Giải pháp:

- Dùng validation cho hyperparameter search, early stopping và chọn checkpoint.
- Giữ test độc lập, chỉ đánh giá sau khi khóa pipeline.
- Khi dữ liệu ít, dùng cross-validation hoặc nested cross-validation thay cho việc thử đi thử lại trên một test nhỏ.
- Ghi lại số lần thử, tiêu chí chọn và các quyết định được đưa ra.

## 4. Fit preprocessing trên train, transform trên các tập còn lại

### 4.1. Ví dụ sai: chuẩn hóa trước khi chia

```python
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split

# Sai cho giao thức inductive: scaler đã nhìn toàn bộ X.
X_scaled = StandardScaler().fit_transform(X)
X_train, X_test, y_train, y_test = train_test_split(
    X_scaled, y, test_size=0.2, random_state=42
)
```

Mean và standard deviation ở đây có đóng góp từ test. Tập test đã ảnh hưởng phép biến đổi đầu vào trước khi mô hình được đánh giá.

### 4.2. Cách đúng: chia trước, fit sau

```python
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)
```

Trong bài toán có validation, tạo validation từ train portion, rồi **fit scaler chỉ trên train**; transform cả train, validation và test bằng cùng scaler đó. Nếu sau khi chọn mô hình bạn quyết định huấn luyện lại trên train+validation, cần fit lại pipeline trên train+validation và vẫn chỉ dùng test một lần ở bước cuối.

### 4.3. Dùng Pipeline để giảm lỗi

```python
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# Chỉ fit trên train; mọi bước preprocessing được fit trong pipeline.
pipeline.fit(X_train, y_train)
val_predictions = pipeline.predict(X_val)
test_predictions = pipeline.predict(X_test)  # Chỉ sau khi đã chốt mô hình.
```

Pipeline bảo đảm các bước biến đổi trong nó được fit khi gọi `fit` trên dữ liệu train được truyền vào. Trong cross-validation, hãy đưa **toàn bộ pipeline** vào cross-validation để mỗi fold tự fit preprocessing trên phần train của fold; không fit scaler trước rồi mới cross-validate.

## 5. Các quy tắc theo loại tiền xử lý

| Bước | Fit/ước lượng trên đâu? | Transform/áp dụng ở đâu? | Lỗi cần tránh |
| --- | --- | --- | --- |
| Imputation mean/median/mode | Train | Train, validation, test, inference | Tính mean từ toàn bộ dữ liệu |
| Standardization/min-max | Train | Các tập còn lại bằng cùng tham số | Fit scaler riêng trên test |
| PCA/feature selection | Train; nếu supervised thì dùng cả nhãn train | Áp phép chiếu/chọn feature đã fit | Chọn feature bằng nhãn test |
| Vocabulary tự xây | Corpus train | Validation/test dùng từ điển đã chốt; token chưa biết theo quy tắc OOV | Xây vocabulary từ toàn bộ tập khi đánh giá inductive |
| Class weights | Nhãn train | Dùng trong loss train theo cấu hình | Tính trọng số từ test labels |
| Oversampling/undersampling | Chỉ sampler của train | Không áp lên validation/test chuẩn | Thay đổi phân phối đánh giá |
| Augmentation ngẫu nhiên | Định nghĩa trên train | Chủ yếu train; validation/test dùng transform xác định | Augment test khác giao thức triển khai |
| Calibration/threshold | Validation hoặc calibration set riêng | Áp dụng sau khi đã chọn | Chọn threshold tối ưu trên test |
| Feature clipping/outlier threshold | Train hoặc ngưỡng nghiệp vụ xác định trước | Áp dụng cố định cho các tập | Tính ngưỡng từ test |

### 5.1. Chuẩn hóa ảnh

Nếu tự ước lượng mean/std theo kênh từ dữ liệu của bài toán, chỉ dùng ảnh train:

```python
import torch

# train_images có shape [N, C, H, W], chỉ chứa ảnh train
# và đã được đưa về cùng thang giá trị (ví dụ [0, 1]).
channel_mean = train_images.mean(dim=(0, 2, 3), keepdim=True)
channel_std = train_images.std(
    dim=(0, 2, 3), keepdim=True, unbiased=False
).clamp_min(1e-6)

train_normalized = (train_images - channel_mean) / channel_std
val_normalized = (val_images - channel_mean) / channel_std
test_normalized = (test_images - channel_mean) / channel_std
```

Ví dụ giả định tensor ảnh đã được nạp và chuẩn hóa về cùng thang pixel. Nếu dùng mean/std chuẩn của mô hình pretrained, hãy dùng đúng quy ước preprocessing mà mô hình đó yêu cầu và ghi rõ nguồn; không thay thế tùy tiện bằng thống kê test.

### 5.2. Văn bản và tokenizer

Nếu huấn luyện tokenizer/vocabulary từ đầu cho một thí nghiệm inductive, chỉ fit trên corpus train. Validation/test dùng tokenizer đã khóa; token chưa biết phải được xử lý theo chính sách `UNK` hoặc tokenizer đã chọn.

Nếu dùng tokenizer pretrained từ một corpus bên ngoài, ghi tên/phiên bản và nguồn. Việc corpus pretraining chứa tài liệu kiểm thử hoặc nội dung trùng lặp có thể tạo contamination; cần kiểm tra khi khả thi và nêu giới hạn nếu không thể xác minh toàn bộ dữ liệu pretraining.

Một số bài toán chủ động dùng cả **đầu vào không nhãn** của tập tương lai để thích nghi miền hoặc xây vocabulary. Đó có thể là giao thức transductive/semi-supervised hợp lệ nếu được xác định trước và phù hợp triển khai; không được âm thầm dùng rồi báo cáo như đánh giá inductive chuẩn.

### 5.3. Âm thanh và chuỗi thời gian

- Ghi rõ sample rate, cách resample, frame length, hop length, chuẩn hóa biên độ và quy tắc cắt/pad.
- Nếu mean/std hoặc codebook được học từ spectrogram/feature, fit từ train.
- Với chuỗi thời gian, chuẩn hóa từng thực thể có thể hợp lệ nếu thống kê quá khứ của thực thể đó có sẵn tại thời điểm dự đoán; dùng thống kê toàn bộ chuỗi bao gồm tương lai sẽ rò rỉ.
- Nếu dự báo nhiều bước, không dùng target ở horizon tương lai để tạo feature hoặc chuẩn hóa.
- Phân biệt giá trị thiếu thực tế với padding được thêm vào để batch; mask phải được tạo từ metadata hợp lệ.

### 5.4. Đồ thị: inductive và transductive

Học trên đồ thị cần xác định rõ **cấu trúc nào được biết khi huấn luyện và suy luận**:

- **Inductive:** mô hình phải tổng quát hóa sang node/graph chưa từng thấy; split cần giữ riêng các node/graph hoặc vùng theo mục tiêu. Không dùng feature/edge của graph test nếu chúng không tồn tại trong bối cảnh train.
- **Transductive:** toàn bộ cấu trúc đồ thị có thể được biết từ đầu, kể cả node chưa có nhãn; mô hình có thể dùng cấu trúc/feature không nhãn của các node đó nếu giao thức cho phép. Tuy nhiên, nhãn test vẫn phải được giữ kín và không dùng để chọn mô hình.

Ví dụ, dự đoán nhãn node trong một graph duy nhất:

| Thông tin | Transductive có thể dùng? | Inductive có thể dùng? |
| --- | --- | --- |
| Feature của node train | Có | Có |
| Nhãn node train | Có | Có |
| Feature không nhãn của node validation/test đã có trong graph từ đầu | Có, nếu giao thức công bố | Thường không, nếu node thuộc tập chưa thấy |
| Nhãn node validation/test | Chỉ dùng validation cho lựa chọn; test để đánh giá cuối | Tương tự |
| Edge kết nối node test với graph train | Có nếu edge tồn tại ở thời điểm suy luận và được phép | Chỉ nếu giao thức inductive cho phép quan sát liên kết đó |
| Edge/feature chỉ được ghi nhận sau thời điểm dự đoán | Không | Không |

Với link prediction, cần đặc biệt kiểm soát **edge leakage**: cạnh mục tiêu hoặc cạnh đảo chiều, bản sao cạnh, cạnh tương lai hoặc đặc trưng được tạo trực tiếp từ cạnh cần dự đoán không được lọt vào graph message passing nếu giao thức không cho phép. Với node classification, nhãn validation/test phải được mask đúng trong loss và quy trình chọn mô hình.

## 6. Thông tin nào mô hình được phép sử dụng ở từng giai đoạn?

Một cách kiểm soát dễ áp dụng là lập **bảng thông tin theo thời điểm**. Không chỉ dữ liệu đầu vào, mà cả thống kê, metadata, nhãn, checkpoint pretrained và kết quả đánh giá đều có vòng đời riêng.

| Giai đoạn | Thông tin được phép | Giới hạn |
| --- | --- | --- |
| Thiết kế split | ID mẫu, group, timestamp, nguồn thu và nhãn cần thiết để tạo split | Không dùng kết quả test để điều chỉnh split lặp lại nhằm tăng điểm |
| Fit preprocessing | Train features; train labels nếu bước đó cần nhãn (ví dụ feature selection) | Không fit từ validation/test trong giao thức inductive chuẩn |
| Huấn luyện | Train features và train labels; augmentation hợp lệ; metadata có sẵn lúc suy luận | Không dùng label tương lai hoặc trường hậu nghiệm |
| Chọn mô hình | Train logs và validation features/labels theo giao thức | Không dùng test để chọn epoch, kiến trúc, threshold hoặc seed |
| Hiệu chỉnh xác suất | Calibration/validation set được chỉ định | Không fit temperature/threshold trên test cuối |
| Đánh giá cuối | Checkpoint, preprocessing và threshold đã khóa; test features/labels chỉ để tính metric | Không thay đổi mô hình/pipeline dựa trên kết quả rồi tiếp tục gọi cùng test là độc lập |
| Suy luận triển khai | Những feature thực sự có sẵn tại thời điểm dự đoán; preprocessing đã lưu | Không dựa vào thông tin hậu nghiệm, nhãn thật hoặc thống kê tương lai |

### 6.1. Metadata có sẵn không đồng nghĩa luôn nên dùng

Một trường như `camera_id`, `factory_id`, `user_id` hoặc `batch_id` có thể tồn tại trước dự đoán. Tuy vậy, mô hình có thể học shortcut:

- Một camera chỉ chụp sản phẩm tốt, camera khác chỉ chụp sản phẩm lỗi.
- Một lô sản xuất có nhãn đồng nhất do cách lấy mẫu.
- Một người dùng xuất hiện duy nhất ở một lớp.

Nếu split ngẫu nhiên, model có thể đạt điểm cao bằng cách ghi nhớ metadata hoặc nền ảnh. Hãy đánh giá theo camera/lô/người dùng chưa thấy nếu mục tiêu triển khai đòi hỏi khả năng đó. Metadata có thể là feature hợp lệ, nhưng phải chứng minh nó ổn định, sẵn có và không mã hóa quy trình gán nhãn.

### 6.2. Dữ liệu ngoài và mô hình pretrained

Sử dụng mô hình pretrained không tự động là rò rỉ. Nhưng cần ghi:

- Tên, phiên bản, checkpoint và nguồn của mô hình.
- Corpus hoặc benchmark pretraining được công bố; nếu không rõ, ghi rõ không xác minh được.
- Khả năng trùng mẫu hoặc tài liệu test với dữ liệu pretraining.
- License, điều kiện sử dụng và phạm vi dữ liệu được phép.
- Có fine-tune trên dữ liệu nào và có dùng nhãn validation/test hay không.

Nếu dùng dữ liệu ngoài để huấn luyện, phải xác định liệu dữ liệu đó có chứa cùng thực thể, ảnh, văn bản hoặc thời điểm của test. Việc dữ liệu ngoài không có nhãn test không đủ để kết luận hoàn toàn độc lập nếu có bản sao/near-duplicate hoặc nội dung hậu nghiệm.

## 7. Cross-validation và dữ liệu ít

Khi dữ liệu ít, một split duy nhất có thể tạo ước lượng không ổn định. Cross-validation giúp đo biến thiên qua nhiều fold, nhưng **không tự ngăn leakage**.

Quy tắc:

1. Chia fold theo đơn vị độc lập (group/time) phù hợp, không chỉ chia ngẫu nhiên từng dòng.
2. Mỗi fold phải fit preprocessing từ phần train của fold đó.
3. Hyperparameter search dùng các fold validation bên trong; không lấy fold test ngoài để chọn cấu hình.
4. Khi cần ước lượng hiệu năng sau quá trình chọn siêu tham số, cân nhắc **nested cross-validation**: vòng trong chọn cấu hình, vòng ngoài đánh giá quy trình chọn đó.
5. Báo cáo số fold, cách chia, số mẫu/nhóm và độ biến thiên; không chỉ báo cáo điểm trung bình.

### 7.1. Vì sao nested cross-validation hữu ích?

```mermaid
flowchart TD
    A[Toàn bộ dữ liệu phát triển] --> B[Vòng ngoài: chia train_outer / test_outer]
    B --> C[Vòng trong trên train_outer]
    C --> D[Fit preprocessing và chọn hyperparameter]
    D --> E[Fit cấu hình đã chọn trên train_outer]
    E --> F[Đánh giá một lần trên test_outer]
    F --> G[Tổng hợp các fold ngoài]
```

Vòng ngoài ước lượng hiệu năng của **quy trình lựa chọn mô hình**, còn vòng trong chọn cấu hình. Nếu preprocessing được fit trước khi chia fold, leakage vẫn xảy ra; vì vậy pipeline phải nằm bên trong từng fold.

Với dữ liệu chuỗi thời gian, random K-fold thường không phù hợp nếu mục tiêu là dự báo tương lai. Cần dùng time-series split, rolling-origin evaluation hoặc giao thức theo thời gian có purge/embargo.

## 8. Kiểm soát split cho chuỗi thời gian và cửa sổ trượt

Giả sử chuỗi gốc có các mốc ngày 1–100. Mô hình dùng 10 ngày quá khứ để dự báo ngày tiếp theo. Nếu chia **các cửa sổ** ngẫu nhiên, cửa sổ train có thể dùng ngày 40–49, cửa sổ test dùng ngày 41–50; gần như toàn bộ input trùng nhau.

Một giao thức rõ ràng:

1. Chọn ranh giới thời gian trên dữ liệu gốc, ví dụ train đến ngày 70, validation từ 71–85, test từ 86–100.
2. Tạo cửa sổ đầu vào và target sao cho từng cửa sổ thuộc đúng split theo thời điểm dự đoán và quy tắc feature availability.
3. Loại cửa sổ có input/target vượt qua ranh giới nếu giao thức không cho phép; có thể cần gap để tránh overlap hoặc label delay.
4. Fit normalization trên phần train; khi dự báo cuốn chiếu, chỉ dùng thống kê quá khứ có sẵn.
5. Đánh giá theo thời điểm tương lai, không xáo trộn thứ tự test.

Không có một kích thước gap đúng cho mọi bài toán. Gap cần dựa trên lookback, forecast horizon, độ trễ nhãn và mức phụ thuộc chuỗi. Hãy mô tả rõ điều kiện tạo cửa sổ để người khác có thể tái tạo.

## 9. Thiết kế thí nghiệm so sánh công bằng

Khi so sánh kiến trúc CNN và Transformer, optimizer AdamW và SGD, hoặc cách học biểu diễn khác nhau, cần cố định các thành phần không phải biến đang khảo sát:

| Thành phần | Cần giữ cố định hoặc ghi rõ |
| --- | --- |
| Split | Cùng sample/group/time manifest; không chia lại tùy run |
| Preprocessing | Cùng nguồn thống kê, transform, resize/tokenization và mask |
| Dữ liệu | Cùng phiên bản, quy tắc loại trừ, nhãn và quyền sử dụng |
| Ngân sách | Epoch/step, batch hoặc token budget, số lần thử và early stopping |
| Seed | Ghi seed; nếu có thể chạy nhiều seed và báo cáo độ biến thiên |
| Metric | Cùng định nghĩa, threshold protocol và cách tính theo nhóm |
| Model selection | Cùng validation protocol, không dùng test để chọn checkpoint |
| Tài nguyên | Phần cứng, precision, thời gian, bộ nhớ và giới hạn tính toán |

Nếu biến đổi nhiều yếu tố cùng lúc, hãy gọi đó là **so sánh cấu hình hệ thống**, không kết luận riêng một thay đổi gây ra toàn bộ chênh lệch.

### 9.1. Ghi lại manifest và nguồn gốc dữ liệu

Mỗi mẫu nên có định danh ổn định và metadata tối thiểu:

| Trường | Mục đích |
| --- | --- |
| `sample_id` | Định danh duy nhất |
| `source_id` / `group_id` | Truy nguồn gốc và kiểm tra split theo nhóm |
| `relative_path` hoặc URI | Xác định dữ liệu mà không phụ thuộc máy cá nhân |
| `label` | Nhãn theo schema đã phiên bản |
| `event_time` | Thời điểm dữ liệu được tạo/quan sát |
| `available_at` | Thời điểm trường dữ liệu thực sự có sẵn |
| `split` | Train/validation/test theo manifest đã khóa |
| `dataset_version` | Phiên bản dữ liệu và quy tắc tạo |

Manifest cần được quản lý như một phần của thí nghiệm; nếu dữ liệu nhạy cảm, kiểm soát quyền truy cập và tránh ghi thông tin cá nhân không cần thiết vào log.

### 9.2. Kiểm tra giao nhau giữa các split

Kiểm tra cơ bản:

```python
def audit_splits(train_rows, val_rows, test_rows):
    def ids(rows):
        return {row["sample_id"] for row in rows}

    def groups(rows):
        return {row["group_id"] for row in rows}

    train_ids, val_ids, test_ids = map(
        ids, (train_rows, val_rows, test_rows)
    )
    assert train_ids.isdisjoint(val_ids)
    assert train_ids.isdisjoint(test_ids)
    assert val_ids.isdisjoint(test_ids)

    # Dùng khi giao thức yêu cầu group-disjoint.
    train_groups, val_groups, test_groups = map(
        groups, (train_rows, val_rows, test_rows)
    )
    assert train_groups.isdisjoint(val_groups)
    assert train_groups.isdisjoint(test_groups)
    assert val_groups.isdisjoint(test_groups)
```

Đây là kiểm tra cho **bài toán yêu cầu tách nhóm** và giả định mỗi dòng có `sample_id`, `group_id`. Với bài toán transductive, một số group/graph structure có thể được chia sẻ có chủ đích; khi đó thay các assert bằng kiểm tra phù hợp giao thức và công bố rõ điều gì được chia sẻ.

Kiểm tra ID không phát hiện mọi bản sao. Với ảnh, âm thanh và văn bản, có thể bổ sung checksum, perceptual hash, embedding similarity hoặc kiểm tra nguồn gốc để phát hiện bản gần trùng. Với thời gian, kiểm tra khoảng thời gian input/target; với đồ thị, kiểm tra edge leakage và reverse edge.

## 10. Ví dụ tình huống: dự đoán lỗi sản phẩm

**Bối cảnh giả định:** Một nhà máy muốn dự đoán sản phẩm có lỗi bề mặt từ ảnh chụp trước bước kiểm định. Dữ liệu có 12.000 ảnh, được chụp từ 1.500 sản phẩm, nhiều ảnh trên cùng một sản phẩm; mỗi sản phẩm thuộc một lô và được chụp bởi một trong ba camera. Nhãn lỗi được xác nhận sau bước kiểm định.

Mục tiêu triển khai là dự đoán trên **sản phẩm mới được đưa vào dây chuyền**, trước khi nhân viên kiểm định. Như vậy:

- **Đơn vị split chính:** sản phẩm; không để ảnh cùng sản phẩm nằm ở nhiều split.
- **Biến cần kiểm soát:** lô và camera để xem mô hình có phụ thuộc shortcut từ nguồn thu không.
- **Feature được phép:** ảnh chụp trước kiểm định và metadata có sẵn tại thời điểm chụp.
- **Feature không được phép:** kết quả kiểm định, mã sửa chữa, quyết định xử lý sau kiểm định.
- **Preprocessing:** resize/normalization/feature selection fit hoặc cấu hình trên train; áp dụng cố định lên validation/test.
- **Đánh giá:** precision, recall, PR-AUC, confusion matrix và metric theo camera/lô; chọn threshold trên validation theo chi phí false negative/false positive.

### 10.1. Kế hoạch chia dữ liệu

Ví dụ chia theo sản phẩm:

| Split | Tỷ lệ sản phẩm mục tiêu | Vai trò |
| --- | ---: | --- |
| Train | 60% | Fit model và preprocessing |
| Validation | 20% | Chọn kiến trúc, epoch, threshold |
| Test | 20% | Đánh giá cuối trên sản phẩm chưa thấy |

Tỷ lệ này là thiết kế minh họa. Nếu có lô/camera theo thời gian, nhóm có thể cần thêm test theo **lô mới hoặc giai đoạn tương lai** để mô phỏng triển khai. Tỷ lệ sản phẩm không bảo đảm tỷ lệ ảnh bằng đúng 60/20/20 do số ảnh mỗi sản phẩm khác nhau.

### 10.2. Audit thông tin đầu vào

| Trường | Quyết định | Lý do |
| --- | --- | --- |
| Ảnh trước kiểm định | Cho phép | Là input dự kiến có sẵn |
| Camera ID | Có thể dùng nhưng phải audit | Có sẵn, nhưng có thể tạo shortcut |
| Batch ID | Ghi metadata và phân tích nhóm; chỉ dùng làm feature nếu mục tiêu cho phép | Có thể mã hóa quy trình hoặc nhãn |
| Inspection result | Cấm làm feature | Được tạo sau dự đoán và tiết lộ nhãn |
| Repair code | Cấm làm feature | Chỉ xuất hiện sau khi đã phát hiện lỗi |
| Ảnh sau sửa chữa | Cấm làm input cho dự đoán ban đầu | Không tồn tại tại prediction time |

### 10.3. Kết luận được phép rút ra

Nếu mô hình đạt recall cao trên test sản phẩm mới và không suy giảm nghiêm trọng ở camera/lô chưa thấy, kết quả hỗ trợ khả năng tổng quát hóa trong **phạm vi các nguồn đã đánh giá**. Nó không tự chứng minh mô hình sẽ hoạt động trên mọi nhà máy, camera hoặc điều kiện ánh sáng. Cần kiểm thử ngoài miền và giám sát sau triển khai.

## 11. Các lỗi diễn giải kết quả thường gặp

| Kết luận sai | Vì sao sai | Cách diễn giải đúng |
| --- | --- | --- |
| “Đã set random_state nên split không leakage” | Seed chỉ làm phép chia lặp lại; không xử lý nhóm, thời gian hoặc bản sao | Kiểm tra đơn vị độc lập và overlap |
| “Scaler không dùng nhãn nên fit toàn bộ dữ liệu là an toàn” | Thống kê test vẫn ảnh hưởng preprocessing trong giao thức inductive | Fit trên train, transform phần còn lại |
| “Test không có nhãn trong training nên không thể leakage” | Có thể rò rỉ từ feature tương lai, trùng lặp hoặc cấu trúc | Audit cả feature, nguồn và thời điểm |
| “Accuracy cao chứng minh mô hình học đúng tín hiệu” | Có thể học shortcut từ camera, lô hoặc metadata | Đánh giá theo nhóm/nguồn và phân tích lỗi |
| “Dùng toàn bộ graph luôn là leakage” | Transductive protocol có thể cho phép biết cấu trúc/feature không nhãn | Công bố rõ giao thức và giữ nhãn test kín |
| “Dữ liệu pretrained luôn độc lập” | Corpus có thể trùng test hoặc chứa thông tin hậu nghiệm | Ghi nguồn, kiểm tra contamination và nêu giới hạn |
| “Chỉ cần một lần test cuối là đủ” | Nếu đã điều chỉnh theo test trước đó, test đã bị dùng để chọn | Tạo test mới hoặc dùng đánh giá ngoài độc lập |
| “Cross-validation tự động giải quyết leakage” | Fold vẫn có thể trùng group hoặc fit preprocessing trước khi chia | Split đúng và fit pipeline trong từng fold |

## 12. Checklist audit trước khi huấn luyện

### Dữ liệu và split

- [ ] Đã xác định đơn vị dự đoán và đơn vị độc lập.
- [ ] Đã nêu mục tiêu tổng quát hóa: mẫu mới, nhóm mới, thời gian tương lai, địa điểm mới hay giao thức transductive.
- [ ] Đã có manifest sample/group/time cho từng split.
- [ ] Không có sample ID trùng giữa train, validation và test.
- [ ] Các group phải tách riêng không giao nhau giữa các split.
- [ ] Đã kiểm tra duplicate/near-duplicate và cửa sổ thời gian chồng lấn khi phù hợp.
- [ ] Tỷ lệ lớp, số mẫu, số nhóm và nguồn dữ liệu từng split đã được báo cáo.

### Tiền xử lý

- [ ] Scaler, imputer, PCA, feature selector và vocabulary tự học được fit trên train.
- [ ] Validation/test chỉ dùng transform đã fit; không fit lại trên các tập đó.
- [ ] Augmentation ngẫu nhiên chỉ dùng ở nơi giao thức cho phép, thường là train.
- [ ] Mask/padding/missing value được phân biệt và xử lý đúng trong loss/metric.
- [ ] Các bước preprocessing có phiên bản, cấu hình và nguồn thống kê rõ ràng.

### Thông tin mô hình được phép sử dụng

- [ ] Mỗi feature tồn tại tại prediction time và không được tạo từ kết quả tương lai.
- [ ] Đã audit metadata có thể tạo shortcut như camera, user, lô, site.
- [ ] Nhãn validation/test không đi vào gradient hoặc feature selection trong giao thức inductive.
- [ ] Dữ liệu ngoài/pretrained model/tokenizer có nguồn và phiên bản.
- [ ] Với graph, đã xác định inductive/transductive và kiểm soát edge/label leakage.
- [ ] Threshold, calibration và checkpoint được chọn trên validation, không trên test.

### Đánh giá và tái lập

- [ ] Metric phù hợp mất cân bằng và chi phí lỗi; có phân tích theo nhóm quan trọng.
- [ ] Có seed, config, commit, dataset version, split manifest và môi trường.
- [ ] Có quy tắc dừng, chọn checkpoint và số lần thử được ghi lại.
- [ ] Test chỉ được mở sau khi pipeline và cấu hình đã khóa.
- [ ] Kết quả test không được dùng để tiếp tục điều chỉnh mà vẫn gọi là test độc lập.

## 13. Bài tập tự kiểm tra

### Bài 1 — Chọn đơn vị split

Một tập dữ liệu có 5.000 đoạn âm thanh được cắt từ 200 bản ghi của 40 người nói. Mục tiêu là nhận dạng giọng nói trên người nói chưa từng xuất hiện. Bạn sẽ chia theo đoạn, bản ghi hay người nói? Hãy nêu một kiểm tra để chứng minh split không có người nói chung.

### Bài 2 — Phát hiện preprocessing leakage

Một nhóm fit StandardScaler trên toàn bộ 10.000 dòng trước khi chia train/test. Họ không dùng nhãn test trong bước fit. Hãy giải thích vì sao đây vẫn là leakage trong giao thức inductive và viết lại thứ tự đúng.

### Bài 3 — Xác định feature được phép

Hệ thống dự đoán khách hàng có hủy dịch vụ trong 30 ngày tới. Các feature gồm: số lần đăng nhập trong 7 ngày trước thời điểm dự đoán, trạng thái tài khoản sau 30 ngày, số lần liên hệ hỗ trợ trong 7 ngày trước đó và mã lý do hủy được nhập sau khi khách hủy. Feature nào được phép? Điều kiện nào cần kiểm tra thêm?

### Bài 4 — Cửa sổ thời gian chồng lấn

Một chuỗi có 100 ngày; mô hình dùng 10 ngày làm input để dự báo ngày kế tiếp. Vì sao random split trên các cửa sổ tạo leakage? Hãy đề xuất một cách chia theo thời gian và nêu lý do có thể cần gap/purge.

### Bài 5 — Graph transductive

Một bài toán node classification biết toàn bộ graph và feature của mọi node từ đầu, nhưng chỉ một phần node có nhãn train. Theo giao thức transductive, thông tin nào của node test có thể dùng? Những thông tin nào vẫn phải giữ kín?

### Bài 6 — Model selection trên test

Một nhóm thử 30 kiến trúc, mỗi lần xem accuracy test rồi đổi learning rate hoặc augmentation để tăng điểm. Cuối cùng họ báo cáo kiến trúc có accuracy test cao nhất. Vì sao con số này lạc quan? Hãy đề xuất cách đánh giá lại.

### Bài 7 — Pretrained model

Bạn dùng một Transformer pretrained từ corpus công khai, fine-tune trên dữ liệu nội bộ và đánh giá trên tài liệu mới. Hãy liệt kê thông tin cần ghi để đánh giá nguy cơ trùng lặp hoặc contamination từ corpus pretraining.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Chia theo người nói; toàn bộ bản ghi/đoạn của cùng một người phải nằm trong một split. Kiểm tra giao nhau của tập speaker ID giữa train/validation/test.

**Bài 2:** Mean/std của test đã ảnh hưởng phép biến đổi đầu vào dù không dùng nhãn test. Chia train/test trước, fit scaler trên train, rồi dùng transform cho test; nếu có validation thì cũng transform bằng scaler đã fit trên train.

**Bài 3:** Số lần đăng nhập và liên hệ hỗ trợ trong 7 ngày trước prediction time có thể dùng nếu thật sự đã có tại thời điểm đó. Trạng thái sau 30 ngày và mã lý do hủy nhập sau sự kiện là hậu nghiệm nên không được dùng. Cần kiểm tra timestamp, độ trễ ghi nhận và liệu trường “7 ngày trước” có vô tình tính cả thời gian sau prediction time.

**Bài 4:** Cửa sổ gần nhau chia sang hai tập có thể dùng chung hầu hết timestamp. Chia dữ liệu gốc theo thời gian; train dùng quá khứ, validation/test dùng tương lai. Gap/purge giúp loại cửa sổ vượt ranh giới, overlap và độ trễ nhãn.

**Bài 5:** Có thể dùng cấu trúc graph và feature không nhãn nếu đó là thông tin được phép trong giao thức transductive và sẵn có khi triển khai. Nhãn test phải giữ kín; không dùng chúng để train, chọn model, threshold hoặc báo cáo trước khi khóa cấu hình.

**Bài 6:** Test đã tham gia chọn mô hình nên không còn là ước lượng độc lập. Dùng train/validation hoặc nested CV để chọn; sau khi khóa quy trình, đánh giá trên test mới hoặc nguồn ngoài chưa từng dùng.

**Bài 7:** Ghi tên/phiên bản/checkpoint, nguồn corpus, mốc thời gian và điều kiện truy cập nếu có, phương pháp tiền huấn luyện, dữ liệu fine-tune, tokenizer, kiểm tra exact/near duplicate với test, phạm vi không thể xác minh và license/điều kiện sử dụng.

</details>

## 14. Tài liệu tham khảo

- [scikit-learn — Common pitfalls and recommended practices](https://scikit-learn.org/stable/common_pitfalls.html): leakage trong preprocessing, pipeline và đánh giá.
- [scikit-learn — Cross-validation](https://scikit-learn.org/stable/modules/cross_validation.html): các chiến lược cross-validation, group và time-aware splitting.
- [scikit-learn — GroupShuffleSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupShuffleSplit.html): chia tập theo nhóm.
- [scikit-learn — Pipeline](https://scikit-learn.org/stable/modules/generated/sklearn.pipeline.Pipeline.html): kết hợp preprocessing và estimator để fit đúng trong từng split/fold.
- [PyTorch — Data loading](https://docs.pytorch.org/docs/stable/data.html): Dataset, DataLoader và cách tổ chức dữ liệu.

Các tài liệu tham khảo mô tả API và thực hành chung; cần kiểm tra phiên bản thư viện và xác định giao thức cụ thể của bài toán trước khi áp dụng.

## Tổng kết

Một kết quả học sâu đáng tin cậy bắt đầu từ **ranh giới thông tin rõ ràng**. Chia dữ liệu theo đơn vị độc lập và cách sử dụng thực tế; fit preprocessing trên train; chỉ dùng validation để lựa chọn; giữ test độc lập cho đánh giá cuối; và bảo đảm mỗi feature tồn tại tại thời điểm hệ thống cần dự đoán. Với dữ liệu thời gian, nhóm liên quan hoặc đồ thị, phải mô tả rõ quan hệ và giao thức inductive/transductive.

Khi so sánh kiến trúc, cách học biểu diễn hay optimizer, hãy giữ split và pipeline nhất quán, ghi lại nguồn dữ liệu và mọi quyết định model selection. Điểm số cao chỉ có ý nghĩa khi ta chứng minh được mô hình đã học từ **thông tin được phép** và được đánh giá trên **dữ liệu độc lập phù hợp với mục tiêu triển khai**.
