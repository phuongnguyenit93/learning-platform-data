# Chia train-validation-test theo thời gian và rolling-origin backtesting

> **Chương:** Chuỗi thời gian  
> **Mô-đun:** AI_DEEP_LEARNING

Trong bài toán dự báo chuỗi thời gian, thứ tự xuất hiện của dữ liệu mang ý nghĩa quyết định. Một mô hình được huấn luyện bằng dữ liệu quá khứ để dự báo tương lai; khi đánh giá, ta phải tái tạo đúng thông tin mà mô hình có thể biết tại thời điểm dự báo. Nếu xáo trộn ngẫu nhiên các hàng trước khi chia train/validation/test, những quan sát tương lai có thể lọt vào tập huấn luyện, hoặc các cửa sổ đặc trưng và nhãn chồng lấn giữa các tập. Kết quả khi đó không còn phản ánh hiệu năng triển khai.

Cách chia phù hợp thường là **temporal split**: train nằm trước, validation nằm sau train, và test là giai đoạn muộn hơn mà mô hình chưa dùng để lựa chọn. Để đánh giá ổn định qua nhiều thời điểm, ta dùng **rolling-origin backtesting**: lặp lại quá trình huấn luyện hoặc cập nhật ở nhiều mốc thời gian, mỗi lần chỉ dùng dữ liệu đã có trước mốc đó để dự báo khoảng tương lai tiếp theo.

Bài học này giải thích cách xác định forecast origin và horizon, thiết kế expanding/sliding windows, chọn gap/embargo, triển khai TimeSeriesSplit và rolling-origin bằng Python, phân biệt dự báo multi-step với cập nhật theo thời gian, xử lý panel data và đo sai số theo từng horizon. Mục tiêu là tạo một protocol đánh giá trả lời đúng câu hỏi: mô hình sẽ hoạt động ra sao khi thời gian tiếp tục trôi về phía trước?

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao random split thường không phù hợp với dự báo chuỗi thời gian.
2. Xác định forecast origin, forecast horizon và information set tại thời điểm dự báo.
3. Thiết kế train-validation-test theo thời gian, không để nhãn tương lai lọt vào train.
4. Phân biệt expanding window, sliding window, fixed-origin và rolling-origin evaluation.
5. Chọn gap/embargo dựa trên horizon, thời gian công bố nhãn và độ chồng lấn của cửa sổ.
6. Dùng TimeSeriesSplit hoặc split theo timestamp cho dữ liệu đều/không đều.
7. Tạo rolling-origin backtest có refit, update hoặc giữ nguyên mô hình theo đúng quy trình triển khai.
8. Tránh leakage trong lag features, rolling statistics, preprocessing, dữ liệu ngoại sinh và panel data.
9. Đánh giá bằng baseline, MAE/RMSE/MASE và metric theo horizon.
10. Báo cáo kết quả qua nhiều origin cùng độ bất định phù hợp.

## 1. Vì sao phải chia dữ liệu theo thời gian?

### 1.1. Bài toán dự báo khác với phân loại mẫu độc lập

Trong một bài toán phân loại ảnh thông thường, nếu các ảnh độc lập và được lấy mẫu đúng cách, random split có thể ước lượng hiệu năng trên dữ liệu cùng phân phối. Chuỗi thời gian có cấu trúc phụ thuộc:
- Quan sát gần nhau thường tương quan.
- Xu hướng và mùa vụ thay đổi theo thời gian.
- Feature ở thời điểm hiện tại có thể chứa thông tin được tính từ quá khứ.
- Nhãn có thể chỉ xuất hiện sau một khoảng trễ.
- Một sự kiện hoặc chế độ vận hành có thể kéo dài qua nhiều hàng liên tiếp.

Nếu lấy ngẫu nhiên các timestamp, train có thể chứa dữ liệu tháng 12 còn test chứa tháng 5 cùng năm. Mô hình được đánh giá trên quá khứ trong khi đã được huấn luyện bằng tương lai.

### 1.2. Ví dụ random split gây leakage

Giả sử ta dự báo doanh thu ngày kế tiếp từ dữ liệu hằng ngày:

| Ngày | Vai trò đúng theo thời gian |
| --- | --- |
| 01–20/01 | Train |
| 21–27/01 | Validation |
| 28/01–03/02 | Test |

Nếu random split từng ngày, ngày 03/02 có thể nằm trong train trong khi ngày 15/01 nằm trong test. Điều này làm mất ý nghĩa dự báo tương lai.

Ngoài ra, nếu feature ở ngày $t$ là rolling mean 7 ngày nhưng được tính bằng cửa sổ centered, feature có thể sử dụng các ngày $t+1,t+2,\ldots$ chưa biết tại thời điểm dự báo.

### 1.3. Temporal split mô phỏng thông tin thực tế

```text
Thời gian  ───────────────────────────────────────────────►

|----------- TRAIN -----------|--- VALIDATION ---|--- TEST ---|
       quá khứ                     tương lai hơn     tương lai nhất

Không xáo trộn timestamp giữa các vùng.
Không dùng nhãn của vùng sau để tạo feature/fit preprocessing cho vùng trước.
```

Train dùng để fit trọng số và các tham số preprocessing. Validation dùng để chọn kiến trúc, hyperparameter, checkpoint và chính sách dự báo. Test được giữ cho đánh giá cuối sau khi các quyết định đã khóa.

Không nhất thiết mọi bài toán phải có đúng một validation block và một test block. Rolling-origin có thể tạo nhiều validation folds trong quá khứ; tuy nhiên vẫn nên giữ một giai đoạn test cuối độc lập nếu muốn có đánh giá cuối cùng sau quá trình lựa chọn mô hình.

## 2. Forecast origin, horizon và information set

Trước khi chia dữ liệu, cần định nghĩa chính xác thời điểm mô hình được phép biết dữ liệu nào.

### 2.1. Forecast origin

**Forecast origin** là thời điểm phát ra dự báo. Ký hiệu $t$ là origin. Information set tại origin, ký hiệu $\mathcal{I}_t$, gồm mọi thông tin thực sự đã có thể truy cập tại thời điểm đó.

Ví dụ:
- Nếu dự báo lúc 00:00 ngày 10/05, có thể dữ liệu doanh thu ngày 09/05 đã hoàn tất.
- Nếu dự báo lúc 15:00 ngày 10/05, doanh thu ngày 10/05 có thể mới là số liệu tạm thời.
- Nếu dữ liệu thời tiết được công bố trễ, giá trị quan sát cuối cùng có thể không nằm trong information set dù timestamp của nó đã qua.

Điểm mấu chốt: timestamp của bản ghi và thời điểm dữ liệu sẵn sàng để sử dụng (availability time) có thể khác nhau.

### 2.2. Forecast horizon

**Forecast horizon** là khoảng cách từ origin tới thời điểm cần dự báo. Với chuỗi có bước thời gian đều:

$$
\hat y_{t+h\mid t}=f_\theta(\mathcal{I}_t,h),
$$

trong đó $h$ là số bước phía trước. Ví dụ:
- $h=1$: dự báo bước kế tiếp.
- $h=7$: dự báo 7 bước phía trước.
- Forecast horizon $H=7$: dự báo cả vector $[y_{t+1},\ldots,y_{t+7}]$ từ một origin.

Cần phân biệt dự báo một bước lặp lại với dự báo nhiều bước cùng lúc. Chúng có information set và sai số khác nhau.

### 2.3. Information set và dữ liệu ngoại sinh

Một feature chỉ hợp lệ nếu giá trị của nó có sẵn tại origin. Ví dụ:

| Feature | Có thể dùng khi nào? |
| --- | --- |
| Lag doanh thu đến ngày hôm qua | Khi dữ liệu hôm qua đã được công bố |
| Lịch thứ trong tuần/ngày lễ | Thường biết trước |
| Giá khuyến mãi đã lên kế hoạch | Chỉ khi kế hoạch đã được chốt tại origin |
| Thời tiết thực đo của ngày mai | Không được dùng để dự báo trước ngày mai |
| Dự báo thời tiết được phát hành trước origin | Có thể dùng nếu lưu đúng phiên bản dự báo tại origin |
| Giá trị kinh tế được hiệu chỉnh sau nhiều tháng | Không dùng nếu phiên bản đó chưa có tại origin |

Với dữ liệu ngoại sinh được cập nhật hoặc hiệu chỉnh (revised data), nên lưu **data vintage** hoặc thời điểm phát hành. Nếu backtest dùng giá trị cuối cùng đã được chỉnh sửa nhiều tháng sau, kết quả có thể lạc quan so với vận hành thực tế.

## 3. Ba tập train, validation và test

### 3.1. Một temporal holdout cơ bản

Giả sử chuỗi được sắp theo thời gian tăng dần:
- Train: giai đoạn sớm nhất.
- Validation: giai đoạn tiếp theo.
- Test: giai đoạn cuối.

Ví dụ 70/15/15 theo thời gian:

```text
|---------------- TRAIN ----------------|---- VAL ----|---- TEST ----|
t0                                      t1             t2             t3
```

Tỷ lệ phần trăm chỉ là gợi ý. Quan trọng hơn là số chu kỳ mùa vụ, số sự kiện hiếm và độ dài horizon cần đánh giá. Nếu chuỗi có mùa vụ năm, một validation kéo dài hai tuần có thể không đủ để đánh giá chu kỳ năm.

### 3.2. Validation phải đứng sau train

Không dùng validation để cập nhật trọng số trong lúc tính metric validation. Khi cần huấn luyện lại sau khi chọn hyperparameter, có thể gộp train và validation để fit mô hình cuối trước test, nhưng phải thực hiện theo quy trình đã định và chỉ sau khi lựa chọn được khóa.

Một quy trình hợp lý:
1. Dùng các temporal folds trong vùng phát triển để chọn hyperparameter.
2. Chọn cấu hình dựa trên validation/backtest.
3. Fit lại trên toàn bộ vùng phát triển (train + validation) nếu đó là chính sách dự kiến.
4. Đánh giá một lần trên test cuối.

Nếu liên tục xem test rồi sửa mô hình, test đã trở thành validation và không còn là đánh giá độc lập.

### 3.3. Chọn độ dài validation/test

Độ dài nên phản ánh:
- Horizon vận hành.
- Chu kỳ mùa vụ.
- Độ trễ phát hiện drift.
- Số lượng sự kiện/nhãn hiếm.
- Số series nếu là panel.
- Tần suất cập nhật mô hình.

Với dự báo nhu cầu ngày, test 28 ngày có thể đánh giá 4 tuần nhưng chưa chắc bao quát mùa vụ năm. Với dự báo tải điện, nên cân nhắc chu kỳ ngày/tuần/mùa và các giai đoạn cực trị.

## 4. Gap và embargo để ngăn chồng lấn nhãn

### 4.1. Khi nào cần gap?

Giả sử mỗi hàng là một forecast origin $t$ và target là $y_{t+h}$. Nếu train kết thúc ngay trước test origin đầu tiên, target của một số hàng train có thể nằm ở hoặc sau thời điểm test bắt đầu.

Ta cần một khoảng cách gap giữa train và test để bảo đảm nhãn dùng để fit tại một fold đã thực sự có sẵn ở origin của test.

### 4.2. Ví dụ với horizon nhiều bước

Nếu target là một giá trị tại $t+h$ và tại test origin $t_0$ ta đã quan sát $y_{t_0}$, hàng train cuối có thể có origin $t_0-h$ vì target của nó đúng bằng $y_{t_0}$. Trong cách đánh chỉ số này, gap tối thiểu là $h-1$ hàng.

Nếu cần target train phải kết thúc **trước** $t_0$, hoặc nhãn được công bố trễ, cần gap lớn hơn (thường ít nhất $h$ hàng, cộng thêm publication delay). Đây là lý do không nên đặt gap theo một con số mặc định mà không xét định nghĩa origin, target và availability time.

### 4.3. Embargo khi target là một khoảng thời gian

Một nhãn có thể được tạo từ cửa sổ tương lai, ví dụ:
- Tổng doanh thu 7 ngày tới.
- Biến động giá lớn nhất trong 30 ngày tiếp theo.
- Có sự cố trong 14 ngày sau origin hay không.

Nếu nhãn của origin $t$ dùng khoảng $[t+1,t+H]$, các hàng train gần ranh giới có thể dùng một phần cùng khoảng target với test. Cần gap/embargo đủ để không dùng thông tin nhãn nằm trong vùng đánh giá. Với label window hoặc event horizon dài, gap có thể cần dài hơn forecast horizon đơn giản.

### 4.4. Gap không phải cách chữa mọi leakage

Gap chỉ loại bỏ một số quan sát gần ranh giới. Nó không sửa được:
- Feature được tính từ tương lai.
- Scaler fit trên toàn bộ chuỗi.
- Dữ liệu ngoại sinh phát hành sau origin.
- Duplicate hoặc cùng một event được gán vào nhiều split.
- Sai lệch giữa timestamp sự kiện và thời điểm dữ liệu sẵn sàng.

Phải kiểm tra toàn bộ pipeline, không chỉ thêm gap để hy vọng mọi thứ an toàn.

## 5. Expanding window và sliding window

### 5.1. Expanding window

Train window mở rộng dần khi thời gian tiến lên:

```text
Fold 1: |------ TRAIN ------|-- TEST --|
Fold 2: |--------- TRAIN ---------|-- TEST --|
Fold 3: |-------------- TRAIN --------------|-- TEST --|
         ───────────────────────────────────► time
```

Ở mỗi origin mới, toàn bộ dữ liệu lịch sử đã có được đưa vào train. Phù hợp khi dữ liệu cũ vẫn hữu ích, quá trình sinh dữ liệu tương đối ổn định và muốn tận dụng nhiều lịch sử để giảm phương sai ước lượng.

Nhược điểm: dữ liệu cũ từ một chế độ đã thay đổi có thể làm mô hình phản ứng chậm với drift.

### 5.2. Sliding window

Train chỉ dùng một cửa sổ gần nhất có độ dài cố định:

```text
Fold 1: |------ TRAIN ------|-- TEST --|
Fold 2:      |------ TRAIN ------|-- TEST --|
Fold 3:           |------ TRAIN ------|-- TEST --|
         ───────────────────────────────────► time
```

Phù hợp khi hành vi thay đổi theo thời gian, dữ liệu rất cũ ít liên quan hoặc muốn mô hình thích nghi với chế độ gần đây.

Nhược điểm: bỏ bớt lịch sử có thể làm mất thông tin mùa vụ dài hoặc giảm dữ liệu cho những sự kiện hiếm.

### 5.3. Chọn window length

Không nên chọn sliding window chỉ bằng cách nhìn test. Hãy chọn trên validation/backtest trong vùng phát triển. Có thể thử cửa sổ ngắn, cửa sổ dài và expanding window. Ghi rõ window length theo số mẫu hoặc thời lượng lịch (ví dụ 180 ngày), vì dữ liệu thiếu ngày có thể khiến hai khái niệm này khác nhau.

## 6. Rolling-origin backtesting

### 6.1. Nguyên lý

Rolling-origin backtesting lặp lại đánh giá ở nhiều thời điểm phát dự báo (origins). Tại mỗi origin:
1. Chỉ lấy dữ liệu có sẵn tại origin.
2. Fit hoặc cập nhật mô hình theo chính sách triển khai.
3. Dự báo horizon đã định.
4. Lưu dự báo, actual, origin, horizon và phiên bản model.
5. Chuyển origin về phía trước và lặp lại.

```mermaid
flowchart TD
    A[Chọn origin t1] --> B[Fit/update từ dữ liệu <= t1]
    B --> C[Forecast horizon H]
    C --> D[Lưu forecast và actual sau khi có]
    D --> E[Chuyển tới origin t2]
    E --> F[Thêm dữ liệu đã quan sát]
    F --> G[Fit/update theo policy]
    G --> H[Forecast horizon H]
    H --> I[Lặp cho các origin tiếp theo]
```

### 6.2. Refit, update hay giữ nguyên model?

Backtest phải tái tạo đúng vòng đời mô hình thực tế:
- **Refit tại mỗi origin:** huấn luyện lại từ đầu với toàn bộ cửa sổ train mới. Tốn compute nhưng mô phỏng quy trình retrain thường xuyên.
- **Incremental update:** tiếp tục cập nhật trọng số khi có dữ liệu mới, nếu thuật toán hỗ trợ và production cũng làm vậy.
- **Fit một lần, forecast nhiều origin:** giữ nguyên model trong một giai đoạn, nhưng cập nhật input bằng các quan sát mới khi chúng được công bố.
- **Periodic refit:** chỉ retrain theo lịch, ví dụ mỗi tuần/tháng; các origin giữa hai lần retrain dùng cùng model version.

Không được refit ở mọi origin trong backtest nếu production chỉ retrain mỗi tháng; như vậy backtest sẽ đánh giá một hệ thống khác.

### 6.3. Fixed-origin multi-step và rolling-origin one-step

Hai protocol dễ bị nhầm:

**Fixed-origin:** tại một origin $t$, tạo toàn bộ dự báo $t+1,\ldots,t+H$ mà không dùng actual mới xuất hiện trong khoảng đó. Ví dụ lập kế hoạch 14 ngày tới vào đầu tháng.

**Rolling-origin:** mỗi ngày có dữ liệu mới, mô hình phát dự báo lại. Dự báo cho ngày mai ở origin hôm nay có thể dùng actual của hôm qua, vốn chưa có ở origin tuần trước.

Nếu production phát một forecast 14 ngày một lần, dùng fixed-origin. Nếu production cập nhật forecast mỗi ngày, rolling-origin phù hợp hơn. Cần ghi rõ khi báo cáo metric theo horizon.

## 7. TimeSeriesSplit trong scikit-learn

### 7.1. Điều kiện sử dụng

TimeSeriesSplit tạo các fold theo thứ tự hàng:
- Train luôn nằm trước test.
- Các train set thường mở rộng qua fold.
- test_size xác định số hàng test.
- gap loại bỏ số hàng giữa train và test.
- max_train_size giới hạn chiều dài train để tạo sliding window.

Cách này phù hợp khi dữ liệu đã được sắp xếp theo thời gian và các hàng cách đều nhau. gap, test_size và max_train_size đếm **số hàng**, không phải số ngày/giờ. Với timestamp không đều, cần split theo mốc thời gian thực.

### 7.2. Ví dụ một temporal cross-validation

Giả sử mỗi hàng là một forecast origin, target là $y_{t+h}$, dữ liệu có tần suất đều và target tại thời điểm origin test đầu tiên đã có thể được quan sát. Có thể chọn gap bằng horizon trừ 1; nếu cần embargo nghiêm ngặt hơn hoặc nhãn công bố trễ, tăng gap tương ứng.

```python
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit

# Mỗi hàng là một origin; target là y[t + horizon].
horizon = 7

splitter = TimeSeriesSplit(
    n_splits=5,
    test_size=28,
    gap=horizon - 1,
)

for fold, (train_idx, test_idx) in enumerate(
    splitter.split(X),
    start=1,
):
    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]

    print(
        fold,
        X_train.index.min(),
        X_train.index.max(),
        X_test.index.min(),
        X_test.index.max(),
    )
```

Nếu forecast target được công bố trễ $d$ bước, gap có thể cần tăng thêm $d$. Nếu nhãn là một cửa sổ tương lai dài $H$ thay vì một timestamp, xác định overlap của toàn bộ label window rồi chọn embargo đủ lớn.

### 7.3. Pipeline để fit preprocessing trong từng fold

Không fit scaler trước khi cross-validation. Đặt scaler và model trong một Pipeline, để mỗi fold chỉ fit thống kê trên train fold:

```python
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error

model = Pipeline([
    ("scale", StandardScaler()),
    ("regressor", Ridge(alpha=1.0)),
])

fold_results = []

for fold, (train_idx, test_idx) in enumerate(
    splitter.split(X),
    start=1,
):
    X_train = X.iloc[train_idx]
    X_test = X.iloc[test_idx]
    y_train = y.iloc[train_idx]
    y_test = y.iloc[test_idx]

    model.fit(X_train, y_train)
    prediction = model.predict(X_test)

    fold_results.append({
        "fold": fold,
        "mae": mean_absolute_error(y_test, prediction),
    })

results = pd.DataFrame(fold_results)
print(results)
print("Mean fold MAE:", results["mae"].mean())
```

Pipeline bảo đảm StandardScaler được fit lại bên trong mỗi fold. Các bước feature engineering có dùng target/rolling windows vẫn phải được tạo đúng theo thời gian; Pipeline không tự sửa một feature đã chứa tương lai.

### 7.4. Giới hạn với timestamp không đều

Nếu một hàng là một giao dịch, một sự kiện hoặc một quan sát có khoảng cách thời gian không đều, test_size=28 nghĩa là 28 hàng chứ không phải 28 ngày. Hai fold có thể đại diện cho khoảng thời gian rất khác nhau.

Khi đó hãy dùng timestamp boundaries, ví dụ:
- Train: timestamp nhỏ hơn mốc A.
- Validation: từ A đến trước B.
- Test: từ B đến trước C.

Với dữ liệu nhiều entity, cần giữ tất cả hàng cùng timestamp ở cùng phía của ranh giới nếu mục tiêu là dự báo tương lai chung. Không chia một ngày ra hai tập chỉ vì các entity được xếp thành nhiều hàng.

## 8. Tạo lag và rolling features không leakage

### 8.1. Lag features

Nếu dự báo $y_{t+1}$ tại origin $t$, lag 1 có thể là $y_t$:

$$
x_t^{(0)}=y_t,\qquad
x_t^{(1)}=y_{t-1},\qquad
x_t^{(7)}=y_{t-7}.
$$

Trong quy ước này, lag 0 là quan sát mới nhất đã có tại origin; lag 1 là quan sát trước đó một bước.

Ví dụ:

```python
df = df.sort_values("timestamp").copy()

df["lag_0"] = df["value"]
df["lag_1"] = df["value"].shift(1)
df["lag_7"] = df["value"].shift(7)
df["lag_28"] = df["value"].shift(28)
```

Ở đây lag_0 có nghĩa giá trị tại origin đã được quan sát. Nếu dự báo được phát trước khi giá trị tại timestamp $t$ hoàn tất, bỏ lag_0 và điều chỉnh lag theo availability time.

### 8.2. Rolling statistics

Rolling mean 7 điểm bao gồm giá trị tại origin $t$:

$$
\mathrm{rollmean}_7(t)
=
\frac{1}{7}\sum_{j=0}^{6}y_{t-j}.
$$

```python
df["rolling_mean_7"] = (
    df["value"].rolling(window=7, min_periods=7).mean()
)
df["rolling_std_7"] = (
    df["value"].rolling(window=7, min_periods=7).std()
)
```

Nếu origin là trước khi quan sát $y_t$, cần dùng shift(1) trước rolling:

```python
df["rolling_mean_7_before_t"] = (
    df["value"].shift(1)
    .rolling(window=7, min_periods=7)
    .mean()
)
```

Không dùng center=True cho feature forecasting nếu cửa sổ centered bao gồm quan sát tương lai. Cũng không dùng bfill để điền giá trị thiếu bằng một quan sát xuất hiện sau đó.

### 8.3. Target horizon

Với origin $t$ và horizon $h$:

```python
horizon = 7
df["target"] = df["value"].shift(-horizon)

feature_cols = [
    "lag_0",
    "lag_1",
    "lag_7",
    "lag_28",
    "rolling_mean_7",
    "rolling_std_7",
]

supervised = df.dropna(
    subset=feature_cols + ["target"]
).copy()

X = supervised[feature_cols]
y = supervised["target"]
```

Sau khi tạo supervised table, mỗi hàng vẫn phải giữ timestamp origin và target timestamp. Dùng chúng để kiểm tra label availability ở từng fold; đừng chỉ dựa vào vị trí hàng nếu có missing dates hoặc publication delays.

## 9. Rolling-origin thủ công với timestamp

Khi cần timestamp boundaries, refit policy hoặc lưu forecast theo origin/horizon, vòng lặp thủ công thường rõ ràng hơn TimeSeriesSplit.

### 9.1. Ví dụ expanding-window backtest

Giả sử supervised có cột origin_time, target_time, target, và feature columns đã được tính chỉ từ information set tại origin. Ví dụ dùng một horizon cố định, train mở rộng và test mỗi origin một dự báo.

```python
from sklearn.base import clone
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge

feature_cols = [
    "lag_0",
    "lag_1",
    "lag_7",
    "rolling_mean_7",
]

base_estimator = make_pipeline(
    StandardScaler(),
    Ridge(alpha=1.0),
)

origins = sorted(supervised["origin_time"].unique())
initial_train_end = pd.Timestamp("2024-06-30")
evaluation_origins = [
    t for t in origins if t > initial_train_end
]

forecast_rows = []

for origin in evaluation_origins:
    # Chỉ dùng target đã thực sự có sẵn tại origin.
    available_train = supervised[
        (supervised["origin_time"] < origin)
        & (supervised["target_time"] <= origin)
    ]

    current = supervised[
        supervised["origin_time"] == origin
    ]

    if len(available_train) < 100 or current.empty:
        continue

    estimator = clone(base_estimator)
    estimator.fit(
        available_train[feature_cols],
        available_train["target"],
    )

    prediction = estimator.predict(current[feature_cols])

    for row, pred in zip(current.itertuples(), prediction):
        forecast_rows.append({
            "origin_time": row.origin_time,
            "target_time": row.target_time,
            "actual": row.target,
            "prediction": float(pred),
        })

forecasts = pd.DataFrame(forecast_rows)
print(forecasts.head())
```

Điều kiện target_time <= origin thể hiện nhãn train đã có sẵn khi phát dự báo. Nếu dữ liệu có publication delay, thay bằng cột label_available_time và yêu cầu label_available_time <= origin. Nếu target được xác định bằng khoảng tương lai, dùng thời điểm hoàn tất toàn bộ label window.

Ví dụ trên refit model ở mọi origin để minh họa. Nếu production chỉ refit hàng tuần, hãy fit lại theo lịch đó và dùng cùng model version ở các origin giữa hai lần refit.

### 9.2. Sliding-window backtest

Để chỉ dùng W quan sát gần nhất, thêm điều kiện giới hạn train:

```python
window_start = origin - pd.Timedelta(days=365)

available_train = supervised[
    (supervised["origin_time"] < origin)
    & (supervised["origin_time"] >= window_start)
    & (supervised["target_time"] <= origin)
]
```

Với dữ liệu không đều, cửa sổ theo thời lượng lịch thường khác cửa sổ theo số hàng. Chọn đúng cách giống production.

### 9.3. Fixed-origin forecast nhiều bước

Nếu cần dự báo 7 ngày tiếp theo từ một origin duy nhất, chỉ tạo một lần forecast vector hoặc lặp autoregressive mà không đưa actual tương lai vào input. Không được dùng value thật của ngày thứ nhất trong horizon để dự báo ngày thứ hai nếu hệ thống tại origin không biết giá trị đó.

Nếu dùng rolling-origin mỗi ngày, giá trị actual của ngày trước có thể được dùng ở origin ngày sau sau khi đã quan sát/công bố. Hai protocol cho ra metric khác nhau và cần báo riêng.

## 10. Dữ liệu panel: nhiều chuỗi cùng thời gian

### 10.1. Split theo thời gian chung

Panel time series có nhiều entity (cửa hàng, thiết bị, khách hàng, trạm đo), mỗi entity có chuỗi riêng. Nếu deployment dự báo tương lai cho tất cả entity đã biết, thường dùng timestamp cutoff chung:
- Tất cả entity ở các thời điểm trước cutoff thuộc train.
- Tất cả entity trong giai đoạn tiếp theo thuộc validation/test.
- Không để một entity có timestamp tương lai trong train khi entity khác ở cùng timestamp nằm trong test, nếu điều đó làm lộ trạng thái hệ thống chung.

Lag/rolling features phải group theo entity:

```python
panel = panel.sort_values(["entity_id", "timestamp"]).copy()

panel["lag_1"] = (
    panel.groupby("entity_id")["value"].shift(1)
)

panel["rolling_mean_7"] = (
    panel.groupby("entity_id")["value"]
    .transform(
        lambda series: series.rolling(7, min_periods=7).mean()
    )
)
```

Không tính rolling mean trên toàn dataframe rồi để cửa sổ chạy từ entity này sang entity khác.

### 10.2. Tương lai của entity đã biết và entity mới

Hai câu hỏi khác nhau:
- **Known entities, future timestamps:** entity có thể xuất hiện trong train, nhưng timestamp test phải ở tương lai.
- **Unseen entities:** một số entity hoàn toàn không xuất hiện trong train. Cần group holdout theo entity, đồng thời vẫn bảo đảm thứ tự thời gian phù hợp.

Nếu cần tổng quát hóa sang entity mới trong tương lai, có thể thiết kế hai chiều holdout: entity disjoint và temporal cutoff. Cần đủ entity để tạo các tập có ý nghĩa; một random split theo hàng không mô phỏng được mục tiêu này.

### 10.3. Global model và local model

Global model học chung từ nhiều entity; local model fit riêng từng entity. Với global model, split theo timestamp chung thường phù hợp khi dự báo tương lai cho các entity đã biết. Nếu entity mới là mục tiêu, phải có đánh giá entity holdout. Với local model, backtest riêng từng entity rồi tổng hợp metric theo entity, tránh để chuỗi dài chi phối toàn bộ kết quả.

## 11. Baseline và metric cho backtesting

### 11.1. Baseline bắt buộc

So sánh model phức tạp với các baseline đơn giản:
- **Naive:** dự báo giá trị gần nhất đã quan sát.
- **Seasonal naive:** dự báo bằng giá trị cùng mùa vụ trước, ví dụ cùng giờ hôm qua hoặc cùng ngày tuần trước.
- **Drift:** ngoại suy xu hướng trung bình từ quá khứ.
- **Moving average:** dùng trung bình một cửa sổ lịch sử.
- **Domain baseline:** quy tắc hiện có trong hệ thống vận hành.

Một model chỉ có ý nghĩa nếu cải thiện baseline trên các origin và horizon phù hợp, không chỉ ở một giai đoạn thuận lợi.

### 11.2. MAE và RMSE

Với actual $y_i$ và prediction $\hat y_i$:

$$
\mathrm{MAE}
=
\frac{1}{N}\sum_{i=1}^{N}|y_i-\hat y_i|,
$$

$$
\mathrm{RMSE}
=
\sqrt{
\frac{1}{N}\sum_{i=1}^{N}(y_i-\hat y_i)^2
}.
$$

MAE dễ diễn giải theo đơn vị target và ít nhạy với outlier hơn RMSE. RMSE phạt sai số lớn mạnh hơn.

### 11.3. MAPE và sMAPE

MAPE:

$$
\mathrm{MAPE}
=
\frac{100}{N}
\sum_i
\left|
\frac{y_i-\hat y_i}{y_i}
\right|.
$$

MAPE không ổn định hoặc không xác định khi $y_i$ bằng 0 hoặc gần 0. Không dùng nó máy móc cho doanh thu thấp, số lượt đếm thưa hoặc chuỗi có thể âm.

sMAPE có nhiều quy ước. Một dạng:

$$
\mathrm{sMAPE}
=
\frac{100}{N}\sum_i
\frac{2|y_i-\hat y_i|}
{|y_i|+|\hat y_i|}.
$$

Khi cả actual và prediction bằng 0, cần quy ước rõ giá trị đóng góp (thường là 0). sMAPE vẫn có thể khó diễn giải và không hoàn toàn khắc phục mọi vấn đề của MAPE.

### 11.4. MASE

Mean Absolute Scaled Error so sánh MAE dự báo với sai số naive trên train. Với chu kỳ mùa vụ $m$:

$$
Q_m=
\frac{1}{T-m}
\sum_{t=m+1}^{T}|y_t-y_{t-m}|,
$$

$$
\mathrm{MASE}
=
\frac{\mathrm{MAE}_{\mathrm{forecast}}}{Q_m}.
$$

$Q_m$ phải được tính từ dữ liệu train của fold, không từ test. MASE nhỏ hơn 1 nghĩa là MAE forecast thấp hơn MAE seasonal-naive trên train theo cách scale này. Nếu $Q_m=0$, MASE không xác định; cần báo trường hợp đó và chọn metric bổ sung.

### 11.5. Metric theo horizon

Với dự báo nhiều bước, không chỉ báo một MAE tổng hợp. Báo lỗi theo từng horizon:

| Horizon | MAE | RMSE | Ý nghĩa |
| --- | ---: | ---: | --- |
| $h=1$ | ... | ... | Bước gần |
| $h=2$ | ... | ... | Ngắn hạn |
| $h=7$ | ... | ... | Một chu kỳ tuần (nếu dữ liệu ngày) |
| $h=14$ | ... | ... | Trung hạn |

Sai số thường tăng theo horizon, nhưng không phải lúc nào cũng đơn điệu vì mùa vụ và cấu trúc dữ liệu. Báo thêm metric theo mùa, nhóm entity, mức target và giai đoạn drift nếu điều đó liên quan quyết định triển khai.

## 12. Tổng hợp kết quả qua nhiều origins

### 12.1. Không chỉ lấy một trung bình duy nhất

Một backtest có thể tạo hàng nghìn dự báo từ nhiều origin. Nên lưu bảng dự báo với các trường:
- origin_time
- target_time
- horizon
- entity_id nếu có panel
- actual
- prediction
- model_version
- refit_time hoặc training_cutoff

Từ đó tính metric theo từng horizon, fold/origin, entity hoặc nhóm entity, mùa vụ hoặc chế độ vận hành.

### 12.2. Trung bình fold và pooled metric

Pooled metric gộp mọi forecast point rồi tính một lần. Mean fold metric tính metric riêng từng fold rồi lấy trung bình. Hai cách có thể khác nhau nếu fold có số điểm khác nhau hoặc độ khó khác nhau.

Báo rõ cách tổng hợp. Với panel, có thể cần macro-average theo entity để mỗi entity có trọng số bằng nhau, bên cạnh micro-average theo tất cả quan sát.

### 12.3. Độ bất định và tương quan theo thời gian

Các forecast origin gần nhau thường chia sẻ phần lớn training history và có target window chồng lấn. Vì vậy không nên xem mọi lỗi là quan sát độc lập khi tạo confidence interval.

Có thể:
- Báo phân bố metric theo fold/origin.
- Bootstrap theo block thời gian thay vì từng timestamp độc lập.
- Với panel, bootstrap theo entity hoặc block entity-time tùy mục tiêu.
- Chạy nhiều cutoff/seed hợp lý.
- Báo giai đoạn thị trường/thời tiết/sự kiện bất thường riêng.

Confidence interval cần phản ánh đơn vị độc lập gần với cách triển khai tổng quát hóa. Bootstrap từng hàng có thể đánh giá thấp độ bất định khi lỗi tương quan theo thời gian.

## 13. Drift và lựa chọn chiến lược cửa sổ

### 13.1. Concept drift

Quan hệ giữa feature và target có thể thay đổi:
- Xu hướng nhu cầu thay đổi.
- Chính sách giá hoặc quy trình vận hành thay đổi.
- Cảm biến được thay thế hoặc hiệu chuẩn.
- Hành vi khách hàng thay đổi theo mùa/sự kiện.
- Dữ liệu ngoại sinh thay đổi phân phối.

Backtest nhiều origin giúp quan sát mô hình suy giảm theo thời gian. Một điểm số trung bình tốt có thể che khuất giai đoạn gần đây mà model thất bại.

### 13.2. Expanding hay sliding?

So sánh trên cùng các origin:
- Expanding dùng toàn bộ lịch sử.
- Sliding dùng một khoảng gần nhất.
- Periodic refit dùng cùng window nhưng chỉ cập nhật theo lịch.
- Có thể thêm decay/sample weighting nếu production hỗ trợ.

Chọn dựa trên metric theo thời gian và chi phí retraining. Không tự động chọn sliding vì drift; cửa sổ quá ngắn có thể bỏ mất mùa vụ dài hoặc sự kiện hiếm.

### 13.3. Chính sách cập nhật dữ liệu trễ

Nếu nhãn đến chậm, tại origin hiện tại mô hình không thể train trên các nhãn mới nhất. Backtest phải mô phỏng delay:
- Ghi label_available_time.
- Chỉ dùng hàng có nhãn đã công bố.
- Cập nhật train set khi nhãn thực sự sẵn sàng.
- Đo hiệu năng với cùng lịch cập nhật như production.

Dùng actual cuối cùng đã được hoàn tất cho mọi timestamp trong train tại từng origin có thể tạo ra thông tin mà hệ thống lúc đó chưa biết.

## 14. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Random split rất tốt, temporal split kém | Train đã thấy chế độ tương lai hoặc dữ liệu có drift | Dùng temporal backtest và phân tích theo giai đoạn |
| Validation tốt bất thường | Rolling feature centered hoặc scaler fit toàn bộ dữ liệu | Audit information set, fit transform trong từng fold |
| Model dùng dữ liệu chưa công bố | Timestamp sự kiện khác availability time | Lưu publication time/data vintage và lọc theo origin |
| Sai số test quá thấp ở horizon dài | Target window chồng lấn với train | Xác định label window và đặt gap/embargo phù hợp |
| TimeSeriesSplit cho fold không đều về thời lượng | Dữ liệu timestamp không đều | Split theo mốc thời gian thực |
| Forecast nhiều bước quá tốt | Đã đưa actual tương lai vào lag của bước sau | Phân biệt fixed-origin với rolling-origin |
| Backtest tốt nhưng production kém | Backtest refit thường xuyên hơn production | Mô phỏng đúng lịch refit/update |
| Metric gộp che lỗi ở entity nhỏ | Entity lớn có nhiều hàng chi phối | Báo micro và macro metric theo entity |
| MAPE vô hạn hoặc rất lớn | Actual bằng 0/gần 0 | Dùng MAE/MASE hoặc metric phù hợp |
| Kết quả thay đổi mạnh theo cutoff | Drift, mùa vụ hoặc ít giai đoạn đánh giá | Dùng nhiều origins và báo phân bố |
| Feature panel lẫn giữa entity | Rolling không group theo entity | Tính lag/rolling bên trong từng entity |
| Validation/test bị dùng nhiều lần để tune | Holdout đã mất tính độc lập | Khóa test cuối, dùng validation/backtest trong vùng phát triển |

## 15. Checklist xây dựng temporal backtest

### Trước khi split
- [ ] Sắp xếp theo timestamp và kiểm tra timezone.
- [ ] Xác định event time, availability time và label availability time.
- [ ] Xác định forecast origin, horizon và target window.
- [ ] Xác định tần suất đều hay không đều.
- [ ] Xác định entity/panel và mục tiêu known-entity hay unseen-entity.

### Thiết kế split
- [ ] Train trước validation, validation trước test.
- [ ] Chọn validation/test đủ dài để bao phủ mùa vụ và horizon.
- [ ] Chọn gap/embargo theo target window và publication delay.
- [ ] Với panel, áp dụng timestamp cutoff nhất quán.
- [ ] Giữ test cuối độc lập khỏi quá trình tune.

### Feature và pipeline
- [ ] Lag/rolling chỉ dùng dữ liệu đã có ở origin.
- [ ] Không dùng centered rolling hoặc backward fill từ tương lai.
- [ ] Group lag/rolling theo entity.
- [ ] Fit scaler/imputer/feature selection trong từng train fold.
- [ ] Lưu vintage của dữ liệu ngoại sinh nếu có revision.

### Backtest và báo cáo
- [ ] Chọn expanding/sliding theo deployment.
- [ ] Refit/update theo đúng lịch production.
- [ ] Phân biệt fixed-origin và rolling-origin.
- [ ] So sánh với naive/seasonal-naive baseline.
- [ ] Báo MAE/RMSE/MASE và metric theo horizon.
- [ ] Báo kết quả theo origin, entity và giai đoạn.
- [ ] Xử lý tương quan khi tạo confidence interval.
- [ ] Lưu dự báo, actual, origin, horizon và model version.

## 16. Bài tập tự kiểm tra

### Bài 1 — Chọn temporal split

Bạn có dữ liệu doanh thu theo ngày từ năm 2021 đến hết năm 2025 và muốn dự báo 14 ngày tiếp theo. Hãy đề xuất train, validation và test theo thời gian. Nêu lý do chọn độ dài test.

### Bài 2 — Xác định information set

Hệ thống phát dự báo lúc 06:00 mỗi ngày. Doanh thu ngày hôm trước chỉ được chốt lúc 08:00. Feature lag_1 lấy doanh thu ngày hôm trước. Feature này có hợp lệ lúc 06:00 không? Cần điều chỉnh như thế nào?

### Bài 3 — Tính gap

Mỗi hàng có origin $t$, target là $y_{t+7}$, và giá trị $y_t$ đã có sẵn tại origin test đầu tiên. Gap tối thiểu theo cách đánh chỉ số này là bao nhiêu hàng? Khi nào cần tăng gap?

### Bài 4 — Expanding hay sliding?

Một hệ thống dự báo nhu cầu có thay đổi mạnh sau khi chính sách giá mới được áp dụng. So sánh expanding window và sliding window. Đề xuất cách chọn window length bằng backtest.

### Bài 5 — Fixed-origin và rolling-origin

Một trung tâm vận hành cần forecast tải điện 24 giờ một lần vào 00:00, và không cập nhật forecast trong ngày. Nên đánh giá bằng fixed-origin hay rolling-origin? Nếu hệ thống phát forecast mới mỗi giờ thì protocol nào phù hợp hơn?

### Bài 6 — Phát hiện leakage trong feature

Bạn tạo rolling_mean_7 bằng rolling(7, center=True).mean() rồi dùng để dự báo giá trị ngày hiện tại. Giải thích vì sao sai và viết cách tạo rolling mean chỉ từ dữ liệu đã có tại origin.

### Bài 7 — Panel time series

Có 500 cửa hàng và doanh thu ngày của từng cửa hàng. Mục tiêu là dự báo tương lai cho chính 500 cửa hàng này. Hãy đề xuất temporal split và cách tạo lag feature. Nếu mục tiêu đổi thành cửa hàng hoàn toàn mới, cần bổ sung ràng buộc nào?

### Bài 8 — Đọc metric theo horizon

Một model có MAE lần lượt là 2, 3, 8, 15 tại horizon 1, 2, 7, 14; seasonal-naive có MAE 3, 4, 9, 14. Hãy nhận xét model có lợi ở horizon nào, baseline nào tốt hơn ở horizon nào và vì sao một MAE trung bình có thể che khuất quyết định triển khai.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Có thể dùng 2021–2024 làm vùng phát triển, một phần cuối 2024/đầu 2025 làm validation rolling-origin và giai đoạn cuối 2025 làm test. Cần điều chỉnh theo chu kỳ mùa vụ, số sự kiện và thời gian vận hành; test nên đủ dài để chứa nhiều origin và các giai đoạn khác nhau.

**Bài 2:** Không hợp lệ nếu doanh thu hôm trước chưa được công bố lúc 06:00. Dùng giá trị gần nhất đã chốt (ví dụ lag 2 theo ngày) hoặc dự báo/ước lượng có sẵn lúc 06:00; không dùng giá trị được công bố lúc 08:00.

**Bài 3:** Gap tối thiểu là 6 hàng nếu target của hàng train cuối được phép bằng $y_t$ đã có ở test origin. Nếu cần target train phải kết thúc trước origin, nhãn có publication delay, hoặc target là một cửa sổ tương lai dài hơn, tăng gap theo label window và delay.

**Bài 4:** Expanding giữ cả dữ liệu trước/sau thay đổi chính sách nên có thể bị lịch sử cũ chi phối. Sliding ưu tiên dữ liệu gần đây nhưng có thể thiếu chu kỳ dài. So sánh nhiều window length trên cùng rolling origins trong vùng validation, ghi cả quality và số dữ liệu/compute.

**Bài 5:** Dùng fixed-origin vì forecast 24 giờ được tạo một lần và không nhận actual mới trong ngày. Nếu phát forecast mới mỗi giờ khi dữ liệu mới có sẵn, dùng rolling-origin để mô phỏng cập nhật information set.

**Bài 6:** Cửa sổ centered dùng cả điểm trước và sau ngày hiện tại, nên chứa tương lai. Nếu giá trị tại origin đã quan sát, dùng series.rolling(7).mean(); nếu chỉ biết dữ liệu đến trước origin, dùng series.shift(1).rolling(7).mean().

**Bài 7:** Dùng cutoff timestamp chung cho cả 500 cửa hàng; tính lag/rolling trong từng entity_id. Nếu cần cửa hàng mới, giữ một nhóm cửa hàng hoàn toàn ngoài train và đồng thời đánh giá trên timestamp tương lai.

**Bài 8:** Model tốt hơn seasonal-naive ở horizon 1, 2 và 7 (MAE thấp hơn), nhưng kém hơn ở horizon 14 (15 so với 14). Cần xem metric theo horizon và chi phí theo quyết định; một trung bình có thể che việc model không đạt yêu cầu ở horizon quan trọng nhất.

</details>

## 17. Tài liệu tham khảo

- [Forecasting: Principles and Practice — Time series cross-validation](https://otexts.com/fpp3/tscv.html): nguyên lý rolling forecasting origin và đánh giá chuỗi thời gian.
- [scikit-learn — TimeSeriesSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html): temporal cross-validation, gap, test_size và max_train_size.
- [Forecasting: Principles and Practice — Evaluating forecast accuracy](https://otexts.com/fpp3/accuracy.html): MAE, RMSE, MAPE, MASE và đánh giá dự báo.
- [Forecasting: Principles and Practice — The forecaster's information set](https://otexts.com/fpp3/forecasting-regression.html): thông tin dự báo và biến giải thích.
- [sktime — Forecasting Model Selection](https://www.sktime.net/en/stable/examples/forecasting/model_selection.html): đánh giá và lựa chọn mô hình dự báo theo thời gian.

Các thư viện có thể cung cấp splitter và metric khác nhau, nhưng không công cụ nào tự xác định được information set hoặc publication delay của nghiệp vụ. Người thiết kế phải định nghĩa origin, target và availability trước khi chọn API.

## Tổng kết

Temporal split giữ thứ tự quá khứ → tương lai; rolling-origin backtesting lặp lại quá trình dự báo tại nhiều origin để đo hiệu năng qua thời gian. Một protocol đúng phải xác định forecast origin, horizon, information set, label availability, gap/embargo và lịch refit/update. Expanding window tận dụng toàn bộ lịch sử; sliding window ưu tiên dữ liệu gần đây; fixed-origin và rolling-origin trả lời những câu hỏi vận hành khác nhau.

Hãy tạo lag/rolling features chỉ từ thông tin đã có, fit preprocessing trong từng train fold, giữ test cuối độc lập, so sánh với naive/seasonal-naive baseline và báo metric theo horizon/origin/entity. Một con số trung bình không thể thay thế việc kiểm tra mô hình ở đúng thời điểm và đúng cách hệ thống sẽ phát dự báo.

