# Chuẩn hóa, mã hóa và ước lượng tham số tiền xử lý chỉ trên tập train

## 1. Nguyên tắc nền tảng của pipeline dữ liệu

Khi huấn luyện mạng nơ-ron, dữ liệu thô thường chưa thể đưa trực tiếp vào mô hình. Ảnh cần chuyển kênh và chuẩn hóa cường độ; âm thanh cần tạo đặc trưng phổ; văn bản cần tách token và ánh xạ ID; chuỗi thời gian cần xử lý giá trị thiếu và chuẩn hóa theo biến; đồ thị cần chuyển thuộc tính của đỉnh và cạnh thành tensor. Một số phép biến đổi sử dụng **quy tắc cố định**, trong khi những phép khác phải **học tham số từ dữ liệu**.

Nguyên tắc trung tâm của chương **Dữ liệu và pipeline** là:

> **Mọi tham số tiền xử lý được ước lượng từ dữ liệu phải được học trên tập train, rồi giữ nguyên để biến đổi validation, test và dữ liệu khi triển khai.**

Quy tắc này áp dụng cho trung bình, độ lệch chuẩn, min/max, trung vị điền khuyết, ngưỡng ngoại lai, tập danh mục, từ vựng, IDF, thành phần PCA, biểu diễn học được và mọi thống kê khác suy ra từ mẫu. Nếu phép biến đổi sử dụng nhãn, yêu cầu còn nghiêm ngặt hơn: không dùng nhãn của validation/test để học nó.

Trong module **AI_DEEP_LEARNING**, mục tiêu là thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, rồi so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng thực nghiệm. Nếu pipeline vô tình học từ dữ liệu đánh giá, mô hình có thể đạt điểm rất cao nhưng không tái hiện được khi gặp dữ liệu mới. Kết quả so sánh giữa các kiến trúc khi đó mất ý nghĩa.

### 1.1. Phân biệt ba tập dữ liệu

| Tập | Được dùng để làm gì? | Có được cập nhật tham số tiền xử lý từ tập này không? |
| --- | --- | --- |
| **Train** | Học bộ tiền xử lý, tham số mô hình và các thống kê dành cho huấn luyện | **Có** |
| **Validation** | Lựa chọn kiến trúc, siêu tham số, ngưỡng dự đoán, thời điểm dừng | **Không**; chỉ gọi `transform` |
| **Test** | Đánh giá cuối sau khi đã cố định lựa chọn | **Không**; chỉ gọi `transform` và `predict` |

Validation vẫn có thể được **quan sát** để chọn siêu tham số hay dừng sớm; đó chính là mục đích của validation. Nhưng dùng validation để tính lại trung bình, xây lại bộ mã hóa hay điều chỉnh thống kê tiền xử lý là hành động khác: nó làm thay đổi phép biến đổi dựa trên dữ liệu chưa được phép dùng để học.

Nếu sử dụng cross-validation, **train** có nghĩa là *phần train của từng fold*. Với mỗi fold phải tạo và fit lại bộ tiền xử lý trên phần train tương ứng; không fit một lần trên toàn bộ dữ liệu trước khi chia fold.

### 1.2. Tại sao phải chia trước, fit sau?

Giả sử cần dự đoán lỗi máy. Trước khi chia dữ liệu, người xây dựng hệ thống tính trung bình và độ lệch chuẩn của toàn bộ bảng, gồm cả những ngày sẽ được dùng làm test. Ngay cả khi mô hình không nhìn thấy nhãn test, nó đã nhận được thông tin về **phân phối của dữ liệu tương lai** qua thống kê tiền xử lý. Đây là một dạng **data leakage** (*rò rỉ dữ liệu*) hoặc đánh giá không phản ánh đúng điều kiện triển khai.

Luồng đúng:

```mermaid
flowchart TD
    A["Dữ liệu thô + định nghĩa bài toán"] --> B["Xác định ranh giới độc lập và chia tập"]
    B --> T["TRAIN"]
    B --> V["VALIDATION"]
    B --> E["TEST"]
    T --> F["FIT bộ tiền xử lý\nchỉ từ TRAIN"]
    F --> P["Bộ tiền xử lý đã cố định"]
    P --> TT["TRANSFORM TRAIN"]
    P --> VV["TRANSFORM VALIDATION"]
    P --> EE["TRANSFORM TEST"]
    TT --> M["FIT mô hình"]
    M --> S["Chọn mô hình bằng VALIDATION"]
    VV --> S
    S --> H["Cố định cấu hình và ngưỡng"]
    H --> R["Đánh giá cuối trên TEST"]
    EE --> R
```

**Vị trí của bước chia tập** quyết định tính hợp lệ của toàn bộ pipeline. Chia train/test sau khi chuẩn hóa, điền khuyết, chọn đặc trưng hoặc sinh các cửa sổ trùng nhau có thể làm xuất hiện phụ thuộc mà bước chia ngẫu nhiên không sửa được.

## 2. Quy tắc cố định, `fit` và `transform`

### 2.1. Ba loại biến đổi

| Loại biến đổi | Ví dụ | Cần học từ train? |
| --- | --- | --- |
| **Quy tắc cố định** | Chia pixel `uint8` cho 255; chuyển `[H,W,C]` thành `[C,H,W]`; đổi tần số lấy mẫu theo cấu hình; ánh xạ bằng tokenizer đã đóng băng | Không cần fit lại trên dữ liệu hiện tại |
| **Ước lượng không dùng nhãn** | StandardScaler, MinMaxScaler, điền trung vị, PCA, chọn quantile để cắt ngoại lai, học vocabulary/IDF | **Có**, fit trên train |
| **Ước lượng có dùng nhãn** | Target encoding, chọn đặc trưng dựa vào tương quan với nhãn, mutual information với nhãn, feature selection có giám sát | **Có**, chỉ nhãn train; thường cần thêm chia nội bộ để tránh rò rỉ trong train |

Chú ý: một biến đổi cố định vẫn có thể **sai về nghiệp vụ**. Ví dụ, chia ảnh cho 255 là phép toán cố định nhưng sẽ không phù hợp nếu dữ liệu vốn đã nằm trong khoảng \([0,1]\); và không thể dùng thống kê ImageNet cho mọi thiết lập mà không kiểm tra quy ước của mô hình.

### 2.2. `fit`, `transform` và `fit_transform`

Trong các thư viện như scikit-learn:

- `fit(X_train)`: tính những gì cần học từ tập train, ví dụ `mean_`, `scale_`, `categories_`.
- `transform(X)`: dùng **tham số đã học** để biến đổi một tập bất kỳ; không cập nhật thống kê.
- `fit_transform(X_train)`: fit rồi transform ngay tập train; hợp lệ khi gọi trên đúng train.
- `fit_transform(X_val)` hoặc `fit_transform(X_test)`: **sai** nếu muốn đánh giá bằng bộ tiền xử lý đã học từ train, vì đã ước lượng lại tham số.

```python
# Đúng: chia dữ liệu trước khi chạy khối này.
scaler.fit(X_train)
X_train_scaled = scaler.transform(X_train)
X_val_scaled = scaler.transform(X_val)
X_test_scaled = scaler.transform(X_test)

# Sai: thống kê mới đã được học từ validation/test.
# X_val_scaled = scaler.fit_transform(X_val)
# X_test_scaled = scaler.fit_transform(X_test)
```

Ngay cả khi phép biến đổi chỉ dùng `X`, việc fit trên validation/test vẫn có thể làm sai lệch đánh giá. Với **transductive learning** (được phép biết dữ liệu không nhãn của tập đích), cần thiết kế một giao thức đánh giá riêng và công bố rõ; đó không phải quy tắc mặc định của bài toán huấn luyện để dự đoán dữ liệu chưa thấy.

## 3. Chia tập đúng trước khi ước lượng thống kê

### 3.1. Đơn vị độc lập không phải lúc nào cũng là một hàng

Chọn cách chia dựa trên **điều kiện dự đoán khi triển khai**, không chỉ dựa vào định dạng dữ liệu:

| Dữ liệu | Ranh giới cần cân nhắc | Lỗi chia tập thường gặp |
| --- | --- | --- |
| Ảnh | Bệnh nhân, sản phẩm, phiên chụp, camera | Ảnh gần trùng hoặc nhiều góc của cùng đối tượng rơi vào cả train và test |
| Âm thanh | Người nói, phiên ghi, thiết bị, môi trường | Các đoạn cắt từ cùng bản thu nằm ở nhiều tập |
| Văn bản | Tài liệu gốc, cuộc hội thoại, khách hàng, thời điểm | Các đoạn gần trùng nội dung hoặc câu trả lời mẫu xuất hiện ở cả train/test |
| Chuỗi thời gian | Mốc thời gian, thiết bị, nhà máy và cửa sổ quan sát | Huấn luyện thấy tương lai; các cửa sổ chồng nhau đi qua ranh giới tập |
| Đồ thị | Thời điểm cạnh xuất hiện, nhóm thực thể, nút/đồ thị mới | Dùng cạnh hay nhãn tương lai để xây đặc trưng hoặc lấy mẫu |

Với dữ liệu độc lập và cùng phân phối, chia ngẫu nhiên có phân tầng (*stratified split*) thường hữu ích để giữ tỷ lệ lớp. Với nhiều mẫu thuộc cùng người dùng hoặc máy, dùng **group split** để các mẫu cùng nhóm không nằm ở những tập khác nhau. Với dự báo tương lai, dùng **temporal split** theo thời gian và xác định rõ thời điểm thông tin có sẵn.

Không có cách chia chung cho mọi bài toán. Nếu sản phẩm sẽ dự đoán trên **máy mới**, bài kiểm tra theo máy chưa thấy quan trọng; nếu dự đoán các ngày tương lai của **máy đã biết**, cần kiểm tra theo thời gian.

### 3.2. Thứ tự xử lý chuẩn

1. Xác định **đầu vào được biết tại thời điểm dự đoán** và nhãn mục tiêu.
2. Nhận diện mẫu trùng, nhóm liên quan, chuỗi thời gian và nguồn phát sinh dữ liệu.
3. Chia train/validation/test theo giao thức phù hợp.
4. Chỉ từ **train**, fit mọi thống kê cần thiết: giá trị điền, mean/std, min/max, danh mục, từ vựng, PCA, ngưỡng ngoại lai, v.v.
5. Transform tất cả các tập bằng **cùng** tham số train; augmentation ngẫu nhiên thường chỉ áp dụng cho train.
6. Fit mô hình trên train; dùng validation để lựa chọn cấu hình.
7. Cố định toàn bộ pipeline trước khi đánh giá test; lưu bộ tiền xử lý cùng mô hình.

**Ngoại lệ cần làm rõ:** Với chuỗi thời gian hoặc giao thức dự báo cuốn chiếu (*walk-forward*), mô hình có thể được huấn luyện lại tại những mốc thời gian khác nhau. Khi đó, ở **mỗi mốc**, mọi tham số được fit lại chỉ trên dữ liệu **đã có trước mốc đó**, tuyệt đối không dùng dữ liệu tương lai của mốc đang dự đoán.

## 4. Chuẩn hóa dữ liệu số: tính toán từ train

### 4.1. Standardization (z-score)

Cho đặc trưng số \(x\), trung bình và độ lệch chuẩn được ước lượng trên tập train:

\[
\mu_{\mathrm{train}}=\frac{1}{N}\sum_{i=1}^N x_i,\qquad
\sigma_{\mathrm{train}}=\sqrt{\frac{1}{N}\sum_{i=1}^N(x_i-\mu_{\mathrm{train}})^2}.
\]

Sau đó, **mọi tập** sử dụng cùng phép biến đổi:

\[
\boxed{z=\frac{x-\mu_{\mathrm{train}}}{\sigma_{\mathrm{train}}}.}
\]

Giả sử một đặc trưng có:

- Train: \([10,20,30]\).
- Validation: \([40]\).
- Test: \([50]\).

Khi chỉ fit trên train:

\[
\mu_{\mathrm{train}}=20,\qquad
\sigma_{\mathrm{train}}=\sqrt{200/3}\approx8{,}165.
\]

Ta được:

| Giá trị | Tập | z-score dùng thống kê train |
| ---: | --- | ---: |
| 10 | Train | \(-1{,}2247\) |
| 20 | Train | \(0\) |
| 30 | Train | \(1{,}2247\) |
| 40 | Validation | \(2{,}4495\) |
| 50 | Test | \(3{,}6742\) |

Kết quả validation/test **có thể nằm ngoài khoảng của train và có trị tuyệt đối lớn**; đó không phải lỗi chuẩn hóa. Chúng phản ánh dữ liệu mới nằm xa phân phối train.

Nếu tính mean/std trên cả năm điểm, ta có \(\mu=30\), \(\sigma=\sqrt{200}\approx14{,}142\). Khi đó validation 40 nhận z-score \(0{,}7071\) thay vì \(2{,}4495\). Phép biến đổi đã âm thầm dùng thông tin của validation/test. Kết quả đánh giá không còn phản ánh đúng pipeline triển khai ở thời điểm chỉ có train.

Khi \(\sigma_{\mathrm{train}}=0\) (đặc trưng hằng trên train), cần quy định cách xử lý để tránh chia cho 0. Các scaler thư viện thường có chính sách riêng; phải kiểm tra và lưu phiên bản.

### 4.2. Min–max scaling

Nếu dùng **min–max**, chỉ tính hai giá trị cực trị trên train:

\[
\boxed{x'=\frac{x-\min_{\mathrm{train}}}
{\max_{\mathrm{train}}-\min_{\mathrm{train}}}.}
\]

Với train \([10,20,30]\), giá trị validation \(40\) được biến đổi thành \(1{,}5\), còn test \(50\) thành \(2\). **Không tự ép (clip) mọi giá trị về \([0,1]\)** nếu quy tắc nghiệp vụ không yêu cầu; việc clip làm mất thông tin về khoảng vượt ngoài train.

Min–max nhạy với ngoại lai. Nếu train có các giá trị cực đoan, **RobustScaler** hoặc những phép biến đổi phù hợp khác có thể đáng thử, nhưng **trung vị, khoảng tứ phân vị và ngưỡng cắt đều phải ước lượng từ train**.

### 4.3. Chuẩn hóa riêng từng biến, từng kênh và từng nhóm

Chuỗi thời gian đa biến thường có dạng \([B,T,F]\). Nếu biến thứ nhất là nhiệt độ và biến thứ hai là áp suất, tính thống kê riêng cho từng biến `F` trên toàn bộ **các quan sát train hợp lệ**. Ảnh RGB có thể dùng mean/std riêng từng kênh từ ảnh train. Log-mel spectrogram có thể chuẩn hóa từng dải tần dựa trên train.

Chuẩn hóa theo **từng mẫu** (ví dụ chia mỗi ảnh cho một hằng số cố định, chuẩn hóa năng lượng của mỗi đoạn âm thanh bằng thống kê của chính đoạn đó) là một bài toán khác. Nó không nhất thiết rò rỉ *giữa các tập*, vì chỉ dùng thông tin nằm trong mẫu đang dự đoán; nhưng phải chắc rằng **toàn bộ mẫu ấy thực sự có sẵn tại thời điểm suy luận**. Với dự báo chuỗi thời gian theo cửa sổ, không được dùng giá trị ở phần tương lai của cửa sổ mục tiêu để tính chuẩn hóa.

Chuẩn hóa theo **từng người dùng/thiết bị** có thể hợp lý nếu hệ thống thực tế có lịch sử trước đó của người dùng/thiết bị. Cần định nghĩa cách xử lý nhóm mới và bảo đảm thống kê nhóm chỉ dùng dữ liệu đã có vào thời điểm dự đoán.

## 5. Điền giá trị thiếu và xử lý ngoại lai

### 5.1. Điền khuyết cũng là một phép học tham số

Các phương pháp như điền **trung bình**, **trung vị**, **mode**, hoặc mô hình điền khuyết học được đều cần fit trên train. Ví dụ:

- Train: \([10,\mathrm{NaN},30,80]\).
- Trung vị các giá trị hợp lệ của train: \(30\).
- Validation: \([\mathrm{NaN},200]\).

Giá trị \(\mathrm{NaN}\) trong validation phải được điền **30**, không phải một giá trị tính lại từ validation. Với dữ liệu có giá trị thiếu mang ý nghĩa, thêm **cờ báo thiếu** là một lựa chọn đáng kiểm chứng.

```python
import numpy as np
from sklearn.impute import SimpleImputer

X_train = np.array([[10.0], [np.nan], [30.0], [80.0]])
X_val = np.array([[np.nan], [200.0]])

imputer = SimpleImputer(strategy="median")
imputer.fit(X_train)

print(imputer.statistics_)          # [30.]
print(imputer.transform(X_val))     # [[ 30.], [200.]]
```

Với chuỗi thời gian, *forward fill* có thể dùng giá trị quá khứ gần nhất **nếu giá trị đó đã có tại thời điểm dự đoán**. *Backward fill* và nội suy qua dữ liệu tương lai có thể gây rò rỉ khi dùng để dự báo. Các đặc trưng có giá trị thiếu hoàn toàn trên train cần được xử lý bằng chính sách xác định trước; nhiều imputer có thể loại hoặc đánh dấu cột như vậy tùy cấu hình.

### 5.2. Ngưỡng ngoại lai và phân phối

Quy tắc như `clip(x, q_01, q_99)`, bỏ điểm nằm ngoài \(3\sigma\), winsorization hay biến đổi QuantileTransformer đều có tham số cần ước lượng từ train. Nếu dùng validation/test để chọn điểm cắt, hệ thống đã điều chỉnh xử lý theo dữ liệu đánh giá.

Nếu một phép biến đổi như \(\log(1+x)\) được quyết định trước và miền giá trị hợp lệ đã xác định, bản thân phép toán không cần fit. Nhưng nếu phải học **dịch chuyển** \(c\) để dữ liệu không âm hoặc phải tìm ngưỡng khác, các giá trị đó cần được xác định từ train.

Quan trọng: xóa ngoại lai trong validation/test chỉ vì chúng “khác thường” có thể khiến tập đánh giá dễ hơn điều kiện triển khai. Nên báo cáo hiệu năng trên cả tình huống khó, không che đi sự thay đổi phân phối.

## 6. Mã hóa biến phân loại và nhãn

### 6.1. One-hot encoding

Giả sử trường `loai_may` trong train có hai loại `A`, `B`; validation xuất hiện loại `C`. Bộ mã hóa one-hot phải học các loại **từ train**:

| Giá trị | Vector mã hóa theo danh mục train `[A,B]` |
| --- | --- |
| `A` | `[1,0]` |
| `B` | `[0,1]` |
| `C` mới | `[0,0]` với chính sách `handle_unknown="ignore"` |

```python
import numpy as np
from sklearn.preprocessing import OneHotEncoder

train = np.array([["A"], ["B"], ["A"]])
val = np.array([["C"], ["B"]])

encoder = OneHotEncoder(handle_unknown="ignore")
encoder.fit(train)
print(encoder.categories_)       # [array(['A', 'B'], dtype='<U1')]
print(encoder.transform(val).toarray())
# [[0., 0.],
#  [0., 1.]]
```

Chính sách cho danh mục chưa thấy phải được chọn **trước khi kiểm thử**. Với nhiều danh mục, có thể dùng nhóm “khác”, hashing với hàm băm cố định hoặc embedding danh mục. Một danh mục mới **không được** làm thay đổi số chiều hoặc trật tự cột khi mô hình đã huấn luyện.

### 6.2. Ordinal, frequency và target encoding

- **Ordinal encoding** gán ID nguyên cho mỗi danh mục. Chỉ dùng như giá trị thứ bậc nếu danh mục thật sự có thứ tự; nếu không, mạng cần embedding hoặc cách biểu diễn không ngầm coi ID lớn hơn là “nhiều hơn”.
- **Frequency/count encoding** thay danh mục bằng tần suất/số lần xuất hiện **trong train**. Nếu tính từ cả dữ liệu test, có rò rỉ phân phối.
- **Target encoding** thay danh mục bằng thống kê nhãn train, chẳng hạn xác suất hỏng của từng loại máy. Đây là biến đổi **dùng nhãn**, nên cần kiểm soát rò rỉ nghiêm ngặt.

Giả sử một mã thiết bị chỉ xuất hiện đúng **một lần** trong train. Nếu mã hóa dòng đó bằng tỷ lệ nhãn của chính nhóm được tính từ toàn train, giá trị mã hóa có thể chính là nhãn 0 hoặc 1. Mô hình sẽ thấy một đặc trưng gần như chép lại mục tiêu. Để tạo **biểu diễn cho dữ liệu train**, thường cần **out-of-fold (OOF) target encoding** hoặc phương pháp *ordered encoding*:

1. Chia train thành các fold phù hợp với cấu trúc nhóm/thời gian.
2. Với mỗi fold trong train, tính thống kê mã hóa từ **các fold train còn lại**, rồi transform fold đang giữ ra.
3. Sau khi có các đặc trưng OOF để huấn luyện mô hình, fit một encoder trên **toàn bộ train** chỉ để transform validation/test và dữ liệu triển khai.
4. Danh mục mới sử dụng giá trị dự phòng đã định nghĩa từ train (ví dụ tỷ lệ nhãn toàn train có làm trơn).

Nếu đánh giá dựa trên nhiều máy hoặc thời gian, fold OOF cũng cần tôn trọng ranh giới máy/thời gian. Không dùng nhãn của validation hoặc test để tạo target encoding, kể cả chỉ “để thử xem”.

### 6.3. Mã hóa nhãn khác với mã hóa đặc trưng

Nhãn lớp như `xước`, `nứt`, `đạt` được ánh xạ thành ID `0,1,2` để tính loss. Cần lưu bảng ánh xạ nhất quán giữa huấn luyện và đánh giá. Việc tạo một ánh xạ nhãn bằng **quy tắc/ontology cố định** không có nghĩa là đã dùng nhãn test để fit mô hình; tuy nhiên không được khai thác phân bố nhãn test nhằm lựa chọn lớp, ngưỡng, trọng số hay đặc trưng.

Ví dụ trong PyTorch, `CrossEntropyLoss` cho phân loại \(K\) lớp thường nhận logits `[B,K]` và nhãn lớp dạng `torch.long` với giá trị trong khoảng \([0,K-1]\). Mã hóa sai nhãn hoặc thay thứ tự ánh xạ giữa train và test có thể tạo lỗi khó phát hiện.

## 7. Văn bản, ảnh, âm thanh, chuỗi thời gian và đồ thị

Nguyên tắc fit trên train áp dụng rộng hơn scaler cho dữ liệu dạng bảng:

| Miền dữ liệu | Thành phần **có học tham số** | Cách đúng |
| --- | --- | --- |
| **Ảnh** | Mean/std từng kênh; PCA màu; bộ lọc thống kê học từ ảnh | Ước lượng trên **ảnh train** sau khi xác định đơn vị ảnh/đối tượng; dùng lại cho val/test |
| **Âm thanh** | Mean/std log-mel hoặc đặc trưng âm học; từ điển âm thanh học được | Fit từ **bản ghi train**; các bản cắt từ cùng bản ghi không đi qua nhiều tập |
| **Văn bản** | Vocabulary; IDF trong TF-IDF; tokenizer huấn luyện từ corpus của bài toán | Chỉ fit từ **văn bản train**; dùng `<UNK>` hoặc xử lý subword cố định cho từ chưa biết |
| **Chuỗi thời gian** | Mean/std theo biến; trung vị điền khuyết; ngưỡng bất thường | Chỉ dùng lịch sử train hoặc dữ liệu được phép tại mỗi mốc dự đoán |
| **Đồ thị** | Scaler đặc trưng nút/cạnh; bộ mã hóa danh mục; cấu trúc học từ nhãn | Fit trên tập nút/cạnh/đồ thị train theo giao thức đã chọn |

### 7.1. Văn bản: vocabulary và TF-IDF

Với mô hình phân loại văn bản, cả **tập từ vựng** lẫn **inverse document frequency (IDF)** đều được tính từ corpus. Nếu đưa văn bản validation/test vào lúc `fit` bộ TF-IDF, mô hình đã biết trước một phần thống kê từ vựng của dữ liệu đánh giá.

```python
from sklearn.feature_extraction.text import TfidfVectorizer

train_texts = [
    "camera loi ket noi",
    "may in bi loi",
    "ket noi on dinh",
]
val_texts = ["camera hong ket noi"]

vectorizer = TfidfVectorizer()
X_train_text = vectorizer.fit_transform(train_texts)
X_val_text = vectorizer.transform(val_texts)

assert X_train_text.shape[1] == X_val_text.shape[1]
assert "hong" not in vectorizer.vocabulary_  # Chỉ xuất hiện trong val.
```

Với tokenizer đã được **tiền huấn luyện và đóng băng từ nguồn dữ liệu bên ngoài**, có thể sử dụng trực tiếp mà không fit lại trên train hiện tại. Cần ghi rõ tên, phiên bản tokenizer, cách padding/truncation, token đặc biệt và việc nó có dùng dữ liệu đánh giá của bài toán hay không. Một tokenizer *tự huấn luyện* trên corpus hiện tại vẫn phải tuân theo nguyên tắc train-only.

### 7.2. Ảnh: phép biến đổi cố định và augmentation

- Chuyển `uint8` sang `float32`, chia cho `255`, đổi `HWC → CHW` là những biến đổi theo quy tắc đã định.
- Tính trung bình và độ lệch chuẩn theo kênh RGB từ toàn dataset **trước khi chia tập** là sai; chỉ tính từ train, nếu tự ước lượng.
- Nếu dùng mô hình tiền huấn luyện yêu cầu thống kê chuẩn cố định của bộ dữ liệu nguồn, có thể dùng **bộ thống kê nguồn đã công bố**; đó là một thiết lập rõ ràng, không phải fit từ validation/test của bài toán hiện tại.
- Random crop, flip, color jitter, mixup/cutmix hoặc augmentation ngẫu nhiên thường chỉ dùng khi **huấn luyện**. Validation/test cần pipeline xác định được để so sánh công bằng, trừ khi giao thức yêu cầu test-time augmentation và báo cáo minh bạch.

Ví dụ: Nếu một ảnh sản phẩm được chụp 20 lần, tạo 100 ảnh tăng cường **trước khi chia train/test ngẫu nhiên** có thể khiến các biến thể cùng nguồn nằm ở cả hai tập. Cần chia theo **sản phẩm gốc trước**, sau đó tăng cường chỉ ảnh train.

### 7.3. Âm thanh: tránh rò rỉ bản ghi

Một bản thu dài có thể bị cắt thành nhiều đoạn 2 giây. Chia các đoạn ngẫu nhiên sẽ làm tiếng nền, micro, giọng nói và đặc trưng bản ghi xuất hiện ở cả train/test. Cần chia theo người nói hoặc bản ghi (tùy tác vụ) **trước khi cắt/biến đổi**.

Log-mel spectrogram với cấu hình `sample_rate`, `n_fft`, `hop_length` cố định là phép tính theo quy tắc. Nhưng **thống kê chuẩn hóa log-mel** và ngưỡng loại nhiễu học từ dữ liệu phải dùng train. Augmentation như thêm nhiễu hoặc che vùng thời gian–tần số (*SpecAugment*) thường chỉ dùng trong train.

### 7.4. Chuỗi thời gian: thứ tự thời gian quan trọng hơn vị trí hàng

Giả sử cần dự báo điện năng giờ kế tiếp dựa vào 24 giờ gần nhất. Ranh giới dữ liệu phải mô phỏng **thời điểm thực hiện dự báo**. Các phép tính kiểu `rolling().mean()` hoặc `shift()` phải bảo đảm không dùng giá trị tương lai:

```python
import pandas as pd

# df đã được sắp theo thời gian tăng dần và có cột "demand".
# Dự báo demand ở thời điểm t bằng dữ liệu trước t.
df["lag_1"] = df["demand"].shift(1)
df["mean_previous_24"] = df["demand"].shift(1).rolling(24).mean()
```

Đoạn mã tạo đặc trưng lịch sử, nhưng **chưa thay thế được giao thức chia tập theo thời gian**. Nếu dự báo nhiều bước tại một mốc cố định, không được dùng nhãn thật của những bước tương lai làm lag ở các bước tiếp theo, trừ khi thiết kế đánh giá giả định các quan sát đó đã được cập nhật theo chế độ dự báo cuốn chiếu.

Trong đánh giá cửa sổ trượt, các cửa sổ gần ranh giới có thể dùng chung quan sát. Cần xác định rõ các cửa sổ train/val/test, chân trời dự báo, khoảng cách an toàn nếu cần và tập thông tin thực sự được phép tại mỗi mốc.

### 7.5. Đồ thị: thống kê nút, cạnh và giả định transductive

Khi phân loại nút, có những bộ dữ liệu mà cấu trúc đồ thị đầy đủ cùng đặc trưng nút chưa gán nhãn được xem là **biết trước** (*transductive*). Điều đó không có nghĩa được phép dùng nhãn validation/test để fit các phép tiền xử lý có giám sát.

Nếu mục tiêu là suy luận trên **nút hoặc đồ thị hoàn toàn mới** (*inductive*), cần tránh đưa thông tin của các thực thể test vào scaler, encoder, chọn đặc trưng hay cấu trúc dùng để huấn luyện, trừ phần được giao thức cho phép. Với đồ thị giao dịch theo thời gian, cạnh tạo trong tương lai không được có mặt trong thông tin đầu vào tại thời điểm dự đoán.

## 8. Pipeline hoàn chỉnh bằng scikit-learn

Trong dữ liệu hỗn hợp, ta thường cần điền khuyết rồi chuẩn hóa số, điền khuyết rồi one-hot cho danh mục. **`Pipeline` + `ColumnTransformer`** giúp gắn những bước này với bộ phân loại để mọi lần fit chỉ chạy trên phần train được truyền vào.

Ví dụ sau tạo dữ liệu giả lập về nhiệt độ, rung và nhà máy của nhiều máy. Nó chia theo **ID máy** để dữ liệu của cùng một máy không xuất hiện ở nhiều tập. Mục đích là minh họa pipeline, không phải báo cáo chất lượng dự đoán lỗi máy ngoài đời.

```python
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# 1. Dữ liệu giả lập: 30 máy, mỗi máy 12 bản ghi.
rng = np.random.default_rng(11)
n_machines, records_per_machine = 30, 12
groups = np.repeat(np.arange(n_machines), records_per_machine)
n = groups.size

temperature = rng.normal(loc=35.0, scale=5.0, size=n)
vibration = rng.normal(size=n)
plant = np.asarray(["A", "B", "C"])[groups % 3]

logit = 0.16 * (temperature - 35.0) + 1.0 * vibration
prob = 1.0 / (1.0 + np.exp(-logit))
y = rng.binomial(1, prob)

# Thêm dữ liệu khuyết sau khi đã tạo nhãn giả lập.
temperature[rng.choice(n, size=12, replace=False)] = np.nan
X = pd.DataFrame({
    "temperature": temperature,
    "vibration": vibration,
    "plant": plant,
})

# 2. Chia train / validation / test theo ID máy.
outer = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
trainval_idx, test_idx = next(outer.split(X, y, groups))

inner = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=43)
tr_local, val_local = next(
    inner.split(
        X.iloc[trainval_idx],
        y[trainval_idx],
        groups[trainval_idx],
    )
)
train_idx = trainval_idx[tr_local]
val_idx = trainval_idx[val_local]

assert set(groups[train_idx]).isdisjoint(groups[val_idx])
assert set(groups[train_idx]).isdisjoint(groups[test_idx])
assert set(groups[val_idx]).isdisjoint(groups[test_idx])

# 3. Định nghĩa các phép biến đổi; chưa fit gì.
numeric = Pipeline([
    ("impute", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
])
categorical = Pipeline([
    ("impute", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])
preprocess = ColumnTransformer([
    ("numeric", numeric, ["temperature", "vibration"]),
    ("categorical", categorical, ["plant"]),
])

# 4. Nối preprocessing và mô hình thành một pipeline duy nhất.
model = Pipeline([
    ("preprocess", preprocess),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# 5. Toàn bộ fit (impute, scale, one-hot, classifier) chỉ dùng TRAIN.
model.fit(X.iloc[train_idx], y[train_idx])

# 6. Validation chỉ dùng predict/transform, không fit lại.
val_pred = model.predict(X.iloc[val_idx])
print("Validation accuracy:", accuracy_score(y[val_idx], val_pred))

# 7. Minh họa một đánh giá cuối sau khi mô hình đã cố định.
test_pred = model.predict(X.iloc[test_idx])
print("Test accuracy:", accuracy_score(y[test_idx], test_pred))

# Thống kê scaler đã học từ train, không phải từ val/test.
fitted_numeric = model.named_steps["preprocess"].named_transformers_["numeric"]
print("Train means:", fitted_numeric.named_steps["scale"].mean_)
```

**Vì sao ví dụ này tránh rò rỉ tiền xử lý?**

1. `GroupShuffleSplit` chia theo máy trước; cột `groups` dùng để chia, **không đưa ID máy vào đặc trưng**.
2. `SimpleImputer` học trung vị và giá trị phổ biến từ **train**.
3. `StandardScaler` học mean/std từ kết quả điền khuyết của **train**.
4. `OneHotEncoder` học danh mục từ **train** và xử lý giá trị mới bằng chính sách đã đặt.
5. Khi `model.predict(X_val)` hoặc `model.predict(X_test)`, pipeline dùng lại thống kê đã học; không gọi fit.

Với dữ liệu thật, cần chọn chỉ số phù hợp hơn accuracy khi lớp lỗi hiếm (ví dụ recall, precision, PR-AUC), cân nhắc chia theo thời gian nếu bài toán dự báo tương lai, và không lặp lại việc xem test để điều chỉnh mô hình. Nếu dùng `GridSearchCV` hoặc các phương pháp tìm siêu tham số, hãy truyền **cả pipeline** vào cross-validation để mỗi fold tự fit preprocessing trên phần train của fold; chọn splitter theo nhóm hoặc thời gian phù hợp.

## 9. Áp dụng nguyên tắc train-only trong PyTorch

Khác với nhiều API scikit-learn, PyTorch cho phép ta tự tính thống kê rồi đưa chúng vào `Dataset` hoặc hàm biến đổi. Vì vậy, trách nhiệm xác định **dữ liệu nào được dùng để tính tham số** thuộc về người thiết kế pipeline.

### 9.1. Tính và lưu thống kê từ train

```python
import torch
from torch.utils.data import DataLoader, TensorDataset

# Mỗi cột là một đặc trưng; ví dụ dữ liệu đã chia tập.
train_x = torch.tensor(
    [[10.0, 100.0],
     [20.0, 120.0],
     [30.0,  80.0]],
    dtype=torch.float32,
)
val_x = torch.tensor([[40.0, 110.0]], dtype=torch.float32)
test_x = torch.tensor([[50.0, 130.0]], dtype=torch.float32)

# Chỉ tính thống kê trên TRAIN.
train_mean = train_x.mean(dim=0)
train_std = train_x.std(dim=0, unbiased=False)
train_std = train_std.clamp_min(1e-6)

def transform(x):
    return (x - train_mean) / train_std

train_scaled = transform(train_x)
val_scaled = transform(val_x)
test_scaled = transform(test_x)

print("Mean from train:", train_mean)
print("Validation scaled:", val_scaled)

# DataLoader đọc đầu vào đã chuẩn hóa cùng nhãn từ train.
train_y = torch.tensor([0, 1, 0], dtype=torch.long)
loader = DataLoader(
    TensorDataset(train_scaled, train_y),
    batch_size=2,
    shuffle=True,
)
for x_batch, y_batch in loader:
    assert x_batch.shape[0] == y_batch.shape[0]
```

Đoạn mã trên minh họa không có giá trị thiếu. Khi có `NaN`, cần tính mean/std có xử lý giá trị thiếu bằng chính sách cố định, điền khuyết dựa trên train rồi mới tính thống kê scaler. Đối với tập lớn, có thể ước lượng mean/variance trên **các batch train** bằng thuật toán streaming ổn định số; không cần nạp toàn bộ train vào RAM.

### 9.2. Đưa thống kê vào mô hình hoặc checkpoint

Một lựa chọn là đóng gói mean/std vào một module:

```python
import torch
from torch import nn

class TrainOnlyNormalize(nn.Module):
    def __init__(self, mean: torch.Tensor, std: torch.Tensor):
        super().__init__()
        self.register_buffer("mean", mean.detach().clone())
        self.register_buffer("std", std.detach().clone().clamp_min(1e-6))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return (x - self.mean) / self.std

normalizer = TrainOnlyNormalize(train_mean, train_std)
normalizer.eval()
assert normalizer(val_x).shape == val_x.shape
```

`register_buffer` cho phép lưu thống kê trong `state_dict` và chuyển chúng theo `model.to(device)`. Điều này giảm nguy cơ môi trường triển khai dùng nhầm mean/std khác với huấn luyện. Đối với bộ tiền xử lý bên ngoài PyTorch như tokenizer hoặc one-hot encoder, cần lưu **artifact** tương ứng cùng phiên bản mô hình.

### 9.3. BatchNorm và augmentation cũng phải theo chế độ train/eval

**Batch normalization** sử dụng thống kê minibatch khi huấn luyện và thông thường duy trì running mean/variance. Khi đánh giá, gọi `model.eval()` để sử dụng các running statistics đã học trong quá trình train, thay vì cập nhật chúng bằng minibatch validation/test.

```python
model.train()  # Huấn luyện: Dropout/BatchNorm ở chế độ train.
# Forward, loss, backward, optimizer.step() trên TRAIN.

model.eval()   # Đánh giá: sử dụng hành vi eval của từng lớp.
with torch.inference_mode():
    # Chỉ dự đoán trên validation hoặc test.
    pass
```

`torch.inference_mode()` ngăn ghi đồ thị autograd cho dự đoán, **không thay thế `model.eval()`**. Hai lệnh có vai trò khác nhau.

Nếu dùng augmentation ngẫu nhiên trong `Dataset`, chỉ bật ở `train_dataset`; `val_dataset` và `test_dataset` sử dụng cùng phép chuẩn hóa cố định nhưng không có augmentation huấn luyện. Nếu tính thống kê chuẩn hóa cho ảnh/âm thanh, thường nên tính từ dữ liệu train **trước các augmentation ngẫu nhiên** để kết quả ổn định và có thể tái lập, trừ khi phương pháp thực nghiệm định nghĩa rõ mục tiêu khác.

## 10. Pipeline huấn luyện, đánh giá và triển khai phải nhất quán

### 10.1. Lưu cả thông số tiền xử lý

Một mô hình đã huấn luyện chỉ có trọng số mạng vẫn có thể dự đoán sai khi triển khai nếu bộ tiền xử lý thay đổi. Những thành phần cần quản lý phiên bản có thể bao gồm:

- Thứ tự và tên cột, đơn vị đo, kiểu dữ liệu, xử lý `NaN` và ngoại lai.
- Trung bình, độ lệch chuẩn, min/max, trung vị/mode, bảng danh mục và chính sách `unknown`.
- Tokenizer, vocabulary, token đặc biệt, chiều dài tối đa và padding/truncation.
- Cấu hình resample/STFT/log-mel, kênh ảnh và cách scale pixel.
- Ánh xạ nhãn, thứ tự class, ngưỡng dự đoán được chọn trên validation.
- Phiên bản dữ liệu train, ranh giới chia tập, seed, phiên bản thư viện và cấu hình mô hình.

Trong phục vụ mô hình, gọi:

```text
Đầu vào mới
   → kiểm tra schema / đơn vị / giá trị thiếu
   → transform bằng tham số train đã lưu
   → mô hình với trọng số đã lưu
   → giải mã đầu ra bằng bảng nhãn đã lưu
   → kết quả, cảnh báo dữ liệu bất thường
```

Không được viết mã “fit scaler khi khởi động server” bằng một batch yêu cầu người dùng đầu tiên. Tham số phải được nạp từ artifact huấn luyện. Khi có drift, cần đánh giá và huấn luyện lại theo quy trình có phiên bản thay vì âm thầm cập nhật thống kê ngay trong pipeline đang phục vụ.

### 10.2. So sánh mô hình trên cùng giao thức

Nếu so sánh CNN với Vision Transformer, LSTM với Transformer thời gian, hoặc các phương pháp tối ưu, mọi mô hình phải có **cách chia tập, đầu vào có sẵn, chỉ số đánh giá và quy tắc fit tiền xử lý phù hợp và minh bạch**. Có thể có hai thiết lập preprocessing khác nhau nếu đó chính là biến thí nghiệm, nhưng phải nêu rõ khác biệt và đảm bảo không mô hình nào được dùng thông tin đánh giá khi fit.

Một kết quả đáng tin cần phân biệt:

1. **Chất lượng mô hình:** metric trên test độc lập, phân tích lỗi theo nhóm.
2. **Chất lượng xác suất:** log loss, calibration, ngưỡng dự đoán nếu có.
3. **Chi phí pipeline:** thời gian tiền xử lý, truyền dữ liệu, huấn luyện, suy luận, bộ nhớ và độ trễ.
4. **Khả năng tái lập:** cùng phiên bản biến đổi, thống kê và trọng số tạo cùng đầu ra cho cùng đầu vào.

### 10.3. Đánh giá rò rỉ bằng các câu hỏi kiểm toán

| Hạng mục | Câu hỏi phải trả lời được |
| --- | --- |
| Thời điểm chia tập | Đã chia trước khi fit/augment/chọn đặc trưng chưa? |
| Đơn vị độc lập | Có cùng người, máy, sản phẩm, phiên ghi hoặc tài liệu gốc ở nhiều tập không? |
| Scaler/imputer | `mean_`, `scale_`, `statistics_` được học từ hàng nào? |
| Encoder/vocabulary | Danh mục, từ vựng, IDF, token có nhận dữ liệu val/test khi fit không? |
| Dùng nhãn | Target encoding/feature selection/oversampling có dùng nhãn ngoài train không? |
| Thời gian | Mỗi đặc trưng có thực sự tồn tại tại mốc dự đoán không? |
| Cross-validation | Mỗi fold có fit lại toàn bộ pipeline trên train của fold không? |
| Đánh giá | Ngưỡng được chọn bằng validation, test chỉ dùng cuối cùng? |
| Triển khai | Có nạp cùng bộ tiền xử lý đã lưu hay tự học lại trên yêu cầu mới? |

Đừng quên các nguy cơ ngoài scaler: **SMOTE hoặc oversampling trước khi chia** có thể tạo bản sao gần tương tự giữa tập train/test; việc chọn feature theo toàn dữ liệu dùng nhãn test; việc sinh mẫu từ một ảnh/bản thu gốc trước chia gây trùng nguồn; đặc trưng được ghi nhận sau kết quả dự đoán có thể là *target leakage* dù được mã hóa đúng quy tắc.

## 11. Thực hành tính tay và phát hiện lỗi

### Bài 1 — Chuẩn hóa train-only

Một biến có train \([2,4,6]\), validation \([8]\), test \([10]\). Dùng z-score với độ lệch chuẩn **population** trên train. Hãy tính \(\mu_{\mathrm{train}}\), \(\sigma_{\mathrm{train}}\), giá trị chuẩn hóa của validation và test. Giải thích vì sao test có thể nhận z-score lớn hơn 1.

### Bài 2 — Min–max và danh mục mới

Train chứa độ tuổi \([20,30,40]\), validation có \([50]\). Train cũng có danh mục `A,B`, trong khi validation có `C`. Nếu dùng min–max và one-hot với `handle_unknown="ignore"`, kết quả của 50 và C là gì? Có nên refit bộ mã hóa trên validation để tránh vector toàn 0?

### Bài 3 — Pipeline lỗi

Xem đoạn sau:

```python
scaler = StandardScaler()
X_all_scaled = scaler.fit_transform(X_all)
X_train, X_test, y_train, y_test = train_test_split(
    X_all_scaled, y_all, test_size=0.2, random_state=42
)
model.fit(X_train, y_train)
```

Hãy xác định điểm rò rỉ, viết lại thứ tự đúng và nêu cách dùng `Pipeline` khi cần cross-validation.

### Bài 4 — Target encoding

Một danh mục `MACHINE_17` có một hàng duy nhất trong train với nhãn lỗi \(1\). Nếu target encoder dùng trung bình nhãn từ toàn train để mã hóa chính hàng này, mã hóa nhận giá trị gì? Vì sao OOF encoding an toàn hơn?

### Bài 5 — Chuỗi thời gian

Mô hình dự báo lượng điện từ 08:00 cho khoảng 09:00–12:00. Một nhóm tính “trung bình ngày” từ số đo 00:00–23:00 của cùng ngày, rồi dùng làm đặc trưng tại 08:00. Vấn đề là gì? Hãy đề xuất đặc trưng thay thế hợp lệ.

### Bài 6 — Bình thường hóa trong mô hình học sâu

Một mạng CNN có `BatchNorm2d`. Khi đánh giá validation, nhóm chạy `torch.no_grad()` nhưng quên gọi `model.eval()`. Có nguy cơ nào? Hai lệnh này có thay thế nhau được không?

### Đáp án và hướng tự đối chiếu

**Bài 1.** \(\mu_{\mathrm{train}}=4\), \(\sigma_{\mathrm{train}}=\sqrt{8/3}\approx1{,}6330\). Validation \(8\) có z-score \((8-4)/1{,}6330\approx2{,}4495\); test \(10\) có z-score \((10-4)/1{,}6330\approx3{,}6742\). Tập mới có giá trị ngoài miền train nên hoàn toàn có thể nằm ngoài khoảng z-score của train; không refit để ép về gần 0.

**Bài 2.** Với min/max train 20/40, \(50\mapsto(50-20)/(40-20)=1{,}5\). One-hot trên \([A,B]\) cho `C` là `[0,0]` theo chính sách đã chọn. Không refit validation; cần kiểm tra tỷ lệ unknown khi triển khai và có thể thiết kế chiến lược xử lý danh mục mới từ trước.

**Bài 3.** Rò rỉ nằm tại `scaler.fit_transform(X_all)` **trước khi chia tập**. Đúng là chia dữ liệu thô, fit scaler trên `X_train`, transform `X_train` và `X_test` bằng cùng scaler. Với cross-validation, đặt scaler và mô hình trong **cùng một `Pipeline`** để từng fold fit lại trên train tương ứng.

**Bài 4.** Trung bình nhãn của danh mục một mẫu là **1**, tức mã hóa đã chứa trực tiếp nhãn cần dự đoán. OOF encoding cho hàng đó chỉ dùng thống kê từ các fold khác; với danh mục chưa xuất hiện trong các fold còn lại, áp dụng prior/mức trung bình toàn phần tương ứng từ phần train của fold với làm trơn, tránh xem nhãn của hàng đang được mã hóa.

**Bài 5.** Trung bình 00:00–23:00 dùng số đo **sau 08:00**, vì thế không thể biết lúc ra dự báo, dẫn đến look-ahead leakage. Có thể dùng trung bình 24 giờ **đã quan sát trước 08:00**, giá trị giờ trước, cùng giờ của các ngày trước hoặc dự báo thời tiết được phát hành trước 08:00.

**Bài 6.** `torch.no_grad()` chỉ tắt ghi đồ thị gradient; nếu mô hình vẫn ở chế độ train, BatchNorm có thể sử dụng thống kê minibatch validation và **cập nhật running statistics**, khiến đánh giá phụ thuộc batch và làm ô nhiễm trạng thái mô hình. Cần `model.eval()` và `with torch.inference_mode():` (hoặc `no_grad()`) cho đánh giá; chúng phục vụ các mục đích khác nhau.

---

**Nguyên tắc cần nhớ:** Chia dữ liệu đúng theo bài toán trước, **fit mọi tham số tiền xử lý trên train**, dùng chính bộ tham số đó để **transform validation/test**, và lưu bộ tiền xử lý cùng với mô hình khi triển khai. Một pipeline đáng tin không chỉ tạo đầu vào đúng hình dạng; nó còn bảo đảm mỗi dự đoán sử dụng **đúng thông tin mà hệ thống có thể biết ở thời điểm đó**, nhờ vậy các so sánh kiến trúc và kết quả thực nghiệm học sâu mới có giá trị.
