# Kiểm tra độ ổn định, độ trung thực và sự phụ thuộc giữa đặc trưng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tính ổn định (stability), độ trung thực (fidelity) và tính hợp lý của một lời giải thích mô hình.
2. Giải thích vì sao cùng một mô hình có thể tạo ra lời giải thích khác nhau khi thay mẫu nền, seed hoặc tập dữ liệu.
3. Đo độ ổn định của feature importance bằng tương quan thứ hạng, top-k overlap và độ biến thiên.
4. Đánh giá local fidelity của một surrogate hoặc lời giải thích cục bộ.
5. Nhận biết cách các feature tương quan làm phân tán hoặc chuyển dịch attribution.
6. Phân biệt marginal permutation importance với grouped và conditional permutation.
7. Sử dụng PDP, ICE và ALE đúng với cấu trúc phụ thuộc của dữ liệu.
8. Thiết kế thử nghiệm giải thích trên dữ liệu giữ riêng và tránh rò rỉ.
9. Diễn giải giới hạn của SHAP, LIME, permutation importance và surrogate model.
10. Xây dựng protocol kiểm tra lời giải thích có thể tái lập và phù hợp với quyết định thực tế.

Bài thuộc chương **Giải thích mô hình** của module **AI_MACHINE_LEARNING**. Một biểu đồ feature importance đẹp chưa đủ để chứng minh mô hình đã được giải thích đáng tin cậy. Nếu thay một vài mẫu dữ liệu mà thứ hạng feature đảo lộn, lời giải thích có thể không ổn định. Nếu surrogate không tái hiện được dự đoán của mô hình gốc, nó không phải bản tóm tắt trung thực. Nếu các feature tương quan mạnh, attribution của chúng có thể thay đổi tùy phương pháp phân bổ đóng góp. Bài này hướng dẫn kiểm tra ba khía cạnh đó trước khi dùng lời giải thích để ra quyết định.

## 1. Ba câu hỏi khác nhau khi đánh giá lời giải thích

Một lời giải thích cần được xem xét qua ít nhất ba câu hỏi:

- **Stability:** kết quả giải thích có thay đổi quá nhiều khi thay dữ liệu, seed, background set hoặc một perturbation nhỏ không?
- **Fidelity:** lời giải thích có phản ánh đúng hành vi của mô hình đang được giải thích không?
- **Plausibility:** lời giải thích có phù hợp với hiểu biết miền và cơ chế hợp lý không?

Ba thuộc tính này không thay thế cho nhau.

Một lời giải thích có thể ổn định nhưng sai: một phương pháp đơn giản luôn nêu cùng feature dù mô hình thực tế dựa vào feature khác. Một surrogate có fidelity cao có thể khó diễn giải nếu nó phức tạp như mô hình gốc. Một lời giải thích nghe hợp lý với chuyên gia vẫn có thể không faithful với dự đoán thực tế.

Vì vậy, cần xác định mục tiêu sử dụng trước khi chọn phương pháp đánh giá.

## 2. Phân biệt giải thích global và local

### Global explanation

Global explanation mô tả hành vi trung bình hoặc cấu trúc chung của mô hình trên một tập dữ liệu:

- Feature importance toàn cục.
- Partial dependence.
- Phân bố SHAP values trên nhiều mẫu.
- Quy tắc hoặc surrogate mô tả hành vi chung.

### Local explanation

Local explanation giải thích một dự đoán cụ thể:

- Vì sao một hồ sơ có score cao?
- Feature nào đẩy dự đoán của một giao dịch lên hoặc xuống?
- Vì sao một ảnh bị phân loại thành lớp A?

Global explanation ổn định không bảo đảm mọi local explanation ổn định. Ngược lại, một số lời giải thích local có thể faithful trong vùng lân cận nhưng không đại diện cho hành vi toàn cục.

Nên kiểm tra đúng cấp độ mà sản phẩm sử dụng lời giải thích.

## 3. Stability của lời giải thích

Stability đo mức độ nhất quán của explanation khi thay đổi những yếu tố không nên làm thay đổi kết luận quá mạnh.

Các nguồn biến động:

- Lấy một bootstrap sample khác.
- Thay train/validation split.
- Thay random seed của mô hình.
- Thay background/reference dataset của SHAP.
- Thay perturbation samples của LIME.
- Thay một vài quan sát trong tập đánh giá.
- Thay một feature tương quan bằng feature đại diện khác.

Không có một mức stability chung đúng cho mọi bài toán. Mức biến động có thể chấp nhận phụ thuộc quyết định được hỗ trợ và hậu quả nếu giải thích thay đổi.

## 4. Kiểm tra stability bằng nhiều lần lấy mẫu

Một quy trình thực tế:

1. Xác định một tập đánh giá tham chiếu.
2. Tạo nhiều bootstrap samples hoặc repeated splits theo protocol đã định.
3. Tính explanation trên mỗi lần lặp.
4. So sánh thứ hạng feature, dấu attribution và độ lớn.
5. Báo trung bình, độ lệch chuẩn và khoảng biến thiên.

Với global feature importance, có thể so sánh:

- Spearman rank correlation.
- Kendall rank correlation.
- Top-k overlap.
- Độ lệch chuẩn của importance đã chuẩn hóa.

Với local explanations, có thể so sánh:

- Sự trùng lặp của top features.
- Tương quan giữa attribution vectors.
- Tính nhất quán của dấu.
- Mức thay đổi contribution khi dùng background khác.

## 5. Rank stability

Giả sử hai lần chạy tạo ra thứ hạng feature:

\[
r^{(1)}=(1,2,3,4,5),\qquad
r^{(2)}=(1,3,2,5,4).
\]

Spearman rank correlation đo tương quan giữa hai vector thứ hạng. Giá trị gần 1 thể hiện thứ hạng gần nhau; gần 0 thể hiện ít quan hệ thứ hạng tuyến tính đơn điệu; giá trị âm thể hiện xu hướng đảo chiều.

Khi số feature lớn, cần báo cách xử lý ties và việc chỉ so top-k hay toàn bộ danh sách.

### Top-k overlap

Với hai tập top-k:

\[
Overlap@k=
\frac{|Top_k^{(1)}\cap Top_k^{(2)}|}{k}.
\]

Overlap dễ hiểu nhưng không xét thứ tự bên trong top-k và không xét mức độ chênh lệch importance.

Có thể dùng Jaccard similarity:

\[
J(A,B)=\frac{|A\cap B|}{|A\cup B|}.
\]

## 6. Stability của local attribution

Với một mẫu x, phương pháp giải thích trả về vector đóng góp:

\[
\phi(x)=(\phi_1,\phi_2,\ldots,\phi_p).
\]

Có thể kiểm tra:

- Tương quan giữa hai attribution vectors.
- Top-k feature overlap.
- Dấu đóng góp có giữ nguyên không.
- Tổng độ lớn thay đổi.

Một local explanation có thể nhạy với background data, đặc biệt khi feature phụ thuộc. Nếu thay một nhóm background đại diện khác mà kết luận thay đổi đáng kể, cần ghi rõ điều kiện mà explanation phụ thuộc.

Không nên yêu cầu attribution bất biến trước mọi thay đổi. Nếu thay đổi đầu vào thực sự làm thay đổi quyết định, explanation cũng có thể thay đổi hợp lý.

## 7. Fidelity là gì?

Fidelity mô tả mức độ lời giải thích phản ánh hành vi của mô hình gốc.

Ví dụ:

- Một cây surrogate được fit để bắt chước dự đoán của random forest.
- LIME fit một mô hình đơn giản trong vùng lân cận của một mẫu.
- Một bộ quy tắc được trích xuất để mô tả classifier.

Surrogate có fidelity cao nếu dự đoán của nó gần với mô hình gốc trên miền đánh giá đã xác định.

Fidelity phụ thuộc miền đánh giá. Một surrogate có thể khớp tốt trên vùng local quanh một mẫu nhưng kém trên toàn bộ dữ liệu.

## 8. Global fidelity và local fidelity

### Global fidelity

Đánh giá mức surrogate mô phỏng mô hình gốc trên một tập đại diện cho miền hoạt động:

\[
Fidelity_{global}
=
Metric(g(X),f(X)).
\]

Trong đó f là mô hình gốc và g là surrogate.

Với phân loại, có thể dùng agreement rate, balanced accuracy hoặc log loss giữa output của hai mô hình. Với hồi quy, có thể dùng MAE, RMSE hoặc \(R^2\) giữa dự đoán của surrogate và mô hình gốc.

### Local fidelity

Đánh giá surrogate quanh một điểm x, thường với trọng số cao hơn cho các điểm gần x:

\[
L_f(g,x)=
\sum_{i=1}^{n}\pi_x(z_i)
\ell(f(z_i),g(z_i)).
\]

Trong đó:

- z_i là các điểm lân cận được tạo hoặc lấy mẫu.
- \(\pi_x(z_i)\) là trọng số gần điểm x.
- \(\ell\) là loss giữa output của mô hình gốc và surrogate.

Local fidelity tốt không có nghĩa surrogate giải thích được mọi vùng khác của không gian dữ liệu.

## 9. Fidelity không đồng nghĩa với tính dễ hiểu

Một surrogate rất phức tạp có thể mô phỏng mô hình gốc gần như hoàn hảo, nhưng không còn dễ hiểu hơn mô hình gốc.

Ngược lại, một cây rất nông có thể dễ đọc nhưng fidelity thấp.

Đây là trade-off:

- Đơn giản hơn thường dễ truyền đạt hơn.
- Phức tạp hơn có thể mô phỏng sát hơn.
- Cần công khai cả độ phức tạp và fidelity.

Không nên chỉ báo surrogate accuracy mà không nêu kích thước cây, số luật, số feature hoặc miền mà nó được đánh giá.

## 10. Faithfulness và sanity checks

Một số kiểm tra giúp xác định explanation có phản ánh mô hình hay chỉ phản ánh dữ liệu/thiết kế phương pháp:

- Randomize model parameters: explanation có thay đổi khi mô hình bị phá vỡ không?
- Randomize labels rồi huấn luyện lại: explanation có còn giống trước không?
- Permute feature: attribution của feature đó có phản ứng hợp lý không?
- Thay background set: kết quả có nhạy quá mức không?
- Kiểm tra mô hình đơn giản đã biết: phương pháp có khôi phục được quan hệ được cài đặt không?

Nếu explanation gần như không đổi sau khi randomize model, cần nghi ngờ phương pháp đang phản ánh prior hoặc cấu trúc dữ liệu thay vì hành vi đã học của mô hình.

Sanity check không chứng minh explanation hoàn toàn đúng; nó giúp phát hiện một số failure mode quan trọng.

## 11. Feature tương quan gây khó khăn gì?

Khi hai feature tương quan mạnh, chúng có thể mang thông tin trùng lặp.

Ví dụ:

- Diện tích nhà và số phòng.
- Nhiệt độ đo ở hai cảm biến gần nhau.
- Thu nhập tháng và thu nhập năm.
- Các biến one-hot cùng biểu diễn một thuộc tính.

Nếu mô hình có thể dùng một feature để thay thế feature kia, việc phân bổ importance riêng lẻ có thể không ổn định.

Một lần permutation feature A có thể làm mô hình giảm điểm ít vì feature B vẫn cung cấp thông tin tương tự. Điều đó không chứng minh A không quan trọng trong nhóm feature liên quan.

## 12. Correlation không đồng nghĩa với causal relationship

Feature importance mô tả mức độ một feature liên quan đến hành vi dự đoán theo một phương pháp cụ thể. Nó không tự chứng minh feature gây ra outcome.

Ví dụ, mã vùng có thể quan trọng với mô hình dự đoán thu nhập vì tương quan với nhiều yếu tố khác. Điều đó không chứng minh thay đổi mã vùng sẽ làm thu nhập thay đổi.

Không diễn giải SHAP value, permutation importance hoặc coefficient như tác động nhân quả nếu chưa có thiết kế nhân quả phù hợp.

## 13. Marginal permutation importance

Permutation importance đo mức giảm hiệu suất khi xáo trộn giá trị của một feature:

\[
I_j=
Score(f,X,y)-
Score(f,\pi_j(X),y).
\]

Trong đó \(\pi_j(X)\) là dữ liệu sau khi hoán vị cột j.

Ưu điểm:

- Có thể dùng với nhiều loại mô hình.
- Đo đóng góp theo metric đánh giá cụ thể.
- Dễ triển khai và so sánh.

Hạn chế:

- Hoán vị độc lập một feature có thể phá vỡ quan hệ với các feature khác.
- Khi feature tương quan, importance riêng lẻ có thể thấp hoặc phân tán.
- Score phụ thuộc tập đánh giá và metric.
- Không phải causal effect.

## 14. Grouped permutation importance

Nếu nhiều feature tạo thành một nhóm có ý nghĩa hoặc tương quan mạnh, có thể hoán vị cả nhóm cùng một permutation index.

Ví dụ nhóm gồm diện tích nhà, số phòng và số phòng ngủ. Khi hoán vị cả ba cột bằng cùng thứ tự hàng, quan hệ nội bộ trong nhóm được giữ nguyên trong từng bản ghi được chuyển, nhưng liên hệ giữa nhóm đó với nhãn và các feature còn lại bị phá vỡ.

Điều này đo đóng góp của nhóm feature như một khối. Nó không cho biết đóng góp riêng của từng feature bên trong nhóm.

Grouped permutation thường hữu ích khi câu hỏi nghiệp vụ liên quan đến một khái niệm được biểu diễn bởi nhiều cột.

## 15. Conditional permutation importance

Conditional permutation cố gắng hoán vị một feature trong khi giữ cấu trúc phụ thuộc với các feature liên quan.

Mục tiêu là đánh giá thông tin bổ sung của feature khi đã biết các feature khác.

Khó khăn:

- Cần mô hình hóa phân phối có điều kiện.
- Kết quả phụ thuộc cách ước lượng conditional distribution.
- Trong dữ liệu chiều cao, conditional sampling có thể khó và sai lệch.
- Conditional importance trả lời câu hỏi khác marginal importance.

Không có một con số importance duy nhất đúng cho mọi cách đặt câu hỏi. Cần nêu rõ đang đo đóng góp marginal, conditional hay theo nhóm.

## 16. SHAP khi feature phụ thuộc

SHAP phân bổ output của mô hình cho các feature dựa trên Shapley values. Cách tính kỳ vọng khi feature bị ẩn phụ thuộc vào cách định nghĩa coalition và phân phối tham chiếu.

Với feature độc lập, một số giả định đơn giản hóa có thể hợp lý. Với feature tương quan, cách mô hình hóa feature bị ẩn ảnh hưởng đến attribution:

- Interventional approach có thể phá vỡ phụ thuộc giữa feature.
- Conditional approach giữ quan hệ có điều kiện theo mô hình phân phối.
- Các lựa chọn background data cũng làm thay đổi baseline và contribution.

Do đó, khi feature tương quan, cần nêu rõ explainer, masker/background và giả định phụ thuộc. Không nên so sánh SHAP values từ hai cấu hình khác nhau như thể chúng cùng một đại lượng.

## 17. PDP, ICE và ALE với feature tương quan

### Partial Dependence Plot (PDP)

PDP mô tả dự đoán trung bình khi đặt feature quan tâm ở các giá trị khác nhau:

\[
PD_j(z)=E_{X_{-j}}[f(z,X_{-j})].
\]

PDP có thể tạo các tổ hợp feature không xuất hiện trong dữ liệu khi feature j tương quan với các feature khác. Khi đó, đường PDP có thể dựa vào vùng ngoại suy hoặc tổ hợp phi thực tế.

### Individual Conditional Expectation (ICE)

ICE vẽ đường dự đoán của từng quan sát khi thay đổi một feature. Nó cho thấy dị biệt giữa các mẫu mà PDP trung bình có thể che giấu.

ICE vẫn có thể đi qua các tổ hợp feature không hợp lệ nếu feature phụ thuộc.

### Accumulated Local Effects (ALE)

ALE tính hiệu ứng cục bộ trong các vùng dữ liệu thực sự có quan sát, rồi tích lũy các thay đổi dự đoán. Nó thường giảm vấn đề ngoại suy của PDP khi feature tương quan.

ALE cũng có giới hạn: kết quả phụ thuộc binning, cỡ mẫu và cách chọn miền; không biến thành quan hệ nhân quả.

## 18. Chọn phương pháp theo câu hỏi

| Câu hỏi | Phương pháp có thể dùng | Giới hạn cần nêu |
|---|---|---|
| Feature nào quan trọng với score trên tập đánh giá? | Permutation importance | Nhạy với feature tương quan |
| Nhóm feature có đóng góp thế nào? | Grouped permutation | Không tách đóng góp nội bộ |
| Feature có thông tin bổ sung khi biết feature khác không? | Conditional permutation | Cần mô hình hóa phân phối có điều kiện |
| Một dự đoán cụ thể được phân rã ra sao? | SHAP hoặc LIME | Phụ thuộc giả định và vùng giải thích |
| Dự đoán thay đổi thế nào theo một feature? | PDP, ICE hoặc ALE | Cần kiểm tra feature dependence |
| Một mô hình đơn giản có mô phỏng mô hình gốc không? | Surrogate | Fidelity phụ thuộc miền đánh giá |

Không chọn phương pháp chỉ vì biểu đồ dễ nhìn. Bắt đầu từ câu hỏi, dữ liệu và giả định cần thiết.

## 19. Thiết kế stability experiment

Một protocol có thể gồm:

1. Khóa model version và evaluation population.
2. Chọn nhiều bootstrap samples hoặc repeated subsets.
3. Tính explanation với cùng method và cùng cấu hình.
4. Nếu kiểm tra background sensitivity, thay background theo các mẫu đại diện đã định trước.
5. Tính rank correlation, top-k overlap và độ lệch attribution.
6. Phân tích theo nhóm dữ liệu quan trọng.
7. Ghi seed, background, sample IDs và version của thư viện.

Không trộn nhiều thay đổi trong một lần thử. Nếu vừa đổi model, background và explainer, không thể biết nguồn nào tạo ra thay đổi explanation.

## 20. Thiết kế fidelity experiment

Đối với surrogate:

1. Chọn miền đánh giá phù hợp: global hoặc local.
2. Tạo tập mẫu đại diện cho miền đó.
3. Lấy output từ mô hình gốc làm target của surrogate.
4. Fit surrogate theo quy trình đã định.
5. Đo agreement/loss trên mẫu chưa dùng để fit surrogate.
6. Báo độ phức tạp và fidelity.

Đối với feature attribution:

- Kiểm tra tính cộng nếu phương pháp tuyên bố additive explanation.
- Thực hiện model/label randomization sanity checks.
- Đánh giá phản ứng khi perturb feature theo cách có ý nghĩa.
- So sánh kết luận với các phương pháp độc lập.

Không đánh giá fidelity trên chính dữ liệu dùng để fit surrogate rồi diễn giải như khả năng tổng quát của explanation.

## 21. Tránh leakage khi giải thích

Explanation có thể vô tình sử dụng thông tin từ test hoặc outcome tương lai:

- Chọn background set bằng cách nhìn kết quả test.
- Chọn feature group sau khi quan sát test errors.
- Fit surrogate trên cả train và test outputs rồi báo fidelity trên chính tập đó.
- Tính preprocessing hoặc feature selection từ toàn bộ dữ liệu trước split.

Nên:

- Fit model và preprocessing trên training data.
- Chọn cấu hình explanation bằng development/validation.
- Đánh giá fidelity/stability trên evaluation data giữ riêng theo protocol.
- Không dùng final test để lặp lại việc lựa chọn phương pháp giải thích.

Nếu mục tiêu là giải thích một dự đoán production cụ thể, có thể tính local explanation cho mẫu đó; nhưng không dùng kết quả này để âm thầm điều chỉnh mô hình rồi vẫn xem đánh giá trước đó là độc lập.

## 22. Ví dụ Python: stability của permutation importance

Ví dụ dùng nhiều bootstrap subsets của cùng evaluation set, tính permutation importance và so sánh thứ hạng. Model phải được fit trước trên training data; evaluation set không dùng để fit model.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.inspection import permutation_importance

def repeated_importance_stability(
    model,
    X_eval,
    y_eval,
    n_runs=20,
    sample_fraction=0.8,
    n_repeats=10,
    random_state=42,
):
    rng = np.random.default_rng(random_state)
    n = len(X_eval)
    sample_size = max(2, int(n * sample_fraction))
    rows = []

    for run in range(n_runs):
        indices = rng.choice(
            n,
            size=sample_size,
            replace=True,
        )
        X_part = X_eval.iloc[indices]
        y_part = np.asarray(y_eval)[indices]

        result = permutation_importance(
            model,
            X_part,
            y_part,
            scoring="roc_auc",
            n_repeats=n_repeats,
            random_state=random_state + run,
        )
        rows.append(result.importances_mean)

    importance = pd.DataFrame(
        rows,
        columns=X_eval.columns,
    )
    ranks = importance.rank(
        axis=1,
        ascending=False,
        method="average",
    )

    correlations = []
    for left in range(n_runs):
        for right in range(left + 1, n_runs):
            corr = spearmanr(
                ranks.iloc[left],
                ranks.iloc[right],
            ).statistic
            correlations.append(corr)

    return {
        "importance_by_run": importance,
        "rank_correlation_mean": float(np.nanmean(correlations)),
        "rank_correlation_std": float(np.nanstd(correlations)),
        "importance_std": importance.std().sort_values(ascending=False),
    }
~~~

Đây là stability theo việc lấy mẫu lại evaluation examples và randomization của permutation. Nó không đo stability khi huấn luyện lại model với seed khác. Nếu cần kiểm tra cả model training variability, phải fit nhiều model theo một protocol riêng và giải thích từng model.

## 23. Ví dụ Python: grouped permutation cho feature tương quan

Ví dụ hoán vị đồng bộ một nhóm cột. Cùng một permutation index được áp dụng cho tất cả cột trong nhóm để giữ quan hệ nội bộ giữa chúng.

~~~python
import numpy as np
from sklearn.metrics import roc_auc_score

def grouped_permutation_drop(
    model,
    X_eval,
    y_eval,
    feature_group,
    n_repeats=30,
    random_state=0,
):
    rng = np.random.default_rng(random_state)
    baseline = roc_auc_score(
        y_eval,
        model.predict_proba(X_eval)[:, 1],
    )

    drops = []
    for _ in range(n_repeats):
        permutation = rng.permutation(len(X_eval))
        X_permuted = X_eval.copy()
        X_permuted.loc[:, feature_group] = (
            X_eval.iloc[permutation][feature_group].to_numpy()
        )

        score = roc_auc_score(
            y_eval,
            model.predict_proba(X_permuted)[:, 1],
        )
        drops.append(baseline - score)

    return {
        "baseline_auc": float(baseline),
        "mean_group_importance": float(np.mean(drops)),
        "std_group_importance": float(np.std(drops)),
    }
~~~

Grouped permutation đo đóng góp của cả nhóm theo AUC. Nó không phân bổ được importance riêng cho từng feature trong nhóm. Nếu nhóm chứa nhiều cột không liên quan, hãy định nghĩa lại nhóm theo kiến thức miền hoặc kiểm tra nhiều nhóm hợp lý.

## 24. Ví dụ Python: local surrogate và fidelity

Ví dụ tạo perturbations quanh một mẫu, lấy output xác suất của mô hình gốc và fit một linear surrogate có trọng số theo khoảng cách. Fidelity được đo trên các perturbations riêng không dùng để fit surrogate.

~~~python
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.metrics.pairwise import euclidean_distances

def local_surrogate_fidelity(
    model,
    x,
    X_reference,
    n_samples=3000,
    noise_scale=0.15,
    random_state=0,
):
    rng = np.random.default_rng(random_state)
    x = np.asarray(x, dtype=float)
    reference = np.asarray(X_reference, dtype=float)

    if reference.ndim != 2 or x.shape[0] != reference.shape[1]:
        raise ValueError("Feature dimensions do not match.")

    scale = np.std(reference, axis=0)
    scale = np.where(scale > 0, scale, 1.0)
    perturbations = (
        x
        + rng.normal(
            0.0,
            noise_scale * scale,
            size=(n_samples, len(x)),
        )
    )

    rng.shuffle(perturbations)
    split = int(0.7 * n_samples)
    Z_fit, Z_eval = perturbations[:split], perturbations[split:]

    y_fit = model.predict_proba(Z_fit)[:, 1]
    y_eval = model.predict_proba(Z_eval)[:, 1]

    distances = euclidean_distances(
        Z_fit / scale,
        x.reshape(1, -1) / scale,
    ).ravel()
    weights = np.exp(-(distances ** 2) / 2.0)

    surrogate = Ridge(alpha=1.0)
    surrogate.fit(Z_fit, y_fit, sample_weight=weights)
    surrogate_prediction = surrogate.predict(Z_eval)

    return {
        "local_r2": float(r2_score(y_eval, surrogate_prediction)),
        "local_rmse": float(
            mean_squared_error(
                y_eval,
                surrogate_prediction,
            ) ** 0.5
        ),
        "surrogate_coefficients": surrogate.coef_,
    }
~~~

Ví dụ giả định feature số liên tục và perturbation Gaussian là hợp lệ. Với feature categorical, constrained features hoặc dữ liệu có tương quan mạnh, cần tạo perturbations theo cấu trúc dữ liệu; nếu không, surrogate có thể được đánh giá trên các điểm phi thực tế. Local R² chỉ mô tả fidelity trong vùng và protocol đã tạo.

## 25. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Coi stability là fidelity | Explanation ổn định vẫn có thể sai | Đo hai thuộc tính riêng |
| Chỉ báo một lần feature importance | Không biết độ nhạy với mẫu và seed | Lặp theo bootstrap/repeated split |
| Dùng surrogate train score làm fidelity | Đánh giá trên dữ liệu đã fit surrogate | Dùng perturbations/holdout riêng |
| Coi fidelity cao là dễ hiểu | Surrogate có thể quá phức tạp | Báo độ phức tạp cùng fidelity |
| Hoán vị từng feature tương quan riêng lẻ | Tạo tổ hợp feature không thực tế và chia sẻ importance | Dùng grouped hoặc conditional permutation |
| Diễn giải importance là causal effect | Attribution không chứng minh nhân quả | Nêu đúng câu hỏi và giả định |
| Dùng PDP khi feature phụ thuộc mạnh | Có thể ngoại suy ra vùng dữ liệu không có | Cân nhắc ALE hoặc kiểm tra support |
| Bỏ qua background data của SHAP | Baseline và attribution có thể đổi | Ghi rõ background và kiểm tra sensitivity |
| Chỉ kiểm tra global explanation | Local behavior có thể bất ổn | Đánh giá ở đúng cấp độ sử dụng |
| Chỉ kiểm tra top-k | Bỏ qua độ lớn và thứ hạng bên trong | Kết hợp rank correlation và magnitude |
| Không chạy sanity checks | Explanation có thể không phản ánh mô hình | Randomization và perturbation checks |
| Chọn method trên final test | Test bị dùng để tối ưu quy trình giải thích | Chọn trên development, đánh giá riêng |
| Perturb feature phi thực tế | Kết luận không liên quan miền vận hành | Tạo perturbation theo semantics |
| Bỏ qua feature dependence trong local surrogate | Surrogate fit trên tổ hợp không hợp lệ | Dùng conditional/structured sampling |

## 26. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Stability và fidelity

Một phương pháp explanation luôn xếp feature A đầu tiên qua 20 lần bootstrap. Tuy nhiên, surrogate chỉ đạt agreement 62% với mô hình gốc trên evaluation set.

1. Có thể kết luận explanation đáng tin cậy không?
2. Thuộc tính nào tốt và thuộc tính nào còn yếu?

### Bài 2 — Feature tương quan

Hai feature diện tích nhà và số phòng có tương quan mạnh. Permutation importance riêng lẻ của cả hai đều thấp.

1. Vì sao kết quả này có thể xảy ra?
2. Đề xuất hai phép kiểm tra tiếp theo.

### Bài 3 — Local surrogate

Một LIME explanation có local R² cao quanh một hồ sơ nhưng thấp trên toàn bộ tập test.

Đây có phải lỗi không? Cần trình bày giới hạn thế nào?

### Bài 4 — PDP và ALE

Một feature có tương quan mạnh với nhiều feature khác. Vì sao PDP có thể tạo ra kết luận sai lệch? ALE giúp gì và còn hạn chế nào?

### Bài 5 — Background sensitivity

SHAP values của một mẫu thay đổi khi thay background set từ dữ liệu khách hàng cũ sang dữ liệu gần đây.

Những nguyên nhân nào có thể giải thích thay đổi? Cần ghi lại thông tin gì?

### Bài 6 — Sanity check

Sau khi randomize model weights, feature importance gần như không đổi.

Điều này gợi ý điều gì? Nêu ít nhất một bước kiểm tra tiếp theo.

### Bài 7 — Grouped permutation

Một nhóm gồm ba feature tương quan được hoán vị bằng cùng một permutation index.

Kết quả giảm AUC mạnh. Có thể kết luận feature nào trong nhóm quan trọng nhất không? Vì sao?

### Gợi ý tự đối chiếu

1. Chưa thể kết luận explanation đáng tin cậy toàn diện. Stability của thứ hạng tốt, nhưng fidelity của surrogate yếu; cần cải thiện hoặc giới hạn miền giải thích và đánh giá lại trên holdout.
2. Mỗi feature có thể thay thế thông tin của feature kia nên hoán vị riêng một cột chỉ làm giảm score ít. Thử grouped permutation và conditional permutation hoặc phân tích theo nhóm feature.
3. Không nhất thiết. Local R² chỉ đánh giá vùng lân cận của hồ sơ. Cần ghi rõ đây là local explanation, vùng áp dụng và không dùng nó như global summary.
4. PDP có thể kết hợp giá trị feature với các feature khác theo tổ hợp không xuất hiện trong dữ liệu. ALE tính hiệu ứng cục bộ trong vùng có dữ liệu, nhưng vẫn phụ thuộc binning, support và không cho quan hệ nhân quả.
5. Background khác làm thay đổi baseline và phân phối tham chiếu; dữ liệu gần đây cũng có thể phản ánh distribution shift. Ghi version, thời gian, cách lấy mẫu, kích thước và đặc trưng background.
6. Explanation có thể không phụ thuộc đủ vào hành vi đã học của model. Chạy random-label sanity check, kiểm tra implementation và so với một model đơn giản đã biết.
7. Không. Kết quả chỉ cho thấy cả nhóm có đóng góp theo phép thử này. Cần thêm phân tích riêng hoặc conditional methods, đồng thời thừa nhận sự phụ thuộc giữa feature.

## 27. Checklist kiểm tra explanation

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Purpose | Explanation phục vụ quyết định global hay local nào? |
| Method | Phương pháp trả lời đúng câu hỏi cần hỏi không? |
| Stability | Đã lặp qua bootstrap, seed hoặc background khác chưa? |
| Ranking | Có rank correlation và top-k overlap không? |
| Magnitude | Độ lớn và dấu attribution có ổn định không? |
| Fidelity | Surrogate/explanation có bám sát output model trong miền xác định không? |
| Complexity | Độ phức tạp của surrogate có được báo cùng fidelity không? |
| Sanity | Đã kiểm tra model/label randomization chưa? |
| Dependence | Có feature tương quan hoặc nhóm feature thay thế nhau không? |
| Permutation | Câu hỏi là marginal, grouped hay conditional importance? |
| SHAP | Background, masker và giả định phụ thuộc có được ghi không? |
| PDP/ALE | Có vùng extrapolation hoặc thiếu support không? |
| Perturbation | Các điểm perturb có hợp lệ theo miền dữ liệu không? |
| Evaluation | Có tập đánh giá riêng cho stability/fidelity không? |
| Leakage | Final test có bị dùng để chọn method hoặc background không? |
| Reporting | Có nêu giới hạn và tránh diễn giải attribution như causal effect không? |

**Ghi nhớ:** Stability cho biết lời giải thích có nhất quán không; fidelity cho biết nó có bám sát mô hình gốc không; feature dependence cho biết attribution có thể bị phân tán hoặc thay đổi khi các biến tương quan. Hãy lặp explanation qua nhiều mẫu, đo rank và magnitude stability, kiểm tra surrogate trên dữ liệu chưa dùng để fit, và dùng grouped/conditional methods khi feature phụ thuộc. Nêu rõ background, miền áp dụng và giới hạn; không biến feature importance thành kết luận nhân quả.
