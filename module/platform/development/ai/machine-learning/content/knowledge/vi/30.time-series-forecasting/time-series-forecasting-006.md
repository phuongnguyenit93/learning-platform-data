# Chia dữ liệu bằng rolling-origin hoặc expanding-window validation

## Mục tiêu học tập

Trong bài toán dự báo, thứ tự thời gian quyết định thông tin nào có thể được dùng tại thời điểm dự đoán. Nếu xáo trộn dữ liệu như bài toán phân loại thông thường, mô hình có thể học từ tương lai rồi được đánh giá trên quá khứ. Kết quả khi đó quá lạc quan và không phản ánh cách mô hình vận hành thật.

Rolling-origin validation đánh giá mô hình tại nhiều thời điểm dự báo khác nhau. Ở mỗi lần đánh giá, mô hình chỉ được huấn luyện bằng dữ liệu đã có trước forecast origin, sau đó dự báo một khoảng thời gian tương lai. Expanding-window và sliding-window là hai cách chọn phần dữ liệu lịch sử dùng để huấn luyện.

Sau bài học, bạn có thể:

1. Giải thích vì sao random train/test split thường không phù hợp với dự báo chuỗi thời gian.
2. Xác định forecast origin, forecast horizon, training window và validation window.
3. Phân biệt expanding-window, sliding-window và rolling-origin evaluation.
4. Thiết kế nhiều fold theo thời gian với horizon và bước dịch phù hợp.
5. Sử dụng TimeSeriesSplit của scikit-learn và tự tạo các split theo forecast origin.
6. Chọn gap/embargo khi nhãn hoặc cửa sổ thông tin có thể chồng lấn.
7. Ngăn leakage trong preprocessing, feature engineering, tuning và dữ liệu ngoại sinh.
8. Phân biệt đánh giá rolling one-step-ahead với dự báo nhiều bước tại một forecast origin cố định.
9. Tổng hợp MAE, RMSE và metric theo từng horizon để so sánh mô hình.
10. Xây dựng backtest phù hợp cho chuỗi đơn biến, nhiều chuỗi và dữ liệu panel.

Bài thuộc chương **Chuỗi thời gian** trong module **AI_MACHINE_LEARNING**. Mục tiêu của chương là chuyển dữ liệu có thứ tự thời gian thành bài toán dự báo, suy luận hoặc phân tích. Chia dữ liệu đúng thời gian là điều kiện để đánh giá khả năng khái quát hóa: mô hình chỉ được dùng những thông tin thực sự sẵn có tại thời điểm tạo dự báo.

## 1. Vì sao không nên chia ngẫu nhiên?

Trong supervised learning thông thường, ta thường xáo trộn mẫu rồi chia train/test. Cách này giả định các quan sát có thể hoán đổi tương đối tự do. Với chuỗi thời gian, giả định đó thường sai.

Ví dụ, ta muốn dự báo doanh thu tháng 1/2026. Nếu train chứa dữ liệu tháng 2/2026, mô hình đã được tiếp cận thông tin xảy ra sau thời điểm dự báo. Nó có thể học xu hướng, mùa vụ hoặc biến động mà hệ thống thực tế chưa thể biết.

Random split còn có thể khiến các cửa sổ lag gần nhau xuất hiện ở cả train và test. Hai mẫu gần như trùng phần lớn lịch sử; kết quả đánh giá vì vậy có thể không phản ánh việc dự báo ở một giai đoạn tương lai độc lập.

### 1.1. Ví dụ rò rỉ thời gian

Giả sử chuỗi doanh thu tháng có 60 quan sát từ tháng 1/2021 đến tháng 12/2025. Ta muốn mô phỏng việc triển khai từ tháng 1/2025:

- Train hợp lệ: dữ liệu đến hết tháng 12/2024.
- Test: các tháng trong năm 2025.
- Không được dùng doanh thu năm 2025 để fit scaler, chọn đặc trưng, ước lượng mùa vụ hoặc chọn siêu tham số trước khi đánh giá.

Nếu xáo trộn 60 tháng rồi chia 80/20, một số tháng năm 2025 có thể vào train trong khi các tháng năm 2024 lại vào test. Đó không phải kịch bản dự báo tương lai.

### 1.2. Nguyên tắc chia theo thời gian

Với mọi forecast origin:

1. Chỉ dùng dữ liệu có timestamp không muộn hơn thời điểm thông tin thực sự sẵn có.
2. Huấn luyện và fit preprocessing trên phần lịch sử.
3. Tạo dự báo cho horizon tương lai đã xác định.
4. So sánh với giá trị thực khi các giá trị đó đã được ghi nhận.
5. Dịch forecast origin về phía trước và lặp lại.

Không chỉ target mà cả feature, metadata, biến ngoại sinh và quy trình tiền xử lý cũng phải tuân thủ thời điểm sẵn có.

## 2. Các khái niệm cần thống nhất

### 2.1. Forecast origin

Forecast origin là thời điểm mô hình đưa ra dự báo. Ký hiệu origin t:

\[
\mathcal{I}_t
\]

là tập thông tin thực sự có thể truy cập tại thời điểm t. Một dự báo hợp lệ phải là hàm của thông tin này:

\[
\hat y_{t+h\mid t}=f_h(\mathcal{I}_t).
\]

Ký hiệu h là forecast horizon. Với dự báo 24 giờ tới, h có thể chạy từ 1 đến 24 nếu tạo cả đường dự báo nhiều bước.

Quy ước “thông tin có tại t” cần rõ ràng. Nếu dự báo được tạo sau khi đã nhận giá trị y_t, y_t có thể dùng làm lag gần nhất. Nếu dự báo được tạo trước khi kỳ t kết thúc, y_t chưa có và không được dùng.

### 2.2. Forecast horizon

Forecast horizon là khoảng cách từ origin đến thời điểm cần dự báo:

- h=1: dự báo kỳ tiếp theo.
- h=7: dự báo trước 7 bước.
- h=24: dự báo trước 24 giờ nếu dữ liệu theo giờ.
- H=24: dự báo toàn bộ 24 bước tiếp theo, từ 1 đến 24.

Phân biệt một horizon cố định với một dải horizon. Mô hình tốt ở bước kế tiếp chưa chắc tốt ở bước thứ 24.

### 2.3. Training window

Training window là phần lịch sử dùng để fit mô hình ở một origin:

- Expanding window: bắt đầu từ đầu dữ liệu và mở rộng dần.
- Sliding window: giữ độ dài lịch sử cố định, dịch cửa sổ theo thời gian.

### 2.4. Validation/test window

Validation window là khoảng tương lai được dùng để chọn mô hình hoặc siêu tham số. Test window cuối cùng nên được giữ riêng để ước lượng hiệu năng sau khi đã hoàn tất lựa chọn.

Trong rolling-origin, mỗi fold có một training window và một validation window nằm sau nó. Các validation window có thể không chồng lấn hoặc chồng lấn tùy thiết kế.

## 3. Rolling-origin evaluation

Rolling-origin evaluation lặp việc huấn luyện và dự báo ở nhiều origin theo thứ tự thời gian. Thay vì chỉ đánh giá một điểm cắt, ta thu được nhiều phép thử mô phỏng các thời điểm triển khai khác nhau.

Giả sử dữ liệu có thứ tự:

\[
y_1,y_2,\ldots,y_T.
\]

Với horizon H và các origin t_1,t_2,...,t_K:

\[
\text{Train}_k=\{y_1,\ldots,y_{t_k}\}
\]

\[
\text{Validation}_k=
\{y_{t_k+1},\ldots,y_{t_k+H}\}.
\]

Mỗi lần:

1. Fit mô hình trên Train_k.
2. Dự báo H bước tiếp theo.
3. Lưu dự báo và giá trị thực.
4. Chuyển origin sang thời điểm sau.

### 3.1. Minh họa expanding-window

<escape>
Origin 1: [--------- TRAIN ---------] [-- VALIDATION --]
Origin 2: [------------- TRAIN -------------] [-- VALIDATION --]
Origin 3: [------------------- TRAIN -------------------] [-- VALIDATION --]
                                      thời gian →
</escape>

Training window giữ điểm bắt đầu và mở rộng khi có thêm dữ liệu. Cách này phù hợp khi dữ liệu cũ vẫn hữu ích và quá trình sinh dữ liệu không thay đổi quá mạnh.

### 3.2. Minh họa sliding-window

<escape>
Origin 1: [------ TRAIN ------] [-- VALIDATION --]
Origin 2:       [------ TRAIN ------] [-- VALIDATION --]
Origin 3:             [------ TRAIN ------] [-- VALIDATION --]
                                      thời gian →
</escape>

Độ dài train giữ cố định; dữ liệu cũ lần lượt rời cửa sổ. Cách này hữu ích khi dữ liệu gần đây phản ánh chế độ hiện tại tốt hơn lịch sử xa, chẳng hạn nhu cầu thay đổi nhanh hoặc thị trường có drift.

### 3.3. Rolling-origin và expanding-window có giống nhau?

Rolling-origin mô tả cách đánh giá tại nhiều forecast origin. Expanding-window và sliding-window mô tả cách chọn dữ liệu train ở mỗi origin.

Vì vậy:

- Có thể dùng rolling-origin với expanding-window.
- Có thể dùng rolling-origin với sliding-window.
- Có thể dùng nhiều origin nhưng mỗi origin dùng một cửa sổ train khác nhau theo quy tắc đã định.

Không nên dùng hai thuật ngữ này như thể chúng đồng nghĩa.

## 4. Expanding-window validation

### 4.1. Cách hoạt động

Với điểm bắt đầu train cố định, mỗi fold bổ sung dữ liệu quá khứ mới vào tập huấn luyện:

| Fold | Train | Validation |
| --- | --- | --- |
| 1 | 1–100 | 101–120 |
| 2 | 1–120 | 121–140 |
| 3 | 1–140 | 141–160 |
| 4 | 1–160 | 161–180 |

Các con số chỉ minh họa; độ dài cần chọn theo tần suất, horizon và lượng dữ liệu.

### 4.2. Ưu điểm

- Dùng được nhiều dữ liệu lịch sử khi huấn luyện.
- Thường có phương sai ước lượng thấp hơn khi dữ liệu cũ vẫn còn phù hợp.
- Mô phỏng hệ thống được cập nhật bằng toàn bộ dữ liệu mới đã quan sát.
- Dễ diễn giải và triển khai với TimeSeriesSplit.

### 4.3. Hạn chế

- Chi phí fit tăng khi train ngày càng lớn.
- Dữ liệu cũ có thể không còn đại diện cho chế độ hiện tại.
- Nếu có concept drift hoặc structural break, lịch sử xa có thể làm mô hình chậm thích nghi.

Expanding-window thường phù hợp khi cơ chế sinh dữ liệu tương đối ổn định và dữ liệu lịch sử vẫn có giá trị.

## 5. Sliding-window validation

### 5.1. Cách hoạt động

Sliding-window giữ kích thước train cố định:

| Fold | Train | Validation |
| --- | --- | --- |
| 1 | 1–100 | 101–120 |
| 2 | 21–120 | 121–140 |
| 3 | 41–140 | 141–160 |
| 4 | 61–160 | 161–180 |

Trong ví dụ, mỗi fold dùng 100 quan sát gần nhất và validation dài 20 quan sát.

### 5.2. Ưu điểm

- Tập trung vào chế độ gần hiện tại.
- Giới hạn chi phí và bộ nhớ huấn luyện.
- Có thể thích nghi nhanh hơn với drift khi dữ liệu cũ mất liên quan.

### 5.3. Hạn chế

- Bỏ đi dữ liệu lịch sử có thể còn hữu ích.
- Cửa sổ quá ngắn làm ước lượng thiếu ổn định.
- Có thể bỏ mất mùa vụ dài nếu cửa sổ không bao phủ đủ chu kỳ.

Ví dụ, nếu chuỗi có mùa vụ năm, cửa sổ train chỉ dài ba tháng sẽ không đủ để học mẫu mùa vụ đó. Cửa sổ phải bao phủ số chu kỳ cần thiết và đủ quan sát để fit mô hình.

## 6. Chọn horizon, số fold và bước dịch

Thiết kế backtest cần phản ánh cách dự báo sẽ được sử dụng.

### 6.1. Độ dài validation

Nếu sản phẩm cần dự báo 24 giờ tới, validation có thể dài 24 bước. Nếu cần dự báo nhu cầu 12 tuần, horizon cần phản ánh 12 tuần đó.

Không nên chọn test_size chỉ vì thư viện có giá trị mặc định. Hãy căn cứ:

- Forecast horizon thực tế.
- Tần suất dữ liệu.
- Số chu kỳ mùa vụ cần kiểm tra.
- Tần suất mô hình được retrain.
- Độ dài lịch sử sẵn có.

### 6.2. Bước dịch origin

Step size là số quan sát dịch giữa hai origin:

- Step=H: các validation block không chồng lấn.
- Step=1: mỗi origin dịch một bước, các validation block chồng lấn nhiều.
- 1<Step<H: chồng lấn một phần.

Step nhỏ tạo nhiều phép đánh giá nhưng tăng chi phí và khiến các lỗi giữa các fold phụ thuộc nhau. Step lớn giảm chi phí và tạo các giai đoạn test tách biệt hơn, nhưng có thể bỏ qua biến động ở giữa.

### 6.3. Số fold

Số fold phụ thuộc:

- Độ dài chuỗi.
- Kích thước train tối thiểu.
- Horizon và step.
- Cửa sổ expanding hay sliding.
- Chi phí huấn luyện.

Không có một số fold đúng cho mọi bài toán. Nên có đủ origin để quan sát nhiều giai đoạn, nhưng không tạo quá nhiều fold gần như trùng lặp rồi coi chúng là bằng chứng độc lập.

### 6.4. Kiểm tra mùa vụ trong các fold

Nếu chuỗi có chu kỳ tuần, tháng hoặc năm, mỗi validation window nên đủ dài để kiểm tra hành vi cần dự báo. Training window cũng cần đủ lịch sử để mô hình nhận diện các chu kỳ.

Với dữ liệu tháng có mùa vụ 12 tháng, train chỉ có 8 tháng không thể cung cấp một chu kỳ đầy đủ. Với dữ liệu giờ có chu kỳ ngày và tuần, cần xem xét cả 24 và 168 lag hoặc các đặc trưng lịch tương ứng.

## 7. Gap, embargo và nhãn chồng lấn

Gap là khoảng quan sát bị bỏ giữa phần train và validation. Nó giúp ngăn thông tin ở ranh giới hai tập bị chồng lấn trong một số cách tạo nhãn hoặc đặc trưng.

### 7.1. Khi nào cần gap?

Gap có thể cần khi:

- Nhãn của một mẫu được xác định bằng một cửa sổ tương lai kéo dài nhiều bước.
- Các sample được tạo từ cửa sổ thời gian chồng lấn và nhãn train có thể sử dụng giá trị nằm trong validation period.
- Dữ liệu có độ trễ công bố: tại origin, một số quan sát gần nhất chưa được ghi nhận.
- Muốn áp dụng embargo để giảm phụ thuộc do thông tin ở ranh giới.

Không phải cứ dùng lag feature là phải đặt gap. Nếu mỗi mẫu dự báo y_t từ dữ liệu đến t−1, train kết thúc trước validation và mọi feature chỉ dùng quá khứ, gap bằng 0 có thể hợp lệ.

### 7.2. Gap phụ thuộc cách định nghĩa sample

Giả sử mỗi dòng có origin t và target là y_(t+h). Nếu validation bắt đầu tại origin s và chỉ dữ liệu đến s−1 được phép dùng để huấn luyện, cần loại các dòng train có nhãn chạm vào hoặc vượt quá mốc s. Trong quy ước này, gap có thể cần ít nhất h mẫu trước validation; nếu origin được xác định sau khi đã quan sát y_s, số mẫu cần purge có thể khác một bước.

Vì vậy, không chọn gap theo một công thức máy móc. Hãy viết rõ:

1. Timestamp của feature.
2. Timestamp của target/label.
3. Thời điểm label thực sự sẵn có.
4. Thời điểm tạo dự báo trong validation.

Sau đó purge mọi sample train có label hoặc thông tin vượt qua ranh giới thông tin cho phép.

### 7.3. Gap trong TimeSeriesSplit

Tham số gap của TimeSeriesSplit là số mẫu nằm giữa cuối train và đầu test bị loại khỏi train. Nó được tính theo số dòng, không tự hiểu thời lượng timestamp. Nếu dữ liệu không đều hoặc nhiều chuỗi có lịch khác nhau, cần tạo split theo thời gian thực tế.

### 7.4. Embargo và purging

Trong một số bài toán tài chính hoặc nhãn có cửa sổ kết quả chồng lấn, chỉ chia theo timestamp chưa đủ. Purging loại các mẫu train có khoảng thời gian label chồng lấn với validation/test; embargo loại thêm một vùng thời gian sau ranh giới để giảm rò rỉ do phụ thuộc gần.

Đây là thiết kế chuyên biệt cho cấu trúc nhãn và thời điểm thông tin, không nên thêm embargo tùy ý vì sẽ làm giảm dữ liệu train.

## 8. TimeSeriesSplit trong scikit-learn

TimeSeriesSplit tạo các fold theo thứ tự chỉ số, với train nằm trước test. Những tham số thường dùng:

| Tham số | Ý nghĩa |
| --- | --- |
| n_splits | Số lần chia |
| test_size | Số mẫu trong mỗi test block |
| max_train_size | Giới hạn kích thước train; dùng để tạo cửa sổ trượt |
| gap | Số mẫu bỏ giữa train và test |

Nếu max_train_size không đặt, training set thường mở rộng theo các fold. Nếu đặt max_train_size, train được giới hạn số mẫu gần nhất.

TimeSeriesSplit giả định các mẫu đã được sắp theo thời gian và có khoảng cách thời gian tương đương nếu muốn so sánh các fold theo cùng một khoảng thời lượng. Nếu timestamp không đều, test_size=24 chỉ có nghĩa 24 dòng, không nhất thiết là 24 giờ; khi đó nên tạo split theo timestamp.

### 8.1. Ví dụ expanding-window

```python
import numpy as np
from sklearn.model_selection import TimeSeriesSplit

# X và y đã được sắp xếp theo timestamp tăng dần.
# Mỗi dòng là một forecast origin có feature chỉ dùng dữ liệu quá khứ.
X = np.arange(30).reshape(-1, 1)
y = np.arange(30)

cv = TimeSeriesSplit(
    n_splits=4,
    test_size=4,
    gap=0,
)

for fold, (train_idx, valid_idx) in enumerate(cv.split(X), start=1):
    print(
        f"Fold {fold}: "
        f"train={train_idx[0]}..{train_idx[-1]}, "
        f"valid={valid_idx[0]}..{valid_idx[-1]}"
    )
```

Với 30 mẫu, test_size=4 và n_splits=4, mỗi validation block có 4 mẫu; phần train mở rộng qua các fold. gap=0 chỉ hợp lệ nếu cách tạo feature/label bảo đảm không có thông tin tương lai vượt ranh giới.

### 8.2. Ví dụ sliding-window

```python
from sklearn.model_selection import TimeSeriesSplit

sliding_cv = TimeSeriesSplit(
    n_splits=4,
    test_size=4,
    max_train_size=12,
    gap=0,
)

for fold, (train_idx, valid_idx) in enumerate(
    sliding_cv.split(X),
    start=1,
):
    print(
        f"Fold {fold}: "
        f"train={train_idx[0]}..{train_idx[-1]} "
        f"({len(train_idx)} mẫu), "
        f"valid={valid_idx[0]}..{valid_idx[-1]}"
    )
```

max_train_size=12 giữ tối đa 12 mẫu gần nhất cho mỗi lần fit. Khi dùng dữ liệu theo thời gian, cần chắc chắn các dòng đã được sắp xếp và cách nhau theo tần suất dự kiến; TimeSeriesSplit không tự kiểm tra timestamp.

### 8.3. Fit preprocessing bên trong từng fold

Scaler, imputer, feature selection và các bước học tham số từ dữ liệu phải được fit riêng trên train. Pipeline của scikit-learn giúp thực hiện quy tắc này:

```python
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import TimeSeriesSplit

# X chứa các feature nhân quả đã được tạo trước theo đúng timestamp.
# y có cùng thứ tự dòng với X; ví dụ này đánh giá rolling one-step-ahead.
# X và y là NumPy array; mỗi hàng validation được dự báo từ lịch sử đã có
# tại forecast origin của hàng đó.
cv = TimeSeriesSplit(
    n_splits=5,
    test_size=12,
    gap=0,
)

fold_results = []

for fold, (train_idx, valid_idx) in enumerate(cv.split(X), start=1):
    model = make_pipeline(
        StandardScaler(),
        Ridge(alpha=1.0),
    )

    model.fit(X[train_idx], y[train_idx])
    predictions = model.predict(X[valid_idx])

    mae = mean_absolute_error(y[valid_idx], predictions)
    rmse = np.sqrt(mean_squared_error(y[valid_idx], predictions))

    fold_results.append({
        "fold": fold,
        "mae": mae,
        "rmse": rmse,
        "n_train": len(train_idx),
        "n_valid": len(valid_idx),
    })

for result in fold_results:
    print(result)

print(
    "Mean MAE:",
    np.mean([row["mae"] for row in fold_results]),
)
```

Pipeline bảo đảm StandardScaler chỉ học mean/scale từ train trong từng fold. Nó không tự sửa lỗi nếu X đã chứa feature rò rỉ tương lai; feature engineering cũng phải được thiết kế theo thời gian. Trong ví dụ, X và y được giả định là NumPy array cùng thứ tự dòng.

Vì mỗi hàng validation có thể sử dụng lag từ các quan sát thực đã xuất hiện trước hàng đó, ví dụ này mô phỏng dự báo rolling one-step. Không dùng trực tiếp cách tạo X này để đánh giá fixed-origin multi-step nếu các lag ở giữa validation lấy từ giá trị thực chưa được biết tại origin.

## 9. Tự tạo rolling-origin splits

TimeSeriesSplit phù hợp với chuỗi có thứ tự chỉ số đều đặn. Khi cần kiểm soát rõ min_train_size, horizon, step, gap và sliding window, có thể viết hàm sinh split.

### 9.1. Hàm sinh expanding/sliding folds

```python
import numpy as np


def rolling_origin_splits(
    n_samples,
    min_train_size,
    horizon,
    step=None,
    max_train_size=None,
    gap=0,
):
    if step is None:
        step = horizon
    if min_train_size <= 0 or horizon <= 0 or step <= 0 or gap < 0:
        raise ValueError("Kích thước train, horizon, step và gap không hợp lệ.")
    if max_train_size is not None and max_train_size <= 0:
        raise ValueError("max_train_size phải dương.")

    origin = min_train_size + gap
    while origin + horizon <= n_samples:
        train_end = origin - gap
        train_start = 0
        if max_train_size is not None:
            train_start = max(0, train_end - max_train_size)

        train_idx = np.arange(train_start, train_end)
        valid_idx = np.arange(origin, origin + horizon)
        yield train_idx, valid_idx
        origin += step


# Expanding window: train tăng dần.
for train_idx, valid_idx in rolling_origin_splits(
    n_samples=100,
    min_train_size=40,
    horizon=10,
    step=10,
):
    print(train_idx[[0, -1]], valid_idx[[0, -1]])

# Sliding window: train luôn tối đa 40 mẫu.
for train_idx, valid_idx in rolling_origin_splits(
    n_samples=100,
    min_train_size=40,
    horizon=10,
    step=10,
    max_train_size=40,
):
    print(len(train_idx), valid_idx[[0, -1]])
```

Hàm trên dùng chỉ số dòng và quy ước train kết thúc trước khoảng gap; validation bắt đầu tại origin. Với gap=0, train gồm tất cả mẫu trước validation. Khi gap lớn hơn 0, các mẫu ngay trước validation bị bỏ khỏi train.

Khi các tham số hợp lệ và các cửa sổ có cùng độ dài theo số mẫu, số fold đầy đủ là:

\[
K=
\left\lfloor
\frac{N-(m+g)-H}{s}
\right\rfloor+1,
\]

trong đó N là tổng số mẫu, m là min_train_size, g là gap, H là horizon và s là step. Công thức áp dụng cho cách sinh split trong ví dụ; nếu dữ liệu thiếu hoặc dùng timestamp không đều, cần tính theo lịch thực tế.

Hàm này chỉ tạo chỉ số, không xác định gap đúng cho bài toán. Người thiết kế phải xác định thời điểm label sẵn có và chọn gap/purge phù hợp. Với timestamp không đều, nên thay chỉ số dòng bằng điều kiện thời gian thực tế.

### 9.2. Đánh giá mô hình theo từng fold

Có thể dùng split tự tạo để tính metric:

```python
import numpy as np
from sklearn.base import clone
from sklearn.metrics import mean_absolute_error, mean_squared_error


def evaluate_rolling_origin(
    estimator,
    X,
    y,
    splits,
):
    results = []

    for fold, (train_idx, valid_idx) in enumerate(splits, start=1):
        model = clone(estimator)
        model.fit(X[train_idx], y[train_idx])
        predictions = model.predict(X[valid_idx])

        results.append({
            "fold": fold,
            "mae": mean_absolute_error(y[valid_idx], predictions),
            "rmse": np.sqrt(
                mean_squared_error(y[valid_idx], predictions)
            ),
        })

    return results
```

Hàm này minh họa trường hợp mỗi dòng validation có thể được dự báo từ feature đã có sẵn. Với forecast nhiều bước tại một origin cố định, cần một hàm dự báo tạo cả horizon mà không dùng giá trị thực ở giữa horizon làm feature.

## 10. Rolling one-step-ahead và fixed-origin multi-step

Hai cách đánh giá này trả lời hai câu hỏi triển khai khác nhau.

### 10.1. Rolling one-step-ahead

Ở mỗi bước, mô hình dự báo kỳ kế tiếp. Khi giá trị thực của kỳ đó xuất hiện, hệ thống có thể cập nhật dữ liệu rồi dự báo bước tiếp theo:

1. Tại t, dự báo y_(t+1).
2. Khi y_(t+1) được quan sát, cập nhật lịch sử.
3. Tại t+1, dự báo y_(t+2).

Trong validation block dài H, feature của bước sau có thể dùng actual observation vừa được công bố ở bước trước nếu quy trình vận hành thật cũng cập nhật như vậy.

### 10.2. Fixed-origin multi-step

Ở một origin t, hệ thống dự báo toàn bộ:

\[
\hat y_{t+1\mid t},\hat y_{t+2\mid t},\ldots,\hat y_{t+H\mid t}.
\]

Khi tạo dự báo tại t, không được dùng y_(t+1),...,y_(t+H−1) thực tế để tạo feature cho các bước sau vì chúng chưa được biết. Có thể dùng:

- Direct strategy: mô hình riêng cho từng horizon hoặc mô hình multi-output.
- Recursive strategy: dùng dự báo bước trước làm lag cho bước tiếp theo.
- Multi-step strategy: mô hình được huấn luyện trực tiếp để dự báo cả vector horizon.

### 10.3. Minh họa khác biệt

| Thuộc tính | Rolling one-step | Fixed-origin multi-step |
| --- | --- | --- |
| Số lần tạo dự báo | Mỗi kỳ một lần | Một lần cho cả horizon |
| Giá trị thực giữa horizon | Có thể dùng sau khi quan sát | Không được dùng |
| Mô phỏng | Dự báo vận hành cập nhật liên tục | Lập kế hoạch trước nhiều kỳ |
| Sai số dài horizon | Không phản ánh trực tiếp đường dự báo cố định | Phản ánh sai số tích lũy theo horizon |

Không nên dùng rolling one-step để báo cáo hiệu năng cho sản phẩm cần phát hành dự báo 30 ngày một lần và không cập nhật trong 30 ngày đó.

## 11. Tạo feature mà không leakage

### 11.1. Lag features

Với mục tiêu dự báo y_t từ lịch sử, các feature phổ biến:

\[
y_{t-1}, y_{t-2}, y_{t-7}, y_{t-12},\ldots
\]

Lag phải được dịch đúng để không đưa target hiện tại hoặc tương lai vào feature.

### 11.2. Rolling features

Rolling mean 7 kỳ để dự báo y_t nên được tính từ y_(t−1) trở về trước:

\[
\operatorname{mean}_{7,t}
=\frac{1}{7}\sum_{j=1}^{7}y_{t-j}.
\]

Trong pandas, cần shift trước rolling:

```python
import pandas as pd

# series được sắp xếp tăng dần theo timestamp.
features = pd.DataFrame(index=series.index)
features["lag_1"] = series.shift(1)
features["lag_7"] = series.shift(7)
features["mean_7"] = series.shift(1).rolling(7).mean()
features["std_7"] = series.shift(1).rolling(7).std()

target = series.rename("target")
dataset = features.join(target).dropna()
X_features = dataset.drop(columns="target")
y_target = dataset["target"]
```

Nếu bỏ shift(1), rolling window mặc định có thể chứa y_t, tức target của chính dòng đó. Đây là một lỗi leakage phổ biến.

### 11.3. Calendar features và biến ngoại sinh

Ngày trong tuần, tháng, quý hoặc ngày lễ có thể biết trước tại forecast origin, nên thường được dùng cho horizon tương lai. Nhưng cần phân biệt:

- Lịch cố định đã biết trước: có thể tạo cho tương lai.
- Giá, thời tiết, tồn kho hoặc chiến dịch chưa được công bố: không thể dùng giá trị thực tương lai.
- Dự báo thời tiết: chỉ dùng bản forecast được phát hành trước origin, không dùng thời tiết quan sát sau đó.

Với biến ngoại sinh, cần lưu cả timestamp hiệu lực và timestamp phát hành (vintage/as-of time) nếu dữ liệu có thể được cập nhật hồi tố.

### 11.4. Fit preprocessing bên trong fold

Những bước sau cần fit riêng trên train của từng fold:

- Imputation và scaling.
- Encoding dựa trên thống kê dữ liệu.
- Feature selection.
- PCA hoặc decomposition có tham số học từ dữ liệu.
- Target encoding.
- Ước lượng Box–Cox, trend hoặc seasonal component.
- Chọn siêu tham số và ngưỡng.

Các biến đổi thuần túy dựa trên thông tin đã biết tại origin có thể tính trước nếu không học tham số từ tương lai. Tuy nhiên, cần kiểm tra pipeline thực tế và thời điểm dữ liệu sẵn có.

## 12. Đánh giá và tổng hợp kết quả

### 12.1. MAE và RMSE

Với y_i là giá trị thực và ŷ_i là dự báo:

\[
\operatorname{MAE}=
\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|.
\]

\[
\operatorname{RMSE}=
\sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2}.
\]

MAE dễ diễn giải theo đơn vị gốc và ít nhạy với sai số lớn hơn RMSE. RMSE phạt mạnh sai số lớn. Cả hai cần được tính trên đúng tập validation/test.

### 12.2. Metric theo horizon

Với dự báo H bước tại nhiều origin, nên tính lỗi theo từng horizon:

\[
\operatorname{MAE}(h)=
\frac{1}{K}\sum_{k=1}^{K}
|y_{t_k+h}-\hat y_{t_k+h\mid t_k}|.
\]

Điều này cho biết chất lượng ở bước 1, bước 7, bước 24... thay đổi ra sao. Trung bình tất cả horizon có thể che giấu việc mô hình tốt ở gần nhưng kém ở xa.

### 12.3. Macro và micro aggregation

- **Micro aggregation:** gộp mọi dự báo rồi tính metric một lần; fold có nhiều điểm đóng góp nhiều hơn.
- **Macro aggregation:** tính metric từng fold rồi lấy trung bình; mỗi fold có trọng số như nhau.

Hai cách trả lời câu hỏi khác nhau. Nếu các fold có kích thước khác nhau, cần nêu rõ cách tổng hợp. Với panel nhiều chuỗi, có thể tính metric từng series rồi macro-average để tránh chuỗi lớn chi phối hoàn toàn.

### 12.4. Baseline bắt buộc

Nên so sánh với baseline đơn giản:

- Naive: dự báo kỳ tiếp theo bằng giá trị gần nhất.
- Seasonal naive: dùng giá trị ở cùng vị trí mùa vụ trước đó.
- Drift: ngoại suy xu hướng tuyến tính đơn giản.
- Moving average: dùng trung bình một cửa sổ quá khứ.

Mô hình phức tạp chỉ đáng dùng nếu cải thiện baseline một cách ổn định trên các origin và horizon có ý nghĩa.

### 12.5. MAPE và dữ liệu gần 0

MAPE chia sai số cho giá trị thực, nên không ổn định hoặc không xác định khi y_i bằng 0 hoặc gần 0. Với chuỗi có giá trị bằng 0, cân nhắc MAE, RMSE, sMAPE hoặc MASE; mỗi metric có cách diễn giải và hạn chế riêng.

MASE chuẩn hóa MAE theo sai số của một baseline naïve trên train. Khi dùng seasonal MASE, mẫu số dựa trên seasonal naïve phù hợp với chu kỳ. Mẫu số bằng 0 cũng cần được xử lý rõ ràng.

## 13. Chọn mô hình và siêu tham số bằng backtesting

Nếu dùng cùng một tập validation nhiều lần để thử rất nhiều cấu hình, kết quả tốt nhất có thể bị overfit vào validation.

Quy trình gợi ý:

1. Giữ một giai đoạn test cuối chưa được xem.
2. Dùng rolling-origin trên phần phát triển để chọn cấu trúc mô hình và siêu tham số.
3. So sánh với baseline bằng metric phù hợp.
4. Chốt quy trình và tham số.
5. Fit lại trên toàn bộ dữ liệu trước test theo quy tắc đã chọn.
6. Đánh giá một lần trên test cuối.

Nếu cần ước lượng độ bất định của quy trình lựa chọn, có thể dùng nested temporal validation: vòng trong chọn tham số, vòng ngoài đánh giá. Cách này tốn chi phí hơn nhưng giảm thiên lệch do tuning.

Không nên chọn mô hình chỉ vì một fold đặc biệt tốt. Hãy xem phân phối lỗi theo origin, horizon, mùa vụ và chế độ dữ liệu.

## 14. Nhiều chuỗi và dữ liệu panel

Trong thực tế, có thể dự báo doanh thu cho nhiều cửa hàng, nhu cầu của nhiều SKU hoặc tải của nhiều máy chủ.

### 14.1. Chia theo timestamp chung

Nếu mục tiêu là dự báo tương lai cho các chuỗi hiện hữu, tại mỗi origin nên chia theo timestamp chung:

- Train chứa mọi series ở các thời điểm trước cutoff.
- Validation chứa các timestamp tương lai cho mọi series đủ điều kiện.
- Không để cùng một timestamp của một nhóm vào train trong khi timestamp đó của nhóm khác vào validation nếu điều đó làm sai mô phỏng triển khai.

TimeSeriesSplit không tự nhóm các dòng theo series. Nếu nối các series thành một bảng dài rồi gọi split theo row index, có thể tạo fold sai vì dòng cuối của một series và dòng đầu của series khác không nhất thiết là hai thời điểm liên tiếp.

### 14.2. Dự báo series mới và series đã biết

Hai bài toán khác nhau:

- Future observations of known series: giữ các series trong train nhưng test ở giai đoạn tương lai.
- Cold-start series: một số series hoàn toàn không xuất hiện trong train; cần holdout theo series hoặc kết hợp group split và time split.

Phải chọn cách chia phù hợp với mục tiêu triển khai. Nếu sản phẩm cần dự báo cho cửa hàng mới, đánh giá chỉ trên cửa hàng cũ sẽ quá lạc quan.

### 14.3. Thiếu dữ liệu và lịch không đồng nhất

Các series có thể khác tần suất, ngày bắt đầu hoặc lịch hoạt động. Cần:

- Chuẩn hóa timezone và calendar.
- Xác định kỳ không hoạt động so với kỳ thiếu logging.
- Chỉ tạo fold cho series có đủ lịch sử và horizon.
- Báo số series và số điểm đánh giá trong mỗi fold.

Không tự động điền 0 cho mọi timestamp thiếu.

## 15. Ví dụ thiết kế backtest hoàn chỉnh

Giả sử một nền tảng dự báo lượt truy cập theo giờ cho 24 giờ tiếp theo và retrain mô hình mỗi ngày:

- Dữ liệu lịch sử được cập nhật đến hết 23:00.
- Mỗi ngày tại 00:00 tạo dự báo cho 24 giờ tiếp theo.
- Train mở rộng khi có thêm dữ liệu.
- Validation dài 24 giờ.
- Origin dịch 24 giờ.

Đây là expanding-window rolling-origin với fixed-origin horizon 24. Trong mỗi validation block, mô hình dự báo cả 24 bước từ một origin; không dùng actual lượt truy cập của giờ đầu để tạo feature cho giờ thứ hai.

Nếu hệ thống thật cập nhật dự báo mỗi giờ sau khi quan sát lượt truy cập mới, cần đánh giá rolling one-step hoặc chiến lược vận hành tương ứng.

## 16. Bài tập thực hành và tự đối chiếu

### Bài 1 — Chọn cách chia dữ liệu

Bạn có dữ liệu doanh thu theo ngày trong ba năm và muốn dự báo 14 ngày tiếp theo.

1. Vì sao random split không phù hợp?
2. Đề xuất horizon, step và số fold ban đầu.
3. Khi nào dùng expanding-window, khi nào dùng sliding-window?

### Bài 2 — Tính số fold

Một chuỗi có 200 quan sát. Bạn chọn:

- min_train_size = 80.
- horizon = 20.
- step = 20.
- gap = 0.

1. Có bao nhiêu fold đầy đủ nếu dùng expanding-window?
2. Origin đầu tiên và cuối cùng bắt đầu ở chỉ số nào nếu đánh số từ 0?
3. Nếu step=10 thì số fold thay đổi thế nào?

### Bài 3 — Chọn gap

Mỗi sample có origin t và target y_(t+5). Validation bắt đầu ở origin s. Hãy mô tả cách xác định những sample train cần purge để label không sử dụng thông tin nằm trong giai đoạn validation. Vì sao không nên chọn gap mà không xem timestamp của label?

### Bài 4 — Nhận diện leakage

Một pipeline dự báo thực hiện:

1. Fit StandardScaler trên toàn bộ dữ liệu.
2. Tạo rolling mean bằng rolling(7).mean() không shift.
3. Chia train/test theo thời gian.
4. Fit Ridge trên train và đánh giá test.

Hãy chỉ ra từng nguồn leakage và cách sửa.

### Bài 5 — Rolling one-step hay fixed-origin?

Một hệ thống lập kế hoạch tồn kho vào thứ Hai và phát hành dự báo cho cả bảy ngày tiếp theo. Trong tuần, hệ thống không cập nhật dự báo.

1. Nên mô phỏng rolling one-step hay fixed-origin multi-step?
2. Vì sao không được dùng doanh số thực tế thứ Ba để tạo feature cho dự báo thứ Tư trong cùng lần phát hành?
3. Đề xuất cách đánh giá lỗi theo horizon.

### Bài 6 — Dữ liệu panel

Bạn có doanh thu ngày của 50 cửa hàng, mỗi cửa hàng có ngày mở cửa khác nhau.

Thiết kế cách chia fold để dự báo tương lai cho các cửa hàng hiện hữu. Nêu cách xử lý cửa hàng mới chưa có trong train và vì sao không nên gọi TimeSeriesSplit trực tiếp trên bảng đã nối mà chưa sắp xếp/nhóm theo thời gian.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Random split có thể đặt ngày tương lai vào train và ngày quá khứ vào test. Có thể dùng horizon=14, step=14 để các validation block không chồng lấn, chọn 5–10 origin tùy lượng lịch sử và chi phí. Expanding phù hợp khi lịch sử cũ còn hữu ích; sliding phù hợp khi có drift và muốn ưu tiên chế độ gần đây.

**Bài 2.** Origin bắt đầu tại 80 và mỗi fold dùng 20 điểm validation. Các origin là 80, 100, 120, 140, 160, 180; có 6 fold đầy đủ vì origin cuối 180 còn 20 điểm đến chỉ số 199. Nếu step=10, các origin là 80 đến 180 cách 10, có 11 fold.

**Bài 3.** Với target y_(t+5), cần bảo đảm label của mọi sample train đã sẵn có trước thời điểm validation bắt đầu. Nếu validation origin s và y_s chưa được quan sát tại thời điểm dự báo, train origin lớn nhất phải thỏa t+5<s; do đó t≤s−6. Các origin từ s−5 đến s−1 cần purge, tương ứng gap 5 dòng trong quy ước chỉ số đều. Nếu y_s đã có trước khi dự báo tại s, điều kiện có thể khác một bước. Luôn dựa trên timestamp feature, label và thời điểm phát hành.

**Bài 4.** Scaler fit trên toàn bộ dữ liệu đã học thống kê từ test; hãy đặt scaler trong Pipeline để fit ở từng train fold. Rolling mean không shift có thể chứa target hiện tại; dùng series.shift(1).rolling(7).mean(). Chia thời gian là đúng hướng nhưng không tự loại bỏ leakage đã phát sinh trước split.

**Bài 5.** Dùng fixed-origin multi-step vì dự báo được phát hành một lần cho cả tuần. Doanh số thực tế thứ Ba chưa có tại thời điểm phát hành thứ Hai nên không thể dùng cho dự báo thứ Tư. Tính MAE/RMSE riêng cho horizon 1 đến 7 và tổng hợp theo quy tắc đã chọn.

**Bài 6.** Chọn cutoff theo timestamp chung; train gồm lịch sử trước cutoff của các cửa hàng đủ dữ liệu, validation gồm các ngày tương lai sau cutoff. Không trộn thứ tự các cửa hàng theo row index. Cửa hàng mới cần được đánh giá riêng bằng holdout theo series và dùng metadata/ngữ cảnh nếu có. Báo số cửa hàng và số quan sát trong từng fold.

</details>

## Tổng kết

- Dự báo phải được đánh giá theo thứ tự thời gian; random split thường tạo leakage từ tương lai.
- Forecast origin xác định thông tin được phép dùng; horizon xác định khoảng tương lai cần dự báo.
- Rolling-origin là cách lặp đánh giá ở nhiều origin; expanding-window và sliding-window là hai cách chọn lịch sử train.
- Expanding dùng toàn bộ lịch sử trước origin; sliding giữ một cửa sổ cố định và hữu ích khi có drift.
- Chọn test horizon, step, số fold và gap theo cách triển khai thật, không chỉ theo mặc định thư viện.
- Gap/purging phải dựa trên timestamp feature, label và thời điểm label sẵn có; không phải bài toán nào cũng cần gap.
- TimeSeriesSplit tạo split theo chỉ số; dữ liệu cần được sắp xếp và gap được tính theo số dòng.
- Rolling one-step có thể dùng quan sát thực mới cập nhật giữa các lần dự báo; fixed-origin multi-step không được dùng actual trong horizon.
- Preprocessing, feature engineering, tuning và biến ngoại sinh đều phải tuân thủ thời điểm thông tin.
- Báo cáo metric theo fold và theo horizon, so sánh với baseline, đánh giá riêng từng series/cohort khi cần.

Rolling-origin validation mô phỏng quá trình dự báo qua nhiều thời điểm thực tế. Một thiết kế tốt không chỉ giữ đúng thứ tự thời gian mà còn tái hiện cách dữ liệu xuất hiện, cách mô hình được retrain và cách dự báo được sử dụng. Nhờ vậy, kết quả backtest phản ánh sát hơn hiệu năng khi triển khai.
