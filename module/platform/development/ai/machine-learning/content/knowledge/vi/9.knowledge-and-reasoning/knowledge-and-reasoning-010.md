# Kết hợp hệ luật với mô hình học máy trong hệ thống thực tế

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **sự kiện, luật, suy diễn logic** với **ước lượng xác suất từ mô hình học máy**.
2. Xác định phần nào của một yêu cầu nghiệp vụ nên triển khai bằng **ràng buộc cứng**, phần nào nên dùng mô hình dự đoán và phần nào cần con người phê duyệt.
3. Thiết kế luồng xử lý **kiểm tra dữ liệu → áp dụng luật → suy luận/dự đoán → áp dụng chính sách quyết định → ghi nhận dấu vết**, có quy tắc ưu tiên rõ ràng.
4. Cài đặt một ví dụ nhỏ kết hợp hệ luật với bộ phân loại xác suất, phân biệt dữ liệu thiếu, lỗi mô hình và kết quả bị từ chối bởi quy tắc nghiệp vụ.
5. Đánh giá cả **chất lượng dự đoán** lẫn **tính đúng đắn của quyết định cuối**, kiểm soát thay đổi phiên bản luật, mô hình và hợp đồng dữ liệu.

Bài thuộc chương **Tri thức và suy luận** của module **AI_MACHINE_LEARNING**. Phạm vi module bao gồm chuyển bài toán thực tế thành tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình cổ điển, phân tích sai số và khả năng khái quát hóa. Bài này tập trung vào cách nối **tri thức nghiệp vụ được biểu diễn tường minh** với **tri thức thống kê được học từ dữ liệu** để phục vụ một quyết định có thể kiểm tra và giải thích.

## 1. Vì sao một mô hình dự đoán tốt chưa đủ để ra quyết định?

Giả sử nền tảng học tập muốn đề xuất những người học nên được cố vấn liên hệ hỗ trợ. Mô hình ước lượng xác suất người học **không hoạt động trong 14 ngày tiếp theo**. Nhưng ngay cả một dự đoán có nguy cơ cao cũng chưa trả lời hết những câu hỏi:

- Người học còn tham gia chương trình không?
- Người học có đồng ý được liên hệ theo kênh đó không?
- Người học đã được liên hệ trong bảy ngày vừa qua chưa?
- Hồ sơ có đủ thông tin đáng tin cậy để sử dụng dự đoán không?
- Nếu mô hình không khả dụng, hệ thống cần xử lý như thế nào?

Đó là những câu hỏi mà **quy tắc nghiệp vụ và kiểm tra dữ liệu** có thể xử lý rõ ràng. Mô hình học máy phù hợp hơn với câu hỏi **nguy cơ ngừng hoạt động là bao nhiêu**, dựa trên mẫu hành vi trong dữ liệu lịch sử.

Một hệ thống kết hợp tốt giữ nguyên ý nghĩa của cả hai loại kết quả:

> **Luật xác định những điều kiện phải tuân thủ và các trường hợp ngoại lệ đã được quy định. Mô hình ước lượng những điều chưa chắc chắn từ dữ liệu. Chính sách quyết định sử dụng cả hai để chọn hành động.**

Không nên hiểu xác suất mô hình bằng 0,82 là sự thật chắc chắn rằng người học sẽ ngừng học; càng không được để điểm cao tự động vượt qua một điều kiện bắt buộc như thiếu quyền liên hệ.

## 2. Hai cơ chế suy luận bổ sung cho nhau

### Hệ luật: tri thức tường minh và suy diễn

Một luật thường có dạng:

\[
\text{IF điều kiện THEN kết luận hoặc hành động}.
\]

Ví dụ:

~~~text
R1: IF người học không còn tham gia
    THEN không đưa vào danh sách liên hệ.

R2: IF chưa có xác nhận được phép liên hệ
    THEN tạm giữ để xác minh.

R3: IF đã liên hệ trong 7 ngày gần đây
    THEN hoãn tạo yêu cầu liên hệ mới.
~~~

Trong một **hệ luật**, các sự kiện có thể đến từ dữ liệu nghiệp vụ; bộ suy diễn kiểm tra điều kiện, rút ra sự kiện mới hoặc đưa ra hành động. Với nhiều luật nối tiếp nhau, cần biết luật nào được kích hoạt, luật nào có quyền ưu tiên và kết luận được tạo từ những dữ kiện nào.

Ví dụ về suy diễn chuỗi:

~~~text
Đã hoàn thành học phần A.
Học phần B yêu cầu hoàn thành A.
→ Người học thỏa điều kiện tiên quyết của B.
~~~

Suy diễn ấy chỉ đúng khi dữ liệu về việc hoàn thành A **được xác minh** và luật tiên quyết đầy đủ. Một giá trị không có trong hồ sơ không nhất thiết có nghĩa là “chưa hoàn thành”: hệ thống có thể chưa đồng bộ dữ liệu.

### Mô hình học máy: ước lượng từ mẫu dữ liệu

Một bộ phân loại xác suất học hàm:

\[
\hat p_{\theta}(x)
=P_{\theta}(Y=1\mid X=x),
\]

với \(x\) là vector đặc trưng và \(Y=1\) là nhãn biến cố đang quan tâm. Ví dụ:

- Đầu vào: số phiên học trong bảy ngày qua, số ngày từ lần hoạt động gần nhất, điểm quiz gần đây.
- Đầu ra: \(\hat p_\theta(x)\in[0,1]\), là xác suất mô hình ước lượng cho biến cố **ngừng hoạt động trong 14 ngày tới**.
- Dữ liệu huấn luyện: các ảnh chụp trạng thái tại thời điểm \(t_0\) và nhãn xác minh từ giai đoạn \((t_0,t_0+14\text{ ngày}]\).

Mô hình chỉ học được những mối quan hệ có trong dữ liệu và giả định huấn luyện. Nếu hành vi thay đổi, nhãn sai hoặc có rò rỉ dữ liệu tương lai, xác suất ấy có thể kém đáng tin cậy. Mô hình không tự biết một quy định mới về liên hệ người học trừ khi hệ thống **cập nhật luật/chính sách** hoặc cho mô hình tiếp cận thông tin phù hợp.

### So sánh lựa chọn

| Tiêu chí | Hệ luật | Mô hình học máy |
|---|---|---|
| Nguồn tri thức | Quy định, chuyên gia, ràng buộc xác định | Dữ liệu có nhãn hoặc dữ liệu quan sát |
| Đầu ra | Kết luận logic, trạng thái, hành động | Nhãn, xác suất, điểm số hoặc dự báo |
| Điểm mạnh | Rõ điều kiện, dễ truy vết khi luật đơn giản, phù hợp điều kiện cứng | Khái quát mẫu thống kê, thích ứng quan hệ phức tạp |
| Hạn chế | Khó bao phủ vô số ngoại lệ; luật dễ xung đột khi mở rộng | Dự đoán có sai số; phụ thuộc chất lượng dữ liệu, drift và calibration |
| Kiểm thử | Ca đúng/sai, xung đột, độ bao phủ, kiểm tra bất biến | Train/validation/test, metric dự báo, phân tích lỗi |
| Thay đổi | Thay logic và thứ tự ưu tiên của luật | Thay dữ liệu/đặc trưng/mô hình/ngưỡng |

Hệ luật phức tạp cũng có thể khó giải thích hoặc khó bảo trì; mô hình đơn giản như logistic regression có thể khá dễ diễn giải. Vì thế không nên khẳng định “mọi luật đều minh bạch” hay “mọi mô hình đều là hộp đen”.

## 3. Những kiểu kết hợp thường gặp

| Kiểu kết hợp | Luồng xử lý | Trường hợp thích hợp |
|---|---|---|
| **Luật trước mô hình** | Kiểm tra đủ điều kiện → chỉ chấm điểm trường hợp hợp lệ | Loại yêu cầu sai schema, không có quyền sử dụng hoặc vi phạm điều kiện cứng |
| **Mô hình trước luật quyết định** | Tính xác suất → dùng ngưỡng và điều kiện nghiệp vụ để chọn hành động | Chọn mức ưu tiên hỗ trợ, gắn nhãn cần chuyên gia xem xét |
| **Luật bổ trợ cho đặc trưng** | Suy diễn các sự kiện hợp lệ từ nguồn dữ liệu → tạo đặc trưng cho mô hình | Tri thức tiên quyết, nhóm đối tượng hoặc trạng thái quy trình |
| **Mô hình tạo bằng chứng cho hệ suy luận** | Mô hình nhận diện/xếp hạng → luật kiểm tra, hợp nhất và quyết định | Trích xuất dữ kiện từ văn bản rồi kiểm tra tính nhất quán |
| **Mô hình hỗ trợ xử lý ngoại lệ** | Luật chính xử lý trường hợp phổ biến → mô hình gợi ý khi có nhiều phương án | Sắp thứ tự yêu cầu khó, ưu tiên điều tra khi nhân lực hữu hạn |
| **Con người trong vòng quyết định** | Luật + mô hình tạo đề xuất → người có thẩm quyền xác nhận | Quyết định có tác động lớn hoặc dữ liệu chưa đáng tin |

Một kiến trúc đơn giản nhưng thực dụng:

~~~mermaid
flowchart TD
    A["Sự kiện từ hệ thống học tập<br/>kèm thời điểm và nguồn"] --> B["Kiểm tra schema, miền giá trị, độ mới"]
    B --> C{"Có dữ liệu hợp lệ?"}
    C -->|"Không/Chưa biết"| H["Giữ lại để xác minh"]
    C -->|"Có"| D["Hệ luật trước dự đoán<br/>điều kiện cứng, quyền liên hệ, cooldown"]
    D -->|"Không được xử lý"| I["Không liên hệ hoặc hoãn"]
    D -->|"Được xử lý"| E["Pipeline học máy<br/>tiền xử lý + mô hình đã huấn luyện"]
    E --> F["Xác suất dự đoán<br/>và phiên bản mô hình"]
    F --> G["Luật quyết định sau dự đoán<br/>ngưỡng, ưu tiên, ngoại lệ"]
    G --> J["Danh sách đề xuất cho cố vấn"]
    H --> K["Nhật ký quyết định và reason codes"]
    I --> K
    J --> K
~~~

Trong kiến trúc này, việc ra quyết định là **một chuỗi thao tác có thứ tự**. Ghi đủ dữ kiện, phiên bản, mã lý do và nhánh xử lý giúp tìm lại tại sao hai trường hợp có xác suất giống nhau nhưng được xử lý khác nhau.

## 4. Phát biểu bài toán kết hợp một cách chính xác

Tại thời điểm \(t_0\), giả sử có các biến:

- \(e\): người học còn tham gia chương trình, nhận giá trị đúng/sai/chưa biết.
- \(c\): có quyền liên hệ phù hợp, đúng/sai/chưa biết.
- \(r\): đã liên hệ trong bảy ngày gần đây, đúng/sai/chưa biết.
- \(d\): số ngày kể từ hoạt động gần nhất.
- \(s\): số phiên học trong bảy ngày gần nhất.
- \(q\): điểm quiz gần nhất (có thể thiếu và được điền bằng giá trị học từ **train**).
- \(p=\hat p_\theta(d,s,q)\): nguy cơ ngừng hoạt động trong 14 ngày tới, nếu được phép tính.

Đầu ra nghiệp vụ **không phải** chỉ là xác suất \(p\), mà là một trong các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| **NO_CONTACT** | Không tạo yêu cầu liên hệ vì không tham gia hoặc không được phép liên hệ |
| **HOLD_DATA** | Giữ để xác minh vì thiếu/không hợp lệ dữ liệu cần thiết |
| **DEFER** | Hoãn vì đã liên hệ gần đây |
| **MANUAL_REVIEW** | Đưa cho cố vấn xem xét theo một điều kiện định trước |
| **QUEUE_HIGH** | Đưa vào hàng đợi hỗ trợ mức ưu tiên cao theo mô hình |
| **QUEUE_NORMAL** | Đưa vào hàng đợi hỗ trợ thông thường theo mô hình |
| **MONITOR** | Chưa tạo yêu cầu hỗ trợ mới, tiếp tục theo dõi |
| **HOLD_MODEL** | Không có kết quả mô hình hợp lệ, cần xử lý lỗi hoặc chuyển sang quy trình dự phòng |

### Thứ tự ưu tiên của luật

Đối với **ví dụ giả định** này, hệ thống áp dụng quy tắc theo đúng thứ tự:

| Ưu tiên | Điều kiện | Kết quả |
|---:|---|---|
| 1 | \(e=\text{false}\) **hoặc** \(c=\text{false}\) | NO_CONTACT, không cần mô hình |
| 2 | \(e\) hoặc \(c\) chưa xác định | HOLD_DATA |
| 3 | \(r=\text{true}\) | DEFER, tránh liên hệ lặp |
| 4 | \(r\) chưa xác định hoặc thông tin số cần thiết không hợp lệ | HOLD_DATA |
| 5 | \(d\ge14\) ngày | MANUAL_REVIEW; không cần mô hình để nhận diện tình huống này |
| 6 | Mô hình lỗi/không trả xác suất hợp lệ | HOLD_MODEL |
| 7 | \(p\ge0{,}70\) | QUEUE_HIGH |
| 8 | \(0{,}45\le p<0{,}70\) | QUEUE_NORMAL |
| 9 | \(p<0{,}45\) | MONITOR |

Các ngưỡng **0,45** và **0,70**, quy tắc 14 ngày và điều kiện cooldown 7 ngày chỉ phục vụ **giảng dạy**. Khi xây hệ thống thực, chúng phải được thiết kế dựa trên mục tiêu, quyền liên hệ, năng lực cố vấn, dữ liệu kiểm định và chi phí của từng loại lỗi.

**MANUAL_REVIEW không có nghĩa gửi tin ngay**; đó là một mục trong danh sách để con người kiểm tra. Tương tự, QUEUE_HIGH là mức ưu tiên phục vụ quy trình hỗ trợ, không phải kết luận chắc chắn về trạng thái người học.

### Vì sao cần xác định thứ tự?

Giả sử một người học có \(p=0{,}91\) nhưng **không đồng ý liên hệ**. Nếu quy tắc “nguy cơ cao → gửi tin” được áp dụng trước, hệ thống sẽ vi phạm điều kiện bắt buộc. Vì vậy luật về quyền liên hệ có **ưu tiên cao hơn** luật dựa trên xác suất.

Ta có thể mô tả quyết định kết hợp dưới dạng:

\[
a(x)=
\begin{cases}
R_{\mathrm{hard}}(x),&\text{nếu có điều kiện cứng quyết định kết quả},\\
R_{\mathrm{threshold}}(\hat p_\theta(x),x),
    &\text{khi đầu vào đủ điều kiện và dự đoán hợp lệ},\\
\text{HOLD},&\text{khi thiếu dữ liệu hoặc mô hình không sẵn sàng}.
\end{cases}
\]

Trong triển khai, biểu thức này phải được cụ thể hóa thành **quy tắc ưu tiên không mơ hồ**. “HOLD” ở công thức là nhóm trạng thái tạm giữ, tương ứng HOLD_DATA hoặc HOLD_MODEL trong bảng.

## 5. Tri thức chưa biết khác với tri thức sai

Một khó khăn quan trọng khi kết hợp hệ luật và học máy là **ý nghĩa của dữ liệu thiếu**.

| Trường dữ liệu | Giá trị | Cách diễn giải |
|---|---|---|
| Quyền liên hệ | false | Đã xác định không được liên hệ |
| Quyền liên hệ | true | Đã xác định có quyền liên hệ theo chính sách hiện hành |
| Quyền liên hệ | unknown | Chưa có bằng chứng đủ tin cậy để kết luận true hoặc false |
| Điểm quiz | thiếu nhưng được phép thiếu | Có thể cho pipeline xử lý bằng imputer đã fit |
| Số ngày không hoạt động | thiếu | Không đủ cơ sở áp dụng luật 14 ngày hoặc tính đặc trưng mô hình |

Trong suy luận logic, có thể dùng **logic ba giá trị** (*true, false, unknown*) hoặc quy ước quản lý sự kiện được định nghĩa rõ. Không được tự động đổi mọi unknown thành false, đặc biệt khi false và unknown dẫn đến hai hành động khác nhau.

**Closed-world assumption** thường diễn giải “không có sự kiện trong cơ sở tri thức” như “sự kiện đó sai”. Cách này hữu ích ở một số hệ thống dữ liệu đầy đủ có quy ước nhất quán nhưng có thể nguy hiểm khi dữ liệu được đồng bộ bất đồng bộ, log bị mất hoặc quyền liên hệ chưa xác nhận.

Với ví dụ này, unknown ở các điều kiện cứng dẫn đến **HOLD_DATA**. Một giá trị thiếu của điểm quiz được phép đi qua **imputer** đã huấn luyện vì đây là đặc trưng mô hình, miễn là chính sách chất lượng dữ liệu cho phép. Hai cách xử lý thiếu này phục vụ **hai loại ý nghĩa khác nhau**.

## 6. Ví dụ Python: huấn luyện mô hình và ghép luật ra quyết định

Đoạn mã sau là ví dụ **có thể chạy với Python 3.10+, NumPy, pandas và scikit-learn**. Dữ liệu được tạo ngẫu nhiên để minh họa; không có thông tin người học thật. Cách chia ngẫu nhiên ở đây chỉ dùng cho bộ dữ liệu tổng hợp; dữ liệu sản phẩm dự báo tương lai cần phép chia theo thời gian và/hoặc nhóm người học phù hợp.

### Bước 1 — Huấn luyện pipeline phân loại xác suất

~~~python
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# Dữ liệu tổng hợp: giả sử các mẫu đều thuộc quần thể đủ điều
# kiện được chấm điểm, với số ngày không hoạt động < 14.
rng = np.random.default_rng(17)
n = 600
FEATURES = ["days_since_activity", "sessions_7d", "quiz_score"]
X = pd.DataFrame({
    "days_since_activity": rng.integers(0, 14, size=n),
    "sessions_7d": rng.integers(0, 10, size=n),
    "quiz_score": rng.uniform(0, 100, size=n),
})
X.loc[[4, 27, 113], "quiz_score"] = np.nan

# Nhãn 1: không có hoạt động trong 14 ngày sau mốc t0.
# Chỉ là quy tắc tạo dữ liệu giả, không phải quan hệ thực tế.
z = (-0.8 + 0.25 * X["days_since_activity"]
     - 0.33 * X["sessions_7d"]
     - 0.008 * (X["quiz_score"].fillna(50) - 50))
prob_for_simulation = 1.0 / (1.0 + np.exp(-z))
y = rng.binomial(1, prob_for_simulation)

X_train, X_valid, y_train, y_valid = train_test_split(
    X[FEATURES], y, test_size=0.25,
    random_state=17, stratify=y,
)

preprocess = ColumnTransformer([
    ("numeric", Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ]), FEATURES),
])
model = Pipeline([
    ("preprocess", preprocess),
    ("classifier", LogisticRegression(max_iter=400, random_state=17)),
])
model.fit(X_train, y_train)  # imputer/scaler chỉ fit trên train

classes = list(model.named_steps["classifier"].classes_)
positive_index = classes.index(1)
validation_prob = model.predict_proba(X_valid)[:, positive_index]
baseline_prob = np.full(len(y_valid), float(y_train.mean()))

print("Log-loss model (synthetic):",
      round(log_loss(y_valid, validation_prob, labels=[0, 1]), 4))
print("Log-loss baseline (synthetic):",
      round(log_loss(y_valid, baseline_prob, labels=[0, 1]), 4))
~~~

Điều quan trọng:

- Chỉ dùng những đặc trưng **có sẵn tại thời điểm \(t_0\)**. Không cho dữ liệu tương lai lọt vào mô hình chỉ vì biến cố tương lai được dùng làm nhãn.
- Các bước điền thiếu và chuẩn hóa nằm trong **Pipeline** để thống kê tính từ train được sử dụng lại chính xác khi suy luận.
- Thứ tự lớp xác suất được lấy từ **classes_**, không suy đoán rằng cột thứ hai luôn là “có nguy cơ” trong mọi bài toán.
- **Log-loss** đánh giá chất lượng xác suất; nếu hệ thống hành động theo ngưỡng, còn phải kiểm tra precision, recall, calibration và năng lực xử lý hàng đợi.
- Ngưỡng quyết định nên được chọn trên tập validation và đánh giá lại trên **test độc lập**. Ví dụ ở đây chưa cung cấp bằng chứng lựa chọn ngưỡng hay khả năng tổng quát hóa, nên các ngưỡng cố định ở phần sau chỉ là minh họa.

### Bước 2 — Kết hợp luật cứng, mô hình và luật sau dự đoán

~~~python
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Case:
    learner_id: str
    enrolled: bool | None
    consent_contact: bool | None
    contacted_recently: bool | None
    days_since_activity: int | None
    sessions_7d: int | None
    quiz_score: float | None  # cho phép thiếu: imputer xử lý


@dataclass(frozen=True)
class Decision:
    action: str
    risk_probability: float | None
    reason_code: str


def decide(case: Case, fitted_model) -> Decision:
    # R1: điều kiện từ chối có ưu tiên cao nhất.
    if case.enrolled is False:
        return Decision("NO_CONTACT", None, "NOT_ENROLLED")
    if case.consent_contact is False:
        return Decision("NO_CONTACT", None, "NO_CONTACT_CONSENT")

    # R2: không suy unknown thành true.
    if case.enrolled is not True or case.consent_contact is not True:
        return Decision("HOLD_DATA", None, "ELIGIBILITY_UNKNOWN")

    # R3: tránh liên hệ quá gần lần trước.
    if case.contacted_recently is True:
        return Decision("DEFER", None, "CONTACT_COOLDOWN")
    if case.contacted_recently is not False:
        return Decision("HOLD_DATA", None, "CONTACT_HISTORY_UNKNOWN")

    # R4: kiểm tra đặc trưng bắt buộc, kiểu và miền hợp lệ.
    if (type(case.days_since_activity) is not int
            or case.days_since_activity < 0
            or type(case.sessions_7d) is not int
            or case.sessions_7d < 0):
        return Decision("HOLD_DATA", None, "INVALID_REQUIRED_FEATURE")

    if case.quiz_score is not None:
        if (isinstance(case.quiz_score, bool)
                or not isinstance(case.quiz_score, (int, float))
                or not math.isfinite(case.quiz_score)
                or not 0 <= case.quiz_score <= 100):
            return Decision("HOLD_DATA", None, "INVALID_QUIZ_SCORE")

    # R5: trường hợp định trước cần chuyên viên xác minh.
    if case.days_since_activity >= 14:
        return Decision("MANUAL_REVIEW", None, "LONG_INACTIVITY")

    # ML: chỉ chấm điểm đối tượng đã qua luật trước dự đoán.
    features = pd.DataFrame([{
        name: getattr(case, name) for name in FEATURES
    }])
    try:
        class_ids = list(fitted_model.named_steps["classifier"].classes_)
        index_of_one = class_ids.index(1)
        p = float(fitted_model.predict_proba(features)[0, index_of_one])
    except Exception:
        # Tại boundary vận hành: cần ghi lỗi kỹ thuật riêng
        # vào hệ thống giám sát, không tự phát sinh liên hệ.
        return Decision("HOLD_MODEL", None, "MODEL_UNAVAILABLE")

    if not math.isfinite(p) or not 0 <= p <= 1:
        return Decision("HOLD_MODEL", None, "INVALID_MODEL_SCORE")

    # R6: ngưỡng chỉ minh họa; không tự động gửi tin.
    if p >= 0.70:
        return Decision("QUEUE_HIGH", p, "PREDICTED_RISK_HIGH")
    if p >= 0.45:
        return Decision("QUEUE_NORMAL", p, "PREDICTED_RISK_MEDIUM")
    return Decision("MONITOR", p, "PREDICTED_RISK_LOW")


cases = [
    Case("L01", True, False, False, 5, 2, 80.0),
    Case("L02", True, True, True, 5, 2, 70.0),
    Case("L03", True, True, False, 16, 0, None),
    Case("L04", True, True, False, 6, 1, None),
    Case("L05", True, True, False, None, 4, 60.0),
]
for case in cases:
    result = decide(case, model)
    print(case.learner_id, result)
~~~

Đoạn thứ hai sử dụng **biến model và FEATURES** đã tạo trong đoạn thứ nhất. Nó minh họa các trạng thái:

- **L01 → NO_CONTACT** vì quyền liên hệ bị từ chối; không cần gọi mô hình.
- **L02 → DEFER** vì vừa được liên hệ; không cần gọi mô hình.
- **L03 → MANUAL_REVIEW** vì đã không hoạt động 16 ngày; vẫn không tự tạo tin nhắn.
- **L04 → một trong QUEUE_HIGH, QUEUE_NORMAL hoặc MONITOR** tùy xác suất thực tế do mô hình tổng hợp trả về. Điểm quiz thiếu được imputer xử lý.
- **L05 → HOLD_DATA** vì số ngày không hoạt động không xác định.

Ví dụ này **không tự kiểm tra** phiên bản model, hợp đồng API, xác thực nguồn dữ liệu, logging có phân quyền hoặc sự phê duyệt của cố vấn. Trong sản phẩm thực, các phần đó cần tồn tại ngoài hàm quyết định tối giản.

## 7. Tự tính quyết định cho một số tình huống

Để tách việc đọc luật ra khỏi huấn luyện, hãy giả sử một mô hình **đã được xác minh** trả các xác suất cho các trường hợp đủ điều kiện như bảng sau:

| Trường hợp giả định | Còn tham gia? | Quyền liên hệ? | Đã liên hệ 7 ngày? | Không hoạt động bao lâu? | \(p\) giả định | Quyết định |
|---|---|---|---|---|---:|---|
| A | Có | Không | Không | 5 ngày | 0,92 | NO_CONTACT |
| B | Có | Có | Có | 5 ngày | 0,88 | DEFER |
| C | Có | Có | Không | 16 ngày | Không chấm | MANUAL_REVIEW |
| D | Có | Có | Không | 4 ngày | 0,82 | QUEUE_HIGH |
| E | Có | Có | Không | 6 ngày | 0,59 | QUEUE_NORMAL |
| F | Có | Có | Không | 2 ngày | 0,31 | MONITOR |
| G | Có | Chưa biết | Không | 5 ngày | Không chấm | HOLD_DATA |
| H | Có | Có | Không | 5 ngày | Lỗi mô hình | HOLD_MODEL |

Ở hàng A và B, xác suất được ghi chỉ để hỏi **điều gì sẽ xảy ra nếu biết điểm ấy**; hệ thống đúng quy trình thực tế **không phải gọi mô hình** khi luật đã quyết định NO_CONTACT/DEFER. Đó là lợi ích của việc tách luật trước và sau mô hình.

Điểm xác suất cao chỉ ảnh hưởng **mức ưu tiên** sau khi các điều kiện cứng đã được đáp ứng. Với cùng \(p=0{,}82\), một người không có quyền liên hệ và một người đủ điều kiện phải nhận **hai quyết định khác nhau**.

## 8. Xử lý xung đột luật và thứ tự ưu tiên

Khi số luật tăng, hai luật có thể cùng kích hoạt và đưa ra kết luận mâu thuẫn. Ví dụ:

~~~text
R-A: IF risk >= 0.70 THEN QUEUE_HIGH.
R-B: IF consent_contact = false THEN NO_CONTACT.
~~~

Nếu cả hai cùng đúng, **NO_CONTACT phải thắng** theo chính sách ưu tiên đã xác định. Các cách giải quyết xung đột có thể gồm:

1. **Phân tầng quyết định:** luật kiểm tra quyền và điều kiện cứng chạy trước; luật mức ưu tiên chạy sau.
2. **Mức ưu tiên tường minh:** mỗi luật có nhóm ưu tiên, không phụ thuộc thứ tự tình cờ trong danh sách.
3. **Chặn và cho phép có điều kiện:** chính sách có thể quy định rõ kết luận nào được phép ghi đè kết luận nào.
4. **Cơ chế kiểm tra hợp lệ:** khi hai luật cùng ưu tiên và mâu thuẫn, không tự chọn ngẫu nhiên; đưa vào danh sách lỗi cấu hình hoặc yêu cầu quyết định của chủ sở hữu quy tắc.

Trong hệ thống suy diễn dựa trên tập luật (*production rule system*), thuật ngữ **agenda/conflict resolution** thường chỉ việc chọn luật nào được kích hoạt khi có nhiều luật đủ điều kiện. Một hệ thống thật cần lưu cả **lý do thắng/thua trong xung đột** nếu điều đó có ảnh hưởng quyết định cuối.

Tránh dùng **thứ tự khai báo trong mã** làm cơ chế ưu tiên ngầm trừ khi đã công bố rõ và có kiểm thử hồi quy. Thay một dòng mã hoặc chuyển sang bộ máy luật khác có thể làm kết quả đổi ngoài dự kiến.

## 9. Luật cứng, luật mềm và ngưỡng của mô hình

Không phải mọi quy tắc có chữ IF đều là ràng buộc cứng:

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Ràng buộc cứng | Không liên hệ khi quyền liên hệ bị từ chối | Không được phép vượt qua |
| Điều kiện kiểm tra dữ liệu | Chưa xác định có quyền liên hệ | Giữ để xác minh |
| Chính sách ưu tiên | Nguy cơ từ 0,70 trở lên → đề xuất mức ưu tiên cao | Có thể hiệu chỉnh theo hiệu quả và nguồn lực |
| Luật kinh nghiệm | Số phiên giảm mạnh → tăng mức chú ý | Cần kiểm chứng độ hữu ích và tác động |
| Quy tắc ngoại lệ | Không hoạt động ít nhất 14 ngày → kiểm tra thủ công | Cần người chịu trách nhiệm, quy trình xác nhận |

Nếu muốn kết hợp nhiều **tín hiệu mềm**, có thể xây một điểm tổng hợp hoặc mô hình, nhưng phải tránh cộng những đại lượng **khác đơn vị, khác mức tin cậy** tùy tiện. Ví dụ, tổng điểm \(S=\alpha p+\beta\cdot\text{điểm chuyên gia}\) chỉ có ý nghĩa khi các điểm được chuẩn hóa, trọng số được chọn và kiểm chứng theo mục tiêu. Không đặt trọng số như thể đó là một quy định tự nhiên của miền nghiệp vụ.

Một hệ thống có thể dùng luật suy diễn để tạo đặc trưng như **đã hoàn thành điều kiện tiên quyết** cho mô hình. Đặc trưng này phải được tính với **dữ liệu có sẵn tại thời điểm dự đoán**, sử dụng cùng logic trong train và khi phục vụ. Nếu luật tạo đặc trưng thay đổi, mô hình hiện tại có thể nhận một phân phối đầu vào khác; cần quản lý phiên bản và đánh giá lại.

## 10. Đánh giá đúng: mô hình riêng và quyết định kết hợp

Giả sử một bộ phân loại đạt ROC-AUC cao trên dữ liệu kiểm thử. Điều đó **chưa đủ** chứng minh hệ thống đề xuất liên hệ hoạt động tốt: luật có thể áp dụng sai, nguồn quyền liên hệ có thể thiếu hoặc ngưỡng có thể tạo nhiều yêu cầu hơn năng lực xử lý.

### Đánh giá mô hình trên quần thể phù hợp

Nếu mô hình **chỉ chấm điểm người học còn tham gia, được phép liên hệ, chưa liên hệ gần đây và chưa thuộc ngoại lệ 14 ngày**, hãy đảm bảo tập đánh giá mô hình phản ánh **chính quần thể này**. Các chỉ số phổ biến:

- **ROC-AUC/PR-AUC**: khả năng phân biệt các mẫu có/không xảy ra biến cố; PR-AUC thường hữu ích nếu biến cố hiếm.
- **Log-loss/Brier score và calibration**: chất lượng xác suất dự đoán. Khi nói xác suất 0,8, phải kiểm tra trong các nhóm được dự đoán gần 0,8, tỷ lệ xảy ra biến cố thực tế có tương ứng không.
- **Precision, recall, F1 theo ngưỡng**: số người có nguy cơ thật được phát hiện và số yêu cầu hỗ trợ không đúng mục tiêu.
- **Phân tích theo thời gian, nhóm và mức thiếu dữ liệu**: phát hiện khi kết quả khái quát hóa kém.

Trong thực tế, nếu ưu tiên dự đoán riêng nhóm đủ điều kiện, mô hình cần được huấn luyện, hiệu chỉnh hoặc ít nhất **đánh giá phù hợp trên nhóm đó**. Mô hình huấn luyện trên toàn bộ người học rồi chỉ dùng trên một nhóm được lọc có thể bị thay đổi phân phối (*selection shift*).

### Đánh giá quyết định cuối trên mọi luồng

| Nhóm đánh giá | Ví dụ chỉ số/câu hỏi |
|---|---|
| Tính đúng của luật cứng | Có trường hợp từ chối quyền liên hệ nhưng vẫn vào hàng đợi không? |
| Dữ liệu thiếu và dữ liệu sai | Tỷ lệ HOLD_DATA, lý do thường gặp, thời gian xử lý |
| Chất lượng hàng đợi | Precision@k trong số \(k\) trường hợp cố vấn có thể xem; recall ở mức năng lực hiện có |
| Khối lượng vận hành | Số đề xuất/ngày, số trường hợp MANUAL_REVIEW, thời gian xử lý |
| Lợi ích thực tế | Tỷ lệ người học tiếp tục hoạt động sau hỗ trợ, kiểm tra bằng thiết kế đánh giá có nhóm đối chứng phù hợp |
| Độ tin cậy hệ thống | Tỷ lệ lỗi mô hình, độ trễ p95, số yêu cầu không có dấu vết quyết định |
| Công bằng và phân tích lỗi | Kiểm tra chênh lệch chất lượng, tỷ lệ đề xuất và lỗi giữa các nhóm có ý nghĩa khi được phép đánh giá |

**Lưu ý nhân quả:** Một người có nguy cơ cao nhận hỗ trợ rồi tiếp tục học **không tự chứng minh** mô hình đã đúng hoặc hoạt động hỗ trợ là nguyên nhân. Đo hiệu quả hỗ trợ cần so sánh với đối chứng thích hợp, cân nhắc thiên lệch chọn người và những yếu tố gây nhiễu.

### Tránh rò rỉ và sai lệch quy trình

1. **Rò rỉ thời gian:** dùng tổng số bài hoàn thành sau \(t_0\) làm đặc trưng để dự báo ngừng hoạt động sau \(t_0\).
2. **Lệch định nghĩa:** luật trong training dùng “đã liên hệ trong 5 ngày”, production dùng 7 ngày.
3. **Thiên lệch phản hồi:** chỉ những người được cố vấn liên hệ mới có kết quả hỗ trợ được ghi nhận chi tiết, làm tập nhãn đánh giá không đại diện.
4. **Định nghĩa nhãn thay đổi theo hành động:** hỗ trợ có thể làm người học tiếp tục hoạt động, nên nhãn quan sát sau hỗ trợ phản ánh cả **tác động của quyết định**, không chỉ nguy cơ ban đầu.
5. **Tối ưu sai mục tiêu:** giảm log-loss mà không kiểm tra số yêu cầu phải xử lý hoặc tác động thực tế lên người học.

Không giải quyết các vấn đề này bằng cách thêm ngưỡng/luật ngẫu nhiên. Cần mô tả rõ quan hệ giữa dữ liệu, dự báo, quyết định và kết quả.

## 11. Truy vết quyết định và giải thích

Một sự kiện ra quyết định có thể được lưu dưới dạng một **bản ghi có cấu trúc**. Ví dụ minh họa:

~~~json
{
  "decision_id": "demo-001",
  "decision_time_utc": "2026-01-15T10:00:00Z",
  "learner_ref": "pseudonymous-L04",
  "feature_schema_version": "features-v1",
  "rule_version": "rules-v1",
  "model_version": "risk-demo-v1",
  "threshold_version": "thresholds-demo-v1",
  "action": "QUEUE_NORMAL",
  "reason_codes": ["ELIGIBLE", "PREDICTED_RISK_MEDIUM"],
  "risk_probability": 0.59
}
~~~

Đây là một bản ghi **giả định**, không phải đầu ra đã chạy từ ví dụ Python. Các trường như nguồn/phiên bản dữ liệu, danh sách rule đã xét, trạng thái hệ thống, thông tin phê duyệt và mã lỗi có thể được bổ sung khi xây sản phẩm.

Một dấu vết hữu ích cần trả lời:

- **Dữ kiện nào** đã được dùng và chúng có từ thời điểm nào?
- **Phiên bản luật** nào kích hoạt và trường hợp nào được ưu tiên?
- **Mô hình nào** đã được chấm điểm, với schema/tiền xử lý nào?
- **Vì sao** có hành động cuối, kể cả khi mô hình bị bỏ qua?
- **Ai/cơ chế nào** đã xác nhận hành động, và có thể tái hiện quyết định không?

Không ghi tràn lan dữ liệu cá nhân hoặc toàn bộ đặc trưng nhạy cảm vào log. Dùng định danh thay thế, quy tắc kiểm soát truy cập, thời hạn lưu và thông tin cần thiết để kiểm toán. **Reason codes giải thích đường đi của chương trình**, nhưng không tự chứng minh quan hệ nhân quả giữa từng đặc trưng và điểm mô hình.

## 12. Quản lý thay đổi trong hệ thống kết hợp

Ít nhất có bốn loại phiên bản cần quản lý:

| Thành phần | Ví dụ | Rủi ro khi thay |
|---|---|---|
| **Rule set** | rules-v1 → rules-v2 | Thay điều kiện đủ tư cách hoặc thứ tự ưu tiên |
| **Model + preprocessing** | risk-v1 → risk-v2 | Xác suất, thứ tự lớp, phân phối đặc trưng thay đổi |
| **Threshold/chính sách quyết định** | thresholds-v1 → thresholds-v2 | Khối lượng hàng đợi và precision/recall thay đổi dù mô hình giữ nguyên |
| **Data/schema + định nghĩa nhãn** | features-v1 → features-v2 | Mô hình hoặc luật hiểu sai trường, đơn vị, mốc thời gian |

Một đợt phát hành có thể được mô tả bằng tổ hợp bất biến:

\[
\text{Release}
=(\text{rule version},\text{model version},
\text{schema version},\text{threshold version}).
\]

Nếu chỉ thay ngưỡng từ 0,70 xuống 0,60, **mô hình dự đoán không thay đổi**, nhưng nhiều người sẽ vào QUEUE_HIGH hơn. Vì vậy cần đo lại tác động của **chính sách quyết định**, không gọi đó là “mô hình tốt hơn”.

Quy trình triển khai có thể gồm:

1. Viết lại yêu cầu nghiệp vụ thành **luật có chủ sở hữu** và định nghĩa dữ liệu.
2. Huấn luyện, kiểm định và cố định **pipeline dự đoán cùng metadata**.
3. Chạy **kiểm thử hồi quy luật** trên các tình huống đã biết, gồm cả luật xung đột và giá trị chưa xác định.
4. Kiểm tra từ đầu đến cuối trên dữ liệu kiểm thử hoặc chạy **shadow mode**: tính đề xuất nhưng chưa thay đổi luồng công việc thật.
5. Phát hành có kiểm soát, theo dõi chất lượng/độ trễ/tỷ lệ HOLD và giữ khả năng **rollback** về bộ phiên bản đã được xác nhận.

Nếu mô hình lỗi, hệ thống cần **đường dự phòng được thiết kế trước**. Trong ví dụ là HOLD_MODEL và chuyển sang quy trình kỹ thuật/kiểm tra thủ công; không tự động biến lỗi mô hình thành “nguy cơ thấp” hoặc bỏ qua luật bắt buộc.

## 13. Những lỗi thiết kế thường gặp

| Nhầm lẫn | Hệ quả | Cách sửa |
|---|---|---|
| Dùng xác suất cao để vượt điều kiện cứng | Hành động vi phạm chính sách | Luật bắt buộc có thứ tự ưu tiên rõ |
| Coi unknown là false hoặc true | Tạo quyết định sai khi dữ liệu thiếu | Mô hình hóa trạng thái unknown và quy trình HOLD |
| Dùng bộ luật trên train khác production | Dữ liệu chấm điểm không cùng định nghĩa | Version hóa luật tạo đặc trưng và kiểm thử nhất quán |
| Chỉ đánh giá ROC-AUC | Không biết tác động thực tế lên hàng đợi | Đánh giá end-to-end, số lượng đề xuất và chi phí lỗi |
| Luật xung đột chọn theo thứ tự ngẫu nhiên | Kết quả khó tái lập, khó kiểm toán | Ưu tiên và kiểm tra xung đột tường minh |
| Mô hình được chấm trước khi kiểm tra quyền | Chi phí không cần thiết, có thể xử lý dữ liệu sai mục đích | Áp dụng gate trước mô hình |
| Điểm mô hình không có thứ tự lớp rõ | Đảo nghĩa “nguy cơ” thành “không nguy cơ” | Kiểm tra positive class và mapping classes_ |
| Tự coi log reason code là lời giải thích mọi ảnh hưởng | Nhầm logic quyết định với nguyên nhân của dự báo | Phân biệt rule trace, feature attribution và đánh giá nhân quả |
| Ghi đè model nhưng giữ tên phiên bản cũ | Không thể tái hiện quyết định lịch sử | Mỗi release là bất biến, giữ metadata và khả năng rollback |
| Ngưỡng thay đổi mà không đánh giá lại | Tăng cảnh báo và chi phí xử lý ngoài dự kiến | So sánh precision/recall và khối lượng theo ngưỡng mới |

## 14. Bài tập vận dụng

Hãy tự trả lời trước khi đọc gợi ý.

### Bài 1 — Chọn công cụ

Với từng nhu cầu dưới đây, hãy quyết định nên dùng **luật**, **mô hình học máy** hay **kết hợp cả hai**:

1. Người học muốn đăng ký học phần B nhưng chưa hoàn thành học phần A; quy định công bố rõ A là điều kiện tiên quyết.
2. Hệ thống dự đoán khả năng người học hoàn thành khóa trong tháng tới từ các mẫu học tập lịch sử.
3. Đề xuất một danh sách liên hệ hỗ trợ, nhưng chỉ được liên hệ người đồng ý và chưa nhận tin gần đây.

### Bài 2 — Đọc thứ tự ưu tiên

Hãy áp dụng bảng luật phần 4:

| Trường hợp | enrolled | consent_contact | contacted_recently | days_since_activity | Xác suất (nếu chấm) |
|---|---|---|---|---:|---:|
| A | true | false | false | 4 | 0,93 |
| B | true | true | true | 3 | 0,88 |
| C | true | true | false | 16 | Chưa chấm |
| D | true | true | false | 7 | 0,71 |
| E | true | unknown | false | 5 | Chưa chấm |

Viết **action** và **reason code** phù hợp cho mỗi trường hợp. Tình huống nào không nên gọi mô hình?

### Bài 3 — Phân biệt độ chính xác

Một mô hình có ROC-AUC 0,86 trên test, nhưng sau khi chạy toàn hệ thống, 40% đề xuất liên hệ bị hủy do trùng lịch liên hệ gần đây. Có thể kết luận mô hình sai không? Cần kiểm tra lớp nào trong kiến trúc và các metric nào?

### Bài 4 — Xử lý xung đột

Một luật yêu cầu **không liên hệ** nếu người học từ chối nhận thông báo; luật khác yêu cầu **ưu tiên cao** nếu nguy cơ 0,9. Cần thiết kế ưu tiên thế nào? Nếu trường quyền liên hệ không được đồng bộ thì kết quả hợp lý là gì?

### Bài 5 — Kiểm soát phiên bản

Hệ thống giữ nguyên model và dữ liệu nhưng thay ngưỡng QUEUE_HIGH từ 0,70 xuống 0,55. Hãy nêu những thay đổi có thể xuất hiện ở khối quyết định cuối, những metric cần xem lại và vì sao phải tạo phiên bản chính sách mới.

### Gợi ý đối chiếu

1. (1) **Luật** về điều kiện tiên quyết với dữ liệu đã xác minh. (2) **Mô hình học máy** dự đoán xác suất, đánh giá trên dữ liệu tương lai phù hợp. (3) **Kết hợp**, với luật quyền/cooldown trước và mô hình để ưu tiên các trường hợp đủ điều kiện.
2. A → **NO_CONTACT/NO_CONTACT_CONSENT**; B → **DEFER/CONTACT_COOLDOWN**; C → **MANUAL_REVIEW/LONG_INACTIVITY**; D → **QUEUE_HIGH/PREDICTED_RISK_HIGH**; E → **HOLD_DATA/ELIGIBILITY_UNKNOWN**. Chỉ D cần chấm mô hình; xác suất giả định của A/B không được sử dụng để vượt gate.
3. **Chưa thể kết luận mô hình sai** chỉ từ tỷ lệ hủy. Có thể gate cooldown đặt sai vị trí, dữ liệu nhật ký liên hệ đến trễ, phiên bản luật không đồng nhất hoặc sự kiện hủy được định nghĩa chưa rõ. Kiểm tra dữ liệu và pre-rules; đo log-loss/PR-AUC riêng trên quần thể đủ điều kiện, đồng thời đo tỷ lệ hủy, lý do hủy và khối lượng hàng đợi của hệ thống kết hợp.
4. **NO_CONTACT thắng**. Nếu quyền liên hệ là unknown, **HOLD_DATA** để xác minh; không suy unknown thành đồng ý.
5. Nhiều người có điểm trong đoạn \([0{,}55,0{,}70)\) chuyển lên QUEUE_HIGH. Tổng số yêu cầu ưu tiên tăng, precision/recall theo ngưỡng và năng lực cố vấn có thể thay đổi. Đây là **thay chính sách**, nên cần phiên bản mới và đối chiếu kết quả trước/sau, dù model không huấn luyện lại.

## 15. Phiếu kiểm tra trước khi đưa hệ thống kết hợp vào vận hành

| Nội dung | Câu hỏi kiểm tra |
|---|---|
| Mô hình hóa | Mục tiêu nghiệp vụ, biến cố dự báo và đơn vị ra quyết định đã rõ chưa? |
| Quy tắc | Luật nào là bắt buộc, luật nào là kinh nghiệm, luật nào có quyền ghi đè? |
| Tri thức chưa biết | Giá trị thiếu có bị hiểu nhầm thành false/true không? Có HOLD và quy trình xử lý không? |
| Dữ liệu | Các đặc trưng có tồn tại tại thời điểm dự báo? Tiền xử lý có fit đúng trên train? |
| Mô hình | Nhãn dương, thước đo, calibration và điều kiện áp dụng có được xác nhận không? |
| Kết hợp | Chỉ chấm điểm đối tượng đủ điều kiện? Ngưỡng và số lượng hàng đợi được kiểm chứng? |
| Kiểm thử | Có ca kiểm thử luật xung đột, quyền từ chối, lỗi mô hình, đầu vào thiếu và phiên bản lệch không? |
| Truy vết | Có lưu rule/model/schema/threshold version và reason codes không? |
| Chất lượng | Có đo cả mô hình lẫn quyết định cuối, theo thời gian và nhóm liên quan không? |
| Vận hành | Có fallback, giám sát, rollback và quy trình phê duyệt khi thay luật/ngưỡng không? |

**Ghi nhớ:** Trong một hệ thống kết hợp, **hệ luật** bảo vệ điều kiện cứng và làm rõ tri thức nghiệp vụ; **mô hình học máy** ước lượng những kết quả chưa chắc chắn từ dữ liệu; **chính sách quyết định** chuyển dự báo hợp lệ thành hành động; **kiểm chứng và truy vết** giúp phát hiện sai số, sai quy tắc và thay đổi phân phối theo thời gian. Thiết kế thành công khi cả bốn phần nhất quán với mục tiêu thực tế, có thể tái hiện và được đánh giá độc lập cũng như từ đầu đến cuối.
