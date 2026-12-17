# Linear regression và diễn giải hệ số theo bối cảnh

## Mục tiêu học tập

Trong chương **Hồi quy cho phân tích** của module **DATA_ANALYTICS**, người phân tích thường không chỉ muốn biết “phí trung bình là bao nhiêu” mà còn muốn trả lời: **“Khi khoảng cách tăng một kilômét, phí dịch vụ thay đổi như thế nào nếu những yếu tố khác giữ nguyên?”**; **“Giờ cao điểm có liên hệ với phí cao hơn không?”**; hoặc **“Hệ số của App so với Web thực sự có ý nghĩa gì?”**

**Linear regression (hồi quy tuyến tính)** là một công cụ diễn đạt và ước lượng **mối liên hệ có điều kiện** giữa một biến kết quả định lượng và một hoặc nhiều biến giải thích. Nó cũng có thể phục vụ dự báo. Nhưng một hệ số hồi quy chỉ có nghĩa khi được đọc cùng **đơn vị, nhóm tham chiếu, miền dữ liệu, biến đang kiểm soát, giả định thống kê và bối cảnh kinh doanh**.

Bài học giúp bạn:

1. Xác định **outcome, predictor, đơn vị quan sát, estimand** và phạm vi kết luận trước khi chạy hồi quy.
2. Hiểu mô hình **simple linear regression** và **multiple linear regression**, cách ước lượng bằng **ordinary least squares (OLS)**, fitted value và residual.
3. Diễn giải **intercept, hệ số biến liên tục, biến giả, nhóm tham chiếu, biến được center và interaction** theo đúng đơn vị nghiệp vụ.
4. Phân biệt **liên hệ có điều kiện**, **dự báo**, **kiểm định hệ số** và **tác động nhân quả**.
5. Kiểm tra **độ phù hợp dạng hàm, sai số, ngoại lệ, heteroskedasticity, multicollinearity, phụ thuộc quan sát và data leakage**.
6. Dùng Python hoặc R để tái tạo một bộ dữ liệu giả lập, ước lượng hệ số, dự báo, tạo khoảng bất định và phân tích độ nhạy.
7. Viết một báo cáo từ hệ số hồi quy thành **khuyến nghị kinh doanh có căn cứ**, tránh xem một p-value nhỏ như chỉ thị triển khai tự động.

> **Lưu ý về dữ liệu:** Toàn bộ tình huống và con số trong bài là **giả lập để học tập**. Các hệ số được cài vào công thức sinh dữ liệu để người học kiểm tra bằng tay; **không phải** hệ số đã ước lượng từ vận hành thực tế. Những p-value hoặc khoảng tin cậy tính từ bộ dữ liệu tự tạo chỉ minh họa thao tác, **không phải chứng cứ khoa học về một sản phẩm thực**.

## 1. Câu hỏi kinh doanh và hợp đồng dữ liệu

Giả sử một nền tảng cho thuê muốn khám phá:

> “Phí dịch vụ của một booking hoàn tất có liên hệ với khoảng cách, khung giờ cao điểm và kênh App/Web như thế nào?”

Để có một mô hình rõ nghĩa, trước hết cần xác định:

| Trường | Định nghĩa trong bài |
| --- | --- |
| **Đơn vị quan sát** | Một **booking hoàn tất**; mỗi booking do một user_id riêng biệt tạo trong ví dụ giả lập |
| **Biến kết quả Y** | **fee_kvnd**: phí dịch vụ trên một booking, tính bằng **nghìn VND/booking** |
| **distance_km** | Khoảng cách của booking, tính bằng km; mô hình minh họa chỉ có **1, 2, 3 và 4 km** |
| **is_peak** | Bằng **1** nếu booking thuộc giờ cao điểm theo quy tắc đã chốt; ngược lại bằng **0** |
| **channel** | Kênh được ghi nhận cho booking: **Web** hoặc **App** |
| **is_app** | Biến giả: **1 nếu App**, **0 nếu Web** |
| **Quần thể mục tiêu** | Booking hoàn tất đủ điều kiện trong cùng điều kiện vận hành, không tự mở rộng sang mọi lượt truy cập |
| **Loại kết luận trước mắt** | **Mối liên hệ mô tả có điều kiện**, chưa phải tác động nhân quả |

**Chốt đơn vị trước khi chốt công thức.** Vì dữ liệu trong bài chỉ chứa booking đã hoàn tất, mô hình ước lượng **phí trên booking hoàn tất**, không phải tỷ lệ chuyển đổi của người dùng, doanh thu trên mọi user_id, hay phí trung bình của các đơn bị hủy.

Nếu trong dữ liệu thật một người có nhiều booking, các dòng có thể **phụ thuộc trong user_id**; phải xem lại thiết kế sai số chuẩn và việc chia train/test theo người.

### 1.1. Bộ dữ liệu giả lập cân bằng có thể đối soát

Ta tạo một thí nghiệm giảng dạy gồm **32 booking** bằng cách kết hợp:

- Bốn mức khoảng cách: **1, 2, 3, 4 km**.
- Hai trạng thái **is_peak = 0 hoặc 1**.
- Hai kênh **Web hoặc App**.
- Mỗi tổ hợp có **hai booking**, với nhiễu minh họa **−1** và **+1 nghìn VND**.

Số quan sát:

\[
N=4\times2\times2\times2=\boxed{32}.
\]

Phí của booking giả lập được tạo bằng quy tắc:

\[
\boxed{
Y=10+3\,distance_{km}
+5\,is\_peak-2\,is\_app+\varepsilon
}
\]

trong đó \(\varepsilon\) của hai booking trong cùng một tổ hợp lần lượt là **−1** và **+1 nghìn VND**.

**Giải thích từng số theo công thức sinh dữ liệu (chưa phải kết quả suy luận):**

- **10**: phí nền theo công thức ở khoảng cách 0 km, ngoài cao điểm, Web.
- **3**: mỗi km cộng **3 nghìn VND**.
- **5**: giờ cao điểm cộng **5 nghìn VND**.
- **−2**: App thấp hơn Web **2 nghìn VND** trong công thức khi cùng khoảng cách và cùng trạng thái cao điểm.
- **±1**: sai lệch của từng booking quanh giá trị mô hình.

Dữ liệu minh họa có **giá trị phí từ 10 đến 28 nghìn VND**, trung bình **19 nghìn VND**. Khoảng cách 0 km không xuất hiện trong dữ liệu; điều này sẽ quan trọng khi diễn giải intercept.

### 1.2. Một vài dòng để kiểm tra thủ công

| Khoảng cách | is_peak | Kênh | Phí nền theo công thức | Hai phí quan sát giả lập |
| ---: | ---: | --- | ---: | --- |
| 1 km | 0 | Web | \(10+3=13\) | **12; 14** |
| 1 km | 0 | App | \(10+3-2=11\) | **10; 12** |
| 2 km | 1 | Web | \(10+6+5=21\) | **20; 22** |
| 2 km | 1 | App | \(10+6+5-2=19\) | **18; 20** |
| 3 km | 1 | App | \(10+9+5-2=22\) | **21; 23** |
| 4 km | 1 | Web | \(10+12+5=27\) | **26; 28** |

Chênh lệch quan sát trong những cặp điều kiện giống nhau giúp học cách hiểu hệ số, **không chứng minh rằng chính kênh, khoảng cách hoặc giờ cao điểm đã gây ra mọi khác biệt trong đời thực**.

### 1.3. Tạo dữ liệu bằng Python

Khối code này độc lập và tạo đủ 32 dòng. Mọi code Python ở các mục tiếp theo có thể sử dụng lại DataFrame **bookings**.

~~~python
import numpy as np
import pandas as pd

rows = []

for distance_km in [1.0, 2.0, 3.0, 4.0]:
    for is_peak in [0, 1]:
        for channel in ["Web", "App"]:
            is_app = int(channel == "App")

            for replicate, epsilon in enumerate([-1.0, 1.0], start=1):
                fee_kvnd = (
                    10
                    + 3 * distance_km
                    + 5 * is_peak
                    - 2 * is_app
                    + epsilon
                )

                rows.append({
                    "booking_id": f"B{len(rows)+1:03d}",
                    "user_id": f"U{len(rows)+1:03d}",
                    "distance_km": distance_km,
                    "is_peak": is_peak,
                    "channel": channel,
                    "is_app": is_app,
                    "replicate": replicate,
                    "fee_kvnd": fee_kvnd,
                })

bookings = pd.DataFrame(rows)

assert len(bookings) == 32
assert bookings["booking_id"].is_unique
assert bookings["user_id"].is_unique
assert bookings["distance_km"].between(1, 4).all()
assert bookings["fee_kvnd"].between(10, 28).all()
assert np.isclose(bookings["fee_kvnd"].mean(), 19)
assert set(bookings["channel"]) == {"Web", "App"}

print(bookings.head(8))
print(bookings.groupby(["channel", "is_peak"])["fee_kvnd"].agg(
    ["count", "mean", "min", "max"]
))
~~~

**Vì sao đưa user_id vào dù mô hình dùng booking?** Để người học luôn kiểm tra đơn vị và khả năng lặp người dùng trong dữ liệu thật. Trong dữ liệu giả lập này, booking_id và user_id đều duy nhất; **không được mặc định điều đó đúng với dữ liệu sản xuất**.

## 2. Từ mô hình tuyến tính đơn đến mô hình nhiều biến

### 2.1. Simple linear regression

Một mô hình tuyến tính đơn có một predictor:

\[
Y_i=\beta_0+\beta_1X_i+\varepsilon_i.
\]

Đây là mô hình của **kỳ vọng có điều kiện**:

\[
E[Y\mid X=x]=\beta_0+\beta_1x
\]

nếu giả định \(E[\varepsilon\mid X]=0\) phù hợp.

- \(\beta_0\): **intercept**, mức kỳ vọng của Y khi X=0.
- \(\beta_1\): hệ số góc, chênh lệch kỳ vọng của Y khi X tăng **1 đơn vị**, nếu quan hệ tuyến tính trong miền xem xét.
- \(\varepsilon_i\): phần biến động không được giải thích bằng mô hình tuyến tính.

Trong bài, nếu chỉ dùng distance_km:

\[
fee_{kvnd}=\beta_0+\beta_1\,distance_{km}+\varepsilon.
\]

Một hồi quy đơn như vậy mô tả liên hệ **chưa điều chỉnh cho is_peak hoặc channel**.

### 2.2. Multiple linear regression

Khi cần so sánh các booking có **cùng khoảng cách, cùng trạng thái cao điểm và khác kênh**, dùng mô hình nhiều biến:

\[
Y_i=
\beta_0
+\beta_1d_i
+\beta_2h_i
+\beta_3a_i
+\varepsilon_i.
\]

Với:

- \(d_i=distance\_km\).
- \(h_i=is\_peak\in\{0,1\}\).
- \(a_i=is\_app\in\{0,1\}\).

Trong cách đọc hệ số của mô hình cộng tuyến tính:

\[
E[Y\mid d,h,a]
=\beta_0+\beta_1d+\beta_2h+\beta_3a.
\]

**Một hệ số mô tả mức chênh lệch có điều kiện khi các predictor khác giữ cố định trong mô hình.**

Ví dụ, với cùng khoảng cách d và cùng is_peak h:

\[
E[Y\mid d,h,App]-E[Y\mid d,h,Web]=\beta_3.
\]

Khác với việc chỉ trừ **hai trung bình thô** của App và Web khi các nhóm có cơ cấu khác nhau.

### 2.3. “Tuyến tính” nghĩa là tuyến tính theo hệ số

Một mô hình có thành phần bình phương vẫn là **linear regression theo tham số** nếu hệ số xuất hiện tuyến tính:

\[
Y_i=\beta_0+\beta_1X_i+\beta_2X_i^2+\varepsilon_i.
\]

Ngược lại, mô hình:

\[
Y_i=\beta_0e^{\beta_1X_i}+\varepsilon_i
\]

không còn tuyến tính theo \(\beta_1\) theo cách OLS thông thường, dù đồ thị có thể được làm thẳng bằng một phép biến đổi trong những điều kiện nhất định.

Không nên giải thích tên “linear” là **mọi quan hệ đều bắt buộc là đường thẳng trên biểu đồ gốc**. Cần phân biệt cách **thiết kế các predictor** với việc **ước lượng hệ số**.

## 3. Ordinary least squares (OLS) đang tối ưu điều gì?

Với mô hình có dự báo tuyến tính:

\[
\hat Y_i=\hat\beta_0+
\hat\beta_1d_i+\hat\beta_2h_i+\hat\beta_3a_i,
\]

**residual (phần dư)** của một dòng là:

\[
e_i=Y_i-\hat Y_i.
\]

**OLS** chọn các hệ số để làm nhỏ nhất **tổng bình phương phần dư**:

\[
\boxed{
\hat{\boldsymbol\beta}
=\arg\min_{\boldsymbol\beta}
\sum_{i=1}^{n}(Y_i-X_i^\top\boldsymbol\beta)^2
}.
\]

Ở ký hiệu ma trận, nếu X có **hạng cột đầy đủ**:

\[
\hat{\boldsymbol\beta}=(X^\top X)^{-1}X^\top y.
\]

Trong triển khai thực tế, phần mềm thường dùng các phương pháp số ổn định hơn việc tự tính nghịch đảo \(X^\top X\) trực tiếp.

### 3.1. Vì sao bình phương residual?

- Residual dương và âm không triệt tiêu nhau một cách tùy ý.
- Sai số lớn bị phạt **mạnh hơn** vì bị bình phương.
- Bài toán có lời giải đóng trong điều kiện ma trận thiết kế phù hợp.

Đổi lại, **OLS nhạy với các quan sát có residual lớn**. Một booking có phí bị nhập nhầm **250.000 nghìn VND thay vì 250 nghìn VND** có thể ảnh hưởng mạnh tới hệ số. Phải kiểm tra dữ liệu và đơn vị trước khi chạy, không xóa mọi giá trị lớn một cách máy móc.

### 3.2. Fitted value và residual khác gì?

Ở một booking **3 km, cao điểm, App**, công thức sinh dữ liệu dự báo:

\[
\hat Y=10+3(3)+5(1)-2(1)
=\boxed{22\text{ nghìn VND}}.
\]

Hai booking cùng tổ hợp này trong bộ giả lập có Y là **21** và **23** nghìn VND, nên residual lần lượt:

\[
e_1=21-22=-1,\qquad e_2=23-22=+1.
\]

Một mô hình không cần dự báo đúng từng dòng để diễn đạt tốt trung bình có điều kiện.

### 3.3. Tính đối soát cho toàn bộ 32 booking

Vì bộ dữ liệu cân bằng và từng tổ hợp có residual **−1/+1**, các residual triệt tiêu trong từng tổ hợp predictor. Hồi quy OLS đủ ba predictor khôi phục đúng hệ số được cài vào:

\[
\hat\beta_0=10,\qquad
\hat\beta_1=3,\qquad
\hat\beta_2=5,\qquad
\hat\beta_3=-2.
\]

Một vài con số đối soát:

| Đại lượng | Giá trị |
| --- | ---: |
| Số quan sát n | **32** |
| Số tham số gồm intercept | **4** |
| Bậc tự do residual | **32−4=28** |
| Trung bình Y | **19 nghìn VND** |
| SSE = \(\sum e_i^2\) | **32 (nghìn VND)²** |
| SST = \(\sum(Y_i-\bar Y)^2\) | **624 (nghìn VND)²** |
| \(R^2=1-SSE/SST\) | **≈0,9487** |
| RMSE trên chính 32 dòng, chia n | **1 nghìn VND** |
| Ước lượng SD residual theo OLS, chia df=28 | **≈1,069 nghìn VND** |

**RMSE** tính với mẫu số n và **residual standard error** tính với mẫu số n−p là hai đại lượng khác nhau; không gọi chúng bằng cùng một ký hiệu rồi đối chiếu sai.

## 4. Diễn giải từng hệ số theo bối cảnh kinh doanh

Đây là trọng tâm bài học. Một hệ số không có nghĩa nếu bỏ quên **Y là gì, X đo gì, đơn vị nào và điều kiện giữ cố định là gì**.

Với mô hình đã học:

\[
\widehat{fee}_{kvnd}
=10+3\,distance_{km}
+5\,is\_peak-2\,is\_app.
\]

| Hệ số | Diễn giải chính xác trong mô hình | Không nên nói |
| --- | --- | --- |
| **Intercept = 10** | Phí dự báo **10 nghìn VND/booking** ở Web, không cao điểm và **0 km** | Phí trung bình toàn bộ booking bằng 10 nghìn |
| **distance = +3** | Giữ trạng thái cao điểm và kênh cố định, thêm **1 km** gắn với tăng **3 nghìn VND/booking** trong kỳ vọng mô hình | Mọi booking tăng phí đúng 3 nghìn cho từng km |
| **is_peak = +5** | Cùng khoảng cách và kênh, booking cao điểm có phí kỳ vọng cao hơn **5 nghìn VND** so với ngoài cao điểm | Chỉ cần đưa mọi booking sang giờ cao điểm sẽ tạo thêm 5 nghìn lợi nhuận |
| **is_app = −2** | Cùng khoảng cách và trạng thái cao điểm, App có phí kỳ vọng thấp hơn Web **2 nghìn VND/booking** | App gây ra giảm phí 2 nghìn VND trong một thử nghiệm nhân quả đã được xác nhận |

**“Giữ các biến khác cố định”** là mô tả **phép so sánh trong mô hình**. Trong dữ liệu quan sát, điều đó không mặc nhiên bảo đảm hai nhóm ngoài đời thật giống nhau về các **biến chưa đo**.

### 4.1. Đơn vị của hệ số

Đặt:

\[
Y=\text{nghìn VND/booking},
\qquad
X=\text{km/booking}.
\]

Hệ số slope có đơn vị:

\[
\frac{\text{nghìn VND/booking}}
{\text{km/booking}}
=\boxed{\text{nghìn VND/km}}.
\]

Vậy **\(\hat\beta_1=3\)** nghĩa là tăng **3 nghìn VND trên một km**, không phải 3 VND, 3% hay 3 booking.

**Một lỗi phổ biến:** dữ liệu gốc lưu phí bằng VND nhưng report lại ghi hệ số theo nghìn VND. Khi đổi từ Y = VND sang Y = nghìn VND, **hệ số và intercept chia cho 1.000**, còn tỷ lệ tương đối, \(R^2\) không tự thay đổi vì một phép đổi đơn vị tuyến tính hợp lệ.

### 4.2. Hệ số của một biến liên tục không phụ thuộc điểm bắt đầu — nếu không có interaction

Với \(\hat\beta_1=3\):

\[
\hat Y(d+1,h,a)-\hat Y(d,h,a)=3.
\]

Cụ thể, một booking ngoài cao điểm trên Web:

- **2 km:** \(\hat Y=10+3(2)=16\) nghìn VND.
- **3 km:** \(\hat Y=10+3(3)=19\) nghìn VND.

Mức thay đổi dự báo là **3 nghìn VND**.

Nhưng điều này chỉ hợp lý trong miền dữ liệu mà quan hệ tuyến tính được hỗ trợ. Từ dữ liệu 1–4 km, không được tùy ý ngoại suy kết quả đến **200 km** mà chưa kiểm tra cơ chế phí.

### 4.3. Hệ số nhị phân là so với mốc 0

Với **is_peak=0** làm mốc:

\[
\hat Y(d,1,a)-\hat Y(d,0,a)=5.
\]

Với **is_app=0 tương ứng Web**:

\[
\hat Y(d,h,1)-\hat Y(d,h,0)=-2.
\]

Nếu đổi mã hóa thành **is_web = 1 cho Web**, hệ số cho Web sẽ là **+2 nghìn VND so với App**, còn dự báo cho từng booking không đổi nếu mô hình được mã hóa nhất quán. **Dấu hệ số biến giả phụ thuộc nhóm tham chiếu**, không phải dấu “tốt/xấu” tự nhiên của một nhãn.

### 4.4. Intercept có thể nằm ngoài phạm vi quan sát

Intercept 10 nghìn VND tương ứng Web, ngoài cao điểm, **0 km**. Bộ dữ liệu chỉ có khoảng cách 1–4 km, vì vậy 0 km là **ngoại suy**.

Có thể báo intercept theo đúng nghĩa toán học, nhưng **không dùng mức 10 nghìn để khẳng định phí vận hành thực tế của booking 0 km** nếu không có dữ liệu hay quy tắc nghiệp vụ xác nhận.

## 5. Hồi quy đơn và hồi quy nhiều biến khác nhau ở đâu?

Một mô hình chỉ có distance_km:

\[
Y=\gamma_0+\gamma_1\,distance+\varepsilon
\]

ước lượng một **liên hệ gộp**, có thể bị ảnh hưởng bởi is_peak, channel hoặc các biến chưa đưa vào. Mô hình nhiều biến hỏi về một **liên hệ có điều kiện**:

\[
Y=\beta_0+\beta_1distance+\beta_2is\_peak+\beta_3is\_app+\varepsilon.
\]

### 5.1. Trên bộ 32 dòng đã cân bằng

Vì mọi khoảng cách xuất hiện đều nhau trong từng trạng thái peak và channel, các predictor được thiết kế **cân bằng**. Nếu bỏ is_peak và is_app, hệ số distance **vẫn là +3** trong bộ dữ liệu này; intercept của mô hình đơn thành:

\[
\hat\gamma_0
=\bar Y-\hat\gamma_1\bar d
=19-3(2{,}5)
=\boxed{11{,}5}.
\]

**Hệ số distance giữ nguyên ở đây là kết quả của cách thiết kế dữ liệu giả lập**, không phải quy tắc chung nói rằng thêm biến không làm hệ số thay đổi.

### 5.2. Ví dụ riêng minh họa omitted-variable bias

Xét **bốn booking khác**, độc lập với bộ 32 dòng chính. Giả định phí theo công thức không có noise:

\[
Y=10+3\,distance+5\,is\_peak.
\]

Nhưng giờ cao điểm **có liên hệ với khoảng cách**:

| distance (km) | is_peak | Y (nghìn VND) |
| ---: | ---: | ---: |
| 1 | 0 | 13 |
| 2 | 0 | 16 |
| 3 | 1 | 24 |
| 4 | 1 | 27 |

Nếu hồi quy **chỉ Y theo distance**, hệ số độ dốc thu được là **5 nghìn VND/km**, không phải 3.

Lý do: các booking xa hơn trong bốn dòng này cũng nhiều khả năng cao điểm hơn; phần cộng thêm **5 nghìn VND của is_peak** bị mô hình một biến gán một phần vào distance.

Nếu đưa cả distance và is_peak, mô hình khôi phục công thức **10 + 3×distance + 5×is_peak** trong ví dụ xác định này.

**Kết luận:** hệ số thay đổi khi thêm biến không nhất thiết có nghĩa mô hình cũ “chạy sai”; hai mô hình đang diễn tả **hai liên hệ khác nhau** và có thể chịu **omitted-variable bias** nếu biến bị bỏ liên quan predictor và outcome.

**Cẩn trọng:** bốn dòng được dựng khớp hoàn toàn, **không đủ để biện minh p-value hoặc khoảng tin cậy thực nghiệm**. Mục này chỉ minh họa cơ chế sai lệch do bỏ sót biến.

### 5.3. Có nên thêm càng nhiều biến càng tốt?

Không. Việc chọn biến phụ thuộc **mục tiêu phân tích**:

- **Dự báo:** ưu tiên biến có sẵn trước thời điểm dự báo, cải thiện sai số ngoài mẫu và không tạo leakage.
- **Mô tả có điều kiện:** chọn những biến giúp so sánh đúng phân khúc và quy tắc nghiệp vụ.
- **Suy luận nhân quả:** cần một **sơ đồ/giả định nhân quả** và chiến lược nhận dạng; không tự điều chỉnh mọi biến, đặc biệt biến **sau can thiệp** hoặc **collider**.

Thêm biến hậu quả của chính can thiệp có thể làm sai estimand. Một p-value nhỏ của hệ số điều chỉnh cũng không bảo đảm **không còn confounding**.

## 6. Biến phân loại, nhóm tham chiếu và multicollinearity

### 6.1. Biến giả (dummy) và nhóm cơ sở

Với hai kênh **Web/App**, có thể tạo:

\[
is\_app=
\begin{cases}
1,& App,\\
0,& Web.
\end{cases}
\]

Web là **reference category**. Hệ số is_app là chênh lệch của App so với Web khi giữ những predictor khác không đổi.

Nếu có **ba kênh** Web, App, Partner và một intercept, thường dùng **hai biến giả** với một nhóm làm cơ sở, ví dụ:

\[
E[Y]=\beta_0+\beta_1distance+
\beta_2is\_app+\beta_3is\_partner.
\]

Lúc đó:

- \(\beta_0\): nhóm Web tại các predictor số bằng 0.
- \(\beta_2\): App so với Web.
- \(\beta_3\): Partner so với Web.

### 6.2. Dummy-variable trap

Nếu vừa có intercept vừa đưa **cả ba dummy** is_web, is_app, is_partner thì:

\[
is\_web+is\_app+is\_partner=1.
\]

Cột intercept cũng luôn bằng 1, làm ma trận thiết kế **phụ thuộc tuyến tính chính xác** (*perfect multicollinearity*). Khi đó hệ số không xác định duy nhất bằng OLS thông thường.

Giải pháp: **bỏ một nhóm cơ sở** nếu dùng intercept, hoặc dùng phương pháp mã hóa phù hợp không có intercept và giải thích hệ số theo cách khác. Không xóa một dummy ngẫu nhiên rồi quên ghi lại **reference** trong báo cáo.

### 6.3. Biến phân loại có nhiều giá trị

Một nhãn như “mã sản phẩm 101, 102, 103” **không phải** số đo định lượng cho phép diễn giải tăng một đơn vị mã. Nếu mã là **category**, phải xem mã hóa category, số nhóm và rủi ro các nhóm rất hiếm.

**Cẩn thận với cột số được import từ CSV/Excel:** user_id, booking_id và mã kênh dạng số không nên đưa trực tiếp vào hồi quy như một predictor liên tục chỉ vì hệ thống đọc được kiểu integer.

## 7. Centering: giữ độ dốc, đổi cách hiểu intercept

Vì **0 km không xuất hiện**, ta có thể center khoảng cách quanh **2,5 km**, là trung bình distance_km trong 32 dòng:

\[
distance\_centered=distance\_km-2{,}5.
\]

Khi đó:

\[
distance\_km=distance\_centered+2{,}5.
\]

Thế vào mô hình:

\[
\hat Y
=10+3(distance\_centered+2{,}5)
+5is\_peak-2is\_app,
\]

\[
\boxed{
\hat Y
=17{,}5+3\,distance\_centered
+5is\_peak-2is\_app.
}
\]

**Hệ số distance vẫn +3**, peak vẫn +5, App vẫn −2. Chỉ **intercept** đổi thành **17,5 nghìn VND**, tương ứng Web, ngoài cao điểm, khoảng cách **2,5 km** — một điểm nằm trong miền dữ liệu.

~~~python
import statsmodels.formula.api as smf

# Chạy sau khi đã tạo DataFrame bookings ở mục 1.
bookings["distance_centered"] = (
    bookings["distance_km"] - 2.5
)

fit_centered = smf.ols(
    "fee_kvnd ~ distance_centered + is_peak + is_app",
    data=bookings
).fit()

print(fit_centered.params)

assert np.isclose(fit_centered.params["Intercept"], 17.5)
assert np.isclose(fit_centered.params["distance_centered"], 3.0)
assert np.isclose(fit_centered.params["is_peak"], 5.0)
assert np.isclose(fit_centered.params["is_app"], -2.0)
~~~

**Centering không tự sửa omitted-variable bias hoặc biến quan hệ thành nhân quả.** Nó chỉ đổi gốc tọa độ, giúp intercept thực tế hơn và đôi khi giúp giảm tương quan số học khi mô hình có tương tác hoặc đa thức.

## 8. Interaction: khi “một km thêm” không giống nhau ở mọi kênh

Mô hình cộng không tương tác giả định hệ số distance **+3 nghìn VND/km ở cả App lẫn Web**. Nhưng thực tế, một khoản phí theo km có thể khác theo kênh hoặc theo trạng thái cao điểm.

Khi nghi ngờ quan hệ này, mô hình:

\[
E[Y]
=\beta_0+
\beta_1d+
\beta_2is\_app+
\beta_3(d\times is\_app)
+\beta_4is\_peak.
\]

### 8.1. Diễn giải hệ số khi có interaction

Với **Web** (is_app=0):

\[
E[Y\mid Web]
=\beta_0+\beta_1d+\beta_4is\_peak.
\]

Với **App** (is_app=1):

\[
E[Y\mid App]
=(\beta_0+\beta_2)
+(\beta_1+\beta_3)d+\beta_4is\_peak.
\]

Vậy:

- **\(\beta_1\)**: hệ số distance của **Web**.
- **\(\beta_3\)**: App khác Web bao nhiêu **nghìn VND/km** về độ dốc.
- **\(\beta_1+\beta_3\)**: hệ số distance của **App**.
- **\(\beta_2\)**: chênh lệch App − Web tại **d=0**, nếu các biến còn lại cố định.
- **\(\beta_2+\beta_3d\)**: chênh lệch App − Web tại **khoảng cách d**.

Nếu d=0 ngoài miền dữ liệu, \(\beta_2\) khó có nghĩa vận hành. Center d quanh 2,5 km sẽ làm hệ số is_app trong mô hình tương tác trở thành **chênh lệch App − Web tại d=2,5 km**.

### 8.2. Ví dụ số giả định riêng

Giả sử một nghiên cứu khác cho các hệ số minh họa:

\[
\beta_1=3,\quad
\beta_2=-2,\quad
\beta_3=1.
\]

Khi đó:

- Web tăng **3 nghìn VND/km**.
- App tăng **4 nghìn VND/km**.
- Chênh lệch App − Web tại 2 km bằng \(-2+1(2)=0\).
- Chênh lệch App − Web tại 4 km bằng \(-2+1(4)=+2\) nghìn VND.

**Đây là giả định riêng để giải thích interaction**, không phải kết quả ước lượng từ 32 dòng chính. Khi có interaction, câu “App luôn thấp hơn Web 2 nghìn” không còn đúng với mọi distance.

### 8.3. Fit interaction trên dữ liệu 32 dòng

Trong bộ dữ liệu chính, công thức sinh dữ liệu **không chứa interaction**, vì thế mô hình thêm interaction sẽ ước lượng hệ số này **xấp xỉ 0** theo thiết kế.

~~~python
import statsmodels.formula.api as smf

fit_interaction = smf.ols(
    "fee_kvnd ~ distance_km * is_app + is_peak",
    data=bookings,
).fit()

print(fit_interaction.params)
print(fit_interaction.summary())

assert np.isclose(
    fit_interaction.params["distance_km:is_app"], 0.0,
    atol=1e-10
)
~~~

Không suy từ ví dụ tự tạo “không có interaction” sang khẳng định mọi sản phẩm thật cũng vậy. Cần dữ liệu đủ **chồng lấp khoảng cách giữa hai kênh**, cỡ mẫu thích hợp và kiểm tra kết quả ngoài mẫu.

## 9. Ước lượng thống kê: SE, CI và p-value cho hệ số

Các hệ số \(\hat\beta\) là **ước lượng điểm**. Với dữ liệu ngẫu nhiên, chúng có thể thay đổi theo mẫu. **Sai số chuẩn** phản ánh độ bất định của ước lượng trong một mô hình và thiết kế đã chỉ định.

Với giả định OLS cổ điển về sai số độc lập, phương sai đồng nhất và điều kiện ngoại sinh, ước lượng hiệp phương sai hệ số thông dụng là:

\[
\widehat{Var}(\hat{\boldsymbol\beta})
=\hat\sigma^2(X^\top X)^{-1},
\]

trong đó:

\[
\hat\sigma^2
=\frac{SSE}{n-p},
\]

với p là **số hệ số kể cả intercept**.

### 9.1. Đối soát sai số chuẩn trong bộ giả lập

Ở bộ 32 dòng:

\[
n=32,\qquad p=4,\qquad SSE=32.
\]

Do đó:

\[
\hat\sigma^2=\frac{32}{28}
\approx1{,}142857\ (\text{nghìn VND})^2.
\]

Với thiết kế cân bằng, các hệ số có:

| Hệ số | Ước lượng | SE OLS cổ điển, xấp xỉ | Đơn vị của hệ số |
| --- | ---: | ---: | --- |
| distance_km | **3,000** | **0,169** | nghìn VND/km |
| is_peak | **5,000** | **0,378** | nghìn VND/booking |
| is_app | **−2,000** | **0,378** | nghìn VND/booking |

**Những SE này chỉ là kết quả toán học của bộ dữ liệu giả lập với cấu trúc noise đã cài vào.** Chúng không có giá trị như độ bất định được kiểm chứng từ những booking phát sinh ngẫu nhiên trong hệ thống thật.

### 9.2. Khoảng tin cậy và kiểm định hệ số

Một khoảng t hai phía 95% thường có dạng:

\[
\hat\beta_j
\pm t_{0{,}975;\,df}\,SE(\hat\beta_j).
\]

Ở đây \(df=28\), \(t_{0,975;28}\approx2,048\).

Ví dụ cho distance:

\[
CI(\beta_{distance})
\approx3\pm2{,}048(0{,}169)
\approx[2{,}65;\,3{,}35]\text{ nghìn VND/km}.
\]

Với is_app:

\[
CI(\beta_{app})
\approx-2\pm2{,}048(0{,}378)
\approx[-2{,}77;\,-1{,}23]\text{ nghìn VND/booking}.
\]

Nếu định kiểm định \(H_0:\beta_j=0\), thống kê thường là:

\[
t_j=\frac{\hat\beta_j-0}{SE(\hat\beta_j)}.
\]

**Giá trị p** hỏi dữ liệu cực đoan tới mức nào dưới H0 và các giả định, **không phải xác suất hệ số bằng 0**. Một khoảng không chứa 0 thường nhất quán với kiểm định hai phía tại 5% khi **dùng cùng thủ tục suy luận**.

### 9.3. Heteroskedasticity-robust SE, ví dụ HC3

Khi phương sai residual thay đổi theo khoảng cách, kênh hoặc phân khúc (**heteroskedasticity**), hệ số OLS vẫn có thể phù hợp cho trung bình có điều kiện dưới những giả định khác, nhưng **SE cổ điển** có thể sai.

Một lựa chọn thường dùng là **heteroskedasticity-consistent robust standard errors**, chẳng hạn **HC3**:

~~~python
import statsmodels.formula.api as smf

fit = smf.ols(
    "fee_kvnd ~ distance_km + is_peak + is_app",
    data=bookings
).fit()

fit_hc3 = fit.get_robustcov_results(cov_type="HC3")

print("Hệ số OLS:")
print(fit.params)

print("CI cổ điển:")
print(fit.conf_int(alpha=0.05))

print("Tóm tắt với HC3:")
print(fit_hc3.summary())
~~~

**HC3 thay đổi cách ước lượng bất định của hệ số, không tự đổi hệ số OLS đã fit.** HC3 cũng **không sửa**:

- Biến quan trọng bị bỏ sót hoặc biến nội sinh.
- Data leakage.
- Sai định nghĩa outcome/mẫu số.
- Phụ thuộc giữa các user_id hoặc các cụm nếu không xử lý cấu trúc cụm.
- Dạng hàm sai hoặc ngoại suy vô căn cứ.

Với dữ liệu có nhiều booking/người hoặc cùng cửa hàng, cân nhắc **cluster-robust covariance** theo đúng cụm hoặc mô hình phù hợp, không gọi HC3 là công cụ xử lý mọi phụ thuộc.

## 10. Kiểm tra giả định và chẩn đoán mô hình

Hồi quy OLS có thể là một phép **tối ưu đại số** trên bất kỳ bảng số liệu nào. Nhưng để đưa ra kết luận thống kê hoặc dự báo đáng tin, cần xem **giả định liên quan tới mục tiêu**.

### 10.1. Sáu nhóm kiểm tra chính

| Điều kiện hoặc rủi ro | Điều cần xem | Nếu thất bại |
| --- | --- | --- |
| **Dạng quan hệ của mean** | Residual so với fitted và predictor, có đường cong không? | Thêm phi tuyến/interaction phù hợp, kiểm tra mô hình khác |
| **Exogeneity: \(E[\varepsilon\mid X]=0\)** | Có biến gây nhiễu, lựa chọn nhóm, đo lường sai, quan hệ ngược không? | Cần thu thập biến, thiết kế nhận dạng hoặc đổi câu hỏi |
| **Không phụ thuộc cột tuyến tính chính xác** | Dummy trap, tổng các cột, predictor lặp | Bỏ cột tham chiếu, thiết kế lại biến |
| **Phụ thuộc giữa quan sát** | Nhiều booking/user_id, ngày, cửa hàng, chuỗi thời gian | Dùng phương sai/mô hình theo cụm hoặc theo thời gian |
| **Phương sai sai số** | Residual tăng độ rộng theo distance, kênh? | HC3/cluster SE, WLS hoặc mô hình phương sai phù hợp |
| **Phân phối sai số và ngoại lệ** | Q-Q plot, leverage, Cook's distance, n | Kiểm tra dữ liệu, độ nhạy, mô hình robust, cỡ mẫu |

**Normality** không phải điều kiện để **OLS có thể tính hệ số**. Với điều kiện ngoại sinh và các giả định thích hợp, hệ số OLS vẫn có thể không chệch khi sai số không chuẩn. Nhưng giả định Normal có liên quan đến **t/F inference chính xác ở mẫu nhỏ**; trong những điều kiện lớn hơn, suy luận xấp xỉ có yêu cầu riêng.

### 10.2. Residual so với fitted

Trong dữ liệu 32 dòng, residual có giá trị **−1 hoặc +1** theo thiết kế. Nếu vẽ scatter residual so với fitted, sẽ thấy hai dải ngang. Điều đó phản ánh **quy tắc tạo noise**, không phải bằng chứng phân phối chuẩn.

~~~python
import matplotlib.pyplot as plt
import statsmodels.api as sm

fig, axes = plt.subplots(1, 2, figsize=(11, 4))

axes[0].scatter(fit.fittedvalues, fit.resid)
axes[0].axhline(0, linestyle="--")
axes[0].set(
    title="Residual so với fitted",
    xlabel="Phí fitted (nghìn VND)",
    ylabel="Residual (nghìn VND)",
)

sm.qqplot(fit.resid, line="45", ax=axes[1])
axes[1].set_title("Q-Q plot residual")

plt.tight_layout()
plt.show()
~~~

**Không nên chạy kiểm định chuẩn tính chỉ để được một p-value lớn rồi tuyên bố mô hình đã được xác nhận.** Với dữ liệu được tạo có chủ ý và n=32, các kết quả kiểm định dạng phân phối chỉ có ý nghĩa như thao tác minh họa.

### 10.3. Ngoại lệ và influential observations

Hai loại điểm cần phân biệt:

- **Residual lớn:** Y xa dự báo của mô hình.
- **Leverage lớn:** một dòng có X khác xa những dòng X thường gặp.
- **Influential observation:** một dòng ảnh hưởng đáng kể đến hệ số nếu bỏ đi; có thể xem Cook's distance hoặc thay đổi hệ số.

Một điểm có residual vừa phải nhưng leverage rất lớn vẫn có thể gây ảnh hưởng. Không xóa tự động dòng có Cook's distance vượt một ngưỡng thiếu bối cảnh. Phải xác minh **nguồn, sai đơn vị, chính sách sản phẩm và quy tắc loại**.

Ví dụ kiểm tra:

~~~python
influence = fit.get_influence()
cooks_distance = influence.cooks_distance[0]
leverage = influence.hat_matrix_diag

diagnostics = bookings[[
    "booking_id", "distance_km", "is_peak", "channel", "fee_kvnd"
]].copy()

diagnostics["residual"] = fit.resid.to_numpy()
diagnostics["leverage"] = leverage
diagnostics["cooks_distance"] = cooks_distance

print(
    diagnostics.sort_values(
        "cooks_distance", ascending=False
    ).head(5)
)
~~~

Trong dữ liệu thật, nếu phát hiện một giá trị bất thường **hợp lệ**, hãy cân nhắc báo phân tích độ nhạy hoặc mô hình phù hợp hơn, chứ không âm thầm xóa để có p-value đẹp.

### 10.4. Multicollinearity không hoàn hảo

Hai predictor có thể rất tương quan nhưng không trùng hẳn, chẳng hạn distance_km và một biến giá nhiên liệu được tính gần như trực tiếp từ distance.

Hậu quả có thể gồm:

- SE hệ số riêng tăng, làm hệ số không ổn định.
- Dấu hoặc độ lớn của hệ số thay đổi mạnh khi thêm/bỏ biến.
- Khó diễn giải “giữ X khác cố định” vì hầu như không có dữ liệu ở kết hợp giả định đó.

Có thể xem ma trận tương quan, **variance inflation factor (VIF)** và cấu trúc nghiệp vụ. VIF cao không tự chứng minh mô hình vô dụng cho dự báo, cũng không tự cho biết nên xóa predictor nào.

~~~python
from statsmodels.stats.outliers_influence import variance_inflation_factor

X_vif = fit.model.exog
names = fit.model.exog_names

vif_table = pd.DataFrame({
    "variable": names,
    "VIF": [
        variance_inflation_factor(X_vif, j)
        for j in range(X_vif.shape[1])
    ],
})

print(vif_table)
# Intercept có thể có VIF lớn; xem VIF các predictor riêng.
~~~

### 10.5. Khi quan hệ không tuyến tính

Giá theo khoảng cách có thể tăng theo bậc, có mức tối thiểu hoặc trần phí:

\[
E[Y\mid d]=\beta_0+\beta_1d+\beta_2d^2.
\]

Hoặc quan hệ theo **piecewise/spline** nếu có các ngưỡng khoảng cách. Trong mô hình có bình phương:

\[
\frac{\partial E[Y\mid d]}{\partial d}
=\beta_1+2\beta_2d.
\]

**Không còn đúng rằng hệ số \(\beta_1\) luôn là mức thay đổi cố định của Y khi distance tăng 1 km.** Cần diễn giải marginal effect tại d cụ thể, hoặc tính chênh lệch dự báo giữa d và d+1.

## 11. Biến đổi log: hệ số không còn cùng đơn vị như mô hình gốc

Một số KPI dương lệch phải như tổng giá trị booking có thể được phân tích bằng log. Khi biến đổi, **cách diễn giải hệ số phải thay đổi theo**.

### 11.1. Mô hình log-linear: \(\ln Y\) theo X

\[
\ln(Y)=\beta_0+\beta_1X+\varepsilon.
\]

Với Y dương và thay X thêm một đơn vị, tỷ số của **giá trị fitted trên thang log được chuyển ngược** là:

\[
\frac{\exp(\widehat{\ln Y}\mid X+1)}
{\exp(\widehat{\ln Y}\mid X)}
=e^{\beta_1}.
\]

Phần trăm chênh lệch chính xác của mức fitted sau khi exp là:

\[
100(e^{\beta_1}-1)\%.
\]

Ví dụ giả định \(\beta_1=0{,}08\):

\[
100(e^{0{,}08}-1)\%\approx\boxed{8{,}33\%}.
\]

Cách nói “+1 X đi kèm **tăng khoảng 8,33% ở mức fitted exp(logY)**” chính xác hơn việc gọi hệ số 0,08 là “tăng 0,08 VND”.

**Thận trọng khi quay về mean Y gốc:** \(E[Y\mid X]\) nói chung **không bằng** \(\exp(E[\ln Y\mid X])\). Với phân phối sai số log và độ phân tán thay đổi, cần hiệu chỉnh retransformation/smearing hoặc mô hình hóa kỳ vọng ở thang gốc trước khi khẳng định mức tăng của **trung bình số học**.

### 11.2. Mô hình level-log: Y theo \(\ln X\)

\[
Y=\beta_0+\beta_1\ln(X)+\varepsilon,\qquad X>0.
\]

Tăng X **1%** làm \(\ln X\) tăng khoảng **0,01**, nên mức thay đổi Y xấp xỉ:

\[
\Delta Y\approx0{,}01\beta_1,
\]

với **đơn vị của Y**, không phải tự động là phần trăm Y.

### 11.3. Mô hình log-log

\[
\ln(Y)=\beta_0+\beta_1\ln(X)+\varepsilon.
\]

Khi Y,X dương, \(\beta_1\) là **elasticity của mức fitted trên thang log**:

> X tăng xấp xỉ 1% gắn với Y fitted tăng xấp xỉ \(\beta_1\)% theo quan hệ log-log, giữ predictor khác cố định.

Nếu biến có **giá trị 0 hoặc âm**, không được gọi log trực tiếp mà không xử lý. Việc tự cộng 1 hoặc một hằng số khác làm thay đổi estimand và cách đọc hệ số, cần giải thích và kiểm tra độ nhạy.

### 11.4. Không áp ngầm log cho phí giả lập trong bài

Với bộ dữ liệu chính, các hệ số **3, 5, −2** được tính trên **fee_kvnd ở thang gốc**. Không được diễn giải **+3 nghìn VND/km** thành “phí tăng 3% cho mỗi km”. Muốn diễn giải phần trăm phải **chọn và fit mô hình log**, đánh giá độ phù hợp và kiểm tra phép chuyển ngược.

## 12. Dự báo khác diễn giải: hai mục tiêu cần đánh giá khác nhau

Một hệ số có thể dễ diễn giải nhưng mô hình dự báo kém ở các mẫu mới. Ngược lại, một mô hình dự báo tốt không nhất thiết cho hệ số có ý nghĩa nhân quả.

### 12.1. R² diễn giải điều gì?

Với mô hình có intercept:

\[
R^2=1-\frac{SSE}{SST}.
\]

Ở bộ 32 dòng:

\[
R^2=1-\frac{32}{624}
\approx\boxed{0{,}9487}.
\]

Có thể nói **trong chính bộ dữ liệu giả lập**, mô hình giải thích khoảng **94,87% biến thiên tổng bình phương của phí quanh trung bình** theo định nghĩa R².

**Không nên nói:**

- “94,87% phí được gây ra bởi distance, peak và App”.
- “Mô hình dự báo booking tương lai đúng 94,87%”.
- “Hệ số R² cao chứng minh không có biến gây nhiễu”.
- “Mọi hệ số đều có ý nghĩa kinh doanh”.

**Adjusted R²** có phạt số lượng predictor trong một công thức, nhưng cũng không thay thế đánh giá **ngoài mẫu** hoặc kiểm tra thiết kế suy luận.

### 12.2. MAE, RMSE và residual standard error

Với dự báo \(\hat Y_i\) và Y thực:

\[
MAE=\frac1n\sum_{i=1}^{n}|Y_i-\hat Y_i|,
\]

\[
RMSE=\sqrt{
\frac1n\sum_{i=1}^{n}(Y_i-\hat Y_i)^2
}.
\]

Ở 32 dòng minh họa, residual bằng **±1**, nên:

\[
MAE=RMSE=\boxed{1\text{ nghìn VND}}.
\]

Nhưng đó là **sai số trên mẫu đã fit**, không phải ước lượng sai số ngoài mẫu hay tháng tương lai.

Trong dữ liệu thật:

- **MAE** diễn giải trực tiếp như lỗi tuyệt đối bình quân.
- **RMSE** phạt lỗi lớn mạnh hơn.
- **MAPE** dễ sai hoặc không xác định khi Y=0; cân nhắc chỉ số khác tùy KPI.
- Sai số dự báo của **phí** phải có cùng đơn vị nghìn VND/booking như Y.

### 12.3. Khoảng tin cậy trung bình khác khoảng dự đoán cá thể

Với một cấu hình booking cụ thể, ta có:

- **Mean confidence interval:** khoảng bất định của **kỳ vọng có điều kiện \(E[Y\mid X]\)**.
- **Prediction interval:** khoảng dự báo cho **một booking mới**, gồm cả sai số ngẫu nhiên quanh mean và bất định hệ số.

Trong một mô hình có giả định phù hợp, **prediction interval thường rộng hơn mean CI** ở cùng X và mức 95%.

~~~python
import pandas as pd

future_case = pd.DataFrame({
    "distance_km": [3.0],
    "is_peak": [1],
    "is_app": [1],
})

prediction = fit.get_prediction(
    future_case
).summary_frame(alpha=0.05)

print(prediction[[
    "mean",
    "mean_ci_lower", "mean_ci_upper",
    "obs_ci_lower", "obs_ci_upper",
]])

assert np.isclose(prediction["mean"].iloc[0], 22.0)
~~~

Ở case **3 km, cao điểm, App**, fitted mean = **22 nghìn VND**. Nhưng prediction interval của một booking mới không có nghĩa “95% mọi booking tương lai trong mọi điều kiện đều nằm trong đây”, vì khoảng này áp dụng **cho cấu hình X đã cho và mô hình đã chỉ định**.

### 12.4. Đánh giá ngoài mẫu đúng cách

Trước khi công bố khả năng dự báo, cần có **train/test split phù hợp**:

- Chỉ dùng dữ liệu **trước thời điểm dự báo** để tạo predictor.
- Nếu nhiều booking trong cùng user_id, nên chia theo **user_id** khi muốn đánh giá generalization sang người mới.
- Nếu dự báo kỳ tương lai, cần **chia theo thời gian**, không chỉ random split khiến thông tin tương lai rò sang train.
- Nếu quan hệ khác theo kênh hoặc mức khoảng cách, đánh giá sai số theo **phân khúc**.
- Tránh điều chỉnh mô hình nhiều lần dựa trên test set cuối.

Ví dụ minh họa random split trên bộ 32 dòng **có user_id duy nhất**, chỉ để học thao tác:

~~~python
import numpy as np
import statsmodels.formula.api as smf

train = bookings.sample(frac=0.75, random_state=41)
test = bookings.drop(train.index).copy()

fit_train = smf.ols(
    "fee_kvnd ~ distance_km + is_peak + is_app",
    data=train
).fit()

test["pred_kvnd"] = fit_train.predict(test)
errors = test["fee_kvnd"] - test["pred_kvnd"]

mae = float(np.abs(errors).mean())
rmse = float(np.sqrt(np.mean(errors**2)))

print(f"Train n={len(train)}, test n={len(test)}")
print(f"Test MAE={mae:.3f} nghìn VND")
print(f"Test RMSE={rmse:.3f} nghìn VND")

assert len(train) + len(test) == 32
assert set(train["user_id"]).isdisjoint(test["user_id"])
~~~

**Không dùng sai số từ random split này để chứng minh mô hình sẽ hoạt động trên hệ thống thật:** 32 dòng đều được tạo từ **cùng một công thức cố định**, không chứa thay đổi chính sách, thiếu dữ liệu, chi phí không dự kiến hoặc drift theo thời gian. Muốn dự báo thực tế, phải kiểm tra trên dữ liệu thu thập độc lập và phạm vi vận hành rõ ràng.

## 13. Python: pipeline OLS đầu-cuối với đối soát hệ số

Phần này gom thao tác **fit, kiểm tra thiết kế, dự báo và residual** trong một quy trình. Chạy khối tạo dữ liệu ở mục 1 trước.

~~~python
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

required = {
    "booking_id", "user_id", "distance_km",
    "is_peak", "is_app", "fee_kvnd"
}

assert required.issubset(bookings.columns)
assert len(bookings) == 32
assert bookings["booking_id"].is_unique
assert bookings["user_id"].is_unique

for col in ["distance_km", "is_peak", "is_app", "fee_kvnd"]:
    assert np.isfinite(bookings[col]).all()

assert bookings["is_peak"].isin([0, 1]).all()
assert bookings["is_app"].isin([0, 1]).all()
assert (bookings["distance_km"] > 0).all()

model = smf.ols(
    formula="fee_kvnd ~ distance_km + is_peak + is_app",
    data=bookings,
)

fit = model.fit()

params = fit.params

print(fit.summary())
print("Parameters:")
print(params)

assert np.isclose(params["Intercept"], 10.0)
assert np.isclose(params["distance_km"], 3.0)
assert np.isclose(params["is_peak"], 5.0)
assert np.isclose(params["is_app"], -2.0)

predicted = fit.predict(bookings)
residuals = bookings["fee_kvnd"] - predicted

sse = float(np.sum(residuals**2))
sst = float(np.sum(
    (bookings["fee_kvnd"] - bookings["fee_kvnd"].mean())**2
))

print("SSE:", sse)
print("SST:", sst)
print("R2:", fit.rsquared)
print("Residual df:", fit.df_resid)
print("In-sample MAE:", np.abs(residuals).mean())
print("In-sample RMSE:", np.sqrt(np.mean(residuals**2)))

assert np.isclose(sse, 32.0)
assert np.isclose(sst, 624.0)
assert np.isclose(fit.rsquared, 592/624)
assert np.isclose(fit.df_resid, 28.0)
assert np.isclose(np.mean(residuals**2), 1.0)
~~~

**Vì sao vẫn cần kiểm tra dữ liệu dù số liệu tự tạo?** Một pipeline tốt có các điều kiện bảo vệ như uniqueness, miền dữ liệu, loại biến, missing và giá trị vô hạn. Với dữ liệu thật, còn cần kiểm tra **kỳ, trạng thái completed, quy đổi đơn vị phí và tính nhất quán của mức phí theo chính sách**.

### 13.1. Ước lượng mô hình categorical bằng công thức

Thay vì tạo is_app thủ công, có thể cho statsmodels biết channel là category và chỉ rõ **Web làm reference**:

~~~python
fit_categorical = smf.ols(
    'fee_kvnd ~ distance_km + is_peak '
    '+ C(channel, Treatment(reference="Web"))',
    data=bookings
).fit()

print(fit_categorical.params)
print(fit_categorical.summary())

# Hệ số App so với Web trong ví dụ phải xấp xỉ -2.
app_coef = [
    value for name, value in fit_categorical.params.items()
    if "App" in name
]

assert len(app_coef) == 1
assert np.isclose(app_coef[0], -2.0)
~~~

Một category sẽ xuất hiện dưới tên dài theo cách mã hóa của thư viện. Đọc **tên hệ số** trong output, không chỉ đọc vị trí cột, nhất là khi thay reference.

### 13.2. Đối soát dự báo theo kịch bản

~~~python
scenarios = pd.DataFrame({
    "distance_km": [2.0, 2.0, 3.0, 3.0],
    "is_peak": [0, 1, 1, 1],
    "is_app": [0, 0, 0, 1],
})

scenarios["predicted_fee_kvnd"] = fit.predict(scenarios)

print(scenarios)

# 2km Web off-peak: 16; 2km Web peak: 21.
# 3km Web peak: 24; 3km App peak: 22.
assert np.allclose(
    scenarios["predicted_fee_kvnd"].to_numpy(),
    [16.0, 21.0, 24.0, 22.0]
)
~~~

Đây là **dự báo có điều kiện** theo ba predictor, không phải lời khuyên đổi kênh hay áp thêm phí cao điểm cho mọi booking.

## 14. R: tái tạo dữ liệu và hồi quy bằng lm()

Đoạn **base R** này **tự chứa**: không cần chạy Python và không cần tệp dữ liệu ngoài.

~~~r
bookings <- expand.grid(
  distance_km = c(1, 2, 3, 4),
  is_peak = c(0, 1),
  channel = c("Web", "App"),
  replicate = c(1, 2),
  KEEP.OUT.ATTRS = FALSE,
  stringsAsFactors = FALSE
)

bookings$booking_id <- sprintf(
  "B%03d", seq_len(nrow(bookings))
)
bookings$user_id <- sprintf(
  "U%03d", seq_len(nrow(bookings))
)
bookings$is_app <- as.integer(bookings$channel == "App")

# Mỗi tổ hợp có hai replicate, residual -1 và +1.
epsilon <- ifelse(bookings$replicate == 1, -1, 1)

bookings$fee_kvnd <- (
  10 +
  3*bookings$distance_km +
  5*bookings$is_peak -
  2*bookings$is_app +
  epsilon
)

stopifnot(
  nrow(bookings) == 32,
  anyDuplicated(bookings$booking_id) == 0,
  anyDuplicated(bookings$user_id) == 0,
  isTRUE(all.equal(mean(bookings$fee_kvnd), 19))
)

fit <- lm(
  fee_kvnd ~ distance_km + is_peak + is_app,
  data = bookings
)

print(summary(fit))
print(coef(fit))
print(confint(fit))

expected <- c(
  "(Intercept)" = 10,
  "distance_km" = 3,
  "is_peak" = 5,
  "is_app" = -2
)

stopifnot(
  isTRUE(all.equal(
    unname(coef(fit)),
    unname(expected),
    tolerance = 1e-9
  )),
  isTRUE(all.equal(unname(summary(fit)$r.squared),
                   592/624, tolerance = 1e-9))
)
~~~

**Đối chiếu Python/R:** hai ngôn ngữ có thể khác cách in, tên cột hoặc precision; nhưng với cùng dữ liệu và cùng thiết kế, hệ số chính phải khớp **10, 3, 5, −2** và \(R^2≈0,9487\).

### 14.1. Biến phân loại và reference trong R

~~~r
# Chạy sau khi đã tạo bookings ở đầu mục 14.
bookings$channel <- factor(
  bookings$channel,
  levels = c("Web", "App")
)

fit_factor <- lm(
  fee_kvnd ~ distance_km + is_peak + channel,
  data = bookings
)

print(coef(fit_factor))
# channelApp xấp xỉ -2: App so với Web.

stopifnot(
  isTRUE(all.equal(
    unname(coef(fit_factor)["channelApp"]),
    -2,
    tolerance = 1e-9
  ))
)
~~~

Nếu đổi levels để App là reference, hệ số sẽ thể hiện **Web so với App** thay vì App so với Web. Luôn ghi nhóm tham chiếu trong slide hoặc báo cáo.

### 14.2. Centering và interaction trong R

~~~r
bookings$distance_centered <- (
  bookings$distance_km - 2.5
)

fit_centered <- lm(
  fee_kvnd ~ distance_centered + is_peak + is_app,
  data = bookings
)
print(coef(fit_centered))

stopifnot(
  isTRUE(all.equal(
    unname(coef(fit_centered)["(Intercept)"]),
    17.5, tolerance = 1e-9
  ))
)

fit_interaction <- lm(
  fee_kvnd ~ distance_km * is_app + is_peak,
  data = bookings
)

print(coef(fit_interaction))
# interaction theo thiết kế giả lập xấp xỉ 0.
~~~

### 14.3. Dự báo mean và prediction interval trong R

~~~r
future_case <- data.frame(
  distance_km = 3,
  is_peak = 1,
  is_app = 1
)

pred_mean <- predict(
  fit,
  newdata = future_case,
  interval = "confidence",
  level = 0.95
)

pred_individual <- predict(
  fit,
  newdata = future_case,
  interval = "prediction",
  level = 0.95
)

print(pred_mean)
print(pred_individual)

stopifnot(
  isTRUE(all.equal(
    unname(pred_mean[1, "fit"]), 22,
    tolerance = 1e-9
  ))
)
~~~

R dùng **interval="confidence"** cho mean CI và **interval="prediction"** cho dự báo một quan sát mới. Hai khoảng khác nhau về **đại lượng đích và phần sai số được tính vào**.

### 14.4. Diagnostic plot trong R

~~~r
# Có thể xem bốn biểu đồ chẩn đoán cơ bản:
par(mfrow = c(2, 2))
plot(fit)
par(mfrow = c(1, 1))
~~~

Với dữ liệu giả lập ±1, biểu đồ residual/Q-Q chỉ phản ánh cách dữ liệu được tạo. Khi dùng dữ liệu thật, hãy xem những dấu hiệu **đường cong, fan shape, các điểm leverage cao hoặc sai lệch phân phối**, rồi đối chiếu với nghiệp vụ.

## 15. Từ hệ số hồi quy đến khuyến nghị kinh doanh

Một báo cáo phân tích có trách nhiệm không chỉ chuyển output phần mềm thành bảng số. Nó phải trả lời: **Kết quả được phép khẳng định gì và còn thiếu bằng chứng gì để hành động?**

### 15.1. Một đoạn diễn giải mẫu hợp lệ

> “Trong bộ dữ liệu giảng dạy gồm 32 booking hoàn tất giả lập, mô hình tuyến tính của phí dịch vụ với khoảng cách, cao điểm và kênh ước lượng hệ số **+3 nghìn VND/km**, **+5 nghìn VND** cho cao điểm so với ngoài cao điểm và **−2 nghìn VND** cho App so với Web, khi giữ các predictor còn lại cố định. Mô hình đạt \(R^2≈0,9487\) **ngay trên bộ dữ liệu được tạo theo công thức ấy**. Các hệ số minh họa cách diễn giải và chưa thể dùng làm bằng chứng về phí thực tế hoặc tác động nhân quả của kênh.”

### 15.2. Nếu đây là dữ liệu thật, cần kiểm tra gì trước khi thay chính sách phí?

1. **Hợp đồng dữ liệu:** fee_kvnd đã là giá cuối cùng, phí niêm yết hay phí sau ưu đãi? Có hoàn tiền hoặc thuế không?
2. **Đơn vị:** người dùng, booking, phiên truy cập và khoảng cách có nhất quán không?
3. **Thiết kế chọn mẫu:** có chỉ lấy booking completed, một khu vực hoặc một chiến dịch đặc biệt không?
4. **Cơ chế phí:** khoảng cách có khiến phí tăng theo quy tắc công khai không? Có các bậc phí tối thiểu/trần?
5. **Biến gây nhiễu:** loại dịch vụ, sản phẩm, khu vực, thời điểm, lịch sử khách hàng và chương trình khuyến mãi đã được xử lý thích hợp chưa?
6. **Ổn định theo thời gian:** hệ số có đổi giữa tháng, mùa cao điểm hoặc nhóm sản phẩm không?
7. **Sai số và phân khúc:** MAE/RMSE ở khoảng cách dài và các nhóm hiếm ra sao?
8. **Tác động can thiệp:** nếu thay biểu phí, khách hàng có thay đổi hành vi, chuyển đổi, hủy booking hoặc doanh thu ròng không?
9. **Guardrail:** tỷ lệ khiếu nại, công bằng giữa nhóm, hoàn tiền, chi phí hỗ trợ và chất lượng dịch vụ có bị ảnh hưởng?
10. **Phương án xác nhận:** cần phân tích tiếp hay thử nghiệm có kiểm soát với chính sách phí cụ thể?

### 15.3. Suy luận nhân quả là một câu hỏi khác

Mô hình hồi quy quan sát có thể ước lượng:

\[
E[fee\mid distance,peak,channel].
\]

Nhưng câu hỏi nhân quả “Nếu thay kênh hoặc thay mức phí với cùng người dùng, kết quả sẽ thay đổi bao nhiêu?” liên quan **kết quả tiềm năng dưới các can thiệp** và cần thêm giả định hoặc thiết kế nhận dạng.

Việc **đưa channel, distance và is_peak vào OLS** không tự động loại hết confounding. Cũng có thể có **biến trung gian**: nếu can thiệp ảnh hưởng đến một predictor, điều chỉnh predictor đó có thể chặn một phần tác động cần đo.

Trong thử nghiệm A/B, nếu được phân nhóm ngẫu nhiên vào **hai mức phí hoặc hai giao diện**, cần chốt:

- **Can thiệp nào**, đối chứng nào và đối tượng đủ điều kiện.
- **Đơn vị randomization** và đơn vị phân tích.
- **Outcome chính** và guardrail.
- **Estimand** (chẳng hạn chênh lệch theo nhóm được gán).
- Phân tích theo ý định điều trị **ITT** khi phù hợp.
- Cỡ mẫu, bất định, cách xử lý missing và nhiều phép so sánh.

Không gán nhãn “causal” cho hệ số OLS chỉ vì p-value nhỏ hoặc \(R^2\) cao.

## 16. Những lỗi diễn giải hệ số cần tránh

| Lỗi | Vì sao không đúng | Cách sửa |
| --- | --- | --- |
| “Hệ số distance = 3 nên phí tăng 3% mỗi km” | Y đang ở **nghìn VND**, không phải log | Ghi **+3 nghìn VND/km**, giữ predictor khác cố định |
| “Intercept = 10 là phí trung bình của tất cả booking” | Intercept tại **0 km**, Web, off-peak | Báo dự báo ở cấu hình thực tế; có thể center |
| “is_app = −2 có nghĩa App chắc chắn rẻ hơn từng booking” | Hệ số là **chênh lệch kỳ vọng có điều kiện**, còn residual | Nêu mean và bất định; không suy ra từng dòng |
| Đổi Web/App làm reference rồi nghĩ dấu hệ số trái ngược là lỗi | Hệ số dummy phụ thuộc mốc | Ghi rõ reference và đối chiếu predicted value |
| Đưa cả Web và App dummy cùng intercept | Exact multicollinearity | Bỏ một dummy cơ sở |
| Có interaction nhưng vẫn nói hệ số App không đổi ở mọi khoảng cách | Hiệu App−Web phụ thuộc distance | Tính \(\beta_2+\beta_3d\) tại khoảng cách cần báo |
| Dùng ID booking như một biến số liên tục | ID là định danh, không phải khoảng đo | Giữ ID ở dạng chuỗi; không fit như magnitude |
| Nhiều booking một user nhưng dùng iid SE | Phụ thuộc làm SE có thể quá nhỏ | Chọn grain đúng hoặc dùng cluster/thiết kế phù hợp |
| Hệ số có p-value nhỏ nên “App gây giảm phí” | Quan sát không tự loại confounding | Kết luận liên hệ; muốn nhân quả cần thiết kế |
| \(R^2\) cao nên dự báo tương lai chắc chắn tốt | R² trên train không đo drift ngoài kỳ | Holdout/time split và đánh giá ngoài mẫu |
| HC3 sẽ sửa mọi sai lệch mô hình | HC3 chủ yếu xử lý heteroskedasticity trong SE | Kiểm tra ngoại sinh, clustering, dạng hàm, dữ liệu |
| Không thấy quan hệ tuyến tính nhưng vẫn ngoại suy 100 km | Dữ liệu chỉ có 1–4 km | Giới hạn miền và xét dạng hàm/ngưỡng |
| Log Y rồi gọi hệ số là số VND tăng trực tiếp | Log thay đổi cách diễn giải | Dùng exp(beta), cẩn trọng khi retransformation |
| Loại outlier vì làm p-value xấu | Chọn mẫu theo kết quả | Đối soát nguồn và báo độ nhạy |
| Xóa missing không báo số lượng | Có thể tạo selection bias | Báo trước/sau lọc, phân tích nguyên nhân missing |
| Dự báo trên dữ liệu tương lai bị leakage | Kết quả đánh giá quá lạc quan | Chỉ dùng predictor có tại thời điểm dự báo |
| Chọn biến dựa trên test rồi vẫn gọi test độc lập | Test bị dùng để tối ưu mô hình | Chia train/validation/test đúng chức năng |
| Lấy CI mean làm prediction interval cá thể | Thiếu biến thiên residual của quan sát mới | Dùng PI riêng và kiểm tra giả định |

## 17. Bài tập thực hành

Các bài tập dùng **32 booking giả lập của mục 1**, trừ khi đề ghi rõ **tình huống riêng**. Không cộng các dòng của các tình huống riêng vào bộ 32 booking.

### Bài 1 — Xác định estimand và grain

Một nhà phân tích nhận bảng 32 booking và tuyên bố đã ước lượng “doanh thu trung bình trên mỗi người dùng đủ điều kiện”.

Sai ở đâu? Hãy nêu đúng đại lượng mô hình đang phân tích, đơn vị, quần thể và dữ liệu còn thiếu để trả lời doanh thu/người dùng đủ điều kiện.

### Bài 2 — Diễn giải từng hệ số

Cho phương trình:

\[
\widehat{fee}_{kvnd}
=10+3distance_{km}+5is\_peak-2is\_app.
\]

Hãy giải thích bốn hệ số bằng lời, nêu đơn vị và Web/off-peak làm reference. Vì sao intercept 10 cần thận trọng?

### Bài 3 — Dự báo và residual

Một booking **3 km, cao điểm, App** có phí quan sát **23 nghìn VND**.

1. Tính fitted value.
2. Tính residual \(Y-\hat Y\).
3. Nếu một booking cùng cấu hình có phí 21 nghìn VND, residual của nó là bao nhiêu?

### Bài 4 — Đổi đơn vị tiền

Nếu chuyển Y từ **nghìn VND** sang **VND**, bốn hệ số bằng bao nhiêu? \(R^2\) có đổi chỉ vì đổi đơn vị Y bằng phép nhân 1.000 hay không?

### Bài 5 — Dummy và nhóm tham chiếu

Hiện có is_app=1 cho App và 0 cho Web, hệ số −2. Nếu đổi thành is_web=1 cho Web và 0 cho App nhưng giữ nguyên các predictor khác, hệ số mới là bao nhiêu? Intercept sẽ thay đổi ra sao?

### Bài 6 — Centering

Đặt \(d_c=distance_{km}-2,5\).

1. Viết lại phương trình bằng \(d_c\).
2. Intercept mới là bao nhiêu và đại diện cho cấu hình nào?
3. Hệ số distance, peak và App có đổi không?

### Bài 7 — Bỏ sót biến

Dùng **bốn booking ở mục 5.2**: distance 1,2,3,4; peak 0,0,1,1; Y 13,16,24,27.

1. Hồi quy đơn theo distance có slope bao nhiêu?
2. Hệ số distance trong công thức đầy đủ Y=10+3distance+5peak là bao nhiêu?
3. Vì sao kết quả khác nhau?

### Bài 8 — Interaction

Trong một **mô hình giả định riêng**, slope distance của Web là 3, hệ số interaction distance×is_app là +1, chênh lệch App−Web tại d=0 là −2.

1. Slope distance của App là bao nhiêu?
2. Chênh lệch App−Web ở d=2 và d=4?
3. Vì sao không thể diễn giải is_app=−2 như chênh lệch cố định mọi khoảng cách?

### Bài 9 — OLS, SSE và R²

Với 32 booking chính:

1. Mỗi tổ hợp predictor có hai residual −1/+1. Tính SSE.
2. Biết SST=624, tính \(R^2\).
3. Biết mô hình có intercept và ba predictor, df residual là bao nhiêu?
4. Phân biệt RMSE trên train (chia n) với residual standard error (chia df).

### Bài 10 — Kiểm tra giả định

Trong dữ liệu thật, một người có năm booking, có vài booking hơn 100 km nhưng phần lớn chỉ 1–5 km; residual tăng mạnh theo distance.

Nêu ba vấn đề cần kiểm tra và ít nhất hai lựa chọn phương pháp thích hợp để xử lý. Có được dùng HC3 để khẳng định đã loại hết bias nhân quả không?

### Bài 11 — CI, p-value và ý nghĩa kinh doanh

Một mô hình thực nghiệm khác có hệ số distance **+3 nghìn VND/km**, CI 95% **[2,65;3,35]** theo cách tính mô hình, còn đội vận hành chỉ quan tâm thay đổi trên **5 nghìn VND/km**.

1. Khoảng cho thấy điều gì về dấu của liên hệ?
2. Có thể nói đã chứng minh hệ số vượt ngưỡng 5 hay không?
3. Có thể suy ra tăng khoảng cách sẽ gây ra mức phí tăng tương ứng không, nếu chưa có thiết kế nhân quả?

### Bài 12 — Mean CI so với prediction interval

Tại cấu hình 3 km, cao điểm, App, fitted value 22 nghìn VND.

Một người nhận được cả **mean CI** và **prediction interval** rồi báo rằng mean CI chứa 95% mọi booking. Sai ở đâu? Khoảng nào gần hơn với yêu cầu dự báo phí **một booking mới**?

### Bài 13 — Linear, log và đơn vị

Một mô hình **khác**, có \(\ln(Y)=\beta_0+0,08X+\varepsilon\), với Y dương.

1. Một đơn vị X tăng làm mức fitted \(\exp(\widehat{\ln Y})\) tăng khoảng bao nhiêu phần trăm?
2. Có được kết luận trung bình số học \(E[Y]\) chắc chắn tăng đúng tỷ lệ ấy không?
3. Vì sao không được đem kết quả này gắn cho hệ số distance=3 của mô hình fee_kvnd gốc?

### Bài 14 — Code, xác nhận và khuyến nghị

Dùng Python hoặc R:

1. Tạo đúng 32 booking theo công thức ở mục 1.
2. Fit mô hình có distance, is_peak, is_app.
3. Kiểm tra hệ số **10, 3, 5, −2** và \(R^2≈0,9487\).
4. Dự báo **3 km, cao điểm, App**.
5. Nêu một kế hoạch xác nhận ngoài mẫu nếu muốn dùng cho booking thực.

### Gợi ý tự đối chiếu

1. **Bài 1:** Mô hình dự báo **phí trên một booking hoàn tất**, chưa có người không booking trong mẫu số, nên không thể gọi đó là **doanh thu/người đủ điều kiện**. Muốn tính chỉ số theo người cần tập tất cả user_id đủ điều kiện, booking hoàn tất của từng người, doanh thu/chi phí và cửa sổ theo dõi.
2. **Bài 2:** Intercept **10 nghìn VND** ở 0 km, Web, off-peak; distance **+3 nghìn VND/km**; peak **+5 nghìn VND/booking** so off-peak; App **−2 nghìn VND/booking** so Web, giữ biến khác cố định. 0 km ngoài miền 1–4 km nên intercept là ngoại suy.
3. **Bài 3:** Fitted \(10+3(3)+5-2=22\). Với Y=23, residual **+1 nghìn VND**; với Y=21, residual **−1 nghìn VND**.
4. **Bài 4:** Intercept **10.000 VND**, distance **3.000 VND/km**, peak **+5.000 VND**, App **−2.000 VND**. \(R^2\) không đổi chỉ vì Y được nhân với 1.000.
5. **Bài 5:** Đổi sang is_web làm tham chiếu cho App khiến hệ số **is_web = +2**; intercept thành **8** (nghìn VND ở 0 km, off-peak, App), còn fitted value theo từng booking **không đổi**.
6. **Bài 6:** \(\hat Y=17,5+3d_c+5is\_peak-2is\_app\). Intercept 17,5 ở **2,5 km, Web, off-peak**; ba hệ số slope và dummy không đổi.
7. **Bài 7:** Slope hồi quy đơn là **5**; hệ số distance trong công thức đầy đủ là **3**. Peak có tương quan với distance trong bốn dòng, nên bỏ peak làm distance hấp thụ một phần liên hệ của peak; ví dụ chỉ minh họa cấu trúc, không dùng để kiểm định ý nghĩa thống kê.
8. **Bài 8:** Slope distance của App là **3+1=4 nghìn VND/km**. App−Web tại 2 km là **0**, tại 4 km **+2 nghìn VND**. Hiệu App−Web bằng \(-2+1d\), phụ thuộc d.
9. **Bài 9:** SSE = **32×1²=32**; \(R^2=1-32/624≈0,9487\). df residual **32−4=28**. RMSE trên mẫu \(=\sqrt{32/32}=1\), residual standard error \(=\sqrt{32/28}≈1,069\), đơn vị nghìn VND.
10. **Bài 10:** Nhiều booking/user gây phụ thuộc; khoảng cách 100 km có thể là extrapolation/leverage; residual tăng theo distance biểu hiện heteroskedasticity hoặc sai dạng hàm. Cân nhắc tổng hợp theo user hoặc cluster-robust covariance, HC3 cho heteroskedasticity phù hợp, kiểm tra dạng hàm và độ nhạy ngoại lệ. **HC3 không chứng minh nhân quả**.
11. **Bài 11:** CI dương hỗ trợ dấu **liên hệ +** dưới giả định mô hình; khoảng **không vượt ngưỡng 5**, nên không có bằng chứng toàn bộ khoảng đáp ứng ngưỡng đó. Với dữ liệu quan sát chưa loại confounding, không suy luận tác động nhân quả.
12. **Bài 12:** Mean CI là bất định của **trung bình có điều kiện**, không phải vùng chứa 95% booking riêng lẻ. Để dự đoán một booking mới theo cấu hình đã chốt, dùng **prediction interval** và kiểm tra giả định residual.
13. **Bài 13:** \(100(e^{0,08}-1)\approx8,33\%\) cho mức fitted trên thang exp(logY). Trung bình số học có thể cần hiệu chỉnh retransformation và giả định sai số. Hệ số gốc distance=3 đang ở **nghìn VND/km**, không phải log.
14. **Bài 14:** Kết quả hệ số **Intercept=10, distance=3, is_peak=5, is_app=−2**, \(R^2≈0,9487\), dự báo **22 nghìn VND**. Khi áp dụng thật, cần chốt quần thể, chất lượng phí và distance, chia holdout **theo thời gian và user_id khi phù hợp**, báo MAE/RMSE theo nhóm, đánh giá drift và phân biệt dự báo với suy luận nhân quả.

## Kết luận

**Hồi quy tuyến tính không chỉ là một đường thẳng được fit lên dữ liệu: nó là một mô hình có ngữ cảnh.** Để diễn giải đúng hệ số, phải nêu **outcome, đơn vị, nhóm tham chiếu, biến giữ cố định, miền dữ liệu, cách mã hóa và dạng hàm**. Hệ số distance, dummy App/Web, intercept và interaction có nghĩa khác nhau; khi center hoặc log biến, cách đọc hệ số cũng thay đổi.

Trong DATA_ANALYTICS, hãy dùng Python hoặc R để **kiểm tra dữ liệu, ước lượng OLS, đối soát dự báo, chẩn đoán residual, đánh giá bất định và kiểm tra ngoài mẫu**. Kết hợp kết quả với bối cảnh kinh doanh, ngưỡng lợi ích, guardrail và giới hạn suy luận: **một hệ số có ý nghĩa thống kê không tự chứng minh quan hệ nhân quả hay tính khả thi của chính sách**. Cách làm đó giúp chuyển câu hỏi về dữ liệu thành **khuyến nghị kinh doanh có căn cứ**.
