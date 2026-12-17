# Tạo cửa sổ trượt, lag feature và nhãn mà không rò rỉ tương lai

Mô hình chuỗi thời gian học từ các quan sát có thứ tự theo thời gian. Khi tạo dữ liệu huấn luyện, ta thường biến một chuỗi dài thành nhiều mẫu bằng cách lấy các đoạn lịch sử liên tiếp, tạo lag features và gắn nhãn ở một thời điểm tương lai. Công việc này tưởng đơn giản nhưng rất dễ tạo **future leakage** nếu input vô tình chứa dữ liệu chỉ có sau thời điểm dự báo.

Nguyên tắc nền tảng là xác định rõ **forecast origin** (thời điểm ra dự báo). Tại origin \(t\), mô hình chỉ được sử dụng những giá trị đã thực sự sẵn có tại thời điểm đó để dự báo một hoặc nhiều thời điểm sau. Mọi cửa sổ, lag, rolling statistic, target, phép chuẩn hóa và cách chia tập phải tuân theo cùng quy tắc thời gian này.

Ví dụ, nếu lúc 10:00 cần dự báo doanh số lúc 11:00, dữ liệu doanh số lúc 10:30 không được xuất hiện trong feature, kể cả khi bảng dữ liệu cuối ngày đã có sẵn giá trị đó. Một cột có timestamp trước origin cũng chưa chắc đã sẵn có nếu dữ liệu được ghi nhận hoặc công bố trễ.

Bài học thuộc chương **Chuỗi thời gian** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào cách chuyển dữ liệu chuỗi thời gian thành mẫu supervised learning mà không làm rò rỉ thông tin tương lai.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định forecast origin, lookback window và forecast horizon.
2. Tạo sliding window, rolling window và expanding window.
3. Xây dựng lag features và rolling statistics đúng thời điểm.
4. Căn chỉnh nhãn cho one-step, multi-step và multi-horizon forecasting.
5. Chia dữ liệu theo thời gian trước khi fit preprocessing và tạo sample.
6. Phân biệt context lịch sử hợp lệ ở validation/test với việc dùng target tương lai.
7. Xử lý panel data, nhiều series, timestamp không đều và dữ liệu đến trễ.
8. Phát hiện leakage từ rolling features, scaling, interpolation, target alignment và random split.
9. Viết pipeline Python/Pandas/PyTorch có kiểm tra thời gian và group boundaries.

## 1. Đặt mốc thời gian trước khi tạo mẫu

Một bảng chuỗi thời gian thường có timestamp \(t\), các biến đầu vào \(\mathbf x_t\) và target \(y_t\):

\[
\mathcal D=\{(t,\mathbf x_t,y_t)\}_{t=1}^{T}.
\]

Ta cần xác định thời điểm mô hình đưa ra dự báo. Gọi \(o\) là forecast origin và \(h\) là horizon. Mục tiêu đơn giản:

\[
\hat y_{o+h}=f_\theta(\mathcal I_o),
\]

trong đó \(\mathcal I_o\) là tập thông tin thực sự có sẵn tại origin \(o\).

Với dữ liệu được cập nhật tức thời, \(\mathcal I_o\) có thể gồm các quan sát đến \(o\). Với dữ liệu có độ trễ, nó chỉ gồm những quan sát đã được công bố trước hoặc tại thời điểm ra dự báo.

### 1.1. Event time và availability time

Cần phân biệt:

- **Event time:** thời điểm sự kiện xảy ra hoặc giá trị mô tả.
- **Availability time:** thời điểm hệ thống thực sự nhận được giá trị đó.

Ví dụ, doanh thu của ngày thứ Hai chỉ được chốt và công bố vào sáng thứ Ba. Nếu dự báo được tạo vào cuối ngày thứ Hai, giá trị doanh thu cuối cùng của ngày thứ Hai chưa sẵn có dù cột dữ liệu mang ngày thứ Hai.

Một feature chỉ hợp lệ khi availability time không muộn hơn forecast origin:

\[
\operatorname{available\_at}(x_j)\le o.
\]

Đây là nguyên tắc quan trọng với dữ liệu tài chính, kinh doanh, thời tiết, cảm biến truyền qua mạng và báo cáo vận hành.

### 1.2. Lookback và horizon

- **Lookback length \(L\):** số bước lịch sử dùng làm input.
- **Forecast horizon \(h\):** số bước từ origin đến target.
- **Stride \(s\):** khoảng cách giữa hai forecast origins liên tiếp khi tạo mẫu.

Ví dụ với \(L=4\), \(h=2\):

~~~text
Time:      1   2   3   4   5   6   7
Input:     [--- lịch sử ---]
Origin:                    ^
Target:                        ^
~~~

Nếu origin là thời điểm 5, input gồm các quan sát 2, 3, 4, 5 và target là thời điểm 7. Mọi feature của input phải sẵn có tại origin 5.

### 1.3. Ví dụ bảng thời gian

| Thời điểm | Giá trị quan sát | Vai trò nếu origin = 5, horizon = 2 |
|---:|---:|---|
| 1 | 12 | Lịch sử |
| 2 | 14 | Lịch sử |
| 3 | 13 | Lịch sử |
| 4 | 16 | Lịch sử |
| 5 | 15 | Origin, đã quan sát |
| 6 | 18 | Tương lai, chưa được dùng |
| 7 | 17 | Target cần dự báo |

Tại origin 5, dùng giá trị ở thời điểm 6 làm feature sẽ gây leakage, dù target là thời điểm 7.

## 2. Sliding window và cách tạo supervised samples

Sliding window chuyển một chuỗi dài thành nhiều cặp input-target. Với chuỗi một biến \(y_1,\ldots,y_T\), lookback \(L\), horizon \(h\) và stride \(s\):

\[
X_i=[y_i,y_{i+1},\ldots,y_{i+L-1}],
\]

\[
Y_i=y_{i+L-1+h}.
\]

Forecast origin của mẫu \(i\) là \(o_i=i+L-1\). Công thức trên giả định giá trị tại origin đã được quan sát trước khi dự báo.

### 2.1. Ví dụ one-step forecasting

Với chuỗi:

\[
[10,12,11,13,15,14,16]
\]

và lookback \(L=3\), horizon \(h=1\), ta có:

| Input window | Target |
|---|---:|
| [10, 12, 11] | 13 |
| [12, 11, 13] | 15 |
| [11, 13, 15] | 14 |
| [13, 15, 14] | 16 |

Mẫu thứ nhất dùng ba giá trị đầu để dự báo giá trị tiếp theo. Mỗi lần dịch cửa sổ một bước tạo thêm một mẫu.

### 2.2. Multi-step forecasting

Nếu cần dự báo \(H\) bước liên tiếp sau origin, target là vector:

\[
\mathbf Y_i=
[y_{o_i+1},y_{o_i+2},\ldots,y_{o_i+H}].
\]

Ví dụ \(L=3\), \(H=2\):

| Input | Target vector |
|---|---|
| [10, 12, 11] | [13, 15] |
| [12, 11, 13] | [15, 14] |
| [11, 13, 15] | [14, 16] |

Cần xác định rõ mô hình dự báo cả vector trực tiếp (direct multi-output), hay dự báo từng bước và dùng dự đoán trước làm input cho bước sau (recursive). Hai cách có cấu trúc lỗi và yêu cầu inference khác nhau.

### 2.3. Sliding window với nhiều feature

Với \(\mathbf x_t\in\mathbb R^F\), input có shape:

\[
X_i\in\mathbb R^{L\times F}.
\]

Batch gồm \(B\) windows có shape:

\[
X\in\mathbb R^{B\times L\times F}.
\]

Target có thể là scalar \([B]\), vector nhiều horizon \([B,H]\), hoặc nhiều biến mục tiêu \([B,H,K]\).

Cần thống nhất trục trong code. Một số thư viện dùng \([B,F,L]\) thay vì \([B,L,F]\); hoán đổi nhầm trục có thể khiến model xem feature dimension là thời gian.

### 2.4. Stride và số lượng cửa sổ

Stride điều khiển khoảng cách giữa các origin:

- \(s=1\): mọi thời điểm đủ lịch sử đều tạo một sample.
- \(s=2\): bỏ qua một origin giữa hai mẫu.
- \(s=L\): cửa sổ gần như không chồng lấn nếu horizon phù hợp.

Với chuỗi đều, lookback \(L\), horizon \(H\), stride \(s\), số mẫu multi-step trực tiếp là:

\[
N_{\mathrm{windows}}
=
\left\lfloor
\frac{T-L-H}{s}
\right\rfloor+1
\]

nếu \(T\ge L+H\), và bằng 0 nếu không đủ dữ liệu.

Cửa sổ chồng lấn không tự động là leakage. Nó là cách tạo nhiều forecast origins. Leakage xảy ra khi target tương lai lọt vào input hoặc khi các cửa sổ liên quan bị chia giữa train/test trái với mục tiêu đánh giá.

## 3. Lag features

Lag feature là giá trị quá khứ của một biến. Với chuỗi \(y_t\):

\[
\operatorname{lag}_k(t)=y_{t-k}.
\]

Một feature table có thể chứa:

| Timestamp | Giá trị y(t) | lag_1 | lag_2 | lag_7 |
|---:|---:|---:|---:|---:|
| 8 | 20 | 18 | 17 | 12 |
| 9 | 21 | 20 | 18 | 14 |
| 10 | 19 | 21 | 20 | 13 |

Nếu origin \(t\) đã quan sát \(y_t\), lag_1 là \(y_{t-1}\). Nếu dự báo \(y_t\) trước khi quan sát \(y_t\), feature ở hàng target \(t\) phải chỉ dùng đến \(t-1\).

### 3.1. Chọn lag theo chu kỳ

Lag có thể phản ánh:

- Lag ngắn: thay đổi gần đây, ví dụ 1, 2, 3 bước.
- Lag theo ngày/tuần: ví dụ 24 bước với dữ liệu giờ có chu kỳ ngày, 7 bước với dữ liệu ngày có chu kỳ tuần.
- Lag theo mùa: 12 tháng với dữ liệu tháng nếu có chu kỳ năm.
- Lag theo nghiệp vụ: độ trễ đặt hàng, giao hàng, phản hồi hoặc tác động chính sách.

Lag phù hợp phụ thuộc tần suất dữ liệu và quy luật thực tế. Không nên chọn lag chỉ vì metric trên test tốt; lựa chọn feature/hyperparameter phải dùng train/validation theo protocol.

### 3.2. Lag cho nhiều biến

Nếu có các biến \(x_t^{(1)},x_t^{(2)},\ldots,x_t^{(F)}\), có thể tạo lag cho từng biến:

\[
\mathbf z_t=
[
\mathbf x_t,
\mathbf x_{t-1},
\mathbf x_{t-2},
\ldots,
\mathbf x_{t-L+1}
].
\]

Nhưng cần xác định từng biến có availability time nào. Một biến ngoại sinh có thể được biết trước (lịch ngày lễ, lịch khuyến mãi đã lên kế hoạch), trong khi biến khác chỉ được đo sau khi thời điểm xảy ra. Không thể áp cùng một quy tắc cho tất cả cột.

### 3.3. Lead và leakage

Lead feature dùng giá trị tương lai:

\[
\operatorname{lead}_k(t)=y_{t+k}.
\]

Lead thường hữu ích để tạo target hoặc kiểm tra alignment, nhưng không được đưa vào input của forecast origin \(t\) nếu giá trị đó chưa sẵn có.

Ví dụ, dùng shift âm để tạo nhãn next-step là hợp lệ; dùng cùng cột shift âm làm feature là leakage. Ý nghĩa phụ thuộc cột được dùng làm input hay label, không chỉ phụ thuộc hàm shift.
## 4. Rolling statistics và expanding features

Rolling feature tổng hợp một vùng lịch sử, ví dụ trung bình, độ lệch chuẩn, min/max hoặc tổng trong \(W\) bước.

Với origin \(t\) đã quan sát, rolling mean của \(W\) giá trị gần nhất:

\[
\operatorname{rollmean}_{W}(t)
=
\frac{1}{W}\sum_{j=0}^{W-1}y_{t-j}.
\]

Nếu feature được gắn vào target tại thời điểm \(t\) trước khi \(y_t\) được biết, phải dịch cửa sổ để chỉ dùng dữ liệu đến \(t-1\):

\[
\operatorname{rollmean}^{\mathrm{pre}}_{W}(t)
=
\frac{1}{W}\sum_{j=1}^{W}y_{t-j}.
\]

### 4.1. Rolling mean, std, min và max

Các thống kê thường dùng:

- Mean: mức trung bình gần đây.
- Standard deviation: biến động cục bộ.
- Min/max: biên độ gần đây.
- Sum: tổng theo cửa sổ, hữu ích với count hoặc demand.
- Median/quantile: thống kê bền vững hơn với outlier.
- Difference: thay đổi giữa các bước.
- Exponentially weighted mean: nhấn mạnh quan sát gần đây.

Mỗi feature phải gắn với một origin rõ ràng. Rolling window mặc định có thể bao gồm giá trị ở hàng hiện tại; đó là hợp lệ nếu giá trị đã sẵn có trước lúc dự báo, nhưng leakage nếu hàng hiện tại chính là target chưa biết.

### 4.2. Expanding window

Expanding statistic dùng toàn bộ lịch sử từ đầu chuỗi đến origin:

\[
\operatorname{expmean}(t)
=
\frac{1}{t}\sum_{j=1}^{t}y_j.
\]

Nó có thể tóm tắt mức nền dài hạn, nhưng cần kiểm soát cách khởi tạo và thay đổi theo thời gian. Nếu dữ liệu có drift, expanding mean có thể phản ứng chậm; rolling mean nhạy hơn với điều kiện gần đây.

### 4.3. Difference và percent change

Sai phân bậc một:

\[
\Delta y_t=y_t-y_{t-1}.
\]

Tỷ lệ thay đổi:

\[
r_t=\frac{y_t-y_{t-1}}{y_{t-1}},
\]

hoặc log return khi \(y_t>0\):

\[
r_t^{\log}=\log y_t-\log y_{t-1}.
\]

Các feature này chỉ dùng giá trị hiện tại nếu giá trị đó đã có tại forecast origin. Khi target là \(y_t\) và dự báo trước thời điểm \(t\), phải xây dựng sai phân từ các giá trị đến \(t-1\), hoặc định nghĩa origin ở \(t-1\).

### 4.4. Rolling feature trong Pandas

Với dự báo target tại cùng hàng \(t\), giả sử chỉ dữ liệu đến \(t-1\) được phép dùng:

~~~python
df = df.sort_values("timestamp").copy()

df["lag_1"] = df["y"].shift(1)
df["lag_7"] = df["y"].shift(7)

df["rolling_mean_7"] = (
    df["y"].shift(1).rolling(window=7, min_periods=7).mean()
)
df["rolling_std_7"] = (
    df["y"].shift(1).rolling(window=7, min_periods=7).std()
)
~~~

Shift trước rolling đảm bảo hàng \(t\) chỉ dùng \(y_{t-1},\ldots,y_{t-7}\). Nếu forecast origin đã quan sát \(y_t\) và target là \(y_{t+1}\), rolling feature có thể kết thúc tại \(t\). Khi đó cần căn target và feature theo origin, không dùng máy móc một mẫu code cho mọi định nghĩa.

### 4.5. Rolling theo thời lượng thay vì số hàng

Với timestamp không đều, rolling 24 rows không nhất thiết là 24 giờ. Có thể dùng time-based window như 24 giờ, nhưng cần:

- Timestamp có timezone rõ ràng.
- Quy tắc bao gồm/loại trừ biên cửa sổ.
- Không dùng bản ghi có availability time sau origin.
- Xử lý duplicate timestamps và missing intervals.
- Kiểm tra khoảng thời gian thực tế giữa các quan sát.

Nếu dữ liệu đến trễ hoặc có late-arriving events, rolling theo event time đơn thuần có thể vẫn gây leakage.

## 5. Căn chỉnh target và forecast horizon

Target alignment là bước dễ sai nhất khi tạo sample. Cần ghi rõ input kết thúc ở đâu và target bắt đầu ở đâu.

### 5.1. One-step target

Nếu input window chứa \(L\) quan sát đến origin \(o\), one-step target:

\[
Y_o=y_{o+1}.
\]

Trong mảng NumPy, input bắt đầu tại \(i\), kết thúc tại \(i+L-1\); target là \(y_{i+L}\).

### 5.2. Fixed-horizon target

Nếu dự báo \(h\) bước:

\[
Y_o=y_{o+h}.
\]

Ví dụ horizon 3 nghĩa là dự báo tại thời điểm thứ ba sau origin, không phải dự báo ba giá trị liên tiếp. Cần ghi rõ định nghĩa horizon trong tên config và báo cáo.

### 5.3. Multi-horizon target

Dự báo \(H\) bước:

\[
\mathbf Y_o=
[y_{o+1},y_{o+2},\ldots,y_{o+H}].
\]

Loss có thể tính trung bình trên mọi horizon hoặc gán trọng số theo khoảng cách:

\[
L=
\frac{1}{H}\sum_{h=1}^{H}
w_h\,\ell(\hat y_{o+h},y_{o+h}).
\]

Nếu \(w_h\) không đồng đều, phải ghi rõ mục tiêu ưu tiên forecast horizon nào. Metric cũng nên báo riêng theo từng horizon vì lỗi thường tăng khi dự báo xa hơn.

### 5.4. Direct, recursive và multi-output

- **Direct:** huấn luyện một mô hình riêng cho mỗi horizon hoặc một head cho horizon được chọn.
- **Recursive:** dự báo bước kế tiếp, sau đó dùng dự đoán làm input cho bước sau.
- **Multi-output:** một lần forward trả về vector nhiều horizon.

Recursive có thể tích lũy sai số; direct cần nhiều mô hình hoặc nhiều output heads; multi-output học quan hệ giữa các horizon nhưng cần đủ dữ liệu và thiết kế loss phù hợp.

Không tạo target bằng cách lấy giá trị tương lai từ input window. Target có thể được đọc từ dữ liệu tương lai trong dataset để tính loss, nhưng không được ghép vào tensor input.

## 6. Cửa sổ cho dữ liệu nhiều chuỗi (panel time series)

Panel data gồm nhiều series có ID riêng, ví dụ doanh số của nhiều cửa hàng, cảm biến của nhiều máy hoặc chỉ số của nhiều người dùng.

Mỗi series cần được sắp xếp riêng theo thời gian. Không được tạo lag/window xuyên qua ranh giới giữa hai ID.

~~~text
Store A: A1 -> A2 -> A3 -> A4
Store B: B1 -> B2 -> B3 -> B4

Không được tạo window: [A2, A3, B1]
~~~

Khi tạo group-wise features, dùng groupby theo ID trước khi shift/rolling. Khi tạo window tensor, lặp trong từng group hoặc dùng sampler giữ đúng thứ tự.

### 6.1. Grouped lag trong Pandas

~~~python
df = df.sort_values(["series_id", "timestamp"]).copy()

df["lag_1"] = (
    df.groupby("series_id", sort=False)["y"].shift(1)
)
df["lag_7"] = (
    df.groupby("series_id", sort=False)["y"].shift(7)
)
df["rolling_mean_7"] = (
    df.groupby("series_id", sort=False)["y"]
      .transform(lambda s: s.shift(1).rolling(7, min_periods=7).mean())
)
~~~

Group boundary phải được giữ khi split, nếu mục tiêu là đánh giá series mới. Nếu mục tiêu là dự báo tương lai trên các series đã biết, có thể chia theo thời gian trong từng series nhưng phải bảo đảm target không vượt cutoff.

### 6.2. Static và known-future covariates

Panel forecasting có thể có:

- **Static features:** vùng, loại cửa hàng, loại máy; không thay đổi theo thời gian.
- **Observed historical features:** giá trị chỉ đo được sau khi thời điểm xảy ra.
- **Known-future features:** lịch, ngày lễ, ca làm, giá đã lên kế hoạch nếu thực sự biết trước.

Known-future không phải leakage nếu availability time của nó trước origin. Nhưng một feature được ghi là “planned price” có thể bị cập nhật sau origin; cần dùng snapshot lịch sử hoặc versioned data để tái tạo đúng thông tin từng thời điểm.

## 7. Timestamp không đều, missing values và dữ liệu đến trễ

Nhiều thuật toán window giả định bước thời gian đều. Nếu quan sát đến không đều, shift(1) có nghĩa là “bản ghi trước” chứ không nhất thiết là “một giờ trước”.

### 7.1. Resample về lưới đều

Có thể resample dữ liệu theo giờ/ngày nếu nghiệp vụ cho phép. Khi đó cần xác định:

- Aggregation cho mỗi bin: mean, sum, last, max...
- Bin đóng/mở ở biên nào.
- Missing bin được giữ NaN, impute hay gắn cờ.
- Timestamp đại diện đầu hay cuối bin.
- Giá trị chỉ sẵn có sau khi bin đóng hay được cập nhật liên tục.

Không được dùng giá trị tổng kết của cả bin trước khi bin kết thúc nếu forecast origin nằm giữa bin.

### 7.2. Missing values

Các cách xử lý phổ biến:

- Forward fill: dùng giá trị gần nhất trong quá khứ.
- Imputation bằng statistic train: median/mean đã fit trên train.
- Interpolation: có thể dùng cả điểm trước và sau, vì vậy interpolation hai chiều thường gây leakage ở thời điểm thực.
- Missingness indicator: thêm cờ cho biết giá trị bị thiếu.
- Model xử lý missing trực tiếp: nếu kiến trúc và objective hỗ trợ.

Backward fill hoặc interpolation sử dụng điểm tương lai không phù hợp với forecasting online trừ khi giá trị tương lai đã thực sự có sẵn theo nghiệp vụ.

### 7.3. Dữ liệu công bố trễ và revised values

Một số nguồn dữ liệu sửa lại giá trị lịch sử sau khi công bố. Nếu dùng bản dữ liệu đã được chỉnh sửa cuối cùng để mô phỏng dự báo trong quá khứ, mô hình có thể nhìn thấy thông tin chưa có ở thời điểm đó.

Cần lưu vintage/snapshot hoặc availability timestamp để dựng lại dữ liệu đúng thời điểm. Nếu không có, phải ghi rõ giới hạn backtest và không khẳng định đã mô phỏng hoàn toàn môi trường online.

## 8. Các kiểu leakage thường gặp khi tạo window

1. **Target leakage:** target hoặc một biến suy ra trực tiếp từ target lọt vào input.
2. **Future feature leakage:** rolling/lag/aggregate dùng dữ liệu sau origin.
3. **Split leakage:** cửa sổ liên quan hoặc cùng recording/series bị chia sang nhiều tập trái mục tiêu.
4. **Preprocessing leakage:** scaler, imputer, feature selector hoặc decomposition được fit trên toàn bộ dữ liệu.
5. **Temporal leakage:** dữ liệu có availability time sau origin được xem như đã biết.
6. **Group leakage:** lag/window nối qua hai series, speaker, device hoặc entity khác nhau.
7. **Label construction leakage:** target được tạo sai offset hoặc dùng cột tương lai trong feature.
8. **Revision leakage:** dùng bản dữ liệu lịch sử đã được cập nhật sau forecast origin.

### 8.1. Một lỗi shift phổ biến

Nếu muốn dự báo \(y_{t+1}\) từ dữ liệu đến \(t\), thì:

- Feature có thể chứa \(y_t\) nếu \(y_t\) đã được quan sát.
- Label là \(y_{t+1}\).
- Rolling mean có thể kết thúc tại \(t\).
- Không dùng \(y_{t+1}\) trong rolling feature hoặc normalization được tính trên toàn bộ sequence.

Nếu muốn dự báo \(y_t\) trước khi quan sát \(y_t\), thì feature chỉ kết thúc tại \(t-1\). Hai định nghĩa khác nhau một bước nhưng tạo ra pipeline khác nhau.

### 8.2. Window overlap không phải lúc nào cũng leakage

Trong rolling-origin evaluation, test forecast ở origin mới có thể dùng các quan sát thực tế đã xuất hiện trước origin, kể cả chúng từng nằm trong vùng train. Đây là thông tin lịch sử hợp lệ.

Nhưng không được:

- Dùng target của origin tương lai làm feature trước khi nó xảy ra.
- Chia random các windows chồng lấn để train và test có các đoạn target gần như trùng nhau khi mục tiêu là đánh giá tương lai.
- Fit scaler trên test/future values.
- Dùng test metric để chọn lookback, lag hoặc rolling window.

Phải mô tả protocol split thay vì áp một quy tắc “không được overlap” cho mọi bài toán.
## 9. Chia train, validation và test theo thời gian

Với forecasting, thường cần temporal split theo cutoff. Ví dụ:

~~~text
Thời gian ---------------------------------------------------->

|----------- Train -----------|---- Validation ----|---- Test ----|
                              ^                    ^
                         cutoff 1              cutoff 2
~~~

Mẫu train chỉ có target nằm trong vùng train. Mẫu validation có target trong vùng validation. Mẫu test có target trong vùng test. Input history của validation/test có thể lấy từ quá khứ trước origin nếu dữ liệu đó đã sẵn có khi dự báo.

### 9.1. Split trước khi fit preprocessing

Quy trình an toàn:

1. Xác định temporal cutoff hoặc group holdout.
2. Tạo train/validation/test boundaries trên raw timestamps.
3. Fit scaler/imputer/encoder chỉ trên phần train được phép.
4. Transform validation/test bằng tham số đã fit.
5. Tạo windows sao cho target của từng sample thuộc đúng split.
6. Cho phép context lịch sử vượt qua ranh giới split nếu protocol rolling-origin cho phép và đó là dữ liệu đã quan sát.
7. Đánh giá test một lần sau khi đã khóa lựa chọn.

Không fit scaler trên toàn bộ chuỗi trước khi chia tập. Mean/std của tương lai có thể tiết lộ distribution shift và thay đổi representation của train.

### 9.2. Hai protocol đánh giá khác nhau

**Independent holdout series:** test gồm các series/entity chưa xuất hiện trong train. Không dùng lịch sử của cùng entity nếu đó là entity mới hoàn toàn; split theo group.

**Rolling-origin forecasting:** model được huấn luyện đến cutoff, rồi dự báo ở nhiều origin tương lai. Tại mỗi origin, dữ liệu đã thực sự quan sát trước đó có thể được dùng làm context. Nếu hệ thống cập nhật model định kỳ, cần mô phỏng đúng lịch retraining và availability.

Với validation, có thể dùng expanding-window validation: train đến thời điểm A, validate trên B; sau đó train đến C, validate trên D. Cách này phản ánh nhiều giai đoạn thời gian và giảm phụ thuộc vào một cutoff.

### 9.3. Context history vượt ranh giới train/validation

Giả sử train kết thúc tại ngày 100 và validation bắt đầu ngày 101. Để dự báo ngày 101 với lookback 7 ngày, có thể dùng ngày 95–100 làm input history nếu các giá trị này đã được quan sát. Target vẫn là ngày 101.

Điều này không phải leakage: mô hình đang sử dụng lịch sử có sẵn tại thời điểm dự báo. Tuy nhiên, không được dùng target validation ngày 101 để tạo feature cho forecast ngày 101; và scaler vẫn phải được fit trên train.

### 9.4. Purge và embargo khi cần

Trong một số bài toán, label window kéo dài nhiều bước hoặc mẫu có horizon chồng lấn. Có thể cần purge các training samples có target interval giao với validation/test hoặc thêm embargo gap để giảm phụ thuộc giữa các tập.

Ví dụ, nếu mỗi sample dự báo tổng doanh thu trong 30 ngày sau origin, target intervals của các origin sát nhau có thể chồng lấn. Quy tắc purge phải dựa trên target interval và deployment objective, không chỉ dựa trên số hàng.

## 10. Kiểm tra leakage bằng quy tắc và thí nghiệm

### 10.1. Kiểm tra thời gian input-target

Với mỗi sample, lưu origin và target timestamps. Kiểm tra:

\[
\max(\text{input availability times})\le \text{origin}
\]

và:

\[
\text{target time}>\text{origin}.
\]

Với multi-horizon, mọi target timestamp phải ở sau origin. Với feature known-future, phải dùng availability time thay vì chỉ event timestamp.

### 10.2. Future perturbation test

Giữ nguyên dữ liệu đến origin \(o\), thay đổi mọi giá trị sau \(o\), rồi chạy lại pipeline tạo features và model. Prediction tại \(o\) phải không đổi nếu pipeline hoàn toàn causal và không có bước preprocessing phụ thuộc tương lai.

Nếu prediction thay đổi, kiểm tra:

- Rolling/interpolation có dùng future rows không.
- Normalization/decomposition có fit trên toàn chuỗi không.
- Feature join có ghép nhầm timestamp không.
- Có aggregate toàn bộ sequence hoặc batch không.
- Có state/cache được tạo từ đoạn tương lai không.

### 10.3. Shift test

Tạo một chuỗi tăng đều dễ quan sát, ví dụ \(y_t=t\). Khi lookback \(L=3\), horizon \(h=1\), sample đầu phải có input [1,2,3] và target 4. Nếu target lại là 3 hoặc 5, offset đang sai.

Synthetic monotonic sequence không chứng minh pipeline không leakage hoàn toàn, nhưng rất hiệu quả để phát hiện off-by-one và nhầm chiều shift.

### 10.4. Feature audit

Với từng feature, ghi:

- Công thức.
- Source columns.
- Event time.
- Availability time.
- Lookback window.
- Có dùng current row không.
- Có dùng future rows không.
- Fit parameters lấy từ split nào.

Feature không rõ nguồn hoặc không tái tạo được tại inference nên được xem là rủi ro.

## 11. Ví dụ Python: tạo sliding windows bằng NumPy

Ví dụ dưới đây tạo input window và multi-horizon target cho một chuỗi đã sắp xếp theo thời gian. Mảng đầu vào chỉ chứa feature đã được xác định là có sẵn tại mỗi origin.

~~~python
import numpy as np

def make_windows(features, target, lookback, horizon=1, stride=1):
    features = np.asarray(features)
    target = np.asarray(target)

    if features.ndim != 2:
        raise ValueError("features must have shape [time, features]")
    if target.ndim not in (1, 2):
        raise ValueError("target must have shape [time] or [time, targets]")
    if len(features) != len(target):
        raise ValueError("features and target must have same time length")
    if lookback < 1 or horizon < 1 or stride < 1:
        raise ValueError("lookback, horizon and stride must be positive")

    X, Y, origins = [], [], []
    last_origin = len(features) - horizon - 1

    for origin in range(lookback - 1, last_origin + 1, stride):
        start = origin - lookback + 1
        X.append(features[start:origin + 1])
        Y.append(target[origin + 1:origin + horizon + 1])
        origins.append(origin)

    if not X:
        return (
            np.empty((0, lookback, features.shape[1]), dtype=features.dtype),
            np.empty((0, horizon) + target.shape[1:], dtype=target.dtype),
            np.empty((0,), dtype=np.int64),
        )

    return np.stack(X), np.stack(Y), np.asarray(origins)
~~~

Ở đây origin là chỉ số cuối cùng của input; target bắt đầu tại origin + 1. Với horizon 1, Y có shape \([N,1]\) nếu target là một biến; có thể squeeze chiều horizon nếu mô hình yêu cầu scalar target.

Nếu target có nhiều biến, Y có shape \([N,H,K]\). Không dùng cùng một array đã chứa target tương lai trong features.

### 11.1. Kiểm tra sample đầu

~~~python
values = np.arange(1, 11, dtype=np.float32)
features = values[:, None]

X, Y, origins = make_windows(
    features=features,
    target=values,
    lookback=3,
    horizon=2,
    stride=1,
)

print(X[0, :, 0])  # [1. 2. 3.]
print(Y[0])        # [4. 5.]
print(origins[0])  # 2 (zero-based)
~~~

Ví dụ này giúp xác nhận input kết thúc ở origin và target bắt đầu ngay sau origin.

## 12. Ví dụ Python: lag và rolling features bằng Pandas

Giả sử dự báo target ở hàng \(t\) trước khi giá trị \(y_t\) được quan sát. Khi đó tất cả rolling features phải kết thúc ở \(t-1\).

~~~python
import pandas as pd

df = df.sort_values("timestamp").copy()

df["lag_1"] = df["y"].shift(1)
df["lag_2"] = df["y"].shift(2)
df["lag_7"] = df["y"].shift(7)

past_y = df["y"].shift(1)
df["mean_7"] = past_y.rolling(7, min_periods=7).mean()
df["std_7"] = past_y.rolling(7, min_periods=7).std()
df["min_7"] = past_y.rolling(7, min_periods=7).min()
df["max_7"] = past_y.rolling(7, min_periods=7).max()

df["target_t"] = df["y"]
model_frame = df.dropna(
    subset=["lag_1", "lag_2", "lag_7", "mean_7", "std_7"]
)
~~~

Nếu dự báo \(y_{t+1}\) tại origin \(t\), có thể dùng y_t trong lag/rolling features và target là shift(-1). Điều quan trọng là định nghĩa rõ forecast origin và target timestamp.

### 12.1. Grouped rolling features

~~~python
df = df.sort_values(["series_id", "timestamp"]).copy()

grouped_y = df.groupby("series_id", sort=False)["y"]
df["lag_1"] = grouped_y.shift(1)

df["mean_7"] = (
    grouped_y.transform(
        lambda s: s.shift(1).rolling(7, min_periods=7).mean()
    )
)
~~~

Không rolling trên toàn dataframe trước khi group, vì những hàng cuối của series A có thể bị nối với những hàng đầu của series B.

## 13. Ví dụ Python: tạo split theo thời gian và tạo windows

Ví dụ dưới đây minh họa cách xác định target split theo timestamp. Validation/test được phép dùng lịch sử trước split boundary làm context nếu deployment protocol là rolling-origin.

~~~python
import numpy as np
import pandas as pd

df = df.sort_values("timestamp").reset_index(drop=True)

train_end = pd.Timestamp("2024-06-30")
valid_end = pd.Timestamp("2024-08-31")

train_rows = df["timestamp"] <= train_end
valid_rows = (
    (df["timestamp"] > train_end)
    & (df["timestamp"] <= valid_end)
)
test_rows = df["timestamp"] > valid_end

# Fit preprocessing chỉ trên train.
train_mean = df.loc[train_rows, feature_columns].mean()
train_std = df.loc[train_rows, feature_columns].std().replace(0, 1)

scaled_features = (df[feature_columns] - train_mean) / train_std

# Chỉ giữ sample nếu target timestamp thuộc split tương ứng.
# Input context có thể lấy từ các hàng quá khứ đã quan sát.
~~~

Phần code trên thể hiện nguyên tắc split; khi triển khai cần tạo origins rồi kiểm tra target timestamp của từng window. Không chỉ lọc theo timestamp của hàng đầu window, vì target có thể vượt cutoff.

Một cách an toàn là tạo danh sách sample gồm origin_time, target_times, input_start và input_end; sau đó gán split theo toàn bộ target interval. Với multi-horizon, chỉ gán vào một split nếu toàn bộ target vector thuộc split đó, trừ khi protocol đã định nghĩa cách xử lý khác.

### 13.1. Đưa windows vào PyTorch Dataset

Sau khi đã tạo và kiểm tra các mảng train windows, có thể đóng gói chúng thành Dataset. Ví dụ giả định X_train có shape [N, L, F] và Y_train có shape [N, H]:

~~~python
import torch
from torch.utils.data import Dataset, DataLoader

class WindowDataset(Dataset):
    def __init__(self, X, Y):
        self.X = torch.as_tensor(X, dtype=torch.float32)
        self.Y = torch.as_tensor(Y, dtype=torch.float32)

        if len(self.X) != len(self.Y):
            raise ValueError("X and Y must contain the same number of windows")

    def __len__(self):
        return len(self.X)

    def __getitem__(self, index):
        return self.X[index], self.Y[index]

train_dataset = WindowDataset(X_train, Y_train)
train_loader = DataLoader(
    train_dataset,
    batch_size=64,
    shuffle=True,
    drop_last=False,
)

for batch_x, batch_y in train_loader:
    # batch_x: [B, L, F]
    # batch_y: [B, H]
    prediction = model(batch_x)
    loss = loss_fn(prediction, batch_y)
    # optimizer.zero_grad(), backward(), optimizer.step() ...
~~~

Shuffle các windows train độc lập thường phù hợp với mô hình nhận từng cửa sổ như một sample, vì thứ tự batch không làm thay đổi nội dung lịch sử bên trong mỗi window. Nhưng với stateful RNN đang truyền hidden state qua các chunk liên tiếp của cùng stream, không được shuffle chunk rồi vẫn truyền state theo vị trí batch. Khi đó phải giữ thứ tự stream hoặc quản lý state theo sequence ID.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Không định nghĩa forecast origin | Không rõ feature nào đã có tại lúc dự báo | Ghi origin, availability time và horizon. |
| Dùng rolling mean gồm target hiện tại | Target lọt vào feature | Shift trước rolling nếu dự báo trước khi target được biết. |
| Dùng shift(-1) làm feature | Dùng giá trị tương lai | Chỉ dùng lead để tạo label hoặc phân tích. |
| Tạo windows rồi random split | Các cửa sổ chồng lấn rò rỉ nội dung tương tự | Temporal/group split theo mục tiêu. |
| Fit scaler trên toàn bộ chuỗi | Thống kê tương lai ảnh hưởng train | Fit preprocessing trên train. |
| Rolling xuyên qua series ID | Trộn lịch sử của hai thực thể | Groupby trước shift/rolling/windowing. |
| Dùng interpolation hai chiều | Giá trị quá khứ được điền từ tương lai | Dùng causal imputation hoặc mask missing. |
| Bỏ qua availability delay | Dùng dữ liệu chưa được công bố | Lưu availability time hoặc vintage snapshot. |
| Chỉ kiểm tra input timestamp, không kiểm tra target interval | Multi-horizon target vượt split boundary | Lưu và kiểm tra mọi target timestamps. |
| Nhầm số hàng với thời lượng | Lag 24 không nhất thiết là 24 giờ | Resample hoặc dùng time-based windows. |
| Dùng target future làm input recursive | Kết quả backtest quá lạc quan | Dùng dự đoán model cho bước recursive tiếp theo. |
| Dùng validation/test để chọn lag rồi báo test như độc lập | Test bị dùng trong model selection | Chọn bằng validation, khóa test. |

## 15. Bài tập tự luyện

**Bài 1 — Xác định cửa sổ.** Chuỗi có các giá trị [5, 7, 6, 9, 10, 8, 11]. Với lookback \(L=3\), horizon \(h=1\), stride 1, hãy liệt kê ba mẫu đầu gồm input, origin và target.

**Bài 2 — Multi-horizon.** Với chuỗi [2, 4, 6, 8, 10, 12], lookback 2 và horizon \(H=3\), hãy viết mẫu đầu tiên. Target vector bắt đầu ở chỉ số nào nếu đánh số từ 0?

**Bài 3 — Rolling leakage.** Bạn dự báo \(y_t\) trước khi quan sát nó. Feature được tạo bằng rolling(7).mean() trực tiếp trên cột y. Vì sao có leakage? Hãy sửa công thức Pandas.

**Bài 4 — Forecast origin.** Bạn dự báo doanh số ngày mai lúc 18:00 hôm nay. Dữ liệu tổng doanh số hôm nay chỉ được chốt vào 02:00 ngày mai. Có thể dùng giá trị doanh số hôm nay trong feature không? Cần lưu thêm metadata nào?

**Bài 5 — Panel data.** Hai cửa hàng A và B có chuỗi riêng. Vì sao shift/rolling trên toàn dataframe sau khi sort timestamp có thể tạo feature sai? Hãy viết nguyên tắc group-wise.

**Bài 6 — Split.** Train kết thúc ngày 30/6, validation bắt đầu ngày 1/7. Để dự báo ngày 1/7 với lookback 7 ngày, có thể dùng dữ liệu ngày 24–30/6 làm input không? Điều kiện nào khiến việc đó hợp lệ?

**Bài 7 — Missing values.** Một pipeline dùng linear interpolation hai chiều để điền giá trị thiếu trong chuỗi rồi đánh giá dự báo online. Vì sao có thể leakage? Đề xuất hai phương án thay thế.

**Bài 8 — Thiết kế audit.** Một mô hình forecasting có validation metric rất tốt nhưng test kém mạnh. Hãy đề xuất checklist kiểm tra window, lag, rolling features, split, scaler, availability time và multi-horizon target alignment.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Mẫu đầu: input [5,7,6], origin là vị trí 2 (giá trị 6), target 9. Mẫu tiếp: [7,6,9] -> 10; mẫu thứ ba: [6,9,10] -> 8.
2. Input [2,4], origin ở index 1; target [6,8,10] bắt đầu ở index 2.
3. rolling(7) mặc định gồm y_t nên target hiện tại có thể lọt vào feature. Dùng df["y"].shift(1).rolling(7, min_periods=7).mean() nếu dự báo y_t trước khi quan sát nó.
4. Không. Availability time của doanh số hôm nay là 02:00 ngày mai, sau forecast origin 18:00. Cần lưu event timestamp và availability/publication timestamp hoặc snapshot dữ liệu theo thời điểm.
5. Shift/rolling toàn dataframe có thể nối hàng giữa A và B. Sort theo series_id và timestamp, sau đó groupby series_id trước khi shift/rolling.
6. Có, nếu các quan sát 24–30/6 thực sự đã có sẵn lúc phát dự báo ngày 1/7, target thuộc validation và preprocessing chỉ fit trên train. Đây là rolling-origin context hợp lệ.
7. Interpolation có thể dùng điểm sau thời điểm thiếu để điền vào quá khứ. Có thể forward fill theo lịch sử đã biết hoặc impute bằng statistic fit trên train kèm missingness indicator.
8. Xác định origin/horizon; kiểm tra input availability; rolling phải shift đúng; lag không dùng lead; group boundaries; split theo timestamp/target intervals; scaler/imputer fit train-only; kiểm tra late/revised values; target vector không vượt cutoff; chạy synthetic shift test và future perturbation; khóa test cho đánh giá cuối.

</details>

## Ghi nhớ khi áp dụng

- Luôn định nghĩa **forecast origin** trước khi tạo feature. Một giá trị chỉ hợp lệ nếu đã sẵn có tại origin.
- **Lookback** mô tả lịch sử đầu vào; **horizon** mô tả khoảng cách đến target; **stride** điều khiển khoảng cách giữa các origins.
- Sliding windows có thể chồng lấn hợp lệ; điều quan trọng là target alignment và split theo mục tiêu đánh giá.
- Lag \(k\) dùng giá trị ở \(t-k\). Lead dùng tương lai và chỉ nên được dùng để tạo label hoặc phân tích.
- Rolling features phải xác định rõ có được dùng giá trị ở hàng hiện tại không; nếu dự báo target tại hàng đó trước khi biết target, hãy shift trước rolling.
- Panel data phải shift, rolling và tạo windows riêng theo series/entity ID.
- Với timestamp không đều, số hàng không đồng nghĩa thời lượng; dùng time-based window và availability timestamp khi cần.
- Fit scaler/imputer/feature selector trên train; validation/test chỉ transform bằng tham số đã fit.
- Validation/test có thể dùng lịch sử quá khứ trước cutoff làm context trong rolling-origin evaluation nếu dữ liệu đó thực sự đã có tại origin.
- Kiểm tra mọi target timestamps của multi-horizon windows; dùng temporal/group split, purge hoặc embargo khi target intervals chồng lấn.
- Dùng synthetic sequence, future perturbation và feature audit để phát hiện off-by-one và future leakage; lưu split manifest cùng preprocessing configuration.
