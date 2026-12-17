# Co-training và yêu cầu về các góc nhìn đặc trưng

## Mục tiêu học tập

Trong học bán giám sát (semi-supervised learning), ta có một tập nhỏ dữ liệu đã gán nhãn và một tập lớn dữ liệu chưa gán nhãn. Co-training khai thác thêm dữ liệu chưa nhãn bằng cách huấn luyện hai bộ phân loại trên hai góc nhìn đặc trưng khác nhau của cùng một đối tượng. Mỗi bộ phân loại chọn những dự đoán đủ tự tin rồi chuyển nhãn giả (pseudo-label) cho bộ phân loại còn lại học tiếp.

Sau bài học, bạn có thể:

1. Giải thích nguyên lý Co-training và vai trò của hai learner.
2. Phân biệt Co-training với Self-training và pseudo-labeling một mô hình.
3. Nêu các giả định về tính đầy đủ (sufficiency) và độc lập có điều kiện (conditional independence) của hai góc nhìn.
4. Thiết kế các view đặc trưng riêng biệt nhưng cùng mô tả một đối tượng và cùng mục tiêu nhãn.
5. Thực hiện vòng lặp dự đoán, chọn pseudo-label, trao đổi nhãn và huấn luyện lại.
6. Xử lý ngưỡng confidence, mất cân bằng lớp và trường hợp hai learner bất đồng.
7. Đánh giá chất lượng pseudo-label, hiệu năng phân loại và mức độ cải thiện so với baseline.
8. Nhận biết khi Co-training không phù hợp và các cách giảm lỗi tự củng cố.

Bài thuộc chương **Học bán giám sát** trong module **AI_MACHINE_LEARNING**. Học bán giám sát kết hợp một lượng nhỏ nhãn đáng tin cậy với nhiều dữ liệu chưa nhãn để cải thiện mô hình. Co-training là một phương pháp đa góc nhìn (multi-view): hai learner khai thác hai nhóm đặc trưng bổ sung và trao đổi những nhãn giả mà mỗi bên dự đoán tự tin.

## 1. Bài toán và động lực của Co-training

Giả sử ta có:

- Tập dữ liệu đã gán nhãn \(L=\{(x_i,y_i)\}\), có kích thước nhỏ.
- Tập dữ liệu chưa gán nhãn \(U=\{x_j\}\), có kích thước lớn hơn.
- Mỗi đối tượng x được biểu diễn qua hai góc nhìn:

\[
x=(x^{(1)},x^{(2)}).
\]

Ví dụ, một trang web có thể có nội dung văn bản và thông tin liên kết từ các trang khác trỏ đến nó. Một sản phẩm có thể có ảnh và mô tả/thuộc tính dạng văn bản. Cả hai view đều nói về cùng một đối tượng và cùng một nhãn cần dự đoán.

Co-training huấn luyện:

- Learner \(h_1\) chỉ dùng view \(x^{(1)}\).
- Learner \(h_2\) chỉ dùng view \(x^{(2)}\).

Sau khi học từ L, hai learner dự đoán nhãn cho U. Những mẫu mà một learner dự đoán với độ tin cậy đủ cao được chọn làm pseudo-labeled examples để bổ sung vào dữ liệu huấn luyện của learner còn lại.

Ý tưởng là hai góc nhìn có thể bổ sung thông tin cho nhau. Một learner có thể nhận ra mẫu mà learner kia chưa chắc chắn; khi pseudo-label đủ chính xác, learner còn lại có thêm ví dụ để mở rộng ranh giới quyết định.

### 1.1. Ví dụ phân loại trang web

Mục tiêu là phân loại một trang web vào các chủ đề như thể thao, giáo dục hoặc công nghệ.

| View | Đặc trưng ví dụ | Tín hiệu |
| --- | --- | --- |
| View 1: nội dung trang | Tiêu đề, đoạn văn, từ khóa, embedding văn bản | Trang đang nói về chủ đề gì? |
| View 2: ngữ cảnh liên kết | Anchor text, tiêu đề trang liên kết, miền nguồn, cấu trúc liên kết | Những trang khác mô tả hoặc liên kết đến trang này như thế nào? |

Hai view mô tả cùng một trang nhưng thu thập tín hiệu theo hai cách khác nhau. Nếu view nội dung chưa đủ rõ, ngữ cảnh liên kết có thể hỗ trợ; nếu liên kết ít, văn bản của trang vẫn có thể hữu ích.

### 1.2. Ví dụ phân loại sản phẩm

| View | Đặc trưng ví dụ |
| --- | --- |
| View ảnh | Embedding ảnh, màu sắc, hình dáng, đối tượng trong ảnh |
| View văn bản | Tên sản phẩm, mô tả, thông số, danh mục |

Một sản phẩm mới chưa có lượt mua vẫn có thể được phân loại từ ảnh và mô tả. Hai view phải được căn chỉnh theo cùng product ID và cùng nhãn mục tiêu.

## 2. Hai góc nhìn đặc trưng cần đáp ứng điều gì?

Co-training không đơn giản là chia ngẫu nhiên một ma trận đặc trưng thành hai nửa. Hai view cần có cấu trúc và chất lượng phù hợp với giả định của phương pháp.

### 2.1. Tính đầy đủ (sufficiency)

Mỗi view nên chứa đủ thông tin để có thể học một bộ phân loại có năng lực dự đoán hữu ích:

\[
P(Y\mid X^{(1)}) \quad \text{và} \quad P(Y\mid X^{(2)})
\]

đều cần chứa tín hiệu về nhãn Y.

Nói cách khác, nếu chỉ nhìn view 1 hoặc chỉ nhìn view 2, learner vẫn có thể học được một quy tắc dự đoán tốt hơn đoán ngẫu nhiên. Không nhất thiết hai view phải mạnh ngang nhau, nhưng một view gần như không có thông tin sẽ khó tạo pseudo-label đáng tin.

Ví dụ:

- Với phân loại trang web, nội dung trang có thể đủ thông tin; liên kết cũng có thể cung cấp tín hiệu chủ đề.
- Nếu view 2 chỉ chứa ID ngẫu nhiên không liên quan nhãn, view này không đủ thông tin.
- Nếu view ảnh bị lỗi phần lớn hoặc ảnh không thể hiện đối tượng, learner từ ảnh có thể yếu và gây hại khi trao đổi nhãn.

### 2.2. Độc lập có điều kiện (conditional independence)

Giả định lý tưởng là hai view độc lập có điều kiện theo nhãn:

\[
\boxed{
P(X^{(1)},X^{(2)}\mid Y)
=P(X^{(1)}\mid Y)P(X^{(2)}\mid Y).
}
\]

Điều này có nghĩa khi đã biết lớp Y, quan sát view 1 không cung cấp thêm thông tin thống kê về view 2 trong mô hình lý tưởng.

Vì sao giả định này hữu ích? Nếu hai learner mắc lỗi theo những cách khác nhau, một learner có thể bổ sung ví dụ đúng mà learner còn lại chưa học được. Nếu cả hai view gần như lặp lại cùng một tín hiệu và cùng mắc lỗi, trao đổi pseudo-label có thể chỉ khuếch đại sai lầm chung.

Trong dữ liệu thật, độc lập có điều kiện tuyệt đối hiếm khi đạt được. Mục tiêu thực tế là xây dựng các view có tính bổ sung và lỗi không quá tương quan.

### 2.3. Hai view phải mô tả cùng một đối tượng

Mỗi dòng của view 1 phải ghép đúng với dòng tương ứng ở view 2:

\[
(x_i^{(1)},x_i^{(2)},y_i)
\]

Nếu ghép sai ID, hai learner sẽ trao đổi nhãn cho những đối tượng khác nhau. Điều này làm hỏng dữ liệu huấn luyện mà có thể khó phát hiện qua code.

Cần kiểm tra:

- ID và thứ tự mẫu giữa hai view.
- Cùng định nghĩa nhãn và cùng thời điểm quan sát.
- Quy tắc xử lý mẫu thiếu một view.
- Không có feature rò rỉ trực tiếp nhãn hoặc tương lai.

### 2.4. Tính bổ sung quan trọng hơn việc chia đều số cột

Hai view không cần có cùng số lượng đặc trưng. Một view có thể gồm hàng nghìn chiều embedding văn bản, view còn lại chỉ có vài chục thuộc tính cấu trúc. Điều quan trọng là mỗi view có tín hiệu dự đoán riêng và bổ sung cho nhau.

Nếu một view chỉ là bản sao hoặc phép biến đổi gần như tương đương của view kia, Co-training có thể không đem lại nhiều lợi ích so với Self-training.

## 3. Quy trình Co-training

Một quy trình cơ bản gồm các bước:

1. Tách dữ liệu thành tập labeled L và unlabeled U; giữ một validation/test có nhãn riêng để đánh giá.
2. Chia đặc trưng của mỗi đối tượng thành view 1 và view 2.
3. Huấn luyện learner \(h_1\) trên view 1 của L.
4. Huấn luyện learner \(h_2\) trên view 2 của L.
5. Cả hai learner dự đoán xác suất/lớp cho các mẫu trong U.
6. Mỗi learner chọn một số mẫu có confidence cao theo từng lớp.
7. Learner 1 gửi pseudo-label của mình cho learner 2; learner 2 gửi pseudo-label cho learner 1.
8. Bổ sung các mẫu được chấp nhận vào tập huấn luyện tương ứng và loại chúng khỏi pool chưa nhãn.
9. Huấn luyện lại, lặp đến khi hết ứng viên, đạt số vòng tối đa hoặc tiêu chí dừng.
10. Đánh giá mô hình cuối trên dữ liệu test độc lập.

### 3.1. Trao đổi nhãn theo hướng chéo

Điểm cốt lõi là nhãn giả do một learner tạo ra được dùng để huấn luyện learner còn lại:

```text
Learner 1 (view 1) -- nhãn giả --> tập huấn luyện Learner 2 (view 2)
Learner 2 (view 2) -- nhãn giả --> tập huấn luyện Learner 1 (view 1)
Hai learner huấn luyện lại và tiếp tục trao đổi trên pool còn lại.
```

Nếu learner 1 tự thêm pseudo-label của chính nó vào tập train của learner 1, quy trình đó gần với self-training. Co-training nhấn mạnh sự trao đổi chéo giữa các view.

### 3.2. Pseudo-label theo từng lớp

Nếu chỉ chọn những dự đoán tự tin nhất trên toàn bộ pool, lớp phổ biến có thể chiếm gần hết số mẫu được chọn. Có thể giới hạn số mẫu mỗi lớp:

- Chọn tối đa k mẫu lớp A có confidence cao nhất.
- Chọn tối đa k mẫu lớp B có confidence cao nhất.
- Tiếp tục tương tự với các lớp khác.

Cách chọn cân bằng giúp tránh việc learner chỉ bổ sung nhãn cho lớp đang chiếm ưu thế. Tuy nhiên, không nên ép số mẫu bằng nhau nếu phân phối lớp thực tế rất lệch; cần chọn chính sách dựa trên prior và mục tiêu bài toán.

### 3.3. Điều kiện dừng

Có thể dừng khi:

- Không còn mẫu nào vượt ngưỡng confidence.
- Không có pseudo-label mới được chấp nhận.
- Đạt số vòng lặp tối đa.
- Validation metric không cải thiện sau một số vòng.
- Tỷ lệ bất đồng tăng bất thường hoặc tỷ lệ pseudo-label sai trên tập audit độc lập tăng.

Không nên tiếp tục chỉ vì còn mẫu chưa nhãn. Pseudo-label kém chất lượng có thể làm mô hình xấu đi.

## 4. Confidence và chọn pseudo-label

### 4.1. Confidence từ xác suất dự đoán

Với bộ phân loại xác suất, confidence có thể lấy bằng xác suất lớn nhất:

\[
c(x)=\max_{k\in\{1,\ldots,K\}}P(Y=k\mid x).
\]

Chọn mẫu nếu:

\[
c(x)\ge \tau
\]

với \(\tau\) là ngưỡng confidence.

Ví dụ, nếu xác suất dự đoán là [0,04; 0,92; 0,04], learner dự đoán lớp thứ hai với confidence 0,92. Nếu \(\tau=0,90\), mẫu có thể được chọn.

### 4.2. Margin giữa hai lớp cao nhất

Một cách khác là xét chênh lệch giữa xác suất cao nhất và cao thứ hai:

\[
m(x)=P_{(1)}(Y\mid x)-P_{(2)}(Y\mid x).
\]

Margin lớn cho biết mô hình phân biệt rõ lớp đứng đầu với lớp kế tiếp. Có thể yêu cầu đồng thời confidence và margin đạt ngưỡng để giảm các trường hợp xác suất cao nhưng hai lớp cạnh tranh sát nhau.

### 4.3. Xác suất chưa chắc đã được hiệu chuẩn

Confidence 0,95 không tự động có nghĩa 95% dự đoán đó đúng. Mô hình có thể quá tự tin hoặc thiếu tự tin. Cần đánh giá calibration trên validation có nhãn, ví dụ bằng reliability diagram hoặc Expected Calibration Error (ECE), và cân nhắc Platt scaling/isotonic calibration nếu phù hợp.

Việc hiệu chuẩn cũng phải tránh leakage: calibrator chỉ được fit trên dữ liệu validation/calibration được tách đúng cách, không dùng test.

### 4.4. Ngưỡng và số lượng chọn

Ngưỡng quá thấp:

- Nhiều pseudo-label được thêm nhanh.
- Tỷ lệ nhãn sai có thể cao.
- Lỗi ban đầu dễ lan truyền qua các vòng.

Ngưỡng quá cao:

- Pseudo-label có thể chính xác hơn.
- Số mẫu được thêm ít, tiến trình học chậm.
- Một số lớp khó dự đoán có thể gần như không được bổ sung.

Nên bắt đầu thận trọng, theo dõi chất lượng và số lượng mẫu được chọn theo lớp. Có thể giảm ngưỡng dần nếu validation và kiểm tra pseudo-label cho thấy quy trình ổn định, nhưng không nên giảm chỉ để tăng số mẫu.

## 5. Xử lý khi hai learner bất đồng

Hai learner có thể dự đoán khác lớp cho cùng một mẫu chưa nhãn. Không nên tự động coi một bên luôn đúng.

Một số chính sách:

| Chính sách | Cách làm | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| Chỉ nhận khi đồng thuận | Hai learner dự đoán cùng lớp và đủ confidence | Precision pseudo-label thường cao hơn | Có thể bỏ qua nhiều mẫu hữu ích |
| Trao đổi độc lập | Mỗi learner gửi nhãn của mình cho learner kia | Giữ đúng cơ chế co-training | Mẫu có thể vào một tập train với nhãn khác tập còn lại |
| Chọn bên tự tin hơn | Nhận dự đoán có confidence cao hơn rõ rệt | Tăng độ bao phủ | Confidence không hiệu chuẩn có thể gây sai |
| Đưa vào vùng cần xem xét | Không tự gán nhãn, chờ nhãn thủ công hoặc vòng sau | Tránh lan truyền lỗi | Tốn chi phí gán nhãn |

Trong triển khai thận trọng, có thể:

1. Chấp nhận dự đoán một phía nếu confidence rất cao và view đó đã được kiểm chứng.
2. Nếu cả hai phía dự đoán cùng lớp, tăng độ tin cậy cho mẫu.
3. Nếu dự đoán khác lớp, tạm giữ mẫu trong pool hoặc chuyển sang hàng đợi gán nhãn.
4. Theo dõi tỷ lệ bất đồng theo lớp và theo nguồn dữ liệu.

Chính sách cụ thể phải được cố định trước khi đánh giá test. Không điều chỉnh dựa trên nhãn test.

## 6. Thiết kế hai view trong thực tế

### 6.1. Các ví dụ phù hợp

| Bài toán | View 1 | View 2 |
| --- | --- | --- |
| Phân loại trang web | Nội dung trang, tiêu đề, embedding văn bản | Anchor text và ngữ cảnh liên kết |
| Phân loại sản phẩm | Ảnh sản phẩm và embedding thị giác | Tên, mô tả, thuộc tính dạng bảng |
| Phân loại tài liệu | Nội dung thân bài | Metadata cấu trúc có ý nghĩa như loại tài liệu hoặc nguồn |
| Nhận dạng đối tượng đa cảm biến | Tín hiệu camera | Tín hiệu cảm biến khác như radar hoặc âm thanh |
| Phân loại bài báo | Văn bản bài viết | Thông tin trích dẫn/liên kết và ngữ cảnh xuất bản |

Các ví dụ này chỉ phù hợp nếu cả hai view thực sự chứa thông tin về nhãn và được căn chỉnh đúng theo đối tượng.

### 6.2. Các cách chia view kém

- Chia ngẫu nhiên các cột thành hai nhóm mà không kiểm tra ý nghĩa.
- Tạo view 2 chỉ từ các bản sao hoặc biến đổi tuyến tính gần như trùng view 1.
- Một view chứa gần như toàn bộ tín hiệu nhãn, view còn lại chỉ chứa nhiễu.
- Dùng feature có sẵn sau thời điểm dự đoán trong một view.
- Đưa nhãn hoặc proxy trực tiếp của nhãn vào một view.
- Hai view dùng các quy tắc lọc dữ liệu khác nhau khiến ID không còn khớp.

### 6.3. Đo tính bổ sung của hai view

Không có một phép đo duy nhất chứng minh hai view thỏa giả định lý thuyết. Có thể kiểm tra thực nghiệm:

1. Huấn luyện baseline riêng cho từng view trên cùng tập labeled.
2. So sánh metric của từng view với baseline đơn giản.
3. Phân tích các trường hợp hai learner bất đồng.
4. So sánh tập lỗi của hai learner; lỗi ít trùng lặp là dấu hiệu bổ sung.
5. Kiểm tra tương quan giữa xác suất/lỗi sau khi điều kiện hóa theo lớp nếu đủ dữ liệu.
6. Thử ablation: bỏ từng view hoặc thay view để xem Co-training có thực sự cần hai nguồn thông tin.

Nếu view 1 có F1 cao còn view 2 gần mức ngẫu nhiên, Co-training có thể không hiệu quả. Nếu hai view đều mạnh nhưng lỗi gần như giống hệt, lợi ích trao đổi cũng có thể nhỏ.

## 7. Co-training khác Self-training như thế nào?

| Tiêu chí | Self-training | Co-training |
| --- | --- | --- |
| Số learner | Một learner chính | Ít nhất hai learner |
| Góc nhìn | Thường một biểu diễn đặc trưng | Hai view riêng biệt |
| Nguồn pseudo-label | Mô hình tự dự đoán | Learner này gửi nhãn cho learner kia |
| Giả định trọng tâm | Mẫu tự tin có thể mở rộng dữ liệu train | Hai view đủ thông tin và bổ sung, lý tưởng độc lập có điều kiện |
| Rủi ro | Mô hình tự củng cố lỗi của mình | Hai learner có thể củng cố lỗi chung hoặc truyền lỗi qua view |

Co-training có thể xem là một dạng multi-view semi-supervised learning. Self-training không yêu cầu chia đặc trưng thành hai view độc lập.

### 7.1. Khi nào chọn phương pháp nào?

- Chỉ có một nguồn đặc trưng đáng tin cậy: cân nhắc self-training.
- Có hai nguồn dữ liệu bổ sung, mỗi nguồn đủ sức dự đoán: cân nhắc Co-training.
- Có nhiều view hoặc modality: có thể cân nhắc multi-view learning tổng quát hơn.
- Không view nào đủ tín hiệu và nhãn quá ít: có thể cần active learning, representation learning hoặc bổ sung dữ liệu gán nhãn.

## 8. Cài đặt Co-training bằng scikit-learn

Ví dụ sau minh họa Co-training cho phân loại nhị phân hoặc đa lớp với hai ma trận đặc trưng đã căn chỉnh theo cùng thứ tự mẫu. Mỗi learner dùng LogisticRegression và cần hỗ trợ predict_proba.

Quy ước trong ví dụ:

- X_view_a[i] và X_view_b[i] mô tả cùng một đối tượng i.
- labeled_idx là chỉ số các mẫu đã có nhãn.
- y_labeled có cùng thứ tự với labeled_idx.
- unlabeled_idx là pool chưa nhãn, không chứa mẫu validation/test.
- Learner A gửi pseudo-label cho tập train của learner B và ngược lại.
- Nếu hai learner cùng chọn một mẫu nhưng dự đoán khác lớp, mẫu đó chưa được chấp nhận.

### 8.1. Hàm chọn pseudo-label

```python
import numpy as np
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression


def propose_pseudo_labels(
    model,
    X_view,
    pool_indices,
    threshold=0.90,
    max_per_class=10,
):
    """Trả về {sample_index: (predicted_label, confidence)}."""
    if len(pool_indices) == 0:
        return {}

    probabilities = model.predict_proba(X_view[pool_indices])
    best_positions = probabilities.argmax(axis=1)
    predicted_labels = model.classes_[best_positions]
    confidence = probabilities[
        np.arange(len(pool_indices)),
        best_positions,
    ]

    proposals = {}
    for label in model.classes_:
        positions = np.flatnonzero(
            (predicted_labels == label)
            & (confidence >= threshold)
        )
        positions = positions[
            np.argsort(confidence[positions])[::-1]
        ][:max_per_class]

        for position in positions:
            sample_index = int(pool_indices[position])
            proposals[sample_index] = (
                predicted_labels[position],
                float(confidence[position]),
            )

    return proposals
```

Hàm giới hạn số mẫu được chọn cho mỗi lớp để một lớp không chiếm toàn bộ pseudo-label trong một vòng. Confidence ở đây là xác suất lớn nhất do mô hình trả về; cần kiểm tra calibration trước khi xem ngưỡng 0,90 là đáng tin.

### 8.2. Vòng lặp trao đổi nhãn

```python
def co_train(
    X_view_a,
    X_view_b,
    y_labeled,
    labeled_idx,
    unlabeled_idx,
    base_estimator=None,
    threshold=0.90,
    max_per_class=10,
    max_iter=10,
):
    if X_view_a.shape[0] != X_view_b.shape[0]:
        raise ValueError("Hai view phải có cùng số mẫu và cùng thứ tự.")
    labeled_idx = np.asarray(labeled_idx, dtype=int)
    unlabeled_idx = np.asarray(unlabeled_idx, dtype=int)
    y_labeled = np.asarray(y_labeled).ravel()

    if len(y_labeled) != len(labeled_idx):
        raise ValueError("y_labeled phải khớp với labeled_idx.")
    if len(np.unique(labeled_idx)) != len(labeled_idx):
        raise ValueError("labeled_idx không được chứa chỉ số trùng.")
    if len(np.unique(unlabeled_idx)) != len(unlabeled_idx):
        raise ValueError("unlabeled_idx không được chứa chỉ số trùng.")
    if np.intersect1d(labeled_idx, unlabeled_idx).size:
        raise ValueError("Labeled và unlabeled indices phải tách biệt.")
    n_samples = X_view_a.shape[0]
    if (
        np.any(labeled_idx < 0)
        or np.any(unlabeled_idx < 0)
        or np.any(labeled_idx >= n_samples)
        or np.any(unlabeled_idx >= n_samples)
    ):
        raise ValueError("Chỉ số mẫu nằm ngoài phạm vi hai view.")
    if np.unique(y_labeled).size < 2:
        raise ValueError("Labeled seed cần có ít nhất hai lớp.")
    if not 0.0 < threshold <= 1.0:
        raise ValueError("threshold phải nằm trong (0, 1].")
    if max_per_class <= 0 or max_iter <= 0:
        raise ValueError("max_per_class và max_iter phải dương.")

    if base_estimator is None:
        base_estimator = LogisticRegression(max_iter=1000)

    # Mỗi learner bắt đầu từ cùng các ID đã gán nhãn,
    # nhưng dùng một ma trận đặc trưng riêng.
    train_idx_a = labeled_idx.copy()
    train_idx_b = labeled_idx.copy()
    train_y_a = y_labeled.copy()
    train_y_b = y_labeled.copy()
    pool = unlabeled_idx.copy()

    history = []

    for iteration in range(max_iter):
        model_a = clone(base_estimator)
        model_b = clone(base_estimator)

        model_a.fit(X_view_a[train_idx_a], train_y_a)
        model_b.fit(X_view_b[train_idx_b], train_y_b)

        # A đề xuất nhãn để bổ sung cho learner B.
        proposals_a = propose_pseudo_labels(
            model_a,
            X_view_a,
            pool,
            threshold=threshold,
            max_per_class=max_per_class,
        )

        # B đề xuất nhãn để bổ sung cho learner A.
        proposals_b = propose_pseudo_labels(
            model_b,
            X_view_b,
            pool,
            threshold=threshold,
            max_per_class=max_per_class,
        )

        add_to_a_idx, add_to_a_y = [], []
        add_to_b_idx, add_to_b_y = [], []
        accepted = set()
        conflicts = 0

        for sample_idx in sorted(set(proposals_a) | set(proposals_b)):
            from_a = proposals_a.get(sample_idx)
            from_b = proposals_b.get(sample_idx)

            # Nếu hai view bất đồng, giữ mẫu trong pool để xem xét sau.
            if (
                from_a is not None
                and from_b is not None
                and from_a[0] != from_b[0]
            ):
                conflicts += 1
                continue

            # Nhãn từ A được chuyển sang tập train của B.
            if from_a is not None:
                add_to_b_idx.append(sample_idx)
                add_to_b_y.append(from_a[0])

            # Nhãn từ B được chuyển sang tập train của A.
            if from_b is not None:
                add_to_a_idx.append(sample_idx)
                add_to_a_y.append(from_b[0])

            accepted.add(sample_idx)

        if not accepted:
            history.append({
                "iteration": iteration + 1,
                "accepted": 0,
                "conflicts": conflicts,
            })
            break

        if add_to_a_idx:
            train_idx_a = np.concatenate(
                [train_idx_a, np.asarray(add_to_a_idx, dtype=int)]
            )
            train_y_a = np.concatenate(
                [train_y_a, np.asarray(add_to_a_y)]
            )

        if add_to_b_idx:
            train_idx_b = np.concatenate(
                [train_idx_b, np.asarray(add_to_b_idx, dtype=int)]
            )
            train_y_b = np.concatenate(
                [train_y_b, np.asarray(add_to_b_y)]
            )

        pool = np.asarray(
            [idx for idx in pool if idx not in accepted],
            dtype=int,
        )

        history.append({
            "iteration": iteration + 1,
            "accepted": len(accepted),
            "added_to_a": len(add_to_a_idx),
            "added_to_b": len(add_to_b_idx),
            "conflicts": conflicts,
            "remaining_unlabeled": len(pool),
        })

    # Fit lại để mô hình trả về có cả pseudo-label ở vòng cuối.
    final_a = clone(base_estimator).fit(
        X_view_a[train_idx_a],
        train_y_a,
    )
    final_b = clone(base_estimator).fit(
        X_view_b[train_idx_b],
        train_y_b,
    )

    return final_a, final_b, history, pool
```

Đoạn code dùng chính sách bảo thủ: mẫu chỉ được đưa vào learner nhận nhãn từ view còn lại; nếu cả hai learner chọn cùng mẫu nhưng bất đồng lớp thì giữ mẫu trong pool và bỏ qua ở vòng hiện tại. Nếu cùng dự đoán một lớp, mỗi learner nhận nhãn từ learner kia. Mẫu đã được chấp nhận sẽ rời pool để tránh được thêm lặp lại. Labeled seed cần có ví dụ của mọi lớp cần dự đoán; nếu thiếu một lớp, learner không thể học lớp đó từ đầu.

### 8.3. Gọi hàm và đánh giá

```python
from sklearn.metrics import classification_report

# X_view_a, X_view_b: NumPy arrays, cùng số dòng và cùng thứ tự.
# labeled_idx: chỉ số các mẫu train đã có nhãn.
# y_labeled: nhãn tương ứng với labeled_idx.
# unlabeled_idx: các mẫu train chưa có nhãn.
# test_idx và y_test được giữ riêng, không đưa vào unlabeled_idx.

model_a, model_b, history, remaining_pool = co_train(
    X_view_a=X_view_a,
    X_view_b=X_view_b,
    y_labeled=y_labeled,
    labeled_idx=labeled_idx,
    unlabeled_idx=unlabeled_idx,
    threshold=0.90,
    max_per_class=10,
    max_iter=10,
)

prob_a = model_a.predict_proba(X_view_a[test_idx])
prob_b = model_b.predict_proba(X_view_b[test_idx])

# Ví dụ kết hợp xác suất khi hai model có cùng thứ tự classes_.
if np.array_equal(model_a.classes_, model_b.classes_):
    mean_probabilities = (prob_a + prob_b) / 2
    predictions = model_a.classes_[mean_probabilities.argmax(axis=1)]
    print(classification_report(y_test, predictions))
else:
    raise ValueError("Hai learner không có cùng tập/thứ tự lớp.")

print("Training history:", history)
print("Unlabeled samples remaining:", len(remaining_pool))
```

Đây là skeleton minh họa cho dữ liệu đã được chuẩn bị sẵn. Cần tạo hai view từ cùng tập đối tượng, chỉ đưa nhãn của labeled train vào y_labeled, và giữ validation/test bên ngoài vòng pseudo-labeling. Nếu hai learner có xác suất chưa hiệu chuẩn hoặc khác chất lượng, trung bình xác suất không nhất thiết là cách kết hợp tốt nhất; có thể chọn learner hoặc trọng số kết hợp bằng validation.

LogisticRegression yêu cầu feature đã được xử lý phù hợp và có thể nhận ma trận dense hoặc sparse. Nếu hai view có thang đo khác nhau, hãy đặt scaler trong pipeline riêng cho từng learner và fit scaler chỉ trên labeled/pseudo-labeled training data của learner đó. Với dữ liệu sparse, dùng phép biến đổi không phá tính thưa như phù hợp. Không fit scaler trên test hoặc dùng nhãn test để điều chỉnh ngưỡng.

## 9. Đánh giá Co-training

Đánh giá cần trả lời hai câu hỏi riêng:

1. Co-training có cải thiện chất lượng dự đoán trên dữ liệu chưa thấy không?
2. Pseudo-label được thêm vào có đủ chính xác để không làm suy giảm mô hình không?

### 9.1. Thiết kế tập dữ liệu

Một thiết kế cơ bản:

- **Labeled train:** một phần nhỏ dữ liệu có nhãn để khởi tạo hai learner.
- **Unlabeled train pool:** dữ liệu không nhãn mà Co-training được phép sử dụng.
- **Validation:** dữ liệu có nhãn riêng để chọn threshold, số vòng và cách kết hợp hai learner.
- **Test:** dữ liệu có nhãn giữ kín đến bước đánh giá cuối.

Không đưa nhãn validation/test vào pool. Nếu mô phỏng transductive learning, feature của các mẫu test có thể được phép quan sát theo thiết kế bài toán, nhưng nhãn test vẫn phải được giữ kín và điều kiện này phải được nêu rõ. Với inductive evaluation, cả feature test cũng nằm ngoài quá trình học.

### 9.2. Baseline cần so sánh

Nên so sánh ít nhất:

1. Learner chỉ dùng labeled data trên view 1.
2. Learner chỉ dùng labeled data trên view 2.
3. Một learner dùng hợp nhất hai view nếu phù hợp.
4. Self-training trên từng view.
5. Co-training với hai learner trao đổi pseudo-label.

Tất cả baseline phải dùng cùng split, cùng ngân sách dữ liệu nhãn và quy tắc tuning tương đương. Nếu Co-training không vượt baseline, cần xem lại chất lượng view, ngưỡng confidence và lỗi pseudo-label.

### 9.3. Metric dự đoán

| Metric | Mục đích | Lưu ý |
| --- | --- | --- |
| Precision | Tỷ lệ dự đoán dương đúng | Quan trọng khi false positive tốn kém |
| Recall | Tỷ lệ mẫu dương được tìm thấy | Quan trọng khi bỏ sót lớp dương tốn kém |
| F1 | Cân bằng precision và recall | Không phản ánh mọi chi phí lỗi |
| ROC-AUC | Khả năng xếp hạng dương cao hơn âm | Có thể lạc quan khi lớp dương rất hiếm |
| PR-AUC | Precision-recall trên các ngưỡng | Hữu ích với lớp hiếm |
| Log loss | Chất lượng xác suất dự đoán | Nhạy với xác suất sai nhưng quá tự tin |
| Brier score | Sai số bình phương của xác suất | Hữu ích để đánh giá calibration |

Chọn metric theo mục tiêu nghiệp vụ và phân phối lớp. Không chỉ báo accuracy khi dữ liệu mất cân bằng.

### 9.4. Theo dõi chất lượng pseudo-label

Trong mỗi vòng, nên ghi:

- Số mẫu được chọn từ mỗi learner.
- Số mẫu thêm vào từng tập train.
- Số lượng theo lớp.
- Confidence trung bình và phân phối confidence.
- Tỷ lệ hai learner bất đồng.
- Số mẫu còn lại trong unlabeled pool.
- Validation metric sau mỗi vòng.

Nếu có một tập audit nhỏ được gán nhãn nhưng không đưa vào quá trình huấn luyện, có thể đo pseudo-label precision/recall trên tập audit đó. Không dùng nhãn của unlabeled pool để điều chỉnh mô hình trong khi vẫn gọi đó là dữ liệu chưa nhãn.

### 9.5. Learning curve theo lượng nhãn

Thử nhiều kích thước labeled seed, ví dụ 5%, 10%, 20% và 40%, rồi so sánh:

- Supervised-only.
- Self-training.
- Co-training.

Nếu Co-training chỉ cải thiện khi có một lượng nhãn nhất định, cần nêu rõ vùng dữ liệu mà phương pháp có lợi. Không nên chỉ báo kết quả ở một tỷ lệ labeled duy nhất.

## 10. Rủi ro và cách giảm lỗi tự củng cố

### 10.1. Một view yếu

Nếu learner từ view yếu tạo pseudo-label sai, các nhãn sai sẽ được chuyển sang learner mạnh và làm giảm hiệu năng. Cần kiểm tra baseline từng view trước khi bật Co-training.

### 10.2. Hai view có lỗi tương quan

Nếu hai view chứa cùng tín hiệu hoặc cùng bị ảnh hưởng bởi bias, chúng có thể đồng thuận nhưng vẫn sai. Đồng thuận không thay thế ground truth.

### 10.3. Confirmation bias

Khi learner nhận nhiều pseudo-label sai, ranh giới quyết định có thể lệch; các vòng tiếp theo lại chọn thêm mẫu theo ranh giới sai đó. Có thể giảm rủi ro bằng:

- Ngưỡng confidence thận trọng.
- Giới hạn số pseudo-label mỗi lớp mỗi vòng.
- Kiểm tra validation sau mỗi vòng.
- Giữ một tập labeled seed đáng tin cậy.
- Không cho pseudo-label thay thế nhãn gốc.
- Loại hoặc hạ trọng số pseudo-label có độ tin cậy thấp.

### 10.4. Class imbalance

Lớp phổ biến thường có nhiều dự đoán tự tin hơn, khiến unlabeled pool được bổ sung lệch về lớp đó. Cần theo dõi số lượng pseudo-label theo lớp và điều chỉnh quota/threshold phù hợp. Không ép quota bằng nhau nếu prior thực tế không cân bằng.

### 10.5. Distribution shift

Nếu dữ liệu chưa nhãn có phân phối khác tập labeled, mô hình có thể tự tin trên những vùng ngoài miền. Cần kiểm tra drift, nguồn thu thập, thời gian và nhóm đối tượng; không nên mặc định unlabeled data luôn cùng phân phối.

### 10.6. View thiếu hoặc sai

Nếu một view bị thiếu, sai định dạng hoặc không đồng bộ theo thời gian, learner từ view đó có thể dự đoán không đáng tin. Cần có quy tắc xử lý missing view, kiểm tra chất lượng ingest và có thể không dùng mẫu đó để trao đổi pseudo-label.

## 11. Các biến thể và phương pháp liên quan

### 11.1. Multi-view learning

Multi-view learning là nhóm phương pháp khai thác nhiều biểu diễn của cùng một đối tượng. Co-training là một chiến lược cụ thể dùng nhiều learner và pseudo-label exchange. Các phương pháp khác có thể kết hợp representation, agreement regularization hoặc latent shared space mà không dùng đúng vòng lặp Co-training cổ điển.

### 11.2. Tri-training

Tri-training dùng ba learner. Một mẫu có thể được gán pseudo-label khi hai learner đồng thuận và learner còn lại học từ nhãn đó. Cơ chế này thay đổi cách đánh giá độ tin cậy và không nhất thiết cần chia thành hai view độc lập như Co-training cổ điển.

### 11.3. Co-regularization

Co-regularization huấn luyện các learner trên các view khác nhau và khuyến khích dự đoán của chúng nhất quán trên dữ liệu chưa nhãn. Thay vì chỉ trao đổi nhãn rời rạc, phương pháp dùng một thành phần regularization để giảm bất đồng.

### 11.4. Co-training với nhiều hơn hai view

Khi có nhiều modality, có thể dùng nhiều learner hoặc nhóm view. Cần xác định:

- View nào đủ thông tin?
- View nào đáng tin với từng nhóm dữ liệu?
- Cách tổng hợp pseudo-label khi có nhiều dự đoán.
- Cách xử lý view bị thiếu và bất đồng.

Thêm nhiều view không tự động làm mô hình tốt hơn; các view có thể yếu, trùng lặp hoặc có chất lượng không đồng đều.

## 12. Quy trình thực hành đề xuất

1. **Xác định nhãn và đơn vị mẫu:** mọi view phải cùng mô tả một đối tượng tại cùng thời điểm.
2. **Thiết kế hai view:** dựa trên nguồn dữ liệu và kiến thức miền, không chia cột tùy tiện.
3. **Kiểm tra baseline từng view:** mỗi learner cần có tín hiệu dự đoán hữu ích.
4. **Kiểm tra tính bổ sung:** phân tích lỗi, độ bất đồng và tương quan giữa các view.
5. **Chia dữ liệu:** labeled train, unlabeled pool, validation và test tách biệt.
6. **Huấn luyện ban đầu:** fit learner riêng cho từng view trên cùng labeled seed.
7. **Chọn pseudo-label:** dùng confidence/margin, quota theo lớp và chính sách bất đồng đã định trước.
8. **Trao đổi chéo:** nhãn từ learner 1 bổ sung learner 2 và ngược lại.
9. **Theo dõi vòng lặp:** số lượng, phân phối lớp, confidence, bất đồng và validation metric.
10. **Dừng đúng lúc:** khi không còn mẫu phù hợp, hết ngân sách hoặc validation không cải thiện.
11. **Đánh giá cuối:** so sánh với supervised-only và self-training trên test độc lập.
12. **Kiểm tra vận hành:** theo dõi drift, chất lượng view và độ ổn định pseudo-label sau triển khai.

## 13. Bài tập thực hành và tự đối chiếu

### Bài 1 — Đánh giá hai view

Bạn cần phân loại bài viết thành các chủ đề. Nhóm đề xuất:

- View 1: tiêu đề, nội dung và embedding văn bản.
- View 2: màu nền trang, kích thước banner và ID ngẫu nhiên của tác giả.

1. View nào có khả năng mang tín hiệu nhãn?
2. Vì sao view 2 có thể không đủ thông tin?
3. Đề xuất một view khác có tính bổ sung.

### Bài 2 — Phân biệt Co-training và Self-training

Một hệ thống có một mô hình LogisticRegression. Mô hình dự đoán nhãn cho dữ liệu chưa nhãn, chọn các mẫu confidence trên 0,95 rồi thêm vào chính tập train của nó.

1. Đây là Co-training hay Self-training?
2. Cần thay đổi gì để triển khai Co-training?
3. Vai trò của hai view là gì?

### Bài 3 — Đọc confidence

Hai learner dự đoán cho ba mẫu:

| Mẫu | Learner 1 | Learner 2 |
| --- | --- | --- |
| A | Lớp 0: 0,96 | Lớp 0: 0,91 |
| B | Lớp 1: 0,94 | Lớp 0: 0,93 |
| C | Lớp 1: 0,82 | Lớp 1: 0,79 |

Với threshold=0,90:

1. Mẫu nào được cả hai learner chọn?
2. Mẫu nào bất đồng và nên được xử lý thế nào?
3. Mẫu nào chưa đủ confidence?
4. Vì sao đồng thuận ở mẫu A vẫn chưa chứng minh nhãn chắc chắn đúng?

### Bài 4 — Thiết kế pseudo-label quota

Pool chưa nhãn có phân phối lớp lệch. Learner dự đoán lớp A tự tin trên 1.000 mẫu và lớp B tự tin trên 40 mẫu.

Đề xuất cách chọn pseudo-label mỗi vòng. Nêu lợi ích và rủi ro của quota bằng nhau, quota theo prior và threshold riêng từng lớp.

### Bài 5 — Đánh giá Co-training

Bạn có 2.000 mẫu đã gán nhãn và 20.000 mẫu chưa nhãn. Hãy thiết kế:

1. Labeled train, unlabeled pool, validation và test.
2. Baseline cần so sánh.
3. Metric dự đoán và chỉ số theo dõi pseudo-label.
4. Cách kiểm tra Co-training có thực sự tốt hơn Self-training.

### Bài 6 — Phát hiện lỗi tự củng cố

Sau năm vòng Co-training:

- Số pseudo-label tăng nhanh.
- Tỷ lệ mẫu được dự đoán là lớp phổ biến tăng mạnh.
- Validation F1 giảm.
- Hai learner ngày càng đồng thuận nhiều hơn.

Phân tích các nguyên nhân có thể xảy ra và đề xuất hành động. Vì sao đồng thuận tăng nhưng validation giảm không phải bằng chứng mô hình tốt hơn?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** View 1 chứa nội dung trực tiếp nên có khả năng dự đoán chủ đề. Màu nền, banner và ID ngẫu nhiên không có quan hệ ổn định với nhãn, do đó view 2 không đủ thông tin và có thể học nhiễu. Có thể thay bằng anchor text/ngữ cảnh liên kết, danh mục biên tập hoặc metadata chủ đề có ý nghĩa.

**Bài 2.** Đây là Self-training vì một learner tự tạo pseudo-label rồi học lại từ chúng. Để thành Co-training, cần hai view đặc trưng riêng, hai learner được fit riêng và pseudo-label do learner này tạo ra được chuyển sang learner còn lại. Mỗi view cần đủ tín hiệu và có lỗi bổ sung.

**Bài 3.** A được cả hai chọn vì confidence đều trên 0,90 và cùng lớp; có thể chấp nhận theo chính sách đồng thuận nhưng vẫn cần audit. B bất đồng lớp dù cả hai tự tin; nên giữ lại, chờ nhãn hoặc dùng chính sách giải quyết bất đồng đã định trước. C không đạt threshold ở cả hai nên chưa chọn. Đồng thuận vẫn có thể sai nếu hai view có lỗi tương quan hoặc confidence chưa được hiệu chuẩn.

**Bài 4.** Có thể đặt quota theo lớp có giới hạn và theo dõi prior. Quota bằng nhau ngăn lớp phổ biến chiếm hết nhưng có thể làm lệch phân phối thật. Quota theo prior phản ánh tỷ lệ lớp nhưng phụ thuộc ước lượng prior chính xác. Threshold riêng từng lớp có thể giúp lớp khó dự đoán được cơ hội, nhưng cần validation và calibration theo lớp.

**Bài 5.** Chia labeled train thành seed và validation; giữ test độc lập. Chỉ unlabeled pool thuộc phần train được phép tham gia pseudo-labeling. So sánh supervised-only từng view, supervised kết hợp view nếu phù hợp, Self-training và Co-training. Báo F1/PR-AUC hoặc metric theo chi phí, cùng số pseudo-label, phân phối lớp, confidence, bất đồng và validation theo vòng. Mọi phương pháp dùng cùng split và ngân sách nhãn.

**Bài 6.** Có thể do lớp phổ biến lấn át, threshold không được calibration, hai view mắc lỗi tương quan hoặc pseudo-label sai làm hai learner củng cố cùng một ranh giới lệch. Dừng hoặc quay lại vòng trước tốt hơn, audit pseudo-label, tăng threshold, điều chỉnh quota, kiểm tra view và nguồn dữ liệu, so baseline. Đồng thuận tăng chỉ nói hai mô hình giống nhau hơn; nếu chúng cùng sai thì validation vẫn giảm.

</details>

## Tổng kết

- Co-training huấn luyện ít nhất hai learner trên hai view đặc trưng của cùng đối tượng và trao đổi pseudo-label theo hướng chéo.
- Hai view cần cùng mục tiêu nhãn, được căn chỉnh theo ID, mỗi view có đủ thông tin dự đoán và lý tưởng là độc lập có điều kiện theo nhãn.
- Tính bổ sung và mức độ khác biệt của lỗi quan trọng hơn việc chia đều số cột.
- Confidence, margin, quota theo lớp và chính sách xử lý bất đồng quyết định chất lượng pseudo-label.
- Co-training khác Self-training ở cơ chế hai learner và trao đổi nhãn giữa các view.
- Cần theo dõi pseudo-label theo vòng, so sánh với supervised-only/Self-training và giữ validation/test độc lập.
- Hai learner đồng thuận không bảo đảm đúng nếu các view có lỗi tương quan hoặc confidence không hiệu chuẩn.

Co-training có thể tận dụng dữ liệu chưa nhãn khi hai góc nhìn thực sự bổ sung thông tin. Thành công của phương pháp phụ thuộc trước hết vào thiết kế view, chất lượng pseudo-label và cách kiểm soát lỗi qua từng vòng học.
