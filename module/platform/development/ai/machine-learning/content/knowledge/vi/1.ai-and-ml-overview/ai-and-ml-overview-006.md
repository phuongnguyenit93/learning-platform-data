# Chu trình xây dựng hệ thống học máy từ yêu cầu đến vận hành

## 1. Vì sao cần nhìn toàn bộ chu trình?

Một mô hình có điểm đánh giá cao trong notebook chưa chắc giải quyết được vấn đề thực tế. Hệ thống học máy chỉ hữu ích khi **dự đoán đúng điều cần ra quyết định**, sử dụng dữ liệu có sẵn tại thời điểm ra quyết định, chạy ổn định trong môi trường sử dụng và được theo dõi sau khi triển khai.

Trong mô-đun **AI_MACHINE_LEARNING** thuộc chương **Tổng quan AI và ML**, mục tiêu là chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; đồng thời phân tích sai số và khả năng khái quát hóa. Bài này nối các hoạt động đó thành một quy trình có thể kiểm chứng từ đầu đến cuối.

Sau khi học, bạn có thể:

- Chuyển yêu cầu kinh doanh thành mục tiêu dự đoán, đầu vào, đầu ra và tiêu chí thành công rõ ràng.
- Phân biệt khi nào nên dùng quy tắc/tìm kiếm, khi nào cần học máy.
- Thiết kế bảng dữ liệu, nhãn, đặc trưng và cách chia tập tránh rò rỉ thông tin.
- So sánh mô hình với phương án cơ sở, phân tích sai số, chọn cách dùng dự đoán phù hợp giới hạn nghiệp vụ.
- Mô tả đường đi từ huấn luyện đến triển khai, giám sát, xử lý sự cố và cập nhật mô hình.

## 2. Tình huống xuyên suốt: ưu tiên khách hàng có nguy cơ rời bỏ

Giả sử một dịch vụ thuê bao có đội chăm sóc khách hàng chỉ đủ khả năng liên hệ **tối đa 200 khách hàng mỗi tuần**. Vào 08:00 sáng thứ Hai, đội ngũ muốn có danh sách khách hàng còn hoạt động nhưng có nguy cơ hủy thuê bao trong **30 ngày tiếp theo**.

Một số dữ liệu đã có là lịch sử sử dụng sản phẩm, yêu cầu hỗ trợ, thanh toán và loại gói thuê bao. Mục đích của mô hình là **xếp hạng rủi ro để hỗ trợ quyết định ưu tiên**. Mô hình dự đoán khả năng hủy, chứ tự nó chưa chứng minh rằng việc gọi điện sẽ ngăn được khách hủy. Muốn biết tác động thật của can thiệp cần đo lường riêng, chẳng hạn bằng thử nghiệm đối chứng.

### 2.1. Bắt đầu bằng lựa chọn giải pháp

Không phải yêu cầu có chữ “AI” đều cần huấn luyện mô hình:

| Bài toán | Giải pháp nên cân nhắc | Lý do |
| --- | --- | --- |
| Tra cứu trạng thái thuê bao theo mã | Truy vấn dữ liệu/tìm kiếm | Cần lấy sự thật đã lưu, không cần dự đoán. |
| Chặn thuê bao đã được xác nhận gian lận theo quy định cụ thể | Quy tắc và suy luận theo điều kiện | Quy tắc rõ, cần giải thích và kiểm toán. |
| Ước lượng thuê bao nào có nguy cơ hủy sắp tới | Học máy có giám sát | Kết quả tương lai chưa biết; cần học quan hệ từ ví dụ lịch sử. |
| Chọn 200 người trong số các dự đoán | Sắp xếp/ra quyết định theo ràng buộc | Phải kết hợp điểm rủi ro với nguồn lực và chính sách liên hệ. |

Nếu vài quy tắc đơn giản đã đạt mục tiêu với chi phí và rủi ro thấp, chúng có thể là giải pháp cuối cùng. Khi sử dụng ML, quy tắc hiện có vẫn là **baseline** cần vượt qua.

### 2.2. Hợp đồng bài toán dự đoán

Một bản mô tả có thể kiểm thử gồm các yếu tố:

| Thành phần | Định nghĩa trong ví dụ |
| --- | --- |
| Đối tượng | Một thuê bao đủ điều kiện, còn hoạt động tại thời điểm xét. |
| Đơn vị dự đoán | Một cặp (**customer_id**, **snapshot_at**) cho một lần xét vào thứ Hai. |
| Thời điểm ra quyết định | **t₀** = 08:00 sáng thứ Hai, theo một múi giờ thống nhất. |
| Nhãn **churn_30d** | Bằng 1 nếu thuê bao hủy trong khoảng **(t₀, t₀ + 30 ngày]**, ngược lại bằng 0 nếu quan sát đủ 30 ngày. |
| Đầu vào | Chỉ những thông tin thực sự đã biết, đã được ghi nhận trước hoặc tại t₀. |
| Đầu ra mô hình | Điểm rủi ro hoặc xác suất ước lượng hủy trong 30 ngày. |
| Hành động | Chọn tối đa 200 thuê bao có điểm phù hợp nhất mỗi tuần, sau khi áp dụng chính sách liên hệ. |
| Thước đo kỹ thuật chính | **Precision@200 theo từng đợt tuần**; bổ sung Average Precision (AP), recall, hiệu chỉnh xác suất và phân tích theo nhóm. |
| Thước đo nghiệp vụ | Chi phí tiếp cận, số cuộc liên hệ hợp lệ, hiệu quả giữ chân tăng thêm trong thí nghiệm đối chứng. |

Hai câu hỏi cần được chốt với người phụ trách nghiệp vụ: **“Dự đoán tại thời điểm nào?”** và **“Dự đoán để quyết định gì?”**. Thay đổi một trong hai có thể làm thay đổi toàn bộ bộ dữ liệu và cách đánh giá.

## 3. Sơ đồ chu trình và sản phẩm của từng bước

~~~mermaid
flowchart TD
    A["Nhu cầu thực tế và quyết định"] --> B["Phát biểu bài toán, tiêu chí thành công"]
    B --> C["Thu thập và kiểm tra dữ liệu"]
    C --> D["Định nghĩa nhãn, đặc trưng, chia tập"]
    D --> E["Baseline và huấn luyện mô hình"]
    E --> F["Đánh giá, phân tích sai số"]
    F --> G{"Đáp ứng yêu cầu?"}
    G -- "Chưa" --> B
    G -- "Có" --> H["Đóng gói và triển khai"]
    H --> I["Giám sát, phản hồi và vận hành"]
    I --> J{"Dữ liệu, mục tiêu hoặc hiệu quả thay đổi?"}
    J -- "Có" --> C
    J -- "Không" --> I
~~~

| Giai đoạn | Câu hỏi cần trả lời | Sản phẩm có thể kiểm tra |
| --- | --- | --- |
| Xác định mục tiêu | Quyết định nào được cải thiện? Thành công có nghĩa gì? | Đặc tả bài toán, KPI, giả định, giới hạn. |
| Dữ liệu | Dữ liệu nào tồn tại tại t₀? Chất lượng ra sao? | Từ điển dữ liệu, bản chụp có phiên bản, báo cáo chất lượng. |
| Tạo nhãn và đặc trưng | Kết quả tương lai được đo thế nào? Có rò rỉ không? | Quy tắc nhãn, đặc trưng và kiểm tra thời gian. |
| Thí nghiệm | Phương án đơn giản đạt mức nào? Mô hình nào tốt hơn? | Baseline, pipeline, cấu hình, kết quả validation. |
| Kiểm định | Có khái quát hóa sang giai đoạn mới không? | Kết quả test giữ độc lập, phân tích sai số và rủi ro. |
| Triển khai | Dự đoán được tạo và sử dụng thế nào? | Quy trình suy luận, phiên bản mô hình, phương án quay lui. |
| Vận hành | Khi nào chất lượng suy giảm? Ai chịu trách nhiệm xử lý? | Dashboard, ngưỡng cảnh báo, quy trình xử lý, kế hoạch cập nhật. |

Thực tế, các bước **lặp lại có kiểm soát**: phân tích sai số có thể cho thấy nhãn sai hoặc một biến thiếu, khi đó quay lại điều chỉnh đặc tả dữ liệu. Mỗi lần điều chỉnh cần ghi nhận để tránh vô tình chọn mô hình dựa trên tập test.

## 4. Dữ liệu, nhãn và nguy cơ rò rỉ thông tin

### 4.1. Tạo một hàng dữ liệu đúng nghĩa

Với mỗi thời điểm t₀, chụp trạng thái thuê bao và chỉ tổng hợp dữ liệu lịch sử trước t₀. Ví dụ:

| Trường | Ý nghĩa | Có dùng làm đầu vào mô hình? |
| --- | --- | --- |
| **customer_id** | Khóa để nối dữ liệu và xuất kết quả | Không; dùng cho định danh, kiểm tra trùng và truy vết. |
| **snapshot_at** | Thời điểm ra dự đoán t₀ | Dùng để chia tập/lập lịch; không tự động coi như đặc trưng. |
| **sessions_28d** | Số phiên sử dụng trong 28 ngày trước t₀ | Có. |
| **support_tickets_30d** | Số yêu cầu hỗ trợ trong 30 ngày trước t₀ | Có. |
| **late_payments_90d** | Số lần thanh toán muộn trong 90 ngày trước t₀ | Có. |
| **plan_type** | Loại gói đang hiệu lực tại t₀ | Có, nếu chính sách cho phép. |
| **region** | Khu vực được ghi nhận hợp lệ tại t₀ | Có điều kiện; kiểm tra tính phù hợp, chất lượng và khác biệt giữa các nhóm. |
| **churn_30d** | Có hủy trong 30 ngày sau t₀ hay không | **Không**; đây là nhãn cần dự đoán. |

Đặc trưng phải được tính theo **thời điểm biết được dữ liệu**, không chỉ theo thời gian sự kiện. Ví dụ, sự kiện xảy ra hôm Chủ nhật nhưng đến thứ Ba mới nhập hệ thống thì không thể dùng trong dự đoán sáng thứ Hai. Đây là nguyên tắc **point-in-time correctness**.

Một số lỗi rò rỉ phổ biến:

- Dùng ngày hủy, lý do hủy hoặc trạng thái tài khoản **sau t₀** làm đặc trưng.
- Tính mức sử dụng bằng cả 30 ngày *sau* t₀ rồi dùng để dự đoán hủy trong chính 30 ngày ấy.
- Chuẩn hóa, điền giá trị thiếu, chọn đặc trưng hoặc xử lý mất cân bằng trên **toàn bộ dữ liệu** trước khi chia tập.
- Chia ngẫu nhiên các bản chụp tuần của cùng thuê bao trong những cửa sổ nhãn chồng lấn, khiến train và test chia sẻ tương lai rất gần nhau.
- Dùng số liệu đã được chỉnh sửa về sau mà không khôi phục được giá trị đã biết tại t₀.

### 4.2. Chỉ gán nhãn khi đã đủ thời gian quan sát

Với bản chụp ngày 31/10, không thể kết luận nhãn 0 ngay ngày 01/11: khách hàng còn gần 30 ngày để hủy. Quy trình cần chờ đủ cửa sổ quan sát **và** độ trễ đồng bộ sự kiện. Các trường hợp không đủ dữ liệu theo dõi cần được loại hoặc xử lý bằng thiết kế thích hợp, tuyệt đối không mặc định là âm tính.

Trước khi huấn luyện, cần kiểm tra ít nhất: tỷ lệ giá trị thiếu, trùng (**customer_id**, **snapshot_at**), phân phối nhãn, bản ghi lệch thời gian, ngoại lệ số học (số phiên âm), giá trị danh mục lạ, tỷ lệ khách được chăm sóc trong lịch sử và sự khác biệt giữa các kỳ thu thập.

## 5. Chia tập đúng để đo khả năng khái quát hóa

### 5.1. Train, validation và test có vai trò khác nhau

- **Train**: học tham số mô hình, phép điền thiếu, bộ mã hóa và phép chuẩn hóa.
- **Validation**: chọn họ mô hình, siêu tham số, đặc trưng và quy tắc chọn khách hàng.
- **Test**: mô phỏng một giai đoạn chưa được dùng để ra quyết định mô hình; chỉ xem kết quả cuối cùng sau khi chốt phương án.

Vì hệ thống dự đoán tương lai, cần **ưu tiên chia theo thời gian**. Chẳng hạn:

| Tập | Các bản chụp t₀ |
| --- | --- |
| Train | Trước 01/07/2026 |
| Validation | Từ 01/08/2026 đến trước 01/09/2026 |
| Test | Từ 01/10/2026 đến trước 01/11/2026 |

Khoảng cách giữa các giai đoạn giúp hạn chế cửa sổ nhãn 30 ngày chồng nhau. Chỉ sử dụng các bản ghi đã **chín nhãn** khi chạy thí nghiệm. Nếu dữ liệu đến trễ hoặc cửa sổ dài hơn, khoảng cách phải tăng tương ứng. Cần đóng băng bộ test và tránh chỉnh sửa mô hình dựa vào kết quả test.

Chia thời gian vẫn có thể để cùng một khách hàng xuất hiện ở các kỳ khác nhau; điều này phù hợp nếu mục tiêu vận hành là dự báo lại cho tập khách hàng hiện hữu. Nếu mục tiêu là khái quát hóa sang **khách hàng hoàn toàn mới**, phải thiết kế thêm đánh giá tách theo khách hàng/nhóm. Không chọn một cách chia tập máy móc; hãy mô phỏng đúng điều kiện vận hành tương lai.

### 5.2. Baseline trước mô hình phức tạp

So sánh ít nhất ba mốc:

1. **Mốc ngẫu nhiên hoặc tần suất lớp dương**: nếu khoảng 8% thuê bao hủy, chọn ngẫu nhiên sẽ có precision kỳ vọng khoảng 8%.
2. **Quy tắc nghiệp vụ**: ví dụ ưu tiên người có nhiều yêu cầu hỗ trợ và giảm sử dụng gần đây.
3. **Mô hình ML đơn giản**: hồi quy logistic là điểm xuất phát dễ triển khai và phân tích; đối chiếu thêm cây quyết định, random forest hoặc mô hình cổ điển phù hợp dữ liệu.

Các mốc phải dùng **cùng thời gian, cùng đối tượng đủ điều kiện, cùng dung lượng tiếp cận và cùng cách tính metric**. Mô hình phức tạp chỉ đáng dùng khi lợi ích được chứng minh đủ để bù chi phí vận hành, độ trễ và khó khăn giải thích.

## 6. Đánh giá theo quyết định thực tế

### 6.1. Vì sao accuracy thường gây hiểu nhầm?

Giả sử trong một đợt có 1.000 thuê bao, 100 người thực sự sẽ hủy. Mô hình gắn cờ 120 người, trong đó 60 người sẽ hủy:

| | Thực tế hủy | Thực tế không hủy |
| --- | ---: | ---: |
| Được chọn liên hệ | TP = 60 | FP = 60 |
| Không được chọn | FN = 40 | TN = 840 |

Khi đó:

- **Precision = TP / (TP + FP) = 60/120 = 50%**: trong những người được chọn, bao nhiêu người thực sự thuộc nhóm cần dự đoán.
- **Recall = TP / (TP + FN) = 60/100 = 60%**: tìm được bao nhiêu người trong tổng số sẽ hủy.
- **Accuracy = (TP + TN) / 1.000 = 90%**.

Một hệ thống luôn nói “không ai hủy” cũng đạt **90% accuracy**, nhưng tìm được **0** khách hàng có nguy cơ. Do đó cần xem precision, recall và chi phí theo quyết định thay vì chỉ nhìn accuracy.

### 6.2. Chọn metric theo giới hạn nguồn lực

Với giới hạn **200 người mỗi tuần**, metric gần hành động là **Precision@200**: trong tối đa 200 thuê bao được xếp cao nhất ở *mỗi đợt thứ Hai*, có bao nhiêu người thực sự hủy theo nhãn? Có thể ghi thêm **Recall@200** để biết bao nhiêu trường hợp hủy đã được bao phủ.

**Average Precision (AP)** tóm tắt thứ hạng trên nhiều mức recall. Với lớp dương hiếm, nó thường hữu ích hơn ROC-AUC khi quan tâm chất lượng danh sách ưu tiên. So AP với tỷ lệ lớp dương của cùng tập đánh giá; đừng diễn giải AP là phần trăm dự đoán đúng.

Nếu điểm mô hình được dùng như **xác suất** để tính lợi ích kỳ vọng, hãy đánh giá **calibration**: nhóm được gán khoảng 0,7 có thực sự xảy ra sự kiện khoảng 70% hay không? Một điểm xếp hạng tốt chưa chắc là xác suất đáng tin; khi cần có thể hiệu chỉnh trên dữ liệu riêng, không dùng test để hiệu chỉnh.

Ngoài điểm tổng, đánh giá theo các nhóm hữu ích: khách mới/cũ, gói, khu vực, quy mô hoạt động, tỷ lệ thiếu dữ liệu và từng tuần. Kiểm tra xem chất lượng thấp có tập trung ở nhóm mà hệ thống phải phục vụ hay không, cũng như chi phí và tính công bằng của chính sách liên hệ.

## 7. Ví dụ huấn luyện và kiểm định bằng scikit-learn

Giả sử đã xây dựng bảng **snapshots.csv**, mỗi hàng là một thuê bao ở một lần chụp vào thứ Hai, với các trường đã định nghĩa ở mục 4. Dữ liệu này **chưa được cung cấp sẵn**: đoạn mã dưới đây là khung minh họa để chạy sau khi bạn có bảng đúng lược đồ và đủ nhãn.

Để tránh rò rỉ, các phép điền thiếu, chuẩn hóa và mã hóa danh mục nằm **bên trong Pipeline**. Ví dụ so sánh hồi quy logistic với random forest trên validation theo Precision@200, rồi dùng test đúng một lần để báo kết quả phương án đã chọn.

~~~python
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

data = pd.read_csv("snapshots.csv", parse_dates=["snapshot_at"])

numeric = ["sessions_28d", "support_tickets_30d", "late_payments_90d"]
categorical = ["plan_type", "region"]
features = numeric + categorical
target = "churn_30d"

# Giả định nhãn đã chín, dữ liệu đúng thời điểm, các tuần có snapshot_at chung.
train = data[data["snapshot_at"] < "2026-07-01"].copy()
valid = data[
    (data["snapshot_at"] >= "2026-08-01")
    & (data["snapshot_at"] < "2026-09-01")
].copy()
test = data[
    (data["snapshot_at"] >= "2026-10-01")
    & (data["snapshot_at"] < "2026-11-01")
].copy()

for name, part in [("train", train), ("valid", valid), ("test", test)]:
    assert not part.empty, f"{name}: khong co du lieu"
    assert part[target].isin([0, 1]).all(), f"{name}: nhan khong hop le"
    assert part[target].nunique() == 2, f"{name}: can hai lop de danh gia"

def make_preprocessor():
    return ColumnTransformer([
        ("num", Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]), numeric),
        ("cat", Pipeline([
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ]), categorical),
    ])

def precision_at_capacity(rows, scores, capacity=200):
    # Chọn tối đa 200 người trong từng đợt dự đoán, không gộp cả tháng.
    ranked = rows[["snapshot_at", target]].copy()
    ranked["score"] = scores
    selected = [
        group.nlargest(min(capacity, len(group)), "score")
        for _, group in ranked.groupby("snapshot_at")
    ]
    chosen = pd.concat(selected, ignore_index=True)
    return chosen[target].mean()

candidates = {
    "logistic": LogisticRegression(max_iter=1000),
    "random_forest": RandomForestClassifier(
        n_estimators=200, min_samples_leaf=10,
        random_state=42, n_jobs=-1
    ),
}

results = []
for name, estimator in candidates.items():
    pipeline = Pipeline([
        ("preprocess", make_preprocessor()),
        ("estimator", estimator),
    ])
    pipeline.fit(train[features], train[target])
    valid_scores = pipeline.predict_proba(valid[features])[:, 1]
    p_at_200 = precision_at_capacity(valid, valid_scores)
    ap = average_precision_score(valid[target], valid_scores)
    results.append((p_at_200, ap, name, pipeline))
    print(name, "validation Precision@200:", round(p_at_200, 3),
          "AP:", round(ap, 3))

# Chọn theo metric ưu tiên; AP dùng để phân định khi Precision@200 bằng nhau.
best_precision, best_ap, best_name, best_model = max(
    results, key=lambda row: (row[0], row[1])
)
test_scores = best_model.predict_proba(test[features])[:, 1]
print("Chosen:", best_name)
print("Test Precision@200:",
      round(precision_at_capacity(test, test_scores), 3))
print("Test AP:", round(average_precision_score(test[target], test_scores), 3))
~~~

**Cách đọc kết quả:**

- Nếu Precision@200 trên validation gần bằng tỷ lệ hủy chung, danh sách ưu tiên chưa chứng minh được nhiều giá trị so với chọn ngẫu nhiên.
- Nếu validation tốt nhưng test giảm mạnh, hãy kiểm tra sự thay đổi hành vi khách hàng, sai khác quy trình thu thập, mẫu quá nhỏ và khả năng đã điều chỉnh quá mức theo validation.
- Nếu hai mô hình gần nhau, ưu tiên phương án dễ giải thích, dễ duy trì, ít tài nguyên hơn, miễn đạt tiêu chí nghiệp vụ.
- Mã trên chỉ minh họa **đánh giá kỹ thuật**. Khi dùng thật, cần bổ sung kiểm tra dữ liệu theo thời điểm, tập kiểm thử độc lập, kiểm soát phiên bản, chính sách loại trừ khách không nên liên hệ và đối chiếu với baseline nghiệp vụ.

Không nên lấy mô hình điểm cao nhất từ quá nhiều lần thử rồi liên tục xem test. Nếu cần chọn siêu tham số, dùng các cửa sổ validation theo thời gian hoặc kiểm định cuốn chiếu (*rolling/forward validation*); chỉ chốt một kết quả cuối trên test.

## 8. Từ mô hình thử nghiệm thành hệ thống vận hành

Một kiến trúc đơn giản cho tình huống này là **suy luận theo lô hằng tuần**:

~~~mermaid
flowchart LR
    A["Dữ liệu sự kiện và thuê bao"] --> B["Tạo snapshot tại t₀"]
    B --> C["Kiểm tra schema và chất lượng"]
    C --> D["Pipeline tiền xử lý + mô hình phiên bản V"]
    D --> E["Điểm rủi ro theo customer_id"]
    E --> F["Lọc điều kiện + chọn tối đa 200"]
    F --> G["Hệ thống chăm sóc khách hàng"]
    D --> H["Log dự đoán, phiên bản và thời điểm"]
    G --> I["Log quyết định và kết quả liên hệ"]
    H --> J["Giám sát"]
    I --> J
~~~

Ở thời điểm dự đoán, **không có nhãn churn_30d** của 30 ngày tiếp theo. Hệ thống suy luận chỉ nhận các đặc trưng đã sẵn có, dùng **đúng đối tượng tiền xử lý** đã được huấn luyện; không fit lại bộ mã hóa hay chuẩn hóa trên dữ liệu mới.

Một lịch chạy thực tế cần có:

1. **Kiểm tra đầu vào**: bản chụp có đúng mốc t₀, đủ thuê bao, khóa không trùng, trường dữ liệu đúng kiểu, tỷ lệ thiếu trong giới hạn?
2. **Tính điểm**: chạy mô hình và ghi mã phiên bản của dữ liệu, mã, pipeline, mô hình, thời gian tạo điểm.
3. **Ra quyết định**: loại khách không đủ điều kiện hoặc đã liên hệ gần đây, chọn tối đa 200 người; lưu cả điểm, lý do bị loại và danh sách cuối.
4. **Phát hành có kiểm soát**: gửi danh sách đến công cụ nghiệp vụ, bảo đảm chạy lại cùng batch không tạo liên hệ trùng (*idempotency*).
5. **Xử lý sự cố**: nếu schema đổi, dữ liệu quá ít hoặc mô hình lỗi thì dừng xuất danh sách tự động, cảnh báo người phụ trách và chuyển sang quy tắc dự phòng đã phê duyệt.

Cần thử mô hình bằng dữ liệu giả lập đầu vào vận hành trước khi phát hành. Có thể chạy **shadow mode** (tạo dự đoán nhưng chưa tác động quyết định), sau đó áp dụng cho một phạm vi nhỏ và mở rộng khi kết quả đạt chuẩn. Với yêu cầu dự đoán tức thời, thiết kế API, giới hạn độ trễ, tính sẵn sàng và chính sách truy cập sẽ khác với bài toán theo lô này.

Các gói triển khai tối thiểu gồm: pipeline đã fit, danh sách đặc trưng và schema, phiên bản thư viện, mã nguồn, cấu hình, báo cáo đánh giá, người phê duyệt, hướng dẫn rollback và chính sách bảo vệ dữ liệu. Không lưu thông tin cá nhân nhạy cảm vào log một cách không cần thiết.

## 9. Giám sát: mô hình tốt hôm nay có thể giảm chất lượng ngày mai

Phân biệt **giám sát ngay** với **giám sát khi nhãn đã xuất hiện**:

| Nhóm giám sát | Có thể quan sát khi nào? | Ví dụ tín hiệu |
| --- | --- | --- |
| Hạ tầng và công việc theo lịch | Ngay khi chạy | Job thất bại, quá thời gian, không xuất được danh sách. |
| Chất lượng dữ liệu | Ngay tại t₀ | Thiếu trường, trùng bản ghi, giá trị mới của plan_type, tỷ lệ thiếu tăng. |
| Phân phối đầu vào và điểm | Ngay tại t₀ | Số phiên sử dụng, tần suất gói, phân phối điểm lệch khỏi mức tham chiếu. |
| Chất lượng dự đoán | Sau khi nhãn đủ 30 ngày và đồng bộ xong | Precision@200, AP, calibration theo kỳ và theo nhóm. |
| Kết quả kinh doanh | Khi có kết quả can thiệp phù hợp | Tỷ lệ liên hệ thành công, chi phí, mức tăng giữ chân so với nhóm đối chứng. |

**Data drift** là phân phối dữ liệu đầu vào thay đổi, như lượng truy cập giảm vì giao diện mới. **Concept drift** là quan hệ giữa đặc trưng và nhãn thay đổi, như một chiến dịch khuyến mại làm hành vi hủy khác trước. Drift là **tín hiệu để điều tra**, không mặc nhiên chứng minh mô hình hỏng; ngược lại, phân phối đầu vào ổn định cũng không đảm bảo chất lượng dự đoán ổn định.

Quy trình xử lý khi chất lượng giảm:

1. Xác nhận phép đo, sự đầy đủ của nhãn và các thay đổi ở hệ thống ghi nhận.
2. Tách kết quả theo thời gian, gói, nhóm khách hàng và nguồn dữ liệu để tìm nơi suy giảm.
3. Đối chiếu các đợt phát hành, thay đổi chính sách, chiến dịch và phiên bản dữ liệu.
4. Quyết định sửa dữ liệu/đặc trưng, hiệu chỉnh điểm, huấn luyện lại hoặc quay về mô hình/quy tắc trước.
5. Kiểm định mô hình mới trên khoảng thời gian chưa dùng để chọn nó, triển khai có kiểm soát rồi tiếp tục giám sát.

Cần chỉ định người nhận cảnh báo và mức phản ứng cụ thể. Ngưỡng cảnh báo nên được đặt từ kết quả vận hành thực tế và mức biến động bình thường của từng chỉ số, thay vì đặt một con số tùy ý.

### 9.1. Chú ý vòng phản hồi do mô hình tạo ra

Khi đội chăm sóc liên hệ 200 người được chọn, hành động này có thể **thay đổi xác suất hủy** của họ. Nhãn tương lai vì vậy chịu ảnh hưởng của chính hệ thống. Việc so sánh đơn thuần tỷ lệ hủy giữa nhóm được gọi và không được gọi dễ bị sai lệch vì hai nhóm có nguy cơ ban đầu khác nhau.

Để đánh giá hiệu quả can thiệp, cân nhắc một thí nghiệm có nhóm đối chứng được chọn theo thiết kế phù hợp, có sự tham gia của người chịu trách nhiệm nghiệp vụ và quyền riêng tư. **Mô hình dự báo rủi ro** và **mô hình ước lượng lợi ích tăng thêm của can thiệp** là hai bài toán khác nhau.

## 10. Những lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Validation gần như hoàn hảo, chạy thật kém | Nhãn/tương lai lọt vào đặc trưng; chia tập sai | Xem lại mốc t₀, nhật ký xuất hiện dữ liệu, chia theo thời gian. |
| Accuracy cao, danh sách hầu như vô ích | Lớp hủy hiếm; metric không phản ánh quyết định | So với baseline, dùng Precision@200, AP và chi phí thực tế. |
| Train tốt, test thấp | Học thuộc mẫu, drift, siêu tham số quá phức tạp | Giảm độ phức tạp, kiểm định theo thời gian, phân tích nhóm sai. |
| Cùng khách nhưng score khác giữa notebook và production | Khác cách điền thiếu, mã hóa, nguồn hoặc thời điểm dữ liệu | Đóng gói tiền xử lý và mô hình chung một pipeline; kiểm thử tính tương đương. |
| Điểm tốt nhưng đội vận hành không dùng | Danh sách không theo lịch, thiếu giải thích, vi phạm giới hạn tiếp cận | Thống nhất hợp đồng đầu ra, lịch, giới hạn và luồng phê duyệt từ đầu. |
| Mô hình vẫn chạy nhưng chất lượng giảm | Dữ liệu/khái niệm thay đổi, không kiểm tra nhãn trễ | Giám sát cả dữ liệu tức thời và metric khi nhãn chín; đặt lịch xem xét. |
| Tăng precision nhưng không giảm churn | Chọn đúng người rủi ro cao không đồng nghĩa can thiệp hiệu quả | Đánh giá tác động bằng thiết kế đối chứng phù hợp. |

## 11. Bàn giao thế nào để hệ thống có thể tái lập?

Trước khi xem một dự án ML là sẵn sàng vận hành, hãy có đủ:

- **Đặc tả yêu cầu**: chủ sở hữu quyết định, đối tượng, t₀, mục tiêu, KPI, chi phí lỗi và giới hạn chính sách.
- **Hợp đồng dữ liệu**: nguồn, schema, quy tắc thời gian, cách tạo nhãn, cách xử lý thiếu và dữ liệu trễ.
- **Thí nghiệm tái lập được**: phiên bản dữ liệu và mã, seed, phiên bản thư viện, các mô hình/baseline đã thử, kết quả validation và test độc lập.
- **Báo cáo sai số**: precision/recall theo giới hạn nguồn lực, chất lượng theo nhóm, calibration nếu dùng xác suất, các trường hợp thất bại điển hình.
- **Kế hoạch triển khai**: đầu vào/đầu ra, lịch, giới hạn tài nguyên, quyền truy cập, bước kiểm tra, trạng thái an toàn khi lỗi và rollback.
- **Kế hoạch vận hành**: chỉ số theo dõi, thời gian chờ nhãn, người chịu trách nhiệm, quy trình điều tra và điều kiện huấn luyện lại.

Một hồ sơ tốt cho phép người khác trả lời được ba câu: **Vì sao mô hình này được chọn? Dự đoán đã dùng những gì mà hệ thống biết tại thời điểm đó? Khi có vấn đề, làm sao quay về trạng thái an toàn?**

## 12. Thực hành: thiết kế chu trình cho một bài toán khác

Một trung tâm hỗ trợ có 500 yêu cầu mỗi ngày, nhưng chuyên viên chỉ kiểm tra thủ công được 80 yêu cầu khẩn cấp. Dữ liệu gồm thời gian tạo yêu cầu, kênh tiếp nhận, lịch sử quá hạn, nhóm sản phẩm và nội dung mô tả. Yêu cầu là ưu tiên các yêu cầu có khả năng vượt thời hạn xử lý trong 24 giờ.

Hãy tự tạo một bản thiết kế gồm:

1. Một câu mô tả **đối tượng, mốc t₀, nhãn và hành động**; cho biết khi nào dùng quy tắc hiện có và khi nào thêm mô hình ML.
2. Bảng tối thiểu năm đặc trưng mà hệ thống **đã biết tại t₀**; đánh dấu ít nhất hai biến có nguy cơ rò rỉ tương lai.
3. Cách chia train/validation/test mô phỏng yêu cầu mới, có xem xét thời gian 24 giờ để nhãn chín.
4. Một baseline, metric phù hợp với **giới hạn 80 yêu cầu mỗi ngày** và cách phân tích sai số theo nhóm.
5. Sơ đồ xử lý từ tạo dự đoán đến hàng đợi của chuyên viên; ba loại cảnh báo vận hành và cách phản ứng.

**Tiêu chí tự đối chiếu:** bản thiết kế phải giải thích được vì sao không dùng dữ liệu xuất hiện sau thời điểm ưu tiên, vì sao metric tương ứng với đúng 80 trường hợp mỗi ngày, cách kiểm tra trên giai đoạn tương lai và cách hệ thống tiếp tục hoạt động nếu mô hình không sẵn sàng.

---

**Ghi nhớ:** Chu trình học máy bắt đầu và kết thúc ở **quyết định thực tế**. Chất lượng hệ thống đến từ cách xác định bài toán, dữ liệu đúng thời điểm, so sánh có baseline, đo đúng điều cần cải thiện và duy trì cơ chế quan sát, sửa lỗi trong vận hành; thuật toán chỉ là một thành phần của toàn bộ chu trình.
