# Time-series cross-validation khi dữ liệu có trật tự thời gian

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Với dữ liệu chuỗi thời gian, thứ tự quan sát mang thông tin: dữ liệu quá khứ có thể dùng để dự báo tương lai, nhưng dữ liệu tương lai không được quay ngược lại ảnh hưởng đến quyết định ở quá khứ.

Nếu chia ngẫu nhiên các dòng thành train và validation, mô hình có thể học từ một ngày trong tương lai rồi được đánh giá trên một ngày trước đó. Kết quả khi ấy không mô phỏng được cách hệ thống vận hành thật và thường lạc quan hơn thực tế. Time-series cross-validation giữ thứ tự thời gian, lặp lại quá trình huấn luyện trên các cửa sổ quá khứ và đánh giá ở những giai đoạn kế tiếp.

Bài học này trình bày rolling-origin evaluation, expanding window, sliding window, forecast horizon, gap/embargo và các nguồn leakage thường gặp. Ta cũng phân biệt dự báo một bước cập nhật liên tục với dự báo nhiều bước từ một forecast origin, rồi thực hành bằng TimeSeriesSplit và Pipeline của scikit-learn.

Sau bài học, bạn có thể:

1. Giải thích vì sao random K-fold thường không phù hợp với dự báo thời gian.
2. Thiết kế expanding-window và sliding-window cross-validation.
3. Chọn test size và gap theo forecast horizon cùng độ trễ dữ liệu.
4. Phân biệt rolling one-step forecast với fixed-origin multi-step forecast.
5. Ngăn leakage trong lag features, rolling statistics và preprocessing.
6. Dùng TimeSeriesSplit hoặc splitter theo timestamp cho dữ liệu không đều.
7. Đánh giá nhiều forecast horizon và nhiều chuỗi mà không làm sai lệch kết quả.
8. Báo cáo sai số và độ bất định từ các fold theo thời gian.

## 1. Vì sao phải giữ thứ tự thời gian?

### 1.1. Dữ liệu thời gian không thể hoán đổi tùy ý

Trong dữ liệu thông thường, mỗi dòng có thể được xem như một quan sát độc lập và cùng phân phối. Với chuỗi thời gian, quan sát thường có quan hệ theo thứ tự:

- Doanh số hôm nay chịu ảnh hưởng của doanh số hôm qua.
- Nhu cầu tuần tới phụ thuộc mùa vụ, ngày lễ và xu hướng trước đó.
- Tín hiệu cảm biến có tự tương quan.
- Lượng truy cập sau một chiến dịch có thể khác trước chiến dịch.

Khi dự báo tại thời điểm t, hệ thống chỉ biết dữ liệu đã được ghi nhận đến t. Một phép chia dữ liệu hợp lệ phải tái tạo giới hạn thông tin đó.

### 1.2. Leakage khi chia ngẫu nhiên

Giả sử ta có dữ liệu từ tháng 1 đến tháng 12. Nếu random split, train có thể chứa tháng 11 trong khi validation chứa tháng 4. Mô hình được huấn luyện bằng thông tin đến muộn hơn thời điểm cần dự báo.

Ngay cả khi không đưa timestamp làm feature, random split vẫn có thể:

- Cho phép mô hình học xu hướng hoặc chế độ xuất hiện sau validation.
- Đưa các cửa sổ feature gần nhau vào cả train và validation.
- Làm các quan sát có cùng sự kiện hoặc mùa vụ xuất hiện ở cả hai tập.
- Đánh giá sai khả năng dự báo tương lai sau một thay đổi theo thời gian.

Vì vậy, với mục tiêu dự báo tương lai, cần chia theo thời gian và đánh giá bằng các mốc dự báo được xác định rõ.

### 1.3. Khi nào random split có thể dùng?

Random split có thể phù hợp nếu mục tiêu thật sự là dự đoán các mẫu độc lập được lấy ngẫu nhiên từ cùng một phân phối, và thời gian không tạo ra giới hạn thông tin hay drift quan trọng. Nhưng đó là một bài toán khác với dự báo tương lai.

Không chọn phương pháp chia chỉ theo thói quen. Hãy bắt đầu bằng câu hỏi: tại thời điểm mô hình cần dự báo, dữ liệu nào thực sự đã có?

## 2. Thiết lập bài toán dự báo

### 2.1. Forecast origin và forecast horizon

Forecast origin là thời điểm mà tại đó ta tạo dự báo. Gọi origin là t.

Forecast horizon là khoảng thời gian từ origin đến thời điểm cần dự báo. Với horizon h:

\[
\hat y_{t+h\mid t}
\]

ký hiệu dự báo giá trị tại t+h, được tạo bằng thông tin có sẵn đến t.

Ví dụ:

- Dự báo nhu cầu ngày mai: h=1 ngày.
- Dự báo doanh số 7 ngày tới: h=7 ngày.
- Dự báo nhiệt độ 24 giờ tới trên dữ liệu theo giờ: h=24 bước.

Hãy ghi rõ h được tính theo số bước quan sát hay theo thời gian thực. Với chuỗi không đều, hai cách này không tương đương.

### 2.2. Một bước và nhiều bước

Có hai tình huống vận hành thường gặp:

**Rolling one-step-ahead:** dự báo một bước kế tiếp, sau đó khi quan sát thật mới đến, cập nhật dữ liệu và tạo dự báo tiếp theo. Khi dự báo ngày t+2, giá trị thật của ngày t+1 đã có thể được sử dụng.

**Fixed-origin multi-step:** tại origin t, tạo toàn bộ dự báo cho t+1 đến t+H. Khi tạo dự báo này, chưa có giá trị thật ở bất kỳ thời điểm nào sau t. Không được dùng y thực tế của t+1 để tạo dự báo t+2 trong cùng một lần phát hành.

Hai thiết lập có mức khó khác nhau và cần được đánh giá riêng. Một mô hình có kết quả tốt ở rolling one-step không nhất thiết tốt ở fixed-origin nhiều bước.

### 2.3. Tập train, validation và test theo thời gian

Một cách tổ chức phổ biến:

- **Train:** giai đoạn đầu, dùng để fit mô hình và preprocessing.
- **Validation:** các giai đoạn sau train, dùng để chọn mô hình, siêu tham số và quy tắc dự báo.
- **Test:** giai đoạn mới nhất được giữ riêng để đánh giá cuối.

Ví dụ:

| Giai đoạn | Khoảng thời gian | Vai trò |
|---|---|---|
| Train | Tháng 1 đến tháng 6 | Fit mô hình |
| Validation folds | Tháng 7 đến tháng 10 | Chọn cấu hình qua nhiều origin |
| Test | Tháng 11 đến tháng 12 | Đánh giá cuối sau khi khóa cấu hình |

Các mốc cụ thể phải dựa vào độ dài lịch sử, chu kỳ mùa vụ, horizon và mục tiêu triển khai.

## 3. Rolling-origin evaluation

### 3.1. Ý tưởng

Rolling-origin evaluation lặp lại một quy trình giống triển khai:

1. Chọn một forecast origin.
2. Fit mô hình bằng dữ liệu có sẵn trước origin.
3. Dự báo một block tương lai.
4. So sánh với giá trị thật khi block đó đã quan sát.
5. Dời origin về phía trước và lặp lại.

Mỗi fold vì thế có thứ tự thời gian rõ ràng: train luôn nằm trước validation.

### 3.2. Sơ đồ expanding window

```text
Fold 1: [ TRAIN -------- ] [ VALID ]
Fold 2: [ TRAIN ---------------- ] [ VALID ]
Fold 3: [ TRAIN ------------------------ ] [ VALID ]
Fold 4: [ TRAIN -------------------------------- ] [ VALID ]
                                      thời gian ---->
```

Trong sơ đồ, tập train tăng dần khi origin tiến về tương lai. Đây là expanding window.

### 3.3. Sơ đồ sliding window

```text
Fold 1: [ TRAIN -------- ] [ VALID ]
Fold 2:       [ TRAIN -------- ] [ VALID ]
Fold 3:             [ TRAIN -------- ] [ VALID ]
Fold 4:                   [ TRAIN -------- ] [ VALID ]
                                      thời gian ---->
```

Sliding window giữ độ dài train gần như cố định và loại dần dữ liệu cũ khi origin tiến lên.

### 3.4. Vì sao nhiều origin hữu ích?

Một lần holdout có thể rơi đúng vào giai đoạn dễ hoặc khó. Nhiều origin giúp kiểm tra mô hình ở nhiều thời điểm, chế độ và điều kiện mùa vụ.

Kết quả qua các fold cũng cho biết:

- Hiệu năng có ổn định theo thời gian không.
- Mô hình có suy giảm sau một mốc thay đổi không.
- Giai đoạn nào tạo sai số lớn.
- Dữ liệu lịch sử dài hơn có giúp ích hay làm mô hình bị ảnh hưởng bởi chế độ cũ.

## 4. Expanding-window cross-validation

### 4.1. Cách hoạt động

Với expanding window, mỗi fold giữ nguyên điểm bắt đầu train và mở rộng điểm kết thúc:

\[
Train_k=[1,\ldots,t_k],\qquad
Validation_k=[t_k+1,\ldots,t_k+H].
\]

Trong đó H là số bước của validation block nếu dùng cùng test size.

Ví dụ:

| Fold | Train | Validation |
|---|---|---|
| 1 | 1–100 | 101–120 |
| 2 | 1–120 | 121–140 |
| 3 | 1–140 | 141–160 |
| 4 | 1–160 | 161–180 |

Train tích lũy thêm dữ liệu mới sau mỗi fold.

### 4.2. Khi nào phù hợp?

Expanding window phù hợp khi:

- Dữ liệu cũ vẫn còn giá trị dự báo.
- Hệ thống có thể lưu và dùng toàn bộ lịch sử.
- Cần tăng dữ liệu huấn luyện khi thời gian trôi qua.
- Quá trình sinh dữ liệu tương đối ổn định hoặc drift không quá mạnh.

Ưu điểm là tận dụng nhiều dữ liệu và giảm phương sai ước lượng khi có lịch sử dài. Nhược điểm là dữ liệu rất cũ có thể không còn đại diện cho hiện tại.

### 4.3. Chọn kích thước validation

Validation block nên phản ánh horizon hoặc chu kỳ đánh giá thật. Nếu sản phẩm phát hành dự báo 14 ngày một lần, đánh giá các block quá ngắn có thể không mô phỏng đúng chi phí và hành vi vận hành.

Các fold có test size bằng nhau giúp so sánh metric trực tiếp hơn. Nếu kích thước khác nhau, cần xác định cách tổng hợp: trung bình theo fold hay gộp toàn bộ dự đoán rồi tính metric.

## 5. Sliding-window cross-validation

### 5.1. Cách hoạt động

Sliding window giới hạn độ dài train là W:

\[
Train_k=[t_k-W+1,\ldots,t_k],
\]

\[
Validation_k=[t_k+1,\ldots,t_k+H].
\]

Khi origin dịch chuyển, cửa sổ train cũng dịch chuyển. Mô hình luôn học từ W quan sát gần nhất.

### 5.2. Khi nào phù hợp?

Sliding window hữu ích khi:

- Hành vi gần đây quan trọng hơn lịch sử xa.
- Có concept drift hoặc thay đổi chế độ.
- Hệ thống muốn giới hạn chi phí huấn luyện.
- Dữ liệu cũ phản ánh chính sách hoặc công nghệ không còn tồn tại.

### 5.3. Chọn W

W quá nhỏ có thể:

- Làm mô hình thiếu dữ liệu để ước lượng.
- Bỏ lỡ mùa vụ dài.
- Làm kết quả nhạy với nhiễu ngắn hạn.

W quá lớn có thể:

- Giữ lại nhiều dữ liệu đã lỗi thời.
- Làm mô hình phản ứng chậm với drift.
- Tăng chi phí huấn luyện.

Chọn W bằng backtesting trên các giai đoạn trước test cuối. Nếu có chu kỳ năm, cần cân nhắc giữ đủ chu kỳ lịch sử để mô hình học được mùa vụ tương ứng.

### 5.4. So sánh expanding và sliding

| Tiêu chí | Expanding window | Sliding window |
|---|---|---|
| Độ dài train | Tăng dần | Gần như cố định |
| Dữ liệu cũ | Được giữ lại | Dần bị loại |
| Phù hợp | Quá trình tương đối ổn định | Drift hoặc ưu tiên gần hiện tại |
| Rủi ro | Lịch sử cũ gây nhiễu | Cửa sổ ngắn bỏ mất mùa vụ dài |
| Chi phí fit | Có thể tăng theo thời gian | Dễ giới hạn hơn |

Không có lựa chọn luôn tốt hơn. Hãy so sánh trên cùng các validation origin và cùng forecast horizon.

## 6. Gap, embargo và khoảng cách giữa train với validation

### 6.1. Gap là gì?

Gap là khoảng quan sát bị bỏ giữa phần train và validation. Nếu train kết thúc ở t, gap có g bước thì validation bắt đầu sau khoảng cách đó.

```text
TRAIN ---------------- GAP ---- VALIDATION ---->
```

Gap hữu ích khi:

- Nhãn train cần một khoảng thời gian mới được xác nhận.
- Target được tạo từ cửa sổ tương lai có thể chồng lấn với validation.
- Có độ trễ công bố dữ liệu hoặc độ trễ xử lý.
- Cần mô phỏng khoảng thời gian không có dữ liệu mới trước khi dự báo.

### 6.2. Chọn gap theo forecast horizon

Nếu mỗi hàng là một origin và target của hàng t là \(y_{t+h}\), các target của train gần biên có thể chồng lấn với giai đoạn validation. Gap cần đủ để loại những hàng train có nhãn nằm trong hoặc sau thời điểm validation bắt đầu.

Với target một điểm \(y_{t+h}\), nếu validation bắt đầu tại s và gap được tính theo số hàng ngay trước validation, cách đánh chỉ số thông thường cần gap ít nhất h để mọi nhãn train kết thúc trước s. Với target là tổng hoặc vector giá trị từ t+1 đến t+H, cần gap ít nhất H bước. Nếu nhãn chỉ được xác nhận sau một độ trễ khác hoặc khoảng target có endpoint khác, hãy tính lại từ interval thực tế; không suy ra gap chỉ từ tên horizon.

Không đặt gap chỉ theo một con số mặc định. Hãy viết ra khoảng thời gian mà mỗi hàng train dùng để tạo target, rồi kiểm tra chúng có chạm vào validation/test hay không.

### 6.3. Gap không thay thế feature engineering đúng thời điểm

Gap không sửa được feature đã dùng dữ liệu tương lai. Ví dụ rolling mean căn giữa hoặc backward fill có thể nhìn thấy tương lai ngay cả khi có gap.

Gap trong TimeSeriesSplit loại các hàng khỏi phần train; nó không tự xóa những quan sát đó khỏi lịch sử có thể dùng để tạo feature. Nếu các giá trị trong gap vẫn đã được ghi nhận tại forecast origin, chúng có thể được dùng làm lag hợp lệ. Nếu gap đại diện cho dữ liệu chưa được công bố hoặc chưa khả dụng, phải loại hoặc che các giá trị đó khỏi feature nữa. Gap cũng không nhất thiết phải bằng độ dài mọi cửa sổ lag. Điều cần ngăn là thông tin target hoặc thông tin chưa khả dụng tại origin bị rò rỉ.

### 6.4. Embargo

Trong một số thiết kế validation cho dữ liệu có khoảng thời gian nắm giữ nhãn hoặc các quan sát phụ thuộc nhau, embargo là khoảng thời gian bị loại sau một validation/test block trước khi dùng phần kế tiếp làm train cho một fold khác.

Purging loại các mẫu train có khoảng target hoặc thông tin chồng lấn với validation. Embargo bổ sung vùng đệm để giảm phụ thuộc còn lại ở gần biên.

Các kỹ thuật này thường được nhắc đến trong dữ liệu tài chính hoặc nhãn có cửa sổ thời gian. Chúng cần được thiết kế theo khoảng thời gian thực sự tạo ra feature và label, không áp dụng máy móc.

## 7. TimeSeriesSplit trong scikit-learn

### 7.1. Cách hoạt động

TimeSeriesSplit tạo các fold mà tập train nằm trước tập test. Theo mặc định, train tăng dần theo từng split. Các tham số thường dùng:

- n_splits: số fold.
- test_size: số mẫu trong mỗi validation/test block.
- gap: số mẫu bỏ giữa train và test.
- max_train_size: giới hạn số mẫu train gần nhất, hữu ích để tạo cửa sổ trượt.

TimeSeriesSplit chia theo thứ tự các dòng được truyền vào. Nó không tự đọc timestamp, không tự sắp xếp dữ liệu và không tự kiểm tra dữ liệu trùng thời điểm. Ta phải sắp xếp trước.

### 7.2. Điều kiện về khoảng cách thời gian

Tài liệu scikit-learn khuyến nghị các mẫu cách đều nhau để các test fold có cùng khoảng thời gian và metric giữa fold có thể so sánh trực tiếp.

Nếu dữ liệu không đều:

- test_size=30 có nghĩa là 30 dòng, không phải 30 ngày.
- Một fold có thể bao phủ 2 ngày, fold khác bao phủ 2 tháng.
- Trung bình metric giữa các fold có thể không cùng ý nghĩa thời gian.

Trong trường hợp đó, hãy tạo splitter tùy chỉnh theo timestamp hoặc resample về tần suất phù hợp sau khi hiểu rõ ý nghĩa của khoảng trống.

### 7.3. Expanding và sliding bằng tham số

- Bỏ max_train_size: train có thể mở rộng.
- Đặt max_train_size=W: giới hạn train ở W mẫu gần nhất.
- Đặt test_size=H: mỗi validation block có H mẫu.
- Đặt gap=g: bỏ g mẫu trước mỗi validation block.

Các tham số phải phản ánh horizon, tần suất và độ trễ nghiệp vụ.

## 8. Feature engineering không gây leakage

### 8.1. Lag features

Lag feature tại t chỉ được dùng giá trị đã biết trước origin:

\[
x_t^{lag(k)}=y_{t-k},\qquad k\ge1.
\]

Ví dụ shift(1) tạo giá trị kỳ trước; shift(7) tạo giá trị cùng thứ trong tuần trước nếu dữ liệu theo ngày và chu kỳ 7 ngày phù hợp.

Không dùng shift(-1) làm feature cho dự báo tại t vì đó là target tương lai.

### 8.2. Rolling statistics

Rolling mean của 7 quan sát quá khứ:

\[
rollmean_t=\frac{1}{7}\sum_{j=1}^{7}y_{t-j}.
\]

Trong pandas, cần dịch chuỗi trước khi tính rolling:

```python
df["rolling_mean_7"] = (
    df["target"].shift(1).rolling(7).mean()
)
```

Nếu tính rolling(7).mean() trực tiếp tại t, cửa sổ có thể chứa y_t, tức target mà mô hình đang cố dự báo.

### 8.3. Thống kê toàn cục

Các đặc trưng như mean toàn bộ chuỗi, min/max toàn bộ chuỗi, quantile toàn bộ dữ liệu hoặc seasonal decomposition fit trên toàn bộ lịch sử có thể chứa thông tin tương lai.

Nếu cần những thống kê này, hãy fit chúng trong từng fold bằng dữ liệu train của fold, rồi áp dụng cho validation. Các phép biến đổi có trạng thái nên nằm trong Pipeline hoặc được fit thủ công bên trong vòng lặp fold.

### 8.4. Imputation và scaling

Imputer, scaler, feature selector và encoder có tham số học từ dữ liệu. Trong mỗi fold:

1. Fit transformer trên X_train của fold.
2. Transform X_train.
3. Transform X_validation bằng cùng transformer.
4. Fit mô hình trên train đã transform.
5. Dự báo validation.

Không fit scaler hoặc imputer một lần trên toàn bộ chuỗi trước khi cross-validation.

### 8.5. Biến lịch

Hour, day-of-week, month, ngày lễ và lịch vận hành có thể được dùng nếu chúng đã biết tại forecast origin. Lịch tương lai thường được biết trước, nhưng các biến như thời tiết thực tế, giá thực tế hoặc số lượt truy cập chưa xảy ra thì không.

Phải phân biệt biến tương lai đã biết (known future covariates) với biến chỉ quan sát được sau khi thời điểm tương lai xảy ra.

## 9. Đánh giá rolling one-step và fixed-origin nhiều bước

### 9.1. Rolling one-step-ahead

Trong rolling one-step:

1. Dự báo y tại t+1 từ dữ liệu đến t.
2. Khi y tại t+1 được quan sát, thêm nó vào lịch sử.
3. Dự báo y tại t+2 bằng lịch sử mới.

Do đó, feature lag của ngày t+2 có thể chứa giá trị thật y tại t+1, vì giá trị đó đã có khi tạo dự báo thứ hai.

### 9.2. Fixed-origin multi-step

Với forecast origin t và horizon H:

\[
(\hat y_{t+1\mid t},\hat y_{t+2\mid t},\ldots,\hat y_{t+H\mid t}),
\]

tất cả dự báo phải chỉ dùng thông tin đến t.

Với mô hình recursive, dự báo bước sau dùng dự báo bước trước thay cho giá trị thật chưa biết. Với mô hình direct, có thể huấn luyện một mô hình riêng cho từng horizon hoặc một mô hình đa đầu ra.

Không tạo ma trận feature cho validation bằng cách lấy target thật của các ngày trước đó trong cùng validation block nếu hệ thống thực tế phải phát hành toàn bộ dự báo từ một origin.

### 9.3. Đánh giá theo từng horizon

Với dự báo nhiều bước, lỗi thường tăng theo horizon. Nên báo cáo riêng:

| Horizon | Ý nghĩa | Metric |
|---|---|---|
| h=1 | Bước kế tiếp | MAE/RMSE |
| h=7 | Một tuần | MAE/RMSE |
| h=14 | Hai tuần | MAE/RMSE |
| h=30 | Một tháng | MAE/RMSE |

Nếu gộp tất cả horizon thành một số, cần công bố cách gán trọng số. Horizon gần có thể quan trọng hơn về nghiệp vụ, nhưng trọng số phải được xác định trước.

## 10. Dữ liệu nhiều chuỗi và panel

### 10.1. Một chuỗi cho mỗi entity

Ví dụ có doanh số theo từng cửa hàng, mỗi cửa hàng là một chuỗi riêng. Cần nhóm theo entity khi tạo lag và rolling features:

```python
df = df.sort_values(["store_id", "timestamp"])
df["lag_1"] = (
    df.groupby("store_id")["sales"].shift(1)
)
```

Không để lag của cửa hàng A lấy giá trị cuối của cửa hàng B.

### 10.2. Chia theo thời gian chung

Nếu mục tiêu là dự báo tương lai cho các cửa hàng đã biết, có thể dùng cùng mốc thời gian toàn cục:

- Train: mọi cửa hàng đến hết ngày t.
- Validation: mọi cửa hàng từ t+1 đến t+H.

Không nên để một cửa hàng ở ngày tương lai nằm trong train trong khi cửa hàng khác ở ngày quá khứ nằm trong validation nếu mục tiêu triển khai là dự báo tương lai đồng thời.

### 10.3. Dự báo entity mới

Nếu mục tiêu là tổng quát hóa sang cửa hàng hoặc thiết bị chưa từng thấy, cần thêm đánh giá giữ lại entity (group holdout). Có thể kết hợp:

- Holdout theo entity để đánh giá đối tượng mới.
- Chia theo thời gian để không dùng tương lai.

Đây là hai trục tổng quát hóa khác nhau. Cần thiết kế split phản ánh chính xác tình huống sử dụng.

### 10.4. Tổng hợp metric giữa các chuỗi

Có thể tính metric:

- Gộp tất cả dự đoán rồi tính một lần (micro/pooled).
- Tính riêng từng entity rồi lấy trung bình (macro theo entity).
- Lấy trung bình có trọng số theo số quan sát hoặc tầm quan trọng nghiệp vụ.

Một vài chuỗi có quy mô lớn có thể chi phối pooled MAE/RMSE. Macro theo entity cho mỗi chuỗi trọng số ngang nhau nhưng có thể nhạy với chuỗi ngắn. Hãy báo cả metric tổng và phân phối theo entity khi cần.

## 11. Metric cho time-series cross-validation

### 11.1. MAE

Mean Absolute Error:

\[
MAE=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|.
\]

MAE dễ diễn giải theo đơn vị target và ít nhạy với lỗi cực lớn hơn RMSE.

### 11.2. RMSE

Root Mean Squared Error:

\[
RMSE=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2}.
\]

RMSE phạt lỗi lớn mạnh hơn MAE. Nếu một số đỉnh nhu cầu hoặc sự cố rất quan trọng, RMSE có thể giúp làm nổi bật chúng.

### 11.3. MAPE và sMAPE

MAPE:

\[
MAPE=\frac{100\%}{n}\sum_i
\left|\frac{y_i-\hat y_i}{y_i}\right|.
\]

MAPE không ổn định khi y_i=0 hoặc gần 0; có thể rất lớn với target nhỏ. sMAPE điều chỉnh mẫu số bằng cả giá trị thật và dự báo, nhưng vẫn có các quy ước khác nhau và vấn đề khi cả hai gần 0.

Không chọn MAPE mặc định cho chuỗi có nhiều giá trị 0.

### 11.4. MASE

Mean Absolute Scaled Error so sánh MAE dự báo với sai số của một baseline naive trên train. Với seasonal period m, mẫu số thường là:

\[
\frac{1}{T-m}\sum_{t=m+1}^{T}|y_t-y_{t-m}|.
\]

MASE nhỏ hơn 1 nghĩa là MAE của mô hình thấp hơn sai số seasonal-naive trên train theo định nghĩa đó. Mẫu số phải được tính từ train của fold, không từ validation/test.

### 11.5. Baseline bắt buộc

So sánh mô hình với baseline đơn giản:

- Naive: dự báo giá trị cuối cùng đã quan sát.
- Seasonal naive: dùng giá trị cùng mùa vụ trước đó.
- Mean hoặc drift baseline khi phù hợp.

Nếu mô hình phức tạp không vượt baseline đơn giản trên các origin và horizon tương ứng, cần xem lại feature, mục tiêu hoặc quy trình huấn luyện.

## 12. Thực hành Python với TimeSeriesSplit

### 12.1. Tạo chuỗi và đặc trưng quá khứ

Ví dụ tạo chuỗi theo ngày, sau đó tạo lag và rolling mean chỉ từ các giá trị trước thời điểm dự báo:

```python
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
n = 600
dates = pd.date_range(
    "2024-01-01",
    periods=n,
    freq="D",
)
t = np.arange(n)

target = (
    100
    + 0.08 * t
    + 12 * np.sin(2 * np.pi * t / 7)
    + 5 * np.sin(2 * np.pi * t / 30)
    + rng.normal(0, 4, n)
)

df = pd.DataFrame({
    "timestamp": dates,
    "target": target,
})
df = df.sort_values("timestamp").set_index("timestamp")

df["lag_1"] = df["target"].shift(1)
df["lag_7"] = df["target"].shift(7)
df["rolling_mean_7"] = (
    df["target"].shift(1).rolling(7).mean()
)

data = df.dropna()
feature_cols = ["lag_1", "lag_7", "rolling_mean_7"]
X = data[feature_cols]
y = data["target"]
```

Các lag này phù hợp với dự báo một bước tại mỗi ngày, khi giá trị thật của ngày trước đã có. Nếu cần dự báo 30 ngày từ một origin duy nhất, phải tạo quy trình multi-step riêng.

### 12.2. Giữ một test cuối theo thời gian

Ta giữ 60 quan sát cuối làm test cuối cùng. Các fold cross-validation chỉ chạy trong development period:

```python
test_size = 60

X_dev = X.iloc[:-test_size]
y_dev = y.iloc[:-test_size]
X_test = X.iloc[-test_size:]
y_test = y.iloc[-test_size:]

print("Development:", X_dev.index.min(), X_dev.index.max())
print("Test:", X_test.index.min(), X_test.index.max())
```

Không dùng test để chọn số lag, alpha, số fold hoặc threshold.

### 12.3. Expanding-window cross-validation

TimeSeriesSplit mặc định tạo các train set mở rộng. Ví dụ sau dùng 5 fold, mỗi validation block có 30 quan sát và gap 7 dòng:

```python
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error

cv = TimeSeriesSplit(
    n_splits=5,
    test_size=30,
    gap=7,
)

fold_mae = []

for fold, (train_idx, valid_idx) in enumerate(cv.split(X_dev), start=1):
    X_train = X_dev.iloc[train_idx]
    X_valid = X_dev.iloc[valid_idx]
    y_train = y_dev.iloc[train_idx]
    y_valid = y_dev.iloc[valid_idx]

    model = make_pipeline(
        StandardScaler(),
        Ridge(alpha=1.0),
    )
    model.fit(X_train, y_train)
    prediction = model.predict(X_valid)

    mae = mean_absolute_error(y_valid, prediction)
    fold_mae.append(mae)
    print(f"Fold {fold}: MAE={mae:.3f}")

print("Mean CV MAE:", np.mean(fold_mae))
print("Std CV MAE:", np.std(fold_mae, ddof=1))
```

gap=7 chỉ là giá trị minh họa. Hãy chọn gap theo horizon, độ trễ và cách tạo nhãn. Vì các feature trong ví dụ là lag quá khứ, mỗi dòng validation dùng các quan sát thật trước nó; cách đánh giá này mô phỏng rolling one-step-ahead, trong đó giá trị thật được cập nhật sau mỗi bước.

### 12.4. Sliding window

Đặt max_train_size để giới hạn lịch sử train:

```python
sliding_cv = TimeSeriesSplit(
    n_splits=5,
    test_size=30,
    gap=7,
    max_train_size=180,
)

for fold, (train_idx, valid_idx) in enumerate(
    sliding_cv.split(X_dev),
    start=1,
):
    print(
        fold,
        len(train_idx),
        len(valid_idx),
        X_dev.index[train_idx[0]],
        X_dev.index[train_idx[-1]],
        X_dev.index[valid_idx[0]],
        X_dev.index[valid_idx[-1]],
    )
```

Train window tối đa 180 dòng; validation block có 30 dòng. Với dữ liệu đều ngày, các số dòng tương ứng số ngày. Với dữ liệu không đều, không được diễn giải trực tiếp như thời lượng lịch.

### 12.5. Chọn alpha bằng cross-validation

Có thể thử một số alpha và chọn cấu hình có MAE trung bình thấp nhất trên các fold development:

```python
alphas = [0.01, 0.1, 1.0, 10.0, 100.0]
results = {}

for alpha in alphas:
    scores = []
    for train_idx, valid_idx in cv.split(X_dev):
        model = make_pipeline(
            StandardScaler(),
            Ridge(alpha=alpha),
        )
        model.fit(
            X_dev.iloc[train_idx],
            y_dev.iloc[train_idx],
        )
        prediction = model.predict(X_dev.iloc[valid_idx])
        score = mean_absolute_error(
            y_dev.iloc[valid_idx],
            prediction,
        )
        scores.append(score)
    results[alpha] = float(np.mean(scores))

best_alpha = min(results, key=results.get)
print("CV results:", results)
print("Selected alpha:", best_alpha)
```

Trong ví dụ, scaler nằm trong Pipeline nên mỗi fold chỉ fit scaler trên train của fold. Nếu thử rất nhiều cấu hình, điểm CV tốt nhất có thể lạc quan do đã dùng CV để chọn; test cuối vẫn cần được giữ riêng.

### 12.6. Fit lại và đánh giá test

Sau khi chọn alpha, fit trên toàn bộ development period rồi đánh giá trên test:

```python
final_model = make_pipeline(
    StandardScaler(),
    Ridge(alpha=best_alpha),
)
final_model.fit(X_dev, y_dev)

test_prediction = final_model.predict(X_test)
test_mae = mean_absolute_error(y_test, test_prediction)

print("Final test MAE:", test_mae)
```

Do lag features của test được tạo từ chuỗi thật, đoạn này mô phỏng dự báo một bước liên tục: sau mỗi ngày, giá trị thật mới được quan sát trước khi dự báo ngày kế tiếp. Với fixed-origin multi-step, không được dùng các target thật trong test để tạo lag cho những bước sau.

## 13. Cách đánh giá fixed-origin multi-step

### 13.1. Xác định origin trước khi tạo feature

Với mỗi origin t:

1. Chỉ lấy dữ liệu có timestamp không muộn hơn t.
2. Fit hoặc cập nhật mô hình bằng dữ liệu đủ điều kiện.
3. Tạo dự báo cho toàn bộ horizon H.
4. Không cập nhật bằng target thật bên trong khoảng t+1 đến t+H.
5. Chỉ sau khi horizon kết thúc mới đối chiếu toàn bộ dự báo với thực tế.

Nếu chạy nhiều origin, mỗi origin tạo một vector dự báo và một vector target thực tế tương ứng.

### 13.2. Direct và recursive strategy

**Recursive:** mô hình dự báo một bước. Dự báo t+1 được đưa làm lag để dự báo t+2, rồi tiếp tục đến t+H. Sai số có thể tích lũy.

**Direct:** huấn luyện mô hình riêng cho từng horizon h, với target y tại t+h. Khi dự báo tại t, mô hình h chỉ dùng feature biết đến t.

**Multi-output:** một mô hình dự báo đồng thời vector y tại t+1 đến t+H. Cần đảm bảo target vector của mỗi origin không chồng lấn qua ranh giới train/validation theo cách làm lộ nhãn.

### 13.3. Các origin và target window chồng lấn

Nếu origin cách nhau một bước và mỗi origin dự báo H bước, target windows sẽ chồng lấn. Điều này không tự động sai, nhưng các lỗi dự báo không độc lập.

Khi tính độ bất định hoặc kiểm định thống kê, không xem từng horizon-origin như một mẫu độc lập hoàn toàn. Có thể dùng block bootstrap theo thời gian, hoặc chọn các origin cách nhau đủ xa nếu mục tiêu yêu cầu các cửa sổ đánh giá ít chồng lấn.

## 14. Diễn giải kết quả và kiểm định

### 14.1. Báo cáo theo fold

Không chỉ báo cáo một giá trị trung bình. Nên lưu:

- Thời điểm bắt đầu/kết thúc train và validation.
- Số mẫu train, số mẫu validation và gap.
- Forecast horizon và kiểu cập nhật.
- MAE/RMSE hoặc metric nghiệp vụ.
- Model version, feature set và siêu tham số.

Bảng kết quả giúp xác định mô hình yếu ở giai đoạn nào.

### 14.2. Trung bình fold và pooled metric

Trung bình MAE của các fold cho mỗi fold trọng số ngang nhau. Pooled MAE gộp tất cả dự báo rồi tính một lần, nên fold có nhiều mẫu đóng góp nhiều hơn.

Hai cách có thể khác nhau nếu fold có kích thước khác nhau hoặc phân phối target thay đổi. Hãy chọn cách tổng hợp phù hợp và nêu rõ.

### 14.3. Fold không độc lập

Các expanding folds thường dùng chung phần lớn dữ liệu train và có thể có validation blocks gần nhau. Vì vậy, không nên xem các fold như những phép thử độc lập hoàn toàn rồi áp dụng kiểm định thống kê như thể chúng không phụ thuộc.

Khi cần so sánh mô hình, nên so sánh dự báo trên cùng forecast origins, phân tích chênh lệch theo thời gian và dùng phương pháp ước lượng bất định phù hợp với phụ thuộc chuỗi. Nếu có nhiều chuỗi độc lập, cấu trúc lặp theo entity có thể cung cấp thêm thông tin.

### 14.4. So sánh với baseline

Mỗi fold nên có baseline naive hoặc seasonal naive được tạo từ đúng dữ liệu sẵn có tại origin. Nếu mô hình chỉ tốt hơn baseline ở một giai đoạn, hãy điều tra seasonality, drift và các sự kiện tại giai đoạn đó.

### 14.5. Chọn mô hình và test cuối

Time-series cross-validation trên development period dùng để chọn:

- Model family.
- Feature set và lag length.
- Hyperparameters.
- Train window size.
- Quy tắc cập nhật và horizon.

Sau khi khóa toàn bộ quyết định, fit lại theo quy trình đã chọn và đánh giá trên test cuối. Không lặp đi lặp lại việc thay mô hình theo kết quả test rồi tiếp tục gọi test đó là độc lập.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Random K-fold cho dự báo tương lai | Train có thể chứa dữ liệu sau validation | Dùng time-ordered splits |
| Không sắp xếp timestamp trước khi split | Fold không phản ánh thứ tự thời gian | Sort và kiểm tra timestamp |
| Nhầm test_size là số ngày | Fold có thời lượng khác nhau khi dữ liệu không đều | Dùng timestamp-based splitter |
| Không xét forecast horizon | Target train có thể chồng lấn validation | Kiểm tra label interval và đặt gap phù hợp |
| Chọn gap tùy ý | Quá nhỏ gây leakage hoặc quá lớn làm mất dữ liệu | Suy ra từ horizon, latency và label construction |
| Dùng rolling window căn giữa | Feature nhìn thấy tương lai | Dùng cửa sổ trailing và shift |
| Fit scaler trên toàn chuỗi | Thống kê validation/test lọt vào train | Dùng Pipeline trong từng fold |
| Backfill missing bằng giá trị tương lai | Rò rỉ thông tin | Dùng quy tắc chỉ dùng dữ liệu có sẵn |
| Dùng target thật trong test để tạo dự báo nhiều bước từ một origin | Đánh giá sai fixed-origin | Recursive predictions hoặc direct models |
| Tạo lag không group theo entity | Trộn lịch sử giữa các chuỗi | Group trước khi shift/rolling |
| Chỉ dùng một holdout | Kết quả phụ thuộc giai đoạn được chọn | Rolling-origin CV và test cuối |
| Coi fold là độc lập | Sai độ bất định khi kiểm định | Xét phụ thuộc thời gian và overlap |
| Chỉ báo metric tổng | Che giấu drift và nhóm có sai số cao | Báo theo fold, horizon và entity |

## 16. Bài tập tự luyện

**Bài 1 — Random split.** Một chuỗi doanh số có dữ liệu từ năm 2021 đến 2025. Vì sao random K-fold có thể tạo đánh giá lạc quan nếu mục tiêu là dự báo năm 2026?

**Bài 2 — Forecast horizon.** Phân biệt dự báo một bước cập nhật liên tục với dự báo 14 ngày từ một origin duy nhất.

**Bài 3 — Expanding window.** Viết train và validation của ba fold đầu nếu train ban đầu có 100 dòng và mỗi validation block có 20 dòng.

**Bài 4 — Sliding window.** Train window dài 180 ngày, validation dài 30 ngày. Nêu một lợi ích và một rủi ro của thiết kế này.

**Bài 5 — Gap.** Target của mỗi origin t là tổng doanh số trong 7 ngày tiếp theo. Vì sao cần kiểm tra overlap của target windows khi đặt ranh giới train/validation?

**Bài 6 — Feature leakage.** Một nhóm tạo rolling_mean_7 bằng target.rolling(7).mean() tại cùng timestamp rồi dự báo target timestamp đó. Vấn đề là gì? Hãy sửa công thức.

**Bài 7 — TimeSeriesSplit.** test_size=30 có nghĩa gì? Khi dữ liệu không đều, vì sao nó không đảm bảo validation kéo dài 30 ngày?

**Bài 8 — Panel data.** Có doanh số của 100 cửa hàng. Vì sao cần group theo store_id khi tạo lag? Khi dự báo tương lai cho mọi cửa hàng, nên chia thời gian thế nào?

**Bài 9 — Nhiều bước.** Một mô hình dự báo 10 ngày từ ngày thứ nhất, nhưng dùng doanh số thật của ngày 2 để dự báo ngày 3. Đây là thiết lập nào bị vi phạm?

**Bài 10 — Đánh giá.** Nêu quy trình từ tạo folds, fit preprocessing, chọn hyperparameter đến đánh giá test cuối cho mô hình dự báo chuỗi thời gian.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Train có thể chứa dữ liệu của năm 2025 trong khi validation chứa các tháng cũ hơn; mô hình được nhìn thấy chế độ tương lai so với thời điểm validation.
2. Rolling one-step nhận giá trị thật mới sau mỗi bước rồi dự báo tiếp; fixed-origin 14 ngày phải tạo toàn bộ 14 dự báo chỉ từ dữ liệu có đến origin.
3. Fold 1: train 1–100, validation 101–120. Fold 2: train 1–120, validation 121–140. Fold 3: train 1–140, validation 141–160.
4. Lợi ích: ưu tiên chế độ gần đây và giới hạn chi phí fit. Rủi ro: bỏ mất mùa vụ dài hoặc thiếu dữ liệu khi cửa sổ quá ngắn.
5. Nhãn của các origin sát biên có thể chứa target thuộc thời gian validation. Cần xác định khoảng target của mỗi hàng và loại những hàng train chồng lấn bằng gap/purging phù hợp.
6. Cửa sổ có thể chứa target hiện tại. Sửa bằng target.shift(1).rolling(7).mean() để chỉ dùng bảy quan sát trước đó.
7. Là 30 mẫu theo thứ tự dữ liệu. Nếu timestamp không cách đều, 30 mẫu có thể bao phủ khoảng lịch dài ngắn khác nhau.
8. Nếu không group, lag cuối cửa hàng trước có thể trở thành lag đầu của cửa hàng sau. Với dự báo tương lai đồng thời, dùng mốc thời gian toàn cục: train tất cả cửa hàng đến t và validation tất cả cửa hàng sau t.
9. Vi phạm fixed-origin multi-step vì dùng target thật nằm trong horizon chưa biết tại origin. Cần dùng dự báo recursive hoặc mô hình direct/multi-output.
10. Khóa test cuối theo thời gian; tạo rolling-origin folds trên development; đặt gap theo horizon và latency; fit scaler/imputer trong từng fold; chọn model/hyperparameter bằng validation; fit lại trên development; đánh giá test cuối một lần với đúng forecast protocol.

</details>

## 17. Tổng kết

Time-series cross-validation phải mô phỏng cách hệ thống dự báo trong thực tế: tại mỗi forecast origin, chỉ dùng dữ liệu đã có để fit và dự báo giai đoạn kế tiếp. Random K-fold thường không đáp ứng điều kiện này vì có thể đưa quan sát tương lai vào train.

Expanding window tăng dần lịch sử train; sliding window giữ một khoảng lịch sử gần hiện tại. Rolling-origin lặp đánh giá qua nhiều thời điểm. Gap và embargo giúp xử lý độ trễ hoặc overlap của target windows, nhưng không thể thay thế feature engineering đúng thời điểm.

Hãy phân biệt rolling one-step với fixed-origin multi-step, group lag theo entity, fit preprocessing bên trong từng fold và chọn metric phù hợp cho từng horizon. Dùng cross-validation trên development để chọn cấu hình, giữ test cuối theo thời gian để đánh giá sau cùng, đồng thời báo cáo kết quả theo fold và lưu ý các fold có thể phụ thuộc nhau.
