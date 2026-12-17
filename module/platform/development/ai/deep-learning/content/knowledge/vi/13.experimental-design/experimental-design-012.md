# Ước lượng độ biến thiên và mức độ chắc chắn của kết luận

> **Chương:** Thiết kế thực nghiệm  
> **Module:** `AI_DEEP_LEARNING` — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **độ biến thiên của metric**, **độ bất định do lấy mẫu**, **biến thiên do seed huấn luyện** và **độ bất định của dự đoán từng mẫu**.
2. Giải thích sự khác nhau giữa độ lệch chuẩn (SD), sai số chuẩn (SE) và khoảng tin cậy (CI).
3. Chọn cách ước lượng độ bất định phù hợp với accuracy, F1, AUROC, NDCG, MAE và các metric khác.
4. Thực hiện bootstrap thường, paired bootstrap và bootstrap theo nhóm; nhận biết khi nào cần block bootstrap cho chuỗi thời gian.
5. So sánh hai mô hình trên cùng test units, diễn giải chênh lệch cùng khoảng tin cậy và tránh kết luận quá mức.
6. Hiểu giới hạn của p-value, nhiều phép thử, chọn mô hình và ước lượng cỡ mẫu.
7. Viết báo cáo thực nghiệm có point estimate, độ bất định, số đơn vị độc lập, phân tích subgroup và giới hạn rõ ràng.

## 1. Vì sao một con số metric chưa đủ?

Sau khi huấn luyện một mô hình phân loại, ta có thể báo cáo accuracy 92,4%. Nhưng nếu tập test chỉ có 50 mẫu, một vài dự đoán thay đổi đã làm tỷ lệ này dao động rõ rệt. Nếu test có 50.000 mẫu độc lập, cùng accuracy 92,4% thường được ước lượng chính xác hơn nhiều.

Ngoài quy mô test, kết quả học sâu còn thay đổi theo:

- **Seed và khởi tạo:** trọng số ban đầu, thứ tự batch, dropout, augmentation và một số phép toán trên GPU.
- **Lấy mẫu dữ liệu:** test chỉ là một mẫu hữu hạn từ quần thể/phân phối mục tiêu.
- **Cấu trúc nhóm:** nhiều ảnh cùng bệnh nhân, nhiều đoạn âm thanh cùng recording, nhiều cửa sổ từ cùng cảm biến hoặc nhiều tài liệu cùng query.
- **Nhãn và phép đo:** người gán nhãn có thể bất đồng; metric có thể phụ thuộc cách chuẩn hóa, threshold hoặc quy ước xử lý trường hợp đặc biệt.
- **Thay đổi phân phối:** dữ liệu mới có thể đến từ camera, thiết bị, thời kỳ hoặc nhóm người dùng khác.

Do đó, một kết quả thực nghiệm cần trả lời hai câu hỏi riêng:

1. **Ước lượng tốt nhất hiện tại là bao nhiêu?** Đây là point estimate, ví dụ macro-F1 = 0,84.
2. **Ước lượng đó biến thiên đến mức nào?** Cần số lượng đơn vị độc lập, SD/SE hoặc khoảng tin cậy, và mô tả nguồn bất định.

Một metric có nhiều chữ số thập phân không có nghĩa là nó chính xác đến từng chữ số đó.

### 1.1. Bốn khái niệm thường bị nhầm lẫn

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Biến thiên do seed** | Nếu huấn luyện lại cùng recipe với seed khác, metric đổi ra sao? | Macro-F1 qua 5 lần khởi tạo |
| **Bất định do lấy mẫu test** | Nếu lấy một tập test độc lập khác từ cùng phân phối, metric có thể dao động bao nhiêu? | Bootstrap CI của accuracy |
| **Bất định dự đoán** | Mô hình không chắc về một mẫu cụ thể đến mức nào? | Ensemble có xác suất dự đoán phân tán |
| **Độ bền với distribution shift** | Kết quả đổi ra sao khi phân phối triển khai khác test? | Đánh giá trên camera hoặc thời kỳ mới |

Một khoảng tin cậy của accuracy không đo trực tiếp sự không chắc chắn của từng dự đoán. Ngược lại, entropy của xác suất dự đoán một ảnh không phải khoảng tin cậy cho macro-F1 toàn bộ test.

### 1.2. Phải xác định đúng quần thể mục tiêu

Trước khi tính CI, hãy nêu rõ kết quả muốn khái quát đến đâu:

- Ảnh mới của **sản phẩm đã thấy** hay sản phẩm chưa từng thấy?
- Đoạn âm thanh mới từ cùng người nói hay từ người nói mới?
- Tài liệu mới trong cùng kho hay từ nguồn khác?
- Dự báo ngày tiếp theo trong cùng chuỗi hay trên cảm biến/địa điểm mới?
- Node mới trong đồ thị đã biết hay một graph hoàn toàn mới?

Cùng một tập dữ liệu có thể tạo ra nhiều đơn vị độc lập khác nhau tùy câu hỏi. CI chỉ có ý nghĩa khi cách lấy mẫu lại phản ánh quần thể mà kết luận hướng tới.

## 2. Tách các nguồn bất định trong thí nghiệm học sâu

### 2.1. Bất định do lấy mẫu dữ liệu

Test thường là mẫu hữu hạn gồm \(N\) đơn vị từ một phân phối mục tiêu \(\mathcal D\). Metric quan sát:

\[
\widehat M=\operatorname{Metric}
\bigl(\{(x_i,y_i,\hat y_i)\}_{i=1}^{N}\bigr)
\]

là ước lượng của hiệu năng trên phân phối đó. Nếu chọn một test set khác, \(\widehat M\) có thể thay đổi.

Bất định này thường được ước lượng bằng công thức phân tích, bootstrap hoặc phương pháp phù hợp với metric.

### 2.2. Biến thiên do huấn luyện

Với cùng dữ liệu và cấu hình, chạy nhiều seed có thể tạo checkpoint khác nhau:

\[
M_1,M_2,\ldots,M_S.
\]

Trung bình và độ lệch chuẩn qua seed mô tả tính ổn định của **quy trình huấn luyện được lặp lại**. Đây không giống CI do lấy mẫu test: mỗi seed thường được đánh giá trên cùng test, trong khi bootstrap test giữ nguyên checkpoint và lấy mẫu lại các đơn vị test.

### 2.3. Nhiễu nhãn và bất định đo lường

Nhãn có thể không hoàn hảo, nhất là các tác vụ phân loại mức độ lỗi, đánh giá độ liên quan, phiên âm âm thanh hoặc gán nhãn sự kiện. Một metric có CI hẹp vẫn có thể đo rất chính xác mức phù hợp với **nhãn nhiễu**, chứ không nhất thiết với sự thật nghiệp vụ.

Nên ghi rõ:

- Nhãn do chuyên gia, người dùng, thiết bị hay quy tắc tự động tạo?
- Có bao nhiêu người gán nhãn và cách xử lý bất đồng?
- Có nhãn chưa đánh giá (unjudged) bị xem nhầm thành negative không?
- Có bao nhiêu mẫu bị loại, và tiêu chí loại có độc lập với dự đoán không?

Nếu cần, thực hiện nghiên cứu độ nhất quán giữa người gán nhãn hoặc đánh giá lại một mẫu con. Không thể sửa bất đồng nhãn chỉ bằng cách tăng số lần bootstrap.

### 2.4. Aleatoric và epistemic uncertainty

Hai thuật ngữ thường dùng trong học máy:

- **Aleatoric uncertainty:** bất định vốn có trong quan sát hoặc quá trình sinh dữ liệu, ví dụ tín hiệu âm thanh nhiễu hoặc ảnh mờ.
- **Epistemic uncertainty:** bất định do mô hình/chúng ta chưa biết đủ về hàm dự đoán hoặc dữ liệu, thường có thể giảm khi có dữ liệu đại diện và kiến thức tốt hơn.

Hai khái niệm này mô tả bất định ở cấp dữ liệu/mô hình. Chúng không thay thế phân tích biến thiên metric do test sampling hoặc seed. Một ensemble có thể giúp quan sát sự bất đồng giữa mô hình, nhưng không tự cung cấp CI chính xác cho hiệu năng triển khai.

## 3. Point estimate, SD, SE và khoảng tin cậy

### 3.1. Point estimate

Point estimate là giá trị metric tính trên test đã chọn, ví dụ:

\[
\widehat{\mathrm{Accuracy}}=\frac{\text{số dự đoán đúng}}{N}.
\]

Đây là mô tả trực tiếp của tập test hiện có. Khi báo cáo, luôn ghi số lượng đơn vị \(N\), số mẫu từng lớp và định nghĩa đơn vị đó là gì.

### 3.2. Độ lệch chuẩn (SD)

Với \(S\) lần chạy theo seed có metric \(M_1,\ldots,M_S\), độ lệch chuẩn mẫu:

\[
s_M=\sqrt{\frac{1}{S-1}
\sum_{j=1}^{S}(M_j-\bar M)^2},
\qquad
\bar M=\frac1S\sum_{j=1}^{S}M_j.
\]

SD mô tả độ phân tán của các lần chạy. SD lớn nghĩa là recipe có kết quả nhạy với seed hơn trong các điều kiện đã thử. SD nhỏ không đảm bảo test đại diện hoặc không có leakage.

### 3.3. Sai số chuẩn (SE)

Nếu \(M_1,\ldots,M_S\) là các lần chạy độc lập theo seed và ta quan tâm trung bình qua seed:

\[
\operatorname{SE}(\bar M)=\frac{s_M}{\sqrt S}.
\]

SE mô tả độ chính xác của **ước lượng trung bình**, không mô tả độ phân tán của một lần chạy mới. Vì vậy, không nên viết “mean ± SE” rồi diễn giải như thể 95% các lần chạy nằm trong khoảng đó.

### 3.4. Khoảng tin cậy (CI)

CI là một khoảng được tạo bởi thủ tục có mức bao phủ đã định trong các lần lấy mẫu lặp lại theo giả định của phương pháp. Ví dụ, CI 95% theo cách diễn giải tần suất có nghĩa: nếu lặp lại quy trình lấy mẫu và dựng khoảng rất nhiều lần trong điều kiện giả định đúng, khoảng được dựng sẽ chứa tham số cố định khoảng 95% số lần.

**Không diễn giải CI 95% như xác suất 95% tham số nằm trong khoảng cụ thể đã tính** theo cách tiếp cận tần suất cổ điển. CI cũng không có nghĩa 95% mẫu test được dự đoán đúng.

### 3.5. Ví dụ số: cùng mean nhưng SD khác nhau

Hai cấu hình có metric qua 5 seed:

| Seed | Cấu hình A | Cấu hình B |
|---:|---:|---:|
| 1 | 0,82 | 0,80 |
| 2 | 0,83 | 0,85 |
| 3 | 0,82 | 0,79 |
| 4 | 0,81 | 0,86 |
| 5 | 0,82 | 0,80 |

A có kết quả tập trung hơn; B dao động mạnh hơn. Nếu chỉ báo cáo mean, người đọc không thấy mức ổn định khác nhau. Các con số là minh họa; khi báo cáo thật cần tính SD từ các lần chạy đã lưu và nêu rõ các seed có dùng cùng split hay không.

## 4. Ước lượng CI cho accuracy

Với phân loại nhị phân hoặc nhiều lớp, accuracy trên \(N\) đơn vị độc lập có thể xem là tỷ lệ thành công:

\[
\hat p=\frac{k}{N}.
\]

Một xấp xỉ đơn giản là:

\[
\hat p\pm z_{0.975}
\sqrt{\frac{\hat p(1-\hat p)}{N}},
\]

với \(z_{0.975}\approx1{,}96\) cho CI 95%. Đây là **Wald interval**, dễ tính nhưng có thể hoạt động kém khi \(N\) nhỏ hoặc \(\hat p\) gần 0/1.

### 4.1. Wilson interval

Wilson thường ổn định hơn cho tỷ lệ nhị thức. Đặt \(z=1{,}96\), \(n=N\), \(\hat p=k/n\):

\[
d=1+\frac{z^2}{n},
\qquad
c=\frac{\hat p+\frac{z^2}{2n}}{d},
\]

\[
h=\frac{z}{d}
\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}.
\]

Khoảng Wilson là:

\[
\boxed{[c-h,\ c+h].}
\]

Ví dụ \(\hat p=0{,}90\), \(n=100\), Wilson CI 95% xấp xỉ \([0{,}826,\ 0{,}945]\). Điểm 0,90 không nên được đọc như hiệu năng biết chính xác đến một phần trăm.

### 4.2. Mã tính Wilson CI

~~~python
import math

def wilson_interval(correct, total, z=1.96):
    if total <= 0:
        raise ValueError("total must be positive")
    if not 0 <= correct <= total:
        raise ValueError("correct must be between 0 and total")

    p = correct / total
    z2 = z * z
    denominator = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denominator
    half_width = (
        z / denominator
        * math.sqrt(
            p * (1.0 - p) / total
            + z2 / (4.0 * total * total)
        )
    )
    return center - half_width, center + half_width

low, high = wilson_interval(correct=90, total=100)
print("accuracy:", 0.90)
print("Wilson 95% CI:", (low, high))
~~~

Công thức này giả định các đơn vị Bernoulli độc lập với cùng xác suất thành công. Nếu nhiều ảnh cùng bệnh nhân hoặc nhiều đoạn cùng recording, \(N\) hàng không phải \(N\) đơn vị độc lập; Wilson theo từng hàng có thể cho CI quá hẹp. Khi đó cân nhắc bootstrap theo nhóm.

### 4.3. Metric không phải tỷ lệ đơn giản

Wilson phù hợp cho tỷ lệ như accuracy hoặc recall nếu xác định rõ mẫu số thành công/thất bại. Nó không trực tiếp áp dụng cho macro-F1, AUROC, NDCG, MAE hoặc metric tổng hợp phi tuyến. Với các metric này, bootstrap hoặc phương pháp chuyên biệt thường phù hợp hơn.

## 5. Bootstrap: lấy mẫu lại để ước lượng độ bất định

Bootstrap tạo nhiều tập dữ liệu giả lập bằng cách lấy mẫu có hoàn lại từ test units hiện có, rồi tính lại metric trên mỗi tập.

Quy trình:

1. Có \(N\) đơn vị test và prediction đã cố định.
2. Lấy ngẫu nhiên \(N\) chỉ số có hoàn lại từ \(0,\ldots,N-1\).
3. Tính metric trên các đơn vị được chọn.
4. Lặp \(R\) lần, chẳng hạn 2.000 hoặc 10.000 lần tùy độ ổn định và chi phí.
5. Dùng các phân vị 2,5% và 97,5% của các metric bootstrap làm khoảng percentile 95%.

Ký hiệu:

\[
\widehat M^{(1)},\ldots,\widehat M^{(R)}.
\]

CI percentile:

\[
\boxed{
\mathrm{CI}_{95\%}
=\left[
Q_{0.025}(\widehat M^{(r)}),
Q_{0.975}(\widehat M^{(r)})
\right].
}
\]

Percentile bootstrap dễ triển khai, nhưng không phải lúc nào cũng có coverage tốt, nhất là với mẫu nhỏ, metric rời rạc, phân phối lệch hoặc nhiều giá trị biên. Có thể cân nhắc BCa hoặc phương pháp chuyên biệt khi cần độ chính xác cao hơn; cần nêu rõ loại CI đã dùng.

### 5.1. Bootstrap accuracy bằng PyTorch

~~~python
import torch

def bootstrap_accuracy_ci(
    targets,
    predictions,
    n_boot=5000,
    seed=2026,
):
    targets = torch.as_tensor(targets).reshape(-1).cpu()
    predictions = torch.as_tensor(predictions).reshape(-1).cpu()

    if len(targets) == 0 or len(targets) != len(predictions):
        raise ValueError("Targets/predictions must be non-empty and aligned")

    n = len(targets)
    generator = torch.Generator().manual_seed(seed)
    estimates = []

    for _ in range(n_boot):
        ids = torch.randint(n, (n,), generator=generator)
        score = (
            targets[ids] == predictions[ids]
        ).float().mean()
        estimates.append(score)

    values = torch.stack(estimates)
    point = (targets == predictions).float().mean()

    return {
        "accuracy": point.item(),
        "ci_95": torch.quantile(
            values, torch.tensor([0.025, 0.975])
        ).tolist(),
        "bootstrap_replicates": n_boot,
    }

# Ví dụ sử dụng:
# result = bootstrap_accuracy_ci(y_test, y_pred)
# print(result)
~~~

Hàm giả định mỗi hàng là một đơn vị độc lập và target/prediction được căn chỉnh. Với dữ liệu nhóm hoặc thời gian, không dùng trực tiếp phiên bản này; phải đổi đơn vị lấy mẫu lại.

### 5.2. Bootstrap có điều kiện trên checkpoint

Nếu ta giữ nguyên một checkpoint và lấy lại mẫu test, bootstrap phản ánh độ bất định do **lấy mẫu test có điều kiện trên checkpoint đó**. Nó không bao gồm biến thiên khi huấn luyện lại mô hình với seed khác, thay đổi preprocessing hoặc đổi candidate generator.

Đây là lý do cần báo cáo rõ CI đang mô tả điều gì. Một CI bootstrap hẹp không đồng nghĩa quy trình huấn luyện ổn định qua seed.

## 6. So sánh hai mô hình: dùng paired bootstrap khi có cùng test units

Giả sử mô hình A và B được đánh giá trên cùng test units. Mỗi đơn vị có target \(y_i\), dự đoán A là \(\hat y_i^A\), dự đoán B là \(\hat y_i^B\).

Không nên bootstrap riêng hai mô hình bằng hai mẫu test độc lập giả tạo. Thay vào đó, mỗi lần bootstrap dùng **cùng một tập chỉ số** cho A và B:

\[
\Delta^{(r)}
=\widehat M_A^{(r)}-\widehat M_B^{(r)}.
\]

CI của \(\Delta\) được tính từ phân phối các chênh lệch bootstrap. Cách này giữ việc hai mô hình cùng được thử trên những đơn vị khó/dễ giống nhau.

### 6.1. Mã paired bootstrap cho chênh lệch accuracy

~~~python
import torch

def paired_bootstrap_accuracy_delta(
    targets,
    predictions_a,
    predictions_b,
    n_boot=5000,
    seed=2026,
):
    targets = torch.as_tensor(targets).reshape(-1).cpu()
    predictions_a = torch.as_tensor(predictions_a).reshape(-1).cpu()
    predictions_b = torch.as_tensor(predictions_b).reshape(-1).cpu()

    n = len(targets)
    if n == 0 or len(predictions_a) != n or len(predictions_b) != n:
        raise ValueError("All arrays must be non-empty and aligned")

    generator = torch.Generator().manual_seed(seed)
    deltas = []

    for _ in range(n_boot):
        ids = torch.randint(n, (n,), generator=generator)
        acc_a = (predictions_a[ids] == targets[ids]).float().mean()
        acc_b = (predictions_b[ids] == targets[ids]).float().mean()
        deltas.append(acc_a - acc_b)

    values = torch.stack(deltas)
    observed = (
        (predictions_a == targets).float().mean()
        - (predictions_b == targets).float().mean()
    )

    return {
        "delta_a_minus_b": observed.item(),
        "ci_95": torch.quantile(
            values, torch.tensor([0.025, 0.975])
        ).tolist(),
    }
~~~

Nếu \(\Delta>0\), A tốt hơn B theo accuracy trong quy ước A trừ B. Nếu CI của chênh lệch bao gồm 0, dữ liệu hiện có chưa cho bằng chứng rõ về khác biệt theo thiết kế này. Điều đó **không chứng minh hai mô hình tương đương**.

### 6.2. Vì sao paired thường có ích?

Giả sử một test unit rất khó khiến cả A và B đều dự đoán sai. Khi lấy cùng unit vào một bootstrap replicate, độ khó chung được giữ lại trong phép so sánh. Nếu lấy mẫu độc lập cho hai mô hình, ta thêm nhiễu không cần thiết vì A và B có thể được so trên các tập khó/dễ khác nhau.

Paired bootstrap phù hợp khi cả hai mô hình có prediction trên cùng đơn vị. Nếu mỗi mô hình được đánh giá trên các tập khác nhau, cần thiết kế so sánh phù hợp với dữ liệu độc lập; không giả vờ có cặp khi không có.

### 6.3. Chênh lệch nhỏ có thể không đáng kể trong thực tế

Một mô hình tăng accuracy 0,2 điểm phần trăm nhưng tăng latency gấp đôi có thể không đáng dùng. Ngược lại, tăng recall của nhóm lỗi nguy hiểm từ 0,70 lên 0,78 có thể quan trọng dù accuracy tổng chỉ thay đổi ít.

Trước khi xem kết quả, xác định **mức cải thiện tối thiểu có giá trị** (minimum practically important difference), cùng giới hạn latency, bộ nhớ hoặc chi phí. Sau đó diễn giải CI trong quan hệ với ngưỡng thực tế, không chỉ với số 0.

## 7. Bootstrap theo nhóm và block bootstrap cho dữ liệu phụ thuộc

### 7.1. Vì sao bootstrap từng hàng có thể sai?

Giả sử test có 1.000 ảnh nhưng chỉ từ 50 sản phẩm, mỗi sản phẩm có 20 ảnh. Các ảnh cùng sản phẩm chia sẻ góc chụp, nền, chất lượng và đặc điểm vật thể. Nếu mục tiêu là dự đoán cho **sản phẩm mới**, 1.000 ảnh không tương đương 1.000 đơn vị độc lập.

Bootstrap từng ảnh sẽ coi 20 ảnh cùng sản phẩm gần như độc lập, làm CI có thể hẹp quá mức. Cách phù hợp hơn là lấy mẫu lại **sản phẩm**, mỗi lần chọn sản phẩm có hoàn lại và giữ toàn bộ ảnh của sản phẩm được chọn.

### 7.2. Group bootstrap

Giả sử `group_ids` là ID nhóm của từng test row. Mỗi lần bootstrap:

1. Lấy \(G\) group có hoàn lại từ các group duy nhất.
2. Với mỗi group được lấy, đưa tất cả hàng thuộc group đó vào replicate.
3. Tính metric theo estimand đã chọn.

Có hai cách tổng hợp khác nhau:

- **Sample-weighted metric:** gộp toàn bộ hàng của các group được chọn rồi tính metric; group lớn đóng góp nhiều hàng hơn.
- **Group-weighted metric:** tính metric riêng từng group rồi trung bình giữa group; mỗi group có trọng số bằng nhau (cần xử lý group không đủ lớp hoặc metric không xác định).

Phải chọn cách phù hợp với mục tiêu sản phẩm và báo cáo. Không có một cách aggregate đúng cho mọi bài toán.

~~~python
import torch

def group_bootstrap_accuracy_ci(
    targets,
    predictions,
    group_ids,
    n_boot=3000,
    seed=2026,
):
    targets = torch.as_tensor(targets).reshape(-1).cpu()
    predictions = torch.as_tensor(predictions).reshape(-1).cpu()
    group_ids = torch.as_tensor(group_ids).reshape(-1).cpu()

    n = len(targets)
    if not (n > 0 and len(predictions) == n and len(group_ids) == n):
        raise ValueError("targets, predictions and group_ids must align")

    unique_groups = torch.unique(group_ids)
    if len(unique_groups) < 2:
        raise ValueError("At least two independent groups are required")

    rows_by_group = [
        torch.nonzero(group_ids == group, as_tuple=False).flatten()
        for group in unique_groups
    ]

    generator = torch.Generator().manual_seed(seed)
    estimates = []

    for _ in range(n_boot):
        selected = torch.randint(
            len(rows_by_group),
            (len(rows_by_group),),
            generator=generator,
        )
        sampled_rows = torch.cat([
            rows_by_group[index]
            for index in selected.tolist()
        ])
        score = (
            predictions[sampled_rows] == targets[sampled_rows]
        ).float().mean()
        estimates.append(score)

    values = torch.stack(estimates)
    point = (predictions == targets).float().mean()
    return {
        "accuracy": point.item(),
        "group_bootstrap_ci_95": torch.quantile(
            values, torch.tensor([0.025, 0.975])
        ).tolist(),
        "n_groups": len(unique_groups),
    }
~~~

Đây là group bootstrap **sample-weighted**. Nó giữ nguyên toàn bộ hàng của mỗi group được chọn nhưng group lớn có nhiều trọng số hơn trong metric. Nếu muốn mỗi sản phẩm/bệnh nhân có trọng số bằng nhau, cần tính metric theo group trước rồi aggregate theo quy tắc đã định; ví dụ accuracy trung bình của từng group.

### 7.3. Block bootstrap cho chuỗi thời gian

Với chuỗi thời gian, các quan sát gần nhau thường tự tương quan. Lấy mẫu từng timestep độc lập phá vỡ cấu trúc thời gian và có thể làm CI quá hẹp.

Block bootstrap lấy lại các đoạn liên tiếp (blocks) thay vì từng điểm rời rạc. Độ dài block nên phản ánh cấu trúc phụ thuộc và câu hỏi dự báo; có thể cần phân tích độ nhạy với nhiều độ dài block hợp lý. Với nhiều series độc lập, có thể lấy mẫu series trước rồi lấy block bên trong series.

Không có một block length tối ưu chung. Cần mô tả cách chọn block, chiều dài chuỗi và cách xử lý phần cuối không chia hết.

### 7.4. Bootstrap cho xếp hạng

Nếu mỗi query chứa nhiều tài liệu, đơn vị độc lập thường là **query**, không phải từng tài liệu. Khi tính NDCG@K, hãy lấy mẫu query có hoàn lại và giữ toàn bộ candidate list cùng relevance judgments của query đó. Với nhiều query từ cùng người dùng hoặc cùng phiên, có thể cần group bootstrap theo người dùng/phiên tùy mục tiêu khái quát.

## 8. Biến thiên qua seed: đánh giá độ ổn định của quy trình huấn luyện

### 8.1. Chạy nhiều seed có kiểm soát

Với một recipe cố định, chạy \(S\) seed:

\[
M_1,M_2,\ldots,M_S.
\]

Tính mean và SD:

\[
\bar M=\frac1S\sum_{s=1}^{S}M_s,\qquad
s_M=\sqrt{\frac{\sum_s(M_s-\bar M)^2}{S-1}}.
\]

Nếu muốn CI cho trung bình qua seed và số lần chạy độc lập không lớn, có thể dùng khoảng t dựa trên:

\[
\bar M\pm t_{S-1,\,0.975}\frac{s_M}{\sqrt S}.
\]

Với số seed ít, khoảng t cũng có giả định về phân phối các kết quả chạy và không thay thế việc báo cáo từng seed. Nếu phân phối metric lệch mạnh hoặc có outlier, nên trình bày thêm median, min/max hoặc phương pháp robust thích hợp.

### 8.2. Ghép cặp seed khi so sánh mô hình

Có thể dùng cùng danh sách seed, cùng split và cùng lịch shuffle cho A và B, sau đó tính:

\[
\Delta_s=M_A^{(s)}-M_B^{(s)}.
\]

Báo cáo mean/SD của \(\Delta_s\). Đây là cách giảm một phần biến thiên chung từ seed, nhưng không đảm bảo trọng số khởi tạo tương ứng hoàn toàn giống nhau khi kiến trúc khác nhau.

### 8.3. Đừng nhầm CI theo seed với CI theo test units

- CI qua seed: nói về trung bình của các lần huấn luyện theo recipe.
- Bootstrap test: nói về độ bất định lấy mẫu test có điều kiện trên checkpoint.
- Nếu cần kết luận bao gồm cả hai nguồn, phải thiết kế phân tích nhiều tầng, chẳng hạn chạy nhiều seed và bootstrap test units trong từng seed, rồi báo cáo rõ cách tổng hợp.

Không cộng hai độ lệch chuẩn một cách tùy tiện; hai nguồn có thể phụ thuộc nhau và mục tiêu ước lượng cần được định nghĩa trước.

### 8.4. Ví dụ mã tổng hợp kết quả qua seed

~~~python
import math
import torch

def summarize_seed_scores(scores):
    values = torch.as_tensor(scores, dtype=torch.float64)
    if values.numel() < 2:
        raise ValueError("Need at least two independent runs")

    mean = values.mean()
    sd = values.std(unbiased=True)
    se = sd / math.sqrt(values.numel())

    return {
        "n_seeds": values.numel(),
        "mean": mean.item(),
        "sd_between_seeds": sd.item(),
        "se_of_mean": se.item(),
        "seed_scores": values.tolist(),
    }

scores = [0.842, 0.851, 0.846, 0.839, 0.848]
print(summarize_seed_scores(scores))
~~~

Hàm này tóm tắt SD/SE, không tự tạo CI t vì giá trị tới hạn phụ thuộc bậc tự do và lựa chọn mức tin cậy. Với số seed nhỏ, báo cáo cả danh sách điểm chạy giúp người đọc nhìn được phân phối thay vì chỉ một mean.

## 9. Kiểm định giả thuyết, p-value và ý nghĩa thực tế

### 9.1. Câu hỏi kiểm định cần được xác định trước

Ví dụ so sánh accuracy của hai mô hình A và B:

\[
H_0: M_A-M_B=0,\qquad
H_1: M_A-M_B\ne0.
\]

P-value là xác suất, **giả sử giả thuyết không và các giả định của kiểm định đúng**, quan sát được thống kê kiểm định ít nhất cực đoan như dữ liệu đã thấy. P-value không phải xác suất \(H_0\) đúng, cũng không phải xác suất kết quả chỉ do may rủi.

### 9.2. Dùng kiểm định phù hợp với thiết kế

- Cùng test units và so dự đoán đúng/sai của hai mô hình nhị phân: có thể xem xét McNemar test.
- Cùng test units, metric liên tục/phức tạp như F1 hoặc NDCG: paired bootstrap thường dễ diễn giải trực tiếp chênh lệch metric.
- Các nhóm độc lập: dùng phương pháp so sánh hai mẫu độc lập phù hợp.
- Nhiều seed ghép cặp: phân tích chênh lệch theo seed, không giả định các điểm A và B là hai nhóm độc lập nếu chúng được ghép theo seed.

Không chọn kiểm định sau khi xem kết quả chỉ vì nó cho p-value nhỏ nhất.

### 9.3. p-value nhỏ không có nghĩa cải thiện quan trọng

Với test cực lớn, chênh lệch accuracy 0,1 điểm phần trăm có thể cho p-value rất nhỏ nhưng không đủ giá trị sản phẩm. Ngược lại, test nhỏ có thể cho khoảng tin cậy rộng dù chênh lệch quan sát đáng kể.

Hãy báo cáo đồng thời:

- Point estimate của từng mô hình.
- Chênh lệch metric.
- CI của chênh lệch.
- Cỡ mẫu và số đơn vị độc lập.
- Mức cải thiện tối thiểu có ý nghĩa thực tế.
- Chi phí tính toán, độ trễ hoặc rủi ro triển khai.

### 9.4. Không bác bỏ \(H_0\) không có nghĩa hai mô hình bằng nhau

Nếu p-value lớn hoặc CI của chênh lệch chứa 0, diễn giải đúng là **chưa đủ bằng chứng về khác biệt theo thiết kế và dữ liệu hiện tại**. Để kết luận tương đương, cần đặt trước biên tương đương \(\delta\) có ý nghĩa thực tế và dùng kiểm định/CI tương đương phù hợp, ví dụ yêu cầu toàn bộ CI của chênh lệch nằm trong \([-\delta,\delta]\).

### 9.5. Nhiều phép thử làm tăng rủi ro kết luận dương tính giả

Nếu thử 50 kiến trúc, 20 threshold và 10 metric rồi chỉ báo cáo tổ hợp có kết quả đẹp nhất, xác suất tìm thấy một kết quả “có vẻ đáng kể” do ngẫu nhiên tăng lên.

Các biện pháp:

- Xác định trước metric chính và giả thuyết chính.
- Phân biệt phân tích confirmatory với exploratory.
- Giới hạn số lần xem test; dùng validation cho model selection.
- Khi kiểm định nhiều giả thuyết, cân nhắc hiệu chỉnh như Holm hoặc kiểm soát false discovery rate theo mục tiêu.
- Báo cáo đầy đủ số cấu hình đã thử, không chỉ cấu hình thắng.

Hiệu chỉnh multiple comparisons không cứu được một test set đã bị dùng liên tục để thiết kế mô hình; cách tốt hơn là phân tách dữ liệu lựa chọn và đánh giá.

## 10. Cỡ mẫu và độ chính xác mong muốn

### 10.1. Ước lượng thô cho accuracy

Với tỷ lệ \(p\) và sai số biên mong muốn \(d\), xấp xỉ cỡ mẫu cho CI Wald 95%:

\[
n\approx\frac{z_{0.975}^2p(1-p)}{d^2}.
\]

Ví dụ giả sử accuracy kỳ vọng \(p=0{,}90\), muốn sai số biên khoảng \(d=0{,}02\):

\[
n\approx
\frac{1{,}96^2(0{,}90)(0{,}10)}{0{,}02^2}
\approx865.
\]

Đây là **ước lượng lập kế hoạch sơ bộ** với các quan sát độc lập; cỡ mẫu thực tế nên được xác định bằng phương pháp chính xác hơn hoặc mô phỏng theo metric và thiết kế. Với nhóm phụ thuộc, cần nhiều mẫu hơn vì số đơn vị độc lập thấp hơn số hàng.

### 10.2. Lớp hiếm cần đủ positive cases

Giả sử test có 10.000 mẫu nhưng chỉ 20 mẫu dương. Recall của lớp dương dựa trên 20 trường hợp; mỗi trường hợp thay đổi kết quả 5 điểm phần trăm. Tổng test lớn không bù được số ca dương quá ít.

Khi lập kế hoạch, tính số lượng mẫu thuộc lớp/nhóm cần đánh giá, không chỉ tổng \(N\). Có thể cần lấy mẫu phân tầng để đảm bảo đủ trường hợp hiếm, sau đó dùng trọng số phù hợp nếu muốn ước lượng metric theo phân phối triển khai.

### 10.3. Cỡ mẫu cho so sánh hai mô hình

Muốn biết cần bao nhiêu mẫu để phát hiện chênh lệch nhỏ giữa A và B, phải biết:

- Chênh lệch tối thiểu có ý nghĩa.
- Phương sai của metric hoặc tỷ lệ các trường hợp A/B bất đồng.
- Mức alpha và power mong muốn.
- Thiết kế paired hay độc lập.
- Số nhóm độc lập và tương quan nội nhóm.

Không thể tính cỡ mẫu đáng tin chỉ từ hai giá trị metric trung bình mà không có thông tin về độ biến thiên hoặc cấu trúc dữ liệu. Với metric phức tạp, mô phỏng bootstrap/power trên dữ liệu pilot thường hữu ích.

## 11. Phân tích subgroup và báo cáo mức độ chắc chắn

Metric tổng thể có thể che giấu những nhóm dữ liệu hoạt động kém. Nhưng càng chia nhiều subgroup, số mẫu mỗi nhóm càng nhỏ và độ bất định càng lớn.

### 11.1. Chọn subgroup có lý do

Các nhóm nên gắn với mục tiêu ứng dụng:

- Ảnh: camera, độ phân giải, ánh sáng, loại sản phẩm.
- Âm thanh: recording device, ngôn ngữ, độ dài, mức nhiễu.
- Văn bản: ngôn ngữ, độ dài, nguồn tài liệu, loại truy vấn.
- Chuỗi thời gian: horizon, cảm biến, mùa vụ, thời kỳ drift.
- Đồ thị: loại node/cạnh, degree, graph nguồn.
- Hệ thống đa phương thức: có/thiếu modality, chất lượng từng modality.

Nên xác định nhóm quan trọng trước khi xem test. Nếu khám phá thêm nhóm sau test, đánh dấu kết quả là exploratory và tránh kết luận mạnh khi nhóm có ít mẫu.

### 11.2. Báo cáo metric cùng mẫu số

Không viết “recall nhóm A = 0,80” mà thiếu số lượng positive cases của nhóm. Một bảng tốt có:

| Nhóm | Số đơn vị độc lập | Số positive | Metric | CI |
|---|---:|---:|---:|---|
| Nhóm A | 120 | 30 | 0,80 | … |
| Nhóm B | 800 | 200 | 0,91 | … |

Các số liệu trong bảng chỉ là mẫu cấu trúc. CI phải được tính bằng phương pháp phù hợp với đơn vị độc lập và metric.

### 11.3. Nhiều subgroup và multiple comparisons

Nếu chia theo 10 camera, 8 tháng, 5 loại sản phẩm và 4 độ dài, số tổ hợp có thể rất lớn. Một số nhóm sẽ có kết quả cực đoan chỉ do ngẫu nhiên.

Cần nêu nhóm xác nhận chính, nhóm khám phá, số phép so sánh và cách kiểm soát multiple comparisons nếu đưa ra tuyên bố suy luận. Không chọn duy nhất subgroup có kết quả tệ nhất hoặc tốt nhất mà không công bố toàn bộ bối cảnh.

## 12. Đánh giá độ chắc chắn theo từng loại dữ liệu

### 12.1. Ảnh

Nếu nhiều ảnh thuộc cùng bệnh nhân/sản phẩm/cảnh, bootstrap theo bệnh nhân/sản phẩm/cảnh khi mục tiêu là đối tượng mới. Báo cáo số thực thể độc lập, không chỉ số ảnh. Với segmentation, bootstrap theo ảnh hoặc thực thể rồi tính lại Dice/IoU theo đúng cách aggregate; không bootstrap từng pixel như thể hàng triệu pixel độc lập.

### 12.2. Âm thanh

Nhiều đoạn từ cùng recording hoặc cùng người nói có tương quan. Đơn vị bootstrap có thể là recording, speaker hoặc session tùy mục tiêu. Với WER, tính metric trên toàn bộ transcript của các recording được chọn theo quy ước đã định; không lấy mẫu từng từ riêng lẻ nếu muốn phản ánh biến thiên recording.

### 12.3. Văn bản

Nhiều câu/đoạn trong cùng tài liệu hoặc nhiều lượt trong cùng hội thoại có liên hệ. Nếu triển khai trên tài liệu mới, lấy mẫu lại theo document; nếu trên hội thoại mới, có thể cần theo conversation/user. Với generation có ngẫu nhiên decoding, tách biến thiên do seed sinh câu trả lời khỏi biến thiên test sample và ghi cấu hình decoding.

### 12.4. Chuỗi thời gian

Các timestep gần nhau thường tự tương quan. Dùng test theo thời gian, block bootstrap hoặc nhiều series độc lập tùy mục tiêu. Báo cáo metric theo horizon; CI của MAE trung bình có thể che giấu dự báo xa bất ổn. Không trộn ngẫu nhiên timestep để tạo bootstrap nếu điều đó phá cấu trúc thời gian.

### 12.5. Đồ thị

Các node trong cùng graph có quan hệ cạnh và phụ thuộc cấu trúc. Với mục tiêu khái quát sang graph mới, đơn vị độc lập có thể là graph; với node classification trong một graph, việc lấy mẫu node độc lập thường không hợp lý nếu các node phụ thuộc mạnh. Cần nêu rõ transductive/inductive và bootstrap theo graph hoặc cụm phù hợp.

## 13. Ví dụ tổng hợp: diễn giải chênh lệch giữa hai mô hình

Giả sử hai mô hình A và B được đánh giá trên cùng 400 sản phẩm độc lập. A đạt accuracy 0,91; B đạt 0,89. Chênh lệch điểm là:

\[
\widehat\Delta=0{,}91-0{,}89=0{,}02.
\]

Nhóm thực hiện paired bootstrap theo sản phẩm và thu được CI 95% giả định:

\[
\mathrm{CI}_{95\%}(\Delta)=[-0{,}005,\ 0{,}043].
\]

Diễn giải phù hợp:

- Ước lượng điểm nghiêng về A khoảng 2 điểm phần trăm.
- Khoảng bất định còn bao gồm 0; dữ liệu hiện tại chưa cho bằng chứng rõ rằng A tốt hơn B theo accuracy.
- Khoảng cũng cho phép A tốt hơn đến 4,3 điểm phần trăm hoặc kém hơn nhẹ; kết quả chưa đủ chính xác để tuyên bố tương đương.
- Cần xem metric quan trọng khác, số false negative, latency và mức cải thiện thực tế có ý nghĩa.

Không nên viết “A tốt hơn 2%” như một kết luận chắc chắn chỉ dựa vào chênh lệch point estimate.

### 13.1. Một kết quả có ý nghĩa thực tế nhưng CI rộng

Giả sử recall của lỗi nghiêm trọng tăng từ 0,70 lên 0,82, nhưng chỉ có 25 ca lỗi trong test. CI của chênh lệch có thể rộng. Cách diễn giải nên nói kết quả gợi ý cải thiện đáng quan tâm nhưng còn bất định, cần thêm dữ liệu độc lập. Không được bỏ qua CI chỉ vì hướng chênh lệch phù hợp kỳ vọng.

### 13.2. CI hẹp nhưng lợi ích nhỏ

Nếu A tăng accuracy 0,001 với CI chênh lệch rất hẹp nhờ test lớn, khác biệt có thể rõ về mặt thống kê nhưng không đáng kể về vận hành. Hãy so với ngưỡng lợi ích tối thiểu và chi phí triển khai.

## 14. Checklist thiết kế và báo cáo độ bất định

- [ ] Xác định quần thể mục tiêu và đơn vị độc lập của kết luận.
- [ ] Ghi số hàng và số nhóm/đơn vị độc lập; không đồng nhất hai con số.
- [ ] Phân biệt biến thiên seed, test sampling, nhãn và distribution shift.
- [ ] Báo cáo point estimate cùng SD/SE/CI đúng mục tiêu.
- [ ] Dùng Wilson hoặc phương pháp tỷ lệ phù hợp cho accuracy/recall khi giả định độc lập thỏa mãn.
- [ ] Dùng bootstrap/paired bootstrap cho metric phức tạp và so sánh cùng test units.
- [ ] Bootstrap theo group hoặc block khi dữ liệu phụ thuộc.
- [ ] Tách CI trên test có điều kiện checkpoint khỏi biến thiên qua seed.
- [ ] Xác định metric chính, giả thuyết và mức cải thiện thực tế trước khi xem test.
- [ ] Nêu số lần chạy, seed, số bootstrap replicate và loại CI.
- [ ] Kiểm soát multiple comparisons và tránh chọn kết quả tốt nhất sau nhiều lần thử.
- [ ] Báo cáo subgroup cùng mẫu số và độ bất định.
- [ ] Không diễn giải p-value như xác suất giả thuyết không đúng.
- [ ] Không coi CI chứa 0 là bằng chứng hai mô hình tương đương.
- [ ] Lưu prediction theo sample/group ID, metric script, checkpoint và protocol để tái lập.

## 15. Bài tập tự kiểm tra

### Bài 1 — SD, SE và CI

Một mô hình được huấn luyện với 9 seed, macro-F1 có mean 0,84 và SD 0,03.

1. Tính SE của mean.
2. SE có mô tả độ phân tán của một lần chạy mới không?
3. Vì sao không thể lấy mean ± SD rồi gọi đó là CI 95% của mean?

### Bài 2 — Accuracy và cỡ mẫu

Một test có 100 mẫu, mô hình dự đoán đúng 90 mẫu.

1. Tính accuracy.
2. Dùng Wilson CI 95% hoặc đoạn mã trong bài để ước lượng khoảng.
3. Nếu 100 mẫu đó thực chất là 10 sản phẩm, mỗi sản phẩm 10 ảnh, mục tiêu là sản phẩm mới, tại sao CI theo từng ảnh có thể quá hẹp?

### Bài 3 — So sánh paired

Hai mô hình được đánh giá trên cùng 200 recording. A đúng 170 recording, B đúng 164. Có thể chỉ so hai accuracy riêng rồi kết luận A tốt hơn không? Cần lưu thông tin nào để paired bootstrap?

### Bài 4 — Bootstrap theo nhóm

Một test có 500 tài liệu từ 40 query. Metric chính là NDCG@10 trung bình theo query.

1. Đơn vị bootstrap phù hợp là tài liệu hay query?
2. Trong mỗi replicate cần giữ dữ liệu gì?
3. Vì sao bootstrap từng tài liệu phá vỡ cấu trúc metric?

### Bài 5 — Diễn giải CI chênh lệch

Chênh lệch macro-F1 (A trừ B) có point estimate 0,015 và CI 95% là \([-0,002,0,032]\).

1. Có thể khẳng định A tốt hơn không?
2. Có thể khẳng định hai mô hình tương đương không?
3. Hãy viết một câu kết luận thận trọng.

### Bài 6 — Nhiều phép thử

Nhóm thử 30 cấu hình trên validation và 10 threshold trên test, sau đó báo cáo cấu hình/threshold có F1 cao nhất.

1. Test còn độc lập không?
2. Việc thử nhiều cấu hình làm tăng rủi ro nào?
3. Đề xuất cách tổ chức lại quy trình lựa chọn và đánh giá.

### Bài 7 — Chuỗi thời gian

Một tập test có 3.000 cửa sổ dự báo chồng lấn từ một cảm biến. Nhóm bootstrap từng cửa sổ và thu được CI rất hẹp.

Giải thích vì sao kết quả này có thể đánh giá thấp độ bất định; đề xuất một chiến lược lấy mẫu lại phù hợp hơn.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** \(SE=0,03/\sqrt9=0,01\). SE mô tả độ chính xác của mean qua seed, không mô tả độ phân tán của một lần chạy. Mean ± SD mô tả độ biến thiên seed; để tạo CI mean cần phương pháp và giả định phù hợp, ví dụ khoảng t với \(S-1\) bậc tự do.

**Bài 2.** Accuracy \(=90/100=0,90\). Wilson CI 95% xấp xỉ \([0,826,0,945]\). Nếu 10 ảnh cùng sản phẩm có tương quan, 100 ảnh không phải 100 đơn vị độc lập; bootstrap theo sản phẩm hoặc thiết kế group phù hợp hơn.

**Bài 3.** Chưa. Cần prediction đúng/sai của cả A và B cho từng recording ID để giữ cùng recording trong mỗi bootstrap replicate. Hai mô hình có thể sai trên các recording khác nhau dù tổng số đúng tương tự.

**Bài 4.** Bootstrap theo query. Mỗi lần chọn query có hoàn lại và giữ toàn bộ danh sách tài liệu, relevance labels và prediction của query đó; sau đó tính NDCG@10 từng query rồi aggregate theo quy ước. Lấy mẫu tài liệu riêng phá cấu trúc danh sách và thay đổi mẫu số/ideal ranking.

**Bài 5.** Chưa đủ bằng chứng A tốt hơn vì CI chứa 0. Cũng chưa thể kết luận tương đương nếu chưa có biên tương đương định trước. Câu phù hợp: “A có macro-F1 cao hơn B ước lượng 0,015, nhưng CI 95% từ -0,002 đến 0,032 chưa loại trừ khả năng không có khác biệt; cần thêm dữ liệu hoặc kiểm định theo biên thực tế đã định trước.”

**Bài 6.** Test đã bị dùng để chọn threshold nên không còn độc lập cho kết quả cuối. Thử nhiều cấu hình làm tăng rủi ro selection bias và false positive. Chọn cấu hình/threshold bằng train-validation hoặc calibration set, khóa pipeline, rồi dùng test độc lập mới hoặc thiết kế đánh giá ngoài cho kết luận cuối.

**Bài 7.** Các cửa sổ chồng lấn chia sẻ phần lớn quan sát, nên không độc lập; bootstrap từng cửa sổ đánh giá thấp tương quan và làm CI quá hẹp. Có thể dùng block bootstrap với độ dài block phản ánh tự tương quan, hoặc bootstrap theo các series/cảm biến độc lập nếu có nhiều series.

## Kết luận

Độ chắc chắn của một kết luận thực nghiệm không thể được suy ra từ một con số metric đơn lẻ. Cần phân biệt **biến thiên do seed**, **bất định do lấy mẫu test**, **nhiễu nhãn** và **thay đổi phân phối**; chọn SD, SE, CI hoặc bootstrap đúng với câu hỏi và đơn vị độc lập.

Khi so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu, hãy báo cáo point estimate cùng chênh lệch, khoảng bất định, số nhóm độc lập, chi phí và phân tích lỗi. Paired resampling giúp so sánh công bằng trên cùng test units; group/block bootstrap bảo toàn cấu trúc dữ liệu phụ thuộc. Kết luận tốt cần phản ánh cả mức cải thiện ước lượng lẫn độ bất định và ý nghĩa thực tế, đặc biệt trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.
