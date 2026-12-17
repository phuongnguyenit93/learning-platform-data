# Ridge, Lasso và Elastic Net cho kiểm soát độ phức tạp

## 1. Vì sao cần kiểm soát độ phức tạp của hồi quy?

Một doanh nghiệp muốn dự đoán doanh thu tháng tới từ ngân sách quảng cáo, số lượt truy cập, số khách hàng tiềm năng, số nhân viên bán hàng và nhiều chỉ số khác. Nếu chỉ có vài đặc trưng và nhiều dữ liệu, mô hình hồi quy tuyến tính có thể học tương đối ổn định. Nhưng nếu có hàng trăm đặc trưng, nhiều biến tương quan mạnh hoặc số quan sát ít, mô hình có thể khớp rất sát dữ liệu huấn luyện mà dự đoán kém trên dữ liệu mới.

**Regularization (điều chuẩn)** bổ sung một khoản phạt vào hàm mất mát để hạn chế độ lớn của hệ số, qua đó kiểm soát độ phức tạp của mô hình. Ba phương pháp phổ biến trong hồi quy tuyến tính là:

- **Ridge regression:** dùng phạt L2, thường làm các hệ số nhỏ lại nhưng hiếm khi đưa chúng về đúng 0.
- **Lasso regression:** dùng phạt L1, có thể đưa một số hệ số về đúng 0, tạo mô hình thưa.
- **Elastic Net:** kết hợp L1 và L2, vừa có thể tạo hệ số bằng 0 vừa ổn định hơn khi các đặc trưng tương quan.

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Ridge, Lasso và Elastic Net là những cách kiểm soát độ phức tạp trong mô hình hồi quy, đặc biệt khi số đặc trưng lớn hoặc có đa cộng tuyến.

Sau bài học, người học có thể:

1. Giải thích vì sao mô hình hồi quy tuyến tính cần regularization và mối liên hệ giữa bias, variance và overfitting.
2. Viết và diễn giải hàm mục tiêu của Ridge, Lasso và Elastic Net.
3. Phân biệt shrinkage (co nhỏ hệ số) với sparsity (đưa hệ số về 0).
4. Lựa chọn giữa L1, L2 và Elastic Net khi đặc trưng độc lập, tương quan hoặc có số chiều lớn.
5. Chuẩn hóa đặc trưng và tuning alpha, l1_ratio đúng bên trong cross-validation.
6. Đánh giá mô hình bằng baseline, validation, test, phân tích sai số và độ ổn định của hệ số.

## 2. Ôn lại hồi quy tuyến tính và hàm mất mát

### 2.1. Mô hình tuyến tính

Với n quan sát và p đặc trưng, mô hình hồi quy tuyến tính dự đoán:

**ŷᵢ = β₀ + β₁xᵢ₁ + β₂xᵢ₂ + … + βₚxᵢₚ**.

Trong đó:

- **β₀:** hệ số chặn (intercept).
- **βⱼ:** hệ số của đặc trưng j.
- **xᵢⱼ:** giá trị đặc trưng j của quan sát i.
- **ŷᵢ:** giá trị mục tiêu dự đoán.

Có thể viết dạng ma trận:

**ŷ = β₀1 + Xβ**.

### 2.2. Ordinary Least Squares (OLS)

OLS chọn hệ số để giảm tổng bình phương sai số:

**RSS(β) = Σᵢ₌₁ⁿ (yᵢ − ŷᵢ)²**.

Một cách viết loss trung bình là:

**MSE(β) = (1/n) Σᵢ₌₁ⁿ (yᵢ − ŷᵢ)²**.

Nếu số đặc trưng lớn, các cột tương quan mạnh hoặc dữ liệu ít, OLS có thể tạo hệ số lớn và nhạy với thay đổi nhỏ trong tập huấn luyện. Một số tình huống:

- Hai đặc trưng gần như đo cùng một hiện tượng.
- Số đặc trưng gần bằng hoặc lớn hơn số quan sát.
- Có nhiều đặc trưng nhiễu.
- Một vài quan sát làm thay đổi mạnh nghiệm ước lượng.
- Mô hình có quá nhiều bậc tự do so với lượng dữ liệu.

Regularization bổ sung một khoản phạt vào loss để hạn chế các hệ số quá lớn.

### 2.3. Bias và variance

Một mô hình quá đơn giản có thể bỏ lỡ quan hệ thật, dẫn tới **bias cao**. Một mô hình quá linh hoạt có thể học cả nhiễu của tập train, dẫn tới **variance cao**.

Regularization thường làm mô hình đơn giản hơn:

- Hệ số nhỏ lại.
- Mô hình ít nhạy hơn với một số thay đổi của dữ liệu.
- Sai số train có thể tăng.
- Sai số trên dữ liệu chưa thấy có thể giảm nếu mức phạt phù hợp.

Không phải cứ tăng mức phạt là tốt. Phạt quá mạnh khiến hệ số gần 0, mô hình dự đoán thiếu linh hoạt và **underfit**. Mục tiêu là chọn mức điều chuẩn tốt qua validation.

## 3. Ridge regression: điều chuẩn L2

### 3.1. Hàm mục tiêu

Ridge thêm bình phương độ lớn hệ số vào hàm mất mát. Một quy ước thường dùng là:

**J(β) = (1/(2n)) Σᵢ (yᵢ − β₀ − xᵢᵀβ)² + (α/2) Σⱼ βⱼ²**.

Trong đó α ≥ 0 là cường độ điều chuẩn. Hệ số chặn β₀ thường không bị phạt.

- Khi **α = 0**, nghiệm tương ứng OLS theo quy ước này.
- Khi α tăng, hệ số bị co nhỏ mạnh hơn.
- Khi α rất lớn, các hệ số tiến gần 0; mô hình gần với dự đoán quanh intercept.

Một số tài liệu bỏ hệ số 1/2 hoặc dùng tổng RSS thay vì trung bình. Vì vậy con số α không thể so sánh trực tiếp giữa mọi thư viện hoặc mọi quy ước hàm mục tiêu. Khi sử dụng phần mềm, cần đọc đúng định nghĩa tham số của estimator.

### 3.2. Ý nghĩa hình học và shrinkage

Phạt L2 tăng theo bình phương hệ số. Một hệ số có độ lớn gấp đôi sẽ đóng góp khoản phạt gấp bốn lần.

Trong bài toán đã center dữ liệu và không tính intercept vào vector hệ số, nghiệm Ridge có dạng:

**β̂_Ridge = (XᵀX + λI)⁻¹ Xᵀy**,

với λ tương ứng cách viết hàm mục tiêu dùng tổng bình phương sai số. Thành phần λI giúp ma trận ổn định hơn khi XᵀX gần suy biến.

Ridge thường:

- Co nhỏ hầu hết hoặc tất cả hệ số.
- Giữ lại các đặc trưng với hệ số nhỏ thay vì loại hẳn.
- Giảm độ nhạy của hệ số khi các đặc trưng tương quan.
- Phù hợp khi nhiều biến cùng mang tín hiệu dự đoán.

### 3.3. Ví dụ trực giác

Giả sử hai đặc trưng **ad_spend_online** và **ad_spend_search** cùng phản ánh ngân sách quảng cáo và tương quan cao. OLS có thể tạo hai hệ số lớn trái dấu để bù trừ cho nhau. Một thay đổi nhỏ trong mẫu có thể làm hệ số biến động mạnh.

Ridge phạt tổng bình phương hệ số, khuyến khích nghiệm có độ lớn vừa phải. Khi hai biến chia sẻ thông tin, mô hình thường phân bổ trọng số trên cả hai thay vì chọn một biến duy nhất.

Ridge **không thực hiện chọn đặc trưng thưa** theo nghĩa hệ số bằng đúng 0. Nếu cần loại biến tự động, cần Lasso, Elastic Net hoặc một quy trình chọn đặc trưng khác.

### 3.4. Khi nào nên thử Ridge?

- Nhiều đặc trưng có tín hiệu nhỏ nhưng hữu ích.
- Các biến dự báo tương quan mạnh.
- Muốn giảm phương sai của hệ số.
- Không cần mô hình thưa tuyệt đối.
- Số đặc trưng lớn, kể cả trường hợp p lớn hơn n, khi mục tiêu là dự đoán và điều kiện dữ liệu phù hợp.

Ridge vẫn chịu ảnh hưởng của ngoại lệ trong y vì loss thường là bình phương sai số. L2 ở đây phạt **hệ số**, không biến mô hình thành hồi quy robust chống outlier.

## 4. Lasso regression: điều chuẩn L1

### 4.1. Hàm mục tiêu

Lasso dùng tổng trị tuyệt đối của hệ số:

**J(β) = (1/(2n)) Σᵢ (yᵢ − β₀ − xᵢᵀβ)² + α Σⱼ |βⱼ|**.

α ≥ 0 điều khiển cường độ phạt. Intercept thường không bị phạt.

Khi α tăng:

- Các hệ số bị co nhỏ.
- Một số hệ số có thể trở thành **đúng bằng 0**.
- Mô hình trở nên thưa, chỉ giữ một tập con đặc trưng.

### 4.2. Vì sao L1 tạo được hệ số bằng 0?

Trực giác hình học: phạt L2 tạo vùng ràng buộc trơn dạng hình cầu, còn phạt L1 tạo vùng có các góc nằm trên trục tọa độ. Nghiệm tối ưu có thể chạm vào góc, nơi một hoặc nhiều hệ số bằng 0.

~~~text
Minh họa 2 hệ số β1, β2

L2: đường biên tròn             L1: đường biên hình thoi

          β2                              β2
          ^                               ^
       .----- .                        /-----\
     .'         '.                    /       \
----+-------------+----> β1         +---------+----> β1
     '.         .'                    \       /
       '-----'                          \-----/

L1 có các góc trên trục, nơi một hệ số có thể bằng 0.
~~~

Đây là minh họa khái niệm trong hai chiều, không phải biểu đồ theo tỷ lệ.

### 4.3. Ví dụ

Giả sử mô hình có 6 đặc trưng. Sau khi fit Lasso, hệ số là:

| Đặc trưng | Hệ số Lasso |
| --- | ---: |
| Website visits | 0,42 |
| Email opens | 0,00 |
| Customer tenure | -0,31 |
| App sessions | 0,18 |
| Browser ID | 0,00 |
| Support tickets | 0,00 |

Mô hình chỉ giữ ba hệ số khác 0. Đây là tính chất hữu ích khi cần giảm số biến và diễn giải mô hình gọn hơn.

Tuy nhiên, **hệ số bằng 0 không chứng minh đặc trưng vô dụng trong mọi mô hình**. Một biến có thể bị loại vì nó trùng thông tin với biến khác, vì mẫu hiện tại, hoặc vì alpha được chọn. Nếu đặc trưng tương quan mạnh, Lasso có thể chọn một biến và bỏ biến còn lại khá tùy thuộc dữ liệu.

### 4.4. Khi nào nên thử Lasso?

- Muốn mô hình thưa và dễ triển khai hơn.
- Tin rằng chỉ một phần nhỏ đặc trưng thực sự cần thiết.
- Số đặc trưng lớn và cần giảm chiều.
- Cần kết hợp dự đoán với một bước sàng lọc biến.

Lasso có thể không ổn định khi nhiều đặc trưng tương quan cao. Các lần lấy mẫu hoặc fold khác nhau có thể chọn những biến đại diện khác nhau. Khi nhóm biến tương quan cần được giữ cùng nhau, Elastic Net thường là lựa chọn đáng thử.

## 5. Elastic Net: kết hợp L1 và L2

### 5.1. Hàm mục tiêu

Elastic Net kết hợp hai khoản phạt:

**J(β) = (1/(2n)) Σᵢ (yᵢ − β₀ − xᵢᵀβ)² + αr Σⱼ|βⱼ| + (α(1−r)/2) Σⱼβⱼ²**.

Trong đó:

- **α ≥ 0:** cường độ điều chuẩn tổng thể.
- **r ∈ [0,1]:** tỷ lệ L1, thường gọi là l1_ratio.
- **r = 1:** trở thành Lasso theo quy ước hàm mục tiêu trên.
- **r gần 0:** thiên về Ridge.
- **0 < r < 1:** kết hợp tính thưa của L1 với sự ổn định của L2.

Trong scikit-learn, ElasticNet dùng alpha và l1_ratio theo dạng hàm mục tiêu tương ứng. Ridge có cách scale alpha khác, vì vậy không nên lấy cùng một số alpha rồi kết luận mức điều chuẩn của ba estimator giống nhau.

### 5.2. Vì sao Elastic Net hữu ích với các biến tương quan?

L1 có xu hướng chọn một biến trong nhóm biến tương quan và bỏ những biến khác. L2 khuyến khích các hệ số trong nhóm tương quan co lại đồng thời. Kết hợp hai loại phạt có thể:

- Tạo tập đặc trưng thưa.
- Giữ nhóm biến tương quan ổn định hơn Lasso trong nhiều tình huống.
- Hạn chế hệ số quá lớn.
- Cân bằng giữa diễn giải và hiệu năng dự đoán.

Elastic Net không bảo đảm chọn tất cả biến trong một nhóm tương quan. Kết quả còn phụ thuộc dữ liệu, mức tương quan, alpha, l1_ratio và cách chuẩn hóa.

### 5.3. Diễn giải l1_ratio

| l1_ratio | Hành vi gần đúng | Khi nào thử |
| ---: | --- | --- |
| 0,1 | Thành phần L2 chiếm ưu thế | Nhiều biến có tín hiệu, muốn shrinkage ổn định |
| 0,5 | Kết hợp cân bằng hơn | Chưa rõ cần thưa đến mức nào |
| 0,9 | Thành phần L1 chiếm ưu thế | Muốn chọn một tập con nhỏ |
| 1,0 | Lasso | Cần sparsity mạnh |

Các giá trị là ứng viên để tìm kiếm, không phải thang đánh giá chất lượng cố định. Với l1_ratio=0, nên dùng Ridge trực tiếp khi phù hợp thay vì dựa vào ElasticNet với tỷ lệ L1 bằng 0.

## 6. So sánh Ridge, Lasso và Elastic Net

| Tiêu chí | Ridge (L2) | Lasso (L1) | Elastic Net |
| --- | --- | --- | --- |
| Khoản phạt | Σβ² | Σ|β| | Kết hợp L1 và L2 |
| Co nhỏ hệ số | Có | Có | Có |
| Đưa hệ số về đúng 0 | Thường không | Có thể | Có thể |
| Tạo mô hình thưa | Không phải mục tiêu chính | Có | Có |
| Đặc trưng tương quan | Thường phân bổ hệ số ổn định hơn | Có thể chọn một biến đại diện | Thường xử lý nhóm tương quan tốt hơn Lasso |
| Tham số chính | alpha | alpha | alpha, l1_ratio |
| Khi cần nhiều biến nhỏ | Thường phù hợp | Có thể loại quá nhiều biến | Có thể phù hợp |
| Khi cần chọn biến | Không trực tiếp | Phù hợp | Phù hợp |

### 6.1. Ba phương pháp tạo trade-off khác nhau

- **Ridge:** chấp nhận giữ nhiều biến với hệ số nhỏ để ổn định dự đoán.
- **Lasso:** ưu tiên mô hình thưa, có thể loại nhiều hệ số.
- **Elastic Net:** kết hợp shrinkage và sparsity, hữu ích khi nhiều biến có tương quan.

Không có phương pháp tốt nhất cho mọi dữ liệu. Cần đánh giá trên cùng cách chia dữ liệu và metric, đồng thời xem mục tiêu là dự đoán, giảm số biến hay diễn giải.

### 6.2. Regularization không thay thế việc thiết kế đặc trưng

Nếu quan hệ thật có dạng phi tuyến, hồi quy tuyến tính có thể chưa phù hợp. Có thể xây dựng đặc trưng bậc hai, tương tác hoặc spline rồi dùng regularization để kiểm soát số hệ số.

Ví dụ thêm **age_squared** và **income_x_tenure** giúp mô hình biểu diễn quan hệ phong phú hơn. Nhưng khi số đặc trưng tăng, cần regularization và validation phù hợp để tránh overfit.

## 7. Vì sao phải scale đặc trưng trước regularization?

### 7.1. Khoản phạt phụ thuộc đơn vị đo

Giả sử mô hình dùng:

- **income** tính bằng đồng, giá trị hàng triệu.
- **age** tính bằng năm, giá trị vài chục.
- **visits** là số lần truy cập, giá trị hàng trăm.

Nếu không scale, cùng một tác động dự đoán có thể được biểu diễn bằng hệ số rất khác nhau chỉ do đơn vị. Regularization phạt trực tiếp độ lớn của hệ số, nên đặc trưng có đơn vị lớn/nhỏ có thể chịu mức phạt không công bằng.

### 7.2. Standardization

Thường dùng StandardScaler để biến đổi mỗi cột số:

**zⱼ = (xⱼ − μⱼ)/σⱼ**.

Sau đó các hệ số được điều chuẩn trên thang đo tương đương hơn. Khi có outlier đáng kể, có thể thử RobustScaler, nhưng cần đánh giá theo validation.

Không nên mặc định scale mọi cột:

- Mã định danh không phải đại lượng liên tục.
- Cột one-hot có thể cần xử lý riêng.
- Biến nhị phân có thể giữ nguyên hoặc scale theo thiết kế.
- Biến có ý nghĩa vật lý/ngưỡng nghiệp vụ cần cân nhắc khả năng diễn giải.

### 7.3. Scaling target y

Ridge, Lasso và Elastic Net phạt hệ số, nên ý nghĩa của alpha còn phụ thuộc thang đo mục tiêu y. Nếu y đổi từ triệu đồng sang đồng, quy mô hệ số và loss thay đổi.

Có thể giữ y ở đơn vị nghiệp vụ và tuning alpha trên validation; hoặc chuẩn hóa y trong một pipeline có thể inverse-transform dự đoán. Nếu chuẩn hóa target, mọi tham số học từ y phải được fit chỉ trên train của từng fold.

### 7.4. Intercept và hệ số sau khi scale

Với fit_intercept=True, các estimator scikit-learn thường ước lượng intercept riêng và không phạt intercept như các hệ số đặc trưng. Khi scale X, intercept trong không gian biến đổi không còn cùng ý nghĩa số học với intercept trong dữ liệu gốc.

Nếu cần diễn giải hệ số theo đơn vị gốc, phải chuyển đổi đúng theo mean và scale đã học. Không so sánh trực tiếp hệ số của mô hình đã scale với hệ số OLS trên dữ liệu chưa scale.

## 8. Chọn alpha: mức điều chuẩn mạnh hay yếu?

### 8.1. Ảnh hưởng của alpha

- **Alpha nhỏ:** khoản phạt nhẹ, mô hình gần OLS hơn.
- **Alpha vừa:** co hệ số, có thể cải thiện khả năng tổng quát hóa.
- **Alpha lớn:** hệ số co mạnh, có thể underfit.

~~~text
Alpha nhỏ  --------------------->  Alpha lớn
Ít điều chuẩn                       Điều chuẩn mạnh

Hệ số lớn hơn                        Hệ số nhỏ hơn
Mô hình linh hoạt hơn                Mô hình đơn giản hơn
Nguy cơ variance cao                 Nguy cơ bias/underfit cao
~~~

### 8.2. Dùng log-scale để tìm kiếm

Alpha thường được thử trên thang log, ví dụ:

**α ∈ {0,0001; 0,001; 0,01; 0,1; 1; 10; 100}**.

Lý do là hiệu ứng của alpha có thể thay đổi theo bậc độ lớn. Grid tìm kiếm cần bao phủ đủ rộng, sau đó tinh chỉnh quanh vùng tốt.

Không nên mặc định alpha=1 là phù hợp cho mọi tập dữ liệu. Alpha tối ưu phụ thuộc số mẫu, scale X/y, số đặc trưng, mức nhiễu và quy ước loss của estimator.

### 8.3. Chọn l1_ratio cùng alpha

Với Elastic Net, alpha và l1_ratio tương tác. Có thể thử:

- alpha trên log grid.
- l1_ratio trong một tập ứng viên như 0,1; 0,5; 0,7; 0,9; 0,95; 0,99.

Khi l1_ratio rất gần 0, mô hình gần Ridge; khi gần 1, mô hình gần Lasso. Tuning cả hai trong cùng inner CV giúp chọn trade-off phù hợp.

## 9. Cross-validation và chống leakage khi tuning

### 9.1. Fit preprocessing trong từng fold

Không được StandardScaler.fit trên toàn bộ X trước khi cross-validation. Mean và standard deviation của validation sẽ tham gia tiền xử lý.

Tương tự, imputer, encoder và mọi bước học tham số cần đặt trong Pipeline. Nếu dùng feature selection, selector cũng phải nằm trong Pipeline.

### 9.2. GridSearchCV với Pipeline

Ví dụ dưới đây so sánh Ridge, Lasso và Elastic Net trên cùng một thiết kế cross-validation. Dữ liệu giả định là bảng số đã được làm sạch sơ bộ, X là ma trận đặc trưng và y là biến mục tiêu liên tục.

~~~python
import numpy as np

from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.linear_model import Ridge, Lasso, ElasticNet
from sklearn.model_selection import KFold, GridSearchCV

pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("model", Ridge()),
    ]
)

alpha_grid = np.logspace(-4, 2, 13)

param_grid = [
    {
        "model": [Ridge()],
        "model__alpha": alpha_grid,
    },
    {
        "model": [Lasso(max_iter=20000)],
        "model__alpha": np.logspace(-4, 1, 13),
    },
    {
        "model": [ElasticNet(max_iter=20000)],
        "model__alpha": np.logspace(-4, 1, 13),
        "model__l1_ratio": [0.1, 0.5, 0.7, 0.9, 0.95],
    },
]

cv = KFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="neg_root_mean_squared_error",
    cv=cv,
    refit=True,
    n_jobs=-1,
)

search.fit(X, y)

print("Best params:", search.best_params_)
print("Best CV RMSE:", -search.best_score_)
best_model = search.best_estimator_
~~~

**Cách đọc:**

- Mỗi fold fit imputer và scaler riêng trên phần train.
- GridSearchCV thử các estimator và alpha/l1_ratio trong inner CV.
- neg_root_mean_squared_error được dùng vì scikit-learn quy ước scorer cần tối đa hóa; dấu âm được đổi lại thành RMSE dương khi báo cáo.
- best_estimator_ là Pipeline đã được refit trên toàn bộ dữ liệu được truyền vào search sau khi chọn cấu hình.

Nếu mục tiêu là ước lượng không thiên lệch hơn cho cả quy trình lựa chọn mô hình, cần thêm **outer CV** hoặc một external test chưa từng tham gia chọn cấu hình. best_score_ là điểm CV dùng để lựa chọn, không nên mặc nhiên coi là đánh giá cuối độc lập.

### 9.3. Nested CV khi cần đánh giá quy trình tuning

Có thể lồng GridSearchCV vào cross_validate:

~~~python
from sklearn.model_selection import cross_validate

inner_cv = KFold(
    n_splits=4,
    shuffle=True,
    random_state=7,
)

outer_cv = KFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

inner_search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="neg_root_mean_squared_error",
    cv=inner_cv,
    refit=True,
    n_jobs=-1,
)

nested_result = cross_validate(
    estimator=inner_search,
    X=X,
    y=y,
    scoring="neg_root_mean_squared_error",
    cv=outer_cv,
    return_estimator=True,
    n_jobs=1,
)

outer_rmse = -nested_result["test_score"]

print("Outer RMSE từng fold:", outer_rmse)
print("Mean outer RMSE:", outer_rmse.mean())
print("Std outer RMSE:", outer_rmse.std())

for fold, fitted_search in enumerate(
    nested_result["estimator"],
    start=1,
):
    print(
        "Fold", fold,
        "best params:", fitted_search.best_params_,
    )
~~~

Inner CV chọn loại regularization và siêu tham số. Outer CV đánh giá cấu hình được chọn trên outer fold chưa tham gia tuning. Khi báo cáo, dùng các outer scores để mô tả hiệu năng của quy trình.

### 9.4. Chọn splitter phù hợp

Không phải lúc nào KFold ngẫu nhiên cũng phù hợp:

- Dữ liệu hồi quy độc lập: KFold hoặc RepeatedKFold có thể phù hợp.
- Nhiều bản ghi của cùng khách hàng/thiết bị: GroupKFold hoặc GroupShuffleSplit.
- Dự báo tương lai: TimeSeriesSplit hoặc splitter thời gian có gap phù hợp.
- Dữ liệu có thứ tự theo bệnh nhân/nhóm: giữ toàn bộ nhóm trong một fold.

Cả inner và outer CV cần tôn trọng cấu trúc nhóm/thời gian. Nếu chỉ outer CV đúng mà inner CV chia ngẫu nhiên làm rò rỉ, quá trình chọn alpha vẫn có thể sai.

## 10. Đọc hệ số và hiểu giới hạn của chọn biến

### 10.1. Hệ số đã chuẩn hóa

Khi X được standardize, hệ số mô tả thay đổi dự đoán khi đặc trưng tăng một độ lệch chuẩn, giữ các biến khác cố định trong mô hình tuyến tính. Điều này hữu ích để so sánh tương đối trong cùng mô hình, nhưng không tự tạo ra diễn giải nhân quả.

### 10.2. Chuyển hệ số về đơn vị gốc

Nếu:

**zⱼ = (xⱼ − μⱼ)/σⱼ**

và mô hình trong không gian chuẩn hóa là:

**ŷ = β₀' + Σ βⱼ' zⱼ**,

thì hệ số theo đơn vị gốc là:

**βⱼ = βⱼ'/σⱼ**.

Intercept gốc:

**β₀ = β₀' − Σ βⱼ' μⱼ/σⱼ**.

Nếu target y cũng được scale, cần inverse-transform thêm theo cách scale target. Hãy dùng tham số đã fit trên train, không tính lại từ test.

### 10.3. Lasso chọn biến không đồng nghĩa phát hiện nguyên nhân

Nếu Lasso giữ **number_of_support_tickets** và loại **customer_age**, điều đó không chứng minh số ticket gây ra kết quả. Hệ số phụ thuộc:

- Các biến đã đưa vào mô hình.
- Mức tương quan giữa đặc trưng.
- Mẫu huấn luyện.
- Alpha và quy trình tiền xử lý.
- Mục tiêu dự đoán và dạng hàm giả định.

Regularization là công cụ dự đoán và kiểm soát độ phức tạp. Suy luận nhân quả cần thiết kế nghiên cứu, giả định và phương pháp riêng.

### 10.4. Độ ổn định của hệ số

Có thể xem:

- Dấu hệ số có ổn định giữa các fold không?
- Độ lớn hệ số có biến động mạnh không?
- Lasso có chọn cùng một nhóm biến qua các lần lấy mẫu không?
- Những biến được chọn có tương quan cao với biến bị loại không?

Nếu mục tiêu là diễn giải, nên báo độ ổn định và bất định, không chỉ một danh sách hệ số của lần fit cuối.

## 11. Đánh giá sai số và so sánh mô hình

### 11.1. Baseline cần có

Nên so sánh tối thiểu:

1. **DummyRegressor:** dự đoán giá trị trung bình hoặc median của train.
2. **LinearRegression (OLS):** baseline không regularization.
3. **Ridge.**
4. **Lasso.**
5. **Elastic Net.**

Giữ cùng dữ liệu chia, cùng preprocessing phù hợp và cùng metric. Nếu dùng CV, pipeline của mỗi mô hình cần được fit bên trong fold.

### 11.2. Metric hồi quy

| Metric | Ý nghĩa | Điểm cần lưu ý |
| --- | --- | --- |
| MAE | Trung bình trị tuyệt đối sai số | Dễ diễn giải theo đơn vị y, ít nhạy outlier hơn RMSE |
| RMSE | Căn bậc hai trung bình bình phương sai số | Phạt lỗi lớn mạnh hơn |
| R² | Mức cải thiện so với baseline dự đoán trung bình theo định nghĩa chuẩn | Có thể âm trên test; không phải tỷ lệ phần trăm chính xác |
| Median absolute error | Trung vị trị tuyệt đối sai số | Hữu ích khi muốn ít bị một số lỗi cực lớn chi phối |

Regularization thay đổi hệ số, nhưng nếu estimator vẫn tối thiểu hóa squared error, nó không tự biến loss thành robust loss. Nếu y có outlier lớn, có thể thử HuberRegressor hoặc phân tích nguyên nhân dữ liệu.

### 11.3. Phân tích residual

Residual:

**eᵢ = yᵢ − ŷᵢ**.

Nên xem:

- Residual theo giá trị dự đoán.
- Residual theo thời gian.
- Residual theo nhóm khách hàng/sản phẩm.
- Sai số theo vùng giá trị của y.
- Những quan sát có residual lớn nhất.

Nếu residual có cấu trúc rõ, mô hình tuyến tính hoặc feature set có thể thiếu quan hệ phi tuyến, tương tác hoặc biến quan trọng. Tăng/giảm alpha không nhất thiết giải quyết được dạng sai số có cấu trúc.

### 11.4. So sánh độ phức tạp

Ngoài metric, ghi nhận:

- Số hệ số khác 0 với Lasso/Elastic Net.
- Tổng số đặc trưng đầu vào.
- Độ lớn hệ số sau chuẩn hóa.
- Thời gian huấn luyện và suy luận.
- Độ ổn định của hệ số/tập đặc trưng qua folds.
- Khả năng giải thích và vận hành.

Ridge có thể có RMSE tương đương Lasso nhưng giữ nhiều biến; Lasso có thể gọn hơn nhưng lựa chọn biến không ổn định. Mục tiêu kinh doanh quyết định trade-off nào phù hợp.

## 12. Những tình huống đặc biệt và giới hạn

### 12.1. Đặc trưng tương quan mạnh

Ridge thường co các hệ số tương quan cùng nhau. Lasso có thể chọn một biến đại diện, và biến được chọn có thể thay đổi khi dữ liệu thay đổi. Elastic Net thường là ứng viên tốt khi muốn giữ tính thưa mà vẫn xử lý nhóm tương quan ổn định hơn Lasso.

Có thể xem ma trận tương quan, gom nhóm đặc trưng theo ý nghĩa nghiệp vụ và kiểm tra selection stability.

### 12.2. Số đặc trưng lớn hơn số quan sát

Khi p > n, OLS có thể không có nghiệm duy nhất nếu ma trận thiết kế thiếu hạng. Regularization giúp tạo nghiệm được kiểm soát:

- Ridge thường có nghiệm ổn định với alpha dương.
- Lasso có thể tạo nghiệm thưa nhưng lựa chọn biến cần được kiểm tra ổn định.
- Elastic Net cân bằng giữa hai loại phạt.

Nếu số chiều rất lớn, cần chú ý chi phí tính toán và lựa chọn solver phù hợp.

### 12.3. Biến category và one-hot

Sau OneHotEncoder, có thể có nhiều cột nhị phân. Regularization giúp kiểm soát hệ số, nhưng cần xem:

- Nhóm category có nhiều mức.
- Mức tham chiếu và intercept.
- Các dummy có quan hệ phụ thuộc tuyến tính.
- Scaling dummy có làm thay đổi ý nghĩa hệ số hoặc độ phạt không.

Không nên scale mọi cột one-hot như cột liên tục mà không cân nhắc. Pipeline/ColumnTransformer giúp xử lý riêng numeric và categorical.

### 12.4. Outlier trong X và y

- Outlier trong X có thể ảnh hưởng mạnh tới leverage và hệ số.
- Outlier trong y có thể tạo residual lớn và ảnh hưởng mạnh vì squared loss.
- L2 regularization phạt hệ số chứ không phạt residual theo dạng robust.
- RobustScaler thay đổi thống kê scale, nhưng không tự xử lý outlier.
- Có thể xem Huber loss, kiểm tra nguồn dữ liệu, log transform hoặc phương pháp robust nếu phù hợp.

### 12.5. Tuyến tính không có nghĩa chỉ dùng đường thẳng trên từng biến gốc

Có thể mở rộng đặc trưng:

- PolynomialFeatures.
- Interaction terms.
- Spline basis.
- Logarithm hoặc biến đổi theo nghiệp vụ.

Sau khi tạo nhiều đặc trưng, regularization giúp kiểm soát số hệ số. Tuy nhiên, mọi bước học tham số hoặc lựa chọn dựa trên dữ liệu vẫn cần được fit bên trong CV.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không scale đặc trưng trước L1/L2 | Hệ số chịu phạt không công bằng do khác đơn vị | Scale numeric features trong Pipeline |
| Fit scaler trên toàn bộ dữ liệu trước CV | Leakage từ validation/test | Fit trong từng fold bằng Pipeline |
| So sánh cùng alpha số học giữa Ridge và Lasso | Tham số có quy ước hàm mục tiêu khác nhau | Tuning riêng theo estimator |
| Nghĩ Ridge sẽ loại đặc trưng | Hệ số thường chỉ co nhỏ, không về 0 | Dùng Lasso/Elastic Net nếu cần sparsity |
| Nghĩ Lasso luôn chọn đúng biến quan trọng | Tập biến có thể bất ổn khi tương quan | Kiểm tra stability và kiến thức nghiệp vụ |
| Dùng alpha rất lớn vì muốn hệ số nhỏ | Mô hình underfit | Tuning alpha bằng CV |
| Chọn alpha bằng test | Test bị dùng trong quyết định | Inner CV hoặc validation; test chỉ đánh giá cuối |
| Báo best_score_ của GridSearchCV như điểm độc lập | Điểm đã được tối ưu trong quá trình chọn | Nested CV hoặc external test |
| Bỏ qua l1_ratio trong Elastic Net | Không kiểm soát được trade-off L1/L2 | Tuning alpha và l1_ratio cùng nhau |
| Coi hệ số khác 0 là quan hệ nhân quả | Diễn giải sai bản chất dự đoán | Phân biệt liên hệ và nhân quả |
| Dùng squared loss rồi cho rằng đã robust với y outlier | Residual lớn vẫn bị phạt bình phương | Kiểm tra Huber/MAE hoặc xử lý nguồn |
| Không xem residual | Bỏ sót phi tuyến, drift hoặc nhóm lỗi | Phân tích residual theo thời gian và nhóm |
| Chia ngẫu nhiên dữ liệu thời gian | Đánh giá lạc quan | Dùng time-aware split |
| Bỏ qua đơn vị của target | Alpha khó diễn giải và tuning không phù hợp | Ghi đơn vị y, cân nhắc scale target trong CV |

## 14. Quy trình thực hành chọn regularization

1. **Xác định mục tiêu:** ưu tiên dự đoán chính xác, mô hình thưa, ổn định hệ số hay dễ giải thích?
2. **Khảo sát dữ liệu:** số mẫu, số đặc trưng, missing, outlier, tương quan và phân phối mục tiêu.
3. **Xây baseline:** DummyRegressor và OLS.
4. **Xây preprocessing:** imputation, encoding, scaling phù hợp theo loại cột.
5. **Đặt estimator trong Pipeline:** Ridge, Lasso hoặc Elastic Net.
6. **Thiết kế validation:** KFold cho mẫu độc lập; GroupKFold cho nhóm; TimeSeriesSplit cho thời gian.
7. **Tuning:** tìm alpha; với Elastic Net tìm cả l1_ratio.
8. **Đánh giá độc lập:** dùng outer CV hoặc external test cho hiệu năng cuối.
9. **Phân tích:** metric, residual, số hệ số khác 0, stability và thời gian.
10. **Chọn theo yêu cầu:** không chỉ dựa vào một con số RMSE nếu mô hình còn yêu cầu diễn giải hoặc vận hành.
11. **Fit mô hình cuối:** chạy tìm kiếm trên toàn bộ dữ liệu phát triển sau khi đã chốt quy trình.
12. **Lưu artifact:** preprocessing, estimator, feature schema, tham số, phiên bản dữ liệu và quy trình đánh giá.

## 15. Bài tập tự luyện

### Bài 1 — Phân biệt L1 và L2

Một mô hình có 8 đặc trưng. Sau khi điều chuẩn:

- Ridge trả về 8 hệ số khác 0 nhưng nhỏ hơn OLS.
- Lasso trả về 3 hệ số khác 0, 5 hệ số bằng 0.

1. Mô tả điều gì đã xảy ra với Ridge.
2. Vì sao Lasso có thể tạo hệ số đúng bằng 0?
3. Có thể kết luận 5 biến bị Lasso loại là không có ý nghĩa trong mọi mô hình không?

### Bài 2 — Chọn phương pháp theo dữ liệu

Đề xuất mô hình nên thử đầu tiên và giải thích:

1. 100 đặc trưng đều có tín hiệu nhỏ, nhiều cặp tương quan; mục tiêu ưu tiên dự đoán ổn định.
2. 2.000 đặc trưng, tin rằng chỉ một nhóm nhỏ liên quan; cần mô hình thưa.
3. 300 đặc trưng theo nhóm tương quan, muốn chọn biến nhưng tránh lựa chọn quá bất ổn.
4. Chỉ có 40 đặc trưng, cần baseline dễ diễn giải và dữ liệu tương đối ít.

### Bài 3 — Tính Elastic Net penalty

Một mô hình có hệ số:

**β = [2, -1, 0,5]**, alpha = 2 và l1_ratio = 0,75.

Dùng công thức penalty:

**P(β) = αr Σ|βⱼ| + (α(1−r)/2)Σβⱼ²**.

1. Tính tổng trị tuyệt đối hệ số.
2. Tính tổng bình phương hệ số.
3. Tính penalty L1, penalty L2 và tổng penalty Elastic Net.

### Bài 4 — Tại sao phải scale?

Hai đặc trưng có cùng mức quan trọng về nghiệp vụ:

- income tính bằng đồng, giá trị hàng triệu.
- age tính bằng năm, giá trị vài chục.

1. Vì sao regularization trên dữ liệu chưa scale có thể đối xử không công bằng với hệ số?
2. StandardScaler giải quyết phần nào vấn đề?
3. Có nên áp dụng StandardScaler cho mã định danh khách hàng không? Vì sao?

### Bài 5 — Phát hiện leakage trong tuning

Một nhóm fit StandardScaler trên toàn bộ X, sau đó dùng GridSearchCV để chọn alpha của Lasso.

1. Vì sao GridSearchCV không tự sửa được leakage này?
2. Sửa pipeline như thế nào?
3. Nếu muốn báo cáo hiệu năng của cả quá trình chọn alpha, nên dùng thiết kế nào?

### Bài 6 — Đọc kết quả mô hình

Một thử nghiệm có kết quả outer CV:

| Mô hình | Mean RMSE | Số hệ số khác 0 |
| --- | ---: | ---: |
| Ridge | 12,1 | 50 |
| Lasso | 12,8 | 9 |
| Elastic Net | 12,2 | 15 |

1. Mô hình nào có RMSE thấp nhất?
2. Mô hình nào tạo tập hệ số thưa nhất?
3. Nếu yêu cầu vận hành là mô hình gọn, dễ giải thích nhưng sai số không được tăng quá nhiều, cần xem xét điều gì trước khi chọn?
4. Vì sao không nên chỉ nhìn mean RMSE mà bỏ qua độ phân tán giữa outer folds?

---

## 16. Đáp án tự đối chiếu

**Bài 1.**

1. Ridge co nhỏ cả 8 hệ số để hạn chế độ phức tạp, nhưng thường không ép hệ số về đúng 0.
2. L1 có vùng phạt hình thoi với các góc trên trục tọa độ; nghiệm tối ưu có thể nằm tại điểm một số hệ số bằng 0.
3. **Không.** Biến có thể trùng thông tin với biến khác, không được chọn trong mẫu hiện tại hoặc bị loại do alpha; không thể suy ra vô dụng trong mọi mô hình hay không có quan hệ nhân quả.

**Bài 2.**

1. **Ridge** là ứng viên đầu tiên vì nhiều biến đều có tín hiệu và tương quan; L2 thường co hệ số ổn định hơn.
2. **Lasso** là ứng viên phù hợp vì có thể tạo mô hình thưa.
3. **Elastic Net** đáng thử vì kết hợp L1/L2, có thể chọn biến và xử lý nhóm tương quan ổn định hơn Lasso trong nhiều tình huống.
4. Bắt đầu với **OLS và Ridge**; so sánh trên validation, cân nhắc Lasso nếu thực sự cần chọn biến. Dữ liệu ít làm việc đánh giá cần thận trọng.

**Bài 3.**

- Tổng trị tuyệt đối: **2 + 1 + 0,5 = 3,5**.
- Tổng bình phương: **4 + 1 + 0,25 = 5,25**.
- Penalty L1: **2 × 0,75 × 3,5 = 5,25**.
- Penalty L2: **[2 × (1−0,75)/2] × 5,25 = 0,25 × 5,25 = 1,3125**.
- Tổng penalty Elastic Net: **5,25 + 1,3125 = 6,5625**.

**Bài 4.**

1. Regularization phạt độ lớn hệ số, nhưng hệ số phụ thuộc đơn vị đo; cùng mức ảnh hưởng có thể được biểu diễn bằng hệ số rất khác nhau.
2. StandardScaler đưa các cột về thang đo dựa trên mean/std của train, giúp khoản phạt so sánh hệ số công bằng hơn.
3. **Không.** ID là mã định danh, chênh lệch số học giữa hai ID không biểu diễn khoảng cách hay mức độ. Thường loại ID hoặc xử lý như category nếu có ý nghĩa.

**Bài 5.**

1. GridSearchCV chỉ điều khiển các bước nằm trong estimator được truyền vào; scaler đã fit trước đó nên thống kê validation vẫn đã ảnh hưởng dữ liệu.
2. Đặt StandardScaler và Lasso trong cùng Pipeline, rồi đưa Pipeline vào GridSearchCV.
3. Dùng **nested cross-validation**: inner CV chọn alpha, outer CV đánh giá quy trình; hoặc giữ một external test chưa từng được dùng để lựa chọn.

**Bài 6.**

1. **Ridge** có mean RMSE thấp nhất: 12,1.
2. **Lasso** thưa nhất với 9 hệ số khác 0.
3. Xem độ chênh RMSE có chấp nhận được theo ngưỡng nghiệp vụ không; kiểm tra độ ổn định của các biến được chọn, độ phân tán outer folds, khả năng giải thích và chi phí vận hành. Elastic Net cũng là ứng viên cân bằng với 15 hệ số khác 0 và RMSE 12,2.
4. Mean có thể che giấu một số fold có lỗi lớn hoặc hiệu năng không ổn định. Cần báo điểm từng fold và độ phân tán; nếu fold có cấu trúc nhóm/thời gian, xem lỗi theo nhóm hoặc giai đoạn.

## 17. Ghi nhớ

- **Ridge** dùng L2 để co nhỏ hệ số và thường ổn định hơn khi nhiều đặc trưng tương quan.
- **Lasso** dùng L1, có thể đưa một số hệ số về 0 và tạo mô hình thưa.
- **Elastic Net** kết hợp L1/L2, có thể cân bằng sparsity với sự ổn định trong nhóm biến tương quan.
- Alpha điều khiển cường độ regularization; Elastic Net còn có l1_ratio để điều khiển tỷ lệ L1/L2.
- Scale đặc trưng số trước regularization và fit mọi preprocessing trong từng fold.
- Tuning alpha/l1_ratio bằng inner CV; dùng outer CV hoặc external test để đánh giá quy trình đã lựa chọn.
- Hệ số được chọn không chứng minh quan hệ nhân quả; cần xem độ ổn định, residual và bối cảnh nghiệp vụ.
- So sánh mô hình bằng metric, độ phân tán, số hệ số khác 0, khả năng diễn giải và chi phí triển khai.

Ridge, Lasso và Elastic Net đều kiểm soát độ phức tạp bằng cách hạn chế hệ số. Lựa chọn phù hợp phụ thuộc vào việc bài toán cần **giữ nhiều tín hiệu nhỏ, tạo mô hình thưa hay cân bằng hai mục tiêu**, và phải được xác nhận bằng quy trình validation không rò rỉ thông tin.
