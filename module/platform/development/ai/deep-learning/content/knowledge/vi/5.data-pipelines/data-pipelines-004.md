# Chia dữ liệu theo người dùng, thực thể, thời gian hoặc nhóm để tránh rò rỉ

Một mô hình học sâu có thể đạt độ chính xác rất cao trên tập kiểm thử mà vẫn hoạt động kém khi triển khai. Một nguyên nhân phổ biến là **rò rỉ dữ liệu** (*data leakage*): tập huấn luyện hoặc quá trình lựa chọn mô hình vô tình tiếp cận thông tin sẽ không có khi dự đoán thật. Rò rỉ thường xảy ra khi các mẫu có quan hệ với nhau bị chia ngẫu nhiên, hoặc khi dữ liệu tương lai được dùng để dự đoán quá khứ.

Trong module **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Dù dùng CNN, Transformer, mô hình chuỗi thời gian hay GNN, **đường ranh giới train/validation/test phải phản ánh câu hỏi triển khai**. Kiến trúc mạnh không thể khắc phục kết luận sai từ một giao thức đánh giá bị rò rỉ.

Sau bài này, người học có thể:

- Phân biệt rò rỉ do cùng người dùng, cùng thực thể, cùng nhóm, trùng lặp mẫu, vượt mốc thời gian và tiền xử lý.
- Chọn đúng đơn vị chia dữ liệu dựa trên mục tiêu đánh giá trên người dùng/thực thể mới hay dữ liệu tương lai.
- Dùng các phương án chia theo nhóm, chia theo thời gian và kết hợp cả hai.
- Viết kiểm tra phát hiện sự giao nhau giữa các tập trước khi huấn luyện.
- Thiết kế pipeline mà mọi bước học từ dữ liệu chỉ được `fit` trên phần dữ liệu được phép.

## 1. Vì sao chia ngẫu nhiên từng dòng có thể sai?

Giả sử một bộ dữ liệu có 12.000 ảnh chụp từ 300 bệnh nhân, mỗi người có nhiều ảnh. Nếu xáo trộn rồi chia 80% train, 10% validation và 10% test **theo từng ảnh**, ảnh của một bệnh nhân có thể xuất hiện ở cả ba tập. Mạng nơ-ron có thể học đặc điểm riêng của người đó, thiết bị hoặc điều kiện chụp thay vì tín hiệu bệnh lý tổng quát.

Nếu mục tiêu là phân loại ảnh cho **bệnh nhân chưa từng xuất hiện**, test này không đo đúng nhiệm vụ triển khai. Cần chia **theo bệnh nhân** để tất cả ảnh của một bệnh nhân chỉ thuộc một tập.

Với dữ liệu số lượt truy cập theo ngày, chia ngẫu nhiên có thể đưa quan sát tháng 12 vào train và dùng tháng 9 để test. Kết quả đo được có thể phản ánh khả năng **nội suy** trong tập thời gian đã nhìn thấy, không phản ánh khả năng **dự báo** sau tháng 12.

**Nguyên tắc trung tâm:** quyết định cách chia dữ liệu dựa trên **đơn vị phải độc lập khi triển khai và thời điểm thông tin sẵn có**, không dựa vào việc thuật toán chia nào cho số liệu đẹp hơn.

### 1.1. Đơn vị quan sát, đơn vị độc lập và đơn vị triển khai

Ba đơn vị này có thể khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Đơn vị quan sát (*row/sample*) | Một bản ghi được đưa vào mô hình | Một khung hình, một câu nói, một giao dịch, một cửa sổ thời gian |
| Đơn vị nhóm/phụ thuộc | Nhiều quan sát chia sẻ nguồn hoặc thông tin | Cùng người nói, cùng bệnh nhân, cùng tài liệu gốc, cùng thiết bị |
| Đơn vị cần khái quát hóa | Đối tượng mới mà sản phẩm sẽ gặp | Người dùng chưa thấy, máy móc mới, ngày tương lai, đồ thị mới |

Nếu muốn mô hình khái quát hóa sang **nhóm mới**, các bản ghi cùng nhóm phải nằm trọn trong một tập. Nếu mục tiêu là **thời điểm tương lai**, cách đánh giá phải giữ thứ tự thời gian. Nếu cả hai đều quan trọng, cần thiết kế split thỏa cả hai điều kiện.

### 1.2. Các dạng rò rỉ dễ bị bỏ qua

1. **Rò rỉ thực thể/nhóm:** cùng người dùng, bệnh nhân, tài khoản, thiết bị, phiên quay hoặc tài liệu xuất hiện trong train và test.
2. **Rò rỉ thời gian:** thuộc tính, nhãn hoặc thống kê chỉ có trong tương lai được dùng cho một dự đoán ở quá khứ.
3. **Rò rỉ trùng lặp:** bản sao nguyên văn hoặc gần trùng xuất hiện ở cả train và test; augmentation của một ảnh gốc bị chia sang nhiều tập.
4. **Rò rỉ mục tiêu (*target leakage*):** đặc trưng chứa trực tiếp hay gián tiếp kết quả cần dự đoán, ví dụ trạng thái “đã hủy dịch vụ” khi dự đoán nguy cơ hủy trước đó.
5. **Rò rỉ qua tiền xử lý và lựa chọn mô hình:** chuẩn hóa, điền giá trị thiếu, chọn đặc trưng, tạo từ điển theo nhãn hoặc tối ưu siêu tham số trên toàn bộ dữ liệu, kể cả test.

Mức độ nghiêm trọng phụ thuộc vào **điều kiện triển khai**. Ví dụ, người dùng cũ xuất hiện ở train và test không nhất thiết sai nếu nhiệm vụ thật sự là dự đoán tương tác *mới* của cùng người dùng; khi đó vẫn phải bảo đảm tính đúng thời điểm và đánh giá cả khả năng tổng quát hóa theo người dùng nếu có yêu cầu.

## 2. Bảng chọn chiến lược chia dữ liệu

| Mục tiêu triển khai | Khóa cần giữ nguyên một nhóm | Chiến lược gợi ý | Điều phải kiểm tra |
|---|---|---|---|
| Phân loại ảnh của **bệnh nhân mới** | `patient_id` | Group split theo bệnh nhân | Không bệnh nhân nào ở nhiều tập |
| Nhận dạng âm thanh từ **người nói mới** | `speaker_id` | Group split theo người nói | Không trùng người nói, phiên ghi âm hoặc bản sao |
| Phân loại bình luận của **người dùng mới** | `user_id` | Group split theo người dùng | Không có ID người dùng ở cả train và test |
| Phân loại đoạn văn từ **tài liệu mới** | `document_id` hoặc `source_id` | Group split theo tài liệu/nguồn | Các đoạn cắt từ cùng nguồn không bị tách |
| Phân tích chuỗi cảm biến từ **máy mới** | `device_id` | Group split theo máy | Không có cửa sổ của cùng thiết bị nằm ở nhiều tập |
| Dự báo số truy cập **tuần tới** | Mốc thời gian và thời điểm nhãn khả dụng | Chronological split, rolling backtest | Không dùng nhãn/biến tương lai tại thời điểm phát dự báo |
| Dự báo hoạt động của **người dùng mới trong tương lai** | `user_id` *và* thời gian | Group + time split tùy giao thức triển khai | Nhóm test mới; train chỉ dùng dữ liệu đã có trước mốc |
| Dự đoán trên **đồ thị mới** | `graph_id` | Group split theo đồ thị | Cùng đồ thị hoặc biến thể của nó không xuất hiện ở nhiều tập |
| Đánh giá xếp hạng tài liệu cho **truy vấn mới** | `query_id` hoặc nhóm truy vấn tương đương | Group split theo truy vấn; cân nhắc thời gian | Không tách ứng viên của một truy vấn qua các tập |

Không nên mặc định rằng “chia 80/10/10” là giao thức đúng. Tỷ lệ chỉ quyết định kích thước, còn **nguyên tắc tạo tập độc lập và thứ tự quan sát** mới quyết định tính hợp lệ.

## 3. Chia theo người dùng, thực thể hoặc nhóm

### 3.1. Group split là gì?

Cho tập quan sát `D=\{(x_i,y_i,g_i)\}_{i=1}^{N}`, trong đó `g_i` là ID nhóm. Gọi `G_{\mathrm{train}}`, `G_{\mathrm{val}}` và `G_{\mathrm{test}}` là ba tập các ID nhóm:

$$
G_{\mathrm{train}}\cap G_{\mathrm{val}}=\varnothing,\quad
G_{\mathrm{train}}\cap G_{\mathrm{test}}=\varnothing,\quad
G_{\mathrm{val}}\cap G_{\mathrm{test}}=\varnothing.
$$

Tất cả bản ghi của một nhóm được chuyển cùng nhau. Điều này làm giảm cơ hội mô hình ghi nhớ đặc điểm riêng của nhóm để nhận diện các bản ghi ở tập đánh giá.

**Ví dụ âm thanh:** 40 người đọc cùng một bộ câu. Nếu chia theo từng đoạn ghi âm, mô hình nhận dạng lời nói có thể nhìn thấy cùng giọng nói ở train và test. Nếu đánh giá người nói chưa biết, hãy dùng `speaker_id`. Nếu một người được ghi âm dưới nhiều mã ID khác nhau, cần chuẩn hóa danh tính nhóm trước khi chia.

### 3.2. Các công cụ thường dùng

Trong hệ sinh thái Python, một số bộ chia của scikit-learn hữu ích:

- **`GroupShuffleSplit`:** tạo một phép chia train/test với các nhóm không giao nhau. Tỷ lệ `test_size` tính theo số nhóm, không bảo đảm đúng tỷ lệ số bản ghi nếu nhóm có kích thước khác nhau.
- **`GroupKFold`:** cross-validation trong đó cùng một nhóm không xuất hiện đồng thời ở train và validation của một fold. Các fold phải được tổ chức theo bài toán; đây không phải phép chia thời gian.
- **`StratifiedGroupKFold`:** cố gắng bảo toàn tỷ lệ lớp trong khi giữ các nhóm không giao nhau; bài toán cân bằng có thể không khả thi khi số nhóm ít hoặc một nhóm mang hầu hết lớp hiếm.

```python
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import StandardScaler

# Dữ liệu giả lập: 12 người dùng, mỗi người có ba phiên.
records = []
for user_num in range(1, 13):
    for session_num in range(3):
        records.append({
            "user_id": f"user_{user_num:02d}",
            "session_id": session_num,
            "duration": 10.0 + 2 * user_num + session_num,
            "clicks": float((user_num + session_num) % 5),
            "label": int((user_num + session_num) % 3 == 0),
        })
df = pd.DataFrame(records)

# Bước 1: giữ toàn bộ người dùng test ngoài tập phát triển.
outer_split = GroupShuffleSplit(
    n_splits=1, test_size=0.25, random_state=42
)
dev_idx, test_idx = next(
    outer_split.split(df, y=df["label"], groups=df["user_id"])
)
dev = df.iloc[dev_idx].copy()
test = df.iloc[test_idx].copy()

# Bước 2: tách train/validation từ tập phát triển, vẫn theo user_id.
inner_split = GroupShuffleSplit(
    n_splits=1, test_size=0.25, random_state=17
)
train_idx, val_idx = next(
    inner_split.split(dev, y=dev["label"], groups=dev["user_id"])
)
train = dev.iloc[train_idx].copy()
val = dev.iloc[val_idx].copy()

def users(frame):
    return set(frame["user_id"])

assert users(train).isdisjoint(users(val))
assert users(train).isdisjoint(users(test))
assert users(val).isdisjoint(users(test))

# Chỉ tính thống kê chuẩn hóa bằng train.
features = ["duration", "clicks"]
scaler = StandardScaler().fit(train[features])
X_train = scaler.transform(train[features])
X_val = scaler.transform(val[features])
X_test = scaler.transform(test[features])

y_train = train["label"].to_numpy()
y_val = val["label"].to_numpy()
y_test = test["label"].to_numpy()
print(len(users(train)), len(users(val)), len(users(test)))
```

Đây là **minh họa về chia nhóm và chuẩn hóa**, chưa phải vòng huấn luyện mạng nơ-ron. Sau khi tạo `X_train`, `X_val` và `X_test` có thể chuyển dữ liệu vào `Dataset`/`DataLoader` của PyTorch. Cách chia áp dụng tương tự cho vector embedding văn bản, đặc trưng âm thanh hoặc đặc trưng số của một mô hình đa phương thức.

**Chú ý:** `GroupShuffleSplit` phân nhóm theo số lượng nhóm và không bảo đảm cân bằng nhãn, số lượng mẫu hay đặc điểm dân số trong các tập. Với bộ dữ liệu nhỏ cần rà soát thống kê từng tập; nếu một lớp hiếm chỉ xuất hiện trong một nhóm, có thể không tạo được giao thức vừa tách nhóm tuyệt đối vừa giữ đủ lớp ở mọi tập. Không phá ranh giới nhóm chỉ để làm đẹp tỷ lệ.

### 3.3. Khi một bản ghi thuộc nhiều loại nhóm

Có những bộ dữ liệu mà một mẫu đồng thời gắn với `user_id`, `device_id` và `document_id`. Nếu sản phẩm phải khái quát hóa sang **cả người dùng mới lẫn thiết bị mới**, tách theo người dùng chưa bảo đảm thiết bị không xuất hiện ở cả train và test.

Một cách tư duy là dựng đồ thị liên kết các bản ghi khi chúng chia sẻ một định danh cần cô lập. **Thành phần liên thông** của đồ thị đó trở thành nhóm lớn nhất không thể tách mà không vi phạm điều kiện. Nhưng cách này có thể tạo một thành phần rất lớn, khiến bài toán chia không khả thi: phải trở về mục tiêu triển khai, ưu tiên khóa phụ thuộc nào thực sự bắt buộc, hoặc thu thập dữ liệu phù hợp hơn.

**Trùng lặp gần đúng** cũng là một dạng liên kết. Hai đoạn văn có sửa vài từ, nhiều crop của một ảnh gốc hoặc hai bản ghi âm cùng câu nói từ một nguồn có thể cần cùng nhóm nguồn. Chỉ kiểm tra trùng ID không phát hiện được mọi trường hợp.

## 4. Chia theo thời gian để mô phỏng dự báo thật

### 4.1. Quy tắc thông tin sẵn có tại mốc dự đoán

Với dự báo tại thời điểm `t`, ta chỉ được dùng đầu vào mà hệ thống thực tế biết tại thời điểm đó:

$$
\widehat y_{t+h}
=f_\theta\left(\text{thông tin có sẵn tại }t\right),
\qquad h>0.
$$

Ví dụ dự báo nhu cầu điện của ngày mai: nhiệt độ **quan sát thực tế** của ngày mai không có sẵn hôm nay. Dự báo thời tiết phát hành hôm nay có thể dùng được nếu đúng phiên bản dự báo mà hệ thống nhận được lúc đó.

Chia thời gian đơn giản theo mốc:

```text
Quá khứ                                      Tương lai
|------------- TRAIN -------------|--- VAL ---|--- TEST ---|
                                  t1          t2
       fit tham số                  chọn mô hình  đo cuối
```

Train dùng giai đoạn trước `t_1`, validation dùng giai đoạn `[t_1,t_2)` và test dùng giai đoạn từ `t_2` trở đi. Tuy nhiên, **timestamp của dòng đầu vào** chưa đủ để bảo đảm không rò rỉ. Phải xem **mốc kết thúc nhãn**, cửa sổ đặc trưng và độ trễ cập nhật dữ liệu.

### 4.2. Nhãn tương lai, khoảng loại trừ (*purge*) và khoảng đệm (*embargo*)

Giả sử một dòng có đặc trưng ở ngày `t` nhưng nhãn là giá trị tại `t+7`. Nếu train chứa dòng ngày 29/9, nhãn của nó phản ánh ngày 6/10 và có thể chồng lên giai đoạn validation bắt đầu 1/10. Nếu mục tiêu mô phỏng mô hình được huấn luyện tại ngày 1/10, nhãn ngày 6/10 **chưa sẵn có** nên dòng train đó phải bị loại.

Nguyên tắc tổng quát:

$$
\text{time\_label\_available}(i)\leq
\text{train\_cutoff}
\quad\text{với mọi mẫu dùng để huấn luyện tại cutoff.}
$$

- **Purge:** bỏ những dòng huấn luyện có vùng quan sát/nhãn tương lai chồng vào giai đoạn validation/test theo giao thức đã chọn.
- **Embargo/gap:** để một khoảng cách giữa các giai đoạn khi đặc trưng, nhãn hoặc quá trình ghi nhận có phụ thuộc/cập nhật trễ. Khoảng này phải căn cứ vào cửa sổ đặc trưng, chân trời dự báo và độ trễ dữ liệu, không chọn tùy tiện.
- **Lookback:** cửa sổ gồm dữ liệu quá khứ có thể sử dụng hợp lệ để phát dự báo. Việc cửa sổ của mẫu validation sử dụng quá khứ nằm trong giai đoạn train không tự động là rò rỉ, nếu quá khứ ấy thực sự có sẵn ở thời điểm dự báo và các nhãn/biến bị cấm không lọt vào feature.

Không phải mọi bài toán dự báo đều cần một embargo cố định. Cần vẽ rõ **thời điểm quan sát đầu vào, thời điểm phát dự báo và thời điểm nhãn sẵn có** trước khi quyết định khoảng đệm.

### 4.3. Ví dụ tạo cửa sổ thời gian với chân trời dự báo

```python
import numpy as np
import pandas as pd

# Minh họa: quan sát một giá trị mỗi ngày, dự đoán sau đúng 7 ngày.
dates = pd.date_range("2025-01-01", periods=150, freq="D")
signal = 20 + np.sin(np.arange(len(dates)) / 7)
df = pd.DataFrame({"date": dates, "signal": signal})

horizon_days = 7

# Tại ngày t, feature này chỉ sử dụng t-1, ..., t-7.
df["mean_previous_7"] = (
    df["signal"].shift(1).rolling(window=7).mean()
)

# Nhãn của dòng t là giá trị thực tế của t+7.
df["target_t_plus_7"] = df["signal"].shift(-horizon_days)
df["label_date"] = df["date"] + pd.Timedelta(days=horizon_days)
df = df.dropna().reset_index(drop=True)

train_cutoff = pd.Timestamp("2025-03-15")
val_cutoff = pd.Timestamp("2025-04-15")

# Các nhãn train đều đã có tại thời điểm train_cutoff.
train = df[df["label_date"] <= train_cutoff].copy()

# Validation phát dự báo sau train_cutoff, với nhãn
# có sẵn trước hoặc tại mốc bắt đầu test.
val = df[
    (df["date"] > train_cutoff)
    & (df["label_date"] <= val_cutoff)
].copy()

# Test chỉ gồm các dự báo phát hành sau val_cutoff.
test = df[df["date"] > val_cutoff].copy()

assert train["label_date"].max() <= train_cutoff
assert val["date"].min() > train_cutoff
assert val["label_date"].max() <= val_cutoff
assert test["date"].min() > val_cutoff
assert not train.empty and not val.empty and not test.empty
```

Các ranh giới trên dành cho thí nghiệm **dự báo một giá trị sau 7 ngày** với dữ liệu đã quan sát đủ để gán nhãn. Khi vận hành thật, quy trình cần lưu được **thời điểm nhãn được công bố/nhận**, vì nhãn có thể đến muộn hơn `label_date`. Với bài toán dự báo nhiều bước, hãy kiểm tra toàn bộ chân trời `t+1,\ldots,t+H`, không chỉ bước đầu.

Điểm quan trọng là phép `shift(1)` khi tạo trung bình lịch sử: nếu bỏ dịch trễ và dùng một rolling mean chứa giá trị tại thời điểm mục tiêu hoặc các giá trị sau mốc dự báo, mô hình có thể được hưởng thông tin không thể có khi chạy thật.

### 4.4. Backtesting cuốn chiếu

Một lần chia theo mốc có thể quá phụ thuộc vào đặc điểm giai đoạn test. **Rolling-origin evaluation** (*walk-forward backtesting*) đánh giá ở nhiều thời điểm phát dự báo:

```text
Fold 1: [TRAIN 1             ] [VAL 1]
Fold 2: [TRAIN 1 + đoạn mới         ] [VAL 2]
Fold 3: [TRAIN 1 + thêm đoạn mới           ] [VAL 3]
                                            thời gian →
```

Mỗi fold phải huấn luyện hoặc cập nhật mô hình **chỉ bằng dữ liệu sẵn có trước mốc phát dự báo của fold đó**. Trong nhiều thiết kế có thể mở rộng tập train qua các fold (*expanding window*) hoặc giữ một khoảng train cố định (*sliding window*). Kết quả cuối nên báo metric theo horizon và theo giai đoạn, đối chiếu với baseline như “lặp lại tuần trước”.

`TimeSeriesSplit` của scikit-learn là một điểm khởi đầu cho dãy quan sát **đã được sắp theo thời gian**; các tham số như `gap` có thể giúp loại một số mẫu sát ranh giới. Tuy nhiên, công cụ này **không tự hiểu** thời điểm nhãn sẵn có, nhóm thực thể, biến trễ hoặc các cửa sổ có độ dài khác nhau. Phải kiểm tra và bổ sung quy tắc purge/embargo phù hợp.

## 5. Khi cần đồng thời chia theo nhóm và thời gian

Đây là tình huống phổ biến trong dữ liệu người dùng, chuỗi cảm biến và các đồ thị thay đổi theo thời gian. Phải xác định **sản phẩm sẽ gặp ai và khi nào**:

| Câu hỏi triển khai | Người/thực thể trong test | Thời điểm test | Cách đánh giá |
|---|---|---|---|
| “Ngày mai người dùng **đã có lịch sử** sẽ làm gì?” | Có thể trùng người dùng train | Phải sau train | Split thời gian, đặc trưng lịch sử đúng mốc |
| “Mô hình có dùng được cho **người dùng mới** không?” | Không trùng ID người dùng train | Có thể trong cùng giai đoạn nếu phù hợp | Split nhóm theo người dùng |
| “Người dùng mới trong **một giai đoạn tương lai** sẽ ra sao?” | Người dùng test không ở train/validation | Sau mốc train | Split nhóm và thời gian cùng lúc |
| “Máy hiện tại có hỏng trong 24 giờ tới không?” | Có thể trùng thiết bị train | Mốc dự báo tương lai, nhãn đến sau | Chia thời gian theo sự kiện và bảo vệ chân trời nhãn |
| “Mô hình áp dụng lên **máy chưa từng thấy** vào quý tới?” | Thiết bị mới | Quý tương lai | Giữ thiết bị test độc lập, đồng thời khóa lịch sử được phép |

Không có một công cụ split chung bảo đảm mọi điều kiện. Một quy trình có thể là:

1. Dành một tập **thực thể mới** để test và bảo đảm các thực thể đó chưa từng góp dữ liệu vào bước học tham số hoặc lựa chọn mô hình, nếu đây là mục tiêu.
2. Chọn **mốc thời gian test**; trong train/validation, chỉ dùng nhãn và thuộc tính đã sẵn có theo mốc tương ứng.
3. Dùng các thực thể phát triển còn lại để tạo **validation theo nhóm và thời gian**. Nếu validation có nhiệm vụ đo khả năng gặp thực thể mới, cũng cần giữ thực thể validation ngoài train.
4. Phân tích thống kê số nhóm, số trường hợp dương, thời gian theo từng tập; kiểm tra cả ID, thời gian và quan hệ trùng lặp chéo.

**Lưu ý:** trong bài toán *cold-start* với thực thể mới hoàn toàn, không được dùng lịch sử của chính thực thể test trước thời điểm test nếu sản phẩm thực tế không có lịch sử đó. Ngược lại, nếu sản phẩm được phép quan sát một số sự kiện ban đầu để cá nhân hóa, phải mô tả rõ cửa sổ quan sát hợp lệ và khoảng thời gian đánh giá sau đó.

Nếu một user hoạt động trong cả giai đoạn train và test và nhiệm vụ chỉ là dự đoán hoạt động tương lai của user ấy, việc cùng user xuất hiện ở hai tập **có thể là thiết kế đúng**. Khi ấy cần kiểm soát dữ liệu tương lai và đánh giá theo nhóm user để báo cáo ổn định, thay vì tuyên bố sai rằng mọi chia theo thời gian đều bắt buộc cấm trùng ID.

## 6. Chống rò rỉ trong toàn bộ pipeline huấn luyện

Chia đúng dữ liệu là bước đầu. Phần còn lại của pipeline cũng phải tuân theo ranh giới:

```text
Dữ liệu gốc
   |
   v
Xác định đơn vị độc lập, ID nhóm và mốc sẵn có của nhãn
   |
   v
Tách TRAIN / VALIDATION / TEST theo mục tiêu triển khai
   |
   +--> TRAIN: fit chuẩn hóa, imputation, tokenizer/vocabulary nếu học từ corpus,
   |           chọn đặc trưng, lấy mẫu để cân bằng, huấn luyện trọng số
   |
   +--> VALIDATION: chỉ transform bằng bước đã fit trên TRAIN;
   |                chọn hyperparameter, threshold, checkpoint
   |
   +--> TEST: transform bằng pipeline đã khóa; đánh giá cuối cùng
```

### 6.1. Những bước phải được fit đúng phạm vi

| Bước | Rò rỉ nếu làm trên toàn bộ dữ liệu | Cách làm an toàn |
|---|---|---|
| Chuẩn hóa `StandardScaler`, normalization có thống kê học được | Trung bình/phương sai test góp vào phép biến đổi train | Fit trên train; transform validation/test bằng tham số train |
| Imputation | Trung vị hoặc mô hình điền thiếu học từ test | Fit trên train; transform các tập còn lại |
| Chọn đặc trưng theo nhãn | Dùng nhãn validation/test để quyết định feature | Chọn trong train, kiểm chứng trên validation; không chọn trên test |
| Oversampling/SMOTE | Bản sao hoặc mẫu tổng hợp tràn qua các tập | Split trước; oversample chỉ trong train của mỗi fold |
| Từ điển/tokenizer học từ dữ liệu | Tần suất token của test ảnh hưởng vocabulary | Fit trên train, trừ khi giao thức công khai cho phép pretrained vocabulary cố định bên ngoài |
| Target encoding, thống kê nhóm | Nhãn của chính mẫu hoặc nhãn tương lai lộ vào feature | Out-of-fold encoding trên train, chỉ dùng lịch sử cho phép tại inference |
| Augmentation và tạo cửa sổ | Nhiều biến thể của cùng nguồn bị chia sang test | Gán ID nguồn và split trước khi tạo biến thể cần phân nhóm |
| Chọn checkpoint, threshold, hyperparameter | Test bị dùng làm tập validation thứ hai | Chọn trên validation; chấm điểm test sau khi chốt mô hình |

Thư viện PyTorch không tự ngăn rò rỉ: một `Dataset` hoặc `DataLoader` hoàn toàn có thể nhận danh sách file sai. Nên xác định train/validation/test trên bảng metadata đã kiểm tra trước khi tạo các dataset object. Với ảnh, áp dụng augmentation ngẫu nhiên cho **train**; validation/test thường cần biến đổi xác định để so sánh công bằng, trừ khi đang đánh giá riêng kỹ thuật test-time augmentation.

### 6.2. Tiền huấn luyện và dữ liệu bên ngoài

Sử dụng mô hình pretrained không tự động là rò rỉ. Nhưng nếu mô hình pretrained đã nhìn thấy các ví dụ thuộc benchmark test hoặc chứa trực tiếp nhãn/đáp án, kết quả có thể bị **nhiễm dữ liệu đánh giá**. Nên ghi rõ nguồn pretrained, thời điểm, giới hạn dữ liệu và các kiểm tra trùng lặp khả thi.

Trong bài toán truy hồi văn bản hoặc hệ thống sinh câu trả lời có truy hồi, cần phân biệt **tài liệu mà sản phẩm thực tế được quyền truy cập khi inference** và **nhãn đánh giá dùng để chấm kết quả**. Nếu tài liệu test hay câu trả lời chuẩn vô tình lọt vào chỉ mục truy hồi ngoài giao thức cho phép, mô hình có thể giải bằng tra cứu đáp án thay vì tổng quát hóa.

## 7. Đặc thù của từng phương thức dữ liệu

### 7.1. Ảnh và video

Các frame liền nhau trong một video gần như giống nhau. Chia từng frame ngẫu nhiên khiến test dễ bất thường. Nếu cần áp dụng cho **video/chủ thể/cảnh mới**, hãy dùng `video_id`, `subject_id` hoặc `scene_id` và bảo đảm các bản crop, resize, augmentation từ cùng nguồn không bị tách.

Với nhiều camera đặt cố định, đánh giá trên camera mới có thể đòi hỏi split theo `camera_id`. Nếu mô hình sẽ dùng lại trên camera cũ nhưng ở các ngày tương lai, split theo thời gian là câu hỏi khác.

### 7.2. Âm thanh

Âm thanh thường có nguồn phụ thuộc theo `speaker_id`, `recording_id`, `microphone_id` hoặc phiên ghi. Nếu bài toán là nhận diện giọng người lạ, split theo người nói. Nếu là phát hiện sự kiện âm thanh trong bản ghi mới, các đoạn cắt từ một bản ghi nên cùng tập và cần xét những tiếng nền gần trùng giữa các bản ghi.

### 7.3. Văn bản

Nhiều đoạn có thể được cắt từ cùng tài liệu, hoặc trích từ cùng một cuộc hội thoại. Với phân loại đoạn văn, nên nhóm theo `document_id` hoặc `conversation_id` tùy đối tượng triển khai. Với dữ liệu mạng xã hội, cùng thông điệp được đăng lại hoặc có thay đổi nhỏ cần được kiểm tra trùng lặp.

Đối với đánh giá xếp hạng, không tách các ứng viên của **một truy vấn** sang train và test. Nếu các truy vấn có biểu thức gần đồng nghĩa hoặc lấy từ cùng một chủ đề/phiên, có thể cần nhóm thêm theo truy vấn chuẩn hóa hoặc phiên, tùy mục tiêu.

### 7.4. Chuỗi thời gian

Đừng chia các **cửa sổ thời gian đã tạo** một cách ngẫu nhiên nếu các cửa sổ chồng lắp. Hai cửa sổ kề nhau có thể chia sẻ gần như toàn bộ giá trị đầu vào và đôi khi chia sẻ cả nhãn tương lai. Nên xác định ranh giới thời gian trước, hoặc dùng thủ tục bảo đảm không rò rỉ qua cửa sổ theo chân trời dự báo.

Với nhiều thiết bị/khách hàng, cần phân biệt dự báo cho thiết bị đang có lịch sử và dự báo cho thiết bị mới; mô hình chung có thể hợp lệ khi sử dụng nhiều series trong train, nhưng validation/test phải mô phỏng đúng thiết bị và thời điểm vận hành.

### 7.5. Đồ thị

Với **phân loại toàn đồ thị** như dự đoán thuộc tính phân tử, có thể split theo `graph_id`. Nếu các đồ thị có cấu trúc gần trùng hoặc cùng khung phân tử (*scaffold*), split theo scaffold có thể phản ánh tốt hơn khả năng khái quát hóa sang cấu trúc mới.

Với **phân loại nút**, cần phân biệt:

- **Transductive:** toàn bộ cấu trúc đồ thị và có thể cả đặc trưng của nút test được phép xuất hiện trong quá trình học, nhưng **nhãn test** không được dùng để train/lựa chọn mô hình. Việc đồ thị có nút test không tự động cấu thành rò rỉ nếu giao thức nêu rõ.
- **Inductive:** mô hình phải dự đoán cho nút/đồ thị mới chưa thấy tại train; yêu cầu tách cấu trúc và đặc trưng phù hợp với ngữ cảnh triển khai.

Với **link prediction**, một cạnh dương dùng làm nhãn test không được đồng thời nằm trong tập cạnh thông điệp nếu điều đó làm lộ trực tiếp đáp án. Quy trình sinh mẫu âm, trích subgraph, feature engineering và edge split cũng phải tuân theo điều kiện thời gian và loại thông tin được phép.

## 8. Kiểm tra tự động trước khi chạy thí nghiệm

### 8.1. Không giao nhau theo nhóm

Một số phép kiểm tra cơ bản:

```python
def assert_group_disjoint(train, val, test, group_col):
    g_train = set(train[group_col].dropna())
    g_val = set(val[group_col].dropna())
    g_test = set(test[group_col].dropna())

    assert g_train.isdisjoint(g_val), "Trùng nhóm train/validation"
    assert g_train.isdisjoint(g_test), "Trùng nhóm train/test"
    assert g_val.isdisjoint(g_test), "Trùng nhóm validation/test"

    # ID nhóm bị thiếu cần xử lý trước; không được mặc nhiên bỏ qua.
    assert train[group_col].notna().all()
    assert val[group_col].notna().all()
    assert test[group_col].notna().all()

    print("PASS: các tập độc lập theo", group_col)

# Ví dụ khi yêu cầu đánh giá trên người dùng mới:
assert_group_disjoint(train, val, test, "user_id")
```

Hàm trên giả định các biến `train`, `val` và `test` là bảng dữ liệu có cột nhóm; chạy riêng với mỗi khóa cần cô lập. Nếu ID có giá trị rỗng, sai chính tả hoặc nhiều ID đại diện cùng một người, cần làm sạch và đối chiếu trước khi kiểm tra.

### 8.2. Kiểm tra thời điểm và trùng lặp

Khi mục tiêu là test trên tương lai, có thể bổ sung:

```python
# Các cột minh họa: prediction_time, label_available_time.
# Mỗi hàng là một ví dụ được tạo từ một mốc dự báo.
assert train["label_available_time"].max() <= train_cutoff
assert val["prediction_time"].min() > train_cutoff
assert test["prediction_time"].min() > val_cutoff

# Nếu dữ liệu có sample_id duy nhất theo nguồn:
assert set(train["sample_id"]).isdisjoint(set(test["sample_id"]))
```

Đoạn kiểm tra chỉ là **mẫu để tích hợp**: cần tạo `label_available_time`, `prediction_time`, `train_cutoff` và `val_cutoff` theo bài toán thật. Chỉ kiểm tra min/max timestamp cũng chưa đủ nếu một đặc trưng chứa dữ liệu sau `prediction_time`; phải kiểm tra **thời điểm sẵn có của từng feature**.

### 8.3. Báo cáo thống kê split

Trước khi đào tạo, cần lưu tối thiểu:

1. Số hàng và số nhóm trong từng tập; số lớp và tỷ lệ nhãn (đối với classification).
2. Phân phối kích thước nhóm và số lượng trường hợp thuộc nhóm hiếm.
3. Khoảng thời gian bao phủ của đầu vào, của nhãn và các khoảng gap/purge đã áp dụng.
4. Tỷ lệ bản ghi trùng và gần trùng qua các tập theo đơn vị nguồn.
5. Phiên bản quy tắc split, seed (nếu chia ngẫu nhiên theo nhóm), và mã định danh cố định của tập để tái lập.

Trong các lần so sánh kiến trúc, ví dụ CNN với ViT trên ảnh hoặc RNN với Transformer trên chuỗi thời gian, phải dùng **cùng giao thức split** để chênh lệch metric có ý nghĩa. Không chọn lại split vì một mô hình đạt điểm thấp.

## 9. Một tình huống thiết kế hoàn chỉnh

Giả sử xây hệ thống dự báo nguy cơ thiết bị công nghiệp lỗi trong 7 ngày tới. Mỗi thiết bị sinh nhiều bản ghi cảm biến mỗi ngày. Nhóm có hai mục tiêu nghiên cứu:

- **Mục tiêu A:** dự báo cho **các thiết bị đã có lịch sử**, ở những tuần tiếp theo.
- **Mục tiêu B:** dự báo cho **mẫu thiết bị mới**, khi triển khai tại nhà máy khác trong quý tới.

Hai mục tiêu dẫn đến hai giao thức:

| Quyết định | Mục tiêu A | Mục tiêu B |
|---|---|---|
| Đơn vị test | Mốc dự báo tương lai trên thiết bị quen thuộc | Thiết bị chưa từng góp dữ liệu train |
| Có cho `device_id` xuất hiện ở train và test? | Có thể có, nếu lịch sử ấy thực sự có khi dự báo | Không |
| Cách chia cốt lõi | Theo thời gian và thời điểm nhãn sẵn có | Theo `device_id`, kết hợp mốc thời gian cho quý tương lai |
| Feature hợp lệ | Chỉ cảm biến/lịch bảo trì đã biết tại mốc dự báo | Chỉ dữ liệu mà nhà máy mới cho phép quan sát ở thời điểm dự báo |
| Điểm dễ rò rỉ | Nhãn trong 7 ngày sau cutoff; rolling window lộ ngày mai | Cùng thiết bị qua mã khác, thông số chuẩn hóa fit từ test, lịch sử nhà máy đích chưa được phép |
| Metric | PR-AUC, recall theo mức báo động; báo theo thời gian | PR-AUC/recall theo thiết bị/nhà máy mới; báo độ biến thiên giữa nhóm |

Giả sử phát dự báo vào ngày 30/6. Nếu một bản ghi train có nhãn “hỏng trong bảy ngày tới” chỉ xác nhận được vào 3/7 thì nhãn đó **chưa biết tại 30/6**, dù các cảm biến đầu vào được đo trong tháng 6. Muốn mô phỏng đúng vận hành ngày 30/6, phải loại bản ghi ấy khỏi tập huấn luyện tại cutoff.

Khi so sánh hai mạng nơ-ron, nên báo thêm kết quả theo từng thiết bị hoặc nhà máy và trên nhiều mốc thời gian; chỉ nhìn accuracy trung bình từng hàng có thể che khuất việc mô hình hoạt động kém trên các nhóm hiếm. Nếu 90% hàng thuộc một thiết bị lớn, metric gộp theo hàng sẽ bị thiết bị ấy chi phối. Chọn cách tổng hợp metric theo **mẫu**, **thiết bị** hay **nhà máy** phải dựa trên câu hỏi ứng dụng.

## 10. Các lỗi điển hình

| Dấu hiệu | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| Validation/test rất tốt nhưng suy luận người dùng mới kém | Random row split khiến cùng người ở nhiều tập | Chia theo `user_id` hoặc nhóm thực thể phù hợp |
| Mô hình nhận dạng âm thanh đo tốt, đổi người nói thì giảm mạnh | Các đoạn của cùng speaker có mặt ở train và test | Group split theo `speaker_id`, kiểm tra recording/session |
| Dự báo gần như hoàn hảo nhưng chạy thật kém | Feature từ tương lai hoặc nhãn vượt cutoff | Khóa mốc thời gian có dữ liệu, kiểm tra thời điểm nhãn sẵn có |
| Sau augmentation, test chứa ảnh gần như giống train | Biến thể của cùng ảnh gốc ở nhiều tập | Split theo `source_image_id` trước augmentation |
| Điểm CV cao hơn test cuối rất nhiều | Preprocessing/feature selection fit ngoài mỗi fold | Đặt biến đổi trong pipeline và fit lại trong từng fold train |
| F1 quá biến động giữa fold | Một số nhóm lớn hoặc lớp hiếm chỉ xuất hiện ở vài nhóm | Kiểm tra phân bố nhóm/lớp; tăng dữ liệu hoặc đổi giao thức có cơ sở |
| GNN đánh giá cạnh test “đúng” ngay từ đầu | Cạnh mục tiêu còn trong adjacency/message passing | Tách edge theo mục tiêu và kiểm toán feature/subgraph |
| Thêm nhiều seed vẫn không cải thiện kết quả thực tế | Split có thiên lệch hệ thống hoặc leakage | Kiểm toán thiết kế dữ liệu và mở rộng đánh giá theo miền/thời gian |

## 11. Bài tự kiểm tra

Với mỗi tình huống, hãy nêu **đơn vị chia**, **điểm có thể rò rỉ** và **phép kiểm tra trước huấn luyện**.

1. Có 50.000 khung hình trích từ 200 video. Mô hình cần phân loại nội dung của **video mới**. Nên chia theo khung hay theo video?
2. Mỗi người đọc 20 câu. Mô hình nhận dạng tiếng nói dự kiến triển khai cho **người chưa từng nghe**. Dùng `utterance_id` hay `speaker_id` làm nhóm chính?
3. Một cửa hàng dự báo doanh số ngày mai bằng trung bình doanh số bảy ngày gần đây. Hàm tạo đặc trưng gọi `rolling(7).mean()` trên cột doanh số trước khi `shift`. Điều gì phải kiểm tra?
4. Hệ thống dự đoán người dùng hiện tại có quay lại vào tuần sau. Dữ liệu cùng người dùng xuất hiện ở train và test theo các tuần khác nhau. Điều này luôn là rò rỉ không?
5. Cùng một tài liệu được chia thành 30 đoạn ngắn để phân loại. Nếu 20 đoạn vào train và 10 đoạn vào test, hệ thống đang đo khả năng nào và có thể sai lệch với nhiệm vụ gì?
6. Một GNN làm phân loại nút transductive, được cho phép biết cấu trúc và feature của toàn bộ đồ thị ngay từ đầu nhưng chỉ biết nhãn một phần nút. Có nhất thiết phải xóa toàn bộ nút test khỏi đồ thị?
7. Một mẫu phát dự báo ngày 28/6 nhưng nhãn “có sự cố trong bảy ngày tiếp theo” chỉ có thể xác nhận ngày 5/7. Mô hình được huấn luyện tại ngày 30/6 có thể dùng mẫu này không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Chia theo **`video_id`**; mọi khung của một video nằm cùng tập. Kiểm tra ID và trùng lặp gần giữa các video.
2. Chia theo **`speaker_id`**; kiểm tra xem nhiều mã người nói có thuộc cùng một cá nhân không và có bản ghi trùng không.
3. Xác định rõ mốc phát dự báo. Nếu đang dự đoán `y_{t+1}` từ cuối ngày `t`, rolling gồm `y_t` có thể **hợp lệ**, vì `y_t` đã biết; nếu dự đoán `y_t` trước khi ngày `t` kết thúc thì dùng `y_t` sẽ rò rỉ. Phải dùng `shift` tương ứng với thời điểm dự báo, không áp dụng một quy tắc dịch cố định cho mọi bài toán.
4. **Không.** Nếu mục tiêu là dự đoán tuần tới cho người dùng cũ có lịch sử, split theo thời gian có thể đúng. Tuy nhiên phải tránh dùng nhãn/feature tương lai và nên đánh giá riêng khả năng tổng quát hóa sang người dùng mới nếu sản phẩm cần.
5. Đang đánh giá trên các đoạn mới của **tài liệu từng thấy**; điều đó có thể quá lạc quan nếu mục tiêu là dự đoán trên **tài liệu mới**. Chia theo `document_id` hoặc nguồn gốc hợp lệ.
6. **Không nhất thiết.** Trong giao thức transductive, cấu trúc và feature nút test có thể được dùng nếu quy định cho phép, nhưng không được dùng **nhãn test** để học và chọn mô hình. Với inductive, yêu cầu khác.
7. **Không.** Nhãn của mẫu chưa có tại cutoff 30/6. Phải loại hoặc chỉ đưa vào train sau khi nhãn thật sự sẵn có.

</details>

**Ghi nhớ:** Chia dữ liệu đúng nghĩa là tạo ra một phép thử mà mô hình chỉ được sử dụng **thông tin và mối quan hệ thực sự có sẵn trong bối cảnh dự đoán**. Hãy hỏi “mẫu nào chia sẻ nguồn với nhau?”, “đối tượng nào phải là mới?”, “thông tin có ở thời điểm nào?” và “bước nào của pipeline học từ tập nào?” trước khi quyết định split hoặc so sánh kết quả mạng nơ-ron.
