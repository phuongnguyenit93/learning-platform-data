# Thiết kế tập train, validation và test theo cấu trúc bài toán

Trong **AI_DEEP_LEARNING**, chúng ta **thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, rồi **so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm**. Các phép so sánh chỉ có giá trị khi cách chia dữ liệu phản ánh đúng điều kiện mà mô hình sẽ gặp sau triển khai. Nếu ảnh cùng bệnh nhân, bản ghi của cùng người nói, các cửa sổ thời gian chồng lấn hoặc cạnh liên quan của cùng đồ thị bị phân tán tùy tiện giữa các tập, một điểm số test cao có thể chỉ cho thấy mô hình đã gặp thông tin gần giống trong quá trình học.

**Nguyên tắc cốt lõi:** Đơn vị được chia phải là **đơn vị độc lập phù hợp với câu hỏi tổng quát hóa**, không nhất thiết là từng dòng của bảng hay từng tệp. Cần quyết định **mô hình sẽ dự đoán cho ai, ở thời điểm nào, trên đối tượng nào** trước khi tạo train/validation/test.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt vai trò của train, validation và test, cũng như lý do giữ test độc lập với quá trình lựa chọn mô hình.
2. Chọn đơn vị chia theo mẫu độc lập, nhóm thực thể, thời gian, không gian hoặc cấu trúc đồ thị.
3. Phát hiện rò rỉ dữ liệu ở bước chia, chuẩn hóa, tạo cửa sổ, tăng cường dữ liệu, tạo embedding và lựa chọn ngưỡng.
4. Xây dựng split có thể tái lập và kiểm tra tự động các điều kiện không giao nhau.
5. Thiết kế giao thức so sánh công bằng cho CNN, Transformer, GNN, mô hình chuỗi và các cách tiền huấn luyện khác nhau.

## 1. Ba tập dữ liệu phục vụ ba quyết định khác nhau

| Tập | Dùng để làm gì? | Những thao tác được phép | Những điều không nên làm |
|---|---|---|---|
| **Train** | Ước lượng trọng số và tham số học từ dữ liệu | Backprop, cập nhật optimizer, fit thống kê tiền xử lý, học từ dữ liệu chưa nhãn nếu giao thức cho phép | Đưa dữ liệu từ validation/test vào quá trình fit mà không khai báo |
| **Validation** | Chọn kiến trúc, siêu tham số, checkpoint, ngưỡng và quyết định dừng sớm | Tính metric, đối chiếu các cấu hình, chọn mô hình | Cập nhật gradient bằng nhãn validation khi đang coi đó là tập đánh giá độc lập |
| **Test** | Ước lượng chất lượng sau khi **khóa** quy trình chọn mô hình | Báo cáo metric cuối, khoảng tin cậy, phân tích sai số theo kế hoạch | Thử đi thử lại rồi điều chỉnh mô hình theo kết quả test |

Một quy trình điển hình:

```mermaid
flowchart TD
    A["Dữ liệu thô đã xác minh nguồn và nhãn"] --> B["Xác định đơn vị độc lập và mục tiêu triển khai"]
    B --> C["Tạo manifest train / validation / test"]
    C --> D["Fit tiền xử lý và học mô hình chỉ trên train"]
    D --> E["Chọn cấu hình bằng validation"]
    E --> F["Khóa cấu hình và quy trình đánh giá"]
    F --> G["Đánh giá cuối trên test"]
    G --> H["Báo cáo độ chính xác, sai số, độ ổn định và giới hạn"]
```

### 1.1. Vì sao validation không thay test?

Giả sử thử 40 cấu hình learning rate, augment, dropout, kiến trúc và số epoch. Dù không gọi `backward()` trên validation, việc **chọn cấu hình tốt nhất theo validation** đã khiến kết quả của tập này tác động đến mô hình được giữ lại. Số điểm cao nhất trên validation có thể có một phần may mắn do lựa chọn nhiều lần.

Test cung cấp một phép đo độc lập hơn **khi được giữ ngoài vòng chọn mô hình**. Nếu sau khi xem test, nhóm nghiên cứu tiếp tục sửa pipeline, đổi ngưỡng hay chọn phiên bản có điểm test cao nhất, test cũng đang trở thành tập validation mới. Khi đó cần nói rõ việc chọn lọc đã xảy ra và, nếu muốn một đánh giá cuối độc lập, phải có tập test mới.

### 1.2. Tỉ lệ 70/15/15 hay 80/10/10 không phải quy luật

Không có tỉ lệ cố định áp dụng cho mọi bài toán. Quyết định phụ thuộc:

- **Số đơn vị độc lập**, không chỉ số dòng. Một triệu ảnh chụp từ 10 bệnh nhân vẫn có rất ít nhóm độc lập nếu mục tiêu là dự đoán trên bệnh nhân mới.
- **Lớp hiếm và độ khó metric**: test cần đủ ca dương, đối tượng, giai đoạn và nhóm để tính chỉ số có ý nghĩa.
- **Sự thay đổi theo thời gian**: có khi các quý gần nhất bắt buộc dành cho validation/test thay vì dùng tỉ lệ ngẫu nhiên.
- **Quy mô dữ liệu**: bộ dữ liệu nhỏ có thể dùng cross-validation cho lựa chọn mô hình, đồng thời giữ một tập test ngoài cùng nếu khả thi.
- **Mục tiêu triển khai**: dự báo cho cùng máy trong tương lai khác với dự đoán cho máy chưa từng thấy.

Tỉ lệ tính theo **nhóm** không bảo đảm tỉ lệ theo **số dòng** nếu mỗi nhóm có số mẫu khác nhau. Khi báo cáo, nêu cả số mẫu, số nhóm và số mẫu theo lớp của từng tập.

## 2. Xác định bài toán trước khi chọn chiến lược chia

Hãy diễn đạt câu hỏi đánh giá thành một câu cụ thể, chẳng hạn: “Dùng dữ liệu đến cuối tháng 9 để dự báo lỗi máy của tháng 10”, hoặc “Dự đoán bệnh trên ảnh của **bệnh nhân mới**”, hoặc “Phân loại nút xuất hiện trong **đồ thị mới**”. Ba câu hỏi đó đòi hỏi ba cách chia khác nhau.

### 2.1. Đơn vị quan sát so với đơn vị độc lập

Ví dụ một bộ ảnh y tế có cấu trúc:

```text
Bệnh nhân
  └── Lần khám
       └── Ảnh chụp
            └── Patch / crop / augmentation
```

Đơn vị mà mô hình nhận là **patch ảnh**, nhưng đơn vị cần tách để đo năng lực trên người mới thường là **bệnh nhân**. Nếu chia từng patch ngẫu nhiên, hai patch từ cùng ảnh hoặc cùng bệnh nhân có thể đi vào cả train và test. Dù đường dẫn tệp khác nhau, chúng vẫn mang thông tin rất giống nhau.

Đối với dữ liệu âm thanh, nhóm có thể là **speaker**, **phiên ghi**, **thiết bị** hoặc **môi trường thu**. Đối với văn bản, đó có thể là **người viết**, **cuộc hội thoại**, **tài liệu gốc** hay **chuỗi bản sao gần trùng**. Đối với chuỗi thời gian, nhóm có thể là **thiết bị, cửa hàng, người dùng**; đồng thời còn có quan hệ thời gian. Đối với đồ thị, đơn vị có thể là **nút, cạnh, toàn đồ thị hoặc một mốc thời gian của đồ thị**, tùy bài toán.

### 2.2. Ma trận chọn chiến lược

| Tình huống triển khai | Chiến lược chia ưu tiên | Lỗi của chia ngẫu nhiên theo dòng |
|---|---|---|
| Dữ liệu độc lập gần như i.i.d., không có nhóm liên quan | Random split; có thể **stratify** theo lớp | Không quá nghiêm trọng nếu giả định độc lập thực sự phù hợp |
| Dự đoán trên **bệnh nhân/người nói/thiết bị mới** | **Group split** theo ID thực thể | Cùng người/máy ở cả train và test |
| Dự đoán **tương lai** từ quá khứ | **Chronological split**, có thể rolling-origin | Mẫu tương lai hoặc nhãn tương lai rò vào train |
| Cả **thực thể mới** và **thời gian mới** | Chia theo **nhóm và thời gian**; kiểm tra riêng từng yêu cầu | Đạt yêu cầu thời gian nhưng vẫn ghi nhớ thực thể cũ, hoặc ngược lại |
| Dự đoán ở **địa điểm/khu vực mới** | Spatial/block split, đôi khi cần buffer địa lý | Ô ảnh hoặc điểm đo kề sát nhau giữa các tập |
| Phân loại **đồ thị mới** | Split **theo toàn bộ graph** | Các nút/cạnh của cùng graph lọt giữa các tập |
| Dự đoán **nút trên đồ thị cố định** | Node split theo giao thức **transductive** hoặc **inductive** đã công bố | Dùng nhãn test hoặc đặc trưng không được phép trong train |
| Dự đoán **liên kết** | Edge split với xử lý đúng cạnh dương/âm và thông tin message passing | Cạnh đích xuất hiện trong input graph hoặc mẫu âm trùng cạnh dương |
| Mô hình quyết định tuần tự / RL | Tách môi trường, bản đồ, seed, episode hoặc khoảng thời gian để đánh giá | Episode gần trùng hay map huấn luyện xuất hiện ở đánh giá |

**Không có cách chia “đúng” nếu chưa nêu rõ năng lực muốn đo.** Một node-classification transductive trên cùng graph có thể hợp lệ dù mô hình nhìn thấy đặc trưng nút test, miễn là nhãn test được giữ ẩn theo giao thức. Nhưng điều đó **không đo khả năng tổng quát trên graph mới**.

## 3. Chia ngẫu nhiên, stratification và độc lập mẫu

Khi các đơn vị gần độc lập và cùng phân phối với bài toán triển khai, có thể chia ngẫu nhiên với seed được cố định. Với phân loại có nhiều lớp, **stratified split** cố giữ tương đối tỷ lệ nhãn của từng lớp trong mỗi tập.

```python
from sklearn.model_selection import train_test_split

# X, y là dữ liệu và nhãn đã có; mỗi hàng là một đơn vị độc lập.
idx = list(range(len(y)))
dev_idx, test_idx = train_test_split(
    idx, test_size=0.20, random_state=42, stratify=y
)
train_idx, val_idx = train_test_split(
    dev_idx, test_size=0.25, random_state=42,
    stratify=[y[i] for i in dev_idx]
)
# Nếu đủ mẫu ở mọi lớp: gần 60% train, 20% val, 20% test.
```

Ví dụ này chỉ phù hợp khi **thực sự có độc lập theo dòng** và mỗi lớp có đủ mẫu cho các phép chia. Trong dữ liệu đa nhãn, việc stratify theo một nhãn chính không bảo toàn đồng thời phân phối tất cả nhãn; có thể cần thuật toán chia đa nhãn chuyên biệt. Với nhãn cực hiếm, một số split không có mẫu của lớp đó khiến F1/recall trở nên không ổn định; cần báo cáo giới hạn thay vì “làm đẹp” test bằng cách chuyển mẫu sau khi đã xem kết quả.

**Stratification không sửa được rò rỉ nhóm**: giữ tỷ lệ bệnh nhưng vẫn để ảnh cùng bệnh nhân xuất hiện ở cả train và test là sai nếu mục tiêu là tổng quát trên bệnh nhân mới.

## 4. Chia theo nhóm: giữ thực thể liên quan trong cùng tập

Giả sử mỗi máy công nghiệp tạo ra hàng nghìn cửa sổ cảm biến. Nếu muốn dự đoán trên **máy chưa từng thấy**, phải nhóm theo `machine_id` trước khi chia. Tương tự: theo `patient_id` trong y tế, `speaker_id` trong nhận dạng người nói, `document_id` trong dữ liệu gồm nhiều đoạn trích từ cùng tài liệu.

### 4.1. Ví dụ chạy được: chia hai bước bằng GroupShuffleSplit

Đoạn mã dưới đây tạo **60 nhóm**, mỗi nhóm 4 mẫu chỉ để trình bày cơ chế chia; các đặc trưng được sinh ngẫu nhiên, không đại diện cho tín hiệu học máy thực tế. Ta chia khoảng **60/20/20 theo số nhóm**, rồi xác nhận không một nhóm nào xuất hiện ở hai tập.

```python
import numpy as np
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import StandardScaler

rng = np.random.default_rng(42)
groups = np.repeat(np.arange(60), 4)    # 60 thiết bị, 4 mẫu/thiết bị
X = rng.normal(size=(len(groups), 12))  # Dữ liệu minh họa
y = (groups % 3 == 0).astype(int)       # Nhãn minh họa, không có giá trị dự báo

# Bước 1: tách test theo toàn bộ nhóm.
outer = GroupShuffleSplit(
    n_splits=1, test_size=0.20, random_state=42
)
dev_idx, test_idx = next(outer.split(X, y, groups=groups))

# Bước 2: từ phần còn lại, tách validation theo nhóm.
inner = GroupShuffleSplit(
    n_splits=1, test_size=0.25, random_state=43
)
train_rel, val_rel = next(inner.split(
    X[dev_idx], y[dev_idx], groups=groups[dev_idx]
))
train_idx = dev_idx[train_rel]
val_idx = dev_idx[val_rel]

# Kiểm tra tập nhóm không giao nhau.
g_train = set(groups[train_idx])
g_val = set(groups[val_idx])
g_test = set(groups[test_idx])
assert g_train.isdisjoint(g_val)
assert g_train.isdisjoint(g_test)
assert g_val.isdisjoint(g_test)
assert len(g_train | g_val | g_test) == 60

# Fit biến đổi số liệu CHỈ trên train.
scaler = StandardScaler().fit(X[train_idx])
X_train = scaler.transform(X[train_idx])
X_val = scaler.transform(X[val_idx])
X_test = scaler.transform(X[test_idx])

print("Số nhóm:", len(g_train), len(g_val), len(g_test))
print("Số mẫu:", len(train_idx), len(val_idx), len(test_idx))
```

Trong dữ liệu thực, số mẫu của từng nhóm thường khác nhau. `GroupShuffleSplit` đảm bảo **tách nhóm**, không mặc định đảm bảo **cân bằng số mẫu hoặc nhãn**. Với các nhóm có độ dài chênh lệch hoặc nhãn lệch nghiêm trọng, cần phân tích phân phối từng tập, thử các split *được định nghĩa trước khi huấn luyện*, cân nhắc `StratifiedGroupKFold` khi thích hợp hoặc thiết kế một quy tắc chia nhóm theo nghiệp vụ. Không điều chỉnh split nhiều lần chỉ để tăng điểm validation/test.

### 4.2. Nhóm lồng nhau

Một bệnh nhân có nhiều lần khám, mỗi lần khám có nhiều ảnh và mỗi ảnh có nhiều crop. Nếu cần tổng quát lên **bệnh nhân mới**, dùng `patient_id` làm group ở mức cao nhất. Nếu chỉ cần tổng quát trên lần khám mới của bệnh nhân đã biết, chia theo lần khám có thể đủ, nhưng giao thức và kết luận phải nêu rõ rằng **bệnh nhân đã xuất hiện trong train**.

Một mô hình âm thanh có thể dự đoán tốt cho người nói cũ nhưng kém trên người nói mới hoặc microphone mới. Khi dữ liệu cho phép, nên bổ sung một tập đánh giá phụ theo **speaker mới**, **thiết bị mới** hoặc **địa điểm thu mới** để hiểu phạm vi tổng quát hóa.

## 5. Chia theo thời gian: mô phỏng dự báo tương lai

Trong dự báo chuỗi thời gian, bảo trì dự đoán, phân tích log và nhiều bài toán văn bản theo sự kiện, dữ liệu tương lai **không khả dụng** khi mô hình đang dự đoán ở thời điểm hiện tại. Chia ngẫu nhiên các dòng phá vỡ thứ tự nhân quả và có thể khiến một sự kiện gần trùng xuất hiện ở cả train lẫn test.

```text
Thời gian →
|--------- Train ---------|----- Validation -----|------ Test ------|
            quá khứ               tương lai gần        tương lai xa hơn
         fit + học mô hình         chọn cấu hình        báo cáo cuối
```

### 5.1. Cửa sổ đầu vào và khoảng mục tiêu

Xét tín hiệu theo giờ. Một mẫu dùng **24 giờ lịch sử** kết thúc tại mốc \(t\) để dự báo **6 giờ tiếp theo**:

\[
X_t=(z_{t-23},\ldots,z_t),\qquad
Y_t=(z_{t+1},\ldots,z_{t+6}).
\]

Nếu tập train bao gồm một mẫu có nhãn \(Y_t\) nằm ở giai đoạn validation/test, mô hình đã học từ tương lai. Do đó, cần chia theo **thời gian của cả đầu vào và nhãn**, không chỉ theo thời gian tạo bản ghi hay hàng đầu tiên của một cửa sổ.

Ví dụ dưới đây chia các **forecast origins** theo hai mốc đã định trước, đồng thời loại các mẫu train có khoảng nhãn vượt qua ranh giới. Các chỉ số chỉ để minh họa, không gắn với lịch thực tế.

```python
lookback, horizon = 24, 6
total_steps = 1000
train_cut, val_cut = 600, 800

train_origins, val_origins, test_origins = [], [], []
for t in range(lookback - 1, total_steps - horizon):
    label_end = t + horizon          # Nhãn dùng t+1 ... t+6
    if label_end < train_cut:
        train_origins.append(t)
    elif train_cut <= t and label_end < val_cut:
        val_origins.append(t)
    elif val_cut <= t:
        test_origins.append(t)

assert max(t + horizon for t in train_origins) < train_cut
assert min(val_origins) >= train_cut
assert max(t + horizon for t in val_origins) < val_cut
assert min(test_origins) >= val_cut
```

Các mốc dự báo tại **đầu validation/test** có thể dùng lịch sử ngay trước ranh giới làm **đầu vào** nếu hệ thống triển khai thật có sẵn lịch sử đó. Điều bị cấm là đưa **nhãn tương lai hoặc thống kê học từ tương lai** vào việc fit model. Tùy mục tiêu thí nghiệm, cần quy định rõ có cho phép cửa sổ input ở các tập chồng lên lịch sử cũ hay không.

### 5.2. Gap/embargo khi dữ liệu có độ trễ hoặc phụ thuộc dài

Một số bài toán cần thêm **khoảng cách thời gian** (*gap*, *embargo*) giữa các tập:

- Nhãn là “máy sẽ hỏng trong 7 ngày tới”: một quan sát ngày 28 có thể mang nhãn về sự cố đầu tháng sau.
- Nhãn phụ thuộc sự kiện xảy ra muộn hoặc được cập nhật hồi tố.
- Các cửa sổ chồng lấn mạnh tạo phép đánh giá quá dễ so với mục tiêu cần dự báo các sự kiện độc lập.
- Một đặc trưng là trung bình trượt dùng cả dữ liệu trước **và sau** mốc dự báo.

Không có một độ dài gap chuẩn cho mọi nhiệm vụ. Nó phải được suy ra từ **lookback, horizon, độ trễ nhãn và cách dữ liệu được tạo**. Gap không sửa được một feature được tính từ tương lai: phải bỏ hoặc tính lại feature đó theo đúng thời điểm có thể quan sát.

### 5.3. Rolling-origin / walk-forward validation

Khi mô hình sẽ được cập nhật qua thời gian, một validation duy nhất có thể chưa phản ánh đủ biến động theo mùa hoặc thay đổi phân phối. Có thể kiểm chứng trên nhiều mốc dự báo:

```text
Fold 1: [Train A---------][Val A----]
Fold 2: [Train A------B---------][Val B----]
Fold 3: [Train A------B------C---------][Val C----]
                                         [Test cuối độc lập]
```

Ở mỗi fold, fit lại thống kê tiền xử lý trên dữ liệu train của fold; không mang thông tin tương lai từ fold khác vào. Báo cáo metric theo từng giai đoạn và trung bình/độ phân tán. Test cuối vẫn được giữ ngoài quá trình chọn cấu hình. Nếu hệ thống chỉ học với **cửa sổ lịch sử cố định** thay vì toàn bộ dữ liệu đã có, dùng sliding training window và nêu rõ độ dài.

## 6. Cấu trúc bài toán đặc biệt: không gian, văn bản, ảnh, âm thanh và đồ thị

### 6.1. Ảnh: ảnh gốc, bệnh nhân và sản phẩm

Đối với ảnh từ camera công nghiệp, ảnh liên tiếp của cùng sản phẩm hoặc cùng video có thể gần trùng. Với ảnh y tế, crop của cùng ảnh và nhiều ảnh cùng bệnh nhân có thể mang thông tin nhận dạng gián tiếp. **Chia trước rồi mới tạo patch/augment** là một giải pháp tốt: biến thể của ảnh train chỉ được đưa vào train.

Nếu mục tiêu là dự đoán trên **nhà máy/camera/bệnh viện khác**, chỉ chia theo sản phẩm hoặc bệnh nhân có thể chưa đủ; cần một **external test** theo nguồn dữ liệu khác. Các tập này trả lời những câu hỏi khác nhau, nên báo cáo riêng.

### 6.2. Âm thanh: tách speaker và session

Trong nhận dạng cảm xúc hoặc phát hiện sự kiện âm thanh, nhiều clip có thể được cắt từ cùng một bản ghi; âm nền, micro và đặc trưng người nói bị chia sẻ. Tách theo `recording_id` tránh clip trùng, trong khi tách theo `speaker_id` đo khả năng với người mới. Nếu muốn đánh giá khả năng chịu tiếng ồn hoặc micro mới, cần thiết kế tập theo **điều kiện thu âm** chứ không chỉ theo người nói.

### 6.3. Văn bản: duplicate và quan hệ giữa tài liệu

Các câu được tạo từ cùng tài liệu, cùng cuộc hội thoại, đoạn trích dịch lại hoặc các bản copy nhẹ có thể làm điểm test tăng giả tạo nếu chia ngẫu nhiên. Cần phát hiện và xử lý **exact duplicate** và **near duplicate**, phân nhóm theo tài liệu/hội thoại/nguồn nếu phù hợp. Khi bài toán là dự đoán sự kiện tương lai, lưu ý cả **ngày xuất bản, ngày cập nhật và thông tin chỉ xuất hiện sau thời điểm dự đoán**.

### 6.4. Không gian: các vùng gần nhau thường phụ thuộc

Với ảnh vệ tinh, cảm biến địa lý hoặc bản đồ nhiệt độ, hai vị trí cách nhau vài mét có thể chứa tín hiệu tương tự. Spatial block split theo vùng, thậm chí có **buffer zone** giữa vùng train và test, đo tốt hơn năng lực chuyển sang khu vực mới. Tuy nhiên, chia theo vùng cũng có thể làm thay đổi mạnh tỷ lệ lớp; cần ghi rõ sự khác biệt phân phối.

### 6.5. Đồ thị: cần nêu transductive hay inductive

**Phân loại nút transductive:** mô hình có thể nhận cấu trúc của **toàn graph** và đặc trưng của nút test, nhưng nhãn nút validation/test phải được ẩn khỏi loss huấn luyện. Điều này hợp lệ khi mục tiêu là dự đoán nhãn còn thiếu trên một mạng đã biết. Kết quả **không tự suy rộng** sang graph chưa từng thấy.

**Phân loại nút/graph inductive:** đánh giá trên nút mới hoặc graph mới không xuất hiện trong huấn luyện theo một giao thức được định nghĩa rõ. Khi tách graph, cần tách **theo graph ID**, không chia node của một graph sang nhiều tập nếu mục tiêu là graph mới.

**Link prediction:** cần ngăn cạnh được dự đoán xuất hiện trong phần graph cung cấp cho message passing. Với graph vô hướng, phải xử lý nhất quán hai chiều biểu diễn của cùng cạnh; với negative sampling, không được gán nhầm cạnh dương thành âm. Những mạng có thông tin thời gian cần đảm bảo graph tại mốc \(t\) không chứa cạnh chỉ xuất hiện sau \(t\). Giao thức “được nhìn cấu trúc nào khi train” quan trọng không kém tỷ lệ chia cạnh.

## 7. Rò rỉ dữ liệu không chỉ xảy ra khi chia

**Data leakage** là khi quá trình huấn luyện hoặc lựa chọn mô hình sử dụng thông tin không thực sự có ở thời điểm dự đoán, hoặc thông tin từ tập cần đánh giá. Một số dạng thường gặp:

| Nguồn rò rỉ | Ví dụ | Quy tắc phòng tránh |
|---|---|---|
| **Trùng lặp/mẫu cùng nhóm** | Các crop của cùng ảnh, nhiều file cùng cuộc ghi, cửa sổ cùng sự kiện | Chia theo thực thể/nguồn trước khi sinh biến thể; kiểm tra giao nhau |
| **Tiền xử lý fit trên toàn bộ dữ liệu** | StandardScaler, PCA, imputation học trung bình cả test | Fit trên train; transform các tập còn lại bằng đúng tham số đã fit |
| **Oversampling trước split** | Bản sao của lớp hiếm xuất hiện trong train lẫn test | Chia trước; oversample chỉ trong train |
| **Tăng cường dữ liệu trước split** | Ảnh lật/crop của cùng ảnh gốc rơi vào cả hai tập | Chỉ augment train; validation/test dùng pipeline xác định |
| **Thông tin tương lai** | Rolling mean có dùng mốc tương lai, nhãn trong horizon chồng ranh giới | Tính feature theo thời điểm khả dụng; kiểm tra toàn khoảng nhãn |
| **Chọn ngưỡng trên test** | Đổi threshold để có F1 test cao | Chọn threshold trên validation và khóa trước test |
| **Feature suy từ nhãn** | Đưa vào mô hình cột được cập nhật sau khi sự cố xảy ra | Xác định thời điểm quan sát và nguồn gốc từng feature |
| **Tiền huấn luyện bằng test chưa nhãn** | SSL dùng ảnh test trước khi fine-tune | Với giao thức **inductive**, chỉ tiền huấn luyện trên train hoặc nguồn ngoài hợp lệ; nếu transductive thì công bố rõ |

### 7.1. Các phép biến đổi phải nằm bên trong fold

Ví dụ không đúng:

```python
# Sai cho đánh giá thông thường: học thống kê của cả validation/test.
from sklearn.preprocessing import StandardScaler
scaler = StandardScaler().fit(X_all)
X_all_scaled = scaler.transform(X_all)
# Rồi mới chia train/val/test -> đã dùng thống kê của test.
```

Ví dụ đúng:

```python
# train_idx, val_idx, test_idx đã được tạo từ quy tắc chia phù hợp.
scaler = StandardScaler().fit(X_all[train_idx])
X_train = scaler.transform(X_all[train_idx])
X_val = scaler.transform(X_all[val_idx])
X_test = scaler.transform(X_all[test_idx])
```

Quy tắc này áp dụng cho scaler, imputer, PCA, feature selection dùng nhãn, từ điển học từ corpus, và nhiều phép thống kê khác. Một số chuẩn hóa **riêng từng mẫu** có thể hợp lệ nếu ở triển khai cũng chỉ dùng thông tin của chính mẫu đầu vào tại thời điểm dự đoán; cần diễn đạt đúng hợp đồng vận hành.

Trong cross-validation, mỗi fold phải **fit lại các phép biến đổi** bằng phần train của fold. Nếu scaler đã fit trên toàn bộ dữ liệu trước khi chạy cross-validation, metric của tất cả fold có thể bị lạc quan.

### 7.2. Augmentation khác split

Augmentation giúp mô hình học bền vững hơn từ train nhưng không tạo thêm **đơn vị độc lập** cho test. Khi có 100 ảnh gốc và mỗi ảnh được tạo thêm 9 biến thể, ta có 1.000 mẫu hình thức, **không phải 1.000 ảnh độc lập**.

Chỉ áp dụng random crop, time masking, noise injection, mixup hoặc tăng cường đồ thị cho phần train theo mục tiêu. Validation/test thường dùng pipeline xác định để các lần đo có thể so sánh. Một đánh giá robustness có thể áp dụng perturbation cố định lên test theo **giao thức tách biệt và công bố trước**, không chọn mức nhiễu sau khi xem metric.

### 7.3. Tự giám sát, bán giám sát và dữ liệu ngoài

Tiền huấn luyện tự giám sát thường dùng nhiều dữ liệu không có nhãn. Nhưng nguồn dữ liệu đó vẫn phải được định nghĩa:

- **Inductive evaluation:** encoder không được tiền huấn luyện trên chính các mẫu test thuộc tập giữ kín nếu mục tiêu là tổng quát trên dữ liệu hoàn toàn chưa gặp.
- **Transductive evaluation:** một số bài toán cho phép nhìn dữ liệu không nhãn của tập cần dự đoán; phải **công bố rõ** giả định này và không so trực tiếp với quy trình inductive nếu không có chú thích.
- **External pretraining:** mô hình tiền huấn luyện công khai có thể đã gặp dữ liệu trùng hoặc gần trùng với benchmark. Cần kiểm tra nguy cơ contamination và ghi nguồn/checkpoint.
- **Bán giám sát:** pseudo-label hoặc consistency loss áp dụng trên phần dữ liệu không nhãn **được phép dùng ở train**; không biến nhãn test thành mục tiêu chọn mô hình.

Việc dùng cùng một bản benchmark test nhiều lần qua các vòng thiết kế khác nhau cũng có thể tạo **rò rỉ từ quy trình nghiên cứu**, dù không có một dòng test nào được trực tiếp đưa vào optimizer.

## 8. Xây pipeline train, validation và test cho mạng nơ-ron

Một pipeline có thể gồm **đọc manifest → giải mã dữ liệu → kiểm tra nhãn → chuẩn hóa → augmentation → batching → forward → loss/metric**. Vị trí các bước và quyền fit khác nhau giữa các tập.

```mermaid
flowchart LR
    M["Manifest cố định"] --> T["Train IDs"]
    M --> V["Validation IDs"]
    M --> E["Test IDs"]
    T --> P["Fit chuẩn hóa / vocabulary / imputer"]
    P --> AT["Transform + augmentation train"]
    V --> AV["Transform cố định bằng tham số train"]
    E --> AE["Transform cố định bằng tham số train"]
    AT --> DL["Train DataLoader: shuffle tùy bài toán"]
    AV --> DV["Validation DataLoader: không shuffle khi cần truy vết"]
    AE --> DE["Test DataLoader: giữ nguyên để đánh giá"]
    DL --> O["Huấn luyện / optimizer"]
    DV --> S["Chọn cấu hình"]
    S --> K["Khóa mô hình"]
    K --> DE
```

### 8.1. Dataset và DataLoader dùng split đã cố định

Ví dụ tập phân loại hình ảnh đã có dữ liệu trong bộ nhớ; ở bài toán thực, dữ liệu có thể đọc theo đường dẫn từ **manifest**:

```python
import torch
from torch.utils.data import Dataset, DataLoader, Subset

class ImageDataset(Dataset):
    def __init__(self, images, labels, augment=False):
        self.images = images
        self.labels = labels
        self.augment = augment

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, index):
        image = self.images[index].float()
        label = int(self.labels[index])
        if self.augment and torch.rand(()) < 0.5:
            image = image.flip(-1)  # Lật ngang: chỉ hợp lệ khi giữ nguyên nhãn
        return image, torch.tensor(label, dtype=torch.long)

# images: tensor shape (N, C, H, W), labels: nhãn chỉ số lớp.
# train_idx/val_idx/test_idx: các ID đã chia từ trước và không giao nhau.
train_ds = Subset(ImageDataset(images, labels, augment=True), train_idx)
val_ds = Subset(ImageDataset(images, labels, augment=False), val_idx)
test_ds = Subset(ImageDataset(images, labels, augment=False), test_idx)

train_loader = DataLoader(train_ds, batch_size=32, shuffle=True)
val_loader = DataLoader(val_ds, batch_size=64, shuffle=False)
test_loader = DataLoader(test_ds, batch_size=64, shuffle=False)
```

Ví dụ có **ba instance Dataset riêng** để không vô tình bật augmentation cho validation/test khi thay cấu hình của train. Kiểu dữ liệu thực có thể cần decode/normalize trước. **Lật ngang chỉ hợp lệ nếu không làm đổi nhãn**: với ảnh chữ số, một số bài toán y khoa hay dữ liệu có hướng, biến đổi này có thể phá ngữ nghĩa.

`shuffle=True` chỉ thay **thứ tự đọc của những mẫu đã được gán vào train**, không thay quyền sở hữu split. Với các mô hình trạng thái hoặc cửa sổ phụ thuộc thứ tự trong batch, có thể phải giữ thứ tự/sampler chuyên biệt. `drop_last=True` đôi khi cần trong training, nhưng không nên vô tình bỏ mất các mẫu validation/test khi tính metric.

### 8.2. Chọn metric và mục tiêu theo cấu trúc bài toán

| Bài toán | Loss thường gặp khi train | Metric nên báo cáo trên validation/test |
|---|---|---|
| Phân loại ảnh/văn bản/âm thanh | Cross-entropy | Accuracy và **macro-F1**, precision/recall lớp quan trọng, confusion matrix |
| Phát hiện lớp hiếm/bất thường có nhãn | BCE/CE hoặc loss theo thiết kế | PR-AUC, precision-recall, số cảnh báo sai ở ngưỡng cố định; ROC-AUC nếu phù hợp |
| Phân đoạn ảnh | Cross-entropy, Dice hoặc tổ hợp | IoU, Dice theo lớp/đối tượng |
| Dự báo chuỗi thời gian | MAE, MSE, Huber | MAE/RMSE theo horizon, theo thực thể và mốc thời gian |
| Nhận dạng tiếng nói | CTC hoặc sequence-to-sequence loss | WER/CER trên speaker/session độc lập |
| Truy hồi văn bản/ảnh | Contrastive loss | Recall@K, MRR, các metric truy hồi đã định nghĩa |
| Dự đoán nút/cạnh | CE, BCE hoặc mục tiêu liên kết | F1, ROC-AUC, MRR/Hits@K tùy thiết lập negative sampling |
| Điều khiển bằng RL | Mục tiêu giá trị/chính sách | Tổng thưởng episode, tỷ lệ thành công, chi phí và chỉ số an toàn trên môi trường đánh giá |

Loss tối ưu **không nhất thiết là metric nghiệp vụ**. Ví dụ loss phân loại giảm nhưng recall của lớp bệnh hiếm không tăng. Cần chọn metric từ yêu cầu ứng dụng **trước khi thử hàng loạt mô hình**, đồng thời giữ một cách tính metric thống nhất giữa các thí nghiệm.

### 8.3. Early stopping và checkpoint

```text
Mỗi epoch:
  1. Train trên train, chỉ tại đây mới cập nhật gradient/trọng số.
  2. Chạy evaluation không cập nhật gradient trên validation.
  3. Lưu checkpoint tốt nhất theo metric validation đã quy định.
  4. Dừng nếu metric không cải thiện sau số epoch kiên nhẫn.

Sau khi khóa cấu hình:
  5. Nạp checkpoint đã chọn, đánh giá một lần theo giao thức trên test.
```

Một số quy trình huấn luyện cuối có thể **retrain trên train+validation** sau khi chọn hyperparameter; khi đó cần cố định số epoch/quy tắc huấn luyện từ thông tin hợp lệ, rồi vẫn đánh giá trên **test chưa dùng**. Không gọi test ở mỗi epoch để “theo dõi tiến độ”: làm vậy dễ biến test thành validation.

## 9. Dữ liệu ít: cross-validation đúng cấu trúc

Khi không đủ mẫu độc lập cho một validation cố định ổn định, có thể dùng **k-fold cross-validation**. Nhưng loại fold phải phù hợp cấu trúc:

| Cấu trúc | Lựa chọn hợp lý | Tránh |
|---|---|---|
| Mẫu độc lập phân loại | StratifiedKFold khi số mẫu/lớp cho phép | Fold thiếu lớp hiếm mà không báo cáo |
| Nhiều bản ghi trên cùng thực thể | GroupKFold hoặc StratifiedGroupKFold nếu phù hợp | Chia các bản ghi cùng nhóm qua các fold |
| Dữ liệu thời gian | TimeSeriesSplit hoặc rolling-origin với gap khi cần | Shuffle quá khứ/tương lai thành các fold ngẫu nhiên |
| Cần thử nhiều mô hình rồi ước lượng cuối | Nested CV hoặc outer holdout độc lập | Báo điểm số lớn nhất trên fold dùng để chọn mô hình như test khách quan |

Với **nested CV**, vòng **trong** chọn hyperparameter; vòng **ngoài** ước lượng chất lượng của toàn quy trình chọn mô hình. Mỗi vòng phải fit lại scaler, tokenizer, feature selection, encoder hay các bước tiền xử lý học từ dữ liệu **chỉ bằng phần train hợp lệ của fold**. Không thể chỉ thay các index sau khi đã tiền huấn luyện trên toàn bộ dữ liệu rồi gọi đó là nested CV độc lập.

Cross-validation cũng không tự tạo thêm đơn vị độc lập; một bộ dữ liệu chỉ có vài bệnh nhân vẫn có mức bất định lớn. Cần thận trọng với độ lệch chuẩn metric và báo cáo số lượng thực thể trong từng fold.

## 10. Kiểm tra chất lượng split và tính tái lập

Một split hữu ích phải **có thể lưu lại, kiểm tra và áp dụng lại** cho mọi kiến trúc được đem so sánh. Trước training, nên tạo manifest bao gồm các trường đủ để tái dựng nguồn dữ liệu:

| Trường | Mục đích |
|---|---|
| `sample_id` | Định danh mẫu ổn định, không phụ thuộc thứ tự đọc |
| `group_id` | Liên kết bệnh nhân, speaker, thiết bị, tài liệu, graph hoặc phiên |
| `event_time` / `label_available_time` | Tách theo thời gian thực có thông tin |
| `label` / `label_version` | Truy vết phiên bản gán nhãn và thay đổi taxonomy |
| `split` | Một trong train/validation/test; bất biến trong cùng so sánh |
| `data_version` / checksum | Nhận biết dữ liệu gốc có đổi nội dung không |
| `source` / `domain` | Phân tích tổng quát theo máy, bệnh viện, nguồn, vùng hoặc điều kiện |

Sau khi chia, kiểm tra:

1. **Không trùng ID** và không thiếu mẫu theo quy định; mỗi mẫu được gán vào một split.
2. **Không giao nhau theo nhóm** nếu mục tiêu là đánh giá thực thể mới; kiểm tra cả near duplicate khi dữ liệu có nhiều biến thể.
3. **Đúng thứ tự thời gian**, không mẫu train nào dùng nhãn chưa khả dụng trước ranh giới; kiểm tra cả thời gian phát sinh feature.
4. **Phân phối nhãn**, số mẫu, số nhóm, độ dài chuỗi, nguồn dữ liệu, khoảng thời gian và đặc trưng nhạy với domain shift ở mỗi split.
5. **Quy trình fit chỉ học từ train**; augmentation ngẫu nhiên và sampling làm cân bằng chỉ dùng cho train, trừ khi giao thức đánh giá nêu yêu cầu khác.
6. **Cố định seed, phiên bản dữ liệu, mã chia và danh sách ID**; hai kiến trúc được so sánh phải dùng cùng split và cùng cách tính metric.

Ví dụ kiểm tra tự động trên chỉ số:

```python
train = set(train_idx)
val = set(val_idx)
test = set(test_idx)

assert train.isdisjoint(val)
assert train.isdisjoint(test)
assert val.isdisjoint(test)
assert len(train | val | test) == len(all_sample_ids)

# Nếu mục tiêu là thực thể mới:
assert set(group_ids[list(train)]).isdisjoint(set(group_ids[list(val)]))
assert set(group_ids[list(train)]).isdisjoint(set(group_ids[list(test)]))
assert set(group_ids[list(val)]).isdisjoint(set(group_ids[list(test)]))
```

Ở đây `train_idx/val_idx/test_idx` phải là **chỉ số nguyên 0..N-1** ứng với `all_sample_ids`, còn `group_ids` là mảng có cùng thứ tự. Nếu dùng ID chuỗi hoặc key từ cơ sở dữ liệu, hãy kiểm tra trên chính các ID ổn định đó, không dùng chỉ số dòng dễ thay đổi sau mỗi lần lọc dữ liệu. Các phép kiểm tra về thời gian và near duplicate cần bổ sung theo đúng cấu trúc bài toán.

### 10.1. Báo cáo thí nghiệm đủ để người khác đối chiếu

Một báo cáo so sánh CNN và Transformer cho dữ liệu ảnh, hoặc so sánh từ đầu với tự giám sát cho chuỗi thời gian, tối thiểu cần nêu:

- **Mục tiêu tổng quát hóa**: dự đoán trên mẫu mới, thực thể mới, thời gian mới, domain mới hay graph mới.
- **Quy tắc chia**: đơn vị độc lập, nhóm, mốc thời gian, gap, random seed, số mẫu/nhóm/từng lớp và chính sách xử lý trùng lặp.
- **Vòng chọn mô hình**: tập dùng để lựa chọn architecture, augmentation, learning rate, checkpoint, threshold và metric tối ưu.
- **Nguồn tiền huấn luyện**: train chưa gán nhãn, corpus bên ngoài hay transductive; ràng buộc contamination.
- **Kết quả**: metric theo lớp/horizon/domain, trung bình và độ phân tán nhiều seed khi phù hợp, khoảng tin cậy khi ước lượng được.
- **Chi phí**: số nhãn, số tham số, GPU/CPU, thời gian và ngân sách tính toán, nhất là khi so sánh supervised với self-supervised.

Nếu đánh giá dựa trên nhiều mẫu phụ thuộc trong cùng thực thể, độ bất định thường nên được xem xét theo **nhóm độc lập** thay vì coi mọi patch hay cửa sổ là một quan sát độc lập khi tính khoảng tin cậy.

## 11. Tình huống xuyên suốt: dự báo sự cố máy công nghiệp

Giả sử tập dữ liệu mô phỏng gồm **80 máy**, mỗi máy có chuỗi cảm biến ghi theo giờ từ tháng 1 đến hết tháng 12. Mỗi thời điểm có đặc trưng rung, nhiệt độ, dòng điện; nhãn là “có sự cố trong 24 giờ tiếp theo hay không”. Đây là **giả định phục vụ bài học**, không phải số liệu thu thập thực.

Hai câu hỏi khác nhau dẫn tới hai thí nghiệm khác nhau:

| Thí nghiệm | Câu hỏi | Train / validation / test đề xuất |
|---|---|---|
| **A: Cùng tập máy, dự báo tương lai** | Mô hình dùng quá khứ của 80 máy để dự đoán các tháng chưa gặp? | Train: tháng 1–8; validation: tháng 9–10; test: tháng 11–12; kiểm tra horizon và độ trễ nhãn ở ranh giới |
| **B: Máy mới** | Mô hình có dự báo được cho những máy hoàn toàn chưa xuất hiện trong train? | Chia 80 máy thành các nhóm rời nhau; nếu đồng thời yêu cầu dự báo tương lai, thêm ranh giới thời gian ở mỗi tập và tránh fit từ thông tin tương lai |

Với thí nghiệm A, các cửa sổ đầu tháng 9 có thể dùng lịch sử cuối tháng 8 nếu hệ thống thật cũng có lịch sử đó, nhưng **mọi nhãn dùng cho train phải đã khả dụng trước khi kết thúc train**. Một mẫu ngày 31/8 mang nhãn về sự cố ngày 1/9 không tự động là nhãn train hợp lệ. Với thí nghiệm B, không thể đưa cửa sổ tháng 1–8 của máy test vào train nếu mục tiêu là máy mới, kể cả khi máy đó ở giai đoạn quá khứ.

Một pipeline đáng tin cho thí nghiệm A:

1. Ghi rõ các mốc thời gian quan sát và thời điểm nhãn hoàn tất, giữ khoảng ngăn cách nếu cần cho horizon 24 giờ.
2. Tạo cửa sổ quá khứ và nhãn tương lai chỉ từ dữ liệu hợp lệ tại từng forecast origin.
3. Fit chuẩn hóa, imputation và các phép học biểu diễn chỉ trên dữ liệu train được phép; dùng tham số đó biến đổi validation/test.
4. Huấn luyện baseline dự báo, CNN 1D hoặc Transformer trên cùng dữ liệu; chọn checkpoint và threshold theo validation.
5. Đánh giá một lần trên test, báo PR-AUC, recall sự cố ở một mức cảnh báo sai đã chọn từ validation, sai số theo từng máy và từng tháng.

Nếu muốn so sánh thêm **mô hình tiền huấn luyện tự giám sát**, dữ liệu không gán nhãn cho tiền huấn luyện cũng phải tuân thủ phạm vi tập train hoặc nguồn ngoài đã được định nghĩa trước. Không được cho Transformer tiền huấn luyện trên toàn bộ tháng 11–12 rồi so với CNN chỉ dùng tháng 1–8 mà kết luận Transformer có ưu thế từ kiến trúc.

## 12. Tự kiểm tra

**Câu 1.** Bạn có 60.000 ảnh nhưng chỉ từ 50 bệnh nhân, mỗi bệnh nhân có nhiều ảnh và mỗi ảnh nhiều patch. Mô hình sẽ dùng cho bệnh nhân chưa từng gặp. Nên chia theo patch, ảnh hay bệnh nhân? Vì sao?

**Câu 2.** Nhóm nghiên cứu chạy `StandardScaler.fit(X_all)` trước khi chia tập và chỉ sau đó dùng train để tối ưu trọng số. Kết quả test còn là đánh giá độc lập đầy đủ không?

**Câu 3.** Bạn có dữ liệu rung theo giờ, nhãn “sự cố trong 48 giờ tới”. Tại sao chia tập theo thời gian của cửa sổ đầu vào thôi có thể vẫn rò rỉ?

**Câu 4.** Trong dự đoán cạnh của đồ thị vô hướng, vì sao cần xét cả hai chiều biểu diễn một cạnh khi tách train/test? Nếu cạnh test vẫn có mặt trong input graph cho message passing thì nguy cơ là gì?

**Câu 5.** Hai mô hình dùng cùng test, nhưng mô hình A chỉ tiền huấn luyện trên train còn mô hình B tiền huấn luyện không nhãn trên toàn benchmark bao gồm test. Có thể so điểm test và quy kết khác biệt chỉ do kiến trúc không?

**Câu 6.** Sau khi xem kết quả test, bạn đổi threshold từ 0,5 thành 0,3 vì F1 test cao hơn. Test hiện còn đóng vai trò gì trong quy trình? Muốn có đánh giá cuối độc lập cần làm gì?

### Đáp án tự đối chiếu

1. **Chia theo bệnh nhân** trước khi tạo patch/augmentation vì mục tiêu là tổng quát trên người mới. Tách patch riêng lẻ dễ làm rò rỉ tín hiệu chung của ảnh và bệnh nhân.
2. **Không hoàn toàn độc lập** theo giao thức inductive thông thường: scaler đã sử dụng thống kê validation/test. Cần chia trước, fit scaler trên train rồi transform các tập khác. Mức ảnh hưởng có thể khác nhau theo dữ liệu nhưng quy trình vẫn thiếu chặt chẽ.
3. Nhãn của một cửa sổ cuối train có thể kéo dài **48 giờ qua ranh giới validation**, tức mô hình dùng hậu quả tương lai làm đích train. Phải kiểm tra thời gian kết thúc nhãn, thời điểm nhãn khả dụng và gap nếu cần.
4. Một cạnh vô hướng có thể lưu dưới hai cặp `(u,v)` và `(v,u)`; nếu một chiều còn ở train thì cạnh test đã bị lộ. Nếu cạnh đích còn trong input graph, mô hình có thể “nhìn thấy đáp án” trong cấu trúc trước khi dự đoán.
5. **Không** nếu muốn so sánh cùng điều kiện inductive; hai mô hình được quyền nhìn dữ liệu khác nhau. Phải thống nhất nguồn pretraining hoặc báo riêng giao thức transductive/inductive và giới hạn kết luận.
6. Test đã tham gia **chọn ngưỡng**, tức trở thành nguồn tín hiệu validation. Chọn ngưỡng từ validation và cần **một test mới độc lập** để đánh giá cuối một cách không thiên lệch bởi lần thử này.

## Ghi nhớ

- **Train để học; validation để chọn; test để đánh giá sau khi lựa chọn đã khóa.**
- **Đơn vị chia phụ thuộc mục tiêu tổng quát hóa**: mẫu, thực thể, thời gian, khu vực hay cấu trúc đồ thị.
- **Stratification giữ tỷ lệ nhãn nhưng không giải quyết quan hệ phụ thuộc nhóm hoặc thời gian.**
- **Mọi bước học thống kê và augmentation phải tuân thủ ranh giới split**, kể cả khi không dùng nhãn.
- **Cần lưu manifest, seed, nguồn dữ liệu và các phép kiểm tra rò rỉ** để các kiến trúc được đánh giá công bằng.

Trong các thí nghiệm học sâu, một chiến lược chia dữ liệu có thể quyết định ý nghĩa của kết quả nhiều hơn thay đổi kiến trúc. Hãy mô tả trước **mô hình cần tổng quát sang điều gì**, rồi mới thiết kế train/validation/test và lựa chọn phương pháp tối ưu.
