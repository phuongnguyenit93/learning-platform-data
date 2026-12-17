# Target encoding với cross-fitting để tránh rò rỉ nhãn

Một cột phân loại như `merchant_id`, `product_code` hoặc `region` có thể chứa hàng trăm hay hàng chục nghìn giá trị khác nhau. One-hot encoding tạo ra rất nhiều cột; bỏ cột đó có thể làm mất tín hiệu. **Target encoding** thay mỗi nhóm bằng một thống kê được tính từ nhãn, thường là tỷ lệ lớp dương hoặc trung bình mục tiêu. Cách làm này gọn, nhưng nếu tính thống kê bằng chính nhãn của dòng đang được mã hóa, mô hình có thể “nhìn thấy đáp án” ngay trong đặc trưng.

Bài học thuộc chương **Tiền xử lý dữ liệu** của module **AI_MACHINE_LEARNING**. Nội dung giải thích cách thiết kế target encoding, làm mượt các nhóm ít mẫu và dùng **cross-fitting** để mỗi dòng train nhận mã hóa được tính từ những dòng train khác. Ta cũng sẽ phân biệt cách xử lý train với validation/test, cách áp dụng khi dữ liệu có nhóm hoặc thời gian, và cách kiểm tra để target encoding không làm sai đánh giá mô hình.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích target mean encoding và lý do nó hữu ích với đặc trưng phân loại có cardinality cao.
2. Nhận biết rò rỉ nhãn khi tính trung bình mục tiêu trên toàn bộ tập train rồi dùng lại cho chính các dòng đó.
3. Tính target encoding có smoothing bằng prior toàn cục và tham số điều chuẩn.
4. Tạo mã hóa out-of-fold (OOF) bằng K-fold cross-fitting, bảo đảm nhãn của dòng được mã hóa không tham gia tính giá trị cho chính dòng đó.
5. Phân biệt cách tạo đặc trưng train OOF với cách biến đổi validation/test bằng mapping chỉ học từ tập train.
6. Thiết kế cross-fitting phù hợp với dữ liệu độc lập, dữ liệu theo nhóm và dữ liệu theo thời gian.
7. Đánh giá target encoding so với baseline bằng validation/cross-validation, kiểm tra leakage và khả năng khái quát hóa.

## 1. Target encoding là gì?

### 1.1. Từ biến phân loại đến một thống kê có giám sát

Giả sử ta dự đoán một giao dịch có gian lận hay không:

- `merchant_id`: mã cửa hàng, có thể có hàng nghìn giá trị.
- `amount`: số tiền giao dịch.
- `is_fraud`: nhãn 1 nếu gian lận, 0 nếu không.

Với mỗi cửa hàng \(c\), target mean encoding cho biến nhị phân có thể dùng tỷ lệ gian lận quan sát được:

\[
\operatorname{TE}(c)
=\frac{\sum_{i:\,merchant_i=c}y_i}
{\#\{i:merchant_i=c\}}.
\]

Nếu cửa hàng A có 20 giao dịch và 4 giao dịch gian lận, giá trị mã hóa thô là \(4/20=0{,}20\). Mỗi dòng thuộc cửa hàng A được thay `merchant_id` bằng một con số 0,20.

Với bài toán hồi quy, \(y_i\) là giá trị liên tục, chẳng hạn doanh thu hoặc thời gian giao hàng; encoding thường là **trung bình mục tiêu theo nhóm**. Với phân loại nhiều lớp, có thể tạo một giá trị theo từng lớp (tỷ lệ lớp), hoặc dùng biến thể phù hợp với mô hình.

Target encoding khác với frequency/count encoding:

| Cách mã hóa | Giá trị gắn với category | Có dùng nhãn? |
| --- | --- | --- |
| One-hot | Một cột 0/1 cho mỗi nhóm | Không |
| Ordinal/label encoding | Mã số định danh nhóm | Không; số không có thứ tự tự nhiên trừ khi được định nghĩa |
| Frequency/count encoding | Số lần hoặc tỷ lệ xuất hiện của nhóm | Không |
| **Target mean encoding** | Trung bình/tỷ lệ mục tiêu của nhóm | **Có** |

Vì sử dụng nhãn, target encoding là một phép biến đổi **có giám sát**. Nó phải được học bên trong quy trình huấn luyện, cùng kỷ luật về chia tập và thời điểm nhãn.

### 1.2. Vì sao hữu ích với cardinality cao?

One-hot encoding một cột có 10.000 cửa hàng có thể tạo 10.000 cột thưa. Target encoding có thể thay mỗi cửa hàng bằng một đặc trưng số, giảm kích thước và cho phép mô hình tuyến tính sử dụng tín hiệu nhóm.

Nó đặc biệt đáng thử khi:

- Cột phân loại có nhiều giá trị khác nhau.
- Các nhóm có mức rủi ro/mục tiêu khác nhau.
- Mỗi nhóm có đủ quan sát hoặc có thể làm mượt để tránh ước lượng quá nhiễu.
- Có dữ liệu lịch sử hợp lệ để tính thống kê tại thời điểm dự đoán.

Target encoding không mặc nhiên tốt hơn one-hot. Nếu category có ít mức, one-hot có thể đơn giản và ít rủi ro hơn. Nếu ID nhóm thay đổi liên tục hoặc nhóm mới xuất hiện nhiều, target encoding có thể phải dựa nhiều vào prior và mang ít thông tin.

## 2. Rò rỉ nhãn khi mã hóa trên toàn bộ train

### 2.1. Ví dụ nhỏ cho thấy vấn đề

Giả sử dữ liệu huấn luyện có:

| Dòng | Category | Nhãn \(y\) |
| --- | --- | ---: |
| 1 | A | 1 |
| 2 | A | 0 |
| 3 | A | 1 |
| 4 | B | 0 |
| 5 | B | 0 |
| 6 | C | 1 |

Nếu tính trung bình theo category trên **toàn bộ bảng**, ta có:

- A: \((1+0+1)/3=0{,}667\).
- B: \((0+0)/2=0\).
- C: \(1/1=1\).

Mỗi dòng của C được gán giá trị 1 vì category C chỉ xuất hiện một lần và nhãn của chính dòng đó bằng 1. Mô hình có thể suy ra nhãn gần như trực tiếp từ đặc trưng. Nếu dòng C được mã hóa thành 1 và nhãn cũng là 1, đó là **rò rỉ nhãn ở cấp dòng**.

Ngay cả khi category có nhiều dòng, nhãn của mỗi dòng vẫn tham gia vào thống kê dùng để mã hóa chính nó. Với nhóm nhỏ, ảnh hưởng của một nhãn lên trung bình nhóm rất lớn. Khi đánh giá trên train, mô hình có thể có điểm số cao giả tạo.

### 2.2. Rò rỉ còn xảy ra nếu tính encoding trước khi cross-validation

Một lỗi khác là:

1. Tính target encoding một lần trên toàn bộ dữ liệu.
2. Sau đó mới chia dữ liệu thành các fold để cross-validation.

Khi đánh giá một fold, nhãn của các dòng trong fold đó đã tham gia vào mapping được dùng cho các dòng train khác. Vì thế validation fold đã ảnh hưởng gián tiếp đến đặc trưng của phần train. Điểm CV không còn là ước lượng độc lập đáng tin cậy.

**Nguyên tắc:** mọi mapping dùng để biến đổi một tập đánh giá phải được fit chỉ bằng phần dữ liệu huấn luyện tương ứng. Với các dòng train, cần tạo mã hóa out-of-fold để nhãn của chính dòng đó không tham gia vào giá trị mã hóa của nó.

## 3. Làm mượt bằng prior (smoothing)

### 3.1. Công thức target encoding có smoothing

Tỷ lệ thô của category ít mẫu dễ dao động. Một cửa hàng có 1 giao dịch gian lận trên 1 giao dịch sẽ có tỷ lệ 100%, nhưng chưa đủ bằng chứng để kết luận cửa hàng đó rủi ro cực cao.

Một công thức smoothing phổ biến:

\[
\boxed{
\operatorname{TE}_{\alpha}(c)
=\frac{s_c+\alpha\mu}{n_c+\alpha}
}
\]

Trong đó:

- \(s_c=\sum_{i:c_i=c}y_i\): tổng nhãn của category \(c\).
- \(n_c\): số dòng thuộc category \(c\).
- \(\mu\): trung bình nhãn trên **phần dữ liệu được phép dùng để fit mapping** (prior toàn cục).
- \(\alpha\ge0\): mức smoothing, có thể hiểu như số quan sát giả định được gán theo prior.

Khi \(\alpha=0\), công thức trở về trung bình thô. Khi \(\alpha\) tăng, encoding được kéo gần \(\mu\) hơn. Nếu \(n_c\) lớn so với \(\alpha\), dữ liệu riêng của nhóm có ảnh hưởng nhiều hơn.

Với nhãn nhị phân 0/1, \(\mu\) là tỷ lệ lớp dương trong tập fit. Với nhãn hồi quy, \(\mu\) là trung bình mục tiêu trong tập fit. **Prior phải được tính từ cùng phần dữ liệu fit mapping**, không tính từ validation/test hay từ toàn bộ dữ liệu trước khi chia.

### 3.2. Ví dụ tính tay

Giả sử trong một fold huấn luyện:

- Tỷ lệ gian lận chung \(\mu=0{,}20\).
- Chọn \(\alpha=10\).
- Category A có 3 giao dịch, 2 giao dịch gian lận.
- Category B có 2 giao dịch, không có giao dịch gian lận.
- Category C có 1 giao dịch, giao dịch đó gian lận.

Ta tính:

\[
\operatorname{TE}(A)=\frac{2+10(0{,}20)}{3+10}
=\frac4{13}\approx0{,}308,
\]

\[
\operatorname{TE}(B)=\frac{0+10(0{,}20)}{2+10}
=\frac2{12}\approx0{,}167,
\]

\[
\operatorname{TE}(C)=\frac{1+10(0{,}20)}{1+10}
=\frac3{11}\approx0{,}273.
\]

Nếu validation chứa category chưa từng xuất hiện trong phần fit, giá trị mặc định hợp lý là prior \(0{,}20\). Nhóm C có tỷ lệ thô 100% nhưng sau smoothing chỉ còn khoảng 27,3%, vì một quan sát chưa đủ để vượt xa prior.

### 3.3. Chọn smoothing như thế nào?

- \(\alpha\) nhỏ: giữ nhiều tín hiệu riêng của nhóm, nhưng dễ overfit với category ít mẫu.
- \(\alpha\) lớn: ổn định hơn, nhưng có thể làm mất khác biệt thực giữa nhóm.
- \(\alpha\) nên được lựa chọn bằng validation hoặc cross-validation, không nhìn vào test để điều chỉnh.
- Có thể dùng smoothing khác nhau theo quy mô nhóm hoặc mô hình Bayes phân cấp, nhưng cần kiểm tra độ ổn định và khả năng triển khai.

Smoothing không tự sửa rò rỉ nhãn. Nếu nhãn của một dòng vẫn tham gia vào mapping của chính nó, việc kéo trung bình về prior chỉ giảm mức độ rò rỉ, **không loại bỏ nguyên nhân**. Cần cross-fitting trước, smoothing là lớp điều chuẩn bổ sung.

## 4. Cross-fitting và out-of-fold encoding

### 4.1. Ý tưởng K-fold

Chia tập train thành \(K\) fold. Với từng fold \(k\):

1. Lấy \(K-1\) fold còn lại làm **fold fit**.
2. Tính prior và mapping category từ fold fit.
3. Mã hóa các dòng thuộc fold \(k\) bằng mapping đó.
4. Lặp lại đến khi mọi dòng train đều có một giá trị mã hóa được tạo mà **không dùng nhãn của chính fold đó**.

Kết quả được gọi là **out-of-fold (OOF) target encoding**:

\[
z_i=\operatorname{TE}^{(-k(i))}(c_i),
\]

trong đó \(k(i)\) là fold chứa dòng \(i\), còn \(\operatorname{TE}^{(-k(i))}\) chỉ được fit từ các fold khác.

Với dữ liệu độc lập và chia ngẫu nhiên hợp lệ, Stratified K-fold thường giữ tỷ lệ lớp tương đối ổn định. Với dữ liệu có nhóm hoặc thời gian, không được dùng cách chia ngẫu nhiên nếu nó cho phép thông tin của cùng nhóm hoặc tương lai rò rỉ vào phần fit.

### 4.2. Quy trình train và inference khác nhau

| Tập dữ liệu | Cách tạo target encoding | Nhãn của tập đó có được dùng để fit mapping? |
| --- | --- | --- |
| Một fold train khi tạo OOF | Mapping fit trên các fold train còn lại, rồi transform fold đang giữ lại. | **Không** dùng nhãn của fold đang được mã hóa. |
| Toàn bộ train sau khi đã tạo OOF | Fit mapping cuối cùng trên toàn bộ train để dùng khi inference. | Có, vì đây là dữ liệu huấn luyện. |
| Validation | Transform bằng mapping fit trên train tương ứng. | **Không** dùng nhãn validation. |
| Test | Transform bằng mapping fit trên toàn bộ train cuối cùng. | **Không** dùng nhãn test. |
| Dữ liệu mới khi vận hành | Transform bằng mapping đã lưu cùng phiên bản mô hình. | Không có nhãn tương lai tại thời điểm dự đoán. |

Điểm dễ nhầm: các dòng train dùng **OOF encoding** để huấn luyện mô hình; validation/test dùng mapping được fit trên **toàn bộ phần train tương ứng**. Không tạo mapping riêng từ nhãn validation hoặc test.

OOF encoding của train dùng ít dữ liệu hơn mapping full train cho mỗi dòng, nên phân phối encoding có thể hơi khác inference. Đây là đánh đổi chuẩn của cross-fitting. Smoothing, số fold đủ lớn và kiểm tra trên validation giúp quản lý khác biệt này.

### 4.3. Cross-fitting không đồng nghĩa với chia train/test

Hai việc có vai trò khác nhau:

- **Train/validation/test split** giữ dữ liệu đánh giá tách khỏi quá trình học.
- **Cross-fitting** ngăn nhãn của một dòng tham gia trực tiếp vào thống kê dùng để tạo đặc trưng cho dòng đó.

Có thể cần cả hai. Chỉ dùng OOF trên toàn bộ dữ liệu rồi báo điểm trên chính dữ liệu đó vẫn không tạo ra đánh giá test độc lập.

## 5. Xử lý nhóm, thời gian và nhãn đến muộn

### 5.1. Dữ liệu độc lập, cùng phân phối

Nếu mỗi dòng là một giao dịch độc lập và việc chia ngẫu nhiên phù hợp với mục tiêu triển khai, có thể dùng `StratifiedKFold` cho phân loại nhị phân. Mỗi fold nên có đủ mẫu của từng lớp; nếu lớp hiếm quá ít, giảm số fold hoặc dùng chiến lược phù hợp khác. Không được tạo fold rỗng lớp rồi mặc định kết quả vẫn đáng tin.

### 5.2. Nhiều dòng của cùng một thực thể

Nếu một khách hàng hoặc cửa hàng có nhiều giao dịch, chia ngẫu nhiên từng dòng có thể đặt giao dịch của cùng thực thể vào cả fold fit và fold holdout. Điều này không phải lúc nào cũng sai: nếu mục tiêu là dự đoán giao dịch mới của **những merchant đã có lịch sử**, thông tin lịch sử của merchant có thể hợp lệ. Nhưng nếu mục tiêu là tổng quát hóa sang **merchant chưa từng thấy**, cách chia đó đánh giá quá lạc quan.

Khi cần đánh giá trên thực thể mới, phải chia theo `merchant_id` hoặc nhóm độc lập phù hợp (GroupKFold/StratifiedGroupKFold nếu đáp ứng điều kiện). Khi tạo OOF, toàn bộ dòng của một nhóm phải ở cùng fold. Như vậy không dòng nào được mã hóa từ nhãn của những dòng khác thuộc cùng nhóm holdout.

### 5.3. Dữ liệu theo thời gian

Với dự đoán tương lai, random K-fold có thể dùng **nhãn tương lai** để mã hóa đặc trưng cho một thời điểm quá khứ. Cần dùng các fold theo thời gian:

- Fold fit chỉ chứa các quan sát có nhãn đã trưởng thành và có thể biết tại mốc cần dự đoán.
- Fold holdout nằm ở giai đoạn sau.
- Mapping cho giai đoạn sau chỉ dùng dữ liệu lịch sử trước đó.
- Nếu nhãn có cửa sổ dự báo 30 ngày hoặc đến muộn, cần đảm bảo nhãn đã hoàn tất và tính đến gap/embargo phù hợp.

Một biến thể là **ordered/expanding target encoding**: với dòng tại thời điểm \(t\), chỉ dùng nhãn của những dòng có kết quả đã biết trước \(t\). Đây là lựa chọn phù hợp hơn khi triển khai theo dòng thời gian. Không nên dùng K-fold ngẫu nhiên cho chuỗi thời gian chỉ vì nó tiện hơn.

### 5.4. Nhãn chồng lấn và quan sát phụ thuộc

Nếu mỗi snapshot dự đoán sự kiện trong 30 ngày tiếp theo và snapshot được tạo hàng tuần, hai nhãn có thể dùng chung một phần cửa sổ tương lai. Khi đánh giá theo thời gian, cần cân nhắc:

- Thời điểm nhãn được quan sát đầy đủ.
- Khoảng cách giữa train và validation.
- Nhóm thực thể có lặp lại ở hai phía hay không.
- Các nhãn có chia sẻ cùng một sự kiện hoặc cùng giai đoạn hay không.

Cross-fitting chỉ giải quyết việc dùng nhãn của fold bị giữ lại trong mapping. Nó không tự loại mọi phụ thuộc thời gian, rò rỉ qua thực thể hay overlap của nhãn.

## 6. Thực hành Python: target encoding có smoothing và OOF

Đoạn mã dùng pandas, NumPy và scikit-learn. Cần cài các thư viện trong môi trường thực hành bằng:

```bash
pip install numpy pandas scikit-learn
```

### 6.1. Hàm fit mapping, transform và cross-fit

```python
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold

MISSING_TOKEN = "__MISSING_CATEGORY__"


def category_keys(values):
    """Chuẩn hóa category thành chuỗi; dành riêng token cho giá trị thiếu."""
    keys = values.astype("string")
    if keys.eq(MISSING_TOKEN).fillna(False).any():
        raise ValueError("MISSING_TOKEN đã tồn tại như một category thật")
    return keys.fillna(MISSING_TOKEN)


def fit_target_mapping(frame, category_col, target_col, smoothing=10.0):
    """Fit mapping chỉ từ frame được truyền vào."""
    if smoothing < 0:
        raise ValueError("smoothing phải >= 0")
    prior = float(frame[target_col].mean())
    work = pd.DataFrame({
        "_key": category_keys(frame[category_col]).to_numpy(),
        "_target": frame[target_col].to_numpy(),
    })
    stats = work.groupby("_key")["_target"].agg(["sum", "count"])
    mapping = (
        stats["sum"] + smoothing * prior
    ) / (
        stats["count"] + smoothing
    )
    return mapping, prior


def apply_target_mapping(values, mapping, prior):
    """Category chưa thấy được mã hóa bằng prior của phần fit."""
    return (
        category_keys(values)
        .map(mapping)
        .fillna(prior)
        .astype(float)
    )


def cross_fit_target_encode(
    train, category_col, target_col,
    n_splits=5, smoothing=10.0, random_state=42
):
    """Trả OOF encoding cho train và mapping full-train cho inference."""
    y = train[target_col].to_numpy()
    counts = pd.Series(y).value_counts()
    if counts.min() < n_splits:
        raise ValueError("Mỗi lớp cần ít nhất n_splits quan sát")

    splitter = StratifiedKFold(
        n_splits=n_splits, shuffle=True, random_state=random_state
    )
    oof_values = np.empty(len(train), dtype=float)

    for fit_pos, holdout_pos in splitter.split(train, y):
        fold_fit = train.iloc[fit_pos]
        fold_holdout = train.iloc[holdout_pos]

        fold_mapping, fold_prior = fit_target_mapping(
            fold_fit, category_col, target_col, smoothing
        )
        oof_values[holdout_pos] = apply_target_mapping(
            fold_holdout[category_col], fold_mapping, fold_prior
        ).to_numpy()

    # Mapping này chỉ dùng để biến đổi validation/test/inference.
    full_mapping, full_prior = fit_target_mapping(
        train, category_col, target_col, smoothing
    )
    oof = pd.Series(
        oof_values, index=train.index,
        name=f"{category_col}_target_encoded"
    )
    return oof, full_mapping, full_prior
```

**Cách đọc:** ở mỗi vòng, `fold_mapping` và `fold_prior` chỉ được fit trên `fold_fit`; các dòng `fold_holdout` nhận encoding bằng mapping đó. Sau khi hoàn tất OOF, hàm mới fit mapping trên toàn bộ train và trả về để dùng cho dữ liệu đánh giá/inference. `MISSING_TOKEN` được dành riêng để phân biệt giá trị thiếu; nếu token này xuất hiện như một category thật, hàm báo lỗi để tránh nhập nhằng.

Hàm minh họa dành cho **nhãn nhị phân 0/1** và dữ liệu phù hợp với Stratified K-fold. Với hồi quy, thay splitter bằng KFold thích hợp và kiểm tra phân phối mục tiêu; với dữ liệu nhóm/thời gian, phải thay cách chia như phần 5. Không được chỉ thay tên splitter mà bỏ qua giả định độc lập.

### 6.2. Tạo dữ liệu giả lập và huấn luyện mô hình

```python
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, average_precision_score

rng = np.random.default_rng(42)
n = 2000
merchant_ids = [f"m{i:02d}" for i in range(50)]
merchant_probs = np.array([1 / (i + 1) for i in range(50)], dtype=float)
merchant_probs /= merchant_probs.sum()
merchant_id = rng.choice(merchant_ids, size=n, p=merchant_probs)

# Hiệu ứng category giả định, chỉ để tạo dữ liệu minh họa.
merchant_effects = {
    merchant: rng.normal(0, 0.55) for merchant in merchant_ids
}
merchant_effect = pd.Series(merchant_id).map(merchant_effects).to_numpy()
amount = rng.lognormal(mean=3.2, sigma=0.8, size=n)
logit = -2.2 + 0.30 * np.log1p(amount) + merchant_effect
probability = 1 / (1 + np.exp(-logit))
fraud = rng.binomial(1, probability)

df = pd.DataFrame({
    "merchant_id": merchant_id,
    "amount": amount,
    "is_fraud": fraud,
})

# Tách test trước khi fit bất kỳ target mapping nào.
train_df, test_df = train_test_split(
    df, test_size=0.25, stratify=df["is_fraud"], random_state=42
)
train_df = train_df.copy()
test_df = test_df.copy()

# Train nhận OOF encoding; test chỉ transform bằng mapping fit trên train.
train_te, mapping, prior = cross_fit_target_encode(
    train_df, "merchant_id", "is_fraud",
    n_splits=5, smoothing=20.0, random_state=42
)
test_te = apply_target_mapping(
    test_df["merchant_id"], mapping, prior
)

X_train = pd.DataFrame({
    "merchant_te": train_te,
    "log_amount": np.log1p(train_df["amount"]),
}, index=train_df.index)
X_test = pd.DataFrame({
    "merchant_te": test_te,
    "log_amount": np.log1p(test_df["amount"]),
}, index=test_df.index)

model = LogisticRegression(max_iter=1000)
model.fit(X_train, train_df["is_fraud"])
test_probability = model.predict_proba(X_test)[:, 1]

print("Prior train:", round(prior, 4))
print("ROC-AUC test:", round(
    roc_auc_score(test_df["is_fraud"], test_probability), 4
))
print("Average precision test:", round(
    average_precision_score(test_df["is_fraud"], test_probability), 4
))
```

Trong ví dụ, `merchant_id` có cardinality cao và phân bố lệch; một số cửa hàng hiếm. OOF encoding hạn chế việc nhãn của một giao dịch quyết định giá trị mã hóa cho chính giao dịch đó. `test_te` dùng mapping fit trên toàn bộ train, và nhãn test chỉ được dùng ở bước tính metric sau cùng.

Đây là ví dụ một lần chia train/test, **không phải** quy trình tuning đầy đủ. Nếu chọn `smoothing`, số fold hoặc mô hình bằng cross-validation, phải tạo lại OOF encoding **bên trong từng training fold của vòng CV**. Không được tạo OOF một lần trên toàn bộ dữ liệu rồi mới chia outer folds.

## 7. Cross-validation lồng nhau: tránh rò rỉ giữa các fold đánh giá

Khi cần ước lượng hiệu năng tổng quát hóa bằng K-fold:

1. Chia dữ liệu thành **outer folds**. Mỗi outer fold lần lượt đóng vai trò validation độc lập.
2. Trong từng outer training fold, chạy **inner cross-fitting** để tạo OOF target encoding cho các dòng outer train.
3. Fit mapping cuối trên toàn bộ outer train để transform outer validation.
4. Fit mô hình trên đặc trưng OOF của outer train; đánh giá trên outer validation đã transform bằng mapping outer train.
5. Lặp lại cho mọi outer fold, tổng hợp metric theo quy trình đã định.

Sơ đồ:

```text
Toàn bộ dữ liệu
      |
      +---- Outer train --------------------+
      |                                     |
      |   Inner folds -> OOF encoding       |
      |   (nhãn outer validation không      |
      |    tham gia mapping)                |
      |          |                          |
      |   Huấn luyện mô hình                 |
      |                                     |
      +---- Outer validation                |
           transform bằng mapping fit       |
           trên toàn bộ outer train         |
                    |                       |
                 Đánh giá                    |
                                            |
       Lặp outer folds để ước lượng hiệu năng
```

Nếu target encoding có tham số \(\alpha\), số fold hoặc chiến lược khác nhau, lựa chọn các tham số này chỉ bằng inner validation. Outer validation không được dùng để chọn chúng. Nếu có một test cuối độc lập, giữ test đó đến khi đã khóa pipeline và cấu hình.

Trong thực tế, một số thư viện target encoder cung cấp hành vi `fit_transform` có cross-fitting. Cần đọc đúng tài liệu và phiên bản đang dùng: `fit_transform(X,y)` có thể tạo OOF, trong khi `fit(X,y).transform(X)` có thể dùng mapping full train và cho kết quả khác. Không giả định mọi encoder đều tự chống leakage.

## 8. Các biến thể và trường hợp mở rộng

### 8.1. Leave-one-out encoding

Với mỗi dòng, Leave-One-Out (LOO) loại nhãn của chính dòng đó khỏi trung bình category:

\[
\operatorname{TE}_{-i}(c_i)
=\frac{\sum_{j:c_j=c_i}y_j-y_i}{n_{c_i}-1}
\]

khi \(n_{c_i}>1\). Nếu nhóm chỉ có một dòng, cần quy tắc fallback về prior. LOO tiết kiệm dữ liệu fit cho từng dòng nhưng có thể nhạy với nhiễu và **không tự ngăn rò rỉ qua các dòng cùng thực thể**. Khi nhiều dòng của cùng khách hàng có nhãn liên quan, cần group-aware split hoặc loại cả nhóm theo mục tiêu đánh giá.

### 8.2. Ordered target encoding

Với dữ liệu thời gian, ordered encoding chỉ dùng các quan sát trước đó có nhãn đã trưởng thành để mã hóa dòng hiện tại. Một dòng tháng 3 không được dùng kết quả tháng 4 để tạo đặc trưng, dù phép chia K-fold ngẫu nhiên có thể đưa tháng 4 vào fold fit.

Đối với nhãn có horizon 30 ngày, nhãn của snapshot ngày 01/03 chỉ được dùng cho mapping ở thời điểm sau khi cửa sổ 30 ngày và độ trễ ghi nhận đã kết thúc. Cần kiểm tra cả **event time** lẫn **label availability time**.

### 8.3. Target encoding cho hồi quy và nhiều lớp

- **Hồi quy:** dùng trung bình mục tiêu theo category, có thể smoothing về trung bình train. Nếu mục tiêu lệch mạnh hoặc có ngoại lệ, trung bình có thể không ổn định; cân nhắc biến đổi mục tiêu hoặc thống kê phù hợp và kiểm tra trên validation.
- **Phân loại nhiều lớp:** có thể tạo \(K\) cột, mỗi cột là tỷ lệ của một lớp, với tổng gần 1 (tùy smoothing và cách chuẩn hóa). Một số mô hình có thể cần bỏ một lớp tham chiếu để tránh dư thừa tuyến tính.
- **Nhãn nhiều nhãn:** mỗi nhãn có thể được mã hóa riêng; cần xác định chính xác ý nghĩa và cách xử lý nhãn thiếu.

Trong mọi trường hợp, cross-fitting phải áp dụng cho **từng thành phần được tính từ nhãn**, không chỉ một cột trong khi các cột target-derived khác vẫn được fit trên toàn bộ dữ liệu.

### 8.4. Category chưa thấy và giá trị thiếu

Khi validation/test có category chưa xuất hiện trong train, không có thống kê nhóm. Cách fallback phổ biến là prior của tập fit. Một số hệ thống có thể dùng category “unknown” được học riêng, nhưng chỉ khi quy tắc đó có ý nghĩa và đủ dữ liệu.

Giá trị thiếu có thể:

- Được xem là một category riêng nếu “không biết” mang ý nghĩa nghiệp vụ.
- Được xử lý bằng quy trình imputation riêng trước target encoding.
- Được giữ thành missing nếu encoder hỗ trợ và quy tắc nhất quán.

Không mặc định missing bằng 0. Cũng không tính prior từ test để tạo fallback cho test; prior phải đến từ phần train tương ứng.

## 9. Đánh giá và kiểm tra leakage

### 9.1. So sánh baseline công bằng

Nên so sánh ít nhất:

- Bỏ đặc trưng category.
- One-hot encoding (khi cardinality cho phép).
- Frequency/count encoding.
- Target encoding có smoothing và cross-fitting.

Giữ nguyên split, metric, dữ liệu đầu vào và ngân sách tuning. Với phân loại lệch lớp, có thể theo dõi ROC-AUC, average precision/PR-AUC, precision/recall tại ngưỡng nghiệp vụ và calibration. Với hồi quy, dùng MAE/RMSE cùng phân tích phần dư.

Không so sánh điểm train của target encoding với điểm validation của one-hot; phải so trên cùng dữ liệu đánh giá chưa tham gia học.

### 9.2. Kiểm tra kỹ thuật

| Kiểm tra | Kỳ vọng |
| --- | --- |
| **OOF coverage** | Mỗi dòng train có đúng một giá trị OOF hợp lệ. |
| **No self-label** | Nhãn dòng \(i\) không tham gia mapping tạo encoding cho dòng \(i\). |
| **Validation isolation** | Nhãn validation/test không tham gia mapping, prior hoặc smoothing fit. |
| **Unseen category** | Category mới được fallback theo quy tắc đã định, thường là prior. |
| **Rare category** | Encoding được làm mượt, không dao động cực đoan chỉ vì một mẫu. |
| **Split phù hợp** | Không có rò rỉ nhóm/thời gian qua cách tạo fold. |
| **Reproducibility** | Seed, phiên bản dữ liệu, fold assignment và tham số được lưu. |

Một phép thử hữu ích là **hoán vị nhãn** (*label permutation*): xáo trộn nhãn trong train rồi tạo lại OOF encoding. Không nên còn tín hiệu dự đoán ổn định trên validation độc lập nếu pipeline không có nguồn leakage khác. Đây là kiểm tra chẩn đoán, không thay thế đánh giá đầy đủ.

### 9.3. Dấu hiệu cần điều tra

- Điểm train tăng rất cao nhưng validation giảm mạnh.
- Category hiếm có encoding gần 0 hoặc 1 bất thường.
- Mô hình dùng category ID có điểm cao bất thường chỉ trên random split.
- Hiệu năng giảm mạnh khi chia theo thời gian hoặc theo thực thể.
- Thay đổi random seed làm metric dao động lớn.
- Category mới chiếm tỷ lệ cao trong production và đều nhận prior.

Các dấu hiệu không tự chứng minh leakage; chúng là lý do để kiểm tra định nghĩa nhãn, cách chia fold, thời điểm sẵn có, mapping và độ ổn định của mẫu.

## 10. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Tính mean theo category trên toàn bộ train rồi gán lại cho train | Nhãn từng dòng tham gia vào feature của chính nó. | Tạo OOF encoding bằng cross-fitting. |
| Tính encoding trước khi cross-validation | Validation fold ảnh hưởng mapping của train fold. | Fit mapping riêng bên trong mỗi fold. |
| Dùng prior tính từ toàn bộ dữ liệu | Thông tin validation/test có thể lọt vào fallback. | Prior chỉ tính từ phần fit mapping. |
| Dùng K-fold ngẫu nhiên cho dữ liệu thời gian | Nhãn tương lai ảnh hưởng đặc trưng quá khứ. | Ordered/expanding encoding và split theo thời gian. |
| Chia dòng ngẫu nhiên khi mục tiêu là thực thể mới | Cùng thực thể xuất hiện ở cả hai phía. | Group-aware split/cross-fitting. |
| Không smoothing nhóm hiếm | Ước lượng cực đoan, overfit. | Smoothing và chọn tham số trên validation. |
| Coi unseen category là 0 | 0 bị hiểu nhầm là tỷ lệ mục tiêu bằng 0. | Fallback prior hoặc category unknown có quy tắc. |
| Tuning smoothing bằng test | Test bị dùng trong phát triển. | Chọn bằng inner CV/validation. |
| Dùng mapping khác nhau giữa train và inference không có kiểm tra | Phân phối đặc trưng lệch, lỗi triển khai. | Lưu mapping, prior, phiên bản và quy tắc transform. |

## 11. Bài tập tự luyện

### Đề bài

**Bài 1 — Tính target mean.** Category A có 10 dòng và 3 nhãn dương. Category B có 2 dòng và cả hai nhãn đều bằng 1. Tính encoding thô cho mỗi nhóm. Nhóm nào dễ bị ước lượng quá tự tin hơn?

**Bài 2 — Smoothing.** Prior train \(\mu=0{,}20\), \(\alpha=10\). Một category có 2 dòng, 0 nhãn dương. Tính target encoding có smoothing. So sánh với encoding thô.

**Bài 3 — Phản ví dụ leakage.** Một category chỉ có đúng một dòng train với nhãn 1. Nếu dùng mean của toàn bộ train để mã hóa category đó, giá trị là bao nhiêu? Vì sao mô hình có thể học sai lệch?

**Bài 4 — OOF.** Có 5 fold. Muốn mã hóa dòng thuộc fold 3 thì mapping phải được fit từ những fold nào? Có được dùng nhãn của fold 3 để tính prior không?

**Bài 5 — Validation.** Bạn đã tạo OOF encoding cho train. Khi biến đổi validation, có nên tạo mapping chỉ từ validation hay dùng mapping fit trên toàn bộ train? Giải thích.

**Bài 6 — Nested CV.** Một nhóm tạo OOF encoding một lần trên toàn bộ dataset, sau đó chạy outer 5-fold CV trên bảng đã mã hóa. Vì sao vẫn có thể leakage giữa outer train và outer validation?

**Bài 7 — Nhóm và thời gian.** Dữ liệu có nhiều giao dịch trên mỗi merchant, nhãn có thể đến muộn 30 ngày. Nếu mục tiêu là dự đoán merchant mới trong tương lai, hãy nêu các điều kiện cần có trong cách chia fold và tạo mapping.

**Bài 8 — Chọn smoothing.** Khi \(\alpha\) tăng, encoding thay đổi ra sao? Vì sao không nên chọn \(\alpha\) chỉ bằng điểm train?

### Gợi ý đối chiếu

1. A: \(3/10=0{,}30\); B: \(2/2=1{,}00\). B chỉ có hai mẫu nên ước lượng 100% dễ dao động mạnh hơn.
2. \((0+10\times0{,}20)/(2+10)=2/12\approx0{,}167\). Encoding thô bằng 0; smoothing kéo kết quả về prior 0,20.
3. Giá trị bằng 1. Nhãn duy nhất của dòng chính là thống kê category, nên feature tiết lộ trực tiếp nhãn.
4. Mapping fit từ folds 1, 2, 4, 5. Prior cũng chỉ tính từ bốn fold đó; không dùng nhãn fold 3.
5. Dùng mapping fit trên toàn bộ train. Validation chỉ được transform; nhãn validation không tham gia mapping hoặc prior.
6. OOF encoding của một dòng outer-train có thể được tạo bằng mapping chứa nhãn của các dòng outer-validation, vì inner OOF được tạo trước khi outer split. Phải tạo lại inner cross-fitting bên trong từng outer-train.
7. Tách merchant theo nhóm nếu cần tổng quát hóa sang merchant chưa thấy; fold validation ở thời gian tương lai; mapping chỉ dùng nhãn đã trưởng thành trước mốc đó; không cho cùng merchant hoặc nhãn chồng lấn lọt qua ranh giới trái với mục tiêu đánh giá.
8. \(\alpha\) lớn kéo encoding về prior nhiều hơn, giảm biến động nhóm hiếm nhưng có thể làm mất tín hiệu. Chọn bằng validation/CV; điểm train có thể tăng giả tạo do target leakage và không phản ánh khả năng tổng quát hóa.

## Ghi nhớ

- **Target encoding dùng nhãn để tạo đặc trưng**, vì vậy phải được fit bên trong quy trình huấn luyện và chia dữ liệu.
- **Smoothing** kéo thống kê nhóm ít mẫu về prior của phần fit, giúp giảm ước lượng cực đoan; nó không thay thế cross-fitting.
- **OOF cross-fitting** bảo đảm mỗi dòng train được mã hóa bằng mapping không dùng nhãn của chính fold chứa dòng đó.
- **Validation/test chỉ transform** bằng mapping và prior fit trên phần train tương ứng; không dùng nhãn đánh giá để tạo encoding.
- Với dữ liệu **theo nhóm hoặc thời gian**, cần GroupKFold/ordered encoding và xử lý nhãn đến muộn; K-fold ngẫu nhiên có thể vẫn rò rỉ.
- Đánh giá target encoding bằng validation/CV và test độc lập, so với baseline, kiểm tra category hiếm/unseen và theo dõi hiệu năng khi dữ liệu mới xuất hiện.
