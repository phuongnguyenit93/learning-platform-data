# Đánh giá mô hình ngoài mẫu và tránh lựa chọn chỉ theo R-squared

## Mục tiêu học tập

Trong chương **Hồi quy cho phân tích** của module **DATA_ANALYTICS**, xây dựng được một mô hình hồi quy có \(R^2\) cao mới là điểm bắt đầu. Quyết định thực tế thường đòi hỏi một câu hỏi khác: **“Nếu đưa mô hình vào sử dụng cho booking phát sinh sau này, dự báo có còn chính xác và hữu ích không?”**

Một mô hình có thể khớp dữ liệu huấn luyện rất tốt nhưng thất bại khi gặp người dùng mới, tuần cao điểm, khu vực khác hoặc chính sách phí thay đổi. Ngược lại, một mô hình đơn giản có \(R^2\) thấp hơn đôi chút vẫn có thể đáng chọn nếu **sai số tuyệt đối thấp hơn, ổn định hơn và phù hợp với tổn thất nghiệp vụ**.

Mục tiêu bài học:

1. Phân biệt **độ khớp trong mẫu (in-sample fit)** và **khả năng tổng quát hóa ngoài mẫu (out-of-sample generalization)**.
2. Đọc và so sánh **\(R^2\), MAE, RMSE, bias, P90 absolute error và baseline**, gắn mỗi chỉ số với đơn vị kinh doanh.
3. Chọn cách chia **train/validation/test** theo thời gian, theo người dùng hoặc theo cụm, và hiểu lúc nào một random split gây đánh giá quá lạc quan.
4. Thiết kế **baseline**, so sánh mô hình bằng validation và giữ test cuối **chưa bị dùng để chọn mô hình**.
5. Phát hiện **target leakage, preprocessing leakage, trùng user_id, look-ahead bias, multiple testing trên validation**.
6. Kiểm tra hiệu quả theo **tuần, kênh, hạng dịch vụ, nhóm hiếm, mức chi phí cao** và sự thay đổi theo thời gian.
7. Tạo pipeline hoàn chỉnh bằng **Python/scikit-learn** và thực hành tương đương bằng **R**, sau đó diễn giải thành khuyến nghị có căn cứ.

> **Phạm vi:** Toàn bộ dữ liệu và dự báo trong bài là **giả lập để học phương pháp**, không phải hiệu năng của bất kỳ sản phẩm thực tế nào. Không coi mức \(R^2\) hoặc sai số từ bộ dữ liệu tự tạo là kết quả đã được chứng minh ngoài đời. Bài này tập trung **đánh giá khả năng dự báo**, không biến hệ số hồi quy thành kết luận nhân quả.

## 1. Hợp đồng bài toán: dự báo cái gì, cho ai, vào lúc nào?

Một nhóm vận hành muốn lập kế hoạch nguồn lực cho các booking mới và đặt câu hỏi:

> “Từ thông tin biết được tại thời điểm xác nhận booking, có thể dự báo **chi phí xử lý cuối cùng trên mỗi booking** với sai số đủ nhỏ để hỗ trợ lập kế hoạch không?”

Đây là **bài toán hồi quy dự báo một biến định lượng**, không phải dự báo tỷ lệ chuyển đổi. Cần định nghĩa:

| Thành phần | Hợp đồng trong ví dụ |
| --- | --- |
| **Đơn vị quan sát** | Một booking đã đóng sổ chi phí; mỗi dòng có booking_id duy nhất |
| **Đơn vị phân cụm** | **user_id**; một người có thể có nhiều booking qua các tuần |
| **Mốc ra dự báo t0** | Thời điểm booking được xác nhận, trước khi chi phí xử lý thực tế hình thành |
| **Outcome Y** | **cost_kvnd**: tổng chi phí xử lý cuối cùng, tính bằng **nghìn VND/booking** |
| **Feature biết tại t0** | **distance_km, is_peak, channel, tier**; không dùng dữ liệu sau khi đóng booking |
| **Thời gian** | **week** = tuần phát sinh; dùng để chia tập, không ngầm coi mọi tuần cùng phân phối |
| **Quần thể triển khai** | Booking đủ điều kiện, đã xác nhận trong những tuần tương lai cùng phạm vi sản phẩm |
| **Mục tiêu đánh giá chính** | **MAE ngoài mẫu**, nghìn VND/booking; xem RMSE, \(R^2\), bias và độ ổn định như kiểm tra bổ sung |

**Lưu ý chốt outcome:** trong bộ dữ liệu giả lập, mọi booking đều đã đóng sổ nên biết chi phí cuối cùng. Trong vận hành thật, nếu chỉ có booking **đã hoàn tất/đã đóng**, chưa có chi phí của booking còn mở, thì tập train có thể bị **thiên lệch do chưa trưởng thành dữ liệu (maturity/censoring)**. Phải chốt cửa sổ đủ theo dõi hoặc xử lý độ trễ outcome phù hợp, không tự gán chi phí 0 cho booking chưa đóng.

**Mục tiêu khác, thiết kế khác:** Nếu hỏi tổng chi phí *trên mỗi người dùng* hoặc ảnh hưởng nhân quả của kênh App, cần xác định lại estimand, mẫu số và thiết kế; không diễn giải chỉ số trên booking thành chỉ số trên người dùng.

### 1.1. Tại sao phải chọn thước đo trước khi thử nhiều mô hình?

Nếu nhóm vận hành chịu tác động theo **độ lệch tuyệt đối trung bình của chi phí dự báo**, MAE là một thước đo có đơn vị dễ hiểu:

> MAE = 2,5 nghĩa là dự báo lệch trung bình **2,5 nghìn VND trên một booking** về trị tuyệt đối.

Nếu một vài booking rất lớn gây thiệt hại đặc biệt, RMSE hoặc một metric bất đối xứng có thể phù hợp hơn. Vì vậy, cần **chốt metric chính và các guardrail trước khi xem bảng điểm mô hình**; không đổi mục tiêu sau khi thấy mô hình nào có \(R^2\) tốt nhất.

## 2. \(R^2\) thật sự đo điều gì?

Với tập đánh giá chứa n booking, giá trị thực \(y_i\), dự báo \(\hat y_i\), trung bình target của **chính tập đánh giá** \(\bar y\):

\[
SSE=\sum_{i=1}^{n}(y_i-\hat y_i)^2,
\]

\[
SST=\sum_{i=1}^{n}(y_i-\bar y)^2.
\]

Định nghĩa \(R^2\) thường dùng cho hồi quy dự báo:

\[
\boxed{R^2=1-\frac{SSE}{SST}}.
\]

**\(R^2\) đánh giá mô hình so với một dự báo hằng bằng trung bình của target trong chính tập đang chấm.** Nó không phải tỷ lệ booking được dự báo đúng và không phải xác suất mô hình đúng.

- **\(R^2=1\):** dự báo trùng khớp mọi giá trị trên tập chấm.
- **\(R^2=0\):** tổng bình phương sai số bằng dự báo hằng theo trung bình target của tập chấm.
- **\(R^2<0\):** tổng bình phương sai số còn tệ hơn mốc hằng đó.
- **\(R^2\) cao trên train:** mô hình khớp dữ liệu train tốt theo SSE, **chưa chứng minh hiệu quả ngoài mẫu**.

Nếu mọi y trong tập chấm bằng nhau, \(SST=0\), công thức trên không xác định theo nghĩa thông thường. Một số thư viện có quy ước số học riêng trong trường hợp này; phải ghi rõ, đặc biệt với phân khúc quá nhỏ hoặc không có biến thiên.

### 2.1. \(R^2\) và RMSE xếp hạng giống nhau trên cùng một tập chấm

RMSE được định nghĩa:

\[
RMSE=\sqrt{\frac{1}{n}\sum_i(y_i-\hat y_i)^2}
=\sqrt{\frac{SSE}{n}}.
\]

Với **cùng y, cùng n và cùng các dòng đánh giá**, SST cố định. Do đó:

\[
R^2\ \text{cao hơn}
\iff SSE\ \text{thấp hơn}
\iff RMSE\ \text{thấp hơn}.
\]

Đây là một sự thật toán học quan trọng. **Không thể** có mô hình A \(R^2\) cao hơn mô hình B mà **RMSE lại cao hơn** khi cả hai được chấm trên **chính cùng tập dữ liệu** với định nghĩa metric thông thường.

Tuy nhiên, **MAE** không dùng bình phương nên có thể xếp hạng ngược với \(R^2\) và RMSE. Và \(R^2\) ở **hai tập chấm khác nhau** không thể so sánh đơn giản như một điểm chuẩn chung, vì SST và biến thiên target khác nhau.

### 2.2. MAE khác RMSE thế nào?

\[
MAE=\frac{1}{n}\sum_i|y_i-\hat y_i|.
\]

| Metric | Trả lời câu hỏi nào? | Đơn vị | Đặc điểm |
| --- | --- | --- | --- |
| **MAE** | Một booking dự báo lệch tuyệt đối trung bình bao nhiêu? | Nghìn VND/booking | Dễ diễn giải, ít phạt cực đoan hơn RMSE |
| **RMSE** | Mức sai số tính theo bình phương, nhấn mạnh lỗi lớn tới đâu? | Nghìn VND/booking | Lỗi lớn được phạt mạnh |
| **\(R^2\)** | Giảm SSE bao nhiêu so với trung bình target của tập chấm? | Không thứ nguyên | Có thể âm; nhạy với SST của tập chấm |
| **Bias = mean(pred−actual)** | Mô hình dự báo quá cao hay quá thấp *theo trung bình có dấu*? | Nghìn VND/booking | Sai số dương/âm có thể triệt tiêu |
| **P90 \(|error|\)** | 90% booking có lỗi tuyệt đối không quá mốc bao nhiêu? | Nghìn VND/booking | Hữu ích cho guardrail theo phân vị, cần đủ mẫu |

Không metric nào tự thay thế việc kiểm tra **đơn vị dữ liệu, quần thể và sai lệch chọn mẫu**.

## 3. Ví dụ bốn dòng: R² cao hơn nhưng MAE tệ hơn

Trước khi dùng bộ dữ liệu lớn, hãy kiểm tra phép tính bằng một **tập đánh giá minh họa riêng** chỉ có bốn booking. Mọi giá trị tính bằng **nghìn VND/booking**.

| Booking | Chi phí thật | Baseline hằng | Mô hình A | Mô hình B |
| --- | ---: | ---: | ---: | ---: |
| B01 | 10 | 25 | 12 | 10 |
| B02 | 20 | 25 | 22 | 20 |
| B03 | 30 | 25 | 32 | 30 |
| B04 | 40 | 25 | 42 | 46 |

Giả định baseline **25** được biết từ tập train riêng và tình cờ bằng trung bình của bốn giá trị test; các dự báo A/B đã được tạo ở nơi khác. Chúng ta **chỉ chấm điểm**, không dùng bốn dòng này để fit mô hình.

Trung bình target của tập test:

\[
\bar y=(10+20+30+40)/4=25.
\]

Vậy:

\[
SST=(10-25)^2+(20-25)^2+(30-25)^2+(40-25)^2
=225+25+25+225=\boxed{500}.
\]

### 3.1. Mô hình A: lỗi nhỏ nhưng xuất hiện ở mọi dòng

\[
|error_A|=[2,2,2,2].
\]

\[
MAE_A=(2+2+2+2)/4=\boxed{2}.
\]

\[
SSE_A=2^2+2^2+2^2+2^2=16,
\]

\[
RMSE_A=\sqrt{16/4}=\boxed{2},
\]

\[
R_A^2=1-16/500=\boxed{0{,}968}.
\]

### 3.2. Mô hình B: đa số dự báo rất chính xác, nhưng có một lỗi lớn

\[
|error_B|=[0,0,0,6].
\]

\[
MAE_B=(0+0+0+6)/4=\boxed{1{,}5}.
\]

\[
SSE_B=0+0+0+6^2=36,
\]

\[
RMSE_B=\sqrt{36/4}=\boxed{3},
\]

\[
R_B^2=1-36/500=\boxed{0{,}928}.
\]

### 3.3. Kết quả đối chiếu

| Metric | Baseline | Mô hình A | Mô hình B | Nếu chỉ xét metric |
| --- | ---: | ---: | ---: | --- |
| **MAE** | 10,00 | 2,00 | **1,50** | **B tốt nhất** |
| **RMSE** | 11,18 | **2,00** | 3,00 | **A tốt nhất** |
| **\(R^2\)** | 0,000 | **0,968** | 0,928 | **A tốt nhất** |
| **Lỗi tuyệt đối lớn nhất** | 15 | **2** | 6 | **A bảo vệ đuôi tốt hơn** |

**Nếu chi phí nghiệp vụ tỷ lệ với sai số tuyệt đối bình quân**, B có thể là lựa chọn đúng dù \(R^2\) thấp hơn. **Nếu một sai số lớn gây hậu quả nghiêm trọng**, A có thể thích hợp hơn.

Không nên rút ra quyết định triển khai chỉ từ **bốn dòng**; đây là bài toán số học để chứng minh **metric chính và hàm mất mát kinh doanh có thể dẫn đến thứ tự lựa chọn khác nhau**.

~~~python
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

y = np.array([10, 20, 30, 40], dtype=float)

predictions = {
    "baseline": np.array([25, 25, 25, 25], dtype=float),
    "model_A": np.array([12, 22, 32, 42], dtype=float),
    "model_B": np.array([10, 20, 30, 46], dtype=float),
}

for name, pred in predictions.items():
    mae = mean_absolute_error(y, pred)
    rmse = np.sqrt(mean_squared_error(y, pred))
    r2 = r2_score(y, pred)
    max_error = np.max(np.abs(y - pred))
    print(
        name,
        "MAE=", round(mae, 3),
        "RMSE=", round(rmse, 3),
        "R2=", round(r2, 3),
        "MaxAbs=", round(max_error, 3),
    )

assert np.isclose(mean_absolute_error(y, predictions["model_A"]), 2.0)
assert np.isclose(mean_absolute_error(y, predictions["model_B"]), 1.5)
assert np.isclose(r2_score(y, predictions["model_A"]), 0.968)
assert np.isclose(r2_score(y, predictions["model_B"]), 0.928)
~~~

**Không đối chiếu \(R^2\) của một mô hình trên tuần bình ổn với \(R^2\) của mô hình khác trên tuần biến động mạnh** rồi kết luận mô hình đầu tốt hơn. Cần chấm **cùng đơn vị, cùng tuần và cùng target**; nếu tập đánh giá khác nhau, phải giải thích rõ mức độ biến thiên và phân phối target.

## 4. Tách train, validation và test theo thời điểm sử dụng

Trong bài toán chi phí booking, mô hình sẽ dự báo những booking **sau thời điểm hiện tại**. Đánh giá đúng nên mô phỏng luồng thông tin ấy:

~~~mermaid
flowchart LR
  A["Tuần 1–16: TRAIN"] --> B["Fit preprocessing và mô hình"]
  B --> C["Tuần 17–20: VALIDATION"]
  C --> D["Chọn mô hình bằng MAE, kiểm tra guardrail"]
  D --> E["Refit trên tuần 1–20"]
  E --> F["Tuần 21–24: TEST khóa trước"]
  F --> G["Báo cáo hiệu năng ngoài mẫu, không chọn lại"]
~~~

Quy ước ở đây:

| Tập | Khoảng thời gian | Vai trò | Điều không được làm |
| --- | --- | --- | --- |
| **Train** | Tuần 1–16 | Học tham số, fit bộ biến đổi và điều chỉnh trên train | Nhìn trước nhãn của validation/test |
| **Validation** | Tuần 17–20 | So mô hình, chọn hyperparameter, chọn ngưỡng theo metric đã chốt | Dùng đi dùng lại vô hạn rồi tuyên bố không có selection bias |
| **Test khóa trước** | Tuần 21–24 | Đánh giá cuối cùng mô hình đã chọn trên tuần tương lai giả lập | Đổi mô hình vì test cho kết quả không như mong muốn |

**Chốt ranh giới bằng thời điểm dự báo t0**, không bằng thời điểm xuất file hoặc thời điểm đóng booking. Nhãn của train phải **đã đủ thời gian trưởng thành** tại thời điểm mô phỏng quyết định; nếu cuối tuần 16 vẫn có booking chưa chốt chi phí, không được dùng giá trị chốt ở tuần 24 để “đào tạo ở tuần 16”.

### 4.1. Vì sao random split có thể quá lạc quan?

Nếu xáo trộn booking thuộc nhiều tháng rồi chia ngẫu nhiên:

- Cùng một **user_id** có thể xuất hiện ở train và test, làm mô hình học đặc trưng cá nhân khó tổng quát.
- Quy tắc phí mới ở tuần 24 có thể rò vào train khi mục tiêu là dự báo từ tuần 20.
- Các biến thống kê tính trên **toàn bộ dữ liệu** như trung bình target từng nhóm có thể rò thông tin tương lai.
- Dữ liệu trong cùng một đợt chiến dịch hoặc cửa hàng có tương quan, khiến số dòng đánh giá bị tưởng là số quan sát độc lập.

Random split không luôn sai: nếu triển khai cho **những quan sát trao đổi được** trong một quần thể ổn định và không có cấu trúc nhóm/chuỗi thời gian, nó có thể phù hợp. Nhưng với dự báo theo tuần, **time holdout** thường mô phỏng mục tiêu tốt hơn.

### 4.2. Train và validation có thể dùng nhiều vòng; test không phải bộ điều chỉnh

Dùng validation để chọn giữa baseline, tuyến tính và mô hình linh hoạt là hợp lệ nếu có một kế hoạch rõ. Nhưng khi thử hàng trăm mô hình và chọn **điểm tốt nhất trên cùng một validation**, kết quả validation ngày càng lạc quan.

Để giảm rủi ro:

1. Giới hạn **tập ứng viên** và metric trước khi xem kết quả.
2. Dùng **rolling-origin backtesting** trên lịch sử nếu có nhiều kỳ.
3. Có một **test cuối độc lập** đủ mới và đủ đại diện.
4. Nếu đã phải dùng test để thay đổi mô hình, coi nó là dữ liệu phát triển và cần **một test mới** để có đánh giá cuối thực sự độc lập.

## 5. Bộ dữ liệu giả lập: 24 tuần, 30 người dùng mỗi tuần

Để có ví dụ đầy đủ cho DATA_ANALYTICS, ta tạo **24 tuần × 30 booking/tuần = 720 booking**, mỗi user_id tạo một booking trong mỗi tuần. Dữ liệu có **30 user_id khác nhau**, nên không thể xem 720 dòng là 720 người độc lập.

Các feature được coi là đã biết tại thời điểm xác nhận booking:

- **distance_km:** khoảng cách của booking, đơn vị km.
- **is_peak:** cờ cao điểm 0/1.
- **channel:** App hoặc Web.
- **tier:** Standard hoặc Express.

Outcome **cost_kvnd** là chi phí xử lý cuối cùng, **nghìn VND/booking**, chỉ được ghi nhận sau khi booking đóng sổ.

### 5.1. Cơ chế sinh dữ liệu (chỉ để giảng dạy)

Với một booking giả lập:

\[
\begin{aligned}
cost_{kvnd} =\;&15
+2{,}5\,distance_{km}
+4\,is\_peak\\
&+5\,\mathbf{1}(tier=Express)
+0{,}5\,\mathbf{1}(channel=App)\\
&+user\_effect
+noise
+drift.
\end{aligned}
\]

Trong đó:

- **user_effect** tạo khác biệt ổn định giữa 30 người dùng, nhưng **không đưa user_id làm feature** trong pipeline mẫu.
- **noise** là nhiễu đo/tác nghiệp giả lập với độ lệch chuẩn 2 nghìn VND.
- **drift = +3 nghìn VND ở tuần 21–24**, mô phỏng thay đổi chi phí ngoài giai đoạn phát triển, mà các feature hiện có **chưa giải thích được**.

Mục tiêu của việc thêm drift là để người học **nhìn thấy sai số ngoài mẫu có thể xấu đi dù train có vẻ phù hợp**. Trong sản phẩm thật, mức thay đổi này **không được biết trước**; nó chỉ là cách kiểm tra phương pháp bằng dữ liệu giả lập.

### 5.2. Code tạo toàn bộ dữ liệu, có seed tái lập

~~~python
import numpy as np
import pandas as pd

rng = np.random.default_rng(20261215)
rows = []

for week in range(1, 25):
    for user_num in range(1, 31):
        distance_km = round(
            1
            + 0.35 * (user_num % 8)
            + 0.20 * (week % 5)
            + rng.uniform(0, 1),
            2,
        )

        is_peak = int((user_num + 2 * week) % 4 == 0)
        channel = "App" if user_num % 3 == 0 else "Web"
        tier = (
            "Express" if (user_num + week) % 5 == 0
            else "Standard"
        )

        user_effect = 0.7 * ((user_num % 6) - 2.5)
        noise = rng.normal(0, 2)
        drift = 3.0 if week >= 21 else 0.0

        cost_kvnd = (
            15
            + 2.5 * distance_km
            + 4 * is_peak
            + 5 * (tier == "Express")
            + 0.5 * (channel == "App")
            + user_effect
            + noise
            + drift
        )

        rows.append({
            "booking_id": f"B{week:02d}_{user_num:03d}",
            "user_id": f"U{user_num:03d}",
            "week": week,
            "distance_km": distance_km,
            "is_peak": is_peak,
            "channel": channel,
            "tier": tier,
            "cost_kvnd": cost_kvnd,
        })

bookings = (
    pd.DataFrame(rows)
    .sort_values(["week", "user_id"])
    .reset_index(drop=True)
)

assert len(bookings) == 720
assert bookings["booking_id"].is_unique
assert bookings["user_id"].nunique() == 30
assert bookings.groupby("week").size().eq(30).all()
assert bookings["cost_kvnd"].notna().all()
assert np.isfinite(bookings["cost_kvnd"]).all()
assert (bookings["cost_kvnd"] > 0).all()

print(bookings.head())
print(bookings.groupby("week")["cost_kvnd"].agg(
    ["count", "mean", "std"]
).tail())
~~~

**Lưu ý cách nhìn bộ dữ liệu:**

- 720 là số **booking**, không phải cỡ mẫu người dùng độc lập.
- Một user_id xuất hiện **24 lần**.
- **week** được giữ để thiết kế split và kiểm tra drift; không tự động đưa vào mô hình rồi ngoại suy xu hướng một cách máy móc.
- Bộ dữ liệu có **chi phí tương lai đã được sinh sẵn**, nhưng trong mô phỏng đánh giá, chỉ được “tiết lộ” chúng khi tới **giai đoạn chấm test**.
- Trong dữ liệu thật, cần thêm dữ liệu hủy/chưa chốt, missing, quy tắc đơn vị tiền, kiểm tra thời điểm feature sẵn có và quyền sử dụng dữ liệu.

## 6. Baseline trước khi thử mô hình phức tạp

**Baseline là mốc tối thiểu để biết mô hình có thực sự tạo giá trị ngoài mẫu không.**

Một baseline đơn giản dự báo **chi phí trung bình của train** cho mọi booking tương lai:

\[
\widehat{cost}_{baseline}=\overline{cost}_{train}.
\]

Cách này không biết khoảng cách hay tier, nhưng:

- Có thể triển khai nhanh.
- Dễ kiểm tra.
- Là chuẩn để đánh giá cải thiện MAE/RMSE.
- Tránh nhầm một \(R^2\) dương nhỏ với hiệu quả đáng kể khi so với mô hình doanh nghiệp hiện có.

**Baseline nghiệp vụ** có thể tốt hơn train mean, ví dụ “15 nghìn VND phí nền + 2 nghìn VND/km”, hoặc bảng phí theo nhóm dịch vụ. Nếu trong doanh nghiệp đã có baseline vận hành, phải so mô hình mới với **baseline thực sự sẽ bị thay thế**, không chỉ với một mốc giả định dễ đánh bại.

### 6.1. Các ứng viên có thể thử

Trong ví dụ:

1. **Baseline mean:** dự báo hằng từ train.
2. **LinearRegression:** mô hình tuyến tính theo distance, is_peak và các biến phân loại.
3. **RandomForestRegressor:** mô hình linh hoạt có thể học tương tác/phi tuyến mà không cần đưa mọi hạng tương tác vào tay.

**Không mặc định Random Forest tốt hơn hồi quy tuyến tính.** Dữ liệu được tạo gần tuyến tính; mô hình linh hoạt có thể không cải thiện MAE, đặc biệt khi có drift. Kết quả thực tế phụ thuộc train, validation, regularization và seed.

### 6.2. Chuẩn hóa về cùng một hợp đồng đánh giá

Tất cả ứng viên phải:

- Dự báo **cùng cost_kvnd** và cùng đơn vị **nghìn VND/booking**.
- Dùng **cùng một danh sách booking ở validation**.
- Chỉ học tham số và preprocessing từ **train**.
- Không dùng outcome của validation/test khi fit.
- Báo cùng MAE, RMSE, \(R^2\), bias, P90 absolute error.
- Có cùng thời điểm t0 và bộ feature hợp lệ, hoặc giải thích chênh lệch về feature availability.

Không có ý nghĩa khi đem \(R^2\) của mô hình dự báo doanh thu/tháng so với \(R^2\) của mô hình dự báo chi phí/booking rồi chọn số cao hơn.

## 7. Python: pipeline train/validation và chọn mô hình theo MAE

Ví dụ này tiếp nối DataFrame **bookings** ở mục 5, sử dụng **scikit-learn**. Việc gói preprocessing trong **Pipeline** bảo đảm encoder được **fit chỉ trên train của mỗi vòng**, thay vì học từ tương lai.

### 7.1. Khóa các mốc tuần

~~~python
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)

train = bookings.loc[bookings["week"] <= 16].copy()
validation = bookings.loc[
    bookings["week"].between(17, 20)
].copy()
test = bookings.loc[
    bookings["week"].between(21, 24)
].copy()

assert (len(train), len(validation), len(test)) == (480, 120, 120)
assert set(train["booking_id"]).isdisjoint(
    validation["booking_id"]
)
assert set(validation["booking_id"]).isdisjoint(
    test["booking_id"]
)
assert train["week"].max() < validation["week"].min()
assert validation["week"].max() < test["week"].min()

features = [
    "distance_km", "is_peak",
    "channel", "tier",
]
target = "cost_kvnd"

# Không đưa user_id, booking_id hoặc outcome tương lai vào features.
assert target not in features
assert "user_id" not in features
assert "week" not in features
~~~

**Cùng user_id có thể xuất hiện trong cả ba giai đoạn thời gian**. Điều này có thể phù hợp nếu câu hỏi triển khai là dự báo **những tuần tương lai của cùng quần thể người dùng hiện hữu**. Nhưng nó **không đánh giá riêng khả năng tổng quát sang user_id chưa từng xuất hiện**. Mục 9 sẽ giải thích cách kiểm tra theo user_id.

### 7.2. Định nghĩa các pipeline và metric

~~~python
import numpy as np
import pandas as pd

numeric_features = ["distance_km", "is_peak"]
categorical_features = ["channel", "tier"]

preprocessor = ColumnTransformer(
    transformers=[
        ("numeric", "passthrough", numeric_features),
        ("categorical", OneHotEncoder(handle_unknown="ignore"),
         categorical_features),
    ],
    remainder="drop",
)

def make_pipeline(estimator):
    return Pipeline(steps=[
        ("preprocess", clone(preprocessor)),
        ("regressor", estimator),
    ])

models = {
    "baseline_mean": make_pipeline(DummyRegressor(strategy="mean")),
    "linear": make_pipeline(LinearRegression()),
    "random_forest": make_pipeline(
        RandomForestRegressor(
            n_estimators=100,
            min_samples_leaf=4,
            random_state=20261215,
            n_jobs=-1,
        )
    ),
}

def evaluate_regression(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    if y_true.ndim != 1 or y_pred.shape != y_true.shape:
        raise ValueError("Target và dự báo phải là vector cùng chiều")
    if not np.isfinite(y_true).all() or not np.isfinite(y_pred).all():
        raise ValueError("Target hoặc dự báo có NaN/inf")

    errors = y_pred - y_true
    return {
        "MAE_kvnd": mean_absolute_error(y_true, y_pred),
        "RMSE_kvnd": np.sqrt(mean_squared_error(y_true, y_pred)),
        "R2": r2_score(y_true, y_pred),
        "Bias_kvnd": errors.mean(),
        "P90_abs_kvnd": np.quantile(np.abs(errors), 0.90),
    }
~~~

**Vì sao dùng OneHotEncoder(handle_unknown="ignore")?** Nếu một nhãn category không xuất hiện trong train nhưng có ở validation/test, pipeline vẫn xử lý được mà không **fit encoder trước trên toàn bộ dữ liệu**. Tuy nhiên, việc ánh xạ nhãn chưa gặp thành tất cả cột giả bằng 0 **không bảo đảm dự báo hợp lý**; cần giám sát tỷ lệ nhãn lạ khi triển khai.

### 7.3. Fit trên train, so sánh trên validation

~~~python
validation_rows = []
fitted_for_validation = {}

for name, estimator in models.items():
    fitted = clone(estimator)
    fitted.fit(train[features], train[target])

    pred = fitted.predict(validation[features])
    metrics = evaluate_regression(validation[target], pred)

    validation_rows.append({
        "model": name,
        **metrics,
    })
    fitted_for_validation[name] = fitted

validation_report = (
    pd.DataFrame(validation_rows)
    .sort_values(["MAE_kvnd", "model"])
    .reset_index(drop=True)
)

print(validation_report.to_string(index=False))

# Metric chính đã chốt: MAE trên tuần 17-20.
best_name = validation_report.loc[0, "model"]
print("Mô hình được chọn trên validation:", best_name)

assert best_name in models
~~~

**Không khẳng định trước Random Forest hoặc Linear sẽ thắng.** Chương trình chọn theo **MAE tính được từ chính dữ liệu mô phỏng và seed hiện tại**. Những metric khác còn được xem để đánh giá trade-off, không dùng \(R^2\) âm thầm thay quy tắc lựa chọn đã chốt.

Nếu **baseline_mean** tốt nhất, đó là thông tin có giá trị: mô hình phức tạp **chưa chứng minh cải thiện MAE** trên giai đoạn validation. Không cần ép phải chọn một mô hình phức tạp.

### 7.4. Báo mức cải thiện so với baseline

Nếu baseline có MAE \(M_0>0\), mức cải thiện tương đối của ứng viên:

\[
\text{Improvement}=
\frac{M_0-M_{\mathrm{model}}}{M_0}\times100\%.
\]

- Dương: giảm MAE so với baseline.
- Bằng 0: chưa có cải thiện theo MAE.
- Âm: tệ hơn baseline.

~~~python
baseline_mae = float(
    validation_report.loc[
        validation_report["model"] == "baseline_mean",
        "MAE_kvnd",
    ].iloc[0]
)

if baseline_mae > 0:
    validation_report["MAE_improvement_pct"] = (
        (baseline_mae - validation_report["MAE_kvnd"])
        / baseline_mae * 100
    )
else:
    validation_report["MAE_improvement_pct"] = np.nan

print(validation_report[[
    "model", "MAE_kvnd",
    "MAE_improvement_pct",
    "RMSE_kvnd", "R2", "Bias_kvnd",
    "P90_abs_kvnd",
]])
~~~

Nếu baseline MAE bằng 0, không tính phần trăm cải thiện bằng cách chia cho 0. Một baseline gần hoàn hảo đòi hỏi làm rõ liệu target có bị **rò vào feature** hoặc dữ liệu có phải một quy tắc cố định được biết trước hay không.

## 8. Refit trên lịch sử hợp lệ và chấm test đúng một lần

Sau khi chọn mô hình trên **train/validation**, ta có thể **fit lại cùng cấu hình mô hình** trên toàn bộ lịch sử được phép dùng trước thời điểm triển khai, tức **tuần 1–20**, rồi đánh giá trên tuần 21–24.

~~~python
history = bookings.loc[bookings["week"] <= 20].copy()

final_model = clone(models[best_name])
final_model.fit(history[features], history[target])

test_prediction = final_model.predict(test[features])
test_metrics = evaluate_regression(test[target], test_prediction)

print("Selected model:", best_name)
print("Final holdout weeks:", sorted(test["week"].unique()))
print("Final out-of-sample metrics:", test_metrics)
~~~

**Sau khi thấy test, không được chọn lại mô hình chỉ vì điểm test kém.** Nếu muốn sửa hoặc bổ sung feature, đó là một vòng phát triển mới và cần **một giai đoạn test cuối mới** để đánh giá độc lập.

### 8.1. Baseline cũng phải được refit công bằng

Để so sánh ngoài mẫu công bằng, baseline được fit trên **cùng lịch sử tuần 1–20**:

~~~python
final_baseline = clone(models["baseline_mean"])
final_baseline.fit(history[features], history[target])

test_baseline_prediction = final_baseline.predict(test[features])

baseline_test_metrics = evaluate_regression(
    test[target], test_baseline_prediction
)

comparison = pd.DataFrame([
    {"model": "selected_" + best_name, **test_metrics},
    {"model": "baseline_refit", **baseline_test_metrics},
])

print(comparison)
~~~

Tất cả model phải được chấm trên **đúng 120 booking của test**. Đây là điều kiện để so MAE, RMSE và \(R^2\) trực tiếp.

### 8.2. Vì sao test có thể xấu hơn validation?

Bộ dữ liệu cố ý có **drift +3 nghìn VND/booking ở tuần 21–24**. Trong mô hình hiện tại, đó là thay đổi chi phí không được giải thích hoàn toàn bằng predictor.

Các dấu hiệu có thể thấy:

- **Bias âm** khi dự báo thấp hơn chi phí thật: theo quy ước bias = mean(pred − actual).
- **MAE/RMSE tăng** nếu sự thay đổi chưa được học.
- **\(R^2\) giảm hoặc âm**, kể cả khi train \(R^2\) cao.
- Một nhóm hoặc tuần có sai số rõ rệt khác trước.

**Đừng dùng drift đã được người viết bài biết để âm thầm sửa model trước khi xem test rồi gọi đó là đánh giá tương lai mù.** Mục đích của drift giả lập là giúp hiểu sự khác nhau giữa một mô hình dự báo trong quá khứ và độ bền trong điều kiện mới.

## 9. Backtesting nhiều thời điểm và GroupKFold theo user_id

Một validation window duy nhất có thể trùng một giai đoạn quá dễ hoặc quá khó. **Rolling-origin evaluation** giúp xem mô hình qua nhiều mốc thời gian.

### 9.1. Expanding-window backtesting trên lịch sử train

Thiết kế minh họa, **chỉ dùng tuần 1–16**:

| Fold | Train lịch sử tới | Validation tương lai ngay sau |
| --- | --- | --- |
| 1 | Tuần 1–6 | Tuần 7–8 |
| 2 | Tuần 1–9 | Tuần 10–11 |
| 3 | Tuần 1–12 | Tuần 13–14 |

Mỗi fold đảm bảo **thời gian của validation lớn hơn thời gian train**.

~~~python
from sklearn.base import clone

time_folds = [
    (6, 8),
    (9, 11),
    (12, 14),
]

time_cv_rows = []

for train_end, val_end in time_folds:
    fold_train = bookings.loc[
        bookings["week"] <= train_end
    ]
    fold_val = bookings.loc[
        (bookings["week"] > train_end)
        & (bookings["week"] <= val_end)
    ]

    assert fold_train["week"].max() < fold_val["week"].min()
    assert fold_val["week"].max() <= 16

    for name, estimator in models.items():
        fitted = clone(estimator)
        fitted.fit(fold_train[features], fold_train[target])

        pred = fitted.predict(fold_val[features])

        time_cv_rows.append({
            "model": name,
            "train_end": train_end,
            "validation_weeks": f"{train_end+1}-{val_end}",
            **evaluate_regression(fold_val[target], pred),
        })

time_cv_report = pd.DataFrame(time_cv_rows)

print(time_cv_report[[
    "model", "validation_weeks",
    "MAE_kvnd", "RMSE_kvnd",
    "R2", "Bias_kvnd",
]])
~~~

**Lợi ích:** không chỉ có một con số trung bình; người phân tích biết mô hình có thắng baseline **đều đặn ở nhiều cửa sổ**, hay chỉ thắng ở một đợt.

**Cẩn trọng:** ba fold trên có tập train lồng nhau nên các metric **không độc lập với nhau**. Không coi ba fold là ba thử nghiệm kinh doanh độc lập. Ngoài ra, các fold lịch sử có thể không phản ánh một cú drift chưa xuất hiện; cần test trên giai đoạn mới.

### 9.2. GroupKFold kiểm tra người dùng chưa thấy trong train

Nếu mục tiêu triển khai là **dự báo booking của user_id chưa từng xuất hiện**, cần một thiết kế không để cùng user_id rơi vào train và validation của một fold.

~~~python
from sklearn.model_selection import GroupKFold, cross_val_score
from sklearn.base import clone

groups = train["user_id"]

group_cv = GroupKFold(n_splits=5)

group_scores = cross_val_score(
    clone(models["linear"]),
    train[features],
    train[target],
    groups=groups,
    cv=group_cv,
    scoring="neg_mean_absolute_error",
)

print("MAE theo fold người dùng:", -group_scores)
print("MAE trung bình GroupKFold:", -group_scores.mean())
~~~

Trong ví dụ có **30 user_id lặp qua 16 tuần train**. GroupKFold đảm bảo user_id trong validation của một fold **không xuất hiện trong train của fold đó**.

Nhưng **GroupKFold không tự đảm bảo thứ tự thời gian**. Nó đang kiểm tra tổng quát cho **người dùng chưa thấy trong các tuần lịch sử**, khác câu hỏi **“dự báo các tuần tương lai”**. Nếu cần đồng thời cả hai, phải thiết kế tách theo **thời gian và nhóm** hoặc có các cohort user mới xuất hiện ở giai đoạn sau.

### 9.3. Khi nào dùng cách chia nào?

| Tình huống triển khai | Đánh giá phù hợp hơn | Cảnh báo |
| --- | --- | --- |
| Dự báo booking **tuần sau** | Time holdout / rolling-origin | Chỉ lấy feature đã biết tại t0 |
| Dự báo cho **user_id hoàn toàn mới** | GroupKFold / held-out users | Không để cùng ID ở hai phía |
| Dự báo cho **cửa hàng mới** | Group split theo store_id | ID cửa hàng không được xuất hiện cả train/test |
| Dự báo cho **tuần mới và người dùng mới** | Kết hợp cả ranh giới thời gian và người dùng | Thiết kế khó hơn; cần cohort phù hợp |
| Quan sát thật sự iid, không có phụ thuộc | Random holdout có thể phù hợp | Phải kiểm tra giả định trước |

**Một split “đúng” phải mô phỏng đúng loại dữ liệu mà mô hình sẽ gặp khi sử dụng**, không chỉ tạo ra một bảng điểm đẹp.

## 10. Data leakage: mô hình biết trước tương lai bằng cách nào?

**Data leakage** là khi một mô hình được huấn luyện hoặc đánh giá bằng thông tin **không có sẵn hợp lệ tại thời điểm dự báo**, hoặc bằng thông tin lấy từ phần dữ liệu lẽ ra phải giữ độc lập.

### 10.1. Target leakage

Giả sử mục tiêu là **cost_kvnd**, chi phí chỉ biết sau khi booking đóng sổ. Một cột:

- **final_invoice_kvnd:** số tiền chốt ở hóa đơn.
- **audit_cost_kvnd:** số tiền đã đối soát sau xử lý.
- **refund_finalized:** số tiền hoàn cuối cùng.

có thể liên hệ rất chặt với cost_kvnd, khiến \(R^2\) gần 1 nếu đưa vào model. Nhưng tại t0, các cột đó **chưa tồn tại**, nên không thể dùng để dự báo trước.

**Tính đúng về mặt phần mềm không đồng nghĩa hợp lệ về thời gian.** Mọi feature cần có một cột **availability_time** hoặc bằng chứng rõ ràng rằng nó đã được biết **trước hoặc tại t0**.

### 10.2. Leakage do preprocessing trên toàn bộ dữ liệu

Các lỗi phổ biến:

- Chuẩn hóa numeric bằng mean/std của **cả train và test**.
- Điền missing theo median tính từ **toàn bộ dữ liệu**.
- Chọn feature vì nó tương quan mạnh với target trên **cả test**.
- Tạo target encoding của một category bằng **tỷ lệ target tính trên cả test**.
- Xây các rolling feature bằng cửa sổ chứa **ngày tương lai** hoặc target của chính dòng cần dự báo.

**Cách tránh:** đặt những bước fit được như imputation, scaling, one-hot, feature selection, target encoding vào **Pipeline**, và fit trong từng train fold. Đối với feature theo thời gian, cần dùng **lag** và cửa sổ chỉ nhìn về quá khứ, đồng thời kiểm tra thời gian hoàn thành target.

### 10.3. Leakage từ cách chia trùng đối tượng

Giả sử một user có 10 booking gần nhau, cùng cấu hình, cùng chi phí nền. Random split có thể để 8 booking vào train và 2 vào test; khi đó test không phản ánh khó khăn dự báo một **user hoàn toàn mới**.

Ngược lại, nếu mục tiêu triển khai đúng là **booking tương lai của user đã biết**, việc cùng user xuất hiện trong train lịch sử và test tương lai có thể hợp lệ — nhưng phải đảm bảo tính sẵn có của feature và ranh giới thời gian.

**Nguy cơ không nằm ở việc cùng ID xuất hiện ở nhiều bảng một cách tuyệt đối, mà ở sự lệch giữa phép chia dữ liệu và nhiệm vụ triển khai.**

### 10.4. Checklist leakage theo thời điểm

| Feature | Biết tại t0? | Có dùng cho dự báo ban đầu? |
| --- | --- | --- |
| Khoảng cách dự kiến tại thời điểm xác nhận | Có, nếu hệ thống ghi đúng snapshot | **Có thể** |
| Kênh người dùng ở thời điểm xác nhận | Có | **Có thể** |
| Hạng dịch vụ đã chọn | Có | **Có thể** |
| Chi phí đã chốt sau xử lý | Không | **Không** |
| Phí hoàn tiền xác nhận sau khi booking kết thúc | Không | **Không** |
| Tổng số khiếu nại *trong 7 ngày sau t0* | Không | **Không** |
| Tần suất booking **trước t0**, tính đúng theo lịch sử | Có thể | **Có thể**, nếu không chứa dữ liệu tương lai |
| Trung bình target của nhóm tính trên toàn dataset | Không hợp lệ | **Không** |

Một feature “được lưu trong hệ thống” không có nghĩa nó “đã có sẵn ở t0”. Phải kiểm tra **thời điểm nó xuất hiện**, không chỉ tên cột.

## 11. Chấm theo phân khúc, tuần và phân phối sai số

Một metric gộp có thể che giấu việc mô hình hoạt động rất kém với một nhóm khách quan trọng.

### 11.1. Bảng chi tiết trên test đã khóa

Sau khi test được đánh giá đúng một lần, có thể phân tích sai số để **hiểu giới hạn đã quan sát**. Không dùng kết quả này để âm thầm chọn mô hình khác rồi vẫn gọi cùng tập đó là “test độc lập”.

~~~python
test_detail = test[[
    "booking_id", "user_id", "week",
    "channel", "tier", "cost_kvnd",
]].copy()

test_detail["prediction_kvnd"] = test_prediction
test_detail["signed_error_kvnd"] = (
    test_detail["prediction_kvnd"]
    - test_detail["cost_kvnd"]
)
test_detail["abs_error_kvnd"] = (
    test_detail["signed_error_kvnd"].abs()
)

by_week = (
    test_detail.groupby("week")
    .agg(
        bookings=("booking_id", "size"),
        MAE_kvnd=("abs_error_kvnd", "mean"),
        bias_kvnd=("signed_error_kvnd", "mean"),
    )
)

by_channel = (
    test_detail.groupby("channel")
    .agg(
        bookings=("booking_id", "size"),
        MAE_kvnd=("abs_error_kvnd", "mean"),
        bias_kvnd=("signed_error_kvnd", "mean"),
    )
)

by_tier = (
    test_detail.groupby("tier")
    .agg(
        bookings=("booking_id", "size"),
        MAE_kvnd=("abs_error_kvnd", "mean"),
        bias_kvnd=("signed_error_kvnd", "mean"),
    )
)

print("Theo tuần:")
print(by_week)
print("Theo kênh:")
print(by_channel)
print("Theo hạng dịch vụ:")
print(by_tier)
~~~

**Luôn báo số lượng của từng nhóm**. Một nhóm chỉ có 3 booking có thể có MAE cực lớn hoặc cực nhỏ do ngẫu nhiên; không nên xếp hạng “mô hình tốt nhất cho mọi nhóm” nếu số lượng quá ít.

### 11.2. Cùng MAE nhưng rủi ro phần đuôi khác nhau

Giả sử mô hình A có **MAE 2**, RMSE 2, còn B có **MAE 1,5**, RMSE 3 như mục 3:

- Nếu công việc vận hành có thể chịu một sai số hiếm tới 6 nghìn VND nhưng tối ưu chi phí tuyệt đối bình quân, B có thể chấp nhận được.
- Nếu lỗi dự báo lớn có thể khiến **thiếu nhân sự hoặc thiếu ngân sách nghiêm trọng**, A có thể an toàn hơn.
- Với các nhóm giá trị cao, cần xem **P90/P95 absolute error**, max error và **tỷ lệ vượt ngưỡng**, không chỉ trung bình.

Bộ dữ liệu càng nhỏ, ước lượng P95/P99 càng nhạy với một vài quan sát. Cần nhiều dữ liệu đủ đại diện để báo các phân vị cao một cách đáng tin.

### 11.3. Bias có dấu

Đặt:

\[
error_i=\widehat{cost}_i-cost_i.
\]

Khi đó:

- **Bias > 0:** trung bình mô hình **dự báo quá cao**.
- **Bias < 0:** trung bình mô hình **dự báo quá thấp**.
- **Bias ≈ 0:** lỗi dương và âm có thể **triệt tiêu**; không có nghĩa dự báo chính xác.

Một mô hình có lỗi \([-10,+10]\) có bias 0 nhưng MAE 10. Vì thế bias chỉ là **một chỉ số bổ sung**, không thay thế MAE.

### 11.4. R² thấp theo nhóm không tự nghĩa mô hình tệ

Trong một nhóm mà tất cả booking có chi phí gần bằng nhau, **SST rất nhỏ**, nên chỉ cần một sai số vừa phải \(R^2\) nhóm có thể rất âm. Trong khi đó MAE nhóm vẫn có thể chấp nhận được ở mức nghiệp vụ.

Nếu so các phân khúc có biến thiên Y khác nhau, **MAE theo cùng đơn vị + baseline theo nhóm** thường dễ đọc hơn việc chọn nhóm tốt/xấu chỉ theo \(R^2\).

## 12. Metric cần phản ánh giá trị kinh doanh và tính bất đối xứng

MAE đối xử dự báo cao và thấp như nhau về độ lớn. Nhưng **thiếu dự báo chi phí** có thể gây thiếu ngân sách, trong khi **dự báo cao** có thể gây dự trữ lãng phí. Hai lỗi này không nhất thiết có cùng hậu quả.

### 12.1. Ví dụ mất mát bất đối xứng

Giả sử doanh nghiệp chốt trước một **hàm tổn thất minh họa**, đơn vị nghìn VND thiệt hại quy ước:

\[
Loss_i=
2\max(cost_i-\hat{cost}_i,0)
+
1\max(\hat{cost}_i-cost_i,0).
\]

Theo giả định này:

- **Dự báo thấp hơn thực tế 1 nghìn VND** bị phạt 2 đơn vị.
- **Dự báo cao hơn thực tế 1 nghìn VND** bị phạt 1 đơn vị.

Đây **không phải quy tắc chi phí của một doanh nghiệp thực**, mà là ví dụ cho thấy lựa chọn mô hình có thể phụ thuộc hàm utility/loss.

~~~python
def asymmetric_loss(y_true, y_pred, under_weight=2.0):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    if y_true.shape != y_pred.shape:
        raise ValueError("y_true/y_pred khác kích thước")

    underprediction = np.maximum(y_true - y_pred, 0)
    overprediction = np.maximum(y_pred - y_true, 0)

    return np.mean(
        under_weight * underprediction + overprediction
    )

print(
    "Asymmetric loss on final test:",
    asymmetric_loss(test[target], test_prediction)
)
~~~

Nếu nghiệp vụ chọn **asymmetric loss làm metric chính**, phải chọn mô hình theo nó ngay từ **validation**, không đổi mục tiêu sau khi xem test.

### 12.2. Đánh giá chi phí ở cấp quyết định

Có những quyết định không phát sinh tổn thất theo từng booking một cách độc lập, ví dụ phải đặt trước một số nhân viên cho **cả ca trực**. Khi đó, tổng chi phí dự báo theo ca và xác suất vượt năng lực có thể quan trọng hơn MAE/booking.

Nếu dùng metric tổng theo ngày/ca:

\[
Error_{day}
=\sum_{i\in day}\hat{cost}_i
-\sum_{i\in day}cost_i.
\]

Các sai số từng booking có thể triệt tiêu khi gộp. Vì vậy mục tiêu **tổng ngân sách theo ngày** và **độ chính xác từng booking** không nhất thiết chọn cùng một mô hình.

**Ghi rõ grain của quyết định** trước khi chọn metric. Không dùng tổng lỗi gần 0 để kết luận từng booking được dự báo chính xác.

### 12.3. WAPE, MAPE và những mẫu số nguy hiểm

Một số dashboard dùng:

\[
WAPE=\frac{\sum_i|y_i-\hat y_i|}
{\sum_i|y_i|}.
\]

Với target không âm và tổng y dương, WAPE biểu diễn tổng lỗi tuyệt đối so với quy mô target. Nhưng:

- Khi tổng \(|y|\) bằng 0, WAPE không xác định.
- WAPE phụ thuộc cơ cấu và quy mô target của tập chấm.
- Chênh lệch WAPE giữa các nhóm có mean target khác nhau không tự nói nhóm nào “dễ hơn”.
- **MAPE** tính lỗi \(|y-\hat y|/|y|\) theo từng dòng có thể không xác định hoặc bùng rất lớn khi y=0/gần 0.

Với chi phí có thể bằng 0 trong dữ liệu thật, **không mặc định dùng MAPE**. Nên cân nhắc MAE hoặc metric nghiệp vụ định nghĩa rõ ràng.

## 13. Độ bất định của kết quả test và giới hạn mẫu nhỏ

Một bảng test chỉ có 120 booking của **30 user_id qua 4 tuần**. Sai số test quan sát được là một ước lượng từ một khoảng thời gian cụ thể, **không phải hằng số của mọi tuần tương lai**.

### 13.1. Đừng bootstrap từng booking nếu cùng user_id phụ thuộc

Một cách thô sơ để khảo sát độ biến động của MAE là **bootstrap**. Nhưng vì mỗi user_id có nhiều booking, bootstrap iid từng dòng có thể đánh giá thấp độ bất định do phụ thuộc.

Một ví dụ đơn giản **resampling theo user_id**:

~~~python
import numpy as np

rng = np.random.default_rng(20261216)

users = test["user_id"].unique()
user_ids = test["user_id"].to_numpy()

# Mỗi phần tử là vị trí của tất cả booking của một người trong test.
group_indices = {
    uid: np.flatnonzero(user_ids == uid)
    for uid in users
}

selected_abs = np.abs(
    test_prediction - test[target].to_numpy()
)
baseline_abs = np.abs(
    test_baseline_prediction - test[target].to_numpy()
)

B = 2000
mae_improvement_draws = np.empty(B)

for b in range(B):
    resampled_users = rng.choice(
        users, size=len(users), replace=True
    )

    # Ghép theo từng nhóm được lấy lại; một user có thể lặp,
    # không dùng np.isin vì nó làm mất số lần user được lấy.
    positions = np.concatenate([
        group_indices[uid] for uid in resampled_users
    ])

    mae_improvement_draws[b] = (
        baseline_abs[positions].mean()
        - selected_abs[positions].mean()
    )

print("Bootstrap 2.5%, 50%, 97.5%:")
print(np.quantile(
    mae_improvement_draws,
    [0.025, 0.50, 0.975]
))
~~~

Ở đây, **baseline MAE − selected MAE > 0** nghĩa mô hình được chọn có sai số thấp hơn baseline trong lần resampling.

**Giới hạn cực quan trọng:**

- Đây là **mô phỏng độ biến thiên có điều kiện trên bốn tuần test đã quan sát**, bootstrap theo 30 user_id.
- Nó **không phản ánh đầy đủ bất định do thay đổi tuần, chính sách hoặc drift tương lai**.
- 30 user và 4 tuần là khá ít để suy luận mạnh về hiệu năng triển khai lâu dài.
- Khoảng percentile bootstrap **không tự bảo đảm độ bao phủ 95%** nếu thiết kế hoặc mô hình resampling không phù hợp.
- Nếu test đã dùng để chọn mô hình, mọi khoảng tính tiếp trên chính test có thêm **selection bias** không được bootstrap đơn giản sửa.

### 13.2. Khoảng dự báo cho từng booking khác CI của metric

Một **prediction interval** cho chi phí một booking mới cần chứa cả:

- Biến thiên chi phí giữa những booking có cùng predictor.
- Bất định của mô hình và các hiệu ứng chưa được giải thích.
- Rủi ro drift nếu muốn bao phủ trong các kỳ khác.

Một **CI cho MAE trên test** lại là khoảng bất định về **mức sai số trung bình của mô hình** theo một cách lấy mẫu. Chúng là những đại lượng khác nhau; không dùng cái này thay cái kia.

Có thể cân nhắc **conformal prediction** để xây khoảng dự báo theo điều kiện trao đổi được hoặc theo biến thể phù hợp với chuỗi thời gian, nhưng không tự cam kết bao phủ khi dữ liệu tương lai bị shift.

## 14. R: quy trình đánh giá ngoài mẫu tương đương

Đoạn **base R** dưới đây tự tạo dữ liệu giả lập theo cùng *cơ chế khái niệm* (24 tuần × 30 người) và chạy với **lm()**, không cần mã Python hoặc tệp dữ liệu bên ngoài.

> Hạt giống ở R và Python **không tạo ra cùng các nhiễu ngẫu nhiên**, nên không yêu cầu hai ngôn ngữ cho cùng MAE hay cùng mô hình thắng. Điều cần khớp là **định nghĩa dữ liệu, thứ tự thời gian, quy trình chọn trên validation và đánh giá test**.

### 14.1. Tạo bộ dữ liệu và khóa ranh giới thời gian

~~~r
set.seed(20261215)

bookings <- expand.grid(
  week = 1:24,
  user_num = 1:30,
  KEEP.OUT.ATTRS = FALSE
)

n <- nrow(bookings)

bookings$user_id <- sprintf(
  "U%03d", bookings$user_num
)
bookings$booking_id <- sprintf(
  "B%02d_%03d", bookings$week, bookings$user_num
)

bookings$distance_km <- round(
  1
  + 0.35 * (bookings$user_num %% 8)
  + 0.20 * (bookings$week %% 5)
  + runif(n),
  2
)

bookings$is_peak <- as.integer(
  (bookings$user_num + 2*bookings$week) %% 4 == 0
)

bookings$channel <- ifelse(
  bookings$user_num %% 3 == 0,
  "App", "Web"
)

bookings$tier <- ifelse(
  (bookings$user_num + bookings$week) %% 5 == 0,
  "Express", "Standard"
)

user_effect <- (
  0.7 * ((bookings$user_num %% 6) - 2.5)
)

drift <- ifelse(bookings$week >= 21, 3, 0)

bookings$cost_kvnd <- (
  15
  + 2.5 * bookings$distance_km
  + 4 * bookings$is_peak
  + 5 * (bookings$tier == "Express")
  + 0.5 * (bookings$channel == "App")
  + user_effect
  + rnorm(n, mean = 0, sd = 2)
  + drift
)

stopifnot(
  nrow(bookings) == 720,
  anyDuplicated(bookings$booking_id) == 0,
  length(unique(bookings$user_id)) == 30,
  all(is.finite(bookings$cost_kvnd)),
  all(bookings$cost_kvnd > 0)
)

train <- subset(bookings, week <= 16)
validation <- subset(bookings, week >= 17 & week <= 20)
test <- subset(bookings, week >= 21 & week <= 24)

stopifnot(
  nrow(train) == 480,
  nrow(validation) == 120,
  nrow(test) == 120,
  max(train$week) < min(validation$week),
  max(validation$week) < min(test$week)
)
~~~

### 14.2. Chọn mô hình trên validation theo MAE

Để chạy độc lập bằng base R, ta so:

- Baseline mean của train.
- Linear regression với distance, peak, channel, tier.
- Linear regression bổ sung thành phần bình phương của distance.

Đây là **tập ứng viên khác Python** (R dùng quadratic thay cho Random Forest) nhưng quy tắc đánh giá như nhau.

~~~r
metrics <- function(actual, predicted) {
  stopifnot(
    length(actual) == length(predicted),
    all(is.finite(actual)),
    all(is.finite(predicted))
  )

  error <- predicted - actual
  sst <- sum((actual - mean(actual))^2)

  c(
    MAE = mean(abs(error)),
    RMSE = sqrt(mean(error^2)),
    R2 = if (sst > 0) {
      1 - sum(error^2)/sst
    } else {
      NA_real_
    },
    Bias = mean(error)
  )
}

formula_linear <- (
  cost_kvnd ~ distance_km + is_peak + channel + tier
)

formula_quadratic <- (
  cost_kvnd ~ distance_km + I(distance_km^2)
    + is_peak + channel + tier
)

linear_fit <- lm(formula_linear, data = train)
quadratic_fit <- lm(formula_quadratic, data = train)

pred_baseline <- rep(
  mean(train$cost_kvnd),
  nrow(validation)
)

pred_linear <- predict(
  linear_fit, newdata = validation
)
pred_quadratic <- predict(
  quadratic_fit, newdata = validation
)

val_scores <- rbind(
  baseline = metrics(validation$cost_kvnd, pred_baseline),
  linear = metrics(validation$cost_kvnd, pred_linear),
  quadratic = metrics(validation$cost_kvnd, pred_quadratic)
)

print(val_scores)

# Chỉ dùng MAE validation để chọn.
best_name <- rownames(val_scores)[
  which.min(val_scores[, "MAE"])
]

cat("Selected on validation:", best_name, "\n")
~~~

Đừng chọn mô hình chỉ vì nó có **\(R^2\) train cao**. Khi thêm \(distance^2\), \(R^2\) trên train với intercept không thể giảm nếu OLS được giải cùng dữ liệu, nhưng **MAE ngoài mẫu vẫn có thể kém** vì tăng độ phức tạp, nhiễu và drift.

### 14.3. Refit và chấm test đúng một lần

~~~r
history <- subset(bookings, week <= 20)

if (best_name == "baseline") {
  test_pred <- rep(
    mean(history$cost_kvnd),
    nrow(test)
  )
} else {
  best_formula <- if (best_name == "linear") {
    formula_linear
  } else {
    formula_quadratic
  }

  final_fit <- lm(
    best_formula,
    data = history
  )

  test_pred <- predict(
    final_fit,
    newdata = test
  )
}

baseline_test_pred <- rep(
  mean(history$cost_kvnd),
  nrow(test)
)

cat("Selected:", best_name, "\n")
print(metrics(test$cost_kvnd, test_pred))
cat("Refit baseline on same test:\n")
print(metrics(test$cost_kvnd, baseline_test_pred))
~~~

**R và Python đều phải tuân thủ cùng nguyên tắc:** lựa chọn theo **validation**, refit theo lịch sử được phép dùng, rồi chỉ **báo cáo test**. Không sửa công thức sau khi thấy test và vẫn gọi đây là kết quả test cuối độc lập.

### 14.4. Chẩn đoán phân khúc trong R

~~~r
test$prediction_kvnd <- as.numeric(test_pred)

test$abs_error_kvnd <- abs(
  test$cost_kvnd - test$prediction_kvnd
)

test$signed_error_kvnd <- (
  test$prediction_kvnd - test$cost_kvnd
)

print(aggregate(
  abs_error_kvnd ~ week,
  data = test,
  FUN = mean
))

print(aggregate(
  abs_error_kvnd ~ channel,
  data = test,
  FUN = mean
))

print(aggregate(
  signed_error_kvnd ~ tier,
  data = test,
  FUN = mean
))
~~~

Cần xem **cỡ nhóm** bên cạnh lỗi trung bình, và xem lỗi thay đổi như thế nào theo thời gian. Không đánh giá toàn bộ chất lượng bằng một con số \(R^2\) chung duy nhất.

## 15. Chọn mô hình sau khi xem nhiều metric: quy tắc quyết định

Để một người khác có thể tái lập, quy trình chọn nên là một **quy tắc đã viết trước**, không phải “chọn model thấy đẹp nhất”.

Một ví dụ quy tắc quyết định hợp lý cho dữ liệu **cost_kvnd**:

1. **Metric chính:** MAE trên validation **tuần 17–20**, đo bằng nghìn VND/booking.
2. **Baseline:** ít nhất giảm MAE so với dự báo train mean; nếu không, không tự nhận mô hình mới có giá trị.
3. **Guardrail lỗi lớn:** xem RMSE, P90 absolute error và lỗi tối đa; nếu một mô hình có MAE thấp nhưng lỗi phần đuôi vượt ngưỡng vận hành đã chốt, cân nhắc loại.
4. **Guardrail sai lệch:** báo bias có dấu để phát hiện mô hình thường xuyên dự báo thấp hơn chi phí thật.
5. **Ổn định:** xem kết quả theo tuần và theo kênh/tier; chênh lệch lớn cần lý giải.
6. **Chi phí vận hành mô hình:** độ phức tạp, khả năng giải thích, latency, chi phí duy trì, kiểm soát drift và khả năng rollback.
7. **Test cuối:** sau khi lựa chọn, refit và đánh giá test khóa trước; không chọn lại bằng test.

**Nếu doanh nghiệp không có ngưỡng guardrail thật**, không được tự gán một con số như “P90 phải dưới 3 nghìn VND” rồi trình bày như quy định đã phê duyệt. Có thể đặt ngưỡng giả định để mô phỏng quyết định, nhưng phải ghi rõ là giả định.

### 15.1. Khi các mô hình gần ngang nhau

Giả sử validation cho:

- Linear MAE = 2,10 nghìn VND.
- Random Forest MAE = 2,08 nghìn VND.

Chênh lệch **0,02 nghìn VND = 20 VND/booking** có thể quá nhỏ so với bất định đánh giá, chi phí bảo trì hoặc độ trễ dự báo. Không tự tuyên bố Random Forest thắng có ý nghĩa thực tiễn chỉ vì con số thấp hơn 0,02.

Có thể chọn mô hình đơn giản hơn nếu sai số không khác đáng kể theo ngưỡng nghiệp vụ và kết quả ổn định. Nếu quyết định lớn, cần đánh giá qua **nhiều cửa sổ thời gian độc lập hơn và kiểm tra độ bất định**.

### 15.2. Dữ liệu mẫu nhiều chưa chắc test đáng tin

Số dòng test lớn không sửa được:

- Chọn sai quần thể.
- Censoring do booking chưa đóng sổ.
- Leakage.
- Cơ cấu người dùng/khu vực mới khác biệt.
- Label hoặc chính sách chi phí thay đổi.
- Phụ thuộc theo user_id/cửa hàng.

**Test đáng tin phải phản ánh câu hỏi triển khai**, không chỉ có nhiều dòng.

## 16. Những lỗi phổ biến khi chọn hồi quy

| Lỗi | Vì sao gây sai | Cách làm đúng |
| --- | --- | --- |
| Chọn model có **\(R^2\) train cao nhất** | Dễ overfit, không đo khả năng tổng quát | Chọn trên validation phù hợp |
| Nói \(R^2=0,90\) là **90% dự báo đúng** | \(R^2\) là tỷ lệ giảm SSE so với SST | Giải thích đúng định nghĩa và báo MAE/RMSE |
| So \(R^2\) giữa **hai target hoặc hai test khác nhau** | SST và đơn vị thay đổi | So trên cùng tập chấm/target hoặc giải thích khác biệt |
| Nói R² cao hơn nhưng RMSE cao hơn trên **cùng test** | Mâu thuẫn với \(R^2=1-SSE/SST\) | Kiểm tra có thật cùng dòng, n và metric không |
| Bỏ qua baseline | Không biết model cải thiện gì | Chạy mean/rule-based baseline |
| Dùng test để chọn hyperparameter | Test không còn độc lập | Dùng validation hoặc nested CV |
| Random split dữ liệu theo tuần để dự báo tuần tương lai | Có look-ahead và drift bị che | Dùng temporal holdout |
| Để cùng user_id cả train và test trong bài toán **người dùng mới** | Leakage tương quan người dùng | Group split theo user_id |
| GroupKFold rồi tuyên bố đã giải quyết time leakage | GroupKFold không buộc train trước validation | Cần thiết kế theo cả nhóm và thời gian |
| Fit imputer/scaler trên toàn bảng trước chia | Dùng thông tin từ validation/test | Đặt bước biến đổi trong Pipeline |
| Dùng chi phí hóa đơn cuối cùng làm feature để dự báo chi phí cuối | Target leakage | Chỉ dùng snapshot trước t0 |
| Dùng biến đích chưa trưởng thành và gán 0 | Maturity/censoring bias | Xác định cửa sổ đủ theo dõi |
| Chỉ báo MAE gộp | Nhóm đuôi/cao điểm có thể thất bại | Báo theo tuần, kênh, tier, mức phí |
| Chỉ báo bias ≈0 | Lỗi dương âm triệt tiêu | Báo cả MAE/RMSE và phân vị lỗi |
| Dùng MAPE khi target bằng 0 | Chia 0 hoặc cực lớn | Chọn MAE/metric phù hợp |
| Coi \(R^2\) cao là hệ số có ý nghĩa nhân quả | Prediction khác causal inference | Xác định can thiệp và thiết kế riêng |
| So kết quả RF/linear khi không cùng feature availability | Không công bằng với vận hành | Chốt điều kiện có feature tại t0 |
| Bootstrap từng booking có user_id lặp | Bỏ qua tương quan theo người | Resample đúng nhóm hoặc dùng phương sai phù hợp |
| Chọn winner từ quá nhiều thử nghiệm cùng validation | Selection bias trên validation | Giới hạn tìm kiếm, dùng backtesting và holdout mới |
| Test tệ rồi sửa model nhưng vẫn báo test cũ là độc lập | Đã dùng test phát triển model | Cần test mới sau vòng sửa |

### 16.1. Bảng kiểm bàn giao cho DATA_ANALYTICS

| Kiểm tra | Câu trả lời tối thiểu |
| --- | --- |
| **Bài toán** | Dự báo cost_kvnd trên booking nào, tại t0 nào? |
| **Target** | Khi nào chi phí chốt, có booking chưa trưởng thành không? |
| **Feature** | Mỗi feature có thực sự biết tại t0? |
| **Grain** | Booking_id duy nhất, user_id có lặp không? |
| **Split** | Train/validation/test chia theo thời gian, người hay cụm? |
| **Baseline** | Mốc nào sẽ bị thay thế trong vận hành? |
| **Metric chính** | MAE, RMSE hay business loss; vì sao? |
| **Guardrail** | Bias, P90 error, nhóm hiếm, latency, chi phí vận hành? |
| **Lựa chọn** | Chọn trên validation theo quy tắc trước khi xem test? |
| **Test** | Có bị dùng để chọn hoặc chỉnh mô hình không? |
| **Drift** | Test theo tuần có ổn định, có phân tích shift không? |
| **Tái lập** | Seed, phiên bản code, snapshot, số dòng và filter có ghi lại? |
| **Giới hạn** | Kết quả là dự báo, có nhầm thành tác động nhân quả không? |

## 17. Bài tập thực hành

Các bài tập sử dụng **dữ liệu hoặc ví dụ được mô tả ngay trong bài**. Ví dụ bốn dòng ở mục 3 là **tình huống riêng**; không được cộng với bộ 720 booking của mục 5.

### Bài 1 — Tính metric bằng tay

Cho test có target [10,20,30,40], dự báo A [12,22,32,42], dự báo B [10,20,30,46].

1. Tính MAE và RMSE của từng mô hình.
2. Với SST=500, tính \(R^2\) của A và B.
3. Nếu KPI chính là MAE, nên chọn mô hình nào?
4. Nếu mục tiêu tránh sai số lớn hơn 4 nghìn VND, điều gì thay đổi?

### Bài 2 — R² và RMSE có thể xếp hạng ngược không?

Hai mô hình dự báo cùng 100 booking ở cùng một test, cùng target, R² của A lớn hơn B. Một báo cáo lại ghi RMSE A lớn hơn RMSE B.

Theo công thức, mâu thuẫn ở đâu? Hãy nêu ít nhất ba khả năng lỗi tính hoặc đối chiếu.

### Bài 3 — R² âm

Một tập test có SST=100 và mô hình có SSE=160.

1. Tính \(R^2\).
2. Có phải phần mềm chắc chắn chạy sai không?
3. Vì sao baseline fit bằng train mean có thể cho R² âm trên test khi mean target đã dịch chuyển?

### Bài 4 — Train, validation, test

Một dự án có 24 tuần booking. Hãy chia thành train 1–16, validation 17–20, test 21–24.

1. Mỗi tập có bao nhiêu booking nếu có 30 booking/tuần?
2. Dùng tập nào để chọn giữa linear và random forest?
3. Sau khi thấy test, có được thay mô hình rồi vẫn dùng test cũ làm đánh giá độc lập?

### Bài 5 — R² cao nhưng chất lượng sản phẩm kém

Một mô hình có \(R^2=0,95\) trên train, test MAE 8 nghìn VND/booking, còn baseline trên cùng test MAE 5 nghìn VND.

Nên viết kết luận gì? Có lý do nào để triển khai chỉ vì train \(R^2\) cao?

### Bài 6 — Leakage sau khi đóng booking

Một người đưa vào feature **final_invoice_kvnd** chỉ có sau khi đóng sổ để dự báo **cost_kvnd tại t0**. Trong test random split, R² lên 0,999.

Tại sao điểm số này chưa chứng minh mô hình triển khai được? Hãy đề xuất cách kiểm tra thời điểm sẵn có của feature.

### Bài 7 — Người dùng lặp và GroupKFold

Trong bộ 720 booking có 30 user_id, mỗi người có 24 booking.

1. Vì sao 720 không phải 720 người độc lập?
2. Nếu triển khai cho user_id chưa từng gặp, nên tách như thế nào?
3. Nếu mục tiêu là tuần 25 của cùng nhóm user hiện hữu, cần kiểm tra điều gì?
4. GroupKFold tự bảo đảm không thấy dữ liệu tuần tương lai không?

### Bài 8 — Backtesting theo thời gian

Tạo ba fold có train kết thúc tuần 6, 9, 12 và validation tương ứng tuần 7–8, 10–11, 13–14.

Giải thích vì sao một random KFold trộn các tuần không đo đúng cùng mục tiêu. Các fold này có độc lập hoàn toàn không?

### Bài 9 — Bias và MAE

Một mô hình có các signed errors (pred−actual) là [−10,+10].

1. Bias bằng bao nhiêu?
2. MAE bằng bao nhiêu?
3. Có thể kết luận dự báo chính xác vì bias=0 không?

### Bài 10 — Phân khúc và rủi ro đuôi

Test gộp có MAE 2 nghìn VND, nhưng trên tier Express chỉ có 5 booking và MAE 12 nghìn VND.

Nên báo cáo thế nào? Có thể khẳng định mô hình luôn tệ trên Express chỉ từ 5 dòng không? Cần thu thập hoặc kiểm tra gì thêm?

### Bài 11 — Chọn metric theo quyết định

Một đội vận hành coi thiếu dự báo chi phí gấp đôi quan trọng hơn dư dự báo. Hãy đề xuất một hàm mất mát và cách dùng để chọn mô hình.

Có được tính hàm mất mát trên test rồi đổi tiêu chí chọn winner mà vẫn gọi đánh giá cuối độc lập không?

### Bài 12 — Bootstrap khi có user_id lặp

Có 120 booking test nhưng chỉ 30 user_id.

1. Vì sao bootstrap iid từng booking có thể đánh giá quá thấp bất định?
2. Bootstrap theo user_id giúp giữ cấu trúc nào?
3. Có bảo đảm mô tả được drift của tuần 25–28 từ test tuần 21–24 không?

### Bài 13 — Python end-to-end

Tự viết Python hoặc dùng các khối code của mục 5–8 để:

1. Tạo đúng 720 booking, kiểm tra booking_id duy nhất và 30 user_id.
2. Khóa split 480/120/120 theo tuần.
3. Fit mean baseline, LinearRegression, RandomForestRegressor.
4. Chọn winner bằng validation MAE và in toàn bộ metric.
5. Refit trên tuần 1–20 rồi đánh giá tuần 21–24 đúng một lần.

### Bài 14 — R end-to-end

Dùng base R ở mục 14:

1. Fit baseline, linear và quadratic.
2. So sánh MAE/RMSE/R² của validation.
3. Chọn theo MAE validation.
4. Refit trên tuần 1–20 và đánh giá trên tuần 21–24.

Vì sao không nên cố ép R và Python có cùng dãy random noise dù seed được đặt giống nhau?

### Bài 15 — Viết khuyến nghị kinh doanh

Một nhóm báo:

> “Mô hình mới có train R² 0,97. Chúng ta nên triển khai ngay.”

Hãy viết lại 4–6 câu để chỉ rõ thông tin còn thiếu: baseline, thời điểm dự báo, validation/test, metric chính, sai số theo phân khúc, drift và cách xác nhận trước khi triển khai.

### Gợi ý tự đối chiếu

1. **Bài 1:** A có MAE **2**, RMSE **2**, \(R^2=1-16/500=0,968\). B có MAE **1,5**, RMSE **3**, \(R^2=1-36/500=0,928\). Chọn **B nếu chỉ tối ưu MAE**; nhưng B có lỗi lớn nhất **6**, vượt ngưỡng 4 nên phải xét guardrail/ưu tiên A.
2. **Bài 2:** Trên cùng y và n, \(R^2=1-SSE/SST\), \(RMSE=\sqrt{SSE/n}\); thứ tự không thể ngược. Có thể đã chấm khác các dòng, dùng target khác/biến đổi log chưa chuyển về, dùng trọng số hoặc công thức metric khác nhau, hoặc ghi nhầm số.
3. **Bài 3:** \(R^2=1-160/100=\boxed{-0,6}\). Đây là kết quả hợp lệ khi mô hình có SSE tệ hơn trung bình target **của test**. Baseline dự báo mean **của train**, không nhất thiết bằng mean test nếu có drift.
4. **Bài 4:** Train **480**, validation **120**, test **120**. Chọn trên **validation**; test chỉ dùng cho đánh giá sau lựa chọn. Sửa sau khi nhìn test nghĩa là test cũ đã trở thành dữ liệu phát triển; cần test mới.
5. **Bài 5:** Mô hình mới **kém baseline theo MAE trên test**. Train R² cao không đủ chứng minh giá trị; cần tìm nguyên nhân shift/leakage/overfit và cải thiện trên dữ liệu phát triển, sau đó đánh giá độc lập mới.
6. **Bài 6:** final_invoice_kvnd xuất hiện sau t0, là **target leakage**. Cần tài liệu availability_time, snapshot ở t0, kiểm tra pipeline feature store và loại mọi feature hình thành sau mốc dự báo.
7. **Bài 7:** Một người có 24 dòng nên có phụ thuộc theo user_id; với user mới dùng **group holdout theo user_id**; với tuần mới dùng **time holdout** và chỉ feature có ở t0. GroupKFold **không tự đảm bảo train trước validation**.
8. **Bài 8:** Rolling-origin giữ đúng hướng thời gian, còn random KFold có thể học tương lai để “dự báo” quá khứ. Các fold dùng lịch sử train lồng nhau nên **không độc lập hoàn toàn**.
9. **Bài 9:** Bias = \((-10+10)/2=0\), MAE \(=(10+10)/2=10\). Bias 0 chỉ nghĩa lỗi có dấu triệt tiêu.
10. **Bài 10:** Báo MAE gộp **2**, nhóm Express **12** với **n=5**, chênh lệch lớn nhưng rất bất định. Kiểm tra ngoại lệ, sai đơn vị, cơ cấu và lấy thêm mẫu theo tier; không suy rộng chắc chắn từ 5 dòng.
11. **Bài 11:** Một hàm là \(Loss=2\max(actual-pred,0)+\max(pred-actual,0)\), tính trung bình trên validation. Tiêu chí chọn phải chốt **trước test**; không đổi trên test rồi gọi test độc lập.
12. **Bài 12:** Quan sát cùng user có thể tương quan; resampling theo user giữ cả nhóm booking của một người. Nó **không tự bao phủ biến thiên theo thời gian hoặc cú drift chưa quan sát**, nhất là test chỉ bốn tuần.
13. **Bài 13:** Các kiểm tra chính: **720 booking**, **30 user_id**, split **480/120/120**. Winner là model có MAE validation thấp nhất **trong kết quả chương trình chạy**, không cần đoán trước. Refit và chỉ chấm test cuối một lần.
14. **Bài 14:** Chọn từ baseline/linear/quadratic theo **MAE của validation**, refit trên lịch sử tới tuần 20 rồi chấm tuần 21–24. R và Python có **bộ sinh số ngẫu nhiên khác**, nên chỉ so quy trình và logic chứ không đòi metric khớp tuyệt đối.
15. **Bài 15:** Ví dụ: “Train \(R^2=0,97\) cho thấy mô hình khớp dữ liệu đã dùng để fit nhưng chưa chứng minh khả năng triển khai. Cần định nghĩa cost_kvnd và feature sẵn có tại t0, so MAE/RMSE với baseline trên validation theo thời gian, và giữ một test tương lai khóa trước. Cần báo bias, lỗi lớn và MAE theo tier, channel, tuần cũng như phân tích drift. Sau khi chọn mô hình trên validation, refit hợp lệ và chấm test một lần trước khi quyết định triển khai hoặc chạy thử có kiểm soát.”

## Kết luận

**Đánh giá mô hình ngoài mẫu là kiểm tra khả năng giải quyết đúng bài toán triển khai, không phải thi xem ai có \(R^2\) cao nhất.** Trên cùng một tập đánh giá, \(R^2\) và RMSE phản ánh cùng tổng bình phương sai số, nhưng **MAE và tổn thất kinh doanh có thể chọn mô hình khác**. Một \(R^2\) train cao có thể che giấu overfitting, leakage, phụ thuộc theo user_id và thay đổi phân phối theo thời gian.

Trong DATA_ANALYTICS, quy trình đáng tin là: **chốt estimand và metric nghiệp vụ → xác định thời điểm feature có sẵn → chia train/validation/test đúng cách → so baseline và nhiều ứng viên trên validation → kiểm tra theo phân khúc và thời gian → refit hợp lệ → chấm test cuối độc lập → báo bất định và giới hạn**. Dùng Python hoặc R để tái lập từng bước, giữ rõ đơn vị nghìn VND/booking và quần thể mục tiêu. Chỉ với những kiểm tra đó, kết quả hồi quy mới đủ bối cảnh để trở thành **khuyến nghị kinh doanh có căn cứ**.
