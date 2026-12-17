
# LIME và độ nhạy với cách lấy mẫu lân cận

LIME (*Local Interpretable Model-agnostic Explanations*) giải thích một dự đoán riêng lẻ bằng cách xây dựng một mô hình đơn giản có thể diễn giải quanh điểm dữ liệu đang xét. Thay vì cố mô tả toàn bộ mô hình phức tạp, LIME tạo các biến thể lân cận, hỏi mô hình gốc dự đoán gì trên những biến thể đó, rồi fit một mô hình thay thế có trọng số để xấp xỉ hành vi cục bộ.

Một lời giải thích LIME có thể thay đổi khi ta thay random seed, số mẫu perturbation, phân phối lấy mẫu, cách đo khoảng cách hoặc độ rộng kernel. Đây không chỉ là chi tiết triển khai: các lựa chọn đó quyết định “lân cận” nào được dùng làm bằng chứng cho lời giải thích. Nếu hai lần chạy cho ra những đặc trưng quan trọng hoặc dấu hệ số rất khác nhau, người dùng cần biết lời giải thích đang bất ổn đến mức nào.

Bài học thuộc chương **Giải thích mô hình** của module **AI_MACHINE_LEARNING**. Ta sẽ tìm hiểu cơ chế local surrogate của LIME, cách tạo và gán trọng số cho các mẫu lân cận, vì sao lấy mẫu ảnh hưởng kết quả, cách đo độ ổn định và cách thiết kế một thí nghiệm độ nhạy có thể lặp lại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục tiêu và giới hạn của LIME.
2. Mô tả quy trình tạo perturbation, tính khoảng cách, gán trọng số và fit local surrogate.
3. Phân biệt fidelity cục bộ với stability của lời giải thích.
4. Phân tích ảnh hưởng của random seed, số mẫu, kernel width và phân phối lấy mẫu.
5. Nhận diện perturbation phi thực tế và vấn đề phá vỡ tương quan giữa đặc trưng.
6. Thiết kế kiểm tra độ nhạy bằng nhiều lần lấy mẫu và nhiều cấu hình lân cận.
7. Diễn giải hệ số LIME đúng phạm vi, tránh biến giải thích thành kết luận nhân quả.
8. Thực hành với `LimeTabularExplainer` và đánh giá mức đồng thuận giữa các lần chạy.

## 1. LIME giải quyết bài toán gì?

### 1.1. Mô hình phức tạp khó giải thích từng dự đoán

Một mô hình như gradient-boosted trees, random forest hoặc neural network có thể dự đoán tốt nhưng không trực tiếp cho biết vì sao một quan sát nhận một score cụ thể. Người dùng thường cần trả lời một câu hỏi cục bộ:

> Vì sao mô hình dự đoán xác suất lớp dương cao cho chính quan sát này?

LIME tiếp cận câu hỏi bằng cách xấp xỉ hành vi của mô hình gốc quanh một điểm \(x\) bằng một mô hình đơn giản \(g\), chẳng hạn hồi quy tuyến tính thưa hoặc cây nhỏ.

### 1.2. Giải thích cục bộ khác giải thích toàn cục

Giải thích toàn cục mô tả hành vi trung bình của mô hình trên một miền dữ liệu rộng. Giải thích cục bộ chỉ cố gắng mô tả hành vi quanh một quan sát cụ thể.

Ví dụ, một mô hình dự đoán rủi ro tín dụng có thể dùng tuổi, thu nhập, lịch sử thanh toán và dư nợ. Với một hồ sơ cụ thể, LIME có thể cho thấy các điều kiện thu nhập và lịch sử thanh toán là những yếu tố làm score tăng hoặc giảm trong vùng lân cận được khảo sát.

Kết quả này không khẳng định cùng các yếu tố đó luôn quan trọng với mọi hồ sơ. Một quan sát khác có thể nằm ở vùng khác của không gian đặc trưng và nhận lời giải thích khác.

### 1.3. LIME là mô hình thay thế cục bộ

Gọi:

- \(f(x)\): đầu ra của mô hình gốc tại điểm \(x\).
- \(g(z)\): mô hình thay thế đơn giản, có thể diễn giải.
- \(z\): một biến thể được tạo từ điểm cần giải thích.
- \(\pi_x(z)\): trọng số biểu thị mức độ gần của \(z\) với \(x\).
- \(L(f,g,\pi_x)\): độ mất mát khi \(g\) xấp xỉ \(f\) trên các mẫu có trọng số.
- \(\Omega(g)\): độ phức tạp của mô hình giải thích.

Mục tiêu tổng quát của LIME có thể viết:

\[
\boxed{
\xi(x)=
\arg\min_{g\in\mathcal G}
\left[
L(f,g,\pi_x)+\Omega(g)
\right].
}
\]

\(\mathcal G\) là họ mô hình giải thích được phép dùng, ví dụ các mô hình tuyến tính chỉ giữ một số ít đặc trưng. \(L\) ưu tiên mô hình thay thế bám sát dự đoán của mô hình gốc ở vùng gần \(x\); \(\Omega(g)\) phạt lời giải thích quá phức tạp.

LIME vì vậy phải cân bằng hai mục tiêu:

- **Local fidelity:** mô hình thay thế xấp xỉ mô hình gốc tốt trong vùng được xem là lân cận.
- **Interpretability:** mô hình thay thế đủ đơn giản để con người hiểu được.

Một lời giải thích đơn giản nhưng không xấp xỉ tốt mô hình gốc là không hữu ích. Một lời giải thích rất chính xác nhưng có quá nhiều đặc trưng hoặc cấu trúc phức tạp cũng khó diễn giải.

## 2. Quy trình tạo lời giải thích LIME

### 2.1. Chọn điểm cần giải thích

Ta chọn một quan sát \(x\) và lấy dự đoán của mô hình gốc. Với phân loại nhị phân, đầu ra thường là xác suất lớp dương \(f_1(x)\), nhưng có thể giải thích score của một lớp cụ thể trong bài toán nhiều lớp.

Phải xác định rõ lớp đang giải thích. Hệ số dương có nghĩa đặc trưng làm đầu ra của lớp được chọn tăng trong mô hình thay thế; nếu đổi lớp mục tiêu, dấu và độ lớn có thể đổi.

### 2.2. Tạo các mẫu perturbation

LIME tạo nhiều biến thể \(z_1,z_2,\ldots,z_m\) quanh điểm \(x\). Cách tạo biến thể phụ thuộc loại dữ liệu:

- Tabular: thay đổi một số đặc trưng số hoặc phân loại theo một cơ chế lấy mẫu.
- Text: loại bỏ hoặc giữ các từ/token để tạo các phiên bản văn bản.
- Image: ẩn hoặc giữ các superpixel để tạo ảnh biến thể.

Với mỗi biến thể, LIME gọi mô hình gốc để lấy dự đoán. Tập dữ liệu cục bộ vì vậy có dạng:

\[
\mathcal D_x=
\{(z_i,f(z_i),\pi_x(z_i))\}_{i=1}^{m}.
\]

### 2.3. Đo khoảng cách và gán trọng số

Khoảng cách \(d(x,z)\) đo độ khác nhau giữa điểm gốc và perturbation. Một kernel locality thường dùng có dạng:

\[
\boxed{
\pi_x(z)=
\exp\left(-\frac{d(x,z)^2}{\sigma^2}\right),
}
\]

trong đó \(\sigma\) là độ rộng kernel. Một số cài đặt có thể dùng hệ số hoặc quy ước scale khác; điều quan trọng là điểm càng gần thường nhận trọng số càng lớn.

Nếu \(\sigma\) nhỏ, trọng số tập trung mạnh vào các perturbation rất gần \(x\). Nếu \(\sigma\) lớn, nhiều perturbation xa hơn cũng có ảnh hưởng đáng kể đến local surrogate.

### 2.4. Fit mô hình thay thế có trọng số

LIME fit mô hình đơn giản trên các cặp perturbation và dự đoán của mô hình gốc, dùng \(\pi_x(z_i)\) làm sample weight. Với local linear model:

\[
g(z)=\beta_0+\sum_{j=1}^{p}\beta_j z_j.
\]

Các hệ số được dùng để mô tả hướng và mức ảnh hưởng cục bộ trong mô hình thay thế. LIME thường giới hạn số đặc trưng hiển thị để lời giải thích ngắn gọn.

### 2.5. Trả về lời giải thích

Kết quả thường liệt kê một số đặc trưng cùng trọng số:

- Trọng số dương: đặc trưng làm tăng đầu ra của lớp đang giải thích trong local surrogate.
- Trọng số âm: đặc trưng làm giảm đầu ra của lớp đó.
- Độ lớn tuyệt đối: mức đóng góp tương đối trong mô hình thay thế cục bộ, phụ thuộc cách mã hóa, scale và thiết kế lấy mẫu.

Không diễn giải hệ số như tác động nhân quả. LIME mô tả quan hệ giữa perturbation và dự đoán của mô hình gốc trong một vùng được tạo ra bởi quy trình lấy mẫu.

## 3. Vì sao cách lấy mẫu lân cận quyết định lời giải thích?

### 3.1. Lân cận không tự tồn tại

Một điểm \(x\) không có một tập lân cận duy nhất đúng cho mọi mục tiêu. “Gần” có thể được định nghĩa bằng khoảng cách Euclidean, cosine, khoảng cách trên không gian đã scale hoặc một quy tắc dựa trên miền ứng dụng.

Ngay cả khi cố định metric khoảng cách, phân phối tạo perturbation vẫn quyết định những vùng nào được lấy mẫu nhiều. Local surrogate được fit trên chính các điểm này; đổi cách lấy mẫu có thể đổi hệ số và thứ hạng đặc trưng.

### 3.2. Random seed

Với cùng cấu hình, các lần lấy mẫu ngẫu nhiên có thể tạo ra các perturbation khác nhau. Khi số mẫu hữu hạn, local surrogate có thể thay đổi theo seed.

Nếu một đặc trưng luôn nằm trong top quan trọng và giữ cùng dấu qua nhiều seed, lời giải thích có dấu hiệu ổn định hơn theo nguồn biến động này. Nếu các đặc trưng đổi thứ hạng hoặc đổi dấu mạnh, cần báo cáo độ nhạy thay vì trình bày một lần chạy như kết luận chắc chắn.

### 3.3. Số lượng perturbation

Số mẫu `num_samples` quyết định lượng dữ liệu cục bộ dùng để fit surrogate:

- Quá ít mẫu: hệ số có thể dao động mạnh và phụ thuộc vào vài perturbation.
- Nhiều mẫu hơn: có thể giảm biến động do Monte Carlo, nhưng không sửa được phân phối lấy mẫu sai hoặc perturbation phi thực tế.
- Quá nhiều mẫu: tăng thời gian gọi mô hình gốc và chi phí tính toán; lợi ích có thể giảm dần.

Không có một giá trị `num_samples` phù hợp cho mọi bài toán. Cần quan sát độ ổn định khi tăng số mẫu và kiểm tra local fidelity cùng lúc.

### 3.4. Kernel width

Kernel width \(\sigma\) điều khiển mức độ tập trung vào vùng gần \(x\):

- \(\sigma\) nhỏ: tập trung hẹp, giải thích có thể sát hành vi rất gần điểm nhưng ít perturbation nhận trọng số đáng kể.
- \(\sigma\) lớn: vùng ảnh hưởng rộng hơn, nhiều perturbation tham gia; lời giải thích có thể phản ánh hành vi rộng hơn nhưng kém cục bộ.

Kernel width quá nhỏ có thể làm effective sample size rất thấp. Kernel width quá lớn có thể khiến mô hình tuyến tính xấp xỉ một vùng không còn tuyến tính. Vì vậy, nên kiểm tra cả số mẫu có trọng số đáng kể và fidelity của surrogate.

### 3.5. Phân phối perturbation

Đối với dữ liệu tabular, một lựa chọn lấy mẫu độc lập từng đặc trưng có thể tạo ra các tổ hợp hiếm hoặc bất khả thi. Ví dụ:

- Tuổi rất nhỏ kết hợp với số năm làm việc lớn hơn tuổi.
- Mã ngành nghề không tương thích với một nhóm quy tắc khác.
- Tổng các thành phần ngân sách không bằng tổng ngân sách đã khai báo.
- Một cặp đặc trưng có tương quan mạnh bị lấy mẫu như thể độc lập.

Những perturbation này có thể nằm ngoài manifold của dữ liệu thực. Mô hình gốc vẫn trả dự đoán, nhưng dự đoán trên các trường hợp phi thực tế có thể làm local surrogate học một hành vi không có ý nghĩa trong môi trường thật.

### 3.6. Feature discretization và cách biểu diễn

Với đặc trưng liên tục, LIME có thể chia giá trị thành các khoảng (discretization) rồi giải thích điều kiện như “thu nhập > ngưỡng”. Cách chia khoảng ảnh hưởng đến biến thể được tạo và cách diễn đạt kết quả.

Thay đổi số bin, ranh giới bin, cách scale hoặc cách biểu diễn biến phân loại có thể làm đổi đặc trưng được chọn và trọng số. Vì vậy, khi so sánh lời giải thích qua nhiều lần chạy, phải giữ cố định các lựa chọn biểu diễn hoặc xem chúng như các yếu tố độ nhạy cần kiểm tra riêng.

### 3.7. Lấy mẫu quanh instance hay từ phân phối huấn luyện?

Với tabular, cần phân biệt nơi perturbation được sinh ra với nơi chúng nhận trọng số lớn. Trong một số phiên bản `LimeTabularExplainer`, các đặc trưng liên tục được lấy mẫu từ phân phối ước lượng trên dữ liệu huấn luyện; sau đó khoảng cách đến instance quyết định trọng số locality. Tham số `sample_around_instance` có thể thay đổi tâm lấy mẫu từ thống kê của tập huấn luyện sang chính instance đang giải thích.

Hai cách này tạo ra neighborhood khác nhau. Lấy mẫu quanh phân phối huấn luyện có thể tạo nhiều điểm xa instance rồi giảm trọng số bằng kernel. Lấy mẫu quanh instance tập trung perturbation gần điểm hơn, nhưng vẫn có thể tạo tổ hợp phi thực tế nếu các đặc trưng bị thay đổi độc lập. Hãy ghi lại tham số này và kiểm tra hành vi của phiên bản thư viện đang dùng; không giả định mọi implementation hoặc modality dùng cùng một quy tắc lấy mẫu.

## 4. Fidelity và stability là hai tiêu chí khác nhau

### 4.1. Local fidelity

Local fidelity đo mức độ mô hình giải thích \(g\) tái tạo dự đoán của mô hình gốc \(f\) trên các perturbation lân cận có trọng số. Với bài toán hồi quy score, có thể dùng weighted \(R^2\), weighted mean squared error hoặc một metric phù hợp khác.

Một surrogate có fidelity thấp nghĩa là lời giải thích đơn giản không mô tả tốt hành vi mô hình gốc trong vùng đang xét. Khi đó, không nên diễn giải các hệ số như một bản tóm tắt đáng tin cậy của dự đoán.

### 4.2. Stability

Stability đo mức độ lời giải thích thay đổi khi lặp lại quy trình dưới những biến động được xác định, ví dụ:

- Thay random seed nhưng giữ nguyên cấu hình.
- Tăng số perturbation.
- Thay kernel width trong một khoảng hợp lý.
- Thay đổi nhẹ phân phối lấy mẫu hoặc cách biểu diễn.

Một lời giải thích ổn định có thể lặp lại tương đối nhất quán trong những điều kiện đó. Tuy nhiên, ổn định không tự chứng minh fidelity cao. Một surrogate có thể nhất quán qua nhiều lần chạy nhưng vẫn xấp xỉ kém mô hình gốc.

### 4.3. Bốn trường hợp khi xem fidelity và stability cùng nhau

| Local fidelity | Stability | Cách diễn giải |
| --- | --- | --- |
| Cao | Cao | Lời giải thích vừa bám mô hình gốc vừa lặp lại ổn định trong các điều kiện đã thử. |
| Cao | Thấp | Mỗi lần chạy có thể xấp xỉ tốt, nhưng các đặc trưng được chọn hoặc trọng số thay đổi; cần báo cáo độ nhạy. |
| Thấp | Cao | Lời giải thích lặp lại được nhưng không mô tả tốt mô hình gốc; không nên xem là giải thích trung thành. |
| Thấp | Thấp | Lời giải thích vừa không ổn định vừa không đủ fidelity; cần xem lại cách lấy mẫu hoặc chọn phương pháp khác. |

Không có một ngưỡng fidelity hoặc stability chung cho mọi ứng dụng. Ngưỡng phải gắn với mục tiêu, loại mô hình, miền dữ liệu và mức rủi ro.

### 4.4. Effective sample size của trọng số locality

Một số lượng perturbation lớn không đồng nghĩa có nhiều mẫu đóng góp đáng kể. Nếu phần lớn trọng số gần bằng 0 và chỉ vài điểm có trọng số cao, surrogate thực tế được fit trên rất ít thông tin cục bộ.

Một chỉ báo thường dùng là effective sample size:

\[
\boxed{
n_{\mathrm{eff}}=
\frac{\left(\sum_{i=1}^{m}w_i\right)^2}
{\sum_{i=1}^{m}w_i^2},
\qquad w_i=\pi_x(z_i).
}
\]

Nếu các trọng số bằng nhau, \(n_{\mathrm{eff}}=m\). Nếu chỉ một số ít điểm mang trọng số lớn, \(n_{\mathrm{eff}}\) nhỏ hơn nhiều so với số perturbation đã tạo.

Effective sample size giúp nhận ra kernel quá hẹp hoặc tập perturbation không tập trung đúng vùng. Đây là chỉ báo chẩn đoán, không thay thế local fidelity hoặc kiểm tra tính hợp lệ của dữ liệu.

## 5. Đo độ ổn định của lời giải thích

### 5.1. Độ ổn định của tập đặc trưng top-k

Giả sử hai lần chạy tạo ra hai tập đặc trưng quan trọng nhất \(A_k\) và \(B_k\). Có thể dùng Jaccard similarity:

\[
\boxed{
J(A_k,B_k)=
\frac{|A_k\cap B_k|}{|A_k\cup B_k|}.
}
\]

Giá trị 1 nghĩa là hai tập top-k giống hệt nhau; 0 nghĩa là không có đặc trưng chung. Chỉ số này không xem xét thứ tự hoặc độ lớn trọng số.

### 5.2. Độ ổn định thứ hạng

Nếu quan tâm thứ tự quan trọng, có thể tính Spearman rank correlation giữa các vector trọng số hoặc thứ hạng đặc trưng qua nhiều lần chạy. Khi một đặc trưng không xuất hiện trong danh sách giải thích, cần quy ước rõ cách xử lý: gán trọng số 0, xem là không được chọn, hoặc đánh giá riêng xác suất xuất hiện trong top-k.

### 5.3. Độ ổn định dấu và độ lớn hệ số

Với mỗi đặc trưng, có thể đo:

- Tỷ lệ lần chạy mà hệ số dương.
- Tỷ lệ lần chạy mà hệ số âm.
- Trung vị và khoảng phân vị của hệ số.
- Độ lệch chuẩn hoặc hệ số biến thiên khi thang đo cho phép.

Nếu dấu hệ số đổi thường xuyên, không nên khẳng định đặc trưng đó nhất quán làm tăng hoặc giảm dự đoán. Nếu độ lớn thay đổi nhưng dấu ổn định, hướng tác động trong surrogate có thể nhất quán hơn độ mạnh.

### 5.4. Stability trên nhiều nguồn biến động

Nên tách các thí nghiệm:

1. **Monte Carlo stability:** đổi seed, giữ nguyên mọi tham số khác.
2. **Sample-size stability:** tăng số perturbation, giữ seed hoặc lặp nhiều seed ở từng mức.
3. **Kernel stability:** thay kernel width trong một dải hợp lý.
4. **Representation stability:** thay discretization hoặc cách mã hóa khi đó là lựa chọn cần đánh giá.
5. **Distribution stability:** so sánh cách lấy mẫu độc lập với cách lấy mẫu có điều kiện hoặc tôn trọng ràng buộc miền.

Không nên thay tất cả tham số cùng lúc rồi quy mọi thay đổi cho random seed. Mỗi thí nghiệm nên cô lập một nguồn biến động để có thể diễn giải nguyên nhân.

## 6. Thực hành với LIME cho dữ liệu tabular

### 6.1. Cài đặt

~~~bash
pip install lime scikit-learn numpy scipy
~~~

### 6.2. Tạo mô hình phân loại và giải thích một quan sát

Ví dụ sau dùng dữ liệu số để minh họa. Trong dự án thực tế, thay dữ liệu giả lập bằng tập train đã được xử lý đúng quy trình. Mô hình gốc phải có hàm dự đoán xác suất tương thích với LIME.

~~~python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from lime.lime_tabular import LimeTabularExplainer

X, y = make_classification(
    n_samples=3000,
    n_features=10,
    n_informative=5,
    n_redundant=2,
    weights=[0.8, 0.2],
    class_sep=1.0,
    random_state=42,
)

feature_names = [f"feature_{i}" for i in range(X.shape[1])]
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42,
)

model = RandomForestClassifier(
    n_estimators=300,
    min_samples_leaf=3,
    random_state=42,
)
model.fit(X_train, y_train)

instance = X_test[0]
explainer = LimeTabularExplainer(
    training_data=X_train,
    feature_names=feature_names,
    class_names=["negative", "positive"],
    mode="classification",
    discretize_continuous=True,
    random_state=17,
)

explanation = explainer.explain_instance(
    data_row=instance,
    predict_fn=model.predict_proba,
    labels=(1,),
    num_features=6,
    num_samples=5000,
)

print("Model probabilities:", model.predict_proba(instance.reshape(1, -1))[0])
print("LIME explanation for positive class:")
for condition, weight in explanation.as_list(label=1):
    print(f"{condition}: {weight:+.4f}")
print("Local surrogate score:", explanation.score)
~~~

`explanation.score` là điểm đánh giá surrogate do implementation trả về cho lời giải thích; cần đọc tài liệu phiên bản thư viện để hiểu chính xác cách tính. Không mặc định điểm này là chất lượng toàn cục của mô hình gốc.

### 6.3. Đọc kết quả

- Xác suất từ `model.predict_proba` là dự đoán của mô hình gốc.
- Các điều kiện và trọng số trong `explanation.as_list(label=1)` mô tả local surrogate cho lớp dương.
- Trọng số dương/âm là theo đầu ra surrogate của lớp được chọn.
- Số đặc trưng hiển thị được giới hạn bởi `num_features`.
- `num_samples` ảnh hưởng tập perturbation dùng để fit surrogate.

Một điều kiện như `feature_2 > 0.4` không có nghĩa thay đổi feature đó trong thực tế sẽ gây ra thay đổi xác suất đúng bằng trọng số. Nó chỉ mô tả quan hệ trong surrogate trên các perturbation được tạo.

## 7. Thí nghiệm độ nhạy theo random seed

### 7.1. Lặp lại cùng cấu hình

Để kiểm tra biến động do lấy mẫu ngẫu nhiên, tạo nhiều explainer với seed khác nhau, giữ nguyên dữ liệu train, điểm cần giải thích, số mẫu, kernel width và cách biểu diễn.

~~~python
def explain_with_seed(seed, num_samples=5000, kernel_width=None):
    explainer_kwargs = {
        "training_data": X_train,
        "feature_names": feature_names,
        "class_names": ["negative", "positive"],
        "mode": "classification",
        "discretize_continuous": True,
        "random_state": seed,
    }
    if kernel_width is not None:
        explainer_kwargs["kernel_width"] = kernel_width

    local_explainer = LimeTabularExplainer(**explainer_kwargs)
    exp = local_explainer.explain_instance(
        data_row=instance,
        predict_fn=model.predict_proba,
        labels=(1,),
        num_features=6,
        num_samples=num_samples,
    )
    return dict(exp.as_map()[1])


seeds = [11, 23, 37, 41, 59, 73, 89, 101]
weights_by_seed = {
    seed: explain_with_seed(seed)
    for seed in seeds
}
~~~

`as_map()[1]` trả về các cặp chỉ số đặc trưng và trọng số cho lớp 1. Dùng chỉ số đặc trưng giúp so sánh cùng một đặc trưng giữa các lần chạy mà không phụ thuộc chuỗi điều kiện hiển thị.

### 7.2. So sánh top-k bằng Jaccard

~~~python
from itertools import combinations


def top_k_features(weights, k=5):
    return {
        feature_idx
        for feature_idx, weight in sorted(
            weights.items(),
            key=lambda item: abs(item[1]),
            reverse=True,
        )[:k]
    }


top_sets = {
    seed: top_k_features(weights, k=5)
    for seed, weights in weights_by_seed.items()
}

jaccard_scores = []
for seed_a, seed_b in combinations(seeds, 2):
    set_a = top_sets[seed_a]
    set_b = top_sets[seed_b]
    union = set_a | set_b
    score = len(set_a & set_b) / len(union) if union else 1.0
    jaccard_scores.append(score)

print("Mean pairwise top-5 Jaccard:", np.mean(jaccard_scores))
~~~

Jaccard trung bình cao cho thấy các lần chạy thường chọn cùng nhóm đặc trưng top-5. Tuy nhiên, nó không cho biết thứ hạng bên trong top-5 có giống nhau hay dấu hệ số có ổn định hay không.

### 7.3. So sánh thứ hạng và dấu hệ số

~~~python
from scipy.stats import spearmanr

feature_indices = range(X_train.shape[1])


def dense_weight_vector(weights):
    return np.array([
        weights.get(i, 0.0)
        for i in feature_indices
    ])


rank_correlations = []
for seed_a, seed_b in combinations(seeds, 2):
    vector_a = dense_weight_vector(weights_by_seed[seed_a])
    vector_b = dense_weight_vector(weights_by_seed[seed_b])
    correlation = spearmanr(vector_a, vector_b).correlation
    rank_correlations.append(correlation)

print("Mean pairwise Spearman:", np.nanmean(rank_correlations))

sign_consistency = {}
for feature_idx in feature_indices:
    values = np.array([
        weights.get(feature_idx, 0.0)
        for weights in weights_by_seed.values()
    ])
    nonzero = values[values != 0]
    if nonzero.size:
        sign_consistency[feature_names[feature_idx]] = max(
            np.mean(nonzero > 0),
            np.mean(nonzero < 0),
        )

print("Sign consistency:", sign_consistency)
~~~

Spearman gần 1 cho thấy thứ hạng tương đối của vector trọng số khá giống nhau. Tuy nhiên, các đặc trưng bị bỏ khỏi lời giải thích được gán 0 trong ví dụ; quy ước này có thể ảnh hưởng tương quan. Cần ghi rõ cách xử lý đặc trưng không được chọn.

Sign consistency gần 1 cho thấy khi một đặc trưng có trọng số khác 0, dấu của nó ít thay đổi qua các seed. Nó không chứng minh đặc trưng đó có quan hệ nhân quả với kết quả.

## 8. Thí nghiệm độ nhạy theo số mẫu và kernel width

### 8.1. Thay đổi một yếu tố tại một thời điểm

Để đánh giá ảnh hưởng của `num_samples`, có thể thử một dãy như 1.000, 3.000, 5.000 và 10.000. Với mỗi mức, chạy nhiều seed để tách biến động Monte Carlo khỏi thay đổi do kích thước mẫu.

Để đánh giá kernel width, giữ cố định số mẫu và seed, rồi thử một số giá trị nhỏ, vừa và lớn quanh cấu hình ban đầu. Trong LIME tabular, khoảng cách thường được tính trên biểu diễn đã chuẩn hóa của dữ liệu perturbation; giá trị kernel width vì vậy phải được diễn giải theo đúng thang đo của implementation.

### 8.2. Bảng ghi nhận kết quả

| Cấu hình | Số mẫu | Kernel width | Fidelity | Top-k Jaccard | Spearman |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 1.000 | Mặc định | Chưa đo | Chưa đo | Chưa đo |
| B | 3.000 | Mặc định | Chưa đo | Chưa đo | Chưa đo |
| C | 5.000 | Mặc định | Chưa đo | Chưa đo | Chưa đo |
| D | 10.000 | Mặc định | Chưa đo | Chưa đo | Chưa đo |
| E | 5.000 | Nhỏ hơn | Chưa đo | Chưa đo | Chưa đo |
| F | 5.000 | Lớn hơn | Chưa đo | Chưa đo | Chưa đo |

Không điền các số giả định vào báo cáo như thể đã đo được. Hãy chạy thí nghiệm trên dữ liệu của dự án và ghi số lần lặp, seed, phiên bản thư viện, cách tính fidelity và quy ước chọn top-k.

### 8.3. Chọn cấu hình

Không nên chọn cấu hình chỉ vì lời giải thích trông ổn định nhất. Một kernel rộng có thể làm các lần chạy giống nhau nhưng local surrogate lại mô tả vùng quá rộng. Một kernel hẹp có thể có fidelity tốt quanh điểm nhưng effective sample size quá thấp.

Hãy xem đồng thời:

- Local fidelity trên perturbation có trọng số.
- Effective sample size.
- Mức đồng thuận top-k, thứ hạng và dấu hệ số.
- Tính hợp lệ của perturbation trong miền ứng dụng.
- Chi phí tính toán và khả năng tái lập.

Nếu không có cấu hình nào cho fidelity và stability chấp nhận được, cần xem lại cách tạo lân cận hoặc chọn phương pháp giải thích khác.


## 9. Khác biệt giữa tabular, text và image

### 9.1. Tabular

Với dữ liệu bảng, perturbation có thể thay đổi giá trị đặc trưng theo phân phối học từ dữ liệu huấn luyện. Cần quan tâm:

- Các đặc trưng có thang đo khác nhau.
- Tương quan giữa các cột.
- Ràng buộc logic giữa các biến.
- Biến phân loại có số lượng category lớn hoặc category hiếm.
- Missing value và quy tắc tiền xử lý của mô hình gốc.

Nếu mô hình gốc dùng pipeline tiền xử lý riêng, hàm dự đoán truyền cho LIME phải nhận đúng dạng dữ liệu đầu vào mà pipeline mong đợi. Không giải thích trên một biểu diễn đã biến đổi rồi gọi nhầm hàm dự đoán nhận dữ liệu thô.

### 9.2. Text

Với văn bản, LIME thường tạo perturbation bằng cách giữ hoặc loại bỏ các từ/token được chọn, rồi gọi mô hình gốc trên văn bản đã biến đổi. Độ nhạy có thể đến từ:

- Cách tokenize và xác định từ/token.
- Có giữ dấu câu, stop words hoặc cụm từ hay không.
- Tỷ lệ từ bị loại trong mỗi perturbation.
- Cách xử lý khoảng trắng và văn bản sau khi xóa token.
- Mô hình ngôn ngữ có phản ứng mạnh với những câu bị mất ngữ pháp hay không.

Một perturbation bỏ các từ rời rạc có thể tạo ra câu không tự nhiên. Nếu mô hình gốc nhạy với lỗi cú pháp hoặc phân phối văn bản khác thường, lời giải thích có thể phản ánh phản ứng với câu giả lập hơn là bằng chứng trong văn bản tự nhiên.

### 9.3. Image

Với ảnh, LIME thường phân đoạn ảnh thành superpixel rồi bật/tắt từng vùng. Kết quả phụ thuộc:

- Thuật toán phân đoạn và số superpixel.
- Cách thay vùng bị tắt (màu trung bình, blur hoặc giá trị khác).
- Kích thước và hình dạng các vùng.
- Phân phối chọn tập superpixel trong perturbation.
- Cách resize, normalize và tiền xử lý trước khi đưa ảnh vào mô hình.

Nếu thay đổi thuật toán phân đoạn, ta đang thay đổi đơn vị giải thích. Vì vậy, cần tách độ nhạy do lấy mẫu superpixel khỏi độ nhạy do cách phân đoạn ảnh.

### 9.4. Không so sánh trực tiếp độ lớn trọng số giữa các modality

Trọng số LIME cho tabular, text và image phụ thuộc cách biểu diễn perturbation, scale và surrogate. Không nên so sánh trực tiếp độ lớn hệ số giữa các loại dữ liệu như thể chúng cùng một đơn vị đo.

## 10. Perturbation phi thực tế và tương quan đặc trưng

### 10.1. Vấn đề độc lập giả định

Một số cách lấy mẫu tabular thay đổi từng đặc trưng tương đối độc lập. Nhưng dữ liệu thực thường có phụ thuộc:

- Thu nhập và số năm kinh nghiệm.
- Dung tích động cơ và công suất.
- Huyết áp tâm thu và tâm trương.
- Tổng số tiền và các thành phần cấu thành tổng.

Nếu lấy mẫu độc lập, LIME có thể tạo các tổ hợp không xuất hiện trong thực tế. Mô hình gốc vẫn trả kết quả, nhưng local surrogate đang học từ các điểm nằm ngoài phân phối hợp lý.

### 10.2. Sampling có điều kiện

Một hướng cải thiện là tạo perturbation có điều kiện theo các đặc trưng liên quan hoặc dùng bộ sinh dữ liệu tôn trọng cấu trúc miền. Ví dụ, khi thay đổi thu nhập, có thể lấy mẫu số năm kinh nghiệm từ phân phối có điều kiện theo tuổi thay vì lấy độc lập.

Sampling có điều kiện giúp giữ quan hệ dữ liệu thực hơn, nhưng cũng có lựa chọn mô hình hóa riêng và có thể làm lời giải thích phụ thuộc vào bộ sinh. Cần kiểm tra chất lượng perturbation và công khai giả định.

### 10.3. Ràng buộc miền

Có thể áp dụng quy tắc để loại bỏ hoặc sửa perturbation vi phạm logic miền. Tuy nhiên, việc loại bỏ điểm cũng thay đổi phân phối lân cận và có thể làm giảm effective sample size.

Không nên sửa dữ liệu sau khi sinh mà không ghi lại quy tắc. Hãy báo cáo:

- Những ràng buộc nào được áp dụng.
- Bao nhiêu perturbation bị loại hoặc điều chỉnh.
- Phân phối sau điều chỉnh khác phân phối ban đầu ra sao.
- Fidelity và stability thay đổi như thế nào.

### 10.4. Khi nào cần nghi ngờ lời giải thích?

Các dấu hiệu cần kiểm tra thêm:

- Local fidelity thấp.
- Effective sample size rất nhỏ.
- Top-k thay đổi mạnh giữa các seed.
- Dấu hệ số thay đổi thường xuyên.
- Perturbation vi phạm nhiều ràng buộc thực tế.
- Lời giải thích thay đổi mạnh khi điều chỉnh kernel width nhỏ.
- Các đặc trưng tương quan bị gán trọng số trái ngược khó giải thích.

Những dấu hiệu này không tự chứng minh LIME sai, nhưng cho thấy kết quả phụ thuộc mạnh vào thiết kế lân cận hoặc không mô tả tốt mô hình gốc.

## 11. Các yếu tố cần cố định khi so sánh lời giải thích

Khi so sánh LIME giữa các lần chạy hoặc giữa các mô hình, cần ghi rõ:

| Yếu tố | Cần ghi nhận |
| --- | --- |
| Điểm cần giải thích | ID/định danh quan sát, phiên bản dữ liệu và thời điểm. |
| Mô hình gốc | Phiên bản model, pipeline và output/class được giải thích. |
| Background data | Nguồn, thời gian, số mẫu và cách lấy tập train/background. |
| Perturbation | Cơ chế lấy mẫu và tham số liên quan. |
| Randomness | Seed, số lần lặp và thư viện sinh số ngẫu nhiên. |
| Distance | Metric khoảng cách và không gian biểu diễn. |
| Kernel | Kernel function và kernel width. |
| Representation | Discretization, encoding, feature names và thứ tự cột. |
| Surrogate | Loại mô hình, feature selection và số đặc trưng hiển thị. |
| Fidelity | Metric và cách tính trên perturbation có trọng số. |
| Stability | Jaccard, rank correlation, sign consistency và số lần lặp. |
| Environment | Phiên bản LIME, NumPy, scikit-learn và các dependency. |

Nếu thay đổi đồng thời mô hình gốc, background data, kernel và số perturbation, không thể quy thay đổi lời giải thích cho riêng một yếu tố.

## 12. Giới hạn của LIME

### 12.1. Lời giải thích chỉ có giá trị trong lân cận được định nghĩa

LIME không khẳng định mô hình tuyến tính cục bộ đúng ở mọi vùng. Kết quả chỉ có ý nghĩa tương ứng với cách tạo perturbation, khoảng cách, kernel và miền dữ liệu đã chọn.

### 12.2. Stability không phải tính đúng đắn

Một lời giải thích ổn định có thể vẫn có fidelity thấp. Ngược lại, một lời giải thích có fidelity tốt ở mỗi lần chạy vẫn có thể không ổn định về thứ hạng đặc trưng. Cần báo cáo cả hai.

### 12.3. LIME không giải thích nhân quả

Trọng số dương/âm không chứng minh can thiệp vào một đặc trưng sẽ làm kết quả thay đổi theo đúng chiều hoặc độ lớn đó. Các đặc trưng có tương quan, biến ẩn và quy trình lấy mẫu có thể ảnh hưởng hệ số.

### 12.4. Lời giải thích phụ thuộc cách biểu diễn

Thay đổi cách chia bin, chuẩn hóa, tokenization hoặc phân đoạn ảnh có thể làm thay đổi đơn vị giải thích. Điều này đặc biệt quan trọng khi dùng LIME để hỗ trợ rà soát hoặc truyền đạt cho người dùng cuối.

### 12.5. LIME không thay thế kiểm tra mô hình

Một lời giải thích dễ hiểu không chứng minh mô hình công bằng, an toàn hoặc có hiệu năng tốt. Cần đánh giá riêng:

- Hiệu năng trên dữ liệu độc lập.
- Hiệu năng theo nhóm.
- Calibration nếu dùng xác suất.
- Robustness trước dữ liệu nhiễu hoặc thay đổi phân phối.
- Các ràng buộc pháp lý, nghiệp vụ và quyền riêng tư.

## 13. Quy trình thực hành đề xuất

Khi cần giải thích một dự đoán bằng LIME, có thể theo quy trình:

1. Xác định rõ quan sát và đầu ra/lớp cần giải thích.
2. Khóa phiên bản mô hình gốc và hàm dự đoán.
3. Chọn background data đại diện, không dùng test để tinh chỉnh lời giải thích.
4. Xác định cơ chế perturbation phù hợp với loại dữ liệu và ràng buộc miền.
5. Chọn metric khoảng cách, kernel width và số perturbation ban đầu.
6. Tạo lời giải thích với một seed cố định để có thể tái lập.
7. Kiểm tra local fidelity và effective sample size.
8. Lặp nhiều seed để đo stability của top-k, thứ hạng và dấu hệ số.
9. Thử thay đổi riêng số mẫu và kernel width để đánh giá độ nhạy.
10. Kiểm tra perturbation có hợp lý và giữ được cấu trúc dữ liệu hay không.
11. Báo cáo kết quả cùng cấu hình, độ bất định và giới hạn.
12. Nếu lời giải thích không ổn định hoặc fidelity thấp, không trình bày nó như một kết luận chắc chắn; xem lại sampling hoặc dùng phương pháp khác.

## 14. Lỗi thường gặp

| Lỗi | Vì sao không đúng? | Cách làm phù hợp |
| --- | --- | --- |
| Xem LIME là giải thích toàn cục | LIME xấp xỉ hành vi quanh một điểm cụ thể. | Nêu rõ quan sát và vùng lân cận được khảo sát. |
| Chạy một seed rồi coi kết quả là chắc chắn | Perturbation ngẫu nhiên có thể làm đổi hệ số. | Lặp nhiều seed và báo stability. |
| Tăng `num_samples` nhưng không kiểm tra fidelity | Nhiều mẫu không sửa được sampling distribution sai. | Kiểm tra fidelity, ESS và tính hợp lệ của perturbation. |
| Chọn kernel width chỉ vì kết quả trông đẹp | Kernel rộng/hẹp thay đổi vùng được xấp xỉ. | Thử dải kernel và ghi nhận fidelity cùng stability. |
| Lấy mẫu độc lập các đặc trưng tương quan | Tạo điểm phi thực tế, làm surrogate học hành vi ngoài phân phối. | Dùng sampling có điều kiện hoặc ràng buộc miền khi phù hợp. |
| So sánh trọng số qua các cách mã hóa khác nhau | Đơn vị và biểu diễn của hệ số không còn tương thích. | Giữ cố định representation hoặc phân tích riêng độ nhạy biểu diễn. |
| Nhầm stability với fidelity | Lời giải thích ổn định vẫn có thể xấp xỉ mô hình kém. | Đo cả local fidelity và stability. |
| Diễn giải trọng số như quan hệ nhân quả | LIME mô tả dự đoán mô hình trên perturbation, không phải can thiệp thực tế. | Dùng ngôn ngữ “liên quan đến score của mô hình trong surrogate”. |
| Không xác định lớp cần giải thích | Dấu trọng số phụ thuộc output/class. | Ghi rõ class index và ý nghĩa đầu ra. |
| Bỏ qua perturbation bất khả thi | Surrogate có thể học từ điểm ngoài miền thực tế. | Kiểm tra và báo cáo tính hợp lệ của neighborhood. |

## 15. Bài tập tự luyện

### Đề bài

**Bài 1 — Local surrogate.** Giải thích vì sao LIME dùng một mô hình thay thế đơn giản quanh điểm \(x\) thay vì cố diễn giải toàn bộ mô hình gốc.

**Bài 2 — Kernel.** Nếu giảm kernel width, những perturbation nào có trọng số lớn hơn? Nêu một lợi ích và một rủi ro.

**Bài 3 — Random seed.** Vì sao hai lần chạy LIME với cùng mô hình và cùng điểm cần giải thích vẫn có thể cho top features khác nhau?

**Bài 4 — Số mẫu.** Tăng `num_samples` từ 500 lên 10.000 có đảm bảo lời giải thích đúng hơn không? Giải thích.

**Bài 5 — Fidelity và stability.** Một lời giải thích có top-5 giống nhau qua 20 seed nhưng local fidelity rất thấp. Có nên xem nó là đáng tin cậy không?

**Bài 6 — Perturbation.** Cho ví dụ một tổ hợp đặc trưng phi thực tế có thể xuất hiện khi lấy mẫu độc lập các cột tabular.

**Bài 7 — Jaccard.** Hai lần chạy có top-5 là \(A=\{1,2,3,4,5\}\) và \(B=\{1,2,3,6,7\}\). Tính Jaccard similarity.

**Bài 8 — Kernel width.** Vì sao kernel quá hẹp có thể làm effective sample size thấp dù `num_samples` lớn?

**Bài 9 — Text/Image.** Nêu một nguồn độ nhạy đặc thù của LIME trên văn bản và một nguồn độ nhạy đặc thù trên ảnh.

**Bài 10 — Causal claim.** Một đặc trưng có trọng số LIME dương lớn. Vì sao không thể kết luận tăng đặc trưng đó ngoài thực tế sẽ làm xác suất tăng tương ứng?

**Bài 11 — Thí nghiệm độ nhạy.** Thiết kế một thí nghiệm để tách ảnh hưởng của random seed, số perturbation và kernel width.

**Bài 12 — Báo cáo.** Liệt kê các thông tin cần ghi để người khác tái lập lời giải thích LIME.

### Gợi ý đối chiếu

1. Mô hình gốc có thể quá phức tạp để diễn giải toàn cục; surrogate đơn giản cung cấp xấp xỉ cục bộ dễ hiểu quanh quan sát cần giải thích.
2. Perturbation gần \(x\) nhận trọng số tương đối lớn hơn. Lợi ích là tập trung vào hành vi gần điểm; rủi ro là effective sample size thấp và độ nhạy với mẫu.
3. Các perturbation được sinh ngẫu nhiên; với số mẫu hữu hạn, tập lân cận và local surrogate thay đổi.
4. Không. Nhiều mẫu có thể giảm biến động Monte Carlo nhưng không sửa được phân phối perturbation sai, điểm phi thực tế hoặc kernel không phù hợp.
5. Không thể kết luận đáng tin cậy chỉ từ stability. Fidelity thấp cho thấy surrogate không mô tả tốt mô hình gốc trong vùng đã khảo sát.
6. Ví dụ tuổi 18 kết hợp 35 năm kinh nghiệm; hoặc tổng các khoản chi không bằng tổng ngân sách.
7. Giao có 3 phần tử, hợp có 7 phần tử nên \(J=3/7\approx0.429\).
8. Kernel hẹp làm trọng số của các điểm xa gần bằng 0; chỉ một số ít điểm gần còn đóng góp đáng kể.
9. Text: tokenization hoặc xóa từ làm câu mất ngữ pháp. Image: thuật toán phân đoạn superpixel hoặc cách thay vùng bị ẩn.
10. Hệ số là quan hệ trong surrogate trên perturbation được tạo; đặc trưng có thể tương quan, có biến ẩn và không được can thiệp theo thiết kế nhân quả.
11. Đầu tiên giữ mọi tham số cố định và lặp nhiều seed; sau đó giữ dải seed và thay `num_samples`; cuối cùng giữ số mẫu/seed và thay kernel width. Đo fidelity, Jaccard, rank correlation và sign consistency ở từng cấu hình.
12. Ghi model/version, điểm cần giải thích, class/output, background data, perturbation, seed, `num_samples`, distance, kernel width, representation, surrogate, fidelity, stability và phiên bản thư viện.

## Ghi nhớ

- LIME xấp xỉ hành vi mô hình gốc quanh một quan sát bằng một surrogate đơn giản có trọng số.
- Neighborhood được quyết định bởi cơ chế perturbation, khoảng cách và kernel; nó không phải một khái niệm cố định.
- Random seed, số mẫu, kernel width, discretization và phân phối lấy mẫu đều có thể làm đổi lời giải thích.
- Local fidelity đo surrogate bám mô hình gốc; stability đo mức lời giải thích lặp lại qua các biến động. Cần xem cả hai.
- Jaccard, Spearman và sign consistency là các cách đo những khía cạnh khác nhau của stability.
- Effective sample size giúp phát hiện trường hợp nhiều perturbation nhưng chỉ ít điểm có trọng số đáng kể.
- Perturbation phi thực tế hoặc phá vỡ tương quan có thể làm lời giải thích mất ý nghĩa trong miền ứng dụng.
- Trọng số LIME không phải tác động nhân quả; báo cáo phải nêu cấu hình, giới hạn và độ nhạy.
